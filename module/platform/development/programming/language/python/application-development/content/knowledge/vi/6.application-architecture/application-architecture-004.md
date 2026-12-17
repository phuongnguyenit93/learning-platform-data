# Định nghĩa interface bằng protocol hoặc lớp cơ sở theo nhu cầu thay thế

> **Trọng tâm bài học:** Thiết kế hợp đồng nhỏ theo điều bên sử dụng cần, rồi chọn `Protocol` cho tương thích cấu trúc hoặc `ABC` cho một họ kế thừa có chủ đích. **Nguyên tắc cốt lõi:** Hai triển khai chỉ thay thế an toàn khi giữ cả chữ ký lẫn quy ước hành vi, không phải chỉ có phương thức cùng tên.

## Mục tiêu học tập

- Phân biệt tương thích cấu trúc của `Protocol` với quan hệ kế thừa của `ABC`.
- Thiết kế một hợp đồng đọc sản phẩm có quy ước rõ về kết quả rỗng, lỗi và vòng đời tài nguyên.
- Lắp ráp bộ đọc trong bộ nhớ hoặc SQLite vào cùng dịch vụ mà không sửa nghiệp vụ.
- Kiểm chứng khả năng thay thế bằng kiểm tra kiểu, kiểm thử nghiệp vụ và kiểm thử hợp đồng.
- Nhận diện và sửa các sai lệch về chữ ký, đồng bộ/bất đồng bộ và hành vi ngoại lệ.

Trong ứng dụng Python, interface là hợp đồng mà một phần mã trông đợi ở phần mã khác. Hợp đồng có thể nói rằng một đối tượng đọc được sản phẩm theo mã, gửi được thông báo hoặc tạo được báo cáo. Nó không nhất thiết là một lớp mang hậu tố `Interface`.

Một ứng dụng dòng lệnh có thể đọc sản phẩm từ dữ liệu trong bộ nhớ khi kiểm thử và từ cơ sở dữ liệu khi chạy thật. Cùng nghiệp vụ đó có thể được gọi từ API web hoặc tác vụ nền. Nếu nghiệp vụ chỉ cần “đọc sản phẩm theo mã”, nó không nên phải biết cách mở kết nối SQLite, truy vấn ORM hay chuyển lỗi thành HTTP 503.

Python cung cấp hai công cụ quan trọng để diễn đạt ranh giới này:

- `typing.Protocol`: mô tả năng lực cần có, cho phép những lớp không cùng cây kế thừa vẫn tương thích về kiểu.
- `abc.ABC` và `abc.abstractmethod`: tạo lớp cơ sở trừu tượng, yêu cầu các lớp con cụ thể hoàn thiện những thành phần còn thiếu và có thể cung cấp sẵn một phần cách triển khai.

Chọn công cụ theo nhu cầu thay thế, không theo thói quen “mỗi lớp cụ thể phải có một interface”. Các ví dụ dưới đây dùng cú pháp Python 3.10 trở lên và thư viện chuẩn, trừ lệnh kiểm tra kiểu được ghi riêng.

## 1. Bắt đầu từ thứ cần thay thế

Giả sử dịch vụ tính báo giá phụ thuộc trực tiếp vào một lớp truy cập SQLite:

```python
class QuoteService:
    def __init__(self, products: SQLiteProductReader) -> None:
        self._products = products
```

Điều đáng hỏi không phải là “có nên dùng OOP không”, mà là:

1. Dịch vụ này thật sự gọi những thao tác nào?
2. Cần thay bộ đọc SQLite bằng cái gì, và trong tình huống nào?
3. Những hành vi nào phải giữ nguyên sau khi thay?

Nếu dịch vụ chỉ gọi `get(sku)`, interface của nó có thể chỉ gồm phương thức đó. Không cần đưa cả `connect()`, `execute_sql()`, `commit()` và `close()` vào hợp đồng chỉ vì lớp SQLite đang có các phương thức ấy.

Một ranh giới hợp lý có thể được nhìn như sau:

```mermaid
flowchart TD
    CLI["CLI"] --> S["Dịch vụ báo giá"]
    HTTP["HTTP endpoint"] --> S
    JOB["Tác vụ nền"] --> S
    S -->|"phụ thuộc hợp đồng"| P["ProductReader"]
    M["Bộ đọc trong bộ nhớ"] -.->|"đáp ứng"| P
    DB["Bộ đọc SQLite"] -.->|"đáp ứng"| P
    B["Điểm lắp ráp ứng dụng"] -->|"tạo và truyền adapter"| S
    B --> M
    B --> DB
```

Mũi tên “phụ thuộc hợp đồng” thể hiện phụ thuộc vào một năng lực, không phải yêu cầu mọi đối tượng phải kế thừa một lớp chung. Bộ phận lắp ráp ứng dụng sẽ chọn triển khai cụ thể và truyền nó vào dịch vụ.

### Hợp đồng không chỉ là chữ ký

Với `get(sku: str) -> Product | None`, vẫn còn nhiều câu hỏi:

| Khía cạnh | Quy ước cần thống nhất |
| --- | --- |
| Định danh | `sku` được so sánh chính xác, phân biệt chữ hoa và chữ thường hay được chuẩn hóa? |
| Không tìm thấy | Trả `None` hay phát sinh ngoại lệ? |
| Lỗi hạ tầng | Có phân biệt mất kết nối với không tồn tại sản phẩm không? |
| Tác dụng phụ | Đọc dữ liệu có làm thay đổi trạng thái sản phẩm không? |
| Quyền sở hữu | Ai quản lý kết nối, transaction và thời điểm đóng tài nguyên? |
| Độ mới dữ liệu | Kết quả có thể đến từ cache không; có bảo đảm đọc thấy thay đổi vừa ghi không? |

Type hint chủ yếu mô tả hình dạng dữ liệu và cách gọi. Phần còn lại cần được diễn đạt bằng tài liệu, thiết kế và kiểm thử hành vi. Hai lớp có cùng tên phương thức nhưng hiểu khác nhau về “không tìm thấy” chưa phải là hai triển khai thay thế an toàn.

## 2. Protocol: tương thích theo cấu trúc

`Protocol` cho phép mô tả những thành viên mà bên sử dụng cần. Một lớp cụ thể không phải kế thừa protocol để được trình kiểm tra kiểu chấp nhận, miễn là nó có cấu trúc tương thích.

```python
from typing import Protocol


class MessageSender(Protocol):
    def send(self, recipient: str, message: str) -> None:
        ...


class ConsoleSender:
    def send(self, recipient: str, message: str) -> None:
        print(f"{recipient}: {message}")


def announce(sender: MessageSender) -> None:
    sender.send("operations", "Ứng dụng đã khởi động")


announce(ConsoleSender())
```

`ConsoleSender` không viết `class ConsoleSender(MessageSender)`. Điều quan trọng là nó cung cấp `send()` với cách gọi và kiểu tương thích. Đây là **structural subtyping**, tức quan hệ kiểu được xác định theo cấu trúc.

Dấu `...` trong protocol thể hiện rằng ở đây chỉ khai báo hợp đồng, không cung cấp hành vi gửi tin. Việc chạy `announce()` vẫn dùng cơ chế gọi phương thức bình thường của Python. Không có đối tượng trung gian tự động chuyển đổi một lớp không tương thích thành lớp tương thích.

### Protocol hữu ích ở đâu?

- Một dịch vụ cần dùng nhiều adapter đến từ các thư viện không cùng cây kế thừa.
- Cần đưa fake vào kiểm thử mà không buộc fake kế thừa lớp truy cập mạng hoặc cơ sở dữ liệu.
- Muốn mô tả phần nhỏ của một thư viện bên ngoài mà ứng dụng thật sự dùng.
- Muốn tách hợp đồng của nghiệp vụ khỏi cơ chế lưu trữ, giao vận hoặc framework web.

