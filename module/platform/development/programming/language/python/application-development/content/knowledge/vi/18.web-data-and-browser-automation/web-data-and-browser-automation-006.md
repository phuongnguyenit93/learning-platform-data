# Tích hợp dữ liệu thu thập với timeout, giới hạn dung lượng, rate limit, hủy công việc và kết quả từng phần

> **Trọng tâm bài học:** Thiết kế một công việc thu thập có ngân sách thời gian, byte và tốc độ, đồng thời công bố chính xác phần kết quả đã lưu khi công việc phải dừng. **Nguyên tắc cốt lõi:** Chỉ coi bản ghi là thành công sau khi xác thực và commit; timeout, hủy hoặc chạm giới hạn không biến dữ liệu đang tải dở thành kết quả hợp lệ.

## Mục tiêu học tập

- Phân biệt timeout từng giai đoạn, deadline toàn công việc, concurrency và rate limit bằng phạm vi chúng kiểm soát.
- Thiết kế hàng đợi hữu hạn và bộ đếm byte dùng chung để giới hạn công việc đang chạy lẫn dữ liệu được tiếp nhận.
- Áp dụng hủy có dọn dẹp tài nguyên mà vẫn giữ nguyên ý nghĩa của các bản ghi đã commit.
- Xây dựng phản hồi tiến độ tách biệt trạng thái job, lỗi đầu vào và mức độ đầy đủ của tập kết quả.
- Kiểm chứng các ranh giới timeout, dung lượng và ghi dữ liệu bằng fixture ngoại tuyến, không phụ thuộc thứ tự hoàn thành.

Dữ liệu web không nên đi thẳng từ một lần tải vào bảng nghiệp vụ. Một nguồn có thể chậm, trả về nội dung lớn hơn dự kiến hoặc ngừng phục vụ giữa chừng. Người dùng cũng có thể hủy công việc sau khi một số bản ghi đã được lưu. Ứng dụng Python cần quy định rõ phần nào được tiếp nhận, khi nào phải dừng và kết quả nào còn dùng được sau khi dừng.

Bài học này xây dựng một đường ống thu thập có giới hạn để tích hợp vào công cụ dòng lệnh, tác vụ nền hoặc dịch vụ web. Trọng tâm là kiểm soát vòng đời công việc, không phải cách chọn trang để thu thập. Tất cả ví dụ dùng nguồn giả lập trong bộ nhớ, không gửi yêu cầu mạng và không điều khiển trang thật. Khi áp dụng vào một nguồn được phép truy cập, phải giữ nguyên các giới hạn đã được chủ nguồn chấp thuận; timeout hay cơ chế thử lại không phải lý do để vượt hạn mức hoặc quyền truy cập.

## 1. Xác định hợp đồng của một công việc thu thập

Giả sử một tác vụ nền nhận danh sách mã dữ liệu từ bộ fixture nội bộ. Mỗi mã tương ứng một tài liệu JSON nhỏ. Ứng dụng cần xác thực tài liệu, lưu bản ghi hợp lệ và hiển thị tiến độ cho người gọi.

Trước khi chọn thư viện HTTP hoặc tự động hóa trình duyệt, cần trả lời:

- Đầu vào gồm những mã nào? Mã có duy nhất trong cùng một công việc không?
- Một bản ghi chỉ được coi là thành công sau khi tải xong, xác thực xong hay sau khi giao dịch lưu trữ đã commit?
- Giới hạn áp dụng cho từng phản hồi, cho tổng công việc và cho số công việc đồng thời là bao nhiêu?
- Khi một đầu vào lỗi, tiếp tục các đầu vào độc lập hay dừng toàn bộ?
- Khi hết thời gian hoặc bị hủy, kết quả đã lưu có được trả cho người dùng không?

Một hợp đồng thực dụng là: **mỗi đầu vào được commit độc lập; thành công chỉ được công bố sau khi commit; công việc bị dừng không làm mất các bản ghi đã commit**. Một tài liệu JSON đang tải dở không được coi là bản ghi hợp lệ.

```mermaid
flowchart TD
    A["Danh sách đầu vào hữu hạn"] --> B["Hàng đợi có giới hạn"]
    B --> C["Nhóm worker cố định"]
    C --> D["Chờ bộ điều tiết tốc độ dùng chung"]
    D --> E["Mở nguồn và đọc từng khối"]
    E --> F{"Byte còn trong ngân sách?"}
    F -->|Có| G["Xác thực tài liệu hoàn chỉnh"]
    G --> H["Commit kết quả và trạng thái đầu vào"]
    H --> I["Công bố tiến độ và kết quả đã lưu"]
    F -->|Vượt trần phản hồi| J["Ghi lỗi đầu vào và đóng phản hồi"]
    F -->|Hết ngân sách job| K["Dừng nhận dữ liệu mới và đóng tài nguyên"]
    E -->|Timeout đầu vào| J
    C -->|Hủy hoặc hết deadline job| K
    J --> H
    K --> I
```

Sơ đồ là luồng xử lý khái quát: kiểm tra byte lặp lại sau mỗi khối, còn xác thực chỉ bắt đầu sau EOF. Nhánh ghi lỗi commit trạng thái lỗi, không commit nội dung chưa hợp lệ. Nhánh dừng job chỉ công bố những gì đã commit và các đầu vào còn thiếu.

Không đồng nhất bốn khái niệm sau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Timeout | Khoảng thời gian cho phép một giai đoạn chờ | Mỗi lần đọc chờ tối đa 0,08 giây trong fixture |
| Deadline | Thời điểm công việc không được tiếp tục quá | Tổng công việc tối đa 3 giây trong fixture |
| Concurrency | Số hoạt động cùng tồn tại | Hai worker xử lý tối đa hai đầu vào cùng lúc |
| Rate limit | Tốc độ bắt đầu hoạt động theo thời gian | Khoảng cách tối thiểu giữa hai lần mở nguồn là 0,05 giây |

Hai worker không có nghĩa là hai yêu cầu mỗi giây. Nếu mỗi lần xử lý rất nhanh, hai worker vẫn có thể tạo ra nhiều yêu cầu trong một giây nếu không có bộ điều tiết tốc độ riêng.

## 2. Thiết kế ngân sách thời gian và dung lượng

### 2.1. Timeout theo giai đoạn và deadline toàn công việc

Một timeout đọc thường giới hạn thời gian chờ dữ liệu ở một lần đọc, không giới hạn toàn bộ thời gian tải. Một nguồn cứ trả thêm một ít dữ liệu trước khi timeout hết hạn có thể giữ kết nối lâu hơn nhiều so với dự kiến. Vì vậy cần nhiều lớp giới hạn:

1. **Mở nguồn:** giới hạn thao tác kết nối hoặc lấy phản hồi ban đầu.
2. **Đọc:** giới hạn từng lần chờ một khối dữ liệu.
3. **Xử lý một đầu vào:** giới hạn tổng thời gian đợi rate limit, mở nguồn, đọc và xác thực đầu vào đó.
4. **Toàn công việc:** giới hạn cả thời gian xếp hàng, xử lý và lưu kết quả.

