# Validation, idle timeout, max lifetime và chính sách pool như HikariCP

## Vì sao connection pool phải kiểm tra và thay vòng đời connection?

Connection pool giữ các physical connection tới database để tái sử dụng. Cách này giảm chi phí TCP connect, authentication và khởi tạo session, nhưng connection không tồn tại mãi. Database có thể đóng session do idle timeout hoặc giới hạn tuổi; proxy/firewall/NAT có thể hết hạn flow; mạng có thể reset; database có thể failover hoặc restart. Một connection từng hoạt động tốt có thể trở thành stale khi đang nằm idle trong pool.

Pool cần những chính sách khác nhau cho những câu hỏi khác nhau:

- **Validation**: connection có còn sử dụng được trước khi cấp cho borrower không?
- **Idle timeout**: connection nằm không trong pool bao lâu thì có thể loại bỏ để giảm tài nguyên?
- **Max lifetime**: physical connection được phép tồn tại tối đa bao lâu?
- **Keepalive**: connection idle có cần được kiểm tra định kỳ để tránh bị hạ tầng đóng âm thầm không?
- **Acquire timeout**: borrower chờ connection tối đa bao lâu khi pool hết capacity?

Các chính sách này bổ sung cho nhau. Validation không giữ connection sống mãi; keepalive không thay thế max lifetime; idle timeout không giới hạn tuổi của connection đang được sử dụng; max lifetime không phải query timeout và không nên cưỡng bức ngắt transaction đang chạy.

## 1. Vòng đời physical connection trong pool

Một physical connection thường đi qua các trạng thái:

1. Pool tạo connection mới và thiết lập session với database.
2. Pool kiểm tra connection theo cơ chế validation phù hợp.
3. Pool cấp một logical `Connection` handle cho borrower.
4. Borrower thực thi statement/transaction và trả handle bằng `Connection.close()`.
5. Pool reset trạng thái cần thiết rồi đưa physical connection về nhóm idle nếu nó còn hợp lệ và chưa hết tuổi.
6. Pool có thể validate/keepalive khi idle, cấp lại cho borrower hoặc đánh dấu loại bỏ.
7. Khi idle quá lâu, quá max lifetime, lỗi hoặc pool shutdown, pool đóng physical connection và có thể tạo connection thay thế.

```mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Validating: TCP/session established
    Validating --> Idle: valid
    Validating --> Evicted: invalid
    Idle --> Leased: borrower acquires
    Leased --> Resetting: Connection.close()
    Resetting --> Idle: healthy and within lifetime
    Resetting --> Evicted: broken or expired
    Idle --> Validating: borrow/keepalive check
    Idle --> Evicted: idle timeout / max lifetime / shutdown
    Evicted --> [*]: physical close
```

Logical `Connection.close()` thường chỉ trả lease về pool. Pool mới quyết định giữ physical connection hay đóng nó. Điều này giúp tách lifecycle ngắn của operation khỏi lifecycle dài hơn của socket/database session.

## 2. Validation: kiểm tra connection còn sống

### 2.1. Validation giải quyết vấn đề gì?

Một connection có thể bị đóng bởi database, proxy hoặc mạng trong lúc nằm idle. Nếu pool cấp connection stale cho borrower, câu SQL đầu tiên có thể thất bại với lỗi connection reset, broken pipe, communications link failure hoặc SQLState thuộc nhóm connection exception.

Validation giúp pool phát hiện một số connection không còn dùng được trước khi giao cho borrower. Nó không bảo đảm connection sẽ tiếp tục sống sau thời điểm kiểm tra: mạng có thể đứt ngay sau validation. Đây là race không thể loại bỏ hoàn toàn; ứng dụng vẫn phải xử lý lỗi kết nối khi query/commit.

### 2.2. JDBC `Connection.isValid()`

JDBC 4 cung cấp `Connection.isValid(int timeout)` để driver kiểm tra connection còn hợp lệ. Timeout của API này tính bằng giây.

