# Connection pool và lựa chọn implementation

Khi một ứng dụng Java web trên Apache Tomcat truy vấn database, cách đơn giản là mở một kết nối JDBC qua `DriverManager.getConnection()` rồi đóng sau mỗi request. Tuy nhiên, tạo kết nối vật lý thường đi qua TCP, TLS, xác thực và khởi tạo trạng thái phiên database. **Connection pool** giữ một số kết nối có thể tái sử dụng, cấp một connection cho request hoặc transaction khi cần và nhận lại khi code gọi `Connection.close()`. Pool giảm chi phí tạo kết nối lặp lại và đặt giới hạn đồng thời, nhưng **không tự tăng năng lực xử lý SQL của database**.

Trong Tomcat, một DataSource có thể được công bố qua **JNDI** để Servlet hoặc framework tra cứu. Điều quan trọng là phân biệt **JNDI naming**, **`javax.sql.DataSource`**, **JDBC driver**, **pool implementation** và **database**. Tomcat hỗ trợ các cách quản lý resource như DBCP 2 hoặc Tomcat JDBC Pool; ứng dụng có thể tự quản lý HikariCP qua Spring hoặc một framework khác. Mỗi implementation có tên thuộc tính và vòng đời riêng, nên sao chép nguyên cấu hình pool A sang pool B có thể gây lỗi khó chẩn đoán.

Bài học này thuộc chương **JNDI và tài nguyên** của mô-đun học vận hành Apache Tomcat. Trọng tâm là cách lựa chọn pool, cấu hình đúng theo implementation, tính ngân sách connection cho nhiều WAR/node, xử lý connection leak, timeout, failover, metrics và quy trình production.

## 1. Kết quả cần đạt

Sau bài này, bạn cần có khả năng:

1. Mô tả vòng đời mượn/trả connection và lý do pooling có ích.
2. Phân biệt JNDI Resource, DataSource API, connection pool và JDBC driver.
3. Lựa chọn giữa pool do Tomcat quản lý và pool do ứng dụng/framework sở hữu.
4. Cấu hình đúng **Tomcat DBCP 2**, **Tomcat JDBC Pool** hoặc **HikariCP** theo thuộc tính tương ứng.
5. Đặt JNDI name, resource reference, factory và JDBC driver đúng classloader.
6. Ước lượng tổng connection có thể mở ở nhiều node, kể cả parallel deployment.
7. Trả connection bằng try-with-resources, quản lý commit/rollback đúng scope.
8. Phân biệt pool acquisition timeout, connect timeout, socket timeout và SQL timeout.
9. Phân tích connection leak, stale connection, DB overload và pool exhaustion.
10. Tổ chức giám sát, kiểm thử, rollout và rollback an toàn.

## 2. Tại sao không mở kết nối mới cho mọi request?

Một kết nối vật lý tới database có thể cần:

- DNS lookup, TCP handshake và thiết lập socket.
- TLS handshake, xác minh hostname/certificate nếu cấu hình.
- Xác thực account và quyền truy cập.
- Tạo database session hoặc backend process/thread tùy RDBMS.
- Khởi tạo session parameters, transaction state và kế hoạch thực thi.

Nếu 1.000 HTTP request cùng lúc đều tạo physical connection mới, database có thể bị quá tải trước khi chạy được SQL. Pool duy trì tập connection và cấp **logical lease** cho từng tác vụ.

```mermaid
flowchart LR
    R1[Servlet request A] --> P[DataSource / Connection Pool]
    R2[Servlet request B] --> P
    J[Background Job] --> P
    P --> C1[Physical JDBC connection 1]
    P --> C2[Physical JDBC connection 2]
    P --> C3[Physical JDBC connection 3]
    C1 --> DB[(Database)]
    C2 --> DB
    C3 --> DB
```

Code mượn qua `dataSource.getConnection()`. Khi gọi `connection.close()` trên handle do pool cấp, pool thường đánh dấu connection có thể tái sử dụng sau khi reset trạng thái. **Không được bỏ `close()`** với lý do connection là của pool: nếu không trả connection, pool cạn và các request khác phải chờ.

## 3. Pool là bộ giới hạn đồng thời chứ không phải phép tăng tốc vô hạn

Giả sử pool tối đa 16 connection:

1. Nếu còn connection idle, một lời gọi `getConnection()` có thể mượn ngay.
2. Nếu chưa đạt giới hạn và policy cho phép, pool có thể mở thêm physical connection.
3. Khi đã có 16 connection đang được sử dụng, request thứ 17 phải chờ.
4. Nếu không được cấp connection trong thời gian cho phép, API thường ném `SQLException`.

Đặt pool tối đa 64 thay cho 16 có thể khiến database chạy **64 câu SQL đồng thời**. Với workload lock-heavy hoặc database CPU bão hòa, nhiều SQL đồng thời hơn có thể làm p95/p99 latency tăng mạnh. Pool sizing tốt là cân bằng **độ đồng thời có ích** với **capacity của database**, không phải đặt càng lớn càng tốt.

Pool không phải message queue bền vững, không giải quyết giao dịch không idempotent, cũng không ngăn request thread tích tụ nếu acquire timeout quá dài.

## 4. Năm lớp khái niệm không nên nhầm lẫn

| Lớp | Ví dụ | Nhiệm vụ |
|---|---|---|
| **JDBC API** | `java.sql.Connection`, `javax.sql.DataSource` | Hợp đồng lấy và sử dụng kết nối |
| **JNDI** | `java:comp/env/jdbc/Orders` | Đặt tên và tra cứu tài nguyên trong môi trường component |
| **Pool implementation** | Tomcat DBCP 2, Tomcat JDBC Pool, HikariCP | Tạo/giữ, cấp/trả, validate connection, timeout, metrics |
| **JDBC driver** | PostgreSQL JDBC, MySQL Connector/J, Microsoft JDBC Driver | Giao tiếp protocol với database, TLS và network I/O |
| **Database / DB proxy** | PostgreSQL, MySQL, PgBouncer, RDS Proxy | Thực thi SQL, transaction, khóa và quản lý DB connection slots |

