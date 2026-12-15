# Quy trình gửi truy vấn, nhận tập kết quả và giải phóng tài nguyên

Một ứng dụng bán hàng cần lấy thông tin đơn hàng của khách. Để thực hiện, ứng dụng phải mở hoặc lấy một kết nối tới DBMS, gửi câu SQL cùng tham số, nhận các hàng kết quả, xử lý dữ liệu rồi giải phóng tài nguyên. Nếu bỏ quên cursor, không kết thúc transaction hoặc giữ kết nối quá lâu, hệ thống có thể cạn connection pool, giữ khóa không cần thiết và làm các yêu cầu khác phải chờ.

**Kết nối ứng dụng tới cơ sở dữ liệu là một vòng đời gồm nhiều bước:** lấy kết nối, thực thi truy vấn, tiêu thụ kết quả, hoàn tất transaction và đóng hoặc trả kết nối về pool. Mỗi bước đều có quy tắc về tài nguyên, lỗi và tính toàn vẹn dữ liệu.

Bài học thuộc chương **Kết nối ứng dụng** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức SQL, giao dịch, truy cập đồng thời, bảo mật dữ liệu và vận hành DBMS. Ví dụ thực hành dùng Python DB-API với psycopg 3 và PostgreSQL; các driver Java, .NET, Node.js hoặc Go có API khác nhưng cùng những nguyên tắc vòng đời.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các thành phần từ ứng dụng, driver, connection pool tới DBMS.
2. Giải thích vòng đời gửi câu SQL, bind tham số, thực thi và nhận kết quả.
3. Phân biệt connection, session, transaction, cursor và result set.
4. Sử dụng parameterized query để truyền dữ liệu an toàn.
5. Chọn cách nhận kết quả phù hợp: một hàng, nhiều hàng, fetch theo lô hoặc streaming.
6. Quản lý commit/rollback và đóng cursor/kết nối kể cả khi có lỗi.
7. Hiểu connection pooling, timeout, cancellation và các lỗi thường gặp.
8. Thiết kế luồng đồng bộ hoặc bất đồng bộ để tránh giữ tài nguyên lâu.

## 2. Các thành phần trong một kết nối ứng dụng

Một ứng dụng thường không tự triển khai giao thức PostgreSQL. Nó sử dụng **database driver** để quản lý giao thức mạng, chuyển kiểu dữ liệu, gửi câu lệnh và đọc phản hồi.

| Thành phần | Vai trò |
|---|---|
| Ứng dụng | Xác định nghiệp vụ, câu SQL và cách xử lý kết quả |
| Driver / client library | Quản lý giao thức DB, tham số, kiểu dữ liệu, lỗi và cursor |
| Connection pool | Tái sử dụng một nhóm kết nối vật lý, cấp kết nối cho từng đơn vị công việc |
| Connection | Kênh giao tiếp giữa client và DBMS; thường gắn với một session |
| Session | Ngữ cảnh làm việc phía DBMS, gồm role, tham số phiên, transaction và trạng thái |
| Transaction | Nhóm thao tác cần commit hoặc rollback như một đơn vị |
| Cursor | Đối tượng dùng để thực thi câu lệnh và duyệt tập kết quả |
| DBMS | Phân tích, lập kế hoạch, thực thi SQL, quản lý dữ liệu và trả kết quả |

### 2.1. Connection khác transaction

Một **connection** có thể tồn tại lâu và thực hiện nhiều transaction tuần tự. Transaction thường bắt đầu khi có thao tác SQL đầu tiên (tùy driver/autocommit), sau đó kết thúc bằng COMMIT hoặc ROLLBACK.

Ví dụ một connection có thể thực hiện:

1. Transaction A: đọc hồ sơ khách hàng rồi COMMIT.
2. Transaction B: tạo đơn hàng và COMMIT.
3. Transaction C: cập nhật địa chỉ nhưng gặp lỗi, sau đó ROLLBACK.

Connection vẫn có thể tiếp tục được dùng sau khi transaction kết thúc. Ngược lại, khi connection bị đóng, session đó kết thúc và mọi transaction còn mở thường bị rollback.

### 2.2. Cursor và result set

Cursor là giao diện để gửi lệnh và lấy hàng kết quả. Tùy driver và cách tạo cursor:

- Kết quả có thể được driver nạp vào bộ nhớ client.
- Driver có thể đọc kết quả từng phần từ socket.
- Một số driver hỗ trợ server-side cursor để giữ trạng thái truy vấn ở DBMS và fetch theo lô.

Vì vậy, fetchone, fetchmany và fetchall là cách ứng dụng tiêu thụ kết quả; chúng không nhất thiết đồng nghĩa với số lần DBMS thực thi câu SQL.

