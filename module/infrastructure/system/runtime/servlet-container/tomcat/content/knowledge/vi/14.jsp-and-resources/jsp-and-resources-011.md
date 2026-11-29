# Quyền truy cập thư mục và tránh công khai tài nguyên nội bộ

Một ứng dụng chạy trên Apache Tomcat thường chứa nhiều loại tài nguyên: trang JSP, HTML, JavaScript, CSS, file cấu hình, thư viện JAR, class Java, dữ liệu tạm và file người dùng tải lên. Không phải tài nguyên nào được đóng gói trong WAR cũng phải truy cập được bằng URL. Ranh giới giữa **tài nguyên công khai**, **tài nguyên chỉ dùng phía server** và **dữ liệu lưu ngoài WAR** quyết định trực tiếp mức độ an toàn của ứng dụng.

Tomcat cung cấp các quy tắc bảo vệ mặc định cho `WEB-INF` và `META-INF`, một DefaultServlet phục vụ nội dung tĩnh, JSP engine và cơ chế gắn thêm WebResourceSet. Tuy nhiên, một file bí mật nằm ở thư mục public, một reverse proxy trỏ nhầm thư mục, hay một servlet tải file với đường dẫn do người dùng cung cấp có thể làm lộ thông tin dù cấu hình Tomcat mặc định vẫn hợp lệ.

Bài học này tập trung vào **quyền truy cập thư mục và ngăn công khai tài nguyên nội bộ** trong chương *JSP và tài nguyên* của module Tomcat: phân loại nội dung WAR, bố trí JSP/view an toàn, kiểm soát mapping và filesystem, xử lý tài nguyên do JAR đóng gói, giới hạn file upload/download và kiểm thử đường truy cập không mong muốn.

## 1. Hiểu đường đi từ URL đến tài nguyên

### 1.1. Document root của một web application

Mỗi ứng dụng web có một *context path* và một *document root* (thư mục gốc nội dung hoặc nội dung bên trong WAR). Ví dụ `orders.war` triển khai dưới context path `/orders`:

```text
orders.war
├── index.html
├── public/
│   ├── css/site.css
│   ├── js/app.js
│   └── images/logo.svg
├── checkout.jsp
├── WEB-INF/
│   ├── web.xml
│   ├── views/
│   │   ├── checkout.jsp
│   │   └── invoice.jsp
│   ├── classes/
│   │   ├── com/example/orders/CheckoutServlet.class
│   │   └── application.properties
│   └── lib/
│       ├── orders-core.jar
│       └── ui-components.jar
└── META-INF/
    ├── MANIFEST.MF
    └── context.xml
```

Những tài nguyên đặt tại gốc document root hoặc dưới `public/` có thể được ánh xạ tới URL như:

```text
GET /orders/index.html
GET /orders/public/css/site.css
GET /orders/public/images/logo.svg
GET /orders/checkout.jsp
```

Tùy servlet mapping, file tĩnh thường được DefaultServlet phục vụ; request tới `*.jsp` được Jasper/JSP servlet xử lý. Điều này không có nghĩa mọi file trong document root đều được phát ra: container bắt buộc bảo vệ những đường dẫn đặc biệt như `/WEB-INF` và `/META-INF`.

### 1.2. Bảng phân loại nội dung

| Vị trí hoặc loại nội dung | Truy cập HTTP trực tiếp? | Cách sử dụng đúng |
|---|---|---|
| `/public/css/site.css` | Có, nếu app cho phép | Asset tĩnh công khai |
| `/index.html` | Có, nếu không bị chặn | Landing page công khai |
| `/checkout.jsp` | Có thể gọi trực tiếp và chạy JSP | Chỉ dùng cho trang chủ đích công khai |
| `/WEB-INF/views/checkout.jsp` | Không được trả trực tiếp | Servlet/controller `forward()` tới JSP |
| `/WEB-INF/web.xml` | Không | Container đọc deployment descriptor |
| `/WEB-INF/classes/*.class` | Không | Classloader của ứng dụng |
| `/WEB-INF/classes/application.properties` | Không qua DefaultServlet chuẩn | Framework hoặc code phía server đọc |
| `/WEB-INF/lib/*.jar` | Không | Thư viện của ứng dụng |
| `/META-INF/context.xml` của WAR | Không | Metadata/cấu hình Context theo chính sách deploy |
| `JAR!/META-INF/resources/...` | **Có thể có!** | Asset tĩnh/JSP do JAR công khai theo Servlet spec |
| `$CATALINA_BASE/conf/server.xml` | Không nên thuộc document root | Cấu hình server bên ngoài ứng dụng |
| `$CATALINA_BASE/logs/`, `work/`, `temp/` | Không được map làm public | Log, JSP biên dịch, dữ liệu tạm |
| File upload của người dùng | Không mặc định | Kho dữ liệu riêng + endpoint có phân quyền |

Chú ý: **không thể quyết định file có công khai hay không chỉ dựa vào đuôi file**. Một file tên `private.json` dưới `/public/` có thể được phục vụ như asset bình thường; một file `report.jsp` dưới `/WEB-INF/views/` lại không được truy cập trực tiếp.

### 1.3. Các bước xử lý request liên quan tài nguyên

```mermaid
flowchart TD
    A[HTTP request tới /orders/...] --> B[Connector, Host, Context]
    B --> C{Đường dẫn được bảo vệ đặc biệt?}
    C -->|WEB-INF / META-INF trực tiếp| D[Không phục vụ nội dung cho client]
    C -->|Đường dẫn khác| E[Servlet mapping, filter, security constraint]
    E --> F{Mapping được chọn}
    F -->|JSP servlet| G[Biên dịch/chạy JSP]
    F -->|DefaultServlet| H[Phục vụ static resource nếu hợp lệ]
    F -->|Ứng dụng tự viết| I[Controller / download endpoint]
    I --> J{Đã xác thực và phân quyền?}
    J -->|Có| K[Truy xuất dữ liệu có kiểm soát]
    J -->|Không| L[Từ chối truy cập]
```

Đây là sơ đồ khái quát. Container còn áp dụng URL normalization, welcome-file handling, authentication, servlet filters và dispatcher type. Không nên chỉ dựa vào một sơ đồ để suy diễn trạng thái HTTP cụ thể cho mọi request.

## 2. `WEB-INF` và `META-INF`: ranh giới bắt buộc của Servlet container

### 2.1. Vì sao `WEB-INF` được bảo vệ?

Theo Jakarta Servlet specification, `WEB-INF` chứa các thành phần nội bộ của web application. Container không được phục vụ trực tiếp các file nằm trong thư mục này cho client. Ví dụ:

```text
GET /orders/WEB-INF/web.xml
GET /orders/WEB-INF/classes/application.properties
GET /orders/WEB-INF/lib/orders-core.jar
GET /orders/WEB-INF/views/checkout.jsp
```

Khi xử lý theo cơ chế chuẩn, các yêu cầu này không được trả nội dung file. Servlet specification quy định `404 Not Found` cho truy cập client tới `WEB-INF` trong trường hợp thông thường.

Lợi ích của cơ chế này:

- Browser không thể dùng URL trực tiếp để tải deployment descriptor.
- Client không tải được class/JAR chứa mã ứng dụng.
- JSP đặt dưới `WEB-INF/views` không thể bị gọi trực tiếp ngoài ý muốn.
- File cấu hình dành cho mã server không nằm trong cây tài nguyên public.

