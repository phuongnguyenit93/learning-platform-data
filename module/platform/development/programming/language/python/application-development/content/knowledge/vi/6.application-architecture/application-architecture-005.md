# Tổ chức repository, adapter và ranh giới giao dịch

> **Trọng tâm bài học:** Tổ chức ca sử dụng Python để CLI, API và worker dùng chung nghiệp vụ thông qua repository và adapter có hợp đồng rõ ràng. **Nguyên tắc cốt lõi:** Những thay đổi cần nguyên tử phải dùng chung một giao dịch do Unit of Work quản lý; repository không tự commit và rollback cơ sở dữ liệu không hoàn tác được tác động ở dịch vụ ngoài.

## Mục tiêu học tập

- Phân biệt repository, adapter và Unit of Work bằng trách nhiệm và hướng phụ thuộc của chúng.
- Thiết kế port tối thiểu cho ca sử dụng đặt hàng mà không đưa SQL hay HTTP vào domain.
- Lắp ghép CLI với SQLite adapter để trừ tồn kho và ghi đơn trong cùng một giao dịch.
- Kiểm chứng commit, rollback, chống lặp và xung đột bằng trạng thái dữ liệu sau mỗi ca kiểm thử.
- Xác định ranh giới giao dịch khi bổ sung API, tác vụ nền hoặc transactional outbox.

Một thao tác “đặt hàng” có thể đi qua HTTP, kiểm tra dữ liệu, trừ tồn kho, ghi đơn hàng và gửi thông báo. Nếu mỗi thành phần tự mở kết nối, tự `commit()` hoặc gọi thẳng thành phần kế tiếp, rất khó trả lời hai câu hỏi quan trọng: quy tắc nghiệp vụ nằm ở đâu, và khi một bước thất bại thì những thay đổi nào được hoàn tác?

Bài học này tổ chức ứng dụng Python quanh **ca sử dụng**, dùng **repository** để diễn đạt việc truy cập dữ liệu, **adapter** để nối với công nghệ cụ thể và **Unit of Work** để quản lý một giao dịch. Cùng một ca sử dụng có thể được gọi từ CLI, API web hoặc tác vụ nền mà không phải viết lại nghiệp vụ.

## 1. Ba khái niệm cần phân biệt

### Repository

Trong bài này, repository là đối tượng cung cấp cách đọc và ghi dữ liệu theo ngôn ngữ của ứng dụng, không phải kho mã Git.

Ví dụ:

```python
orders.get(request_id)
orders.add(order)
stocks.reserve(sku, quantity)
```

Những lời gọi này diễn đạt điều ứng dụng cần. Chúng không buộc ca sử dụng biết tên bảng, câu SQL, đối tượng ORM hay địa chỉ máy chủ cơ sở dữ liệu.

Repository không nhất thiết phải có đủ `create`, `read`, `update`, `delete`. Một repository chỉ có hai phương thức phù hợp nghiệp vụ thường rõ nghĩa hơn một lớp `BaseRepository` chứa hàng chục phương thức chung chung. Các truy vấn báo cáo phức tạp cũng có thể đi qua một giao diện truy vấn riêng, trả về mô hình đọc phù hợp, thay vì ép vào repository của thực thể.

### Adapter

Adapter chuyển đổi giữa giao diện mà ứng dụng cần và một công nghệ bên ngoài:

- HTTP adapter đổi request thành lệnh gọi ca sử dụng, rồi đổi kết quả thành response.
- CLI adapter đổi tham số dòng lệnh thành cùng lệnh gọi đó.
- SQLite hoặc PostgreSQL adapter thực thi thao tác lưu trữ.
- Adapter của dịch vụ ngoài đổi lời gọi ứng dụng thành HTTP request, thông điệp hàng đợi hoặc lời gọi SDK.

Repository triển khai bằng SQL là một loại adapter đầu ra. Không phải adapter nào cũng là repository: bộ gửi email hoặc bộ gọi API thanh toán có giao diện và đặc tính lỗi khác bộ lưu trữ thực thể.

### Ranh giới giao dịch

Giao dịch xác định tập thay đổi phải thành công hoặc thất bại cùng nhau. Với ca sử dụng tạo đơn hàng:

> Trừ tồn kho và ghi đơn hàng phải nằm trong cùng một giao dịch của cùng cơ sở dữ liệu.

**Application service** quyết định cần giao dịch cho việc gì và khi nào có thể chấp nhận kết quả. **Unit of Work** quản lý kết nối hoặc session, `commit`, `rollback` và việc đóng tài nguyên. Repository sử dụng tài nguyên đó nhưng không tự kết thúc giao dịch.

## 2. Hướng phụ thuộc và đường đi của một yêu cầu

```mermaid
flowchart TD
    I["CLI / HTTP / worker"] -->|gọi| A["Ca sử dụng trong application"]
    A -->|áp dụng| D["Quy tắc domain"]
    A -->|phụ thuộc giao diện| P["Port repository và Unit of Work"]
    S["SQLite adapter"] -.->|hiện thực| P
    S -->|thực thi giao dịch| B["Cơ sở dữ liệu SQLite"]
    C["Composition root"] -->|cấp factory cho| I
    C -->|chọn triển khai| S
```

Ở thời điểm chạy, ca sử dụng gọi repository thật. Trong mã nguồn, ca sử dụng chỉ phụ thuộc vào giao diện nhỏ mà nó cần. Adapter phụ thuộc vào giao diện đó và triển khai nó.

Một bố cục phụ thuộc dễ kiểm soát:

| Phần | Chứa gì | Không nên chứa gì |
|---|---|---|
| `domain` | Thực thể, giá trị, quy tắc và lỗi nghiệp vụ | HTTP request, SQL, session ORM |
| `application` | Ca sử dụng, command, port, điều phối giao dịch | Cấu hình máy chủ, chi tiết SQL |
| `adapters` | Repository thật, bộ gọi API, bộ gửi thông điệp | Chính sách nghiệp vụ bị giấu trong mã kết nối |
| `entrypoints` | HTTP route, CLI, hàm xử lý tác vụ nền | Một bản sao ca sử dụng cho từng kênh |
| Composition root | Đọc cấu hình, lắp các triển khai vào ứng dụng | Logic quyết định đặt hàng |

Composition root là nơi duy nhất cần biết đồng thời cả ca sử dụng và các triển khai cụ thể. Với ứng dụng nhỏ, nó có thể là `__main__.py` hoặc hàm tạo ứng dụng web, không cần một hệ thống dependency injection phức tạp.

Đây là hướng tổ chức, không phải yêu cầu mỗi lớp phải có một file. Một script nhỏ có thể bắt đầu trong vài file rồi tách khi có nhu cầu thay thế, kiểm thử hoặc phối hợp nhiều thành phần.

## 3. Tổ chức kho mã theo khả năng thay đổi

Ví dụ ứng dụng có một chức năng đặt hàng:

```text
project/
├── pyproject.toml
├── src/
│   └── shop/
│       ├── __init__.py
│       ├── __main__.py
│       ├── domain.py
│       ├── application/
│       │   ├── __init__.py
│       │   ├── ports.py
│       │   └── place_order.py
│       └── adapters/
│           ├── __init__.py
│           └── sqlite_adapter.py
└── tests/
    └── test_place_order.py
```

