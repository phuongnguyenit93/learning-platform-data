# Xác định hợp đồng của SDK HTTP tái sử dụng với API có kiểu, lỗi công khai và bộ ví dụ chạy được

> **Trọng tâm bài học:** Thiết kế hợp đồng SDK bằng kiểu trả về, lớp lỗi công khai và số request mà ứng dụng có thể dựa vào, thay vì để chi tiết HTTP quyết định giao diện sử dụng. **Nguyên tắc cốt lõi:** Kiểm tra dữ liệu tại ranh giới, giữ nguyên quyền quyết định phân trang và xử lý lại cho ứng dụng, đồng thời tách transport khỏi mô hình nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Viết đặc tả đầu vào, đầu ra, phân trang và lỗi trước khi chọn thư viện HTTP.
- Tách mô hình công khai khỏi JSON và khỏi đối tượng response của thư viện truyền tải.
- Dùng kiểu tĩnh để hỗ trợ người gọi, đồng thời kiểm tra dữ liệu ở ranh giới lúc chạy.
- Cung cấp ví dụ tự chứa cho đường thành công, lỗi HTTP, lỗi dữ liệu và lỗi truyền tải, không cần dịch vụ bên ngoài.
- Nhận diện thay đổi nào làm hỏng ứng dụng đang dùng SDK.

Một SDK HTTP tái sử dụng cần cho ứng dụng gọi một thao tác có nghĩa, nhận dữ liệu có kiểu và xử lý lỗi ổn định mà không phụ thuộc vào thư viện truyền HTTP bên dưới. Bài này thiết kế một lát cắt hoàn chỉnh của SDK danh mục sản phẩm: đọc một sản phẩm và đọc một trang sản phẩm.

Bối cảnh duy nhất là **Catalog Nội Bộ**, dịch vụ hư cấu thuộc quyền quản lý của nhóm phát triển. Mọi phản hồi đều là dữ liệu tạo trong bộ nhớ. Không có địa chỉ máy chủ, thông tin đăng nhập, kết nối mạng hay adapter HTTP thật trong ví dụ. Các đường dẫn tương đối chỉ mô tả hợp đồng và được ghi nhận bởi fake transport.

## 1. Bối cảnh và ranh giới dự án

SDK là một thư viện Python thông thường, không gắn với framework. Công cụ dòng lệnh có thể hiển thị `Product`; dịch vụ web có thể chuyển `ProductNotFound` thành thông báo của chính ứng dụng; tác vụ nền có thể ghi nhận `RateLimited` để quyết định xử lý sau. SDK không in thông báo cho người dùng, không thoát tiến trình, không quyết định mã trạng thái của web server và không tự lập lịch tác vụ.

**Phạm vi phiên bản đầu:** Python 3.11 trở lên, API đồng bộ, hai thao tác đọc, phân trang tường minh, mỗi thao tác gửi đúng một request khi đầu vào hợp lệ và client còn mở. Không có ghi dữ liệu, tự retry, tự chuyển hướng, cache, tự lấy hết các trang, xác thực hay cam kết an toàn đa luồng. Không thêm một client bất đồng bộ chỉ bằng cách đổi tên hàm; đó là thiết kế riêng về vòng đời và giao thức transport.

## 2. Đặc tả dịch vụ hư cấu trước khi viết SDK

Các quy tắc trong phần này là quyết định của dự án Catalog Nội Bộ, không phải quy định chung cho mọi HTTP API.

### 2.1. Thao tác và hình dạng dữ liệu

| Thao tác Python | Request tương đối | Thành công | Kết quả công khai |
|---|---|---|---|
| `get_product(product_id)` | `GET /catalog/v1/products/{product_id}` | Chỉ HTTP 200 | `Product` |
| `list_products(page_size=20, cursor=None)` | `GET /catalog/v1/products`, query tách riêng | Chỉ HTTP 200 | `ProductPage` |

Một sản phẩm trên wire:

```json
{"id": "p-001", "name": "Sổ giấy", "price_vnd": 39000}
```

Một trang trên wire:

```json
{
  "items": [{"id": "p-001", "name": "Sổ giấy", "price_vnd": 39000}],
  "next_cursor": "c2"
}
```

Quy tắc dữ liệu:

- `id` khớp `[a-z0-9][a-z0-9_-]{0,63}`. ID là chuỗi, không ép thành số. Kết quả của thao tác đọc một sản phẩm phải có đúng ID đã yêu cầu.
- `name` là chuỗi dài từ 1 đến 120 ký tự Python, không được chỉ chứa khoảng trắng. SDK giữ nguyên tên hợp lệ, không tự dịch hoặc chuẩn hóa.
- `price_vnd` là số nguyên từ 0 đến `1_000_000_000_000`, đơn vị đồng Việt Nam. Không dùng số thực. Giá trị JSON `true` không được coi là giá 1.
- `items` là mảng bắt buộc, có nhiều nhất `page_size` phần tử; có thể rỗng. `next_cursor` là trường bắt buộc, nhận `null` hoặc token khớp `[A-Za-z0-9_-]{1,128}`.
- `next_cursor = null` kết thúc phân trang. Không suy ra kết thúc từ độ dài trang. Trang rỗng vẫn có thể có cursor tiếp theo.
- Cursor là token mờ: người gọi chuyển nguyên giá trị sang lần gọi kế tiếp, không giải mã, tăng số hoặc dựng cursor mới. Cú pháp token ở trên là giới hạn riêng của dịch vụ hư cấu.
- Trường JSON chưa biết được bỏ qua; trường bắt buộc bị thiếu hoặc sai kiểu làm toàn bộ kết quả thất bại. Không trả danh sách đã lọc bỏ các phần tử lỗi.
- Phản hồi thành công phải có media type `application/json`, chấp nhận tham số như `charset=utf-8`; nội dung được đọc bằng UTF-8. Giới hạn body mà bộ giải mã nhận là 65.536 byte.

Không trả `dict[str, object]` cho ứng dụng rồi yêu cầu từng nơi tự nhớ tên khóa. JSON thuộc biên giao tiếp; `Product` và `ProductPage` thuộc hợp đồng Python.

### 2.2. Lựa chọn về phân trang

SDK trả một trang mỗi lần. `ProductPage.items` là `tuple[Product, ...]`, còn `next_cursor` là `str | None`. Điều này cho phép người gọi kiểm soát số request và thời gian làm việc.

Một hàm tự lấy mọi trang sẽ phải quy định thêm giới hạn trang, cursor lặp, hủy tác vụ và lỗi giữa chừng. Chưa có những cam kết đó thì không âm thầm thêm vòng lặp. Cursor không mang cam kết snapshot: dữ liệu của dịch vụ có thể thay đổi giữa hai trang; hợp đồng hiện tại không hứa không trùng lặp hoặc không bỏ sót qua nhiều request.

## 3. Hợp đồng Python công khai

### 3.1. Những gì người gọi được dựa vào

