# Đồng bộ dữ liệu Tkinter qua biến và callback, hẹn tác vụ bằng `after` và hủy bằng `after_cancel` khi đóng cửa sổ

> **Trọng tâm bài học:** Đồng bộ bản nháp giao diện Tkinter với mô hình Python qua biến điều khiển và callback, đồng thời quản lý lịch xem trước và lịch định kỳ. **Nguyên tắc cốt lõi:** Mỗi lịch hẹn phải có chủ sở hữu lưu mã, thay thế hoặc hủy nó khi cần; luôn thu hồi công việc đang chờ trước khi phá hủy cửa sổ.

## Mục tiêu học tập

- Phân biệt widget, biến Tk giữ bản nháp và mô hình Python đã được kiểm tra.
- Kết nối `StringVar`/`BooleanVar` với widget và chọn đúng chữ ký cho `command`, `bind`, trace và `after`.
- Thiết kế debounce sao cho mỗi nhóm công việc chỉ có một lịch đang chờ.
- Kiểm tra đầu vào và lưu dữ liệu hiện tại mà không phụ thuộc vào bản xem trước bị trì hoãn.
- Thực hiện đóng cửa sổ theo thứ tự chặn lịch mới, hủy lịch, tháo trace rồi phá widget.
- Kiểm chứng trường hợp nhập sai, bấm liên tiếp và đóng cửa sổ trong lúc còn lịch hẹn.

Một biểu mẫu desktop không chỉ có các ô nhập. Nó còn có dữ liệu đang chỉnh sửa, dữ liệu đã chấp nhận, bản xem trước và những công việc đang chờ chạy. Nếu không phân biệt các trạng thái này, chương trình dễ hiển thị giá trị cũ, xử lý hai lần một thay đổi hoặc tiếp tục gọi vào widget sau khi cửa sổ đã đóng.

Trong chương GUI desktop của ứng dụng Python, bài này xây dựng cách nối giao diện Tkinter với dữ liệu bằng biến điều khiển và callback. Sau đó, ta dùng vòng lặp sự kiện để trì hoãn công việc, gộp nhiều thay đổi liên tiếp và thu hồi các lịch hẹn đúng lúc. Các kỹ thuật này là nền cho biểu mẫu cấu hình, công cụ quản trị dữ liệu hay ứng dụng desktop gọi API; chúng không thay thế tầng nghiệp vụ, cơ sở dữ liệu hoặc cơ chế lưu bền vững.

## 1. Ba thành phần cần phân biệt

Một ứng dụng Tkinter có thể được nhìn thành ba lớp:

- **Widget:** `Entry`, `Label`, `Checkbutton`, `Button`… chịu trách nhiệm hiển thị và nhận thao tác.
- **Trạng thái giao diện:** `StringVar`, `BooleanVar`… giữ giá trị gắn với widget. Trong lúc nhập, giá trị có thể chưa hợp lệ về nghiệp vụ.
- **Mô hình dữ liệu Python:** chuỗi, số, `dataclass` hoặc đối tượng nghiệp vụ đã được kiểm tra và chuyển kiểu.

Ví dụ, người dùng muốn nhập thời lượng `25` phút. Họ có thể xóa nội dung ô nhập rồi gõ `2`, sau đó gõ `5`. Chuỗi rỗng ở giữa thao tác là trạng thái giao diện bình thường, nhưng chưa phải một thời lượng hợp lệ để lưu.

```mermaid
flowchart TD
    A["Thao tác người dùng"] --> B["Widget nhập liệu"]
    B --> C["Biến Tk giữ bản nháp"]
    C --> D["Trace báo thay đổi"]
    D --> E["Thay lịch debounce đang chờ"]
    E --> F["Kiểm tra và hiển thị bản xem trước"]
    C --> G["Nút Lưu đọc bản nháp hiện tại"]
    G --> H{"Dữ liệu hợp lệ?"}
    H -->|Có| I["Thay mô hình Python đã chấp nhận"]
    H -->|Không| J["Báo lỗi và giữ mô hình cũ"]
    I --> K["Hoàn tác: nạp mô hình bằng set với cờ syncing"]
    K --> C
    C --> L["Widget hiển thị giá trị được đồng bộ"]
```

Không nhất thiết mọi lần gõ phím đều phải cập nhật mô hình đã lưu. Một thiết kế dễ hiểu là:

1. Biến Tk giữ bản nháp đang nhập.
2. Callback cập nhật thông báo hoặc bản xem trước.
3. Nút Lưu đọc toàn bộ bản nháp, kiểm tra và chỉ chấp nhận nếu hợp lệ.
4. Nút Hoàn tác nạp mô hình đã chấp nhận trở lại các biến Tk.

## 2. Dùng biến Tk để chia sẻ trạng thái giữa widget

### Khởi tạo có chủ sở hữu rõ ràng

Biến Tk không phải biến Python thông thường. Nó đại diện cho một biến nằm trong trình thông dịch Tcl/Tk và cần gắn với một ứng dụng Tk đang tồn tại.

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Đồng bộ một giá trị")

name = tk.StringVar(master=root, value="Lan")

entry = ttk.Entry(root, textvariable=name)
entry.pack(padx=16, pady=(16, 8))

ttk.Label(root, textvariable=name).pack(padx=16, pady=(0, 8))
ttk.Button(
    root,
    text="Đặt tên mẫu",
    command=lambda: name.set("Minh"),
).pack(padx=16, pady=(0, 16))

