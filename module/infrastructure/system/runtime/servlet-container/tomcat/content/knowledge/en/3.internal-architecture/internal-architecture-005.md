# Context và một ứng dụng web

Trong Apache Tomcat, một ứng dụng web được triển khai và vận hành bên trong một **Context**. Context là đơn vị mà Tomcat dùng để gắn một ứng dụng với một virtual host và một context path, quản lý vòng đời ứng dụng, cấu hình tài nguyên, session và các thành phần servlet của ứng dụng đó.

Ví dụ, một máy chủ có thể phục vụ hai ứng dụng:

- `https://shop.example.com/orders/` được ánh xạ tới ứng dụng đơn hàng.
- `https://shop.example.com/catalog/` được ánh xạ tới ứng dụng danh mục sản phẩm.

Cả hai ứng dụng có thể chạy trong cùng một Tomcat instance, cùng một JVM và cùng một Host, nhưng mỗi ứng dụng có Context riêng. Context giúp Tomcat định tuyến request và quản lý cấu hình, tài nguyên, classloader cùng vòng đời của từng ứng dụng.

## 1. Ứng dụng web và Context trong kiến trúc Tomcat

### 1.1. Một ứng dụng web là gì?

Ứng dụng web Java chạy trên Servlet API thường được đóng gói thành một file WAR (Web Application Archive) hoặc triển khai dưới dạng một thư mục đã giải nén. Một ứng dụng có thể chứa servlet, filter, listener, trang JSP, tài nguyên tĩnh, thư viện Java và cấu hình triển khai.

Ví dụ cấu trúc một ứng dụng tên `orders`:

```text
orders/
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/orders/OrdersServlet.class
│   └── lib/
│       ├── orders-service.jar
│       └── json-library.jar
└── META-INF/
    └── context.xml
```

Các thành phần quan trọng:

- Tài nguyên nằm ngoài `WEB-INF` như HTML, CSS, JavaScript và ảnh có thể được phục vụ trực tiếp theo cơ chế tài nguyên của ứng dụng.
- `WEB-INF/web.xml` là deployment descriptor của ứng dụng, dùng khai báo servlet, filter, listener, tham số khởi tạo và các ràng buộc bảo mật theo Servlet specification.
- `WEB-INF/classes` chứa class và resource của chính ứng dụng.
- `WEB-INF/lib` chứa thư viện JAR riêng của ứng dụng.
- `META-INF/context.xml` có thể chứa Context descriptor dành cho Tomcat, tùy chính sách triển khai của Host.

Client không thể truy cập trực tiếp nội dung bên trong `WEB-INF` hoặc `META-INF` bằng URL thông thường. Đây là vùng cấu hình và thành phần nội bộ của ứng dụng.

### 1.2. Context nằm ở đâu trong cây Container?

Tomcat tổ chức các thành phần xử lý theo cây Container. Với một cấu hình thông dụng, cây có dạng:

```mermaid
flowchart TD
    E[Engine] --> H1[Host: shop.example.com]
    E --> H2[Host: admin.example.com]
    H1 --> C1[Context: /orders]
    H1 --> C2[Context: /catalog]
    H2 --> C3[Context: /]
    C1 --> W1[Wrapper: OrdersServlet]
    C1 --> W2[Wrapper: HealthServlet]
    C2 --> W3[Wrapper: CatalogServlet]
```

Các cấp có vai trò khác nhau:

| Thành phần | Phạm vi | Trách nhiệm |
|---|---|---|
| `Engine` | Một bộ máy xử lý trong Service | Nhận request đã qua connector và chọn Host phù hợp |
| `Host` | Một virtual host | Đại diện cho tên máy chủ, ví dụ `shop.example.com`, và quản lý các ứng dụng được triển khai trên host đó |
| `Context` | Một ứng dụng web trong một Host | Quản lý cấu hình, vòng đời, tài nguyên, session và các thành phần servlet của ứng dụng |
| `Wrapper` | Một servlet được khai báo trong Context | Quản lý cấu hình và vòng đời của servlet tương ứng |

Vì vậy, một ứng dụng web được triển khai trong Tomcat thường tương ứng với một Context bên dưới một Host. Cùng một Context không phải là toàn bộ Tomcat server và cũng không phải một JVM riêng.

Trong mã nguồn Tomcat, `org.apache.catalina.Context` là abstraction của container cho ứng dụng web; implementation phổ biến là `StandardContext`. Context chứa các Wrapper, pipeline, cấu hình ứng dụng và các thành phần phục vụ quá trình khởi động/dừng ứng dụng.

### 1.3. Phân biệt `Context` và `ServletContext`

Hai tên gọi này liên quan chặt chẽ nhưng thuộc hai góc nhìn khác nhau:

- **Catalina `Context`:** đối tượng container nội bộ của Tomcat, tham gia vào cây Engine–Host–Context–Wrapper và quản lý vòng đời ứng dụng.
- **`jakarta.servlet.ServletContext` hoặc `javax.servlet.ServletContext`:** API mà mã ứng dụng sử dụng để truy cập môi trường chung của ứng dụng web.

