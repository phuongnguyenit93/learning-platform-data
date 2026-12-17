# Tạo giao diện Tkinter với Tk, ttk widget và bố cục grid hoặc pack trong từng container

> **Trọng tâm bài học:** Tạo cây widget Tkinter có cấu trúc rõ ràng và bố trí giao diện bằng `grid` hoặc `pack` theo từng container. **Nguyên tắc cốt lõi:** Không trộn hai manager này cho các con trực tiếp của cùng một cha; muốn giao diện co giãn đúng phải cấu hình cả container phân phối không gian lẫn widget nhận không gian đó.

## Mục tiêu học tập

- Vẽ được cây cha-con của cửa sổ, frame và điều khiển từ mã khởi tạo widget.
- Phân biệt vai trò của `tk.Tk`, biến điều khiển `tk.StringVar` và các widget `ttk`.
- Chọn `grid` cho biểu mẫu căn hàng cột và `pack` cho nhóm nút, không trộn manager trong cùng container.
- Cấu hình `weight`, `sticky`, `fill` và `expand` để vùng nội dung nhận đúng diện tích khi đổi kích thước cửa sổ.
- Đăng ký callback, kiểm tra dữ liệu rỗng và liên kết hai chiều giữa `Treeview` với `Scrollbar`.
- Xây dựng và kiểm chứng một cửa sổ quản lý công việc có thêm, xóa và đếm số dòng.

Tkinter là lớp giao tiếp của Python với bộ công cụ giao diện Tcl/Tk. Trong một ứng dụng desktop, Tkinter tạo cửa sổ, hiển thị các điều khiển như nhãn, ô nhập, nút bấm và chuyển thao tác của người dùng thành lời gọi hàm Python. Nó phù hợp với những công cụ nội bộ, biểu mẫu nhập liệu và tiện ích desktop không cần một bộ khung giao diện quá lớn.

Bài này xây dựng một cửa sổ quản lý công việc lưu dữ liệu trong bộ nhớ. Trọng tâm là tạo đúng cây widget, chọn widget có giao diện theo chủ đề bằng `ttk`, và phối hợp `grid` với `pack` thông qua các container tách biệt. Đây là nền tảng để sau này nối giao diện với cơ sở dữ liệu, API hoặc logic nghiệp vụ của ứng dụng Python.

## 1. Cửa sổ, cây widget và vòng lặp sự kiện

Một giao diện Tkinter có ba thành phần nền tảng:

- **Cửa sổ gốc**: đối tượng `tk.Tk()` khởi tạo ứng dụng Tk và là cửa sổ chính.
- **Widget và container**: nhãn, nút, ô nhập là widget; `ttk.Frame` cũng là widget nhưng thường dùng để chứa và bố trí các widget khác.
- **Vòng lặp sự kiện**: `mainloop()` tiếp nhận thao tác chuột, bàn phím, vẽ lại giao diện và gọi các hàm xử lý đã đăng ký.

Mỗi widget có một cha, được truyền khi khởi tạo. Cha quyết định widget thuộc container nào, không phải dòng lệnh `grid()` hoặc `pack()` xuất hiện ở đâu trong mã nguồn.

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Ứng dụng đầu tiên")

panel = ttk.Frame(root, padding=16)
panel.pack(fill="both", expand=True)

label = ttk.Label(panel, text="Xin chào từ Python!")
label.pack()

root.mainloop()
```

Cây widget của ví dụ là:

```text
root: tk.Tk
└── panel: ttk.Frame
    └── label: ttk.Label
```

Lệnh `panel.pack(fill="both", expand=True)` bố trí `panel` trong `root`. Lệnh `label.pack()` bố trí `label` trong `panel`. `padding=16` của frame tạo khoảng đệm bên trong frame, còn `padx` và `pady` của geometry manager tạo khoảng cách bố trí xung quanh widget.

Trong một ứng dụng thông thường, chỉ tạo một `Tk()` và gọi một `mainloop()` ở điểm vào chương trình. Nếu cần cửa sổ phụ, dùng `tk.Toplevel(root)` thay vì tạo thêm `Tk()`. Việc tạo cửa sổ khi import module cũng nên tránh; đặt điểm chạy trong `if __name__ == "__main__":` để có thể tái sử dụng mã.

Tkinter đi kèm nhiều bản phân phối Python, nhưng một số bản cài trên Linux tách phần hỗ trợ Tk thành gói hệ điều hành riêng. Nếu không import được `tkinter`, cần bổ sung hỗ trợ Tk tương ứng với bản Python đang dùng. `pip install tkinter` không phải cách cài Tkinter chuẩn. Nếu báo không mở được màn hình hoặc thiếu display, hãy kiểm tra môi trường có phiên đồ họa hay không; chạy chương trình GUI trên máy chủ không có display khác với chạy một công cụ dòng lệnh.

## 2. Chọn `tk` và `ttk`, kết nối dữ liệu với điều khiển

Cách import rõ ràng là:

```python
import tkinter as tk
from tkinter import ttk, messagebox
```

Dùng `tk` cho cửa sổ gốc, biến điều khiển và những widget không có bản `ttk` tương đương phù hợp. Dùng `ttk` cho đa số điều khiển thông thường để tận dụng hệ thống chủ đề của Tk.

| Thành phần | Vai trò thường gặp |
| --- | --- |
| `tk.Tk` | Cửa sổ chính và môi trường Tk của ứng dụng |
| `ttk.Frame`, `ttk.LabelFrame` | Nhóm các điều khiển theo vùng chức năng |
| `ttk.Label` | Hiển thị văn bản |
| `ttk.Entry` | Nhập một dòng văn bản |
| `ttk.Button` | Kích hoạt một hành động |
| `ttk.Combobox` | Chọn một giá trị, có thể giới hạn vào danh sách cho sẵn |
| `ttk.Checkbutton` | Bật/tắt một lựa chọn |
| `ttk.Treeview` | Hiển thị hàng và cột, hoặc dữ liệu dạng cây |
| `ttk.Scrollbar` | Cuộn nội dung của widget có hỗ trợ giao thức cuộn |
| `tk.StringVar`, `tk.BooleanVar` | Biến điều khiển để liên kết giá trị với widget |

`ttk` không chỉ là đổi tên từ `tk`. Chẳng hạn, màu nền của một `ttk.Button` thường được điều khiển qua `ttk.Style`, không phải bằng cách truyền mọi tùy chọn màu của `tk.Button`. Nếu mục tiêu là bố trí cửa sổ đúng, nên bắt đầu với chủ đề mặc định; font, màu, kích thước theo chủ đề có thể khác nhau giữa các hệ điều hành.

### Biến điều khiển và callback

Một đoạn ví dụ độc lập:

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Chào người dùng")

name_var = tk.StringVar(master=root)
result_var = tk.StringVar(master=root, value="Chưa có lời chào")


def greet():
    name = name_var.get().strip()
    result_var.set(f"Xin chào, {name}!" if name else "Bạn chưa nhập tên.")


panel = ttk.Frame(root, padding=16)
panel.pack(fill="both", expand=True)

entry = ttk.Entry(panel, textvariable=name_var)
entry.pack(fill="x")

ttk.Button(panel, text="Chào", command=greet).pack(pady=8)
ttk.Label(panel, textvariable=result_var).pack(anchor="w")

entry.focus_set()
root.mainloop()
```

