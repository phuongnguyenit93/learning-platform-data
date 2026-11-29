# Kích thước pool, thời gian chờ và kiểm tra kết nối

Trong một ứng dụng web Java chạy trên Apache Tomcat, `DataSource` được công bố qua JNDI thường là điểm truy cập tới **connection pool** của cơ sở dữ liệu. Pool giữ và tái sử dụng các JDBC connection đã mở thay vì tạo một kết nối vật lý mới cho mỗi HTTP request. Khi được cấu hình hợp lý, nó giảm chi phí kết nối và giới hạn số connection mà ứng dụng có thể chiếm của database. Khi bị cấu hình sai, pool có thể trở thành nguyên nhân gây timeout hàng loạt, request chờ vô hạn, database bị quá tải hoặc ứng dụng trả lỗi sau khi giữ connection đã chết.

Ba câu hỏi quan trọng nhất khi vận hành một JNDI `DataSource` là: **pool cho phép bao nhiêu connection**, **request đợi bao lâu để mượn được connection**, và **làm thế nào xác định một connection còn dùng được trước khi giao cho ứng dụng**. Các câu trả lời phụ thuộc cả vào Tomcat, thư viện pool thực tế, JDBC driver, database, số node và thời gian ứng dụng giữ connection.

Bài học này tập trung vào sizing, acquisition timeout, validation và chẩn đoán ở production. Nó phân biệt **Tomcat JDBC Pool** với **Tomcat DBCP 2** để tránh dùng nhầm tên thuộc tính, đồng thời giải thích vì sao thay đổi `maxTotal`/`maxActive` không thể tự sửa truy vấn SQL chậm hoặc rò rỉ connection.

## 1. Mô hình JNDI DataSource và vòng đời một connection

Giả sử ứng dụng `orders.war` chạy trong Context `/orders`. Servlet/service lấy `javax.sql.DataSource` qua JNDI, sau đó gọi `getConnection()` để truy vấn database:

```mermaid
flowchart TD
    R[HTTP request trên Tomcat worker] --> A[Service / DAO]
    A --> J[JNDI java:comp/env/jdbc/OrdersDB]
    J --> P[DataSource / JDBC connection pool]
    P --> W{Có connection rảnh và hợp lệ?}
    W -->|Có| B[Borrow connection]
    W -->|Không, còn capacity| C[Tạo physical DB connection]
    W -->|Không, pool đã đạt giới hạn| Q[Chờ tối đa acquisition timeout]
    B --> SQL[SQL / transaction]
    C --> SQL
    Q -->|Connection được trả| SQL
    Q -->|Hết thời gian chờ| E[Exception: không mượn được connection]
    SQL --> RET[close() trả connection về pool]
    RET --> P
```

Một connection trong pool có ít nhất ba trạng thái cần quan sát:

- **Active/borrowed:** đang được ứng dụng giữ để chạy transaction hoặc thao tác JDBC; thường chưa thể cho request khác mượn.
- **Idle/available:** đang nằm trong pool và có thể được mượn lại sau những kiểm tra cần thiết.
- **Creating/validating/waiting:** pool đang thiết lập connection mới, xác minh một connection hoặc có thread phải chờ do không có connection khả dụng.

Trong JDBC code dùng pool, `connection.close()` thường **trả logical connection về pool**, không nhất thiết đóng ngay socket TCP tới database. Chính vì vậy, bỏ quên `close()` là lỗi nghiêm trọng: một connection bị giữ mãi vẫn có thể được tính là active, khiến những request khác phải chờ hoặc timeout.

`HttpSession` của người dùng không phải JDBC connection pool. Không lưu `Connection`/`Statement`/`ResultSet` trong session, static field hay Servlet instance để tái sử dụng giữa request. Hãy mượn gần nơi sử dụng, hoàn tất transaction và trả sớm nhất có thể.

## 2. Xác định loại connection pool trước khi chỉnh tham số

Tomcat hỗ trợ cấu hình resource JNDI và có thể sử dụng nhiều triển khai `DataSource`. Hai loại thường gặp là **Apache Commons DBCP 2 do Tomcat đóng gói** và **Tomcat JDBC Pool**. Chúng đều cung cấp `javax.sql.DataSource` cho ứng dụng nhưng tên cấu hình không hoàn toàn giống nhau.

| Khái niệm | DBCP 2 trong Tomcat | Tomcat JDBC Pool |
|---|---|---|
| Factory thường dùng | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| Giới hạn tổng connection | `maxTotal` | `maxActive` |
| Số connection idle tối đa | `maxIdle` | `maxIdle` |
| Số connection idle tối thiểu mong muốn | `minIdle` | `minIdle` |
| Thời gian chờ mượn connection | `maxWaitMillis` | `maxWait` |
| Kiểm tra khi mượn | `testOnBorrow` | `testOnBorrow` |
| Kiểm tra ở background | `testWhileIdle` cùng chu kỳ eviction | `testWhileIdle` cùng chu kỳ pool cleaner |
| Hạn chế tần suất validation | Cơ chế của DBCP 2; xem thuộc tính đúng phiên bản | Thường dùng `validationInterval` |

**Không áp dụng `maxActive` vào DBCP 2 rồi mặc định rằng pool tăng giới hạn**, cũng không áp dụng `maxTotal` vào Tomcat JDBC Pool với cùng giả định. Tên thuộc tính không được hỗ trợ có thể bị bỏ qua, cảnh báo hoặc xử lý khác theo factory/phiên bản. Xác định `factory` thực tế của `<Resource>`, thư viện pool có mặt trong classpath và phiên bản Tomcat trước khi sửa.

`javax.sql.DataSource` là API của **Java SE**; tên này vẫn là `javax.sql.DataSource` trên Tomcat dùng Jakarta Servlet (`jakarta.servlet.*`). Không đổi `type` thành `jakarta.sql.DataSource`.