**JNDI không phải connection pool.** Một JNDI DataSource có thể trỏ tới factory khác nhau. Chỉ thấy kiểu `javax.sql.DataSource` và tên `jdbc/Orders` chưa cho biết implementation thực tế. Phải kiểm tra `factory`, classpath và các cấu hình hữu hiệu của resource.

Dù Tomcat dùng Jakarta Servlet API, `javax.sql.DataSource` và `javax.naming.InitialContext` vẫn mang namespace `javax` vì chúng thuộc **Java SE**; không đổi thành `jakarta.sql.DataSource`.

## 5. Container-managed và application-managed pool

### Container-managed

Tomcat tạo DataSource và gắn nó với Context hoặc resource toàn server; ứng dụng lookup qua JNDI.

Ưu điểm:

- Cấu hình URL/database/pool theo môi trường mà không rebuild WAR.
- Nhóm vận hành có thể kiểm soát pool, quyền truy cập và JMX.
- Phù hợp WAR truyền thống triển khai trên Tomcat độc lập.
- Lifecycle resource rõ ràng nếu dùng factory và scope đúng.

Đánh đổi: phụ thuộc cấu hình/phiên bản Tomcat, classpath JDBC driver cấp container và cần quản lý secret ở ngoài WAR.

### Application-managed

Ứng dụng hoặc DI framework tạo DataSource, ví dụ HikariCP trong Spring Boot.

Ưu điểm:

- Cấu hình đi theo cơ chế của framework.
- Tích hợp health, metrics, secret provider và dependency injection.
- Phù hợp Tomcat nhúng hoặc ứng dụng triển khai trên nhiều loại runtime.

Đánh đổi: ứng dụng phải **đóng pool đúng lúc**; có thể khó chia quyền quản trị giữa vận hành và phát triển nếu không có convention. Một ứng dụng vừa tạo HikariCP vừa lookup JNDI pool khác không được tự động coi là “hai tầng tối ưu” — đó có thể là hai pool độc lập, làm tăng số connection.

## 6. Bảng lựa chọn implementation

| Implementation | Mô hình điển hình | Thuộc tính kích thước chính | Điều nổi bật |
|---|---|---|---|
| **Tomcat DBCP 2** | JNDI Resource do Tomcat quản lý | `maxTotal` | Tích hợp trong nhiều Tomcat distribution, options quen thuộc của DBCP |
| **Tomcat JDBC Pool** | JNDI Resource với factory riêng | `maxActive` | Pool riêng của Tomcat, hỗ trợ các cơ chế interceptor/JMX |
| **HikariCP** | Spring/app-managed | `maximumPoolSize` | API gọn, thường tích hợp framework/metrics |
| **Custom/third-party pool** | Resource factory hoặc app-owned | Tùy nhà cung cấp | Cần kiểm tra factory, lifecycle và classpath |
| **Database-side pooler** | PgBouncer, RDS Proxy... ở ngoài JVM | Tùy proxy | Giảm connection churn phía database, nhưng không tự giới hạn concurrency của ứng dụng |

Không nên chọn bằng microbenchmark một mình. Những yếu tố thường quan trọng hơn gồm: **phạm vi sở hữu**, khả năng quan sát, phương pháp cấp secret, hỗ trợ JDBC driver, hành vi failover, giới hạn timeout, độ ổn định bản vá và phương thức rollout.

## 7. Tomcat DBCP 2 và các thuộc tính quan trọng

Tomcat đóng gói một biến thể Commons DBCP 2 trong nhiều bản phân phối, với factory thường gặp:

```text
org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory
```

Các thuộc tính thường dùng:

| DBCP 2 property | Chức năng |
|---|---|
| `maxTotal` | Tổng số connection tối đa mà pool có thể sở hữu |
| `initialSize` | Số connection khởi tạo ban đầu theo chính sách |
| `maxIdle` | Số connection idle tối đa được giữ |
| `minIdle` | Mức idle mà pool cố duy trì |
| `maxWaitMillis` | Thời gian chờ lấy connection, đơn vị mili giây ở những bản hỗ trợ |
| `testOnBorrow` | Validate connection khi mượn |
| `validationQuery` | SQL kiểm tra connection phù hợp driver/database |
| `testWhileIdle` | Validate connection idle khi maintenance |
| `timeBetweenEvictionRunsMillis` | Chu kỳ maintenance/eviction |
| `removeAbandonedOnBorrow` | Một cơ chế chẩn đoán/xử lý connection bị giữ lâu, phải cấu hình cẩn trọng |

Tên property và mặc định phụ thuộc phiên bản DBCP được Tomcat đóng gói. Một số phiên bản mới có API duration thay đổi; hãy kiểm tra manual **đúng bản Tomcat** và xác nhận bằng behavior thực tế.

## 8. Ví dụ JNDI Resource sử dụng DBCP 2

Một Context descriptor cho ứng dụng `/orders` có thể khai báo:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              initialSize="2"
              maxTotal="16"
              maxIdle="8"
              minIdle="2"
              maxWaitMillis="3000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000" />