`StringVar` không phải chuỗi Python thông thường: đọc bằng `.get()`, cập nhật bằng `.set()`. Khi liên kết với `textvariable`, widget phản ánh giá trị của biến. Nên giữ tham chiếu tới các biến điều khiển trong phạm vi sống của giao diện, ví dụ bằng thuộc tính `self.title_var` trong lớp ứng dụng.

Phân biệt hai cách đăng ký xử lý:

```python
# Đúng: truyền đối tượng hàm, Tk gọi khi nút được bấm.
button = ttk.Button(panel, text="Chào", command=greet)

# Sai với mục đích đăng ký callback:
# command=greet() sẽ gọi greet ngay lúc tạo nút.
```

Callback của `command` thông thường không nhận đối số sự kiện. Callback đăng ký bằng `bind` thì nhận một đối tượng sự kiện:

```python
entry.bind("<Return>", lambda event: greet())
```

Hàm `greet` vẫn không cần biết chi tiết sự kiện bàn phím; biểu thức `lambda` làm cầu nối. Các hàm xử lý phải trả quyền điều khiển nhanh cho `mainloop()`. `time.sleep()`, truy vấn mạng chậm hoặc vòng lặp xử lý dài trong callback sẽ làm cửa sổ có vẻ bị treo. Khi nối với API hoặc tác vụ nền ở giai đoạn sau, không cập nhật widget tùy tiện từ luồng nền; giữ các thao tác Tk trên luồng giao diện và thiết kế cơ chế chuyển kết quả về luồng đó.

## 3. Một container, một quy tắc bố trí

Tạo widget chưa làm nó xuất hiện. Cần một geometry manager để quyết định vị trí và kích thước của nó trong container cha. Hai lựa chọn phổ biến là:

- **`grid`**: mô tả vị trí theo hàng và cột; hợp với biểu mẫu, bảng và vùng nội dung cần căn thẳng hàng.
- **`pack`**: xếp widget lần lượt theo các cạnh; hợp với thanh công cụ, nhóm nút và các khối xếp dọc đơn giản.

Quy tắc quan trọng là: **không dùng cả `grid` và `pack` để quản lý các widget con trực tiếp của cùng một container**. Cách phối hợp an toàn là tách giao diện thành các frame, rồi chọn một manager cho nhóm con trực tiếp của từng frame.

Sơ đồ sau mô tả các vùng chính của sản phẩm mẫu ở mục 6. Mũi tên biểu diễn quan hệ chứa, không phải thứ tự chạy callback; nhãn manager trên container nói về cách bố trí **các con trực tiếp** của nó. Một số nhãn và ô nhập được lược khỏi sơ đồ để tập trung vào ranh giới giữa các container.

```mermaid
flowchart TD
    R["Tk: con dùng grid"] --> M["main: con dùng grid"]
    M --> H["header: con dùng pack"]
    M --> F["form: con dùng grid"]
    M --> T["table: con dùng grid"]
    M --> S["Nhãn trạng thái"]
    F --> A["actions: con dùng pack"]
    A --> B["Nút Thêm"]
    A --> D["Nút Xóa dòng đã chọn"]
    T --> V["Treeview"]
    T --> C["Scrollbar"]
```

Ví dụ hợp lệ:

```python
outer = ttk.Frame(root, padding=12)
outer.grid(row=0, column=0, sticky="nsew")

buttons = ttk.Frame(outer)
buttons.grid(row=0, column=0, sticky="w")

ttk.Button(buttons, text="Lưu").pack(side="left")
ttk.Button(buttons, text="Hủy").pack(side="left", padx=(8, 0))
```

Ở đây, `outer` dùng `grid` trong `root`; `buttons` dùng `grid` trong `outer`; các nút dùng `pack` trong `buttons`. Việc một frame được đặt bằng `grid` không bắt buộc các con của frame cũng phải dùng `grid`.

Ngược lại, ví dụ sau trộn manager trong chính `root` và có thể gây `TclError` khi bố trí:

```python
# Không chạy cùng nhau:
# ttk.Label(root, text="Tên").grid(row=0, column=0)
# ttk.Entry(root).pack()
```

Để sửa, hoặc chuyển cả hai widget sang cùng manager trong `root`, hoặc tạo một frame riêng và cho widget phù hợp làm con của frame đó. Không sửa bằng cách đổi thứ tự hai dòng; vấn đề là quan hệ cha-con và cách quản lý bố cục.

## 4. Bố cục `grid`: căn hàng cột và phân phối không gian

Các hàng và cột bắt đầu từ số `0`. Không cần khai báo trước tổng số hàng hoặc cột.

```python
form = ttk.Frame(root, padding=12)
form.grid(row=0, column=0, sticky="nsew")

name_label = ttk.Label(form, text="Tên công việc:")
name_label.grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)

name_entry = ttk.Entry(form)
name_entry.grid(row=0, column=1, sticky="ew", pady=4)

note = ttk.Label(form, text="Nhập tên ngắn gọn, dễ nhận biết.")
note.grid(row=1, column=0, columnspan=2, sticky="w")

root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)
form.columnconfigure(1, weight=1)
```

Ba ý thường bị nhầm là:

