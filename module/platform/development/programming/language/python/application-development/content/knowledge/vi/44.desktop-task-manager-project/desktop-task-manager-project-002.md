# Tách mô hình, trạng thái và điều phối GUI, dùng lại lõi có kiểu trong Tkinter hoặc PySide6 đã học

> **Trọng tâm bài học:** Tách mô hình miền, trạng thái màn hình và bộ điều phối để cùng lõi có kiểu phục vụ CLI, Tkinter hoặc PySide6. **Nguyên tắc cốt lõi:** View chỉ phát ý định và vẽ kết quả; quy tắc nghiệp vụ thuộc lõi, còn lựa chọn và bộ lọc thuộc trạng thái trình bày, không được lấy widget làm nguồn dữ liệu có thẩm quyền.

## Mục tiêu học tập

- Phân loại dữ liệu vào `Task`, `AppState` và `ViewModel`, giải thích vì sao lựa chọn không thuộc mô hình miền.
- Thiết kế hướng phụ thuộc để service không nhập GUI và controller chỉ nhận chuỗi, ID hoặc kiểu Python thuần.
- Lần theo một ý định thêm, hoàn thành hoặc xóa qua service, ảnh chụp trạng thái và `render()`.
- Suy ra hàng nhìn thấy, lựa chọn và trạng thái nút khi đổi bộ lọc hoặc gặp tiêu đề không hợp lệ.
- Đối chiếu cách nối sự kiện Tkinter với PySide6 mà không sao chép lõi hay tạo vòng lặp phản hồi khi vẽ.

Một ứng dụng quản lý công việc desktop không nên có toàn bộ nghiệp vụ nằm trong hàm xử lý nút bấm. Nếu thao tác thêm việc chỉ tồn tại trong `on_button_clicked()`, khi thêm một lệnh CLI hoặc đổi thư viện GUI, ta dễ phải sao chép cả kiểm tra dữ liệu lẫn cách lưu công việc.

Trong chương **Dự án quản lý công việc desktop** của mô-đun `PYTHON_APPLICATION_DEVELOPMENT`, bài này thiết kế một ứng dụng cá nhân hư cấu mang tên **Sổ việc nhỏ**. Dữ liệu mẫu do người học sở hữu, không liên quan đến tài khoản hay công việc thật. Ta dùng Tkinter làm bộ chuyển đổi giao diện cụ thể; phương án PySide6 được đối chiếu ở phần sau. Trọng tâm là dùng lại lõi Python có kiểu, không phải trang trí cửa sổ hay triển khai máy chủ.

Các đoạn mã dưới đây là **ví dụ tĩnh và mô tả hành vi kỳ vọng**, không phải kết quả đã chạy ứng dụng, mở giao diện hoặc thực thi bộ kiểm thử. Ví dụ dùng cú pháp Python 3.11 trở lên, với tài liệu API Python 3.13 làm mốc tham chiếu. Tkinter cần được bản phân phối Python cung cấp; bài không giả định máy nào cũng có sẵn môi trường hiển thị.

## 1. Chia trách nhiệm trước khi chia tệp

Ứng dụng có các thao tác: thêm công việc, chọn một công việc, đánh dấu hoàn thành hoặc mở lại, xóa và lọc danh sách. Quy ước nghiệp vụ của ví dụ:

- Mỗi công việc có ID ổn định, tiêu đề và cờ hoàn thành.
- Tiêu đề được bỏ khoảng trắng hai đầu; sau chuẩn hóa phải dài từ 1 đến 120 ký tự theo `len()` của Python, không phải theo số cụm ký tự hiển thị.
- Hai công việc được phép trùng tiêu đề nhưng không đồng nhất về ID.
- Công việc mới luôn chưa hoàn thành.
- Đổi trạng thái hoặc xóa một ID không tồn tại là lỗi nghiệp vụ.
- Kho mẫu chỉ nằm trong bộ nhớ của một tiến trình. Đóng ứng dụng là mất dữ liệu; chưa có đồng bộ, SQLite hay lưu tự động.

Đây là các lựa chọn thiết kế cho ví dụ, không phải quy tắc sẵn có của Tkinter hoặc PySide6.

| Thành phần | Giữ điều gì? | Được làm gì? | Không nên làm gì? |
| --- | --- | --- | --- |
| Mô hình miền `Task` | ID, tiêu đề, hoàn thành | Bảo vệ tính hợp lệ của một công việc | Giữ `StringVar`, chỉ số hàng hay màu nền |
| Lõi ứng dụng `TaskService` | Ca sử dụng và hợp đồng kho | Thêm, đổi trạng thái, xóa, lấy ảnh chụp dữ liệu | Gọi hộp thoại hoặc đọc widget |
| Trạng thái màn hình `AppState` | Bản nháp, bộ lọc, lựa chọn, lỗi, ảnh chụp dữ liệu | Mô tả màn hình hiện tại bằng giá trị Python | Tự ghi kho dữ liệu |
| Phép chiếu `project()` | Không giữ trạng thái riêng | Tạo hàng hiển thị và cờ bật/tắt nút | Gọi GUI hoặc sửa mô hình |
| Bộ điều phối `TaskController` | Trạng thái màn hình hiện hành | Nhận ý định, gọi lõi, cập nhật trạng thái, yêu cầu vẽ | Biết `Treeview`, `QWidget` hoặc SQL |
| View Tkinter/PySide6 | Widget và nối sự kiện | Chuyển sự kiện thành lời gọi có kiểu, vẽ dữ liệu nhận được | Tự quyết định tiêu đề hợp lệ hoặc ghi kho |

Trong bài, “mô hình” nghĩa là mô hình miền. Nó **không đồng nghĩa** với `QAbstractItemModel` của Qt. Một lớp model theo API Qt vẫn thuộc bộ chuyển đổi trình bày nếu nó phụ thuộc Qt.

### Hướng phụ thuộc

```mermaid
flowchart LR
    R["Composition root: tạo và nối thành phần"] --> V["View Tkinter hoặc PySide6"]
    R --> C["TaskController"]
    R --> S["TaskService"]
    R --> K["MemoryTaskStore"]
    V -->|"Gửi ý định có kiểu"| C
    C -->|"Gọi ca sử dụng"| S
    S -->|"Đọc và ghi qua hợp đồng kho"| K
    S --> T["Task và TaskId"]
    C --> A["AppState và project"]
    A --> T
    A --> M["ViewModel"]
    C -->|"Gọi render qua TaskView"| V
    V -->|"Đọc dữ liệu hiển thị"| M
```

Các mũi tên biểu diễn quan hệ tạo, sử dụng hoặc gọi đã ghi trên nhãn; không phải mọi mũi tên đều là lệnh nhập mô-đun. Không có cạnh từ lõi về widget hoặc controller.

