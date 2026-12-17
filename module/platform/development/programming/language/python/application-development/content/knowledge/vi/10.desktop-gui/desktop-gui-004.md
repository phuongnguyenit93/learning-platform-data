# Tổ chức QApplication, QMainWindow, quan hệ cha con và signal slot trong PySide6

> **Trọng tâm bài học:** Tổ chức một ứng dụng Qt Widgets có điểm khởi động duy nhất, cây sở hữu rõ ràng và luồng dữ liệu đi qua signal-slot. **Nguyên tắc cốt lõi:** Tách quyền sở hữu đối tượng khỏi quan hệ giao tiếp; widget thu thập và hiển thị dữ liệu, còn lớp xử lý quyết định dữ liệu nào được chấp nhận.

## Mục tiêu học tập

- Thiết lập một `QApplication` trước khi tạo widget và giữ cửa sổ chính sống trong vòng lặp sự kiện.
- Dựng `QMainWindow` với central widget, layout, menu và thanh trạng thái đúng vai trò.
- Phân biệt kế thừa lớp, Qt parent, tham chiếu Python và kết nối signal-slot trên cùng một ví dụ.
- Khai báo `Signal` ở cấp lớp, nối các slot tương thích và lần theo dữ liệu của một thao tác người dùng.
- Xử lý đầu vào rỗng, trùng và cập nhật giao diện chỉ sau thông báo kết quả từ service.
- Kiểm chứng hành vi đóng, ẩn và giữ tham chiếu cửa sổ phụ mà không nhầm với hủy đối tượng.

Một cửa sổ có vài nút bấm vẫn có thể khó bảo trì nếu mọi thứ cùng nằm trong một hàm: nơi tạo ứng dụng, nơi giữ dữ liệu, nơi dựng giao diện và nơi xử lý thao tác người dùng. Trong chương GUI desktop của module `PYTHON_APPLICATION_DEVELOPMENT`, bài này xây dựng bộ khung để các phần đó phối hợp rõ ràng trước khi bổ sung cơ sở dữ liệu, gọi API hay tác vụ nền.

Bốn khái niệm cần phân biệt ngay từ đầu:

| Thành phần | Trách nhiệm chính | Không nên nhầm với |
| --- | --- | --- |
| `QApplication` | Quản lý ứng dụng Qt Widgets và vòng lặp sự kiện | Một cửa sổ hoặc lớp nghiệp vụ |
| `QMainWindow` | Cung cấp khung cửa sổ chính: vùng trung tâm, menu, thanh công cụ, thanh trạng thái | Widget chứa layout thông thường |
| Quan hệ cha con của `QObject` | Biểu diễn quyền sở hữu, hỗ trợ quản lý vòng đời đối tượng Qt | Quan hệ kế thừa lớp hoặc quan hệ gọi hàm |
| Signal và slot | Truyền thông báo cùng dữ liệu giữa các đối tượng | Tác vụ nền tự động hoặc lời gọi có giá trị trả về |

Sau bài học, người học cần tự dựng được một ứng dụng có một điểm khởi động, một cửa sổ chính, widget con phát signal theo ý nghĩa nghiệp vụ và lớp xử lý không phụ thuộc vào chi tiết hiển thị.

## Điểm khởi động và vòng đời QApplication

### Một ứng dụng, có thể nhiều cửa sổ

Ứng dụng dùng Qt Widgets cần một `QApplication`, được tạo trước các widget. Không tạo thêm một `QApplication` mỗi khi mở cửa sổ mới. `QCoreApplication` dành cho ứng dụng không có GUI; `QGuiApplication` phục vụ tầng GUI nhưng không thay thế `QApplication` khi dùng Qt Widgets. Vai trò và yêu cầu một đối tượng ứng dụng được mô tả trong [tài liệu QApplication](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QApplication.html).

Bộ khung nhỏ nhất theo hướng tổ chức lớp:

```python
import sys

from PySide6.QtWidgets import QApplication, QMainWindow


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ứng dụng Python")
        self.resize(640, 420)


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

Luồng thực thi cần đọc theo thứ tự:

1. Python import các lớp, nhưng chưa tạo widget.
2. `main()` tạo đối tượng ứng dụng, sau đó tạo cửa sổ.
3. `show()` yêu cầu hiển thị cửa sổ, không thay thế vòng lặp sự kiện.
4. `app.exec()` chạy vòng lặp để xử lý tương tác, yêu cầu vẽ lại và các sự kiện khác.
5. Khi vòng lặp kết thúc, mã thoát được trả về cho `sys.exit()`.

Biến `window` được giữ trong phạm vi `main()` suốt thời gian `app.exec()` đang chạy. Đây không phải chi tiết trang trí: cửa sổ cấp cao nhất cần có nơi giữ tham chiếu Python phù hợp.

Khối `if __name__ == "__main__"` ngăn việc tự mở GUI khi module được import để dùng lớp hoặc kiểm thử. Không đặt `QApplication(...)`, `MainWindow()` hay `app.exec()` trực tiếp ở phạm vi module nếu module đó còn được import bởi phần khác.

Trong môi trường đã có ứng dụng Qt, chẳng hạn một số trình tương tác hoặc bộ kiểm thử GUI, có thể kiểm tra `QApplication.instance()`. Tuy nhiên, không sao chép nguyên bộ khung script rồi gọi thêm `exec()` bất chấp vòng lặp đang tồn tại. Bài này dùng chương trình desktop độc lập, chịu trách nhiệm tạo ứng dụng và chạy vòng lặp của chính nó.

### Vòng lặp sự kiện không tự biến hàm chậm thành bất đồng bộ

Trong mô hình một luồng của bài học, slot được gọi khi người dùng thao tác cũng chạy trên luồng GUI. Nếu slot gọi API đồng bộ, thực hiện truy vấn lâu hoặc dùng `time.sleep()`, giao diện có thể ngừng phản hồi trong thời gian đó. Đưa lời gọi ấy vào một phương thức khác chỉ giúp tổ chức mã, không giải quyết việc chặn luồng.

Khi mở rộng ứng dụng, cần một thiết kế tác vụ nền hoặc I/O bất đồng bộ phù hợp, rồi chuyển kết quả về GUI. Không sửa widget trực tiếp từ luồng nền. Đây là ranh giới thiết kế cần nhớ, chưa phải nội dung triển khai đa luồng của ví dụ này.

## QMainWindow là khung, QWidget là vùng nội dung

`QMainWindow` có cơ chế bố trí riêng cho menu, toolbar, dock widget, status bar và central widget. Muốn đặt form cùng danh sách trong cửa sổ chính, hãy tạo một `QWidget` làm vùng trung tâm rồi đặt layout lên widget đó. Không cài layout ứng dụng bằng `self.setLayout(...)` trên đối tượng `QMainWindow`. Cấu trúc khung và việc nhận quyền sở hữu central widget được trình bày trong [tài liệu QMainWindow](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QMainWindow.html).

```python
from PySide6.QtWidgets import QLabel, QMainWindow, QVBoxLayout, QWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.addWidget(QLabel("Nội dung ứng dụng", central))

        self.setCentralWidget(central)
        self.statusBar().showMessage("Sẵn sàng")