1. **Kích thước yêu cầu**: widget tự đề xuất kích thước dựa trên nội dung, font, chủ đề và các tùy chọn như `width`.
2. **Kích thước ô**: container phân bổ phần không gian có thêm cho hàng/cột theo `weight`.
3. **Cách widget chiếm ô**: `sticky` quyết định widget bám cạnh nào hoặc giãn theo chiều nào trong ô đã được cấp.

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `row`, `column` | Chọn vị trí ô |
| `rowspan`, `columnspan` | Cho widget trải qua nhiều hàng/cột |
| `sticky="w"` | Bám phía trái của ô |
| `sticky="ew"` | Giãn theo chiều ngang của ô |
| `sticky="nsew"` | Giãn theo cả hai chiều |
| `padx`, `pady` | Khoảng cách ngoài widget khi bố trí |
| `ipadx`, `ipady` | Phần đệm kích thước bên trong do manager thêm |

Các ký tự `n`, `s`, `e`, `w` lần lượt là bắc, nam, đông, tây. Không chỉ định `sticky` thường khiến widget nằm giữa ô theo kích thước yêu cầu.

### Vì sao chỉ có `sticky="ew"` chưa đủ?

`sticky` không tự tạo thêm chiều rộng cho cột. Nếu cột không nhận không gian thừa, ô vẫn gần kích thước yêu cầu ban đầu. Do đó, muốn ô nhập giãn khi kéo rộng cửa sổ, cần:

- Cho vùng chứa biểu mẫu nhận phần không gian mới từ cha.
- Cho cột của ô nhập nhận phần không gian mới trong biểu mẫu.
- Cho ô nhập giãn để lấp chiều rộng cột bằng `sticky="ew"`.

Trong ví dụ trên, chuỗi phân bổ là `root` → `form` → cột `1` → `name_entry`. Bỏ cấu hình ở một container trung gian có thể làm sự giãn nở dừng tại đó.

`weight=1` không có nghĩa là chiều rộng cố định bằng một đơn vị. Nếu hai cột có trọng số `1` và `2`, phần không gian tăng thêm được chia theo tỷ lệ `1:2`; điều này không bảo đảm tổng chiều rộng cuối cùng của hai cột cũng có tỷ lệ `1:2`, vì kích thước yêu cầu ban đầu có thể khác nhau. Trọng số mặc định là `0`, tức hàng/cột không được ưu tiên nhận không gian thừa.

Không nên gắn `weight=1` cho tất cả hàng một cách máy móc. Trong cửa sổ có tiêu đề, biểu mẫu, bảng dữ liệu và thanh trạng thái, thường chỉ hàng chứa bảng cần giãn dọc.

## 5. Bố cục `pack`: xếp theo cạnh, lấp vùng và nhận vùng trống

`pack` xử lý các widget theo thứ tự đóng gói. Mỗi widget lấy một vùng từ cạnh được chọn của phần diện tích còn lại.

```python
bar = ttk.Frame(root, padding=12)
bar.pack(fill="x")

ttk.Button(bar, text="Thêm").pack(side="left")
ttk.Button(bar, text="Xóa").pack(side="left", padx=(8, 0))
ttk.Label(bar, text="Sẵn sàng").pack(side="right")
```

Đây là một đoạn bố trí độc lập, không ghép trực tiếp vào một `root` đã quản lý con bằng `grid`.

| Tùy chọn | Vai trò |
| --- | --- |
| `side="top"` | Xếp từ cạnh trên; đây là mặc định |
| `side="left"` | Xếp từ cạnh trái, thường dùng cho dãy nút |
| `fill="x"` | Cho widget lấp chiều ngang của vùng được cấp |
| `fill="y"` | Cho widget lấp chiều dọc của vùng được cấp |
| `fill="both"` | Cho widget lấp cả hai chiều |
| `expand=True` | Cho vùng của widget nhận thêm phần không gian trống |
| `anchor="w"` | Căn widget về trái khi nó nhỏ hơn vùng được cấp |

`fill` và `expand` giải quyết hai câu hỏi khác nhau: vùng của widget có nhận thêm không gian không, và widget có lấp vùng đó không. Với một frame nội dung chính, cặp `fill="both", expand=True` thường đi cùng nhau. Với nút bấm trong thanh công cụ, thường không cần `expand=True`; để nút giữ kích thước vừa nội dung sẽ dễ đọc hơn.

Một khác biệt hữu ích khi chọn manager: căn hai cột nhãn và ô nhập qua nhiều hàng sẽ tự nhiên hơn với `grid`; cố tạo từng hàng bằng `pack` trong nhiều frame riêng có thể làm các ô nhập không thẳng cột vì độ dài nhãn khác nhau. Ngược lại, một dãy nút đơn giản thường dễ biểu đạt bằng `pack(side="left")` hơn việc đánh số cột cho từng nút.

## 6. Ví dụ hoàn chỉnh: cửa sổ quản lý công việc

**Bối cảnh:** Một nhân viên cần ghi nhanh công việc trong một phiên làm việc, chọn ưu tiên và bỏ dòng đã xử lý. Đầu vào là tên công việc và một trong ba mức `Thấp`, `Bình thường`, `Cao`; chưa có yêu cầu lưu tệp, gọi API hay đăng nhập. Sản phẩm đầu ra là cửa sổ chạy được từ một tệp Python, có biểu mẫu, bảng cuộn được, nút thêm/xóa và trạng thái số dòng.

Kịch bản nghiệm thu đầu-cuối với dữ liệu cụ thể:

| Bước | Thao tác / đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Mở ứng dụng | Bảng trống, ưu tiên mặc định `Bình thường`, trạng thái `0 công việc` |
| 2 | Bấm xóa khi bảng còn trống | Không lỗi; trạng thái yêu cầu chọn một dòng |
| 3 | Nhập `  Soạn báo giá  `, chọn `Cao`, bấm Thêm | Có dòng `Soạn báo giá` / `Cao`; trạng thái `1 công việc`; ô nhập được xóa |
| 4 | Nhập `Gửi bản nháp`, chọn `Bình thường`, nhấn Enter | Có hai dòng; dòng mới được chọn và nhìn thấy; trạng thái `2 công việc` |
| 5 | Nhập chỉ ba dấu cách rồi bấm Thêm | Hiện cảnh báo, vẫn giữ hai dòng; focus trở về ô nhập |
| 6 | Chọn dòng `Soạn báo giá`, bấm xóa | Chỉ còn `Gửi bản nháp`; trạng thái `1 công việc` |
| 7 | Đóng rồi mở lại ứng dụng | Danh sách lại trống vì sản phẩm chỉ lưu trong bộ nhớ của phiên |

Ví dụ dưới đây chỉ dùng thư viện chuẩn. Lưu thành `task_app.py` và chạy bằng Python trong môi trường có Tk và màn hình đồ họa:

```bash
python task_app.py
```

Giao diện có các phần sau:

```text
TaskApp: tk.Tk                         [con trực tiếp dùng grid]
└── main: ttk.Frame                    [con trực tiếp dùng grid]
    ├── header: ttk.Frame              [con trực tiếp dùng pack]
    │   ├── nhãn tiêu đề
    │   └── nhãn mô tả
    ├── form: ttk.LabelFrame           [con trực tiếp dùng grid]
    │   ├── nhãn và ô nhập công việc
    │   ├── nhãn và hộp chọn ưu tiên
    │   └── actions: ttk.Frame         [con trực tiếp dùng pack]
    │       ├── nút Thêm
    │       └── nút Xóa dòng đã chọn
    ├── table: ttk.Frame               [con trực tiếp dùng grid]
    │   ├── tree: ttk.Treeview
    │   └── scrollbar: ttk.Scrollbar
    └── nhãn trạng thái
```

Chú thích trong ngoặc nói về manager dùng cho **các con trực tiếp**, không phải manager dùng để đặt chính container đó vào cha.

```python
import tkinter as tk
from tkinter import ttk, messagebox


class TaskApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Công việc cá nhân")
        self.geometry("720x460")
        self.minsize(560, 360)

        self.task_var = tk.StringVar(master=self)
        self.priority_var = tk.StringVar(master=self, value="Bình thường")
        self.status_var = tk.StringVar(master=self, value="0 công việc")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        main = ttk.Frame(self, padding=16)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)

        # Vùng tiêu đề: các nhãn xếp dọc bằng pack.
        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(header, text="Danh sách công việc").pack(anchor="w")
        ttk.Label(
            header,
            text="Nhập công việc, chọn ưu tiên rồi bấm Thêm.",
        ).pack(anchor="w", pady=(4, 0))

        # Biểu mẫu: các nhãn và điều khiển căn hàng bằng grid.
        form = ttk.LabelFrame(main, text="Công việc mới", padding=12)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Công việc:").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 8)
        )
        self.task_entry = ttk.Entry(form, textvariable=self.task_var)
        self.task_entry.grid(
            row=0, column=1, sticky="ew", pady=(0, 8)
        )

        ttk.Label(form, text="Ưu tiên:").grid(
            row=1, column=0, sticky="w", padx=(0, 8)
        )
        priority_box = ttk.Combobox(
            form,
            textvariable=self.priority_var,
            values=("Thấp", "Bình thường", "Cao"),
            state="readonly",
            width=18,
        )
        priority_box.grid(row=1, column=1, sticky="w")

        # Nhóm nút là một container riêng nên có thể dùng pack.
        actions = ttk.Frame(form)
        actions.grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(12, 0)
        )
        ttk.Button(actions, text="Thêm", command=self.add_task).pack(
            side="left"
        )
        ttk.Button(
            actions,
            text="Xóa dòng đã chọn",
            command=self.delete_selected,
        ).pack(side="left", padx=(8, 0))

        # Vùng bảng nhận phần chiều rộng và chiều cao tăng thêm.
        table = ttk.Frame(main)
        table.grid(row=2, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            table,
            columns=("task", "priority"),
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("task", text="Công việc")
        self.tree.heading("priority", text="Ưu tiên")
        self.tree.column("task", width=420, minwidth=180, stretch=True)
        self.tree.column("priority", width=110, minwidth=90, stretch=False)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            table, orient="vertical", command=self.tree.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        ttk.Label(main, textvariable=self.status_var).grid(
            row=3, column=0, sticky="w", pady=(8, 0)
        )

        self.task_entry.bind("<Return>", lambda event: self.add_task())
        self.task_entry.focus_set()

    def add_task(self):
        task = self.task_var.get().strip()
        if not task:
            messagebox.showwarning(
                "Thiếu thông tin",
                "Hãy nhập tên công việc trước khi thêm.",
                parent=self,
            )
            self.task_entry.focus_set()
            return

        item_id = self.tree.insert(
            "",
            "end",
            values=(task, self.priority_var.get()),
        )
        self.tree.selection_set(item_id)
        self.tree.see(item_id)
        self.task_var.set("")
        self.update_count()
        self.task_entry.focus_set()

    def delete_selected(self):
        selected = self.tree.selection()
        if not selected:
            self.status_var.set("Chọn một dòng để xóa.")
            return

        for item_id in selected:
            self.tree.delete(item_id)
        self.update_count()

    def update_count(self):
        count = len(self.tree.get_children())
        self.status_var.set(f"{count} công việc")


def main():
    app = TaskApp()
    app.mainloop()


if __name__ == "__main__":
    main()
```

### Đọc luồng xử lý

Khi khởi động, lớp `TaskApp` tạo cửa sổ, các biến điều khiển và toàn bộ cây widget. Sau đó `mainloop()` chờ sự kiện. Không cần vòng `while True` tự kiểm tra nút bấm.

Khi bấm **Thêm** hoặc nhấn Enter trong ô nhập:

1. `add_task()` lấy chuỗi từ `task_var` và loại khoảng trắng ở hai đầu.
2. Nếu chuỗi rỗng, ứng dụng hiện cảnh báo và không tạo dòng.
3. Nếu hợp lệ, `Treeview.insert()` thêm một dòng mới ở cấp ngoài cùng. Đối số cha `""` ở đây là gốc của dữ liệu trong Treeview, không phải cha widget Tkinter.
4. Ứng dụng chọn dòng mới, cuộn để nhìn thấy nó, làm trống ô nhập và cập nhật số lượng.

`state="readonly"` của `Combobox` giới hạn người dùng chọn trong danh sách từ giao diện, thay vì tự gõ một mức ưu tiên khác. Nếu sau này dữ liệu có thể đến từ tệp hoặc API, logic nghiệp vụ vẫn cần kiểm tra giá trị đầu vào; tùy chọn giao diện không thay thế kiểm tra dữ liệu ở tầng xử lý.

Thanh cuộn có liên kết hai chiều: `command=self.tree.yview` chuyển thao tác kéo thanh cuộn sang bảng; `yscrollcommand=scrollbar.set` cập nhật con trượt khi vùng nhìn của bảng thay đổi. Chỉ tạo thanh cuộn đặt cạnh bảng chưa đủ làm nó hoạt động.

### Đọc luồng phân bổ kích thước

