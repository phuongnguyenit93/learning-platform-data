# Tách giao diện, nghiệp vụ, truy cập dữ liệu và tích hợp bên ngoài

> **Trọng tâm bài học:** Tách giao thức đầu vào, quy tắc nghiệp vụ, lưu trữ và tích hợp để CLI, API và worker có thể dùng chung một ca sử dụng. **Nguyên tắc cốt lõi:** Lõi phụ thuộc vào hợp đồng thay vì công nghệ cụ thể; giao dịch bảo vệ dữ liệu cục bộ, còn tác động bên ngoài cần cơ chế giao lại và chống xử lý lặp riêng.

## Mục tiêu học tập

- Xác định phần nào thuộc giao diện, nghiệp vụ, lưu trữ và tích hợp bên ngoài.
- Thiết kế một ca sử dụng không phụ thuộc framework web hay thư viện cơ sở dữ liệu.
- Đặt ranh giới giao dịch và xử lý tác động bên ngoài mà không đánh đồng chúng với một giao dịch cơ sở dữ liệu.
- Ghép các thành phần bằng dependency injection đơn giản của Python.
- Kiểm thử quy tắc, ca sử dụng và adapter bằng những loại kiểm thử phù hợp.

## Bối cảnh

Một ứng dụng Python có thể bắt đầu bằng một lệnh trong terminal, sau đó có thêm API web, trang quản trị và tiến trình xử lý nền. Nếu mỗi đầu vào tự kiểm tra quy tắc, tự viết SQL và tự gọi dịch vụ bên ngoài, cùng một thao tác sẽ có nhiều cách thực hiện khác nhau. Sửa một quy tắc phải sửa nhiều nơi; kiểm thử nghiệp vụ lại cần chạy cả cơ sở dữ liệu lẫn máy chủ web.

Mục tiêu của việc phân tách là giữ **một cách thực hiện nghiệp vụ**, nhưng cho phép thay đổi cách tiếp nhận yêu cầu, cách lưu dữ liệu và cách giao tiếp với hệ thống khác. Trong module `PYTHON_APPLICATION_DEVELOPMENT`, đây là nền tảng để phát triển cùng một ứng dụng từ CLI đến dịch vụ web, tác vụ nền và bản triển khai WSGI hoặc ASGI mà không trộn tất cả vào một hàm xử lý yêu cầu.

## 1. Bốn trách nhiệm khác nhau trong một yêu cầu

Xét thao tác tạo đơn hàng. Một endpoint nhận JSON, tra giá sản phẩm, kiểm tra số lượng, lưu đơn và thông báo cho một hệ thống khác. Tuy chúng xảy ra trong cùng một luồng xử lý, chúng không có cùng lý do để thay đổi.

| Trách nhiệm | Câu hỏi phải trả lời | Ví dụ | Không nên sở hữu |
| --- | --- | --- | --- |
| Giao diện, còn gọi là adapter đầu vào | Người gọi gửi gì, nhận gì? | Đọc tham số CLI, parse JSON, xác thực phiên, chuyển lỗi thành mã HTTP | Câu SQL, quy tắc tính giá, logic retry webhook |
| Nghiệp vụ | Điều gì hợp lệ, thao tác phải thực hiện những bước nào? | Không nhận số lượng âm; lấy giá từ danh mục; tạo đơn và sự kiện cùng một giao dịch | Đối tượng request của framework, kết nối SQLite, HTTP client cụ thể |
| Truy cập dữ liệu | Đọc, ghi, truy vấn và bảo đảm lưu trữ bằng cách nào? | Repository dùng SQLite hoặc PostgreSQL, ánh xạ hàng dữ liệu, transaction | Quyết định phản hồi HTTP, gửi email sau mỗi câu INSERT |
| Tích hợp bên ngoài | Giao tiếp với hệ thống khác theo giao thức nào? | Webhook, cổng thanh toán, email, API vận chuyển | Tự quyết định toàn bộ quy trình tạo đơn |

Trong phần nghiệp vụ, nên phân biệt thêm hai mức:

- **Mô hình miền, hay domain:** các khái niệm và quy tắc luôn đúng, chẳng hạn đơn phải có số lượng từ 1 đến 100.
- **Ca sử dụng, hay application service:** phối hợp một thao tác cụ thể, chẳng hạn tra sản phẩm, tạo đơn, ghi sự kiện và commit.

Không phải dự án nào cũng cần nhiều lớp đối tượng. Một hàm thuần có thể là nơi tốt nhất để đặt một quy tắc. Điều quan trọng là trách nhiệm và hướng phụ thuộc, không phải số lượng thư mục hoặc hậu tố `Service`.

### Ví dụ của sự trộn trách nhiệm

```python
# Minh họa cách tổ chức nên tránh.
@app.post("/orders")
def create_order(request):
    data = request.json()
    if data["quantity"] < 1:
        return {"error": "Số lượng không hợp lệ"}, 400
    conn = connect_database()
    conn.execute(
        """INSERT INTO orders
           (id, customer_id, sku, quantity, unit_price_vnd)
           VALUES (?, ?, ?, ?, ?)""",
        (
            data["order_id"], data["customer_id"], data["sku"],
            data["quantity"], data["unit_price_vnd"],
        ),
    )
    conn.commit()
    requests.post(WEBHOOK_URL, json=data)
    return {"ok": True}, 201
```

Vấn đề không chỉ nằm ở chiều dài hàm:

- Một lệnh CLI không gọi được nghiệp vụ nếu không giả lập request web.
- Giá và dữ liệu gửi webhook có thể bị lấy thẳng từ đầu vào không đáng tin cậy.
- Nếu webhook lỗi sau commit, đơn đã được lưu nhưng người gọi có thể nhận lỗi và gửi lại.
- Kiểm thử quy tắc số lượng bị kéo theo kết nối và giao thức mạng.
- Kết nối có thể không được đóng khi xảy ra ngoại lệ.

Tách thành các hàm nhỏ nhưng vẫn truyền `request`, `conn` và thư viện HTTP xuyên qua mọi hàm chưa giải quyết được các phụ thuộc này.

## 2. Hướng gọi và hướng phụ thuộc không phải một

Ở thời điểm chạy, ca sử dụng vẫn phải gọi thành phần lưu trữ. Tuy nhiên, mã nguồn của ca sử dụng không cần biết nó đang gọi SQLite hay PostgreSQL.

```mermaid
flowchart TD
    CLI["CLI"] --> UseCase["Ca sử dụng tạo đơn"]
    Web["Adapter HTTP đầu vào"] --> UseCase
    Job["Tác vụ nền đầu vào"] --> UseCase
    UseCase --> Rules["Quy tắc miền"]
    UseCase --> UoW["Hợp đồng Unit of Work và repository"]
    UoW --> Store["Adapter SQLite hoặc PostgreSQL"]
    Store --> DB["Cơ sở dữ liệu: đơn và outbox"]
    Worker["Worker outbox"] -->|Đọc sự kiện đã commit| DB
    Worker --> Publisher["Hợp đồng EventPublisher"]
    Publisher --> HTTP["Adapter HTTP đầu ra"]
    HTTP --> External["Dịch vụ bên ngoài"]
```

Các mũi tên trên biểu diễn lời gọi khi chạy, không phải toàn bộ hướng import. Worker đọc outbox qua adapter lưu trữ riêng; nó không gửi thông báo trong giao dịch tạo đơn.

Hướng import nên hướng về phần ổn định hơn:

```text
domain                       không import framework hay adapter
   ^
   |
application + các hợp đồng    import domain
   ^                   ^
   |                   |
adapter đầu vào       adapter dữ liệu / tích hợp
          \            /
           composition root
```

**Hợp đồng, hay port**, mô tả điều ca sử dụng cần. **Adapter** thực hiện hợp đồng bằng công nghệ cụ thể. Đây là cách áp dụng đảo ngược phụ thuộc: lõi yêu cầu “tìm sản phẩm theo mã”, thay vì tự gọi “thực hiện SELECT bằng SQLite”.

Trong Python, `typing.Protocol` cho phép diễn đạt hợp đồng theo cấu trúc. Adapter không bắt buộc kế thừa một lớp cơ sở nếu đã có đủ thuộc tính và phương thức tương ứng. Annotation hỗ trợ công cụ kiểm tra kiểu; nó không tự xác thực dữ liệu JSON hay bảo đảm hành vi của adapter ở thời điểm chạy.

