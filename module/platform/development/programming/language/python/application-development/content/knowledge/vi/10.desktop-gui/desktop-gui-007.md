# Dùng QObject và QThread để báo tiến độ, hủy tác vụ và dừng ứng dụng Qt đúng vòng đời

> **Trọng tâm bài học:** Tách tác vụ dài khỏi GUI bằng worker `QObject` chạy trong `QThread`, rồi dùng signal để báo tiến độ và kết quả về cửa sổ. **Nguyên tắc cốt lõi:** Hủy là yêu cầu hợp tác tại điểm an toàn, còn đóng ứng dụng phải giữ event loop GUI sống đến khi luồng hoàn tất quy trình dọn dẹp.

## Mục tiêu học tập

- Phân biệt thread affinity của worker, đối tượng `QThread` và luồng GUI để đặt công việc đúng nơi.
- Thiết kế giao thức signal cho tiến độ, thành công, hủy, lỗi và kết thúc mà không truy cập widget từ worker.
- Cài đặt hủy hợp tác bằng interruption và xác định giới hạn độ trễ theo từng đơn vị công việc.
- Tổ chức đóng cửa sổ bất đồng bộ, giữ tham chiếu và giải phóng đối tượng theo đúng vòng đời Qt.
- Kiểm chứng các đường hoàn tất, hủy, lỗi và chạy lại bằng kết quả quan sát được.

Một ứng dụng desktop không chỉ cần chạy đúng phép tính. Khi đang nhập dữ liệu, băm tệp hoặc gọi một dịch vụ chậm, cửa sổ vẫn phải vẽ lại, nút Hủy vẫn phải có tác dụng và thao tác đóng cửa sổ không được làm tiến trình treo hoặc phá hỏng dữ liệu đang ghi.

Trong ứng dụng Python dùng Qt, một mô hình phù hợp là để giao diện ở luồng chính, đặt công việc vào một `QObject` riêng rồi chuyển đối tượng đó sang `QThread`. Bài này dùng PySide6, tức bộ binding Python cho Qt 6. Nếu dùng PyQt6, ý tưởng về luồng và vòng đời không đổi, nhưng tên khai báo signal/slot cần đổi tương ứng.

Sau bài học, bạn cần phân biệt được ba việc thường bị nhầm là một: **yêu cầu hủy công việc**, **kết thúc vòng lặp sự kiện của luồng**, và **giải phóng đối tượng sau khi luồng đã hoàn tất**.

## 1. Vì sao gọi hàm chậm trực tiếp từ nút bấm làm treo giao diện?

Qt xử lý sự kiện chuột, bàn phím, vẽ cửa sổ và phần lớn signal gửi đến giao diện qua vòng lặp sự kiện của luồng GUI. Nếu một slot của nút bấm chiếm luồng này trong nhiều giây, Qt không có cơ hội xử lý các sự kiện tiếp theo.

```python
# Không phù hợp cho công việc dài trên luồng GUI.
def on_start_clicked(self):
    for item in many_items:
        process_item(item)
        self.progress_bar.setValue(item.index)
```

Ngay cả khi `setValue()` được gọi nhiều lần, màn hình có thể chỉ cập nhật sau khi vòng lặp kết thúc. Sự kiện bấm Hủy cũng đang xếp hàng nên không được xử lý kịp.

Gọi `QApplication.processEvents()` trong vòng lặp không phải cách sửa mặc định. Nó mở cửa cho các sự kiện khác chạy chen vào khi trạng thái ứng dụng đang thay đổi dở dang, chẳng hạn người dùng bấm Chạy lần nữa hoặc đóng cửa sổ giữa một thao tác. Cách tổ chức rõ ràng hơn là tách công việc khỏi GUI và xác định rành mạch quyền sở hữu, tín hiệu và trạng thái.

`QThread` hữu ích với công việc I/O chờ đĩa, mạng, cơ sở dữ liệu, hoặc thư viện native có cơ chế thực thi thích hợp. Nó không mặc nhiên làm phép tính Python thuần chạy song song trên nhiều lõi. Với CPython có GIL, tác vụ CPU-bound nặng thường nên dùng tiến trình riêng hoặc thư viện có khả năng giải phóng GIL. Dù chọn cơ chế nào, giao diện vẫn cần giao thức tiến độ, hủy và kết thúc.

## 2. Phân biệt đối tượng QThread với luồng mà nó quản lý

Một cấu trúc thường dùng gồm:

| Thành phần | Nơi thuộc về trong ví dụ | Trách nhiệm |
|---|---|---|
| `QApplication`, cửa sổ, widget | Luồng GUI | Nhận thao tác, hiển thị trạng thái và kết quả |
| Đối tượng `QThread` | Luồng GUI, nơi tạo nó | Quản lý việc khởi chạy và kết thúc luồng nền |
| Đối tượng worker kế thừa `QObject` | Chuyển sang luồng nền bằng `moveToThread()` | Thực hiện công việc, phát tín hiệu |
| Slot cập nhật giao diện | Luồng GUI | Nhận dữ liệu từ worker và sửa widget |

**Thread affinity** là sự gắn một `QObject` với một luồng để Qt biết nơi phân phối các sự kiện và lời gọi queued đến đối tượng đó. Nó không có nghĩa mọi lời gọi hàm Python trên đối tượng đều tự chuyển sang luồng ấy.

```python
worker.moveToThread(thread)

# Sai kỳ vọng: gọi hàm trực tiếp vẫn chạy tại luồng đang gọi.
worker.run()

# Mô hình đúng: kết nối trước, rồi khởi chạy QThread.
thread.started.connect(worker.run)
thread.start()
```

Đối tượng `QThread` không tự chuyển sang luồng nền mà nó tạo ra. Vì vậy, thêm một slot xử lý công việc vào một lớp con của `QThread` rồi gọi nó qua queued signal có thể khiến slot chạy tại luồng tạo đối tượng, không phải nơi bạn dự đoán. Kế thừa `QThread` và cài đặt `run()` là một mô hình khác hợp lệ, nhưng không nên trộn lẫn với mô hình worker-object đang học ở đây.

