# Dùng repository để tách model lưu trữ, schema API và đối tượng nghiệp vụ khi cần thay thế hạ tầng

> **Trọng tâm bài học:** Tách model lưu trữ, đối tượng nghiệp vụ và schema API để thay adapter mà không làm đổi luật báo giá hay hợp đồng công khai. **Nguyên tắc cốt lõi:** Repository trả về đối tượng nghiệp vụ theo một hợp đồng rõ ràng; mapper chỉ chuyển biểu diễn, còn tính tương thích phải được kiểm chứng bằng hành vi và kiểm thử hợp đồng.

## Mục tiêu học tập

- Phân biệt trách nhiệm của model lưu trữ, đối tượng nghiệp vụ và schema API trên cùng một sản phẩm.
- Thiết kế cổng `ProductRepository` theo nhu cầu báo giá, không để kiểu dữ liệu SQLite hoặc ORM lọt qua cổng.
- Ánh xạ dữ liệu lưu trữ thành `Product` và phân biệt không tìm thấy, lỗi truy cập kho và dữ liệu không hợp lệ.
- Thay adapter SQLite bằng adapter bộ nhớ mà giữ nguyên kết quả công khai của ca sử dụng.
- Viết kiểm thử hợp đồng và xác định những bảo đảm về giao dịch, đồng thời mà ví dụ chỉ đọc chưa cung cấp.

## 1. Ba cách biểu diễn một dữ kiện

Trong ứng dụng Python có API và cơ sở dữ liệu, một sản phẩm có thể xuất hiện dưới ba hình thức:

- **Model lưu trữ** mô tả cách dữ liệu được cất: tên cột, khóa, kiểu dữ liệu, mã trạng thái, quan hệ và chỉ mục. Một bản ghi SQLite, một đối tượng ORM và một tài liệu trong kho dữ liệu đều thuộc phía này.
- **Đối tượng nghiệp vụ** mô tả ý nghĩa và hành vi: sản phẩm có được bán không, số lượng nào hợp lệ, báo giá được tính thế nào. Nó không cần biết HTTP hay câu lệnh SQL.
- **Schema API** mô tả hợp đồng với bên gọi: trường bắt buộc, kiểu đầu vào, tên trường JSON và cấu trúc phản hồi. Schema này không nên tự thay đổi chỉ vì bảng được đổi tên.

Repository là cổng để lớp ứng dụng lấy hoặc lưu đối tượng nghiệp vụ mà không trực tiếp thao tác với cơ chế lưu trữ. Adapter triển khai cổng đó cho SQLite, một ORM hoặc một dịch vụ lưu trữ khác. Các hàm ánh xạ chuyển đổi giữa bản ghi lưu trữ và đối tượng nghiệp vụ; adapter API chuyển đổi giữa JSON và dữ liệu mà ca sử dụng cần.

Ví dụ trong bài dùng dữ liệu giả lập của một danh mục sản phẩm:

| Ý nghĩa | Lưu trữ SQLite | Nghiệp vụ Python | API JSON |
| --- | --- | --- | --- |
| Mã sản phẩm | `item_code` | `Product.sku` | `sku` |
| Giá một đơn vị | `amount_vnd` | `Product.unit_price_vnd` | `unit_price_vnd` trong phản hồi |
| Có được bán không | `state_code`: `A` hoặc `H` | `Product.saleable` | Không nhận trường này từ bên gọi |
| Số lượng yêu cầu | Không phải cột sản phẩm | Tham số của `Product.quote()` | `qty` |
| Thành tiền | Không lưu trong bảng sản phẩm | Kết quả tính báo giá | `total_vnd` |

Việc tách ba biểu diễn giúp thay đổi từng phía có kiểm soát. Chuyển `state_code` thành một cột boolean không buộc API đổi theo; đổi `qty` thành `quantity` trong một phiên bản API mới không buộc sửa bảng sản phẩm.

Sau bài này, người học cần thiết kế được một repository nhỏ theo ca sử dụng, đặt phép ánh xạ đúng phía, thay adapter mà không đổi luật nghiệp vụ và kiểm tra được giới hạn của khả năng thay thế đó.

## 2. Đặt ranh giới trước khi viết lớp

Luồng chạy của một yêu cầu báo giá:

```mermaid
flowchart TD
    A["JSON đầu vào"] --> B["Adapter API kiểm tra QuoteRequest"]
    B --> C["QuoteService"]
    C --> D["Cổng ProductRepository"]
    D -->|"chọn tại điểm lắp ghép"| E["Adapter SQLite"]
    D -->|"hoặc chọn bộ nhớ"| F["Adapter bộ nhớ"]
    E --> G["Bản ghi ProductRow"]
    G --> H["Mapper tạo Product"]
    H --> I["Product.quote áp dụng quy tắc"]
    F --> I
    I --> J["Đối tượng Quote"]
    J --> K["QuoteResponse chọn trường công khai"]
    K --> L["JSON đầu ra"]
```

Sơ đồ thể hiện luồng gọi và dữ liệu trả về; hai nhánh adapter là hai lựa chọn thay thế, không phải hai kho cùng được gọi cho một báo giá. Đây không phải quy tắc import. Về phụ thuộc mã nguồn:

```text
adapter API ───────→ ca sử dụng ───────→ mô hình nghiệp vụ
adapter SQLite ───→ cổng repository ──→ mô hình nghiệp vụ
điểm lắp ghép ─────→ các triển khai cụ thể
```

Lớp nghiệp vụ không import `sqlite3`, ORM, FastAPI hoặc Flask. Ca sử dụng biết cổng repository nhưng không chọn loại cơ sở dữ liệu. Điểm lắp ghép, thường là nơi khởi tạo ứng dụng, chọn triển khai và truyền nó vào ca sử dụng.

### Chọn cổng theo công việc cần làm

Đối với báo giá một sản phẩm, cổng đầu tiên chỉ cần:

```python
class ProductRepository(Protocol):
    def get_by_sku(self, sku: str) -> Product | None:
        raise NotImplementedError
```