Một quy tắc kiểm tra nhanh: nếu thay framework web, phần tính hợp lệ của đơn có phải sửa không? Nếu chuyển SQLite sang PostgreSQL, mã điều phối ca sử dụng có phải viết lại SQL không? Nếu có, ranh giới có thể chưa đúng.

## 3. Ví dụ hoàn chỉnh: một ca sử dụng tạo đơn hàng

Các giả định sau chỉ phục vụ ví dụ học tập:

- Mỗi đơn chứa đúng một mã sản phẩm, số lượng từ 1 đến 100.
- Giá là số nguyên đồng Việt Nam, không dùng `float` cho tiền.
- Giá lấy từ danh mục sản phẩm tại lúc tạo đơn. Khách không được gửi giá để quyết định số tiền.
- Sản phẩm phải tồn tại và đang hoạt động.
- Giá tại lúc mua được lưu vào đơn; đổi giá danh mục về sau không làm đổi đơn cũ.
- Đơn và một sự kiện `order.created.v1` được ghi cùng một giao dịch.
- Thông báo ra ngoài được xử lý sau qua outbox, không nằm trong giao dịch tạo đơn.

Ví dụ **không** thực hiện thanh toán, giữ tồn kho, đăng nhập, phân quyền hay chống tạo trùng khi khách gửi lại yêu cầu. Những phần đó cần thiết kế thêm trước khi dùng cho hệ thống bán hàng thật.

Có thể tổ chức mã như sau:

```text
app/
├── __init__.py
├── domain.py
├── ports.py
├── application.py
├── cli.py
└── adapters/
    ├── __init__.py
    └── sqlite.py
schema.sql
tests/
└── test_create_order.py
```

Các đoạn mã lõi, SQLite và CLI dưới đây ghép thành một ví dụ dùng thư viện chuẩn Python 3.11 trở lên. Các file `__init__.py` có thể để trống. Phần HTTP và worker về sau là thiết kế mở rộng, không phải một web server hoặc hệ thống giao nhận sự kiện hoàn chỉnh.

### 3.1. Miền nghiệp vụ không biết HTTP và SQL

```python
# app/domain.py
from dataclasses import dataclass


class RuleViolation(ValueError):
    pass


class ProductInactive(RuleViolation):
    pass


@dataclass(frozen=True)
class Product:
    sku: str
    unit_price_vnd: int
    active: bool


@dataclass(frozen=True)
class Order:
    id: str
    customer_id: str
    sku: str
    quantity: int
    unit_price_vnd: int

    def __post_init__(self) -> None:
        for value in (self.id, self.customer_id, self.sku):
            if not isinstance(value, str) or not value.strip():
                raise RuleViolation("Mã định danh không được rỗng")
        # bool là lớp con của int trong Python, nhưng không phải số lượng.
        if type(self.quantity) is not int or not 1 <= self.quantity <= 100:
            raise RuleViolation("Số lượng phải là số nguyên từ 1 đến 100")
        if type(self.unit_price_vnd) is not int or self.unit_price_vnd < 0:
            raise RuleViolation("Đơn giá phải là số nguyên đồng không âm")

    @property
    def total_vnd(self) -> int:
        return self.quantity * self.unit_price_vnd


def make_order(
    order_id: str,
    customer_id: str,
    product: Product,
    quantity: int,
) -> Order:
    if not product.active:
        raise ProductInactive("Sản phẩm đang ngừng nhận đơn")
    return Order(
        id=order_id,
        customer_id=customer_id,
        sku=product.sku,
        quantity=quantity,
        unit_price_vnd=product.unit_price_vnd,
    )
```

`Order` bảo vệ các bất biến của chính nó kể cả khi được khởi tạo ngoài HTTP. Việc kiểm tra sản phẩm đang hoạt động cần thông tin về sản phẩm, nên nằm trong hàm tạo đơn có tham số `Product`.

Không có `HTTPException`, ORM session hoặc lệnh ghi log trong mã này. Một lỗi quy tắc có thể được CLI in ra terminal, được API ánh xạ thành lỗi có cấu trúc, hoặc được worker phân loại là tác vụ không thể retry. Miền không chọn cách trình bày nào trong số đó.

Với nhiều loại tiền hoặc phép tính thuế, cần mô hình tiền tệ và quy tắc làm tròn rõ ràng, chẳng hạn dùng số nguyên đơn vị nhỏ nhất hoặc `Decimal` cùng mã tiền. Không suy rộng quy ước “số nguyên đồng Việt Nam” của ví dụ cho mọi đồng tiền.

### 3.2. Hợp đồng nói lên nhu cầu của ca sử dụng

```python
# app/ports.py
from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol

from .domain import Order, Product


@dataclass(frozen=True)
class OrderCreated:
    event_id: str
    order_id: str
    total_vnd: int
    occurred_at: datetime


class ProductRepository(Protocol):
    def get(self, sku: str) -> Product | None:
        """Trả sản phẩm hoặc None nếu mã không tồn tại; lỗi lưu trữ phải nổi lên."""


class OrderRepository(Protocol):
    def add(self, order: Order) -> None:
        """Thêm đơn vào giao dịch hiện tại, không tự commit."""


class OutboxRepository(Protocol):
    def add(self, event: OrderCreated) -> None:
        """Thêm sự kiện vào cùng giao dịch với đơn, không tự commit."""


class UnitOfWork(Protocol):
    products: ProductRepository
    orders: OrderRepository
    outbox: OutboxRepository

    def __enter__(self) -> "UnitOfWork":
        """Mở phạm vi tài nguyên và trả về đơn vị công việc cho lần xử lý này."""

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Rollback phần chưa commit và đóng tài nguyên khi rời phạm vi."""

    def commit(self) -> None:
        """Ghi nhận nguyên tử mọi thay đổi trong giao dịch hiện tại."""
```

Repository không trả về cursor, query object hoặc ORM model có khả năng tự tải dữ liệu. Nó trả về dữ liệu mà lõi hiểu được. Điều này tránh tình huống ca sử dụng vô tình cần session còn mở chỉ để đọc một thuộc tính.

**Unit of Work** nhóm các thao tác cần thành công hoặc thất bại cùng nhau. Trong ví dụ, cả ba repository của một lượt xử lý phải dùng **cùng một kết nối và giao dịch**. Ba repository mỗi cái tự mở kết nối rồi tự commit không đáp ứng hợp đồng này, dù tên phương thức vẫn đúng.

Hợp đồng cần ghi rõ cả ngữ nghĩa, không chỉ chữ ký:

- `get` trả `None` khi không tìm thấy, không dùng `None` để che lỗi kết nối.
- `add` chưa tự commit.
- Rời context mà chưa commit thành công phải rollback phần thay đổi chưa được ghi nhận.
- Lỗi hạ tầng không bị biến thành “sản phẩm không tồn tại”.

### 3.3. Ca sử dụng điều phối một giao dịch

```python
# app/application.py
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from .domain import Order, make_order
from .ports import OrderCreated, UnitOfWork


class ProductNotFound(LookupError):
    pass


@dataclass(frozen=True)
class CreateOrderCommand:
    customer_id: str
    sku: str
    quantity: int


class CreateOrder:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        new_id: Callable[[], str],
        now: Callable[[], datetime],
    ) -> None:
        self._uow_factory = uow_factory
        self._new_id = new_id
        self._now = now

    def __call__(self, command: CreateOrderCommand) -> Order:
        # Command đã được adapter đầu vào chuyển sang các kiểu phù hợp.
        sku = command.sku.strip()
        customer_id = command.customer_id.strip()

        with self._uow_factory() as uow:
            product = uow.products.get(sku)
            if product is None:
                raise ProductNotFound(sku)

            order = make_order(
                order_id=self._new_id(),
                customer_id=customer_id,
                product=product,
                quantity=command.quantity,
            )
            uow.orders.add(order)
            uow.outbox.add(
                OrderCreated(
                    event_id=self._new_id(),
                    order_id=order.id,
                    total_vnd=order.total_vnd,
                    occurred_at=self._now(),
                )
            )
            uow.commit()

        return order
```