### 2.1. Pool còn có thể do framework sở hữu

Không phải tất cả ứng dụng chạy trên Tomcat đều dùng pool JNDI. Một ứng dụng Spring Boot có thể tự tạo HikariCP trong process và chỉ dùng Tomcat làm Servlet container. Khi đó `maximumPoolSize`/`connectionTimeout` là thuộc tính Hikari, không phải `maxTotal` của DBCP 2 hoặc `maxActive` của Tomcat JDBC Pool. Trước khi tối ưu, xác nhận **ai tạo DataSource** và service thực tế lấy DataSource nào.

## 3. Cấu hình ví dụ với Tomcat DBCP 2

Ví dụ `Context` khai báo resource JNDI dành cho database PostgreSQL. Cấu hình có thể được đặt trong context descriptor được quản lý cho ứng dụng, chẳng hạn descriptor riêng trong `$CATALINA_BASE/conf/Catalina/localhost/` hoặc một cơ chế triển khai Context tương ứng. Nơi đặt chính xác phụ thuộc cách deploy và chính sách của instance.

```xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${db.user}"
              password="${db.password}"

              initialSize="5"
              maxTotal="32"
              minIdle="5"
              maxIdle="12"
              maxWaitMillis="2500"

              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationQueryTimeout="3"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000"
              minEvictableIdleTimeMillis="600000" />
</Context>
```

Các con số trong ví dụ **chỉ để giải thích**, không phải cấu hình tối ưu chung. `initialSize=5` yêu cầu tạo số connection ban đầu theo cơ chế pool; `maxTotal=32` giới hạn số connection được quản lý đồng thời; `minIdle=5` và `maxIdle=12` điều chỉnh số connection dự phòng; `maxWaitMillis=2500` giới hạn thời gian mượn khi pool không có connection ngay. `testOnBorrow` và `testWhileIdle` liên quan tới xác minh kết nối.

`${db.user}` và `${db.password}` là **placeholder**: phải có cơ chế property replacement và nguồn secret phù hợp được cấu hình cho Tomcat của hệ thống. Chúng **không tự động** đọc biến môi trường hay secret manager chỉ bằng việc xuất hiện trong XML. Không commit thông tin tài khoản production vào WAR, `server.xml`, Git hoặc log. URL, thông tin đăng nhập và thuộc tính JDBC driver cần phù hợp database thật.

JDBC driver `org.postgresql.Driver` cần khả kiến với classloader tạo pool. Khi resource do Tomcat container quản lý, cách triển khai phổ biến là đặt JDBC driver phù hợp trong `$CATALINA_BASE/lib` hoặc `$CATALINA_HOME/lib` theo thiết kế Common classloader của instance. Không giả định JAR chỉ nằm trong `WEB-INF/lib` của WAR luôn đủ để một factory ở Common loader tìm được driver.

### 3.1. Resource reference trong `web.xml`

Ứng dụng có thể khai báo dependency JNDI:

```xml
<resource-ref>
    <description>Orders database pool</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Resource được lookup theo tên `java:comp/env/jdbc/OrdersDB` trong phạm vi của web application. Tên này không giống một global JNDI name không có `java:comp/env/`. Nếu dùng `GlobalNamingResources` và `ResourceLink`, cần bảo đảm resource link mapping và quyền truy cập Context được cấu hình có chủ đích.

### 3.2. Sử dụng DataSource đúng vòng đời

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository() throws NamingException {
        this.dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
    }

    public long countOrders() throws SQLException {
        final String sql = "SELECT COUNT(*) FROM orders";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setQueryTimeout(5); // Giây; hiệu lực phụ thuộc driver.
            try (ResultSet rs = statement.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    }
}
```

`DataSource` được lấy một lần theo lifecycle thích hợp và dùng lại; **Connection được mượn theo operation**. `try-with-resources` trả resource ngay cả khi truy vấn ném exception. Không giữ connection trong suốt quá trình gọi REST service hoặc xử lý file nếu không cần database ở những bước đó. `setQueryTimeout()` là timeout của `Statement`, **không thay thế acquisition timeout** khi gọi `getConnection()`.

Với transaction thủ công (`setAutoCommit(false)`), phải `commit()` hoặc `rollback()` có chủ đích và đảm bảo connection được trả trong `finally`/`try-with-resources`. Không giả định pool sẽ sửa mọi lỗi transaction hoặc tác dụng phụ của SQL chưa commit khi lập trình viên bỏ quên kết thúc giao dịch.

## 4. Kích thước pool: giới hạn concurrency tới database

Một pool lớn **không mặc nhiên tăng throughput**. Nó cho phép nhiều query/transaction đồng thời hơn, nhưng database có giới hạn CPU, memory, I/O và số backend connection. Khi quá nhiều query cạnh tranh lock hoặc disk, tăng pool có thể làm p95/p99 tệ hơn.

### 4.1. Các tham số quan trọng

| Tham số | Ý nghĩa | Hiểu nhầm thường gặp |
|---|---|---|
| `initialSize` | Số connection cố tạo khi pool khởi tạo theo cơ chế factory | Không phải số worker Tomcat tối đa |
| `maxTotal` (DBCP 2) / `maxActive` (JDBC Pool) | Giới hạn connection mà pool quản lý/cho mượn tại một thời điểm | Không phải request per second, cũng không phải giới hạn của cả cluster |
| `minIdle` | Số idle connection pool cố gắng duy trì theo chính sách và chu kỳ | Không phải cam kết ngay lập tức luôn có sẵn đúng số đó |
| `maxIdle` | Ngưỡng idle connection có thể được giữ để tái sử dụng | Không giới hạn active connection; active có thể cao hơn maxIdle |
| `maxWaitMillis` / `maxWait` | Thời gian chờ khi không mượn được connection ngay | Không phải SQL execution timeout |
| `numTestsPerEvictionRun` (DBCP 2) | Số đối tượng idle được xét mỗi lần chạy eviction/validation | Không phải số query ứng dụng được kiểm tra |

