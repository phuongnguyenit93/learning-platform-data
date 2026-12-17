# Nghiệm thu SDK HTTP bằng hợp đồng, kiểm tra kiểu, log đã lọc và hướng dẫn bản phát hành

> **Trọng tâm bài học:** nối từng cam kết của SDK với bộ kiểm thử hợp đồng, phạm vi kiểm tra kiểu, log đã lọc và hướng dẫn của cùng một ứng viên. **Nguyên tắc cốt lõi:** chỉ kết luận trong phạm vi bằng chứng hiện có; thiết kế hợp lý và kết quả mô phỏng chưa đủ để xác nhận phát hành.

## Mục tiêu học tập

- Lập ma trận truy vết C01–C10 tới request, response, lớp lỗi và quyền sở hữu client cần đối chiếu.
- Phân biệt kiểm tra kiểu tĩnh, kiểm tra JSON tại runtime và kiểm thử bằng transport giả, nêu được giới hạn của từng loại.
- Rà soát log theo allowlist năm trường và chỉ ra dữ liệu tổng hợp nào phải bị loại khỏi bằng chứng.
- Đối chiếu phiên bản, phạm vi và nguồn gốc của bốn đầu ra để phát hiện hồ sơ lệch ứng viên hoặc thiếu bằng chứng.
- Soạn kết luận nghiệm thu và hướng dẫn bản nháp nhất quán với trạng thái `NOT_RUN`, không suy diễn thành đã phát hành.

Một SDK có thể trả đúng một sản phẩm trong ví dụ nhưng vẫn chưa đủ điều kiện bàn giao: nó có thể gửi sai đường dẫn, biến lỗi 404 thành `None`, để JSON không hợp lệ đi qua ranh giới kiểu, hoặc ghi toàn bộ phản hồi vào log. Nghiệm thu cần trả lời được bốn câu hỏi riêng:

- SDK có thực hiện đúng hợp đồng mà người dùng dựa vào không?
- Giao diện Python có giữ được thông tin kiểu khi người khác sử dụng không?
- Có thể giải thích kết quả mà không để lộ dữ liệu không cần thiết không?
- Người nhận có dùng đúng phiên bản, hiểu giới hạn và xử lý lỗi được không?

Trong phạm vi **PYTHON_APPLICATION_DEVELOPMENT**, SDK là một thành phần có thể được dùng từ công cụ dòng lệnh, tác vụ nền hoặc ứng dụng web. Một lỗi hợp đồng ở SDK có thể lan sang cả ba nơi. Bài này tập trung vào hồ sơ bàn giao của chương **Dự án SDK HTTP**, không mở rộng sang triển khai dịch vụ WSGI/ASGI hay thiết kế lại máy chủ.

> **Giới hạn của toàn bộ bài:** chỉ đọc, soạn và tự đối chiếu tài liệu tĩnh. Catalog, mã sản phẩm, mã truy vết và phiên bản dưới đây đều là dữ liệu học tập tổng hợp do nhóm sở hữu. Mọi ví dụ HTTP đều gắn `httpx.MockTransport`, xử lý trong bộ nhớ, không dùng dịch vụ thật. Không thực thi mã, kiểm thử, kiểm tra kiểu, cài phụ thuộc, build, CI, phát hành hay gửi yêu cầu mạng theo bài này. Các báo cáo và dòng log là **MÔ PHỎNG, CHƯA CHẠY**, không phải kết quả đã đo. Không có tài khoản, khóa hay bí mật thật.

## 1. Chốt đối tượng nghiệm thu trước khi đọc kết quả

### 1.1. Bốn đầu ra và một mối liên kết

Hồ sơ nghiệm thu tối thiểu gồm:

| Đầu ra | Cần chứng minh điều gì? | Không thể tự chứng minh điều gì? |
|---|---|---|
| Bộ kiểm thử hợp đồng | Request, response, lỗi và tác động quan sát được khớp đặc tả | Máy chủ thật cũng tuân theo đặc tả |
| Báo cáo kiểm tra kiểu | Phạm vi mã được kiểm tra không có lỗi kiểu theo cấu hình đã ghi | JSON lúc chạy hợp lệ, hoặc chương trình không có lỗi nghiệp vụ |
| Bằng chứng log đã lọc | Những trường cần chẩn đoán còn dùng được, trường ngoài chính sách không xuất hiện | Toàn bộ hệ thống vận hành không còn nơi nào ghi dữ liệu nhạy cảm |
| Hướng dẫn phiên bản | Người nhận biết API, lỗi, quyền sở hữu tài nguyên và giới hạn | Gói phân phối thực tế đã được tạo và xác minh |

Bốn đầu ra phải trỏ về **cùng một ứng viên**. Một báo cáo kiểu của bản cũ và một log của bản mới không tạo thành hồ sơ hợp lệ. Trong dự án thực, cần định danh mã nguồn bất biến, phiên bản, bản hợp đồng, cấu hình công cụ và định danh hiện vật phân phối. Trong bài học tĩnh này, các trường chưa thu thập phải để `null` hoặc `NOT_RUN`; không điền một mã commit, checksum hay exit code tưởng tượng.

Dùng các nhãn học tập sau xuyên suốt:

- Ứng viên: `training-catalog-sdk`, phiên bản **dự kiến** `0.4.0`.
- Bản hợp đồng nội bộ: `catalog-read-v1`.
- Tình huống: đọc sản phẩm giả `P001`, tên `Notebook demo`, giá `1250` đơn vị nhỏ của USD, tương đương 12,50 USD.
- Phạm vi: API đồng bộ, một thao tác đọc, không xác thực, không ghi dữ liệu, không phân trang, không retry tự động.
- Môi trường mục tiêu để mô tả cú pháp: Python 3.11. Chưa có kết quả xác nhận trên bất kỳ phiên bản Python nào.

Tên phân phối có dấu gạch nối và tên import `catalog_sdk` là hai tên khác nhau. Không suy ra rằng tên phân phối này tồn tại trên kho công khai, và không tìm hay cài một gói có tên tương tự.

### 1.2. Nghiệm thu có ba trạng thái, không chỉ xanh hoặc đỏ

- **Đạt:** có đủ bằng chứng thực tế, đúng ứng viên và đúng phạm vi đã thống nhất.
- **Không đạt:** có yêu cầu bắt buộc bị vi phạm, chẳng hạn giá âm được chấp nhận hoặc log chứa nội dung phản hồi.
- **Chưa đủ bằng chứng:** thiếu báo cáo, chưa chạy, chưa biết phiên bản công cụ, hoặc chỉ có kết quả mô phỏng.

Hồ sơ trong bài thuộc trạng thái thứ ba. Có thể đánh giá chất lượng thiết kế bằng đọc tĩnh, nhưng không thể ký xác nhận phát hành từ các ví dụ mô phỏng.

### 1.3. Sơ đồ truy vết hồ sơ nghiệm thu

```mermaid
flowchart TD
    A["Ứng viên 0.4.0 và hợp đồng catalog-read-v1"] --> B["Ma trận C01–C10"]
    B --> C["Thiết kế ca kiểm thử với MockTransport"]
    B --> D["Phạm vi kiểu SDK và mã người dùng"]
    B --> E["Allowlist log năm trường"]
    A --> F["Hướng dẫn bản nháp đúng phiên bản"]
    C --> G["Đối chiếu manifest và nguồn gốc bằng chứng"]
    D --> G
    E --> G
    F --> G
    G --> H{"Có bằng chứng thực tế đúng ứng viên?"}
    H -->|"Không: tình huống bài học"| I["HOLD phát hành; giữ NOT_RUN và null"]
    H -->|"Có: ngoài phạm vi bài học"| J["Đánh giá từng điều kiện chấp thuận"]
```

Các nhánh C, D, E, F bổ sung cho nhau, không thay thế nhau. Nhánh J chỉ diễn tả ranh giới ra quyết định trong một quy trình khác, không phải chỉ dẫn chạy công cụ hay thu thập dữ liệu thật trong bài này.

## 2. Viết hợp đồng đủ chính xác để có thể phản bác

Hợp đồng là những điều bên sử dụng được quyền trông đợi. Nó phải được chốt độc lập với mã hiện tại, nếu không kiểm thử dễ chỉ lặp lại cùng một lỗi của phần triển khai.

### 2.1. Hợp đồng `catalog-read-v1`