root.mainloop()
```

Ở đây, `Entry` và `Label` cùng tham chiếu biến `name`:

- Gõ trong `Entry` làm giá trị biến thay đổi và `Label` hiển thị theo.
- `name.set("Minh")` cập nhật cả hai widget.
- `name.get()` lấy giá trị hiện tại về Python.

`name = "Minh"` chỉ gán lại tên Python, không cập nhật biến Tcl/Tk đang được widget dùng. Vì vậy, hãy giữ đối tượng biến và thao tác qua `.get()`/`.set()`.

Nên truyền `master` tường minh và giữ tham chiếu tới biến trong suốt vòng đời widget, chẳng hạn `self.name_var`. Đừng dựa vào việc Tkinter tự tạo một cửa sổ gốc ngầm định, và đừng tạo biến trong hàm rồi bỏ hết tham chiếu Python khi widget vẫn còn dùng nó.

### Chọn loại biến theo cách sử dụng

| Loại | Giá trị Python khi đọc hợp lệ | Tình huống phù hợp |
|---|---|---|
| `StringVar` | `str` | Văn bản, nội dung ô nhập cần kiểm tra hoặc chuyển kiểu |
| `BooleanVar` | `bool` | Trạng thái bật/tắt, đánh dấu hoàn thành |
| `IntVar` | `int` | Lựa chọn số nguyên được kiểm soát, ví dụ nhóm radio dùng giá trị nguyên |
| `DoubleVar` | `float` | Giá trị số thực được điều khiển hợp lệ, ví dụ một số thanh trượt |

`textvariable` thường được dùng cho văn bản ở `Entry` và `Label`. `variable` thường được dùng cho trạng thái lựa chọn của `Checkbutton` hoặc `Radiobutton`. Cần xem đúng tùy chọn mà widget hỗ trợ, không thay hai tên này cho nhau một cách máy móc.

```python
completed = tk.BooleanVar(master=root, value=False)
check = ttk.Checkbutton(
    root,
    text="Đã hoàn thành",
    variable=completed,
)
```

Với `Checkbutton` bật/tắt thông thường, `BooleanVar` là lựa chọn dễ hiểu. Nếu muốn các giá trị như `"yes"` và `"no"`, có thể dùng `StringVar` với `onvalue` và `offvalue` tương ứng.

### Đừng dùng loại biến làm bộ kiểm tra dữ liệu nhập

Một `Entry` gắn `IntVar` vẫn có thể đi qua trạng thái rỗng hoặc chứa chuỗi không chuyển thành số nguyên được. Khi đó, `.get()` có thể phát sinh `tk.TclError`; việc chọn `IntVar` không tự biến ô nhập thành biểu mẫu số an toàn.

Với ô số cho phép người dùng gõ tự do, cách đơn giản là giữ `StringVar`, rồi chuyển kiểu ở ranh giới nghiệp vụ:

```python
def parse_minutes(raw: str) -> int:
    raw = raw.strip()
    if not raw.isascii() or not raw.isdecimal():
        raise ValueError("Thời lượng phải gồm các chữ số từ 0 đến 9.")

    value = int(raw)
    if not 1 <= value <= 240:
        raise ValueError("Thời lượng phải từ 1 đến 240 phút.")
    return value
```

Quy tắc ở đây cố ý chỉ nhận chữ số ASCII, không nhận dấu âm, dấu thập phân hoặc chuỗi rỗng. Nếu nghiệp vụ cho phép dạng khác, phải thay quy tắc một cách rõ ràng. Đối với chuỗi đầu vào có thể rất dài, cũng cần giới hạn độ dài phù hợp trước khi chuyển kiểu.

## 3. Callback: truyền hàm, hiểu đúng chữ ký

Một callback là hàm được Tkinter gọi khi một sự kiện hoặc thời điểm xảy ra. Các cơ chế đăng ký khác nhau truyền đối số khác nhau.

| Cơ chế | Ví dụ đăng ký | Chữ ký thường dùng |
|---|---|---|
| Lệnh của nút | `command=save` | `save()` không nhận đối số |
| Sự kiện widget | `entry.bind("<Return>", on_return)` | `on_return(event)` nhận đối tượng sự kiện |
| Theo dõi biến | `var.trace_add("write", on_change)` | `on_change(name, index, mode)` nhận ba đối số mô tả biến |
| Lịch hẹn | `root.after(500, refresh)` | `refresh()` không nhận đối số nếu không truyền thêm đối số khi hẹn |

Đăng ký hàm, không gọi hàm ngay lúc dựng giao diện:

```python
# Đúng: Tkinter giữ hàm để gọi khi người dùng bấm.
button = ttk.Button(root, text="Lưu", command=save)

# Sai cho mục đích trên: save() chạy ngay lúc tạo nút.
# button = ttk.Button(root, text="Lưu", command=save())
```

Có thể dùng hàm trung gian nếu cần đối số:

```python
def choose_priority(level):
    print("Mức ưu tiên:", level)

for level in (1, 2, 3):
    ttk.Button(
        root,
        text=str(level),
        command=lambda value=level: choose_priority(value),
    ).pack()
```

`value=level` giữ giá trị của từng lượt lặp. Nếu chỉ viết `lambda: choose_priority(level)`, các callback sẽ đọc `level` khi được gọi, thường dẫn đến cả ba nút cùng dùng giá trị cuối.

Khi muốn dùng cùng một thao tác cho nút và phím Enter, nên viết một hàm nghiệp vụ không nhận sự kiện, rồi nối qua callback nhỏ:

```python
# save() là thao tác chung đã được định nghĩa.
entry.bind("<Return>", lambda event: save())
```

Không cần thêm tham số `event` vào mọi hàm chỉ để thỏa một kiểu đăng ký.

## 4. Theo dõi thay đổi bằng `trace_add`

`trace_add("write", callback)` dùng khi cần phản ứng mỗi khi một biến Tk được ghi. Nó không chỉ theo dõi việc gõ bàn phím: gọi `.set()` trong chương trình cũng có thể kích hoạt callback.

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
source = tk.StringVar(master=root, value="")
summary = tk.StringVar(master=root, value="0 ký tự")


def update_summary(*_trace_args):
    summary.set(f"{len(source.get())} ký tự")


token = source.trace_add("write", update_summary)

ttk.Entry(root, textvariable=source).pack(padx=16, pady=8)
ttk.Label(root, textvariable=summary).pack(padx=16, pady=8)


def close():
    source.trace_remove("write", token)
    root.destroy()


root.protocol("WM_DELETE_WINDOW", close)
root.mainloop()
```

Ba đối số trace mô tả tên biến Tcl, chỉ số phần tử nếu là mảng Tcl và loại thao tác. Chúng không phải giá trị mới của ô nhập; muốn giá trị hiện tại, hãy gọi `.get()`. Khi không cần ba thông tin đó, `*_trace_args` thể hiện việc bỏ qua có chủ đích.

`trace_add` trả về một mã đăng ký. Muốn tháo đúng trace, lưu mã đó và gọi `trace_remove` trên chính biến cùng chế độ đã đăng ký. Không đăng ký trace lại sau mỗi lần nhấn nút hoặc mỗi lần tải dữ liệu, vì sẽ tích lũy nhiều callback giống nhau.

### Ghi nhiều trường là một giao dịch ở mức ứng dụng

Giả sử tải một bản ghi gồm tên, thời lượng và trạng thái. Ba lần `.set()` có thể kích hoạt ba callback khi biểu mẫu mới chỉ được điền một phần. Dùng một cờ để các callback bỏ qua giai đoạn nạp, rồi chủ động tính lại đúng một lần:

```python
self.syncing = True
try:
    self.title_var.set(model.title)
    self.minutes_var.set(str(model.minutes))
    self.done_var.set(model.done)
finally:
    self.syncing = False

self.refresh_preview()
```

Callback theo dõi đầu vào phải kiểm tra `self.syncing` và thoát sớm. `try/finally` giúp cờ được khôi phục nếu có lỗi giữa quá trình nạp.