```

Ở đây:

- `central` là widget chứa nội dung, không phải layout.
- `QVBoxLayout(central)` cài layout dọc lên `central`.
- `layout.addWidget(...)` giao việc bố trí widget cho layout.
- `setCentralWidget(central)` giao vùng nội dung cho khung cửa sổ chính.

Nếu vùng trung tâm đã là một widget phức hợp, có thể dùng ngay `self.setCentralWidget(my_form)`. Không nhất thiết luôn thêm một lớp widget bọc ngoài.

Đừng dùng `setCentralWidget()` liên tục chỉ để cập nhật vài dòng dữ liệu. Hãy cập nhật widget đang tồn tại; nếu cần nhiều màn hình, thiết kế một widget chứa các trang. Thay central widget là thao tác về cấu trúc và quyền sở hữu, không tương đương việc sửa nội dung một nhãn.

## Ba quan hệ khác nhau trong cùng một chương trình

### Kế thừa không phải cha con

Trong câu lệnh:

```python
class MainWindow(QMainWindow):
    pass
```

`QMainWindow` là lớp cơ sở. Không có đối tượng cha nào được tạo bởi riêng dòng khai báo này.

Ngược lại:

```python
panel = QWidget()
button = QPushButton("Thêm", panel)
```

`panel` và `button` là hai đối tượng cụ thể; `panel` là Qt parent của `button`. Ví dụ nhỏ này giả định đã import các lớp và đã có `QApplication`.

### Qt parent quản lý cây đối tượng

Khi một `QObject` được tạo với parent, nó trở thành con trong cây đối tượng của parent. Khi đối tượng cha bị hủy, các con Qt của nó cũng bị hủy. Với widget con thông thường, quan hệ này còn gắn với việc nằm trong vùng hiển thị của widget cha. Xem [Object Trees & Ownership](https://doc.qt.io/qtforpython-6/overviews/qtcore-objecttrees.html).

Cây sở hữu của một ứng dụng có thể được hình dung như sau; đây là sơ đồ giản lược, không liệt kê mọi đối tượng nội bộ của Qt:

```text
MainWindow
├── TaskService                 QObject không hiển thị
├── central                     QWidget
│   ├── layout                  QVBoxLayout
│   ├── TaskForm                QWidget
│   │   ├── layout              QHBoxLayout
│   │   ├── input               QLineEdit
│   │   └── submit_button       QPushButton
│   └── task_list               QListWidget
└── exit_action                 QAction
```

`QApplication` không cần làm parent của cửa sổ trong sơ đồ này. Cửa sổ chính là widget cấp cao nhất, được giữ bởi biến Python trong điểm khởi động. Hơn nữa, parent của `QWidget` phải là widget thích hợp; không truyền `app` vào tham số parent của `QMainWindow`.

Một layout quản lý vị trí và kích thước, không phải một widget nhìn thấy được. Khi đưa widget vào layout đã gắn với widget chứa, Qt có thể điều chỉnh widget parent cho phù hợp. Truyền parent rõ ràng trong ví dụ giúp người đọc hiểu cây sở hữu ngay tại nơi khởi tạo.

### Thuộc tính Python không tự thiết lập Qt parent

Hai dòng sau thực hiện hai việc khác nhau:

```python
self.service = TaskService(self)
```

- `self.service = ...` giữ tham chiếu Python và cho phép truy cập đối tượng về sau.
- Đối số `self`, được chuyển vào `super().__init__(parent)` trong `TaskService`, thiết lập Qt parent.

Nếu chỉ viết `self.service = TaskService()`, đối tượng vẫn có tham chiếu Python nhưng không có Qt parent. Ngược lại, một nhãn tĩnh đã có parent và được đặt vào layout không nhất thiết cần lưu thành `self.label` nếu sau đó không dùng lại.

Không đặt mọi thứ thành thuộc tính một cách máy móc. Hãy giữ thuộc tính cho những thành phần cần đọc, cập nhật hoặc điều phối về sau, đồng thời thiết kế parent theo vòng đời mong muốn.

### Mạng signal-slot không phải cây sở hữu

Kết nối `form.add_requested` với `service.add_task` không khiến service trở thành con của form. Hai đối tượng có thể có cùng parent, khác parent hoặc không có quan hệ cha con trực tiếp.

Hãy tách hai câu hỏi khi đọc mã:

- **Ai sở hữu ai, ai được hủy cùng ai?** Đọc constructor, `parent` và các API nhận quyền sở hữu.
- **Ai thông báo cho ai?** Đọc `connect()` và các nơi `emit()`.

Tách được hai câu hỏi này giúp tránh việc nhét lớp nghiệp vụ vào widget chỉ vì widget cần gọi nó.

## Vòng đời Qt và tham chiếu Python

PySide6 kết nối đối tượng Python với đối tượng Qt bên dưới. Vì vậy không nên suy luận vòng đời chỉ bằng việc một tên biến còn tồn tại hay không.

Ví dụ lỗi thường gặp là mở cửa sổ phụ bằng biến cục bộ rồi không giữ nó:

```python
# Ví dụ không nên dùng cho một cửa sổ cấp cao nhất không có parent.
def open_report(self):
    report = QMainWindow()
    report.setWindowTitle("Báo cáo")
    report.show()
