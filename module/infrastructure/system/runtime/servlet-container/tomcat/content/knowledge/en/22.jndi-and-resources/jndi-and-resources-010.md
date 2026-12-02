# Tách thông tin kết nối khỏi gói ứng dụng

## 1. Bài toán: cùng một WAR phải chạy ở nhiều môi trường

Một ứng dụng Java web trên Apache Tomcat có thể cần PostgreSQL, MySQL, hệ thống gửi thư, dịch vụ xác thực hoặc những tài nguyên bên ngoài. Địa chỉ kết nối, tên người dùng, mật khẩu, giới hạn pool và chứng thư tin cậy thường khác nhau giữa local, staging và production.

Nếu đặt tất cả thông tin này trong mã Java hoặc trong file cấu hình đi cùng WAR, mỗi lần đổi database lại phải sửa, build và triển khai lại artifact. Điều đó làm mã nghiệp vụ bị gắn chặt với hạ tầng và tăng khả năng rò rỉ thông tin kết nối.

Ví dụ phản diện:

~~~java
// KHÔNG dùng trong production: cấu hình môi trường hardcoded.
Connection connection = DriverManager.getConnection(
    "jdbc:postgresql://db-prod.internal:5432/orders",
    "orders_admin",
    "plain-text-password");
~~~

Các hậu quả:

- Credential có thể bị lưu trong Git, WAR, image container, artifact repository hoặc bản sao dự phòng.
- Một bản WAR cho staging có thể vô tình mang URL hoặc tài khoản production.
- Rotation mật khẩu trở thành một lần phát hành mã ứng dụng.
- Không rõ ai chịu trách nhiệm quản lý pool, timeout, quyền database.
- Code có thể tạo connection mới trên từng request, làm database quá tải.
- Khó chứng minh chính xác bản đã kiểm thử chính là bản đang chạy production.

**Mục tiêu:** để mã chỉ biết một **tên tài nguyên logic**, còn Tomcat và môi trường runtime chịu trách nhiệm cấu hình kết nối. Với datasource JDBC, hợp đồng thường là `java:comp/env/jdbc/Orders` và kiểu chuẩn `javax.sql.DataSource`.

Đây là một phần trong kiến trúc vận hành Tomcat: JNDI, Context, classloader, Connector, vòng đời WAR và chính sách bảo mật phải phối hợp để ứng dụng có thể chạy với cấu hình đúng mà không cần sửa code.

## 2. Tách ba trách nhiệm thay vì chỉ chuyển password sang XML

~~~text
              Application source / orders.war
               - SQL và logic nghiệp vụ
               - JNDI name jdbc/Orders
                            |
                            | lookup
                            v
               Tomcat Context Resource
               - DataSource factory
               - Driver, URL, pool settings
                            |
                            | resolved configuration
                            v
             Runtime configuration + secret
               - dev / staging / prod
               - user, password, TLS trust
                            |
                            v
                  Database endpoint
~~~

| Thành phần | Nội dung | Người quản lý |
|---|---|---|
| WAR bất biến | Logic, interface, tên JNDI, resource-ref | Nhóm phát triển |
| Tomcat Context | Định nghĩa Resource, factory, JDBC URL, pool policy | Nhóm nền tảng/vận hành |
| Nguồn secret | Credential, certificate và tham chiếu bí mật | Nền tảng/IAM/Security |
| Database | Quyền truy cập, schema, connection limit, TLS | DBA/đội dữ liệu |

Chuyển mật khẩu từ Java sang `conf/Catalina/localhost/orders.xml` rồi commit cả file XML chứa password vào Git **chưa đạt yêu cầu bảo mật**. Tách biệt triển khai phải đi cùng least privilege, phân phối secret có kiểm soát, audit và chính sách lưu trữ.

## 3. JNDI trên Tomcat thực hiện việc gì?

**Java Naming and Directory Interface (JNDI)** là API đặt tên và tra cứu tài nguyên. Tomcat cung cấp một **naming context** cho web application. Ứng dụng có thể tra cứu tài nguyên đã cấu hình mà không cần biết cách nó được tạo.

Tên ví dụ:

~~~text
java:comp/env/jdbc/Orders
|-------------| |---------|
  namespace     logical name
  component
~~~

- `java:comp/env` là namespace môi trường của component.
- `jdbc/Orders` là tên logic do ứng dụng và đội vận hành thống nhất.
- Đối tượng được trả về có thể là `javax.sql.DataSource` do Tomcat quản lý.
- Mỗi web application có naming context và vòng đời riêng theo cơ chế container.

Đây thường là lookup **cục bộ trong Tomcat/JVM**. Nó không có nghĩa đang gọi một JNDI LDAP/RMI server bên ngoài. Nếu ứng dụng chủ động dùng remote JNDI hoặc directory service, đó là một ranh giới và mô hình đe dọa riêng.

Ví dụ:

~~~text
Tomcat Host
├── /orders
│    └── java:comp/env/jdbc/Orders -> PostgreSQL orders
└── /reports
     └── java:comp/env/jdbc/Reports -> Read-only reporting DB
~~~

Ứng dụng không nên cho client tự cung cấp tên JNDI tùy ý để lookup. Tên Resource cần là hằng số hoặc nằm trong cấu hình tin cậy, tránh biến user input thành đường truy cập tài nguyên tùy ý.

## 4. Hợp đồng ổn định giữa WAR và môi trường

Cùng một WAR có thể dùng tên `jdbc/Orders` ở nhiều nơi:

| Môi trường | Tên trong mã | Tài nguyên thực |
|---|---|---|
| Local | `jdbc/Orders` | Database giả/test trên local |
| CI | `jdbc/Orders` | DB kiểm thử tạm trong pipeline |
| Staging | `jdbc/Orders` | Database staging, credential riêng |
| Production | `jdbc/Orders` | Database production nội bộ, credential tối thiểu |

Ứng dụng chỉ cần biết:

~~~text
Name: java:comp/env/jdbc/Orders
Type: javax.sql.DataSource
Contract: connection tới database orders được cấp quyền phù hợp
Failure policy: không có resource => fail startup / NOT_READY
~~~

Không dùng “fallback sang DB production” khi local thiếu Resource, hoặc fallback sang một URL hardcoded khi JNDI lỗi. Cách đó có thể khiến thao tác test ghi nhầm vào dữ liệu thật.

**Artifact bất biến** nghĩa là WAR được xây dựng một lần và được triển khai bằng cùng digest/checksum sang các môi trường, trong khi cấu hình runtime thay đổi theo chính sách đã được kiểm duyệt.

## 5. Cấu hình Resource nằm ở đâu?

Những vị trí quan trọng trong Tomcat:

| Nơi cấu hình | Phạm vi | Tác động |
|---|---|---|
| `META-INF/context.xml` bên trong WAR | Cấu hình Context đóng gói | Không nên chứa secret production |
| `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` | Context `/orders` trên Host `localhost` | Thường phù hợp để tách khỏi WAR |
| `$CATALINA_BASE/conf/context.xml` | Cấu hình mặc định áp dụng cho nhiều Context | Cẩn thận tránh lan Resource không cần thiết |
| `server.xml` / `GlobalNamingResources` | Resource phạm vi Server | Cần ResourceLink vào Context nếu muốn webapp dùng |
| `server.xml` / Context trực tiếp | Cấu hình Context tĩnh | Thường khó quản lý redeploy linh hoạt |

Tên Engine/Host trong đường dẫn `conf/Catalina/localhost` là ví dụ. Nếu Host thực có tên `shop.example.com` hoặc Engine không phải Catalina, đường dẫn configBase có thể khác.

Một máy cũng có thể chạy nhiều Tomcat instance: `CATALINA_HOME` là cài đặt chung, còn `CATALINA_BASE` là nơi chứa cấu hình, log, webapps và work của instance. Khi thay URL datasource, phải chỉnh **đúng CATALINA_BASE của tiến trình đang chạy**.

## 6. Bố cục một WAR, hai instance khác cấu hình

~~~text
Artifact repository:
  orders-1.6.0.war       # Đã kiểm thử, ghi checksum

Staging CATALINA_BASE:
  conf/Catalina/localhost/orders.xml
  webapps/orders.war     # Đúng bytes của orders-1.6.0.war
  lib/postgresql-xx.jar

Production CATALINA_BASE:
  conf/Catalina/localhost/orders.xml
  webapps/orders.war     # Cùng artifact checksum
  lib/postgresql-xx.jar

Trong orders.war:
  WEB-INF/web.xml        # Chỉ có resource-ref
  WEB-INF/classes/
  WEB-INF/lib/          # Không chứa password production
~~~

Descriptor ngoài `orders.xml` mô tả Context `/orders` theo quy ước tên của Host. Một file `orders.war` và một descriptor `orders.xml` cùng tên có thể là các thành phần của cùng một Context, không nhất thiết là hai ứng dụng.

Tuy nhiên, nếu descriptor chỉ đến WAR khác tên hoặc WAR nằm trong `appBase` nhưng cũng được Host tự quét như một Context khác, có thể xảy ra double deployment. Cần thống nhất `docBase` và nguồn triển khai có thẩm quyền.

## 7. Khai báo JNDI DataSource trong Context XML

Ví dụ `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` với Tomcat DBCP 2:

~~~xml
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db-orders.internal.example:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        initialSize="2"
        maxTotal="30"
        maxIdle="10"
        minIdle="2"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        validationQueryTimeout="3" />
</Context>
~~~

**Chú ý:** `${ORDERS_DB_USER}` và `${ORDERS_DB_PASSWORD}` là placeholder. Chúng chỉ được giải quyết thành giá trị khi Tomcat đã có property source/configuration integration phù hợp. Nếu không có cơ chế đó, factory có thể nhận nguyên chuỗi placeholder và kết nối sẽ thất bại.

Giải thích:

- `name`: tên ứng dụng dùng dưới `java:comp/env`.
- `auth="Container"`: container chịu trách nhiệm thông tin xác thực resource.
- `type`: interface `javax.sql.DataSource` của Java SE.
- `factory`: Tomcat DBCP 2 BasicDataSourceFactory.
- `driverClassName`: JDBC driver PostgreSQL.
- `url`, `username`, `password`: thông tin kết nối được cấu hình theo môi trường.
- `maxTotal`, `maxIdle`, `minIdle`: chính sách giới hạn và duy trì pool.
- `maxWaitMillis`: giới hạn đợi mượn connection.
- `validationQuery`/`testOnBorrow`: xác nhận connection còn khả dụng, có overhead.

Đây là **mẫu cho factory DBCP 2**, không phải cấu hình phổ quát cho mọi JDBC pool. Nếu chọn Tomcat JDBC Pool, HikariCP hoặc factory khác, cần dùng đúng thuộc tính, factory, classloader và phiên bản tương thích.

## 8. Khai báo hợp đồng resource-ref trong web.xml

WAR có thể mô tả Resource cần dùng mà không chứa thông tin môi trường:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <resource-ref>
        <description>Orders application datasource</description>
        <res-ref-name>jdbc/Orders</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
~~~

Ví dụ dùng Jakarta Servlet 6.0 phù hợp với một số nhánh Tomcat hiện đại, như Tomcat 10.1. Với Tomcat 9 cần chọn schema `web.xml` và namespace của Servlet API đúng thế hệ.

**Điểm dễ nhầm:** Sau khi chuyển từ Tomcat 9 sang Tomcat 10+, Servlet API chuyển từ `javax.servlet.*` sang `jakarta.servlet.*`, nhưng JDBC DataSource vẫn có tên `javax.sql.DataSource` vì `javax.sql` thuộc **Java SE**, không phải Jakarta Servlet API. Không đổi thành `jakarta.sql.DataSource`.

