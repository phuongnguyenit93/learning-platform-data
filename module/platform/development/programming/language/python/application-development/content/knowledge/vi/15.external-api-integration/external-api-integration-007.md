# Đặt circuit breaker tại adapter dịch vụ ngoài, chọn lỗi được tính và kiểm chứng trạng thái đóng, mở, thăm dò phục hồi

> **Trọng tâm bài học:** Đặt circuit breaker tại adapter và chỉ tính những kết quả đã được phân loại theo hợp đồng của dịch vụ ngoài. **Nguyên tắc cốt lõi:** Kiểm chứng cả quyền gọi transport, bộ đếm lỗi và phép thử phục hồi; lỗi từ chối cục bộ không phải một lỗi upstream mới.

## Mục tiêu học tập

- Xác định ranh giới adapter phù hợp để đặt breaker và giữ quy tắc nghiệp vụ khỏi phụ thuộc vào HTTP.
- Phân biệt lỗi được tính, lỗi không được tính và lời gọi bị breaker từ chối trước khi chạm nhà cung cấp.
- Giải thích chuyển trạng thái đóng, mở và thăm dò phục hồi.
- Kiểm chứng chuyển trạng thái bằng đồng hồ giả và transport giả, không dùng `sleep()`.
- Nhận diện phần cần bổ sung khi đưa thiết kế vào máy chủ WSGI, ASGI hoặc hệ thống tác vụ nền.

Ứng dụng Python có thể gọi API ngoài từ một lệnh CLI, một request web hay một tác vụ nền. Khi nhà cung cấp liên tục lỗi hoặc phản hồi quá chậm, việc tiếp tục gửi mọi lời gọi sẽ giữ tài nguyên của chính ứng dụng: luồng xử lý, kết nối, bộ nhớ và thời gian chờ của người dùng. Circuit breaker, hay bộ ngắt mạch, tạm ngừng các lời gọi đến một phụ thuộc đang có dấu hiệu hỏng và cho một lượng nhỏ lời gọi thử lại sau thời gian chờ.

Bài này dùng adapter đọc giá từ một dịch vụ giả lập. Toàn bộ ví dụ chạy theo mô hình đồng bộ, tuần tự, không gọi mạng thật, không cần khóa API và không cần cài thư viện ngoài. Các ngưỡng là dữ kiện minh họa, không phải cấu hình mặc định cho mọi hệ thống.

## 1. Đặt breaker tại ranh giới adapter

Adapter dịch vụ ngoài chuyển giao diện của ứng dụng sang giao thức của nhà cung cấp. Ví dụ, nghiệp vụ cần `get_price(sku)` và nhận một số nguyên theo đồng Việt Nam; nó không cần biết mã HTTP hay định dạng JSON của nhà cung cấp.

```mermaid
flowchart TD
    A["CLI / HTTP handler / background task"] --> B["Dịch vụ nghiệp vụ"]
    B --> C["PricingAdapter: kiểm tra đầu vào cục bộ"]
    C -->|Không hợp lệ| D["ValueError: không gọi transport"]
    C -->|Hợp lệ| E["Xin phép circuit breaker"]
    E -->|Từ chối| F["CircuitOpen: không gọi transport"]
    E -->|Cho phép| G["Gọi transport với timeout"]
    G -->|Có phản hồi| H["Kiểm tra HTTP và hợp đồng dữ liệu"]
    G -->|Ngoại lệ transport| I["Phân loại và ghi nhận kết quả vào breaker"]
    H --> I
    I --> J["Trả giá hợp lệ hoặc truyền ngoại lệ cho tầng gọi"]
```

Đặt breaker trong adapter giúp mọi đường gọi cùng một phụ thuộc dùng chung chính sách. Nếu mỗi handler tự tạo một breaker, số lỗi sẽ bị chia nhỏ và trạng thái dễ bị đặt lại ở mỗi request. Khởi tạo breaker theo vòng đời ứng dụng hoặc worker, rồi tiêm vào adapter. Với CLI chạy một lần, trạng thái chỉ tồn tại trong lần chạy đó; breaker thường có ích hơn khi CLI xử lý nhiều mục hoặc có nhiều lời gọi trong cùng phiên.

Chọn khóa breaker theo một miền lỗi có ý nghĩa, chẳng hạn `pricing.read`. Không dùng một breaker chung cho tất cả API ngoài. Cũng không tạo breaker theo từng `sku` hay từng request: số lượng trạng thái sẽ tăng không kiểm soát và mỗi trạng thái có quá ít mẫu. Hai endpoint của cùng nhà cung cấp chỉ nên chia sẻ breaker khi sự cố của chúng thực sự liên quan và chính sách lỗi phù hợp với cả hai.

Ranh giới kết quả rất quan trọng. Nếu chỉ bọc thao tác gửi HTTP, transport có thể trả bình thường một phản hồi `503`; breaker sẽ tưởng lời gọi thành công. Adapter phải diễn giải HTTP và kiểm tra dữ liệu cần thiết **bên trong** phần được breaker quan sát. Kiểm tra đầu vào do ứng dụng kiểm soát nên nằm **trước** bước xin phép gọi.

## 2. Ba trạng thái và kết quả quan sát được

| Trạng thái | Có gọi nhà cung cấp không? | Khi nào đổi trạng thái? |
|---|---|---|
| Đóng, `CLOSED` | Có, theo giới hạn đồng thời riêng của ứng dụng | Đủ ngưỡng lỗi được tính thì chuyển sang mở |
| Mở, `OPEN` | Không; trả lỗi từ chối cục bộ ngay | Hết thời gian chờ thì lời gọi kế tiếp được phép trở thành phép thử |
| Thăm dò, `HALF_OPEN` | Chỉ số lượng phép thử được cấp phép | Phép thử đạt thì đóng lại; phép thử hỏng thì mở lại |

Trong ví dụ này, trạng thái không tự đổi chỉ vì thời gian trôi qua. Hết thời gian chờ chỉ khiến breaker đủ điều kiện thăm dò; chính lần xin phép tiếp theo chuyển `OPEN` thành `HALF_OPEN`. Không có luồng chạy nền gọi nhà cung cấp định kỳ.

