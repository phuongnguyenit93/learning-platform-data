# Kết nối JDBC và vị trí đặt driver

Trong Apache Tomcat, một ứng dụng Servlet có thể truy cập cơ sở dữ liệu bằng **JDBC** theo hai cách phổ biến: tự khởi tạo driver/connection pool trong WAR hoặc sử dụng **DataSource do Tomcat quản lý và công bố qua JNDI**. Cả hai đều dùng API JDBC của Java, nhưng khác nhau ở **ai tạo pool, classloader nào phải nhìn thấy JDBC driver, nơi đặt JAR và trách nhiệm đóng tài nguyên khi ứng dụng dừng**.

Một lỗi rất thường gặp là WAR chứa driver PostgreSQL/MySQL trong `WEB-INF/lib`, code ứng dụng biên dịch thành công, nhưng một JNDI `DataSource` cấu hình trong Tomcat vẫn báo **không tìm thấy JDBC driver**. Lỗi này không chỉ do đường dẫn JAR: factory tạo DataSource của container thường nằm ở **Common ClassLoader** và không tự nhìn xuống thư viện chỉ thuộc Webapp ClassLoader. Hiểu rõ ranh giới giữa `CATALINA_BASE/lib`, `CATALINA_HOME/lib` và `WEB-INF/lib` là điều kiện để triển khai kết nối ổn định.

Bài này trình bày quy trình đầy đủ: JDBC driver là gì, dùng `javax.sql.DataSource`, khai báo JNDI Resource/ResourceLink, tạo connection, xử lý transaction, sizing pool, TLS và credential, diagnostic classloading, xử lý rò rỉ kết nối, cập nhật driver và thực hành trên Tomcat production-like. Ví dụ ứng dụng dùng Jakarta Servlet (Tomcat 10.1); với Tomcat 9, thay `jakarta.servlet` bằng `javax.servlet`, nhưng API `java.sql` và `javax.sql` **vẫn là API Java SE**.

## 1. Mục tiêu cần nắm

Sau bài học, người học có thể:

1. Phân biệt `Driver`, `DriverManager`, `Connection`, `DataSource` và connection pool.
2. Giải thích vai trò JNDI và namespace `java:comp/env` trong Tomcat.
3. Chọn đúng nơi đặt driver cho **container-managed JNDI pool** và **application-managed pool**.
4. Cấu hình `<Resource>`, `<resource-ref>` và dùng `InitialContext` hoặc `@Resource`.
5. Sử dụng JDBC an toàn với `try-with-resources`, PreparedStatement và transaction.
6. Đánh giá pool size, timeout, validation, connection leak và nguy cơ cạn kết nối DB.
7. Chẩn đoán các lỗi `NameNotFoundException`, `ClassNotFoundException`, `No suitable driver` và pool exhaustion.
8. Thiết kế chiến lược driver upgrades, credentials, TLS và redeploy phù hợp với vòng đời Tomcat.

## 2. JDBC nằm ở lớp nào trong kiến trúc Tomcat?

JDBC là API tiêu chuẩn Java cho ứng dụng tương tác với database thông qua driver do nhà cung cấp hoặc cộng đồng triển khai. Tomcat đóng vai **servlet container**; nó không tự hiểu giao thức wire protocol riêng của PostgreSQL, MySQL hay Oracle nếu không có JDBC driver tương ứng.

```mermaid
flowchart TB
    USER["HTTP client"]
    CONN["Tomcat Connector"]
    APP["Servlet / DAO<br/>orders.war"]
    JNDI["Tomcat JNDI naming context<br/>java:comp/env/jdbc/OrdersDB"]
    POOL["DataSource / connection pool<br/>Tomcat-managed"]
    DRIVER["JDBC driver<br/>PostgreSQL / MySQL / Oracle"]
    DB["Database server"]
    USER --> CONN --> APP
    APP -->|"Lookup DataSource"| JNDI --> POOL
    APP -->|"getConnection()"| POOL
    POOL --> DRIVER -->|"TCP + DB protocol"| DB
```

Cần phân biệt hai **connection**:

- Kết nối HTTP client → Tomcat thuộc Connector/Servlet.
- Kết nối JDBC Tomcat → database thuộc driver/pool.

Một request HTTP có thể mượn một hoặc nhiều JDBC connections trong thời gian xử lý, sau đó trả chúng về pool. **Không nên giữ một physical JDBC connection cho mỗi HTTP session** hoặc mỗi WebSocket connection nếu không có nhu cầu đặc biệt đã được quản lý.

## 3. Driver, DriverManager, DataSource và Connection

| Thành phần | Vai trò | Ai thường cung cấp? |
|---|---|---|
| `java.sql.Driver` | Hiểu URL JDBC và tạo kết nối theo giao thức của DB | JAR JDBC driver |
| `java.sql.DriverManager` | Quản lý và chọn driver đã đăng ký/khả kiến khi mở connection | Java SE |
| `javax.sql.DataSource` | Hợp đồng lấy Connection; có thể dùng pool | Java SE interface, implementation từ Tomcat/library |
| JDBC `Connection` | Đại diện một phiên giao tiếp logic với DB, transaction, statements | Driver hoặc wrapper của pool |
| Connection pool | Duy trì/tái sử dụng kết nối, đặt giới hạn và timeout | Tomcat DBCP 2, Tomcat JDBC Pool, HikariCP, v.v. |
| JNDI `Context` | Registry để ứng dụng lookup tài nguyên theo tên | Tomcat naming implementation |
| `PreparedStatement` | Thực thi SQL có tham số, tách dữ liệu khỏi SQL | JDBC API/driver |

Ví dụ JDBC trực tiếp không dùng pool:

```java
String jdbcUrl = "jdbc:postgresql://db.internal.example.test:5432/orders";

try (Connection connection =
        DriverManager.getConnection(jdbcUrl, username, password)) {
    // Sử dụng connection cho một tác vụ.
}
```

Đoạn trên chỉ minh họa API, không định nghĩa biến `username`/`password` hay cơ chế phân phối secret. Mỗi lần gọi `DriverManager.getConnection()` có thể tạo một kết nối DB mới; việc lặp lại cho mỗi request thường tốn chi phí handshake, authentication và tài nguyên DB. Một DataSource có pool phù hợp là lựa chọn phổ biến hơn cho web application.

## 4. JNDI giải quyết bài toán gì?

**Java Naming and Directory Interface (JNDI)** cho phép code tìm một tài nguyên qua tên logic thay vì tự biết toàn bộ cách khởi tạo tài nguyên đó.

Trong một ứng dụng Tomcat, ứng dụng có thể chỉ biết:

```text
java:comp/env/jdbc/OrdersDB
```

Còn Tomcat cấu hình DataSource bên ngoài code:

```text
Tên JNDI                   Tài nguyên container
java:comp/env/jdbc/OrdersDB → Pooled DataSource
                                  ↓
                             JDBC driver
                                  ↓
                             PostgreSQL
```

Lợi ích:

- WAR không phải chứa password hoặc host DB cố định.
- Staging và production có thể cùng code nhưng dùng resource configuration khác.
- Tomcat quản lý lifecycle pool theo Context/Resource.
- Nhiều Servlet/DAO dùng cùng một DataSource được cấp phép.
- Hệ thống vận hành có thể quản lý pool sizing, log, secret và driver version theo chính sách chung.

