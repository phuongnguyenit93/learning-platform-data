# Phân biệt mô hình miền, mô hình lưu trữ và dữ liệu trao đổi qua API

> **Trọng tâm bài học:** Phân biệt trách nhiệm của mô hình miền, mô hình lưu trữ và dữ liệu API bằng một luồng tạo đơn hàng Python từ đầu vào đến dữ liệu đã lưu và phản hồi JSON. **Nguyên tắc cốt lõi:** Đặt bất biến nghiệp vụ ở nơi mọi đường gọi đều được bảo vệ, ánh xạ rõ ràng tại ranh giới và chỉ nhận hoặc công bố những trường được phép.

## Mục tiêu học tập

- Phân loại một quy tắc hoặc trường dữ liệu vào trách nhiệm miền, lưu trữ hay hợp đồng API và giải thích lựa chọn.
- Thiết kế DTO đầu vào và bộ chọn trường đầu ra để ngăn máy khách sửa giá hoặc đọc dữ liệu nội bộ.
- Ánh xạ UUID, thời gian có múi giờ, tiền và dòng hàng giữa đối tượng Python, bảng SQLite và JSON.
- Kiểm chứng bất biến miền, giá chụp lại và tính nguyên tử của thao tác lưu bằng các tình huống thành công, lỗi và biên.
- Đánh giá khi nào cần tách mô hình và phạm vi thay đổi khi schema DB hoặc hợp đồng API thay đổi.

## Bối cảnh

Một đơn hàng có thể xuất hiện dưới dạng đối tượng Python, nhiều dòng trong các bảng quan hệ và một tài liệu JSON. Cả ba cùng nói về một đơn hàng, nhưng không có cùng trách nhiệm. Nếu dùng một cấu trúc cho tất cả, thay đổi tên cột có thể vô tình làm hỏng API; thêm trường quản trị trong cơ sở dữ liệu có thể khiến người gọi API sửa được trường đó.

Trong ứng dụng Python, cần phân biệt ba câu hỏi:

- **Mô hình miền:** điều gì có ý nghĩa trong nghiệp vụ và trạng thái nào được phép tồn tại?
- **Mô hình lưu trữ:** dữ liệu được ghi, truy vấn và bảo vệ tính nhất quán trong cơ sở dữ liệu như thế nào?
- **Dữ liệu trao đổi qua API:** bên gọi được gửi gì và được nhận gì theo một hợp đồng giao tiếp?

Mục tiêu không phải tạo ba bản sao máy móc của mỗi đối tượng. Mục tiêu là đặt quy tắc vào đúng nơi, biết khi nào cần ánh xạ và không để một thay đổi kỹ thuật lan sang những phần không liên quan.

## 1. Ba mô hình, ba loại cam kết

| Khía cạnh | Mô hình miền | Mô hình lưu trữ | Dữ liệu qua API |
| --- | --- | --- | --- |
| Phục vụ ai? | Quy trình và quy tắc nghiệp vụ | Cơ sở dữ liệu, truy vấn, khôi phục trạng thái | Máy khách hoặc hệ thống tích hợp |
| Nội dung chính | Thực thể, giá trị, hành vi, bất biến | Bảng, cột, khóa, quan hệ, chỉ mục | Trường yêu cầu, trường phản hồi, định dạng lỗi |
| Kiểu dữ liệu ví dụ | `UUID`, `datetime`, đối tượng đơn hàng | `TEXT`, `INTEGER`, khóa ngoại | Chuỗi UUID, chuỗi thời gian, số JSON |
| Lý do thay đổi | Chính sách bán hàng thay đổi | Tối ưu truy vấn, chuyển hệ quản trị, migration | Yêu cầu tích hợp hoặc phiên bản API thay đổi |
| Điều không nên tự quyết định | Tên cột, mã HTTP | Khách hàng được phép nhìn thấy gì | Giá bán có được tin từ phía khách không |
| Ví dụ kiểm tra | Đơn hàng phải có dòng hàng, số lượng phải dương | `NOT NULL`, khóa ngoại, `UNIQUE` | Trường bắt buộc, kiểu số, định dạng chuỗi |

**Mô hình miền** không đồng nghĩa với lớp có hậu tố `Model`. **Mô hình lưu trữ** không nhất thiết là một lớp ORM. **Mô hình API** không nhất thiết là lớp của một thư viện xác thực cụ thể. Tên lớp và công cụ không quyết định vai trò của mô hình.

Trong tài liệu này, “API” chủ yếu chỉ API HTTP dùng JSON. Ranh giới tương tự cũng xuất hiện ở thông điệp hàng đợi, webhook hoặc giao tiếp giữa các dịch vụ. Một công cụ dòng lệnh có thể dùng cùng mô hình miền với dịch vụ web, dù dữ liệu nhập và cách báo lỗi khác nhau.

## 2. Theo dõi một đơn hàng qua các ranh giới

Giả sử xây dựng ứng dụng đặt hàng với các quyết định nghiệp vụ sau:

1. Mỗi đơn hàng có một mã đơn và một khách hàng đã được xác thực.
2. Đơn hàng phải có ít nhất một dòng. Trong ví dụ, mỗi SKU chỉ xuất hiện một lần trong một đơn.
3. Số lượng là số nguyên dương. Đơn giá là số nguyên không âm.
4. Ứng dụng lấy đơn giá từ danh mục phía máy chủ, không nhận đơn giá hoặc tổng tiền do khách tự gửi.
5. Đơn giá tại lúc đặt hàng được chụp lại trong dòng hàng. Giá danh mục thay đổi sau đó không thay đổi đơn cũ.
6. Tất cả giá trong ví dụ đều là VND. Trường có hậu tố `_minor` lưu đơn vị tiền nhỏ nhất mà ứng dụng chọn; ở đây một đơn vị tương ứng một đồng. Ví dụ không có ngoại tệ, thuế, giảm giá hoặc phí vận chuyển.

Yêu cầu HTTP chỉ cần gửi lựa chọn của người mua:

```json
{
  "items": [
    {"sku": "BOOK-PY", "quantity": 2},
    {"sku": "NOTE-A5", "quantity": 1}
  ]
}
```

Nếu danh mục trên máy chủ có `BOOK-PY = 150000` và `NOTE-A5 = 30000`, mô hình miền sẽ chứa đơn giá tương ứng và tính tổng là `330000`. Cơ sở dữ liệu lưu đơn và các dòng hàng riêng biệt. Phản hồi API có thể trả tổng tiền mà không tiết lộ mã khách hàng hoặc các trường nội bộ không cần thiết.

```mermaid
flowchart TD
    A["HTTP body hoặc tham số CLI"] --> B["Bộ chuyển đổi kiểm tra cấu trúc"]
    B --> C["DTO yêu cầu"]
    B -->|Sai hợp đồng| X["Lỗi đầu vào, chưa ghi DB"]
    C --> D["Ca sử dụng điều phối tạo đơn"]
    E["Danh tính xác thực và danh mục giá tin cậy"] --> D
    D --> F["Mô hình miền bảo vệ bất biến"]
    F --> G["Repository ánh xạ và lưu trong transaction"]
    G --> H["Bảng orders và order_lines"]
    G -->|Lưu thành công| I["Bộ chọn trường phản hồi"]
    F -.->|Dữ liệu miền| I
    I --> J["JSON trả cho máy khách"]
```

DTO, viết tắt của *Data Transfer Object*, là đối tượng mang dữ liệu qua một ranh giới. DTO thường không chứa hành vi nghiệp vụ. Có thể dùng DTO khác nhau cho yêu cầu tạo đơn và phản hồi chi tiết đơn.

