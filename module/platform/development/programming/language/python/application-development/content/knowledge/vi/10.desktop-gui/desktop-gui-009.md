# Kiểm thử callback, tác vụ nền và đóng cửa sổ bằng adapter giả, vòng lặp Tk có giới hạn hoặc pytest-qt

> **Trọng tâm bài học:** Kiểm thử callback, tác vụ nền và đóng cửa sổ bằng cách điều khiển thứ tự sự kiện, rồi xác nhận phần nối dây với Tk hoặc Qt. **Nguyên tắc cốt lõi:** Tách logic khỏi widget, chỉ cập nhật GUI trên luồng sở hữu nó và coi kết quả đến muộn sau đóng là một tình huống phải kiểm chứng chủ động.

## Mục tiêu học tập

- Phân biệt phạm vi chứng minh của test nghiệp vụ, controller, adapter GUI và adapter chạy nền.
- Dùng view giả và runner giả để kiểm tra thành công, lỗi, hủy, bấm lặp và kết quả cũ mà không dùng `sleep()`.
- Thiết kế hợp đồng `submit()`, `done()` và `cancel()` tránh callback inline, cập nhật sai luồng và chặn GUI.
- Viết test nối dây Tk bằng bộ bơm có thời hạn hoặc test Qt bằng `qtbot.waitUntil()` và `qtbot.waitSignal()`.
- Kiểm chứng thứ tự đóng, bỏ kết quả đến muộn và dọn timer, widget, worker kể cả khi assertion thất bại.
- Tổ chức nhóm test thuần Python và nhóm GUI trong CI, phân biệt thiếu môi trường với hành vi ứng dụng bị lỗi.

Một nút bấm tính đúng chưa đủ để kết luận ứng dụng desktop hoạt động đúng. Người dùng có thể bấm hai lần, đóng cửa sổ khi tác vụ chưa xong hoặc nhận lỗi sau khi widget đã bị hủy. Những lỗi này nằm ở sự phối hợp giữa callback, trạng thái ứng dụng và vòng lặp sự kiện, không chỉ ở hàm tính toán.

Trong ứng dụng Python, nên tách ba việc: kiểm thử quy tắc bằng adapter giả, kiểm thử nối dây với toolkit thật và kiểm thử adapter thực thi nền. Không dùng một bài kiểm thử có cửa sổ thật để thay thế cả ba. Phần lớn ca kiểm thử có thể chạy không cần màn hình; chỉ một nhóm nhỏ cần Tk hoặc Qt.

## Chọn đúng ranh giới kiểm thử

| Lớp | Điều cần chứng minh | Công cụ phù hợp |
|---|---|---|
| Hàm nghiệp vụ | Đầu vào hợp lệ, kết quả đúng, phản hồi yêu cầu hủy | `pytest`, đối tượng `threading.Event` |
| Controller | Chống chạy trùng, trạng thái bận, hiển thị lỗi, bỏ kết quả cũ | View giả và runner giả |
| Adapter GUI | Nút thật gọi đúng callback; trạng thái widget và sự kiện đóng đúng | Tk với vòng lặp có giới hạn hoặc `pytest-qt` |
| Adapter nền | Worker không chạm widget; chuyển kết quả về luồng GUI; hủy và dọn tài nguyên đúng | Hàng đợi hoặc signal, điểm đồng bộ và timeout |

Các bất biến quan trọng:

- Chỉ luồng GUI được sửa widget. Tk nhận kết quả qua một callback đã được chuyển về vòng lặp Tk; Qt nhận qua cơ chế signal/slot phù hợp với thread affinity.
- Một lần bấm hợp lệ tạo nhiều nhất một công việc khi ứng dụng đang rảnh.
- Thành công, thất bại và hủy là các kết quả khác nhau.
- Đóng cửa sổ đánh dấu controller đã đóng trước khi yêu cầu hủy. Kết quả đến muộn không được cập nhật giao diện.
- Yêu cầu hủy không đồng nghĩa worker đã dừng. Không chờ worker bằng một lệnh chặn vô hạn trong callback đóng cửa sổ.
- Mỗi bài kiểm thử sở hữu và dọn các timer, cửa sổ, thread hoặc executor mà nó tạo.

Ví dụ xuyên suốt là công cụ tính tổng bình phương từ 1 đến `n`, với `0 <= n <= 100000`. Phép tính này nhỏ để ví dụ dễ đọc; trong ứng dụng thật, nó có thể được thay bằng nhập dữ liệu, gọi API hoặc truy vấn cơ sở dữ liệu. Các tác vụ có I/O phải có timeout riêng, ngoài cơ chế hủy hợp tác.

## Sản phẩm mẫu: bộ kiểm thử vòng đời công cụ tính tổng bình phương

**Kịch bản đầu-cuối.** Người dùng nhập `3`, bấm “Tính” hai lần trước khi công việc xong và chỉ một job được tạo. Nút chuyển sang bận; khi runner giao `Outcome(value="14")`, nhãn hiện `14` và nút hoạt động lại. Một lượt khác đóng cửa sổ khi đang bận phải gửi yêu cầu hủy đúng một lần, rồi bỏ cả kết quả lẫn lỗi đến muộn. Đầu vào ngoài `0..100000` hoặc không phải số nguyên chỉ báo lỗi, không tạo job.

**Sản phẩm đầu ra.** Lưu các khối mã theo tên tệp trong chú thích: `app_core.py`, `fakes.py` và các tệp `tests/test_controller.py` tạo thành bộ kiểm thử thuần Python hoàn chỉnh; `tk_view.py`/`tests/test_tk_view.py` hoặc `qt_view.py`/`tests/test_qt_view.py` bổ sung lớp nối dây thật theo toolkit được chọn. Nhóm mã và lệnh chạy bên dưới đủ để tái hiện luồng nhập → gọi callback → nhận kết quả → đóng và kiểm tra hậu điều kiện. Các test dùng fake không được quảng bá là đã kiểm tra adapter nền thật.

Ba quyết định thiết kế cần giữ khi mở rộng sản phẩm:

1. **Tách controller qua protocol:** view và runner thay thế được nên test logic không cần display hoặc thread thật; lỗi nghiệp vụ được tách khỏi lỗi cấu hình toolkit.
2. **Giao kết quả có kiểm soát:** fake lưu `done` để test chủ động giao thành công, lỗi hoặc hủy. Không tự loại kết quả muộn trong fake, vì như vậy sẽ che mất lỗi vòng đời của controller.
3. **Bảo vệ bằng hai cơ chế:** `generation` nhận diện lượt công việc, còn `closing` chặn mọi cập nhật sau đóng. Yêu cầu hủy là tối ưu tài nguyên, không phải bằng chứng kết quả cũ sẽ không bao giờ tới.

