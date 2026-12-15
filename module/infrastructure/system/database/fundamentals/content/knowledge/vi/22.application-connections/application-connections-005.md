# Trạng thái phiên, cấu hình giao dịch và rủi ro khi tái sử dụng kết nối

Một backend nhận request của khách hàng A, mở kết nối PostgreSQL, đặt múi giờ và tenant rồi truy vấn đơn hàng. Sau khi hoàn tất, connection được trả về pool. Request tiếp theo của khách hàng B có thể nhận đúng connection vật lý đó. Nếu trạng thái phiên của A vẫn còn, truy vấn của B có thể chạy với múi giờ, role, schema tìm kiếm hoặc tenant context của A.

Đây là một rủi ro quan trọng khi ứng dụng **tái sử dụng kết nối database**. Một connection không phải một đường ống vô trạng thái: nó có transaction hiện hành, tham số session, role, đối tượng tạm, prepared statement và những trạng thái khác. Pool giúp tiết kiệm chi phí mở kết nối, nhưng ứng dụng phải quản lý ranh giới giữa các request một cách rõ ràng.

Bài học này thuộc chương **Kết nối ứng dụng** của học phần **DATABASE_FUNDAMENTALS**. Nội dung giải thích vòng đời kết nối, trạng thái phiên, cấu hình transaction, connection pool, hành vi khi lỗi và các cách ngăn trạng thái rò rỉ giữa những lần sử dụng. Ví dụ SQL tập trung vào PostgreSQL; các pooler và driver khác có thể có hành vi khác, cần kiểm tra tài liệu phiên bản đang dùng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt connection vật lý tới DBMS với connection logic mà ứng dụng mượn từ pool.
2. Phân biệt **session state** với **transaction state** và xác định thời gian tồn tại của từng loại.
3. Giải thích autocommit, BEGIN/COMMIT/ROLLBACK, SAVEPOINT và cấu hình isolation level.
4. Nhận diện các trạng thái phiên có thể rò giữa request: role, search_path, timezone, session variables, temporary objects, prepared statements và advisory locks.
5. Mô tả sự khác nhau giữa session pooling, transaction pooling và statement pooling.
6. Hiểu giới hạn khi dùng PgBouncer hoặc pooler tương tự, đặc biệt với tính năng phụ thuộc session.
7. Thiết kế quy trình checkout, dùng transaction, rollback khi lỗi và reset connection trước khi tái sử dụng.
8. Xử lý timeout, connection bị đứt, transaction ở trạng thái lỗi và kết quả COMMIT không xác định.
9. Theo dõi pool saturation, transaction kéo dài, idle-in-transaction và rò rỉ kết nối.
10. Viết checklist kiểm thử để bảo đảm trạng thái của request trước không ảnh hưởng request sau.

## 2. Connection vật lý và connection logic

### 2.1. Một connection có trạng thái

Khi ứng dụng kết nối PostgreSQL, máy chủ tạo một backend process phục vụ session đó. Session có thể duy trì nhiều trạng thái qua các câu lệnh:

- Role hiện hành và session authorization.
- Các tham số cấu hình như timezone, search_path, statement_timeout.
- Transaction đang mở hoặc trạng thái transaction đã lỗi.
- Temporary table, cursor, prepared statement.
- LISTEN subscriptions và session-level advisory locks.
- Trạng thái giao thức, thông tin client và thống kê session.

Một kết nối đã xác thực không tự trở về trạng thái ban đầu sau mỗi câu SQL. Nếu ứng dụng thực hiện SET search_path hoặc SET ROLE, thay đổi có thể tiếp tục tồn tại sau COMMIT. Muốn giới hạn một tham số trong transaction, dùng SET LOCAL; SET thông thường trong transaction vẫn có thể tồn tại sau COMMIT. Nếu transaction chứa SET bị ROLLBACK, thay đổi đó cũng được hoàn nguyên.

### 2.2. Connection logic trong ứng dụng

Ứng dụng thường dùng pool để quản lý một tập connection vật lý. Mỗi request mượn một connection trong thời gian cần thiết rồi trả lại pool:

~~~text
Request A                 Connection Pool                 PostgreSQL
   |                            |                              |
   |---- acquire connection --->|                              |
   |                            |---- borrow backend --------->|
   |---- SQL / transaction ----------------------------------->|
   |<--------------------------- results ----------------------|
   |---- release connection --->|                              |
   |                            |---- keep backend available ->|
   |                                                           |
Request B                                                       |
   |---- acquire connection --->|                              |
   |                            |---- reuse same backend ------>|
   |---- SQL / transaction ----------------------------------->|
~~~

Ở đây, request A và request B có thể sử dụng cùng một session database dù là hai request logic khác nhau. Vì vậy, ranh giới request phải có quy tắc rõ về transaction và session state.

Trong nhiều pool API, gọi close() trên connection wrapper chỉ trả connection về pool; nó không đóng socket/backend PostgreSQL. Chỉ pool mới quyết định lúc nào connection vật lý thực sự bị loại bỏ. Vì thế, không dùng việc gọi close/release như bằng chứng rằng session state đã biến mất.

### 2.3. Vì sao pool được dùng?

Tạo một kết nối database có thể cần:

- Thiết lập TCP và TLS.
- Xác thực principal.
- Khởi tạo backend/session.
- Nạp cấu hình và chuẩn bị tài nguyên phía máy chủ.

Nếu mỗi request mở rồi đóng một kết nối mới, chi phí bắt tay và xác thực tăng, đồng thời có thể tạo connection storm khi lưu lượng tăng đột biến.

Pool giữ một số connection sẵn sàng để request mượn dùng. Lợi ích gồm:

- Giảm chi phí kết nối lặp lại.
- Giới hạn số kết nối đồng thời từ một ứng dụng.
- Điều phối request khi database có giới hạn connection.
- Tập trung cấu hình timeout, validation và reset.

Pool không tự làm truy vấn nhanh hơn, không tự sửa transaction sai và không tự bảo vệ khỏi session state leakage nếu cấu hình reset không đầy đủ.

### 2.4. Ba vòng đời cần phân biệt

| Đối tượng | Bắt đầu | Kết thúc | Ví dụ trạng thái |
|---|---|---|---|
| Request logic | Ứng dụng nhận request | Request hoàn tất hoặc thất bại | User/tenant, correlation ID |
| Transaction | BEGIN hoặc transaction implicit | COMMIT/ROLLBACK | Snapshot, locks, writes |
| Database session | Kết nối vật lý được thiết lập | Backend disconnect | SET, role, temp table, prepared statement |

Request có thể ngắn hơn session rất nhiều. Một transaction có thể nằm trong request; nhưng session có thể sống qua hàng nghìn request khi pool tái sử dụng connection.

## 3. Session state và transaction state

### 3.1. Session state là gì?

Session state là trạng thái gắn với kết nối database và có thể tồn tại qua nhiều transaction. Ví dụ PostgreSQL:

~~~sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SET search_path TO app, public;
SET statement_timeout = '5s';
SET ROLE report_reader;
~~~

