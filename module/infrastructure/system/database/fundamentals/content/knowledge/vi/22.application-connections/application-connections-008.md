# Thời gian chờ kết nối, truy vấn và chờ khóa: phân biệt mục đích

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời gian chờ lấy connection từ pool, thời gian thiết lập kết nối mạng/database, thời gian thực thi truy vấn và thời gian chờ khóa.
2. Giải thích vai trò và phạm vi của `connect_timeout`, `statement_timeout` và `lock_timeout` trong PostgreSQL.
3. Chọn timeout phù hợp với yêu cầu của API, tác vụ nền và giao dịch nhiều bước.
4. Cấu hình timeout theo kết nối, transaction hoặc role mà không làm rò rỉ thiết lập giữa các lần mượn connection từ pool.
5. Nhận biết lỗi timeout, xử lý transaction sau khi câu lệnh bị hủy và trả connection về pool an toàn.
6. Dùng hai session SQL để tái hiện lock wait, quan sát session bị chặn và chẩn đoán nguyên nhân.

Bài thuộc chương **Kết nối ứng dụng** của module `DATABASE_FUNDAMENTALS`. Khi ứng dụng kết nối đến DBMS, nhiều loại thời gian chờ có thể xuất hiện ở các giai đoạn khác nhau. Nếu đặt nhầm timeout hoặc chỉ cấu hình một loại, hệ thống có thể vẫn treo lâu, hủy nhầm giao dịch hoặc tạo lỗi khó chẩn đoán.

Các ví dụ tập trung vào PostgreSQL. Tên tham số của connection pool và driver Java, Node.js, Python hoặc .NET có thể khác nhau; cần đọc tài liệu của thư viện đang sử dụng trước khi đưa cấu hình vào production.

## 1. Một yêu cầu database đi qua những giai đoạn nào?

Một request từ ứng dụng có thể trải qua các bước:

1. Lấy một connection đang rảnh từ connection pool, hoặc yêu cầu pool mở connection mới.
2. Thiết lập kết nối TCP, TLS và xác thực với database.
3. Gửi câu lệnh SQL đến PostgreSQL.
4. Chờ database thực thi, đọc dữ liệu, ghi dữ liệu hoặc chờ tài nguyên như khóa.
5. Nhận kết quả và hoàn tất transaction.
6. Trả connection về pool để request khác sử dụng.

Mỗi giai đoạn có nguyên nhân chậm và cách xử lý riêng:

```mermaid
flowchart TD
    A["Ứng dụng cần database"] --> B["Lấy connection từ pool"]
    B -->|"Hết thời gian chờ pool"| X1["Pool acquisition timeout"]
    B -->|"Có connection / cần mở mới"| C["TCP, TLS, xác thực"]
    C -->|"Không kết nối kịp"| X2["Connection timeout"]
    C --> D["Gửi SQL"]
    D --> E["Thực thi câu lệnh"]
    E -->|"Chờ khóa quá lâu"| X3["Lock timeout"]
    E -->|"Tổng thời gian câu lệnh quá lâu"| X4["Statement / query timeout"]
    E --> F["Nhận kết quả"]
    F --> G["Commit / rollback và trả connection"]
```

Không nên gọi tất cả các trường hợp trên là “database timeout”. Một lỗi xảy ra khi chờ pool không có cùng nguyên nhân với lỗi không thiết lập được TCP; truy vấn bị hủy do chờ khóa cũng khác truy vấn cần quá nhiều thời gian CPU hoặc I/O.

## 2. Bốn khái niệm cần tách biệt

| Loại thời gian chờ | Đang chờ điều gì? | Phạm vi thường gặp | Ví dụ nguyên nhân |
| --- | --- | --- | --- |
| **Pool acquisition timeout** | Một connection rảnh trong pool. | Thư viện pool phía ứng dụng. | Pool hết connection vì nhiều request đồng thời hoặc connection bị giữ quá lâu. |
| **Connection timeout** | Thiết lập kết nối tới database. | Driver/client, ví dụ libpq `connect_timeout`. | Host không truy cập được, firewall chặn, TLS handshake hoặc xác thực không hoàn tất. |
| **Statement/query timeout** | Câu lệnh SQL hoàn tất. | Server hoặc driver/client. | Truy vấn quét quá nhiều dữ liệu, kế hoạch kém, chờ I/O hoặc chờ khóa. |
| **Lock timeout** | Một yêu cầu lấy khóa được cấp. | PostgreSQL server. | Transaction khác đang giữ khóa cần thiết. |