```java
try (Connection connection = dataSource.getConnection()) {
    boolean valid = connection.isValid(2);
    if (!valid) {
        throw new SQLException("Database connection is not valid");
    }

    // Tiếp tục thao tác cần thiết.
}
```

Đây là ví dụ gọi trực tiếp API JDBC để minh họa semantics. Trong ứng dụng dùng pool, thông thường để pool thực hiện validation theo cấu hình của nó; không cần tự gọi `isValid()` trước mọi query vì có thể tạo thêm round-trip và trùng công việc pool.

Driver quyết định cách kiểm tra theo contract JDBC và database. Có driver dùng protocol ping hoặc cơ chế tương đương; không giả định mọi driver thực hiện cùng một câu SQL.

Lưu ý đơn vị: tham số `timeout` của JDBC `Connection.isValid(int)` tính bằng giây, trong khi HikariCP `validationTimeout` tính bằng millisecond. Khi chuyển cấu hình giữa API, phải đổi đơn vị rõ ràng.

### 2.3. Validation query và `connectionTestQuery`

Một số pool hỗ trợ câu query kiểm tra, thường là một lệnh rất nhẹ như `SELECT 1`. Đây là cách tương thích với driver cũ không hỗ trợ JDBC 4 `isValid()` đúng cách.

Với HikariCP, khuyến nghị thông thường là để pool dùng JDBC4 `Connection.isValid()` nếu driver hỗ trợ. Chỉ cấu hình `connectionTestQuery` khi driver không hỗ trợ JDBC4 validation phù hợp. Query kiểm tra cần nhẹ, không đọc bảng lớn, không gọi stored procedure có side effect và không làm thay đổi session state.

