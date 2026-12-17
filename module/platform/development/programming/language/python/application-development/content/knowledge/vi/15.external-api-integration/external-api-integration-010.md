# Kiểm thử hợp đồng adapter bằng máy chủ mẫu hoặc bản ghi được phép, gồm timeout, dữ liệu sai và loại bỏ secret khỏi log

> **Trọng tâm bài học:** Kiểm chứng toàn bộ ranh giới adapter từ yêu cầu HTTP đến dữ liệu nghiệp vụ, lỗi và log bằng máy chủ loopback hoặc fixture được phép. **Nguyên tắc cốt lõi:** Chạy logic adapter thật với đầu vào được kiểm soát, phân biệt lỗi transport với phản hồi sai hợp đồng và chỉ ghi các trường log đã cho phép.

## Mục tiêu học tập

- Lập ma trận kiểm thử cho yêu cầu, phản hồi thành công, lỗi HTTP, timeout và dữ liệu sai.
- Thiết kế adapter có transport thay thế được nhưng vẫn kiểm tra nguyên logic chuyển đổi dữ liệu.
- Kiểm chứng method, path, header và số lần gọi bằng máy chủ mẫu chỉ chạy trên loopback.
- Phân biệt timeout của client với HTTP 504 và xác nhận ánh xạ lỗi bằng fake xác định.
- Kiểm tra log, thông báo lỗi và fixture để phát hiện dữ liệu nhạy cảm trước khi phát hành.

Khi ứng dụng Python phụ thuộc một API bên ngoài, phần nghiệp vụ không nên phải biết thư viện HTTP, cấu trúc JSON của nhà cung cấp hay cách thư viện biểu diễn lỗi mạng. Adapter đứng ở ranh giới đó: tạo yêu cầu theo hợp đồng, đọc phản hồi, chuyển thành kiểu dữ liệu của ứng dụng và phát sinh lỗi mà lớp gọi có thể xử lý.

Kiểm thử adapter không chỉ hỏi “hàm có trả về đúng đối tượng không?”. Nó còn phải trả lời: yêu cầu gửi đi có đúng không, phản hồi sai có bị từ chối không, timeout có thành lỗi dự kiến không và thông tin nhạy cảm có lọt vào log không. Bài này xây dựng các kiểm thử đó bằng dữ liệu tổng hợp, transport giả và máy chủ mẫu chỉ chạy trên loopback. Không cần tài khoản API, secret thật hoặc kết nối tới dịch vụ thật.

## 1. Xác định ranh giới hợp đồng

Giả sử một ứng dụng Python cần lấy giá sản phẩm từ dịch vụ danh mục. Phần nghiệp vụ chỉ sử dụng giao diện:

```text
get_product(product_id) -> Product
```

Hợp đồng có bốn mặt:

| Mặt cần kiểm tra | Ví dụ trong bài | Điều không được bỏ qua |
|---|---|---|
| Yêu cầu HTTP | `GET /v1/products/{id}`, header `Accept` và `Authorization` | Mã sản phẩm được mã hóa thành một đoạn đường dẫn, không nối chuỗi tùy tiện |
| Phản hồi thành công | HTTP 200, JSON có `id`, `price_minor`, `currency` | Kiểm tra kiểu, miền giá trị và sự khớp mã sản phẩm |
| Lỗi đưa vào ứng dụng | Không tìm thấy, timeout, dịch vụ tạm không đáp ứng, sai hợp đồng | Không trả `None` hay giá mặc định khi thực chất là lỗi |
| Dấu vết vận hành | Tên sự kiện, route mẫu, kết quả, status | Không ghi token, URL đầy đủ, header, body hoặc chuỗi lỗi gốc |

Đây là **kiểm thử hợp đồng phía ứng dụng tiêu thụ API**. Máy chủ mẫu hoặc bản ghi chỉ chứng minh adapter phù hợp với tình huống đã mô hình hóa. Chúng không tự chứng minh nhà cung cấp hiện tại còn tuân thủ hợp đồng đó. Nếu sau này có bước xác minh với nhà cung cấp, bước ấy cần môi trường và quyền truy cập riêng, không nằm trong bộ kiểm thử ngoại tuyến này.

Phân biệt ba mức kiểm thử:

- **Transport giả:** trả một phản hồi hoặc ném một lỗi định trước. Nhanh, ổn định, phù hợp cho dữ liệu sai và timeout.
- **Máy chủ mẫu cục bộ:** nhận HTTP thật trên `127.0.0.1`. Kiểm tra được phương thức, đường dẫn đã mã hóa, header và việc đọc body qua thư viện HTTP.
- **Bản ghi được phép:** phát lại trao đổi đã được phép lưu và đã làm sạch. Tăng độ sát với một phiên bản hợp đồng cụ thể, nhưng dễ lỗi thời và có rủi ro lưu thông tin nhạy cảm nếu quy trình ghi không chặt.

Không thay adapter bằng mock trả sẵn `Product` trong các kiểm thử này. Làm vậy bỏ qua chính phần chuyển đổi HTTP/JSON cần được kiểm tra.

## 2. Viết ma trận trước khi viết fixture

Hợp đồng minh họa của bài có các quy tắc sau:

- Mã sản phẩm là chuỗi không rỗng, tối đa 64 ký tự; mã được xem là dữ liệu opaque. Ví dụ tổng hợp là `sku 01`.
- Phản hồi thành công phải có media type `application/json`; tham số như `charset=utf-8` được chấp nhận.
- `id` phải là chuỗi trùng với mã đã yêu cầu.
- `price_minor` là số nguyên không âm, biểu diễn theo đơn vị nhỏ nhất đã thống nhất. Không chấp nhận số thực, chuỗi số hoặc boolean.
- `currency` phải là `VND`. Đây là giới hạn của ví dụ, không phải quy tắc chung cho mọi API.
- Trường bổ sung được bỏ qua. Trường bắt buộc bị thiếu hoặc đổi kiểu là sai hợp đồng.
- Body thành công không vượt quá 64 KiB.
- Mỗi lần gọi adapter chỉ thực hiện một yêu cầu; không tự retry trong ví dụ này.

| Đầu vào từ transport | Kết quả của adapter | Điều cần xác nhận thêm |
|---|---|---|
| 200, JSON hợp lệ | `Product` | Kiểu và giá trị đúng; không lộ trường bổ sung |
| 404 | `ProductNotFound` | Không coi đây là sản phẩm giá bằng 0 |
| 429 hoặc 5xx | `CatalogUnavailable` | Không retry ngầm; không log body lỗi |
| Status khác, kể cả 3xx | `CatalogProtocolError` | Không tự chuyển hướng trong môi trường mẫu |
| Timeout ở transport | `CatalogTimeout` | Giới hạn timeout được truyền xuống; thông báo không chứa lỗi gốc |
| Lỗi kết nối/đọc khác | `CatalogUnavailable` | Không lộ chi tiết transport |
| 200 nhưng JSON/kiểu/giá trị sai | `CatalogProtocolError` | Không tạo một phần `Product` rồi dùng tiếp |
| Mọi trường hợp có log | Sự kiện theo danh sách cho phép | Token, body và dữ liệu từ exception không xuất hiện |

