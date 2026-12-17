# Đóng gói SDK thành wheel có type hint, cài trong môi trường sạch và chạy chương trình tiêu thụ mẫu ở chế độ đồng bộ lẫn bất đồng bộ

> **Trọng tâm bài học:** Thiết kế wheel SDK mang đủ mã nguồn, metadata và thông tin kiểu để consumer sync/async sử dụng mà không dựa vào checkout của tác giả. **Nguyên tắc cốt lõi:** Tách bằng chứng đóng gói, import, typing và vòng đời client; mọi yêu cầu minh họa phải qua transport trong bộ nhớ, còn kết quả dự kiến không được gọi là kết quả đã kiểm chứng.

## Mục tiêu học tập

- Phân biệt wheel với thư mục mã nguồn và chỉ ra bằng chứng consumer dùng bản cài thay vì checkout.
- Xác định vai trò riêng của annotation, tệp `py.typed` và cấu hình công cụ kiểm tra kiểu.
- Phân loại phụ thuộc build, runtime và công cụ phát triển trong cấu hình phân phối SDK.
- Thiết kế API sync/async cùng hợp đồng nghiệp vụ, với cách gọi và đóng tài nguyên phù hợp.
- Đối chiếu metadata, vị trí import và đầu ra dự kiến để lập tiêu chí nghiệm thu trong môi trường sạch mà không thực thi ví dụ.

## Từ mã nguồn SDK đến một sản phẩm có thể được ứng dụng khác sử dụng

Một SDK chưa được chứng minh là phân phối được chỉ vì người viết có thể import nó ngay trong kho mã. Ứng dụng tiêu thụ cần nhận được đúng mã, phụ thuộc, metadata và thông tin kiểu từ **bản phân phối**, không phải vô tình dùng các tệp còn nằm trong máy của tác giả.

Bài này thuộc dự án SDK HTTP của mô-đun phát triển ứng dụng Python. Ta thiết kế một gói thư viện nhỏ để ứng dụng dòng lệnh hoặc dịch vụ web khác có thể dùng lại. Trọng tâm là ranh giới giữa dự án thư viện và ứng dụng tiêu thụ: cấu hình đóng gói, API có kiểu, vòng đời client, và bằng chứng mà một lượt nghiệm thu trong môi trường sạch cần cung cấp. Không triển khai máy chủ WSGI/ASGI, cơ sở dữ liệu hay tác vụ nền trong bài này.

**Phạm vi minh họa:** toàn bộ dự án Catalog dưới đây là tình huống giả định do nhóm học tập sở hữu. Mọi trao đổi HTTP đều do `httpx.MockTransport` trả lời ngay trong bộ nhớ. Không có dịch vụ thật, thông tin xác thực, DNS, kết nối socket hay bước thăm dò địa chỉ. Các đường dẫn `/lab/...` chỉ mô tả bố cục học tập.

**Không thực thi trong tài liệu này:** các tệp cấu hình, mã nguồn và câu lệnh chỉ là mẫu để đọc. Không có lệnh build, cài gói, chạy consumer, kiểm tra kiểu hay kiểm thử nào đã được chạy. Các đầu ra ở mục riêng là **kết quả dự kiến**, không phải nhật ký thực nghiệm. Không cần thực hiện các lệnh để làm bài tập suy luận cuối bài.

## 1. Hợp đồng của ví dụ Catalog

SDK minh họa chỉ đọc một mặt hàng theo SKU. Dữ liệu sau là toàn bộ dữ kiện nghiệp vụ của ví dụ, không đại diện cho một kho hàng ngoài đời:

| SKU | Tên | Tồn kho, đơn vị chiếc |
|---|---|---:|
| `PEN-001` | Bút bi xanh | 12 |
| `BOOK-002` | Sổ tay nhỏ | 5 |

Hợp đồng giả lập:

| Yêu cầu trong bộ nhớ | Phản hồi giả lập | Kết quả công khai của SDK |
|---|---|---|
| `GET /v1/products/PEN-001` | `200`, đối tượng JSON của bút | `Product` |
| `GET /v1/products/BOOK-002` | `200`, đối tượng JSON của sổ | `Product` |
| SKU hợp lệ nhưng không có trong bảng | `404` | `ProductNotFound` |
| `200` nhưng JSON hoặc các trường sai hợp đồng | Payload không hợp lệ | `InvalidCatalogResponse` |
| Mã trạng thái khác `200`, `404` | Không đúng hợp đồng tối giản | `UnexpectedCatalogStatus` |

Quy ước SKU đầu vào là 1 đến 32 ký tự, chỉ gồm chữ cái ASCII viết hoa, chữ số và dấu gạch nối. SKU sai quy ước gây `ValueError` trước khi tạo yêu cầu. Đây là quy tắc riêng của ví dụ, không phải quy tắc chung của HTTP.

Hai lớp client có cùng nghiệp vụ nhưng khác cơ chế gọi:

```text
CatalogClient.get_product(sku: str) -> Product
AsyncCatalogClient.get_product(sku: str) -> Product  # async def, phải await
```

Trong chữ ký `async def`, `Product` mô tả giá trị nhận được **sau khi await**, không có nghĩa lời gọi thường trả ngay một `Product`. Không dùng một hàm vừa trả `Product` vừa trả coroutine tùy tham số, vì consumer sẽ khó biết lúc nào cần `await`.

## 2. Bố cục dự án và ý nghĩa của wheel

Các tệp dưới đây chỉ được trình bày bên trong bài học, không phải các tệp đã được tạo hay đóng gói:

```text
/lab/
├── catalog-sdk/                 # dự án thư viện
│   ├── pyproject.toml
│   └── src/
│       └── catalog_sdk/
│           ├── __init__.py
│           ├── _models.py
│           ├── _clients.py
│           └── py.typed          # tệp rỗng, tên chính xác
├── consumer/                    # không đặt trong src/catalog_sdk
│   └── consume.py
├── wheelhouse/                  # kho wheel ngoại tuyến đã được chuẩn bị
├── release/                     # nơi dự kiến nhận wheel SDK
├── build-env/                   # môi trường công cụ, độc lập với consumer
└── consumer-env/                # môi trường tiêu thụ mới, không editable
```

`src` layout tách phần có thể import khỏi gốc dự án. Nó làm giảm khả năng một lượt chạy từ kho mã vô tình che giấu việc thiếu tệp trong bản cài. Tuy vậy, chỉ có `src` không tự chứng minh mọi import đều đúng; vẫn cần consumer nằm ngoài checkout và dùng bản cài thường. [Python Packaging User Guide: src layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/).