**Không coi `WEB-INF` là kho bí mật đủ an toàn cho production.** File trong WAR vẫn có thể bị đọc bởi tiến trình ứng dụng, người có quyền truy cập artifact, bản backup hoặc pipeline. Nếu cấu hình chứa password thật, việc lưu nó trong `WEB-INF/classes` chỉ giúp ngăn direct HTTP theo đường mặc định, không giải quyết quản lý secret.

### 2.2. `META-INF` ở gốc ứng dụng

`META-INF` ở gốc WAR thường chứa `MANIFEST.MF` và có thể chứa `context.xml`. Servlet specification cũng yêu cầu nội dung thư mục `META-INF` của WAR không được phục vụ trực tiếp cho web client.

Ví dụ, các URL sau không được trả về file metadata của WAR:

```text
GET /orders/META-INF/MANIFEST.MF
GET /orders/META-INF/context.xml
```

Tuy nhiên, `META-INF/context.xml` có thể được Tomcat xử lý khi deploy theo cấu hình Host/Context. Không đóng gói secret production trong file này chỉ vì client không thể tải trực tiếp nó.

### 2.3. Ngoại lệ cần nhớ: `META-INF/resources` trong JAR

Đây là chi tiết quan trọng của Servlet 3.0+ và Tomcat hiện đại.

Nếu JAR được đặt trong `WEB-INF/lib` và có nội dung dưới đường dẫn:

```text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        ├── widget.css
        ├── js/widget.js
        └── checkout-info.html
```

thì các tài nguyên dưới `META-INF/resources` của JAR được tích hợp vào web resource namespace. Chúng có thể được phục vụ tại:

```text
GET /orders/widget.css
GET /orders/js/widget.js
GET /orders/checkout-info.html
```

JAR vẫn nằm dưới `WEB-INF/lib`, nhưng **nội dung `META-INF/resources` của JAR được thiết kế để có thể công khai**. Đây không phải lỗ hổng của Tomcat; đây là tính năng của Servlet specification, thường phục vụ thư viện UI và web components.

Do đó cần kiểm tra cả dependency JAR, không chỉ file nhìn thấy ở gốc WAR. Một file `debug.html`, `source.map`, `config.json` hoặc dữ liệu thử nghiệm nằm nhầm trong `META-INF/resources` của JAR có thể trở thành public asset.

Nếu cùng một đường dẫn có file ở gốc web application và ở `META-INF/resources` của một JAR, Servlet specification ưu tiên file ở gốc ứng dụng. Đừng dựa vào việc “có file cùng tên che file trong JAR” để bảo vệ dữ liệu nhạy cảm; hãy loại dữ liệu đó khỏi nội dung public.

### 2.4. Code phía server vẫn có thể đọc tài nguyên bảo vệ

Việc chặn *direct HTTP* không ngăn mã ứng dụng sử dụng các API của `ServletContext`:

```java
try (InputStream stream = getServletContext()
        .getResourceAsStream("/WEB-INF/templates/invoice.txt")) {
    if (stream == null) {
        throw new FileNotFoundException("Internal template missing");
    }
    // Đọc template nội bộ ở phía server.
}
```

Ngoài ra, `getResource()`, `getResourcePaths()` và `RequestDispatcher` cung cấp những cách truy cập tài nguyên phía server. Vì thế, chính ứng dụng cũng có thể vô tình làm lộ dữ liệu nếu xây dựng endpoint nhận đường dẫn tùy ý rồi trả nội dung từ `getResourceAsStream()` cho client.

Ví dụ **không an toàn**:

```java
// Không làm như sau: user điều khiển đường dẫn file đọc.
String path = request.getParameter("path");
try (InputStream input = getServletContext().getResourceAsStream(path)) {
    // Copy input thẳng vào HTTP response.
}
```

Đoạn code này có thể tạo một đường vòng qua cơ chế `WEB-INF`: container chặn client đọc trực tiếp, nhưng servlet tự đọc rồi công khai file. Chỉ cho truy cập theo danh sách tài nguyên được phép và kiểm tra quyền nghiệp vụ.

## 3. Tổ chức JSP: public page và internal view

### 3.1. JSP đặt ở document root có thể được request trực tiếp

Ví dụ:

```text
orders.war
└── checkout.jsp
```

thường cho phép client gọi:

```text
GET /orders/checkout.jsp
```

Jasper sẽ xử lý JSP phía server và trả HTML. Điều này phù hợp với trang công khai chủ đích, nhưng không lý tưởng với view chỉ được phép hiển thị sau khi Controller xác thực và chuẩn bị model.

Nếu JSP phụ thuộc một attribute do Controller tạo, người dùng có thể truy cập trực tiếp JSP và nhận lỗi, nội dung thiếu hoặc bỏ qua bước kiểm tra quyền mà Controller đáng lẽ thực hiện.

### 3.2. Đặt JSP nội bộ dưới `WEB-INF/views`

Cấu trúc được khuyến nghị cho ứng dụng MVC:

```text
orders.war
├── public/
│   ├── css/site.css
│   └── js/app.js
├── WEB-INF/
│   ├── web.xml
│   └── views/
│       ├── orders.jsp
│       ├── order-detail.jsp
│       └── admin-dashboard.jsp
```

Controller xử lý request, kiểm tra quyền, nạp dữ liệu và dùng `RequestDispatcher.forward()` tới JSP nội bộ:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        // Thực hiện xác thực và phân quyền trước khi render.
        if (request.getUserPrincipal() == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Dữ liệu mẫu, ứng dụng thực tế lấy từ service.
        request.setAttribute("pageTitle", "Danh sách đơn hàng");

        request.getRequestDispatcher("/WEB-INF/views/orders.jsp")
                .forward(request, response);
    }
}
```

Mã minh họa sử dụng Jakarta Servlet API cho Tomcat 10+, không áp dụng nguyên import này cho Tomcat 9 sử dụng `javax.servlet`. Trong ứng dụng thực tế, `getUserPrincipal() != null` mới chỉ xác nhận đã có principal; phải kiểm tra quyền sở hữu đơn hàng hoặc role được phép trước khi truy cập dữ liệu.

### 3.3. URL bên ngoài không được forward tới JSP bằng tên file tùy ý

Controller nên chọn view từ danh sách hoặc routing được định nghĩa trong code, ví dụ:

```java
Map<String, String> allowedViews = Map.of(
    "list", "/WEB-INF/views/orders.jsp",
    "detail", "/WEB-INF/views/order-detail.jsp"
);