Một request có thể chạm nhiều giới hạn. Ví dụ ứng dụng mất 2 giây lấy connection từ pool, 1 giây thiết lập kết nối và sau đó chạy truy vấn 4 giây. Tổng thời gian người dùng chờ là khoảng 7 giây, nhưng không một timeout riêng lẻ nào nhất thiết bằng 7 giây.

**Quy tắc quan trọng:** cấu hình timeout theo đúng tài nguyên đang bị chờ. Tăng `statement_timeout` không làm pool có thêm connection; tăng `connect_timeout` không giải quyết transaction giữ khóa quá lâu.

## 3. Pool acquisition timeout: chờ connection rảnh

Connection pool giữ một số kết nối database đã mở để nhiều request có thể tái sử dụng. Khi tất cả connection đều đang được mượn, request mới phải chờ một connection được trả về.

Ví dụ:

```text
Pool tối đa 10 connections

Request 1  ── mượn connection 1 ── đang chạy
Request 2  ── mượn connection 2 ── đang chạy
...
Request 10 ── mượn connection 10 ─ đang chạy

Request 11 ── chờ connection rảnh
             └─ quá thời hạn chờ pool → pool acquisition timeout
```

Pool acquisition timeout thường do thư viện pool quy định, không phải PostgreSQL GUC. Ví dụ một số thư viện có tham số như `connectionTimeoutMillis`, `connectionTimeout`, `acquireTimeout` hoặc `maxWait`; ý nghĩa chính xác và đơn vị phụ thuộc thư viện.

### 3.1. Nguyên nhân pool bị cạn

- Truy vấn chậm làm connection bị giữ lâu.
- Transaction mở quá lâu hoặc ứng dụng quên commit/rollback.
- Ứng dụng giữ connection trong lúc gọi API bên ngoài hoặc chờ người dùng.
- Pool quá nhỏ so với tải thực tế.
- Có rò rỉ connection: request kết thúc nhưng không trả connection về pool.
- Database giới hạn số connection, khiến pool không thể mở rộng như mong muốn.

### 3.2. Cách xử lý

1. Đo thời gian chờ lấy connection riêng với thời gian chạy SQL.
2. Kiểm tra số connection đang active, idle và pending trong pool.
3. Tìm request giữ connection lâu hoặc transaction mở lâu.
4. Đảm bảo mọi đường đi đều trả connection về pool trong khối `finally` hoặc cơ chế quản lý tài nguyên tương đương.
5. Chỉ tăng kích thước pool sau khi đánh giá khả năng chịu tải và giới hạn connection của DBMS.

Không nên chỉ tăng pool size để chữa pool timeout. Quá nhiều connection đồng thời có thể làm tăng context switching, bộ nhớ, tranh chấp và tải lên database.

## 4. Connection timeout: chờ thiết lập kết nối

Connection timeout giới hạn thời gian client dành cho việc tạo kết nối mới. Quá trình này có thể gồm phân giải DNS, mở TCP socket, TLS handshake và xác thực database.

### 4.1. PostgreSQL connect_timeout

Với libpq và các công cụ sử dụng tham số kết nối tương thích, có thể đặt:

```text
host=db.example.internal
port=5432
dbname=appdb
user=app_runtime
connect_timeout=5
sslmode=verify-full
```

Hoặc trong URI:

```text
postgresql://app_runtime@db.example.internal:5432/appdb?connect_timeout=5&sslmode=verify-full
```

`connect_timeout` được tính bằng **giây** trong libpq. Giá trị `0` hoặc không đặt tham số thường có nghĩa không giới hạn thời gian chờ theo tham số này. Hãy kiểm tra driver cụ thể vì không phải mọi thư viện đều hỗ trợ đúng cùng một cú pháp hoặc cùng ngữ nghĩa.

Nếu cấu hình nhiều host, cách áp dụng thời hạn cho từng host/địa chỉ có thể ảnh hưởng tổng thời gian kết nối; không nên mặc định rằng `connect_timeout=5` luôn giới hạn toàn bộ quá trình failover nhiều host trong đúng 5 giây.

### 4.2. Connection timeout không phải query timeout

Nếu database đã kết nối thành công nhưng câu `SELECT` chạy quá lâu, `connect_timeout` không hủy câu SQL đó. Nó chỉ liên quan đến việc thiết lập kết nối mới.