`resource-ref` là hợp đồng của WAR; Tomcat vẫn phải có Resource/ResourceLink thực tế. Nếu chỉ thêm khai báo này trong WAR mà thiếu cấu hình container, `InitialContext.lookup()` có thể ném `NameNotFoundException`.

## 9. Tra cứu DataSource bằng InitialContext

Ví dụ một helper chỉ chứa tên JNDI:

~~~java
package com.example.orders;

import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class DataSources {
    private DataSources() {}

    public static DataSource orders() throws NamingException {
        Context naming = new InitialContext();
        return (DataSource) naming.lookup("java:comp/env/jdbc/Orders");
    }
}
~~~

Không có URL DB, username hay password trong Java. Cùng đoạn code chạy ở staging và production nếu runtime cung cấp đúng tài nguyên.

Nhiều ứng dụng lookup một lần khi component khởi tạo và giữ tham chiếu `DataSource`, thay vì lookup lặp lại trên từng câu SQL. `DataSource` là abstraction có thể được chia sẻ để **mượn connection** trong nhiều request; không giữ một `Connection` dùng chung giữa các thread.

Một lỗi phổ biến là dùng lookup `jdbc/Orders` từ root JNDI thay vì `java:comp/env/jdbc/Orders`. Với naming context của webapp Tomcat, tên đầy đủ thường là lựa chọn dễ kiểm tra nhất.

## 10. @Resource injection có thể thay thế lookup thủ công

Trong component do container hỗ trợ injection, ví dụ Servlet:

~~~java
package com.example.orders.web;

import jakarta.annotation.Resource;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import javax.sql.DataSource;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {

    @Resource(name = "jdbc/Orders")
    private DataSource ordersDataSource;

    @Override
    public void init() throws ServletException {
        if (ordersDataSource == null) {
            throw new ServletException("Missing jdbc/Orders");
        }
    }
}
~~~

Các import `jakarta.servlet.*`/`jakarta.annotation.*` phải tương thích với thế hệ Tomcat/Jakarta đang dùng; `javax.sql.DataSource` vẫn giữ nguyên. Điều kiện annotation scanning/injection cần được đảm bảo theo deployment configuration.

Injection **không tự động xảy ra với mọi object được tạo bằng `new`** trong code nghiệp vụ. Nếu service/repository do framework quản lý, chuyển DataSource qua dependency injection của framework hoặc constructor của component đó.

Khi DataSource là dependency bắt buộc, fail startup hoặc readiness NOT_READY là cách phản ứng an toàn hơn so với âm thầm kết nối vào database fallback.

## 11. Mượn và trả connection đúng cách

Khi đã có DataSource, hãy mượn connection trong một đơn vị xử lý có giới hạn:

~~~java
package com.example.orders;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderQueries {
    private final DataSource dataSource;

    public OrderQueries(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws SQLException {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                return result.next();
            }
        }
    }
}
~~~

`try-with-resources` bảo đảm đóng `ResultSet`, `PreparedStatement` và `Connection` khi thoát scope. Trong pool, `Connection.close()` thường **trả logical connection về pool** thay vì ngay lập tức đóng TCP socket.

Không để `Connection` trong `HttpSession`, static field dùng chung, WebSocket Session hoặc một biến sống cùng JVM nhưng không có lifecycle cụ thể. Mỗi request/transaction nên mượn và trả connection theo một ranh giới rõ ràng.

Với transaction thủ công, phải commit/rollback đúng và xử lý exception. Nếu dùng framework transaction, để framework quản lý phạm vi connection theo contract của nó; không tự đóng một connection do framework đang sở hữu.

## 12. Connection pool là một nguồn tài nguyên giới hạn

Tạo connection JDBC mới cần thiết lập mạng và authentication, có thể thêm TLS handshake. Pool tái sử dụng connection và giới hạn số lượng connection đồng thời:

~~~text
Tomcat HTTP threads
  request A ----+
  request B ----+----> DataSource Pool (maxTotal = 30)
  request C ----+             |
  request D ----+             +--> Existing DB connections
                              |
                       Requests khác chờ
                       tới maxWaitMillis
~~~

| Tham số DBCP 2 | Ý nghĩa khái quát | Rủi ro nếu chọn sai |
|---|---|---|
| `maxTotal` | Tổng số connection có thể hoạt động trong pool | Quá lớn làm DB quá tải; quá nhỏ tăng queue |
| `initialSize` | Số connection khởi tạo ban đầu | Quá lớn làm startup chậm, tăng tải DB |
| `minIdle` | Số connection idle tối thiểu theo policy | Giữ tài nguyên không cần thiết |
| `maxIdle` | Số idle tối đa theo policy | Chiếm tài nguyên DB khi ít traffic |
| `maxWaitMillis` | Chờ tối đa để borrow connection | Nếu vô hạn, request có thể treo lâu |
| `testOnBorrow` | Kiểm tra connection trước khi giao | Thêm overhead cho mỗi borrow |
| `validationQuery` | Câu SQL xác minh connection | Query không phù hợp gây lỗi hoặc chậm |

Pool không làm database có năng lực vô hạn. Nếu thêm thread HTTP mà không tăng năng lực DB hoặc sửa truy vấn chậm, số request đợi mượn connection vẫn có thể tăng.

## 13. Phải tính giới hạn pool cho cả cluster

Giả sử chạy 6 Tomcat node, mỗi node `maxTotal=30`:

~~~text
6 instances × 30 connections = 180 potential connections
~~~

Nếu khi rolling update xuất hiện thêm một node mới mà node cũ chưa dừng:

~~~text
7 concurrent instances × 30 = 210 potential connections
~~~

Chưa tính các pool của Context khác, background workers, migration, jobs, admin/backup và dịch vụ khác.