Protocol phát huy tác dụng cùng trình kiểm tra kiểu tĩnh. Chỉ thêm type hint mà không chạy kiểm tra kiểu trong quá trình phát triển hoặc CI thì nhiều lỗi chữ ký vẫn chỉ xuất hiện lúc chạy.

### Không phải cứ có phương thức cùng tên là tương thích

Với hợp đồng:

```python
class BlobStore(Protocol):
    def save(self, payload: bytes) -> str:
        ...
```

Các thay đổi sau làm mất khả năng thay thế:

- Triển khai chỉ chấp nhận `str` thay vì `bytes`.
- Triển khai trả `str | None` dù bên gọi luôn cần `str`.
- Triển khai thêm tham số bắt buộc `bucket` mà bên gọi không biết.
- Triển khai đổi tham số thành `data`, trong khi bên gọi được phép dùng `save(payload=...)`.

Tên tham số có thể là một phần của hợp đồng vì Python cho phép gọi bằng từ khóa. Nếu cố ý chỉ cho gọi theo vị trí, có thể thiết kế chữ ký với dấu `/`, chẳng hạn `save(self, payload: bytes, /) -> str`. Không nên thêm dấu này một cách máy móc nếu API đã hứa hỗ trợ đối số từ khóa.

Nguyên tắc chung là triển khai không được buộc bên gọi đáp ứng điều kiện đầu vào chặt hơn, và không được trả kết quả yếu hơn điều mà hợp đồng đã hứa.

## 3. Sản phẩm mẫu: đọc sản phẩm và tính báo giá

Ví dụ này có hai triển khai đọc sản phẩm nhưng chỉ một dịch vụ báo giá. Chọn số nguyên cho giá VND để ví dụ không bị lẫn với bài toán làm tròn số thực. Đây là quy ước của mô hình minh họa, không phải mô hình tiền tệ dùng chung cho mọi hệ thống.

Kịch bản đầu-cuối là nhận yêu cầu báo giá `BOOK-01`, số lượng `2`, với đơn giá `120_000` VND và trạng thái đang hoạt động. Điểm lắp ráp tạo từng nguồn dữ liệu, truyền vào dịch vụ, in báo giá `240_000` VND rồi đóng kết nối SQLite; mã hoàn chỉnh được ghép trong một tệp theo các bước dưới đây.

Hợp đồng được chốt trước:

- `sku` là mã không rỗng, so sánh chính xác và phân biệt chữ hoa/chữ thường.
- Bộ đọc không sửa sản phẩm và không tự chuẩn hóa mã.
- Không có sản phẩm thì trả `None`, kể cả khi nguồn dữ liệu vẫn hoạt động bình thường.
- Có sản phẩm thì trả đối tượng `Product` độc lập với cấu trúc hàng SQL.
- Không đọc được nguồn dữ liệu thì phát sinh `ProductReadError`, không giả vờ rằng sản phẩm không tồn tại.
- Mỗi sản phẩm có giá nguyên không âm và cờ hoạt động. Dịch vụ quyết định có cho báo giá sản phẩm ngừng hoạt động hay không.

### 3.1. Mô hình, protocol và dịch vụ

Có thể đặt khối mã sau vào `quote_app.py`:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Product:
    sku: str
    price_vnd: int
    active: bool = True

    def __post_init__(self) -> None:
        if not self.sku:
            raise ValueError("Mã sản phẩm không được rỗng")
        if self.price_vnd < 0:
            raise ValueError("Giá sản phẩm không được âm")


@dataclass(frozen=True)
class Quote:
    sku: str
    quantity: int
    total_vnd: int


class ProductReadError(RuntimeError):
    """Nguồn sản phẩm không thể phục vụ thao tác đọc."""


class ProductNotFound(LookupError):
    pass


class ProductInactive(ValueError):
    pass


class ProductReader(Protocol):
    def get(self, sku: str) -> Product | None:
        """Đọc theo mã chính xác; lỗi nguồn dữ liệu: ProductReadError."""
        ...


class QuoteService:
    def __init__(self, products: ProductReader) -> None:
        self._products = products

    def quote(self, sku: str, quantity: int) -> Quote:
        if not sku:
            raise ValueError("Mã sản phẩm không được rỗng")
        if quantity <= 0:
            raise ValueError("Số lượng phải lớn hơn 0")

        product = self._products.get(sku)
        if product is None:
            raise ProductNotFound(sku)
        if not product.active:
            raise ProductInactive(sku)

        return Quote(
            sku=product.sku,
            quantity=quantity,
            total_vnd=product.price_vnd * quantity,
        )
```

`QuoteService` không nhập `sqlite3`, không nhận request HTTP và không biết lớp adapter cụ thể. Nó cũng không bắt mọi ngoại lệ rồi đổi thành `ProductNotFound`, vì làm vậy sẽ xóa mất sự khác nhau giữa lỗi nguồn dữ liệu và một kết quả truy vấn hợp lệ nhưng rỗng.

Các type hint không thay cho kiểm tra đầu vào tại CLI hoặc API. Chẳng hạn, dữ liệu JSON phải được xác thực để `quantity` thực sự là số nguyên hợp lệ trước khi gọi dịch vụ. Ví dụ trên tập trung vào ranh giới phụ thuộc, không cung cấp một bộ xác thực dữ liệu mạng hoàn chỉnh.

### 3.2. Triển khai trong bộ nhớ

Thêm vào cùng tệp:

```python
from collections.abc import Iterable


class InMemoryProductReader:
    def __init__(self, products: Iterable[Product]) -> None:
        self._products = {product.sku: product for product in products}

    def get(self, sku: str) -> Product | None:
        return self._products.get(sku)
```

Triển khai này có thể dùng cho bài thực hành, dữ liệu mẫu hoặc kiểm thử nghiệp vụ. Nó không kế thừa `ProductReader`, nhưng có chữ ký phù hợp. Việc lưu `Product` bất biến giúp bên gọi không vô tình sửa bản ghi bằng cách thay thuộc tính trên kết quả đọc.

Quy tắc tạo dữ liệu mẫu cần bảo đảm mỗi mã sản phẩm là duy nhất. Nếu truyền lặp một mã vào triển khai trên, phần tử sau cùng sẽ ghi đè phần tử trước trong từ điển. Đây là hành vi khởi tạo dữ liệu của ví dụ, không phải một thao tác ghi nằm trong hợp đồng `ProductReader`.

### 3.3. Triển khai SQLite

Vẫn trong tệp đó:

```python
import sqlite3


class SQLiteProductReader:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, sku: str) -> Product | None:
        try:
            cursor = self._connection.execute(
                "SELECT sku, price_vnd, active FROM products WHERE sku = ?",
                (sku,),
            )
            try:
                row = cursor.fetchone()
            finally:
                cursor.close()
        except sqlite3.Error as exc:
            raise ProductReadError("Không đọc được danh mục sản phẩm") from exc

        if row is None:
            return None

        return Product(
            sku=row[0],
            price_vnd=row[1],
            active=bool(row[2]),
        )