Các thay đổi trên thường còn hiệu lực sau COMMIT cho đến khi được reset, bị thay đổi lần nữa hoặc session kết thúc. Vì thế, không nên đặt các giá trị phụ thuộc request bằng SET thông thường rồi giả định pool sẽ tự xóa.

### 3.2. Transaction state là gì?

Transaction state tồn tại trong một transaction:

- Snapshot/visibility rules.
- Row/table locks được giữ bởi transaction.
- Các thay đổi dữ liệu chưa commit.
- Savepoints.
- Thiết lập transaction-local như SET LOCAL.
- Trạng thái lỗi sau khi một statement thất bại.

Khi transaction kết thúc bằng COMMIT hoặc ROLLBACK, transaction state được giải phóng theo quy tắc DBMS. Session state không nhất thiết bị xóa.

### 3.3. Bảng phân biệt

| Thay đổi | Phạm vi thông thường | Có tự mất sau COMMIT? |
|---|---|---|
| `SET TIME ZONE` | Session | Không |
| `SET search_path` | Session | Không |
| `SET ROLE` | Session | Không, trừ khi reset |
| `SET LOCAL ...` | Transaction | Có |
| `SET TRANSACTION ISOLATION LEVEL ...` | Transaction hiện tại | Hết khi transaction kết thúc |
| Temporary table | Session, tùy ON COMMIT | Không mặc định |
| Prepared statement SQL PREPARE | Session | Không |
| Transaction row locks | Transaction | Có |
| Session advisory lock | Session | Không, phải unlock hoặc đóng session |
| Transaction advisory lock | Transaction | Có |

Đây là phân loại tổng quát; cú pháp và phạm vi có thể khác giữa DBMS. Trong PostgreSQL, phân biệt rõ SET, SET LOCAL và SET TRANSACTION là đặc biệt quan trọng khi dùng pool.

### 3.4. Ví dụ trạng thái rò rỉ

Session của request A:

~~~sql
BEGIN;
SET search_path TO tenant_a, public;
SET TIME ZONE 'Asia/Ho_Chi_Minh';
COMMIT;
~~~

Request B mượn lại connection:

~~~sql
SELECT * FROM orders;
~~~

Nếu search_path chưa được reset, câu SELECT không schema-qualify có thể truy cập đối tượng trong schema ngoài dự kiến. Nếu múi giờ còn giữ, cách hiển thị hoặc diễn giải timestamp của B cũng có thể khác.

Đối với trạng thái tenant, hậu quả có thể là truy cập sai dữ liệu hoặc vượt tenant boundary. Vì vậy, trạng thái session phải được xem như một phần của ranh giới bảo mật.

## 4. Transaction boundary và autocommit

### 4.1. Autocommit

Trong chế độ autocommit, mỗi statement ngoài transaction tường minh được chạy như một transaction riêng và tự commit nếu thành công. Đây là cách hoạt động mặc định của nhiều client SQL và driver, nhưng API và cấu hình cụ thể có thể khác.

Ví dụ trong psql:

~~~sql
UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100;
~~~

Nếu autocommit đang bật và statement thành công, thay đổi được commit khi statement hoàn tất. Nếu cần nhiều thao tác cùng thành công hoặc cùng thất bại, phải mở transaction tường minh.

### 4.2. Transaction tường minh

~~~sql
BEGIN;

UPDATE app.accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE app.accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
~~~

Transaction đảm bảo các thao tác thuộc cùng đơn vị commit/rollback. Ứng dụng phải kiểm tra điều kiện nghiệp vụ và số dòng cập nhật; BEGIN/COMMIT không tự bảo đảm logic chuyển tiền đúng nếu câu lệnh thiếu điều kiện hoặc tài khoản không tồn tại.

### 4.3. Rollback khi lỗi

Trong PostgreSQL, sau một statement lỗi bên trong transaction, transaction thường chuyển sang trạng thái aborted. Các statement tiếp theo sẽ bị từ chối cho tới khi rollback hoặc rollback về savepoint phù hợp.

~~~sql
BEGIN;

UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100;

-- Một câu lệnh tiếp theo phát sinh lỗi.
-- Transaction ở trạng thái lỗi.

ROLLBACK;
~~~

Ứng dụng phải bảo đảm mọi đường thoát đều kết thúc transaction. Nếu exception xảy ra mà code vẫn trả connection về pool khi transaction chưa rollback, connection có thể không dùng được hoặc ảnh hưởng request kế tiếp.

### 4.4. Savepoint không thay thế transaction cleanup

~~~sql
BEGIN;

SAVEPOINT before_optional_step;

-- Thao tác tùy chọn có thể thất bại.
UPDATE app.orders
SET status = 'REVIEW'
WHERE order_id = 100;

ROLLBACK TO SAVEPOINT before_optional_step;

COMMIT;
~~~

Savepoint cho phép rollback một phần công việc. Sau khi rollback về savepoint, transaction bên ngoài vẫn mở và vẫn phải COMMIT hoặc ROLLBACK trước khi trả connection về pool.

Một số ORM gọi thao tác lồng transaction là nested transaction nhưng thực tế ánh xạ sang SAVEPOINT trong cùng transaction vật lý. Không giả định rằng mỗi khối transaction lồng nhau tạo một transaction database độc lập; hãy kiểm tra semantics của ORM/driver.

### 4.5. Ranh giới transaction nên ngắn và rõ

Không giữ transaction trong lúc:

- Chờ người dùng nhập liệu hoặc xác nhận.
- Gọi HTTP API lâu hoặc chờ dịch vụ bên ngoài.
- Chờ một tác vụ không liên quan tới DB.
- Xử lý file lớn hoặc tính toán kéo dài không cần giữ snapshot/locks.

Transaction dài giữ locks lâu, có thể chặn giao dịch khác, giữ snapshot cũ, làm tăng áp lực vacuum và khiến pool hết connection.

## 5. Đặt cấu hình trong đúng phạm vi

### 5.1. SET, SET LOCAL và SET TRANSACTION trong PostgreSQL

**SET** thay đổi cấu hình session:

~~~sql
SET TIME ZONE 'UTC';
~~~

**SET LOCAL** chỉ thay đổi cấu hình trong transaction hiện tại:

~~~sql
BEGIN;
SET LOCAL TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT now();
COMMIT;
~~~

Sau COMMIT hoặc ROLLBACK, giá trị local trở lại giá trị trước transaction. SET LOCAL chạy ngoài transaction tường minh không tạo trạng thái hữu ích kéo dài; cần đặt nó sau BEGIN.

**SET TRANSACTION** đặt thuộc tính cho transaction hiện tại:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT COUNT(*) FROM app.orders;
COMMIT;
~~~

Trong PostgreSQL, isolation level phải được đặt trước truy vấn hoặc thao tác dữ liệu đầu tiên của transaction. Cần kiểm tra thứ tự gọi trong driver/ORM; nếu framework đã tự chạy một câu lệnh thì có thể quá muộn để thay đổi isolation level.

### 5.2. Nên đặt isolation theo transaction

Nếu một số thao tác cần mức cô lập khác nhau, hãy đặt theo từng transaction thay vì thay đổi mặc định session dùng chung:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Thực hiện toàn bộ đơn vị nghiệp vụ cần serializable.
COMMIT;
~~~

