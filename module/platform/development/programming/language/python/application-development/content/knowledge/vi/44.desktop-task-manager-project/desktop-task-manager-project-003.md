# Thiết kế luồng sự kiện, cập nhật mô hình và phản hồi lỗi qua lớp điều phối giao diện

> **Trọng tâm bài học:** chuyển sự kiện desktop thành ý định có dữ liệu đúng kiểu, cập nhật mô hình qua dịch vụ rồi phản hồi rõ kết quả cho người dùng. **Nguyên tắc cốt lõi:** mô hình chỉ nhận thay đổi hợp lệ; khi gặp lỗi dự kiến, điều phối giữ bản nháp cần sửa và không báo thành công trước khi dịch vụ chấp nhận.

## Mục tiêu học tập

- Phân biệt trạng thái công việc, lựa chọn hiện tại và bản nháp trong ô nhập.
- Ánh xạ sự kiện Tkinter thành lời gọi điều phối có tham số `str` hoặc `str | None`, không dùng vị trí dòng làm định danh.
- Lần theo thứ tự kiểm tra tiêu đề, cập nhật mô hình, dựng lại bảng và thông báo kết quả.
- Xử lý tiêu đề sai, thiếu lựa chọn và mã không còn tồn tại mà không sửa nhầm dữ liệu hoặc xóa bản nháp.
- Kiểm chứng bằng suy luận tĩnh tính lũy đẳng của Hoàn thành và điều kiện bỏ qua sự kiện chọn lặp.

Trong dự án quản lý công việc desktop, một nút bấm không chỉ làm thay đổi vài dòng trên màn hình. Nó thể hiện ý định của người dùng, yêu cầu một thay đổi hợp lệ trong mô hình, rồi đưa kết quả trở lại giao diện. Nếu ba việc này bị trộn trong từng callback, ứng dụng dễ gặp tình trạng bảng báo thành công nhưng mô hình chưa đổi, thông báo lỗi làm mất nội dung đang nhập, hoặc đổi thứ tự bảng khiến thao tác tác động nhầm công việc.

Bài học xây dựng một lát cắt của ứng dụng Python: **thêm công việc, chọn công việc, đổi tiêu đề và đánh dấu hoàn thành**. Tkinter/ttk là giao diện minh họa; các quy tắc công việc nằm ngoài widget. Cách tách này giúp những quy tắc ấy có thể được dùng lại khi ứng dụng bổ sung lưu trữ, API hoặc một giao diện khác, phù hợp với mục tiêu xây dựng ứng dụng Python có thể phát triển và đóng gói lâu dài.

**Phạm vi ví dụ:** ứng dụng học tập hư cấu do người học sở hữu, dữ liệu chỉ nằm trong bộ nhớ của một phiên. Không có truy cập hệ thống công việc thật, cơ sở dữ liệu, API, tác vụ nền hay cơ chế lưu xuống đĩa. Mã, bảng diễn tiến và kết quả trong bài đều là minh họa tĩnh, chưa được thực thi; không phải báo cáo chạy chương trình hay kết quả kiểm thử.

## 1. Xác định hợp đồng trước khi nối sự kiện

### Một công việc gồm những gì?

Mỗi công việc có:

- `id`: chuỗi định danh ổn định trong phiên, không phụ thuộc vị trí trên bảng.
- `title`: tiêu đề đã bỏ khoảng trắng ở hai đầu, từ 1 đến 100 ký tự theo `len()` của Python.
- `done`: đã hoàn thành hay chưa.

Giới hạn theo `len()` là quy ước của ví dụ, không phải cách đếm mọi ký tự nhìn thấy trong mọi ngôn ngữ. Ví dụ cũng cho phép hai công việc trùng tiêu đề; không dùng tiêu đề làm khóa.

Các bất biến cần giữ:

1. Không có công việc nào trong mô hình mang tiêu đề rỗng hoặc quá giới hạn.
2. Đầu vào không hợp lệ không làm thay đổi mô hình và không tiêu thụ mã công việc mới.
3. Một lựa chọn trên bảng chỉ có ý nghĩa khi mã đó còn tồn tại trong mô hình.
4. Giao diện chỉ thông báo thay đổi thành công sau khi dịch vụ đã hoàn tất thay đổi.
5. Dữ liệu đã chấp nhận trong mô hình là nguồn để dựng lại bảng; không đọc ngược nội dung ô hiển thị để xác định dữ liệu nghiệp vụ.

### Ba nơi sở hữu ba loại trạng thái

| Thành phần | Sở hữu | Không nên làm |
| --- | --- | --- |
| Mô hình và dịch vụ công việc | Công việc hợp lệ, định danh, quy tắc đổi trạng thái | Biết `Entry`, màu lỗi hoặc cách đặt focus |
| Lớp điều phối giao diện | Mã đang chọn, trình tự một ca sử dụng, ánh xạ lỗi sang phản hồi | Ghi trực tiếp vào từ điển nội bộ của dịch vụ |
| View Tkinter | Widget, chuỗi đang nhập, cách hiển thị bảng và thông báo | Tự quyết định một tiêu đề có hợp lệ để lưu hay không |

Lớp điều phối có thể được gọi là presenter hoặc controller tùy kiến trúc. Trong bài này, điều quan trọng là **vai trò điều phối**, không phải nhãn của mẫu thiết kế. View gửi ý định và dữ liệu thô; dịch vụ thực hiện quy tắc; điều phối quyết định điều gì được hiển thị sau kết quả đó.

Dữ liệu đang gõ là **bản nháp**, chưa phải một công việc đã được chấp nhận. Vì vậy, xóa lỗi không đồng nghĩa xóa bản nháp. Ngược lại, thay đổi bản nháp không được tự động sửa mô hình sau mỗi phím bấm.

## 2. Từ sự kiện giao diện đến kết quả nghiệp vụ

```mermaid
flowchart TD
    A["Kích hoạt nút Thêm"] --> B["View đọc tiêu đề thô kiểu str"]
    B --> C["Điều phối gọi dịch vụ add"]
    C --> D["Chuẩn hóa và kiểm tra tiêu đề"]
    D --> E{"Tiêu đề hợp lệ?"}
    E -->|Có| F["Tạo Task và cập nhật mô hình"]
    F --> G["Lấy snapshot và dựng bảng theo id"]
    G --> H["Hiện tiêu đề chuẩn hóa và báo thành công trong phiên"]
    E -->|Không| I["TitleError trước khi ghi mô hình"]
    I --> J["Giữ bản nháp, hiện lỗi và đưa focus về ô nhập"]
```