```

Adapter có ba trách nhiệm đáng chú ý:

1. Chuyển thao tác của hợp đồng thành truy vấn có tham số.
2. Chuyển hàng SQL thành mô hình ứng dụng.
3. Chuyển lỗi truy cập SQLite thành lỗi mà lớp ứng dụng hiểu, đồng thời giữ nguyên nguyên nhân bằng `raise ... from exc`.

Đoạn chuyển đổi giả định cơ sở dữ liệu tuân thủ schema và dùng kiểu hàng mặc định của `sqlite3`. Nếu hệ thống phải đọc dữ liệu lịch sử không đáng tin cậy, cần thêm xác thực bản ghi và quy ước lỗi dữ liệu không hợp lệ. Không nên âm thầm đổi một bản ghi hỏng thành `None`.

Adapter không đóng kết nối vì đối tượng tạo kết nối mới là bên sở hữu vòng đời của nó. Quyền sở hữu này không được suy ra từ type hint; cần được thống nhất rõ khi lắp ráp ứng dụng.

### 3.4. Lắp ráp hai triển khai

Thêm hàm minh họa sau vào cuối tệp:

```python
def main() -> None:
    memory_reader = InMemoryProductReader(
        [Product(sku="BOOK-01", price_vnd=120_000)]
    )
    memory_service = QuoteService(memory_reader)
    print(memory_service.quote("BOOK-01", 2))

    connection = sqlite3.connect(":memory:")
    try:
        connection.execute(
            """
            CREATE TABLE products (
                sku TEXT PRIMARY KEY COLLATE BINARY NOT NULL,
                price_vnd INTEGER NOT NULL
                    CHECK (typeof(price_vnd) = 'integer' AND price_vnd >= 0),
                active INTEGER NOT NULL
                    CHECK (active IN (0, 1))
            )
            """
        )
        connection.execute(
            "INSERT INTO products (sku, price_vnd, active) VALUES (?, ?, ?)",
            ("BOOK-01", 120_000, 1),
        )
        connection.commit()

        database_reader = SQLiteProductReader(connection)
        database_service = QuoteService(database_reader)
        print(database_service.quote("BOOK-01", 2))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
```

Khi ghép các khối theo thứ tự trên, chạy:

```bash
python quote_app.py
```

Cả hai lần in đều có cùng kết quả nghiệp vụ:

```text
Quote(sku='BOOK-01', quantity=2, total_vnd=240000)
Quote(sku='BOOK-01', quantity=2, total_vnd=240000)
```

`COLLATE BINARY` làm rõ quy ước so sánh mã trong ví dụ SQLite. Nếu chuyển sang cơ sở dữ liệu khác hoặc đổi collation, cần kiểm tra lại hành vi phân biệt hoa/thường thay vì chỉ nhìn chữ ký `get()`.

Phần tạo schema và chèn dữ liệu chỉ phục vụ minh họa tự chứa. Trong ứng dụng phát hành thật, schema thường được quản lý bằng migration; việc chọn cấu hình, tạo kết nối và đóng tài nguyên thuộc lớp khởi tạo ứng dụng.

### 3.5. Phân tích thiết kế và nhánh ngoại lệ

- **Hợp đồng thuộc nhu cầu của dịch vụ:** `QuoteService` chỉ cần `get()`, nên thay bộ đọc không kéo theo API kết nối hoặc transaction. Điều này giữ nguyên nghiệp vụ khi chuyển giữa CLI, API và tác vụ nền.
- **Mô hình trả về độc lập với hạ tầng:** `Product` bất biến và giá nguyên VND giúp dịch vụ tính cùng một kết quả từ hai adapter, không phụ thuộc hàng SQL hoặc session ORM.
- **Lắp ráp quản lý tài nguyên:** Kết nối được tạo và đóng ở `main()`, còn adapter chỉ mượn để đọc. Nhờ vậy vòng đời kết nối không trở thành trách nhiệm ngầm của dịch vụ.
- **Phân biệt kết quả rỗng với lỗi:** `None` là kết quả đọc hợp lệ nhưng không có mã; `ProductReadError` báo nguồn dữ liệu không phục vụ được. Tách hai nhánh giúp điểm vào không báo nhầm 404 khi hạ tầng hỏng.

Các trường hợp biên dưới đây áp dụng cho dịch vụ và được kiểm thử ở mục 7:

| Đầu vào / trạng thái | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| `BOOK-01`, số lượng `0` | `ValueError` trước khi gọi bộ đọc | Không thực hiện I/O cho yêu cầu không hợp lệ |
| `MISSING`, số lượng `1`, nguồn hoạt động | `ProductNotFound` | Adapter trả `None`, không phải lỗi hạ tầng |
| `BOOK-01` có `active=False`, số lượng `1` | `ProductInactive` | Adapter vẫn trả sản phẩm; dịch vụ áp dụng chính sách báo giá |
| Bộ đọc phát sinh `ProductReadError` | Ngoại lệ được truyền tới điểm vào | Không thay lỗi nguồn bằng “không tìm thấy” |

### 3.6. Đặt các thành phần vào kiến trúc ứng dụng

Khi mã lớn hơn một tệp, có thể phân chia theo trách nhiệm:

```text
app/
    domain.py               # Product, Quote, lỗi nghiệp vụ
    ports.py                # ProductReader và lỗi truy cập đã quy ước
    services.py             # QuoteService
    adapters/
        memory_products.py  # InMemoryProductReader
        sqlite_products.py  # SQLiteProductReader
    cli.py                  # Phân tích tham số, gọi dịch vụ, chọn exit code
    bootstrap.py            # Tạo adapter, truyền phụ thuộc, quản lý tài nguyên
```

Đây là sơ đồ tổ chức, không phải yêu cầu tạo từng tệp ngay từ đầu. Với ứng dụng nhỏ, có thể giữ vài thành phần chung một module rồi tách khi cần.

Các điểm vào có cách xử lý khác nhau nhưng không đổi hợp đồng của nghiệp vụ:

- CLI chuyển `ProductNotFound` thành thông báo và mã thoát phù hợp.
- API web có thể chuyển nó thành phản hồi 404 theo thiết kế API.
- Tác vụ nền có thể ghi nhận kết quả thất bại hoặc bỏ qua theo chính sách công việc.
- Lỗi `ProductReadError` được xử lý khác lỗi dữ liệu đầu vào. Có retry hay không còn phụ thuộc loại lỗi, thời hạn và đặc tính an toàn của thao tác, không phải cứ có lỗi là lặp vô hạn.

Không nên đưa `HTTPException`, đối tượng response của framework hoặc session ORM vào `ProductReader` nếu mục tiêu là dùng cùng nghiệp vụ cho cả CLI, web và tác vụ nền.

## 4. ABC: khi muốn một họ triển khai có quan hệ kế thừa rõ ràng

`ABC` phù hợp khi chủ động định nghĩa một lớp cơ sở và yêu cầu các lớp con tham gia vào họ triển khai đó. Khác với protocol, một lớp chỉ vô tình có phương thức trùng tên không tự trở thành lớp con của ABC.

Ví dụ một họ bộ dựng báo cáo văn bản dùng chung cách ghép tiêu đề và nội dung:

```python
from abc import ABC, abstractmethod
from collections.abc import Sequence


class BaseTextRenderer(ABC):
    def render(self, title: str, items: Sequence[str]) -> str:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Tiêu đề không được rỗng")

        body = self.render_items(items)
        return f"{clean_title}\n{body}\n"

    @abstractmethod
    def render_items(self, items: Sequence[str]) -> str:
        ...


class BulletRenderer(BaseTextRenderer):
    def render_items(self, items: Sequence[str]) -> str:
        return "\n".join(f"- {item}" for item in items)


renderer = BulletRenderer()
print(renderer.render("Sản phẩm", ["BOOK-01", "BOOK-02"]))
```

Lớp cơ sở cung cấp một thuật toán có bước thay đổi được: `render()` xử lý tiêu đề và ghép kết quả, còn lớp con hoàn thiện `render_items()`. Đây là một dạng **template method**.

Nếu lớp con chưa cài đặt các phương thức trừu tượng còn thiếu, Python ngăn tạo instance:

```python
class MissingRenderer(BaseTextRenderer):
    pass