SERIALIZABLE có thể phát sinh serialization failure và cần retry toàn bộ transaction. Không nâng mọi request lên SERIALIZABLE chỉ để tránh phân tích một quy tắc nghiệp vụ cụ thể.

### 5.3. Tham số timeout

PostgreSQL có các tham số hữu ích:

| Tham số | Mục đích |
|---|---|
| `statement_timeout` | Giới hạn thời gian chạy một statement. |
| `lock_timeout` | Giới hạn thời gian chờ một khóa. |
| `idle_in_transaction_session_timeout` | Đóng session đang idle trong transaction quá thời gian quy định. |
| `idle_session_timeout` | Đóng session idle ngoài transaction; cần cân nhắc khi dùng pool. |
| `transaction_timeout` | Giới hạn tổng thời gian transaction ở các phiên bản PostgreSQL hỗ trợ. |

Ví dụ transaction-local:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '3s';
SET LOCAL lock_timeout = '500ms';
-- Các truy vấn trong transaction
COMMIT;
~~~

Không đặt timeout quá thấp một cách tùy tiện: có thể gây lỗi giả khi tải cao hoặc truy vấn hợp lệ cần thời gian. Cần phối hợp timeout của driver, pool, pooler, DBMS và dịch vụ gọi ứng dụng.

### 5.4. Timeout của pool và timeout của DBMS khác nhau

- **Pool acquisition timeout:** request chờ bao lâu để mượn được connection.
- **Connect timeout:** thời gian thiết lập kết nối vật lý.
- **Statement/query timeout:** thời gian một câu truy vấn được phép chạy.
- **Lock timeout:** thời gian chờ khóa.
- **Idle-in-transaction timeout:** thời gian transaction được phép mở nhưng không hoạt động.
- **Socket/network timeout:** thời gian chờ dữ liệu qua mạng.

Các timeout cần có thứ tự hợp lý. Ví dụ, timeout chờ connection của request không nên ngắn hơn thời gian mà ứng dụng sẵn sàng chờ pool; query timeout và socket timeout phải được phối hợp để ứng dụng có thể nhận và xử lý lỗi có kiểm soát.

## 6. Các chế độ connection pooling

### 6.1. Session pooling

Ở **session pooling**, pooler giữ một backend database cho client trong toàn bộ thời gian session client còn tồn tại:

- Một client được gắn với một server connection.
- Session state có thể tồn tại qua nhiều transaction.
- Các tính năng phụ thuộc session như temporary table, LISTEN, session advisory lock và prepared statement thường hoạt động theo semantics bình thường.
- Số backend server vẫn cần được giới hạn và giám sát.

Session pooling dễ tương thích với ứng dụng cũ nhưng giảm khả năng chia sẻ một tập backend nhỏ giữa nhiều client đang kết nối lâu.

### 6.2. Transaction pooling

Ở **transaction pooling**, pooler chỉ gắn server connection với client trong thời gian một transaction. Khi transaction kết thúc, backend được trả về pool và có thể phục vụ client khác:

~~~text
Client A -- BEGIN / statements / COMMIT --> Server connection 1
                                               |
                                               v
                                        returned to pool
                                               |
Client B -- BEGIN / statements / COMMIT --> Server connection 1
~~~

Lợi ích:

- Có thể phục vụ nhiều client logic hơn số backend vật lý.
- Connection server được chia sẻ giữa các client khi transaction kết thúc.
- Phù hợp với ứng dụng có transaction ngắn và không phụ thuộc session state.

Giới hạn:

- Không được giả định request kế tiếp sẽ nhận cùng backend session.
- Trạng thái session không được bảo đảm giữ nguyên giữa các transaction của một client.
- Các tính năng như session-level advisory lock, LISTEN, temporary table tồn tại qua transaction, SQL PREPARE phụ thuộc session hoặc thay đổi session bằng SET có thể không tương thích.
- Cần kiểm tra hỗ trợ prepared statement của pooler theo phiên bản và cấu hình cụ thể; không suy luận rằng mọi loại prepared statement đều được hỗ trợ như session pooling.

### 6.3. Statement pooling

Ở **statement pooling**, backend có thể được trả về pool sau mỗi statement. Chế độ này hạn chế mạnh hơn:

- Không hỗ trợ transaction nhiều statement do ứng dụng điều khiển.
- Không dựa vào session state giữa các câu lệnh.
- Không phù hợp với nhiều ORM hoặc quy trình nghiệp vụ cần nhiều câu SQL trong một transaction.

Chỉ chọn statement pooling khi workload và driver được thiết kế rõ cho giới hạn đó.

### 6.4. So sánh

| Tính năng | Session pooling | Transaction pooling | Statement pooling |
|---|---|---|---|
| Backend gắn với client | Toàn session | Trong transaction | Trong statement |
| Nhiều statement trong transaction | Có | Có | Không |
| Session SET/SET ROLE | Có, theo session | Không nên phụ thuộc | Không nên phụ thuộc |
| Temporary table qua nhiều transaction | Có | Không bảo đảm | Không |
| Session advisory lock | Có | Không nên dùng | Không |
| LISTEN subscription | Có | Không nên dùng | Không |
| Transaction advisory lock | Có trong transaction | Có trong transaction | Không dùng qua nhiều statement |
| Prepared statement | Theo DBMS/session | Phụ thuộc pooler/version/config | Phụ thuộc pooler/version/config; thường không phù hợp |

Bảng này mô tả nguyên tắc thiết kế. Tính năng cụ thể có thể được pooler mô phỏng hoặc hỗ trợ thêm theo phiên bản; phải đối chiếu tài liệu và cấu hình triển khai.

## 7. PgBouncer và các tính năng phụ thuộc session

### 7.1. PgBouncer giải quyết điều gì?

PgBouncer là connection pooler cho PostgreSQL. Nó nhận kết nối từ client rồi điều phối các kết nối server tới PostgreSQL theo chế độ pool được cấu hình.

Các chế độ phổ biến:

- `session`: server connection được gắn với client session.
- `transaction`: server connection được gắn trong transaction.
- `statement`: server connection được gắn cho một statement.

Chế độ pooling là quyết định kiến trúc. Ứng dụng cần biết mình đang kết nối trực tiếp tới PostgreSQL hay thông qua PgBouncer và pool mode nào đang được dùng.

### 7.2. Các tính năng thường không phù hợp với transaction pooling