Phân biệt ba tên:

| Thành phần | Tên trong ví dụ | Nơi dùng |
|---|---|---|
| Distribution | `catalog-sdk-demo` | Metadata, yêu cầu cài gói, truy vấn phiên bản |
| Import package | `catalog_sdk` | `import catalog_sdk` |
| Wheel dự kiến | `catalog_sdk_demo-0.1.0-py3-none-any.whl` | Artifact chuyển cho consumer |

Wheel là archive theo định dạng ZIP, chứa mã và metadata để trình cài đặt đặt vào vị trí thích hợp. Với mã Python thuần của ví dụ, tên wheel dự kiến có tag `py3-none-any`. Tag này không vô hiệu hóa `Requires-Python`: gói vẫn yêu cầu Python từ 3.11. Wheel SDK cũng không tự chứa toàn bộ wheel của HTTPX và các phụ thuộc bắc cầu. [Đặc tả wheel](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Sơ đồ sau là **luồng thiết kế dự kiến**, không phải các bước đã thực hiện. Nhánh runtime và nhánh typing cần bằng chứng riêng, dù cùng xuất phát từ một wheel:

```mermaid
flowchart TD
    S["Nguồn src và pyproject.toml"] --> B["Build environment đã chuẩn bị ngoại tuyến"]
    B --> W["Wheel dự kiến: mã, metadata và py.typed"]
    W --> V["Consumer environment mới, cài thường"]
    V --> I["Import ngoài checkout bằng interpreter của consumer"]
    I --> C["Consumer sync và async"]
    C --> M["MockTransport riêng cho mỗi client"]
    M --> R["Product hoặc lỗi công khai theo hợp đồng"]
    V --> T["Công cụ kiểu nhận bản cài và marker"]
    T --> D["Chẩn đoán dự kiến cho cách gọi sai kiểu"]
```

## 3. Cấu hình đóng gói và thông tin kiểu

### 3.1. `pyproject.toml` minh họa

```toml
[build-system]
requires = ["setuptools>=77.0.3"]
build-backend = "setuptools.build_meta"

[project]
name = "catalog-sdk-demo"
version = "0.1.0"
description = "SDK Catalog minh hoa, chi dung transport trong bo nho"
readme = {text = "SDK Catalog cho bai hoc dong goi; khong ket noi dich vu that.", content-type = "text/markdown"}
requires-python = ">=3.11"
dependencies = ["httpx>=0.28.1,<0.29"]

[tool.setuptools]
package-dir = {"" = "src"}
include-package-data = false

[tool.setuptools.packages.find]
where = ["src"]
include = ["catalog_sdk", "catalog_sdk.*"]
namespaces = false

[tool.setuptools.package-data]
catalog_sdk = ["py.typed"]
```

`[build-system]` chỉ ra backend và yêu cầu để build. `[project]` là metadata phân phối, trong đó `dependencies` mô tả yêu cầu lúc chạy và `requires-python` mô tả phiên bản Python hỗ trợ. `build` là frontend gọi backend, không phải phụ thuộc runtime của SDK. Ví dụ không khai báo công cụ kiểm thử hay kiểm tra kiểu thành phụ thuộc runtime. Các khoảng phiên bản trên là lựa chọn minh họa, không phải một bộ phiên bản đã được kiểm chứng hay tuyên bố về phiên bản mới nhất. [Hướng dẫn pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

`include-package-data = false` được dùng để dễ đọc ý định: tệp dữ liệu cần mang theo được chỉ rõ trong `package-data`. Cơ chế `package-data` vẫn đưa tệp được chọn vào wheel; không cần dựa vào plugin quản lý phiên bản hay giả định mọi tệp trong checkout đều được phân phối. `py.typed` phải có trong package thực sự, không chỉ xuất hiện ở sơ đồ. [Setuptools: Data Files Support](https://setuptools.pypa.io/en/stable/userguide/datafiles.html).

### 3.2. Type hint là một phần của hợp đồng phân phối

Ví dụ dùng annotation trực tiếp trong `.py`, không tạo thêm bộ stub `.pyi`. Tệp `src/catalog_sdk/py.typed` là **tệp rỗng**: không chép dòng giải thích hay dấu ba chấm vào tệp. Marker này thông báo package cung cấp thông tin kiểu theo chuẩn phân phối typing; nó không thay thế nội dung annotation và không phải chứng nhận rằng tất cả kiểu đã đúng. [Typing specification: Packaging Type Information](https://typing.python.org/en/latest/spec/distributing.html#packaging-type-information).

Giao diện công khai cần giữ kiểu cụ thể cho tham số, giá trị trả về và thuộc tính. Đừng để `dict` không tham số hoặc `Any` từ JSON lan đến consumer. Việc re-export rõ các lớp qua `__init__.py` cũng giúp người dùng không phụ thuộc vào module nội bộ có dấu gạch dưới. [Hướng dẫn typing cho thư viện](https://typing.python.org/en/latest/guides/libraries.html).

Annotation không tự kiểm tra dữ liệu lúc chạy. Bởi vậy parser bên dưới vẫn xác nhận JSON, trường thiếu, số âm và trường hợp `bool` vốn là lớp con của `int`. Ghi `stock: int` trên dataclass không tự chặn một payload có `stock: true`. [Python: typing](https://docs.python.org/3.11/library/typing.html).

## 4. Mô hình dữ liệu và lỗi công khai

Nội dung minh họa của `src/catalog_sdk/_models.py`:

```python
from dataclasses import dataclass


class CatalogError(Exception):
    """Lop goc cho loi nghiep vu/giao thuc cua SDK minh hoa."""


class ProductNotFound(CatalogError):
    """SKU hop le nhung khong co trong catalog gia lap."""


class InvalidCatalogResponse(CatalogError):
    """Phan hoi thanh cong khong dung hop dong du lieu."""


class UnexpectedCatalogStatus(CatalogError):
    def __init__(self, status_code: int) -> None:
        self.status_code: int = status_code
        super().__init__(f"Unexpected catalog status: {status_code}")


@dataclass(frozen=True, slots=True)
class Product:
    sku: str
    name: str
    stock: int


def _parse_product(payload: object) -> Product:
    if not isinstance(payload, dict):
        raise InvalidCatalogResponse("Expected a JSON object")

    sku: object = payload.get("sku")
    name: object = payload.get("name")
    stock: object = payload.get("stock")

    if not isinstance(sku, str) or not sku:
        raise InvalidCatalogResponse("sku must be a non-empty string")
    if not isinstance(name, str) or not name.strip():
        raise InvalidCatalogResponse("name must be a non-blank string")
    if isinstance(stock, bool) or not isinstance(stock, int) or stock < 0:
        raise InvalidCatalogResponse("stock must be a non-negative integer")

    return Product(sku=sku, name=name, stock=stock)
```

Hàm nội bộ nhận `object` để buộc ta xem dữ liệu vừa giải mã là chưa đáng tin về mặt kiểu. Chỉ sau các nhánh kiểm tra, giá trị mới được đưa vào `Product`. Ở đây các trường lạ được bỏ qua, nhưng các trường bắt buộc phải hợp lệ. Đây là một lựa chọn tương thích của SDK minh họa; không ngầm ép chuỗi `"12"` thành số `12`.

`ProductNotFound` được dùng cho `404`, không dùng để che giấu JSON hỏng hay mọi lỗi bất kỳ. Consumer nhờ vậy có thể xử lý “không có mặt hàng” khác với “SDK không hiểu phản hồi”. Không đưa nguyên response body vào thông báo lỗi: ví dụ chỉ cần trạng thái và mô tả vi phạm hợp đồng.

## 5. Hai client có cùng hợp đồng, khác cách quản lý vòng đời

Nội dung minh họa của `src/catalog_sdk/_clients.py`:

```python
from __future__ import annotations

import re
from types import TracebackType
from typing import Final, Self

import httpx

from ._models import (
    InvalidCatalogResponse,
    Product,
    ProductNotFound,
    UnexpectedCatalogStatus,
    _parse_product,
)

_BASE_URL: Final[str] = "https://catalog.invalid/v1/"


def _validate_sku(sku: str) -> str:
    if not isinstance(sku, str) or re.fullmatch(r"[A-Z0-9-]{1,32}", sku) is None:
        raise ValueError("sku must contain 1..32 uppercase ASCII letters/digits/hyphens")
    return sku


def _require_mock(transport: httpx.MockTransport) -> None:
    if not isinstance(transport, httpx.MockTransport):
        raise TypeError("This educational SDK requires an in-memory MockTransport")


def _decode_product(response: httpx.Response, sku: str) -> Product:
    if response.status_code == 404:
        raise ProductNotFound(sku)
    if response.status_code != 200:
        raise UnexpectedCatalogStatus(response.status_code)

    try:
        payload: object = response.json()
    except ValueError as exc:
        raise InvalidCatalogResponse("Response is not valid JSON") from exc

    product = _parse_product(payload)
    if product.sku != sku:
        raise InvalidCatalogResponse("Response SKU does not match requested SKU")
    return product


class CatalogClient:
    def __init__(self, *, transport: httpx.MockTransport) -> None:
        _require_mock(transport)
        self._http: httpx.Client = httpx.Client(
            base_url=_BASE_URL,
            transport=transport,
            trust_env=False,
            follow_redirects=False,
            timeout=5.0,
        )

    def get_product(self, sku: str) -> Product:
        checked_sku = _validate_sku(sku)
        response = self._http.get(f"products/{checked_sku}")
        return _decode_product(response, checked_sku)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        self._http.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._http.__exit__(exc_type, exc_value, traceback)


class AsyncCatalogClient:
    def __init__(self, *, transport: httpx.MockTransport) -> None:
        _require_mock(transport)
        self._http: httpx.AsyncClient = httpx.AsyncClient(
            base_url=_BASE_URL,
            transport=transport,
            trust_env=False,
            follow_redirects=False,
            timeout=5.0,
        )

    async def get_product(self, sku: str) -> Product:
        checked_sku = _validate_sku(sku)
        response = await self._http.get(f"products/{checked_sku}")
        return _decode_product(response, checked_sku)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        await self._http.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._http.__aexit__(exc_type, exc_value, traceback)
```

Các điểm cần đọc kỹ:

1. **Không có transport mạng mặc định.** Cả hai constructor đều bắt buộc nhận `MockTransport`. Không có nhánh chuyển sang `HTTPTransport` khi thiếu biến môi trường. URL chỉ là khóa nhận diện yêu cầu trong bộ nhớ; riêng hậu tố `.invalid` không phải cơ chế giả lập.
2. **SDK sở hữu HTTPX client mà nó tạo.** Consumer đóng SDK bằng context manager hoặc `close`/`aclose`; không chia sẻ cùng một transport giữa các client trong ví dụ. Sau khi đóng thì không tiếp tục dùng đối tượng đó.
3. **Không giả async bằng cách gọi sync client.** Nhánh async dùng `httpx.AsyncClient` và `await`, trong khi hai nhánh dùng chung parser để không lệch hợp đồng dữ liệu.
4. **Đường dẫn tương đối không bắt đầu bằng `/`.** Với base URL có `/v1/`, đoạn `products/...` biểu đạt rõ việc nối vào tiền tố đó.
5. **Không nuốt ngoại lệ tổng quát.** Lỗi chương trình hay ngoại lệ từ handler tùy chỉnh không tự biến thành `ProductNotFound`. Ví dụ chỉ ánh xạ những trạng thái đã công bố.

HTTPX hướng dẫn dùng `AsyncClient` với `await`, quản lý bằng `async with` hoặc đóng bằng `aclose`. Không tạo một client mới cho từng vòng lặp nóng. Ở bài này, cùng client được tái sử dụng trong phạm vi consumer và được đóng khi thoát khối. [HTTPX: Async Support](https://www.python-httpx.org/async/).

Giá trị timeout là cấu hình client minh họa, **không phải** lời hứa chặn một handler Python đồng bộ đang bị treo. Handler bên dưới chỉ tra bảng trong bộ nhớ, không ngủ, không làm I/O, không thử độ trễ và không đo thông lượng.

### Giao diện import công khai

Nội dung minh họa của `src/catalog_sdk/__init__.py`:

```python
from ._clients import AsyncCatalogClient as AsyncCatalogClient
from ._clients import CatalogClient as CatalogClient
from ._models import CatalogError as CatalogError
from ._models import InvalidCatalogResponse as InvalidCatalogResponse
from ._models import Product as Product
from ._models import ProductNotFound as ProductNotFound
from ._models import UnexpectedCatalogStatus as UnexpectedCatalogStatus

__all__ = [
    "AsyncCatalogClient",
    "CatalogClient",
    "CatalogError",
    "InvalidCatalogResponse",
    "Product",
    "ProductNotFound",
    "UnexpectedCatalogStatus",
]
```

Không khởi tạo client, thực hiện yêu cầu hay chạy consumer lúc import package. Consumer chỉ import từ `catalog_sdk`, không import `_clients` hoặc `_models`.

## 6. Consumer tách khỏi mã nguồn và chỉ dùng dữ liệu trong bộ nhớ

Nội dung minh họa của `/lab/consumer/consume.py`:

```python
import asyncio
from importlib.metadata import version
from importlib.resources import files

import httpx
import catalog_sdk
from catalog_sdk import (
    AsyncCatalogClient,
    CatalogClient,
    Product,
    ProductNotFound,
)


def make_transport() -> httpx.MockTransport:
    products: dict[str, dict[str, str | int]] = {
        "/v1/products/PEN-001": {
            "sku": "PEN-001", "name": "Bút bi xanh", "stock": 12,
        },
        "/v1/products/BOOK-002": {
            "sku": "BOOK-002", "name": "Sổ tay nhỏ", "stock": 5,
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method != "GET" or request.url.host != "catalog.invalid":
            return httpx.Response(400, json={"error": "unexpected_request"})
        payload = products.get(request.url.path)
        if payload is None:
            return httpx.Response(404, json={"error": "not_found"})
        return httpx.Response(200, json=payload)

    return httpx.MockTransport(handler)


def display(mode: str, product: Product) -> None:
    print(f"{mode}: {product.sku} | {product.name} | tồn={product.stock}")


def consume_sync() -> None:
    with CatalogClient(transport=make_transport()) as sdk:
        pen: Product = sdk.get_product("PEN-001")
        display("sync", pen)
        try:
            sdk.get_product("MISSING")
        except ProductNotFound as exc:
            print(f"sync: ProductNotFound({exc})")


async def consume_async() -> None:
    async with AsyncCatalogClient(transport=make_transport()) as sdk:
        pen, book = await asyncio.gather(
            sdk.get_product("PEN-001"),
            sdk.get_product("BOOK-002"),
        )
        display("async", pen)
        display("async", book)


def main() -> None:
    print(f"distribution-version={version('catalog-sdk-demo')}")
    print(f"package-file={catalog_sdk.__file__}")
    marker = files("catalog_sdk").joinpath("py.typed")
    print(f"typing-marker={marker.is_file()}")
    consume_sync()
    asyncio.run(consume_async())


if __name__ == "__main__":
    main()
```

`MockTransport` nhận handler ánh xạ request thành response định trước thay vì gửi qua mạng. Ở đây không có hành vi chuyển tiếp khi không tìm thấy route: handler trả `404` ngay tại chỗ. [HTTPX: Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports).

Handler là hàm `def`, trả ngay `httpx.Response`. Triển khai `MockTransport` của HTTPX 0.28.1 hỗ trợ handler đồng bộ này ở cả đường sync và async; handler `async def` thì không dùng được với sync client. Đây là lý do chọn một handler đồng bộ, không I/O, cho cả hai ví dụ. [Mã nguồn HTTPX 0.28.1: MockTransport](https://raw.githubusercontent.com/encode/httpx/0.28.1/httpx/_transports/mock.py).

Hai lời gọi trong `gather` biểu diễn cách một ứng dụng async tiêu thụ SDK. Phản hồi giả lập tức thời **không chứng minh** async nhanh hơn sync hay có hiệu năng ngoài đời. Consumer in kết quả theo các biến `pen`, `book`, không dựa vào một phép đo thời gian.

`asyncio.run` chỉ nằm ở điểm vào của chương trình độc lập. Trong ứng dụng đã có event loop, consumer async sẽ được gọi bằng `await consume_async()` trong ngữ cảnh thích hợp, không gọi lồng `asyncio.run`. [Python: asyncio runners](https://docs.python.org/3.11/library/asyncio-runner.html).

## 7. Bản thiết kế đóng gói và cài đặt ngoại tuyến

### 7.1. Tách ba môi trường trách nhiệm

| Nơi | Chứa gì | Không được dùng để kết luận |
|---|---|---|
| Checkout SDK | Mã nguồn, `pyproject.toml`, marker | Import được tại đây không chứng minh wheel đầy đủ |
| Build environment | Frontend `build`, backend Setuptools và phụ thuộc công cụ đã chuẩn bị | Build thành công không chứng minh consumer sạch hoạt động |
| Consumer environment | Python phù hợp, pip và SDK cài từ wheel cùng phụ thuộc runtime | Chạy được consumer không chứng minh type checker đã nhận kiểu |

Một `venv` mới mặc định tách khỏi các gói của Python nền. Dùng đường dẫn interpreter cụ thể thay cho trông chờ terminal đã activate đúng môi trường. Không dùng `--system-site-packages`. Môi trường sạch ở đây không có bản editable, không thêm `src` vào `PYTHONPATH`, không đặt package trùng tên cạnh consumer. [Python: venv](https://docs.python.org/3/library/venv.html).

Kho `/lab/wheelhouse` trong bản thiết kế phải **đã được chuẩn bị từ trước**, gồm đầy đủ wheel tương thích cho công cụ build và toàn bộ đồ thị phụ thuộc runtime, kể cả phụ thuộc bắc cầu của HTTPX. Bài không tải, cài hay kiểm tra tồn tại kho này. Thiếu kho hoặc thiếu wheel là điều kiện **chưa đủ để thực hiện quy trình**, không phải lý do tự truy cập Internet.

### 7.2. Lệnh minh họa, không thực thi

Đoạn sau mô tả một phiên shell POSIX giả định, với Python 3.11 đã có sẵn. Các lệnh không phải nhật ký đã chạy và không yêu cầu người đọc chạy trong lượt học này. Môi trường giả định không có cấu hình pip cục bộ thêm URL; chỉ nhận đường dẫn thư mục thật của kho wheel nội bộ, không dùng URL trong `--find-links`.

```sh
# MINH HỌA, KHÔNG THỰC THI: tạo hai môi trường mới riêng biệt.
python3.11 -m venv /lab/build-env
python3.11 -m venv /lab/consumer-env

# MINH HỌA, KHÔNG THỰC THI: chỉ lấy công cụ từ wheelhouse đã chuẩn bị.
/lab/build-env/bin/python -m pip --isolated --disable-pip-version-check install --no-index --find-links=/lab/wheelhouse --only-binary=:all: build 'setuptools>=77.0.3'

# MINH HỌA, KHÔNG THỰC THI: dùng build-env đã có backend, không tải build dependency.
/lab/build-env/bin/python -m build --no-isolation --wheel --outdir /lab/release /lab/catalog-sdk

# MINH HỌA, KHÔNG THỰC THI: cài đúng artifact, để resolver kiểm tra runtime dependency.
/lab/consumer-env/bin/python -m pip --isolated --disable-pip-version-check install --no-index --find-links=/lab/wheelhouse --only-binary=:all: /lab/release/catalog_sdk_demo-0.1.0-py3-none-any.whl

# MINH HỌA, KHÔNG THỰC THI: làm việc ngoài checkout, interpreter không nhận PYTHONPATH.
cd /lab/consumer
/lab/consumer-env/bin/python -I /lab/consumer/consume.py
```

Đây là **lựa chọn build ngoại tuyến đã chuẩn bị thủ công**: `--no-isolation` dùng backend trong build environment, nên người vận hành chịu trách nhiệm cung cấp đầy đủ build dependency. Không nhầm lựa chọn này với hành vi mặc định của `build`, vốn tạo môi trường build cô lập. `--wheel` build trực tiếp wheel từ nguồn, không chứng minh sdist có thể build lại. [build: Basic Usage](https://build.pypa.io/en/stable/how-to/basic-usage.html).

`--no-index` bỏ tra cứu package index; `--find-links` trỏ tới kho wheel cục bộ; `--only-binary=:all:` tránh chuyển sang build sdist khi thiếu wheel. Không thêm `--no-deps` để che thiếu phụ thuộc và không đổi sang index công khai khi resolver báo thiếu gói. Các tùy chọn này không phải một sandbox mạng tổng quát: tính ngoại tuyến của thiết kế còn dựa vào kho cục bộ, cấu hình đã kiểm soát và backend không làm truy cập ngoài. [pip install](https://pip.pypa.io/en/stable/cli/pip_install/).

`pip --isolated` bỏ qua biến môi trường và cấu hình người dùng, không có nghĩa tạo một virtual environment mới hay tự vô hiệu hóa mọi cấu hình toàn hệ thống. Do đó bản thiết kế nêu rõ cả điều kiện cấu hình sạch và interpreter của venv. [pip: General Options](https://pip.pypa.io/en/stable/cli/pip/#general-options).

Trên Windows, đường dẫn interpreter trong venv có dạng `consumer-env\Scripts\python.exe` thay vì `consumer-env/bin/python`. Không chép nguyên các đường dẫn POSIX vào PowerShell. Việc không có môi trường phù hợp chỉ là giới hạn thực hiện, không làm thay đổi metadata hay dữ liệu Catalog.

## 8. Đầu ra dự kiến, tách khỏi mọi kết quả thực nghiệm

### 8.1. Cấu trúc wheel dự kiến

Đây là danh sách rút gọn cần đối chiếu **nếu sau này có một wheel được build**, không phải danh sách đã đọc từ artifact:

```text
catalog_sdk/__init__.py
catalog_sdk/_models.py
catalog_sdk/_clients.py
catalog_sdk/py.typed
catalog_sdk_demo-0.1.0.dist-info/METADATA
catalog_sdk_demo-0.1.0.dist-info/WHEEL
catalog_sdk_demo-0.1.0.dist-info/RECORD
```

Metadata dự kiến có tên distribution `catalog-sdk-demo`, phiên bản `0.1.0`, yêu cầu Python `>=3.11` và yêu cầu HTTPX tương đương `>=0.28.1,<0.29`. Trình build có thể chuẩn hóa thứ tự hay định dạng constraint, nên không so sánh máy móc cả dòng văn bản. Consumer, wheelhouse và build environment không thuộc import package cần phân phối.

### 8.2. Đầu ra consumer dự kiến

```text
distribution-version=0.1.0
package-file=<CONSUMER_SITE_PACKAGES>/catalog_sdk/__init__.py
typing-marker=True
sync: PEN-001 | Bút bi xanh | tồn=12
sync: ProductNotFound(MISSING)
async: PEN-001 | Bút bi xanh | tồn=12
async: BOOK-002 | Sổ tay nhỏ | tồn=5
```

`<CONSUMER_SITE_PACKAGES>` là ký hiệu thay thế, không phải đường dẫn literal. Trong một lượt thực nghiệm được cho phép, đường dẫn cần nằm trong môi trường tiêu thụ, không trỏ về `/lab/catalog-sdk/src`. Truy vấn `version` dùng tên **distribution**, trong khi `__file__` thuộc **import package**; hai bằng chứng trả lời hai câu hỏi khác nhau. [Python: importlib.metadata](https://docs.python.org/3.11/library/importlib.metadata.html).

### 8.3. Dấu hiệu kiểu tĩnh cần phân biệt với output lúc chạy

Các dòng dưới chỉ để đọc và dự đoán chẩn đoán; không ghép các dòng cố ý sai vào consumer chính:

```python
# Các biến sdk_sync và sdk_async giả định đã được tạo đúng như consumer.
good: Product = sdk_sync.get_product("PEN-001")
wrong_input = sdk_sync.get_product(123)          # sai: SKU phải là str
wrong_target: str = sdk_sync.get_product("PEN-001")  # sai: trả về Product
not_awaited: Product = sdk_async.get_product("PEN-001")  # sai: chưa await
```

Một công cụ kiểu được cấu hình đúng dự kiến chỉ ra ba cách dùng sai, nhưng thông báo cụ thể tùy công cụ và phiên bản. Không có báo cáo type checker trong bài này. `typing-marker=True` chỉ cho biết marker tồn tại ở bản cài, **không chứng minh** editor/type checker đã dùng đúng interpreter, suy luận đúng kiểu hoặc tất cả annotation đều đầy đủ.

## Sản phẩm mẫu: hồ sơ bàn giao SDK Catalog cho consumer độc lập

**Kịch bản đầu-cuối:** nhóm sở hữu catalog giả định cần bàn giao distribution `catalog-sdk-demo` phiên bản `0.1.0` cho một ứng dụng Python từ 3.11. Đầu vào là đúng hai mặt hàng `PEN-001` tồn 12 và `BOOK-002` tồn 5, cộng SKU `MISSING` hợp lệ nhưng không có trong bảng. Không dùng địa chỉ hay dữ liệu của bên thứ ba. Consumer phải phân biệt được kết quả sync, async và trường hợp không tìm thấy; không có nhánh gọi mạng.

**Sản phẩm hoàn chỉnh để đọc và bàn giao thiết kế** gồm các thành phần đã trình bày nguyên vẹn ở trên:

| Thành phần | Nội dung đã có trong bài | Điều kiện đầu ra dự kiến |
|---|---|---|
| `pyproject.toml` | Mục 3.1, đầy đủ backend, metadata, runtime dependency và package data | Distribution phiên bản `0.1.0`, Python `>=3.11`, HTTPX theo constraint đã nêu |
| Package `catalog_sdk` | Toàn bộ `_models.py`, `_clients.py`, `__init__.py` ở mục 4–5 và marker rỗng ở mục 3.2 | Import công khai có kiểu, lỗi phân loại, constructor bắt buộc nhận mock |
| `consume.py` | Toàn bộ chương trình tại mục 6, có handler, hai consumer và điểm vào | Bút xuất hiện ở sync; bút và sổ xuất hiện ở async; `MISSING` được xử lý |
| Kế hoạch chuyển artifact | Bố cục mục 2 và bản thiết kế ngoại tuyến mục 7 | Consumer nằm ngoài checkout, không editable hay đường tắt import |
| Hồ sơ kỳ vọng | Danh sách wheel, output consumer và ba chẩn đoán kiểu ở mục 8 | Đối chiếu riêng cấu trúc artifact, runtime và typing, không gộp thành một kết luận |

Các đoạn mã này tạo thành một ví dụ đầy đủ về mặt nội dung tài liệu, nhưng **chưa có artifact hay biên bản chạy thực tế**. Đầu ra dự kiến chính xác của chương trình là khối ở mục 8.2; không cần tạo thêm một chương trình hoặc chạy lệnh để giải bài học này.

Ba quyết định thiết kế quan trọng:

1. **Bàn giao wheel, không bàn giao một đường import nguồn.** Bố cục `src` và consumer độc lập buộc tiêu chí nghiệm thu tập trung vào package thực sự được phân phối. Vì vậy metadata đúng phải đi cùng vị trí import đúng, không dùng riêng chuỗi phiên bản để kết luận.
2. **Tách hợp đồng dữ liệu khỏi cơ chế sync/async.** Cùng `Product` và decoder giúp hai API giữ nguyên cách diễn giải `404`, JSON sai và tồn kho. Context manager của từng client giữ trách nhiệm đóng tài nguyên tại nơi tạo client.
3. **Bắt buộc mock tại ranh giới client.** Mỗi nhánh consumer nhận một `make_transport()` mới và handler chỉ tra bảng trong bộ nhớ. Nhờ đó route thiếu vẫn là dữ kiện có thể suy luận, không dẫn đến truy cập dịch vụ thật hay phụ thuộc cấu hình proxy.

**Nhánh ngoại lệ:** với `MISSING`, handler trả `404`, decoder ném `ProductNotFound`, consumer sync bắt đúng lỗi rồi vẫn cho phép chương trình tiến tới phần async. Nếu thay payload bút bằng `stock: true` nhưng giữ trạng thái `200`, parser phải ném `InvalidCatalogResponse`; không được chuyển lỗi dữ liệu thành “hết hàng”, số 1 hoặc `ProductNotFound`. Hai trường hợp này kiểm tra hai ranh giới khác nhau của hợp đồng.

## 9. Cách suy luận khi bằng chứng không khớp

Không cần chạy lại toàn bộ quy trình ngay khi gặp một dấu hiệu. Trước tiên hãy xác định lớp vấn đề từ bằng chứng đã có:

| Dấu hiệu trong một lượt nghiệm thu tương lai | Giả thuyết cần phân biệt | Bằng chứng cần xem trước khi kết luận |
|---|---|---|
| Import được trong checkout, thất bại ngoài checkout | Wheel thiếu package hoặc chưa cài đúng môi trường | Danh sách wheel, interpreter và vị trí bản cài |
| Marker có trong nguồn nhưng không có trong bản cài | Quy tắc đóng gói không mang tệp dữ liệu vào wheel | `catalog_sdk/py.typed` bên trong artifact, không chỉ cây nguồn |
| Phiên bản đúng nhưng `package-file` trỏ vào checkout | Metadata đúng nhưng import bị che bởi đường dẫn nguồn | Nơi chạy, tên tệp trùng, editable, đường dẫn import |
| Runtime hoạt động nhưng consumer nhận `Any` | Thiếu marker hoặc công cụ kiểu dùng môi trường khác | Marker của bản cài và cấu hình interpreter của công cụ kiểu |
| Resolver báo thiếu một phụ thuộc | Wheelhouse chưa đủ hoặc không tương thích Python/nền tảng | Metadata dependency và tập wheel đã được phê duyệt |
| Thuộc tính `.sku` không tồn tại trên kết quả async | Quên `await`, đang giữ coroutine thay vì `Product` | Cách gọi và kiểu biến nhận kết quả |
| Phản hồi hợp lệ nhưng SDK báo sai SKU | Handler trả nhầm mặt hàng hoặc ghép đường dẫn sai | Hợp đồng route và so sánh SKU trong decoder |
| Dữ liệu `stock=true` bị từ chối | Parser đang thực hiện đúng hợp đồng số nguyên nghiệp vụ | Quy tắc loại `bool`, không bỏ kiểm tra để ép qua |

Không giải quyết lỗi import bằng cách chèn `sys.path`, chép thẳng thư mục `src` cạnh consumer hoặc chuyển sang cài editable. Những cách đó thay đổi câu hỏi đang kiểm chứng, từ “wheel có dùng được không?” thành “có đường nào import nguồn được không?”.

Tương tự, không đổi từ `MockTransport` sang client mạng khi đầu ra giả lập sai. Bài này chỉ cần hợp đồng trong bộ nhớ; một lượt gọi dịch vụ thật không cung cấp bằng chứng cần thiết về việc wheel có chứa marker hay metadata đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong bản thiết kế |
|---|---|---|
| Chỉ thử import ở gốc checkout rồi nói wheel dùng được | Đường import nguồn có thể che package thiếu trong artifact; kết luận không nói về bản phân phối | Giữ consumer ngoài checkout, bỏ editable và mọi chèn `sys.path`; tiêu chí đạt phải có vị trí import thuộc `consumer-env` |
| Có annotation nhưng bỏ `py.typed` khỏi package data | Runtime có thể vẫn hoạt động trong khi công cụ kiểu không nhận tín hiệu phân phối typing | Giữ marker rỗng đúng tên trong `catalog_sdk` và khai báo `catalog_sdk = ["py.typed"]`; đối chiếu cả wheel dự kiến lẫn bản cài, không chỉ cây nguồn |
| Đưa frontend `build` vào `project.dependencies`, nhưng không khai báo HTTPX | Lẫn công cụ đóng gói với nhu cầu runtime; consumer nhận phụ thuộc thừa mà vẫn thiếu thư viện cần thiết | Để backend ở `build-system`, frontend trong build environment, HTTPX trong runtime dependencies như mục 3.1 |
| Gán kết quả lời gọi async thẳng cho `Product` hoặc đọc `.sku` trước `await` | Giá trị đang giữ là coroutine; annotation không khiến coroutine tự chạy | Trong hàm async, nhận `Product` sau `await sdk.get_product(...)`; chỉ dùng `asyncio.run` tại điểm vào độc lập |
| Dùng `isinstance(stock, int)` làm kiểm tra duy nhất rồi nhận `true` | `bool` là lớp con của `int`, dễ làm sai số lượng nghiệp vụ dù kiểu annotation là `int` | Giữ nhánh loại `bool` trước kiểm tra số nguyên và số âm; trả `InvalidCatalogResponse` thay vì ép kiểu |
| Thiếu wheel bắc cầu thì thêm `--no-deps` hoặc chuyển sang index công khai | Che thiếu đồ thị phụ thuộc hoặc phá giả định ngoại tuyến; chưa có cơ sở khẳng định cài sạch được | Đánh dấu hồ sơ chưa đạt, liệt kê dependency hoặc tag chưa đủ từ dữ kiện đã có; yêu cầu kho được chuẩn bị đầy đủ, không tải hay dò kho trong bài |
| Route mock sai thì bỏ tham số transport để thử dịch vụ thật | Đổi môi trường và phạm vi chứng minh; constructor hiện tại còn chủ động từ chối transport không phải mock | Giữ nguyên ràng buộc `MockTransport`; đối chiếu phương thức, host và `/v1/products/{SKU}` trên giấy, sửa dữ liệu handler chứ không thêm fallback mạng |

## Bài thực hành

Tất cả bài dưới đây là **bài tập đọc và thiết kế độc lập**. Chỉ viết bảng, mã chỉnh sửa đề xuất hoặc quyết định nghiệm thu; không tạo môi trường, build, cài gói, chạy mã, chạy kiểm thử hay truy cập mạng.

1. **Cơ bản, phân loại cấu hình:** một bản nháp có `project.dependencies = ["build"]`, `build-system.requires = ["setuptools>=77.0.3"]`, source import `httpx`, marker rỗng đã có trong nguồn nhưng không có quy tắc package data. Hãy xuất bảng bốn dòng cho `build`, Setuptools, HTTPX và `py.typed`, nêu vị trí đúng cùng phần thiếu phải bổ sung. Giữ nguyên phiên bản SDK và constraint HTTPX của bài.
2. **Đọc kết quả sync/async:** đầu vào giả định là `with CatalogClient(transport=make_transport()) as sdk: pen: Product = sdk.get_product("PEN-001")` và trong hàm async là `pen: Product = sdk_async.get_product("BOOK-002")`. Hãy viết lại duy nhất phép gán async cho đúng, rồi lập bảng kiểu giá trị và SKU/tồn kho dự kiến cho hai kết quả. Không thêm `asyncio.run` vào trong hàm async.
3. **Xử lý dữ liệu biên:** bốn ca độc lập lần lượt là: yêu cầu `PEN-001` nhận `200` với `stock: true`; yêu cầu `PEN-001` nhận `200` với payload hợp lệ của `BOOK-002`; yêu cầu `MISSING` nhận `404`; đầu vào SKU là `pen-001`. Hãy xuất bảng bốn dòng gồm điểm từ chối, lỗi công khai và có đi tới handler hay không. Những payload hợp lệ giữ nguyên tên và tồn kho trong hợp đồng.
4. **Tổng hợp hồ sơ nghiệm thu:** hồ sơ giả định A ghi phiên bản `0.1.0`, marker có, đường import `/lab/catalog-sdk/src/catalog_sdk/__init__.py`, output sync/async khớp mục 8.2 và không có báo cáo công cụ kiểu. Hồ sơ giả định B ghi phiên bản `0.1.0`, marker có trong wheel và bản cài, import thuộc `consumer-env`, output khớp, không editable hay `PYTHONPATH`, có hồ sơ đối chiếu ba cách dùng sai kiểu ở mục 8.3; nhưng wheelhouse mới liệt kê wheel SDK và HTTPX, chưa có thông tin dependency bắc cầu. Viết quyết định riêng cho mỗi hồ sơ về import từ wheel, typing và tính đầy đủ của kế hoạch ngoại tuyến, cùng bằng chứng còn thiếu. Đây chỉ là đánh giá hồ sơ giả định, không là tuyên bố đã chạy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `build`: công cụ trong build environment, không phải runtime dependency. Setuptools: backend tại `build-system.requires`, đã khai báo đúng. HTTPX: runtime dependency phải là `httpx>=0.28.1,<0.29` vì mã SDK import thư viện này. `py.typed`: tệp dữ liệu của import package, cần quy tắc `[tool.setuptools.package-data]` với `catalog_sdk = ["py.typed"]`. Không đổi `0.1.0`; bốn thành phần có trách nhiệm khác nhau nên không gom hết vào dependencies.
2. Phép gán đúng là `pen: Product = await sdk_async.get_product("BOOK-002")`. Kết quả sync có kiểu `Product`, SKU `PEN-001`, tồn 12; kết quả async sau await có kiểu `Product`, SKU `BOOK-002`, tồn 5. Lời gọi async trước await là coroutine, nên không được xem là `Product` chỉ nhờ annotation của biến.
3. Ca `stock: true`: handler đã được gọi, từ chối tại `_parse_product`, lỗi `InvalidCatalogResponse` vì không nhận `bool`. Ca trả nhầm SKU: handler đã được gọi, parser tạo được đối tượng sổ nhưng `_decode_product` từ chối do SKU không khớp, cũng là `InvalidCatalogResponse`. Ca `404`: handler đã được gọi, decoder ném `ProductNotFound` trước bước giải mã payload. Ca `pen-001`: `_validate_sku` ném `ValueError` trước handler vì chứa chữ thường; không có response để decode.
4. A không chứng minh import từ wheel vì đường dẫn chỉ về nguồn; cần hồ sơ import từ bản cài sạch và không có đường tắt. Marker không thay báo cáo công cụ kiểu, còn A không cung cấp dữ kiện về kho nên cũng chưa thể đánh giá kế hoạch ngoại tuyến. B hỗ trợ tiêu chí import và typing **trong hồ sơ giả định** nếu báo cáo công cụ kiểu đúng interpreter của consumer, nhưng kế hoạch ngoại tuyến chưa đủ vì chưa liệt kê toàn bộ phụ thuộc bắc cầu tương thích và giải được constraint. Thiếu bằng chứng không phải lý do bỏ dependency hay tự tải gói; cả A lẫn B không biến thành kết quả thực nghiệm của bài.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi sau kiểm tra lý do thiết kế, không yêu cầu thực thi.

1. Một nhóm giữ nguyên code có annotation nhưng bỏ tệp `py.typed` khỏi wheel. Vì sao consumer vẫn có thể chạy mà mục tiêu phân phối kiểu chưa đạt?
2. Trong consumer, đổi annotation của biến `pen` ở nhánh sync từ `Product` thành `str`, giữ nguyên lời gọi `sdk.get_product("PEN-001")`. Đâu là mâu thuẫn, và runtime có tự bảo vệ nhờ annotation này không?
3. Giả sử handler trả `{"sku": "PEN-001", "name": "Bút bi xanh", "stock": true}` với trạng thái `200`. Hãy lần theo decoder và parser để xác định lỗi công khai.
4. Consumer báo phiên bản `0.1.0` nhưng đường dẫn import là `/lab/catalog-sdk/src/catalog_sdk/__init__.py`. Kết quả ấy còn thiếu điều gì để chứng minh đã tiêu thụ wheel?
5. Vì sao không được bỏ `await` trong `AsyncCatalogClient.get_product`, và vì sao hai kết quả giả lập không đủ để công bố số liệu tăng tốc?
6. Một wheelhouse chỉ chứa wheel SDK và HTTPX. Có thể khẳng định cài ngoại tuyến được không? Nêu rõ dữ kiện còn thiếu, không yêu cầu tải thêm gì trong bài tập.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Runtime không cần marker để thực hiện mã Python, nhưng công cụ kiểu cần tín hiệu phân phối thông tin kiểu. Mục tiêu chạy được và mục tiêu dùng được kiểu là hai bằng chứng riêng.
2. Kết quả sync có kiểu `Product`, không phải `str`. Annotation của biến không tự đổi dữ liệu và Python không tự thực thi việc kiểm tra kiểu đó.
3. `200` đi vào giải mã JSON, sau đó `_parse_product`. `stock` là `bool`, nên parser ném `InvalidCatalogResponse`; không tạo `Product` và không coi là không tìm thấy mặt hàng.
4. Cần bằng chứng import từ vị trí cài trong consumer environment, không qua source path hay editable. Phiên bản metadata riêng lẻ chưa xác định được module thực tế đã được import.
5. Lời gọi async cần được await để nhận response trước khi decode. Handler chỉ trả dữ liệu nội bộ tức thời, không mô phỏng độ trễ, giới hạn kết nối hoặc tải thật để đo tốc độ.
6. Chưa thể khẳng định. Phải có toàn bộ phụ thuộc bắc cầu phù hợp với Python/nền tảng và một tập phiên bản giải được. Bài chưa kiểm tra tồn tại hay tính đầy đủ của wheelhouse.

</details>

## Checklist trước khi xuất bản

Checklist này dùng rà soát nội dung thiết kế; dấu tích không có nghĩa các lệnh đã được thực thi. Một báo cáo nghiệm thu artifact thực tế phải ghi rõ bằng chứng và phạm vi được phép riêng.

- [ ] Tên distribution `catalog-sdk-demo`, import package `catalog_sdk` và tên wheel được phân biệt đúng trong mọi ví dụ.
- [ ] Metadata giữ phiên bản `0.1.0`, `Requires-Python >=3.11` và runtime dependency HTTPX; công cụ build không lẫn vào runtime.
- [ ] Danh sách wheel dự kiến có đủ `__init__.py`, `_models.py`, `_clients.py`, marker `py.typed` và metadata phân phối tương ứng.
- [ ] Marker được khai báo qua package data, không chỉ được vẽ trong cây nguồn; không suy diễn marker thành chứng nhận mọi kiểu đều đúng.
- [ ] Consumer nằm ngoài checkout, dùng interpreter riêng, không editable, không `PYTHONPATH` hay thủ thuật chèn nguồn vào đường import.
- [ ] Cả hai constructor vẫn bắt buộc `MockTransport`, mỗi consumer tạo transport riêng và không có fallback mạng.
- [ ] Consumer sync dùng `with`; consumer async dùng `async with` và `await`; không gọi lồng `asyncio.run` trong loop đang chạy.
- [ ] Phân biệt `404`, JSON hoặc trường dữ liệu sai, SKU không khớp và đầu vào SKU sai; tồn kho `bool` không được nhận làm số nguyên.
- [ ] Hồ sơ ngoại tuyến yêu cầu đủ wheel bắc cầu tương thích; thiếu kho được ghi là điều kiện chưa đạt, không hướng dẫn tự truy cập index để vượt qua.
- [ ] Bằng chứng runtime, vị trí import và nhận diện typing có tiêu chí riêng; output mock không được dùng làm kết luận hiệu năng.
- [ ] Tất cả mã, câu lệnh và đầu ra vẫn được ghi rõ là minh họa hoặc dự kiến; không thêm lời khẳng định đã build, cài, chạy hay kiểm thử.

## Kết luận

Một bản phát hành SDK có thể được tiêu thụ cần nhiều hơn mã nguồn đúng: artifact phải mang đúng package, metadata và marker typing; consumer phải dùng bản cài thay vì vô tình dùng checkout. Hai client sync/async cần chia sẻ hợp đồng nghiệp vụ nhưng giữ cách gọi và đóng tài nguyên đúng với từng mô hình.

Thiết kế minh họa trên cung cấp đủ cấu hình, mã mẫu và đầu ra để suy luận về quy trình đó mà không chạm dịch vụ thật. Nó **chưa tạo wheel, chưa cài đặt, chưa chạy consumer và chưa có kết quả kiểm tra kiểu/kiểm thử**. Chỉ một lượt thực hiện được cho phép với bằng chứng thực tế tương ứng mới có thể chuyển các kỳ vọng trong bài thành kết luận đã xác minh.

## Tài liệu tham khảo

- [Python Packaging User Guide: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra metadata, build backend và khai báo dependency cho distribution.
- [Python Packaging User Guide: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tra cấu trúc wheel, thư mục `.dist-info` và các tệp metadata của artifact.
- [Typing specification: Distributing type information](https://typing.python.org/en/latest/spec/distributing.html): tra cách phân phối annotation và vai trò marker `py.typed` cho thư viện.
- [Setuptools: Data Files Support](https://setuptools.pypa.io/en/stable/userguide/datafiles.html): tra cấu hình đưa tệp dữ liệu package vào bản phân phối.
- [HTTPX: Transports](https://www.python-httpx.org/advanced/transports/): tra `MockTransport` và cơ chế đưa handler trong bộ nhớ vào client.
- [HTTPX: Async Support](https://www.python-httpx.org/async/): tra cách gọi `AsyncClient`, dùng `await` và đóng tài nguyên bất đồng bộ.