Khi tăng chiều cao cửa sổ, `root` cấp chỗ cho `main`; `main` cấp phần tăng thêm cho hàng `2`; hàng đó chứa `table`; `table` cấp chỗ cho hàng `0`; `tree` dùng `sticky="nsew"` để lấp ô. Các hàng tiêu đề, biểu mẫu và trạng thái không có trọng số nên vẫn gần kích thước yêu cầu.

Khi tăng chiều rộng, cột `0` của `root`, `main` và `table` đều nhận không gian mới. Biểu mẫu cũng giãn ngang vì `sticky="ew"`, rồi cột `1` của nó làm ô nhập rộng ra. Bên trong Treeview, cột `task` có thể co giãn, trong khi cột `priority` giữ chiều rộng đã cấu hình khi có thể. Đây là hai lớp bố trí khác nhau: `grid` quản lý widget Treeview trong frame; cấu hình `tree.column()` quản lý cột dữ liệu bên trong Treeview.

Các giá trị của `geometry`, kích thước frame và chiều rộng cột Treeview thường dùng đơn vị pixel theo cách Tk biểu diễn kích thước; `width` của `Entry` hoặc `Combobox` thường biểu diễn số ký tự gần đúng. Không nên giả định mọi thuộc tính `width` đều dùng cùng đơn vị.

Dữ liệu của ví dụ chỉ nằm trong Treeview khi chương trình đang chạy. Đóng cửa sổ sẽ mất danh sách. Khi thêm lưu trữ, nên tách thao tác dữ liệu khỏi mã bố trí thay vì xem Treeview là cơ sở dữ liệu lâu dài.

### Phân tích lựa chọn thiết kế

1. **Chia container theo trách nhiệm:** `header`, `form`, `actions` và `table` có cây con riêng. Vì vậy có thể dùng `pack` cho nhóm nút mà không phá quy tắc `grid` trong biểu mẫu; khi thêm nút chỉ cần sửa vùng `actions`.
2. **Chỉ phân phối chiều cao cho vùng bảng:** Hàng `2` của `main` nhận trọng số, còn biểu mẫu và trạng thái giữ kích thước yêu cầu. Điều này giúp người dùng nhìn thêm công việc khi kéo cao cửa sổ thay vì nhận các khoảng trống lớn trong biểu mẫu.
3. **Tách dữ liệu nhập khỏi cách kích hoạt:** Cả nút Thêm và Enter đều gọi `add_task()`, dùng chung quy tắc `.strip()` và từ chối chuỗi rỗng. Hai đường thao tác vì thế không tạo ra hai cách kiểm tra khác nhau; callback chỉ xử lý dữ liệu trong bộ nhớ nên trả quyền nhanh cho vòng lặp sự kiện.
4. **Giới hạn rõ phạm vi dữ liệu:** Treeview vừa là vùng hiển thị vừa giữ danh sách tạm trong ví dụ nhỏ này. Không hứa lưu bền; khi cần tệp hoặc cơ sở dữ liệu phải bổ sung tầng dữ liệu, thay vì suy ra rằng đóng/mở cửa sổ vẫn còn các dòng.

Hai nhánh biên đã có ngay trong mã là `if not task` và `if not selected`: một nhánh chặn thêm dòng không có tên, nhánh còn lại tránh xóa khi chưa có lựa chọn. Tên trùng vẫn được cho phép vì chưa có quy tắc duy nhất; nếu nghiệp vụ cấm trùng, cần định nghĩa cách so sánh tên và báo lỗi trước khi chèn.

### Kiểm chứng và mở rộng sản phẩm mẫu

Dùng cửa sổ quản lý công việc để tự kiểm tra các quan hệ đã học:

- Mở cửa sổ, nhập một công việc, chọn ưu tiên rồi nhấn Enter. Bảng cần xuất hiện một dòng và ô nhập được làm trống. Thử chuỗi chỉ có khoảng trắng: ứng dụng phải cảnh báo, không thêm dòng.
- Kéo cửa sổ lớn hơn theo cả hai chiều. Bảng phải nhận phần lớn diện tích tăng thêm; ô nhập giãn ngang; dãy nút không bị kéo thành các nút cao bất thường.
- Thêm đủ dòng để vượt vùng nhìn của bảng. Kiểm tra thanh cuộn dọc và việc tự nhìn thấy dòng mới bằng `see()`.
- Tạm bỏ `main.rowconfigure(2, weight=1)` rồi chạy lại. Quan sát bảng không còn được cấp thêm chiều cao như trước. Khôi phục dòng này, sau đó bỏ riêng `sticky="nsew"` của `tree` để nhận biết sự khác nhau giữa kích thước ô và kích thước widget trong ô.
- Thêm nút **Xóa toàn bộ** vào `actions`, đặt cạnh các nút hiện có bằng `pack(side="left")`. Không dùng `grid` cho nút mới trong chính `actions`. Khi chưa có lưu trữ, thao tác này chỉ ảnh hưởng dữ liệu của phiên chạy hiện tại.
- Thêm một hàng **Ghi chú ngắn** vào biểu mẫu bằng `ttk.Entry`. Giữ cột nhãn là `0`, cột nhập là `1`, chuyển `actions` xuống hàng tiếp theo và kiểm tra các ô nhập vẫn thẳng cột khi đổi kích thước cửa sổ.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
| --- | --- | --- |
| Widget được tạo nhưng không thấy | Chưa gọi manager, hoặc cha của nó chưa được bố trí | Lần theo cây widget từ cửa sổ xuống; bố trí cả container và widget con |
| `TclError` nhắc đến `pack` và `grid` | Con của cùng một container đang bị trộn manager | Kiểm tra đối số cha trong hàm khởi tạo, rồi thống nhất manager hoặc thêm frame |
| Kéo rộng cửa sổ nhưng ô nhập đứng yên | Thiếu trọng số ở cột hoặc container trung gian, hoặc thiếu `sticky` | Theo dõi chuỗi cha-con; cấp `weight` và `sticky` ở đúng tầng |
| Biểu mẫu giãn dọc quá nhiều | Hàng biểu mẫu được cấp trọng số không phù hợp, nên lấy mất chiều cao của bảng | Đặt trọng số hàng biểu mẫu về `0`; trong sản phẩm mẫu, chỉ `main.rowconfigure(2, weight=1)` cấp chiều cao thừa cho bảng |
| Biến giữ widget có giá trị `None` | Gán kết quả của `.grid()` hoặc `.pack()` | Tách dòng khởi tạo widget khỏi dòng bố trí |
| Nút tự chạy khi mở cửa sổ | Dùng `command=handler()`, gọi hàm ngay thay vì chờ sự kiện | Đổi thành `command=handler` hoặc hàm bọc khi cần đối số |
| Cửa sổ không phản hồi | Callback gọi `time.sleep()` hoặc chờ I/O lâu, khiến vòng lặp không xử lý vẽ lại và thao tác mới | Không ngủ trong callback; chia công việc ngắn bằng `after`, hoặc đưa I/O sang tác vụ nền rồi chuyển kết quả về luồng Tk; không cập nhật widget từ luồng nền |
| Có thanh cuộn nhưng bảng không cuộn | Thiếu một trong hai liên kết nên thao tác kéo hoặc vị trí con trượt không được đồng bộ | Nối `command=tree.yview` ở thanh cuộn và `tree.configure(yscrollcommand=scrollbar.set)` ở bảng |

