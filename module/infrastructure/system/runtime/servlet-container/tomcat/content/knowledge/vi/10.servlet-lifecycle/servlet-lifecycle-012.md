# Ranh giới giữa trách nhiệm Servlet chuẩn và cơ chế riêng của Tomcat

Servlet là một chuẩn của nền tảng Java web, còn Apache Tomcat là một implementation của chuẩn đó. Servlet Specification định nghĩa API và hành vi mà ứng dụng web có thể dựa vào, chẳng hạn vòng đời Servlet, Filter, Listener, request/response, session, dispatch, async processing, bảo mật khai báo và multipart. Tomcat cung cấp runtime để thực thi các hợp đồng này, đồng thời bổ sung cơ chế riêng để cấu hình connector, classloader, Realm, Valve, triển khai ứng dụng, quản trị và giám sát.

Phân biệt hai phạm vi giúp ứng dụng dễ chuyển đổi giữa các Servlet container và giúp đội vận hành biết cấu hình nào thuộc ứng dụng, cấu hình nào gắn với Tomcat. `web.xml`, `@WebServlet`, `HttpServletRequest` và `HttpSession` thuộc API/chuẩn Servlet; `server.xml`, `Catalina`, Coyote Connector, Valve và `UserDatabaseRealm` là các khái niệm hoặc cơ chế triển khai riêng của Tomcat.

## 1. Chuẩn Servlet và Apache Tomcat là hai lớp khác nhau

Servlet Specification mô tả hợp đồng giữa web application và Servlet container. Chuẩn quy định các interface, annotation, deployment descriptor, hành vi xử lý request, vòng đời thành phần và một số yêu cầu bảo mật. Ứng dụng sử dụng API chuẩn có thể chạy trên nhiều Servlet container tương thích, miễn là không phụ thuộc vào extension riêng của một nhà cung cấp.

Apache Tomcat triển khai hợp đồng đó bằng các thành phần nội bộ. Tomcat tiếp nhận kết nối, phân tích HTTP, chọn ứng dụng, tạo và quản lý Servlet, gọi Filter, quản lý session, cung cấp JNDI resource theo cấu hình và điều phối vòng đời. Tomcat cũng có API và cấu hình mở rộng để quản trị instance.

Có thể hình dung hai lớp như sau:

```mermaid
flowchart TB
    APP[Ứng dụng Java Web]
    API[Servlet API / Servlet Specification]
    CONTAINER[Servlet Container: Apache Tomcat]
    IMPL[Cơ chế triển khai: Catalina, Coyote, Realm, Valve, Manager]
    OS[JVM và hệ điều hành]

    APP --> API
    API --> CONTAINER
    CONTAINER --> IMPL
    IMPL --> OS
```

Ứng dụng nên phụ thuộc vào Servlet API mà container cung cấp và các hợp đồng chuẩn. Tomcat vận hành implementation bên dưới. Khi ứng dụng gọi trực tiếp lớp `org.apache.catalina.*` hoặc đọc cấu hình riêng trong `server.xml`, nó đã phụ thuộc vào Tomcat và có thể cần thay đổi nếu chuyển sang container khác.

## 2. Phạm vi của Servlet Specification

Chuẩn Servlet quy định nhiều khả năng mà ứng dụng web sử dụng trực tiếp:

| Nhóm | API hoặc cấu hình chuẩn | Trách nhiệm chính |
|---|---|---|
| Servlet | `Servlet`, `GenericServlet`, `HttpServlet` | Nhận và xử lý request, tạo response |
| Request/response | `ServletRequest`, `ServletResponse`, `HttpServletRequest`, `HttpServletResponse` | Truy cập dữ liệu request và xây dựng response |
| Filter | `Filter`, `FilterConfig`, `FilterChain` | Chặn, bổ sung hoặc biến đổi xử lý request/response |
| Listener | `ServletContextListener`, `HttpSessionListener`, request listeners | Nhận sự kiện vòng đời và sự kiện web application |
| Context | `ServletContext` | Chia sẻ thông tin và tài nguyên ở phạm vi web application |
| Session | `HttpSession`, session listener và cookie/session tracking | Quản lý trạng thái giữa các request |
| Dispatch | `RequestDispatcher`, forward, include, error dispatch | Chuyển xử lý tới tài nguyên web khác |
| Async | `AsyncContext`, `AsyncListener`, async-supported | Xử lý request bất đồng bộ |
| Bảo mật | `security-constraint`, `login-config`, role và API security | Khai báo yêu cầu xác thực/phân quyền |
| Multipart | `Part`, `@MultipartConfig`, `<multipart-config>` | Nhận và xử lý multipart request |
| Deployment | `web.xml`, annotation và quy tắc đóng gói WAR | Khai báo thành phần và cấu hình ứng dụng |

Các API trên thuộc package `javax.servlet.*` ở các thế hệ Java EE/Servlet cũ và `jakarta.servlet.*` ở các thế hệ Jakarta EE mới. Khi build ứng dụng, package và phiên bản API phải tương thích với Servlet container đích.

Chuẩn định nghĩa hành vi và contract, nhưng không buộc mọi container dùng cùng cấu trúc thread, cùng HTTP connector, cùng thuật toán classloader nội bộ hoặc cùng cách lưu session trên đĩa. Những chi tiết đó thuộc implementation hoặc cấu hình của container.

## 3. Tomcat chịu trách nhiệm gì ngoài API chuẩn?

Tomcat cung cấp nhiều thành phần để hiện thực hóa Servlet Specification và hỗ trợ vận hành:

- **Catalina:** kiến trúc container và vòng đời các thành phần Server, Service, Engine, Host, Context, Wrapper.
- **Coyote:** framework giao thức và các Connector nhận HTTP/AJP theo phiên bản, cấu hình hỗ trợ.
- **Tomcat Webapp ClassLoader:** nạp class và resource của web application theo quy tắc của Tomcat.
- **Realm:** tích hợp nguồn user/role để container xác thực và cung cấp principal.
- **Valve:** các thành phần xử lý trong pipeline của Tomcat ở cấp Engine, Host hoặc Context.
- **Manager:** triển khai, dừng, reload và quản lý trạng thái web application qua cơ chế quản trị.
- **JNDI Resource:** khai báo datasource hoặc tài nguyên khác do Tomcat quản lý.
- **JMX và JULI:** cung cấp thông tin quản trị và logging cho runtime Tomcat.

Đây là các cơ chế có thể thay đổi theo phiên bản và cấu hình. Ứng dụng không nên mặc định rằng một class, thuộc tính hoặc MBean riêng của Tomcat cũng tồn tại trên mọi Servlet container khác.

## 4. Phân biệt API chuẩn và cấu hình triển khai

Một cách phân biệt thực tế là xem nơi cấu hình và package mà ứng dụng sử dụng:

| Thành phần | Phạm vi | Có tính portable không? |
|---|---|---|
| `web.xml` với Servlet, Filter, Listener, security constraint | Deployment descriptor chuẩn | Có, nếu tuân thủ đúng phiên bản Servlet |
| `@WebServlet`, `@WebFilter`, `@WebListener` | Annotation chuẩn | Có, nếu container hỗ trợ Servlet version tương ứng và annotation được scan |
| `HttpServlet`, `HttpSession`, `ServletContext` | Servlet API | Có |
| `server.xml` | Cấu hình instance Tomcat | Không, là cấu hình riêng của Tomcat |
| `conf/context.xml` và context descriptor của Tomcat | Cấu hình Context/container | Không, là cơ chế riêng của Tomcat |
| `org.apache.catalina.*` | API nội bộ/mở rộng của Tomcat | Không nên coi là API Servlet portable |
| `org.apache.coyote.*` | Protocol/Connector implementation của Tomcat | Không |
| `<Valve>` và `RemoteIpValve` | Pipeline extension của Tomcat | Không |
| `<Realm>` và `UserDatabaseRealm` | Xác thực theo implementation Tomcat | Không |
| `<Resource>` trong cấu hình Tomcat | Khai báo tài nguyên do Tomcat cung cấp | Cấu hình không portable; JNDI lookup phía ứng dụng có thể dùng API chuẩn |

