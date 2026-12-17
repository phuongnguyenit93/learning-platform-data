# Kiểm thử cạnh tranh cập nhật, rò rỉ task và trạng thái dùng chung bằng tải đồng thời có kiểm soát

> **Trọng tâm bài học:** Kiểm chứng toàn vẹn cập nhật, việc kết thúc task và cách ly trạng thái bằng một số ít coroutine được điều phối trong cùng event loop. **Nguyên tắc cốt lõi:** Xác định bất biến và ranh giới sở hữu trước, rồi dùng tín hiệu nội bộ cùng assertion để chứng minh hợp đồng, thay vì dựa vào số lượng worker hay may rủi của lịch chạy.

## Mục tiêu học tập

- Phân biệt hợp đồng toàn vẹn cập nhật, vòng đời task và cách ly trạng thái trong một tiến trình.
- Thiết kế checkpoint bằng `Event` và hàng đợi để xác nhận các worker đã đến đúng pha kiểm thử.
- Kiểm chứng tổng cập nhật và tính dùng lại được của bộ đếm sau khi hủy trước điểm cập nhật.
- Xác nhận task thuộc thành phần đã kết thúc và tài nguyên mô phỏng đã được trả trước khi runner thu dọn.
- Áp dụng đối tượng trạng thái riêng và `ContextVar` có phục hồi token cho các lượt xử lý độc lập.

Một ứng dụng Python có thể trả đúng kết quả khi gọi từng hàm riêng lẻ nhưng vẫn cần kiểm chứng ba hợp đồng khi nhiều công việc cùng tồn tại: cập nhật không bị bỏ sót, công việc nền kết thúc đúng vòng đời, và dữ liệu của một lượt xử lý không đi sang lượt khác. Điều này áp dụng cho công cụ dòng lệnh có tác vụ nền lẫn dịch vụ web bất đồng bộ.

Bài này dùng **mô hình đồ chơi trong một tiến trình, một event loop**, chỉ có vài task và bộ đếm số nguyên. “Tải đồng thời” ở đây là một tập công việc nhỏ được điều phối bằng tín hiệu, không phải phép đo sức chịu tải. Không mở cổng, không gọi API, không truy cập cơ sở dữ liệu hay chạy thử trên dịch vụ bất kỳ. Mục tiêu là kiểm tra tính đúng đắn của mã do mình kiểm soát, không tạo áp lực tài nguyên hay tái hiện lỗ hổng.

## 1. Xác định hợp đồng trước khi tạo task

### Ba nhóm thuộc tính cần kiểm tra

| Nhóm | Câu hỏi kiểm thử | Bằng chứng phù hợp trong mô hình nhỏ |
| --- | --- | --- |
| Toàn vẹn cập nhật | Mỗi công việc hoàn tất có đóng góp đúng một lần không? | Ba lần tăng hoàn tất thì giá trị và số lần cập nhật đều bằng 3 |
| Vòng đời | Khi phạm vi xử lý đóng, công việc thuộc phạm vi đó đã kết thúc chưa? | Các task có chủ sở hữu đều `done()`, cờ đóng tài nguyên đã được đặt |
| Cách ly | Trạng thái nào được chia sẻ có chủ ý, trạng thái nào phải riêng? | Hai đối tượng ứng dụng độc lập có tổng riêng; mã ngữ cảnh của hai task không lẫn nhau |

Một **bất biến** là điều phải đúng tại ranh giới quan sát đã chọn. Trong ví dụ, bộ đếm giữ cặp `(value, updates)` và bắt đầu ở `(0, 0)`:

- Sau `k` lần tăng thành công: `value == updates == k`.
- Một lần tăng bị hủy trước điểm cập nhật không làm thay đổi cặp giá trị.
- Sau khi đóng phạm vi sở hữu: không còn task do phạm vi đó tạo đang chờ.

Không đồng nhất “task không ném lỗi” với “task đã cập nhật đúng”. Cũng không đồng nhất “đã gọi `cancel()`” với “task đã kết thúc”. Cần quan sát riêng kết quả, trạng thái và việc thu dọn.

### Mức đồng thời phải khớp với phạm vi chia sẻ

| Môi trường | Đối tượng cần quan tâm | Giới hạn của kết luận |
| --- | --- | --- |
| Nhiều coroutine trên một event loop | Đối tượng ứng dụng, `asyncio.Lock`, ngữ cảnh task | Không chứng minh an toàn giữa các OS thread |
| Nhiều thread trong một tiến trình | Khóa và cơ chế trao đổi dành cho thread | Không chứng minh đồng bộ giữa nhiều tiến trình |
| Nhiều tiến trình ứng dụng | Dữ liệu ở kho lưu trữ dùng chung và giao thức cập nhật của kho | Một khóa trong bộ nhớ của từng tiến trình không phải khóa chung cho cả hệ thống |