## 3. Vòng đời một truy vấn

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant P as Pool / Driver
    participant D as DBMS
    A->>P: Lấy connection
    P-->>A: Connection sẵn sàng
    A->>P: Tạo cursor, gửi SQL + parameters
    P->>D: Gửi thông điệp giao thức
    D->>D: Parse / plan / execute
    D-->>P: Metadata và các hàng kết quả
    P-->>A: Cursor / result rows
    A->>A: Fetch và xử lý kết quả
    A->>P: Commit hoặc rollback
    A->>P: Đóng cursor, trả connection
    P-->>A: Connection sẵn sàng cho yêu cầu khác
```

Luồng thực tế có thể khác về số lần round trip, prepared statement, pipeline hoặc streaming. Nhưng ứng dụng vẫn cần xác định rõ thời điểm lấy kết nối, transaction kết thúc và tài nguyên được trả lại.

### 3.1. Các bước chính

1. **Lấy kết nối:** ứng dụng mở kết nối mới hoặc mượn một kết nối đang rảnh từ pool.
2. **Thiết lập ngữ cảnh:** driver xác thực, thương lượng TLS nếu bật và tạo session DB.
3. **Tạo cursor:** ứng dụng chuẩn bị đối tượng thực thi SQL.
4. **Gửi câu lệnh và tham số:** driver truyền SQL cùng giá trị bind riêng biệt.
5. **Thực thi:** DBMS phân tích, kiểm tra quyền, lập kế hoạch và chạy câu lệnh.
6. **Nhận kết quả:** driver đọc metadata, trạng thái câu lệnh và các hàng trả về.
7. **Tiêu thụ kết quả:** ứng dụng fetch và xử lý hàng.
8. **Kết thúc transaction:** COMMIT khi toàn bộ công việc thành công, ROLLBACK khi có lỗi.
9. **Giải phóng:** đóng cursor và đóng connection hoặc trả nó về pool.

## 4. Kết nối mới và connection pool

### 4.1. Mở kết nối trực tiếp

Khi mở một kết nối mới, ứng dụng và PostgreSQL thường phải thực hiện:

- Thiết lập TCP socket.
- Thương lượng TLS nếu cấu hình.
- Xác thực người dùng.
- Tạo backend/session và cấp phát tài nguyên phía server.
- Khởi tạo trạng thái phiên cần thiết.

Các bước này có chi phí. Nếu một API tạo kết nối mới cho từng truy vấn nhỏ, thời gian thiết lập kết nối có thể chiếm phần lớn latency.

### 4.2. Connection pool

Connection pool giữ một số kết nối đã được mở và tái sử dụng. Khi một yêu cầu cần DB, nó mượn một connection rảnh; khi xong, connection được trả về pool.

```mermaid
flowchart TB
    A["Các request ứng dụng"] --> P["Connection pool"]
    P --> C1["Connection 1"]
    P --> C2["Connection 2"]
    P --> C3["Connection 3"]
    C1 --> D["PostgreSQL"]
    C2 --> D
    C3 --> D
    C1 -. "Trả về pool khi xong" .-> P
    C2 -. "Trả về pool khi xong" .-> P
    C3 -. "Trả về pool khi xong" .-> P
```

Lợi ích:

- Giảm chi phí tạo TCP/TLS/session lặp lại.
- Giới hạn số kết nối đồng thời tới DBMS.
- Tái sử dụng kết nối và cấu hình xác thực.
- Tạo điểm quản lý timeout, queue và health check.

Chi phí và rủi ro:

- Pool quá nhỏ khiến request phải chờ connection.
- Pool quá lớn có thể làm DBMS quá tải bởi quá nhiều session.
- Connection bị trả về khi transaction còn mở có thể giữ khóa và snapshot.
- Trạng thái session như SET, role, search_path hoặc temporary table có thể rò sang request tiếp theo nếu pool không reset đúng cách.

### 4.3. Giới hạn tổng số kết nối

Nếu một dịch vụ có 8 instance, mỗi instance mở pool tối đa 20 connection, tổng số connection có thể lên tới 160, chưa tính DBA, job nền, replica và dịch vụ khác. Cần tính tổng pool trên toàn hệ thống so với năng lực DBMS và cấu hình max_connections.

Pool không làm DBMS xử lý được số transaction đồng thời vô hạn. Giới hạn pool giúp kiểm soát áp lực CPU, RAM, lock và scheduler.

### 4.4. Khi nào cần pooler ở ngoài ứng dụng?

Một số hệ thống dùng proxy/pooler như PgBouncer để quản lý số kết nối client lớn hơn số backend PostgreSQL. Cần hiểu chế độ pooling:

- **Session pooling:** một client giữ backend trong suốt session.
- **Transaction pooling:** backend được cấp trong transaction rồi trả lại; trạng thái session không được giả định còn nguyên giữa các transaction.
- **Statement pooling:** backend có thể được trả sau từng statement; không phù hợp với mọi ứng dụng cần transaction nhiều câu.

Các tính năng dựa vào session như temporary table, session-level SET, named prepared statement hoặc advisory lock có thể bị giới hạn trong transaction pooling tùy cấu hình và phiên bản. Ứng dụng phải tương thích với chế độ pooler.

## 5. Gửi truy vấn và truyền tham số

### 5.1. Không ghép chuỗi để tạo SQL

Không an toàn:

```python
sql = "SELECT * FROM customers WHERE email = '" + email + "'"
cursor.execute(sql)
```

Nếu email chứa dấu nháy hoặc nội dung SQL độc hại, câu lệnh có thể bị thay đổi ngoài ý muốn. Đây là một dạng SQL injection.

An toàn hơn là dùng parameterized query:

```python
cursor.execute(
    "SELECT customer_id, email FROM customers WHERE email = %s",
    (email,)
)
```

Driver truyền giá trị tham số riêng theo giao thức và xử lý kiểu dữ liệu. Placeholder %s của psycopg không phải chuỗi định dạng Python; không dùng toán tử % , dấu + hoặc f-string để chèn giá trị vào SQL.

### 5.2. Tham số không thay thế tên bảng/cột

Bind parameter dành cho **giá trị**, không phải tên bảng, tên cột hoặc từ khóa SQL. Nếu cần chọn cột/sort direction động, dùng danh sách cho phép hoặc API composable SQL của driver để quote identifier đúng cách.

Ví dụ ý tưởng:

```python
allowed_sort_columns = {"created_at", "total_amount"}
if requested_sort not in allowed_sort_columns:
    raise ValueError("Cột sắp xếp không hợp lệ")