Trong thư viện HTTP thật, “connect timeout” không nhất thiết bao gồm thời gian chờ connection pool, DNS, TLS hay toàn bộ phần header. Phải đối chiếu ý nghĩa của từng tùy chọn thư viện với hợp đồng của ứng dụng. Trong ví dụ bên dưới, `open_timeout` chỉ là thời gian cho thao tác mở nguồn giả lập.

Dùng đồng hồ đơn điệu cho khoảng thời gian và deadline trong cùng tiến trình. Không lấy hiệu các mốc giờ lịch để đo timeout vì đồng hồ hệ thống có thể được điều chỉnh. Nếu thư viện nhận deadline tuyệt đối, truyền phần thời gian còn lại thay vì cấp lại toàn bộ ngân sách cho từng lần thử.

Timeout bất đồng bộ cũng không cưỡng chế ngắt mọi đoạn mã Python. Một hàm phân tích dữ liệu chạy CPU quá lâu hoặc một lời gọi đồng bộ chặn event loop có thể khiến việc hủy bị trễ. Giới hạn kích thước đầu vào giúp giảm rủi ro này; xử lý CPU nặng cần cách ly và giới hạn tài nguyên phù hợp, không chỉ bọc bằng `asyncio.timeout()`.

### 2.2. Dung lượng phải được kiểm tra trong lúc đọc

Không nên tải toàn bộ phản hồi bằng một lời gọi gom nội dung rồi mới kiểm tra kích thước. Đến lúc đó bộ nhớ có thể đã bị sử dụng vượt mức.

Quy trình tiếp nhận từng khối cần:

- Đặt trần số byte cho từng phản hồi.
- Đặt trần tổng số byte được tiếp nhận vào công việc.
- Hạn chế kích thước mỗi khối đọc và số phản hồi đang mở.
- Dừng đọc và đóng tài nguyên khi vượt trần.
- Chỉ phân tích khi một tài liệu hoàn chỉnh nằm trong giới hạn.

`Content-Length`, nếu có, chỉ là tín hiệu để từ chối sớm; không thay thế bộ đếm thực tế. Nó có thể vắng mặt hoặc không trùng với dung lượng sau giải nén. Với nguồn có nén, cần quy định riêng giới hạn byte truyền và byte nội dung sau giải nén. Giới hạn byte cũng không tự giới hạn số đối tượng, độ sâu JSON, dung lượng bảng sau chuẩn hóa hoặc kích thước tệp mà trình duyệt tải xuống.

Cần gọi đúng tên đại lượng đang giới hạn. Ví dụ dưới đây đếm **byte nội dung được chấp nhận**, kể cả byte thuộc tài liệu cuối cùng bị loại. Nó không đo tổng lưu lượng mạng hoặc dung lượng lưu trữ. Một khối có thể đã được đọc vào bộ nhớ trước khi phát hiện vượt trần. Với kích thước khối `C` và `W` worker, phải dự phòng thêm các khối đang đọc cùng bộ đệm của thư viện; không quảng cáo đây là trần cứng của toàn bộ bộ nhớ tiến trình.

### 2.3. Backpressure là một phần của giới hạn

Một semaphore chỉ giới hạn phần đang chạy, không giới hạn số task đã được tạo hoặc số kết quả đang chờ ghi. Tạo một triệu task rồi cho chúng chờ semaphore vẫn tốn tài nguyên.

Hàng đợi hữu hạn tạo backpressure: khi worker chưa xử lý kịp, bên tạo đầu vào phải chờ. Nếu tách riêng tầng ghi dữ liệu, hàng đợi kết quả cũng phải có giới hạn. Trong ví dụ, worker chờ commit trước khi nhận đầu vào tiếp theo nên không có một hàng đợi kết quả vô hạn nằm giữa hai tầng.

## 3. Rate limit, thử lại và sự công bằng với nguồn

Bộ điều tiết tốc độ nên dùng chung cho các worker cùng chia sẻ một hạn mức. Cần phân biệt:

- Giới hạn theo nguồn hoặc tài khoản dùng chung.
- Giới hạn theo công việc.
- Giới hạn đồng thời của connection pool hay browser context.
- Hạn mức toàn hệ thống khi có nhiều tiến trình hoặc máy chủ.

Một khóa trong bộ nhớ chỉ điều tiết các coroutine cùng dùng đối tượng đó trong một tiến trình. Nếu có bốn tiến trình, mỗi tiến trình tự cho phép cùng một tốc độ, tổng tốc độ có thể gấp bốn lần. Khi triển khai nhiều worker nền, cần một bộ điều phối hoặc bộ đếm dùng chung có thao tác cập nhật nguyên tử; không thể coi một `asyncio.Lock` là hạn mức phân tán.

Ví dụ sẽ dùng khoảng cách tối thiểu giữa hai lần bắt đầu mở nguồn. Cách này dễ quan sát và không cho phép burst tích lũy. Token bucket phù hợp khi hợp đồng cho phép burst có kiểm soát, nhưng kích thước bucket và tốc độ nạp token đều phải nằm trong hạn mức được phép.

Nếu adapter thật được phép thử lại, mỗi lần thử đều phải qua bộ điều tiết tốc độ và dùng phần deadline còn lại:

- Chỉ thử lại lỗi được phân loại là tạm thời và thao tác an toàn để lặp lại.
- Giới hạn số lần thử; thời gian backoff phải tính vào ngân sách công việc.
- Tôn trọng tín hiệu chờ của nguồn, chẳng hạn `Retry-After` khi áp dụng; nếu phải chờ quá deadline thì kết thúc ở trạng thái chưa hoàn tất.
- Dùng backoff có nhiễu nhỏ để nhiều worker không đồng loạt thử lại. Nhiễu không cho phép bắt đầu sớm hơn mức chờ bắt buộc.
- Không thử lại phản hồi vượt dung lượng, dữ liệu sai schema, yêu cầu bị từ chối quyền truy cập hoặc lỗi cấu hình như thể đó là lỗi mạng thoáng qua.

Không đổi tài khoản, danh tính hay đường đi truy cập để né hạn mức. Khi nguồn yêu cầu giảm tốc hoặc ngừng truy cập, giải pháp là giảm tốc, chờ hoặc dừng theo quyền đã được cấp.

## 4. Ví dụ hoàn chỉnh chỉ dùng nguồn giả lập

Đoạn chương trình sau dùng Python 3.11 trở lên và thư viện chuẩn. Nó không cần URL, thông tin đăng nhập, trình duyệt hoặc kết nối mạng. Các mốc thời gian ngắn chỉ nhằm quan sát hành vi của fixture, không phải cấu hình khuyến nghị cho dịch vụ thật.

Bốn đầu vào độc lập:

- `a`: JSON hợp lệ.
- `b`: nội dung lớn hơn trần một phản hồi.
- `c`: nguồn giả lập đọc quá chậm.
- `d`: JSON hợp lệ.

Chính sách của chương trình:

- Lỗi một đầu vào như quá lớn hoặc quá thời gian đọc được ghi nhận, sau đó tiếp tục đầu vào khác.
- Hết ngân sách byte toàn công việc sẽ ngừng nhận dữ liệu mới. Những đầu vào chưa commit vẫn được đánh dấu là chưa hoàn tất bằng cách đối chiếu danh sách đầu vào.
- Hết deadline toàn công việc hoặc hủy task sẽ hủy các worker. Phản hồi đang mở được đóng qua context manager.
- Hủy từ bên ngoài được ghi nhận rồi truyền tiếp bằng `raise`; không biến yêu cầu hủy thành một lỗi dữ liệu thông thường.

```python
import asyncio
import json
from dataclasses import dataclass, field


class ResponseTooLarge(Exception):
    pass


class JobByteLimit(Exception):
    pass


class StopWork(Exception):
    pass


class StageTimeout(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Limits:
    workers: int = 2
    queue_size: int = 2
    starts_per_second: float = 20.0
    open_timeout: float = 0.05
    read_timeout: float = 0.08
    item_timeout: float = 0.7
    job_timeout: float = 3.0
    response_bytes: int = 64
    job_bytes: int = 512
    chunk_bytes: int = 16


@dataclass(frozen=True)
class Fixture:
    body: bytes
    open_delay: float = 0.01
    read_delay: float = 0.005


class MockResponse:
    def __init__(self, fixture: Fixture):
        self.fixture = fixture
        self.position = 0
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self.closed = True

    async def read(self, size: int) -> bytes:
        if self.closed:
            raise RuntimeError("Phản hồi đã đóng")
        await asyncio.sleep(self.fixture.read_delay)
        chunk = self.fixture.body[self.position:self.position + size]
        self.position += len(chunk)
        return chunk


class MockSource:
    def __init__(self, fixtures: dict[str, Fixture]):
        self.fixtures = fixtures

    async def open(self, item_id: str) -> MockResponse:
        fixture = self.fixtures[item_id]
        await asyncio.sleep(fixture.open_delay)
        return MockResponse(fixture)


class SpacedStarts:
    """Khoảng cách tối thiểu giữa các lượt, chỉ trong một event loop."""

    def __init__(self, per_second: float):
        if per_second <= 0:
            raise ValueError("Tốc độ phải dương")
        self.interval = 1.0 / per_second
        self.next_at = 0.0
        self.lock = asyncio.Lock()

    async def wait(self):
        async with self.lock:
            loop = asyncio.get_running_loop()
            delay = self.next_at - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            self.next_at = loop.time() + self.interval


class ByteBudget:
    def __init__(self, maximum: int):
        self.maximum = maximum
        self.used = 0

    def accept(self, size: int):
        # Không có await giữa kiểm tra và tăng bộ đếm.
        # Chỉ an toàn theo cách này trong cùng một event loop.
        if self.used + size > self.maximum:
            raise JobByteLimit()
        self.used += size


@dataclass(frozen=True)
class Outcome:
    item_id: str
    status: str
    code: str
    data: dict | None = None


@dataclass
class Job:
    ids: tuple[str, ...]
    status: str = "PENDING"
    rows: dict[str, Outcome] = field(default_factory=dict)
    admitted_bytes: int = 0

    def unfinished_ids(self) -> list[str]:
        return [item_id for item_id in self.ids if item_id not in self.rows]


class MemoryStore:
    """Minh họa commit nguyên tử trong RAM, không bền vững khi tiến trình chết."""

    def __init__(self, job: Job):
        self.job = job
        self.lock = asyncio.Lock()

    async def commit(self, outcome: Outcome):
        async with self.lock:
            # Không có await trong thao tác cập nhật này.
            self.job.rows[outcome.item_id] = outcome


def check_stop(stop: asyncio.Event):
    if stop.is_set():
        raise StopWork()


async def collect_one(item_id, source, limits, limiter, budget, stop):
    check_stop(stop)
    await limiter.wait()
    check_stop(stop)

    try:
        async with asyncio.timeout(limits.open_timeout):
            response = await source.open(item_id)
    except TimeoutError as exc:
        raise StageTimeout("open_timeout") from exc

    body = bytearray()
    seen = 0
    async with response:
        while True:
            check_stop(stop)
            try:
                async with asyncio.timeout(limits.read_timeout):
                    chunk = await response.read(limits.chunk_bytes)
            except TimeoutError as exc:
                raise StageTimeout("read_timeout") from exc

            check_stop(stop)
            if not chunk:
                break
            seen += len(chunk)
            if seen > limits.response_bytes:
                raise ResponseTooLarge()
            budget.accept(len(chunk))
            body.extend(chunk)

    payload = json.loads(body.decode("utf-8"))
    if (
        not isinstance(payload, dict)
        or payload.get("id") != item_id
        or type(payload.get("value")) is not int
    ):
        raise ValueError("Dữ liệu không đúng hợp đồng")
    return {"id": item_id, "value": payload["value"]}


async def run_job(source: MockSource, limits: Limits, store: MemoryStore):
    job = store.job
    if job.status != "PENDING":
        raise ValueError("Ví dụ chỉ nhận job mới")
    if len(set(job.ids)) != len(job.ids):
        raise ValueError("Mã đầu vào phải duy nhất trong job")
    if min(limits.workers, limits.queue_size, limits.response_bytes,
           limits.job_bytes, limits.chunk_bytes) <= 0:
        raise ValueError("Giới hạn số lượng và byte phải dương")
    if min(limits.open_timeout, limits.read_timeout,
           limits.item_timeout, limits.job_timeout) <= 0:
        raise ValueError("Giới hạn thời gian phải dương")

    queue = asyncio.Queue(maxsize=limits.queue_size)
    sentinel = object()
    limiter = SpacedStarts(limits.starts_per_second)
    budget = ByteBudget(limits.job_bytes)
    stop = asyncio.Event()

    async def produce():
        for item_id in job.ids:
            if stop.is_set():
                break
            await queue.put(item_id)
        for _ in range(limits.workers):
            await queue.put(sentinel)

    async def worker():
        while True:
            item_id = await queue.get()
            try:
                if item_id is sentinel:
                    return
                if stop.is_set():
                    continue

                try:
                    async with asyncio.timeout(limits.item_timeout):
                        data = await collect_one(
                            item_id, source, limits, limiter, budget, stop
                        )
                    outcome = Outcome(item_id, "ok", "validated", data)
                except StopWork:
                    continue
                except JobByteLimit:
                    stop.set()
                    outcome = Outcome(item_id, "error", "job_byte_limit")
                except ResponseTooLarge:
                    outcome = Outcome(item_id, "error", "response_too_large")
                except StageTimeout as exc:
                    outcome = Outcome(item_id, "error", exc.code)
                except TimeoutError:
                    outcome = Outcome(item_id, "error", "item_timeout")
                except (ValueError, UnicodeError):
                    outcome = Outcome(item_id, "error", "invalid_payload")

                # Nằm ngoài item_timeout nhưng vẫn trong job_timeout.
                # Adapter DB thật cần timeout giao dịch riêng.
                await store.commit(outcome)
            finally:
                queue.task_done()

    job.status = "RUNNING"
    try:
        async with asyncio.timeout(limits.job_timeout):
            async with asyncio.TaskGroup() as group:
                group.create_task(produce())
                for _ in range(limits.workers):
                    group.create_task(worker())
    except TimeoutError:
        job.status = "TIMED_OUT"
    except asyncio.CancelledError:
        job.status = "CANCELLED"
        raise
    except Exception:
        # Bao gồm lỗi không dự kiến được TaskGroup gom lại.
        job.status = "FAILED"
        raise
    else:
        if stop.is_set():
            job.status = "RESOURCE_LIMIT"
        elif any(row.status != "ok" for row in job.rows.values()):
            job.status = "COMPLETED_WITH_ERRORS"
        else:
            job.status = "COMPLETED"
    finally:
        job.admitted_bytes = budget.used

    return job


def build_fixtures() -> dict[str, Fixture]:
    def document(item_id: str, value: int) -> bytes:
        return json.dumps(
            {"id": item_id, "value": value}, separators=(",", ":")
        ).encode("utf-8")

    return {
        "a": Fixture(document("a", 12)),
        "b": Fixture(b"x" * 96),
        "c": Fixture(document("c", 9), read_delay=0.2),
        "d": Fixture(document("d", 7)),
    }


async def main():
    fixtures = build_fixtures()
    store = MemoryStore(Job(tuple(fixtures)))
    job = await run_job(MockSource(fixtures), Limits(), store)
    print("job:", job.status)
    for item_id, row in sorted(job.rows.items()):
        print(item_id, row.status, row.code)
    print("unfinished:", job.unfinished_ids())
    print("admitted_bytes:", job.admitted_bytes)


if __name__ == "__main__":
    asyncio.run(main())
```