Với pool có `maxTotal=32`, 32 request đang giữ connection có thể khiến request thứ 33 phải đợi dù Tomcat còn nhiều worker thread rảnh. Nếu `maxWaitMillis=2500`, request đó có thể thất bại sau khoảng thời gian chờ được cấu hình khi không có connection được trả. Thời gian thực tế còn phụ thuộc scheduling và thư viện; không coi timeout là cam kết chính xác đến mili giây.

### 4.2. Dùng Little's Law để ước lượng, không để thay load test

Ở trạng thái tương đối ổn định, một phép ước lượng hữu ích:

\[
L \approx \lambda \times W
\]

Trong đó:

- `L` là số operation đang đồng thời **giữ database connection** trung bình.
- `λ` là số operation/giây thực sự cần connection.
- `W` là số giây connection được giữ trung bình, gồm thời gian SQL, transaction và logic ứng dụng còn giữ connection.

Ví dụ hệ thống xử lý **240 operation cần DB/giây**, thời gian giữ connection trung bình **80 ms = 0,08 giây**:

\[
L \approx 240 \times 0{,}08 = 19{,}2
\]

Giá trị khoảng 20 chỉ là **concurrency trung bình**; không có nghĩa cấu hình pool đúng là 20. Với burst, độ biến thiên lớn, lock contention và tail latency, cần có headroom và kiểm thử tải. Một giá trị thử nghiệm như 32 có thể hợp lý trong mô hình giả định này, nhưng chỉ nếu database chịu được và ngân sách toàn cụm cho phép. Ngược lại, nếu 80 ms thực ra là 800 ms vì giao dịch giữ connection quá lâu, concurrency tăng gấp 10; sửa SQL/lifecycle có thể quan trọng hơn tăng pool.

### 4.3. Ngân sách connection trên nhiều node

Giới hạn pool thường áp dụng **theo mỗi DataSource trên mỗi JVM/instance**, không tự phối hợp giữa các backend:

```text
4 Tomcat instances x maxTotal=32 = tối đa 128 pooled connections
```

Nếu mỗi instance có **hai DataSource** trỏ cùng database, tổng ngân sách có thể còn lớn hơn. Database thường dành connection cho quản trị, batch jobs, migration, monitoring và dịch vụ khác. Quy tắc dự trù:

\[
\sum_{node, pool} maxPoolSize \; + \; connection_{otherServices}
\; \le \; DBConnectionBudget
\]

Đây là quy tắc **cấp ngân sách bảo thủ**; không phải mọi pool đồng thời đạt max mọi lúc, nhưng nếu để tổng giới hạn vượt xa database capacity, một đợt burst hoặc reconnect storm có thể làm database từ chối connection mới. Khi cần nhiều service hoặc scale pod tự động, tính cả **số replica tối đa dự kiến**, không chỉ số node đang chạy tại thời điểm đo.

### 4.4. Pool size và Tomcat worker thread không phải một

`maxThreads` (hoặc Executor của Connector) giới hạn mức xử lý theo worker, trong khi `maxTotal` giới hạn mức sử dụng JDBC connection của một pool. Một request có thể dành phần lớn thời gian cho logic không cần DB, và một request có thể gọi DB nhiều lần. Tăng worker threads nhưng pool giữ nguyên có thể khiến nhiều request hơn bị chặn tại `getConnection()`.

```mermaid
flowchart LR
    U[HTTP requests] --> T[Tomcat workers / async tasks]
    T --> Q[Queue chờ DB pool]
    Q --> P[DB connections: giới hạn maxTotal]
    P --> DB[(Database: CPU / locks / I/O / max_connections)]
```

Nếu database đã quá tải, tăng pool và tăng worker đồng thời thường làm backlog lan rộng. Điều cần tối ưu có thể là query, index, transaction scope, batch, caching, admission control hoặc giới hạn concurrency của endpoint đắt tiền.

## 5. Phân biệt các loại timeout

Trong production, một request có thể thất bại vì nhiều đồng hồ độc lập. Mỗi đồng hồ nằm ở **một tầng** và giải quyết một vấn đề riêng:

| Timeout | Bắt đầu khi nào? | Ví dụ cấu hình | Khi xảy ra |
|---|---|---|---|
| **Pool acquisition timeout** | Chờ `DataSource.getConnection()` có connection khả dụng | DBCP 2 `maxWaitMillis`, JDBC Pool `maxWait` | Báo lỗi mượn connection từ pool |
| **Driver connect timeout** | Mở kết nối TCP/TLS mới tới database | Tham số JDBC driver, ví dụ `connectTimeout` của PostgreSQL | Không tạo được physical connection đúng hạn |
| **Connection validation timeout** | Thử xác minh một connection còn dùng được | `validationQueryTimeout` hoặc cơ chế driver tương ứng | Connection có thể bị coi là invalid |
| **SQL statement timeout** | Chạy một statement | `Statement.setQueryTimeout`, transaction/DB settings | Statement bị cancel hoặc trả lỗi theo driver/DB |
| **Socket read/network timeout** | Đọc dữ liệu từ DB qua mạng | Tham số JDBC driver, ví dụ PostgreSQL `socketTimeout` | Đọc bị timeout, connection có thể không còn dùng được |
| **Transaction timeout** | Một transaction đã bắt đầu | Framework transaction manager hoặc DB timeout | Có thể rollback/cancel theo semantics cụ thể |
| **HTTP/Servlet/proxy timeout** | HTTP request hoặc kết nối ở proxy/container | LB/proxy/read/async timeout | Client nhận 5xx hoặc mất request dù DB vẫn đang xử lý |

