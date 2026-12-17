# Lựa chọn Tkinter hoặc PySide6 theo yêu cầu giao diện, nền tảng và vòng lặp sự kiện

> **Trọng tâm bài học:** Chọn Tkinter hoặc PySide6 theo hành vi giao diện cần có, dữ liệu và điều kiện phát hành, rồi kiểm chứng bằng một bản mẫu chạy được. **Nguyên tắc cốt lõi:** Giữ callback ngắn và cập nhật widget trên luồng GUI; đổi toolkit không tự giải quyết việc chặn vòng lặp sự kiện.

## Mục tiêu học tập

- Phân biệt thế mạnh và đánh đổi của Tkinter/ttk với PySide6 Qt Widgets qua yêu cầu biểu mẫu, bảng dữ liệu và phân phối.
- Mô tả vòng lặp sự kiện và giải thích vì sao bộ hẹn giờ không phải cơ chế chạy nền.
- Chạy và đối chiếu hai chương trình tiến độ, kiểm tra bắt đầu, hủy, hoàn tất và đóng cửa sổ.
- Thiết kế đường đi của yêu cầu, kết quả và lỗi giữa GUI với worker mà không cập nhật widget xuyên luồng.
- Lập tiêu chí nghiệm thu bản mẫu và bản đóng gói trên từng hệ điều hành đích trước khi chốt toolkit.

Một ứng dụng desktop Python không chỉ là một đoạn mã có thêm cửa sổ. Nó phải phản hồi khi người dùng bấm nút, hiển thị lỗi dễ hiểu, làm việc với dữ liệu và đóng lại mà không làm mất công việc đang chạy. Lựa chọn thư viện GUI ảnh hưởng trực tiếp đến cách tổ chức mã, kiểm thử và phát hành ứng dụng.

Tkinter phù hợp khi cần một giao diện gọn, ít phụ thuộc và luồng tương tác không quá phức tạp. PySide6 phù hợp khi cần bộ thành phần giao diện phong phú, mô hình dữ liệu phức tạp hoặc công cụ thiết kế của Qt. Tuy nhiên, không thư viện nào tự ngăn được lỗi treo giao diện: cả hai đều đòi hỏi hiểu đúng vòng lặp sự kiện.

Trong phạm vi xây dựng và phát hành ứng dụng Python, mục tiêu của bài là chọn công cụ theo yêu cầu thực tế, thay vì chọn theo số lượng widget hoặc hình thức của một ảnh chụp màn hình.

## 1. Xác định yêu cầu trước khi chọn thư viện

Hãy mô tả ứng dụng bằng hành vi có thể kiểm tra. “Giao diện hiện đại” chưa đủ để ra quyết định. “Bảng có 20.000 bản ghi, cần sắp xếp, lọc và sửa từng ô bằng bàn phím” là một yêu cầu hữu ích hơn.

Những câu hỏi cần làm rõ:

- **Người sử dụng:** cá nhân, nhóm vận hành nội bộ hay khách hàng cài trên máy riêng? Có cần hỗ trợ người chỉ dùng bàn phím hoặc công nghệ hỗ trợ không?
- **Luồng làm việc:** một biểu mẫu rồi xuất tệp, hay nhiều màn hình với dữ liệu dùng chung, hoàn tác, thanh công cụ và trạng thái chỉnh sửa?
- **Dữ liệu:** vài trường nhập liệu, cây thư mục, bảng lớn, nội dung đa phương tiện hay đồ họa tùy biến?
- **Nền tảng:** Windows, macOS, Linux; phiên bản hệ điều hành, kiến trúc máy và Python nào thực sự phải hỗ trợ?
- **Tác vụ:** đọc tệp nhỏ hay tải dữ liệu qua API, truy vấn cơ sở dữ liệu, xử lý ảnh và xuất báo cáo mất nhiều giây?
- **Phát hành:** chạy trong môi trường Python đã quản lý hay cung cấp bộ cài cho máy chưa có Python? Có giới hạn dung lượng tải, cơ chế cập nhật hoặc yêu cầu ký ứng dụng không?
- **Nguồn lực:** nhóm đã quen Tk hay Qt; ai sẽ bảo trì giao diện, viết kiểm thử và xử lý lỗi trên từng hệ điều hành?

Ví dụ, công cụ chọn một thư mục rồi đổi tên vài chục tệp có thể ưu tiên triển khai nhanh và ít phụ thuộc. Ứng dụng quản lý kho có nhiều bảng liên kết, bộ lọc và màn hình chi tiết lại cần đánh giá kiến trúc dữ liệu, không chỉ thời gian dựng cửa sổ đầu tiên.

## 2. Tkinter và PySide6 khác nhau ở đâu?

### 2.1. Tkinter: lớp giao tiếp với Tcl/Tk

Tkinter là giao diện Python cho bộ công cụ GUI Tk. Mã Python gọi qua lớp liên kết tới môi trường Tcl/Tk; việc vẽ và xử lý widget không phải chỉ do mã Python thực hiện.

Tkinter thuộc thư viện chuẩn Python, nhưng điều đó **không có nghĩa mọi bản cài Python đều chạy GUI ngay**. Máy vẫn cần thành phần Tcl/Tk phù hợp và một phiên đồ họa khả dụng. Một số bản phân phối tách phần hỗ trợ Tk thành gói cài đặt riêng. Môi trường container hoặc máy chủ không có màn hình thường cần cách kiểm thử khác với máy desktop.

Các thành phần thường dùng:

- `tkinter`: cửa sổ, biến giao diện và các widget cơ bản.
- `tkinter.ttk`: nhóm widget có chủ đề hiển thị, như `Button`, `Entry`, `Combobox`, `Treeview` và `Progressbar`.
- Các mô-đun hộp thoại như `filedialog` và `messagebox`.

Nên bắt đầu với `ttk` cho phần lớn biểu mẫu thông thường. Chủ đề giúp ứng dụng hòa hợp hơn với môi trường desktop, nhưng không nên cam kết rằng mọi widget sẽ giống hoàn toàn widget gốc của mọi hệ điều hành.

**Điểm mạnh:** ít phụ thuộc Python bên ngoài, dễ dựng công cụ nhỏ, API khá trực tiếp và dễ gắn vào một chức năng Python có sẵn.

**Đánh đổi:** với giao diện nhiều trạng thái, bảng chỉnh sửa phức tạp hoặc nhiều thành phần tùy biến, nhóm có thể phải tự xây dựng nhiều quy ước và mã hỗ trợ. `ttk.Treeview` hữu ích cho dữ liệu dạng cây/bảng, nhưng không nên mặc định rằng nó là một bảng tính hoàn chỉnh.

### 2.2. PySide6: liên kết Python chính thức của Qt 6

