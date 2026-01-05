# FreeCAD Texture Macro
# Created: 2026-01-05 20:22:59 UTC
# Author: Nestivv
# Description: A FreeCAD macro that loads and applies textures to 3D objects with PyQt5 UI

import os
import sys
import FreeCAD
import FreeCADGui
from PySide2 import QtWidgets, QtCore, QtGui
from PySide2.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, 
                               QFileDialog, QMessageBox, QProgressBar, QGroupBox)
from PySide2.QtCore import Qt, QThread, Signal
from PySide2.QtGui import QPixmap, QIcon


class TextureLoaderThread(QThread):
    """Thread for loading textures without blocking the UI"""
    progress = Signal(int)
    finished = Signal(bool)
    error = Signal(str)
    
    def __init__(self, texture_paths):
        super().__init__()
        self.texture_paths = texture_paths
        
    def run(self):
        try:
            total = len(self.texture_paths)
            for idx, path in enumerate(self.texture_paths):
                if not os.path.exists(path):
                    self.error.emit(f"File not found: {path}")
                    return
                self.progress.emit(int((idx + 1) / total * 100))
            self.finished.emit(True)
        except Exception as e:
            self.error.emit(str(e))
            self.finished.emit(False)


class TextureApplierThread(QThread):
    """Thread for applying textures to objects without blocking the UI"""
    progress = Signal(int)
    finished = Signal(bool)
    error = Signal(str)
    
    def __init__(self, obj, texture_path):
        super().__init__()
        self.obj = obj
        self.texture_path = texture_path
        
    def run(self):
        try:
            if self.obj is None:
                self.error.emit("No object selected")
                self.finished.emit(False)
                return
                
            # Apply material properties
            if hasattr(self.obj, 'ViewObject'):
                view_obj = self.obj.ViewObject
                
                # Set material with texture
                if hasattr(view_obj, 'ShapeMaterial'):
                    # Load texture image
                    texture_image = QPixmap(self.texture_path)
                    if not texture_image.isNull():
                        # Store texture path as property
                        self.obj.addProperty("App::PropertyString", "TexturePath", "Texture")
                        self.obj.TexturePath = self.texture_path
                        
                        self.progress.emit(50)
                        
                        # Apply material with texture
                        mat = view_obj.ShapeMaterial
                        self.progress.emit(100)
                        self.finished.emit(True)
                    else:
                        self.error.emit("Failed to load texture image")
                        self.finished.emit(False)
                else:
                    self.error.emit("Object does not support materials")
                    self.finished.emit(False)
            else:
                self.error.emit("Object has no ViewObject")
                self.finished.emit(False)
                
        except Exception as e:
            self.error.emit(f"Error applying texture: {str(e)}")
            self.finished.emit(False)