Thời gian của các tham số có thể dùng **milliseconds** hoặc **seconds** tùy property. DBCP 2 `maxWaitMillis="2500"` là 2,5 giây; `validationQueryTimeout="3"` thường tính theo giây; `Statement.setQueryTimeout(5)` theo JDBC là giây. Hãy ghi đơn vị trong runbook, không chuyển đổi bằng phỏng đoán.

### 5.1. Ví dụ ba request gặp ba loại lỗi khác nhau

1. Request A đợi `getConnection()` hết 2,5 giây vì 32 connection đều đang active → pool báo không mượn được connection, dù DB server vẫn reachable.
2. Request B mượn được connection trong 2 ms nhưng một query giữ lock lâu 20 giây → lỗi SQL timeout hoặc request HTTP timeout, không phải pool quá nhỏ theo nghĩa trực tiếp.
3. Request C cần tạo physical connection mới khi database mất mạng → kết nối TCP bị timeout theo driver; thời gian tạo connection không thể được hiểu hoàn toàn từ một tham số pool wait.

Khi xem logs, phân biệt thông báo chờ pool, tạo connection mới, validation failure và statement timeout. Không tự động thay cùng một tham số cho cả ba.

### 5.2. Thiết kế ngân sách thời gian cho request

Giả sử API có deadline tổng là 10 giây. Có thể thiết kế mục tiêu (chỉ minh họa):

```text
Client / LB deadline           10 s
  Pool acquisition budget      2 s
  SQL/transaction budget       5 s
  Business response / buffer  ~3 s
```

Các timeout không cộng cơ học trong mọi trạng thái vì còn nhiều thao tác song song hoặc nested operations, nhưng việc có ngân sách rõ giúp tránh tình huống **proxy đã timeout, còn backend tiếp tục giữ connection và chạy SQL không cần thiết**. Với request bị hủy, ứng dụng cần cancellation/cleanup và trả connection đúng cách. Không giả định HTTP disconnect tự động cancel statement ở database.

### 5.3. Tránh chờ vô hạn

Một số pool cho phép cấu hình chờ vô hạn khi hết connection. Đây có thể là hành vi khó chẩn đoán trong production: hàng trăm worker đồng loạt đứng tại `getConnection()`, request hết hạn bên proxy nhưng backlog vẫn còn. Đặt acquisition timeout hữu hạn, phù hợp SLA và khả năng retry, giúp hệ thống fail nhanh có kiểm soát thay vì tích lũy hàng đợi vô hạn.

Không đặt timeout quá thấp đến mức các spike tải bình thường đều trở thành lỗi. Hãy đo **thời gian chờ mượn connection** và tỷ lệ timeout tại tải thực tế trước khi quyết định ngưỡng.

## 6. Kiểm tra kết nối: vì sao connection idle có thể bị chết?

Một connection từng được tạo thành công vẫn có thể hỏng sau một khoảng thời gian:

- Database restart hoặc failover sang primary khác.
- Firewall/NAT/Load Balancer phía DB đóng TCP connection idle.
- Network reset, socket timeout, đổi tuyến hoặc TLS session không còn hợp lệ.
- Database chủ động ngắt session vì policy, idle transaction timeout hoặc giới hạn tài nguyên.
- Driver/pool giữ tham chiếu đến một connection đã lỗi từ lần sử dụng trước.

Nếu pool đưa một connection chết cho ứng dụng mà không kiểm tra hoặc không xử lý đúng, request có thể nhận `SQLException` ngay ở lệnh đầu tiên. Cơ chế **validation** giảm xác suất cấp connection chết, nhưng không thể bảo đảm connection vẫn sống trong suốt transaction: mạng có thể lỗi **sau khi** validation vừa thành công.

### 6.1. Ba thời điểm validation

| Phương án | Thời điểm | Ưu điểm | Chi phí/giới hạn |
|---|---|---|---|
| `testOnCreate` (nếu pool hỗ trợ) | Khi tạo physical connection | Phát hiện connection mới không dùng được | Không phát hiện connection chết sau khi idle |
| `testOnBorrow` | Khi application mượn connection | Giảm rủi ro giao connection đã stale | Tăng thời gian mượn, có thể thêm round-trip tới DB |
| `testOnReturn` | Khi trả connection | Có thể phát hiện lỗi trước khi giữ idle | Thêm chi phí trả; không bảo vệ khỏi connection chết khi idle sau đó |
| `testWhileIdle` | Background maintenance/eviction | Phát hiện bớt idle connections đã chết | Phụ thuộc chu kỳ, không thay cho xử lý lỗi ở runtime |

Không nên bật mọi chế độ ở tần suất cao rồi cho rằng validation càng nhiều càng tốt. Tần suất lớn có thể tạo thêm truy vấn/round-trip lên database và làm tăng latency request. Tùy rủi ro connection bị đóng bởi network, lưu lượng và đặc tính driver, có thể dùng `testOnBorrow` với cơ chế giảm tần suất hợp lệ hoặc kết hợp `testWhileIdle` và timeout phù hợp.

### 6.2. `validationQuery` và JDBC `isValid()`

Với database hỗ trợ, một query nhẹ như:

```sql
SELECT 1
```

có thể dùng làm `validationQuery`. Query phải tương thích DB và không gây side effect. Một số driver hỗ trợ `Connection.isValid(timeoutSeconds)`; cách pool dùng validation query hay `isValid()` tùy implementation và cấu hình. Không giả định validation luôn chạy `SELECT 1` nếu không cấu hình query, cũng không giả định JDBC `isValid()` không có network cost.

`validationQueryTimeout` hoặc validation timeout tương ứng cần đủ ngắn để phát hiện DB/network hỏng, nhưng phải xét hành vi driver và môi trường. Một query validation thành công không chứng minh rằng các bảng nghiệp vụ, quyền truy cập dữ liệu hoặc tất cả dependency downstream đều hoạt động.

### 6.3. Background eviction và idle connection

