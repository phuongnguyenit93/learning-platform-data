# Khai báo DataSource trong Context

Một ứng dụng Java web thường cần kết nối tới cơ sở dữ liệu để xử lý đơn hàng, quản lý tài khoản hoặc lưu thông tin phiên nghiệp vụ. Nếu mỗi Servlet tự gọi `DriverManager.getConnection()` và giữ username/password trong mã nguồn, ứng dụng dễ gặp các vấn đề: mở kết nối tốn thời gian, sử dụng quá nhiều kết nối đồng thời, khó đổi môi trường triển khai, rò rỉ credential và khó giám sát pool.

**Apache Tomcat** hỗ trợ khai báo tài nguyên JDBC `DataSource` ở cấp **Context**, đưa tài nguyên đó vào **JNDI naming environment** của từng web application. Ứng dụng chỉ cần tra cứu một tên logic như `java:comp/env/jdbc/OrdersDB` để lấy pool kết nối do container khởi tạo và quản lý theo vòng đời ứng dụng.

Bài này thuộc chương **JNDI và tài nguyên** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, nhằm học kiến trúc và vận hành Tomcat như servlet container: từ Connector, vòng đời Servlet, classloader và triển khai WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Trọng tâm là **khai báo DataSource trong Context** đúng cách, sử dụng qua API chuẩn, chọn pool phù hợp, bảo vệ thông tin đăng nhập và điều tra lỗi ở môi trường triển khai thật.

## 1. Kết quả cần đạt

Sau bài học, người đọc có thể:

1. Phân biệt `javax.sql.DataSource`, JDBC driver, connection pool, JNDI và Tomcat Context.
2. Giải thích cách `<Resource>` trong `<Context>` ánh xạ thành tên `java:comp/env/jdbc/...`.
3. Tạo cấu hình DataSource với Tomcat DBCP 2 ở đúng Context của WAR.
4. Khai báo `<resource-ref>` trong `WEB-INF/web.xml` và lookup bằng Java/Jakarta Servlet.
5. Biết khi nào JDBC driver cần đặt ở `$CATALINA_BASE/lib` thay vì `WEB-INF/lib`.
6. Phân biệt Tomcat DBCP 2 với Tomcat JDBC Pool và không trộn thuộc tính hai factory.
7. Giải thích phạm vi Context resource và sự khác biệt với `GlobalNamingResources` / `ResourceLink`.
8. Thiết kế pool sizing, timeout, validation và lifecycle hợp lý.
9. Chẩn đoán `NameNotFoundException`, lỗi driver, xác thực database và pool exhaustion.
10. Vận hành an toàn với credential management, TLS, logging, metrics và readiness checks.

## 2. Năm khái niệm dễ nhầm

| Khái niệm | Bản chất | Vai trò khi Tomcat truy cập database |
|---|---|---|
| **JDBC driver** | Thư viện cung cấp implementation JDBC cho database cụ thể | Ví dụ `org.postgresql.Driver` hiểu PostgreSQL wire protocol |
| **Connection** | Một kết nối tới database | Dùng để thực hiện SQL, transaction và lấy kết quả |
| **DataSource** | Java API cung cấp connection | Ứng dụng gọi `getConnection()` |
| **Connection pool** | Bộ quản lý và tái sử dụng connection | Giới hạn tổng connection, wait queue, validation, eviction |
| **JNDI** | Naming/directory API để tìm object qua tên | Ứng dụng lookup `java:comp/env/jdbc/OrdersDB` |

Trong Java SE/EE/Jakarta EE, interface `DataSource` nằm trong gói **`javax.sql.DataSource`**. Tên gói này vẫn là `javax.sql` kể cả khi Servlet dùng `jakarta.servlet.*` trên Tomcat 10/11. **Không đổi nó thành `jakarta.sql.DataSource`**, vì đó không phải API JDBC chuẩn.

### 2.1. DataSource không nhất thiết có pool

`javax.sql.DataSource` chỉ là hợp đồng lấy `Connection`; nó không tự bảo đảm connection pooling. Một implementation có thể tạo connection mới mỗi lần, còn một `BasicDataSource` của DBCP 2 hoặc `DataSource` từ Tomcat JDBC Pool có thể tái sử dụng physical connections.

Tomcat thường dùng DataSource **kèm pool** để tránh overhead mở kết nối và kiểm soát tải lên database, nhưng đây là một quyết định về **factory/implementation**.

### 2.2. JNDI là tên logic, không phải địa chỉ database

Tên:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

không chứa hostname, port, password hay loại database. Các thông số này nằm trong cấu hình tài nguyên mà Tomcat dùng để tạo object. Nhờ vậy cùng một WAR có thể chạy ở dev, staging, production với tên JNDI giống nhau nhưng trỏ tới database khác nhau qua **cấu hình vận hành**.

### 2.3. Context là phạm vi của web application

Trong Tomcat, một `<Context>` tương ứng một web application, thường có context path như `/orders`. Resource khai báo dưới Context thuộc môi trường naming của ứng dụng đó; một WAR khác có thể có resource cùng tên logic nhưng cấu hình khác.

Không nhầm **Tomcat Context** với `javax.naming.Context`: cùng từ “Context” nhưng đối tượng khác nhau. `<Context>` là cấu hình web application của Tomcat; `javax.naming.Context` là API dùng để lookup tên JNDI.

## 3. Luồng từ Servlet đến database

~~~mermaid
flowchart TD
    A[Client HTTP request] --> B[Tomcat Connector / Catalina]
    B --> C[Servlet / service in orders.war]
    C --> D[InitialContext lookup]
    D --> E[java:comp/env/jdbc/OrdersDB]
    E --> F[Context Resource factory]
    F --> G[Tomcat DBCP2 or Tomcat JDBC Pool]
    G --> H[JDBC driver]
    H --> I[(PostgreSQL / MySQL / database)]
    G -->|borrow| C
    C -->|Connection.close returns to pool| G
~~~

Đây là sơ đồ logic, không phải call stack chính xác từng method. Ở lần lookup, Tomcat có thể tạo object DataSource thông qua JNDI object factory; pool có thể chỉ mở physical connections khi được yêu cầu lần đầu hoặc theo thông số khởi tạo.

Chu kỳ xử lý một request:

1. Tomcat nhận HTTP request và gọi Servlet.
2. Servlet/service lấy `DataSource` qua JNDI hoặc sử dụng reference đã được khởi tạo trước.
3. Code gọi `dataSource.getConnection()` để **mượn** một connection từ pool.
4. Code thực thi SQL qua `PreparedStatement` và xử lý `ResultSet`.
5. `Connection.close()` được gọi trong `try-with-resources`, thường **trả logical connection về pool**, không nhất thiết đóng physical TCP connection tới database.
6. Pool có thể kiểm tra, tái sử dụng, loại bỏ hoặc tạo mới physical connection khi cần.

**Điểm quan trọng:** quên gọi `close()` trên Connection là một dạng rò rỉ pool connection. Khi số connection bị mượn tăng tới giới hạn, những request sau có thể chờ rồi timeout, dù database vẫn đang chạy tốt.

### 3.1. Biên giới trách nhiệm

| Thành phần | Chịu trách nhiệm chính |
|---|---|
| Tomcat Context | Định nghĩa tên resource và phạm vi ứng dụng |
| JNDI naming | Tra cứu tên và trả object phù hợp |
| Resource factory | Tạo DataSource từ các thuộc tính cấu hình |
| Pool implementation | Tái sử dụng, giới hạn, kiểm tra và đóng physical connections |
| JDBC driver | Giao tiếp với database server |
| Ứng dụng | Dùng connection đúng, transaction, SQL, quyền truy cập dữ liệu |
| Database server | Xác thực database account, transaction, query execution và capacity |

Đưa DataSource vào JNDI **không tự động** làm SQL an toàn khỏi injection, không tự đặt transaction boundaries và không thay thế database schema/permission design.

## 4. Chuẩn bị môi trường và cấu trúc triển khai

Giả sử:

~~~text
Tomcat instance:
  CATALINA_BASE = /srv/tomcat/orders-base
  Connector    = http://127.0.0.1:8080
  Context path = /orders

Application:
  orders.war
    WEB-INF/web.xml
    WEB-INF/classes/com/example/orders/...

Database:
  PostgreSQL
  Host = db.internal.test
  Port = 5432
  Database = orders
  User = orders_app
~~~

`db.internal.test`, `orders_app` và các đường dẫn là ví dụ, không đại diện credential hoặc môi trường thật. Phải có:

- Tomcat/JDK tương thích với WAR và JDBC driver.
- Database instance đang chạy, schema cần thiết đã chuẩn bị.
- Network path từ máy Tomcat tới database được cho phép.
- Database account có quyền tối thiểu đúng với ứng dụng.
- Driver PostgreSQL JDBC version tương thích được cung cấp đúng classloader.
- Một Context descriptor được container đọc cho `/orders`.

### 4.1. Những đường dẫn thường gặp

| Vị trí | Nội dung | Ghi chú |
|---|---|---|
| `$CATALINA_BASE/conf/context.xml` | Default Context config cho nhiều ứng dụng | Cẩn thận khi dùng DataSource chứa credential chung |
| `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` | External Context descriptor riêng cho ứng dụng orders | Thường phù hợp để cấu hình theo môi trường |
| `orders.war/META-INF/context.xml` | Context descriptor đóng gói với WAR | Phụ thuộc `deployXML`/`copyXML` và chính sách Host |
| `$CATALINA_BASE/lib` | JAR dùng ở Common classloader, gồm JDBC driver nếu pool container cần | Không phải nơi lưu mật khẩu |
| `orders.war/WEB-INF/lib` | Thư viện của web application | Được webapp classloader nhìn thấy |
| `orders.war/WEB-INF/web.xml` | Servlet deployment descriptor, gồm `resource-ref` | Không chứa cấu hình Tomcat pool cụ thể |