PySide6 cho phép dùng Qt 6 từ Python. Nó là phụ thuộc cài thêm, đi cùng các thư viện chạy của Qt tương ứng. Vì thế, cần kiểm tra tương thích giữa phiên bản Python, PySide6, hệ điều hành và kiến trúc đích trước khi cố định môi trường phát hành.

Qt có hai hướng xây dựng giao diện đáng phân biệt:

- **Qt Widgets:** dùng các lớp như `QWidget`, `QMainWindow`, `QPushButton`, `QTableView`. Phù hợp với nhiều ứng dụng desktop dạng biểu mẫu, bảng dữ liệu và công cụ chuyên môn.
- **Qt Quick/QML:** dùng cách mô tả giao diện khai báo, thuận lợi cho một số giao diện tùy biến và chuyển động. Đây là một lựa chọn kiến trúc riêng, không phải điều kiện bắt buộc để dùng PySide6.

Bài này dùng Qt Widgets để so sánh trực tiếp với Tkinter.

**Điểm mạnh:** bộ API rộng, cơ chế signal/slot, công cụ thiết kế giao diện và kiến trúc model/view phù hợp với dữ liệu có cấu trúc. Với bảng lớn hoặc nhiều cách nhìn trên cùng dữ liệu, `QAbstractTableModel` và `QTableView` thường giúp tách trách nhiệm rõ hơn so với việc quản lý từng ô giao diện bằng tay.

**Đánh đổi:** nhiều khái niệm phải học hơn, phụ thuộc triển khai lớn hơn và việc đóng gói cần quan tâm đến thư viện Qt, tài nguyên và plugin cần thiết. Nhóm cũng cần kiểm tra điều kiện giấy phép của các thành phần và cách phân phối đã chọn trước khi phát hành, thay vì suy luận rằng mọi cách dùng Qt đều có cùng điều kiện.

### 2.3. Bảng so sánh theo yêu cầu

| Tiêu chí | Tkinter/ttk | PySide6 với Qt Widgets |
|---|---|---|
| Công cụ một vài cửa sổ, biểu mẫu nhỏ | Thường là điểm khởi đầu gọn | Làm được, nhưng có thể vượt nhu cầu |
| Phụ thuộc | Cần Python và Tcl/Tk hoạt động | Cần Python, PySide6 và thành phần Qt tương ứng |
| Bảng/cây cơ bản | `ttk.Treeview` | Nhiều lựa chọn widget và view |
| Bảng dữ liệu phức tạp | Cần thiết kế thêm nhiều hành vi | Model/view, delegate và proxy model hỗ trợ tổ chức tốt |
| Thiết kế giao diện | Thường viết bố cục trực tiếp trong Python | Có thể viết Python hoặc dùng Qt Designer |
| Giao tiếp sự kiện | Callback, binding, biến Tk | Signal/slot và hệ thống sự kiện Qt |
| Giao diện phản hồi khi có tác vụ chậm | Phải chủ động tách việc chậm | Cũng phải chủ động tách việc chậm |
| Đóng gói | Vẫn phải kèm thành phần chạy cần thiết | Phải kiểm tra Qt runtime và plugin cần dùng |
| Tốc độ phát triển ban đầu | Thuận lợi với phạm vi nhỏ | Đầu tư ban đầu cao hơn, có thể giảm công tự xây ở ứng dụng lớn |

Bảng này không phải bảng xếp hạng hiệu năng. Tốc độ thực tế phụ thuộc cách tải dữ liệu, số widget, tần suất cập nhật, thuật toán và máy đích. Chọn PySide6 không tự làm truy vấn nhanh hơn; chọn Tkinter không tự khiến bộ cài nhỏ trong mọi cấu hình.

## 3. Vòng lặp sự kiện là nền móng chung

Một chương trình dòng lệnh thường làm theo chuỗi: đọc đầu vào, xử lý, in kết quả rồi kết thúc. Ứng dụng GUI thường khởi tạo cửa sổ, đăng ký các hàm xử lý và trao quyền điều phối cho **vòng lặp sự kiện**.

```mermaid
flowchart TD
    A["Khởi tạo ứng dụng và widget"] --> B["Đăng ký callback và bắt đầu vòng lặp"]
    B --> C["Chờ sự kiện hoặc bộ hẹn giờ"]
    C --> D{"Có yêu cầu đóng?"}
    D -->|Không| E["Gọi callback ngắn"]
    E --> F["Cập nhật trạng thái và vẽ lại khi cần"]
    F --> C
    D -->|Có| G["Dừng timer và dọn tài nguyên"]
    G --> H["Kết thúc ứng dụng"]
```

Sự kiện có thể là một lần nhấn phím, yêu cầu vẽ lại cửa sổ, bộ hẹn giờ đến hạn hoặc thông báo rằng công việc nền đã có kết quả. Trong Tkinter, điểm vào thường là `root.mainloop()`. Trong PySide6, điểm vào thường là `app.exec()`.

### 3.1. Vì sao cửa sổ bị treo?

Giả sử nút “Tải dữ liệu” gọi trực tiếp một hàm HTTP chờ phản hồi trong 15 giây. Trong thời gian callback chưa trả về, luồng GUI không có cơ hội xử lý các sự kiện tiếp theo. Người dùng không bấm được nút hủy và cửa sổ có thể không được vẽ lại.

Các việc sau đều có thể gây tình trạng tương tự khi chạy trực tiếp trong callback:

- `time.sleep(10)`.
- Chờ API, truy vấn cơ sở dữ liệu hoặc đọc tệp lớn theo cách đồng bộ.
- Vòng lặp tính toán dài.
- `thread.join()` hoặc `future.result()` khi công việc chưa xong.
- Chờ một tiến trình con kết thúc mà không có cơ chế bất đồng bộ.

Quy tắc thực hành là: **callback GUI nên xử lý ngắn rồi trả về; việc tốn thời gian phải được chia nhỏ hoặc chuyển sang cơ chế thực thi khác**.

### 3.2. Bộ hẹn giờ không phải luồng nền

Tkinter có `after(ms, callback)`; Qt có `QTimer`. Chúng yêu cầu vòng lặp gọi hàm sau một khoảng thời gian, không tạo luồng mới để chạy hàm đó.

```python
# Ví dụ ý tưởng trong Tkinter:
root.after(100, update_status)   # Truyền hàm, không gọi hàm ngay.
```

`root.after(100, update_status())` thường sai mục đích: nó gọi `update_status` ngay để lấy giá trị trả về, thay vì đăng ký hàm làm callback.

Khi đến hạn, callback vẫn chạy trên luồng GUI. Nếu `update_status` mất 10 giây thì ứng dụng vẫn treo 10 giây. Thời điểm chạy cũng có thể muộn hơn khoảng đã đăng ký nếu vòng lặp đang bận; đây không phải bộ lập lịch thời gian thực.

## 4. Sản phẩm mẫu: hai ứng dụng tiến độ có thể hủy

