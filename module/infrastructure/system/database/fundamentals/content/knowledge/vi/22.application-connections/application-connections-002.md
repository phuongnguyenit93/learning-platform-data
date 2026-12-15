# Kết nối, phiên làm việc và tài nguyên phía máy chủ

> **Chương:** Kết nối ứng dụng  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL. Ví dụ ứng dụng dùng Python `psycopg 3`, Node.js `pg` và Java JDBC.

Một ứng dụng không gửi SQL trực tiếp vào bộ nhớ database. Nó mở một **kết nối (connection)** qua driver hoặc thư viện client, xác thực với máy chủ, rồi trao đổi lệnh và kết quả trên một **phiên làm việc (session)**. Phía PostgreSQL phải dành backend process và các tài nguyên liên quan để phục vụ kết nối đó. Khi số kết nối tăng, máy chủ phải quản lý nhiều backend, bộ nhớ, trạng thái phiên, transaction, khóa, socket và hoạt động I/O hơn.

Vì vậy, hiểu kết nối không chỉ là biết viết connection string. Ứng dụng cần biết khi nào mở và đóng kết nối, khi nào tái sử dụng qua connection pool, transaction gắn với kết nối nào, trạng thái session tồn tại bao lâu và tài nguyên phía máy chủ bị tiêu thụ ra sao.

Bài học này tập trung vào vòng đời kết nối, khác biệt giữa connection/session/transaction, quản lý pool, các chế độ pooling, cách viết code an toàn trong ba môi trường phổ biến, giới hạn tài nguyên PostgreSQL, giám sát và xử lý lỗi kết nối.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt client, driver, connection, session, backend process và transaction.
2. Mô tả các bước chính khi ứng dụng thiết lập kết nối tới PostgreSQL.
3. Giải thích vì sao kết nối được tái sử dụng thay vì mở mới cho từng câu SQL.
4. Mô tả connection pool và vòng đời mượn/trả một connection.
5. Tính ngân sách kết nối khi ứng dụng có nhiều instance và nhiều pool.
6. Phân biệt session pooling, transaction pooling và statement pooling.
7. Viết code lấy/trả connection an toàn trong Python, Node.js và Java.
8. Hiểu vì sao mọi câu lệnh của một transaction phải dùng cùng một connection.
9. Nhận diện trạng thái session như search_path, role, prepared statement, temporary table và advisory lock.
10. Giải thích các tài nguyên máy chủ như backend process, memory, lock, WAL, temporary file và socket.
11. Phân biệt timeout kết nối, timeout câu lệnh, timeout khóa và timeout transaction nhàn rỗi.
12. Theo dõi kết nối qua `pg_stat_activity`, `pg_stat_database` và các công cụ của pool.
13. Xử lý connection failure, reconnect, shutdown và trạng thái COMMIT không rõ kết quả.
14. Thiết kế cấu hình kết nối có giới hạn, quan sát được và an toàn khi vận hành.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| **Client** | Ứng dụng hoặc tiến trình gửi yêu cầu tới database |
| **Driver/client library** | Thư viện triển khai giao thức, mã hóa tham số, nhận kết quả và quản lý kết nối |
| **Connection** | Kênh giao tiếp đang được thiết lập giữa client và server |
| **Session** | Ngữ cảnh làm việc của một kết nối phía database, gồm danh tính và trạng thái phiên |
| **Backend process** | Tiến trình PostgreSQL phục vụ một client connection thông thường |
| **Transaction** | Đơn vị thao tác database bắt đầu và kết thúc bằng commit/rollback |
| **Connection pool** | Tập kết nối được tạo trước hoặc tạo theo nhu cầu để tái sử dụng |
| **Pooler/proxy** | Thành phần trung gian quản lý nhiều client connection và phân phối server connection |

Trong PostgreSQL thông thường, một client connection được phục vụ bởi một backend process riêng. Một ứng dụng có thể có hàng trăm request đồng thời nhưng không nhất thiết phải mở hàng trăm kết nối database; connection pool giới hạn số kết nối và xếp request chờ đến lượt.

### 2.1. Connection và session thường đi cùng nhau nhưng không đồng nghĩa với transaction

Một kết nối có thể tồn tại qua nhiều transaction:

1. Client mở connection.
2. Session được thiết lập và xác thực.
3. Transaction thứ nhất bắt đầu, commit.
4. Connection vẫn mở, session vẫn tồn tại.
5. Transaction thứ hai bắt đầu, rollback.
6. Client trả connection về pool hoặc đóng kết nối.

Vì vậy, **COMMIT không đóng connection**. Tương tự, trả connection về pool thường không có nghĩa đóng TCP socket; nó trả quyền sử dụng connection cho request khác sau khi pool xử lý trạng thái phiên.

### 2.2. Một request ứng dụng không nhất thiết tương ứng một session

Một HTTP request có thể mượn connection trong vài mili giây rồi trả về pool. Request kế tiếp có thể mượn một connection khác. Một session database có thể phục vụ nhiều request ở các thời điểm khác nhau.

Do đó, không nên dựa vào session state còn sót lại để lưu thông tin người dùng hoặc tenant giữa các request nếu pool không bảo đảm cùng session và reset trạng thái.

## 3. Vòng đời thiết lập kết nối

Một kết nối PostgreSQL thường đi qua các bước khái quát sau:

1. Ứng dụng đọc cấu hình host, port, database, user, TLS và timeout.
2. Client phân giải tên máy chủ (DNS) nếu host là hostname.
3. Client thiết lập TCP connection tới server hoặc proxy.
4. Hai bên thương lượng TLS nếu cấu hình yêu cầu.
5. Client gửi thông tin khởi tạo phiên và danh tính kết nối.
6. PostgreSQL kiểm tra quy tắc xác thực, ví dụ trong `pg_hba.conf`, và xác thực credential/certificate.
7. Server tạo hoặc gắn backend phục vụ session.
8. Server gửi trạng thái sẵn sàng; client bắt đầu gửi câu SQL.

Không phải mọi deployment đều giống hệt nhau. Khi có PgBouncer, proxy, service mesh hoặc cloud database gateway, client có thể kết nối tới thành phần trung gian trước; thành phần đó quản lý kết nối server riêng.

### 3.1. Kết nối mới có chi phí

Thiết lập connection có thể bao gồm TCP handshake, TLS handshake, xác thực, tạo backend và khởi tạo session. Nếu ứng dụng mở rồi đóng connection cho từng câu SQL, phần chi phí này có thể chiếm tỷ lệ đáng kể so với thời gian truy vấn.

Connection pool giảm số lần thiết lập mới bằng cách tái sử dụng connection đã sẵn sàng. Pool cũng giúp giới hạn số kết nối đồng thời mà ứng dụng tạo ra.

### 3.2. TLS bảo vệ đường truyền

Khi kết nối qua mạng, TLS giúp mã hóa dữ liệu và xác minh danh tính máy chủ. Với libpq/PostgreSQL client, chế độ `sslmode=verify-full` yêu cầu xác minh certificate và hostname. Client cần có CA tin cậy phù hợp.

Không coi việc chỉ bật TLS là đủ nếu client không xác minh đúng máy chủ. Một connection string production nên cấu hình TLS theo chính sách của môi trường.

