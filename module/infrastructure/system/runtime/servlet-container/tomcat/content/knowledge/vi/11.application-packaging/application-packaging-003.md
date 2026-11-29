# WEB-INF/web.xml và web-fragment.xml

Trong một ứng dụng web Java, `WEB-INF/web.xml` là deployment descriptor chính: nơi khai báo cấu hình ở cấp ứng dụng như servlet, URL mapping, filter, listener, session, error page và security constraint. Các thư viện JAR nằm trong `WEB-INF/lib` có thể đóng góp cấu hình qua `META-INF/web-fragment.xml`. Khi Tomcat triển khai WAR, container đọc descriptor chính, phát hiện các fragment và metadata liên quan, sau đó hợp nhất chúng theo quy tắc của Servlet specification để tạo cấu hình hiệu lực cho web application.

Hai file này giải quyết hai phạm vi khác nhau. `web.xml` cho phép đội phát triển kiểm soát cấu hình toàn ứng dụng ở một nơi; `web-fragment.xml` cho phép thư viện đóng gói cấu hình cần thiết cùng với chính thư viện đó. Hiểu cách chúng được phát hiện, hợp nhất và sắp thứ tự giúp bạn tránh filter chạy sai thứ tự, listener không được gọi, servlet mapping xung đột hoặc thư viện không được kích hoạt khi deploy trên Apache Tomcat.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định đúng vị trí và vai trò của `WEB-INF/web.xml` và `META-INF/web-fragment.xml`.
- Đọc deployment descriptor để hiểu servlet, filter, listener, session, error page và security configuration.
- Giải thích cách fragment trong JAR được Tomcat phát hiện và hợp nhất vào ứng dụng.
- Phân biệt relative ordering trong fragment với absolute ordering trong `web.xml`.
- Hiểu ảnh hưởng của `metadata-complete`, annotation scanning và ServletContainerInitializer.
- Chọn đúng namespace/schema version theo phiên bản Tomcat và Jakarta Servlet.
- Kiểm tra WAR, chẩn đoán lỗi descriptor và xác minh cấu hình hiệu lực sau deploy.

## 1. Hai descriptor nằm ở đâu trong WAR?

Một WAR là archive có cấu trúc theo quy ước của Servlet. `web.xml` nằm trực tiếp trong thư mục `WEB-INF`; `web-fragment.xml` nằm bên trong thư mục `META-INF` của một thư viện JAR được đóng gói trong `WEB-INF/lib`.

```text
catalog.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml                     # descriptor chính của ứng dụng
    ├── classes/
    │   └── com/example/catalog/...
    └── lib/
        ├── security-library.jar
        │   └── META-INF/
        │       └── web-fragment.xml
        └── metrics-library.jar
            └── META-INF/
                └── web-fragment.xml
```

Sơ đồ trên minh họa vị trí. Bên trong mỗi JAR, `META-INF/web-fragment.xml` là một entry của archive, không phải file nằm cạnh JAR trong WAR. Một file đặt tại `WEB-INF/web-fragment.xml` không phải vị trí chuẩn để Tomcat phát hiện fragment.

| Thành phần | Vị trí | Phạm vi |
|---|---|---|
| `web.xml` | `WEB-INF/web.xml` | Cấu hình deployment descriptor chính của một web application |
| `web-fragment.xml` | `META-INF/web-fragment.xml` trong JAR thuộc `WEB-INF/lib` | Phần metadata mà thư viện đóng góp vào web application |
| `context.xml` của Tomcat | Thường là `META-INF/context.xml` trong ứng dụng hoặc Context descriptor do Tomcat quản lý | Cấu hình riêng của Tomcat như Resource/JNDI, Realm hoặc thuộc tính Context |
| `conf/web.xml` | Trong cấu hình instance Tomcat | Giá trị mặc định ở cấp container áp dụng cho các web application theo quy tắc Tomcat |

`context.xml` là cấu hình riêng của Tomcat, không phải Servlet deployment descriptor. `conf/web.xml` cũng không thay thế `WEB-INF/web.xml`; nó cung cấp cấu hình mặc định ở cấp server.

## 2. `WEB-INF/web.xml`: deployment descriptor chính

`web.xml` mô tả cách container triển khai và phục vụ một web application. File này có thể không cần có nếu ứng dụng dùng annotation, fragment hoặc đăng ký programmatic theo quy tắc Servlet. Khi file tồn tại, Tomcat kiểm tra XML theo schema tương ứng, đọc metadata và kết hợp với annotation hoặc fragment tùy cấu hình.