sql = f"SELECT order_id, total_amount FROM orders ORDER BY {requested_sort}"
```

Trong ví dụ này, tên cột chỉ được nội suy sau khi kiểm tra nằm trong allowlist cố định. Với tên động phức tạp, nên dùng công cụ compose SQL của driver thay vì tự quote.

### 5.3. Prepared statement

Driver hoặc DBMS có thể chuẩn bị câu lệnh để tái sử dụng cấu trúc parse/plan cho nhiều lần thực thi. Prepared statement có thể giảm overhead và tách giá trị khỏi câu SQL, nhưng lợi ích phụ thuộc driver, số lần dùng, kế hoạch generic/custom và cách pool quản lý session.

Không phải mọi lệnh execute đều tự động tạo một prepared statement bền vững ở server. Cần đọc tài liệu driver và DBMS đang dùng.

## 6. Nhận tập kết quả

Một truy vấn SELECT có thể trả một hàng, vài hàng hoặc hàng triệu hàng. Cách nhận kết quả ảnh hưởng bộ nhớ, round trip và thời gian giữ transaction.

### 6.1. fetchone()

Dùng khi chỉ cần một hàng:

```python
cursor.execute(
    "SELECT customer_id, email FROM customers WHERE customer_id = %s",
    (customer_id,)
)
row = cursor.fetchone()

if row is None:
    print("Không tìm thấy khách hàng")
else:
    customer_id, email = row
```

fetchone() trả một hàng hoặc None nếu không còn hàng. Nếu câu SQL có thể trả nhiều hàng nhưng ứng dụng chỉ cần một, hãy cân nhắc LIMIT 1 khi phù hợp với nghiệp vụ và thứ tự kết quả đã xác định.

### 6.2. fetchall()

```python
cursor.execute(
    "SELECT order_id, total_amount FROM orders WHERE customer_id = %s",
    (customer_id,)
)
rows = cursor.fetchall()
```

fetchall() lấy toàn bộ hàng còn lại mà cursor cung cấp vào bộ nhớ ứng dụng. Phù hợp khi kết quả nhỏ và có giới hạn rõ. Không nên dùng vô điều kiện với bảng lớn vì có thể tiêu thụ nhiều RAM, tạo độ trễ lớn và gây áp lực GC.

### 6.3. fetchmany()

```python
cursor.execute(
    "SELECT event_id, occurred_at FROM events ORDER BY event_id"
)

while True:
    batch = cursor.fetchmany(500)
    if not batch:
        break
    process_batch(batch)
```

fetchmany(500) giới hạn số hàng ứng dụng lấy trong mỗi lần gọi. Với cursor client-side, driver có thể đã nhận/buffer một phần hoặc toàn bộ dữ liệu từ server; fetch theo lô vẫn giúp kiểm soát lượng dữ liệu mà logic ứng dụng xử lý cùng lúc, nhưng không đảm bảo server chỉ gửi đúng 500 hàng mỗi round trip.

Trong ví dụ, process_batch là hàm do ứng dụng định nghĩa để xử lý một lô hàng; nó không phải API của psycopg.

### 6.4. Server-side cursor và streaming

Với tập kết quả rất lớn, server-side cursor có thể cho phép đọc từng phần từ DBMS thay vì nạp tất cả vào client ngay lập tức. Đổi lại, transaction và connection phải được giữ trong suốt quá trình fetch.

Trong psycopg 3, cursor có tên có thể dùng làm server-side cursor:

```python
with conn.cursor(name="large_event_cursor") as cur:
    cur.execute(
        "SELECT event_id, occurred_at FROM events ORDER BY event_id"
    )
    while True:
        batch = cur.fetchmany(1000)
        if not batch:
            break
        process_batch(batch)