**Nhánh biên/ngoại lệ.** `n=0` hợp lệ và cho chuỗi `"0"`; lỗi khởi động runner phải trả giao diện về rảnh. Đóng khi chưa có job không được gọi hủy; đóng khi có job phải đặt `closing` trước `cancel()`, kể cả nếu `cancel()` giao callback ngay. Các test và bài thực hành bên dưới quan sát riêng những hậu điều kiện này thay vì chỉ kiểm tra “không raise”.

### Tách callback khỏi widget và cơ chế chạy nền

Đoạn mã dưới đây dành cho Python 3.10 trở lên. Có thể đặt phần mã ứng dụng minh họa trong `app_core.py`. Đây là các tên tệp để tổ chức ví dụ, không phải yêu cầu dùng một cấu trúc dự án cố định.

```python
# app_core.py
from dataclasses import dataclass
from threading import Event
from typing import Callable, Protocol


class JobCancelled(Exception):
    pass


@dataclass(frozen=True)
class Outcome:
    # Adapter chỉ tạo một trong ba dạng:
    # value != None, error != None, hoặc cancelled == True.
    value: str | None = None
    error: str | None = None
    cancelled: bool = False


Work = Callable[[Event], str]
Done = Callable[[Outcome], None]


class JobHandle(Protocol):
    def cancel(self) -> None:
        raise NotImplementedError


class Runner(Protocol):
    def submit(self, work: Work, done: Done) -> JobHandle:
        """Trả ngay; done được chuyển về luồng GUI, không gọi inline."""
        raise NotImplementedError


class View(Protocol):
    def set_busy(self, busy: bool) -> None:
        raise NotImplementedError
    def show_result(self, text: str) -> None:
        raise NotImplementedError
    def show_error(self, text: str) -> None:
        raise NotImplementedError


def calculate(n: int, cancelled: Event) -> str:
    if cancelled.is_set():
        raise JobCancelled()
    total = 0
    for i in range(1, n + 1):
        if i % 512 == 0 and cancelled.is_set():
            raise JobCancelled()
        total += i * i
    if cancelled.is_set():
        raise JobCancelled()
    return str(total)


class Controller:
    def __init__(self, view: View, runner: Runner):
        self.view = view
        self.runner = runner
        self.busy = False
        self.closing = False
        self.generation = 0
        self.handle: JobHandle | None = None

    def on_start(self, raw: str) -> None:
        if self.closing or self.busy:
            return
        try:
            n = int(raw)
            if not 0 <= n <= 100_000:
                raise ValueError()
        except ValueError:
            self.view.show_error("Nhập số nguyên từ 0 đến 100000")
            return

        self.generation += 1
        token = self.generation
        self.busy = True
        self.view.set_busy(True)
        try:
            self.handle = self.runner.submit(
                lambda cancelled: calculate(n, cancelled),
                lambda outcome: self._on_done(token, outcome),
            )
        except Exception as exc:
            # Lỗi khởi động runner, khác với lỗi khi worker đang chạy.
            self.handle = None
            self.busy = False
            self.view.set_busy(False)
            self.view.show_error(str(exc) or type(exc).__name__)

    def _on_done(self, token: int, outcome: Outcome) -> None:
        if self.closing or not self.busy or token != self.generation:
            return
        self.handle = None
        self.busy = False
        self.view.set_busy(False)
        if outcome.cancelled:
            return
        if outcome.error is not None:
            self.view.show_error(outcome.error)
        else:
            self.view.show_result(outcome.value or "")

    def on_close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.generation += 1
        handle, self.handle = self.handle, None
        self.busy = False
        if handle is not None:
            handle.cancel()
```

Hợp đồng của `Runner` là một phần của thiết kế, không phải chi tiết phụ:

1. `submit()` không chờ hoàn thành công việc.
2. `done()` chạy trên luồng sở hữu GUI và chỉ được giao sau khi `submit()` trả về. Nếu adapter dùng một API có thể gọi callback ngay khi công việc đã xong, nó phải đưa callback vào hàng đợi trước khi giao cho controller.
3. `cancel()` nhanh, không chặn và an toàn khi công việc vừa hoàn thành. Nó chỉ gửi yêu cầu hủy.
4. Nếu `submit()` ném lỗi, adapter không được để lại một công việc vẫn tiếp tục giao kết quả cho lần gọi đó.
5. Adapter chuyển ngoại lệ của worker thành `Outcome(error="Mô tả lỗi")`, chuyển `JobCancelled` thành `Outcome(cancelled=True)` và không tạo một `Outcome` mâu thuẫn.

Điều kiện về callback không gọi inline tránh lỗi gán một handle cũ vào controller sau khi callback hoàn tất đã xóa handle. Không mặc định mọi executor hay thư viện đều có hợp đồng này.

`on_close()` chỉ xử lý vòng đời nghiệp vụ và yêu cầu hủy. Adapter GUI chịu trách nhiệm hủy cửa sổ. Cách chia này đặc biệt hữu ích với `QWidget.closeEvent()`: controller không gọi ngược `close()` trong lúc toolkit đang xử lý chính sự kiện đóng.

`generation` ngăn kết quả từ công việc trước ghi đè công việc sau. Cờ `closing` ngăn mọi cập nhật sau khi đóng. Hai điều kiện phục vụ hai tình huống khác nhau; chỉ kiểm tra `busy` là chưa đủ.

## Adapter giả cho phép chủ động thứ tự sự kiện

Không dùng thread thật trong bài kiểm thử controller. Runner giả giữ công việc lại; bài kiểm thử quyết định lúc nào kết quả được giao, kể cả sau khi đã hủy hoặc đóng cửa sổ.

```python
# fakes.py
from dataclasses import dataclass, field
from threading import Event

from app_core import Done, Outcome, Work


@dataclass
class FakeHandle:
    cancelled: Event = field(default_factory=Event)
    cancel_calls: int = 0

    def cancel(self) -> None:
        self.cancel_calls += 1
        self.cancelled.set()


@dataclass
class FakeJob:
    work: Work
    done: Done
    handle: FakeHandle


class FakeRunner:
    def __init__(self):
        self.jobs: list[FakeJob] = []

    def submit(self, work: Work, done: Done) -> FakeHandle:
        handle = FakeHandle()
        self.jobs.append(FakeJob(work, done, handle))
        return handle

    def complete(self, index: int, outcome: Outcome) -> None:
        # Gọi có chủ đích từ luồng kiểm thử, tương đương luồng GUI.
        # Không tự chặn kết quả đến muộn: controller phải tự bảo vệ.
        self.jobs[index].done(outcome)


class FakeView:
    def __init__(self):
        self.busy_history: list[bool] = []
        self.results: list[str] = []
        self.errors: list[str] = []

    def set_busy(self, busy: bool) -> None:
        self.busy_history.append(busy)

    def show_result(self, text: str) -> None:
        self.results.append(text)

    def show_error(self, text: str) -> None:
        self.errors.append(text)
```

Một fake tốt mô phỏng hợp đồng công khai, không sao chép cả phần thực thi. Nếu `FakeRunner.complete()` âm thầm bỏ kết quả sau hủy, bài kiểm thử không còn chứng minh được controller chịu được kết quả đến muộn.