Điểm đáng chú ý:

1. Ca sử dụng nhận một command, không nhận request web hoặc `argparse.Namespace`.
2. Giá lấy từ `ProductRepository`. Command không có trường `unit_price_vnd`.
3. Mã định danh và đồng hồ được truyền vào để kiểm thử có kết quả ổn định. Hàm `now` phải trả thời gian có múi giờ; phần ghép nối bên dưới dùng UTC.
4. Đơn và sự kiện phải được ghi trước cùng một lần commit.
5. Không gọi dịch vụ ngoài sau hoặc trước `commit` trong ca sử dụng này.
6. Giá trị trả về không buộc CLI và HTTP dùng cùng một định dạng phản hồi.

`customer_id` ở đây là dữ liệu minh họa. Trong API thật, không được mặc nhiên tin trường này từ JSON. Adapter xác thực phải lấy danh tính đã kiểm chứng; quyền mua, quyền thao tác trên tài nguyên hoặc quy tắc theo khách hàng vẫn cần kiểm tra ở vị trí mà mọi đầu vào đều phải đi qua. “Đã đăng nhập” không đồng nghĩa “được phép làm mọi thao tác”.

## 4. Adapter lưu trữ: SQL ở ngoài, giao dịch vẫn thuộc ca sử dụng

Schema minh họa dùng các ràng buộc cơ bản để cơ sở dữ liệu cũng bảo vệ dữ liệu:

```sql
-- schema.sql
PRAGMA foreign_keys = ON;

CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    unit_price_vnd INTEGER NOT NULL CHECK (unit_price_vnd >= 0),
    active INTEGER NOT NULL CHECK (active IN (0, 1))
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    sku TEXT NOT NULL REFERENCES products(sku),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 100),
    unit_price_vnd INTEGER NOT NULL CHECK (unit_price_vnd >= 0)
);

CREATE TABLE outbox (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    delivered_at TEXT
);

INSERT INTO products (sku, unit_price_vnd, active)
VALUES ('SP-01', 125000, 1);
```

Các kiểm tra domain và ràng buộc dữ liệu không hoàn toàn trùng vai trò. Domain tạo lỗi có ý nghĩa trước khi ghi; cơ sở dữ liệu là hàng rào cuối cùng cho mọi đường ghi và cho các tình huống cạnh tranh. SQLite còn có quy tắc kiểu dữ liệu riêng; các `CHECK` ở trên không thay thế hoàn toàn kiểm tra kiểu tại biên và trong mã Python.

```python
# app/adapters/sqlite.py
import json
import sqlite3
from types import TracebackType

from ..domain import Order, Product
from ..ports import OrderCreated


class SqliteProducts:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self, sku: str) -> Product | None:
        row = self._conn.execute(
            "SELECT sku, unit_price_vnd, active FROM products WHERE sku = ?",
            (sku,),
        ).fetchone()
        if row is None:
            return None
        return Product(
            sku=row[0],
            unit_price_vnd=row[1],
            active=bool(row[2]),
        )


class SqliteOrders:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, order: Order) -> None:
        self._conn.execute(
            """INSERT INTO orders
               (id, customer_id, sku, quantity, unit_price_vnd)
               VALUES (?, ?, ?, ?, ?)""",
            (
                order.id,
                order.customer_id,
                order.sku,
                order.quantity,
                order.unit_price_vnd,
            ),
        )


class SqliteOutbox:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, event: OrderCreated) -> None:
        payload = json.dumps(
            {
                "event_id": event.event_id,
                "order_id": event.order_id,
                "total_vnd": event.total_vnd,
                "occurred_at": event.occurred_at.isoformat(),
            },
            ensure_ascii=False,
        )
        self._conn.execute(
            """INSERT INTO outbox (id, kind, payload, created_at)
               VALUES (?, ?, ?, ?)""",
            (
                event.event_id,
                "order.created.v1",
                payload,
                event.occurred_at.isoformat(),
            ),
        )


class SqliteUnitOfWork:
    def __init__(self, path: str) -> None:
        self._path = path

    def __enter__(self) -> "SqliteUnitOfWork":
        self._conn = sqlite3.connect(self._path, timeout=5)
        try:
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute("BEGIN")
            self.products = SqliteProducts(self._conn)
            self.orders = SqliteOrders(self._conn)
            self.outbox = SqliteOutbox(self._conn)
        except BaseException:
            self._conn.close()
            raise
        return self

    def commit(self) -> None:
        self._conn.commit()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            # Sau commit thành công, không còn thay đổi chưa commit để hủy.
            self._conn.rollback()
        finally:
            self._conn.close()
```

Dấu `?` và tuple tham số tách dữ liệu khỏi câu SQL; không nội suy chuỗi đầu vào bằng f-string vào câu truy vấn. Khi thay bằng một thư viện khác, dùng cơ chế bind tham số của thư viện đó, không giả định mọi driver đều dùng dấu `?`.

`SqliteUnitOfWork` là đối tượng **theo từng lượt thực hiện**. Nó không phải kết nối toàn cục dùng chung cho mọi request. Mỗi lần factory được gọi phải tạo một Unit of Work mới; không lồng hoặc tái sử dụng cùng instance đang mở.

Trong ứng dụng dùng ORM, session và ORM model nên được quản lý bên trong adapter. Nếu quyết định dùng cùng một model cho domain và ORM để giảm mã ánh xạ, cần chấp nhận sự phụ thuộc đó một cách có chủ đích, đặc biệt với lazy loading, session đóng và kiểm thử không có database. Không thể chỉ đổi tên ORM model thành “entity độc lập” rồi xem như đã tách xong.

### Ranh giới giao dịch không loại bỏ mọi tranh chấp

Ví dụ lưu được đơn và outbox một cách nguyên tử, nhưng không thực hiện giữ tồn kho. Quy tắc “chỉ bán khi còn hàng” không thể được bảo đảm bằng hai thao tác rời nhau: đọc số tồn rồi ghi số tồn mới. Hai request có thể cùng đọc một giá trị cũ.

Nếu bổ sung tồn kho, phải thiết kế đồng thời: cập nhật có điều kiện, khóa phù hợp hoặc kiểm soát phiên bản, cùng xử lý kết quả xung đột. Tương tự, quy tắc duy nhất cần ràng buộc `UNIQUE`; kiểm tra “chưa tồn tại” ở Python trước khi INSERT không đủ trước cạnh tranh. Cách khóa, mức cô lập và khả năng retry phụ thuộc cơ sở dữ liệu đang dùng, không nên được giấu bằng một tên repository chung chung.

## 5. Adapter đầu vào và nơi ghép ứng dụng

**Composition root** là nơi chọn thành phần cụ thể rồi truyền chúng vào lõi. Với ứng dụng nhỏ, đó có thể chỉ là hàm `main`. Không cần một dependency injection container để đạt được sự phân tách.