Các nhóm cấu hình thường gặp:

| Phần tử | Công dụng |
|---|---|
| `display-name`, `description` | Tên và mô tả ứng dụng |
| `context-param` | Tham số khởi tạo ở cấp `ServletContext` |
| `filter`, `filter-mapping` | Khai báo filter và request/dispatcher mà filter áp dụng |
| `listener` | Đăng ký listener của Servlet API |
| `servlet`, `servlet-mapping` | Khai báo servlet, init parameter, load-on-startup và URL mapping |
| `session-config` | Timeout, cookie/session tracking và cấu hình session |
| `mime-mapping`, `welcome-file-list` | MIME type và welcome file |
| `error-page` | Ánh xạ status code hoặc exception tới error resource |
| `security-constraint`, `login-config`, `security-role` | Khai báo ràng buộc bảo mật và role ở cấp ứng dụng |
| `resource-ref`, `env-entry` | Khai báo tham chiếu tài nguyên và environment entry |
| `absolute-ordering` | Chọn và sắp thứ tự các web fragment |

### 2.1. Ví dụ `web.xml`

Ví dụ sau dùng Servlet 6.0, phù hợp với Tomcat 10.1. Nó khai báo một context parameter, filter, listener, servlet và session timeout:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0"
         metadata-complete="false">

    <display-name>Catalog Application</display-name>

    <context-param>
        <param-name>catalog.mode</param-name>
        <param-value>production</param-value>
    </context-param>

    <filter>
        <filter-name>RequestIdFilter</filter-name>
        <filter-class>com.example.catalog.web.RequestIdFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>RequestIdFilter</filter-name>
        <url-pattern>/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
        <dispatcher>ASYNC</dispatcher>
    </filter-mapping>

    <listener>
        <listener-class>com.example.catalog.web.ApplicationListener</listener-class>
    </listener>

    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.catalog.web.CatalogServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>
    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog/*</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found.jsp</location>
    </error-page>
</web-app>
```

Ví dụ chỉ minh họa cấu trúc. Đường dẫn class phải tồn tại trong `WEB-INF/classes` hoặc thư viện phù hợp; cookie `secure=true` chỉ nên dùng khi ứng dụng được truy cập qua HTTPS theo đúng kiến trúc proxy/TLS. XML phải tuân thủ thứ tự phần tử của schema; không thể tùy ý chuyển `filter-mapping` xuống sau `servlet-mapping` nếu schema không cho phép.

### 2.2. Khai báo servlet và mapping

Phần tử `servlet` đặt tên logic cho servlet, chỉ ra lớp triển khai và có thể khai báo init parameter, load-on-startup, async-supported hoặc multipart configuration. `servlet-mapping` liên kết tên servlet với URL pattern.

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.catalog.ReportServlet</servlet-class>
    <init-param>
        <param-name>format</param-name>
        <param-value>csv</param-value>
    </init-param>
    <load-on-startup>2</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>ReportServlet</servlet-name>
    <url-pattern>/reports/*</url-pattern>
</servlet-mapping>
```

Container tạo servlet instance theo vòng đời Wrapper. Servlet có `load-on-startup` không âm thường được khởi tạo khi ứng dụng start; giá trị nhỏ hơn được khởi tạo trước. Servlet lazy-load có thể chỉ được tạo khi request đầu tiên tới mapping.

### 2.3. Khai báo filter và listener

Filter được khai báo bằng `filter` và gắn với request bằng `filter-mapping`. Có thể ánh xạ theo URL pattern hoặc servlet-name; dispatcher type xác định filter chạy cho REQUEST, FORWARD, INCLUDE, ERROR hay ASYNC.

Listener đăng ký các callback vòng đời ứng dụng hoặc request/session. Ví dụ `ServletContextListener` có thể chuẩn bị tài nguyên khi ứng dụng khởi động và giải phóng chúng khi Context dừng. Không dùng listener để tạo thread nền mà không có cơ chế dừng và cleanup.

Thứ tự `filter-mapping` trong descriptor ảnh hưởng thứ tự filter áp dụng. Khi filter phụ thuộc nhau, hãy khai báo thứ tự rõ ràng và kiểm thử cả request bình thường lẫn error/forward/async dispatch.

### 2.4. Session, error page và security constraint

`session-config` có thể đặt thời gian timeout theo phút, cookie name, cookie path, HttpOnly, Secure và cách tracking session được phép. `error-page` ánh xạ status code hoặc exception type tới trang xử lý lỗi. `security-constraint` mô tả resource collection, transport guarantee và role được phép truy cập.

Các khai báo trong `web.xml` mô tả chính sách ứng dụng; chúng không thay thế việc cấu hình TLS ở Connector hoặc cấu hình Resource/JNDI riêng của Tomcat. Ví dụ `transport-guarantee` có thể yêu cầu CONFIDENTIAL, nhưng Connector/proxy vẫn phải được cấu hình để HTTPS hoạt động đúng.

## 3. Namespace và schema version theo Tomcat

Tên package Servlet đã chuyển từ `javax.servlet` sang `jakarta.servlet` bắt đầu với Jakarta EE 9. Vì vậy namespace XML, schema version và thư viện API phải khớp với phiên bản Tomcat đích.

| Tomcat | Servlet API | Namespace Java | Namespace XML thường dùng |
|---|---|---|---|
| Tomcat 8.5 | Servlet 3.1 | `javax.servlet` | `http://xmlns.jcp.org/xml/ns/javaee` |
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet` | `http://xmlns.jcp.org/xml/ns/javaee` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |

Ví dụ descriptor Servlet 4.0 dùng namespace Java EE và schema `web-app_4_0.xsd`; descriptor Servlet 6.0 dùng namespace Jakarta EE và schema `web-app_6_0.xsd`. Khi chuyển từ Tomcat 9 sang Tomcat 10+, ngoài đổi namespace XML còn phải chuyển dependency, import và framework từ `javax.*` sang `jakarta.*` tương ứng. Đổi mỗi URL schema không làm bytecode `javax.servlet` tương thích với runtime Jakarta.

Không khai báo schema version mới hơn phiên bản Servlet mà Tomcat hỗ trợ. Một descriptor không tương thích có thể khiến quá trình deploy thất bại hoặc một số metadata không được hiểu như mong đợi. Hãy chọn đúng schema theo phiên bản container đích và kiểm tra log khi deploy.

## 4. `metadata-complete` và annotation scanning

Servlet hỗ trợ khai báo metadata qua descriptor và annotation. Ví dụ annotation có thể đăng ký servlet, filter, listener, multipart config hoặc security-related metadata. `metadata-complete` cho container biết descriptor có được xem là đầy đủ hay không.

- `metadata-complete="false"` hoặc không khai báo: container có thể xử lý annotation và web fragments theo quy tắc của Servlet specification.
- `metadata-complete="true"` trên `web-app`: container coi descriptor chính là nguồn metadata hoàn chỉnh và bỏ qua annotation scanning cùng web-fragment metadata theo quy tắc của specification.

Ví dụ:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0"
         metadata-complete="true">
    <!-- Khai báo metadata cần thiết trực tiếp trong descriptor -->
</web-app>
```

Chỉ bật `metadata-complete="true"` khi ứng dụng đã khai báo đầy đủ thành phần cần thiết trong descriptor và không phụ thuộc vào web fragments hoặc annotation scanning. Nếu framework dựa vào ServletContainerInitializer hoặc đăng ký thành phần bằng API, hãy kiểm tra riêng cơ chế khởi tạo đó; không suy luận rằng một thuộc tính metadata đã tắt mọi extension startup của container.

### 4.1. Annotation không thay thế mọi cấu hình descriptor

`@WebServlet`, `@WebFilter` và `@WebListener` giúp cấu hình thành phần gần code. Tuy nhiên, `web.xml` vẫn hữu ích khi cần quản lý tập trung, đặt thứ tự filter tường minh, cấu hình bảo mật/session, hoặc override metadata theo quy tắc Servlet. Một ứng dụng có thể dùng kết hợp annotation và descriptor nếu không bật `metadata-complete` để tắt việc xử lý metadata tương ứng.

Khi cùng một thành phần được khai báo nhiều nơi, không nên giả định “cấu hình ở file đọc sau luôn thắng”. Servlet specification quy định cách hợp nhất và xử lý xung đột cho từng loại metadata. Tên servlet/filter trùng, mapping xung đột hoặc metadata không tương thích có thể khiến ứng dụng không deploy được.

## 5. `web-fragment.xml`: metadata do thư viện đóng góp

Một thư viện JAR trong `WEB-INF/lib` có thể cần đăng ký filter, listener, servlet, context parameter hoặc metadata khác để hoạt động. Thay vì yêu cầu ứng dụng thêm tất cả khai báo vào `web.xml`, thư viện có thể đóng gói `META-INF/web-fragment.xml`.

Ví dụ cấu trúc thư viện:

```text
security-library.jar
├── com/example/security/AuthenticationFilter.class
├── com/example/security/SecurityContextListener.class
└── META-INF/
    └── web-fragment.xml
```

Fragment không phải một web application độc lập. Nó chỉ đóng góp metadata vào web application chứa JAR đó. Nếu JAR không được đặt trong `WEB-INF/lib` hoặc container không quét JAR tương ứng, fragment có thể không được phát hiện.

### 5.1. Ví dụ `web-fragment.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-fragment_6_0.xsd"
              version="6.0">

    <name>security-library</name>

    <filter>
        <filter-name>LibraryAuthenticationFilter</filter-name>
        <filter-class>com.example.security.AuthenticationFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>LibraryAuthenticationFilter</filter-name>
        <url-pattern>/api/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
    </filter-mapping>

    <listener>
        <listener-class>com.example.security.SecurityContextListener</listener-class>
    </listener>
</web-fragment>
```

`name` định danh fragment và được dùng khi khai báo ordering. Nếu fragment khai báo tên, tên đó phải duy nhất trong web application; fragment cần được tham chiếu trực tiếp trong ordering phải có tên. Một fragment có thể khai báo nhiều loại metadata Servlet; hãy chỉ đóng gói những cấu hình thực sự thuộc trách nhiệm của thư viện để tránh gây bất ngờ cho ứng dụng sử dụng nó.

### 5.2. Vì sao thư viện nên dùng web fragment?

Fragment giúp thư viện tự mô tả thành phần cần đăng ký. Khi thêm JAR vào `WEB-INF/lib`, ứng dụng có thể nhận filter/listener hoặc cấu hình mặc định của thư viện mà không phải sao chép từng khai báo vào `web.xml`.

Ví dụ, một thư viện bảo mật có thể đăng ký filter xác thực; thư viện quan sát có thể đăng ký listener hoặc filter tracing. Tuy nhiên, ứng dụng cần biết các filter này tồn tại, đường dẫn chúng áp dụng và thứ tự chúng chạy. Tài liệu của thư viện nên nêu rõ fragment đóng góp gì và có thể cấu hình hoặc vô hiệu hóa như thế nào.

## 6. Hợp nhất web.xml, web fragments và annotation

Khi deploy, container xây dựng metadata hiệu lực từ nhiều nguồn:

```text
WAR
 |
 +--> WEB-INF/web.xml
 |
 +--> WEB-INF/classes (annotation trên class)
 |
 +--> WEB-INF/lib/*.jar
         |
         +--> META-INF/web-fragment.xml
         +--> annotation trên class trong thư viện
         +--> ServletContainerInitializer (nếu có)
 |
 v
Xử lý metadata và ordering theo Servlet specification
 |
 v
Đăng ký servlet / filter / listener / mapping
 |
 v
Khởi tạo Context và ứng dụng
```

Sơ đồ mô tả các nguồn metadata ở mức khái niệm. ServletContainerInitializer là cơ chế pluggability riêng, thường được thư viện/framework đăng ký qua `META-INF/services/jakarta.servlet.ServletContainerInitializer`; nó không đồng nhất với `web-fragment.xml`, dù cả hai có thể nằm trong cùng một JAR.

### 6.1. Không có quy tắc “last wins” chung

Việc hợp nhất không phải nối XML tùy ý hoặc lấy toàn bộ giá trị từ file đọc sau cùng. Container áp dụng quy tắc của Servlet specification theo từng loại khai báo. Một số metadata có thể được bổ sung; một số tên phải duy nhất; mapping có thể được kết hợp; xung đột không hợp lệ có thể làm deploy thất bại.

Các nguyên tắc thực tế:

- Dùng tên servlet và filter có tính duy nhất, có prefix theo thư viện khi cần.
- Tránh để nhiều JAR cùng đăng ký cùng một URL mapping nếu không có thiết kế rõ ràng.
- Không phụ thuộc thứ tự quét JAR mặc định nếu thứ tự listener/filter ảnh hưởng hành vi.
- Khi có lỗi duplicate hoặc conflict, đọc log deploy để biết metadata nào xung đột; sửa nguồn khai báo thay vì thêm một mapping khác để che lỗi.

### 6.2. Fragment không được xử lý khi nào?

Fragment có thể không được áp dụng nếu:

- JAR không nằm trong `WEB-INF/lib` của ứng dụng.
- `META-INF/web-fragment.xml` không có trong JAR hoặc đặt sai đường dẫn.
- `metadata-complete="true"` trong descriptor chính làm container bỏ qua web-fragment metadata theo quy tắc Servlet.
- JAR bị loại khỏi phạm vi quét pluggability của container.
- Fragment hoặc schema không tương thích với Servlet version mà Tomcat hỗ trợ.
- `absolute-ordering` không đưa fragment vào danh sách xử lý.

Trong Tomcat, việc phát hiện fragment/annotation/initializer có liên quan tới JarScanner và JarScanFilter. Cấu hình quét JAR có thể được tinh chỉnh để giảm thời gian startup, nhưng bỏ qua nhầm thư viện có thể làm mất filter, listener hoặc initializer mà framework cần. Chỉ tối ưu danh sách JAR sau khi biết rõ thư viện nào đóng góp metadata.

## 7. Relative ordering trong web-fragment.xml

Các fragment có thể khai báo quan hệ thứ tự tương đối bằng phần tử `ordering`. Phần tử này nằm trong `web-fragment.xml` và dùng tên fragment khác để chỉ định chạy trước hay sau.

Ví dụ fragment `metrics-library` muốn chạy sau `security-library`:

```xml
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              version="6.0">
    <name>metrics-library</name>

    <ordering>
        <after>
            <name>security-library</name>
        </after>
    </ordering>

    <filter>
        <filter-name>MetricsFilter</filter-name>
        <filter-class>com.example.metrics.MetricsFilter</filter-class>
    </filter>
    <filter-mapping>
        <filter-name>MetricsFilter</filter-name>
        <url-pattern>/*</url-pattern>
    </filter-mapping>
</web-fragment>
```

Fragment khác có thể khai báo:

```xml
<ordering>
    <before>
        <name>metrics-library</name>
    </before>
</ordering>
```

`before` và `after` mô tả quan hệ tương đối giữa fragment. Có thể dùng `<others/>` để chỉ nhóm fragment còn lại trong relative ordering. Các ràng buộc cần tạo được thứ tự hợp lệ; quan hệ vòng hoặc tham chiếu không nhất quán có thể khiến container không xác định được thứ tự hợp lệ.

Nếu không có ordering tường minh, ứng dụng không nên dựa vào thứ tự quét JAR ngẫu nhiên. Khi thứ tự filter hoặc listener quan trọng, hãy khai báo quan hệ rõ ràng và kiểm thử trên phiên bản Tomcat đích.

## 8. Absolute ordering trong web.xml

Ứng dụng có thể kiểm soát thứ tự fragment ở cấp tổng thể bằng `absolute-ordering` trong `WEB-INF/web.xml`. Đây là cơ chế mạnh hơn relative ordering: ứng dụng liệt kê fragment theo thứ tự mong muốn và có thể quyết định có đưa các fragment còn lại vào xử lý hay không.

Ví dụ phần tử ordering:

```xml
<absolute-ordering>
    <name>security-library</name>
    <name>metrics-library</name>
    <others/>
</absolute-ordering>
```

Đặt phần tử này tại vị trí `absolute-ordering` được quy định trong thứ tự phần tử của schema `web-app` tương ứng. Khi có `absolute-ordering`, thứ tự tương đối trong các fragment không còn là cơ sở quyết định thứ tự tổng thể.

Hai trường hợp cần nhớ:

- Nếu liệt kê fragment cụ thể và có `<others/>`, các fragment còn lại cũng được đưa vào tại vị trí của wildcard theo quy tắc Servlet.
- Nếu không có `<others/>`, các fragment không được liệt kê sẽ không được đưa vào quá trình xử lý fragment.

Điều này có thể làm thư viện biến mất khỏi cấu hình hiệu lực nếu ứng dụng thêm `absolute-ordering` nhưng quên fragment mà thư viện cần. Hãy kiểm tra filter, listener, servlet và initializer của framework sau khi thay đổi ordering.

## 9. Thứ tự ảnh hưởng tới điều gì?

Fragment ordering không chỉ là thứ tự đọc XML. Nó có thể ảnh hưởng đến thứ tự hợp nhất và đăng ký các thành phần như listener, filter và servlet. Đặc biệt, thứ tự filter có thể làm thay đổi hành vi xác thực, tracing, CORS, encoding hoặc ghi response.

Ví dụ, nếu `CompressionFilter` chạy trước filter ghi body, filter ghi body có thể không tạo ra dữ liệu mà compression filter mong đợi. Nếu filter xác thực chạy sau filter nghiệp vụ, request có thể đi vào code nghiệp vụ trước khi principal được thiết lập. Thiết kế tốt cần xác định dependency và đặt thứ tự rõ ràng.

Đối với filter được khai báo trong `web.xml`, thứ tự `filter-mapping` cũng quan trọng. Fragment ordering quyết định cách metadata từ các fragment được hợp nhất; không nên thay thế việc kiểm tra mapping cuối cùng bằng suy đoán từ tên JAR.

## 10. Phân biệt web-fragment và ServletContainerInitializer

Hai cơ chế thường xuất hiện cùng nhau trong thư viện Servlet nhưng có nhiệm vụ khác nhau:

| Cơ chế | Vị trí/đăng ký | Vai trò |
|---|---|---|
| `web-fragment.xml` | `META-INF/web-fragment.xml` trong JAR | Khai báo metadata dạng deployment descriptor để container hợp nhất |
| `ServletContainerInitializer` | Lớp được khai báo qua `META-INF/services/jakarta.servlet.ServletContainerInitializer` (hoặc `javax.servlet.ServletContainerInitializer` trên Servlet 4.0 trở xuống) | Chạy callback khởi tạo và có thể đăng ký servlet/filter/listener bằng API |
| Annotation Servlet | Trên class như `@WebServlet`, `@WebFilter`, `@WebListener` | Khai báo metadata trực tiếp trong mã Java để container quét |

Framework có thể dùng một hoặc nhiều cơ chế trên. Ví dụ, framework có thể dùng ServletContainerInitializer để phát hiện component và đăng ký servlet/filter bằng `ServletContext.addServlet()` hoặc `addFilter()`. Nếu ứng dụng bật `metadata-complete`, cần kiểm tra riêng cơ chế SCI và framework thay vì giả định mọi startup extension đều bị tắt.

## 11. Tomcat quét JAR và phát hiện fragment

Trong quá trình deploy, Tomcat sử dụng cơ chế JarScanner để tìm metadata trong JAR của ứng dụng. Việc quét phục vụ nhiều mục đích như phát hiện web fragments, annotation pluggability và TLD cho JSP. JarScanFilter cho phép bỏ qua hoặc giới hạn một số JAR nhằm giảm thời gian startup.

Khi một fragment không được phát hiện, kiểm tra theo thứ tự:

1. JAR có thực sự nằm trong `WEB-INF/lib` của WAR đã deploy không?
2. `jar tf library.jar` có hiển thị `META-INF/web-fragment.xml` không?
3. XML fragment có đúng namespace và schema version không?
4. `metadata-complete` của web application có đang tắt việc xử lý fragment không?
5. Cấu hình JarScanner/JarScanFilter có bỏ qua JAR đó không?
6. `absolute-ordering` có đưa fragment vào xử lý không?
7. Log deploy có báo duplicate name, descriptor parse error hoặc lỗi class loading không?

Không thêm tất cả JAR vào danh sách scan một cách tùy tiện. Quét toàn bộ thư viện lớn có thể làm tăng thời gian deploy; bỏ qua quá nhiều JAR lại khiến framework mất metadata cần thiết. Tối ưu dựa trên danh sách dependency thực tế và kết quả đo startup.

## 12. Build và kiểm tra WAR

Trước khi deploy, xác minh cấu trúc archive và nội dung descriptor. Có thể dùng lệnh `jar tf`:

```bash
jar tf build/libs/catalog.war
```

Trong output, kiểm tra:

```text
WEB-INF/web.xml
WEB-INF/classes/com/example/catalog/...
WEB-INF/lib/security-library.jar
WEB-INF/lib/metrics-library.jar
```

Sau đó kiểm tra nội dung fragment trong JAR thư viện:

```bash
jar tf build/libs/security-library.jar
```

Kết quả cần có:

```text
META-INF/web-fragment.xml
com/example/security/AuthenticationFilter.class
```

Nếu cần đọc descriptor từ JAR:

```bash
jar xf build/libs/security-library.jar META-INF/web-fragment.xml
```

Thực hiện trong thư mục tạm của môi trường build để không làm thay đổi source tree. Không chỉnh trực tiếp nội dung archive đã build; hãy sửa nguồn cấu hình hoặc dependency rồi build lại để artifact có thể tái tạo.

## 13. Deploy trên Tomcat và xác minh cấu hình hiệu lực

Đưa WAR vào `appBase` của Host hoặc dùng pipeline/Manager đã được tổ chức phê duyệt. Khi Tomcat deploy, nó đọc descriptor, quét thư viện, hợp nhất metadata và khởi tạo Context.

Sau deploy, kiểm tra:

- Log Catalina/Host/Context không có lỗi parse XML hoặc class loading.
- Filter và listener được khởi tạo đúng, không bị bỏ qua do ordering hoặc scanning.
- Servlet mapping không xung đột và endpoint hoạt động.
- Filter chạy đúng thứ tự cho REQUEST, FORWARD, ERROR và ASYNC theo cấu hình.
- Session timeout/cookie settings được áp dụng.
- Error page, security constraint và role mapping hoạt động theo yêu cầu.
- Framework SCI hoặc programmatic registration đã chạy nếu ứng dụng phụ thuộc vào chúng.

Tomcat có thể deploy thành công nhưng ứng dụng vẫn có hành vi sai nếu fragment không được phát hiện hoặc filter mapping không đúng. Vì vậy cần kiểm thử request thực tế, không chỉ kiểm tra trạng thái Context là STARTED.

## 14. Lỗi thường gặp và cách xử lý

**Ứng dụng báo không tìm thấy servlet/filter:** kiểm tra class path, tên lớp trong descriptor, namespace API, `metadata-complete`, annotation scanning và JAR chứa fragment.

**Fragment không được phát hiện:** kiểm tra vị trí `META-INF/web-fragment.xml` trong JAR, vị trí JAR trong `WEB-INF/lib`, JarScanner/JarScanFilter và `absolute-ordering`.

**Lỗi duplicate fragment name:** hai JAR dùng cùng `<name>`. Đổi tên fragment để bảo đảm duy nhất và cập nhật các quan hệ ordering tham chiếu tên đó.

**Filter chạy sai thứ tự:** kiểm tra `filter-mapping` trong `web.xml`, relative ordering trong fragment và absolute ordering của ứng dụng. Ghi log ở đầu/cuối `doFilter()` để xác nhận thứ tự runtime.

**Listener không được gọi:** kiểm tra khai báo listener, fragment có được xử lý không, class có load được không và Context có khởi động hoàn tất không. Phân biệt `LifecycleListener` nội bộ Tomcat với `ServletContextListener` của ứng dụng.

**Tomcat báo schema hoặc XML parse error:** xác minh namespace, `version`, XSD, thứ tự phần tử và encoding của file. Không dùng descriptor Servlet 6.1 trên Tomcat chỉ hỗ trợ Servlet 6.0.

**Nâng cấp Tomcat 9 lên 10 làm lỗi class:** kiểm tra package `javax.servlet` còn sót trong bytecode/dependency; chuyển ứng dụng và thư viện sang `jakarta.servlet` tương thích.

**Framework không khởi tạo:** kiểm tra SCI trong `META-INF/services`, JAR có bị JarScanFilter bỏ qua không và phiên bản framework có hỗ trợ Servlet/Jakarta version của Tomcat không.

**Ứng dụng deploy được nhưng filter không chạy cho error/async:** filter mapping có thể chỉ khai báo REQUEST. Thêm dispatcher type cần thiết và bật async support nhất quán trên servlet/filter.

## 15. Quy trình thiết kế descriptor cho ứng dụng và thư viện

Khi phát triển ứng dụng Tomcat:

1. Dùng `web.xml` cho cấu hình trung tâm cần kiểm soát rõ ở cấp ứng dụng.
2. Dùng annotation cho thành phần gắn chặt với code nếu muốn cấu hình gần class.
3. Dùng `web-fragment.xml` khi phát triển một thư viện cần tự đăng ký metadata Servlet.
4. Đặt tên servlet, filter và fragment duy nhất, có prefix theo thư viện để tránh xung đột.
5. Chỉ khai báo ordering khi có dependency thật; không tạo ordering vòng.
6. Dùng `absolute-ordering` khi ứng dụng cần kiểm soát danh sách fragment được xử lý; nhớ `<others/>` nếu muốn giữ các fragment còn lại.
7. Chỉ bật `metadata-complete` khi đã hiểu tác động lên annotation và fragment.
8. Đóng gói WAR, kiểm tra archive và dependency JAR trước khi deploy.
9. Kiểm thử trên đúng phiên bản Tomcat/Jakarta Servlet mục tiêu.
10. Đọc log deploy và kiểm tra hành vi runtime sau khi Context start.

## 16. Bài thực hành: một ứng dụng dùng hai web fragments

Tạo một WAR `catalog.war` có hai thư viện:

- `security-library.jar` đăng ký `AuthenticationFilter` cho `/api/*`.
- `metrics-library.jar` đăng ký `MetricsFilter` cho `/*`.

Thực hiện:

1. Đóng gói `META-INF/web-fragment.xml` vào mỗi JAR và đặt `<name>` khác nhau.
2. Khai báo `security-library` trước `metrics-library` bằng relative ordering hoặc absolute ordering.
3. Đóng gói cả hai JAR vào `WEB-INF/lib` và `web.xml` vào `WEB-INF`.
4. Dùng `jar tf` kiểm tra đúng vị trí các descriptor.
5. Deploy lên Tomcat phù hợp với schema version.
6. Gửi request tới `/api/orders` và kiểm tra log thứ tự filter.
7. Gửi request tới URL ngoài `/api/*` để xác nhận AuthenticationFilter không chạy nếu mapping chỉ giới hạn API.
8. Thử bật `metadata-complete="true"` trong môi trường lab để quan sát tác động tới fragment; sau đó khôi phục cấu hình.
9. Thử bỏ `<others/>` khỏi absolute ordering và quan sát fragment không được liệt kê bị loại khỏi xử lý.
10. Ghi lại log deploy, thứ tự filter và cấu hình cuối cùng.

Kết quả mong đợi là bạn giải thích được fragment nào được xử lý, fragment nào bị loại, thứ tự filter xuất phát từ đâu và vì sao một JAR có thể nằm trong WAR nhưng metadata của nó không xuất hiện trong ứng dụng.

## 17. Checklist trước khi phát hành WAR

- [ ] `WEB-INF/web.xml` nằm đúng vị trí và dùng schema version tương thích Tomcat.
- [ ] Namespace XML khớp Servlet API (`javax` hoặc `jakarta`).
- [ ] Servlet/filter/listener class tồn tại trong `WEB-INF/classes` hoặc dependency JAR.
- [ ] Mọi fragment nằm tại `META-INF/web-fragment.xml` bên trong JAR ở `WEB-INF/lib`.
- [ ] Tên fragment, servlet và filter không xung đột.
- [ ] Filter mapping và dispatcher type đúng yêu cầu.
- [ ] Relative/absolute ordering không mâu thuẫn; `<others/>` được dùng đúng ý định.
- [ ] `metadata-complete` không vô tình tắt metadata mà framework cần.
- [ ] JarScanner không bỏ qua thư viện có fragment/initializer cần thiết.
- [ ] Context descriptor Tomcat và `web.xml` không bị nhầm lẫn.
- [ ] WAR được kiểm tra nội dung bằng `jar tf` và deploy thử trên phiên bản Tomcat đích.
- [ ] Log startup và request test xác nhận filter, listener, servlet, session và error page hoạt động.

## 18. Những điểm cần nhớ

- `WEB-INF/web.xml` là deployment descriptor chính của web application.
- `META-INF/web-fragment.xml` nằm trong JAR của `WEB-INF/lib` và đóng góp metadata cho ứng dụng chứa JAR.
- Container hợp nhất descriptor, fragments và metadata khác theo quy tắc Servlet specification; không có quy tắc “last wins” chung.
- `ordering` trong fragment mô tả thứ tự tương đối; `absolute-ordering` trong `web.xml` kiểm soát thứ tự tổng thể và có thể loại fragment không được liệt kê.
- `metadata-complete` ảnh hưởng việc xử lý annotation và fragment; SCI là cơ chế pluggability riêng cần kiểm tra theo framework/container.
- Namespace và schema version phải khớp Tomcat/Jakarta Servlet; Tomcat 10+ dùng `jakarta.servlet`, Tomcat 9 dùng `javax.servlet`.
- Khi deploy trên Tomcat, cần xác minh JarScanner, log Context và hành vi filter/listener thực tế.

Khi hiểu rõ hai deployment descriptor, bạn có thể tổ chức cấu hình ứng dụng tập trung trong `web.xml`, đóng gói cấu hình thư viện bằng `web-fragment.xml`, kiểm soát thứ tự tích hợp và chẩn đoán chính xác vì sao metadata không được áp dụng trên Tomcat.