Cần đối chiếu tổng giới hạn tối đa với `max_connections` hoặc hạn mức tương ứng của database, cùng ngân sách dự phòng. Một công thức gần đúng:

~~~text
Maximum potential DB connections
  = SUM(pool maxTotal across all active app instances)
    + background/job pools
    + other services
    + admin and maintenance headroom
~~~

Không nên chọn `maxTotal` chỉ theo số HTTP threads. Nhiều request không cần database, trong khi một số tác vụ nền có thể giữ connection lâu. Cần đo active/idle/borrow wait, query latency, lock contention và khả năng của DB để sizing.

## 14. Timeout và validation: kiểm soát bão hòa

Các timeout không thay thế nhau:

| Loại | Bảo vệ bước nào |
|---|---|
| JDBC connect timeout | Kết nối socket/thiết lập kết nối tới DB |
| JDBC socket/read timeout | Đọc dữ liệu hoặc chờ phản hồi từ DB |
| DBCP `maxWaitMillis` | Mượn connection từ pool khi hết capacity |
| Query/statement timeout | Giới hạn câu SQL chạy quá lâu |
| Validation timeout | Tránh test connection vô hạn |
| HTTP proxy/request timeout | Giới hạn thời gian phản hồi ở tầng web |

`testOnBorrow=true` có thể giúp phát hiện connection stale nhưng làm tăng chi phí validation. Tùy workload, có thể áp dụng validation khi idle và chính sách eviction phù hợp. Không tắt validation mù quáng nếu database/network thường đóng idle connection.

Các tham số cụ thể của driver và pool khác nhau. Không copy `maxWaitMillis` của DBCP 2 vào một factory không hỗ trợ hoặc hiểu sai đơn vị thời gian.

Khi pool bão hòa, cần đo nguyên nhân: câu SQL chậm, transaction dài, network lỗi, connection leak hay maxTotal thực sự quá nhỏ. Tăng pool size vô hạn thường chỉ chuyển nút nghẽn sang database.

## 15. JDBC driver và classloader của Tomcat

Resource JNDI do Tomcat tạo có thể dùng factory thuộc **common/container classloader**. JDBC driver phải được nhìn thấy bởi classloader thực thi factory đó.

Một layout thường gặp:

~~~text
$CATALINA_BASE/
├── conf/Catalina/localhost/orders.xml
├── lib/
│   └── postgresql-xx.y.z.jar
├── webapps/
│   └── orders.war
└── logs/
~~~

Trong nhiều cấu hình Tomcat DBCP, đặt JDBC driver tại `$CATALINA_BASE/lib` hoặc vị trí common lib được Tomcat cấu hình là cách phù hợp. Chỉ để driver trong `WEB-INF/lib` **không bảo đảm** pool factory ở common loader có thể nạp nó.

Tuy nhiên, driver trong common lib có ảnh hưởng giữa các Context:

- Nâng driver có thể ảnh hưởng nhiều ứng dụng dùng chung.
- Một số ứng dụng cần driver version khác.
- Có thể cần restart để classloader nạp bản mới.
- Driver có thể đăng ký với `DriverManager` và cần cleanup theo lifecycle.

Chọn vị trí driver theo factory/classloader thực tế. Không đóng trùng nhiều phiên bản driver trong common lib và WAR một cách tùy tiện.

## 16. Tomcat DBCP 2 và Tomcat JDBC Pool không giống nhau

| Nội dung | Tomcat DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Factory minh họa | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| Interface ứng dụng | `javax.sql.DataSource` | `javax.sql.DataSource` |
| Giới hạn pool điển hình | `maxTotal` | `maxActive` |
| Chờ mượn connection | `maxWaitMillis` | `maxWait` |
| Các chính sách validation/eviction | Theo DBCP 2 | Theo Tomcat JDBC Pool |

Tên thuộc tính và hành vi phụ thuộc bản pool; bảng chỉ giúp tránh nhầm các tham số phổ biến. Không chỉ thay `factory` trong XML mà giữ nguyên bộ tham số cũ rồi giả định mọi thiết lập đều có tác dụng.

Nếu ứng dụng dùng HikariCP qua framework, có thể chọn quản lý pool trong framework thay cho container JNDI. Đó là quyết định kiến trúc riêng; không tạo **pool chồng pool** mà không hiểu vòng đời và connection budget.

## 17. Cấu hình không phải bí mật được mã hóa

Ví dụ **không phù hợp để đưa vào Git**:

~~~xml
<Resource name="jdbc/Orders"
          auth="Container"
          type="javax.sql.DataSource"
          username="orders_admin"
          password="production-password-in-git" />
~~~

Dù resource không còn nằm trong WAR, credential vẫn bị lộ nếu XML được commit, đưa vào ticket, log hoặc bản sao không bảo vệ.

Một thiết kế đúng cần:

1. Mã và WAR không chứa secret.
2. File Context không chứa secret rõ trong nguồn version control.
3. Runtime có cơ chế giải quyết tham chiếu tới secret đã được kiểm duyệt.
4. User chạy Tomcat chỉ đọc được secret thực sự cần.
5. Log và diagnostic không in password hoặc toàn bộ environment.
6. Có quy trình rotation và thu hồi credential cũ.
7. Backup, artifact và crash dump được quản lý theo mức độ nhạy cảm.

**JNDI giải quyết abstraction của tài nguyên, không mã hóa password.** Secret store và least privilege là lớp bảo vệ riêng.

## 18. Property replacement trong Context XML

Tomcat hỗ trợ property replacement trong cấu hình XML tùy các property source được bật. Một số bản Tomcat cung cấp `org.apache.tomcat.util.digester.EnvironmentPropertySource` để lấy giá trị từ environment variables khi được cấu hình bằng system property `org.apache.tomcat.util.digester.PROPERTY_SOURCE`.

Ví dụ Resource sử dụng placeholder:

~~~xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="${ORDERS_DB_URL}"
              username="${ORDERS_DB_USER}"
              password="${ORDERS_DB_PASSWORD}"
              maxTotal="30" />