```

Một cách tổ chức cho cửa sổ báo cáo dùng lại:

```python
# Đặt phương thức này trong lớp cửa sổ chính.
def open_report(self):
    if not hasattr(self, "report_window"):
        self.report_window = QMainWindow()
        self.report_window.setWindowTitle("Báo cáo")
    self.report_window.show()
    self.report_window.raise_()
    self.report_window.activateWindow()
```

Đoạn trên giữ một cửa sổ cấp cao nhất riêng bằng thuộc tính Python. Nếu ứng dụng thực sự dùng nhiều cửa sổ, cần quyết định thêm: đóng cửa sổ chính có đóng cửa sổ báo cáo không, cửa sổ báo cáo được tái sử dụng hay tạo lại, và ai dọn dẹp nó. Đừng để quyết định đó trở thành hệ quả ngẫu nhiên của một biến cục bộ.

Cần phân biệt các thao tác:

| Thao tác | Ý nghĩa cần nhớ |
| --- | --- |
| `hide()` | Ẩn widget, không có nghĩa là hủy đối tượng |
| `close()` | Gửi yêu cầu đóng; nếu được chấp nhận thì widget bị ẩn; không mặc định đồng nghĩa với hủy |
| `Qt.WidgetAttribute.WA_DeleteOnClose` | Khi được bật, widget bị hủy khi đóng được chấp nhận |
| `deleteLater()` | Lên lịch hủy đối tượng theo cơ chế sự kiện, không phải hủy ngay ở dòng gọi |
| `del some_name` | Xóa một tham chiếu Python; không phải API thống nhất để hủy mọi đối tượng Qt |

Hành vi đóng và cờ xóa được nêu trong [QWidget.close](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QWidget.html#PySide6.QtWidgets.QWidget.close); cơ chế hủy trì hoãn được nêu trong [QObject.deleteLater](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QObject.html#PySide6.QtCore.QObject.deleteLater).

Nếu chọn `WA_DeleteOnClose`, không tái dùng thuộc tính cũ như thể đối tượng Qt vẫn còn sống. Cần quản lý lại tham chiếu và tạo cửa sổ mới khi thích hợp. Tương tự, giữ wrapper Python không làm đối tượng Qt đã bị parent hủy sống trở lại; việc gọi tiếp phương thức có thể dẫn đến lỗi đối tượng C++ bên dưới đã bị xóa.

## Signal-slot: thông báo, nhận dữ liệu và điều phối

### Kết nối một hành vi, không gọi hành vi ngay

Một signal biểu diễn việc gì đó đã xảy ra hoặc yêu cầu nào đó vừa được tạo. Slot là nơi nhận và xử lý thông báo. Trong Python, receiver có thể là callable; với phương thức trên lớp kế thừa `QObject`, nên khai báo `@Slot(...)` để thể hiện chữ ký nhận dữ liệu cho Qt. Cú pháp `connect`, `Signal` và `Slot` được giới thiệu trong [hướng dẫn Signals and Slots của Qt for Python](https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html).

```python
button.clicked.connect(self.submit)     # Đúng: truyền phương thức.
# button.clicked.connect(self.submit()) # Sai: gọi ngay khi thiết lập UI.
```

Dòng sai thường khiến xử lý chạy trước khi người dùng bấm nút, rồi đưa giá trị trả về, thường là `None`, vào `connect()`.

Các signal không nhất thiết có cùng dữ liệu:

| Signal | Dữ liệu liên quan | Receiver ví dụ |
| --- | --- | --- |
| `QLineEdit.textChanged` | Nội dung mới, kiểu `str` | `@Slot(str)` |
| `QLineEdit.returnPressed` | Không có đối số | `@Slot()` |
| `QPushButton.clicked` | Trạng thái `checked`, kiểu `bool` | `@Slot(bool)` hoặc slot không cần đối số |
| Signal tự định nghĩa `task_added` | Dữ liệu do ứng dụng quy định | Chữ ký slot tương thích |

Qt cho phép slot nhận ít đối số hơn signal, chẳng hạn nối `clicked(bool)` vào slot không đối số khi không quan tâm trạng thái checked. Khi cần dữ liệu, viết chữ ký rõ ràng; đừng vô tình coi `checked` là mã bản ghi hay chuỗi người dùng nhập.

### Signal tự định nghĩa đặt ở cấp lớp

```python
from PySide6.QtCore import QObject, Signal, Slot


class TaskService(QObject):
    task_added = Signal(str, int)

    @Slot(str)
    def add_task(self, title):
        # Minh họa phát thông báo, chưa phải service đầy đủ.
        self.task_added.emit(title, 1)