Không phải mọi file XML đều là “chuẩn Servlet”. `web.xml` là deployment descriptor của ứng dụng theo schema Servlet; `server.xml` là file cấu hình instance Tomcat. Việc cả hai đều là XML không làm chúng có cùng phạm vi hoặc khả năng chuyển đổi.

## 5. Servlet lifecycle: hợp đồng chuẩn và cách Tomcat thực thi

Servlet Specification định nghĩa vòng đời logic của Servlet:

1. Container nạp class Servlet và tạo instance theo cấu hình.
2. Container gọi `init(ServletConfig)` để khởi tạo Servlet.
3. Container gọi `service()` cho request; với `HttpServlet`, `service()` phân phối tới `doGet()`, `doPost()` và các method HTTP tương ứng.
4. Khi Servlet bị loại khỏi service, container gọi `destroy()` để giải phóng tài nguyên.

Tomcat hiện thực vòng đời này thông qua các đối tượng nội bộ của Catalina, trong đó Wrapper quản lý một Servlet declaration/instance và trạng thái vòng đời liên quan. Wrapper, `StandardWrapper` và các sự kiện Lifecycle của Catalina là chi tiết Tomcat; ứng dụng portable chỉ cần dựa vào hợp đồng Servlet API.

Ví dụ ứng dụng chuẩn:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class HealthServlet extends HttpServlet {

    @Override
    public void init() throws ServletException {
        // Khởi tạo tài nguyên thuộc vòng đời Servlet.
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("OK");
    }

    @Override
    public void destroy() {
        // Giải phóng tài nguyên do Servlet sở hữu.
    }
}
```

Code trên chỉ phụ thuộc Servlet API. Ứng dụng không cần gọi `StandardWrapper` hoặc API Catalina để được Tomcat khởi tạo và gọi Servlet.

## 6. Filter và Listener: chuẩn Servlet, không phải Valve

Filter và Listener là API chuẩn của Servlet. Chúng được khai báo trong `web.xml`, annotation hoặc programmatic registration và có phạm vi gắn với web application.

Tomcat cũng cung cấp Valve trong pipeline của Catalina. Valve có thể chạy ở cấp Engine, Host hoặc Context, trước/sau các bước xử lý container tương ứng. Valve không phải Servlet Filter và không thuộc Servlet API.

| Tiêu chí | Servlet Filter | Tomcat Valve |
|---|---|---|
| Nguồn | Servlet Specification | Extension của Tomcat |
| Phạm vi | Web application và các mapping của nó | Pipeline Engine, Host hoặc Context tùy vị trí gắn |
| Cấu hình | `web.xml`, `@WebFilter`, `ServletContext.addFilter()` | `server.xml`, Context descriptor hoặc cấu hình Tomcat tương ứng |
| API | `jakarta.servlet.Filter` hoặc `javax.servlet.Filter` | `org.apache.catalina.Valve` và các lớp liên quan |
| Tính portable | Cao khi chỉ dùng API chuẩn | Phụ thuộc Tomcat |

Ví dụ, `RemoteIpValve` xử lý thông tin client/protocol được proxy chuyển tiếp là Valve của Tomcat. Một Filter tự viết có thể xử lý header, nhưng không tự động thay thế toàn bộ chức năng và vị trí pipeline của Valve.

Nên dùng Filter khi logic thuộc ứng dụng web và cần portable. Chọn Valve khi yêu cầu vận hành gắn với Tomcat, cần chạy ở cấp container hoặc muốn dùng extension Tomcat đã được hỗ trợ.

## 7. Deployment descriptor chuẩn và cấu hình Tomcat

`web.xml` mô tả thành phần và chính sách của một web application: Servlet, Filter, Listener, mapping, welcome file, error page, security constraint, session configuration và resource reference.

Tomcat dùng thêm các file riêng để cấu hình instance và Context:

| File/cấu hình | Vai trò |
|---|---|
| `conf/server.xml` | Server, Service, Connector, Engine, Host và một số Realm/Valve/Listener cấp container |
| `conf/context.xml` | Context mặc định theo cấu hình Tomcat |
| `conf/Catalina/localhost/<app>.xml` | Context descriptor riêng cho ứng dụng/Host theo quy tắc Tomcat |
| `META-INF/context.xml` trong ứng dụng | Context descriptor mà Tomcat có thể dùng theo chính sách deploy |
| `conf/web.xml` | Deployment descriptor mặc định của Tomcat áp dụng làm mặc định cho web application |
| `WEB-INF/web.xml` | Deployment descriptor riêng của ứng dụng theo chuẩn Servlet |

Ví dụ chuẩn trong `web.xml`:

```xml
<servlet>
    <servlet-name>health</servlet-name>
    <servlet-class>com.example.HealthServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>health</servlet-name>
    <url-pattern>/health</url-pattern>