**JNDI không phải một database** và tên JNDI cũng không phải JDBC URL. JNDI chỉ giúp ứng dụng nhận tham chiếu đến object tài nguyên như `DataSource`.

## 5. Namespace java:comp/env thuộc phạm vi nào?

Đối với web application, namespace môi trường tiêu chuẩn là:

```text
java:comp/env/
```

Trong ví dụ `jdbc/OrdersDB` là **tên logic tương đối** của resource trong môi trường ứng dụng. Lookup đầy đủ thường là:

```java
DataSource ds = (DataSource)
        new InitialContext().lookup("java:comp/env/jdbc/OrdersDB");
```

Hoặc lookup từ `java:comp/env`:

```java
Context env = (Context)
        new InitialContext().lookup("java:comp/env");

DataSource ds = (DataSource) env.lookup("jdbc/OrdersDB");
```

Chú ý:

- Tên `jdbc/OrdersDB` trong cấu hình Resource phải khớp với tên code lookup.
- Chữ hoa/thường, dấu gạch và từng thành phần tên cần chính xác.
- Một Resource trong Context A không tự xuất hiện trong Context B.
- `java:comp/env` là namespace do container cung cấp trong ngữ cảnh ứng dụng, không phải server JNDI bất kỳ trên Internet.

Khi chạy một `main()` độc lập ngoài Tomcat hoặc unit test không khởi tạo naming context, `InitialContext` có thể ném `NoInitialContextException`. Đó không phải bằng chứng driver PostgreSQL bị lỗi; chương trình test cần DataSource riêng hoặc môi trường JNDI thích hợp.

## 6. Cấu hình Resource trong Context của Tomcat

Một `DataSource` do Tomcat quản lý thường được khai báo bằng phần tử `<Resource>` trong Context configuration. Ví dụ dành cho PostgreSQL, sử dụng pool mặc định dựa trên Tomcat DBCP 2:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example.test:5432/orders"
        username="${orders.db.username}"
        password="${orders.db.password}"
        initialSize="3"
        minIdle="3"
        maxIdle="10"
        maxTotal="30"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        timeBetweenEvictionRunsMillis="30000"
        testWhileIdle="true" />
</Context>
```

Ý nghĩa:

| Thuộc tính | Mục đích |
|---|---|
| `name` | Tên JNDI tương đối dưới `java:comp/env` |
| `auth="Container"` | Container chịu trách nhiệm cấu hình/xác thực truy cập tài nguyên theo metadata của resource |
| `type="javax.sql.DataSource"` | Kiểu API Java SE của object được công bố |
| `factory` | Implementation tạo DataSource cho Resource |
| `driverClassName` | Tên class JDBC driver cần được factory nhìn thấy |
| `url` | JDBC URL chỉ DB server, port và database |
| `username/password` | Credentials để pool mở DB connections |
| `maxTotal` | Giới hạn số connection active và idle trong pool |
| `maxWaitMillis` | Thời gian tối đa chờ connection rảnh, đơn vị mili giây |
| `validationQuery` | SQL kiểm tra trạng thái connection theo DB cụ thể |

**Các placeholder `${orders.db.username}` và `${orders.db.password}` chỉ có ý nghĩa nếu Tomcat instance đã cấu hình cơ chế property replacement phù hợp** (system properties, `catalina.properties` hoặc custom PropertySource). Không giả định mọi environment variable sẽ tự được thay thế. Trên production phải dùng secret mechanism được quản trị, tránh ghi password thật vào file trong Git, tham số JVM dễ đọc hoặc log.

`SELECT 1` hợp lệ với PostgreSQL/MySQL và nhiều DB, nhưng validation query có thể khác tùy hệ quản trị, ví dụ Oracle truyền thống dùng `SELECT 1 FROM DUAL`. Cần xác nhận driver/DB và chính sách TLS trước khi áp dụng.

## 7. Đặt Context Resource ở file nào?

Có nhiều vị trí cấu hình khác nhau với phạm vi và cách deploy khác nhau:

| Vị trí | Phạm vi | Cảnh báo |
|---|---|---|
| `CATALINA_BASE/conf/context.xml` | Cấu hình mặc định áp dụng cho các Context theo cơ chế Tomcat | Có thể vô tình tạo resource cho nhiều ứng dụng |
| `CATALINA_BASE/conf/Catalina/localhost/orders.xml` | Context ứng dụng `/orders` trên Host `localhost` | Thuận tiện cho cấu hình tách ngoài WAR |
| `META-INF/context.xml` trong WAR | Cấu hình đóng gói cùng ứng dụng nếu chính sách cho phép | Phụ thuộc `deployXML` và policy deploy |
| `<Context>` được khai báo ở cấu hình container | Theo vị trí/context cụ thể | Cần quản lý thay đổi cấu hình, tránh khai báo trùng |
| `GlobalNamingResources` của Server | Registry global; chỉ app có link phù hợp mới dùng | Không tự xuất hiện trong namespace webapp |

Ví dụ với WAR `orders.war` triển khai ở Host `localhost`, có thể dùng:

```text
CATALINA_BASE/
  conf/
    Catalina/
      localhost/
        orders.xml          # <Context><Resource ... /></Context>
  webapps/
    orders.war
```

Khi dùng cấu hình ngoài WAR, CI/CD hoặc nhóm vận hành có thể thay URL DB và secret theo môi trường mà không rebuild application artifact. Tuy nhiên, **không khai báo hai Context khác nhau cho cùng một ứng dụng mà không hiểu deployment rules**: có thể phát sinh deploy trùng, chọn nhầm docBase hoặc resource không được sử dụng.

## 8. resource-ref trong WEB-INF/web.xml

Ứng dụng có thể khai báo rằng nó cần một resource JNDI tên `jdbc/OrdersDB` bằng `<resource-ref>`:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <resource-ref>
        <description>Orders application JDBC pool</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
```

Các trường cần khớp:

- `res-ref-name`: tên logic mà Servlet sẽ lookup.
- `res-type`: API `javax.sql.DataSource`, không phải `jakarta.sql.DataSource`.
- `res-auth`: mô tả vai trò của container/application về authentication tài nguyên.

**`resource-ref` không tự tạo pool hoặc tự cài JDBC driver.** Tomcat vẫn cần resource implementation và cấu hình phù hợp để cung cấp object DataSource. Đồng thời, nếu Tomcat cấu hình Resource theo cách cho phép lookup trực tiếp, code có thể lookup mà không cần cả WAR tự khai báo tất cả metadata; tuy nhiên khai báo `resource-ref` giúp hợp đồng ứng dụng rõ ràng và portable hơn.

## 9. Java code: lookup DataSource bằng InitialContext

Ví dụ một Servlet đọc trạng thái đơn hàng theo ID, dùng JNDI DataSource và PreparedStatement. Phần SQL giả định bảng `orders(id BIGINT, status VARCHAR)` tồn tại.

```java
package com.example.orders;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;
import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@WebServlet("/order/status")
public class OrderStatusServlet extends HttpServlet {

    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException ex) {
            throw new ServletException(
                "Required JNDI DataSource is unavailable", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, ServletException {

        long orderId;
        try {
            orderId = Long.parseLong(request.getParameter("id"));
        } catch (NumberFormatException ex) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        String sql = "SELECT status FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, orderId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    response.sendError(
                        HttpServletResponse.SC_NOT_FOUND);
                    return;
                }

                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println(rs.getString("status"));
            }
        } catch (SQLException ex) {
            throw new ServletException(
                "Database query failed", ex);
        }
    }
}
```