Một lỗi đặc biệt phổ biến là nối khởi tạo và bố trí rồi mong giữ lại widget:

```python
# Không giữ được đối tượng Entry: phương thức grid trả về None.
# entry = ttk.Entry(form).grid(row=0, column=1)

# Đúng nếu còn cần gọi get, configure hoặc focus_set trên widget:
entry = ttk.Entry(form)
entry.grid(row=0, column=1, sticky="ew")
```

Có thể viết `ttk.Label(form, text="Ưu tiên:").grid(row=1, column=0)` khi thực sự không cần giữ tham chiếu để thao tác với nhãn về sau, như trong ví dụ hoàn chỉnh. Cần phân biệt thao tác rút gọn này với việc gán kết quả manager vào một biến.

Nếu muốn tạm ẩn một widget đang dùng `grid`, `grid_remove()` giữ lại thông tin bố trí để có thể hiện lại bằng `grid()`. `destroy()` thì hủy widget, không phải chỉ ẩn nó. Với `pack_forget()`, cần bố trí lại khi hiện widget; đừng mặc định rằng vị trí và các tùy chọn cũ sẽ tự được khôi phục giống `grid_remove()`.

## Bài thực hành

Mỗi bài dưới đây là một chương trình riêng, bắt đầu từ một `Tk()` mới khi chạy độc lập; không ghép các đoạn vào cùng một cửa sổ đang dùng manager khác. Các mục kiểm chứng sản phẩm mẫu ở trên không thay thế bốn bài này.

### Bài 1 — Biểu mẫu liên hệ co giãn

**Đầu vào:** Hai nhãn `Họ tên:` và `Email:`, hai ô nhập trống, cửa sổ ban đầu `480x160`.

**Yêu cầu đầu ra:** Tạo `main` có padding `12`, dùng `grid` cho hai hàng biểu mẫu với nhãn ở cột `0` và ô nhập ở cột `1`. Khi tăng chiều rộng cửa sổ lên khoảng `720` pixel, hai ô nhập phải cùng giãn ngang, vẫn thẳng cột; nhãn giữ kích thước theo nội dung. Chưa cần nút hoặc kiểm tra email. Nêu đường phân phối chiều rộng từ cửa sổ tới ô nhập.

### Bài 2 — Chặn tên rỗng ở biểu mẫu chào

**Đầu vào:** Một ô nhập tên, nút `Chào`, nhãn kết quả ban đầu `Chưa có lời chào`. Dữ liệu kiểm tra lần lượt là `  An  ` và ba dấu cách.

**Yêu cầu đầu ra:** Nút và Enter dùng chung callback. Trường hợp đầu hiển thị `Xin chào, An!`; trường hợp sau hiển thị `Tên không được để trống.`, không tạo lời chào rỗng và trả focus về ô nhập. Dùng `StringVar` để nối ô nhập/nhãn với dữ liệu; các con của frame biểu mẫu chỉ dùng `pack`. Không dùng hộp thoại để người chấm quan sát được kết quả ngay trên cửa sổ.

### Bài 3 — Sửa bố cục nhóm nút sai container

**Đầu vào:** Mã dưới đây cố đặt hai nút trong `panel`, nhưng dùng hai manager cho các con trực tiếp của cùng cha:

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
panel = ttk.Frame(root, padding=12)
panel.grid(row=0, column=0)
ttk.Label(panel, text="Tùy chọn xuất").grid(row=0, column=0)
ttk.Button(panel, text="Xuất").pack(side="left")
ttk.Button(panel, text="Đóng", command=root.destroy).pack(side="left")
root.mainloop()
```

**Yêu cầu đầu ra:** Giữ `grid` cho các con trực tiếp của `root` và `panel`, thêm container `actions` để hai nút vẫn dùng `pack(side="left")`. Nhãn nằm trên, nhóm nút nằm dưới và bám trái; `panel` giãn ngang cùng cửa sổ. Viết lại mã không lỗi manager và nêu vì sao đổi thứ tự các lệnh không giải quyết được nguyên nhân.

### Bài 4 — Bảng lọc tồn kho

**Đầu vào:** Danh sách trong bộ nhớ gồm `("Bút chì", 12)`, `("Cáp USB", 0)`, `("Sổ tay", 5)`. Bộ lọc chỉ có `Tất cả` và `Hết hàng`, mặc định `Tất cả`.

**Yêu cầu đầu ra:** Tạo thanh lọc bằng `ttk.Combobox(state="readonly")`, nút `Áp dụng`, một `Treeview` hai cột `Mặt hàng` / `Tồn`, thanh cuộn dọc và nhãn số dòng. Các con của thanh lọc dùng `pack`; các vùng chính và bảng dùng `grid`. Bảng nhận diện tích tăng thêm theo cả hai chiều. Bấm Áp dụng ở `Tất cả` hiện ba dòng và `3 mặt hàng`; ở `Hết hàng` chỉ hiện `Cáp USB` / `0` và `1 mặt hàng`; áp dụng lặp lại hoặc chuyển về `Tất cả` không nhân đôi dữ liệu. Nếu danh sách đầu vào rỗng thì bảng trống, trạng thái `0 mặt hàng` và không phát sinh lỗi. Không bổ sung lưu tệp hay truy cập mạng.

## Câu hỏi tự kiểm tra

1. Widget được khởi tạo với cha là `form` có chuyển sang cha `root` chỉ vì gọi `grid()` ở một hàm khác không? Vì sao?
2. Một frame được đặt vào cha bằng `grid` có được dùng `pack` cho tất cả con của chính nó không? Điều kiện nào quyết định tính hợp lệ?
3. Vì sao `sticky="ew"` trên `Entry` chưa đủ để ô nhập rộng ra khi kéo cửa sổ? Cần kiểm tra những tầng nào?
4. Trong `pack`, `fill="both"` khác `expand=True` như thế nào? Điều gì có thể xảy ra nếu chỉ đặt `expand=True`?
5. Vì sao `command=save()` thường sai khi muốn đăng ký callback, còn `entry.bind("<Return>", save)` lại cần xem chữ ký của `save`?
6. Khi đã tạo `Scrollbar` bên cạnh `Treeview`, hai liên kết nào còn cần thiết và mỗi liên kết truyền thông tin theo hướng nào?
7. Dùng `ttk.Combobox(state="readonly")` có đủ để bảo đảm mọi dữ liệu ưu tiên từ tệp đều hợp lệ không? Có cần thêm `Tk()` để mở cửa sổ trợ giúp không?

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–4</summary>

### Bài 1 — Biểu mẫu liên hệ co giãn

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Liên hệ")
root.geometry("480x160")
root.columnconfigure(0, weight=1)

main = ttk.Frame(root, padding=12)
main.grid(row=0, column=0, sticky="ew")
main.columnconfigure(1, weight=1)

for row, label in enumerate(("Họ tên:", "Email:")):
    ttk.Label(main, text=label).grid(
        row=row, column=0, sticky="w", padx=(0, 8), pady=4
    )
    ttk.Entry(main).grid(row=row, column=1, sticky="ew", pady=4)

root.mainloop()
```