</servlet-mapping>
```

Ví dụ Tomcat-specific trong `server.xml`:

```xml
<Service name="Catalina">
    <Connector port="8080" protocol="HTTP/1.1" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Đoạn thứ nhất mô tả Servlet mapping của ứng dụng. Đoạn thứ hai cấu hình cách instance Tomcat nhận request và tổ chức virtual host. Không chuyển một Connector hoặc Host definition vào `web.xml` vì chúng không thuộc deployment descriptor Servlet.

## 8. Connector và protocol handler là cơ chế của Tomcat

Servlet Specification không bắt buộc container dùng một cấu trúc HTTP connector cụ thể, cũng không quy định thuộc tính `maxThreads`, `maxConnections`, `acceptCount` hoặc protocol handler NIO/NIO2. Đây là chi tiết triển khai của Tomcat và hệ điều hành.

Trong Tomcat, Connector thường nằm trong Service và chuyển request đã được tiếp nhận tới Engine. Coyote đảm nhiệm phần protocol handling; Catalina quản lý container và ứng dụng. Ứng dụng Servlet nhìn thấy request qua `HttpServletRequest`, không cần biết request đi vào qua NIO hay NIO2.

Ví dụ Connector:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
```

Các thuộc tính và class trong ví dụ thuộc Tomcat. Nếu chuyển ứng dụng sang một Servlet container khác, cần cấu hình network listener và thread pool theo cơ chế của container mới; code Servlet không cần thay đổi chỉ vì Connector implementation khác.

## 9. Classloader: yêu cầu của ứng dụng và chiến lược của Tomcat

Ứng dụng web có thể sử dụng classpath của container và thư viện riêng đóng gói trong `WEB-INF/classes` hoặc `WEB-INF/lib`. Servlet Specification đặt ra các yêu cầu về khả năng truy cập API và class của ứng dụng; cách tổ chức đầy đủ của classloader là chi tiết implementation.

Tomcat dùng hệ classloader riêng. Ở mức khái quát có bootstrap/platform/system classloader của JVM, Common classloader của Tomcat và Webapp classloader cho từng ứng dụng. Tùy cấu hình, có thể có thêm server/shared loader. Các thư viện ở cấp container và thư viện trong từng WAR có phạm vi nhìn thấy khác nhau.

Một khác biệt đáng chú ý là quy tắc delegation. Webapp classloader của Tomcat thường ưu tiên tìm class trong web application trước, với các nhóm class được bảo vệ và các quy tắc đặc biệt để không cho ứng dụng thay thế API nền tảng/container. Thuộc tính `delegate` của Context có thể thay đổi hành vi parent-first theo cấu hình Tomcat. Đây không phải một nút cấu hình chuẩn của Servlet Specification.

Ví dụ cấu hình Tomcat:

```xml
<Context delegate="false">
    <!-- Cấu hình riêng của web application -->