# MissingRenderer()
# TypeError: lớp vẫn còn phương thức trừu tượng render_items.
```

Tuy vậy, ABC không phải bộ kiểm tra chữ ký đầy đủ ở runtime. Một lớp con khai báo sai kiểu tham số hoặc sai kiểu trả về vẫn cần trình kiểm tra kiểu và kiểm thử để phát hiện. ABC cũng không tự chứng minh rằng lớp con giữ đúng thuật toán hoặc tác dụng phụ đã cam kết.

### Không dùng kế thừa chỉ để chia sẻ vài dòng tiện ích

Kế thừa tạo quan hệ “là một dạng của” và buộc lớp con chấp nhận thiết kế lớp cha. Nếu điều cần dùng chung chỉ là một hàm định dạng ngày hoặc một phép biến đổi chuỗi, hàm độc lập hoặc đối tượng cộng tác thường đơn giản hơn.

Một ABC chứa quá nhiều trạng thái, kết nối, hook và phương thức “tùy chọn” có thể khiến việc thay thế khó hơn. Lớp con phải hiểu thứ tự gọi các hook và các giả định ẩn của lớp cha, thay vì chỉ đáp ứng một hợp đồng nhỏ.

Không nên dùng phương thức thường xuyên ném `NotImplementedError` để giả vờ rằng mọi lớp con đều hỗ trợ một năng lực. Nếu một loại bộ dựng không thể xuất PDF, hãy tách năng lực xuất PDF khỏi hợp đồng mà nó phải thực hiện.

### Có thể kết hợp Protocol và ABC

Hai công cụ phục vụ các phía khác nhau:

```python
from typing import Protocol


class TextRenderer(Protocol):
    def render(self, title: str, items: Sequence[str]) -> str:
        ...


def build_report(renderer: TextRenderer) -> str:
    return renderer.render("Danh mục", ["BOOK-01", "BOOK-02"])


report = build_report(BulletRenderer())
```

Bên sử dụng chỉ cần `TextRenderer`. Một số triển khai chọn kế thừa `BaseTextRenderer` để dùng chung thuật toán; triển khai khác có thể dựng nội dung theo cách riêng, không cần lớp cơ sở đó.

Đừng tạo đồng thời một protocol và một ABC giống hệt nhau nếu không có nhu cầu thực tế. Việc kết hợp có ích khi hợp đồng công khai và cơ chế chia sẻ cách triển khai là hai mối quan tâm thật sự khác nhau.

## 5. Chọn công cụ ít ràng buộc nhất nhưng đủ diễn đạt hợp đồng

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Cần một hàm biến đổi đơn giản | `Callable` | Không cần tạo lớp chỉ để chứa một thao tác |
| Chỉ cần đọc một tập giá trị hoặc bảng ánh xạ | `Iterable`, `Sequence`, `Mapping` phù hợp | Tận dụng hợp đồng chuẩn đã có thay vì đặt tên mới |
| Cần nhiều triển khai độc lập, kể cả từ thư viện ngoài | `Protocol` | Không bắt buộc sửa cây kế thừa của các triển khai |
| Cần mô tả năng lực nhỏ mà dịch vụ sử dụng | `Protocol` | Giữ phụ thuộc của bên dùng hẹp và dễ tạo fake |
| Cần họ lớp chủ động kế thừa, có thuật toán chung và điểm mở rộng | `ABC` | Thể hiện quan hệ kế thừa và phần bắt buộc còn thiếu |
| Chỉ có một lớp cụ thể, không có ranh giới hay nhu cầu thay thế đáng kể | Dùng trực tiếp lớp đó | Tránh thêm lớp trừu tượng không giúp ích |
| Cần kiểm tra dữ liệu JSON từ bên ngoài | Bộ xác thực dữ liệu | Protocol và ABC không xác thực dữ liệu đầu vào |

Một thao tác đơn lẻ chưa chắc nên dùng `Callable`. Nếu thao tác có nhiều đối số từ khóa, có ngữ nghĩa cần đặt tên rõ hoặc dự kiến cần tài liệu hợp đồng riêng, một protocol nhỏ vẫn có thể dễ hiểu hơn. Ngược lại, đừng dùng protocol để bọc lại một callback thuần túy đã rõ nghĩa.

Số lượng triển khai không phải tiêu chí duy nhất. Chỉ có một adapter sản xuất nhưng cần cô lập mạng, đồng hồ hoặc nguồn ngẫu nhiên khi kiểm thử cũng có thể là lý do tốt để tạo hợp đồng. Điều cần tránh là thêm trừu tượng không gắn với biến thiên hay ranh giới nào.

### Đặt hợp đồng theo nhu cầu của bên dùng

Một dịch vụ xem danh mục không cần quyền xóa sản phẩm. Nếu dùng một `ProductRepository` có hàng chục phương thức cho mọi nhu cầu, fake kiểm thử và adapter nhỏ đều bị kéo theo nhiều năng lực không liên quan.

Có thể tách:

```python
class ProductReader(Protocol):
    def get(self, sku: str) -> Product | None:
        ...


class ProductWriter(Protocol):
    def add(self, product: Product) -> None:
        ...
```

Một adapter có thể thực hiện cả hai hợp đồng; dịch vụ báo giá chỉ nhận `ProductReader`. Việc tách này không đòi hỏi tạo hai kết nối hay hai bảng. Nó chỉ giới hạn điều bên sử dụng được quyền trông đợi.

Không tách nhỏ đến mức mỗi thuộc tính thành một interface riêng mà không có người dùng thực tế. Mục tiêu là một ranh giới dễ hiểu, không phải số lượng lớp tối đa.

## 6. Những chi tiết dễ làm hỏng khả năng thay thế

### 6.1. Thuộc tính chỉ đọc khác thuộc tính có thể ghi

Khai báo một thuộc tính dữ liệu trong protocol có thể cho phép bên gọi gán giá trị mới. Nếu chỉ cần đọc, nên thể hiện bằng property chỉ có getter:

```python
class RequestContext(Protocol):
    @property
    def request_id(self) -> str:
        ...


def format_trace(context: RequestContext) -> str:
    return f"request={context.request_id}"
```

Hợp đồng này không cho bên gọi quyền gán `context.request_id = ...`. Một triển khai vẫn có thể lưu thông tin bằng thuộc tính bình thường hoặc cung cấp property. Điều quan trọng là quyền mà hợp đồng cấp cho bên dùng.

Với đối tượng chứa trạng thái thay đổi, đừng giả định “kiểu gần giống” là đủ. Cho phép ghi sẽ làm điều kiện tương thích nghiêm ngặt hơn, bởi bên gọi có thể thay đổi giá trị mà triển khai phải chấp nhận.

### 6.2. Đồng bộ và bất đồng bộ là hai hợp đồng khác nhau

Trong máy chủ ASGI, một thao tác I/O bất đồng bộ có thể dùng protocol riêng:

```python
class AsyncProductReader(Protocol):
    async def get(self, sku: str) -> Product | None:
        ...


async def require_product(
    products: AsyncProductReader,
    sku: str,
) -> Product:
    product = await products.get(sku)
    if product is None:
        raise ProductNotFound(sku)
    return product