**Giới hạn bảo mật của ví dụ:** chưa có kiểm tra danh tính, role, tenant hoặc quyền sở hữu đơn hàng. Trong ứng dụng thật, phải kết hợp thông tin principal/tenant và điều kiện truy vấn để ngăn IDOR/BOLA; không để user chỉ cần đổi ID là xem được đơn hàng của người khác.

Về tài nguyên, mỗi request mượn một Connection rồi trả về pool bằng `close()` trong `try-with-resources`, kể cả khi xảy ra lỗi SQL hoặc trả 404.

## 10. @Resource: injection thay cho InitialContext.lookup()

Với các component do container quản lý, có thể khai báo injection:

```java
import jakarta.annotation.Resource;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

import javax.sql.DataSource;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {

    @Resource(name = "jdbc/OrdersDB")
    private DataSource ordersDataSource;

    // Khi container đã inject, sử dụng getConnection().
}
```

Đây là hướng tiếp cận declarative, giúp giảm code JNDI lookup. Nhưng cần phân biệt:

- `jakarta.annotation.Resource` thuộc Jakarta Annotations trên Tomcat 10+.
- `javax.sql.DataSource` vẫn thuộc Java SE.
- Injection áp dụng cho class/component được container tạo và hỗ trợ injection; **không mặc định hoạt động** nếu ứng dụng `new OrdersServlet()` thủ công.
- Resource vẫn phải được khai báo, đặt tên và cung cấp phù hợp.
- Nếu ứng dụng dùng framework DI riêng như Spring, cần hiểu framework đang đọc JNDI, tạo DataSource hay inject bean theo cơ chế nào.

Dùng một phương pháp nhất quán trong dự án để tránh hai DataSource có cùng ý nghĩa nhưng cấu hình khác nhau.

## 11. Connection pool hoạt động ra sao?

Một pool thường duy trì một số **physical database connections** đã tạo sẵn và cho code ứng dụng mượn các logical connection handles.

```mermaid
sequenceDiagram
    participant S as Servlet / DAO
    participant P as DataSource Pool
    participant D as Database
    S->>P: getConnection()
    alt Có connection nhàn rỗi còn hợp lệ
        P-->>S: Logical connection handle
    else Pool còn dưới giới hạn
        P->>D: Mở physical DB connection
        D-->>P: Kết nối mới
        P-->>S: Logical connection handle
    else Pool đã đạt giới hạn
        P->>P: Chờ connection được trả về
        P-->>S: Connection hoặc timeout/exception
    end
    S->>D: SQL thông qua connection
    S->>P: connection.close()
    P->>P: Trả handle/connection về pool
```

Khi DataSource được quản lý bằng pool, `Connection.close()` thường **trả logical connection về pool**, không đóng socket database vật lý ngay trong mọi lần. Container/pool quyết định khi nào giữ, kiểm tra, hủy hoặc tạo lại physical connection.

Các quy tắc thiết kế:

- `DataSource` có thể được chia sẻ giữa các Servlet/DAO theo contract của pool.
- **Không chia sẻ một `Connection` đồng thời cho nhiều request/thread.**
- Mượn connection càng muộn càng hợp lý và trả càng sớm càng có thể.
- Không giữ connection trong `HttpSession`, static field hoặc WebSocket session.
- Đóng đúng `ResultSet`, `Statement` và `Connection` sau công việc.
- Không tự đóng toàn bộ DataSource container-managed khi kết thúc **một request**.

## 12. Driver JAR nên đặt ở đâu? Quy tắc quyết định

Với Tomcat, hai vị trí được hỏi nhiều nhất:

```text
CATALINA_BASE/lib/postgresql-driver.jar
CATALINA_HOME/lib/postgresql-driver.jar

hoặc

orders.war/WEB-INF/lib/postgresql-driver.jar
```

**Quy tắc thực hành:**

| Ai quản lý kết nối/pool? | Factory/driver được nạp ở đâu? | Nơi đặt JDBC driver thường phù hợp |
|---|---|---|
| Tomcat JNDI Resource dùng pool factory của container | Common ClassLoader của Tomcat | `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib` theo policy |
| Ứng dụng tự quản lý HikariCP/DBCP trong WAR | Webapp ClassLoader | `WEB-INF/lib` |
| Ứng dụng tự dùng `DriverManager` | Phụ thuộc defining loader/caller và driver registration | Thường `WEB-INF/lib` nếu hoàn toàn app-managed |
| Nhiều WAR dùng một Resource chung của container | Common và JNDI Resource/ResourceLink | Driver tại Common, lưu ý pool và tenant boundaries |
| Hai WAR đòi driver version khác nhau | Cần xem ownership của pool | Separate app-managed dependencies hoặc tách Tomcat instance |

Tomcat Common loader mặc định thường tìm JAR ở `CATALINA_BASE/lib` và `CATALINA_HOME/lib`, theo `common.loader` trong `catalina.properties`. Cần kiểm tra cấu hình instance thực tế; không suy từ tên thư mục nếu đã tùy chỉnh Common loader.

**Không đưa driver vào cả Common và WAR chỉ để “chắc chắn hoạt động”.** Trùng JAR có thể khiến chẩn đoán khó, tăng rủi ro class identity/version conflict và gây leak khi redeploy.

## 13. Vì sao factory của Tomcat không thấy driver nằm trong WAR?

Tomcat dùng nhiều classloader có phạm vi riêng:

```mermaid
flowchart TB
    JAVA["Java platform<br/>java.sql / javax.sql"]
    SYSTEM["System ClassLoader"]
    COMMON["Common ClassLoader<br/>Tomcat DBCP factory + driver dùng chung"]
    WEB1["Webapp /orders<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp /billing<br/>WEB-INF/classes + WEB-INF/lib"]
    DB["PostgreSQL"]
    JAVA --> SYSTEM --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
    COMMON -->|"Factory load Driver"| DB
    WEB1 -. "Không tự làm JAR của mình xuất hiện trong Common" .-> COMMON
```

Classloader cha không tự có khả năng nhìn thấy class chỉ nằm ở classloader con. Khi JNDI DataSource do factory ở Common tạo, factory cần load `org.postgresql.Driver` bằng classloader mà nó có thể nhìn thấy. Nếu JAR chỉ nằm trong `orders.war/WEB-INF/lib`, factory phía Common có thể báo thiếu driver.

Trong một Servlet, việc chạy:

```java
Class.forName("org.postgresql.Driver");
```

và thấy thành công **không chứng minh** driver cũng khả kiến với container pool factory. Servlet có thể dùng Webapp ClassLoader, còn factory sử dụng Common ClassLoader. Phải kiểm tra classloader của **bên thực sự cần nạp driver**.

## 14. Chọn CATALINA_BASE/lib hay CATALINA_HOME/lib?

Tomcat cho phép tách installation khỏi từng instance:

- `CATALINA_HOME`: bản cài Tomcat chứa `bin`, `lib` và các thành phần chung.
- `CATALINA_BASE`: dữ liệu/cấu hình riêng của instance, bao gồm `conf`, `webapps`, `logs` và có thể `lib`.

Nếu nhiều instance dùng chung một installation, đặt driver tại:

```text
/opt/tomcat/                   CATALINA_HOME
  lib/                         Tomcat JAR dùng chung

/srv/tomcat-orders/            CATALINA_BASE của orders
  lib/postgresql-driver.jar    JDBC driver cho instance này
  conf/
  webapps/
```

thường giúp quản lý version theo instance và tránh việc nâng driver ảnh hưởng đồng thời tới mọi BASE dùng chung HOME.

Nhưng một số distribution, Docker image hoặc package OS có layout khác. Quyết định phải dựa trên **Common loader config** và quy trình deploy của tổ chức. Chỉ copy file vào `CATALINA_BASE/lib` không đảm bảo JVM đang chạy tự phát hiện JAR mới: **thường cần restart Tomcat instance để Common loader nạp classpath mới**.

Không thay JAR trong Common đang chạy rồi kỳ vọng mọi DataSource tự chuyển sang version mới.

## 15. Dùng JDBC API nào trên Tomcat 9, 10 và 11?

Một nguồn nhầm lẫn là việc Tomcat 10 chuyển Servlet namespace từ `javax.servlet` sang `jakarta.servlet`.

| API | Tomcat 9 | Tomcat 10.1/11 |
|---|---|---|
| Servlet | `javax.servlet.*` | `jakarta.servlet.*` |
| WebSocket | `javax.websocket.*` | `jakarta.websocket.*` |
| JDBC Connection/Statement | `java.sql.*` | **Vẫn `java.sql.*`** |
| DataSource / connection pooling interface | `javax.sql.DataSource` | **Vẫn `javax.sql.DataSource`** |
| JNDI InitialContext | `javax.naming.InitialContext` | **Vẫn `javax.naming.InitialContext`** |

Ví dụ đúng trên Tomcat 10.1:

```java
import jakarta.servlet.http.HttpServlet;
import javax.naming.InitialContext;
import javax.sql.DataSource;
import java.sql.Connection;
```

Không đổi tên interface thành `jakarta.sql.DataSource` hoặc `jakarta.naming.InitialContext` vì đây không phải namespace của các API Java SE tương ứng. JDBC driver hiện đại phải tương thích JDK và database version đang chạy; việc nâng Tomcat không tự đảm bảo mọi driver version sẽ phù hợp.

## 16. JDBC driver tự đăng ký qua Service Provider Interface

Nhiều JDBC driver hiện đại hỗ trợ cơ chế `ServiceLoader` bằng descriptor trong JAR:

```text
META-INF/services/java.sql.Driver
```

Ví dụ descriptor có thể chứa tên implementation:

```text
org.postgresql.Driver
```

Java `DriverManager` hỗ trợ khám phá các driver có thể thấy theo cơ chế Java Service Provider và đăng ký/khởi tạo tương ứng. Nhưng điều này **không xóa giới hạn classloader**:

- Driver ở Webapp ClassLoader không tự khả kiến với factory ở Common.
- `DriverManager` và `ServiceLoader` có thể bị ảnh hưởng bởi thời điểm khởi tạo, TCCL và classloader của caller.
- Driver tự đăng ký có thể cần được cleanup khi Webapp dừng nếu ứng dụng quản lý riêng.

Không dùng “JDBC 4 tự tìm driver” làm lý do để bỏ qua vị trí JAR. Khi Tomcat quản lý JNDI DataSource, hãy đặt driver ở classloader mà **pool factory** nhìn thấy, theo mô hình triển khai đã chọn.

## 17. Tomcat DBCP 2 và Tomcat JDBC Pool khác nhau thế nào?

Tomcat có thể cung cấp hoặc hỗ trợ nhiều implementation của DataSource/pool:

| Pool implementation | Factory điển hình | Ghi chú |
|---|---|---|
| Tomcat DBCP 2 (repackaged Apache Commons DBCP) | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | Lựa chọn phổ biến trong Tomcat distribution |
| Tomcat JDBC Pool | `org.apache.tomcat.jdbc.pool.DataSourceFactory` | Cần thành phần `tomcat-jdbc` khả dụng theo bản phân phối |
| HikariCP trong WAR | Framework/ứng dụng tự tạo `HikariDataSource` | Thường không phải Resource factory mặc định của Tomcat |
| Custom DataSource factory | Class do tổ chức cung cấp | Phải kiểm tra loader, lifecycle, property và security |

Các thuộc tính pool khác nhau:

- DBCP 2 thường dùng `maxTotal`, `maxIdle`, `minIdle`, `maxWaitMillis`.
- Tomcat JDBC Pool thường dùng `maxActive` hoặc thuộc tính tương ứng với implementation đó.
- HikariCP có `maximumPoolSize`, `connectionTimeout`, `idleTimeout`, v.v.

Không copy toàn bộ thuộc tính của một pool sang factory khác rồi mặc định chúng có hiệu lực. Đặc biệt, `maxActive` và `maxTotal` không phải những tên có thể hoán đổi tùy ý.

## 18. Application-managed pool: khi driver ở WEB-INF/lib là đúng

Có tình huống ứng dụng không dùng JNDI DataSource do container tạo. Ví dụ một WAR tự cấu hình HikariCP qua framework, đọc URL/credentials từ secret manager và quản lý lifecycle bean.

```mermaid
flowchart LR
    APP["orders.war"]
    FRAME["Framework / HikariCP<br/>trong WEB-INF/lib"]
    DRIVER["JDBC driver<br/>trong WEB-INF/lib"]
    DB["Database"]
    APP --> FRAME --> DRIVER --> DB
```

Trong mô hình này, `WEB-INF/lib` là vị trí tự nhiên để đóng gói driver cùng ứng dụng. Ưu điểm là mỗi WAR có thể pin driver version riêng; nhược điểm là ứng dụng phải chịu trách nhiệm cấu hình pool, đóng pool, điều phối version và xử lý leak khi redeploy.

Ví dụ dependency concept với Gradle:

```kotlin
dependencies {
    // Chỉ khi ứng dụng tự quản lý JDBC driver/pool.
    runtimeOnly("org.postgresql:postgresql:VERSION_APPROVED")
}
```

`VERSION_APPROVED` là placeholder phải thay bằng version đã được kiểm tra tương thích và security; không phải Gradle version hợp lệ nguyên văn.

**Nếu dùng container-managed JNDI DBCP**, thường không cần gói driver runtime trong WAR. Với code dùng duy nhất `javax.sql.DataSource` và `java.sql`, ứng dụng có thể không cần compile dependency vào vendor driver. Nếu code dùng trực tiếp class riêng của PostgreSQL/MySQL, phải thiết kế compile scope và runtime ownership phù hợp; tránh làm WAR vô tình đóng gói trùng driver.

## 19. GlobalNamingResources và ResourceLink

Ngoài Resource riêng của từng Context, Tomcat có registry global trong `<GlobalNamingResources>`. Web application **không tự truy cập** global resource chỉ bằng tên đó; muốn dùng qua environment naming context cần tạo `ResourceLink` phù hợp.

Ví dụ khai báo resource global ở phần `Server`:

```xml
<GlobalNamingResources>
    <Resource
        name="sharedOrdersDatabase"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example.test:5432/orders"
        username="${orders.db.username}"
        password="${orders.db.password}"
        maxTotal="30"
        maxWaitMillis="10000" />
</GlobalNamingResources>
```

