# Chọn Requests hoặc HTTPX, chế độ đồng bộ hoặc bất đồng bộ và ranh giới adapter cho dịch vụ ngoài

> **Trọng tâm bài học:** Tách quyết định chọn Requests hay HTTPX khỏi quyết định chạy đồng bộ hay bất đồng bộ để tích hợp API đúng với mô hình thực thi của ứng dụng. **Nguyên tắc cốt lõi:** Giữ URL, schema và ngoại lệ của nhà cung cấp trong adapter; nghiệp vụ chỉ nhận dữ liệu và lỗi theo hợp đồng nội bộ, còn client phải có chủ sở hữu vòng đời rõ ràng.

## Mục tiêu học tập

- Phân biệt Requests, HTTPX đồng bộ và HTTPX bất đồng bộ theo cách chờ I/O và nơi gọi hàm.
- Lựa chọn client cho CLI, web handler hoặc worker dựa trên nền mã, mô hình thực thi và tải dự kiến.
- Thiết kế hai port sync/async cùng chia sẻ mô hình dữ liệu nhưng không rò rỉ `Response` hay ngoại lệ thư viện vào nghiệp vụ.
- Chuyển đổi status HTTP và dữ liệu JSON thành kết quả hoặc lỗi nội bộ, phân biệt hết hàng với chưa biết trạng thái.
- Kiểm chứng adapter bằng HTTP giả và xác định trách nhiệm quản lý client, timeout, giới hạn đồng thời và retry.

Một ứng dụng Python có thể cần lấy tồn kho từ đối tác, tra cứu vận chuyển hoặc đồng bộ dữ liệu với hệ thống khác. Đoạn mã gửi HTTP thường ngắn, nhưng quyết định đặt nó ở đâu và cho nó chạy theo cách nào sẽ ảnh hưởng đến khả năng kiểm thử, thời gian phản hồi và cách ứng dụng chịu lỗi.

Bài này tập trung vào ba quyết định gắn với việc xây dựng và phát hành ứng dụng Python:

- Chọn Requests hay HTTPX theo nhu cầu và nền mã hiện có.
- Chọn đồng bộ hay bất đồng bộ theo mô hình thực thi của CLI, dịch vụ web hoặc worker nền.
- Đặt ranh giới adapter để nghiệp vụ không phụ thuộc trực tiếp vào URL, JSON và ngoại lệ của nhà cung cấp.

Các ví dụ dùng Python 3.11 trở lên. API kho hàng trong bài là hợp đồng giả định để học thiết kế, không phải dịch vụ thật. Các tên tệp trong code chỉ là cách tổ chức ví dụ khi người học đưa chúng vào một dự án.

## 1. Tách lựa chọn thư viện khỏi lựa chọn mô hình thực thi

Hai câu hỏi sau khác nhau:

1. **Dùng thư viện HTTP nào?** Đây là lựa chọn về giao diện lập trình, khả năng tích hợp, công cụ kiểm thử và chi phí bảo trì.
2. **Chờ I/O bằng cách nào?** Đây là lựa chọn về luồng thực thi: chặn thread hiện tại hay nhường quyền cho event loop trong lúc chờ mạng.

| Phương án | Cách gọi chính | Khi đang chờ mạng |
| --- | --- | --- |
| Requests | `requests.Session().get(...)` | Chặn thread gọi hàm |
| HTTPX đồng bộ | `httpx.Client().get(...)` | Chặn thread gọi hàm |
| HTTPX bất đồng bộ | `await httpx.AsyncClient().get(...)` | Có thể nhường event loop cho tác vụ khác |