Worker được chuyển luồng phải không có parent. Không tạo worker bằng `Worker(self)` nếu `self` là cửa sổ, rồi mới gọi `moveToThread()`. Cũng không đặt parent của worker là đối tượng `QThread`: đối tượng quản lý này vẫn thuộc luồng GUI. Trong ví dụ, worker không có parent và được giải phóng theo tín hiệu kết thúc của luồng.

### Tín hiệu là biên giao tiếp, không phải quyền dùng chung widget

Với kết nối tự động mặc định, nếu một signal được phát từ luồng nền và receiver là một `QObject` thuộc GUI, Qt xếp lời gọi vào hàng đợi sự kiện của GUI. Worker phát dữ liệu; slot của cửa sổ nhận dữ liệu và cập nhật widget.

```python
class Worker(QObject):
    progress = Signal(int, int)  # số đơn vị đã xong, tổng số đơn vị

# Trong lớp cửa sổ:
@Slot(int, int)
def on_progress(self, done, total):
    self.progress_bar.setRange(0, total)
    self.progress_bar.setValue(done)
```

Không dùng kết nối `DirectConnection` để ép một slot sửa widget chạy ngay từ worker. Cũng tránh lambda chứa thao tác GUI khi cần dựa vào thread affinity của receiver; một phương thức `@Slot` trên chính đối tượng cửa sổ làm biên luồng rõ ràng hơn.

Với signal mang đối tượng Python, đừng mặc định Qt tạo bản sao sâu của dữ liệu. Nếu worker phát một danh sách rồi tiếp tục sửa chính danh sách đó, GUI có thể thấy dữ liệu thay đổi ngoài ý muốn. Ưu tiên giá trị bất biến, bản sao thích hợp hoặc một kết quả chỉ được chuyển giao khi worker không còn sửa nó.

## 3. Thiết kế giao thức tiến độ và kết quả trước khi chạy

Một worker nên có hợp đồng nhỏ, không chứa chi tiết widget:

```text
progress(done, total)  -> cập nhật tiến độ, có thể phát nhiều lần
completed(result)     -> hoàn tất nghiệp vụ thành công
cancelled(done)       -> đã quan sát yêu cầu hủy và dừng ở điểm an toàn
failed(message)       -> thất bại nghiệp vụ hoặc lỗi xử lý
finished()            -> luôn phát một lần khi run() thoát
```

`finished()` của worker và `finished` của `QThread` có ý nghĩa khác nhau:

- Worker báo `finished()` nghĩa là phần việc của nó đang kết thúc. Tín hiệu này được dùng để yêu cầu luồng thoát vòng lặp sự kiện.
- `QThread.finished` báo phần thực thi của luồng đã kết thúc. Đây là điểm dọn worker và hoàn trả trạng thái quản lý luồng cho cửa sổ.

Không bật lại nút Chạy ngay khi nhận `completed`, `cancelled` hoặc `failed`. Kết quả nghiệp vụ có thể đã có nhưng `QThread` cũ vẫn đang đi qua các bước kết thúc. Chỉ cho phép lượt chạy mới khi bộ điều khiển đã nhận `QThread.finished` và xóa các tham chiếu lượt cũ.

Sơ đồ sau phân biệt kết quả nghiệp vụ với bước kết thúc luồng. Mọi nhánh đều phải hội tụ về dọn dẹp; không nhánh nào được bật Chạy trực tiếp từ kết quả nghiệp vụ.

```mermaid
flowchart TD
    A["GUI tạo worker không parent và QThread"] --> B["moveToThread, nối signal rồi start"]
    B --> C["Worker kiểm tra đầu vào và chạy từng đơn vị"]
    C --> D{"Kết quả công việc?"}
    D -->|Hoàn tất| E["completed: giao kết quả cho GUI"]
    D -->|Quan sát cờ hủy| F["cancelled: báo phần đã xử lý"]
    D -->|Ngoại lệ| G["failed: báo lỗi cho GUI"]
    E --> H["finally phát worker.finished"]
    F --> H
    G --> H
    H --> I["quit yêu cầu event loop luồng thoát"]
    I --> J["QThread.finished: deleteLater và bỏ tham chiếu"]
    J --> K{"GUI đang chờ đóng?"}
    K -->|Có| L["Đóng lại cửa sổ"]
    K -->|Không| M["Cho phép lượt chạy mới"]
```

### Tiến độ phải có đơn vị xác định

Có thể đo bằng số bản ghi, số tệp, số byte hoặc số bước, nhưng `done` và `total` phải cùng đơn vị. Đã đọc 40 trong 100 tệp không nhất thiết tương đương đã làm 40% thời gian nếu kích thước tệp rất khác nhau.

- Khi biết tổng công việc: dùng thanh tiến độ xác định và giá trị tăng theo công việc đã hoàn thành.
- Khi chưa biết tổng: dùng `progress_bar.setRange(0, 0)` cho trạng thái bận; hiển thị thêm số lượng đã xử lý nếu hữu ích.
- Không phát signal cho mọi byte hoặc mọi vòng lặp cực ngắn. Hàng đợi GUI có thể ngập các bản cập nhật lỗi thời. Giới hạn theo số đơn vị hoặc thời gian, chẳng hạn khoảng một lần mỗi 50–100 ms, rồi luôn gửi cập nhật cuối.

Ví dụ phía dưới dùng tổng công việc cố định, mỗi đơn vị mất thời gian gần nhau và phát tiến độ sau mỗi năm đơn vị. Đây là mô phỏng có chủ ý, không phải khẳng định mọi tác vụ đều có tiến độ tuyến tính.

## 4. Hủy hợp tác: gửi yêu cầu và để worker tự dừng

`QThread.requestInterruption()` đặt yêu cầu ngắt; nó không ném ngoại lệ vào worker và không tự chấm dứt hàm đang chạy. Worker phải định kỳ kiểm tra `QThread.currentThread().isInterruptionRequested()` rồi tự rời công việc ở điểm an toàn.

```python
thread = QThread.currentThread()

for item in items:
    if thread.isInterruptionRequested():
        # Đóng tài nguyên, xử lý phần việc dở dang theo hợp đồng rồi thoát.
        return
    process_one_bounded_unit(item)
```