Ví dụ cấu hình legacy:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);
config.setConnectionTestQuery("SELECT 1");
```

Không nên đặt validation query theo thói quen nếu driver đã hỗ trợ `isValid()`. Mỗi lần kiểm tra bằng SQL có thể tiêu thụ round-trip, CPU database và connection capacity.

### 2.4. Validation không phải health check toàn hệ thống

Một connection valid chỉ cho biết connection đó có thể giao tiếp với database theo cơ chế driver. Nó không chứng minh:

- Query nghiệp vụ sẽ chạy nhanh.
- Database còn đủ CPU, I/O hoặc lock capacity.
- User/role còn quyền trên mọi bảng.
- Replication lag hoặc dữ liệu đã nhất quán.
- Transaction tiếp theo sẽ commit thành công.

Health check của service nên được thiết kế theo mục đích riêng và không tạo query nặng hoặc kiểm tra toàn bộ pool ở mỗi request.

## 3. HikariCP: các thuộc tính validation quan trọng

HikariCP là một JDBC connection pool phổ biến. Các tên cấu hình dưới đây là property của HikariCP; pool khác có thể dùng tên và semantics khác.

| Thuộc tính | Vai trò | Đơn vị/ghi chú |
|---|---|---|
| `validationTimeout` | Thời gian tối đa pool chờ validation | Millisecond; phải nhỏ hơn `connectionTimeout` |
| `connectionTestQuery` | Query kiểm tra cho driver không dùng JDBC4 validation phù hợp | SQL nhẹ, chỉ cấu hình khi cần |
| `connectionTimeout` | Thời gian borrower chờ lấy connection từ pool | Millisecond; không phải TCP connect timeout |
| `initializationFailTimeout` | Chính sách khởi tạo pool khi không tạo được connection ban đầu | Millisecond; semantics có dấu/giá trị đặc biệt theo phiên bản |

HikariCP thường kiểm tra connection khi cần trước khi cấp cho borrower và loại connection được xác định là không hợp lệ. Pool có tối ưu nội bộ để không thực hiện validation thừa trên connection vừa được sử dụng; không dựa vào một chu kỳ validation cố định cho mọi lần borrow.

### 3.1. `validationTimeout` phải phù hợp với acquire timeout

`validationTimeout` giới hạn thời gian kiểm tra connection; `connectionTimeout` giới hạn thời gian borrower chờ connection. Nếu validation có thể mất lâu hơn thời gian borrower sẵn sàng chờ, request sẽ hết deadline trước khi pool hoàn tất quá trình cấp connection.

HikariCP yêu cầu `validationTimeout` nhỏ hơn `connectionTimeout`. Chọn giá trị theo latency database/network thực tế và deadline request. Không đặt validation quá ngắn đến mức connection tốt bị đánh giá sai trong lúc database đang có tải hoặc mạng có jitter.

### 3.2. Validation failure và connection replacement

Khi validation cho thấy connection không hợp lệ, pool loại bỏ physical connection đó và cố gắng tạo connection thay thế theo capacity/configuration. Nếu database đang down, việc tạo connection mới cũng thất bại; pool không thể tạo ra capacity khi dependency chưa phục hồi.

Ứng dụng cần xử lý acquire timeout, connection creation failure và query exception riêng. Không retry vô hạn mỗi khi pool không có connection; dùng deadline, retry budget và circuit breaker/load shedding nếu phù hợp.

## 4. Idle timeout: loại bỏ connection idle dư thừa

### 4.1. Idle timeout áp dụng cho connection đang nằm trong pool

Idle timeout là thời gian một physical connection không được borrower sử dụng trước khi pool có thể đóng nó. Mục tiêu là giảm số socket/session không cần thiết khi tải giảm.

Idle timeout không áp dụng theo cách tương tự cho connection đang được borrower giữ. Nếu một query chạy lâu, pool không nên đóng connection chỉ vì borrower chưa gửi lệnh mới trong một khoảng thời gian; đó là vấn đề query/transaction timeout hoặc network failure, không phải idle eviction thông thường.

### 4.2. `minimumIdle` ảnh hưởng đến idle eviction

Trong HikariCP, `idleTimeout` chỉ có tác dụng thu nhỏ pool khi `minimumIdle` nhỏ hơn `maximumPoolSize`. Pool không chủ động giảm số idle connection xuống dưới `minimumIdle` chỉ vì chúng đã idle lâu.

Nếu `minimumIdle` không được đặt, HikariCP mặc định nó bằng `maximumPoolSize`, tạo pool có xu hướng giữ kích thước cố định. Trong cấu hình đó, idle timeout không làm pool co xuống dưới mức min bằng max.

Ví dụ:

```java
HikariConfig config = new HikariConfig();
config.setMaximumPoolSize(30);
config.setMinimumIdle(5);
config.setIdleTimeout(300_000); // 5 phút
```

Khi tải giảm, pool có thể đóng phần connection idle vượt quá 5 sau khi idle đủ lâu. Nó vẫn cố gắng giữ mức tối thiểu 5 connection idle theo khả năng tạo connection và trạng thái pool.

### 4.3. Idle eviction không xảy ra chính xác tại millisecond cấu hình

Pool cần housekeeping/scheduler để kiểm tra connection đủ điều kiện eviction. Do chu kỳ kiểm tra, tải scheduler và cách pool điều phối, connection có thể tồn tại lâu hơn một chút so với giá trị idle timeout. Không dùng idle timeout như deadline chính xác cho nghiệp vụ hoặc như bảo đảm rằng connection sẽ đóng đúng thời điểm.

### 4.4. Khi nào nên giảm minimumIdle?

Pool có `minimumIdle` thấp giúp giải phóng connection khi traffic giảm, giảm FD và session DB idle. Đổi lại, khi traffic tăng trở lại, pool phải tạo connection mới, gây thêm connect/authentication latency.

Pool giữ `minimumIdle` cao có thể giảm latency lúc burst nhưng tiêu thụ connection DB và FD ngay cả khi không có request. Chọn theo traffic pattern, database connection budget, thời gian tạo connection và yêu cầu latency.

## 5. Max lifetime: giới hạn tuổi physical connection

### 5.1. Max lifetime khác idle timeout

Max lifetime giới hạn tuổi tổng của physical connection kể từ khi pool tạo nó, bất kể connection có được sử dụng thường xuyên hay không. Mục tiêu là thay connection định kỳ trước khi database, proxy hoặc hạ tầng áp giới hạn tuổi riêng.

Ví dụ, một database proxy có thể giới hạn session tồn tại tối đa 60 phút. Nếu pool giữ connection vô thời hạn, một connection có thể bị proxy đóng đột ngột khi đang được sử dụng. Đặt max lifetime thấp hơn giới hạn của proxy giúp pool chủ động xoay vòng connection trước thời điểm đó.

### 5.2. Connection đang được sử dụng không bị cắt ngang chỉ vì hết max lifetime

Trong HikariCP, connection đang được borrower sử dụng không bị pool cưỡng bức đóng giữa operation chỉ vì đã tới max lifetime. Khi connection được trả về pool, pool có thể loại bỏ nó thay vì đưa lại vào nhóm idle.

Điều này tránh cắt ngang transaction/query đang chạy, nhưng cũng có nghĩa max lifetime không thay thế query timeout, transaction timeout hoặc deadline. Một borrower giữ connection quá lâu vẫn có thể giữ nó vượt max lifetime cho tới khi trả về.

### 5.3. Đặt max lifetime thấp hơn giới hạn hạ tầng

Nếu database/proxy/firewall có giới hạn connection age, nên đặt max lifetime ngắn hơn giới hạn đó một khoảng an toàn để pool chủ động thay trước khi peer đóng. Không đặt đúng bằng giới hạn hạ tầng vì clock drift, network delay, scheduling và cách tính tuổi ở hai phía có thể khác nhau.

Ví dụ, nếu hạ tầng đóng connection ở khoảng 60 phút, có thể cân nhắc max lifetime thấp hơn đáng kể, ví dụ 50–55 phút, rồi kiểm chứng với chính sách vận hành. Đây là ví dụ minh họa; phải dùng giá trị timeout thực tế của database/proxy.

Giới hạn này chỉ giúp pool chủ động retire connection đã idle/trả về. Nếu database hoặc proxy áp hard age limit và đóng cả connection đang được sử dụng, `maxLifetime` không thể bảo vệ một transaction chạy vượt giới hạn đó; cần giới hạn thời gian operation hoặc điều chỉnh chính sách hạ tầng.

HikariCP áp dụng một lượng attenuation/jitter nhỏ cho max lifetime để tránh tất cả connection được tạo cùng lúc bị retire đồng loạt. Nhờ vậy giảm nguy cơ connection storm khi pool được tạo theo burst hoặc rollout.

### 5.4. Max lifetime không phải cơ chế chống stale idle connection duy nhất

Một connection có thể bị proxy đóng vì idle timeout trước khi đạt max lifetime. Khi đó cần idle validation/keepalive phù hợp. Ngược lại, connection có hoạt động liên tục có thể không bao giờ chạm idle timeout nhưng vẫn cần được xoay vòng theo max lifetime.

## 6. Keepalive: kiểm tra connection idle trước khi hạ tầng đóng

### 6.1. HikariCP keepaliveTime

HikariCP có `keepaliveTime` để định kỳ kiểm tra connection đang idle trong pool. Khi đến thời điểm, pool tạm lấy connection idle, kiểm tra nó còn hợp lệ và trả lại pool. Connection đang được borrower sử dụng không được keepalive job chạm vào.

Keepalive hữu ích khi database, proxy, firewall hoặc NAT đóng connection sau một khoảng idle ngắn hơn thời gian pool dự định giữ connection. Nó giúp phát hiện/duy trì connection idle, nhưng không bảo đảm connection không thể bị đóng ngay sau lần kiểm tra.

### 6.2. Keepalive phải nhỏ hơn max lifetime

Trong HikariCP, `keepaliveTime` phải nhỏ hơn `maxLifetime`; keepalive không có ý nghĩa với connection sắp bị retire. HikariCP cũng áp dụng giới hạn tối thiểu cho giá trị keepalive theo phiên bản. Hãy kiểm tra tài liệu phiên bản đang dùng trước khi cấu hình.

Ví dụ minh họa:

```java
config.setMaxLifetime(1_800_000); // 30 phút
config.setKeepaliveTime(120_000); // 2 phút, nhỏ hơn maxLifetime
```

Keepalive tạo hoạt động định kỳ tới database. Nếu cấu hình quá dày, nhiều pool/replica có thể tạo ping traffic đáng kể. Hãy cân bằng giữa idle timeout của hạ tầng, số connection idle và chi phí kiểm tra.

### 6.3. Pool keepalive khác TCP keepalive

| Cơ chế | Tầng | Mục đích |
|---|---|---|
| HikariCP `keepaliveTime` | JDBC pool | Kiểm tra connection idle bằng cơ chế validation của pool |
| TCP `SO_KEEPALIVE` | TCP/OS | Gửi probe TCP để phát hiện một số peer/flow không còn phản hồi |
| Database idle timeout | Database | Đóng session không hoạt động theo chính sách DB |
| Proxy/NAT idle timeout | Network infrastructure | Xóa flow hoặc đóng connection idle |

TCP keepalive không đảm bảo database session còn hợp lệ ở tầng SQL. Pool keepalive không thay thế max lifetime và cũng không thay thế query timeout.

## 7. Phối hợp idle timeout, max lifetime và hạ tầng

Một cấu hình pool cần xem ít nhất ba giới hạn từ bên ngoài:

- Idle timeout của database/session.
- Idle timeout của proxy, firewall hoặc NAT.
- Max connection age/lifetime của database/proxy.

Ví dụ minh họa: proxy đóng flow sau 10 phút idle; database giới hạn session age ở 60 phút. Có thể chọn keepalive dưới 10 phút, max lifetime dưới 60 phút và idle timeout pool theo traffic/capacity. Tuy nhiên, keepalive phải phù hợp với cách proxy xác định idle; một số proxy chỉ tính traffic ở một tầng nhất định.

### 7.1. Ma trận lựa chọn

| Tình huống | Chính sách cần xem xét |
|---|---|
| Connection idle lâu bị proxy đóng | Pool keepalive hoặc idle timeout ngắn hơn proxy |
| Session có tuổi tối đa | Max lifetime ngắn hơn giới hạn DB/proxy |
| Traffic giảm mạnh, pool giữ quá nhiều socket | `minimumIdle` và `idleTimeout` |
| Connection hỏng khi được mượn lại | Validation và xử lý lỗi stale connection |
| Query đang chạy quá lâu | Query/transaction timeout, không phải idle eviction |
| Borrower chờ pool lâu | `connectionTimeout`, pool sizing và admission control |
| Database đang down | Fail-fast/backoff/circuit breaker; pool không thể tạo connection hợp lệ |

### 7.2. Đừng cấu hình mọi timeout cùng một giá trị

`idleTimeout`, `maxLifetime`, `keepaliveTime`, `validationTimeout` và `connectionTimeout` đo các khoảng thời gian khác nhau. Đặt tất cả bằng 30 phút hoặc 30 giây chỉ vì muốn “đồng nhất” sẽ tạo semantics sai.

Hãy ghi rõ nguồn timeout, đơn vị, tầng áp dụng và lý do chọn giá trị. Kiểm tra cả cấu hình ở DB, proxy, load balancer, firewall và driver.

## 8. Cấu hình HikariCP có kiểm soát

Ví dụ dưới đây minh họa một pool với giới hạn kết nối, validation, idle eviction và lifetime. Giá trị phải được thay bằng budget đo được của service và database:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(30);
config.setMinimumIdle(5);
config.setConnectionTimeout(2_000);
config.setValidationTimeout(1_000);
config.setIdleTimeout(300_000);
config.setMaxLifetime(1_800_000);
config.setKeepaliveTime(120_000);
config.setLeakDetectionThreshold(60_000);

HikariDataSource dataSource = new HikariDataSource(config);
```