`timeBetweenEvictionRunsMillis` cấu hình chu kỳ tác vụ kiểm tra/thu hồi idle connection trong các pool hỗ trợ. `minEvictableIdleTimeMillis` giới hạn thời gian idle trước khi một connection đủ điều kiện bị loại theo chính sách. `minIdle` có thể khiến pool giữ/tạo lại số connection dự phòng. Các cơ chế này tương tác với nhau và với database idle timeout.

Ví dụ: firewall đóng kết nối idle sau 15 phút nhưng pool giữ nhiều connection không hoạt động trong 30 phút và không validation khi mượn; request đầu tiên sau giờ nghỉ có thể gặp lỗi. Hướng sửa có thể là bật validation phù hợp, chỉnh idle eviction/lifetime hoặc điều chỉnh keepalive theo chính sách, **không** đơn giản tăng `maxTotal`.

### 6.4. `validationInterval` của Tomcat JDBC Pool

Tomcat JDBC Pool có thuộc tính `validationInterval` thường được sử dụng để tránh chạy validation quá dày cho những connection vừa được kiểm tra gần đây. Đây là một khác biệt quan trọng với cách đặt property của DBCP 2; không mang tên này sang DBCP 2 mà chưa xác minh factory hỗ trợ.

Việc giảm tần suất validation là đánh đổi giữa **độ mới của bằng chứng connection còn sống** và chi phí kiểm tra. Một connection có thể chết ngay trong khoảng thời gian bỏ qua validation, vì thế code JDBC vẫn phải xử lý lỗi truy cập dữ liệu và transaction rollback.

## 7. Ví dụ tương đương với Tomcat JDBC Pool

Nếu chọn Tomcat JDBC Pool thay cho DBCP 2, dùng factory và tên thuộc tính phù hợp:

```xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${db.user}"
              password="${db.password}"

              initialSize="5"
              maxActive="32"
              minIdle="5"
              maxIdle="12"
              maxWait="2500"

              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationQueryTimeout="3"
              validationInterval="30000"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000" />
</Context>
```

Để sử dụng factory này, thư viện **Tomcat JDBC Pool** phải có mặt đúng nơi classloader của container có thể tải được và version phải tương thích với nhánh Tomcat. Không giả định nó có sẵn trong mọi gói Tomcat hoặc chuyển factory bằng cách chỉ thay một dòng nếu môi trường chưa cung cấp JAR phù hợp.

Giữ cùng kích thước minh họa giữa hai ví dụ giúp thấy rõ **`maxTotal` ↔ `maxActive`** và **`maxWaitMillis` ↔ `maxWait`**. Nhưng **không** suy ra mọi property khác có semantics hoàn toàn đồng nhất; cần đối chiếu tài liệu thực tế của pool và runtime. `validationInterval="30000"` trong ví dụ là 30 giây theo semantics của Tomcat JDBC Pool, không phải timeout của SQL query.

## 8. Rò rỉ connection và giao dịch giữ connection quá lâu

Triệu chứng “pool hết connection” có ít nhất bốn nguyên nhân khác nhau:

1. **Leak:** code không `close()` connection trong mọi nhánh thành công/lỗi.
2. **Hold-time quá dài:** connection được mượn trước khi gọi API ngoài, chờ file upload hoặc logic lâu; transaction tồn tại xuyên nhiều bước không cần DB.
3. **Database chậm/lock:** query giữ connection lâu vì index kém, deadlock, lock wait hoặc resource contention.
4. **Demand vượt capacity:** pool/DB thực sự không đủ cho concurrency ở mức tải hiện tại.

### 8.1. Một ví dụ dễ làm pool cạn

```java
Connection connection = dataSource.getConnection();
// Chạy SQL ngắn, nhưng vẫn giữ connection trong khi gọi service ngoài.
callRemotePaymentService();
connection.close();
```

Ngay cả nếu `close()` cuối cùng được gọi, request vẫn giữ connection suốt thời gian remote service chạy. Nếu HTTP call mất 5 giây và có nhiều request đồng thời, số active connection tăng mạnh không tương xứng với thời gian SQL thật sự. Cách thiết kế tốt hơn là tách bước làm việc với DB khỏi gọi HTTP, và quản lý transaction/business consistency thích hợp; tránh giữ DB transaction mở qua network call khi không cần.

### 8.2. Chẩn đoán leak có giới hạn

DBCP 2 và Tomcat JDBC Pool đều có một số tùy chọn theo dõi hoặc thu hồi connection bị giữ lâu, nhưng **tên property và điều kiện hoạt động khác nhau**. Ví dụ một số phiên bản hỗ trợ `logAbandoned`, `removeAbandoned`, `removeAbandonedTimeout` hoặc cơ chế báo `suspect` theo pool tương ứng.

Không bật thu hồi abandoned connection chỉ vì thấy `NumActive` cao: một transaction hợp lệ chạy lâu cũng có thể bị xem là abandoned và bị đóng giữa chừng. Chế độ ghi stack trace của connection bị bỏ quên có chi phí CPU/memory/log đáng kể. Nếu dùng để điều tra, hãy bật có thời hạn trong staging hoặc production có kiểm soát, kiểm tra đúng implementation và gỡ/tinh chỉnh sau khi sửa code.

**Cách sửa lâu dài:** code luôn đóng JDBC resources; transaction được giới hạn thời gian; query có index và timeout phù hợp; không giữ connection qua logic không cần thiết; áp dụng retry/idempotency cho các lỗi tạm thời ở tầng nghiệp vụ.

## 9. Vì sao pool lớn có thể làm database chậm hơn?

Giả sử một query mất 20 ms khi database nhàn rỗi. Khi tăng pool từ 30 lên 150, database có thể nhận gấp nhiều lần số query/transaction đồng thời, dẫn tới lock contention, cache thrashing, I/O queue và CPU saturation. Thời gian giữ connection có thể tăng từ 20 ms lên vài trăm ms; theo Little's Law, concurrency cần thiết lại tăng, khiến hàng đợi phình to hơn.

