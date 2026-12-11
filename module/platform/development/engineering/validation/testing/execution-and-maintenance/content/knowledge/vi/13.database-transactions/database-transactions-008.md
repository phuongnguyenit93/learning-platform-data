# Chẩn đoán deadlock, connection leak và transaction timeout

Khi test hoặc ứng dụng làm việc với database, một request có thể bị treo chờ khóa, transaction bị hủy do timeout hoặc connection pool không còn connection rảnh để cấp phát. Các triệu chứng trên bề mặt thường giống nhau: API phản hồi chậm, test timeout, job CI bị treo hoặc nhiều request đồng thời thất bại. Tuy nhiên, nguyên nhân và cách xử lý khác nhau. Deadlock là chu trình chờ khóa; connection leak là connection được mượn nhưng không được trả lại đúng lúc; transaction timeout là giới hạn thời gian của transaction bị vượt quá. Ngoài ra còn có lock wait timeout, statement/query timeout và pool acquisition timeout.

Chẩn đoán đúng cần ghép dữ liệu từ database, connection pool, application log và trace của request. Người vận hành phải xác định **session nào đang chờ, session nào đang giữ khóa, transaction bắt đầu từ khi nào, connection đang được ai mượn và timeout xảy ra ở lớp nào**. Sau khi thu thập bằng chứng, mới chọn biện pháp xử lý phù hợp và kiểm tra trạng thái dữ liệu sau rollback hoặc retry.

## 1. Phân biệt ba vấn đề chính

| Vấn đề | Bản chất | Dấu hiệu thường gặp | Nguồn kiểm tra ưu tiên |
| --- | --- | --- | --- |
| Deadlock | Hai hoặc nhiều transaction tạo thành chu trình chờ tài nguyên/khóa | Database phát hiện deadlock và hủy một transaction; lỗi có deadlock detail | Lock wait graph, database error log, transaction/session view |
| Connection leak | Ứng dụng mượn connection từ pool nhưng không trả lại | Active connections tăng, idle giảm, pending borrowers tăng, pool cạn | Pool metrics, leak detection log, stack trace nơi mượn connection |
| Transaction timeout | Transaction vượt quá giới hạn thời gian được cấu hình | Transaction bị rollback/hủy hoặc request bị timeout | Transaction manager, database session, application log và timeout config |

Ba vấn đề có thể liên quan nhưng không đồng nghĩa. Một transaction bị treo chờ khóa có thể giữ connection lâu, khiến pool cạn. Pool cạn có thể làm request chờ lấy connection rồi vượt acquisition timeout, dù database không có deadlock. Một transaction dài có thể bị timeout vì query chậm, lock wait hoặc code giữ transaction mở trong khi chờ dịch vụ ngoài.

## 2. Hiểu chu trình deadlock

Deadlock xảy ra khi mỗi transaction giữ một tài nguyên mà transaction khác cần, đồng thời chờ tài nguyên đang bị giữ. Khi các quan hệ chờ tạo thành chu trình, không transaction nào có thể tiếp tục nếu không có một bên nhường hoặc bị hủy.

Ví dụ hai transaction cập nhật hai tài khoản theo thứ tự ngược nhau:

```mermaid
flowchart LR
    A[Transaction A] -->|Giữ khóa Account 1| R1[(Account 1)]
    B[Transaction B] -->|Giữ khóa Account 2| R2[(Account 2)]
    A -->|Chờ khóa Account 2| R2
    B -->|Chờ khóa Account 1| R1
```

Diễn biến:

1. Transaction A khóa hàng Account 1.
2. Transaction B khóa hàng Account 2.
3. A cần Account 2 nên phải chờ B.
4. B cần Account 1 nên phải chờ A.
5. Database phát hiện chu trình và chọn một transaction làm deadlock victim để hủy/rollback, giải phóng khóa cho transaction còn lại.

Database thường tự phát hiện deadlock theo cơ chế riêng. Transaction bị chọn làm victim có thể nhận lỗi như deadlock detected hoặc deadlock victim. Transaction còn lại có thể tiếp tục. Chi tiết mã lỗi và cách rollback phụ thuộc database engine, driver và transaction manager.

### Deadlock khác lock wait thông thường

Một transaction chờ khóa chưa chắc là deadlock. Nếu A giữ khóa và B chờ A, nhưng A không chờ B hay tài nguyên nào do B giữ, đây chỉ là blocking/lock wait. B có thể tiếp tục khi A commit hoặc rollback. Deadlock yêu cầu có chu trình chờ.

