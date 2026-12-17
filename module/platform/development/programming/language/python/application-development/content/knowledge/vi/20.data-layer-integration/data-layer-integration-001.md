# Chọn SQL trực tiếp, query builder hoặc ORM theo trường hợp sử dụng và phạm vi bảo trì

> **Trọng tâm bài học:** Chọn mức trừu tượng dữ liệu theo hình dạng truy vấn, nhu cầu quản lý thực thể và khả năng bảo trì của nhóm, không theo nhãn CLI hay web. **Nguyên tắc cốt lõi:** Dù dùng SQL trực tiếp, query builder hay ORM, ứng dụng vẫn phải kiểm soát tham số, quyền truy cập, ranh giới giao dịch và SQL thực sự phát sinh.

## Mục tiêu học tập

- Phân biệt SQL trực tiếp, query builder và ORM theo cách tạo truy vấn, ánh xạ kết quả và theo dõi thay đổi.
- Chọn cách truy cập dữ liệu cho một luồng đọc hoặc ghi cụ thể và giải thích ít nhất một chi phí bảo trì đi kèm.
- Thiết kế hợp đồng trả DTO, quy tắc bind giá trị và vòng đời connection/session không rò rỉ ra lớp trình bày.
- Kiểm chứng bộ lọc, thứ tự kết quả, đầu vào biên và ranh giới giao dịch bằng các ca kiểm thử có kết quả xác định.
- Nhận diện tải thừa, N+1 và rủi ro trộn SQL với trạng thái ORM để đề xuất cách kiểm soát phù hợp.

Ứng dụng Python cần một lớp dữ liệu dễ hiểu hôm nay và vẫn sửa được khi nghiệp vụ, lược đồ hoặc nhóm phát triển thay đổi. SQL trực tiếp, query builder và ORM đều có thể là lựa chọn tốt. Điểm khác nhau nằm ở phần công việc mà lập trình viên tự kiểm soát và phần công việc được giao cho thư viện.

Bài này tập trung vào cơ sở dữ liệu quan hệ. Mục tiêu là chọn cách truy cập dữ liệu cho một công cụ dòng lệnh, một dịch vụ web hoặc một tác vụ nền, rồi xác định ranh giới để lựa chọn đó không làm chi phí bảo trì tăng ngoài dự kiến. Không có ghi chú chuyên biệt hay dữ liệu tình huống bắt buộc; ví dụ sử dụng dữ liệu giả lập, lưu cục bộ trong bộ nhớ.

## 1. Ba cách tiếp cận thực sự khác nhau ở đâu?

### SQL trực tiếp: viết rõ câu lệnh gửi tới cơ sở dữ liệu

Ứng dụng gọi driver, gửi câu SQL và truyền giá trị qua cơ chế bind parameter của driver. Kết quả thường là hàng dữ liệu, tuple hoặc mapping; ứng dụng tự chuyển thành kiểu dữ liệu cần dùng.