Trong Context cần quyền truy cập:

```xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="sharedOrdersDatabase"
        type="javax.sql.DataSource" />
</Context>
```

Code ứng dụng tiếp tục lookup:

```java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
```

Cần lưu ý **resource global có phạm vi dùng chung**: nhiều ứng dụng có thể trỏ về cùng object/pool và cùng thông tin DB. Điều này có thể giúp tái sử dụng cấu hình, nhưng cũng tăng nguy cơ vượt ranh giới tenant, dùng chung credential quá rộng và pool contention giữa nhiều WAR.

Đừng tạo ResourceLink đến dữ liệu của ứng dụng khác chỉ vì chúng đang chạy cùng Tomcat. Quản lý quyền DB và resource ownership theo từng ứng dụng và data classification.

## 20. Sizing pool: maxTotal không phải số request đồng thời

Giả sử một Tomcat instance có pool:

```text
maxTotal = 30
maxIdle  = 10
minIdle  = 3
maxWaitMillis = 10000
```

Điều này **không** có nghĩa Tomcat chỉ xử lý tối đa 30 HTTP request đồng thời; một request có thể không dùng DB, trong khi request khác có thể dùng nhiều Connection hoặc giữ connection lâu.

Ý nghĩa chung:

- `maxTotal=30`: giới hạn tối đa tổng số connection mà pool quản lý, không chỉ idle.
- `maxIdle=10`: số connection idle được phép giữ lại tối đa theo pool policy.
- `minIdle=3`: số connection idle mục tiêu/tối thiểu theo cơ chế pool, không cam kết luôn có sẵn trong mọi thời điểm.
- `maxWaitMillis=10000`: request mượn connection có thể phải chờ; khi vượt giới hạn có thể ném exception.

Với ba Tomcat nodes, mỗi node có pool giới hạn 30, database có thể phải chịu **tối đa khoảng 90 connection** chỉ từ nhóm pool này, chưa kể admin jobs, migration, reporting, replicas hoặc các dịch vụ khác.

```text
Số kết nối DB tiềm năng ≈
    số Tomcat instance × maxTotal mỗi pool
  + kết nối từ ứng dụng/consumer khác
```

Nếu mỗi node có nhiều DataSource, cần cộng giới hạn của **từng pool**. Chọn pool size theo DB `max_connections`, CPU/IO, query latency, transaction duration và tải thực tế; tăng pool không tự khắc phục query chậm.

## 21. Validation connection và stale connection

Database có thể đóng một connection idle vì network reset, server restart, firewall timeout hoặc DB policy. Pool cần phát hiện connection hỏng trước khi trả cho Servlet.

Một số thuộc tính DBCP 2 thường dùng:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal.example.test:5432/orders"
    username="${orders.db.username}"
    password="${orders.db.password}"
    maxTotal="30"
    maxWaitMillis="10000"
    testOnBorrow="true"
    validationQuery="SELECT 1"
    validationQueryTimeout="3"
    testWhileIdle="true"
    timeBetweenEvictionRunsMillis="30000" />
```

Cần kiểm tra thuộc tính được hỗ trợ trên bản DBCP/Tomcat cụ thể. Không kích hoạt tất cả phép kiểm tra với tần suất cao nếu DB chịu tải lớn: validation trên mỗi lần mượn có thể tạo thêm round trip, ảnh hưởng latency.

Một số pool/driver có thể sử dụng `Connection.isValid(timeout)` thay validation SQL tùy cấu hình. Cách nào phù hợp phụ thuộc DB driver, độ tin cậy của connection và mức chấp nhận overhead.

**Không đánh đồng validation success với transaction/business query chắc chắn thành công.** Kết nối có thể hỏng ngay sau validation; code vẫn phải xử lý `SQLException` và retry có kiểm soát cho thao tác phù hợp.

## 22. JDBC transactions, autoCommit và trả connection về pool

Mặc định JDBC Connection thường có `autoCommit=true` nếu chưa được cấu hình khác. Với giao dịch nhiều câu SQL cần tính nguyên tử, ứng dụng có thể tắt auto-commit và chủ động commit/rollback.

Ví dụ DAO chuyển một khoản số lượng tồn kho (minh họa, chưa có kiểm tra concurrency đầy đủ):

```java
public void updateStock(DataSource dataSource, long productId,
                        int delta) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        boolean oldAutoCommit = connection.getAutoCommit();

        try {
            connection.setAutoCommit(false);

            try (PreparedStatement statement =
                    connection.prepareStatement(
                      "UPDATE inventory SET quantity = quantity + ? "
                    + "WHERE product_id = ?")) {

                statement.setInt(1, delta);
                statement.setLong(2, productId);

                int changed = statement.executeUpdate();
                if (changed != 1) {
                    throw new SQLException("Unexpected row count");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackEx) {
                ex.addSuppressed(rollbackEx);
            }
            throw ex;
        } finally {
            try {
                connection.setAutoCommit(oldAutoCommit);
            } catch (SQLException resetEx) {
                // Pool/connection may be broken: propagate to caller.
                throw resetEx;
            }
        }
    }
}
```

Ví dụ làm rõ lifecycle nhưng cần điều chỉnh theo transaction policy thực tế. **Không dùng mẫu đơn giản trên để bảo đảm business invariants của tồn kho**: cần khóa/hàng đợi/kiểm tra điều kiện không âm và isolation phù hợp. Trong code sản xuất, dùng transaction manager/framework đã được kiểm chứng khi phù hợp, đồng thời tránh để lỗi reset session state che mất nguyên nhân transaction ban đầu.

Một physical connection được pool tái sử dụng có thể mang session state như autoCommit, isolation, readOnly và session variables. Pool cần cấu hình/hành vi reset đúng, ứng dụng cũng phải không cố ý để lại session state thay đổi vô thời hạn.

## 23. PreparedStatement và SQL injection

Dù dùng JNDI hay pool riêng, **SQL injection** vẫn là trách nhiệm của code ứng dụng. Không ghép giá trị request vào SQL:

```java
// Không an toàn - chỉ để minh họa lỗi.
String sql = "SELECT * FROM orders WHERE code = '"
        + request.getParameter("code") + "'";
