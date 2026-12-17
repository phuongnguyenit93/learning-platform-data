# Kiểm thử adapter API ngoài bằng máy chủ mẫu hoặc dịch vụ thử nghiệm, gồm sai schema, timeout và giới hạn truy cập

> **Trọng tâm bài học:** Kiểm chứng adapter thật từ request HTTP đến kết quả hoặc lỗi miền bằng dịch vụ mẫu trong tiến trình do fixture sở hữu. **Nguyên tắc cốt lõi:** Mỗi phản hồi, ngoại lệ và bước chờ đều được định trước; chỉ thử lại 429 khi còn đủ lượt và ngân sách để tôn trọng trọn vẹn `Retry-After`.

## Mục tiêu học tập

- Phân biệt bằng chứng của kiểm thử nghiệp vụ, kiểm thử adapter offline và kiểm thử hạ tầng mạng.
- Thiết kế fixture kiểm tra phương thức, URL, body và header của request qua `httpx.MockTransport`.
- Kiểm chứng schema nghiêm ngặt với chuỗi, số thực, boolean, `null` và trường bị thiếu mà không ép kiểu.
- Ánh xạ timeout mô phỏng và lỗi transport thành các lỗi miền riêng, không thử lại ngoài hợp đồng.
- Tính số lượt gửi và lịch chờ cho hai dạng `Retry-After`, kể cả khi hết lượt hoặc hết ngân sách.
- Kiểm tra vòng đời client, tính độc lập giữa test và giới hạn kết luận của bộ kiểm thử offline.

## Bài toán và phạm vi

Một ứng dụng Python có thể tra tồn kho từ API danh mục trước khi hiển thị thông tin trên web, xuất báo cáo bằng CLI hoặc xử lý công việc nền. Nếu kiểm thử chỉ thay `get_item()` bằng một đối tượng trả về dữ liệu sẵn, phần dễ hỏng nhất vẫn chưa được kiểm tra: dựng URL, gửi header, đọc JSON, kiểm tra kiểu dữ liệu và chuyển lỗi HTTP thành lỗi mà ứng dụng hiểu được.

Bài này đặt ranh giới kiểm thử **bên dưới adapter nhưng bên trên mạng**. Adapter và HTTP client là mã thật; phía cung cấp API là một dịch vụ mẫu do bộ kiểm thử sở hữu, chạy ngay trong tiến trình bằng `httpx.MockTransport`. Mọi phản hồi đều được viết trước. Không mở cổng, không phân giải DNS, không gọi API thật và không tìm cách làm dịch vụ bên ngoài trả về 429.