### Kiểm thử callback thành công, dữ liệu sai và thao tác lặp

```python
# tests/test_controller.py
from threading import Event

import pytest

from app_core import Controller, JobCancelled, Outcome, calculate
from fakes import FakeRunner, FakeView


@pytest.fixture
def rig():
    view = FakeView()
    runner = FakeRunner()
    controller = Controller(view, runner)
    return controller, view, runner


def test_start_and_success(rig):
    controller, view, runner = rig
    controller.on_start("3")

    assert controller.busy
    assert view.busy_history == [True]
    assert len(runner.jobs) == 1
    # Kiểm tra công việc được tạo với đúng dữ liệu, không chỉ kết quả giả.
    assert runner.jobs[0].work(Event()) == "14"

    runner.complete(0, Outcome(value="14"))

    assert not controller.busy
    assert controller.handle is None
    assert view.busy_history == [True, False]
    assert view.results == ["14"]
    assert view.errors == []


@pytest.mark.parametrize("raw", ["", "3.5", "abc", "-1", "100001"])
def test_invalid_input_does_not_submit(rig, raw):
    controller, view, runner = rig
    controller.on_start(raw)
    assert runner.jobs == []
    assert view.busy_history == []
    assert view.errors == ["Nhập số nguyên từ 0 đến 100000"]


def test_second_click_while_busy_is_ignored(rig):
    controller, view, runner = rig
    controller.on_start("3")
    controller.on_start("4")
    assert len(runner.jobs) == 1
    assert view.busy_history == [True]


def test_worker_failure_restores_idle_state(rig):
    controller, view, runner = rig
    controller.on_start("3")
    runner.complete(0, Outcome(error="Không đọc được dữ liệu"))
    assert not controller.busy
    assert view.busy_history == [True, False]
    assert view.results == []
    assert view.errors == ["Không đọc được dữ liệu"]


def test_cancellation_is_not_displayed_as_failure(rig):
    controller, view, runner = rig
    controller.on_start("3")
    runner.complete(0, Outcome(cancelled=True))
    assert not controller.busy
    assert view.busy_history == [True, False]
    assert view.errors == []
    assert view.results == []


def test_calculate_honours_preexisting_cancellation():
    cancelled = Event()
    cancelled.set()
    with pytest.raises(JobCancelled):
        calculate(3, cancelled)
```

Ca cuối kiểm tra hàm nghiệp vụ nhận yêu cầu hủy. Nó chưa chứng minh adapter nền thật gọi hàm đó trên thread khác hoặc chuyển ngoại lệ đúng cách. Không gộp các kết luận này.

### Kiểm thử đóng cửa sổ và kết quả đến muộn

```python
# Tiếp trong tests/test_controller.py

def test_close_is_idempotent_and_ignores_late_result(rig):
    controller, view, runner = rig
    controller.on_start("3")
    job = runner.jobs[0]

    controller.on_close()
    controller.on_close()
    runner.complete(0, Outcome(value="14"))
    runner.complete(0, Outcome(error="Lỗi đến muộn"))
    controller.on_start("4")

    assert controller.closing
    assert job.handle.cancelled.is_set()
    assert job.handle.cancel_calls == 1
    assert len(runner.jobs) == 1
    assert view.results == []
    assert view.errors == []
    # Không ghi vào view nữa, kể cả set_busy(False), sau khi đã đóng.
    assert view.busy_history == [True]


def test_old_completion_cannot_finish_new_job(rig):
    controller, view, runner = rig
    controller.on_start("3")
    runner.complete(0, Outcome(value="14"))
    controller.on_start("4")

    # Mô phỏng sự kiện cũ bị giao lại khi công việc mới đang chạy.
    runner.complete(0, Outcome(value="KẾT QUẢ CŨ"))
    assert controller.busy
    assert view.results == ["14"]

    runner.complete(1, Outcome(value="30"))
    assert not controller.busy
    assert view.results == ["14", "30"]


def test_submit_failure_restores_idle_state():
    class BrokenRunner:
        def submit(self, work, done):
            raise RuntimeError("Không khởi động được worker")

    view = FakeView()
    controller = Controller(view, BrokenRunner())
    controller.on_start("3")

    assert not controller.busy
    assert controller.handle is None
    assert view.busy_history == [True, False]
    assert view.errors == ["Không khởi động được worker"]
```

Các ca này không dùng `sleep()`, nên không phụ thuộc máy chạy nhanh hay chậm. Chủ động đảo thứ tự sự kiện thường phát hiện lỗi vòng đời tốt hơn lặp một bài kiểm thử đa luồng hàng trăm lần để hy vọng gặp race condition.

Một bài kiểm thử bổ sung đơn giản là đóng khi chưa chạy tác vụ: `on_close()` phải không phát sinh lỗi, không tạo job và các lần `on_start()` sau đó đều bị bỏ qua.

## Với Tk: kiểm thử nối dây bằng vòng lặp có giới hạn

Không gọi `mainloop()` không giới hạn trong bài kiểm thử. Một fixture tạo root riêng cho từng ca, còn hàm hỗ trợ bơm sự kiện chỉ chạy đến khi đạt điều kiện hoặc hết thời gian.

Ví dụ view sau dùng runner được truyền vào. Khi kiểm thử, truyền `FakeRunner`; khi chạy ứng dụng, truyền adapter nền thật đáp ứng hợp đồng ở trên.

```python
# tk_view.py
import tkinter as tk
from tkinter import ttk

from app_core import Controller


class TkView:
    def __init__(self, root, runner):
        self.root = root
        self.destroyed = False
        self.status = tk.StringVar(master=root, value="Sẵn sàng")
        self.entry = ttk.Entry(root)
        self.entry.pack()
        self.controller = Controller(self, runner)
        self.button = ttk.Button(
            root,
            text="Tính",
            command=lambda: self.controller.on_start(self.entry.get()),
        )
        self.button.pack()
        ttk.Label(root, textvariable=self.status).pack()
        root.protocol("WM_DELETE_WINDOW", self.request_close)

    def set_busy(self, busy):
        self.button.state(["disabled"] if busy else ["!disabled"])

    def show_result(self, text):
        self.status.set(text)

    def show_error(self, text):
        self.status.set("Lỗi: " + text)

    def request_close(self):
        if self.destroyed:
            return
        self.controller.on_close()
        # Nếu có bộ bơm hàng đợi bằng after(), dừng/hủy nó tại đây,
        # trước khi destroy(). Ví dụ FakeRunner không tạo timer đó.
        self.destroyed = True
        self.root.destroy()
```