Với event loop không bị nghẽn bất thường, kết quả dự kiến là `a` và `d` thành công, `b` bị loại vì quá lớn, `c` bị timeout đọc. Công việc kết thúc ở `COMPLETED_WITH_ERRORS`; không còn đầu vào chưa được phân loại. Không nên viết kiểm thử phụ thuộc vào thứ tự hoàn thành hoặc số mili giây chính xác.

Đầu ra CLI dự kiến của `main()` với bộ fixture và giới hạn mặc định:

```text
job: COMPLETED_WITH_ERRORS
a ok validated
b error response_too_large
c error read_timeout
d ok validated
unfinished: []
admitted_bytes: 105
```

Hai tài liệu hợp lệ có lần lượt 21 và 20 byte. Đầu vào `b` đóng góp 64 byte trước khi khối tiếp theo làm nó vượt trần; đầu vào `c` timeout ngay lần đọc đầu nên chưa đóng góp byte nào. Vì vậy tổng theo bộ đếm trong chương trình là `admitted_bytes = 21 + 64 + 0 + 20 = 105`.

### Phân tích lựa chọn thiết kế

1. **Worker cố định và queue hữu hạn:** số coroutine không tăng theo số đầu vào; producer phải chờ khi queue đầy thay vì tích lũy task chờ semaphore.
2. **Bộ điều tiết tách khỏi số worker:** bảo vệ tốc độ bắt đầu mở nguồn, trong khi số worker bảo vệ concurrency. Ví dụ chỉ chạy một job; nhiều job cùng chia sẻ hạn mức phải nhận chung bộ điều tiết thích hợp thay vì mỗi job tự tạo một `SpacedStarts` độc lập.
3. **Đọc theo khối và kiểm tra trước khi tích lũy:** tránh gom toàn bộ phản hồi quá lớn; bộ đếm không hoàn lại byte đã chấp nhận của một tài liệu hỏng, nên dữ liệu lỗi vẫn tiêu thụ ngân sách.
4. **Commit từng đầu vào:** lỗi `b` và `c` không làm mất `a`, `d`; `COMPLETED_WITH_ERRORS` biểu diễn đã phân loại hết đầu vào nhưng tập bản ghi thành công còn thiếu.

Nhánh biên quan trọng là tài liệu có kích thước **đúng bằng** `response_bytes`: điều kiện `seen > limits.response_bytes` cho phép nó đi tiếp để xác thực. Nếu vượt một byte, phản hồi vẫn được đóng nhưng nội dung không được ghi thành công. Nếu ngân sách job hết trước đó, nhánh `JobByteLimit` dừng toàn công việc và phải công bố danh sách chưa hoàn tất thay vì tiếp tục cố lấy đủ dữ liệu.

### Đọc đúng những gì ví dụ bảo đảm

- `TaskGroup` quản lý số task cố định. Khi deadline ngoài cùng hết hạn hoặc task cha bị hủy, các task con được yêu cầu hủy và được chờ dọn dẹp trước khi rời nhóm.
- `async with response` đóng phản hồi khi thành công, lỗi hoặc hủy trong lúc đọc. Adapter thật phải cung cấp hành vi đóng tương đương và thời gian dọn dẹp có giới hạn.
- `ByteBudget.accept()` không có điểm nhường thực thi giữa kiểm tra và tăng số đếm. Nếu chuyển sang thread, nhiều event loop hoặc nhiều tiến trình, phải thay bằng cơ chế đồng bộ đúng phạm vi.
- Một đầu vào bị từ chối không được “hoàn lại” byte đã tiếp nhận. Nếu hoàn lại, một chuỗi tài liệu hỏng có thể khiến công việc tiêu thụ vô hạn dù kết quả hợp lệ rất nhỏ.
- Hết ngân sách byte là dừng hợp tác: producer ngừng đưa thêm việc, worker bỏ qua việc chưa bắt đầu và kiểm tra cờ dừng quanh các lần đọc. Nó không ngắt tức thì mọi thao tác đang chờ. Các timeout còn lại vẫn giới hạn thời gian chờ.
- `item_timeout` có cả thời gian chờ bộ điều tiết tốc độ sau khi worker nhận đầu vào, nhưng không có thời gian chờ trong queue. `job_timeout` bao phủ cả hai. Nếu cần deadline tính từ lúc nhận từng đầu vào vào hệ thống, phải lưu mốc deadline cùng đầu vào.
- `MemoryStore` chỉ minh họa ranh giới commit. Nó không bảo vệ kết quả khi mất tiến trình, không làm việc giữa nhiều máy và không phải cơ sở dữ liệu dùng cho sản phẩm.

Ngân sách tổng bị kiểm tra sau giới hạn từng phản hồi nhưng trước khi thêm khối vào `body`. Khối khiến một phản hồi vượt trần đã được đọc nhưng không được chấp nhận vào ngân sách. Tên `admitted_bytes` phản ánh lựa chọn này; muốn đo byte đã đọc cần một bộ đếm riêng. Phần dữ liệu trung gian không vượt trần phản hồi, nhưng vẫn có chi phí bản sao khi giải mã, phân tích JSON và giữ các kết quả trong RAM.

## 5. Hủy công việc mà không đánh mất ý nghĩa của kết quả

Hủy không phải rollback toàn công việc. Nếu hai bản ghi đã được commit và bản ghi thứ ba đang tải thì hủy chỉ bảo đảm hệ thống ngừng tiếp tục theo cơ chế đã định, không xóa ngược hai bản ghi đầu.