| Tình huống | Có chu trình? | Kết quả thường gặp |
| --- | --- | --- |
| B chờ A, A vẫn xử lý và sẽ commit | Không | B tiếp tục sau khi A nhả khóa |
| A chờ B và B chờ A | Có | Database phát hiện và hủy một transaction |
| B chờ A quá thời hạn lock wait | Không nhất thiết | B nhận lock wait timeout |
| Query chạy lâu nhưng không chờ khóa | Không | Có thể là query chậm, thiếu index hoặc tải tài nguyên |

Không kết luận deadlock chỉ từ việc request bị treo. Cần bằng chứng về wait graph hoặc thông báo deadlock từ database.

## 3. Nguyên nhân deadlock thường gặp

Deadlock thường xuất hiện khi nhiều transaction truy cập cùng tập dữ liệu theo thứ tự khác nhau hoặc giữ khóa quá lâu.

- Hai luồng cập nhật nhiều bảng theo thứ tự ngược nhau.
- Một transaction cập nhật bản ghi cha rồi bản ghi con, transaction khác làm ngược lại.
- Query khóa phạm vi dữ liệu rộng do thiếu index hoặc điều kiện lọc không chọn lọc.
- Transaction đọc rồi cập nhật nhiều hàng mà không có thứ tự ổn định.
- Job nền và request người dùng cùng sửa một nhóm bản ghi.
- Isolation level hoặc câu lệnh khóa làm phạm vi khóa rộng hơn dự kiến.
- Transaction giữ khóa trong lúc gọi HTTP, chờ người dùng hoặc xử lý tác vụ dài.
- Foreign key, unique constraint, trigger hoặc index khiến thao tác ghi cần thêm khóa mà code không nhận ra.

Deadlock không nhất thiết là lỗi database. Database thường đang bảo vệ tính nhất quán bằng cách phát hiện và phá chu trình. Nguyên nhân gốc thường nằm ở thứ tự truy cập dữ liệu, độ dài transaction hoặc thiết kế truy vấn.

## 4. Đọc deadlock report và lock wait graph

Khi deadlock xảy ra, database có thể ghi lại transaction tham gia, câu lệnh đang chạy, khóa bị yêu cầu, khóa đang được giữ và transaction được chọn làm victim. Đây là bằng chứng quan trọng nhất để tìm chu trình.

Khi đọc report, xác định:

1. Transaction/session ID của từng bên.
2. Câu lệnh đang chạy tại thời điểm deadlock.
3. Object bị khóa: table, index, row/key, page hoặc resource tùy engine.
4. Loại lock đang giữ và loại lock đang yêu cầu.
5. Quan hệ transaction nào chờ transaction nào.
6. Transaction nào bị chọn làm victim và lỗi trả về cho ứng dụng.
7. Application name, user, host, request ID hoặc trace ID nếu database ghi nhận.

Không chỉ xem câu SQL cuối cùng. Một transaction có thể đã giữ khóa từ câu lệnh trước, sau đó chạy câu lệnh khác và mới phát sinh deadlock. Cần xem toàn bộ transaction sequence hoặc log đủ ngữ cảnh.

### Ví dụ thứ tự truy cập gây deadlock

```text
Flow A                         Flow B
------                         ------
BEGIN                          BEGIN
UPDATE account_1               UPDATE account_2
UPDATE account_2 (waits B)      UPDATE account_1 (waits A)
```

Một cách sửa thường gặp là thống nhất thứ tự cập nhật theo ID tăng dần hoặc theo một quy tắc cố định trong tất cả luồng. Tuy nhiên, phải xác minh mọi đường code và các khóa ngầm từ foreign key/trigger, không chỉ hai câu SQL nhìn thấy.

## 5. Chẩn đoán trên PostgreSQL

PostgreSQL cung cấp `pg_stat_activity`, `pg_locks` và hàm `pg_blocking_pids()` để xem session và quan hệ blocking. Cần quyền đọc thống kê phù hợp; một số thông tin query của session khác có thể bị giới hạn theo quyền và cấu hình.

### Tìm session đang chờ và blocker

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 300) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      cardinality(pg_blocking_pids(a.pid)) > 0
      OR a.state = 'idle in transaction'
  )