**Kịch bản đầu-cuối:** Nhóm cần bản mẫu một cửa sổ để so sánh trải nghiệm trên Windows và macOS trước khi xây công cụ nội bộ nhỏ. Đầu vào là thao tác bấm “Bắt đầu”, các nhịp hẹn giờ 50 ms và thao tác “Hủy” hoặc đóng cửa sổ; mỗi phiên mô phỏng gồm 100 bước. Đầu ra là hai tệp độc lập `tk_progress.py` và `qt_progress.py` dưới đây, mỗi tệp mở cửa sổ có nhãn trạng thái, thanh tiến độ và hai nút điều khiển.

Hai chương trình sau đều có nút bắt đầu, tiến độ và nút hủy. Mỗi lần hẹn giờ chỉ tăng một đơn vị rồi trả quyền điều khiển. Người dùng có thể di chuyển cửa sổ hoặc bấm hủy trong khi tiến độ thay đổi.

Đây là **mô phỏng tiến độ**, không phải mẫu để đặt một lệnh tải tệp dài vào callback của bộ hẹn giờ.

### 4.1. Ví dụ bằng Tkinter/ttk

Có thể kiểm tra Tkinter trên môi trường desktop đã chọn bằng:

```bash
python -m tkinter
```

Nếu không mở được cửa sổ, cần xác định nguyên nhân là thiếu hỗ trợ Tcl/Tk hay không có phiên hiển thị; không nên lập tức kết luận mã giao diện sai.

Lưu chương trình dưới đây thành `tk_progress.py`:

```python
import tkinter as tk
from tkinter import ttk


class ProgressWindow(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=16)
        self.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)

        self.value = 0
        self.timer_id = None
        self.status = tk.StringVar(master, value="Sẵn sàng")

        ttk.Label(self, textvariable=self.status).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        self.progress = ttk.Progressbar(self, maximum=100)
        self.progress.grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=12
        )
        self.start_button = ttk.Button(
            self, text="Bắt đầu", command=self.start
        )
        self.start_button.grid(row=2, column=0, sticky="w")
        self.cancel_button = ttk.Button(
            self, text="Hủy", command=self.cancel, state="disabled"
        )
        self.cancel_button.grid(row=2, column=1, sticky="e")

    def start(self):
        self.value = 0
        self.progress["value"] = 0
        self.status.set("Đang thực hiện: 0%")
        self.start_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.timer_id = self.after(50, self.advance)

    def advance(self):
        self.timer_id = None
        self.value += 1
        self.progress["value"] = self.value
        self.status.set(f"Đang thực hiện: {self.value}%")
        if self.value < 100:
            self.timer_id = self.after(50, self.advance)
        else:
            self.status.set("Hoàn tất")
            self.finish()

    def finish(self):
        self.start_button.state(["!disabled"])
        self.cancel_button.state(["disabled"])

    def cancel(self):
        if self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = None
        self.status.set(f"Đã hủy ở {self.value}%")
        self.finish()

    def close(self):
        if self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = None
        self.master.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Tiến độ với Tkinter")
    root.minsize(360, 150)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    window = ProgressWindow(root)
    root.protocol("WM_DELETE_WINDOW", window.close)
    root.mainloop()
```

Chạy bằng `python tk_progress.py`. Bố cục dùng `grid` và trọng số cột để thanh tiến độ giãn theo cửa sổ. Tkinter cũng có `pack` và `place`; không trộn `pack` và `grid` để quản lý các widget con trong **cùng một widget cha**. Có thể dùng các bộ quản lý khác nhau ở những frame cha khác nhau.

Mã giữ `timer_id` để hủy callback đã lên lịch và dọn nó khi đóng cửa sổ. Với ứng dụng lớn, cần quản lý tương tự cho mọi tài nguyên có vòng đời dài hơn một lần bấm nút.

### 4.2. Ví dụ bằng PySide6

Trong môi trường ảo dành cho dự án, cài phụ thuộc bằng trình thông dịch đang dùng:

```bash
python -m pip install PySide6
```

Khi chốt dự án, ghi lại phiên bản đã kiểm thử trong cấu hình phụ thuộc. Không dựa vào việc lệnh cài đặt trên máy phát triển thành công để suy ra mọi máy đích đều được hỗ trợ.

Lưu chương trình dưới đây thành `qt_progress.py`:

```python
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ProgressWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tiến độ với PySide6")
        self.setMinimumSize(360, 150)
        self.value = 0

        self.status = QLabel("Sẵn sàng")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.start_button = QPushButton("Bắt đầu")
        self.cancel_button = QPushButton("Hủy")
        self.cancel_button.setEnabled(False)

        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        layout.addLayout(buttons)

        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.advance)
        self.start_button.clicked.connect(self.start)
        self.cancel_button.clicked.connect(self.cancel)

    def start(self):
        self.value = 0
        self.progress.setValue(0)
        self.status.setText("Đang thực hiện: 0%")
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.timer.start()

    def advance(self):
        self.value += 1
        self.progress.setValue(self.value)
        self.status.setText(f"Đang thực hiện: {self.value}%")
        if self.value >= 100:
            self.timer.stop()
            self.status.setText("Hoàn tất")
            self.finish()

    def finish(self):
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)

    def cancel(self):
        self.timer.stop()
        self.status.setText(f"Đã hủy ở {self.value}%")
        self.finish()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ProgressWindow()
    window.show()
    sys.exit(app.exec())
```

Chạy bằng `python qt_progress.py`. Cần tạo `QApplication` trước khi tạo widget. Ứng dụng thông thường chỉ có một `QApplication`; nhiều cửa sổ không có nghĩa phải tạo nhiều đối tượng ứng dụng.

`clicked` và `timeout` là các signal. Lệnh `.connect(slot)` nối signal với hàm nhận. Signal/slot cho phép tách nguồn phát sự kiện khỏi nơi phản ứng với nó; nó không đồng nghĩa với việc mọi hàm nhận đều chạy bất đồng bộ hoặc trên luồng nền.

Ở đây `QTimer(self)` có widget làm đối tượng cha, giúp gắn vòng đời của timer với cửa sổ. Biến `window` cũng được giữ trong suốt thời gian vòng lặp chạy. Khi giao diện lớn dần, phải hiểu cả quan hệ cha–con của Qt lẫn tham chiếu ở phía Python, không chỉ dựa vào việc widget từng xuất hiện trên màn hình.

### 4.3. Phân tích thiết kế và nghiệm thu sản phẩm mẫu

Bốn quyết định thiết kế cần đối chiếu khi chạy hai tệp:

1. **Chia thành bước ngắn:** Mỗi callback chỉ tăng một đơn vị, cập nhật trạng thái rồi trả về. Khoảng hẹn 50 ms là yêu cầu lập lịch, không bảo đảm tổng thời gian đúng 5 giây; cửa sổ vẫn cần thời gian xử lý sự kiện khác.
2. **Ngăn phiên chạy trùng:** Nút bắt đầu bị khóa trong lúc chạy, nút hủy được bật; `finish` gom việc khôi phục nút khi hoàn tất hoặc hủy. Nếu sau này có thêm phím tắt gọi `start`, cần chặn chạy trùng cả trong logic điều phối, không chỉ trên nút.
3. **Gắn tài nguyên với vòng đời:** Tkinter lưu `timer_id` để hủy đúng lịch hẹn; Qt giữ `QTimer` làm con của cửa sổ và dừng nó khi đóng. Không để callback tiếp tục tham chiếu widget đã bị hủy.
4. **Dùng layout thay tọa độ:** Thanh tiến độ giãn theo cửa sổ nhờ trọng số `grid` hoặc layout Qt. Điều này giúp bản mẫu chịu được thay đổi kích thước, nhưng vẫn phải thử font và độ phóng đại trên máy đích.

| Luồng thử | Kết quả quan sát cần đạt |
|---|---|
| Mở tệp rồi bấm bắt đầu một lần | Tiến độ được đặt về 0; bắt đầu bị khóa, hủy được bật; cửa sổ vẫn kéo di chuyển được |
| Để đủ 100 bước | Thanh tiến độ đạt 100, nhãn “Hoàn tất”; bắt đầu được bật lại và hủy bị khóa |
| Hủy trước bước đầu hoặc gần bước 100 | Dừng ở giá trị hiện tại, nhãn “Đã hủy ở …%”; không còn nhịp tăng tiếp và có thể bắt đầu lại từ 0 |
| Đóng cửa sổ giữa phiên | Timer được dừng/hủy trước khi phá hủy cửa sổ; không xuất hiện callback cập nhật widget đã mất |

Nhánh biên quan trọng là **hủy ngay sau khi bắt đầu**: giá trị có thể vẫn là 0 và đây là kết quả hợp lệ. Nếu nhịp hoàn tất được xử lý trước cú bấm hủy, GUI đã ở trạng thái hoàn tất và nút hủy bị khóa; không đòi hỏi hủy quay ngược một bước đã hoàn tất. Các tệp này chỉ mô phỏng công việc chia nhỏ được, chưa chứng minh rằng một lệnh HTTP đồng bộ dài có thể đặt vào `advance` mà vẫn phản hồi.

## 5. Khi có công việc thật: tách GUI khỏi xử lý nền

Ứng dụng thực tế có thể nhập CSV, gọi API rồi lưu vào cơ sở dữ liệu. Nên giữ luồng dữ liệu như sau:

```text
Luồng GUI                           Worker hoặc tiến trình
---------                           ----------------------
Đọc và kiểm tra đầu vào
Tạo yêu cầu bất biến --------------> Làm công việc chậm
Đổi trạng thái sang đang chạy         |
Tiếp tục xử lý sự kiện                | kết quả / tiến độ / lỗi
Nhận thông báo <---------------------+
Cập nhật widget
```

### 5.1. Mẫu phù hợp với Tkinter

Cách dễ kiểm soát là để worker chỉ xử lý dữ liệu và đưa thông báo vào `queue.Queue`. Luồng GUI dùng `after` để kiểm tra hàng đợi định kỳ, rồi tự cập nhật widget.

- Tạo và cập nhật widget, `StringVar` cùng các đối tượng Tk trên luồng GUI.
- Không dùng worker gọi trực tiếp `label.configure(text=message)` hoặc `root.update()`.
- Giới hạn số thông báo xử lý trong mỗi lượt kiểm tra để một hàng đợi lớn không chiếm hết thời gian của vòng lặp.
- Nếu thông báo tiến độ phát ra quá dày, gộp chúng hoặc giảm tần suất; người dùng không cần nhìn thấy từng bản ghi vừa xử lý.
- Khi đóng cửa sổ, dừng callback kiểm tra và yêu cầu worker kết thúc có kiểm soát.

Mẫu này tránh phụ thuộc vào khác biệt hỗ trợ gọi Tk xuyên luồng giữa các bản dựng Tcl/Tk. Worker không cần biết cửa sổ có label hay thanh tiến độ nào.

### 5.2. Mẫu phù hợp với PySide6

Qt có các công cụ như `QThread`, `QThreadPool` và các API bất đồng bộ chuyên biệt. Một mẫu phổ biến với `QThread` là:

1. Tạo một `QObject` worker chứa thao tác chậm và các signal kết quả, lỗi, hoàn tất.
2. Chuyển worker sang luồng bằng `moveToThread` theo quy tắc sở hữu của Qt.
3. Kết nối signal khởi chạy luồng tới thao tác của worker.
4. Nối signal kết quả với slot của một đối tượng GUI sống trên luồng chính. Kết nối queued phù hợp sẽ đưa việc cập nhật về luồng nhận.
5. Khi worker xong, kết thúc vòng lặp luồng và dọn các đối tượng đúng vòng đời; giữ tham chiếu tới chúng cho đến khi quá trình này hoàn tất.

Một lỗi tinh tế là cho rằng đối tượng `QThread` tự sống trong luồng mà nó quản lý. Đối tượng này thường sống ở luồng đã tạo ra nó; đặt thêm slot vào một lớp kế thừa `QThread` không tự làm mọi slot đó chạy ở luồng nền. Cần hiểu thread affinity và kiểu kết nối, thay vì chỉ thấy có chữ `Thread` trong mã.

Trong cả hai thư viện, **không cập nhật widget từ worker**. Với công việc thuần Python nặng CPU, thread không mặc nhiên giúp tận dụng nhiều lõi do giới hạn của trình thông dịch trong cấu hình thông thường. Hãy cân nhắc tiến trình riêng hoặc thư viện tính toán phù hợp; kết quả vẫn phải quay về luồng GUI để hiển thị.

### 5.3. Hủy, lỗi và đóng cửa sổ là một phần của thiết kế

Nút “Hủy” không thể buộc dừng an toàn một hàm bất kỳ ngay tức thì. Worker cần kiểm tra cờ hủy hoặc yêu cầu gián đoạn ở các điểm thích hợp. Tác vụ mạng cần timeout; việc hủy không thể dựa vào hy vọng rằng một lệnh chờ vô hạn sẽ tự trả về.

Nên mô hình hóa ít nhất các trạng thái `SẴN_SÀNG`, `ĐANG_CHẠY`, `ĐANG_HỦY`, `THÀNH_CÔNG`, `LỖI`. Trong khi chạy, vô hiệu hóa thao tác tạo một công việc trùng. Sau lỗi hoặc hủy, khôi phục trạng thái nút và giải phóng tài nguyên.

Cũng cần quy định kết quả đến muộn: nếu người dùng đã chuyển sang tài liệu khác, kết quả cũ không được ghi đè màn hình mới. Một mã định danh cho từng công việc có thể giúp GUI chỉ nhận thông báo của công việc còn hiệu lực.