Sự kiện là tín hiệu từ widget, còn lệnh nghiệp vụ trong ví dụ là lời gọi phương thức có dữ liệu được chú thích kiểu như `add(raw_title: str)` hay `select(task_id: str | None)`. Từ `command` trong cấu hình nút Tkinter chỉ tham số nhận callback, không phải một đối tượng lệnh riêng; chú thích kiểu cũng không thay thế việc kiểm tra giá trị tiêu đề ở dịch vụ.

Luồng thêm một công việc hợp lệ:

```text
Người dùng kích hoạt nút Thêm
    → View đọc chuỗi đang nhập
    → Điều phối gọi dịch vụ.add(chuỗi_thô)
    → Dịch vụ chuẩn hóa, kiểm tra, tạo công việc
    → Điều phối nhận công việc đã chấp nhận
    → Điều phối lấy ảnh chụp mô hình, yêu cầu View dựng bảng
    → View giữ lựa chọn theo id và hiển thị phản hồi thành công
```

Luồng không hợp lệ rẽ nhánh **trước khi cập nhật mô hình**:

```text
Chuỗi "   "
    → Dịch vụ phát sinh TitleError
    → Điều phối hiển thị lỗi cạnh ô nhập và đưa focus về đó
    → Giữ nguyên bản nháp, bảng, mã đang chọn và mô hình
```

Một sự kiện giao diện không nhất thiết là lệnh sửa dữ liệu:

| Ý định | Dữ liệu gửi vào điều phối | Có đổi mô hình? | Phản hồi chính |
| --- | --- | --- | --- |
| Chọn một dòng | `task_id` hoặc `None` | Không | Nạp tiêu đề để sửa, cập nhật trạng thái nút |
| Thêm | Tiêu đề thô | Có, nếu hợp lệ | Chọn công việc mới, hiện tiêu đề đã chuẩn hóa |
| Đổi tiêu đề | Tiêu đề thô và mã điều phối đang giữ | Có, nếu hợp lệ | Dựng lại bảng từ mô hình |
| Hoàn thành | Mã điều phối đang giữ | Có, nếu chưa hoàn thành | Hiện trạng thái mới, tắt nút Hoàn thành |
| Chọn lại cùng dòng | Cùng một mã | Không | Không ghi đè bản nháp đang sửa |