Các điểm cần lưu ý:

- `maximumPoolSize` phải nằm trong database connection budget tính trên mọi replica và mọi DataSource.
- `minimumIdle` quyết định mức pool cố gắng giữ sẵn; idle timeout chỉ co pool khi min nhỏ hơn max.
- `connectionTimeout` là thời gian chờ lấy connection từ pool, không phải thời gian mở TCP connection tới database.
- `validationTimeout` phải nhỏ hơn `connectionTimeout`.
- `idleTimeout` quản lý connection idle dư thừa.
- `maxLifetime` xoay vòng physical connection theo tuổi.
- `keepaliveTime` chỉ tác động connection idle và phải nhỏ hơn max lifetime.
- `leakDetectionThreshold` ghi cảnh báo khi borrower giữ connection quá lâu; không tự thu hồi connection.

### 8.1. Chọn fixed-size hay elastic pool

HikariCP thường khuyến nghị fixed-size pool cho nhiều workload: không đặt `minimumIdle` thấp hơn `maximumPoolSize` nếu muốn pool giữ số connection ổn định. Điều này giảm biến động tạo/hủy connection khi tải thay đổi.

Elastic pool với `minimumIdle` thấp có thể giảm tài nguyên DB khi traffic thấp, nhưng khi burst sẽ cần tạo connection mới. Hãy cân nhắc latency tạo session, database capacity, traffic burst và yêu cầu scale-to-zero.