Ca sử dụng điều phối công việc. Nó không phải mô hình API và cũng không phải một bảng dữ liệu. Ví dụ, tra danh mục, kiểm tra quyền, tạo mã đơn và yêu cầu repository lưu là công việc điều phối.

## 3. Mô hình miền: biểu diễn điều nghiệp vụ cho phép

### 3.1. Miền cần độc lập với cách nhận và lưu dữ liệu

Mô hình miền nên có thể hoạt động mà không cần một HTTP request hoặc kết nối cơ sở dữ liệu. Điều này giúp dùng lại cùng quy tắc trong:

- Một endpoint HTTP chạy trên WSGI hoặc ASGI.
- Lệnh CLI nhập đơn hàng.
- Tác vụ nền xử lý thông điệp.
- Kiểm thử đơn vị không cần khởi động máy chủ.

Không có yêu cầu mọi hệ thống đều phải dùng kiến trúc miền phức tạp. Với ứng dụng đơn giản, vài lớp dữ liệu và hàm kiểm tra rõ ràng đã đủ. Điểm quan trọng là quy tắc nghiệp vụ không chỉ tồn tại trong biểu mẫu hoặc route HTTP.

### 3.2. Một mô hình miền Python tối thiểu

Ví dụ sau dùng thư viện chuẩn. Các đoạn mã trong bài minh họa các phần của cùng một thiết kế; khi tách thành nhiều module, cần import những tên được dùng từ module tương ứng.

```python
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


class DomainError(ValueError):
    """Trạng thái hoặc thao tác không phù hợp với quy tắc nghiệp vụ."""


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_minor: int

    def __post_init__(self) -> None:
        if not isinstance(self.sku, str) or not self.sku.strip():
            raise DomainError("SKU không được rỗng")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise DomainError("Số lượng phải là số nguyên dương")
        if type(self.unit_price_minor) is not int:
            raise DomainError("Đơn giá phải là số nguyên")
        if self.unit_price_minor < 0:
            raise DomainError("Đơn giá không được âm")

    @property
    def subtotal_minor(self) -> int:
        return self.quantity * self.unit_price_minor


@dataclass(frozen=True)
class Order:
    id: UUID
    customer_id: UUID
    lines: tuple[OrderLine, ...]
    created_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.id, UUID):
            raise DomainError("Mã đơn không hợp lệ")
        if not isinstance(self.customer_id, UUID):
            raise DomainError("Mã khách hàng không hợp lệ")
        if not isinstance(self.lines, tuple) or not self.lines:
            raise DomainError("Đơn hàng phải có ít nhất một dòng")
        if any(not isinstance(line, OrderLine) for line in self.lines):
            raise DomainError("Dòng hàng không hợp lệ")
        skus = [line.sku for line in self.lines]
        if len(skus) != len(set(skus)):
            raise DomainError("SKU không được lặp trong cùng một đơn")
        if not isinstance(self.created_at, datetime):
            raise DomainError("Thời điểm tạo không hợp lệ")
        if self.created_at.utcoffset() is None:
            raise DomainError("Thời điểm tạo phải có múi giờ")

    @property
    def total_minor(self) -> int:
        return sum(line.subtotal_minor for line in self.lines)
```

Một số chi tiết cần chú ý:

- `dataclass` tạo các phương thức tiện dụng, **không tự xác thực các type hint**. Vì vậy ví dụ vẫn kiểm tra dữ liệu ở lúc tạo đối tượng.
- Trong Python, `bool` là lớp con của `int`. Kiểm tra `type(value) is int` ở đây có chủ ý: `True` không phải số lượng hợp lệ theo hợp đồng của ví dụ.
- `frozen=True`, kết hợp với `tuple` và các dòng hàng bất biến, giúp tránh sửa trực tiếp số lượng sau khi đã kiểm tra. Chỉ dùng `frozen=True` nhưng giữ một `list` bên trong không làm danh sách đó bất biến.
- `total_minor` được suy ra từ các dòng hàng, không lấy từ người gọi và không có setter riêng để làm lệch tổng.
- `customer_id` là tham chiếu tới khách hàng. Miền không bắt buộc phải giữ toàn bộ đối tượng khách hàng chỉ vì bảng `orders` có quan hệ với bảng khách hàng.

Bất biến là điều luôn phải đúng đối với một đối tượng miền hợp lệ. Chẳng hạn, số lượng dương không chỉ cần kiểm tra khi nhập qua API. CLI và tác vụ nền cũng không được tạo dòng hàng có số lượng âm.

Mô hình miền có thể phát triển thêm hành vi như `cancel()` hoặc `confirm_payment()`. Khi đó, quy tắc chuyển trạng thái thuộc miền, không nên chỉ nằm trong câu lệnh SQL của một endpoint. Tuy nhiên, không cần thêm các hành vi đó khi ca sử dụng chưa yêu cầu.

## 4. Mô hình API: cam kết với bên gọi

### 4.1. Yêu cầu tạo và phản hồi không phải một cấu trúc

Người mua được chọn SKU và số lượng. Họ không được chọn mã khách hàng khác, đơn giá, tổng tiền hoặc thời điểm hệ thống ghi nhận đơn.

| Dữ liệu | Yêu cầu tạo đơn | Miền sau khi tạo | Phản hồi ví dụ |
| --- | --- | --- | --- |
| SKU, số lượng | Có | Có | Có |
| Đơn giá tại lúc đặt | Không nhận từ máy khách | Có | Có |
| Tổng tiền | Không nhận từ máy khách | Tính từ dòng hàng | Có |
| Mã đơn | Máy chủ tạo | Có | Có |
| Mã khách hàng | Lấy từ danh tính đã xác thực | Có | Không cần trả trong ví dụ |
| Thời điểm tạo | Máy chủ tạo | `datetime` có múi giờ | Chuỗi thời gian UTC |

Nếu dùng một model đọc cơ sở dữ liệu để nhận dữ liệu tạo đơn, các trường vốn chỉ nên đọc rất dễ trở thành trường được ghi. Đây là một dạng nguy cơ gán thuộc tính hàng loạt, thường gọi là *mass assignment* hoặc *over-posting*.

Không chuyển toàn bộ `request.json` vào lớp ORM bằng `Model(**payload)` nếu chưa xác định rõ tập trường được phép ghi. Việc thư viện có thể tạo đối tượng không có nghĩa người gọi có quyền đặt tất cả thuộc tính đó.

### 4.2. Kiểm tra cấu trúc ở ranh giới

Một DTO đầu vào có thể được định nghĩa và tạo như sau:

```python
from dataclasses import dataclass


class InputError(ValueError):
    """Dữ liệu đầu vào không theo hợp đồng của giao diện."""


@dataclass(frozen=True)
class CreateOrderItem:
    sku: str
    quantity: int


@dataclass(frozen=True)
class CreateOrderRequest:
    items: tuple[CreateOrderItem, ...]


def parse_create_order(payload: object) -> CreateOrderRequest:
    if type(payload) is not dict:
        raise InputError("Body phải là một JSON object")
    if set(payload) != {"items"}:
        raise InputError("Body chỉ được chứa trường items")

    raw_items = payload["items"]
    if type(raw_items) is not list or not 1 <= len(raw_items) <= 50:
        raise InputError("items phải là danh sách có từ 1 đến 50 phần tử")

    items = []
    for index, raw in enumerate(raw_items):
        if type(raw) is not dict or set(raw) != {"sku", "quantity"}:
            raise InputError(f"items[{index}] phải có đúng sku và quantity")

        sku = raw["sku"]
        if (
            not isinstance(sku, str)
            or not 1 <= len(sku) <= 64
            or sku != sku.strip()
        ):
            raise InputError(f"items[{index}].sku không hợp lệ")

        quantity = raw["quantity"]
        if type(quantity) is not int or quantity <= 0:
            raise InputError(f"items[{index}].quantity phải là số nguyên dương")

        items.append(CreateOrderItem(sku=sku, quantity=quantity))

    return CreateOrderRequest(items=tuple(items))
```