</Context>
```

Không nên đổi `delegate` chỉ để che giấu xung đột dependency. Cần kiểm tra dependency tree, vị trí thư viện, API Servlet bị đóng gói nhầm và phiên bản thư viện tương thích. Không đưa `servlet-api.jar` hoặc `jakarta.servlet-api` vào `WEB-INF/lib` như một thư viện ứng dụng thông thường khi container đã cung cấp API đó.

## 10. Session: API chuẩn và cách lưu trữ của Tomcat

`HttpSession` là API chuẩn cho trạng thái gắn với một phiên người dùng qua nhiều HTTP request. Ứng dụng có thể tạo session, đọc/ghi attribute, đặt timeout và nhận sự kiện qua `HttpSessionListener`.

Ví dụ chuẩn:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", cartId);

String currentCart = (String) session.getAttribute("cartId");
```

Servlet Specification không buộc session phải được lưu trong RAM, file, database hay distributed cache. Nó quy định contract của `HttpSession` và hành vi quan sát được của ứng dụng.

Tomcat cung cấp các implementation Manager/Session riêng. `StandardManager` quản lý session của Context và có thể hỗ trợ persistence qua restart theo cấu hình; `PersistentManager` cùng Store là cơ chế riêng của Tomcat trong các phiên bản hỗ trợ. Tomcat cũng có các cơ chế clustering/replication riêng để chia sẻ session giữa các node.

Nếu triển khai nhiều Tomcat instance sau load balancer, session trong bộ nhớ một JVM không tự đồng bộ sang instance khác. Cần lựa chọn sticky session, session replication hoặc external session store theo yêu cầu availability và consistency. Các lựa chọn này thuộc kiến trúc triển khai, không được tự động đảm bảo chỉ bằng việc dùng `HttpSession`.

## 11. Bảo mật: security constraint chuẩn và Realm của Tomcat

Servlet Specification hỗ trợ khai báo bảo mật trong `web.xml`: URL pattern được bảo vệ, role được yêu cầu, cơ chế login và transport guarantee. Ứng dụng có thể dùng `HttpServletRequest.isUserInRole()` hoặc `getUserPrincipal()` để truy cập danh tính do container cung cấp.

Ví dụ khai báo chuẩn:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin API</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_ADMIN</role-name>
    </auth-constraint>
</security-constraint>

<security-role>
    <role-name>APP_ADMIN</role-name>
</security-role>
```

Realm là cơ chế của Tomcat để xác thực và lấy thông tin user/role từ nguồn dữ liệu. Các loại như `UserDatabaseRealm`, `JDBCRealm`, `JNDIRealm` và `DataSourceRealm` là implementation riêng. Cấu hình Realm trong `server.xml` hoặc Context không thuộc Servlet Specification.

Có thể thay Realm bằng nguồn danh tính khác khi chuyển container, nhưng cần cấu hình tương đương ở container mới. Ứng dụng dùng API security chuẩn có thể giữ nguyên phần lớn logic; ứng dụng gọi trực tiếp class Realm của Tomcat sẽ bị phụ thuộc implementation.

## 12. JNDI: API lookup và resource implementation

JNDI là API của Java để tra cứu resource theo tên. Web application có thể khai báo resource reference trong `web.xml` và tra cứu qua `java:comp/env`.

Ví dụ khai báo reference:

```xml
<resource-ref>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Với namespace và phiên bản Servlet/Jakarta phù hợp, khai báo resource reference là một phần của deployment descriptor chuẩn. Cách tạo datasource thực tế, pool implementation, driver và credential là trách nhiệm của container hoặc nền tảng triển khai.