`None` có nghĩa là không tìm thấy. Nó không có nghĩa là kết nối cơ sở dữ liệu thất bại. Kết quả là `Product`, không phải `sqlite3.Row`, ORM model, query builder hay session đang mở.

Chưa cần tạo một `GenericRepository[T]` với toàn bộ `create`, `read`, `update`, `delete`, `filter`, `join`. Một giao diện nhận biểu thức lọc của ORM vẫn khiến phía gọi phụ thuộc ORM, dù tên lớp có chữ repository. Khi có nhu cầu tìm kiếm, hãy đặt một thao tác có ý nghĩa như `list_saleable(limit, cursor)`, kèm hợp đồng thứ tự và phân trang rõ ràng.

### Khi nào đáng tách?

Repository đặc biệt hữu ích khi luật nghiệp vụ đã đáng kể, nhiều điểm vào cùng dùng dữ liệu, cần kiểm thử không phụ thuộc cơ sở dữ liệu, hoặc có khả năng thay cơ chế lưu trữ. Một chương trình CRUD nhỏ có thể dùng model ORM và schema API tương đối trực tiếp; không cần sao chép mọi trường qua ba lớp chỉ để đủ mẫu kiến trúc. Tuy nhiên, không trả nguyên model lưu trữ ra API vẫn giúp tránh lộ trường nội bộ và tránh khóa hợp đồng API vào cấu trúc bảng.

## 3. Ví dụ hoàn chỉnh: báo giá với hai adapter

Ví dụ chỉ thực hiện **đọc và tính báo giá**, không đặt hàng hay giữ tồn kho. Giá dùng số nguyên đồng Việt Nam; không dùng `float` cho tiền. Đổi sang tiền tệ có đơn vị lẻ cần một mô hình tiền và quy tắc làm tròn riêng, không chỉ đổi hậu tố tên trường.

Mã dưới đây dùng thư viện chuẩn trên Python 3.11 trở lên. Người học có thể lưu thành `repository_demo.py`. Các nhóm được đặt trong một tệp để tiện theo dõi; ở dự án lớn, chúng có thể nằm trong các module `domain`, `application`, `adapters` và `bootstrap` riêng.

```python
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Protocol


# ----- Nghiệp vụ: không biết HTTP hay SQLite -----
class RuleViolation(Exception):
    pass


@dataclass(frozen=True)
class Quote:
    sku: str
    quantity: int
    unit_price_vnd: int
    total_vnd: int


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_price_vnd: int
    saleable: bool

    def __post_init__(self) -> None:
        if not isinstance(self.sku, str) or not self.sku.strip():
            raise ValueError("Product phải có mã")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Product phải có tên")
        if type(self.unit_price_vnd) is not int or self.unit_price_vnd < 0:
            raise ValueError("Giá phải là số nguyên không âm")
        if type(self.saleable) is not bool:
            raise ValueError("Trạng thái bán phải là boolean")

    def quote(self, quantity: int) -> Quote:
        # Bảo vệ cả lời gọi từ CLI hoặc tác vụ nền, không chỉ từ API.
        if type(quantity) is not int or quantity <= 0:
            raise RuleViolation("Số lượng phải là số nguyên dương")
        if not self.saleable:
            raise RuleViolation("Sản phẩm hiện không được bán")
        return Quote(
            sku=self.sku,
            quantity=quantity,
            unit_price_vnd=self.unit_price_vnd,
            total_vnd=self.unit_price_vnd * quantity,
        )


# ----- Cổng và ca sử dụng -----
class ProductNotFound(Exception):
    pass


class RepositoryUnavailable(Exception):
    pass


class RepositoryDataError(Exception):
    pass


class ProductRepository(Protocol):
    def get_by_sku(self, sku: str) -> Product | None:
        raise NotImplementedError


class QuoteService:
    def __init__(self, products: ProductRepository) -> None:
        self.products = products

    def quote(self, sku: str, quantity: int) -> Quote:
        product = self.products.get_by_sku(sku)
        if product is None:
            raise ProductNotFound(sku)
        return product.quote(quantity)


# ----- Adapter bộ nhớ cho dữ liệu giả lập -----
class InMemoryProductRepository:
    def __init__(self, products: list[Product]) -> None:
        self._products = {p.sku: p for p in products}

    def get_by_sku(self, sku: str) -> Product | None:
        return self._products.get(sku)


# ----- Model lưu trữ và adapter SQLite -----
@dataclass(frozen=True)
class ProductRow:
    item_code: str
    title: str
    amount_vnd: int
    state_code: str


def row_to_product(row: ProductRow) -> Product:
    if row.state_code not in {"A", "H"}:
        raise RepositoryDataError("Mã trạng thái không được hỗ trợ")
    try:
        return Product(
            sku=row.item_code,
            name=row.title,
            unit_price_vnd=row.amount_vnd,
            saleable=row.state_code == "A",
        )
    except ValueError as exc:
        raise RepositoryDataError("Bản ghi sản phẩm không hợp lệ") from exc


class SqliteProductRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def get_by_sku(self, sku: str) -> Product | None:
        try:
            cursor = self.connection.execute(
                "SELECT item_code, title, amount_vnd, state_code "
                "FROM product_rows WHERE item_code = ?",
                (sku,),
            )
            try:
                record = cursor.fetchone()
            finally:
                cursor.close()
        except sqlite3.Error as exc:
            raise RepositoryUnavailable("Không đọc được kho sản phẩm") from exc

        if record is None:
            return None
        return row_to_product(ProductRow(*record))


def new_fixture_db() -> sqlite3.Connection:
    # Chỉ tạo dữ liệu học tập cục bộ, không kết nối hệ thống thật.
    connection = sqlite3.connect(":memory:")
    connection.execute(
        "CREATE TABLE product_rows ("
        "item_code TEXT PRIMARY KEY, "
        "title TEXT NOT NULL, "
        "amount_vnd INTEGER NOT NULL CHECK (amount_vnd >= 0), "
        "state_code TEXT NOT NULL CHECK (state_code IN ('A', 'H')))"
    )
    connection.executemany(
        "INSERT INTO product_rows VALUES (?, ?, ?, ?)",
        [
            ("P-001", "Sổ tay", 45000, "A"),
            ("P-002", "Bút thử mẫu", 12000, "H"),
        ],
    )
    connection.commit()
    return connection


# ----- Schema và adapter API, độc lập với model lưu trữ -----
class InvalidPayload(Exception):
    pass


@dataclass(frozen=True)
class QuoteRequest:
    sku: str
    qty: int

    @classmethod
    def from_json(cls, body: object) -> QuoteRequest:
        if not isinstance(body, dict) or set(body) != {"sku", "qty"}:
            raise InvalidPayload("Cần đúng hai trường sku và qty")
        sku = body["sku"]
        qty = body["qty"]
        if not isinstance(sku, str) or not 1 <= len(sku.strip()) <= 64:
            raise InvalidPayload("sku phải là chuỗi từ 1 đến 64 ký tự")
        # bool là lớp con của int trong Python; không nhận true làm số lượng.
        if type(qty) is not int or not 1 <= qty <= 100:
            raise InvalidPayload("qty phải là số nguyên từ 1 đến 100")
        return cls(sku=sku.strip(), qty=qty)


@dataclass(frozen=True)
class QuoteResponse:
    sku: str
    qty: int
    unit_price_vnd: int
    total_vnd: int

    @classmethod
    def from_quote(cls, quote: Quote) -> QuoteResponse:
        return cls(
            sku=quote.sku,
            qty=quote.quantity,
            unit_price_vnd=quote.unit_price_vnd,
            total_vnd=quote.total_vnd,
        )

    def to_json(self) -> dict[str, object]:
        # Danh sách trường công khai được chọn rõ ràng.
        return {
            "sku": self.sku,
            "qty": self.qty,
            "unit_price_vnd": self.unit_price_vnd,
            "total_vnd": self.total_vnd,
        }


def quote_endpoint(
    body: object, service: QuoteService
) -> tuple[int, dict[str, object]]:
    # Hàm minh họa biên HTTP: nhận JSON đã giải mã, trả status và JSON.
    try:
        request = QuoteRequest.from_json(body)
        quote = service.quote(request.sku, request.qty)
        return 200, QuoteResponse.from_quote(quote).to_json()
    except InvalidPayload:
        return 400, {"error": "invalid_payload"}
    except ProductNotFound:
        return 404, {"error": "product_not_found"}
    except RuleViolation:
        return 422, {"error": "quote_not_allowed"}
    except RepositoryUnavailable:
        return 503, {"error": "catalog_unavailable"}
    except RepositoryDataError:
        return 500, {"error": "internal_data_error"}


if __name__ == "__main__":
    # Điểm lắp ghép chọn adapter; QuoteService không tự mở kết nối.
    connection = new_fixture_db()
    try:
        service = QuoteService(SqliteProductRepository(connection))
        print(quote_endpoint({"sku": "P-001", "qty": 2}, service))
    finally:
        connection.close()
```