Khi có nhiều chức năng lớn, có thể tổ chức theo miền trước:

```text
shop/
├── ordering/
│   ├── domain.py
│   ├── application/
│   └── adapters/
├── catalog/
└── bootstrap.py
```

Điều cần giữ là ranh giới phụ thuộc, không phải tên thư mục. Tránh gom mọi thứ vào `utils.py`, đặt toàn bộ nghiệp vụ trong `services.py` không phân chia, hoặc tạo vòng import giữa adapter và application.

Với cấu trúc `src`, mã nguồn cần được cài vào môi trường làm việc, chẳng hạn qua cài đặt editable sau khi cấu hình đóng gói. Các lệnh minh họa dưới đây dùng `PYTHONPATH=src` để tập trung vào kiến trúc, không yêu cầu cấu hình build cụ thể. Khi phát hành, hãy đóng gói ứng dụng thay vì dựa vào biến này.

## 4. Thiết kế ca sử dụng trước khi chọn công nghệ

Tình huống minh họa:

- Tồn kho của một mã hàng là số nguyên không âm.
- Một yêu cầu đặt hàng có `request_id`, `sku` và số lượng nguyên dương.
- Nếu đủ hàng, ứng dụng vừa trừ tồn kho vừa ghi một đơn hàng.
- Nếu không đủ hàng hoặc ghi đơn thất bại, tồn kho không được thay đổi.
- Gửi lại cùng `request_id` và cùng nội dung trả về đơn đã có, không trừ kho lần nữa.
- Dùng lại `request_id` với nội dung khác là lỗi.

Ở đây mỗi yêu cầu tạo một đơn có đúng một mã hàng. Chưa có thanh toán, giao hàng, nhiều dòng hàng hay chỉnh sửa đơn. `request_id` cũng là định danh đơn trong ví dụ nhằm giữ mô hình nhỏ; ứng dụng thật có thể tách khóa chống lặp khỏi mã đơn hàng.

### 4.1. Domain không biết SQLite hay HTTP

File `src/shop/domain.py`:

```python
from dataclasses import dataclass


class OutOfStock(Exception):
    pass


class RequestConflict(Exception):
    pass


@dataclass(frozen=True)
class Order:
    request_id: str
    sku: str
    quantity: int

    def __post_init__(self) -> None:
        if not self.request_id.strip():
            raise ValueError("request_id must not be blank")
        if not self.sku.strip():
            raise ValueError("sku must not be blank")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
```

`frozen=True` làm cho kết quả trả về không bị sửa thuộc tính ngoài ý muốn. Việc kiểm tra `type(...) is int` ở đây còn loại `True` và `False`, vốn là các giá trị thuộc kiểu con của `int` trong Python. HTTP adapter vẫn cần kiểm tra và chuyển đổi dữ liệu đầu vào theo hợp đồng API; domain bảo vệ điều kiện của mô hình sau bước chuyển đổi đó.

Đây là mô hình giá trị đơn giản. Khi nghiệp vụ phức tạp hơn, các thao tác chuyển trạng thái nên được biểu diễn bằng phương thức có tên rõ nghĩa thay vì để mọi nơi tự gán thuộc tính.

### 4.2. Port chỉ mô tả điều ca sử dụng cần

File `src/shop/application/ports.py`:

```python
from __future__ import annotations

from types import TracebackType
from typing import Protocol

from shop.domain import Order


class StockRepository(Protocol):
    def reserve(self, sku: str, quantity: int) -> bool:
        """Trừ hàng nếu đủ; trả False nếu không thể đáp ứng."""
        ...


class OrderRepository(Protocol):
    def get(self, request_id: str) -> Order | None:
        ...

    def add(self, order: Order) -> None:
        ...


class UnitOfWork(Protocol):
    stocks: StockRepository
    orders: OrderRepository

    def __enter__(self) -> UnitOfWork:
        ...

    def commit(self) -> None:
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        ...
```

`Protocol` cho phép các triển khai phù hợp về cấu trúc mà không cần kế thừa lớp port. Nó giúp công cụ kiểm tra kiểu hiểu hợp đồng; không tự kiểm tra mọi điều kiện lúc chạy và không tự cung cấp giao dịch.

Hợp đồng quan trọng hơn hình dạng phương thức:

- `reserve()` phải kiểm tra đủ hàng và trừ hàng như một thao tác an toàn trước cạnh tranh ghi.
- `add()` chỉ ghi trong giao dịch hiện tại, không tự `commit()`.
- Hai repository trong một Unit of Work phải dùng chung giao dịch.
- Thoát Unit of Work khi chưa commit phải hoàn tác thay đổi.
- Không giữ lại repository để dùng sau khi Unit of Work đã đóng.

Từ “an toàn” trong `reserve()` cần được hiện thực bằng khả năng của cơ sở dữ liệu, không chỉ bằng kiểm tra `if` trong Python.

### 4.3. Application service điều phối một lần đặt hàng

File `src/shop/application/place_order.py`:

```python
from collections.abc import Callable
from dataclasses import dataclass

from shop.application.ports import UnitOfWork
from shop.domain import Order, OutOfStock, RequestConflict


@dataclass(frozen=True)
class PlaceOrder:
    request_id: str
    sku: str
    quantity: int


def place_order(
    command: PlaceOrder,
    uow_factory: Callable[[], UnitOfWork],
) -> Order:
    requested = Order(
        request_id=command.request_id,
        sku=command.sku,
        quantity=command.quantity,
    )

    with uow_factory() as uow:
        existing = uow.orders.get(requested.request_id)
        if existing is not None:
            if existing != requested:
                raise RequestConflict(requested.request_id)
            return existing

        if not uow.stocks.reserve(requested.sku, requested.quantity):
            raise OutOfStock(requested.sku)

        uow.orders.add(requested)
        uow.commit()
        return requested
```

Đọc hàm theo thứ tự sẽ thấy toàn bộ ca sử dụng: dựng dữ liệu hợp lệ, xử lý lặp, giữ hàng, ghi đơn, chấp nhận giao dịch. Không có HTTP status, câu SQL hay cấu hình kết nối trong hàm.

Nhánh trả lại đơn cũ không gọi `commit()` vì không có thay đổi cần chấp nhận. Adapter sẽ kết thúc giao dịch đọc đó bằng rollback khi thoát. Điều này phù hợp với chính sách “mặc định rollback” của ví dụ.

Factory tạo Unit of Work mới cho mỗi lần gọi. Không truyền một kết nối dùng chung toàn cục rồi để nhiều request cùng thay đổi trạng thái giao dịch của nó.

## 5. SQLite adapter: chia sẻ kết nối, không chia sẻ quyền commit

Ví dụ dùng cú pháp Python 3.10 trở lên và thư viện chuẩn. SQLite được chọn để nhìn rõ cơ chế; các quyết định khóa của nó không được sao chép nguyên xi sang mọi hệ quản trị khác.

File `src/shop/adapters/sqlite_adapter.py`:

```python
import sqlite3
from contextlib import closing
from types import TracebackType

from shop.domain import Order


class SqliteStockRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def reserve(self, sku: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        cursor = self._connection.execute(
            """
            UPDATE stock
               SET available = available - ?
             WHERE sku = ? AND available >= ?
            """,
            (quantity, sku, quantity),
        )
        return cursor.rowcount == 1


class SqliteOrderRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, request_id: str) -> Order | None:
        row = self._connection.execute(
            """
            SELECT request_id, sku, quantity
              FROM orders
             WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()
        if row is None:
            return None
        return Order(request_id=row[0], sku=row[1], quantity=row[2])

    def add(self, order: Order) -> None:
        self._connection.execute(
            """
            INSERT INTO orders (request_id, sku, quantity)
            VALUES (?, ?, ?)
            """,
            (order.request_id, order.sku, order.quantity),
        )


class SqliteUnitOfWork:
    def __init__(self, database: str) -> None:
        self._database = database
        self._connection: sqlite3.Connection | None = None
        self._committed = False

    def __enter__(self) -> "SqliteUnitOfWork":
        if self._connection is not None:
            raise RuntimeError("Unit of Work is already open")

        connection = sqlite3.connect(
            self._database,
            timeout=5.0,
            isolation_level=None,
        )
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
        except BaseException:
            connection.close()
            raise

        self._connection = connection
        self._committed = False
        self.stocks = SqliteStockRepository(connection)
        self.orders = SqliteOrderRepository(connection)
        return self

    def commit(self) -> None:
        if self._connection is None or self._committed:
            raise RuntimeError("No active uncommitted Unit of Work")
        self._connection.execute("COMMIT")
        self._committed = True

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        connection = self._connection
        try:
            if connection is not None and connection.in_transaction:
                connection.execute("ROLLBACK")
        finally:
            if connection is not None:
                connection.close()
            self._connection = None


def init_demo_db(database: str) -> None:
    """Khởi tạo dữ liệu minh họa, không thay cho migration sản xuất."""
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS stock (
                sku TEXT PRIMARY KEY NOT NULL,
                available INTEGER NOT NULL CHECK (available >= 0)
            );

            CREATE TABLE IF NOT EXISTS orders (
                request_id TEXT PRIMARY KEY NOT NULL,
                sku TEXT NOT NULL REFERENCES stock(sku),
                quantity INTEGER NOT NULL CHECK (quantity > 0)
            );
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO stock (sku, available) VALUES (?, ?)",
            ("BOOK-PY", 3),
        )
        connection.commit()
```

### 5.1. Vì sao không đọc tồn kho rồi ghi giá trị mới?

Cách sau có nguy cơ sai khi nhiều giao dịch đọc cùng một số lượng:

```python
# Mẫu cần tránh nếu không có chiến lược khóa hoặc kiểm tra phiên bản.
current = load_available(sku)
if current >= quantity:
    save_available(sku, current - quantity)
```

Hai bên có thể cùng thấy đủ hàng rồi ghi đè kết quả của nhau. Trong adapter minh họa, điều kiện `available >= ?` và phép trừ nằm trong **cùng câu UPDATE**. Số dòng bị cập nhật cho biết có giữ được hàng hay không. Ràng buộc `CHECK` là một lớp bảo vệ bổ sung, không phải lý do bỏ kiểm tra nghiệp vụ.

Ví dụ gộp “không có mã hàng” và “không đủ hàng” thành `False`. Nếu sản phẩm cần hai thông báo khác nhau, phải sửa hợp đồng port và cách phân loại lỗi có chủ ý, thay vì để HTTP adapter tự truy vấn bảng.

### 5.2. Vì sao dùng `BEGIN IMMEDIATE`?

Unit of Work này được thiết kế cho ca sử dụng có ghi. `BEGIN IMMEDIATE` xin quyền bắt đầu giao dịch ghi trước khi đọc khóa chống lặp. SQLite chỉ cho một giao dịch ghi hoạt động tại một thời điểm, nên các lần đặt hàng dùng adapter này được tuần tự hóa ở phần ghi. Yêu cầu sau có thể đọc đơn mà yêu cầu trước vừa commit và trả lại kết quả cũ.

Nếu không lấy được quyền ghi trong thời gian chờ, thao tác có thể thất bại vì cơ sở dữ liệu bị khóa. `timeout=5.0` là thời gian chờ khóa của kết nối, không phải thời hạn tổng cho cả ca sử dụng và cũng không phải bảo đảm luôn thành công.

Đổi lại, phạm vi khóa khá rộng. Không dùng cách này làm mặc định cho mọi truy vấn báo cáo chỉ đọc. Với hệ thống cần nhiều giao dịch ghi đồng thời, cần đánh giá hệ quản trị khác, chiến lược khóa và mức cô lập tương ứng. Một thao tác “kiểm tra chưa tồn tại rồi insert” dưới mức cô lập khác không tự trở thành chống lặp an toàn chỉ vì có cùng mã Python.

### 5.3. Chi tiết quản lý tài nguyên

- `isolation_level=None` ở đây đi cùng các lệnh `BEGIN`, `COMMIT`, `ROLLBACK` tường minh. Không trộn thêm các cơ chế tự bắt đầu giao dịch mà chưa hiểu ảnh hưởng.
- Hai repository nhận **cùng đối tượng connection**. Cùng tên file cơ sở dữ liệu nhưng mở hai kết nối khác nhau vẫn là hai giao dịch khác nhau.
- `__exit__()` không trả `True`, nên không nuốt ngoại lệ.
- Nếu `COMMIT` ném lỗi, hàm ca sử dụng không trả kết quả thành công. Khi giao dịch còn mở, đường thoát sẽ cố rollback và luôn đóng kết nối.
- Ngoại lệ bị bắt trong `__enter__()` chỉ để đóng tài nguyên đã mở rồi được ném lại, không được biến thành “thành công”.
- Sau khi commit, không thực hiện thêm câu lệnh nghiệp vụ trong Unit of Work này. Đây là hợp đồng sử dụng; repository không có cơ chế tự ngăn mọi truy cập sai vòng đời.

`with sqlite3.connect(...)` không đồng nghĩa với tự đóng connection. Phần khởi tạo dùng `closing()` để làm rõ trách nhiệm đóng tài nguyên. Schema và dữ liệu mẫu chỉ dành cho môi trường học tập; thay đổi schema thực tế cần quy trình migration riêng, không chạy tạo bảng mỗi lần xử lý đơn hàng.

## 6. Sản phẩm mẫu: đặt hàng đầu-cuối qua CLI

Sản phẩm hoàn chỉnh gồm các file ở mục 4–5, CLI dưới đây và bộ kiểm thử ở mục 9. Bối cảnh là kho sách có `BOOK-PY` với 3 sản phẩm trong một cơ sở dữ liệu mới; đầu vào là bộ ba `request_id`, `sku`, `quantity`, còn đầu ra là thông báo CLI cùng trạng thái tồn kho và đơn hàng đã lưu.

CLI đóng vai trò adapter đầu vào kiêm điểm lắp ghép nhỏ: nó tạo command và cấp factory Unit of Work cho ca sử dụng, không tự viết lại nghiệp vụ đặt hàng.

File `src/shop/__main__.py`:

```python
import argparse

from shop.adapters.sqlite_adapter import SqliteUnitOfWork
from shop.application.place_order import PlaceOrder, place_order
from shop.domain import OutOfStock, RequestConflict


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("request_id")
    parser.add_argument("sku")
    parser.add_argument("quantity", type=int)
    parser.add_argument("--db", default="demo.db")
    args = parser.parse_args()

    command = PlaceOrder(args.request_id, args.sku, args.quantity)
    try:
        order = place_order(
            command,
            uow_factory=lambda: SqliteUnitOfWork(args.db),
        )
    except (ValueError, OutOfStock, RequestConflict) as error:
        parser.exit(2, f"Không đặt được hàng: {error}\n")
    else:
        print(f"Đã nhận đơn {order.request_id}: {order.sku} x {order.quantity}")


if __name__ == "__main__":
    main()
```

Các file `__init__.py` trong cây thư mục có thể để rỗng. Sau khi chép các đoạn mã vào đúng file, có thể thử trên shell kiểu POSIX:

```bash
PYTHONPATH=src python -c 'from shop.adapters.sqlite_adapter import init_demo_db; init_demo_db("demo.db")'
PYTHONPATH=src python -m shop req-001 BOOK-PY 2 --db demo.db
PYTHONPATH=src python -m shop req-001 BOOK-PY 2 --db demo.db
PYTHONPATH=src python -m shop req-002 BOOK-PY 2 --db demo.db
```

Với một file `demo.db` mới:

1. Lần đầu tạo `req-001`, tồn kho từ 3 còn 1.
2. Lần thứ hai trả về chính đơn đó, tồn kho vẫn là 1.
3. `req-002` yêu cầu 2 nhưng chỉ còn 1, nên thất bại và không có đơn mới.

Đầu ra console tương ứng của ba lệnh đặt hàng:

```text
Đã nhận đơn req-001: BOOK-PY x 2
Đã nhận đơn req-001: BOOK-PY x 2
Không đặt được hàng: BOOK-PY
```

Hai lệnh đầu kết thúc thành công; lệnh cuối thoát với mã 2. Trạng thái cuối là tồn kho 1, một đơn `req-001` có số lượng 2 và không có đơn `req-002`.

Ba quyết định thiết kế cần đối chiếu trong sản phẩm này:

1. **CLI chỉ chuyển đổi dữ liệu:** `argparse` đọc tham số, còn `Order` và `place_order()` giữ quy tắc, nên API hoặc worker có thể tái sử dụng đúng ca sử dụng đó.
2. **Một Unit of Work cho hai repository:** cập nhật có điều kiện và ghi đơn dùng cùng connection; lỗi ghi đơn sau khi trừ kho sẽ rollback cả hai thay đổi, không cần thao tác cộng bù thủ công.
3. **Đối chiếu nội dung trước khi giữ hàng:** yêu cầu lặp cùng khóa và cùng nội dung trả đơn cũ mà không trừ lần hai; cùng khóa nhưng đổi số lượng phải báo `RequestConflict`, không được coi là yêu cầu lặp hợp lệ.

Nhánh biên có thể kiểm tra ngay sau chuỗi trên: gửi `req-001 BOOK-PY 1` phải bị từ chối do xung đột khóa, giữ nguyên tồn kho 1 và đơn cũ số lượng 2. Nếu mô phỏng lỗi `add()` trên cơ sở dữ liệu mới như mục 9, kết quả phải là tồn kho 3 và không có đơn nào. Hai tình huống này dùng trạng thái đầu vào riêng, không cộng dồn kết quả của chúng.

Chạy lại hàm khởi tạo không tự nạp đầy tồn kho vì câu lệnh seed dùng `INSERT OR IGNORE`. Muốn thực hành từ đầu, hãy dùng một đường dẫn cơ sở dữ liệu thử nghiệm mới.

### Khi chuyển sang dịch vụ web

HTTP handler nên làm ít việc:

```text
Đọc và xác thực request
→ kiểm tra quyền của người gọi
→ dựng PlaceOrder
→ gọi place_order với factory đã cấu hình
→ đổi kết quả hoặc lỗi thành HTTP response
```

Không chuyển đối tượng request vào domain. Không trả đối tượng ORM gắn với session đã đóng hoặc để việc serialize response vô tình phát sinh truy vấn mới. Có thể dùng thực thể bất biến hoặc DTO đã chứa đủ dữ liệu cần trả.

Trong ví dụ này, khóa chống lặp chưa có phạm vi người dùng. API nhiều khách hàng cần gắn nó với người dùng hoặc tenant đã xác thực, đồng thời kiểm tra quyền đọc kết quả cũ. Một khóa đoán được không được trở thành cách đọc đơn của người khác.

Mã SQLite ở trên là mã đồng bộ. Không gọi trực tiếp các thao tác chặn này trong event loop của ASGI. Có thể chạy toàn bộ ca sử dụng đồng bộ trong cơ chế thực thi đồng bộ phù hợp của framework, hoặc xây dựng bộ port và adapter bất đồng bộ với `await`. Khi đưa sang luồng khác, hãy tạo và đóng kết nối trong đúng luồng thực hiện công việc, không chỉ chuyển một connection đã mở sang đó.

## 7. Chọn đúng ranh giới giao dịch

### Một ca sử dụng thường là một đơn vị nhất quán

Với ví dụ đặt hàng, ranh giới nên là:

```text
BEGIN
    kiểm tra khóa chống lặp
    trừ tồn kho nếu đủ
    ghi đơn hàng
COMMIT
```

Nếu `add()` tự commit, hoặc mỗi repository có một session riêng, việc ghi đơn thất bại có thể để lại tồn kho đã trừ. Tách lớp đẹp không bù được ranh giới giao dịch sai.

Ngược lại, không nên mặc định bao cả một HTTP request bất kỳ trong một giao dịch dài. Request có thể phải tải tệp lớn, gọi dịch vụ ngoài hoặc chờ tác vụ khác. Hãy giữ phần giữ khóa ngắn, chỉ bao những thay đổi thực sự phải nhất quán cùng nhau.

### Không đợi đến sau response mới biết commit có thành công

Một cơ chế dependency có thể tự đóng session sau handler, nhưng vị trí commit vẫn cần rõ ràng. Nếu response đã được gửi mà commit mới thất bại, khách hàng đã nhận thông báo không đúng. Trong cách thiết kế này, ca sử dụng chỉ trả thành công sau khi `commit()` hoàn tất.

Với response streaming hoặc tác vụ được đẩy chạy sau response, vòng đời đặc biệt cần được thiết kế riêng. Đừng dựa vào giả định rằng session của request sẽ tiếp tục tồn tại cho công việc nền.

### Không giữ giao dịch mở khi gọi mạng

Mẫu dễ gây sự cố:

```text
BEGIN
    cập nhật tồn kho
    gọi email / API vận chuyển / nhà cung cấp thanh toán
    ghi đơn hàng
COMMIT
```

Lời gọi mạng có thể chậm hoặc hết thời gian chờ, trong khi khóa dữ liệu vẫn bị giữ. Tệ hơn, email đã gửi hoặc giao dịch ở nhà cung cấp đã thành công không bị hoàn tác chỉ vì cơ sở dữ liệu nội bộ rollback.

Gửi email sau commit tránh giữ khóa khi gửi, nhưng vẫn còn khoảng hở: tiến trình có thể dừng sau commit và trước khi gửi. Khi cần bảo đảm không mất sự kiện, dùng **transactional outbox**:

1. Ghi đơn và một bản ghi “cần gửi sự kiện” trong cùng giao dịch cơ sở dữ liệu.
2. Một tiến trình khác đọc outbox và gửi thông điệp.
3. Ghi nhận trạng thái gửi theo chiến lược phục hồi đã chọn.
4. Bên nhận xử lý lặp an toàn vì việc gửi lại có thể xảy ra.