| Tính năng | Vì sao có rủi ro? | Hướng xử lý |
|---|---|---|
| `SET`/`RESET` ở session | Transaction sau có thể dùng backend khác; session state không được giữ theo client. | Dùng transaction-local setting trong transaction hoặc cấu hình tham số được pooler hỗ trợ. |
| `SET ROLE`/`SET SESSION AUTHORIZATION` | Role/session identity có thể không còn đúng khi backend được đổi. | Thiết kế role kết nối ổn định; đặt phạm vi bằng cơ chế được pooler hỗ trợ. |
| Temporary table giữ qua transaction | Backend khác có thể không có bảng tạm đó; backend cũ có thể giữ lại. | Dùng bảng thường có khóa phạm vi, hoặc temp table `ON COMMIT DROP` trong một transaction nếu phù hợp. |
| Session advisory lock | Lock gắn với backend session, không nhất thiết với client logic. | Dùng transaction-level advisory lock nếu lock chỉ cần trong transaction. |
| `LISTEN` | Subscription gắn với session server. | Dùng session pooling hoặc dịch vụ listener chuyên biệt. |
| Cursor giữ qua transaction | Cursor phụ thuộc session và trạng thái transaction. | Dùng cursor trong cùng transaction hoặc thay đổi thiết kế. |
| `currval()`/trạng thái sequence theo session | Giá trị hiện hành gắn với session server. | Dùng `INSERT ... RETURNING` để lấy khóa vừa tạo. |
| `pg_backend_pid()` | Backend có thể đổi giữa các transaction. | Không dùng PID backend làm định danh client hoặc request. |

### 7.3. Transaction-local setting là lựa chọn an toàn hơn

Trong transaction pooling, thay đổi chỉ cần trong một transaction nên được đặt trong chính transaction:

~~~sql
BEGIN;

SET LOCAL search_path = app, public;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL statement_timeout = '3s';

SELECT order_id, status
FROM app.orders
WHERE order_id = 100;

COMMIT;
~~~

Schema-qualify tên bảng vẫn là cách rõ ràng và ít phụ thuộc session hơn. `SET LOCAL` không cho phép giữ giá trị qua transaction; điều đó phù hợp với pooler transaction vì backend có thể được đổi sau COMMIT.

### 7.4. Prepared statement và phiên bản pooler

Driver có thể dùng prepared statement ở cấp giao thức PostgreSQL hoặc câu lệnh SQL PREPARE. Đây không phải lúc nào cũng cùng một cơ chế.

- Prepared statement SQL truyền thống được tạo trong session và tồn tại theo vòng đời session.
- Một số phiên bản PgBouncer hỗ trợ prepared statement ở cấp giao thức trong transaction pooling khi bật cấu hình liên quan, ví dụ `max_prepared_statements`.
- Hỗ trợ phụ thuộc phiên bản pooler, cấu hình và hành vi driver; không áp dụng mặc định cho mọi prepared statement hoặc mọi pooler.

Nếu ứng dụng cần prepared statement qua pooler, kiểm tra đúng loại driver, protocol mode và phiên bản PgBouncer. Thử bằng nhiều transaction và nhiều server backend trước khi đưa vào production.

### 7.5. Không trông chờ pooler tự reset mọi trạng thái ứng dụng

Pooler có thể có lệnh reset server connection hoặc cơ chế theo dõi một số tham số, nhưng điều đó không thay thế hợp đồng sử dụng connection của ứng dụng. Hãy:

1. Xác định pool mode.
2. Liệt kê session feature mà ứng dụng dùng.
3. Đối chiếu feature với tài liệu phiên bản pooler.
4. Chọn cơ chế transaction-local hoặc loại bỏ phụ thuộc session.
5. Kiểm thử trên chính cấu hình pooler đang triển khai.

## 8. Những trạng thái dễ rò rỉ khi tái sử dụng connection

### 8.1. search_path và object resolution

`search_path` quyết định schema nào được tìm khi câu lệnh không ghi rõ schema:

~~~sql
SET search_path TO tenant_a, public;
SELECT * FROM orders;
~~~

Nếu request sau nhận lại session đó và chỉ chạy `SELECT * FROM orders`, nó có thể truy cập bảng trong schema tenant A. Điều này vừa là lỗi đúng dữ liệu vừa có thể là lỗi bảo mật.

Biện pháp:

- Ưu tiên schema-qualify object, ví dụ `app.orders`.
- Nếu cần thay đổi theo transaction, dùng `SET LOCAL search_path`.
- Không cho role không tin cậy có quyền CREATE trên schema nằm trong search_path của function quyền cao.
- Reset session state theo hợp đồng của pool.

### 8.2. Role và session authorization

SET ROLE có thể thay đổi quyền hiệu lực của session và tiếp tục có hiệu lực sau COMMIT:

~~~sql
SET ROLE report_reader;
-- Các câu lệnh tiếp theo chạy với role hiện hành đó.
RESET ROLE;
~~~

Nếu code quên RESET ROLE trước khi trả connection, request sau có thể bị thiếu quyền hoặc chạy dưới role không dự kiến. Trường hợp nguy hiểm hơn là session authorization hoặc quyền quản trị bị giữ lại.

Khi chỉ cần đổi role trong một transaction, có thể dùng SET LOCAL ROLE:

~~~sql
BEGIN;
SET LOCAL ROLE report_reader;
SELECT order_id, status FROM app.orders;
COMMIT;
~~~

Role local được hoàn nguyên khi transaction kết thúc. Ưu tiên dùng login role ổn định và membership được thiết kế trước; nếu phải dùng SET ROLE ở phạm vi session, luôn RESET ROLE trước khi release connection và xác minh trạng thái sau đó.

### 8.3. Timezone, locale và các tham số runtime

Các tham số như timezone, datestyle, search_path, statement_timeout, lock_timeout, application_name hoặc cấu hình planner có thể làm thay đổi cách truy vấn hoạt động.

Ví dụ:

~~~sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT now();
~~~

`timestamptz` biểu diễn một thời điểm; timezone session ảnh hưởng cách hiển thị và diễn giải một số giá trị đầu vào/đầu ra. Nếu request A thay đổi timezone mà request B không biết, kết quả hiển thị hoặc logic ngày giờ của B có thể khác mong đợi.

Với cấu hình phụ thuộc request, dùng transaction-local setting hoặc truyền timezone tường minh trong logic ứng dụng.

### 8.4. Temporary table

Temporary table PostgreSQL thường tồn tại trong session:

~~~sql
CREATE TEMP TABLE work_items (
    item_id BIGINT PRIMARY KEY
);
~~~

Nếu bảng tạm mặc định tồn tại đến khi session kết thúc, request khác dùng lại cùng backend có thể thấy nó. Ngược lại, transaction pooling có thể gán backend khác khiến bảng tạm không tồn tại ở transaction tiếp theo.

Nếu chỉ cần bảng tạm trong một transaction:

~~~sql
CREATE TEMP TABLE work_items (
    item_id BIGINT PRIMARY KEY
) ON COMMIT DROP;
~~~

Bảng được xóa khi transaction commit. Vẫn phải xác minh pooler hỗ trợ chuỗi thao tác trong cùng transaction và không dựa vào bảng tạm sau khi transaction kết thúc.

### 8.5. Prepared statements và cursors

Prepared statement có thể lưu kế hoạch/câu lệnh theo session; cursor cũng có vòng đời phụ thuộc transaction/session. Nếu pool chuyển backend giữa transaction, trạng thái chuẩn bị ở backend cũ có thể không tồn tại ở backend mới.

Không nên coi một handle statement/cursor ở tầng ứng dụng luôn gắn với backend cố định khi pooler sử dụng transaction pooling. Dùng driver/pooler hỗ trợ đúng chế độ, đóng cursor đúng cách và kiểm thử trường hợp backend thay đổi.

### 8.6. Advisory locks và LISTEN

PostgreSQL có hai nhóm advisory lock:

- Session-level: ví dụ `pg_advisory_lock`, tồn tại cho tới khi unlock hoặc session kết thúc.
- Transaction-level: ví dụ `pg_advisory_xact_lock`, được giải phóng khi transaction kết thúc.

~~~sql
BEGIN;
SELECT pg_advisory_xact_lock(12345);
-- Thực hiện thao tác cần đồng bộ
COMMIT;
~~~

Với transaction pooling, lock theo transaction thường phù hợp hơn nếu nghiệp vụ chỉ cần khóa trong transaction. Session advisory lock có thể tiếp tục giữ backend sau khi client logic đã được trả connection.

`LISTEN` đăng ký nhận thông báo theo session. Nếu listener phải sống lâu, dùng một kết nối/session riêng được quản lý rõ ràng, thường với session pooling hoặc kết nối chuyên dụng.

## 9. Reset connection trước khi tái sử dụng

### 9.1. Quy trình an toàn khi trả connection về pool

Một quy trình tổng quát:

1. Kết thúc transaction hiện hành bằng COMMIT khi công việc thành công.
2. Nếu có lỗi, thực hiện ROLLBACK; nếu transaction đã aborted, không chạy truy vấn nghiệp vụ tiếp.
3. Đóng cursor và giải phóng resource ở tầng driver.
4. Reset những session setting mà ứng dụng có thể đã thay đổi.
5. Xử lý temporary object, prepared statement hoặc lock theo chính sách pool.
6. Chỉ trả connection về pool khi session ở trạng thái sạch và có thể tái sử dụng.

Pool driver có thể tự rollback transaction còn mở khi connection được release; không nên dựa vào giả định đó nếu tài liệu pool không xác nhận. Code ứng dụng vẫn phải đóng transaction một cách tường minh.

### 9.2. RESET và RESET ALL

Trong PostgreSQL:

~~~sql
RESET TIME ZONE;
RESET search_path;
RESET ALL;
~~~

`RESET` khôi phục tham số cấu hình runtime về giá trị mặc định theo phạm vi của tham số. `RESET ALL` đặt lại các tham số cấu hình session.

Tuy nhiên, `RESET ALL` **không phải lệnh xóa toàn bộ session state**. Nó không thay thế việc đóng cursor, giải phóng advisory lock, xử lý temporary table, unlisten, deallocate prepared statement hoặc xóa trạng thái sequence theo session.

### 9.3. DISCARD ALL

PostgreSQL có lệnh:

~~~sql
DISCARD ALL;
~~~

Lệnh này loại bỏ nhiều trạng thái session, bao gồm tham số runtime, prepared statements, temporary objects, cursors, LISTEN registrations và advisory locks; nó tương đương một nhóm thao tác reset rộng. `DISCARD ALL` không được chạy bên trong transaction block.

Không mặc định chạy `DISCARD ALL` sau mỗi request trong mọi pool:

- Lệnh có thể làm mất prepared statement mà driver định tái sử dụng.
- Có chi phí reset và có thể ảnh hưởng hiệu năng.
- Một số pooler quản lý reset server connection theo cấu hình riêng.
- Trong transaction pooling, backend có thể được dùng cho client khác ngay sau transaction; pooler và ứng dụng cần thống nhất reset semantics.

Chọn reset query theo tài liệu driver/pooler, đo overhead và kiểm thử với mọi tính năng session mà ứng dụng sử dụng.

### 9.4. Không thể reset khi transaction vẫn mở

Nếu transaction chưa kết thúc, không chạy lệnh reset session tùy tiện rồi giả định mọi trạng thái đã sạch. Trước tiên phải COMMIT hoặc ROLLBACK. PostgreSQL không cho chạy `DISCARD ALL` trong transaction block.

### 9.5. Baseline session và connection initialization

Pool thường có cấu hình khởi tạo connection, ví dụ đặt application_name, timezone hoặc tham số mặc định. Cần phân biệt:

- **Initialization khi tạo connection:** thiết lập baseline cho session mới.
- **Reset khi trả connection:** loại bỏ thay đổi do borrower thực hiện.
- **Transaction-local setting:** cấu hình chỉ dùng trong một transaction.

Chỉ initialization một lần lúc connection được tạo không đủ nếu mỗi request có thể thay đổi session state. Reset phải khôi phục đúng baseline trước khi borrower tiếp theo sử dụng.

### 9.6. Kiểm tra connection trước khi cho mượn

Pool có thể kiểm tra connection còn sống bằng validation query hoặc cơ chế driver. Kiểm tra sống không đồng nghĩa session sạch:

- Connection có thể trả lời SELECT 1 nhưng vẫn giữ SET ROLE.
- Backend có thể sống nhưng đang ở transaction lỗi.
- Session có thể còn advisory lock hoặc temporary table.

Vì vậy cần cả **liveness validation** lẫn **state cleanup**.

## 10. Mẫu sử dụng connection an toàn trong ứng dụng

### 10.1. Acquire – transaction – release

Một mẫu tổng quát:

~~~text
connection = pool.acquire()
try:
    begin transaction
    set transaction-local configuration
    execute parameterized statements
    validate business rules
    commit
catch error:
    rollback if transaction is active
    propagate or classify error
finally:
    close cursors and statements
    release connection through pool cleanup
~~~

Các nguyên tắc:

- Mượn connection càng muộn càng tốt và trả càng sớm càng tốt.
- Mọi transaction phải có đường COMMIT hoặc ROLLBACK rõ ràng.
- Không để exception bỏ qua bước cleanup.
- Không giữ connection trong lúc xử lý công việc không cần database.
- Không giữ reference connection sau khi đã release về pool.

### 10.2. Dùng transaction context/RAII của driver

Nhiều driver và ORM cung cấp transaction context manager, callback hoặc RAII object để tự rollback khi exception và commit khi khối công việc hoàn tất. Hãy ưu tiên cơ chế chuẩn của thư viện thay vì tự quản lý cờ transaction bằng nhiều nhánh.

Ví dụ giả mã:

~~~text
with pool.acquire() as connection:
    with connection.transaction():
        connection.execute(
            "SET LOCAL statement_timeout = '3s'"
        )
        connection.execute(
            "UPDATE app.orders SET status = $1 WHERE order_id = $2",
            ["PAID", order_id]
        )
~~~

Đây là pseudocode mô tả ý tưởng; placeholder, cách gọi transaction và API release khác nhau theo driver. Không sao chép nguyên cú pháp này vào một thư viện cụ thể nếu chưa đối chiếu tài liệu.

### 10.3. Transaction phải chứa trọn đơn vị nghiệp vụ

Nếu một request cần cập nhật đơn hàng và ghi outbox event:

~~~sql
BEGIN;

UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100
  AND status = 'PENDING';

INSERT INTO app.outbox_events(event_type, aggregate_id)
VALUES ('ORDER_PAID', 100);

COMMIT;
~~~

Ứng dụng cần xác minh câu UPDATE thực sự cập nhật đúng một hàng trước khi INSERT event. Nếu điều kiện không thỏa, rollback hoặc xử lý theo quy tắc nghiệp vụ. Worker gửi event ra ngoài sau commit; outbox giúp tránh gọi dịch vụ ngoài khi transaction database còn mở.