Với CA nội bộ, cung cấp certificate authority đúng cho driver/client (ví dụ `sslrootcert` của libpq hoặc `ca` trong cấu hình TLS của Node.js). Không hạ chế độ xác minh certificate chỉ để bỏ qua lỗi cấu hình.

### 3.3. Authentication khác authorization

- **Authentication:** xác minh danh tính kết nối, ví dụ password, certificate hoặc phương thức khác.
- **Authorization:** xác định danh tính đó được phép làm gì trên database/schema/table/function.

Kết nối thành công không đồng nghĩa câu SELECT hay UPDATE sẽ thành công. Quyền database vẫn được kiểm tra theo role và privilege.

## 4. Connection string và cấu hình client

Một connection string thường mô tả:

- Host hoặc socket directory.
- Port.
- Database name.
- Username.
- Password/credential hoặc phương thức xác thực.
- TLS mode và CA certificate.
- Connection timeout.
- Application name.
- Một số tham số startup/session.

Ví dụ URI minh họa, không chứa credential thật:

~~~text
postgresql://app_writer:REDACTED@db.example.internal:5432/shopdb?sslmode=verify-full&application_name=orders-api
~~~

Tên user, hostname và tham số trong ví dụ chỉ mang tính minh họa. Không commit password vào Git, không ghi toàn bộ connection string chứa secret vào log, exception tracking hoặc metric label.

### 4.1. Đặt application_name

`application_name` giúp nhận diện nguồn kết nối trong `pg_stat_activity`:

~~~sql
SET application_name = 'orders-api';
~~~

Có thể truyền application name ngay khi mở connection qua driver/connection string để tránh phải chạy thêm câu lệnh. Nên dùng tên ổn định theo dịch vụ và môi trường, không gắn dữ liệu cá nhân hay token vào giá trị này.

### 4.2. Phân tách cấu hình theo môi trường

Development, staging và production có thể khác nhau về:

- Host/database và danh tính dịch vụ.
- TLS/CA.
- Kích thước pool.
- Timeout.
- Application name.
- Chính sách xác thực và secret rotation.

Đừng sao chép cấu hình production chứa secret vào môi trường phát triển. Đưa secret vào secret manager hoặc cơ chế cấu hình an toàn được tổ chức phê duyệt.

## 5. Session và trạng thái phía server

Session PostgreSQL có thể giữ nhiều loại trạng thái sau khi câu SQL kết thúc:

| Trạng thái | Phạm vi thường gặp | Ví dụ |
|---|---|---|
| Danh tính session | Session | `session_user` |
| Role hiệu lực | Session tới khi reset/đổi | `SET ROLE` |
| Session parameter | Session | `SET search_path` |
| Transaction parameter | Transaction | `SET LOCAL statement_timeout` |
| Prepared statement SQL | Session | `PREPARE` |
| Temporary table | Session | `CREATE TEMP TABLE` |
| Cursor | Transaction hoặc session tùy cách khai báo | `DECLARE CURSOR` |
| Transaction lock | Transaction | Row/table lock |
| Session advisory lock | Session | `pg_advisory_lock` |
| Transaction advisory lock | Transaction | `pg_advisory_xact_lock` |
| LISTEN registration | Session | `LISTEN channel` |

Một số trạng thái được giải phóng khi transaction kết thúc; một số tồn tại đến khi session đóng hoặc được reset. Khi connection được trả về pool, request tiếp theo có thể nhận đúng session cũ.

### 5.1. SET và SET LOCAL

`SET` thay đổi tham số cho session và có thể tồn tại sau khi request đã trả connection về pool:

~~~sql
SET search_path = app;
~~~

Nếu connection được tái sử dụng, request sau có thể thừa hưởng cấu hình đó. Với tham số chỉ cần trong một transaction, dùng `SET LOCAL`:

~~~sql
BEGIN;

SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '1s';

-- Các câu lệnh thuộc transaction này.

COMMIT;
~~~

Giá trị `SET LOCAL` tự hết hiệu lực khi transaction kết thúc. Đây thường là lựa chọn an toàn hơn cho cài đặt chỉ có ý nghĩa trong một đơn vị công việc.

### 5.2. Reset trạng thái trước khi tái sử dụng

Pool/driver có thể kiểm tra hoặc reset connection khi trả về. Cơ chế cụ thể tùy thư viện và cấu hình. Không giả định mọi pool đều tự xóa mọi trạng thái tùy chỉnh.

Các nguyên tắc:

- Không lưu tenant/user context lâu dài trong session dùng chung nếu không có reset rõ ràng.
- Tránh `SET ROLE` mà quên `RESET ROLE` hoặc rollback.
- Tránh tạo temporary table với tên có thể xung đột giữa các request.
- Dùng transaction-scoped state khi phù hợp.
- Kiểm thử reset bằng cách trả connection rồi mượn lại đúng connection đó.

### 5.3. Prepared statements gắn với session

SQL `PREPARE` tạo prepared statement trong session hiện tại:

~~~sql
PREPARE find_customer(BIGINT) AS
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = $1;

EXECUTE find_customer(42);

DEALLOCATE find_customer;
~~~

Nếu ứng dụng dùng connection pool, prepared statement server-side có thể gắn với từng connection và không tồn tại trên connection khác. Một driver có thể tự quản lý prepared statement; hành vi còn phụ thuộc thư viện và cấu hình.

Với transaction pooling qua PgBouncer, hỗ trợ prepared statement theo giao thức và named statement phụ thuộc phiên bản/cấu hình pooler. Không giả định mọi session state đều được giữ xuyên các transaction.

## 6. Connection pool là gì?

**Connection pool** là một nhóm connection được quản lý để ứng dụng mượn dùng rồi trả lại. Thay vì mỗi request tự mở và đóng kết nối, request lấy một connection rảnh, chạy công việc database, sau đó trả connection cho pool.

Vòng đời đơn giản:

~~~mermaid
flowchart TD
    A["Request cần truy cập DB"] --> B{"Pool có connection rảnh?"}
    B -->|Có| C["Mượn connection"]
    B -->|Không| D["Chờ trong hàng đợi / timeout"]
    D --> C
    C --> E["Thực hiện SQL và transaction"]
    E --> F["Kết thúc transaction, reset trạng thái"]
    F --> G["Trả connection về pool"]
    G --> H["Request khác có thể tái sử dụng"]
~~~

Pool thường quản lý:

- Số connection tối thiểu/tối đa.
- Thời gian chờ lấy connection.
- Thời gian sống và thời gian idle.
- Kiểm tra connection bị hỏng.
- Hủy hoặc thay thế connection không còn dùng được.
- Trả connection khi request kết thúc.

### 6.1. Mượn connection là một tài nguyên có giới hạn

Nếu pool có tối đa 10 connection và cả 10 đang bận, request thứ 11 phải chờ hoặc nhận lỗi timeout. Đây là hành vi có chủ đích: pool tạo backpressure thay vì mở vô hạn connection tới database.

Một pool tốt cần đo được số connection đang dùng, số connection rảnh, số request đang chờ và thời gian chờ trung bình/p95.

### 6.2. Trả connection không đồng nghĩa đóng kết nối