Chính sách minh họa được xác định rõ như sau:

1. Khi đóng, hai lỗi được tính mà chưa có thành công xen giữa sẽ làm mở mạch. Lỗi không được tính được bỏ qua, không tăng và cũng không đặt lại bộ đếm.
2. Một thành công thật sự khi đóng đặt bộ đếm về `0`.
3. Mạch mở trong `10` giây, đo bằng đồng hồ đơn điệu. Mọi lời gọi bị từ chối trong thời gian này đều không chạm transport và không kéo dài thời gian mở.
4. Sau đó chỉ một lời gọi được thăm dò. Thành công thì đóng mạch và xóa bộ đếm; lỗi được tính thì mở lại đủ `10` giây kể từ kết thúc phép thử.
5. Nếu phép thử gặp lỗi không được tính, kết quả được coi là chưa đủ để xác nhận phục hồi. Ví dụ này mở lại và chờ `10` giây, nhưng không tăng bộ đếm lỗi. Đây là lựa chọn bảo thủ của bài học, không phải quy tắc bắt buộc của mọi thư viện.

```text
CLOSED -- đủ ngưỡng lỗi được tính --> OPEN
   ^                                  |
   |                         hết thời gian chờ
   |                         và có lời gọi mới
   |                                  v
   +----- phép thử thành công ----- HALF_OPEN
                                      |
                           lỗi / kết quả chưa đủ
                                      |
                                      v
                                     OPEN
```

Một phản hồi hợp lệ theo hợp đồng được tính là thành công, không nhất thiết là mọi HTTP `2xx`. Chẳng hạn, `202` có thể chỉ xác nhận nhận việc chứ chưa có giá để trả. Adapter phải dựa trên hợp đồng endpoint, không dựa vào mỗi nhóm mã trạng thái.

## 3. Chọn lỗi được tính theo tác động, không bắt mọi ngoại lệ

Breaker trả lời câu hỏi: “Gửi thêm lời gọi đến phụ thuộc này lúc này có tiếp tục gây hỏng hoặc lãng phí tài nguyên không?”. Nó không thay thế kiểm tra dữ liệu, phân quyền hay xử lý lỗi nghiệp vụ.

| Tình huống | Chính sách trong bài | Lý do và điểm cần cân nhắc |
|---|---|---|
| Hết timeout đã cấu hình | Tính lỗi | Lời gọi không hoàn thành trong ngân sách cho phép |
| Lỗi kết nối được transport chuẩn hóa | Tính lỗi | Không sử dụng được phụ thuộc qua đường kết nối hiện tại |
| HTTP `500`, `502`, `503`, `504` | Tính lỗi | Với API đọc giá giả lập, đây là các mã được chọn để biểu thị lỗi phía dịch vụ |
| HTTP `200` nhưng thiếu hoặc sai kiểu `price` | Tính lỗi hợp đồng | Adapter không tạo được kết quả hợp lệ; cần cảnh báo vì có thể do thay đổi hợp đồng hoặc lỗi tích hợp |
| HTTP `400`, `404` mang ý nghĩa nghiệp vụ theo hợp đồng | Không tính | Một yêu cầu hay mã hàng cụ thể có vấn đề không chứng minh cả dịch vụ đang hỏng |
| HTTP `401`, `403` | Không tính vào bộ đếm này | Cần cảnh báo và xử lý cấu hình hoặc quyền truy cập; chờ breaker tự hồi không sửa được thông tin xác thực |
| HTTP `429` | Không tính trong ví dụ | Giả định hạn mức theo bên gọi; cần giới hạn tốc độ và xử lý thời điểm thử lại riêng |
| `ValueError` do đầu vào cục bộ sai | Không tính | Chặn trước khi đi vào breaker |
| Lỗi lập trình như `NameError`, `TypeError` ngoài lỗi hợp đồng đã chuẩn hóa | Không tính | Không được che lỗi ứng dụng bằng việc quy tội cho nhà cung cấp |
| `CircuitOpen` do chính breaker trả | Không tính | Đây là lần từ chối cục bộ, không phải một mẫu lỗi mới của nhà cung cấp |

Bảng trên là chính sách có chủ ý, không phải quy luật cho mọi API. `404` có thể là “không có mã hàng”, nhưng cũng có thể là đường dẫn tích hợp bị sai. `429` áp dụng toàn dịch vụ có thể cần một breaker hoặc cơ chế trì hoãn dùng chung; `429` của một tenant không nên chặn tenant khác. Tương tự, một lỗi hợp đồng có thể bắt nguồn từ phiên bản adapter sai. Việc mở mạch có thể giảm tải trong lúc khắc phục nhưng không chứng minh nhà cung cấp là bên gây lỗi.

Tránh `except Exception: failures += 1`. Thay vào đó, chuẩn hóa một tập lỗi nhỏ tại adapter, giữ hàm phân loại rõ ràng, rồi kiểm thử từng loại. Timeout cũng cần có phạm vi cụ thể: timeout chờ kết nối trong pool của chính ứng dụng có thể chỉ ra quá tải cục bộ, không phải lỗi của máy chủ ngoài. Không gộp mọi loại timeout mà thư viện cung cấp thành cùng một nguyên nhân khi vận hành.

Với tác vụ có tác dụng phụ, timeout không chứng minh thao tác chưa được thực hiện ở bên kia. Breaker không đem lại tính “thực hiện đúng một lần”. Quyết định thử lại thao tác ghi phải xét khóa chống trùng hoặc cơ chế đối soát riêng.

## 4. Sản phẩm mẫu: adapter đọc giá với transport và đồng hồ giả

Mã dưới đây dành cho Python 3.10 trở lên. Có thể đặt nguyên khối trong một tệp để tự học. Nó không thực hiện yêu cầu HTTP nào. `FakeTransport` nhận sẵn chuỗi phản hồi hoặc ngoại lệ; `FakeClock` cho phép dịch chuyển thời gian bằng số giây.

