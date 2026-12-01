from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPen
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from screencapture.editor import AddCommand, EditorWindow
from screencapture.items import BoxItem
from screencapture.library import Library


def _editor(tmp_path):
    QApplication.instance() or QApplication([])
    image = QImage(160, 120, QImage.Format_RGB32)
    image.fill(QColor("blue"))
    ed = EditorWindow(image, Library(tmp_path))
    ed.show()
    QApplication.processEvents()
    ed.canvas.set_tool("region")
    return ed


def _drag(canvas, start, end, modifiers=Qt.NoModifier):
    vp = canvas.viewport()
    a = canvas.mapFromScene(QPointF(*start))
    b = canvas.mapFromScene(QPointF(*end))
    QTest.mousePress(vp, Qt.LeftButton, modifiers, a)
    QTest.mouseMove(vp, b)
    QTest.mouseRelease(vp, Qt.LeftButton, modifiers, b)


def test_region_move_copy_and_undo_restore_annotations(tmp_path):
    ed = _editor(tmp_path)
    item = BoxItem(QRectF(20, 20, 20, 20))
    item.setPen(QPen(QColor("red"), 3))
    ed.stack.push(AddCommand(ed.scene, item))
    original = ed.image()
    _drag(ed.canvas, (10, 10), (50, 50))
    QTest.keyClick(ed.canvas.viewport(), Qt.Key_C, Qt.ControlModifier)
    copied = QGuiApplication.clipboard().image()
    assert copied.size().width() == 40 and copied.size().height() == 40
    assert copied.pixelColor(10, 10) == original.pixelColor(20, 20)
    _drag(ed.canvas, (30, 30), (90, 50))
    moved = ed.image()
    assert moved.pixelColor(20, 20) == QColor("white")
    assert moved.pixelColor(80, 40) == original.pixelColor(20, 20)
    assert not ed.scene.annotations()
    ed.stack.undo()
    assert ed.image() == original and item in ed.scene.annotations()
    ed.stack.redo()
    assert ed.image() == moved
    ed.stack.undo()
    ed.canvas.discard_region()
    _drag(ed.canvas, (10, 10), (50, 50))
    _drag(ed.canvas, (30, 30), (90, 50), Qt.ControlModifier)
    duplicated = ed.image()
    assert duplicated.pixelColor(20, 20) == original.pixelColor(20, 20)
    assert duplicated.pixelColor(80, 40) == original.pixelColor(20, 20)
    ed.stack.undo()
    assert ed.image() == original and item in ed.scene.annotations()


def test_region_clipped_to_image_and_escape_does_not_change_image(tmp_path):
    ed = _editor(tmp_path)
    original = ed.image()
    _drag(ed.canvas, (100, 80), (200, 150))
    assert ed.canvas._region.rect() == QRectF(100, 80, 60, 40)
    assert ed.image() == original
    QTest.keyClick(ed.canvas.viewport(), Qt.Key_Escape)
    assert ed.canvas._region is None and ed.image() == original


def test_region_is_red_with_handles_and_menu_cuts_copies_pastes(tmp_path):
    ed = _editor(tmp_path)
    _drag(ed.canvas, (10, 10), (50, 50))
    assert ed.canvas._region.pen().color().red() > 200 and ed.canvas._region.pen().color().green() < 80
    menu = ed.canvas.region_menu()
    names = [a.text() for a in menu.actions() if a.text()]
    assert names[:3] == ["Cut", "Copy", "Paste here"]
    original = ed.image()
    next(a for a in menu.actions() if a.text() == "Cut").trigger()
    assert ed.image().pixelColor(20, 20) == QColor("white")
    assert QGuiApplication.clipboard().image().width() == 40
    ed.canvas._region.setRect(QRectF(80, 60, 40, 40))
    next(a for a in ed.canvas.region_menu().actions() if a.text() == "Paste here").trigger()
    assert ed.image().pixelColor(90, 70) == original.pixelColor(20, 20)
    assert ed.canvas._region.rect() == QRectF(80, 60, 40, 40)
    ed.stack.undo()
    ed.stack.undo()
    assert ed.image() == original
