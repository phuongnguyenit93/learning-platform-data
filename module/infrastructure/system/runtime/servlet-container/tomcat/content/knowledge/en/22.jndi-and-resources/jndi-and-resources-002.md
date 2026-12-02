# Resource, ResourceLink và tài nguyên dùng chung

Trong ứng dụng web Java chạy trên **Apache Tomcat**, nhiều thành phần cần kết nối tới dịch vụ bên ngoài: cơ sở dữ liệu, SMTP, một đối tượng cấu hình hoặc kho thông tin người dùng. Nếu từng servlet tự tạo JDBC pool, tự đọc mật khẩu kết nối và gắn chặt địa chỉ máy chủ vào mã nguồn, việc triển khai nhiều môi trường sẽ khó kiểm soát. Tomcat cung cấp **JNDI naming context** để ứng dụng yêu cầu một resource qua **tên logic**, trong khi container quyết định resource thật được tạo ở đâu và cấu hình ra sao.

Hai cấu hình quan trọng nhất là:

- **`<Resource>`:** khai báo một tài nguyên và các thuộc tính cần thiết để tạo/sử dụng nó, có thể ở cấp **Context** hoặc trong **GlobalNamingResources** của Server.
- **`<ResourceLink>`:** cho một Context **tham chiếu** tới tài nguyên đã được tạo trong **GlobalNamingResources**. ResourceLink không phải một bản sao riêng của DataSource hay đối tượng đích.

Một database pool được khai báo toàn cục có thể được nhiều WAR cùng sử dụng bằng các ResourceLink riêng. Cách này giảm số pool độc lập nhưng tăng mức phụ thuộc chung: pool cạn, thay đổi cấu hình hoặc credential đều có thể ảnh hưởng đồng thời nhiều ứng dụng. Bài học sẽ chỉ rõ khi nào nên chia sẻ và khi nào nên giữ resource riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt `java:comp/env` của ứng dụng với không gian JNDI toàn cục của Tomcat.
- Giải thích mối quan hệ `web.xml`, `Context`, `Resource`, `GlobalNamingResources` và `ResourceLink`.
- Khai báo và dùng JDBC `DataSource` cục bộ của một WAR.
- Tạo một DataSource global, cấp link cho hai ứng dụng với hai tên logic khác nhau.
- Viết Servlet tra cứu JNDI đúng cách, đóng connection về pool và xử lý lỗi có kiểm soát.
- Phân biệt shared pool, shared credentials, `singleton` và tài nguyên độc lập theo Context.
- Nhận biết vai trò của factory, driver/classloader, lifecycle và secret management.
- Chẩn đoán `NameNotFoundException`, `ClassCastException`, thiếu driver, lỗi pool và conflict cấu hình.
- Lập kế hoạch restart/rolling deploy, giám sát và bảo vệ tài nguyên chung trong production.

## 1. JNDI giải quyết vấn đề gì trong Tomcat?

**JNDI (Java Naming and Directory Interface)** là API thuộc Java SE, điển hình là `javax.naming.InitialContext`, cho phép chương trình tra cứu đối tượng theo một tên. Tomcat cung cấp naming implementation cho các web application được deploy, với một **component environment naming context** riêng cho từng ứng dụng.

Ví dụ code trong WAR chỉ biết tên `jdbc/CatalogDB`, không hardcode:

~~~java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/CatalogDB");
~~~

Ở môi trường development, `jdbc/CatalogDB` có thể trỏ vào PostgreSQL local. Trên staging và production, cùng một WAR và cùng tên logic này có thể được cấu hình thành DataSource tới các hệ thống khác nhau. Chính việc tách **tên resource** khỏi **cấu hình resource** làm cho ứng dụng dễ triển khai hơn.

JNDI ở đây **không phải một dịch vụ HTTP từ xa** và Tomcat không tự biến thành full Jakarta EE application server chỉ vì cung cấp naming service. Tomcat hỗ trợ nhóm naming/resource factories phù hợp servlet container; các tính năng JTA, JMS hoặc dịch vụ EE khác phải được đánh giá riêng, không được mặc định là có đầy đủ.

### 1.1. Các thành phần tham gia

| Thành phần | Vai trò | Phạm vi |
|---|---|---|
| `InitialContext` / `Context.lookup()` | API ứng dụng gọi để tìm tên | Code Java trong môi trường naming hợp lệ |
| `java:comp/env` | Gốc tên logic của resource theo component/webapp | Một web application |
| `<resource-ref>` trong `WEB-INF/web.xml` | Khai báo dependency mà WAR cần | Metadata của ứng dụng |
| `<Resource>` trong `<Context>` | Định nghĩa resource do Context sở hữu | Một web application |
| `<GlobalNamingResources>` | Định nghĩa tài nguyên cấp Server | Toàn bộ instance Tomcat |
| `<ResourceLink>` trong `<Context>` | Cấp đường tham chiếu từ một Context tới resource global | Context nhận quyền sử dụng |
| `ObjectFactory` / DataSource factory | Tạo đối tượng thật theo thuộc tính cấu hình | Phụ thuộc kiểu resource/factory và classloader |

**ResourceLink không làm một Context nhìn thấy mọi tài nguyên global.** Mỗi link trỏ tới **một tên** ở global context, có tên local và type được khai báo rõ.

## 2. Hai không gian tên: Context-local và Global

Tomcat duy trì một namespace cho mỗi ứng dụng và một namespace global thuộc Server. Có thể hình dung:

~~~text
Tomcat Server
|
+-- GlobalNamingResources
|   |
|   +-- jdbc/SharedOrdersPool  ---> DataSource/Pool G
|   +-- UserDatabase          ---> UserDatabase object
|
+-- Host
    |
    +-- Context /catalog
    |   |
    |   +-- java:comp/env/
    |       +-- jdbc/CatalogDB ------ ResourceLink ------> Pool G
    |       +-- mail/CatalogMail ---- Resource local
    |
    +-- Context /reports
        |
        +-- java:comp/env/
            +-- jdbc/ReportingDB --- ResourceLink ------> Pool G

Không có ResourceLink:
Context /other không tự nhìn thấy jdbc/SharedOrdersPool.
~~~

Trong sơ đồ, `jdbc/CatalogDB` và `jdbc/ReportingDB` là **hai tên riêng trong hai namespace**, nhưng cùng trỏ tới một `DataSource`. Nếu DataSource tạo một connection pool duy nhất, hai WAR chia sẻ cả giới hạn pool, backend database và credential của nó.