| Thành phần | Cam kết của phiên bản đầu |
|---|---|
| `CatalogClient(transport, *, timeout_s=5.0)` | Khởi tạo không gửi request; timeout trong khoảng `(0, 60]` giây |
| `get_product(product_id: str) -> Product` | Đầu vào đúng cú pháp, trả một sản phẩm đúng ID hoặc ném lỗi |
| `list_products(*, page_size: int = 20, cursor: str \| None = None) -> ProductPage` | `page_size` từ 1 đến 100, không nhận `bool`; cursor hợp lệ hoặc `None` |
| `Product` | Các trường chỉ đọc theo cách dùng thông thường: `id`, `name`, `price_vnd` |
| `ProductPage` | `items` dạng tuple và `next_cursor`; không có I/O khi đọc thuộc tính |
| `close()` | Lặp lại được; chỉ đóng trạng thái client, không đóng transport được truyền vào |
| Context manager | Thoát `with` gọi `close()`, không nuốt ngoại lệ |

Kiểm tra client đã đóng được thực hiện trước kiểm tra tham số. Đầu vào không hợp lệ không gọi transport. Sau khi đóng, thao tác đọc ném `ClientClosedError`. SDK mượn transport; bên tạo transport sở hữu vòng đời và tài nguyên của nó. Với fake trong bài không có socket hay file cần giải phóng.