```

`Signal(str, int)` là khai báo ở cấp lớp, không đặt `self.task_added = Signal(...)` trong `__init__`. Khi phát, dùng `self.task_added.emit(...)` với dữ liệu theo chữ ký đã định.

Tên signal nên mô tả ý nghĩa: `add_requested`, `task_added`, `validation_failed` dễ đọc hơn `button1_clicked` ở ranh giới giữa các thành phần. Nhờ đó, form không buộc nơi nhận phải biết người dùng gửi yêu cầu bằng nút bấm, phím Enter hay một điều khiển khác.

Signal không phải lời gọi hàm để lấy kết quả đồng bộ. Không viết `result = self.add_requested.emit(title)` rồi coi `result` là công việc vừa tạo. Nếu cần trả về ngay trong cùng tầng xử lý, dùng hàm thông thường; nếu muốn báo kết quả cho thành phần khác, thiết kế signal kết quả riêng.

### Kết nối không có nghĩa là tự chạy nền

Trong ví dụ một luồng của bài, kết nối mặc định gọi slot trực tiếp khi signal được phát; sau khi slot hoàn tất, luồng thực thi mới đi tiếp. Khi có luồng khác và kiểu kết nối dạng queued, thời điểm nhận thay đổi và cần vòng lặp sự kiện phù hợp. Không xây dựng logic dựa trên suy đoán rằng mọi signal đều bất đồng bộ. Xem [Signals & Slots trong Qt Core](https://doc.qt.io/qt-6/signalsandslots.html).

Một signal có thể có nhiều nơi nhận, nhưng tránh để các nơi nhận phụ thuộc ngầm vào thứ tự cập nhật của nhau. Nếu bước B bắt buộc chờ kết quả của bước A, biểu diễn quan hệ ấy rõ trong luồng điều phối.

## Ví dụ hoàn chỉnh: danh sách công việc trong bộ nhớ

Bối cảnh: một người dùng cần ghi các công việc trong một phiên desktop, chưa cần lưu file. Bắt đầu với danh sách rỗng, lần lượt gửi `  Viết kiểm thử  `, `Viết kiểm thử`, chuỗi chỉ gồm dấu cách và `Đọc tài liệu`. Sản phẩm đầu ra là chương trình `main.py` đầy đủ bên dưới: cuối chuỗi thao tác, danh sách có đúng hai dòng `Viết kiểm thử`, `Đọc tài liệu`, thanh trạng thái báo tổng bằng 2; hai yêu cầu không hợp lệ không làm tăng dữ liệu.

Ứng dụng dưới đây có các ranh giới rõ ràng:

- `TaskForm` thu thập đầu vào và phát yêu cầu.
- `TaskService` kiểm tra dữ liệu, giữ danh sách công việc và thông báo kết quả.
- `MainWindow` dựng khung, nối các thành phần và hiển thị kết quả.
- `main()` quản lý điểm khởi động.

Dữ liệu chỉ nằm trong bộ nhớ và mất khi thoát. Ví dụ không gọi mạng, không dùng cơ sở dữ liệu và không tạo tác vụ nền. Lớp service ở đây giúp thấy ranh giới trách nhiệm, không nhằm khẳng định mọi chương trình nhỏ đều cần nhiều tầng.

### Chuẩn bị để chạy

Trên máy có Python, tạo và kích hoạt một môi trường ảo. Ví dụ tạo môi trường:

```bash
python -m venv .venv
```

Kích hoạt bằng `source .venv/bin/activate` trên Linux/macOS, hoặc `.venv\Scripts\activate.bat` trong Windows Command Prompt. Sau đó cài gói trong đúng môi trường:

```bash
python -m pip install PySide6
```

Lưu toàn bộ đoạn sau thành `main.py`, rồi chạy `python main.py` trên môi trường desktop có khả năng hiển thị GUI.

```python
import sys

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class TaskService(QObject):
    task_added = Signal(str, int)
    rejected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._titles = []

    @Slot(str)
    def add_task(self, raw_title):
        title = raw_title.strip()
        if not title:
            self.rejected.emit("Tên công việc không được để trống.")
            return
        if title in self._titles:
            self.rejected.emit("Công việc này đã có trong danh sách.")
            return

        self._titles.append(title)
        self.task_added.emit(title, len(self._titles))


class TaskForm(QWidget):
    add_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._input = QLineEdit(self)
        self._input.setPlaceholderText("Nhập tên công việc")
        self._submit_button = QPushButton("Thêm", self)

        layout = QHBoxLayout(self)
        layout.addWidget(self._input)
        layout.addWidget(self._submit_button)

        self._submit_button.clicked.connect(self.submit)
        self._input.returnPressed.connect(self.submit)

    @Slot()
    def submit(self):
        self.add_requested.emit(self._input.text())

    def clear_input(self):
        self._input.clear()
        self._input.setFocus()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Công việc hôm nay")
        self.resize(560, 360)

        central = QWidget(self)
        self.form = TaskForm(central)
        self.task_list = QListWidget(central)
        layout = QVBoxLayout(central)
        layout.addWidget(self.form)
        layout.addWidget(self.task_list)
        self.setCentralWidget(central)

        self.service = TaskService(self)
        self.form.add_requested.connect(self.service.add_task)
        self.service.task_added.connect(self.on_task_added)
        self.service.rejected.connect(self.on_rejected)

        self.exit_action = QAction("Đóng", self)
        self.exit_action.triggered.connect(self.close_from_action)
        app_menu = self.menuBar().addMenu("Ứng dụng")
        app_menu.addAction(self.exit_action)
        self.statusBar().showMessage("Chưa có công việc")

    @Slot(str, int)
    def on_task_added(self, title, total):
        self.task_list.addItem(title)
        self.form.clear_input()
        self.statusBar().showMessage(f"Tổng số công việc: {total}")

    @Slot(str)
    def on_rejected(self, message):
        self.statusBar().showMessage(message, 4000)

    @Slot(bool)
    def close_from_action(self, checked):
        # QAction.triggered gửi bool; hành động này không dùng giá trị đó.
        self.close()


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

### Đọc luồng dữ liệu thay vì lần theo nút bấm

Khi nhập `  Viết kiểm thử  ` và bấm Thêm:

```mermaid
flowchart TD
    A["QPushButton.clicked(bool)"] --> C["TaskForm.submit()"]
    B["QLineEdit.returnPressed()"] --> C
    C --> D["TaskForm.add_requested(str)"]
    D --> E["TaskService.add_task(str): strip và kiểm tra"]
    E --> F{"Tên khác rỗng và chưa có?"}
    F -->|Có| G["Cập nhật danh sách dữ liệu nội bộ"]
    G --> H["TaskService.task_added(str, int)"]
    H --> I["MainWindow.on_task_added(str, int)"]
    I --> J["Thêm dòng, xóa ô nhập, cập nhật tổng"]
    F -->|Không| K["TaskService.rejected(str)"]
    K --> L["MainWindow.on_rejected(str): báo lỗi, giữ ô nhập"]
```

Sơ đồ mô tả luồng xử lý và dữ liệu, không phải cây parent. Hai cách gửi là bấm nút và nhấn Enter cùng đi vào một slot; nhánh từ chối không đi qua bước cập nhật danh sách.

Nếu tên rỗng hoặc trùng, service phát `rejected(str)`. Không có `task_added`, vì vậy ô nhập không bị xóa và danh sách không tăng. Người dùng còn dữ liệu để sửa. Trong ví dụ, kiểm tra trùng phân biệt hoa thường sau khi loại khoảng trắng hai đầu; `Viết kiểm thử` và `viết kiểm thử` là hai tên khác nhau.