### 8.2. Không dùng leak detection như timeout

`leakDetectionThreshold` là ngưỡng chẩn đoán. Khi connection được mượn quá ngưỡng, HikariCP có thể ghi stack trace nơi connection được lấy. Nếu borrower vẫn đang chạy hợp lệ, cảnh báo có thể xuất hiện dù không có leak.

Leak detection không tự đóng connection và không thay thế query timeout. Dùng nó để tìm call site giữ connection quá lâu, sau đó sửa ownership/transaction/streaming.

## 9. Connection validation và trạng thái session

Validation kiểm tra connection còn giao tiếp được, nhưng không nên thay đổi trạng thái session. Validation query nên:

- Nhẹ và nhanh.
- Không có side effect.
- Không phụ thuộc bảng nghiệp vụ có thể bị lock.
- Không thay đổi transaction hoặc session variables.
- Được driver/pool hỗ trợ đúng cách.

Nếu một query validation tự nó bị block bởi lock hoặc database quá tải, pool có thể chậm cấp connection cho borrower. Đặt validation timeout phù hợp và ưu tiên JDBC4 `isValid()` khi driver hỗ trợ.

Một số driver/database có thể có session state như schema, role, timezone, isolation hoặc temporary table. Pool thường reset một số thuộc tính JDBC chuẩn nhưng không nhất thiết reset mọi session variable tùy biến. Ứng dụng không nên để borrower thay đổi session state mà không khôi phục trước khi trả connection; nếu cần, cấu hình init/reset hook theo pool hoặc tạo connection mới khi state không thể reset an toàn.