**Kịch bản đầu-cuối:** Một CLI cần giá của `DEMO-SKU` theo đồng Việt Nam. Transport lần lượt trả `400`, timeout, `503`, timeout trong phép thử, rồi `200` với giá `125_000`; breaker có ngưỡng hai lỗi và chờ `10` giây. Sản phẩm là một tệp Python tự chứa gồm adapter, bộ máy trạng thái, fixture và các kiểm tra `assert`. Kết quả mong đợi là những lần mở mạch không tiêu thụ fixture, phép thử hỏng mở lại mạch, phép thử thành công trả `125_000` và đưa bộ đếm về `0`; tệp kết thúc bình thường mà không cần in ra màn hình.

Để tập trung vào chuyển trạng thái, `CircuitBreaker` này chỉ dành cho **lời gọi đồng bộ, tuần tự, không tái nhập**. Nó không bảo đảm an toàn khi nhiều luồng hoặc nhiều coroutine truy cập đồng thời. Không đưa nguyên mẫu này trực tiếp vào máy chủ có xử lý đồng thời.

```python
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, TypeVar


T = TypeVar("T")


class State(Enum):
    CLOSED = auto()
    OPEN = auto()
    HALF_OPEN = auto()


class Outcome(Enum):
    SUCCESS = auto()
    FAILURE = auto()
    IGNORE = auto()


class CircuitOpen(RuntimeError):
    pass


class TransportUnavailable(RuntimeError):
    pass


class ProviderContractError(RuntimeError):
    pass


class ProviderHTTPError(RuntimeError):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"Provider HTTP {status}")


def counts_failure(error: Exception) -> bool:
    if isinstance(error, (TimeoutError, TransportUnavailable,
                          ProviderContractError)):
        return True
    return (
        isinstance(error, ProviderHTTPError)
        and error.status in {500, 502, 503, 504}
    )


class CircuitBreaker:
    def __init__(
        self,
        clock: Callable[[], float],
        failure_threshold: int = 2,
        reset_timeout: float = 10.0,
    ):
        if failure_threshold < 1 or reset_timeout <= 0:
            raise ValueError("Invalid breaker configuration")
        self.clock = clock
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state = State.CLOSED
        self.failures = 0
        self.open_until = 0.0
        self.probe_in_flight = False

    def _open(self) -> None:
        self.state = State.OPEN
        self.open_until = self.clock() + self.reset_timeout

    def _admit(self) -> bool:
        if self.state is State.OPEN:
            if self.clock() < self.open_until:
                raise CircuitOpen("Dependency temporarily unavailable")
            self.state = State.HALF_OPEN

        if self.state is State.HALF_OPEN:
            if self.probe_in_flight:
                raise CircuitOpen("Recovery probe already running")
            self.probe_in_flight = True
            return True
        return False

    def _finish(self, is_probe: bool, outcome: Outcome) -> None:
        if is_probe:
            self.probe_in_flight = False
            if outcome is Outcome.SUCCESS:
                self.state = State.CLOSED
                self.failures = 0
            else:
                # FAILURE hoặc IGNORE: chưa xác nhận được phục hồi.
                self._open()
            return

        if outcome is Outcome.SUCCESS:
            self.failures = 0
        elif outcome is Outcome.FAILURE:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self._open()
        # IGNORE giữ nguyên bộ đếm khi CLOSED.

    def call(self, operation: Callable[[], T]) -> T:
        is_probe = self._admit()
        outcome = Outcome.IGNORE
        try:
            result = operation()
        except Exception as error:
            if counts_failure(error):
                outcome = Outcome.FAILURE
            raise
        else:
            outcome = Outcome.SUCCESS
            return result
        finally:
            self._finish(is_probe, outcome)


@dataclass(frozen=True)
class Reply:
    status: int
    payload: dict[str, object]


class PricingAdapter:
    def __init__(self, transport, breaker: CircuitBreaker):
        self.transport = transport
        self.breaker = breaker

    def get_price(self, sku: str) -> int:
        if not isinstance(sku, str) or not sku.strip():
            raise ValueError("sku must be a non-empty string")

        def operation() -> int:
            reply = self.transport.get_price(sku, timeout=0.2)
            if reply.status != 200:
                raise ProviderHTTPError(reply.status)
            price = reply.payload.get("price")
            # Không nhận bool dù bool là lớp con của int trong Python.
            if type(price) is not int or price < 0:
                raise ProviderContractError("Invalid price payload")
            return price

        return self.breaker.call(operation)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Clock cannot move backwards")
        self.now += seconds


class FakeTransport:
    def __init__(self, events, breaker: CircuitBreaker):
        self.events = deque(events)
        self.breaker = breaker  # Chỉ để quan sát trạng thái trong test.
        self.calls = 0
        self.seen_states = []

    def get_price(self, sku: str, timeout: float) -> Reply:
        assert timeout > 0
        self.calls += 1
        self.seen_states.append(self.breaker.state)
        event = self.events.popleft()
        if isinstance(event, Exception):
            raise event
        return event


def expect_error(expected, operation):
    try:
        operation()
    except expected as error:
        return error
    raise AssertionError(f"Expected {expected.__name__}")


clock = FakeClock()
breaker = CircuitBreaker(clock, failure_threshold=2, reset_timeout=10)
transport = FakeTransport(
    [
        Reply(400, {}),
        TimeoutError("simulated timeout"),
        Reply(503, {}),
        TimeoutError("simulated failed probe"),
        Reply(200, {"price": 125_000}),
    ],
    breaker,
)
adapter = PricingAdapter(transport, breaker)
request = lambda: adapter.get_price("DEMO-SKU")

# Đầu vào sai bị chặn trước breaker và transport.
expect_error(ValueError, lambda: adapter.get_price(""))
assert transport.calls == 0

# Lỗi nghiệp vụ không tăng bộ đếm.
error = expect_error(ProviderHTTPError, request)
assert error.status == 400
assert breaker.state is State.CLOSED and breaker.failures == 0

# Hai lỗi được tính làm mở mạch.
expect_error(TimeoutError, request)
assert breaker.state is State.CLOSED and breaker.failures == 1
expect_error(ProviderHTTPError, request)
assert breaker.state is State.OPEN and breaker.failures == 2
assert transport.calls == 3

# Bị từ chối cục bộ: không tiêu thụ sự kiện transport nào.
expect_error(CircuitOpen, request)
clock.advance(9)
expect_error(CircuitOpen, request)
assert transport.calls == 3
assert breaker.failures == 2

# Đúng hạn 10 giây: được thăm dò, nhưng phép thử thất bại.
clock.advance(1)
expect_error(TimeoutError, request)
assert transport.seen_states[-1] is State.HALF_OPEN
assert breaker.state is State.OPEN
assert not breaker.probe_in_flight
assert transport.calls == 4

# Thời gian mở được tính lại từ phép thử thất bại.
expect_error(CircuitOpen, request)
assert transport.calls == 4
clock.advance(10)
assert request() == 125_000
assert transport.seen_states[-1] is State.HALF_OPEN
assert breaker.state is State.CLOSED and breaker.failures == 0
assert not breaker.probe_in_flight
assert transport.calls == 5
assert not transport.events
```

