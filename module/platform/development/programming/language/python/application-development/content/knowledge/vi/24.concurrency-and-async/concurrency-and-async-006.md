# Timeout, cancellation và dọn dẹp khi tác vụ bị hủy

> **Trọng tâm bài học:** Phân biệt việc hết ngân sách chờ với yêu cầu hủy và thời điểm tác vụ thực sự kết thúc. **Nguyên tắc cốt lõi:** Nơi sở hữu công việc phải chờ đường thoát và dọn tài nguyên, đồng thời truyền tiếp cancellation thay vì coi timeout là bằng chứng mọi tác dụng phụ đã được hoàn tác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt timeout, yêu cầu hủy và trạng thái một tác vụ đã bị hủy.
- Đặt giới hạn cho một thao tác hoặc một chuỗi thao tác có chung deadline.
- Xử lý `CancelledError` mà không phá cơ chế hủy của ứng dụng.
- Dọn tài nguyên bằng `finally`, context manager và quản lý vòng đời tác vụ.
- Chỉ ra giới hạn của cancellation đối với CPU, thread và tác dụng phụ đã gửi ra ngoài.
- Thiết kế đường thoát cho CLI, dịch vụ ASGI và worker nền mà không bỏ quên tác vụ.

## Bối cảnh và phạm vi

Một ứng dụng Python không chỉ cần biết cách bắt đầu công việc. Nó còn phải biết khi nào nên ngừng chờ, làm thế nào yêu cầu công việc dừng lại, ai chịu trách nhiệm chờ nó kết thúc và tài nguyên nào phải được trả lại. Điều này xuất hiện trong công cụ dòng lệnh, dịch vụ web, tác vụ nền, truy vấn cơ sở dữ liệu và quá trình tắt máy chủ.

Bài này tập trung vào `asyncio` trong Python 3.11 trở lên, dùng `asyncio.timeout()`, `asyncio.timeout_at()` và `asyncio.TaskGroup`. Các ví dụ chỉ mô phỏng I/O bằng `asyncio.sleep()`, dùng dữ liệu trong bộ nhớ, không gọi mạng, không cần cơ sở dữ liệu và đều có khối lượng công việc hữu hạn. Các khoảng thời gian nhỏ chỉ phục vụ minh họa, không phải cấu hình phù hợp cho môi trường sản xuất.

## Ba khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Không bảo đảm điều gì? |
| --- | --- | --- |
| Timeout | Ngân sách chờ đã hết theo chính sách của bên gọi | Công việc hoặc tác dụng phụ bên ngoài đã dừng |
| Cancellation | Có yêu cầu ngừng một tác vụ | Tác vụ chấm dứt ngay khi yêu cầu được gửi |
| Cleanup | Trả tài nguyên và kết thúc vòng đời công việc | Hoàn tác được mọi thay đổi đã xảy ra |

Ví dụ, một request hết hạn trong khi đang chờ ghi đơn hàng. Phía ứng dụng có thể thôi chờ, nhưng dịch vụ lưu trữ có thể đã nhận và thực hiện lệnh. Gửi lại ngay cùng một lệnh có thể tạo bản ghi trùng nếu không có khóa idempotency hoặc ràng buộc duy nhất.

Vì vậy, câu “timeout rồi” nên được hiểu là “bên gọi không nhận được kết quả thành công trong ngân sách”, không phải “chắc chắn không có gì xảy ra”.

### Cancellation là hợp tác, không phải cưỡng chế

`asyncio` chạy các coroutine trên event loop. Khi một coroutine nhường quyền điều khiển tại một điểm có thể tạm dừng, event loop mới có cơ hội chạy công việc khác và chuyển tiếp yêu cầu hủy.

```mermaid
flowchart TD
    A["Chủ sở hữu tạo Task"] --> B["Task đang chạy hoặc chờ I/O"]
    B --> C["Chủ sở hữu gọi task.cancel()"]
    C --> D["CancelledError được chuyển vào coroutine tại cơ hội xử lý"]
    D --> E["finally hoặc __aexit__ dọn tài nguyên"]
    E --> F{"Coroutine kết thúc thế nào?"}
    F -->|Truyền tiếp cancellation| G["Task kết thúc do hủy"]
    F -->|Cleanup phát sinh lỗi khác| H["Task kết thúc do lỗi"]
    G --> I["Chủ sở hữu await Task và thu hồi kết quả cuối"]
    H --> I
```

`Task.cancel()` gửi yêu cầu, thường làm `asyncio.CancelledError` được ném vào coroutine ở cơ hội tiếp theo. Nếu task đang chờ một future hoặc task khác, yêu cầu hủy thường được truyền tới đối tượng nó đang chờ. Coroutine có thể chạy `finally`, phát sinh lỗi khác hoặc thậm chí cố tình nuốt cancellation. Bởi vậy, gọi `cancel()` không tương đương với `await task` đã hoàn thành.

Giá trị trả về `True` của `cancel()` cho biết yêu cầu hủy được chấp nhận cho một task chưa hoàn tất; nó không phải bằng chứng task đã kết thúc. `task.done()` chỉ cho biết task đã kết thúc, kể cả kết thúc thành công, do lỗi hoặc do hủy. `task.cancelled()` chỉ đúng khi task thực sự kết thúc do cancellation.

## Đặt timeout cho một phạm vi công việc

### Dùng `asyncio.timeout()`

`asyncio.timeout(seconds)` là asynchronous context manager. Nó phù hợp khi muốn giới hạn một khối gồm một hoặc nhiều lệnh `await`.

```python
import asyncio


async def read_local_snapshot() -> dict[str, int]:
    # Mô phỏng I/O chậm, không truy cập dịch vụ bên ngoài.
    await asyncio.sleep(0.08)
    return {"items": 12}


async def main() -> None:
    try:
        async with asyncio.timeout(0.02):
            snapshot = await read_local_snapshot()
            print(snapshot)
    except TimeoutError:
        print("Đã hết thời gian chờ snapshot")


if __name__ == "__main__":
    asyncio.run(main())
```

Khi deadline đến, context manager yêu cầu hủy **task hiện tại**. Khi thoát khỏi context, nó chuyển cancellation do chính timeout của nó gây ra thành `TimeoutError`. Vì thế, đặt phần bắt `TimeoutError` ở **bên ngoài** `async with`.