```mermaid
flowchart TD
    A[Tăng pool max] --> B[Nhiều SQL/transaction đồng thời]
    B --> C{DB còn capacity?}
    C -->|Có| D[Có thể cải thiện throughput trong phạm vi đo được]
    C -->|Không| E[Lock / CPU / I-O contention tăng]
    E --> F[SQL chậm, connection bị giữ lâu hơn]
    F --> G[Active tăng, waiters và request latency tăng]
    G --> H[Tăng pool tiếp sẽ có thể làm vòng lặp xấu hơn]
```

Khi quyết định thay đổi, đo đồng thời throughput, SQL latency, pool acquisition latency, active/idle/waiting connections, CPU, locks, DB max connections và HTTP error rate. Không chỉ dựa vào chỉ số `NumActive` đạt gần max rồi kết luận phải tăng giới hạn.

## 10. Giám sát từ Tomcat, ứng dụng và database

### 10.1. Các chỉ số tối thiểu

| Chỉ số | Câu hỏi | Dấu hiệu cần cảnh giác |
|---|---|---|
| Active connections | Có bao nhiêu connection đang được mượn? | Duy trì sát max trong giờ bình thường |
| Idle connections | Có bao nhiêu connection sẵn để mượn? | Gần 0 liên tục khi load cao hoặc churn nhiều |
| Threads waiting / borrow waiters | Có bao nhiêu request chờ pool? | Tăng liên tục, đặc biệt khi DB latency cao |
| Connection acquisition latency p50/p95/p99 | Mượn connection có chậm hơn bình thường? | p99 tăng dù SQL latency không tăng tương ứng |
| Borrow timeout/error rate | Bao nhiêu request không mượn được connection? | Đột biến theo node, endpoint hoặc release |
| Physical connection creation/failure | Pool có tạo được connection mới không? | Network, DB outage, credential hoặc max DB connections |
| Validation failure count | Có connection stale/invalid nhiều không? | Sau DB restart, firewall idle timeout hoặc network lỗi |
| SQL/transaction latency, lock wait | DB giữ connection lâu vì điều gì? | Slow query/lock contention |
| HTTP latency/5xx và busy workers | Pool bottleneck ảnh hưởng tới request ra sao? | Request timeout/5xx và worker bị chặn |

Tomcat JDBC Pool có các API/JMX attributes như số active/idle/waiting tùy phiên bản và đăng ký MBean. DBCP 2 có các thuộc tính như `NumActive`, `NumIdle` tùy cách expose `BasicDataSource` qua JMX hoặc monitoring. **Tên MBean và metric không nhất thiết giống nhau giữa các pool/phiên bản**. Xác định implementation đang dùng rồi bật metric/exporter phù hợp; application metric đo **độ trễ `getConnection()`** thường rất giá trị vì bản thân pool có thể không cung cấp histogram mong muốn.

### 10.2. Quan sát database cùng lúc

Với PostgreSQL, người vận hành có quyền thích hợp có thể kiểm tra số session và trạng thái qua `pg_stat_activity`:

```sql
SELECT application_name, state, count(*) AS connections
FROM pg_stat_activity
GROUP BY application_name, state
ORDER BY connections DESC;
```

Cột `state` có thể là `active`, `idle`, `idle in transaction` hoặc giá trị khác. Số session PostgreSQL không luôn bằng số active connection của **một** Tomcat pool vì còn nhiều application, pool, node và kết nối của chính hệ thống giám sát. `idle in transaction` kéo dài thường là tín hiệu cần điều tra transaction lifecycle; không giải quyết bằng việc tăng pool.

Khi database đã chạm giới hạn connection, log hoặc error có thể nêu `too many connections`. Cần kiểm tra tổng số pool của toàn cụm, connection từ batch/job khác và reserved slots trước khi cấp thêm connection. Không chỉ tăng `max_connections` tại database mà bỏ qua CPU/memory budget.

### 10.3. Readiness khác liveness

- **Liveness** trả lời process/ứng dụng có cần restart hay không. Không nên phụ thuộc trực tiếp vào kết quả từng lần borrow DB trong môi trường có thể bị chậm; nếu DB outage làm mọi node tự restart, sự cố có thể trầm trọng hơn.
- **Readiness** trả lời node có đủ điều kiện nhận traffic mới hay không; có thể xét năng lực truy cập DB nhưng cần chống stampede và hiểu failure policy. Một health probe gọi `SELECT 1` rất thường xuyên trên tất cả node cũng tạo load và có thể chiếm pool khi pool đã cạn.
- **Deep dependency diagnostics** có thể kiểm tra DB/query/credential nhưng nên chạy với tần suất và quyền có kiểm soát, không expose dữ liệu nhạy cảm ra public endpoint.

Không coi `SELECT 1` thành công là đủ chứng minh giao dịch nghiệp vụ hoàn chỉnh; schema, quyền và database primary/replica state còn có thể gây lỗi riêng.

## 11. Cách chẩn đoán khi request chờ pool hoặc nhận SQLException

Một quy trình điều tra có thể lặp lại:

1. **Xác định pool thật:** DBCP 2, Tomcat JDBC Pool hay DataSource do framework tạo; kiểm tra factory, classloader và resource JNDI mà endpoint đang sử dụng.
2. **Xác định biểu hiện:** request treo tại `getConnection()`, tạo physical connection thất bại, validation lỗi hay SQL execution/lock chậm. Đọc đủ exception cause thay vì gộp tất cả thành “DB timeout”.
3. **Đo pool state:** active, idle, waiters, acquisition latency và borrow timeout trong cùng khoảng thời gian.
4. **Đo database:** total connections, active queries, lock wait, CPU, I/O, failover, session `idle in transaction` và network errors.
5. **Kiểm tra code lifecycle:** `try-with-resources`, transaction scope, network calls giữ connection, callbacks/async và resource cleanup khi exception/cancellation.
6. **Kiểm tra budget toàn cụm:** số node, autoscaling max replicas, số DataSource và các service khác cùng dùng DB.
7. **Kiểm tra validation/idle:** DB/proxy đóng idle socket sau bao lâu, `testOnBorrow`/`testWhileIdle`, validation query và timeout có phù hợp không.
8. **Sửa tối thiểu có đo lường:** code leak, query/index, transaction scope, DB bottleneck hoặc pool size/wait policy phù hợp. Thử staging/canary trước khi rollout.
9. **Xác nhận sau sửa:** p95/p99 acquire, SQL latency, timeout, active/idle, error rate và số connection của DB trở về ngưỡng dự kiến.