Trong Tomcat, tài nguyên có thể được khai báo bằng `<Resource>` trong `server.xml`, `context.xml` hoặc Context descriptor theo phạm vi mong muốn. Đây là cấu hình Tomcat-specific. Ứng dụng lookup bằng JNDI có thể giữ tính portable hơn nếu chỉ phụ thuộc tên resource và interface chuẩn như `javax.sql.DataSource`, nhưng việc provision resource phải được ánh xạ lại khi đổi container.

Ví dụ lookup trong ứng dụng dùng Jakarta/Java naming API:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup("java:comp/env/jdbc/Orders");
```

Ví dụ resource phía Tomcat:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="com.example.jdbc.Driver"
              url="jdbc:example://db.internal/orders"
              username="${DB_USER}"
              password="${DB_PASSWORD}"
              maxActive="50" />
</Context>
```

Các thuộc tính factory và pool phụ thuộc phiên bản, thư viện pool và cấu hình Tomcat. Không lưu credential thật trực tiếp trong file được commit; dùng secret/configuration management phù hợp và bảo vệ quyền đọc cấu hình.

## 13. Async processing và các giới hạn implementation

Servlet API định nghĩa `AsyncContext`, `AsyncListener`, `startAsync()` và cơ chế dispatch/complete. Ứng dụng có thể xử lý request mà không giữ worker thread ban đầu trong suốt thời gian chờ.

Ví dụ API chuẩn:

```java
AsyncContext async = request.startAsync();
async.start(() -> {
    try {
        // Thực hiện công việc I/O hoặc xử lý dài.
        async.getResponse().getWriter().write("done");
    } catch (IOException ex) {
        // Ghi nhận lỗi theo chính sách ứng dụng.
    } finally {
        async.complete();
    }
});
```

Đây là ví dụ rút gọn; code thực tế phải xử lý exception, timeout, thread safety của response và tránh gọi `complete()` nhiều lần. Servlet API định nghĩa contract async, nhưng cách container quản lý thread pool, executor, timeout và connection là chi tiết implementation.

Tomcat có cấu hình Connector/Executor riêng. Không giả định async processing tự động tăng throughput nếu ứng dụng vẫn chờ đồng bộ trên cùng một dependency hoặc tự tạo quá nhiều thread. Cần thiết kế backpressure, giới hạn concurrency và timeout ở application layer.

## 14. Multipart upload: API chuẩn và giới hạn của container

Servlet API định nghĩa `Part`, `@MultipartConfig` và `<multipart-config>` để ứng dụng nhận multipart request. Ứng dụng có thể đọc part qua `getPart()` hoặc `getParts()`.

Tomcat thực thi parser và quản lý vùng tạm. Các thuộc tính Connector như `maxPostSize`, `maxSwallowSize` hoặc các giới hạn part theo phiên bản là cấu hình Tomcat-specific; chúng không thay thế `maxFileSize` và `maxRequestSize` trong Servlet multipart config.

Ví dụ chuẩn:

```java
@WebServlet("/upload")
@MultipartConfig(
    location = "/var/lib/app/upload-tmp",
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // getPart("file") và xử lý nội dung
}
```

Giá trị giới hạn phải phù hợp với reverse proxy, filesystem, số upload đồng thời và yêu cầu nghiệp vụ. Thư mục tạm và cơ chế cleanup thực tế phụ thuộc container và cấu hình triển khai.

## 15. Logging, JMX và quản trị

Servlet API không định nghĩa một hệ thống logging hoặc JMX MBean chuẩn cho toàn bộ container. Ứng dụng có thể dùng logging framework của mình; Tomcat có JULI để quản lý log runtime. Access log thường được cấu hình bằng Valve và pattern riêng của Tomcat.

Tomcat cũng công bố thông tin quản trị qua JMX, chẳng hạn trạng thái Connector, thread pool, session manager và các thành phần runtime. Tên MBean, thuộc tính và cách bật remote JMX phụ thuộc phiên bản và cấu hình. Đây là công cụ vận hành, không phải API Servlet mà ứng dụng portable có thể mặc định sử dụng trên mọi container.