Các dataclass dùng `frozen=True`, kết hợp trường scalar và tuple để giảm sửa đổi vô tình. Đây không phải cơ chế bảo mật hoặc khẳng định bất biến tuyệt đối của mọi đối tượng Python. Cơ chế frozen được mô tả trong [tài liệu dataclasses](https://docs.python.org/3.11/library/dataclasses.html#frozen-instances).

Type hint giúp IDE và công cụ kiểm tra tĩnh nhưng Python không tự thực thi annotation. Vì vậy SDK vẫn kiểm tra `page_size`, cursor và JSON. `Protocol` mô tả giao diện cấu trúc cho transport, không chứng minh adapter thực sự tuân thủ deadline hay hành vi truyền tải. Xem [typing và Protocol](https://docs.python.org/3.11/library/typing.html#typing.Protocol).

### 3.2. Mô hình lỗi công khai

```text
CatalogError
├── InputError
├── ClientClosedError
├── TransportError
│   └── CatalogTimeout
├── ResponseContractError
└── ApiError
    ├── Unauthorized
    ├── Forbidden
    ├── ProductNotFound
    ├── RateLimited
    └── ServiceError
```

| Tình huống | Lỗi người gọi nhận | Dữ kiện đáng dựa vào |
|---|---|---|
| Tham số hoặc cấu hình không hợp lệ | `InputError` | Không có request nào cho thao tác đó |
| Client đã đóng | `ClientClosedError` | Không có request mới |
| Transport không nhận được response | `TransportError` | Không có HTTP status |
| Transport hết thời gian | `CatalogTimeout` | Là một `TransportError`, không phải HTTP 504 |
| HTTP 401 / 403 / 404 / 429 | Lần lượt `Unauthorized` / `Forbidden` / `ProductNotFound` / `RateLimited` | Là các `ApiError` có `status` |
| HTTP 500–599 | `ServiceError` | Vẫn giữ status cụ thể |
| HTTP 400–499 còn lại | `ApiError` | Không đánh mất status chưa có lớp chuyên biệt |
| HTTP không thuộc hai nhóm lỗi nhưng khác 200 | `ResponseContractError` | Không tự nhận mọi 2xx là hợp lệ; không tự theo 3xx |
| HTTP 200 nhưng JSON hoặc schema sai | `ResponseContractError` | Không trả mô hình nửa hợp lệ |

Ý nghĩa các mã HTTP có cơ sở từ [RFC 9110, phần status codes](https://www.rfc-editor.org/rfc/rfc9110.html#name-status-codes); ánh xạ sang lớp Python ở trên là lựa chọn của SDK. Mã 429 biểu thị giới hạn tần suất theo [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4), không phải chỉ dẫn để tự gửi thêm request.

Mọi `ApiError` có bốn thuộc tính ổn định:

- `status: int`: mã HTTP đã nhận.
- `code: str | None`: mã máy đọc được, lấy từ `{"error": {"code": "..."}}` nếu body hợp lệ.
- `request_id: str | None`: định danh đối chiếu từ header `X-Request-ID` nếu đúng định dạng.
- `retry_after_s: int | None`: gợi ý thời gian, chỉ đọc cho 429 hoặc 503 trong ví dụ này.

`str(error)` dành cho chẩn đoán, không phải API để so sánh. Không phân nhánh bằng chuỗi thông báo, không yêu cầu ứng dụng bắt lỗi của một thư viện HTTP cụ thể. Lỗi lập trình của adapter như sai kiểu trả về hoặc hết kịch bản fake không được che giấu bằng `except Exception`.

### 3.3. HTTP lỗi có body hỏng vẫn là HTTP lỗi

Phân loại theo HTTP status trước, sau đó chỉ cố đọc metadata lỗi. HTTP 503 chứa HTML vẫn phải thành `ServiceError(status=503, code=None, ...)`, không biến thành lỗi giải mã JSON làm mất nguyên nhân chính.

SDK không đưa raw body, toàn bộ header hoặc thông báo do server gửi vào ngoại lệ. Ví dụ chỉ giữ token gồm chữ ASCII, số, dấu chấm, gạch dưới hoặc gạch nối, dài tối đa 64 ký tự cho `code` và `request_id`. Việc này giảm dữ liệu ngoài dự kiến trong log, nhưng không thay thế chính sách kiểm soát log của ứng dụng.

`Retry-After` theo HTTP có thể là số giây hoặc ngày giờ HTTP. Bản minh họa **chỉ nhận dạng số giây từ 1 đến 9 chữ số, kể cả giá trị 0**, sau khi bỏ khoảng trắng đầu/cuối; dạng ngày giờ hoặc dữ liệu khác trả `None`. Đây là giới hạn đã công bố, không phải hỗ trợ đầy đủ header. `None` không có nghĩa được retry ngay. Cú pháp chuẩn nằm trong [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).


### Luồng quyết định của một thao tác đọc

```mermaid
flowchart TD
    A["Ứng dụng gọi phương thức đọc"] --> B{"Client còn mở?"}
    B -->|Không| C["ClientClosedError; không có request"]
    B -->|Có| D{"Đầu vào hợp lệ?"}
    D -->|Không| E["InputError; không có request"]
    D -->|Có| F["Tạo Request; gọi fake transport đúng một lần"]
    F -->|Lỗi truyền tải| G["TransportError hoặc CatalogTimeout"]
    F -->|Có Response| H{"Status thuộc 400–599?"}
    H -->|Có| I["Ánh xạ ApiError; metadata chỉ đọc khi hợp lệ"]
    H -->|Không| J{"Status bằng 200?"}
    J -->|Không| K["ResponseContractError"]
    J -->|Có| L{"JSON và mô hình hợp lệ?"}
    L -->|Không| K
    L -->|Có| M["Trả Product hoặc ProductPage"]
```

Sơ đồ giả định fake tuân thủ kiểu `Response` của hợp đồng. Nhánh có response phân loại status trước khi đọc metadata hoặc dữ liệu; không có cạnh quay lại gửi request, vì phiên bản này không tự retry và không tự lấy trang kế tiếp.

## 4. Sản phẩm mẫu: Cài đặt tham chiếu tự chứa

Bộ ví dụ gồm hai file minh họa: `catalog_sdk.py` và `demo_catalog.py`, đặt cùng thư mục khi người học tự thử. Chỉ dùng thư viện chuẩn Python 3.11 trở lên. Không cần cài phụ thuộc, biến môi trường, máy chủ hay mạng. Mã dưới đây được cung cấp để đọc và chạy độc lập trong môi trường học tập; không có tuyên bố đã thực thi mã hoặc kiểm thử trong quá trình soạn bài.


**Kịch bản đầu-cuối:** Một ứng dụng nội bộ cần đọc `p-001`, sau đó chủ động đọc hai trang, mỗi trang một sản phẩm. Đầu vào fake là sản phẩm `p-001` tên “Sổ giấy”, giá 39.000 đồng và `p-002` tên “Bút chì”, giá 12.000 đồng; trang đầu có cursor `c2`, trang sau kết thúc bằng `None`. Client dùng `timeout_s=2.0`; không có dữ liệu nào lấy từ mạng.

| Bước trong kịch bản | Kết quả hợp đồng cần có |
|---|---|
| Khởi tạo và vào context manager | Chưa có request; client mượn fake transport |
| Đọc `p-001` | Một `Product`, giá nguyên `39000`, ID khớp yêu cầu |
| Gọi hai lần `list_products(page_size=1)` với cursor tương ứng | Hai `ProductPage`, lần lượt chứa `p-001` và `p-002`; tổng cộng ba request kể cả lần đọc đơn |
| Thoát context rồi đọc lại | `ClientClosedError`; tổng số request vẫn là ba |
| Kịch bản lỗi độc lập: fake trả 503 với HTML | `ServiceError(status=503)`, không làm mất HTTP status vì body không phải JSON |

Hai file dưới đây là sản phẩm mẫu đầy đủ của kịch bản, gồm mô hình, lỗi, client, fake và đầu ra dự kiến. Ba quyết định thiết kế cần đối chiếu khi đọc mã:

1. **Mô hình công khai không chứa response:** Ứng dụng dùng thuộc tính của `Product` và tuple trong `ProductPage`, nên thay transport không làm đổi cách đọc dữ liệu nghiệp vụ.
2. **Mỗi thao tác đọc chỉ tạo một request:** Cursor được truyền tường minh và timeout được ghi trên `Request`; ứng dụng kiểm soát chi phí phân trang thay vì bị một helper tự lấy hết dữ liệu.
3. **Phân loại lỗi trước, metadata sau:** Nhánh 503 vẫn là lỗi dịch vụ dù body hỏng; nhánh 200 có giá boolean lại là lỗi hợp đồng dữ liệu. Hai tình huống không bị gộp thành một lỗi giải mã chung.

Nhánh biên sau khi đóng và nhánh ngoại lệ 503 được diễn đạt ngay trong bộ demo; các kịch bản lỗi dùng fake riêng, không cộng thêm vào ba request của luồng thành công.

### 4.1. File `catalog_sdk.py`

`Request`, `Response`, `Transport` là điểm mở rộng có chủ đích. Request chỉ chứa method, đường dẫn tương đối, query, header và ngân sách timeout; nó không chứa URL tùy ý. Adapter tuân thủ phải trả một response cuối cùng, không tự retry hoặc theo chuyển hướng, giới hạn body trước khi tích lũy quá 65.536 byte và chuyển lỗi truyền tải thành `TransportError` hoặc `CatalogTimeout` với thông báo an toàn. Phần kiểm tra kích thước ở bộ giải mã là lớp bảo vệ bổ sung, không thay thế giới hạn đọc tại adapter.

Trong bài chỉ hiện thực adapter fake. Không có cam kết deadline thực tế từ fake: nó chỉ nhận và ghi lại `timeout_s`. Nếu bổ sung adapter thật trong dự án khác, phải định nghĩa rõ timeout tổng, thời gian chờ kết nối và thời gian đọc, không đổi nghĩa tham số hiện có mà không thông báo.

```python
# catalog_sdk.py
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from types import TracebackType
from typing import Literal, NoReturn, Protocol, cast

__all__ = [
    "Product", "ProductPage", "Request", "Response", "Transport",
    "CatalogClient", "CatalogError", "InputError", "ClientClosedError",
    "TransportError", "CatalogTimeout", "ResponseContractError", "ApiError",
    "Unauthorized", "Forbidden", "ProductNotFound", "RateLimited", "ServiceError",
]

_MAX_BODY = 65_536
_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_CURSOR = re.compile(r"[A-Za-z0-9_-]{1,128}")
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


@dataclass(frozen=True, slots=True, kw_only=True)
class Product:
    id: str
    name: str
    price_vnd: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ProductPage:
    items: tuple[Product, ...]
    next_cursor: str | None


class CatalogError(Exception):
    """Base class for expected SDK failures."""


class InputError(CatalogError):
    pass


class ClientClosedError(CatalogError):
    pass


class TransportError(CatalogError):
    """A conforming transport could not return an HTTP response."""


class CatalogTimeout(TransportError):
    pass


class ResponseContractError(CatalogError):
    pass


class ApiError(CatalogError):
    def __init__(
        self,
        *,
        status: int,
        code: str | None,
        request_id: str | None,
        retry_after_s: int | None,
    ) -> None:
        super().__init__(f"Catalog API returned HTTP {status}")
        self.status: int = status
        self.code: str | None = code
        self.request_id: str | None = request_id
        self.retry_after_s: int | None = retry_after_s


class Unauthorized(ApiError):
    pass


class Forbidden(ApiError):
    pass


class ProductNotFound(ApiError):
    pass


class RateLimited(ApiError):
    pass


class ServiceError(ApiError):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class Request:
    method: Literal["GET"]
    path: str
    query: tuple[tuple[str, str], ...]
    headers: tuple[tuple[str, str], ...]
    timeout_s: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Response:
    status: int
    headers: tuple[tuple[str, str], ...]
    body: bytes


class Transport(Protocol):
    def send(self, request: Request) -> Response:
        """Return one response or raise a public TransportError subtype."""
        ...


def _header(response: Response, name: str) -> str:
    # These metadata headers are single-valued in this contract.
    values = [v for k, v in response.headers if k.lower() == name.lower()]
    return values[0] if len(values) == 1 else ""


def _reject_constant(value: str) -> NoReturn:
    raise ValueError("Non-standard JSON constant")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _object_body(response: Response) -> dict[str, object] | None:
    media_type = _header(response, "Content-Type").split(";", 1)[0].strip().lower()
    if media_type != "application/json" or len(response.body) > _MAX_BODY:
        return None
    try:
        value: object = json.loads(
            response.body.decode("utf-8"),
            parse_constant=_reject_constant,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, RecursionError):
        # Includes JSONDecodeError and UnicodeDecodeError. Do not retain body.
        return None
    if not isinstance(value, dict):
        return None
    return cast(dict[str, object], value)


def _safe_token(value: object) -> str | None:
    if isinstance(value, str) and _TOKEN.fullmatch(value):
        return value
    return None


def _retry_after(response: Response) -> int | None:
    raw = _header(response, "Retry-After").strip()
    if re.fullmatch(r"[0-9]{1,9}", raw):
        return int(raw)
    return None


def _api_error(response: Response) -> ApiError:
    payload = _object_body(response)
    error = payload.get("error") if payload is not None else None
    code = _safe_token(error.get("code")) if isinstance(error, dict) else None
    request_id = _safe_token(_header(response, "X-Request-ID"))
    retry_after_s = (
        _retry_after(response) if response.status in (429, 503) else None
    )
    error_class: type[ApiError]
    if response.status == 401:
        error_class = Unauthorized
    elif response.status == 403:
        error_class = Forbidden
    elif response.status == 404:
        error_class = ProductNotFound
    elif response.status == 429:
        error_class = RateLimited
    elif response.status >= 500:
        error_class = ServiceError
    else:
        error_class = ApiError
    return error_class(
        status=response.status,
        code=code,
        request_id=request_id,
        retry_after_s=retry_after_s,
    )


def _parse_product(value: object) -> Product:
    if not isinstance(value, dict):
        raise ResponseContractError("Product must be an object")
    data = cast(dict[str, object], value)
    product_id = data.get("id")
    name = data.get("name")
    price = data.get("price_vnd")
    if not isinstance(product_id, str) or not _ID.fullmatch(product_id):
        raise ResponseContractError("Invalid product id")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ResponseContractError("Invalid product name")
    if type(price) is not int or not 0 <= price <= 1_000_000_000_000:
        raise ResponseContractError("Invalid product price_vnd")
    return Product(id=product_id, name=name, price_vnd=price)


class CatalogClient:
    def __init__(self, transport: Transport, *, timeout_s: float = 5.0) -> None:
        if type(timeout_s) not in (int, float) or not 0 < timeout_s <= 60:
            raise InputError("timeout_s must be a number in (0, 60]")
        self._transport = transport
        self._timeout_s = float(timeout_s)
        self._closed = False

    def _ensure_open(self) -> None:
        if self._closed:
            raise ClientClosedError("CatalogClient is closed")

    def _get_json(
        self, path: str, query: tuple[tuple[str, str], ...]
    ) -> dict[str, object]:
        response = self._transport.send(Request(
            method="GET",
            path=path,
            query=query,
            headers=(("Accept", "application/json"),),
            timeout_s=self._timeout_s,
        ))
        if type(response.status) is not int or not 100 <= response.status <= 599:
            raise ResponseContractError("Invalid HTTP status from transport")
        if 400 <= response.status <= 599:
            raise _api_error(response)
        if response.status != 200:
            raise ResponseContractError("Expected HTTP 200")
        payload = _object_body(response)
        if payload is None:
            raise ResponseContractError("Expected a bounded UTF-8 JSON object")
        return payload

    def get_product(self, product_id: str) -> Product:
        self._ensure_open()
        if not isinstance(product_id, str) or not _ID.fullmatch(product_id):
            raise InputError("Invalid product_id")
        payload = self._get_json(f"/catalog/v1/products/{product_id}", ())
        product = _parse_product(payload)
        if product.id != product_id:
            raise ResponseContractError("Product id does not match request")
        return product

    def list_products(
        self, *, page_size: int = 20, cursor: str | None = None
    ) -> ProductPage:
        self._ensure_open()
        if type(page_size) is not int or not 1 <= page_size <= 100:
            raise InputError("page_size must be an integer from 1 to 100")
        if cursor is not None and (
            not isinstance(cursor, str) or not _CURSOR.fullmatch(cursor)
        ):
            raise InputError("Invalid cursor")
        query: tuple[tuple[str, str], ...] = (("page_size", str(page_size)),)
        if cursor is not None:
            query += (("cursor", cursor),)
        payload = self._get_json("/catalog/v1/products", query)
        items = payload.get("items")
        if not isinstance(items, list) or len(items) > page_size:
            raise ResponseContractError("Invalid page items")
        if "next_cursor" not in payload:
            raise ResponseContractError("Missing next_cursor")
        next_cursor = payload["next_cursor"]
        if next_cursor is not None and (
            not isinstance(next_cursor, str) or not _CURSOR.fullmatch(next_cursor)
        ):
            raise ResponseContractError("Invalid next_cursor")
        return ProductPage(
            items=tuple(_parse_product(item) for item in items),
            next_cursor=next_cursor,
        )

    def close(self) -> None:
        # The injected transport is borrowed, not owned.
        self._closed = True

    def __enter__(self) -> CatalogClient:
        self._ensure_open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
```

Các chi tiết cần đọc kỹ:

1. Các hàm bắt đầu bằng `_` là nội bộ. Người gọi không được dựa vào chúng; danh sách `__all__` diễn đạt bề mặt công khai dự kiến, không phải cơ chế ngăn truy cập.
2. `cast` chỉ hỗ trợ công cụ kiểu sau kiểm tra cấu trúc; nó không tự xác thực JSON. Việc kiểm tra từng trường diễn ra trong `_parse_product` và `list_products`.
3. So sánh `type(price) is int` và `type(page_size) is int` cố ý loại `bool`. Không dùng `int(value)` để biến lỗi hợp đồng thành dữ liệu có vẻ hợp lệ.
4. JSON bị lỗi cú pháp, trùng khóa, có hằng `NaN`/`Infinity`, sai UTF-8, quá sâu đối với bộ giải mã hoặc không có object ở gốc đều không được chấp nhận làm payload. Khóa chưa biết trong object hợp lệ vẫn được bỏ qua.
5. Header được tra không phân biệt hoa thường. Header metadata đơn trị xuất hiện nhiều lần được coi như không sử dụng được. Với `Content-Type`, điều đó làm phản hồi thành công không đạt hợp đồng; với metadata lỗi, thuộc tính tương ứng là `None`.
6. `_object_body` trả `None` sau khi lỗi giải mã được xử lý, rồi tầng gọi mới tạo ngoại lệ SDK. Không gắn nguyên ngoại lệ giải mã chứa tài liệu nguồn vào API lỗi công khai.

Thư viện `json` có các điểm mở rộng để xử lý object và hằng số; đồng thời khuyến nghị giới hạn dữ liệu đầu vào. Ví dụ sử dụng các điểm mở rộng đó để đặt chính sách riêng, không coi việc `json.loads` trả về thành công là đủ xác nhận schema. Xem [tài liệu JSON của Python](https://docs.python.org/3.11/library/json.html).

### 4.2. File `demo_catalog.py`

Fake dưới đây tiêu thụ một kịch bản hữu hạn gồm response hoặc lỗi truyền tải. Nó không tạo socket, không gửi HTTP, không ngủ và không truy cập dữ liệu ngoài tiến trình. `AssertionError` khi hết kịch bản chỉ ra lỗi của ví dụ hoặc của người viết fake, không phải lỗi dịch vụ cần che đi.

```python
# demo_catalog.py
from __future__ import annotations

import json
from collections.abc import Sequence

from catalog_sdk import (
    ApiError, CatalogClient, CatalogError, CatalogTimeout, ClientClosedError,
    InputError, ProductNotFound, RateLimited, Request, Response,
    ResponseContractError, ServiceError, TransportError,
)


class FakeTransport:
    def __init__(self, script: Sequence[Response | TransportError]) -> None:
        self._script = list(script)
        self.requests: list[Request] = []

    def send(self, request: Request) -> Response:
        self.requests.append(request)
        if not self._script:
            raise AssertionError("Fake script exhausted")
        outcome = self._script.pop(0)
        if isinstance(outcome, TransportError):
            raise outcome
        return outcome


def json_response(
    status: int,
    payload: object,
    extra_headers: tuple[tuple[str, str], ...] = (),
) -> Response:
    return Response(
        status=status,
        headers=(("Content-Type", "application/json; charset=utf-8"),)
        + extra_headers,
        body=json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8"),
    )


def demo_success() -> None:
    first_product = {"id": "p-001", "name": "Sổ giấy", "price_vnd": 39000}
    second_product = {"id": "p-002", "name": "Bút chì", "price_vnd": 12000}
    fake = FakeTransport([
        json_response(200, first_product),
        json_response(200, {"items": [first_product], "next_cursor": "c2"}),
        json_response(200, {"items": [second_product], "next_cursor": None}),
    ])
    with CatalogClient(fake, timeout_s=2.0) as sdk:
        product = sdk.get_product("p-001")
        page1 = sdk.list_products(page_size=1)
        page2 = sdk.list_products(page_size=1, cursor=page1.next_cursor)
        print("get:", product.id, product.price_vnd)
        print("page-1:", [p.id for p in page1.items], page1.next_cursor)
        print("page-2:", [p.id for p in page2.items], page2.next_cursor)
    assert len(fake.requests) == 3
    assert fake.requests[0] == Request(
        method="GET", path="/catalog/v1/products/p-001", query=(),
        headers=(("Accept", "application/json"),), timeout_s=2.0,
    )
    assert fake.requests[2].query == (("page_size", "1"), ("cursor", "c2"))
    print("requests:", len(fake.requests))
    try:
        sdk.get_product("p-001")
    except ClientClosedError as error:
        print("closed:", type(error).__name__)
    else:
        raise AssertionError("Expected closed-client error")
    assert len(fake.requests) == 3


def demo_failures() -> None:
    cases: list[tuple[str, Response | TransportError, type[CatalogError]]] = [
        ("missing", json_response(
            404, {"error": {"code": "PRODUCT_MISSING"}},
            (("X-Request-ID", "req-404"),),
        ), ProductNotFound),
        ("limited", json_response(
            429, {"error": {"code": "RATE_LIMITED"}},
            (("x-request-id", "req-429"), ("Retry-After", "3")),
        ), RateLimited),
        ("unavailable", Response(
            status=503,
            headers=(("Content-Type", "text/html"), ("X-Request-ID", "req-503")),
            body=b"<html>Fictional maintenance page</html>",
        ), ServiceError),
        ("invalid-json", Response(
            status=200, headers=(("Content-Type", "application/json"),),
            body=b'{"id":',
        ), ResponseContractError),
        ("invalid-price", json_response(
            200, {"id": "p-001", "name": "Sổ giấy", "price_vnd": True},
        ), ResponseContractError),
        ("timeout", CatalogTimeout("Fake deadline exceeded"), CatalogTimeout),
    ]
    for label, outcome, expected_error in cases:
        fake = FakeTransport([outcome])
        with CatalogClient(fake) as sdk:
            try:
                sdk.get_product("p-001")
            except CatalogError as error:
                assert type(error) is expected_error
                if isinstance(error, ApiError):
                    print(label + ":", type(error).__name__, error.status,
                          error.code, error.request_id, error.retry_after_s)
                else:
                    print(label + ":", type(error).__name__)
            else:
                raise AssertionError("Expected an SDK error")
        assert len(fake.requests) == 1


def demo_input() -> None:
    fake = FakeTransport([])
    with CatalogClient(fake) as sdk:
        try:
            sdk.list_products(page_size=0)
        except InputError as error:
            print("input:", type(error).__name__, len(fake.requests))
        else:
            raise AssertionError("Expected input error")
    assert fake.requests == []


if __name__ == "__main__":
    demo_success()
    demo_failures()
    demo_input()
```

Người học có thể chạy file `demo_catalog.py` bằng Python sau khi lưu đủ hai file. Đây chỉ là hướng dẫn sử dụng bộ ví dụ, không yêu cầu thử với dịch vụ thật. Những `assert` là các điểm đối chiếu tại chỗ, không dùng để xác thực dữ liệu sản xuất của SDK; phần kiểm tra dữ liệu trong SDK dùng ngoại lệ tường minh.

Đầu ra **dự kiến theo kịch bản**, không phải bản ghi một lần chạy đã thực hiện:

```text
get: p-001 39000
page-1: ['p-001'] c2
page-2: ['p-002'] None
requests: 3
closed: ClientClosedError
missing: ProductNotFound 404 PRODUCT_MISSING req-404 None
limited: RateLimited 429 RATE_LIMITED req-429 3
unavailable: ServiceError 503 None req-503 None
invalid-json: ResponseContractError
invalid-price: ResponseContractError
timeout: CatalogTimeout
input: InputError 0
```

## 5. Diễn giải các luồng quan trọng

### Thành công không làm lộ transport

`get_product` kiểm tra đầu vào, tạo `Request`, nhận `Response`, xác nhận status, giải mã JSON và kiểm tra mô hình. Người gọi chỉ nhận `Product`. Thay fake bằng một adapter khác tuân thủ cùng hợp đồng không được làm kiểu trả về đổi thành đối tượng response của adapter đó.

Trong ví dụ, việc đối chiếu toàn bộ request đầu tiên kiểm tra method, path, query, header và timeout. Kiểm tra query ở request thứ ba xác nhận cursor được chuyển nguyên vẹn. Chỉ kiểm tra tên sản phẩm ở cuối chưa đủ phát hiện SDK gửi sai tham số.

### Lỗi server và lỗi schema dẫn tới hành động khác nhau

- `ProductNotFound`: ứng dụng có thể thông báo không còn sản phẩm, không lặp yêu cầu để đoán ID khác.
- `RateLimited`: ứng dụng ghi nhận trạng thái và quyết định dừng hoặc lập lịch xử lý sau theo ngân sách của nó. Ví dụ không có vòng retry.
- `ServiceError`: dịch vụ đã trả HTTP lỗi; metadata có thể thiếu nhưng status không mất.
- `ResponseContractError`: phản hồi không phù hợp phiên bản hợp đồng; thử lại mù quáng không sửa được schema sai.
- `CatalogTimeout`: không có response để phân loại HTTP; fake chỉ mô phỏng tình huống này. Nó không khẳng định điều gì về trạng thái của một thao tác ghi trong hệ thống khác.

### API có kiểu không đồng nghĩa tin tưởng dữ liệu ngoài biên

Annotation `Product.price_vnd: int` không cấm người gọi trực tiếp dựng `Product(price_vnd=True, ...)` ở runtime. Hợp đồng của SDK là **những mô hình do các phương thức client trả về** đã được kiểm tra. Các dataclass là đối tượng dữ liệu, không phải bộ validator đa dụng cho mọi cách khởi tạo của ứng dụng.

Cũng không được diễn giải `Protocol` như cơ chế kiểm tra adapter hoàn chỉnh khi chạy. Một adapter không tuân thủ có thể gây lỗi lập trình; cần bộ kiểm tra tương thích riêng trước khi công bố adapter đó. Không thêm `except Exception` chỉ để ép mọi lỗi thành `CatalogError`, vì như vậy lỗi lập trình sẽ bị nhầm thành sự cố dịch vụ có thể xử lý bình thường.

## 6. Tiêu chí nghiệm thu và kế hoạch kiểm tra hợp đồng

Bộ demo là điểm bắt đầu cho các tình huống xác định, không chứng minh SDK sẵn sàng sản xuất. Ma trận dưới đây mô tả các ca cần có khi phát triển tiếp, tất cả có thể dựng bằng fake trong bộ nhớ. Đây là kế hoạch đối chiếu, không phải báo cáo đã chạy kiểm thử.

| Ca được dựng trong fake | Kết quả cần quan sát |
|---|---|
| HTTP 200, sản phẩm hợp lệ và thêm một khóa mới | Trả `Product`, khóa chưa biết bị bỏ qua |
| HTTP 200, `price_vnd` là `true`, chuỗi hoặc số âm | `ResponseContractError`, không ép kiểu |
| HTTP 200, ID trả về khác ID đã yêu cầu | `ResponseContractError` |
| HTTP 200, thiếu `next_cursor` hoặc `items` không phải mảng | `ResponseContractError` |
| Trang rỗng có `next_cursor="c2"` | Trả trang rỗng và giữ cursor, không tự gọi thêm |
| Trang có hơn `page_size` sản phẩm | `ResponseContractError`, không cắt bớt âm thầm |
| HTTP 200, body sai UTF-8, trùng khóa, không phải object hoặc quá giới hạn | `ResponseContractError` |
| HTTP 204 hoặc 302 | `ResponseContractError`, một request, không theo chuyển hướng |
| HTTP 401, 403, 404, 429, 503 | Đúng lớp chuyên biệt và status tương ứng |
| HTTP 418 hoặc một 4xx chưa có lớp chuyên biệt | `ApiError`, giữ status, không vỡ ánh xạ |
| HTTP 404, body JSON hỏng | `ProductNotFound`, `code=None` |
| HTTP 429 với `Retry-After` là ngày giờ HTTP hoặc số âm | `RateLimited`, `retry_after_s=None`, không tự retry |
| Mã lỗi hoặc request ID có ký tự không được cho phép | Metadata tương ứng là `None`, không phản chiếu nguyên văn |
| `page_size=True`, cursor rỗng, timeout 0 hoặc vô hạn | `InputError`, không gửi request |
| Transport ném `CatalogTimeout` | Người gọi bắt được như `CatalogTimeout` và `TransportError` |
| Gọi `close()` hai lần, rồi gọi phương thức đọc | Không lỗi lúc đóng; đọc ném `ClientClosedError`, không gửi request |

Kiểm tra kiểu tĩnh và kiểm tra hành vi bổ sung cho nhau. Công cụ kiểu có thể phát hiện dùng `page.items[0]["name"]` như từ điển thay vì `page.items[0].name`; fake giúp xác định chính xác request nào được tạo và lớp lỗi nào được trả. Không suy ra một trong hai loại kiểm tra thay thế được loại còn lại.

Một fake có kịch bản chỉ xác nhận ranh giới mà nó mô phỏng. Nó không kiểm tra TLS, pool kết nối, deadline thực tế, streaming, nén hoặc tương thích với server. Những phần đó nằm ngoài phiên bản học tập này; không ghi chúng là đã đạt chỉ vì demo không dùng mạng.

## 7. Giữ khả năng tái sử dụng khi đóng gói và phát hành

Khi chuyển từ hai file học tập sang package, giữ đường import công khai ổn định, chẳng hạn `from catalog_sdk import CatalogClient, ProductNotFound`. Tổ chức nội bộ thành `_client`, `_models`, `_errors`, `_transport` là quyết định riêng; không bắt ứng dụng import từ các module có gạch dưới.

Hợp đồng phát hành cần ghi rõ:

- Phiên bản Python hỗ trợ, kiểu client đồng bộ và các phụ thuộc thực sự cần thiết. Mẫu hiện tại chỉ có thư viện chuẩn.
- Danh sách symbol công khai, schema mô hình, lớp lỗi và thuộc tính lỗi. Cả điểm mở rộng transport cũng là hợp đồng, không chỉ hai phương thức đọc.
- Quy tắc timeout, ai sở hữu transport, những gì không tự thực hiện và các giới hạn của demo.
- Các ví dụ lấy từ cùng API được phát hành. Ví dụ dùng tên tham số cũ là lỗi tương thích tài liệu dù mã SDK vẫn chạy.

Không để phụ thuộc giao diện xuất hiện ngược vào SDK. CLI tự quyết định màu thông báo và mã thoát; ứng dụng web tự chọn thông báo cho người dùng; tác vụ nền tự chọn ngân sách xử lý lại. Không gọi client đồng bộ trực tiếp trên event loop nếu lời gọi đó có thể chặn khi dùng một adapter thực tế.

### Phân loại thay đổi trước khi phát hành

| Thay đổi dự kiến | Tác động cần xem xét |
|---|---|
| Server thêm trường JSON và SDK tiếp tục bỏ qua | Không đổi hình dạng kết quả công khai hiện tại |
| Thêm phương thức độc lập có tên mới | Có thể mở rộng mà không đổi hành vi phương thức cũ |
| Đổi `price_vnd` từ số nguyên sang số thực | Phá kiểu và đơn vị tính người gọi đang dựa vào |
| Đổi `items` từ tuple sang list | Phá đặc tính chỉ đọc và giả định về kiểu |
| Đổi 404 từ ném lỗi sang trả `None` | Phá cả kiểu trả về và luồng điều khiển |
| Thêm lớp con riêng cho một status trước đây là `ApiError` | Người bắt `ApiError` vẫn nhận được; người so sánh chính xác `type(error)` có thể bị ảnh hưởng, cần công bố |
| Tự retry hoặc tự phân trang trong phương thức cũ | Đổi số request, độ trễ và chi phí dù chữ ký không đổi |
| Thêm đóng transport vào `close()` | Phá quyền sở hữu, có thể làm hỏng client khác dùng chung transport |
| Bắt buộc tham số mới hoặc thêm trường dataclass bắt buộc | Có thể phá mã khởi tạo đang tồn tại; cần phương án tương thích |

Công bố một bề mặt công khai nhỏ giúp duy trì được các cam kết này. Không xuất mọi helper chỉ để tiện kiểm tra, không trả cả response của thư viện HTTP như một lối tắt. Nếu cần metadata thành công trong tương lai, thiết kế kiểu kết quả rõ ràng thay vì đính kèm thuộc tính không được tài liệu hóa vào `Product`.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Trả `dict` hoặc response của adapter thẳng cho ứng dụng | Chi tiết JSON và thư viện HTTP lan ra mọi nơi gọi; đổi adapter làm hỏng mã sử dụng | Sai: `return payload`. Đúng: kiểm tra trường rồi dựng `Product` hoặc `ProductPage` tại biên SDK |
| Dùng `isinstance(price, int)` rồi nhận giá `true` | `bool` là lớp con của `int`; dữ liệu sai trở thành giá 1 | Dùng `type(price) is int`, kiểm tra khoảng giá và ném `ResponseContractError`; không ép kiểu để chữa dữ liệu |
| Giải mã body trước khi phân loại 503 | HTML của lỗi dịch vụ bị hiểu thành lỗi JSON, mất status quan trọng | Kiểm tra nhóm 400–599 trước; tạo `ServiceError` với metadata tùy chọn, không bắt buộc body lỗi đúng schema |
| Dừng khi `items` rỗng dù `next_cursor` còn giá trị | Suy đoán sai quy ước phân trang làm bỏ qua trang tiếp theo | Chỉ coi `next_cursor is None` là hết trang; trả trang rỗng nguyên vẹn để ứng dụng quyết định gọi tiếp |
| Bọc toàn bộ client bằng `except Exception` rồi đổi thành `CatalogError` | Lỗi lập trình, như fake hết kịch bản, bị che thành lỗi dịch vụ | Chỉ chuyển đổi những lỗi truyền tải đã quy định tại adapter; để `AssertionError` của fake lộ ra khi đối chiếu mã |
| Gọi đóng transport được truyền vào từ `close()` | Nhầm quyền sở hữu có thể làm client khác mất tài nguyên dùng chung | Chỉ đánh dấu client đóng; giữ hợp đồng transport được mượn và để bên tạo quản lý vòng đời |
| Tự retry 429 hoặc tự đi hết cursor trong phương thức cũ | Thay số request, độ trễ và ngân sách mà không đổi chữ ký hàm | Giữ một request mỗi lần đọc hợp lệ; nếu muốn helper mới, đặc tả riêng giới hạn và cách xử lý lỗi trước khi công bố |

## Bài thực hành

Mỗi bài độc lập, chỉ phân tích dữ liệu giả định của Catalog Nội Bộ trên giấy hoặc trong tài liệu thiết kế. Không thực hiện request, không chạy mã hoặc kiểm thử, không bổ sung adapter mạng. “Số request” dưới đây là số lần gọi fake transport được suy ra từ hợp đồng.

1. **Cơ bản, mô tả một lần đọc:** Client đang mở, `timeout_s=2.0`; ứng dụng gọi `get_product("p-001")`. Fake có đúng một response 200, media type JSON, body chứa `{"id":"p-001","name":"Sổ giấy","price_vnd":39000}`. Viết đủ năm trường của `Request`, kết quả `Product` theo ba trường, và số request dự kiến. Nêu vì sao ứng dụng không nhận body JSON thô.
2. **Tham số biên và thứ tự kiểm tra:** Xét bốn ca riêng, không dùng chung client hoặc số đếm: A client mở gọi `list_products(page_size=True)`; B client mở gọi với `page_size=0`; C client mở gọi với `page_size=100`, fake trả 200 JSON `{"items":[],"next_cursor":null}`; D client đã đóng gọi với `page_size=0`. Lập bảng lớp kết quả/lỗi, số request và lý do cho từng ca. Với C ghi rõ kiểu của `items` và trạng thái phân trang.
3. **Phân biệt lỗi theo tầng:** Mỗi ca dùng một client mở mới, gọi `get_product("p-001")` một lần. A fake trả 404, header JSON nhưng body là JSON thiếu dấu đóng, không có metadata khác. B fake trả 200 JSON hợp lệ với `id="p-001"`, `name="Sổ giấy"`, `price_vnd="39000"`. C fake trả 503 với `Content-Type: text/html`, body thông báo bảo trì hư cấu và `X-Request-ID: req-503`, không có `Retry-After`. D fake ném `CatalogTimeout`. Lập bảng lớp lỗi, HTTP status nếu có, ba metadata công khai nếu có và số request; giải thích vì sao A khác B.
4. **Tổng hợp, duyệt thay đổi phát hành:** Bản hiện tại có tuple `items`, transport được mượn và không retry. Bốn đề xuất độc lập là A đổi `items` sang list, B đóng transport khi client đóng, C tự retry sau 429 trong phương thức cũ, D dịch vụ thêm khóa JSON `description` mà SDK vẫn bỏ qua. Lập bảng phân loại thay đổi hợp đồng hoặc không thay đổi kết quả hiện tại, kèm một tiêu chí nghiệm thu Given–When–Then cho mỗi đề xuất. Chốt đề xuất nào giữ được mà không sửa hợp đồng hiện tại và cách xử lý ba đề xuất còn lại, không viết mã thực thi.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. `Request` gồm `method="GET"`, `path="/catalog/v1/products/p-001"`, `query=()`, `headers=(("Accept", "application/json"),)`, `timeout_s=2.0`. Kết quả là `Product(id="p-001", name="Sổ giấy", price_vnd=39000)`. Có một request vì đầu vào hợp lệ, client mở và SDK không tự gửi thêm. JSON được kiểm tra rồi chuyển thành mô hình để người gọi dựa vào kiểu và thuộc tính công khai, không phụ thuộc schema truyền tải trực tiếp.
2. Bảng đối chiếu:

   | Ca | Kết quả hoặc lỗi | Số request | Giải thích |
   |---|---|---|---|
   | A | `InputError` | 0 | Tham số trang loại `bool` bị loại dù có quan hệ kế thừa với `int` |
   | B | `InputError` | 0 | Số 0 nằm ngoài khoảng 1–100 |
   | C | `ProductPage(items=(), next_cursor=None)` | 1 | Biên trên 100 hợp lệ; tuple rỗng được giữ lại và `None` biểu thị hết trang |
   | D | `ClientClosedError` | 0 | Kiểm tra trạng thái đóng diễn ra trước kiểm tra `page_size`, nên không trả `InputError` |

3. Bảng lỗi suy ra từ hợp đồng; dấu “không có” nghĩa là lớp lỗi không công bố thuộc tính đó, khác với thuộc tính tồn tại nhưng nhận `None`:

   | Ca | Lớp lỗi | `status` | `code` | `request_id` | `retry_after_s` | Số request |
   |---|---|---|---|---|---|---|
   | A | `ProductNotFound` | 404 | `None` | `None` | `None` | 1 |
   | B | `ResponseContractError` | Không có | Không có | Không có | Không có | 1 |
   | C | `ServiceError` | 503 | `None` | `"req-503"` | `None` | 1 |
   | D | `CatalogTimeout` | Không có | Không có | Không có | Không có | 1 |

   A được phân loại theo status trước; JSON lỗi chỉ làm thiếu metadata. B có status thành công nhưng giá là chuỗi, nên thất bại xác thực mô hình, không tạo `ApiError`. C giữ request ID hợp lệ dù body HTML. D đã gọi fake một lần nhưng không nhận response; vì vậy không được gán HTTP 504 cho lỗi này.
4. Quyết định và tiêu chí:

   | Đề xuất | Phân loại | Given–When–Then để giữ hợp đồng hiện tại |
   |---|---|---|
   | A | Đổi kiểu trả về, phá cam kết | Given trang hợp lệ; When đọc `items`; Then nhận tuple, không phải list |
   | B | Đổi quyền sở hữu, phá cam kết | Given transport được hai client mượn; When đóng client thứ nhất; Then không đóng transport và client thứ hai vẫn ở trạng thái mở |
   | C | Đổi số request, phá cam kết | Given fake cung cấp response 429; When gọi một thao tác đọc hợp lệ; Then nhận `RateLimited` sau đúng một lần gọi fake, không ngủ hay retry |
   | D | Không đổi kết quả Python hiện tại | Given sản phẩm hợp lệ có thêm `description`; When chuyển sang mô hình; Then vẫn chỉ trả ba trường đã công bố với cùng giá trị |

   Giữ D theo chính sách bỏ qua trường chưa biết. Không đưa A, B, C vào bản hiện tại như sửa đổi nội bộ: giữ hành vi cũ, hoặc thiết kế một lựa chọn/API mới có hợp đồng riêng; nếu thực sự đổi hợp đồng cũ thì công bố thay đổi và hướng dẫn chuyển đổi. Chữ ký hàm không đổi không có nghĩa hành vi tương thích.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Chỉ dùng Catalog Nội Bộ hư cấu và fake transport:

1. Giải thích vì sao một phản hồi HTTP 200 có `price_vnd=true` không thể được chấp nhận, dù Python coi `bool` có quan hệ với `int`.
2. Với trang đầu `items=[]`, `next_cursor="c2"`, ứng dụng muốn xem tối đa hai trang phải quyết định gì? SDK có được tự gửi trang thứ hai không?
3. Đề xuất một fixture HTTP 429 có `Retry-After: 3` và request ID hợp lệ. Nêu lớp lỗi, kiểu các thuộc tính và số request của một lần gọi.
4. Một đồng nghiệp muốn trả `None` cho 404 để “dễ dùng hơn”. Chỉ ra những dòng mã phía ứng dụng có thể đổi hành vi và cách đưa thay đổi ra công khai.
5. Nếu thêm `get_product_names()` bằng cách tự lấy mọi trang, cần bổ sung những cam kết nào trước khi coi đó là API ổn định?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. Đây là tiền theo hợp đồng số nguyên JSON, không phải giá trị chân lý. Kiểm tra loại chính xác loại bỏ `bool`; không ép `true` thành giá 1.
2. Giữ cursor để ứng dụng quyết định yêu cầu tiếp trong giới hạn của nó. Trang rỗng không đồng nghĩa kết thúc; mỗi lần gọi SDK vẫn chỉ có một request.
3. `RateLimited`, đồng thời là `ApiError`; `status=429`, `retry_after_s=3`, `code` là chuỗi hợp lệ hoặc `None`, `request_id` là chuỗi hợp lệ. Một request, không ngủ và không retry. Fixture cụ thể: status 429, header `Content-Type: application/json`, `X-Request-ID: req-429`, `Retry-After: 3`, body `{"error":{"code":"RATE_LIMITED"}}`. Khi đó `status` và `retry_after_s` là `int`; `code="RATE_LIMITED"` và `request_id="req-429"` là `str` (kiểu công khai tổng quát của hai metadata này vẫn là `str | None`). Status xác định lớp lỗi; các header và body hợp lệ chỉ bổ sung metadata, không kích hoạt gửi lại.
4. Khối `except ProductNotFound` sẽ không còn chạy; mã dùng ngay `product.name` có thể lỗi vì `None`. Không đổi âm thầm kiểu trả về hiện tại; cân nhắc một phương thức mới diễn đạt rõ lựa chọn hoặc một thay đổi phiên bản có hướng dẫn chuyển đổi.
5. Cần giới hạn request hoặc số trang, quy tắc cursor lặp, xử lý lỗi giữa chừng, timeout cho toàn thao tác, khả năng hủy, và cách biểu diễn kết quả chưa hoàn tất. Chưa có đặc tả thì không hứa lấy hết dữ liệu một cách trong suốt.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố đúng hai phương thức đọc, chữ ký tham số, `Product` và `ProductPage`; không trả response của adapter cho ứng dụng.
- [ ] Ghi đủ giới hạn ID, tên, giá, `page_size`, cursor và timeout; bảng ca biên phân biệt `bool` với số nguyên hợp lệ.
- [ ] Quy định HTTP 200 là kết quả thành công duy nhất; 204 và 3xx có kết quả lỗi rõ ràng, không theo chuyển hướng.
- [ ] Luồng lỗi phân loại 4xx/5xx trước giải mã; 404 JSON hỏng và 503 HTML vẫn giữ đúng lớp lỗi và status.
- [ ] Quy định UTF-8, media type JSON, body tối đa 65.536 byte, khóa trùng và kiểu trường; không trả mô hình nửa hợp lệ.
- [ ] Mỗi lần đọc hợp lệ trên client mở có đúng một request; đầu vào sai hoặc client đã đóng không gọi transport; không có retry ngầm.
- [ ] Trang rỗng vẫn giữ cursor; `next_cursor=None` mới kết thúc, không hứa snapshot hay tự gom tất cả trang.
- [ ] `close()` lặp lại được và không đóng transport được mượn; trạng thái đóng được kiểm tra trước tham số.
- [ ] Lỗi công khai chỉ giữ metadata đã kiểm tra, không chứa raw body hay toàn bộ header; giới hạn `Retry-After` dạng số giây được ghi rõ.
- [ ] Đường import, mô hình, lỗi và hành vi trong hai file ví dụ khớp hợp đồng; đầu ra ghi là dự kiến, không nhận là đã chạy hoặc đã kiểm thử với máy chủ.

## 8. Tổng kết

Một SDK tái sử dụng có ba ranh giới rõ: thao tác nghiệp vụ có kiểu cho ứng dụng, bộ giải mã kiểm tra dữ liệu ngoài biên và transport thay thế được. Hợp đồng bao gồm cả lỗi, số request, vòng đời và những việc SDK không tự làm. Với hai thao tác đọc nhỏ và bộ ví dụ hoàn toàn trong bộ nhớ, nhóm đã có nền tảng để thảo luận và phát triển tiếp mà chưa cần chạm vào một dịch vụ thật.

## Tài liệu tham khảo

- [Python 3.11: typing và Protocol](https://docs.python.org/3.11/library/typing.html#typing.Protocol): Tra cứu giao diện cấu trúc và annotation; phân biệt hỗ trợ kiểm tra tĩnh với kiểm tra dữ liệu lúc chạy.
- [Python 3.11: dataclasses và frozen instances](https://docs.python.org/3.11/library/dataclasses.html#frozen-instances): Tra cứu giới hạn của `frozen=True` khi mô tả mô hình dữ liệu công khai.
- [Python 3.11: json](https://docs.python.org/3.11/library/json.html): Tra cứu `object_pairs_hook`, `parse_constant`, giải mã và lưu ý giới hạn dữ liệu JSON đầu vào.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu ý nghĩa status codes và `Retry-After`; cách ánh xạ sang lỗi Python vẫn là quyết định riêng của SDK.
- [RFC 6585, mục 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): Tra cứu ý nghĩa 429 và thông tin chờ tùy chọn; không coi đây là yêu cầu SDK phải tự retry.