Cột `0` của `root` nhận chiều rộng tăng thêm, `main` lấp ngang ô đó, cột `1` của `main` nhận phần tăng thêm rồi hai Entry lấp ngang cột bằng `sticky="ew"`. Cột nhãn có trọng số mặc định `0`, nên không giãn để tranh phần rộng mới. Không cần trọng số dọc vì yêu cầu chỉ nói về giãn ngang.

### Bài 2 — Chặn tên rỗng ở biểu mẫu chào

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Lời chào")
name_var = tk.StringVar(master=root)
result_var = tk.StringVar(master=root, value="Chưa có lời chào")

panel = ttk.Frame(root, padding=12)
panel.pack(fill="both", expand=True)
entry = ttk.Entry(panel, textvariable=name_var)
entry.pack(fill="x")


def greet():
    name = name_var.get().strip()
    if not name:
        result_var.set("Tên không được để trống.")
        entry.focus_set()
        return
    result_var.set(f"Xin chào, {name}!")


ttk.Button(panel, text="Chào", command=greet).pack(pady=8)
ttk.Label(panel, textvariable=result_var).pack(anchor="w")
entry.bind("<Return>", lambda event: greet())
entry.focus_set()
root.mainloop()
```

`.strip()` biến tên có khoảng trắng hai đầu thành `An`, đồng thời biến chuỗi chỉ chứa dấu cách thành chuỗi rỗng. Nhánh lỗi `return` trước khi tạo lời chào nên không ghi đè thông báo lỗi. Hàm bọc ở `bind` nhận sự kiện bàn phím, còn callback nghiệp vụ `greet` không cần đối số; cả Enter và nút bấm đi chung một quy tắc.

### Bài 3 — Sửa bố cục nhóm nút sai container

```python
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Xuất dữ liệu")
root.columnconfigure(0, weight=1)

panel = ttk.Frame(root, padding=12)
panel.grid(row=0, column=0, sticky="ew")
panel.columnconfigure(0, weight=1)
ttk.Label(panel, text="Tùy chọn xuất").grid(
    row=0, column=0, sticky="w"
)

actions = ttk.Frame(panel)
actions.grid(row=1, column=0, sticky="w", pady=(8, 0))
ttk.Button(actions, text="Xuất").pack(side="left")
ttk.Button(actions, text="Đóng", command=root.destroy).pack(
    side="left", padx=(8, 0)
)

root.mainloop()
```

Nút Xuất ở đây chỉ là điều khiển minh họa bố cục, chưa có tác vụ xuất dữ liệu. `root` quản lý `panel` bằng grid; `panel` quản lý nhãn và `actions` bằng grid; `actions` quản lý hai nút bằng pack. Đổi thứ tự không đổi cha của nút, nên không giải quyết xung đột; phải đổi cấu trúc container hoặc thống nhất manager. `panel` giãn ngang nhưng nhóm nút vẫn bám trái và giữ kích thước vừa nội dung.

### Bài 4 — Bảng lọc tồn kho

```python
import tkinter as tk
from tkinter import ttk

items = [("Bút chì", 12), ("Cáp USB", 0), ("Sổ tay", 5)]

root = tk.Tk()
root.title("Tồn kho")
root.geometry("560x320")
root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)

mode_var = tk.StringVar(master=root, value="Tất cả")
status_var = tk.StringVar(master=root)
main = ttk.Frame(root, padding=12)
main.grid(row=0, column=0, sticky="nsew")
main.columnconfigure(0, weight=1)
main.rowconfigure(1, weight=1)

toolbar = ttk.Frame(main)
toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
ttk.Label(toolbar, text="Lọc:").pack(side="left")
ttk.Combobox(
    toolbar,
    textvariable=mode_var,
    values=("Tất cả", "Hết hàng"),
    state="readonly",
).pack(side="left", padx=8)

table = ttk.Frame(main)
table.grid(row=1, column=0, sticky="nsew")
table.columnconfigure(0, weight=1)
table.rowconfigure(0, weight=1)
tree = ttk.Treeview(table, columns=("name", "qty"), show="headings")
tree.heading("name", text="Mặt hàng")
tree.heading("qty", text="Tồn")
tree.column("name", width=320, stretch=True)
tree.column("qty", width=80, stretch=False, anchor="e")
tree.grid(row=0, column=0, sticky="nsew")
scrollbar = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
scrollbar.grid(row=0, column=1, sticky="ns")
tree.configure(yscrollcommand=scrollbar.set)


def apply_filter():
    for item_id in tree.get_children():
        tree.delete(item_id)
    count = 0
    for name, quantity in items:
        if mode_var.get() == "Hết hàng" and quantity != 0:
            continue
        tree.insert("", "end", values=(name, quantity))
        count += 1
    status_var.set(f"{count} mặt hàng")


