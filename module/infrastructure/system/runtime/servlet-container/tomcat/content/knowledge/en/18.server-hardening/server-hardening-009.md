# Giảm rò rỉ thông tin trong trang lỗi và header

Khi một ứng dụng Java chạy trên Apache Tomcat gặp lỗi, HTTP response có thể vô tình tiết lộ tên và phiên bản máy chủ, tên framework, đường dẫn file trên hệ điều hành, stack trace, đoạn mã JSP, câu SQL, hostname nội bộ hoặc thông tin của dịch vụ phía sau. Những chi tiết này hữu ích cho kỹ sư điều tra sự cố nhưng không nên được gửi nguyên vẹn cho người dùng hoặc người quét Internet.

**Hardening trang lỗi và HTTP header** là quá trình giảm thông tin kỹ thuật không cần thiết trong response công khai, trong khi vẫn giữ đúng HTTP status, thông tin hướng dẫn người dùng và khả năng chẩn đoán ở phía server. Với Tomcat, cần làm ở nhiều lớp: `ErrorReportValve` ở Host, `Connector`, `DefaultServlet`, `web.xml`/Servlet/framework, reverse proxy/CDN và hệ thống logging.

Điều quan trọng: **ẩn tên hoặc phiên bản Tomcat không thay thế việc vá lỗ hổng**. Mục tiêu ở đây là giảm bề mặt lộ thông tin, không tạo cảm giác an toàn giả. Bài học thuộc chương *Bảo vệ máy chủ* của module vận hành Apache Tomcat, dùng ví dụ cho Tomcat 11.0.x và chỉ rõ chỗ cần kiểm tra lại khi dùng nhánh khác.

## 1. Tại sao trang lỗi và header có thể làm lộ thông tin?

### 1.1. Các dấu hiệu giúp nhận diện hệ thống

Một response lỗi không được xử lý có thể chứa:

- Banner như `Apache Tomcat/11.0.x` trong trang HTML.
- Tên Java class và package, ví dụ `com.example.orders.OrderServlet`.
- Stack trace, số dòng source và đường dẫn đến JSP/Java file.
- Tên bảng, câu SQL, database driver hoặc JDBC connection URL.
- Đường dẫn tuyệt đối như `/srv/tomcat-orders/webapps/...` hoặc ổ đĩa Windows.
- Hostname, địa chỉ IP hoặc cổng nội bộ phía sau load balancer.
- Giá trị header debug, build number, runtime/framework version.
- Dữ liệu request: session ID, token, cookie, tài khoản, email, hoặc payload lỗi.

Các chi tiết như loại database, đường dẫn mã nguồn và cấu hình triển khai có thể hỗ trợ kẻ tấn công tìm thêm điểm yếu. Đồng thời, log lỗi kỹ thuật đầy đủ **vẫn có giá trị** nếu được giữ ở hệ thống nội bộ với phân quyền, lọc dữ liệu nhạy cảm và thời hạn lưu trữ phù hợp.

### 1.2. Ba nhóm rò rỉ chính

| Nhóm | Ví dụ | Vì sao cần xử lý |
|---|---|---|
| **Response body** | Trang 500 chứa stack trace, SQL error, tên Servlet/JSP | Bộc lộ thiết kế và dữ liệu nội bộ |
| **Response headers** | `Server`, `X-Powered-By`, `X-App-Version`, `Location` có hostname nội bộ | Bộc lộ công nghệ, topology hoặc cấu hình |
| **Response do lớp khác tạo** | Trang 502 của Nginx, lỗi CDN, JSON lỗi từ gateway | Hardening Tomcat không kiểm soát được nội dung này |

Ngoài ra còn có **rò rỉ qua sự khác biệt hành vi**: ví dụ endpoint trả thông điệp khác nhau cho “user không tồn tại” và “password sai” có thể giúp liệt kê tài khoản. Không chỉ tìm tên phiên bản Tomcat; cần kiểm tra cả thông tin nghiệp vụ.

### 1.3. Mục tiêu tối thiểu của một response an toàn

Với một lỗi server không mong đợi:

- Client nhận đúng mã lỗi, thường `500`, và thông điệp chung.
- Không nhận stack trace, private path, SQL query hoặc credential.
- Có thể nhận **mã tương quan** do server sinh, không nhạy cảm, để hỗ trợ tra cứu.
- Server log/tracing lưu exception và context kỹ thuật cần thiết, có lọc secret.
- Các lỗi phân loại rõ ràng như `400`, `401`, `403`, `404`, `429`, `503` vẫn giữ ý nghĩa đúng.
- Header phản ánh đúng giao thức; chỉ loại thông tin không cần thiết, không phá cơ chế bảo mật hoặc caching.

## 2. Lớp nào thật sự tạo response?

### 2.1. Một request có thể gặp lỗi ở nhiều tầng

```mermaid
flowchart TD
    C[Browser / API client] --> CDN[CDN / WAF / LB]
    CDN --> P[Reverse proxy]
    P --> T[Tomcat Connector]
    T --> H[Tomcat Host / ErrorReportValve]
    H --> A[Filter / Servlet / Framework]
    A --> D[Database hoặc downstream API]
    D -.->|Dependency error| A
    A -.->|Unhandled exception| H
    T -.->|Malformed HTTP / protocol error| C
    H -.->|Container error response| P
    P -.->|502/504 từ proxy| C
```

Một lỗi có thể xuất phát ở:

1. **Edge/CDN:** chặn request, lỗi TLS hoặc request quá lớn.
2. **Reverse proxy:** timeout upstream, upstream đóng connection, lỗi gateway.
3. **Tomcat Connector:** request line/header không hợp lệ, protocol-level rejection.
4. **Host/Context:** không tìm thấy ứng dụng hoặc lỗi khi tạo Context.
5. **Servlet/JSP/framework:** exception, lỗi validation, authorization.
6. **Dependency:** database hoặc HTTP API trả lỗi rồi ứng dụng chuyển thành response.

Nếu chỉ viết trang lỗi trong `WEB-INF/web.xml`, nó không bảo đảm xử lý lỗi được tạo **trước khi** request vào web application hay lỗi do proxy tạo.

### 2.2. Lớp chịu trách nhiệm và phạm vi

| Thành phần | Kiểm soát | Không tự kiểm soát |
|---|---|---|
| `ErrorReportValve` | Trang báo lỗi mặc định do Tomcat xử lý tại Host | JSON do Controller tự viết; error page do proxy sinh |
| `Connector` | Một số HTTP response headers như `Server` và `X-Powered-By` | Header của CDN/edge; lỗi nghiệp vụ tự render |
| `DefaultServlet` | Directory listing/static resource behavior | Exception body của ứng dụng tùy biến |
| `web.xml` / Servlet / framework | Trang lỗi hoặc API error của **Context** đó | Request bị từ chối trước khi Context được chọn |
| Nginx / gateway | Server banner và lỗi của tầng proxy; có thể thêm/lọc header | Stack trace đã nằm trong body ứng dụng nếu không intercept/chặn |
| Logging/APM | Dữ liệu điều tra nội bộ | Không tự ngăn client thấy thông điệp lỗi |

**Nguyên tắc:** xử lý thông tin lỗi ở đúng nơi nó được tạo, và kiểm tra kết quả tại URL bên ngoài nơi người dùng thực sự truy cập.

## 3. Tomcat `ErrorReportValve` và thông tin mặc định

### 3.1. Vai trò của ErrorReportValve