Chạy ví dụ bằng `python repository_demo.py`. Kết quả mong đợi là:

```text
(200, {'sku': 'P-001', 'qty': 2, 'unit_price_vnd': 45000, 'total_vnd': 90000})
```

### Những quyết định quan trọng trong ví dụ

**API không cấp giá cho nghiệp vụ.** Bên gọi chỉ gửi `sku` và `qty`; đơn giá đến từ repository. Thêm `unit_price_vnd` vào JSON đầu vào bị từ chối, thay vì để bên gọi ghi đè dữ liệu tin cậy. Chính sách từ chối trường lạ là lựa chọn của API này, không phải quy tắc bắt buộc cho mọi API.

**Hai mức kiểm tra có mục đích khác nhau.** `QuoteRequest` bảo vệ hợp đồng HTTP, gồm giới hạn `qty <= 100`. `Product.quote()` bảo vệ quy tắc số lượng nguyên dương và điều kiện được bán cho mọi điểm vào. Giới hạn 100 ở đây là chính sách riêng của API minh họa. Nếu đó là giới hạn nghiệp vụ cho mọi kênh, phải chuyển nó vào miền nghiệp vụ hoặc ca sử dụng dùng chung.

**Phép ánh xạ nằm ở biên lưu trữ.** `ProductRow` biết tên cột và mã `A/H`; `Product` chỉ biết `saleable`. Nếu đổi bảng hoặc ORM, thay adapter và mapper, không thêm điều kiện theo loại cơ sở dữ liệu vào `Product.quote()`.

**Lỗi dữ liệu không bị biến thành “không tìm thấy”.** Không có bản ghi trả `None`; đọc kho thất bại ném `RepositoryUnavailable`; bản ghi đọc được nhưng không hợp lệ ném `RepositoryDataError`. Adapter HTTP chọn mã phản hồi, repository không biết mã HTTP. Nhánh gom `sqlite3.Error` trong ví dụ là tối giản; ứng dụng thật cần phân loại thêm lỗi cấu hình, lỗi truy vấn và lỗi tạm thời trước khi quyết định có thể thử lại hay không.

**Không có tải lười ngoài repository.** Kết quả là dataclass thuần, không cần connection đang mở để lấy tên hay tính báo giá. Các đối tượng mẫu bất biến nên adapter bộ nhớ không gặp việc phía gọi sửa trực tiếp đối tượng đang giữ trong kho. Nếu dùng entity khả biến, cần chọn và kiểm thử rõ cơ chế sao chép, theo dõi thay đổi hoặc lưu tường minh.

**Schema API được chọn tường minh.** Không trả `record.__dict__`, ORM model hay toàn bộ `Product`. Trường nội bộ được thêm sau này sẽ không tự xuất hiện trong phản hồi.

### Nhánh ngoại lệ và tiêu chí hoàn thành

Với cùng bộ dữ liệu cục bộ, `P-001` có giá 45000 VND và trạng thái `A`; yêu cầu `{"sku": "P-001", "qty": 2}` phải đi từ schema đầu vào qua repository, luật nghiệp vụ rồi ra đúng phản hồi 200 có `total_vnd = 90000`. Các nhánh sau phải được phân biệt, không gom thành một lỗi chung:

| Đầu vào hoặc sự cố | Kết quả công khai | Lý do |
| --- | --- | --- |
| `{"sku": "P-002", "qty": 1}` | `422`, `quote_not_allowed` | Sản phẩm tồn tại nhưng đang bị ẩn, không thỏa luật được bán |
| `{"sku": "UNKNOWN", "qty": 1}` | `404`, `product_not_found` | Repository đọc thành công và không có bản ghi |
| `{"sku": "P-001", "qty": true}` | `400`, `invalid_payload` | JSON boolean không phải số lượng nguyên hợp lệ của API |
| Adapter không đọc được kho | `503`, `catalog_unavailable` | Lỗi hạ tầng khác với SKU không tồn tại |
| Mapper nhận `state_code = "?"` | `500`, `internal_data_error` | Không được mặc định dữ liệu trạng thái lạ thành được bán |

Hàm minh họa nhận đối tượng Python sau bước giải mã JSON: giá trị `true` trong JSON tương ứng `True` trong lời gọi Python. Chi tiết lỗi lưu trữ chỉ dành cho nhật ký nội bộ; phản hồi không chứa câu SQL hoặc thông tin kết nối.

## 4. Kiểm chứng hợp đồng thay vì chỉ thay tên lớp

Một fake chạy được chưa chứng minh adapter thật tương thích. Cần cùng một bộ kiểm thử hợp đồng cho những triển khai tuyên bố cùng hỗ trợ một hành vi.

Lưu mã sau thành `test_repository_demo.py`, cạnh tệp ví dụ. Chạy bằng `python -m unittest -v test_repository_demo.py`.

```python
import unittest

from repository_demo import (
    InMemoryProductRepository,
    Product,
    ProductRow,
    QuoteService,
    RepositoryDataError,
    SqliteProductRepository,
    new_fixture_db,
    quote_endpoint,
    row_to_product,
)


class RepositoryContractTests(unittest.TestCase):
    def setUp(self):
        self.connection = new_fixture_db()
        self.repositories = {
            "memory": InMemoryProductRepository([
                Product("P-001", "Sổ tay", 45000, True),
                Product("P-002", "Bút thử mẫu", 12000, False),
            ]),
            "sqlite": SqliteProductRepository(self.connection),
        }

    def tearDown(self):
        self.connection.close()

    def test_existing_and_missing_product(self):
        for name, repository in self.repositories.items():
            with self.subTest(adapter=name):
                product = repository.get_by_sku("P-001")
                self.assertIsInstance(product, Product)
                self.assertEqual(product.quote(2).total_vnd, 90000)
                self.assertIsNone(repository.get_by_sku("UNKNOWN"))

    def test_same_public_response(self):
        for name, repository in self.repositories.items():
            with self.subTest(adapter=name):
                service = QuoteService(repository)
                status, body = quote_endpoint(
                    {"sku": "P-001", "qty": 2}, service
                )
                self.assertEqual(status, 200)
                self.assertEqual(body, {
                    "sku": "P-001", "qty": 2,
                    "unit_price_vnd": 45000, "total_vnd": 90000,
                })
                self.assertEqual(
                    quote_endpoint({"sku": "P-002", "qty": 1}, service),
                    (422, {"error": "quote_not_allowed"}),
                )
                self.assertEqual(
                    quote_endpoint({"sku": "UNKNOWN", "qty": 1}, service),
                    (404, {"error": "product_not_found"}),
                )

    def test_api_does_not_accept_price_or_boolean_quantity(self):
        service = QuoteService(self.repositories["memory"])
        for body in (
            {"sku": "P-001", "qty": True},
            {"sku": "P-001", "qty": 0},
            {"sku": "P-001", "qty": 2, "unit_price_vnd": 1},
        ):
            with self.subTest(body=body):
                self.assertEqual(quote_endpoint(body, service)[0], 400)

    def test_domain_object_outlives_connection(self):
        connection = new_fixture_db()
        try:
            product = SqliteProductRepository(connection).get_by_sku("P-001")
        finally:
            connection.close()
        self.assertIsNotNone(product)
        self.assertEqual(product.quote(3).total_vnd, 135000)

    def test_unknown_storage_state_is_not_silently_accepted(self):
        with self.assertRaises(RepositoryDataError):
            row_to_product(ProductRow("P-003", "Dữ liệu cũ", 5000, "?"))
```

Các kiểm thử trên tập trung vào hợp đồng đọc. Chúng không chứng minh độ bền khi tiến trình dừng, khả năng truy cập đồng thời hay hiệu năng. Với hệ quản trị thật, bổ sung kiểm thử tích hợp cho schema, chỉ mục, driver, migration và vòng đời kết nối. Khi adapter dùng mạng, bổ sung tình huống timeout và lỗi xác thực bằng môi trường thử nghiệm phù hợp; không giả định bộ nhớ mô phỏng được các lỗi đó.

## 5. Thay hạ tầng và giữ đúng ngữ nghĩa

Để thay SQLite bằng một triển khai khác, giữ nguyên `ProductRepository`, `Product`, `QuoteService` và schema phản hồi. Viết mapper từ model của hạ tầng mới sang `Product`, rồi đổi cấu hình tại điểm lắp ghép:

```python
# Cùng một ca sử dụng, khác triển khai.
service = QuoteService(
    InMemoryProductRepository([
        Product("P-001", "Sổ tay", 45000, True),
        Product("P-002", "Bút thử mẫu", 12000, False),
    ])
)
```

Khả năng thay thế không tự động xuất hiện chỉ vì hai lớp có cùng tên phương thức. Cần giữ cả các điều sau:

| Thuộc tính hợp đồng | Điều cần xác định khi đổi hạ tầng |
| --- | --- |
| Định danh | SKU có phân biệt hoa thường không, có chuẩn hóa khoảng trắng không? |
| Không tìm thấy | Vẫn trả `None`, hay triển khai mới vô tình ném ngoại lệ khác? |
| Chuyển đổi kiểu | Giá có giữ số nguyên VND không, có thể bị chuyển thành chuỗi hoặc số thực không? |
| Dữ liệu chưa hợp lệ | Trạng thái lạ có bị từ chối thay vì mặc định thành được bán không? |
| Tính mới của dữ liệu | Cache hay bản sao đọc có thể trả giá cũ trong bao lâu? |
| Vòng đời | Kết quả có dùng được sau khi đóng session không? |
| Lỗi | Timeout có được phân biệt với không tồn tại không? |
| Chi phí truy vấn | Một lời gọi có phát sinh truy vấn cho từng dòng hoặc tải toàn bộ bảng không? |