Trong coroutine được gọi, tín hiệu để dọn dẹp vẫn là cancellation. Đừng viết logic bên trong `read_local_snapshot()` với giả định rằng nó sẽ nhận `TimeoutError` từ context manager của bên gọi.

```python
try:
    async with asyncio.timeout(0.02):
        await read_local_snapshot()
except TimeoutError:
    # Tại đây mới xử lý kết quả hết hạn của phạm vi bên trên.
    print("Không nhận được snapshot trong ngân sách")
```

Một lỗi `TimeoutError` do chính thư viện hoặc thao tác bên trong phát sinh cũng có thể đi ra cùng vị trí bắt lỗi. Khi cần phân biệt chính xác, giữ đối tượng timeout và xem `expired()`, đồng thời giữ thông tin nguyên nhân từ thư viện. Đừng đổi mọi `TimeoutError` thành một thông báo mất hết ngữ cảnh.

### Dùng `asyncio.wait_for()`

`asyncio.wait_for(awaitable, timeout)` phù hợp để giới hạn một awaitable cụ thể. Nếu truyền coroutine, hàm sẽ lên lịch coroutine đó thành task.

```python
async def load_snapshot_with_limit() -> dict[str, int]:
    return await asyncio.wait_for(read_local_snapshot(), timeout=0.02)
```

Nếu hết hạn, `wait_for()` yêu cầu hủy công việc nó đang chờ, chờ việc hủy được giải quyết rồi thường phát sinh `TimeoutError`. Từ Python 3.11, lỗi này là `TimeoutError` tích hợp sẵn.

Các hệ quả quan trọng:

- Tổng thời gian chờ có thể **lớn hơn** giá trị `timeout`, do còn phải đợi cleanup khi hủy.
- Nếu cleanup phát sinh một lỗi khác, lỗi đó có thể được truyền ra thay vì `TimeoutError`.
- Nếu coroutine bắt rồi nuốt `CancelledError` và trả về kết quả, `wait_for()` có thể trả về kết quả đó. Nó không phải cơ chế cưỡng chế giết coroutine.
- Khi bên gọi bị hủy trong lúc đang chờ `wait_for()`, công việc bên trong cũng bị yêu cầu hủy.

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Một khối xử lý có vài bước `await` | `asyncio.timeout()` |
| Một awaitable cần giới hạn riêng | `asyncio.wait_for()` |
| Nhiều tầng xử lý dùng cùng deadline | `asyncio.timeout_at()` |
| Chờ một tập task đến mốc thời gian rồi tự quyết định | `asyncio.wait()` và xử lý rõ tập pending |

`asyncio.wait(tasks, timeout=0.05)` trả về hai tập `done` và `pending`; hết thời gian không tự hủy các task pending và không phát sinh `TimeoutError`. Dùng nó mà bỏ quên `pending` sẽ để công việc chạy ngoài vòng đời dự kiến. Với Python 3.11 trở lên, truyền các task hoặc future cho `wait()`, không truyền trực tiếp một tập coroutine trần.

## Deadline chung thay vì cộng dồn nhiều timeout

Giả sử một yêu cầu chỉ được dùng tổng cộng một ngân sách cho ba bước: lấy dữ liệu, biến đổi và lưu kết quả. Nếu mỗi bước có timeout riêng bằng toàn bộ ngân sách, tổng thời gian có thể vượt xa điều bên gọi mong đợi. Retry còn làm vấn đề rõ hơn.

Deadline là một **mốc tuyệt đối trên đồng hồ đơn điệu của event loop**, không phải thời gian lịch theo múi giờ.

```python
import asyncio


async def read_input() -> str:
    await asyncio.sleep(0.02)
    return "python"


async def build_output(text: str) -> str:
    await asyncio.sleep(0.02)
    return text.upper()


async def save_output(text: str) -> str:
    await asyncio.sleep(0.02)
    return f"saved:{text}"


async def pipeline(deadline: float) -> str:
    async with asyncio.timeout_at(deadline):
        text = await read_input()
        output = await build_output(text)
        return await save_output(output)


async def main() -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 0.05

    try:
        print(await pipeline(deadline))
    except TimeoutError:
        print("Toàn bộ pipeline đã hết ngân sách")


if __name__ == "__main__":
    asyncio.run(main())
```

Dùng `loop.time()` cùng với `timeout_at()`. Không đưa `time.time()` hoặc timestamp UTC vào API này vì chúng không cùng hệ quy chiếu. Không chuyển nguyên số `loop.time()` của tiến trình này sang tiến trình khác; giao thức liên tiến trình cần quy ước deadline hoặc thời lượng còn lại riêng.

Nếu một tầng con cần giới hạn riêng, có thể đặt timeout lồng nhau, nhưng giới hạn con không làm deadline của tầng cha dài hơn. Cần ghi rõ tầng nào chuyển timeout thành kết quả nghiệp vụ, tầng nào để lỗi đi lên. Bắt lỗi quá sâu có thể làm phần còn lại tiếp tục chạy dù kết quả không còn hữu ích.

### Retry cũng phải nằm trong ngân sách

Một chính sách retry tốt trả lời đủ ba câu hỏi:

1. Chỉ retry lỗi tạm thời nào?
2. Tối đa bao nhiêu lần và nghỉ giữa các lần bao lâu?
3. Deadline chung nào bao trùm cả các lần thử và thời gian nghỉ?

Ví dụ dưới đây có tối đa ba lần thử và không bắt cancellation:

```python
import asyncio


class TemporaryReadError(Exception):
    pass


async def read_attempt(attempt: int) -> str:
    await asyncio.sleep(0.01)
    if attempt == 0:
        raise TemporaryReadError("Nguồn mô phỏng chưa sẵn sàng")
    return "ready"


async def read_with_retry(deadline: float) -> str:
    async with asyncio.timeout_at(deadline):
        for attempt in range(3):
            try:
                return await read_attempt(attempt)
            except TemporaryReadError:
                if attempt == 2:
                    raise
                await asyncio.sleep(0.01)

    raise AssertionError("Vòng lặp hữu hạn phải trả kết quả hoặc phát sinh lỗi")
```

`await asyncio.sleep()` trong phần nghỉ vẫn có thể bị hủy. Không dùng `time.sleep()` trong coroutine để backoff. Không retry `CancelledError`; đó không phải tín hiệu “thử lại ngay”. Khi thao tác có tác dụng phụ, cần cơ chế chống lặp và đối chiếu trạng thái trước khi áp dụng retry.

