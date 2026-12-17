# Xây dựng client đồng bộ và bất đồng bộ dùng chung mô hình dữ liệu, quản lý pool bằng context manager và đóng tài nguyên đúng vòng đời

> **Trọng tâm bài học:** Thiết kế hai client sync và async dùng chung mô hình `Product` và quy tắc giải mã, nhưng tách hợp đồng I/O và thao tác đóng tài nguyên. **Nguyên tắc cốt lõi:** Mỗi tài nguyên chỉ có một chủ sở hữu chịu trách nhiệm đóng, còn scope của client phải bao trọn mọi công việc đang sử dụng nó; dữ liệu đã tách rời có thể sống lâu hơn scope đó.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

- Phân loại các thành phần dùng chung và các thành phần phải tách giữa hai client sync/async.
- Giải thích bằng chuỗi tham chiếu vì sao `Product` sống được sau scope, còn response đang stream thường không.
- Xác định bên đóng transport/pool trong cả hai chế độ sở hữu và đi mượn.
- Chọn vị trí `with` hoặc `async with` bao trọn một đơn vị công việc để tài nguyên được tái sử dụng đúng vòng đời.
- Theo dõi kết quả, ngoại lệ và trạng thái đóng khi giải mã thất bại, thoát scope sớm hoặc quá trình đóng gặp sự cố.

Một SDK HTTP tốt cần giữ được hai cam kết: cùng dữ liệu đầu vào thì hai giao diện sync và async có cùng ý nghĩa nghiệp vụ; mọi tài nguyên có chủ sở hữu và điểm kết thúc rõ ràng. Nếu chỉ thêm `async` vào tên phương thức nhưng vẫn gọi I/O chặn bên trong, cam kết thứ nhất chưa đủ. Nếu trả về đúng đối tượng nhưng quên đóng response hoặc pool, cam kết thứ hai cũng chưa đạt.

Trong chương **Dự án SDK HTTP** của module **PYTHON_APPLICATION_DEVELOPMENT**, bài này xây dựng thiết kế cho một SDK danh mục văn phòng phẩm hư cấu do ứng dụng sở hữu. Thiết kế có thể dùng ở biên của công cụ dòng lệnh hoặc dịch vụ web Python, nhưng ví dụ ở đây chỉ thao tác với dữ liệu cố định trong bộ nhớ.

**Phạm vi minh họa:** Python 3.11+, thư viện chuẩn, giao diện tiêm phụ thuộc và fake transport. Không có URL đích, socket, kết nối mạng, thông tin đăng nhập hay cơ chế tự chuyển sang transport thật. Các đoạn mã dành cho việc đọc thiết kế; không kèm lệnh chạy, chương trình khởi động hay bộ kiểm thử. Fake chỉ minh họa hợp đồng và vòng đời, không mô phỏng hiệu năng hoặc hành vi đầy đủ của một HTTP connection pool.

## 1. Chia kiến trúc theo trách nhiệm, không nhân đôi SDK

```text
Ứng dụng gọi đồng bộ                 Ứng dụng gọi bất đồng bộ
        │                                     │
  CatalogClient                       AsyncCatalogClient
        │ get(path)                           │ await get(path)
  SyncTransport                       AsyncTransport
        │                                     │
        └──────── WireReply đã có body ────────┘
                          │
                  decode_product(...)
                          │
                       Product
```

Đọc sơ đồ theo hai hướng:

1. Ở chiều gọi xuống, sync và async cần hợp đồng I/O riêng. Một bên trả kết quả trực tiếp, bên kia trả kết quả khi được `await`.
2. Ở chiều dữ liệu đi lên, cả hai đều giao cho cùng một hàm thuần để kiểm tra trạng thái, giải mã và tạo `Product`.

Sơ đồ Mermaid dưới đây thể hiện rõ chỗ hội tụ dữ liệu và nhánh lỗi; các cạnh là quan hệ gọi hoặc chuyển kết quả, không phải các kết nối mạng:

```mermaid
flowchart TD
    S["Nơi gọi đồng bộ"] --> C["CatalogClient"]
    A["Nơi gọi bất đồng bộ"] --> AC["AsyncCatalogClient"]
    C --> ST["SyncTransport: get"]
    AC --> AT["AsyncTransport: await get"]
    ST --> W["WireReply: body bytes đã đọc xong"]
    AT --> W
    W --> D["decode_product: kiểm tra hợp đồng chung"]
    D -->|Hợp lệ| P["Product: dữ liệu tách rời"]
    D -->|404 hoặc sai hợp đồng| E["Ngoại lệ SDK tương ứng"]
```

| Thành phần | Dùng chung? | Lý do |
|---|---|---|
| Mô hình `Product` | Có | Không gắn với event loop, pool hoặc thư viện HTTP |
| Quy tắc SKU và đường dẫn tài nguyên | Có | Là quy tắc danh mục, không thực hiện I/O |
| Giải mã body, kiểm tra schema, lỗi nghiệp vụ | Có | Cần cùng ngữ nghĩa ở cả hai giao diện |
| Hàm gửi yêu cầu và hàm đóng transport | Không dùng cùng chữ ký | Một bên đồng bộ, một bên bất đồng bộ |
| Một đối tượng transport/pool | Không mặc định dùng chung | Chia sẻ kiểu dữ liệu không đồng nghĩa chia sẻ tài nguyên I/O |
| Vòng đời wrapper SDK | Cùng chính sách, hai cách triển khai | `__exit__` không thể thay cho `__aexit__` |

Không thiết kế một phương thức trả về `Product | Awaitable[Product]` tùy cờ. Nó buộc mọi nơi gọi phải biết chế độ hiện tại, làm lỗi thiếu `await` khó phát hiện và che khuất vòng đời tài nguyên. Hai lớp công khai với cùng tên nghiệp vụ `get_product` sẽ dễ hiểu hơn.

Cũng không xây dựng sync client bằng cách khởi động event loop mới cho từng lời gọi async. SDK không nên chiếm quyền điều khiển event loop của ứng dụng chủ. Ngược lại, đặt lời gọi chặn vào một hàm `async def` không tự biến lời gọi đó thành I/O không chặn.

## 2. Hợp đồng dữ liệu nhỏ, độc lập với transport

### 2.1. Danh mục hư cấu và quy tắc

Danh mục có hai sản phẩm minh họa:

| SKU | Tên | Số lượng còn trong danh mục |
|---|---|---:|
| `PEN-01` | `But muc xanh` | 12 |
| `BOOK-02` | `So tay A5` | 7 |

Tên không dấu trong payload chỉ nhằm giúp literal bytes dễ đọc. Mỗi SKU dài từ 1 đến 16 ký tự, bắt đầu bằng chữ hoa ASCII, các ký tự sau là chữ hoa ASCII, chữ số hoặc dấu `-`. Đây là quy tắc riêng của ví dụ, không phải quy tắc phổ quát cho API khác.