Trong `asyncio`, một lời gọi `task.cancel()` là yêu cầu hủy, không phải bằng chứng tài nguyên đã đóng. Cần chờ task kết thúc. Không bắt `CancelledError` rồi tiếp tục vòng lặp như chưa có gì xảy ra. Trong Python hiện đại, lỗi hủy không bị bắt bởi `except Exception` thông thường, nhưng vẫn cần thận trọng với các khối bắt quá rộng hoặc việc chủ động nuốt lỗi hủy.

Để quan sát hủy với các lớp đã định nghĩa ở trên, dùng một coroutine riêng như sau. Fixture `c` được làm chậm hơn nhưng timeout đọc được nới để nó còn đang chạy khi lệnh hủy đến:

```python
async def cancellation_example():
    fixtures = build_fixtures()
    fixtures["c"] = Fixture(fixtures["c"].body, read_delay=1.0)
    store = MemoryStore(Job(tuple(fixtures)))
    limits = Limits(read_timeout=2.0, item_timeout=5.0, job_timeout=10.0)

    task = asyncio.create_task(run_job(MockSource(fixtures), limits, store))
    await asyncio.sleep(0.3)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        # Chủ sở hữu task xác nhận đã xử lý yêu cầu hủy.
        pass

    print(store.job.status)
    print("đã commit:", sorted(store.job.rows))
    print("chưa hoàn tất:", store.job.unfinished_ids())
```

Thời điểm chính xác vẫn phụ thuộc lịch chạy. Tính chất cần kiểm tra là: sau khi task dừng, bản ghi đã commit vẫn còn, phản hồi đang mở được đóng, và đầu vào chưa commit không bị gắn nhãn thành công. Nếu công việc đã hoàn tất trước lúc gọi `cancel()`, không được sửa trạng thái hoàn tất thành đã hủy.

Trong dịch vụ thật nên tách:

1. **Yêu cầu hủy:** ghi cờ hủy bền vững hoặc gửi tín hiệu tới đúng worker đang sở hữu job.
2. **Đang hủy:** worker đã quan sát yêu cầu và đang dọn dẹp.
3. **Đã hủy:** worker kết thúc, hoặc hệ thống đã xác định không còn quyền thực thi hợp lệ của worker cũ.

Một `asyncio.Event` chỉ có tác dụng trong tiến trình đang giữ nó. API chạy ở tiến trình khác không thể hủy tác vụ nền bằng cách tạo một event mới có cùng tên. Tương tự, cắt kết nối HTTP của người dùng không tự động tương đương với ý định hủy một job nền. Quy tắc đó phải được định nghĩa rõ.

Không “shield” toàn bộ pipeline để tránh hủy. Chỉ cân nhắc bảo vệ một đoạn dọn dẹp hoặc ghi trạng thái ngắn, có timeout riêng và có phương án khôi phục. Nếu trạng thái cuối chưa ghi được do tiến trình chết, bộ điều phối cần phát hiện lease hết hạn để đưa job về trạng thái có thể xử lý lại.

## 6. Lưu và công bố kết quả từng phần

### 6.1. Phân biệt một bản ghi hoàn chỉnh với một công việc hoàn chỉnh

Kết quả từng phần nên là tập hợp các **bản ghi hoàn chỉnh đã xác thực**, không phải tài liệu JSON bị cắt giữa chừng. Nếu định dạng nguồn là một luồng nhiều bản ghi độc lập, có thể commit từng bản ghi sau khi xác thực và lưu checkpoint ở ranh giới bản ghi. Với một tài liệu nguyên khối, không được giả định phần tiền tố là tài liệu hợp lệ.

Trạng thái công việc và chất lượng tập dữ liệu là hai chiều riêng:

| Trạng thái công việc | Ý nghĩa | Dữ liệu có thể dùng thế nào? |
|---|---|---|
| `COMPLETED` | Mọi đầu vào đều có kết quả thành công | Có thể dùng tập hoàn chỉnh theo hợp đồng |
| `COMPLETED_WITH_ERRORS` | Đã xử lý hết nhưng có đầu vào lỗi | Chỉ dùng bản ghi thành công; công bố độ thiếu |
| `RESOURCE_LIMIT` | Dừng vì ngân sách tài nguyên | Chỉ dùng phần đã commit; kiểm tra số đầu vào chưa xong, không suy ra tập dữ liệu đã đủ |
| `TIMED_OUT` | Hết deadline toàn công việc | Không coi số bản ghi hiện có là toàn bộ tập |
| `CANCELLED` | Đã xử lý yêu cầu hủy | Giữ phần đã commit theo chính sách sản phẩm |
| `FAILED` | Lỗi hệ thống hoặc lỗi không dự kiến | Xác minh trạng thái lưu trữ trước khi tiếp tục |

Không dùng một mảng rỗng để diễn đạt đồng thời “nguồn không có dữ liệu”, “chưa chạy”, “đã hủy” và “tất cả đều lỗi”. Người tiêu thụ dữ liệu cần cả trạng thái lẫn số liệu tiến độ.

Một phản hồi API cho một công việc đã bị hủy có thể có dạng:

```json
{
  "job_id": "fixture-job-01",
  "state": "CANCELLED",
  "is_complete": false,
  "counts": {
    "requested": 4,
    "succeeded": 2,
    "failed": 1,
    "unfinished": 1
  },
  "result_revision": 3,
  "next_cursor": null
}
```

Trong ví dụ này, `result_revision` là phiên bản của tập kết quả đã commit. `next_cursor: null` chỉ nói không còn trang kết quả **đã lưu** để đọc, không nói công việc đã xử lý đủ bốn đầu vào. Các bộ đếm phải thỏa `requested = succeeded + failed + unfinished` ở cùng một ảnh chụp trạng thái, nếu mỗi đầu vào chỉ thuộc đúng một nhóm.

### 6.2. Ranh giới giao dịch và khả năng chạy lại

Khi chuyển từ bộ nhớ sang cơ sở dữ liệu:

- Lưu `job_id`, `item_id`, trạng thái, mã lỗi phân loại, thời điểm commit và phiên bản schema.
- Dùng ràng buộc duy nhất như `(job_id, item_id)` cho kết quả trong một lần chạy. Đây là cơ chế chống ghi trùng trong job, không tự giải quyết trùng thực thể giữa nhiều lần thu thập.
- Commit dữ liệu chuẩn hóa và trạng thái thành công trong cùng một giao dịch nếu cùng cơ sở dữ liệu.
- Nếu có tệp ngoài cơ sở dữ liệu, ghi vào vùng tạm có giới hạn, xác minh xong rồi công bố con trỏ tới tệp hoàn chỉnh. Có chính sách dọn tệp mồ côi khi giao dịch thất bại.
- Chỉ lưu checkpoint sau khi phần kết quả tương ứng đã commit. Nếu checkpoint đi trước dữ liệu, một lần chạy lại có thể bỏ qua dữ liệu chưa thực sự lưu.