Khi thiết kế monitoring:

- Dùng log ứng dụng cho sự kiện nghiệp vụ và lỗi trong code.
- Dùng access log để theo dõi HTTP request ở cấp container/proxy.
- Dùng metric JVM và JMX để theo dõi heap, GC, thread, connection và session.
- Liên kết các tầng bằng correlation ID/trace ID.
- Không công khai remote JMX hoặc giao diện quản trị nếu chưa có xác thực, mã hóa và giới hạn mạng.

## 16. Những dấu hiệu ứng dụng đang phụ thuộc riêng vào Tomcat

Các dấu hiệu sau cho thấy code hoặc cấu hình không còn thuần Servlet portable:

- Import trực tiếp `org.apache.catalina.*`, `org.apache.coyote.*` hoặc `org.apache.tomcat.*`.
- Đọc hoặc sửa `server.xml`, `context.xml`, `catalina.properties` từ logic ứng dụng.
- Cấu hình `Valve`, `Realm`, Tomcat Manager hoặc Tomcat-specific Session Manager.
- Dùng classloader implementation hoặc thuộc tính `delegate` riêng của Tomcat.
- Gọi JMX MBean với tên/attribute phụ thuộc Tomcat.
- Dựa vào hành vi riêng của Connector hoặc một thuộc tính không thuộc Servlet API.

Phụ thuộc implementation không nhất thiết là sai. Một hệ thống được chuẩn hóa chỉ chạy trên Tomcat có thể chủ động dùng Valve, Realm hoặc JMX của Tomcat để đáp ứng yêu cầu vận hành. Điều quan trọng là ghi rõ ranh giới phụ thuộc và không nhầm các extension đó với chuẩn Servlet.

## 17. Quy trình đánh giá tính portable khi chuyển container

Khi cần chuyển ứng dụng sang một Servlet container khác, hãy kiểm tra theo từng lớp:

1. **API dependency:** xác nhận ứng dụng chỉ dùng Servlet/Jakarta API tương thích và không đóng gói API container vào WAR.
2. **Deployment metadata:** rà soát `web.xml`, annotation, fragment và phiên bản schema.
3. **Tomcat-specific class:** tìm import `org.apache.catalina`, `org.apache.coyote` và `org.apache.tomcat`.
4. **Configuration:** tìm `server.xml`, `context.xml`, Valve, Realm, Connector và thuộc tính riêng.
5. **Session:** xác định có dùng Tomcat Manager, persistence hoặc clustering riêng hay không.
6. **JNDI:** giữ interface lookup ổn định nhưng ánh xạ resource/pool sang cơ chế của container mới.
7. **Security:** giữ role và security constraint chuẩn, thay Realm bằng nguồn xác thực tương đương.
8. **Observability:** thay JMX MBean, access log và metric riêng bằng cơ chế tương ứng.
9. **Load test:** so sánh thread, connection, latency, timeout, session và hành vi shutdown.
10. **Integration test:** kiểm thử deploy, authentication, multipart, async, error dispatch và session trên container đích.

Không chỉ kiểm tra compile thành công. Một WAR có thể build được nhưng thất bại khi deploy do khác biệt Servlet version, namespace, classloader, resource naming hoặc security provider.

## 18. Ví dụ chọn đúng lớp cho một yêu cầu