## `CancelledError`: dọn dẹp rồi truyền tiếp

`asyncio.CancelledError` kế thừa `BaseException`, không phải `Exception`. Điều này giúp các khối `except Exception` thông thường không vô tình nuốt yêu cầu hủy.

Mẫu cơ bản:

```python
async def operation() -> None:
    try:
        await some_async_work()
    finally:
        release_local_resources()
```

Trong đoạn minh họa trên, `some_async_work()` và `release_local_resources()` là các điểm tích hợp của ứng dụng. Nếu chỉ cần trả tài nguyên, thường không cần bắt `CancelledError` riêng. `finally` chạy khi thành công, khi lỗi thông thường và khi bị hủy.

Nếu cần ghi nhận việc hủy:

```python
async def operation() -> None:
    try:
        await some_async_work()
    except asyncio.CancelledError:
        record_cancel_requested()
        raise
    finally:
        release_local_resources()
```

`raise` không đối số truyền tiếp chính lỗi đang xử lý. Hàm ghi nhận nên nhanh, không chứa công việc dài hoặc tác dụng phụ không cần thiết. Đừng ghi cùng một lần hủy thành lỗi nghiêm trọng ở mọi tầng của ứng dụng.

### Những cách xử lý nguy hiểm

```python
# Sai: biến cancellation thành kết quả thành công giả.
try:
    await some_async_work()
except asyncio.CancelledError:
    return "ok"
```

```python
# Sai: BaseException bao gồm cả cancellation và các tín hiệu thoát khác.
try:
    await some_async_work()
except BaseException:
    return None
```

Nuốt cancellation có thể làm timeout không hoạt động như mong đợi, khiến `TaskGroup` hoặc quy trình shutdown chờ quá lâu. Chỉ xử lý việc hủy mà không truyền tiếp khi đang xây một cơ chế quản lý vòng đời có chủ đích và hiểu rõ trạng thái cancellation của task. Trong mã ứng dụng thông thường, không dùng `Task.uncancel()` như cách “sửa” lỗi do bắt sai ngoại lệ.

Phân biệt hai vị trí bắt lỗi:

- **Bên trong task bị hủy:** cleanup rồi thường `raise` tiếp.
- **Bên sở hữu đã chủ động hủy task và đang thu hồi nó:** bắt `CancelledError` từ `await task` để xác nhận kết thúc là hợp lý.

## Ví dụ hoàn chỉnh: hủy một task và đóng tài nguyên

**Kịch bản và đầu vào:** Một CLI tạo báo cáo gồm bốn phần, mỗi phần mô phỏng I/O `0.02` giây; đóng kết nối mất `0.01` giây. Bên sở hữu yêu cầu hủy một lần ngay sau khi nhận tín hiệu đã mở kết nối và bắt đầu làm việc.

Ví dụ sau mô phỏng một kết nối trong bộ nhớ. Không mở socket hoặc tệp thật. `Event` dùng để xác nhận task đã đi vào vùng làm việc trước khi bên sở hữu yêu cầu hủy, thay vì đoán bằng một khoảng `sleep()` ở bên gọi.

```python
import asyncio
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator


class MemoryConnection:
    def __init__(self) -> None:
        self.opened = False
        self.closed = False

    async def open(self) -> None:
        await asyncio.sleep(0)
        self.opened = True
        print("Đã mở kết nối mô phỏng")

    async def aclose(self) -> None:
        # Cho phép gọi lại mà không đóng tài nguyên hai lần.
        if self.closed:
            return
        await asyncio.sleep(0.01)
        self.closed = True
        self.opened = False
        print("Đã đóng kết nối mô phỏng")


@asynccontextmanager
async def memory_connection() -> AsyncIterator[MemoryConnection]:
    connection = MemoryConnection()
    try:
        await connection.open()
        yield connection
    finally:
        # Đặt cả bước open trong try để có đường dọn trạng thái mở dở.
        await connection.aclose()


async def build_report(started: asyncio.Event) -> str:
    async with memory_connection() as connection:
        assert connection.opened
        started.set()
        try:
            for part in range(4):
                await asyncio.sleep(0.02)
                print(f"Đã xử lý phần {part}")
            return "report"
        except asyncio.CancelledError:
            print("Báo cáo nhận yêu cầu hủy")
            raise


async def main() -> None:
    started = asyncio.Event()
    task = asyncio.create_task(build_report(started), name="build-report")

    await started.wait()
    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        print("Bên sở hữu đã chờ task kết thúc do hủy")

    print(f"done={task.done()}, cancelled={task.cancelled()}")


if __name__ == "__main__":
    asyncio.run(main())
```

Trong tình huống minh họa này, một yêu cầu hủy được gửi sau khi mở kết nối. Coroutine nhận cancellation, rời vùng công việc, đóng kết nối rồi mới hoàn tất. Bên gọi không chỉ gửi tín hiệu và thoát; nó `await` task để thu hồi kết quả cuối cùng.

**Đầu ra cần quan sát khi đọc luồng mã:** Kết nối được mở, báo cáo ghi nhận yêu cầu hủy, kết nối được đóng, rồi bên sở hữu xác nhận task kết thúc. Dòng cuối là `done=True, cancelled=True`; không có giá trị `report` trả thành công. Đây là kết quả của kịch bản một lần hủy và cleanup không lỗi, không phải cam kết thời gian chính xác.

**Phân tích thiết kế:**

1. `Event` thiết lập mốc sẵn sàng thật sự; một khoảng ngủ tùy ý ở bên gọi không chứng minh task đã mở tài nguyên.
2. `asynccontextmanager` bao cả bước `open()` trong `try/finally`, gom quyền sở hữu và đường dọn trạng thái mở dở vào cùng phạm vi.
3. `aclose()` chỉ đặt `closed=True` sau khi bước đóng hoàn tất và cho phép gọi lại; cờ thành công không được đặt trước một thao tác còn có thể bị gián đoạn.
4. Task truyền tiếp `CancelledError`, còn bên chủ động hủy chờ `await task`; hai vai trò không bị trộn thành một thông báo “đã hủy” quá sớm.

**Trường hợp biên:** Nếu gọi lại `aclose()` sau khi đã đóng, nhánh `if self.closed` trả ngay, không đóng hai lần. Nếu có một yêu cầu hủy mới khi đang `await` trong `aclose()`, cleanup có thể chưa xong và dòng xác nhận cuối không còn là bảo đảm đóng thành công; phải xử lý trạng thái chưa xác nhận theo chính sách tài nguyên ở phần sau.