### 10.4. Không trả connection khi còn kết quả chưa đọc

Một số driver dùng streaming result, server-side cursor hoặc portal. Nếu ứng dụng trả connection về pool khi kết quả chưa được đọc hết hoặc cursor chưa đóng, backend có thể còn giữ resource hoặc transaction. Hãy đọc hết/đóng result và cursor theo API của driver trước khi release.

### 10.5. Không chia sẻ một connection đồng thời giữa nhiều request

Một connection thường chỉ hỗ trợ một luồng transaction tuần tự tại một thời điểm. Không dùng cùng một connection để chạy đồng thời các request độc lập trừ khi driver và mô hình sử dụng hỗ trợ rõ ràng. Chia sẻ connection có thể trộn transaction, kết quả truy vấn và session setting giữa các luồng.

## 11. Lỗi kết nối và kết quả transaction không xác định

### 11.1. Kết nối có thể đứt ở bất kỳ thời điểm nào

Nguyên nhân:

- Mất mạng hoặc timeout giữa ứng dụng và database.
- Database restart, failover hoặc backend bị kết thúc.
- Proxy/load balancer đóng kết nối idle.
- Pool trả lại connection stale đã bị server đóng.
- Client process bị dừng hoặc deploy trong lúc đang chạy transaction.

Ứng dụng cần xử lý lỗi ở cả lúc acquire, lúc gửi query, lúc đọc kết quả và lúc commit.

### 11.2. Mất kết nối trước khi gửi COMMIT

Nếu server phát hiện client disconnect trước khi transaction commit, transaction thường bị rollback khi backend session kết thúc. Tuy nhiên, ứng dụng không nên chỉ dựa vào giả định thời điểm mạng đứt; cần hiểu driver đã gửi lệnh nào và server đã nhận được gì.

### 11.3. Mất phản hồi sau khi gửi COMMIT

Đây là trường hợp khó:

1. Client gửi COMMIT.
2. PostgreSQL có thể đã commit transaction.
3. Mạng bị đứt trước khi client nhận được phản hồi.
4. Client không biết chắc transaction đã commit hay chưa.

**Không thể suy ra transaction rollback chỉ vì client không nhận được phản hồi COMMIT.** Retry toàn bộ thao tác một cách mù quáng có thể tạo giao dịch trùng, ví dụ thu tiền hai lần hoặc tạo hai đơn hàng.

Giải pháp:

- Dùng idempotency key hoặc mã nghiệp vụ duy nhất có UNIQUE constraint.
- Thiết kế thao tác có thể kiểm tra trạng thái sau khi kết nối lại.
- Dùng transaction log/outbox để đối soát side effect.
- Với thao tác tài chính, có mã giao dịch duy nhất và quy trình reconciliation.

### 11.4. Phân biệt retry an toàn và retry không an toàn

| Lỗi | Cách xử lý điển hình |
|---|---|
| Serialization failure | Rollback và retry toàn bộ transaction có giới hạn. |
| Deadlock victim | Rollback và cân nhắc retry toàn bộ transaction. |
| Lock timeout | Xác định nguyên nhân chờ; retry có kiểm soát nếu thao tác còn hợp lệ. |
| Query timeout | Transaction có thể đã bị hủy hoặc đang ở trạng thái lỗi; rollback/kiểm tra theo driver. |
| Connection refused khi acquire | Có thể thử lại theo backoff vì chưa chạy transaction. |
| Connection lost khi đang query | Trạng thái thao tác cần được xác minh; không retry mù nếu query có side effect. |
| Connection lost sau COMMIT | Kết quả commit chưa xác định; đối soát bằng idempotency key hoặc trạng thái nghiệp vụ. |

Retry nên có giới hạn số lần, backoff/jitter, phân loại lỗi và metric. Không retry vô hạn hoặc retry lỗi dữ liệu/authorization vốn không tự hết khi thử lại.

### 11.5. Kết nối stale và validation

Pool có thể giữ connection lâu hơn timeout của firewall, NAT, proxy hoặc database. Khi mượn lại, socket có thể đã bị đóng ở một đầu.

Biện pháp:

- Cấu hình max lifetime/idle timeout phù hợp với hạ tầng mạng.
- Validation khi borrow hoặc keepalive theo khả năng driver.
- Loại connection lỗi khỏi pool, không trả lại để tái sử dụng.
- Có retry cho bước acquire/connect với backoff.
- Không retry một câu lệnh ghi khi kết quả thực thi chưa rõ nếu chưa có idempotency.

## 12. Quản lý kích thước pool và áp lực kết nối

### 12.1. Nhiều connection không đồng nghĩa nhiều throughput

Mỗi backend PostgreSQL tiêu thụ tài nguyên bộ nhớ và CPU. Quá nhiều connection có thể:

- Tăng context switching và cạnh tranh CPU.
- Tăng bộ nhớ cho backend và các thao tác sort/hash.
- Làm tăng số transaction tranh cùng dữ liệu hoặc khóa.
- Tăng áp lực lên cache, vacuum và hệ thống lưu trữ.
- Khiến hệ thống khó phục hồi sau connection storm.

Mục tiêu là chọn số connection đủ cho workload và khả năng xử lý của database, không phải tối đa hóa số backend.

### 12.2. Tính tổng connection từ mọi instance

Nếu có nhiều replica ứng dụng, tổng pool connection là tổng giới hạn trên tất cả replica:

\[
Connections_{app,max}
=Instances\times PoolSizePerInstance.
\]

Ví dụ 8 instance, mỗi instance pool tối đa 15 connection:

\[
8\times15=120\text{ connections}.
\]

Con số này chưa tính worker, migration, báo cáo, quản trị, monitoring và pooler. Phải giữ phần dung lượng cho admin/reserved connections và workload khác theo giới hạn server.

Nếu ứng dụng kết nối trực tiếp tới PostgreSQL, các connection của pool ứng dụng tiêu thụ backend connection tương ứng. Nếu ứng dụng kết nối qua PgBouncer, phép nhân trên trước hết là số client connections tới PgBouncer; số server backend tới PostgreSQL được điều khiển thêm bởi cấu hình pooler và không nhất thiết bằng 120.

### 12.3. Pool tạo hàng đợi

Khi tất cả connection đang được mượn, request mới chờ trong hàng đợi pool. Nếu thời gian chờ vượt acquisition timeout, ứng dụng nhận lỗi dù database chưa từ chối query.

Các chỉ số cần quan sát:

- Active/in-use connections.
- Idle connections.
- Pending/waiting requests.
- Acquisition wait time và timeout count.
- Connection creation, validation và eviction failures.
- Thời gian connection được giữ (borrow duration).
- Số transaction và query chạy đồng thời.

Nếu pending tăng kéo dài, cần tìm nguyên nhân connection bị giữ lâu, query chậm, transaction mở quá lâu hoặc pool quá nhỏ. Tăng pool size mà không kiểm tra database capacity có thể làm vấn đề nặng hơn.

### 12.4. Dùng pooler khi có nhiều client logic