Không nên coi trace là nơi tự do sửa qua lại nhiều biến mà không có quy tắc. Những chuỗi như A thay đổi B rồi B lại thay đổi A khiến thứ tự cập nhật khó đoán, tạo trạng thái trung gian không mong muốn. Hành vi trace của Tcl cũng không giống một hệ thống sự kiện Python có bảo đảm gọi đệ quy tùy ý. Cách dễ bảo trì hơn là xác định nguồn dữ liệu, chặn giai đoạn đồng bộ và chỉ cập nhật đầu ra dẫn xuất ở một nơi.

## 5. Hẹn công việc trong vòng lặp sự kiện

Tkinter xử lý nhập liệu, vẽ lại cửa sổ và callback thông qua vòng lặp sự kiện của `mainloop()`. Trong mô hình thông thường, các công việc giao diện cùng chạy trên luồng đã tạo Tk. Một callback chưa trả về sẽ giữ vòng lặp, khiến các thao tác khác phải đợi.

### `after` trả về ngay, callback chạy sau

```python
job_id = root.after(500, refresh_preview)
```

Lệnh này đăng ký để gọi `refresh_preview` sau ít nhất khoảng 500 mili giây khi vòng lặp có thể xử lý. Nó trả về ngay một mã lịch hẹn, không đợi nửa giây trong callback hiện tại.

Có thể truyền đối số sau tên hàm:

```python
root.after(500, print, "Đã đến lượt callback")
```

Các điểm dễ nhầm:

- `after` với callback là **một lần**, không phải lịch lặp tự động.
- Thời gian là mili giây; `1000` tương ứng một giây.
- Nếu callback trước đó mất hai giây, lịch hẹn 500 ms cũng phải chờ. Đây không phải bộ định thời thời gian thực.
- `root.after(500)` không có callback là dạng chờ đồng bộ; không dùng nó để làm giao diện phản hồi tốt hơn.
- `root.after(0, fn)` vẫn lên lịch cho vòng lặp; nó không tạo luồng nền.
- `root.after_idle(fn)` lên lịch khi vòng lặp không có sự kiện khác cần xử lý ngay; không bảo đảm chạy đúng một hạn chót.

Không viết `time.sleep()` hoặc vòng `while` chờ trong callback để làm đồng hồ. Cũng không dùng `root.update()` liên tục như một cách chữa cháy cho callback dài: nó có thể mở đường cho sự kiện khác chạy vào lúc trạng thái ứng dụng đang cập nhật dở.

### Tác vụ định kỳ phải tự lên lịch lần tiếp theo

```python
clock_job = None
closing = False


def tick():
    global clock_job
    clock_job = None  # Lịch hẹn vừa được thực thi không còn đang chờ.
    if closing:
        return

    update_clock_text()  # Một thao tác ngắn đã được định nghĩa.
    clock_job = root.after(1000, tick)
```

Gọi `tick()` một lần để bắt đầu. Không gọi `tick()` ở nhiều nơi nếu mỗi lần gọi lại tạo một chuỗi lịch lặp mới. Nếu vô tình bắt đầu hai chuỗi, việc chỉ giữ một mã trong `clock_job` sẽ không giúp hủy được chuỗi còn lại.

Mẫu này chờ khoảng một giây sau khi lần cập nhật trước kết thúc, nên có thể trôi nhịp. Với đồng hồ hiển thị giờ hiện tại, hãy đọc lại thời gian thực ở mỗi lượt. Với bộ đếm thời lượng, nên tính từ mốc `time.monotonic()` thay vì giả định mỗi callback tương ứng chính xác một giây đã trôi qua.

### Debounce: chỉ xử lý sau khi người dùng tạm dừng nhập

Tính lại một bản xem trước nhỏ sau mỗi ký tự thường không sao. Nhưng với lọc dữ liệu, kiểm tra nhiều trường hoặc chuẩn bị yêu cầu tìm kiếm, có thể chờ người dùng ngừng gõ một khoảng ngắn.

```python
preview_job = None


def on_input(*_trace_args):
    global preview_job
    if preview_job is not None:
        root.after_cancel(preview_job)
    preview_job = root.after(350, run_preview)


def run_preview():
    global preview_job
    preview_job = None
    refresh_preview()
```

Mỗi lần thay đổi sẽ hủy lịch cũ rồi đặt lịch mới. Nếu người dùng gõ năm ký tự trong thời gian ngắn, chỉ lần cập nhật sau khoảng dừng cuối mới chạy. Đây là **debounce**, không phải giới hạn một lần xử lý cho mỗi khoảng thời gian cố định.

Đoạn minh họa trên chưa chứa toàn bộ quy trình đóng cửa sổ. Ví dụ hoàn chỉnh phía dưới bổ sung quản lý vòng đời cho cả lịch debounce và lịch định kỳ.

## 6. Hủy lịch hẹn gắn với vòng đời cửa sổ

`after_cancel(job_id)` dùng để hủy một callback còn đang chờ. Cần giữ đúng mã mà `after` hoặc `after_idle` trả về, không giữ kết quả của hàm callback và không truyền `None` như một mã giả.

Một quy ước hữu ích là:

- `None`: không có lịch đang chờ.
- Có mã: ứng dụng đang sở hữu một lịch cần quản lý.
- Khi callback bắt đầu: xóa mã trước khi xử lý.
- Khi hủy: lấy mã ra khỏi trạng thái rồi gọi `after_cancel`.

`after_cancel` không dừng được công việc đã bắt đầu chạy, không hoàn tác tác dụng trước đó và không hủy một luồng hay yêu cầu HTTP. Trong vòng lặp Tk đơn luồng thông thường, thao tác đóng cửa sổ chỉ được xử lý sau khi callback hiện tại trả quyền điều khiển.

### Thứ tự đóng an toàn

1. Đánh dấu đang đóng để callback không tạo công việc mới.
2. Hủy mọi lịch hẹn thuộc phần giao diện này khi đối tượng Tk dùng để đăng ký vẫn còn sống.
3. Tháo trace nếu ứng dụng đã đăng ký chúng.
4. Sau cùng mới `destroy()` cửa sổ.

Gắn quy trình này vào `WM_DELETE_WINDOW` để xử lý nút X trên thanh tiêu đề. Nút Thoát do ứng dụng tạo cũng phải gọi cùng hàm đóng, không đi đường tắt tới `destroy()`.

`quit()` chỉ yêu cầu thoát vòng lặp sự kiện hiện tại, không tương đương với phá hủy widget. Nó không thay thế quy trình thu hồi lịch hẹn và dọn tài nguyên. Cũng không nên giả định việc phá hủy một widget con sẽ hủy mọi lịch đã đăng ký qua cửa sổ gốc và đang tham chiếu widget đó.

Với ứng dụng nhiều cửa sổ, mỗi màn hình nên sở hữu các lịch của mình. Khi đóng một `Toplevel`, chỉ hủy lịch của màn hình đó; không phá cửa sổ gốc hay hủy lịch của màn hình khác. Ví dụ tiếp theo chỉ có một cửa sổ để tập trung vào nguyên tắc sở hữu.