Ba quyết định thiết kế cần đối chiếu với sản phẩm:

1. **Đặt phép đo quanh toàn bộ `operation`:** Mã HTTP và dữ liệu giá được diễn giải trước khi báo thành công, nên `503` hoặc giá sai hợp đồng không lọt qua như kết quả khỏe mạnh. Đầu vào rỗng được chặn ngoài phép đo, tránh quy lỗi của caller cho phụ thuộc.
2. **Tiêm đồng hồ và transport:** Thời gian chờ, phản hồi lỗi và số lần gọi đều điều khiển được bằng fixture. Lưu `seen_states` giúp chứng minh transport thực sự chạy trong `HALF_OPEN`, thay vì chỉ quan sát trạng thái sau cùng.
3. **Tách cấp phép và ghi nhận:** `CircuitOpen` phát sinh trước khi chạy `operation`, nên không tăng bộ đếm hay làm mới hạn mở. `finally` thu hồi quyền thăm dò; một phép thử hỏng không để lại cờ khiến mọi lần phục hồi sau bị chặn.

Nhánh ngoại lệ đã có trong cùng kịch bản là timeout khi thăm dò ở giây thứ `10`: mạch mở lại đến giây `20`, từ chối lời gọi ngay sau đó và chỉ phục hồi khi phép thử tiếp theo trả giá hợp lệ. Trường hợp biên đầu vào rỗng cũng được kiểm tra bằng số lần transport bằng `0`, không chỉ bằng loại ngoại lệ.

`timeout=0.2` ở đây chỉ là tham số được truyền vào transport giả. Nó không tạo bộ hẹn giờ và không làm mã giả tự timeout. Khi thay bằng HTTP client thật, transport phải ánh xạ timeout sang khả năng của client, áp dụng giới hạn thời gian phù hợp và chuẩn hóa ngoại lệ trước khi đưa lên adapter. Tổng thời hạn của một tác vụ còn có thể phải bao gồm thời gian chờ pool, DNS, các lần thử lại và xử lý phản hồi.

`finally` giải phóng cờ phép thử ngay cả khi lời gọi thoát bất thường. Mã không bắt và nuốt `BaseException`; các tín hiệu điều khiển như `KeyboardInterrupt` vẫn truyền ra ngoài. Với thư viện bất đồng bộ, cần kiểm tra riêng hành vi hủy tác vụ và cơ chế giải phóng giấy phép thăm dò.

Ví dụ chuẩn hóa một lỗi hợp đồng hẹp là `price` không hợp lệ. Trong transport thật, giải mã JSON thất bại hoặc cấu trúc gốc không đúng hợp đồng cũng cần được phân loại có chủ ý. Không bắt toàn bộ `TypeError` rồi gán thành lỗi nhà cung cấp vì có thể che lỗi lập trình trong adapter.

## 5. Kiểm chứng điều gì ngoài “hàm ném lỗi”?

Chỉ khẳng định có ngoại lệ là chưa đủ. Một adapter gọi mạng liên tục rồi trả lỗi vẫn có thể vượt qua bài test như vậy. Cần kiểm tra cả trạng thái, số lần gọi thật, bộ đếm và quyền thăm dò.

Trong ví dụ, chuỗi quan sát chính là:

| Bước | Kết quả | Trạng thái sau bước | Tổng số lần transport chạy |
|---|---|---|---:|
| Đầu vào rỗng | `ValueError` cục bộ | `CLOSED` | 0 |
| Phản hồi `400` | Lỗi không được tính | `CLOSED`, bộ đếm 0 | 1 |
| Timeout | Lỗi được tính thứ nhất | `CLOSED`, bộ đếm 1 | 2 |
| Phản hồi `503` | Lỗi được tính thứ hai | `OPEN` | 3 |
| Gọi ngay hoặc sau 9 giây | `CircuitOpen` | `OPEN` | 3 |
| Gọi ở giây thứ 10 | Phép thử timeout | `OPEN` trở lại | 4 |
| Gọi ngay sau phép thử hỏng | `CircuitOpen` | `OPEN` | 4 |
| Chờ thêm 10 giây rồi gọi | Phép thử trả giá hợp lệ | `CLOSED`, bộ đếm 0 | 5 |

Thời điểm transport chạy trong hai phép thử phải là `HALF_OPEN`, dù trạng thái sau khi phương thức trả về đã là `OPEN` hoặc `CLOSED`. Vì vậy fake lưu `seen_states`; chỉ đọc trạng thái cuối sẽ bỏ lỡ việc chuyển sang thăm dò.

Các ca bổ sung cần viết khi triển khai adapter thực tế:

- `lỗi được tính → thành công → lỗi được tính`: mạch vẫn đóng, bộ đếm cuối là `1`.
- `lỗi được tính → 400 → lỗi được tính`: mạch mở, vì `400` không đặt lại bộ đếm theo chính sách đã chọn.
- `200` có `price` âm, thiếu trường hoặc là `True`: phát sinh `ProviderContractError`, được tính lỗi.
- `429`, `401`, `403`: ngoại lệ vẫn được truyền ra, nhưng không làm tăng bộ đếm lỗi của breaker này.
- Phép thử nhận lỗi không được tính: giải phóng quyền thử, trở lại `OPEN`, không tăng bộ đếm, thời gian chờ được đặt lại.
- `CircuitOpen` không đi vào đường retry và không được tính thành lỗi upstream mới.
- Ngay trước hạn mở thì từ chối; đúng hạn thì chỉ cấp quyền theo chính sách đã công bố.
- Hai adapter cho hai miền lỗi độc lập: mở mạch thứ nhất không làm mạch thứ hai mở theo.

Với breaker dùng trong môi trường đồng thời, bổ sung test tranh chấp thực sự: nhiều caller cùng đến lúc hết hạn nhưng chỉ số phép thử cho phép được đi qua. Không dùng nguyên mẫu tuần tự để kết luận đã kiểm chứng tính nguyên tử hoặc an toàn luồng.

## 6. Timeout, retry, fallback và giới hạn đồng thời

Mỗi cơ chế xử lý một phần khác nhau của sự cố:

- **Timeout** giới hạn thời gian một lời gọi có thể chiếm tài nguyên. Breaker không thể quan sát kết quả của lời gọi bị treo mãi nếu không có giới hạn này.
- **Retry** thử lại một số lỗi có thể phục hồi. Cần số lần hữu hạn, khoảng chờ phù hợp và ngân sách thời gian tổng.
- **Circuit breaker** dừng cấp phép gọi khi đã có đủ tín hiệu lỗi, rồi giới hạn thăm dò.
- **Giới hạn đồng thời hoặc bulkhead** hạn chế số lời gọi đang chiếm tài nguyên. Breaker không chặn ngay tất cả lời gọi đã được cho phép trước khi mạch mở.
- **Fallback** quyết định cách phục vụ khi không lấy được dữ liệu: dùng cache có nhãn độ cũ, trả kết quả thiếu một phần hoặc báo tạm không khả dụng.

Thứ tự bọc retry và breaker làm thay đổi đơn vị đo:

```text
breaker(retry(transport))
    Một kết quả cuối của cả nhóm retry = một mẫu cho breaker.

retry(breaker(transport))
    Mỗi lần thử transport được cấp phép = một mẫu cho breaker.
```

Ở cách thứ nhất, một lời gọi nghiệp vụ có thể gây nhiều lần gọi ra ngoài trước khi breaker ghi nhận một thất bại. Ở cách thứ hai, phải loại `CircuitOpen` khỏi retry, nếu không ứng dụng chỉ lặp lỗi cục bộ. Trong cả hai cách, một phép thử ở `HALF_OPEN` không nên âm thầm tạo một chùm lời gọi vượt ngân sách phục hồi. Nếu breaker nằm ngoài retry, một giấy phép thử có thể bao phủ nhiều lần thử; cần tắt hoặc giới hạn riêng retry trong giai đoạn này.

Fallback nên nằm ngoài phần được breaker đo. Nếu adapter bắt lỗi upstream rồi trả giá cũ như một thành công ngay bên trong phần đo, breaker có thể đóng dù nhà cung cấp vẫn hỏng. Hãy ghi nhận lỗi trước, sau đó tầng ứng dụng mới quyết định dùng dữ liệu dự phòng. Không biến “không lấy được giá” thành giá `0`, vì giá `0` có thể là dữ kiện nghiệp vụ thật.

Một nền tác vụ cũng không nên liên tục đưa lại công việc vào hàng đợi ngay khi gặp `CircuitOpen`. Cần cơ chế trì hoãn có giới hạn và hạn chót của công việc; tránh biến việc fail-fast của adapter thành vòng lặp bận ở worker.

## 7. Đưa vào WSGI, ASGI và nhiều tiến trình

Các quyết định triển khai cần được ghi rõ trước khi coi breaker đã sẵn sàng vận hành:

**Phạm vi trạng thái.** Nhiều worker tiến trình thường không tự chia sẻ bộ nhớ. Một breaker trong mỗi tiến trình có bộ đếm và thời điểm thăm dò riêng. Cấu hình một phép thử trên mỗi worker không đồng nghĩa chỉ một phép thử trên toàn hệ thống. Nếu chấp nhận trạng thái cục bộ, tính cả tổng số worker và số bản sao khi ước lượng lưu lượng phục hồi. Không ép chia sẻ trạng thái chỉ để có một con số đẹp; kho trạng thái dùng chung lại là một phụ thuộc phải được thiết kế và xử lý lỗi.

**Tính nguyên tử.** Trong môi trường nhiều luồng, kiểm tra trạng thái rồi cấp quyền thăm dò phải là một bước được bảo vệ. Không giữ khóa trạng thái suốt thời gian gọi HTTP. Các lời gọi đã được cấp phép trước khi mở mạch có thể hoàn thành muộn; thiết kế cần tránh để một kết quả cũ làm đóng mạch của chu kỳ mới, chẳng hạn gắn kết quả với thế hệ trạng thái tương ứng. Đây là phần nguyên mẫu tuần tự không giải quyết.

**Bất đồng bộ.** Không gọi HTTP đồng bộ chặn vòng lặp sự kiện của ASGI. Dùng client bất đồng bộ và breaker có giao diện `await` phù hợp. Hủy request hay hủy tác vụ do phía gọi không nên tự động trở thành bằng chứng nhà cung cấp hỏng. Dù hủy theo cách nào, quyền thăm dò phải được thu hồi để không mắc kẹt ở `HALF_OPEN`.

**Đồng hồ.** Dùng thời gian đơn điệu để tính khoảng chờ trong tiến trình; đồng hồ lịch có thể được điều chỉnh. Thời điểm ghi log có thể dùng giờ lịch. Không lưu giá trị đồng hồ đơn điệu của một tiến trình làm thời điểm dùng chung giữa các máy hoặc sau khi khởi động lại; kho trạng thái dùng chung cần cơ chế thời hạn phù hợp riêng.