Apache Tomcat có `org.apache.catalina.valves.ErrorReportValve` để tạo trang HTML báo lỗi khi response lỗi chưa được ứng dụng xử lý theo cách khác. Trong Tomcat 11.0.29, tài liệu mô tả các thuộc tính:

| Thuộc tính | Mặc định | Ý nghĩa |
|---|---|---|
| `showReport` | `true` | Có thể trình bày custom error message và/hoặc stack trace |
| `showServerInfo` | `true` | Có thể trình bày thông tin phiên bản Tomcat |
| `errorCode.nnn` | Không chỉ định | Dùng file HTML UTF-8 cho một HTTP status code |
| `errorCode.0` | Không chỉ định | File HTML fallback khi chưa có mapping cụ thể |
| `exceptionType.fullyQualifiedClassName` | Không chỉ định | Trang riêng cho loại exception tương ứng |

Theo **Tomcat Security Considerations**, `ErrorReportValve` mặc định có thể hiển thị stack trace, thậm chí một phần nội dung JSP liên quan đến lỗi. Đó là lý do cần cấu hình tường minh khi đưa ứng dụng lên Internet.

### 3.2. Cấu hình bảo mật cơ bản tại Host

Đặt `Valve` bên trong đúng `Host` của `$CATALINA_BASE/conf/server.xml`:

```xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      autoDeploy="false">

    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false" />

</Host>
```

Đây là **đoạn cấu hình minh họa Host**, không phải `server.xml` hoàn chỉnh. Khi áp dụng, giữ lại các cấu hình Host cần thiết như `AccessLogValve` và thành phần hiện có; không thay cả Host chỉ để sao chép ví dụ.

Hiệu quả:

- `showReport="false"`: Tomcat không đưa nội dung report/stack trace của handler này ra response HTML.
- `showServerInfo="false"`: Tomcat không hiển thị thông tin server trong trang lỗi do handler này tạo.
- Nếu hai thuộc tính đều false và không có custom error page, tài liệu Tomcat ghi chú phần phản hồi của handler chỉ còn HTTP status code.

**Giới hạn:** đây là biện pháp cho trang lỗi do ErrorReportValve tạo, không có nghĩa mọi response ở mọi tầng không còn rò rỉ.

### 3.3. Không đặt hai ErrorReportValve cạnh nhau

Mỗi Host cần có một chính sách báo lỗi rõ ràng. Nếu một Host đã cấu hình custom error valve hoặc `errorReportValveClass`, không thêm handler khác mà chưa hiểu cách Tomcat khởi tạo default valve và sắp xếp pipeline.

Cần kiểm tra cấu hình thực tế sau restart:

- Host nào đang phục vụ domain công khai?
- ErrorReportValve có được nạp thành công không?
- Mỗi Host có một cơ chế fallback mong muốn không?
- Có framework hoặc servlet riêng ghi response body khác với Valve không?
- Khi Host không tìm được Context, phản hồi có phù hợp không?

### 3.4. `showServerInfo` không phải xóa `Server` header

Hai khái niệm dễ bị nhầm:

- `ErrorReportValve.showServerInfo`: kiểm soát **thông tin phiên bản trong nội dung trang lỗi**.
- `Connector.server` và `serverRemoveAppProvidedValues`: kiểm soát **HTTP `Server` header**.

Đặt `showServerInfo=false` **không đồng nghĩa** header `Server` bị gỡ. Ngược lại, xóa HTTP `Server` header không tự xóa footer có “Apache Tomcat” trong trang HTML.

Cần kiểm tra **body và header độc lập**.

## 4. Trang lỗi tĩnh được Tomcat quản lý

### 4.1. Khi cần trang lỗi nhất quán toàn Host

Một số lỗi được phát sinh ngoài phạm vi ứng dụng, ví dụ không map được Context hoặc không có app-specific error page. Có thể chỉ định trang HTML UTF-8 chung cho ErrorReportValve:

```xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false"
        errorCode.404="conf/errors/404.html"
        errorCode.500="conf/errors/500.html"
        errorCode.0="conf/errors/generic.html" />
</Host>
```

Trong cấu hình này, đường dẫn tương đối được hiểu theo `$CATALINA_BASE`. Các file là **file HTML tĩnh** do operator cấp trước, không phải đường URL của webapp.

File `conf/errors/generic.html` có thể chứa:

```html
<!doctype html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <title>Không thể xử lý yêu cầu</title>
</head>
<body>
    <h1>Không thể xử lý yêu cầu</h1>
    <p>Vui lòng thử lại sau hoặc liên hệ bộ phận hỗ trợ.</p>
</body>
</html>
```

Trang cố định không chứa exception message, tên class, đường dẫn máy chủ hoặc dữ liệu request. Việc đưa file vào `conf/errors` chỉ là ví dụ cấu trúc; cần cấp quyền phù hợp cho account chạy Tomcat.

### 4.2. Giữ HTTP status đúng

Trang lỗi tùy biến nên giữ mã HTTP của tình huống ban đầu. Không dùng redirect 302 về `/error` rồi trả 200 khiến hệ thống giám sát, client hoặc cache hiểu rằng request thành công.

Ví dụ kỳ vọng:

| Trường hợp | Status | Nội dung công khai |
|---|---:|---|
| URL không tồn tại | `404` | Trang “Không tìm thấy” |
| Servlet có exception chưa xử lý | `500` | Trang “Có lỗi xảy ra” |
| Service tạm thời không đáp ứng | `503` | Thông điệp tạm thời, có thể thêm `Retry-After` theo chính sách |
| Người dùng thiếu quyền | `403` | Thông điệp không có chi tiết policy nội bộ |

Không trả 404 cho mọi lỗi nếu điều đó làm mất ngữ nghĩa nghiệp vụ hoặc che giấu sự cố production.

### 4.3. Khi custom error page không tìm thấy

Theo tài liệu Tomcat 11, nếu `errorCode.nnn` hoặc `errorCode.0` không tìm thấy file phù hợp, ErrorReportValve có thể fallback sang cách tạo response mặc định. Vì thế, nên vẫn giữ `showReport=false` và `showServerInfo=false` để fallback không làm lộ thông tin.

Kiểm thử trường hợp file lỗi bị xóa, sai ACL hoặc đường dẫn tương đối được giải thích khác dự kiến.

### 4.4. Không đóng gói trang lỗi cấp Host vào một WAR

Nếu trang 404 của Host nằm hoàn toàn trong ứng dụng `/orders`, khi `/orders` undeploy hoặc không startup được, handler cấp Host có thể không truy cập được trang đó.

Tách file lỗi cấp Host ở nguồn hạ tầng Tomcat/instance và quản lý chúng bằng config management. Trang lỗi đặc thù của ứng dụng có thể sống trong WAR riêng và được xử lý qua `web.xml`/framework.

## 5. JSON và Proxy Error Report Valve

### 5.1. `JsonErrorReportValve`

Tomcat 11 có `org.apache.catalina.valves.JsonErrorReportValve` để tạo response lỗi JSON ở lớp Host. Có thể chọn implementation qua thuộc tính `errorReportValveClass` của `Host`; khi cần chỉnh `showReport`, dùng cấu hình Valve phù hợp như tài liệu Host/Valve mô tả.

Các điểm cần hiểu:

- JSON ErrorReportValve **không có cùng tập thuộc tính với HTML ErrorReportValve**.
- `showReport` mặc định là `true`, nên cần đặt false nếu muốn loại message/description/stack.
- Khi `showReport=false`, response JSON từ handler này chỉ còn thông tin status code theo tài liệu.
- Nó không tự áp dụng business error contract, localization hoặc correlation ID của API.