ORDER BY a.xact_start NULLS LAST;
```

Query này hỗ trợ tìm session bị block và transaction đang ở trạng thái `idle in transaction`. Nó là ảnh chụp tại thời điểm truy vấn; blocker có thể đã kết thúc trước khi kết quả được xem. Không nên giả định mọi `idle in transaction` đều là deadlock, nhưng transaction như vậy có thể giữ khóa và cần điều tra.

### Xem các lock đang được giữ/yêu cầu

```sql
SELECT
    l.pid,
    a.application_name,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid,
    a.state,
    a.wait_event_type,
    a.wait_event,
    left(a.query, 300) AS query_sample
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE l.database = (
    SELECT oid FROM pg_database WHERE datname = current_database()
)
ORDER BY l.granted, l.pid;
```

`granted = false` cho biết lock chưa được cấp. Một session có thể giữ nhiều loại lock; không phải mọi lock đều biểu thị vấn đề. Cần đối chiếu lock type, relation, transaction ID và blocker.

### Xem log deadlock

Kiểm tra PostgreSQL server log tại thời điểm lỗi. Khi được cấu hình, log có thể ghi `deadlock detected`, các process tham gia và câu lệnh liên quan. `log_lock_waits` có thể hỗ trợ ghi nhận lock wait kéo dài hơn `deadlock_timeout`; cấu hình log cần được quản lý cẩn thận để tránh ghi quá nhiều dữ liệu nhạy cảm hoặc tăng tải.

Không bật logging chi tiết trong production tùy tiện. Thực hiện theo quy trình vận hành, giới hạn thời gian và xem xét nội dung query có thể chứa dữ liệu nhạy cảm.

## 6. Chẩn đoán trên MySQL/InnoDB

Với MySQL dùng InnoDB, thông tin transaction và lock wait có thể được xem qua `information_schema.innodb_trx`, `performance_schema` và các view trong `sys` schema. Tên cột/view và mức chi tiết phụ thuộc phiên bản MySQL.

### Xem transaction đang hoạt động

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    trx_wait_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Query giúp nhận diện transaction lâu và transaction đang chờ. `trx_query` có thể NULL khi transaction không có statement hiện tại nhưng vẫn còn mở.

### Xem quan hệ lock wait

Nếu `sys` schema có view tương ứng, có thể xem `sys.innodb_lock_waits` để tìm waiting transaction, blocking transaction, thời gian chờ và query liên quan. Ví dụ:

```sql
SELECT
    waiting_pid,
    blocking_pid,
    wait_age,
    locked_table,
    locked_index,
    waiting_query,
    blocking_query