Không suy rộng ví dụ này thành bảo đảm rằng mọi thao tác đóng tài nguyên luôn thành công. Tài nguyên thật có thể mở dở, đóng lỗi hoặc đóng rất chậm. Context manager cần tuân theo hợp đồng của thư viện: tài nguyên nào đã nhận được, bước nào có thể lặp lại, lỗi nào phải được báo lên.

## Cleanup không tự trở thành vùng không thể bị gián đoạn

`finally` bảo đảm mã dọn dẹp được đi vào trong luồng thoát thông thường của Python, nhưng không bảo đảm mọi dòng trong đó chạy đến cùng trước mọi tình huống.

- Một lần cancellation đã được ném vào coroutine không có nghĩa mọi lệnh `await` tiếp theo trong `finally` đều tự động lập tức phát sinh lại cùng lỗi. Coroutine thường có thể `await` để dọn dẹp rồi truyền tiếp lỗi ban đầu.
- Tuy nhiên, một yêu cầu hủy **mới** trong khi đang `await` cleanup có thể làm cleanup bị gián đoạn.
- Cleanup có thể phát sinh lỗi riêng, che khuất lỗi chính nếu ứng dụng không ghi nhận và xử lý có chủ đích.
- Tiến trình bị cưỡng chế chấm dứt hoặc máy bị mất điện không bảo đảm chạy `finally`.

### Thiết kế tài nguyên cho đường hủy

Ưu tiên các thuộc tính sau:

**Phạm vi sở hữu rõ ràng.** Nơi tạo hoặc mượn tài nguyên chịu trách nhiệm trả nó. Dùng `with` hoặc `async with` thay vì nhớ gọi `close()` ở mọi nhánh `return`.

**Cleanup có thể lặp lại.** Đóng hai lần không được làm hỏng tài nguyên khác. Nếu cần nhiều lần thử đóng, trạng thái “đã đóng” chỉ nên được xác nhận khi thao tác đóng thực sự hoàn tất, không đặt cờ thành công quá sớm.

**Đường dọn trạng thái nhận tài nguyên dở dang.** Nếu mở kết nối gồm nhiều bước, việc hủy ở bước giữa không được làm rò phần đã nhận. Dùng context manager sẵn có của thư viện khi có thể, thay vì tự dựng lại toàn bộ giao thức quản lý tài nguyên.

**Cleanup ngắn và có giới hạn.** Không bắt đầu một công việc nghiệp vụ mới trong `finally`. Nếu đóng kết nối có thể chờ lâu, xác định ngân sách đóng và cơ chế đóng cưỡng bức hoặc loại kết nối khỏi pool mà thư viện hỗ trợ.

**Lỗi cleanup có ý nghĩa vận hành.** Khi không thể rollback hoặc trả kết nối an toàn, đừng đưa kết nối đó lại pool như thể vẫn khỏe. Ghi nhận đủ để chẩn đoán nhưng không ghi bí mật, thông tin xác thực hoặc toàn bộ dữ liệu nhạy cảm.

Một timeout bao quanh riêng bước `aclose()` có thể giới hạn phần chờ của bước đó, nhưng không giải quyết được mọi trường hợp tài nguyên không hợp tác. Khi cleanup hết hạn, phải biết tài nguyên được bỏ đi, được thu hồi bởi tầng nào, hoặc cần phục hồi sau khởi động. Không chỉ bắt lỗi rồi tuyên bố “đã dọn xong”.

### Lock, semaphore và hàng đợi

Ưu tiên cú pháp quản lý phạm vi:

```python
async with lock:
    await update_shared_state()
```

Nếu bị hủy khi đang **chờ lấy** lock, coroutine chưa sở hữu lock nên không được tự ý `release()`. Nếu đã vào `async with`, việc thoát context quản lý việc thả lock. Semaphore cũng có cách dùng theo phạm vi tương tự. Tuy nhiên, tự động thả lock không khôi phục trạng thái dữ liệu bị sửa một nửa; hãy thiết kế việc cập nhật có tính nguyên tử về mặt nghiệp vụ hoặc có rollback phù hợp.

Với `asyncio.Queue`, chỉ gọi `task_done()` sau khi `get()` đã trả về một phần tử:

```python
item = await queue.get()
try:
    await process_item(item)
finally:
    queue.task_done()
```

Đây chỉ là **kế toán hàng đợi trong bộ nhớ**: một lần `get()` đã được đối ứng bằng một lần `task_done()`. Nó không chứng minh `process_item()` thành công. Nếu bị hủy giữa chừng, ứng dụng vẫn phải quyết định bỏ phần tử, đưa lại hàng đợi, ghi lỗi hay dùng một hàng đợi bền vững. Với broker thật, thời điểm ACK/NACK phải theo hợp đồng của broker; không suy ra từ `task_done()`.

## Ai tạo task thì phải quản lý vòng đời của nó

Một nguồn rò rỉ phổ biến không phải rò bộ nhớ trực tiếp mà là task chạy lâu hơn phạm vi tạo ra nó:

```python
# Nguy hiểm nếu không có chủ sở hữu nào khác quản lý task này.
async def handle_request() -> str:
    asyncio.create_task(write_audit_record())
    return "accepted"
```

Khi request kết thúc, timeout hoặc bị hủy, task được tạo bằng `create_task()` không tự động trở thành công việc con có vòng đời gắn với request. Ứng dụng phải giữ tham chiếu, thu hồi lỗi và quyết định ai chờ nó khi shutdown. Event loop chỉ giữ tham chiếu yếu tới task; không dựa vào việc gọi `create_task()` rồi bỏ kết quả để bảo đảm công việc hoàn tất.

### Dùng `TaskGroup` cho công việc cùng vòng đời

Khi một tác vụ cha cần hai nhánh cùng hoàn tất, `TaskGroup` giúp quản lý phạm vi rõ ràng:

```python
import asyncio


async def stage(name: str, steps: int) -> str:
    try:
        for _ in range(steps):
            await asyncio.sleep(0.02)
        return name
    finally:
        # Ở đây chỉ mô phỏng trả trạng thái cục bộ, không có I/O ngoài.
        print(f"Kết thúc nhánh {name}")


async def run_batch() -> tuple[str, str]:
    async with asyncio.timeout(0.05):
        async with asyncio.TaskGroup() as group:
            first = group.create_task(stage("first", 2))
            second = group.create_task(stage("second", 5))
        return first.result(), second.result()


async def main() -> None:
    try:
        print(await run_batch())
    except TimeoutError:
        print("Lô công việc đã hết hạn; các nhánh đã rời phạm vi group")


if __name__ == "__main__":
    asyncio.run(main())
```