`requestInterruption()` là lời gọi được thiết kế để có thể gửi từ luồng khác. Tuy nhiên, tính kịp thời của việc hủy phụ thuộc vào thời điểm worker kiểm tra cờ. Nếu một thao tác mạng chặn 60 giây, kiểm tra cờ trước thao tác đó không làm nó trở về sớm hơn. Cần timeout hữu hạn, API có khả năng hủy, hoặc chia nhỏ thao tác nếu thư viện cho phép.

### Vì sao signal gọi worker.cancel() có thể không hoạt động?

Giả sử `worker.run()` là một vòng lặp dài đang chiếm luồng worker. Nếu nút Hủy phát signal nối đến `worker.cancel` qua queued connection, slot hủy chỉ chạy khi vòng lặp sự kiện của worker có cơ hội lấy sự kiện kế tiếp. Trong lúc `run()` chưa trả về, yêu cầu hủy có thể chỉ nằm trong hàng đợi.

Không khắc phục bằng cách gọi trực tiếp một phương thức worker bất kỳ từ GUI rồi tùy tiện sửa trạng thái chung. Nếu chọn một cờ chia sẻ riêng, phải dùng cơ chế đồng bộ phù hợp và quy định rõ dữ liệu được đọc/ghi giữa các luồng. Với ví dụ một công việc đồng bộ dài trong một luồng, cờ interruption sẵn có của `QThread` đơn giản hơn.

Một kiến trúc khác là worker xử lý từng mẩu ngắn, trả quyền điều khiển về event loop giữa các mẩu bằng timer hoặc sự kiện. Khi đó slot hủy queued có thể được xử lý bình thường. Không nên trộn hai kiến trúc mà quên worker đang có hay không có cơ hội xử lý sự kiện.

### Hủy khác với cưỡng bức kết thúc

| Thao tác | Ý nghĩa | Không đảm bảo điều gì? |
|---|---|---|
| `requestInterruption()` | Gửi cờ yêu cầu dừng hợp tác | Không dừng ngay hàm đang chạy |
| `quit()` | Yêu cầu event loop của luồng thoát | Không cắt ngang một slot dài |
| `wait()` | Chặn luồng gọi cho đến khi luồng kia kết thúc hoặc hết hạn chờ | Không tự tạo yêu cầu hủy |
| `terminate()` | Cưỡng bức dừng luồng ở thời điểm bất kỳ | Không bảo đảm `finally`, đóng tệp, nhả khóa hoặc nhất quán dữ liệu |

Không dùng `terminate()` làm đường xử lý bình thường cho nút Hủy hoặc nút Đóng. Khi một thư viện có thể treo vô hạn và không hỗ trợ hủy, nên cân nhắc cô lập nó trong tiến trình riêng thay vì hứa rằng có thể dừng an toàn một thread tùy ý.

## 5. Ví dụ hoàn chỉnh: tiến độ, Hủy và đóng cửa sổ khi đang chạy

Ví dụ mô phỏng xử lý 300 đơn vị, mỗi đơn vị chờ 20 ms để thấy rõ tương tác. Chỉ worker chờ; luồng GUI không ngủ. Trong ứng dụng thật, thay phần mô phỏng bằng một đơn vị I/O hoặc xử lý có thời gian bị chặn hợp lý.

Dùng môi trường ảo của dự án và cài PySide6 bằng phiên bản Python mà gói này hỗ trợ:

```bash
python -m pip install PySide6
python main.py
```

Mã sau dùng cú pháp chú thích kiểu của Python 3.10 trở lên. Lưu thành `main.py`:

```python
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class BatchWorker(QObject):
    progress = Signal(int, int)
    completed = Signal(int)
    cancelled = Signal(int)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, total: int):
        # Không có parent: đối tượng này sẽ được moveToThread().
        super().__init__()
        self._total = total

    @Slot()
    def run(self) -> None:
        done = 0
        thread = QThread.currentThread()

        try:
            if self._total <= 0:
                raise ValueError("Tổng số đơn vị phải lớn hơn 0")

            self.progress.emit(0, self._total)

            for _ in range(self._total):
                if thread.isInterruptionRequested():
                    self.cancelled.emit(done)
                    return

                # Mô phỏng MỘT đơn vị công việc, không phải mã nghiệp vụ.
                # Không có QWidget nào được truy cập trong worker.
                time.sleep(0.02)
                done += 1

                if done % 5 == 0 or done == self._total:
                    self.progress.emit(done, self._total)

            self.completed.emit(done)

        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")

        finally:
            # Chạy cả khi thành công, return do hủy hoặc phát sinh lỗi.
            self.finished.emit()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Batch worker với QObject và QThread")
        self.resize(520, 150)

        self._thread: QThread | None = None
        self._worker: BatchWorker | None = None
        self._closing = False

        self.status_label = QLabel("Sẵn sàng")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 300)
        self.progress_bar.setValue(0)

        self.start_button = QPushButton("Chạy")
        self.cancel_button = QPushButton("Hủy")
        self.cancel_button.setEnabled(False)

        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.cancel_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)
        layout.addLayout(buttons)

        self.start_button.clicked.connect(self.start_job)
        self.cancel_button.clicked.connect(self.cancel_job)

    @Slot()
    def start_job(self) -> None:
        # Chặn cả lượt đang chạy lẫn lượt còn đang dọn luồng.
        if self._thread is not None or self._closing:
            return

        total = 300
        thread = QThread(self)
        worker = BatchWorker(total)
        worker.moveToThread(thread)

        # Giữ tham chiếu Python trong suốt vòng đời của lượt chạy.
        self._thread = thread
        self._worker = worker

        thread.started.connect(worker.run)
        worker.progress.connect(self.on_progress)
        worker.completed.connect(self.on_completed)
        worker.cancelled.connect(self.on_cancelled)
        worker.failed.connect(self.on_failed)

        # Công việc xong mới yêu cầu event loop của QThread thoát.
        worker.finished.connect(thread.quit)

        # Mẫu dọn đối tượng theo vòng đời của luồng.
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self.on_thread_finished)
        thread.finished.connect(thread.deleteLater)

        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(0)
        self.status_label.setText("Đang xử lý…")
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)

        thread.start()

    @Slot()
    def cancel_job(self) -> None:
        if self._thread is None:
            return

        self._thread.requestInterruption()
        self.cancel_button.setEnabled(False)
        self.status_label.setText("Đã yêu cầu hủy, đang chờ điểm dừng an toàn…")

    @Slot(int, int)
    def on_progress(self, done: int, total: int) -> None:
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(done)

    @Slot(int)
    def on_completed(self, done: int) -> None:
        if not self._closing:
            self.status_label.setText(f"Hoàn tất {done} đơn vị.")

    @Slot(int)
    def on_cancelled(self, done: int) -> None:
        self.progress_bar.setValue(done)
        if not self._closing:
            self.status_label.setText(f"Đã hủy sau {done} đơn vị.")

    @Slot(str)
    def on_failed(self, message: str) -> None:
        if not self._closing:
            self.status_label.setText(f"Lỗi: {message}")
        else:
            # Ứng dụng thật nên ghi chi tiết vào hệ thống log.
            print(f"Lỗi khi đang đóng ứng dụng: {message}", file=sys.stderr)

    @Slot()
    def on_thread_finished(self) -> None:
        # Không dùng worker nữa: nó đã được lên lịch giải phóng.
        self._worker = None
        self._thread = None
        self.cancel_button.setEnabled(False)
        self.start_button.setEnabled(not self._closing)

        if self._closing:
            # closeEvent() lần này không còn luồng cần chờ.
            self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._thread is not None:
            self._closing = True
            self.start_button.setEnabled(False)
            self.cancel_button.setEnabled(False)
            self.status_label.setText("Đang dừng công việc trước khi đóng…")
            self._thread.requestInterruption()
            # Giữ cửa sổ và GUI event loop sống để nhận tín hiệu kết thúc.
            event.ignore()
            return

        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
```