Tương tự, nếu ứng dụng lấy một connection đã mở sẵn từ pool, request thường không thực hiện lại TCP/TLS handshake; khi đó pool acquisition timeout mới là giới hạn có ý nghĩa cho bước chờ đầu tiên.

### 4.3. Chẩn đoán connection timeout

Kiểm tra theo thứ tự:

- Hostname có phân giải DNS đúng không?
- Máy ứng dụng có thể truy cập host và port database không?
- Firewall, security group hoặc network policy có chặn kết nối không?
- PostgreSQL có lắng nghe trên địa chỉ/port cần thiết không?
- TLS certificate có hợp lệ, hostname có khớp và CA có được tin cậy không?
- Máy chủ có hết giới hạn connection hoặc quá tải khi xác thực không?

Không tăng timeout vô hạn để che một lỗi DNS, firewall hoặc cấu hình TLS. Nếu máy chủ không thể truy cập, chờ lâu hơn chỉ làm request giữ tài nguyên lâu hơn.

## 5. Statement timeout: giới hạn thời gian thực thi câu lệnh

Trong PostgreSQL, `statement_timeout` giới hạn tổng thời gian một câu lệnh SQL được phép chạy. Khi vượt thời hạn, server hủy câu lệnh.

Đơn vị của tham số PostgreSQL là mili giây nếu dùng số nguyên không kèm đơn vị; có thể dùng chuỗi thời lượng dễ đọc như `'10s'`, `'2min'`.

Ví dụ:

```sql
-- Áp dụng cho session hiện tại.
SET statement_timeout = '10s';

SELECT *
FROM don_hang
WHERE ngay_dat >= DATE '2026-01-01';
```

Nếu câu lệnh không hoàn tất trong 10 giây, PostgreSQL phát sinh lỗi hủy câu lệnh. `statement_timeout` mặc định thường là `0`, nghĩa là không giới hạn; giá trị thực tế có thể được cấu hình ở server, database, role hoặc session.

### 5.1. Statement timeout bao gồm thời gian chờ khóa

Một điểm dễ nhầm: `statement_timeout` đo thời gian của cả câu lệnh, vì vậy thời gian câu lệnh chờ khóa cũng nằm trong tổng thời gian đó.

Ví dụ:

- Truy vấn cần 2 giây đọc và xử lý dữ liệu.
- Truy vấn chờ khóa 4 giây.
- Tổng thời gian câu lệnh là khoảng 6 giây.

Nếu `statement_timeout = '5s'`, câu lệnh có thể bị hủy dù phần xử lý dữ liệu riêng chỉ cần 2 giây.

### 5.2. Query timeout phía driver

Một số driver có API timeout ở phía ứng dụng, ví dụ đặt giới hạn cho một lần thực thi statement. Driver có thể gửi yêu cầu cancel tới server khi hết thời hạn, nhưng chi tiết phụ thuộc driver và trạng thái kết nối.

Không nên giả định query timeout phía client thay thế được `statement_timeout`:

- Server-side timeout bảo vệ database kể cả khi client xử lý lỗi không tốt.
- Client-side timeout giúp giới hạn thời gian request của ứng dụng.
- Cơ chế cancel có thể cần thêm thời gian để đến server và được xử lý.
- Nếu client bỏ kết nối mà không gửi cancel, câu lệnh phía server có thể tiếp tục chạy cho tới khi bị giới hạn bởi server hoặc kết nối được phát hiện đóng.

Với hệ thống production, cần xác định rõ giới hạn ở cả hai phía và kiểm thử hành vi cancel của driver.

## 6. Lock timeout: giới hạn thời gian chờ khóa

Database dùng khóa để bảo vệ tính nhất quán khi nhiều transaction cùng đọc hoặc thay đổi dữ liệu. Một câu lệnh có thể phải chờ transaction khác nhả khóa trước khi tiếp tục.

Trong PostgreSQL, `lock_timeout` giới hạn **thời gian chờ cho mỗi lần một câu lệnh yêu cầu khóa**. Nếu thời gian chờ khóa vượt giới hạn, thao tác bị hủy với lỗi.

Ví dụ:

```sql
SET lock_timeout = '2s';

UPDATE tai_khoan
SET trang_thai = 'ACTIVE'
WHERE id = 101;
```

Nếu câu lệnh phải chờ khóa quá 2 giây, PostgreSQL hủy thao tác đang chờ khóa. Đơn vị cũng là mili giây hoặc chuỗi thời lượng như `'2s'`.