```python
# app/cli.py
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from uuid import uuid4

from .adapters.sqlite import SqliteUnitOfWork
from .application import CreateOrder, CreateOrderCommand, ProductNotFound
from .domain import RuleViolation


def main() -> int:
    parser = argparse.ArgumentParser(description="Tạo đơn hàng minh họa")
    parser.add_argument("sku")
    parser.add_argument("quantity", type=int)
    parser.add_argument("--customer", required=True)
    parser.add_argument("--db", default="shop.db")
    args = parser.parse_args()

    create_order = CreateOrder(
        uow_factory=lambda: SqliteUnitOfWork(args.db),
        new_id=lambda: str(uuid4()),
        now=lambda: datetime.now(timezone.utc),
    )

    try:
        order = create_order(
            CreateOrderCommand(
                customer_id=args.customer,
                sku=args.sku,
                quantity=args.quantity,
            )
        )
    except ProductNotFound:
        print("Không tìm thấy sản phẩm", file=sys.stderr)
        return 2
    except RuleViolation as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except sqlite3.Error:
        print("Không thể hoàn tất thao tác lưu dữ liệu", file=sys.stderr)
        return 3

    print(json.dumps({"order_id": order.id, "total_vnd": order.total_vnd}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Để chạy ví dụ sau khi đã tạo các file nói trên, có thể dùng lệnh dưới đây trong thư mục chứa `app`. Lệnh đầu cần chương trình dòng lệnh `sqlite3` được cài đặt và một database mới; không chạy lại nguyên schema lên database đã có bảng.

```bash
sqlite3 shop.db < schema.sql
python -m app.cli SP-01 2 --customer KH-01 --db shop.db
```

Kết quả có một mã đơn mới và `total_vnd` bằng `250000`. Cơ sở dữ liệu có một đơn và một bản ghi outbox chưa được giao. Đây là **tạo đơn thành công**, chưa phải “hệ thống bên ngoài đã nhận thông báo”.

### Nghiệm thu sản phẩm mẫu đầu-cuối

Ba phần 3–5 hợp thành sản phẩm chạy từ CLI đến SQLite: đầu vào `KH-01`, `SP-01`, số lượng `2`; danh mục có giá `125000` đồng và trạng thái hoạt động. Sau khi ghép đúng các file và chạy lệnh trên với database mới, JSON có hai khóa `order_id` và `total_vnd`; tổng phải là `250000`, còn mã đơn là UUID được sinh lúc chạy. Truy vấn sau giúp đối chiếu kết quả bền vững thay vì chỉ nhìn stdout:

```sql
SELECT id, customer_id, sku, quantity, unit_price_vnd
FROM orders;
SELECT id, kind, payload, delivered_at
FROM outbox;
```

Với đúng một lần gọi thành công, truy vấn đầu trả một đơn của `KH-01`, SKU `SP-01`, số lượng `2`, đơn giá `125000`; truy vấn sau trả một sự kiện `order.created.v1`, `payload.order_id` khớp mã đơn và `delivered_at` là `NULL`.

Các lựa chọn thiết kế cần đối chiếu:

1. **Giá thuộc danh mục và được chụp vào đơn:** ngăn đầu vào tự quyết định giá, đồng thời giữ lịch sử khi danh mục đổi giá.
2. **Unit of Work dùng chung kết nối:** đơn và sự kiện cùng thành công hoặc cùng bị hủy, thay vì mỗi repository tự commit.
3. **Composition root đặt ở CLI:** thay adapter không buộc sửa công thức tính tiền hay đưa `argparse` vào nghiệp vụ.
4. **Outbox tách khỏi gửi mạng:** phản hồi tạo đơn không phụ thuộc webhook đang hoạt động; việc giao thông báo là một trạng thái riêng cần theo dõi.

Nhánh biên: gọi `python -m app.cli SP-01 0 --customer KH-01 --db shop.db` phải kết thúc với mã `2`, thông báo quy tắc trên stderr và không thêm đơn hay sự kiện. Gọi SKU `UNKNOWN` cũng trả mã `2` nhưng báo không tìm thấy sản phẩm. Khi lỗi ghi outbox xảy ra trước commit, Unit of Work rollback đơn vừa thêm; không được trả thành công hoặc coi lỗi hạ tầng là thiếu sản phẩm. Những lần gọi lỗi không làm thay đổi số bản ghi đã có từ lần thành công trước đó.

Nếu triển khai nhiều đầu vào, tách phần dựng `CreateOrder` vào một module bootstrap để CLI, web server và worker dùng cấu hình nhất quán. Phần bootstrap được phép import adapter cụ thể; domain và application thì không.

### Đầu vào HTTP dùng lại cùng ca sử dụng

Một route web nên làm các việc sau:

1. Đọc JSON và kiểm tra hình dạng, kiểu, trường bắt buộc.
2. Xác thực người gọi và lấy danh tính phù hợp.
3. Tạo `CreateOrderCommand`.
4. Gọi đúng ca sử dụng.
5. Chuyển kết quả hoặc lỗi đã biết sang giao thức HTTP.

Ví dụ kiểm tra hình dạng ở biên, độc lập với framework:

```python
def parse_order_fields(body: object) -> tuple[str, int]:
    if not isinstance(body, dict):
        raise ValueError("Nội dung phải là một JSON object")
    if set(body) != {"sku", "quantity"}:
        raise ValueError("Chỉ nhận hai trường sku và quantity")
    if not isinstance(body["sku"], str) or not body["sku"].strip():
        raise ValueError("sku phải là chuỗi không rỗng")
    if type(body["quantity"]) is not int:
        raise ValueError("quantity phải là số nguyên")
    return body["sku"], body["quantity"]
```

Parser không quyết định giới hạn mua từ 1 đến 100. Đó là quy tắc miền nên CLI, HTTP và worker đều phải tuân thủ. Dù framework đã kiểm tra số lượng tại route để phản hồi nhanh, quy tắc quan trọng vẫn không được chỉ tồn tại trong route.

Một chính sách phản hồi có thể là:

| Kết quả từ lõi | Phản hồi HTTP minh họa |
| --- | --- |
| Tạo đơn thành công | `201 Created`, trả mã đơn và tổng tiền; có thể thêm `Location` |
| JSON hoặc kiểu dữ liệu không phù hợp | `400 Bad Request`, theo quy ước API |
| `ProductNotFound` | `404 Not Found` |
| `ProductInactive` | `409 Conflict` do trạng thái hiện tại |
| `RuleViolation` khác | `422 Unprocessable Content`, kèm mã lỗi nghiệp vụ |
| Hạ tầng tạm thời không sẵn sàng, đã được nhận diện | `503 Service Unavailable` theo chính sách vận hành |
| Lỗi không dự kiến | `500 Internal Server Error`, thông báo chung và mã đối chiếu |

Cần bắt lớp lỗi cụ thể trước lớp cha, chẳng hạn `ProductInactive` trước `RuleViolation`. Không trả trực tiếp thông báo driver, stack trace, SQL hoặc thông tin cấu hình cho khách. Không đổi mọi `Exception` thành lỗi 400: lỗi lập trình hoặc lỗi lưu trữ không phải lỗi dữ liệu của người gọi.

Khi cần thay adapter dữ liệu mà không đổi biên lỗi, có thể định nghĩa lỗi hạ tầng trung lập rồi ánh xạ những lỗi driver thực sự nhận diện được sang chúng. Không gom mọi lỗi toàn vẹn thành “trùng dữ liệu”, vì cùng một nhóm lỗi driver còn có thể biểu thị vi phạm khóa ngoại hoặc dữ liệu sai.

## 6. Tích hợp bên ngoài: một ranh giới thất bại độc lập

Đối với cơ sở dữ liệu, `commit` và `rollback` có ý nghĩa trong phạm vi transaction của nó. Một HTTP POST đến dịch vụ khác không tự tham gia transaction đó.

Hai cách đơn giản đều có lỗ hổng:

```text
Lưu đơn -> commit -> gọi webhook
                         |
                         +-- webhook lỗi: đơn vẫn đã tồn tại

Gọi webhook -> lưu đơn -> commit
                  |
                  +-- ghi dữ liệu lỗi: dịch vụ ngoài có thể đã nhận thông báo
```

Không thể sửa điều này bằng cách bọc cả hai trong `try/except` rồi gọi `rollback`. Rollback không thu hồi một email đã gửi, không hoàn tiền đã thu và không xóa tác động mà hệ thống khác đã thực hiện.

### Outbox nối một cam kết cục bộ với việc giao lại về sau

Outbox là bảng lưu ý định gửi thông báo trong cùng cơ sở dữ liệu với dữ liệu nghiệp vụ:

```text
Transaction A
  INSERT đơn hàng
  INSERT sự kiện vào outbox
  COMMIT
        |
        v
Worker đọc sự kiện chưa giao
  gọi hệ thống ngoài
  ghi nhận giao thành công
```

Nếu ghi outbox thất bại, đơn cũng phải rollback. Nếu commit thành công nhưng process dừng ngay sau đó, bản ghi outbox vẫn còn để worker khác đọc.

Một hợp đồng đầu ra cho worker có thể chỉ cần mô tả:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PendingEvent:
    id: str
    kind: str
    payload_json: str


class EventPublisher(Protocol):
    def publish(self, event: PendingEvent) -> None:
        """Trả về khi nhận được xác nhận thành công theo giao thức đã chọn."""
```

