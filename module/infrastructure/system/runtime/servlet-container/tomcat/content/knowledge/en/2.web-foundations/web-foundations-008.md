# Context path, servlet path và đường dẫn tài nguyên

Khi một request đi vào Apache Tomcat, container phải xác định request thuộc ứng dụng web nào, servlet nào sẽ xử lý và phần đường dẫn còn lại có ý nghĩa gì đối với ứng dụng. Ba khái niệm thường bị nhầm lẫn là **context path**, **servlet path** và **path info**.

Hiểu rõ các thành phần này giúp cấu hình servlet mapping chính xác, xây dựng URL trong ứng dụng, tổ chức tài nguyên web và xử lý các lỗi 404 hoặc định tuyến sai. Đây cũng là kiến thức cần thiết khi triển khai nhiều WAR trên cùng một Tomcat hoặc đặt Tomcat sau reverse proxy.

## 1. Đường dẫn trong một URL HTTP

Một URL đầy đủ có thể có dạng:

~~~text
https://example.com:8443/shop/catalog/items/42?sort=price&page=2#details
~~~

Các thành phần chính:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Scheme | https | Giao thức client dùng để kết nối |
| Host | example.com | Tên máy chủ đích |
| Port | 8443 | Cổng kết nối; có thể được bỏ qua nếu là cổng mặc định |
| Path | /shop/catalog/items/42 | Đường dẫn tài nguyên hoặc endpoint |
| Query string | sort=price&page=2 | Tham số bổ sung sau dấu ? |
| Fragment | details | Vị trí trong tài liệu phía client sau dấu # |

Fragment không được gửi trong HTTP request tới server. Trình duyệt sử dụng nó để điều hướng trong tài liệu hoặc xử lý ở phía client.

Khi Tomcat nhận request, nó làm việc với phần path. Query string được xử lý như tập tham số riêng. Servlet mapping không dùng query string để chọn servlet: hai URL có cùng path nhưng query string khác nhau vẫn có thể được ánh xạ tới cùng một servlet.

Ví dụ:

~~~text
/shop/catalog/items/42?sort=price
/shop/catalog/items/42?sort=name
~~~

Cả hai request đều có path /shop/catalog/items/42. Servlet được chọn dựa trên context và mapping của path; ứng dụng đọc giá trị sort bằng API tham số của request.

## 2. Context path: đường dẫn gắn với một ứng dụng web

### 2.1. Context là gì?

Trong Tomcat, mỗi ứng dụng web được triển khai trong một **Web Application Context**. Context tạo ranh giới cho cấu hình, tài nguyên, classloader và vòng đời của ứng dụng. Context path là phần tiền tố trên URL dùng để định danh ứng dụng đó trong một virtual host.

Giả sử một Tomcat có ba ứng dụng:

| Ứng dụng triển khai | Context path | URL ví dụ |
|---|---|---|
| shop.war | /shop | https://example.com/shop/... |
| admin.war | /admin | https://example.com/admin/... |
| ROOT.war | chuỗi rỗng | https://example.com/... |

Một request tới /shop/catalog được định tuyến vào ứng dụng có context path /shop. Request tới /admin/users thuộc ứng dụng /admin.

Context path là ranh giới chọn ứng dụng. Nó không phải servlet mapping và cũng không nhất thiết tương ứng với một thư mục vật lý trên ổ đĩa.

### 2.2. Tomcat xác định context path như thế nào?

Với cách triển khai WAR phổ biến trong thư mục ứng dụng của Host, tên WAR thường quyết định context path:

- shop.war thường được triển khai tại /shop.
- admin-console.war thường được triển khai tại /admin-console.
- ROOT.war được triển khai làm ứng dụng gốc, có context path là chuỗi rỗng.

Nếu triển khai một thư mục ứng dụng đã giải nén, tên thư mục cũng thường được dùng theo quy tắc tương ứng. Tomcat còn hỗ trợ cấu hình context theo các cơ chế triển khai riêng; khi dùng cấu hình nâng cao, cần xem xét cách Host và Context được khai báo thay vì suy luận chỉ từ tên thư mục.