### 2.1. Quy tắc đặt tên JNDI

- Trong `<Resource name="jdbc/CatalogDB">` hoặc `<ResourceLink name="jdbc/CatalogDB">`, `name` là tên **tương đối** dưới `java:comp/env`.
- Ứng dụng tra cứu bằng đường dẫn đầy đủ `java:comp/env/jdbc/CatalogDB` hoặc tra cứu `java:comp/env` trước rồi `lookup("jdbc/CatalogDB")`.
- `global` của `ResourceLink` là **tên của resource trong GlobalNamingResources**, không phải Java URL đầy đủ.
- Tên JNDI có phân biệt chính xác ký tự và cách viết; `jdbc/CatalogDB` khác `jdbc/catalogdb`.
- Mỗi Context có naming environment của riêng mình, ngay cả khi cùng hostname, cùng Tomcat JVM.

Không nhầm `java:comp/env` với `java:global` của những application server Jakarta EE đầy đủ. Với Tomcat, cách truy cập được tài liệu hóa cho tài nguyên webapp là `java:comp/env/...`.

## 3. Resource local: một Context tự có DataSource

Giả sử `catalog.war` cần đọc DB của chính nó. Nếu không có ứng dụng nào khác cần chia sẻ credential hoặc pool, cách đơn giản là khai báo `<Resource>` ngay trong Context.

### 3.1. Context descriptor của một ứng dụng

Ví dụ file `$CATALINA_BASE/conf/Catalina/localhost/catalog.xml` cho Context `/catalog` trên Host `localhost`:

~~~xml
<Context>
    <Resource name="jdbc/CatalogDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/catalog"
              username="catalog_app"
              password="REPLACE_WITH_MANAGED_SECRET"
              initialSize="0"
              maxTotal="20"
              minIdle="2"
              maxIdle="10"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</Context>
~~~

Đây là **cấu hình minh họa**, không phải cấu hình đã xử lý secret cho production. Phải cài driver JDBC đúng phiên bản vào classpath Tomcat có thể nạp, điều chỉnh pool theo database và bảo vệ thông tin tài khoản. Host path thực tế có thể không phải `localhost`, nhất là virtual hosting.

| Thuộc tính | Ý nghĩa | Lưu ý vận hành |
|---|---|---|
| `name` | Tên logic local dưới `java:comp/env` | Phải khớp tên trong ứng dụng |
| `type` | Kiểu đối tượng JNDI | Với JDBC là `javax.sql.DataSource` |
| `auth="Container"` | Container quản lý thông tin xác thực resource | Không biến DB account thành quyền người dùng web |
| `factory` | Object factory dùng để tạo resource | Phải có class tương thích trong Tomcat |
| `driverClassName`, `url` | Driver và điểm kết nối DB | Driver có thể cần TLS/CA config riêng |
| `username`, `password` | Credential của **DB connection** | Không commit plaintext secret vào repository |
| `maxTotal` | Tổng số connection có thể được mượn đồng thời | Cần cân đối với DB `max_connections` |
| `maxWaitMillis` | Giới hạn chờ khi pool không còn connection | Chờ quá lâu gây timeout dây chuyền |
| `validationQuery`, `testOnBorrow` | Xác minh connection trước khi cấp | Có chi phí query, cần benchmark |

Tomcat có JDBC pool mặc định dựa trên DBCP 2 cho DataSource factory điển hình; một số triển khai dùng `tomcat-jdbc` pool hoặc factory tự chọn. Tên property có thể **khác** giữa các pool implementations, vì vậy không sao chép các thuộc tính của DBCP2 sang một factory khác mà không đối chiếu tài liệu.

### 3.2. Tác động của phạm vi local

Resource trong Context `/catalog` chỉ được công bố trong naming environment của `/catalog`. `/reports` không thể gọi `java:comp/env/jdbc/CatalogDB` rồi mặc định nhìn thấy resource của `/catalog`. Nếu hai Context cùng định nghĩa một Resource tên `jdbc/CatalogDB`, đó thường là **hai resource configuration khác nhau**, không có nghĩa chia sẻ pool.

Nếu số ứng dụng tăng, mỗi ứng dụng có pool riêng với `maxTotal=20` thì database có thể phải chịu tổng số connection rất lớn. Dù vậy, **pool riêng** có ưu điểm cô lập capacity và credential, nên không nên chuyển sang global chỉ vì muốn giảm số file cấu hình.

## 4. Khai báo nhu cầu trong WEB-INF/web.xml

WAR có thể khai báo resource dependency bằng `<resource-ref>`:

~~~xml
<resource-ref>
    <description>Catalog JDBC connection pool</description>
    <res-ref-name>jdbc/CatalogDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

Đây là **fragment** để đặt bên trong một `<web-app>` hợp lệ, theo thứ tự element của schema Servlet tương ứng.

Tomcat có thể cung cấp Resource đã định nghĩa trực tiếp trong `Context` ngay cả khi không có `resource-ref` tương ứng trong `web.xml`. Tuy nhiên, tài liệu Tomcat **khuyến nghị giữ khai báo `resource-ref`** để mô tả rõ dependency và tăng tính dễ bảo trì/di chuyển container.

Điểm dễ nhầm: `<resource-ref>` không tự chứa JDBC URL, username, password, pool size. Những thuộc tính triển khai đó thuộc `<Resource>` hoặc factory/container configuration. Chỉ có `web.xml` mà chưa có factory/config hợp lệ có thể khiến lookup thất bại.

### 4.1. Namespace Java không đổi theo Servlet namespace

| Chức năng | Tomcat 9 | Tomcat 10.1/11 |
|---|---|---|
| Servlet API | `javax.servlet.*` | `jakarta.servlet.*` |
| JNDI API (Java SE) | `javax.naming.*` | `javax.naming.*` |
| JDBC DataSource (Java SE) | `javax.sql.DataSource` | `javax.sql.DataSource` |
| Mail resource theo Jakarta API | Phụ thuộc nhánh/API mail | `jakarta.mail.Session` với thư viện phù hợp |

**Không đổi `javax.sql.DataSource` thành `jakarta.sql.DataSource`:** kiểu đó không tồn tại. Tương tự, `InitialContext` vẫn thuộc `javax.naming`, không phải `jakarta.naming`.