### Các điểm cần đọc trong mã

1. Worker không biết cửa sổ có thanh tiến độ hay nút nào. Nó chỉ biết dữ liệu đầu vào và các signal.
2. Toàn bộ kết nối được thiết lập trước `thread.start()`. Một công việc rất ngắn cũng có thể kết thúc gần như ngay sau khi khởi chạy.
3. `_thread` và `_worker` là thuộc tính của cửa sổ, không chỉ là biến cục bộ. Không để wrapper Python bị thu hồi trong khi công việc vẫn đang chạy.
4. Mỗi lượt tạo worker và thread mới. Ví dụ không tái sử dụng đối tượng đang chờ giải phóng, cũng không cần tự đặt lại cờ hủy của một lượt trước.
5. `finished.emit()` nằm trong `finally`. Ngoại lệ hoặc nhánh `return` do hủy không bỏ qua yêu cầu dọn luồng.
6. Sau khi bấm Hủy, ứng dụng hiển thị đang chờ và khóa nút Hủy. Nó không tự tuyên bố công việc đã hủy trước khi worker xác nhận.
7. Khi yêu cầu hủy đến rất sát lúc hoàn thành, kết quả có thể vẫn là hoàn tất. Ví dụ chỉ kiểm tra trước mỗi đơn vị; nếu đơn vị cuối đã bắt đầu thì nó được phép hoàn thành. Đây là một hợp đồng hủy hợp tác, không phải lỗi cần dùng `terminate()` để sửa.

Trong ví dụ, một lần kiểm tra cách lần kế tiếp khoảng thời gian thực hiện một đơn vị mô phỏng. Đây không phải cam kết thời gian thực: lập lịch hệ điều hành, tải máy và thao tác nghiệp vụ thật đều ảnh hưởng độ trễ.

## 6. Đóng ứng dụng là một quy trình bất đồng bộ

Một sai lầm phổ biến là đóng cửa sổ ngay, rồi hy vọng destructor sẽ dừng tất cả:

```python
# Không dùng làm quy trình đóng cho một worker đang chạy.
def closeEvent(self, event):
    self._thread.quit()
    event.accept()
```

`quit()` không cắt ngang công việc đồng bộ đang chạy. Nếu parent bị hủy trong khi đối tượng `QThread` con vẫn quản lý một luồng hoạt động, ứng dụng có thể gặp thông báo như `QThread: Destroyed while thread is still running` và kết thúc bất thường.

Ví dụ hoàn chỉnh dùng quy trình sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant G as Cửa sổ / GUI
    participant W as Worker
    participant T as QThread
    U->>G: Đóng cửa sổ
    G->>T: requestInterruption()
    Note over G: ignore closeEvent, giữ GUI event loop
    W->>T: Kiểm tra isInterruptionRequested()
    W-->>G: cancelled(done)
    W-->>T: worker.finished -> quit()
    T-->>W: thread.finished -> deleteLater()
    T-->>G: thread.finished
    Note over G: Xóa tham chiếu, đóng lại cửa sổ
