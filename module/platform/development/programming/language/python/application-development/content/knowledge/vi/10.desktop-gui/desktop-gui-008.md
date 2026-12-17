# Chẩn đoán cửa sổ treo, TclError, đối tượng Qt bị hủy và callback đến sau khi cửa sổ đóng

> **Trọng tâm bài học:** Chẩn đoán cửa sổ treo bằng stack, thread và thứ tự tạo–hủy widget, thay vì đoán lỗi từ thông báo cuối cùng. **Nguyên tắc cốt lõi:** Worker chỉ trả dữ liệu; luồng GUI kiểm tra danh tính tác vụ và trạng thái cửa sổ trước khi cập nhật, còn đường đóng phải dừng nguồn sự kiện và hoàn tất dọn dẹp mà không chặn event loop.

## Mục tiêu học tập

- Phân biệt callback chặn GUI, chờ I/O và deadlock qua bằng chứng stack của các thread.
- Truy ngược `TclError` và lỗi wrapper Qt đến widget, timer hoặc quan hệ sở hữu gây ra lỗi.
- Thiết kế kênh queue hoặc signal để worker trả dữ liệu mà không gọi widget trực tiếp.
- Xây dựng trình tự đóng có hủy hợp tác, quản lý timer và từ chối kết quả đến muộn.
- Kiểm chứng đường chạy bình thường, lỗi worker, đóng sớm và kết quả đảo thứ tự bằng tiêu chí quan sát cụ thể.

Một ứng dụng desktop có thể chạy đúng khi người dùng thao tác chậm nhưng lỗi ngay khi họ đóng cửa sổ trong lúc tải dữ liệu. Nút bấm không phản hồi, dòng `invalid command name` xuất hiện trong terminal, hoặc một nhãn Qt báo rằng đối tượng C++ đã bị xóa. Những hiện tượng này không nên được giải quyết bằng cách thêm `sleep()` hay bọc toàn bộ giao diện trong `try/except`.

Trong phát triển ứng dụng Python, giao diện thường đứng trước các công việc chậm hơn: đọc cơ sở dữ liệu, gọi API, xuất tệp hoặc chạy tác vụ nền. Bài học này tập trung vào việc tìm đúng nguyên nhân và thiết kế ranh giới giữa công việc nền với vòng đời cửa sổ. Hai thư viện minh họa là Tkinter và PySide6; ví dụ Qt dùng đúng tên `Signal`, `Slot` của PySide6, không trộn với tên API của PyQt.

## 1. Ba vòng đời cần phân biệt

Để hiểu lỗi, hãy tách ba thứ tưởng như là một:

1. **Vòng lặp sự kiện:** nhận sự kiện chuột, bàn phím, vẽ lại giao diện, chạy timer và gọi callback.
2. **Đối tượng Python:** biến, tham chiếu, closure và đối tượng do bộ thu gom rác của Python quản lý.
3. **Đối tượng giao diện bên dưới:** widget của Tcl/Tk hoặc đối tượng C++ của Qt. Vòng đời này không nhất thiết trùng với tham chiếu Python.

Một biến còn tồn tại không chứng minh widget mà nó đại diện vẫn còn dùng được. Tương tự, đóng một cửa sổ không chứng minh công việc nền và tất cả thông báo của công việc đó đã dừng.

Quy ước thiết kế xuyên suốt bài:

- Luồng giao diện sở hữu việc tạo, cập nhật và hủy widget.
- Worker nhận dữ liệu đầu vào và trả dữ liệu thuần, không giữ widget để sửa trực tiếp.
- Mỗi timer, worker và kết nối thông báo phải có chủ sở hữu chịu trách nhiệm dừng hoặc bỏ qua nó.
- Đóng cửa sổ là một chuyển trạng thái có kiểm soát, không chỉ là một lời gọi `destroy()` hoặc `close()`.

### Bản đồ triệu chứng ban đầu

| Triệu chứng | Giả thuyết cần kiểm tra trước | Bằng chứng hữu ích |
|---|---|---|
| Cửa sổ vẫn hiện nhưng không vẽ lại, không bấm được | Callback đang chiếm luồng GUI, chờ I/O hoặc chờ khóa | Stack của luồng GUI khi đang treo |
| Chỉ treo khi bấm đóng | Handler đóng gọi `join()`, `wait()` hoặc chờ một worker phụ thuộc GUI | Stack cả GUI và worker; thứ tự sự kiện đóng |
| `TclError: invalid command name ...` | Widget hoặc lệnh callback Tcl đã bị hủy nhưng vẫn có đường gọi đến | Tên lệnh trong lỗi, nơi tạo widget và nơi đăng ký timer |
| `RuntimeError: Internal C++ object ... already deleted` | Wrapper Python còn nhưng đối tượng Qt bên dưới đã bị hủy | Quan hệ cha–con, `deleteLater()`, thuộc tính xóa khi đóng |
| Kết quả tìm kiếm cũ đè lên kết quả mới | Nhiều tác vụ hoàn tất không theo thứ tự bắt đầu | Mã tác vụ trong log, mã yêu cầu hiện hành |
| Cửa sổ đã biến mất nhưng tiến trình vẫn chạy | Worker, executor hoặc tài nguyên chưa được kết thúc | Log kết thúc worker, danh sách thread, điểm chờ I/O |

Bảng này định hướng điều tra, không phải phép suy luận một-một. `TclError` còn có nhiều nguyên nhân không liên quan đến đa luồng.

## 2. Vì sao cửa sổ treo dù chương trình chưa thoát?

### Callback phải trả quyền điều khiển cho event loop