Không dùng `root.update()` hoặc `QApplication.processEvents()` trong một vòng lặp dài như cách chữa treo mặc định. Chúng có thể xử lý thêm sự kiện khi thao tác trước còn dang dở, tạo tái nhập và trạng thái khó đoán. Thiết kế công việc ngắn hoặc công việc nền thường rõ ràng hơn.

Không ghép `mainloop()`, `app.exec()` và `asyncio.run()` một cách tùy tiện trên cùng luồng. Mỗi cơ chế đều cần quyền điều phối. Nếu dự án có `asyncio`, hãy chọn một phương án tích hợp vòng lặp tương thích và kiểm thử việc khởi chạy, hủy, lỗi, đóng ứng dụng. Một API HTTP đồng bộ vẫn là đồng bộ dù nó được gọi bên trong hàm có tên “async”.

## 6. Đa nền tảng phải được kiểm chứng ở bản đóng gói

Cả Tkinter và PySide6 đều có thể dùng để xây ứng dụng trên nhiều hệ điều hành, nhưng “đa nền tảng” không có nghĩa một tệp thực thi dùng được ở mọi nơi. Thông thường phải tạo và thử bản phân phối theo từng hệ điều hành và kiến trúc đích, với bộ công cụ phù hợp.

Các điểm cần kiểm tra trên **máy đích sạch**, không chỉ trong môi trường phát triển:

- **Thành phần chạy:** bản Tkinter có tìm thấy Tcl/Tk và tài nguyên cần thiết không; bản PySide6 có đủ Qt runtime và platform plugin không?
- **Bố cục:** chữ tiếng Việt, font thay thế, màn hình mật độ cao, phóng to chữ và kích thước cửa sổ nhỏ có làm mất nút hay cắt nội dung không?
- **Thói quen hệ điều hành:** phím tắt, thứ tự điều hướng Tab, vị trí menu và hành vi hộp thoại có phù hợp không?
- **Đường dẫn:** dữ liệu người dùng nằm ở thư mục được phép ghi, không nằm cạnh tệp thực thi chỉ vì mã phát triển từng chạy như vậy. Không giả định thư mục làm việc hiện tại là thư mục ứng dụng.
- **Tài nguyên:** biểu tượng và tệp cấu hình được nạp từ vị trí đúng sau đóng gói; không còn đường dẫn tuyệt đối của máy lập trình viên.
- **Lỗi và chẩn đoán:** khi chạy không có cửa sổ terminal, người dùng vẫn nhận thông báo hữu ích; ứng dụng có ghi log ở vị trí phù hợp để hỗ trợ điều tra lỗi.
- **Kết nối và vòng đời:** mất mạng, timeout, đóng cửa sổ lúc đang ghi tệp hoặc đang tải dữ liệu được xử lý nhất quán.

Layout co giãn thường bền hơn việc gán tọa độ tuyệt đối. Với Tkinter dùng `grid`/`pack` có chủ đích; với Qt dùng các layout như `QVBoxLayout`, `QHBoxLayout` và `QFormLayout`. Cả hai vẫn cần thử bằng bàn phím, kích thước chữ và công nghệ hỗ trợ mà người dùng đích sử dụng. Không nên suy ra chất lượng hỗ trợ tiếp cận chỉ từ tên toolkit.

## 7. Cách ra quyết định bằng một bản mẫu nhỏ

Thay vì viết hai ứng dụng hoàn chỉnh, chọn phần khó nhất rồi dựng một lát cắt chạy được. Bản mẫu phải chứa yêu cầu có khả năng làm thay đổi lựa chọn.

| Tình huống | Điểm khởi đầu đề xuất | Điều cần xác minh trước khi chốt |
|---|---|---|
| Công cụ nội bộ nhập vài trường rồi xuất tệp | Tkinter/ttk | Bố cục, thông báo lỗi, cách cài trên máy nhóm và tác vụ xuất không làm treo |
| Trình duyệt dữ liệu có nhiều bảng, lọc, sửa ô và màn hình chi tiết | PySide6 | Thiết kế model/view, hiệu năng với dữ liệu thật, trải nghiệm bàn phím và bản đóng gói |
| Công cụ nhỏ nhưng có một tác vụ API rất chậm | Cả hai đều phù hợp | Cơ chế nền, timeout và hủy quan trọng hơn số widget |
| Giao diện có chuyển động và đồ họa tùy biến là yêu cầu cốt lõi | Đánh giá PySide6, có thể cả Qt Quick | Chi phí học QML, tích hợp Python và khả năng chạy trên phần cứng đích |
| Môi trường triển khai hạn chế phụ thuộc | Kiểm tra Tkinter trước | Tcl/Tk có thực sự hiện diện và việc phân phối có đáp ứng ràng buộc không |

Một quy trình lựa chọn thực dụng:

1. Viết các yêu cầu bắt buộc và tiêu chí chấp nhận, chẳng hạn “vẫn bấm hủy được khi API chưa trả lời”.
2. Chọn toolkit ban đầu theo yêu cầu, kỹ năng nhóm và chi phí triển khai.
3. Dựng màn hình khó nhất với dữ liệu gần quy mô thật. Không dùng năm dòng mẫu để kết luận cho bảng hàng chục nghìn dòng.
4. Chạy tác vụ chậm và kiểm tra mất mạng, lỗi dữ liệu, bấm lặp, hủy và đóng cửa sổ.
5. Đóng gói sớm một bản tối thiểu, chạy trên các nền tảng đích.
6. Ghi lại lý do chốt lựa chọn, các giới hạn đã chấp nhận và điều kiện cần xem xét lại.

Nếu Tkinter đáp ứng toàn bộ tiêu chí với ít mã và ít gánh nặng phát hành hơn, không cần chuyển sang PySide6 chỉ vì ứng dụng có thể lớn lên trong tương lai. Ngược lại, nếu bản mẫu cho thấy phải tự làm hàng loạt hành vi bảng dữ liệu mà Qt đã tổ chức sẵn, tiết kiệm phụ thuộc ban đầu có thể không bù được chi phí bảo trì.

## 8. Giữ nghiệp vụ độc lập với toolkit

Dù chọn thư viện nào, tránh đặt truy vấn, quy tắc kiểm tra và xử lý tệp trực tiếp trong mọi callback. Một cách tách trách nhiệm đơn giản là:

```text
Widget và sự kiện
      |
      v
Điều phối thao tác + trạng thái màn hình
      |
      v
Hàm nghiệp vụ / dịch vụ ứng dụng
      |
      v
Kho dữ liệu, API, hệ thống tệp
```

Ví dụ, hàm `validate_order(data)` nên nhận dữ liệu Python và trả kết quả hoặc báo lỗi có ý nghĩa, không đọc trực tiếp `Entry` hay `QLineEdit`, cũng không tự mở hộp thoại. Lớp GUI chuyển đầu vào thành dữ liệu và quyết định cách trình bày lỗi.