## 7. Ví dụ hoàn chỉnh: biểu mẫu công việc có bản xem trước

**Kịch bản đầu-cuối:** Người dùng mở biểu mẫu với công việc `Ôn tập Tkinter`, thời lượng `25` phút và trạng thái chưa hoàn thành. Họ đổi tên thành `Viết báo cáo`, nhập `45`, đánh dấu đã hoàn thành rồi bấm Lưu ngay. Sản phẩm là một chương trình desktop chạy độc lập, hiển thị bản xem trước, giữ bản đã chấp nhận trong phiên và dọn cả hai lịch hẹn khi đóng.

Ứng dụng dưới đây có:

- Một mô hình Python giữ bản đã lưu trong phiên.
- Ba biến Tk giữ bản nháp đang chỉnh sửa.
- Một trace chung cho các thay đổi đầu vào.
- Một bản xem trước cập nhật sau 350 ms ngừng nhập.
- Một đồng hồ cập nhật định kỳ.
- Một nơi quản lý lịch hẹn theo tên và một quy trình đóng duy nhất.

Nút **Lưu trong phiên** chỉ thay mô hình trong bộ nhớ, không ghi tệp và không gọi cơ sở dữ liệu. Khi khởi động lại chương trình, dữ liệu trở về giá trị ban đầu. Việc ghi bền vững là trách nhiệm riêng, không nên được ngầm hiểu từ một biến Tk.

Lưu đoạn mã thành một tệp Python và chạy trong môi trường có Tkinter cùng khả năng mở cửa sổ desktop. Môi trường máy chủ không có màn hình có thể không tạo được `Tk()` dù phần còn lại của Python vẫn hoạt động.

```python
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass
from datetime import datetime
from typing import Callable


@dataclass(frozen=True)
class TaskDraft:
    title: str
    minutes: int
    done: bool


class TaskApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Bản nháp công việc")

        self.closing = False
        self.syncing = False
        self.jobs: dict[str, str] = {}
        self.traces: list[tuple[tk.Variable, str]] = []
        self.saved_draft = TaskDraft("Ôn tập Tkinter", 25, False)

        self.title_var = tk.StringVar(master=root)
        self.minutes_var = tk.StringVar(master=root)
        self.done_var = tk.BooleanVar(master=root, value=False)
        self.preview_var = tk.StringVar(master=root)
        self.status_var = tk.StringVar(master=root)
        self.clock_var = tk.StringVar(master=root)

        self._build_widgets()

        for variable in (
            self.title_var,
            self.minutes_var,
            self.done_var,
        ):
            token = variable.trace_add("write", self._on_input)
            self.traces.append((variable, token))

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._load_saved()
        self._tick()

    def _build_widgets(self):
        frame = ttk.Frame(self.root, padding=16)
        frame.grid(sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Công việc").grid(
            row=0, column=0, sticky="w", padx=(0, 12)
        )
        title_entry = ttk.Entry(
            frame, textvariable=self.title_var, width=36
        )
        title_entry.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(frame, text="Số phút (1–240)").grid(
            row=1, column=0, sticky="w", padx=(0, 12)
        )
        ttk.Entry(frame, textvariable=self.minutes_var).grid(
            row=1, column=1, sticky="ew", pady=4
        )

        ttk.Checkbutton(
            frame,
            text="Đã hoàn thành",
            variable=self.done_var,
        ).grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(
            frame, textvariable=self.preview_var, wraplength=440
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=12)

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="w")
        ttk.Button(
            buttons, text="Lưu trong phiên", command=self._save
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            buttons, text="Hoàn tác", command=self._load_saved
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            buttons, text="Thoát", command=self.close
        ).pack(side="left")

        ttk.Label(
            frame, textvariable=self.status_var, wraplength=440
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(12, 4))
        ttk.Label(frame, textvariable=self.clock_var).grid(
            row=6, column=0, columnspan=2, sticky="w"
        )
        title_entry.focus_set()

    def _cancel(self, name: str):
        job_id = self.jobs.pop(name, None)
        if job_id is not None:
            self.root.after_cancel(job_id)

    def _schedule(
        self,
        name: str,
        delay_ms: int,
        callback: Callable[[], None],
    ):
        if self.closing:
            return
        self._cancel(name)

        def run():
            # Lịch hiện tại đã bắt đầu; không còn là việc đang chờ.
            self.jobs.pop(name, None)
            if not self.closing:
                callback()

        self.jobs[name] = self.root.after(delay_ms, run)

    def _on_input(self, *_trace_args):
        if self.closing or self.syncing:
            return
        self.status_var.set("Bản nháp đã thay đổi; chưa lưu.")
        self.preview_var.set("Đang chờ cập nhật bản xem trước…")
        self._schedule("preview", 350, self._refresh_preview)

    def _read_draft(self) -> TaskDraft:
        title = self.title_var.get().strip()
        if not title:
            raise ValueError("Tên công việc không được để trống.")

        raw = self.minutes_var.get().strip()
        # Giới hạn trước khi int() và chỉ nhận chữ số ASCII.
        if (
            not 1 <= len(raw) <= 3
            or not raw.isascii()
            or not raw.isdecimal()
        ):
            raise ValueError("Số phút phải là số nguyên từ 1 đến 240.")

        minutes = int(raw)
        if not 1 <= minutes <= 240:
            raise ValueError("Số phút phải nằm trong khoảng 1 đến 240.")

        return TaskDraft(title, minutes, self.done_var.get())

    def _refresh_preview(self):
        try:
            draft = self._read_draft()
        except ValueError as exc:
            self.preview_var.set(f"Chưa thể xem trước: {exc}")
            return

        state = "đã hoàn thành" if draft.done else "chưa hoàn thành"
        self.preview_var.set(
            f"Xem trước: {draft.title} | {draft.minutes} phút | {state}"
        )

    def _save(self):
        if self.closing:
            return
        # Nút Lưu phải dùng dữ liệu hiện tại, không đợi debounce.
        self._cancel("preview")
        try:
            draft = self._read_draft()
        except ValueError as exc:
            self.preview_var.set(f"Chưa thể xem trước: {exc}")
            self.status_var.set(f"Chưa lưu: {exc}")
            return

        self.saved_draft = draft
        self._refresh_preview()
        self.status_var.set("Đã lưu trong bộ nhớ của phiên hiện tại.")

    def _load_saved(self):
        if self.closing:
            return
        self._cancel("preview")
        self.syncing = True
        try:
            self.title_var.set(self.saved_draft.title)
            self.minutes_var.set(str(self.saved_draft.minutes))
            self.done_var.set(self.saved_draft.done)
        finally:
            self.syncing = False

        self._refresh_preview()
        self.status_var.set("Đã nạp bản lưu trong phiên.")

    def _tick(self):
        if self.closing:
            return
        self.clock_var.set(datetime.now().strftime("Giờ hiện tại: %H:%M:%S"))
        self._schedule("clock", 1000, self._tick)

    def close(self):
        if self.closing:
            return
        self.closing = True

        # Sao chép tên vì _cancel() làm thay đổi từ điển jobs.
        for name in list(self.jobs):
            self._cancel(name)

        for variable, token in self.traces:
            variable.trace_remove("write", token)
        self.traces.clear()

        self.root.destroy()


def main():
    root = tk.Tk()
    TaskApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
```