Timeout ở ngoài bao trùm vòng đời cả nhóm. Khi task cha bị hủy trong lúc ở trong group, group yêu cầu các nhánh còn chạy bị hủy và chờ chúng kết thúc trước khi thoát. Một nhánh có thể đã hoàn thành trước đó; không cần và không thể “hủy kết quả quá khứ” của nó.

Nếu một nhánh phát sinh lỗi thông thường, `TaskGroup` yêu cầu hủy các nhánh còn lại, chờ chúng kết thúc rồi thường phát sinh `ExceptionGroup` chứa lỗi. Nếu đặt một timeout riêng **bên trong một nhánh** và để `TimeoutError` thoát ra, lỗi đó là lỗi của nhánh và có thể nằm trong `ExceptionGroup`, không phải `TimeoutError` trần ở ngoài. Chọn ranh giới timeout theo phạm vi nghiệp vụ, đừng chỉ đổi vị trí `try/except` đến khi không còn thấy lỗi.

Với `asyncio.gather()`, mặc định một lỗi được truyền ra không có nghĩa mọi nhánh khác đã bị hủy. Đừng thay `TaskGroup` bằng `gather()` rồi mặc định có cùng bảo đảm quản lý lỗi và vòng đời.

## `shield()` bảo vệ công việc, không bảo vệ người đang chờ

`asyncio.shield(awaitable)` ngăn cancellation của bên đang chờ tự động truyền vào awaitable được che chắn. Nó **không** khiến bên chờ miễn nhiễm với cancellation: bên chờ vẫn nhận `CancelledError`.

Ví dụ về ý nghĩa, không phải mẫu dùng mặc định:

```text
request task ── await shield(commit task)
      │                       │
      └── bị hủy              └── có thể vẫn tiếp tục chạy
```

Chỉ cân nhắc shield cho công việc rất ngắn có lý do phải hoàn tất độc lập, và khi đã có chủ sở hữu quản lý nó:

- Giữ tham chiếu mạnh tới task bên trong.
- Có nơi nhận kết quả hoặc ngoại lệ của task đó.
- Có chính sách chờ và thu hồi khi ứng dụng tắt.
- Có cách đối chiếu tác dụng phụ nếu bên gọi đã biến mất.

Không bọc mọi truy vấn bằng shield để “chống timeout”. Ví dụ, `wait_for(shield(task), timeout=0.05)` có thể làm bên gọi hết thời gian chờ trong khi `task` vẫn chạy. Timeout khi ấy chỉ giới hạn chờ của bên gọi, không giới hạn vòng đời công việc bên trong. Gọi trực tiếp `task.cancel()` vẫn có thể hủy task được shield; shield không phải khóa bất tử.

Tương tự, `shield()` quanh `aclose()` không tự bảo đảm cleanup đã xong trước khi bên ngoài thoát. Nếu phải dùng cơ chế này, việc giữ task cleanup và có chủ sở hữu chờ nó là phần thiết kế bắt buộc, không phải chi tiết có thể bỏ qua.

## Những gì timeout của `asyncio` không làm được

### Không ngắt được đoạn CPU đang chiếm event loop

Một vòng lặp CPU không nhường quyền sẽ ngăn event loop xử lý deadline đúng lúc:

```python
# Ví dụ phản diện: không có điểm nhường quyền trong khối tính toán.
async def calculate_badly() -> int:
    total = 0
    for value in range(100_000):
        total += value * value
    return total
```

Chỉ thêm `async def` không biến phép tính thành công việc có thể bị hủy kịp thời. Với lượng việc nhỏ, có thể chia lô hữu hạn và nhường quyền có chủ đích:

```python
async def calculate_in_chunks() -> int:
    total = 0
    for batch in range(10):
        start = batch * 10_000
        for value in range(start, start + 10_000):
            total += value * value
        await asyncio.sleep(0)
    return total
```

Nhường quyền không làm thuật toán nhanh hơn và không thay thế việc chọn kiến trúc phù hợp. Tính toán nặng có thể cần tiến trình hoặc hệ thống worker riêng; vẫn phải thiết kế giới hạn, đường kết thúc và quản lý kết quả của nó.

### Không giết thread đang chạy

`asyncio.to_thread()` giúp chuyển một hàm đồng bộ chặn I/O ra khỏi event loop. Hủy task đang chờ kết quả thread không cưỡng chế dừng hàm đã chạy trong thread đó.

Vì thế, một hàm gọi driver đồng bộ cần timeout ở cấp driver hoặc cơ chế dừng hợp tác riêng, chẳng hạn một cờ dừng mà hàm định kỳ kiểm tra. Nếu thư viện đang chặn trong một lời gọi không hỗ trợ timeout, chỉ hủy coroutine bên ngoài không chữa được điều đó. Các thread còn chạy cũng có thể làm quá trình kết thúc ứng dụng phải đợi.

Đừng thả lock, đóng tệp hoặc tái sử dụng kết nối mà thread vẫn đang sử dụng chỉ vì coroutine chờ nó đã bị hủy. Quyền sở hữu tài nguyên phải bao phủ **công việc thực sự**, không chỉ bao phủ phần `await`.

### Không bảo đảm hoàn tác tác dụng phụ từ xa

Khi hủy một lời gọi HTTP hoặc truy vấn cơ sở dữ liệu, kết quả cuối cùng phụ thuộc client, driver, giao thức và phía server. Có thể có trường hợp bên gọi không biết thao tác đã được áp dụng hay chưa.

Với dữ liệu quan trọng, cần kết hợp:

- Transaction và rollback theo hợp đồng của thư viện cơ sở dữ liệu.
- Khóa idempotency hoặc mã thao tác duy nhất.
- Tra cứu trạng thái sau một kết quả không xác định.
- Cơ chế bù trừ có chủ đích nếu nghiệp vụ trải qua nhiều hệ thống.

Rollback cũng là một thao tác có thể lỗi hoặc bị gián đoạn. Không trả một kết nối có trạng thái không rõ ràng về pool chỉ vì đã thử rollback.