```python
# tests/test_tk_view.py
import os
import time
import tkinter as tk

import pytest

from app_core import Outcome
from fakes import FakeRunner
from tk_view import TkView


def pump_until(root, predicate, timeout=1.0):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError("Tk không đạt trạng thái mong đợi trong hạn")
        root.update()


@pytest.fixture
def tk_root():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        if os.environ.get("GUI_TESTS_REQUIRED") == "1":
            pytest.fail(f"Không tạo được Tk root: {exc}")
        pytest.skip(f"Môi trường hiện tại không tạo được Tk root: {exc}")
    root.withdraw()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        # Ca đóng cửa sổ có thể đã hủy root hợp lệ trước teardown.
        pass


def test_tk_button_and_queued_completion(tk_root):
    runner = FakeRunner()
    view = TkView(tk_root, runner)
    view.entry.insert(0, "3")

    view.button.invoke()
    assert len(runner.jobs) == 1
    assert view.button.instate(["disabled"])

    tk_root.after(0, lambda: runner.complete(0, Outcome(value="14")))
    pump_until(tk_root, lambda: view.status.get() == "14")

    assert view.button.instate(["!disabled"])
    assert not view.controller.busy


def test_tk_close_cancels_and_late_result_does_not_touch_widgets(tk_root):
    class GuardedTkView(TkView):
        def set_busy(self, busy):
            assert not self.destroyed, "Cập nhật view sau khi đóng"
            super().set_busy(busy)

        def show_result(self, text):
            assert not self.destroyed, "Cập nhật view sau khi đóng"
            super().show_result(text)

        def show_error(self, text):
            assert not self.destroyed, "Cập nhật view sau khi đóng"
            super().show_error(text)

    runner = FakeRunner()
    view = GuardedTkView(tk_root, runner)
    view.entry.insert(0, "3")
    view.button.invoke()

    # Gọi đúng Python handler đã đăng ký cho WM_DELETE_WINDOW.
    view.request_close()
    assert view.destroyed
    assert view.controller.closing
    assert runner.jobs[0].handle.cancelled.is_set()

    # Guard phát hiện mọi cập nhật view sau đóng, không phụ thuộc Tcl.
    runner.complete(0, Outcome(value="14"))
    runner.complete(0, Outcome(error="Lỗi đến muộn"))
    assert not view.controller.busy
```

Ở ca thành công, `button.invoke()` kiểm tra đường nối từ lệnh của nút đến controller. `after(0, callback)` đưa việc giao kết quả qua vòng lặp Tk; nó không tạo worker thread. Ca này chứng minh kết nối GUI, không chứng minh adapter nền thật an toàn đa luồng.

`withdraw()` giúp không bật cửa sổ trên máy phát triển nhưng không biến Tk thành toolkit không cần màn hình. Môi trường Linux không có display thường cần display ảo, chẳng hạn Xvfb. Nếu Python thiếu `tkinter` hoặc thư viện Tcl/Tk, cần cài thành phần tương ứng của bản phân phối trước khi chạy nhóm này.

### Giới hạn của bộ bơm Tk

`time.monotonic()` phù hợp để tính thời hạn vì không phụ thuộc việc chỉnh đồng hồ hệ thống. Tuy nhiên, timeout trên chỉ được kiểm tra giữa những lần `root.update()`. Nó không ngắt được một callback treo hoặc một chuỗi callback liên tục khiến `update()` chưa trả về. Vì vậy:

- Callback ứng dụng phải ngắn, không chạy I/O chặn hay vòng lặp vô hạn.
- Không dùng vòng tự lên lịch `after(0, callback)` vô hạn trong đối tượng đang kiểm thử. Dùng chu kỳ hữu hạn và cơ chế dừng rõ ràng.
- Giới hạn thời gian cả tiến trình kiểm thử trong CI để bắt lỗi event loop bị khóa. Đây là lớp bảo vệ bổ sung, không thay cho timeout theo điều kiện.
- Bộ bơm này chỉ dành cho test; không gọi `update()` lồng trong callback sản phẩm để làm giao diện “có vẻ không bị đơ”. Việc đó dễ tạo re-entrancy ngoài dự kiến.

Nếu cần kiểm tra lỗi phát sinh trong callback Tk, có thể thay `root.report_callback_exception` bằng hàm thu `(loại lỗi, lỗi, traceback)` vào danh sách, rồi assert danh sách rỗng sau khi bơm sự kiện. Tk có thể báo lỗi callback thay vì ném lỗi trực tiếp tới dòng `root.update()`, nên chỉ kiểm tra “test không raise” là chưa đủ. Với ca đóng ở trên, fake giao kết quả trực tiếp sau khi hủy, còn guard phát hiện lời gọi view trái phép ngay ở `complete()`. Không dựa vào giả định `StringVar.set()` chắc chắn lỗi sau `root.destroy()`: biến Tcl có thể vẫn tồn tại trong interpreter dù các widget đã bị hủy.

## Kiểm thử adapter nền mà không dựa vào thời gian ngủ

Một mẫu chuyển kết quả cho Tk là:

```mermaid
flowchart TD
    A["GUI: submit và lưu handle"] --> B["Worker: tính toán hoặc I/O"]
    B --> C["Worker: ghi Outcome vào queue"]
    C --> D["GUI: bộ bơm after đọc hữu hạn phần tử"]
    D --> E{"Controller đã closing?"}
    E -->|Không| F["Kiểm tra generation rồi cập nhật view"]
    E -->|Có| G["Bỏ kết quả, không chạm widget"]
    H["GUI nhận yêu cầu đóng"] --> I["Đặt closing, tăng generation"]
    I --> J["Gửi yêu cầu hủy, không chờ worker"]
    J --> K["Hủy timer rồi hủy cửa sổ"]
    I -.-> E
```

Sơ đồ mô tả quyền sở hữu thao tác, không phải lời hứa worker sẽ hoàn tất trước khi cửa sổ bị hủy. Sau khi dừng bộ bơm, runner cần bỏ kết quả đang chờ hoặc giải phóng hàng đợi khi dọn tài nguyên; không gọi `done` qua widget đã mất.

Worker không được gọi `widget.configure()`, `StringVar.set()` hoặc tự gọi `root.after()` để né ranh giới thread. Dùng một bộ bơm hàng đợi đã được tạo và quản lý trên luồng GUI. Trong Qt, một slot của `QObject` sống trên luồng GUI có thể nhận signal từ worker bằng kết nối queued phù hợp; không mặc định một Python callback bất kỳ đã có thread affinity đúng.

Với adapter thật, thêm những kiểm thử hợp đồng sau:

| Kịch bản | Cách kiểm soát | Điều phải quan sát |
|---|---|---|
| Worker chưa được cho phép xong | Dùng `Event` làm cổng | `submit()` đã trả, GUI vẫn xử lý được callback khác |
| Worker thành công | Mở cổng rồi bơm vòng lặp | `done()` nhận đúng giá trị trên luồng GUI |
| Worker ném lỗi | Hàm công việc ném ngoại lệ biết trước | Nhận `Outcome.error`, không kẹt trạng thái bận |
| Yêu cầu hủy | Đặt cờ hủy và mở cổng trong teardown | Worker thoát hợp tác; hủy không được hiển thị như lỗi |
| Đóng khi có kết quả đang chờ | Giữ kết quả ở queue hoặc signal queued | Không cập nhật widget sau khi đóng |
| Dọn tài nguyên | Theo dõi handle/timer/thread do test tạo | Không còn timer chủ động hoặc worker chưa dừng ngoài dự kiến |