```mermaid
flowchart TD
    S[HTTP timeout hoặc SQLException] --> A{Lỗi tại đâu?}
    A -->|getConnection chờ pool| B[Đo active / idle / waiters]
    A -->|Tạo physical connection| C[Kiểm tra DB max connections, network, credentials]
    A -->|Validation thất bại| D[Kiểm tra stale connection, query, eviction]
    A -->|Statement / transaction chậm| E[SQL latency, locks, timeout, transaction scope]
    B --> F{Leak hoặc giữ connection lâu?}
    F -->|Có| G[Sửa lifecycle, timeout, SQL, HTTP dependency]
    F -->|Không| H[Đánh giá DB capacity và ngân sách toàn cụm]
    C --> I[Khôi phục DB/connectivity, kiểm tra driver timeout]
    D --> J[Chỉnh validation/idle policy và đo lại]
    E --> G
    G --> K[Staging/load test/canary]
    H --> K
    I --> K
    J --> K
    K --> L[Theo dõi acquire p99, errors, DB connections]
```

### 11.1. Một số thông báo lỗi điển hình

| Triệu chứng | Gợi ý nguyên nhân | Kiểm tra đầu tiên |
|---|---|---|
| Pool báo không có connection khả dụng sau `maxWait...` | Active đạt max, leak hoặc hold time quá lâu | Pool active/idle/waiters, stack traces chờ `getConnection()` |
| JDBC báo không kết nối được server | DB down, DNS/network/ACL/TLS hoặc driver connect timeout | Database health, route, DNS, credentials, driver logs |
| PostgreSQL trả `too many connections` | Tổng connection vượt database budget | `pg_stat_activity`, số instance/pool và reserved slots |
| Request đầu sau giờ nghỉ lỗi, request sau lại thành công | Connection idle bị firewall/DB đóng | Idle timeout, testOnBorrow/testWhileIdle và validation |
| `NumActive` cao lâu, SQL CPU thấp | Leak hoặc giữ connection khi chờ dependency khác | Tracing thời gian borrow→close, thread dump có kiểm soát |
| SQL timeout tăng sau khi nâng pool | DB lock/CPU/I/O contention tăng | Query plans, lock wait và database metrics |
| JNDI lookup báo `NameNotFoundException` | Resource name hoặc Context chưa khai báo đúng | `java:comp/env/jdbc/...`, `Resource`, `resource-ref`, deploy log |
| Driver class không tải được | JDBC driver sai classloader hoặc thiếu JAR | Common `lib`, driver version, `ClassNotFoundException` cause |
| Chỉ một Tomcat node lỗi | Drift cấu hình, driver, pool hoặc mạng tới DB | So resource config/release revision theo từng node |

### 11.2. Thread dump: phân biệt wait do pool và chậm do SQL

Khi nhiều HTTP worker đứng ở stack gọi pool `borrowObject`/`getConnection()`, cần kiểm tra pool contention. Nếu nhiều worker đang chạy `PreparedStatement.execute...` hoặc JDBC driver socket read, vấn đề có thể nằm ở query/network. Một thread dump chỉ là ảnh chụp thời điểm đó, không thay thế metric theo thời gian. Không tạo thread dump liên tục trên production mà chưa đánh giá quyền truy cập và rủi ro lộ dữ liệu.

## 12. An toàn và bảo mật khi cấu hình JNDI pool

### 12.1. Quyền truy cập tài khoản database

Mỗi ứng dụng/service nên có DB role với quyền tối thiểu, không sử dụng tài khoản siêu quản trị chỉ để chạy API. Các thao tác migration cần credential/role riêng theo quy trình. Khi dùng nhiều DataSource (read-only/read-write), phải bảo đảm pool và SQL routing phù hợp quyền nghiệp vụ.

### 12.2. Secret và TLS giữa Tomcat với DB

Không đưa password vào Git, access log, JMX không được bảo vệ hoặc lỗi trả cho browser. Cấu hình đường lấy secret, quyền file và rotation theo cơ chế chính thức của tổ chức. Nếu database yêu cầu TLS, dùng JDBC driver settings để xác thực certificate và hostname/trust chain phù hợp; **không** tắt xác minh certificate chỉ để làm pool khởi động.

### 12.3. Không expose JMX/pool management ra Internet

Các metric và thao tác quản trị pool hữu ích nhưng có thể làm lộ cấu hình, connection strings, thông tin topology hoặc cho phép thay đổi runtime. Chỉ cho phép monitoring/administration qua mạng, xác thực và RBAC phù hợp. Không cung cấp trực tiếp connection string, user/password, exception stack trace hoặc thread dumps qua public health endpoint.

### 12.4. Connection leaks sau redeploy

Khi WAR bị redeploy, classloader/webapp context cũ có thể bị giữ bởi thread, timer, pool hoặc resource không được shutdown đúng. JNDI DataSource do container quản lý cần được giải phóng theo lifecycle của Context; application không tự tạo pool bổ sung rồi bỏ quên `close()` của DataSource. Nếu tự quản lý thêm Executor/connection pool, phải đóng đúng lúc ứng dụng dừng. Những cảnh báo Tomcat về thread/resource leak sau redeploy cần được xem là tín hiệu vận hành, không chỉ là log noise.