</Context>
```

Giải thích:

- `name="jdbc/Orders"`: tên resource xuất hiện trong component environment.
- `auth="Container"`: authentication của resource được container cung cấp/quản lý theo khai báo.
- `type="javax.sql.DataSource"`: contract Java SE.
- `factory`: implementation DBCP 2 do Tomcat tạo.
- `maxTotal="16"`: tối đa 16 connection trong **pool này**.
- `maxWaitMillis="3000"`: mượn connection có thể chờ khoảng 3 giây; nó không giới hạn SQL execution ở 3 giây.
- `validationQuery="SELECT 1"`: ví dụ đơn giản phù hợp với PostgreSQL; các database khác có thể yêu cầu câu kiểm tra khác.

**Đây là cấu hình minh họa**, chưa triển khai được bằng placeholder password. Mật khẩu thật không nên nằm trong WAR/Git hay file được chia sẻ; dùng external config, secret manager hoặc property source được Tomcat version cụ thể hỗ trợ. Không mặc định mọi cú pháp tham chiếu biến môi trường tự được Tomcat resolve.

Trong XML, JDBC URL có các tham số ghép bằng dấu `&` phải escape thành `&amp;`, ví dụ `...?sslmode=verify-full&amp;connectTimeout=5`.

## 9. Context descriptor và tách cấu hình khỏi WAR

Vị trí cấu hình resource phổ biến:

- `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` cho Context `/orders` dưới Host tương ứng.
- `META-INF/context.xml` đi kèm WAR nếu chính sách deployment của Host cho phép.
- Cấu hình Context được quản lý bằng công cụ triển khai riêng của tổ chức.

Khi deploy production, cấu hình thuộc server có thể được giới hạn quyền đọc tốt hơn file đóng gói trong WAR. Tuy nhiên, có nhiều nơi khai báo Context thì cần xác nhận **nguồn nào đang có hiệu lực**, tránh JNDI resource trùng hoặc credential từ môi trường khác.

Không đặt Resource của một ứng dụng vào default Context chung nếu không chủ đích muốn mọi ứng dụng được cấp quyền tham chiếu đến resource đó.

## 10. Khai báo `resource-ref` trong `web.xml`

Ứng dụng có thể khai báo nhu cầu đối với DataSource:

```xml
<resource-ref>
    <description>Database of orders service</description>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Đặt snippet trong `WEB-INF/web.xml` theo đúng thứ tự/schema của Servlet version đang dùng. `resource-ref` mô tả dependency; **nó không tạo pool, không cung cấp driver hay JDBC URL**. Nếu chưa có JNDI Resource/mapping thực sự, ứng dụng vẫn có thể lỗi lookup khi khởi chạy.

## 11. Lấy DataSource bằng JNDI và borrow theo transaction

Ví dụ repository thuần Java:

```java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository() throws NamingException {
        this.dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/Orders");
    }

    public boolean exists(String orderId) throws SQLException {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
```

Những điểm cần lưu ý:

1. JNDI lookup trả về `DataSource`, không phải `Connection` dùng vĩnh viễn.
2. `dataSource.getConnection()` được gọi theo mỗi đơn vị công việc/transaction.
3. `try-with-resources` giải phóng `ResultSet`, `PreparedStatement` và trả connection về pool.
4. Dùng prepared statements để tách câu SQL khỏi tham số, tránh SQL injection.
5. Không đưa `Connection` vào `HttpSession`, field singleton dùng xuyên request hay `ThreadLocal` không được cleanup.
6. Với Spring hoặc framework có DI, để framework quản lý DataSource injection và transaction theo contract đã chọn.

`javax.naming.InitialContext` và `javax.sql.DataSource` **không đổi namespace thành Jakarta** vì là Java SE, kể cả WAR dùng `jakarta.servlet.*`.

## 12. Pool ownership: ai được phép đóng cái gì?

| Đối tượng | Chủ sở hữu | Quy tắc đóng |
|---|---|---|
| `Connection` từ DataSource | Code đang borrow | **Luôn gọi `close()`** khi xong |
| `ResultSet`, `Statement`, `PreparedStatement` | Code thực thi SQL | Đóng theo lexical scope |
| JNDI DataSource do Tomcat tạo | Tomcat/resource factory | Container dọn khi Context/resource kết thúc |
| HikariDataSource tự tạo trong WAR | Ứng dụng/framework | Đóng khi application context shutdown |
| Global JNDI DataSource | Container ở server scope | Không để một Servlet đóng hộ toàn server |

Với pool, `Connection.close()` thường là trả connection về pool, nhưng `HikariDataSource.close()` là **đóng cả pool**. Không nhầm hai thao tác.

Nếu Servlet tự gọi phương thức đóng pool do Tomcat sở hữu, các request khác có thể mất khả năng borrow. Ngược lại, ứng dụng tự tạo pool mà không đóng khi redeploy có thể giữ thread, socket và Webapp ClassLoader cũ.

## 13. Tomcat JDBC Pool: factory và thuộc tính khác DBCP

Tomcat JDBC Pool là implementation khác, với factory:

```text
org.apache.tomcat.jdbc.pool.DataSourceFactory
```

Ví dụ:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              initialSize="2"
              maxActive="16"
              maxIdle="8"
              minIdle="2"
              maxWait="3000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationInterval="30000"
              jmxEnabled="true" />