Trong Tkinter, callback gắn bằng `bind()` nhận một đối tượng sự kiện. Callback của `command` trên nút thường không nhận đối tượng đó. Vì vậy, dùng một hàm chuyển tiếp khi cần biến sự kiện widget thành lời gọi nghiệp vụ; không đặt việc sửa mô hình vào callback lựa chọn dòng. [Tài liệu Tkinter: bindings và events](https://docs.python.org/3.13/library/tkinter.html#bindings-and-events).

Ví dụ sự khác biệt ở mức cấu hình, không phải một chương trình độc lập:

```python
# Truyền hàm để Tkinter gọi về sau, không gọi hàm ngay lúc cấu hình.
add_button.configure(command=lambda: coordinator.add(title_var.get()))

# Hàm tiếp nhận event rồi chuyển ý định chọn dòng sang điều phối.
def on_selection(event):
    coordinator.select(read_selected_task_id())
```

Các tên ở đoạn ngắn trên chỉ mô tả hợp đồng. Phần 5 đưa ra View đầy đủ cho các lớp ở phần 3 và 4.

## 3. Mô hình và dịch vụ không phụ thuộc Tkinter

Các khối mã từ phần này đến phần 5 được thiết kế để đặt nối tiếp trong cùng một mô-đun Python 3.10 trở lên. Chúng chỉ định nghĩa các thành phần, không có lời gọi mở cửa sổ hay vòng lặp giao diện.

`dataclass(frozen=True)` được dùng cho bản ghi công việc. Trong ví dụ, các trường đều là giá trị bất biến; cập nhật tạo bản ghi mới bằng `replace()`, thay vì để View giữ tham chiếu rồi sửa bản ghi cũ. `frozen=True` không tự kiểm tra nội dung tiêu đề và không phải bất biến sâu cho mọi kiểu dữ liệu. [Tài liệu dataclasses](https://docs.python.org/3.13/library/dataclasses.html#dataclasses.dataclass), [tài liệu replace](https://docs.python.org/3.13/library/dataclasses.html#dataclasses.replace).

```python
from dataclasses import dataclass, replace
from typing import Protocol


class TitleError(ValueError):
    """Tiêu đề không đáp ứng quy tắc của ứng dụng."""


class TaskNotFound(LookupError):
    """Mã công việc không còn hợp lệ."""


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    done: bool = False


def normalize_title(raw: str) -> str:
    title = raw.strip()
    if not title:
        raise TitleError("Nhập tiêu đề công việc.")
    if len(title) > 100:
        raise TitleError("Tiêu đề tối đa 100 ký tự.")
    return title


class TaskService:
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._next_number = 1

    def snapshot(self) -> tuple[Task, ...]:
        # Thứ tự thêm trong phiên; người gọi không nhận từ điển nội bộ.
        return tuple(self._tasks.values())

    def get(self, task_id: str) -> Task:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise TaskNotFound(task_id) from None

    def add(self, raw_title: str) -> Task:
        title = normalize_title(raw_title)
        task_id = f"task-{self._next_number:03d}"
        task = Task(id=task_id, title=title)
        self._tasks[task_id] = task
        self._next_number += 1
        return task

    def rename(self, task_id: str, raw_title: str) -> Task:
        current = self.get(task_id)
        title = normalize_title(raw_title)
        updated = replace(current, title=title)
        self._tasks[task_id] = updated
        return updated

    def complete(self, task_id: str) -> Task:
        current = self.get(task_id)
        if current.done:
            return current
        updated = replace(current, done=True)
        self._tasks[task_id] = updated
        return updated
```

Những quyết định có chủ ý:

- `add()` kiểm tra tiêu đề trước khi ghi dữ liệu và tăng số thứ tự. Một lần thêm sai không để lại công việc nửa chừng.
- `rename()` giữ nguyên `id` và `done`. Bảng có sắp xếp lại cũng không làm mất danh tính công việc.
- `complete()` đặt `done=True`, không đảo ngược giá trị. Gọi lại không biến công việc hoàn thành thành chưa hoàn thành. Đây là tính lũy đẳng của thao tác này, không có nghĩa mọi thao tác đều lũy đẳng: gọi `add()` hai lần vẫn tạo hai công việc.
- Các quy tắc được bảo đảm qua `TaskService`. Tự tạo một `Task` không qua dịch vụ không tự động áp dụng `normalize_title()`.
- Mã tuần tự chỉ dùng trong một phiên bộ nhớ. Khi có lưu trữ nhiều phiên hoặc nhiều nguồn ghi, phải thay bằng cơ chế sinh khóa đáp ứng phạm vi đó; không coi bộ đếm này là định danh toàn hệ thống.

Việc trả về tuple là một ảnh chụp của danh sách bản ghi tại thời điểm gọi, không phải truy vấn sống. Trong ví dụ đơn luồng này, điều phối lấy ảnh chụp mới sau mỗi thao tác thành công.

## 4. Điều phối cập nhật mô hình rồi mới cập nhật View

Định nghĩa một hợp đồng View nhỏ để điều phối không phải biết loại widget cụ thể:

```python
class TaskView(Protocol):
    def read_title(self) -> str: ...
    def render_tasks(
        self, tasks: tuple[Task, ...], selected_id: str | None
    ) -> None: ...
    def set_title(self, text: str) -> None: ...
    def set_title_error(self, text: str) -> None: ...
    def feedback(self, text: str, is_error: bool = False) -> None: ...
    def focus_title(self) -> None: ...
    def set_actions(self, can_rename: bool, can_complete: bool) -> None: ...
```

Điều phối có một mã lựa chọn, không giữ thêm một bản sao từ điển công việc. Mỗi phương thức tương ứng với một ý định của người dùng:

```python
class TaskCoordinator:
    def __init__(self, service: TaskService, view: TaskView) -> None:
        self.service = service
        self.view = view
        self.selected_id: str | None = None

    def start(self) -> None:
        self._render()
        self.view.feedback("Dữ liệu chỉ được giữ trong phiên hiện tại.")

    def _render(self) -> None:
        tasks = self.service.snapshot()
        selected = next(
            (task for task in tasks if task.id == self.selected_id), None
        )
        if selected is None:
            self.selected_id = None
        self.view.render_tasks(tasks, self.selected_id)
        self.view.set_actions(
            can_rename=selected is not None,
            can_complete=selected is not None and not selected.done,
        )

    def _title_error(self, error: TitleError) -> None:
        self.view.set_title_error(str(error))
        self.view.feedback("Chưa thay đổi dữ liệu. Hãy sửa tiêu đề.", True)
        self.view.focus_title()

    def _missing(self) -> None:
        self.selected_id = None
        self._render()
        # Không xóa bản nháp, người dùng vẫn có thể sao chép hoặc thêm mới.
        self.view.feedback(
            "Không tìm thấy công việc đang chọn. Hãy chọn lại trong danh sách.",
            True,
        )

    def select(self, task_id: str | None) -> None:
        # Bỏ qua sự kiện lặp do dựng lại bảng hoặc chọn lại cùng một dòng.
        if task_id == self.selected_id:
            return
        if task_id is None:
            self.selected_id = None
            self.view.set_title("")
            self.view.set_title_error("")
            self._render()
            self.view.feedback("Chọn công việc hoặc nhập tiêu đề để thêm mới.")
            return
        try:
            task = self.service.get(task_id)
        except TaskNotFound:
            self._missing()
            return
        self.selected_id = task.id
        self.view.set_title_error("")
        self.view.set_title(task.title)
        self._render()
        self.view.feedback("Đang chọn một công việc để chỉnh sửa.")

    def add(self, raw_title: str) -> None:
        self.view.set_title_error("")
        try:
            task = self.service.add(raw_title)
        except TitleError as error:
            self._title_error(error)
            return
        self.selected_id = task.id
        self._render()
        self.view.set_title(task.title)
        self.view.feedback("Đã thêm công việc vào phiên hiện tại.")

    def rename(self, raw_title: str) -> None:
        self.view.set_title_error("")
        if self.selected_id is None:
            self.view.feedback("Chọn một công việc trước khi đổi tiêu đề.", True)
            return
        try:
            task = self.service.rename(self.selected_id, raw_title)
        except TitleError as error:
            self._title_error(error)
            return
        except TaskNotFound:
            self._missing()
            return
        self._render()
        self.view.set_title(task.title)
        self.view.feedback("Đã chấp nhận tiêu đề trong phiên hiện tại.")

    def complete(self) -> None:
        if self.selected_id is None:
            self.view.feedback("Chọn một công việc trước khi hoàn thành.", True)
            return
        try:
            self.service.complete(self.selected_id)
        except TaskNotFound:
            self._missing()
            return
        self._render()
        self.view.feedback("Công việc đang ở trạng thái hoàn thành.")
```

### Vì sao không có một callback khổng lồ?

Mỗi nhánh có điểm kết thúc rõ ràng:

- Lỗi tiêu đề: chỉ thay phản hồi, không dựng lại bảng, không xóa chuỗi đang nhập.
- Không có lựa chọn: báo cách khắc phục, không gọi dịch vụ bằng mã giả.
- Mã không tồn tại: bỏ lựa chọn cũ, dựng lại danh sách, giữ bản nháp.
- Thành công: lấy trạng thái từ dịch vụ, dựng bảng, rồi thông báo.

Nút bị vô hiệu hóa giúp người dùng tránh thao tác không phù hợp, nhưng không thay thế kiểm tra trong điều phối và dịch vụ. Một lời gọi nội bộ hoặc sự kiện cũ vẫn có thể đến khi trạng thái lựa chọn đã thay đổi.

`_render()` không đọc lại ô nhập và không tự nạp lại tiêu đề. Nhờ đó, bấm Hoàn thành khi đang gõ bản nháp tiêu đề không làm mất bản nháp đó; hành động này chỉ đổi trạng thái hoàn thành, **không đồng thời lưu tiêu đề đang gõ**. Người dùng cần kích hoạt Đổi tiêu đề để chấp nhận bản nháp. Trong ví dụ, chủ động chọn một công việc khác sẽ thay nội dung biểu mẫu bằng tiêu đề của dòng vừa chọn. Ứng dụng có yêu cầu giữ bản nháp qua nhiều lựa chọn cần bổ sung trạng thái `dirty` và chính sách hỏi giữ/bỏ bản nháp, thay vì âm thầm đổi quy tắc này.

Các ngoại lệ được bắt là lỗi có ý nghĩa nghiệp vụ đã dự kiến. Không thêm `except Exception: pass` để che mọi vấn đề, cũng không đổi mọi lỗi lập trình thành thông báo “tiêu đề sai”. Mẫu này chưa có lớp lưu trữ nên không tạo ra nhánh lỗi ghi đĩa giả.

## 5. Adapter Tkinter mỏng và ánh xạ định danh ổn định

View sau chỉ biết cách tạo widget, chuyển callback và hiển thị dữ liệu. `Treeview` phát `<<TreeviewSelect>>` khi lựa chọn đổi; `selection()` cho biết các mã item đang chọn. Gắn `iid` bằng `task.id` giúp tách định danh khỏi vị trí trên bảng. Trạng thái `disabled` của nút được điều chỉnh bằng `state()`. [Tài liệu ttk.Treeview](https://docs.python.org/3.13/library/tkinter.ttk.html#treeview), [tài liệu trạng thái ttk.Widget](https://docs.python.org/3.13/library/tkinter.ttk.html#widget-states).

```python
import tkinter as tk
from tkinter import ttk


class TkTaskView(ttk.Frame):
    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, padding=12)
        self._rendering = False
        self.title_var = tk.StringVar(master=self)
        self.error_var = tk.StringVar(master=self)
        self.feedback_var = tk.StringVar(master=self)

        ttk.Label(self, text="Tiêu đề công việc (1–100 ký tự)").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        self.title_entry = ttk.Entry(self, textvariable=self.title_var)
        self.title_entry.grid(row=1, column=0, columnspan=3, sticky="ew")
        ttk.Label(self, textvariable=self.error_var, wraplength=480).grid(
            row=2, column=0, columnspan=3, sticky="w"
        )

        self.add_button = ttk.Button(self, text="Thêm")
        self.rename_button = ttk.Button(self, text="Đổi tiêu đề")
        self.complete_button = ttk.Button(self, text="Hoàn thành")
        self.add_button.grid(row=3, column=0, sticky="ew", pady=6)
        self.rename_button.grid(row=3, column=1, sticky="ew", pady=6)
        self.complete_button.grid(row=3, column=2, sticky="ew", pady=6)

        self.tree = ttk.Treeview(
            self,
            columns=("title", "status"),
            show="headings",
            selectmode="browse",
            height=8,
        )
        self.tree.heading("title", text="Công việc")
        self.tree.heading("status", text="Trạng thái")
        self.tree.column("title", width=330)
        self.tree.column("status", width=140)
        self.tree.grid(row=4, column=0, columnspan=3, sticky="nsew")

        ttk.Label(
            self, textvariable=self.feedback_var, wraplength=480
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=6)
        ttk.Label(
            self, text="Minh họa bộ nhớ: đóng ứng dụng sẽ mất dữ liệu."
        ).grid(row=6, column=0, columnspan=3, sticky="w")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

    def connect(self, coordinator: TaskCoordinator) -> None:
        self.add_button.configure(
            command=lambda: coordinator.add(self.read_title())
        )
        self.rename_button.configure(
            command=lambda: coordinator.rename(self.read_title())
        )
        self.complete_button.configure(command=coordinator.complete)

        def on_selection(event: tk.Event) -> None:
            if self._rendering:
                return
            selected = self.tree.selection()
            task_id = selected[0] if len(selected) == 1 else None
            coordinator.select(task_id)

        self.tree.bind("<<TreeviewSelect>>", on_selection)

    def read_title(self) -> str:
        return self.title_var.get()

    def set_title(self, text: str) -> None:
        self.title_var.set(text)

    def set_title_error(self, text: str) -> None:
        self.error_var.set(text)
        self.title_entry.state(["invalid"] if text else ["!invalid"])

    def feedback(self, text: str, is_error: bool = False) -> None:
        prefix = "Lỗi: " if is_error else "Thông tin: "
        self.feedback_var.set(prefix + text)

    def focus_title(self) -> None:
        self.title_entry.focus_set()

    def set_actions(self, can_rename: bool, can_complete: bool) -> None:
        self.rename_button.state(["!disabled"] if can_rename else ["disabled"])
        self.complete_button.state(
            ["!disabled"] if can_complete else ["disabled"]
        )

    def render_tasks(
        self, tasks: tuple[Task, ...], selected_id: str | None
    ) -> None:
        self._rendering = True
        try:
            children = self.tree.get_children()
            if children:
                self.tree.delete(*children)
            for task in tasks:
                self.tree.insert(
                    "",
                    "end",
                    iid=task.id,
                    values=(
                        task.title,
                        "Hoàn thành" if task.done else "Chưa hoàn thành",
                    ),
                )
            if selected_id is not None and self.tree.exists(selected_id):
                self.tree.selection_set(selected_id)
                self.tree.focus(selected_id)
                self.tree.see(selected_id)
        finally:
            self._rendering = False


def compose_task_window(root: tk.Tk) -> TaskCoordinator:
    """Lắp các thành phần; ví dụ không gọi hàm này để mở giao diện."""
    root.title("Quản lý công việc minh họa")
    view = TkTaskView(root)
    view.pack(fill="both", expand=True)
    coordinator = TaskCoordinator(TaskService(), view)
    view.connect(coordinator)
    coordinator.start()
    return coordinator
```

Không có lời gọi `Tk()` hay `mainloop()` trong ví dụ. Hàm lắp ghép chỉ làm rõ quan hệ phụ thuộc: nơi khởi tạo biết cả View lẫn dịch vụ, còn dịch vụ không biết Tkinter.

### Hai lớp bảo vệ khỏi phản hồi sự kiện

Dựng lại bảng có thể làm thay đổi lựa chọn. Nếu callback lựa chọn lại gọi dựng bảng mà không có điều kiện dừng, ứng dụng có thể liên tục nạp lại biểu mẫu hoặc phát sinh chuỗi sự kiện không cần thiết.

Ví dụ dùng hai biện pháp khác nhau:

1. `_rendering` bỏ qua callback nếu nó xảy ra ngay trong lúc đang sửa các item.
2. `select()` không làm gì khi mã đọc được bằng mã điều phối đang giữ. Biện pháp này còn cần khi sự kiện lựa chọn được xử lý sau khi `render_tasks()` đã kết thúc; chỉ một cờ đặt tạm trong lúc dựng bảng là chưa đủ.

Callback đọc **lựa chọn hiện tại**, không suy đoán lựa chọn từ tọa độ chuột. Đổi lựa chọn bằng bàn phím vì vậy vẫn đi qua cùng luồng. Trong lát cắt nhỏ, xóa rồi thêm lại các dòng giúp nhìn rõ nguyên tắc; với bảng lớn, nên cập nhật chênh lệch và bảo toàn vị trí cuộn thay vì dựng lại toàn bộ.

View không đưa SQL, kiểm tra tiêu đề hay việc sửa `done` vào `on_selection`. Nạp một dòng để xem không được vô tình trở thành một thao tác ghi.

## 6. Thiết kế phản hồi để người dùng biết điều gì đã xảy ra

Phản hồi tốt trả lời ba câu hỏi: thao tác nào chưa hoàn tất, dữ liệu có thay đổi không, và người dùng cần làm gì tiếp theo.

| Tình huống | Phản hồi phù hợp | Giữ lại | Tránh |
| --- | --- | --- | --- |
| Tiêu đề rỗng | “Nhập tiêu đề công việc.” cạnh ô nhập | Bản nháp, lựa chọn, danh sách | Đóng biểu mẫu hoặc hiện traceback |
| Tiêu đề quá dài | Nêu giới hạn 100 ký tự | Toàn bộ nội dung để sửa | Cắt ngầm rồi thông báo đã chấp nhận |
| Chưa chọn dòng | “Chọn một công việc trước…” | Mô hình và nội dung đang gõ | Lấy dòng đầu tiên thay người dùng |
| Mã cũ không tồn tại | Yêu cầu chọn lại | Bản nháp, danh sách hiện hành | Chuyển chỉ số dòng cũ sang công việc khác |
| Thành công trong bộ nhớ | Nêu thay đổi đã chấp nhận trong phiên | Lựa chọn theo mã | Khẳng định “đã lưu vào cơ sở dữ liệu” |

Ở View minh họa, lỗi có cả nhãn chữ lẫn trạng thái `invalid`; không phụ thuộc riêng vào màu do theme quyết định. Thông báo thành công là một dòng trạng thái, không mở hộp thoại chặn sau mỗi lần bấm. Ô lỗi được xóa khi bắt đầu một lần thêm/đổi tiêu đề mới; nội dung nhập chỉ được chuẩn hóa trên màn hình sau khi dịch vụ chấp nhận.

Ví dụ chưa có thao tác xóa hay lưu bền. Nếu bổ sung chúng, cần quyết định riêng:

- Xóa: mô tả rõ đối tượng theo tiêu đề và mã, có chính sách xác nhận hoặc hoàn tác phù hợp.
- Ghi đĩa/cơ sở dữ liệu: phân biệt “đã chấp nhận trong bộ nhớ” và “đã ghi bền vững”. Xác định điểm commit, quy tắc rollback và cách khôi phục trước khi báo đã lưu.
- Lỗi kỹ thuật ngoài dự kiến: ghi chẩn đoán tại biên ứng dụng và hiển thị thông báo phù hợp. Không đưa đường dẫn nhạy cảm hay toàn bộ chi tiết nội bộ lên nhãn lỗi. Nếu không biết thay đổi đã commit hay chưa, không khẳng định chắc chắn dữ liệu chưa thay đổi.

Các quyết định mở rộng trên không được ngầm coi là chức năng đã có trong mã mẫu.

## 7. Giữ callback ngắn và làm chủ thứ tự kết quả

Tkinter xử lý giao diện qua vòng lặp sự kiện; một handler chạy lâu sẽ trì hoãn việc xử lý các sự kiện khác. Tài liệu Python khuyến nghị chia công việc dài thành phần nhỏ bằng bộ hẹn giờ hoặc thực hiện ở luồng khác. Ví dụ bài này chỉ sửa dữ liệu bộ nhớ nên dùng callback đồng bộ ngắn. [Tài liệu Tkinter: threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model).

Nếu sau này bổ sung đồng bộ API hoặc nhập nhiều dữ liệu, giữ cấu trúc sự kiện → điều phối → kết quả, nhưng thêm trạng thái rõ ràng:

```text
Sẵn sàng
  → Bắt đầu yêu cầu: chụp dữ liệu đầu vào và mã công việc, gắn request_id
  → Đang xử lý: khóa thao tác xung đột, giữ bản nháp
  → Nhận kết quả: kiểm tra request_id và phiên bản dữ liệu
       → Thành công: chấp nhận kết quả, dựng lại View
       → Lỗi xác định: giữ bản nháp, nêu cách khắc phục
  → Trở về sẵn sàng
```

Đây là thiết kế mở rộng, không phải mã tác vụ nền đã được triển khai. Một số lựa chọn kiến trúc nên giữ nhất quán:

- Chỉ luồng sở hữu giao diện thực hiện cập nhật widget trong thiết kế của ứng dụng. Worker chuyển về dữ liệu hoặc kết quả, không giữ `Entry` hay `Treeview` để sửa trực tiếp.
- Chụp `task_id` tại lúc phát lệnh. Nếu người dùng đổi lựa chọn trong lúc chờ, kết quả không được áp vào dòng mới đang chọn.
- `request_id` giúp nhận diện kết quả đến muộn, nhưng không thay thế phiên bản bản ghi hoặc kiểm soát xung đột khi nhiều nơi có thể ghi dữ liệu.
- Vô hiệu hóa nút khi đang xử lý hạn chế phát lệnh lặp; nó không làm `add()` tự trở thành lũy đẳng. Khi dùng API, quy tắc chống tạo trùng cần được thiết kế ở biên xử lý tương ứng.
- Tách lỗi từ dịch vụ với lỗi dựng View. Nếu mô hình đã thay đổi mà việc hiển thị lỗi, không tự gửi lại lệnh thêm chỉ để “thử lại màn hình”; cần dựng lại từ trạng thái hiện có.

Không dùng vòng lặp chờ bận hoặc gọi xử lý sự kiện lồng nhau như một cách làm cho callback dài “có vẻ không treo”. Chúng làm khó suy luận thứ tự thao tác và trạng thái đang thay đổi.

## 8. Sản phẩm mẫu: luồng thêm, sửa và hoàn thành

Sản phẩm mẫu gồm các lớp dịch vụ, điều phối, View và hàm lắp ghép đầy đủ ở phần 3–5, cùng bảng trạng thái đầu-cuối dưới đây. Các khối mã được ghép theo thứ tự đã nêu, không có phần khởi chạy cửa sổ; bài chỉ phân tích tĩnh sản phẩm này. Giả sử mở đầu phiên bộ nhớ với danh sách rỗng, bộ đếm mã là 1, không có lựa chọn. Bảng sau là **diễn tiến mong đợi theo mã**, không phải kết quả đã chạy:

| Bước | Ý định và dữ liệu | Mô hình mong đợi | Giao diện mong đợi |
| --- | --- | --- | --- |
| 1 | Thêm `"   "` | Rỗng, mã tiếp theo vẫn là `task-001` | Lỗi tiêu đề, giữ ba dấu cách trong ô nhập |
| 2 | Thêm `"  Soạn ghi chú  "` | `task-001`, tiêu đề `Soạn ghi chú`, `done=False` | Chọn `task-001`, hiển thị tiêu đề đã bỏ khoảng trắng |
| 3 | Đổi tiêu đề thành `"   "` | `task-001` giữ nguyên | Giữ bản nháp sai để sửa, bảng chưa đổi |
| 4 | Đổi tiêu đề thành `"Soạn ghi chú họp"` | Cùng mã `task-001`, tiêu đề mới | Lựa chọn không đổi, xóa lỗi tiêu đề |
| 5 | Hoàn thành | `task-001.done=True` | Hiện Hoàn thành, nút Hoàn thành bị vô hiệu hóa |
| 6 | Một lời gọi Hoàn thành lặp đến điều phối | Vẫn `done=True` | Không đảo về Chưa hoàn thành |
| 7 | Thêm `"Đọc tài liệu"` | Thêm `task-002`, `done=False` | Chọn công việc mới, bật Đổi tiêu đề và Hoàn thành |

Kết quả mô hình mong đợi cuối tình huống:

```text
id        | title               | done
----------|---------------------|------
task-001  | Soạn ghi chú họp     | True
task-002  | Đọc tài liệu         | False
```

Ba điểm thiết kế quyết định kết quả:

1. **Kiểm tra trước khi cấp mã:** bước 1 bị từ chối nên bước 2 vẫn nhận `task-001`; mô hình và bộ đếm không có dấu vết của lần nhập sai.
2. **Đổi giá trị, không đổi danh tính:** bước 4 chỉ thay `title`; lựa chọn vẫn theo `task-001`, không phụ thuộc vị trí bảng hoặc tiêu đề hiển thị.
3. **Phản hồi theo kết quả đã chấp nhận:** bước 5 dựng bảng từ snapshot mới rồi tắt nút Hoàn thành; bước 6 không đảo trạng thái vì dịch vụ đặt `done=True`, không dùng phép đảo.

Nhánh ngoại lệ ở bước 3 dừng trước khi ghi mô hình: bảng vẫn hiện `Soạn ghi chú`, ô nhập giữ ba dấu cách, lỗi cạnh ô nhập yêu cầu sửa tiêu đề. Đến bước 4, điều phối xóa lỗi cũ, dịch vụ chấp nhận rồi mới thay nội dung ô nhập bằng tiêu đề mới; không có thao tác lưu đĩa nào trong toàn tình huống.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Nút Thêm tự thực hiện lúc tạo giao diện, chẳng hạn truyền kết quả `coordinator.add(title_var.get())` vào `command` | Hàm bị gọi ngay thay vì được giữ làm callback; nội dung chưa nhập đã bị xử lý | Truyền hàm trì hoãn: `command=lambda: coordinator.add(title_var.get())` để đọc bản nháp lúc kích hoạt |
| Đổi tiêu đề theo chỉ số dòng đầu tiên sau khi sắp xếp | Vị trí hiển thị bị coi là khóa; lệnh tác động nhầm công việc | Đặt `iid=task.id`, đọc `selection()` và gọi dịch vụ bằng chính mã đó |
| Cấp mã rồi mới kiểm tra tiêu đề | Lần nhập rỗng vẫn tiêu thụ mã, có thể để lại bản ghi dở dang nếu ghi sớm | Gọi `normalize_title()` trước việc tạo, ghi `Task` và tăng `_next_number` như trong `add()` |
| Xóa ô nhập mỗi khi có `TitleError` | Nhầm bản nháp với dữ liệu đã chấp nhận; người dùng mất nội dung cần sửa | Chỉ đặt lỗi, phản hồi và focus qua `_title_error()`; không gọi `set_title("")` trong nhánh này |
| Mọi sự kiện chọn dòng đều nạp lại tiêu đề | Dựng bảng có thể phát sự kiện chọn; bản nháp bị ghi đè hoặc tạo chuỗi phản hồi | Kết hợp cờ `_rendering` với điều kiện cùng mã trong `select()`; cờ tạm không đủ cho sự kiện đến muộn |
| Viết Hoàn thành bằng cách đảo `done` | Lệnh lặp làm công việc đã xong trở lại chưa xong | Đặt `done=True`; nếu đã hoàn thành thì trả bản ghi hiện có, giữ tính lũy đẳng |
| Hiện “đã lưu” ngay khi đổi nhãn, hoặc bắt mọi ngoại lệ rồi báo tiêu đề sai | View không chứng minh mô hình đã chấp nhận; lỗi kỹ thuật bị che thành lỗi nhập liệu | Chỉ bắt `TitleError`/`TaskNotFound` ở các nhánh đã biết, phản hồi sau dịch vụ; ghi rõ thành công chỉ trong phiên bộ nhớ |

## Bài thực hành

Chỉ lập bảng và giải thích từ mã nguồn; không mở ứng dụng, chạy mã hoặc thực hiện kiểm thử. Mỗi bài bắt đầu từ trạng thái riêng, không nối bộ đếm giữa các bài.

1. **Theo dõi lệnh cơ bản.** Đầu vào: dịch vụ rỗng, mã tiếp theo là 1, không có lựa chọn. Người dùng thêm `"  Lập danh sách  "` rồi kích hoạt Hoàn thành cho công việc vừa thêm. Đầu ra: ghi lời gọi điều phối tương ứng, bản ghi cuối gồm `id/title/done`, nội dung ô nhập và trạng thái hai nút Đổi tiêu đề / Hoàn thành.
2. **Phân tích biên tiêu đề.** Đầu vào: chỉ có `task-001`, tiêu đề `Báo cáo`, `done=False`, đang chọn mã này. Xét độc lập ba lần đổi tiêu đề: chuỗi chỉ có ba dấu cách; chuỗi gồm 100 chữ `A`; chuỗi gồm 101 chữ `A`. Đầu ra: với từng trường hợp, nêu có `TitleError` không, tiêu đề trong mô hình, bản nháp trên ô nhập và trạng thái `done`. Giải thích tại sao không cần cắt ngầm chuỗi 101 ký tự.
3. **Giữ bản nháp qua sự kiện lặp.** Đầu vào: `task-001` có tiêu đề `Chuẩn bị họp`, `done=False`; `task-002` có tiêu đề `Đọc thư`, `done=False`. Đang chọn `task-001`, ô nhập là `Bản nháp đang sửa`. Lần lượt suy luận `select("task-001")`, `complete()`, `select("task-999")`. Đầu ra: bảng sau mỗi lời gọi gồm mô hình, mã chọn, bản nháp và hai quyền thao tác. Chỉ rõ nhánh nào dựng lại bảng nhưng không lưu bản nháp.
4. **Thiết kế hợp đồng phản hồi.** Đầu vào: `task-001` có tiêu đề `Chốt lịch`, `done=True`, đang chọn công việc này. Soạn bảng quyết định cho ba ca độc lập, mỗi ca đặt lại trạng thái đầu vào: (a) đổi tiêu đề thành `"  Lịch tuần  "`; (b) đổi thành `"   "`; (c) một lời gọi Hoàn thành lặp vẫn tới điều phối. Đầu ra: bảng nêu lời gọi dịch vụ, kết quả mô hình, thao tác View và thông báo cho từng ca; viết thêm ba tiêu chí Given–When–Then tương ứng. Hợp đồng phải phân biệt lưu tiêu đề với hoàn thành và không khẳng định lưu bền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Điều phối nhận `add("  Lập danh sách  ")`, sau đó `complete()`. Bản ghi cuối là `Task(id="task-001", title="Lập danh sách", done=True)`; ô nhập là `Lập danh sách`, Đổi tiêu đề bật và Hoàn thành tắt. `add()` chuẩn hóa trước khi cấp mã; `complete()` chỉ cập nhật trạng thái và không sửa ô nhập.
2. Ba trường hợp đều giữ `done=False` và mã `task-001`. Chuỗi ba dấu cách gây `TitleError("Nhập tiêu đề công việc.")`, mô hình giữ `Báo cáo`, ô nhập giữ ba dấu cách. Chuỗi 100 chữ `A` được chấp nhận, mô hình và ô nhập đều có đúng 100 chữ `A`. Chuỗi 101 chữ `A` gây `TitleError("Tiêu đề tối đa 100 ký tự.")`, mô hình giữ `Báo cáo`, ô nhập giữ 101 chữ `A`. Không cắt ngầm vì như vậy sẽ chấp nhận dữ liệu khác với điều người dùng gửi mà không cho họ quyết định phần cần sửa.
3. Diễn tiến mong đợi:

   | Sau lời gọi | Mô hình | Mã chọn | Ô nhập | Đổi tiêu đề / Hoàn thành |
   | --- | --- | --- | --- | --- |
   | `select("task-001")` | Cả hai bản ghi chưa hoàn thành, tiêu đề giữ nguyên | `task-001` | `Bản nháp đang sửa` | Bật / bật |
   | `complete()` | Chỉ `task-001.done=True`; mọi tiêu đề giữ nguyên | `task-001` | `Bản nháp đang sửa` | Bật / tắt |
   | `select("task-999")` | Giữ nguyên kết quả hàng trước | `None` | `Bản nháp đang sửa` | Tắt / tắt |

   Lần chọn cùng mã trả về ngay, nên không nạp lại tiêu đề. Hoàn thành và nhánh `_missing()` đều dựng bảng nhưng không gọi `set_title()`; bản nháp chưa được chấp nhận vì chưa có lệnh đổi tiêu đề thành công.

4. Bảng quyết định mong đợi:

   | Ca | Dịch vụ và mô hình | View và phản hồi |
   | --- | --- | --- |
   | a | `rename("task-001", "  Lịch tuần  ")` trả bản ghi tiêu đề `Lịch tuần`, vẫn `done=True` | Xóa lỗi, dựng bảng, đặt ô nhập thành `Lịch tuần`; báo “Đã chấp nhận tiêu đề trong phiên hiện tại.” |
   | b | `rename("task-001", "   ")` phát `TitleError`; tiêu đề vẫn `Chốt lịch`, `done=True` | Giữ bản nháp ba dấu cách, không dựng lại bảng; hiện lỗi tiêu đề, thông báo chưa đổi dữ liệu và đưa focus về ô nhập |
   | c | `complete("task-001")` trả bản ghi hiện có, không đảo `done` | Dựng lại bảng, giữ ô nhập; báo “Công việc đang ở trạng thái hoàn thành.” |

   Cả ba ca đều giữ lựa chọn `task-001`, Đổi tiêu đề bật và Hoàn thành tắt. Ba tiêu chí tương ứng: **Given** công việc đã hoàn thành đang được chọn, **When** đổi bằng tiêu đề hợp lệ có khoảng trắng biên, **Then** chỉ tiêu đề được chuẩn hóa và `done` vẫn đúng; **Given** cùng trạng thái ban đầu, **When** đổi bằng chuỗi trắng, **Then** mô hình giữ nguyên và bản nháp còn để sửa; **Given** công việc đã hoàn thành, **When** lệnh Hoàn thành lặp đến, **Then** vẫn hoàn thành và không lưu bản nháp tiêu đề. Các tiêu chí này mô tả kết quả mong đợi, không phải kết quả đã chạy; thông báo chỉ nói đến phiên vì mã không có nơi lưu bền.

</details>

## Câu hỏi tự kiểm tra

Không cần thực thi chương trình để trả lời các câu sau; câu 1 dùng mô hình cuối sản phẩm mẫu ở phần 8:

1. Với dữ liệu cuối bảng, giao diện đổi thứ tự để `task-002` xuất hiện trước. Người dùng chọn `task-001` rồi đổi tiêu đề. Thành phần nào bảo đảm không sửa nhầm dòng đầu tiên?
2. `task-001` đang được chọn. Người dùng gõ `Bản nháp chưa chấp nhận` rồi bảng được dựng lại với cùng lựa chọn. Có nên nạp lại tiêu đề trong mọi callback lựa chọn không?
3. Điều phối nhận `select("task-999")` khi mã đó không tồn tại. Điều gì thay đổi trong mô hình, lựa chọn và ô nhập?
4. Khi bổ sung lưu cơ sở dữ liệu, giao diện có thể thông báo “đã lưu” ngay sau khi đổi chuỗi hiển thị không? Điểm nào phải được làm rõ trước?
5. Chú thích kiểu `raw_title: str` và hàm `normalize_title()` giải quyết hai việc khác nhau như thế nào? Tại sao một chuỗi rỗng vẫn cần bị từ chối?
6. Nếu dịch vụ đã thêm công việc nhưng View gặp lỗi khi dựng bảng, tại sao không tự gọi `add()` lần nữa để thử lại phần hiển thị?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `iid` của item là mã công việc. View gửi mã đó, điều phối giữ mã, dịch vụ tra bằng mã; không thành phần nào dùng số thứ tự hiển thị làm khóa nghiệp vụ.
2. Không. `select()` bỏ qua cùng mã để giữ bản nháp. Cờ `_rendering` chỉ bảo vệ khoảng thời gian đang dựng; điều kiện cùng mã xử lý được cả sự kiện đến sau đó.
3. Dịch vụ phát `TaskNotFound`; mô hình không đổi. `_missing()` bỏ lựa chọn, dựng lại bảng hiện hành và giữ ô nhập. Sau đó, Đổi tiêu đề và Hoàn thành không còn được bật.
4. Không. Phải xác định ý nghĩa của “đã lưu”, khi nào giao dịch được commit, và cách xử lý nếu mô hình bộ nhớ, nơi lưu trữ và View không cập nhật thành công cùng lúc.
5. Chú thích kiểu mô tả hợp đồng dữ liệu để người đọc và công cụ phân tích đối chiếu; nó không tự thực thi kiểm tra nghiệp vụ. `normalize_title()` chuẩn hóa và kiểm tra giá trị thực: chuỗi rỗng vẫn là `str` nhưng không phải tiêu đề công việc hợp lệ theo quy tắc 1–100 ký tự.
6. `add()` không lũy đẳng nên lời gọi mới tạo thêm một công việc khác, dù lần trước chỉ lỗi ở View. Phải phân biệt kết quả thay đổi mô hình với kết quả hiển thị, rồi dựng lại từ snapshot hiện có theo chính sách xử lý lỗi của ứng dụng; không biến lỗi hiển thị thành lệnh tạo trùng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi sự kiện nút chỉ gửi ý định và dữ liệu thô sang điều phối, không ghi trực tiếp mô hình từ View.
- [ ] Callback `command` là hàm được truyền vào; callback `bind()` nhận được đối tượng sự kiện đúng hợp đồng.
- [ ] `iid` và lựa chọn dùng `task.id`, không dùng tiêu đề hoặc chỉ số dòng làm khóa.
- [ ] Quy tắc `strip()` và giới hạn 1–100 ký tự được áp dụng trước khi ghi dữ liệu và cấp mã mới.
- [ ] Các ca chuỗi trắng, đúng 100 và 101 ký tự có kết quả mong đợi rõ, không cắt ngầm đầu vào.
- [ ] Nhánh `TitleError` giữ mô hình, bản nháp và lựa chọn; có thông báo bằng chữ và focus về ô nhập.
- [ ] Thiếu lựa chọn không gọi lệnh sửa; mã không tồn tại đi qua `_missing()` và không sửa một dòng thay thế.
- [ ] Sự kiện chọn cùng mã và sự kiện phát sinh khi dựng bảng không ghi đè bản nháp đang sửa.
- [ ] Hoàn thành lặp không đảo `done`; Hoàn thành không ngầm chấp nhận tiêu đề đang gõ.
- [ ] Bảng được dựng từ snapshot sau thay đổi thành công; lỗi dựng View không dẫn tới gửi lại lệnh thêm.
- [ ] Thông báo thành công chỉ xác nhận dữ liệu trong phiên, không hứa đã lưu đĩa hoặc cơ sở dữ liệu.
- [ ] Tài liệu ghi rõ đây là suy luận tĩnh, không trình bày bảng mong đợi thành bằng chứng đã chạy ứng dụng hoặc kiểm thử.

## 9. Kết luận

Một luồng giao diện dễ hiểu không bắt đầu từ câu hỏi “nút này gọi hàm nào”, mà từ hợp đồng: người dùng muốn làm gì, lớp nào có quyền chấp nhận thay đổi, và điều gì được phản hồi khi thay đổi không thể thực hiện.

Với lát cắt quản lý công việc này:

- View chuyển ý định, giữ bản nháp và hiển thị kết quả.
- Dịch vụ bảo đảm quy tắc, dùng định danh ổn định và chỉ công bố dữ liệu hợp lệ.
- Điều phối bắt lỗi dự kiến, bảo toàn trạng thái cần thiết và dựng lại giao diện sau kết quả nghiệp vụ.
- Thành công trong bộ nhớ không bị đánh đồng với lưu bền; mô hình đã đổi không bị đánh đồng với View đã dựng thành công.

Các lớp và chính sách nghiệp vụ là thiết kế minh họa trong bài, không phải một kiến trúc bắt buộc do Tkinter quy định. Việc đối chiếu tài liệu không thay thế xác minh chạy ứng dụng trên môi trường đích khi dự án bước sang giai đoạn triển khai.

## Tài liệu tham khảo

- [Python 3.13: Tkinter, bindings và events](https://docs.python.org/3.13/library/tkinter.html#bindings-and-events): tra cách đăng ký callback và đối tượng sự kiện khi chuyển ý định từ widget sang điều phối.
- [Python 3.13: Tkinter, threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model): tra mô hình vòng lặp sự kiện và lý do không đặt công việc dài trong callback giao diện.
- [Python 3.13: ttk.Treeview, virtual events và selection](https://docs.python.org/3.13/library/tkinter.ttk.html#treeview): tra `iid`, lựa chọn và sự kiện của bảng để giữ định danh ổn định khi dựng lại View.
- [Python 3.13: dataclasses và replace](https://docs.python.org/3.13/library/dataclasses.html): tra bản ghi `frozen=True` và cập nhật bằng `replace()` trong mô hình công việc.