Outbox không tự bảo đảm mọi tác động chỉ xảy ra đúng một lần. Nó chuyển vấn đề thành giao nhận có thể thử lại và xử lý chống lặp rõ ràng. Chỉ cần thêm cơ chế này khi yêu cầu tin cậy thực sự cần đến nó.

### Nhiều cơ sở dữ liệu không tự trở thành một giao dịch

Một Unit of Work chứa hai client không khiến chúng có cùng tính nguyên tử. Nếu dữ liệu đơn hàng ở một cơ sở dữ liệu và số dư ở một dịch vụ khác, cần xác định quy trình nhiều bước, trạng thái chờ và hành động bù khi thất bại. Gọi một phương thức `rollback()` cục bộ không hoàn tác được mọi hệ thống từ xa.

## 8. Đồng thời, chống lặp và lỗi hạ tầng

### Ràng buộc cơ sở dữ liệu là phần của thiết kế

Trong ví dụ:

- Khóa chính của `orders.request_id` ngăn lưu hai đơn cùng khóa.
- `CHECK (available >= 0)` chặn tồn kho âm.
- `CHECK (quantity > 0)` bảo vệ số lượng ở lớp lưu trữ.
- Khóa ngoại bảo vệ liên kết đơn với mã hàng.
- Khóa ghi của SQLite và câu cập nhật có điều kiện bảo vệ phần cạnh tranh tồn kho.

Kiểm tra trong Python cho thông báo sớm, dễ hiểu. Ràng buộc lưu trữ bảo vệ dữ liệu khi có nhiều tiến trình, lỗi lập trình hoặc đường ghi khác. Hai tầng phục vụ các mục đích bổ sung cho nhau.

### Chống lặp cần cả khóa lẫn quy tắc đối chiếu

Chỉ lưu `request_id` là chưa đủ. Nếu người gọi gửi lại cùng khóa nhưng đổi số lượng, ứng dụng phải nhận diện xung đột chứ không âm thầm coi là thành công.

Trong hệ thống nhiều người dùng, thiết kế cần nói rõ:

- Khóa có phạm vi theo ai và theo thao tác nào?
- Khóa tồn tại trong bao lâu?
- Đối chiếu những trường nào của nội dung đã chuẩn hóa?
- Lưu và trả lại kết quả nào khi yêu cầu trước đã thành công?
- Làm gì khi yêu cầu trước vẫn đang xử lý hoặc kết quả commit chưa rõ?

Ví dụ chỉ xét những trường của `Order` và giữ khóa theo bản ghi đơn. Đây là hợp đồng đủ cho tình huống học tập, không phải một chính sách chống lặp toàn diện cho mọi API.

### Phân biệt lỗi nghiệp vụ và lỗi hạ tầng

| Loại lỗi | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Dữ liệu đầu vào | Số lượng bằng 0 | Trả thông tin lỗi xác thực |
| Nghiệp vụ | Không đủ hàng | Trả kết quả từ chối theo hợp đồng ứng dụng |
| Xung đột khóa | Cùng khóa, nội dung khác | Yêu cầu dùng khóa phù hợp hoặc xem lại nội dung |
| Hạ tầng tạm thời | Không lấy được khóa, mất kết nối | Ghi nhận lỗi; chỉ thử lại theo chính sách có giới hạn |
| Lỗi lập trình hoặc schema | Sai tên cột, thiếu migration | Báo lỗi vận hành, không giả thành “không tìm thấy” |

Ví dụ CLI chỉ chuyển các lỗi dự kiến thành thông báo ngắn; lỗi SQL không được đổi bừa thành `OutOfStock`. Ở dịch vụ sản xuất, adapter hoặc tầng xử lý lỗi có thể dịch những lỗi lưu trữ đã biết sang lỗi application phù hợp. Phải phân loại theo nguyên nhân hoặc ràng buộc cụ thể, không bắt mọi `Exception` rồi trả `False`.

Nếu thử lại một giao dịch, hãy thử lại **toàn bộ ca sử dụng trong Unit of Work mới**, với số lần giới hạn và khoảng chờ phù hợp. Không tiếp tục dùng một session đang ở trạng thái lỗi, không chỉ chạy lại câu insert cuối cùng. Trường hợp mất kết nối lúc commit có thể khiến phía gọi không biết kết quả đã được chấp nhận hay chưa; khóa chống lặp giúp tra lại hoặc gửi lại an toàn theo hợp đồng đã thiết kế.

## 9. Kiểm thử đúng ranh giới, không chỉ kiểm tra lời gọi

Có ba lớp kiểm thử hữu ích:

1. **Kiểm thử domain:** điều kiện số lượng và các quy tắc chuyển trạng thái.
2. **Kiểm thử ca sử dụng:** thứ tự quyết định, chống lặp, xử lý lỗi nghiệp vụ bằng port thay thế.
3. **Kiểm thử tích hợp adapter:** SQL, mapping, ràng buộc, commit, rollback và hành vi cạnh tranh trên cơ sở dữ liệu thật.

Fake repository có thể giúp kiểm thử nhanh, nhưng fake lưu trực tiếp vào một `dict` mà không hỗ trợ rollback sẽ không phản ánh hợp đồng Unit of Work. Nếu cần fake có giao dịch, dùng bản sao trạng thái làm việc và chỉ công bố khi commit, hoặc giữ bài kiểm thử giao dịch ở tầng tích hợp.

File `tests/test_place_order.py` dưới đây dùng cơ sở dữ liệu SQLite tạm và `unittest`:

```python
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from shop.adapters.sqlite_adapter import (
    SqliteOrderRepository,
    SqliteUnitOfWork,
    init_demo_db,
)
from shop.application.place_order import PlaceOrder, place_order
from shop.domain import OutOfStock, RequestConflict


class PlaceOrderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = str(Path(self.directory.name) / "test.db")
        init_demo_db(self.database)

    def uow(self) -> SqliteUnitOfWork:
        return SqliteUnitOfWork(self.database)

    def snapshot(self) -> tuple[int, int]:
        with closing(sqlite3.connect(self.database)) as connection:
            available = connection.execute(
                "SELECT available FROM stock WHERE sku = ?",
                ("BOOK-PY",),
            ).fetchone()[0]
            count = connection.execute(
                "SELECT COUNT(*) FROM orders"
            ).fetchone()[0]
        return available, count

    def test_success_commits_both_changes(self) -> None:
        order = place_order(PlaceOrder("r1", "BOOK-PY", 2), self.uow)
        self.assertEqual(order.request_id, "r1")
        self.assertEqual(self.snapshot(), (1, 1))

    def test_repeated_request_does_not_reserve_twice(self) -> None:
        command = PlaceOrder("r1", "BOOK-PY", 2)
        first = place_order(command, self.uow)
        second = place_order(command, self.uow)
        self.assertEqual(first, second)
        self.assertEqual(self.snapshot(), (1, 1))

    def test_same_key_with_different_content_is_rejected(self) -> None:
        place_order(PlaceOrder("r1", "BOOK-PY", 1), self.uow)
        with self.assertRaises(RequestConflict):
            place_order(PlaceOrder("r1", "BOOK-PY", 2), self.uow)
        self.assertEqual(self.snapshot(), (2, 1))

    def test_out_of_stock_leaves_no_order(self) -> None:
        with self.assertRaises(OutOfStock):
            place_order(PlaceOrder("r1", "BOOK-PY", 4), self.uow)
        self.assertEqual(self.snapshot(), (3, 0))

    def test_failure_after_reserving_rolls_back_stock(self) -> None:
        with patch.object(
            SqliteOrderRepository,
            "add",
            side_effect=RuntimeError("simulated insert failure"),
        ):
            with self.assertRaises(RuntimeError):
                place_order(PlaceOrder("r1", "BOOK-PY", 2), self.uow)
        self.assertEqual(self.snapshot(), (3, 0))


if __name__ == "__main__":
    unittest.main()
```