**Vòng đời và cấu hình.** Khởi tạo adapter cùng HTTP client và breaker trong vòng đời ứng dụng, tái sử dụng chúng theo phạm vi đã chọn, đóng client khi dừng ứng dụng. Không tạo lại breaker trong từng request hay mỗi lần retry. Kiểm tra ngưỡng, thời gian chờ và tập lỗi ngay khi nạp cấu hình. Với thư viện có sẵn, đọc đúng tài liệu về cách đếm lỗi, phản hồi bị loại trừ, chuyển `HALF_OPEN`, hỗ trợ đồng thời và quy tắc lưu trạng thái; không giả định chúng giống ví dụ.

## 8. Chọn ngưỡng và quan sát khi vận hành

Hai lỗi và `10` giây giúp dễ theo dõi bài test, không đủ để quyết định cấu hình thật. Với lưu lượng thấp, đếm lỗi liên tiếp có thể phù hợp. Với lưu lượng lớn, cửa sổ quan sát theo tỷ lệ lỗi thường cho một tín hiệu khác; phải có số mẫu tối thiểu để tránh mở mạch chỉ vì một mẫu đơn lẻ. Không trộn ngưỡng lỗi liên tiếp và tỷ lệ lỗi mà không nêu rõ thuật toán.

Khi chọn cấu hình, cần biết ngân sách thời gian của request, lưu lượng bình thường, chi phí mỗi lời gọi, khả năng phục hồi của nhà cung cấp và hậu quả của việc từ chối quá sớm. Mạch mở quá dễ sẽ cắt một dịch vụ vẫn dùng được; mở quá muộn giữ hệ thống trong tình trạng tích tụ lời gọi lỗi. Khoảng chờ quá ngắn tạo nhiều phép thử vô ích; quá dài làm phục hồi chậm dù dịch vụ đã khỏe. Có thể phân tán thời điểm thử lại giữa các bản sao bằng độ lệch ngẫu nhiên có giới hạn, nhưng phải giữ được khả năng kiểm thử bằng nguồn ngẫu nhiên giả.

Tối thiểu nên quan sát:

| Tín hiệu | Ý nghĩa |
|---|---|
| Số lời gọi adapter | Nhu cầu của ứng dụng, kể cả lần bị từ chối cục bộ |
| Số lần thực sự gọi transport | Tải thực tế tạo lên phụ thuộc |
| Thành công, lỗi được tính, lỗi bỏ qua | Lý do thay đổi hoặc không thay đổi bộ đếm |
| Số lần `CircuitOpen` | Ảnh hưởng của việc mở mạch lên người gọi |
| Chuyển trạng thái và lý do | Mở vì đủ ngưỡng, thử hỏng hay phép thử chưa kết luận |
| Số phép thử và kết quả | Khả năng phục hồi, dấu hiệu mắc kẹt hoặc thăm dò quá nhiều |
| Độ trễ transport, số lần retry, số lần fallback | Phân biệt fail-fast với nhà cung cấp thực sự khỏe lên |

Dùng nhãn hữu hạn như tên phụ thuộc, nhóm thao tác và loại kết quả. Không dùng token, toàn bộ URL có tham số, mã người dùng hay `sku` làm nhãn metric. Log chuyển trạng thái thường hữu ích hơn việc ghi một log lỗi đầy đủ cho mọi lần từ chối. Cảnh báo nên gắn với ảnh hưởng, như tỷ lệ yêu cầu quan trọng không phục vụ được hoặc fallback vượt giới hạn độ cũ, thay vì chỉ báo mọi lần mạch mở ngắn hạn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mỗi request đều bắt đầu với `failures == 0` dù upstream đang lỗi | Tạo breaker trong handler khiến mỗi lời gọi có trạng thái mới; không bao giờ gom đủ lỗi để mở | Tạo breaker theo vòng đời ứng dụng hoặc worker, tiêm cùng đối tượng vào adapter trong phạm vi đã chọn |
| `503` hoặc `200` thiếu `price` vẫn làm bộ đếm về `0` | Chỉ bọc transport, coi “nhận được HTTP” là thành công; mạch không phản ánh khả năng cung cấp giá | Đưa diễn giải HTTP và kiểm tra hợp đồng vào `operation`; đổi lỗi hợp đồng đã nhận diện thành `ProviderContractError` |
| Mã hàng sai hoặc lỗi lập trình làm ngắt cả dịch vụ đọc giá | Dùng `except Exception` để tăng lỗi cho mọi ngoại lệ; lỗi cục bộ bị quy thành sự cố phụ thuộc | Kiểm tra đầu vào trước breaker, dùng `counts_failure` cho tập lỗi rõ ràng và truyền tiếp ngoại lệ; `TypeError` không nằm trong tập được tính của bài |
| Lưu lượng từ chối làm thời gian mở kéo dài mãi | Ghi nhận `CircuitOpen` như lỗi upstream hoặc đặt lại hạn mở ở mỗi lần từ chối | Tách `_admit` khỏi phần đo; kiểm tra `open_until` không đổi và `transport.calls` không tăng khi chưa đến hạn |
| Test lúc đỗ lúc trượt hoặc bỏ lỡ `HALF_OPEN` | Dùng `sleep()` và chỉ nhìn trạng thái cuối; thời gian hệ thống và tốc độ máy ảnh hưởng kết quả | Tiêm `FakeClock`, dịch thời gian đến mốc xác định và lưu trạng thái ngay trong transport như `seen_states` |
| Giá cache khiến breaker đóng dù upstream vẫn hỏng | Fallback trả dữ liệu bên trong phần đo nên lỗi bị biến thành thành công | Để lỗi đi qua cơ chế ghi nhận trước; áp dụng fallback ở tầng gọi và gắn nhãn độ cũ, không dùng giá `0` thay cho “không có giá” |

## Bài thực hành

Mỗi bài là một ca độc lập. Dùng chính sách và các lớp của sản phẩm mẫu; khởi tạo fixture mới cho từng ca, không dùng mạng thật và không dùng `sleep()`.