</Context>
~~~

Trong một setup hỗ trợ EnvironmentPropertySource, cấu hình JVM startup có thể chứa:

~~~text
-Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource
~~~

**Điều kiện:** phải kiểm tra class property source, syntax và thứ tự nguồn trên phiên bản Tomcat thực tế. Chỉ đặt một biến môi trường `ORDERS_DB_PASSWORD` không bảo đảm Tomcat sẽ tự giải chuỗi placeholder nếu chưa bật cơ chế tương ứng.

Các phương thức truyền secret đều có rủi ro:

- Đặt password trực tiếp trong `-Dorders.db.password=...` có thể để lộ qua command line/process listing.
- Environment variable có thể bị đọc qua quyền process hoặc diagnostic.
- File secret có thể lộ nếu permission, mount hoặc backup sai.
- Cơ chế secret manager vẫn cần xác thực, phân quyền và audit.

Không xem một cách phân phối đơn lẻ là an toàn tuyệt đối. Với môi trường có yêu cầu đặc biệt, dùng tích hợp secret manager/property source đã được tổ chức rà soát.

## 19. Mount file secret có nghĩa gì?

Một mô hình khác là dùng secret file mount:

~~~text
Secret manager / platform
           |
           v
/run/secrets/orders-db-password
           |
           v
Approved property-source integration
           |
           v
Tomcat Resource -> DataSource -> Database
~~~

Lưu ý quan trọng: nếu cấu hình XML là `password="/run/secrets/orders-db-password"`, Tomcat DBCP thông thường có thể xem đó là **chuỗi password literal**, không tự đọc nội dung file. Cần một cơ chế thực sự hỗ trợ file secret hoặc một bước bootstrap an toàn do nền tảng kiểm soát.

File secret phải có quyền đọc tối thiểu, không nằm dưới document root, không được xuất ra log hoặc image build. Khi secret file được cập nhật, một pool đã tạo không nhất thiết tự đổi credential; cần xác minh vòng đời cấu hình và factory.

Không dùng chmod 777 để “sửa” lỗi permission. Tránh copy secret vào thư mục web application có thể bị truy cập qua HTTP.

## 20. GlobalNamingResources và ResourceLink

Nếu có lý do chia sẻ một datasource giữa nhiều Context, Tomcat hỗ trợ khai báo ở `GlobalNamingResources` rồi liên kết vào naming context của ứng dụng.