## 10. Khi connection bị stale hoặc database failover

Ngay cả khi pool validation và keepalive đúng, connection vẫn có thể hỏng giữa lúc được cấp và lúc execute. Các nguyên nhân:

- Database restart/failover.
- Proxy reset connection.
- Network partition hoặc TCP reset.
- Session bị kill do DBA/DB policy.
- Database hết capacity hoặc đóng session.

Khi gặp lỗi, ứng dụng cần:

1. Đóng `ResultSet` và `Statement`.
2. Rollback transaction nếu còn có thể và phù hợp.
3. Đóng logical connection để pool biết connection không còn được borrower giữ.
4. Để pool loại bỏ physical connection hỏng theo driver/pool contract.
5. Chỉ retry khi operation an toàn hoặc có idempotency key và còn deadline.

Không retry mù một transaction đã gửi commit nhưng response bị mất; database có thể đã commit thành công. Cần xác định trạng thái nghiệp vụ bằng idempotency key hoặc query reconciliation.

## 11. Quan sát pool và đánh giá chính sách

### 11.1. Metric cần theo dõi

| Metric | Câu hỏi cần trả lời |
|---|---|
| Active/leased connections | Bao nhiêu connection đang được borrower giữ? |
| Idle connections | Pool đang giữ bao nhiêu physical connection rảnh? |
| Total connections | Pool đang có bao nhiêu connection vật lý? |
| Pending threads/acquire | Bao nhiêu request đang chờ pool? |
| Acquire latency/timeout | Borrower chờ bao lâu và có hết timeout không? |
| Connection creation time/failure | Tạo connection mới có chậm hoặc thất bại không? |
| Validation failure | Bao nhiêu connection bị loại do không hợp lệ? |
| Keepalive failure | Connection idle nào bị phát hiện hỏng? |
| Idle eviction count | Pool có thu nhỏ đúng khi tải giảm không? |
| Max lifetime retirement | Connection được xoay vòng có đều không? |
| Connection usage duration | Operation nào giữ connection lâu? |
| Leak detection warning | Có borrower giữ connection quá ngưỡng không? |