`core` không nhập bất kỳ lớp nào từ GUI. Controller chỉ biết một hợp đồng `TaskView`, không biết view cụ thể. Điểm lắp ghép cuối cùng, thường gọi là **composition root**, mới cần biết tất cả các lớp cụ thể.

Một cấu trúc mã nguồn minh họa:

```text
small_tasks/
    __init__.py
    core.py
    screen.py
    controller.py
    tk_view.py
    main.py
```

Đây là tên tệp dùng để giải thích các đoạn mã trong bài; không có yêu cầu tạo hay chạy các tệp này trong phạm vi bài học.

## 2. Lõi có kiểu: dữ liệu và nghiệp vụ không phụ thuộc GUI

Lõi cần nói bằng các kiểu miền, không bằng đối tượng sự kiện hay chuỗi lấy từ widget. `TaskId` giúp trình kiểm tra kiểu phân biệt ID công việc với một chuỗi bất kỳ; `Protocol` mô tả các phương thức mà một kho phải cung cấp. Type hint và `NewType` không tự kiểm tra dữ liệu lúc chạy, vì vậy quy tắc tiêu đề vẫn phải được viết rõ trong mã. Xem [tài liệu `typing` về `NewType` và `Protocol`](https://docs.python.org/3.13/library/typing.html).

Ví dụ đầy đủ cho phần lõi trong `core.py`:

```python
from dataclasses import dataclass, replace
from typing import NewType, Protocol
from uuid import uuid4


TaskId = NewType("TaskId", str)


class TaskError(Exception):
    """Lỗi nghiệp vụ dự kiến, có thể trình bày cho người dùng."""


class InvalidTitle(TaskError):
    pass


class TaskNotFound(TaskError):
    pass


@dataclass(frozen=True, slots=True)
class Task:
    id: TaskId
    title: str
    done: bool = False

    def __post_init__(self) -> None:
        if self.title != self.title.strip() or not 1 <= len(self.title) <= 120:
            raise InvalidTitle(
                "Tiêu đề phải có 1–120 ký tự sau khi bỏ khoảng trắng hai đầu."
            )


class TaskStore(Protocol):
    def all(self) -> tuple[Task, ...]: ...
    def get(self, task_id: TaskId) -> Task | None: ...
    def save(self, task: Task) -> None: ...
    def delete(self, task_id: TaskId) -> None: ...


class MemoryTaskStore:
    def __init__(self) -> None:
        self._items: dict[TaskId, Task] = {}

    def all(self) -> tuple[Task, ...]:
        return tuple(self._items.values())

    def get(self, task_id: TaskId) -> Task | None:
        return self._items.get(task_id)

    def save(self, task: Task) -> None:
        self._items[task.id] = task

    def delete(self, task_id: TaskId) -> None:
        self._items.pop(task_id, None)


class TaskService:
    def __init__(self, store: TaskStore) -> None:
        self._store = store

    def list_tasks(self) -> tuple[Task, ...]:
        return self._store.all()

    def add(self, raw_title: str) -> Task:
        task = Task(id=TaskId(uuid4().hex), title=raw_title.strip())
        self._store.save(task)
        return task

    def set_done(self, task_id: TaskId, done: bool) -> None:
        task = self._require(task_id)
        self._store.save(replace(task, done=done))

    def remove(self, task_id: TaskId) -> None:
        self._require(task_id)
        self._store.delete(task_id)

    def _require(self, task_id: TaskId) -> Task:
        task = self._store.get(task_id)
        if task is None:
            raise TaskNotFound("Công việc không còn tồn tại.")
        return task
```

### Những cam kết quan trọng của lõi

1. **Không lưu một nửa thao tác thêm.** `Task` được tạo và kiểm tra trước `save()`. Tiêu đề không hợp lệ không làm thay đổi kho.
2. **Không cho view sửa công việc tại chỗ.** `Task` là dataclass đóng băng; đổi trạng thái tạo giá trị thay thế. `frozen=True` mô phỏng thuộc tính chỉ đọc, không làm mọi đối tượng lồng bên trong bất biến sâu. Ở đây các trường là chuỗi và boolean, không có danh sách lồng có thể sửa. Xem [dataclasses: frozen instances và `replace()`](https://docs.python.org/3.13/library/dataclasses.html).
3. **Không trả cấu trúc từ điển nội bộ.** `all()` tạo một tuple ảnh chụp; màn hình không thể xóa trực tiếp khóa của kho thông qua kết quả này.
4. **Hợp đồng kho phải được diễn giải.** Trong mẫu, `save()` là ghi thêm hoặc thay thế cùng ID; `delete()` không làm gì nếu thiếu ID. Chính service chịu trách nhiệm báo lỗi khi người dùng yêu cầu xóa một công việc không tồn tại. `all()` của kho bộ nhớ giữ thứ tự thêm; thay thế cùng ID không đẩy công việc xuống cuối.
5. **Không tuyên bố có giao dịch hay an toàn đa luồng.** Chuỗi đọc rồi ghi này dành cho một bộ điều phối đồng bộ, một tiến trình. Khi thay bằng cơ sở dữ liệu hoặc nhiều tác nhân cùng sửa, phải thiết kế lại ranh giới giao dịch và xử lý xung đột.

Trong dự án đã có lõi có kiểu, hãy dùng lại lớp miền, lỗi và service hiện có nếu chúng đáp ứng hợp đồng tương đương. Không chép lõi thành một bản `TaskForTk` và một bản `TaskForQt`. Mã trên chỉ cung cấp một lõi tối thiểu tự chứa để người đọc thấy rõ ranh giới.

## 3. Trạng thái màn hình không phải một kho dữ liệu thứ hai

Cùng một danh sách công việc có thể được nhìn qua các bộ lọc khác nhau. Bộ lọc “Chưa xong” không làm thay đổi trường `done`; chọn một hàng cũng không làm thay đổi công việc.

Phân biệt ba loại dữ liệu:

- **Dữ liệu nghiệp vụ có thẩm quyền:** nằm trong kho, được đổi qua service.
- **Ảnh chụp để hiển thị:** `AppState.tasks`, chỉ được thay bằng kết quả đọc lại service sau thao tác thành công.
- **Trạng thái trình bày:** bộ lọc, ID đang chọn, bản nháp và lỗi. Chúng có thể mất khi đóng cửa sổ mà không làm thay đổi ý nghĩa công việc.

Từ trạng thái, ta suy ra hàng nhìn thấy, số đếm và nút được bật. Không lưu thêm `visible_count`, `can_delete` hay danh sách đã lọc có thể sửa riêng; các bản sao đó dễ lệch nhau.

`screen.py`:

```python
from dataclasses import dataclass, replace
from enum import Enum

from .core import Task, TaskId


class TaskFilter(Enum):
    ALL = "Tất cả"
    OPEN = "Chưa xong"
    DONE = "Đã xong"


@dataclass(frozen=True, slots=True)
class AppState:
    tasks: tuple[Task, ...] = ()
    draft: str = ""
    task_filter: TaskFilter = TaskFilter.ALL
    selected_id: TaskId | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class TaskRow:
    id: TaskId
    title: str
    status: str


@dataclass(frozen=True, slots=True)
class ViewModel:
    rows: tuple[TaskRow, ...]
    draft: str
    task_filter: TaskFilter
    selected_id: TaskId | None
    can_add: bool
    can_change: bool
    toggle_caption: str
    summary: str
    error: str


def visible_tasks(state: AppState) -> tuple[Task, ...]:
    return tuple(
        task for task in state.tasks
        if state.task_filter is TaskFilter.ALL
        or (state.task_filter is TaskFilter.OPEN and not task.done)
        or (state.task_filter is TaskFilter.DONE and task.done)
    )


def normalize_selection(state: AppState) -> AppState:
    visible_ids = {task.id for task in visible_tasks(state)}
    if state.selected_id is not None and state.selected_id not in visible_ids:
        return replace(state, selected_id=None)
    return state


def project(state: AppState) -> ViewModel:
    visible = visible_tasks(state)
    selected = next(
        (task for task in visible if task.id == state.selected_id), None
    )
    return ViewModel(
        rows=tuple(
            TaskRow(task.id, task.title, "Đã xong" if task.done else "Chưa xong")
            for task in visible
        ),
        draft=state.draft,
        task_filter=state.task_filter,
        selected_id=selected.id if selected is not None else None,
        can_add=bool(state.draft.strip()),
        can_change=selected is not None,
        toggle_caption="Mở lại" if selected is not None and selected.done
        else "Hoàn thành",
        summary=f"Hiển thị {len(visible)}/{len(state.tasks)} công việc",
        error=state.error or "",
    )
```

`ViewModel` là một gói dữ liệu đã chuẩn bị cho view, không phải widget. `project()` không ghi kho và không mở cửa sổ; cùng một `AppState` sẽ cho kết quả tương đương.

Quyết định UX ở đây là **bỏ chọn khi công việc không còn nhìn thấy**. Vì vậy, nếu đang lọc “Chưa xong” rồi hoàn thành hàng đã chọn, hàng đó biến mất và hai nút thao tác bị vô hiệu hóa. Công việc vẫn tồn tại trong kho. Không tự chọn hàng kế tiếp và không ngầm thao tác lên công việc bị ẩn.

`can_add` chỉ ngăn thao tác rõ ràng vô nghĩa khi bản nháp toàn khoảng trắng. Nó không thay thế kiểm tra 120 ký tự trong lõi. Cả CLI lẫn GUI đều phải nhận cùng lỗi từ service nếu vi phạm quy tắc này.

## 4. Controller xử lý ý định, không xử lý vị trí pixel

Một sự kiện GUI có thể chứa tọa độ chuột, tên widget hoặc chỉ số hàng. Controller không cần các chi tiết đó. Nó nhận các ý định như `on_add()`, `on_select(task_id)` và `on_filter_changed(TaskFilter.OPEN)`.

Vòng xử lý thống nhất:

```text
Sự kiện GUI
    → view chuyển thành ý định có kiểu
    → controller gọi service nếu là thao tác nghiệp vụ
    → đọc lại ảnh chụp từ service khi thành công
    → chuẩn hóa lựa chọn
    → project(state)
    → view.render(view_model)
```

Chỉ cập nhật giao diện như thể thao tác đã thành công **sau khi** service trả về thành công. Không thêm một hàng vào `Treeview` trước rồi mới kiểm tra tiêu đề.

`controller.py`:

```python
from dataclasses import replace
from typing import Protocol

from .core import TaskError, TaskId, TaskService
from .screen import (
    AppState, TaskFilter, ViewModel,
    normalize_selection, project, visible_tasks,
)


class TaskView(Protocol):
    def render(self, vm: ViewModel) -> None: ...


class TaskController:
    def __init__(self, service: TaskService, view: TaskView) -> None:
        self._service = service
        self._view = view
        self._state = AppState(tasks=service.list_tasks())

    def start(self) -> None:
        self._publish()

    def on_draft_changed(self, text: str) -> None:
        if text == self._state.draft:
            return
        self._state = replace(self._state, draft=text, error=None)
        self._publish()

    def on_filter_changed(self, task_filter: TaskFilter) -> None:
        if task_filter is self._state.task_filter:
            return
        self._state = replace(
            self._state, task_filter=task_filter, error=None
        )
        self._publish()

    def on_select(self, task_id: TaskId | None) -> None:
        visible_ids = {task.id for task in visible_tasks(self._state)}
        accepted_id = task_id if task_id in visible_ids else None
        if accepted_id == self._state.selected_id:
            return
        self._state = replace(self._state, selected_id=accepted_id, error=None)
        self._publish()

    def on_add(self) -> None:
        try:
            task = self._service.add(self._state.draft)
        except TaskError as exc:
            self._show_error(str(exc))
            return
        self._state = replace(
            self._state,
            tasks=self._service.list_tasks(),
            draft="",
            selected_id=task.id,
            error=None,
        )
        self._publish()

    def on_toggle_selected(self) -> None:
        selected = next(
            (task for task in visible_tasks(self._state)
             if task.id == self._state.selected_id),
            None,
        )
        if selected is None:
            self._show_error("Hãy chọn một công việc đang hiển thị.")
            return
        try:
            self._service.set_done(selected.id, not selected.done)
        except TaskError as exc:
            self._show_error(str(exc))
            return
        self._state = replace(
            self._state, tasks=self._service.list_tasks(), error=None
        )
        self._publish()

    def on_remove_selected(self) -> None:
        task_id = self._state.selected_id
        if task_id is None:
            self._show_error("Hãy chọn một công việc đang hiển thị.")
            return
        try:
            self._service.remove(task_id)
        except TaskError as exc:
            self._show_error(str(exc))
            return
        self._state = replace(
            self._state,
            tasks=self._service.list_tasks(),
            selected_id=None,
            error=None,
        )
        self._publish()

    def _show_error(self, message: str) -> None:
        self._state = replace(self._state, error=message)
        self._publish()

    def _publish(self) -> None:
        self._state = normalize_selection(self._state)
        self._view.render(project(self._state))
```

### Vì sao controller vẫn kiểm tra khi nút đã bị khóa?

Trạng thái nút là hỗ trợ thao tác, không phải hàng rào bảo vệ nghiệp vụ. Một nguồn sự kiện khác hoặc một adapter khác vẫn có thể gọi `on_add()` khi bản nháp rỗng hoặc gọi đổi trạng thái khi chưa chọn gì. Controller và service cần phản hồi đúng trong các tình huống ấy.

Controller không bắt `Exception` rồi bỏ qua mọi lỗi. Ở đây nó chỉ bắt `TaskError` đã được quy định. Lỗi lập trình không nên bị biến thành thông báo “thao tác thành công”. Nếu sau này kho có thể lỗi I/O, hãy định nghĩa lỗi hạ tầng có kiểm soát, xử lý lỗi đọc lại sau ghi và quy tắc phục hồi ảnh chụp. Ví dụ bộ nhớ hiện tại không giải quyết bài toán đó.

## 5. Tkinter chỉ là bộ chuyển đổi giao diện

Trong Tkinter, `command` chuyển thao tác nút bấm thành lời gọi hàm. `Treeview.selection()` cho biết ID hàng đang được chọn; sự kiện `<<TreeviewSelect>>` báo thay đổi lựa chọn. Ta dùng ID miền làm `iid`, không dùng chỉ số hàng hay tiêu đề làm khóa. Các API này được mô tả trong [tài liệu chính thức `ttk.Treeview`](https://docs.python.org/3.13/library/tkinter.ttk.html#treeview).

Ví dụ bộ chuyển đổi trong `tk_view.py`:

```python
import tkinter as tk
from tkinter import ttk

from .controller import TaskController
from .core import TaskId
from .screen import TaskFilter, ViewModel


class TkTaskView:
    def __init__(self, root: tk.Tk) -> None:
        self._controller: TaskController | None = None
        self._rendering = False
        self._draft = tk.StringVar(master=root)
        self._filter = tk.StringVar(master=root, value=TaskFilter.ALL.value)
        self._error = tk.StringVar(master=root)
        self._summary = tk.StringVar(master=root)

        root.title("Sổ việc nhỏ — dữ liệu bộ nhớ")
        panel = ttk.Frame(root, padding=12)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(3, weight=1)

        ttk.Label(panel, text="Công việc mới").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(panel, textvariable=self._draft)
        entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self._add = ttk.Button(panel, text="Thêm")
        self._add.grid(row=1, column=1)

        filters = ttk.Combobox(
            panel,
            state="readonly",
            values=tuple(item.value for item in TaskFilter),
            textvariable=self._filter,
        )
        filters.grid(row=2, column=0, sticky="w", pady=8)
        filters.bind("<<ComboboxSelected>>", self._filter_changed)

        self._tree = ttk.Treeview(
            panel, columns=("title", "status"),
            show="headings", selectmode="browse",
        )
        self._tree.heading("title", text="Công việc")
        self._tree.heading("status", text="Trạng thái")
        self._tree.column("title", width=300)
        self._tree.column("status", width=100)
        self._tree.grid(row=3, column=0, columnspan=2, sticky="nsew")
        self._tree.bind("<<TreeviewSelect>>", self._selection_changed)

        actions = ttk.Frame(panel)
        actions.grid(row=4, column=0, columnspan=2, sticky="w", pady=8)
        self._toggle = ttk.Button(actions, text="Hoàn thành")
        self._toggle.pack(side="left", padx=(0, 8))
        self._remove = ttk.Button(actions, text="Xóa")
        self._remove.pack(side="left")
        ttk.Label(panel, textvariable=self._summary).grid(
            row=5, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(panel, textvariable=self._error, wraplength=420).grid(
            row=6, column=0, columnspan=2, sticky="w"
        )
        self._draft.trace_add("write", self._draft_changed)

    def connect(self, controller: TaskController) -> None:
        self._controller = controller
        self._add.configure(command=controller.on_add)
        self._toggle.configure(command=controller.on_toggle_selected)
        self._remove.configure(command=controller.on_remove_selected)

    def _draft_changed(self, *_args: str) -> None:
        if not self._rendering and self._controller is not None:
            self._controller.on_draft_changed(self._draft.get())

    def _filter_changed(self, _event: object) -> None:
        if not self._rendering and self._controller is not None:
            self._controller.on_filter_changed(TaskFilter(self._filter.get()))

    def _selection_changed(self, _event: object) -> None:
        if self._rendering or self._controller is None:
            return
        selected = self._tree.selection()
        task_id = TaskId(selected[0]) if selected else None
        self._controller.on_select(task_id)

    def render(self, vm: ViewModel) -> None:
        self._rendering = True
        try:
            if self._draft.get() != vm.draft:
                self._draft.set(vm.draft)
            if self._filter.get() != vm.task_filter.value:
                self._filter.set(vm.task_filter.value)

            wanted_ids = {str(row.id) for row in vm.rows}
            for iid in self._tree.get_children():
                if iid not in wanted_ids:
                    self._tree.delete(iid)
            for index, row in enumerate(vm.rows):
                iid = str(row.id)
                values = (row.title, row.status)
                if self._tree.exists(iid):
                    self._tree.item(iid, values=values)
                else:
                    self._tree.insert("", "end", iid=iid, values=values)
                self._tree.move(iid, "", index)

            desired = () if vm.selected_id is None else (str(vm.selected_id),)
            actual = self._tree.selection()
            if actual != desired:
                if desired:
                    self._tree.selection_set(*desired)
                elif actual:
                    self._tree.selection_remove(*actual)

            self._add.state(("!disabled",) if vm.can_add else ("disabled",))
            change_state = ("!disabled",) if vm.can_change else ("disabled",)
            self._toggle.state(change_state)
            self._remove.state(change_state)
            self._toggle.configure(text=vm.toggle_caption)
            self._summary.set(vm.summary)
            self._error.set(vm.error)
        finally:
            self._rendering = False
```

Ở đây view nhận `ViewModel` rồi hòa giải danh sách hàng theo ID: xóa hàng không còn hiển thị, cập nhật hoặc thêm hàng cần có và đặt thứ tự. Nó không xóa trắng rồi dựng lại mọi widget sau mỗi ký tự nhập. Với danh sách rất lớn, việc duyệt toàn bộ hàng trong mỗi lần vẽ vẫn có chi phí; khi đó có thể tách vùng nhập khỏi vùng danh sách hoặc áp dụng cập nhật khác biệt sâu hơn.

### Ngăn vòng lặp sự kiện do chính thao tác vẽ

`StringVar.set()` có thể kích hoạt callback theo dõi biến; thay đổi lựa chọn trong cây cũng có thể phát sinh sự kiện lựa chọn. Nếu callback luôn yêu cầu vẽ lại vô điều kiện, ta dễ gặp chuỗi `render → event → render`.

Ví dụ dùng hai lớp bảo vệ:

- `_rendering` ngăn phản hồi ngay trong lúc view đang ghi widget.
- So sánh giá trị cũ/mới trong controller ngăn phản hồi thừa, kể cả khi sự kiện lựa chọn được xử lý sau khi `render()` kết thúc.

Không dựa vào giả định rằng mọi sự kiện đều được phát đồng bộ. Callback lựa chọn đọc **lựa chọn hiện tại** của cây và gửi ID; controller chỉ chấp nhận ID còn trong tập nhìn thấy. Chuỗi lấy từ `selection()` được chuyển thành `TaskId` ở biên adapter, vì các `iid` do chính view này dựng từ ID miền. Việc chuyển kiểu đó không phải xác thực ID đến từ nguồn bên ngoài.

Không đặt quy tắc “tiêu đề tối đa 120 ký tự” vào callback `trace_add`. Widget có thể hỗ trợ báo sớm, nhưng lõi vẫn là nơi quyết định cuối cùng.

## 6. Lắp ghép đúng một lần ở biên ứng dụng

`main.py` minh họa điểm nối các thành phần; đoạn này cũng chỉ để đọc tĩnh:

```python
import tkinter as tk

from .controller import TaskController
from .core import MemoryTaskStore, TaskService
from .tk_view import TkTaskView


def main() -> None:
    root = tk.Tk()
    service = TaskService(MemoryTaskStore())
    view = TkTaskView(root)
    controller = TaskController(service, view)
    view.connect(controller)
    controller.start()
    root.mainloop()


if __name__ == "__main__":
    main()
```

Thứ tự có ý nghĩa: tạo view, tạo controller với view đó, nối callback rồi mới vẽ trạng thái đầu tiên. Không tạo một `TaskService(MemoryTaskStore())` mới cho từng lần bấm nút vì mỗi kho mới sẽ là một bộ dữ liệu rỗng khác.

Chỉ có một vòng lặp GUI ở điểm lắp ghép. Không gọi `mainloop()` từ controller hay từ thao tác thêm công việc. Trong mẫu, mọi thao tác đều ngắn và đồng bộ trong bộ nhớ.

## 7. Dùng lại lõi ở CLI và khi đổi sang PySide6

### Dùng lại ca sử dụng, không dùng lại widget

Một adapter CLI có thể gọi chính `TaskService.add()` và `TaskService.set_done()`. Chẳng hạn, đoạn mã tĩnh sau mô tả một ca sử dụng không cần GUI:

```python
from .core import MemoryTaskStore, TaskService


def cli_example() -> tuple[str, ...]:
    service = TaskService(MemoryTaskStore())
    first = service.add("  Soạn ghi chú học tập  ")
    service.add("Sắp xếp tài liệu mẫu")
    service.set_done(first.id, True)
    return tuple(task.title for task in service.list_tasks() if not task.done)
```

Giá trị trả về kỳ vọng là `("Sắp xếp tài liệu mẫu",)`. Cùng quy tắc bỏ khoảng trắng và cùng mô hình `Task` được áp dụng. Đây là ví dụ có kho riêng trong bộ nhớ, **không phải** CLI đang chia sẻ dữ liệu với cửa sổ khác. Muốn hai tiến trình cùng thấy dữ liệu, cần một giải pháp lưu trữ chung và quy tắc nhất quán rõ ràng.

### Nếu dự án chọn PySide6

Không cần triển khai đồng thời hai GUI. Nếu chọn PySide6 thay cho Tkinter, giữ nguyên `core.py`, `screen.py` và controller; thay `TkTaskView` bằng một view có `render(vm)` tương đương và thay điểm khởi tạo GUI.

| Ý định/hiển thị | Tkinter trong mẫu | Hướng chuyển sang PySide6 |
| --- | --- | --- |
| Bản nháp đổi | Theo dõi `StringVar` | Nhận signal nhập văn bản từ `QLineEdit`, chuyển chuỗi cho controller |
| Bấm thêm | `Button.command` | Nối signal `clicked` với một slot/lambda gọi `on_add()` |
| Chọn việc | Đọc `Treeview.selection()` | Lấy ID miền được lưu kèm item hoặc vai trò dữ liệu, không lấy số hàng làm ID |
| Vẽ danh sách | `Treeview` nhận các `TaskRow` | `QListWidget` hoặc model trình bày Qt nhận các hàng từ `ViewModel` |
| Khóa thao tác | Trạng thái `disabled` | Gọi `setEnabled()` bằng cờ trong `ViewModel` |
| Tránh phản hồi khi vẽ | Cờ `_rendering` và so sánh giá trị | Chặn signal ở các widget/selection model thích hợp và vẫn so sánh trạng thái |

Qt nối signal với hàm nhận qua `connect()`. `QSignalBlocker` có thể tạm chặn signal của một `QObject` rồi phục hồi trạng thái chặn trước đó; nó không tự chặn mọi đối tượng con và cũng không thay thế việc thiết kế vòng cập nhật. Tham khảo [Signals and Slots](https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html) và [QSignalBlocker](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QSignalBlocker.html).

Ranh giới không thay đổi: `QObject`, `Signal`, `Slot`, `QModelIndex` và widget Qt nằm trong adapter. Không đổi `Task` thành lớp con của `QObject` chỉ để nối signal. Lõi vẫn có thể được dùng bởi một CLI hoặc một lớp API trong những phần khác của mô-đun mà không kéo theo Qt.

## 8. Sản phẩm mẫu: Sổ việc nhỏ từ lõi đến giao diện

**Bối cảnh và sản phẩm đầu ra:** Một người dùng quản lý các việc học tập hư cấu trong một phiên bộ nhớ. Bộ mã hoàn chỉnh ở các mục 2–6 gồm `core.py`, `screen.py`, `controller.py`, `tk_view.py` và `main.py`, đặt trong gói có `__init__.py` rỗng như mục 1. Các tệp ghép thành một ứng dụng có thêm, chọn, hoàn thành/mở lại, xóa và lọc; `main.py` nối đúng các thành phần đã trình bày, không cần thêm một lớp nghiệp vụ nằm trong widget. Đây là sản phẩm mã để đọc tĩnh, không phải xác nhận đã khởi chạy hay đóng gói phát hành.

### Kịch bản đầu-cuối và kết quả nghiệm thu trên giấy

Xét độc lập một bộ dữ liệu minh họa gồm hai việc, theo thứ tự:

| ID minh họa | Tiêu đề | Hoàn thành |
| --- | --- | --- |
| `a1` | Soạn ghi chú học tập | `False` |
| `b2` | Sắp xếp tài liệu mẫu | `True` |

Các ID ngắn chỉ dùng để theo dõi trên giấy; mã thêm thật trong ví dụ tạo ID bằng UUID. Ta ký hiệu ID của việc thêm sau đó là `c3`, không yêu cầu UUID thực tế có giá trị này. Ban đầu bộ lọc là “Tất cả”, chưa chọn hàng, bản nháp rỗng và chưa có lỗi.

| Bước/ý định | Thay đổi nghiệp vụ | Trạng thái và hiển thị kỳ vọng |
| --- | --- | --- |
| Vẽ lần đầu | Không | Có hai hàng, `Hiển thị 2/2 công việc`; nút Thêm, Hoàn thành, Xóa đều bị khóa |
| Chọn `a1` | Không | `selected_id=a1`; bật Hoàn thành và Xóa |
| Chuyển sang “Chưa xong” | Không | Chỉ còn `a1`, vẫn giữ chọn `a1`, số đếm `1/2` |
| Hoàn thành hàng đang chọn | `a1.done=True` | Không còn hàng nào trong bộ lọc hiện tại; bỏ chọn; số đếm `0/2`; khóa hai nút thao tác |
| Chuyển sang “Đã xong” | Không | Cả `a1` và `b2` xuất hiện; không tự khôi phục lựa chọn cũ |
| Nhập `  Đọc tài liệu API  ` | Không | Giữ nguyên bản nháp đang nhập; bật Thêm |
| Thêm | Tạo việc chưa hoàn thành có tiêu đề `Đọc tài liệu API` | Bản nháp rỗng; việc mới bị ẩn dưới bộ lọc “Đã xong”; không có lựa chọn; số đếm `2/3` |
| Chuyển sang “Tất cả” | Không | Hiển thị cả ba việc, số đếm `3/3`, việc mới đứng cuối |
| Chọn việc mới `c3`, rồi Xóa | Xóa đúng `c3` khỏi kho | Còn `a1`, `b2`, cả hai đã xong; bản nháp rỗng, không chọn hàng, số đếm `2/2`, hai nút thao tác bị khóa |

Chính sách thêm khi hàng mới bị lọc ẩn phải được quyết định trước. Mẫu này **không tự đổi bộ lọc**. Một thiết kế khác có thể chuyển về “Tất cả”, nhưng cần thể hiện rõ trong controller và tài liệu hành vi, không để mỗi view tự quyết định khác nhau.

### Phân tích các quyết định thiết kế

1. **Dùng ID xuyên suốt:** `a1`, `b2`, `c3` đại diện cho danh tính, không phải số hàng. Vì vậy việc lọc và việc xóa `c3` không thể đổi thành xóa `b2` do vị trí hiển thị thay đổi; hai tiêu đề trùng nhau vẫn tách biệt.
2. **Chỉ một nơi quyết định nghiệp vụ:** `TaskService` chuẩn hóa tiêu đề rồi mới lưu `Task`. Adapter CLI và Tkinter đều nhận cùng quy tắc, không cần hai phiên bản kiểm tra 120 ký tự.
3. **Chuẩn hóa lựa chọn trước khi chiếu:** `normalize_selection()` loại lựa chọn đã bị ẩn sau hoàn thành hoặc thêm dưới bộ lọc “Đã xong”. `project()` suy ra nút thao tác từ tập nhìn thấy, tránh giữ một cờ bật nút lỗi thời.
4. **Tách cập nhật khỏi sự kiện phản hồi:** View hòa giải theo ID, dùng cờ khi vẽ và controller bỏ qua giá trị không đổi. Việc vẽ lại không gọi một ca sử dụng thêm/xóa; đổi sang PySide6 chỉ thay phần nối signal và cập nhật widget.

### Những trường hợp biên cần suy luận riêng

- **Thêm tiêu đề toàn khoảng trắng:** nút bị khóa; nếu vẫn gọi `on_add()` trực tiếp, lõi trả `InvalidTitle`, không tạo việc và controller giữ bản nháp để sửa.
- **Tiêu đề sau chuẩn hóa dài 121 ký tự:** lõi từ chối; không có hàng mới. Lỗi hiển thị là dữ liệu trong trạng thái, không phải hộp thoại do lõi mở.
- **Hai việc cùng tiêu đề:** được tạo thành hai ID khác nhau; xóa một ID không xóa việc còn lại.
- **Đổi bộ lọc làm mất hàng đang chọn:** bỏ chọn trước khi tạo `ViewModel`; không giữ quyền thao tác lên hàng vô hình.
- **Không chọn hàng nhưng nhận ý định hoàn thành:** không gọi service, chỉ hiện thông báo chọn một công việc.
- **ID đã mất khi gọi trực tiếp service:** `TaskNotFound`; không tự chọn một ID khác để hoàn thành thay.
- **Vẽ lại cùng `ViewModel`:** không thêm công việc mới, không đổi trạng thái miền, không nhân đôi hàng. Các sự kiện phản hồi tương đương dừng ở các kiểm tra giá trị cũ/mới.

Các bảng là đặc tả kỳ vọng để đọc và đối chiếu thiết kế, không phải báo cáo kiểm thử đã thực thi.

## 9. Không để ranh giới GUI phá vỡ khi bổ sung I/O

Nếu sau này thay kho bộ nhớ bằng SQLite hoặc gọi API, không thể chỉ đổi một lớp rồi khẳng định mọi đặc tính vẫn giữ nguyên. Độ trễ, lỗi kết nối, khả năng ghi thành công nhưng đọc lại thất bại và quyền sở hữu kết nối đều trở thành vấn đề mới.

Tài liệu Tkinter lưu ý rằng trình xử lý sự kiện phải hoàn tất nhanh, nếu không sẽ chặn các sự kiện khác. Tác vụ dài cần được chia nhỏ hoặc đưa ra ngoài trình xử lý; xem [Tkinter: threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model). Với thiết kế đang xét, có thể định hướng mở rộng như sau, chưa triển khai mã nền trong bài:

1. Bổ sung trạng thái `busy` và kết quả có kiểu cho thao tác chậm; khóa những hành động xung đột.
2. Bộ làm việc nền nhận dữ liệu Python thuần, không nhận widget và không gọi `render()` trực tiếp.
3. Chuyển kết quả về luồng GUI qua cơ chế phù hợp; chỉ tại đó mới cập nhật `AppState` và vẽ.
4. Gắn mã yêu cầu hoặc phiên bản ảnh chụp nếu có thể có nhiều lần tải chồng nhau; bỏ kết quả cũ đến muộn theo chính sách đã chọn.
5. Phân biệt lỗi nghiệp vụ với lỗi lưu trữ; không xóa bản nháp chỉ vì người dùng đã bấm nút, không thông báo thành công khi chưa xác định được kết quả ghi.

Gọi `after()` để lập lịch một hàm dài vẫn không làm hàm đó trở thành tác vụ nền. Tương tự, thêm từ khóa `async` không tự tích hợp vòng lặp bất đồng bộ với vòng lặp GUI.

Ở phiên bản hiện tại, không thêm sẵn thread, hàng đợi hay tầng mạng chỉ vì “sau này có thể cần”. Cần giữ lõi không phụ thuộc GUI ngay từ đầu, nhưng không cần xây hết hạ tầng tương lai.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Vì sao sai ranh giới? | Hướng sửa |
| --- | --- | --- |
| `Task` có trường `is_selected` | Lựa chọn là trạng thái của màn hình, không phải bản chất công việc | Chuyển sang `AppState.selected_id` |
| Callback thêm vừa kiểm tra tiêu đề vừa gọi SQL | Nghiệp vụ và lưu trữ bị buộc vào thư viện GUI | View gửi ý định, controller gọi service, service dùng kho |
| Hoàn thành bằng `tasks[tree.index(item)]` | Bộ lọc/sắp xếp làm chỉ số hàng khác vị trí dữ liệu | Gửi ID ổn định |
| Dùng tiêu đề làm khóa của cây | Hai việc trùng tiêu đề không thể tách biệt | Dùng `TaskId` làm `iid` |
| Chỉ đổi chữ “Đã xong” trong cây | Widget đổi nhưng kho chưa đổi; lần vẽ sau mất thay đổi | Gọi service rồi đọc lại ảnh chụp |
| Sửa `AppState.tasks` để giả lập ghi thành công | Ảnh chụp trở thành nguồn sự thật cạnh tranh với kho | Chỉ thay từ kết quả đọc lõi sau thao tác thành công |
| Render luôn gọi lại handler cho mọi trường | Có thể lặp sự kiện hoặc làm mất thông báo lỗi | Chỉ ghi khi cần, chặn phản hồi, bỏ qua sự kiện không đổi |
| Mỗi adapter tự kiểm tra tiêu đề theo cách khác | CLI, Tkinter, PySide6 chấp nhận dữ liệu khác nhau | Tập trung quy tắc bắt buộc trong lõi |
| Bắt mọi lỗi rồi vẫn xóa bản nháp | Người dùng mất dữ liệu và không biết thao tác thất bại | Bắt lỗi dự kiến, giữ trạng thái cần sửa, chỉ dọn bản nháp khi thành công |

Đừng đánh giá việc tách lớp chỉ bằng số lượng tệp. Một lớp mang tên `Controller` nhưng vẫn nhận `Treeview` và gọi `.item()` vẫn đang phụ thuộc Tkinter. Ngược lại, một ứng dụng nhỏ có thể đặt các lớp thuần Python gần nhau mà vẫn giữ được hướng phụ thuộc rõ ràng.

## Bài thực hành

Không mở ứng dụng và không chạy bộ kiểm thử. Mỗi bài là một ca độc lập; chỉ dùng hợp đồng và mã tĩnh trong bài để lập bảng hoặc mô tả phương án.

1. **Cơ bản, ID và thứ tự:** Kho có `p1` và `p2`, cùng tiêu đề `Đọc sách`, đều chưa xong. View sắp thứ tự thành `p2`, `p1`; người dùng chọn `p2` rồi Xóa. Hãy ghi ID truyền tới controller, tập ID còn trong kho, lựa chọn sau thao tác và giải thích vì sao không dùng chỉ số hàng hoặc tiêu đề làm khóa.
2. **Trường hợp biên bộ lọc:** Chỉ có `b2`, tiêu đề `Sắp xếp tài liệu mẫu`, `done=True`; đang lọc “Đã xong”, chọn `b2`, bản nháp rỗng. Người dùng Mở lại. Lập bảng đầu ra gồm `b2.done`, các hàng nhìn thấy, `selected_id`, `can_add`, `can_change`, `summary` và cho biết việc có bị xóa khỏi kho không.
3. **Thiết kế adapter:** Một view PySide6 đang giữ item có ID miền `q7` trong vai trò dữ liệu do chính ứng dụng đặt; item không phải dữ liệu từ bên ngoài. View định truyền cả `QListWidgetItem` vào controller. Đề xuất chữ ký thay thế, mô tả chuyển đổi ở biên view cho hai trường hợp chọn `q7` và bỏ chọn, và chỉ ra nơi xác nhận ID có còn nhìn thấy. Không viết hay chạy GUI.
4. **Tổng hợp, đổi tên:** Kho có `r4`, tiêu đề `Bản cũ`, chưa xong; bộ lọc “Tất cả”, đang chọn `r4`. Thiết kế ý định “Đổi tên việc đang chọn” với ô sửa riêng. Lập bảng trách nhiệm của lõi, trạng thái, controller, view và kết quả cho ba đầu vào độc lập: `  Bản mới  `, chỉ ba dấu cách và chuỗi 121 ký tự `a`. Nêu lúc nào xóa bản nháp sửa, lúc nào đọc lại ảnh chụp; giữ nguyên ID và quy tắc tiêu đề hiện có.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. View gửi `TaskId("p2")`; service xóa `p2`, kho còn `{p1}`. Controller bỏ chọn, hai nút thao tác bị khóa sau khi chiếu trạng thái. Thứ tự là chi tiết trình bày: dùng chỉ số có thể trỏ nhầm sang `p1`; dùng tiêu đề không phân biệt được hai việc. ID ổn định bảo toàn đúng đối tượng qua sắp xếp.
2. Kết quả là `b2.done=False`, `rows=()`, `selected_id=None`, `can_add=False`, `can_change=False`, `summary="Hiển thị 0/1 công việc"`. `b2` vẫn nằm trong kho. Service đổi trạng thái, bộ lọc không còn nhận việc đó, và bước chuẩn hóa lựa chọn bỏ chọn trước khi vẽ; vì vậy không được giữ quyền thao tác lên hàng ẩn.
3. Giữ chữ ký `on_select(task_id: TaskId | None) -> None`. Khi có item, view lấy chuỗi ID miền kèm item, chuyển thành `TaskId("q7")` và gửi; khi bỏ chọn thì gửi `None`. Controller đối chiếu ID với `visible_tasks(self._state)`, không chấp nhận một item Qt hay một số hàng thay thế. Việc chuyển kiểu ở adapter không tự xác thực dữ liệu, nhưng tách Qt khỏi hợp đồng controller.
4. Lõi thêm `rename(task_id: TaskId, raw_title: str) -> None`: tìm việc theo ID, bỏ khoảng trắng, tạo `Task` thay thế hợp lệ trước khi lưu. Trạng thái giữ bản nháp sửa riêng; view phát ý định xác nhận, không ghi kho trên từng ký tự; controller chỉ dọn bản nháp sửa và đọc lại dữ liệu sau thành công. Với `  Bản mới  `, tiêu đề thành `Bản mới`, vẫn ID `r4`, vẫn chưa xong; đọc lại ảnh chụp và xóa bản nháp sửa. Với ba dấu cách hoặc 121 ký tự, lõi trả `InvalidTitle`, kho vẫn giữ `Bản cũ`, giữ bản nháp sửa và hiện lỗi để sửa tiếp. Nếu ID đã mất thì trả `TaskNotFound`, không đổi tên việc khác. Quy trình này bảo toàn dữ liệu khi xác nhận thất bại và dùng lại cùng quy tắc cho CLI/GUI.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao model miền `Task` không đồng nghĩa với một model kế thừa `QAbstractItemModel`?
2. `NewType` và `Protocol` có tự ngăn tiêu đề rỗng hoặc bảo đảm kho an toàn đa luồng lúc chạy không?
3. Vì sao `can_add=True` chưa có nghĩa thao tác thêm chắc chắn thành công?
4. Điều gì có thể xảy ra nếu `StringVar.set()` trong `render()` làm callback luôn vẽ lại mà không so sánh giá trị?
5. Vì sao gọi một hàm dài qua `after()` vẫn có thể làm cửa sổ ngừng phản hồi?
6. Hai tiến trình CLI và GUI cùng dùng lớp `MemoryTaskStore` có tự nhìn thấy cùng dữ liệu không? Cần thêm quyết định gì khi muốn chia sẻ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `Task` diễn đạt dữ liệu và tính hợp lệ của công việc bằng Python thuần. Model kế thừa `QAbstractItemModel` phải tuân API Qt để trình bày dữ liệu, nên thuộc adapter; đồng nhất chúng sẽ kéo Qt vào lõi và cản trở dùng lại ở CLI.
2. Không. `NewType` hỗ trợ phân biệt kiểu cho công cụ kiểm tra; `Protocol` mô tả hợp đồng cấu trúc. Kiểm tra tiêu đề vẫn ở `Task`, còn giao dịch và đồng bộ khi truy cập đồng thời cần thiết kế riêng; chú thích kiểu không cung cấp các bảo đảm đó.
3. Cờ này chỉ phản ánh bản nháp có ký tự sau `strip()`. Chuỗi 121 ký tự vẫn làm nút bật nhưng service từ chối, vì UX hỗ trợ thao tác không thay thế quy tắc miền.
4. Có thể phát sinh vòng `render → event → render`, cập nhật dư hoặc xóa mất lỗi. Cờ `_rendering` chặn phản hồi trong lúc ghi widget; so sánh cũ/mới ở controller chặn cả sự kiện tương đương đến muộn.
5. `after()` chỉ lập lịch callback; khi callback dài chiếm luồng GUI, các sự kiện khác vẫn phải chờ. Tách công việc dài và chuyển kết quả về luồng GUI là quyết định kiến trúc khác, chưa được triển khai trong mẫu.
6. Không. Cùng lớp không có nghĩa cùng đối tượng kho hay cùng không gian bộ nhớ. Cần nơi lưu trữ chung, hợp đồng nhất quán, giao dịch và xử lý xung đột/lỗi; không được hứa có chia sẻ chỉ bằng cách nhập lại lớp service.

</details>

## Checklist nghiệm thu

- [ ] Đọc các import và xác nhận `core.py` không nhập Tkinter/PySide6, controller không nhận widget hay kiểu sự kiện Qt.
- [ ] Đối chiếu quy tắc tiêu đề: `strip()` trước khi tạo `Task`, độ dài hợp lệ 1–120 theo `len()`, lỗi không làm kho thêm việc.
- [ ] Lần theo các lệnh thêm/đổi trạng thái/xóa và xác nhận chúng đi qua service, không chỉ đổi chữ trong widget.
- [ ] Đối chiếu ID của hai việc trùng tiêu đề qua lọc/sắp xếp; lệnh Xóa vẫn nhắm đúng ID đã chọn.
- [ ] Với hàng bị ẩn sau đổi trạng thái, suy ra `selected_id=None` và `can_change=False`, không tự chọn hàng khác.
- [ ] Với thêm thất bại, xác nhận controller giữ bản nháp và đưa lỗi vào trạng thái; chỉ dọn bản nháp sau thành công.
- [ ] Kiểm tra `project()` chỉ suy ra dữ liệu hiển thị và không ghi kho; số đếm được tính từ tập nhìn thấy và ảnh chụp hiện tại.
- [ ] Lần theo một lần `render()` và sự kiện phản hồi cùng giá trị; cờ khi vẽ và kiểm tra không đổi phải ngắt được phản hồi thừa.
- [ ] Đọc điểm lắp ghép: một kho/service dùng suốt phiên, nối callback trước `start()`, chỉ một vòng lặp GUI tại biên.
- [ ] Ghi rõ kho chỉ trong bộ nhớ, không an toàn đa luồng theo mặc định và chưa có lưu bền/chia sẻ giữa tiến trình; các đầu ra trong bài chỉ là suy luận tĩnh.

## 10. Điểm chốt thiết kế

Cửa sổ là nơi người dùng biểu đạt ý định, không phải nơi sở hữu mọi quy tắc của ứng dụng. Lõi có kiểu bảo vệ nghiệp vụ; trạng thái mô tả điều người dùng đang nhìn và nhập; controller phối hợp hai phần; view chỉ chuyển sự kiện và vẽ kết quả.

Nếu có thể bỏ lớp Tkinter mà vẫn giải thích đầy đủ thao tác thêm, hoàn thành và xóa qua `TaskService`, đồng thời mô tả được lựa chọn và bộ lọc bằng `AppState`, thiết kế đã có ranh giới hữu ích. Khi chuyển sang PySide6, thứ cần thay là bộ chuyển đổi GUI và điểm lắp ghép, không phải viết lại nghiệp vụ quản lý công việc.

## Tài liệu tham khảo

- [Python 3.13: `typing`](https://docs.python.org/3.13/library/typing.html)
  Tra cứu `NewType`, `Protocol` và phạm vi của chú thích kiểu để thiết kế hợp đồng lõi/adapter.
- [Python 3.13: `dataclasses`](https://docs.python.org/3.13/library/dataclasses.html)
  Tra cứu `frozen=True`, `slots=True` và `replace()` khi tạo giá trị miền hoặc trạng thái thay thế.
- [Python 3.13: `ttk.Treeview`](https://docs.python.org/3.13/library/tkinter.ttk.html#treeview)
  Tra cứu ID hàng, lựa chọn và sự kiện dùng để nối view Tkinter với ý định có kiểu.
- [Python 3.13: Tkinter threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model)
  Tra cứu quan hệ giữa callback, vòng lặp sự kiện và công việc dài để không hiểu nhầm `after()` là tác vụ nền.
- [Qt for Python 6: Signals and Slots](https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html)
  Tra cứu cơ chế nối sự kiện của PySide6 khi thay adapter mà giữ nguyên lõi và controller.
- [Qt for Python 6: `QSignalBlocker`](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QSignalBlocker.html)
  Tra cứu phạm vi chặn và phục hồi signal của một `QObject` trong lúc cập nhật view.