ServletContext là giao diện runtime được cung cấp cho ứng dụng. Tùy phiên bản Tomcat, package Servlet API có thể là `javax.servlet` (Tomcat 9 và các thế hệ Servlet cũ) hoặc `jakarta.servlet` (Tomcat 10 trở lên). Đây là khác biệt namespace quan trọng khi biên dịch và triển khai ứng dụng.

Ví dụ một servlet đọc context path và một tham số cấu hình:

```java
// Ví dụ theo Jakarta Servlet API (Tomcat 10+)
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class ApplicationInfoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws ServletException, IOException {

        jakarta.servlet.ServletContext context = getServletContext();
        String contextPath = context.getContextPath();
        String environment = context.getInitParameter("application.environment");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().printf(
                "Context path: %s%nEnvironment: %s%n",
                contextPath,
                environment);
    }
}
```

ServletContext được chia sẻ bởi các servlet và thành phần trong cùng một ứng dụng web. Ví dụ, ứng dụng có thể dùng context attributes để chia sẻ một đối tượng dùng chung trong thời gian chạy. Những attributes này không tự động được chia sẻ sang Context khác.

## 2. Context path và cách Tomcat chọn ứng dụng

### 2.1. Context path là gì?

Context path là phần đầu của URL path dùng để định tuyến request tới một ứng dụng web trong Host. Context path thường bắt đầu bằng dấu `/`; ứng dụng ROOT có context path rỗng (`""`).

Ví dụ:

| URL | Context path | Phần path còn lại trong ứng dụng |
|---|---|---|
| `https://shop.example.com/orders/api/items` | `/orders` | `/api/items` |
| `https://shop.example.com/catalog/products/10` | `/catalog` | `/products/10` |
| `https://shop.example.com/` | `""` (ROOT) | `/` |

Tomcat xử lý định tuyến theo các bước chính:

1. Connector nhận request HTTP.
2. Engine chọn Host dựa trên thông tin hostname của request, thường là header `Host` với HTTP/1.1 hoặc `:authority` trong HTTP/2; nếu không có Host phù hợp thì có thể dùng Host mặc định.
3. Host chọn Context có context path khớp với URL path. Khi nhiều context path có thể khớp, quy tắc chọn context cụ thể nhất được áp dụng.
4. Context tiếp tục chọn Wrapper/servlet theo servlet mapping.
5. Filter chain chạy trước servlet tương ứng theo cấu hình; servlet xử lý request và tạo response.

SNI trong TLS và HTTP Host có vai trò khác nhau. SNI giúp TLS chọn chứng thư/cấu hình TLS phù hợp trong lúc bắt tay; Host hoặc `:authority` giúp tầng HTTP định tuyến request tới virtual host. Khi một proxy được cấu hình sai, hostname dùng trong TLS và hostname gửi ở HTTP có thể không đồng nhất, dẫn tới chọn chứng thư đúng nhưng định tuyến tới ứng dụng không mong muốn hoặc ngược lại.

### 2.2. Context path được suy ra từ tên triển khai

Với cách triển khai tự động phổ biến, Tomcat suy ra context path từ tên WAR hoặc thư mục nằm trong `appBase` của Host:

| Artifact trong `appBase` | Context path |
|---|---|
| `orders.war` hoặc thư mục `orders/` | `/orders` |
| `catalog.war` hoặc thư mục `catalog/` | `/catalog` |
| `ROOT.war` hoặc thư mục `ROOT/` | `""` (ROOT) |

Tên `ROOT` là quy ước đặc biệt để triển khai ứng dụng tại gốc website. Ví dụ `https://shop.example.com/` sẽ được phục vụ bởi ROOT Context nếu Host đã triển khai ứng dụng đó.

Tomcat hỗ trợ biểu diễn context path có nhiều đoạn bằng ký hiệu `#` trong tên artifact hoặc context descriptor. Ví dụ, tên `reports#monthly.war` tương ứng context path `/reports/monthly`. Khi vận hành, cần giữ quy tắc đặt tên nhất quán để tránh nhầm lẫn giữa tên file và URL.

Không nên nhầm context path với servlet mapping. Với Context `/orders`, servlet có thể được ánh xạ tới `/api/*`, `/health` hoặc một pattern khác. Context path chọn ứng dụng; servlet mapping chọn servlet bên trong ứng dụng đó.

### 2.3. Ví dụ định tuyến một request

Giả sử Tomcat có Host `shop.example.com` với Context `/orders`. Ứng dụng khai báo servlet mapping `/api/*` cho `OrdersServlet`. Khi trình duyệt gửi:

```http
GET /orders/api/items/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Luồng chọn ứng dụng và servlet có thể hình dung như sau:

```mermaid
flowchart TD
    R[HTTP request<br/>Host: shop.example.com<br/>Path: /orders/api/items/42]
    R --> E[Engine]
    E --> H[Host: shop.example.com]
    H --> C[Context: /orders]
    C --> F[Filter chain của ứng dụng]
    F --> W[Wrapper: OrdersServlet<br/>Mapping /api/*]
    W --> S[OrdersServlet xử lý /api/items/42]
    S --> O[HTTP response]
```

Trong ứng dụng, `request.getContextPath()` trả về `/orders`, còn `request.getServletPath()` và `request.getPathInfo()` phản ánh phần URL được servlet mapping xử lý theo loại mapping và request cụ thể. Khi tạo link nội bộ, nên dùng context path thay vì hard-code dấu `/` ở gốc domain để ứng dụng vẫn chạy được khi được triển khai dưới context path khác.

## 3. Cấu trúc và cấu hình của một Context

Tomcat nhận cấu hình từ nhiều lớp. Cần phân biệt cấu hình của toàn server, cấu hình mặc định cho Context và cấu hình riêng cho ứng dụng.

### 3.1. `server.xml` và cấu hình Host

`server.xml` mô tả cấu trúc server, Service, Engine, Host, Connector và các cấu hình cấp container. Một Host có thể có `appBase` là thư mục chứa các ứng dụng web được triển khai tự động.

Ví dụ cấu hình Host rút gọn:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host
        name="shop.example.com"
        appBase="webapps"
        unpackWARs="true"
        autoDeploy="true">
    </Host>
</Engine>
```

- `name`: tên virtual host.
- `appBase`: thư mục ứng dụng của Host; đường dẫn tương đối được tính theo cấu hình base của Tomcat.
- `unpackWARs`: cho biết WAR có được giải nén thành thư mục khi triển khai hay không.
- `autoDeploy`: cho phép Host theo dõi và triển khai artifact thay đổi trong thời gian Tomcat đang chạy.

Các giá trị trên chỉ là ví dụ. Trong production, nên dùng quy trình phát hành có kiểm soát, tránh để việc thay WAR hoặc thư mục đang chạy tự kích hoạt một lần redeploy ngoài kế hoạch. `server.xml` là cấu hình cấp server; thay đổi file này thường cần khởi động lại Tomcat và có thể ảnh hưởng nhiều ứng dụng.

### 3.2. Context descriptor

Context descriptor là file XML chứa cấu hình riêng cho một Context của Tomcat. Các vị trí thường gặp gồm:

- `META-INF/context.xml` bên trong ứng dụng WAR hoặc thư mục ứng dụng.
- `$CATALINA_BASE/conf/[engine]/[host]/[context-name].xml`, ví dụ `conf/Catalina/shop.example.com/orders.xml`.
- `conf/context.xml` để cung cấp cấu hình mặc định chung cho các Context.
- `conf/[engine]/[host]/context.xml.default` để cung cấp cấu hình mặc định cho các Context thuộc một Host.

Ví dụ descriptor ngoài ứng dụng tại `conf/Catalina/shop.example.com/orders.xml`:

```xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
```

Khi descriptor nằm trong thư mục cấu hình của Host, tên file xác định context path: `orders.xml` tương ứng `/orders`; `ROOT.xml` tương ứng ROOT. Với cách triển khai này, không cần khai báo thuộc tính `path` trong phần tử `Context`; Tomcat suy ra path từ tên descriptor. Cách này cũng tránh việc path trong file XML không khớp tên file triển khai.

Nếu ứng dụng được đặt ngoài `appBase`, descriptor có thể chỉ rõ `docBase`:

```xml
<Context
    docBase="/srv/tomcat-apps/orders"
    reloadable="false">
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
```

`docBase` trỏ tới thư mục ứng dụng đã giải nén hoặc file WAR. Ví dụ trên dùng đường dẫn tuyệt đối ngoài `appBase`. Cần tránh triển khai cùng một ứng dụng hai lần bằng cả artifact trong `appBase` và descriptor trỏ tới cùng artifact, vì có thể gây xung đột hoặc hành vi deploy không mong muốn.

Trong triển khai tự động, Tomcat có thể đọc Context descriptor được đóng gói trong `META-INF/context.xml` theo chính sách `deployXML` của Host. Khi cần tách cấu hình môi trường khỏi artifact, descriptor ngoài dưới `conf/[engine]/[host]/` thường thuận tiện hơn. Hãy kiểm tra chính sách triển khai của môi trường để biết descriptor đóng gói có được chấp nhận hoặc sao chép hay không.

Không nên đặt mật khẩu database, token hoặc private key trực tiếp trong WAR hay đưa vào Git. Cấp secret qua cơ chế quản lý bí mật của môi trường và giới hạn quyền đọc file cấu hình.

### 3.3. `web.xml` không phải Context descriptor

Hai file XML có tên và mục đích khác nhau:

| File | Thuộc về | Cấu hình điển hình |
|---|---|---|
| `WEB-INF/web.xml` | Ứng dụng web theo Servlet specification | Servlet, servlet mapping, filter, listener, context-param, session-config và security constraint |
| `META-INF/context.xml` hoặc descriptor dưới `conf/...` | Tomcat Context | Cấu hình container như tài nguyên JNDI, watched resources và các thuộc tính Context |

Ví dụ `web.xml` khai báo một tham số chung cho ứng dụng và servlet:

```xml
<!-- Ví dụ cho Tomcat 10.1+ / Jakarta Servlet 6.0 -->
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <context-param>
        <param-name>application.environment</param-name>
        <param-value>production</param-value>
    </context-param>

    <servlet>
        <servlet-name>orders</servlet-name>
        <servlet-class>com.example.orders.OrdersServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>orders</servlet-name>
        <url-pattern>/api/*</url-pattern>
    </servlet-mapping>
</web-app>
```

Ví dụ XML trên dùng Jakarta Servlet 6.0, phù hợp Tomcat 10.1+. Với Tomcat 10.0, cần dùng descriptor Servlet 5.0; với Tomcat 9, dùng Servlet 4.0 và namespace `javax`. Ứng dụng dùng Tomcat 9 thường biên dịch theo `javax.servlet`; Tomcat 10 trở lên sử dụng `jakarta.servlet`, vì vậy không thể tùy ý thay đổi namespace mà không cập nhật dependency và mã nguồn.

### 3.4. Cấu hình mặc định và cấu hình riêng

Tomcat có thể áp dụng cấu hình Context mặc định cho nhiều ứng dụng, sau đó bổ sung cấu hình riêng cho một Context. Cách tổ chức này giúp quản trị viên đặt chính sách chung, trong khi từng ứng dụng chỉ khai báo phần cần khác biệt.

Ví dụ:

- Cấu hình mặc định có thể khai báo tài nguyên được theo dõi hoặc chính sách session chung.
- Context `/orders` có thể tham chiếu DataSource JNDI riêng cho hệ thống đơn hàng.
- Context `/catalog` có thể dùng một DataSource khác và tham số ứng dụng khác.

Khi có cấu hình trùng nhau, cần hiểu thứ tự áp dụng và thuộc tính ghi đè của loại cấu hình tương ứng. Không nên dựa vào suy đoán rằng file nằm gần ứng dụng hơn luôn thắng; hãy kiểm tra tài liệu đúng phiên bản Tomcat và log khởi động để biết giá trị cuối cùng.

## 4. ServletContext và phạm vi tài nguyên của ứng dụng

### 4.1. Dữ liệu dùng chung trong một ứng dụng

ServletContext đại diện môi trường runtime chung của một web application. API này cho phép:

- Lấy context path bằng `getContextPath()`.
- Đọc context initialization parameters bằng `getInitParameter()`.
- Lưu và lấy context attributes bằng `setAttribute()` và `getAttribute()`.
- Tìm tài nguyên nội bộ qua `getResource()` hoặc `getResourceAsStream()`.
- Tạo `RequestDispatcher` để forward hoặc include tài nguyên.
- Ghi log thông qua API của ServletContext.

Ví dụ listener tạo một đối tượng cấu hình dùng chung:

```java
// Jakarta Servlet API: Tomcat 10+
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public class ApplicationBootstrap implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        String environment = context.getInitParameter("application.environment");

        context.setAttribute("application.environment", environment);
        context.log("Orders application initialized for " + environment);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Orders application is stopping");
    }
}
```

Listener có thể được khai báo trong `web.xml` hoặc đăng ký bằng annotation nếu ứng dụng và cấu hình triển khai hỗ trợ. Trong ứng dụng thật, cần xử lý trường hợp thiếu tham số và quản lý vòng đời các đối tượng mà listener tạo ra.

Không nên dùng context attributes như một kho lưu trữ bền vững. Khi Context bị dừng hoặc redeploy, các đối tượng trong bộ nhớ của ứng dụng sẽ mất cùng với classloader tương ứng. Dữ liệu cần tồn tại qua lần restart phải được lưu ở database, message broker hoặc một hệ thống lưu trữ phù hợp.

### 4.2. Phân biệt phạm vi Context, Session và Request

Servlet API có các phạm vi dữ liệu khác nhau. Chọn sai phạm vi có thể gây rò rỉ dữ liệu giữa người dùng hoặc làm dữ liệu tồn tại lâu hơn dự kiến.

| Phạm vi | Đối tượng API | Thời gian tồn tại | Dùng cho |
|---|---|---|---|
| Ứng dụng | `ServletContext` | Từ lúc ứng dụng khởi tạo đến khi Context dừng | Cấu hình và đối tượng dùng chung cho các request của ứng dụng |
| Phiên người dùng | `HttpSession` | Theo chính sách timeout và invalidation | Trạng thái gắn với một phiên đăng nhập hoặc người dùng |
| Một request | `ServletRequest` / `HttpServletRequest` | Trong quá trình xử lý một request | Dữ liệu trung gian của request hiện tại |

Context attributes được chia sẻ giữa các request và session trong cùng ứng dụng. Vì vậy, không đặt dữ liệu riêng tư của một người dùng vào ServletContext. Nếu nhiều thread truy cập một context attribute mutable, ứng dụng phải tự bảo đảm thread safety.

Session của một Context cũng có phạm vi riêng theo ứng dụng. Cookie session thường được phát hành với path phù hợp context path, nhờ đó trình duyệt gửi cookie tới ứng dụng tương ứng. Nếu triển khai nhiều ứng dụng cùng domain, cần thiết kế cookie name, cookie path và chính sách xác thực để tránh va chạm hoặc chia sẻ session ngoài ý muốn.

### 4.3. Tài nguyên và JNDI theo Context

Ứng dụng thường cần DataSource, mail session hoặc tài nguyên do container quản lý. Tomcat có thể khai báo resource trong Context descriptor rồi cho ứng dụng tra cứu bằng JNDI. Tên resource thường nằm dưới `java:comp/env`, là namespace môi trường của ứng dụng.

Ví dụ mã Java tra cứu một DataSource đã được cấu hình:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext initialContext = new InitialContext();
DataSource dataSource = (DataSource) initialContext.lookup(
        "java:comp/env/jdbc/OrdersDB");
```

`javax.sql.DataSource` thuộc Java SE nên vẫn giữ namespace `javax.sql` kể cả khi ứng dụng chuyển sang Jakarta Servlet API. Tên JNDI cần khớp chính xác với resource được cấu hình và khai báo tham chiếu của ứng dụng. Chi tiết cấu hình pool, driver và credential phụ thuộc loại database và phiên bản Tomcat; nên đặt ở phần hướng dẫn JNDI/tài nguyên chuyên biệt.

Context có thể cung cấp namespace và resource riêng cho từng ứng dụng. Hai ứng dụng có thể cùng dùng tên tra cứu `java:comp/env/jdbc/OrdersDB` nhưng được ánh xạ tới hai cấu hình DataSource khác nhau.

## 5. Vòng đời của một Context

Context có vòng đời riêng, do Tomcat quản lý. Việc khởi động hoặc dừng một Context không nhất thiết làm dừng toàn bộ JVM hay các Context khác cùng Host.

### 5.1. Từ artifact tới Context đang chạy

Khi Tomcat khởi động hoặc phát hiện ứng dụng mới, Host triển khai artifact và tạo Context. Quá trình tổng quát gồm:

1. **Phát hiện artifact:** Host tìm WAR, thư mục ứng dụng hoặc Context descriptor trong các vị trí được cấu hình.
2. **Xác định danh tính:** Tomcat xác định Host, context path, docBase và cấu hình Context.
3. **Tạo Context:** container tạo đối tượng Context và nạp cấu hình liên quan.
4. **Tạo classloader ứng dụng:** các lớp và thư viện trong ứng dụng được cung cấp cho classloader của web application.
5. **Đọc cấu hình web:** Tomcat xử lý `web.xml`, annotation, web fragment và các cấu hình liên quan theo Servlet specification.
6. **Khởi tạo thành phần:** listener, filter, servlet được khởi tạo theo quy tắc và cấu hình của ứng dụng; servlet có `load-on-startup` có thể được khởi tạo khi ứng dụng khởi động.
7. **Đưa vào phục vụ:** khi Context khởi động thành công, request phù hợp có thể được định tuyến tới ứng dụng.

Trình tự nội bộ có nhiều bước phụ thuộc phiên bản và cấu hình. Điều quan trọng khi vận hành là phân biệt giai đoạn Tomcat đã phát hiện artifact với giai đoạn Context đã khởi động thành công. File WAR tồn tại trong `webapps` chưa đủ chứng minh ứng dụng sẵn sàng nhận request.

### 5.2. Khởi tạo và dừng ứng dụng

Trong quá trình khởi động, Tomcat khởi tạo các thành phần container và gọi lifecycle callback của ứng dụng. `ServletContextListener.contextInitialized()` cho phép ứng dụng chuẩn bị tài nguyên dùng chung; các filter và servlet được khởi tạo theo cấu hình. Nếu một thành phần bắt buộc khởi tạo thất bại, Context có thể không chuyển sang trạng thái hoạt động.

Khi dừng hoặc undeploy, Tomcat gọi các callback dừng ứng dụng, dừng filter/servlet và giải phóng tài nguyên container quản lý. Ứng dụng cũng phải tự dọn tài nguyên do chính nó tạo ra, ví dụ:

- Thread hoặc executor tự tạo.
- Timer, scheduler và tác vụ nền.
- JDBC driver được đăng ký thủ công.
- ThreadLocal giữ tham chiếu tới class của ứng dụng.
- Cache tĩnh, callback hoặc listener đăng ký vào một thành phần dùng chung.
- Kết nối và client tới hệ thống bên ngoài.

Nếu một thread do ứng dụng tạo vẫn chạy sau khi Context bị undeploy, thread đó có thể giữ tham chiếu tới classloader cũ và gây classloader leak. Vì vậy, cần dừng executor, hủy tác vụ, đóng pool và gỡ đăng ký listener trong lifecycle cleanup.

### 5.3. Redeploy và ảnh hưởng tới người dùng

Redeploy thường tạo lại Context hoặc classloader để nạp phiên bản ứng dụng mới. Điều này có thể làm mất các đối tượng trong bộ nhớ và làm session hiện tại bị vô hiệu, trừ khi hệ thống có cơ chế lưu trữ hoặc replication session phù hợp. Người dùng có thể phải đăng nhập lại hoặc gửi lại request.

Không nên coi việc thay file WAR khi Tomcat đang chạy là thao tác thay thế tức thời không rủi ro. Auto deployment có thể kích hoạt quá trình dừng và khởi động lại Context; request đang xử lý, session, kết nối pool và tác vụ nền đều cần được xem xét. Với hệ thống quan trọng, hãy dùng quy trình rollout có kiểm tra readiness, drain traffic và phương án rollback.

## 6. Ranh giới và mức độ cô lập giữa các Context

### 6.1. Mỗi ứng dụng có vùng quản lý riêng

Context tạo ranh giới quản lý ở mức servlet container:

- Servlet mapping, filter, listener và cấu hình web thuộc ứng dụng tương ứng.
- ServletContext attributes thuộc phạm vi ứng dụng.
- Session manager và cấu hình cookie/session gắn với ứng dụng.
- Web application classloader tải class và thư viện của ứng dụng.
- Tài nguyên JNDI có thể được khai báo riêng theo Context.
- Context có thể được khởi động, dừng hoặc redeploy độc lập khi Host và Engine vẫn hoạt động.

Điều này giúp nhiều ứng dụng cùng chạy trong một Tomcat mà vẫn có cấu hình và vòng đời riêng. Ví dụ, có thể cập nhật `/catalog` mà không cần redeploy `/orders`, miễn là thay đổi không ảnh hưởng thành phần dùng chung hoặc cấu hình cấp server.

### 6.2. Context không phải ranh giới bảo mật của hệ điều hành

Các Context trong cùng Tomcat thường dùng chung JVM, heap, CPU, tiến trình và một số thư viện cấp server. Lỗi nghiêm trọng như `OutOfMemoryError`, JVM crash, cấu hình Engine sai hoặc sự cố hệ điều hành có thể ảnh hưởng tất cả ứng dụng. Thư viện dùng chung và quyền truy cập file cũng có thể tạo đường ảnh hưởng chéo nếu cấu hình không chặt chẽ.

Vì vậy:

- Không coi Context là sandbox bảo mật để chạy mã không tin cậy.
- Hạn chế quyền truy cập file và secret theo tài khoản chạy Tomcat.
- Không chia sẻ mutable static state giữa các ứng dụng qua thư viện dùng chung.
- Theo dõi giới hạn heap, thread, connection pool và tài nguyên hệ thống ở cấp JVM cũng như từng ứng dụng.
- Nếu cần cô lập mạnh về lỗi, tài nguyên hoặc quyền hệ điều hành, cân nhắc chạy ứng dụng trong các JVM/process hoặc container riêng.

### 6.3. Classloader và thư viện

Mỗi web application có classloader riêng để nạp class trong `WEB-INF/classes` và JAR trong `WEB-INF/lib`. Nhờ đó, hai ứng dụng có thể dùng các phiên bản thư viện khác nhau mà không nhất thiết xung đột. Tuy nhiên, các lớp API của Java và Servlet do nền tảng/container cung cấp phải tuân theo quy tắc delegation và không được đóng gói tùy tiện vào `WEB-INF/lib`.

Một số thư viện có thể được đặt ở cấp Tomcat để chia sẻ qua common classloader. Cách làm này giảm trùng lặp nhưng khiến việc nâng cấp thư viện có thể ảnh hưởng nhiều Context. Chỉ nên đưa thư viện lên cấp dùng chung khi hiểu rõ phụ thuộc phiên bản và vòng đời classloader. Cơ chế delegation chi tiết, thứ tự tìm class và xử lý xung đột thuộc chủ đề classloader riêng.

## 7. Triển khai một ứng dụng vào Context

### 7.1. Triển khai tự động trong `appBase`

Giả sử Host dùng `appBase="webapps"`. Có thể triển khai ứng dụng `orders` bằng cách đặt WAR vào thư mục này:

```text
$CATALINA_BASE/
└── webapps/
    ├── ROOT.war
    ├── orders.war
    └── catalog.war
```

Với cấu hình Host cho phép triển khai tương ứng, Tomcat có thể giải nén `orders.war` thành thư mục `orders/` và tạo Context `/orders`. Khi triển khai qua `appBase`, tên WAR/thư mục là căn cứ quan trọng để xác định context path.

Quy trình kiểm tra cơ bản:

1. Kiểm tra WAR có cấu trúc hợp lệ và tương thích Servlet API của phiên bản Tomcat.
2. Đặt artifact vào đúng `appBase` của đúng Host.
3. Theo dõi log khởi động/triển khai để phát hiện lỗi giải nén, cấu hình hoặc khởi tạo ứng dụng.
4. Gửi request tới đúng hostname và context path.
5. Kiểm tra health endpoint và access log để xác nhận Context thực sự phục vụ request.

Không nên đồng thời sửa file WAR đã triển khai hoặc ghi đè thư mục ứng dụng khi có request đang chạy. Dùng artifact bất biến và quy trình thay thế có kiểm soát để tránh trạng thái nửa cũ nửa mới.

### 7.2. Triển khai với Context descriptor ngoài

Khi muốn tách cấu hình Tomcat khỏi artifact, có thể đặt descriptor tại:

```text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── shop.example.com/
            └── orders.xml
```

File `orders.xml` có thể trỏ tới docBase ở vị trí triển khai riêng. Cách này phù hợp khi cần giữ cấu hình môi trường bên ngoài WAR, chẳng hạn đường dẫn dữ liệu hoặc resource do container quản lý. Hãy bảo đảm quyền truy cập của tài khoản Tomcat đối với descriptor và docBase.

Khi dùng descriptor ngoài, context path được xác định từ tên file theo quy ước Tomcat. Không tạo thêm một bản WAR cùng tên trong `appBase` nếu descriptor đã triển khai cùng ứng dụng theo một cách khác.

### 7.3. Deploy, undeploy và quản trị

Tomcat có thể được quản trị bằng công cụ phù hợp như Tomcat Manager, JMX hoặc pipeline triển khai tự động. Quyền quản trị cần được giới hạn chặt chẽ; không mở giao diện quản trị ra Internet nếu không có kiểm soát truy cập, mạng và xác thực thích hợp.

Một lần deploy thành công cần được đánh giá qua nhiều tín hiệu: artifact đúng phiên bản, Context ở trạng thái hoạt động, endpoint kiểm tra sức khỏe trả kết quả mong đợi, kết nối database/message broker hoạt động và log không có lỗi khởi tạo. Chỉ thấy file WAR trong `webapps` hoặc nhận được một trang mặc định của Tomcat chưa chứng minh đúng ứng dụng đã được triển khai.

## 8. Chẩn đoán sự cố liên quan đến Context

Khi request không tới đúng ứng dụng, hãy kiểm tra theo thứ tự từ ngoài vào trong.

### 8.1. Kiểm tra Host và Context path

- Hostname trong URL và header HTTP có trỏ tới đúng virtual host không?
- DNS có đưa client tới đúng IP/load balancer không?
- Context path có đúng với tên WAR, thư mục hoặc descriptor không?
- Ứng dụng có được triển khai dưới ROOT hay dưới một path riêng?
- Proxy có giữ đúng Host/`:authority` và path khi chuyển tiếp không?

Nếu TLS handshake thành công nhưng request nhận nội dung từ một ứng dụng khác, hãy kiểm tra cả SNI, HTTP Host và cấu hình virtual host. Chứng thư TLS đúng không đảm bảo request đã được định tuyến tới đúng Context.

### 8.2. Phân biệt lỗi Context và lỗi servlet mapping

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| 404 cho mọi URL dưới `/orders` | Context `/orders` có được deploy và start thành công không? Context path có đúng không? |
| Trang tĩnh chạy nhưng API trả 404 | Servlet mapping, filter mapping, framework route và path còn lại sau context path |
| Request vào nhầm ứng dụng | Host mặc định, Host header, context path và proxy rewrite |
| 500 ngay khi khởi động hoặc request đầu tiên | Log Context, listener, filter, servlet, dependency và cấu hình resource |
| Ứng dụng cũ vẫn xuất hiện sau khi thay WAR | Auto deployment, thời điểm redeploy, artifact trùng tên và log triển khai |
| Chỉ lỗi sau redeploy | Classloader leak, thread nền chưa dừng, resource chưa đóng hoặc session không còn hợp lệ |

Mã `404` tự nó chưa nói được lỗi nằm ở Context hay servlet mapping. Hãy đối chiếu access log, log deploy và log ứng dụng để biết request đã tới đúng Context hay chưa.

### 8.3. Những log và thông tin cần thu thập

Khi điều tra, nên ghi nhận:

- Tên Host và context path của request.
- Tên artifact, thời điểm deploy và phiên bản ứng dụng.
- Trạng thái Context trong Tomcat Manager/JMX nếu được bật và bảo vệ phù hợp.
- Log Tomcat tại thời điểm deploy/start/stop.
- Access log gồm request path, status và thời gian xử lý.
- Stack trace và correlation ID trong log ứng dụng.
- Các thay đổi gần nhất ở Context descriptor, `web.xml`, resource JNDI và cấu hình proxy.

Tránh bật log quá chi tiết lâu dài hoặc ghi credential, cookie và token vào log. Khi cần tăng mức log để điều tra, giới hạn thời gian và khôi phục cấu hình sau khi thu thập đủ bằng chứng.

## 9. Thực hành: triển khai và xác minh Context `/orders`

Giả sử đã có ứng dụng `orders.war` tương thích với phiên bản Tomcat đang chạy và Host `shop.example.com` sử dụng `webapps` làm `appBase`.

**Bước 1 — Xác định nơi triển khai.** Kiểm tra cấu hình Host để biết `appBase`, `unpackWARs` và `autoDeploy`. Xác nhận đang thao tác trên đúng `CATALINA_BASE` và đúng instance Tomcat.

**Bước 2 — Kiểm tra artifact.** Kiểm tra WAR có `WEB-INF` hợp lệ, thư viện cần thiết và namespace Servlet phù hợp. Nếu ứng dụng dùng Jakarta Servlet API, không đóng gói bản `javax.servlet` cũ vào ứng dụng.

**Bước 3 — Triển khai artifact.** Đặt `orders.war` vào `webapps` theo quy trình phát hành. Tomcat xác định Context path `/orders` từ tên artifact nếu cấu hình Host cho phép auto deployment.

**Bước 4 — Kiểm tra log.** Xác nhận Tomcat phát hiện WAR, tạo Context và báo triển khai thành công. Nếu có exception trong listener hoặc khởi tạo resource, xử lý lỗi trước khi mở traffic.

**Bước 5 — Gửi request tới đúng Host và Context path.** Ví dụ:

```bash
curl -i -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders/health
```

Lệnh này chỉ phù hợp khi connector HTTP của Tomcat đang lắng nghe trên `127.0.0.1:8080`. Nếu kiểm tra qua HTTPS hoặc reverse proxy, dùng URL và header tương ứng với môi trường. Endpoint `/health` cần được ứng dụng triển khai; Tomcat không tự tạo endpoint này cho mọi ứng dụng.

**Bước 6 — Xác minh phạm vi.** Nếu có ứng dụng `/catalog`, kiểm tra `/catalog` vẫn hoạt động sau khi deploy hoặc redeploy `/orders`. Đồng thời kiểm tra session, resource JNDI và log của cả hai ứng dụng nếu chúng dùng chung thư viện hoặc dịch vụ cấp server.

**Bước 7 — Ghi nhận rollback.** Lưu lại artifact trước đó và cách khôi phục. Khi phiên bản mới không khởi động hoặc health check thất bại, đưa traffic khỏi instance lỗi, phục hồi artifact/cấu hình đã biết hoạt động và xác minh Context cũ được khởi động thành công.

## 10. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt sai tên WAR hoặc descriptor | Context path khác với URL mong đợi | Chuẩn hóa tên artifact và kiểm tra quy tắc context path |
| Nhầm ROOT với ứng dụng có path | Ứng dụng xuất hiện ở sai URL | Dùng `ROOT.war` cho context gốc hoặc tên phù hợp cho path riêng |
| Nhầm `web.xml` với `context.xml` | Khai báo đặt sai nơi hoặc Tomcat không áp dụng như mong muốn | Xác định cấu hình thuộc Servlet API hay Tomcat container |
| Đặt Context trong `server.xml` cho mọi ứng dụng | Cấu hình server khó bảo trì và redeploy kém linh hoạt | Ưu tiên descriptor riêng trong thư mục cấu hình Host hoặc cơ chế deploy được chuẩn hóa |
| Deploy cùng một docBase qua nhiều cơ chế | Xung đột hoặc redeploy không dự đoán được | Chỉ chọn một cách triển khai cho mỗi ứng dụng/Context |
| Để `reloadable="true"` trong production | Tomcat thường xuyên quét class/resource, có thể ảnh hưởng hiệu năng và gây reload ngoài ý muốn | Tắt reloadable trong production; dùng pipeline phát hành có kiểm soát |
| Không dọn thread và resource khi undeploy | Classloader cũ còn được giữ, rò rỉ bộ nhớ hoặc kết nối | Dừng executor, đóng pool và gỡ đăng ký trong lifecycle cleanup |
| Đóng gói sai Servlet API | `ClassNotFoundException`, `NoSuchMethodError` hoặc lỗi tương thích | Biên dịch theo đúng phiên bản Tomcat/Servlet API và để container cung cấp API chuẩn |
| Cho rằng Context cô lập hoàn toàn ứng dụng | Đánh giá sai phạm vi ảnh hưởng khi JVM gặp sự cố | Dùng process/container riêng khi cần cô lập mạnh |

## 11. Những điểm cần nhớ

- Context là đơn vị Tomcat quản lý cho một ứng dụng web trong một Host; nó gắn ứng dụng với context path và vòng đời riêng.
- `org.apache.catalina.Context` là abstraction nội bộ của Tomcat; `ServletContext` là API runtime mà ứng dụng sử dụng.
- Engine chọn Host, Host chọn Context, Context chọn Wrapper/servlet. Context path và servlet mapping là hai bước định tuyến khác nhau.
- Tên WAR/thư mục như `orders.war` thường xác định `/orders`; `ROOT.war` xác định ứng dụng ở context gốc.
- `WEB-INF/web.xml` khai báo thành phần ứng dụng; Context descriptor cấu hình hành vi của Tomcat đối với ứng dụng.
- Mỗi Context có thể được deploy, stop và redeploy độc lập, nhưng các ứng dụng vẫn chia sẻ JVM và tài nguyên cấp server.
- Khi điều tra sự cố, xác minh Host, context path, trạng thái deploy, servlet mapping và log theo đúng thứ tự.