```

Điểm quan trọng là giữ event loop GUI chạy trong thời gian chờ. Các signal kết quả và một số lời gọi quản lý luồng cần được GUI xử lý. Nếu GUI gọi `wait()` vô hạn ngay khi đóng cửa sổ, vừa làm giao diện đứng, vừa có thể chặn chính một lời gọi queued cần thiết để luồng thoát.

Không dùng chuỗi sau như một công thức luôn đúng:

```python
thread.requestInterruption()
thread.wait()  # Có thể đứng GUI; còn có thể đợi luồng chưa được yêu cầu quit.
```

`wait()` có vai trò khi cần đồng bộ kết thúc thực sự, chẳng hạn ở một tầng shutdown có kiểm soát và không phải giữ giao diện tương tác. Phải xét kỹ event loop, loại kết nối và timeout; không gọi từ chính luồng đang được chờ. Nếu chờ có timeout mà chưa xong, điều đó **không** cho phép phá hủy một `QThread` vẫn đang chạy.

Một chi tiết nâng cao: `QThread.finished` là mốc kết thúc phía Qt nhưng một số công đoạn cuối như hủy dữ liệu thread-local có thể còn diễn ra sau tín hiệu đó. Nếu hợp đồng hệ thống yêu cầu đợi mọi hiệu ứng của luồng hoàn tất, cần cơ chế đồng bộ bằng `wait()` được đặt ở tầng phù hợp. Mẫu giao diện trong bài dùng `finished` để hoàn trả trạng thái và cơ chế `deleteLater` theo vòng đời Qt, không thực hiện một phép join chặn GUI.

### Bao phủ mọi đường thoát mà ứng dụng cung cấp

Ví dụ chỉ có một cửa sổ và thao tác đóng thông thường. Nếu thêm menu Thoát, phím tắt hoặc biểu tượng khay hệ thống, hãy hướng chúng vào cùng bộ điều khiển shutdown, thay vì gọi `app.quit()` ngay và bỏ qua `closeEvent`.

Với nhiều worker hoặc nhiều cửa sổ, bộ điều khiển trung tâm cần yêu cầu hủy tất cả, đếm số luồng còn sống và chỉ kết thúc GUI khi chúng đã đi qua quy trình dọn dẹp. Không coi `aboutToQuit` là nơi bắt đầu một chuỗi bất đồng bộ dài vốn còn cần event loop tiếp tục chạy.

Không ứng dụng nào bảo đảm dọn sạch khi bị hệ điều hành cưỡng bức kết thúc hoặc mất điện. Dữ liệu quan trọng cần thêm giao dịch, ghi tạm và khôi phục, không chỉ một `closeEvent` tốt.

## 7. deleteLater(), tài nguyên và quyền sở hữu

`deleteLater()` yêu cầu Qt giải phóng `QObject` ở thời điểm phù hợp với vòng lặp sự kiện và luồng sở hữu. Nó không đồng nghĩa với `del` trong Python, cũng không có nghĩa xóa đối tượng lập tức tại dòng gọi.

Trong mẫu worker-object:

```python
worker.finished.connect(thread.quit)
thread.finished.connect(worker.deleteLater)
thread.finished.connect(thread.deleteLater)
```

Kết nối từ `QThread.finished` đến `worker.deleteLater` là mẫu dọn worker khi luồng kết thúc. Qt xử lý việc xóa hoãn lại liên quan đến giai đoạn này; không cần ép GUI xóa trực tiếp một worker thuộc luồng khác.

Về phía Python, sau `thread.finished`, cửa sổ bỏ `_worker` và `_thread` để không giữ wrapper của lượt đã xong. Không gọi phương thức worker sau điểm ấy: wrapper Python có thể còn được tham chiếu ở đâu đó trong khi đối tượng C++ bên dưới đã bị hủy.

### Tài nguyên nghiệp vụ phải được đóng trước tín hiệu kết thúc

`deleteLater()` không thay cho quy trình đóng tệp, commit/rollback hoặc kết thúc phiên làm việc đúng cách. Worker nên tự quản lý tài nguyên bằng context manager hoặc `try/finally` trong công việc của nó.

- Tạo và dùng kết nối cơ sở dữ liệu trong luồng được thư viện cho phép. Đừng truyền một connection được tạo ở GUI sang worker rồi giả định có thể dùng xuyên luồng.
- Với `QTimer`, `QTcpSocket` và các đối tượng phụ thuộc event loop, phải tạo/dùng chúng trong luồng phù hợp và để luồng đó có cơ hội xử lý sự kiện. Một slot dài chiếm luồng không phù hợp để vừa chờ timer nội bộ hoạt động vừa mong timer giúp hủy nó.
- Nếu worker có `QObject` con, đặt parent đúng để chúng cùng di chuyển hoặc được dọn theo worker. Không chuyển widget hoặc tài nguyên GUI sang worker.
- Nếu tác vụ ghi dữ liệu, xác định trước kết quả hủy: rollback toàn bộ, giữ các bản ghi đã commit, hay giữ tệp tạm để tiếp tục? Signal `cancelled` phải phù hợp với thực tế đó.

Ví dụ với việc xuất báo cáo, một hợp đồng hợp lý là ghi vào tệp tạm, chỉ công bố tệp cuối sau khi ghi xong; khi hủy thì đóng và xóa tệp tạm. Nếu đã công bố kết quả cuối trước khi quan sát yêu cầu hủy, ứng dụng nên báo hoàn tất, không vừa giữ kết quả thành công vừa nói đã rollback.

## 8. Chuyển từ mô phỏng sang một tác vụ đọc tệp

Thay `time.sleep()` bằng một hàm đọc hết tệp rất lớn sẽ làm điểm hủy trở nên quá thưa. Có thể đọc theo khối và đặt điểm kiểm tra giữa các lần đọc. Hàm dưới không truy cập GUI; worker có thể gọi nó trong `run()`.

```python
import hashlib
from pathlib import Path


class JobCancelled(Exception):
    pass


def sha256_with_cancellation(path: Path, report_progress) -> str:
    thread = QThread.currentThread()
    digest = hashlib.sha256()
    done = 0

    with path.open("rb") as source:
        while True:
            if thread.isInterruptionRequested():
                raise JobCancelled()

            block = source.read(1024 * 1024)
            if not block:
                break

            digest.update(block)
            done += len(block)
            report_progress(done)

    return digest.hexdigest()