Dưới đây là một bài kiểm thử nhỏ cho chính hàm công việc trên thread thật. Nó minh họa điểm đồng bộ, chưa thay thế bộ kiểm thử adapter GUI:

```python
# tests/test_background_work.py
from queue import Queue
from threading import Event, Thread, get_ident

from app_core import calculate


def test_work_can_run_off_ui_thread():
    owner_id = get_ident()
    ready = Event()
    release = Event()
    cancelled = Event()
    inbox = Queue()

    def target():
        worker_id = get_ident()
        ready.set()
        if not release.wait(timeout=2.0):
            inbox.put((worker_id, "TIMEOUT"))
            return
        inbox.put((worker_id, calculate(3, cancelled)))

    thread = Thread(target=target)
    thread.start()
    try:
        assert ready.wait(timeout=1.0), "Worker chưa khởi động"
        release.set()
        worker_id, value = inbox.get(timeout=2.0)
        assert worker_id != owner_id
        assert value == "14"
    finally:
        # Giải phóng cổng dù assert phía trên thất bại.
        release.set()
        thread.join(timeout=3.0)
        assert not thread.is_alive(), "Worker không dừng trong hạn"
```

Đây là kiểm thử không có event loop, nên `Event.wait()` và `Queue.get()` có timeout không làm treo GUI. Không chép các lời chờ này vào callback của Tk/Qt. Khi kiểm thử tích hợp GUI, vòng lặp phải tiếp tục chạy trong lúc chờ điều kiện.

Đối với công việc thật, luôn dọn kết nối cơ sở dữ liệu, file và client mạng trong `finally` hoặc context manager ở đúng worker sở hữu tài nguyên đó. `Future.cancel()` thường chỉ hủy được công việc chưa bắt đầu; nó không giết thread đang chạy. Cờ hủy chỉ có tác dụng khi công việc kiểm tra nó hoặc I/O có thể kết thúc trong hạn. Không dùng thread daemon như bằng chứng đã shutdown sạch.

## Với Qt: chờ điều kiện và signal bằng pytest-qt

Có thể chọn PySide6 cùng `pytest-qt`. Ví dụ dưới đây chỉ dùng PySide6; không trộn nhiều binding Qt trong cùng một tiến trình kiểm thử. `qtbot` quản lý widget và cung cấp các phép chờ có timeout, đồng thời cho vòng lặp Qt tiếp tục xử lý sự kiện.

```python
# qt_view.py
from PySide6.QtWidgets import (
    QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from app_core import Controller


class QtView(QWidget):
    def __init__(self, runner):
        super().__init__()
        self.entry = QLineEdit(self)
        self.button = QPushButton("Tính", self)
        self.status = QLabel("Sẵn sàng", self)
        layout = QVBoxLayout(self)
        layout.addWidget(self.entry)
        layout.addWidget(self.button)
        layout.addWidget(self.status)
        self.controller = Controller(self, runner)
        self.button.clicked.connect(
            lambda checked=False: self.controller.on_start(self.entry.text())
        )

    def set_busy(self, busy):
        self.button.setEnabled(not busy)

    def show_result(self, text):
        self.status.setText(text)

    def show_error(self, text):
        self.status.setText("Lỗi: " + text)

    def closeEvent(self, event):
        self.controller.on_close()
        event.accept()
```

```python
# tests/test_qt_view.py
from PySide6.QtCore import QObject, QTimer, Qt, Signal

from app_core import Outcome
from fakes import FakeRunner
from qt_view import QtView


def test_qt_click_and_completion(qtbot):
    runner = FakeRunner()
    view = QtView(runner)
    qtbot.addWidget(view)
    view.show()
    view.entry.setText("3")

    qtbot.mouseClick(view.button, Qt.MouseButton.LeftButton)
    assert len(runner.jobs) == 1
    assert not view.button.isEnabled()

    QTimer.singleShot(0, lambda: runner.complete(0, Outcome(value="14")))
    qtbot.waitUntil(lambda: view.status.text() == "14", timeout=1000)

    assert view.button.isEnabled()
    assert not view.controller.busy


def test_qt_close_cancels_running_job(qtbot):
    runner = FakeRunner()
    view = QtView(runner)
    qtbot.addWidget(view)
    view.show()
    view.entry.setText("3")
    qtbot.mouseClick(view.button, Qt.MouseButton.LeftButton)

    view.close()

    assert not view.isVisible()
    assert view.controller.closing
    assert runner.jobs[0].handle.cancelled.is_set()
    before = view.status.text()
    runner.complete(0, Outcome(value="14"))
    assert view.status.text() == before


def test_wait_signal_is_registered_before_emission(qtbot):
    class Probe(QObject):
        delivered = Signal(str)

    probe = Probe()
    with qtbot.waitSignal(probe.delivered, timeout=1000) as blocker:
        QTimer.singleShot(0, lambda: probe.delivered.emit("14"))

    assert blocker.args == ["14"]
```

`waitSignal()` phải được đăng ký trước hành động có thể phát signal. Viết `start(); waitSignal(signal)` có thể bỏ lỡ signal phát rất nhanh, làm test thỉnh thoảng timeout. Với nhiều signal hoàn tất, lỗi và hủy, chọn đúng signal cho từng nhánh và kiểm tra cả dữ liệu nhận được.

`waitUntil()` phù hợp khi hợp đồng quan sát được là trạng thái widget. Hàm điều kiện phải đọc nhanh và không có tác dụng phụ; đừng khởi động công việc hoặc sửa widget từ trong predicate. `waitSignal()` phù hợp khi signal là giao diện công khai cần kiểm tra. Chờ signal báo “đã xong” không tự động chứng minh widget đã cập nhật nếu cập nhật đó còn nằm trong một sự kiện queued khác; khi cần, kiểm tra thêm trạng thái bằng `waitUntil()`.

Hai ca view trên dùng `FakeRunner` và `QTimer`, không tạo `QThread`. Chúng kiểm tra đường click, callback hoàn tất và đóng cửa sổ. Adapter `QThread` thật vẫn cần bộ kiểm thử riêng để chứng minh:

- Công việc chạy trên thread dự định; slot nhận kết quả chạy trên luồng GUI.
- `QObject` worker có thread affinity phù hợp, signal được nối trước khi `thread.start()`.
- Yêu cầu hủy được quan sát bởi công việc, không chỉ bởi đối tượng controller.
- Worker kết thúc, thread thoát và các đối tượng Qt được xóa đúng vòng đời; không xuất hiện thông báo kiểu `QThread: Destroyed while thread is still running`.

