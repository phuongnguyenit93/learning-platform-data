# Cung cấp phân trang, giới hạn kết quả, timeout từng chặng và deadline toàn thao tác với hành vi hủy rõ ràng

> **Trọng tâm bài học:** Thiết kế một thao tác lấy catalog có giới hạn phần tử, số trang và thời gian độc lập, đồng thời phân biệt kết thúc bình thường với lỗi hoặc hủy. **Nguyên tắc cốt lõi:** Mọi trang dùng chung một deadline; chỉ công bố kết quả đúng hợp đồng sau khi tài nguyên theo lượt gọi đã được giải phóng, không biến dữ liệu dở dang thành thành công.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt kích thước một trang, giới hạn toàn bộ kết quả và trần số trang.
- Xác định đúng tín hiệu hết dữ liệu, xử lý cursor bất thường và không làm mất phần tử khi dừng sớm.
- Tách timeout theo chặng khỏi ngân sách thời gian cho cả thao tác.
- Quy định kết quả khi hoàn tất, chạm giới hạn, timeout, lỗi giao thức hoặc bị hủy.
- Đọc một mô phỏng xác định để đối chiếu số lần gọi, thời điểm dừng và việc giải phóng tài nguyên.

### Phạm vi và kiến thức cần có

Cần biết hàm, ngoại lệ, `dataclass`, kiểu dữ liệu Python và vòng lặp. Phần liên hệ bất đồng bộ giả định người đọc nhận ra `await`, nhưng lõi mô phỏng không cần event loop hay thư viện HTTP.

Một lời gọi SDK như “lấy tối đa 5 sản phẩm” cần có điểm dừng về dữ liệu, thời gian và vòng đời tài nguyên. Giới hạn 5 phần tử không ngăn được việc đọc vô số trang rỗng. Timeout cho một lần đọc không giới hạn tổng thời gian lấy nhiều trang. Hết thời gian chờ cũng không đồng nghĩa mọi công việc phía dưới đã kết thúc.

Bài này xây dựng hợp đồng và lõi điều khiển của SDK cho **catalog sản phẩm hư cấu do ứng dụng sở hữu**. Kiến thức phục vụ ứng dụng Python dạng CLI, dịch vụ web hoặc tác vụ nền: mỗi nơi đều cần biết SDK trả bao nhiêu dữ liệu, có thể chờ bao lâu và hủy bằng cách nào.

Toàn bộ ví dụ dùng danh mục trong bộ nhớ, transport giả và đồng hồ tổng hợp. Không có URL, socket, lời gọi dịch vụ thật, quét song song hay thu thập dữ liệu bên ngoài. Các đoạn mã là tài liệu để đọc và đối chiếu; các kết quả bên dưới được suy diễn từ dữ kiện giả, không phải báo cáo chạy chương trình.

## 1. Chốt hợp đồng trước khi viết vòng lặp

### 1.1. Ba giới hạn độc lập

API cấp cao của bài học có dạng:

```python
collect_products(
    transport,
    clock,
    token,
    page_size=2,
    max_items=5,
    max_pages=10,
    total_timeout=4.0,
    timeouts=PhaseTimeouts(),
)
```

| Tham số | Ý nghĩa trong SDK này | Không được hiểu là |
| --- | --- | --- |
| `page_size` | Số sản phẩm tối đa yêu cầu ở mỗi trang, từ 1 đến 100 | Tổng số sản phẩm cần trả |
| `max_items` | Trần phần tử cho một thao tác, từ 0 đến 1.000 | Cam kết luôn có đúng từng ấy phần tử |
| `max_pages` | Trần lần yêu cầu trang, từ 1 đến 100 | Điều kiện xác nhận catalog đã hết |
| `total_timeout` | Ngân sách giây dùng chung cho toàn thao tác, hữu hạn và dương | Ngân sách mới cho từng trang |
| `timeouts` | Giới hạn chờ ở từng chặng | Deadline cho toàn bộ nhiều trang |

Đây là các lựa chọn hợp đồng cho bài học, không phải mặc định của một nhà cung cấp API. SDK từ chối tham số ngoài miền, thay vì âm thầm sửa. `bool` cũng bị từ chối ở các tham số đếm, dù Python coi nó là một kiểu con của `int`.

SDK trả `CollectionResult` khi kết thúc bình thường:

- `items`: các sản phẩm đã thu thập, không vượt `max_items`.
- `stop_reason="end_of_collection"`: transport báo không có trang tiếp.
- `stop_reason="item_limit"`: đã đủ giới hạn nhưng còn cursor tiếp.
- `next_cursor`: điểm tiếp tục sau trang cuối đã tiêu thụ hết, nếu còn.
- `pages`: số trang đã nhận và chấp nhận trong lời gọi thành công.

Nếu đạt cả cuối catalog lẫn giới hạn ở cùng một trang, ưu tiên `end_of_collection`. Lỗi không được biến thành danh sách rỗng, và chạm `max_pages` khi vẫn còn dữ liệu là lỗi `PageLimitExceeded`, không phải thành công.

### 1.2. Hợp đồng trang của catalog giả

Một trang gồm:

```python
Page(
    items=(Product("P01", "Sổ tay"), Product("P02", "Bút chì")),
    next_cursor="re",
)
```

Các quy ước riêng:

1. `cursor=None` ở yêu cầu đầu tiên. `next_cursor=None` trong phản hồi là tín hiệu hết catalog.
2. Cursor là chuỗi mờ: SDK chỉ giữ và gửi lại, không giải mã hay tăng bằng phép toán.
3. Transport nhận `requested_size`, có thể trả ít hơn hoặc bằng số đó, kể cả 0.
4. Trang rỗng có cursor tiếp chưa phải là hết dữ liệu.
5. Bộ lọc, thứ tự và phiên bản catalog giữ nguyên suốt thao tác. Fixture trong bài là một snapshot bất biến, sắp theo mã sản phẩm.
6. Cursor trả về không được trỏ lại một cursor đã yêu cầu trong cùng thao tác. Sai điều kiện này là lỗi giao thức.