```

Dùng bind parameters:

```java
String sql = "SELECT id, status FROM orders WHERE code = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(sql)) {

    statement.setString(1, request.getParameter("code"));

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Áp dụng kiểm tra ownership/tenant trước khi trả dữ liệu.
        }
    }
}
```

PreparedStatement không thay thế validation hoặc authorization. Tên bảng/cột động và SQL identifier không thể luôn bind bằng dấu hỏi như dữ liệu thông thường; phải dùng whitelist cho những lựa chọn SQL structure.

Không cấp quyền DDL hoặc quyền quản trị DB cho runtime account chỉ để giải quyết lỗi permission của một truy vấn.

## 24. Bảo mật credentials và TLS trên kết nối JDBC

Đường Tomcat → DB là một kết nối mạng riêng với đường browser → Tomcat. HTTPS ở Connector **không mã hóa JDBC traffic**. Cần xem xét TLS cho DB theo driver và chính sách.

Ví dụ URL PostgreSQL yêu cầu xác minh server certificate và hostname:

```text
jdbc:postgresql://db.internal.example.test:5432/orders?sslmode=verify-full
```

`sslmode=verify-full` là tham số đặc thù PostgreSQL JDBC driver; không dùng nguyên cho MySQL, SQL Server hoặc Oracle. Để kết nối thành công, client phải có CA/trust material phù hợp và hostname trong certificate phải khớp DNS. Cách cấu hình CA, keystore/truststore hoặc file certificate tùy driver/JDK/version.

Quy tắc production:

1. Cấp credential DB có **least privilege** theo schema/table và vai trò ứng dụng.
2. Không hardcode username/password vào Java source hoặc WAR.
3. Dùng secret manager, protected config hoặc PropertySource do vận hành quản lý.
4. Hạn chế quyền đọc secret chỉ cho tài khoản chạy Tomcat và nhóm được phép.
5. Cấu hình TLS/mTLS nếu threat model hoặc chính sách yêu cầu.
6. Không tắt hostname/certificate verification để khắc phục lỗi PKIX.
7. Xoay credential/driver/certificate theo lịch và có kế hoạch reload/restart pool.
8. Không ghi JDBC URL có chứa password, `Connection` properties hoặc exception nhạy cảm vào log công khai.

Nếu Tomcat có nhiều WAR dùng chung một Resource global và cùng DB credentials, một lỗ hổng ở WAR này có thể làm lộ quyền DB mà WAR khác cũng dùng. Tách pool/credential theo ứng dụng khi cần cách ly.

## 25. Quyền filesystem và vị trí đặt driver trong production

Với Tomcat chạy bằng user dịch vụ không đặc quyền, JAR driver trong Common phải **được Tomcat đọc** nhưng không nên **được Tomcat sửa**.

Ví dụ Linux (lệnh minh họa; xác minh path/owner trên staging trước):

```bash
# Admin/deployer quản lý file driver.
sudo chown root:tomcat \
  /srv/tomcat-orders/lib/postgresql-driver.jar
sudo chmod 0640 \
  /srv/tomcat-orders/lib/postgresql-driver.jar

# Service account phải đọc được JAR.
sudo -u tomcat test -r \
  /srv/tomcat-orders/lib/postgresql-driver.jar

# Runtime account không nên có quyền thay JAR.
sudo -u tomcat test ! -w \
  /srv/tomcat-orders/lib/postgresql-driver.jar
```

Quyền traverse trên thư mục cha, owner/group của service và ACL phải phù hợp. Không dùng `chmod 777`. Nếu driver thuộc `CATALINA_HOME/lib` chia sẻ nhiều instance, nâng version driver cần đánh giá tác động tới toàn bộ instance dùng installation đó.

Trong Docker/Kubernetes, nếu image chứa driver, ưu tiên image version/digest bất biến. Nếu mount JAR tại runtime, phải đảm bảo classpath/Common loader thật sự nhìn thấy JAR trước khi JVM khởi động và volume không writable bởi ứng dụng nếu không cần.

## 26. Lifecycle: tạo pool, redeploy và giải phóng JDBC driver

Các tài nguyên có vòng đời khác nhau:

| Tài nguyên | Thường do ai sở hữu? | Khi nào dọn? |
|---|---|---|
| Tomcat JNDI Context Resource | Tomcat/container theo phạm vi Context | Khi Resource/Context/instance dừng theo cơ chế container |
| Driver trong Common loader | Tomcat instance | Khi restart/stop instance hoặc thay installation |
| Driver trong `WEB-INF/lib` | WAR/Webapp ClassLoader | Khi Context undeploy; phải tránh reference ngoài Context |
| App-managed HikariCP | Application/framework lifecycle | Khi application context dừng |
| JDBC Connection đã mượn | Code xử lý/transaction | Trả về pool ở `close()` |
| PreparedStatement/ResultSet | Code truy vấn | Close đúng scope, thường try-with-resources |

Rủi ro khi redeploy:

- Thread nền của ứng dụng giữ `Connection` hoặc provider được nạp từ Webapp ClassLoader.
- App-managed pool không được đóng, giữ socket và classloader.
- JDBC driver tự đăng ký qua `DriverManager` nhưng không được deregister hợp lý.
- JNDI DataSource bị giữ trong singleton/Common cache sai phạm vi.
- `ThreadLocal` chứa object class từ WAR cũ.

Tomcat có một số cơ chế phát hiện/giảm rò rỉ tài nguyên khi undeploy, nhưng không nên dựa hoàn toàn vào thông báo của container để dọn pool do ứng dụng tự tạo.

Với container-managed DataSource, **không gọi phương thức đóng pool nội bộ từ từng Servlet request**. Với app-managed pool, áp dụng `@PreDestroy`, listener hoặc lifecycle hook của framework để close DataSource đúng một lần khi ứng dụng dừng.

## 27. Chẩn đoán JNDI lookup trước khi chẩn đoán JDBC driver

Nếu code lỗi:

```text
javax.naming.NameNotFoundException:
Name [jdbc/OrdersDB] is not bound in this Context
```

hãy kiểm tra **JNDI binding**, không bắt đầu bằng đổi driver version:

1. Tên trong `Resource.name` có đúng `jdbc/OrdersDB`?
2. Code lookup có dùng `java:comp/env/jdbc/OrdersDB`?
3. Context XML có được load cho đúng application/Host không?
4. Có nhiều WAR hoặc Context path khác với dự kiến?
5. Dùng GlobalNamingResources thì đã có `ResourceLink` chưa?
6. Có lỗi parsing XML hoặc tạo Resource factory lúc startup không?
7. `resource-ref` có khớp và ứng dụng có thực sự chạy trong Tomcat không?

Ví dụ một đoạn kiểm tra type, **chỉ dùng ở môi trường có quyền chẩn đoán**:

```java
Object resource = new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");

if (!(resource instanceof DataSource)) {
    throw new IllegalStateException(
        "JNDI resource is not a DataSource");
}
```

Nếu lookup thành công nhưng `getConnection()` lỗi, chuyển sang lớp pool/driver/network/database. Phân tách hai bước giúp tránh sửa sai vị trí cấu hình.

## 28. Chẩn đoán driver classloading

Thông báo thường gặp:

```text
ClassNotFoundException: org.postgresql.Driver
NoClassDefFoundError: org/postgresql/Driver
SQLException: No suitable driver
```

Cần xác minh:

- JAR có thực sự tồn tại ở `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib`?
- Common loader của instance có quét đường dẫn đó không (`common.loader`)?
- Driver JAR có chứa class đúng package hay không?
- Tomcat đã **restart** sau khi thêm JAR vào Common chưa?
- Factory tạo pool có được nạp bởi Common và thấy driver JAR?
- Có nhiều version driver trong Common và WAR gây nhầm lẫn?
- JDK/runtime version có tương thích bytecode của driver?
- Driver vendor có đúng với JDBC URL, ví dụ PostgreSQL driver với `jdbc:postgresql:`?

Công cụ kiểm tra artifact:

```bash
jar tf /srv/tomcat-orders/lib/postgresql-driver.jar \
  | grep 'org/postgresql/Driver.class'

jar tf /srv/tomcat-orders/lib/postgresql-driver.jar \
  | grep 'META-INF/services/java.sql.Driver'
```

Trên Windows, có thể dùng `jar tf` và lọc bằng PowerShell `Select-String` thay `grep`. Tên file JAR chỉ mang tính minh họa; nhiều JDBC driver có tên khác.

Có thể in defining loader của một class trong code debug của WAR:

```java
Class<?> driver = Class.forName("org.postgresql.Driver");