Không gọi `QThread.terminate()` để làm test “xanh”. Với worker không hợp tác hoặc mã native có thể treo, kiểm thử trong tiến trình riêng và đặt giới hạn thời gian bên ngoài thay vì cố hủy cưỡng bức thread trong cùng tiến trình.

### Đóng cửa sổ không nhất thiết là xóa đối tượng Qt

Trong ví dụ, `view.close()` làm widget không còn hiển thị và gọi `closeEvent()`, nhưng không bật `WA_DeleteOnClose`. Vì vậy bài kiểm thử còn đọc được nhãn sau khi đóng. Nếu ứng dụng bật `WA_DeleteOnClose` hoặc gọi `deleteLater()`:

- Không truy cập widget sau khi C++ object đã bị xóa.
- Đăng ký chờ signal `destroyed` trước thao tác xóa, nếu hợp đồng cần chứng minh đối tượng đã được hủy.
- Dùng spy hoặc adapter ghi nhận các lần cập nhật trước thời điểm xóa; kiểm tra controller không gọi thêm view sau thời điểm đóng.
- Không dùng một đối tượng widget đã xóa làm predicate cho `waitUntil()`.

Tương tự, với Tk, `root.destroy()` hủy các widget nhưng không đồng nghĩa mọi đối tượng Tcl/Python lập tức biến mất. Không dùng khả năng đọc `StringVar` sau đó làm bằng chứng cửa sổ còn hoạt động, và không gọi API widget sau khi interpreter thực sự đã bị hủy. Ghi nhận trạng thái vòng đời trong đối tượng Python và dùng guard để kiểm tra ranh giới không cập nhật view sau đóng.

## Tổ chức nhóm kiểm thử và chạy trong CI

Có thể chạy nhóm thuần Python trước, sau đó hai nhóm toolkit riêng. Những lệnh sau là ví dụ cho môi trường ảo của dự án:

```bash
python -m pip install pytest
python -m pytest tests/test_controller.py tests/test_background_work.py

# Nhóm Qt, nếu dự án chọn PySide6:
python -m pip install pytest-qt PySide6
PYTEST_QT_API=pyside6 QT_QPA_PLATFORM=offscreen \
  python -m pytest tests/test_qt_view.py

# Nhóm Tk, trên môi trường đã có Tcl/Tk và Xvfb:
GUI_TESTS_REQUIRED=1 xvfb-run -a python -m pytest tests/test_tk_view.py
```

Cú pháp gán biến môi trường trên dành cho shell kiểu POSIX; trên hệ điều hành khác, đặt các biến bằng cơ chế tương ứng trước khi chạy pytest. `QT_QPA_PLATFORM=offscreen` phải được đặt trước khi tạo `QApplication`. Một bài kiểm thử không màn hình không kiểm tra đầy đủ tích hợp với window manager, tiêu điểm, DPI, nhập liệu hay bố cục thực tế. Giữ một nhóm smoke test nhỏ trên nền tảng phát hành để kiểm tra những việc đó.

Không tạo `QApplication` mới ở mỗi test; để fixture của `pytest-qt` quản lý ứng dụng. `qtbot.addWidget()` giúp dọn widget, nhưng không thay bạn dọn worker, file hoặc executor tự tạo. Với Tk, phải hủy root trong teardown kể cả khi assert thất bại. Khi dùng timer định kỳ, lưu mã timer hoặc đối tượng timer, dừng nó trước khi phá hủy đối tượng đích.

Trên máy phát triển, skip có lý do rõ ràng có thể chấp nhận nếu thiếu display. Trong job CI chuyên chạy GUI, thiếu display là lỗi cấu hình, không phải lý do âm thầm bỏ qua toàn bộ test. Cờ `GUI_TESTS_REQUIRED=1` trong fixture Tk thể hiện sự phân biệt đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thỉnh thoảng timeout dù tác vụ rất nhanh | Đăng ký chờ sau khi signal đã phát nên test bỏ lỡ sự kiện cần quan sát | Đặt hành động trong context `waitSignal` trước lúc phát signal |
| Chạy riêng thì đạt, chạy cả suite thì lỗi | Root, timer, thread hoặc trạng thái dùng chung còn sót làm ca sau nhận sự kiện của ca trước | Tạo fixture sở hữu rõ tài nguyên và dọn trong `finally`, kể cả khi assert thất bại |
| GUI bị đơ khi đóng | `join()`, `result()` hoặc I/O chặn ở luồng GUI khiến vòng lặp không xử lý được sự kiện | Gửi yêu cầu hủy nhanh; theo dõi kết thúc theo sự kiện, không chờ đồng bộ trong callback đóng |
| Test đạt nhưng thực tế cập nhật widget từ worker | Fake gọi trên main thread che mất lỗi adapter thật; sản phẩm có thể lỗi ngẫu nhiên do sai luồng | Thêm test hợp đồng adapter, ghi nhận và so sánh thread ID của worker, `done` và luồng GUI |
| Lỗi widget đã bị hủy | Callback hoặc timer còn chạy sau đóng, giữ tham chiếu tới đối tượng không còn hợp lệ | Đánh dấu closing trước khi hủy; dừng timer; dùng guard kiểm tra kết quả muộn không gọi view |
| Tăng `sleep()` vẫn không ổn định | Đang đo tốc độ thay vì trạng thái; máy CI chậm hoặc nhanh khác làm test trượt giả | Thay thời gian ngủ bằng predicate/signal có timeout và thông báo điều kiện chưa đạt |

Ưu tiên assertion về hành vi người dùng và hợp đồng: một công việc được tạo, nút bị khóa, lỗi được hiển thị, kết quả muộn không thay đổi giao diện. Không buộc test khớp từng phương thức nội bộ nếu thứ tự đó không phải yêu cầu. Ngoại lệ đáng kiểm tra chặt là thứ tự an toàn vòng đời, chẳng hạn đánh dấu đóng trước khi yêu cầu hủy.

Để kiểm tra riêng thứ tự này, có thể viết handle giả mà `cancel()` giao ngay một kết quả đang chờ. Controller vẫn phải bỏ qua kết quả đó vì `closing` đã được đặt trước lời gọi `cancel()`. Đây là cách mô phỏng re-entrancy có chủ đích, không cần tạo race ngẫu nhiên.

## Bài thực hành