Chạy bộ kiểm thử từ thư mục dự án:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Bài kiểm thử cuối quan trọng hơn một assertion kiểu `commit.assert_called_once()`: nó cố tình làm lỗi sau khi tồn kho đã được cập nhật, rồi đọc lại bằng kết nối khác để xác nhận dữ liệu thực sự được hoàn tác.

Các bài này chưa chứng minh đầy đủ hành vi đồng thời. Cần bổ sung thử nghiệm với hai kết nối hoặc hai tiến trình cùng giữ hàng, có điểm đồng bộ rõ ràng, và kiểm tra tổng số hàng không bị vượt quá. Nếu sản xuất dùng PostgreSQL, hãy chạy bộ kiểm thử hợp đồng trên PostgreSQL; một fake hoặc SQLite không thay thế được kiểm chứng khóa và mức cô lập của hệ quản trị đó.

Tránh dùng hai kết nối SQLite `:memory:` độc lập rồi mong chúng nhìn thấy cùng dữ liệu. Ví dụ dùng một file tạm để mỗi Unit of Work có kết nối riêng nhưng cùng nhìn vào một cơ sở dữ liệu thử nghiệm.

## Lỗi thường gặp và cách sửa

### Repository tự commit

**Biểu hiện:** phương thức thêm đơn tự kết thúc giao dịch ngay bên trong repository:

```python
# Không phù hợp khi phải phối hợp nhiều repository trong một giao dịch.
def add(self, order):
    self.session.add(order)
    self.session.commit()
```

**Nguyên nhân / hệ quả:** khi repository này commit trước, repository tiếp theo không thể khiến toàn bộ ca sử dụng rollback.

**Cách sửa:** bỏ `commit()` khỏi repository, cho các repository dùng chung session rồi chỉ commit tại điểm thành công của ca sử dụng thông qua Unit of Work. Với ORM, `flush()` có thể cần để đồng bộ thay đổi hoặc nhận khóa do cơ sở dữ liệu sinh, nhưng `flush()` và `commit()` là hai trách nhiệm khác nhau. Flush không mặc định chấp nhận toàn bộ giao dịch.

### Một session toàn cục cho mọi request

**Biểu hiện:** HTTP handler và worker giữ một session toàn cục, gây lỗi trạng thái hoặc để request này tác động giao dịch của request khác.

**Nguyên nhân / hệ quả:** session thường có trạng thái giao dịch, identity map hoặc tài nguyên gắn với kết nối. Dùng chung cho nhiều yêu cầu đồng thời có thể làm lẫn dữ liệu và vòng đời.

**Cách sửa:** tạo session hoặc Unit of Work riêng cho mỗi lần gọi ca sử dụng và đóng trong cùng phạm vi. Connection pool có thể dùng chung theo cách thư viện hỗ trợ; session hoặc Unit of Work cho một ca sử dụng thì cần phạm vi riêng.

### HTTP handler chứa toàn bộ nghiệp vụ

**Biểu hiện:** route vừa kiểm tra quyền, vừa trừ kho, ghi đơn và quyết định commit; CLI có một bản sao logic riêng.

**Nguyên nhân / hệ quả:** nghiệp vụ bị gắn với giao diện HTTP. Nếu CLI và worker cần cùng chức năng, chúng sẽ sao chép handler hoặc giả lập HTTP request, rồi dễ lệch quy tắc giữa các kênh.

**Cách sửa:** tách ca sử dụng nhận command và factory Unit of Work; ba adapter gọi cùng một hàm và giữ cùng quy tắc giao dịch. Handler chỉ đổi request và response, như CLI trong sản phẩm mẫu.

### Repository trả `Query` hoặc đối tượng ORM có thể tải lười

**Biểu hiện:** serialize response sau khi đóng Unit of Work mới báo lỗi tải quan hệ hoặc phát sinh thêm truy vấn ngoài dự kiến.

**Nguyên nhân / hệ quả:** repository để đối tượng tải lười đi qua ranh giới; ca sử dụng có thể vô tình phụ thuộc vào ORM và vòng đời session.

**Cách sửa:** chọn rõ một trong các hợp đồng: trả domain đã được nạp đủ, DTO, hoặc chấp nhận ORM là phụ thuộc có chủ ý. Với hợp đồng độc lập ORM của bài này, hãy nạp đủ dữ liệu và ánh xạ trước khi đóng session. Đừng gọi là ranh giới độc lập trong khi chi tiết ORM vẫn đi xuyên qua mọi tầng.

### Trừu tượng hóa quá rộng từ ngày đầu

**Biểu hiện:** ca sử dụng phải lấy connection từ `GenericRepository[T]` để tự viết SQL giữ hàng vì `save()` không diễn đạt được yêu cầu.

**Nguyên nhân / hệ quả:** một `GenericRepository[T]` chỉ có `save()` không nói rõ việc giữ hàng có an toàn trước cạnh tranh hay không. Một adapter “đổi được mọi cơ sở dữ liệu” thường che giấu sự khác biệt về giao dịch, khóa và truy vấn.

**Cách sửa:** thiết kế port quanh nhu cầu thật, chẳng hạn `reserve(sku, quantity) -> bool` với hợp đồng cập nhật nguyên tử, rồi chứng minh từng triển khai đáp ứng hợp đồng. Không để application phải truy cập connection để bù cho port quá chung.

### Mở giao dịch lồng nhau mà không có chính sách

**Biểu hiện:** A gọi B; B đã báo thành công và commit, sau đó A lỗi nhưng dữ liệu của B vẫn còn.

**Nguyên nhân / hệ quả:** nếu ca sử dụng A gọi ca sử dụng B và cả hai đều tạo Unit of Work riêng, việc A thất bại không nhất thiết hoàn tác B vì chúng sở hữu hai giao dịch độc lập.

**Cách sửa:** để một ca sử dụng ngoài cùng sở hữu giao dịch rồi gọi các hàm nghiệp vụ nhỏ hơn trong cùng phạm vi, hoặc thiết kế rõ B là một bước độc lập. Savepoint hỗ trợ hoàn tác một phần trong một giao dịch, nhưng không tự giải quyết mọi quy trình nhiều bước.

## Bài thực hành

Các bài dưới đây độc lập; mỗi bài cần dữ liệu riêng và không kế thừa thay đổi từ bài trước.

### Bài 1. Xác định nơi đặt trách nhiệm