System.out.println("Driver class loader: " +
        driver.getClassLoader());

System.out.println("Driver code source: " +
        driver.getProtectionDomain().getCodeSource());
```

**Lưu ý:** kết quả này cho biết loader mà code trong WAR sử dụng, không tự chứng minh pool factory ở Common đã nhìn thấy driver. Để xác minh factory, ưu tiên log startup của Tomcat, DataSource creation stack trace và classloading trace có giới hạn thời gian.

## 29. Chẩn đoán kết nối mạng và database credentials

Sau khi driver nạp được, pool còn phải kết nối đến database. Những lớp lỗi phổ biến:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `Connection refused` | DB không listen hoặc host/port sai | DB service, DNS, firewall, port listener |
| `Connect timed out` | Route/firewall, network policy hoặc DB không trả lời | Network path từ **host Tomcat** |
| Authentication failed | Username/password sai hoặc DB auth policy không khớp | Secret source, DB account, DB audit |
| Database does not exist | Tên database trong URL sai | JDBC URL và danh sách database |
| PKIX/SSL handshake failed | CA, hostname, TLS policy không khớp | Driver TLS config, CA/truststore, certificate |
| Permission denied khi query | DB role thiếu SELECT/UPDATE/... | DB grants, schema/table thực tế |
| Too many connections | DB vượt connection capacity | Số pool × nodes và connection khác |
| No suitable driver | Driver không đăng ký/khả kiến hoặc URL không được hỗ trợ | JAR, classloader, DriverManager, URL |
| NameNotFoundException | JNDI resource chưa được bind | Context config/ResourceLink |
| SQLTransientConnectionException chờ quá lâu | Pool cạn connection hoặc DB connection creation chậm | Pool active/idle/wait metrics, query latency |

Có thể kiểm tra DNS/network từ nơi **Tomcat thật sự chạy** (host hoặc pod), không chỉ từ laptop của người vận hành. Ví dụ PowerShell/Linux tools và các phương pháp DB client cần tuân thủ chính sách bảo mật; tránh đưa password trực tiếp vào command line hoặc script history.

## 30. Pool exhaustion và connection leak

Một pool đạt `maxTotal` có thể khiến các request mới phải chờ. Nếu thời gian chờ vượt `maxWaitMillis`, ứng dụng nhận exception dù database vẫn còn hoạt động.

Nguyên nhân thường thấy:

- Code quên `close()` ở nhánh exception.
- Transaction giữ connection quá lâu khi chờ API/network khác.
- Query thiếu index hoặc lock contention.
- Pool size quá nhỏ so với concurrent DB operations.
- DB bị chậm hoặc resource saturation.
- Traffic burst lớn hơn capacity.
- Dùng nhiều pool trên cùng DB khiến tổng connection vượt giới hạn.

Sơ đồ:

```mermaid
flowchart TD
    REQ["Nhiều HTTP requests"]
    POOL["JDBC pool maxTotal=30"]
    ACTIVE["30 connections đang được mượn"]
    WAIT["Request mới chờ trong queue"]
    RELEASE{"Connection được trả trong maxWait?"}
    OK["Mượn được connection"]
    FAIL["Timeout / SQLException"]
    REQ --> POOL --> ACTIVE --> WAIT --> RELEASE
    RELEASE -->|"Có"| OK
    RELEASE -->|"Không"| FAIL
```

Điều tra theo thứ tự:

1. Đo active/idle/waiters của pool.
2. Quan sát DB active queries, lock, transaction duration và slow queries.
3. Tìm code path không dùng try-with-resources.
4. Kiểm tra session/async tasks có giữ connection ngoài thời gian xử lý hợp lý không.
5. Đánh giá pool limits trên **toàn bộ node**, không chỉ một JVM.
6. Thử giới hạn tải, tăng hiệu năng query hoặc điều chỉnh pool dựa trên đo lường.

Không mặc định tăng `maxTotal` từ 30 lên 300 là cách sửa đúng: điều này có thể khiến DB bị quá tải nhanh hơn và làm suy giảm latency toàn hệ thống.

## 31. Leak detection và removeAbandoned: công cụ chẩn đoán có rủi ro

DBCP 2 hỗ trợ một số cơ chế nhận diện và thu hồi connection bị giữ quá lâu, ví dụ `removeAbandonedOnBorrow`, `removeAbandonedOnMaintenance`, `removeAbandonedTimeout` và `logAbandoned` tùy version.

Ví dụ **chỉ để thí nghiệm trên staging**:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal.example.test:5432/orders"
    username="${orders.db.username}"
    password="${orders.db.password}"
    maxTotal="30"
    removeAbandonedOnBorrow="true"
    removeAbandonedTimeout="120"
    logAbandoned="true" />
```

Điểm phải cân nhắc:

- Connection được giữ lâu **không nhất thiết bị leak**; có thể là report/query/transaction hợp lệ.
- Cưỡng bức thu hồi khi transaction còn chạy có thể làm hỏng công việc nghiệp vụ.
- Log stack trace khi borrow có thể tạo overhead và làm log rất lớn.
- Thuộc tính/mặc định của pool có thể thay đổi theo version.
- Biện pháp đúng vẫn là sửa code lifecycle, transaction và giới hạn tải.

Trong production, hãy ưu tiên metrics, thread dump, slow query log và instrumentation có phạm vi. Bật chính sách thu hồi abandoned chỉ sau khi hiểu tác động đến transaction semantics.

## 32. Health check và readiness cho kết nối JDBC

Một container có thể sống nhưng database đang không truy cập được. Cần phân biệt:

- **Liveness:** tiến trình/ứng dụng có còn hoạt động đủ để không cần restart?
- **Readiness:** node có nên nhận request phụ thuộc DB tại thời điểm này?
- **Dependency health:** database hiện có thể mở connection và thực thi thao tác kiểm tra nhẹ hay không?

Ví dụ kiểm tra connection theo JDBC:

```java
public boolean databaseAvailable(DataSource dataSource) {
    try (Connection connection = dataSource.getConnection()) {
        // isValid nhận timeout đơn vị giây.
        return connection.isValid(2);
    } catch (SQLException ex) {
        return false;
    }
}
```

Không dùng một DB query nặng làm liveness check mỗi vài giây: khi database tạm gián đoạn, hàng loạt Tomcat node restart liên tục có thể làm sự cố trầm trọng hơn. Readiness có thể đánh giá DB dependency theo policy, nhưng cần timeout, cache kết quả, tần suất và circuit breaker phù hợp.

Một success `isValid()` cũng không bảo đảm mọi permission và query nghiệp vụ đều hoạt động. Nếu cần kiểm thử quyền SQL, hãy làm bằng kiểm thử staging hoặc synthetic transaction có hạn chế, không biến health endpoint thành truy vấn thay đổi dữ liệu.

## 33. Triển khai và nâng phiên bản JDBC driver

Với container-managed JNDI DataSource, quy trình nâng driver nên theo bước:

1. Xác định Tomcat version, JDK version, DB engine/version và JDBC driver hiện tại.
2. Kiểm tra compatibility matrix và CVE/patch policy của driver mới.
3. Inventory mọi DataSource/Resource dùng driver trong cùng Common loader.
4. Chuẩn bị JAR driver đã xác minh checksum/signature theo quy trình.
5. Đưa JAR vào instance staging ở đường dẫn Common đã xác nhận.
6. Loại bản cũ/trùng không còn cần thiết; tránh đồng thời nhiều version gây không chắc chắn.
7. Restart staging để Common loader nạp JAR mới.
8. Kiểm tra JNDI lookup, connection borrow, TLS, transaction, query và pool validation.
9. Kiểm thử load, long-running transactions, failover DB và timeout.
10. Deploy rolling/canary nếu có nhiều Tomcat nodes.
11. Quan sát pool metrics, DB logs và lỗi SQL/handshake sau rollout.
12. Có artifact/rollback plan cho driver, Context configuration và JDK nếu cần.

Nếu driver nằm trong WAR và pool thuộc ứng dụng, upgrade thường đi cùng WAR rebuild/redeploy. Nếu driver nằm trong Common, cập nhật có thể ảnh hưởng nhiều WAR **trong cùng instance**; version pinning theo app không còn độc lập.

Cần tránh sửa file driver JAR khi Tomcat vẫn đang dùng mà không có quy trình restart/rollback, vì kết quả giữa class đã nạp và file trên disk có thể không nhất quán về mặt vận hành.

## 34. Bài thực hành từng bước: PostgreSQL JNDI DataSource

**Mục tiêu:** chứng minh vị trí JAR quyết định factory có thể nạp driver, đồng thời xác minh luồng JNDI → pool → database.

### Phần A: tạo môi trường

1. Chuẩn bị Tomcat staging, JDK tương thích, PostgreSQL instance thử nghiệm và một schema/bảng đơn giản.
2. Tạo DB account chỉ có quyền tối thiểu đối với bảng thử nghiệm; cấu hình secret theo môi trường.
3. Xác định `CATALINA_BASE`, `CATALINA_HOME` và Common loader config.
4. Đưa JDBC driver JAR được phê duyệt vào `CATALINA_BASE/lib`.
5. Cấu hình `orders.xml` với JNDI Resource theo phần 6, sử dụng CA/TLS chính sách thật nếu DB đi qua mạng.
6. Thêm `resource-ref` trong WAR, triển khai Servlet lookup ở phần 9.
7. Restart Tomcat, theo dõi Catalina log trong quá trình tạo Resource.

### Phần B: kiểm thử thành công

8. Gọi `/orders/order/status?id=1` với dữ liệu đã chuẩn bị; xác nhận JDBC trả dữ liệu.
9. Kiểm tra pool metrics nếu được expose qua JMX/monitoring phù hợp.
10. Gửi nhiều request hợp lệ; xác nhận pool tái sử dụng connections thay vì mở mới vô hạn.
11. Đóng/khởi động lại DB trong môi trường được phép, quan sát lỗi và validation/recovery.
12. Thử chạy truy vấn với ID không tồn tại và ID sai format; phân biệt 404/400 với lỗi DB.

### Phần C: tái hiện lỗi classloader có kiểm soát

13. Trên staging, **loại driver khỏi Common** sau khi backup và dừng Tomcat, đồng thời chỉ giữ driver trong `WEB-INF/lib` của WAR.
14. Khởi động và quan sát pool factory của container; tùy thời điểm init, lỗi có thể xuất hiện khi Resource được tạo hoặc khi lần đầu mượn connection.
15. Đối chiếu `ClassNotFoundException`, `No suitable driver` và stack trace với vị trí JAR.
16. Khôi phục driver vào Common, tránh bản trùng không cần thiết, restart và xác nhận kết nối hoạt động trở lại.
17. Ghi nhận classloader của app, pool factory và kết luận về phạm vi nạp JAR.

### Phần D: hoàn tất

18. Thử giảm `maxTotal` trên staging và tạo tải có giới hạn để quan sát wait/timeout.
19. Xác minh code dùng try-with-resources không làm active connections tăng vô hạn.
20. Khôi phục cấu hình staging, xóa test resources không cần thiết và báo cáo artifact/version/owner.

**Không thực hiện thử nghiệm gây mất DB, xóa JAR hoặc thay secret trên production.** Các thao tác này chỉ phù hợp ở môi trường được phép với dữ liệu không nhạy cảm và có rollback.

## 35. Checklist production: JDBC và vị trí driver

- [ ] Xác định rõ **ai sở hữu connection pool**: Tomcat JNDI hay application-managed.
- [ ] Nếu Tomcat factory tạo JNDI DataSource, driver ở Common loader mà factory có thể nhìn thấy.
- [ ] Nếu pool do WAR sở hữu, driver có thể ở `WEB-INF/lib` và phải được dọn khi redeploy.
- [ ] Không đóng gói trùng driver ở Common và WAR khi không có lý do được kiểm chứng.
- [ ] Quyết định `CATALINA_BASE/lib` hay `CATALINA_HOME/lib` theo vòng đời instance.
- [ ] Khai báo đúng `Resource.name`, `resource-ref` và `java:comp/env`.
- [ ] Không nhầm `javax.sql.DataSource` với namespace Jakarta Servlet mới.
- [ ] Chọn đúng factory DBCP 2/Tomcat JDBC Pool; không trộn thuộc tính các pool.
- [ ] JDBC URL, driverClassName, port và DB name đã được xác minh.
- [ ] DB credentials theo least privilege, lấy từ secret/property source được quản trị.
- [ ] TLS database connection và xác minh hostname/certificate phù hợp với driver.
- [ ] Đặt `maxTotal` dựa vào số nodes và giới hạn connection của DB.
- [ ] Cấu hình `maxWaitMillis`, validation, idle/eviction theo nhu cầu thực tế.
- [ ] Mọi Connection/Statement/ResultSet được đóng bằng try-with-resources.
- [ ] Không giữ Connection trong HttpSession, singleton hoặc task nền không có lifecycle.
- [ ] SQL dùng PreparedStatement; có kiểm tra role, owner và tenant ở tầng nghiệp vụ.
- [ ] Transaction có commit/rollback rõ, không giữ connection trong network calls dài.
- [ ] Có metrics active/idle/waiters, query latency, timeout và DB connections.
- [ ] Không dùng `removeAbandoned` vô tội vạ trên transaction dài.
- [ ] Phân biệt lỗi JNDI binding, driver classloading, pool exhaustion và DB network.
- [ ] Dùng readiness/liveness hợp lý, không gây restart storm khi DB tạm lỗi.
- [ ] Driver JAR read-only với runtime account, không tải/thay JAR tùy tiện.
- [ ] Có kế hoạch restart/rolling rollout khi đổi driver trong Common.
- [ ] Kiểm thử redeploy, DB restart, TLS failure, credential rotation và pool exhaustion.
- [ ] Không log password, token, JDBC secret hoặc dữ liệu cá nhân trong lỗi kết nối.

**JNDI giúp ứng dụng truy cập một DataSource qua tên logic, nhưng việc JDBC driver hoạt động hay không phụ thuộc vào classloader của bên tạo kết nối.** Với `DataSource` do Tomcat quản lý, JDBC driver thường phải nằm trong **Common ClassLoader** (`CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib`); với pool do WAR tự quản lý, `WEB-INF/lib` thường phù hợp hơn. Phân biệt rõ ownership, vị trí JAR và vòng đời pool sẽ giúp tránh lỗi `No suitable driver`, cạn connection và memory leak khi vận hành Tomcat production.