Nếu kho mới chỉ hỗ trợ nhất quán cuối cùng, không thể tuyên bố nó giữ nguyên mọi bảo đảm của ca sử dụng vốn cần đọc-ngay-sau-ghi. Phải thay thiết kế, bổ sung cơ chế bảo đảm hoặc công khai thay đổi hợp đồng. Repository che cách truy cập dữ liệu; nó không xóa khác biệt về giao dịch, độ trễ và tính nhất quán.

### Đọc báo giá không đồng nghĩa đặt hàng

Giá trong phản hồi có thể thay đổi trước khi người dùng đặt hàng. Không dùng báo giá đọc ở trên như bằng chứng rằng hàng đã được giữ hoặc đơn giá đã được khóa. Ca sử dụng đặt hàng cần chính sách riêng: đọc lại giá trong giao dịch, lưu ảnh chụp đơn giá đã chấp nhận, hoặc dùng báo giá có phiên bản và thời hạn theo yêu cầu nghiệp vụ.

## 6. Khi repository có thao tác ghi

Sau này, nếu một ca sử dụng vừa ghi đơn hàng vừa cập nhật tồn kho, không để mỗi repository tự `commit()` độc lập. Nếu ghi đơn hàng thành công nhưng trừ tồn kho thất bại, ứng dụng sẽ có trạng thái dở dang.

Một phương án là **Unit of Work**, tức một phạm vi giao dịch gom các repository tham gia cùng ca sử dụng:

```text
bắt đầu giao dịch
    đọc và kiểm tra dữ liệu
    thực hiện luật nghiệp vụ
    lưu đơn hàng
    cập nhật tồn kho
    commit một lần
nếu thất bại: rollback
```

Ca sử dụng quyết định ranh giới công việc cần nguyên tử; adapter giao dịch thực hiện `commit` và `rollback`. Các repository phải thực sự dùng cùng giao dịch nếu muốn có bảo đảm nguyên tử trong một cơ sở dữ liệu. Đặt hai đối tượng repository trong cùng một lớp Unit of Work nhưng để chúng mở hai kết nối độc lập không tạo ra giao dịch chung.

Với ghi đồng thời, phải chọn chiến lược rõ ràng, chẳng hạn cập nhật có điều kiện theo phiên bản và báo xung đột khi không cập nhật được dòng nào. Quy trình “đọc rồi kiểm tra rồi ghi” ở Python không tự ngăn hai yêu cầu cùng thay đổi một bản ghi. Không mở rộng ví dụ đọc thành hệ thống đặt hàng chỉ bằng cách thêm phương thức `save()` mà bỏ qua các điều kiện này.

Nếu một phần việc ghi vào cơ sở dữ liệu còn phần khác gọi dịch vụ từ xa, rollback của cơ sở dữ liệu không tự hoàn tác lời gọi mạng. Khi đó cần thiết kế quy trình phối hợp phù hợp, xử lý lặp an toàn và khôi phục lỗi; repository đơn lẻ không cung cấp giao dịch phân tán.

### Tích hợp vào web, CLI và tác vụ nền

- Adapter web chịu trách nhiệm giải mã JSON, xác thực người gọi, giới hạn yêu cầu và ánh xạ lỗi sang HTTP. Kiểm tra kiểu dữ liệu không thay thế kiểm tra quyền.
- CLI có thể gọi cùng `QuoteService` sau khi phân tích tham số dòng lệnh; không cần dựng một yêu cầu HTTP giả.
- Tác vụ nền tạo phạm vi kết nối hoặc giao dịch cho từng đơn vị công việc. Không giữ session của một request web để dùng sau khi request đã kết thúc.
- Ví dụ SQLite ở trên chạy đồng bộ trong một luồng. Khi đưa vào máy chủ WSGI/ASGI, quản lý kết nối theo mô hình worker và luồng thực tế; không chia sẻ tùy tiện một connection toàn cục. Gọi I/O đồng bộ trực tiếp trong handler bất đồng bộ có thể chặn vòng lặp sự kiện; dùng cách tích hợp phù hợp với framework hoặc driver bất đồng bộ.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Repository trả ORM model có quan hệ tải lười | HTTP hoặc nghiệp vụ còn phụ thuộc session, dễ phát sinh truy vấn ngầm | Ánh xạ đủ dữ liệu cần thiết sang đối tượng thuần trước khi trả |
| `Product` gọi `session.commit()` | Luật nghiệp vụ bị khóa vào công nghệ lưu trữ | Để lưu và giao dịch ở adapter và phạm vi ca sử dụng |
| Dùng cùng một schema cho ghi API và model bảng | Có thể nhận trường nội bộ như trạng thái duyệt hoặc quyền sở hữu | Chọn rõ trường đầu vào, lấy dữ liệu tin cậy từ ngữ cảnh máy chủ |
| Bắt mọi lỗi rồi trả `None` | API báo 404 khi cơ sở dữ liệu đang lỗi | Giữ phân biệt không tồn tại, không truy cập được và dữ liệu không hợp lệ |
| Mapper tính luật giảm giá hoặc cho phép bán | Thay adapter có thể làm đổi nghiệp vụ | Mapper chuyển biểu diễn; luật nằm trong miền nghiệp vụ hoặc ca sử dụng |
| Fake luôn thành công và bỏ qua ràng buộc | Kiểm thử xanh nhưng adapter thật hành xử khác | Kiểm thử hợp đồng chung và kiểm thử tích hợp riêng |
| Tách lớp nhưng truyền SQL, session hoặc biểu thức ORM qua cổng | Đổi hạ tầng vẫn phải sửa toàn bộ phía gọi | Cổng dùng tiêu chí và kiểu dữ liệu có ý nghĩa với ứng dụng |