Việc dùng token mờ và lấy token tiếp làm tín hiệu kết thúc có cơ sở trong [AIP-158 về phân trang](https://google.aip.dev/158). Các tên trường, giới hạn và ngoại lệ ở bài này là thiết kế minh họa, không phải tuyên bố tuân thủ toàn bộ AIP đó.

Phân trang dựa vào offset dễ hiểu nhưng khi dữ liệu thay đổi giữa các trang, phần tử có thể dịch vị trí. Cursor cũng không tự bảo đảm snapshot nhất quán. Cam kết nhất quán phải đến từ hợp đồng server. SDK không nên hứa “không trùng, không thiếu” nếu server không cung cấp cơ chế tương ứng.

### 1.3. Không tải thừa rồi cắt nếu cần tiếp tục chính xác

Trước mỗi trang, tính:

```text
remaining_items = max_items - số phần tử đã có
requested_size = min(page_size, remaining_items)
```

Với `page_size=2`, `max_items=3`, SDK yêu cầu lần lượt 2 rồi 1, không phải 2 rồi 2. Nếu trang thứ hai trả 2 phần tử mà SDK chỉ giữ 1 rồi công bố cursor sau cả trang, lần tiếp tục sẽ bỏ sót phần tử bị cắt.

Thiết kế của bài từ chối phản hồi vượt `requested_size`. Vì vậy cursor của `CollectionResult` luôn ở ranh giới trang đã tiêu thụ hết. Với API không hỗ trợ giảm kích thước trang, muốn tiếp tục giữa trang phải có trạng thái SDK riêng chứa phần dư; không thể chỉ chuyển tiếp cursor server như thể không có gì xảy ra.

## 2. Timeout từng chặng và deadline toàn thao tác

### 2.1. Chặng nào đang chờ?

Trong một adapter HTTP, có thể phân biệt:

| Chặng | Mục đích giới hạn | Ngoại lệ mô phỏng |
| --- | --- | --- |
| `pool` | Chờ lấy kết nối từ pool | `PhaseTimedOut("pool")` |
| `connect` | Chờ thiết lập kết nối | `PhaseTimedOut("connect")` |
| `write` | Chờ gửi một phần dữ liệu | `PhaseTimedOut("write")` |
| `read` | Chờ nhận một phần dữ liệu | `PhaseTimedOut("read")` |

HTTPX công bố bốn loại timeout này; riêng đọc và ghi được mô tả theo việc nhận hoặc gửi một chunk. Vì vậy không được diễn giải một read timeout thành giới hạn thời gian đọc toàn bộ body. Xem [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/).

Trong mô phỏng, mỗi trang có một khoảng pool, connect, write và hai khoảng read tổng hợp. Đây chỉ là mô hình giảng dạy, không mô tả chính xác số thao tác hệ thống của mọi kết nối. Khi đã tái sử dụng kết nối, adapter thực tế có thể không cần chặng connect mới.

Ví dụ giả định: read timeout là 0,50 giây; ba chunk lần lượt đến sau 0,40 giây. Mỗi lần chờ riêng đều hợp lệ, nhưng tổng là 1,20 giây. Một catalog có nhiều trang sẽ kéo dài hơn nữa nếu không có deadline ngoài cùng.

### 2.2. Một mốc kết thúc duy nhất

Đặt thời điểm bắt đầu là `t0`, ngân sách toàn thao tác là `B`:

```text
deadline = t0 + B
remaining(t) = deadline - now(t)
```

Khởi tạo `deadline` đúng một lần. Trước mỗi trang và sau mỗi chặng, nếu không còn ngân sách thì dừng. Hạn còn lại cho một chặng không thể vượt quá `remaining(t)` dù timeout riêng của chặng lớn hơn.

Với `asyncio`, đồng hồ `loop.time()` là đồng hồ monotonic nội bộ của event loop, phù hợp để tạo mốc deadline cùng hệ quy chiếu. Không đưa timestamp UTC từ `time.time()` vào một API đòi mốc theo `loop.time()`. Nguồn: [Python: Event Loop, loop.time](https://docs.python.org/3.12/library/asyncio-eventloop.html#asyncio.loop.time).

Ngân sách trong bài bao gồm lấy tất cả các trang, thời gian giả cho giải mã và kiểm tra phản hồi. Không có retry, backoff hoặc prefetch. Nếu bổ sung retry sau này, mọi lần thử và khoảng chờ vẫn phải dùng deadline cũ, không mở ngân sách mới.

### 2.3. Deadline không phải cơ chế ngắt cứng mọi đoạn mã

Một coroutine không nhường quyền điều khiển hoặc một hàm đồng bộ đang chặn có thể làm chậm việc quan sát deadline. Cần công bố deadline là giới hạn hợp tác, không phải bảo đảm kết thúc tuyệt đối ở đúng một nano giây. Cũng cần giới hạn kích thước payload để tránh khâu giải mã kéo dài không kiểm soát.

Python 3.11 trở lên cung cấp `asyncio.timeout_at()` nhận deadline tuyệt đối. Context timeout chuyển việc hủy do chính nó gây ra thành `TimeoutError` khi thoát context; bắt lỗi ở bên ngoài context. Đây là liên hệ để thiết kế adapter, không phải một lời gọi HTTP trong bài. Xem [Python: Timeouts](https://docs.python.org/3.12/library/asyncio-task.html#timeouts).

## 3. Hủy là một kết quả điều khiển riêng

Hợp đồng cần trả lời được câu hỏi: “Người gọi không cần kết quả nữa thì điều gì tiếp tục tồn tại?”

Trong SDK giả:

- Người gọi có thể đánh dấu token đã hủy trước thao tác.
- Một mốc `cancel_at` tổng hợp có thể mô phỏng hủy trong lúc đang chờ.
- Khi quan sát hủy, phát `OperationCancelled`; không gọi trang tiếp, không retry, không trả kết quả thành công dở dang.
- Transport giải phóng handle giả bằng `finally` trước khi ngoại lệ thoát ra.
- SDK không đóng transport do người gọi truyền vào. Vòng đời client dùng chung thuộc người tạo client; vòng đời handle của một lời gọi thuộc transport.

Đối với adapter bất đồng bộ, giữ nguyên `asyncio.CancelledError` từ người gọi thay vì đổi nó thành “lỗi catalog” hay “hết dữ liệu”. Theo [Python: asyncio exceptions](https://docs.python.org/3.12/library/asyncio-exceptions.html#asyncio.CancelledError), ngoại lệ này kế thừa `BaseException` và thông thường cần được ném lại sau xử lý cần thiết.

Việc dọn tài nguyên nên đặt trong `finally` hoặc context manager. Không nuốt hủy, không tự tạo tác vụ chạy ngầm còn sống sau khi SDK trả lỗi. Python cũng khuyến cáo lan truyền hủy sau cleanup; xem [Python: Task Cancellation](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation).

`OperationCancelled` dưới đây là ngoại lệ riêng cho mô hình đồng bộ trong bộ nhớ. Nó không thay thế cơ chế cancellation của `asyncio` và không chứng minh adapter thật đã đóng socket. Những tài nguyên thật cần được thiết kế và xác minh ở lớp tích hợp tương ứng.

## 4. Lõi mô phỏng thời gian và ngoại lệ

Các khối Python ở mục 4, 5 và 6 nối tiếp nhau thành một ví dụ. Không có lệnh chạy, cài gói, ngủ thật hoặc gửi yêu cầu mạng. Đồng hồ chỉ thay đổi bằng phép gán số.

Quy tắc biên được chọn rõ ràng: nếu nhiều sự kiện có cùng thời điểm, ưu tiên **hủy**, rồi **deadline**, rồi **timeout chặng**, cuối cùng mới **hoàn thành chặng**. Chạm đúng giới hạn thời gian cũng tính là hết hạn trong mô hình này. Không suy ra thứ tự ưu tiên đó là bảo đảm của scheduler thực tế.

```python
from dataclasses import dataclass
from math import isfinite
from typing import Literal, Protocol


class SDKError(Exception):
    pass


class DeadlineExceeded(SDKError):
    pass


class OperationCancelled(SDKError):
    pass


class PhaseTimedOut(SDKError):
    def __init__(self, phase: str):
        self.phase = phase
        super().__init__(f"timeout at phase={phase}")


class ProtocolError(SDKError):
    pass


class PageLimitExceeded(SDKError):
    pass


@dataclass
class FakeClock:
    now: float = 0.0


@dataclass
class CancelToken:
    cancelled: bool = False
    cancel_at: float | None = None

    def is_cancelled(self, now: float) -> bool:
        return self.cancelled or (
            self.cancel_at is not None and now >= self.cancel_at
        )


def positive_seconds(value: float, name: str) -> None:
    if type(value) not in (int, float) or not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


def bounded_int(value: int, low: int, high: int, name: str) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")


@dataclass(frozen=True)
class PhaseTimeouts:
    pool: float = 0.20
    connect: float = 0.50
    write: float = 0.30
    read: float = 0.50

    def __post_init__(self) -> None:
        for name in ("pool", "connect", "write", "read"):
            positive_seconds(getattr(self, name), name)


@dataclass
class Budget:
    clock: FakeClock
    token: CancelToken
    deadline: float

    def checkpoint(self) -> None:
        if self.token.is_cancelled(self.clock.now):
            raise OperationCancelled("catalog operation cancelled")
        if self.clock.now >= self.deadline:
            raise DeadlineExceeded("catalog operation deadline exceeded")

    def advance(
        self,
        duration: float,
        phase: str,
        phase_limit: float | None = None,
    ) -> None:
        # Chỉ dùng thời lượng tổng hợp không âm của fixture trong bài.
        if not isfinite(duration) or duration < 0:
            raise ValueError("invalid synthetic duration")
        self.checkpoint()
        start = self.clock.now
        # Tuple: (thời điểm, độ ưu tiên, loại sự kiện).
        events = [
            (start + duration, 3, "done"),
            (self.deadline, 1, "deadline"),
        ]
        if phase_limit is not None:
            events.append((start + phase_limit, 2, "phase"))
        if self.token.cancel_at is not None:
            events.append((self.token.cancel_at, 0, "cancel"))

        when, _, event = min(events)
        self.clock.now = when
        if event == "cancel":
            raise OperationCancelled("catalog operation cancelled")
        if event == "deadline":
            raise DeadlineExceeded("catalog operation deadline exceeded")
        if event == "phase":
            raise PhaseTimedOut(phase)
        self.checkpoint()
```

`advance()` không chờ thời gian thật. Nếu hiện tại là 0,30 giây, read cần thêm 0,40 giây nhưng deadline ở 0,50, hàm chỉ đưa đồng hồ tới 0,50 rồi báo hết hạn. Không được cộng trọn 0,40 trước rồi mới phát hiện quá hạn ở 0,70, vì như vậy mô hình sẽ mô tả sai thời điểm dừng.

`FakeClock` và `CancelToken` là fixture tin cậy. Các mốc khởi tạo của chúng phải là số hữu hạn; `cancel_at=None` nghĩa là không lên lịch hủy. Không cho các mốc monotonic tổng hợp này đi qua biên tiến trình hoặc lưu như timestamp lịch.

## 5. Transport giả có vòng đời tài nguyên quan sát được

Transport chỉ giữ năm sản phẩm. Để tránh nhập nhằng, fixture không biến động, không có bộ lọc và không có trang rỗng trung gian. Lõi SDK ở mục sau vẫn chấp nhận trang rỗng có cursor tiến lên.

```python
@dataclass(frozen=True)
class Product:
    code: str
    name: str


@dataclass(frozen=True)
class Page:
    items: tuple[Product, ...]
    next_cursor: str | None


@dataclass(frozen=True)
class PageTiming:
    pool: float = 0.05
    connect: float = 0.10
    write: float = 0.05
    reads: tuple[float, ...] = (0.15, 0.15)
    decode: float = 0.05


class CatalogTransport(Protocol):
    def fetch_page(
        self,
        *,
        cursor: str | None,
        requested_size: int,
        budget: Budget,
        timeouts: PhaseTimeouts,
    ) -> Page:
        ...


class FakeCatalogTransport:
    def __init__(self, timing: PageTiming = PageTiming()):
        self.timing = timing
        self.products = (
            Product("P01", "Sổ tay"),
            Product("P02", "Bút chì"),
            Product("P03", "Thước kẻ"),
            Product("P04", "Tẩy"),
            Product("P05", "Bìa hồ sơ"),
        )
        # Chỉ fake server biết quan hệ token và vị trí.
        self._tokens = ("ka", "mb", "re", "su", "vx")
        self._offsets = {
            token: offset for offset, token in enumerate(self._tokens)
        }
        self.requests: list[tuple[str | None, int, float]] = []
        self.active_calls = 0
        self.released_calls = 0

    def fetch_page(
        self,
        *,
        cursor: str | None,
        requested_size: int,
        budget: Budget,
        timeouts: PhaseTimeouts,
    ) -> Page:
        budget.checkpoint()
        bounded_int(requested_size, 1, 100, "requested_size")
        if cursor is None:
            start = 0
        elif cursor in self._offsets:
            start = self._offsets[cursor]
        else:
            raise ProtocolError("unknown synthetic cursor")

        self.requests.append((cursor, requested_size, budget.clock.now))
        self.active_calls += 1
        try:
            for phase in ("pool", "connect", "write"):
                budget.advance(
                    getattr(self.timing, phase),
                    phase,
                    getattr(timeouts, phase),
                )
            for delay in self.timing.reads:
                budget.advance(delay, "read", timeouts.read)
            # Giải mã thuộc tổng ngân sách, không phải read inactivity.
            budget.advance(self.timing.decode, "decode")

            end = min(start + requested_size, len(self.products))
            next_cursor = (
                self._tokens[end] if end < len(self.products) else None
            )
            return Page(self.products[start:end], next_cursor)
        finally:
            # Không sleep/await; cleanup giả hoàn tất ngay.
            self.active_calls -= 1
            self.released_calls += 1
```

`active_calls` biểu diễn handle của một lời gọi giả, không phải số socket hoặc số response HTTP đã mở. `finally` bao quanh cả các chặng nên lỗi, hủy và thành công đều giảm bộ đếm về 0. Một lỗi cursor xảy ra trước khi cấp handle sẽ không làm tăng `released_calls`.

Không đặt cursor thực hay nội dung sản phẩm vào log vận hành mặc định. Trong fixture, `requests` chỉ là sổ quan sát cục bộ. Với ứng dụng thật, số trang, số phần tử, loại lỗi và chặng timeout thường đủ cho chẩn đoán cấp đầu; cursor có thể chứa hoặc tham chiếu trạng thái nhạy cảm.

## 6. Thu thập kết quả có giới hạn

API này chọn cách thu thập vào một tuple và chỉ công bố kết quả khi thành công. Nó không tự ghi vào cơ sở dữ liệu, không gọi callback cho từng phần tử và không tạo tác vụ nền. Do đó nếu trang thứ ba thất bại, người gọi nhận ngoại lệ chứ không nhận hai trang đầu dưới nhãn “hoàn tất”.

```python
StopReason = Literal["end_of_collection", "item_limit"]


@dataclass(frozen=True)
class CollectionResult:
    items: tuple[Product, ...]
    stop_reason: StopReason
    next_cursor: str | None
    pages: int


def validate_page(page: Page, requested_size: int) -> None:
    if not isinstance(page, Page) or not isinstance(page.items, tuple):
        raise ProtocolError("invalid page structure")
    if len(page.items) > requested_size:
        raise ProtocolError("server exceeded requested page size")
    if any(not isinstance(item, Product) for item in page.items):
        raise ProtocolError("invalid product structure")
    cursor = page.next_cursor
    if cursor is not None and (
        not isinstance(cursor, str) or cursor == ""
    ):
        raise ProtocolError("invalid next cursor")


def collect_products(
    transport: CatalogTransport,
    clock: FakeClock,
    token: CancelToken,
    *,
    page_size: int = 25,
    max_items: int = 100,
    max_pages: int = 20,
    total_timeout: float = 4.0,
    timeouts: PhaseTimeouts = PhaseTimeouts(),
    start_cursor: str | None = None,
) -> CollectionResult:
    bounded_int(page_size, 1, 100, "page_size")
    bounded_int(max_items, 0, 1000, "max_items")
    bounded_int(max_pages, 1, 100, "max_pages")
    positive_seconds(total_timeout, "total_timeout")
    if start_cursor is not None and (
        not isinstance(start_cursor, str) or start_cursor == ""
    ):
        raise ValueError("start_cursor must be a non-empty string or None")

    # Chỉ tạo một deadline cho toàn lời gọi.
    budget = Budget(clock, token, clock.now + total_timeout)
    budget.checkpoint()
    if max_items == 0:
        # Không đọc dữ liệu, không khẳng định catalog đã hết.
        return CollectionResult((), "item_limit", start_cursor, 0)

    items: list[Product] = []
    requested_cursors: set[str | None] = set()
    cursor = start_cursor
    pages = 0

    while True:
        budget.checkpoint()
        if pages >= max_pages:
            raise PageLimitExceeded("catalog page budget exceeded")
        if cursor in requested_cursors:
            raise ProtocolError("pagination cursor cycle")
        requested_cursors.add(cursor)

        requested_size = min(page_size, max_items - len(items))
        page = transport.fetch_page(
            cursor=cursor,
            requested_size=requested_size,
            budget=budget,
            timeouts=timeouts,
        )
        budget.checkpoint()
        validate_page(page, requested_size)
        if (
            page.next_cursor is not None
            and page.next_cursor in requested_cursors
        ):
            raise ProtocolError("pagination cursor cycle")

        items.extend(page.items)
        pages += 1
        budget.checkpoint()
        if page.next_cursor is None:
            return CollectionResult(
                tuple(items), "end_of_collection", None, pages
            )
        if len(items) >= max_items:
            return CollectionResult(
                tuple(items), "item_limit", page.next_cursor, pages
            )
        cursor = page.next_cursor
```

### 6.1. Các bất biến cần đọc ra từ mã

Sơ đồ dưới đây tóm tắt luồng thu thập; lỗi ở kiểm tra đầu vào xảy ra trước khi cấp handle. Chặng fetch dùng `Budget` để quan sát hủy và thời gian ngay bên trong lần chờ giả, không chỉ tại ranh giới hai trang.

```mermaid
flowchart TD
    A["Kiểm tra cấu hình và tạo một deadline"] --> B["Checkpoint hủy và deadline"]
    B --> C{"max_items bằng 0?"}
    B -->|Hết hạn hoặc đã hủy| X["Ném ngoại lệ, không công bố dữ liệu dở"]
    C -->|Có| Z["Trả item_limit, không gọi transport"]
    C -->|Không| D["Checkpoint, kiểm tra trần trang và cursor đã dùng"]
    D -->|Không hợp lệ| X
    D -->|Hợp lệ| E["Fetch với kích thước theo phần còn lại và Budget chung"]
    E -->|Lỗi hoặc hủy| F["Giải phóng qua finally nếu đã cấp handle giả"]
    F --> X
    E -->|Thành công| G["finally giải phóng handle, rồi xác thực trang và cursor"]
    G -->|Sai giao thức| X
    G -->|Hợp lệ| H["Thêm phần tử, tăng số trang và checkpoint"]
    H -->|Hết hạn hoặc đã hủy| X
    H -->|Còn ngân sách| I{"next_cursor là None?"}
    I -->|Có| J["Trả end_of_collection"]
    I -->|Không| K{"Đã đủ max_items?"}
    K -->|Có| L["Trả item_limit cùng cursor tiếp"]
    K -->|Không| D
```

- Mỗi lượt hợp lệ bắt đầu với `len(items) < max_items`, nên `requested_size` luôn dương.
- Phản hồi không vượt `requested_size`, nên cộng cả trang không thể vượt `max_items`.
- Không gọi transport lần tiếp nếu đã hết catalog hoặc đủ phần tử.
- Số lời gọi transport không vượt `max_pages`; trần trang vẫn bảo vệ trước chuỗi trang rỗng với token luôn mới.
- Một cursor đã yêu cầu không được yêu cầu lần thứ hai trong cùng thao tác.
- Mọi `advance()` dùng chung đối tượng `Budget` nên trang sau không được cấp lại thời gian.

Giới hạn số phần tử không đồng nghĩa giới hạn tuyệt đối số byte: một tên sản phẩm hoặc trường mở rộng có thể rất lớn. Lớp adapter phải có hạn mức body, số trường và kích thước trường trước hoặc trong giải mã. Mô hình này chỉ giữ `Product(code, name)` tin cậy, chưa phải bộ giải mã payload HTTP không tin cậy.

### 6.2. Nếu muốn API lười

Một `iter_products()` hoặc async iterator giúp người dùng xử lý từng phần tử mà không giữ tất cả kết quả trong bộ nhớ. Đổi lại, hợp đồng phức tạp hơn:

- Phần tử đã phát không thể thu hồi khi trang sau thất bại.
- Deadline bắt đầu khi tạo iterator hay khi bắt đầu lấy phần tử phải được công bố.
- Nếu deadline tính theo thời gian thực đã trôi, thời gian người dùng xử lý giữa hai lần lấy tiếp cũng tiêu ngân sách.
- Người dùng dừng vòng lặp sớm phải có cách đóng iterator và giải phóng response còn mở.

Bài chọn API thu thập có trần và không giữ response mở giữa các trang để hợp đồng đơn giản hơn. Không cần prefetch hay song song để đạt mục tiêu này.

## 7. Đối chiếu bằng số liệu tổng hợp

Mỗi cursor tiếp chỉ được kiểm tra chu trình khi khác `None`. Mỗi ca là một thao tác độc lập với `FakeClock()` và `FakeCatalogTransport()` mới; không cộng thời gian hoặc bộ đếm giữa các ca. Các mốc trong bảng được làm tròn đến hai chữ số thập phân. Do `float` có sai số biểu diễn, các ca cần so sánh biên đúng bằng trong một bộ kiểm thử riêng nên dùng đồng hồ số nguyên theo tick và quy đổi thời lượng nhất quán.

Một trang mặc định tốn:

```text
pool    0,05
connect 0,10
write   0,05
read    0,15 + 0,15
 decode 0,05
-----------------
Tổng    0,55 giây tổng hợp
```

### 7.1. Lấy ba phần tử, không lấy thừa

Giả định `page_size=2`, `max_items=3`, `max_pages=10`, `total_timeout=4.0`.

| Lần gọi | Cursor vào | Kích thước yêu cầu | Phần tử | Cursor tiếp | Thời điểm xong |
| --- | --- | ---: | --- | --- | ---: |
| 1 | `None` | 2 | P01, P02 | `re` | 0,55 |
| 2 | `re` | 1 | P03 | `su` | 1,10 |

Kết quả kỳ vọng: `items=(P01, P02, P03)`, `stop_reason="item_limit"`, `next_cursor="su"`, `pages=2`. `active_calls=0`, `released_calls=2`. Không có lần gọi thứ ba.

Nếu tiếp tục bằng `start_cursor="su"` trên cùng snapshot với ngân sách mới của một lời gọi mới, phần tử đầu tiếp theo là P04. Không đưa deadline cũ hoặc cursor này sang một snapshot khác mà không có bảo đảm từ hợp đồng server.

### 7.2. Hết catalog trước giới hạn

Với `page_size=2`, `max_items=10`, ngân sách 4,0 giây: ba trang lần lượt chứa 2, 2, 1 sản phẩm. Trang cuối trả `None`, tổng thời gian tổng hợp là 1,65 giây. Kết quả có năm sản phẩm và lý do `end_of_collection`.

### 7.3. Timeout chặng trước deadline

Giữ thời gian trang mặc định nhưng đặt `PhaseTimeouts(read=0.10)`. Tới chặng read đầu tiên, đồng hồ đang ở 0,20. Cần đợi 0,15, trong khi giới hạn riêng là 0,10; mô hình dừng ở 0,30 với `PhaseTimedOut.phase == "read"`.

Kết quả không phải trang rỗng. `active_calls=0`, `released_calls=1`, không có lần gọi trang thứ hai.

### 7.4. Từng chặng đều hợp lệ nhưng toàn thao tác hết hạn

Đặt `max_items=5`, `page_size=2`, `total_timeout=0.80`. Trang đầu hoàn tất ở 0,55. Trang hai lần lượt kết thúc pool ở 0,60, connect ở 0,70, write ở 0,75. Read đầu cần tới 0,90 nhưng deadline ở 0,80, nên lỗi là `DeadlineExceeded` tại 0,80.

Không trả hai sản phẩm của trang đầu dưới nhãn thành công. Có hai lời gọi được giải phóng. Điều này chứng minh vì sao kiểm tra deadline chỉ trước từng trang là chưa đủ.

### 7.5. Hủy giữa một lần chờ

Đặt `CancelToken(cancel_at=0.32)`, còn lại mặc định. Read đầu của trang đầu bắt đầu ở 0,20 và định kết thúc ở 0,35. Sự kiện hủy ở 0,32 đến trước, nên lỗi là `OperationCancelled`, đồng hồ dừng ở 0,32 và handle được giải phóng.

Nếu `cancel_at=0.80` đồng thời `deadline=0.80`, ưu tiên hủy theo quy ước mô hình. Trong một adapter thật, phải kiểm tra quy tắc phân loại các tình huống tranh chấp, không dựa vào thứ tự ngẫu nhiên của callback.

### 7.6. Không có phần tử nào được yêu cầu

Với `max_items=0` và token chưa hủy: trả tuple rỗng, lý do `item_limit`, `pages=0`, giữ `start_cursor` làm điểm bắt đầu có thể dùng lại. Không gọi transport.

Nếu token đã bị hủy, checkpoint xảy ra trước nhánh 0 và vẫn phát `OperationCancelled`. Đây là lựa chọn có chủ ý: thao tác đã hủy không báo thành công, kể cả khi nó không cần đọc trang.

## 8. Ma trận ca biên để thiết kế kiểm thử

Bảng sau là đặc tả các ca giả để người học phân tích hoặc viết kiểm thử ở bước riêng, không phải kết quả thực thi trong bài.

| Dữ kiện giả | Quan sát cần có | Ý nghĩa |
| --- | --- | --- |
| Trang rỗng, cursor mới | Tiếp tục nếu còn trần trang và thời gian | Không suy diễn hết từ số phần tử |
| Trang rỗng, `next_cursor=None` | Thành công kết thúc | Sentinel kết thúc được xử lý riêng |
| Cursor A trả lại A | `ProtocolError`, không gọi lại A | Chặn vòng lặp trực tiếp |
| A → B → A | `ProtocolError` khi thấy A quay lại | Chặn chu trình nhiều bước |
| Mỗi trang rỗng đều có token mới | Dừng ở `max_pages` nếu deadline chưa đến | Tập cursor không đủ bảo vệ mọi vòng lặp |
| Server trả 3 khi yêu cầu 2 | `ProtocolError`, không lặng lẽ cắt | Giữ tính đúng của giới hạn và cursor |
| Trang cuối có đúng phần tử thứ `max_items` | `end_of_collection` | Thứ tự xét lý do dừng nhất quán |
| Đạt `max_pages`, vẫn còn cursor và thiếu phần tử | `PageLimitExceeded` | Không báo đã hết catalog |
| Đạt `max_pages` nhưng trang vừa nhận đã hết | Thành công | Không từ chối kết quả đã kết thúc hợp lệ |
| Thời gian decode vượt phần ngân sách còn lại | `DeadlineExceeded` | Tổng thời gian không chỉ có chờ đọc |
| Đầu vào âm, `True`, NaN hoặc vô cực ở sai miền | `ValueError` trước transport | Từ chối cấu hình không xác định |
| Token hủy trước lời gọi | Không có handle mới | Hủy được quan sát trước tác dụng phụ |

Không mặc định khử trùng theo `code` để che lỗi phân trang. Nếu dữ liệu động có phần tử lặp, SDK cần quy ước rõ liệu giới hạn tính theo bản ghi nhận được hay sản phẩm duy nhất. Fixture snapshot của bài không có tình huống đó.

## 9. Đưa hợp đồng này vào ứng dụng Python

### CLI

CLI truyền ngân sách hữu hạn vào SDK, phân biệt “đã lấy đủ số yêu cầu” với “đã hết catalog”. Khi người dùng ngắt, lớp giao diện chuyển ý định đó sang cơ chế hủy của adapter. Không in một bảng dữ liệu dở dang rồi kết thúc bằng thông báo thành công nếu hợp đồng đang là thu thập nguyên tử.

### Dịch vụ web và tác vụ nền

Trong ASGI, adapter bất đồng bộ nên nhận deadline còn lại từ tầng gọi và giữ cancellation của task. Trong WSGI hoặc worker đồng bộ, token và checkpoint chỉ có tác dụng ở nơi chúng được kiểm tra; không hứa rằng một token có thể ngắt một hàm chặn bất kỳ.

Nếu yêu cầu web không còn người nhận kết quả, không mặc định tiếp tục tải catalog trong nền. Nếu đó là một job độc lập đã được chấp nhận, vòng đời job phải được mô tả riêng, thay vì vô tình tách ra khỏi vòng đời request.

### Trách nhiệm của adapter HTTP

Khi xây adapter cho API do mình sở hữu, ánh xạ timeout riêng của thư viện thành loại lỗi SDK rõ ràng và giữ nguyên nguyên nhân. Phân biệt lỗi timeout transport với deadline ngoài cùng; không gom mọi `TimeoutError` từ bất kỳ mã bên trong nào thành `DeadlineExceeded`.

Nếu dùng context timeout của `asyncio`, có thể theo dõi trạng thái hết hạn của chính context để hỗ trợ việc phân loại. Không che chắn toàn bộ công việc khỏi hủy chỉ để tránh thấy ngoại lệ. Cleanup bất đồng bộ cũng cần chính sách hữu hạn; mô hình `finally` tức thời ở đây không chứng minh cleanup thực sẽ luôn đúng hạn.

Các tài nguyên như response đang stream cần được đóng theo hợp đồng của thư viện, kể cả khi không tiêu thụ hết body. Client dùng chung không nên bị đóng bởi một thao tác thất bại đơn lẻ. Cần tách trách nhiệm đóng response theo lượt gọi khỏi trách nhiệm đóng client lúc ứng dụng dừng.

### Quan sát và phát hành

Hợp đồng công khai nên ghi đơn vị giây, giá trị mặc định, cách tính deadline, miền tham số, lý do dừng và loại ngoại lệ. Đổi từ trả phần dữ liệu đã có sang ném lỗi, hoặc đổi thời điểm bắt đầu deadline, đều có thể phá cách ứng dụng gọi đang hoạt động.

Những số đo hữu ích gồm số trang đã thử, số trang hoàn tất, số phần tử công bố, thời gian đã dùng, thời gian còn lại và chặng lỗi. Phân biệt số phần tử nội bộ đã nhận với số phần tử thực sự trả cho người gọi. Không ghi “returned_items=2” cho một thao tác nguyên tử đã ném lỗi trước khi trả kết quả.

## Sản phẩm mẫu: bản xem catalog có giới hạn

Một CLI nội bộ cần xem tối đa ba sản phẩm đầu trong snapshot năm sản phẩm P01–P05 của mục 5. Nhóm phát triển sở hữu catalog hư cấu này và chọn `page_size=2`, `max_items=3`, `max_pages=10`, `total_timeout=4.0`; mỗi chặng dùng thời lượng mặc định. Đầu ra phải cho giao diện biết có thể hiển thị đủ ba dòng nhưng chưa được ghi “đã hết catalog”.

Sản phẩm mã nguồn hoàn chỉnh là các khối Python nối tiếp ở mục 4–6, cộng khối sử dụng dưới đây. Khối này chỉ mô tả cách ghép các thành phần trong bộ nhớ, không có điểm truy cập mạng hoặc lệnh thực thi. Bảng sau là đầu ra suy diễn bằng tay, không phải kết quả chạy mã.

```python
clock = FakeClock()
token = CancelToken()
transport = FakeCatalogTransport()

result = collect_products(
    transport,
    clock,
    token,
    page_size=2,
    max_items=3,
    max_pages=10,
    total_timeout=4.0,
    timeouts=PhaseTimeouts(),
)

view = {
    "rows": tuple((item.code, item.name) for item in result.items),
    "stop_reason": result.stop_reason,
    "next_cursor": result.next_cursor,
    "pages": result.pages,
}
```

| Thành phần đầu ra | Giá trị suy diễn |
| --- | --- |
| `view["rows"]` | `(("P01", "Sổ tay"), ("P02", "Bút chì"), ("P03", "Thước kẻ"))` |
| `view["stop_reason"]` | `"item_limit"` |
| `view["next_cursor"]` | `"su"` |
| `view["pages"]` | `2` |
| Sổ yêu cầu `transport.requests` | Hai lượt: cursor `None`, kích thước 2, bắt đầu 0,00; cursor `"re"`, kích thước 1, bắt đầu 0,55 |
| `clock.now`, làm tròn hai chữ số | `1.10` giây tổng hợp |
| `active_calls` / `released_calls` | `0` / `2` |

Ba quyết định thiết kế làm đầu ra này đáng tin:

1. **Yêu cầu vừa phần còn lại:** trang hai chỉ xin một sản phẩm, nên cursor `"su"` nằm ngay sau P03. Không có P04 bị cắt khỏi một trang đã tiêu thụ, do đó điểm tiếp tục không bỏ sót phần dư trong snapshot này.
2. **Một ngân sách cho cả thao tác:** cả hai trang dùng chung `Budget`; 1,10 giây gồm cả hai lần giải mã. Chỉ đặt timeout read không đủ chứng minh tổng lời gọi còn trong 4,0 giây.
3. **Công bố kết quả sau cùng:** `view` chỉ hình thành sau khi `collect_products` thành công. `finally` của từng fetch đã trả bộ đếm handle về 0; không giao trách nhiệm đóng transport dùng chung cho `view`.

**Nhánh ngoại lệ đầu-cuối:** xét một ca độc lập với fixture mới, giữ mọi cấu hình nhưng đổi `total_timeout=0.80`. Trang một được giữ nội bộ ở 0,55; trang hai hết hạn trong read đầu ở 0,80. Lời gọi phát `DeadlineExceeded`, không tạo `result` hay `view` của ca đó; handle giả trở về 0 và hai lần gọi đã được giải phóng. Giao diện nhận lỗi ở tầng gọi, không dựng bảng hai dòng rồi gắn nhãn hoàn tất. Không thử lại, không tạo job nền và không tái dùng kết quả từ ca thành công trước.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Luôn xin `page_size`, rồi cắt danh sách về `max_items` | Cursor đã đi qua cả trang; phần bị cắt có thể mất khi tiếp tục | Sai: xin 2 khi chỉ còn 1 chỗ. Đúng: xin `min(page_size, remaining_items)` và từ chối trang vượt kích thước yêu cầu. |
| Gặp `items=()` là báo hết catalog | Trang rỗng vẫn có thể mang cursor mới, nên bỏ sót phần sau | Chỉ kết luận hết từ `next_cursor is None`; trang rỗng có token mới vẫn chịu `max_pages` và deadline. |
| Mỗi lần lặp lại đặt `deadline = now + total_timeout` | Trang sau được cấp ngân sách mới; toàn thao tác có thể kéo dài không giới hạn đã hứa | Tạo đúng một `Budget` trước vòng lặp và truyền cùng đối tượng xuống mọi fetch. |
| Coi read timeout 0,50 giây là giới hạn đọc toàn bộ body | Mỗi chunk đến trước 0,50 giây vẫn hợp lệ dù tổng thời gian quá dài | Giữ timeout read theo từng lần chờ và một deadline ngoài cùng, gồm cả decode; không thay thế cái này bằng cái kia. |
| Bắt lỗi hoặc hủy rồi trả `()` | Người gọi không phân biệt catalog rỗng thật với thất bại, dễ xóa hoặc hiển thị sai dữ liệu | Giữ `OperationCancelled`, `DeadlineExceeded`, `PhaseTimedOut` là ngoại lệ riêng trong mô hình; không trả `CollectionResult` thành công cho các nhánh này. |
| Chỉ phát hiện token lặp, không có trần trang | Chuỗi trang rỗng với token luôn mới không lặp nhưng cũng không tiến về số phần tử | Thêm `max_pages` hữu hạn; nếu nhận đủ số trang mà còn cursor và chưa đủ phần tử, phát `PageLimitExceeded` trước lần gọi tiếp. |
| Kiểm tra chu trình với cả `next_cursor=None` | `None` đã có trong tập cursor yêu cầu đầu tiên nên trang cuối hợp lệ bị báo lỗi | Kiểm tra `page.next_cursor is not None` trước khi tra tập; sentinel kết thúc không phải token tiếp tục. |
| Chỉ giảm bộ đếm handle trên nhánh thành công, hoặc đóng luôn client dùng chung khi lỗi | Lỗi/hủy để lại tài nguyên theo lượt gọi, hoặc làm hỏng thao tác khác | Đặt giải phóng handle vào `finally` của fetch; để chủ sở hữu quản lý vòng đời transport/client dùng chung. |

## Bài thực hành

Không kết nối dịch vụ ngoài hay thực thi mã. Mỗi bài là một ca độc lập, chỉ phân tích fixture và thời lượng đã nêu; bắt đầu ở `FakeClock(now=0.0)` với token chưa hủy nếu đề không nói khác. Các mốc thời gian là số thập phân lý tưởng để đối chiếu bằng tay, không dùng sai số `float` làm dữ kiện.

1. **Cơ bản, giới hạn phần tử:** Với `page_size=2`, `max_items=4`, catalog năm sản phẩm, transport được gọi bao nhiêu lần, cursor tiếp là gì và tổng thời gian giả bao nhiêu? Dùng `max_pages=10`, `total_timeout=4.0` và thời lượng mặc định. Nộp bảng kích thước yêu cầu từng trang, mã sản phẩm trả về, `stop_reason`, `pages` và hai bộ đếm tài nguyên cuối ca.
2. **Biên thời gian:** Đặt deadline là 0,70 giây. Sau khi trang đầu kết thúc ở 0,55, chặng nào của trang hai trùng deadline? Theo quy tắc biên, lỗi nào thắng? Dùng `page_size=2`, `max_items=5`, `max_pages=10` và timeout chặng mặc định. Nộp các mốc pool/connect của trang hai, loại lỗi, số lần gọi đã cấp handle và giải thích có được trả hai phần tử đầu hay không.
3. **Biên giao thức không có tiến triển:** Một transport khác trả các trang rỗng với token mới mãi. Vì sao `max_items=1` và phát hiện chu trình vẫn chưa đủ? Đặc tả giả cho ba phản hồi là `items=()` với cursor tiếp lần lượt `"r1"`, `"r2"`, `"r3"`, mỗi trang tốn 0,55 giây, cleanup tức thời; dùng `page_size=2`, `max_pages=3`, `total_timeout=4.0`. Nộp ba cursor yêu cầu, thời điểm dừng, ngoại lệ và bộ đếm giải phóng; quyết định liệu có yêu cầu trang thứ tư không. Chỉ lập bảng từ đặc tả, không cài đặt transport mới.
4. **Thiết kế hợp đồng thay thế:** Nếu muốn trả phần dữ liệu đã có khi hết thời gian, cần đổi kiểu kết quả và tài liệu thế nào để người dùng không nhầm thành hoàn tất? Dữ kiện riêng: năm sản phẩm, `page_size=2`, `max_items=5`, `max_pages=10`, deadline 0,80 giây, thời lượng mặc định. Không sửa mã lõi. Nộp một bản ghi kết quả đề xuất cho ca này và ba quy tắc nghiệm thu: phân biệt hoàn tất/chưa hoàn tất, xử lý điểm tiếp tục chưa bảo đảm, và giữ ý nghĩa hủy tách khỏi thành công một phần.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. Hai lần gọi, mỗi lần yêu cầu 2; nhận P01 đến P04. Cursor tiếp là `vx`, lý do `item_limit`, tổng 1,10 giây tổng hợp. Bảng yêu cầu là `(None, 2)` rồi `("re", 2)`; `pages=2`, `active_calls=0`, `released_calls=2`. Còn P05 trong catalog nên không được ghi `end_of_collection`; không cần trang thứ ba vì đã đủ bốn phần tử.
2. Pool trang hai kết thúc ở 0,60; connect định kết thúc ở 0,70. Deadline thắng sự kiện hoàn tất chặng ở cùng mốc, nên `DeadlineExceeded` thắng. Đây không phải `PhaseTimedOut("connect")` vì timeout riêng connect là 0,50 giây, chưa hết. Đã cấp rồi giải phóng hai handle; cuối ca `active_calls=0`, `released_calls=2`. Hai sản phẩm trang một chỉ là dữ liệu nội bộ, không được trả dưới hợp đồng thu thập nguyên tử.
3. Số phần tử không tăng, token không lặp, nên cần trần trang và deadline chung để tạo điểm dừng hữu hạn. Ba yêu cầu dùng cursor `None`, `"r1"`, `"r2"`; hoàn thành ở 0,55, 1,10, 1,65 giây. Lượt lặp kế thấy `pages=3` nên phát `PageLimitExceeded` tại 1,65, không yêu cầu `"r3"`. `active_calls=0`, `released_calls=3`; deadline 4,0 chưa đến nên không phải `DeadlineExceeded`.
4. Dùng một kiểu kết quả phân biệt rõ dữ liệu chưa hoàn tất, chẳng hạn trạng thái `incomplete`, nguyên nhân dừng và quy tắc tiếp tục. Phải xác định cursor có còn dùng được hay không; không tự hứa resume nếu thất bại ở giữa trang. Đây là thay đổi hợp đồng, không phải chỉ thêm một `except` trả danh sách. Một bản ghi thận trọng cho ca này là `status="incomplete"`, `items=(P01, P02)`, `cause="deadline"`, `completed_pages=1`, `resume_cursor=None`, `resumable=False`. Chỉ công bố trang đã chấp nhận đầy đủ; không ghép phần chưa hoàn thành của trang hai. Ba tiêu chí nghiệm thu: giao diện không gắn nhãn hoàn tất cho `incomplete`; không quảng bá điểm resume nếu hợp đồng chưa bảo đảm; hủy vẫn lan truyền riêng và không bị chuyển thành `incomplete` ngoài ý người gọi. Đây là đề xuất API khác, không phải hành vi của `collect_products` hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. `page_size`, `max_items` và `max_pages` giới hạn ba đại lượng khác nhau thế nào?
2. Vì sao nhiều lần chờ read đều hợp lệ vẫn có thể làm thao tác hết deadline?
3. Một callback đã ghi từng sản phẩm ra ngoài có còn phù hợp với cam kết thu thập nguyên tử của bài không? Vì sao?
4. Token hủy có bảo đảm ngắt ngay một hàm đồng bộ đang chặn không? Điểm nào quyết định lúc quan sát hủy?
5. Giải thích vì sao điều kiện `page.next_cursor in requested_cursors` cần loại sentinel `None` trước.
6. Sau một trang thất bại, vì sao cần giải phóng handle của lượt gọi nhưng không tự đóng client dùng chung?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. `page_size` chặn số phần tử yêu cầu cho từng trang; `max_items` chặn tổng phần tử được công bố; `max_pages` chặn số lần yêu cầu trang. Chúng không thay thế nhau vì số trang có thể tăng mà số phần tử không tăng.
2. Read timeout tính từng khoảng chờ, còn deadline tính thời gian cộng dồn của toàn thao tác. Các chunk đều đến đúng hạn riêng nhưng tổng chờ, các chặng khác và decode vẫn có thể dùng hết ngân sách chung.
3. Không, nếu callback đã tạo tác dụng phụ không thể thu hồi khi trang sau lỗi. Mã của bài chỉ công bố tuple ở cuối và không dùng callback; muốn phát từng phần phải mô tả hợp đồng khác cùng cách xử lý tác dụng phụ.
4. Không. Token là cơ chế hợp tác: chỉ khi mã tới checkpoint hoặc chặng giả có hỗ trợ quan sát hủy thì ý định hủy mới được xử lý. Nó không tự cắt ngang một hàm chặn tùy ý.
5. `None` đầu vào biểu diễn trang đầu, còn `None` đầu ra biểu diễn hết. Cùng một giá trị kỹ thuật nhưng khác vai trò trong giao thức; terminal sentinel không phải token quay vòng. Nếu tra tập mà không loại nó, một trang cuối hợp lệ có thể bị báo `ProtocolError` vì tập đã chứa `None` từ yêu cầu đầu.
6. Handle thuộc lần fetch nên phải được giải phóng cả khi lỗi hoặc hủy. Client dùng chung thuộc vòng đời ứng dụng, có thể đang phục vụ thao tác khác; đóng nó ở một lỗi đơn lẻ sẽ làm ảnh hưởng ngoài phạm vi lời gọi.

</details>

## Checklist trước khi xuất bản

- [ ] Tài liệu nêu miền hợp lệ của `page_size`, `max_items`, `max_pages`, đơn vị giây và cách từ chối `bool`, giá trị âm hoặc không hữu hạn ở sai miền.
- [ ] Mỗi thao tác tạo đúng một deadline, truyền chung `Budget` qua mọi trang và tính cả thời gian decode.
- [ ] Mỗi trang yêu cầu không vượt phần số lượng còn lại; phản hồi vượt kích thước yêu cầu bị từ chối thay vì cắt rồi làm mất điểm tiếp tục.
- [ ] Trang rỗng có cursor mới không bị coi là hết; sentinel `None` được xử lý riêng trước khi kiểm tra chu trình cursor.
- [ ] Trần trang dừng chuỗi token mới vô hạn bằng `PageLimitExceeded`, không yêu cầu trang thứ `max_pages + 1`.
- [ ] Nhánh hết catalog đúng lúc đủ `max_items` trả `end_of_collection`; nhánh đủ phần tử nhưng còn cursor trả `item_limit`.
- [ ] Nhánh `max_items=0` không gọi transport, giữ điểm bắt đầu và vẫn quan sát token hủy tại checkpoint đầu.
- [ ] Phân biệt timeout chặng, deadline và hủy; quy tắc sự kiện cùng mốc được mô tả theo mô hình tổng hợp, không hứa là thứ tự của scheduler thực.
- [ ] Mọi nhánh fetch đã cấp handle đều có cleanup trong `finally`; tài liệu không đánh đồng bộ đếm giả với bằng chứng đóng socket thật.
- [ ] Lỗi/hủy không công bố phần dữ liệu nội bộ như kết quả thành công; vòng đời transport/client dùng chung không bị một lời gọi thất bại kết thúc.
- [ ] Case và đáp án chỉ dùng catalog sở hữu hư cấu, thời lượng tĩnh và suy luận bằng tay; không chứa thao tác mạng, lệnh chạy hoặc số liệu tự nhận là đo thực tế.
- [ ] Giao diện và log phân biệt phần tử nhận nội bộ với phần tử thực trả; không ghi cursor hay nội dung sản phẩm vào log vận hành mặc định.

## Kết luận

Một SDK phân trang đáng tin cần ba trần độc lập: phần tử, số trang và thời gian. Mỗi thao tác chỉ có một deadline; timeout chặng giúp phát hiện nơi chờ quá lâu nhưng không thay thế deadline. Hủy phải dừng công việc thuộc thao tác, giải phóng tài nguyên và giữ nguyên ý nghĩa, thay vì bị đổi thành danh sách rỗng hoặc thành công một phần.

Trong ví dụ catalog giả, mọi quyết định đều có thể đọc ra từ hợp đồng: cursor là dữ liệu mờ, trang rỗng chưa chắc đã hết, giới hạn còn lại làm nhỏ yêu cầu kế tiếp, và tài nguyên giả được giải phóng qua `finally`. Đó là nền tảng để sau này xây adapter HTTP, kiểm thử tích hợp và phát hành SDK mà không thay đổi bất ngờ hành vi người gọi đang dựa vào.

## Tài liệu tham khảo

- [Google AIP-158: Pagination](https://google.aip.dev/158)
  Tra cứu token phân trang mờ, kích thước trang và cách nhận biết còn trang tiếp; đối chiếu với các lựa chọn riêng của catalog giả trong bài.
- [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/)
  Tra cứu bốn loại timeout connect, read, write, pool và phạm vi thời gian chờ của từng loại; không nhầm read timeout với tổng ngân sách thao tác.
- [Python 3.12: asyncio Timeouts](https://docs.python.org/3.12/library/asyncio-task.html#timeouts)
  Tra cứu `timeout_at()`, deadline tuyệt đối và phạm vi chuyển hủy do context timeout thành `TimeoutError` khi thiết kế adapter bất đồng bộ.
- [Python 3.12: asyncio.CancelledError](https://docs.python.org/3.12/library/asyncio-exceptions.html#asyncio.CancelledError)
  Tra cứu phân cấp ngoại lệ và yêu cầu thông thường phải ném lại hủy sau xử lý cần thiết; phân biệt với ngoại lệ riêng của mô hình đồng bộ.
- [Python 3.12: Event Loop, loop.time()](https://docs.python.org/3.12/library/asyncio-eventloop.html#asyncio.loop.time)
  Tra cứu đồng hồ monotonic của event loop để tạo deadline cùng hệ quy chiếu, không trộn với timestamp lịch.