## Áp dụng vào vòng đời ứng dụng Python

### Công cụ dòng lệnh

Một CLI bất đồng bộ nên có một điểm vào quản lý vòng đời, thường là `asyncio.run(main())`. Dọn tài nguyên trong phạm vi coroutine và context manager, không chỉ đặt cleanup sau lời gọi `asyncio.run()` vì mã đó không sở hữu đầy đủ tài nguyên bên trong event loop.

Phân biệt “người dùng yêu cầu dừng” với “thao tác lỗi”. Nếu cần trả mã thoát riêng cho timeout hoặc ngắt từ bàn phím, chuyển đổi ở tầng CLI sau khi đường dọn dẹp đã được thực hiện. Không bắt `BaseException` để biến mọi trường hợp dừng thành mã thành công.

### Dịch vụ ASGI hoặc WSGI

Với ASGI, đặt deadline cho request theo ngân sách đầu-cuối, rồi dùng timeout của HTTP client hoặc driver cho từng thao tác. Timeout kết nối, timeout đọc dữ liệu và timeout toàn bộ request là các phạm vi khác nhau, không thay thế hoàn toàn cho nhau.

Client đóng kết nối không đồng nghĩa mọi framework hoặc máy chủ đều tự động hủy toàn bộ công việc nghiệp vụ. Kiểm tra hợp đồng của framework, server và middleware đang dùng. Công việc bắt đầu ngoài request phải thuộc một vòng đời ứng dụng hoặc hệ thống job rõ ràng.

Với WSGI đồng bộ, timeout của worker hoặc reverse proxy không tạo ra các điểm cancellation của `asyncio` trong mã đồng bộ. Dù máy chủ có chính sách dừng worker, vẫn phải tính tới transaction đang dở và khả năng thao tác từ xa đã thành công.

### Worker nền và shutdown

Một quy trình tắt có thứ tự thường gồm:

1. Ngừng nhận công việc mới và ngừng tạo task mới.
2. Cho công việc đang chạy một khoảng chờ hoàn tất tự nhiên có giới hạn.
3. Yêu cầu hủy các task do thành phần đó sở hữu mà vẫn chưa kết thúc.
4. Chờ chúng kết thúc, thu hồi lỗi và ghi nhận task còn mắc kẹt.
5. Sau đó mới đóng các pool hoặc client dùng chung, nếu chính sách hệ thống cho phép.

Không đóng pool trước rồi mới để các task đang dùng pool chạy cleanup như thể tài nguyên vẫn còn nguyên. Không gọi `cancel()` lên mọi task trong event loop một cách mù quáng: đó có thể là task của server, framework hoặc thư viện mà thành phần hiện tại không sở hữu.

Cần có ngân sách riêng cho shutdown và biết cơ chế cuối cùng khi nó hết hạn. Một task không hợp tác không thể bị cưỡng chế dừng an toàn chỉ bằng các API cancellation của `asyncio`. Nếu hạ tầng cuối cùng buộc phải kết thúc tiến trình, việc phục hồi sau khởi động và đối chiếu trạng thái phải được thiết kế từ trước.

## Chẩn đoán timeout và cancellation

Đo thời gian bằng đồng hồ đơn điệu và ghi nhận cả **lúc yêu cầu dừng** lẫn **lúc công việc thực sự kết thúc**. Khoảng chênh lệch giúp nhận ra cleanup chậm hoặc công việc không hợp tác.

Những thông tin hữu ích gồm:

- Tên thao tác và tên task có ý nghĩa.
- Mã request hoặc mã job để nối các sự kiện.
- Deadline hoặc ngân sách được cấp, thời gian đã dùng và tầng hết hạn.
- Công việc kết thúc thành công, lỗi, timeout hay bị hủy từ bên ngoài.
- Cleanup hoàn tất, lỗi hay không xác định; còn task nào chưa thu hồi.

Không dựa vào thứ tự chính xác của các dòng `print()` giữa task để chứng minh tính đúng đắn. Lập lịch phụ thuộc hệ thống và thời điểm event loop được chạy. Trong kiểm thử, dùng `Event` hoặc primitive đồng bộ thích hợp để điều khiển các mốc, chỉ dùng timeout như hàng rào tránh bài kiểm thử chờ vô hạn. Các ví dụ trong bài là mã tham khảo ngoại tuyến, không phải yêu cầu chạy thử trực tiếp trên một dịch vụ đang hoạt động.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| Đặt timeout nhưng ứng dụng vẫn treo | Mã CPU hoặc I/O đồng bộ chặn event loop | Chia lô CPU hữu hạn có điểm nhường quyền; chuyển I/O chặn ra thread phù hợp và đặt timeout ở driver |
| Hết timeout nhưng vẫn có ghi dữ liệu | Cancellation không hoàn tác tác dụng phụ | Dùng lại mã idempotency cho cùng ý định, transaction theo driver và tra cứu trạng thái trước khi gửi lại |
| Gọi `cancel()` rồi tài nguyên còn mở | Không chờ task kết thúc hoặc cleanup chưa xong | Chủ sở hữu `await task`; chỉ xác nhận đã đóng khi cleanup thành công, báo lỗi hoặc trạng thái chưa rõ nếu thất bại |
| `wait_for()` chờ lâu hơn con số cấu hình | Đang chờ việc hủy và dọn dẹp hoàn tất | Đo riêng mốc yêu cầu hủy và hoàn tất; cấp ngân sách cleanup và đường xử lý khi đóng chưa xong |
| Shutdown không kết thúc | Nuốt `CancelledError`, thread còn chạy hoặc task không có chủ | `raise` lại cancellation, chờ các task do mình sở hữu trong group/registry và dùng cơ chế dừng hợp tác cho thread |
| Queue đã `join()` nhưng công việc bị mất | Nhầm `task_done()` với xử lý nghiệp vụ thành công | Ghép đúng một `task_done()` cho mỗi `get()` thành công; ghi trạng thái xử lý và quyết định retry/ACK riêng |
| Timeout chỉ làm request dừng chờ | Dùng shield hoặc tạo task tách rời | Bỏ shield nếu phải dừng cùng request; nếu tiếp tục, giao quyền sở hữu và thu hồi kết quả cho vòng đời ứng dụng/job |
| Một lỗi timeout xuất hiện trong `ExceptionGroup` | Timeout nằm trong một task con của group | Dùng xử lý nhóm lỗi theo loại ở ranh giới group; nếu cần deadline chung, đặt timeout ngoài cả group |