Tên metric cụ thể tùy pool/metrics integration. Gắn metric với tên pool/database ổn định; tránh label bằng connection ID hoặc SQL text vì cardinality và dữ liệu nhạy cảm.

### 11.2. Diễn giải một số dấu hiệu

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Validation failure tăng | DB/proxy đóng idle session, network chập chờn | DB idle policy, proxy timeout, keepalive, network |
| Connection creation chậm | DB overload, DNS/TCP/TLS/auth chậm | Connect phase metrics và DB capacity |
| Idle count luôn bằng minimumIdle | Pool elastic đang co về mức tối thiểu | Traffic pattern và latency khi tạo connection |
| Idle count gần maximum suốt thời gian | Pool fixed-size hoặc tải thấp nhưng giữ sẵn connection | Minimum idle, idle timeout semantics |
| Active chạm max và pending tăng | Query chậm, transaction dài, leak hoặc pool quá nhỏ | Usage duration, query latency, lock wait |
| Keepalive failure tăng | Connection idle bị infra đóng trước khi pool ping | So sánh keepalive với proxy/DB idle timeout |
| Max lifetime retire đồng loạt | Cấu hình hoặc khởi tạo connection đồng loạt | Lifetime attenuation, rollout/startup pattern |
| Leak warning nhưng pool vẫn ổn | Query/streaming hợp lệ dài hơn threshold | Stack trace borrow và thời gian giữ thực tế |

### 11.3. Kiểm tra sau rollout

Sau khi thay đổi pool policy, theo dõi ít nhất một chu kỳ traffic thấp và một chu kỳ peak. Xác nhận:

- Validation failure không tăng bất thường.
- Connection create/close rate không tạo churn.
- Active/idle/pending ổn định.
- Pool acquire p95/p99 nằm trong budget.
- DB sessions không vượt quota.
- FD và memory của process có headroom.
- Không có transaction bị ngắt do cấu hình lifetime sai.

## 12. Kiểm thử validation và lifecycle

Các tình huống nên thử trong môi trường test/staging:

1. Database đóng một idle session trước khi pool cấp lại.
2. Proxy idle timeout ngắn hơn pool idle policy.
3. Database restart hoặc failover khi pool đang hoạt động.
4. Connection đang leased vượt max lifetime rồi mới được trả.
5. Traffic giảm dưới minimumIdle trong thời gian dài.
6. Traffic burst sau giai đoạn pool đã co xuống minimumIdle.
7. Validation query chậm hoặc driver `isValid()` timeout.
8. Database down khi pool cần tạo connection thay thế.
9. Query đang chạy khi shutdown pool.
10. Borrower giữ connection lâu hơn leak detection threshold.
11. Nhiều replica cùng khởi động để quan sát connection creation burst.
12. Connection lỗi ngay sau validation nhưng trước khi query hoàn tất.

Kiểm tra pool đóng/loại connection đúng lúc, borrower nhận lỗi có thể xử lý, không có connection leak, DB không bị connection storm và service phục hồi theo retry budget.