Ví dụ dùng chú thích kiểu dạng `dict[str, str]`, yêu cầu Python 3.9 trở lên. Không có thư viện bên thứ ba trong mã; tùy bản phân phối hệ điều hành, hỗ trợ Tkinter có thể cần được cài riêng với Python.

### Kết quả và nhánh ngoại lệ của kịch bản

1. Lúc mở, bản xem trước hiện `Ôn tập Tkinter | 25 phút | chưa hoàn thành`, có tiền tố `Xem trước:`; đồng hồ hiển thị giờ hiện tại.
2. Sau khi nhập bộ giá trị mới và bấm Lưu ngay, `saved_draft` trở thành `TaskDraft("Viết báo cáo", 45, True)`, bản xem trước phản ánh ba giá trị đó và trạng thái báo đã lưu trong bộ nhớ.
3. Đổi số phút thành `241` rồi bấm Lưu: xuất hiện thông báo chưa lưu; mô hình vẫn giữ `45` phút, không bị thay bằng dữ liệu sai. Xóa hết ô phút cũng đi vào nhánh báo lỗi thay vì gây lỗi chuyển kiểu ngoài kiểm soát.
4. Bấm Hoàn tác: cả ba trường trở về bộ giá trị hợp lệ đã lưu; cờ `syncing` ngăn các trace xử lý các bản nạp dở.
5. Gõ thêm một ký tự rồi đóng ngay bằng X: lịch `preview` còn chờ và lịch `clock` đều bị hủy trước `destroy()`. Mở lại chương trình sẽ thấy dữ liệu ban đầu vì ví dụ không lưu bền vững.

Ba phần phân tích sau tương ứng ba quyết định thiết kế: sở hữu lịch theo tên, tách bản xem trước khỏi nguồn dữ liệu cần lưu và tránh hai cơ chế cùng xử lý một thay đổi.

### Vì sao quản lý lịch theo tên?

Từ điển `jobs` lưu riêng hai công việc: `"preview"` và `"clock"`. Việc thay lịch xem trước không làm mất mã của đồng hồ. `_schedule()` hủy lịch cùng tên trước khi đặt lịch mới, nên mỗi tên có nhiều nhất một lịch đang chờ.

Hàm `run()` xóa mã trước khi chạy callback. Vì vậy, khi `_tick()` lên lịch lượt tiếp theo, từ điển phản ánh đúng lượt mới, không còn mã của lượt đã chạy. Quy tắc này dựa trên việc toàn bộ thao tác quản lý lịch diễn ra trong cùng luồng Tk, không có luồng khác sửa `jobs` và không dùng vòng lặp sự kiện lồng bên trong callback.

Ứng dụng không bọc mọi lệnh Tk trong `except Exception`. Nó giữ quy tắc sở hữu rõ ràng: chỉ `close()` phá cửa sổ, và việc hủy diễn ra trước khi phá. Nếu mã mở rộng cho phép đường đóng khác, cần sửa lại vòng đời đó thay vì im lặng bỏ qua mọi `TclError` rồi tiếp tục chạy trong trạng thái không xác định.

### Vì sao Lưu không dùng bản xem trước làm nguồn dữ liệu?

Bản xem trước có thể chưa được cập nhật vì còn chờ debounce. Nếu người dùng gõ xong và bấm Lưu ngay, đọc lại trực tiếp các biến Tk bảo đảm lấy dữ liệu mới nhất. `_save()` hủy lịch xem trước cũ, kiểm tra bản nháp hiện tại rồi mới thay `saved_draft`.

Bản xem trước là đầu ra dẫn xuất, không phải mô hình. Nội dung một `Label` không nên trở thành nơi chương trình đọc ngược lại để suy ra dữ liệu cần lưu.

### Vì sao không có `command` trên `Checkbutton`?

Trace của `done_var` đã gọi `_on_input()` khi trạng thái thay đổi. Thêm `command=self._on_input` vào chính `Checkbutton` có thể làm cùng một thay đổi được xử lý hai lần. Chỉ kết hợp nhiều cơ chế khi chúng có nhiệm vụ riêng, chẳng hạn trace cập nhật bản nháp còn một lệnh riêng thực hiện hành động khác có chủ đích.

## 8. Khi tác vụ thực tế dài hơn một callback ngắn

`after` chỉ chọn thời điểm chạy, không làm tác vụ nhẹ đi và không chuyển nó sang luồng nền. Đoạn sau vẫn làm đứng giao diện trong lúc chờ mạng:

```python
# Không phải giải pháp bất đồng bộ:
# root.after(350, lambda: blocking_api_request())
```

Với truy vấn cơ sở dữ liệu, đọc tệp lớn, gọi API hoặc xử lý nặng, có thể chọn một trong hai hướng:

- Chia công việc thành các bước nhỏ, mỗi bước ngắn rồi trả quyền điều khiển và hẹn bước tiếp theo.
- Thực hiện phần không đụng giao diện ở worker thread hoặc process phù hợp; chuyển kết quả về luồng Tk để cập nhật widget.

Một mẫu dễ quản lý là worker đẩy kết quả vào `queue.Queue`, còn luồng Tk dùng `after` kiểm tra hàng đợi định kỳ. Tránh cho worker trực tiếp gọi widget, `.set()` biến Tk hoặc tự quản lý lịch giao diện. Khi đóng cửa sổ, lịch kiểm tra hàng đợi cũng phải được hủy; yêu cầu dừng worker cần cơ chế riêng, ví dụ cờ hoặc `threading.Event` cho công việc có hỗ trợ dừng hợp tác.

Ngoài ra, hủy lịch debounce không hủy được yêu cầu đã gửi. Nếu yêu cầu tìm kiếm A chạy trước, B chạy sau nhưng A trả kết quả muộn hơn B, giao diện có thể bị ghi đè bằng kết quả cũ. Khi mở rộng sang API, hãy gắn số phiên bản cho đầu vào hoặc mã yêu cầu, và chỉ chấp nhận kết quả nếu nó vẫn thuộc bản nháp hiện tại. Đây là vấn đề khác với hủy một callback còn đang chờ.

## 9. Kiểm tra hành vi và chẩn đoán lỗi