</Context>
```

So với DBCP:

- **DBCP 2:** `maxTotal`, `maxWaitMillis`.
- **Tomcat JDBC Pool:** `maxActive`, `maxWait`.
- Cả hai có một số tên tương đồng như `minIdle` và `maxIdle` nhưng semantics chi tiết vẫn phụ thuộc implementation.
- Tomcat JDBC Pool có cơ chế `jdbcInterceptors` và `jmxEnabled`, có thể hỗ trợ quan sát/lifecycle nâng cao.

Tùy bản phân phối, có thể cần bảo đảm thư viện `tomcat-jdbc` có mặt trong classpath. **Không đổi `factory` rồi giữ nguyên mọi property của pool cũ**; thuộc tính không được áp có thể làm pool dùng default bất ngờ.

## 14. So sánh tên tham số giữa ba pool

| Nhu cầu | DBCP 2 | Tomcat JDBC Pool | HikariCP |
|---|---|---|---|
| Kích thước tối đa | `maxTotal` | `maxActive` | `maximumPoolSize` |
| Idle tối thiểu | `minIdle` | `minIdle` | `minimumIdle` |
| Idle tối đa | `maxIdle` | `maxIdle` | Không có cùng thiết kế maxIdle tách biệt |
| Chờ borrow | `maxWaitMillis` | `maxWait` | `connectionTimeout` |
| Validate connection | `testOnBorrow`/`validationQuery` | `testOnBorrow`/`validationQuery` | JDBC `isValid`/driver và validation policy |
| Vòng đời idle/connection | Eviction properties | Eviction properties | `idleTimeout`/`maxLifetime`/`keepaliveTime` |
| Leak/abandoned | Abandoned detection settings | Abandoned detection/interceptors | `leakDetectionThreshold` cảnh báo |
| Metrics/JMX | Theo Tomcat/DBCP configuration | JMX property/MBeans | Framework metrics và `registerMbeans` |

Nhiều timeout tính bằng mili giây, nhưng có một số abandoned timeout của implementation tính bằng **giây**. Hãy đọc manual và quan sát effective configuration trước khi copy giá trị.

Hikari `connectionTimeout` cũng là thời gian chờ **lấy connection**, không phải thời gian xử lý một câu SQL.

## 15. HikariCP trong ứng dụng do framework quản lý

HikariCP thường phù hợp với Spring Boot hoặc ứng dụng tự quản lý DataSource. Nó **không tự được Tomcat cung cấp như JNDI factory mặc định trên mọi version**.

Ví dụ cách tạo DataSource khi application lifecycle đã được quản lý:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class PoolFactory {
    public static HikariDataSource create(String jdbcUrl,
                                         String username,
                                         String secret) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(jdbcUrl);
        config.setUsername(username);
        config.setPassword(secret);
        config.setMaximumPoolSize(16);
        config.setMinimumIdle(2);
        config.setConnectionTimeout(3_000L);
        config.setMaxLifetime(1_800_000L);

        return new HikariDataSource(config);
    }
}
```

Snippet yêu cầu HikariCP JAR và JDBC driver. `secret` phải được lấy từ cơ chế secret manager phù hợp, không hard-code hoặc log. Nếu gọi `create()` bằng tay, người tạo pool phải có logic shutdown `dataSource.close()` khi ứng dụng dừng.

Nếu Spring đã auto-configure DataSource, không nên tự tạo thêm một Hikari pool song song chỉ vì có một configuration class mới. Cần kiểm tra thực tế có bao nhiêu pool instance đang kết nối đến database.

## 16. Classpath: `WEB-INF/lib` hay `CATALINA_BASE/lib`?

Tomcat có Webapp ClassLoader riêng cho từng Context và classloader chung cho container.

- Nếu Tomcat dùng một **container-managed JNDI Resource factory**, JDBC driver/factory thường phải được nhìn thấy từ classloader cấp container, ví dụ dưới `$CATALINA_BASE/lib` theo hướng dẫn bản Tomcat.
- Nếu app sở hữu HikariCP và driver, các JAR có thể nằm trong `WEB-INF/lib`.
- Nếu driver chỉ nằm trong WAR nhưng factory được nạp từ Common ClassLoader, pool có thể báo `ClassNotFoundException` dù code Servlet import driver thành công.
- Duplicate driver JAR ở Common và WAR dễ gây xung đột classloader/version.
- App-owned pool còn sống sau undeploy có thể giữ Webapp ClassLoader cũ qua thread/background task.

**Không coi driver nằm ở đâu là chi tiết thẩm mỹ**. Phải biết pool được tạo ở classloader nào, ai dọn lifecycle và những thư viện nào có thể quan sát nhau.

## 17. Resource của từng Context hay `GlobalNamingResources`?

Một `<Resource>` khai báo trong Context thường thuộc phạm vi ứng dụng đó. Tomcat có khả năng tạo resource chung trong `<GlobalNamingResources>` ở `server.xml` và kết nối nó với webapp qua `<ResourceLink>`.

Ví dụ ý tưởng global DataSource:

```xml
<!-- server.xml: dưới phần <Server> -->
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              maxTotal="20" />
</GlobalNamingResources>
```

Link trong Context:

```xml
<Context>
    <ResourceLink name="jdbc/Orders"
                  global="jdbc/SharedOrders"
                  type="javax.sql.DataSource" />
</Context>
```

Ứng dụng vẫn lookup `java:comp/env/jdbc/Orders`. Với resource/factory dùng semantics singleton thích hợp, nhiều Context có thể dùng **cùng DataSource/pool**, nhưng phải xác nhận scope thực tế theo factory và Tomcat version.

Một shared pool giảm số connection dự phòng nhưng có thể tạo **noisy neighbor**: ứng dụng A giữ hết connection khiến ứng dụng B bị timeout. Đặc biệt với hai WAR versions trong parallel deployment, xác định chúng có pool riêng hay thực sự chia sẻ resource global là bước quan trọng khi tính DB budget.

## 18. Quyết định dùng pool chung hay tách riêng

| Tiêu chí | Pool per Context | Global pool và ResourceLink |
|---|---|---|
| Cô lập quota giữa ứng dụng | Tốt hơn | Dễ tranh chấp |
| Vòng đời khi WAR redeploy | Gắn với Context | Có thể tiếp tục sống ở server scope |
| Cấu hình credential/schema độc lập | Linh hoạt | Coupling cao hơn |
| Tổng số idle connections | Có thể tăng theo số Context | Có thể giảm nếu cùng pool |
| Quan sát metrics theo ứng dụng | Dễ hơn | Cần bổ sung tag ở tầng mượn |
| Rủi ro một app làm cạn pool của app khác | Thấp hơn nếu tách | Cao hơn nếu dùng chung |
| Cần rollback một app | Ít tác động chéo hơn | Resource chung có thể thay đổi cùng lúc |