## Bài thực hành

Các bài độc lập dưới đây chỉ yêu cầu phân tích hoặc viết phác thảo trên giấy; không chạy mã, gọi API hay thao tác lên dịch vụ thật. Làm theo thứ tự từ xác định hành vi, xử lý ngoại lệ đến thiết kế vòng đời.

### Bài 1: thời gian vượt timeout

Một thao tác mô phỏng chờ `0.20` giây. Bên gọi dùng `wait_for(operation_task, timeout=0.05)`. Khi bị hủy, thao tác dành khoảng `0.03` giây để đóng tài nguyên rồi truyền tiếp `CancelledError`.

- Bên gọi có được bảo đảm nhận lỗi đúng tại giây `0.05` không?
- Cần ghi nhận mốc nào để biết phần chờ thêm nằm ở đâu?

**Đầu ra:** Một dòng thời gian gồm lúc bắt đầu, mốc hết ngân sách và lúc task kết thúc; ghi rõ phần thời gian nào chỉ là xấp xỉ.

### Bài 2: timeout mỗi bước

Một request có ngân sách tổng `0.30` giây. Nó làm ba bước tuần tự, mỗi bước có `wait_for(step_task, timeout=0.30)`. Không bước nào bị timeout riêng nhưng tổng xử lý mất `0.60` giây.

- Thiết kế này có giữ đúng ngân sách request không?
- Nên đặt deadline ở phạm vi nào?

**Đầu ra:** Phác thảo luồng ba bước với `deadline = loop.time() + 0.30`, chỉ rõ vị trí `timeout_at()` và nơi nhận `TimeoutError`; không cần thân hàm mô phỏng.

### Bài 3: nuốt cancellation

Một worker bắt `CancelledError`, in “đã hủy” rồi tiếp tục xử lý phần tiếp theo trong vòng lặp hữu hạn. Thành phần quản lý đã gọi `cancel()` và đang chờ worker thoát.

- Dòng log có chứng minh worker đã dừng không?
- Cần sửa đường xử lý ngoại lệ thế nào nếu worker phải dừng theo yêu cầu?

**Đầu ra:** Viết lại đường xử lý gồm ghi nhận hủy, trả tài nguyên và truyền tiếp lỗi; nêu hành động tiếp theo của chủ sở hữu để xác nhận kết thúc.

### Bài 4: kết quả không xác định

Trong một tình huống giả định, client hết hạn khi chờ API tạo đơn hàng. Nó chưa nhận được mã đơn, nhưng đã lưu mã thao tác `order-042`. Sau đó người dùng bấm gửi lại. Chỉ phân tích trạng thái này, không gọi API.

- Có thể kết luận lần đầu chưa tạo đơn không?
- Thông tin hoặc cơ chế nào giúp tránh tạo hai đơn?

**Đầu ra:** Lập bảng ba nhánh: tra cứu thấy đã thành công, xác nhận chưa áp dụng, và vẫn chưa xác định. Với mỗi nhánh, nêu có gửi lại không và cách dùng mã `order-042`.

### Bài 5: task được che chắn

Một request chờ `wait_for(shield(task), timeout=0.05)`; task gồm bốn bước I/O mô phỏng, mỗi bước `0.02` giây. Thời gian chờ hết, request trả về, còn `task` vẫn chạy. Không có thành phần nào giữ và thu hồi kết quả của task.

- Timeout đã giới hạn điều gì và chưa giới hạn điều gì?
- Vì sao chỉ thêm `shield()` chưa phải một thiết kế cleanup hoàn chỉnh?

**Đầu ra:** Đề xuất hai phương án: công việc phải dừng cùng request và công việc được phép tiếp tục. Với phương án thứ hai, chỉ rõ nơi giữ tham chiếu, nhận lỗi/kết quả và chờ task trong ngân sách shutdown riêng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Mốc bắt đầu là `t=0`; ngân sách hết quanh `t=0.05`; cleanup thêm khoảng `0.03` nên task có thể kết thúc quanh `t=0.08` hoặc lâu hơn do lập lịch. Không được bảo đảm lỗi đúng tại `0.05`: `wait_for()` còn chờ việc hủy được giải quyết. Ghi riêng thời điểm yêu cầu hủy và thời điểm task hoàn tất để phân biệt chờ nghiệp vụ với chờ cleanup.
2. **Bài 2:** Thiết kế cũ sai ngân sách tổng vì cấp lại `0.30` cho mỗi bước. Tạo deadline một lần bằng `loop.time() + 0.30`, đặt cả ba lần `await` tuần tự trong cùng `async with asyncio.timeout_at(deadline)`, bắt `TimeoutError` bên ngoài context. Giới hạn riêng của bước con nếu có chỉ được thu hẹp ngân sách, không dời deadline cha; cleanup vẫn có thể làm thời gian thoát vượt mốc này.
3. **Bài 3:** Đặt công việc trong `try`, dùng `except asyncio.CancelledError` để ghi nhận ngắn rồi `raise`, và trả tài nguyên trong `finally` hoặc context manager. Không chuyển sang phần tiếp theo của vòng lặp sau khi đã nhận yêu cầu dừng. Chủ sở hữu phải `await worker_task` và xử lý kết thúc do hủy, vì log “đã hủy” không chứng minh task đã kết thúc hay tài nguyên đã được trả.
4. **Bài 4:** Bảng quyết định sau chỉ áp dụng nếu API có hợp đồng chống trùng và tra cứu theo mã thao tác; nếu chưa có, phải làm rõ hợp đồng trước khi tự động gửi lại.

   | Kết quả tra cứu | Hành động | Mã thao tác |
   | --- | --- | --- |
   | Đã thành công | Lấy lại mã đơn/kết quả, không tạo đơn mới | Tra cứu bằng `order-042` |
   | Xác nhận chưa áp dụng | Có thể gửi lại theo chính sách retry hữu hạn và hợp đồng API | Vẫn dùng `order-042` cho cùng ý định |
   | Vẫn chưa xác định | Giữ trạng thái chờ đối chiếu, không tạo một yêu cầu mới mù quáng | Giữ `order-042` để tiếp tục đối chiếu |

   Timeout chỉ nói client không nhận được kết quả đúng hạn; idempotency và ràng buộc duy nhất mới giúp tránh tạo hai đơn cho cùng ý định.