```

Khi tích hợp, worker phải bắt `JobCancelled` **trước** `except Exception`, phát `cancelled` thay vì báo lỗi, và vẫn phát `finished` trong `finally`. Vì kết quả băm là chuỗi, signal kết quả cũng cần đổi thành kiểu thích hợp, không giữ `completed = Signal(int)` của ví dụ đếm đơn vị.

Cần chú ý thêm:

- Callback `report_progress` được gọi trong luồng worker. Nó chỉ nên phát signal hoặc thu thập số liệu, không chạm widget.
- Giới hạn tần suất callback phát signal theo thời gian. Với đĩa nhanh, mỗi khối 1 MiB vẫn có thể tạo quá nhiều cập nhật.
- Số byte có thể vượt miền giá trị của `Signal(int)` hoặc thanh tiến độ với tệp rất lớn. Có thể tính phần trăm trong worker bằng số nguyên Python rồi phát `Signal(int)` trong khoảng 0–100, đồng thời phát thông tin byte qua kiểu dữ liệu phù hợp nếu cần.
- Tệp rỗng có tổng byte bằng 0 nhưng vẫn là đầu vào hợp lệ. Không chia cho 0 khi tính phần trăm; báo hoàn tất theo trạng thái kết quả.
- Nếu dùng kích thước tệp để tính tổng, phải xác định giả định tệp không thay đổi trong lúc đọc hoặc xử lý trường hợp kích thước thay đổi. Kích thước lấy trước không phải một ảnh chụp nội dung nhất quán.
- Đọc theo khối chỉ giới hạn phần công việc giữa hai điểm kiểm tra trong điều kiện I/O trở về. Một lệnh đọc trên hệ thống lưu trữ gặp sự cố vẫn có thể bị chặn. Không quảng bá kích thước khối như một bảo đảm hủy tuyệt đối.

Với API mạng, cùng nguyên tắc này áp dụng cho timeout kết nối/đọc, xử lý theo trang hoặc theo khối và đóng phiên trong `finally`. Với tác vụ cơ sở dữ liệu, còn phải cân nhắc timeout truy vấn, khả năng hủy của driver và ranh giới giao dịch.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách tổ chức lại |
|---|---|---|
| Nhấn Chạy nhưng cửa sổ vẫn đứng | Gọi trực tiếp `worker.run()` hoặc còn làm việc nặng trong slot GUI | Kết nối rồi `thread.start()`; chuyển phần nặng vào worker |
| Nút Hủy không có tác dụng | Hủy queued đang chờ sau slot dài, hoặc không kiểm tra cờ | Dùng interruption và điểm kiểm tra; đặt timeout cho I/O |
| Đóng cửa sổ gây lỗi thread còn chạy | Chấp nhận đóng trước khi worker dừng | Trì hoãn đóng, yêu cầu hủy, đợi `thread.finished` bất đồng bộ |
| Chạy lại gây lỗi đối tượng đã bị xóa | Giữ và dùng lại wrapper của worker đã `deleteLater()` | Mỗi lượt tạo đối tượng mới, xóa tham chiếu sau kết thúc |
| Không chuyển được worker sang thread | Worker có parent ở GUI | Tạo worker không parent; quản lý vòng đời bằng kết nối kết thúc |
| Lỗi timer/socket thuộc luồng khác | Tạo, điều khiển tài nguyên sai affinity | Tạo/dùng trong đúng luồng; chọn mô hình có event loop phù hợp |
| Đã hủy nhưng dữ liệu vẫn có một phần | Nhầm hủy luồng với rollback nghiệp vụ | Định nghĩa giao dịch, checkpoint hoặc tệp tạm rõ ràng |
| Thanh tiến độ trễ hàng giây | Phát signal quá dày | Gộp cập nhật; gửi dữ liệu nhỏ, bất biến và có đơn vị |

Đừng dùng `try/except: pass` để giấu lỗi vòng đời. Lỗi nghiệp vụ nên được báo cho người dùng bằng thông điệp phù hợp và ghi chi tiết phục vụ chẩn đoán. Lỗi quản lý luồng cần sửa ở thiết kế sở hữu và trình tự kết thúc.

## 9. Kiểm thử hành vi, không chỉ kết quả cuối

Thực hiện từng tình huống dưới đây với ví dụ hoàn chỉnh. Mục tiêu là quan sát cả trạng thái giao diện lẫn việc tiến trình có kết thúc được hay không.

| Tình huống | Điều cần quan sát |
|---|---|
| Chạy đến hết | Cửa sổ vẫn kéo được; tiến độ tới 300; chỉ sau khi luồng dọn xong mới Chạy lại được |
| Hủy ở giữa | Giao diện chuyển sang đang chờ; sau đó báo số đơn vị đã xử lý; tiến độ không bị ép thành 100% |
| Bấm Hủy sát cuối | Chấp nhận kết quả hoàn tất nếu worker đã qua điểm hủy cuối; không phát đồng thời cả thành công lẫn hủy |
| Bấm Chạy liên tiếp | Chỉ có một lượt chạy; không tạo nhiều luồng ngoài ý muốn |
| Đóng khi đang chạy | Cửa sổ chờ ngắn để công việc dừng rồi tự đóng; không có cảnh báo phá hủy thread đang chạy |
| Chạy lại sau khi hủy | Tạo một cặp worker/thread mới và tiến độ bắt đầu lại |
| Lặp nhiều lượt chạy/hủy | Không tích lũy kết nối khiến slot nhận nhiều lần; không dùng lại đối tượng đã giải phóng |

Để quan sát nhánh lỗi, tạm thêm một `raise RuntimeError("Lỗi thử nghiệm")` trong worker sau một số đơn vị. Kỳ vọng: GUI nhận thông báo lỗi, `finally` vẫn phát tín hiệu kết thúc, nút Chạy được mở lại sau khi thread xong và cửa sổ vẫn đóng bình thường. Sau đó bỏ lỗi mô phỏng.

Một bài mở rộng hữu ích là cho chọn nhiều tệp và băm chúng. Trước khi viết giao diện, hãy trả lời: tổng tiến độ tính theo tệp hay byte, kết quả những tệp đã xong có được giữ sau khi hủy không, tệp đang băm có được phép thay đổi không và đường Thoát có đi qua cùng quy trình shutdown không.

## Bài thực hành

### Bài 1. Giao thức tiến độ cho lô ngắn

Đầu vào: worker xử lý 12 đơn vị, phát tiến độ ban đầu `(0, 12)`, sau mỗi 4 đơn vị và ở đơn vị cuối. Không có hủy hoặc lỗi. Hãy liệt kê các signal do worker phát theo thứ tự, nêu giá trị cuối trên thanh tiến độ và chỉ rõ tín hiệu nào cho phép bật lại nút Chạy. Phân biệt kết quả nghiệp vụ với các tín hiệu kết thúc vòng đời.

### Bài 2. Hủy tại ranh giới đơn vị

Đầu vào: lô có 10 đơn vị; worker chỉ kiểm tra interruption trước mỗi đơn vị. GUI yêu cầu hủy khi đơn vị thứ 4 đang xử lý. Giả sử đơn vị đó hoàn tất bình thường và không có ngoại lệ. Hãy xác định số đơn vị đã xong khi worker xác nhận hủy, trình tự hủy/dọn luồng và cách cập nhật thanh tiến độ nếu lần `progress` gần nhất mới báo 3. Không giả định có thể ngắt giữa đơn vị.

### Bài 3. Nhánh lỗi vẫn phải dọn luồng

Đầu vào: một hàm `process_one(index)` xử lý chỉ số từ 1 đến 8; lời gọi với chỉ số 3 ném `OSError("Không đọc được dữ liệu")`, hai lời gọi trước thành công. Viết phần thân `run()` cho worker có các signal giống ví dụ, với `self._total = 8`. Yêu cầu: đếm chỉ đơn vị đã xong, kiểm tra hủy trước mỗi đơn vị, phát `failed` khi lỗi, không phát `completed` hoặc `cancelled` sau lỗi và luôn phát `finished` đúng một lần. Giả sử `process_one` đã có sẵn và không truy cập GUI.

### Bài 4. Thiết kế shutdown cho hai tác vụ

Đầu vào: cửa sổ quản lý hai `QThread` A và B đang chạy; A quan sát hủy sau đơn vị hiện tại, B đang chờ I/O có timeout hữu hạn. Cả hai đều dùng worker có `finally` phát `finished` rồi yêu cầu `quit`; mỗi luồng đã nối `finished` với việc dọn đối tượng. Người dùng bấm Đóng rồi bấm Đóng thêm lần nữa trước khi B xong. Hãy đưa ra bảng chuyển trạng thái hoặc mã giả cho bộ điều khiển với tập `active_threads`, bảo đảm không tạo việc mới, không `wait()` chặn GUI, không đóng khi còn luồng hoạt động và xử lý lặp yêu cầu đóng an toàn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** Worker phát `progress(0, 12)`, `progress(4, 12)`, `progress(8, 12)`, `progress(12, 12)`, `completed(12)`, rồi `finished()`. GUI hiển thị 12/12; không phát hai lần ở mốc 12 dù nó vừa chia hết cho 4 vừa là mốc cuối. Chỉ slot xử lý `QThread.finished`, sau khi bỏ tham chiếu lượt cũ, mới bật Chạy vì kết quả thành công không chứng minh luồng đã dọn xong.

**Bài 2.** Đơn vị thứ 4 được làm xong nên `done = 4`. Trước đơn vị thứ 5, worker thấy interruption, phát `cancelled(4)` rồi thoát qua `finally` phát `finished()`. Kết nối yêu cầu `quit`, sau đó `QThread.finished` kích hoạt dọn worker/thread và bỏ tham chiếu. Slot `on_cancelled` đặt giá trị tiến độ thành 4/10 dù lần cập nhật trước mới là 3/10; không ép 100%. Cờ hủy không hoàn tác đơn vị thứ 4 và không tự ngắt I/O đang chạy.

**Bài 3.** Một cách cài đặt phần thân phương thức:

```python
@Slot()
def run(self) -> None:
    done = 0
    thread = QThread.currentThread()
    try:
        self.progress.emit(0, self._total)
        for index in range(1, self._total + 1):
            if thread.isInterruptionRequested():
                self.cancelled.emit(done)
                return
            process_one(index)
            done += 1
            self.progress.emit(done, self._total)
        self.completed.emit(done)
    except Exception as exc:
        self.failed.emit(f"{type(exc).__name__}: {exc}")
    finally:
        self.finished.emit()