Một ứng dụng có năm công việc: đọc `quantity` từ CLI; từ chối số lượng không dương cho mọi kênh; điều phối giữ hàng và ghi đơn; chạy câu SQL có điều kiện; lựa chọn đường dẫn SQLite và cấp factory Unit of Work. Hãy tạo bảng năm dòng, gán mỗi công việc cho `entrypoint`, `domain`, `application`, `adapter` hoặc composition root; thêm một cột nêu phụ thuộc được phép. Đầu ra phải chỉ ra nơi duy nhất trong ca sử dụng quyết định commit, không đưa SQL vào domain.

### Bài 2. Kiểm chứng dữ liệu biên và xung đột

Khởi tạo một cơ sở dữ liệu mới có `BOOK-PY` bằng 3, không có `UNKNOWN`. Chạy tuần tự bốn lệnh: `("r-ok", "BOOK-PY", 1)`, `("r-zero", "BOOK-PY", 0)`, `("r-missing", "UNKNOWN", 1)`, `("r-ok", "BOOK-PY", 2)` qua `PlaceOrder` và `place_order()`. Viết bảng loại kết quả hoặc ngoại lệ và snapshot `(tồn kho BOOK-PY, số đơn)` sau từng lệnh; thêm assertion cho từng snapshot bằng một kết nối đọc mới. Giữ nguyên hợp đồng của bài: mã hàng không tồn tại và thiếu hàng cùng ánh xạ thành `OutOfStock`.

### Bài 3. Thêm giới hạn đơn hàng mà không phá tính nguyên tử

Dùng lại đúng tình huống đặt hàng trong bài. Trong một cơ sở dữ liệu mới, `BOOK-PY` có 3 sản phẩm. Bổ sung quy tắc: một đơn chỉ được yêu cầu tối đa 2 sản phẩm.

Yêu cầu:

1. Đặt `r-a`, số lượng 2: thành công.
2. Gửi lại `r-a`, số lượng 2: trả lại đơn cũ, không trừ thêm hàng.
3. Đặt `r-b`, số lượng 3: bị từ chối vì vượt giới hạn mỗi đơn, trước khi mở giao dịch.
4. Đặt `r-c`, số lượng 2: bị từ chối vì không đủ hàng.
5. Mô phỏng lỗi ghi đơn sau bước giữ hàng trong một cơ sở dữ liệu mới: tồn kho vẫn là 3 và không có đơn nào.

Hãy quyết định quy tắc giới hạn nên nằm trong domain hay application, bổ sung loại lỗi rõ nghĩa nếu cần, rồi viết các bài kiểm thử. Không thêm `commit()` vào repository để “sửa” bài kiểm thử thất bại.

### Bài 4. Thiết kế outbox và đường phục hồi

Một ứng dụng mới có `BOOK-PY` bằng 3. Yêu cầu `r-notify` mua 2 sản phẩm; sau khi commit phải có sự kiện `OrderPlaced` để worker gửi thông báo. Không gọi mạng trong giao dịch đặt hàng. Giả sử worker có thể dừng ngay sau khi bên nhận xử lý sự kiện nhưng trước khi đánh dấu gửi thành công. Hãy đề xuất trường dữ liệu tối thiểu của outbox, vị trí ghi bản ghi này, các bước của worker và khóa chống lặp ở bên nhận. Đầu ra gồm bảng trạng thái cho hai điểm dừng: trước commit đặt hàng và sau khi gửi nhưng trước khi đánh dấu; kèm tiêu chí kiểm thử bảo đảm không mất sự kiện và không tạo hai tác động nghiệp vụ cho cùng sự kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Công việc | Nơi đặt | Phụ thuộc được phép |
|---|---|---|
| Đọc số lượng CLI | Entrypoint / CLI adapter | `argparse`, command, ca sử dụng |
| Bảo vệ số lượng dương | Domain | Kiểu dữ liệu và lỗi nghiệp vụ, không SQL/HTTP |
| Giữ hàng rồi ghi đơn | Application | Port repository và Unit of Work, mô hình domain |
| Cập nhật tồn kho có điều kiện | SQLite adapter | `sqlite3`, connection của Unit of Work |
| Chọn database và cấp factory | Composition root | Cấu hình, application và triển khai adapter cụ thể |

Ca sử dụng gọi `uow.commit()` sau khi cả giữ hàng và ghi đơn thành công; Unit of Work thực thi thao tác đó. CLI mẫu có thể chứa composition root nhỏ, nhưng hai trách nhiệm vẫn khác nhau. Cách chia này giữ quy tắc dùng chung cho các kênh và giới hạn chi tiết công nghệ ở biên.

**Bài 2.**

| Lệnh | Kết quả | Snapshot sau lệnh |
|---|---|---|
| `r-ok / BOOK-PY / 1` | Trả `Order` | `(2, 1)` |
| `r-zero / BOOK-PY / 0` | `ValueError` khi dựng `Order` | `(2, 1)` |
| `r-missing / UNKNOWN / 1` | `OutOfStock` do UPDATE không khớp dòng | `(2, 1)` |
| `r-ok / BOOK-PY / 2` | `RequestConflict` do nội dung khác đơn cũ | `(2, 1)` |

Dùng `assertRaises` cho ba lỗi và `assertEqual(snapshot(), (2, 1))` sau từng lần gọi, với helper snapshot tương tự mục 9. Số lượng 0 bị chặn trước khi tạo Unit of Work; hai lỗi còn lại thoát mà không commit. Đọc lại bằng kết nối khác giúp kiểm tra trạng thái đã lưu chứ không chỉ trạng thái trong đối tượng Python.

**Bài 3.**

Với quy tắc cố định cho mọi đơn, kiểm tra trong lúc dựng `Order` giúp cả CLI và API cùng chịu một điều kiện. Nếu giới hạn phụ thuộc vào chính sách theo khách hàng, cần mô hình hóa đầu vào hoặc dịch vụ chính sách ở application thay vì ghi cứng một con số vào HTTP route.

Với giả định cố định của đề, thêm điều kiện sau kiểm tra số lượng nguyên dương trong `Order.__post_init__()`:

```python
if self.quantity > 2:
    raise ValueError("quantity must not exceed 2")
```

Viết assertion cho `r-b` nhận `ValueError` và factory Unit of Work chưa được gọi, vì việc dựng `Order` xảy ra trước câu `with`. Với `r-c`, kiểm tra `OutOfStock`; với lỗi ghi đơn, dùng `patch.object(SqliteOrderRepository, "add", side_effect=RuntimeError("simulated insert failure"))` như mục 9 và đọc lại trạng thái lưu trữ sau khi ngoại lệ thoát ra.

Sau bốn yêu cầu đầu, chỉ có `r-a` được lưu, tồn kho còn 1. Tình huống lỗi ghi đơn là ca độc lập trên cơ sở dữ liệu mới, không cộng dồn với chuỗi bốn yêu cầu trước. Nó phải giữ trạng thái `(3 sản phẩm, 0 đơn)`.

**Bài 4.** Outbox có thể gồm `event_id` duy nhất, `event_type`, `order_id`, `payload`, `created_at`, `sent_at` cho phép rỗng và `attempts`. Ghi đơn, trừ kho và thêm sự kiện có cùng `event_id` ổn định trong một giao dịch; yêu cầu lặp phải trả đơn cũ mà không tạo thêm sự kiện. Worker đọc sự kiện chưa gửi, gửi ngoài giao dịch đặt hàng rồi đánh dấu thành công trong giao dịch ngắn riêng. Khi cần nhiều worker, phải bổ sung cơ chế nhận quyền xử lý có thời hạn, không chỉ đọc đồng thời cùng hàng rồi đánh dấu.