Hợp đồng đọc một sản phẩm:

- `200`: body JSON là một object có `sku`, `name`, `stock`.
- `404`: không tìm thấy SKU, sinh `ProductNotFound`.
- Mã khác: sinh `UnexpectedStatus`, không coi body đó là một sản phẩm.
- `stock` là số nguyên không âm, không chấp nhận boolean.
- SKU trong body phải khớp SKU yêu cầu.
- Trường JSON chưa biết được bỏ qua để cho phép bổ sung trường tùy chọn về sau. Trường bắt buộc thiếu hoặc sai kiểu thì không được âm thầm điền giá trị mặc định.

### 2.2. Mô hình và bộ giải mã dùng chung

Các đoạn định nghĩa mã trong bài nối tiếp nhau theo thứ tự; không cần hai bản `Product` cho hai client.

```python
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Protocol


class CatalogError(Exception):
    """Lỗi công khai thuộc miền SDK danh mục."""


class ClientClosed(CatalogError):
    pass


class InvalidPayload(CatalogError):
    pass


class ProductNotFound(CatalogError):
    pass


class UnexpectedStatus(CatalogError):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"Trang thai khong duoc ho tro: {status}")


def product_path(sku: str) -> str:
    if not isinstance(sku, str):
        raise ValueError("SKU phai la chuoi")
    if re.fullmatch(r"[A-Z][A-Z0-9-]{0,15}", sku) is None:
        raise ValueError("SKU khong dung quy tac danh muc")
    return f"/products/{sku}"


@dataclass(frozen=True, slots=True)
class Product:
    sku: str
    name: str
    stock: int

    def __post_init__(self) -> None:
        product_path(self.sku)
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name phai la chuoi khong rong")
        if type(self.stock) is not int or self.stock < 0:
            raise ValueError("stock phai la so nguyen khong am")


@dataclass(frozen=True, slots=True)
class WireReply:
    status: int
    body: bytes


def decode_product(reply: WireReply, expected_sku: str) -> Product:
    if reply.status == 404:
        raise ProductNotFound(expected_sku)
    if reply.status != 200:
        raise UnexpectedStatus(reply.status)

    # Gioi han cua hop dong payload nho trong vi du nay.
    if len(reply.body) > 8192:
        raise InvalidPayload("Body vuot gioi han 8192 bytes")

    try:
        data = json.loads(reply.body)
    except (ValueError, UnicodeError) as exc:
        raise InvalidPayload("Body khong phai JSON hop le") from exc

    if not isinstance(data, dict):
        raise InvalidPayload("Body phai la mot JSON object")

    try:
        product = Product(
            sku=data["sku"],
            name=data["name"],
            stock=data["stock"],
        )
    except (KeyError, ValueError) as exc:
        raise InvalidPayload("Thieu truong hoac gia tri san pham sai") from exc

    if product.sku != expected_sku:
        raise InvalidPayload("SKU trong body khong khop yeu cau")
    return product
```

`Product` không giữ `WireReply`, transport hay phương thức đọc body. Sau khi tạo thành công, nó chỉ chứa chuỗi và số nguyên. Vì vậy ứng dụng có thể giữ sản phẩm để hiển thị sau khi SDK đã đóng.