Adapter HTTP chịu trách nhiệm mã hóa giao thức, xác thực dịch vụ, timeout và phân loại lỗi truyền tải. Worker chịu trách nhiệm lịch retry, giới hạn số lần thử và trạng thái outbox. Lõi tạo đơn chỉ biết ghi một sự kiện; nó không cần biết URL webhook.

Mã giả cho một worker đơn giản:

```text
lấy một sự kiện đến hạn xử lý
thử gửi qua EventPublisher
nếu được xác nhận thành công:
    đánh dấu sự kiện đã giao
nếu lỗi tạm thời:
    ghi số lần thử và thời điểm thử tiếp theo
nếu lỗi không thể tự khắc phục:
    chuyển trạng thái cần xử lý và phát tín hiệu vận hành
```

Schema ví dụ mới có cột `delivered_at`; để vận hành cần bổ sung cơ chế retry, claim/lease khi nhiều worker cùng đọc, phục hồi claim hết hạn và quan sát lỗi. Không được coi một vòng `SELECT id FROM outbox WHERE delivered_at IS NULL` là đủ cho nhiều worker.

### Outbox không có nghĩa “đúng một lần”

Tình huống thường gặp:

1. Dịch vụ ngoài đã thực hiện yêu cầu.
2. Worker mất kết nối hoặc dừng trước khi ghi nhận đã giao.
3. Worker khác gửi lại cùng sự kiện.

Do đó, khi có retry, phải thiết kế cho khả năng **giao lặp**. Giữ nguyên `event_id` qua mọi lần thử; nếu bên nhận hỗ trợ idempotency key thì dùng mã đó, và bên nhận phải lưu trạng thái chống lặp đủ lâu theo hợp đồng. Việc gửi một header tên `Idempotency-Key` tự nó không buộc bên nhận xử lý idempotent.

Nếu hệ thống ngoài trả về mã cho biết “đã tiếp nhận để xử lý”, đó chưa chắc là “tác vụ nghiệp vụ đã hoàn tất”. Hợp đồng của `publish` và trạng thái hiển thị phải nói rõ đang xác nhận mức nào.

Các điểm vận hành cần quyết định:

- Mỗi lời gọi có timeout và ngân sách thời gian phù hợp; không chờ vô hạn.
- Chỉ retry những lỗi được xác định là có thể thử lại. Có backoff, độ lệch ngẫu nhiên và giới hạn.
- Timeout có thể để lại kết quả chưa biết. Không tự kết luận rằng phía ngoài chưa xử lý.
- Không retry một thao tác có tác động tài chính chỉ vì “thấy lỗi mạng”; phải có idempotency và cách đối soát.
- Không giữ transaction cơ sở dữ liệu mở trong khi chờ mạng nếu không có lý do và thiết kế đặc biệt.
- URL đích, khóa API và thông tin xác thực lấy từ cấu hình tin cậy. Không cho người gọi tùy ý chỉ định URL để máy chủ truy cập.
- Payload chỉ mang thông tin cần thiết; không phát tán token, mật khẩu hoặc toàn bộ hồ sơ khách hàng.

## 7. Hai dạng idempotency cần phân biệt

Chống giao lặp sự kiện không đồng nghĩa chống tạo trùng đơn.

| Vấn đề | Mã ổn định nào cần có? | Nơi bảo vệ |
| --- | --- | --- |
| Worker gửi lại một sự kiện đã được xử lý | `event_id` | Bên nhận hoặc nơi thực hiện tác động |
| Khách gửi lại yêu cầu tạo đơn vì không nhận được phản hồi | Khóa yêu cầu do khách giữ ổn định | Biên ca sử dụng và cơ sở dữ liệu của ứng dụng |

Ví dụ hiện tại luôn sinh mã đơn mới cho mỗi lần gọi nên chưa idempotent ở cấp yêu cầu. Thêm UUID cho đơn không giải quyết được: lần retry vẫn có một UUID mới.

Một thiết kế mở rộng thường cần:

1. Nhận khóa yêu cầu trong phạm vi đã xác định, chẳng hạn theo khách hàng và thao tác.
2. Chuẩn hóa nội dung rồi lưu dấu vết của nội dung gắn với khóa.
3. Trong cùng giao dịch, giữ quyền xử lý khóa, tạo đơn, ghi outbox và lưu kết quả cần trả lại.
4. Dùng ràng buộc duy nhất để phân xử hai yêu cầu đến đồng thời.
5. Trả lại kết quả đã lưu khi cùng khóa và cùng nội dung; báo xung đột khi cùng khóa nhưng khác nội dung.
6. Xác định thời hạn giữ khóa và cách xử lý trạng thái đang làm hoặc lỗi chưa rõ kết quả.

Cụ thể hóa chính sách này theo cơ sở dữ liệu và API đang dùng. Không viết một biến `set()` toàn cục để lưu khóa rồi xem đó là bảo vệ bền vững: process có thể khởi động lại, và nhiều worker không dùng chung bộ nhớ.

## 8. Đồng bộ, bất đồng bộ và vòng đời tài nguyên

Tách trách nhiệm là quyết định kiến trúc. `def` hay `async def` là quyết định về mô hình thực thi và thư viện I/O. Hai quyết định này liên quan nhưng không thay thế nhau.

Ví dụ SQLite ở trên là đồng bộ. Nếu gọi trực tiếp nó trong một handler bất đồng bộ chạy trên event loop, các thao tác chặn có thể ngăn những tác vụ khác tiến triển. Chỉ đổi tên hàm thành `async def` không làm thao tác SQLite thành bất đồng bộ.

Có hai hướng hợp lệ tùy ứng dụng:

- Giữ ca sử dụng đồng bộ, chạy nó qua cơ chế thực thi đồng bộ hoặc thread phù hợp của máy chủ/framework. Toàn bộ vòng đời kết nối SQLite phải được tạo, sử dụng và đóng trong cùng ngữ cảnh thread thích hợp, không tạo connection ở event loop rồi tùy ý chuyển sang thread khác.
- Dùng hợp đồng async cùng driver async, `async with` và `await` xuyên suốt phần cần I/O. Đây là một thiết kế hợp đồng khác, không chỉ đổi một hàm ở ngoài cùng.

Tránh port có kiểu trả về lúc là giá trị, lúc là coroutine. Sự nhập nhằng đó đẩy trách nhiệm quản lý thực thi vào mọi người gọi.

Với ứng dụng WSGI hoặc ASGI:

- Khởi tạo cấu hình và các thành phần dùng chung ở nơi khởi động thích hợp.
- Unit of Work, ORM session và dữ liệu request có vòng đời theo thao tác, không là biến toàn cục chia sẻ tùy tiện.
- Pool kết nối hoặc HTTP client có thể dùng lâu dài nếu thư viện cho phép, nhưng cần đóng đúng vòng đời của process và đúng mô hình concurrency.
- Không giả định trạng thái trong bộ nhớ tự đồng bộ giữa các process của máy chủ.
- Tác vụ cần hoàn tất đáng tin cậy không nên chỉ chạy bằng một thread tự tạo sau khi trả response. Nếu process bị dừng hoặc triển khai lại, công việc có thể mất; dùng hàng đợi bền vững hoặc outbox và worker phù hợp.
- Khi hủy request hoặc dừng worker, tài nguyên phải được thu hồi. Hủy chờ không có nghĩa tác động phía ngoài chắc chắn chưa xảy ra.

Các nguyên tắc tương tự áp dụng khi cùng ca sử dụng được gọi từ CLI hoặc consumer hàng đợi: một lần xử lý có ranh giới tài nguyên rõ ràng, không tái sử dụng context của lần xử lý trước.

## 9. Kiểm thử đúng tầng, không chỉ mock mọi thứ

Một lợi ích của phân tách là có thể kiểm thử nhiều quy tắc mà không khởi chạy web server. Tuy nhiên, kiểm thử với fake hoặc mock không chứng minh được SQL, khóa hoặc rollback của database thật.