```

`async def ... -> Product | None` mô tả kiểu kết quả sau khi `await`, không có nghĩa lời gọi trả ngay một `Product`. Bộ đọc đồng bộ của ví dụ trước không thể được truyền vào đây chỉ vì nó cũng có phương thức tên `get`.

Cũng không nên bọc truy vấn chặn trong một `async def` rồi coi đó là I/O không chặn. Thân hàm vẫn có thể chặn event loop. Nếu cần cầu nối giữa mã đồng bộ và bất đồng bộ, phải thiết kế cách chạy, quyền dùng kết nối giữa các luồng, vòng đời tài nguyên và giới hạn đồng thời một cách riêng biệt.

Đối với ứng dụng WSGI hoặc CLI đồng bộ, protocol đồng bộ có thể là lựa chọn tự nhiên. Không cần chuyển toàn bộ nghiệp vụ sang async chỉ để trông hiện đại; chọn theo đường thực thi và thư viện I/O thực tế.

### 6.3. Không tìm thấy không đồng nghĩa với không truy cập được

Triển khai sau vi phạm hợp đồng của ví dụ:

```python
# Không nên làm:
# try:
#     return query_database(sku)
# except Exception:
#     return None
```

Nó khiến API báo “không có sản phẩm” ngay cả khi cơ sở dữ liệu ngừng hoạt động. Kiểu trả về vẫn có vẻ đúng, nhưng hành vi đã sai. Ngoại lệ do sai truy vấn, sai dữ liệu hoặc lỗi lập trình cũng bị nuốt mất.

Một hợp đồng có thể chọn giá trị kết quả có cấu trúc thay vì ngoại lệ. Điều cần giữ là các triển khai phải tuân thủ cùng quy ước, và bên dùng phải phân biệt được những kết quả có ý nghĩa khác nhau.

### 6.4. Giao dịch không xuất hiện tự động khi có repository

Nếu một nghiệp vụ phải ghi đơn hàng và giữ tồn kho trong cùng giao dịch, hai phương thức rời rạc trên hai interface không tự làm chúng nguyên tử. Cần xác định ai mở transaction, ai commit/rollback và các adapter có dùng chung ngữ cảnh giao dịch hay không.

Đừng thêm `commit()` vào mọi protocol chỉ để che vấn đề này. Hợp đồng transaction hoặc unit of work phải xuất phát từ ranh giới nhất quán dữ liệu của ca sử dụng. Một bộ đọc chỉ đọc như `ProductReader` không cần mang thêm quyền commit.

### 6.5. Adapter không được đưa chi tiết hạ tầng ngược vào hợp đồng

Những dấu hiệu rò rỉ thường gặp:

- Trả ORM model gắn với session đã đóng, khiến việc đọc thuộc tính bất ngờ truy vấn cơ sở dữ liệu.
- Bắt bên gọi truyền chuỗi SQL vào một interface được đặt tên nghiệp vụ.
- Trả response HTTP hoặc ngoại lệ framework từ lớp dùng chung cho cả CLI và tác vụ nền.
- Yêu cầu gọi `initialize()` theo một thứ tự ẩn nhưng không thể hiện trong cách tạo đối tượng.

Hãy chuyển dữ liệu về mô hình phù hợp ở ranh giới và thiết kế vòng đời tường minh. Không cần loại bỏ mọi thư viện khỏi hệ thống; cần ngăn chi tiết không liên quan trở thành điều kiện bắt buộc của nghiệp vụ.

## 7. Kiểm tra kiểu, runtime và kiểm thử đảm nhiệm những phần khác nhau

### Kiểm tra kiểu tĩnh

Một phép gán có chú thích giúp bộc lộ điểm kiểm tra tương thích:

```python
reader: ProductReader = InMemoryProductReader(
    [Product("BOOK-01", 120_000)]
)
service = QuoteService(reader)
```

Trình kiểm tra kiểu có thể phát hiện adapter thiếu `get`, nhận sai tham số hoặc trả kiểu không phù hợp. Nếu đã cài Mypy trong môi trường phát triển, có thể kiểm tra ví dụ bằng:

```bash
python -m mypy --strict quote_app.py
```

Mức độ phát hiện còn phụ thuộc độ đầy đủ của type hint và cấu hình công cụ. Dữ liệu đi qua `Any`, mã chưa có chú thích hoặc thư viện thiếu thông tin kiểu có thể làm giảm khả năng phát hiện lỗi. Không nên hiểu “không có lỗi kiểu” là “mọi dữ liệu và hành vi đều đúng”.

### Kiểm tra runtime bằng `runtime_checkable`

Một protocol thông thường không dùng trực tiếp cho `isinstance()`. Có thể bật kiểm tra hiện diện thành viên bằng `@runtime_checkable` khi thật sự cần:

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnablePlugin(Protocol):
    def run(self, payload: bytes) -> bytes:
        ...


class WrongPlugin:
    def run(self, payload: int) -> str:
        return str(payload)


candidate = WrongPlugin()
print(isinstance(candidate, RunnablePlugin))
# Có thể được nhận diện là có thành viên run,
# nhưng chữ ký run vẫn không đáp ứng hợp đồng phía trên.
```

Kiểm tra runtime này không xác minh đầy đủ kiểu tham số, kiểu trả về hay ý nghĩa nghiệp vụ của phương thức. Vì vậy nó không thay cho kiểm tra kiểu, kiểm thử plugin hoặc xác thực dữ liệu không đáng tin cậy.

Tương tự, ABC ngăn tạo instance khi còn phương thức trừu tượng chưa được hoàn thiện, nhưng không đảm bảo phương thức được hoàn thiện đúng ngữ nghĩa. Cơ chế đăng ký lớp con ảo của ABC cũng không phải cách tự động kiểm chứng một lớp đã thực hiện đúng hợp đồng.

### Kiểm thử nghiệp vụ bằng fake

Tạo `test_quote_app.py` dùng thư viện `unittest`:

```python
import unittest

from quote_app import (
    InMemoryProductReader,
    Product,
    ProductInactive,
    ProductNotFound,
    ProductReadError,
    QuoteService,
)


class UnavailableProductReader:
    def get(self, sku: str) -> Product | None:
        raise ProductReadError("Nguồn dữ liệu đang không sẵn sàng")


class QuoteServiceTests(unittest.TestCase):
    def test_calculates_total(self) -> None:
        reader = InMemoryProductReader([Product("BOOK-01", 120_000)])
        result = QuoteService(reader).quote("BOOK-01", 2)
        self.assertEqual(result.total_vnd, 240_000)
        self.assertEqual(result.quantity, 2)

    def test_missing_product_is_not_found(self) -> None:
        service = QuoteService(InMemoryProductReader([]))
        with self.assertRaises(ProductNotFound):
            service.quote("MISSING", 1)

    def test_inactive_product_cannot_be_quoted(self) -> None:
        reader = InMemoryProductReader(
            [Product("BOOK-01", 120_000, active=False)]
        )
        with self.assertRaises(ProductInactive):
            QuoteService(reader).quote("BOOK-01", 1)

    def test_non_positive_quantity_is_rejected(self) -> None:
        service = QuoteService(InMemoryProductReader([]))
        with self.assertRaises(ValueError):
            service.quote("BOOK-01", 0)

    def test_source_error_is_not_changed_to_not_found(self) -> None:
        service = QuoteService(UnavailableProductReader())
        with self.assertRaises(ProductReadError):
            service.quote("BOOK-01", 1)


if __name__ == "__main__":
    unittest.main()
```

Chạy khi thực hành:

```bash
python -m unittest test_quote_app.py
```

`UnavailableProductReader` là một test double có mục tiêu rõ ràng: tạo ra lỗi nguồn dữ liệu một cách xác định. Nó không cần giả lập toàn bộ SQLite hoặc sửa trạng thái toàn cục. Việc truyền phụ thuộc qua hàm khởi tạo giúp kiểm thử chọn đúng đối tượng cộng tác.

### Kiểm thử hợp đồng giữa các adapter