`frozen=True` ngăn việc gán lại field theo cơ chế thông thường; nó không làm mọi object lồng nhau tự nhiên bất biến. Nếu thêm danh sách nhãn sau này, cần chủ động chọn tuple hoặc sao chép dữ liệu thay vì đưa một list dùng chung vào mô hình. `dataclass` cũng không tự kiểm tra kiểu từ annotation; phần `__post_init__` mới thực hiện các kiểm tra ở đây. Xem [tài liệu chính thức về dataclasses](https://docs.python.org/3/library/dataclasses.html).

Điều kiện `type(stock) is int` là có chủ đích: trong Python, boolean có quan hệ kế thừa với số nguyên, nhưng `true` không có nghĩa là tồn kho bằng một. Cả client sync lẫn async đều dùng đúng quy tắc này vì chúng gọi cùng `decode_product`.

Giới hạn 8192 bytes trong decoder chỉ kiểm tra một body **đã có trong bộ nhớ**. Nó không phải cơ chế chặn tải body quá lớn từ một transport khác. Nếu sau này có adapter khác, giới hạn đọc phải được thực hiện ngay tại biên đọc dữ liệu nữa. Không nên lấy giới hạn hậu kiểm này làm bằng chứng rằng bộ nhớ đã được bảo vệ trong quá trình nhận dữ liệu.

## 3. Tách giao diện I/O và dùng fake hoàn toàn trong bộ nhớ

### 3.1. Hai port, một kiểu kết quả

```python
class SyncTransport(Protocol):
    def get(self, path: str) -> WireReply:
        ...

    def close(self) -> None:
        ...


class AsyncTransport(Protocol):
    async def get(self, path: str) -> WireReply:
        ...

    async def aclose(self) -> None:
        ...
```

`Protocol` mô tả cấu trúc mà SDK cần, không buộc mọi transport phải kế thừa từ một lớp gốc cụ thể. Type hint hỗ trợ công cụ phân tích tĩnh, không tự xác minh đúng kiểu ở runtime. Xem [typing.Protocol trong tài liệu Python](https://docs.python.org/3.11/library/typing.html#typing.Protocol).

Các dấu ellipsis trong thân phương thức `Protocol` ở trên là cú pháp khai báo giao diện có chủ đích, không phải phần triển khai đang bỏ dở. Hai fake bên dưới cung cấp hành vi cụ thể để đọc và đối chiếu hợp đồng đó.

**Hợp đồng quan trọng ngoài chữ ký:** khi `get` trả về `WireReply`, body đã được vật chất hóa thành bytes và không còn response stream sống được chuyển cho SDK. Nếu một adapter có tài nguyên response riêng, nó phải hoàn tất việc đọc/đóng response của từng yêu cầu trước khi trả về, kể cả khi có lỗi. Việc đó khác với đóng toàn bộ transport hoặc pool.

Hợp đồng này cố ý chỉ hỗ trợ payload nhỏ, đọc trọn body. Không mở rộng nó thành API tải nội dung lớn bằng cách nhét một iterator có tài nguyên ẩn vào field `body`.

### 3.2. Fake dùng dữ liệu xác định, không có nhánh mạng dự phòng

```python
_FAKE_ROWS: dict[str, bytes] = {
    "/products/PEN-01": (
        b'{"sku":"PEN-01","name":"But muc xanh","stock":12}'
    ),
    "/products/BOOK-02": (
        b'{"sku":"BOOK-02","name":"So tay A5","stock":7}'
    ),
}


def fake_reply(path: str) -> WireReply:
    body = _FAKE_ROWS.get(path)
    if body is None:
        return WireReply(status=404, body=b'{"error":"not_found"}')
    return WireReply(status=200, body=body)


class FakeSyncTransport:
    def __init__(self) -> None:
        self.closed = False
        self.close_calls = 0
        self.paths: list[str] = []

    def get(self, path: str) -> WireReply:
        if self.closed:
            raise ClientClosed("Fake transport da dong")
        self.paths.append(path)
        return fake_reply(path)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self.close_calls += 1


class FakeAsyncTransport:
    def __init__(self) -> None:
        self.closed = False
        self.close_calls = 0
        self.paths: list[str] = []

    async def get(self, path: str) -> WireReply:
        if self.closed:
            raise ClientClosed("Fake transport da dong")
        self.paths.append(path)
        return fake_reply(path)

    async def aclose(self) -> None:
        if not self.closed:
            self.closed = True
            self.close_calls += 1
```

Fake async không có điểm chờ thực vì mọi dữ liệu đã ở trong bộ nhớ. Điều này hợp lệ với một coroutine, nhưng không chứng minh thiết kế có thể xử lý tranh chấp, hủy tác vụ hoặc giải phóng socket. Hai fake chỉ ghi lại đường dẫn và việc đóng logic để người đọc theo dõi quyền sở hữu.

HTTPX cũng có cơ chế truyền custom transport và `MockTransport` ánh xạ yêu cầu sang phản hồi định sẵn. Trong bài này ta giữ port nhỏ tự định nghĩa, không nhập hoặc tạo HTTP transport thật. Xem [HTTPX: Transports](https://www.python-httpx.org/advanced/transports/#mock-transports).

## 4. Quyền sở hữu phải được quyết định ở nơi lắp ghép ứng dụng

Một object được truyền vào constructor chưa nói lên ai phải đóng nó. Quy tắc của SDK trong bài là:

| Cách lắp ghép | Trách nhiệm SDK khi kết thúc | Trách nhiệm ứng dụng |
|---|---|---|
| `owns_transport=True` | Ngừng nhận lời gọi và đóng transport | Chuyển quyền sở hữu duy nhất; không tiếp tục dùng transport đó |
| `owns_transport=False` | Chỉ làm wrapper SDK hết hiệu lực | Chủ sở hữu ngoài cùng đóng transport sau mọi bên mượn |

Tham số này là keyword bắt buộc, không có mặc định ngầm. `True` là lời cam kết chuyển quyền sở hữu, không chỉ là một tùy chọn tiện lợi. Không gắn `True` cho hai wrapper cùng trỏ đến một transport.

Trong ứng dụng thật, transport có thể bao bọc HTTP client và pool do thư viện HTTP quản lý. Khi đó cần vẽ hết chuỗi sở hữu:

```text
Ứng dụng sở hữu SDK
    └── SDK sở hữu adapter
            └── adapter sở hữu HTTP client
                    └── HTTP client quản lý pool
```

Hoặc, với tài nguyên dùng chung:

```text
Ứng dụng sở hữu HTTP client / pool
    ├── adapter A mượn → SDK A mượn
    └── adapter B mượn → SDK B mượn
```

Chỉ một tầng có trách nhiệm đóng tài nguyên gốc. Nếu thư viện HTTP đóng transport khi client đóng, không đồng thời để wrapper khác coi transport đó là tài nguyên sở hữu riêng. Cần đọc hợp đồng của adapter và thư viện, không suy quyền sở hữu từ tên biến `session` hay `client`.

## 5. Hai client mỏng với context manager rõ ràng

### 5.1. Client đồng bộ

```python
class CatalogClient:
    def __init__(
        self,
        transport: SyncTransport,
        *,
        owns_transport: bool,
    ) -> None:
        self._transport = transport
        self._owns_transport = owns_transport
        self._usable = True
        self._entered = False

    def _ensure_usable(self) -> None:
        if not self._usable:
            raise ClientClosed("SDK wrapper da ket thuc vong doi")

    def get_product(self, sku: str) -> Product:
        self._ensure_usable()
        path = product_path(sku)
        reply = self._transport.get(path)
        return decode_product(reply, expected_sku=sku)

    def __enter__(self) -> CatalogClient:
        self._ensure_usable()
        if self._entered:
            raise RuntimeError("Khong long hai with tren cung SDK wrapper")
        self._entered = True
        return self

    def close(self) -> None:
        if not self._usable:
            return
        self._usable = False
        if self._owns_transport:
            self._transport.close()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
```

### 5.2. Client bất đồng bộ

```python
class AsyncCatalogClient:
    def __init__(
        self,
        transport: AsyncTransport,
        *,
        owns_transport: bool,
    ) -> None:
        self._transport = transport
        self._owns_transport = owns_transport
        self._usable = True
        self._entered = False

    def _ensure_usable(self) -> None:
        if not self._usable:
            raise ClientClosed("SDK wrapper da ket thuc vong doi")

    async def get_product(self, sku: str) -> Product:
        self._ensure_usable()
        path = product_path(sku)
        reply = await self._transport.get(path)
        return decode_product(reply, expected_sku=sku)

    async def __aenter__(self) -> AsyncCatalogClient:
        self._ensure_usable()
        if self._entered:
            raise RuntimeError("Khong long hai async with tren cung SDK wrapper")
        self._entered = True
        return self

    async def aclose(self) -> None:
        if not self._usable:
            return
        self._usable = False
        if self._owns_transport:
            await self._transport.aclose()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()
```

Phần lặp lại ở hai lớp chỉ là điều phối I/O và giao thức context manager. Mọi thay đổi đối với ý nghĩa `stock`, schema JSON hoặc cách ánh xạ `404` vẫn tập trung tại một nơi. Cố xóa hết vài dòng trùng này bằng một lớp nền có quá nhiều nhánh sync/async thường khiến quyền đóng tài nguyên khó theo dõi hơn.

### 5.3. Chính sách vòng đời của wrapper

Hai lớp cùng áp dụng chính sách:

1. Mới tạo: wrapper cho phép dùng, nhưng nơi tạo phải bảo đảm sẽ kết thúc vòng đời bằng context manager hoặc cơ chế `finally` tương ứng.
2. Vào context: được dùng trong đúng một scope, không cho lồng context trên cùng object.
3. Bắt đầu đóng: `_usable` chuyển sang `False` trước khi gọi xuống transport; mọi lời gọi mới bị từ chối.
4. Thoát context: wrapper không được mở lại, kể cả khi nó chỉ mượn transport.
5. Gọi đóng lặp sau đó: không gọi đóng transport thêm lần nữa.

`__exit__` và `__aexit__` không trả về giá trị truthy, nên không chủ động nuốt ngoại lệ trong thân khối. Khi `__enter__` hoàn tất, Python gọi `__exit__` khi rời khối, kể cả do ngoại lệ; `async with` sử dụng các phương thức bất đồng bộ tương ứng. Nếu bước vào context tự thất bại, không được trông đợi exit của chính context đó dọn tài nguyên đã cấp phát dở. Xem [đặc tả câu lệnh with](https://docs.python.org/3/reference/compound_stmts.html#the-with-statement) và [async with](https://docs.python.org/3/reference/compound_stmts.html#the-async-with-statement).

Trong ví dụ, bước enter không cấp phát tài nguyên mới; quyền sở hữu được xác định ngay khi lắp ghép. Đây cũng là lý do không tạo thêm đối tượng không liên quan trong biểu thức `with` sau khi đã tạo tài nguyên sở hữu nhưng chưa kịp giao cho scope bảo vệ.

**Giới hạn có chủ đích:** cờ `_usable` diễn tả wrapper không còn nhận việc, không chứng minh tài nguyên bên dưới đã đóng thành công. Fake đóng ngay và không sinh lỗi. Với adapter khác, nếu `close`/`aclose` thất bại, lỗi được truyền lên; wrapper này vẫn không được dùng lại và không tự thử đóng lại. Chính sách phục hồi, ghi nhận lỗi đóng và bảo toàn cả lỗi gốc lẫn lỗi dọn dẹp phải do tầng quản lý tài nguyên quyết định. Một lỗi trong exit có thể che khuất lỗi ở thân khối nếu không được xử lý rõ ràng.

Hai lớp minh họa cũng không dùng khóa hoặc theo dõi lời gọi đang hoạt động. Chúng không cam kết an toàn cho việc vừa gửi yêu cầu vừa đóng ở luồng/tác vụ khác. Điều kiện sử dụng là hoàn tất mọi công việc đang dùng wrapper trước khi thoát scope.

## 6. Sản phẩm mẫu: đặt scope bao quanh một đơn vị công việc hoàn chỉnh

**Kịch bản đầu-cuối:** Một thành phần lập báo cáo danh mục văn phòng phẩm cần lấy đúng hai mục `PEN-01` và `BOOK-02` từ fixture do ứng dụng sở hữu, rồi giao các giá trị cho bộ hiển thị sau khi kết thúc scope. Đầu vào là bảng hai sản phẩm ở mục 2.1, thứ tự đọc như trên và một fake transport mới cho mỗi cách lắp ghép. Không có dịch vụ bên ngoài hoặc dữ kiện cần tra cứu.

Sản phẩm hoàn chỉnh gồm mô hình/decoder ở mục 2, port/fake ở mục 3, hai client ở mục 5 và ba hàm mô tả scope ngay dưới đây. Các định nghĩa được trình bày nối tiếp, không cần thêm adapter mạng. Bảng đầu ra ở cuối mục là kết quả suy luận từ hợp đồng cho toàn bộ kịch bản, không phải báo cáo thực thi mã.

### 6.1. Một transport sở hữu cho nhiều lần đọc

```python
def describe_sync_scope() -> tuple[tuple[Product, Product], int]:
    transport = FakeSyncTransport()
    with CatalogClient(transport, owns_transport=True) as catalog:
        pen = catalog.get_product("PEN-01")
        book = catalog.get_product("BOOK-02")
    return (pen, book), transport.close_calls


async def describe_async_scope() -> tuple[tuple[Product, Product], int]:
    transport = FakeAsyncTransport()
    async with AsyncCatalogClient(
        transport,
        owns_transport=True,
    ) as catalog:
        pen = await catalog.get_product("PEN-01")
        book = await catalog.get_product("BOOK-02")
    return (pen, book), transport.close_calls
```

Đọc luồng của cả hai hàm: cùng hai SKU, cùng `Product`, cùng thứ tự giải mã; khi ra khỏi scope, fake đã được đóng một lần. Hai `Product` vẫn dùng được vì không còn phụ thuộc vào transport. Hai dòng `await` nối tiếp không tự tạo ra hai tác vụ đồng thời.

Vị trí đặt scope quan trọng hơn việc có dùng từ khóa `with` hay không. Nếu tạo client mới bên trong từng vòng lặp đọc một SKU, mỗi lần lặp lại có một vòng đời tài nguyên khác. Với pool thật, cách này làm mất cơ hội tái sử dụng giữa các lần đọc. HTTPX khuyến nghị dùng client có scope và tránh tạo nhiều async client trong vòng lặp nóng. Xem [HTTPX: Async Support](https://www.python-httpx.org/async/#opening-and-closing-clients).

Một phạm vi hợp lý phụ thuộc nơi SDK được dùng:

| Loại ứng dụng Python | Scope nên cân nhắc | Điểm đóng |
|---|---|---|
| Lệnh CLI đọc vài mục rồi xuất báo cáo | Toàn bộ lần thực hiện lệnh | Khi lệnh hoàn tất hoặc thoát do lỗi |
| Một công việc nền độc lập | Toàn bộ công việc | Sau khi mọi thao tác con kết thúc |
| Dịch vụ ASGI dùng client lâu dài | Vòng đời ứng dụng trong cùng môi trường async | Giai đoạn shutdown sau khi ngừng giao việc mới |
| Thành phần chỉ nhận client do ứng dụng truyền vào | Scope mượn nhỏ hơn scope của chủ sở hữu | Thành phần đóng wrapper; chủ ngoài đóng tài nguyên gốc |

Bảng này là gợi ý thiết kế vòng đời, không phải mã tích hợp máy chủ. Không tạo tài nguyên async toàn cục ngay lúc import rồi giả định nó hợp lệ ở mọi event loop, mọi worker hoặc sau khi tiến trình được nhân bản. Mỗi instance tài nguyên phải thuộc một vòng đời ứng dụng cụ thể.

### 6.2. Hai wrapper mượn cùng một fake transport

```python
def describe_borrowed_scope() -> tuple[Product, Product, int]:
    shared_transport = FakeSyncTransport()
    try:
        with CatalogClient(
            shared_transport,
            owns_transport=False,
        ) as first:
            pen = first.get_product("PEN-01")

        # first da het hieu luc, shared_transport van mo.
        with CatalogClient(
            shared_transport,
            owns_transport=False,
        ) as second:
            book = second.get_product("BOOK-02")
    finally:
        shared_transport.close()

    return pen, book, shared_transport.close_calls
```

Sau scope đầu, `first` không còn dùng được, nhưng `second` vẫn có thể mượn tài nguyên ngoài chưa đóng. Chủ sở hữu ngoài cùng đóng fake một lần trong `finally`. Không đổi cả hai wrapper sang `owns_transport=True`: scope đầu sẽ đóng tài nguyên mà scope sau còn cần.

Với phiên bản async, cùng nguyên tắc nhưng chủ ngoài phải dùng đường đóng bất đồng bộ. Không gọi `aclose()` rồi bỏ mặc coroutine. Không cho một wrapper đồng bộ và một wrapper async mượn tùy tiện cùng object chỉ vì tên phương thức của chúng giống nhau.

### 6.3. Đầu ra hoàn chỉnh và phân tích thiết kế

Hai giá trị đầu ra của phần báo cáo, viết đầy đủ các field, là:

| Vị trí | `sku` | `name` | `stock` |
|---|---|---|---:|
| `pen` | `PEN-01` | `But muc xanh` | 12 |
| `book` | `BOOK-02` | `So tay A5` | 7 |

Đối chiếu toàn bộ vòng đời theo từng hàm, không cộng số lần đóng của các fake độc lập:

| Cách lắp ghép | Giá trị trả về | Đường dẫn fake ghi nhận theo thứ tự | Trạng thái sau cùng |
|---|---|---|---|
| `describe_sync_scope` | `((pen, book), 1)` với hai `Product` trong bảng trên | `/products/PEN-01`, `/products/BOOK-02` | Wrapper hết hiệu lực; fake `closed=True`, `close_calls=1` |
| `describe_async_scope` khi được chờ hoàn tất | `((pen, book), 1)` với cùng nội dung hai `Product` | `/products/PEN-01`, `/products/BOOK-02` | Wrapper hết hiệu lực; fake `closed=True`, `close_calls=1` |
| `describe_borrowed_scope` | `(pen, book, 1)` với cùng nội dung hai `Product` | `/products/PEN-01`, `/products/BOOK-02` | Hai wrapper hết hiệu lực; fake chỉ đóng ở `finally` ngoài cùng, `close_calls=1` |

Trong cách mượn, sau scope đầu fake vẫn có `closed=False`, `close_calls=0`; đây là điều kiện để scope thứ hai còn dùng được. Bảng sản phẩm không chứa response hay transport nên bộ hiển thị không cần kéo dài vòng đời SDK.

Ba quyết định thiết kế tạo nên đầu ra này:

1. **Chia sẻ ý nghĩa, không chia sẻ ngầm tài nguyên:** Cả hai kiểu client đi qua `decode_product`, vì vậy cùng SKU và payload cho cùng field hoặc cùng loại lỗi. Mỗi ví dụ sở hữu một fake riêng; tính tương đương dữ liệu không đòi hỏi một pool chung giữa sync và async.
2. **Scope đặt ở cấp báo cáo:** Hai lượt đọc nằm trong một scope, thay vì một scope cho từng SKU. Với fake, điều có thể xác nhận bằng suy luận chỉ là hai đường dẫn và một lần đóng; lợi ích pooling thật là trách nhiệm của adapter/thư viện khác, không được suy ra từ bảng này.
3. **Tách trạng thái wrapper khỏi tài nguyên mượn:** `owns_transport=False` kết thúc quyền dùng của wrapper nhưng giữ fake cho bên mượn kế tiếp. `finally` ở chủ ngoài vẫn bảo đảm có đường dọn dẹp khi một lượt đọc thất bại.

**Nhánh ngoại lệ:** Xét một scope sở hữu tương tự nhưng lượt đọc thứ hai là `RULER-03`, không thay đổi fixture. SKU hợp lệ nên fake ghi nhận `/products/RULER-03` và trả `404`; decoder sinh `ProductNotFound`. Khi rời scope, fake đóng đúng một lần và lỗi đi ra ngoài vì exit không nuốt lỗi. Không có tuple kết quả thành công được trả cho biến thể này; nếu nơi gọi đã giữ `pen` trước lỗi thì bản thân giá trị đó vẫn tách rời. Với fake đã cho, thao tác đóng không phát sinh lỗi nên không có lỗi teardown thay thế lỗi nghiệp vụ.

## 7. Phân biệt ba vòng đời: dữ liệu, response và pool

Pool giữ tài nguyên có thể tái sử dụng giữa nhiều yêu cầu. Response đang đọc có thể chiếm một tài nguyên của pool. `Product` chỉ là giá trị nghiệp vụ sau khi giải mã.

```text
Vòng đời ứng dụng hoặc công việc
└── Vòng đời client / pool
    ├── Response A: nhận → đọc/đóng → trả quyền sử dụng tài nguyên
    ├── Response B: nhận → đọc/đóng → trả quyền sử dụng tài nguyên
    └── Không còn yêu cầu hoạt động → đóng client / pool

Product A và Product B là dữ liệu tách rời, có thể được giữ lại sau đó.
```

Đóng response không đồng nghĩa đóng cả pool. Hoàn thành một yêu cầu cũng không có nghĩa phải phá pool ngay. Ngược lại, giữ pool lâu không cho phép bỏ quên response chưa đọc xong.

Trong bài, hợp đồng `WireReply` loại bỏ response stream ở ranh giới transport. Nếu muốn có API streaming sau này, cần một hợp đồng khác thể hiện rõ scope và trách nhiệm đóng. Không trả generator/iterator ra ngoài context đã đóng tài nguyên mà iterator cần. HTTPX dùng context riêng cho streaming và yêu cầu người dùng tự bảo đảm `Response.aclose()` khi dùng chế độ streaming thủ công. Xem [HTTPX: Streaming responses](https://www.python-httpx.org/async/#streaming-responses).

Không được diễn giải fake ở trên như một triển khai pool. Nó không có hàng đợi chờ, giới hạn kết nối, kết nối rỗi, lease đang dùng hoặc cơ chế thu hồi. Trường `close_calls` chỉ cho biết luồng đóng logic của ví dụ, không cho biết bao nhiêu kết nối vật lý đã được tái sử dụng.

### Ánh xạ khái niệm sang HTTPX mà không mở kết nối

| Thiết kế trong bài | Khái niệm tương ứng khi đọc tài liệu HTTPX |
|---|---|
| Client đồng bộ có scope | `Client`, `with`, `close()` |
| Client bất đồng bộ có scope | `AsyncClient`, `async with`, `await aclose()` |
| Port `get` trả body hoàn chỉnh | Adapter cần chịu trách nhiệm response trước khi trả kết quả |
| Quyền sở hữu transport | Phải xác định cả quyền sở hữu HTTP client mà adapter bao bọc |
| Giữ một client cho nhiều yêu cầu | Cho phép thư viện quản lý và tái sử dụng pool phù hợp |

HTTPX `Client` cung cấp connection pooling và khuyến nghị context manager để dọn tài nguyên khi ra khỏi khối; có thể đóng tường minh bằng `close()`. Đây là hành vi của thư viện, không phải chức năng được cài đặt trong fake. Xem [HTTPX: Clients](https://www.python-httpx.org/advanced/clients/#usage).

Kích thước pool cũng cần được tách khỏi vòng đời. `max_connections` giới hạn số kết nối; `max_keepalive_connections` giới hạn số kết nối keep-alive được giữ lại; `keepalive_expiry` điều khiển thời gian giữ kết nối rỗi. Các khái niệm này không thay thế giới hạn số tác vụ của ứng dụng. Xem [HTTPX: Resource Limits](https://www.python-httpx.org/advanced/resource-limits/).

Tương tự, thời gian chờ lấy tài nguyên từ pool khác thời gian chờ kết nối hoặc chờ một phần dữ liệu. Không coi một read timeout là hạn chót cho toàn bộ công việc nhiều yêu cầu. Việc đặt giới hạn thời gian phải thuộc cấu hình có chủ sở hữu rõ ràng. Xem [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/#fine-tuning-the-configuration).

## 8. Ngoại lệ, tác vụ đang chạy và quá trình đóng

### 8.1. Lỗi nghiệp vụ không làm mất đường dọn dẹp

Ví dụ suy luận: trong một context sở hữu, ứng dụng đọc `PEN-01` rồi đọc `RULER-03`. Fake trả `404` cho SKU thứ hai, `decode_product` sinh `ProductNotFound`, sau đó exit đóng transport và ngoại lệ tiếp tục đi ra ngoài. Việc đóng không nên bị đặt sau dòng đọc thứ hai ở thân khối, vì dòng đó có thể không hoàn tất.

Phân chia lỗi giúp người gọi hiểu đúng vấn đề:

| Nguồn lỗi | Kiểu lỗi trong thiết kế | Ý nghĩa |
|---|---|---|
| SKU không đúng quy tắc trước khi gửi | `ValueError` | Đầu vào phía người gọi không hợp lệ |
| Wrapper đã kết thúc | `ClientClosed` | Vi phạm vòng đời |
| Danh mục không có sản phẩm | `ProductNotFound` | Kết quả nghiệp vụ không có dữ liệu |
| Có `200` nhưng body sai schema | `InvalidPayload` | Phản hồi không đúng hợp đồng |
| Mã trạng thái ngoài hợp đồng | `UnexpectedStatus` | Chưa có cách diễn giải nghiệp vụ được hỗ trợ |

Nếu sau này có adapter khác, adapter phải định nghĩa thêm cách ánh xạ lỗi tầng truyền tải, giữ nguyên nguyên nhân bằng exception chaining khi phù hợp. Không bắt mọi `Exception` rồi đổi thành “không tìm thấy sản phẩm”; cách đó làm mất khác biệt giữa dữ liệu không tồn tại và hạ tầng gặp lỗi.

### 8.2. Async không tự bảo đảm đóng sau mọi tình huống

Quy tắc thứ tự cho một ứng dụng async có nhiều tác vụ cùng mượn client:

```text
Mở client → bắt đầu nhóm công việc dùng client
          → hoàn tất hoặc hủy và chờ mọi công việc trong nhóm
          → đóng client
          → kết thúc môi trường async
```

Scope của client bao ngoài scope của nhóm công việc. Không tạo một tác vụ dùng client rồi rời `async with` trong khi tác vụ đó vẫn có thể tiếp tục. Việc một thư viện cho phép nhiều tác vụ gửi yêu cầu qua cùng async client không đồng nghĩa được đóng client đồng thời với các tác vụ đó.

Trong Python, việc hủy tác vụ đưa `CancelledError` vào coroutine tại cơ hội thích hợp. Dọn dẹp thường cần `try/finally`, và nếu xử lý ngoại lệ hủy thì thông thường phải truyền tiếp sau dọn dẹp. Xem [Python: Task Cancellation](https://docs.python.org/3.11/library/asyncio-task.html#task-cancellation).

Context manager giúp tập trung đường dọn dẹp nhưng không phải bảo đảm tuyệt đối rằng mọi thao tác dọn dẹp bất đồng bộ đều hoàn tất: việc đóng có thể bị hủy, gặp lỗi hoặc quá trình có thể bị kết thúc đột ngột. Adapter và ứng dụng chủ phải có chính sách shutdown phù hợp với runtime của chúng. Fake không chứa điểm chờ thực nên không thể minh họa các bảo đảm đó, và bài này không thêm cơ chế che chắn hủy một cách ngầm định.

### 8.3. Không dựa vào bộ thu gom rác

Một biến mất tên tham chiếu không phải là một sự kiện đóng tài nguyên đáng tin cậy. Đặc biệt, finalizer không phải nơi thuận tiện để hoàn tất các thao tác cần `await`. SDK nên có đường đóng tường minh và ví dụ sử dụng có scope; người gọi không phải đoán khi nào bộ thu gom rác sẽ chạy.

## Lỗi thường gặp và cách sửa

| Quyết định | Hậu quả | Hướng sửa |
|---|---|---|
| Sao chép decoder sang bản async | Hai API có thể chấp nhận schema khác nhau | Một decoder thuần và một bộ mô hình dùng chung |
| Tạo client bên trong từng lần đọc | Scope tài nguyên quá ngắn để tái sử dụng giữa các lần đọc | Tạo ở cấp đơn vị công việc, truyền xuống |
| Client mượn luôn đóng transport | Làm hỏng các bên còn dùng tài nguyên chung | Tách quyền đóng wrapper và quyền đóng tài nguyên gốc |
| Cho phép lồng context trên cùng wrapper | Khối trong có thể đóng thứ khối ngoài còn cần | Một wrapper, một scope, từ chối tái nhập |
| Trả response stream như thể nó là dữ liệu thường | Người gọi có thể giữ tài nguyên ngoài scope | Trả mô hình đã tách rời hoặc thiết kế API stream có scope riêng |
| Coi `_usable=False` là bằng chứng đóng thành công | Bỏ qua lỗi ở tầng dọn dẹp | Theo dõi lỗi teardown ở chủ sở hữu, không mở lại wrapper |
| Kết thúc event loop rồi mới đóng async client | Không còn môi trường thích hợp để hoàn tất dọn dẹp | Đóng trước khi kết thúc runtime async |
| Dùng fake để kết luận về tốc độ/pool thật | Suy luận vượt quá khả năng của mô hình | Chỉ dùng fake để hiểu hợp đồng và thứ tự sở hữu |

Không cần sửa mọi bài toán phân tán trong một client nhỏ. Ở mức bài này, điều quan trọng là không che giấu các giới hạn: không tự retry, không tự theo redirect, không có streaming, không có cache chia sẻ, không có lịch chạy nền và không có tuyên bố an toàn khi đóng đồng thời với yêu cầu. Mỗi phần mở rộng cần một hợp đồng riêng thay vì biến thành hành vi bất ngờ trong `get_product`.

## 9. Phân tích tình huống trên giấy

Các tình huống dưới đây chỉ cần đọc hợp đồng và theo dõi trạng thái, không thực thi mã hoặc gửi yêu cầu.

### Tình huống A: giữ kết quả sau scope

Một wrapper sở hữu fake đọc `PEN-01`, thoát context rồi giao `Product` cho bộ hiển thị. Bộ hiển thị có cần giữ client không?

**Đối chiếu:** không. `Product` gồm các giá trị tách rời, không có iterator hoặc phương thức đọc từ transport. Wrapper không còn dùng được, còn dữ liệu vẫn có ý nghĩa như một ảnh chụp tại thời điểm đọc. Điều đó không bảo đảm tồn kho sẽ luôn giữ nguyên trong hệ thống khác.

### Tình huống B: wrapper mượn đóng trước chủ sở hữu

Hai wrapper A và B mượn cùng một fake. A thoát context, sau đó B đọc `BOOK-02`. Chưa có ai đóng fake ở bên ngoài.

**Đối chiếu:** A đã hết hiệu lực; fake vẫn mở vì A không sở hữu nó; B có thể đọc và nhận `stock=7`. Chủ ngoài cùng vẫn phải đóng fake sau khi B kết thúc. Không được cho rằng A đã dọn thay trách nhiệm đó.

### Tình huống C: schema khác nhau giữa hai bản

Payload có `stock=true`. Một đề xuất sửa chỉ cho bản async là chuyển `bool` thành `int` trước khi tạo mô hình.

**Đối chiếu:** không chấp nhận đề xuất đó trong thiết kế hiện tại. Quy tắc tồn kho không cho boolean. Cả hai giao diện phải đi qua cùng decoder và cùng quy tắc mô hình, vì vậy đều sinh `InvalidPayload`. Nếu nghiệp vụ thực sự thay đổi, thay quy tắc dùng chung và mô tả lại hợp đồng, không đổi riêng một nhánh I/O.

### Tình huống D: công việc chưa hoàn tất khi client đóng

Một ứng dụng khởi tạo công việc async dùng client rồi thoát scope của client trước khi chờ công việc đó kết thúc.

**Đối chiếu:** quyền sử dụng tài nguyên đã thoát khỏi scope bảo vệ. Cần thay thứ tự vòng đời để mọi công việc hoàn tất hoặc được hủy và chờ kết thúc trước khi đóng client. Không giải quyết bằng cách bỏ đóng client hoặc bắt lỗi `ClientClosed` rồi tiếp tục vô hạn.

## Bài thực hành

Chỉ lập bảng và giải thích trên giấy từ fake/fixture trong bài. Không thực thi mã, mở socket, bổ sung transport thật hay gửi yêu cầu; các bài độc lập nên không cộng dồn trạng thái giữa chúng.

1. **Cơ bản, hai lượt đọc một chủ sở hữu.** Một `FakeSyncTransport` mới được giao cho `CatalogClient` với `owns_transport=True`. Trong một context, đọc `BOOK-02` rồi `PEN-01` và thoát bình thường. Lập bảng hai `Product` đủ ba field theo thứ tự, danh sách `paths`, `closed`, `close_calls` sau scope và khả năng gọi lại wrapper. Giải thích vì sao vẫn hiển thị được hai sản phẩm.
2. **Biên schema dùng chung.** Xét độc lập ba `WireReply(status=200)` với body JSON: A là `{"sku":"PEN-01","name":"But muc xanh","stock":0}`, B là `{"sku":"PEN-01","name":"But muc xanh","stock":true}`, C là `{"sku":"BOOK-02","name":"So tay A5","stock":7}`. Cả ba đều được giải mã với `expected_sku="PEN-01"`. Lập bảng chấp nhận/từ chối, kết quả hoặc loại lỗi và quy tắc quyết định. Nêu rõ việc đổi sync sang async có làm kết quả khác đi không.
3. **Ngoại lệ và giới hạn đầu vào.** Xét hai scope sync sở hữu, mỗi scope có một fake mới. Scope X đọc `PEN_01` ngay ở lượt đầu; scope Y đọc `PEN-01` rồi `RULER-03`. Không có khối bắt lỗi trong thân context, fake đóng bình thường. Với mỗi scope, ghi loại lỗi đi ra, `paths`, `close_calls`, khả năng còn dùng wrapper và dữ liệu đã tạo trước lỗi. Phân biệt lỗi trước transport với lỗi sau khi đã nhận `WireReply`.
4. **Tổng hợp quyền sở hữu async.** Một chủ ứng dụng giữ một `FakeAsyncTransport`. Wrapper A mượn để đọc `PEN-01`, kết thúc A; wrapper B mượn để đọc `BOOK-02`, kết thúc B; sau đó chủ ứng dụng đóng fake. Thiết kế bảng năm mốc: sau A đọc, sau A thoát, sau B đọc, sau B thoát, sau chủ đóng. Mỗi mốc nêu wrapper nào được dùng, fake đã đóng chưa và `close_calls`. Thêm quy tắc thứ tự nếu ứng dụng có các công việc async con, và nêu hậu quả nếu A bị gán nhầm quyền sở hữu. Không viết hoặc khởi chạy chương trình.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Theo thứ tự: `Product(sku="BOOK-02", name="So tay A5", stock=7)` rồi `Product(sku="PEN-01", name="But muc xanh", stock=12)`. `paths` là `[/products/BOOK-02, /products/PEN-01]`; sau scope, fake `closed=True`, `close_calls=1`. Wrapper không dùng lại được, lời gọi mới sinh `ClientClosed`. Hai giá trị vẫn hiển thị được vì không giữ tham chiếu tới tài nguyên I/O. Đảo thứ tự đọc không đổi schema hoặc quyền đóng.
2. A được chấp nhận với `stock=0`, vì số nguyên không âm có thể bằng không. B sinh `InvalidPayload`, do mô hình từ chối boolean dù boolean là lớp con của số nguyên. C cũng sinh `InvalidPayload`, nhưng do SKU trong body khác SKU mong đợi, không phải vì `BOOK-02` sai định dạng. Hai client phải có cùng kết quả vì quy tắc nằm trong decoder/mô hình chung, không nằm ở thao tác `await`.
3. X sinh `ValueError` từ `product_path`; `paths=[]` vì transport chưa được gọi; chưa có `Product`. Y ghi `[/products/PEN-01, /products/RULER-03]`, tạo được `pen` với ba field như bài 1 rồi sinh `ProductNotFound` cho lượt thứ hai. Với cả X và Y, thoát context vẫn đóng fake một lần nên `close_calls=1`, wrapper hết hiệu lực. `pen` đã gán trong Y vẫn là dữ liệu độc lập, nhưng luồng đang lan truyền lỗi chứ không tự trả một kết quả tổng hợp thành công. Hai lỗi khác tầng nên không đổi mọi lỗi thành “không tìm thấy”.
4. Bảng mốc đúng là:

   | Mốc | Quyền dùng wrapper | Fake `closed` | `close_calls` |
   |---|---|---|---:|
   | A đọc xong, còn trong context | A dùng được; B chưa tạo | `False` | 0 |
   | A thoát | A hết hiệu lực; B chưa tạo | `False` | 0 |
   | B đọc xong, còn trong context | A hết hiệu lực; B dùng được | `False` | 0 |
   | B thoát | Cả A và B hết hiệu lực | `False` | 0 |
   | Chủ hoàn tất việc đóng | Không wrapper nào còn dùng được | `True` | 1 |

   Cả A và B phải có `owns_transport=False`; chủ ngoài hoàn tất hoặc hủy rồi chờ mọi công việc con kết thúc, sau đó chờ `aclose()` và cuối cùng mới kết thúc môi trường async. Nếu A sở hữu, A thoát sẽ đóng fake; B không thể đọc và fake sẽ sinh `ClientClosed`. Bỏ đóng ở chủ không phải cách sửa: cần trả lại đúng quyền sở hữu cho từng tầng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng dùng `Product` không có nghĩa hai client được dùng chung một đối tượng transport sync/async?
2. `WireReply` đã chứa body bytes bảo đảm điều gì về response theo hợp đồng port? Nó có tự chứng minh pool đã đóng không?
3. Vì sao không gộp hai API thành một phương thức trả `Product | Awaitable[Product]` theo cờ?
4. Điều gì xảy ra nếu `close()` ném lỗi sau khi `_usable` đã chuyển thành `False`? Có thể dùng lại wrapper để coi như chưa đóng không?
5. Vì sao hai lần `await get_product` nối tiếp không chứng minh xử lý đồng thời, và fake async không chứng minh được điều gì về cancellation?
6. Vì sao kiểm tra 8192 bytes trong decoder và việc đóng response sau mỗi lượt đọc không thay thế việc quản lý vòng đời pool?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `Product` chỉ mang giá trị; transport có giao thức gọi/đóng và các ràng buộc runtime riêng. Một transport đồng bộ không tự có hợp đồng coroutine phù hợp cho async, nên chia sẻ mô hình không cấp quyền chia sẻ tùy tiện tài nguyên I/O.
2. Port cam kết body đã được đọc xong và không chuyển response stream còn sống cho SDK; adapter phải hoàn tất dọn response trước khi trả kết quả. Pool có vòng đời dài hơn từng response, nên nhận một `WireReply` không có nghĩa pool đã đóng.
3. Kiểu trả về theo cờ làm người gọi phải phân nhánh xem có cần `await`, đồng thời che khuất cách dùng context manager. Hai lớp mỏng có tên nghiệp vụ nhất quán nhưng chữ ký I/O rõ ràng giúp tránh nhầm coroutine với kết quả.
4. Lỗi đóng truyền lên, wrapper vẫn hết hiệu lực và các lần đóng sau không tự thử lại. `_usable=False` chỉ chứng minh wrapper ngừng nhận việc; chủ tài nguyên cần chính sách xử lý lỗi teardown, không mở lại wrapper hoặc tuyên bố transport đã đóng thành công.
5. Mỗi `await` hoàn tất trước khi câu tiếp theo bắt đầu nên hai lượt đó là tuần tự. Fake không có điểm chờ thực nên không chứng minh được việc hủy chen ngang lúc I/O/đóng, khả năng chịu tranh chấp hay độ an toàn khi có tác vụ còn hoạt động; đó là giới hạn của mô hình.
6. Giới hạn bytes là hậu kiểm một body đã nằm trong bộ nhớ, không giới hạn tài nguyên trong lúc nhận dữ liệu. Đóng response kết thúc tài nguyên của một lượt đọc, còn pool phải sống qua các lượt đọc cần tái sử dụng và được chủ sở hữu đóng sau khi mọi bên dùng kết thúc. Ba trách nhiệm này khác nhau và không thay thế nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Cả hai client dùng đúng một `Product` và `decode_product`, không có bản schema riêng theo chế độ I/O.
- [ ] Chữ ký sync trả trực tiếp; chữ ký async và đường đóng async được chờ ở scope phù hợp.
- [ ] Từng wrapper khai báo tường minh `owns_transport`; một tài nguyên gốc chỉ được giao cho một chủ đóng.
- [ ] Scope chứa toàn bộ lượt đọc của đơn vị công việc, không tạo wrapper sở hữu mới cho từng SKU.
- [ ] Port ghi rõ body đã được đọc hết và response đã được dọn trước khi trả `WireReply`; không trả iterator giữ tài nguyên ẩn.
- [ ] Bảng đối chiếu trên giấy phủ `stock=0`, boolean bị từ chối, SKU không khớp và mã `404`, với đúng loại kết quả/lỗi.
- [ ] Khi thân context thất bại, đường exit vẫn được theo dõi; wrapper hết hiệu lực nhưng không bị nhầm với bằng chứng teardown thành công.
- [ ] Wrapper mượn thoát không đóng fake; chủ ngoài vẫn có đường đóng sau mọi bên mượn kể cả khi có lỗi.
- [ ] Mọi công việc con hoàn tất hoặc được hủy và chờ kết thúc trước lúc đóng async client và kết thúc runtime.
- [ ] Fixture chỉ chứa danh mục hư cấu thuộc ứng dụng, không có endpoint, credential, socket hoặc nhánh fallback sang mạng thật.
- [ ] Phần phân tích ghi rõ `close_calls` không đo số kết nối, pooling, thông lượng hay bảo đảm cancellation của thư viện thật.

## Kết luận

Điểm dùng chung của SDK sync và async nằm ở dữ liệu và ý nghĩa nghiệp vụ, không nằm ở việc ép hai mô hình I/O dùng một tài nguyên. Một thiết kế dễ duy trì có mô hình tách rời, decoder thuần, hai giao diện I/O rõ ràng, quyền sở hữu công khai và scope bao trọn mọi bên đang sử dụng tài nguyên.

Context manager là cách biểu đạt vòng đời. Để nó có tác dụng, cần đặt đúng scope, đóng response đúng cấp, chờ công việc con trước khi đóng pool và không hứa nhiều hơn những gì adapter thực sự bảo đảm.

## Tài liệu tham khảo

- [Python 3.11: dataclasses](https://docs.python.org/3.11/library/dataclasses.html): Tra cứu các tùy chọn `frozen`, `slots` và cơ chế mô hình dữ liệu; đối chiếu với kiểm tra giá trị do `__post_init__` trong bài tự thực hiện.
- [Python 3.11: câu lệnh with](https://docs.python.org/3.11/reference/compound_stmts.html#the-with-statement): Tra cứu thứ tự enter/exit, ngoại lệ và điều kiện gọi phương thức dọn dẹp của context manager đồng bộ.
- [Python 3.11: câu lệnh async with](https://docs.python.org/3.11/reference/compound_stmts.html#the-async-with-statement): Tra cứu giao thức `__aenter__`/`__aexit__` và các bước được chờ trong context bất đồng bộ.
- [Python 3.11: Task Cancellation](https://docs.python.org/3.11/library/asyncio-task.html#task-cancellation): Đối chiếu `CancelledError`, dọn dẹp và việc truyền tiếp ngoại lệ hủy khi thiết kế vòng đời công việc.
- [HTTPX: Clients](https://www.python-httpx.org/advanced/clients/#usage): Tra cứu scope client, context manager và connection pooling; phân biệt chức năng thư viện thật với fake chỉ theo dõi quyền sở hữu trong bài.
- [HTTPX: Async Support](https://www.python-httpx.org/async/): Tra cứu `AsyncClient`, cách mở/đóng và trách nhiệm dọn streaming response; chỉ dùng làm nguồn thiết kế, không bổ sung I/O thật vào ví dụ.