1. **Phân loại lỗi độc lập.** Với từng phần tử trong `ProviderHTTPError(503)`, `ProviderHTTPError(404)`, `ProviderHTTPError(401)`, `ProviderHTTPError(429)`, `ProviderContractError("bad price")`, `TypeError("local bug")`, tạo một breaker mới ở `CLOSED`, `failures=0`, ngưỡng `2`. Cho `operation` ném đúng ngoại lệ đó một lần. Đầu ra: bảng sáu dòng ghi có tính lỗi hay không, bộ đếm cuối, trạng thái cuối và ngoại lệ có được truyền ra hay không. Giả định `404` là lỗi nghiệp vụ theo hợp đồng.
2. **Hạn mở và giá bằng không.** Đồng hồ bắt đầu tại giây `40`; transport có `[TimeoutError("a"), TimeoutError("b"), Reply(200, {"price": 0})]`. Gọi hai lần và bắt lỗi để mở mạch, rồi gọi ở giây `49` và `50`. Đầu ra: kiểm tra `state`, `failures`, `transport.calls` ở hai mốc, giá trả về ở mốc `50` và số sự kiện còn lại trong fixture. Chứng minh lần gọi trước hạn không lấy mất phản hồi thành công.
3. **Phép thử chưa kết luận.** Đồng hồ bắt đầu ở `0`; transport có `[Reply(503, {}), TimeoutError("b"), Reply(400, {}), Reply(200, {"price": 125_000})]`. Sau hai lời gọi gây lỗi, gọi tiếp ở các giây `10`, `19`, `20`; `400` là lỗi nghiệp vụ không được tính. Đầu ra: ghi trạng thái, bộ đếm, hạn mở và tổng số lần transport chạy sau mốc `10`; xác nhận quyền thử được giải phóng, mốc `19` bị từ chối, mốc `20` phục hồi thành công. Kiểm tra transport thấy `HALF_OPEN` ở cả hai phép thử.
4. **Thiết kế phạm vi nhiều worker.** Ứng dụng có hai bản sao, mỗi bản sao có bốn tiến trình WSGI. Hai miền lỗi độc lập là `pricing.read` và `inventory.read`; mỗi tiến trình giữ breaker cục bộ, một phép thử cho mỗi breaker. Trong một tiến trình, hai lần gọi giá trả `503`, còn lần đọc tồn kho trả `200` hợp lệ với số lượng `7`. Đầu ra: bảng quyết định về khóa và vòng đời hai breaker, trạng thái sau chuỗi trên, số phép thử giá tối đa trong một đợt mà cả tám tiến trình cùng đủ điều kiện, cùng ba tiêu chí nghiệm thu về cô lập, fallback và metric. Không giả định bộ nhớ tự chia sẻ giữa tiến trình.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. Bảng đối chiếu sau dùng một breaker mới cho từng dòng. Cả sáu ngoại lệ đều truyền ra ngoài vì breaker ghi nhận kết quả chứ không nuốt lỗi; chỉ hai loại được chọn làm tăng bộ đếm, chưa đủ ngưỡng mở.

   | Ngoại lệ | Tính lỗi? | Bộ đếm cuối | Trạng thái cuối | Truyền ngoại lệ? |
   |---|---|---:|---|---|
   | `ProviderHTTPError(503)` | Có | 1 | `CLOSED` | Có |
   | `ProviderHTTPError(404)` | Không | 0 | `CLOSED` | Có |
   | `ProviderHTTPError(401)` | Không | 0 | `CLOSED` | Có |
   | `ProviderHTTPError(429)` | Không | 0 | `CLOSED` | Có |
   | `ProviderContractError` | Có | 1 | `CLOSED` | Có |
   | `TypeError` | Không | 0 | `CLOSED` | Có |

2. Hai timeout ở giây `40` tạo `OPEN`, `failures=2`, `open_until=50`, `transport.calls=2`. Ở giây `49`, nhận `CircuitOpen`, vẫn `OPEN`, bộ đếm `2`, số lần gọi `2`, còn một sự kiện. Ở giây `50`, transport thấy `HALF_OPEN`, trả `0`; sau đó `CLOSED`, bộ đếm `0`, số lần gọi `3`, không còn sự kiện. Giá `0` hợp lệ vì kiểm tra cấm số âm và boolean, không cấm số nguyên bằng không.
3. Sau phép thử `400` ở giây `10`: ngoại lệ là `ProviderHTTPError` với `status=400`, trạng thái `OPEN`, bộ đếm vẫn `2`, `open_until=20`, `transport.calls=3`, `probe_in_flight=False`. Đây là chưa xác nhận phục hồi, không phải lỗi được tính thứ ba. Giây `19` nhận `CircuitOpen`, vẫn ba lần gọi; giây `20` trả `125_000`, đóng mạch, xóa bộ đếm và đạt bốn lần gọi. Hai phần tử cuối của `seen_states` là `HALF_OPEN`, vì chỉ các lời gọi được cấp phép mới chạy transport.
4. Quyết định và tiêu chí có thể viết như sau:

   | Miền lỗi | Khóa breaker | Vòng đời | Trạng thái trong tiến trình được nêu |
   |---|---|---|---|
   | Đọc giá | `pricing.read` | Một đối tượng dùng lại trong mỗi tiến trình | `OPEN`, bộ đếm `2` sau hai `503` |
   | Đọc tồn kho | `inventory.read` | Đối tượng riêng trong mỗi tiến trình | `CLOSED`, bộ đếm `0` sau `200` hợp lệ |

   Toàn cụm có thể cấp `2 × 4 × 1 = 8` phép thử giá trong một đợt nếu cả tám breaker giá đều đủ điều kiện và có yêu cầu, không phải chỉ một phép thử. Ba tiêu chí: (a) khi giá mở mạch, đọc tồn kho vẫn đến transport và trả `7`; (b) fallback giá nằm ngoài phép đo, dữ liệu cache có nhãn độ cũ và không dùng `0` để che lỗi; (c) metric tách `CircuitOpen` khỏi lỗi upstream, dùng nhãn hữu hạn như miền lỗi, không gắn `sku` hoặc token. Các điều kiện này kiểm chứng được cả cô lập lẫn tác động của cơ chế phục hồi.