Cách tổ chức này đem lại ba lợi ích:

- Kiểm thử nghiệp vụ mà không cần mở cửa sổ hoặc chạy vòng lặp GUI.
- Dùng lại cùng nghiệp vụ cho CLI, tác vụ nền hoặc API trong một ứng dụng Python lớn hơn.
- Đánh giá thay toolkit với ít thay đổi hơn, dù phần giao diện vẫn phải viết lại.

Mỗi kiểu kiểm thử có mục đích riêng: kiểm thử đơn vị cho quy tắc nghiệp vụ; kiểm thử tích hợp cho API, tệp và cơ sở dữ liệu; kiểm thử GUI cho kết nối sự kiện, trạng thái nút, luồng hủy và điều hướng. Kiểm thử nghiệp vụ thành công chưa chứng minh bản đóng gói GUI khởi động được trên máy người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cho rằng có Python là chắc chắn mở được Tkinter | Thiếu thành phần Tcl/Tk hoặc phiên đồ họa khiến chương trình lỗi trước khi hiện cửa sổ | Thử `python -m tkinter` trên desktop đích; phân biệt thiếu hỗ trợ Tk với thiếu màn hình rồi bổ sung đúng thành phần của bản phân phối |
| Đăng ký `root.after(100, advance())` | Hàm chạy ngay khi đăng ký; giá trị trả về không phải callback mong muốn, thậm chí có thể gọi lặp trước khi vòng lặp nhận quyền | Dùng `root.after(100, advance)`; nếu cần đối số, truyền sau callback theo API `after` |
| Đặt `time.sleep(10)` hoặc HTTP đồng bộ trong callback timer | Timer vẫn chạy trên luồng GUI, nên vẽ lại và xử lý nút hủy đều bị chặn | Chia tính toán thành bước ngắn, hoặc chuyển I/O sang worker có timeout; không chờ `join` trên luồng GUI |
| Worker gọi `label.configure` hoặc `QLabel.setText` | Vi phạm ranh giới luồng của GUI, dẫn đến lỗi khó tái hiện và vòng đời đối tượng không an toàn | Tkinter: worker ghi vào `Queue`, GUI đọc bằng `after`; Qt: gửi signal tới slot của đối tượng GUI qua kết nối queued phù hợp |
| Kết quả công việc cũ ghi đè màn hình mới | Chỉ dựa vào “kết quả cuối cùng nhận được”, không phân biệt phiên đã hủy hay tài liệu đã chuyển | Gắn `job_id` vào yêu cầu/thông báo; GUI chỉ nhận kết quả khớp phiên còn hiệu lực và không ở trạng thái đóng |
| Đóng cửa sổ khi worker còn chạy rồi bỏ hết tham chiếu | Callback đến muộn có thể chạm widget đã hủy; với Qt có thể phá hủy `QThread` trong khi luồng chưa kết thúc | Yêu cầu dừng hợp tác, ngừng nhận kết quả giao diện, giữ đối tượng tới khi worker kết thúc và dọn đúng luồng; không chặn GUI bằng chờ vô hạn |
| Dùng `pack` và `grid` cho các widget con cùng một cha | Hai bộ quản lý tranh quyền bố trí, có thể báo lỗi thay vì cho layout như dự định | Chọn một bộ quản lý cho mỗi cha; nếu cần hai cách, chia thành các frame riêng và bố trí từng frame nhất quán |
| Bản Qt chạy trong IDE nhưng báo thiếu platform plugin khi phát hành | Bản đóng gói thiếu hoặc không tìm đúng plugin/runtime, có thể bị che bởi môi trường máy phát triển | Kiểm tra tài nguyên Qt theo công cụ đóng gói đã chọn, bỏ đường dẫn tuyệt đối máy phát triển và chạy bản phân phối trên máy sạch của từng nền tảng |

## Bài thực hành

### Bài 1. Chọn toolkit theo hai bộ yêu cầu

**Đầu vào:** Công cụ A có một cửa sổ, 12 trường nhập, bảng xem 50 dòng không sửa ô, xuất tệp và không cần hoạt ảnh. Công cụ B cần bảng 30.000 dòng, sửa từng ô, lọc/sắp xếp và nhiều màn hình cùng xem một tập dữ liệu. Cả hai dự kiến chạy trên Windows và macOS; nhóm chưa kiểm tra runtime trên máy đích.

**Đầu ra:** Lập hai dòng quyết định, mỗi dòng nêu toolkit ưu tiên, hai lý do gắn với yêu cầu và một phép thử có thể bác bỏ lựa chọn ban đầu. Không dùng “đẹp hơn” hoặc số dòng dữ liệu làm bằng chứng hiệu năng duy nhất.

### Bài 2. Sửa callback và điều khiển timer

**Đầu vào:** Giả sử đã có cửa sổ Tkinter `root`, hai nút `ttk.Button` là `start_button`, `cancel_button` và thanh `ttk.Progressbar` là `progress` với `maximum=5`. Callback sau có lỗi về lập lịch, khả năng phản hồi và chưa quản lý vòng đời phiên chạy:

```python
import time


def start():
    root.after(200, advance())


def advance():
    time.sleep(2)
    progress["value"] += 1
    root.after(200, advance)
```

**Đầu ra:** Viết lại phần trạng thái cùng các hàm `start`, `advance`, `cancel`: bắt đầu từ 0, tăng một đơn vị mỗi lượt hẹn 200 ms, dừng ở 5, không chấp nhận bắt đầu trùng, hủy được lịch hẹn và bắt đầu lại được sau hủy. Đây chỉ là mô phỏng nên bỏ hoàn toàn thao tác ngủ; không cần thêm worker.

### Bài 3. Loại bỏ kết quả đến muộn

**Đầu vào:** GUI khởi chạy `job_id=41`; người dùng hủy và worker 41 xác nhận đã dừng. Sau đó GUI bắt đầu công việc 42. Hàng đợi lần lượt chứa `result(41, "dữ liệu cũ")`, rồi `result(42, "dữ liệu mới")`. Dù worker 41 đã dừng, thông báo cũ vẫn có thể còn trong hàng đợi. Cửa sổ chưa đóng.

**Đầu ra:** Viết điều kiện nhận kết quả và bảng hai dòng “nhận/bỏ qua, trạng thái màn hình sau xử lý”. Nêu thêm cách xử lý nếu người dùng yêu cầu đóng trước khi GUI đọc hai thông báo, và bên nào được phép cập nhật widget. Không giả định dừng worker sẽ tự xóa các thông báo đã gửi.

### Bài 4. Quyết định kiến trúc công cụ CSV gọi API

Một nhóm vận hành cần ứng dụng chọn tệp CSV, kiểm tra cấu trúc, gửi dữ liệu tới API và hiển thị các dòng lỗi. API đôi khi phản hồi chậm. Bản đầu có một cửa sổ; nhóm muốn chạy trên Windows và macOS.