| Điểm dừng | Dữ liệu bền vững | Phục hồi |
|---|---|---|
| Trước commit đặt hàng | Nếu giao dịch chưa được commit: kho vẫn 3, không có đơn và không có sự kiện | Gửi lại cùng `r-notify`; lần thành công tạo đúng một đơn và một sự kiện |
| Sau khi bên nhận xử lý, trước đánh dấu gửi | Kho 1, có một đơn; sự kiện vẫn chưa được đánh dấu đã gửi | Worker gửi lại cùng `event_id`; bên nhận nhận ra lặp rồi worker đánh dấu thành công |

Bên nhận dùng `event_id` làm khóa duy nhất trong bảng sự kiện đã xử lý; việc ghi nhận khóa và tạo tác động nghiệp vụ phải nguyên tử trong cùng kho dữ liệu của bên nhận. Kiểm thử điểm dừng thứ nhất xác nhận không có đơn thiếu sự kiện; kiểm thử điểm dừng thứ hai xác nhận có thể giao nhận hai lần nhưng chỉ một tác động. Nếu tác động cuối là API bên ngoài, cần khóa chống lặp do API đó hỗ trợ hoặc cơ chế đối soát riêng; một bản ghi cục bộ không tự bảo đảm email hay tác động từ xa chỉ xảy ra một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một SQL repository là adapter nhưng adapter gửi email không phải repository của đơn hàng?
2. Hai repository mở hai connection đến cùng file SQLite có tự nằm trong cùng giao dịch không? Vì sao?
3. `flush()` khác `commit()` ở trách nhiệm nào khi dùng ORM?
4. Vì sao nhánh trả về đơn cũ có thể thoát Unit of Work mà không gọi `commit()` trong ví dụ này?
5. Khi mất kết nối lúc commit, vì sao không nên chỉ thử lại lệnh insert cuối bằng session cũ?
6. Transactional outbox giải quyết khoảng hở nào và vì sao vẫn cần xử lý lặp ở bên nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Repository diễn đạt truy cập tập đối tượng nghiệp vụ, còn adapter là khái niệm rộng hơn cho nối công nghệ. SQL repository hiện thực port lưu đơn; gửi email là một tác động ngoài lưu trữ đơn và có hợp đồng lỗi riêng.
2. Không. Giao dịch thuộc connection hoặc session đang quản lý nó, không thuộc tên đường dẫn file. Muốn hai thay đổi cùng rollback trong ví dụ, các repository phải nhận chung connection từ Unit of Work.
3. Flush đẩy thay đổi đang chờ xuống cơ sở dữ liệu trong giao dịch hiện tại, có thể lấy khóa sinh tự động; commit chấp nhận giao dịch đó. Thông thường vẫn có thể rollback thay đổi đã flush nếu giao dịch chưa commit, nên repository không được dùng commit thay cho flush.
4. Nhánh này chỉ đọc và đối chiếu, không có thay đổi mới cần chấp nhận. Chính sách mặc định rollback kết thúc giao dịch còn mở và đóng tài nguyên mà không thay đổi đơn đã commit ở lần gọi trước.
5. Kết quả commit có thể chưa rõ, còn session cũ có thể không còn dùng được. Thử lại toàn bộ ca sử dụng bằng Unit of Work mới với cùng khóa chống lặp cho phép tra đơn đã có hoặc thực hiện lại một cách nhất quán; số lần thử vẫn phải có giới hạn.
6. Outbox ghi cả dữ liệu nghiệp vụ và ý định gửi trong cùng giao dịch, tránh mất ý định gửi khi tiến trình dừng sau commit. Worker vẫn có thể gửi lại khi dừng trước lúc đánh dấu, nên bên nhận cần chống lặp để một sự kiện không gây nhiều tác động nghiệp vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Domain và application không import HTTP request, `sqlite3` hay lớp session ORM của adapter.
- [ ] CLI, HTTP và worker gọi cùng ca sử dụng thay vì sao chép quy tắc đặt hàng.
- [ ] Port mô tả rõ `reserve()` phải trừ hàng an toàn trước cạnh tranh và không tự commit.
- [ ] Hai repository của một lần đặt hàng dùng đúng cùng connection hoặc session của Unit of Work.
- [ ] Ca sử dụng chỉ báo thành công sau commit; thoát khi chưa commit thực sự rollback và đóng kết nối.
- [ ] Kiểm thử lỗi sau giữ hàng đọc lại bằng kết nối khác và xác nhận tồn kho cùng số đơn không đổi.
- [ ] Kiểm thử cùng khóa cùng nội dung không trừ kho hai lần; cùng khóa khác nội dung bị từ chối.
- [ ] Số lượng không dương, mã hàng không có và thiếu hàng có kết quả lỗi đúng hợp đồng, không bị đổi thành thành công.
- [ ] Cơ sở dữ liệu có khóa duy nhất, khóa ngoại và ràng buộc số lượng; hành vi cạnh tranh được kiểm chứng trên hệ quản trị triển khai.
- [ ] Không giữ giao dịch đặt hàng khi gọi mạng; nếu dùng outbox, có đường phục hồi và khóa chống lặp ở bên nhận.
- [ ] API nhiều người dùng giới hạn khóa chống lặp theo người dùng hoặc tenant và kiểm tra quyền trước khi trả đơn cũ.
- [ ] Kết nối được tạo, sử dụng và đóng đúng phạm vi thực thi; mã đồng bộ không chặn trực tiếp event loop ASGI.

## Kết luận

Một cấu trúc ứng dụng tốt làm rõ ai quyết định và ai thực thi:

- Domain giữ quy tắc, application điều phối ca sử dụng.
- Repository diễn đạt thao tác dữ liệu; adapter hiện thực bằng công nghệ cụ thể.
- Unit of Work phối hợp các repository trong cùng giao dịch và quản lý vòng đời tài nguyên.
- Ca sử dụng commit tường minh; mặc định chưa commit thì rollback.
- Khóa, ràng buộc, chống lặp và kiểm thử tích hợp bảo vệ tính đúng khi có lỗi hoặc nhiều người dùng.
- Tác động ngoài cơ sở dữ liệu cần chiến lược riêng, không thể hoàn tác bằng một lệnh rollback cục bộ.

Khi các ranh giới này rõ ràng, ứng dụng Python có thể phát triển từ CLI sang dịch vụ WSGI hoặc ASGI, bổ sung cơ sở dữ liệu và worker nền mà vẫn giữ được một nơi nhất quán cho nghiệp vụ và giao dịch.

## Tài liệu tham khảo

- [Python: sqlite3 — DB-API 2.0 interface for SQLite databases](https://docs.python.org/3/library/sqlite3.html). Tra cứu quản lý giao dịch, tham số kết nối và hành vi context manager để phân biệt commit/rollback với đóng connection.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html). Tra cứu `BEGIN DEFERRED`, `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK` và giới hạn giao dịch ghi đồng thời của SQLite.
- [SQLAlchemy: Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html). Tra cứu vòng đời session, flush, commit và phạm vi giao dịch khi chuyển hợp đồng Unit of Work sang ORM.