Không dùng global pool chỉ vì muốn “tối ưu số kết nối” mà không kiểm tra fairness, quyền truy cập, ảnh hưởng schema và ai được phép thay credential.

## 19. Tổng ngân sách kết nối khi có nhiều node và WAR version

Pool limit thường là **trên mỗi pool instance**. Nếu một WAR có pool tối đa 30 connection và chạy trên bốn Tomcat node, lý thuyết đã có tối đa `4 × 30 = 120` connection từ nhóm đó, chưa tính pool khác.

Với Tomcat parallel deployment, mỗi phiên bản Context có thể tạo thêm pool riêng. Ví dụ:

```text
DB max_connections = 120
Dành cho admin, migration, monitoring và ứng dụng khác = 24
Ngân sách còn lại cho nhóm Tomcat = 96

3 Tomcat nodes × 2 WAR versions/node × 12 connections/pool
    = 72 connections tiềm năng

Ngân sách 96 còn dự phòng 24 connections.
```

Những con số trên chỉ minh họa, **không** có nghĩa pool luôn mở đủ max connections. Nhưng nếu không tính trường hợp peak rollout, database có thể báo `too many connections` đúng lúc deploy bản mới.

Tính cả batch jobs, migration runner, DB proxies, sidecars, cron, reporting, connection admin và một phần headroom cho failover. Không tăng pool size trên tất cả node mà chưa tính tổng.

## 20. Sizing dựa vào thời gian giữ connection

Một ước lượng ban đầu về độ đồng thời trung bình:

```text
Số transaction sử dụng DB mỗi giây × thời gian giữ connection trung bình
≈ số connection đang active trung bình
```

Ví dụ 150 transaction/s, trung bình giữ connection 80 ms:

```text
150 × 0.080 = 12 active connections (trung bình).
```

**12 không phải pool size tối ưu tự động.** Cần xét peak load, tail latency, transaction dài, database lock, query contention và workload batch. Benchmark với các pool size khác nhau rồi đối chiếu **borrow latency**, **DB query latency** và CPU/lock phía DB.

Nếu active liên tục chạm max và pending tăng, đừng tăng pool ngay: có thể SQL chậm hoặc code giữ connection khi chờ external API.

## 21. Phân biệt các lớp timeout

| Timeout | Giai đoạn | Ví dụ |
|---|---|---|
| Borrow/acquisition wait | Chờ pool cấp connection | DBCP `maxWaitMillis`, JDBC Pool `maxWait`, Hikari `connectionTimeout` |
| TCP connect timeout | Driver mở physical connection | Driver-specific `connectTimeout` |
| Socket/read timeout | Chờ dữ liệu phản hồi từ DB | Driver-specific `socketTimeout` |
| Statement/query timeout | Chờ thực thi SQL | `Statement.setQueryTimeout()` nếu driver/DB hỗ trợ |
| Transaction timeout | Tổng thời gian transaction | Framework/DB transaction policy |
| HTTP request timeout | End-to-end xử lý request | Proxy/Servlet/application deadline |
| Pool idle/lifetime | Tuổi và thời gian nhàn rỗi connection | Pool maintenance settings |

Ví dụ `maxWaitMillis=3000` không làm một câu SQL tự dừng sau 3 giây. Nếu request deadline chỉ 4 giây, để chờ pool 3 giây có thể khiến phần còn lại không đủ chạy query.

Các JDBC driver có đơn vị timeout khác nhau; một property PostgreSQL tính bằng **giây** không nhất thiết giống tham số Hikari tính bằng **mili giây**.

## 22. Validation, idle connection và database failover

Database hoặc firewall có thể đóng connection lâu không hoạt động. Pool có thể vẫn giữ handle mà chưa biết physical socket đã chết.

Cách phát hiện:

- `testOnBorrow`: kiểm tra khi mượn; tốt cho một số workload nhưng có chi phí thêm.
- `testWhileIdle`: maintenance thread kiểm tra idle connections theo chu kỳ.
- `Connection.isValid(timeout)`: khả năng JDBC4 do driver triển khai.
- `validationQuery="SELECT 1"`: SQL tối thiểu nếu database và driver phù hợp.
- Connection lifetime/keepalive: thay connection cũ hoặc thử tính sống để giảm lỗi stale.
- Circuit breaker/retry có backoff: tránh connection storm sau DB failover.

Không có validation nào bảo đảm connection không thể chết **ngay sau khi được kiểm tra**. Ứng dụng vẫn phải bắt `SQLException` và cân nhắc retry khi operation thực sự idempotent.

Bật validation cực kỳ thường xuyên trên hàng nghìn connections có thể gây áp lực DB; cần đo chi phí và hiệu quả.

## 23. Transaction đúng cách, trả connection đúng lúc