</details>

## Câu hỏi tự kiểm tra

Giữ nguyên chính sách hai lỗi được tính, chờ `10` giây và một phép thử. Mỗi phản hồi `400` trong bài tập này là lỗi nghiệp vụ không được tính, không phải lỗi đường dẫn cấu hình.

1. Với chuỗi `503 → 400 → timeout`, trạng thái và bộ đếm cuối là gì? Có bao nhiêu lần gọi transport?
2. Với chuỗi `503 → 200 hợp lệ → timeout`, vì sao kết quả khác câu 1?
3. Sau khi mạch mở, có thêm `20` yêu cầu trong thời gian chờ. Nếu không có phép thử nào được cấp, bộ đếm lỗi upstream có tăng thêm `20` không?
4. Phép thử nhận `400`. Theo chính sách minh họa, trạng thái nào được lưu lại? Vì sao không được coi đó là một lỗi upstream được tính mới?
5. Nếu ứng dụng web có bốn tiến trình, mỗi tiến trình giữ breaker riêng và cho một phép thử, vì sao không thể khẳng định toàn ứng dụng chỉ gọi nhà cung cấp một lần trong đợt phục hồi?
6. Vì sao phản hồi `200` với `{"price": true}` theo nghĩa JSON, tương ứng `{"price": True}` trong Python, không phải một giá hợp lệ dù `isinstance(True, int)` là đúng? Adapter nên trả giá hay ném lỗi nào?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Có ba lần gọi transport. `400` không tăng và không xóa bộ đếm, nên timeout là lỗi được tính thứ hai; mạch ở `OPEN`, bộ đếm `2`.
2. Thành công hợp lệ đặt lại bộ đếm. Sau timeout, mạch vẫn `CLOSED`, bộ đếm `1`, cũng có ba lần gọi transport.
3. Không. Đây là `20` lần từ chối cục bộ, cần metric riêng. Chúng không tạo quan sát mới về nhà cung cấp và không gia hạn thời gian mở trong ví dụ.
4. Trở lại `OPEN`, giải phóng quyền thăm dò, bắt đầu khoảng chờ mới. `400` vẫn là kết quả không được tính; việc mở lại xuất phát từ chính sách “phép thử chưa kết luận”, không phải tăng lỗi upstream.
5. Mỗi tiến trình có trạng thái riêng. Nếu đều đủ điều kiện và đều có yêu cầu, chúng có thể cấp bốn phép thử; nhiều bản sao ứng dụng còn làm tổng này lớn hơn.
6. Ném `ProviderContractError` và tính lỗi theo chính sách của bài. Giá kiểu boolean không phải số tiền hợp lệ; kiểm tra `type(price) is int` loại trường hợp này.

</details>

## Checklist trước khi xuất bản

- [ ] Adapter kiểm tra đầu vào cục bộ trước breaker; test đầu vào rỗng không làm tăng `transport.calls`.
- [ ] Chính sách liệt kê rõ tập lỗi được tính và hành vi của lỗi bỏ qua trong cả `CLOSED` lẫn `HALF_OPEN`.
- [ ] Hai lỗi được tính mà không có thành công xen giữa làm mở mạch; thành công hợp lệ khi đóng đặt lại bộ đếm.
- [ ] `CircuitOpen` không gọi transport, không tăng lỗi upstream, không gia hạn `open_until` và không bị retry tức thì.
- [ ] Test đồng hồ giả chứng minh trước hạn bị chặn, đúng hạn được thăm dò và transport quan sát được `HALF_OPEN`.
- [ ] Test có cả phép thử thành công, lỗi được tính và lỗi không được tính; mọi nhánh đều thu hồi quyền thử.
- [ ] Dữ liệu `price` thiếu, âm hoặc boolean bị loại; giá nguyên `0` vẫn hợp lệ theo hợp đồng mẫu.
- [ ] Timeout thật được cấu hình ở HTTP client khi thay transport; tổng ngân sách có tính retry và giai đoạn thăm dò không tạo chùm gọi ngoài dự kiến.
- [ ] Phạm vi trạng thái được ghi rõ theo miền lỗi, tiến trình và bản sao; nguyên mẫu tuần tự không bị quảng bá là an toàn đồng thời cho WSGI/ASGI.
- [ ] Fallback nằm ngoài phép đo; metric phân biệt từ chối cục bộ với lỗi upstream và không chứa token hay nhãn có số lượng không giới hạn.

## Tổng kết

Điểm cốt lõi là giữ đúng ranh giới: adapter xác định kết quả nào chứng tỏ phụ thuộc dùng được, breaker kiểm soát quyền gọi theo kết quả ấy, còn tầng ứng dụng quyết định trải nghiệm khi phụ thuộc tạm thời không sử dụng được. Bằng chứng của một breaker hoạt động đúng không chỉ là lỗi trả ra nhanh, mà còn là số lời gọi ngoài giảm trong trạng thái mở và khả năng phục hồi có kiểm soát khi phép thử thành công.

## Tài liệu tham khảo

1. [Microsoft Learn — Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker): Tra cứu vai trò của ba trạng thái, sự khác nhau giữa breaker và retry, cùng các cân nhắc khi phục hồi dịch vụ. Thuật toán đếm cụ thể cần đối chiếu với chính sách riêng đã công bố trong bài.
2. [Python — `time.monotonic()`](https://docs.python.org/3/library/time.html#time.monotonic): Tra cứu đồng hồ không đi lùi và cách dùng chênh lệch thời gian cho khoảng chờ, thay vì đồng hồ lịch.
3. [Python — Built-in Exceptions](https://docs.python.org/3/library/exceptions.html): Tra cứu quan hệ giữa `Exception`, `BaseException`, `TimeoutError`, `TypeError` và các tín hiệu điều khiển để chọn phạm vi bắt lỗi có chủ ý.