**Dữ kiện bản mẫu:** Tệp UTF-8 có header `sku,quantity` và ba dòng `A01,2`, `B02,-1`, `C03,4`; quy tắc là `sku` không rỗng và `quantity` là số nguyên không âm. Nếu còn dòng sai thì không gửi cả lô. Sau khi sửa `B02` thành số lượng 1, dịch vụ giả lập chờ 8 giây rồi trả thành công hoặc báo timeout. Đây là dữ liệu thực hành giả định; chưa biết quy mô CSV tối đa hoặc nhu cầu sửa/lọc bảng của sản phẩm thật.

**Đầu ra:** Viết bản quyết định ngắn trả lời năm ý dưới đây và ba tiêu chí chấp nhận: tệp ban đầu không gây gửi API; tệp sửa đúng chạy mà GUI vẫn phản hồi; hủy/đóng không để kết quả cũ cập nhật widget đã mất.

Hãy đưa ra một lựa chọn ban đầu và trả lời:

1. Những thông tin nào còn thiếu để quyết định Tkinter hay PySide6?
2. Callback của nút “Gửi” được làm gì, và không được chờ việc gì trên luồng GUI?
3. Kết quả từ worker quay về giao diện theo cơ chế nào của toolkit đã chọn?
4. Khi người dùng bấm hủy rồi đóng cửa sổ, tài nguyên và thông báo đến muộn được xử lý ra sao?
5. Bản mẫu cần kiểm tra điều gì trên hai nền tảng trước khi chốt?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ưu tiên Tkinter/ttk cho A vì biểu mẫu và bảng chỉ xem nhỏ phù hợp với các widget sẵn có, đồng thời tránh thêm phụ thuộc Qt nếu môi trường đích đã có Tcl/Tk. Phép thử có thể bác bỏ là bản đóng gói không đáp ứng môi trường triển khai hoặc bố cục/bàn phím thực tế dù đã chỉnh layout. Ưu tiên thử PySide6 cho B vì model/view tách dữ liệu khỏi view và hỗ trợ tổ chức việc sửa, lọc, nhiều cách nhìn. Phép thử có thể bác bỏ là lát cắt bảng 30.000 dòng với hành vi sửa/lọc thật không đạt tiêu chí phản hồi hoặc chi phí phát hành vượt giới hạn nhóm. Hai quyết định đều có điều kiện, không phải kết luận về mọi ứng dụng cùng số dòng.

**Bài 2.** Một cách sửa phần điều phối là:

```python
value = 0
timer_id = None
running = False


def finish():
    global running
    running = False
    start_button.state(["!disabled"])
    cancel_button.state(["disabled"])


def start():
    global value, timer_id, running
    if running:
        return
    running = True
    value = 0
    progress["value"] = 0
    start_button.state(["disabled"])
    cancel_button.state(["!disabled"])
    timer_id = root.after(200, advance)


def advance():
    global value, timer_id
    timer_id = None
    if not running:
        return
    value += 1
    progress["value"] = value
    if value >= 5:
        finish()
    else:
        timer_id = root.after(200, advance)


def cancel():
    global timer_id
    if timer_id is not None:
        root.after_cancel(timer_id)
        timer_id = None
    finish()
```

Mẫu sửa dùng `ttk.Button` như ví dụ chính; nối `command=start` và `command=cancel` vào hai nút, ban đầu khóa nút hủy. Truyền hàm thay vì gọi hàm ngay, bỏ `sleep` và chỉ giữ một `timer_id` giúp mỗi lượt trả quyền về vòng lặp. `running` còn chặn lời gọi trùng từ đường khác ngoài nút; khi đóng cửa sổ, gọi `cancel` trước `root.destroy` để không để lại lịch hẹn.

**Bài 3.** Chỉ nhận khi cửa sổ còn mở và không trong quá trình đóng, thông báo có `job_id` bằng phiên hiện tại và phiên đó chưa bị vô hiệu hóa do hủy. Cụ thể, chỉ chấp nhận khi **không** có yêu cầu đóng, `job_id == current_job_id` và phiên còn hiệu lực:

| Thông báo | Quyết định | Màn hình sau xử lý |
|---|---|---|
| `result(41, "dữ liệu cũ")` | Bỏ qua vì phiên hiện tại là 42 | Vẫn “đang chạy 42”, chưa thay dữ liệu bằng kết quả 41 |
| `result(42, "dữ liệu mới")` | Nhận nếu 42 còn hiệu lực | Hiển thị “dữ liệu mới”, chuyển thành công và phục hồi nút |

Nếu đã yêu cầu đóng, bỏ qua cả hai kết quả đối với giao diện, yêu cầu công việc còn chạy dừng và dọn tài nguyên theo chính sách đóng. Luồng GUI thực hiện kiểm tra này rồi cập nhật widget; worker chỉ gửi dữ liệu. Việc bỏ qua kết quả cũ không thay thế việc chờ worker kết thúc có kiểm soát trước khi giải phóng tài nguyên của nó.

**Bài 4.**

Không có đáp án đúng chỉ dựa trên việc “có gọi API”. Cần biết quy mô CSV, số dòng lỗi, nhu cầu sửa/lọc/sắp xếp, cách phân phối và kỹ năng nhóm.

- Nếu chỉ có biểu mẫu nhỏ và danh sách lỗi đơn giản, Tkinter là lựa chọn ban đầu hợp lý. Worker xử lý API, đưa thông báo vào hàng đợi, GUI đọc bằng callback `after` ngắn.
- Nếu cần bảng lỗi lớn có lọc, sửa ô và liên kết với nhiều màn hình, PySide6 đáng ưu tiên để thử model/view. Kết quả của worker có thể được chuyển bằng signal tới slot GUI đúng luồng.
- Callback “Gửi” đọc và kiểm tra nhanh đầu vào, tạo yêu cầu, chuyển trạng thái nút rồi khởi động công việc; không đợi toàn bộ HTTP hoặc xử lý CSV lớn hoàn tất.
- Hủy cần cơ chế hợp tác và timeout. Đóng cửa sổ phải có chính sách rõ ràng về công việc đang chạy; thông báo của tác vụ hết hiệu lực không được cập nhật widget đã hủy.
- Cả hai lựa chọn đều cần bản đóng gói chạy thử trên máy đích sạch, dữ liệu gần thực tế và các tình huống lỗi. Việc chương trình chạy trong IDE trên một máy chưa đủ để quyết định.

Với dữ kiện bản mẫu, `B02,-1` vi phạm quy tắc nên phải hiện lỗi ở bản ghi đó và không tạo yêu cầu HTTP. Khi sửa thành `B02,1`, đủ ba bản ghi hợp lệ mới được gửi. Trong nhánh chờ 8 giây, GUI phải tiếp tục xử lý thao tác và hiển thị trạng thái đang chạy; nhánh timeout hiện lỗi có thể thử lại, khôi phục nút và không báo thành công. Nút hủy chỉ yêu cầu dừng hợp tác theo timeout/chính sách đã định, không hứa ngắt ngay một lệnh mạng đang chờ.