Kiểm thử dịch vụ với fake không chứng minh adapter SQLite đúng. Cần thêm một nhóm kiểm thử hợp đồng áp dụng cho từng adapter, cùng các kiểm thử tích hợp đặc thù hạ tầng.

Với bộ dữ liệu mỗi lần kiểm thử gồm `BOOK-01` giá 120.000 VND đang hoạt động và `BOOK-02` giá 80.000 VND đã ngừng hoạt động, bộ kiểm thử chung nên kiểm tra:

| Ca kiểm tra | Kết quả mà mọi adapter cần đáp ứng |
| --- | --- |
| Đọc `BOOK-01` | Trả đúng `Product`, gồm giá và trạng thái |
| Đọc mã không tồn tại | Trả `None` |
| Đọc `book-01` | Trả `None` vì hợp đồng phân biệt hoa/thường |
| Đọc `BOOK-02` | Vẫn trả sản phẩm với `active=False`; adapter không tự áp dụng quy tắc báo giá |
| Đọc lặp lại khi dữ liệu không đổi | Không làm thay đổi sản phẩm |

Riêng SQLite cần kiểm tra ánh xạ hàng dữ liệu, schema và chuyển `sqlite3.Error` sang `ProductReadError`. Trong kiểm thử tích hợp cục bộ, có thể tạo kết nối đến một cơ sở dữ liệu trong bộ nhớ chưa có bảng để gây lỗi truy vấn có kiểm soát. Không cần làm gián đoạn một cơ sở dữ liệu thật để kiểm tra nhánh lỗi.

Không buộc bộ đọc trong bộ nhớ phải mô phỏng mất kết nối chỉ để cùng một bộ kiểm thử chạy nguyên xi. Phần hành vi chung và phần lỗi đặc thù adapter có thể được kiểm tra ở hai tầng khác nhau. Điều bắt buộc là khi adapter sản xuất gặp lỗi nguồn dữ liệu, nó không được trả kết quả “không tìm thấy” sai sự thật.

## 8. Cách đưa interface vào mã đang có

Không cần viết lại toàn bộ ứng dụng để thêm một protocol. Có thể thực hiện theo một ranh giới nhỏ:

1. **Quan sát bên sử dụng.** Ghi lại phương thức mà ca sử dụng thực sự gọi và kết quả nó cần, thay vì sao chép toàn bộ API của lớp hiện tại.
2. **Chốt hành vi.** Nêu rõ đầu vào, không tìm thấy, lỗi, tác dụng phụ và quyền sở hữu tài nguyên.
3. **Đặt tên theo năng lực.** `ProductReader` rõ hơn `BaseManager` hoặc `GenericServiceInterface`.
4. **Định nghĩa hợp đồng nhỏ.** Dùng protocol nếu cần tương thích cấu trúc; dùng ABC khi quan hệ kế thừa và thuật toán chung có giá trị.
5. **Cho lớp hiện tại đáp ứng hợp đồng.** Nếu không thể sửa thư viện ngoài, viết adapter bọc nó.
6. **Truyền phụ thuộc từ điểm lắp ráp.** Nghiệp vụ không tự chọn môi trường sản xuất hay kiểm thử.
7. **Thêm fake có hành vi xác định.** Dùng nó để kiểm tra các nhánh nghiệp vụ mà không phụ thuộc cơ sở dữ liệu hoặc mạng.
8. **Kiểm tra adapter thật.** Chạy kiểm tra kiểu, kiểm thử hợp đồng và kiểm thử tích hợp phù hợp trước khi thay triển khai trong môi trường phát hành.

Nếu sau một thay đổi, ca sử dụng phải gọi `isinstance()` để phân nhánh riêng cho từng adapter, hãy xem lại hợp đồng. Có thể năng lực chung chưa được mô tả đúng, hoặc hai triển khai thực ra không có cùng ngữ nghĩa. Tuy vậy, việc lựa chọn lớp cụ thể tại điểm khởi tạo ứng dụng là bình thường; vấn đề là đưa lựa chọn đó vào sâu trong nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Sao chép toàn bộ API SQLite thành `ProductReader`, gồm cả `execute_sql()` và `commit()` | Hợp đồng đi theo nhà cung cấp thay vì bên dùng; fake và adapter mới phải mang năng lực không liên quan | Chỉ giữ `get(sku)` cho dịch vụ báo giá; lắp ráp và transaction nằm ở ranh giới riêng |
| Có `save()` nhưng đổi tên tham số `payload` thành `data` hoặc trả `str \| None` | Lời gọi từ khóa bị lỗi hoặc bên gọi nhận `None` trái lời hứa; trùng tên phương thức chưa đủ | Giữ `save(self, payload: bytes) -> str` và kiểm tra cả lời gọi `save(payload=b"x")` bằng trình kiểm tra kiểu |
| Bắt mọi ngoại lệ truy vấn rồi trả `None` | Mất kết nối và lỗi lập trình bị biến thành kết quả “không có sản phẩm” | Chỉ trả `None` khi không có hàng; bắt `sqlite3.Error`, chuyển thành `ProductReadError` và giữ nguyên nhân bằng `from exc` |
| Dùng `isinstance(x, RunnablePlugin)` như chứng nhận chữ ký đã đúng | `runtime_checkable` chủ yếu kiểm tra hiện diện thành viên, không kiểm tra đầy đủ kiểu hoặc ngữ nghĩa | Dùng kiểm tra kiểu tại chỗ truyền phụ thuộc và kiểm thử hợp đồng; runtime check chỉ phục vụ nhận diện năng lực khi cần |
| Truyền bộ đọc đồng bộ vào `AsyncProductReader` hoặc chỉ thêm `async def` quanh truy vấn chặn | Kết quả không phải awaitable hoặc event loop vẫn bị chặn | Giữ hai hợp đồng riêng; dùng thư viện I/O bất đồng bộ hoặc cầu nối được thiết kế rõ về luồng, kết nối và vòng đời |
| Cho rằng ABC đã ngăn mọi lớp con sai | Lớp con có thể có đủ tên phương thức nhưng sai chữ ký hoặc làm khác quy ước; tạo instance được không có nghĩa dùng được | Giữ `@abstractmethod` cho bước bắt buộc, chạy kiểm tra kiểu cho override và kiểm thử cả tiêu đề rỗng / danh sách rỗng của renderer |

## Bài thực hành

### Bài 1. Thay bộ đọc nhưng giữ nguyên nghiệp vụ

Dựa trên `quote_app.py`, bổ sung bộ đọc từ một bảng ánh xạ chỉ đọc do bên ngoài cung cấp. Không sửa `QuoteService`.

Đầu vào là `{"BOOK-01": Product("BOOK-01", 120_000), "BOOK-02": Product("BOOK-02", 80_000, active=False)}`. Đầu ra cần có lớp adapter, phép gán có chú thích `ProductReader` và các kiểm tra xác nhận báo giá `BOOK-01` số lượng `2` bằng `240_000`, mã `MISSING` / `book-01` trả `None`, còn `BOOK-02` vẫn được đọc với `active=False`.

Yêu cầu:

- Lớp mới nhận một `Mapping[str, Product]` trong hàm khởi tạo.
- Đáp ứng `ProductReader` mà không kế thừa protocol.
- Không tự chuyển mã sản phẩm thành chữ hoa.
- Không lọc sản phẩm ngừng hoạt động tại adapter.
- Không thêm thao tác ghi vào `ProductReader`.
- Thêm trường hợp kiểm thử đọc mã thiếu và trường hợp phân biệt hoa/thường.

### Bài 2. Sửa chữ ký mà không làm yếu hợp đồng