| Loại kiểm thử | Điều cần chứng minh | Phụ thuộc nên dùng |
| --- | --- | --- |
| Domain | Tính hợp lệ, tổng tiền, giá chụp tại thời điểm mua | Đối tượng Python thuần |
| Ca sử dụng | Trình tự đọc, tạo, ghi sự kiện, commit; các nhánh từ chối | Fake hoặc mock của các port |
| Adapter dữ liệu | Ánh xạ dữ liệu, bind tham số, ràng buộc và rollback | Cơ sở dữ liệu thật dùng cho kiểm thử |
| Adapter HTTP đầu vào | Parse dữ liệu, danh tính, mã trạng thái và body lỗi | Test client của framework và ca sử dụng kiểm soát được |
| Adapter tích hợp | Timeout, phân loại phản hồi, payload, khóa chống lặp | Máy chủ giả lập hoặc transport kiểm soát được |
| Xuyên suốt | Các thành phần thật ghép với nhau đúng cấu hình | Môi trường kiểm thử biệt lập |

Ví dụ kiểm thử ca sử dụng bằng `unittest` của thư viện chuẩn:

```python
# tests/test_create_order.py
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.application import CreateOrder, CreateOrderCommand, ProductNotFound
from app.domain import Product, RuleViolation


class CreateOrderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.uow = MagicMock()
        self.uow.__enter__.return_value = self.uow
        self.uow.products.get.return_value = Product("SP-01", 125000, True)
        ids = iter(["order-1", "event-1"])
        self.fixed_time = datetime(2025, 1, 1, tzinfo=timezone.utc)
        self.create = CreateOrder(
            uow_factory=lambda: self.uow,
            new_id=lambda: next(ids),
            now=lambda: self.fixed_time,
        )

    def test_create_uses_catalog_price_and_records_event(self) -> None:
        order = self.create(CreateOrderCommand("KH-01", "SP-01", 2))

        self.assertEqual(order.total_vnd, 250000)
        self.uow.orders.add.assert_called_once_with(order)
        event = self.uow.outbox.add.call_args.args[0]
        self.assertEqual(event.order_id, order.id)
        self.assertEqual(event.event_id, "event-1")
        self.assertEqual(event.occurred_at, self.fixed_time)
        self.uow.commit.assert_called_once_with()

    def test_rejects_boolean_quantity_without_writing(self) -> None:
        with self.assertRaises(RuleViolation):
            self.create(CreateOrderCommand("KH-01", "SP-01", True))

        self.uow.orders.add.assert_not_called()
        self.uow.outbox.add.assert_not_called()
        self.uow.commit.assert_not_called()

    def test_missing_product_does_not_commit(self) -> None:
        self.uow.products.get.return_value = None

        with self.assertRaises(ProductNotFound):
            self.create(CreateOrderCommand("KH-01", "UNKNOWN", 1))

        self.uow.orders.add.assert_not_called()
        self.uow.commit.assert_not_called()

    def test_outbox_failure_does_not_call_commit(self) -> None:
        self.uow.outbox.add.side_effect = RuntimeError("outbox unavailable")

        with self.assertRaises(RuntimeError):
            self.create(CreateOrderCommand("KH-01", "SP-01", 1))

        self.uow.orders.add.assert_called_once()
        self.uow.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
```

Có thể chạy bằng:

```bash
python -m unittest discover -s tests
```

Các kiểm thử này chỉ chứng minh lời gọi đến hợp đồng. `MagicMock` không có transaction thật và dễ chấp nhận cả những phương thức không tồn tại nếu không được ràng buộc thêm. Khi bộ hợp đồng ổn định, nên dùng fake nhỏ có hành vi rõ hoặc mock có giới hạn thuộc tính phù hợp. Không dùng mức độ linh hoạt của mock để che một thiết kế khó khởi tạo.

Ít nhất cần thêm các kiểm thử tích hợp sau cho adapter SQLite:

- Lưu thành công rồi đọc từ **kết nối mới**, xác minh có đúng đơn và outbox.
- Gây lỗi khi thêm outbox sau khi đã INSERT đơn, thoát context, đọc từ kết nối mới và xác minh không có cả hai bản ghi của lượt đó.
- Thoát Unit of Work mà không gọi `commit`, xác minh dữ liệu chưa được lưu.
- Ghi SKU không tồn tại, xác minh ràng buộc khóa ngoại đang thực sự có hiệu lực trên kết nối đó.
- Thay đổi giá danh mục, xác minh đơn cũ vẫn giữ đơn giá đã chụp.

Dùng database file tạm biệt lập cho từng kiểm thử. Nếu dùng `:memory:` với SQLite, cần nhớ mỗi kết nối thông thường có database riêng; đóng kết nối tạo schema rồi mở kết nối mới không tự giữ lại dữ liệu cũ. Một cấu hình kiểm thử không giống vòng đời thật có thể làm sai kết luận về kiến trúc.

Khi chuyển sang PostgreSQL, không dùng kết quả kiểm thử SQLite để kết luận về isolation, khóa hoặc cú pháp của PostgreSQL. Có thể dùng chung bộ kiểm thử hợp đồng repository, nhưng vẫn cần kiểm thử adapter trên đúng loại cơ sở dữ liệu mục tiêu.

## 10. Giữ ranh giới khi cấu hình, đóng gói và quan sát

Một ứng dụng được tách tốt vẫn có thể bị buộc chặt trở lại ở những chi tiết ngoài luồng chính.

### Cấu hình và phụ thuộc

- Cấu hình đường dẫn database, endpoint, timeout và chế độ chạy ở bootstrap; không rải `os.getenv()` trong các hàm tính toán nghiệp vụ.
- Khóa API và thông tin xác thực đến từ nguồn bí mật phù hợp, không đặt trong mã, dữ liệu ví dụ hoặc gói phát hành.
- Khai báo và cố định phụ thuộc theo quy trình của dự án. Core không nên bắt buộc cài toàn bộ framework web chỉ để chạy kiểm thử domain.
- Không chạy migration, gọi mạng hoặc mở kết nối chỉ vì import một module. Import nên có thể dùng an toàn trong test, CLI và lúc máy chủ nạp ứng dụng.
- Tách lệnh migration hoặc khởi tạo dữ liệu khỏi đường xử lý mỗi request. Với nhiều process, việc cùng tự tạo schema lúc khởi động có thể gây xung đột.

### Quan sát một thao tác đi qua nhiều thành phần

Log hữu ích khi phản ánh một sự kiện rõ ràng: bắt đầu ca sử dụng, commit thành công, gửi sự kiện thất bại, retry hoặc cần can thiệp. Dùng mã tương quan để nối request, đơn và sự kiện; không cần truyền toàn bộ request object vào domain chỉ để ghi log.

Với outbox, theo dõi ít nhất số lượng sự kiện chờ, tuổi của sự kiện chờ lâu nhất và lỗi gửi liên tiếp. “Tạo đơn thành công 100%” không chứng minh việc tích hợp đang hoạt động nếu hàng nghìn sự kiện mắc lại trong outbox.

Không ghi token, thông tin thanh toán hoặc toàn bộ payload nhạy cảm. Khi dùng dữ liệu log, cần phân biệt lỗi nghiệp vụ dự kiến với lỗi hạ tầng; không đếm mọi lần khách nhập sai là một sự cố máy chủ.

### Đóng gói và triển khai

CLI, web server và worker có thể dùng chung một gói Python nhưng có điểm vào khác nhau. Điều này không buộc phải tách thành ba microservice. Bản phát hành cần chứa đúng mã, migration và cấu hình mẫu không có bí mật; môi trường triển khai cung cấp thông số thật.

Cùng một phiên bản ứng dụng có thể chạy nhiều process với các vai trò khác nhau. Dữ liệu và công việc bền vững phải nằm trong hệ thống lưu trữ thích hợp, không nằm trong một biến ở process web. Khi đổi schema sự kiện, cần cân nhắc worker và bên nhận còn chạy phiên bản cũ; tên `order.created.v1` giúp thể hiện phiên bản hợp đồng nhưng không tự giải quyết tương thích.

## 11. Chọn mức phân tách vừa đủ

Đảo ngược phụ thuộc không có nghĩa mọi hàm phải có một interface và một factory riêng.

| Bối cảnh | Cách bắt đầu hợp lý |
| --- | --- |
| Script cá nhân ngắn, một đầu vào và ít quy tắc | Tách hàm xử lý thuần khỏi hàm đọc/ghi, chưa cần nhiều lớp |
| CLI và API dùng cùng nghiệp vụ | Có ca sử dụng chung, DTO đầu vào và adapter riêng |
| Nhiều thao tác phải commit cùng nhau | Unit of Work hoặc cơ chế transaction có hợp đồng rõ |
| Gọi dịch vụ ngoài có tác động cần retry | Port tích hợp, idempotency, trạng thái xử lý; cân nhắc outbox |
| Ứng dụng lớn với nhiều nhóm nghiệp vụ | Module theo năng lực nghiệp vụ, ranh giới và quyền sở hữu rõ |