Có thể kiểm tra ví dụ bằng các tình huống sau mà không cần thay đổi mã:

| Thao tác | Kết quả cần quan sát |
|---|---|
| Mở ứng dụng | Bản xem trước có công việc ban đầu, đồng hồ tiếp tục thay đổi |
| Gõ nhanh nhiều ký tự vào tên | Bản xem trước chờ một khoảng ngắn sau lần nhập cuối mới cập nhật |
| Xóa hết số phút | Có thông báo không hợp lệ, chương trình không văng lỗi vì ép kiểu |
| Nhập `0`, `241` hoặc chữ | Không thể lưu, mô hình đã lưu trước đó không bị thay thế |
| Nhập dữ liệu hợp lệ rồi bấm Lưu ngay | Bản mới được lưu dù debounce chưa đến hạn |
| Sửa dữ liệu rồi bấm Hoàn tác | Cả ba trường trở về bản đã lưu; không hiện ba trạng thái nạp dở |
| Bật/tắt Đã hoàn thành | Bản xem trước phản ánh trạng thái mới |
| Gõ rồi đóng ngay bằng nút X | Lịch xem trước và đồng hồ đều được thu hồi trước khi phá cửa sổ |
| Mở lại rồi đóng bằng nút Thoát | Cùng đi qua quy trình đóng, không còn callback truy cập widget đã hủy |

Nếu cần đo số lần chạy debounce, có thể tạm thêm một bộ đếm hoặc dòng ghi log trong `_refresh_preview()`. Không kết luận từ thời gian chính xác đến mili giây; hãy kiểm tra các tính chất: chỉ có một lịch chờ cho mỗi tên, đầu vào mới thay thế lịch cũ và không còn cập nhật sau khi đóng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hàm Lưu chạy ngay khi mở cửa sổ với `command=save()` | Python gọi hàm trong lúc dựng nút; giá trị trả về bị dùng thay cho callback nên bấm nút không thực hiện thao tác mong muốn. | Đổi thành `command=save`; nếu cần đối số, dùng `lambda: save(record_id)` với giá trị đã được giữ đúng. |
| Callback báo thiếu hoặc thừa đối số | `command` thường không truyền đối số, `bind` truyền sự kiện và trace truyền ba thông tin biến; dùng chung chữ ký một cách máy móc gây `TypeError`. | Dùng `save()` làm thao tác chung, nối Enter bằng `lambda event: save()`; callback trace đọc giá trị bằng `.get()` và nhận `*_trace_args` khi không cần thông tin trace. |
| Gán `name = "Minh"` nhưng widget không đổi | Chỉ tên Python được gán lại, biến Tcl/Tk mà widget tham chiếu không thay đổi; còn có nguy cơ mất tham chiếu tới đối tượng biến. | Giữ `self.name_var` suốt vòng đời giao diện và gọi `self.name_var.set("Minh")`. |
| Xóa ô số làm `IntVar.get()` phát sinh `TclError` | Trạng thái nhập trung gian không chuyển kiểu được; chọn `IntVar` không tự kiểm tra dữ liệu nghiệp vụ. | Dùng `StringVar` cho ô nhập tự do, kiểm tra độ dài/chữ số/miền giá trị trong hàm đọc bản nháp và hiển thị lỗi mà không thay mô hình đã lưu. |
| Một thay đổi chạy nhiều callback giống nhau | Trace bị đăng ký lặp sau mỗi lần nạp, hoặc cùng một tác dụng được gắn vào cả trace lẫn `command`; thao tác có thể chạy hai lần. | Chỉ đăng ký trace một lần khi khởi tạo, giữ token để tháo lúc đóng; chọn một đường cập nhật chính và dùng cờ `syncing` khi nạp nhiều trường. |
| Đồng hồ có nhiều chuỗi chạy hoặc không hủy hết được | Khởi động tick nhiều lần và ghi đè mã lịch cũ làm mất quyền quản lý một số lịch đang chờ. | Giữ mã riêng theo tên, hủy lịch cùng tên trước khi thay, xóa mã khi callback bắt đầu và bảo vệ thao tác Bắt đầu/Tiếp tục khỏi gọi lặp. |
| Giao diện đứng dù đã bọc yêu cầu mạng trong `after` | Callback vẫn chạy trên luồng Tk và chặn vòng lặp; `after` không tạo worker thread. | Chia công việc thành bước ngắn hoặc dùng worker cho phần không đụng Tk; đưa kết quả qua hàng đợi để luồng Tk cập nhật widget. |
| Xuất hiện lỗi command/widget sau khi đóng | Lịch còn chờ tham chiếu widget đã hủy, hoặc nút Thoát gọi thẳng `destroy()` và bỏ qua dọn dẹp. | Cho nút X và nút Thoát gọi cùng `close()`: đặt cờ đóng, hủy mọi mã đang sở hữu, tháo trace rồi mới `destroy()`; không chữa bằng cách nuốt mọi ngoại lệ. |

## Bài thực hành

Bốn bài độc lập, mỗi bài bắt đầu từ chương trình `TaskApp` nguyên bản ở mục 7, không yêu cầu đã làm bài trước. Với phép đo số lần xem trước, đặt bộ đếm về 0 sau khi ứng dụng khởi tạo để không tính lần nạp ban đầu; không có thao tác mới trong khoảng quan sát nếu đề không nói khác.

### Bài 1 — Cập nhật ngay mà không để sót lịch cũ

**Đầu vào:** Biểu mẫu đang có `Ôn tập Tkinter`, `25`, chưa hoàn thành. Đổi tên thành `Đọc tài liệu` rồi bấm một nút mới “Cập nhật ngay” trước khi lịch 350 ms chạy.

**Yêu cầu đầu ra:** Bản xem trước hiện tên mới ngay, `jobs` không còn khóa `"preview"`, và số lần gọi `_refresh_preview()` chỉ tăng 1, không tăng thêm khi đã qua hạn của lịch cũ và vòng lặp được xử lý. `saved_draft` vẫn giữ tên ban đầu vì đây không phải nút Lưu. Viết callback và nối nó với nút mới; không tạo thêm lịch hẹn trong callback đó.

### Bài 2 — Đồng bộ ghi chú và xử lý giới hạn

**Đầu vào:** Thêm ghi chú ban đầu `Mang sổ`, cho phép rỗng và tối đa 120 ký tự tính bằng `len()` của chuỗi Python, không tự cắt hay xóa nội dung nhập. Dữ liệu kiểm tra gồm `"a" * 120` và `"a" * 121`; các trường khác giữ hợp lệ.

**Yêu cầu đầu ra:** Ghi chú tham gia bản nháp, mô hình đã lưu, trace, xem trước và Hoàn tác. Chuỗi 120 ký tự lưu được; chuỗi 121 ký tự báo lỗi nhưng vẫn còn trong ô để sửa và không thay mô hình. Sau lỗi, Hoàn tác khôi phục chính chuỗi 120 ký tự đã lưu. Nêu các vị trí cần sửa và quy tắc kiểm tra, không chỉ thêm một `Entry`.