`asyncio.Lock` và `asyncio.Event` không dùng để đồng bộ OS thread. Bài chỉ dùng chúng bên trong cùng event loop, đúng phạm vi mà [tài liệu các primitive của asyncio](https://docs.python.org/3.11/library/asyncio-sync.html) mô tả. Với nhánh dùng thread, cần thiết kế phép kiểm thử riêng với các primitive của [`threading`](https://docs.python.org/3.11/library/threading.html), không thay tên lớp rồi coi kết quả là tương đương.

## 2. Điều phối bằng sự kiện, không đoán lịch chạy

Tạo nhiều task không đủ để khẳng định chúng đã cùng đi đến vùng cần kiểm tra. Một task có thể hoàn tất trước khi task tiếp theo bắt đầu công việc thực tế. Test vì vậy cần các mốc quan sát:

1. **Đã bắt đầu yêu cầu cập nhật:** worker gửi mã của nó vào hàng đợi trong bộ nhớ.
2. **Đã vào vùng được bảo vệ:** checkpoint đặt một `Event` sau khi lấy khóa.
3. **Được phép hoàn tất:** test mở một `Event` khác.
4. **Đã kết thúc:** test rời nhóm task rồi kiểm tra kết quả.

Lịch kiểm thử chủ động giữ một worker ở checkpoint **trước cập nhật**, trong lúc hai worker còn lại đã yêu cầu cập nhật nhưng phải chờ cùng khóa. Test không cần biết worker mang mã nào lấy khóa trước.

```mermaid
flowchart TD
    A["Tạo đúng ba worker và giữ handle"] --> B["Mỗi worker báo attempted trước lời gọi tăng"]
    B --> C["Một worker lấy khóa và báo entered"]
    B --> D["Hai worker còn lại đợi cùng khóa"]
    C --> E["Worker giữ khóa chờ release trước cập nhật"]
    E --> F["Test đợi entered và nhận đủ ba mã attempted"]
    D --> F
    F --> G["Test xác nhận chưa task nào xong rồi mở release"]
    G --> H["Các worker lần lượt cập nhật và nhả khóa"]
    H --> I["Thoát TaskGroup và đọc kết quả từng task"]
    I --> J["Đọc snapshot và đối chiếu tổng bằng ba"]
```

Một lần chờ như “ngủ một chút rồi kiểm tra” không xác nhận được mốc nào trong sơ đồ. `Event` và hàng đợi tạo ra quan hệ nhân quả rõ ràng hơn. Timeout chỉ là hàng rào báo chờ quá lâu; nó không phải điều kiện chứng minh các worker đã đến checkpoint.

Ví dụ dưới đây chọn **Python 3.11 làm phiên bản tham chiếu**, chỉ dùng thư viện chuẩn. `TaskGroup` và `asyncio.timeout()` được bổ sung từ 3.11. Nhóm đợi các task khi thoát; yêu cầu hủy vẫn cần coroutine hợp tác để hoàn tất thu dọn. Vì vậy, timeout bất đồng bộ không phải cơ chế cưỡng chế dừng mã đang chặn event loop. Xem [Task groups và Timeouts](https://docs.python.org/3.11/library/asyncio-task.html#task-groups).

## 3. Sản phẩm mẫu: bộ đếm đúng và các ca kiểm thử cập nhật

**Kịch bản đầu-cuối:** Một thành phần ứng dụng cần ghi nhận mỗi lần tăng hoàn tất đúng một lần. Đầu vào là bộ đếm mới `(0, 0)`, ba worker có mã `0`, `1`, `2`, mỗi worker tăng một lần; không có dữ liệu ngoài tiến trình. Test giữ worker đầu tại checkpoint, chờ đủ ba yêu cầu, mở cổng rồi nghiệm thu từng kết quả và snapshot `(3, 3)`. Hai ca bổ sung kiểm tra hủy trước cập nhật và hai đối tượng nhận lần lượt hai, ba lần tăng. Sản phẩm đầu ra là tệp kiểm thử hoàn chỉnh dưới đây với các giá trị kỳ vọng được ghi rõ bằng assertion.

Đây là một tệp ví dụ tự chứa, có thể lưu thành `test_controlled_updates.py` trong dự án thực hành riêng. Checkpoint là điểm nối dành cho kiểm thử. Bản mặc định không làm I/O; bản trong test chỉ chờ tín hiệu nội bộ.

```python
import asyncio
import unittest
from collections.abc import Awaitable, Callable


Checkpoint = Callable[[], Awaitable[None]]
WAIT_LIMIT = 2.0


async def no_checkpoint() -> None:
    return None


class Counter:
    def __init__(self, checkpoint: Checkpoint = no_checkpoint) -> None:
        self._lock = asyncio.Lock()
        self._checkpoint = checkpoint
        self._value = 0
        self._updates = 0

    async def increment(self) -> None:
        async with self._lock:
            # Điểm dừng kiểm thử nằm trước mọi thay đổi trạng thái.
            await self._checkpoint()
            # Không có await giữa hai thay đổi trong mô hình một event loop.
            self._value += 1
            self._updates += 1

    async def snapshot(self) -> tuple[int, int]:
        async with self._lock:
            return self._value, self._updates


class ControlledUpdateTests(unittest.IsolatedAsyncioTestCase):
    async def test_three_contending_updates_are_preserved(self) -> None:
        entered = asyncio.Event()
        release = asyncio.Event()
        attempted = asyncio.Queue(maxsize=3)

        async def checkpoint() -> None:
            entered.set()
            await release.wait()

        counter = Counter(checkpoint)

        async def worker(worker_id: int) -> int:
            attempted.put_nowait(worker_id)
            await counter.increment()
            return worker_id

        async with asyncio.timeout(WAIT_LIMIT):
            async with asyncio.TaskGroup() as group:
                tasks = [
                    group.create_task(worker(i), name=f"increment-{i}")
                    for i in range(3)
                ]
                await entered.wait()
                observed = {await attempted.get() for _ in range(3)}
                self.assertEqual(observed, {0, 1, 2})
                self.assertTrue(all(not task.done() for task in tasks))
                release.set()

            self.assertEqual([task.result() for task in tasks], [0, 1, 2])
            self.assertEqual(await counter.snapshot(), (3, 3))

    async def test_cancel_before_commit_preserves_state_and_unlocks(self) -> None:
        entered = asyncio.Event()
        release = asyncio.Event()

        async def checkpoint() -> None:
            entered.set()
            await release.wait()

        counter = Counter(checkpoint)

        async with asyncio.timeout(WAIT_LIMIT):
            async with asyncio.TaskGroup() as group:
                task = group.create_task(
                    counter.increment(), name="cancel-before-commit"
                )
                await entered.wait()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task

            self.assertTrue(task.cancelled())
            self.assertEqual(await counter.snapshot(), (0, 0))
            release.set()
            await counter.increment()
            self.assertEqual(await counter.snapshot(), (1, 1))

    async def test_independent_instances_keep_independent_totals(self) -> None:
        left = Counter()
        right = Counter()

        async def apply(counter: Counter, count: int) -> None:
            for _ in range(count):
                await counter.increment()

        async with asyncio.timeout(WAIT_LIMIT):
            async with asyncio.TaskGroup() as group:
                group.create_task(apply(left, 2), name="left-instance")
                group.create_task(apply(right, 3), name="right-instance")

            self.assertEqual(await left.snapshot(), (2, 2))
            self.assertEqual(await right.snapshot(), (3, 3))
            fresh = Counter()
            self.assertEqual(await fresh.snapshot(), (0, 0))


if __name__ == "__main__":
    unittest.main()
```

Lệnh dành cho người học khi đã chuẩn bị môi trường riêng:

```bash
python -m unittest -v test_controlled_updates
```

Các kết quả `(3, 3)`, `(0, 0)`, `(1, 1)`, `(2, 2)` trong bài là **giá trị kỳ vọng được suy ra từ hợp đồng**, không phải báo cáo đã thực thi ví dụ.

### Phân tích thiết kế 1: checkpoint đặt trong khóa

Checkpoint chỉ được gọi bên trong khóa. Khi `entered` được đặt, một worker đang giữ khóa và chờ `release`. Mỗi worker ghi mã vào `attempted` ngay trước lời gọi tăng. Trong mô hình này không có điểm nhường điều khiển giữa thao tác gửi mã và việc bắt đầu lời gọi tăng. Khi test thu đủ ba mã mà `release` vẫn chưa mở, cả ba yêu cầu đã được đưa vào lịch: một yêu cầu dừng bên trong khóa, các yêu cầu còn lại chưa thể hoàn tất.

`assertTrue(all(not task.done() for task in tasks))` kiểm tra đúng pha đang bị giữ lại. Sau khi mở cổng, `task.result()` kiểm tra từng worker thực sự trả về bình thường; đọc snapshot sau đó mới kiểm tra toàn vẹn dữ liệu. Không có assertion nào yêu cầu thứ tự hoàn tất phải là `0, 1, 2`: danh sách kết quả được đọc theo thứ tự các handle đã lưu, không phải theo thời điểm hoàn tất.

Không đọc `snapshot()` trước `release.set()` trong ca này. Snapshot cũng lấy cùng khóa, trong khi worker đang giữ khóa để đợi tín hiệu từ test; đặt sai thứ tự như vậy sẽ tạo chu trình chờ ngay trong bộ điều phối kiểm thử.

### Phân tích thiết kế 2: nhánh hủy trước điểm cập nhật

Ca hủy dừng worker trước cả hai phép thay đổi số nguyên. Sau khi yêu cầu hủy, test **đợi worker** và kiểm tra `CancelledError` như kết quả mong đợi. Sau đó:

- Snapshot `(0, 0)` xác nhận chưa có cập nhật được ghi nhận.
- Snapshot lấy lại được khóa, nên việc quan sát không chỉ dựa vào một cờ tự báo của worker.
- Một lần tăng tiếp theo thành công và trả về `(1, 1)`, chứng minh đối tượng vẫn dùng được trong phạm vi hợp đồng này.

`async with self._lock` quản lý nhả khóa khi thoát vùng bảo vệ, kể cả khi coroutine bị hủy ở checkpoint. Cấu trúc này tương đương lấy khóa rồi nhả trong `finally`, theo [tài liệu Lock](https://docs.python.org/3.11/library/asyncio-sync.html#lock).

Điều đó **không có nghĩa khóa tự hoàn tác dữ liệu**. Test chỉ khẳng định hủy trước cập nhật trong mô hình đã chọn. Nếu nghiệp vụ có thao tác lưu trữ, gửi thông điệp hay nhiều điểm `await` sau khi đã thay đổi dữ liệu, phải định nghĩa riêng thế nào là đã cam kết và cách xử lý kết quả chưa rõ. Không suy ra tính giao dịch của cơ sở dữ liệu từ bộ đếm trong bộ nhớ.

### Phân tích thiết kế 3: trạng thái thuộc từng đối tượng

Hai đối tượng nhận lượng công việc khác nhau để dễ nhận ra việc vô tình dùng chung tổng. Đối tượng mới phải bắt đầu từ số không. Tuy vậy, ca này không khẳng định hai vòng lặp đã xen kẽ theo một lịch cụ thể: bằng chứng giữ và tranh khóa nằm ở ca đầu, còn ca thứ ba có nhiệm vụ riêng là kiểm tra quyền sở hữu trạng thái.

## 4. Kiểm thử thu dọn công việc nền trong đúng vòng đời

Rò rỉ task trong bài được hiểu là **task vẫn chưa kết thúc sau ranh giới mà chủ sở hữu đã cam kết đóng**. Đây không đồng nghĩa với rò rỉ bộ nhớ. Cũng cần phân biệt với task đã kết thúc nhưng ngoại lệ chưa được quan sát.

Mỗi task nền cần có câu trả lời rõ ràng cho ba câu hỏi: ai tạo, ai ra lệnh dừng, ai đợi nó kết thúc? Ví dụ sau mô phỏng vòng đời một thành phần ứng dụng; “tài nguyên đang mở” chỉ là phần tử trong một tập hợp nội bộ, không phải file hay kết nối thật. Có thể lưu thành `test_owned_lifecycle.py`.

```python
import asyncio
import unittest
from contextlib import asynccontextmanager


@asynccontextmanager
async def local_component():
    ready = asyncio.Event()
    stop = asyncio.Event()
    closed = asyncio.Event()
    opened = set()

    async def background() -> None:
        opened.add("local-resource")
        try:
            ready.set()
            await stop.wait()
        finally:
            opened.remove("local-resource")
            closed.set()

    async with asyncio.TaskGroup() as group:
        task = group.create_task(background(), name="owned-background")
        try:
            await ready.wait()
            yield task, opened, closed
        finally:
            stop.set()


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_waits_for_owned_background(self) -> None:
        async with asyncio.timeout(2.0):
            baseline = asyncio.all_tasks()
            async with local_component() as (task, opened, closed):
                self.assertEqual(opened, {"local-resource"})
                self.assertFalse(task.done())
                self.assertFalse(closed.is_set())

            self.assertTrue(task.done())
            self.assertFalse(task.cancelled())
            self.assertIsNone(task.result())
            self.assertTrue(closed.is_set())
            self.assertEqual(opened, set())
            self.assertEqual(asyncio.all_tasks() - baseline, set())

    async def test_caller_error_still_closes_component(self) -> None:
        class LocalCallerError(Exception):
            pass

        async with asyncio.timeout(2.0):
            with self.assertRaises(ExceptionGroup) as caught:
                async with local_component() as (task, opened, closed):
                    raise LocalCallerError("controlled caller outcome")

            errors = caught.exception.exceptions
            self.assertEqual(len(errors), 1)
            self.assertIsInstance(errors[0], LocalCallerError)
            self.assertTrue(task.done())
            self.assertTrue(closed.is_set())
            self.assertEqual(opened, set())


if __name__ == "__main__":
    unittest.main()
```

Ở đường đóng bình thường, khối `finally` đặt cờ dừng và nhóm đợi worker trả về. Ở đường người gọi gặp lỗi, cùng tín hiệu dừng vẫn được gửi; nhóm cũng quản lý việc kết thúc các task còn lại. Ca thứ hai không yêu cầu worker phải trả về bình thường hay bị hủy, vì điều cần đảm bảo ở nhánh này là đã kết thúc và đã đóng tài nguyên mô phỏng.

Với Python 3.11, lỗi thông thường trong thân `TaskGroup` được đưa vào `ExceptionGroup` sau quá trình kết thúc nhóm. Vì vậy ca thứ hai kiểm tra nhóm có đúng lỗi chủ động của người gọi, không bắt rộng rồi bỏ qua mọi lỗi. Hành vi gom lỗi này được mô tả trong [tài liệu TaskGroup](https://docs.python.org/3.11/library/asyncio-task.html#task-groups).

### Hai lớp quan sát rò rỉ

**Handle được sở hữu là lớp chính.** Test giữ handle task, kiểm tra đã kết thúc và đọc kết quả khi mong đợi thành công. Cờ `closed` và tập `opened` bổ sung bằng chứng về tài nguyên, vì một task kết thúc không tự chứng minh mọi tài nguyên nghiệp vụ đã được trả lại.

**Snapshot event loop là lớp phụ.** `asyncio.all_tasks()` chỉ liệt kê task chưa hoàn tất trên loop đang xét. Chênh lệch với baseline trong ví dụ có ý nghĩa vì test dùng loop cách ly và không tạo thành phần ngoài mô hình. Nó không phát hiện task đã hoàn tất nhưng lỗi chưa được thu nhận, thread, tiến trình khác hay mọi dạng giữ tham chiếu bộ nhớ. Trong bộ kiểm thử có framework chạy task riêng, ưu tiên danh sách handle thuộc thành phần hoặc registry do ứng dụng cung cấp; không tùy tiện hủy mọi task không nhận ra. Xem [API Introspection](https://docs.python.org/3.11/library/asyncio-task.html#introspection).

`IsolatedAsyncioTestCase` cung cấp môi trường chạy async cho từng test và có bước hủy task còn lại khi kết thúc. Không coi bước cứu hộ của runner là bằng chứng ứng dụng tự đóng đúng: assertion vòng đời cần xảy ra **trước** khi test trả quyền về runner. Xem [tài liệu IsolatedAsyncioTestCase](https://docs.python.org/3.11/library/unittest.html#unittest.IsolatedAsyncioTestCase).

## 5. Cách ly trạng thái của lượt xử lý

Có hai nhu cầu khác nhau:

- **Chia sẻ có chủ ý:** các worker cập nhật cùng một `Counter`; tất cả phải dùng cùng cơ chế bảo vệ của đối tượng đó.
- **Riêng theo lượt xử lý:** mã tương quan, lựa chọn định dạng hay dữ liệu đầu vào của từng lượt không nên được lưu vào một biến toàn cục rồi thay qua thay lại.

Trạng thái có cấu trúc thường nên thuộc đối tượng ứng dụng hoặc được truyền vào hàm. Với thông tin ngữ cảnh nhỏ, `ContextVar` là một lựa chọn. Nó quản lý giá trị theo ngữ cảnh, không thay thế khóa cho một đối tượng mutable được chia sẻ. Ví dụ tiếp theo chỉ lưu chuỗi bất biến và phục hồi token trong `finally`, theo [API Context Variables](https://docs.python.org/3.11/library/contextvars.html#context-variables). Có thể lưu thành `test_context_isolation.py`.

```python
import asyncio
import unittest
from contextvars import ContextVar


request_tag = ContextVar("request_tag", default="outside")


class ContextIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_task_keeps_its_own_tag(self) -> None:
        ready = asyncio.Queue(maxsize=2)
        release = asyncio.Event()

        async def worker(tag: str) -> tuple[str, str]:
            token = request_tag.set(tag)
            try:
                ready.put_nowait(tag)
                await release.wait()
                seen = request_tag.get()
            finally:
                request_tag.reset(token)
            return seen, request_tag.get()

        parent_token = request_tag.set("parent")
        try:
            async with asyncio.timeout(2.0):
                async with asyncio.TaskGroup() as group:
                    left = group.create_task(worker("left"), name="context-left")
                    right = group.create_task(worker("right"), name="context-right")
                    arrivals = {await ready.get() for _ in range(2)}
                    self.assertEqual(arrivals, {"left", "right"})
                    self.assertEqual(request_tag.get(), "parent")
                    release.set()

                self.assertEqual(left.result(), ("left", "parent"))
                self.assertEqual(right.result(), ("right", "parent"))
                self.assertEqual(request_tag.get(), "parent")
        finally:
            request_tag.reset(parent_token)

        self.assertEqual(request_tag.get(), "outside")


if __name__ == "__main__":
    unittest.main()
```

Cả hai task được tạo khi ngữ cảnh cha mang giá trị `parent`. Sau khi mỗi task đã đặt giá trị riêng, test mới mở cổng cho chúng đọc. Cặp kết quả kiểm tra cả **giá trị trong lượt xử lý** lẫn **giá trị được phục hồi trong task đó**. Giá trị ở task cha vẫn được kiểm tra riêng. Việc task mới mặc định sao chép ngữ cảnh hiện tại được nêu trong [tài liệu tạo task](https://docs.python.org/3.11/library/asyncio-task.html#creating-tasks).

Không suy ra rằng việc đặt một dictionary vào `ContextVar` sẽ tự tạo bản sao sâu của dictionary cho mỗi task. Để giữ mô hình cách ly đơn giản, dùng giá trị bất biến hoặc tạo đối tượng mới cho từng lượt theo hợp đồng của ứng dụng. Tương tự, tạo event loop mới không tự xóa biến module, cache, biến môi trường hay trạng thái singleton.

Trong dự án có factory tạo ứng dụng, hãy cấp đối tượng trạng thái mới qua factory cho mỗi test. Nếu cấu hình hoặc cache phải được thay tạm thời, lưu giá trị cũ và phục hồi bằng cleanup có phạm vi, kể cả khi assertion thất bại. Đừng dựa vào thứ tự chạy test để một ca dọn hộ ca khác.

## Lỗi thường gặp và cách sửa

Đọc bằng chứng thất bại trước khi thay đổi test. Bảng dưới đây giữ nguyên quy mô nhỏ và tập trung vào lỗi hợp đồng hoặc lỗi của bộ điều phối.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chưa đủ mã `attempted` nhưng mở cổng theo một khoảng ngủ | Giấc ngủ không xác nhận worker đã đi đúng đường; test có thể bỏ qua pha cần kiểm tra | Đợi `entered` và nhận đủ ba mã từ hàng đợi trước khi mở `release`; nếu thiếu mã, kiểm tra đường tạo và lỗi của từng task, không tăng số worker |
| Đã đủ mã nhưng quá hạn khi đóng nhóm; gọi snapshot khi cổng còn đóng | Worker giữ khóa đợi test, còn test đợi snapshot lấy cùng khóa nên tạo chu trình chờ | Mở `release`, thoát nhóm rồi mới đọc snapshot; liệt kê ai gửi từng tín hiệu thay vì tăng timeout vô hạn |
| Task kết thúc nhưng tổng sai; chỉ kiểm tra không có ngoại lệ | Có thể truyền sai đối tượng hoặc bỏ sót lời gọi tăng; thành công ở mức task chưa chứng minh toàn vẹn dữ liệu | Đếm số lời gọi hoàn tất, đọc kết quả từng handle và so cả `value` lẫn `updates` với tổng kỳ vọng |
| Tổng đúng nhưng thành phần chưa đóng; chỉ gọi `cancel()` hoặc để runner dọn hộ | Yêu cầu hủy chưa phải kết thúc; tài nguyên mô phỏng có thể vẫn được giữ sau ranh giới sở hữu | Dùng nhóm task hoặc hủy rồi đợi handle; đặt thu dọn trong `finally`, kiểm tra `done()`, kết quả theo nhánh, `closed` và `opened` trước khi test kết thúc |
| Ca riêng lẻ đúng nhưng chạy cùng bộ sai; cố định thứ tự test để né lỗi | Biến module, fixture dùng chung hoặc token chưa phục hồi làm trạng thái đi sang ca sau; loop mới không tự xóa chúng | Tạo đối tượng mới cho từng test, lưu và phục hồi thay đổi trong cleanup; với `ContextVar`, gọi `reset(token)` trong đúng phạm vi `finally` |
| Test thất bại chỉ vì thứ tự log hoặc suy thứ tự hoàn tất từ danh sách `task.result()` | Scheduler không nằm trong hợp đồng; danh sách kết quả chỉ theo thứ tự handle đã lưu nên assertion về thứ tự là sai | So tập mã đã đến và giá trị cuối; chỉ kiểm tra thứ tự ở nơi có quan hệ tín hiệu được thiết kế rõ ràng |

Khi cần chẩn đoán, ghi các mốc có tên như `attempted`, `entered`, `released`, `finished`, cùng tên task và kết quả mong đợi. Sự hiện diện của mốc hỗ trợ hiểu lịch chạy, nhưng kết luận vẫn phải dựa trên assertion. Không ghi dữ liệu thật của người dùng vào ví dụ hay log kiểm thử.

Có thể bật chế độ debug asyncio và hiển thị cảnh báo để hỗ trợ tìm coroutine quên `await`, lỗi task không được thu nhận hay tài nguyên chưa đóng. Đây là tín hiệu bổ sung, không thay thế phép kiểm tra vòng đời. Các cách bật và giới hạn chẩn đoán được mô tả trong [Developing with asyncio](https://docs.python.org/3.11/library/asyncio-dev.html).

Bộ điều phối nhỏ nên giữ nguyên số worker và checkpoint khi đưa vào CI. Nếu môi trường CI cần thời gian chờ rộng hơn, điều chỉnh ngân sách chờ có giải thích, không đổi giá trị kỳ vọng nghiệp vụ. Không dùng thời gian chạy của các ca này để kết luận về thông lượng hoặc độ trễ của ứng dụng.

## 6. Phạm vi bảo đảm khi đưa vào ứng dụng Python

Đối với dịch vụ ASGI, mô hình giúp kiểm chứng một thành phần bất đồng bộ và vòng đời task của thành phần đó, nhưng không tự kiểm chứng server, kết nối thật hay nhiều worker tiến trình. Với ứng dụng WSGI dùng thread hoặc chương trình CLI dùng executor, cơ chế điều phối và thu dọn phải theo mô hình thực thi tương ứng.

Nếu đối tượng được kiểm thử sử dụng cơ sở dữ liệu, hãy giữ unit test trong bộ nhớ này cho hợp đồng nội bộ, rồi thiết kế integration test cách ly cho hợp đồng lưu trữ riêng. Những câu hỏi cần tách ra gồm: cập nhật có nguyên tử ở kho dữ liệu không, xung đột được biểu diễn thế nào, hủy ở phía gọi có nói được kết quả cam kết không, và trạng thái tồn tại qua nhiều tiến trình được sở hữu ở đâu. Bài không suy diễn câu trả lời từ một khóa cục bộ và không tạo kết nối để kiểm tra những điều đó.

Một lịch kiểm thử có kiểm soát chỉ bao phủ các điểm dừng đã chọn. Ba ca cập nhật đúng không chứng minh mọi lịch chạy của mọi hệ thống đều đúng. Giá trị của test là biến những hợp đồng quan trọng thành bằng chứng nhỏ, lặp lại được và dễ quy trách nhiệm khi thay đổi mã.

## Bài thực hành

Chỉ làm trên các đối tượng đồ chơi của bài, không thêm mạng, lưu trữ ngoài hay tải nền không giới hạn:

1. **Cơ bản: lập bảng quan sát.** Với ba worker của sản phẩm mẫu, mỗi worker tăng một lần từ `(0, 0)`, lập bảng hai pha: đã đủ `attempted` và `entered` nhưng chưa mở `release`; đã rời `TaskGroup`. Đầu ra gồm số task hoàn tất kỳ vọng, cặp trạng thái theo hợp đồng và thời điểm được phép gọi `snapshot()` mà không tạo chu trình chờ.
2. **Tổng hợp số lần cập nhật.** Dùng `Counter()` mới, ba worker có mã `0`, `1`, `2`, mỗi worker tăng bốn lần rồi trả mã. Viết một phương thức test cho `ControlledUpdateTests`, giới hạn đúng ba task bằng `TaskGroup` và ngân sách `WAIT_LIMIT`. Đầu ra cần khẳng định đủ kết quả từng worker và snapshot `(12, 12)`. Giữ ca tranh khóa hiện tại làm bằng chứng riêng; ca mới không cần khẳng định thứ tự xen kẽ.
3. **Biên hủy khi đang đợi khóa.** Dùng bộ đếm mới có checkpoint chờ cổng. Tạo holder, đợi `entered`, sau đó tạo một waiter báo `attempted` ngay trước `increment()`. Hủy waiter sau tín hiệu, đợi nó kết thúc rồi mới mở cổng cho holder. Viết phương thức test khẳng định waiter bị hủy, holder hoàn tất, tổng bằng `(1, 1)` và một lần tăng tiếp theo cho `(2, 2)`. Không dùng `sleep()` để đoán waiter đã chờ khóa.
4. **Thiết kế thu dọn và cách ly qua hai phiên.** Với `local_component()`, viết một phương thức test cho `LifecycleTests` mở hai phiên liên tiếp trong timeout hai giây. Phiên thứ nhất cố ý ném `LocalCallerError` sau khi thành phần sẵn sàng; phiên thứ hai kết thúc bình thường. Đầu ra phải kiểm tra đúng lỗi phiên đầu, handle cả hai đã xong, mỗi tập `opened` đã rỗng, mỗi cờ `closed` đã đặt; phiên sau dùng tập và cờ mới, bắt đầu ở trạng thái đang mở. So chênh lệch `all_tasks()` với baseline khi cả hai phiên đã đóng trong loop cách ly.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bảng phân biệt trạng thái suy ra từ hợp đồng với thao tác quan sát được phép:

   | Pha | Số task hoàn tất | Cặp giá trị kỳ vọng | Gọi snapshot lúc này? |
   | --- | --- | --- | --- |
   | Đủ tín hiệu, cổng còn đóng | 0 | `(0, 0)`, suy ra vì checkpoint đứng trước cả hai thay đổi | Không, worker giữ cùng khóa đang đợi test mở cổng |
   | Đã rời nhóm thành công | 3 | `(3, 3)` | Có, mọi worker đã kết thúc và nhả khóa |

   Lý do không đọc snapshot ở pha đầu là quan hệ chờ, không phải quyền đọc dữ liệu. Ca này quan sát các tín hiệu và trạng thái task trước cổng, rồi mới quan sát giá trị sau cổng.

2. Thêm phương thức sau vào `ControlledUpdateTests`, dùng các import và `Counter` của tệp mẫu:

   ```python
   async def test_twelve_updates(self) -> None:
       counter = Counter()

       async def worker(worker_id: int) -> int:
           for _ in range(4):
               await counter.increment()
           return worker_id

       async with asyncio.timeout(WAIT_LIMIT):
           async with asyncio.TaskGroup() as group:
               tasks = [group.create_task(worker(i)) for i in range(3)]
           self.assertEqual([task.result() for task in tasks], [0, 1, 2])
           self.assertEqual(await counter.snapshot(), (12, 12))
   ```

   Có đúng `3 × 4 = 12` lần tăng thành công. Nhóm đợi cả ba handle; kiểm tra kết quả tránh chỉ nhìn tổng mà bỏ sót lỗi worker. Không có checkpoint ở ca này nên không suy ra lịch xen kẽ cụ thể.

3. Thêm phương thức sau vào `ControlledUpdateTests`:

   ```python
   async def test_cancel_waiter_then_reuse(self) -> None:
       entered = asyncio.Event()
       release = asyncio.Event()
       attempted = asyncio.Queue(maxsize=1)

       async def checkpoint() -> None:
           entered.set()
           await release.wait()

       counter = Counter(checkpoint)

       async def wait_for_increment() -> None:
           attempted.put_nowait("waiter")
           await counter.increment()

       async with asyncio.timeout(WAIT_LIMIT):
           async with asyncio.TaskGroup() as group:
               holder = group.create_task(counter.increment())
               await entered.wait()
               waiter = group.create_task(wait_for_increment())
               self.assertEqual(await attempted.get(), "waiter")
               self.assertFalse(waiter.done())
               waiter.cancel()
               with self.assertRaises(asyncio.CancelledError):
                   await waiter
               self.assertTrue(waiter.cancelled())
               release.set()

           self.assertTrue(holder.done())
           self.assertIsNone(holder.result())
           self.assertEqual(await counter.snapshot(), (1, 1))
           await counter.increment()
           self.assertEqual(await counter.snapshot(), (2, 2))
   ```

   Holder đã giữ khóa trước khi waiter được tạo. Trong waiter không có điểm nhường điều khiển từ `put_nowait()` đến lúc bắt đầu đợi khóa; vì thế tín hiệu được xử lý khi waiter đã đến chỗ chờ. Chỉ holder đóng góp ở lượt đầu. Cả hai handle thuộc nhóm để đường assertion thất bại cũng dẫn đến kết thúc task; timeout là hàng rào chờ hữu hạn.

4. Thêm phương thức sau vào `LifecycleTests`, dùng `local_component` ở phần vòng đời:

   ```python
   async def test_two_scopes_are_clean_and_independent(self) -> None:
       class LocalCallerError(Exception):
           pass

       async with asyncio.timeout(2.0):
           baseline = asyncio.all_tasks()
           with self.assertRaises(ExceptionGroup) as caught:
               async with local_component() as first:
                   first_task, first_opened, first_closed = first
                   self.assertEqual(first_opened, {"local-resource"})
                   self.assertFalse(first_closed.is_set())
                   raise LocalCallerError("first scope outcome")

           self.assertEqual(len(caught.exception.exceptions), 1)
           self.assertIsInstance(
               caught.exception.exceptions[0], LocalCallerError
           )
           self.assertTrue(first_task.done())
           self.assertTrue(first_closed.is_set())
           self.assertEqual(first_opened, set())

           async with local_component() as second:
               second_task, second_opened, second_closed = second
               self.assertIsNot(first_opened, second_opened)
               self.assertIsNot(first_closed, second_closed)
               self.assertEqual(second_opened, {"local-resource"})
               self.assertFalse(second_closed.is_set())
               self.assertFalse(second_task.done())

           self.assertTrue(second_task.done())
           self.assertIsNone(second_task.result())
           self.assertTrue(second_closed.is_set())
           self.assertEqual(second_opened, set())
           self.assertEqual(asyncio.all_tasks() - baseline, set())
   ```

   Phiên đầu kiểm tra đường lỗi và thu dọn, không ép task phải bị hủy hay trả về bình thường. Phiên sau xác nhận đối tượng vòng đời mới không thừa hưởng cờ đóng hoặc tập tài nguyên cũ. Chênh lệch task chỉ là lớp phụ trong loop cách ly; các handle và cờ tài nguyên mới là bằng chứng sở hữu chính. Đây vẫn là kết quả kỳ vọng, không phải báo cáo thực thi.

</details>

## Câu hỏi tự kiểm tra

1. `attempted`, `entered` và `release` cung cấp ba loại bằng chứng khác nhau như thế nào?
2. Nếu hủy coroutine sau khi đã sửa dữ liệu, `asyncio.Lock` có tự hoàn tác thay đổi không? Vì sao ca hủy trong bài dừng trước cập nhật?
3. Vì sao assertion `task.done()` chưa đủ để kết luận thành phần nền đã đóng đúng tài nguyên?
4. Vì sao phải phục hồi token của task cha dù các task con có ngữ cảnh riêng?
5. Tạo event loop mới cho từng test có xóa biến module hay sao chép sâu giá trị mutable trong `ContextVar` không?
6. Danh sách kết quả `[task.result() for task in tasks]` bằng `[0, 1, 2]` có chứng minh thứ tự hoàn tất của worker không? Một ca nhỏ có kiểm soát chứng minh được tới đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `attempted` ghi nhận từng worker đã bắt đầu yêu cầu; `entered` xác nhận có worker đã lấy khóa và đến checkpoint; `release` là quyền cho phép đi tiếp do test giữ. Tách chúng giúp test chứng minh đúng pha cần quan sát thay vì suy đoán từ thời gian chờ.
2. Không. Khóa giới hạn truy cập đồng thời, không lưu bản sao để hoàn tác dữ liệu. Ca trong bài dừng trước cả hai phép thay đổi để có hợp đồng rõ: hủy ở đó giữ nguyên `(0, 0)`; không suy kết luận này sang thao tác có I/O hoặc điểm cam kết khác.
3. Task có thể kết thúc bằng ngoại lệ hoặc kết thúc mà bỏ quên thao tác trả tài nguyên nghiệp vụ. Cần kiểm tra kết quả phù hợp với nhánh chạy và bằng chứng tài nguyên đã được trả; ví dụ là `closed` và `opened`. Ngoại lệ đã xảy ra cũng phải được quan sát, không chỉ bỏ handle.
4. Test cha đã thay đổi ngữ cảnh của chính nó. Token con chỉ phục hồi ngữ cảnh con, không cleanup thay cho cha. `finally` ở mỗi phạm vi làm trách nhiệm này độc lập với kết quả assertion và phục hồi giá trị trước test.
5. Không cho cả hai trường hợp. Loop mới không xóa trạng thái module; ngữ cảnh được sao chép cho task cũng không phải bản sao sâu của đối tượng mutable bên trong. Tạo đối tượng riêng theo lượt hoặc dùng giá trị bất biến và phục hồi thay đổi có phạm vi.
6. Không. Danh sách giữ thứ tự các handle đã lưu, không phải thứ tự hoàn tất. Ca có checkpoint chứng minh bất biến tại lịch và ranh giới được thiết kế; nó không bao phủ mọi lịch chạy, nhiều OS thread, nhiều tiến trình hay hiệu năng của dịch vụ thật.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ mô hình một tiến trình, một event loop và chỉ dùng số worker nhỏ đã xác định trong từng ca.
- [ ] Viết được bất biến `(value, updates)` và số lần tăng thành công tương ứng cho mỗi ca.
- [ ] Xác nhận `entered` và đủ mã `attempted` trước khi mở `release` ở ca tranh khóa.
- [ ] Chỉ đọc snapshot sau khi cổng đã mở và các task cập nhật đã kết thúc, tránh chu trình chờ do test tạo ra.
- [ ] Mỗi task do thành phần hoặc test tạo đều có handle, chủ sở hữu và thao tác đợi kết thúc trên cả đường thành công lẫn đường lỗi.
- [ ] Ca hủy kiểm tra đúng pha trước cập nhật hoặc đang đợi khóa, nhận `CancelledError` và chứng minh bộ đếm còn dùng lại được.
- [ ] Assertion vòng đời kiểm tra cả trạng thái task, kết quả phù hợp và `opened` rỗng cùng `closed` đã đặt trước khi runner dọn hộ.
- [ ] Mỗi test hoặc phiên độc lập nhận đối tượng trạng thái mới; mọi token `ContextVar` được phục hồi bằng `finally` trong đúng ngữ cảnh.
- [ ] Mọi lần chờ điều phối được bao bởi timeout; không dùng `sleep()` hay thứ tự log làm bằng chứng đồng bộ.
- [ ] Không mở mạng, không gọi dịch vụ hay cơ sở dữ liệu, không tăng worker để gây tải và không diễn giải thời gian test thành thông lượng ứng dụng.

## Kết luận

Một phép kiểm thử đồng thời hữu ích không cần nhiều worker. Nó cần đúng phạm vi trạng thái, checkpoint có ý nghĩa, giá trị kỳ vọng xác định và một chủ sở hữu chịu trách nhiệm đợi mọi công việc kết thúc. Bộ đếm kiểm tra toàn vẹn cập nhật; vòng đời thành phần kiểm tra thu dọn; đối tượng mới và ngữ cảnh riêng kiểm tra cách ly. Giữ ba loại bằng chứng này tách biệt giúp các ứng dụng Python từ CLI đến web có bộ kiểm thử rõ ràng mà không phải dựa vào tải lớn hoặc may rủi của lịch chạy.

## Tài liệu tham khảo

- [Python 3.11: Synchronization Primitives](https://docs.python.org/3.11/library/asyncio-sync.html)
  Tra cứu hợp đồng `Lock`, `Event` và giới hạn không dùng các primitive asyncio để đồng bộ OS thread.
- [Python 3.11: Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html)
  Tra cứu `TaskGroup`, hủy và đợi task, timeout, sao chép ngữ cảnh khi tạo task và phạm vi của `all_tasks()`.
- [Python 3.11: IsolatedAsyncioTestCase](https://docs.python.org/3.11/library/unittest.html#unittest.IsolatedAsyncioTestCase)
  Tra cứu vòng đời kiểm thử bất đồng bộ cách ly và bước thu dọn task của runner để phân biệt với cleanup do ứng dụng chịu trách nhiệm.
- [Python 3.11: Context Variables](https://docs.python.org/3.11/library/contextvars.html)
  Tra cứu `ContextVar`, token, `set()` và `reset()` cho trạng thái ngữ cảnh có phạm vi của từng task.