Một repository không nhất thiết tương ứng một bảng. Nó nên phục vụ cách đọc/ghi mà nghiệp vụ cần. Ngược lại, một màn hình báo cáo chỉ đọc có thể dùng một query service trả DTO trực tiếp, thay vì tải hàng loạt entity rồi mới tính toán trong Python. Vẫn phải giữ SQL trong adapter và kiểm tra quyền truy cập đúng nơi.

Các dấu hiệu đang tách quá mức:

- Hàng loạt lớp chỉ chuyển tiếp cùng tham số mà không bảo vệ ranh giới nào.
- Một thay đổi nhỏ phải đi qua nhiều factory không có lựa chọn thực tế.
- Interface chung như `execute(data)` hoặc `save_anything()` che hết ý nghĩa nghiệp vụ.
- Chuyển domain object thành dictionary rồi lại dựng lại ở mọi lời gọi nội bộ mà không có ranh giới tuần tự hóa.

Các dấu hiệu chưa tách đủ:

- Router, CLI và worker có ba bản sao của cùng quy tắc.
- Mã ứng dụng phải kiểm tra kiểu connection để quyết định cách hoạt động.
- Repository tự gửi email hoặc tự commit khiến ca sử dụng không thể rollback cả thao tác.
- Test quy tắc tính tiền cần khởi động máy chủ hoặc phải có khóa API thật.
- Model nghiệp vụ chứa mã HTTP, đường dẫn template hoặc đối tượng ORM session.

Phân lớp là tổ chức mã trong một ứng dụng. Microservice là quyết định về ranh giới triển khai, dữ liệu và giao tiếp qua mạng. Một ứng dụng nguyên khối có module rõ ràng thường là điểm bắt đầu dễ kiểm thử, dễ giao dịch và ít chi phí vận hành hơn việc chia dịch vụ chỉ để có nhiều repository.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Router, CLI và worker đều tự kiểm tra giới hạn số lượng | Quy tắc bị sao chép; một đầu vào có thể nhận đơn mà đầu vào khác từ chối | Đặt bất biến `1 <= quantity <= 100` trong domain; mỗi adapter chỉ parse và chuyển lỗi theo giao thức của mình. |
| Repository `add()` tự mở kết nối và commit | Các bước không còn chung giao dịch; ghi outbox lỗi vẫn để lại đơn | Truyền cùng connection từ Unit of Work cho các repository; chỉ ca sử dụng gọi `commit()` sau khi cả đơn và sự kiện đã được thêm. |
| Gọi webhook rồi rollback nếu có lỗi tiếp theo | Transaction database không quản lý tác động HTTP; bên ngoài có thể đã xử lý dù đơn bị hủy | Ghi đơn cùng outbox trước; worker gửi sau commit và dùng `event_id` ổn định để bên nhận chống xử lý lặp. |
| `except Exception` trả “không tìm thấy sản phẩm” hoặc HTTP 400 | Lỗi kết nối và lỗi lập trình bị che thành lỗi người gọi, gây chẩn đoán sai | Chỉ dùng `None` cho trường hợp không có sản phẩm; ánh xạ lỗi đã biết, để lỗi bất ngờ thành phản hồi chung và log nội bộ đã loại bí mật. |
| Đổi handler thành `async def` nhưng vẫn gọi SQLite chặn trực tiếp | Tên hàm không thay đổi driver; event loop có thể bị giữ bởi I/O đồng bộ | Chạy toàn bộ ca sử dụng đồng bộ qua cơ chế thread phù hợp, tạo và đóng kết nối trong cùng ngữ cảnh; hoặc thiết kế port và driver async xuyên suốt. |
| Tin `quantity=true`, giá hoặc `customer_id` do khách gửi | `bool` là lớp con của `int`; dữ liệu biên có thể vượt quy tắc và giả danh người mua | Dùng kiểm tra kiểu chính xác cho số lượng, lấy giá từ danh mục và lấy danh tính từ ngữ cảnh xác thực; vẫn kiểm tra quyền trong luồng chung. |

## Bài thực hành

Dùng đúng giả định minh họa đã nêu trong bài, thực hiện độc lập từng yêu cầu sau:

1. **Adapter đầu vào cơ bản:** Bổ sung adapter HTTP cho `CreateOrder`. Dữ liệu chuẩn là `{"sku": "SP-01", "quantity": 2}`, danh tính giả lập đã xác thực là `KH-01`, giá danh mục `125000`. Chỉ nhận `sku` và `quantity`, không nhận giá hay khách hàng từ JSON. Đầu ra cần có route không chứa SQL, test trả `201` cùng tổng `250000`, test SKU `UNKNOWN` trả `404`, và test `quantity=true` trả `400` mà không gọi ca sử dụng. Chọn cơ chế xác thực giả lập trong test, không cần xây hệ thống đăng nhập.
2. **Quy tắc và giá trị biên:** Bổ sung giảm giá: đơn từ 10 sản phẩm được giảm 5% trên tổng trước giảm. Làm tròn xuống đến đồng và không thay đổi giá gốc đã lưu. Với giá `125000`, kiểm tra số lượng `9`, `10`, `100`; thêm ca giá `101`, số lượng `11` để kiểm tra làm tròn. Đầu ra là hàm/quy tắc domain, test tổng trước giảm, tiền giảm, số phải trả, cùng đề xuất các trường cần lưu để lịch sử không đổi khi quy tắc thay đổi.
3. **Ngoại lệ giao dịch:** Khởi tạo database SQLite file tạm từ schema của bài, chưa có đơn; để `orders.add()` thực sự INSERT rồi làm `outbox.add()` phát sinh `RuntimeError`. Viết test tích hợp gọi `CreateOrder`, bắt lỗi, sau khi thoát context mở kết nối mới để kiểm tra. Đầu ra là test chứng minh cả bảng `orders` lẫn `outbox` vẫn có `0` bản ghi; không chỉ assert trên mock rằng chưa commit.
4. **Thiết kế tổng hợp:** Có hai process worker, một sự kiện `event-1` đã commit và bên nhận có thể đã xử lý trước khi worker gửi bị dừng. Thiết kế worker outbox với cơ sở dữ liệu do bạn chọn. Đầu ra là bảng trạng thái, các trường phục vụ claim/retry, cách claim nguyên tử, cách phục hồi claim hết hạn và hợp đồng chống xử lý lặp bằng `event_id` tại bên nhận; mô tả riêng ca dừng trước gửi và ca dừng sau gửi nhưng chưa đánh dấu. Chưa cần viết hết mã triển khai.