Đừng giả định chọn một handler JSON cấp Host đồng nghĩa mọi Controller đã tự trả về cùng một JSON schema. Các API endpoint thường cần một exception handler riêng ở ứng dụng.

### 5.2. `ProxyErrorReportValve`

Tomcat còn có `ProxyErrorReportValve` để điều hướng hoặc proxy lỗi sang nơi khác. Cần đặc biệt cẩn trọng:

- `useRedirect=true` có thể gửi thông tin lỗi trong query parameters của redirect URL.
- `showReport=true` có thể đưa message hoặc chi tiết lỗi vào tham số.
- Với error proxy từ remote service, có khả năng fallback khi remote error handler không sẵn sàng.
- URL error handler và log của proxy cần được bảo vệ khỏi thông tin nhạy cảm.

Nếu dùng cơ chế này, đặt `showReport=false` và kiểm tra cả redirect URL, response body và fallback. Không chuyển exception/stack trace qua query string; query string có thể được ghi vào access log, browser history và hệ thống giám sát.

### 5.3. Chọn phương án theo nhu cầu

| Cơ chế | Phạm vi | Ưu điểm | Hạn chế |
|---|---|---|---|
| ErrorReportValve mặc định đã harden | Host/Tomcat fallback | Đơn giản, ít nội dung công khai | Không phải error UX đầy đủ |
| Static `errorCode.nnn` | Host | Trang đẹp, nhất quán khi app lỗi | Không có dữ liệu động/correlation ID theo request |
| JsonErrorReportValve | Host | JSON cho lỗi do handler tạo | Khác error contract của app |
| `<error-page>` trong `web.xml` | Một Context | Trang lỗi ứng dụng riêng | Không xử lý mọi lỗi trước Context |
| Global exception handler trong framework | API/application | Kiểm soát validation, JSON schema, correlation | Cần xử lý mọi exception path và status |
| Gateway/proxy error page | Public edge | Bao phủ 502/504 khi backend chết | Phải tránh thay status hoặc che mọi body API ngoài ý muốn |

Một hệ thống production thường dùng **nhiều cơ chế bổ trợ** thay vì chỉ một cấu hình duy nhất.

## 6. Trang lỗi của Servlet và `web.xml`

### 6.1. Cấu hình `<error-page>`

Jakarta Servlet cho phép định nghĩa trang lỗi cho HTTP status code và exception class. Ví dụ cấu hình bên trong một deployment descriptor hợp lệ:

```xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/errors/404.jsp</location>
</error-page>

<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Throwable</exception-type>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>
```

Đặt JSP lỗi dưới `WEB-INF` để người dùng không gọi trực tiếp view nội bộ. JSP nên là một template **tĩnh hoặc chỉ nhận dữ liệu đã được kiểm soát**, không tự in:

```jsp
<%-- Ví dụ KHÔNG an toàn, không dùng trong production --%>
<%= exception %>
<%= request.getAttribute("jakarta.servlet.error.message") %>
```

In exception trực tiếp có thể đưa tên class, stack trace, SQL message hoặc dữ liệu người dùng ra client.

### 6.2. `sendError` khác `setStatus`

Theo Servlet specification:

- `response.sendError(status)` báo tình trạng lỗi cho container; các mapping `<error-page>` phù hợp có thể được dùng.
- `response.setStatus(status)` chỉ đặt status; nó không nhất thiết kích hoạt xử lý trang lỗi giống `sendError`.
- Nếu response đã **committed**, ứng dụng có thể không thay được body/header; `sendError` có thể ném `IllegalStateException`.

Ví dụ:

```java
if (order == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
```

Không gọi `sendError` sau khi đã flush phần HTML nhạy cảm. Với streaming/SSE/download, cần dự tính thất bại trước khi commit response hoặc có cách xử lý gián đoạn riêng.

### 6.3. Exception handler của ứng dụng nên che chi tiết

Một Servlet có thể đăng ký làm đích trang lỗi:

```xml
<servlet>
    <servlet-name>SafeErrorServlet</servlet-name>
    <servlet-class>com.example.orders.SafeErrorServlet</servlet-class>
</servlet>
<servlet-mapping>
    <servlet-name>SafeErrorServlet</servlet-name>
    <url-pattern>/internal-error-handler</url-pattern>
</servlet-mapping>

<error-page>
    <error-code>500</error-code>
    <location>/internal-error-handler</location>
</error-page>

<error-page>
    <exception-type>java.lang.Throwable</exception-type>
    <location>/internal-error-handler</location>
</error-page>
```

Đoạn trên chưa phải file `web.xml` hoàn chỉnh. URL error handler là route có thể bị request trực tiếp nếu không hạn chế; mã trong handler phải an toàn cả khi thiếu các `jakarta.servlet.error.*` attributes. Có thể bổ sung filter/constraint để chỉ cho dispatch lỗi phù hợp theo thiết kế.

### 6.4. Ví dụ Servlet tạo response JSON an toàn

Ví dụ API cần trả lỗi dạng Problem Details tối giản:

```java
import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;

public final class SafeErrorServlet extends HttpServlet {
    @Override
    protected void service(HttpServletRequest request,
                           HttpServletResponse response)
            throws IOException {

        Object statusAttribute =
                request.getAttribute(RequestDispatcher.ERROR_STATUS_CODE);

        int status = statusAttribute instanceof Integer
                ? (Integer) statusAttribute
                : HttpServletResponse.SC_INTERNAL_SERVER_ERROR;

        if (status < 400 || status > 599) {
            status = HttpServletResponse.SC_INTERNAL_SERVER_ERROR;
        }

        String requestId = UUID.randomUUID().toString();

        // Không đọc getMessage() hoặc stack trace để gửi ra client.
        // Exception đầy đủ nên được ghi ở logging layer nội bộ,
        // gắn cùng correlation ID và tuân thủ chính sách lọc secret.

        response.setStatus(status);
        response.setContentType("application/problem+json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Content-Type-Options", "nosniff");

        String title = status == 404
                ? "Not Found" : "Request failed";

        // Chỉ ghép giá trị kiểm soát từ server; trong hệ thống thật
        // nên dùng JSON serializer thay vì tự ghép input từ client.
        response.getWriter().write(
                "{\"type\":\"about:blank\","
                + "\"title\":\"" + title + "\","
                + "\"status\":" + status + ","
                + "\"requestId\":\"" + requestId + "\"}");
    }
}
```

Đây là ví dụ độc lập để giải thích cơ chế; `UUID` trong handler không tự có liên hệ với log nếu logging không dùng cùng ID. Trong production, nên sinh **correlation ID từ đầu request** và truyền vào logger/trace, rồi chỉ đưa một mã hợp lệ, không chứa PII, vào response.

**Cẩn thận:** một error handler được gọi sau lỗi đăng nhập không nên xóa nhầm header `WWW-Authenticate`; một handler dùng chung phải tôn trọng HTTP status và header nghiệp vụ thích hợp.

### 6.5. Logging exception cần làm ở nơi riêng

Không chỉ ghi log trong Servlet tạo trang lỗi, vì:

- Exception có thể đã được framework/container log.
- Error handler có thể không chạy nếu lỗi xảy ra trước Context.
- Request có thể bị commit trước khi handler chạy.
- Việc log lại toàn bộ exception nhiều lần làm tăng nhiễu và dung lượng lưu trữ.

Thiết kế logging tập trung có correlation ID và phân loại severity, đồng thời tránh duplicate stack trace không cần thiết.

## 7. Header `Server` của Tomcat Connector

### 7.1. Mặc định Tomcat 11 có thể không gửi `Server`