Với tác vụ có thể giao lại sau lỗi, nên thiết kế theo hướng xử lý ít nhất một lần kèm thao tác ghi lặp an toàn. Không tuyên bố “chính xác một lần” chỉ vì dùng upsert. Cần xét cả ghi dữ liệu, phát sự kiện, cập nhật tiến độ và việc worker cũ có thể còn chạy sau khi lease hết hạn.

Một job bị timeout trong lúc commit có thể rơi vào tình huống người gọi chưa nhận xác nhận nhưng cơ sở dữ liệu đã commit. Lần chạy lại phải đọc trạng thái bằng khóa ổn định, không tự động chèn thêm bản ghi mới. Nếu có phát sự kiện sau commit, cơ chế outbox là một cách giữ sự kiện và dữ liệu cùng ranh giới giao dịch.

### 6.3. Tích hợp vào CLI, API và tác vụ nền

- **CLI:** in bản tổng kết gồm trạng thái, số thành công, số lỗi, số chưa xong và vị trí kết quả. Trả mã thoát theo hợp đồng rõ ràng; không trả thành công chỉ vì đã tạo được một tệp rỗng. Ánh xạ tín hiệu dừng vào cơ chế hủy và chờ dọn dẹp.
- **API:** nhận yêu cầu, tạo job, trả định danh để theo dõi. Tránh giữ một kết nối yêu cầu lâu chỉ để chờ toàn bộ tác vụ thu thập. Chỉ người có quyền với job mới được xem kết quả hoặc yêu cầu hủy.
- **Worker nền:** có giới hạn đồng thời theo máy và theo nguồn, có lease hoặc cơ chế nhận quyền xử lý, kiểm tra yêu cầu hủy định kỳ và lưu tiến độ bền vững.
- **Máy chủ WSGI/ASGI:** timeout của máy chủ hoặc reverse proxy không thay thế deadline tác vụ nền. Không chạy một luồng thu thập không giới hạn ngay trên đường phục vụ yêu cầu chỉ vì ứng dụng hỗ trợ bất đồng bộ.

Nếu công bố kết quả theo trang trong khi job còn chạy, cần thứ tự ổn định hoặc cursor dựa trên thứ tự commit. Tránh phân trang offset trên một tập liên tục thay đổi mà không có quy tắc snapshot, vì người đọc có thể bị lặp hoặc bỏ sót bản ghi.

## 7. Khi adapter là tự động hóa trình duyệt

Một lần điều hướng trình duyệt có thể tạo nhiều yêu cầu phụ, mở trang mới, dùng bộ nhớ cho DOM, tải ảnh hoặc sinh tệp tải xuống. Vì vậy giới hạn “hai trang đang mở” không đồng nghĩa với giới hạn “hai yêu cầu mạng”.

Trong một ứng dụng kiểm thử hoặc xử lý fixture HTML cục bộ được cho phép:

- Đặt deadline cho toàn công việc ngoài các timeout điều hướng và chờ phần tử.
- Giới hạn số page/context đồng thời, kích thước đầu ra trích xuất và dung lượng tệp tạm.
- Đóng page/context trong `finally` hoặc context manager của thư viện khi lỗi hay hủy; dùng lại đối tượng trình duyệt theo vòng đời đã định thay vì mở một tiến trình mới cho mỗi lần thử.
- Chỉ chờ điều kiện mà fixture thực sự cam kết, chẳng hạn một dấu hiệu dữ liệu đã sẵn sàng. Không để các hoạt động nền không liên quan khiến công việc chờ vô thời hạn.
- Nếu chính sách fixture cho phép bỏ tải tài nguyên không cần thiết, quy định việc đó trong adapter và kiểm tra nó không làm sai dữ liệu. Không xem việc giảm tài nguyên phụ là cách vượt kiểm soát của một nguồn thật.
- Nếu cần hạn mức cho mọi yêu cầu phát ra, phải quan sát và kiểm soát ở tầng phù hợp. Bộ điều tiết chỉ bao quanh lệnh điều hướng không kiểm soát tất cả yêu cầu phụ của trình duyệt.

Lệnh hủy phía Python không tự chứng minh tác vụ phía trình duyệt đã dừng. Adapter phải định nghĩa thao tác đóng hoặc dừng có thể kiểm chứng. Nếu dọn dẹp thất bại, cần cô lập tài nguyên đó khỏi nhóm tái sử dụng và báo lỗi vận hành thay vì trả nó lại pool như một phiên sạch.

## 8. Kiểm chứng bằng fixture và quan sát khi vận hành

Không cần truy cập một hệ thống thật để kiểm tra các ranh giới trên. Mở rộng fixture theo từng tình huống độc lập, rồi kiểm tra tính chất thay vì chỉ nhìn đầu ra đẹp.

| Tình huống fixture | Tính chất cần kiểm tra |
|---|---|
| Nội dung đúng bằng trần byte | Được chấp nhận nếu hợp lệ; không lỗi do so sánh sai `>=` |
| Nội dung vượt trần một byte | Không commit dữ liệu thành công, phản hồi được đóng |
| Trả từng khối nhỏ chậm nhưng chưa vượt read timeout | Item deadline vẫn chặn tổng thời gian quá dài |
| Mở nguồn bị treo | Nhận `open_timeout`, worker còn có thể xử lý đầu vào khác |
| Hết ngân sách byte giữa nhiều worker | Bộ đếm tiếp nhận không vượt trần, job báo chưa hoàn tất |
| Hủy khi đang chờ rate limit | Không mở thêm nguồn cho đầu vào đã bị hủy |
| Hủy trong lúc đọc hoặc chờ ghi | Không báo thành công trước commit; kết quả cũ còn đọc được |
| Tầng ghi chậm | Số việc đang chờ và mức dùng bộ nhớ vẫn có giới hạn |
| Dữ liệu JSON sai kiểu hoặc mã không khớp | Ghi lỗi dữ liệu, không nhập nhầm bản ghi |
| Phát lại cùng một đầu vào sau lỗi | Không sinh bản ghi trùng theo khóa đã chọn |

Để kiểm thử đóng tài nguyên với mock, có thể cho nguồn giả lập giữ danh sách các phản hồi đã mở rồi xác nhận chúng đều có `closed == True` sau khi job dừng. Để kiểm thử hạn mức tốc độ, ghi mốc đơn điệu tại lúc mở nguồn và kiểm tra khoảng cách giữa các lần bắt đầu với sai số phù hợp. Kiểm thử không nên dựa hoàn toàn vào `sleep()` với thời gian rất sát; bộ đồng hồ hoặc bộ điều phối giả giúp điều khiển lịch chạy ổn định hơn.

Số liệu quan sát tối thiểu nên có:

- Số đầu vào chờ, đang chạy, thành công, lỗi và chưa hoàn tất.
- Thời gian chờ queue, chờ rate limit, mở nguồn, đọc, xác thực và commit.
- Byte đã đọc, byte được chấp nhận, byte đầu ra và số lần chạm giới hạn.
- Số lần timeout theo giai đoạn, số lần thử lại và nguyên nhân kết thúc job.
- Số tài nguyên đang mở và lỗi khi dọn dẹp.