## 5. Java code lấy resource và sử dụng đúng vòng đời

Trong ứng dụng `catalog` chạy trên Tomcat 10.1/11, servlet có thể lookup một DataSource một lần khi khởi tạo, rồi **mượn connection cho mỗi request**. Ví dụ dưới đây dùng `SELECT 1` để minh họa, không phải endpoint health công khai sẵn dùng cho production.

~~~java
package com.example.catalog.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/internal/db-check")
public final class DatabaseCheckServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/CatalogDB");
        } catch (NamingException | ClassCastException ex) {
            throw new ServletException("Catalog DataSource unavailable", ex);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                response.sendError(503);
                return;
            }
            response.setContentType("text/plain");
            response.setCharacterEncoding("UTF-8");
            response.getWriter().write("ready");
        } catch (SQLException ex) {
            getServletContext().log("Database check failed", ex);
            response.sendError(503);
        }
    }
}
~~~

Trong production, chỉ cho mạng giám sát tin cậy hoặc service account phù hợp truy cập endpoint tương tự; không lộ thông tin DB, exception, tên server hoặc secret cho client. Một lệnh `SELECT 1` chỉ chứng minh khả năng chạy query trên connection hiện tại, **không** chứng minh tất cả chức năng nghiệp vụ hoặc mọi dependency đều sẵn sàng.

**Quy tắc rất quan trọng:** `DataSource` thường là đối tượng được dùng chung và thread-safe theo thiết kế pool. Mỗi request mượn một `Connection`, sử dụng trong phạm vi ngắn rồi `close()` để **trả về pool**. Không giữ `Connection` hoặc `ResultSet` vào static field, session hay Servlet field dùng chung. Không gọi `close()` của **DataSource/pool global** từ ứng dụng để “dọn” sau một request.

### 5.1. Tra cứu theo environment context

Hai cách dưới đây tương đương với resource local tên `jdbc/CatalogDB`:

~~~java
javax.naming.Context initial = new InitialContext();
DataSource a = (DataSource) initial
        .lookup("java:comp/env/jdbc/CatalogDB");

javax.naming.Context env = (javax.naming.Context) initial
        .lookup("java:comp/env");
DataSource b = (DataSource) env.lookup("jdbc/CatalogDB");
~~~

Không lookup `jdbc/SharedOrdersPool` ở global naming context từ code ứng dụng chỉ vì tài nguyên có tên đó trong `server.xml`; tên người viết ứng dụng nên dùng là tên **được cấp qua Context**.

### 5.2. Injection bằng annotation

Tomcat hỗ trợ injection resource cho một số thành phần do container quản lý:

~~~java
@jakarta.annotation.Resource(name = "jdbc/CatalogDB")
private javax.sql.DataSource dataSource;
~~~

Kết quả phụ thuộc thành phần/lifecycle thực tế và việc đã cấu hình Resource trong Context. Đừng mặc định Tomcat inject vào **mọi Java object** được tạo bằng `new`, object tự do do framework tự tạo hoặc thread riêng. Lookup tường minh bằng `InitialContext` thường dễ chẩn đoán hơn khi chưa rõ giới hạn injection.

## 6. Resource global: khai báo một lần cho toàn Server