Với nhiều instance ứng dụng hoặc workload serverless tạo kết nối ngắn, pooler như PgBouncer có thể gom nhiều client vào một tập server connection nhỏ hơn. Nhưng phải thiết kế ứng dụng phù hợp với pool mode và tính năng session được hỗ trợ.

Không đặt pool lớn ở từng instance rồi lại thêm pooler mà không tính tổng backend. Cần theo dõi cả số client connection tới pooler và số server connection thực tế tới PostgreSQL.

## 13. Quan sát session và transaction trong PostgreSQL

### 13.1. Xem session đang hoạt động

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Các cột hữu ích:

- `pid`: backend process ID; không phải định danh request ổn định.
- `usename`: role đang kết nối.
- `application_name`: tên ứng dụng do client khai báo.
- `state`: trạng thái như active, idle, idle in transaction.
- `wait_event_type`/`wait_event`: thông tin chờ nếu có.
- `xact_start`: thời điểm transaction hiện hành bắt đầu.

Việc xem query text và session của người dùng khác có thể cần quyền giám sát phù hợp; không cấp quyền quản trị rộng chỉ để xem thống kê.

### 13.2. Idle in transaction

`idle in transaction` có nghĩa session đang ở trong transaction nhưng hiện không chạy statement. Ví dụ ứng dụng đã BEGIN, đọc dữ liệu rồi chờ người dùng hoặc chờ HTTP response trước khi tiếp tục.

Rủi ro:

- Locks vẫn có thể được giữ.
- Snapshot cũ có thể cản trở vacuum dọn phiên bản cũ.
- Connection vẫn bị chiếm trong pool.
- Các giao dịch khác có thể bị chặn hoặc tăng latency.

Giải pháp là transaction ngắn, không chờ bên ngoài DBMS khi đang mở transaction và cấu hình `idle_in_transaction_session_timeout` phù hợp.

### 13.3. Đặt application_name

Ứng dụng có thể đặt application_name để dễ phân biệt workload:

~~~sql
SET application_name = 'orders-api';
~~~

Nên cấu hình ở connection initialization hoặc driver. Đây là nhãn quan sát, không phải bằng chứng danh tính bảo mật nếu client có thể tự đặt tùy ý.

### 13.4. Quan sát lock wait và pool

Kết hợp `pg_stat_activity`, thông tin lock và metric của pool để tìm:

- Backend nào đang chờ lock.
- Transaction nào mở lâu.
- Request nào giữ connection lâu.
- Pool có đang hết connection hay không.
- Query chậm do DBMS hay request chỉ chờ pool.

Không kết luận database chậm chỉ từ thời gian phản hồi tổng của API. Thời gian có thể bị tiêu tốn ở pool acquisition, network, query, lock wait hoặc xử lý phía ứng dụng.

## 14. Checklist thiết kế và vận hành

### 14.1. Trước khi chọn pool

1. Ứng dụng dùng driver nào và có connection pool ở tầng nào?
2. Có thêm PgBouncer, proxy hoặc pooler cloud không?
3. Pool mode là session, transaction hay statement?
4. Ứng dụng có phụ thuộc session SET, SET ROLE, temp table, cursor, prepared statement, LISTEN hoặc advisory lock không?
5. Tổng pool size từ tất cả instance có nằm trong giới hạn database không?
6. Có timeout cho acquire, connect, query, lock và transaction không?
7. Pool reset session state bằng cơ chế nào?

### 14.2. Trong mỗi request

1. Mượn connection đúng lúc và có timeout.
2. Bắt đầu transaction khi cần nhiều statement cùng đơn vị commit.
3. Đặt isolation và transaction-local settings trước statement đầu tiên.
4. Dùng parameterized query.
5. Không tin tenant/user context trực tiếp từ client.
6. Không gọi dịch vụ ngoài hoặc chờ người dùng trong lúc giữ transaction.
7. Kiểm tra số dòng cập nhật và điều kiện nghiệp vụ.
8. Commit khi thành công; rollback khi lỗi.
9. Đóng result, cursor và statement theo driver.
10. Release connection qua pool để cleanup/validation được thực hiện.

### 14.3. Trước khi release connection

- Transaction đã kết thúc chưa?
- Có còn cursor/portal hoặc result chưa đọc không?
- Có session SET hoặc SET ROLE nào chưa reset không?
- Có temp table, prepared statement, LISTEN subscription hay advisory lock cần xử lý không?
- Có transaction ở trạng thái aborted không?
- Pool reset query có tương thích với driver và pool mode không?
- Connection có còn sống và sạch để tái sử dụng không?

### 14.4. Kiểm thử trạng thái rò rỉ

Tạo hai request logic dùng lại cùng một connection vật lý trong môi trường test:

**Request A**

~~~sql
BEGIN;
SET LOCAL TIME ZONE 'Asia/Ho_Chi_Minh';
SET LOCAL search_path = tenant_a, public;
SELECT current_setting('TimeZone'), current_setting('search_path');
COMMIT;
~~~

**Request B**

~~~sql
BEGIN;
SELECT current_setting('TimeZone'), current_setting('search_path');
COMMIT;
~~~

Nếu pool thiết lập baseline là UTC và search_path an toàn, request B phải thấy baseline đã định. Không chỉ kiểm thử happy path; thử exception trước COMMIT, timeout, rollback, connection bị đứt và tái sử dụng sau khi reset.

Lưu ý: ví dụ dùng SET LOCAL nên các giá trị hết hiệu lực khi transaction A kết thúc. Để kiểm thử lỗi rò rỉ do SET session-level, có thể dùng một test riêng trên connection cô lập rồi xác minh pool reset trước khi cho borrower tiếp theo sử dụng.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Nghĩ release connection là đóng session | Session state vẫn có thể tồn tại trong pool. | Xem release là trả backend về pool; có cleanup/reset. |
| Dùng SET session cho giá trị phụ thuộc request | Request sau có thể nhận cấu hình cũ. | Dùng SET LOCAL trong transaction hoặc reset tường minh. |
| Bắt đầu transaction rồi gọi HTTP API | Giữ connection, snapshot và locks trong khi chờ mạng. | Commit trước side effect hoặc dùng outbox. |
| Không rollback khi exception | Connection có thể ở trạng thái transaction aborted. | Dùng transaction context và rollback trong cleanup. |
| Dùng transaction pooling nhưng phụ thuộc temp table qua transaction | Backend sau có thể không có bảng tạm. | Giữ thao tác trong một transaction hoặc đổi thiết kế. |
| Dùng session advisory lock qua transaction pooler | Lock có thể gắn với backend được tái sử dụng cho client khác. | Dùng transaction advisory lock nếu phù hợp. |
| Dựa vào SET ROLE và quên reset | Request kế tiếp có thể chạy dưới role không dự kiến. | Dùng SET LOCAL ROLE hoặc reset có kiểm soát. |
| Nghĩ SELECT 1 chứng minh connection sạch | Connection vẫn có thể giữ role, temp table hoặc lock. | Tách liveness validation và state cleanup. |
| Retry mọi lỗi kết nối | Có thể chạy lặp thao tác đã commit. | Phân loại lỗi và dùng idempotency/reconciliation. |
| Cho pool size quá lớn ở mọi replica | Tổng backend vượt khả năng database. | Tính tổng connection toàn hệ thống và đo tải. |
| Không theo dõi pending acquire | Request timeout bị hiểu nhầm là query chậm. | Theo dõi pool wait và DB query time riêng. |
| Bật idle_session_timeout mà không kiểm tra pool | Server có thể đóng connection pool đang giữ. | Căn chỉnh timeout hoặc tắt theo chính sách phù hợp. |
| Dùng PID backend làm request ID | Backend PID có thể đổi giữa các transaction qua pooler. | Dùng request/correlation ID ở ứng dụng. |