Ví dụ thực thi một thao tác ghi với transaction chủ động:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OrdersWriter {
    public void insert(DataSource ds, String id) throws SQLException {
        try (Connection conn = ds.getConnection()) {
            conn.setAutoCommit(false);

            try {
                try (PreparedStatement ps = conn.prepareStatement(
                        "INSERT INTO orders (id) VALUES (?)")) {
                    ps.setString(1, id);
                    ps.executeUpdate();
                }
                conn.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Các nguyên tắc:

- Giữ connection trong scope ngắn nhất mà transaction yêu cầu.
- `try-with-resources` bảo đảm trả connection khi thành công hoặc lỗi.
- Rollback tường minh khi transaction thất bại.
- Không giữ connection trong `HttpSession`, field static, thread-local lâu dài hoặc qua hàng chục giây chờ một HTTP API khác.
- Nếu Spring/JTA transaction manager đã sở hữu transaction, **đừng tự commit/rollback** trong DAO.
- Pool có cơ chế reset `autoCommit`, `readOnly`, isolation... nhưng không được dựa vào đó để bỏ qua transactional correctness.

Transaction giữ connection lâu làm active cao dù không có leak.

## 24. Connection leak, SQL chậm và pool exhaustion

```mermaid
flowchart TD
    A[Pool active đạt max; waiters tăng] --> B{Connection có trả về không?}
    B -->|Có, nhưng chậm| C[SQL chậm, lock, long transaction hoặc network]
    B -->|Không| D[Leak, task treo hoặc thiếu close]
    C --> E[Query plan, lock, transaction scope, timeout]
    D --> F[Try-with-resources, stack trace, lifecycle cleanup]
```

Một số nguồn connection leak:

1. Không `close()` trong một nhánh exception.
2. Borrow connection rồi lưu vào singleton hoặc session.
3. Async task giữ connection khi bị cancel nhưng không cleanup.
4. Pool application-owned không đóng khi Context stop/redeploy.
5. Connection bị giữ trong transaction chờ user hoặc external service.
6. Statement/ResultSet/cursor không đóng khiến connection không được trả đúng lúc.

**Connection active lâu không tự chứng minh leak**. Kiểm tra database active queries, thread dump, transaction duration và connection usage time trước khi kết luận.

Một pool timeout có thể do DB chậm hơn bình thường; tăng max connection có thể làm lock contention tệ hơn.

## 25. Abandoned connection detection và leak diagnostics

Mỗi implementation có công cụ khác nhau:

- DBCP 2: abandoned detection settings, có thể log hoặc thu hồi theo điều kiện.
- Tomcat JDBC Pool: `removeAbandoned`/`removeAbandonedTimeout` và interceptor tương ứng theo phiên bản.
- HikariCP: `leakDetectionThreshold` hỗ trợ **cảnh báo** connection được giữ lâu; không phải biện pháp tự sửa bằng cách đóng mọi connection.

Đặt ngưỡng quá thấp có thể gắn nhãn transaction dài hợp lệ là leak. Tự thu hồi connection đang xử lý transaction quan trọng còn có thể gây lỗi hoặc rollback không đúng kỳ vọng.

Nên dùng leak diagnostics trong staging để xác định đường borrow nào chưa close, sau đó sửa code. Nếu bật trong production, đánh giá chi phí stack trace, mức log và ảnh hưởng tới dữ liệu nhạy cảm.

## 26. Database restart và connection storm

Sau database restart hoặc failover, một số connection trong pool không còn hợp lệ. Nếu hàng chục Tomcat node cùng lập tức tạo connection mới, database có thể nhận một “cơn bão” kết nối.

Chiến lược:

1. Pool loại stale connections theo validation/lifetime.
2. Driver có connect/socket timeout phù hợp.
3. Retry có backoff và giới hạn concurrency, không retry vô hạn.
4. Health readiness phân biệt DB unavailable với app startup hỏng.
5. Application operation chỉ retry tự động khi bảo đảm idempotency và trạng thái transaction rõ ràng.
6. Cảnh báo DB connection creation failures, queue wait và active sessions.

Ví dụ retry một `INSERT` sau timeout có thể tạo dữ liệu trùng nếu DB đã commit nhưng response chưa được gửi. Pool không giải quyết idempotency; đó là trách nhiệm của nghiệp vụ/transaction design.

## 27. Database-side pooler có thay được JVM pool không?

PgBouncer, RDS Proxy hoặc database proxy khác có thể gom kết nối tới backend database. Chúng hỗ trợ giảm connection churn và quản lý session ở tầng hạ tầng. Nhưng app vẫn cần:

- Hạn chế số request đang chờ/đang dùng connection.
- Có acquisition timeout và bounded concurrency.
- Quản lý Connection lease và transaction lifecycle.
- Hiểu sự khác biệt transaction pooling, session pooling và session-level state.
- Giám sát riêng client-to-proxy và proxy-to-database connections.

Một Hikari pool có tối đa 20 client connections tới database proxy không đồng nghĩa backend DB luôn có đúng 20 sessions. Transaction pooling có thể thay đổi mapping, nhưng có giới hạn với temporary tables, session variables hoặc prepared statements tùy driver/proxy/version.

Đánh giá semantics của ứng dụng trước khi đổi pooling mode.

## 28. Giám sát: metric nào quan trọng?

| Metric | Ý nghĩa |
|---|---|
| Active connections | Số connection được borrow |
| Idle connections | Số connection có thể cấp |
| Waiting/pending requests | Số request đang chờ borrow |
| Pool total/max | Số physical connections và giới hạn |
| Borrow/acquisition latency p50/p95/p99 | Chi phí chờ lấy connection |
| Borrow timeout rate | Số lần hết thời gian chờ |
| Connection creation errors | DB down, credential/TLS/network issue |
| Validation failures | Stale connections được phát hiện |
| Connection usage time | Thời gian giữ connection |
| DB active sessions/max_connections | Capacity thực tế phía DB |
| SQL query latency và lock wait | Phân biệt nghẽn query với nghẽn pool |
| Heap/thread/classloader sau redeploy | Phát hiện resource leak ứng dụng |

Tomcat JDBC Pool và các implementation khác có khả năng JMX/metrics riêng; MBean name và property khác nhau theo version. HikariCP có integration metrics/JMX qua framework phù hợp.

Đừng public JMX hoặc Manager chỉ để lấy metric. Sử dụng agent/network quản trị được bảo vệ, và không dùng SQL có dữ liệu cá nhân, username/password hoặc connection URL chứa credential làm metric label.

## 29. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `NameNotFoundException` với `jdbc/Orders` | Resource không tồn tại hoặc lookup sai tên | `java:comp/env`, Context descriptor, web.xml |
| `ClassNotFoundException: org.postgresql.Driver` | Driver ở classloader không phù hợp | `WEB-INF/lib`/Common lib, factory và startup log |
| Dùng `maxTotal` nhưng pool vẫn nhỏ | Factory thực là Tomcat JDBC Pool dùng `maxActive` | Kiểm tra factory và effective properties |
| Timeout khi `getConnection()` | Pool exhausted, SQL chậm hoặc connection leak | Active/idle/waiters, acquisition time |
| DB trả “too many connections” | Tổng pool trên nhiều node/version vượt ngân sách | DB max_connections và tổng pool maxima |
| Query lỗi sau DB failover | Stale socket, TLS/driver reconnect hoặc timeout | Driver logs, validation và network |
| Heap/thread tăng sau mỗi redeploy | App-owned pool không đóng hoặc classloader leak | Shutdown hooks, thread dump, JFR |
| Pool trả connection có session state sai | Transaction/isolation/schema chưa reset phù hợp | Transaction scope, reset policy và tests |
| Lỗi chỉ ở một node Tomcat | Resource factory, credential, driver JAR hoặc mạng khác node | So sánh per-node config và log |
| Tăng pool nhưng latency tệ hơn | DB CPU/lock I/O bão hòa | SQL plan, lock wait, DB telemetry |
| Validation query gây nhiều SQL | Tần suất test quá cao | testOnBorrow/testWhileIdle và traffic |
| JNDI global pool làm app khác timeout | Hai Context tranh connection | Global pool active/waiters, ownership |
| Secret rotate nhưng kết nối mới không mở | Pool/config vẫn dùng credential cũ | Secret version và restart/reinit scope |

Phải xác định lỗi xảy ra **trước borrow**, **trong transaction** hay **khi trả connection**, thay vì chỉ thay tham số max pool.

## 30. Chọn implementation theo bối cảnh

**Trường hợp 1 — WAR truyền thống trên Tomcat độc lập.** Nếu đội vận hành sở hữu cấu hình JNDI và muốn tách DB config khỏi WAR, cân nhắc **Tomcat DBCP 2** làm lựa chọn đầu tiên. Nếu tổ chức đã dùng Tomcat JDBC Pool và muốn interceptor/JMX cụ thể, giữ factory đó với đúng property.

**Trường hợp 2 — Spring Boot/Tomcat nhúng.** Khi Spring/framework tạo và quản lý DataSource, **HikariCP** thường phù hợp với hệ sinh thái, dependency injection và metrics. Không cố đưa JNDI vào chỉ vì Tomcat là web server.

**Trường hợp 3 — Nhiều WAR chung database.** Cân nhắc pool global với `ResourceLink` khi cần tiết kiệm connection và có thể chấp nhận coupling. Nếu SLA khác nhau hoặc cần cô lập noisy neighbor, chọn pool per Context.

**Trường hợp 4 — Database connection limit thấp.** Pool nhỏ vừa đủ, tối ưu SQL/transaction, tổng hợp limit trên cluster, và xem xét database proxy theo workload; đổi implementation không tự tạo thêm database capacity.

**Trường hợp 5 — Rolling/parallel deployment thường xuyên.** Chọn cấu trúc pool cho phép quan sát theo node/version, có headroom khi hai version chạy đồng thời và cleanup resource sau undeploy.

Quyết định tốt cần được chứng minh bằng benchmark có connection latency, SQL duration, DB pressure và failure tests, không chỉ số operations/second của pool ở điều kiện lý tưởng.

## 31. Bài lab 1: cấu hình và so sánh hai factory Tomcat

Thực hiện trên Tomcat staging cô lập với database test:

1. Chuẩn bị JDBC driver và đặt vào classpath factory có thể nhìn thấy.
2. Cấu hình `jdbc/Orders` bằng DBCP 2 với `maxTotal=8` và borrow wait ngắn.
3. Triển khai WAR nhỏ lookup `java:comp/env/jdbc/Orders`, query `SELECT 1`.
4. Quan sát active/idle/waiters, thời gian borrow, DB active connections.
5. Tạo một ít transaction có thời gian giữ connection có kiểm soát để thấy request chờ khi pool hết chỗ.
6. Đổi sang factory `org.apache.tomcat.jdbc.pool.DataSourceFactory`; chuyển `maxTotal` thành `maxActive` và `maxWaitMillis` thành `maxWait`.
7. Chạy lại test cùng driver, SQL, concurrency và timeout.
8. So sánh borrow latency p95/p99, error rate, memory, số physical connections và sự khác biệt của metrics.
9. Đảm bảo không có connection leak và ứng dụng shutdown dọn tài nguyên.
10. Khôi phục cấu hình, đóng resource và xóa dữ liệu lab.

Đừng quyết định pool “nhanh nhất” chỉ từ một lượt thử ngắn; mục tiêu là kiểm chứng **effective factory, property semantics và lifecycle**.

## 32. Bài lab 2: tính budget và xử lý failover

1. Dựng hai Tomcat staging nodes với mỗi node có pool nhỏ.
2. Ghi nhận số physical connection thực tế phía DB khi idle và dưới tải.
3. Mô phỏng triển khai song song hai WAR version nếu ứng dụng hỗ trợ; xác định có 2 pool per node hay một global pool.
4. Tính tổng connection maxima và kiểm tra giới hạn DB test.
5. Cố ý giữ connection lâu một cách **có giới hạn** ở endpoint test, quan sát active/waiters và acquisition timeout.
6. Kiểm tra khác biệt giữa leak thật và SQL/transaction chậm.
7. Restart DB test theo kịch bản được phép, quan sát validation, tạo connection mới và backoff.
8. Sửa cấu hình timeout/validation, chạy lại và kiểm tra cleanup.
9. Không đưa dữ liệu thật hoặc credential production vào lab.

Mỗi bài test cần giới hạn thời gian, concurrency và ngưỡng dừng sớm để tránh làm mất ổn định shared staging database.

## 33. Quy trình rollout cấu hình pool trong production

1. **Inventory:** xác nhận Tomcat/JDK version, factory, driver, URL JDBC, Context và scope.
2. **Ownership:** ai tạo pool, ai cấp secret, ai close, ai phụ trách metrics.
3. **Capacity:** tính tổng max connections qua node, WAR version, background job và database clients khác.
4. **Timeout policy:** borrow, connect, socket, statement, transaction và HTTP deadline.
5. **Validation:** chọn cơ chế kiểm tra stale connection có chi phí hợp lý.
6. **Staging:** test tải, long transaction, failover, secret rotation và undeploy/redeploy.
7. **Rollout từng node:** drain traffic, thay cấu hình/JAR theo scope, restart/redeploy đúng thành phần, kiểm tra readiness.
8. **Verify:** JNDI lookup, SQL smoke test, certificate verification, active/waiters, connection count.
9. **Observe:** so sánh p95/p99, errors, DB locks, CPU và connection creation sau release.
10. **Rollback:** giữ bản cấu hình/JAR/secret hợp lệ và biết thay đổi nào cần restart Tomcat.

Chỉnh `server.xml` hoặc thư viện Common ClassLoader có thể đòi restart instance; reload WAR không mặc định áp lại toàn bộ cấu hình container.

## 34. Checklist production

- [ ] Biết chính xác `DataSource` do **DBCP 2**, **Tomcat JDBC Pool**, **HikariCP** hay factory nào tạo.
- [ ] Không dùng `maxTotal`/`maxActive`/`maximumPoolSize` lẫn lộn giữa implementation.
- [ ] JNDI `<Resource>`, `resource-ref` và tên `java:comp/env/...` nhất quán.
- [ ] JDBC driver nằm trong classloader phù hợp với resource factory.
- [ ] Không có duplicate JDBC JAR gây xung đột khi redeploy.
- [ ] Credential/secret được quản lý bên ngoài source/WAR và quyền đọc tối thiểu.
- [ ] Database TLS, hostname/CA verification được cấu hình đúng driver.
- [ ] Pool max đã tính **tổng cluster và giai đoạn chạy song song nhiều WAR version**.
- [ ] Borrow wait timeout phù hợp HTTP deadline; socket/SQL/transaction timeout độc lập.
- [ ] Mọi Connection/Statement/ResultSet được đóng bằng try-with-resources.
- [ ] Không giữ Connection qua HttpSession, static cache, async task không cleanup.
- [ ] Container-owned pool không bị Servlet đóng nhầm; app-owned pool được close khi stop.
- [ ] Validation xử lý stale connections mà không tạo quá nhiều query thừa.
- [ ] Leak detection chỉ là tín hiệu; không tự động thu hồi transaction dài vô điều kiện.
- [ ] Metric active/idle/waiters, borrow time, SQL time, DB max_connections được giám sát.
- [ ] Failover/retry được kiểm thử và không gây connection storm.
- [ ] Có runbook thay credential, JAR/factory, deploy, rollback và shutdown.

## 35. Câu hỏi tự kiểm tra

1. Vì sao connection pool làm giảm latency tạo connection nhưng không tự giúp database xử lý SQL nhanh hơn?
2. JNDI và `javax.sql.DataSource` khác một pool implementation ở điểm nào?
3. Khi nào nên dùng container-managed DataSource so với HikariCP trong Spring Boot?
4. `maxTotal`, `maxActive` và `maximumPoolSize` thuộc những implementation nào?
5. Vì sao `Connection.close()` vẫn bắt buộc khi dùng pool?
6. Phân biệt `DataSource.close()` ở application-owned pool với `Connection.close()`.
7. Tại sao JNDI Resource factory cấp Common có thể không thấy JDBC driver chỉ nằm trong `WEB-INF/lib`?
8. `GlobalNamingResources` cùng `ResourceLink` thay đổi scope resource ra sao?
9. Có ba node và hai WAR version mỗi node, mỗi pool tối đa 12 connection: cần dự trù tối đa bao nhiêu connection?
10. Pool borrow wait timeout có giới hạn SQL execution time không?
11. Vì sao validation không thể bảo đảm connection sẽ sống tới cuối transaction?
12. Có thể phân biệt connection leak với SQL bị khóa bằng các metric nào?
13. Vì sao tăng pool max thường không giải quyết database lock contention?
14. Khi database vừa failover, cần tránh tạo connection storm như thế nào?
15. Chọn pool global cho hai WAR có thể tạo rủi ro noisy-neighbor nào?
16. Tại sao database-side pooler không tự thay thế hạn mức concurrency ở ứng dụng?

## 36. Kết luận

**Connection pool** là cơ chế tái sử dụng JDBC connections và giới hạn số connection được ứng dụng mượn đồng thời; **JNDI** là cơ chế đặt tên và tra cứu `DataSource`, không phải tên một implementation. Tomcat có thể quản lý **DBCP 2** hoặc **Tomcat JDBC Pool**, trong khi ứng dụng/framework có thể sở hữu **HikariCP** hoặc implementation khác. Lựa chọn đúng cần xác định **ai sở hữu pool, factory và JDBC driver nằm ở classloader nào, tên thuộc tính nào có hiệu lực, timeout nào áp dụng ở tầng nào**, và code có luôn trả connection đúng hạn hay không. Trong production, quan trọng nhất là tính **ngân sách kết nối trên tất cả node/WAR version**, giám sát active/waiters/borrow latency cùng sức khỏe database, và kiểm thử leak/failover/rollback trước khi thay cấu hình hoặc tăng kích thước pool.