Theo HTTP Connector Configuration Reference của Tomcat 11:

- `server`: nếu được cấu hình, giá trị này **ghi đè** `Server` header do web application đặt.
- Nếu `server` không được cấu hình, Tomcat dùng giá trị do ứng dụng đặt, **nếu có**.
- Nếu ứng dụng không đặt và `server` không được cấu hình, **không có `Server` header**.
- `serverRemoveAppProvidedValues`: nếu true và `server` không được đặt, giá trị `Server` do ứng dụng cung cấp bị loại khỏi response; mặc định false.

Không sao chép bài hướng dẫn Tomcat đời cũ cho rằng **mọi bản Tomcat luôn gửi banner `Apache-Coyote/1.1`**. Hành vi thực tế phụ thuộc phiên bản và các lớp phía trước.

### 7.2. Cấu hình chặn `Server` do ứng dụng tự đặt

Ví dụ HTTP Connector NIO:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    xpoweredBy="false"
    serverRemoveAppProvidedValues="true" />
```

Trong ví dụ, ta **không** cấu hình `server` và yêu cầu loại bỏ `Server` header được ứng dụng cung cấp. Nếu một proxy nằm phía trước, proxy có thể tự phát header `Server` của **chính proxy**; cách cấu hình ở Tomcat không can thiệp được chuyện đó.

Không đặt `server="Apache Tomcat/11.0.29"` hoặc banner phiên bản thật trong production chỉ để dễ kiểm tra node.

### 7.3. `server="..."` không phải cách xóa header

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    server="WebServer"
    serverRemoveAppProvidedValues="true" />
```

Khi `server` được đặt, Tomcat có thể phát giá trị `WebServer` vào `Server` header. Theo docs, thuộc tính `serverRemoveAppProvidedValues` lúc đó **không còn tác dụng thực tế** vì `server` đã override.

Đổi sang banner chung chỉ là **ẩn bớt thông tin**, không xóa header. Tránh tạo cảm giác đã xóa sạch footprint; headers và body từ proxy/framework vẫn có thể nhận diện stack.

### 7.4. Phân biệt banner từ Tomcat và Nginx

Giả sử `curl -I https://example.test` trả:

```http
HTTP/2 200
server: nginx
content-type: text/html
```

Điều này không chứng minh Tomcat đã phát `Server: nginx`. Có thể Nginx đang tự thêm header. Muốn xác định nguồn phát:

1. Kiểm tra URL public qua CDN/proxy.
2. Kiểm tra HTTP backend Tomcat trên mạng staging nội bộ.
3. So sánh header và lỗi ở từng hop.
4. Xác định HTTP response body do ai tạo khi 404/500/502 xảy ra.

Không mở Connector backend ra Internet chỉ để thử header; dùng mạng quản trị đã giới hạn.

## 8. Header `X-Powered-By` và header debug khác

### 8.1. `xpoweredBy` của Tomcat

Thuộc tính `xpoweredBy` của Connector quảng bá hỗ trợ Servlet specification nếu bật. Tomcat 11 đặt giá trị mặc định `false`.

Ví dụ:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           xpoweredBy="false" />
```

Đặt `xpoweredBy=false` không đảm bảo không có bất kỳ header `X-Powered-By` nào, vì ứng dụng/framework/reverse proxy vẫn có thể tự thêm một header cùng tên. Cần rà tất cả thành phần.

### 8.2. Các header nên kiểm tra theo nguồn phát

| Header | Khi nào đáng lo? | Hành động |
|---|---|---|
| `Server` | Phát tên/phiên bản server không cần thiết | Xác định nguồn: Tomcat, proxy, CDN |
| `X-Powered-By` | Bộc lộ Servlet/framework/platform | Tắt ở Connector và framework nếu không cần |
| `X-App-Version` / `X-Build-Id` | Lộ commit/version nội bộ | Chuyển sang log/metric nội bộ hoặc endpoint có auth |
| `X-Debug` / `X-Exception` | Lộ trạng thái code hoặc lỗi | Xóa khỏi public response; sửa handler tạo header |
| `X-Backend-Node` / `X-Upstream` | Lộ hostname/IP/topology | Không gửi public; giữ ở tracing nội bộ nếu cần |
| `X-Trace-Id` / `X-Request-Id` | Mã tương quan, thường không bí mật | Có thể giữ nếu ID không chứa PII hoặc token |
| `Location` | Redirect tới hostname/port nội bộ | Cấu hình proxy-aware URL generation |
| `Set-Cookie` | Lộ session token qua logs hoặc flags yếu | `Secure`, `HttpOnly`, `SameSite` và kiểm soát log |
| `Via` | Có thể cho thấy một proxy hop | Đánh giá theo yêu cầu protocol/vận hành; không xóa mù quáng |

Không phải header nào tiết lộ một chút thông tin kỹ thuật cũng là lỗ hổng. Ví dụ `Via` có vai trò trong cơ chế HTTP proxy; thay đổi nó cần tuân thủ giao thức. Tập trung vào thông tin **không cần thiết hoặc nhạy cảm**, không tối đa hóa số header bị xóa.

### 8.3. Không xóa header thiết yếu chỉ để “sạch”

Những header như `Content-Type`, `Content-Length`, `Content-Encoding`, `Cache-Control`, `Vary`, `WWW-Authenticate`, `Retry-After` và `Set-Cookie` có thể cần thiết cho hoạt động đúng của client.

Ví dụ:

- Xóa `WWW-Authenticate` khỏi response 401 BASIC có thể làm hỏng login flow.
- Xóa `Content-Type` khiến browser đoán kiểu nội dung.
- Xóa `Vary` không đúng cách có thể gây lỗi cache giữa các client.
- Xóa `Cache-Control` có thể khiến nội dung riêng tư bị lưu cache không mong muốn.

Hardening đúng là **giảm rò rỉ mà giữ tính đúng đắn của HTTP**.

### 8.4. Header rò rỉ không chỉ có ở response 200

Kiểm tra 301/302 redirect, 400 parsing error, 401, 403, 404, 405, 413, 429, 500, 502, 503 và 504. Một filter/framework có thể chỉ thêm/xóa header trên luồng thành công mà bỏ qua error dispatch.

Khi stream/download/Servlet async gặp lỗi, response có thể đã commit; logic thêm/xóa header quá muộn sẽ không có tác dụng. Phải bố trí middleware/filter đúng thời điểm.

## 9. Bảo vệ directory listing và trang hệ thống mặc định

### 9.1. `DefaultServlet` cũng có thể hiện server version

Tomcat DefaultServlet quản lý static resource và có thể tạo directory listing. Trong Tomcat 11:

- `listings=false` là mặc định.
- `showServerInfo=true` là mặc định **khi directory listing được bật**.
- `debug=0` là mặc định.

Nếu một ứng dụng cần directory listing, không nên để footer/version information xuất hiện công khai:

```xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>showServerInfo</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>debug</param-name>
        <param-value>0</param-value>
    </init-param>