Form chỉ biết mình có một yêu cầu thêm công việc. Nó không gọi `parent().service`, không truy tìm cửa sổ chính và không tự chèn vào danh sách. Service không đọc `QLineEdit`, không gọi `QMessageBox` và không biết danh sách được hiển thị bằng widget nào. Nơi nối hai phía là `MainWindow`, giúp quan hệ phối hợp nhìn thấy được trong một vùng mã.

Menu dùng `QAction` từ `PySide6.QtGui`; action được giữ bởi thuộc tính và có parent là cửa sổ. `close_from_action()` nhận rõ đối số bool của `triggered`, rồi yêu cầu đóng cửa sổ. Với cấu hình mặc định của chương trình chỉ có một cửa sổ chính này, đóng cửa sổ kết thúc phiên GUI.

### Phân tích các quyết định thiết kế

| Quyết định | Vì sao chọn | Cách kiểm chứng trong sản phẩm |
| --- | --- | --- |
| Chuẩn hóa và kiểm tra trùng trong `TaskService` | Quy tắc không phụ thuộc người dùng gửi từ nút hay Enter, cũng không phụ thuộc loại widget hiển thị | Gửi ` Viết kiểm thử ` sau khi đã thêm tên đó: cả hai cách gửi đều bị từ chối |
| Form phát yêu cầu, không tự xóa ô nhập | Form chưa biết yêu cầu có thành công hay không; xóa ngay sẽ làm mất dữ liệu cần sửa | Gửi chuỗi rỗng hoặc trùng: danh sách giữ nguyên, ô nhập vẫn giữ nội dung |
| `task_added` mang cả tên đã chuẩn hóa và tổng | Giao diện nhận kết quả đã được service chấp nhận, không tự suy ra dữ liệu từ số lần bấm | Hai yêu cầu hợp lệ xen hai yêu cầu lỗi vẫn cho tổng bằng 2 |
| Lắp ghép và kết nối một lần trong `MainWindow` | Form và service không phải truy tìm nhau qua parent; thay một phía không đòi phía kia biết cấu trúc giao diện | Đọc `TaskService`: không có tham chiếu tới `QLineEdit`, `QListWidget` hay `MainWindow` |

### Khi tách thành nhiều module

Ví dụ dùng một file để dễ chạy và đọc liền mạch. Khi ứng dụng lớn hơn, có thể tách theo trách nhiệm:

```text
my_desktop_app/
├── app.py                  tạo QApplication, dựng MainWindow, chạy exec
├── window.py               khung cửa sổ và nối các thành phần
├── widgets/
│   └── task_form.py        điều khiển nhập và signal add_requested
└── services/
    └── task_service.py     xử lý yêu cầu và phát kết quả
```

Đây là gợi ý tổ chức mã, không phải yêu cầu tạo ngay các file khi đọc bài. Tránh vòng import: `TaskForm` không import `MainWindow`; nơi khởi động hoặc cửa sổ chính mới lắp ghép các thành phần. Nếu sau này service làm việc với cơ sở dữ liệu hay API, có thể tách tiếp phần truy cập dữ liệu khỏi phần phản hồi GUI mà không buộc form hiểu chi tiết lưu trữ.

## Lỗi thường gặp và cách sửa

### Nối signal nhiều lần khi cập nhật màn hình

Sai: đặt `button.clicked.connect(handler)` trong một hàm cập nhật được gọi sau mỗi lần thêm dữ liệu. Mỗi lần kết nối lại có thể tạo thêm một lượt gọi slot, khiến một lần bấm xử lý hai hoặc ba lần. Đúng: chuyển kết nối đó vào constructor để chỉ nối một lần như trong ví dụ. Khi thay thành phần động, cần quản lý kết nối cũ cụ thể thay vì gọi `disconnect()` tràn lan làm mất các kết nối khác.

### Truyền nhầm dữ liệu bằng lambda

Biểu hiện: nút mở sai bản ghi hoặc tất cả nút trong vòng lặp mở cùng bản ghi cuối. Với `lambda record_id=record_id: self.open_record(record_id)`, đối số bool từ `clicked` có thể thay thế mã mặc định; với `lambda: self.open_record(record_id)` trong vòng lặp, biến được đọc khi gọi thay vì cố định cho từng nút. Kết quả là thao tác có thể tác động nhầm dữ liệu.

Nếu cần gắn một mã bản ghi vào action hoặc nút, phải tính tới đối số bool của signal. Ví dụ minh họa bên trong một phương thức:

```python
# record_id là mã đã có; open_record là phương thức nhận mã đó.
button.clicked.connect(
    lambda checked=False, record_id=record_id: self.open_record(record_id)
)
```

`checked` hấp thụ đối số của signal; giá trị mặc định `record_id=record_id` cố định mã tại lúc tạo lambda. Đặc biệt khi tạo nhiều nút trong vòng lặp, không bỏ qua việc cố định giá trị này. Với xử lý có tên rõ ràng và chữ ký ổn định, ưu tiên phương thức slot thay vì chuỗi lambda dài.

### Dùng parent làm đường đi tới mọi phụ thuộc

Sai: form gọi `self.parent().parent().some_widget` để cập nhật nơi khác; thêm một lớp widget chứa có thể khiến chuỗi truy cập tìm nhầm đối tượng hoặc báo không có thuộc tính. Parent phục vụ quyền sở hữu và cấu trúc Qt, không nên trở thành cơ chế tra cứu toàn bộ ứng dụng. Đúng: form dùng `self.add_requested.emit(title)`, còn `MainWindow` nối `self.form.add_requested.connect(self.service.add_task)` như trong ví dụ. Dùng signal theo ý nghĩa cho chiều thông báo ra ngoài; truyền phụ thuộc rõ ràng khi một lớp thực sự cần cộng tác với đối tượng khác.

### Nhầm đóng cửa sổ với giải phóng mọi tài nguyên