ttk.Button(toolbar, text="Áp dụng", command=apply_filter).pack(side="left")
ttk.Label(main, textvariable=status_var).grid(
    row=2, column=0, sticky="w", pady=(8, 0)
)
apply_filter()
root.mainloop()
```

Xóa các dòng hiển thị trước khi chèn lại giúp thao tác lọc có thể lặp mà không nhân đôi dữ liệu; danh sách `items` gốc không bị xóa. Điều kiện `quantity != 0` chỉ bỏ các mặt hàng còn tồn ở chế độ Hết hàng. Khi `items = []`, vòng lặp không chèn dòng và bộ đếm vẫn là `0`, nên nhánh rỗng hoạt động mà không cần truy cập phần tử đầu tiên. Ba dòng chưa đủ làm thanh cuộn di chuyển; để kiểm chứng cuộn, thử riêng một danh sách dài hơn vùng nhìn rồi khôi phục dữ liệu đề bài.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–7</summary>

1. **Không.** Cha được xác định khi khởi tạo widget, không theo vị trí hàm gọi `grid()` trong mã. Với cách dùng thông thường ở bài này, gọi manager bố trí widget trong chính cha đó; muốn đổi cấu trúc nên tạo widget dưới đúng frame ngay từ đầu.
2. **Có.** Manager đặt frame vào cha và manager bố trí các con bên trong frame là hai phạm vi khác nhau. Hợp lệ nếu các con trực tiếp của frame không bị trộn pack với grid.
3. **`sticky` chỉ lấp ô đã được cấp.** Phải kiểm tra trọng số cột ở cửa sổ và mọi container trung gian, khả năng giãn ngang của frame trong ô cha, rồi trọng số cột chứa Entry và `sticky` của chính Entry. Một mắt xích không nhận phần rộng mới có thể chặn cả chuỗi.
4. **`expand` mở rộng vùng được cấp; `fill` cho widget lấp vùng đó.** Nếu chỉ bật `expand=True`, vùng chứa có thể lớn hơn nhưng widget vẫn giữ kích thước yêu cầu và được căn trong vùng theo `anchor`, thay vì tự kéo giãn cả hai chiều.
5. **Dấu ngoặc gọi hàm ngay.** `command=save()` truyền giá trị trả về thay vì đăng ký hàm cần gọi sau. `bind` truyền thêm đối tượng sự kiện, nên hàm không nhận đối số cần được bọc, chẳng hạn `lambda event: save()`; hàm đã nhận `event` thì có thể đăng ký trực tiếp.
6. **`command=tree.yview` và `tree.configure(yscrollcommand=scrollbar.set)`.** Liên kết đầu chuyển thao tác thanh cuộn sang vùng nhìn của bảng; liên kết sau báo lại vị trí vùng nhìn để cập nhật con trượt. Chỉ có một chiều sẽ để lại một phần hành vi không đồng bộ.
7. **Không cho cả hai câu.** `readonly` giới hạn thao tác gõ/chọn trên giao diện, không kiểm tra dữ liệu từ tệp hoặc mã `.set()`, nên tầng xử lý vẫn phải kiểm tra tập giá trị hợp lệ. Cửa sổ trợ giúp dùng `tk.Toplevel(root)` để dùng chung ứng dụng Tk và vòng lặp sự kiện thay vì tạo thêm `Tk()`.

</details>

## Checklist trước khi xuất bản

- [ ] Điểm vào tạo một `Tk()` và một `mainloop()`; import module không tự mở cửa sổ.
- [ ] Mỗi widget được khởi tạo với đúng cha; tất cả container trên đường từ cửa sổ đến widget đều được bố trí.
- [ ] Không có cặp con trực tiếp của cùng container bị quản lý lẫn bằng `grid` và `pack`.
- [ ] Kéo rộng cửa sổ làm ô nhập và cột nội dung giãn đúng; `weight` và `sticky` được kiểm tra ở từng tầng.
- [ ] Kéo cao cửa sổ ưu tiên vùng bảng; nhóm nút và biểu mẫu không nhận chiều cao thừa ngoài ý muốn.
- [ ] Những widget cần gọi lại được giữ tham chiếu từ hàm khởi tạo, không gán kết quả `.grid()` hoặc `.pack()`.
- [ ] Nút và Enter chạy cùng quy tắc kiểm tra; chuỗi chỉ chứa khoảng trắng bị từ chối và focus trở lại ô nhập.
- [ ] Thêm, xóa dòng và xóa khi chưa chọn đều cho kết quả đã định nghĩa; số dòng được cập nhật sau thay đổi.
- [ ] Thanh cuộn được nối cả hai chiều và đã kiểm tra với số dòng vượt vùng nhìn; callback không chặn vòng lặp giao diện.
- [ ] Môi trường chạy có Tk và display; giới hạn lưu trong bộ nhớ được thông báo, không hứa giữ dữ liệu sau khi đóng ứng dụng.

## Ghi nhớ

Điểm cốt lõi không phải chọn `grid` hay `pack` cho toàn bộ chương trình. Hãy chia giao diện thành những container có trách nhiệm rõ ràng, chọn một quy tắc bố trí cho các con trực tiếp của mỗi container, rồi cấu hình đường đi của không gian tăng thêm từ cửa sổ đến vùng nội dung cần giãn. Khi cấu trúc này rõ ràng, việc thêm widget và nối logic ứng dụng sẽ ít làm hỏng bố cục đã có.

## Tài liệu tham khảo

- [Python — tkinter: Python interface to Tcl/Tk](https://docs.python.org/3/library/tkinter.html): Tra mô hình ứng dụng Tk, cây widget, vòng lặp sự kiện và khác biệt giữa mã Python với lệnh Tcl/Tk.
- [Python — tkinter.ttk: Tk themed widgets](https://docs.python.org/3/library/tkinter.ttk.html): Tra các widget theo chủ đề, `Combobox`, `Treeview`, trạng thái và các tùy chọn liên quan.
- [Tcl/Tk 8.6 — grid](https://www.tcl-lang.org/man/tcl8.6/TkCmd/grid.htm): Tra cú pháp `grid`, trọng số hàng/cột, `sticky` và cơ chế phân phối không gian trong container.
- [Tcl/Tk 8.6 — pack](https://www.tcl-lang.org/man/tcl8.6/TkCmd/pack.htm): Tra thứ tự đóng gói, `side`, `fill`, `expand`, `anchor` và cách pack cấp vùng cho từng widget.