| Nhu cầu | Nên dùng chuẩn Servlet | Khi nào dùng cơ chế Tomcat |
|---|---|---|
| Ánh xạ URL tới Servlet | `@WebServlet` hoặc `web.xml` | Chỉ cần cấu hình container nếu có yêu cầu deploy đặc biệt |
| Xử lý request trước Servlet | `Filter` | Valve khi cần xử lý ở pipeline container hoặc cấp Host/Engine |
| Nhận sự kiện ứng dụng | Servlet Listener | Catalina Lifecycle Listener khi cần theo dõi vòng đời nội bộ Tomcat |
| Quản lý trạng thái người dùng | `HttpSession` | Manager/Store/Cluster khi cần persistence hoặc replication cụ thể |
| Khai báo role và URL cần bảo vệ | `security-constraint`, Servlet security API | Realm để kết nối nguồn danh tính cụ thể |
| Tra cứu datasource | JNDI API và `resource-ref` | `<Resource>` để provision datasource trong Tomcat |
| Cấu hình cổng HTTP | Không có API Servlet tương ứng | Connector trong `server.xml` hoặc cơ chế cấu hình Tomcat |
| Theo dõi request | Logging trong ứng dụng | AccessLogValve/JMX khi cần quan sát ở cấp container |

Quy tắc thực tế: phần nào mô tả hành vi của web application thì ưu tiên API và metadata chuẩn; phần nào quản lý instance, mạng, pool, danh tính, logging hoặc pipeline của container thì cấu hình theo implementation. Có thể kết hợp cả hai, nhưng phải giữ ranh giới rõ ràng.

## 19. Các nhầm lẫn thường gặp

- **Tomcat không phải toàn bộ Jakarta EE application server.** Tomcat là Servlet container và triển khai các công nghệ web liên quan theo phiên bản; không nên mặc định nó cung cấp mọi dịch vụ của một Jakarta EE full platform.
- **`server.xml` không phải deployment descriptor Servlet.** Nó cấu hình instance Tomcat; `web.xml` cấu hình web application theo chuẩn.
- **Valve không phải Filter.** Filter thuộc Servlet API; Valve là extension pipeline của Tomcat.
- **Realm không phải interface xác thực portable của Servlet.** Realm là cơ chế Tomcat cung cấp nguồn principal/role cho container.
- **Servlet API không quy định thread pool của Tomcat.** `maxThreads`, Executor và protocol handler là chi tiết implementation.
- **`HttpSession` không quy định cách session được lưu hoặc replicate.** Manager, persistence và clustering phụ thuộc container.
- **JNDI lookup có thể portable nhưng khai báo datasource thường phụ thuộc container.** Tên resource và interface phải được ánh xạ trong môi trường triển khai.
- **Dùng API chuẩn không bảo đảm WAR chạy trên mọi phiên bản container.** Vẫn phải tương thích Servlet version, Java version và namespace `javax`/`jakarta`.

## 20. Tự kiểm tra kiến thức

1. Servlet Specification quy định những gì và Tomcat quyết định những gì ở tầng implementation?
2. Vì sao `web.xml` portable hơn `server.xml`?
3. Phân biệt Filter của Servlet API với Valve của Tomcat.
4. `HttpSession` có đảm bảo session được replicate giữa hai Tomcat instance không? Giải thích.
5. Phần nào của JNDI resource declaration có thể thuộc deployment descriptor chuẩn và phần nào do Tomcat provision?
6. Vì sao thay protocol handler NIO sang NIO2 không yêu cầu sửa Servlet code?
7. Khi nào dùng Realm hoặc `RemoteIpValve` làm ứng dụng phụ thuộc Tomcat?
8. Những bước nào cần thực hiện khi chuyển WAR từ Tomcat sang một Servlet container khác?

## 21. Kết luận

Servlet Specification định nghĩa hợp đồng portable giữa ứng dụng web và container: Servlet, Filter, Listener, request/response, session, dispatch, async, multipart và security metadata. Apache Tomcat hiện thực hợp đồng đó bằng Catalina, Coyote, classloader, Manager và các extension như Valve, Realm, JNDI Resource, JMX và JULI. Ứng dụng nên dùng API chuẩn cho logic web và chỉ phụ thuộc extension Tomcat khi có yêu cầu vận hành cụ thể. Khi hiểu ranh giới này, đội phát triển có thể giữ code dễ chuyển đổi, còn đội vận hành vẫn khai thác được các khả năng cấu hình và quản trị chuyên biệt của Tomcat.