HTTP 504 là một **phản hồi HTTP**; timeout của client là trường hợp **không nhận được kết quả trong giới hạn của transport**. Không dùng fixture HTTP 504 để thay thế toàn bộ kiểm thử timeout.

Sơ đồ dưới đây mô tả luồng kiểm chứng, không phải một bước gọi nhà cung cấp thật:

```mermaid
flowchart TD
    A["Ma trận hợp đồng và dữ liệu tổng hợp"] --> B["Bài kiểm thử gọi adapter thật"]
    B --> C["Tạo GET, path mã hóa và header bằng token giả"]
    C --> D{"Chọn transport của ca kiểm thử"}
    D --> E["Máy chủ HTTP loopback nhận yêu cầu"]
    D --> F["Fake trả phản hồi hoặc ném lỗi xác định"]
    E --> G["Adapter kiểm tra status, JSON và kiểu dữ liệu"]
    F --> G
    G --> H["Trả Product hoặc lỗi nghiệp vụ đã quy định"]
    H --> I["Đối chiếu kết quả, số lần gọi và log an toàn"]
    I --> J["Dọn máy chủ và handler log"]
```

## 3. Sản phẩm mẫu: adapter danh mục và kiểm thử đầu-cuối

**Bối cảnh và đầu vào:** CLI báo giá cần lấy sản phẩm `sku 01`; dịch vụ danh mục mẫu trả `price_minor=129000`, `currency=VND` cùng một trường nội bộ không thuộc giao diện nghiệp vụ. Trong ca HTTP, URL gốc là `http://127.0.0.1:<cổng động>`, timeout cấu hình là `0.25` giây và token chỉ là chuỗi giả `fixture-token-not-valid`.

**Sản phẩm đầu ra:** Hai tệp hoàn chỉnh ở mục 3 và 4 tạo thành adapter cùng bộ kiểm thử dùng thư viện chuẩn. Ca thành công phải nhận `Product(id='sku 01', price_minor=129000, currency='VND')`, gửi đúng một `GET /v1/products/sku%2001` và ghi sự kiện `catalog_adapter` với outcome `ok`, status `200`, không ghi trường nội bộ hay token. Bộ test còn kiểm tra nhánh dữ liệu sai trả `CatalogProtocolError`, nhánh timeout giả trả `CatalogTimeout`, và đối chiếu log của từng nhánh. Đây là kỳ vọng để người học chạy xác minh, không phải kết quả đo từ một dịch vụ thật.

Ba quyết định thiết kế xuyên suốt kịch bản là: tách transport để kiểm thử lỗi không phụ thuộc thời gian mạng; kiểm tra schema trước khi tạo `Product` để không truyền dữ liệu sai sang CLI; và dựng log từ danh sách trường an toàn để không cần che lại body/token sau khi đã ghi. Các phân tích chi tiết sau mã giải thích thêm giới hạn của từng quyết định.

Ví dụ sử dụng Python 3.11 trở lên và thư viện chuẩn. Trong một dự án thật, có thể đặt các thành phần này trong các mô-đun riêng. Để thực hành, tạo `catalog_adapter.py` với nội dung dưới đây.

Transport được truyền vào qua tham số `get`. Nhờ đó, bài kiểm thử có thể dùng HTTP cục bộ hoặc trả kết quả trực tiếp mà vẫn chạy nguyên logic của adapter.

```python
# catalog_adapter.py
from dataclasses import dataclass
from http.client import HTTPException
import json
import logging
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)

MAX_BODY = 64 * 1024
ROUTE = "/v1/products/{id}"


@dataclass(frozen=True)
class WireResponse:
    status: int
    content_type: str
    body: bytes


@dataclass(frozen=True)
class Product:
    id: str
    price_minor: int
    currency: str


class TransportTimeout(Exception):
    pass


class TransportFailure(Exception):
    pass


class CatalogError(Exception):
    pass


class CatalogTimeout(CatalogError):
    pass


class CatalogUnavailable(CatalogError):
    pass


class CatalogProtocolError(CatalogError):
    pass


class ProductNotFound(CatalogError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def lab_get(
    url: str, headers: dict[str, str], timeout: float
) -> WireResponse:
    # Hàng rào của bài thực hành: chỉ HTTP tới IPv4 loopback.
    parts = urlsplit(url)
    if (
        parts.scheme != "http"
        or parts.hostname != "127.0.0.1"
        or parts.username is not None
        or parts.password is not None
    ):
        raise TransportFailure("Chỉ cho phép máy chủ mẫu loopback")

    # Không dùng proxy từ môi trường và không theo redirect.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, headers=headers, method="GET")
    try:
        with opener.open(request, timeout=timeout) as response:
            return WireResponse(
                response.status,
                response.headers.get("Content-Type", ""),
                response.read(MAX_BODY + 1),
            )
    except HTTPError as exc:
        # Chỉ giữ status và media type, không cần đọc body lỗi.
        try:
            return WireResponse(
                exc.code, exc.headers.get("Content-Type", ""), b""
            )
        finally:
            exc.close()
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise TransportTimeout("Hết thời gian chờ") from None
        raise TransportFailure("Lỗi transport") from None
    except TimeoutError:
        raise TransportTimeout("Hết thời gian chờ") from None
    except (OSError, HTTPException):
        raise TransportFailure("Lỗi transport") from None


Get = Callable[[str, dict[str, str], float], WireResponse]


class CatalogAdapter:
    def __init__(
        self,
        base_url: str,
        token: str,
        logger: logging.Logger,
        get: Get = lab_get,
        timeout: float = 0.25,
    ):
        if not 0 < timeout <= 10:
            raise ValueError("Timeout ngoài phạm vi cấu hình của ví dụ")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.logger = logger
        self.get = get
        self.timeout = timeout

    def _event(self, outcome: str, status: int = 0) -> None:
        # Chỉ ghi các trường được chọn trước, không nhận object request.
        self.logger.info(
            "catalog_adapter",
            extra={
                "api_method": "GET",
                "api_route": ROUTE,
                "api_outcome": outcome,
                "api_status": status,
            },
        )

    def get_product(self, product_id: str) -> Product:
        if (
            not isinstance(product_id, str)
            or not product_id
            or len(product_id) > 64
        ):
            raise ValueError("Mã sản phẩm không hợp lệ")

        url = (
            self.base_url
            + "/v1/products/"
            + quote(product_id, safe="")
        )
        headers = {
            "Accept": "application/json",
            "Authorization": "Bearer " + self.token,
        }
        try:
            response = self.get(url, headers, self.timeout)
        except TransportTimeout:
            self._event("timeout")
            raise CatalogTimeout("Dịch vụ danh mục hết thời gian chờ") from None
        except TransportFailure:
            self._event("transport_error")
            raise CatalogUnavailable("Không đọc được dịch vụ danh mục") from None

        if response.status == 404:
            self._event("not_found", 404)
            raise ProductNotFound("Không tìm thấy sản phẩm")
        if response.status == 429 or 500 <= response.status <= 599:
            self._event("unavailable", response.status)
            raise CatalogUnavailable("Dịch vụ danh mục tạm không đáp ứng")
        if response.status != 200:
            self._event("unexpected_status", response.status)
            raise CatalogProtocolError("Status không thuộc hợp đồng thành công")

        try:
            media_type = response.content_type.split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                raise ValueError("Sai media type")
            if len(response.body) > MAX_BODY:
                raise ValueError("Body quá lớn")
            data = json.loads(response.body.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON không phải object")
            if not isinstance(data.get("id"), str) or data["id"] != product_id:
                raise ValueError("Sai mã sản phẩm")
            if (
                type(data.get("price_minor")) is not int
                or data["price_minor"] < 0
            ):
                raise ValueError("Sai giá sản phẩm")
            if data.get("currency") != "VND":
                raise ValueError("Sai đơn vị tiền tệ")
        except (UnicodeDecodeError, ValueError):
            self._event("invalid_response", 200)
            raise CatalogProtocolError("Dữ liệu phản hồi sai hợp đồng") from None

        self._event("ok", 200)
        return Product(data["id"], data["price_minor"], data["currency"])
```