```sql
SELECT id, total_vnd
FROM orders
WHERE customer_id = :customer_id AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Các tên như `:customer_id` là chỗ giữ giá trị trong ví dụ SQLite của bài, không phải cú pháp bind dùng chung cho mọi driver. Khi đổi driver, cần dùng đúng kiểu placeholder mà driver đó hỗ trợ.

Ưu điểm chính là câu truy vấn hiện rõ: có thể đọc phép nối, phép tổng hợp và điều kiện ngay tại nơi định nghĩa. Phần phải tự làm gồm ánh xạ dữ liệu, tổ hợp điều kiện động, quản lý vòng đời kết nối và tổ chức các câu SQL khi số lượng tăng lên.

### Query builder: xây dựng cấu trúc truy vấn bằng API

Query builder biểu diễn bảng, cột, biểu thức và tham số thành cấu trúc dữ liệu rồi biên dịch cấu trúc đó thành SQL cho một hệ quản trị cụ thể. Nó thường phù hợp với truy vấn có nhiều bộ lọc tùy chọn hoặc cấu trúc được tái sử dụng.

Query builder không đồng nghĩa với ORM. Một truy vấn có thể trả về các hàng hoặc một bản chiếu dữ liệu mà không tạo ra đối tượng nghiệp vụ được theo dõi thay đổi. Một số thư viện cung cấp cả builder lẫn ORM trong cùng một bộ công cụ, nhưng đó vẫn là hai mức trừu tượng khác nhau.

### ORM: ánh xạ dữ liệu quan hệ sang đối tượng

ORM ánh xạ bảng và quan hệ sang lớp, thuộc tính và liên kết giữa đối tượng. Tùy thư viện, nó có thể theo dõi thay đổi của đối tượng, điều phối thao tác ghi, lưu bản đồ nhận diện đối tượng trong một session, hoặc cung cấp API truy vấn cùng với model.

ORM phù hợp khi ứng dụng làm việc thường xuyên với thực thể và quan hệ của chúng. Đổi lại, lập trình viên phải hiểu thêm trạng thái đối tượng, cách tải quan hệ, thời điểm phát sinh SQL và thời điểm ghi dữ liệu. Không phải ORM nào cũng có cùng cơ chế session hoặc unit of work; cần kiểm tra mô hình của công cụ thực tế.

| Câu hỏi | SQL trực tiếp | Query builder | ORM |
|---|---|---|---|
| Ta biểu diễn truy vấn bằng gì? | Chuỗi SQL có tham số | Cây biểu thức/API | API truy vấn và model |
| Kết quả thường dùng | Hàng, mapping, DTO | Hàng, mapping, DTO | Thực thể hoặc bản chiếu |
| Ánh xạ quan hệ đối tượng | Tự tổ chức khi cần | Thường không phải nhiệm vụ chính | Là một phần trọng tâm |
| Theo dõi thay đổi đối tượng | Tự làm nếu cần | Thường không tự cung cấp | Có thể có, tùy ORM |
| Kiểm soát SQL cuối cùng | Trực tiếp | Qua biểu thức và trình biên dịch | Qua mapping, truy vấn và chiến lược tải |
| Hiểu SQL có cần không? | Cần | Cần | Vẫn cần |

DTO trong bài là một đối tượng chỉ mang dữ liệu cần trả về, không quản lý kết nối và không tự truy vấn. Nó giúp tách giao diện ứng dụng khỏi kiểu kết quả riêng của driver hoặc ORM.

## 2. Chọn theo đơn vị công việc, không chỉ theo tên dự án

Một dự án không nhất thiết phải dùng cùng một cách cho mọi truy vấn. Hãy bắt đầu từ từng nhóm công việc có đặc điểm giống nhau.

### Công cụ dòng lệnh nhỏ hoặc tác vụ nhập dữ liệu cố định

Giả sử một CLI đọc một tệp dữ liệu nội bộ, kiểm tra rồi ghi vào vài bảng. Luồng xử lý ngắn, câu truy vấn ít thay đổi, người bảo trì quen SQL. SQL trực tiếp thường đủ rõ ràng và có ít lớp cần học.

Tuy nhiên, “CLI” không tự động có nghĩa là “ứng dụng nhỏ”. Một CLI quản lý quy trình phức tạp với nhiều quan hệ, nhiều lệnh chỉnh sửa và vòng đời phát triển dài có thể hưởng lợi từ ORM hoặc builder. Dùng số lượng nghiệp vụ và đặc điểm thay đổi để quyết định, không dùng giao diện dòng lệnh làm tiêu chí duy nhất.

### Màn hình tìm kiếm có nhiều bộ lọc tùy chọn

Một trang quản trị cho phép lọc theo khách hàng, trạng thái, khoảng tiền và thời gian. Nếu tự ghép nhiều mảnh SQL, nhóm phải giữ đồng bộ điều kiện, dấu ngoặc, tham số và thứ tự phân trang. Query builder thường có lợi vì điều kiện trở thành các biểu thức có thể kết hợp.

Builder không tự sửa được một bộ lọc sai nghiệp vụ. Ví dụ, lọc ngày theo múi giờ nào, có bao gồm mốc cuối không và người dùng được xem khách hàng nào vẫn do ứng dụng quyết định.

### Dịch vụ web thao tác nhiều thực thể liên quan

Một nghiệp vụ tạo đơn cần cập nhật đơn, dòng hàng và lịch sử trạng thái trong cùng giao dịch. ORM có thể giảm mã ánh xạ lặp lại và hỗ trợ làm việc với đồ thị đối tượng. Lợi ích rõ hơn khi nhóm hiểu mapping, ranh giới giao dịch và cách tải quan hệ.

Không nên suy ra rằng dùng ORM thì mọi quy tắc nghiệp vụ đã được bảo đảm. Khóa ngoại, ràng buộc duy nhất, kiểm tra dữ liệu và kiểm soát cập nhật đồng thời vẫn cần được thiết kế ở tầng phù hợp.

### Báo cáo hoặc truy vấn phân tích phức tạp

Báo cáo dùng nhiều phép tổng hợp, CTE, hàm cửa sổ hoặc khả năng riêng của một hệ quản trị thường dễ kiểm soát bằng SQL trực tiếp hoặc builder ở mức biểu thức. Việc ép kết quả báo cáo thành một đồ thị thực thể có thể không mang lại lợi ích.

Một phương án hợp lý là ORM cho luồng ghi nghiệp vụ, còn SQL hoặc builder trả DTO cho báo cáo. Cần giữ chung quy ước về quyền truy cập, kiểu dữ liệu và kết nối thay vì tạo hai lớp dữ liệu độc lập, khó đối chiếu.

## 3. Sản phẩm mẫu: một hợp đồng dữ liệu qua ba cách tiếp cận

Một CLI đối soát nội bộ cần liệt kê các đơn đã thanh toán của một khách hàng, có tổng tiền tối thiểu, sắp xếp mới nhất trước và giới hạn số bản ghi. Fixture gồm khách hàng An (`1`), Bình (`2`) và bốn đơn `101`–`104` được khai báo đầy đủ trong mã bên dưới. Lần gọi chính dùng `customer_id=1`, `min_total_vnd=100000`, `limit=20`; đầu ra phải chỉ chứa đơn `101`, không lẫn đơn nháp hoặc đơn của Bình.

Các quy ước được cố định để tránh so sánh ba cách giải ba bài toán khác nhau:

- Tiền lưu bằng số nguyên VND, không dùng số thực để biểu diễn giá trị tiền.
- Trạng thái cần lấy là `paid`.
- `created_at` dùng chuỗi UTC cùng định dạng `YYYY-MM-DDTHH:MM:SSZ` trong fixture; thứ tự từ điển khi đó phù hợp với thứ tự thời gian. Đây không phải hướng dẫn dùng chuỗi tự do thay cho kiểu thời gian ở mọi hệ quản trị.
- Khi hai đơn cùng thời điểm, `id` giảm dần là khóa sắp xếp phụ để kết quả xác định.
- Hàm trả về `OrderSummary`, không trả connection, cursor hoặc một thực thể còn cần truy vấn thêm.
- Ví dụ chỉ biểu diễn điều kiện truy vấn. Trong dịch vụ nhiều người dùng, `customer_id` phải nằm trong phạm vi mà người gọi được phép xem; tham số hóa không thay thế kiểm tra quyền.

### 3.1. SQL trực tiếp với `sqlite3`

Đây là ví dụ Python hoàn chỉnh dùng thư viện chuẩn và SQLite trong bộ nhớ, dành cho Python 3.9 trở lên. Lưu nguyên khối thành `orders_demo.py` rồi chạy `python orders_demo.py` trong môi trường Python của bạn; không cần cài thư viện ngoài, máy chủ cơ sở dữ liệu hoặc dữ liệu thật.

```python
import sqlite3
from contextlib import closing
from dataclasses import dataclass


@dataclass(frozen=True)
class OrderSummary:
    order_id: int
    customer_name: str
    total_vnd: int


def list_paid_orders(
    conn: sqlite3.Connection,
    customer_id: int,
    min_total_vnd: int,
    limit: int = 20,
) -> list[OrderSummary]:
    if customer_id <= 0:
        raise ValueError("customer_id phải dương")
    if min_total_vnd < 0:
        raise ValueError("min_total_vnd không được âm")
    if not 1 <= limit <= 100:
        raise ValueError("limit phải trong khoảng 1..100")

    rows = conn.execute(
        """
        SELECT o.id AS order_id, c.display_name AS customer_name,
               o.total_vnd
        FROM orders AS o
        JOIN customers AS c ON c.id = o.customer_id
        WHERE o.status = :status
          AND o.customer_id = :customer_id
          AND o.total_vnd >= :min_total_vnd
        ORDER BY o.created_at DESC, o.id DESC
        LIMIT :limit
        """,
        {
            "status": "paid",
            "customer_id": customer_id,
            "min_total_vnd": min_total_vnd,
            "limit": limit,
        },
    ).fetchall()
    return [
        OrderSummary(
            order_id=row["order_id"],
            customer_name=row["customer_name"],
            total_vnd=row["total_vnd"],
        )
        for row in rows
    ]