### 6.1. Lock timeout không giới hạn tổng thời gian truy vấn

Giả sử một câu SQL:

1. Chờ khóa A trong 1 giây.
2. Được cấp khóa A và xử lý trong 8 giây.
3. Sau đó chờ khóa B trong 1 giây.

Với `lock_timeout = '2s'`, cả hai lần chờ khóa riêng lẻ đều có thể hợp lệ. Tổng thời gian câu lệnh vẫn có thể vượt 10 giây. Nếu muốn giới hạn tổng thời gian, cần thêm `statement_timeout`.

Ngược lại, một truy vấn có thể chạy lâu mà không chờ khóa; khi đó `lock_timeout` không giúp giới hạn thời gian thực thi.

### 6.2. Nên đặt lock timeout thấp hơn statement timeout

Nếu mục tiêu là phát hiện sớm việc bị chặn, thường đặt `lock_timeout` thấp hơn `statement_timeout`. Ví dụ:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '15s';
```

Khi đó:

- Chờ một khóa quá 2 giây sẽ bị hủy sớm.
- Nếu không bị lock timeout nhưng tổng câu lệnh vượt 15 giây, statement timeout sẽ hủy câu lệnh.

Đặt `lock_timeout` bằng hoặc lớn hơn `statement_timeout` thường không có ích vì giới hạn tổng câu lệnh có thể hết trước.

## 7. Idle in transaction timeout: một trường hợp liên quan nhưng khác

Một session có thể mở transaction rồi ngừng gửi câu lệnh trong khi vẫn giữ khóa hoặc snapshot. Ví dụ ứng dụng chạy `BEGIN`, đọc dữ liệu, sau đó gọi dịch vụ HTTP trong 30 giây trước khi commit.

Transaction ở trạng thái idle như vậy có thể:

- Giữ khóa khiến transaction khác bị chặn.
- Giữ phiên bản dữ liệu cũ, làm tăng lượng tuple chết chưa thể dọn.
- Chiếm connection trong pool.
- Làm khó việc bảo trì và chẩn đoán database.

PostgreSQL có `idle_in_transaction_session_timeout` để kết thúc session ở trạng thái idle trong transaction lâu hơn thời hạn:

```sql
SET idle_in_transaction_session_timeout = '60s';
```

Tham số này **không phải** lock timeout hay statement timeout:

| Tham số | Tình huống bị giới hạn |
| --- | --- |
| `statement_timeout` | Một câu lệnh chạy quá lâu. |
| `lock_timeout` | Một lần chờ khóa quá lâu. |
| `idle_in_transaction_session_timeout` | Session không gửi lệnh trong khi transaction vẫn mở. |

Đây là lớp bảo vệ bổ sung; ứng dụng vẫn phải quản lý transaction đúng cách và không giữ connection trong khi chờ tác vụ bên ngoài.

## 8. Cấu hình timeout theo đúng phạm vi

PostgreSQL cho phép đặt timeout ở nhiều phạm vi. Cần chọn phạm vi sao cho chính sách có hiệu lực đúng với workload và không rò rỉ qua connection pool.

### 8.1. Session: SET

```sql
SET statement_timeout = '15s';
SET lock_timeout = '2s';
```

Các thiết lập này có hiệu lực trong session hiện tại cho tới khi thay đổi, reset hoặc session kết thúc. Nếu session được giữ trong pool và tái sử dụng, thiết lập có thể ảnh hưởng request tiếp theo.

### 8.2. Transaction: SET LOCAL

Nếu chỉ một transaction cần giới hạn riêng:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '8s';

UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE ma_don = 1001;

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực tới hết transaction hiện tại. Khi transaction commit hoặc rollback, giá trị session trước đó được khôi phục. Cách này hữu ích khi ứng dụng dùng pool và mỗi request có transaction riêng.

Lưu ý: `SET LOCAL` phải được thực hiện trong transaction. Nếu gửi lệnh này trong chế độ autocommit độc lập, transaction kết thúc ngay sau lệnh và thiết lập không còn hiệu lực cho câu SQL kế tiếp.

### 8.3. Đặt mặc định theo role hoặc database

Có thể đặt chính sách mặc định cho role ứng dụng:

```sql
ALTER ROLE app_runtime
IN DATABASE appdb
SET statement_timeout = '15s';