Biểu hiện: đóng giao diện nhưng file chưa được đóng đúng lúc, dữ liệu chưa được lưu hoặc công việc đang chạy chưa kết thúc theo chính sách mong muốn. Trong ứng dụng thật, kết nối cơ sở dữ liệu, file và công việc đang chạy có vòng đời riêng. Cây Qt không thay thế giao thức đóng tài nguyên Python. Sai: chỉ gọi `self.close()` rồi giả định phần lưu trữ đã hoàn tất. Đúng: thành phần sở hữu tài nguyên cung cấp bước đóng rõ ràng, và nơi điều phối gọi bước đó khi kết thúc phiên; chẳng hạn phần ghi file phải hoàn tất ghi và đóng file trước khi báo lưu thành công. Tránh nhồi toàn bộ vào `__del__` hoặc suy luận rằng bấm nút đóng sẽ hoàn tất mọi tác vụ. Ví dụ hiện tại chỉ giữ danh sách trong bộ nhớ nên không có bước lưu dữ liệu khi thoát.

### Để lỗi kỹ thuật thành phản hồi giao diện ngẫu nhiên

Biểu hiện: ứng dụng không báo gì khi thao tác thất bại, hoặc chỉ in traceback trên terminal mà người dùng desktop không thấy. Nguyên nhân thường là để lỗi thoát khỏi nơi xử lý mà không có đường thông báo, hoặc nuốt ngoại lệ bằng một `except` rỗng. Dữ liệu người dùng không hợp lệ là trường hợp dự kiến, được báo bằng `rejected` trong ví dụ. Sai → Đúng khi mở rộng sang file, API hoặc cơ sở dữ liệu: bỏ `except: pass`, thay bằng bắt đúng loại lỗi dự kiến ở ranh giới tương ứng, giữ thông tin kỹ thuật trong log và phát thông báo thất bại có nghĩa cho GUI; chỉ phát signal thành công sau khi thao tác thực sự hoàn tất. Không coi traceback là phản hồi đủ dùng, cũng không biến mọi lỗi thành kết quả thành công giả.

## Quan sát và kiểm tra thủ công

| Thao tác | Kết quả cần quan sát |
| --- | --- |
| Mở chương trình | Một cửa sổ, ô nhập, nút Thêm và danh sách rỗng |
| Nhập `Viết tài liệu`, bấm Thêm | Có một dòng, ô nhập trống, tổng bằng 1 |
| Nhập `Chạy kiểm thử`, nhấn Enter | Thêm đúng một dòng, tổng bằng 2 |
| Gửi chuỗi chỉ có dấu cách | Báo lỗi, tổng không tăng |
| Gửi lại ` Viết tài liệu ` | Báo trùng, giữ ô nhập để sửa |
| Thêm nhiều lần các tên khác nhau | Mỗi yêu cầu hợp lệ chỉ thêm một dòng |
| Kéo rộng hoặc thu nhỏ cửa sổ | Layout bố trí lại vùng nhập và danh sách |
| Chọn Ứng dụng → Đóng | Cửa sổ đóng, chương trình độc lập kết thúc |

Có thể tạm gọi `window.dumpObjectTree()` sau khi tạo cửa sổ để quan sát cây Qt trên terminal. Dùng thông tin đó đối chiếu parent thực tế, không chỉ nhìn tên thuộc tính Python. Đây là công cụ quan sát cấu trúc, không tự chứng minh nghiệp vụ đã đúng.

## Bài thực hành

Bốn bài độc lập: mỗi bài bắt đầu từ chương trình `main.py` hoàn chỉnh ở trên, không cần ghép lời giải của bài trước. Thực hiện lần lượt để tăng dần từ cập nhật hiển thị đến xử lý biên, vòng đời và phối hợp thành phần.

1. **Hiển thị tổng bằng nhãn.** Thêm một `QLabel` trong vùng trung tâm, ban đầu ghi `Tổng: 0`. Gửi `Viết tài liệu` bằng nút Thêm, sau đó `Chạy kiểm thử` bằng Enter. Đầu ra: hai dòng danh sách và nhãn lần lượt thành `Tổng: 1`, `Tổng: 2`. Gửi thêm chuỗi chỉ có dấu cách không được làm nhãn tăng. Service không được import hay truy cập `QLabel`; tổng phải lấy từ `task_added(str, int)`, không duyệt lại danh sách hiển thị.
2. **Chống trùng không phân biệt hoa thường.** Quy tắc mới: bỏ khoảng trắng hai đầu, so trùng bằng `casefold()`, nhưng giữ cách viết của tên hợp lệ đầu tiên để hiển thị. Lần lượt gửi `  Họp nhóm  `, `họp nhóm`, `   `, `Gửi báo cáo`. Đầu ra: chỉ có `Họp nhóm`, `Gửi báo cáo`, tổng bằng 2; một thông báo trùng và một thông báo rỗng. Chỉ sửa quy tắc trong service, không thêm kiểm tra trùng ở form hoặc cửa sổ.
3. **Giữ một cửa sổ báo cáo để tái sử dụng.** Thêm action `Báo cáo` mở một `QMainWindow` cấp cao nhất có tiêu đề `Báo cáo`. Trong khi cửa sổ chính còn mở, nhấn action hai lần, đóng cửa sổ báo cáo rồi mở lại. Đầu ra: luôn tái dùng cùng một đối tượng báo cáo, không xuất hiện hai bản sao; đóng báo cáo chỉ ẩn nó theo hành vi mặc định. Không bật `WA_DeleteOnClose`; chỉ ra nơi giữ tham chiếu Python và không tạo thêm `QApplication` hay gọi thêm `exec()`.
4. **Xóa toàn bộ qua service.** Bắt đầu với hai tên `A`, `B` đã thêm hợp lệ. Thêm action `Xóa tất cả`, slot `clear_tasks()` và signal `tasks_cleared()` ở service. Chính sách: mỗi yêu cầu xóa đều phát một thông báo hoàn tất, kể cả danh sách đã rỗng. Đầu ra: sau lần xóa đầu, dữ liệu nội bộ và danh sách hiển thị đều rỗng, status bar báo tổng bằng 0; xóa lần hai không lỗi; thêm lại `A` được chấp nhận và tổng bằng 1. Cửa sổ chỉ xóa hiển thị sau khi nhận signal; kết nối chỉ thiết lập một lần.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho 4 bài thực hành</summary>