Đừng gộp lỗi quá lớn, hết deadline và hủy do người dùng thành một nhãn “network error”. Cách phân loại đó làm mất thông tin để chỉnh cấu hình và khiến báo động sai. Không ghi toàn bộ nội dung thu thập, cookie, token hoặc trường nhạy cảm vào log; dùng mã job, mã đầu vào và mã lỗi có kiểm soát. Nhãn metric cũng không nên chứa mã đầu vào tùy ý vì dễ tạo số lượng chuỗi thời gian quá lớn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ đặt `read_timeout`, job vẫn chạy quá lâu | Mỗi lần đọc có thể kịp hạn nhưng tổng số lần đọc hoặc thời gian chờ queue vẫn lớn | Giữ timeout đọc, thêm deadline đầu vào và deadline job; chờ limiter và backoff phải tiêu ngân sách còn lại |
| Gom toàn bộ body rồi mới kiểm tra `len(body)` | Byte quá lớn đã vào bộ nhớ trước khi bị từ chối | Đọc khối có giới hạn; kiểm tra trần phản hồi và ngân sách job trước khi thêm vào body; đóng nguồn khi lỗi |
| Cho rằng `workers=2` là hai lượt mỗi giây | Concurrency không quy định khoảng cách giữa các lượt; nhiều job còn có thể nhân hạn mức | Dùng bộ điều tiết chia sẻ theo nguồn/tài khoản, đưa mọi lượt thử qua nó và kiểm tra tổng tốc độ trong đúng phạm vi triển khai |
| Tạo task cho toàn bộ đầu vào rồi cho chờ semaphore | Semaphore chỉ giới hạn đoạn đang chạy, task chờ vẫn chiếm tài nguyên | Dùng producer, queue hữu hạn và số worker cố định; giới hạn cả queue kết quả nếu tách tầng ghi |
| Bắt lỗi hủy rồi tiếp tục, hoặc chỉ gọi `cancel()` mà không chờ | Worker có thể còn giữ phản hồi hoặc tiếp tục commit trong khi người dùng tưởng đã dừng | Cho `CancelledError` truyền lên sau dọn dẹp, chờ task kết thúc; chỉ báo đã hủy khi quyền thực thi đã kết thúc theo hợp đồng |
| Đánh dấu thành công trước commit hoặc đặt checkpoint trước dữ liệu | Ghi thất bại làm tiến độ báo quá mức; lần chạy lại bỏ qua dữ liệu chưa lưu | Ghi dữ liệu và trạng thái trong cùng giao dịch, checkpoint sau commit; dùng khóa ổn định để đọc lại khi xác nhận commit bị mất |
| Suy ra dữ liệu đầy đủ từ `next_cursor: null` | Cursor chỉ mô tả các trang đã lưu, không mô tả đầu vào chưa xong hoặc bị lỗi | Trả cả trạng thái job và bộ đếm ở cùng snapshot; tách điều kiện đủ dữ liệu khỏi việc đọc hết trang hiện có |

## Bài thực hành

Các bài độc lập, không cộng dồn cấu hình; chỉ dùng fixture trong bộ nhớ. Không gửi yêu cầu tới nguồn thật để thử giới hạn.

1. **Ngân sách byte cơ bản:** dùng bốn fixture `a`, `b`, `c`, `d` và `Limits` mặc định, chỉ thay `job_bytes=32`. Viết các bất biến nghiệm thu về `admitted_bytes`, trạng thái cuối, kết quả thành công và đầu vào chưa hoàn tất. Giải thích vì sao không cần chốt worker nào chạm trần trước; đầu ra là danh sách ít nhất bốn điều kiện có thể kiểm tra.
2. **Nhiều lượt đọc đều kịp hạn:** chạy riêng đầu vào `c` với `Fixture(b'{"id":"c","value":9}', open_delay=0.001, read_delay=0.04)`. Đặt một worker, `chunk_bytes=4`, `read_timeout=0.08`, `item_timeout=0.12`, `job_timeout=2.0`, giữ các giới hạn khác mặc định. Bằng timeline logic không có nghẽn event loop, nêu nhãn lỗi dự kiến và giải thích vì sao timeout đọc không đủ; chỉ rõ tài nguyên phải đóng và điều không được commit.
3. **Tầng ghi chậm và backpressure:** một job có 100 mã duy nhất, mỗi mã ánh xạ tới JSON hợp lệ nhỏ, hai worker, queue đầu vào có hai chỗ và ngân sách byte đủ cho tất cả. Store giả lập chờ 0,2 giây trước mỗi commit; nới deadline job để không ngắt phép thử này. Vẽ hoặc mô tả giới hạn số task do `run_job` tạo, số mục trong queue, số đầu vào worker đang giữ và vị trí producer phải chờ. So sánh với cách tạo 100 task rồi chờ semaphore; không tuyên bố bộ nhớ tổng hằng số vì danh sách đầu vào và kết quả vẫn được giữ trong RAM.
4. **Hủy và phản hồi từng phần:** tại thời điểm đã chờ hủy xong, kho fixture chứa `a`, `d` thành công, `b` lỗi `response_too_large`, còn `c` chưa commit; không còn trang kết quả đã lưu. Với `job_id="fixture-job-01"` và `result_revision=3`, viết JSON tiến độ theo cấu trúc mục 6.1. Nêu ba điều kiện cần kiểm chứng trước khi báo đã hủy, và khóa giao dịch tối thiểu để lần chạy lại không ghi trùng trong job.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `0 <= admitted_bytes <= 32`; trạng thái là `RESOURCE_LIMIT` khi các worker kết thúc bình thường sau cờ dừng; không có `ok` cho tài liệu chưa tải đủ, xác thực và commit; bộ đếm phải đối chiếu `requested = succeeded + failed + unfinished`. Với dữ kiện này không thể hoàn tất thành công cả hai bản ghi `a`, `d` vì riêng chúng đã cần 41 byte. Có thể còn mã chưa commit do bị bỏ qua khi cờ dừng bật; không nên cố định mã đó theo lịch chạy. Chỉ khối được chấp nhận mới tăng ngân sách; khối gây vượt trần bị từ chối, nên không cần biết worker nào đến trước để kiểm chứng bất biến.
2. Mỗi lượt đọc 0,04 giây dưới mức 0,08 giây, nhưng tài liệu 20 byte cần năm lượt đọc dữ liệu và thêm lượt xác nhận EOF với `chunk_bytes=4`. Tổng thời gian vượt 0,12 giây, nên deadline đầu vào kết thúc bằng `item_timeout` trong timeline dự kiến, không phải `read_timeout`. Context manager phải đóng phản hồi; không commit `ok` hoặc JSON tiền tố. Với riêng đầu vào lỗi này, job có thể kết thúc `COMPLETED_WITH_ERRORS` sau khi ghi outcome lỗi; kiểm thử lịch chạy thật nên dùng đồng hồ/đồng bộ giả để tránh nhiễu làm đổi lớp timeout.
3. `run_job` tạo ba task con: một producer và hai worker; task gọi bên ngoài không tính vào ba task này. Queue giữ tối đa hai mục, hai worker giữ tối đa hai đầu vào chưa kết thúc, producer có thể đang giữ mục kế tiếp khi chờ `queue.put()`. Worker chờ commit trước khi lấy mục mới nên tầng ghi chậm sẽ làm queue đầy và chặn producer. Cách tạo 100 task vẫn giữ gần 100 task dù chỉ hai task được vào semaphore. Danh sách 100 mã và kết quả đã commit vẫn tăng theo dữ liệu: giới hạn ở đây là lượng việc đang xử lý/chờ, không phải toàn bộ RAM của ứng dụng.
4. Phản hồi đúng là:

   ```json
   {
     "job_id": "fixture-job-01",
     "state": "CANCELLED",
     "is_complete": false,
     "counts": {
       "requested": 4,
       "succeeded": 2,
       "failed": 1,
       "unfinished": 1
     },
     "result_revision": 3,
     "next_cursor": null
   }
   ```

   Ba điều kiện là task đã kết thúc sau yêu cầu hủy, mọi phản hồi đã mở được đóng, và dữ liệu/trạng thái đã commit khớp bộ đếm ở cùng snapshot. `c` chưa commit nên không được báo thành công dù hết trang. Ràng buộc duy nhất `(job_id, item_id)` cùng giao dịch dữ liệu và trạng thái giúp ghi lặp an toàn trong job; nó không tự bảo đảm chính xác một lần cho sự kiện ngoài giao dịch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao deadline job vẫn cần thiết khi đã có cả timeout mở nguồn và timeout đọc?