FROM sys.innodb_lock_waits;
```

Tên và cột của view cần được kiểm tra theo phiên bản đang triển khai. Nếu không có view này, dùng `performance_schema.data_lock_waits` kết hợp `data_locks` và `threads` theo schema của phiên bản MySQL.

### Xem deadlock gần nhất

```sql
SHOW ENGINE INNODB STATUS;
```

Phần `LATEST DETECTED DEADLOCK` thường chứa thông tin transaction, lock đang giữ/yêu cầu và transaction bị rollback. Đây là thông tin về deadlock gần nhất được lưu trong trạng thái InnoDB, nên cần thu thập sớm; một deadlock mới có thể thay thế nội dung trước đó. Server log cũng có thể được cấu hình để ghi deadlock chi tiết.

## 7. Connection pool và connection leak

Ứng dụng Java thường dùng connection pool để tái sử dụng kết nối database. Khi code gọi `DataSource.getConnection()`, pool cấp một connection đang rảnh. Khi gọi `Connection.close()`, với pooled connection, thao tác này thường trả connection về pool thay vì đóng socket vật lý ngay lập tức.

Connection leak xảy ra khi ứng dụng mượn connection nhưng không trả lại đúng lúc. Nguyên nhân phổ biến:

- Không đóng connection trong nhánh exception.
- Không đóng `ResultSet` hoặc `Statement` và giữ tham chiếu lâu.
- Transaction không commit/rollback và connection vẫn được giữ.
- Code quên kết thúc transaction trong `finally` hoặc framework lifecycle.
- Một đường code return sớm trước khi giải phóng connection.
- Async task giữ connection lâu hơn request gốc.
- Connection được truyền qua nhiều lớp nhưng ownership không rõ.

Connection leak khác với database có nhiều session. Pool có thể giữ sẵn một số connection vật lý ở trạng thái idle để tái sử dụng. Điều cần quan sát là số connection đang được mượn (active/in-use), số rảnh (idle), số thread đang chờ (pending) và thời gian giữ connection.

### Dùng try-with-resources cho JDBC

```java
public Optional<Order> findOrder(long id) throws SQLException {
    String sql = "select id, status from orders where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Optional.empty();
            }
            return Optional.of(new Order(
                result.getLong("id"),
                result.getString("status")
            ));
        }
    }
}
```

`try-with-resources` đóng `ResultSet`, `PreparedStatement` và trả `Connection` về pool kể cả khi return sớm hoặc exception xảy ra. Với framework ORM, dùng transaction/session lifecycle do framework quản lý và không tự đóng connection thuộc quyền sở hữu của framework.

### Không đóng nhầm connection do framework sở hữu

Nếu framework quản lý connection theo transaction, code repository không nên tự đóng hoặc commit connection ngoài contract của framework. Cần phân biệt connection do ứng dụng mượn trực tiếp từ `DataSource` với connection được inject hoặc quản lý bởi transaction manager. Một owner rõ ràng sẽ tránh cả leak lẫn double close.

## 8. Dấu hiệu pool đang cạn hoặc có leak

Các chỉ số quan trọng của pool gồm:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Active/in-use | Connection đang được mượn | Tăng liên tục và không giảm sau khi tải kết thúc |
| Idle/available | Connection sẵn sàng cấp phát | Bằng 0 kéo dài khi active chạm max |
| Pending/waiting borrowers | Thread đang chờ connection | Tăng cùng acquisition latency hoặc timeout |
| Total/max | Tổng connection và giới hạn pool | Pool thường xuyên chạm max |
| Acquire latency | Thời gian chờ lấy connection | Tăng dù query database không chậm tương ứng |
| Usage/hold duration | Thời gian connection được giữ | Một số connection bị giữ lâu bất thường |
| Leak detection warning | Connection được mượn lâu hơn ngưỡng cảnh báo | Stack trace nơi connection được lấy cần được xem xét |

Một pool chạm max không tự động chứng minh có leak. Query chậm, transaction dài, pool quá nhỏ hoặc workload tăng đột biến cũng làm active connection tăng. Cần so sánh pool metrics với database sessions, query latency, transaction age và request throughput.

### Leak detection là cảnh báo, không phải cơ chế tự thu hồi

Một số pool, ví dụ HikariCP, có leak detection threshold để ghi cảnh báo khi connection được giữ lâu hơn ngưỡng. Cảnh báo thường chứa stack trace nơi connection được mượn. Nó không nhất thiết tự đóng connection, vì thao tác đó có thể đang chạy hợp lệ nhưng lâu. Ngưỡng quá thấp tạo false positive; ngưỡng quá cao làm chậm phát hiện.

Khi nhận cảnh báo, kiểm tra connection có được trả lại sau khi tác vụ hoàn tất hay không, transaction có bị mở quá lâu không và stack trace thuộc code path nào.

## 9. Chẩn đoán transaction bị giữ quá lâu

Transaction dài có thể giữ row/table lock, snapshot hoặc connection, làm tăng blocking và áp lực pool. Một số nguyên nhân:

- Bắt đầu transaction quá sớm, trước khi validate hoặc xử lý dữ liệu thuần.
- Gọi HTTP, gửi email hoặc chờ message trong transaction.
- Chờ người dùng hoặc thực hiện thao tác file lâu khi transaction vẫn mở.
- Query thiếu index hoặc đọc quá nhiều hàng.
- Xử lý batch quá lớn trong một transaction.
- Exception bị bắt nhưng không rollback/đánh dấu transaction rollback-only.
- Nested transaction/propagation tạo transaction độc lập hoặc giữ lock lâu hơn dự kiến.
- Thread bị treo hoặc async flow không hoàn tất transaction.

Các trạng thái cần phân biệt:

- **Active transaction:** đang thực thi câu lệnh hoặc xử lý trong transaction.
- **Idle in transaction:** connection đang chờ lệnh mới nhưng transaction vẫn mở.
- **Lock wait:** transaction đang chờ một lock được cấp.
- **Long-running query:** câu lệnh chạy lâu, có thể không liên quan lock.
- **Connection borrowed:** ứng dụng vẫn giữ connection, dù database session có thể đang idle.

`idle in transaction` đáng chú ý vì transaction vẫn mở trong khi ứng dụng không gửi câu lệnh. Nó có thể giữ lock hoặc ngăn vacuum/cleanup tùy engine. Cần tìm request/thread đã mở transaction và lý do chưa commit/rollback.

## 10. Phân biệt các loại timeout

Từ “timeout” có thể chỉ nhiều giới hạn khác nhau. Nếu chỉ đọc một thông báo chung, dễ sửa nhầm tham số.

| Loại timeout | Thời gian được giới hạn | Ví dụ triệu chứng | Nơi kiểm tra |
| --- | --- | --- | --- |
| Pool acquisition timeout | Thời gian chờ mượn connection từ pool | `getConnection()` không nhận được connection kịp thời | Pool config/metrics và thread dump |
| Lock wait timeout | Thời gian chờ khóa database | Statement chờ row/table lock quá lâu | Database lock wait config và session view |
| Statement/query timeout | Thời gian thực thi một câu SQL | Query bị hủy vì chạy quá lâu | JDBC statement, driver và database setting |
| Transaction timeout | Tổng thời gian transaction được phép tồn tại | Transaction manager đánh dấu rollback-only hoặc hủy transaction | Framework transaction manager và database logs |
| Socket/network timeout | Thời gian chờ dữ liệu qua kết nối | Driver không nhận phản hồi từ database | Driver, network, proxy và server logs |
| Request timeout | Thời gian request end-to-end | API gateway/client trả timeout | Gateway, application trace và downstream spans |
| Test timeout | Giới hạn thời gian test method hoặc suite | Test framework đánh dấu test timeout | JUnit/build tool và test logs |

Các timeout có thể lồng nhau. Ví dụ request timeout 10 giây, pool acquisition timeout 3 giây, statement timeout 5 giây và transaction timeout 7 giây. Request có thể thất bại ở lớp đầu tiên chạm giới hạn; các lớp còn lại có thể tiếp tục cleanup hoặc rollback. Cần ghi rõ timeout nào phát sinh trước.

### Đừng tăng mọi timeout để che triệu chứng

Tăng timeout có thể giảm lỗi tạm thời nhưng cũng khiến thread và connection bị giữ lâu hơn, làm pool cạn nghiêm trọng hơn. Trước khi điều chỉnh, đo thời gian chờ pool, lock wait, query execution và transaction duration. Tối ưu truy vấn hoặc transaction boundary trước khi tăng giới hạn.

## 11. Đọc timeout từ application và database

Khi request timeout, ghép các mốc sau:

1. Request bắt đầu ở gateway/client.
2. Application nhận request và bắt đầu transaction.
3. Thread mượn connection từ pool.
4. Database nhận statement và bắt đầu xử lý.
5. Statement chờ lock hoặc thực thi query.
6. Database trả kết quả/lỗi hoặc client hủy request.
7. Application rollback/commit và trả connection về pool.

Nếu pool acquisition mất gần hết thời gian request, vấn đề có thể nằm ở pool exhaustion. Nếu lấy connection nhanh nhưng statement chờ lock, điều tra blocker/deadlock. Nếu statement chạy lâu mà không có wait event, xem query plan, I/O, CPU và số hàng xử lý. Nếu database đã hoàn tất nhưng client vẫn timeout, kiểm tra network, serialization hoặc downstream processing.

Log nên chứa request ID/trace ID, transaction ID nếu có, connection pool name, thời điểm bắt đầu/kết thúc transaction và tên query/operation. Tránh ghi SQL parameter chứa dữ liệu nhạy cảm vào log không được kiểm soát.

## 12. Quy trình điều tra sự cố theo thứ tự

Khi test hoặc service gặp deadlock, connection leak hoặc timeout, thực hiện theo thứ tự sau để không mất bằng chứng:

1. **Xác định phạm vi:** môi trường, database, service, module, run ID, thời điểm và số request bị ảnh hưởng.
2. **Ghi nhận triệu chứng:** lỗi cụ thể, mã SQL/vendor code, timeout layer, test ID và tần suất.
3. **Thu thập pool metrics:** active, idle, pending, max, acquire latency và leak warning.
4. **Thu thập database sessions:** session đang chạy/chờ, transaction age, wait event, query sample và application name.
5. **Tìm blocker hoặc deadlock graph:** ghi session/transaction ID, object và lock mode.
6. **Thu thập application trace/thread dump:** xác định thread đang giữ connection và call stack tương ứng.
7. **Đối chiếu thời gian:** đồng bộ timestamp giữa application, database, pool và test runner.
8. **Xác định lớp timeout:** pool, lock, statement, transaction, socket, request hay test framework.
9. **Kiểm tra trạng thái transaction:** commit, rollback, idle-in-transaction, transaction bị đánh dấu rollback-only hoặc connection còn mượn.
10. **Chọn biện pháp:** sửa thứ tự lock, query, transaction scope, resource ownership hoặc cấu hình timeout.
11. **Xác minh sau xử lý:** pool trở lại bình thường, không còn transaction treo và dữ liệu nhất quán.

Trước khi hủy session hoặc restart service, lưu các thông tin cần thiết. Restart có thể giải phóng connection nhưng cũng xóa dấu vết quan trọng và làm mất cơ hội xác định nguyên nhân gốc.

## 13. Biện pháp xử lý deadlock an toàn

Khi database phát hiện deadlock, victim thường đã bị rollback hoặc statement/transaction bị hủy theo engine và transaction manager. Ứng dụng cần xử lý lỗi có thể retry, nhưng phải retry toàn bộ transaction theo cách an toàn.

Các biện pháp:

- Thống nhất thứ tự truy cập nhiều hàng/bảng ở mọi code path.
- Giữ transaction ngắn và chỉ bao quanh thao tác database cần tính nguyên tử.
- Dùng index phù hợp để giảm số hàng cần khóa.
- Chỉ khóa các hàng cần thiết; tránh khóa rộng không cần thiết.
- Không gọi dịch vụ ngoài hoặc chờ người dùng trong khi đang giữ transaction.
- Xem xét isolation level và câu lệnh `SELECT ... FOR UPDATE` theo yêu cầu nhất quán.
- Chia batch lớn thành đơn vị nhỏ khi nghiệp vụ cho phép.
- Thiết kế retry có giới hạn cho lỗi deadlock có thể phục hồi.

### Retry phải có giới hạn và idempotency

Retry nên áp dụng cho transaction có thể chạy lại an toàn. Khi deadlock xảy ra, transaction bị rollback có thể được chạy lại từ đầu. Không chỉ chạy lại câu lệnh cuối vì các thao tác trước đó thuộc cùng transaction có thể đã bị rollback.

Quy tắc retry:

- Nhận diện đúng mã lỗi deadlock/serialization theo database và driver.
- Retry toàn bộ đơn vị transaction.
- Giới hạn số lần thử và dùng backoff có jitter.
- Giữ idempotency cho side effect ngoài database.
- Không retry lỗi validation, permission hoặc constraint không có khả năng tự hết.
- Ghi attempt count, transaction ID và lý do retry.

Nếu transaction vừa ghi database vừa gửi email hoặc gọi payment provider, retry mù quáng có thể gửi trùng side effect. Dùng transactional outbox, idempotency key hoặc phát side effect sau commit theo thiết kế phù hợp.

### Hủy session có chủ đích

Chỉ DBA hoặc người có quyền vận hành phù hợp mới nên cancel query/terminate session sau khi đánh giá blocker, tác động và owner. Hủy nhầm session có thể rollback công việc hợp lệ hoặc ảnh hưởng người dùng. Trước khi can thiệp, ghi session ID, application name, query, transaction age, owner và lý do.

## 14. Biện pháp xử lý connection leak và pool exhaustion

Khi pool cạn, trước hết xác định connection đang được giữ bởi request/thread nào. Nếu có leak detection stack trace, truy về call site đã mượn connection. Kiểm tra mọi đường thoát: return sớm, exception, timeout, cancellation và async callback.

Các biện pháp:

- Đóng JDBC resource bằng `try-with-resources`.
- Dùng transaction manager/framework đúng ownership model.
- Bảo đảm rollback khi exception và trả connection về pool.
- Không giữ connection trong lúc gọi HTTP, sleep hoặc chờ user input.
- Đóng result set/statement và tránh giữ cursor quá lâu.
- Không truyền connection qua thread khác nếu framework không hỗ trợ.
- Theo dõi active/idle/pending và connection hold duration.
- Dùng leak detection threshold hợp lý trong môi trường phù hợp.
- Đặt giới hạn pool dựa trên khả năng database và tổng số replica, không chỉ tăng max pool.

Tăng pool size có thể làm giảm pending tạm thời nhưng cũng tăng số session và contention ở database. Nếu query chậm hoặc transaction giữ connection lâu, pool lớn hơn có thể làm database quá tải. Hãy tính tổng connection tối đa từ số replica nhân với pool size và các client/job khác.

## 15. Biện pháp xử lý transaction timeout

Khi transaction timeout, cần tìm phần thời gian bị tiêu tốn: lấy connection, chờ lock, chạy query hay xử lý trong application. Sau đó thu hẹp transaction scope và tối ưu phần gây chậm.

Các biện pháp:

- Bắt đầu transaction ngay trước thao tác cần atomicity, không quá sớm.
- Commit/rollback ngay khi hoàn tất phần database.
- Không thực hiện network call, file I/O hoặc tương tác người dùng trong transaction nếu có thể tránh.
- Tối ưu query và index; phân trang hoặc batch khi phù hợp.
- Tránh giữ transaction mở khi xử lý dữ liệu lớn trong application memory.
- Xem lại propagation, nested transaction và timeout của transaction manager.
- Đặt statement/lock/transaction/request timeout theo thứ tự hợp lý.
- Xác minh timeout ở tầng database và tầng framework không mâu thuẫn.

Timeout không nên chỉ được tăng để làm test pass. Nếu nghiệp vụ thật sự cần một transaction dài, phải chứng minh resource, lock contention và khả năng rollback được kiểm soát.

## 16. Thiết kế test tái hiện deadlock và timeout

Các lỗi concurrency khó tái hiện nếu chỉ chạy hai request liên tiếp. Test cần điều khiển thứ tự thao tác bằng barrier/latch và dùng database engine phù hợp với production.

### Test deadlock có kiểm soát

Một test integration có thể:

1. Tạo hai bản ghi và xác nhận trạng thái ban đầu.
2. Mở hai connection/transaction độc lập.
3. Transaction A khóa bản ghi thứ nhất; transaction B khóa bản ghi thứ hai.
4. Dùng barrier để cả hai tiếp tục tới bước yêu cầu khóa còn lại.
5. Xác minh database phát hiện deadlock hoặc một transaction nhận lỗi phù hợp.
6. Xác minh transaction còn lại có thể hoàn tất.
7. Đọc lại dữ liệu để xác minh không có trạng thái cập nhật một phần.
8. Cleanup fixture và đóng mọi connection trong mọi đường thoát.

Không dùng `sleep()` cố định làm cơ chế đồng bộ chính. Dùng `CountDownLatch`, barrier hoặc công cụ đồng bộ tương đương để tạo thứ tự xác định. Test cần timeout giới hạn để tránh treo CI nếu deadlock không được phát hiện như dự kiến.

### Test lock wait timeout

Tạo transaction A giữ khóa, transaction B yêu cầu khóa đó và đặt lock wait timeout thấp trong phạm vi test. Xác minh B nhận đúng lỗi timeout, sau đó A commit/rollback và kiểm tra database trở lại trạng thái bình thường. Đây là test blocking timeout, không phải test deadlock.

### Test connection leak

Chạy một nhóm test lặp nhiều lần với pool nhỏ có kiểm soát, sau mỗi test xác minh active connection trở về baseline và pending borrower không tăng liên tục. Có thể bật leak detection trong test environment và kiểm tra log. Tránh chỉ assert số connection vật lý bằng không vì pool có thể giữ idle connection hợp lệ.

### Test transaction timeout

Tạo một transaction vượt giới hạn được cấu hình bằng cơ chế có thể điều khiển, xác minh transaction bị rollback và dữ liệu không commit một phần. Test cần phân biệt transaction timeout với statement timeout và request timeout.

## 17. Ví dụ: chuyển tiền giữa hai tài khoản

Giả sử hai request đồng thời chuyển tiền giữa Account A và Account B. Nếu một luồng khóa A rồi B, trong khi luồng khác khóa B rồi A, có thể hình thành deadlock.

Một cách giảm rủi ro là khóa tài khoản theo thứ tự ID ổn định:

```java
@Transactional
public void transfer(long fromId, long toId, Money amount) {
    long firstId = Math.min(fromId, toId);
    long secondId = Math.max(fromId, toId);

    Account first = repository.findForUpdate(firstId);
    Account second = repository.findForUpdate(secondId);

    Account source = fromId == firstId ? first : second;
    Account target = toId == firstId ? first : second;

    source.debit(amount);
    target.credit(amount);

    repository.save(source);
    repository.save(target);
}
```

Đây là ví dụ minh họa; câu lệnh khóa và transaction semantics phụ thuộc database/framework. Mọi code path cập nhật hai tài khoản phải tuân theo cùng thứ tự. Nếu một luồng khác vẫn khóa theo thứ tự ngược, nguy cơ deadlock còn tồn tại.

Test cần chạy hai transfer đồng thời theo hai chiều, sau đó xác minh:

- Tổng số dư được bảo toàn theo quy tắc nghiệp vụ.
- Không có tài khoản bị ghi một phần.
- Deadlock không xuất hiện hoặc được retry có kiểm soát nếu policy cho phép.
- Mọi connection được trả về pool.
- Transaction không còn ở trạng thái mở sau khi test kết thúc.

## 18. Bằng chứng cần thu thập khi sự cố xảy ra

Để điều tra có thể tái lập, lưu bằng chứng từ nhiều lớp:

| Nhóm | Thông tin cần lưu |
| --- | --- |
| Run context | Run ID, test ID, build/commit, environment, thời điểm và timezone |
| Database session | Session/process ID, transaction ID, user, application name, state và transaction age |
| Lock | Waiter/blocker, lock type/mode, object/index, deadlock graph hoặc report |
| SQL | Query sample/fingerprint, plan nếu phù hợp, statement start/end; tránh lộ parameter nhạy cảm |
| Pool | Active, idle, pending, max, acquire latency, hold duration và leak warning |
| Application | Request/trace ID, thread name, stack trace, transaction boundary và exception chain |
| Timeout | Loại timeout, giá trị cấu hình, thời điểm hết hạn và lớp phát sinh |
| Outcome | Commit/rollback, victim transaction, retry count và trạng thái dữ liệu sau xử lý |

Timestamp cần có timezone hoặc UTC. Nếu application và database lệch đồng hồ, ghi nhận độ lệch ước tính và dùng trace/request ID để liên kết. Không chỉ lưu log sau khi đã restart hoặc terminate session; thu thập trước khi can thiệp nếu tình huống cho phép.

## 19. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi lock wait là deadlock | Chẩn đoán sai và sửa nhầm code | Tìm chu trình blocker/waiter hoặc deadlock report |
| Tăng pool size ngay khi pool cạn | Có thể làm database quá tải hơn | Kiểm tra leak, query latency, transaction age và tổng pool across replicas |
| Tăng mọi timeout | Thread/connection bị giữ lâu hơn | Xác định timeout layer và sửa nguyên nhân trước |
| Retry một statement trong transaction đã rollback | Dữ liệu và transaction state không nhất quán | Retry toàn bộ transaction từ đầu |
| Retry side effect ngoài database không có idempotency | Gửi thanh toán/email/event trùng | Dùng idempotency key hoặc outbox |
| Đóng connection do framework quản lý | Phá transaction hoặc gây lỗi double close | Xác định owner và tuân thủ transaction manager |
| Bỏ qua exception trong cleanup | Leak tiếp tục tích tụ | Ghi lỗi và xác minh connection được trả về |
| Chỉ xem query cuối cùng trong deadlock | Bỏ qua lock đã giữ từ trước | Đọc toàn bộ transaction/deadlock graph |
| Dùng sleep để tạo concurrency test | Test flaky theo tải CI | Dùng barrier/latch và timeout rõ ràng |
| Restart service trước khi thu thập evidence | Mất session, stack trace và deadlock context | Thu thập pool/session/log trước khi can thiệp |

## 20. Checklist chẩn đoán và phòng ngừa

Khi gặp deadlock, connection leak hoặc transaction timeout, hãy xác nhận:

- [ ] Đã phân biệt deadlock, blocking, pool exhaustion và các loại timeout.
- [ ] Đã ghi run ID, request/trace ID, database, môi trường và timestamp có timezone.
- [ ] Đã thu thập session/transaction age, wait event và blocker trước khi can thiệp.
- [ ] Deadlock graph hoặc database log đã được lưu nếu có.
- [ ] Pool active/idle/pending/max và acquisition latency đã được đối chiếu.
- [ ] Đã tìm stack trace nơi connection được mượn và kiểm tra mọi đường cleanup.
- [ ] Đã xác định timeout phát sinh ở pool, lock, statement, transaction, socket hay request.
- [ ] Transaction boundary không bao quanh network call hoặc chờ không cần thiết.
- [ ] Query và index đã được xem xét để giảm thời gian giữ lock.
- [ ] Các luồng cập nhật nhiều tài nguyên dùng thứ tự khóa nhất quán.
- [ ] Retry có giới hạn, backoff và idempotency phù hợp.
- [ ] Test concurrency dùng synchronization rõ ràng, không phụ thuộc sleep cố định.
- [ ] Dữ liệu sau rollback/retry được xác minh nhất quán.
- [ ] Connection và transaction trở về trạng thái baseline sau test.

Deadlock, connection leak và transaction timeout cần được điều tra ở cả database lẫn ứng dụng. Lock graph cho biết quan hệ chờ; pool metrics và stack trace cho biết ai đang giữ connection; transaction age và timeout configuration cho biết thời gian bị tiêu tốn ở đâu. Khi thu thập các bằng chứng này trước khi can thiệp, sửa transaction scope, thứ tự lock, resource ownership và retry policy theo nguyên nhân thực tế, nhóm có thể giảm lỗi treo, tránh pool exhaustion và làm cho test concurrency đáng tin cậy hơn trong CI/CD.