### Bài 3 — Tạm dừng và tiếp tục đồng hồ có tính lặp an toàn

**Đầu vào:** Đồng hồ đang chạy. Người dùng bấm “Tạm dừng” hai lần, chờ qua hạn của lịch cũ, bấm “Tiếp tục” ba lần rồi đóng cửa sổ.

**Yêu cầu đầu ra:** Khi dừng, không còn khóa `"clock"` và giờ hiển thị giữ nguyên; bản xem trước vẫn hoạt động. Khi tiếp tục, đồng hồ cập nhật lại từ giờ thực tế và chỉ có một lịch `"clock"` đang chờ. Đóng cửa sổ sau đó không tạo lượt tick mới. Viết trạng thái điều khiển cùng các callback cần thay hoặc thêm.

### Bài 4 — Sở hữu tài nguyên khi có hai cửa sổ con

**Đầu vào:** Một `Tk` gốc và hai `Toplevel` A, B, mỗi cửa sổ có một `StringVar` riêng được tạo với `master=root`, một trace và một lịch xem trước 350 ms đăng ký qua `root.after`. Ghi `A1`, `B1` vào hai biến, đóng A trước khi lịch chạy, rồi tiếp tục đổi biến B thành `B2`.

**Yêu cầu đầu ra:** A hủy đúng lịch của A, tháo trace của A và không còn cập nhật widget đã hủy. B vẫn hiển thị `B2` sau khoảng dừng; root vẫn tồn tại. Thiết kế danh sách/từ điển sở hữu và hàm đóng có thể gọi lặp an toàn cho từng màn hình; khi đóng root, cả hai màn hình phải được dọn trước root. Không dùng cách quét và hủy toàn bộ lịch của ứng dụng khi chỉ đóng A.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Thêm phương thức sau và tạo nút với `command=self._preview_now` trong `_build_widgets()`:

```python
def _preview_now(self):
    if self.closing:
        return
    self._cancel("preview")
    self._refresh_preview()
```

`_cancel()` lấy và xóa mã trong `jobs` trước khi hủy; `_refresh_preview()` đọc bản nháp hiện tại, không ghi `saved_draft`. Vì không gọi `_schedule()`, không có lịch thay thế nào để cập nhật lần hai. Nếu cần đếm, chỉ tăng bộ đếm ở đầu `_refresh_preview()`, không tính các callback trace vì chúng chỉ đặt lịch.

**Bài 2.** Bổ sung `note: str = ""` vào cuối `TaskDraft`; khởi tạo bản đã lưu với ghi chú `Mang sổ`. Tạo `self.note_var = tk.StringVar(master=root)`, gắn `Entry` bằng `textvariable` và đưa biến vào bộ biến đăng ký trace đúng một lần. Trong `_read_draft()`, đọc và kiểm tra trước khi tạo mô hình:

```python
note = self.note_var.get()
if len(note) > 120:
    raise ValueError("Ghi chú không được vượt quá 120 ký tự.")
return TaskDraft(title, minutes, self.done_var.get(), note)
```

Đây là phần thay thế câu `return` cuối của `_read_draft()`, sau khi các trường cũ đã được kiểm tra. Trong khối `try` của `_load_saved()`, thêm `self.note_var.set(self.saved_draft.note)` để cùng chịu cờ `syncing`; thêm `draft.note` vào chuỗi xem trước. Điều kiện `> 120` chấp nhận rỗng và đúng 120 ký tự. Vì `_save()` chỉ gán `saved_draft` sau khi đọc toàn bộ thành công, trường hợp 121 ký tự giữ nguyên bản lưu và ô nhập, còn Hoàn tác nạp lại bản 120 ký tự.

**Bài 3.** Khởi tạo `self.clock_paused = False` trước lần `_tick()` đầu tiên. Thay điều kiện đầu `_tick()` bằng `if self.closing or self.clock_paused: return`, rồi giữ cách đọc `datetime.now()` và `_schedule("clock", 1000, self._tick)` hiện có. Thêm hai phương thức:

```python
def _pause_clock(self):
    if self.closing:
        return
    self.clock_paused = True
    self._cancel("clock")

def _resume_clock(self):
    if self.closing or not self.clock_paused:
        return
    self.clock_paused = False
    self._tick()
```

Nối hai nút với hai phương thức không có dấu ngoặc gọi. Dừng lặp vẫn an toàn vì `_cancel()` không làm gì khi không còn mã; tiếp tục lặp thoát sớm vì cờ đã chuyển thành `False`. Chỉ lịch `"clock"` bị hủy nên debounce xem trước không bị ảnh hưởng. `close()` sẵn có hủy tất cả lịch còn lại và đặt `closing` trước khi dọn, ngăn tái lập lịch lúc đóng.

**Bài 4.** Mỗi đối tượng màn hình giữ `window`, tham chiếu `root`, cờ `closing`, `jobs` riêng và `traces` riêng dạng `(variable, token)`. Có thể cùng dùng tên `"preview"` vì hai từ điển thuộc hai chủ sở hữu khác nhau. Trace thoát khi `closing`, hủy mã của chính màn hình trước khi gọi `root.after`, còn callback được hẹn xóa mã của mình khi bắt đầu và kiểm tra `closing` trước khi đụng widget. Hàm đóng của màn hình có dạng:

```python
def close(self):
    if self.closing:
        return
    self.closing = True
    for job_id in list(self.jobs.values()):
        self.root.after_cancel(job_id)
    self.jobs.clear()
    for variable, token in self.traces:
        variable.trace_remove("write", token)
    self.traces.clear()
    self.window.destroy()
```