`CATALINA_HOME` có thể tách khỏi `CATALINA_BASE`; Common loader được cấu hình thông qua `common.loader` trong `catalina.properties`. Cần kiểm tra đúng runtime layout, đặc biệt khi một bản Tomcat binary dùng nhiều BASE instances.

### 4.2. Context descriptor đặt ở đâu?

Ví dụ external descriptor:

~~~text
/srv/tomcat/orders-base/conf/Catalina/localhost/orders.xml
~~~

Tên file thường xác định Context path `/orders` trong layout mặc định (Engine Catalina, Host localhost). Nếu Host tên khác hoặc có versioned parallel deployment, quy tắc tên descriptor khác; đối chiếu tài liệu Context/Host của bản Tomcat thực tế.

Không đặt cả một descriptor được nhúng trong WAR lẫn external descriptor với kỳ vọng chúng tự “merge” toàn bộ cấu hình. Cách Tomcat chọn/copy descriptor phụ thuộc Host deployment settings; nên thiết lập **một nguồn cấu hình có thẩm quyền** cho mỗi môi trường.

## 5. Khai báo DataSource trong `<Context>`

Ví dụ dùng **Tomcat DBCP 2** (factory mặc định thường được Tomcat cung cấp cho `javax.sql.DataSource`) để kết nối PostgreSQL. Đặt XML sau vào Context descriptor của `/orders`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        initialSize="3"
        minIdle="3"
        maxIdle="10"
        maxTotal="30"
        maxWaitMillis="10000"
        validationQuery="SELECT 1"
        validationQueryTimeout="3"
        testOnBorrow="true" />
</Context>
~~~

**Cấu hình trên dành cho phòng lab, không được commit kèm credential thật.** Giá trị `password` chỉ là placeholder cần thay bằng cơ chế cấu hình được bảo vệ. Trong production, phải dùng chính sách secret management, database TLS và quyền tối thiểu; chi tiết an toàn được trình bày ở các mục tiếp theo.

### 5.1. Ý nghĩa các thuộc tính

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `name` | Tên JNDI tương đối với `java:comp/env/` | `jdbc/OrdersDB` |
| `auth` | Ai chịu trách nhiệm cung cấp thông tin authentication cho resource | `Container` |
| `type` | Interface/class JNDI mong đợi trả về | `javax.sql.DataSource` |
| `factory` | Object factory tạo DataSource | `BasicDataSourceFactory` của Tomcat DBCP 2 |
| `driverClassName` | Tên JDBC Driver class | `org.postgresql.Driver` |
| `url` | JDBC URL tới database | `jdbc:postgresql://...` |
| `username`, `password` | Credential database account | Credential do môi trường cung cấp |
| `initialSize` | Số connection có thể tạo ban đầu khi pool được khởi tạo | `3` |
| `minIdle` | Số idle connections pool cố duy trì theo chính sách | `3` |
| `maxIdle` | Trần idle connections giữ lại | `10` |
| `maxTotal` | Trần tổng connections của pool (active + idle) | `30` |
| `maxWaitMillis` | Thời gian tối đa chờ mượn connection khi pool không còn kết nối sẵn | `10000` ms |
| `validationQuery` | SQL nhẹ để kiểm tra connection | `SELECT 1` |
| `validationQueryTimeout` | Timeout của câu validation | `3` giây, tùy driver hỗ trợ |
| `testOnBorrow` | Kiểm tra trước khi cấp connection cho ứng dụng | `true` |

**Cẩn trọng về đơn vị:** `maxWaitMillis` dùng **mili giây**, còn `validationQueryTimeout` của DBCP 2 được cấu hình theo **giây**. Không đặt một giá trị giống nhau rồi giả định chúng có cùng nghĩa.

### 5.2. auth="Container" không phải cơ chế login của người dùng

`auth="Container"` nói về trách nhiệm cung cấp credential cho **resource** JDBC. Nó **không** làm Tomcat tự xác thực HTTP request bằng database này, không tạo Realm, không thiết lập OAuth2, cũng không có nghĩa quyền database tự phản ánh principal đang đăng nhập.

Thông thường cả ứng dụng dùng một database service account có giới hạn quyền. Nếu cần truy cập database theo danh tính từng user, phải thiết kế rõ cơ chế identity propagation và database security; đừng suy ra từ `auth`.

### 5.3. Tại sao dùng tên jdbc/OrdersDB?

`jdbc/OrdersDB` là quy ước tên tương đối trong naming environment, không phải JDBC URL. Với resource này, code lookup:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Tên phân biệt chữ hoa/thường theo semantics JNDI naming của môi trường. `jdbc/ordersDB` hoặc `jdbc/OrdersDb` không đương nhiên giống `jdbc/OrdersDB`; thống nhất tên ở Context, `web.xml` và Java/config framework.

### 5.4. Nên chọn pool size như thế nào?

Các con số `initialSize=3`, `minIdle=3`, `maxTotal=30` chỉ để minh họa. Pool thực tế phải dựa trên:

- Số Tomcat JVM instances và số Context mỗi instance.
- Database `max_connections`/dịch vụ database có giới hạn connection.
- Số connection mà admin, migration, monitoring và các services khác cần dành riêng.
- Độ dài transaction và query latency.
- Worker concurrency và khả năng đáp ứng của database.
- Mức concurrency dự kiến khi một node bị loại khỏi load balancer.

**Tăng `maxTotal` không tự làm database xử lý nhanh hơn.** Một pool quá lớn có thể tăng lock contention, memory, transaction concurrency và gây database overload.

## 6. JDBC driver và classloader trong Tomcat

Một cấu hình `driverClassName="org.postgresql.Driver"` không có tác dụng nếu JVM không tải được driver class. Với DataSource do **container-managed JNDI factory** khởi tạo, vị trí đặt JAR đặc biệt quan trọng.

### 6.1. Vì sao thường đặt driver trong CATALINA_BASE/lib?

Trong Tomcat độc lập, các resource factories như DBCP 2 thường được tải ở **Common classloader**. Driver cũng phải nhìn thấy được từ loader phù hợp để factory khởi tạo connections. Vì thế tài liệu Tomcat hướng dẫn đặt JDBC driver JAR ở thư mục thư viện chung cho kiểu cấu hình này, ví dụ:

~~~text
$CATALINA_BASE/lib/postgresql-driver.jar
~~~

hoặc một vị trí được định nghĩa rõ trong `common.loader`.

Một cấu trúc ví dụ:

~~~text
CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── orders.xml
├── lib/
│   └── postgresql-driver.jar
└── webapps/
    └── orders.war
~~~

Tên file `postgresql-driver.jar` chỉ minh họa. Ở thực tế, tên thường chứa phiên bản artifact. Đảm bảo version driver tương thích JDK và database.

**Không giả định driver trong `WEB-INF/lib` luôn đủ** khi resource factory thuộc Common loader. Cơ chế classloading Tomcat phụ thuộc resource factory, classloader và cấu hình, nhưng dùng driver từ Common loader là lựa chọn dễ kiểm soát cho một JNDI DataSource quản lý ở cấp container.

### 6.2. Driver trong WEB-INF/lib có dùng được không?

Nếu ứng dụng **tự tạo DataSource và pool** (ví dụ HikariCP trong application), driver trong `WEB-INF/lib` có thể hoàn toàn hợp lý vì webapp classloader trực tiếp quản lý các thư viện đó.

Ngược lại, với JNDI Resource do Tomcat factory tạo, đặt driver chỉ trong WAR có thể dẫn đến `ClassNotFoundException`, `No suitable driver` hoặc việc pool không kết nối được. Đây là khác biệt về **ai sở hữu pool**:

| Mô hình | Pool được tạo bởi | Vị trí driver thường dùng |
|---|---|---|
| Tomcat DBCP 2 qua `<Resource>` | Container JNDI factory | Common loader (`CATALINA_BASE/lib` hoặc `common.loader`) |
| Tomcat JDBC Pool qua `<Resource>` | Container JNDI factory | Thường Common loader |
| Pool do Spring/ứng dụng tạo | Web application/framework | `WEB-INF/lib` hoặc classpath ứng dụng |

Không đặt nhiều phiên bản driver giống nhau ở cả Common và WAR nếu không có mục tiêu rõ, vì các class cùng tên ở hai loaders có thể tạo hành vi khó chẩn đoán hoặc memory leak khi redeploy.

### 6.3. Driver và javax/jakarta

Tomcat 10.1/11 sử dụng `jakarta.servlet.*` cho Servlet API, nhưng JDBC driver vẫn implement các interface `java.sql.*` và `javax.sql.*` của Java SE. Chuyển từ Tomcat 9 sang 10/11 không đồng nghĩa cần tìm một “Jakarta JDBC driver” khác chỉ vì tên package thay đổi ở Servlet layer.

### 6.4. Đừng sao chép driver JAR vào JVM đang chạy rồi coi đã nạp

Nếu đặt một driver mới trong `$CATALINA_BASE/lib` khi Tomcat đã khởi động, Common loader thường không tự quét lại và nạp mọi JAR mới theo mong muốn. Hãy thay đổi qua quy trình deployment được kiểm soát và restart Tomcat khi cần thay classpath cấp Common. Chỉ redeploy WAR không bảo đảm Common loader được tạo lại.

## 7. Khai báo resource-ref trong web.xml