ALTER ROLE app_runtime
IN DATABASE appdb
SET lock_timeout = '2s';
```

Các giá trị mặc định này được áp dụng khi role mở session mới vào database tương ứng. Những session đã mở trong pool không tự động nhận cấu hình mới; cần tái kết nối hoặc thay đổi session theo quy trình.

Đặt mặc định ở role/database giúp có baseline nhất quán, nhưng vẫn cần cân nhắc tác vụ dài hợp lệ như báo cáo, ETL hoặc migration. Có thể dùng role riêng cho workload đó với chính sách được kiểm soát.

### 8.4. Tránh rò rỉ cấu hình trong connection pool

Ví dụ nguy hiểm:

1. Request A mượn connection.
2. A chạy `SET statement_timeout = '1s'`.
3. A trả connection về pool mà không reset session.
4. Request B mượn chính connection đó và bất ngờ bị giới hạn 1 giây.

Cách phòng tránh:

- Dùng `SET LOCAL` bên trong transaction nếu timeout chỉ áp dụng cho transaction.
- Cấu hình pool reset session state khi trả connection nếu thư viện hỗ trợ.
- Không dùng `SET` toàn session trong code request mà không có cơ chế khôi phục.
- Đặt baseline theo role/database rồi chỉ override cục bộ khi cần.
- Kiểm thử việc tái sử dụng connection giữa hai request có cấu hình khác nhau.

## 9. Thực hành: tái hiện lock timeout bằng hai session

Tạo bảng thử nghiệm:

```sql
CREATE TABLE timeout_demo (
    id INTEGER PRIMARY KEY,
    gia_tri TEXT NOT NULL
);

INSERT INTO timeout_demo (id, gia_tri)
VALUES (1, 'ban_dau');
```

Mở hai cửa sổ SQL độc lập, gọi là **Session A** và **Session B**.

### 9.1. Session A giữ khóa

Chạy ở Session A:

```sql
BEGIN;

UPDATE timeout_demo
SET gia_tri = 'session_a'
WHERE id = 1;

-- Chưa COMMIT hoặc ROLLBACK.
-- Transaction vẫn giữ khóa trên hàng.
```

Session A đã cập nhật hàng nhưng chưa kết thúc transaction. Khóa cần thiết vẫn được giữ.

### 9.2. Session B chờ khóa có giới hạn

Chạy ở Session B:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '10s';

UPDATE timeout_demo
SET gia_tri = 'session_b'
WHERE id = 1;
```

Session B cần khóa xung đột với khóa do Session A giữ. Nếu Session A chưa kết thúc trong khoảng 2 giây, Session B nhận lỗi lock timeout. Tổng thời gian câu lệnh chưa cần chạm tới giới hạn 10 giây.

### 9.3. Kết thúc transaction và thử lại

Quay lại Session A:

```sql
COMMIT;
```

Sau đó chạy lại câu `UPDATE` ở Session B. Nếu không còn transaction khác giữ khóa, thao tác có thể hoàn tất.

Nếu Session B nhận lỗi, transaction hiện tại có thể ở trạng thái aborted. Với session đang dùng transaction tường minh, cần:

```sql
ROLLBACK;
```

Sau đó mới chạy câu lệnh tiếp theo hoặc bắt đầu transaction mới.

## 10. Quan sát session đang chờ và tìm blocker

PostgreSQL cung cấp `pg_stat_activity` và `pg_blocking_pids()` để quan sát session và quan hệ chặn.