Nếu `catalog` và `reports` thật sự cần dùng cùng pool, có thể định nghĩa resource ở `GlobalNamingResources`, bên dưới `Server` trong `$CATALINA_BASE/conf/server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrdersPool"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="orders_shared"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="30"
              minIdle="2"
              maxIdle="10"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</GlobalNamingResources>
~~~

Đây là ví dụ **một phần cấu hình Server**; không thêm một `<GlobalNamingResources>` thứ hai khi Server đã có phần tử đó. Hãy thêm `<Resource>` vào vị trí hiện có, giữ nguyên các resource khác, đặc biệt `UserDatabase` mà Realm có thể đang sử dụng.

**Quan trọng:** sau khi đặt Resource tại đây, `/catalog` và `/reports` **vẫn chưa nhìn thấy nó**. Tài liệu Tomcat xác định global JNDI context tách biệt hoàn toàn với per-webapp context; muốn cấp quyền sử dụng cho một WAR phải tạo `<ResourceLink>`.

## 7. ResourceLink: cấp resource global cho một Context

Trong Context descriptor của `/catalog`:

~~~xml
<Context>
    <ResourceLink name="jdbc/CatalogDB"
                  global="jdbc/SharedOrdersPool"
                  type="javax.sql.DataSource" />
</Context>
~~~

Trong Context descriptor của `/reports`:

~~~xml
<Context>
    <ResourceLink name="jdbc/ReportingDB"
                  global="jdbc/SharedOrdersPool"
                  type="javax.sql.DataSource" />
</Context>
~~~

Hai link có **tên local khác nhau**, nhưng cùng trỏ tới tên global. Ứng dụng `catalog` gọi:

~~~java
new InitialContext().lookup("java:comp/env/jdbc/CatalogDB");
~~~

Ứng dụng `reports` gọi:

~~~java
new InitialContext().lookup("java:comp/env/jdbc/ReportingDB");
~~~

Không ứng dụng nào cần biết tên global trong source code. Điều này cho phép thay đổi cách cung cấp resource bằng cấu hình mà không bắt buộc sửa từng WAR, miễn là contract DataSource và cấu trúc DB tương thích.

### 7.1. Ý nghĩa chính xác của các thuộc tính

| Thuộc tính ResourceLink | Giá trị ví dụ | Diễn giải |
|---|---|---|
| `name` | `jdbc/CatalogDB` | Tên mà **ứng dụng này** lookup dưới `java:comp/env` |
| `global` | `jdbc/SharedOrdersPool` | Tên của Resource trong `GlobalNamingResources` |
| `type` | `javax.sql.DataSource` | Kiểu Java mà ứng dụng mong đợi |
| `factory` (tùy chọn) | ObjectFactory phù hợp | Dùng cho cách tạo link nâng cao, không cần cho cấu hình mặc định |

`ResourceLink` **không** chứa lại JDBC URL, `maxTotal`, driver hoặc password trong ví dụ thông thường; những thuộc tính này thuộc Resource global. Nếu vô tình tạo thêm `<Resource name="jdbc/CatalogDB">` trong cùng Context, bạn có thể gặp conflict/precedence khó dự đoán. Hãy dùng **một nguồn định nghĩa cho mỗi tên local** và kiểm thử lookup.

### 7.2. ResourceLink ở cấp global có dùng được không?

Không đặt `<ResourceLink>` vào `GlobalNamingResources` rồi giả định nó tự cấp cho tất cả WAR. Các link của ứng dụng được khai báo trong **Context** (hoặc Context default áp dụng cho các ứng dụng). Tài liệu Tomcat mô tả `GlobalNamingResources` là nơi định nghĩa resource; Context `ResourceLink` mới là cầu nối đưa resource vào per-webapp namespace.

Nếu muốn áp dụng một ResourceLink cho **mọi ứng dụng** bằng `$CATALINA_BASE/conf/context.xml`, phải hiểu đây là thay đổi phạm vi quyền rất lớn: mọi Context chịu cấu hình mặc định có thể lookup resource đó, bao gồm WAR được triển khai sau này. Chỉ dùng khi toàn bộ ứng dụng trong instance cùng mức tin cậy.

## 8. Cách hiểu đúng “tài nguyên dùng chung”

Một file cấu hình dùng chung **không đồng nghĩa** một pool dùng chung. Hãy phân biệt ba kiểu:

| Cách đặt cấu hình | Số resource thông thường | Tác động khi một ứng dụng làm cạn pool |
|---|---|---|
| Mỗi Context có `<Resource>` riêng | Một resource/pool theo Context | Ảnh hưởng chủ yếu app đó, dù DB chung vẫn chịu tải |
| `<Resource>` trong `GlobalNamingResources` + nhiều `<ResourceLink>` | Một resource global được nhiều app tham chiếu nếu singleton | Có thể làm các app còn lại chờ connection |
| `$CATALINA_BASE/conf/context.xml` chứa `<Resource>` mặc định | Resource cấu hình áp dụng cho **từng Context** | Từng Context có resource riêng theo lifecycle, không được xem là một global pool chỉ vì cấu hình giống nhau |

Số đối tượng thực tế còn phụ thuộc `singleton`, object factory, Context lifecycle và implementation pool. Nhưng quy tắc thiết kế là: **muốn hai WAR tham chiếu cùng một global DataSource thì dùng GlobalNamingResources + ResourceLink**, không chỉ lặp lại XML giống nhau.

### 8.1. Capacity planning cho pool chung

Giả sử global `DataSource` có `maxTotal=30`:

- `/catalog` có thể cùng lúc giữ 28 connection.
- `/reports` muốn mượn 10 connection mới sẽ chỉ còn khoảng 2 slot nếu các connection của `catalog` chưa trả.
- Request của `reports` phải chờ đến `maxWaitMillis` hoặc lỗi vì không còn connection.

Con số là **ví dụ lý thuyết** cho một pool duy nhất; thực tế còn giới hạn database, số connection active, chi phí query và pool lifecycle. Hai ResourceLink không tạo thêm 30 connection cho mỗi WAR. Đây là lý do shared pool có thể tạo **noisy-neighbor effect**.

### 8.2. Shared pool có nghĩa shared credential

Nếu hai Context đều tham chiếu cùng `DataSource` global mặc định, chúng thường truy cập database bằng **cùng tài khoản DB**, với cùng quyền được cấp. ResourceLink chỉ giới hạn **ứng dụng nào nhìn thấy resource**; nó không tự giới hạn schema, row hay tenant mà JDBC account được phép đọc.

Tomcat có cơ chế nâng cao `DataSourceLinkFactory` cho một số trường hợp dùng link với credentials khác nhau, nhưng cách này phụ thuộc đúng factory/version và vẫn cần hiểu ranh giới pool/DB privilege. Không suy ra chỉ đổi `name` của ResourceLink là đủ tách credential hoặc tenant. Trong hệ thống nhiều tenant có mức tin cậy khác nhau, thường nên dùng **pool/credential riêng** và ràng buộc quyền ở DB.

### 8.3. Mức độ chia sẻ không giống độ tin cậy

Hai Context chung JVM chưa chắc cùng chủ sở hữu hoặc cùng mức nhạy cảm. Nếu một WAR bị xâm nhập và có ResourceLink tới pool đủ quyền đọc dữ liệu của ứng dụng khác, cơ chế JNDI **không** ngăn WAR sử dụng quyền DB đã được cấp. Hãy áp dụng least privilege ở tầng DB và chính sách triển khai; trong môi trường không tin cậy lẫn nhau, cân nhắc tách instance/process/cluster.

## 9. singleton và closeMethod: không nhầm với “shared”

Một `<Resource>` có thuộc tính:

- `singleton="true"` (thông thường là mặc định): nhiều lookup của **cùng resource** trả về cùng đối tượng Java.
- `singleton="false"`: factory có thể tạo đối tượng khác cho các lượt lookup, phù hợp một số resource tùy chỉnh.
- `closeMethod`: giúp Tomcat gọi phương thức dọn dẹp resource khi vòng đời resource kết thúc, nếu factory/object có cơ chế tương ứng.

Ví dụ resource custom chỉ để minh họa thuộc tính:

~~~xml
<Resource name="bean/ReportFormatter"
          type="com.example.shared.ReportFormatter"
          factory="com.example.shared.ReportFormatterFactory"
          singleton="true"
          closeMethod="close" />
~~~

Đây **chưa phải ví dụ chạy được** vì phải có class và factory thật, với chữ ký method dọn dẹp đúng theo cấu hình/tài liệu. Với một global resource, cleanup thuộc vòng đời Server/global naming, không nên do một WAR tham chiếu tùy tiện đóng lại.

Với `javax.sql.DataSource`, tài liệu Tomcat yêu cầu `singleton=true` để JMX đăng ký DataSource; default là true. Đừng đổi thành false để cố tạo “pool riêng theo ResourceLink” mà không hiểu object factory và lifecycle. Khi cần pool độc lập, khai báo Resource riêng.

## 10. Cấu hình JNDI có thể được đặt ở những đâu?

| File/vị trí | Dùng để làm gì | Phạm vi/tác động |
|---|---|---|
| `WEB-INF/web.xml` | Khai báo `resource-ref`, `resource-env-ref`, `env-entry` | Contract của WAR |
| `META-INF/context.xml` trong WAR | Khai báo Context resources kèm ứng dụng nếu deployment policy cho phép | Context của WAR đó |
| `$CATALINA_BASE/conf/Catalina/localhost/catalog.xml` | Context descriptor riêng của `/catalog` trên Host `localhost` | Một Context cụ thể |
| `$CATALINA_BASE/conf/context.xml` | Context default của instance | Áp dụng cho các Context theo chính sách Tomcat |
| `$CATALINA_BASE/conf/server.xml` / `GlobalNamingResources` | Resource toàn cục | Một instance Server |
| Classpath container, thường `$CATALINA_BASE/lib` | JDBC driver/factory phụ thuộc container | Nhiều Context và thành phần Tomcat có thể nhìn thấy |

Nếu WAR có embedded `META-INF/context.xml` và instance quản trị Context descriptor ở nơi khác, cần kiểm tra quy tắc deploy/override của chính Tomcat và công cụ release. Không sửa trực tiếp nhiều bản context.xml rồi hy vọng biết bản nào có hiệu lực; chọn **một nguồn cấu hình authoritative**, ghi rõ cách deploy và kiểm chứng runtime.

### 10.1. CATALINA_HOME và CATALINA_BASE

`CATALINA_HOME` là nơi lưu binary/libraries của bản cài Tomcat; `CATALINA_BASE` là cấu hình, appBase và dữ liệu của **một instance**. Với nhiều instance chia sẻ HOME, đặt global resource trong mỗi BASE cho phép cấu hình khác nhau giữa các instance.

“Global resource” chỉ có nghĩa global **trong một Tomcat Server**, **không** phải dùng chung qua các JVM hoặc cluster. Nếu có Tomcat A và Tomcat B, hai Server với cùng cấu hình sẽ tạo resource/pool riêng, trừ khi cùng kết nối tới external system mà bản thân external system đó phục vụ nhiều tiến trình.

## 11. Classloader, JDBC driver và resource factory

Một resource có thể được tạo bởi class ở tầng **Tomcat/Common**, trong khi code sử dụng nằm ở **Webapp classloader**. Ranh giới loader có tác động trực tiếp tới khả năng lookup/cast resource:

- Driver JDBC dùng bởi factory cấp Tomcat thường phải đặt nơi **Common loader** thấy được, ví dụ `$CATALINA_BASE/lib` (hoặc lib thích hợp của bản cài). Driver chỉ có trong `WEB-INF/lib` có thể không được global factory nạp.
- Type mà resource trả về phải được cả factory và ứng dụng nhìn thấy với **class identity phù hợp**. Hai bản JAR tự định nghĩa cùng interface dưới loader khác nhau có thể làm `ClassCastException` dù FQCN giống hệt.
- Đối với custom ObjectFactory, class triển khai factory phải được loader Tomcat sử dụng cho JNDI nhìn thấy, thường không chỉ có trong WAR.
- Đặt cùng một driver hoặc library trong Common **và** `WEB-INF/lib` không phải cách khắc phục xung đột classpath đáng tin cậy.

Tomcat 9/10.1/11 đều có Java SE `javax.sql.DataSource` và `javax.naming`. Khi chuyển Tomcat 9 sang 10+, Servlet imports đổi sang `jakarta.servlet` nhưng JDBC/JNDI APIs không đổi.

### 11.1. JDBC driver có tự được đăng ký không?

Driver có thể đăng ký với `DriverManager` hoặc được nạp bởi pool factory. Với `DataSource` container-managed, nên để factory và `driverClassName`/driver discovery xử lý, không viết servlet khởi tạo driver bằng static initializer rồi tự lập một pool khác.

Khi reload/redeploy, một JDBC driver hoặc thread được đăng ký trong loader không đúng phạm vi có thể giữ classloader cũ và gây leak. Tomcat có cơ chế phòng tránh một số leak, nhưng không thay cho cleanup do ứng dụng quản lý. Với **global pool**, không tự đóng resource khi một WAR undeploy, vì có thể có WAR khác đang dùng.

## 12. Resource không nhất thiết là DataSource

Tomcat hỗ trợ nhiều loại resource factories, tùy phiên bản và JAR được cài:

| Resource | Type thường gặp | Mục đích | Điểm cần kiểm tra |
|---|---|---|---|
| JDBC DataSource | `javax.sql.DataSource` | Pool connection database | Driver, secrets, pool, DB rights |
| Mail Session | `jakarta.mail.Session` (Tomcat mới) | Cấu hình gửi mail | Jakarta Mail API/implementation ở classpath phù hợp |
| UserDatabase | `org.apache.catalina.UserDatabase` | Source user/role cho UserDatabaseRealm | Global resource, quyền file/JMX |
| Generic JavaBean | Class của ứng dụng/thư viện | Object cấu hình tùy chỉnh | BeanFactory, JavaBean setters và loader |
| UserTransaction | `jakarta.transaction.UserTransaction` theo API phù hợp | Một số giao dịch được container hỗ trợ | Tomcat servlet container không là full JTA transaction manager |
| Env entry | `java.lang.Integer`, `String` v.v. | Giá trị cấu hình đơn | Type conversion, override policy |

**Không dùng cùng một khuôn XML cho mọi loại.** JDBC pool cần factory/driver và có lifecycle phức tạp. Mail cần thư viện Jakarta Mail trong loader phù hợp, không mặc định có đầy đủ trong Tomcat. UserDatabase thường nằm trong GlobalNamingResources và được Realm tham chiếu; không cấp link tới một WAR chỉ để WAR có quyền đọc file user nếu không có nhu cầu cụ thể.

### 12.1. Environment entry khác Resource

Nếu chỉ cần một tham số cấu hình nhỏ như số lượng tối đa:

~~~xml
<Context>
    <Environment name="feature/maxItems"
                 type="java.lang.Integer"
                 value="100"
                 override="false" />
</Context>
~~~

Ứng dụng:

~~~java
Integer maxItems = (Integer) new InitialContext()
        .lookup("java:comp/env/feature/maxItems");
~~~

`<Environment>` phù hợp giá trị scalar đơn giản; `<Resource>` tạo object/service qua factory; `<ResourceLink>` là tham chiếu tới resource global. Thuộc tính `override` ảnh hưởng tương tác giữa Environment và `env-entry` trong deployment descriptor: đọc tài liệu đúng bản Tomcat để tránh ghi đè giá trị production ngoài ý muốn.

## 13. ResourceLink và Realm/JNDI có cùng tên nhưng khác lookup

Một ví dụ nâng cao là `DataSourceRealm`: Realm có thể tham chiếu một JNDI DataSource do Tomcat quản lý. Nhưng **Realm ở cấp Engine/Host và code web application không nhất thiết nhìn cùng namespace**.

Ví dụ:

- Global resource: `jdbc/AuthDB` trong `GlobalNamingResources`.
- Realm cấp Engine: `dataSourceName="jdbc/AuthDB"` và `localDataSource="false"` để tra source trong global naming context theo quy tắc Realm.
- WAR: `<ResourceLink name="jdbc/IdentityReadOnly" global="jdbc/AuthDB" type="javax.sql.DataSource"/>`, sau đó lookup `java:comp/env/jdbc/IdentityReadOnly`.

Đừng cấu hình Realm toàn cục bằng tên **đã đổi ở local ResourceLink** rồi kỳ vọng Realm cấp Engine nhìn được Context namespace của một WAR. Tài liệu Tomcat nói rõ Realm phải tham chiếu **DataSource theo tên ở GlobalNamingResources hoặc Context phù hợp**, không phải tên do ResourceLink đổi.

Mặt khác, cấp cùng AuthDB global cho WAR có nghĩa WAR có thể dùng DB credentials đó. Chỉ tạo ResourceLink khi thực sự cần và theo least privilege; không expose DB quản trị danh tính cho mọi application.

## 14. Security: giới hạn quyền và nguồn cấu hình

### 14.1. Least privilege tại database

Đừng chia sẻ một DB account có quyền `CREATE/DROP/ALTER` hoặc quyền đọc toàn bộ schema cho mọi WAR. Nếu chỉ `reports` cần SELECT và `catalog` cần INSERT/UPDATE một nhóm bảng, thiết kế pool/credential tách biệt hoặc view/role DB phù hợp. ResourceLink không phải isolation mechanism ở cấp row, user hoặc tenant.

### 14.2. Bảo vệ secret

`server.xml` và Context descriptor có thể chứa `password` ở dạng văn bản. Trong production:

- Giới hạn quyền file OS, backup và quyền truy cập repository/CI.
- Lấy secret từ secret manager qua cơ chế deployment/PropertySource do Tomcat instance **thực sự hỗ trợ và đã cấu hình**.
- Không cho rằng một chuỗi placeholder dạng biến môi trường tự được Tomcat expand trong mọi phiên bản/cấu hình.
- Tránh log JDBC URL chứa credential, raw Resource attributes, exception chứa connection string hoặc `Authorization` header.
- Có quy trình rotation: cập nhật secret, khởi tạo lại pool/instance phù hợp, xác minh kết nối mới và rollback.

Các chuỗi `REPLACE_WITH_MANAGED_SECRET` trong ví dụ **không được dùng thật**. Một file XML chỉ có placeholder chưa phải cấu hình có thể chạy.

### 14.3. Trust boundary và JNDI lookup

Đừng cho người dùng cuối nhập một tên JNDI rồi đưa trực tiếp vào `InitialContext.lookup()`. Chỉ lookup các tên thuộc **allowlist** do ứng dụng sở hữu. Không chấp nhận provider URL/factory/codebase JNDI từ dữ liệu không tin cậy. Tomcat JNDI local không phải dịch vụ tra cứu đối tượng tùy ý cho Internet; việc bật remote naming hoặc custom ObjectFactory có thể tăng bề mặt tấn công.

Nếu WAR không tin cậy được quyền deploy Context descriptor tùy ý, nó có thể yêu cầu ResourceLink hoặc nguồn resource quá rộng theo deployment policy. Bảo vệ quyền deploy WAR, quyền sửa Context descriptor và GlobalNamingResources; chỉ quản trị viên tin cậy được cấp quyền gắn link tới tài nguyên nhạy cảm.

### 14.4. Shared credential và multi-tenant

Với hai tenant khác mức tin cậy, **không** coi hai ResourceLink trỏ một global pool là ranh giới bảo mật. Một code path lỗi trong tenant A có thể dùng các quyền của pool dùng chung. Để cách ly mạnh, dùng DB accounts/pools, namespace/process/instance và network controls riêng khi cần.

## 15. Quản lý vòng đời resource và triển khai

Resource được tạo/lifecycle gắn với scope nơi nó được khai báo:

- **Context-local Resource:** thường gắn với vòng đời Context. Khi reload/undeploy ứng dụng, đối tượng resource có thể được đóng và tạo lại theo cơ chế factory/cleanup.
- **Global Resource:** thuộc Server; nhiều Context có ResourceLink trỏ tới nó. Stop/reload một Context **không phải lý do** để đóng pool global đang có WAR khác dùng.
- **ResourceLink:** là liên kết local. Khi Context stop, link không còn được tra qua naming environment của Context đó.
- **JDBC Connection:** đối tượng được mượn từ pool, phải đóng ở cuối transaction/request, không giữ qua shutdown hoặc lưu trong `HttpSession`.

Thay `server.xml` hoặc thư viện trong Common loader thường đòi hỏi **restart Tomcat instance**; redeploy một WAR đơn lẻ không bảo đảm global resource và class của factory đã được tạo lại. Thay Context descriptor có thể yêu cầu redeploy/restart Context theo chính sách deployment, còn yêu cầu đảm bảo không làm mất session và transaction cần được đánh giá trước.

### 15.1. Phân biệt restart instance với rollout nhiều node

Hai Tomcat trong một cluster **không chia sẻ Java object global**. Nếu cả hai cùng có `jdbc/SharedOrdersPool`, mỗi JVM sở hữu pool riêng và có thể dùng cùng database.

Nếu pool global `maxTotal=30` trên mỗi instance và có 4 instance, tổng connection tiềm năng từ nhóm đó có thể tới **120**, chưa kể pool riêng của những ứng dụng khác. Cần tính năng lực DB và giới hạn connection tổng cho toàn fleet, không chỉ nhìn `maxTotal` của một máy.

### 15.2. Khi nâng ứng dụng vẫn có pool chung

Khi WAR `catalog` được reload, các request đang chạy có thể bị ảnh hưởng. Một resource global được dùng bởi `reports` sẽ tiếp tục tồn tại, nhưng schema DB/credential thay đổi nhằm phục vụ bản mới của `catalog` có thể làm `reports` lỗi. Đánh giá **database migration backward compatibility** và deploy theo thứ tự, không tự động coi đổi schema là thay đổi nội bộ một WAR.

## 16. Monitoring: Resource chung cần metric riêng

Các số liệu quan trọng cho JDBC pool:

| Metric | Tác dụng |
|---|---|
| Active/borrowed connections | Cho biết pool đang dùng bao nhiêu connection |
| Idle connections | Cho biết lượng connection rảnh |
| Wait count/wait time | Phát hiện pool contention |
| Borrow timeout/errors | Nhận diện pool exhaustion hoặc DB unavailable |
| Connection validation failures | Phát hiện network/database đóng connection |
| Query latency / DB CPU / locks | Phân biệt thiếu pool capacity với DB nghẽn |
| Per-application request rate | Xác định WAR nào đang làm shared pool quá tải |
| JMX registration của DataSource | Theo dõi resource qua công cụ phù hợp khi `singleton=true` |

Tùy factory (DBCP2, Tomcat JDBC pool, custom), metric names và khả năng đăng ký MBean khác nhau. Đừng expose JMX/Manager JMX Proxy công khai để lấy metric; dùng monitoring agent hoặc exporter có quyền tối thiểu và mạng quản trị riêng.

### 16.1. Tính toán minh họa

Giả sử:

~~~text
Pool global maxTotal = 40
catalog  : 25 active connections
reports  : 12 active connections
analytics:  3 active connections
Total    : 40 / 40 connection đang mượn
~~~

Một request mới vào `reports` sẽ phải chờ connection trả về, dù ứng dụng đó chỉ dùng 12 connection. Tăng `maxTotal` lên 80 chưa chắc giải quyết nghẽn nếu DB không đủ CPU, query giữ lock lâu hoặc transaction không được đóng. Cần đo thời gian giữ connection và truy ra ứng dụng/query gây tải.

## 17. Lỗi JNDI thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `NameNotFoundException: jdbc/CatalogDB` | Sai tên hoặc resource chưa được cấp vào Context | So sánh `Resource/ResourceLink name` với lookup |
| Resource global tồn tại nhưng WAR không thấy | Thiếu `ResourceLink` trong Context | Kiểm tra Context descriptor có hiệu lực |
| `Cannot create resource instance` | Factory/driver sai hoặc thiếu dependency | Đọc Tomcat startup/Context log và classpath Common |
| `ClassNotFoundException: org.postgresql.Driver` | JDBC driver không thấy ở loader của resource factory | Kiểm tra JAR trong `CATALINA_BASE/lib` và restart |
| `ClassCastException` khi cast DataSource/custom type | `type`/classloader/JAR version không khớp | In defining classloader và rà soát duplicate JAR |
| `SQLException: timeout waiting for idle object` | Pool cạn hoặc connection không được trả | Kiểm tra active/idle/wait, leak và DB latency |
| Ứng dụng A làm ứng dụng B chậm | Hai WAR cùng dùng pool global | Đo per-app usage, giới hạn tải, cân nhắc tách pool |
| DB login error | Secret sai, hết hạn, hoặc không có quyền | Kiểm tra vault rotation, DB logs, privilege |
| `javax.naming.NoInitialContextException` | Code chạy ngoài naming environment/không có provider | Kiểm tra nơi gọi, test runner và cấu hình Tomcat |
| Context reload xong nhưng resource đổi không hiệu lực | Thực tế resource nằm ở global/driver Common | Xem đúng scope, lập kế hoạch restart instance |
| Không có resource ở môi trường staging | Descriptor/ResourceLink không deploy hoặc Host sai | So sánh release config nguồn authoritative |
| Runtime dùng sai backend DB | Tên local map nhầm Global Resource | Kiểm tra `ResourceLink global` và config của pool |
| MBean không hiện | `singleton=false`, factory không hỗ trợ JMX, domain khác | Kiểm tra Resource attrs và JMX của factory |

### 17.1. Quy trình debug theo từng lớp

1. Ghi lại application Context path, Host, Tomcat/JDK version và đường dẫn JNDI mà code lookup.
2. Xác minh `<resource-ref>` trong WAR có tên và type đúng (nếu khai báo).
3. Tìm **Context descriptor có hiệu lực** và Resource hoặc ResourceLink tương ứng, không chỉ đọc một bản context.xml không được deploy.
4. Nếu là ResourceLink, kiểm tra tên `global` có tồn tại trong `GlobalNamingResources` của chính instance đó không.
5. Kiểm tra class/factory/driver ở classpath mà Tomcat dùng, không giả định JAR trong WAR luôn đủ.
6. Đọc log từ thời điểm resource được tạo hoặc lookup lần đầu, lấy **root cause** của NamingException/SQLException.
7. Với shared pool, so sánh active/wait/errors và lưu lượng của **tất cả** ứng dụng dùng chung.
8. Nếu liên quan secret, kiểm tra đúng source và thời điểm rotation; không in mật khẩu ra ticket.
9. Test một kết nối nhỏ với quyền tối thiểu trên staging, sau đó test tải/failover có giám sát.
10. Sửa đúng scope, restart/redeploy phù hợp, chạy smoke tests của tất cả ứng dụng liên quan và có rollback.

### 17.2. Liệt kê global resources qua Manager

Manager text API của Tomcat có lệnh liệt kê resource global nếu tài khoản có quyền quản trị phù hợp:

~~~text
/manager/text/resources
/manager/text/resources?type=javax.sql.DataSource
~~~

Đây là thông tin **global naming resources**, không phải bằng chứng `/catalog` đã có ResourceLink hay kết nối DB hoạt động. Chỉ truy cập qua HTTPS/mạng quản trị đã được cho phép; không mở Manager/JMX Proxy ra Internet để chẩn đoán JNDI.

## 18. Kiểm thử local Resource và global ResourceLink

Trong lab, chuẩn bị Tomcat 10.1/11, PostgreSQL test, JDBC driver tương thích và hai ứng dụng `catalog.war`/`reports.war` có endpoint chỉ phục vụ người vận hành.

### 18.1. Thí nghiệm A — local pool

1. Đặt `<Resource name="jdbc/CatalogDB">` trong Context của `/catalog`.
2. Khai báo `<resource-ref>` trong `catalog/WEB-INF/web.xml`.
3. Deploy WAR rồi chạy Servlet ở mục 5 từ mạng test được phép.
4. Xác nhận `lookup("java:comp/env/jdbc/CatalogDB")` thành công và DB trả `SELECT 1`.
5. Trong `/reports`, thử lookup cùng tên mà **không** cấu hình Resource; ghi nhận `NameNotFoundException` dự kiến.
6. Đo active/idle của pool `catalog`, thử request đồng thời và xác minh connection được trả sau mỗi request.

### 18.2. Thí nghiệm B — global pool

1. Tạo `jdbc/SharedOrdersPool` dưới `GlobalNamingResources` của Server, restart instance theo yêu cầu.
2. Xóa/không dùng Resource local `jdbc/CatalogDB` để tránh collision.
3. Tạo ResourceLink `jdbc/CatalogDB` trong Context `/catalog` và `jdbc/ReportingDB` trong Context `/reports`.
4. Giữ source code của `catalog` như cũ; `reports` lookup tên local của nó.
5. Xác minh hai Context đều truy cập được DB qua một pool global; đo active connections từ hai ứng dụng.
6. Thử giới hạn `maxTotal` thấp **trong lab**, tạo nhiều kết nối đồng thời và quan sát noisy-neighbor contention.
7. Gỡ ResourceLink của `reports` rồi redeploy đúng Context: lookup của `reports` phải thất bại, `catalog` vẫn có link của nó.
8. Khôi phục cấu hình, resource permissions và secret test đúng quy trình.

Không chạy các thí nghiệm phá vỡ pool/secret trên production. Không sử dụng DB có dữ liệu thật trong bài thực hành.

## 19. Những nhầm lẫn cần tránh

- **“Có Global Resource thì mọi WAR đều tra được.”** Sai: phải cấp ResourceLink trong Context hoặc theo chính sách default Context.
- **“Hai Context có tên jdbc/X giống nhau thì chia sẻ pool.”** Sai: tên local ở hai namespace khác nhau; nếu đều khai báo Resource local thì thường là hai resource.
- **“ResourceLink tạo thêm một DB pool.”** Sai trong cấu hình global singleton thông dụng: link tham chiếu resource đã có.
- **“ResourceLink bảo đảm tenant isolation.”** Sai: quyền DB, pool capacity và dữ liệu phía sau vẫn có thể dùng chung.
- **“JDBC driver có trong WEB-INF/lib là luôn đủ.”** Sai với factory do Tomcat/Common nạp; phải xét classloader.
- **“Tomcat 10 đổi javax.sql thành jakarta.sql.”** Sai: JDBC và JNDI vẫn là Java SE.
- **“Đóng DataSource sau mỗi request để tránh leak.”** Sai: chỉ đóng `Connection`/`Statement`/`ResultSet` đã mượn; không shutdown shared pool.
- **“Sửa server.xml rồi reload một WAR là xong.”** Sai: thay global resource thường cần restart instance.
- **“Shared global resource tự chia sẻ giữa Tomcat nodes.”** Sai: global chỉ trong một Server/JVM.
- **“Một tài khoản DB mạnh dùng chung giúp dễ vận hành.”** Dễ triển khai nhưng mở rộng blast radius; ưu tiên least privilege và tách pool khi cần.

## 20. Checklist triển khai production

- [ ] Đã xác định rõ resource nên thuộc Context riêng hay GlobalNamingResources.
- [ ] Tên `java:comp/env/...` trong code, `resource-ref` và `Resource/ResourceLink name` khớp nhau.
- [ ] `ResourceLink global` trỏ đúng resource tồn tại trong cùng Tomcat Server.
- [ ] Mọi Context được cấp link đều được xem xét quyền; không đưa link nhạy cảm vào default Context một cách vô ý.
- [ ] `type`/factory/JAR class identity tương thích; driver JDBC được container loader nhìn thấy.
- [ ] `javax.sql.DataSource` và `javax.naming` vẫn được sử dụng chính xác trên Tomcat 10+/Jakarta Servlet.
- [ ] Connection được đóng bằng try-with-resources để trả về pool, không giữ qua request/session.
- [ ] Shared pool có capacity, maxWait, validation và monitoring phù hợp tổng tải của mọi ứng dụng.
- [ ] DB account, schema permissions, TLS tới DB và secrets đáp ứng least privilege.
- [ ] Không log credential, raw JNDI configuration hoặc full JDBC URL chứa thông tin nhạy cảm.
- [ ] Đã xác định nguồn config authoritative và vòng đời restart/redeploy theo scope.
- [ ] Có test mỗi WAR dùng đúng DB, không dùng nhầm environment hoặc tenant.
- [ ] Có rollback khi đổi global resource/schema/credential và smoke test tất cả Context có link.
- [ ] JMX/Manager chỉ ở mạng quản trị; không dùng endpoint public để lộ global resources.
- [ ] Có kiểm thử pool exhaustion, mất DB, lỗi driver, rotation secret và failover.

## 21. Tổng kết

- `<Resource>` định nghĩa tài nguyên; `<ResourceLink>` cấp tên local cho một Context tham chiếu tới resource toàn cục.
- Tomcat tách `GlobalNamingResources` khỏi `java:comp/env` của từng web application; global resource không tự xuất hiện ở tất cả WAR.
- `<resource-ref>` trong `web.xml` mô tả dependency; URL/driver/credentials/pool thuộc cấu hình container.
- Shared DataSource global có thể tiết kiệm connection và thống nhất cấu hình, nhưng cũng chia sẻ pool limit, credential và failure domain.
- Resource local giúp cô lập capacity/quyền nhưng có thể làm tổng connection toàn hệ thống tăng.
- Classloader, ObjectFactory, secret management, pool lifecycle và scope là những yếu tố cần xác minh khi triển khai.
- JNDI naming không phải ranh giới tenant isolation hoặc hệ thống secret management.
- Khi production có nhiều Tomcat instances, tài nguyên global vẫn thuộc từng JVM; phải tính tổng capacity và kiểm thử rollout.

## Tài liệu tham khảo

- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — GlobalNamingResources Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html)
- [Apache Tomcat 11 — Context Configuration: Resource/ResourceLink](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Manager App: List Global Resources](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html)
- [Java SE 21 — InitialContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html)

Khi phân biệt được **Resource local**, **ResourceLink tới resource global** và **scope thực sự của mỗi connection pool**, bạn sẽ cấu hình Tomcat nhất quán hơn, tái sử dụng tài nguyên có kiểm soát, tránh nhầm lẫn JNDI lookup và chủ động chẩn đoán những sự cố ảnh hưởng nhiều web application trong production.