with closing(sqlite3.connect(":memory:")) as conn:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    with conn:
        conn.execute(
            """
            CREATE TABLE customers (
                id INTEGER PRIMARY KEY,
                display_name TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                status TEXT NOT NULL
                    CHECK (status IN ('draft', 'paid', 'shipped', 'cancelled')),
                total_vnd INTEGER NOT NULL CHECK (total_vnd >= 0),
                created_at TEXT NOT NULL
            )
            """
        )
        conn.executemany(
            "INSERT INTO customers (id, display_name) VALUES (?, ?)",
            [(1, "An"), (2, "Bình")],
        )
        conn.executemany(
            """
            INSERT INTO orders
                (id, customer_id, status, total_vnd, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (101, 1, "paid", 150000, "2025-01-01T09:00:00Z"),
                (102, 1, "draft", 50000, "2025-01-02T09:00:00Z"),
                (103, 2, "paid", 250000, "2025-01-03T09:00:00Z"),
                (104, 1, "paid", 75000, "2025-01-04T09:00:00Z"),
            ],
        )

    summaries = list_paid_orders(conn, customer_id=1, min_total_vnd=100000)
    assert summaries == [OrderSummary(101, "An", 150000)]
    print(summaries)
```

Đầu ra hoàn chỉnh của lần gọi chính:

```text
[OrderSummary(order_id=101, customer_name='An', total_vnd=150000)]
```

Hai nhánh biên của cùng hợp đồng: khách hàng `99` chưa có đơn trả `[]`, không phải lỗi truy vấn; còn `limit=0` phát sinh `ValueError("limit phải trong khoảng 1..100")` trước khi gửi SQL. Nhánh thứ nhất biểu diễn kết quả tìm kiếm hợp lệ nhưng rỗng, nhánh thứ hai từ chối đầu vào trái hợp đồng. Không nên bắt cả hai rồi cùng trả danh sách rỗng vì người gọi sẽ không phân biệt được nhập sai với không tìm thấy dữ liệu.

Đoạn mã làm rõ ba ranh giới:

1. Hàm truy vấn nhận connection do bên gọi sở hữu. Nó không tự mở connection mới và không tự commit nghiệp vụ của bên gọi.
2. Câu SQL là cấu trúc cố định; mọi giá trị lọc đều truyền qua tham số.
3. Kết quả được chuyển thành DTO khi connection vẫn còn hiệu lực. Phần gọi không cần biết `sqlite3.Row`.

`with conn:` được dùng để commit hoặc rollback phần ghi của fixture; nó không có nhiệm vụ đóng connection. `closing(...)` xử lý việc đóng connection. Khi dùng driver hoặc pool khác, phải đọc đúng quy tắc vòng đời của công cụ đó, không sao chép giả định từ SQLite.

Ví dụ chủ ý chọn cột rõ ràng thay vì `SELECT *`. Nếu bảng thêm cột, kiểu DTO không tự thay đổi theo một cách ngoài dự kiến. Nếu đổi tên cột đang dùng, bài kiểm thử tích hợp cần phát hiện lỗi tương ứng.

### 3.2. Query builder cho biến thể có bộ lọc tùy chọn

Đoạn dưới là **mã giả minh họa**, không phải API của một thư viện có thể cài rồi chạy. `orders` và `customers` là metadata bảng được định nghĩa trong mã; `Param` biểu diễn một giá trị bind. Mục đích là thấy cấu trúc truy vấn, không học tên hàm của một sản phẩm.

```python
query = Select(
    orders.id.as_("order_id"),
    customers.display_name.as_("customer_name"),
    orders.total_vnd,
).from_(orders).join(customers, orders.customer_id == customers.id)

query = query.where(orders.status == Param("status"))
params = {"status": "paid", "limit": limit}

if customer_id is not None:
    query = query.where(orders.customer_id == Param("customer_id"))
    params["customer_id"] = customer_id

if min_total_vnd is not None:
    query = query.where(orders.total_vnd >= Param("min_total_vnd"))
    params["min_total_vnd"] = min_total_vnd

query = query.order_by(orders.created_at.desc(), orders.id.desc())
query = query.limit(Param("limit"))
rows = connection.execute(query, params).mappings()
summaries = [OrderSummary(**row) for row in rows]
```

Các kiểm tra giá trị đầu vào và kiểm tra quyền vẫn cần có như ở ví dụ SQL. Kiểm tra `is not None` có chủ ý: mức tiền tối thiểu bằng `0` là một bộ lọc hợp lệ, không nên bị bỏ qua vì phép kiểm tra truthy.

Lợi ích của builder xuất hiện khi nhiều điều kiện được kết hợp và tái sử dụng, không phải chỉ vì nó viết được cùng một câu `SELECT`. Trước khi chọn công cụ, nhóm cần biết cách xem SQL được tạo, cách truyền tham số và các phần không được hỗ trợ trên hệ quản trị mục tiêu.

### 3.3. ORM khi ứng dụng đã có model và quan hệ

Đoạn tiếp theo cũng là **mã giả**, nhằm chỉ ra quyết định về tải dữ liệu. Nó giả định `Order.customer` là quan hệ nhiều-đến-một và `unit_of_work()` quản lý vòng đời session theo quy ước của ứng dụng.

```python
with unit_of_work() as uow:
    query = uow.query(Order)
    query = query.where(
        Order.status == "paid",
        Order.customer_id == customer_id,
        Order.total_vnd >= min_total_vnd,
    )
    query = query.load_explicitly(Order.customer)
    query = query.order_by(Order.created_at.desc(), Order.id.desc())
    orders = query.limit(limit).all()

    summaries = [
        OrderSummary(
            order_id=order.id,
            customer_name=order.customer.display_name,
            total_vnd=order.total_vnd,
        )
        for order in orders
    ]
```

`load_explicitly` là tên minh họa cho chiến lược tải quan hệ có chủ đích. Tùy ORM, dữ liệu có thể được lấy bằng phép nối hoặc bằng truy vấn bổ sung theo lô. Không thể nhìn cú pháp ngắn rồi kết luận số câu SQL sẽ bằng một.

Nếu chỉ cần ba cột để hiển thị danh sách, bản chiếu trả DTO từ ORM cũng có thể thích hợp hơn việc tạo toàn bộ thực thể. Nếu nghiệp vụ tiếp tục kiểm tra và sửa nhiều thuộc tính liên quan, model ORM có thể đem lại giá trị lớn hơn. Cần cân nhắc theo công việc thực tế, không coi việc tạo đối tượng là mục tiêu tự thân.

## 4. An toàn và tính đúng không phụ thuộc nhãn công cụ

### Tham số hóa giá trị, giới hạn cấu trúc động

Cả ba lựa chọn đều phải giữ tách biệt cấu trúc truy vấn và dữ liệu. Builder hoặc ORM chỉ giữ được lợi ích này nếu không đưa nội dung bên ngoài vào các đoạn SQL thô mà chúng cho phép nhúng.

Tên bảng, tên cột và chiều sắp xếp thường không được thay thế bằng bind parameter như một giá trị thông thường. Nếu API cho phép chọn kiểu sắp xếp, hãy ánh xạ lựa chọn công khai sang cấu trúc do ứng dụng kiểm soát:

```python
# Các đoạn SQL đều là hằng số do ứng dụng định nghĩa.
ORDER_BY = {
    "newest": "o.created_at DESC, o.id DESC",
    "highest_total": "o.total_vnd DESC, o.id DESC",
}

if sort_key not in ORDER_BY:
    raise ValueError("Kiểu sắp xếp không được hỗ trợ")

order_clause = ORDER_BY[sort_key]
```

Nếu dùng SQL trực tiếp, chỉ phần hằng số đã chọn này được ghép vào vị trí `ORDER BY`; các giá trị lọc vẫn phải bind. Nếu dùng builder hoặc ORM, ánh xạ sang các đối tượng cột và biểu thức sắp xếp tương ứng. Không biến một lựa chọn tên trường từ phía người gọi thành biểu thức SQL tùy ý.

Tham số hóa không thay thế phân quyền. Một câu truy vấn dùng bind đúng vẫn có thể trả nhầm dữ liệu nếu thiếu điều kiện phạm vi khách hàng hoặc đơn vị sở hữu.

### Giao dịch thuộc về nghiệp vụ

Giả sử sau này nghiệp vụ giao hàng cần đổi trạng thái đơn và ghi lịch sử. Hai thao tác phải cùng thành công hoặc cùng rollback. Không để mỗi hàm repository tự commit riêng, vì khi đó thao tác sau thất bại có thể để lại dữ liệu dở dang.

Ví dụ tối giản dưới đây chỉ đổi trạng thái, dùng connection SQLite tương tự phần trước:

```python
class OrderStateConflict(Exception):
    pass


def mark_shipped(conn: sqlite3.Connection, order_id: int) -> None:
    cursor = conn.execute(
        """
        UPDATE orders
        SET status = :new_status
        WHERE id = :order_id AND status = :expected_status
        """,
        {
            "new_status": "shipped",
            "order_id": order_id,
            "expected_status": "paid",
        },
    )
    if cursor.rowcount != 1:
        raise OrderStateConflict("Đơn không ở trạng thái có thể giao")


# Bên gọi chịu trách nhiệm cho ranh giới giao dịch của nghiệp vụ.
with conn:
    mark_shipped(conn, order_id=101)
    # Ghi lịch sử ở đây nếu lược đồ nghiệp vụ có bảng lịch sử.
```

Đoạn này là phần mở rộng, cần đặt bên trong phạm vi connection còn mở của ví dụ hoàn chỉnh. Điều kiện `status = :expected_status` nằm ngay trong câu `UPDATE`, thay vì chỉ đọc trạng thái rồi cập nhật vô điều kiện. Nó tránh ghi chuyển trạng thái này nếu trạng thái đã khác tại thời điểm cập nhật. Trường hợp không tồn tại đơn và trường hợp sai trạng thái đang cùng trả một lỗi nghiệp vụ; nếu cần phân biệt, phải thiết kế thêm theo chính sách quyền và tính nhất quán của ứng dụng.

Với ORM, cơ chế theo dõi thay đổi không mặc nhiên phát hiện mọi cập nhật cạnh tranh. Với builder, việc xây dựng một câu lệnh không tự tạo ra ranh giới giao dịch nhiều bước. Nếu cần khóa, version column hoặc retry, phải thiết kế theo hệ quản trị và nghiệp vụ cụ thể. Với tác vụ nền có thể chạy lại, còn phải xác định thao tác nào cần tính lặp lại an toàn, chẳng hạn bằng khóa duy nhất của yêu cầu xử lý.

## 5. Phạm vi bảo trì: nhìn xa hơn số dòng mã ban đầu

### Thay đổi lược đồ

SQL trực tiếp làm phụ thuộc vào bảng/cột hiện rõ, nhưng việc tìm và sửa có thể tốn công nếu SQL nằm rải rác. Builder gom metadata giúp đổi tên và phát hiện một số lỗi sớm hơn, song không bảo đảm mọi truy vấn vẫn đúng. ORM tập trung mapping, nhưng mapping mới không đồng nghĩa cơ sở dữ liệu đang triển khai đã được thay đổi.

Cả ba đều cần quy trình migration: quản lý phiên bản lược đồ, kiểm tra chuyển đổi dữ liệu và xét tính tương thích giữa phiên bản ứng dụng cũ/mới nếu triển khai cuốn chiếu. Không coi việc tự tạo bảng lúc khởi động là chiến lược nâng cấp lược đồ cho dữ liệu đang vận hành.

### Độ lớn và kinh nghiệm của nhóm

Nhóm quen SQL có thể bảo trì vài truy vấn báo cáo rõ ràng tốt hơn một tầng trừu tượng tự xây phức tạp. Nhóm có nhiều luồng CRUD và đã vận hành ORM ổn định thường không nên tự viết lại mapping chỉ để tránh một dependency.

Một dependency ít hơn chưa chắc là tổng chi phí thấp hơn. Cần tính cả mã nội bộ thay thế thư viện, thời gian hướng dẫn người mới, khả năng kiểm tra lỗi và công sức nâng cấp driver hoặc framework.

### Khả năng quan sát và xử lý sự cố

Trước khi chốt lựa chọn, người bảo trì cần trả lời được:

- Câu SQL thực tế được gửi ở đâu, gồm bao nhiêu câu cho một yêu cầu?
- Phần nào đang chờ kết nối, chờ khóa hoặc thực thi truy vấn?
- Có log được mẫu truy vấn và thời lượng mà không ghi lộ giá trị nhạy cảm không?
- Khi lỗi xảy ra, giao dịch đã rollback và connection có được trả về pool đúng cách không?

Không nên log toàn bộ tham số mặc định chỉ để dễ gỡ lỗi. Chọn mức che dữ liệu phù hợp, vì mã khách hàng, tên, nội dung tìm kiếm hoặc thông tin nghiệp vụ có thể là dữ liệu riêng tư.

### Hệ quản trị và mức độ phụ thuộc

Builder và ORM có thể xử lý khác biệt cú pháp cho một phần thao tác, nhưng không loại bỏ khác biệt về kiểu dữ liệu, `NULL`, đối chiếu chuỗi, khóa, mức cô lập hoặc tính năng riêng. Nếu ứng dụng xác định dùng một hệ quản trị lâu dài, tận dụng tính năng của nó có thể hợp lý. Nếu phải hỗ trợ nhiều hệ, cần thử các luồng quan trọng trên từng hệ thực sự được hỗ trợ.

Không lấy việc một test SQLite chạy qua làm bằng chứng rằng PostgreSQL hoặc MySQL sẽ có hành vi giao dịch và kiểu dữ liệu giống hệt.

## 6. Hiệu năng: đo công việc thật thay vì đo nhãn công cụ

SQL trực tiếp không đương nhiên nhanh hơn ORM; ORM cũng không đương nhiên tạo truy vấn tốt. Các yếu tố thường cần xem trước gồm hình dạng truy vấn, chỉ mục, số lượt trao đổi với cơ sở dữ liệu, lượng dữ liệu trả về và thời gian giữ giao dịch.

### Các vấn đề cần kiểm tra

- **N+1:** lấy danh sách rồi phát sinh thêm truy vấn khi đọc quan hệ ở từng phần tử. Số truy vấn thực tế còn phụ thuộc cache nhận diện và chiến lược tải, nên phải đo thay vì chỉ đoán từ số đối tượng.
- **Tải thừa:** lấy nhiều cột, nhiều quan hệ hoặc toàn bộ kết quả khi chỉ cần một trang nhỏ. SQL trực tiếp dùng `SELECT *` cũng có thể mắc vấn đề này.
- **Phân trang không ổn định:** thiếu khóa sắp xếp phụ khiến bản ghi cùng thời điểm có thứ tự không xác định. Với dữ liệu lớn, cần cân nhắc phân trang theo khóa tiếp nối thay vì luôn dùng offset lớn.
- **Giao dịch quá dài:** gọi mạng hoặc xử lý tệp lâu trong khi còn giữ connection/giao dịch có thể làm tăng tranh chấp và cạn pool.
- **Chi phí vật thể hóa:** tạo và theo dõi hàng nghìn thực thể khi chỉ cần số tổng hợp làm tăng công việc ở tầng Python. Bản chiếu hoặc tổng hợp tại cơ sở dữ liệu có thể phù hợp hơn.

Một chỉ mục ứng viên cho truy vấn minh họa có thể bắt đầu bằng các cột lọc bằng nhau, rồi xét các cột sắp xếp. Tuy nhiên, điều kiện khoảng tiền, phân bố trạng thái và nhu cầu truy vấn khác có thể làm lựa chọn tối ưu thay đổi. Cần xem kế hoạch thực thi trên dữ liệu đại diện trước khi thêm chỉ mục; mỗi chỉ mục cũng làm tăng chi phí ghi và dung lượng.

Trong dịch vụ ASGI, dùng API bất đồng bộ cần cả đường truy cập dữ liệu phù hợp, không chỉ thay một hàm thành `async def`. Driver đồng bộ vẫn có thể chặn luồng thực thi nếu gọi trực tiếp trong event loop. Trong WSGI hoặc tác vụ nền, lựa chọn đồng bộ vẫn có thể phù hợp. Đây là trục quyết định riêng với SQL/builder/ORM: cả ba cách đều cần chiến lược kết nối và cạnh tranh đúng với môi trường chạy.

## 7. Ma trận quyết định có điều kiện

| Đặc điểm công việc | Điểm khởi đầu hợp lý | Điều cần xác minh trước khi chốt |
|---|---|---|
| Ít truy vấn cố định, nhóm đọc SQL tốt | SQL trực tiếp | SQL được tổ chức ở đâu, ai quản lý giao dịch và mapping? |
| Nhiều bộ lọc tùy chọn và tổ hợp truy vấn | Query builder | Biểu thức dễ đọc không, có xem được SQL cuối và giữ bind an toàn không? |
| Nhiều thực thể, quan hệ và luồng sửa dữ liệu | ORM | Nhóm hiểu session, cách tải quan hệ và cập nhật cạnh tranh chưa? |
| Báo cáo thiên về tổng hợp, ít cần thực thể | SQL hoặc builder trả DTO | Có đo kế hoạch thực thi và lượng dữ liệu trả về không? |
| Đang có ORM ổn định nhưng một truy vấn đặc thù khó biểu đạt | Kết hợp có giới hạn | Cách dùng SQL bổ sung có chung transaction và kiểu dữ liệu không? |
| Cần hỗ trợ nhiều hệ quản trị | Builder/ORM có thể giảm một phần công việc | Những tính năng nào thực sự portable và được test trên từng hệ? |

Ma trận là điểm khởi đầu, không phải phép bỏ phiếu theo số ô. Một yêu cầu bắt buộc, chẳng hạn hỗ trợ một thao tác riêng của hệ quản trị, có thể quan trọng hơn nhiều lợi ích nhỏ về cú pháp.

Một quy trình chọn ngắn gọn:

1. Liệt kê các luồng đọc/ghi đại diện, gồm cả luồng khó nhất và luồng thường xuyên nhất.
2. Xác định dữ liệu cần trả: hàng dữ liệu, DTO hay đồ thị thực thể có thay đổi.
3. Xác định ai sở hữu connection/session và ranh giới giao dịch.
4. Thử biểu đạt một truy vấn đại diện và một thao tác ghi nhiều bước bằng lựa chọn dự kiến.
5. Xem SQL phát sinh, cách kiểm thử, xử lý lỗi và chi phí hướng dẫn người bảo trì mới.
6. Ghi lại lựa chọn mặc định, trường hợp được ngoại lệ và bằng chứng để đánh giá lại.

Không nên xây một framework repository tổng quát chỉ để che toàn bộ SQL trước khi biết các thao tác thực tế. Một hàm có tên theo nhu cầu, chẳng hạn `list_paid_orders(...)`, thường diễn đạt hợp đồng tốt hơn một API nhận mọi tên bảng, mọi điều kiện và mọi kiểu kết quả.

## 8. Kết hợp các cách mà không làm lớp dữ liệu rối hơn

Kết hợp có ích khi ranh giới rõ. Ví dụ:

```mermaid
flowchart TD
    CLI["CLI"] --> APP["Dịch vụ ứng dụng: kiểm tra quyền và điều phối"]
    API["API"] --> APP
    TASK["Tác vụ nền"] --> APP
    APP --> UOW["Phạm vi giao dịch và connection/session"]
    UOW --> WRITE["Repository ORM: tạo và thay đổi thực thể"]
    UOW --> READ["SQL hoặc builder: truy vấn trả DTO"]
    WRITE --> DB["Cơ sở dữ liệu"]
    READ --> DB
```

Cần quy định ít nhất các điểm sau:

- Mặc định chọn cách nào, ngoại lệ nào được chấp nhận và ai xem xét ngoại lệ.
- Không mở một connection riêng giữa một nghiệp vụ đang cần cùng giao dịch.
- Không trả cursor hoặc đối tượng cần lazy-load ra khỏi phạm vi kết nối/session.
- Không chia sẻ một connection/session có trạng thái cho các yêu cầu hoặc tác vụ đồng thời trái với quy tắc của thư viện.
- Chuyển lỗi ràng buộc dữ liệu sang lỗi ứng dụng tại một ranh giới đã thống nhất; không nuốt lỗi và tiếp tục dùng giao dịch đã hỏng.
- Quản lý migration, timeout, pool, log và thông tin xác thực bằng một bộ quy ước thống nhất.

Nếu dùng SQL trực tiếp để cập nhật dữ liệu mà session ORM đã tải, các đối tượng trong bộ nhớ có thể trở nên cũ. Ngược lại, thay đổi ORM chưa được flush có thể chưa hiện diện với câu SQL gửi thủ công. Phải dùng cơ chế flush, refresh/expire hoặc tách phạm vi theo tài liệu thư viện; không giả định hai đường truy cập tự đồng bộ trạng thái với nhau chỉ vì cùng một cơ sở dữ liệu.

## 9. Kiểm thử lựa chọn bằng hợp đồng hành vi

Không cần viết một bộ test riêng hoàn toàn khác cho mỗi công nghệ. Trước tiên xác định hợp đồng của thao tác dữ liệu, sau đó kiểm tra trên triển khai đã chọn.

Với fixture của bài, các kết quả mong đợi gồm:

| Đầu vào | Kết quả mong đợi |
|---|---|
| Khách hàng `1`, tối thiểu `100000` | Chỉ đơn `101` |
| Khách hàng `1`, tối thiểu `0` | Đơn `104` rồi `101`; không có đơn nháp `102` |
| Khách hàng `2`, tối thiểu `0` | Chỉ đơn `103` |
| Khách hàng chưa có trong fixture, tối thiểu `0` | Danh sách rỗng |
| `limit` bằng `0` hoặc vượt `100` | Lỗi kiểm tra đầu vào |

Các nhóm test quan trọng khác:

- Thêm hai đơn cùng `created_at` để xác nhận khóa phụ `id DESC`.
- Thao tác ghi gồm nhiều bước có rollback toàn bộ khi bước sau thất bại.
- Chuyển trạng thái không phù hợp không ghi đè dữ liệu hiện có.
- Các tham số lọc thực sự được bind, còn trường sắp xếp chỉ nhận các lựa chọn đã định nghĩa.
- Một danh sách có quan hệ không âm thầm tăng số truy vấn theo từng bản ghi ngoài dự kiến.
- Bản migration chạy trên lược đồ và dữ liệu đại diện, không chỉ trên cơ sở dữ liệu trống.

Unit test có thể kiểm tra quy tắc nghiệp vụ bằng đối tượng giả, nhưng mock một repository không chứng minh câu SQL hợp lệ hoặc giao dịch rollback đúng. Những điều đó cần test tích hợp với cơ sở dữ liệu. Khi có yêu cầu về đồng thời, khóa hoặc kiểu dữ liệu riêng, dùng hệ quản trị mục tiêu để kiểm tra hành vi tương ứng.

Không nên buộc mọi test vào một chuỗi SQL do ORM sinh ra nếu hợp đồng chỉ yêu cầu kết quả đúng. Chỉ kiểm tra chi tiết SQL hoặc số truy vấn ở những điểm mà chính chi tiết đó là yêu cầu cần giữ, để test không vỡ vì thay đổi biểu diễn vô hại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghép giá trị tìm kiếm trực tiếp vào chuỗi SQL | Dữ liệu bị trộn với cấu trúc câu lệnh; ký tự đặc biệt có thể làm sai truy vấn hoặc tạo lỗ hổng | Giữ cấu trúc cố định, truyền `customer_id`, trạng thái và mức tiền qua tham số đúng kiểu placeholder của driver; không tự thêm dấu nháy quanh placeholder |
| Bind tên cột bằng `ORDER BY :column` rồi cho rằng đã sắp xếp theo cột đó | Bind thông thường biểu diễn giá trị, không biểu diễn định danh; có thể chỉ sắp theo hằng số hoặc gây lỗi | Ánh xạ khóa công khai như `newest` sang cột/biểu thức cố định của ứng dụng; từ chối khóa ngoài danh sách cho phép |
| Mỗi repository tự commit sau một thao tác ghi | Một nghiệp vụ bị tách thành nhiều giao dịch; bước đầu đã lưu dù bước sau lỗi | Đưa commit/rollback lên dịch vụ ứng dụng hoặc unit of work; test lỗi ở bước ghi lịch sử và xác nhận mọi thay đổi đều rollback |
| Đọc thuộc tính quan hệ trong vòng lặp nhưng chỉ đo thời gian của truy vấn danh sách ban đầu | Lazy loading phát sinh truy vấn ngoài chỗ đo, tạo N+1 và tăng số lượt trao đổi | Đo toàn bộ thao tác tạo DTO; chọn tải quan hệ theo lô/phép nối hoặc bản chiếu, rồi đặt ngân sách số truy vấn cho luồng đại diện |
| Trả thực thể chưa tải đủ thuộc tính ra ngoài session | Lớp trình bày có thể phát sinh SQL bất ngờ hoặc báo lỗi vì thực thể đã tách session | Tạo DTO đủ cột khi session còn hiệu lực; test việc đọc kết quả sau khi kết thúc phạm vi dữ liệu không cần truy vấn thêm |
| Đổi model ORM rồi coi cơ sở dữ liệu đã đổi theo | Mapping trong mã và lược đồ đang chạy là hai trạng thái khác nhau; phiên bản mới gặp thiếu cột hoặc sai ràng buộc | Tạo migration có phiên bản, thử với dữ liệu đại diện và kiểm tra thứ tự triển khai tương thích trước khi phát hành |
| Dùng test SQLite để khẳng định mọi hành vi PostgreSQL/MySQL đều đúng | Khác biệt kiểu dữ liệu, khóa và giao dịch bị che bởi cơ sở dữ liệu kiểm thử | Giữ SQLite cho fixture cục bộ phù hợp; chạy test tích hợp các luồng quan trọng trên hệ quản trị mục tiêu, nhất là đồng thời và migration |

## Bài thực hành

Các bài độc lập, tăng từ lựa chọn cơ bản đến thiết kế tích hợp. Dữ kiện là fixture giả lập; không dùng cơ sở dữ liệu vận hành.

1. **Chọn cho CLI ổn định.** Một CLI nội bộ chạy hằng ngày, đọc hai bảng và xuất thống kê bằng ba truy vấn cố định. Nhóm duy trì thành thạo SQL; kết quả chỉ gồm `customer_id` và `paid_total_vnd`, không sửa thực thể. Viết quyết định 4–6 câu: cách mặc định, kiểu đầu ra, nơi đặt SQL, ai sở hữu connection và một test tích hợp cần có. Nêu một chi phí bảo trì phải chấp nhận.
2. **Bộ lọc tùy chọn và giá trị bằng không.** Một màn hình hỗ trợ có tám bộ lọc tùy chọn, chỉ trả dòng tóm tắt. Dùng bốn hàng `(id, customer_id, status, total_vnd, created_at)`: `(201, 1, paid, 0, 2025-01-01T09:00:00Z)`, `(202, 1, draft, 5, 2025-01-02T09:00:00Z)`, `(203, 2, paid, 9, 2025-01-03T09:00:00Z)`, `(204, 1, paid, 10, 2025-01-04T09:00:00Z)`. Phạm vi người gọi chỉ cho phép khách hàng `1`; lần tìm có `min_total_vnd=0`, `limit=2`, thứ tự mới nhất và `id DESC`. Chọn cách tiếp cận, viết các điều kiện cùng mapping tham số và danh sách ID mong đợi. Mô tả thêm cách xử lý khi mức tiền là `None` và khi `limit=0`; không bỏ bộ lọc quyền.
3. **Ghi nhiều thực thể và xử lý ngoại lệ.** Một API quản lý đơn, dòng hàng và lịch sử, nhóm đã vận hành ORM. Fixture ban đầu: đơn `301` có trạng thái `paid`, một dòng hàng đã tồn tại, lịch sử trống. Nghiệp vụ đổi đơn thành `shipped` và thêm một bản ghi lịch sử; giả lập bước thêm lịch sử thất bại. Đề xuất cách mặc định, viết trình tự giao dịch và hai tiêu chí Given–When–Then cho nhánh thành công/thất bại. Nêu trạng thái đơn và số dòng lịch sử sau từng nhánh; bổ sung chính sách nếu trạng thái không còn là `paid`.
4. **Kết hợp mà vẫn bảo trì được.** Dự án đang dùng ORM ổn định trên PostgreSQL, có nhiều luồng CRUD. Nhóm cần một báo cáo chỉ đọc dùng tính năng SQL riêng của PostgreSQL mà mapping hiện tại diễn đạt khó; báo cáo chỉ cần `customer_id` và `paid_total_vnd`, phạm vi khách hàng do lớp quyền cung cấp. Luồng báo cáo chạy trong yêu cầu riêng, không có thay đổi ORM chờ ghi. Soạn một quyết định thiết kế gồm: cách làm mặc định/ngoại lệ, hợp đồng DTO, nơi sở hữu kết nối, quy tắc bind và quyền, cách đo truy vấn, cùng hai tiêu chí nghiệm thu cho báo cáo. Giải thích vì sao không thay toàn bộ ORM chỉ để thêm báo cáo này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **SQL trực tiếp** là điểm khởi đầu gọn vì ba truy vấn ổn định và nhóm đọc SQL tốt. Gom SQL trong các hàm lớp dữ liệu có tên theo nhu cầu, trả DTO chỉ gồm `customer_id` và `paid_total_vnd`. Bên gọi CLI sở hữu connection và đóng nó sau khi đã tạo DTO; các hàm truy vấn không tự commit nghiệp vụ của bên gọi. Một test tích hợp dùng dữ liệu có đơn `paid` và `draft`, xác nhận tổng chỉ cộng các đơn hợp lệ. Chi phí chấp nhận là tự duy trì mapping và sửa SQL khi cột đổi tên, vì không có ORM lo phần ánh xạ đó.
2. **Query builder** hợp lý vì phải kết hợp nhiều bộ lọc và không cần quản lý thực thể. Điều kiện tương đương `status = :status AND customer_id = :customer_id AND total_vnd >= :min_total_vnd`, tham số `{"status": "paid", "customer_id": 1, "min_total_vnd": 0, "limit": 2}`; sắp theo `created_at DESC, id DESC`, giới hạn bằng tham số hoặc API của builder. Kết quả là `[204, 201]`: đơn nháp và khách hàng khác bị loại, đơn có tiền bằng `0` vẫn hợp lệ. Khi mức tiền là `None`, chỉ bỏ điều kiện mức tiền và tham số tương ứng; kiểm tra `is not None` để `0` không bị coi là thiếu. `limit=0` phải bị từ chối trước truy vấn. `customer_id=1` là phạm vi đã được cho phép, không phải một bộ lọc có thể bỏ theo yêu cầu người dùng.
3. **ORM** có cơ sở do nhiều thực thể và năng lực sẵn có của nhóm, nhưng dịch vụ ứng dụng vẫn sở hữu giao dịch. Trình tự: mở unit of work → kiểm tra quyền và điều kiện chuyển trạng thái → đổi trạng thái có kiểm soát cạnh tranh → thêm lịch sử → flush để phát hiện lỗi ràng buộc → commit khi toàn bộ thành công; nếu có lỗi thì rollback và truyền lỗi phù hợp. Given đơn `301` còn `paid`, When cả hai bước ghi thành công, Then trạng thái là `shipped` và có `1` dòng lịch sử. Given cùng fixture ban đầu, When thêm lịch sử thất bại, Then rollback giữ `paid` và `0` dòng lịch sử. Nếu trạng thái không còn `paid`, trả xung đột và không ghi lịch sử; dùng điều kiện cập nhật/version/khóa phù hợp PostgreSQL hoặc hệ mục tiêu để không chỉ dựa vào một lần đọc cũ. Không để repository commit riêng vì sẽ phá tính nguyên tử.
4. **Giữ ORM cho CRUD, thêm SQL hoặc biểu thức Core được thư viện hỗ trợ cho báo cáo** là kết hợp có giới hạn. Hàm báo cáo trả DTO hai trường, không trả cursor/thực thể cần lazy-load. Phạm vi yêu cầu sở hữu connection/session theo cùng chính sách pool, timeout và đóng/trả kết nối; không chia sẻ session giữa các yêu cầu đồng thời. Giá trị phạm vi khách hàng phải bind và lấy từ kết quả kiểm tra quyền, không từ chuỗi SQL của người gọi. Đo số câu SQL, thời lượng và lượng hàng trả về, không log dữ liệu nhạy cảm. Hai tiêu chí: fixture PostgreSQL có khách hàng ngoài quyền phải không xuất hiện trong kết quả; DTO vẫn dùng được sau khi phạm vi dữ liệu đóng và tổng tiền khớp fixture đã định. Giữ ORM tránh chi phí viết lại mapping và kiểm thử các luồng CRUD đang ổn định chỉ vì một truy vấn đặc thù.

Có thể chọn khác nếu đưa ra được ràng buộc bổ sung có sức nặng. Điều quan trọng là nêu được chi phí mình chấp nhận và cách kiểm chứng, thay vì dùng một khẩu hiệu như “ORM luôn chậm” hoặc “SQL không thể bảo trì”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dùng query builder chưa có nghĩa là đang dùng ORM?
2. Một truy vấn bind giá trị đúng có tự bảo đảm người gọi được phép xem dữ liệu không? Vì sao?
3. Trong ví dụ SQLite, `with conn:` khác `closing(...)` ở trách nhiệm nào?
4. Vì sao một biểu thức ORM ngắn vẫn có thể dẫn đến nhiều câu SQL khi tạo danh sách kết quả?
5. Nếu SQL thủ công cập nhật một hàng mà session ORM đã tải, điều gì có thể xảy ra với đối tượng đang giữ trong bộ nhớ?
6. Vì sao nên kiểm thử hợp đồng kết quả thay vì buộc mọi test phải khớp nguyên chuỗi SQL do ORM sinh ra? Khi nào cần kiểm tra chi tiết truy vấn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Builder chủ yếu tạo cây biểu thức để sinh SQL, có thể chỉ trả hàng hoặc DTO. ORM thêm ánh xạ model/quan hệ và có thể theo dõi trạng thái, nên hai khái niệm khác nhau dù một thư viện cung cấp cả hai.
2. Không. Bind tách giá trị khỏi cấu trúc SQL, không quyết định quyền xem hàng; ứng dụng vẫn phải xác thực phạm vi được phép và áp điều kiện phạm vi tương ứng.
3. Với cách dùng trong fixture, `with conn:` commit hoặc rollback giao dịch khi ra khỏi khối, không đóng connection. `closing(...)` gọi đóng connection khi kết thúc phạm vi ngoài, nên không thể dùng hai khái niệm thay thế nhau.
4. Đọc quan hệ chưa tải có thể kích hoạt lazy loading cho từng phần tử. Phải đo cả giai đoạn tạo DTO và chọn chiến lược tải phù hợp; độ ngắn của mã không chứng minh số truy vấn nhỏ.
5. Đối tượng có thể giữ giá trị cũ vì SQL thủ công không mặc nhiên đồng bộ identity map của ORM. Dùng refresh/expire hoặc kết thúc phạm vi theo tài liệu thư viện; chiều ngược lại cần xét flush trước SQL nếu có thay đổi ORM chưa được gửi.
6. Các chuỗi SQL khác nhau có thể thỏa cùng hợp đồng; buộc khớp toàn bộ làm test vỡ vì thay đổi biểu diễn vô hại. Cần kiểm tra chi tiết ở nơi đó là yêu cầu thực sự, như phạm vi quyền, bind giá trị, ngân sách số truy vấn hoặc tính năng đặc thù hệ quản trị, đồng thời vẫn kiểm tra kết quả nghiệp vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi quyết định cho từng nhóm luồng dữ liệu cùng ít nhất một lý do và một chi phí bảo trì.
- [ ] Xác định rõ kiểu đầu ra là DTO hay thực thể; không để kết quả cần lazy-load thoát khỏi session.
- [ ] Truyền mọi giá trị bên ngoài qua bind đúng placeholder của driver hoặc API thư viện.
- [ ] Ánh xạ cột/chiều sắp xếp động qua danh sách cho phép và từ chối khóa không hỗ trợ.
- [ ] Áp phạm vi quyền từ phía ứng dụng ngay trong truy vấn; test không trả dữ liệu khách hàng khác.
- [ ] Test mức tiền bằng `0`, không có kết quả, giới hạn sai và các bản ghi trùng thời điểm.
- [ ] Đặt commit/rollback ở ranh giới nghiệp vụ; test bước ghi sau lỗi khiến toàn bộ giao dịch rollback.
- [ ] Đo số truy vấn của cả luồng tạo kết quả, kiểm tra N+1 và chỉ lấy các cột cần thiết.
- [ ] Kiểm tra connection/session được đóng hoặc trả về pool, không chia sẻ trạng thái trái quy tắc đồng thời.
- [ ] Kiểm thử migration và hành vi đặc thù trên hệ quản trị mục tiêu, không suy rộng chỉ từ SQLite.
- [ ] Quy định flush/refresh hoặc tách phạm vi nếu kết hợp SQL thủ công với dữ liệu ORM đã tải.
- [ ] Bảo đảm log phục vụ chẩn đoán không ghi nguyên giá trị nhạy cảm hoặc thông tin xác thực.

## Kết luận

Chọn SQL trực tiếp khi câu truy vấn cố định, cần thể hiện rõ SQL và nhóm sẵn sàng quản lý mapping. Chọn query builder khi giá trị lớn nhất nằm ở việc tổ hợp các biểu thức truy vấn. Chọn ORM khi việc quản lý thực thể, quan hệ và thay đổi dữ liệu thực sự giúp nghiệp vụ dễ bảo trì hơn.

Dù chọn cách nào, hãy giữ ranh giới giao dịch rõ ràng, bind giá trị, kiểm tra quyền, xem được SQL và kiểm thử trên hệ quản trị phù hợp. Lựa chọn bền vững là lựa chọn mà người bảo trì có thể giải thích, quan sát và thay đổi một luồng dữ liệu mà không phải đoán phần việc đang bị che khuất.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html) — Tra cách bind tham số, `Row`, context manager của connection và các chế độ quản lý giao dịch; chọn đúng phiên bản tài liệu cho runtime đang dùng.
- [PEP 249: Python Database API Specification v2.0](https://peps.python.org/pep-0249/) — Tra hợp đồng connection/cursor, transaction và các kiểu `paramstyle`; giúp phân biệt quy ước chung với hành vi riêng của driver.
- [SQLAlchemy Core](https://docs.sqlalchemy.org/en/20/core/) — Tra mô hình biểu thức SQL, metadata, connection và transaction của một công cụ builder thực tế; các đoạn builder mã giả trong bài không phải API SQLAlchemy.
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/) — Tra mapping, session, tải quan hệ và đồng bộ trạng thái để đánh giá lợi ích cùng chi phí bảo trì của ORM; các tên ORM mã giả trong bài chỉ minh họa thiết kế.