Ứng dụng Java web nên mô tả dependency JNDI với Servlet deployment descriptor khi cần portably nhận biết resource mà nó sử dụng:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <resource-ref>
        <description>Orders application JDBC connection pool</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
        <res-sharing-scope>Shareable</res-sharing-scope>
    </resource-ref>
</web-app>
~~~

Đây là ví dụ dùng Jakarta Servlet 6.0. Ở Tomcat 9 (Servlet 4), namespace/schema `web.xml` cần tương ứng với Java EE/Servlet generation mà application thực sự sử dụng. **`res-type` vẫn là `javax.sql.DataSource` ở cả hai.**

### 7.1. web.xml và Context XML không thay thế cho nhau

| Tệp | Vai trò |
|---|---|
| `WEB-INF/web.xml` | Ứng dụng **khai báo nhu cầu** tên/resource type/auth scope theo Servlet specification |
| Tomcat `<Context><Resource>` | Container **cung cấp implementation và cấu hình thực tế**: factory, driver, URL, credential, pool size |

Chỉ thêm `<resource-ref>` không tạo ra một pool hoạt động nếu Tomcat chưa cung cấp resource tương ứng. Ngược lại, Tomcat có thể expose resource theo cấu hình mà ứng dụng lookup được trong một số trường hợp, nhưng khai báo `resource-ref` vẫn là cách biểu đạt dependency rõ ràng và portable.

### 7.2. res-sharing-scope

`Shareable` là lựa chọn thông dụng: thành phần ứng dụng có thể cùng dùng một resource theo ranh giới naming của Context. Điều này không đồng nghĩa mọi Context trên Tomcat **dùng cùng một DataSource object**; mỗi Context thường có naming environment riêng.

Đừng dùng một thuộc tính scope trong `web.xml` để thay thế thiết kế pool và isolation ở Tomcat configuration.

### 7.3. @Resource injection

Ở các môi trường tương thích Jakarta Annotations và container integration, một thành phần do container quản lý có thể dùng injection:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrderRepository {
    @Resource(name = "jdbc/OrdersDB")
    private DataSource dataSource;
}
~~~

**Giới hạn quan trọng:** ví dụ này chỉ minh họa cú pháp và **không bảo đảm** injection xảy ra nếu `OrderRepository` là một object được tạo bằng `new` trong code ứng dụng. Injection được container hỗ trợ với những component và vòng đời phù hợp, chẳng hạn Servlet/Filter/Listener được quản lý hoặc framework có tích hợp JNDI.

Với POJO/service không do container quản lý, ưu tiên nhận DataSource qua constructor từ component được cấu hình/injected, thay vì trông cậy container tự đi tìm mọi field annotation.

## 8. Tra cứu DataSource qua JNDI bằng Java

### 8.1. Lookup đúng tên

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class OrdersDataSourceLookup {
    private OrdersDataSourceLookup() {}

    public static DataSource lookup() throws NamingException {
        Context naming = new InitialContext();
        return (DataSource) naming.lookup(
                "java:comp/env/jdbc/OrdersDB");
    }
}
~~~

Cách khác có thể lookup environment root trước:

~~~java
Context init = new InitialContext();
Context env = (Context) init.lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/OrdersDB");
~~~

Hai cách đều dùng tên tài nguyên tương đối với `java:comp/env`. Trong Servlet, `InitialContext` dùng naming environment mà Tomcat chuẩn bị cho application; ngoài Tomcat hoặc trong unit test Java SE thuần, naming provider có thể không tồn tại và lookup sẽ thất bại.

### 8.2. Lấy DataSource một lần, mượn Connection mỗi lần cần

Một Servlet có thể lookup khi khởi tạo rồi dùng DataSource thread-safe theo hợp đồng của pool:

~~~java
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

@WebServlet("/orders/count")
public class OrderCountServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException exception) {
            throw new ServletException(
                    "Required JNDI DataSource is not configured",
                    exception);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        String sql = "SELECT COUNT(*) FROM orders";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement query = connection.prepareStatement(sql);
             ResultSet results = query.executeQuery()) {

            results.next();
            long count = results.getLong(1);
            response.setContentType("text/plain; charset=UTF-8");
            response.getWriter().println(count);
        } catch (SQLException exception) {
            getServletContext().log("Database operation failed", exception);
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "Service temporarily unavailable");
        }
    }
}
~~~

Đoạn code có thể được biên dịch khi dự án có Jakarta Servlet API và JDBC API tương ứng, cùng bảng `orders` trong schema. Nó minh họa lookup ở `init()` và đóng resources với `try-with-resources`. Trong production cần thêm authentication/authorization, service/repository layer, timeout, caching nếu thích hợp và error handling thống nhất.

**Điểm an toàn:** không trả `SQLException.getMessage()` trực tiếp cho HTTP client; exception có thể chứa JDBC URL, schema, tên bảng hoặc thông tin nhạy cảm. Log nội bộ có request ID và cơ chế redaction.

### 8.3. Không giữ Connection làm field chung trong Servlet

Servlet instance thường xử lý nhiều request đồng thời. Mã sau là **sai**:

~~~java
public class UnsafeOrderServlet extends HttpServlet {
    private Connection sharedConnection; // Không chia sẻ như thế này.

    // Mỗi thread/request dùng cùng Connection,
    // dễ xung đột transaction và close từ request khác.
}
~~~

Hãy chia sẻ `DataSource`, **không chia sẻ một `Connection` đang dùng giữa các request threads**. Mượn một connection khi cần và trả lại ngay sau khi hoàn tất phần DB work.

### 8.4. PreparedStatement và quyền truy vấn

~~~java
String sql = "SELECT id, total FROM orders WHERE tenant_id = ? AND id = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, tenantId);
    statement.setLong(2, orderId);

    try (ResultSet result = statement.executeQuery()) {
        // Đọc record nếu tồn tại và đã xác minh tenantId thuộc principal.
    }
}
~~~

`PreparedStatement` giúp bind dữ liệu và giảm rủi ro SQL injection khi dùng đúng. Tuy nhiên **DataSource/connection pool không tự làm authorization**: phải kiểm tra user có quyền với tenant và order, không chỉ lấy tenant ID từ HTTP header không đáng tin.

### 8.5. Transaction: commit, rollback và autoCommit

JDBC `Connection` thường có `autoCommit=true` mặc định; nếu một nghiệp vụ gồm nhiều SQL cần atomic, ứng dụng hoặc framework phải xác định transaction boundary:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Thực thi các câu SQL thuộc cùng một nghiệp vụ.
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

Đây là skeleton minh họa; ứng dụng thực phải đặt exception handling, isolation level, transaction timeout và business semantics phù hợp. Pool có thể reset một số connection states khi trả lại, nhưng không nên dựa vào reset để chữa mọi thiếu sót transaction. Với Spring hoặc JTA integration, thường để transaction manager quản lý connection/transaction theo hợp đồng của framework.

## 9. Vòng đời của Context resource

~~~mermaid
sequenceDiagram
    participant T as Tomcat Context
    participant N as JNDI naming environment
    participant P as DataSource pool
    participant A as Servlet
    participant D as Database
    T->>N: Register jdbc/OrdersDB Resource definition
    A->>N: lookup java:comp/env/jdbc/OrdersDB
    N->>P: Resolve/create DataSource via factory
    P-->>A: DataSource reference
    A->>P: getConnection()
    P->>D: Open or reuse physical connection
    P-->>A: Logical Connection
    A->>D: SQL through connection
    A->>P: Connection.close()
    Note over P: Return connection to pool
    T->>P: Context stop/undeploy lifecycle
    P->>D: Close managed physical connections
~~~

Thời điểm tạo physical connections và cleanup chính xác phụ thuộc factory/pool implementation, Context lifecycle và cách object được tham chiếu. Trong mô hình JNDI resource thông thường, Tomcat quản lý factory/naming resources theo vòng đời tương ứng; ứng dụng **không nên tự đóng cả DataSource pool** khi Servlet hoàn tất một request.

### 9.1. Context reload/redeploy

Khi redeploy WAR, Tomcat có thể tạo webapp classloader và naming environment mới. Các object hoặc background threads từ lần deploy cũ giữ DataSource/Connection có thể gây:

- Connection không được trả lại pool.
- Driver hoặc worker threads còn sống sau Context stop.
- Pool cũ giữ kết nối database, làm số connection ở database tăng.
- Memory leak vì reference tới webapp classloader cũ.

Vì vậy cần đóng `Connection`, `Statement`, `ResultSet` đúng lúc; dừng executors và unregister callbacks do ứng dụng tạo khi stop. Tomcat có một số cơ chế phát hiện leak nhưng không thể thay thế kỷ luật quản lý resource.

### 9.2. Không dùng startup hook để chạy migration dài trên mọi node

Nếu mọi Context `init()` đồng thời chạy schema migration, nhiều Tomcat instances có thể tranh chấp database. Nên có quy trình migration/locking chính thức trong deployment pipeline, sau đó các instances được khởi tạo theo schema version phù hợp.

Một health/readiness endpoint có thể báo unready cho đến khi critical configuration hoàn tất, nhưng **không nên** biến mỗi health probe thành thao tác migration.

### 9.3. Resource theo Context khác Resource toàn JVM

Hai ứng dụng `/orders` và `/reports` có thể đều lookup `java:comp/env/jdbc/OrdersDB` nhưng nhận hai DataSource khác nhau nếu mỗi Context có `<Resource>` riêng. JNDI relative name giống nhau **không chứng minh physical pool giống nhau**.

Nếu cố tình chia sẻ một Global DataSource, phải dùng cấu hình GlobalNamingResources và ResourceLink rõ ràng như mục tiếp theo; xem kỹ ảnh hưởng bảo mật và capacity khi nhiều WAR dùng cùng pool.