### Vì sao các chi tiết này có ý nghĩa?

- `WireResponse` tách dữ liệu HTTP khỏi kiểu nghiệp vụ. Transport không quyết định giá sản phẩm có hợp lệ hay không.
- `quote(..., safe="")` mã hóa mã sản phẩm như một đoạn đường dẫn. Với `sku 01`, đường dẫn gửi đi phải chứa `sku%2001`.
- Đọc tối đa `MAX_BODY + 1` byte cho phép phát hiện vượt giới hạn mà không cần đọc hết một body lớn. Transport thật của ứng dụng cần áp dụng giới hạn tương tự cho cả các kiểu phản hồi được hỗ trợ khác.
- `type(value) is int` là chủ ý: trong Python, `bool` là lớp con của `int`, nhưng `true` không phải giá hợp lệ theo hợp đồng ví dụ.
- Không bắt toàn bộ `Exception` rồi quy thành timeout. Lỗi lập trình và lỗi hợp đồng cần nhìn thấy khác nhau.
- Adapter không ghi `str(exc)`, không dùng `logger.exception()` với lỗi transport và không nhúng body trong thông báo lỗi. `from None` tránh hiển thị chuỗi nguyên nhân nhạy cảm khi định dạng traceback thông thường; nó không xóa object exception khỏi bộ nhớ hay thay thế chính sách xử lý lỗi của toàn ứng dụng.
- `lab_get` là transport **chỉ dành cho bài thực hành**. Chặn đích ngoài loopback, bỏ proxy môi trường và không theo redirect giúp các test không vô tình truy cập nơi khác. Đây không phải cấu hình triển khai dịch vụ thật.

Giá trị `timeout` của transport minh họa không phải cam kết deadline tổng cho toàn bộ thao tác nghiệp vụ. Một lần đọc kéo dài hoặc cơ chế retry ở lớp khác có thể có ngữ nghĩa khác. Nếu ứng dụng yêu cầu ngân sách tổng, phải đặc tả và kiểm thử riêng ngân sách đó với transport đã chọn.

## 4. Bộ kiểm thử tự chứa với HTTP cục bộ và transport giả

Tạo `test_catalog_adapter.py` cùng thư mục. Các chuỗi có chữ `fixture` dưới đây đều là dữ liệu giả, không phải thông tin xác thực có hiệu lực.

Máy chủ mẫu dùng cổng do hệ điều hành chọn để tránh xung đột. Nó chỉ ghi yêu cầu vào bộ nhớ phục vụ assertion, không ghi access log. Không cần cố định cổng hay dựng một dịch vụ công cộng để chạy bài.