</servlet>
```

Đây chỉ là phần định nghĩa servlet minh họa, chưa bao gồm servlet mapping và toàn bộ descriptor; không cần override nếu global `conf/web.xml` đã bảo đảm không có listing. Với cấu hình Tomcat-specific có thể dùng `/WEB-INF/tomcat-web.xml`.

### 9.2. Tắt listing chưa đủ bảo vệ file

Nếu `/public/backup.sql` tồn tại trong webroot, `listings=false` không ngăn client tải file bằng URL trực tiếp. Do đó:

- Đặt backup, file config, secret và log ngoài document root.
- Không mount cả thư mục `CATALINA_BASE` làm public resource.
- Tránh dùng proxy `alias` trỏ vào `webapps` hoặc thư mục dự án rộng.
- Kiểm tra `META-INF/resources` của JAR vì có thể phục vụ asset công khai theo Servlet spec.
- Không cho endpoint download đọc path tùy ý từ client.

### 9.3. Gỡ ứng dụng mặc định không cần dùng

Theo Tomcat Security Considerations:

- `ROOT` và `docs` mặc định có thể lộ phiên bản trong nội dung.
- `examples` nên được gỡ khỏi môi trường nhạy cảm.
- `manager` và `host-manager` cần bị loại bỏ hoặc chỉ truy cập từ mạng quản trị, có phân quyền mạnh.

Trang index mặc định xuất hiện khi client gọi IP hoặc hostname chưa cấu hình là một nguồn rò rỉ dễ bị bỏ sót. Không chỉ test context path của ứng dụng chính.

## 10. `HttpHeaderSecurityFilter` và các header tăng bảo vệ

### 10.1. Header bảo mật không trực tiếp xóa banner

Tomcat có `org.apache.catalina.filters.HttpHeaderSecurityFilter` giúp thêm các header:

- `Strict-Transport-Security` (HSTS).
- `X-Frame-Options` để giảm clickjacking.
- `X-Content-Type-Options: nosniff` để hạn chế MIME sniffing.

Các header này **không thay thế** việc tắt stack trace trong trang lỗi hay xóa `Server`/`X-Powered-By`. Chúng là lớp phòng vệ riêng, quan trọng khi công khai web application.

### 10.2. Ví dụ cấu hình Filter trong ứng dụng

```xml
<filter>
    <filter-name>httpHeaderSecurity</filter-name>
    <filter-class>org.apache.catalina.filters.HttpHeaderSecurityFilter</filter-class>
    <init-param>
        <param-name>hstsEnabled</param-name>
        <param-value>true</param-value>
    </init-param>
    <init-param>
        <param-name>hstsMaxAgeSeconds</param-name>
        <param-value>31536000</param-value>
    </init-param>
    <init-param>
        <param-name>antiClickJackingOption</param-name>
        <param-value>DENY</param-value>
    </init-param>
    <init-param>
        <param-name>blockContentTypeSniffingEnabled</param-name>
        <param-value>true</param-value>
    </init-param>
</filter>
<filter-mapping>
    <filter-name>httpHeaderSecurity</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
```

Đây là phần tử bên trong một `web.xml` hợp lệ. Tùy ứng dụng, `DENY` có thể chặn iframe hợp pháp; dùng `SAMEORIGIN` hoặc CSP `frame-ancestors` phù hợp khi có yêu cầu nhúng hợp pháp.

### 10.3. Đặt HSTS ở nơi hiểu được kết nối HTTPS bên ngoài

Filter chỉ thêm HSTS cho request được container nhìn nhận là secure. Nếu TLS terminate ở reverse proxy nhưng Tomcat thấy backend HTTP, cần cấu hình nhận diện HTTPS thật từ proxy **đáng tin cậy** hoặc đặt HSTS ở edge.

Không tin trực tiếp header như `X-Forwarded-Proto` do client Internet gửi nếu không có chính sách trusted proxies. Proxy phải ghi đè/chuẩn hóa header từ bên ngoài.

Không bật `includeSubDomains`/`preload` mà chưa kiểm kê mọi subdomain và khả năng phục vụ HTTPS, vì chính sách đó có thể khó rollback trên browser.

### 10.4. CSP, Referrer-Policy và cookie policy

Ngoài filter tích hợp, ứng dụng/proxy có thể đặt:

- `Content-Security-Policy`: giới hạn nguồn script/style/frame theo ứng dụng.
- `Referrer-Policy`: giới hạn dữ liệu URL bị gửi qua Referer.
- `Permissions-Policy`: giới hạn một số browser feature.
- `Cache-Control: no-store` cho response nhạy cảm.
- `Set-Cookie` với `Secure`, `HttpOnly`, `SameSite` theo use case.

Các header này cần thiết kế từ thực tế frontend. Không đặt CSP quá rộng chỉ để “có header”; không copy một chính sách `default-src *` rồi kỳ vọng hiệu quả.

## 11. Reverse proxy, Nginx và các header khác nguồn

### 11.1. Proxy có banner riêng

Ngay cả khi Tomcat không trả `Server`, Nginx có thể trả:

```http
Server: nginx/1.xx.x
```

Nginx có directive:

```nginx
server {
    listen 443 ssl;
    server_name orders.example.test;

    server_tokens off;

    location / {
        proxy_pass http://tomcat_backend;
    }
}
```

`server_tokens off` giúp **ẩn version Nginx** trong `Server` header và error page của Nginx. Nó **không nhất thiết xóa hoàn toàn `Server` header**; bản open-source thông thường có thể vẫn hiện `Server: nginx`.

Không khẳng định đã loại sạch banner bằng directive này. Nếu tổ chức cần chính sách header khác, kiểm tra khả năng được hỗ trợ bởi phiên bản/distribution proxy thay vì dùng hack chưa được bảo trì.

### 11.2. Header app và header proxy phải xử lý riêng

Ví dụ nếu ứng dụng backend thêm `X-Powered-By`, cấu hình Nginx có thể ẩn header đó khỏi response proxied:

```nginx
location / {
    proxy_pass http://tomcat_backend;
    proxy_hide_header X-Powered-By;
}
```

Điều này chỉ áp dụng đúng context và response được Nginx proxy; nó không xóa nội dung trong body, không chặn framework viết header khác, và không xử lý lỗi do CDN ở phía trước tạo.

### 11.3. Proxy-generated error page

Nếu Nginx không kết nối được Tomcat, response 502/504 có thể do chính Nginx tạo. Khi đó:

- Cấu hình `ErrorReportValve` trên Tomcat không có tác dụng.
- Ứng dụng `web.xml` cũng không có cơ hội xử lý.
- Trang proxy phải có thông điệp chung, không tiết lộ upstream hostname, port, đường dẫn hoặc stack.
- HTTP status phải giữ đúng semantics; metric và access log vẫn phải ghi lỗi.

Có thể dùng Nginx `error_page` và trang tĩnh do proxy quản lý, nhưng kiểm thử response code/content-type và cách proxy có thể intercept lỗi backend.

### 11.4. Thận trọng với `proxy_intercept_errors`

Khi bật `proxy_intercept_errors on`, Nginx có thể chuyển các upstream response lỗi sang error_page do proxy cấu hình. Điều này có thể:

- Che mất API error body hữu ích nhưng đã được sanitize.
- Làm response JSON biến thành HTML ngoài dự kiến.
- Gây khó debug nếu header hoặc status thay đổi.
- Che mất correlation ID mà ứng dụng đã đưa vào response.

Với API, cần quyết định rõ lớp nào sở hữu error contract; không bật intercept toàn bộ lỗi một cách thiếu phân biệt.

### 11.5. Redirect làm lộ hostname nội bộ

Một ứng dụng hoặc Tomcat có thể tạo redirect tuyệt đối dựa trên request scheme/host/port. Nếu không cấu hình proxy support đúng, client có thể thấy:

```http
Location: http://10.1.2.3:8080/orders/login
```

Cần kiểm tra `proxyName`/`proxyPort`/`scheme`/`secure` hoặc `RemoteIpValve` theo mô hình TLS termination. Chỉ tin forwarded headers từ proxy tin cậy, không để client chọn tùy ý hostname trong redirect.

## 12. Logging và correlation ID: giữ khả năng chẩn đoán nội bộ

### 12.1. Không gửi stack trace cho client; vẫn cần log đủ

Một hệ thống được harden tốt cho client:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 38e7c7a5-93b2-4b7c-a971-6a2f32f4a5ce

{"title":"Request failed","status":500,
 "requestId":"38e7c7a5-93b2-4b7c-a971-6a2f32f4a5ce"}
```