1. **Cơ bản: đóng không có việc và đóng sau thành công.** Dùng `Controller`, `FakeView` và `FakeRunner`. Ca A tạo controller rồi gọi `on_close()` hai lần và `on_start("3")`. Ca B gọi `on_start("3")`, giao `Outcome(value="14")`, đóng hai lần rồi giao lại kết quả cũ. Đầu ra: hai test khẳng định số job, số lần hủy, `closing` và lịch sử view chính xác; không dùng thread hoặc `sleep()`.
2. **Xử lý biên: hủy nhưng giữ cửa sổ mở.** Với công việc `n=3`, thêm `on_cancel()` theo chính sách **đợi worker xác nhận**: gửi hủy một lần, giữ `busy=True` và chặn job mới đến khi có kết quả hoàn tất. Nếu người dùng đã yêu cầu hủy, bỏ cả thành công/lỗi đến muộn và trở về rảnh; không đóng cửa sổ. Đầu ra: phần mở rộng controller cùng test cho bấm hủy lặp, hủy lúc rảnh, kết quả muộn và khả năng chạy job `n=4` sau xác nhận.
3. **Tích hợp: adapter nền thật và đóng giữa chừng.** Chọn queue/Tk hoặc worker/signal Qt, giữ nguyên hợp đồng runner. Worker báo `ready` rồi đợi `release` bằng `Event` có timeout, sau đó kiểm tra cờ hủy. Bấm đóng khi worker còn đợi, rồi mở `release`. Đầu ra: adapter và test tích hợp có giới hạn thời gian, ghi nhận ID luồng của worker và điểm giao `done`, chứng minh không cập nhật view sau đóng và không còn worker/timer do test tạo. Không đòi `done` phải chạy sau khi bộ bơm đã bị dừng.
4. **Tổng hợp: dịch vụ có lỗi điều khiển được.** Thay công việc bằng dịch vụ giả nhận ba chế độ: `success` trả `"14"`, `error` ném `RuntimeError("Không đọc được dữ liệu")` và `timeout` ném `TimeoutError("Dịch vụ quá hạn")`. Có thể chèn dịch vụ vào runner/hàm công việc hoặc thay `app_core.calculate` bằng fixture. Đầu ra: ba ca tham số hóa kiểm tra ánh xạ thành `Outcome`, trạng thái rảnh sau nhận kết quả và thông báo đúng; thêm ca đóng trước khi giao lỗi để khẳng định view không đổi. Không gọi mạng hay dùng thông tin xác thực.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ca A có `runner.jobs == []`, `view.busy_history == []`, `controller.closing is True` và không có handle để hủy. Ca B có đúng một job, `cancel_calls == 0` vì hoàn tất đã xóa handle, `busy_history == [True, False]` và `results == ["14"]` kể cả sau giao lại. Hai ca kiểm tra hai đường không còn việc phải hủy, khác với ca đóng lúc đang bận đã có ở ví dụ. Không thêm `set_busy(False)` trong `on_close()`: việc cập nhật widget sau đóng không nằm trong hợp đồng.

**Bài 2.** Một phần mở rộng thuần Python theo đúng chính sách đề bài:

```python
# Đặt trong một tệp riêng, ví dụ cancellable_controller.py.
from app_core import Controller, Outcome


class CancellableController(Controller):
    def __init__(self, view, runner):
        super().__init__(view, runner)
        self.cancel_requested = False

    def on_start(self, raw):
        if not self.closing and not self.busy:
            self.cancel_requested = False
        super().on_start(raw)

    def on_cancel(self):
        if self.closing or not self.busy or self.cancel_requested:
            return
        # Đặt cờ trước: cancel() có thể gây giao kết quả đang chờ.
        self.cancel_requested = True
        if self.handle is not None:
            self.handle.cancel()

    def _on_done(self, token, outcome):
        if self.closing or not self.busy or token != self.generation:
            return
        if self.cancel_requested:
            outcome = Outcome(cancelled=True)
        super()._on_done(token, outcome)
```

Test chính: gọi `on_cancel()` khi rảnh không đổi view; sau `on_start("3")` gọi hủy hai lần chỉ làm `cancel_calls == 1` và vẫn bận; `on_start("4")` lúc này chưa tạo job thứ hai. Giao `Outcome(value="14")` hoặc `Outcome(error="Lỗi đến muộn")` đều đưa về rảnh, `results == errors == []` và `closing is False`. Sau đó `on_start("4")` tạo job thứ hai, giao `Outcome(value="30")` cho `results == ["30"]`. Không tăng `generation` ngay lúc yêu cầu hủy theo chính sách này, vì phải nhận đúng hoàn tất của job hiện hành để thoát trạng thái bận. Điều kiện tiên quyết vẫn là `cancel()` nhanh, không ném lỗi và worker/I/O có giới hạn thời gian.

**Bài 3.** Với Tk, một lời giải đạt dùng handle chứa cờ `Event`, `Thread` chạy `work` và `Queue` chứa cặp callback/kết quả. Worker chỉ ghi queue; bộ bơm do luồng GUI tạo đọc số phần tử hữu hạn rồi gọi `done`. Khi đóng, gọi `controller.on_close()`, dừng/hủy timer bộ bơm và hủy root; giữ quyền quản lý thread ở adapter để teardown vẫn kiểm tra được nó. Với Qt, thay queue/bộ bơm bằng signal queued tới slot của `QObject` thuộc luồng GUI; dọn worker và thread theo vòng đời Qt.

Trình tự nghiệm thu là: khởi động → chờ `ready` bằng vòng lặp GUI có timeout → xác nhận worker ID khác GUI ID → đóng → mở `release` trong `finally` → kiểm tra worker đã dừng trong hạn. Dùng view có guard như ví dụ Tk để mọi cập nhật sau đóng làm test thất bại. Thêm ca **không đóng** để ghi nhận `done_id == gui_id`; ca đóng riêng không thể chứng minh điều này nếu adapter chủ động bỏ kết quả. Chỉ join có timeout trong teardown khi không còn cần bơm GUI, không đặt join trong callback đóng. Nếu worker còn sống phải báo lỗi, không dùng daemon để giấu rò rỉ. Lời giải cần hiện thực adapter và qua cả ca thành công lẫn ca đóng; chỉ có một test cho hàm `calculate` trên thread thật chưa đạt yêu cầu này.

**Bài 4.** Dịch vụ giả không cần đồng hồ hay mạng: chế độ timeout ném ngoại lệ đã định, nên test kiểm tra **phản ứng với timeout**, không tuyên bố đã đo timeout của client HTTP thật. Để kiểm tra riêng controller, có thể ánh xạ ngoại lệ thành `Outcome` rồi giao qua fake như sau:

```python
# tests/test_service_outcomes.py
from threading import Event

import pytest

from app_core import Controller, Outcome
from fakes import FakeRunner, FakeView


def fake_service(mode, cancelled):
    if mode == "error":
        raise RuntimeError("Không đọc được dữ liệu")
    if mode == "timeout":
        raise TimeoutError("Dịch vụ quá hạn")
    return "14"


def service_outcome(mode):
    try:
        return Outcome(value=fake_service(mode, Event()))
    except Exception as exc:
        return Outcome(error=str(exc))


@pytest.mark.parametrize(
    "mode, expected_result, expected_error",
    [
        ("success", ["14"], []),
        ("error", [], ["Không đọc được dữ liệu"]),
        ("timeout", [], ["Dịch vụ quá hạn"]),
    ],
)
def test_service_result_mapping(mode, expected_result, expected_error):
    view, runner = FakeView(), FakeRunner()
    controller = Controller(view, runner)
    controller.on_start("3")
    runner.complete(0, service_outcome(mode))
    assert view.results == expected_result
    assert view.errors == expected_error
    assert view.busy_history == [True, False]
    assert not controller.busy


def test_service_error_after_close_is_ignored():
    view, runner = FakeView(), FakeRunner()
    controller = Controller(view, runner)
    controller.on_start("3")
    controller.on_close()
    runner.complete(0, service_outcome("error"))
    assert view.results == []
    assert view.errors == []
    assert view.busy_history == [True]
```