```

Cursor server-side thường gắn với transaction; không trả connection về pool giữa chừng khi vẫn còn cần fetch. Xử lý mỗi batch nên nhanh và có giới hạn. Nếu phải gọi API bên ngoài hoặc xử lý lâu, cân nhắc tách việc đọc theo keyset pagination thành nhiều transaction ngắn thay vì giữ một transaction mở lâu.

### 6.5. OFFSET và keyset pagination

Với phân trang sâu, OFFSET lớn có thể khiến DBMS phải đi qua nhiều hàng rồi mới bỏ qua phần đầu. Keyset pagination dùng giá trị khóa của trang trước để lấy trang kế tiếp:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE (created_at, order_id) > (%s, %s)
ORDER BY created_at, order_id
LIMIT 100;
```

Cần có thứ tự ổn định và index phù hợp, ví dụ (created_at, order_id). Nếu created_at có thể trùng, thêm order_id làm tie-breaker. Keyset pagination tránh phải bỏ qua toàn bộ các hàng của trang trước, nhưng không thay thế cursor trong mọi trường hợp.

## 7. Transaction và thời điểm giải phóng

### 7.1. Commit khi thành công, rollback khi lỗi

Transaction bảo đảm các thao tác liên quan được xác nhận cùng nhau hoặc bị hủy cùng nhau. Ứng dụng không nên để transaction mở sau khi đã xử lý xong.

```python
with conn.transaction():
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE inventory SET quantity = quantity - %s "
            "WHERE product_id = %s AND quantity >= %s",
            (amount, product_id, amount)
        )
        if cur.rowcount != 1:
            raise ValueError("Không đủ hàng hoặc không tìm thấy sản phẩm")

        cur.execute(
            "INSERT INTO orders (product_id, quantity) VALUES (%s, %s)",
            (product_id, amount)
        )
```

Với psycopg 3, context manager conn.transaction() commit khi khối lệnh kết thúc bình thường và rollback nếu có exception. Nếu transaction được lồng trong một transaction đang mở, cách xử lý có thể dùng savepoint; cần hiểu trạng thái connection trước khi sử dụng.

### 7.2. Autocommit

Khi autocommit tắt, nhiều driver bắt đầu transaction ngầm khi thực thi câu lệnh đầu tiên. Một câu SELECT cũng có thể mở transaction. Nếu ứng dụng quên commit/rollback, connection có thể ở trạng thái idle in transaction, giữ snapshot và làm chậm VACUUM hoặc giữ khóa.

Autocommit bật khiến mỗi statement được commit độc lập (trừ khi ứng dụng mở transaction tường minh). Điều này phù hợp với một số tác vụ đơn lẻ nhưng không phù hợp khi nhiều câu lệnh cần tính nguyên tử.

Không chọn autocommit chỉ để “tránh quên commit”; hãy xác định ranh giới nghiệp vụ rồi quản lý transaction rõ ràng.

### 7.3. Thứ tự giải phóng tài nguyên

Một thứ tự thường dùng:

1. Đọc hết hoặc đóng cursor/result set.
2. Commit nếu công việc thành công; rollback nếu thất bại.
3. Trả connection về pool hoặc đóng connection trực tiếp.

Nếu dùng context manager đúng cách, driver/pool có thể tự thực hiện một số bước này. Cần đọc tài liệu cụ thể và tránh vừa tự đóng connection vừa trả về pool theo hai cơ chế cạnh tranh.

## 8. Ví dụ hoàn chỉnh với psycopg 3

Ví dụ dưới đây minh họa kết nối trực tiếp, query có tham số, nhận kết quả và giải phóng tài nguyên. Cài thư viện trong môi trường dự án theo quy trình quản lý dependency:

```bash
python -m pip install "psycopg[binary]"
python -m pip install "psycopg-pool"
```

### 8.1. Kết nối trực tiếp bằng context manager

```python
import os
import psycopg

def load_customer_orders(customer_id: int):
    conninfo = os.environ["DATABASE_URL"]

    # Khi thoát khối: commit nếu không có exception,
    # rollback nếu có exception, sau đó đóng connection.
    with psycopg.connect(conninfo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT order_id, created_at, total_amount
                FROM orders
                WHERE customer_id = %s
                ORDER BY created_at DESC
                LIMIT 100
                """,
                (customer_id,)
            )
            return cur.fetchall()
```