## 13. Tình huống minh họa: pool cạn trong đợt khuyến mại

Một hệ thống đơn hàng có **4 Tomcat instances**, mỗi instance dùng DBCP 2 `maxTotal=32`. Trước đợt khuyến mại, hệ thống có 240 database operations/giây và connection hold time trung bình 80 ms ở toàn cụm. Sau khi tăng traffic, endpoint checkout bắt đầu gọi thêm một API thanh toán **trong lúc vẫn giữ connection**; hold time tăng lên 1,2 giây.

Tác động khái quát:

```text
Trước thay đổi: 240 ops/s x 0.08 s = ~19.2 connections đồng thời (toàn cụm)
Sau thay đổi:  240 ops/s x 1.20 s = ~288 connections đồng thời (toàn cụm)
Pool budget:  4 x 32 = 128 connections tối đa (trước cả DB budget khác)
```

Các con số chỉ là mô hình minh họa, chưa tính burst và request mix. Với mức concurrency cần thiết cao hơn pool budget, hàng đợi borrow tăng và request nhận acquisition timeout. Tăng pool lên 80/node (tổng 320) có thể khiến database bị quá tải; **nguyên nhân chính là connection được giữ quá lâu**, không phải kích thước pool tự nhiên trở nên “sai”.

Hướng xử lý:

1. Trace thời gian `getConnection()` đến `close()` trong checkout; xác nhận connection bị giữ qua HTTP call.
2. Refactor transaction: chỉ giữ connection cho phần SQL cần nguyên tử, hoàn tất/close trước khi gọi dependency ngoài nếu semantics nghiệp vụ cho phép.
3. Bổ sung timeout, circuit breaker và idempotency cho remote payment; tránh retry đồng thời không giới hạn.
4. Tải lại canary, đo acquire p95/p99, active, waiters, SQL latency và DB connections.
5. Chỉnh pool size và maxWait theo kết quả đo và ngân sách DB thực sự, không theo cảm tính.
6. Kiểm tra error handling khi DB/remote payment unavailable, bảo đảm không giữ connection sau request timeout.

**Giải pháp quan trọng nhất là giảm thời gian giữ connection**, rồi mới cân nhắc nới pool nếu database còn capacity và load test chứng minh có lợi.

## 14. Checklist cấu hình trước production

### Xác định pool và resource

- [ ] Đã xác nhận DataSource thực tế là DBCP 2, Tomcat JDBC Pool hay pool do framework tự quản lý.
- [ ] `factory`, `javax.sql.DataSource`, `driverClassName`, JNDI name và Context/resource-ref đúng.
- [ ] JDBC driver có mặt trong classloader phù hợp; không trộn driver/JAR trùng version.
- [ ] Database credentials được quản lý an toàn, quyền tối thiểu, không hardcode secret.

### Kích thước và thời gian chờ

- [ ] Có ngân sách connection **toàn cluster**, tính cả autoscaling, nhiều pool và các service khác.
- [ ] `maxTotal` hoặc `maxActive` dựa trên load test và DB capacity, không chỉ số Tomcat threads.
- [ ] `minIdle`, `maxIdle`, `initialSize` có lý do theo traffic, connection churn và DB resource budget.
- [ ] Acquisition timeout hữu hạn, dùng đúng thuộc tính/đơn vị của pool.
- [ ] Driver connection/socket, query, transaction và HTTP timeout đã được phân biệt và phối hợp.
- [ ] Có cơ chế xử lý burst, fail-fast/backpressure và retry có giới hạn phù hợp nghiệp vụ.

### Kiểm tra kết nối và vòng đời

- [ ] Có validation strategy rõ: `testOnBorrow`, `testWhileIdle`, query/`isValid()` và timeout.
- [ ] Idle eviction và database/firewall idle timeout được kiểm thử, nhất là sau thời gian ít traffic.
- [ ] Code luôn đóng Connection/Statement/ResultSet bằng `try-with-resources` hoặc cleanup tương đương.
- [ ] Không giữ connection qua HTTP call/logic lâu khi không cần; transaction có commit/rollback đúng.
- [ ] Abandoned/leak detection nếu bật có giới hạn, không tự đóng giao dịch hợp lệ một cách tùy tiện.
- [ ] Redeploy/shutdown giải phóng các pool/thread/resources do ứng dụng quản lý.

### Quan sát và ứng cứu

- [ ] Có metrics active/idle/waiters, acquire latency, timeout, validation failure và DB connections.
- [ ] Có dashboard liên kết pool state với SQL latency, lock wait, Tomcat worker và HTTP 5xx.
- [ ] Đã thử database restart/failover, idle firewall close, credential failure và pool exhaustion ở staging.
- [ ] Readiness/liveness không tạo vòng lặp restart hoặc health-check stampede khi DB chậm.
- [ ] Có quy trình rollback pool configuration, biết cách tránh đưa node dùng config sai trở lại LB.

## Kết luận

Đối với JNDI `DataSource` trong Apache Tomcat, **kích thước pool quyết định mức concurrency tối đa tới database**, **acquisition timeout quyết định request có thể đợi bao lâu để mượn connection**, còn **validation và idle maintenance giảm rủi ro tái sử dụng connection đã hỏng**. Không có một giá trị `maxTotal`/`maxActive` tối ưu cho mọi ứng dụng: phải xét tốc độ request, thời gian giữ connection, số instance và năng lực thật của database. Hãy xác định đúng DBCP 2 hay Tomcat JDBC Pool trước khi đặt thuộc tính, đóng JDBC resources đúng vòng đời, phân biệt pool wait với SQL/network timeout và kiểm chứng bằng metrics toàn tuyến. Khi pool cạn, câu hỏi đầu tiên không phải “tăng pool lên bao nhiêu” mà là **“connection đang được giữ ở đâu, trong bao lâu và vì sao?”**.