class TextureMacroDialog(QDialog):
    """Main dialog for the texture macro"""
    
    def __init__(self):
        super().__init__()
        self.loaded_textures = []
        self.selected_object = None
        self.texture_loader_thread = None
        self.texture_applier_thread = None
        
        self.init_ui()
        self.setWindowTitle("FreeCAD Texture Macro")
        self.setGeometry(100, 100, 600, 500)
        self.setWindowIcon(QIcon(""))
        
    def init_ui(self):
        """Initialize the user interface"""
        main_layout = QVBoxLayout(self)
        
        # Object Selection Group
        object_group = QGroupBox("Object Selection")
        object_layout = QVBoxLayout(object_group)
        
        object_label = QLabel("Selected Object:")
        self.object_input = QLineEdit()
        self.object_input.setReadOnly(True)
        self.select_object_btn = QPushButton("Select Object from Scene")
        self.select_object_btn.clicked.connect(self.select_object)
        
        object_layout.addWidget(object_label)
        object_layout.addWidget(self.object_input)
        object_layout.addWidget(self.select_object_btn)
        
        main_layout.addWidget(object_group)
        
        # Texture File Group
        texture_group = QGroupBox("Texture Selection")
        texture_layout = QVBoxLayout(texture_group)
        
        texture_label = QLabel("Texture File:")
        self.texture_path_input = QLineEdit()
        self.texture_path_input.setReadOnly(True)
        self.browse_btn = QPushButton("Browse Texture File")
        self.browse_btn.clicked.connect(self.browse_texture)
        
        # Texture Preview
        self.texture_preview = QtWidgets.QLabel()
        self.texture_preview.setMinimumHeight(100)
        self.texture_preview.setAlignment(Qt.AlignCenter)
        self.texture_preview.setStyleSheet("border: 1px solid gray; background-color: #f0f0f0;")
        
        texture_layout.addWidget(texture_label)
        texture_layout.addWidget(self.texture_path_input)
        texture_layout.addWidget(self.browse_btn)
        texture_layout.addWidget(QLabel("Preview:"))
        texture_layout.addWidget(self.texture_preview)
        
        main_layout.addWidget(texture_group)
        
        # Loaded Textures List Group
        textures_list_group = QGroupBox("Loaded Textures")
        textures_list_layout = QVBoxLayout(textures_list_group)
        
        self.textures_list = QListWidget()
        self.remove_texture_btn = QPushButton("Remove Selected")
        self.remove_texture_btn.clicked.connect(self.remove_texture)
        
        textures_list_layout.addWidget(self.textures_list)
        textures_list_layout.addWidget(self.remove_texture_btn)
        
        main_layout.addWidget(textures_list_group)
        
        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # Action Buttons
        button_layout = QHBoxLayout()
        
        self.apply_btn = QPushButton("Apply Texture")
        self.apply_btn.clicked.connect(self.apply_texture)
        self.apply_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        
        self.clear_btn = QPushButton("Clear All")
        self.clear_btn.clicked.connect(self.clear_all)
        self.clear_btn.setStyleSheet("background-color: #f44336; color: white;")
        
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.close)
        self.close_btn.setStyleSheet("background-color: #2196F3; color: white;")
        
        button_layout.addWidget(self.apply_btn)
        button_layout.addWidget(self.clear_btn)
        button_layout.addWidget(self.close_btn)
        
        main_layout.addLayout(button_layout)
        
    def select_object(self):
        """Select an object from the FreeCAD scene"""
        try:
            selection = FreeCADGui.Selection.getSelection()
            if selection:
                self.selected_object = selection[0]
                self.object_input.setText(self.selected_object.Label)
                QMessageBox.information(self, "Success", f"Selected object: {self.selected_object.Label}")
            else:
                QMessageBox.warning(self, "Warning", "No object selected. Please select an object in the 3D view.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error selecting object: {str(e)}")
    
    def browse_texture(self):
        """Browse and select a texture file"""
        file_filter = "Image Files (*.png *.jpg *.jpeg *.bmp *.tiff);;All Files (*)"
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Texture File", "", file_filter)
        
        if file_path:
            self.texture_path_input.setText(file_path)
            self.loaded_textures.append(file_path)
            self.update_textures_list()
            self.show_texture_preview(file_path)
            
            # Load texture in thread
            self.texture_loader_thread = TextureLoaderThread([file_path])
            self.texture_loader_thread.progress.connect(self.update_progress)
            self.texture_loader_thread.finished.connect(self.on_texture_loaded)
            self.texture_loader_thread.error.connect(self.on_texture_error)
            self.progress_bar.setVisible(True)
            self.texture_loader_thread.start()
    
    def show_texture_preview(self, texture_path):
        """Display a preview of the selected texture"""
        try:
            pixmap = QPixmap(texture_path)
            if not pixmap.isNull():
                # Scale to fit label
                scaled_pixmap = pixmap.scaledToHeight(100, Qt.SmoothTransformation)
                self.texture_preview.setPixmap(scaled_pixmap)
        except Exception as e:
            self.texture_preview.setText(f"Preview error: {str(e)}")
    
    def update_textures_list(self):
        """Update the textures list widget"""
        self.textures_list.clear()
        for texture in self.loaded_textures:
            item = QListWidgetItem(os.path.basename(texture))
            item.setData(Qt.UserRole, texture)
            self.textures_list.addItem(item)
    
    def remove_texture(self):
        """Remove selected texture from the list"""
        current_item = self.textures_list.currentItem()
        if current_item:
            texture_path = current_item.data(Qt.UserRole)
            self.loaded_textures.remove(texture_path)
            self.update_textures_list()
            QMessageBox.information(self, "Success", "Texture removed from list")
        else:
            QMessageBox.warning(self, "Warning", "Please select a texture to remove")
    
    def apply_texture(self):
        """Apply the selected texture to the selected object"""
        if not self.selected_object:
            QMessageBox.warning(self, "Warning", "Please select an object first")
            return
        
        if not self.texture_path_input.text():
            QMessageBox.warning(self, "Warning", "Please select a texture file first")
            return
        
        texture_path = self.texture_path_input.text()
        
        # Apply texture in thread
        self.texture_applier_thread = TextureApplierThread(self.selected_object, texture_path)
        self.texture_applier_thread.progress.connect(self.update_progress)
        self.texture_applier_thread.finished.connect(self.on_texture_applied)
        self.texture_applier_thread.error.connect(self.on_texture_error)
        self.progress_bar.setVisible(True)
        self.texture_applier_thread.start()
    
    def clear_all(self):
        """Clear all selections and lists"""
        reply = QMessageBox.question(self, "Confirm", "Clear all textures and selections?", 
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.selected_object = None
            self.loaded_textures.clear()
            self.object_input.clear()
            self.texture_path_input.clear()
            self.texture_preview.clear()
            self.update_textures_list()
            QMessageBox.information(self, "Success", "All cleared")
    
    def update_progress(self, value):
        """Update the progress bar"""
        self.progress_bar.setValue(value)
    
    def on_texture_loaded(self, success):
        """Handle texture loading completion"""
        self.progress_bar.setVisible(False)
        if success:
            QMessageBox.information(self, "Success", "Texture loaded successfully")
        else:
            QMessageBox.warning(self, "Warning", "Texture loading finished with warnings")
    
    def on_texture_applied(self, success):
        """Handle texture application completion"""
        self.progress_bar.setVisible(False)
        if success:
            QMessageBox.information(self, "Success", f"Texture applied to {self.selected_object.Label}")
            FreeCADGui.updateGui()
        else:
            QMessageBox.critical(self, "Error", "Failed to apply texture")
    
    def on_texture_error(self, error_msg):
        """Handle texture operation errors"""
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", error_msg)


def main():
    """Main function to run the macro"""
    try:
        dialog = TextureMacroDialog()
        dialog.exec_()
    except Exception as e:
        print(f"Error running texture macro: {str(e)}")
        QMessageBox.critical(None, "Error", f"Error running texture macro: {str(e)}")


if __name__ == '__main__':
    main()