5. **Bài 5:** Timeout đang giới hạn phần chờ của request, không giới hạn công việc bên trong shield. Nếu task phải dừng cùng request, bỏ shield và gắn công việc vào phạm vi do request sở hữu, dùng `TaskGroup` khi có nhiều nhánh; chờ cleanup trước khi thoát. Nếu cho phép tiếp tục, giao task cho thành phần vòng đời ứng dụng giữ tham chiếu mạnh, thu hồi kết quả/lỗi và chờ trong ngân sách shutdown hữu hạn; khi hết ngân sách phải ghi trạng thái chưa xong và có chính sách phục hồi, không tuyên bố đã dọn xong. Shield một mình không cung cấp các trách nhiệm đó.

</details>

## Câu hỏi tự kiểm tra

1. Khi `asyncio.timeout()` tự làm hết hạn phạm vi, coroutine bên trong nhận lỗi gì và bên ngoài context bắt lỗi gì? Vì sao không bắt `TimeoutError` ngay bên trong để thay cho cleanup?
2. `cancel()` trả `True`, `done()` trả `True` và `cancelled()` trả `True` có đồng nghĩa không?
3. Vì sao `except Exception` thường không nuốt `asyncio.CancelledError`, còn `except BaseException` lại có thể gây vấn đề?
4. Khi `asyncio.wait(tasks, timeout=0.05)` trả về một tập `pending` khác rỗng, ai phải quyết định giữ, hủy và chờ các task đó?
5. Một coroutine đã đi vào `finally` và đang `await aclose()`. Điều gì có thể xảy ra nếu nhận một yêu cầu hủy mới, và cờ “đã đóng” nên được đặt lúc nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Bên trong thường nhận `CancelledError`; context chuyển cancellation do timeout của chính nó gây ra thành `TimeoutError` khi thoát. Vì chuyển đổi xảy ra ở ranh giới context, cleanup bên trong phải xử lý đường hủy và việc bắt `TimeoutError` của phạm vi đặt bên ngoài.
2. Không. `cancel()` trả `True` là chấp nhận yêu cầu với task chưa xong; `done()` gồm cả thành công, lỗi và hủy; `cancelled()` chỉ đúng khi task thực sự kết thúc do cancellation. Vì vậy gửi tín hiệu chưa phải xác nhận kết thúc.
3. `CancelledError` kế thừa `BaseException`, không kế thừa `Exception`. Bắt `BaseException` rồi trả kết quả có thể nuốt cả cancellation và các tín hiệu thoát khác, làm cơ chế timeout/shutdown sai lệch; cleanup rồi truyền tiếp lỗi thích hợp.
4. Thành phần sở hữu các task phải quyết định và quản lý chúng. `wait()` không tự hủy `pending` khi hết thời gian và không ném `TimeoutError` cho tình huống đó, nên bỏ tập pending là bỏ quên vòng đời công việc.
5. Yêu cầu hủy mới có thể ngắt lần `await` cleanup; vào `finally` không đồng nghĩa đóng đã hoàn tất. Chỉ đặt cờ sau khi thao tác đóng được xác nhận thành công để không che trạng thái tài nguyên còn mở hoặc chưa xác định.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ rõ phiên bản tối thiểu Python 3.11 cho `timeout()`, `timeout_at()` và `TaskGroup`.
- [ ] Mỗi luồng nhiều bước dùng chung deadline từ `loop.time()`, không cấp lại toàn bộ ngân sách ở từng bước hoặc retry.
- [ ] Phân biệt được timeout của phạm vi với lỗi timeout do thư viện con phát sinh; không xóa nguyên nhân gốc.
- [ ] Các khối bắt `CancelledError` dọn dẹp rồi truyền tiếp, trừ vị trí chủ sở hữu đang thu hồi task đã chủ động hủy.
- [ ] Mỗi task được tạo có chủ sở hữu giữ tham chiếu và nhận kết quả/lỗi; không bỏ qua tập `pending` của `wait()`.
- [ ] Cleanup bao phủ tài nguyên mở dở, có quy tắc gọi lại và không đặt cờ đóng thành công trước khi hoàn tất.
- [ ] Đã xét yêu cầu hủy mới hoặc lỗi trong cleanup; trạng thái chưa xác nhận không bị báo thành “đã dọn xong”.
- [ ] Mọi trường hợp dùng shield hoặc thread đều nêu rõ công việc nào có thể tiếp tục và ai thu hồi khi shutdown.
- [ ] Thao tác có tác dụng phụ dùng hợp đồng chống trùng/đối chiếu trạng thái; `task_done()` không bị coi là ACK nghiệp vụ.
- [ ] Bài thực hành hữu hạn, dùng dữ kiện mô phỏng và không đòi hỏi chạy trên dịch vụ thật hay dựa vào thời gian chính xác.

## Điểm cần nhớ

Timeout đặt chính sách chờ; cancellation là yêu cầu hợp tác; cleanup kết thúc việc sở hữu tài nguyên. Ba cơ chế phối hợp với nhau nhưng không thay thế nhau.

Dùng timeout theo đúng phạm vi nghiệp vụ, chia sẻ deadline cho công việc nhiều bước, để `CancelledError` truyền tiếp sau cleanup và luôn biết ai chờ task kết thúc. Khi công việc vượt ra khỏi event loop, đặc biệt là thread, cơ sở dữ liệu hoặc dịch vụ từ xa, phải dựa thêm vào timeout ở tầng thực hiện, idempotency và quy trình phục hồi. Một ứng dụng đáng tin cậy không chỉ xử lý đường thành công mà còn biết trạng thái nào đã xác nhận và trạng thái nào vẫn chưa xác định sau khi dừng chờ.

## Tài liệu tham khảo

- [Python — Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra cứu task cancellation, `TaskGroup`, timeout, `wait_for()`, `wait()` và `shield()` cùng khác biệt về vòng đời.
- [Python — contextlib.asynccontextmanager](https://docs.python.org/3/library/contextlib.html#contextlib.asynccontextmanager): Tra cứu cách bao tài nguyên bất đồng bộ trong context manager và bảo đảm đường cleanup bằng `try/finally`.
- [Python — asyncio Queues](https://docs.python.org/3/library/asyncio-queue.html): Tra cứu hợp đồng `get()`, `task_done()` và `join()` để phân biệt kế toán hàng đợi với kết quả xử lý nghiệp vụ.