Trong log nội bộ, cùng request ID có thể trỏ tới:

```text
timestamp=2026-11-28T12:00:00Z
requestId=38e7c7a5-93b2-4b7c-a971-6a2f32f4a5ce
service=orders
route=POST /orders
status=500
exceptionClass=java.sql.SQLException
message=Database operation failed
traceId=<internal-trace-id>
```

Mã trên chỉ minh họa format. Không đưa connection string chứa credential, SQL parameter nhạy cảm, cookie hoặc token vào log. Nếu cần stack trace để điều tra, lưu trong hệ thống logging hạn chế quyền truy cập.

### 12.2. Correlation ID phải an toàn

Nếu nhận `X-Request-Id` từ client:

- Kiểm tra charset, độ dài và format.
- Có thể tạo ID mới tại edge để tránh client chèn chuỗi rất dài hoặc ký tự điều khiển.
- Không coi ID là bằng chứng xác thực hay quyền.
- Không dùng username/email/session ID làm request ID.
- Ghi cùng ID ở proxy → Tomcat → dependency nếu telemetry hỗ trợ.

Điều này vừa giảm rò rỉ, vừa giữ khả năng ghép sự kiện nhiều tầng.

### 12.3. Đừng log toàn bộ header/cookie

Header dump đầy đủ có thể chứa:

- `Authorization: Bearer ...`.
- `Cookie: JSESSIONID=...`.
- API key trong custom headers.
- URL hoặc Referer có token.
- Thông tin người dùng trong forwarded headers.

Access log và APM nên dùng allowlist trường được phép ghi, redaction và retention rõ ràng. **Đẩy exception chi tiết vào log không có nghĩa được phép log mọi secret.**

### 12.4. Giảm lộ thông tin trong trang lỗi vẫn cần quan sát được lỗi

Theo dõi:

- Tỷ lệ `4xx` và `5xx` theo Context/version/route.
- Exception type (không đưa raw message vào metric label).
- Latency p95/p99 và timeout.
- Error budget / SLO.
- Correlation ID có thể tra cứu end-to-end.
- Số lỗi do Tomcat Host so với do proxy/CDN.
- Lỗi fallback của error handler hoặc mất template.

Khi vận hành, hạn chế phát raw stack trace vào response nhưng không tắt toàn bộ logging làm mất khả năng điều tra.

## 13. Những tình huống lỗi cần có chính sách riêng

### 13.1. Validation error (400/422)

Ví dụ một client gửi số lượng hàng hóa không hợp lệ. API có thể trả:

```json
{
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {"field": "quantity", "code": "must_be_positive"}
  ]
}
```

Thông tin như `field` và business code được cho phép có thể hữu ích. Không trả nguyên raw parser/SQL exception, cú pháp query hoặc danh sách validation rule nội bộ không cần thiết.

### 13.2. Authentication error (401)

Nếu user/password sai, trả thông điệp chung như “Không thể xác thực” thay vì xác định rõ user có tồn tại hay không. Khi dùng HTTP BASIC, giữ `WWW-Authenticate` theo chuẩn; với FORM có thể redirect tới trang login phù hợp.

Không ghi password đã nhập vào log lỗi.

### 13.3. Authorization error (403 hoặc 404 theo chính sách)

Đối với tài nguyên private, một số ứng dụng cố ý trả 404 để không tiết lộ sự tồn tại của object cho người không có quyền. Cần thiết kế nhất quán, tránh response body hoặc timing giúp phân biệt quá dễ.

Không dùng 403/404 để giấu **mọi** lỗi backend 500; điều đó có thể gây sai trạng thái client và mất dữ liệu.

### 13.4. Exception do database

Không trả nội dung như:

```text
SQLIntegrityConstraintViolationException:
duplicate key value violates unique constraint
"orders_user_id_idx" at /srv/orders/src/OrderRepository.java:91
```

Thay bằng mã lỗi nghiệp vụ thích hợp (ví dụ conflict nếu đúng semantics), giữ exception chi tiết trong log nội bộ.

### 13.5. Timeout, overload và 502/504

Tùy nơi phát lỗi:

- `503 Service Unavailable` thường phù hợp khi ứng dụng đang quá tải/tạm thời không sẵn sàng.
- `504 Gateway Timeout` thường do gateway/proxy chờ upstream quá lâu.
- `502 Bad Gateway` do gateway nhận response không hợp lệ/không kết nối được upstream.
- Timeout trong nghiệp vụ không mặc nhiên biến thành 504 nếu ứng dụng không đóng vai trò gateway.

Giữ mã status đúng để client có thể retry/backoff an toàn và hệ thống monitoring phân loại chính xác.

### 13.6. Stack trace khi JSP biên dịch lỗi

Jasper có thể tạo exception với vị trí JSP, mã đã biên dịch và stack. Đó là thông tin rất hữu ích trong staging nhưng không thích hợp trong response production. Cần dùng:

- JSP/view error handling trong ứng dụng.
- `ErrorReportValve.showReport=false` ở Host.
- Logging nội bộ và kiểm thử JSP trong pipeline trước deploy.
- Loại bỏ trang debug và sample application không cần thiết.

### 13.7. Error response sau khi body đã gửi một phần

Khi response đã commit, server có thể không thay toàn bộ body hoặc status. Vì vậy một file download/streaming API nên:

- Kiểm tra authorization và dependency trước khi bắt đầu ghi nếu có thể.
- Tránh in thông tin kỹ thuật vào stream sau khi phát sinh exception.
- Dừng/đóng stream an toàn khi không thể tạo error page.
- Ghi log sự cố và correlation ID ở server.

Không hứa rằng cấu hình một ErrorReportValve có thể “bọc” mọi loại exception đã phát sinh sau khi dữ liệu được gửi.

## 14. Bài kiểm thử HTTP header và error page

### 14.1. Kiểm thử trên staging do tổ chức quản lý

Tạo một ứng dụng lab với:

- `/health`: trả 200.
- `/missing`: trả 404.
- `/lab/throw`: ném exception **chỉ được bật trong staging có kiểm soát**.
- `/lab/send-error`: gọi `sendError(500)`.
- `/private`: yêu cầu authentication.
- Một route có khả năng trả 503 do overload giả lập.

Không tạo endpoint gây lỗi cố ý trên production. Nếu cần test production, dùng synthetic request an toàn và quan sát response lỗi có sẵn, không kích hoạt failure gây tải.

### 14.2. Xem status và headers

```bash
# In response headers (HEAD request); có thể khác GET ở một số app.
curl --silent --show-error --head \
  "https://staging.example.test/health"

# Dùng GET nhưng chỉ in headers, không tải body ra terminal.
curl --silent --show-error --dump-header - --output /dev/null \
  "https://staging.example.test/missing"

# Lặp lại với lỗi do ứng dụng tạo trong lab.
curl --silent --show-error --dump-header - --output /dev/null \
  "https://staging.example.test/lab/send-error"
```

Với response lỗi, kiểm tra cả `Server`, `X-Powered-By`, `Location`, `Cache-Control`, `Content-Type`, HSTS và cookie. Đừng chỉ sử dụng `curl -I` vì route có thể xử lý HEAD khác GET.