Ví dụ ở `server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource
        name="jdbc/OrdersShared"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${ORDERS_DB_URL}"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30" />
</GlobalNamingResources>
~~~

Context được phép liên kết:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/Orders"
        global="jdbc/OrdersShared"
        type="javax.sql.DataSource" />
</Context>
~~~

Ứng dụng vẫn lookup `java:comp/env/jdbc/Orders`, không cần biết tên global. Cách này có thể giảm lặp cấu hình, nhưng cũng làm tăng coupling:

- Nhiều Context có thể dùng chung một pool và một quyền DB.
- Một thay đổi resource có thể ảnh hưởng nhiều ứng dụng.
- Một ứng dụng bị lỗi query/pool exhaustion có thể ảnh hưởng ứng dụng khác.
- Chia sẻ credential có thể vi phạm nguyên tắc least privilege.

Không chia sẻ global resource chỉ vì tiện. Nếu ứng dụng có mức tin cậy khác nhau, nên tách pool, DB account hoặc Tomcat instance tùy yêu cầu.

## 21. Local Context Resource và Global Resource khác nhau

~~~text
Tomcat Server
  GlobalNamingResources
    jdbc/Shared -> global pool
          |
          +-- ResourceLink in /orders
          +-- ResourceLink in /reports

  Context /billing
    jdbc/Billing -> dedicated pool

  Context /admin
    jdbc/Admin -> separate privileges
~~~

Lựa chọn phạm vi tài nguyên cần đi theo nhiệm vụ:

| Trường hợp | Mô hình có thể phù hợp |
|---|---|
| Một ứng dụng với quyền DB riêng | Resource tại Context |
| Nhiều ứng dụng thực sự dùng chung quyền và capacity | Global Resource + ResourceLink có kiểm soát |
| Ứng dụng không tin cậy nhau | Tách Context/pool/credential; có thể tách JVM/Pod |
| Cấu hình môi trường chung nhưng khác secret | Template config và secret reference riêng |

JNDI Resource không tự tạo sandbox tuyệt đối. Nhiều webapp chạy cùng JVM chia sẻ một số lớp hạ tầng và có rủi ro lan truyền khi một app bị chiếm quyền ở mức process. Không dùng ResourceLink như thay thế cho biện pháp cô lập workloads nhạy cảm.

## 22. META-INF/context.xml và descriptor bên ngoài

Một WAR có thể chứa `META-INF/context.xml` trong khi Tomcat có descriptor khác ở `conf/Catalina/localhost/orders.xml`:

~~~text
webapps/orders.war
  META-INF/context.xml

conf/Catalina/localhost/orders.xml
~~~

Tomcat có các chính sách Host như `deployXML`, `copyXML` và quy tắc xử lý descriptor/Context. Trong một số cấu hình, descriptor bên ngoài đã được sao chép từ WAR trước đó và tiếp tục có hiệu lực sau khi WAR mới được đưa vào.

Khi thấy ứng dụng vẫn kết nối URL cũ:

1. Xác nhận đúng instance và `CATALINA_BASE`.
2. Kiểm tra Context descriptor bên ngoài.
3. Đọc `META-INF/context.xml` của WAR hiện có nếu cần.
4. Xem `deployXML`/`copyXML` và log triển khai của Host.
5. Đối chiếu Resource đang có hiệu lực, không chỉ file source.
6. Có kế hoạch thay đổi Context và lifecycle, không xóa XML tùy tiện.

Không đóng secret production vào `META-INF/context.xml`, vì toàn bộ người tải artifact có thể đọc được. Với descriptor ngoài chỉ rõ `docBase`, tránh để cùng WAR bị Host autoDeploy phát hiện thêm một lần không chủ đích.

## 23. Đổi cấu hình không đồng nghĩa ứng dụng tự đổi kết nối

Tách URL/password khỏi WAR giúp không phải **rebuild** mã khi đổi cấu hình. Tuy nhiên, pool đã khởi tạo không tự động đọc lại mọi secret/URL.

| Thay đổi | Build WAR mới? | Lifecycle cần đánh giá |
|---|---|---|
| Đổi password ở secret manager | Không | Reload config/tái tạo pool hoặc restart phù hợp |
| Đổi JDBC URL của Resource | Không | Context reload/redeploy hoặc restart theo policy |
| Đổi maxTotal | Không | Phụ thuộc pool có cho chỉnh live không |
| Đổi JDBC driver JAR | Không nhất thiết | Thường cần reload classloader/restart theo vị trí lib |
| Đổi tên JNDI trong Java | Có | Phải sửa cả contract WAR và Resource |
| Đổi từ local sang global ResourceLink | Không nếu tên logic giữ nguyên | Áp dụng config container và xác minh |
| Nâng database schema | Không nhất thiết | Cần migration và compatibility riêng |

Với `autoDeploy=true`, sửa file configBase có thể gây redeploy. Khi app có session hoặc WebSocket sống lâu, sự kiện đó có thể làm gián đoạn request. Trên production, dùng rolling update/drain khi phù hợp và kiểm tra health/readiness trước khi đưa node vào pool.

Đừng sửa một XML trên máy rồi tuyên bố đã rotate secret nếu pool/JVM vẫn dùng credential cũ.

## 24. Credential rotation đúng thứ tự

Một quy trình rotation có thể gồm:

1. Kiểm kê node, pool, database account và quyền.
2. Chuẩn bị credential mới bằng cơ chế được DBA/IAM hỗ trợ.
3. Nếu nền tảng cho phép, có giai đoạn hai account/credential đồng thời hợp lệ với quyền phù hợp.
4. Cập nhật secret reference ở một node canary.
5. Tạo lại pool/redeploy hoặc restart đúng lifecycle.
6. Test borrow connection, câu truy vấn thực và lỗi authentication.
7. Đưa canary READY, tiếp tục rolling update từng node.
8. Quan sát connection count và các connection còn dùng credential cũ.
9. Thu hồi credential cũ sau khi bảo đảm không còn service cần sử dụng.
10. Ghi audit và hoàn tất rollback plan.

Không thu hồi password cũ trước khi mọi node đã cập nhật; connection đang mở có thể chưa yêu cầu reauthentication nhưng connection mới sẽ lỗi.

Nếu DB không hỗ trợ hai credential song song cho cùng account, cần chọn chiến lược cutover khác và đánh giá downtime. Không cam kết zero-downtime rotation chỉ vì dùng JNDI.

## 25. TLS giữa Tomcat và database

JNDI không mã hóa kênh JDBC. Phải cấu hình transport security theo driver/database:

~~~text
Tomcat -> JDBC driver -> TLS connection -> Database
                               |
                          verify CA/SAN
                          verify hostname
~~~

Ví dụ URL PostgreSQL khi driver hỗ trợ:

~~~text
jdbc:postgresql://db-orders.internal.example:5432/orders?sslmode=verify-full
~~~

Đây không phải cấu hình đầy đủ; phải cung cấp trust material phù hợp và certificate của database phải có hostname đúng. Các driver khác có option TLS riêng.

Không sửa lỗi CA/hostname bằng cách tắt certificate verification trên production. Kiểm tra truststore/CA, SAN, thời hạn certificate và DNS endpoint.

Mạng backend cũng cần firewall/security group để chỉ cho phép Tomcat đến database được phê duyệt, và DB account phải có quyền SQL tối thiểu. TLS, network ACL và database authorization giải quyết những ranh giới khác nhau.

## 26. Docker/Kubernetes: cùng image, cấu hình runtime riêng

Mô hình điển hình:

~~~text
Approved image: Tomcat + orders.war + JDBC driver
           |
           +--- dev deployment + dev Config/Secret
           |
           +--- staging deployment + staging Config/Secret
           |
           +--- prod deployment + prod Config/Secret
~~~

Các nguyên tắc:

- Image/WAR không chứa password production.
- Context descriptor có thể được mount vào đúng `CATALINA_BASE/conf/...`.
- Secret được phân phối qua cơ chế nền tảng được phép.
- Property source/entrypoint có trách nhiệm resolve secret cho Resource.
- Readiness chỉ READY khi DataSource thiết yếu dùng được.
- Thay secret phải kích hoạt lifecycle phù hợp; không giả định live reload.

Fragment Kubernetes minh họa mount:

~~~yaml
volumeMounts:
  - name: orders-context
    mountPath: /usr/local/tomcat/conf/Catalina/localhost/orders.xml
    subPath: orders.xml
    readOnly: true
  - name: orders-secret
    mountPath: /run/secrets/orders
    readOnly: true
~~~

Đây không phải Pod/Deployment đầy đủ. Volume, secret source, ServiceAccount, security context và cơ chế property lookup còn phải được thiết kế. Đường `/usr/local/tomcat` là ví dụ cho một image có CATALINA_BASE phù hợp; không áp dụng nguyên xi lên mọi image.

Mount Secret không tự làm Tomcat mở file để đọc password. Phải có integration được kiểm thử; đồng thời kiểm tra cách Kubernetes cập nhật volume/subPath và hành vi restart khi config đổi.

## 27. Observability: cần theo dõi điều gì?

| Tín hiệu | Mục đích |
|---|---|
| Active/idle connections | Pool có đủ capacity không? |
| Waiters và borrow wait time | Có request bị kẹt đợi connection? |
| Connection create/auth failures | Có lỗi credential rotation hoặc DB availability? |
| Validation failures | Có kết nối stale hoặc network timeout? |
| Query latency/timeout | Nút nghẽn nằm ở SQL hay pool? |
| Database max connections/locks | DB có quá tải hoặc deadlock? |
| Resource creation errors | Factory, driver, property hoặc Context lỗi |
| Context redeploy/restart | Lỗi có trùng thời điểm cập nhật config? |
| Secret access/rotation events | Có thay credential ngoài kế hoạch? |

Tomcat/JDBC pool có thể cung cấp MBean/JMX tùy factory và config; exporter cần đặt ở kênh quản trị/metrics bảo vệ. Không mở JMX công khai chỉ để thu thập pool metrics.

Không ghi password, token, raw JDBC URL chứa secret, Session cookie hay toàn bộ environment vào log. Nên ghi tên resource logic, loại lỗi, thời điểm, node và correlation ID đã được phê duyệt.

Cần tách lỗi cấu hình cố định (Resource thiếu, driver class không tồn tại) với DB tạm thời down: chúng có thể đều khiến readiness NOT_READY nhưng runbook xử lý khác nhau.

## 28. Bảng chẩn đoán lỗi JNDI/Resource

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| `NameNotFoundException` | Sai name, thiếu Resource/ResourceLink hoặc nhầm Context | `java:comp/env/jdbc/Orders` và descriptor đúng |
| `ClassCastException` | Resource type/factory không đúng hoặc classloader conflict | `javax.sql.DataSource` và pool factory |
| `ClassNotFoundException: org.postgresql.Driver` | Driver không nhìn thấy bởi classloader của factory | `$CATALINA_BASE/lib` và version JDBC |
| Pool không tạo connection | URL, DNS, firewall, credentials hoặc DB lỗi | JDBC errors, network, DB auth |
| XML còn chuỗi `${...}` | Property source chưa bật hoặc tên biến sai | Startup config và property integration |
| `too many connections` | Tổng pool across nodes quá cao | Tính maxTotal toàn cluster và headroom |
| Borrow timeout | Pool exhaustion, transaction dài hoặc connection leak | Waiters, active/idle, query latency |
| Query `permission denied` | Tài khoản DB thiếu quyền | Kiểm tra GRANT theo schema |
| TLS handshake DB lỗi | Trust CA/SAN/hostname sai | Driver TLS policy và certificate |
| Staging OK, production FAIL | ConfigBase, secret, driver, network khác | So sánh manifest không lộ secret |
| Đổi secret nhưng vẫn password cũ | Pool chưa đọc lại config | Kiểm tra lifecycle và rotation |
| WAR mới vẫn dùng URL cũ | Descriptor ngoài hoặc copyXML có hiệu lực | ConfigBase, HostConfig log |
| Rò rỉ connection | Không close hoặc transaction giữ lâu | try-with-resources, monitor pool |
| Nâng Tomcat rồi driver lỗi | Driver/JDK/classloader không tương thích | Driver support matrix |
| Resource lộ cho Context không liên quan | Global config quá rộng hoặc ResourceLink sai | Rà soát scope và quyền |

Trình tự điều tra: **instance → Context → JNDI name → Resource/factory → driver classpath → secret resolution → network/TLS → database auth → pool/SQL**. Không hardcode credential vào source chỉ để “sửa nhanh” một lỗi lookup.

## 29. Bài thực hành: một WAR, hai cấu hình

**Mục tiêu:** build một lần `orders.war`, chạy trên hai Tomcat instance với database test khác nhau.

Chuẩn bị:

1. Dựng Tomcat local và staging có `CATALINA_BASE` độc lập.
2. Deploy cùng một WAR, xác nhận checksum giống nhau.
3. Cung cấp JDBC driver đúng vị trí cho pool factory.
4. Định nghĩa `conf/Catalina/localhost/orders.xml` riêng ở mỗi instance.
5. Chọn cùng tên `jdbc/Orders`, nhưng URL/credential theo môi trường.
6. Bật property replacement/secret source đúng cách.
7. Có endpoint nội bộ kiểm tra DataSource, không trả thông tin nhạy cảm.

Một câu lệnh kiểm tra endpoint minh họa:

~~~bash
curl -i --connect-timeout 3 \
  http://127.0.0.1:8080/orders/internal/health/ready
~~~

Kiểm tra:

- Mã không chứa URL và password.
- Mỗi instance chỉ truy cập được database riêng.
- Khi sai tên JNDI, ứng dụng báo lỗi cấu hình rõ và không fallback.
- Khi thiếu driver, log chỉ ra lỗi classpath, không giả nhầm là DB down.
- Khi DB down, borrow/connect timeout hữu hạn.
- Khi tăng số replica, tổng pool budget không vượt hạn mức DB.
- Khi đổi credential, chỉ node đã reload được secret mới thành công.
- Khi redeploy, trạng thái nghiệp vụ đã commit trong DB vẫn chính xác.

Không dùng dữ liệu khách hàng hoặc credential thật cho bài thực hành. Không public endpoint readiness chi tiết.

## 30. Chuyển từ hardcode DriverManager sang DataSource

Một lộ trình migration:

1. Kiểm kê mọi nơi tạo connection, JDBC URL, tài khoản và các bản artifact có secret.
2. Định nghĩa contract `jdbc/Orders` và quyền DB cần thiết.
3. Cấu hình Resource/driver/secret trên local và staging.
4. Refactor `DriverManager.getConnection(...)` thành `DataSource.getConnection()` trong abstraction.
5. Đảm bảo `try-with-resources`, timeout và transaction boundary.
6. Chạy integration tests với đúng factory/driver của Tomcat.
7. Xác nhận pool metrics và câu truy vấn nghiệp vụ.
8. Triển khai cấu hình trước, sau đó deploy WAR mới theo canary/rolling.
9. Thu hồi credential từng bị hardcode; không chỉ xóa dòng trong code.
10. Rà soát lại các artifact/repository history/log cũ có secret bị lộ.

Xóa password khỏi commit mới **không xóa lịch sử Git hoặc bản sao WAR đã phát hành**. Với secret từng bị commit, cần thực hiện rotation và xử lý truy cập theo chính sách tổ chức.

Một migration tốt cho phép nâng phiên bản ứng dụng mà không phải cung cấp secret DB cho nhóm build, đồng thời nhóm vận hành có thể đổi pool policy mà không sửa logic nghiệp vụ.

## 31. Release manifest và rollback cấu hình

Tách cấu hình tạo ra hai vòng đời: artifact và runtime resource. Vì vậy, cần ghi lại version của cả hai:

~~~text
Deployment manifest:
  Application artifact: orders-1.6.0.war
  Artifact checksum: sha256:...
  Tomcat/Java version: approved build
  JDBC driver version: approved build
  Context config version: orders-jndi-config-v12
  Secret reference: orders-db-credential-current
  Target environment: production
~~~

Quy trình release:

- Validate XML, resource-ref và tên thuộc tính trước khi deploy.
- Xác minh factory/driver có sẵn trên instance.
- Kiểm tra secret reference truy cập được theo quyền service.
- Canary một node, health/readiness và truy vấn smoke test.
- Quan sát pool/DB connection count khi rolling update.
- Chỉ mở traffic khi Context thực sự READY.
- Có rollback cho **WAR, Context config và secret reference**, không chỉ rollback WAR.
- Lưu audit về ai đổi URL, pool size, password và khi nào.

Không chỉnh thủ công mỗi node khác nhau rồi để configuration drift kéo dài. Nếu có nhiều pool, cần capacity planning theo số node cao nhất lúc rollout.

## 32. Những hiểu lầm cần tránh

**“Dùng JNDI thì password đã được mã hóa.”** Sai. JNDI là cơ chế tên và lookup, không phải secret vault.

**“Đưa password vào environment luôn an toàn tuyệt đối.”** Không đúng. Env, file mount và property source đều cần permission, tránh diagnostic leak và rotation.

**“Thay Context XML là pool tự dùng config mới.”** Không chắc. Phải xác định lifecycle của Context và factory.

**“Tomcat 10 đổi `javax.sql.DataSource` thành `jakarta.sql.DataSource`.”** Sai; JDBC thuộc Java SE.

**“Driver trong WAR luôn đủ cho JNDI pool.”** Không chắc vì factory ở common classloader có thể không nhìn thấy driver từ webapp classloader.

**“Một pool maxTotal=30 trên sáu node chỉ dùng tối đa 30 connection.”** Sai; giới hạn là theo từng pool và có thể đạt ít nhất 180 trước các thành phần khác.

**“GlobalNamingResources tạo pool riêng cho từng app.”** Không nhất thiết; các ResourceLink có thể chỉ tới cùng một resource.

**“Dùng DataSource sẽ tự xử lý mọi DB outage.”** Không. Timeout, validation, retry, circuit breaker và readiness phải được thiết kế riêng.

**“WAR giống nhau thì mọi môi trường chắc chắn hoạt động.”** Không. Còn network, quyền database, config, JDK, driver, secret và schema.

## 33. Checklist production

**Ứng dụng và Tomcat**

- WAR chỉ tham chiếu tới JNDI name ổn định và interface chuẩn `DataSource`.
- Cấu hình `Resource`, `ResourceLink` và `resource-ref` khớp chính xác.
- Kiểm tra đúng CATALINA_BASE, Host/Context, descriptor ngoài và deployXML/copyXML.
- JDBC driver nằm ở classloader phù hợp với factory.
- Không có connection/credential hardcoded trong source hoặc WAR.
- Không chia sẻ global resource cho các ứng dụng có quyền khác nhau nếu không có lý do.

**Bảo mật**

- Bí mật lấy từ nguồn runtime được kiểm soát; property source được kiểm thử.
- Không để secret trong Git, command line, log, backup không bảo vệ.
- DB account có quyền tối thiểu, có audit và rotation.
- Kết nối DB qua mạng được giới hạn; TLS và hostname verification theo policy.
- Không tạo endpoint cho phép người dùng lookup JNDI tên tùy ý.

**Hiệu năng và vận hành**

- Pool sizing theo toàn cluster, peak rollout và giới hạn DB.
- Có borrow/connect/query/validation timeout phù hợp.
- Luôn trả connection bằng try-with-resources hoặc cơ chế framework.
- Theo dõi active/idle/waiters và connection/auth errors.
- Readiness phản ánh dependency thiết yếu nhưng không query nặng mỗi probe.
- Có kế hoạch thay config/secret, drain, canary và rollback.
- Lưu manifest ghép artifact digest, config version và secret reference.

## 34. Kết luận

**Tách thông tin kết nối khỏi gói ứng dụng** trong Tomcat nghĩa là đặt cấu hình tài nguyên vào Context/Resource và dùng một cơ chế runtime an toàn để cung cấp secret, trong khi WAR chỉ tra cứu tên JNDI và dùng interface chuẩn như `javax.sql.DataSource`. Cùng một bản WAR có thể chạy trên nhiều môi trường và người vận hành có thể thay database URL, pool policy hoặc credential mà không cần thay code.

Tuy nhiên, giải pháp production không dừng ở `<Resource>` và `InitialContext.lookup()`. Nó còn cần driver/classloader đúng, scope Resource rõ ràng, giới hạn pool toàn cluster, mã quản lý connection đúng vòng đời, TLS và quyền DB tối thiểu, cùng quy trình rotation/redeploy có kiểm chứng. **JNDI là ranh giới cấu hình; secret management, least privilege, observability và kỷ luật phát hành mới làm ranh giới đó an toàn trong vận hành thực tế.**