```

Với đầu vào đã cho và không có hủy, các mốc tiến độ là 0, 1, 2; sau đó `failed` và `finished`. Tăng `done` sau lời gọi thành công giữ cho đơn vị lỗi không bị tính hoàn tất. `except` tách nhánh lỗi khỏi đường thành công; `finally` bao phủ cả `return` do hủy lẫn ngoại lệ. Phát sau mỗi đơn vị phù hợp với lô nhỏ này; với lô lớn cần gộp cập nhật.

**Bài 4.** Dùng ba trạng thái và giữ cả hai luồng trong `active_threads` đến khi nhận thông báo `QThread.finished` tương ứng:

| Trạng thái / sự kiện | Hành động | Trạng thái tiếp theo |
|---|---|---|
| Đang làm / Đóng | Đặt `closing = True`; khóa mọi đường tạo việc; yêu cầu interruption cho bản chụp tập luồng còn hoạt động; `event.ignore()` | Đang dừng |
| Đang dừng / Đóng lần nữa | Giữ `event.ignore()`, không tạo worker mới hay cưỡng bức dừng | Đang dừng |
| Đang dừng / A hoặc B phát `QThread.finished` | Bỏ đúng luồng khỏi tập và bỏ tham chiếu của lượt đó; không bật Chạy | Đang dừng nếu tập chưa rỗng |
| Đang dừng / Luồng cuối phát `QThread.finished` | Hoàn tất dọn tham chiếu rồi gọi lại `close()` | Sẵn sàng đóng |
| Sẵn sàng đóng / `closeEvent` | Tập rỗng nên `event.accept()` | Đã đóng |

Kết nối callback nên giữ định danh từng luồng ổn định để không xóa nhầm A thành B. Nếu luồng kết thúc trước yêu cầu đóng, callback cũng phải cập nhật tập ngay. B chỉ quan sát được hủy sau khi I/O trả về; timeout hữu hạn giúp tránh một lần chờ vô hạn nhưng không tạo cam kết shutdown tức thì. GUI vẫn xử lý sự kiện trong khi chờ, nên các lời gọi queued như `quit` có cơ hội được nhận.

</details>

## Câu hỏi tự kiểm tra

1. Đối tượng `QThread` tạo trong cửa sổ thuộc luồng nào? Vì sao điều này không đồng nghĩa worker cũng thuộc luồng đó sau `moveToThread()`?
2. Vì sao `worker.run()` gọi trực tiếp không tương đương `thread.start()` sau khi đã nối `thread.started`?
3. Vì sao queued signal nối tới `worker.cancel()` có thể không được xử lý trong lúc một slot dài đang chạy?
4. `requestInterruption()`, `quit()` và `wait()` khác nhau ở trách nhiệm nào? Thao tác nào tự đóng tệp đang mở trong worker?
5. Vì sao nhận `completed` chưa phải thời điểm an toàn để dùng lại worker cũ hoặc bật Chạy?
6. Với tệp rỗng hoặc tệp rất lớn, cần xử lý gì để thanh tiến độ không chia cho 0 hay tràn miền số nguyên của Qt?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự kiểm tra</summary>

1. Đối tượng quản lý `QThread` vẫn thuộc GUI là nơi tạo nó. Worker không có parent được chuyển affinity sang luồng nền; hai đối tượng có vai trò và nơi nhận sự kiện riêng, không tự đi cùng nhau vì một đối tượng quản lý đối tượng kia.
2. Lời gọi phương thức trực tiếp chạy trên luồng gọi. Kết nối signal/slot và `start()` mới thiết lập đường thực thi vào luồng nền; affinity không tự biến mọi lời gọi Python thành queued call.
3. Slot dài chưa trả quyền điều khiển về event loop của worker, nên queued slot hủy còn chờ. Cần cờ interruption được kiểm tra chủ động, hoặc thiết kế tác vụ thành các mẩu ngắn có trả quyền điều khiển.
4. Interruption gửi yêu cầu hợp tác, `quit()` yêu cầu event loop thoát, `wait()` chờ luồng kết thúc và có thể chặn luồng gọi. Không thao tác nào thay worker đóng tệp nghiệp vụ một cách có chủ đích; context manager hoặc `finally` mới đảm nhiệm việc đó.
5. `completed` chỉ báo thành công nghiệp vụ, còn `finally`, thoát event loop và dọn đối tượng vẫn cần hoàn tất. Chờ `QThread.finished`, bỏ tham chiếu cũ và tạo cặp mới ngăn dùng lại wrapper đã hoặc sắp bị xóa.
6. Tệp rỗng là đầu vào hợp lệ: dùng trạng thái hoàn tất thay vì tính `done / total` với `total = 0`. Với tệp lớn, tính phần trăm 0–100 bằng số nguyên Python trước khi phát sang `Signal(int)`/widget; nếu cần số byte chi tiết thì dùng kiểu truyền phù hợp vì miền số nguyên Qt hữu hạn.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận tất cả thao tác sửa widget nằm trong slot của đối tượng GUI, không nằm trong worker hoặc callback đọc tệp.
- [ ] Tạo worker không parent, gọi `moveToThread()` và nối đầy đủ signal trước `thread.start()`; không gọi trực tiếp `run()` từ GUI.
- [ ] Giữ tham chiếu worker/thread suốt lượt chạy và chặn Chạy khi lượt cũ chưa nhận `QThread.finished`.
- [ ] Kiểm tra interruption tại các ranh giới an toàn; đặt timeout hữu hạn cho API chặn có hỗ trợ timeout và ghi rõ giới hạn hủy còn lại.
- [ ] Kiểm thử thành công, hủy và lỗi đều chỉ phát một kết quả nghiệp vụ, đồng thời luôn phát worker `finished` trong `finally`.
- [ ] Xác định cùng một đơn vị cho `done`/`total`, gộp cập nhật dày và kiểm tra đầu vào rỗng hoặc vượt miền số nguyên của Qt.
- [ ] Xác nhận `quit`, `worker.deleteLater` và `thread.deleteLater` được nối đúng mốc; không gọi lại worker sau khi đã lên lịch giải phóng.
- [ ] Đóng tệp, xử lý commit/rollback hoặc tệp tạm trước khi worker báo kết thúc; kiểm tra trạng thái dữ liệu sau hủy.
- [ ] Cho mọi đường Đóng/Thoát qua cùng bộ điều khiển shutdown; giữ GUI event loop sống đến khi không còn luồng cần chờ.
- [ ] Lặp thử Chạy–Hủy–Chạy lại và Đóng liên tiếp: không nhân đôi kết nối, không cảnh báo thread còn chạy, không `terminate()` hay `wait()` vô hạn trong GUI.

## Kết luận

Một thiết kế Qt đáng tin cậy không dùng thread như một công tắc bật/tắt tùy ý. Nó dùng một hợp đồng rõ ràng: worker nhận đầu vào, phát tiến độ và một kết quả nghiệp vụ; GUI chỉ cập nhật widget trong luồng của mình; yêu cầu hủy được worker quan sát ở điểm an toàn; tài nguyên được đóng trước khi luồng kết thúc; cửa sổ chỉ rời đi sau khi các luồng do nó quản lý đã hoàn tất quy trình dọn dẹp.

Ba câu cần nhớ là: **interruption yêu cầu công việc dừng, quit yêu cầu event loop thoát, deleteLater giải phóng đối tượng đúng vòng đời**. Giữ riêng ba trách nhiệm này giúp ứng dụng Python desktop vừa phản hồi tốt vừa có thể đóng một cách có kiểm soát.

## Tài liệu tham khảo

1. [Qt for Python — QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html). Tra cứu worker-object, sự khác nhau giữa đối tượng quản lý và luồng thực thi, interruption, `quit()`, `wait()` và tín hiệu kết thúc.
2. [Qt for Python — QObject](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QObject.html). Tra cứu thread affinity, ràng buộc parent khi chuyển luồng và hành vi `deleteLater()`.
3. [Qt — Threads and QObjects](https://doc.qt.io/qt-6/threads-qobject.html). Đối chiếu giới hạn truy cập GUI, event loop và cách phân phối signal/slot giữa các luồng; tài liệu Qt nền áp dụng cho các khái niệm dùng trong PySide6.
4. [Qt for Python — Signals and Slots](https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html). Tra cứu khai báo `Signal`, trang trí `Slot` và lựa chọn kết nối trong mã Python.