Các truy vấn báo cáo lớn đôi khi phù hợp với một cổng đọc trả về projection, tức tập trường được chọn cho màn hình hoặc báo cáo, thay vì dựng đầy đủ từng aggregate nghiệp vụ. Projection đó vẫn là hợp đồng có chủ đích, không phải bản ghi ORM tùy ý tràn ra khỏi lớp lưu trữ.

## Bài thực hành

Các bài dùng dữ liệu giả lập cục bộ và có thể làm độc lập trên mã ví dụ, không cần kết quả của bài trước. Không kết nối cơ sở dữ liệu thật.

### Bài 1. Đổi tên trường ở biên API

API v2 nhận `{"sku": " P-001 ", "quantity": 3}` thay cho trường `qty`. Chỉ hợp đồng đầu vào v2 thay đổi; API v1 và phản hồi hiện có vẫn giữ `qty`.

Viết hàm `parse_v2(body: object) -> QuoteRequest` tái sử dụng kiểm tra của `QuoteRequest`, chỉ chấp nhận đúng hai trường `sku`, `quantity`. Nộp mã hàm, kết quả phân tích đầu vào hợp lệ trên và hai kiểm tra từ chối: `quantity = true` trong JSON, và gửi đồng thời `qty` với `quantity`. Chỉ rõ những lớp không cần sửa và lý do.

### Bài 2. Ánh xạ một định dạng lưu trữ cũ

Kho bộ nhớ nhận danh sách bản ghi có SKU duy nhất, mỗi bản ghi dạng `{"code": "P-001", "price": "45000", "visible": "yes", "title": "Sổ tay"}`. Giá chỉ chấp nhận chuỗi chứa ít nhất một chữ số ASCII, không có dấu, khoảng trắng hay phần thập phân; `visible` chỉ nhận `"yes"` hoặc `"no"`.

Viết mapper và `LegacyMemoryProductRepository.get_by_sku()` trả `Product | None`, không sửa `Product`, `QuoteService` hoặc `QuoteResponse`. Nộp phản hồi của `quote_endpoint` khi hỏi `P-001`, số lượng 3; kiểm tra riêng từng bản ghi lỗi có `price = "abc"`, `price = "-1"`, `price = "45.0"`, hoặc `visible = "unknown"`. Những bản ghi lỗi có cùng `code = "P-001"`, mỗi lần kiểm tra dùng một kho mới. Chứng minh lỗi dữ liệu không thành 404 và phản hồi không lộ `visible`.

### Bài 3. Kiểm thử khả năng thay adapter

Dùng riêng hai fixture gốc: bộ nhớ chứa `P-001` giá 45000, được bán và `P-002` giá 12000, không được bán; SQLite được tạo bởi `new_fixture_db()` có cùng dữ liệu. Thêm một kiểm thử hợp đồng dùng chung cho yêu cầu báo giá `P-001` số lượng 3, `P-002` số lượng 1 và `UNKNOWN` số lượng 1. So sánh cả mã phản hồi lẫn toàn bộ JSON.

Thêm một kiểm thử riêng cho SQLite với kết nối fixture đã đóng trước khi đọc. Đầu ra cần nộp là các phương thức kiểm thử để đặt vào `RepositoryContractTests`, kèm giải thích vì sao lỗi kết nối không được nhận là SKU không tồn tại. Không dùng adapter cũ ở Bài 2.

### Bài 4. Thiết kế ca sử dụng ghi có cạnh tranh

Giả sử một SKU có tồn kho 2 đơn vị; hai yêu cầu độc lập, mỗi yêu cầu muốn mua 2 đơn vị, có thể chạy đồng thời. Chưa có thao tác giữ hàng nào. Yêu cầu mới là mỗi đơn được xác nhận phải đồng thời có bản ghi đơn hàng và trừ tồn kho; không cho phép tồn âm hoặc xác nhận quá 2 đơn vị tổng cộng.

Nộp một luồng xử lý giao dịch, vị trí đặt ranh giới Unit of Work và ít nhất bốn tiêu chí nghiệm thu dạng Given–When–Then: hai yêu cầu cạnh tranh, ghi đơn thất bại sau bước trừ tồn, đọc báo giá đơn thuần, và hai repository dùng hai kết nối độc lập. Giải thích vì sao chỉ thêm `save()` vào repository đọc hiện tại chưa đáp ứng được yêu cầu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Đặt phép đổi tên tại adapter API, rồi dùng lại schema cũ như một bước chuẩn hóa nội bộ:

```python
def parse_v2(body: object) -> QuoteRequest:
    if not isinstance(body, dict) or set(body) != {"sku", "quantity"}:
        raise InvalidPayload("Cần đúng hai trường sku và quantity")
    return QuoteRequest.from_json({
        "sku": body["sku"],
        "qty": body["quantity"],
    })
```

Đầu vào hợp lệ tạo `QuoteRequest(sku='P-001', qty=3)`. `quantity = True` bị `QuoteRequest.from_json()` từ chối vì kiểm tra `type(qty) is int`; gửi cả hai tên trường bị `parse_v2()` từ chối trước bước đổi tên. Có thể kiểm tra hai nhánh bằng `assertRaises(InvalidPayload)` của `unittest`. Adapter HTTP v2 gọi hàm này và ánh xạ `InvalidPayload` thành phản hồi 400 như v1. `Product`, repository, bảng dữ liệu, `QuoteService` và `QuoteResponse` không đổi vì ý nghĩa nghiệp vụ và hợp đồng phản hồi chưa đổi. Giữ bộ phân tích v1 riêng nếu vẫn phục vụ khách hàng cũ.

**Bài 2.** Một cách triển khai trong cùng tệp ví dụ là:

```python
def legacy_record_to_product(record: dict[str, object]) -> Product:
    code = record.get("code")
    title = record.get("title")
    price = record.get("price")
    visible = record.get("visible")
    if not isinstance(code, str) or not isinstance(title, str):
        raise RepositoryDataError("Mã hoặc tên không phải chuỗi")
    if (
        not isinstance(price, str)
        or not price.isascii()
        or not price.isdigit()
    ):
        raise RepositoryDataError("Giá phải là chuỗi chữ số ASCII")
    if visible not in ("yes", "no"):
        raise RepositoryDataError("Trạng thái không được hỗ trợ")
    try:
        return Product(
            sku=code,
            name=title,
            unit_price_vnd=int(price),
            saleable=visible == "yes",
        )
    except ValueError as exc:
        raise RepositoryDataError("Bản ghi sản phẩm không hợp lệ") from exc


class LegacyMemoryProductRepository:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        # Fixture nhỏ, SKU duy nhất; không nhằm tối ưu tra cứu hàng loạt.
        self.rows = rows

    def get_by_sku(self, sku: str) -> Product | None:
        for record in self.rows:
            if record.get("code") == sku:
                return legacy_record_to_product(record)
        return None
```

Với bản ghi hợp lệ, `quote_endpoint({"sku": "P-001", "qty": 3}, QuoteService(LegacyMemoryProductRepository([record])))` trả `(200, {'sku': 'P-001', 'qty': 3, 'unit_price_vnd': 45000, 'total_vnd': 135000})`. Mapper chuyển kiểu tại biên lưu trữ; `Product` vẫn kiểm tra các bất biến về mã, tên và giá.

Với từng thay đổi đầu vào đã nêu, mapper ném `RepositoryDataError`, và cùng lời gọi endpoint trả `(500, {'error': 'internal_data_error'})`, không phải 404. Có thể dùng vòng lặp `subTest` cho bốn bản ghi lỗi, mỗi lượt khởi tạo repository mới và so sánh toàn bộ tuple phản hồi. Kiểm tra định dạng trước `int()` tránh vô tình nhận dấu hoặc khoảng trắng; `int()` và bước tạo `Product` vẫn nằm trong nhánh chuyển lỗi dữ liệu. Phản hồi lấy trường từ `QuoteResponse`, vì vậy không có `visible` hay `state_code`. SKU không tồn tại mới trả `None` và thành 404.

**Bài 3.** Thêm các phương thức dưới đây vào lớp kiểm thử gốc, dùng lại `setUp()` và `tearDown()` đã có:

```python
    def test_quote_contract_for_three_cases(self):
        cases = [
            ({"sku": "P-001", "qty": 3}, (200, {
                "sku": "P-001", "qty": 3,
                "unit_price_vnd": 45000, "total_vnd": 135000,
            })),
            ({"sku": "P-002", "qty": 1},
             (422, {"error": "quote_not_allowed"})),
            ({"sku": "UNKNOWN", "qty": 1},
             (404, {"error": "product_not_found"})),
        ]
        for name, repository in self.repositories.items():
            service = QuoteService(repository)
            for payload, expected in cases:
                with self.subTest(adapter=name, payload=payload):
                    self.assertEqual(quote_endpoint(payload, service), expected)

    def test_closed_connection_is_not_missing_product(self):
        connection = new_fixture_db()
        connection.close()
        service = QuoteService(SqliteProductRepository(connection))
        self.assertEqual(
            quote_endpoint({"sku": "P-001", "qty": 3}, service),
            (503, {"error": "catalog_unavailable"}),
        )
```

So sánh toàn bộ phản hồi kiểm chứng cả schema công khai, không chỉ số tiền. Kết nối đã đóng khiến thao tác SQLite ném lỗi, được adapter chuyển thành `RepositoryUnavailable`; chưa có lần đọc thành công nào để kết luận “không tìm thấy”. Đây là kiểm thử cách ánh xạ lỗi của ví dụ tối giản, không phải chỉ dẫn thử lại kết nối đã đóng trong môi trường thật.

**Bài 4.** Bắt đầu Unit of Work ở ca sử dụng đặt hàng; dùng cùng một giao dịch cho repository tồn kho và repository đơn hàng. Thực hiện thao tác trừ có điều kiện “chỉ trừ 2 nếu tồn hiện tại ít nhất 2”, kiểm tra thao tác đã thay đổi đúng một bản ghi, ghi đơn rồi commit một lần. Nếu không trừ được thì báo hết hàng hoặc xung đột; nếu ghi đơn thất bại thì rollback cả thay đổi tồn. Adapter phải chọn cơ chế khóa, cập nhật có điều kiện và mức cô lập phù hợp với cơ sở dữ liệu thực tế; kiểm thử trên cơ sở dữ liệu đích, không chỉ fake.

- **Given** tồn kho là 2, **When** hai giao dịch cùng mua 2, **Then** chỉ một đơn được xác nhận, giao dịch còn lại thất bại có kiểm soát, tồn cuối cùng là 0 và không âm.
- **Given** giao dịch đã tạm trừ 2 nhưng chưa commit, **When** ghi đơn thất bại, **Then** rollback đưa tồn về 2 và không có đơn được xác nhận.
- **Given** hệ thống chỉ thực hiện báo giá, **When** người dùng nhận tổng tiền, **Then** tồn kho không đổi và phản hồi không có nghĩa hàng đã được giữ.
- **Given** hai repository dùng hai kết nối với hai giao dịch độc lập, **When** rà soát lắp ghép, **Then** cấu hình không đạt yêu cầu giao dịch chung và phải bị từ chối hoặc thiết kế lại trước nghiệm thu.

`save()` đơn lẻ không quyết định tính nguyên tử hoặc ngăn mất cập nhật. Ví dụ hiện tại không có dữ liệu tồn kho, ranh giới giao dịch ghi hay cơ chế cạnh tranh, nên kiểm thử báo giá đúng không chứng minh việc bán đồng thời là an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Model lưu trữ, đối tượng nghiệp vụ và schema API khác nhau thế nào khi cùng mô tả một sản phẩm?
2. Khai báo `ProductRepository` bằng `Protocol` đã đủ chứng minh SQLite và bộ nhớ thay thế được cho nhau chưa? Vì sao?
3. Vì sao `None` không được dùng làm kết quả chung cho cả SKU không tồn tại và lỗi đọc kho?
4. Trong ví dụ, vì sao `qty <= 100` nằm ở schema API, còn số lượng nguyên dương vẫn được kiểm tra trong `Product.quote()`?
5. Mapper có nên quyết định một chương trình giảm giá hay không? Đặt luật ở đâu để đổi adapter không đổi giá bán?
6. Dùng được `Product` sau khi đóng connection chứng minh điều gì, và chưa chứng minh điều gì về độ bền hoặc hiệu năng?
7. Nếu thay SQLite bằng một cache có thể trả giá cũ, vì sao giữ nguyên chữ ký `get_by_sku()` vẫn chưa đủ để tuyên bố tương thích?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–7</summary>