```python
# test_catalog_adapter.py
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import threading
import unittest

from catalog_adapter import (
    MAX_BODY, ROUTE, CatalogAdapter, CatalogProtocolError,
    CatalogTimeout, CatalogUnavailable, Product, ProductNotFound,
    TransportFailure, TransportTimeout, WireResponse,
)

TOKEN = "fixture-token-not-valid"
BODY_MARKER = "fixture-body-do-not-log"
PRODUCT_ID = "sku 01"


def json_body(**changes):
    data = {
        "id": PRODUCT_ID,
        "price_minor": 129000,
        "currency": "VND",
        "internal_note": BODY_MARKER,
    }
    data.update(changes)
    return json.dumps(data).encode("utf-8")


class Capture(logging.Handler):
    def __init__(self, records):
        super().__init__()
        self.records = records

    def emit(self, record):
        self.records.append(record)


class ScriptedGet:
    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def __call__(self, url, headers, timeout):
        self.calls.append({
            "url": url,
            "headers": dict(headers),
            "timeout": timeout,
        })
        if self.error is not None:
            raise self.error
        return self.reply


class StubHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.seen.append({
            "method": self.command,
            "path": self.path,
            "accept": self.headers.get("Accept"),
            "authorization": self.headers.get("Authorization"),
        })
        status, content_type, body = self.server.reply
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Không ghi đường dẫn/header của fixture ra stderr.
        pass


@contextmanager
def stub_server(status, content_type, body):
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
    server.daemon_threads = True
    server.reply = (status, content_type, body)
    server.seen = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        yield server, base_url
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class AdapterContractTests(unittest.TestCase):
    def setUp(self):
        self.records = []
        # Logger riêng, không sửa cấu hình logging của toàn tiến trình.
        self.logger = logging.Logger("catalog-contract-test", logging.INFO)
        self.logger.propagate = False
        self.logger.addHandler(Capture(self.records))
        self.addCleanup(self.logger.handlers.clear)

    def adapter(self, fake):
        # Không gọi tới cổng này: ScriptedGet nhận toàn bộ lời gọi.
        return CatalogAdapter(
            "http://127.0.0.1:1", TOKEN, self.logger,
            get=fake, timeout=0.25,
        )

    def assert_safe_logs(self):
        self.assertTrue(self.records)
        allowed_outcomes = {
            "ok", "not_found", "unavailable", "unexpected_status",
            "invalid_response", "timeout", "transport_error",
        }
        for record in self.records:
            # Kiểm tra cả message lẫn extra, không chỉ chuỗi đã format.
            visible = record.getMessage() + repr(record.__dict__)
            self.assertNotIn(TOKEN, visible)
            self.assertNotIn(BODY_MARKER, visible)
            self.assertIsNone(record.exc_info)
            self.assertEqual(record.getMessage(), "catalog_adapter")
            self.assertEqual(record.api_method, "GET")
            self.assertEqual(record.api_route, ROUTE)
            self.assertIn(record.api_outcome, allowed_outcomes)

    def test_request_and_success_over_http(self):
        with stub_server(
            200, "application/json; charset=utf-8", json_body()
        ) as (server, base_url):
            adapter = CatalogAdapter(base_url, TOKEN, self.logger)
            result = adapter.get_product(PRODUCT_ID)
            self.assertEqual(result, Product(PRODUCT_ID, 129000, "VND"))
            self.assertEqual(server.seen, [{
                "method": "GET",
                "path": "/v1/products/sku%2001",
                "accept": "application/json",
                "authorization": "Bearer " + TOKEN,
            }])
        self.assertEqual(self.records[-1].api_outcome, "ok")
        self.assert_safe_logs()

    def test_invalid_data_over_http(self):
        with stub_server(
            200, "application/json", json_body(price_minor=BODY_MARKER)
        ) as (_, base_url):
            adapter = CatalogAdapter(base_url, TOKEN, self.logger)
            with self.assertRaises(CatalogProtocolError):
                adapter.get_product(PRODUCT_ID)
        self.assertEqual(self.records[-1].api_outcome, "invalid_response")
        self.assert_safe_logs()

    def test_status_mapping_without_implicit_retry(self):
        cases = [
            (404, ProductNotFound, "not_found"),
            (429, CatalogUnavailable, "unavailable"),
            (503, CatalogUnavailable, "unavailable"),
            (504, CatalogUnavailable, "unavailable"),
            (302, CatalogProtocolError, "unexpected_status"),
            (401, CatalogProtocolError, "unexpected_status"),
        ]
        for status, error_type, outcome in cases:
            with self.subTest(status=status):
                self.records.clear()
                fake = ScriptedGet(WireResponse(
                    status, "text/plain", BODY_MARKER.encode()
                ))
                with self.assertRaises(error_type):
                    self.adapter(fake).get_product(PRODUCT_ID)
                self.assertEqual(len(fake.calls), 1)
                self.assertEqual(self.records[-1].api_status, status)
                self.assertEqual(self.records[-1].api_outcome, outcome)
                self.assert_safe_logs()

    def test_timeout_and_transport_failure_are_distinct(self):
        cases = [
            (TransportTimeout, CatalogTimeout, "timeout"),
            (TransportFailure, CatalogUnavailable, "transport_error"),
        ]
        for transport_error, domain_error, outcome in cases:
            with self.subTest(outcome=outcome):
                self.records.clear()
                # Sentinel trong lỗi giả giúp phát hiện log nhầm exception.
                fake = ScriptedGet(error=transport_error(TOKEN + BODY_MARKER))
                with self.assertRaises(domain_error) as caught:
                    self.adapter(fake).get_product(PRODUCT_ID)
                self.assertEqual(len(fake.calls), 1)
                self.assertEqual(fake.calls[0]["timeout"], 0.25)
                self.assertNotIn(TOKEN, str(caught.exception))
                self.assertNotIn(BODY_MARKER, str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                self.assertEqual(self.records[-1].api_outcome, outcome)
                self.assert_safe_logs()

    def test_invalid_success_responses(self):
        missing_price = json.dumps({
            "id": PRODUCT_ID, "currency": "VND"
        }).encode()
        cases = [
            ("media-type", "text/plain", json_body()),
            ("utf8", "application/json", b"\xff"),
            ("json", "application/json", b'{"id":'),
            ("array", "application/json", b"[]"),
            ("null", "application/json", b"null"),
            ("missing-price", "application/json", missing_price),
            ("string-price", "application/json", json_body(price_minor="129000")),
            ("float-price", "application/json", json_body(price_minor=129000.0)),
            ("bool-price", "application/json", json_body(price_minor=True)),
            ("negative-price", "application/json", json_body(price_minor=-1)),
            ("wrong-id", "application/json", json_body(id="another-fixture")),
            ("currency", "application/json", json_body(currency="USD")),
            ("size", "application/json", b" " * (MAX_BODY + 1)),
        ]
        for label, content_type, body in cases:
            with self.subTest(case=label):
                self.records.clear()
                fake = ScriptedGet(WireResponse(200, content_type, body))
                with self.assertRaises(CatalogProtocolError):
                    self.adapter(fake).get_product(PRODUCT_ID)
                self.assertEqual(len(fake.calls), 1)
                self.assertEqual(self.records[-1].api_outcome, "invalid_response")
                self.assert_safe_logs()

    def test_zero_price_and_additive_field_are_valid(self):
        fake = ScriptedGet(WireResponse(
            200, "application/json", json_body(price_minor=0)
        ))
        result = self.adapter(fake).get_product(PRODUCT_ID)
        self.assertEqual(result, Product(PRODUCT_ID, 0, "VND"))
        self.assertFalse(hasattr(result, "internal_note"))
        self.assert_safe_logs()


if __name__ == "__main__":
    unittest.main()
```

Chạy trong thư mục chứa hai tệp ví dụ:

```bash
python -m unittest -v test_catalog_adapter.py
```

Một lượt chạy đạt phải đi qua cả các `subTest`, không chỉ trả được sản phẩm ở ca thành công. Các assertion với `server.seen` xác nhận đúng một yêu cầu theo mẫu mong đợi. Máy chủ trả được JSON nhưng adapter gửi sai path hoặc thiếu header vẫn làm ca kiểm thử thất bại.

Transport giả cố tình rất nhỏ: mỗi đối tượng đại diện cho một lần gọi dự kiến và các test kiểm tra số lần gọi. Khi mở rộng sang chuỗi nhiều lời gọi, nên dùng hàng đợi phản hồi và làm test thất bại khi có yêu cầu thừa, yêu cầu không khớp hoặc phản hồi dự kiến chưa được dùng. Một fake “gặp gì cũng trả 200” dễ che sai route, query hoặc số lần retry.