Không dùng việc “đã có bảng outbox” để kết luận yêu cầu 4 đã hoàn tất. Không đưa quy tắc giảm giá chỉ vào HTTP adapter, vì CLI vẫn phải áp dụng cùng quy tắc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Adapter HTTP:** route gọi `parse_order_fields`, lấy `KH-01` từ ngữ cảnh xác thực giả lập, rồi dựng `CreateOrderCommand("KH-01", sku, quantity)`. Với sản phẩm chuẩn, trả `201` và tổng `250000`; với `ProductNotFound`, trả `404`. Parser phải từ chối `true` trước khi gọi ca sử dụng vì đây là boolean, không phải số nguyên đầu vào hợp lệ. Các test kiểm tra cả status/body và command đã truyền; domain/application không import framework. Cách này giữ một luồng nghiệp vụ cho CLI lẫn HTTP.
2. **Giảm giá:** đặt phép tính trong domain: `subtotal = quantity * unit_price_vnd`; `discount = subtotal * 5 // 100` nếu `quantity >= 10`, ngược lại là `0`; `payable = subtotal - discount`. Kết quả `(subtotal, discount, payable)` lần lượt là `(1125000, 0, 1125000)` cho 9 sản phẩm, `(1250000, 62500, 1187500)` cho 10, `(12500000, 625000, 11875000)` cho 100, và `(1111, 55, 1056)` với giá 101, số lượng 11. Phép chia nguyên thực hiện chính sách làm tròn xuống cho các số không âm. Lưu đơn giá gốc, số lượng, tiền giảm, số phải trả và định danh chính sách cần đối soát trong cùng transaction; tổng trước giảm có thể lưu hoặc suy ra từ dữ liệu gốc bất biến. Không tính lại đơn cũ từ chính sách hiện hành.
3. **Rollback thật:** dùng Unit of Work SQLite thật; sau khi `__enter__` mở giao dịch, thay riêng phương thức thêm outbox bằng hàm ném lỗi, vẫn để repository đơn dùng SQL thật. Gọi ca sử dụng phải làm lỗi nổi lên; `__exit__` rollback rồi đóng connection. Chỉ sau đó mới mở connection độc lập và assert hai giá trị `COUNT(*)` bằng `0`. Không dùng hai connection `:memory:` riêng vì chúng không chia sẻ database; không dùng assert “chưa gọi commit” trên mock vì nó không chứng minh trạng thái bền vững.
4. **Worker hai process:** một thiết kế PostgreSQL có trạng thái `pending`, `processing`, `delivered`, `needs_attention`, kèm `attempts`, `next_attempt_at`, `lease_until`, `claim_token` và lỗi đã làm sạch. Trong transaction ngắn, chọn sự kiện đến hạn với khóa hàng `FOR UPDATE SKIP LOCKED`, chuyển sang `processing`, cấp token/lease rồi commit trước khi gọi mạng. Ghi nhận kết quả chỉ khi token vẫn thuộc lượt claim đó; lỗi tạm thời quay về lịch retry có backoff, lỗi không thể tự sửa chuyển `needs_attention`. Lease hết hạn cho phép claim lại. Dừng trước gửi sẽ được phục hồi và gửi; dừng sau gửi nhưng chưa đánh dấu có thể gửi lặp, nên giữ nguyên `event-1` và yêu cầu bên nhận lưu khóa chống lặp gắn nguyên tử với tác động của nó. Không đánh dấu đã giao trước gửi vì sẽ làm mất thông báo; không giữ khóa database suốt thời gian gọi mạng. Lease không tự loại bỏ cửa sổ giao lặp, đặc biệt khi một worker chậm vẫn đang gửi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hướng gọi khi chạy từ ca sử dụng đến adapter không buộc application phải import adapter cụ thể?
2. `Protocol` có tự kiểm tra JSON đầu vào hoặc bảo đảm adapter rollback đúng không? Vì sao?
3. Sau khi commit đơn và outbox nhưng webhook chưa được gửi, ứng dụng có thể khẳng định điều gì với người gọi?
4. Vì sao `event_id` ổn định vẫn không ngăn khách tạo hai đơn khi gửi lại cùng yêu cầu?
5. Nếu chỉ đổi một handler đồng bộ thành `async def`, điều gì xảy ra với lời gọi SQLite đồng bộ trong handler đó?
6. Khi nào dùng một hàm thuần là đủ, và khi nào Unit of Work giải quyết một nhu cầu thực sự?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Application gọi phương thức theo port mà nó khai báo; adapter triển khai port và được composition root truyền vào. Vì vậy hướng gọi lúc chạy có thể đi ra hạ tầng trong khi hướng phụ thuộc mã nguồn của lõi vẫn hướng vào hợp đồng ổn định.
2. Không. `Protocol` mô tả cấu trúc cho kiểm tra kiểu, không xác thực dữ liệu không tin cậy hay ngữ nghĩa transaction. Cần parser/kiểm tra domain và kiểm thử hợp đồng, tích hợp với database thật để chứng minh các hành vi đó.
3. Có thể khẳng định đơn và ý định gửi sự kiện đã được lưu nguyên tử. Không được khẳng định bên ngoài đã nhận hoặc hoàn tất công việc, vì giao sự kiện là bước độc lập sau commit.
4. `event_id` nhận diện một sự kiện; mỗi lượt tạo đơn hiện tại sinh đơn và sự kiện mới. Chống tạo trùng yêu cầu cần khóa yêu cầu ổn định, ràng buộc duy nhất và chính sách trả lại kết quả trong cùng phạm vi khách hàng/thao tác.
5. Driver vẫn chặn; nếu chạy trực tiếp trên event loop, nó có thể trì hoãn các tác vụ khác. Cần offload trọn vòng đời ca sử dụng đồng bộ theo cơ chế framework hoặc dùng driver và hợp đồng async, không chỉ thay cú pháp ở handler.
6. Hàm thuần đủ cho một phép biến đổi/quy tắc không có I/O và không cần điều phối nhiều tài nguyên. Unit of Work hữu ích khi các thao tác như ghi đơn và outbox phải cùng commit/rollback; tạo thêm lớp mà không có ranh giới cần bảo vệ chỉ làm cấu trúc phức tạp hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Domain không import framework HTTP, driver database hoặc HTTP client cụ thể.
- [ ] CLI, HTTP và worker đầu vào gọi cùng ca sử dụng thay vì sao chép quy tắc.
- [ ] Parser từ chối kiểu dữ liệu sai, gồm boolean ở trường số lượng; domain từ chối số lượng ngoài 1–100.
- [ ] Giá lấy từ danh mục và đơn lưu giá tại thời điểm mua, không tin giá do người gọi gửi.
- [ ] Danh tính được xác thực tại biên và quyền nghiệp vụ được kiểm tra trong luồng mà mọi đầu vào đều đi qua trước khi dùng thật.
- [ ] Mọi repository của một lượt dùng cùng giao dịch; `add()` không tự commit và lỗi ghi outbox rollback cả đơn.
- [ ] Kiểm thử database thật xác minh kết quả từ connection mới, kể cả nhánh chưa commit và nhánh lỗi.
- [ ] Không giữ transaction tạo đơn khi gọi mạng; trạng thái “đã tạo đơn” tách biệt với “đã giao sự kiện”.
- [ ] Thiết kế gửi sự kiện có timeout, retry giới hạn, claim/lease và chống xử lý lặp; không coi schema outbox minh họa là worker hoàn chỉnh.
- [ ] Kết nối/session có vòng đời theo thao tác; không chạy I/O chặn trên event loop hoặc chia sẻ connection sai thread.
- [ ] Cấu hình và bí mật nằm ngoài domain; lỗi trả cho khách và log không lộ token, SQL hay dữ liệu nhạy cảm.
- [ ] Phạm vi chưa hỗ trợ như thanh toán, tồn kho và idempotency cấp yêu cầu được nêu rõ trước khi phát hành sản phẩm thực tế.

## Kết luận

Ranh giới tốt khiến mỗi phần trả lời một câu hỏi rõ: giao diện nhận và trả gì, nghiệp vụ cho phép điều gì, dữ liệu được lưu thế nào, hệ thống ngoài được gọi theo hợp đồng nào. Ca sử dụng điều phối thao tác; domain bảo vệ quy tắc; adapter giữ chi tiết công nghệ; composition root ghép chúng lại.

Giá trị của sự phân tách thể hiện khi có thay đổi: thêm CLI không sao chép quy tắc từ route, đổi database không sửa cách tính đơn, lỗi webhook không làm ứng dụng nói sai về dữ liệu đã commit, và kiểm thử có thể chứng minh từng ranh giới bằng công cụ phù hợp.

## Tài liệu tham khảo

- [Python — typing.Protocol](https://docs.python.org/3/library/typing.html#typing.Protocol)
  Tra cứu hợp đồng kiểu cấu trúc và phân biệt annotation với xác thực hành vi khi chạy.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html)
  Tra cứu bind tham số, quản lý transaction, kết nối và lưu ý an toàn thread của adapter SQLite.
- [Python — unittest.mock](https://docs.python.org/3/library/unittest.mock.html)
  Tra cứu mock có giới hạn thuộc tính, kiểm tra lời gọi và phân biệt kiểm thử điều phối với kiểm thử lưu trữ thật.
- [SQLite — Atomic Commit In SQLite](https://www.sqlite.org/atomiccommit.html)
  Tra cứu cách SQLite bảo đảm cam kết nguyên tử trong phạm vi database, không bao gồm tác động HTTP bên ngoài.