**Bài 1.** Import `QLabel` cùng các widget khác. Trong `MainWindow.__init__`, tạo nhãn sau `central` và thêm nhãn vào `layout` sau khi layout đã được tạo:

```python
self.total_label = QLabel("Tổng: 0", central)
layout.addWidget(self.total_label)
```

Thêm dòng dưới vào `on_task_added(self, title, total)` hiện có, giữ nguyên các cập nhật danh sách, ô nhập và status bar:

```python
self.total_label.setText(f"Tổng: {total}")
```

Tổng đến từ dữ liệu service đã chấp nhận, nên yêu cầu bị từ chối không đi vào slot này và không tăng nhãn. Không cần thêm kết nối hoặc để service biết nhãn. Hai lần thêm hợp lệ cho tổng 1 rồi 2, còn lần nhập trắng giữ nguyên 2.

**Bài 2.** Thay thân `add_task` bằng logic sau; giữ decorator `@Slot(str)` và hai signal của lớp gốc:

```python
title = raw_title.strip()
if not title:
    self.rejected.emit("Tên công việc không được để trống.")
    return

key = title.casefold()
if any(existing.casefold() == key for existing in self._titles):
    self.rejected.emit("Công việc này đã có trong danh sách.")
    return

self._titles.append(title)
self.task_added.emit(title, len(self._titles))
```

Danh sách nhỏ trong bộ nhớ cho phép so với từng tên đã có, không cần duy trì thêm một tập khóa phụ. `casefold()` chỉ dùng khi so sánh, còn dữ liệu lưu là `title`, nên giữ được `Họp nhóm`. Hai nhánh `return` ngăn phát thành công khi rỗng hoặc trùng; chuỗi thử cho đúng hai lần `task_added`, một lỗi trùng và một lỗi rỗng.

**Bài 3.** Trong constructor của `MainWindow`, sau khi đã tạo `app_menu`, thêm:

```python
self.report_window = QMainWindow()
self.report_window.setWindowTitle("Báo cáo")
self.report_window.resize(400, 240)
self.report_action = QAction("Báo cáo", self)
self.report_action.triggered.connect(self.open_report)
app_menu.addAction(self.report_action)
```

Thêm phương thức sau vào cùng lớp:

```python
@Slot(bool)
def open_report(self, checked):
    self.report_window.show()
    self.report_window.raise_()
    self.report_window.activateWindow()
```

Đối tượng báo cáo được tạo đúng một lần, được thuộc tính `self.report_window` giữ tham chiếu, và chỉ hiển thị khi gọi `show()`. Không bật cờ xóa khi đóng nên lần mở sau vẫn dùng cùng đối tượng; không đặt câu lệnh tạo lại trong slot. Đây là cửa sổ cấp cao nhất không có Qt parent, không phải con Qt của cửa sổ chính chỉ vì được lưu trong thuộc tính. Bài kiểm tra giới hạn ở lúc cửa sổ chính còn sống; nếu phát triển tiếp, phải quyết định riêng có đóng báo cáo khi đóng cửa sổ chính hay không.

**Bài 4.** Thêm khai báo signal ở cấp lớp và phương thức vào `TaskService`:

```python
tasks_cleared = Signal()

@Slot()
def clear_tasks(self):
    self._titles.clear()
    self.tasks_cleared.emit()
```

Trong `MainWindow.__init__`, sau khi đã có `app_menu` và `self.service`, thêm một lần:

```python
self.clear_action = QAction("Xóa tất cả", self)
self.clear_action.triggered.connect(self.service.clear_tasks)
self.service.tasks_cleared.connect(self.on_tasks_cleared)
app_menu.addAction(self.clear_action)
```

Thêm slot của cửa sổ:

```python
@Slot()
def on_tasks_cleared(self):
    self.task_list.clear()
    self.statusBar().showMessage("Tổng số công việc: 0")
```

Slot không đối số nhận được signal `triggered(bool)` vì không cần dùng bool. Service xóa dữ liệu trước rồi mới phát thông báo; cửa sổ không giả định thao tác thành công ngay khi bấm action. `list.clear()` vẫn hợp lệ khi danh sách rỗng nên cả hai lần xóa đều phát đúng một `tasks_cleared`; thêm lại `A` thành công vì dữ liệu cũ thực sự đã được xóa. Nếu một lần thao tác tạo hai lượt cập nhật, kiểm tra số lần `connect()` trước khi thêm cờ chống bấm để che triệu chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tạo một cửa sổ mới không đồng nghĩa phải tạo thêm `QApplication`? `QGuiApplication` có thay thế được `QApplication` trong chương trình Qt Widgets này không?
2. Thuộc tính `self.service`, đối số parent trong `TaskService(self)` và lời gọi `connect()` lần lượt biểu diễn ba quan hệ nào? Kết nối signal có tự thiết lập quyền sở hữu không?
3. Khác biệt giữa `button.clicked.connect(self.submit)` và `button.clicked.connect(self.submit())` xảy ra ở thời điểm nào, và vì sao cách thứ hai thường sai?
4. Vì sao không gán `created_task = form.add_requested.emit(title)` để lấy kết quả nghiệp vụ? Cần phân biệt thông báo yêu cầu với thông báo kết quả như thế nào?
5. Nếu slot gọi một API đồng bộ mất vài giây, việc tách slot đó sang `TaskService` có giữ GUI phản hồi không? Trong ví dụ một luồng, khi nào điều khiển quay về sau `emit()`?
6. Phân biệt `hide()`, `close()` mặc định và `deleteLater()`. Một thuộc tính Python còn tồn tại có bảo đảm đối tượng Qt bên dưới còn dùng được sau khi parent đã bị hủy không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án cho 6 câu hỏi tự kiểm tra</summary>