Hợp đồng `BlobStore` ở mục 2 hứa nhận `bytes` qua tham số tên `payload` và luôn trả `str`. Lớp sau chưa đáp ứng hợp đồng:

```python
class PrefixStore:
    def save(self, data: bytes) -> str | None:
        if not data:
            return None
        return "blob:" + data.hex()
```

Dữ kiện bổ sung: payload rỗng là hợp lệ, mã lưu của nó phải là `"blob:"`; `b"\xff"` có mã `"blob:ff"`. Hãy sửa lớp, không đổi `BlobStore`, và viết phép gán `store: BlobStore` cùng hai lời gọi từ khóa để kiểm tra hai đầu vào trên. Đầu ra phải chỉ rõ cả lỗi tên tham số lẫn lỗi kiểu / hành vi với dữ liệu rỗng.

### Bài 3. Mở rộng thuật toán bằng ABC

Dùng `BaseTextRenderer` ở mục 4 để tạo `NumberedRenderer`; chỉ hoàn thiện bước trừu tượng, không chép lại `render()`. Đầu vào là tiêu đề `" Nhật ký "` và các mục `["Tạo", "Duyệt"]`; đầu ra phải đúng chuỗi `"Nhật ký\n1. Tạo\n2. Duyệt\n"`.

Kiểm tra thêm danh sách rỗng cho kết quả `"Nhật ký\n\n"`, và tiêu đề chỉ có dấu cách phát sinh `ValueError`. Nộp lớp con cùng các kiểm tra kết quả, giải thích vì sao lớp con không cần xử lý tiêu đề lần nữa.

### Bài 4. Bọc nguồn bên ngoài bằng adapter giữ đúng ngữ nghĩa

Một nhà cung cấp đưa hàm đồng bộ có chữ ký `lookup(sku: str) -> tuple[int, bool] | None`. Tuple gồm giá nguyên không âm và trạng thái hoạt động; nhà cung cấp bảo đảm hai kiểu đó. Hàm so sánh mã chính xác, trả dữ liệu `PEN-01: (95_000, True)`, `PEN-02: (95_000, False)`, trả `None` cho mã khác và ném `TimeoutError` khi nhận mã kiểm thử `DOWN`.

Thiết kế `VendorProductReader` nhận hàm này qua hàm khởi tạo và đáp ứng `ProductReader` mà không kế thừa protocol. Không sửa dịch vụ hoặc biến sản phẩm ngừng hoạt động thành `None`. Đầu ra gồm mã adapter, hàm giả lập nhà cung cấp không dùng mạng, điểm lắp ráp và ma trận kết quả cho năm yêu cầu số lượng `3`: `PEN-01`, `PEN-02`, `MISSING`, `pen-01`, `DOWN`. Chỉ chuyển `TimeoutError` thành `ProductReadError`, đồng thời giữ nguyên nguyên nhân lỗi.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Thêm lớp và phần kiểm tra sau vào một module thực hành nhập `Product`, `ProductReader`, `QuoteService` từ `quote_app`:

```python
from collections.abc import Mapping

from quote_app import Product, ProductReader, QuoteService


class MappingProductReader:
    def __init__(self, products: Mapping[str, Product]) -> None:
        self._products = products

    def get(self, sku: str) -> Product | None:
        return self._products.get(sku)


mapped_reader: ProductReader = MappingProductReader(
    {
        "BOOK-01": Product("BOOK-01", 120_000),
        "BOOK-02": Product("BOOK-02", 80_000, active=False),
    }
)
result = QuoteService(mapped_reader).quote("BOOK-01", 2)
assert result.total_vnd == 240_000
assert mapped_reader.get("MISSING") is None
assert mapped_reader.get("book-01") is None
inactive = mapped_reader.get("BOOK-02")
assert inactive is not None and inactive.active is False
```

`Mapping` giới hạn các thao tác mà adapter dùng qua chú thích kiểu; nó không đóng băng một từ điển mà nơi khác vẫn giữ tham chiếu để sửa. Nếu ca sử dụng cần một ảnh chụp dữ liệu cố định trong suốt vòng đời đối tượng, phải quyết định sao chép dữ liệu hoặc dùng cấu trúc bất biến phù hợp và ghi rõ điều đó trong hợp đồng.

Adapter không chuẩn hóa mã và không lọc trạng thái, nên giữ được quy ước của `ProductReader`. Phép gán có chú thích tạo điểm kiểm tra tương thích cho công cụ kiểu; các `assert` xác nhận phần hành vi với dữ kiện đã cho.

**Bài 2.** Bản sửa giữ tên tham số công khai và luôn tạo mã, kể cả payload rỗng:

```python
from typing import Protocol


class BlobStore(Protocol):
    def save(self, payload: bytes) -> str:
        ...


class PrefixStore:
    def save(self, payload: bytes) -> str:
        return "blob:" + payload.hex()


store: BlobStore = PrefixStore()
assert store.save(payload=b"") == "blob:"
assert store.save(payload=b"\xff") == "blob:ff"
```

Chỉ đổi chú thích từ `str | None` sang `str` mà vẫn trả `None` là chưa sửa xong. Bỏ nhánh trả `None` mới giữ lời hứa kết quả; dùng `payload` mới hỗ trợ lời gọi từ khóa mà hợp đồng cho phép.

**Bài 3.** Đặt lớp sau cùng module với `BaseTextRenderer` của mục 4:

```python
from collections.abc import Sequence


class NumberedRenderer(BaseTextRenderer):
    def render_items(self, items: Sequence[str]) -> str:
        return "\n".join(
            f"{index}. {item}"
            for index, item in enumerate(items, start=1)
        )


renderer = NumberedRenderer()
assert renderer.render(" Nhật ký ", ["Tạo", "Duyệt"]) == (
    "Nhật ký\n1. Tạo\n2. Duyệt\n"
)
assert renderer.render("Nhật ký", []) == "Nhật ký\n\n"
try:
    renderer.render("   ", ["Tạo"])
except ValueError:
    pass
else:
    raise AssertionError("Tiêu đề rỗng phải bị từ chối")
```

`enumerate(..., start=1)` đánh số phần nội dung; `join` của danh sách rỗng trả chuỗi rỗng. `render()` kế thừa vẫn chuẩn hóa và xác thực tiêu đề rồi thêm xuống dòng, nên lớp con không lặp lại chính sách đó.

**Bài 4.** Ví dụ đặt mã sau trong module nhập các mô hình và dịch vụ từ sản phẩm mẫu:

```python
from collections.abc import Callable

from quote_app import Product, ProductReadError, ProductReader, QuoteService


VendorLookup = Callable[[str], tuple[int, bool] | None]


class VendorProductReader:
    def __init__(self, lookup: VendorLookup) -> None:
        self._lookup = lookup

    def get(self, sku: str) -> Product | None:
        try:
            row = self._lookup(sku)
        except TimeoutError as exc:
            raise ProductReadError("Nhà cung cấp hết thời gian phản hồi") from exc
        if row is None:
            return None
        price_vnd, active = row
        return Product(sku=sku, price_vnd=price_vnd, active=active)


def lookup(sku: str) -> tuple[int, bool] | None:
    if sku == "DOWN":
        raise TimeoutError("Lỗi giả lập")
    rows: dict[str, tuple[int, bool]] = {
        "PEN-01": (95_000, True),
        "PEN-02": (95_000, False),
    }
    return rows.get(sku)


reader: ProductReader = VendorProductReader(lookup)
service = QuoteService(reader)
assert service.quote("PEN-01", 3).total_vnd == 285_000
```