### 14.3. Kiểm tra body nhưng không công bố raw data

Trong staging, có thể tải body của response lỗi vào file kiểm thử bảo vệ quyền truy cập, sau đó scan các chuỗi:

```text
Apache Tomcat/
java.lang.
jakarta.servlet.
javax.servlet.
org.apache.catalina.
Stacktrace
Caused by:
SQLException
jdbc:
WEB-INF
/opt/
/srv/
C:\
```

Đây là **danh sách dấu hiệu**, không phải bằng chứng tự động cho mọi trường hợp: ứng dụng có thể chứa từ “Tomcat” trong tài liệu công khai hợp lệ. Khi gặp kết quả, kiểm tra nội dung thực tế và mức độ nhạy cảm.

Không đưa body có credential hoặc stack trace thật lên nền tảng bên ngoài để phân tích nếu chưa được phép.

### 14.4. So sánh Tomcat backend với public edge

Cần có ít nhất hai điểm nhìn:

| Điểm kiểm thử | Mục tiêu |
|---|---|
| Gọi trực tiếp Tomcat trên mạng staging nội bộ | Kiểm tra ErrorReportValve, Connector header và app error handling |
| Gọi qua hostname public/proxy staging | Kiểm tra Nginx/CDN header, error page, redirect và routing |
| Gọi hostname không map vào Host | Kiểm tra defaultHost và trang lỗi fallback |
| Khi app undeploy ở staging | Kiểm tra lỗi cấp Host, không phải web.xml của app |
| Khi upstream không sẵn sàng trong lab | Kiểm tra 502/504 do proxy tạo |

Không mở cổng backend ra Internet. Dùng runner nằm trong mạng nội bộ/được phép.

### 14.5. Kiểm thử nhiều status và nhiều kiểu response

| Tình huống | Kỳ vọng |
|---|---|
| 200 HTML | Không rò rỉ header debug; security headers đúng |
| 301/302 | `Location` không lộ hostname/port nội bộ |
| 400 parser/request invalid | Không hiển thị stack hoặc config nội bộ |
| 401 | Không liệt kê tài khoản; `WWW-Authenticate` đúng nếu BASIC |
| 403 | Không nêu chi tiết role/policy không cần thiết |
| 404 | Không hiện Tomcat version/footer từ handler |
| 405 | Không tiết lộ internal endpoint/debug |
| 429 | Không lộ quota của user khác; `Retry-After` đúng nếu áp dụng |
| 500 unhandled exception | Body chung; không stack trace/JSP source/SQL |
| 502/504 từ proxy | Error page của proxy an toàn, status đúng |
| HEAD/OPTIONS | Không phát header bất thường hoặc sai semantics |
| Streaming error | Không lộ exception sau response commit |

Nếu Content Security Policy, Cache-Control hoặc các security header bắt buộc vắng mặt trong error response, cần kiểm tra middleware/filter và cấu hình `add_header ... always` tại proxy phù hợp.

### 14.6. Test tự động trong pipeline

Một kiểm thử integration có thể:

1. Khởi động Tomcat staging với cấu hình production-equivalent.
2. Deploy WAR thử nghiệm.
3. Gửi request đến các endpoint lỗi đã chuẩn bị.
4. Assert status đúng, headers không có banner/metadata không mong muốn.
5. Assert response body không chứa dấu hiệu stack trace hay secret.
6. Gọi qua reverse proxy của môi trường.
7. Chạy test trên các Host, connector, version khác nhau nếu có.
8. Dừng pipeline nếu có regression.

Đừng chỉ assert absence `Server: Apache Tomcat`; bài toán rò rỉ còn gồm proxy, framework và response body.

## 15. Quy trình hardening một Tomcat instance

### Bước 1 — Kiểm kê đường đi của request

Vẽ topology:

```text
Browser -> CDN/WAF -> LB -> Nginx -> Tomcat Connector -> Servlet -> DB
```

Đánh dấu nơi TLS terminate, nơi tạo 502/504, Host/Context path, app framework và nơi có thể thêm HTTP headers.

### Bước 2 — Thu thập baseline có kiểm soát

Trên staging, lưu status/header và một số error response đã được loại secret. Ghi lại:

- Có hiện Tomcat version trong HTML 404/500 không?
- Có `Server`, `X-Powered-By` hay `X-Backend-*` không?
- Trang lỗi từ app có khác trang lỗi cấp Host không?
- Proxy có error page riêng không?
- Có redirect tới internal hostname không?

### Bước 3 — Harden ErrorReportValve

Trong đúng Host, đặt `showReport=false` và `showServerInfo=false`. Nếu cần trải nghiệm người dùng, cung cấp static error page an toàn với status đúng.

### Bước 4 — Harden Connector headers

Giữ `xpoweredBy=false`; cân nhắc `serverRemoveAppProvidedValues=true` và không cấu hình `server` nếu mục tiêu là không phát banner từ Tomcat/app.

Kiểm tra các Connector khác của instance nếu cùng có public traffic; đừng chỉ sửa Connector 8080 khi traffic thật đi qua 8443 hoặc Connector khác.

### Bước 5 — Harden ứng dụng

Định nghĩa `<error-page>` và global exception handler phù hợp framework. Giữ exception trong log nội bộ, gửi status/message chung và correlation ID an toàn cho client.

### Bước 6 — Harden DefaultServlet và ứng dụng mặc định

Giữ `listings=false`, tránh lộ `showServerInfo` khi có listing; loại bỏ `docs`, `examples`, Manager không cần thiết hoặc giới hạn truy cập đúng.

### Bước 7 — Harden reverse proxy

Giảm version banner, kiểm soát upstream header và error page 502/504. Bảo đảm header bảo mật xuất hiện trên error response và không có absolute redirect tới địa chỉ nội bộ.

### Bước 8 — Kiểm tra và rollout

Chạy lại ma trận test status/body/header trên staging. Triển khai bằng artifact/config version có thể rollback, đo 4xx/5xx/latency, không chỉ nhìn trang chính trả 200.

### Bước 9 — Theo dõi và kiểm toán

Thêm kiểm thử định kỳ cho các đường lỗi an toàn, log thay đổi cấu hình, kiểm tra dependency/patch mới và có cảnh báo khi banner/debug header xuất hiện trở lại.