Ví dụ truy vấn chẩn đoán:

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.query_start AS query_duration,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 160) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
ORDER BY a.query_start NULLS LAST;
```

Các cột đáng chú ý:

- `state`: session đang active, idle hoặc idle in transaction.
- `wait_event_type` và `wait_event`: loại sự kiện đang chờ; `Lock` cho biết session đang chờ khóa.
- `query_duration`: thời gian từ lúc truy vấn hiện tại bắt đầu; với session không active, cần diễn giải theo trạng thái.
- `blocking_pids`: các PID đang chặn session này.
- `application_name`: giúp nhận diện dịch vụ hoặc worker nếu ứng dụng đã đặt tên.

Truy vấn trên là công cụ quan sát ban đầu, không phải báo cáo thời gian thực hoàn hảo cho mọi tình huống. Cần xem quyền truy cập thống kê và cân nhắc che nội dung `query`, vì SQL có thể chứa dữ liệu nhạy cảm hoặc literal bí mật.

### 10.1. Phân biệt truy vấn chậm và truy vấn bị chặn

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| `wait_event_type = 'Lock'` | Tìm PID chặn, transaction mở lâu, thứ tự lấy khóa và vùng dữ liệu xung đột. |
| Không chờ Lock nhưng CPU cao | Xem kế hoạch truy vấn, số hàng ước lượng/thực tế và phép tính tốn CPU. |
| Chờ I/O | Xem đọc dữ liệu, cache, storage và lượng dữ liệu phải quét. |
| Pool chờ connection nhưng database ít session active | Kiểm tra leak connection hoặc ứng dụng giữ connection ngoài thời gian chạy SQL. |
| Nhiều session `idle in transaction` | Kiểm tra transaction không được commit/rollback và luồng ứng dụng chờ tác vụ bên ngoài. |

Không nên kết luận mọi `statement_timeout` đều do thiếu index. Một câu lệnh có thể hết thời gian vì chờ khóa, tải hệ thống, I/O, mạng hoặc truy vấn thực sự quá lớn.

## 11. NOWAIT và SKIP LOCKED: lựa chọn khác khi không muốn chờ

Một số nghiệp vụ không cần chờ khóa đến một thời hạn. PostgreSQL hỗ trợ:

- `NOWAIT`: nếu hàng cần khóa đang bị khóa, trả lỗi ngay.
- `SKIP LOCKED`: bỏ qua các hàng đang bị khóa và tiếp tục lấy hàng khác.

Ví dụ worker lấy công việc từ hàng đợi:

```sql
BEGIN;

WITH jobs AS (
    SELECT id
    FROM job_queue
    WHERE trang_thai = 'PENDING'
    ORDER BY tao_luc
    FOR UPDATE SKIP LOCKED
    LIMIT 10
)
UPDATE job_queue AS j
SET trang_thai = 'PROCESSING'
FROM jobs
WHERE j.id = jobs.id
RETURNING j.id;