Bộ phân tích trên giả định tầng HTTP đã giải mã JSON thành các kiểu Python thông thường. JSON không đọc được, body quá lớn hoặc media type không hỗ trợ phải được xử lý ở tầng giao tiếp trước đó.

Ví dụ chọn chính sách **từ chối trường lạ** cho yêu cầu tạo đơn. Một hệ thống khác có thể bỏ qua trường lạ để tương thích tiến, nhưng phải chọn và công bố rõ. Im lặng bỏ qua `unit_price_minor` có thể khiến máy khách tưởng rằng giá họ gửi đã được chấp nhận.

Giới hạn 50 dòng và độ dài SKU 64 ký tự là giới hạn hợp đồng của endpoint minh họa, không phải quy tắc chung của Python hoặc mọi hệ thống bán hàng. Giới hạn kích thước HTTP body vẫn cần thiết vì kiểm tra sau giải mã không ngăn việc nhận một body quá lớn.

### 4.3. Xác thực dữ liệu không thay thế xác thực danh tính và phân quyền

Ba việc này khác nhau:

- **Xác thực dữ liệu:** `quantity` có phải số nguyên dương không?
- **Xác thực danh tính:** người đang gọi là ai?
- **Phân quyền:** người đó có được tạo hoặc đọc đơn hàng này không?

Một `customer_id` đúng định dạng UUID vẫn có thể là mã của người khác. Vì vậy, ví dụ không nhận `customer_id` từ body. Tầng xác thực cung cấp danh tính đáng tin cho ca sử dụng; ca sử dụng vẫn cần áp dụng chính sách quyền phù hợp. Khi đọc đơn theo mã, không thể chỉ kiểm tra mã đó tồn tại rồi trả toàn bộ dữ liệu.

## 5. Mô hình lưu trữ: tổ chức để ghi và đọc nhất quán

### 5.1. Một đối tượng miền có thể trải trên nhiều bảng

Mô hình miền có `Order.lines` là một bộ các dòng hàng. Trong cơ sở dữ liệu quan hệ, có thể lưu bằng hai bảng:

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE orders (
    id TEXT PRIMARY KEY NOT NULL,
    customer_id TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (currency = 'VND'),
    created_at TEXT NOT NULL
);