## 16. Những sai lầm dễ gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ tắt `showServerInfo` | Trang lỗi vẫn có thể chứa stack trace | Tắt thêm `showReport` |
| Chỉ xóa `Server` header | Body vẫn có Tomcat version hoặc SQL error | Kiểm tra ErrorReportValve và app handler |
| Dùng `server="Custom"` và nghĩ header đã biến mất | Vẫn phát Server header, chỉ đổi giá trị | Không set `server` khi mục tiêu là không phát; dùng `serverRemoveAppProvidedValues` đúng |
| Tin Tomcat 11 luôn phát Apache-Coyote banner | Dùng hướng dẫn sai phiên bản | Kiểm tra Connector docs và thực tế |
| Chỉ cấu hình trang `web.xml` | Lỗi trước khi Context được chọn vẫn dùng fallback | Harden Host/proxy |
| Chỉ harden Tomcat | Nginx/CDN 502/504 vẫn lộ info | Harden từng hop |
| Trả 200 với một trang “Có lỗi” | Client và monitoring hiểu nhầm thành công | Giữ status lỗi thật |
| Đưa `exception.getMessage()` vào JSON | Lộ SQL, path, user data | Trả message chung, log nội bộ |
| Chỉ ẩn version mà không update Tomcat | Vẫn tồn tại CVE | Duy trì patching và giới hạn quyền |
| Xóa tất cả header | Phá auth, caching, content decoding | Giữ header chuẩn cần thiết |
| Ghi cookie/token vào access log | Chuyển rò rỉ sang logging | Mask/redact và log allowlist |
| Bật JSON ErrorReportValve với showReport mặc định | Vẫn có thể gửi error details | Kiểm tra/tắt showReport |
| Dùng ProxyErrorReportValve redirect chứa throwable | Lỗi bị lưu trong URL/log | `showReport=false`, không truyền exception qua query |
| Tắt directory listing rồi đặt backup ở webroot | File có tên đoán được vẫn tải trực tiếp | Chuyển file khỏi public root |
| Bật Nginx `server_tokens off` và nghĩ xóa Server header | Có thể vẫn thấy `Server: nginx` | Phân biệt giấu version với xóa header |
| Filter chỉ áp dụng success path | Error response thiếu security headers | Kiểm tra dispatcher behavior và cấu hình proxy phù hợp |
| Dùng header forwarded do client tự gửi | Có thể bị giả mạo host/scheme | Tin proxy đã cấu hình trusted, xóa/ghi đè header không tin |
| Không test sau redeploy | Cấu hình mới bị ghi đè/regression | Test tự động trên staging và sau rollout |

## 17. Checklist production

### Tomcat Host và Connector

- [ ] `ErrorReportValve.showReport=false` tại mọi Host công khai.
- [ ] `ErrorReportValve.showServerInfo=false` tại mọi Host công khai.
- [ ] Lỗi Host/Context fallback trả status và body an toàn.
- [ ] Nếu có custom HTML error pages, file hợp lệ và không chứa chi tiết nội bộ.
- [ ] Không có hai cơ chế error valve xung đột trong cùng Host.
- [ ] `xpoweredBy=false` trên Connector nhận traffic.
- [ ] Cấu hình `serverRemoveAppProvidedValues` theo chính sách; biết rõ có/không `server`.
- [ ] Header `Server` được kiểm tra tại backend và public edge riêng.
- [ ] Không dùng đổi banner để thay thế patching.

### Web application và JSP

- [ ] `<error-page>` xử lý các status/exception phổ biến.
- [ ] API handler trả schema lỗi ổn định, không in exception raw.
- [ ] Lỗi 500 không gửi stack trace, SQL hoặc path.
- [ ] Trang lỗi JSP dưới `WEB-INF` và không render raw error attributes.
- [ ] `sendError` và `setStatus` được sử dụng đúng mục đích.
- [ ] Không trả 200/302 sai cho một lỗi backend nghiêm trọng.
- [ ] Có correlation ID không nhạy cảm và log nội bộ được kiểm soát.
- [ ] Session/cookie/token không xuất hiện trong response debug hoặc log.
- [ ] 401/403 giữ semantics, không lộ account/role policy không cần thiết.
- [ ] Streaming/async lỗi được thiết kế riêng.

### Proxy, browser và static resource

- [ ] Nginx/CDN/edge error pages không lộ version, upstream, IP/port nội bộ.
- [ ] `Location` không redirect tới hostname nội bộ.
- [ ] Security headers xuất hiện trên HTTPS và error paths cần thiết.
- [ ] HSTS phù hợp với TLS termination và phạm vi subdomain.
- [ ] CORS/CSP/cookie policy không bị sửa sai khi hardening.
- [ ] DefaultServlet directory listings tắt nếu không có nhu cầu.
- [ ] Nếu có directory listing, không hiển thị server info hoặc nội dung nội bộ.
- [ ] Không để `docs`/`examples` hoặc endpoint debug public ngoài nhu cầu.
- [ ] Không mount backup/log/conf làm public asset.

### Kiểm thử và vận hành

- [ ] Đã test 200, 3xx, 400, 401, 403, 404, 500, 502, 503, 504.
- [ ] Đã kiểm tra HEAD và GET ở những route quan trọng.
- [ ] Đã so sánh kết quả Tomcat trực tiếp và qua proxy.
- [ ] Đã test Host mặc định và khi app chưa sẵn sàng.
- [ ] Đã test content-type HTML/JSON và error body.
- [ ] Không có “Apache Tomcat/…”, stack trace, SQL, path hoặc secret ngoài dự kiến.
- [ ] Có metric/trace hỗ trợ điều tra mà không lộ dữ liệu nhạy cảm.
- [ ] Có kiểm thử regression trong CI/staging và rollback config.
- [ ] Có quy trình cập nhật Tomcat/JDK/dependency định kỳ.

## 18. Những điểm cần nhớ

- Rò rỉ thông tin có thể xuất hiện ở **response body, HTTP headers, redirect URL và tầng proxy/CDN**, không chỉ ở trang 500.
- `ErrorReportValve.showReport=false` giảm nội dung error report/stack trace; `showServerInfo=false` ẩn thông tin Tomcat **trong trang lỗi**.
- `Connector.server` và `serverRemoveAppProvidedValues` điều khiển **HTTP Server header**, độc lập với ErrorReportValve.
- Trên Tomcat 11, nếu ứng dụng không đặt `Server` và Connector không cấu hình `server`, Tomcat **không tự thêm Server header** theo tài liệu Connector.
- `xpoweredBy=false` là mặc định nhưng framework/proxy vẫn có thể tự đặt `X-Powered-By`.
- `web.xml` và framework exception handler xử lý lỗi trong Context; cần Host/proxy fallback cho lỗi ngoài Context.
- API nên trả thông điệp chung và status đúng; exception kỹ thuật thuộc log nội bộ được bảo vệ.
- `DefaultServlet listings=false` không bảo vệ file private có tên đã biết; phải tách private data khỏi webroot.
- Nginx `server_tokens off` ẩn **phiên bản** Nginx, không chắc xóa toàn bộ `Server`.
- Header security như HSTS, `X-Frame-Options` và `nosniff` tăng bảo vệ nhưng không xóa banner hoặc stack.
- Không xóa các HTTP headers thiết yếu hoặc đổi mã lỗi sai chỉ để trông “gọn”.
- Luôn kiểm tra cả Tomcat backend lẫn URL công khai, các error paths và tình huống app/proxy down.
- Giảm nhận diện phiên bản không thể thay thế việc vá lỗi, phân quyền và bảo vệ dữ liệu.

## Tài liệu tham chiếu chính thức

Nội dung và mặc định thuộc tính được đối chiếu với **Apache Tomcat 11.0.29** (tài liệu ngày 09/11/2026), Jakarta Servlet 6.1 và tài liệu OWASP, truy cập ngày **28/11/2026**. Khi dùng Tomcat 9/10 hoặc bản vá khác, đối chiếu Configuration Reference của đúng phiên bản trước khi triển khai.

- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Valve Component: Error Report Valve, JsonErrorReportValve, ProxyErrorReportValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — HTTP Connector: server, serverRemoveAppProvidedValues, xpoweredBy](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Host Container: errorReportValveClass](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html)
- [Apache Tomcat 11 — Container Provided Filters: HttpHeaderSecurityFilter](https://tomcat.apache.org/tomcat-11.0-doc/config/filter.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Jakarta Servlet 6.1 Specification — Error Pages](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html)
- [OWASP — Web Security Testing Guide: Improper Error Handling](https://wstg.owasp.org/latest/12-Error_Handling/01-Improper_Error_Handling/)
- [NGINX — Core Module: server_tokens](https://nginx.org/en/docs/http/ngx_http_core_module.html#server_tokens)