## 10. GlobalNamingResources và ResourceLink

Tomcat hỗ trợ khai báo resource ở cấp `<GlobalNamingResources>` của `server.xml`, sau đó một Context ánh xạ tên local bằng `<ResourceLink>`.

### 10.1. Khai báo global DataSource

Ví dụ một phần của cấu hình `server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource
        name="jdbc/GlobalOrders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="10000" />
</GlobalNamingResources>
~~~

Đây là **snippet**, không thay thế toàn bộ `server.xml` và không được tạo nhiều `<GlobalNamingResources>` trùng lặp. Credential placeholder không dùng trong production. Quy tắc cấu hình thực tế phải tuân theo Tomcat version và nhà vận hành.

### 10.2. ResourceLink trong Context

~~~xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/GlobalOrders"
        type="javax.sql.DataSource" />
</Context>
~~~

Ứng dụng vẫn lookup:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

`name` là tên **local** mà WAR nhìn thấy; `global` trỏ tới tên resource ở `GlobalNamingResources`. Không gọi trực tiếp `java:comp/env/jdbc/GlobalOrders` chỉ vì global resource tồn tại, trừ khi Context có local link theo tên ấy.

### 10.3. Ưu điểm và rủi ro

| Lựa chọn | Ưu điểm | Đánh đổi |
|---|---|---|
| `<Resource>` riêng trong từng Context | Dễ cách ly account, maxTotal, lifecycle, version | Nhiều cấu hình nếu có nhiều WAR |
| `GlobalNamingResources` + `ResourceLink` | Có thể chia sẻ cấu hình/object/pool theo implementation | Coupling giữa ứng dụng, role/credential chung và pool contention |

Global resource không tự động cho mọi Context truy cập: Context phải có ResourceLink phù hợp. Tuy vậy, nếu nhiều ứng dụng được link tới cùng một pool thực tế, một ứng dụng chiếm connections có thể ảnh hưởng ứng dụng khác. Với các ứng dụng có ranh giới bảo mật/tenant khác nhau, **ưu tiên database principals và pools độc lập** trừ khi có lý do rõ ràng để chia sẻ.

### 10.4. Cấu hình thay đổi cần restart ở phạm vi nào?

Sửa `server.xml`/GlobalNamingResources thường liên quan vòng đời toàn Tomcat và có thể yêu cầu restart instance. Sửa Context descriptor có thể trigger reload/redeploy theo Host policy. Không kỳ vọng việc sửa file XML live luôn có hiệu lực tức thì hoặc cập nhật một object pool đã được khởi tạo từ trước. Thay đổi cấu hình pool trong production nên theo quy trình có kiểm soát, gồm health check, draining và rollback.

## 11. So sánh Tomcat DBCP 2 và Tomcat JDBC Pool

Tomcat có hai lựa chọn phổ biến khi cần pool qua JNDI:

1. **Tomcat DBCP 2**, dựa trên Apache Commons DBCP 2 được Tomcat repackaged.
2. **Tomcat JDBC Pool**, một implementation riêng của dự án Tomcat, thường được phân phối qua thành phần `tomcat-jdbc`.

Hai implementation đều có thể trả `javax.sql.DataSource`, nhưng **không dùng cùng toàn bộ các tên thuộc tính**.

### 11.1. Mẫu DBCP 2

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          maxIdle="10"
          minIdle="3"
          maxWaitMillis="10000"
          testOnBorrow="true"
          validationQuery="SELECT 1" />
~~~

Ở đây:

- `maxTotal` là giới hạn tổng connections trong pool.
- `maxWaitMillis` là thời gian chờ tối đa để mượn connection.
- Các thuộc tính eviction/abandoned connection phải dùng tên theo **DBCP 2**.

### 11.2. Mẫu Tomcat JDBC Pool

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          initialSize="3"
          minIdle="3"
          maxIdle="10"
          maxActive="30"
          maxWait="10000"
          testOnBorrow="true"
          validationQuery="SELECT 1"
          validationInterval="30000" />
~~~

Đây là ví dụ **thay thế** cho `Resource` DBCP 2, không phải một resource khác có thể khai báo **cùng tên trong cùng Context**. Nó giả định `org.apache.tomcat.jdbc.pool.DataSourceFactory` có sẵn trong classpath được Tomcat resource factory nhìn thấy. Tùy distribution/phiên bản, có thể cần cung cấp JAR Tomcat JDBC Pool phù hợp.

### 11.3. Những khác biệt quan trọng

| Khái niệm | DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Factory | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| Giới hạn tổng connection | `maxTotal` | `maxActive` |
| Thời gian chờ mượn connection | `maxWaitMillis` | `maxWait` |
| Số idle connection | `minIdle` / `maxIdle` | `minIdle` / `maxIdle` |
| Kiểm tra khi mượn | `testOnBorrow` / `validationQuery` | `testOnBorrow` / `validationQuery` |
| Các tối ưu/giám sát riêng | Thuộc tính DBCP 2 | `validationInterval`, `jdbcInterceptors`, JMX options... |

Không chuyển nguyên `maxTotal` sang Tomcat JDBC Pool hoặc `maxActive` sang DBCP 2 mà không kiểm tra factory có nhận thuộc tính ấy không. **Thuộc tính XML không được factory nhận có thể bị bỏ qua hoặc gây cảnh báo/lỗi**, tùy implementation và phiên bản.

### 11.4. Chọn pool nào?

Nếu đang dùng Tomcat standalone và nhu cầu tiêu chuẩn, DBCP 2 là lựa chọn dễ hiểu và thường có sẵn. Tomcat JDBC Pool có thể hữu ích khi cần tính năng riêng như JDBC interceptors hoặc chính sách validation cụ thể. Nếu ứng dụng đã có Spring Boot/HikariCP do framework quản lý, cần cân nhắc sử dụng **một** nguồn pool có thẩm quyền thay vì vô tình tạo hai pools độc lập cho cùng database.

Chọn pool sau khi:

- Kiểm tra phiên bản Tomcat, sự có mặt của factory JAR và support policy.
- Benchmark dưới workload thực tế; không suy luận performance chỉ từ tên thư viện.
- Xem tài liệu về timeout, abandoned connection, reset state và JMX.
- Xác định ai sở hữu lifecycle, metrics và secrets.

## 12. Tính kích thước pool theo toàn hệ thống

Một sai lầm phổ biến là chỉ xem `maxTotal` trên một Context, quên rằng nhiều Tomcat instances và ứng dụng khác cũng sử dụng database.

Giả sử:

~~~text
Tomcat instances                       = 4
Max connections per OrdersDB pool      = 25
Potential OrdersDB connections         = 4 * 25 = 100
Connections reserved for other apps    = 25
Database/admin/migration reserve       = 10
Estimated peak budget                  = 135
~~~

Ví dụ giả định database được cấu hình hỗ trợ số connection cao hơn budget này với headroom thích hợp, nhưng không suy ra “135 là giá trị tối ưu”. Số kết nối đang mở thực tế phụ thuộc khởi tạo pool, idle eviction, workload và chính sách kết nối.

### 12.1. Vì sao maxThreads không phải maxTotal?

Một Tomcat Connector có `maxThreads=200` không có nghĩa phải cấu hình `maxTotal=200`. Nhiều request có thể không gọi database, và với workload khác, thời gian mỗi query, số transactions đồng thời cùng database capacity quyết định pool size.

Nếu DB pool chỉ có 25 connections, request thứ 26 cần connection có thể **chờ** theo maxWaitMillis. Đó có thể là cơ chế backpressure hợp lý, thay vì cho hàng trăm transactions cùng làm nghẽn DB.

### 12.2. Các chỉ số cần đo trước khi đổi

| Metric | Câu hỏi |
|---|---|
| Active connections | Có thường xuyên chạm maxTotal không? |
| Idle connections | Có nhiều connections không sử dụng bị giữ quá lâu không? |
| Wait time lấy connection | Request phải chờ pool bao lâu? |
| Borrow timeout count | Bao nhiêu request hết thời gian chờ pool? |
| Query latency p95/p99 | DB đang chậm hay chỉ là pool nhỏ? |
| Transaction duration | Application giữ connection lâu bất thường không? |
| Connection creation failures | Driver/network/database auth có vấn đề không? |
| Database max connections usage | Cả hệ thống có vượt budget không? |

Không tăng `maxTotal` để chữa một connection leak. Nếu connections bị mượn không được trả, tăng trần chỉ trì hoãn lỗi trong khi mở rộng tác hại lên database.

### 12.3. Long transactions và connection starvation

Một request bắt đầu transaction rồi gọi HTTP API bên ngoài trong khi vẫn giữ connection có thể chiếm pool trong nhiều giây. Khi nhiều request làm vậy, pool dễ cạn ngay cả khi SQL statements ngắn.

Khuyến nghị:

- Chỉ lấy connection khi cần DB work.
- Giữ transaction boundaries ngắn, có timeout phù hợp.
- Không làm network I/O kéo dài trong transaction nếu có thể tránh.
- Phân tách batch/report jobs có query nặng và pool riêng khi hợp lý.
- Xem xét số lượng transactions đồng thời tại database, không chỉ request count.

### 12.4. Rollout nhiều node cần tính cả giai đoạn chồng lấn

Trong blue/green hoặc rolling deployment, có thể tồn tại **cả pools bản cũ và bản mới** cùng lúc. Ví dụ bốn node cũ chưa dừng và bốn node mới đã khởi tạo `initialSize`, tổng connection có thể tăng đột ngột. Kế hoạch capacity phải tính overlap, connection draining và idle eviction; không chỉ steady-state.

## 13. Kiểm tra connection còn sống: validation và eviction

Một connection trong pool có thể bị database, firewall hoặc proxy cắt khi idle quá lâu. Khi ứng dụng mượn lại, câu SQL đầu tiên có thể thất bại nếu pool không kiểm tra hoặc driver không phát hiện socket chết.

### 13.1. testOnBorrow và validationQuery

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          testOnBorrow="true"
          validationQuery="SELECT 1"
          validationQueryTimeout="3" />
~~~

Với DBCP 2, `testOnBorrow=true` yêu cầu validation trước khi cấp connection. `validationQuery` nên là câu SQL nhẹ phù hợp DB, và `validationQueryTimeout` giới hạn thời gian chờ statement nếu JDBC driver hỗ trợ.

Việc validation trên mỗi borrow có thể gây thêm round trip; trong hệ thống nhiều QPS, hãy đo overhead. Một số implementation hỗ trợ chính sách validation interval hoặc sử dụng JDBC `Connection.isValid()` khi không cấu hình query; kiểm tra tài liệu của pool đang dùng.

### 13.2. Idle connection eviction

Ví dụ DBCP 2 cho môi trường cần kiểm tra idle connections:

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          minIdle="3"
          maxIdle="10"
          timeBetweenEvictionRunsMillis="30000"
          minEvictableIdleTimeMillis="600000"
          testWhileIdle="true"
          validationQuery="SELECT 1" />
~~~

`timeBetweenEvictionRunsMillis` điều khiển chu kỳ kiểm tra idle resources; `minEvictableIdleTimeMillis` đặt ngưỡng một connection idle đủ lâu có thể bị loại theo policy. Giá trị `600000` tương đương 10 phút; đó chỉ là ví dụ. Pool có thể có thêm soft eviction policy, minIdle semantics và các default khác — đối chiếu DBCP 2 docs trước khi thay.

### 13.3. Timeouts ở nhiều tầng

| Timeout | Tầng | Giới hạn gì? |
|---|---|---|
| TCP/JDBC connect timeout | JDBC driver/network | Mất bao lâu để thiết lập connection mới |
| Pool `maxWaitMillis` | DBCP 2 | Đợi mượn connection khi pool bận |
| JDBC statement/query timeout | JDBC driver/statement | SQL statement được phép chạy bao lâu |
| Database statement/idle transaction timeout | Database server | Bảo vệ tài nguyên DB |
| HTTP request timeout | Connector/proxy | Request được chờ đến khi nào |
| Transaction timeout | App/framework/transaction manager | Toàn bộ nghiệp vụ/transaction |

**`maxWaitMillis` không phải SQL query timeout.** Một request có thể lấy connection ngay lập tức rồi chạy query rất lâu. Muốn giới hạn query phải cấu hình statement/transaction/database timeout tương ứng.

### 13.4. Leak detection và abandoned connection

DBCP 2 có các cơ chế abandoned connection detection/removal, như `removeAbandonedOnBorrow`, `removeAbandonedOnMaintenance`, `removeAbandonedTimeout` và `logAbandoned` (tùy cấu hình/phiên bản). Chúng hỗ trợ điều tra connection không được trả, nhưng cần cẩn trọng:

- Query/report hợp lệ dài có thể bị hiểu nhầm là abandoned.
- Tắt hoặc đóng connection đang được dùng có thể gây lỗi nghiệp vụ.
- Log stack trace có overhead và có thể chứa thông tin nội bộ.
- Không sử dụng abandoned cleanup để thay việc gọi `close()`.

Chỉ bật cơ chế cưỡng bức thu hồi khi hiểu chính xác workload, timeout và semantics của implementation. Kết hợp logs, thread dumps, active pool counts và review code để tìm nguồn leak.

## 14. Bảo mật DataSource và credential

DataSource có thể chứa database username, password và JDBC URL. Những giá trị này phải được xem là **thông tin hạ tầng nhạy cảm**.

### 14.1. Không lưu password thật trong WAR

Để một WAR có thể chạy ở dev/staging/production, **không** đóng gói DB password hoặc production URL vào `WEB-INF/classes` hay file cấu hình được commit cùng source. Với Tomcat external Context descriptor, đội vận hành có thể kiểm soát thay đổi và quyền file độc lập với build artifact.

Tuy nhiên, việc đưa password vào `conf/Catalina/localhost/orders.xml` vẫn tạo ra **một file chứa bí mật**. Không tự động coi nó an toàn chỉ vì nằm ngoài WAR. Cần:

- Hạn chế quyền đọc chỉ cho user chạy Tomcat và operators được ủy quyền.
- Không đưa secret vào log, ticket, script debug, screenshot hoặc file backup không mã hóa.
- Có quy trình rotation/revocation và bảo vệ database service account.
- Cân nhắc secret manager, external configuration injection hoặc plugin tích hợp với vault được tổ chức hỗ trợ.
- Đảm bảo file không được phục vụ qua web root, Manager download hoặc static file mapping.

### 14.2. Tomcat property replacement không tự đọc mọi environment variable

Một ví dụ mạng thường thấy:

~~~xml
password="SOME_PASSWORD_PLACEHOLDER"
~~~

Không phải mọi bản Tomcat/Context tự động thay placeholder bằng environment variable. Tomcat hỗ trợ cơ chế **property sources**/property replacement qua cấu hình startup, nhưng cách tham chiếu và hỗ trợ nguồn môi trường phụ thuộc phiên bản và property source đã đăng ký.

**Đừng chỉ viết một biểu thức placeholder rồi coi bí mật đã được nạp an toàn.** Hãy xác minh process Tomcat thực sự dùng property source nào, secret có xuất hiện trong process args/JMX/log hay không, và behavior khi secret vắng mặt. Với production, ưu tiên cơ chế cấu hình đã được bộ phận vận hành phê duyệt và kiểm chứng bằng readback/connection test mà không tiết lộ password.

### 14.3. Dùng database account quyền tối thiểu

Tài khoản `orders_app` thường chỉ cần:

- Kết nối tới đúng database/schema.
- Thao tác SELECT/INSERT/UPDATE/DELETE trên các bảng đã được cấp.
- Sử dụng sequence hoặc function cần thiết.
- Không có quyền superuser, tạo/drop database hoặc thay chính sách bảo mật.

Database migrations nên chạy bằng identity riêng được cấp quyền theo quy trình thay đổi, thay vì để account ứng dụng luôn có DDL privilege. Nếu ứng dụng bị tấn công, quyền DB tối thiểu giúp giảm mức độ ảnh hưởng.

### 14.4. Bảo vệ đường truyền Tomcat tới database

HTTP client→Tomcat dùng HTTPS **không đồng nghĩa** Tomcat→database cũng được mã hóa. JDBC URL/driver phải được cấu hình TLS theo database và môi trường. Ví dụ PostgreSQL JDBC có tham số `sslmode`; chế độ xác minh hostname/CA như `verify-full` chỉ hoạt động đúng khi trust material và server certificate được cấu hình thích hợp.

Không chỉ thêm một cờ “ssl=true” tùy ý và mặc định rằng hostname đã được xác minh. Cần kiểm tra:

- Database server cung cấp TLS với certificate hợp lệ.
- Client JDBC dùng truststore/CA phù hợp.
- Hostname/SAN trên certificate được xác thực nếu policy yêu cầu.
- TLS versions/ciphers theo chuẩn tổ chức.
- Service account/credential không đi qua hop không tin cậy.

### 14.5. Chú ý resource descriptor từ WAR

Nếu cho phép WAR tự khai báo `META-INF/context.xml` với JNDI Resource có credential, cần đánh giá ai có quyền đóng gói/triển khai WAR. Một người có quyền sửa WAR và deploy lên Tomcat có thể cố thay Resource configuration theo chính sách Host. Đối với production có yêu cầu tách quyền giữa development và operations, thường để Context descriptor/secret provisioning thuộc hạ tầng và khóa quy trình deploy phù hợp.

## 15. Tích hợp với Spring và ứng dụng đã có pool

Ứng dụng dùng Spring Framework hoặc Spring Boot có thể lấy DataSource từ JNDI thay vì để Spring tự tạo pool từ `spring.datasource.url`, `username` và `password`.

### 15.1. Spring Boot WAR trên external Tomcat

Khi một Spring Boot application được đóng gói WAR và triển khai vào Tomcat standalone, cấu hình có thể dùng:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

Framework sẽ cố resolve JNDI DataSource nếu auto-configuration và dependency phù hợp. Khi đó Tomcat Context sở hữu cấu hình driver, URL, credential và pool.

**Không đồng thời** đặt một bộ `spring.datasource.url`/`username`/`password` khác rồi mặc định framework chắc chắn dùng đúng DataSource đã mong muốn. Hãy kiểm tra bean thực tế, startup log và configuration precedence của phiên bản Spring Boot đang sử dụng.

### 15.2. Spring Framework Java configuration

Nếu không dựa vào Spring Boot auto-configuration, một cấu hình bean có thể lookup JNDI:

~~~java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jndi.JndiObjectFactoryBean;

@Configuration
public class PersistenceConfiguration {
    @Bean
    public JndiObjectFactoryBean ordersDataSource() {
        JndiObjectFactoryBean bean = new JndiObjectFactoryBean();
        bean.setJndiName("java:comp/env/jdbc/OrdersDB");
        bean.setExpectedType(DataSource.class);
        return bean;
    }
}
~~~

Đây là ví dụ cấu hình Spring Framework, không phải class chạy độc lập nếu thiếu Spring dependency. `JndiObjectFactoryBean` sẽ quản lý việc lookup trong vòng đời bean theo cấu hình. Với Spring, cần kiểm tra transaction manager và các repository cùng tham chiếu đúng DataSource.

### 15.3. Embedded Tomcat không mặc nhiên đọc descriptor external

Ứng dụng Spring Boot chạy embedded Tomcat thường **không dùng** `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` của một Tomcat standalone khác. Embedded container được tạo bằng application/framework configuration và cơ chế JNDI naming phải được kích hoạt/đăng ký rõ nếu cần.

Nếu deployment mục tiêu là embedded JAR, thường thuận tiện hơn để framework quản lý DataSource/pool và secrets; chỉ dùng JNDI khi có lý do cụ thể, ví dụ yêu cầu tương thích hạ tầng cũ và đã kiểm thử naming lifecycle của embedded runtime.

### 15.4. Không tạo pool lồng pool

Sai lầm cần tránh:

~~~text
Tomcat DBCP2 DataSource (maxTotal=30)
     -> application wrapper incorrectly creates another pool
         -> JDBC connections borrowed from Tomcat DataSource
~~~

Một số wrapper/pool có thể lấy connection từ DataSource khác. Cấu hình như vậy dễ làm metrics và timeout khó diễn giải, hoặc gây starvation ở tầng trong khi tầng ngoài vẫn còn queue. Nếu ứng dụng muốn dùng JNDI DataSource, hãy để repository/transaction manager sử dụng trực tiếp reference của pool container (hoặc wrapper transaction-aware được framework hỗ trợ), **không chủ động tạo pool thứ hai** nếu không có thiết kế được kiểm chứng.

## 16. Readiness, startup và kiểm tra kết nối

Một Context có thể deploy thành công và JNDI lookup DataSource không ném exception, nhưng database kết nối thất bại khi request đầu tiên gọi `getConnection()`. Vì vậy cần phân biệt:

1. Resource **được khai báo** trong naming environment.
2. Factory **tạo** được DataSource.
3. Pool **lấy được connection** thật.
4. Connection **thực hiện được query** cần thiết.
5. Ứng dụng **sẵn sàng nhận traffic** theo điều kiện nghiệp vụ.

### 16.1. Ví dụ kiểm tra DB có giới hạn

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class DatabaseProbe {
    private final DataSource dataSource;

    public DatabaseProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean canConnect() {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(2);
        } catch (SQLException exception) {
            return false;
        }
    }
}
~~~

`Connection.isValid(2)` yêu cầu JDBC driver xác minh connection với timeout theo **giây**, nhưng mức độ thực thi timeout phụ thuộc driver. Quan trọng: `dataSource.getConnection()` có thể chờ theo **pool maxWaitMillis** và network connect timeout trước cả khi `isValid(2)` chạy. Vì thế đây chỉ là **một phần** của health mechanism bounded, không phải cam kết probe hoàn tất trong đúng 2 giây.

### 16.2. Không query database trên mọi liveness probe

Khi database gián đoạn tạm thời, restart toàn bộ Tomcat không nhất thiết có ích và có thể tạo thác kết nối mới. Hướng thiết kế:

- **Liveness** kiểm tra process/servlet container còn có thể tiến triển.
- **Readiness** kiểm tra khả năng nhận traffic mà nghiệp vụ yêu cầu, có thể phụ thuộc database bắt buộc.
- **Startup probe/initial delay** cho phép ứng dụng warm-up và kết nối ban đầu theo deadline.

Một health loop có timeout, cache trạng thái trong thời gian rất ngắn và stale threshold có thể giảm tải database so với mỗi proxy request đều chạy `SELECT 1`.

### 16.3. Health endpoint không làm lộ thông tin database

Thông thường load balancer chỉ cần HTTP 200 hoặc 503, với response nhỏ như:

~~~text
READY
~~~

hoặc:

~~~text
NOT_READY
~~~

Không trả JDBC URL, username, driver version, full exception stack trace hoặc danh sách network addresses cho health checker không đáng tin. Phân tích lỗi chi tiết nên nằm trong log/metrics nội bộ được bảo vệ.

### 16.4. Kết nối không đồng nghĩa schema đúng

Một connection valid chỉ chứng minh database protocol/connection có thể hoạt động, chưa chứng minh schema migration đã chạy đúng hoặc user có quyền thao tác bảng cần thiết.

Nếu ứng dụng có schema version contract, readiness có thể đánh giá một tín hiệu version đã được kiểm tra khi startup, nhưng **không chạy migrations hay query nặng** mỗi lần probe. Quy trình migration và rollback phải độc lập với pool health.

## 17. Quan sát DataSource và pool trong production

Tomcat/JNDI DataSource không chỉ là cấu hình XML: cần có metrics để giải thích các lỗi pool exhaustion, connection creation failure và database latency.

### 17.1. Những metric có giá trị

| Metric | Ý nghĩa | Tín hiệu cần điều tra |
|---|---|---|
| Active connections | Số connection đang được ứng dụng mượn | Liên tục bằng `maxTotal`/`maxActive` |
| Idle connections | Connections còn sẵn để mượn | Luôn 0 dưới tải cao |
| Borrow wait time | Thời gian chờ pool cấp connection | P95/P99 tăng mạnh |
| Borrow timeouts | Số lần vượt `maxWaitMillis`/`maxWait` | Request bị lỗi do pool full |
| Connection creation time | Tạo physical connection mất bao lâu | DB/network/TLS handshake chậm |
| Validation failures | Connection cũ/hỏng bị phát hiện | Database restart, idle timeout hoặc network issue |
| DB transaction duration | Thời gian giữ connection trong transaction | Query chậm, lock hoặc code giữ connection lâu |
| Database connections used | Tổng kết nối ở DB từ nhiều nguồn | Gần giới hạn connection |
| Tomcat busy threads | Mức độ bận của Servlet worker pool | Request chờ DB có thể giữ thread lâu |
| GC pause / heap | Sức khỏe JVM | Pool metrics có thể bị nhiễu khi pause kéo dài |

### 17.2. JMX không mặc nhiên có cùng MBean ở mọi pool

Tomcat có JMX cho nhiều thành phần và một số pool implementation có hỗ trợ instrumentation/MBeans. Tên MBean, thuộc tính và điều kiện đăng ký khác nhau giữa DBCP 2, Tomcat JDBC Pool và các bản Tomcat.

Đừng viết monitoring rule dựa trên một tên attribute tự đoán. Hãy liệt kê JMX MBeans trong môi trường kiểm thử hợp lệ, đối chiếu version/factory và xác nhận các metric trả về phản ánh đúng **pool thực sự đang phục vụ Context**.

Nếu bật remote JMX, phải bảo vệ đường mạng, authentication, TLS và quyền MBean; đừng công khai RMI/JMX không kiểm soát để lấy một metric pool.

### 17.3. Connection leak khác truy vấn database chậm

Hai tình huống đều có thể tạo active connections cao:

**Leak:** method lấy connection nhưng không gọi `close()` trên code path có exception. Active count tăng và không giảm dù traffic đã ngừng.

**Slow queries:** connection được trả đúng nhưng transaction/statement chiếm nó lâu, nhất là khi lock/contention. Active count giảm sau khi queries hoàn tất hoặc timeout.

Để phân biệt, kết hợp borrow duration, query/DB wait time, thread dump, access log request IDs và code audit. Không sửa vấn đề bằng cách tăng trần pool một cách mù quáng.

### 17.4. Connection identity và thông tin nhạy cảm

Thông tin có thể ghi trong log an toàn:

~~~text
timestamp=2026-11-28T10:00:00Z
application=orders
pool=jdbc/OrdersDB
event=POOL_BORROW_TIMEOUT
wait_ms=10000
max_total=30
active=30
idle=0
request_id=abc-472
~~~

Tránh ghi:

- Full JDBC URL nếu chứa password/query secrets.
- Username/password hoặc database access token.
- Nội dung SQL có PII hay dữ liệu nhạy cảm không được redact.
- Request body, session cookie hoặc Authorization header.

Khi truy vấn performance, sử dụng SQL query fingerprint/statement identifier nếu monitoring hỗ trợ, thay vì ghi plaintext toàn bộ tham số nghiệp vụ.

## 18. Những lỗi phổ biến và hướng xử lý

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
|---|---|---|
| `javax.naming.NameNotFoundException` | Tên `jdbc/OrdersDB` không có, sai Context hoặc thiếu ResourceLink | Đúng `java:comp/env`, tên, Context descriptor đang được dùng |
| `javax.naming.NamingException` | Factory không tạo được resource hoặc naming environment không sẵn | Cause chain, factory class, Context startup logs |
| `ClassNotFoundException: org.postgresql.Driver` | JDBC driver không nhìn thấy từ factory loader | Driver JAR ở Common loader, version và startup |
| `No suitable driver` | JDBC URL/driver/classloader không khớp | Driver artifact, URL prefix, class loading |
| `Cannot create PoolableConnectionFactory` | Không tạo được physical DB connection | Nested SQLException, database auth/network/TLS |
| `FATAL: password authentication failed` | DB account/password sai hoặc auth policy đổi | Credential provisioning, DB auth logs, secret rotation |
| `Connection refused` / connect timeout | DB host/port/firewall/service không sẵn | DNS, routing, DB listener và TCP/TLS |
| `Timeout waiting for idle object` | DBCP2 pool exhausted hoặc connection leak/slow query | maxTotal, active/idle, borrow duration |
| `CannotGetJdbcConnectionException` (Spring) | Spring không lấy được connection | Root SQL/Naming exception, pool metrics |
| `Too many connections` ở DB | Nhiều Tomcat pools hoặc applications vượt DB limit | Tổng toàn cluster, deployment overlap, DB max_connections |
| Connection stale sau idle | Firewall/DB idle timeout, thiếu validation | testOnBorrow, idle checks, network timeouts |
| Lookup được nhưng table không tồn tại | Schema/migration/database name sai | JDBC URL, schema/search_path, migrations |
| Access denied khi query | Database account thiếu grants | Role/privilege tối thiểu, schema permissions |
| Hết connection sau redeploy | Old pool/thread giữ reference hoặc nhiều Context/versions đang chạy | Classloader leak, Context lifecycle, driver registration |
| `ClassCastException` khi lookup | Resource thực không phải DataSource kỳ vọng, duplicate API/loader | type/factory và defining loader |
| Chỉ lỗi trên một node | Descriptor/driver/credential khác node | Config drift, WAR checksum, log node cụ thể |

Chú ý: exception text chính xác có thể khác theo PostgreSQL/MySQL/Oracle driver, Tomcat release, DBCP/JDBC Pool và framework. Khi điều tra, đọc **causal chain** (root cause/SQLState) thay vì chỉ dựa vào lớp exception ngoài cùng.

### 18.1. NameNotFoundException: hướng kiểm tra nhanh

Khi gặp:

~~~text
javax.naming.NameNotFoundException:
Name [jdbc/OrdersDB] is not bound in this Context
~~~

Hãy trả lời:

1. Code có lookup `java:comp/env/jdbc/OrdersDB` hay nhầm `jdbc/OrdersDB` ở global root?
2. Resource được khai trong Context của **đúng WAR/Host** chưa?
3. External descriptor có đang được Tomcat ưu tiên hơn packaged `META-INF/context.xml` không?
4. Resource name có sai chữ hoa/thường không?
5. Nếu dùng global Resource, Context đã có `ResourceLink` chưa?
6. Nếu code chạy trong background thread, nó có còn trong lifecycle/naming context hợp lệ của webapp không?

Không tự chuyển lookup sang một tên global tùy tiện chỉ để né lỗi. Cần sửa mapping theo naming contract đã định.

### 18.2. Lỗi driver xảy ra ở thời điểm nào?

Driver class có thể được kiểm tra khi factory tạo DataSource hoặc khi mở physical connection đầu tiên. Vì vậy, Context deploy thành công **không chứng minh driver đã hoạt động** nếu pool lazy-init và request chưa thực sự mượn connection.

Startup/readiness test cần có phép thử bounded lấy connection trong môi trường staging hoặc production health policy thích hợp. Không thực hiện phép thử bằng một SQL có side effect.

### 18.3. "Connection reset" sau database maintenance

Sau DB failover/restart, các physical connections trong pool có thể trỏ tới server cũ hoặc socket đã bị đóng. Pool cần cơ chế validation/eviction và application cần retry **có giới hạn, theo tính idempotent của nghiệp vụ**.

Không retry mù một POST tạo đơn hàng nếu backend có thể đã commit trước khi kết nối rớt. Phải dùng transaction semantics/idempotency key hoặc workflow phục hồi được thiết kế rõ.

### 18.4. Connection leak sau khi request bị hủy

Nếu request bị timeout hoặc client ngắt kết nối, Servlet code vẫn có thể tiếp tục làm SQL hoặc giữ transaction. Với asynchronous task, cần bảo đảm mọi success/error/timeout paths đều đóng connection và resources trong `finally` hoặc `try-with-resources`.

Đừng giữ `Connection` trong session, static cache hoặc Runnable sống qua Context redeploy.

## 19. Runbook thay đổi DataSource trong production

Một thay đổi nhỏ ở `<Resource>` có thể ảnh hưởng **toàn bộ request cần database**. Nên có quy trình từ chuẩn bị tới xác minh:

### 19.1. Trước khi thay đổi

1. Xác định Context, Host, Tomcat instance và file Context descriptor **đang có hiệu lực**.
2. Ghi lại resource name, factory, driver version và JNDI lookup name, **không** sao chép secret ra ticket.
3. Kiểm tra database/server account, network và TLS, dự kiến connection limit toàn cluster.
4. Kiểm tra pool metrics: active, idle, borrow wait, timeouts và query latency.
5. Xác nhận artifact WAR tương thích schema/driver.
6. Chuẩn bị rollout theo từng node, readiness check, rollback và người phê duyệt.
7. Đối chiếu bản Tomcat, JDK, DBCP/JDBC Pool và driver được hỗ trợ.

### 19.2. Áp dụng theo từng node

~~~mermaid
flowchart TD
    A[Review config and secret source] --> B[Choose one Tomcat node]
    B --> C[Drain node from load balancer]
    C --> D[Apply Context/driver config safely]
    D --> E[Restart/redeploy at correct scope]
    E --> F[Verify Context and JNDI lookup]
    F --> G{Can borrow and validate connection?}
    G -->|No| H[Keep unready, collect logs, rollback]
    G -->|Yes| I[Check schema, transactions and smoke tests]
    I --> J[Readiness passes]
    J --> K[Rejoin with warm-up and observe metrics]
    K --> L[Continue next node only after stable]
~~~

**Không đổi tất cả nodes cùng lúc** khi pool config là một điều kiện sống còn của ứng dụng. Với các hệ thống được quản lý bởi Kubernetes hoặc một orchestrator, nguyên tắc tương tự được thực thi qua readiness và rolling updates, nhưng cơ chế restart/Context descriptor khác Tomcat standalone.

### 19.3. Kiểm tra sau deploy

Theo đúng thứ tự:

1. Không có lỗi parse XML, Resource factory hay driver classloader trong Tomcat startup log.
2. Context `/orders` deploy thành công.
3. `java:comp/env/jdbc/OrdersDB` lookup được.
4. Pool lấy được connection và validation/light query thành công.
5. Schema/database account đúng quyền; một request đọc và một request ghi trong staging/smoke path an toàn hoạt động.
6. Readiness trả 200, load balancer đưa node trở lại pool.
7. Metrics không cho thấy tăng connection count ngoài dự kiến, saturation hoặc leak.
8. Rất ít hoặc không có 500/503/SQL errors mới trong observation window.

Một response HTTP 200 của trang tĩnh không chứng minh DataSource đã hoạt động; cần smoke test thật sự dùng database nhưng không làm thay đổi dữ liệu không mong muốn.

### 19.4. Rollback

Rollback nên bao gồm:

- Trả lại Context descriptor và driver version đã được phê duyệt trước đó.
- Đồng bộ secret/credential nếu đã rotate, không phục hồi password đã bị thu hồi một cách tùy tiện.
- Đảm bảo phiên bản schema vẫn tương thích với WAR/driver cũ.
- Restart/redeploy ở đúng phạm vi và xác minh DataSource object mới.
- Theo dõi số database connections và pool cũ đã đóng.

Không giả định rollback WAR luôn rollback được database schema. Migration có thể không đảo ngược an toàn và cần kế hoạch riêng.

## 20. Thực hành có kiểm chứng

Các bài tập chỉ nên thực hiện trên **môi trường lab/staging** với database thử nghiệm, account ít quyền và cấu hình secrets giả. Không dùng credential hoặc schema production trong ví dụ.

### Bài 1: Khai báo Context DataSource

Chuẩn bị Tomcat, PostgreSQL và một WAR `orders`. Khai báo `<Resource>` trong external Context descriptor:

~~~text
conf/Catalina/localhost/orders.xml
~~~

Dùng DBCP2 với `name="jdbc/OrdersDB"`, `driverClassName="org.postgresql.Driver"`, `maxTotal="10"` và `maxWaitMillis="3000"`. Kiểm tra startup logs và một Servlet lookup `java:comp/env/jdbc/OrdersDB`. Giải thích vì sao tên JNDI không chứa database URL.

### Bài 2: Sai tên JNDI

Giữ Context Resource là `jdbc/OrdersDB` nhưng đổi lookup thành:

~~~text
java:comp/env/jdbc/OrdersDb
~~~

Quan sát exception chain, xác định NameNotFoundException và sửa bằng cách thống nhất name. Không tạo thêm nhiều resource alias chỉ để né lỗi chính tả.

### Bài 3: Thiếu driver

Trong lab cô lập, thử một cấu hình không có PostgreSQL JDBC driver ở Common loader. Quan sát startup/connection error. Sau đó cung cấp đúng driver artifact qua cơ chế Common classpath và restart Tomcat theo quy trình. Phân biệt:

- Tomcat không tìm thấy driver class.
- Driver tìm thấy nhưng database từ chối kết nối.
- Connection thành công nhưng query không có quyền.

Ba trường hợp có nguyên nhân và cách xử lý riêng.

### Bài 4: Giới hạn pool nhỏ

Đặt `maxTotal="2"` và `maxWaitMillis="2000"` trong môi trường staging. Dùng client test giữ hai connections trong một khoảng ngắn được kiểm soát, rồi thử borrow connection thứ ba.

Đo:

- Thời gian chờ.
- Exception/timeout xuất hiện nếu connections không được trả.
- Thời điểm connection thứ ba thành công sau khi một connection được đóng.

Không cố làm cạn pool ở production. Sau thí nghiệm, đóng connections và trả lại cấu hình lab bình thường.

### Bài 5: Thử validation sau restart database

Cho ứng dụng mượn/trả connection, sau đó restart database **trong lab** để tạo idle connection cũ. So sánh hành vi khi bật/tắt validation ở mức kiểm thử. Quan sát lỗi JDBC, latency lấy connection và quá trình pool thay connection.

Giải thích tại sao validation có overhead nhưng giúp giảm khả năng phát connection chết cho request nghiệp vụ.

### Bài 6: So sánh DBCP 2 và Tomcat JDBC Pool

Trên môi trường lab tương thích, tạo hai lần deploy cấu hình pool khác nhau (không cùng lúc cùng tên trong một Context):

~~~text
DBCP2:
  maxTotal=10
  maxWaitMillis=3000

Tomcat JDBC Pool:
  maxActive=10
  maxWait=3000
~~~

Đối chiếu factory class, cách khai báo, metrics và error message. Không trộn `maxActive` với `maxTotal` trong cùng factory rồi dựa vào kết quả mơ hồ.

### Bài 7: Global Resource và ResourceLink

Tạo một `GlobalNamingResources` trong Tomcat lab, một ResourceLink ở Context orders và giữ Java lookup `java:comp/env/jdbc/OrdersDB` không đổi. Thử:

1. ResourceLink trỏ đúng global name.
2. ResourceLink sai global name.
3. Một Context khác không được khai ResourceLink.

Giải thích vì sao global declaration không có nghĩa mọi WAR đều tự thấy resource.

### Bài 8: Quyết định health khi database chậm

Cho database lab mất kết nối tạm thời, so sánh liveness và readiness. Giải thích vì sao một lỗi DB có thể khiến readiness trả 503 nhưng liveness vẫn pass để tránh restart storm. Thiết kế bounded timeout/health caching và tiêu chí làm mới trạng thái.

### Bài 9: Tính budget nhiều instances

Giả sử 4 Tomcat instances, mỗi Context dùng pool maxTotal=25, thêm một reporting service pool 20 và 10 connections dành riêng cho admin/migration. Hãy xác định tổng upper bound dự kiến và so với database connection budget. Sau đó mô phỏng blue/green rollout có thêm 2 nodes mới: đánh giá rủi ro connection spike do `initialSize` và warm-up.

## 21. Những hiểu nhầm cần tránh

**“DataSource và connection pool là một.”** Không. DataSource là interface; pooling là khả năng của implementation.

**“JNDI name là JDBC URL.”** Không. `java:comp/env/jdbc/OrdersDB` chỉ là naming key; JDBC URL nằm trong Resource configuration.

**“Tomcat 11 đổi javax.sql.DataSource thành jakarta.sql.DataSource.”** Sai. JDBC vẫn thuộc Java SE `javax.sql`.

**“Có resource-ref trong web.xml là database đã kết nối.”** Sai. Resource declaration và pool/driver/database khả dụng là những điều kiện khác nhau.

**“Mọi ứng dụng cùng tên JNDI đều chia sẻ một pool.”** Sai. Context resources được cô lập, trừ khi bạn chủ động liên kết tới global resource hoặc chia sẻ implementation.

**“Đặt driver trong WEB-INF/lib luôn đủ.”** Không. Với container-managed JNDI pool, factory cấp Common có thể không nhìn thấy webapp driver.

**“Spring Boot WAR chạy trong external Tomcat sẽ tự tạo DataSource JNDI từ application.properties.”** Không. Flag JNDI name chỉ yêu cầu lookup; container phải có Resource/ResourceLink tương ứng.

**“Đặt maxTotal bằng maxThreads sẽ tối ưu.”** Không. Database capacity và transaction duration mới là điều kiện chính, ngoài worker count.

**“maxWaitMillis giới hạn thời gian chạy SQL.”** Sai. Nó giới hạn chờ lấy connection; statement/transaction timeout là vấn đề khác.

**“Gọi Connection.close luôn đóng TCP connection tới database.”** Không. Với pooled connection, nó thường trả logical connection về pool.

**“Tăng maxTotal sẽ chữa connection leak.”** Không. Nó có thể khiến database nhanh chóng cạn tài nguyên hơn.

**“Đổi password trong file XML sẽ lập tức cập nhật mọi pool đang chạy.”** Không bảo đảm. Cần xem lifecycle, secret source, Context reload/restart và resource object đã khởi tạo.

**“URL HTTPS của ứng dụng bảo đảm JDBC cũng được mã hóa.”** Không. Database TLS và certificate validation cần được cấu hình ở client JDBC/DB.

**“Một GET /health 200 chứng minh database và schema đúng.”** Không. Chỉ chứng minh đúng những gì health endpoint thực sự kiểm tra.

**“Bật abandoned cleanup càng nhanh càng tốt.”** Không. Threshold quá ngắn có thể ảnh hưởng transaction dài hợp lệ, gây lỗi nghiệp vụ.

## 22. Checklist production

- [ ] Xác định đúng Context, Host, CATALINA_BASE và descriptor được Tomcat đọc.
- [ ] Resource `name`, JNDI lookup và `resource-ref` cùng một tên logic.
- [ ] DataSource `type="javax.sql.DataSource"` đúng với JDBC API.
- [ ] Factory thực tế là DBCP2 hoặc Tomcat JDBC Pool, không trộn thuộc tính.
- [ ] JDBC driver đúng phiên bản/JDK/database, classloader của factory thấy được.
- [ ] Không có driver trùng phiên bản xung đột ở Common và WEB-INF/lib ngoài ý muốn.
- [ ] JDBC URL, database/schema, role và network path đã được kiểm tra.
- [ ] Database account có quyền tối thiểu, không dùng superuser cho ứng dụng.
- [ ] Credential không hardcode trong source/WAR; secret provisioning được bảo vệ.
- [ ] Nếu dùng environment/property placeholders, đã xác nhận Tomcat thực sự resolve đúng và không lộ secret.
- [ ] TLS từ Tomcat đến database được xác minh theo hostname/CA khi cần.
- [ ] Pool size tính theo **tổng số instances và pools**, kể cả rollout overlap.
- [ ] `maxWaitMillis` và query/transaction timeouts được thiết kế riêng.
- [ ] Validation/idle eviction phù hợp database/server idle timeout.
- [ ] Code sử dụng try-with-resources, không chia sẻ Connection qua Servlet threads.
- [ ] Transaction boundaries, rollback và error handling chính xác.
- [ ] Tránh SQL injection và có object/tenant authorization trong tầng nghiệp vụ.
- [ ] Readiness phản ánh database khi cần, nhưng liveness không gây restart storm.
- [ ] Metrics active/idle/borrow wait/error và DB connection usage đã được quan sát.
- [ ] Log không có password, access token, dữ liệu nhạy cảm hoặc JDBC URL chứa secrets.
- [ ] Khi thay Common driver hoặc server.xml đã có kế hoạch restart ở đúng phạm vi.
- [ ] Rolling deploy theo từng node, có drain/readiness/smoke tests và rollback.
- [ ] Khi undeploy, pool/threads/resources được cleanup, không giữ classloader cũ.
- [ ] Documentation pool/driver/Context schema đối chiếu đúng Tomcat version.

## 23. Ghi nhớ

Trong Tomcat, **`<Resource>` dưới `<Context>` định nghĩa một tài nguyên JNDI thuộc web application**. Với JDBC, resource thường có `type="javax.sql.DataSource"` và factory tạo pool DBCP 2 hoặc Tomcat JDBC Pool. Ứng dụng dùng `InitialContext.lookup("java:comp/env/jdbc/OrdersDB")` hoặc injection phù hợp để lấy DataSource, sau đó **mượn Connection và trả lại pool bằng `close()`** khi xử lý xong.

Điểm cần nhớ về deployment là **classloader và lifecycle**: JDBC driver cho container-managed pool phải được factory nhìn thấy (thường qua Common loader); Context resource có phạm vi từng WAR, còn global resource được đưa vào Context qua `ResourceLink`. `web.xml` khai dependency, nhưng cấu hình pool/credential thực tế là trách nhiệm của Tomcat runtime.

Vận hành an toàn đòi hỏi **pool sizing theo toàn cluster, timeout và validation đúng loại, database least privilege, secret/TLS protection và monitoring đầy đủ**. Khi gặp 500/503 hoặc lỗi JNDI, hãy đi lần lượt từ đúng Context name, factory/driver, database connectivity, pool exhaustion tới transaction/query behavior; không tăng maxTotal hoặc restart toàn bộ Tomcat trước khi xác định nguyên nhân.

## Tài liệu tham khảo

- [Apache Tomcat – JNDI Resources HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): naming environment, resource references, DataSource, GlobalNamingResources và ResourceLink.
- [Apache Tomcat – JNDI DataSource HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html): khai báo JDBC pools và các ví dụ DataSource.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): `<Context>`, `Resource`, `ResourceLink` và deployment descriptor.
- [Apache Tomcat – Global Resources Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html): cấu hình global naming resources.
- [Apache Tomcat – JDBC Connection Pool](https://tomcat.apache.org/tomcat-11.0-doc/jdbc-pool.html): factory riêng, properties, validation, interceptors và JMX.
- [Apache Commons DBCP 2 – Configuration](https://commons.apache.org/proper/commons-dbcp/configuration.html): `maxTotal`, `maxWaitMillis`, validation và abandoned connection settings.
- [PostgreSQL JDBC Driver Documentation](https://jdbc.postgresql.org/documentation/): JDBC URL, driver, TLS/SSL và connection options.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): resource references, web.xml, component lifecycle và injection trong Servlet environment.

Các XML, Java và thông số trong bài là ví dụ dùng cho Tomcat/Java hiện đại. Khi triển khai trên Tomcat 9, 10.1 hoặc 11, phải đối chiếu **factory thực có, Servlet descriptor schema, JDK/JDBC driver compatibility và các giá trị mặc định của pool**. Không sử dụng các mật khẩu, địa chỉ hoặc ngưỡng thử nghiệm nguyên trạng cho production.