Trong mô hình sự kiện, một callback chạy quá lâu sẽ trì hoãn việc xử lý các sự kiện sau nó. Tkinter mô tả rõ mô hình này và khuyến nghị chia nhỏ công việc dài hoặc chuyển công việc sang luồng khác. Tkinter còn có cơ chế trung gian giữa Python thread và Tcl interpreter; không nên diễn đạt đơn giản rằng mọi lời gọi Tkinter từ thread khác đều luôn thất bại. Trong ứng dụng của bài, ta chủ động áp dụng quy ước dễ kiểm soát hơn: mọi thao tác Tkinter đều ở luồng tạo GUI. [Tài liệu Tkinter: mô hình luồng](https://docs.python.org/3/library/tkinter.html#threading-model).

Ví dụ sai trong một handler Tkinter:

```python
import time


def on_export_clicked():
    status_label.config(text="Đang xuất...")
    time.sleep(5)
    export_report()  # Có thể đọc nhiều dữ liệu hoặc ghi tệp lớn.
    status_label.config(text="Xong")
```

Nhãn có thể chưa kịp hiển thị “Đang xuất...” trước khi GUI bị chặn. Việc gán thuộc tính và việc màn hình thực sự được vẽ lại không phải cùng một thời điểm.

Các điểm chặn thường gặp:

- Gọi HTTP không đặt timeout; chờ máy chủ cơ sở dữ liệu hoặc ổ mạng.
- Đọc, giải nén, xử lý hay thêm vào bảng hàng chục nghìn bản ghi trong một lượt.
- `time.sleep()`, vòng `while` không nhường quyền điều khiển.
- `future.result()`, `thread.join()` hoặc `QThread.wait()` ngay trong callback GUI.
- Giữ khóa trong GUI rồi chờ worker đang cần chính khóa đó.

Chuyển sang worker không tự động chữa mọi vấn đề. Nếu worker gửi hàng trăm nghìn sự kiện cập nhật, GUI vẫn có thể bị quá tải. Hãy giới hạn tần suất thông báo, gộp tiến độ và xử lý một lượng hữu hạn dữ liệu ở mỗi lượt.

### Phân biệt chậm, bận và deadlock

- **Tác vụ bận:** stack thay đổi, CPU có thể cao, cuối cùng callback trả về. Cần giảm thời gian chiếm GUI.
- **Chờ I/O:** GUI nằm trong lời gọi mạng, cơ sở dữ liệu hoặc hệ thống tệp. Cần timeout và tách công việc khỏi GUI.
- **Deadlock:** các bên chờ lẫn nhau nên không bên nào tiến triển. Cần đổi quan hệ chờ, không chỉ tăng timeout.

Một vòng chờ nguy hiểm:

```text
GUI: bấm Đóng → join(worker) → chờ worker kết thúc
worker: gửi yêu cầu cho GUI → chờ GUI xử lý → mới kết thúc
```

Đối với Qt, chỉ riêng việc xử lý `thread.quit()` đang được xếp hàng ở GUI cũng có thể bị trì hoãn nếu GUI bị chặn. Thiết kế đúng là yêu cầu dừng rồi tiếp tục chạy event loop để nhận thông báo kết thúc.

### Vì sao không gọi update() liên tục?

Chèn `root.update()` hoặc `QApplication.processEvents()` vào vòng lặp dài có thể làm cửa sổ có vẻ sống lại, nhưng cho phép sự kiện mới chạy khi callback cũ chưa hoàn tất. Người dùng có thể đóng cửa sổ hoặc bắt đầu công việc khác ngay giữa một thao tác đang thay đổi trạng thái.

Đó là **tái nhập**: một đường xử lý đi vào ứng dụng khi các bất biến của đường xử lý trước chưa được khôi phục. Không dùng việc bơm sự kiện thủ công làm cách sửa mặc định. Với công việc ngắn có thể chia nhỏ, dùng nhiều lượt `after(..., callback)` hoặc timer Qt; với I/O dùng worker; với tính toán nặng thuần Python trên CPython có GIL, cân nhắc tiến trình riêng thay vì kỳ vọng thread tăng tốc CPU.

## 3. Thu thập bằng chứng trước khi thay kiến trúc

### Giữ lỗi nhìn thấy được

Khi phát triển, chạy ứng dụng từ terminal thay vì chỉ nhấp đôi vào tệp. Khi đóng gói không có console, cấu hình log vào vị trí người dùng được phép ghi. Không ghi token API, mật khẩu hoặc toàn bộ dữ liệu khách hàng để chẩn đoán GUI.

Log hữu ích nên có:

- Thời điểm, tên thread và tên sự kiện.
- Mã phiên cửa sổ, mã tác vụ hoặc mã yêu cầu.
- Trạng thái `OPEN`, `CLOSING`, `CLOSED`.
- Nơi tạo/hủy worker, nơi đăng ký/hủy timer.
- Traceback đầy đủ thay vì chỉ thông báo “Có lỗi”.

Ví dụ cấu hình cơ bản và đánh dấu thao tác tốn thời gian:

```python
import logging
from time import perf_counter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(threadName)s %(levelname)s %(message)s",
)


def log_operation(operation):
    started = perf_counter()
    logging.info("operation.start")
    try:
        return operation()
    finally:
        logging.info("operation.end elapsed=%.3fs", perf_counter() - started)
```

Đoạn này đo thời gian, không làm `operation` trở thành bất đồng bộ. Nếu log có `operation.start` mà không có `operation.end`, hãy lấy stack ở thời điểm đó để biết đang chờ ở đâu.

Với Tkinter, có thể đưa lỗi callback vào hệ thống log. Tích hợp sau khi đã tạo `root`:

```python
def report_tk_exception(exc_type, exc_value, traceback_obj):
    logging.error(
        "tk.callback.failed",
        exc_info=(exc_type, exc_value, traceback_obj),
    )


root.report_callback_exception = report_tk_exception
```

Hook này không bảo đảm bắt mọi thông báo Tcl ở tầng dưới và không thay thế việc truyền lỗi từ worker. Đối với Qt, ghi lỗi trong slot và chuyển lỗi worker qua signal; không dựa vào một `try/except` bao quanh `app.exec()` để bắt mọi lỗi callback.

### Lấy stack khi giao diện không phản hồi

`faulthandler.dump_traceback_later()` có thể lập lịch ghi stack Python mà không cần một timer GUI còn hoạt động. Ví dụ tích hợp quanh vòng lặp Tkinter, với `root` đã được tạo:

```python
import faulthandler

with open("gui-stacks.log", "a", encoding="utf-8") as trace_log:
    faulthandler.dump_traceback_later(
        10, repeat=True, file=trace_log
    )
    try:
        root.mainloop()
    finally:
        faulthandler.cancel_dump_traceback_later()
```

Đây là công cụ chẩn đoán: nó ghi theo chu kỳ kể cả lúc GUI không treo. Tệp phải còn mở trong thời gian lịch ghi còn hiệu lực. Với Qt, đặt `app.exec()` vào vị trí `root.mainloop()` tương ứng. Bật `-X faulthandler` hữu ích cho một số lỗi nghiêm trọng, nhưng riêng tùy chọn đó không tự tạo bản chụp stack định kỳ cho mọi trường hợp treo. [Tài liệu faulthandler](https://docs.python.org/3/library/faulthandler.html#dumping-the-tracebacks-after-a-timeout).

Đọc ít nhất hai bản chụp: GUI cứ đứng ở `join()` trong khi worker chờ một kết quả GUI là bằng chứng khác với GUI đang thực thi một vòng xử lý dữ liệu dài. Stack Python có thể chưa đủ để giải thích một lời gọi native bị kẹt; khi đó cần debugger hoặc công cụ phù hợp với thư viện native.

### Thu hẹp theo một kịch bản tái hiện

Thay vì sửa nhiều thứ cùng lúc:

1. Ghi đúng thao tác: mở cửa sổ nào, bắt đầu tác vụ nào, đóng trước hay sau khi có tiến độ.
2. Thay API thật bằng một worker giả có độ trễ và điểm hủy rõ ràng.
3. Giữ nguyên đường truyền kết quả và đường đóng cửa sổ.
4. Nếu lỗi vẫn còn, điều tra vòng đời GUI trước; nếu mất, bổ sung lại từng phần I/O và timeout.

Độ trễ giả giúp tái hiện một thứ tự sự kiện, không phải cách đồng bộ cho sản phẩm thật.

## 4. TclError: đọc tên lệnh và thời điểm widget bị hủy

### Đối tượng Python còn, widget Tcl đã mất

Tkinter gọi vào Tcl/Tk. Một widget có tên ở phía Tcl, chẳng hạn `.!toplevel.!label`. Khi widget đã bị hủy, biến Python trỏ đến nhãn không làm widget sống lại.

Ví dụ tái hiện có chủ ý, chỉ dùng để quan sát lỗi:

```python
import tkinter as tk

root = tk.Tk()
root.title("Ví dụ lỗi vòng đời")

dialog = tk.Toplevel(root)
label = tk.Label(dialog, text="Sắp đóng")
label.pack(padx=20, pady=20)

# Timer thuộc root vẫn có thể chạy sau khi dialog và label bị hủy.
root.after(900, lambda: label.config(text="Kết quả đến muộn"))
root.after(200, dialog.destroy)

root.mainloop()
```

Khi callback trễ chạy, nó truy cập nhãn đã bị hủy. Một dạng lỗi thường gặp là `invalid command name ".!toplevel.!label"`. Nếu tên lệnh trông giống một hàm callback được Tkinter đăng ký thay vì tên widget, cũng cần kiểm tra timer còn tồn tại sau khi lệnh Tcl tương ứng đã bị dọn.

Không phải lỗi nào cũng có cùng nguyên nhân:

| Thông báo hoặc ngữ cảnh | Hướng kiểm tra |
|---|---|
| `invalid command name` sau khi đóng cửa sổ | Đường gọi còn giữ widget/callback cũ; timer chưa được quản lý |
| Lời gọi báo ứng dụng đã bị hủy | Vẫn gọi Tk sau khi root đã `destroy()` |
| `image ... doesn't exist` | Vòng đời ảnh, Tcl interpreter của ảnh và widget, chứ không chỉ vòng đời cửa sổ |
| Không kết nối được display khi khởi động | Môi trường hiển thị, phiên desktop hoặc chạy headless |
| Tùy chọn, chỉ số hay đường dẫn widget không hợp lệ | Kiểm tra tham số và traceback cụ thể |

Không thay mọi lỗi này bằng cùng một giải pháp “thêm thread”.

### Hủy lịch là một phần của đóng cửa sổ

Một timer lặp an toàn cần giữ mã do `after()` trả về. Khi callback bắt đầu, xóa mã lịch cũ khỏi trạng thái; khi kết thúc, chỉ lập lịch lượt mới nếu cửa sổ còn mở. Khi đóng, đặt cờ trước, rồi hủy lịch còn chờ, sau đó mới hủy widget.

Cần phân biệt:

```python
root.after(100, refresh)  # Lập lịch callback, không ngủ chặn GUI.
root.after(100)           # Không có callback: dạng chờ đồng bộ, cần tránh ở GUI.
```

`after_cancel()` không phải lệnh dừng một hàm Python đã bắt đầu chạy. Thiết kế dưới đây dựa vào mọi handler GUI chạy tuần tự và không tự mở vòng xử lý sự kiện lồng nhau. Nếu có nhiều timer, chủ sở hữu phải quản lý tất cả mã lịch, không chỉ mã được gán sau cùng.

## Sản phẩm mẫu — Ví dụ hoàn chỉnh Tkinter: worker không biết widget là gì

**Bối cảnh và đầu vào:** một công cụ desktop xử lý báo cáo gồm 30 bước, mỗi bước mô phỏng bằng `Event.wait(0.1)`. Người dùng có thể đóng cửa sổ ở bất kỳ bước nào. Đầu ra là cửa sổ hiển thị tiến độ `n/30`, sau đó báo `Đã xử lý đủ 30 bước`; nếu đóng sớm, ứng dụng yêu cầu worker dừng và không sửa nhãn đã hủy.

Đây là chương trình độc lập, có thể hủy hợp tác và không gọi API bên ngoài. Python cần có Tkinter và môi trường hiển thị desktop. Lưu toàn bộ mã dưới đây thành `gui_lifecycle.py`, rồi chạy `python gui_lifecycle.py` trong terminal của môi trường đó. Không cần tạo các hàm phụ ngoài chương trình.

```python
import queue
import threading
import traceback
import tkinter as tk


def run_job(stop, outbox):
    """Chỉ làm việc với dữ liệu Python, không gọi Tkinter."""
    try:
        for step in range(1, 31):
            # wait trả True ngay khi nhận yêu cầu dừng.
            if stop.wait(0.1):
                return
            outbox.put(("progress", step))
        outbox.put(("result", "Đã xử lý đủ 30 bước"))
    except Exception:
        outbox.put(("error", traceback.format_exc()))
    finally:
        outbox.put(("finished", None))


class App:
    def __init__(self, root):
        self.root = root
        self.closed = False
        self.finished = False
        self.timer_id = None
        self.stop = threading.Event()
        self.outbox = queue.Queue()

        root.title("Tác vụ có vòng đời rõ ràng")
        self.label = tk.Label(root, text="Đang bắt đầu...", width=38)
        self.label.pack(padx=24, pady=24)
        root.protocol("WM_DELETE_WINDOW", self.close)

        # Non-daemon: tác vụ này có điểm dừng hữu hạn và không giữ I/O.
        self.worker = threading.Thread(
            target=run_job,
            args=(self.stop, self.outbox),
            name="report-worker",
        )
        self.worker.start()
        self.timer_id = root.after(50, self.poll)

    def poll(self):
        self.timer_id = None
        if self.closed:
            return

        # Giới hạn số thông báo trong một lượt để không chiếm GUI.
        for _ in range(20):
            try:
                kind, value = self.outbox.get_nowait()
            except queue.Empty:
                break

            if kind == "progress":
                self.label.config(text=f"Đã xử lý {value}/30")
            elif kind == "result":
                self.label.config(text=value)
            elif kind == "error":
                print(value)
                self.label.config(text="Tác vụ lỗi; xem terminal")
            elif kind == "finished":
                self.finished = True

        if not self.closed and not self.finished:
            self.timer_id = self.root.after(50, self.poll)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.stop.set()
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
```

Các thuộc tính đáng chú ý:

- Worker chỉ giữ `Event` và hàng đợi, không giữ `label`, `root` hay `self` của cửa sổ.
- Việc đọc hàng đợi và sửa nhãn chỉ diễn ra trong callback GUI.
- `closed` ngăn tái đăng ký lịch và làm thao tác đóng có tính lặp an toàn.
- Nếu worker vừa gửi thêm một thông báo sau lúc đóng, đó chỉ là dữ liệu trong hàng đợi không còn được tiêu thụ, không phải lời gọi vào Tk.
- Handler đóng không `join()` worker. Với công việc mô phỏng này, `stop.set()` đánh thức `wait()` và worker kết thúc sau một đoạn hữu hạn rất ngắn.

**Phân tích thiết kế:** queue tách thời gian hoàn tất của worker khỏi thời gian widget được phép cập nhật; worker không phải biết cửa sổ đã bị hủy hay chưa. Giới hạn 20 thông báo mỗi lượt giúp callback trả quyền cho event loop thay vì vét hàng đợi vô hạn. Mã `timer_id` xác định đúng lịch đang chờ để hủy; cờ `closed` ngăn lập lịch mới và làm lần đóng thứ hai không gây thêm tác động. `finally` luôn gửi `finished`, nên khi worker lỗi, GUI vẫn có đường kết thúc vòng polling.

**Kiểm chứng đầu-cuối:** chạy một lần không đóng sớm, quan sát tiến độ và thông báo kết quả cuối; sau đó đóng cửa sổ và kiểm tra tiến trình đã thoát. Chạy lần nữa, đóng khi đang hiện tiến độ: cửa sổ biến mất, worker nhận tín hiệu dừng và terminal không có traceback gọi nhãn sau hủy. Đây là nhánh biên quan trọng: ngay cả nếu một thông báo vừa được đưa vào queue sát lúc đóng, nó vẫn chỉ là dữ liệu, không có quyền gọi Tk. Để thử nhánh lỗi có kiểm soát trong bản sao thực hành, cho worker phát sinh `RuntimeError("Lỗi mô phỏng")` tại bước 5: terminal phải có traceback, nhãn báo lỗi và `finished` vẫn được xử lý. Các kết quả này là tiêu chí cần chạy kiểm chứng, không phải tuyên bố đã kiểm thử trên máy người học.

Không thay công việc mô phỏng bằng một truy vấn có thể chờ vô hạn rồi vẫn coi việc tắt đã an toàn. Với tác vụ ghi dữ liệu hoặc có tài nguyên phải đóng, cần timeout, khối `finally` và có thể giữ cửa sổ ở trạng thái “Đang dừng” cho đến khi worker báo hoàn tất. `daemon=True` không phải chiến lược bảo toàn dữ liệu khi thoát.

`winfo_exists()` có thể hữu ích khi chẩn đoán widget còn tồn tại trong một interpreter đang sống. Nó không phải thay thế cho quản lý vòng đời: chính lời hỏi đó cũng phải gọi vào Tk và có thể không hợp lệ sau khi ứng dụng bị hủy. Không cho worker liên tục kiểm tra widget để tự quyết định cập nhật.

## 5. Qt: wrapper Python không sở hữu vô điều kiện đối tượng C++

### Cây cha–con và trạng thái ẩn khác trạng thái bị xóa

Qt dùng quan hệ sở hữu giữa các `QObject`: hủy đối tượng cha sẽ hủy các con. Việc xóa có thể được trì hoãn bằng `deleteLater()`, nên “đã yêu cầu xóa” và “đã xóa” không cùng thời điểm. Tín hiệu và sự kiện xếp hàng còn liên quan đến event loop của thread nhận. [Tài liệu QObject](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QObject.html).

Trong PySide6, biến Python có thể còn giữ wrapper sau khi đối tượng C++ bên dưới đã mất. Khi đó gọi phương thức có thể báo `RuntimeError: Internal C++ object ... already deleted`. Giữ thêm tham chiếu Python không đảo ngược được việc Qt đã hủy đối tượng. Công cụ `Shiboken.isValid()` giúp kiểm tra tình trạng wrapper khi chẩn đoán. [Tài liệu Shiboken](https://doc.qt.io/qtforpython-6.11/shiboken6/shibokenmodule.html).

```python
from shiboken6 import Shiboken

# Dùng trong một điểm chẩn đoán, không phải cơ chế đồng bộ.
print("native object còn hợp lệ:", Shiboken.isValid(label))
```

Phân biệt những thao tác dễ bị nhầm:

| Thao tác | Điều cần nhớ |
|---|---|
| `widget.hide()` | Ẩn, không đồng nghĩa hủy widget |
| `widget.close()` | Gửi yêu cầu đóng; có thể bị `closeEvent` từ chối |
| Đóng với `WA_DeleteOnClose` và sự kiện được chấp nhận | Có thể dẫn đến hủy widget, không chỉ ẩn |
| `obj.deleteLater()` | Lập lịch xóa; không có nghĩa lệnh kế tiếp chắc chắn thấy đối tượng đã mất |
| Cha bị hủy | Con thuộc quyền sở hữu của cha cũng bị hủy |
| `del label` | Bỏ một tham chiếu Python; không phải mô hình tổng quát để đóng cửa sổ |

Một closure có thể giữ wrapper nhưng không bảo vệ phần C++:

```python
# Trích đoạn trong ứng dụng Qt đã có event loop.
# dialog được cấu hình WA_DeleteOnClose và label là con của dialog.
QTimer.singleShot(2000, lambda: label.setText("Kết quả"))
dialog.close()
```

Nếu việc đóng đã hủy dialog và nhãn trước lúc callback chạy, callback vẫn mang tham chiếu `label` cũ. Không suy rộng rằng mọi lệnh `close()` đều gây lỗi này: điều đó phụ thuộc việc cửa sổ thực sự bị hủy hay chỉ bị ẩn.

### Gắn thông báo với receiver có vòng đời rõ ràng

Với công việc nền, ưu tiên signal tới method `@Slot` của một `QObject` nhận, thay vì callback ẩn danh giữ một widget con. Khi signal được xếp hàng sang thread của receiver, slot chạy ở thread đó; GUI phải ở main thread. `QThread` là đối tượng điều khiển thread, không có nghĩa mọi method trên chính đối tượng `QThread` tự chạy trong worker thread. [Threads and QObjects](https://doc.qt.io/qtforpython-6.10/overviews/qtdoc-threads-qobject.html).

Qt tự quản lý nhiều liên kết signal–slot khi đối tượng bị hủy, nhưng đó không phải cam kết rằng mọi closure Python, future callback hoặc sự kiện đã xếp hàng đều được rút lại khi bạn gọi `disconnect()`. Cửa sổ cũng có thể đang đóng nhưng chưa bị hủy. Vì vậy slot vẫn phải kiểm tra trạng thái nghiệp vụ trước khi cập nhật.

Với timer định kỳ thuộc cửa sổ, một mẫu ngắn gọn là tạo `QTimer(self)`, nối `timeout` tới slot của cửa sổ rồi `stop()` khi bắt đầu đóng. Parent của timer thể hiện quyền sở hữu. Tránh tạo một timer không có chủ sở hữu rồi trông chờ biến cục bộ hoặc bộ thu gom rác quản lý toàn bộ vòng đời.

### Ví dụ PySide6: đóng bất đồng bộ, không hủy QThread đang chạy

Chương trình dưới đây cần môi trường desktop và gói `PySide6`. Nếu chưa có, cài trong môi trường ảo của dự án bằng `python -m pip install PySide6`. Ví dụ mô phỏng 40 bước công việc có thể hủy, không thực hiện I/O thật.

```python
import logging
import sys
import threading
import traceback

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QLabel, QPushButton, QVBoxLayout, QWidget,
)


class Worker(QObject):
    progress = Signal(int)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, stop):
        super().__init__()  # Không có parent để có thể moveToThread.
        self.stop = stop

    @Slot()
    def run(self):
        try:
            for step in range(1, 41):
                if self.stop.wait(0.1):
                    return
                self.progress.emit(step)
        except Exception:
            self.failed.emit(traceback.format_exc())
        finally:
            self.finished.emit()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dừng worker trước khi đóng")
        self._closing = False
        self._failed = False
        self._thread = None
        self._worker = None
        self._stop = None

        self.label = QLabel("Sẵn sàng")
        self.start_button = QPushButton("Bắt đầu")
        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.start_button)
        self.start_button.clicked.connect(self.start_job)

    @Slot()
    def start_job(self):
        if self._closing or self._thread is not None:
            return
        self._failed = False
        self._stop = threading.Event()
        thread = QThread(self)
        worker = Worker(self._stop)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.progress.connect(self.on_progress)
        worker.failed.connect(self.on_failed)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self.on_thread_finished)
        thread.finished.connect(thread.deleteLater)

        # Giữ các đối tượng điều khiển trong suốt thời gian chạy.
        self._thread = thread
        self._worker = worker
        self.start_button.setEnabled(False)
        self.label.setText("Đang chạy...")
        thread.start()

    @Slot(int)
    def on_progress(self, step):
        if self._closing:
            return
        self.label.setText(f"Đã xử lý {step}/40")

    @Slot(str)
    def on_failed(self, message):
        logging.error("worker.failed\n%s", message)
        self._failed = True
        if not self._closing:
            self.label.setText("Tác vụ lỗi; xem log")

    @Slot()
    def on_thread_finished(self):
        self._thread = None
        self._worker = None
        self._stop = None
        if self._closing:
            self.close()  # Lần này không còn worker cần chờ.
        else:
            self.start_button.setEnabled(True)
            if not self._failed:
                self.label.setText("Tác vụ đã kết thúc")

    def closeEvent(self, event):
        self._closing = True
        self.start_button.setEnabled(False)
        if self._thread is not None:
            self._stop.set()
            self.label.setText("Đang dừng tác vụ...")
            event.ignore()  # Giữ GUI sống để nhận thread.finished.
        else:
            event.accept()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())
```

Trình tự đóng ở đây là:

```text
closeEvent
  → đánh dấu CLOSING, từ chối bắt đầu việc mới
  → yêu cầu worker dừng qua Event
  → tạm bỏ qua yêu cầu đóng, không chặn event loop
worker nhận yêu cầu dừng
  → run trả về, phát finished
  → yêu cầu event loop của worker thread kết thúc
thread.finished
  → dọn worker, bỏ tham chiếu điều khiển
  → gọi close lần nữa
  → chấp nhận đóng vì thread không còn chạy
```

Việc dùng signal hoàn tất và `deleteLater()` theo vòng đời thread dựa trên mẫu worker-object của Qt. `quit()` không cưỡng bức ngắt một hàm `run()` đang bận; worker phải tự quay về. `requestInterruption()` cũng là yêu cầu hợp tác và cần được worker kiểm tra nếu lựa chọn cơ chế đó. [Tài liệu QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html).

Một slot `cancel()` được xếp hàng vào chính worker có thể không chạy trong lúc `run()` dài đang chiếm thread đó. Vì vậy ví dụ dùng `threading.Event`, một tín hiệu dừng có thể được kiểm tra ngay trong vòng công việc, không phụ thuộc worker xử lý thêm một sự kiện Qt.

Đây không phải cơ chế ép đóng một thư viện bị kẹt vô hạn. Với I/O thật, phải cấu hình timeout và giải phóng tài nguyên. Không chữa lỗi `QThread: Destroyed while thread is still running` bằng cách xóa tham chiếu sớm hơn hoặc gọi `terminate()` tùy tiện; cần giữ đối tượng quản lý sống cho đến khi thread kết thúc an toàn.

## 6. Callback đến muộn: hủy tác vụ và từ chối kết quả là hai việc khác nhau

### Một yêu cầu hủy không xóa được quá khứ

Xét ứng dụng tìm kiếm hàng hóa:

```text
Bắt đầu yêu cầu A
Bắt đầu yêu cầu B
B trả kết quả → giao diện hiển thị B
A trả kết quả → giao diện bị ghi đè bằng dữ liệu cũ
```

Không widget nào bị hủy nhưng giao diện vẫn sai. Đây là lỗi **kết quả lỗi thời**, khác với lỗi truy cập đối tượng đã chết.

Một future đã chạy thường không thể bị dừng chỉ bằng `cancel()`. Yêu cầu mạng cũng có thể đã hoàn tất và thông báo đang trên đường về. Do đó cần cả hai lớp:

- **Hủy hợp tác:** giảm công việc thừa và giải phóng tài nguyên.
- **Kiểm tra quyền áp dụng kết quả:** chỉ nhận kết quả còn thuộc phiên cửa sổ và yêu cầu hiện hành.

Có thể dùng số thế hệ tăng dần. Trích đoạn sau chỉ minh họa quy tắc nhận kết quả; `submit_job()` và kênh đưa dữ liệu về GUI là thành phần của ứng dụng:

```python
# Các method này được gọi ở luồng GUI.
def start_search(self, query):
    if self.closed:
        return
    self.generation += 1
    job_id = self.generation
    # Worker nhận query và job_id, không nhận widget.
    self.submit_job(query, job_id)


def accept_result(self, job_id, data):
    if self.closed or job_id != self.generation:
        return
    self.render_result(data)


def invalidate_results(self):
    self.closed = True
    self.generation += 1
```

Trước khi dùng mẫu này, khởi tạo `closed = False`, `generation = 0`; khi mở lại một phiên, cấp danh tính phiên mới thay vì vô tình nhận kết quả phiên trước. Nếu nhiều cửa sổ cùng nhận dữ liệu, thông điệp cần có cả mã cửa sổ/phiên và mã công việc.

Không đặt `accept_result` làm callback trực tiếp của executor rồi sửa GUI ngay trong đó. Callback hoàn tất có thể chạy ở thread không phải GUI. Hãy đưa kết quả vào hàng đợi Tkinter hoặc phát signal tới receiver Qt ở GUI, sau đó mới kiểm tra thế hệ và render.

### Tham chiếu yếu không thay thế giao thức vòng đời

`weakref` có thể tránh giữ một controller Python sống quá lâu qua closure. Nó không bảo đảm rằng widget Tcl hay đối tượng C++ bên dưới còn sống, cũng không làm lời gọi trở nên thread-safe. Kiểm tra `obj is not None` hoặc `Shiboken.isValid(obj)` chỉ quan sát tại một thời điểm; không thay được quyền sở hữu, đúng thread và trạng thái đóng.

Quy tắc thực dụng: worker trả dữ liệu có danh tính tác vụ; một receiver GUI còn sống quyết định dữ liệu đó có được phép cập nhật màn hình hay không.

## 7. Thiết kế đường đóng và xác nhận hành vi

### Đường đóng phải có thứ tự

Một ứng dụng nhỏ có thể chỉ cần cờ `closed`. Khi có lưu dữ liệu, thread, timer và nhiều cửa sổ, nên có trạng thái rõ hơn:

```mermaid
flowchart TD
    A["OPEN: nhận thao tác"] --> B["Nhận yêu cầu đóng"]
    B --> C["CLOSING: khóa việc mới và vô hiệu hóa kết quả"]
    C --> D["Dừng timer và yêu cầu worker hủy hợp tác"]
    D --> E{"Worker đã kết thúc?"}
    E -->|Chưa| F["Giữ event loop hoạt động và chờ thông báo hoàn tất"]
    F --> E
    E -->|Rồi| G["Giải phóng tài nguyên ở nơi sở hữu"]
    G --> H["Hủy widget"]
    H --> I["CLOSED: không còn đường cập nhật"]
```

Sơ đồ mô tả đường đóng không có bước xác nhận lưu dữ liệu; nếu cần hỏi người dùng, quyết định tiếp tục đóng hay quay lại phải có trước khi dừng tài nguyên. Nhánh chờ là chờ bằng sự kiện, không phải vòng `while` kiểm tra liên tục trong GUI. Mẫu Tkinter ngắn ở trên có thể hủy widget sớm hơn vì worker chỉ giữ dữ liệu thuần và có điểm dừng hữu hạn; với tác vụ có tài nguyên phải bảo toàn, áp dụng đầy đủ đường `CLOSING` như mẫu Qt.

Trong `CLOSING`:

1. Vô hiệu hóa thao tác bắt đầu việc mới và làm mất hiệu lực kết quả cũ.
2. Dừng timer, đăng ký lắng nghe hoặc nguồn sự kiện do cửa sổ sở hữu.
3. Yêu cầu worker dừng; không hủy tài nguyên mà worker vẫn đang sử dụng.
4. Tiếp tục nhận tín hiệu hoàn tất cần thiết cho việc dọn dẹp, nhưng không cập nhật nội dung nghiệp vụ đã hết hiệu lực.
5. Đóng tài nguyên ở đúng nơi sở hữu; sau đó mới hủy widget và kết thúc ứng dụng.

Không ngắt toàn bộ signal quá sớm nếu signal `finished` còn cần để hoàn thành đường đóng. Nếu người dùng hủy việc đóng vì dữ liệu chưa lưu, phải thiết kế rõ cách quay về `OPEN`; không chỉ đặt lại một cờ trong khi các worker và timer đã bị dừng một nửa.

### Các kịch bản cần thử khi hoàn thiện ứng dụng

Đây là các tình huống để người học tự quan sát, không phải tuyên bố rằng các ví dụ đã được chạy trên mọi hệ điều hành:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Để tác vụ hoàn tất bình thường | Tiến độ và kết quả cuối hiển thị; worker kết thúc |
| Đóng ngay sau khi bắt đầu | Không truy cập widget đã chết; không hủy QThread đang chạy |
| Đóng trong lúc có nhiều cập nhật | Không đăng ký lại timer sau đóng; không áp dụng tiến độ muộn |
| Tác vụ phát sinh ngoại lệ | Có traceback; luồng hoàn tất và dọn tài nguyên vẫn chạy |
| API chậm hoặc mất kết nối | Timeout hữu hạn; giao diện còn phản hồi |
| Bắt đầu A rồi B, ép B xong trước A | A bị loại vì không còn là yêu cầu hiện hành |
| Mở và đóng cửa sổ con nhiều lần | Không tăng số timer/worker còn sống sau mỗi vòng |
| Đóng cửa sổ cuối cùng | Tiến trình thoát theo chính sách, không còn worker vô chủ |

Khi kiểm tra “đã thoát”, quan sát cả tiến trình chứ không chỉ cửa sổ. Khi kiểm tra độ phản hồi, thử kéo cửa sổ hoặc bấm nút trong lúc tác vụ chạy. Một bài kiểm tra mock logic không chứng minh vòng đời native đúng; cần có lần chạy tích hợp trong môi trường có display và phiên bản GUI thư viện mà ứng dụng thực sự phân phối.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bọc cập nhật nhãn bằng `except Exception: pass`; cửa sổ im lặng mất tiến độ | Nuốt cả lỗi nghiệp vụ lẫn lỗi vòng đời, mất traceback để truy nguồn | Ghi traceback; đưa điều kiện `closed` và mã tác vụ vào receiver GUI; hủy nguồn callback cũ thay vì tiếp tục gọi widget lỗi |
| Thêm `sleep()` để “chờ cửa sổ đóng xong”; đóng cửa sổ chậm hoặc đơ | Giả định thứ tự dựa vào tốc độ máy và chiếm GUI nếu ngủ trong handler | Thay giấc ngủ bằng trạng thái `CLOSING`; hoàn tất đóng khi nhận `finished` và tài nguyên đã được dọn |
| Worker gọi `label.config()` hoặc `setText()` trực tiếp; lỗi xuất hiện thất thường | Sai ranh giới thread và có thể đụng widget đã bị hủy | Worker chỉ `outbox.put(data)` hoặc emit signal; GUI nhận, kiểm tra quyền áp dụng rồi mới sửa nhãn |
| Chỉ gọi `future.cancel()` nhưng dữ liệu A vẫn đè lên B | Future có thể đã chạy hoặc kết quả cũ đã xếp hàng; hủy không thu hồi kết quả | Cấp `job_id` tăng dần, kiểm tra cùng mã phiên ở receiver; dùng tín hiệu dừng hợp tác để giảm công việc thừa |
| `join()` / `wait()` vô hạn trong handler đóng; GUI không thoát được | Chặn chính event loop cần xử lý `quit` hoặc thông báo hoàn tất | Yêu cầu dừng rồi trả khỏi handler; giữ GUI sống đến thông báo kết thúc, đặt timeout cho từng lời gọi I/O có thể chặn |
| Giữ nhãn Qt trong biến toàn cục rồi vẫn gặp `already deleted` | Tham chiếu Python không ngăn native parent xóa con; giữ lâu còn gây rò rỉ controller | Gắn receiver với đối tượng sở hữu phù hợp, không capture widget con trong callback sống dài hơn nó; ngừng nhận cập nhật khi bắt đầu đóng |
| Worker kiểm tra `winfo_exists()` rồi mới cập nhật, hoặc coi `Shiboken.isValid()` là khóa | Bản thân kiểm tra có thể sai thread; kết quả kiểm tra không phải giao thức đồng bộ hay quyền cập nhật | Đưa cả quyết định và thao tác cập nhật về GUI; dùng trạng thái, danh tính tác vụ và quản lý quyền sở hữu, không polling widget từ worker |

## Bài thực hành

Các bài độc lập, dùng dữ liệu mô phỏng và không cần API bên ngoài. Với phần tích hợp GUI, cần môi trường desktop; phần lập luận có thể làm từ log và trạng thái đã cho.

1. **Chẩn đoán một lần xuất báo cáo bị treo.** GUI có handler `on_export` gửi việc vào executor rồi gọi `future.result()`. Hai bản chụp stack liên tiếp đều có GUI ở `on_export → result → wait`; worker đang ghi một tệp mô phỏng và hoàn tất sau 5 giây. Nút Đóng không phản hồi trong khoảng đó. Hãy phân loại nguyên nhân, nêu bằng chứng còn thiếu trước khi kết luận deadlock và viết luồng sửa gồm nơi nhận kết quả, nơi cập nhật nhãn, nơi truyền lỗi. Đầu ra: một kết luận chẩn đoán ngắn và ít nhất bốn bước xử lý không chặn GUI.

2. **Dọn timer Tkinter khi đóng cửa sổ con.** Root còn sống; dialog có hai lịch đang chờ do root đăng ký: `refresh_id` gọi cập nhật nhãn mỗi giây, `hint_id` hiển thị gợi ý sau 2 giây. Người dùng đóng dialog trước khi lịch nào chạy. Hiện tại handler chỉ gọi `dialog.destroy()`. Viết mã giả `close_dialog()` và quy tắc cuối callback để hủy cả hai lịch, không tái lập lịch sau đóng và cho phép gọi đóng hai lần an toàn. Đầu ra phải chỉ rõ thứ tự đặt cờ, hủy lịch, xóa mã và hủy widget; không dùng `sleep()` hoặc `winfo_exists()` từ worker.

3. **Sửa đường đóng Qt.** Worker `QObject` đã `moveToThread`; slot `run()` xử lý nhiều bước và giữ worker thread bận. GUI xếp hàng gọi slot `cancel()` của worker, sau đó `closeEvent` chấp nhận đóng ngay. Cửa sổ có `WA_DeleteOnClose` và giữ `QThread` là con. Hãy chỉ ra hai rủi ro riêng, rồi thiết kế ít nhất sáu bước đóng bất đồng bộ từ lần yêu cầu đầu đến lần chấp nhận đóng cuối. Đầu ra phải nêu cơ chế dừng không phụ thuộc slot `cancel()` đang chờ, cách giữ tham chiếu và thời điểm dọn worker/thread.

4. **Tổng hợp cửa sổ tra cứu tự làm mới.** Một cửa sổ tạo timer mỗi giây để gửi yêu cầu API. Phiên cũ `S1` đã đóng; phiên mới `S2` đang `OPEN`, người dùng đã gửi truy vấn `B` thay thế `A`. Dùng bốn thông điệp kết quả giả lập để kiểm tra receiver: `(S1, A)`, `(S2, A)`, `(S2, B)`, rồi người dùng đóng `S2` trước khi thông điệp `(S2, B)` thứ hai đến. Giả định lớp I/O có timeout hữu hạn và luôn báo hoàn tất sau khi trả về, hủy hoặc lỗi; riêng timer không tạo việc mới khi đã có yêu cầu đang chạy. Hãy đưa ra schema thông điệp, bảng nhận/bỏ bốn kết quả và trả lời: ai sở hữu timer; worker có giữ widget/controller cũ không; thông tin nào phân biệt phiên và yêu cầu; timeout và điều kiện hoàn tất đóng đặt ở đâu. Đầu ra là giao thức vòng đời đủ để không có `TclError` hoặc ghi đè dữ liệu cũ khi mở lại cửa sổ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **GUI chờ kết quả đồng bộ.** Stack xác nhận handler chưa trả quyền cho event loop; worker vẫn ghi tệp rồi hoàn tất nên chưa có bằng chứng về vòng chờ lẫn nhau. Muốn kết luận deadlock cần thấy worker chờ một tài nguyên hoặc hành động đang bị GUI giữ/chặn. Luồng sửa: (a) handler tạo mã việc, vô hiệu hóa nút xuất và gửi việc rồi trả về; (b) worker đưa kết quả hoặc traceback vào queue dữ liệu, luôn gửi thông báo hoàn tất trong `finally`; (c) callback `after` đọc số lượng thông báo hữu hạn và kiểm tra cửa sổ cùng mã việc; (d) chỉ callback GUI cập nhật nhãn/bật lại nút; (e) đường đóng yêu cầu dừng và không gọi `result()` để chờ. Queue tách việc xử lý khỏi quyền dùng widget, nên cả lỗi và thành công đều về cùng một cổng kiểm soát.

2. **Đặt cờ trước khi hủy lịch.** Mã giả dưới đây giả định cả hai callback đều do GUI quản lý và không tự bơm event loop lồng nhau:

   ```text
   close_dialog():
       nếu closed: return
       closed = True
       với tên trong [refresh_id, hint_id]:
           nếu mã tương ứng khác None: root.after_cancel(mã)
           đặt mã tương ứng = None
       dialog.destroy()

   khi callback bắt đầu: đặt mã của chính lịch đó = None
   nếu closed: return
   thực hiện cập nhật ngắn trong GUI
   nếu là refresh và chưa closed: lưu mã root.after(1000, refresh) mới
   ```

   Cả hai lịch đang chờ được hủy trước khi nhãn mất; `closed` bảo đảm lần đóng sau không thao tác lại vào dialog. `after_cancel` không ngắt callback đã chạy, nên quy tắc nhận và tái đăng ký vẫn cần thiết. Callback gợi ý một lần không được tự tạo lịch lặp.

3. **Hai rủi ro:** `cancel()` xếp hàng không được xử lý khi `run()` đang giữ worker thread, và hủy cửa sổ cha có thể hủy `QThread` vẫn chạy. Trình tự sửa: (a) đặt `CLOSING`, khóa nút bắt đầu; (b) đặt `threading.Event` mà `run()` kiểm tra giữa các bước, đồng thời bảo đảm I/O có timeout; (c) `event.ignore()` rồi trả về để GUI xử lý sự kiện; (d) giữ tham chiếu thread/worker, bỏ qua tiến độ nghiệp vụ nhưng vẫn nhận hoàn tất; (e) worker thoát qua `finally`, phát `finished` nối với `thread.quit`; (f) dùng `thread.finished` để `worker.deleteLater`, dọn tham chiếu và lập lịch xóa thread theo mẫu của bài; (g) gọi `close()` lần nữa sau khi không còn thread hoạt động, lúc đó chấp nhận đóng. Không xóa tham chiếu sớm hoặc dùng `terminate()` để che lỗi, vì những cách đó không bảo toàn tài nguyên.

4. **Giao thức có hai danh tính và trạng thái.** Một thông điệp dữ liệu có thể gồm `{session_id, job_id, kind, payload}`, trong đó `kind` phân biệt `result`, `error`, `finished`. Điều kiện render là phiên đang `OPEN`, `session_id` đúng phiên và `job_id` đúng yêu cầu hiện hành:

   | Thông điệp kết quả | Quyết định | Lý do |
   |---|---|---|
   | `(S1, A)` | Bỏ | Phiên đã đóng, dù controller Python cũ có thể còn tham chiếu |
   | `(S2, A)` | Bỏ | Đúng phiên nhưng không còn là yêu cầu hiện hành |
   | `(S2, B)` lần đầu | Nhận | Phiên mở và đúng yêu cầu |
   | `(S2, B)` sau khi đóng | Bỏ | Trạng thái không còn cho phép cập nhật |

   Controller của từng phiên giữ và hủy mã timer; callback chỉ đăng ký lại khi `OPEN` và không tạo việc chồng lên yêu cầu đang chạy. Worker giữ dữ liệu đầu vào, mã phiên, mã việc, tín hiệu dừng và kênh dữ liệu, không capture widget/controller cũ. Đóng vô hiệu hóa kết quả trước, dừng timer rồi yêu cầu worker dừng; lớp I/O cấu hình timeout và giải phóng tài nguyên trong `finally`. Controller vẫn xử lý thông báo hoàn tất phục vụ dọn dẹp dù bỏ kết quả nghiệp vụ. Khi tài nguyên đã được trả và worker kết thúc mới hoàn tất đường đóng cần chờ; kiểm tra widget không thể thay thế timeout hoặc danh tính phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `label.config(text="Đang xuất")` ngay trước tác vụ dài không bảo đảm người dùng nhìn thấy trạng thái mới?
2. Biến Python giữ nhãn Qt còn khác `None` có chứng minh đối tượng C++ còn sống không? `hide()` khác hủy đối tượng thế nào?
3. `after_cancel()` có dừng một callback Python đã bắt đầu chạy không? Vì sao vẫn cần cờ đóng?
4. Hủy tác vụ và từ chối kết quả lỗi thời giải quyết hai vấn đề khác nhau như thế nào?
5. Vì sao chỉ `disconnect()` hoặc dùng `weakref` chưa đủ để bảo vệ mọi callback khi đóng cửa sổ?
6. Tại sao `QThread.quit()` và một slot `cancel()` xếp hàng vào worker không bảo đảm ngắt ngay `run()` đang bận?
7. Một bài kiểm tra logic nhận/bỏ kết quả đã đạt có đủ để kết luận ứng dụng không còn lỗi vòng đời native không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Lời gọi cập nhật thuộc tính và việc vẽ lên màn hình là hai thời điểm khác nhau. Nếu callback chiếm GUI ngay sau đó, event loop chưa có lượt xử lý vẽ lại; cần trả quyền điều khiển, không gọi `update()` tùy tiện để chữa triệu chứng.
2. Không: wrapper Python có thể còn trong khi cha Qt đã hủy nhãn C++. `hide()` chỉ ẩn, còn hủy kết thúc vòng đời native; `close()` có hủy hay không còn tùy chính sách như `WA_DeleteOnClose` và việc chấp nhận sự kiện đóng.
3. Không, nó hủy lịch còn chờ chứ không thu hồi hàm đang chạy. Cờ đóng ngăn callback áp dụng dữ liệu hết hiệu lực hoặc lập lịch mới; trong mô hình của bài, các handler GUI chạy tuần tự và không bơm vòng sự kiện lồng nhau.
4. Hủy hợp tác nhằm ngừng việc thừa và giải phóng tài nguyên, nhưng không chắc thu hồi công việc đã xong hoặc thông báo đã gửi. Kiểm tra mã phiên/mã việc bảo vệ tính đúng đắn của màn hình khi thông báo cũ vẫn đến.
5. Ngắt kết nối không phải cam kết rút mọi sự kiện đã xếp hàng hay future callback; tham chiếu yếu chỉ ảnh hưởng vòng đời đối tượng Python. Cả hai không thay thế đúng thread, trạng thái đóng và quyền sở hữu đối tượng native.
6. `quit()` yêu cầu kết thúc event loop, không cưỡng bức dừng một hàm đang thực thi. Slot hủy xếp hàng cũng cần worker thread rảnh để nhận; vòng công việc dài phải có điểm kiểm tra tín hiệu dừng độc lập và I/O hữu hạn.
7. Chưa đủ: mock có thể không tạo/hủy widget Tcl hoặc đối tượng C++ thật. Cần chạy tích hợp có display với phiên bản thư viện phân phối, thử đóng sớm, lỗi worker và mở lại nhiều lần, đồng thời quan sát log cùng tiến trình sau đóng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi lại được một kịch bản tái hiện gồm thao tác mở, bắt đầu việc và thời điểm đóng cửa sổ.
- [ ] Log có tên thread, mã phiên/mã việc, trạng thái đóng và traceback, không chứa token hoặc dữ liệu nhạy cảm.
- [ ] Không có `sleep()`, `future.result()`, `join()` hoặc `wait()` chặn GUI trong handler hoạt động bình thường hay handler đóng.
- [ ] Worker không giữ widget để cập nhật trực tiếp; queue hoặc signal đưa dữ liệu về receiver GUI.
- [ ] Mỗi timer có chủ sở hữu và mã lịch/tham chiếu; đường đóng hủy tất cả lịch còn chờ và chặn tái đăng ký.
- [ ] Receiver kiểm tra trạng thái cùng mã phiên/mã việc; thử B xong trước A vẫn giữ được kết quả B.
- [ ] Đường dừng không phụ thuộc một slot đang mắc sau `run()` dài; từng lời gọi I/O có timeout và dọn tài nguyên khi lỗi/hủy.
- [ ] Qt giữ thread/worker sống đến khi kết thúc; đóng sớm không gây `QThread: Destroyed while thread is still running`.
- [ ] Thử worker phát sinh lỗi vẫn có thông báo hoàn tất; callback muộn sau đóng không gọi widget cũ.
- [ ] Chạy tích hợp có display: hoàn tất thường, đóng ngay, đóng khi đang cập nhật và mở lại nhiều lần; không tăng timer/worker vô chủ, tiến trình cuối cùng thoát đúng chính sách.

## Kết luận

Với cửa sổ treo, hãy hỏi luồng GUI đang làm gì và đang chờ ai. Với `TclError`, đọc tên lệnh và truy ngược vòng đời widget hoặc callback. Với Qt, phân biệt wrapper Python với đối tượng C++ và cây sở hữu. Với callback đến muộn, dùng đúng kênh trở về GUI, danh tính tác vụ và trạng thái đóng.

Một giao diện ổn định không phụ thuộc vào việc người dùng đóng cửa sổ “đúng lúc”. Nó xác định rõ ai được cập nhật, trong thời gian nào, và điều gì xảy ra với công việc còn lại khi quyền cập nhật đó kết thúc.

## Tài liệu tham khảo

- [Python — Tkinter, Threading model](https://docs.python.org/3/library/tkinter.html#threading-model): tra mô hình Tcl interpreter, event loop và giới hạn khi gọi Tkinter từ các thread khác nhau.
- [Python — faulthandler](https://docs.python.org/3/library/faulthandler.html#dumping-the-tracebacks-after-a-timeout): tra cách ghi stack định kỳ bằng `dump_traceback_later`, yêu cầu giữ tệp mở và cách hủy lịch ghi.
- [Qt for Python — QObject](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QObject.html): tra quyền sở hữu cha–con, signal–slot, thread affinity và xóa trì hoãn bằng `deleteLater()`.
- [Qt for Python — QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html): tra mẫu worker-object, signal hoàn tất và sự khác nhau giữa yêu cầu thoát thread với ngắt công việc đang chạy.