## 16. Bài tập tự kiểm tra

### Câu 1. Connection logic và session

Hai request khác nhau được pool cấp cùng một connection vật lý. Chúng có đang dùng cùng một database session không?

**Đáp án:** có. Request là đơn vị logic của ứng dụng; connection vật lý giữ session database và có thể tồn tại qua nhiều request.

### Câu 2. SET và SET LOCAL

Trong PostgreSQL, request A chạy `SET TIME ZONE 'Asia/Ho_Chi_Minh'` rồi COMMIT. Request B mượn lại cùng session. Timezone có tự trở về UTC không?

**Đáp án:** không. SET thay đổi session state. Muốn giới hạn trong transaction, dùng SET LOCAL sau BEGIN hoặc reset session theo baseline của pool.

### Câu 3. Transaction lỗi

Một statement thất bại trong transaction PostgreSQL. Ứng dụng bắt exception rồi trả connection về pool mà không rollback. Điều gì có thể xảy ra?

**Đáp án:** transaction ở trạng thái aborted; các câu lệnh tiếp theo bị từ chối cho đến rollback. Connection có thể bị pool loại bỏ hoặc làm request sau lỗi nếu cleanup không đúng.

### Câu 4. Transaction pooling

Vì sao không nên tạo temp table ở transaction A rồi dùng nó trong transaction B khi PgBouncer chạy transaction pooling?

**Đáp án:** transaction B có thể được gán server backend khác, nơi temp table không tồn tại. Temp table session-persistent không phù hợp với giả định backend thay đổi.

### Câu 5. Session advisory lock

Một ứng dụng gọi `pg_advisory_lock()` rồi release connection về pool. Vì sao đây là rủi ro?

**Đáp án:** session advisory lock tồn tại theo backend session cho đến khi unlock hoặc session kết thúc. Backend có thể tiếp tục giữ lock sau khi client logic trả connection.

### Câu 6. COMMIT không nhận phản hồi

Ứng dụng gửi COMMIT rồi mất mạng trước khi nhận phản hồi. Có thể kết luận transaction rollback không?

**Đáp án:** không. Server có thể đã commit. Cần đối soát bằng idempotency key hoặc trạng thái nghiệp vụ; không retry mù thao tác ghi.

### Câu 7. RESET ALL

`RESET ALL` có xóa temporary table, advisory lock và prepared statement không?

**Đáp án:** không. RESET ALL đặt lại tham số runtime; DISCARD ALL mới loại bỏ nhiều loại session state hơn và không chạy được trong transaction block.

### Câu 8. Session pooling và transaction pooling

Điểm khác biệt cốt lõi giữa hai chế độ là gì?

**Đáp án:** session pooling giữ server connection cho toàn client session; transaction pooling chỉ giữ server connection trong một transaction rồi trả lại pool.

### Câu 9. Pool saturation

API timeout khi chờ lấy connection, nhưng database không có query chậm. Nguyên nhân có thể nằm ở đâu?

**Đáp án:** pool đã hết connection đang rảnh; request chờ acquisition queue. Cần xem connection borrow duration, transaction dài, pending requests và pool sizing.

### Câu 10. Idle in transaction

Một session có trạng thái `idle in transaction` trong vài phút. Vì sao cần điều tra?

**Đáp án:** transaction còn mở có thể giữ locks và snapshot cũ, chiếm connection pool, cản trở vacuum và làm tăng chờ của giao dịch khác.

### Câu 11. SET LOCAL

Vì sao SET LOCAL phù hợp hơn SET cho tenant context chỉ dùng trong một transaction?

**Đáp án:** SET LOCAL tự hết hiệu lực khi transaction kết thúc, giảm nguy cơ context rò qua connection pool. Backend vẫn phải thiết lập context từ nguồn tin cậy và bảo đảm người dùng không thể tự chạy SQL giả mạo.

### Câu 12. Kích thước pool

Ứng dụng có 6 replica, mỗi replica pool tối đa 20 connection. Pool app có thể mở tối đa bao nhiêu connection tới pooler/database ở giới hạn cấu hình?

**Đáp án:** 6 × 20 = 120 client connections. Cần cộng thêm worker, migration, báo cáo và quản trị; nếu có pooler, phải phân biệt client connections với server backend connections.

## 17. Ghi nhớ

1. Connection vật lý giữ một **database session có trạng thái**; release về pool không đồng nghĩa session đã bị đóng.
2. **Session state** như SET, SET ROLE, search_path, timezone, temp table, prepared statement và session advisory lock có thể tồn tại qua transaction.
3. **Transaction state** như snapshot, row lock, thay đổi chưa commit và SET LOCAL kết thúc khi COMMIT/ROLLBACK.
4. Mọi transaction cần ranh giới rõ ràng; rollback khi lỗi và không release connection trong trạng thái transaction aborted.
5. Session pooling, transaction pooling và statement pooling có semantics khác nhau. Chỉ dùng tính năng phụ thuộc session khi pool mode và phiên bản pooler hỗ trợ.
6. Dùng SET LOCAL cho cấu hình theo transaction; reset session state theo hợp đồng driver/pooler. RESET ALL không tương đương DISCARD ALL.
7. Mất phản hồi sau COMMIT tạo kết quả chưa xác định; dùng idempotency key và reconciliation thay vì retry mù.
8. Pool size phải tính trên tất cả instance và workload. Theo dõi active/idle/pending, acquisition wait, borrow duration, idle-in-transaction và lock wait.
9. Transaction ngắn, parameterized query, cleanup rõ ràng và kiểm thử hai request dùng lại cùng backend giúp ngăn trạng thái rò rỉ.

## 18. Tài liệu tham khảo chính thức

1. [PostgreSQL – SET](https://www.postgresql.org/docs/current/sql-set.html): phạm vi session và transaction của SET/SET LOCAL.
2. [PostgreSQL – SET TRANSACTION](https://www.postgresql.org/docs/current/sql-set-transaction.html): isolation level, read-only và thuộc tính transaction.
3. [PostgreSQL – DISCARD](https://www.postgresql.org/docs/current/sql-discard.html): reset session state và giới hạn DISCARD ALL.
4. [PostgreSQL – Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): timezone, statement/lock timeout và idle session/transaction timeout.
5. [PostgreSQL – Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): pg_stat_activity và thông tin session.
6. [PgBouncer – Features](https://www.pgbouncer.org/features.html): khác biệt tính năng giữa session, transaction và statement pooling.
7. [PgBouncer – Configuration](https://www.pgbouncer.org/config.html): pool mode, reset query và prepared statement configuration.