Kiến thức nền: hàm và lớp Python, context manager, ngoại lệ, JSON, HTTP cơ bản, `pytest`. Ví dụ dùng cú pháp Python 3.11; các mốc thư viện tham chiếu là [HTTPX 0.28.1](https://pypi.org/project/httpx/0.28.1/) và [pytest 8.3.5](https://pypi.org/project/pytest/8.3.5/). Đây là mốc để đọc ví dụ, không phải tuyên bố về bản mới nhất. Dự án thực cần khóa cả phụ thuộc trực tiếp lẫn phụ thuộc bắc cầu theo quy trình riêng.

## 1. Chọn đúng ranh giới kiểm thử

```mermaid
flowchart TD
    A["CLI, dịch vụ web hoặc tác vụ nền"] --> B["CatalogAdapter thật"]
    B --> C["httpx.Client thật tạo request"]
    C --> D["MockTransport thay đường ra mạng"]
    D --> E["Handler kiểm tra request và lấy sự kiện"]
    E --> F["Response định trước hoặc ngoại lệ mô phỏng"]
    F --> B
    B --> G["Item hoặc lỗi miền cho ứng dụng"]
    B --> H["429 hợp lệ và còn ngân sách: đồng hồ giả ghi chờ"]
    H --> C
```

**Adapter** là lớp chuyển đổi giữa cách ứng dụng nói chuyện và giao thức API của nhà cung cấp. Ứng dụng chỉ cần `Item` hoặc các lỗi như `CatalogTimeout`, không cần biết HTTPX là thư viện đang được dùng.

Các cách đặt dịch vụ mẫu khác nhau cho bằng chứng khác nhau:

| Cách đặt đối tượng thay thế | Kiểm tra được gì | Chưa kiểm tra được gì |
|---|---|---|
| Thay cả `CatalogAdapter.get_item()` | Logic nghiệp vụ gọi adapter | Request, JSON, schema và ánh xạ lỗi trong adapter |
| Handler trong `MockTransport` | Adapter thật qua mô hình request/response của client | Socket, TLS, DNS và timeout của mạng thật |
| Ứng dụng WSGI/ASGI mẫu trong tiến trình | Thêm logic định tuyến, middleware của ứng dụng mẫu | Hạ tầng mạng thật; tính đúng của dịch vụ bên ngoài |
| Máy chủ mẫu tách tiến trình, do nhóm sở hữu | Thêm kết nối HTTP và vòng đời server | Hành vi hiện tại của nhà cung cấp thật |

HTTPX cung cấp transport tùy chỉnh và `MockTransport(handler)` để trả phản hồi định trước thay cho request mạng. HTTPX cũng có transport gọi ứng dụng WSGI/ASGI trong tiến trình. Bài này chọn handler để tập trung vào hợp đồng adapter, không dựng thêm framework. Xem [tài liệu transport chính thức](https://www.python-httpx.org/advanced/transports/#mock-transports).

Không dùng kết quả kiểm thử của handler làm bằng chứng rằng API bên ngoài vẫn giữ nguyên schema. Dữ liệu mẫu phải bắt nguồn từ một hợp đồng được duyệt, được cập nhật khi hợp đồng thay đổi và không chứa token, dữ liệu khách hàng hay bản ghi sản xuất.

## 2. Viết hợp đồng trước khi viết fixture

Giả sử ứng dụng có API danh mục **hư cấu**. URL `https://catalog.invalid` chỉ là nhãn trong test; việc không ra mạng được bảo đảm bằng transport được tiêm vào client, không phải bằng tên miền.

### 2.1. Request và dữ liệu thành công

- Phương thức: `GET`.
- Đường dẫn: `/v1/items/{sku}`; SKU gồm 1–32 ký tự chữ hoa ASCII, chữ số hoặc dấu `-`.
- Không có query string và không có request body.
- Header `Accept: application/json`.
- Header xác thực trong ví dụ chỉ mang chuỗi giả `Bearer test-only`.
- Mã thành công: đúng `200`, với media type `application/json`; có thể kèm tham số như `charset=utf-8`.

```json
{
  "sku": "SKU-17",
  "available": 7,
  "unit_price_minor": 129000,
  "currency": "VND"
}
```

Hợp đồng học tập quy định `available` và `unit_price_minor` là số nguyên không âm; giá trị tiền dùng đơn vị nhỏ nhất do hợp đồng định nghĩa, không dùng số thực. `sku` phải khớp với SKU đã hỏi và `currency` phải là `VND`. Không chấp nhận `"7"`, `7.0`, `true` hoặc `null` thay cho số nguyên. Trường bổ sung được bỏ qua để việc thêm trường không làm hỏng consumer.

### 2.2. Bảng quyết định về lỗi

| Đầu vào từ phía API mẫu | Kết quả của adapter | Thử lại tự động trong bài |
|---|---|---|
| 200, dữ liệu đúng | `Item` | Không cần |
| 200, dữ liệu sai kiểu hoặc thiếu trường | `CatalogSchemaError` | Không |
| 200, sai media type hoặc JSON không giải mã được | `CatalogSchemaError` | Không |
| Ngoại lệ timeout của HTTPX | `CatalogTimeout` | Không |
| Lỗi transport khác, chẳng hạn kết nối thất bại | `CatalogUnavailable` | Không |
| 429, thời gian chờ hợp lệ và còn ngân sách | Đợi bằng hàm được tiêm vào rồi thử lại | Có, theo giới hạn bên dưới |
| 429, thiếu/sai `Retry-After`, hết lượt hoặc vượt ngân sách | `CatalogRateLimited` | Dừng |
| Mã khác 200 và 429 | `CatalogHTTPError` có mã trạng thái | Không |

Đây là chính sách **của ví dụ**, không phải yêu cầu mọi API phải xử lý 404, 503 hay timeout giống nhau. Trong ứng dụng khác, 404 có thể trở thành `ItemNotFound`. Điều quan trọng là chính sách được ghi rõ và test đúng chính sách đó.

### 2.3. Giới hạn hữu hạn cho 429

429 biểu thị việc bị giới hạn số request theo thời gian; phản hồi có thể kèm `Retry-After`, không bắt buộc luôn có header này. Xem [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4). Theo [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3), `Retry-After` có thể là số giây nguyên không âm hoặc một HTTP-date.

Ví dụ chọn các giới hạn cho **mỗi lần gọi** `get_item()`:

- Tối đa 3 lượt gửi, tính cả lượt đầu; tức tối đa 2 lần thử lại.
- Mỗi lần chờ không quá 2 giây.
- Tổng thời gian chờ được yêu cầu không quá 3 giây.
- Thiếu header hoặc không đọc được thời gian thì dừng, không đoán khoảng chờ.
- Header yêu cầu chờ lâu hơn giới hạn thì dừng. Không rút ngắn bằng `min(server_delay, local_limit)` rồi gửi sớm.
- Ngày trong quá khứ tương ứng thời gian chờ bằng 0; số lượt gửi vẫn bị giới hạn.

Ví dụ `429/2 giây → 429/2 giây` phải dừng sau lượt thứ hai: đã chờ 2 giây, chỉ còn 1 giây ngân sách. Ngược lại, `429/2 giây → 429/1 giây → 200` dùng đúng 3 giây và 3 lượt, nên được chấp nhận.

Ngân sách này chỉ tính **thời gian chờ do retry**, không phải deadline cho toàn bộ thao tác. Thời gian xử lý và thời gian I/O là những phần khác. Hệ thống có deadline toàn cục cần quản lý thêm thời gian đã trôi bằng đồng hồ đơn điệu và hủy thao tác phù hợp; không được gọi tổng thời gian ngủ là tổng thời gian đáp ứng.

## 3. Sản phẩm mẫu: adapter danh mục và bộ kiểm thử offline

Ứng dụng hư cấu cần tra `SKU-17` để nhận tồn kho `7`, giá `129000` theo đơn vị nhỏ nhất của hợp đồng và tiền tệ `VND`. Kịch bản đầu-cuối chính là `GET /v1/items/SKU-17` nhận `429` với `Retry-After: 2`, ghi chờ hai giây ảo rồi nhận payload ở mục 2.1. Đầu ra phải là `Item("SKU-17", 7, 129000, "VND")`, đúng hai request, `waits == [2.0]` và hàng đợi rỗng. Nếu phản hồi thứ hai đổi `available` thành `"7"`, đầu ra phải là `CatalogSchemaError` sau hai request; không gửi tiếp để tìm một phản hồi tốt.

Sản phẩm hoàn chỉnh gồm hai tệp: các khối mã mục 3 ghép theo thứ tự thành `catalog_adapter.py`; fixture mục 4 và các test mục 5–7 ghép thành `test_catalog_adapter.py` đặt cạnh nó. Adapter, client, hàng đợi phản hồi, đồng hồ và assertion được nối đầy đủ ở các mục này; không có hàm phụ trợ bị lược bỏ. Đây là tài liệu để triển khai trong dự án riêng, không phải nhật ký thực thi hay yêu cầu thực hiện request trong quá trình biên soạn.

### 3.1. Kiểu kết quả, kiểu lỗi và bộ đọc schema

```python
# catalog_adapter.py
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re

import httpx


@dataclass(frozen=True)
class Item:
    sku: str
    available: int
    unit_price_minor: int
    currency: str


class CatalogError(Exception):
    pass


class CatalogSchemaError(CatalogError):
    pass


class CatalogTimeout(CatalogError):
    pass


class CatalogUnavailable(CatalogError):
    pass


class CatalogHTTPError(CatalogError):
    def __init__(self, status_code: int):
        super().__init__(f"catalog returned HTTP {status_code}")
        self.status_code = status_code


class CatalogRateLimited(CatalogError):
    def __init__(self, retry_after: float | None, attempts: int):
        super().__init__("catalog rate limited; no further attempts")
        self.retry_after = retry_after
        self.attempts = attempts


def decode_item(response: httpx.Response, expected_sku: str) -> Item:
    media_type = response.headers.get("Content-Type", "")
    media_type = media_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise CatalogSchemaError("expected application/json")

    try:
        data = response.json()
    except ValueError as exc:
        raise CatalogSchemaError("invalid JSON") from exc

    if type(data) is not dict:
        raise CatalogSchemaError("expected an object")

    sku = data.get("sku")
    if type(sku) is not str or sku != expected_sku:
        raise CatalogSchemaError("sku is missing or does not match")

    for name in ("available", "unit_price_minor"):
        value = data.get(name)
        if type(value) is not int or value < 0:
            raise CatalogSchemaError(f"{name} must be a non-negative integer")

    currency = data.get("currency")
    if type(currency) is not str or currency != "VND":
        raise CatalogSchemaError("currency must be VND")

    return Item(
        sku=sku,
        available=data["available"],
        unit_price_minor=data["unit_price_minor"],
        currency=currency,
    )
```

`dataclass` giúp biểu diễn kết quả nhưng không tự kiểm tra dữ liệu JSON. Việc kiểm tra xảy ra trước khi khởi tạo `Item`. Điều kiện `type(value) is int` được chọn có chủ ý để không nhận boolean như số nguyên. Với schema lớn, có thể dùng thư viện kiểm tra schema ở chế độ nghiêm ngặt, nhưng vẫn phải có test khẳng định rằng `"7"` không tự biến thành `7` nếu hợp đồng không cho phép.

Không đưa nguyên response body hay header xác thực vào thông báo lỗi. Các thông báo trên chỉ nêu tên trường và loại vi phạm. Việc giữ nguyên nguyên nhân ngoại lệ bằng `raise CatalogSchemaError("invalid JSON") from exc` hữu ích cho chẩn đoán nội bộ; hệ thống ghi log vẫn cần chính sách che dữ liệu vì nguyên nhân có thể chứa thông tin nhạy cảm.

### 3.2. Đọc thời gian chờ

Nối tiếp trong cùng `catalog_adapter.py`:

```python
def retry_after_seconds(raw: str | None, now: datetime) -> float | None:
    if raw is None:
        return None

    value = raw.strip()
    if re.fullmatch(r"[0-9]+", value):
        # Giá trị rất lớn sẽ bị giới hạn chờ phía adapter từ chối.
        try:
            return float(value)
        except (ValueError, OverflowError):
            return None

    try:
        target = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if target.tzinfo is None or now.tzinfo is None:
        return None

    delay = (
        target.astimezone(timezone.utc) - now.astimezone(timezone.utc)
    ).total_seconds()
    return max(0.0, delay)
```

Hai dạng thời gian cần hai cách suy luận:

- Số giây là khoảng chờ tính từ phản hồi hiện tại, không cần đổi sang timestamp.
- HTTP-date là thời điểm tuyệt đối, nên cần một `now()` có múi giờ. Khi test, cả thời điểm hiện tại và diễn tiến thời gian đều do fixture điều khiển.

`parsedate_to_datetime()` là hàm của thư viện chuẩn, trả về `datetime` khi đọc được ngày. Bộ đọc của hàm có tính dung nạp, không phải bộ xác thực nghiêm ngặt toàn bộ ngữ pháp HTTP-date; bài chỉ dùng ngày GMT chuẩn trong fixture và từ chối kết quả không có múi giờ. Xem [Python 3.11: email.utils](https://docs.python.org/3.11/library/email.utils.html#email.utils.parsedate_to_datetime). Đồng hồ lệch trong triển khai thật có thể ảnh hưởng việc xử lý HTTP-date; bộ test cố định không kiểm chứng đồng bộ thời gian của máy chủ.

### 3.3. Gửi request và áp dụng chính sách

Nối tiếp trong cùng tệp:

```python
class CatalogAdapter:
    MAX_ATTEMPTS = 3
    MAX_SINGLE_WAIT = 2.0
    WAIT_BUDGET = 3.0

    def __init__(
        self,
        client: httpx.Client,
        *,
        sleep: Callable[[float], None],
        now: Callable[[], datetime],
    ):
        self._client = client
        self._sleep = sleep
        self._now = now

    def get_item(self, sku: str) -> Item:
        if type(sku) is not str or not re.fullmatch(r"[A-Z0-9-]{1,32}", sku):
            raise ValueError("invalid SKU")

        total_wait = 0.0
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            try:
                response = self._client.get(f"/v1/items/{sku}")
            except httpx.TimeoutException as exc:
                raise CatalogTimeout("catalog request timed out") from exc
            except httpx.TransportError as exc:
                raise CatalogUnavailable("catalog transport failed") from exc

            try:
                if response.status_code == 429:
                    raw_retry_after = response.headers.get("Retry-After")
                elif response.status_code != 200:
                    raise CatalogHTTPError(response.status_code)
                else:
                    return decode_item(response, sku)
            finally:
                response.close()

            # Chỉ nhánh 429 đi tới đây. Response được đóng trước khi chờ.
            delay = retry_after_seconds(raw_retry_after, self._now())
            remaining_wait = self.WAIT_BUDGET - total_wait
            if (
                attempt == self.MAX_ATTEMPTS
                or delay is None
                or delay > self.MAX_SINGLE_WAIT
                or delay > remaining_wait
            ):
                raise CatalogRateLimited(delay, attempt)

            self._sleep(delay)
            total_wait += delay

        raise AssertionError("unreachable")
```

Các lựa chọn thiết kế đáng chú ý:

1. **Tiêm client và đồng hồ.** Adapter không tự tạo một HTTP client bí mật; test có thể kiểm soát toàn bộ đường ra. Không có `time.sleep()` bị giấu trong vòng lặp.
2. **Phân loại timeout trước lỗi transport.** Các lớp timeout thuộc hệ ngoại lệ transport của HTTPX. Nhánh rộng hơn không được nuốt nhánh timeout. Tham khảo [hệ ngoại lệ HTTPX](https://www.python-httpx.org/exceptions/).
3. **Không bắt `Exception` chung.** Lỗi lập trình và `AssertionError` từ fixture phải lộ ra, thay vì bị đổi thành lỗi của nhà cung cấp.
4. **Xử lý 429 trước JSON thành công.** Body lỗi không cần khớp schema của `Item`. Một 429 có body rỗng vẫn đi theo chính sách giới hạn truy cập.
5. **Không có hai tầng retry.** Bài chỉ có vòng lặp ở adapter. Nếu dùng thêm retry ở một lớp khác, tổng lượt gửi có thể tăng theo tích, không còn là con số mà test đang chứng minh.
6. **Chỉ minh họa thao tác GET đọc dữ liệu.** Không sao chép chính sách này sang thao tác tạo đơn, trừ tiền hoặc gửi thông báo. Timeout không chứng minh bên nhận chưa xử lý một thao tác có tác dụng phụ.

## 4. Fixture sở hữu toàn bộ dịch vụ mẫu

Các khối mã từ đây hợp thành tệp `test_catalog_adapter.py`, đặt cạnh `catalog_adapter.py` trong dự án minh họa riêng. Fixture dùng hàng đợi sự kiện: mỗi request tiêu thụ đúng một phản hồi hoặc một ngoại lệ. Nếu adapter gửi nhiều hơn kịch bản, test thất bại ngay; không có nhánh chuyển tiếp sang mạng thật.

```python
# test_catalog_adapter.py
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx
import pytest

from catalog_adapter import (
    CatalogAdapter,
    CatalogHTTPError,
    CatalogRateLimited,
    CatalogSchemaError,
    CatalogTimeout,
    CatalogUnavailable,
    Item,
)


START = datetime(2030, 1, 1, tzinfo=timezone.utc)


@dataclass
class FakeClock:
    elapsed: float = 0.0
    waits: list[float] = field(default_factory=list)

    def now(self) -> datetime:
        return START + timedelta(seconds=self.elapsed)

    def sleep(self, seconds: float) -> None:
        assert seconds >= 0
        self.waits.append(seconds)
        self.elapsed += seconds


def item_payload(**changes):
    data = {
        "sku": "SKU-17",
        "available": 7,
        "unit_price_minor": 129000,
        "currency": "VND",
    }
    data.update(changes)
    return data


def ok(**changes):
    return httpx.Response(200, json=item_payload(**changes))


def limited(value: str | None):
    headers = {} if value is None else {"Retry-After": value}
    return httpx.Response(429, headers=headers)


@pytest.fixture
def make_adapter():
    clients = []

    def build(*events):
        pending = deque(events)
        calls = []
        clock = FakeClock()

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            assert request.method == "GET"
            assert request.url == httpx.URL(
                "https://catalog.invalid/v1/items/SKU-17"
            )
            assert request.content == b""
            assert request.headers["Accept"] == "application/json"
            assert request.headers["Authorization"] == "Bearer test-only"
            assert pending, "adapter sent an unexpected extra request"

            event = pending.popleft()
            if isinstance(event, type) and issubclass(event, httpx.TransportError):
                raise event("simulated offline failure", request=request)
            assert isinstance(event, httpx.Response)
            return event

        client = httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://catalog.invalid",
            headers={
                "Accept": "application/json",
                "Authorization": "Bearer test-only",
            },
            timeout=httpx.Timeout(connect=0.2, read=0.5, write=0.5, pool=0.2),
            follow_redirects=False,
            trust_env=False,
        )
        clients.append(client)
        adapter = CatalogAdapter(client, sleep=clock.sleep, now=clock.now)
        return adapter, calls, clock, pending

    yield build

    for client in clients:
        client.close()
```

Fixture có phạm vi mặc định theo từng test; mỗi lần `build()` cũng có hàng đợi, danh sách request và đồng hồ riêng. Phần sau `yield` dọn các client đã tạo. Cách quản lý tài nguyên này dựa trên [fixture và teardown của pytest](https://docs.pytest.org/en/8.3.x/how-to/fixtures.html#teardown-cleanup-aka-fixture-finalization).

Các điểm giúp fixture phát hiện lỗi thay vì che lỗi:

- Handler kiểm tra URL đầy đủ, nên sai phiên bản `/v2`, sai đường dẫn hoặc thêm query ngoài hợp đồng đều bị phát hiện.
- Gắn `MockTransport` cho toàn client, không chỉ cho một URL trong khi URL còn lại dùng transport thật.
- `trust_env=False` làm cấu hình client rõ ràng hơn; nó không phải cơ chế duy nhất bảo đảm offline. Cơ chế chính là handler không có nhánh gửi mạng.
- `follow_redirects=False` giữ 3xx ở dạng kết quả cần phân loại, không tự truy cập đích mới.
- Tạo response mới cho từng sự kiện; không chia sẻ một response hoặc hàng đợi có thể thay đổi giữa các test.
- Không bắt buộc hàng đợi rỗng ở teardown. Với ca phải dừng sớm, ta cố ý để sẵn một phản hồi tốt phía sau và kiểm tra rằng nó **không bị tiêu thụ**.

Các token và dữ liệu đều giả, do bài học tạo ra. Không thay header mẫu bằng khóa API thật chỉ để “giống production hơn”.

## 5. Chứng minh thành công và phát hiện sai schema

### 5.1. Đường đi bình thường

Nối tiếp trong `test_catalog_adapter.py`:

```python
def test_success_maps_item_and_sends_expected_request(make_adapter):
    adapter, calls, clock, pending = make_adapter(ok())

    item = adapter.get_item("SKU-17")

    assert item == Item("SKU-17", 7, 129000, "VND")
    assert len(calls) == 1
    assert clock.waits == []
    assert not pending


def test_extra_fields_do_not_break_consumer(make_adapter):
    adapter, calls, clock, pending = make_adapter(ok(label="demo"))

    assert adapter.get_item("SKU-17").available == 7
    assert len(calls) == 1
    assert clock.waits == []
    assert not pending
```

Chỉ có `assert item.available == 7` là chưa đủ. Nó không chứng minh đúng SKU, đúng đơn vị tiền hay không có retry thừa. Ở đây fixture kiểm tra request, còn test kiểm tra toàn bộ đối tượng và số lần gửi.

### 5.2. Dữ liệu sai kiểu thông thường

```python
@pytest.mark.parametrize(
    "payload",
    [
        item_payload(available="7"),
        item_payload(available=7.0),
        item_payload(available=True),
        item_payload(available=None),
        item_payload(unit_price_minor="129000"),
        item_payload(currency=123),
        item_payload(sku=17),
    ],
    ids=[
        "quantity-string",
        "quantity-float",
        "quantity-bool",
        "quantity-null",
        "price-string",
        "currency-number",
        "sku-number",
    ],
)
def test_wrong_types_fail_without_retry(make_adapter, payload):
    adapter, calls, clock, pending = make_adapter(
        httpx.Response(200, json=payload),
        ok(),
    )

    with pytest.raises(CatalogSchemaError):
        adapter.get_item("SKU-17")

    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1
```

Đây là các sai lệch dữ liệu thông dụng: số lượng bị tuần tự hóa thành chuỗi, trường nhận `null` hoặc boolean. Không cần dữ liệu bất thường hay kiểm thử dò tìm trên hệ thống thật. Phản hồi `ok()` thứ hai là mồi kiểm tra dừng: nếu adapter thử lại khi sai kiểu rồi thành công, test phải thất bại.

Bổ sung các vi phạm cấu trúc và miền giá trị, tách khỏi nhóm sai kiểu để dễ đọc báo cáo:

```python
def test_missing_field_fails_without_retry(make_adapter):
    payload = item_payload()
    payload.pop("available")
    adapter, calls, clock, pending = make_adapter(
        httpx.Response(200, json=payload), ok()
    )

    with pytest.raises(CatalogSchemaError, match="available"):
        adapter.get_item("SKU-17")

    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1


@pytest.mark.parametrize(
    "payload",
    [
        [],
        item_payload(sku="SKU-18"),
        item_payload(available=-1),
        item_payload(unit_price_minor=-1),
        item_payload(currency="USD"),
    ],
    ids=["root-list", "wrong-item", "negative-stock", "negative-price", "currency"],
)
def test_contract_violations_are_not_success(make_adapter, payload):
    adapter, calls, clock, pending = make_adapter(
        httpx.Response(200, json=payload), ok()
    )

    with pytest.raises(CatalogSchemaError):
        adapter.get_item("SKU-17")

    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not JSON"),
        httpx.Response(
            200,
            content=b"{",
            headers={"Content-Type": "application/json"},
        ),
    ],
    ids=["wrong-media-type", "invalid-json"],
)
def test_representation_errors_are_explicit(make_adapter, response):
    adapter, calls, clock, pending = make_adapter(response, ok())

    with pytest.raises(CatalogSchemaError):
        adapter.get_item("SKU-17")

    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1
```

Không nhận `200` làm bằng chứng thành công trước khi kiểm tra biểu diễn và nội dung. Ngược lại, lỗi đọc JSON và lỗi dữ liệu đúng JSON nhưng sai schema cần có ca riêng để biết chính xác lớp nào đang hoạt động sai.

## 6. Timeout mô phỏng và các lỗi không thử lại

### 6.1. Không dùng sleep thật để tạo timeout

HTTPX phân biệt timeout kết nối, đọc, ghi và lấy kết nối từ pool. Read timeout là thời gian chờ một phần dữ liệu, không phải một deadline chung cho toàn response. Xem [tài liệu timeout HTTPX](https://www.python-httpx.org/advanced/timeouts/).

Trong fixture, handler phát sinh trực tiếp loại ngoại lệ cần kiểm tra:

```python
@pytest.mark.parametrize(
    "timeout_type",
    [
        httpx.ConnectTimeout,
        httpx.ReadTimeout,
        httpx.WriteTimeout,
        httpx.PoolTimeout,
    ],
)
def test_timeout_is_mapped_and_not_retried(make_adapter, timeout_type):
    adapter, calls, clock, pending = make_adapter(timeout_type, ok())

    with pytest.raises(CatalogTimeout) as caught:
        adapter.get_item("SKU-17")

    assert isinstance(caught.value.__cause__, timeout_type)
    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1


def test_other_transport_failure_is_distinct(make_adapter):
    adapter, calls, clock, pending = make_adapter(httpx.ConnectError, ok())

    with pytest.raises(CatalogUnavailable) as caught:
        adapter.get_item("SKU-17")

    assert isinstance(caught.value.__cause__, httpx.ConnectError)
    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1
```

Test trên chứng minh **adapter phân loại ngoại lệ đúng**, không chứng minh HTTPX sẽ cắt một kết nối thật sau 0,2 hay 0,5 giây. Trong [mã `MockTransport` của HTTPX 0.28.1](https://raw.githubusercontent.com/encode/httpx/0.28.1/httpx/_transports/mock.py), handler được gọi trực tiếp; không có cơ chế tự ngắt handler đồng bộ theo timeout mạng của client. Vì vậy, cho handler ngủ rồi mong timeout tự xuất hiện vừa chậm vừa kiểm tra sai cơ chế.

### 6.2. Mã HTTP khác không bị biến thành thành công

```python
@pytest.mark.parametrize("status", [204, 302, 401, 403, 404, 500, 503])
def test_other_http_statuses_are_not_retried(make_adapter, status):
    adapter, calls, clock, pending = make_adapter(
        httpx.Response(status), ok()
    )

    with pytest.raises(CatalogHTTPError) as caught:
        adapter.get_item("SKU-17")

    assert caught.value.status_code == status
    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1


def test_invalid_input_does_not_send_request(make_adapter):
    adapter, calls, clock, pending = make_adapter(ok())

    with pytest.raises(ValueError, match="invalid SKU"):
        adapter.get_item("wrong sku")

    assert calls == []
    assert clock.waits == []
    assert len(pending) == 1
```

Một lỗi xác thực không nên đi qua vòng retry của giới hạn truy cập. Mã 503 cũng không được tự động thêm retry chỉ vì có vẻ “tạm thời”; thay đổi chính sách phải đi cùng thay đổi hợp đồng và test.

## 7. Phản hồi 429 dự kiến, thời gian ảo và điều kiện dừng

Không gửi nhiều request vào API để “đợi tới lúc bị chặn”. Các test sau chỉ cho handler trả về 429 ở đúng vị trí đã định. Không có thử tải, khám phá hạn mức hay tránh giới hạn truy cập.

### 7.1. Tôn trọng cả hai dạng Retry-After

```python
def test_429_seconds_then_success(make_adapter):
    adapter, calls, clock, pending = make_adapter(limited("2"), ok())

    assert adapter.get_item("SKU-17") == Item("SKU-17", 7, 129000, "VND")

    assert len(calls) == 2
    assert clock.waits == [2.0]
    assert clock.elapsed == 2.0
    assert not pending


def test_429_http_date_then_success(make_adapter):
    header = format_datetime(START + timedelta(seconds=2), usegmt=True)
    adapter, calls, clock, pending = make_adapter(limited(header), ok())

    assert adapter.get_item("SKU-17").sku == "SKU-17"

    assert len(calls) == 2
    assert clock.waits == [2.0]
    assert not pending
```

`clock.elapsed == 2` là hai giây **ảo** đã được ghi nhận, không phải đo thời gian chạy test. Không đặt assertion kiểu “test phải kết thúc trong 50 ms” để chứng minh đúng logic retry; tải của máy CI có thể làm assertion đó chập chờn.

### 7.2. Không gửi tiếp khi không đủ căn cứ hoặc vượt giới hạn

```python
@pytest.mark.parametrize(
    "header",
    [
        None,
        "soon",
        "-1",
        "0.5",
        "10",
        format_datetime(START + timedelta(seconds=10), usegmt=True),
    ],
    ids=[
        "missing",
        "unreadable",
        "negative",
        "fractional",
        "seconds-over-limit",
        "date-over-limit",
    ],
)
def test_429_stops_instead_of_shortening_wait(make_adapter, header):
    adapter, calls, clock, pending = make_adapter(limited(header), ok())

    with pytest.raises(CatalogRateLimited) as caught:
        adapter.get_item("SKU-17")

    assert caught.value.attempts == 1
    assert len(calls) == 1
    assert clock.waits == []
    assert len(pending) == 1
```

Các giá trị sai ở đây chỉ kiểm tra việc đọc header của fixture. Thay vì bù bằng khoảng chờ tùy ý rồi thử tiếp, ví dụ dừng và giao quyết định về cho lớp ứng dụng. Nếu `retry_after` là một giá trị hợp lệ nhưng vượt ngân sách, bên gọi có thể hiển thị thông báo hoặc kết thúc công việc hiện tại; không nên tự tạo một vòng retry mới ngay bên ngoài để vô hiệu hóa giới hạn vừa áp dụng.

### 7.3. Phân biệt hết lượt với hết ngân sách chờ

```python
def test_429_exhausts_attempts(make_adapter):
    adapter, calls, clock, pending = make_adapter(
        limited("1"), limited("1"), limited("1"), ok()
    )

    with pytest.raises(CatalogRateLimited) as caught:
        adapter.get_item("SKU-17")

    assert caught.value.attempts == 3
    assert len(calls) == 3
    assert clock.waits == [1.0, 1.0]
    assert clock.elapsed == 2.0
    assert len(pending) == 1


def test_429_exhausts_wait_budget_without_early_retry(make_adapter):
    adapter, calls, clock, pending = make_adapter(
        limited("2"), limited("2"), ok()
    )

    with pytest.raises(CatalogRateLimited) as caught:
        adapter.get_item("SKU-17")

    assert caught.value.attempts == 2
    assert caught.value.retry_after == 2.0
    assert len(calls) == 2
    assert clock.waits == [2.0]
    assert len(pending) == 1


def test_429_accepts_exact_remaining_wait_budget(make_adapter):
    adapter, calls, clock, pending = make_adapter(
        limited("2"), limited("1"), ok()
    )

    assert adapter.get_item("SKU-17").available == 7

    assert len(calls) == 3
    assert clock.waits == [2.0, 1.0]
    assert clock.elapsed == 3.0
    assert not pending


@pytest.mark.parametrize(
    "header",
    [
        "0",
        format_datetime(START - timedelta(seconds=1), usegmt=True),
    ],
    ids=["zero-seconds", "past-date"],
)
def test_zero_wait_is_still_bounded_by_attempt_policy(make_adapter, header):
    adapter, calls, clock, pending = make_adapter(
        limited(header), limited(header), limited(header), ok()
    )

    with pytest.raises(CatalogRateLimited):
        adapter.get_item("SKU-17")

    assert len(calls) == 3
    assert clock.waits == [0.0, 0.0]
    assert len(pending) == 1
```

Ca hết lượt vẫn còn 1 giây ngân sách chờ nhưng không được gửi lượt thứ tư. Ca hết ngân sách vẫn còn một lượt gửi nhưng không được chờ ít hơn server yêu cầu. Hai giới hạn độc lập, nên cần cả hai ca thay vì một test “retry thất bại” chung chung.

### 7.4. Kết hợp lỗi sau một lần retry hợp lệ

```python
def test_schema_error_after_429_does_not_start_new_retry_loop(make_adapter):
    adapter, calls, clock, pending = make_adapter(
        limited("1"), ok(available="7"), ok()
    )

    with pytest.raises(CatalogSchemaError):
        adapter.get_item("SKU-17")

    assert len(calls) == 2
    assert clock.waits == [1.0]
    assert len(pending) == 1


def test_timeout_after_429_still_stops(make_adapter):
    adapter, calls, clock, pending = make_adapter(
        limited("1"), httpx.ReadTimeout, ok()
    )

    with pytest.raises(CatalogTimeout):
        adapter.get_item("SKU-17")

    assert len(calls) == 2
    assert clock.waits == [1.0]
    assert len(pending) == 1
```

Đây là kiểm tra chuyển trạng thái: đã đi qua nhánh retry không làm thay đổi cách xử lý của nhánh schema hoặc timeout ở lượt sau.

## 8. Đọc kết quả, chẩn đoán lỗi và đưa vào quy trình dự án

Trong dự án minh họa riêng đã chuẩn bị môi trường với các phiên bản tương ứng, lệnh dành cho người học là:

```bash
python -m pytest -q test_catalog_adapter.py
```

Đây là hướng dẫn thực hiện, không phải nhật ký đã chạy. Kết quả mong đợi là các ca đều đạt, không có request mạng và không có thời gian ngủ thật. Khi tích hợp vào dự án lớn, bộ CI nên áp dụng chính sách chặn egress phù hợp để phát hiện những đường gọi HTTP ngoài phạm vi fixture; chỉ một client được tiêm mock không bảo đảm mọi mã trong tiến trình đều offline.

### Phân tầng các bộ kiểm thử của ứng dụng Python

- **Unit test nghiệp vụ:** thay adapter bằng một đối tượng giả chỉ trả `Item` hoặc lỗi miền. Kiểm tra phản ứng của CLI, handler web hoặc tác vụ nền.
- **Kiểm thử adapter offline của bài này:** giữ adapter và client thật, thay transport. Đây là nơi đặt ma trận request, schema, timeout mô phỏng và 429 định trước.
- **Kiểm thử hợp đồng:** so fixture với đặc tả đã được duyệt; thay đổi schema phải được nhìn thấy trong review. Một fake khớp với mã nhưng không khớp đặc tả vẫn là fake sai.
- **Kiểm thử hạ tầng được quản lý riêng:** nếu dự án cần chứng minh socket/TLS hoặc hành vi timeout thực, đó là phạm vi khác, trên môi trường được sở hữu hoặc được cho phép. Bài này không mở rộng sang chạy thử trên dịch vụ thật.

Với ứng dụng ASGI, không gọi adapter đồng bộ đang chặn luồng ngay trong vòng lặp sự kiện. Phiên bản bất đồng bộ cần client và hàm chờ bất đồng bộ tương ứng, cùng fixture bất đồng bộ; vẫn giữ nguyên nguyên tắc kiểm tra hợp đồng và ngân sách. Đó là thay đổi thiết kế riêng, không chỉ thêm từ khóa `async` quanh đoạn mã hiện tại.

Khi đóng gói và phát hành, giữ phụ thuộc kiểm thử tách khỏi phụ thuộc chạy ứng dụng, không phát hành fixture chứa token thật, và không để cấu hình test tự đổi sang transport mạng khi thiếu một biến môi trường. Một cấu hình sai nên làm test thất bại, không âm thầm gọi nhà cung cấp.

## Lỗi thường gặp và cách sửa

Khi một ca thất bại, đọc từ hợp đồng thay vì sửa fixture để chiều theo implementation:

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Handler báo URL khác nhưng test được sửa để bỏ qua | Sai `base_url`, đường dẫn hoặc query; adapter có thể hỏi sai tài nguyên | Đối chiếu request với `/v1/items/SKU-17`, giữ assertion URL đầy đủ và sửa bên dựng URL |
| Ca `quantity-string` vẫn thành công | Parser ép `"7"` thành `7` nên che vi phạm hợp đồng; `isinstance(True, int)` cũng nhận boolean | Không gọi `int()` để chữa payload; dùng `type(value) is int` rồi kiểm tra không âm |
| Ca timeout ném `CatalogUnavailable` | Bắt `TransportError` trước lớp timeout con, làm mất phân loại lỗi miền | Đặt `except httpx.TimeoutException` trước nhánh transport và kiểm tra `__cause__` trong test |
| Hàng đợi hết sớm hoặc adapter gửi lượt thứ tư | Có retry ngoài dự kiến, đôi khi do hai tầng retry; bộ test không còn kiểm soát số lượt | Giữ assertion hàng đợi không rỗng, đếm `calls`, bỏ tầng retry thừa; không thêm response mù quáng |
| `waits` là `[2, 1]` với kịch bản hai lần yêu cầu đợi 2 giây | Cắt ngắn lần chờ thứ hai theo ngân sách còn lại, khiến gửi sớm hơn yêu cầu | Sau lần chờ 2 giây đầu phải dừng ở response 429 thứ hai; assert hai request và `waits == [2.0]` |
| Test HTTP-date phụ thuộc giờ máy hoặc đợi sai lần hai | Gọi `datetime.now()` trực tiếp hoặc đồng hồ giả không tiến, khiến tính sai khoảng chờ | Tiêm `now()`; `FakeClock.sleep()` vừa ghi nhận vừa tăng `elapsed`; kiểm tra lịch `[2.0, 1.0]` với hai mốc tuyệt đối tương ứng |
| Test treo, chậm hoặc mong handler ngủ rồi tự timeout | Có ngủ thật, client khác dùng mạng, hoặc nhầm `MockTransport` có timeout mạng; test chập chờn và sai tầng bằng chứng | Tiêm hàm chờ giả, cho handler ném lớp timeout cần kiểm tra; rà mọi client để không có đường mạng ngoài fixture |
| Test đạt nhưng bị diễn giải là đã chứng minh tích hợp thật đúng | Fixture có thể lệch hợp đồng; mock không kiểm tra DNS, TLS hay thay đổi của nhà cung cấp | Review dữ liệu mẫu với hợp đồng được duyệt và ghi rõ giới hạn kết luận; không sửa bài thành thử nghiệm trên API thật |

## Bài thực hành

Chỉ làm việc với dịch vụ mẫu trong tiến trình đã mô tả. Không gọi endpoint bên ngoài và không thực hiện kiểm thử hạn mức thật.

Mỗi bài tạo fixture mới, dùng SKU `SKU-17` và payload `item_payload()` ở mục 4 nếu không nêu thay đổi. Đầu ra cần nộp là một test độc lập cùng các assertion được yêu cầu; không dùng kết quả của bài trước làm điều kiện đầu vào.

1. **Cơ bản, media type có tham số.** Tạo response 200 có `Content-Type: application/json; charset=utf-8` và payload đúng. Kiểm tra toàn bộ `Item`, số lượt gửi, lịch chờ, hàng đợi còn lại; giải thích vì sao không cần schema JSON khác.
2. **Biên thời gian tuyệt đối.** Tạo chuỗi hai phản hồi 429 dạng HTTP-date: lần đầu đến `START + 2 giây`, lần sau đến `START + 3 giây`, rồi `ok()`. Viết test kiểm tra kết quả, `waits`, `elapsed`, số lượt gửi và hàng đợi. Không thay đồng hồ giả bằng giờ máy.
3. **Ngoại lệ sau retry.** Tạo các sự kiện `limited("1")`, `httpx.Response(401)`, `ok()`. Gọi adapter một lần và kiểm tra loại lỗi, `status_code`, số lượt gửi, lịch chờ, số sự kiện chưa dùng. Không sửa adapter để dùng hết phản hồi.
4. **Tổng hợp, cô lập ngân sách.** Tạo một adapter với chuỗi `limited("2"), ok(), limited("2"), ok()`. Gọi `get_item("SKU-17")` hai lần liên tiếp và kiểm tra cả hai kết quả; kiểm tra trạng thái quan sát sau từng lời gọi để chứng minh ngân sách 3 giây được tạo lại cho mỗi lần gọi, không phải dùng chung.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Tạo `httpx.Response(200, json=item_payload(), headers={"Content-Type": "application/json; charset=utf-8"})`. Kết quả phải bằng `Item("SKU-17", 7, 129000, "VND")`, `len(calls) == 1`, `clock.waits == []` và `not pending`. Hàm tách phần tham số sau dấu `;`, nên media type vẫn là `application/json`; cấu trúc JSON không đổi.
2. Dùng `format_datetime(START + timedelta(seconds=2), usegmt=True)` và mốc tương tự với 3 giây để tạo hai header. Kết quả là `Item` đầy đủ như bài 1, `waits == [2.0, 1.0]`, `elapsed == 3.0`, ba lượt gửi và hàng đợi rỗng. Sau lần chờ đầu, `now()` đã là `START + 2 giây`, nên chỉ còn chờ một giây đến mốc thứ hai. Kết quả `[2.0, 3.0]` cho thấy đồng hồ không tiến hoặc nhầm thời điểm tuyệt đối thành khoảng chờ.
3. Bao lời gọi trong `pytest.raises(CatalogHTTPError)` và kiểm tra `caught.value.status_code == 401`. Phải có hai lượt gửi, `waits == [1.0]`, `elapsed == 1.0` và `len(pending) == 1`. Lỗi xác thực không thuộc chính sách retry 429; phản hồi 200 cuối được giữ lại để chứng minh adapter biết dừng.
4. Sau lần gọi đầu: kết quả bằng `Item` đầy đủ như bài 1, hai request, `waits == [2.0]`, `elapsed == 2.0`, hai sự kiện còn lại. Sau lần hai: cũng nhận đúng `Item`, tổng bốn request, lịch chờ gộp `[2.0, 2.0]`, `elapsed == 4.0`, hàng đợi rỗng. Cả hai thành công vì `total_wait` khởi tạo trong mỗi lời gọi; đồng hồ và lịch sử của fixture vẫn được giữ để quan sát tổng thể. Đây không phải ngân sách dùng chung giữa worker hoặc nhiều tiến trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thay cả `CatalogAdapter.get_item()` bằng một đối tượng giả không kiểm tra được cùng ranh giới với `MockTransport`?
2. Vì sao `isinstance(value, int)` chưa đủ để kiểm tra trường số nguyên trong hợp đồng này?
3. Handler ném `ReadTimeout` chứng minh điều gì, và có chứng minh client sẽ ngắt kết nối thật theo timeout cấu hình không?
4. Khi 429 yêu cầu chờ lâu hơn giới hạn cục bộ, vì sao không dùng `min(server_delay, local_limit)` rồi gửi tiếp?
5. Tổng ngân sách chờ retry 3 giây khác deadline toàn bộ `get_item()` ở điểm nào?
6. Nêu một lỗi bộ test offline không thể phát hiện dù mọi ca đều đạt. Cần giới hạn kết luận ra sao mà không tiến hành thử nghiệm trên dịch vụ bên ngoài?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thay adapter chỉ kiểm tra phản ứng nghiệp vụ trước kết quả giả, bỏ qua việc dựng request, đọc JSON, kiểm tra schema và ánh xạ lỗi. `MockTransport` giữ adapter và HTTP client thật nên đi qua các phần này, nhưng vẫn không đi qua mạng.
2. Trong Python, `bool` là lớp con của `int`, nên `isinstance(True, int)` đúng dù hợp đồng không chấp nhận boolean. Dùng `type(value) is int` và kiểm tra không âm để khớp quy tắc đã công bố, thay vì ép kiểu.
3. Nó chứng minh nhánh bắt lỗi của adapter chuyển ngoại lệ sang `CatalogTimeout` và dừng đúng chính sách. Handler được gọi trực tiếp, không có kết nối thật, nên test không chứng minh cơ chế timeout của mạng hay thời gian cắt kết nối.
4. Khoảng chờ đã bị cắt ngắn sẽ khiến request kế tiếp gửi sớm hơn yêu cầu của phản hồi. Theo hợp đồng bài này phải dừng với `CatalogRateLimited`, giữ nguyên thông tin chờ cho bên gọi, không tự mở vòng retry khác để vô hiệu hóa giới hạn.
5. Ngân sách chờ chỉ cộng các lần gọi hàm `sleep` do retry, không cộng thời gian I/O hoặc xử lý. Vì vậy một thao tác có tổng chờ không quá 3 giây vẫn có thể kéo dài hơn 3 giây; deadline toàn cục cần theo dõi thời gian trôi riêng bằng đồng hồ đơn điệu.
6. Ví dụ: chứng chỉ TLS không hợp lệ, DNS không phân giải được hoặc nhà cung cấp đã đổi schema mà fixture chưa cập nhật. Mock không đi qua các đường này; chỉ kết luận adapter xử lý đúng tập hợp đồng và sự kiện mô phỏng, không xác nhận kết nối hay hợp đồng hiện tại của nhà cung cấp.

</details>

## Checklist trước khi xuất bản

- [ ] Client của fixture luôn gắn `MockTransport`; handler không có nhánh chuyển tiếp mạng hay dùng token thật.
- [ ] Handler kiểm tra GET, URL đầy đủ, body rỗng, `Accept` và header xác thực giả theo hợp đồng.
- [ ] Ca thành công so toàn bộ `Item`; có ca tham số media type và trường bổ sung được bỏ qua.
- [ ] Ma trận schema từ chối chuỗi, số thực, boolean, `null`, trường thiếu và giá trị ngoài miền; mỗi ca dừng sau một request.
- [ ] Timeout được phát sinh trực tiếp bằng ngoại lệ mô phỏng; test phân biệt timeout với lỗi transport khác, không ngủ thật.
- [ ] Hai dạng `Retry-After` có assertion lịch chờ và số lượt; đồng hồ giả tiến theo mỗi lần chờ.
- [ ] Thiếu hoặc sai header, vượt giới hạn mỗi lần chờ, hết lượt và hết tổng ngân sách đều có ca dừng; không cắt ngắn delay.
- [ ] Các ca lỗi sau 429 giữ đúng phân loại; response mồi còn trong hàng đợi chứng minh không có request thừa.
- [ ] Hai lời gọi trên cùng adapter có ngân sách riêng; fixture không chia sẻ hàng đợi hoặc đồng hồ giữa các test và đóng client ở teardown.
- [ ] Tài liệu kết quả ghi rõ đây là kiểm thử offline, không tuyên bố đã kiểm tra DNS, TLS hay hạn mức của nhà cung cấp; lỗi và log không chứa bí mật.

## Tổng kết

Một bộ kiểm thử adapter đáng tin cậy cần kiểm tra hai chiều: **request gửi ra đúng hợp đồng** và **response được chuyển thành kết quả hoặc lỗi đúng hợp đồng**. Dịch vụ mẫu trong tiến trình giúp điều khiển sai kiểu dữ liệu, timeout và 429 một cách tái lập mà không phụ thuộc dịch vụ thật. Với 429, tính đúng bao gồm cả việc biết dừng: hữu hạn số lượt, hữu hạn ngân sách chờ và không gửi sớm hơn thời gian chờ hợp lệ đã nhận.

## Tài liệu tham khảo

1. [HTTPX — Transports, Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports): Tra cứu cách truyền handler vào `MockTransport` và phân biệt transport giả với WSGI/ASGI transport.
2. [HTTPX — Exceptions](https://www.python-httpx.org/exceptions/): Đối chiếu hệ lớp timeout, transport và thứ tự bắt ngoại lệ trong adapter.
3. [pytest 8.3 — Fixtures và teardown](https://docs.pytest.org/en/8.3.x/how-to/fixtures.html#teardown-cleanup-aka-fixture-finalization): Tra cứu fixture dùng `yield`, vòng đời tài nguyên và dọn dẹp client sau test.
4. [RFC 6585 — 429 Too Many Requests, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): Tra cứu ý nghĩa mã 429 và tính tùy chọn của header `Retry-After`.
5. [RFC 9110 — Retry-After, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): Đối chiếu hai dạng giá trị delay-seconds và HTTP-date để thiết kế fixture đúng giao thức.
6. [Python 3.11 — email.utils.parsedate_to_datetime](https://docs.python.org/3.11/library/email.utils.html#email.utils.parsedate_to_datetime): Tra cứu chuyển ngày trong header thành `datetime`, gồm lưu ý về múi giờ và lỗi phân tích.