## 5. Timeout cần xác định, không cần chờ đợi ngẫu nhiên

Trong bộ kiểm thử trên, timeout được mô phỏng bằng việc ném `TransportTimeout` ngay tại ranh giới transport. Cách này kiểm tra được:

1. Adapter truyền cấu hình `0.25` xuống transport.
2. Adapter ánh xạ timeout thành `CatalogTimeout`, không nhầm với lỗi dữ liệu.
3. Không có retry ngoài hợp đồng.
4. Log và thông báo lỗi không chứa chuỗi lỗi transport.

Nó **chưa kiểm tra** thư viện HTTP có áp dụng timeout ở đúng các giai đoạn hay không. Đó là trách nhiệm của kiểm thử tích hợp cho transport cụ thể. Nếu ứng dụng phân biệt connect timeout, read timeout và deadline tổng thì cần thêm kiểu lỗi và ca kiểm thử tương ứng; không suy ra sự phân biệt đó từ một con số timeout duy nhất.

Không dùng `sleep(0.26)` ở máy chủ rồi khẳng định request với timeout `0.25` chắc chắn thất bại. Lịch CPU và tải CI khiến cách này dễ chập chờn. Phần lớn kiểm thử ánh xạ lỗi nên dùng lỗi giả xác định. Bất kỳ bài kiểm thử thời gian thực nào cũng cần giới hạn kết thúc, dọn tài nguyên và tách khỏi bộ kiểm thử nhanh nếu độ ổn định không đáp ứng yêu cầu.

Cũng không dùng việc gọi một địa chỉ mạng “có vẻ không tồn tại” làm mô phỏng timeout. Nó có thể thành lỗi DNS, lỗi kết nối tức thời hoặc phụ thuộc cấu hình mạng của nơi chạy.

## 6. Dùng bản ghi được phép mà không mang secret vào kho mã

Bản ghi là dữ liệu đầu vào của kiểm thử, không phải bằng chứng mặc định rằng được phép lưu mọi thứ nhìn thấy trên đường truyền. Trước khi sử dụng một bản ghi, cần có phạm vi cho phép rõ ràng: nguồn nào, tài khoản/môi trường nào, dữ liệu nào, ai được truy cập và được giữ trong bao lâu.

Ưu tiên fixture tổng hợp nếu nó thể hiện được hợp đồng. Nếu phải dùng bản ghi được phép, quy trình nên gồm:

1. **Chọn đúng phạm vi:** chỉ endpoint và tình huống cần kiểm tra. Không thu thập toàn bộ phiên làm việc hay dữ liệu của người không liên quan.
2. **Làm sạch trước khi lưu:** loại thông tin xác thực khỏi header, query, cookie, body yêu cầu và body phản hồi. Việc xóa sau khi đã commit không làm biến mất bản sao cũ.
3. **Giữ quan hệ dữ liệu bằng giá trị giả:** nếu `id` trong request phải khớp `id` trong response, thay chúng nhất quán. Không thay mọi giá trị bằng cùng một chuỗi khiến kiểm thử mất ý nghĩa.
4. **Giảm dữ liệu:** chỉ giữ phần đủ chứng minh hợp đồng. Bỏ header không liên quan; không lưu cookie, URL có thông tin ký hoặc nội dung tự do khi không cần thiết.
5. **Kiểm tra cả nội dung lẫn metadata:** tên file, chú thích, thông báo lỗi và lịch sử sửa đổi cũng có thể chứa dữ liệu cần loại bỏ. Chỉ tìm theo mẫu token không đủ để nhận diện mọi thông tin nhạy cảm.
6. **Ghi nguồn gốc và giới hạn:** phiên bản hợp đồng, ngày bản ghi được duyệt, nguồn cho phép lưu và người/nhóm phụ trách. Những tham chiếu này cũng phải phù hợp với người được xem kho mã.
7. **Phát lại ngoại tuyến:** tắt tự ghi mới và tắt đường mạng ngoài. Yêu cầu không khớp phải làm test thất bại, không tự chuyển sang gọi dịch vụ thật.

Ví dụ dưới đây là **fixture tổng hợp**, không phải dữ liệu thu từ nhà cung cấp. Cấu trúc chỉ minh họa thông tin cần có; đây không phải định dạng cassette của một thư viện cụ thể.

```json
{
  "fixture_source": "synthetic",
  "contract_revision": "catalog-v1-teaching",
  "request": {
    "method": "GET",
    "path": "/v1/products/sku%2001",
    "headers": {
      "Accept": "application/json",
      "Authorization": "<REDACTED>"
    }
  },
  "response": {
    "status": 200,
    "headers": {"Content-Type": "application/json"},
    "body": {
      "id": "sku 01",
      "price_minor": 129000,
      "currency": "VND"
    }
  }
}
```

`<REDACTED>` không phải token để gửi đi. Khi replay, chuẩn hóa trường nhạy cảm về dấu thay thế trước khi so khớp hoặc bỏ giá trị bí mật ra khỏi khóa matcher; đồng thời giữ kiểm thử riêng rằng adapter có gửi đúng header xác thực bằng **token giả**. Nếu chỉ bỏ qua toàn bộ header mà không kiểm tra bổ sung, test có thể vẫn đạt khi adapter quên `Authorization`.

Matcher nên nghiêm ở phương thức, đường dẫn, query có ý nghĩa, media type và body hợp đồng. Không nên nghiêm ở các giá trị biến động không liên quan như ngày giờ của máy chủ. Tuy nhiên, đừng xóa một trường chỉ vì nó biến động nếu chính trường đó ảnh hưởng nghiệp vụ hoặc xác thực. Với timestamp hoặc mã định danh cần giữ, dùng giá trị giả cố định và giữ đúng quan hệ giữa các trường.

Timeout không có status/body HTTP để ghi lại như một response thông thường. Với bộ phát lại hỗ trợ kịch bản lỗi, mô tả outcome timeout và cho replayer ném lỗi tại ranh giới transport. Nếu công cụ chỉ phát lại phản hồi HTTP thì dùng transport giả bổ sung, thay vì gán timeout thành HTTP 504.

Khi hợp đồng thay đổi, không cập nhật bản ghi chỉ để test xanh. Trước hết xác định thay đổi nào được phép, cập nhật kỳ vọng của ứng dụng, rồi duyệt fixture mới. Bản ghi của phiên bản cũ vẫn có thể phát lại hoàn hảo trong khi tích hợp thật đã không còn tương thích.

## 7. Loại bỏ secret khỏi log là một hợp đồng có thể kiểm tra

Cách phòng ngừa chính trong ví dụ là **không đưa dữ liệu nhạy cảm vào sự kiện log ngay từ đầu**. Mỗi sự kiện chỉ có:

```text
message       = catalog_adapter
api_method    = GET
api_route     = /v1/products/{id}
api_outcome   = một giá trị nội bộ đã quy định
api_status    = mã HTTP, hoặc 0 nếu chưa có phản hồi
```

Route mẫu vẫn hữu ích để tổng hợp lỗi nhưng không chứa mã sản phẩm. Với hệ thống có tracing, có thể thêm mã tương quan do ứng dụng sinh và được kiểm soát; không dùng token hoặc toàn bộ header do bên ngoài gửi làm mã tương quan.

Không chỉ bảo vệ header `Authorization`. Các vị trí thường bị bỏ sót gồm:

- Cookie, API key trong query và URL đã ký.
- Body yêu cầu/phản hồi, kể cả body lỗi được gửi về cùng status 4xx hoặc 5xx.
- `str(exception)`, traceback, object request/response và thuộc tính `extra` của log có cấu trúc.
- Access log, middleware ghi request, debug log của HTTP client, trace span và báo cáo lỗi tự động.
- Assertion thất bại và hiện vật CI. Công cụ kiểm thử có thể in giá trị nhận được khi so sánh thất bại.

Vì vậy, toàn bộ ví dụ dùng token và dữ liệu giả. Bắt được log của adapter không có nghĩa là đã kiểm chứng mọi logger của tiến trình. Khi tích hợp vào ứng dụng web, CLI hay tác vụ nền, cần kiểm tra thêm cấu hình log của các lớp bao quanh, tắt debug HTTP không cần thiết và chỉ cho phép trường an toàn đi ra các sink vận hành.

Các sentinel `TOKEN` và `BODY_MARKER` giúp test phát hiện việc vô tình thêm `logger.info(headers)` hoặc `logger.exception(...)`. Chúng không chứng minh rằng mọi secret có hình dạng khác đều được che. Kết hợp assertion với thiết kế danh sách cho phép và kiểm tra các điểm ghi log là cách chắc chắn hơn việc chỉ thêm một biểu thức chính quy thay chuỗi.

Nếu ứng dụng bắt buộc phải ghi một tập dữ liệu có cấu trúc, hãy tạo **bản sao đã lọc** theo schema an toàn trước khi ghi. Không sửa trực tiếp request đang gửi và không đưa bản gốc vào trường `extra` khác. Bộ lọc log có thể là lớp bảo vệ bổ sung, nhưng không nên là nơi duy nhất chịu trách nhiệm che secret.

## 8. Đưa kiểm thử vào quy trình phát triển và phát hành

Bộ kiểm thử adapter nên chạy cùng kiểm thử của ứng dụng trước khi đóng gói hoặc phát hành. Dù ứng dụng là CLI, dịch vụ web WSGI/ASGI hay worker nền, ranh giới kiểm thử vẫn là adapter và transport của nó.

Một quy trình gọn gồm:

1. Kiểm thử logic nghiệp vụ bằng giao diện adapter giả, không phụ thuộc JSON của nhà cung cấp.
2. Kiểm thử adapter bằng ma trận phản hồi, lỗi giả và HTTP loopback như bài này.
3. Nếu dùng bản ghi được phép, kiểm tra nguồn gốc, việc làm sạch và replay không có đường gọi ra ngoài.
4. Chỉ đưa bước xác minh với nhà cung cấp vào quy trình riêng khi đã có quyền và môi trường phù hợp. Không biến việc thiếu fixture trong CI thành hành vi gọi thật.

Trong CI, nên chạy bộ test trong môi trường không có credential thật và chặn mạng ngoài bằng cơ chế của môi trường chạy. Chặn mạng là lớp bổ sung cho ràng buộc loopback trong transport minh họa, không phải thay thế việc cấu hình replay an toàn. Chỉ cho phép loopback khi cần chạy máy chủ mẫu.

Dùng cổng động, logger riêng và cleanup có `finally` để các lần chạy không ảnh hưởng nhau. Khi dùng fixture ghi trên đĩa, không để các test song song cùng sửa một cassette. Bản ghi dùng để replay phải là đầu vào chỉ đọc; cập nhật fixture là một thay đổi có duyệt, không phải tác dụng phụ bình thường của test.

### Đọc lỗi kiểm thử theo ranh giới

| Dấu hiệu thất bại | Cần kiểm tra trước |
|---|---|
| `server.seen` khác kỳ vọng | Method, mã hóa path, header bắt buộc, số lần gọi |
| Kỳ vọng `Product` nhưng nhận `CatalogProtocolError` | Media type, JSON, kiểu dữ liệu, đơn vị tiền, mã sản phẩm |
| Kỳ vọng timeout nhưng nhận lỗi kết nối | Fake có ném đúng loại lỗi không; transport có ánh xạ lỗi riêng không |
| Sentinel xuất hiện trong log | Chỗ ghi message, `extra`, `exc_info`, debug HTTP và lớp bao quanh |
| Replay không tìm thấy fixture | Hợp đồng thật sự đổi hay matcher đang so giá trị biến động |
| Chỉ lỗi khi chạy toàn bộ suite | Cổng cố định, logger toàn cục, fixture bị sửa hoặc tài nguyên chưa dọn |

Không nới matcher, bỏ assertion hay tăng timeout tùy tiện chỉ để che thất bại. Mỗi thay đổi kỳ vọng cần có lý do liên quan đến hợp đồng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mock `get_product()` để trả sẵn `Product`, rồi gọi đó là kiểm thử hợp đồng | Adapter không chạy nên sai path, header hay parser vẫn không bị phát hiện | Giữ `CatalogAdapter` thật; chỉ thay `get` bằng `ScriptedGet` hoặc dùng `stub_server`, rồi đối chiếu yêu cầu và kết quả |
| Chỉ dùng phản hồi HTTP 504 để kiểm thử timeout | 504 có status HTTP, còn timeout client đi qua nhánh exception; ánh xạ `TransportTimeout` có thể đang hỏng | Giữ 504 trong nhóm `CatalogUnavailable`; thêm fake ném `TransportTimeout`, kiểm tra `CatalogTimeout`, timeout cấu hình và đúng một lần gọi |
| Chấp nhận giá bằng `isinstance(value, int)` hoặc ép `int(value)` | Boolean cũng là `int` trong Python; chuỗi/số thực có thể bị biến thành giá hợp lệ ngoài hợp đồng | Kiểm tra `type(value) is int` và `value >= 0`; thêm ca `True`, `"129000"`, `129000.0`, `-1` để xác nhận từ chối |
| Chỉ tìm token trong message log, bỏ qua `extra` và traceback | Dữ liệu nhạy cảm vẫn có thể tới sink qua thuộc tính `LogRecord` hoặc lỗi gốc | Dùng danh sách trường cho phép; kiểm tra cả `record.__dict__`, `exc_info` và thông báo lỗi với sentinel giả như `assert_safe_logs()` |
| Replay tự ghi mới hoặc gọi mạng thật khi thiếu fixture | Test phụ thuộc mạng và có thể lưu dữ liệu ngoài phạm vi cho phép | Chạy replay ngoại tuyến, tắt tự ghi và chặn mạng ngoài; yêu cầu không khớp phải làm test thất bại để duyệt fixture riêng |
| Matcher bỏ qua cả path và toàn bộ header để test dễ xanh | Request sai endpoint hoặc thiếu xác thực vẫn khớp một response hợp lệ | So chính xác method/path và header nghiệp vụ; chỉ chuẩn hóa trường nhạy cảm, đồng thời có test header `Authorization` bằng token giả |
| Máy chủ dùng cổng cố định, logger dùng chung, không dọn tài nguyên | Các lượt chạy song song tranh cổng hoặc lẫn record; lỗi chỉ xuất hiện khi chạy cả suite | Dùng cổng `0`, logger riêng, `finally` gọi shutdown/close/join và cleanup handler như bộ test mẫu |