## 13. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cấu hình `connectionTestQuery` dù driver hỗ trợ JDBC4 | Tạo query round-trip thừa | Dùng `isValid()` qua pool nếu driver hỗ trợ |
| Validation timeout lớn hơn acquire timeout | Borrower hết deadline trước khi validation xong | Validation timeout nhỏ hơn connection timeout |
| Chỉ bật validation, không đặt max lifetime | Connection vẫn có thể bị hạ tầng đóng theo tuổi | Xoay vòng theo giới hạn DB/proxy |
| Chỉ đặt idle timeout | Connection đang hoạt động có thể vượt max age | Cấu hình max lifetime riêng |
| Đặt minimumIdle bằng max và mong pool tự co | Idle timeout không giảm pool dưới min | Chọn fixed-size có chủ đích hoặc min thấp hơn max |
| Đặt keepalive cho connection đang leased | Hiểu sai phạm vi keepalive | Keepalive của HikariCP chỉ áp dụng connection idle |
| Keepalive lớn hơn max lifetime | Cấu hình vô nghĩa/không hợp lệ | Keepalive nhỏ hơn max lifetime |
| Max lifetime bằng đúng giới hạn proxy | Connection có thể bị peer đóng trước pool | Đặt thấp hơn với safety margin |
| Nghĩ max lifetime cắt connection đang chạy | Kỳ vọng sai về transaction/query | Connection in-use được retire khi trả về; dùng query timeout riêng |
| Nghĩ leak detection tự đóng connection | Leak vẫn giữ slot pool | Dùng cảnh báo để sửa borrower ownership |
| Pool quá lớn để tránh pending | Database bị quá tải và contention | Sizing theo DB budget/throughput/hold time |
| Không theo dõi validation/eviction metrics | Stale connection hoặc churn khó phát hiện | Metrics theo pool và database |

## 14. Checklist thiết kế pool policy

Trước khi đưa pool vào production, hãy xác nhận:

1. Driver có hỗ trợ JDBC4 `Connection.isValid()` đúng cách không?
2. Có cần `connectionTestQuery` hay để pool dùng JDBC4 validation?
3. `validationTimeout` có nhỏ hơn `connectionTimeout` không?
4. `minimumIdle` và `maximumPoolSize` có được chọn có chủ đích không?
5. Idle timeout có đúng kỳ vọng khi `minimumIdle < maximumPoolSize` không?
6. Max lifetime có thấp hơn giới hạn tuổi connection của DB/proxy không?
7. Keepalive có nhỏ hơn max lifetime và phù hợp idle timeout hạ tầng không?
8. Có phân biệt pool keepalive với TCP keepalive không?
9. Có hiểu connection in-use không bị max lifetime cưỡng bức đóng giữa operation không?
10. Acquire/query/network/transaction timeout có được cấu hình riêng không?
11. Leak detection threshold có phù hợp và được xem là cảnh báo, không phải auto-reclaim không?
12. Tổng pool size của mọi replica/DataSource có nằm trong database connection budget không?
13. Có metric active/idle/pending, validation, keepalive, creation, eviction và usage duration không?
14. Đã test DB restart, proxy idle close, pool shrink/grow, max lifetime và shutdown chưa?

## Kết luận

Validation kiểm tra connection còn dùng được; idle timeout thu nhỏ số connection đang nằm rảnh trong pool; max lifetime xoay vòng physical connection theo tuổi; keepalive kiểm tra connection idle trước khi hạ tầng đóng nó. Trong HikariCP, `minimumIdle` quyết định pool có thể co xuống mức nào, `keepaliveTime` chỉ tác động connection idle, và connection đang được borrower giữ sẽ được retire khi trả về thay vì bị cắt ngang chỉ vì hết max lifetime.

Hãy phối hợp validation, idle timeout, max lifetime và keepalive với chính sách database/proxy; đặt acquire, query và transaction timeout riêng; sizing pool theo DB budget trên số replica tối đa; và theo dõi validation failure, connection churn, active/idle/pending cùng usage duration. Các chính sách này giúp pool loại connection stale, giải phóng socket idle dư thừa và xoay vòng session có kiểm soát mà không làm gián đoạn operation đang chạy.