CREATE TABLE order_lines (
    order_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, position),
    UNIQUE (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

Đây là schema SQLite minh họa, không phải mô hình miền. Các quyết định lưu trữ gồm:

- UUID được chuyển thành `TEXT`.
- Thời điểm được chuyển thành chuỗi ISO có thông tin múi giờ.
- `position` giữ thứ tự các dòng, dù thứ tự trả về của SQL không được bảo đảm nếu không có `ORDER BY`.
- `UNIQUE (order_id, sku)` bảo vệ quyết định không lặp SKU trong một đơn.
- Khóa ngoại tránh dòng hàng mồ côi. Với SQLite, cần bật `PRAGMA foreign_keys = ON` trên từng kết nối sử dụng, trước khi bắt đầu transaction liên quan.
- Ví dụ không có bảng khách hàng nên chưa có khóa ngoại cho `customer_id`. Trong hệ thống có bảng đó, cần quyết định và khai báo ràng buộc tham chiếu tương ứng.

SQLite có quy tắc kiểu linh hoạt; khai báo cột `INTEGER` trong bảng thông thường không phải lời bảo đảm rằng mọi nguồn ghi đều tuân thủ một schema kiểu nghiêm ngặt. Các ràng buộc trên bổ trợ cho kiểm tra ứng dụng, không thay thế toàn bộ kiểm tra kiểu. Nếu có nhiều nguồn ghi trực tiếp, cần thiết kế kiểm soát kiểu và quyền ghi phù hợp với hệ quản trị đang dùng.

Không thêm cột `total_minor` chỉ vì phản hồi API có trường đó. Tổng có thể tính từ các dòng. Nếu cần lưu tổng để tối ưu truy vấn hoặc làm chứng từ, phải xác định nguồn sự thật và cách giữ tổng đồng bộ trong cùng transaction.

### 5.2. Ánh xạ rõ ràng giữa miền và hàng dữ liệu

Ví dụ dùng `sqlite3` trực tiếp để làm lộ các bước ánh xạ, thay vì che chúng sau ORM:

```python
import sqlite3
from datetime import datetime, timezone
from uuid import UUID


def save_order(connection: sqlite3.Connection, order: Order) -> None:
    timestamp = order.created_at.astimezone(timezone.utc).isoformat()

    # Trong ví dụ, hàm này sở hữu transaction lưu một đơn mới.
    with connection:
        connection.execute(
            """
            INSERT INTO orders (id, customer_id, currency, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (str(order.id), str(order.customer_id), "VND", timestamp),
        )
        connection.executemany(
            """
            INSERT INTO order_lines
                (order_id, position, sku, quantity, unit_price_minor)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    str(order.id),
                    position,
                    line.sku,
                    line.quantity,
                    line.unit_price_minor,
                )
                for position, line in enumerate(order.lines)
            ],
        )


def load_order(
    connection: sqlite3.Connection,
    order_id: UUID,
) -> Order | None:
    row = connection.execute(
        """
        SELECT id, customer_id, currency, created_at
        FROM orders WHERE id = ?
        """,
        (str(order_id),),
    ).fetchone()
    if row is None:
        return None

    stored_id, customer_id, currency, created_at = row
    if currency != "VND":
        raise ValueError("Loại tiền lưu trữ không được hỗ trợ")

    rows = connection.execute(
        """
        SELECT sku, quantity, unit_price_minor
        FROM order_lines WHERE order_id = ?
        ORDER BY position
        """,
        (str(order_id),),
    ).fetchall()

    return Order(
        id=UUID(stored_id),
        customer_id=UUID(customer_id),
        created_at=datetime.fromisoformat(created_at),
        lines=tuple(
            OrderLine(
                sku=sku,
                quantity=quantity,
                unit_price_minor=unit_price_minor,
            )
            for sku, quantity, unit_price_minor in rows
        ),
    )
```

Đoạn mã dùng kết nối `sqlite3` với cách trả hàng mặc định là tuple và cú pháp kiểu của Python 3.10 trở lên. Ví dụ ghi giả định kết nối dùng chế độ transaction mặc định, không cấu hình autocommit cho từng câu lệnh. Các câu lệnh SQL nhận giá trị qua placeholder, không ghép chuỗi đầu vào vào SQL.

`with connection` giúp các thao tác ghi thành công cùng nhau hoặc được rollback khi có lỗi; nó không đóng kết nối. Nếu lưu được hàng `orders` nhưng không lưu được một dòng hàng, không được để lại một đơn dở dang. Trong ứng dụng có nhiều repository tham gia một ca sử dụng, thường cần đưa quyền quản lý transaction lên tầng điều phối hoặc một Unit of Work, thay vì để từng repository tự commit riêng.

Khi tải lại, dữ liệu lưu trữ được chuyển thành các kiểu miền và đi qua các kiểm tra miền. Dữ liệu cũ hỏng không nên được âm thầm sửa thành một đơn có vẻ hợp lệ. Lỗi khôi phục dữ liệu cần được ghi nhận và điều tra, không trình bày như lỗi nhập liệu của người gọi hiện tại.

Ví dụ coi đơn đã tạo là bất biến. Nếu cho phép chỉnh sửa các dòng đồng thời, việc tải bằng nhiều câu truy vấn phải được xem xét trong ranh giới transaction đọc phù hợp để tránh ghép các phiên bản khác nhau. Đây là trách nhiệm nhất quán dữ liệu, không phải nhiệm vụ của DTO phản hồi.

## 6. Nối các mô hình bằng ca sử dụng, không nối bằng sự trùng tên

### 6.1. Repository là một ranh giới

Ca sử dụng có thể cần một đối tượng “biết lưu đơn hàng”, không cần biết tên bảng:

```python
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Protocol
from uuid import UUID, uuid4


class OrderRepository(Protocol):
    def add(self, order: Order) -> None:
        """Hợp đồng lưu một đơn mới; lớp triển khai cung cấp thao tác ghi."""


class SqliteOrderRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def add(self, order: Order) -> None:
        save_order(self.connection, order)


def place_order(
    request: CreateOrderRequest,
    *,
    customer_id: UUID,
    catalog_prices: Mapping[str, int],
    repository: OrderRepository,
) -> Order:
    lines = []
    for item in request.items:
        if item.sku not in catalog_prices:
            raise DomainError(f"SKU không còn được bán: {item.sku}")
        lines.append(
            OrderLine(
                sku=item.sku,
                quantity=item.quantity,
                unit_price_minor=catalog_prices[item.sku],
            )
        )

    order = Order(
        id=uuid4(),
        customer_id=customer_id,
        lines=tuple(lines),
        created_at=datetime.now(timezone.utc),
    )
    repository.add(order)
    return order
```

Ở đây `catalog_prices` là dữ liệu đáng tin do ứng dụng cung cấp, không phải phần body của yêu cầu. Trong hệ thống thật, lấy giá, kiểm tra tồn kho và đặt hàng có thể cần các chính sách transaction hoặc phối hợp dịch vụ riêng. Không thể suy ra rằng kiểm tra một dictionary là đã giải quyết việc bán hàng đồng thời.

Ca sử dụng được đơn giản hóa để tập trung vào ranh giới mô hình. Phân quyền tạo đơn, khóa chống gửi trùng và quy tắc tồn kho vẫn phải được bổ sung khi hệ thống yêu cầu; không có lớp DTO nào tự cung cấp chúng.

Với CLI, có thể chuyển tham số dòng lệnh thành `CreateOrderRequest` rồi gọi `place_order`. Với tác vụ nền, cần một bộ chuyển đổi từ schema thông điệp sang dữ liệu ca sử dụng. Mỗi đầu vào có thể khác nhau nhưng không được bỏ qua các bất biến của `Order` và `OrderLine`.

### 6.2. Phản hồi được chọn trường một cách chủ động

```python
from datetime import timezone


def order_to_response(order: Order) -> dict[str, object]:
    return {
        "id": str(order.id),
        "currency": "VND",
        "created_at": (
            order.created_at
            .astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        ),
        "items": [
            {
                "sku": line.sku,
                "quantity": line.quantity,
                "unit_price_minor": line.unit_price_minor,
                "subtotal_minor": line.subtotal_minor,
            }
            for line in order.lines
        ],
        "total_minor": order.total_minor,
    }
```

Hàm này tạo dữ liệu có thể mã hóa thành JSON. Nó chuyển UUID thành chuỗi, chuẩn hóa thời gian về UTC và cố ý không xuất `customer_id`.

Không nên dùng `order.__dict__`, kết quả tuần tự hóa toàn bộ ORM object, hoặc `dataclasses.asdict()` như một hợp đồng API mặc định. Chúng có thể:

- Đưa thêm trường nội bộ vào phản hồi sau một lần sửa lớp.
- Không chuyển đầy đủ các kiểu như `UUID` và `datetime` sang định dạng JSON đã cam kết.
- Làm lộ dữ liệu nhạy cảm khi một model được mở rộng.
- Gây truy vấn phát sinh hoặc vòng lặp khi tuần tự hóa quan hệ ORM một cách không kiểm soát.

ORM có thể được dùng an toàn nếu có chính sách chọn trường và ranh giới rõ ràng. Vấn đề không nằm ở công cụ, mà ở việc coi mọi thuộc tính đang có là mọi thuộc tính được phép công bố.

### 6.3. HTTP chỉ là bộ chuyển đổi ngoài cùng

Một route HTTP điển hình thực hiện các bước:

1. Xác thực người gọi và giới hạn request.
2. Giải mã JSON, tạo DTO đầu vào.
3. Kiểm tra quyền và gọi ca sử dụng với danh tính đã xác thực.
4. Chuyển kết quả miền thành dữ liệu phản hồi.
5. Chuyển lỗi sang status code và cấu trúc lỗi đã công bố.

Không đưa đối tượng `request` của framework vào `Order`. Không để `OrderLine` tự trả HTTP response. Chạy bằng WSGI hay ASGI thay đổi cách phục vụ request, không làm thay đổi định nghĩa số lượng hợp lệ của đơn hàng.

Trong một thiết kế, lỗi cấu trúc có thể được trả bằng `400` hoặc `422` theo quy ước API; xung đột trạng thái có thể dùng `409`. Cần chọn theo ngữ nghĩa cụ thể và giữ nhất quán, không ánh xạ tất cả lỗi thành cùng một mã. Lỗi SQL nội bộ không được trả nguyên văn cho máy khách. Domain error cũng nên được ánh xạ sang mã lỗi ổn định thay vì buộc máy khách phân tích câu tiếng Việt trong exception.

## 7. Phân bổ xác thực: kiểm tra đúng nơi, không trông chờ một nơi duy nhất

| Kiểm tra | Nơi thực hiện chính | Vì sao? |
| --- | --- | --- |
| Body có giải mã JSON được không | Bộ chuyển đổi HTTP | Miền không xử lý cú pháp JSON |
| Có đúng các trường được nhận không | DTO đầu vào | Bảo vệ hợp đồng và tập trường được ghi |
| Số lượng có phải số nguyên dương không | DTO và miền | Phản hồi lỗi gần đầu vào; bảo vệ cả các đường gọi khác |
| SKU có đang được bán không | Ca sử dụng qua danh mục đáng tin | Cần dữ liệu nghiệp vụ bên ngoài DTO |
| Người gọi có quyền xem đơn không | Chính sách phân quyền ở tầng ứng dụng | Đúng định dạng không đồng nghĩa có quyền |
| SKU trùng trong một đơn không | Miền và ràng buộc lưu trữ | Bảo vệ đối tượng và dữ liệu đã ghi |
| Mã đơn có trùng dữ liệu đang lưu không | Ràng buộc duy nhất trong DB | Chỉ DB có thể phân xử an toàn giữa các lần ghi đồng thời |
| Đơn giá là giá lúc đặt, không phải giá mới nhất | Ca sử dụng và mô hình lưu trữ | Cần chụp giá và lưu đúng giá trị đó |

Sự lặp lại có chủ đích không phải lúc nào cũng là dư thừa. Một kiểm tra số lượng ở DTO tạo lỗi dễ hiểu; cùng bất biến ở miền ngăn một worker nền tạo dữ liệu sai; `CHECK` trong DB bảo vệ dữ liệu khi có một đường ghi khác. Ba lớp bảo vệ có mục đích khác nhau.

Tuy vậy, đừng sao chép một chính sách tính tiền dài vào ba nơi. Nên giữ phép tính nghiệp vụ ở một nguồn dùng lại được, còn các lớp ngoài chuyển đổi và bảo vệ ranh giới.

Đặc biệt, thao tác “kiểm tra chưa có rồi mới insert” không thay thế `UNIQUE`. Hai request có thể cùng thấy chưa có dữ liệu. Phải dựa vào ràng buộc cơ sở dữ liệu và xử lý xung đột phù hợp.

## 8. Những khác biệt dễ bỏ sót khi ánh xạ

### 8.1. Không có trường, có `null` và có giá trị là ba trạng thái

Với API cập nhật một phần, cần phân biệt:

```json
{}
```

```json
{"delivery_note": null}
```

```json
{"delivery_note": "Gọi trước khi giao"}
```

Có thể quy ước lần lượt là không đổi, xóa ghi chú và đặt ghi chú mới. Một thuộc tính Python mặc định `None` có thể làm mất khác biệt giữa hai trường hợp đầu. Cần giữ thông tin trường đã được gửi, chẳng hạn bằng một sentinel hoặc khả năng theo dõi trường được đặt của thư viện xác thực.

Cột `NULL` trong DB chỉ là một cách biểu diễn trạng thái lưu trữ. Nó không tự định nghĩa ý nghĩa của việc bỏ qua một trường trong HTTP PATCH. Tương tự, mặc định trong DTO, mặc định trong miền và `DEFAULT` của cơ sở dữ liệu là ba cơ chế khác nhau; không mặc định rằng chúng sẽ luôn chạy cùng lúc.

### 8.2. Tiền cần đơn vị rõ ràng

`330000` không đủ nghĩa nếu không biết loại tiền và đơn vị. Ví dụ dùng số nguyên để không phải tính giá bằng số thực nhị phân. Trong bài toán có số lẻ, thuế hoặc nhiều tiền tệ, có thể dùng `Decimal` và chính sách làm tròn rõ ràng, hoặc một quy ước đơn vị nhỏ nhất phù hợp với từng loại tiền.

Cần kiểm tra khả năng biểu diễn ở mọi ranh giới. Python có số nguyên lớn, nhưng cột số nguyên và máy khách JavaScript có giới hạn khác. Khi miền cho phép giá trị vượt giới hạn của DB hoặc giao thức, phải giới hạn miền hoặc chọn kiểu/định dạng truyền khác; không đợi đến lúc ghi mới phát hiện tràn.

### 8.3. Thời gian cần chính sách, không chỉ một kiểu dữ liệu

`datetime` không có múi giờ không đủ để biết một thời điểm tuyệt đối. Ví dụ tạo thời điểm có múi giờ, lưu dưới dạng ISO UTC và xuất chuỗi có hậu tố `Z`.

Nếu nghiệp vụ là “giao hàng ngày 20 theo giờ địa phương”, có thể cần `date` hoặc cả múi giờ địa phương, không nên ép thành “nửa đêm UTC” rồi coi là tương đương. Kiểu miền phải bám nghĩa nghiệp vụ, sau đó mới chọn biểu diễn DB và API.

### 8.4. Tên và cấu trúc không cần giống nhau

Cơ sở dữ liệu có thể lưu `first_name`, `last_name`, trong khi API trả `display_name` đã tính. Một API danh sách đơn chỉ cần mã, tổng và trạng thái, không cần dựng đầy đủ mọi dòng hàng của mô hình miền.

Đường đọc có thể dùng projection riêng, tức cấu trúc dữ liệu chỉ chứa những cột phục vụ một màn hình hoặc báo cáo. Không bắt buộc mọi truy vấn chỉ để hiển thị phải khôi phục toàn bộ aggregate. Tuy nhiên, vẫn cần phân quyền và bộ chọn trường đầu ra; projection không phải lối tắt bỏ qua an toàn dữ liệu.

### 8.5. ORM không xóa ranh giới

Một lớp ORM mô tả cách đối tượng gắn với bảng, session, lazy loading và thao tác ghi. Có thể dùng nó đồng thời làm mô hình miền trong một ứng dụng CRUD đơn giản, nhưng đó là lựa chọn có chi phí:

- Kiểm thử miền có thể bị kéo theo session và DB.
- Đọc một thuộc tính quan hệ có thể phát sinh truy vấn.
- Tuần tự hóa sau khi đóng session có thể không còn dữ liệu cần thiết.
- Đổi schema dễ làm đổi hành vi của những phần đang phụ thuộc trực tiếp vào ORM.

Vì vậy, “một lớp ORM cho mọi nơi” không phải mặc định an toàn, và “luôn tạo ba lớp cho mọi bảng” cũng không phải quy tắc bắt buộc.

## 9. Chọn mức tách mô hình phù hợp với ứng dụng

### 9.1. Khi có thể dùng chung một phần

Một công cụ quản trị nội bộ chỉ có vài thao tác CRUD, ít quy tắc nghiệp vụ và không công bố schema ra bên ngoài có thể dùng ORM model làm điểm khởi đầu. Vẫn nên giữ DTO đầu vào và đầu ra riêng khi có trường chỉ đọc, trường nhạy cảm hoặc các quyền ghi khác nhau.

Một CLI xử lý dữ liệu nhỏ có thể không cần repository interface ngay. Vẫn cần một nơi rõ ràng chuyển chuỗi nhập thành giá trị nghiệp vụ, và một nơi chịu trách nhiệm ghi dữ liệu. Tách trách nhiệm không đồng nghĩa phải tạo nhiều thư mục hoặc nhiều tầng hình thức.

### 9.2. Khi việc tách riêng mang lại lợi ích lớn

Nên cân nhắc mô hình miền và mô hình lưu trữ độc lập khi:

- Có nhiều đường vào cùng thao tác nghiệp vụ: HTTP, CLI, hàng đợi.
- Có bất biến và chuyển trạng thái phức tạp.
- Một đối tượng nghiệp vụ được lưu trên nhiều bảng hoặc nhiều nguồn.
- API phải giữ tương thích trong khi schema DB thay đổi thường xuyên.
- Cần kiểm thử nghiệp vụ nhanh mà không tạo cơ sở dữ liệu.
- Có khác biệt lớn giữa trường được lưu và trường được công bố.

Chi phí thực tế là phải viết và duy trì ánh xạ. Có thể giảm mã lặp bằng công cụ, nhưng ánh xạ tự động chỉ nên dùng khi đã xác định rõ ý nghĩa, kiểu, đơn vị và quyền truy cập của từng trường. Trùng tên không đủ để kết luận hai trường tương đương.

### 9.3. Thay đổi ở một ranh giới không nhất thiết kéo theo ranh giới khác

Ví dụ cần đổi cột `created_at` thành số nguyên biểu diễn thời điểm để phục vụ một hệ lưu trữ mới:

- Viết migration và cập nhật bộ đọc/ghi lưu trữ.
- Mô hình miền vẫn có thể giữ `datetime` có múi giờ.
- API vẫn có thể trả chuỗi UTC như trước.

Ngược lại, nếu API mới đổi `items` thành cấu trúc có nhóm hàng, có thể chỉ cần DTO và bộ ánh xạ mới. Không nhất thiết phải đổi ngay bảng `order_lines`.

Nếu nghiệp vụ thay đổi sang cho phép cùng SKU xuất hiện nhiều lần với các lựa chọn khác nhau, đó là thay đổi sâu hơn: phải xem lại định danh dòng hàng, bất biến miền, ràng buộc duy nhất và hợp đồng API. Tách mô hình giúp thấy rõ phạm vi thay đổi, không làm mọi thay đổi tự nhiên trở nên miễn phí.

## 10. Sản phẩm mẫu: tạo, lưu, tải lại và xuất một đơn hàng

**Bối cảnh và đầu vào:** Khách hàng đã xác thực có mã `11111111-1111-4111-8111-111111111111` mua hai `BOOK-PY` và một `NOTE-A5`. Danh mục tin cậy có giá lần lượt `150000` và `30000` VND. Chương trình nhận một chuỗi JSON, tạo DTO, gọi ca sử dụng, lưu SQLite, tải lại miền rồi mã hóa phản hồi. Đây là sản phẩm chạy bằng CLI để kiểm chứng luồng dữ liệu, không phải một máy chủ HTTP đã triển khai xác thực.

**Lắp thành một chương trình hoàn chỉnh:** Tạo file `order_demo.py`, chép nguyên các khối Python tại mục **3.2 → 4.2 → 5.2 → 6.1 → 6.2** theo đúng thứ tự, rồi nối khối dưới đây vào cuối file. Không chép các hàng rào Markdown hoặc khối JSON/SQL riêng vào mã Python. Các định nghĩa đã có cung cấp đủ miền, DTO, repository, ca sử dụng và bộ ánh xạ; khối dưới cung cấp schema, đầu vào, điểm chạy và kiểm chứng đầu-cuối. Chạy bằng `python order_demo.py` với Python 3.10 trở lên; không cần cài gói bên ngoài.

```python
import json


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE orders (
    id TEXT PRIMARY KEY NOT NULL,
    customer_id TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (currency = 'VND'),
    created_at TEXT NOT NULL
);
CREATE TABLE order_lines (
    order_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, position),
    UNIQUE (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES orders(id)
);
"""


def main() -> None:
    connection = sqlite3.connect(":memory:", isolation_level="DEFERRED")
    try:
        connection.executescript(SCHEMA)
        assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
        repository = SqliteOrderRepository(connection)
        customer_id = UUID("11111111-1111-4111-8111-111111111111")
        catalog = {"BOOK-PY": 150000, "NOTE-A5": 30000}
        raw_json = (
            '{"items": [{"sku": "BOOK-PY", "quantity": 2}, '
            '{"sku": "NOTE-A5", "quantity": 1}]}'
        )

        request = parse_create_order(json.loads(raw_json))
        order = place_order(
            request,
            customer_id=customer_id,
            catalog_prices=catalog,
            repository=repository,
        )
        catalog["BOOK-PY"] = 170000
        restored = load_order(connection, order.id)
        assert restored == order
        assert restored is not None
        response = order_to_response(restored)
        assert response["total_minor"] == 330000
        assert set(response) == {
            "id", "currency", "created_at", "items", "total_minor"
        }
        print(json.dumps(response, ensure_ascii=False, indent=2))

        tampered = {
            "items": [
                {"sku": "BOOK-PY", "quantity": 2, "unit_price_minor": 1}
            ]
        }
        try:
            parse_create_order(tampered)
        except InputError:
            print("Từ chối trường giá do máy khách gửi")
        else:
            raise AssertionError("Đầu vào vượt quyền phải bị từ chối")

        unknown = parse_create_order(
            {"items": [{"sku": "UNKNOWN", "quantity": 1}]}
        )
        try:
            place_order(
                unknown,
                customer_id=customer_id,
                catalog_prices=catalog,
                repository=repository,
            )
        except DomainError:
            print("Từ chối SKU không còn được bán")
        else:
            raise AssertionError("SKU không tồn tại phải bị từ chối")

        order_count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        line_count = connection.execute("SELECT COUNT(*) FROM order_lines").fetchone()[0]
        assert (order_count, line_count) == (1, 2)
        print(f"Đã lưu: {order_count} đơn, {line_count} dòng, tổng 330000 VND")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
```

**Đầu ra hoàn chỉnh cần nghiệm thu:** JSON có đúng năm trường gốc `id`, `currency`, `created_at`, `items`, `total_minor`. `id` là UUID do máy chủ tạo nên thay đổi giữa các lần chạy; `created_at` là thời điểm chạy ở UTC, kết thúc bằng `Z`. Hai phần tử `items` theo thứ tự là `BOOK-PY` với số lượng `2`, đơn giá `150000`, thành tiền `300000`; `NOTE-A5` với số lượng `1`, đơn giá `30000`, thành tiền `30000`. `currency` là `VND`, `total_minor` là `330000`, không có `customer_id`. Sau JSON là ba dòng xác nhận từ chối giá tự gửi, từ chối SKU không bán và đã lưu một đơn với hai dòng. Các `assert` là điều kiện tự đối chiếu của bản minh họa, không thay thế xử lý lỗi vận hành hay bộ kiểm thử của ứng dụng thực tế.

**Phân tích thiết kế:**

1. **Giá và danh tính đi ngoài body:** DTO chỉ nhận lựa chọn mua; ca sử dụng lấy danh tính đã xác thực và giá máy chủ. Máy khách không thể tự chọn chủ đơn hoặc áp giá thấp hơn.
2. **Miền chứa giá chụp lại:** Thay giá danh mục thành `170000` sau khi lưu không làm tổng đổi thành `370000`. Đơn đã lưu giữ nghĩa lịch sử thay vì phụ thuộc một lần tra giá mới.
3. **Repository sở hữu transaction trong phạm vi ví dụ:** Cả hàng đơn và các dòng được lưu cùng nhau; bộ ánh xạ chỉ tạo phản hồi sau khi `place_order` lưu thành công. Kết nối được đóng trong `finally`, không nhầm context manager transaction với quản lý vòng đời kết nối.
4. **Ánh xạ đầu ra chủ động và kiểm chứng round-trip:** So sánh `restored == order` bảo vệ UUID, thời gian, thứ tự và giá dòng; kiểm tra tập khóa phản hồi ngăn vô tình mở rộng hợp đồng khi miền thay đổi.

**Nhánh ngoại lệ và giới hạn:** Trường giá lạ bị `InputError` chặn tại DTO, còn SKU không được bán bị `DomainError` chặn ở ca sử dụng trước khi repository ghi. Cả hai nhánh phải giữ số bản ghi là `(1, 2)`. Một SKU lặp hai lần sẽ bị bất biến của `Order` từ chối, không tự gộp số lượng; nếu muốn gộp phải đổi chính sách rõ ràng. Ví dụ chưa cài phân quyền HTTP, kiểm soát tồn kho hay chống gửi trùng, vì vậy không được coi đây là dịch vụ bán hàng hoàn chỉnh để đưa thẳng lên production.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng nguyên ORM model để nhận body và trả JSON | Lẫn quyền ghi, schema DB và hợp đồng công khai; thêm cột nội bộ có thể mở quyền sửa hoặc làm lộ dữ liệu | Sai: `Model(**payload)` với mọi khóa. Đúng: DTO chỉ nhận `items`, bộ phản hồi chỉ chọn năm trường đã công bố. |
| Chỉ kiểm tra số lượng trong route HTTP | CLI hoặc worker bỏ qua route và tạo được dòng âm; type hint không tự bảo vệ bất biến | Giữ kiểm tra cấu trúc ở DTO, kiểm tra `type(quantity) is int` và `quantity > 0` trong miền, bổ sung `CHECK` ở DB. |
| Tin `unit_price_minor` hoặc `customer_id` do máy khách gửi | Dữ liệu đúng kiểu vẫn có thể vượt quyền, làm sai giá hoặc gán đơn cho người khác | Từ chối trường lạ; truyền danh tính từ tầng xác thực và tra giá từ danh mục đáng tin trong ca sử dụng. |
| Mỗi lần đọc đơn lại lấy giá danh mục hiện tại | Không lưu snapshot nên tổng đơn cũ biến đổi theo giá mới | Lưu đơn giá tại thời điểm đặt trong `order_lines`; tính tổng từ các dòng đã lưu, không join giá mới để tái định giá đơn cũ. |
| Commit hàng `orders` trước, commit từng dòng sau | Một lỗi giữa chừng để lại đơn dở dang hoặc chỉ một phần dòng hàng | Dùng một transaction cho lần tạo đơn; với nhiều repository, để Unit of Work điều phối thay vì commit riêng lẻ. |
| Dùng `isinstance(value, int)` rồi chấp nhận `True` là số lượng | `bool` là lớp con của `int`; giá trị logic vô tình đi qua kiểm tra số nguyên | Với hợp đồng này, dùng `type(value) is int`, từ chối cả `true` JSON và chuỗi `"2"` thay vì ép kiểu âm thầm. |
| Lưu thời gian không múi giờ hoặc đưa UUID trực tiếp vào bộ mã hóa JSON mặc định | Mất nghĩa thời điểm tuyệt đối; đối tượng Python không tự trở thành biểu diễn giao tiếp đúng | Kiểm tra `utcoffset()`, lưu ISO UTC, xuất `Z`; chuyển UUID bằng `str()` và dùng bộ mã hóa JSON, không ghép JSON bằng tay. |

## Bài thực hành

Năm bài độc lập dưới đây đi từ xác định ranh giới đến thiết kế kiểm thử tổng hợp, không yêu cầu khởi chạy framework web. Mỗi bài dùng một bộ dữ liệu hoặc kết nối mới; không cộng dồn kết quả của bài khác.

### Bài 1. Máy khách gửi giá rẻ hơn

```json
{
  "items": [
    {"sku": "BOOK-PY", "quantity": 2, "unit_price_minor": 1}
  ]
}
```

**Dữ kiện:** Dùng đúng parser và chính sách từ chối trường lạ của bài; danh mục máy chủ có `BOOK-PY = 150000`, DB ban đầu rỗng. **Đầu ra cần nộp:** Một bảng xác định tầng chặn, loại lỗi, số đơn được ghi; sau đó sửa body thành hợp lệ và tính tổng hai cuốn sách. Giải thích nguồn giá của lần tạo thành công.

### Bài 2. Worker nền không đi qua HTTP

Một worker gọi `OrderLine(sku="BOOK-PY", quantity=-2, unit_price_minor=150000)`.

**Dữ kiện:** Worker tạo trực tiếp đối tượng miền, không qua parser; thử thêm hai đầu vào `quantity=True` và `quantity=2` với cùng SKU và giá. **Đầu ra cần nộp:** Bảng ba hàng ghi kết quả tạo đối tượng hoặc loại lỗi và lý do; chỉ rõ kiểm tra phải đặt ở đâu để các đường vào khác nhau đều được bảo vệ.

### Bài 3. Giá danh mục thay đổi

Đơn đã tạo có hai cuốn `BOOK-PY`, đơn giá chụp lại là `150000`. Ngày hôm sau giá danh mục tăng thành `170000`.

**Dữ kiện:** Chỉ có hai cuốn sách trong đơn này, không có `NOTE-A5`. **Đầu ra cần nộp:** Tổng đơn cũ, tổng một đơn mới có cùng số lượng và hai assertion mô tả cách chứng minh `load_order` không tái định giá đơn cũ. Nêu trường lưu trữ quyết định kết quả.

### Bài 4. Ghi dòng hàng thất bại

Hàng `orders` đã được insert nhưng một dòng hàng vi phạm ràng buộc lưu trữ.

**Dữ kiện:** Tạo DB trong bộ nhớ bằng schema sản phẩm mẫu, kết nối có `isolation_level="DEFERRED"`. Trước khi tạo đơn hai `BOOK-PY` và một `NOTE-A5`, cài trigger thử nghiệm sau để mô phỏng lỗi lúc ghi dòng thứ hai, dù mô hình miền hợp lệ:

```sql
CREATE TEMP TRIGGER reject_note
BEFORE INSERT ON order_lines
WHEN NEW.sku = 'NOTE-A5'
BEGIN
    SELECT RAISE(ABORT, 'simulated storage failure');
END;
```

**Đầu ra cần nộp:** Bắt `sqlite3.IntegrityError` ở tầng gọi, kiểm tra số hàng trong từng bảng sau lỗi và viết kết luận đạt/không đạt về tính nguyên tử. Nêu vì sao trường hợp này không thể chỉ thử bằng `quantity=-1` ở parser và vì sao không được trả phản hồi thành công trước khi lưu xong.

### Bài 5. Thêm trường quản trị

Nhóm phát triển thêm `internal_review_note` vào bảng đơn hàng.

**Dữ kiện:** API khách hàng vẫn giữ hợp đồng hiện tại; chỉ nhân viên được đọc ghi chú nội bộ và chưa có API quản trị mới. **Đầu ra cần nộp:** Liệt kê tập trường được nhận ở cấp body và từng dòng hàng, tập trường gốc được trả, hai kiểm tra chống lộ trường, cùng kế hoạch ba bước thay đổi lưu trữ mà không làm đổi hợp đồng khách hàng. Không giả định thêm cột đồng nghĩa cấp quyền.

Có thể tổ chức kiểm thử theo ranh giới:

| Nhóm kiểm thử | Ví dụ điều cần chứng minh |
| --- | --- |
| DTO | Thiếu `items`, có trường lạ, `quantity=true`, `quantity="2"` đều bị xử lý đúng hợp đồng |
| Miền | Dòng âm bị từ chối, đơn rỗng bị từ chối, SKU lặp bị từ chối, tổng tính đúng |
| Ánh xạ lưu trữ | Lưu rồi tải lại giữ UUID, thứ tự dòng, giá chụp lại và thời điểm tương đương |
| Transaction | Không có đơn dở dang khi một lệnh ghi thất bại |
| Hợp đồng phản hồi | Đúng định dạng thời gian, đúng đơn vị tiền, không xuất trường nội bộ |
| Phân quyền | Người dùng không đọc được đơn chỉ vì đoán đúng mã |

Khi kiểm tra lưu rồi tải lại, nên so sánh ý nghĩa dữ liệu thay vì ép mọi biểu diễn giống từng ký tự. Hai thời điểm có độ lệch múi giờ khác nhau có thể là cùng một thời điểm; tên cột trong DB cũng không cần giống tên trường JSON.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** DTO chặn `unit_price_minor` bằng `InputError`; chưa gọi ca sử dụng nên DB có `0` đơn. Body sửa thành `{"items": [{"sku": "BOOK-PY", "quantity": 2}]}` cho tổng `300000` VND theo giá máy chủ. Nếu một giao diện khác cho phép gửi giá đề nghị, ca sử dụng vẫn phải áp dụng chính sách định giá riêng; trong ví dụ này giá không bao giờ lấy từ body.
2. **Bài 2:** `-2` gây `DomainError` vì không dương; `True` cũng gây `DomainError` vì không có kiểu chính xác là `int`; `2` tạo được dòng hợp lệ có thành tiền `300000`. Nếu chỉ DTO HTTP kiểm tra thì worker có thể tạo dữ liệu sai, nên miền phải bảo vệ bất biến bất kể nguồn gọi. Ràng buộc DB là lớp bảo vệ tiếp theo, không thay thế miền.
3. **Bài 3:** Đơn cũ là `300000`, đơn mới là `340000`. Hai kiểm chứng có thể là `assert restored.lines[0].unit_price_minor == 150000` và `assert restored.total_minor == 300000` sau khi danh mục đổi giá. Trường quyết định là `order_lines.unit_price_minor`; tải lại bằng giá danh mục hiện tại làm sai nghĩa lịch sử của đơn.
4. **Bài 4:** Sau khi bắt `sqlite3.IntegrityError`, `SELECT COUNT(*) FROM orders` và `SELECT COUNT(*) FROM order_lines` đều phải trả `0`. Trigger chỉ hủy câu lệnh lỗi, còn context manager `with connection` trong `save_order` nhận exception và rollback toàn bộ transaction, gồm hàng đơn và dòng sách đã ghi. Dùng số lượng âm chỉ chứng minh parser hoặc miền từ chối trước khi ghi, không chứng minh rollback khi DB lỗi giữa chừng. Chỉ báo thành công sau khi transaction lưu đã hoàn tất.
5. **Bài 5:** Body chỉ nhận `items`; mỗi dòng chỉ nhận `sku`, `quantity`. Phản hồi gốc chỉ có `id`, `currency`, `created_at`, `items`, `total_minor`. Kiểm tra `assert "internal_review_note" not in response` và `assert "customer_id" not in response`, kèm kiểm tra chính xác tập khóa như sản phẩm mẫu, để khóa không mong muốn không lọt ra. Kế hoạch: (a) migration thêm cột nội bộ với chính sách quyền truy cập; (b) cập nhật ánh xạ lưu trữ khi có nhu cầu, giữ bộ chọn trường phản hồi khách hàng; (c) chạy lại kiểm thử hợp đồng và phân quyền. Chỉ thiết kế DTO/API quản trị riêng nếu sau này có yêu cầu đã được cấp quyền. Thêm cột không phải hành động cấp quyền cho khách hàng.

</details>

## Câu hỏi tự kiểm tra

1. Một lớp có hậu tố `Model` và type hint đầy đủ đã đủ chứng minh nó là mô hình miền có xác thực chưa? Vì sao?
2. Tại sao kiểm tra số lượng ở DTO, miền và DB không nhất thiết là sao chép thừa, trong khi sao chép phép tính tiền dài ở ba nơi lại rủi ro?
3. Với PATCH ghi chú giao hàng, `{}` và `{"delivery_note": null}` có thể mang hai ý nghĩa nào? Một thuộc tính mặc định `None` làm mất thông tin gì?
4. Một `customer_id` đúng định dạng UUID đã đủ để cho phép đọc đơn hàng chưa? Cần kiểm tra thêm điều gì và ở ranh giới nào?
5. Khi nào dùng ORM model làm một phần mô hình miền có thể chấp nhận được, và dấu hiệu nào cho thấy nên tách riêng?
6. API danh sách đơn có bắt buộc khôi phục toàn bộ `Order` và mọi dòng hàng không? Nếu dùng projection, những trách nhiệm nào vẫn phải giữ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Chưa. Vai trò phụ thuộc trách nhiệm, bất biến và hành vi của lớp, không phụ thuộc tên; type hint và `dataclass` không tự kiểm tra dữ liệu lúc chạy. Cần kiểm tra hoặc cơ chế dựng đối tượng bảo đảm trạng thái hợp lệ.
2. **Câu 2:** Mỗi ranh giới bảo vệ một đường lỗi khác: DTO báo lỗi gần người gọi, miền bảo vệ CLI/worker, DB bảo vệ dữ liệu và các lần ghi đồng thời. Một phép tính nghiệp vụ phức tạp nên có một nguồn dùng lại để tránh ba phiên bản chính sách cho ra ba kết quả khác nhau.
3. **Câu 3:** Theo quy ước minh họa, không gửi trường nghĩa là giữ nguyên, gửi `null` nghĩa là xóa ghi chú. Mặc định `None` có thể gộp hai trạng thái thành một; cần sentinel hoặc thông tin tập trường đã gửi để giữ ý định cập nhật.
4. **Câu 4:** Chưa. UUID hợp lệ chỉ chứng minh định dạng, không chứng minh quyền. Tầng xác thực nhận diện người gọi; chính sách ứng dụng kiểm tra họ có được đọc đơn cụ thể hay không trước khi dữ liệu được xuất qua bộ phản hồi.
5. **Câu 5:** CRUD nội bộ ít quy tắc có thể dùng chung một phần để giảm chi phí ánh xạ, nhưng vẫn phải chọn trường được ghi và trả. Nhiều đường vào, bất biến phức tạp, kiểm thử bị phụ thuộc session hoặc DB/API thay đổi độc lập là dấu hiệu nên tách miền khỏi ORM.
6. **Câu 6:** Không bắt buộc. Projection có thể chỉ đọc mã, tổng và trạng thái để tránh tải dư dữ liệu; nó vẫn phải kiểm tra quyền và chỉ công bố trường được phép. Tối ưu đường đọc không cho phép bỏ qua an toàn dữ liệu hoặc tự định nghĩa lại phép tính nghiệp vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi trường trong yêu cầu, miền và DB có chủ sở hữu, ý nghĩa, kiểu và đơn vị được ghi rõ; không ánh xạ chỉ vì trùng tên.
- [ ] DTO chỉ nhận `items` và cặp `sku`, `quantity`; thử trường lạ, thiếu trường, danh sách rỗng và vượt 50 dòng cho kết quả đúng hợp đồng.
- [ ] Cả DTO và miền từ chối số lượng âm, `True` và chuỗi `"2"`; miền từ chối đơn rỗng và SKU trùng ngay cả khi gọi không qua HTTP.
- [ ] Danh tính khách hàng và giá dùng để tạo đơn đến từ nguồn tin cậy; người gọi không đọc được đơn của người khác chỉ nhờ biết mã.
- [ ] Giá chụp lại và tổng đơn cũ giữ nguyên sau khi đổi danh mục; thử round-trip lưu/tải lại với nhiều dòng hàng.
- [ ] Mỗi kết nối SQLite bật khóa ngoại trước transaction; schema giữ `CHECK`, `UNIQUE` và khóa ngoại cần thiết.
- [ ] Lỗi ghi dòng thứ hai làm cả hai bảng không có dữ liệu của lần tạo thất bại; không commit riêng từng dòng hoặc báo thành công sớm.
- [ ] Bộ ánh xạ giữ thứ tự dòng bằng `ORDER BY position`, chuyển UUID thành chuỗi và chuẩn hóa thời gian có múi giờ sang UTC.
- [ ] Phản hồi có đúng tập trường công bố, không có `customer_id` hoặc ghi chú nội bộ; lỗi SQL không bị trả nguyên văn cho máy khách.
- [ ] Nếu có PATCH, bộ kiểm thử phân biệt bỏ qua trường, `null` và giá trị mới; migration lưu trữ không vô tình đổi hợp đồng API.

## Kết luận

Mô hình miền bảo vệ ý nghĩa nghiệp vụ. Mô hình lưu trữ bảo vệ cách dữ liệu được ghi và truy vấn. Mô hình API bảo vệ hợp đồng với bên gọi. Cùng mô tả một đối tượng không có nghĩa ba mô hình phải dùng chung lớp, kiểu hoặc tập trường.

Trong ứng dụng Python, cách khởi đầu thực dụng là chọn rõ trường được nhận, giữ bất biến ở nơi mọi đường gọi đều dùng được, lưu dữ liệu trong transaction phù hợp và chọn trường trả ra một cách chủ động. Chỉ tăng số lớp và mức trừu tượng khi sự khác biệt giữa các trách nhiệm thực sự cần nó.

## Tài liệu tham khảo

1. [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu lớp dữ liệu, `__post_init__` và giới hạn của `frozen=True` khi xây dựng đối tượng miền và DTO.
2. [Python — `sqlite3`](https://docs.python.org/3/library/sqlite3.html): Tra cứu placeholder, quản lý transaction, context manager kết nối và chuyển dữ liệu giữa Python với SQLite.
3. [Python — `datetime`](https://docs.python.org/3/library/datetime.html): Tra cứu thời gian aware/naive, UTC và phép chuyển đổi thời gian dùng tại ranh giới miền, DB và JSON.
4. [OWASP — Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html): Tra cứu nguy cơ gán thuộc tính ngoài quyền và cách dùng DTO hoặc danh sách trường được phép để bảo vệ đầu vào API.