| Mã | Cam kết trong ví dụ học tập |
|---|---|
| C01 | `get_product("P001")` gửi đúng một request `GET /v1/products/P001`, không query, không body; có `Accept: application/json` và `X-SDK-Version: 0.4.0` |
| C02 | ID phải khớp `P` và đúng ba chữ số ASCII; đầu vào không đúng gây `ValueError` trước khi gọi transport |
| C03 | HTTP 200 với media type `application/json` và dữ liệu đúng trả về `Product` bất biến; `id` trả về phải bằng ID đã yêu cầu |
| C04 | `id`, `name`, `price_minor`, `currency` là trường bắt buộc; tên không rỗng sau khi bỏ khoảng trắng; giá là số nguyên không âm, loại trừ `bool`; tiền tệ của hợp đồng này là `USD` |
| C05 | Trường JSON bổ sung được bỏ qua để tương thích bổ sung; thiếu trường bắt buộc, sai kiểu, sai giá trị, JSON hỏng hoặc media type sai gây `InvalidResponse` |
| C06 | HTTP 404 gây `ProductNotFound`; HTTP khác 200 và 404 gây `RemoteError`, giữ `status_code`; 3xx không được tự đi theo |
| C07 | Timeout được đổi thành `SDKTimeout`; lỗi request khác được đổi thành `SDKTransportError`; SDK không tự retry |
| C08 | Lỗi công khai không chứa body, URL đầy đủ hay thông điệp lỗi gốc; chỉ giữ mã trạng thái và mã truy vết đã chuẩn hóa khi có |
| C09 | Log của SDK chỉ có đúng năm trường được cho phép: `event`, `outcome`, `sdk_version`, `status_code`, `request_id` |
| C10 | Client HTTP được bên gọi truyền vào và quản lý vòng đời; SDK không tự đóng client mượn; kiểu trả về công khai là `Product`, không phải `Any` |

Một phản hồi hợp lệ do fake tạo trong bộ nhớ:

```json
{
  "id": "P001",
  "name": "Notebook demo",
  "price_minor": 1250,
  "currency": "USD"
}
```

Giá dùng số nguyên theo đơn vị nhỏ để không đưa sai số số thực vào ví dụ. Đây là quy ước cụ thể của hợp đồng, không phải khẳng định mọi API tiền tệ đều có hai chữ số thập phân. `USD` được giới hạn rõ ràng; không tự diễn giải giá của tiền tệ khác.

C05 lựa chọn cách đọc tương thích với trường bổ sung. Điều đó không cho phép bỏ qua thay đổi kiểu của `price_minor`, đổi tên trường bắt buộc hoặc bỏ kiểm tra ID. C06 coi 429 và 503 là lỗi được trả về cho bên gọi, không hứa hẹn retry sau một thời gian. Nếu sau này thêm retry, chính sách đó phải được mô tả và có ca hợp đồng riêng.

### 2.2. Vì sao đây chưa phải kiểm thử tích hợp nhà cung cấp?

Fake trả đúng dữ liệu do người viết kiểm soát. Nó kiểm tra cách SDK dựng request và xử lý response trước một hợp đồng cố định; nó không xác nhận DNS, TLS, độ trễ, giới hạn tải, xác thực hay hành vi máy chủ thật. Nếu fake và SDK cùng hiểu sai đặc tả thì các ca có thể vẫn trông hợp lý. Người rà soát phải đối chiếu từng khẳng định với C01–C10, không lấy fake làm nguồn chân lý.