Trong pool ứng dụng, `release` hoặc `close` trên đối tượng connection thường trả connection về pool. Pool quyết định giữ lại để tái sử dụng hay đóng nếu connection đã quá tuổi/hỏng.

Phải tuân theo API của thư viện. Nếu quên trả connection trong nhánh exception, pool có thể cạn dù database vẫn còn khả năng nhận kết nối mới.

## 7. Vì sao không mở connection cho từng câu SQL?

Cách làm không hiệu quả:

~~~python
def get_customer(customer_id):
    conn = psycopg.connect(DSN)
    try:
        return conn.execute(
            "SELECT customer_id FROM app.customers WHERE customer_id = %s",
            (customer_id,)
        ).fetchone()
    finally:
        conn.close()
~~~

Nếu hàm chạy hàng trăm lần mỗi giây, ứng dụng liên tục tạo TCP connection, xác thực và backend mới. Điều này làm tăng latency, CPU, socket churn và áp lực lên server.

Cách phổ biến hơn là tạo pool khi ứng dụng khởi động, mượn connection khi cần và đóng pool khi ứng dụng dừng.

Không phải mọi ứng dụng đều bắt buộc phải có pool riêng. Một worker đơn luồng, một script chạy ngắn hoặc môi trường có pooler bên ngoài có thể chọn chiến lược khác. Điều quan trọng là số connection được kiểm soát và vòng đời rõ ràng.

## 8. Tính ngân sách connection

PostgreSQL có giới hạn server-wide `max_connections`. Mỗi client backend tiêu thụ tài nguyên, vì vậy tăng max_connections không phải giải pháp miễn phí.

Nếu có nhiều instance ứng dụng, tổng connection tối đa có thể được ước lượng:

\[
C_{\text{app}} = N_{\text{instances}} \times P_{\text{max per instance}}
\]

Sau đó cộng thêm connection từ worker, migration, monitoring, báo cáo, quản trị và các dịch vụ khác.

Nếu ứng dụng kết nối qua PgBouncer, cần tính riêng số client connection tới PgBouncer và số server connection mà PgBouncer mở tới PostgreSQL. Hai lớp pool có hàng đợi và giới hạn khác nhau; theo dõi cả hai để biết request đang chờ ở đâu.

Ví dụ:

| Thành phần | Số instance | Pool tối đa mỗi instance | Tổng |
|---|---:|---:|---:|
| Orders API | 4 | 8 | 32 |
| Customer API | 3 | 6 | 18 |
| Background workers | 2 | 4 | 8 |
| Reporting | 1 | 4 | 4 |
| **Tổng ứng dụng** | | | **62** |

Nếu PostgreSQL cho phép 100 kết nối, không nên lập kế hoạch dùng đủ 100 cho pool ứng dụng. Cần để dư chỗ cho migration, giám sát, DBA, tác vụ nền và xử lý sự cố. Các slot dự trữ/quyền kết nối đặc biệt còn phụ thuộc phiên bản và cấu hình server.

### 8.1. Scale-out làm tăng tổng pool

Một lỗi thường gặp là đặt pool max=20 cho mỗi instance, sau đó tăng từ 2 lên 10 instance. Ngân sách kết nối tăng từ 40 lên 200 dù cấu hình từng instance không đổi.

Pool size phải được tính theo **tổng số instance có thể chạy đồng thời**, bao gồm rolling deployment, autoscaling và worker replicas.

### 8.2. Pool lớn hơn không nhất thiết nhanh hơn

Nếu server đã bão hòa CPU, I/O hoặc lock contention, thêm connection có thể làm nhiều truy vấn tranh chấp hơn và giảm throughput. Pool quá nhỏ làm request chờ lâu; pool quá lớn làm database quá tải.

Hãy điều chỉnh bằng số liệu: pool wait time, query latency, CPU, I/O, active backend, lock wait và throughput.

### 8.3. Giới hạn theo role/database

PostgreSQL hỗ trợ giới hạn connection theo role hoặc database trong phạm vi cấu hình:

~~~sql
ALTER ROLE app_writer_login CONNECTION LIMIT 30;
~~~

Đây là một lớp giới hạn bổ sung. Nó không thay thế ngân sách pool tổng thể và không tự chia đều số connection giữa các instance.

## 9. Các chế độ pooling

Nếu dùng pooler như PgBouncer, cần hiểu **thời điểm server connection được gán cho client**.

| Chế độ | Server connection được giữ tới khi nào? | Hành vi chính |
|---|---|---|
| Session pooling | Client disconnect | Một client giữ một server session trong suốt kết nối |
| Transaction pooling | Transaction kết thúc | Server connection được trả về pool sau COMMIT/ROLLBACK |
| Statement pooling | Statement kết thúc | Mỗi statement chạy độc lập; không phù hợp transaction nhiều câu |

### 9.1. Session pooling

Session pooling giữ một server connection cho client trong toàn bộ thời gian client connection còn mở. Nó tương thích tốt hơn với session state, temporary table, prepared statement và LISTEN.

Nhược điểm là nhiều client idle vẫn có thể giữ server connection. Mức tiết kiệm backend thấp hơn transaction pooling.

### 9.2. Transaction pooling

Transaction pooling chỉ gán server connection cho client trong thời gian transaction. Sau COMMIT/ROLLBACK, connection được trả về pool và transaction kế tiếp của cùng client có thể chạy trên backend khác.

Ưu điểm:

- Nhiều client connection có thể chia sẻ ít server connection hơn.
- Phù hợp với ứng dụng có transaction ngắn và ranh giới rõ.
- Giúp giảm số backend PostgreSQL khi có nhiều client idle.

Giới hạn:

- Session state không được bảo đảm tồn tại trên cùng server backend giữa các transaction.
- Temporary table, session-level advisory lock, LISTEN và một số tính năng gắn với session có thể không tương thích với cách dùng thông thường.
- `SET` ở session scope có thể gây hành vi khó đoán; dùng `SET LOCAL` trong transaction nếu phù hợp.
- Prepared statements phụ thuộc hỗ trợ và cấu hình của phiên bản PgBouncer.
- Mỗi transaction phải tự chứa; không được bắt đầu transaction ở một server connection rồi tiếp tục ở connection khác.

Vì backend có thể được đổi giữa hai transaction, kết quả `pg_backend_pid()` của cùng một client qua các transaction có thể khác nhau. Không dùng PID backend làm định danh lâu dài cho một client hoặc request.

### 9.3. Statement pooling

Statement pooling trả server connection sau từng statement. Vì vậy, nó không cho phép transaction gồm nhiều statement được giữ trên cùng server connection theo cách ứng dụng thông thường mong đợi. Đây là chế độ rất hạn chế và không phù hợp với phần lớn ứng dụng nghiệp vụ.

### 9.4. Chọn chế độ theo hành vi ứng dụng

Nếu ứng dụng cần session state, temporary table hoặc LISTEN lâu dài, hãy xác minh tính tương thích trước khi bật transaction pooling. Nếu ứng dụng dùng transaction ngắn, không phụ thuộc session state và đã được kiểm thử, transaction pooling có thể giúp tăng hiệu quả sử dụng server connection.

Không chọn chế độ chỉ dựa trên con số connection giảm được; phải kiểm tra semantics của driver và ứng dụng.

## 10. Python psycopg 3: dùng connection pool