Context manager của connection psycopg 3 kết thúc transaction và đóng connection khi thoát khối. Context manager của cursor đóng cursor khi thoát khối. Nếu exception xảy ra, transaction được rollback rồi lỗi được truyền tiếp để tầng gọi xử lý.

### 8.2. Dùng connection pool

Với dịch vụ có nhiều request, pool giúp tái sử dụng kết nối:

```python
import os
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=os.environ["DATABASE_URL"],
    min_size=2,
    max_size=10,
    timeout=5
)

def find_customer(customer_id: int):
    # Mượn connection; khi thoát khối, pool quản lý commit/rollback
    # và trả connection về pool.
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT customer_id, email
                FROM customers
                WHERE customer_id = %s
                """,
                (customer_id,)
            )
            return cur.fetchone()

# Khi ứng dụng shutdown:
pool.close()
```

Đây là ví dụ tối giản. Trong ứng dụng thực tế, tạo pool một lần ở vòng đời ứng dụng, không tạo pool mới cho từng request. Cần khởi tạo/đóng pool trong startup/shutdown hook của framework, cấu hình TLS và xác thực theo môi trường.

Khi with pool.connection() kết thúc, connection được trả về pool chứ không nhất thiết đóng TCP socket. Pool quản lý transaction theo chính sách của nó; nếu khối có exception, transaction sẽ được rollback trước khi connection tái sử dụng.

### 8.3. Đọc tập kết quả lớn theo lô

```python
def export_events(pool):
    with pool.connection() as conn:
        with conn.cursor(name="event_export") as cur:
            cur.execute(
                """
                SELECT event_id, occurred_at, event_type
                FROM events
                ORDER BY event_id
                """
            )
            while True:
                rows = cur.fetchmany(1000)
                if not rows:
                    break
                write_batch(rows)
```

Server-side cursor giữ transaction và connection trong khi đọc. write_batch() là hàm ứng dụng minh họa, chịu trách nhiệm ghi lô dữ liệu sang đích đã chọn và nên hoàn tất nhanh; không nên giữ transaction mở hàng giờ để chờ người dùng hoặc một dịch vụ bên ngoài. Với export rất dài, hãy cân nhắc chia theo khoảng khóa và commit từng batch nếu yêu cầu nhất quán cho phép.

### 8.4. Dọn dẹp pool khi ứng dụng dừng

Pool cần được đóng khi ứng dụng shutdown có kiểm soát để ngừng nhận yêu cầu mới, chờ hoặc xử lý các connection đang được mượn theo API của thư viện, rồi giải phóng tài nguyên. Không đóng pool sau mỗi request.

## 9. Timeout, cancellation và lỗi

Không có truy vấn nào nên được phép giữ connection vô thời hạn nếu ứng dụng có SLA rõ ràng. Cần phân biệt nhiều loại timeout:

| Loại timeout | Phạm vi | Ví dụ xử lý |
|---|---|---|
| Connection timeout | Thiết lập kết nối TCP/TLS/xác thực | Báo lỗi kết nối, thử lại có giới hạn |
| Pool acquisition timeout | Chờ connection rảnh trong pool | Giảm tải, kiểm tra leak hoặc tăng pool có kiểm soát |
| Statement timeout | Thời gian DBMS cho phép câu SQL chạy | Hủy statement và xử lý transaction lỗi |
| Lock timeout | Thời gian chờ khóa | Phân tích contention, retry nếu phù hợp |
| Network/socket timeout | Chờ dữ liệu từ mạng | Đánh giá trạng thái transaction; không mặc định kết luận đã rollback |

### 9.1. Đặt statement_timeout trong PostgreSQL

Có thể đặt giới hạn ở cấp transaction:

```sql
BEGIN;
SET LOCAL statement_timeout = '5s';

SELECT *
FROM orders
WHERE customer_id = 123;

COMMIT;
```

SET LOCAL chỉ có hiệu lực trong transaction hiện tại. Khi transaction kết thúc, giá trị trở về cấu hình trước đó. Timeout cần được chọn theo loại truy vấn và SLA; đặt quá thấp có thể hủy truy vấn hợp lệ.

### 9.2. Transaction bị lỗi

Trong PostgreSQL, khi một statement gây lỗi trong transaction, transaction thường chuyển sang trạng thái lỗi và không thể tiếp tục các statement thông thường cho tới khi rollback (hoặc rollback tới savepoint phù hợp). Driver có thể báo exception; context manager nên đảm bảo rollback.

Không bắt exception rồi bỏ qua mà vẫn trả connection về pool trong trạng thái transaction lỗi. Hãy rollback hoặc để pool/driver reset theo đúng contract.

### 9.3. Cancellation không đồng nghĩa kết quả đã được rollback

Khi client hủy truy vấn, DBMS có thể nhận tín hiệu cancel và dừng statement. Tuy nhiên:

- Cancel chỉ có ý nghĩa với lệnh đang chạy; transaction có thể còn mở và cần rollback/commit.
- Nếu kết nối mạng đã đứt, client có thể không biết server đã nhận cancel hay chưa.
- Nếu lỗi xảy ra đúng lúc COMMIT, kết quả có thể chưa rõ từ góc nhìn client.

Với thao tác ghi có thể được retry, dùng request ID/idempotency key hoặc cơ chế đối chiếu trạng thái để tránh áp dụng nghiệp vụ hai lần. Không tự động retry mù một khoản thanh toán chỉ vì client timeout.

### 9.4. Retry có chọn lọc

Có thể retry một số lỗi tạm thời như mất kết nối trước khi gửi lệnh hoặc serialization failure, nhưng cần:

1. Xác định lỗi có thể retry và ranh giới transaction.
2. Rollback/loại bỏ connection không còn an toàn để tái sử dụng.
3. Retry toàn bộ đơn vị nghiệp vụ nếu quyết định trước đó dựa trên snapshot cũ.
4. Dùng backoff có giới hạn và jitter để tránh tạo bão retry.
5. Dùng idempotency cho tác động có thể đã commit nhưng client chưa nhận phản hồi.

## 10. Bảo mật kết nối ứng dụng

### 10.1. Dùng TLS và xác minh máy chủ

Connection string cho PostgreSQL/libpq có thể yêu cầu TLS và xác minh hostname:

```text
postgresql://app_user@db.example.internal:5432/appdb
  ?sslmode=verify-full
  &sslrootcert=/etc/myapp/certs/root-ca.crt
```

Ứng dụng cần tin cậy CA phù hợp và kết nối bằng hostname có trong SAN của chứng thư. sslmode=require mã hóa đường truyền nhưng không thay thế kiểm tra hostname như verify-full.

### 10.2. Quản lý secret

- Không hard-code mật khẩu trong source code hoặc image.
- Không ghi connection string có mật khẩu vào log.
- Dùng secret manager hoặc cơ chế inject secret an toàn.
- Cấp role riêng cho ứng dụng với quyền tối thiểu.
- Xoay vòng credential và chứng thư theo quy trình.
- Giới hạn mạng nguồn được phép kết nối tới DBMS.

### 10.3. Không để lộ dữ liệu trong log

Log nên ghi loại thao tác, thời gian, request ID, trạng thái và mã lỗi cần thiết. Tránh log toàn bộ result set, mật khẩu, token, dữ liệu cá nhân hoặc tham số nhạy cảm. Nếu cần audit dữ liệu, áp dụng chính sách mask/redact và quyền truy cập log riêng.

## 11. Kết nối đồng bộ và bất đồng bộ

### 11.1. Đồng bộ (synchronous API)

Trong API đồng bộ, thread gọi execute() và chờ kết quả trước khi tiếp tục. Cách này đơn giản, dễ theo dõi thứ tự xử lý nhưng thread bị chiếm trong thời gian chờ I/O.

Phù hợp với:

- Script và tác vụ nền có mức đồng thời vừa phải.
- Ứng dụng đơn giản.
- Workload mà mô hình thread/pool đã được kiểm soát.

### 11.2. Bất đồng bộ (asynchronous API)

Async driver cho phép coroutine chờ I/O mà không giữ một thread riêng trong toàn bộ thời gian chờ. Ví dụ khái quát với psycopg 3:

```python
import psycopg

async def find_customer_async(conninfo, customer_id):
    async with await psycopg.AsyncConnection.connect(conninfo) as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT customer_id, email FROM customers WHERE customer_id = %s",
                (customer_id,)
            )
            return await cur.fetchone()
```

Đây là ví dụ kết nối async trực tiếp; ứng dụng nhiều request nên dùng async pool tương ứng và quản lý vòng đời pool theo framework. Async không làm câu SQL tự chạy nhanh hơn và không tăng vô hạn khả năng xử lý của DBMS; nó giúp ứng dụng quản lý việc chờ I/O hiệu quả hơn.

### 11.3. Không chia sẻ một transaction cho nhiều tác vụ độc lập

Một connection thường gắn với một session và transaction state. Nhiều cursor trên cùng connection có thể chia sẻ transaction; thao tác của chúng không độc lập như hai connection riêng.

Với nhiều request/coroutine đồng thời, nên mượn connection riêng từ pool cho từng đơn vị công việc. Không để nhiều tác vụ cùng sửa trạng thái session hoặc transaction trên một connection nếu driver không cam kết cách dùng đó.