Đăng ký hàm này cho `WM_DELETE_WINDOW` của từng `Toplevel`. Bộ điều phối đóng root gọi `close()` trên A và B trước khi `root.destroy()`; lời gọi lại trên A đã đóng chỉ trả về. Dùng `root.after` không chuyển quyền sở hữu lịch cho root về mặt thiết kế: A vẫn phải giữ mã và hủy nó khi A đóng. Tháo trace còn cần thiết vì các biến thuộc trình thông dịch của root vẫn có thể tồn tại sau khi A bị hủy; B không mất lịch hay trace của nó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `StringVar` phù hợp hơn `IntVar` cho một ô số mà người dùng có thể xóa trắng trong lúc sửa? Khi nào dữ liệu trở thành mô hình hợp lệ?
2. Gọi `.set()` bằng mã Python có kích hoạt trace `"write"` không? Điều đó ảnh hưởng gì khi nạp một biểu mẫu nhiều trường?
3. `after(0, fn)` và chạy `fn` trong worker thread khác nhau thế nào về nơi thực thi và khả năng làm đứng giao diện?
4. Nếu một callback đã bắt đầu chạy, `after_cancel` có dừng callback ấy hoặc hoàn tác kết quả của nó được không? Vì sao?
5. Trong ví dụ, vì sao bản xem trước không được dùng làm nguồn dữ liệu cho nút Lưu dù nó cũng hiển thị đầy đủ các trường?
6. Vì sao chỉ gọi `quit()` hoặc chỉ hủy một widget con chưa chứng minh được rằng các lịch hẹn liên quan đã được dọn?
7. Trace báo thay đổi giá trị và `command` của một nút chọn có cùng ý nghĩa không? Nêu nguy cơ khi dùng cả hai để thực hiện cùng một tác dụng.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `StringVar` biểu diễn được cả chuỗi rỗng và chuỗi nhập dở mà không đòi chuyển thành số khi đọc. Dữ liệu chỉ được chấp nhận sau khi hàm đọc đã kiểm tra định dạng, chuyển kiểu và kiểm tra miền giá trị; một bản xem trước hợp lệ cũng chưa đồng nghĩa đã bấm Lưu.
2. Có, trace theo dõi việc ghi vào biến Tcl/Tk, không chỉ thao tác bàn phím. Nạp ba trường có thể tạo ba lượt phản ứng với dữ liệu chưa đầy đủ; cờ `syncing` trong `try/finally` chặn các lượt ấy rồi ứng dụng chủ động tính lại một lần.
3. `after(0, fn)` xếp callback cho vòng lặp Tk chạy khi có thể, vẫn trên luồng Tk trong mô hình của bài nên `fn` dài vẫn làm đứng cửa sổ. Worker chạy phần việc ngoài luồng giao diện; kết quả phải chuyển về luồng Tk thay vì cập nhật widget trực tiếp.
4. Không. Mã lịch dùng để thu hồi công việc còn chờ; khi callback đã chạy, việc tính toán hoặc tác dụng phụ không còn là một lịch có thể hủy. Muốn dừng công việc dài cần thiết kế chia nhỏ hoặc dừng hợp tác riêng, không trông vào `after_cancel`.
5. Debounce khiến bản xem trước có thể còn mang dữ liệu trước lần gõ cuối. Nút Lưu phải đọc và kiểm tra trực tiếp các biến bản nháp ngay khi bấm để không lưu nhầm dữ liệu cũ; bản xem trước chỉ là đầu ra dẫn xuất.
6. `quit()` chỉ kết thúc vòng lặp hiện tại, không thay thế `destroy()` hay việc thu hồi tài nguyên. Phá widget con cũng không bảo đảm đã hủy lịch đăng ký qua root đang giữ callback tham chiếu widget đó; cần kiểm tra mã lịch theo chủ sở hữu và dọn trước khi phá cửa sổ.
7. Không hoàn toàn: trace quan sát ghi biến, kể cả `.set()` từ mã, còn `command` là đường thực thi hành động của widget và có thể không phản ánh mọi thay đổi từ mã. Nếu cả hai cùng gọi một thao tác, một lần người dùng bật/tắt có thể xử lý lặp; cần chọn một đường cập nhật hoặc tách rõ nhiệm vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi biến Tk có `master` rõ ràng và được giữ tham chiếu trong suốt vòng đời widget sử dụng nó.
- [ ] `textvariable`/`variable` được chọn theo đúng widget; cập nhật giá trị bằng `.set()` chứ không gán lại tên đối tượng biến.
- [ ] Callback đăng ký dưới dạng hàm và nhận đúng đối số của `command`, `bind`, trace hoặc `after`.
- [ ] Ô số xử lý được chuỗi rỗng, chữ, `0`, `241` và chuỗi quá dài bằng thông báo, không thay mô hình đã lưu khi dữ liệu sai.
- [ ] Nạp nhiều trường có cờ `syncing` được khôi phục trong `finally`, rồi cập nhật bản xem trước đúng một lần.
- [ ] Mỗi tên công việc chỉ có tối đa một lịch chờ; thay lịch hủy mã cũ và callback bắt đầu xóa mã đã chạy.
- [ ] Gõ liên tiếp tạo một lượt xem trước sau khoảng dừng cuối; bấm Lưu ngay vẫn dùng dữ liệu vừa nhập.
- [ ] Đồng hồ không bị khởi động thành nhiều chuỗi; thời gian hiển thị được đọc từ nguồn thời gian, không đếm số lần callback như số giây chính xác.
- [ ] Không có `sleep()`, vòng chờ hay thao tác mạng/đọc tệp dài trên luồng Tk; worker nếu có không trực tiếp cập nhật widget hoặc biến Tk.
- [ ] Nút X và nút Thoát đi chung một đường: đặt cờ đóng, hủy lịch sở hữu, tháo trace rồi mới phá cửa sổ.
- [ ] Đóng ngay sau khi nhập không để callback truy cập widget đã hủy; với nhiều cửa sổ, đóng một màn hình không làm mất lịch của màn hình khác.
- [ ] Thử mở lại ứng dụng xác nhận đúng phạm vi “lưu trong phiên”, không mô tả dữ liệu trong bộ nhớ là đã ghi bền vững.

## Ghi nhớ

Điểm cốt lõi là tách dữ liệu đang nhập khỏi dữ liệu đã chấp nhận, hiểu rõ callback nào làm thay đổi gì, và coi mỗi lịch hẹn là một tài nguyên có chủ sở hữu. Khi cùng một nơi chịu trách nhiệm tạo, thay thế và hủy lịch, việc đồng bộ giao diện sẽ dễ dự đoán hơn, kể cả lúc người dùng thao tác nhanh hoặc đóng cửa sổ giữa chừng.

## Tài liệu tham khảo

- [Python — tkinter](https://docs.python.org/3/library/tkinter.html): Tra mô hình cầu nối Python–Tcl/Tk, liên kết biến với widget, vòng lặp sự kiện và các lưu ý về luồng.
- [Python — tkinter.ttk](https://docs.python.org/3/library/tkinter.ttk.html): Tra các widget `Entry`, `Checkbutton`, `Button` và tùy chọn của bộ widget theo chủ đề dùng trong ví dụ.
- [Tcl 8.6 — after](https://www.tcl-lang.org/man/tcl8.6/TclCmd/after.htm): Tra lịch hẹn một lần, dạng chờ không callback, lịch idle và ý nghĩa của việc hủy bằng mã; trong Python, `after_cancel` bọc thao tác hủy tương ứng.
- [Tcl 8.6 — trace](https://www.tcl-lang.org/man/tcl8.6/TclCmd/trace.htm): Tra thao tác theo dõi biến, thời điểm gọi trace và việc gỡ theo dõi; đối chiếu với `trace_add`/`trace_remove` của Tkinter.