1. **Một đối tượng ứng dụng quản lý nhiều cửa sổ.** `QApplication` được tạo trước widget và quản lý vòng lặp chung, không đại diện cho từng cửa sổ. `QGuiApplication` không thay thế `QApplication` khi dùng Qt Widgets, nên mỗi lần mở cửa sổ chỉ cần tạo đối tượng cửa sổ và giữ vòng đời của nó phù hợp.
2. **Tham chiếu Python, quyền sở hữu Qt và giao tiếp.** Thuộc tính giúp giữ và truy cập wrapper; parent truyền qua constructor tạo quan hệ cây Qt; `connect()` đăng ký nơi nhận thông báo. Kết nối không làm receiver thành con của sender, nên phải thiết kế quyền sở hữu riêng, không suy ra từ đường truyền signal.
3. **Cách sai gọi hàm ngay khi dựng kết nối.** Không có dấu ngoặc thì `connect` nhận callable để gọi sau; có dấu ngoặc thì Python thực thi `submit()` trước rồi đưa giá trị trả về vào `connect`. Nếu giá trị đó là `None`, nó không phải hàm xử lý mong muốn và hành vi đã xảy ra trước khi bấm nút.
4. **Signal không phải giao diện trả kết quả của service.** `add_requested` chỉ thông báo yêu cầu; kết quả còn phụ thuộc kiểm tra dữ liệu và xử lý của receiver. Dùng `task_added(str, int)` cho kết quả thành công và `rejected(str)` cho thất bại; nếu thật sự cần một phép tính trả về ngay trong cùng tầng thì dùng hàm thông thường, không suy diễn kết quả từ `emit()`.
5. **Tách lớp không đổi luồng thực thi.** API đồng bộ vẫn chặn GUI nếu slot chạy trên luồng GUI. Với kết nối mặc định giữa các đối tượng trong cùng luồng của ví dụ, slot chạy trực tiếp và hoàn tất trước khi thực thi sau `emit()` tiếp tục. Muốn tránh chặn phải có thiết kế tác vụ nền hoặc I/O bất đồng bộ phù hợp, không chỉ đổi tên lớp.
6. **Ẩn, yêu cầu đóng và lên lịch hủy là các việc khác nhau.** `hide()` chỉ ẩn; `close()` khi được chấp nhận mặc định cũng không đồng nghĩa với hủy; `deleteLater()` lên lịch hủy theo cơ chế sự kiện. Khi parent hủy con Qt, giữ wrapper bằng thuộc tính Python không làm đối tượng Qt sống lại; gọi phương thức trên wrapper mất đối tượng bên dưới có thể gây lỗi.

</details>

## Checklist trước khi xuất bản

- [ ] Tạo đúng một `QApplication` trước mọi widget; điểm chạy có guard `if __name__ == "__main__"` và một lần `app.exec()` cho script độc lập.
- [ ] Giữ tham chiếu cửa sổ chính trong suốt thời gian vòng lặp sự kiện chạy; import module không tự mở GUI.
- [ ] Đặt layout lên central widget, không gọi `setLayout()` để thay cơ chế bố trí của `QMainWindow`.
- [ ] Đối chiếu cây parent: form và danh sách thuộc vùng trung tâm, service và action thuộc cửa sổ; không truyền `QApplication` làm widget parent.
- [ ] Khai báo signal ở cấp lớp; các slot nhận dữ liệu có chữ ký tương thích, không nhầm bool của `clicked` hoặc `triggered` thành mã bản ghi.
- [ ] Nối mỗi quan hệ một lần tại nơi lắp ghép; truyền callable vào `connect()`, không gọi slot ngay bằng dấu ngoặc.
- [ ] Thử gửi bằng nút và Enter: mỗi yêu cầu hợp lệ chỉ tạo một dòng và một lần cập nhật tổng.
- [ ] Thử tên rỗng, chỉ có khoảng trắng và trùng sau `strip()`: không thêm dữ liệu, báo lỗi và giữ ô nhập để sửa.
- [ ] Đối chiếu tên hiển thị và tổng với dữ liệu service đã chấp nhận; widget không tự quyết định kết quả nghiệp vụ.
- [ ] Kéo rộng, thu nhỏ cửa sổ và kiểm tra vùng nhập cùng danh sách được layout bố trí lại.
- [ ] Kiểm tra chính sách đóng, ẩn, tái sử dụng hoặc hủy cho từng cửa sổ phụ; nếu dùng cờ xóa khi đóng thì không tái gọi wrapper đã mất đối tượng Qt.
- [ ] Rà các slot: không có I/O chặn hoặc `sleep()` trên luồng GUI; nếu bổ sung tài nguyên bên ngoài thì có bước đóng tài nguyên và phản hồi lỗi rõ ràng.

## Kết luận

Một cấu trúc PySide6 dễ mở rộng cần ba bản đồ rõ ràng: vòng đời bắt đầu ở `QApplication`, cây sở hữu dựa trên Qt parent và mạng giao tiếp dựa trên signal-slot. `QMainWindow` giữ khung cửa sổ; widget con giữ tương tác cục bộ; nơi điều phối lắp ghép các thành phần; lớp xử lý báo kết quả bằng dữ liệu thay vì điều khiển widget trực tiếp. Khi các ranh giới này rõ, việc thêm lưu trữ, API, tác vụ nền và kiểm thử sẽ ít làm xáo trộn giao diện hơn.

## Tài liệu tham khảo

1. [Qt for Python — QApplication](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QApplication.html). Tra cứu vai trò đối tượng ứng dụng Qt Widgets, khởi tạo và vòng lặp sự kiện.
2. [Qt for Python — QMainWindow](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QMainWindow.html). Tra cứu central widget, menu, toolbar, status bar và cơ chế bố trí riêng của cửa sổ chính.
3. [Qt for Python — Object Trees & Ownership](https://doc.qt.io/qtforpython-6/overviews/qtcore-objecttrees.html). Tra cứu quan hệ parent-child và việc hủy cây đối tượng để phân biệt với tham chiếu Python.
4. [Qt for Python — QWidget](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QWidget.html). Tra cứu `show()`, `hide()`, `close()` và thuộc tính widget liên quan tới vòng đời cửa sổ.
5. [Qt for Python — QObject](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QObject.html). Tra cứu constructor nhận parent, kết nối đối tượng và `deleteLater()` khi cần dọn dẹp theo vòng lặp sự kiện.
6. [Qt for Python — Signals and Slots](https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html). Tra cứu khai báo `Signal`, decorator `Slot`, kết nối và truyền đối số trong PySide6.