</details>

## Câu hỏi tự kiểm tra

1. Tkinter thuộc thư viện chuẩn có bảo đảm mọi môi trường Python đều mở được cửa sổ không? Cần kiểm tra hai điều kiện nào ngoài mã nguồn?
2. Nếu đăng ký callback 100 ms nhưng callback trước giữ GUI trong 3 giây, callback mới có chạy đúng hạn không? Vì sao timer không giải quyết được tình huống này?
3. Mọi kết nối signal/slot trong PySide6 có tự động chạy slot trên luồng nền không?
4. Đối tượng `QThread` thường sống ở đâu? Vì sao thêm slot vào lớp kế thừa `QThread` không đủ để khẳng định slot chạy trên luồng được quản lý?
5. Vì sao yêu cầu sửa ô, lọc và nhiều màn hình dùng chung dữ liệu đáng cân nhắc model/view hơn chỉ nhìn vào số lượng widget?
6. Kiểm thử đơn vị cho nghiệp vụ đều đạt thì có thể bỏ kiểm thử bản đóng gói GUI trên máy sạch không? Kể hai lỗi mà kiểm thử đơn vị đó chưa phát hiện.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Cần có thành phần Tcl/Tk tương thích và phiên đồ họa khả dụng; bản Python tối giản hoặc môi trường không có màn hình có thể thiếu một trong hai dù import hoặc cài Python thành công.
2. Không bảo đảm chạy đúng hạn. Callback mới phải chờ vòng lặp rảnh; `after` và `QTimer` chỉ lập lịch trên vòng lặp, không chuyển công việc sang luồng khác.
3. Không. Luồng thực thi phụ thuộc đối tượng nhận, thread affinity và kiểu kết nối; kết nối trực tiếp trong luồng GUI vẫn chạy ở đó. Muốn cập nhật GUI từ kết quả worker cần chuyển thông báo về đối tượng GUI đúng luồng.
4. Thường ở luồng tạo ra đối tượng `QThread`, khác với luồng nó quản lý. Slot thuộc đối tượng đó không tự đổi nơi thực thi chỉ vì lớp có tên `QThread`; mẫu `QObject` worker chuyển luồng và kết nối phù hợp giúp phân định trách nhiệm rõ hơn.
5. Những hành vi này cần dữ liệu, quy tắc sửa và các view nhất quán, không chỉ thêm thành phần hiển thị. Model/view giúp tổ chức sự tách biệt và thông báo thay đổi; vẫn phải đo bản mẫu vì kiến trúc tốt không tự bảo đảm hiệu năng.
6. Không. Thiếu Tcl/Tk hoặc Qt platform plugin, mất tài nguyên sau đóng gói, chữ bị cắt trên DPI khác và lỗi kết nối nút đều có thể nằm ngoài kiểm thử nghiệp vụ. Cần kiểm thử GUI và bản phân phối trên nền tảng đích để bắt các lỗi này.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ yêu cầu giao diện, quy mô dữ liệu, hệ điều hành/kiến trúc đích và lý do chọn toolkit; nêu điều kiện phải xem xét lại lựa chọn.
- [ ] Kiểm tra Tcl/Tk hoặc phiên bản PySide6/Qt đã chọn thực sự khởi động được trên từng môi trường đích và lưu cấu hình phụ thuộc đã kiểm thử.
- [ ] Dùng dữ liệu gần quy mô thật trong lát cắt khó nhất; thử sửa, lọc hoặc điều hướng mà sản phẩm cam kết hỗ trợ.
- [ ] Rà callback để không còn HTTP đồng bộ, `sleep`, chờ `join` hoặc tác vụ dài chặn luồng GUI; thử thao tác cửa sổ trong khi công việc chạy.
- [ ] Xác nhận mọi cập nhật widget chạy trên luồng GUI; worker chỉ trao đổi dữ liệu qua cơ chế đã chọn.
- [ ] Thử bấm bắt đầu lặp và kết quả đến muộn; không sinh phiên trùng ngoài chính sách và không nhận kết quả của `job_id` hết hiệu lực.
- [ ] Thử thành công, dữ liệu sai, timeout và hủy; mỗi nhánh có thông báo phù hợp và phục hồi đúng trạng thái nút.
- [ ] Đóng cửa sổ khi timer/worker đang hoạt động; không còn callback vào widget đã hủy, không phá hủy luồng còn chạy và không chờ vô hạn trên GUI.
- [ ] Thử cửa sổ nhỏ, chữ tiếng Việt, phóng đại màn hình, điều hướng Tab và các phím tắt đã công bố; không mất thao tác thiết yếu.
- [ ] Chạy bản đóng gói trên máy sạch của mỗi nền tảng, xác nhận runtime/plugin/tài nguyên đầy đủ và thư mục dữ liệu/log có quyền ghi.
- [ ] Chạy cả kiểm thử nghiệp vụ lẫn kiểm thử luồng GUI; đối chiếu điều kiện giấy phép của các thành phần sẽ phân phối trước khi phát hành.

## Kết luận

Chọn Tkinter khi sự đơn giản, phạm vi giao diện nhỏ và gánh nặng phụ thuộc là ưu tiên. Chọn PySide6 khi khả năng giao diện, mô hình dữ liệu và công cụ Qt giúp giảm phần việc phải tự xây. Sau đó kiểm chứng lựa chọn bằng bản mẫu và bản đóng gói sớm.

Điểm chung quan trọng nhất không nằm ở tên thư viện: giữ callback ngắn, để vòng lặp sự kiện tiếp tục chạy, chỉ cập nhật widget trên luồng GUI và tách nghiệp vụ khỏi giao diện. Đây là nền tảng để ứng dụng Python không chỉ mở được cửa sổ, mà còn đáng tin khi người dùng làm việc thật.

## Tài liệu tham khảo

- [Python: tkinter](https://docs.python.org/3/library/tkinter.html)  
  Tra cứu kiến trúc Python–Tcl/Tk, mô hình sự kiện, luồng và cách kiểm tra cài đặt Tkinter.
- [Python: tkinter.ttk](https://docs.python.org/3/library/tkinter.ttk.html)  
  Tra cứu widget có chủ đề, trạng thái của widget, `Progressbar` và `Treeview` dùng trong biểu mẫu/bảng cơ bản.
- [Qt for Python 6](https://doc.qt.io/qtforpython-6/)  
  Điểm vào tài liệu chính thức về PySide6, Qt Widgets, model/view, signal/slot và triển khai ứng dụng để tiếp tục đánh giá toolkit.
- [Qt for Python: QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html)  
  Tra cứu thread affinity, mẫu worker object, vòng đời luồng và các lưu ý khi dùng `QThread`.