2. Vì sao không hoàn lại ngân sách byte khi một tài liệu cuối cùng bị loại vì sai schema?
3. Hai job trong cùng tiến trình, mỗi job có một `SpacedStarts` riêng, có tự tuân thủ một hạn mức nguồn chung không? Vì sao?
4. Khi người gọi mất kết nối đúng lúc commit, vì sao không nên lập tức chèn lại bằng một khóa mới?
5. `COMPLETED_WITH_ERRORS` khác `TIMED_OUT` ở mức độ phân loại đầu vào như thế nào, và trạng thái nào khẳng định tập bản ghi thành công đầy đủ?
6. Vì sao gọi `task.cancel()` chưa đủ để báo tài nguyên trình duyệt đã được giải phóng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Các timeout giai đoạn chỉ giới hạn từng khoảng chờ, không chặn tổng thời gian queue, limiter, nhiều lượt đọc, backoff và commit. Deadline job tạo ngân sách bao phủ vòng đời toàn việc, với lưu ý dọn dẹp có thể cần thêm thời gian và mã chặn event loop không bị ngắt cưỡng bức.
2. Byte đó đã được tiếp nhận và đã tiêu tài nguyên. Nếu hoàn lại cho mọi tài liệu sai, một chuỗi dữ liệu hỏng có thể được đọc mãi mà bộ đếm vẫn thấp; giữ số đã dùng mới giới hạn được tổng tiếp nhận theo hợp đồng.
3. Không. Mỗi bộ điều tiết chỉ biết lịch riêng, nên hai job có thể cùng bắt đầu lượt và làm tổng tốc độ vượt mức. Phải chia sẻ bộ điều tiết theo đúng hạn mức; với nhiều tiến trình cần cơ chế điều phối ngoài khóa trong bộ nhớ.
4. Cơ sở dữ liệu có thể đã commit dù người gọi chưa nhận xác nhận. Đọc lại bằng khóa ổn định và ràng buộc duy nhất giúp phân giải trạng thái; khóa mới có thể tạo thêm bản ghi trùng.
5. `COMPLETED_WITH_ERRORS` đã phân loại hết đầu vào nhưng có lỗi; `TIMED_OUT` kết thúc do deadline nên phải kiểm tra mã nào còn chưa commit, không suy ra từ riêng trạng thái. Không trạng thái nào trong hai trạng thái này khẳng định tập thành công đầy đủ; chỉ `COMPLETED` theo hợp đồng ví dụ mới khẳng định mọi đầu vào đều thành công.
6. Hủy là một yêu cầu được quan sát tại điểm phù hợp, không phải xác nhận đóng page/context hay tác vụ phía trình duyệt. Phải chờ task kết thúc, kiểm tra thao tác đóng và cô lập tài nguyên nếu dọn dẹp thất bại trước khi đưa lại pool.

</details>

## Checklist trước khi xuất bản

- [ ] Đầu vào có mã duy nhất; phạm vi quyền truy cập và hạn mức được xác định trước khi triển khai adapter.
- [ ] Timeout mở, đọc, đầu vào và deadline job được đặt rõ; thời gian chờ queue/limiter/commit có ngân sách phù hợp.
- [ ] Kiểm tra byte trong lúc đọc; phân biệt byte đã đọc, byte được chấp nhận và dữ liệu sau giải nén.
- [ ] Trường hợp đúng trần và vượt trần một byte có kết quả chấp nhận/từ chối đúng, không commit nội dung chưa hoàn chỉnh.
- [ ] Queue đầu vào và queue kết quả nếu có đều hữu hạn; không tạo task cho toàn bộ đầu vào chỉ để chờ semaphore.
- [ ] Mọi lần mở nguồn và thử lại đi qua bộ điều tiết chung theo phạm vi hạn mức; không tăng danh tính hay tài khoản để vượt quota.
- [ ] Hủy và timeout đóng mọi phản hồi/page/context đang giữ, chờ task kết thúc và không nuốt `CancelledError` trong worker.
- [ ] Thành công chỉ được công bố sau commit; checkpoint theo sau dữ liệu và có khóa ổn định để ghi lặp an toàn.
- [ ] Phản hồi tiến độ đối chiếu đủ số yêu cầu, thành công, lỗi, chưa xong ở cùng snapshot; hết trang không đồng nghĩa dữ liệu đầy đủ.
- [ ] Các phép kiểm tra dùng fixture ngoại tuyến, không dựa thứ tự hoàn thành hoặc mốc `sleep()` quá sát; log không chứa cookie, token hay toàn bộ dữ liệu nhạy cảm.

## Ghi nhớ

Một đường ống tích hợp đáng tin cậy không hứa rằng mọi nguồn luôn phản hồi. Nó hứa rằng thời gian, dung lượng và tốc độ có ranh giới; việc hủy được truyền đúng; và phần kết quả được công bố có trạng thái đủ rõ để bước tiếp theo sử dụng an toàn.

## Tài liệu tham khảo

- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html) — Tra cứu `TaskGroup`, `asyncio.timeout()`, cơ chế hủy task và cách truyền `CancelledError`.
- [Python: Queues](https://docs.python.org/3/library/asyncio-queue.html) — Tra cứu `maxsize`, `put()`, `get()` và `task_done()` để thiết kế backpressure trong một event loop.
- [Python: Synchronization Primitives](https://docs.python.org/3/library/asyncio-sync.html) — Tra cứu phạm vi dùng của `Lock`, `Event`, `Semaphore`; không coi chúng là khóa dùng chung giữa các tiến trình.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — Tra cứu `Retry-After` và ngữ nghĩa phương thức để xây dựng chính sách chờ/thử lại cho adapter được phép truy cập.