Ứng dụng gốc có context path là "", không phải dấu /. Vì vậy, với root context, lời gọi request.getContextPath() trả về chuỗi rỗng. Khi xây dựng URL, hãy xử lý trường hợp này để tránh tạo đường dẫn có dấu gạch chéo thừa hoặc thiếu.

### 2.3. Lấy context path trong code

Có thể đọc context path từ request:

~~~java
String contextPath = request.getContextPath();
~~~

Hoặc từ ServletContext:

~~~java
String contextPath = getServletContext().getContextPath();
~~~

Ví dụ xây dựng URL nội bộ:

~~~java
String loginUrl = request.getContextPath() + "/login";
response.sendRedirect(loginUrl);
~~~

Nếu ứng dụng được triển khai ở /shop, URL chuyển hướng sẽ là /shop/login. Nếu ứng dụng chạy ở root context, URL sẽ là /login.

Không nên hard-code /shop trong source code. Context path có thể thay đổi theo môi trường hoặc tên WAR. Dùng getContextPath() giúp cùng một artifact có thể được triển khai dưới context path khác nhau.

### 2.4. Context path không phải thư mục gốc trên filesystem

Một WAR có thể được triển khai trực tiếp từ file nén hoặc từ vị trí mà ứng dụng không nhìn thấy như một thư mục thông thường. Vì vậy, không nên nối context path vào đường dẫn ổ đĩa để đọc file.

Đường dẫn URL như /shop/images/logo.svg và đường dẫn filesystem như C:\tomcat\webapps\shop\images\logo.svg thuộc hai không gian tên khác nhau. Muốn đọc tài nguyên bên trong ứng dụng, hãy dùng API tài nguyên của ServletContext; muốn đọc file cấu hình hoặc dữ liệu ngoài ứng dụng, hãy dùng vị trí cấu hình rõ ràng của hệ thống.

## 3. Servlet mapping: chọn servlet xử lý request

Sau khi xác định ứng dụng web, Tomcat cần xác định servlet đích. Servlet mapping mô tả mối liên hệ giữa một URL pattern và một servlet.

Mapping có thể được khai báo bằng annotation hoặc trong WEB-INF/web.xml.

### 3.1. Các loại URL pattern

Servlet specification định nghĩa các dạng mapping phổ biến sau:

| Dạng mapping | Ví dụ | Cách khớp |
|---|---|---|
| Exact mapping | /login | Chỉ khớp đúng path /login |
| Path mapping | /catalog/* | Khớp /catalog và các path nằm dưới tiền tố /catalog/ |
| Extension mapping | *.do | Khớp path có phần mở rộng .do |
| Default mapping | / | Dùng khi không có mapping cụ thể nào khác khớp |
| Context-root mapping | chuỗi rỗng "" | Khớp request tới context root |

Một URL pattern là đường dẫn tương đối với context của ứng dụng. Không thêm context path vào annotation hoặc url-pattern.

Ví dụ, ứng dụng được triển khai tại /shop và cần xử lý /shop/catalog/*. Pattern trong servlet vẫn là /catalog/*, không phải /shop/catalog/*.

### 3.2. Khai báo mapping bằng annotation

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = {"/catalog/*"}
)
public class CatalogServlet extends HttpServlet {
    // Xử lý request thuộc /catalog/*
}
~~~

Tomcat đọc annotation khi triển khai ứng dụng nếu annotation scanning được bật theo cấu hình tương ứng. Servlet có thể khai báo nhiều URL pattern nếu các pattern không xung đột với mapping khác.

### 3.3. Khai báo mapping trong web.xml

Một cách khác là khai báo servlet và mapping trong WEB-INF/web.xml:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.web.CatalogServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog/*</url-pattern>
    </servlet-mapping>

</web-app>
~~~

Ví dụ trên dùng namespace và version của Jakarta Servlet 6.0. Khi triển khai trên Tomcat 11, hãy sử dụng descriptor version tương thích với nền tảng mà ứng dụng nhắm tới. Với ứng dụng cũ dùng javax.servlet, descriptor và dependency cũng phải tương ứng với nhánh Tomcat 9.

Có thể dùng annotation hoặc descriptor theo thiết kế ứng dụng. Khi cả hai cùng xuất hiện, cần kiểm tra quy tắc hợp nhất metadata của Servlet specification và cấu hình metadata-complete; không nên tạo các mapping trùng nhau với ý định dựa vào thứ tự khai báo.

### 3.4. Quy tắc chọn mapping

Khi nhiều pattern có thể khớp một request, container áp dụng thứ tự ưu tiên:

1. **Exact match**: pattern chính xác được ưu tiên trước.
2. **Longest path-prefix match**: chọn mapping dạng path có tiền tố dài nhất.
3. **Extension match**: xét mapping theo phần mở rộng.
4. **Default mapping**: dùng / nếu không có mapping cụ thể hơn.

Ví dụ có các mapping:

~~~text
/login
/catalog/*
/catalog/admin/*
*.do
/
~~~

Với request /catalog/admin/users, mapping /catalog/admin/* được chọn vì đây là path-prefix dài nhất. Với /catalog/items, mapping /catalog/* được chọn. Với /login, exact mapping được ưu tiên. Với /orders/submit.do, mapping extension *.do có thể được chọn nếu không có exact hoặc path mapping phù hợp hơn. Mapping / là phương án cuối cùng.

Một điểm dễ nhầm là / và /* không tương đương:

- / là default mapping, chỉ được chọn khi không có mapping cụ thể nào khác phù hợp.
- /* là path mapping khớp gần như toàn bộ đường dẫn trong context và có độ ưu tiên của path mapping. Nó có thể bắt request trước mapping extension.

Vì vậy, nếu muốn giữ khả năng để extension mapping hoặc default servlet xử lý các request khác, không nên tùy tiện ánh xạ một servlet vào /*.

### 3.5. Ví dụ nhiều servlet

~~~java
@WebServlet("/login")
public class LoginServlet extends HttpServlet {
}

@WebServlet("/catalog/*")
public class CatalogServlet extends HttpServlet {
}

@WebServlet("*.do")
public class ActionServlet extends HttpServlet {
}
~~~

Với các mapping trên:

| Request path trong context | Servlet được chọn |
|---|---|
| /login | LoginServlet |
| /catalog | CatalogServlet |
| /catalog/items/42 | CatalogServlet |
| /orders/submit.do | ActionServlet |
| /images/logo.png | Default servlet nếu không có mapping cụ thể khác |

Nếu thêm một servlet có mapping /catalog/admin/*, request /catalog/admin/users sẽ đi vào servlet đó thay vì CatalogServlet.

## 4. Phân biệt contextPath, servletPath và pathInfo

Đây là phần quan trọng nhất khi debug routing hoặc xây dựng controller dựa trên Servlet API.

Các phương thức sau trả về những phần khác nhau của request:

| API | Nội dung |
|---|---|
| getContextPath() | Tiền tố xác định ứng dụng web |
| getServletPath() | Phần path gắn với servlet mapping |
| getPathInfo() | Phần path bổ sung sau phần servlet mapping, nếu có |
| getRequestURI() | URI path của request, có chứa context path, không chứa query string |
| getRequestURL() | URL được dựng từ scheme, host, port và request URI, không chứa query string |
| getQueryString() | Query string của request |
| getParameter(name) | Giá trị tham số request theo quy tắc xử lý parameter của Servlet |

### 4.1. Ví dụ với path mapping

Giả sử:

- Ứng dụng được triển khai với context path /shop.
- Servlet được ánh xạ bằng pattern /catalog/*.
- Client gửi request https://example.com/shop/catalog/items/42?sort=price&page=2.

Khi đó, các giá trị điển hình là:

| Phương thức | Giá trị |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /catalog |
| getPathInfo() | /items/42 |
| getRequestURI() | /shop/catalog/items/42 |
| getRequestURL() | https://example.com/shop/catalog/items/42 |
| getQueryString() | sort=price&page=2 |
| getParameter("sort") | price |
| getParameter("page") | 2 |

Có thể hình dung:

~~~text
URL path:       /shop/catalog/items/42
                 |---|--------|--------|
                 context servlet   path
                  path    path    info

Context path:   /shop
Servlet path:        /catalog
Path info:                    /items/42
~~~

Context path chọn ứng dụng. Servlet path chỉ ra phần URL được mapping tới servlet. Path info chứa phần còn lại mà servlet có thể dùng để xác định tài nguyên hoặc hành động cụ thể.

### 4.2. Ví dụ với exact mapping

Giả sử ứng dụng vẫn ở /shop, nhưng servlet có mapping /catalog/items.

Request:

~~~text
/shop/catalog/items
~~~

Các giá trị:

| Phương thức | Giá trị |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /catalog/items |
| getPathInfo() | null |

Với exact mapping, toàn bộ phần path khớp mapping thuộc servlet path. Không có phần path bổ sung nên path info là null.

### 4.3. Ví dụ với extension mapping

Giả sử servlet có mapping *.do và nhận request:

~~~text
/shop/orders/submit.do
~~~

Các giá trị thường thấy:

| Phương thức | Giá trị |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /orders/submit.do |
| getPathInfo() | null |

Với extension mapping, phần path được chọn theo phần mở rộng. Servlet path chứa đường dẫn được ánh xạ; path info không chứa phần dư như trong path mapping.

### 4.4. Ví dụ với default mapping

Nếu request tới /shop/images/logo.png và không có mapping cụ thể nào khớp, default servlet của ứng dụng có thể xử lý tài nguyên đó.

Với default mapping /, servlet path thường chứa toàn bộ path bên trong context (/images/logo.png) và path info là null.

### 4.5. Root context

Nếu ứng dụng được triển khai làm root context, getContextPath() trả về chuỗi rỗng:

~~~java
String path = request.getContextPath(); // ""
~~~

Đừng kiểm tra root context bằng điều kiện contextPath.equals("/"). Có thể dùng isEmpty() hoặc xây dựng URL bằng cách ghép context path với đường dẫn nội bộ bắt đầu bằng /.

### 4.6. Xem loại mapping thực tế bằng HttpServletMapping

Từ Servlet 4.0 trở lên, HttpServletRequest cung cấp getHttpServletMapping() để truy vấn mapping đã chọn:

~~~java
import jakarta.servlet.http.HttpServletMapping;

HttpServletMapping mapping = request.getHttpServletMapping();

String pattern = mapping.getPattern();
String servletName = mapping.getServletName();
String matchValue = mapping.getMatchValue();
String mappingType = mapping.getMappingMatch().name();
~~~

API này hữu ích khi một servlet được dùng cho nhiều URL pattern. Ứng dụng có thể biết request hiện tại khớp exact, path, extension, default hay context-root mapping nào.

Nếu cần hỗ trợ Tomcat 9, 10.1 và 11, hãy kiểm tra Servlet API version của ứng dụng trước khi dùng API này. Tomcat 9 hỗ trợ Servlet 4.0; Tomcat 10.1 hỗ trợ Servlet 6.0; Tomcat 11 hỗ trợ Servlet 6.1.

## 5. Đường dẫn tài nguyên trong ứng dụng web

Không phải mọi URL path đều là đường dẫn file. Một URL có thể được servlet xử lý như một endpoint logic, được default servlet phục vụ như tài nguyên tĩnh, hoặc được framework định tuyến tới controller.

### 5.1. Cấu trúc tài nguyên web

Một ứng dụng web đóng gói dạng WAR có thể có cấu trúc:

~~~text
shop.war
├── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
├── images/
│   └── banner.png
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── application-library.jar
        └── framework-library.jar
~~~

Các file index.html, assets/app.css và images/banner.png nằm trong vùng tài nguyên web công khai của ứng dụng. Chúng có thể được truy cập qua URL nếu không có cấu hình bảo vệ hoặc mapping khác chặn request.

Thư mục WEB-INF chứa cấu hình, class và thư viện của ứng dụng. Client không được phép truy cập trực tiếp các tài nguyên bên trong WEB-INF qua HTTP. Ví dụ, /shop/WEB-INF/web.xml không phải URL hợp lệ để tải file cấu hình.

Đặt file nhạy cảm, file cấu hình chứa secret hoặc dữ liệu nội bộ trong vùng công khai của web application là một lỗi thiết kế nghiêm trọng.

### 5.2. Default servlet phục vụ tài nguyên tĩnh

Tomcat cung cấp default servlet để phục vụ tài nguyên tĩnh của ứng dụng web. Khi request không khớp servlet mapping cụ thể, default servlet có thể tìm tài nguyên tương ứng trong web application và trả nội dung về client.

Ví dụ:

~~~text
/shop/assets/app.css
/shop/images/banner.png
/shop/index.html
~~~

Nếu ứng dụng có một servlet mapping quá rộng như /*, servlet đó có thể nhận request vốn định phục vụ file tĩnh. Khi ấy, trình duyệt có thể nhận 404 hoặc response sai content type dù file vẫn tồn tại trong WAR.

Khi cấu hình routing, cần bảo đảm các URL tài nguyên tĩnh vẫn được phục vụ đúng cách. Có thể dùng prefix riêng cho API như /api/*, còn tài nguyên tĩnh để default servlet xử lý.

### 5.3. Truy cập tài nguyên qua ServletContext

Khi code cần đọc tài nguyên bên trong web application, dùng API của ServletContext:

~~~java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import java.util.Properties;
import jakarta.servlet.ServletContext;

public Properties loadConfig() throws IOException {
    ServletContext context = getServletContext();
    URL resource = context.getResource("/WEB-INF/config/app.properties");
    if (resource == null) {
        throw new FileNotFoundException("Resource not found");
    }

    try (InputStream input = context.getResourceAsStream(
            "/WEB-INF/config/app.properties")) {
        if (input == null) {
            throw new FileNotFoundException("Resource not found");
        }
        Properties properties = new Properties();
        properties.load(input);
        return properties;
    }
}
~~~

Đường dẫn của ServletContext.getResource() và getResourceAsStream() bắt đầu từ gốc ứng dụng, có dấu / ở đầu và không chứa context path.

Ví dụ, với context /shop, resource /WEB-INF/config/app.properties không phải /shop/WEB-INF/config/app.properties. Context path chỉ xuất hiện trên URL HTTP, không nằm trong đường dẫn resource tương đối với ServletContext.

### 5.4. Vì sao không nên phụ thuộc vào getRealPath()

Một số ứng dụng cũ dùng:

~~~java
String realPath = getServletContext().getRealPath("/assets/app.css");
~~~

Phương thức này có thể trả về null nếu container không thể chuyển resource thành đường dẫn filesystem thực, ví dụ ứng dụng được chạy trực tiếp từ WAR hoặc resource không nằm trên filesystem theo cách container hỗ trợ.

Nếu chỉ cần đọc nội dung, hãy dùng getResourceAsStream(). Nếu cần tạo file upload hoặc lưu dữ liệu runtime, hãy dùng một thư mục dữ liệu bên ngoài web application được cấu hình rõ ràng, tránh ghi vào thư mục triển khai có thể bị thay thế khi redeploy.

## 6. RequestDispatcher và đường dẫn nội bộ

Servlet có thể chuyển tiếp request tới servlet hoặc tài nguyên khác trong cùng ứng dụng bằng RequestDispatcher.

### 6.1. Forward

Forward chuyển quyền xử lý request sang tài nguyên khác ở phía server:

~~~java
request.setAttribute("message", "Welcome");
request.getRequestDispatcher("/WEB-INF/views/home.jsp")
       .forward(request, response);
~~~

Đường dẫn bắt đầu bằng / trong ServletRequest.getRequestDispatcher() được hiểu tương đối với context hiện tại. Trong ví dụ này, JSP nằm trong cùng web application và không cần đưa context path vào đường dẫn.

Forward thường dùng khi servlet/controller chuẩn bị dữ liệu rồi chuyển sang JSP để render giao diện. Trình duyệt không gửi request HTTP mới và URL trên thanh địa chỉ không đổi.

Container cung cấp các request attributes như jakarta.servlet.forward.request_uri, jakarta.servlet.forward.context_path, jakarta.servlet.forward.servlet_path và jakarta.servlet.forward.path_info để ứng dụng có thể đọc thông tin đường dẫn ban đầu trước khi forward.

### 6.2. Include

Include chèn kết quả xử lý của một tài nguyên khác vào response hiện tại:

~~~java
request.getRequestDispatcher("/WEB-INF/views/header.jsp")
       .include(request, response);
~~~

Include thường được dùng để ghép các phần giao diện. Container cung cấp nhóm request attributes jakarta.servlet.include.* để mô tả tài nguyên được include.

### 6.3. ServletContext.getRequestDispatcher()

Khi lấy dispatcher từ ServletContext, đường dẫn phải bắt đầu bằng / và được hiểu từ gốc context:

~~~java
RequestDispatcher dispatcher =
        getServletContext().getRequestDispatcher("/health");

dispatcher.forward(request, response);
~~~

Không thêm context path vào đường dẫn. Nếu context là /shop, đường dẫn /health vẫn trỏ tới tài nguyên nội bộ /shop/health.

### 6.4. Forward không giống redirect

| Tiêu chí | Forward | Redirect |
|---|---|---|
| Cơ chế | Container chuyển xử lý nội bộ | Server trả response chuyển hướng để client gửi request mới |
| URL trên trình duyệt | Giữ URL ban đầu | Thay đổi theo URL đích |
| Request attributes | Có thể giữ lại cùng request | Request mới, attributes cũ không tự tồn tại |
| Phạm vi | Thường trong cùng web application | Có thể chuyển tới ứng dụng hoặc host khác |
| Dữ liệu request | Có thể tiếp tục dùng request hiện tại | Client phải gửi lại dữ liệu phù hợp với redirect |

Nếu cần chuyển client sang URL mới sau khi xử lý POST, redirect thường được dùng theo mô hình Post/Redirect/Get. Nếu cần render JSP nội bộ với dữ liệu đã gắn vào request, forward thường phù hợp hơn.

## 7. Context path và servlet mapping khi có reverse proxy

Trong production, Tomcat thường nằm sau Nginx, Apache HTTP Server, ingress controller hoặc load balancer. Proxy có thể nhận URL công khai rồi chuyển tiếp request tới Tomcat.

Ví dụ người dùng truy cập:

~~~text
https://example.com/portal/shop/catalog/items/42
~~~

Proxy có thể bỏ prefix /portal trước khi chuyển request tới Tomcat:

~~~text
/shop/catalog/items/42
~~~

Khi đó, nếu WAR được triển khai tại /shop, Tomcat nhìn thấy context path /shop; servlet mapping vẫn là /catalog/*. Prefix /portal thuộc quy tắc public routing của proxy và không tự trở thành context path của ứng dụng.

Nếu proxy giữ nguyên toàn bộ path, Tomcat sẽ xử lý path theo cấu hình context và mapping thực tế nhận được. Do đó, khi thiết kế URL, phải xác định rõ proxy giữ hay rewrite prefix.

Header như X-Forwarded-Proto, X-Forwarded-Host hoặc X-Forwarded-For có thể giúp ứng dụng nhận biết thông tin kết nối gốc khi Tomcat được cấu hình để xử lý forwarded headers. Header X-Forwarded-Prefix không tự động thay đổi servlet mapping; muốn dùng prefix này, proxy và ứng dụng cần có cấu hình hoặc cơ chế tích hợp tương ứng.

Các câu hỏi cần kiểm tra khi triển khai sau proxy:

- URL công khai có prefix nào được proxy thêm vào hoặc loại bỏ không?
- Request path mà Tomcat thực sự nhận là gì?
- Context path của WAR có khớp với phần path proxy giữ lại không?
- Ứng dụng tạo redirect URL dựa trên context path hay hard-code domain/prefix?
- Forwarded headers có được tin cậy từ đúng proxy hay có nguy cơ bị client giả mạo?

Không nên dùng header do client tùy ý gửi để quyết định quyền truy cập hoặc đường dẫn filesystem.

## 8. Những lỗi thường gặp và cách chẩn đoán

### 8.1. Ứng dụng trả về 404 sau khi deploy WAR

Nguyên nhân có thể là:

- Context path được suy ra từ tên WAR khác với URL đang truy cập.
- Ứng dụng chưa được deploy thành công.
- Request không khớp servlet mapping nào và tài nguyên tĩnh cũng không tồn tại.
- Reverse proxy rewrite path khác với giả định của ứng dụng.

Cách kiểm tra:

1. Xác định tên WAR và context path thực tế.
2. Kiểm tra log triển khai để xác nhận context đã khởi động.
3. Ghi log getRequestURI(), getContextPath(), getServletPath() và getPathInfo().
4. Gọi trực tiếp Tomcat hoặc bỏ qua proxy trong môi trường kiểm thử để so sánh path.

### 8.2. getPathInfo() luôn là null

Điều này có thể hoàn toàn đúng nếu servlet đang dùng exact mapping hoặc extension mapping. getPathInfo() chỉ chứa phần đường dẫn bổ sung sau phần được servlet mapping tiêu thụ.

Nếu cần nhận phần còn lại của URL như /items/42, hãy xem servlet có đang được ánh xạ bằng /catalog/* hay không. Mapping /catalog là exact mapping và không có ý nghĩa giống /catalog/*.

### 8.3. Servlet xử lý request thay vì file CSS hoặc JavaScript

Một servlet có mapping /* hoặc một path mapping rộng có thể bắt request trước default servlet. Khi đó request /assets/app.css đi vào servlet thay vì được phục vụ như file tĩnh.

Hãy xem lại độ rộng của mapping, tách API vào prefix riêng như /api/*, và xác nhận default servlet vẫn có thể xử lý tài nguyên tĩnh.

### 8.4. Context path bị lặp trong URL

Ví dụ ứng dụng có context path /shop, nhưng code lại tạo:

~~~java
String url = request.getContextPath() + "/shop/login";
~~~

Kết quả là /shop/shop/login.

Cách đúng:

~~~java
String url = request.getContextPath() + "/login";
~~~

Chỉ thêm context path một lần. Đường dẫn truyền cho RequestDispatcher thường là đường dẫn nội bộ của context, không thêm context path.

### 8.5. Redirect hoạt động ở local nhưng sai sau reverse proxy

Local có thể chạy ở root context hoặc không có proxy prefix, trong khi production lại có context path và rewrite rule. Hard-code URL tuyệt đối hoặc giả định scheme luôn là HTTP dễ làm redirect sai.

Hãy kiểm tra context path, forwarded headers, scheme và cấu hình proxy. Tạo URL nội bộ dựa trên API request/context phù hợp với kiến trúc triển khai.

### 8.6. URL có ký tự đặc biệt hoặc dấu gạch chéo được mã hóa

Path có thể chứa ký tự percent-encoded, dấu chấm, dấu chấm phẩy hoặc dấu gạch chéo được mã hóa. Container có quy tắc giải mã và chuẩn hóa path trước khi định tuyến; một số dạng encoded path có thể bị từ chối theo cấu hình bảo mật.

Không tự giải mã lặp lại path nhiều lần. Tránh nối trực tiếp pathInfo chưa được xác thực vào đường dẫn filesystem. Khi ánh xạ URL sang file, cần chuẩn hóa đường dẫn, kiểm tra nó vẫn nằm trong thư mục cho phép và từ chối traversal như ../.

## 9. Ghi log để quan sát routing

Khi debug, hãy ghi lại các trường đường dẫn ngay tại servlet hoặc filter đầu tiên trong chuỗi xử lý:

~~~java
String requestUri = request.getRequestURI();
String contextPath = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String queryString = request.getQueryString();

logger.info(
    "uri={}, context={}, servlet={}, pathInfo={}, query={}",
    requestUri,
    contextPath,
    servletPath,
    pathInfo,
    queryString
);
~~~

Ví dụ log:

~~~text
uri=/shop/catalog/items/42
context=/shop
servlet=/catalog
pathInfo=/items/42
query=sort=price&page=2
~~~

Khi request được forward hoặc include, các thuộc tính jakarta.servlet.forward.* và jakarta.servlet.include.* giúp truy vết đường dẫn ban đầu hoặc đường dẫn của tài nguyên được dispatch. Nên tránh ghi query string chứa token, mật khẩu hoặc dữ liệu nhạy cảm vào log production.

## 10. Ví dụ hoàn chỉnh: Servlet xử lý một nhóm URL

Giả sử ứng dụng shop.war được triển khai tại /shop và có servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/catalog/*")
public class CatalogServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String contextPath = request.getContextPath();
        String servletPath = request.getServletPath();
        String pathInfo = request.getPathInfo();

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Context: " + contextPath);
        response.getWriter().println("Servlet: " + servletPath);
        response.getWriter().println("Path info: " + pathInfo);
    }
}
~~~

Request:

~~~text
GET https://example.com/shop/catalog/items/42?view=full
~~~

Servlet nhận request và có thể trả:

~~~text
Context: /shop
Servlet: /catalog
Path info: /items/42
~~~

Ứng dụng có thể phân tích path info để chọn tài nguyên:

~~~java
String pathInfo = request.getPathInfo();

if (pathInfo == null || pathInfo.equals("/")) {
    // Hiển thị danh sách catalog.
} else if (pathInfo.startsWith("/items/")) {
    String itemId = pathInfo.substring("/items/".length());
    // Kiểm tra itemId rồi tải sản phẩm.
} else {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
}
~~~

Đoạn code minh họa cách chia route, nhưng ứng dụng production cần xác thực định dạng và quyền truy cập của itemId, xử lý URL encoding đúng cách và không dùng chuỗi path chưa kiểm tra làm đường dẫn file.

Với API phức tạp, framework như Spring MVC hoặc JAX-RS có thể cung cấp router và cơ chế binding tham số rõ ràng hơn. Dù vậy, các framework này vẫn thường chạy trên Servlet container và chịu ảnh hưởng của context path cùng servlet mapping ở lớp bên dưới.

## 11. Checklist khi cấu hình đường dẫn

Trước khi deploy ứng dụng, hãy kiểm tra:

1. Tên WAR hoặc cấu hình deployment có tạo đúng context path mong muốn không?
2. Root context có được xử lý như chuỗi rỗng không?
3. URL pattern có tính tương đối với context, không chứa context path không?
4. Mapping exact, path, extension và default có xung đột hoặc bắt request ngoài dự kiến không?
5. Ứng dụng có hiểu đúng getServletPath() và getPathInfo() theo loại mapping không?
6. Tài nguyên tĩnh có còn được default servlet phục vụ không?
7. File nhạy cảm có được đặt trong WEB-INF hoặc vùng lưu trữ riêng không?
8. Code có dùng ServletContext.getResource*() thay vì giả định mọi resource đều là file trên filesystem không?
9. Proxy có rewrite path hoặc thêm prefix không?
10. Redirect và URL nội bộ có dựa trên context path thực tế không?
11. Path đầu vào có được chuẩn hóa và kiểm tra chống traversal không?
12. Log có đủ thông tin routing để điều tra 404 mà không làm lộ dữ liệu nhạy cảm không?

## 12. Kết luận

Context path xác định ứng dụng web trong Tomcat. Servlet mapping chọn servlet bên trong ứng dụng. Servlet path mô tả phần path được ánh xạ tới servlet, còn path info chứa phần đường dẫn bổ sung nếu mapping có phần dư. Các API getRequestURI(), getRequestURL() và getQueryString() cung cấp những góc nhìn khác nhau về URL mà client gửi tới.

Đường dẫn URL, đường dẫn nội bộ trong ServletContext và đường dẫn filesystem là ba khái niệm riêng. Dùng đúng API cho từng loại đường dẫn giúp ứng dụng hoạt động ổn định khi đổi tên WAR, đổi context path, chạy sau reverse proxy hoặc đóng gói thành WAR.

Khi định tuyến không như mong đợi, hãy lần lượt xác định path Tomcat nhận được, context được chọn, mapping được chọn và phần path còn lại. Đây là cách tiếp cận có hệ thống để xử lý các lỗi 404, mapping sai và tài nguyên tĩnh không truy cập được.

## Tài liệu tham khảo

- [Apache Tomcat 11 Documentation – Application Developer's Guide](https://tomcat.apache.org/tomcat-11.0-doc/appdev/): cấu trúc ứng dụng web, triển khai và phát triển ứng dụng cho Tomcat.
- [Apache Tomcat 11 Documentation – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): cấu hình Host, Context, Default Servlet và các thành phần liên quan.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): định nghĩa chuẩn về servlet mapping, request path, context và dispatching.
- [Jakarta Servlet API – HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletrequest): API đọc URL, context path, servlet path, path info và servlet mapping.