## Bài thực hành

Chỉ sử dụng hai tệp minh họa và dữ liệu tổng hợp. Không ghi phiên làm việc thật hoặc đưa credential thật vào bài.

Mỗi bài có thể giải độc lập bằng các lớp hỗ trợ ở mục 4; không cần kết quả của bài trước.

1. **Phản hồi hợp lệ có trường bổ sung:** Dùng `WireResponse(200, "application/json", json_body(price_minor=0, category="fixture-category"))` cho `PRODUCT_ID`. Viết test xác nhận kết quả là `Product(PRODUCT_ID, 0, "VND")`, không có thuộc tính `category` hoặc `internal_note`, gọi transport đúng một lần và log an toàn.
2. **Ba phản hồi sai độc lập:** Tạo ba ca 200 từ dữ liệu chuẩn: xóa trường `id`; đặt `price_minor` thành JSON `null`; hoặc để content type rỗng trong `WireResponse`. Với mỗi ca, yêu cầu `CatalogProtocolError`, đúng một lời gọi và outcome `invalid_response`; các ca phải có nhãn riêng để nhận diện khi thất bại.
3. **Lỗi transport không rò dữ liệu:** Dùng hai fake độc lập ném `TransportTimeout(TOKEN + BODY_MARKER)` và `TransportFailure(TOKEN + BODY_MARKER)`, timeout cấu hình `0.25`. Viết bảng kỳ vọng lỗi nghiệp vụ/outcome và assertion cho số lần gọi, giá trị timeout, thông báo lỗi và log. Không dùng `sleep` hoặc kết nối mạng.
4. **Hàng rào loopback trước khi mở kết nối:** Truyền đúng chuỗi `http://catalog.example.invalid/v1/products/sku`, header chỉ có token giả và timeout `0.25` vào `lab_get`. Viết test kỳ vọng `TransportFailure` và chứng minh `build_opener` chưa được gọi bằng mock tại tên `catalog_adapter.build_opener`. Không thử DNS hay mở kết nối ngoài.
5. **Thiết kế replay tổng hợp:** Với fixture JSON ở mục 6, viết bảng matcher và tiêu chí nghiệm thu gồm một request hợp lệ, một request sai method, một request sai path, một lần gọi thừa và một lần gọi dự kiến chưa dùng. Nêu cách chuẩn hóa `Authorization`, kiểm thử bổ sung bằng token giả, chính sách không khớp và metadata tối thiểu nếu sau này thay fixture tổng hợp bằng bản ghi được phép. Không thu thập bản ghi mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tạo `fake = ScriptedGet(WireResponse(200, "application/json", json_body(price_minor=0, category="fixture-category")))`, gọi `result = self.adapter(fake).get_product(PRODUCT_ID)`. Dùng `assertEqual(result, Product(PRODUCT_ID, 0, "VND"))`, `assertFalse(hasattr(result, "category"))`, `assertFalse(hasattr(result, "internal_note"))`, `assertEqual(len(fake.calls), 1)` và `self.assert_safe_logs()`. Giá 0 hợp lệ vì là số nguyên không âm; adapter chỉ tạo ba trường nghiệp vụ nên không chuyển trường bổ sung vào kết quả hay log.
2. Tạo body thiếu `id` bằng `json.dumps({"price_minor": 129000, "currency": "VND"}).encode()`, body có `null` bằng `json_body(price_minor=None)` và ca media type bằng `WireResponse(200, "", json_body())`. Duyệt các ca có nhãn `missing-id`, `null-price`, `missing-media-type` bằng `subTest`; tạo fake riêng và xóa record cũ ở đầu mỗi ca. Sau `assertRaises(CatalogProtocolError)`, xác nhận `len(fake.calls) == 1`, record cuối có `api_outcome == "invalid_response"` và gọi `assert_safe_logs()`. Thiếu mã không đủ tạo `Product`; `null` không phải số nguyên; media type rỗng không được suy đoán từ body. Boolean, số thực và chuỗi số cũng không được ép kiểu ngầm, như ma trận có sẵn ở mục 4.
3. Bảng kỳ vọng là `TransportTimeout → CatalogTimeout / timeout`, `TransportFailure → CatalogUnavailable / transport_error`. Mỗi ca tạo `ScriptedGet(error=loai_loi(TOKEN + BODY_MARKER))`, bắt đúng lỗi nghiệp vụ rồi kiểm tra `len(fake.calls) == 1`, `fake.calls[0]["timeout"] == 0.25`, hai sentinel không nằm trong `str(caught.exception)` và `caught.exception.__suppress_context__` là `True`. Xác nhận outcome đúng, `api_status == 0` rồi gọi `assert_safe_logs()`. Kết quả chứng minh cách adapter phản ứng với lỗi xác định và truyền cấu hình, không chứng minh độ chính xác thời gian của HTTP client; HTTP 504 vẫn là ca phản hồi riêng.
4. Có thể thêm phương thức sau vào lớp test. Mock chỉ để xác nhận luồng bị chặn trước khi tạo opener, không để tạo kết nối giả ra ngoài:

   ```python
   def test_non_loopback_stops_before_opener(self):
       from unittest.mock import patch
       from catalog_adapter import lab_get

       with patch("catalog_adapter.build_opener") as opener:
           with self.assertRaises(TransportFailure):
               lab_get(
                   "http://catalog.example.invalid/v1/products/sku",
                   {"Authorization": "Bearer " + TOKEN},
                   0.25,
               )
           opener.assert_not_called()
   ```

   Điều kiện hostname bị từ chối trước khi tạo request/opener nên test không cần DNS, máy chủ thật hay chờ timeout. Kiểm thử này chỉ xác nhận hàng rào của transport thực hành, không đánh giá cấu hình mạng triển khai.