Các ví dụ Python, Node.js và JDBC bên dưới dùng chung hai bảng minh họa. Chạy DDL bằng role migration/owner trong database lab trước; ví dụ giả định role login `orders_api` đã được tạo và có CONNECT trên database `shopdb`.

~~~sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

GRANT USAGE ON SCHEMA app TO orders_api;
GRANT SELECT, UPDATE ON app.customers TO orders_api;
GRANT INSERT ON app.audit_events TO orders_api;
~~~

Trong môi trường thực tế, owner và role runtime nên tách biệt; chỉ cấp quyền cần thiết cho câu lệnh của dịch vụ. Có thể dùng package `psycopg_pool` cùng `psycopg 3`. Tạo pool một lần khi ứng dụng khởi động:

~~~python
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=(
        "host=db.example.internal "
        "port=5432 dbname=shopdb user=orders_api "
        "sslmode=verify-full application_name=orders-api"
    ),
    min_size=2,
    max_size=10,
    timeout=5,
    open=True,
)

pool.wait()
~~~

Mật khẩu được cố ý bỏ khỏi `conninfo`; cung cấp credential qua secret manager, service file hoặc cơ chế an toàn của môi trường. Tham số `timeout` của pool giới hạn thời gian chờ lấy connection; nó không thay thế `statement_timeout` của PostgreSQL.

Ví dụ lấy connection:

~~~python
def get_customer(customer_id):
    with pool.connection() as conn:
        row = conn.execute(
            """
            SELECT customer_id, display_name
            FROM app.customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        ).fetchone()
        return row
~~~

Khi thoát `with pool.connection()`, connection được trả về pool. Context manager quản lý commit/rollback theo trạng thái transaction; exception trong block cần được truyền ra để transaction được rollback đúng cách.

### 10.1. Transaction nhiều câu

~~~python
def rename_customer(customer_id, new_name):
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                """
                UPDATE app.customers
                SET display_name = %s
                WHERE customer_id = %s
                """,
                (new_name, customer_id),
            )

            conn.execute(
                """
                INSERT INTO app.audit_events(event_type)
                VALUES (%s)
                """,
                ("customer.renamed",),
            )
~~~

Hai câu lệnh chạy trên cùng connection và cùng transaction. Nếu câu thứ hai lỗi, transaction rollback và thay đổi tên cũng không được commit.

### 10.2. Đóng pool khi ứng dụng dừng

~~~python
pool.close()
~~~

Ứng dụng production cần đóng pool trong quy trình shutdown có kiểm soát, sau khi ngừng nhận công việc mới và xử lý các request đang chạy. Tùy phiên bản thư viện, có thể cấu hình thời gian chờ hoặc cách đóng pool phù hợp.

## 11. Node.js pg: mượn client và trả về pool

Tạo pool một lần:

~~~javascript
const { Pool } = require("pg");

const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  database: process.env.DB_NAME,
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  ssl: {
    rejectUnauthorized: true
  },
  application_name: "orders-api",
  max: 10,
  connectionTimeoutMillis: 5000,
  idleTimeoutMillis: 30000
});

pool.on("error", (err) => {
  // Ghi log có kiểm soát; không log secret hoặc connection string.
  console.error("Unexpected idle PostgreSQL client error", err.message);
});
~~~

`rejectUnauthorized: true` yêu cầu Node.js xác minh certificate. Nếu database dùng CA riêng, cấu hình thêm CA tin cậy bằng thuộc tính `ca`; không tắt xác minh để xử lý lỗi certificate.

Với truy vấn đơn, có thể dùng `pool.query`:

~~~javascript
async function getCustomer(customerId) {
  const result = await pool.query(
    "SELECT customer_id, display_name " +
    "FROM app.customers WHERE customer_id = $1",
    [customerId]
  );
  return result.rows[0] ?? null;
}
~~~

Với transaction nhiều câu, phải lấy một client:

~~~javascript
async function renameCustomer(customerId, newName) {
  const client = await pool.connect();
  let destroyClient = false;

  try {
    await client.query("BEGIN");

    await client.query(
      "UPDATE app.customers " +
      "SET display_name = $1 WHERE customer_id = $2",
      [newName, customerId]
    );

    await client.query(
      "INSERT INTO app.audit_events(event_type) VALUES ($1)",
      ["customer.renamed"]
    );

    await client.query("COMMIT");
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      destroyClient = true;
    }
    throw error;
  } finally {
    client.release(destroyClient);
  }
}
~~~

`client.release()` trả client về pool. Nếu rollback thất bại hoặc connection đã hỏng, truyền cờ lỗi để `pg` loại bỏ client thay vì tái sử dụng. Trong code thực tế, ghi log lỗi rollback riêng nhưng không để lộ thông tin xác thực.

### 11.1. Lỗi thường gặp với pool.query

~~~javascript
// Không dùng cách này để tạo transaction nhiều câu.
await pool.query("BEGIN");
await pool.query("UPDATE app.customers SET display_name = $1 WHERE customer_id = $2", ["Lan", 42]);
await pool.query("COMMIT");
~~~

Mỗi lời gọi `pool.query` có thể được phục vụ bởi client khác nhau. Transaction phải dùng cùng đối tượng `client` từ `pool.connect` cho tất cả các câu lệnh.

### 11.2. Đóng pool khi shutdown

~~~javascript
await pool.end();
~~~

Trước khi gọi `pool.end()`, ứng dụng nên ngừng nhận request mới, chờ hoặc hủy công việc đang chạy theo chính sách shutdown rồi mới đóng pool.

## 12. Java JDBC và HikariCP

Trong ứng dụng Java, `DataSource` thường đại diện cho pool. Ví dụ cấu hình HikariCP:

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));
config.setMaximumPoolSize(10);
config.setConnectionTimeout(5000);
config.setPoolName("orders-api-pool");

HikariDataSource dataSource = new HikariDataSource(config);
~~~

`DB_JDBC_URL` cần chứa tham số TLS phù hợp với driver PostgreSQL JDBC và môi trường, bao gồm xác minh server certificate/hostname theo chính sách triển khai. Secret được lấy từ cấu hình bảo mật, không ghi trực tiếp trong source code.

Lấy connection bằng try-with-resources:

~~~java
try (Connection conn = dataSource.getConnection()) {
    try (PreparedStatement stmt = conn.prepareStatement(
            "SELECT customer_id, display_name " +
            "FROM app.customers WHERE customer_id = ?")) {

        stmt.setLong(1, customerId);

        try (ResultSet rs = stmt.executeQuery()) {
            if (rs.next()) {
                String name = rs.getString("display_name");
            }
        }
    }
}
~~~

Khi đóng `Connection` được mượn từ HikariCP, nó được trả về pool. Pool xử lý việc tái sử dụng connection vật lý.

### 12.1. Transaction nhiều câu

~~~java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        try (PreparedStatement update = conn.prepareStatement(
                "UPDATE app.customers " +
                "SET display_name = ? WHERE customer_id = ?")) {
            update.setString(1, newName);
            update.setLong(2, customerId);
            update.executeUpdate();
        }

        try (PreparedStatement audit = conn.prepareStatement(
                "INSERT INTO app.audit_events(event_type) VALUES (?)")) {
            audit.setString(1, "customer.renamed");
            audit.executeUpdate();
        }

        conn.commit();
    } catch (SQLException error) {
        try {
            conn.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
~~~

Các statement dùng cùng `Connection`. Không lấy một connection mới cho từng statement. Khi connection được trả về pool, pool/driver sẽ quản lý việc khôi phục trạng thái phù hợp.

### 12.2. Đóng DataSource

Khi ứng dụng shutdown, đóng `HikariDataSource` theo lifecycle của framework:

~~~java
dataSource.close();
~~~

Không đóng pool sau từng request; chỉ đóng khi ứng dụng dừng hoặc khi pool được thay thế có chủ đích.

## 13. Transaction gắn với connection

Transaction là trạng thái trên một session/connection cụ thể. Nếu `BEGIN` chạy trên connection A, các câu SQL thuộc transaction đó phải chạy trên A cho tới COMMIT/ROLLBACK.

Điều này đặc biệt quan trọng với:

- Connection pool trong ứng dụng.
- PgBouncer transaction pooling.
- JDBC/HikariCP.
- Nhiều request chạy đồng thời.
- Code bất đồng bộ có nhiều nhánh.

### 13.1. Không chia transaction qua hai connection

Giả sử:

1. Connection A chạy BEGIN.
2. Connection B chạy UPDATE.
3. Connection A chạy COMMIT.

UPDATE trên B không thuộc transaction A. Nếu B dùng autocommit, thay đổi có thể đã commit riêng.

Hãy giữ connection được mượn xuyên suốt transaction, kể cả khi code có nhiều hàm con. Có thể truyền connection/client vào hàm hoặc dùng transaction context của framework.

### 13.2. Không giữ connection khi chờ công việc ngoài database

Không giữ transaction/connection trong lúc:

- Chờ người dùng phản hồi.
- Gọi HTTP API chậm.
- Gửi email.
- Tải tệp.
- Chờ message queue.
- Thực hiện tính toán dài không cần database.

Giữ connection quá lâu làm giảm pool capacity. Giữ transaction quá lâu còn giữ snapshot/lock, có thể cản trở vacuum và các transaction khác. Nếu cần phối hợp side effect bên ngoài, hãy thiết kế outbox hoặc workflow phù hợp.

### 13.3. Connection bị mất giữa transaction

Nếu TCP connection bị mất, backend có thể phát hiện ngay hoặc sau khi timeout/keepalive. Khi session kết thúc, transaction chưa commit sẽ được rollback. Ứng dụng cần xử lý lỗi và mở connection mới.

Nếu mất kết nối ngay khi gửi COMMIT, client có thể không biết server đã commit hay chưa. Không tự động gửi lại thao tác không idempotent; tra cứu bằng request ID hoặc cơ chế idempotency phù hợp.

## 14. Tài nguyên phía máy chủ được tiêu thụ bởi kết nối

Một connection đang mở có thể chiếm hoặc giữ:

- Backend process và bộ nhớ nền tảng.
- Socket và trạng thái TCP.
- Session context, role, tham số cấu hình.
- Prepared statement, cursor và temporary object.
- Transaction snapshot và lock nếu transaction đang mở.
- Bộ nhớ phục vụ query, sort, hash và các thao tác trung gian.
- Tài nguyên I/O, WAL và temporary file khi có hoạt động ghi/đọc.

Một session idle thường ít hoạt động CPU hơn session đang chạy query, nhưng nó vẫn chiếm backend và một phần tài nguyên. Một session idle in transaction còn có thể giữ snapshot/lock và gây ảnh hưởng lớn hơn.

### 14.1. Shared memory và process memory

PostgreSQL có vùng bộ nhớ chia sẻ như `shared_buffers` để cache page database. Mỗi backend còn có bộ nhớ riêng cho session/query. Hệ điều hành cũng có page cache riêng.

Không nên cộng đơn giản một con số cố định “RAM mỗi connection” rồi coi đó là chính xác cho mọi workload. Mức dùng bộ nhớ thay đổi theo truy vấn, số operation đồng thời, extension, phiên bản và cấu hình.

### 14.2. work_mem không phải giới hạn bộ nhớ cho cả connection

`work_mem` là ngân sách bộ nhớ tham khảo cho một số operation như sort hoặc hash trước khi có thể spill ra disk. Một truy vấn có thể có nhiều operation cần work_mem; parallel workers và nhiều session đồng thời làm tổng nhu cầu tăng lên.

Ví dụ đặt work_mem quá cao cho tất cả session có thể làm tổng memory usage vượt dự kiến khi nhiều truy vấn chạy cùng lúc.

### 14.3. Temporary file

Khi sort/hash vượt ngân sách bộ nhớ hoặc thao tác cần lưu tạm, PostgreSQL có thể tạo temporary file. Temporary I/O có thể làm truy vấn chậm và tăng tải storage.

Có thể xem thống kê temp theo database:

~~~sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written
FROM pg_stat_database
WHERE datname = current_database();
~~~

Số liệu là bộ đếm tích lũy từ lần reset thống kê; cần so sánh theo khoảng thời gian và workload.

### 14.4. WAL và I/O

INSERT, UPDATE và DELETE tạo hoạt động ghi WAL theo cơ chế PostgreSQL. Connection nhiều không tự tạo WAL nếu idle, nhưng nhiều transaction ghi đồng thời có thể tăng WAL generation, I/O và checkpoint pressure.

Cần theo dõi throughput ghi, latency, WAL volume và replication lag nếu hệ thống có replica.

## 15. Transaction nhàn rỗi và khóa tài nguyên

Một session ở trạng thái `idle in transaction` nghĩa là transaction đã bắt đầu nhưng hiện không thực thi câu SQL. Nó có thể vẫn giữ lock và snapshot.

Hậu quả có thể gồm:

- Transaction khác phải chờ khóa.
- Vacuum khó dọn các phiên bản hàng cũ còn có thể nhìn thấy từ snapshot.
- Connection pool bị giữ bởi request không làm việc.
- Tăng rủi ro deadlock hoặc timeout.
- Khi sự cố xảy ra, rollback có thể kéo dài.

### 15.1. Quan sát transaction lâu

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Đặc biệt chú ý session có `state = 'idle in transaction'` và transaction age lớn.

### 15.2. Timeout cho transaction nhàn rỗi

Có thể đặt `idle_in_transaction_session_timeout` theo chính sách:

~~~sql
ALTER ROLE app_writer_login
SET idle_in_transaction_session_timeout = '60s';
~~~

Giá trị 60 giây chỉ là ví dụ. Khi timeout, PostgreSQL có thể kết thúc session đang idle trong transaction; ứng dụng phải xử lý connection bị đóng và transaction rollback. Chọn ngưỡng theo loại workload và framework.

## 16. Các loại timeout khác nhau

Không gom mọi timeout thành một tham số duy nhất:

| Timeout | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| Connection timeout | Thời gian chờ thiết lập/mượn connection | Driver hoặc pool |
| Statement timeout | Thời gian chạy một câu SQL | `statement_timeout` |
| Lock timeout | Thời gian chờ lấy lock | `lock_timeout` |
| Idle-in-transaction timeout | Thời gian session ở trạng thái transaction mở nhưng không chạy lệnh | `idle_in_transaction_session_timeout` |
| TCP keepalive | Phát hiện một số kết nối mạng chết/không phản hồi | Client/OS/server |
| Pool idle timeout | Thu hồi connection nhàn rỗi theo chính sách pool | Pool ứng dụng |

Ví dụ giới hạn câu lệnh và lock trong transaction:

~~~sql
BEGIN;

SET LOCAL statement_timeout = '8s';
SET LOCAL lock_timeout = '1s';

SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;

COMMIT;
~~~

Nếu câu SQL timeout trong PostgreSQL transaction, ứng dụng phải rollback hoặc xử lý lỗi qua savepoint phù hợp trước khi dùng lại connection.

### 16.1. Timeout kết nối không phải timeout truy vấn

Một kết nối có thể được thiết lập thành công nhưng query chạy quá lâu. Connection timeout không giải quyết vấn đề đó. Ngược lại, statement timeout không giới hạn thời gian ứng dụng chờ lấy connection từ pool.

Hãy đặt từng timeout theo mục đích và phối hợp với request deadline của ứng dụng.

## 17. Giám sát connection và session trong PostgreSQL

`pg_stat_activity` là nguồn quan sát quan trọng cho trạng thái backend.

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    backend_start,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY backend_start;
~~~

Các cột hữu ích:

- `pid`: ID backend.
- `usename`: role đang kết nối.
- `application_name`: ứng dụng nguồn.
- `client_addr`: địa chỉ client nếu có.
- `state`: active, idle, idle in transaction hoặc trạng thái khác.
- `backend_start`: thời điểm backend được tạo.
- `xact_start`: thời điểm transaction bắt đầu.
- `query_start`: thời điểm query hiện tại bắt đầu.
- `wait_event_type`/`wait_event`: sự kiện chờ.
- `query_text`: câu lệnh đang chạy hoặc gần nhất, tùy state.

Quyền xem nội dung query của session khác có thể bị giới hạn. Role giám sát cần quyền phù hợp; không cấp superuser chỉ để xem dashboard.

### 17.1. Đếm số connection theo trạng thái

~~~sql
SELECT
    state,
    count(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connections DESC;
~~~

Đếm tổng backend của database hiện tại:

~~~sql
SELECT count(*) AS current_connections
FROM pg_stat_activity
WHERE datname = current_database();
~~~

So sánh active, idle và idle-in-transaction để biết pool đang giữ bao nhiêu connection và có transaction bị treo không.

### 17.2. Theo dõi mức sử dụng theo database

~~~sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    temp_files,
    temp_bytes
FROM pg_stat_database
WHERE datname = current_database();
~~~

Các bộ đếm trong view là thống kê tích lũy. Cần lấy mẫu theo thời gian để tính tốc độ thay đổi; không suy ra latency của một query từ một bộ đếm đơn lẻ.

### 17.3. Quan sát pool ở phía ứng dụng

Database chỉ nhìn thấy server connection. Pool ứng dụng còn cần metric riêng:

- Total connections.
- Idle connections.
- Active/leased connections.
- Pending requests/waiters.
- Connection acquisition latency.
- Connection creation/error count.
- Timeout và connection validation failures.

Nếu chỉ nhìn pg_stat_activity, bạn có thể không biết có hàng trăm request đang chờ trong hàng đợi pool phía ứng dụng.

### 17.4. PgBouncer có số liệu riêng

Nếu dùng PgBouncer, công cụ quản trị của nó có các lệnh như `SHOW POOLS`, `SHOW CLIENTS`, `SHOW SERVERS` và `SHOW STATS`. Các số liệu này giúp phân biệt client connection với server connection và thấy request đang chờ pooler.

Tên lệnh và chi tiết cột phụ thuộc phiên bản PgBouncer; kết nối vào admin console theo quyền vận hành được cấp.

## 18. Xử lý connection failure và reconnect

Các lỗi thường gặp:

| Lỗi | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Connection refused | Server chưa chạy, port sai, firewall hoặc proxy từ chối | Host/port, service, network |
| Connection timeout | Network chậm, route/firewall hoặc pool cạn | DNS, route, pool wait, server load |
| Authentication failed | Credential sai, role bị khóa hoặc pg_hba.conf không khớp | Role, secret, auth config |
| Too many connections | Tổng pool/client vượt ngân sách | max_connections, pool sizing, leaked connection |
| Server closed connection | Restart, failover, network reset hoặc backend bị kết thúc | Server log, failover event, driver state |
| Query canceled | Statement/lock timeout hoặc client cancel | SQLSTATE, timeout config, plan |
| Connection stale | Connection idle lâu bị network/proxy đóng | Pool validation, lifetime, keepalive |

### 18.1. Reconnect phải tạo session mới

Khi connection hỏng, session cũ không còn dùng được. Reconnect tạo connection/session mới và không giữ lại trạng thái session cũ như:

- `SET ROLE`.
- `search_path` tùy chỉnh.
- Temporary table.
- Prepared statement.
- Session advisory lock.
- LISTEN registration.

Ứng dụng phải khởi tạo lại những trạng thái cần thiết theo cách an toàn, hoặc tốt hơn là thiết kế request không phụ thuộc trạng thái session tồn tại từ trước.

### 18.2. Không retry mọi lỗi như nhau

- Lỗi xác thực hoặc sai cấu hình: sửa nguyên nhân, không retry liên tục.
- Pool exhausted: kiểm tra leak, pool size và thời gian giữ connection.
- Serialization failure/deadlock: retry transaction theo quy tắc đã thiết kế.
- Connection reset giữa query: xác định transaction và khả năng thực hiện lại.
- Mất phản hồi khi COMMIT: trạng thái có thể không xác định; tra cứu idempotency key.

Retry cần giới hạn số lần, có backoff/jitter và metric để tránh tạo retry storm khi server đang quá tải.

### 18.3. Health check

Một câu lệnh nhẹ như:

~~~sql
SELECT 1;
~~~

có thể kiểm tra connection đang hoạt động, nhưng health check quá thường xuyên cũng tạo tải. Pool/driver thường có cơ chế kiểm tra connection khi mượn hoặc thay thế connection cũ; hãy cấu hình theo tài liệu phiên bản đang dùng.

Không dùng một health check thành công để kết luận toàn bộ hệ thống khỏe: database có thể nhận query đơn giản nhưng đang thiếu dung lượng, lock contention cao hoặc truy vấn nghiệp vụ chậm.

## 19. Graceful shutdown và vòng đời ứng dụng

Khi ứng dụng dừng hoặc deploy phiên bản mới, cần đóng pool theo trình tự:

1. Ngừng nhận request mới hoặc đưa instance ra khỏi load balancer.
2. Chờ request đang chạy hoàn tất trong thời gian grace period.
3. Hủy hoặc rollback công việc còn treo theo chính sách.
4. Trả connection đã mượn.
5. Đóng pool.
6. Ghi nhận request bị hủy và lỗi nếu có.

Nếu tiến trình bị kill ngay lập tức, server cuối cùng có thể phát hiện connection mất và giải phóng backend, nhưng có thể có transaction rollback hoặc request chưa trả kết quả.

### 19.1. Không đóng pool sau từng request

Pool thuộc vòng đời ứng dụng hoặc worker, không thuộc vòng đời của một request. Tạo pool mới cho mỗi request sẽ làm mất lợi ích tái sử dụng và tạo connection storm.

### 19.2. Pool cần có giới hạn thời gian sống

Connection lâu ngày có thể bị network, proxy hoặc failover làm mất. Pool có thể dùng max lifetime/idle timeout và kiểm tra connection trước khi cấp lại. Không đặt mọi connection bị đóng đồng thời theo cùng chu kỳ quá ngắn; điều đó có thể tạo đợt reconnect dồn dập.

## 20. Phòng thực nghiệm: quan sát session và trạng thái kết nối

Thực hiện trong database lab bằng hai connection độc lập.

### Bước 1 — Xác định PID và application name

Session A:

~~~sql
SET application_name = 'lab-session-a';
SELECT pg_backend_pid(), current_user, current_database();
~~~

Session B:

~~~sql
SET application_name = 'lab-session-b';
SELECT pg_backend_pid(), current_user, current_database();
~~~

Hai PID phải khác nhau.

### Bước 2 — Quan sát từ session quản trị/giám sát

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    backend_start,
    xact_start
FROM pg_stat_activity
WHERE application_name IN ('lab-session-a', 'lab-session-b')
ORDER BY application_name;
~~~

Kết quả cho thấy hai backend và application name riêng biệt.

### Bước 3 — Quan sát trạng thái transaction

Session A:

~~~sql
BEGIN;
SELECT pg_sleep(5);
COMMIT;
~~~

Trong lúc A đang chạy `pg_sleep`, session giám sát truy vấn `pg_stat_activity` và quan sát `state = 'active'`. Nếu A mở transaction rồi không chạy câu lệnh tiếp theo, trạng thái có thể chuyển thành `idle in transaction`.

Để quan sát rõ trạng thái `idle in transaction`, chạy riêng trong Session A và dừng sau SELECT:

~~~sql
BEGIN;
SELECT 1;
-- Tạm dừng, chưa COMMIT hoặc ROLLBACK.
~~~

Trong thời gian dừng, dùng session giám sát xem `pg_stat_activity`. Sau khi quan sát xong, quay lại A:

~~~sql
ROLLBACK;
~~~

Không chạy sleep dài trên production; đây chỉ là thao tác minh họa trong lab.

### Bước 4 — Quan sát session state

Session A:

~~~sql
SET application_name = 'lab-session-a-custom';
SHOW application_name;
~~~

Sau đó trả connection về pool và mượn lại đúng connection nếu có thể. Nếu không có reset, giá trị session có thể vẫn còn. Thí nghiệm này cho thấy vì sao pool cần reset state hoặc ứng dụng cần tránh phụ thuộc vào state tùy ý.

### Bước 5 — So sánh SET LOCAL

~~~sql
BEGIN;
SET LOCAL application_name = 'temporary-lab-operation';
SHOW application_name;
COMMIT;

SHOW application_name;
~~~

Sau COMMIT, giá trị transaction-local được hoàn nguyên về giá trị session trước đó.

### Bước 6 — Quan sát temporary table

Session A:

~~~sql
CREATE TEMP TABLE temp_session_demo (
    id INTEGER PRIMARY KEY
);

INSERT INTO temp_session_demo VALUES (1);

SELECT * FROM temp_session_demo;
~~~

Session B thử:

~~~sql
SELECT * FROM temp_session_demo;
~~~

B không nhìn thấy temporary table của A vì temporary table thuộc session tạo ra nó. Khi A đóng session, temporary table được dọn theo vòng đời session.

### Bước 7 — Kết thúc và dọn lab

~~~sql
DROP TABLE IF EXISTS temp_session_demo;
~~~

Nếu bảng là temporary table, chỉ cần kết thúc session A để PostgreSQL dọn nó. Không cần chạy câu DROP từ session B.

## 21. Những lỗi thường gặp khi quản lý kết nối

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Mở connection mới cho mỗi câu SQL | Handshake/authentication lặp lại, nhiều backend churn | Dùng pool hoặc connection sống theo vòng đời hợp lý |
| Quên trả connection về pool | Pool cạn dù query đã xong | finally/try-with-resources/context manager |
| Dùng pool.query cho BEGIN/UPDATE/COMMIT riêng lẻ | Các câu có thể chạy trên connection khác nhau | Mượn một client xuyên suốt transaction |
| Pool max đặt riêng từng instance mà quên autoscaling | Tổng connection vượt max_connections | Tính ngân sách toàn hệ thống |
| Pool quá lớn để “tăng tốc” | Nhiều backend tranh CPU/memory/lock | Benchmark và giới hạn concurrency |
| Để session state rò rỉ giữa request | Role/search_path/tenant context sai | SET LOCAL, reset state, test pool reuse |
| Giữ transaction trong lúc gọi API ngoài | Giữ connection/lock lâu, tăng contention | Commit ngắn, outbox/workflow |
| Dùng transaction pooling nhưng phụ thuộc temp table/session lock | Trạng thái có thể biến mất hoặc nằm ở backend khác | Session pooling hoặc đổi thiết kế |
| Không phân biệt connection timeout và statement timeout | Không kiểm soát đúng nơi bị chờ | Đặt timeout riêng theo mục đích |
| Retry vô hạn khi DB quá tải | Retry storm làm server nặng hơn | Backoff, jitter, giới hạn retry |
| Coi reconnect là tiếp tục session cũ | Mất session state và transaction cũ | Khởi tạo session mới có kiểm soát |
| Không xử lý COMMIT mất phản hồi | Có thể tạo thao tác trùng khi retry | Idempotency key và tra cứu kết quả |
| Health check chạy quá dày | Tạo tải không cần thiết | Tần suất phù hợp và dùng pool validation |
| Shutdown đột ngột | Request/transaction bị gián đoạn | Drain request và đóng pool có kiểm soát |

## 22. Bài tập tự luyện có đáp án

### Bài 1 — Connection và transaction

Sau khi COMMIT, connection có tự đóng không?

**Đáp án:** Không. COMMIT kết thúc transaction; connection/session có thể tiếp tục được sử dụng cho transaction tiếp theo.

### Bài 2 — Session

Một connection chạy `SET search_path = app` rồi trả về pool. Request tiếp theo mượn đúng connection đó có thể thấy search_path nào?

**Đáp án:** Có thể vẫn là `app` nếu pool không reset session state. Không nên giả định connection được trả về đã tự xóa mọi thay đổi.

### Bài 3 — SET LOCAL

Muốn đặt statement_timeout chỉ trong một transaction, nên dùng SET hay SET LOCAL?

**Đáp án:** Dùng `SET LOCAL` bên trong transaction. Giá trị được hoàn nguyên khi transaction kết thúc.

### Bài 4 — Pool

Pool có max=8 và cả 8 connection đều đang được mượn. Request thứ 9 sẽ thế nào?

**Đáp án:** Request phải chờ connection được trả về hoặc nhận lỗi khi hết thời gian chờ lấy connection, tùy cấu hình pool.

### Bài 5 — Ngân sách tổng

Có 5 instance API, mỗi instance pool max=12. Chưa tính worker, tổng số connection tối đa từ API là bao nhiêu?

**Đáp án:** 5 × 12 = 60 connection. Cần cộng thêm worker, reporting, migration, monitoring và quản trị để so với ngân sách database.

### Bài 6 — Pool lớn

Tăng pool max từ 20 lên 100 có luôn tăng throughput không?

**Đáp án:** Không. Nếu database đã bão hòa CPU, I/O hoặc lock, thêm connection có thể làm contention nặng hơn. Phải đo latency và throughput.

### Bài 7 — Transaction qua hai connection

BEGIN chạy trên client A, UPDATE chạy trên client B, COMMIT chạy trên A. UPDATE có thuộc transaction A không?

**Đáp án:** Không. Transaction gắn với session/connection. Mọi câu lệnh phải dùng cùng connection.

### Bài 8 — Node pg

Khi transaction có nhiều câu lệnh, nên dùng `pool.query` nhiều lần hay lấy `client = await pool.connect()`?

**Đáp án:** Lấy một client và dùng client đó cho BEGIN, mọi câu lệnh, COMMIT/ROLLBACK; cuối cùng release client.

### Bài 9 — Python pool

Khi thoát `with pool.connection()`, connection được đóng vật lý hay trả về pool?

**Đáp án:** Theo API psycopg_pool, connection được trả về pool để tái sử dụng; context manager cũng quản lý transaction theo quy tắc của thư viện.

### Bài 10 — JDBC

Với HikariCP, gọi `Connection.close()` trên connection mượn từ DataSource thường có nghĩa gì?

**Đáp án:** Trả connection về pool, không nhất thiết đóng socket vật lý. Pool quản lý vòng đời thực tế.

### Bài 11 — Session pooling và transaction pooling

Một ứng dụng dùng temporary table qua nhiều transaction. Transaction pooling có an toàn theo giả định session cố định không?

**Đáp án:** Không. Backend có thể thay đổi giữa các transaction; temporary table thuộc session server. Cần session pooling hoặc thiết kế khác đã được kiểm thử.

### Bài 12 — Statement pooling

Một nghiệp vụ cần BEGIN, ba UPDATE và COMMIT. Statement pooling có phù hợp không?

**Đáp án:** Không. Chế độ này gán server connection theo statement và không hỗ trợ transaction nhiều câu theo cách ứng dụng cần.

### Bài 13 — work_mem

Nếu work_mem đặt 64 MB, một backend chỉ có thể dùng tối đa 64 MB cho toàn bộ query không?

**Đáp án:** Không. work_mem áp dụng cho từng operation sort/hash phù hợp; một query có nhiều operation và parallel worker, nhiều session đồng thời nên tổng bộ nhớ có thể cao hơn.

### Bài 14 — Idle in transaction

Vì sao một session idle in transaction lâu có thể gây hại dù không chạy CPU?

**Đáp án:** Nó có thể giữ lock, snapshot và connection, làm transaction khác chờ và cản trở vacuum dọn phiên bản hàng cũ.

### Bài 15 — Timeout

Connection đã mở thành công nhưng SELECT chạy 30 giây. Connection timeout có hủy SELECT đó không?

**Đáp án:** Không. Connection timeout áp dụng khi thiết lập kết nối; cần statement_timeout hoặc deadline phía ứng dụng cho truy vấn.

### Bài 16 — Reconnect

Sau khi connection bị mất, prepared statement và temporary table cũ còn trên session mới không?

**Đáp án:** Không. Reconnect tạo session mới; các trạng thái gắn với session cũ không được bảo toàn.

### Bài 17 — COMMIT mất phản hồi

Client gửi COMMIT rồi mất kết nối trước khi nhận phản hồi. Có thể chắc chắn transaction rollback không?

**Đáp án:** Không. Server có thể đã commit. Cần tra cứu bằng request ID/idempotency key trước khi thử lại thao tác không idempotent.

### Bài 18 — Shutdown

Ứng dụng nên đóng pool ngay khi nhận tín hiệu shutdown hay sau khi drain request?

**Đáp án:** Ngừng nhận request mới, chờ hoặc hủy công việc đang chạy theo grace period, trả connection rồi đóng pool có kiểm soát.

## 23. Checklist thiết kế kết nối ứng dụng

1. Driver và phiên bản client có được hỗ trợ không?
2. Host, port, database và authentication có đúng không?
3. TLS có xác minh certificate/hostname theo yêu cầu không?
4. Secret có được lưu ngoài source code và log không?
5. application_name có giúp nhận diện nguồn kết nối không?
6. Pool được tạo một lần theo vòng đời ứng dụng chưa?
7. Mọi nhánh code có trả connection về pool không?
8. Transaction nhiều câu có dùng cùng connection/client không?
9. Tổng pool tối đa qua tất cả instance có nằm trong ngân sách server không?
10. Có tính cả worker, migration, reporting, monitoring và DBA không?
11. Pool acquisition timeout và connection timeout có được đặt phù hợp không?
12. Statement timeout, lock timeout và idle-in-transaction timeout có được xem xét không?
13. Session state có thể rò rỉ giữa request không?
14. Có dùng SET LOCAL cho cấu hình theo transaction không?
15. Pooling mode có tương thích prepared statement, temporary table, LISTEN và advisory lock không?
16. Có giám sát active/idle/idle-in-transaction và pool waiters không?
17. Có theo dõi backend, memory, temp file, WAL, lock và query latency không?
18. Reconnect có khởi tạo lại trạng thái cần thiết không?
19. Retry có giới hạn, backoff và idempotency phù hợp không?
20. Shutdown có drain request, trả connection và đóng pool đúng thứ tự không?

## 24. Ghi nhớ cốt lõi

**Connection là kênh giao tiếp; session là ngữ cảnh làm việc phía server; transaction là đơn vị thao tác gắn với một session cụ thể.** Connection có thể tồn tại qua nhiều transaction, và một connection được trả về pool có thể được request khác tái sử dụng.

Trong PostgreSQL, hãy ghi nhớ:

- Một client connection thông thường được phục vụ bởi backend process riêng; kết nối quá nhiều tiêu thụ tài nguyên.
- Connection pool tái sử dụng kết nối và giới hạn concurrency; pool size phải được tính trên toàn bộ instance.
- Transaction nhiều câu phải dùng cùng connection/client.
- Session state có thể tồn tại sau request; transaction pooling không bảo đảm backend cố định giữa các transaction.
- work_mem áp dụng theo operation; tổng memory có thể lớn hơn con số cấu hình khi có nhiều operation/session/worker.
- Idle in transaction có thể giữ lock và snapshot; transaction cần ngắn.
- Timeout kết nối, câu lệnh, khóa và transaction nhàn rỗi giải quyết các vấn đề khác nhau.
- Giám sát cả PostgreSQL backend lẫn hàng đợi/metric của pool ứng dụng.
- Khi connection mất, session cũ không còn; nếu COMMIT mất phản hồi, phải xác minh kết quả trước khi retry.
- Shutdown cần drain request và đóng pool có kiểm soát.

Một ứng dụng kết nối database tốt cần **giới hạn số kết nối, quản lý session state, giữ transaction ngắn, trả connection đúng lúc và quan sát được tài nguyên phía server**. Đây là nền tảng để xây dựng dịch vụ dữ liệu ổn định, có khả năng mở rộng và vận hành đáng tin cậy.