## 12. Những lỗi thường gặp trong vòng đời kết nối

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Không đóng cursor | Giữ tài nguyên client/server lâu hơn cần thiết | Dùng context manager hoặc finally |
| Không commit/rollback | Transaction mở, giữ snapshot/lock | Quản lý transaction bằng context manager |
| Không trả connection về pool | Pool cạn, request khác chờ | Dùng context manager của pool |
| Gọi close connection thuộc pool sai cách | Có thể làm mất hoặc hỏng connection quản lý | Tuân thủ API pool; trả connection bằng context manager |
| fetchall() kết quả quá lớn | Tốn RAM, tăng GC và latency | Fetch theo lô hoặc server-side cursor |
| Ghép giá trị vào SQL | SQL injection và lỗi quoting | Parameterized query |
| Giữ transaction khi gọi API ngoài | Khóa lâu, contention và timeout | Kết thúc transaction DB trước hoặc dùng outbox |
| Pool quá lớn | DBMS quá nhiều session, tốn RAM | Tính tổng pool trên mọi instance |
| Pool quá nhỏ | Chờ connection, throughput giảm | Đo wait time và điều chỉnh có kiểm soát |
| Retry mù sau timeout COMMIT | Có thể thực hiện nghiệp vụ hai lần | Idempotency key và tra cứu trạng thái |
| Không reset session state | Request sau nhận cấu hình của request trước | Dùng pool reset phù hợp và hạn chế SET ở session scope |

## 13. Thực hành: theo dõi connection và session PostgreSQL

### 13.1. Xem session hiện có

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE backend_type = 'client backend'
ORDER BY xact_start NULLS LAST;
```

Các trạng thái đáng chú ý:

- active: backend đang thực thi truy vấn.
- idle: đang chờ lệnh tiếp theo.
- idle in transaction: transaction còn mở nhưng hiện không chạy câu lệnh; cần điều tra nếu kéo dài.
- idle in transaction (aborted): transaction đã lỗi và chưa được rollback.

### 13.2. Tìm transaction mở lâu

```sql
SELECT
    pid,
    usename,
    application_name,
    now() - xact_start AS transaction_age,
    state,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Transaction lâu không phải lúc nào cũng sai, nhưng cần kiểm tra vì có thể giữ snapshot, ngăn VACUUM dọn phiên bản cũ, giữ khóa và làm pool thiếu connection.

### 13.3. Đếm kết nối theo trạng thái

```sql
SELECT
    application_name,
    state,
    count(*) AS connection_count
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY application_name, state
ORDER BY application_name, state;
```

Đối chiếu số liệu này với cấu hình pool ở tất cả instance, giới hạn max_connections, session quản trị và các job nền. Chỉ tăng max_connections không phải lúc nào cũng giải quyết được vấn đề; có thể làm tăng áp lực bộ nhớ và scheduler.

## 14. Quy trình thiết kế một database call

Trước khi viết một hàm truy cập DB, hãy xác định:

1. **Đơn vị công việc:** một câu lệnh hay nhiều câu cần transaction?
2. **Nguồn kết nối:** connection trực tiếp hay pool?
3. **Tham số:** đã dùng bind parameter chưa?
4. **Kích thước kết quả:** một hàng, một trang hay hàng triệu hàng?
5. **Cách fetch:** fetchone, fetchmany, fetchall, server-side cursor hay pagination?
6. **Transaction:** commit ở đâu, rollback khi lỗi nào?
7. **Tài nguyên:** cursor và connection được đóng/trả ở mọi nhánh chưa?
8. **Timeout:** pool wait, connect, statement, lock và network có giới hạn chưa?
9. **Retry:** lỗi nào có thể retry, có idempotency chưa?
10. **Bảo mật:** TLS, xác minh certificate, secret và quyền role đã đúng chưa?
11. **Quan sát:** log có request ID, duration, SQLSTATE và thông tin cần thiết mà không lộ dữ liệu nhạy cảm không?

Một database call tốt có thời gian sống rõ ràng, transaction ngắn, tham số an toàn, kết quả có giới hạn và đường dọn dẹp ngay cả khi phát sinh exception.

## 15. Bài tập vận dụng

### Bài 1. Connection và transaction

Một connection thực hiện hai transaction liên tiếp. Transaction thứ nhất SELECT khách hàng rồi COMMIT; transaction thứ hai INSERT đơn hàng rồi COMMIT.

**Câu hỏi:** Vì sao không cần mở connection mới giữa hai transaction? Điều gì xảy ra nếu connection đóng khi transaction thứ hai chưa commit?

### Bài 2. Parameterized query

Viết câu lệnh psycopg 3 tìm khách hàng theo email bằng placeholder. Vì sao không nên dùng f-string để chèn email vào SQL?

### Bài 3. Nhận kết quả lớn

Một truy vấn trả 2 triệu hàng. So sánh fetchall(), fetchmany() trên cursor client-side và server-side cursor. Chọn cách phù hợp nếu ứng dụng cần xử lý từng lô.

### Bài 4. Pool bị cạn

API bắt đầu có nhiều request chờ lấy connection. Một số request giữ transaction mở trong lúc gọi dịch vụ thanh toán bên ngoài.