5. Matcher so chính xác `GET`, `/v1/products/sku%2001`, không có query ngoài hợp đồng và `Accept: application/json`; response giữ media type cùng các trường nghiệp vụ. Chuẩn hóa **bản sao** giá trị `Authorization` thành `<REDACTED>` để so fixture, không sửa request đang gửi. Test HTTP bằng token giả vẫn phải xác nhận `Authorization == "Bearer " + TOKEN`, tránh việc bỏ qua toàn bộ header. Request hợp lệ tiêu thụ đúng một mục; sai method/path hoặc gọi thừa phải thất bại ngay, còn mục dự kiến chưa dùng phải làm bước kết thúc thất bại. Không tự ghi hoặc gọi thật khi không khớp. Nếu dùng bản ghi được phép, cần phiên bản hợp đồng, ngày duyệt, phạm vi/nguồn cho phép và nhóm phụ trách phù hợp quyền xem kho mã, cùng quy trình làm sạch trước khi lưu. Các yêu cầu này giữ replay có ý nghĩa và không biến một test thiếu fixture thành việc thu thập dữ liệu mới.

</details>

## Câu hỏi tự kiểm tra

1. Kiểm thử nghiệp vụ với mock trả `Product` khác kiểm thử hợp đồng adapter ở ranh giới nào?
2. Vì sao máy chủ mẫu trả dữ liệu đúng chưa chứng minh nhà cung cấp đang tuân thủ hợp đồng?
3. Điều gì thay đổi khi thay `type(value) is int` bằng `isinstance(value, int)` trong kiểm tra giá?
4. Vì sao timeout giả không chứng minh timeout của transport là một deadline tổng?
5. `from None` có đủ để bảo đảm không có secret trong mọi log của ứng dụng không?
6. Khi một trường response mới xuất hiện, khi nào nên chấp nhận và khi nào phải báo sai hợp đồng theo ví dụ này?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mock trả `Product` thay cả adapter, chỉ giúp kiểm tra nghiệp vụ sử dụng giao diện đó. Kiểm thử hợp đồng giữ adapter thật và kiểm tra việc tạo HTTP, đọc/kiểm tra JSON, ánh xạ lỗi và log; vì thế mới phát hiện sai sót tại ranh giới tích hợp.
2. Máy chủ mẫu chỉ phát lại giả định hoặc fixture của nhóm phát triển. Nó có thể vẫn đúng với hợp đồng cũ dù nhà cung cấp đã thay đổi; xác minh phía nhà cung cấp cần quy trình và quyền riêng, không suy ra từ test ngoại tuyến.
3. `isinstance(True, int)` trả `True` vì `bool` kế thừa `int`; giá JSON `true` có thể lọt qua. Kiểm tra kiểu chính xác giữ đúng yêu cầu giá là số nguyên không âm và không phải boolean.
4. Fake chỉ chứng minh adapter nhận đúng loại lỗi và truyền đúng tham số. Nó không chạy các giai đoạn kết nối/đọc của thư viện, không đo tổng thời gian hoặc retry ở lớp khác; deadline tổng phải được đặc tả và kiểm thử riêng.
5. Không. `from None` chỉ ẩn chuỗi nguyên nhân khi trình bày traceback thông thường, không xóa exception hoặc ngăn middleware/HTTP debug ghi request. Phải giới hạn trường log, kiểm tra record và cấu hình các sink/lớp bao quanh bằng dữ liệu giả.
6. Trường mới không bắt buộc, không đổi ý nghĩa ba trường hiện có được bỏ qua và không tự đưa vào `Product`. Thiếu/đổi kiểu trường bắt buộc, sai mã/tiền tệ hoặc giá ngoài miền phải bị từ chối; chấp nhận trường bổ sung không có nghĩa là nới mọi ràng buộc schema.

</details>

## Checklist trước khi xuất bản

- [ ] Ma trận nêu rõ method, path, header bắt buộc, schema và các lỗi nghiệp vụ của adapter.
- [ ] Ca HTTP loopback kiểm tra chính xác path mã hóa, header bằng token giả và đúng một yêu cầu.
- [ ] Không test nào thay toàn bộ adapter bằng mock rồi coi đó là bằng chứng kiểm thử hợp đồng.
- [ ] Có ca riêng cho timeout exception và HTTP 504 với kỳ vọng lỗi/outcome khác nhau.
- [ ] Có ca media type sai, JSON sai, trường thiếu, kiểu sai và body vượt giới hạn.
- [ ] Giá 0 và trường bổ sung được chấp nhận; boolean, số thực, chuỗi số và giá âm bị từ chối.
- [ ] Assertion kiểm tra sentinel vắng mặt trong message, `LogRecord` và thông báo lỗi; log không có `exc_info`.
- [ ] Bộ test chỉ có dữ liệu tổng hợp hoặc bản ghi đã được phép/làm sạch trước khi lưu, không dùng credential thật.
- [ ] Replay tắt tự ghi và đường mạng ngoài; sai matcher, gọi thừa hoặc chưa dùng hết kỳ vọng đều làm test thất bại.
- [ ] Máy chủ dùng cổng động và loopback; logger riêng cùng cleanup tránh rò tài nguyên hoặc lẫn trạng thái giữa các test.

## Ghi nhớ

Khi các điều kiện trên được giữ rõ ràng, kiểm thử hợp đồng trở thành một hàng rào thực dụng: thay đổi thư viện HTTP, refactor adapter hay nâng phiên bản ứng dụng đều không được âm thầm làm sai dữ liệu nghiệp vụ, đổi cách phân loại lỗi hoặc đưa secret vào log.

## Tài liệu tham khảo

- [Python: unittest](https://docs.python.org/3/library/unittest.html): Tra cứu `TestCase`, assertion, `subTest` và cleanup để xây dựng bộ kiểm thử hợp đồng độc lập.
- [Python: urllib.request](https://docs.python.org/3/library/urllib.request.html): Tra cứu `Request`, opener, proxy, redirect và tham số timeout của transport minh họa.
- [Python: logging](https://docs.python.org/3/library/logging.html): Tra cứu `LogRecord`, `extra`, handler và `exc_info` khi kiểm chứng các trường có thể tới log.
- [OWASP: Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Tra cứu dữ liệu nên loại khỏi log, kiểm soát quyền truy cập và kiểm thử an toàn của dấu vết vận hành.