Đây là test controller và mẫu ánh xạ lỗi. Khi gắn dịch vụ vào adapter thật của bài 3, chạy lại ba chế độ qua chính `submit(work, done)` và khẳng định lỗi được adapter bắt, giao đúng luồng. Nếu chỉ kiểm tra hàm `service_outcome` tự viết thì chưa chứng minh adapter thật đã bắt ngoại lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao test controller dùng fake không thay được test adapter nền thật, dù đã có ca thành công và lỗi?
2. `generation` và `closing` bảo vệ hai tình huống khác nhau như thế nào?
3. Tại sao đặt cờ đóng trước `handle.cancel()` quan trọng, ngay cả khi không chạy hai thread đồng thời trong test?
4. `cancel()` trả về có chứng minh worker đã dừng không? Khi nào một yêu cầu hủy hợp tác không thể kết thúc sớm?
5. Khi nào nên dùng `waitUntil()` thay cho `waitSignal()`, và phải đăng ký `waitSignal()` ở thời điểm nào?
6. Timeout trong `pump_until()` có ngắt được callback Tk đang treo không? Cần thêm lớp bảo vệ nào trong CI?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Fake chủ động giao kết quả trên luồng test nên không kiểm tra việc tạo thread, ánh xạ ngoại lệ của adapter thật hoặc chuyển kết quả về luồng GUI. Cần test hợp đồng adapter có điểm đồng bộ và ghi nhận ID luồng để chứng minh các việc đó.
2. `generation` loại hoàn tất của lượt cũ khi lượt mới đang chạy; `closing` ngăn mọi cập nhật sau khi vòng đời cửa sổ đã kết thúc. Chỉ `busy` không phân biệt được lượt cũ với lượt mới đang bận.
3. `cancel()` có thể kích hoạt đồng bộ một callback đã chờ, tạo re-entrancy ngay trên cùng luồng. Đặt `closing=True` trước làm callback thấy cửa sổ đã đóng và bỏ kết quả, thay vì chạm view trong lúc hủy.
4. Không. Nó chỉ ghi yêu cầu; worker phải kiểm tra cờ và thoát, còn I/O chặn không có timeout có thể giữ thread mãi. Phải theo dõi kết thúc và giới hạn I/O, không dùng `Future.cancel()` như lệnh giết thread đang chạy.
5. Dùng `waitUntil()` cho trạng thái quan sát được như nhãn đã đổi; dùng `waitSignal()` khi signal là giao diện cần kiểm tra. Đăng ký chờ trước thao tác có thể phát signal để không bỏ lỡ phát nhanh; một signal hoàn tất chưa chắc chứng minh mọi cập nhật widget queued khác đã chạy.
6. Không: deadline chỉ được đọc lại sau khi `root.update()` trả về. Giữ callback ngắn, tránh tự lặp `after(0, callback)` vô hạn và áp giới hạn thời gian cả tiến trình test trong CI để bắt tình huống event loop không trả quyền điều khiển.

</details>

## Checklist trước khi xuất bản

- [ ] Test controller chạy không cần display và khẳng định dữ liệu sai không tạo job.
- [ ] Bấm lặp lúc bận tạo đúng một job; thành công trả đúng kết quả và bỏ trạng thái bận.
- [ ] Lỗi worker, lỗi khởi động runner và hủy được kiểm tra riêng, không hiển thị hủy thành lỗi.
- [ ] Adapter tuân thủ `submit()` trả ngay, không giao `done` inline và không để job sống sót nếu submit thất bại.
- [ ] Test adapter thật ghi nhận worker khác luồng GUI và callback giao kết quả chạy đúng luồng GUI.
- [ ] Test kết quả cũ dùng `generation`; test đóng bỏ cả kết quả và lỗi đến muộn mà không gọi view.
- [ ] Đóng lặp chỉ yêu cầu hủy một lần; đóng khi rảnh không tạo job và callback đóng không chờ chặn worker.
- [ ] Test toolkit thật kiểm tra nút/callback, trạng thái widget và đường đóng; lỗi callback Tk được thu hoặc làm test thất bại rõ ràng.
- [ ] Mỗi phép chờ có điều kiện, timeout và thông báo; CI giới hạn cả tiến trình để bắt event loop bị khóa.
- [ ] Timer, root/widget, thread/executor và tài nguyên I/O do test tạo được dọn kể cả khi assert thất bại.
- [ ] Job CI GUI có display/offscreen phù hợp, không âm thầm skip toàn bộ nhóm bắt buộc do thiếu môi trường.
- [ ] Smoke test trên nền tảng phát hành kiểm tra thêm tiêu điểm, DPI và window manager, không coi offscreen là thay thế hoàn toàn.

## Ghi nhớ

Mục tiêu là khiến hành vi bất đồng bộ trở nên quan sát và điều khiển được. Adapter giả cho độ chính xác của logic; vòng lặp Tk có giới hạn hoặc `pytest-qt` xác nhận tích hợp; kiểm thử adapter nền và teardown giữ ứng dụng an toàn khi phát hành, kể cả lúc người dùng đóng cửa sổ vào thời điểm bất tiện nhất. Không coi “không phát sinh ngoại lệ” là toàn bộ kết quả: phải khẳng định trạng thái bận, yêu cầu hủy và việc không cập nhật view sau đóng.

## Tài liệu tham khảo

- [Python: tkinter](https://docs.python.org/3/library/tkinter.html) — Tra mô hình luồng của Tcl/Tk, vòng lặp sự kiện và vòng đời giao diện Python với Tk.
- [Python: threading](https://docs.python.org/3/library/threading.html) — Tra `Event`, `Thread`, `join(timeout)` và cách kiểm tra thread còn sống sau thời hạn.
- [Python: queue](https://docs.python.org/3/library/queue.html) — Tra hàng đợi đồng bộ dùng để chuyển dữ liệu giữa các luồng mà không chạm widget từ worker.
- [pytest-qt: tài liệu chính thức](https://pytest-qt.readthedocs.io/) — Tra fixture `qtbot`, chờ signal/điều kiện, quản lý widget và cấu hình binding Qt cho test.
- [Qt: Threads and QObjects](https://doc.qt.io/qt-6/threads-qobject.html) — Tra thread affinity, queued connections và giới hạn truy cập `QObject` từ các luồng khác nhau.