1. Model lưu trữ tối ưu cho cách cất và truy vấn dữ liệu, như cột `amount_vnd`, mã `A/H`; `Product` bảo vệ ý nghĩa và luật báo giá; schema API định nghĩa trường JSON bên gọi được gửi hoặc nhận. Tách chúng cho phép đổi tên cột mà không tự đổi hợp đồng HTTP.
2. Chưa đủ. `Protocol` mô tả giao diện để công cụ kiểm tra kiểu sử dụng; nó không tự kiểm tra cách xử lý SKU thiếu, lỗi dữ liệu, vòng đời đối tượng hoặc độ mới của dữ liệu. Cần kiểm thử hợp đồng chung và kiểm thử tích hợp riêng cho hạ tầng.
3. `None` là một kết luận nghiệp vụ sau khi đọc thành công: SKU không có. Lỗi đọc kho không cung cấp kết luận đó; phải chuyển thành lỗi hạ tầng để API không trả 404 sai và che mất sự cố vận hành.
4. Trong bài, trần 100 là chính sách riêng của kênh HTTP, còn số nguyên dương là luật chung áp dụng cả CLI và tác vụ nền. Nếu trần 100 trở thành luật cho mọi kênh thì chuyển nó vào nghiệp vụ hoặc ca sử dụng chung, không sao chép kiểm tra ở từng adapter.
5. Không. Mapper chỉ chuyển biểu diễn và từ chối dữ liệu không hợp lệ; luật giảm giá thuộc miền nghiệp vụ hoặc một chính sách do ca sử dụng phối hợp. Nếu mapper tính giảm giá thì thay kho có thể vô tình làm thay kết quả báo giá.
6. Nó chứng minh dữ liệu cần cho báo giá đã được tách khỏi connection, không phụ thuộc tải lười ở lần sử dụng đó. Nó không chứng minh dữ liệu bền sau sự cố, không có truy vấn thừa trong mọi luồng hoặc đáp ứng thời gian chạy mong muốn; các đặc tính ấy cần kiểm tra riêng.
7. Tính mới của dữ liệu là một phần ngữ nghĩa hợp đồng dù không hiện trên chữ ký hàm. Phải xác định độ trễ được chấp nhận, cách vô hiệu hóa cache hoặc điều chỉnh ca sử dụng; không được coi giá cũ là tương đương chỉ vì vẫn trả một `Product`.

</details>

## Checklist nghiệm thu

- [ ] Cổng `ProductRepository` chỉ trả `Product` hoặc `None`, không trả row, query builder hay session.
- [ ] `Product` và luật báo giá không import HTTP framework, ORM hoặc `sqlite3` khi tách thành module riêng.
- [ ] Mapper kiểm tra đầy đủ mã trạng thái và giá, không mặc định trạng thái không biết thành được bán.
- [ ] Truy vấn SQLite dùng placeholder `?` và tham số riêng, không nối SKU trực tiếp vào SQL.
- [ ] Schema yêu cầu từ chối boolean ở trường số lượng và xử lý trường ngoài hợp đồng theo chính sách đã chọn.
- [ ] Phản hồi được tạo từ danh sách trường công khai tường minh, không lộ trạng thái lưu trữ hoặc chi tiết ngoại lệ.
- [ ] Kiểm thử phân biệt rõ 400, 404, 422, 500 và 503 theo từng nhánh đầu vào hoặc sự cố của ví dụ.
- [ ] Cùng bộ kiểm thử hợp đồng chạy cho adapter bộ nhớ và SQLite với cùng SKU, giá và trạng thái.
- [ ] Đối tượng nghiệp vụ đã đọc vẫn tính được báo giá sau khi đóng kết nối fixture.
- [ ] Việc chọn adapter và đóng kết nối nằm ở điểm lắp ghép hoặc phạm vi công việc, không nằm trong `Product.quote()`.
- [ ] Khi đổi kho, đã đối chiếu độ mới dữ liệu, vòng đời, chuyển đổi kiểu và lỗi, không chỉ đối chiếu chữ ký hàm.
- [ ] Nếu thêm thao tác ghi nhiều repository, đã xác minh cùng giao dịch, nhánh rollback và cơ chế chống cập nhật cạnh tranh; không dùng báo giá như cam kết giữ hàng.

## Ghi nhớ

Điểm cốt lõi là giữ mỗi biểu diễn phục vụ đúng một hợp đồng: model lưu trữ phục vụ hạ tầng, đối tượng nghiệp vụ bảo vệ quy tắc, schema API phục vụ bên gọi. Repository và các mapper tạo điểm thay thế có kiểm soát giữa chúng; kiểm thử hợp đồng và thiết kế giao dịch quyết định khả năng thay thế đó có thực chất hay không.

## Tài liệu tham khảo

- [Python — typing.Protocol](https://docs.python.org/3/library/typing.html#typing.Protocol): Tra cứu cách khai báo protocol và kiểm tra kiểu theo cấu trúc; phân biệt giao diện kiểu với bảo đảm hành vi của repository.
- [Python — dataclasses](https://docs.python.org/3/library/dataclasses.html): Tra cứu `dataclass`, `frozen=True` và `__post_init__` để xây dựng đối tượng dữ liệu nghiệp vụ thuần, không gắn vòng đời ORM.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu placeholder truy vấn, hệ ngoại lệ, kết nối và điều khiển giao dịch cho adapter SQLite.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra cứu `TestCase`, `subTest`, `setUp` và `tearDown` để tổ chức kiểm thử hợp đồng cùng fixture cục bộ.