COMMIT;
```

`SKIP LOCKED` hữu ích khi nhiều worker cùng lấy việc từ một bảng queue: worker này có thể lấy hàng chưa bị worker khác khóa. Nhưng kết quả có thể bỏ qua một hàng đang bị khóa, nên không phù hợp nếu nghiệp vụ cần đọc một tập kết quả đầy đủ và nhất quán theo nghĩa thông thường.

`NOWAIT` và `SKIP LOCKED` áp dụng cho khóa hàng; câu lệnh vẫn cần lấy khóa cấp bảng theo quy tắc bình thường và có thể phải chờ khóa cấp bảng. Chúng không thay thế timeout tổng câu lệnh, mà là lựa chọn điều khiển hành vi khóa hàng ở một số truy vấn cụ thể.

## 12. Chọn timeout theo loại workload

Không có một con số phù hợp cho mọi hệ thống. Cần bắt đầu từ ngân sách thời gian mà người dùng hoặc tác vụ được phép tiêu thụ.

| Workload | Cân nhắc |
| --- | --- |
| API đọc/ghi tương tác | Pool wait ngắn; connect timeout có giới hạn; statement timeout phù hợp SLA; lock timeout thường thấp hơn statement timeout. |
| Worker xử lý queue | Có thể dùng `SKIP LOCKED`; statement timeout theo kích thước công việc; theo dõi thời gian giữ transaction. |
| Báo cáo lớn | Có thể cần statement timeout dài hơn hoặc role riêng; giới hạn concurrency và tài nguyên. |
| Migration/schema change | Lập kế hoạch riêng; lock timeout thấp có thể giúp migration thất bại sớm thay vì chặn request lâu. |
| ETL/batch | Timeout theo kích thước batch; chia nhỏ công việc và có khả năng tiếp tục sau lỗi. |
| Kết nối đến database từ xa | Connection timeout cần phản ánh độ trễ mạng, DNS/TLS và yêu cầu failover. |

### 12.1. Ví dụ ngân sách thời gian

Giả sử API cần phản hồi trong 3 giây. Một ngân sách minh họa:

| Giai đoạn | Giới hạn minh họa |
| --- | ---: |
| Chờ connection pool | 300 ms |
| Thiết lập kết nối mới nếu cần | 1 s |
| Thực thi một statement | 1.5 s |
| Phần còn lại cho xử lý ứng dụng và truyền kết quả | Khoảng 200 ms |

Đây chỉ là ví dụ thiết kế. Nếu request sử dụng connection đã có trong pool thì không cần cộng thời gian handshake mới. Nếu một transaction gồm nhiều statement, ngân sách tổng cần tính cho cả chuỗi thao tác, không chỉ từng statement riêng lẻ.

### 12.2. Timeout và retry

Retry có thể hữu ích với lỗi tạm thời, nhưng retry mù quáng có thể làm tải tăng mạnh:

- Một truy vấn chậm bị timeout.
- Nhiều request đồng loạt retry.
- Database nhận thêm truy vấn trong lúc đang quá tải.
- Thời gian chờ và số connection tiếp tục tăng.

Khi retry:

- Chỉ retry lỗi được xác định là tạm thời và thao tác có thể chạy lại an toàn.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và ngân sách thời gian tổng.
- Không retry liên tục lỗi SQL do dữ liệu, cú pháp hoặc quyền.
- Với thao tác ghi, dùng idempotency key hoặc thiết kế transaction để tránh ghi trùng.

Timeout không cho biết chắc chắn thao tác ghi đã không xảy ra. Nếu client mất kết nối sau khi server đã commit nhưng trước khi client nhận phản hồi, ứng dụng có thể không biết kết quả cuối cùng. Cần thiết kế idempotency và cơ chế xác minh trạng thái thay vì tự động gửi lại mọi thao tác ghi.

## 13. Xử lý lỗi timeout trong ứng dụng

Khi PostgreSQL hủy statement do timeout, ứng dụng cần:

1. Nhận diện loại lỗi và ghi log an toàn.
2. Nếu đang trong transaction tường minh, rollback transaction hoặc rollback tới savepoint phù hợp.
3. Không tiếp tục dùng transaction đã ở trạng thái aborted như thể chưa có lỗi.
4. Trả connection về pool theo quy trình của driver; nếu trạng thái connection không còn đáng tin, loại bỏ connection thay vì tái sử dụng.
5. Trả lỗi ứng dụng phù hợp, không phơi bày SQL hoặc thông tin nhạy cảm cho người dùng cuối.
6. Ghi nhận metric theo từng loại timeout để tìm đúng tầng đang bị nghẽn.

Các mã SQLSTATE PostgreSQL thường gặp:

| SQLSTATE | Ý nghĩa |
| --- | --- |
| `57014` | `query_canceled`; có thể do `statement_timeout`, yêu cầu cancel từ client hoặc nguyên nhân hủy khác. |
| `55P03` | `lock_not_available`; thường gặp khi `lock_timeout` hoặc yêu cầu khóa `NOWAIT` không thể được đáp ứng. |
| Lỗi kết nối phía client | Có thể xảy ra trước khi có session PostgreSQL; thường không có SQLSTATE từ server cho lần kết nối thất bại đó. |

Không phân loại mọi `57014` thành statement timeout nếu chưa xem context; người dùng hoặc driver cũng có thể chủ động hủy truy vấn.

## 14. Những sai lầm thường gặp

**Sai lầm 1 — “Connection timeout và pool timeout là một.”**  
Không. Pool timeout là chờ connection rảnh; connection timeout là thiết lập kết nối mới với database.

**Sai lầm 2 — “connect_timeout hủy truy vấn chạy lâu.”**  
Không. Nó giới hạn giai đoạn thiết lập kết nối, không giới hạn câu SQL sau khi kết nối đã thành công.

**Sai lầm 3 — “statement_timeout chỉ đo thời gian CPU.”**  
Không. Nó giới hạn thời gian câu lệnh, bao gồm cả thời gian câu lệnh chờ khóa.

**Sai lầm 4 — “lock_timeout giới hạn toàn bộ câu SQL.”**  
Không. Nó giới hạn từng lần chờ khóa; truy vấn có thể tiếp tục chạy lâu sau khi lấy được khóa.

**Sai lầm 5 — “Đặt lock_timeout dài hơn statement_timeout sẽ có thêm bảo vệ.”**  
Thường không. Giới hạn tổng câu lệnh có thể hết trước khi lock timeout có cơ hội phát huy tác dụng.

**Sai lầm 6 — “SET LOCAL có thể chạy riêng rồi áp dụng cho câu lệnh tiếp theo.”**  
Không. `SET LOCAL` cần nằm trong transaction và chỉ có hiệu lực tới hết transaction đó.

**Sai lầm 7 — “Đổi ALTER ROLE SET sẽ cập nhật ngay mọi connection trong pool.”**  
Không. Thiết lập mặc định được áp dụng khi session mới đăng nhập; connection hiện hữu cần được xử lý riêng.

**Sai lầm 8 — “Timeout xảy ra thì có thể tiếp tục dùng transaction.”**  
Không. Sau lỗi câu lệnh trong transaction, PostgreSQL thường đánh dấu transaction là aborted; cần rollback hoặc rollback tới savepoint.

**Sai lầm 9 — “Tăng pool size luôn giải quyết pool timeout.”**  
Không. Pool lớn hơn có thể làm database quá tải nếu nguyên nhân thực là truy vấn chậm, transaction dài hoặc giới hạn tài nguyên.

**Sai lầm 10 — “Client timeout bảo đảm server dừng truy vấn ngay lập tức.”**  
Không. Điều đó phụ thuộc driver có gửi cancel và server có xử lý được yêu cầu; cần thêm giới hạn phía server.

**Sai lầm 11 — “Retry ngay sau timeout luôn an toàn.”**  
Không. Có thể làm quá tải tăng lên hoặc thực hiện lặp một thao tác ghi đã commit nhưng client chưa nhận phản hồi.

## 15. Bài tập tự kiểm tra

**Câu 1.** Request không lấy được connection rảnh trong pool là loại timeout nào?

*Gợi ý đáp án:* Pool acquisition timeout, do thư viện pool phía ứng dụng quản lý.

**Câu 2.** Trong libpq, `connect_timeout=5` giới hạn giai đoạn nào và dùng đơn vị gì?

*Gợi ý đáp án:* Giới hạn thời gian thiết lập kết nối, tính bằng giây; không giới hạn thời gian chạy SQL.

**Câu 3.** `statement_timeout = '10s'` có tính thời gian chờ khóa không?

*Gợi ý đáp án:* Có. Nó giới hạn tổng thời gian câu lệnh, trong đó có thời gian chờ khóa.

**Câu 4.** `lock_timeout = '2s'` có nghĩa một câu SQL không thể chạy quá 2 giây không?

*Gợi ý đáp án:* Không. Nó giới hạn mỗi lần chờ khóa; thời gian xử lý sau khi có khóa không bị giới hạn bởi tham số này.

**Câu 5.** Vì sao thường đặt `lock_timeout` thấp hơn `statement_timeout`?

*Gợi ý đáp án:* Để phát hiện và hủy sớm thao tác bị chặn, trong khi vẫn có giới hạn tổng thời gian cho toàn câu lệnh.

**Câu 6.** `idle_in_transaction_session_timeout` giải quyết vấn đề gì?

*Gợi ý đáp án:* Kết thúc session để transaction mở nhưng không hoạt động quá lâu, tránh giữ khóa và snapshot không cần thiết.

**Câu 7.** Khi nào dùng `SET LOCAL` thay cho `SET`?

*Gợi ý đáp án:* Khi muốn timeout chỉ có hiệu lực trong một transaction, đặc biệt hữu ích với connection pool để tránh rò rỉ session setting sang request khác.

**Câu 8.** Sau khi một statement bị timeout trong transaction tường minh, ứng dụng cần làm gì?

*Gợi ý đáp án:* Rollback transaction hoặc rollback tới savepoint phù hợp trước khi tiếp tục; không coi transaction vẫn bình thường.

**Câu 9.** Công cụ PostgreSQL nào giúp tìm PID đang chặn một session?

*Gợi ý đáp án:* Hàm `pg_blocking_pids(pid)` kết hợp `pg_stat_activity`.

**Câu 10.** Vì sao retry ngay một lệnh thanh toán sau timeout có thể gây nguy hiểm?

*Gợi ý đáp án:* Server có thể đã commit nhưng phản hồi bị mất; retry có thể tạo giao dịch trùng nếu thao tác không idempotent.

## Tổng kết

`connect_timeout`, `statement_timeout` và `lock_timeout` bảo vệ ba giai đoạn khác nhau: **thiết lập kết nối, thực thi câu lệnh và chờ khóa**. Pool acquisition timeout lại thuộc lớp quản lý connection phía ứng dụng; `idle_in_transaction_session_timeout` xử lý session để transaction mở nhưng không hoạt động.

Hãy đặt giới hạn theo ngân sách thời gian và loại workload, cấu hình đúng phạm vi session/transaction/role, tránh để session setting rò rỉ qua pool, đồng thời xử lý rollback và retry có kiểm soát. Khi gặp timeout, đo riêng thời gian chờ pool, kết nối, thực thi và chờ khóa để tìm đúng nguyên nhân thay vì chỉ tăng mọi giới hạn.