| Yêu cầu `quote(sku, 3)` | Kết quả | Giải thích |
| --- | --- | --- |
| `PEN-01` | `Quote` có `total_vnd=285_000` | Giá `95_000` nhân số lượng `3` |
| `PEN-02` | `ProductInactive` | Adapter trả sản phẩm ngừng hoạt động để dịch vụ quyết định |
| `MISSING` | `ProductNotFound` | Kết quả `None` được dịch vụ diễn giải là không có mã |
| `pen-01` | `ProductNotFound` | Không tự đổi chữ hoa/thường |
| `DOWN` | `ProductReadError`, `__cause__` là `TimeoutError` | Chuyển đúng lỗi nguồn nhưng không che nguyên nhân |

Một callback đơn lẻ phù hợp với `Callable`; không cần tạo thêm một họ kế thừa cho nhà cung cấp. Adapter chuyển tuple về `Product`, giữ `None` và trạng thái hoạt động đúng nghĩa, đồng thời cô lập lỗi nhà cung cấp khỏi nghiệp vụ. Nếu dữ liệu ngoài không còn được bảo đảm kiểu / miền giá trị như đề bài, phải bổ sung xác thực và quy ước lỗi dữ liệu riêng, không đổi dữ liệu hỏng thành `None`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lớp không kế thừa `ProductReader` vẫn có thể được truyền vào `QuoteService` mà không có lỗi kiểu?
2. ABC ngăn tạo instance trong tình huống nào, và vì sao tạo instance thành công chưa chứng minh hợp đồng đã đúng?
3. Vì sao `WrongPlugin` có thể qua kiểm tra `isinstance(..., RunnablePlugin)` nhưng vẫn không an toàn cho bên gọi?
4. Nếu một dịch vụ cần duy nhất một hàm biến đổi chuỗi và không cần trạng thái, tại sao nên cân nhắc `Callable` trước khi tạo protocol hoặc ABC?
5. Nếu chú thích tham số là `Mapping`, điều gì xảy ra khi nơi khác vẫn giữ và sửa từ điển gốc? Cần quyết định gì nếu yêu cầu dữ liệu ổn định?
6. Nếu thay `get()` bằng `get(sku, *, include_inactive=False)` và mặc định không trả sản phẩm ngừng hoạt động, những kiểm thử nào sẽ thất bại dù tham số mới là tùy chọn?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. `Protocol` dùng tương thích cấu trúc: trình kiểm tra kiểu xét thành viên và chữ ký, không bắt lớp cụ thể khai báo kế thừa. Tuy nhiên các quy ước như phân biệt hoa/thường vẫn phải được xác nhận bằng kiểm thử hành vi.
2. Python ngăn tạo instance của lớp còn phương thức trừu tượng chưa được hoàn thiện. Lớp con có đủ tên phương thức vẫn có thể sai kiểu hoặc sai hành vi, nên cần kiểm tra override và kiểm thử chứ không chỉ gọi hàm khởi tạo.
3. Kiểm tra runtime của protocol không xác minh đầy đủ chữ ký hoặc ý nghĩa kết quả. `WrongPlugin.run` nhận `int` và trả `str`, trái hợp đồng nhận `bytes` và trả `bytes`; kiểm tra kiểu và kiểm thử lời gọi mới phát hiện được phần sai đó.
4. `Callable` diễn đạt trực tiếp một hàm với đầu vào và đầu ra đã biết, tránh thêm cấu trúc lớp không tạo giá trị. Protocol nhỏ vẫn hợp lý nếu cần chữ ký từ khóa phức tạp hoặc hợp đồng có tên và tài liệu riêng.
5. `Mapping` chỉ giới hạn API nhìn qua kiểu đó, không làm đối tượng gốc bất biến; lần đọc sau có thể thấy thay đổi. Nếu cần snapshot, phải sao chép hoặc chọn dữ liệu bất biến, đồng thời ghi rõ ngữ nghĩa và thời điểm chụp.
6. Kiểm thử hợp đồng đọc `BOOK-02` kỳ vọng `Product(active=False)` sẽ nhận `None`; kiểm thử dịch vụ kỳ vọng `ProductInactive` sẽ nhận `ProductNotFound`. Chữ ký có thêm tham số tùy chọn có thể vẫn tương thích, nhưng ý nghĩa “không tìm thấy” đã đổi nên khả năng thay thế bị phá vỡ.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê đúng những thao tác mà bên dùng gọi; hợp đồng đọc không chứa quyền ghi hay SQL không cần thiết.
- [ ] Ghi rõ quy tắc mã sản phẩm, giá trị không tìm thấy, lỗi nguồn, tác dụng phụ và quyền sở hữu tài nguyên.
- [ ] Chọn `Protocol`, `ABC`, hợp đồng chuẩn hoặc `Callable` theo ranh giới thực tế, không tạo hai lớp trừu tượng trùng nhau theo mặc định.
- [ ] Kiểm tra kiểu ở điểm truyền phụ thuộc; chữ ký giữ kiểu tham số, kiểu trả về và tên đối số từ khóa đã công bố.
- [ ] Kiểm thử ít nhất hai adapter với cùng dữ liệu cho mã tồn tại, thiếu, khác hoa/thường và sản phẩm ngừng hoạt động.
- [ ] Kiểm thử lỗi nguồn riêng; không đổi mất kết nối hoặc timeout thành `None` hay `ProductNotFound`.
- [ ] Xác nhận dịch vụ dùng chung không nhập SQLite, ORM hoặc ngoại lệ HTTP để xử lý nghiệp vụ.
- [ ] Xác định điểm tạo / đóng kết nối và kiểm tra nhánh lỗi vẫn giải phóng tài nguyên ở bên sở hữu.
- [ ] Không trộn hợp đồng đồng bộ và bất đồng bộ; đường chạy async không âm thầm thực hiện I/O chặn.
- [ ] Với ABC có thuật toán chung, kiểm thử cả bước tùy biến lẫn quy tắc kế thừa như tiêu đề rỗng và danh sách rỗng.

## Kết luận

Interface tốt làm cho một thay đổi cụ thể trở nên an toàn: thay nguồn dữ liệu, thay bộ gửi thông báo, thay cơ chế xuất báo cáo hoặc thay đối tượng cộng tác khi kiểm thử mà không viết lại nghiệp vụ.

Dùng `Protocol` khi cần một hợp đồng năng lực mà nhiều lớp độc lập có thể đáp ứng. Dùng `ABC` khi cần một họ kế thừa có chủ đích, nhất là khi có cách triển khai chung đáng chia sẻ. Có thể kết hợp chúng, nhưng không cần tạo cả hai theo mặc định.

Khả năng thay thế phải được bảo vệ ở ba lớp: chữ ký bằng kiểm tra kiểu, quy ước hành vi bằng tài liệu và kiểm thử hợp đồng, chi tiết hạ tầng bằng kiểm thử tích hợp. Một phương thức cùng tên chưa đủ; điều quan trọng là bên gọi vẫn nhận đúng lời hứa sau khi thay triển khai.

## Tài liệu tham khảo

- [Python — `typing.Protocol` và `runtime_checkable`](https://docs.python.org/3/library/typing.html#typing.Protocol). Tra cứu cách khai báo protocol, tương thích cấu trúc và giới hạn kiểm tra protocol ở runtime trong cùng tài liệu `typing`.
- [Python — `abc`: Abstract Base Classes](https://docs.python.org/3/library/abc.html). Tra cứu `ABC`, `abstractmethod`, lớp con ảo và điều kiện tạo instance của lớp trừu tượng.
- [PEP 544 — Protocols: Structural subtyping](https://peps.python.org/pep-0544/). Tra cứu cơ sở thiết kế của protocol, thành viên protocol và quan hệ giữa tương thích cấu trúc với kế thừa tường minh.