**Câu hỏi:** Vì sao pool có thể cạn? Đề xuất cách rút ngắn thời gian giữ connection và transaction.

### Bài 5. Timeout lúc COMMIT

Client gửi COMMIT rồi mất kết nối trước khi nhận phản hồi.

**Câu hỏi:** Vì sao không thể kết luận chắc chắn transaction rollback? Ứng dụng nên thiết kế request ID như thế nào để retry an toàn?

### Bài 6. Phân biệt các timeout

Giải thích khác nhau giữa pool acquisition timeout, connection timeout, statement timeout và lock timeout. Mỗi loại gợi ý một nguyên nhân cần điều tra nào?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Connection đại diện cho session và có thể tái sử dụng qua nhiều transaction tuần tự. Nếu đóng khi transaction chưa commit, DBMS thường rollback transaction chưa hoàn tất khi session kết thúc; ứng dụng không được coi thay đổi là thành công.

**Bài 2.**

```python
cur.execute(
    "SELECT customer_id, email FROM customers WHERE email = %s",
    (email,)
)
```

Parameterized query tách giá trị khỏi cấu trúc SQL, giúp driver truyền dữ liệu đúng kiểu và ngăn nội dung email bị diễn giải thành cú pháp SQL.

**Bài 3.** fetchall() có thể đưa toàn bộ kết quả vào RAM, không phù hợp nếu 2 triệu hàng lớn. fetchmany() giúp ứng dụng xử lý theo lô nhưng với cursor client-side driver có thể đã buffer dữ liệu. Server-side cursor cho phép fetch từng phần từ DBMS, giảm lượng dữ liệu phải giữ ở client nhưng giữ transaction/connection trong lúc duyệt. Nếu cần xử lý lô lớn, dùng server-side cursor hoặc keyset pagination, giữ mỗi đơn vị công việc ngắn.

**Bài 4.** Connection bị giữ trong lúc chờ dịch vụ ngoài nên không thể phục vụ request khác; transaction còn mở có thể giữ khóa và snapshot. Nên thực hiện phần DB cần khóa trong transaction ngắn, commit trước khi gọi dịch vụ ngoài nếu nghiệp vụ cho phép, dùng outbox/saga hoặc quy trình xác nhận riêng, và chỉ giữ connection trong thời gian truy vấn/ghi.

**Bài 5.** Server có thể đã commit và gửi phản hồi nhưng phản hồi bị mất; hoặc server chưa commit. Client chỉ biết kết quả chưa rõ. Dùng request ID duy nhất có UNIQUE constraint, ghi request và kết quả nghiệp vụ trong cùng transaction; khi retry, tra cứu request ID và trả kết quả đã lưu thay vì áp dụng nghiệp vụ lần hai.

**Bài 6.** Pool acquisition timeout là chờ connection rảnh quá lâu (pool cạn hoặc connection leak); connection timeout là thiết lập TCP/TLS/xác thực chậm hoặc không thành công; statement timeout là câu SQL chạy quá lâu; lock timeout là chờ khóa bị chặn. Điều tra tương ứng pool usage/wait, mạng/DB availability, query plan/tải DB, và transaction giữ khóa/deadlock.

</details>

## 16. Tổng kết

- Vòng đời database call gồm lấy connection, tạo cursor, gửi SQL và tham số, thực thi, nhận/fetch kết quả, kết thúc transaction và giải phóng tài nguyên.
- Connection là session giao tiếp có thể phục vụ nhiều transaction tuần tự; cursor quản lý việc thực thi và duyệt kết quả.
- Parameterized query giúp truyền giá trị an toàn; không ghép dữ liệu người dùng trực tiếp vào SQL.
- Chọn fetchone, fetchmany, fetchall, server-side cursor hoặc keyset pagination theo kích thước kết quả và yêu cầu nhất quán.
- Connection pool giảm chi phí kết nối nhưng cần giới hạn, reset session state và trả connection đúng cách.
- Commit khi thành công, rollback khi lỗi; transaction mở lâu có thể giữ khóa/snapshot và làm pool cạn.
- Timeout và cancellation cần được phân loại; mất kết nối lúc COMMIT có thể khiến kết quả chưa rõ, do đó retry ghi cần idempotency.
- TLS, xác minh máy chủ, quản lý secret và quyền tối thiểu bảo vệ kết nối ứng dụng.
- Async giúp quản lý chờ I/O hiệu quả hơn nhưng không làm DBMS có năng lực vô hạn và không thay thế transaction/resource management.

Trước khi kết thúc một database call, hãy xác nhận ba điều: **kết quả đã được tiêu thụ hoặc cursor đã đóng, transaction đã commit/rollback, và connection đã được trả về pool hoặc đóng đúng cách**. Đây là nền tảng để ứng dụng ổn định khi số request và lượng dữ liệu tăng lên.