HTTPX cho phép truyền transport riêng vào `Client`; `MockTransport` dùng một hàm handler để trả phản hồi định trước thay vì thực hiện request mạng. Toàn bộ ví dụ dưới đây cố định transport giả, không có nhánh chuyển sang transport thật. [Tài liệu HTTPX về transport giả](https://www.python-httpx.org/advanced/transports/).

## 3. Một lát cắt SDK có thể đọc và nghiệm thu được

Các đường dẫn trong phần này chỉ là **tên tệp đề xuất trong tài liệu**, không yêu cầu tạo hoặc chạy chúng. Để bài tự chứa, đoạn sau biểu diễn nội dung của `catalog_sdk/__init__.py`. Đây là mã minh họa thu gọn, chưa phải một gói đã phát hành.

```python
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Literal

import httpx

__version__ = "0.4.0"  # Nhãn ứng viên học tập, chưa phát hành.
_LOG = logging.getLogger("catalog_sdk")
_PRODUCT_ID = re.compile(r"P[0-9]{3}")
_TRACE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
Outcome = Literal[
    "ok", "not_found", "http_error", "invalid_payload",
    "timeout", "transport_error",
]


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    price_minor: int
    currency: str


class SDKError(Exception):
    pass


class RemoteError(SDKError):
    def __init__(self, status_code: int, request_id: str | None) -> None:
        self.status_code = status_code
        self.request_id = request_id
        super().__init__(f"catalog returned HTTP {status_code}")


class ProductNotFound(RemoteError):
    pass


class InvalidResponse(SDKError):
    pass


class SDKTimeout(SDKError):
    pass


class SDKTransportError(SDKError):
    pass


def _safe_request_id(value: str | None) -> str | None:
    if value is not None and _TRACE_ID.fullmatch(value):
        return value
    return None


def _emit(
    outcome: Outcome,
    status_code: int | None = None,
    request_id: str | None = None,
) -> None:
    event = {
        "event": "catalog.get",
        "outcome": outcome,
        "sdk_version": __version__,
        "status_code": status_code,
        "request_id": _safe_request_id(request_id),
    }
    _LOG.info("%s", json.dumps(event, sort_keys=True))


def _parse_product(value: object) -> Product:
    if not isinstance(value, dict):
        raise InvalidResponse("catalog payload invalid")
    product_id: object = value.get("id")
    name: object = value.get("name")
    price: object = value.get("price_minor")
    currency: object = value.get("currency")
    if not isinstance(product_id, str) or not _PRODUCT_ID.fullmatch(product_id):
        raise InvalidResponse("catalog payload invalid")
    if not isinstance(name, str) or not name.strip():
        raise InvalidResponse("catalog payload invalid")
    if not isinstance(price, int) or isinstance(price, bool) or price < 0:
        raise InvalidResponse("catalog payload invalid")
    if not isinstance(currency, str) or currency != "USD":
        raise InvalidResponse("catalog payload invalid")
    return Product(product_id, name, price, currency)


class CatalogSDK:
    def __init__(self, http: httpx.Client) -> None:
        # Mượn client; bên gọi chịu trách nhiệm đóng.
        self._http = http

    def get_product(self, product_id: str) -> Product:
        if not _PRODUCT_ID.fullmatch(product_id):
            raise ValueError("product_id must match P[0-9]{3}")
        try:
            response = self._http.get(
                f"/v1/products/{product_id}",
                headers={
                    "Accept": "application/json",
                    "X-SDK-Version": __version__,
                },
                timeout=2.0,
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            _emit("timeout")
            raise SDKTimeout("catalog request timed out") from None
        except httpx.RequestError:
            _emit("transport_error")
            raise SDKTransportError("catalog transport failed") from None

        status = response.status_code
        request_id = _safe_request_id(response.headers.get("X-Request-ID"))
        if status == 404:
            _emit("not_found", status, request_id)
            raise ProductNotFound(status, request_id)
        if status != 200:
            _emit("http_error", status, request_id)
            raise RemoteError(status, request_id)

        try:
            media_type = response.headers.get("Content-Type", "")
            media_type = media_type.split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                raise InvalidResponse("catalog payload invalid")
            product = _parse_product(response.json())
            if product.id != product_id:
                raise InvalidResponse("catalog payload invalid")
        except (ValueError, InvalidResponse):
            _emit("invalid_payload", status, request_id)
            raise InvalidResponse("catalog payload invalid") from None

        _emit("ok", status, request_id)
        return product
```

Những quyết định quan trọng khi đọc mã:

- Ranh giới JSON nhận `object`, kiểm tra dữ liệu rồi mới tạo `Product`. Type hint ở kiểu trả về không tự kiểm tra dữ liệu của `response.json()`.
- Python coi `bool` là một lớp con của `int`; vì thế chỉ kiểm tra `isinstance(price, int)` sẽ chấp nhận `True`. Hợp đồng chủ động loại trường hợp này.
- `ProductNotFound` là một `RemoteError`. Khi hướng dẫn bắt lỗi, cần bắt lớp cụ thể trước lớp tổng quát.
- Timeout được bắt trước `RequestError` vì nằm trong cây lỗi request của HTTPX. Các lớp lỗi gốc của HTTPX và quan hệ kế thừa được mô tả trong [tài liệu ngoại lệ HTTPX](https://www.python-httpx.org/exceptions/).
- `from None` không xóa lỗi khỏi toàn bộ bộ nhớ hay bảo đảm không ai đọc được nó; ở đây nó ngăn hiển thị chuỗi ngữ cảnh gốc mặc định khi lỗi SDK được trình bày. Không gắn body hoặc request gốc vào lỗi công khai.
- SDK không cấu hình root logger, không thêm handler toàn cục và không tự bật log HTTPX. Ứng dụng quyết định nơi xuất log; chính sách SDK chỉ bao phủ logger `catalog_sdk`.

Đoạn này chưa xử lý API bất đồng bộ, streaming, dữ liệu rất lớn hay thay đổi chính sách retry. Không gắn các cam kết đó vào bản hướng dẫn của một SDK chỉ có một thao tác đọc.

## 4. Bộ kiểm thử hợp đồng: quan sát đầu vào lẫn đầu ra

### 4.1. Ma trận trước, mã sau

| Nhóm ca | Dữ liệu giả | Khẳng định bắt buộc | Hợp đồng |
|---|---|---|---|
| Happy path | P001, HTTP 200, JSON đúng | Method/path/query/body/header và `Product` đúng | C01, C03 |
| ID không hợp lệ | `P01`, `DEMO` | `ValueError`, handler không được gọi | C02 |
| Trường bổ sung | Thêm `display_hint` | Vẫn đọc được, không thêm trường vào `Product` | C05 |
| Dữ liệu sai | Thiếu giá, giá bool/âm/chuỗi, tiền tệ khác, ID lệch, tên rỗng, root là list | `InvalidResponse`, không trả một phần dữ liệu | C03–C05 |
| Media type/JSON | `text/plain`, JSON hỏng | `InvalidResponse` | C05 |
| Trạng thái lỗi | 404, 301, 429, 503 | Đúng lớp lỗi, giữ status, không redirect/retry | C06–C08 |
| Lỗi request | ReadTimeout, ConnectError giả | Đổi lỗi, một lần gọi, thông điệp an toàn | C07–C08 |
| Log | Marker giả trong tên, body và header không cho phép | Marker không có trong log; đúng năm trường | C08–C09 |
| Vòng đời | Client được mượn | Còn mở trong `with`, đóng sau `with` | C10 |

Không dùng `sleep` để giả timeout; handler có thể ném `ReadTimeout` ngay trong bộ nhớ. Cách này kiểm tra việc **ánh xạ ngoại lệ**, không đo được mốc 2 giây của mạng thật. Tương tự, một lần gọi fake chứng minh SDK không có vòng retry trong tình huống đó, không chứng minh mọi transport tương lai cũng không retry.

### 4.2. Mã kiểm thử minh họa, chưa thực thi

Đoạn dưới biểu diễn `tests/test_contract.py`. Không có request ra ngoài vì hàm tạo client chỉ dùng `MockTransport`. Địa chỉ `.invalid` là nhãn định tuyến của fake, không phải một môi trường thử nghiệm cần truy cập.

```python
from collections.abc import Callable
import json
import logging

import httpx
import pytest

from catalog_sdk import (
    CatalogSDK, InvalidResponse, Product, ProductNotFound,
    RemoteError, SDKError, SDKTimeout, SDKTransportError, __version__,
)

Handler = Callable[[httpx.Request], httpx.Response]


def client_for(handler: Handler) -> httpx.Client:
    return httpx.Client(
        base_url="https://catalog.example.invalid",
        transport=httpx.MockTransport(handler),
        trust_env=False,
        follow_redirects=False,
    )


def product_payload() -> dict[str, object]:
    # Tạo dict mới mỗi lần để một ca không làm thay đổi ca khác.
    return {
        "id": "P001", "name": "Notebook demo",
        "price_minor": 1250, "currency": "USD",
    }


def test_request_and_product() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.method == "GET"
        assert request.url.host == "catalog.example.invalid"
        assert request.url.path == "/v1/products/P001"
        assert request.url.query == b""
        assert request.content == b""
        assert request.headers["Accept"] == "application/json"
        assert request.headers["X-SDK-Version"] == __version__ == "0.4.0"
        return httpx.Response(200, json=product_payload())

    with client_for(handler) as http:
        product = CatalogSDK(http).get_product("P001")
        assert product == Product("P001", "Notebook demo", 1250, "USD")
        assert not http.is_closed
    assert http.is_closed
    assert len(calls) == 1


@pytest.mark.parametrize("product_id", ["P01", "DEMO"])
def test_invalid_id_never_reaches_transport(product_id: str) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=product_payload())

    with client_for(handler) as http:
        with pytest.raises(ValueError, match="product_id must match"):
            CatalogSDK(http).get_product(product_id)
    assert calls == 0


def test_additive_field_is_ignored() -> None:
    data = product_payload()
    data["display_hint"] = "demo-only"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=data)

    with client_for(handler) as http:
        assert CatalogSDK(http).get_product("P001") == Product(
            "P001", "Notebook demo", 1250, "USD"
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("price_minor", True), ("price_minor", -1),
        ("price_minor", "1250"), ("currency", "EUR"),
        ("id", "P002"), ("name", "  "),
    ],
)
def test_invalid_field(field: str, value: object) -> None:
    data = product_payload()
    data[field] = value

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=data)

    with client_for(handler) as http:
        with pytest.raises(InvalidResponse, match="catalog payload invalid"):
            CatalogSDK(http).get_product("P001")


@pytest.mark.parametrize("case", ["missing-price", "root-list"])
def test_invalid_shape(case: str) -> None:
    data = product_payload()
    del data["price_minor"]
    payload: object = data if case == "missing-price" else []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with client_for(handler) as http:
        with pytest.raises(InvalidResponse):
            CatalogSDK(http).get_product("P001")


@pytest.mark.parametrize(
    ("content_type", "body"),
    [("text/plain", "demo"), ("application/json", "{")],
)
def test_invalid_representation(content_type: str, body: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"Content-Type": content_type}, content=body,
        )

    with client_for(handler) as http:
        with pytest.raises(InvalidResponse):
            CatalogSDK(http).get_product("P001")


@pytest.mark.parametrize("status", [404, 301, 429, 503])
def test_status_mapping_no_retry_or_redirect(status: int) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            status,
            headers={
                "X-Request-ID": "trace-demo-001",
                "Location": "/demo-only",
            },
            text="private-demo-body",
        )

    expected = ProductNotFound if status == 404 else RemoteError
    with client_for(handler) as http:
        with pytest.raises(expected) as caught:
            CatalogSDK(http).get_product("P001")
    assert type(caught.value) is expected
    assert caught.value.status_code == status
    assert caught.value.request_id == "trace-demo-001"
    assert str(caught.value) == f"catalog returned HTTP {status}"
    assert calls == 1


@pytest.mark.parametrize(
    ("source_error", "target_error"),
    [
        (httpx.ReadTimeout, SDKTimeout),
        (httpx.ConnectError, SDKTransportError),
    ],
)
def test_request_error_mapping(
    source_error: type[httpx.RequestError],
    target_error: type[SDKError],
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise source_error("private-demo-detail", request=request)

    with client_for(handler) as http:
        with pytest.raises(target_error) as caught:
            CatalogSDK(http).get_product("P001")
    assert "private-demo-detail" not in str(caught.value)
    assert calls == 1


def test_log_allowlist(caplog: pytest.LogCaptureFixture) -> None:
    data = product_payload()
    data["name"] = "private-demo-value"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=data,
            headers={
                "X-Request-ID": "trace-demo-001",
                "X-Demo-Private": "private-demo-value",
            },
        )

    with caplog.at_level(logging.INFO, logger="catalog_sdk"):
        with client_for(handler) as http:
            CatalogSDK(http).get_product("P001")
    records = [r for r in caplog.records if r.name == "catalog_sdk"]
    assert len(records) == 1
    event: object = json.loads(records[0].getMessage())
    assert isinstance(event, dict)
    assert set(event) == {
        "event", "outcome", "sdk_version", "status_code", "request_id",
    }
    assert event["event"] == "catalog.get"
    assert event["outcome"] == "ok"
    assert event["status_code"] == 200
    assert event["request_id"] == "trace-demo-001"
    assert event["sdk_version"] == "0.4.0"
    assert "private-demo-value" not in caplog.text


def test_error_log_and_request_id_filter(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404, text="private-demo-body",
            headers={"X-Request-ID": "demo reference"},
        )

    with caplog.at_level(logging.INFO, logger="catalog_sdk"):
        with client_for(handler) as http:
            with pytest.raises(ProductNotFound) as caught:
                CatalogSDK(http).get_product("P001")
    assert caught.value.request_id is None
    records = [r for r in caplog.records if r.name == "catalog_sdk"]
    assert len(records) == 1
    event: object = json.loads(records[0].getMessage())
    assert isinstance(event, dict)
    assert event["request_id"] is None
    assert event["outcome"] == "not_found"
    assert "private-demo-body" not in caplog.text
    assert "demo reference" not in caplog.text
```

`parametrize` biểu diễn nhiều bộ dữ liệu cho cùng một hành vi; số hàm test vì vậy khác số ca kiểm thử. Không ghi một con số “passed” chỉ bằng cách đếm hàm. Cơ chế tham số hóa được mô tả trong [tài liệu pytest](https://docs.pytest.org/en/stable/how-to/parametrize.html). `caplog` cho phép thu `LogRecord` và nội dung đã định dạng để khẳng định về log; không cần thay root logger hay ghi log ra tệp để minh họa. [Tài liệu pytest về caplog](https://docs.pytest.org/en/stable/how-to/logging.html).

### 4.3. Đọc phần thiếu thay vì chỉ đọc phần có

Bộ mã minh họa chưa có khẳng định allowlist cho mọi nhánh lỗi, chưa có ca thiếu `Content-Type`, chưa thử từng trường bắt buộc bị thiếu, cũng chưa kiểm tra timeout extension được gắn vào request. Ma trận là cơ sở để phát hiện và bổ sung những khoảng trống đó trong thiết kế. Không được biến việc “đã có một test log” thành kết luận “mọi nhánh đều được bảo vệ”.

Mẫu tóm tắt kiểm thử trung thực khi chưa chạy:

```yaml
report_kind: contract-test-summary
sample_only: true
execution: NOT_RUN
candidate_version: "0.4.0"
contract_id: catalog-read-v1
source_revision: null
python_version_observed: null
httpx_version_observed: null
pytest_version_observed: null
exit_code: null
collected_cases: null
passed_cases: null
failed_cases: null
review_scope: static-reading-of-illustrative-tests
known_gaps:
  - log-allowlist-not-asserted-for-every-error-branch
  - missing-content-type-case-not-yet-shown
  - required-fields-not-exhaustively-parameterized
```

Một báo cáo thực tế cần cho biết ca nào bỏ qua, lý do bỏ qua và liệu đó có phải yêu cầu bắt buộc hay không. `skip` hoặc `xfail` không được cộng vào bằng chứng đạt cho một điều khoản chưa đáp ứng. Trong bài này không tạo báo cáo thực tế, không chạy công cụ để lấp các trường `null`.

## 5. Báo cáo kiểu: kiểm tra cả phía người dùng SDK

### 5.1. Phạm vi kiểm tra quan trọng hơn dòng thông báo đẹp

Kiểm tra mỗi phần nội bộ SDK có thể bỏ sót lỗi export hoặc làm mất kiểu khi người dùng import. Hồ sơ kiểu nên mô tả ba lớp:

1. Mã SDK và các hàm trợ giúp: tham số, kiểu trả về, đường đi ngoại lệ và dữ liệu sau kiểm tra.
2. Mã test và ví dụ người dùng hợp lệ: lời gọi thực tế của public API.
3. Mẫu sai có chủ đích: công cụ phải chỉ ra lỗi ở đúng vị trí; không nhập chung mẫu này vào bộ đòi hỏi không có lỗi.

Cấu hình **đề xuất tĩnh**, không phải cấu hình đã được chạy:

```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_unused_ignores = true
show_error_codes = true
files = ["catalog_sdk", "tests", "examples/consumer_ok.py"]
```

Phải ghi phiên bản mypy bên cạnh cấu hình: tập tùy chọn mà `strict` bật có thể thay đổi theo phiên bản. Không dùng `ignore_missing_imports = true` cho toàn bộ dự án chỉ để xóa thông báo lỗi; việc không phân tích được thư viện hay thiếu thông tin kiểu phải xuất hiện trong phần giới hạn. Các tùy chọn và ý nghĩa `strict` được mô tả trong [tài liệu cấu hình mypy](https://mypy.readthedocs.io/en/stable/config_file.html).

Mẫu người dùng hợp lệ, chỉ minh họa kiểu, không thực thi:

```python
# examples/consumer_ok.py
from catalog_sdk import CatalogSDK, Product


def display_price(sdk: CatalogSDK) -> str:
    product: Product = sdk.get_product("P001")
    return f"{product.price_minor / 100:.2f} {product.currency}"
```

Mẫu sai có chủ đích, nằm ngoài `files` của bộ hợp lệ:

```python
# typing_cases/bad_consumer.py -- mẫu phải bị công cụ từ chối.
from catalog_sdk import CatalogSDK


def wrong_usage(sdk: CatalogSDK) -> None:
    sdk.get_product(1001)  # int thay vì str: kỳ vọng lỗi đối số.
    price: str = sdk.get_product("P001").price_minor  # int sang str.
```

Hai chú thích trên là **kỳ vọng khi đọc**, không phải output thật của mypy. Nếu công cụ chấp nhận mẫu sai vì import bị biến thành `Any`, báo cáo “không có lỗi” vẫn không đạt mục tiêu. Không dùng `cast(Product, response.json())` thay thế bộ kiểm tra runtime; ép kiểu tĩnh không xác nhận JSON.

### 5.2. Phân phối thông tin kiểu là một điều kiện riêng

Cấu trúc dự kiến khi tổ chức thành package:

```text
catalog_sdk/
  __init__.py
  py.typed
examples/
  consumer_ok.py
tests/
  test_contract.py
typing_cases/
  bad_consumer.py
```

`py.typed` là marker cho package cung cấp thông tin kiểu inline; marker phải nằm trong hiện vật phân phối, không chỉ trong cây nguồn. Quy tắc này dành cho cách đóng gói package đang minh họa, không áp dụng máy móc cho gói chỉ chứa stub. [Đặc tả phân phối thông tin kiểu Python](https://typing.python.org/en/latest/spec/distributing.html).

Đọc cấu trúc trên chỉ xác nhận ý định. Do không build hay cài gói trong bài này, việc marker có trong wheel, import công khai có giữ kiểu ngoài checkout và người dùng có nhận đúng metadata đều là **chưa xác minh**.

Mẫu báo cáo kiểu đi kèm hồ sơ:

```yaml
report_kind: type-review
sample_only: true
execution: NOT_RUN
candidate_version: "0.4.0"
source_revision: null
target_python: "3.11"
mypy_version_observed: null
configuration: illustrative-tool-mypy-section
positive_scope:
  - catalog_sdk
  - tests
  - examples/consumer_ok.py
negative_scope:
  - typing_cases/bad_consumer.py
expected_negative_findings:
  - wrong-argument-type
  - incompatible-assignment
observed_diagnostics: null
exit_code: null
public_type_distribution_verified: false
verdict: INSUFFICIENT_EVIDENCE
```

Không diễn giải `observed_diagnostics: null` thành số lỗi bằng không. Khi có quyền thu thập bằng chứng thực tế trong một quy trình khác, báo cáo cần giữ nguyên phạm vi, phiên bản công cụ, cấu hình và chẩn đoán liên quan thay vì chỉ chụp dòng tổng kết.

## 6. Bằng chứng log đã lọc: cho phép ít ngay từ nguồn

### 6.1. Chính sách log của ví dụ

C09 dùng allowlist thay vì ghi cả object rồi cố xóa vài từ khóa. Nguồn tạo log chỉ nhận các giá trị có ý nghĩa chẩn đoán:

| Trường | Giá trị được phép | Lý do |
|---|---|---|
| `event` | Hằng `catalog.get` | Biết thao tác mà không cần URL |
| `outcome` | Một trong sáu nhãn cố định trong `Outcome` | Phân biệt thành công, lỗi HTTP, dữ liệu sai và lỗi request |
| `sdk_version` | Nhãn ứng viên `0.4.0` | Liên kết với hướng dẫn và báo cáo |
| `status_code` | Mã HTTP hoặc `null` | Không có mã HTTP nếu chưa có response |
| `request_id` | 1–64 ký tự thuộc `[A-Za-z0-9._-]`, hoặc `null` | Cho phép đối chiếu mã giả có giới hạn, không chép header tùy ý |

Không ghi tên sản phẩm, ID sản phẩm, giá, body, toàn bộ header, cookie, tham số URL, nội dung ngoại lệ gốc hay đối tượng request/response. Không bật `exc_info=True` tại các điểm này. Việc bỏ `request_id` sai định dạng không khiến request thất bại; nó chỉ bỏ một trường bằng chứng không đáng tin.

Chỉ kiểm tra đúng định dạng không chứng minh một mã truy vết thật không mang thông tin cá nhân. Trong tình huống vận hành khác, quyền truy cập, thời hạn lưu và việc mã đó có được phép ghi hay không vẫn cần được xác định. Bài này chỉ dùng mã tổng hợp như `trace-demo-001`.

### 6.2. Mẫu bằng chứng để người rà soát đọc

Các dòng sau được **soạn tay để mô phỏng dạng thông điệp**, không trích xuất từ một lần chạy và không phải định dạng của toàn bộ console pytest:

```jsonl
{"event":"catalog.get","outcome":"ok","request_id":"trace-demo-001","sdk_version":"0.4.0","status_code":200}
{"event":"catalog.get","outcome":"not_found","request_id":null,"sdk_version":"0.4.0","status_code":404}
{"event":"catalog.get","outcome":"invalid_payload","request_id":"trace-demo-002","sdk_version":"0.4.0","status_code":200}
{"event":"catalog.get","outcome":"timeout","request_id":null,"sdk_version":"0.4.0","status_code":null}
```

Người đọc vẫn biết trường hợp thứ ba đã nhận HTTP 200 nhưng payload không đáp ứng hợp đồng. Họ không biết tên hoặc giá của sản phẩm, vì những dữ liệu đó không cần để phân loại lỗi này. Đây là sự tối giản có chủ đích, không phải log bị thiếu do ngẫu nhiên.

Phiếu kèm bằng chứng cần nêu:

```yaml
report_kind: filtered-log-example
sample_only: true
execution: NOT_RUN
provenance: hand-authored-synthetic-lines
candidate_version: "0.4.0"
contract_id: catalog-read-v1
logger_scope: catalog_sdk
policy: five-field-allowlist
input_data: owned-synthetic-catalog
raw_production_log_used: false
verified_all_branches: false
```

Khi đọc kiểm thử log, cần hai chiều khẳng định:

- **Có:** nhãn thao tác, trạng thái, phiên bản và mã giả được phép còn đúng.
- **Không:** marker giả ngoài allowlist không xuất hiện trong thông điệp hoặc nội dung lỗi công khai.

Không chèn bí mật thật để “thử bộ lọc”. `private-demo-value` chỉ là marker học tập không có quyền truy cập gì. Không tạo tệp log thô nhạy cảm rồi mới lọc để đính kèm. Với tình huống hiện tại, dữ liệu log đã được giới hạn từ nguồn và kiểm tra trong bộ nhớ.

Phạm vi logger cũng phải ghi rõ. `caplog` chỉ được dùng ở đây để quan sát ví dụ; nó không tự là bộ lọc dữ liệu. Những logger khác của ứng dụng hoặc thư viện có thể có chính sách riêng. Vì vậy, không quảng bá mẫu này thành bằng chứng an toàn cho tất cả log của một ứng dụng web dùng SDK.

## 7. Hướng dẫn cho phiên bản dự kiến phải đọc độc lập được

Một hướng dẫn bàn giao cần đủ để người nhận hiểu đúng mà không mở mã test. Không dùng tên “latest” khi đang nghiệm thu một ứng viên cụ thể. Mẫu dưới đây là **bản nháp cho 0.4.0, chưa phát hành**, không phải thông báo đã phát hành thành công.

### 7.1. Thẻ phiên bản trong hướng dẫn

| Nội dung | Mô tả của bản nháp |
|---|---|
| Tên học tập | `training-catalog-sdk`; import `catalog_sdk` |
| Phiên bản dự kiến | `0.4.0`; chưa có hiện vật phân phối được xác minh |
| Hợp đồng | `catalog-read-v1` |
| API | `CatalogSDK(http).get_product(product_id: str) -> Product` |
| Đồng bộ/bất đồng bộ | Chỉ đồng bộ; không có `AsyncCatalogSDK` |
| Môi trường | Cú pháp minh họa Python 3.11; phiên bản HTTPX/pytest/mypy chưa thu thập |
| Dữ liệu ví dụ | Catalog giả thuộc quyền nhóm; mọi phản hồi do `MockTransport` sinh trong bộ nhớ |
| Phụ thuộc | HTTPX ở runtime; pytest và mypy thuộc nhóm công cụ chất lượng, không phải lời gọi API runtime |
| Giới hạn | Không xác thực, ghi dữ liệu, retry, phân trang, stream hoặc máy chủ thật |
| Hiện trạng | Chưa chạy, chưa build, chưa cài, chưa CI, chưa publish; quyết định bàn giao thực tế là HOLD |

Trong một hướng dẫn thực tế, phải ghi rõ dải Python và phụ thuộc đã tuyên bố, đồng thời phân biệt dải đó với các phiên bản đã được kiểm tra. Metadata `requires-python` và `dependencies` được mô tả ở [hướng dẫn pyproject.toml của PyPA](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/). Không suy từ một cấu hình mypy đặt Python 3.11 thành cam kết hỗ trợ mọi Python từ 3.11 trở lên.

Hướng dẫn này không có lệnh cài hay liên kết tải gói vì hiện chưa có hiện vật đáng tin để chỉ tới. Không thay khoảng trống ấy bằng một tên gói công khai tương tự. Phần còn thiếu cần được ghi thành điều kiện chưa đáp ứng, không che bằng hướng dẫn chung.

### 7.2. Ví dụ sử dụng hoàn toàn giả trong bộ nhớ

Đây là nội dung ví dụ mà người nhận **đọc và đối chiếu**, không thực thi trong bài:

```python
import httpx

from catalog_sdk import (
    CatalogSDK, InvalidResponse, ProductNotFound,
    RemoteError, SDKTimeout, SDKTransportError,
)


def fake_catalog(request: httpx.Request) -> httpx.Response:
    if request.method == "GET" and request.url.path == "/v1/products/P001":
        return httpx.Response(
            200,
            json={
                "id": "P001", "name": "Notebook demo",
                "price_minor": 1250, "currency": "USD",
            },
            headers={"X-Request-ID": "trace-demo-001"},
        )
    return httpx.Response(404, json={"message": "synthetic missing"})


# Luôn dùng fake; không có đường chuyển sang mạng thật.
with httpx.Client(
    base_url="https://catalog.example.invalid",
    transport=httpx.MockTransport(fake_catalog),
    trust_env=False,
    follow_redirects=False,
) as http:
    sdk = CatalogSDK(http)
    try:
        product = sdk.get_product("P001")
        display = f"{product.name}: {product.price_minor / 100:.2f} USD"
    except ProductNotFound:
        display = "Không có sản phẩm trong catalog giả"
    except SDKTimeout:
        display = "Thao tác giả lập hết thời gian chờ"
    except SDKTransportError:
        display = "Transport giả lập báo lỗi"
    except RemoteError as error:
        display = f"Catalog giả báo HTTP {error.status_code}"
    except InvalidResponse:
        display = "Dữ liệu giả không đúng hợp đồng"
```

Kỳ vọng tĩnh với P001 là chuỗi `Notebook demo: 12.50 USD`. Không gọi đó là output đã quan sát. Client đóng khi kết thúc `with`; SDK không đóng tài nguyên do bên gọi sở hữu. Không dùng lại `sdk` để gọi HTTP sau khi khối `with` kết thúc.

Input sai định dạng gây `ValueError` trước HTTP; ví dụ trên dùng ID cố định đúng nên không có nhánh nhập liệu. Một CLI nhận chuỗi từ người dùng cần xử lý lỗi đầu vào tại ranh giới CLI. Ví dụ hiển thị tên sản phẩm ra chuỗi trong bộ nhớ không có nghĩa được phép ghi tên ấy vào log vận hành.

### 7.3. Thay đổi, nâng phiên bản và khả năng quay lại

Bản nháp release note phải tách điều đã thiết kế khỏi điều đã xác nhận:

- **Thiết kế của ứng viên 0.4.0:** model bất biến, kiểm tra payload, lỗi công khai ổn định, log năm trường và quyền sở hữu client rõ ràng.
- **Chưa xác nhận:** thực thi bộ test, kết quả công cụ kiểu, đóng gói marker kiểu, nội dung hiện vật và tương thích với bản trước.
- **Không có căn cứ để tuyên bố:** “đã kiểm tra mọi Python”, “tương thích ngược hoàn toàn”, “sẵn sàng production” hoặc “đã phát hành”.

Nếu một bản trước trả `dict` còn ứng viên trả `Product`, đó là thay đổi giao diện mà hướng dẫn chuyển đổi phải chỉ ra. Nếu chưa có dữ liệu về bản trước thì ghi chưa đánh giá tương thích, không tự dựng lịch sử phiên bản. Tương tự, quay lại chỉ có ý nghĩa khi có bản trước đã biết và hiện vật tương ứng; bài này không giả định một bản `0.3.x` đã được phát hành.

Trong một quy trình bàn giao thật, hướng dẫn cần liên kết tới đúng hiện vật đã xác minh, ghi định danh nội dung và chỉ dẫn dùng lại bản đã được chấp thuận nếu ứng viên mới bị từ chối. Ở đây chỉ mô tả yêu cầu hồ sơ, không thực hiện build, tải, cài hay thay đổi môi trường.

## 8. Sản phẩm mẫu: ghép hồ sơ và đưa ra quyết định có căn cứ

**Kịch bản đầu-cuối:** nhóm đang rà soát bản nháp SDK đồng bộ `training-catalog-sdk` dự kiến `0.4.0` theo `catalog-read-v1`. Đầu vào là ID giả `P001`, response tổng hợp gồm tên `Notebook demo`, giá `1250`, tiền tệ `USD` và request ID `trace-demo-001`. Mã SDK ở mục 3, bộ test ở mục 4 và ví dụ sử dụng ở mục 7.2 tạo thành lát cắt hoàn chỉnh để đọc, với `MockTransport` cố định và không có kết nối ra ngoài.

Luồng kỳ vọng tĩnh là `get_product("P001")` → kiểm tra ID → fake trả HTTP 200 → xác thực JSON → tạo `Product("P001", "Notebook demo", 1250, "USD")` → tạo sự kiện `ok` đúng năm trường → tạo chuỗi hiển thị `Notebook demo: 12.50 USD`. Đây là mô tả suy ra từ mã, không phải lần chạy đã quan sát. Sản phẩm bàn giao của ca này là manifest ở mục 8.1 cùng phiếu quyết định ở mục 8.4; nó nối đủ bốn đầu ra nhưng vẫn giữ quyết định phát hành là HOLD.

### 8.1. Manifest không được biến mô phỏng thành bằng chứng

Mẫu manifest sau kết nối bốn đầu ra. Các tên tệp là nhãn hồ sơ dự kiến, không phải khẳng định các tệp đó đã được tạo ngoài bài học:

```yaml
packet_kind: sdk-acceptance-draft
sample_only: true
candidate:
  distribution_name: training-catalog-sdk
  import_name: catalog_sdk
  proposed_version: "0.4.0"
  contract_id: catalog-read-v1
  source_revision: null
  distribution_artifact: null
  artifact_digest: null
artifacts:
  contract_tests:
    reference: tests/test_contract.py
    execution: NOT_RUN
  type_report:
    reference: type-review.sample.yml
    execution: NOT_RUN
  filtered_log:
    reference: filtered-log.sample.jsonl
    provenance: hand-authored-synthetic-lines
  release_guide:
    reference: release-guide-0.4.0-draft
    status: DRAFT
scope:
  transport: in-memory-mock-only
  live_service_verified: false
  install_build_ci_publish_performed: false
acceptance:
  static_design_review: POSSIBLE
  release_decision: HOLD
  reason: actual-evidence-and-distribution-artifact-not-available
```

Không dùng `artifact_digest: "abc123..."` như một giá trị trang trí. Hash chỉ có ý nghĩa khi gắn với đúng byte của hiện vật có thật. Mã nguồn cùng nhãn phiên bản nhưng nội dung khác cũng không được dùng chung một bộ báo cáo.

### 8.2. Trình tự người nghiệm thu đọc hồ sơ

1. **Xác nhận đối tượng:** phiên bản dự kiến, hợp đồng, phạm vi, tình trạng mô phỏng và dữ liệu tổng hợp phải thống nhất giữa các phần.
2. **Đi từ từng điều khoản đến ca test:** chọn C06, tìm các ca 404/301/429/503, kiểm tra cả lớp lỗi, mã trạng thái và số lần gọi fake.
3. **Kiểm tra biên kiểu:** theo dòng JSON đến `_parse_product`, rồi theo `Product` đến mã người dùng hợp lệ và mẫu sai. Không dừng ở annotation trên chữ ký hàm.
4. **Đọc log như người nhận:** còn phân biệt được invalid payload với timeout không? Có trường ngoài allowlist không? Có dùng dữ liệu tổng hợp từ đầu không?
5. **Đọc hướng dẫn không nhìn mã triển khai:** biết bắt lỗi nào trước, ai đóng client, có retry hay async không, và phiên bản nào đang được nói tới không?
6. **Tách thiếu bằng chứng khỏi lỗi thiết kế:** thiếu lần chạy cho kết luận “chưa đủ bằng chứng”; một test chấp nhận sai giá âm cho kết luận “không đạt điều khoản”. Cả hai đều không cho phép ký phát hành.

### 8.3. Điều kiện chấp thuận và lý do giữ lại

| Điều kiện | Tình trạng trong bài | Quyết định hợp lý |
|---|---|---|
| Hợp đồng có thể kiểm tra và dữ liệu thuộc quyền nhóm | Đã mô tả bằng tài liệu | Có thể tiếp tục rà soát thiết kế |
| Bằng chứng thực thi đúng ứng viên | Không có, mọi ca chưa chạy | Chưa thể xác nhận hành vi |
| Báo cáo kiểu quan sát được và kiểm tra phía người dùng | Chỉ có mẫu, chưa có chẩn đoán | Chưa thể xác nhận kiểu |
| Chính sách log và ví dụ không có dữ liệu thật | Có thiết kế và dòng mô phỏng | Không tương đương kiểm tra mọi nhánh |
| Hiện vật phân phối và marker kiểu trong hiện vật | Chưa tồn tại trong hồ sơ | Chưa thể bàn giao gói |
| Hướng dẫn phiên bản không hứa quá phạm vi | Có bản nháp | Chưa phải hướng dẫn cho một bản đã phát hành |

Kết luận cho đúng tình huống này: **HOLD đối với phát hành; có thể bàn giao bản nháp thiết kế để đọc và góp ý.** Không có yêu cầu nào trong bài cho phép lấp khoảng trống bằng cách chạy lệnh hoặc truy cập dịch vụ thật.

### 8.4. Phiếu quyết định và phân tích thiết kế của sản phẩm mẫu

| Mục của phiếu | Nội dung hoàn chỉnh cho ca P001 |
|---|---|
| Đối tượng | Nhãn dự kiến `training-catalog-sdk` `0.4.0`, hợp đồng `catalog-read-v1`; revision và hiện vật chưa có |
| Đầu ra hợp đồng | Có thiết kế request, model, ánh xạ lỗi và test minh họa; `execution: NOT_RUN`, các số đếm quan sát vẫn `null` |
| Đầu ra kiểu | Có phạm vi hợp lệ, mẫu sai và cấu hình đề xuất; chẩn đoán quan sát `null`, phân phối thông tin kiểu chưa xác minh |
| Đầu ra log | Có chính sách năm trường và các dòng soạn tay; `sample_only: true`, chưa xác minh mọi nhánh |
| Đầu ra hướng dẫn | Bản `DRAFT` nêu API đồng bộ, cách bắt lỗi và bên gọi đóng client; chưa có hướng dẫn cài gói đã xác minh |
| Kết luận | Có thể góp ý thiết kế bằng đọc tĩnh; **chưa đủ bằng chứng hành vi và hiện vật, HOLD phát hành** |
| Giới hạn hành động | Không chạy SDK/test/mypy, không build, cài đặt, CI, publish hoặc truy cập dịch vụ để hoàn thiện phiếu trong bài |

Ba điểm thiết kế quyết định chất lượng của ca mẫu:

1. **Tách dữ liệu kỳ vọng khỏi dữ liệu quan sát:** `Product` và chuỗi hiển thị mô tả hành vi dự định, còn các báo cáo giữ `NOT_RUN`/`null`. Cách này cho phép nhận xét thiết kế mà không tạo chứng cứ giả.
2. **Giữ ranh giới dữ liệu và kiểu:** `_parse_product` kiểm tra payload trước khi tạo model bất biến; mẫu người dùng ở mục 5 kiểm tra khả năng truyền kiểu qua import. Hai ranh giới khác nhau nên không lấy báo cáo mypy thay việc kiểm tra JSON.
3. **Tối giản log tại nguồn và liên kết hồ sơ:** log giữ phiên bản, outcome và request ID tổng hợp đã chuẩn hóa nhưng không giữ tên/giá/body. Manifest liên kết các đầu ra về một ứng viên mà không đính kèm dữ liệu ngoài allowlist hoặc tự điền hash chưa có.

**Nhánh biên để đối chiếu:** giữ HTTP 200 và P001 nhưng đổi riêng `price_minor` thành `true`. C04 loại bool, nên luồng kỳ vọng chuyển sang `InvalidResponse`, sự kiện `invalid_payload`, không tạo `Product` hay chuỗi giá. Nếu đồng thời header giả là `X-Request-ID: demo reference`, `_safe_request_id` đưa mã đó về `null`; lỗi dữ liệu vẫn phải được báo, không bị việc bỏ mã truy vết che đi. Phiếu vẫn là HOLD vì chưa chạy; thêm một nhánh được phân tích không biến nó thành bằng chứng thực thi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể khi rà soát tĩnh |
|---|---|---|
| Ghi “all tests passed” nhưng không có định danh ứng viên hoặc chỉ có ảnh mô phỏng | Lẫn thiết kế ca test với kết quả quan sát; không biết kết quả thuộc mã nào | Giữ `execution: NOT_RUN`, các số đếm và exit code là `null`; kết luận “chưa đủ bằng chứng”, liệt kê định danh còn thiếu |
| Dùng `except Exception: return None` | Nuốt khác biệt giữa 404, timeout và JSON sai; người dùng không biết cách phản ứng | Đối chiếu C05–C08: 404 → `ProductNotFound`, timeout → `SDKTimeout`, payload sai → `InvalidResponse`; tài liệu bắt lỗi cụ thể trước tổng quát |
| Chỉ kiểm tra giá trị trả về | Fake luôn trả dữ liệu đúng có thể che method/path sai, redirect hoặc retry thừa | Bổ sung khẳng định thiết kế về method, path, query/body, header và số lần gọi như mục 4.2; không nhận một `Product` đúng là đủ C01/C06/C07 |
| Dùng ép kiểu để che JSON chưa xác thực rồi coi đó là bằng chứng runtime | `cast` không kiểm tra dữ liệu; giá bool/âm hoặc ID lệch có thể lọt qua | Đối chiếu `_parse_product` và kiểm tra ID bằng ID yêu cầu; giữ ca biên C03–C05, tách kết luận kiểu tĩnh khỏi tính hợp lệ payload |
| Đính kèm log HTTP thô và cho rằng che một header là đủ | Body, URL hoặc lỗi gốc vẫn có thể chứa dữ liệu ngoài chính sách; bộ lọc từ khóa dễ bỏ sót | Chỉ soạn log tổng hợp với đúng năm trường C09, chuẩn hóa request ID; rà cả trường được giữ lẫn marker phải vắng mặt, không tạo log thô nhạy cảm |
| Đổi chữ ký API nhưng để nguyên ví dụ của bản trước | Hướng dẫn lệch ứng viên khiến người nhận dùng sai kiểu, thứ tự bắt lỗi hoặc quyền sở hữu client | Gắn ví dụ với `0.4.0`, mô tả trả `Product`, không retry và bên gọi đóng client; ghi “chưa đánh giá tương thích” nếu không có dữ liệu bản trước |
| Tuyên bố wheel có `py.typed` chỉ vì marker xuất hiện trong sơ đồ nguồn | Cây nguồn không chứng minh nội dung hiện vật; người dùng bên ngoài có thể mất kiểu import | Giữ `public_type_distribution_verified: false`, hiện vật và digest `null`; ghi điều kiện kiểm chứng còn thiếu thay vì tự xác nhận hoặc build trong bài |

## Bài thực hành

Chỉ viết bảng hoặc đoạn tài liệu để tự đối chiếu; không thực thi ví dụ, không tạo hồ sơ kết quả chạy và không kết nối mạng. Bốn bài dưới đây độc lập, mỗi bài dùng dữ kiện riêng được ghi trong đề.

1. **Cơ bản: truy vết một thao tác đọc.** Đầu vào: `get_product("P001")`, fake trả HTTP 200 `application/json` với `{"id":"P001","name":"Notebook demo","price_minor":1250,"currency":"USD"}`. Client do bên gọi truyền vào và đặt trong `with`; không có bằng chứng thực thi. Đầu ra: bảng ba dòng C01, C03, C10, mỗi dòng nêu khẳng định cần đọc ở mã/test, giá trị kỳ vọng và giới hạn chưa xác minh. Nêu ai đóng client và trạng thái báo cáo phù hợp.
2. **Biên payload: phân loại không ép kiểu.** Ba response độc lập đều là HTTP 200 `application/json`, ID yêu cầu P001. Mỗi response bắt đầu từ bản riêng của JSON tổng hợp `{"id":"P001","name":"Notebook demo","price_minor":1250,"currency":"USD"}` rồi chỉ thay đổi như sau: A đổi `price_minor` thành `true`; B bỏ `currency`; C thêm `display_hint: "demo-only"`. Đầu ra: bảng A/B/C ghi kết quả kỳ vọng (`Product` hay lớp lỗi), `outcome` log và C03–C05 liên quan; giải thích vì sao C khác A/B. Mọi kết quả đều phải ghi là kỳ vọng tĩnh.
3. **Biên log: sửa mẫu bằng chứng.** Đầu vào là dòng soạn tay `{"event":"catalog.get","outcome":"not_found","sdk_version":"0.4.0","status_code":404,"request_id":"demo reference","url":"https://catalog.example.invalid/v1/products/P001"}`; mọi giá trị đều tổng hợp. Đầu ra: một dòng JSON mẫu đúng C09, hai vi phạm và cách sửa, hai khẳng định “có”/“không” cần có trong thiết kế ca log, cùng nhãn nguồn gốc để người nhận không nhầm đó là log đã chạy. Không truy cập URL trong dữ kiện.
4. **Tổng hợp: quyết định hồ sơ bị lệch.** Đầu vào: ứng viên dự kiến `0.4.0`; test và log mẫu ghi `0.4.0`, đều chưa chạy; riêng báo cáo kiểu ghi nhãn `0.4.0-preview`, chẩn đoán `null`; hướng dẫn `DRAFT` hứa tự retry 503 hai lần và tự đóng client; source revision, hiện vật và digest đều `null`. Các nhãn chỉ là dữ kiện giả độc lập, không biểu thị lịch sử phát hành. Đầu ra: bảng rà soát bốn đầu ra (điểm đạt về thiết kế, sai lệch, chỉnh sửa tài liệu), một kết luận nghiệm thu và danh sách điều kiện bằng chứng còn thiếu. Không đổi `null` thành kết quả bịa và không đề xuất chạy công cụ để giải bài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bảng truy vết:** C01 → method GET, path `/v1/products/P001`, query/body rỗng, Accept JSON, X-SDK-Version `0.4.0`, đúng một lần gọi fake; xem `test_request_and_product`, chưa có kết quả chạy. C03 → media type đúng, ID khớp và `Product("P001", "Notebook demo", 1250, "USD")`; đọc `_parse_product` và phép so sánh ID, chưa xác nhận hành vi thực tế. C10 → SDK mượn client, `http.is_closed` kỳ vọng false trong `with` và true sau `with`; bên gọi đóng tài nguyên qua context manager, chưa có bằng chứng vòng đời từ lần chạy. Báo cáo giữ `NOT_RUN` vì cả ba hàng đều là suy luận từ mã.
2. **A:** kỳ vọng `InvalidResponse`, log `invalid_payload`, C04/C05 vì bool bị loại dù là lớp con của int. **B:** kỳ vọng `InvalidResponse`, log `invalid_payload`, C04/C05 vì thiếu trường bắt buộc currency. **C:** kỳ vọng `Product("P001", "Notebook demo", 1250, "USD")`, log `ok`, C03/C05 vì trường bổ sung được phép bỏ qua; model công khai không thêm `display_hint`. C chỉ bổ sung trường tùy chọn, không thay cấu trúc bắt buộc. Không ghi bất kỳ hàng nào là test đã đạt.
3. Dòng sửa mẫu là `{"event":"catalog.get","outcome":"not_found","sdk_version":"0.4.0","status_code":404,"request_id":null}`. Vi phạm thứ nhất là trường `url` ngoài allowlist, phải bỏ; thứ hai là request ID chứa khoảng trắng không khớp mẫu, phải chuẩn hóa thành `null`, không sửa thành mã mới bịa ra. Khẳng định “có”: đúng tập năm khóa, outcome `not_found`, status 404 và request ID null. Khẳng định “không”: không có URL hoặc chuỗi `demo reference` trong thông điệp lỗi/log. Gắn `sample_only: true`, `execution: NOT_RUN`, `provenance: hand-authored-synthetic-lines`, vì sửa mẫu soạn tay không tạo ra bằng chứng chạy.
4. **Test:** cùng nhãn ứng viên và có thiết kế hợp đồng, nhưng NOT_RUN nên chưa chứng minh hành vi; giữ nguyên trạng thái. **Kiểu:** có nêu nhãn/phạm vi nhưng nhãn preview không khớp `0.4.0`; đánh dấu không dùng làm bằng chứng cho ứng viên này, không chỉ sửa nhãn để làm báo cáo trông khớp. **Log:** cùng nhãn và có thể đọc chính sách mẫu, nhưng dòng tổng hợp không chứng minh mọi nhánh; giữ nguồn gốc mô phỏng. **Hướng dẫn:** có bản DRAFT nhưng hai cam kết mâu thuẫn C07/C10; sửa thành không retry tự động và bên gọi đóng client mượn. Kết luận là **HOLD, chưa đủ bằng chứng**, đồng thời ghi rõ sai lệch tài liệu phải sửa. Điều kiện còn thiếu gồm định danh mã bất biến, báo cáo thực tế đúng ứng viên/phạm vi/công cụ, kiểm chứng log theo nhánh và hiện vật/digest cùng thông tin kiểu phân phối; chỉ liệt kê chúng, không thực hiện trong bài.

</details>

## Câu hỏi tự kiểm tra

Không cần thực thi. Với hợp đồng và đoạn mã đã cho, hãy viết câu trả lời ngắn cho các tình huống sau trước khi đọc gợi ý.

1. Một phản hồi giả HTTP 200 có `price_minor: true`. Có được trả `Product` không? Điều khoản nào quyết định?
2. Bản tóm tắt ghi `execution: NOT_RUN`, `exit_code: null`, nhưng người soạn ghi kết luận “đạt kiểm thử”. Cần sửa dữ liệu hay sửa kết luận?
3. Một dòng log có thêm `url`, dù URL hiện chỉ chứa miền giả và không có query. Nó có đạt C09 không?
4. Mypy được cấu hình strict cho SDK nhưng mẫu `sdk.get_product(1001)` không báo lỗi vì import bị coi là `Any`. Có thể chấp nhận báo cáo không?
5. Hướng dẫn ghi SDK tự retry 503 hai lần và tự đóng client. So với hợp đồng hiện tại, hai câu đó sai ở đâu?
6. Chỉ sửa trường bổ sung `display_hint` trong fake có buộc thay đổi model công khai không? Nếu đổi `price_minor` thành chuỗi thì sao?
7. Hãy đề xuất thêm một ca đọc tĩnh cho mỗi khoảng trống ở mục 4.3, nêu đầu vào giả và khẳng định, không viết kết quả chạy tưởng tượng.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không; C04 loại bool khỏi giá nguyên hợp lệ, C05 yêu cầu `InvalidResponse`. `isinstance(True, int)` riêng lẻ không đủ.
2. Giữ `NOT_RUN` và `null`, sửa kết luận thành chưa đủ bằng chứng. Không tạo exit code 0 để làm hồ sơ có vẻ đầy đủ.
3. Không; C09 giới hạn đúng năm trường. Dữ liệu giả hiện tại không làm thay đổi chính sách trường được phép.
4. Không; cần ghi rõ mất thông tin kiểu tại ranh giới import. Kết quả sạch do `Any` không chứng minh public API giữ kiểu.
5. C07 không retry tự động; C10 để bên gọi đóng client mượn. Phải sửa hướng dẫn theo thiết kế hoặc thay hợp đồng và thiết kế đồng bộ trong một thay đổi khác, không sửa riêng câu chữ để che mâu thuẫn.
6. Trường bổ sung được bỏ qua theo C05. Đổi giá thành chuỗi vi phạm C04 dù chuỗi có thể đọc được bằng mắt như một con số.
7. Ví dụ: bỏ `Content-Type` nhưng giữ body JSON đúng phải gây `InvalidResponse`; lần lượt bỏ từng trường bắt buộc cũng phải gây lỗi; mỗi nhánh HTTP/lỗi request cần được kiểm tra log chỉ có allowlist và không chứa marker giả. Với timeout extension, khẳng định giá trị cấu hình request chỉ chứng minh cấu hình được truyền, không phải phép đo thời gian thực.

</details>

## Checklist nghiệm thu / rà soát

Đây là checklist đọc tĩnh của hồ sơ bài học, không phải xác nhận phát hành. Đánh dấu hoàn tất việc ghi nhận giới hạn không có nghĩa điều kiện phát hành đã đạt.

- [ ] Các phần cùng dùng nhãn dự kiến `0.4.0` và hợp đồng `catalog-read-v1`; sai lệch ứng viên được chỉ rõ, không hợp thức hóa bằng cách đổi nhãn báo cáo.
- [ ] Ma trận có C01–C10 và nối mỗi cam kết với khẳng định thiết kế; khoảng trống ở mục 4.3 còn được ghi nhận.
- [ ] Mọi ví dụ HTTP cố định `MockTransport`, dữ liệu tổng hợp trong bộ nhớ, không có nhánh mạng thật hoặc bước thực thi.
- [ ] Request kỳ vọng kiểm tra đủ method/path/query/body/header và số lần gọi, không chỉ giá trị `Product` trả về.
- [ ] Đã đối chiếu biên giá bool/âm, trường thiếu/thừa, media type/JSON sai và ID phản hồi không khớp với C03–C05.
- [ ] Hướng dẫn và ca minh họa phân biệt 404, lỗi HTTP khác, timeout và transport error; không hứa retry hoặc redirect tự động.
- [ ] Báo cáo kiểu tách phạm vi hợp lệ/mẫu sai; `Any` hoặc `cast` không bị coi là bằng chứng xác thực JSON hay kiểu import đúng.
- [ ] Log mẫu đúng tập năm trường, request ID sai về `null`, không chứa body/URL/marker ngoài allowlist; phạm vi chỉ là `catalog_sdk`.
- [ ] Client mượn do bên gọi đóng; ví dụ sử dụng không gọi SDK sau khi kết thúc `with`.
- [ ] Báo cáo/log soạn tay có nhãn mô phỏng, giữ `NOT_RUN` và các giá trị quan sát `null`; không có câu khẳng định test/kiểu đã đạt.
- [ ] Release guide giữ trạng thái DRAFT, nói rõ giới hạn async/retry và tương thích chưa xác minh; không dẫn cài một gói công khai trùng tên.
- [ ] Manifest giữ revision/hiện vật/digest chưa có là `null`, không xác nhận `py.typed` trong wheel; kết luận phát hành vẫn là HOLD.

## Tài liệu tham khảo

- [HTTPX: Transports](https://www.python-httpx.org/advanced/transports/) cho cơ chế tiêm transport và fake trong bộ nhớ.
- [HTTPX: Exceptions](https://www.python-httpx.org/exceptions/) cho cây ngoại lệ timeout, request và lỗi HTTP.
- [pytest: Parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html) cho tổ chức các ca dữ liệu.
- [pytest: Logging](https://docs.pytest.org/en/stable/how-to/logging.html) cho quan sát log bằng `caplog`.
- [mypy: Configuration file](https://mypy.readthedocs.io/en/stable/config_file.html) cho cấu hình và giới hạn của `strict`.
- [Python typing: Distributing type information](https://typing.python.org/en/latest/spec/distributing.html) cho package có kiểu và marker `py.typed`.
- [PyPA: Writing pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) cho metadata môi trường và phụ thuộc.

Các tài liệu này giải thích cơ chế công cụ; chúng không xác nhận ứng viên 0.4.0 đã được kiểm thử hay phát hành. Giá trị của bộ hồ sơ là khả năng nối mỗi cam kết với bằng chứng đúng phạm vi, và nói rõ điều gì vẫn chưa biết.