Requests cung cấp API đồng bộ. HTTPX có cả API đồng bộ và bất đồng bộ. Vì vậy, đổi từ Requests sang HTTPX chưa tự biến một ứng dụng thành bất đồng bộ. Tài liệu [Requests về I/O chặn](https://requests.readthedocs.io/en/stable/user/advanced/#blocking-or-non-blocking) và [HTTPX về async](https://www.python-httpx.org/async/) mô tả hai mô hình này.

Bất đồng bộ cũng không làm một API đối tác xử lý nhanh hơn. Lợi ích chính xuất hiện khi ứng dụng có nhiều công việc có thể tiếp tục trong thời gian một lời gọi đang chờ I/O. Công việc nặng CPU, như nén ảnh hoặc tính toán dài, cần một chiến lược khác; chỉ thêm `async def` không giải quyết được.

## 2. Chọn phương án theo tải và ứng dụng hiện có

### 2.1. Khi Requests là lựa chọn hợp lý

Ưu tiên Requests nếu dự án đã dùng ổn định, nhóm quen công cụ kiểm thử của nó và luồng nghiệp vụ chủ yếu đồng bộ. Một CLI lấy một báo cáo mỗi lần chạy không cần thêm event loop chỉ để gọi một endpoint.

Một web handler đồng bộ hoặc một worker hàng đợi xử lý từng job cũng có thể dùng Requests. Khi đó, cần tính số thread hoặc process bị giữ trong thời gian chờ đối tác, thay vì giả định rằng một lời gọi HTTP không tiêu tốn năng lực phục vụ.

### 2.2. Khi HTTPX đồng bộ phù hợp

HTTPX đồng bộ phù hợp với luồng đồng bộ khi nhóm muốn sử dụng hệ sinh thái HTTPX, cấu hình client tập trung hoặc công cụ transport để kiểm thử. Việc có sẵn cả hai API có thể thuận lợi cho một hệ thống có nhiều loại tiến trình, nhưng chuyển từ giao diện đồng bộ sang bất đồng bộ vẫn là thay đổi hợp đồng gọi hàm.

Không nên di chuyển thư viện chỉ vì nhận định chung rằng một thư viện “nhanh hơn”. Hãy đo với kiểu tải thật: số endpoint, độ trễ đối tác, mức tái sử dụng kết nối, số worker và chi phí retry.

### 2.3. Khi HTTPX bất đồng bộ phù hợp

Cân nhắc `AsyncClient` khi đường gọi đã chạy trên event loop, chẳng hạn handler bất đồng bộ trong dịch vụ ASGI, hoặc một worker async cần chờ nhiều dịch vụ độc lập. Toàn bộ đường I/O liên quan cũng cần phù hợp; gọi HTTP async rồi chạy truy vấn cơ sở dữ liệu đồng bộ dài trên event loop vẫn gây nghẽn.

| Tình huống | Điểm xuất phát hợp lý | Điều cần kiểm tra |
| --- | --- | --- |
| CLI gọi một vài API tuần tự | Requests hoặc HTTPX đồng bộ | Timeout, mã thoát và thông báo lỗi |
| Ứng dụng WSGI đồng bộ | Client đồng bộ | Công suất worker khi đối tác chậm |
| Handler ASGI bất đồng bộ | HTTPX bất đồng bộ | Không còn I/O chặn trong đường gọi |
| Worker nền đồng bộ | Client đồng bộ | Giới hạn số job đồng thời và retry của hàng đợi |
| Tổng hợp nhiều nguồn độc lập | Có thể dùng async | Giới hạn đồng thời, deadline và chính sách lỗi từng phần |
| SDK đối tác chỉ hỗ trợ đồng bộ | Giữ đồng bộ hoặc cô lập lời gọi | Chi phí thread pool và khả năng thay SDK |

Nhãn WSGI hoặc ASGI chưa đủ để quyết định mọi thứ. Cần biết hàm đang chạy trên event loop hay trong thread pool và framework xử lý hàm đồng bộ ra sao.

### 2.4. Bẫy “bọc Requests bằng async”

```python
import requests

async def load_stock_badly():
    # Vẫn chặn thread chạy event loop trong thời gian chờ mạng.
    return requests.get(
        "https://warehouse.example/v1/availability",
        params={"sku": "SKU-001"},
        timeout=(1.0, 2.0),
    ).json()
```

Hàm được khai báo bất đồng bộ nhưng lời gọi bên trong vẫn đồng bộ. Cách sửa thường là dùng `AsyncClient` rồi `await` thao tác mạng. Nếu buộc phải giữ SDK đồng bộ, có thể chuyển lời gọi sang thread pool có giới hạn. Đây là cầu nối có chi phí: hủy coroutine đang chờ không đảm bảo dừng được lời gọi mạng đã chạy trong thread, nên timeout ở client vẫn cần thiết.

## 3. Adapter là ranh giới giữa nghiệp vụ và nhà cung cấp

Giả sử nghiệp vụ cần biết một mã hàng còn bao nhiêu sản phẩm. Nghiệp vụ không cần biết số lượng nằm trong trường `available`, được trả bởi `/v1/availability` hay được xác thực bằng Bearer token.

Có thể tổ chức sự phụ thuộc như sau:

```mermaid
flowchart TD
    entry["CLI, web handler hoặc background job"] --> service["Dịch vụ ứng dụng"]
    service --> port["StockGateway hoặc AsyncStockGateway"]
    adapter["Adapter kho hàng đối tác"] -. "Hiện thực hợp đồng" .-> port
    adapter --> client["Requests Session hoặc HTTPX Client"]
    client --> api["HTTP API của đối tác"]
    root["Composition root sở hữu vòng đời client"] --> client
    root -. "Truyền adapter vào dịch vụ" .-> service
```

Mũi tên liền biểu diễn sự phụ thuộc hoặc quyền sở hữu, không phải thứ tự trả kết quả HTTP. Mũi tên nét đứt chỉ quan hệ hiện thực hợp đồng và lắp ghép phụ thuộc: nghiệp vụ biết port, không import adapter cụ thể.

Dịch vụ ứng dụng nhận một đối tượng đáp ứng hợp đồng. Chỗ khởi tạo ứng dụng, thường gọi là *composition root*, quyết định nối hợp đồng đó với adapter thật hay adapter giả.

| Trách nhiệm | Vị trí phù hợp |
| --- | --- |
| Quyết định số lượng đặt mua hợp lệ | Nghiệp vụ hoặc dịch vụ ứng dụng |
| Quyết định có cho dùng dữ liệu cache cũ hay không | Chính sách nghiệp vụ, có thông tin độ cũ rõ ràng |
| Chọn endpoint, tên tham số và trường JSON | Adapter của nhà cung cấp |
| Đổi lỗi mạng, HTTP và schema thành lỗi ứng dụng | Adapter |
| Gắn xác thực, timeout và cấu hình kết nối | Lớp tích hợp và nơi khởi tạo client |
| Mở, tái sử dụng và đóng client | Thành phần sở hữu vòng đời client |
| Quyết định retry nào an toàn cho thao tác nghiệp vụ | Chính sách tích hợp, dựa trên ý nghĩa thao tác |

Adapter trong kiến trúc này khác với `requests.adapters.HTTPAdapter`. Cái thứ nhất chuyển ngôn ngữ của nhà cung cấp thành ngôn ngữ ứng dụng; cái thứ hai là thành phần transport của Requests. Chúng có thể cùng tồn tại nhưng không thay thế nhau.

Một lớp chỉ bọc lại `get(url, **kwargs)` rồi trả nguyên `Response` chưa tạo ra ranh giới hữu ích. Nếu dịch vụ nghiệp vụ vẫn gọi `.json()` hoặc bắt `httpx.ReadTimeout`, kiến thức về nhà cung cấp vẫn bị rò rỉ ra ngoài.

## 4. Định nghĩa hợp đồng bên ngoài trước khi viết adapter

Ví dụ học tập dùng hợp đồng sau:

- Host cố định do cấu hình triển khai cung cấp: `https://warehouse.example`.
- Thao tác đọc: `GET /v1/availability?sku=SKU-001`.
- Header xác thực: `Authorization: Bearer <token>`.
- Phản hồi thành công phải có mã `200` và một đối tượng JSON.
- `sku` trong phản hồi phải khớp mã được hỏi.
- `available` phải là số nguyên không âm, tính theo sản phẩm.
- `404` nghĩa là nhà cung cấp không biết mã hàng; khác với tồn kho bằng `0`.
- `401` hoặc `403` nghĩa là yêu cầu bị từ chối về quyền truy cập.
- `429` nghĩa là vượt hạn mức; `5xx` nghĩa là phía đối tác đang không phục vụ được yêu cầu.

Ví dụ thành công:

```json
{
  "sku": "SKU-001",
  "available": 12
}
```

Các quy ước trên là dữ kiện của ví dụ, không phải ý nghĩa bắt buộc của mọi API. Chẳng hạn, một nhà cung cấp khác có thể dùng `404` để báo sai endpoint. Adapter phải dựa trên tài liệu hợp đồng cụ thể, không chỉ dựa trên tên mã HTTP.

Việc tách `404`, số lượng `0` và lỗi không kết nối được rất quan trọng. Nếu mọi lỗi đều được đổi thành `0`, ứng dụng sẽ đưa ra quyết định nghiệp vụ từ một sự cố kỹ thuật.

## 5. Hợp đồng nội bộ và chuyển đổi dữ liệu

Đặt phần dưới trong mô-đun ví dụ `stock_contract.py`. Mô-đun này chỉ dùng thư viện chuẩn, không import Requests hay HTTPX.

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Stock:
    sku: str
    available: int


class StockError(Exception):
    """Lỗi đã được chuẩn hóa tại ranh giới kho hàng."""


class UnknownSku(StockError):
    pass


class StockUnavailable(StockError):
    pass


class StockTimeout(StockUnavailable):
    pass


class StockRateLimited(StockUnavailable):
    pass


class StockRejected(StockError):
    pass


class StockProtocolError(StockError):
    pass


class StockGateway(Protocol):
    def get_stock(self, sku: str) -> Stock:
        pass


class AsyncStockGateway(Protocol):
    async def get_stock(self, sku: str) -> Stock:
        pass


def check_status(status_code: int) -> None:
    if status_code == 200:
        return
    if status_code == 404:
        raise UnknownSku("Nhà cung cấp không biết mã hàng")
    if status_code in (401, 403):
        raise StockRejected("Yêu cầu kho hàng bị từ chối quyền truy cập")
    if status_code == 429:
        raise StockRateLimited("Đã vượt hạn mức kho hàng")
    if 500 <= status_code <= 599:
        raise StockUnavailable("Kho hàng tạm thời không phục vụ được")
    raise StockProtocolError(f"Mã HTTP ngoài hợp đồng: {status_code}")


def parse_stock(payload: object, expected_sku: str) -> Stock:
    if not isinstance(payload, dict):
        raise StockProtocolError("Phản hồi phải là một đối tượng JSON")
    if payload.get("sku") != expected_sku:
        raise StockProtocolError("Mã hàng trong phản hồi không khớp")

    available = payload.get("available")
    # bool là lớp con của int trong Python; hợp đồng không chấp nhận bool.
    if type(available) is not int or available < 0:
        raise StockProtocolError("Số lượng phải là số nguyên không âm")

    return Stock(sku=expected_sku, available=available)


def enough_stock(stock: Stock, requested: int) -> bool:
    if type(requested) is not int or requested <= 0:
        raise ValueError("Số lượng yêu cầu phải là số nguyên dương")
    return stock.available >= requested


def can_fulfil(gateway: StockGateway, sku: str, requested: int) -> bool:
    return enough_stock(gateway.get_stock(sku), requested)


async def can_fulfil_async(
    gateway: AsyncStockGateway, sku: str, requested: int
) -> bool:
    return enough_stock(await gateway.get_stock(sku), requested)
```

`Protocol` diễn đạt giao diện dựa trên cấu trúc: adapter có phương thức phù hợp thì có thể đáp ứng hợp đồng mà không cần kế thừa trực tiếp. Type hint không tự kiểm tra dữ liệu JSON lúc chạy; vì vậy `parse_stock` vẫn phải xác thực đầu vào. Xem [tài liệu Python về Protocol và type hint](https://docs.python.org/3/library/typing.html#typing.Protocol).

Ở đây có hai port riêng cho hai cách gọi. Chúng dùng chung mô hình `Stock` và quy tắc thuần `enough_stock`, nhưng không giả vờ rằng hàm trả `Stock` và coroutine trả `Stock` là một giao diện có thể thay thế trực tiếp.

Để giữ ví dụ gọn, kiểm tra `requested` nằm trong hàm thuần. Trong ứng dụng thật, nên xác thực đầu vào ngay khi nhận lệnh, trước khi gửi HTTP, để yêu cầu không hợp lệ không tiêu tốn hạn mức đối tác.

## 6. Hiện thực đồng bộ bằng Requests

Mô-đun ví dụ `stock_requests.py` chuyển lỗi và dữ liệu của Requests sang hợp đồng nội bộ:

```python
import requests

from stock_contract import (
    Stock,
    StockProtocolError,
    StockTimeout,
    StockUnavailable,
    check_status,
    parse_stock,
)


class RequestsStockAdapter:
    def __init__(self, session: requests.Session, base_url: str) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")

    def get_stock(self, sku: str) -> Stock:
        try:
            response = self._session.get(
                f"{self._base_url}/v1/availability",
                params={"sku": sku},
                timeout=(1.0, 2.0),
                allow_redirects=False,
            )
        except requests.Timeout as exc:
            raise StockTimeout("Quá thời gian chờ kho hàng") from exc
        except requests.RequestException as exc:
            raise StockUnavailable("Không lấy được phản hồi kho hàng") from exc

        with response:
            check_status(response.status_code)
            try:
                payload = response.json()
            except ValueError as exc:
                raise StockProtocolError("Phản hồi không phải JSON hợp lệ") from exc
            return parse_stock(payload, expected_sku=sku)
```

Đoạn mã chủ động xét status theo hợp đồng, nên không gọi thêm `raise_for_status()`. Với API tổng quát, `raise_for_status()` hữu ích để phát hiện lỗi HTTP, nhưng ở đây cần phân biệt `404`, `429` và các nhóm lỗi trước khi chuyển thành lỗi nội bộ. JSON hợp lệ cũng không chứng minh HTTP thành công. Cách truyền `params` và giải mã phản hồi được mô tả trong [Requests Quickstart](https://requests.readthedocs.io/en/stable/user/quickstart/).

Khởi tạo cho CLI đồng bộ:

```python
import os
import requests

from stock_contract import can_fulfil
from stock_requests import RequestsStockAdapter


with requests.Session() as session:
    session.headers.update({
        "Authorization": f"Bearer {os.environ['WAREHOUSE_TOKEN']}",
        "Accept": "application/json",
    })
    gateway = RequestsStockAdapter(
        session=session,
        base_url="https://warehouse.example",
    )
    result = can_fulfil(gateway, sku="SKU-001", requested=3)
    print(result)
```

Đây là ví dụ kết nối với dịch vụ giả định; không thể chạy thành công qua Internet nếu chưa thay bằng endpoint thật có cùng hợp đồng. Phần kiểm thử phía sau không cần dịch vụ này.

Một `Session` có thể tái sử dụng kết nối và cấu hình chung. Tuple `timeout=(1.0, 2.0)` đặt giới hạn connect và read, không cam kết tổng lời gọi kết thúc trong đúng ba giây. Requests không tự áp timeout hữu hạn khi bỏ tham số đó. Các điểm này được giải thích trong [Requests Advanced Usage](https://requests.readthedocs.io/en/stable/user/advanced/#timeouts).

Adapter chỉ **mượn** session; thành phần tạo session chịu trách nhiệm đóng nó. Không tạo session mới trong mỗi lần gọi `get_stock`. Với chương trình nhiều thread, cần xác định rõ phạm vi sở hữu, tránh dùng chung session có trạng thái thay đổi mà không có thiết kế đồng thời phù hợp. Với web server nhiều process, mỗi process cần quản lý tài nguyên của chính nó.

## 7. Hiện thực bất đồng bộ bằng HTTPX

Mô-đun ví dụ `stock_httpx.py` giữ nguyên kết quả và phân loại lỗi, nhưng dùng hợp đồng bất đồng bộ:

```python
import httpx

from stock_contract import (
    Stock,
    StockProtocolError,
    StockTimeout,
    StockUnavailable,
    check_status,
    parse_stock,
)


class HttpxStockAdapter:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def get_stock(self, sku: str) -> Stock:
        try:
            response = await self._client.get(
                "v1/availability",
                params={"sku": sku},
            )
        except httpx.TimeoutException as exc:
            raise StockTimeout("Quá thời gian chờ kho hàng") from exc
        except httpx.RequestError as exc:
            raise StockUnavailable("Không lấy được phản hồi kho hàng") from exc

        try:
            check_status(response.status_code)
            try:
                payload = response.json()
            except ValueError as exc:
                raise StockProtocolError("Phản hồi không phải JSON hợp lệ") from exc
            return parse_stock(payload, expected_sku=sku)
        finally:
            await response.aclose()
```

`await` nằm ở thao tác gửi yêu cầu và đóng response; `.json()` xử lý phần thân đã được tải nên không thêm `await`. Đây là đường đọc phản hồi thông thường, không phải ví dụ streaming. `TimeoutException` được bắt trước `RequestError` để giữ phân loại cụ thể; xem [hệ thống ngoại lệ HTTPX](https://www.python-httpx.org/exceptions/).

Khởi tạo ở entry point của một CLI async:

```python
import asyncio
import os
import httpx

from stock_contract import can_fulfil_async
from stock_httpx import HttpxStockAdapter


async def main() -> None:
    timeout = httpx.Timeout(
        connect=1.0,
        read=2.0,
        write=1.0,
        pool=0.5,
    )
    limits = httpx.Limits(
        max_connections=20,
        max_keepalive_connections=10,
    )
    async with httpx.AsyncClient(
        base_url="https://warehouse.example/",
        headers={
            "Authorization": f"Bearer {os.environ['WAREHOUSE_TOKEN']}",
            "Accept": "application/json",
        },
        timeout=timeout,
        limits=limits,
        follow_redirects=False,
    ) as client:
        gateway = HttpxStockAdapter(client)
        result = await can_fulfil_async(gateway, "SKU-001", 3)
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
```

Ở đây `base_url` là gốc host và đường dẫn yêu cầu là đường dẫn tương đối cố định. Nếu API có prefix như `/api/v2/`, cần quy định rõ cách ghép URL và kiểm thử URL cuối cùng; không để mỗi caller tự ghép theo một cách.

Trong một dịch vụ ASGI, framework đã quản lý event loop. Không gọi `asyncio.run()` trong handler. Thay vào đó:

1. Tạo client trong giai đoạn startup/lifespan phù hợp của từng process.
2. Truyền adapter vào các dịch vụ cần nó.
3. Tái sử dụng client trong cùng phạm vi async đã định.
4. Đóng client khi shutdown, sau khi các tác vụ sử dụng nó được xử lý theo chính sách của ứng dụng.

Không tạo `AsyncClient` liên tục trong vòng lặp nóng, cũng không giữ một client toàn cục để dùng lại qua nhiều lần `asyncio.run()` với các event loop khác nhau. [HTTPX hướng dẫn quản lý client async](https://www.python-httpx.org/async/#opening-and-closing-clients) và [client pooling](https://www.python-httpx.org/advanced/clients/) nêu cách tái sử dụng và đóng tài nguyên.

## 8. Timeout, giới hạn đồng thời và ngân sách toàn thao tác

### 8.1. Timeout có nhiều tầng

Với HTTPX, cần phân biệt:

- **Connect timeout:** chờ thiết lập kết nối.
- **Read timeout:** chờ nhận từng phần dữ liệu từ mạng.
- **Write timeout:** chờ gửi từng phần dữ liệu.
- **Pool timeout:** chờ lấy kết nối từ pool.

Các timeout này không phải một deadline chung cho toàn bộ chuỗi nghiệp vụ. Đặc biệt, read timeout không tương đương thời lượng tối đa để tải xong toàn bộ body. Xem [HTTPX Timeouts](https://www.python-httpx.org/advanced/timeouts/).

Ứng dụng có thể cần thêm ngân sách cho cả thao tác, bao gồm đợi hàng, gọi nhiều API, backoff và xử lý kết quả. Với đường asyncio trên Python 3.11 trở lên, có thể đặt một ranh giới như sau:

```python
import asyncio


async def load_with_budget(gateway, sku):
    async with asyncio.timeout(3.0):
        return await gateway.get_stock(sku)
```

`TimeoutError` của ranh giới này cần được xử lý ở ngoài khối `asyncio.timeout`; nó khác với `StockTimeout` do adapter chuyển từ timeout của HTTPX. Không bắt rồi nuốt tín hiệu hủy tác vụ để tiếp tục gọi đối tác. Deadline ở phía client cũng không chứng minh phía server đã dừng xử lý.

### 8.2. Async không tự tạo đồng thời

Đoạn sau vẫn đợi lần lượt:

```python
stocks = []
for sku in skus:
    stocks.append(await gateway.get_stock(sku))
```

Nếu các truy vấn độc lập và chính sách cho phép, có thể chạy một nhóm đồng thời có giới hạn. Ví dụ sau dành cho danh sách nhỏ hoặc một batch đã được giới hạn kích thước:

```python
import asyncio
from stock_contract import AsyncStockGateway, Stock


async def load_batch(
    gateway: AsyncStockGateway,
    skus: list[str],
    concurrency: int = 8,
) -> dict[str, Stock]:
    if concurrency <= 0:
        raise ValueError("Mức đồng thời phải lớn hơn 0")

    semaphore = asyncio.Semaphore(concurrency)

    async def one(sku: str) -> Stock:
        async with semaphore:
            return await gateway.get_stock(sku)

    async with asyncio.TaskGroup() as group:
        tasks = {
            sku: group.create_task(one(sku))
            for sku in dict.fromkeys(skus)
        }

    return {sku: task.result() for sku, task in tasks.items()}
```

Ví dụ chọn chính sách **toàn bộ batch thành công hoặc báo lỗi**: khi một task lỗi thông thường, `TaskGroup` hủy các task còn lại và đưa lỗi ra theo cơ chế nhóm ngoại lệ. Nó không tự trả về danh sách thành công từng phần. Với dữ liệu rất lớn, cần queue có giới hạn hoặc chia batch vì semaphore không ngăn đoạn mã tạo một task cho mỗi SKU. Cơ chế task group, timeout và cancellation được mô tả trong [tài liệu asyncio](https://docs.python.org/3/library/asyncio-task.html).

### 8.3. Pool, đồng thời và hạn mức là ba ràng buộc khác nhau

`httpx.Limits` điều khiển giới hạn pool kết nối, không phải hạn mức yêu cầu mỗi giây. HTTPX phân biệt số kết nối tối đa và số kết nối keep-alive được giữ lại; xem [Resource Limits](https://www.python-httpx.org/advanced/resource-limits/).

Semaphore trong `load_batch` chỉ giới hạn một lần gọi hàm đó. Nếu 100 web request cùng gọi `load_batch`, mức đồng thời tổng có thể cao hơn nhiều. Muốn giới hạn theo đối tác, cần limiter dùng chung trong phạm vi process; muốn giới hạn toàn bộ cụm nhiều process hoặc replica, cần thêm cơ chế phối hợp phù hợp với quota chung.

Một lỗi pool timeout có thể báo rằng ứng dụng đã tự đẩy quá nhiều công việc vào client, không nhất thiết do đối tác phản hồi chậm. Tăng pool vô điều kiện có thể chuyển vấn đề sang quota hoặc sức chịu tải của đối tác.

## 9. Phân loại lỗi và retry mà không làm sai nghiệp vụ

Cả hai adapter cố ý **chưa tự retry**. Trước khi thêm retry, phải biết thao tác có thể được gọi lại an toàn hay không và tổng thời gian còn lại là bao nhiêu.

| Sự kiện theo hợp đồng ví dụ | Lỗi nội bộ | Hướng xử lý |
| --- | --- | --- |
| `200`, JSON đúng schema | Không lỗi | Trả `Stock` |
| `200`, JSON sai hoặc số lượng âm | `StockProtocolError` | Điều tra thay đổi hợp đồng; không retry mù |
| `404` | `UnknownSku` | Xử lý mã không tồn tại, không đổi thành tồn kho `0` |
| `401` hoặc `403` | `StockRejected` | Kiểm tra quyền và cấu hình; không retry liên tục |
| `429` | `StockRateLimited` | Tôn trọng hướng dẫn hạn mức nếu có và ngân sách còn lại |
| `5xx` | `StockUnavailable` | Có thể retry có chọn lọc cho thao tác đọc |
| Hết thời gian chờ | `StockTimeout` | Quyết định theo giai đoạn lỗi, tính an toàn và deadline |
| Lỗi mạng khác | `StockUnavailable` | Ghi nhận nguyên nhân nội bộ, áp chính sách có giới hạn |

Một chính sách retry hữu ích cần ghi rõ:

- Những lỗi nào đủ điều kiện thử lại, số lần thử tối đa và tổng deadline.
- Backoff có jitter để các worker không đồng loạt gửi lại cùng lúc.
- Cách xử lý `Retry-After` nếu API có hỗ trợ, bao gồm giá trị không hợp lệ hoặc vượt ngân sách.
- Tầng nào chịu trách nhiệm retry. Không để transport, adapter và hàng đợi cùng retry mà không tính số lần gọi thực tế.
- Cách dừng sớm khi người gọi đã hủy hoặc không còn đủ thời gian.

Nếu ba tầng đều cho phép tối đa ba lần thử, một thao tác có thể tạo tới 27 lời gọi ở trường hợp xấu. Tăng số lần retry cũng tăng tải khi hệ thống đối tác đang gặp sự cố.

Đọc tồn kho bằng GET thường dễ xác định chính sách hơn thao tác tạo đơn. Với thao tác ghi, timeout sau khi gửi có thể để lại trạng thái “chưa biết kết quả”, không phải “chắc chắn thất bại”. Chỉ retry khi có hợp đồng idempotency rõ ràng, chẳng hạn khóa ổn định được nhà cung cấp hỗ trợ, hoặc có quy trình tra cứu và đối soát kết quả. Đừng tạo khóa mới cho mỗi lần thử của cùng một ý định nghiệp vụ.

Tương tự, kết quả `can_fulfil=True` chỉ là đánh giá từ một ảnh chụp tồn kho. Nó không giữ hàng và không bảo đảm một thao tác đặt hàng sau đó sẽ thành công. Việc giữ hàng hoặc trừ kho phải có hợp đồng thao tác riêng.

## 10. Kiểm thử ở hai phía của ranh giới

### 10.1. Kiểm thử nghiệp vụ bằng adapter giả

Nghiệp vụ không cần Internet để kiểm thử. Ví dụ `test_stock.py`:

```python
import unittest

from stock_contract import (
    Stock,
    StockProtocolError,
    can_fulfil,
    parse_stock,
)


class FakeStockGateway:
    def get_stock(self, sku: str) -> Stock:
        return Stock(sku=sku, available=12)


class StockBusinessTests(unittest.TestCase):
    def test_can_fulfil_when_enough_stock(self):
        self.assertTrue(can_fulfil(FakeStockGateway(), "SKU-001", 3))

    def test_cannot_fulfil_when_quantity_is_too_large(self):
        self.assertFalse(can_fulfil(FakeStockGateway(), "SKU-001", 13))

    def test_boolean_quantity_is_not_a_valid_provider_value(self):
        with self.assertRaises(StockProtocolError):
            parse_stock({"sku": "SKU-001", "available": True}, "SKU-001")
```

Hai test đầu chỉ kiểm thử quy tắc số lượng. Chúng không chứng minh adapter ghép URL hoặc giải mã JSON đúng. Test thứ ba kiểm tra riêng bộ chuyển đổi dữ liệu dùng chung.

### 10.2. Kiểm thử adapter bằng phản hồi HTTP được kiểm soát

HTTPX có `MockTransport` để thay lớp gửi yêu cầu thực bằng một handler trong test. Nó cho phép kiểm tra yêu cầu đầu ra và phản hồi đầu vào mà không cần gọi một API công cộng. Xem [HTTPX Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports).

Có thể bổ sung các test sau trong cùng mô-đun kiểm thử:

```python
import httpx

from stock_contract import StockTimeout, UnknownSku
from stock_httpx import HttpxStockAdapter


class HttpxStockAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_maps_request_and_response(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.host, "warehouse.example")
            self.assertEqual(request.url.path, "/v1/availability")
            self.assertEqual(request.url.params["sku"], "SKU-001")
            self.assertEqual(request.headers["Authorization"], "Bearer test-token")
            return httpx.Response(
                200,
                json={"sku": "SKU-001", "available": 12},
            )

        async with httpx.AsyncClient(
            base_url="https://warehouse.example/",
            headers={"Authorization": "Bearer test-token"},
            transport=httpx.MockTransport(handler),
        ) as client:
            result = await HttpxStockAdapter(client).get_stock("SKU-001")

        self.assertEqual(result, Stock(sku="SKU-001", available=12))

    async def test_unknown_sku_is_not_zero_stock(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(404)

        async with httpx.AsyncClient(
            base_url="https://warehouse.example/",
            transport=httpx.MockTransport(handler),
        ) as client:
            with self.assertRaises(UnknownSku):
                await HttpxStockAdapter(client).get_stock("MISSING")

    async def test_read_timeout_is_normalized(self):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("simulated", request=request)

        async with httpx.AsyncClient(
            base_url="https://warehouse.example/",
            transport=httpx.MockTransport(handler),
        ) as client:
            with self.assertRaises(StockTimeout):
                await HttpxStockAdapter(client).get_stock("SKU-001")
```

Để thực hành trên môi trường ảo, người học cài thư viện mình chọn, đặt các mô-đun cùng package hoặc thư mục phù hợp rồi chạy `python -m unittest`. Đây là mã kiểm thử minh họa, không phải báo cáo rằng một bộ test trong dự án đã được chạy.

Với adapter Requests, có thể truyền session giả vào constructor hoặc dùng công cụ mock tương thích để kiểm tra các tình huống tương tự. Nên kiểm tra cả tham số timeout và việc đóng response, không chỉ giá trị trả về.

Bộ test tích hợp cần mở rộng ít nhất các trường hợp: `401/403`, `429`, `5xx`, JSON không hợp lệ, phản hồi `200` nhưng thiếu trường, sai SKU, số lượng âm và redirect ngoài hợp đồng. Test bằng transport giả không kiểm chứng TLS, DNS, proxy hay quota thật; những phần đó cần smoke test có kiểm soát trong sandbox hoặc môi trường tích hợp được phép.

## 11. Đưa client ra môi trường chạy thật

### 11.1. Cấu hình và phụ thuộc

Cài Requests hoặc HTTPX trong môi trường ảo của ứng dụng. Nếu chỉ dùng một phương án, không cần kéo cả hai vào gói triển khai chỉ để giữ ví dụ. Khai báo phụ thuộc và khóa phiên bản theo quy trình của dự án, đồng thời chạy test khi nâng phiên bản.

Các giá trị timeout, pool và concurrency trong bài là ví dụ học tập, không phải cấu hình tối ưu chung. Hãy lựa chọn theo deadline của ứng dụng, số replica, quota đối tác và số liệu vận hành. Thiếu token cần được phát hiện khi khởi động thay vì chờ đến lúc có yêu cầu đầu tiên mới phát hiện.

Nếu chuyển Requests sang HTTPX, cần kiểm tra lại redirect, timeout, ngoại lệ và hành vi streaming; đừng chỉ đổi tên import. Hai thư viện có khác biệt mặc định, chẳng hạn HTTPX không tự theo redirect. Xem [Requests Compatibility của HTTPX](https://www.python-httpx.org/compatibility/).

### 11.2. Bảo vệ thông tin và đích kết nối

- Lấy token từ cấu hình bí mật của môi trường chạy, không đưa vào mã nguồn hoặc fixture thật.
- Giữ xác minh TLS; không dùng `verify=False` như cách sửa lỗi chứng chỉ khi triển khai.
- Đích API phải đến từ cấu hình tin cậy. Không ghép một URL do người dùng tùy ý gửi vào client có sẵn thông tin xác thực.
- Chỉ gửi header cần thiết; không chuyển nguyên mọi header từ request đầu vào sang đối tác.
- Không tự theo redirect tới host bất kỳ trong một tích hợp có hợp đồng endpoint cố định.
- Giới hạn kích thước dữ liệu nhận phù hợp. Ví dụ trong bài tải toàn bộ body nhỏ; với tệp lớn cần thiết kế streaming, giới hạn byte và đảm bảo đóng stream khi lỗi hoặc hủy.

### 11.3. Quan sát mà không làm rò rỉ dữ liệu

Một log hoặc metric tốt có thể bao gồm tên đối tác, tên thao tác ổn định, thời lượng, nhóm lỗi, số lần thử và correlation ID đã được kiểm soát. Không ghi token, toàn bộ header, toàn bộ body hoặc query có dữ liệu nhạy cảm. Cẩn thận cả chuỗi ngoại lệ gốc vì nó có thể chứa URL.

Phân biệt các tín hiệu để quyết định đúng:

| Tín hiệu | Câu hỏi vận hành |
| --- | --- |
| Connect timeout tăng | Mạng, DNS, proxy hoặc đối tác có vấn đề không? |
| Read timeout tăng | Đối tác xử lý chậm hay response truyền quá chậm? |
| Pool timeout tăng | Client có bị bão hòa hoặc giới hạn đồng thời sai không? |
| `429` tăng | Có vượt quota chung khi tăng worker hoặc replica không? |
| Schema error tăng | Đối tác đổi hợp đồng hay ứng dụng gọi sai endpoint? |
| Tỷ lệ lỗi thấp nhưng độ trễ cao | Retry có đang che giấu sự cố và tiêu hết deadline không? |

Không dùng SKU, URL nguyên vẹn hoặc request ID làm nhãn metric không giới hạn vì số lượng giá trị nhãn có thể tăng rất lớn. Có thể giữ thông tin cần chẩn đoán trong log có kiểm soát thay vì mọi chuỗi thời gian.

## 12. Sản phẩm mẫu: CLI kiểm tra tồn kho không cần Internet

### Kịch bản và sản phẩm đầu ra

Nhóm cần chứng minh đường đi từ lệnh CLI đến nghiệp vụ, adapter và HTTP trước khi có sandbox của đối tác. Đầu vào là SKU và số lượng cần mua; hợp đồng kho hàng vẫn như mục 4. Fixture `SKU-001` có 12 sản phẩm, `SKU-000` có 0; mã `MISSING` trả `404`, `BROKEN` trả JSON có số lượng `true`, còn `RATE` trả `429`. Các mã đặc biệt chỉ dùng trong bộ mô phỏng, không phải quy ước của API thật.

Sản phẩm gồm `stock_contract.py` ở mục 5, `stock_httpx.py` ở mục 7 và tệp `demo_stock.py` dưới đây đặt cùng thư mục. Trong môi trường ảo đã kích hoạt, cài HTTPX bằng `python -m pip install httpx`. Mẫu này không cần Requests, token thật hay quyền truy cập mạng: `MockTransport` thay hoàn toàn việc gửi HTTP ra ngoài. Nó chọn async để kiểm chứng adapter dành cho đường ASGI, không phải vì một CLI gọi một SKU bắt buộc phải dùng async.

```python
import argparse
import asyncio
import json

import httpx

from stock_contract import (
    StockProtocolError,
    StockRejected,
    StockUnavailable,
    UnknownSku,
    can_fulfil_async,
)
from stock_httpx import HttpxStockAdapter


def warehouse_fixture(request: httpx.Request) -> httpx.Response:
    # Assertion chỉ thuộc bộ mô phỏng để kiểm chứng yêu cầu của adapter.
    assert request.method == "GET"
    assert request.url.host == "warehouse.example"
    assert request.url.path == "/v1/availability"
    assert request.headers["Authorization"] == "Bearer demo-token"
    sku = request.url.params["sku"]
    if sku == "RATE":
        return httpx.Response(429)
    if sku == "BROKEN":
        return httpx.Response(200, json={"sku": sku, "available": True})
    amounts = {"SKU-001": 12, "SKU-000": 0}
    if sku not in amounts:
        return httpx.Response(404)
    return httpx.Response(200, json={"sku": sku, "available": amounts[sku]})


async def evaluate(sku: str, requested: int) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(
            base_url="https://warehouse.example/",
            headers={"Authorization": "Bearer demo-token"},
            transport=httpx.MockTransport(warehouse_fixture),
            timeout=httpx.Timeout(connect=1.0, read=2.0, write=1.0, pool=0.5),
            follow_redirects=False,
        ) as client:
            gateway = HttpxStockAdapter(client)
            result = await can_fulfil_async(gateway, sku, requested)
    except UnknownSku:
        state = "unknown_sku"
    except StockProtocolError:
        state = "invalid_provider_data"
    except StockRejected:
        state = "rejected"
    except StockUnavailable:
        state = "unavailable"
    else:
        return {
            "sku": sku,
            "requested": requested,
            "state": "known",
            "can_fulfil": result,
        }
    return {"sku": sku, "requested": requested, "state": state}


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm chứng adapter kho hàng offline")
    parser.add_argument("sku")
    parser.add_argument("requested", type=int)
    args = parser.parse_args()
    if args.requested <= 0:
        parser.error("requested phải là số nguyên dương")
    result = asyncio.run(evaluate(args.sku, args.requested))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["state"] == "known" else 2


if __name__ == "__main__":
    raise SystemExit(main())
```

Lệnh `python demo_stock.py SKU-001 3` có đầu ra mong đợi:

```json
{"sku": "SKU-001", "requested": 3, "state": "known", "can_fulfil": true}
```

| Lệnh khác | Kết quả mong đợi | Mã thoát |
| --- | --- | --- |
| `python demo_stock.py SKU-000 3` | `state=known`, `can_fulfil=false`: biết chắc tồn kho bằng 0 | `0` |
| `python demo_stock.py MISSING 3` | `state=unknown_sku`, không có trường `can_fulfil` | `2` |
| `python demo_stock.py BROKEN 3` | `state=invalid_provider_data`, không suy diễn hết hàng | `2` |
| `python demo_stock.py RATE 3` | `state=unavailable`, không tự retry | `2` |
| `python demo_stock.py SKU-001 0` | CLI từ chối đầu vào trước khi tạo client; không in kết luận tồn kho | `2` |

Đây là kết quả kỳ vọng để người học đối chiếu khi chạy, không phải báo cáo thực thi. Muốn nối API thật phải thay transport và thông tin cấu hình một cách có kiểm soát, không chỉ dùng host giả định này.

### Phân tích thiết kế và ngoại lệ

1. **Tách nghiệp vụ khỏi transport:** `can_fulfil_async` chỉ biết port và `Stock`; assertion về URL/header nằm ở fixture, không đi vào quy tắc đủ hàng. Có thể đổi nhà cung cấp mà vẫn giữ test nghiệp vụ.
2. **Lắp ghép ở entry point:** `evaluate` tạo và đóng client bằng `async with`, rồi truyền client cho adapter. Adapter không tự đóng client đang được nhiều dịch vụ dùng chung; trong ASGI, chuyển quyền sở hữu này sang lifespan thay vì tạo client trong mỗi handler.
3. **Phân biệt trạng thái kỹ thuật và kết luận nghiệp vụ:** Hết hàng hợp lệ trả `known/false`; `404`, JSON sai schema và `429` không có `can_fulfil`. `StockRateLimited` thuộc `StockUnavailable`, nên CLI gộp thành chưa xác định được tồn kho; tầng vận hành vẫn có thể phân loại chi tiết hơn.
4. **Xác thực trước I/O và không retry ngầm:** Số lượng không dương bị chặn ở CLI. Fixture `BROKEN` kiểm chứng biên `bool` vốn là lớp con của `int`; adapter phải từ chối nó. Không retry trong demo giúp không che lỗi hợp đồng hay giả định quota chưa được cấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi `requests.get` trực tiếp trong `async def` | I/O đồng bộ giữ thread event loop, làm các request khác chờ dù handler mang nhãn async | Dùng `await AsyncClient.get`; nếu SDK chỉ sync, cô lập bằng thread pool có giới hạn và giữ timeout ở SDK |
| Cho rằng đổi `requests` thành `httpx.Client` là đã bất đồng bộ | `Client` vẫn chặn; chỉ thay thư viện không đổi hợp đồng gọi | Dùng `AsyncClient` và port async cho đường event loop; giữ `Client` cho đường sync phù hợp |
| Tạo client mỗi SKU hoặc dùng lại client qua nhiều event loop | Mất lợi ích pool hoặc sử dụng tài nguyên sai vòng đời, có thể gặp lỗi đóng loop | Tạo client theo một phạm vi chạy được xác định; tái sử dụng trong phạm vi đó, đóng ở shutdown/context manager |
| Trả nguyên `Response`, để nghiệp vụ bắt `httpx.ReadTimeout` | Nhà cung cấp và thư viện bị rò rỉ ra caller; thay client kéo theo sửa nghiệp vụ | Giải mã thành `Stock` và đổi lỗi thành `StockTimeout` ngay trong adapter; test nghiệp vụ bằng gateway giả |
| `except Exception: return Stock(sku, 0)` | Che cả lỗi lập trình lẫn sự cố mạng, biến chưa biết thành hết hàng | Chỉ bắt nhóm ngoại lệ cần chuyển; giữ `UnknownSku`, `StockUnavailable`, `StockProtocolError` khác tồn kho 0 |
| Chỉ dùng `isinstance(available, int)` hoặc tin type hint | `True` được nhận như số nguyên; JSON thiếu trường/sai SKU có thể lọt vào nghiệp vụ | Kiểm tra object, SKU khớp, `type(available) is int` và `available >= 0`; thêm test cho từng vi phạm |
| Xem connect/read timeout là deadline tổng; tăng pool để chữa mọi timeout | Chờ hàng, backoff và nhiều lần gọi vẫn có thể vượt ngân sách; pool lớn hơn có thể vượt quota | Đặt ngân sách toàn thao tác riêng; phân biệt connect/read/pool timeout qua metric rồi chỉnh đúng tầng |
| Retry ở cả transport, adapter và queue hoặc chỉ giới hạn bằng semaphore theo request | Số lần thử nhân lên; tổng lời gọi đồng thời vượt hạn mức dù từng request hợp lệ | Chỉ định tầng retry duy nhất với deadline; dùng limiter chung theo đối tác và phối hợp quota khi có nhiều process/replica |

## Bài thực hành

### Bài 1. Chọn client mà không thay đổi mô hình thực thi vô cớ

Đầu vào: (A) CLI báo cáo đã dùng Requests ổn định, gọi tuần tự hai endpoint; (B) worker đồng bộ viết mới, nhóm muốn dùng `MockTransport` của HTTPX; (C) handler đang chạy trên event loop cần chờ hai nguồn độc lập. Không có dữ liệu đo cho thấy cần di chuyển thư viện ở A. Đầu ra: bảng ba dòng chọn thư viện, loại client, kiểu gọi và một lý do; nêu phần hợp đồng nội bộ có thể dùng chung và phần phải tách.

### Bài 2. Kiểm tra biên dữ liệu tại adapter

Đầu vào là các phản hồi `200` cho truy vấn `SKU-001`: `{"sku":"SKU-001","available":0}`, `{"sku":"SKU-001","available":true}`, `{"sku":"SKU-001","available":"12"}`, `{"sku":"SKU-999","available":12}` và `[]`. Áp dụng đúng hợp đồng mục 4, không tự ép kiểu. Đầu ra: bảng năm dòng nêu kết quả `Stock` hoặc lỗi; viết hai test `unittest` độc lập cho trường hợp 0 và `true`, chỉ kiểm tra `parse_stock`, không cần Internet.

### Bài 3. Giới hạn đồng thời có phạm vi rõ ràng

Đầu vào: chỉ một process, hai web request cùng chạy, mỗi request tra tám SKU riêng biệt. Mỗi request có semaphore riêng dung lượng 4; pool HTTP/1.1 cho phép 12 kết nối, không có tác vụ khác. Đối tác cấp cho cả tài khoản tích hợp tối đa 5 lời gọi đang xử lý đồng thời, không phải 5 yêu cầu/giây; process này đang sử dụng toàn bộ quota đó. Đầu ra: tính cận trên đồng thời của thiết kế hiện tại; đề xuất cách đặt limiter chung để tôn trọng mức 5 mà không tạo client mỗi SKU; giải thích cần thay đổi gì nếu mở rộng thành hai process vẫn dùng cùng tài khoản. Không suy ra tốc độ yêu cầu/giây khi chưa có độ trễ.

### Bài 4. Thiết kế tích hợp cho hai entry point

Một ứng dụng có CLI chạy thủ công để tra tồn kho một SKU mỗi lần và web handler bất đồng bộ trên ASGI nhận tối đa 20 SKU mỗi yêu cầu, cùng truy cập một nhà cung cấp. Nhà cung cấp dùng đúng hợp đồng kho hàng đã định nghĩa trong bài. Khi không lấy được tồn kho, ứng dụng phải thông báo chưa xác định được trạng thái; không được giả định còn hàng hoặc hết hàng. Quota và deadline cụ thể chưa được cung cấp.

Đầu ra là bản thiết kế ngắn có đủ năm phần:

- Chọn client và mô hình thực thi cho từng entry point, giải thích lựa chọn.
- Xác định phần code dùng chung và phần không thể thay thế trực tiếp giữa sync và async.
- Thiết kế thêm test cho phản hồi `{"sku": "SKU-001", "available": -1}` và phản hồi `429`.
- Chỉ ra giới hạn nào còn thiếu nếu mỗi web request tự tạo semaphore riêng.
- Giải thích vì sao không thể chọn ngay một con số retry hoặc concurrency tối ưu từ dữ kiện trên.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** A: giữ Requests/`Session`, gọi đồng bộ vì nền mã đang ổn định và hai lời gọi tuần tự không tự tạo nhu cầu async. B: dùng HTTPX/`Client`, gọi đồng bộ vì worker vẫn sync và cần transport kiểm thử của HTTPX. C: dùng HTTPX/`AsyncClient`, `await` trên đường event loop để không chặn thread chờ mạng; muốn chờ hai nguồn đồng thời vẫn cần tạo tác vụ và giới hạn phù hợp. Dùng chung `Stock`, bộ parse và phân loại lỗi; tách `StockGateway` với `AsyncStockGateway` vì kết quả trực tiếp và coroutine không có cùng cách gọi.

**Bài 2.** Chỉ phản hồi đầu trả `Stock(sku="SKU-001", available=0)`. Bốn phản hồi còn lại đều là `StockProtocolError`: `true` không phải số lượng theo hợp đồng, chuỗi không được tự ép kiểu, SKU không khớp và mảng không phải object. Hai test độc lập đặt trong `test_parse_stock.py` có thể là:

```python
import unittest

from stock_contract import Stock, StockProtocolError, parse_stock


class ParseStockBoundaryTests(unittest.TestCase):
    def test_zero_stock_is_valid(self):
        result = parse_stock({"sku": "SKU-001", "available": 0}, "SKU-001")
        self.assertEqual(result, Stock(sku="SKU-001", available=0))

    def test_boolean_is_rejected(self):
        with self.assertRaises(StockProtocolError):
            parse_stock({"sku": "SKU-001", "available": True}, "SKU-001")
```

Hai test bảo vệ hai biên khác nhau: 0 là dữ liệu hợp lệ dù không đủ hàng, còn `True` là lỗi giao thức dù Python coi nó là một dạng `int`.

**Bài 3.** Hai semaphore riêng cho phép tối đa `2 × 4 = 8` lời gọi; pool 12 không hạ cận trên này xuống 5. Tạo một `asyncio.Semaphore(5)` dùng chung theo đối tác trong lifespan của process và truyền cùng đối tượng đó vào đường gọi adapter, giữ client dùng chung. Mỗi lời gọi phải giữ permit trong toàn bộ thời gian chờ HTTP; luôn giải phóng bằng `async with`, kể cả khi lỗi hoặc hủy. Với hai process, hai limiter bộ nhớ riêng có thể cho phép tới 10 lời gọi; cần phối hợp quota toàn cục hoặc phân bổ ngân sách cố định sao cho tổng không vượt mức được cấp. Semaphore giới hạn số đang chạy, không tự là bộ giới hạn yêu cầu/giây.

**Bài 4.**

1. CLI có thể dùng Requests hoặc HTTPX đồng bộ để giữ đường thực thi đơn giản. Chọn theo nền mã và khả năng bảo trì, không cần async chỉ cho một lời gọi. Handler async dùng HTTPX `AsyncClient` được quản lý theo vòng đời ứng dụng, không tạo client mỗi SKU và không gọi Requests trực tiếp trên event loop.
2. Dùng chung `Stock`, phân loại lỗi, giải mã schema và quy tắc `enough_stock`; hợp đồng `get_stock` sync và async vẫn khác cách gọi nên không tiêm nhầm adapter giữa hai port.
3. Test phản hồi `200` có số lượng âm phải bắt `StockProtocolError`; test phản hồi `429` phải bắt `StockRateLimited`. Cả hai phải khẳng định không trả `Stock(available=0)`. Dùng `MockTransport` cho HTTPX hoặc session giả cho Requests để cô lập hợp đồng HTTP.
4. Semaphore theo request không đủ bảo vệ quota tổng của process hay cụm triển khai. Cần biết số request đồng thời, số process/replica và chính sách quota đối tác; giới hạn 20 SKU chỉ chặn kích thước một batch.
5. Cần thêm deadline, độ trễ quan sát được, quota và tính an toàn của thao tác trước khi chốt retry hoặc đồng thời. Không bịa giá trị còn thiếu; nếu có retry, chọn một tầng chịu trách nhiệm, giới hạn số lần thử trong ngân sách và không coi timeout thao tác ghi là chắc chắn chưa ghi.

</details>

## Câu hỏi tự kiểm tra

1. Chuyển từ Requests sang `httpx.Client` có tự giải phóng event loop trong lúc chờ mạng không? Vì sao?
2. Adapter kiến trúc trong bài khác `requests.adapters.HTTPAdapter` ở trách nhiệm nào?
3. Nếu adapter trả `Response` và nghiệp vụ tự đọc `.json()`, điều gì xảy ra với khả năng thay nhà cung cấp và kiểm thử nghiệp vụ?
4. Vì sao connect timeout 1 giây và read timeout 2 giây không bảo đảm toàn thao tác kết thúc trong 3 giây?
5. Khi một task trong `TaskGroup` lỗi thông thường, ví dụ `load_batch` có tự trả phần kết quả đã thành công không?
6. `can_fulfil=True` có giữ hàng không? Vì sao retry thao tác tạo đơn sau timeout cần thận trọng hơn đọc tồn kho?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Không.** HTTPX `Client` cũng là API đồng bộ và chặn thread gọi; đường event loop cần `AsyncClient` cùng `await`, hoặc một cầu nối được cô lập có giới hạn cho SDK sync.
2. **Adapter kiến trúc dịch hợp đồng bên ngoài sang mô hình ứng dụng**, gồm dữ liệu và lỗi. `HTTPAdapter` của Requests thuộc transport; cấu hình nó không tự ngăn JSON hay ngoại lệ nhà cung cấp rò rỉ vào nghiệp vụ.
3. **Ranh giới bị thủng.** Nghiệp vụ phụ thuộc schema, status và thư viện HTTP, nên đổi nhà cung cấp hoặc thư viện kéo theo sửa cả nghiệp vụ và mock phức tạp hơn; trả `Stock` cùng lỗi nội bộ để cô lập các thay đổi này.
4. **Đó là timeout theo giai đoạn, không phải deadline chung.** Read timeout giới hạn khoảng chờ dữ liệu chứ không nhất thiết giới hạn toàn bộ body; hàng đợi, nhiều lời gọi và retry còn thêm thời gian nên cần ngân sách toàn thao tác riêng.
5. **Không.** Mẫu dùng chính sách toàn bộ batch thành công hoặc lỗi; `TaskGroup` hủy các tác vụ còn lại khi có lỗi thông thường và đưa nhóm ngoại lệ ra ngoài. Muốn kết quả từng phần phải thiết kế kiểu kết quả và cách thu lỗi cho từng SKU rõ ràng.
6. **Không giữ hàng.** Đó chỉ là so sánh trên ảnh chụp tồn kho. Sau timeout thao tác ghi, server có thể đã tạo đơn; phải có hợp đồng idempotency hoặc tra cứu/đối soát trước khi thử lại để tránh tạo tác dụng phụ trùng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi entry point có lựa chọn sync/async rõ ràng; không có HTTP đồng bộ chạy trực tiếp trên event loop.
- [ ] Nghiệp vụ chỉ nhận `Stock` và lỗi nội bộ, không import `Response` hoặc ngoại lệ Requests/HTTPX.
- [ ] Port sync và async khớp với adapter được truyền vào; test nghiệp vụ dùng gateway giả không cần mạng.
- [ ] Client có chủ sở hữu vòng đời, được tái sử dụng đúng phạm vi và đóng cả khi có lỗi hoặc shutdown.
- [ ] Timeout connect/read và các timeout liên quan được cấu hình; deadline toàn thao tác được xét riêng, không cộng timeout để cam kết tổng thời gian.
- [ ] Các ca `404`, `401/403`, `429`, `5xx`, timeout, JSON sai, SKU sai và số lượng không hợp lệ có test kết quả/lỗi tương ứng.
- [ ] Tồn kho hợp lệ bằng 0 được phân biệt với mã không biết và trạng thái không lấy được dữ liệu.
- [ ] Giới hạn đồng thời, pool và quota được kiểm tra theo tổng process/replica, không chỉ từng batch; kích thước batch được chặn ở đầu vào.
- [ ] Chính sách retry chỉ định tầng chịu trách nhiệm, lỗi đủ điều kiện, số lần thử và ngân sách; thao tác ghi có quy tắc idempotency/đối soát riêng nếu cần thử lại.
- [ ] Token lấy từ cấu hình bí mật; TLS được xác minh, host/redirect theo hợp đồng, log và metric không lộ thông tin nhạy cảm hay nhãn không giới hạn.
- [ ] Adapter được kiểm thử URL, tham số, header, parse và chuyển lỗi bằng transport/session giả; phạm vi chưa kiểm chứng như DNS/TLS được ghi rõ cho smoke test được phép.
- [ ] Phụ thuộc được khai báo và khóa theo quy trình dự án; thay phiên bản hoặc chuyển Requests/HTTPX có test hồi quy mặc định timeout, redirect và ngoại lệ.

## Tổng kết

Khi hoàn thành, người học cần có thể trả lời rõ ba câu: thư viện nào phù hợp với dự án, lời gọi có đang chặn sai nơi không, và liệu nghiệp vụ có tiếp tục kiểm thử được khi thay nhà cung cấp hoặc thay HTTP client hay không. Adapter tốt không che mọi sự cố thành một giá trị mặc định; nó giữ thông tin đủ chính xác để ứng dụng quyết định đúng.

## Tài liệu tham khảo

- [Requests — Advanced Usage](https://requests.readthedocs.io/en/stable/user/advanced/)
  Tra cứu `Session`, tái sử dụng kết nối, timeout và đặc điểm I/O chặn của Requests.
- [HTTPX — Async Support](https://www.python-httpx.org/async/)
  Tra cứu `AsyncClient`, cách `await`, tái sử dụng và đóng client trong phạm vi async.
- [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/)
  Đối chiếu connect/read/write/pool timeout với ngân sách toàn thao tác của ứng dụng.
- [HTTPX — Transports](https://www.python-httpx.org/advanced/transports/)
  Tra cứu `MockTransport` để kiểm chứng adapter mà không gửi yêu cầu tới đối tác thật.
- [Python — Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html)
  Tra cứu `TaskGroup`, cancellation và `asyncio.timeout` trong đường thực thi bất đồng bộ.
- [HTTPX — Requests Compatibility](https://www.python-httpx.org/compatibility/)
  Đối chiếu khác biệt hành vi khi chuyển từ Requests sang HTTPX, thay vì chỉ đổi tên import.