String view = allowedViews.get(request.getParameter("page"));
if (view == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
request.getRequestDispatcher(view).forward(request, response);
```

Đây là ví dụ về allowlist đường dẫn view, không phải cơ chế phân quyền đầy đủ. Mỗi route vẫn phải kiểm tra người dùng có quyền xem nội dung đó không.

Không làm:

```java
// Nguy hiểm: input của user quyết định tài nguyên nội bộ.
String view = request.getParameter("view");
request.getRequestDispatcher("/WEB-INF/views/" + view)
       .forward(request, response);
```

Ngoài lỗi truy cập ngoài ý muốn, việc chuyển hướng tới view tùy ý có thể tiết lộ trang quản trị hoặc bypass phần logic nghiệp vụ trước render.

### 3.4. Forward khác với redirect

| Thao tác | HTTP client thấy gì? | Ý nghĩa bảo vệ |
|---|---|---|
| `forward("/WEB-INF/views/orders.jsp")` | Trình duyệt vẫn thấy URL controller | Server render JSP nội bộ mà không cho client gọi trực tiếp |
| `sendRedirect("/orders/WEB-INF/views/orders.jsp")` | Browser gửi request mới tới đường dẫn JSP | Direct request bị chặn; không phải cách render view nội bộ |
| Trả `/checkout.jsp` public | Browser gọi JSP trực tiếp | Cần thiết kế bảo vệ nếu JSP không nên public |
| `include()` JSP nội bộ | Server ghép kết quả vào response | View được dùng phía server; vẫn cần kiểm tra model và quyền |

Việc đặt JSP trong `WEB-INF` bảo vệ *đường truy cập file*. Nó không tự quyết định ai có quyền xem kết quả do controller render. Xác thực và phân quyền phải được áp dụng trong filter, servlet, framework hoặc security constraint phù hợp.

### 3.5. Đừng nhầm bảo vệ JSP với chống XSS

JSP được render phía server, nhưng dữ liệu người dùng vẫn có thể gây XSS nếu không HTML-escape. Cú pháp EL `${value}` không mặc nhiên escape HTML.

Với Jakarta Tags (JSTL) đã được bổ sung dependency phù hợp:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<h1><c:out value="${pageTitle}" /></h1>
```

`<c:out>` giúp escape XML/HTML theo cấu hình mặc định của tag. Tomcat/Jasper **không mặc nhiên cung cấp đầy đủ JSTL/Jakarta Tags implementation** cho mọi WAR; ứng dụng cần khai báo dependency phù hợp với phiên bản JSP/Tags của mình. Ngoài escaping, cần CSP và kiểm soát JavaScript/template injection theo ngữ cảnh.

## 4. DefaultServlet và những cấu hình dễ gây lộ tài nguyên

### 4.1. DefaultServlet làm gì?

Tomcat DefaultServlet xử lý static resource, welcome-file có liên quan và directory listing nếu được bật. Nó thường được khai báo mặc định ở `$CATALINA_BASE/conf/web.xml` và mapping `/`.

Đừng nhầm DefaultServlet với JSP servlet: file JSP có mapping riêng, thường là `*.jsp` và `*.jspx`. Một static file như CSS hoặc HTML không được JSP engine xử lý chỉ vì nó nằm trong WAR.

### 4.2. Các tham số quan trọng

| Tham số DefaultServlet | Mặc định tài liệu Tomcat 11 | Ý nghĩa bảo mật |
|---|---|---|
| `listings` | `false` | Không tạo directory listing khi không có welcome file |
| `readonly` | `true` | Không cho DefaultServlet thay/xóa file bằng các HTTP method ghi như PUT/DELETE |
| `debug` | `0` | Không bật debug không cần thiết |
| `precompressed` | `false` | Có thể phục vụ bản `.br`/`.gz` nếu bật và browser hỗ trợ |
| `showServerInfo` | `true` khi có directory listing | Có thể thêm thông tin server vào trang listing nếu tính năng được bật |

Các giá trị là mặc định của DefaultServlet được tài liệu Tomcat 11 mô tả; cấu hình thực tế trong `conf/web.xml` hoặc `WEB-INF/web.xml` của ứng dụng có thể khác.

### 4.3. Giữ `listings=false` không có nghĩa mọi file được bảo vệ

Nếu thư mục `/public/reports/` chứa:

```text
public/reports/
├── daily.csv
├── customers.xlsx
└── backup.zip
```

thì `listings=false` chỉ ngăn trang danh sách thư mục. Nếu client **biết tên file**, request trực tiếp như `/orders/public/reports/customers.xlsx` vẫn có thể được xử lý như một static resource, trừ khi có cơ chế chặn riêng.

Vì vậy:

- Không đặt tài liệu nội bộ vào cây public.
- Không lấy “URL khó đoán” làm cơ chế phân quyền.
- Không dùng `robots.txt` để bảo vệ tài liệu; nó chỉ là hướng dẫn cho crawler.
- Nếu tài liệu cần giới hạn người dùng, dùng endpoint tải file có xác thực và phân quyền, hoặc hệ thống lưu trữ hỗ trợ signed URL với phạm vi/thời hạn phù hợp.

### 4.4. Giữ `readonly=true`

`readonly=true` bảo vệ tài nguyên **thông qua DefaultServlet** khỏi thao tác ghi/xóa bằng các method tương ứng. Nó không ngăn một Servlet khác của ứng dụng triển khai endpoint upload hoặc ghi file.

Không đổi `readonly=false` trên production nếu không có yêu cầu rõ ràng, xác thực mạnh, phân quyền, kiểm soát thư mục đích và giới hạn loại file. Với WebDAV hoặc endpoint file management, cần rà soát riêng các HTTP method ghi dữ liệu.

### 4.5. Cẩn trọng với file nén sẵn

Khi bật `precompressed`, Tomcat có thể phục vụ `app.js.br` hoặc `app.js.gz` cho client hỗ trợ encoding. Tài liệu Tomcat lưu ý các file nén đó cũng có thể được truy cập trực tiếp bằng URL.

Nếu đặt security constraint cho file gốc mà không bảo vệ bản nén cùng tên, có thể vô tình công khai cùng nội dung qua biến thể nén. Vì vậy, tốt nhất là không đặt tài nguyên nhạy cảm dưới đường dẫn được DefaultServlet phục vụ; nếu có quy tắc chặn path/file thì kiểm thử cả các biến thể nén và tên mở rộng.

### 4.6. Ví dụ không bật directory listing cho một ứng dụng

Nếu cần cấu hình DefaultServlet riêng, Tomcat cho phép khai báo trong `/WEB-INF/web.xml` hoặc descriptor đặc thù `/WEB-INF/tomcat-web.xml`. Ví dụ:

```xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
```

Đây là đoạn minh họa để đưa vào bên trong một deployment descriptor hợp lệ; nó không phải file `web.xml` hoàn chỉnh. Thông thường không cần lặp lại cấu hình này nếu mặc định của Tomcat đã phù hợp. Khi override, phải kiểm tra mappings khác và behavior của ứng dụng.

## 5. Security constraint, Filter và phân quyền đường dẫn

### 5.1. Khóa một URL namespace bằng `web.xml`

Khi có endpoint nội bộ chỉ cho quản trị viên, có thể dùng security constraint ở cấp Servlet container. Ví dụ, với một descriptor Jakarta Servlet hợp lệ:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin endpoints</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-role>
    <role-name>admin</role-name>
</security-role>
```

Mẫu này yêu cầu role `admin` cho URL `/admin/*` và yêu cầu kênh bảo mật theo cấu hình container. Cần có phương thức xác thực, Realm hoặc framework tích hợp phù hợp; chỉ khai báo role mà không có cơ chế xác thực không tạo được một hệ thống quyền hoàn chỉnh.

Không giới hạn chỉ `GET` nếu các method khác cũng được phép truy cập hoặc sửa dữ liệu. Trong ví dụ, không khai báo `<http-method>` nên ràng buộc được áp dụng cho tất cả method của URL pattern đó.

### 5.2. Từ chối hoàn toàn một namespace không cần public

Ví dụ cấu hình deny-all cho request client tới `/internal/*`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Never public</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint/>
</security-constraint>
```

Một `<auth-constraint/>` không có role thể hiện không principal nào được cấp quyền cho resource đó theo Servlet security model.

Đây chỉ là lớp bảo vệ bổ sung cho URL namespace. Nếu là JSP/view cần render qua Controller, hãy đặt nó dưới `WEB-INF`. Không giữ file secret ngay trong public namespace rồi hy vọng một security constraint không bị sửa sai ở bản deploy sau.

### 5.3. Filter bảo mật phải xét dispatcher type

Servlet Filter có thể được ánh xạ theo URL và `dispatcherTypes`, chẳng hạn `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, `ASYNC`.

Một filter chỉ chạy cho `REQUEST` không đương nhiên chạy lại khi servlet gọi `forward()` sang JSP. Nếu business authorization chỉ diễn ra trong filter đó, cần xác nhận logic được thực thi trước khi render, hoặc ánh xạ dispatcher type khi thực sự cần.

Không giả định rằng việc forward tới tài nguyên bảo vệ bằng URL constraint sẽ tự áp dụng đầy đủ ràng buộc của một direct client request. Controller phải tự bảo đảm quyền trước khi chọn JSP và dữ liệu trả về.

### 5.4. Đường dẫn private không thay thế quyền theo bản ghi dữ liệu

Ví dụ, `/orders/download?id=123` có thể được bảo vệ bằng đăng nhập nhưng vẫn không an toàn nếu mọi người dùng đã đăng nhập đều tải được đơn hàng 123.

Bên cạnh authentication, cần kiểm tra **object-level authorization**: người dùng có quyền truy cập đúng bản ghi/file đang yêu cầu không?

Các tình huống cần kiểm tra:

- Người dùng A có tải được file của người dùng B chỉ bằng đổi ID không?
- Người dùng role `staff` có vào endpoint `admin` qua method khác không?
- Client có gọi được URL của file upload chưa được kiểm duyệt không?
- Có thể lấy file bằng các path alias hoặc URL rewriting khác không?

### 5.5. Không nhầm CORS với access control

CORS chỉ điều khiển cách browser cho phép JavaScript ở origin khác đọc response; nó không ngăn request từ `curl`, backend service hoặc client tự viết. Endpoint nội bộ vẫn phải có authentication, authorization và network policy tương ứng.

Tương tự, giấu menu admin trong giao diện không khiến URL admin được bảo vệ.

## 6. WebResourceSet, resource mount và symbolic link

### 6.1. Tomcat có thể phục vụ tài nguyên bên ngoài WAR

Tomcat có cơ chế `Resources` cho Context; `StandardRoot` có thể tích hợp `PreResources`, `JarResources` và `PostResources` từ thư mục, JAR hoặc WAR. Cơ chế này hữu ích để phục vụ asset được quản lý riêng, nhưng làm rộng vùng có thể được nhìn thấy từ web application.

Ví dụ một mount chỉ dành cho asset public:

```xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot">
        <PreResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders-public-assets"
            webAppMount="/assets"
            internalPath="/" />
    </Resources>
</Context>
```

Khi được cấu hình đúng, tài nguyên trong thư mục `/srv/orders-public-assets` có thể xuất hiện dưới URL `/orders/assets/...`.

**Đây là đường công khai.** Không đặt private key, backup, database export hoặc file cấu hình trong `base` của một resource mount public. Mount một thư mục cha quá rộng có thể đưa các file không chủ ý vào web resource tree.

### 6.2. `allowLinking` là cài đặt nhạy cảm

Với Tomcat StandardRoot, `allowLinking` quyết định việc cho phép liên kết tới file/thư mục ngoài cấu trúc tài nguyên thông thường. Mặc định là `false`. Bật tính năng này có thể mở ra nguy cơ truy cập file ngoài web root qua symlink.

Tài liệu bảo mật Tomcat nhấn mạnh rằng trên filesystem **không phân biệt chữ hoa/chữ thường**, như nhiều cấu hình Windows, việc đổi `allowLinking` khỏi mặc định `false` có thể vô hiệu một số biện pháp bảo vệ, bao gồm khả năng truy cập trực tiếp `WEB-INF`.

Vì vậy:

- Giữ `allowLinking=false` trừ khi có yêu cầu đã được đánh giá.
- Không tạo symlink từ public asset path tới thư mục chứa secret.
- Không mount `$CATALINA_BASE` hoặc thư mục dự án làm public resource root.
- Kiểm tra đường dẫn thực tế sau canonicalization khi ứng dụng tự đọc file.
- Rà soát cả symlink, junction và Windows reparse point nếu triển khai trên Windows.

### 6.3. `docBase` phải trỏ vào đúng nội dung web application

`docBase` là document base của Context. Nếu vô tình trỏ tới thư mục quá rộng, như thư mục gốc dự án có chứa `.git`, `.env`, backup hoặc tài liệu nội bộ, các file ngoài `WEB-INF` có thể trở thành tài nguyên mà container/DefaultServlet xử lý.

Ví dụ **sai về thiết kế**:

```text
/srv/projects/orders/
├── .git/
├── .env
├── backup/
├── docs-internal/
└── web-content/
```

Không đặt `docBase="/srv/projects/orders"` nếu chỉ `web-content/` mới là nội dung được phép công khai. An toàn hơn là build WAR từ một bộ file đã được kiểm soát, hoặc cấu hình `docBase` chính xác vào thư mục deploy mà pipeline tạo riêng.

Tài liệu Context Reference của Tomcat cũng có quy tắc về `docBase` nằm trong/ngoài Host `appBase` để tránh double deployment. Khi cấu hình Context descriptor bên ngoài, cần tuân thủ quy tắc phiên bản đang dùng.

## 7. Quyền hệ điều hành và nguyên tắc tối thiểu

### 7.1. HTTP access và filesystem access là hai lớp khác nhau

Một client web không được phép đọc `WEB-INF/web.xml` qua URL trực tiếp, nhưng tiến trình Tomcat vẫn cần quyền đọc file đó để cấu hình ứng dụng. Vì vậy:

- **Servlet container** quyết định tài nguyên nào có thể phục vụ qua HTTP.
- **Filesystem ACL/permission** quyết định tiến trình hoặc người dùng hệ điều hành nào có thể đọc/ghi file.
- **Application authorization** quyết định ai được truy cập dữ liệu nghiệp vụ sau khi servlet xử lý.

Ba lớp này bổ sung nhau chứ không thay thế nhau.

### 7.2. Ma trận quyền khuyến nghị

| Vị trí | Tomcat runtime account | Deployment/config account | Lưu ý |
|---|---|---|---|
| Tomcat binaries ở `CATALINA_HOME` | Đọc/chạy | Ghi khi nâng cấp | Tránh để ứng dụng sửa binary |
| WAR và thư mục deploy | Đọc | Ghi khi release | Hạn chế hot edit |
| `conf/server.xml`, Context XML | Đọc | Ghi theo quy trình | Không đưa vào web root |
| Secret mount | Chỉ đọc đúng secret cần thiết | Quản lý qua secret platform | Giới hạn ACL, rotation |
| `logs` | Ghi/thu thập theo chính sách | Quyền theo job vận hành | Có thể chứa dữ liệu nhạy cảm |
| `temp`, `work` | Ghi | Hạn chế | JSP compiled code và file tạm |
| Upload/private data volume | Đọc/ghi trong phạm vi ứng dụng | Theo data policy | Không map public trực tiếp |
| Kho backup | Thường không cần | Backup service chuyên dụng | Mã hóa và hạn chế quyền |

Tomcat nên chạy dưới một service account riêng, không chạy bằng `root` trên Unix. Tài khoản runtime không nên có quyền sửa `server.xml` hoặc ghi WAR mới nếu mô hình triển khai cho phép tách quyền deploy.

Ví dụ tạo thư mục dữ liệu riêng trên Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 /var/lib/orders/private
```

Lệnh minh họa giả định tài khoản `tomcat` đã tồn tại. Quyền chi tiết còn tùy nhóm vận hành và mô hình deploy; không dùng `chmod 777` để xử lý sự cố permission.

### 7.3. Hạn chế quyền trong cùng JVM

Filesystem ACL không phải sandbox giữa hai WAR khi cùng chạy dưới một tiến trình Tomcat và một OS user. Một WAR không đáng tin có thể có quyền đọc những file mà tiến trình Java được phép đọc.

Do đó, Tomcat giả định web application là đáng tin cậy. Với ứng dụng từ nhiều bên hoặc có mức tin cậy khác nhau, cân nhắc tách Tomcat process/container/VM, service identity và secret store thay vì dựa hoàn toàn vào việc mỗi WAR có `WEB-INF` riêng.

Tomcat 11 đã loại bỏ hỗ trợ chạy dưới Java SecurityManager; không nên giới thiệu SecurityManager của Tomcat 9 như một lớp cô lập còn được hỗ trợ trên Tomcat 11.

### 7.4. Bảo vệ `work`, `temp` và log

Jasper có thể biên dịch JSP thành class Java trong thư mục `work`. File upload tạm và hoạt động của thư viện có thể sử dụng `java.io.tmpdir`, thông thường gắn với `$CATALINA_BASE/temp` khi khởi động bằng script Tomcat.

Không chia sẻ các thư mục này thành static location trong reverse proxy. Cần backup/retention/quyền phù hợp vì dump và log có thể chứa request parameter, stack trace hoặc dữ liệu do ứng dụng ghi ra.

## 8. Reverse proxy/CDN có thể phá vỡ bảo vệ mặc định

### 8.1. Khi proxy tự phục vụ file, Tomcat không còn kiểm soát request đó

Giả sử browser truy cập:

```text
https://example.test/orders/WEB-INF/web.xml
```

Nếu request đi tới Tomcat qua Connector và ứng dụng chuẩn, Servlet container sẽ không phục vụ trực tiếp file này. Nhưng nếu Nginx/Apache HTTP Server được cấu hình `alias` hoặc `DocumentRoot` trỏ trực tiếp vào thư mục WAR đã giải nén, proxy có thể tự đọc và trả file **mà không đi qua bảo vệ `WEB-INF` của Tomcat**.

Đây là lỗi kiến trúc: Tomcat không thể thực thi Servlet security rules cho file do máy chủ khác phục vụ trực tiếp.

### 8.2. Ví dụ mapping static asset đúng phạm vi

Một cách làm dễ kiểm soát là để proxy chỉ phục vụ thư mục đã được kiểm duyệt dành riêng cho asset công khai:

```nginx
location /orders/assets/ {
    alias /srv/orders-public-assets/;
    autoindex off;
}
```

Thư mục `/srv/orders-public-assets/` không được chứa secret hoặc dữ liệu người dùng cần kiểm soát. `autoindex off` chỉ tắt listing, không bảo vệ file có tên được biết trước.

Không cấu hình `alias` trỏ tới:

```text
$CATALINA_BASE/
$CATALINA_BASE/conf/
$CATALINA_BASE/work/
$CATALINA_BASE/logs/
$CATALINA_BASE/webapps/orders/
```

để phục vụ static asset cho mọi client. Nếu cần một phần CSS/JS từ ứng dụng, hãy publish một artifact asset riêng hoặc để request đi qua Tomcat DefaultServlet đã được bảo vệ đúng cách.

### 8.3. URI normalization ở proxy và Tomcat

Hai tầng có thể diễn giải đường dẫn khác nhau, đặc biệt với:

- `..` hoặc encoded dot segment.
- Encoded slash `%2F` hoặc backslash `%5C`.
- Path parameter, ví dụ `;name=value`.
- Nhiều dấu slash liên tiếp.
- Khác biệt chữ hoa/chữ thường trên filesystem.

Nếu proxy kiểm tra quyền ở một URL dạng thô còn Tomcat normalize về đường dẫn khác, rule tại proxy có thể không khớp đúng tài nguyên cuối cùng.

Tài liệu bảo mật Tomcat khuyến nghị defense in depth: **cấu hình Tomcat an toàn ngay cả khi đã có reverse proxy**. Không thay các thiết lập như `encodedSolidusHandling`, `allowBackslash` hoặc URI normalization chỉ để “cho request lạ chạy được” mà chưa đánh giá hậu quả bảo mật.

### 8.4. CDN/cache cũng cần kiểm soát

Không cache nhầm tài liệu riêng tư như invoice, báo cáo, download có phân quyền hoặc response chứa token. Với nội dung nhạy cảm, sử dụng `Cache-Control` phù hợp và xác định rõ cache key/cookie/authentication behavior của CDN.

Static asset công khai có thể dùng cache dài theo fingerprint, nhưng không nên đặt tài nguyên riêng tư trên cùng prefix chỉ vì tiện triển khai.

## 9. Upload không được lưu trong cây public

### 9.1. Nguyên tắc lưu upload

File do người dùng gửi lên không được xem là an toàn chỉ vì tên đuôi là `.jpg`, `.pdf` hoặc `.txt`. Kẻ tấn công có thể tải lên HTML/JavaScript, tài liệu chứa active content hoặc một file giả dạng loại khác.

Một thiết kế an toàn nên:

1. Lưu upload vào thư mục hoặc object storage **ngoài document root và ngoài WAR**.
2. Sinh tên lưu trữ trên server, không dùng raw filename làm đường dẫn.
3. Giới hạn dung lượng, số phần upload, extension và loại nội dung.
4. Kiểm tra chữ ký file/loại nội dung nếu phù hợp; `Content-Type` từ client không đáng tin.
5. Quét mã độc khi bài toán và rủi ro yêu cầu.
6. Ghi metadata về chủ sở hữu, trạng thái kiểm duyệt và quyền truy cập.
7. Chỉ cho tải về bằng endpoint có xác thực/ủy quyền hoặc signed URL có giới hạn.
8. Chặn thực thi script nếu hệ thống lưu trữ có thể bị truy cập qua web.

Không đặt file upload vào `webapps/orders/public/uploads`. Khi Tomcat redeploy, file có thể bị xóa; đồng thời những file chưa kiểm duyệt có thể được tải trực tiếp.

### 9.2. Không tin tên file từ client

Ví dụ tên file:

```text
../../config.xml
..\..\secret.txt
webshell.jsp
invoice.html
report.pdf.exe
```

không nên được ghép trực tiếp vào đường dẫn lưu trữ. Cần lấy phần tên cần thiết cho hiển thị một cách an toàn, chuẩn hóa để lưu metadata, dùng storage key ngẫu nhiên và không cho tên client quyết định vị trí ghi file.

Đối với upload multipart Servlet, `Part.getSubmittedFileName()` có thể chứa tên người dùng cung cấp, nên phải coi là untrusted input.

### 9.3. Mô hình download có kiểm soát

Luồng xử lý:

```mermaid
sequenceDiagram
    participant U as Client
    participant S as Download Servlet
    participant DB as Metadata database
    participant FS as Private file store

    U->>S: GET /orders/download?id=opaque-id
    S->>S: Xác thực người dùng
    S->>DB: Tìm metadata theo opaque ID
    DB-->>S: Owner, storage key, trạng thái
    S->>S: Kiểm tra quyền trên đúng file
    alt Không có quyền
        S-->>U: 403 hoặc 404 theo chính sách
    else Có quyền
        S->>FS: Đọc file qua storage key server quản lý
        FS-->>S: Byte stream
        S-->>U: Response với header phù hợp
    end
```

Người dùng chỉ cung cấp opaque ID. Server tự tìm storage key tương ứng và kiểm tra file thuộc sở hữu hoặc phạm vi quyền của người dùng. Không nhận đường dẫn tuyệt đối từ request.

### 9.4. Ngăn path traversal và symlink escape

Nếu buộc phải dùng filesystem, sau khi lấy storage key do server quản lý, hãy kiểm tra path cuối cùng thuộc private root. Ví dụ:

```java
Path root = Path.of("/var/lib/orders/private").toRealPath();

Path candidate = root.resolve(storageKey).normalize();
Path actual = candidate.toRealPath(); // Theo symlink tới đích thực tế.

if (!actual.startsWith(root) || !Files.isRegularFile(actual)) {
    throw new SecurityException("Invalid file location");
}

// Chỉ đọc file sau khi đã kiểm tra quyền nghiệp vụ cho file này.
```

Ví dụ giả định `storageKey` đã được tạo/kiểm soát phía server, không lấy trực tiếp từ `request.getParameter("path")`. `toRealPath()` có thể ném IOException nếu file không tồn tại; cần map lỗi thành `404` hoặc lỗi phù hợp mà không lộ cấu trúc thư mục.

Đối với đối thủ có khả năng thay đổi symlink trong lúc request đang xử lý, bước kiểm tra rồi mở file có thể gặp **TOCTOU race**. Kho lưu trữ phải có quyền ghi hạn chế, cân nhắc API mở file chống symlink/race hoặc storage service nếu threat model yêu cầu. Canonical-path check không thay thế kiểm soát quyền ghi filesystem.

### 9.5. Header khi trả file

Một response download có thể sử dụng:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Tùy loại file và nhu cầu hiển thị, có thể dùng `inline` thay vì `attachment`. Không sao chép nguyên `filename` do client cung cấp vào response header nếu chưa encode/validate đúng cách. Với tài liệu nhạy cảm cần chính sách cache nghiêm ngặt; không biến URL file riêng tư thành static URL công khai vĩnh viễn.

## 10. Những tệp dễ bị công khai ngoài ý muốn

### 10.1. File cấu hình và bí mật

Các loại file không nên tồn tại trong public namespace:

```text
.env
application-prod.properties
application.yml          # Nếu có secret hoặc endpoint nội bộ nhạy cảm
config.json              # Nếu chứa token hoặc private endpoint
credentials.json
keystore.p12
server.xml
tomcat-users.xml
private-key.pem
```

Không phải file cấu hình nào cũng là secret. Nhưng nếu một file có thông tin xác thực hoặc cấu hình riêng môi trường, không nên phục vụ trực tiếp. Với secret thực sự, dùng secret manager hoặc nguồn cấp runtime riêng thay vì commit vào WAR.

### 10.2. Backup, log, source và artifact build

Cần loại khỏi web root:

```text
.git/
.svn/
backup/
old/
logs/
tmp/
debug/
*.bak
*.old
*.zip
*.war
*.jar
*.class
*.sql
*.dump
*.map        # Nếu source map lộ source mà tổ chức không muốn public
```

Một file chỉ bị đổi đuôi thành `.bak` không được Tomcat mặc định coi là bí mật. Nếu nằm trong public document tree và có static mapping phù hợp, nó có thể được tải.

Không dùng một blacklisting extension duy nhất làm phương án bảo vệ. Cách bền vững hơn là **allowlist nội dung được phép đóng gói/đặt ở cây public**.

### 10.3. Trang debug, JSP source và exception detail

Trong production:

- Không deploy trang debug cho phép liệt kê file, đọc servlet context resource hoặc hiển thị environment variables.
- Không public endpoint xem log hoặc stack trace mà không kiểm soát.
- Tránh để ErrorReportValve/JSP error page hiển thị chi tiết nội bộ cho client.
- Không công khai servlet source, cấu hình build hoặc output JSP compiled từ `work`.
- Ghi lỗi chi tiết vào hệ thống logging nội bộ có phân quyền; client chỉ nhận thông tin vừa đủ.

Tomcat Security Considerations có khuyến nghị về `ErrorReportValve` như `showReport=false` và `showServerInfo=false` nếu cần giảm thông tin kỹ thuật trong error page. Phải kiểm tra cấu hình theo đúng Tomcat version đang chạy.

## 11. Kiểm tra an toàn trước và sau deployment

### 11.1. Kiểm tra cấu trúc WAR

Trước khi publish:

```bash
unzip -l orders.war
```

Rà soát:

- Có `.env`, `backup.zip`, `private-key.pem` hoặc file test nhạy cảm không?
- JSP nội bộ đã nằm dưới `WEB-INF/views` chưa?
- Asset public có bị trộn với cấu hình nội bộ không?
- Có JAR nào đóng gói `META-INF/resources` cần kiểm tra không?
- Có dependency mang file demo hoặc source map không chủ đích không?
- Có file upload, log hoặc dữ liệu runtime bị đưa vào WAR không?

Lệnh này chỉ liệt kê archive; không tự phát hiện mọi vấn đề. Có thể bổ sung kiểm tra CI/SBOM/secret scanning và quy tắc allowlist file public.

### 11.2. Kiểm tra direct HTTP tới đường dẫn protected

Trong staging, sau khi deploy ứng dụng dưới `/orders`, kiểm tra:

```bash
# Chỉ kiểm tra status, không in nội dung tài nguyên lên terminal.
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/WEB-INF/web.xml"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/WEB-INF/views/orders.jsp"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/META-INF/MANIFEST.MF"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/public/css/site.css"
```

Với ứng dụng chuẩn, các direct requests tới `WEB-INF` và `META-INF` không được trả nội dung nội bộ; `404` là phản hồi thường gặp theo Servlet spec. Asset public hợp lệ có thể trả `200`. Nếu public asset cần auth, mã kết quả có thể khác theo yêu cầu thiết kế.

Nếu thấy `200` từ URL lẽ ra private, phải kiểm tra response body thực tế trong môi trường kiểm thử và xác định có đang trả trang đăng nhập/chặn truy cập hay thật sự làm lộ nội dung. Không chỉ kết luận dựa trên status code mà bỏ qua reverse proxy.

### 11.3. Kiểm tra qua proxy và trực tiếp Tomcat

Tạo hai nhóm test:

1. Gọi trực tiếp Tomcat trên mạng staging nội bộ để xác nhận container protection.
2. Gọi qua hostname/public proxy thực tế để phát hiện `alias` hoặc cache/mapping sai.

Ví dụ hai URL của cùng tài nguyên:

```text
http://tomcat-staging.internal:8080/orders/WEB-INF/web.xml
https://staging.example.test/orders/WEB-INF/web.xml
```

Cả hai không được trả nội dung nội bộ. Nếu chỉ tầng proxy trả nội dung, nghi ngờ proxy đang phục vụ trực tiếp filesystem thay vì chuyển request tới Tomcat.

### 11.4. Kiểm tra normalization và traversal trong phạm vi được phép

Trong môi trường staging do tổ chức sở hữu, dùng bộ test cho:

- Chữ hoa/chữ thường biến thể của `WEB-INF`.
- Path segment `..` và encoded dot segment.
- Encoded slash/backslash.
- Path parameter.
- URL có nhiều dấu slash.
- Symlink/junction trỏ ra ngoài public root.
- Proxy path rewrite hoặc alias.

Ví dụ chỉ quan sát mã trạng thái:

```bash
curl --path-as-is -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/public/%2e%2e/WEB-INF/web.xml"
```

Kết quả có thể là `400`, `403` hoặc `404` tùy cấu hình; điều cần xác minh là **không trả file nội bộ**. Chỉ chạy kiểm thử đường dẫn trên hệ thống được phép kiểm tra và không in dữ liệu nhạy cảm ra log/terminal.

### 11.5. Kiểm tra bằng test tự động

Các kiểm thử nên có assertion cho:

| Nhóm | Điều kiện thành công |
|---|---|
| Static public asset | Asset mong đợi truy cập được |
| Internal JSP | Không truy cập trực tiếp, chỉ render qua controller hợp lệ |
| `WEB-INF/web.xml` và `WEB-INF/classes` | Không có byte nội bộ trả về client |
| `META-INF` của WAR | Không trả nội dung metadata trực tiếp |
| JAR `META-INF/resources` | Chỉ có asset được phê duyệt |
| Endpoint `/internal/*` | Không ai truy cập được từ đường trực tiếp |
| Endpoint `/admin/*` | Người dùng thường không có quyền |
| Download file A/B | User A không tải được file riêng của B |
| Upload | Filename traversal không thoát private storage |
| Proxy alias và URI normalization | Không bypass container/security constraint |
| Sau redeploy | Không phát sinh file backup hoặc source map mới trong public root |

Thử cả request không đăng nhập, role thấp, role quản trị và token không hợp lệ. Đối với API có nhiều HTTP method, cần kiểm thử method khác nhau nếu endpoint có hành vi ghi/xóa.

## 12. Quy trình xử lý khi phát hiện lộ tài nguyên

Giả sử kiểm thử phát hiện `/orders/public/backup.sql` trả nội dung database export.

1. **Khoanh vùng:** xác định URL, file, Host, Context, reverse proxy và thời gian file xuất hiện.
2. **Chặn truy cập:** gỡ file khỏi vùng public, sửa resource mount/alias và chặn cache/CDN nếu có.
3. **Đánh giá dữ liệu:** phân loại thông tin đã lộ, xác định có password, token, dữ liệu người dùng hay mã nguồn không.
4. **Thu hồi bí mật:** nếu file chứa credential, rotate/revoke; chỉ xóa file không thu hồi được credential đã lộ.
5. **Điều tra truy cập:** xem access log, CDN log, audit và artifact deployment, có phân quyền truy cập log.
6. **Sửa nguồn phát hành:** loại file khỏi build output, thêm kiểm tra CI để không tái xuất hiện.
7. **Khắc phục hệ thống:** kiểm tra các node/instance khác, backup public, cache và bản deploy cũ.
8. **Xác minh:** chạy lại bộ test direct path, proxy path, alias/symlink và kiểm tra artifact sau deploy.
9. **Báo cáo:** ghi nhận ảnh hưởng và xử lý theo quy trình an ninh/bảo vệ dữ liệu của tổ chức.

Nếu dữ liệu nhạy cảm có thể đã bị tải, không suy luận “không ai biết URL” để bỏ qua điều tra. Các robot, scanner và công cụ tìm đường dẫn có thể phát hiện file public.

## 13. Thực hành: triển khai ứng dụng `orders` an toàn

Giả sử ứng dụng có ba yêu cầu:

- Trả giao diện danh sách đơn hàng qua JSP.
- Phục vụ CSS/JavaScript công khai.
- Cho người dùng tải hóa đơn riêng tư sau khi đăng nhập.

### Bước 1 — Tách rõ cây tài nguyên

```text
orders.war
├── public/
│   ├── css/site.css
│   ├── js/app.js
│   └── images/logo.svg
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   ├── orders.jsp
    │   └── invoice.jsp
    ├── classes/
    └── lib/

/var/lib/orders/private/
└── <generated-storage-keys>

/srv/orders-public-assets/
└── approved-static-files/
```

Có thể không cần thư mục `/srv/orders-public-assets` nếu toàn bộ asset công khai đã nằm trong WAR. Chỉ dùng mount ngoài khi có lý do vận hành rõ ràng.

### Bước 2 — Bảo vệ đường vào Controller

Định nghĩa route `/orders` và `/invoices/*` bằng Servlet hoặc framework. Kiểm tra đăng nhập, role và quyền sở hữu từng đơn trước khi nạp dữ liệu.

Controller forward tới `/WEB-INF/views/orders.jsp` hoặc `/WEB-INF/views/invoice.jsp`. Browser không gọi trực tiếp URL của JSP nội bộ.

### Bước 3 — Cấp private storage và quyền OS

Tạo thư mục private ngoài document root, chỉ cấp quyền cần thiết cho Tomcat runtime account. Không tạo symlink từ web root tới private storage. Không dùng cùng thư mục làm Nginx `alias` public.

### Bước 4 — Download theo opaque ID

Client gọi `GET /orders/download?id=...`. Servlet tra metadata, kiểm tra người dùng có quyền với file, rồi tải file từ private storage bằng key do server quản lý.

Không dùng `GET /orders/download?path=/var/lib/orders/private/...`. Không cho đổi đường dẫn để tải file của người khác.

### Bước 5 — Cấu hình và rà soát server

Kiểm tra:

- Tomcat `DefaultServlet` vẫn `listings=false`, `readonly=true`.
- `WEB-INF` và `META-INF` không được phục vụ trực tiếp.
- `allowLinking` không bị bật nếu không cần.
- WebResourceSet chỉ mount đúng static folder đã phê duyệt.
- Reverse proxy không có alias tới `webapps`, `conf`, `work` hoặc `logs`.
- Không có backup, `.env` hoặc file sinh ra trong public WAR.
- App chạy với service account có quyền tối thiểu.

### Bước 6 — Chạy smoke test bảo mật

Dùng cookie hợp lệ và cookie người dùng khác để kiểm tra download. Dùng `curl` với các đường dẫn protected để xác nhận không lộ nội dung. Gọi cả qua Tomcat nội bộ và domain qua proxy.

### Bước 7 — Theo dõi sau triển khai

Ghi các sự kiện từ chối truy cập đáng chú ý, lỗi path normalization, truy cập đường dẫn `WEB-INF` và bất thường từ endpoint download. Không ghi session cookie, secret hoặc nội dung file vào access log.

### Bước 8 — Chặn tái diễn trong CI/CD

Trong pipeline, chạy secret scan, duyệt danh sách file WAR và kiểm tra các `META-INF/resources` của thư viện. Thêm integration test bảo đảm JSP nội bộ không public và quyền tải hóa đơn không bị bypass qua path hoặc ID khác.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách xử lý |
|---|---|---|
| Đặt JSP nội bộ ở gốc WAR | Client gọi trực tiếp, bypass luồng chuẩn bị model của Controller | Đặt dưới `WEB-INF/views`, forward sau khi kiểm tra quyền |
| Nghĩ `WEB-INF` bảo vệ toàn bộ secret trong WAR | Artifact, process và backup vẫn có thể đọc | Quản lý secret riêng khỏi WAR |
| Nghĩ mọi file trong `WEB-INF/lib/*.jar` đều không thể public | `META-INF/resources` của JAR được thiết kế để phục vụ public | Kiểm tra dependency/JAR resources |
| Chỉ đặt `listings=false` | Tên file đã biết vẫn có thể tải | Không đặt private file ở cây public |
| Bật `readonly=false` để hỗ trợ upload | DefaultServlet có thể cho phép sửa/xóa web resource | Upload qua endpoint riêng tới private storage |
| Bật `allowLinking=true` không đánh giá | Symlink/case-insensitive FS có thể mở đường truy cập nhạy cảm | Giữ mặc định false, kiểm thử nếu cần ngoại lệ |
| Cho Nginx `alias` vào thư mục WAR | Bypass bảo vệ của Servlet container | Dùng thư mục public asset riêng hoặc reverse proxy tới Tomcat |
| Mount cả thư mục dự án làm `PreResources` | Lộ `.git`, backup và file cấu hình | Mount chỉ cây asset được phê duyệt |
| Dùng tên file upload làm đường dẫn lưu | Path traversal, ghi đè hoặc thực thi file | Server-generated key, private volume |
| Endpoint tải file nhận raw path | Có thể đọc file ngoài phạm vi cho phép | Opaque ID, kiểm tra owner, canonical path |
| Tin CORS là authentication | Client ngoài browser vẫn gọi được | Xác thực/phân quyền ở server |
| Giấu link admin khỏi HTML | URL vẫn có thể gọi trực tiếp | Role-based access và object-level authorization |
| Copy bản backup vào `public/` | File cũ có thể tải trực tiếp | Backup nằm ngoài appBase/document root |
| Nghĩ lỗi 404 từ Tomcat bảo vệ proxy alias | Proxy có thể tự phục vụ file | Kiểm tra đường public qua proxy và đường nội bộ |
| Cho Tomcat chạy bằng `root` | Tăng tác động nếu ứng dụng bị xâm nhập | Service account quyền tối thiểu |
| Chỉ test status 200/404 | Response 200 có thể là trang login; hoặc 200 thật làm lộ file | Kiểm tra nội dung, authz và URL qua nhiều tầng |

## 15. Checklist trước khi publish WAR

### Cấu trúc ứng dụng

- [ ] Asset công khai nằm trong prefix được phê duyệt, ví dụ `/public/`.
- [ ] JSP nội bộ và template server-side nằm dưới `WEB-INF`.
- [ ] Không đóng gói `.env`, key, export, backup hoặc log nhạy cảm trong web root.
- [ ] `WEB-INF/classes` và `WEB-INF/lib` chỉ chứa nội dung cần cho runtime.
- [ ] Đã rà các `META-INF/resources` của dependency JAR.
- [ ] Không có JSP/debug endpoint công khai ngoài dự kiến.
- [ ] Dữ liệu upload và dữ liệu sinh ra được lưu ngoài WAR.

### Cấu hình Tomcat và hệ điều hành

- [ ] `DefaultServlet listings=false` và `readonly=true` nếu không có lý do ngoại lệ.
- [ ] Không bật `allowLinking` tùy tiện.
- [ ] `docBase` và WebResourceSet mount đúng phạm vi.
- [ ] `CATALINA_HOME`/`CATALINA_BASE/conf`/`logs`/`work`/`temp` không bị map public.
- [ ] Runtime account không phải `root` và có quyền tối thiểu.
- [ ] Secret được cấp qua cơ chế runtime có kiểm soát.
- [ ] Manager/JMX và trang debug không mở cho Internet.
- [ ] Error page không lộ stack trace/source.

### Routing, ứng dụng và proxy

- [ ] Controller kiểm tra quyền trước khi forward JSP.
- [ ] Endpoint admin có authentication/authorization đúng role.
- [ ] Endpoint download kiểm tra quyền đối với **đúng file**.
- [ ] Endpoint upload không nhận raw path làm nơi ghi.
- [ ] Proxy/CDN không bypass WEB-INF hoặc security constraint.
- [ ] Đã kiểm tra URL normalization, symlink và path traversal trên staging.
- [ ] CORS không được dùng thay cho authentication.
- [ ] Không dùng URL ẩn/robots.txt làm phương án bảo vệ.

### Kiểm chứng sau triển khai

- [ ] Direct GET tới `/WEB-INF` và `/META-INF` không trả nội dung file.
- [ ] JSP dưới `WEB-INF/views` chỉ hiển thị qua route có quyền.
- [ ] Public CSS/JS vẫn hoạt động.
- [ ] User A không tải được file riêng của User B.
- [ ] Upload không trở thành public asset khi chưa được cho phép.
- [ ] Kiểm thử qua Tomcat nội bộ **và** reverse proxy/public domain.
- [ ] Không có bản backup, source map hoặc key mới xuất hiện sau redeploy.
- [ ] Log và cảnh báo bảo mật không chứa secret.

## 16. Những điểm cần nhớ

- **Tài nguyên có thể truy cập qua URL** không đồng nghĩa **tài nguyên tồn tại trong WAR**. Hãy phân loại public/static, internal/server-side và private data riêng.
- Servlet specification bảo vệ direct HTTP tới `WEB-INF` và `META-INF` của web application, nhưng mã server có thể đọc bằng `ServletContext` và có thể vô tình làm lộ chúng qua servlet tự viết.
- **Ngoại lệ quan trọng:** file dưới `META-INF/resources` của JAR trong `WEB-INF/lib` có thể được công khai tại context root; cần audit dependency.
- JSP nội bộ nên nằm dưới `WEB-INF/views` và được Controller `forward()` sau khi xác thực, phân quyền và chuẩn bị model.
- `DefaultServlet listings=false` không chặn tải file có tên đã biết. `readonly=true` không bảo vệ endpoint ghi file do ứng dụng tự triển khai.
- Không bật `allowLinking` hoặc mount thư mục ngoài vào web resource namespace nếu chưa đánh giá an toàn.
- Reverse proxy có thể bypass bảo vệ mặc định của Tomcat nếu trực tiếp phục vụ thư mục WAR hoặc alias nhầm tài nguyên nội bộ.
- Dữ liệu upload, backup, log, compiled JSP và secret phải nằm ngoài document root, có quyền filesystem và chính sách truy cập riêng.
- Download riêng tư cần xác thực, object-level authorization, storage key do server quản lý và kiểm tra path/symlink.
- Phòng vệ phải nhiều lớp: Servlet security, quyền hệ điều hành, reverse proxy, quản lý secret, CI scan và kiểm thử thực tế.

## Tài liệu tham chiếu chính thức

Các ví dụ cấu hình tham chiếu Apache Tomcat 11.0.x và Jakarta Servlet 6.1, được đối chiếu ngày **28/11/2026**. Khi dùng Tomcat 9 hoặc 10.x cần kiểm tra tài liệu đúng nhánh và chuyển namespace `jakarta.servlet` / `javax.servlet` tương ứng.

- [Jakarta Servlet 6.1 Specification — Web Applications, WEB-INF/META-INF và tài nguyên JAR](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet 6.1 API — ServletContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html)
- [Apache Tomcat 11 — Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html)
- [Apache Tomcat 11 — Resources Component](https://tomcat.apache.org/tomcat-11.0-doc/config/resources.html)
- [Apache Tomcat 11 — Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Deployment How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
