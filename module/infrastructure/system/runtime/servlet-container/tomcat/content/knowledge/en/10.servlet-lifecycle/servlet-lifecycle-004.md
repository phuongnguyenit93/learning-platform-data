# service, doGet, doPost và ý nghĩa HTTP method

Trong một ứng dụng Servlet, `service()` là điểm vào xử lý request của một servlet instance. Với `HttpServlet`, phương thức `service()` đọc HTTP method của request rồi phân phối tới phương thức tương ứng như `doGet()`, `doPost()`, `doPut()` hoặc `doDelete()`. Vì vậy, khi viết servlet xử lý HTTP, bạn thường override `doGet()` và `doPost()` thay vì tự viết toàn bộ cơ chế dispatch.

Apache Tomcat gọi servlet sau khi đã nhận và phân tích HTTP request, định tuyến tới đúng Context/Wrapper, chạy Filter chain và chuẩn bị request/response. Servlet instance được khởi tạo theo vòng đời của ứng dụng rồi thường được tái sử dụng cho nhiều request đồng thời. Hiểu ý nghĩa của từng HTTP method giúp bạn chọn đúng phương thức xử lý, thiết kế API an toàn, tránh thay đổi dữ liệu qua GET và xử lý đúng status code.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả vị trí của `Servlet.service()` trong luồng xử lý request của Tomcat.
- Phân biệt `service(ServletRequest, ServletResponse)` với `service(HttpServletRequest, HttpServletResponse)`.
- Giải thích cách `HttpServlet` dispatch GET, HEAD, POST, PUT, DELETE, OPTIONS và TRACE.
- Chọn HTTP method dựa trên ngữ nghĩa safe, idempotent và cacheable.
- Viết `doGet()` và `doPost()` đúng cách, đọc parameter/body và tạo response phù hợp.
- Hiểu vì sao GET không nên làm thay đổi trạng thái nghiệp vụ và vì sao POST không mặc nhiên idempotent.
- Xử lý 405, 501, 201, 204, 304 cùng các lỗi thường gặp khi triển khai servlet.
- Thiết kế servlet thread-safe và kiểm thử method dispatch trên Tomcat.

## 1. Vị trí của service() trong luồng xử lý Tomcat

Tomcat tiếp nhận kết nối qua Connector/Coyote, chuyển request vào Catalina, chọn web application và servlet đích. Sau đó filter chain xử lý request trước khi container gọi servlet.

```text
Client gửi HTTP request
          |
          v
Connector / Coyote phân tích HTTP
          |
          v
CoyoteAdapter
          |
          v
Engine -> Host -> Context
          |
          v
Wrapper chọn Servlet
          |
          v
Filter A -> Filter B -> Filter C
          |
          v
Servlet.service(request, response)
          |
          v
HttpServlet.service(...)
          |
          +--> doGet() / doPost() / doPut() / ...
          |
          v
Response quay về Connector và Client
```

Filter có thể chặn request trước khi servlet được gọi. Nếu request đi hết Filter chain, container gọi `service()` trên servlet instance được quản lý bởi Wrapper. Với `HttpServlet`, lớp cơ sở đảm nhận dispatch theo HTTP method.

## 2. Vòng đời Servlet và thời điểm gọi service()

Servlet có ba giai đoạn chính:

1. Container tạo servlet instance.
2. Container gọi `init(ServletConfig)` một lần cho instance trước khi instance phục vụ request.
3. Container gọi `service()` cho mỗi request được định tuyến tới servlet; khi ứng dụng dừng hoặc servlet bị loại bỏ, container gọi `destroy()`.

```text
Web application / Context start
          |
          v
Tạo Servlet instance
          |
          v
init(ServletConfig)       một lần cho instance
          |
          v
service(request, response) nhiều lần, có thể đồng thời
          |
          v
destroy()                 khi instance bị loại bỏ
```

Servlet có `load-on-startup` không âm thường được khởi tạo khi ứng dụng khởi động; servlet không khai báo hoặc có giá trị âm thường được container tự chọn thời điểm, phổ biến là khi request đầu tiên tới. Các servlet eager-load có giá trị `load-on-startup` nhỏ hơn được khởi tạo trước theo thứ tự tăng dần.

Một servlet instance thường phục vụ nhiều request. Nhiều worker thread có thể cùng gọi `service()` trên một instance, do đó không lưu dữ liệu riêng của request vào mutable instance field. Dùng biến cục bộ cho dữ liệu request và chỉ giữ state dùng chung khi cấu trúc đó thread-safe.

## 3. Hai tầng service() của Servlet và HttpServlet

Servlet API định nghĩa interface `Servlet` với phương thức:

```java
public void service(ServletRequest request,
                    ServletResponse response)
        throws ServletException, IOException;
```

Đây là điểm vào tổng quát, không phụ thuộc HTTP. `GenericServlet` cung cấp phần triển khai cơ sở cho Servlet API nhưng để lớp con quyết định cách xử lý request thông qua `service()`.

`HttpServlet` chuyên biệt hóa Servlet cho HTTP. Lớp này triển khai `service(ServletRequest, ServletResponse)`, kiểm tra kiểu request/response và chuyển sang overload HTTP:

```java
protected void service(HttpServletRequest request,
                       HttpServletResponse response)
        throws ServletException, IOException;
```

Overload HTTP đọc `request.getMethod()` rồi gọi phương thức `doXxx()` tương ứng. Hầu hết servlet HTTP nên kế thừa `HttpServlet` và override các phương thức `doGet()`, `doPost()`... cần hỗ trợ.

Không nên override `service()` chỉ để xử lý GET hoặc POST. Nếu override sai, bạn có thể bỏ qua dispatch chuẩn, làm mất xử lý HEAD/OPTIONS hoặc thay đổi cách container xử lý HTTP method. Chỉ override overload HTTP `service()` khi thực sự cần một cơ chế dispatch tùy chỉnh và đã hiểu đầy đủ các method cần hỗ trợ.

## 4. HttpServlet dispatch theo HTTP method

`HttpServlet.service(HttpServletRequest, HttpServletResponse)` phân phối request theo method:

| HTTP method | Phương thức được gọi | Ý nghĩa tổng quát |
|---|---|---|
| GET | `doGet()` | Đọc representation của resource |
| HEAD | `doHead()` | Giống GET về metadata, không gửi response body |
| POST | `doPost()` | Gửi dữ liệu để resource xử lý, thường tạo hành động hoặc tài nguyên con |
| PUT | `doPut()` | Tạo hoặc thay thế representation tại URI đích |
| DELETE | `doDelete()` | Xóa association của resource tại URI đích |
| OPTIONS | `doOptions()` | Trả thông tin về method/khả năng được hỗ trợ |
| TRACE | `doTrace()` | Phục vụ chẩn đoán đường đi request; thường bị hạn chế vì lý do bảo mật |

Nếu method không được `HttpServlet.service()` nhận diện, implementation chuẩn trả lỗi `501 Not Implemented`. Nếu method được nhận diện nhưng servlet không override phương thức `doXxx()` tương ứng, implementation mặc định thường trả `405 Method Not Allowed`.

`PATCH` không có phương thức `doPatch()` trong `HttpServlet` chuẩn. Nếu ứng dụng cần PATCH, hãy dùng framework hỗ trợ hoặc triển khai dispatch có chủ đích; không giả định `HttpServlet` tự gọi một phương thức doPatch.

### 4.1. 405 và 501 khác nhau như thế nào?

- **405 Method Not Allowed:** server hiểu method, nhưng resource/servlet đích không cho phép method đó. Response nên có header `Allow` liệt kê các method được hỗ trợ cho resource.
- **501 Not Implemented:** server không hỗ trợ hoặc không nhận diện chức năng/method được yêu cầu.

Ví dụ: servlet nhận POST nhưng không override `doPost()` có thể trả 405. Một method extension mà `HttpServlet.service()` không xử lý có thể nhận 501. Client không nên tự động đổi POST thành GET khi nhận 405; cần đọc contract của endpoint và header `Allow`.

## 5. Ý nghĩa HTTP method: safe, idempotent và cacheable

Ngữ nghĩa HTTP method định nghĩa cách client, proxy và server hiểu request. Ba khái niệm quan trọng:

- **Safe:** request được định nghĩa là chỉ đọc, không yêu cầu thay đổi trạng thái nghiệp vụ của resource. Server vẫn có thể ghi log, metric hoặc thông tin vận hành.
- **Idempotent:** thực hiện cùng một request nhiều lần có cùng hiệu ứng dự kiến lên trạng thái server như thực hiện một lần. Response của các lần gọi có thể khác nhau.
- **Cacheable:** response có thể được lưu cache theo quy tắc HTTP và header tương ứng; điều này không có nghĩa mọi response của method đó đều được cache.

| Method | Safe | Idempotent | Cacheable theo ngữ nghĩa HTTP | Ghi chú thiết kế |
|---|---:|---:|---:|---|
| GET | Có | Có | Có | Đọc resource; không thực hiện hành động thay đổi dữ liệu |
| HEAD | Có | Có | Có | Metadata tương tự GET, không có body |
| POST | Không | Không mặc định | Có điều kiện | Gửi dữ liệu để xử lý; thường dùng tạo tài nguyên hoặc thực hiện command |
| PUT | Không | Có | Không | Tạo/thay thế representation tại URI xác định |
| DELETE | Không | Có | Không | Yêu cầu xóa; response của lần gọi lặp có thể khác |
| OPTIONS | Có | Có | Không | Hỏi khả năng của server/resource |
| TRACE | Có theo ngữ nghĩa giao thức | Có | Không | Phục vụ chẩn đoán; thường bị vô hiệu hóa/hạn chế |

### 5.1. GET phải an toàn

GET được dùng để đọc dữ liệu. Client, crawler, proxy hoặc cache có thể tự động gửi lại GET, prefetch hoặc cache response. Vì vậy không dùng GET để xóa đơn hàng, thanh toán, thay đổi trạng thái tài khoản hoặc thực hiện thao tác có tác động nghiệp vụ.

Ví dụ không nên dùng:

```text
GET /orders/42/cancel
GET /account/delete
GET /payments/charge?amount=100
```

Các URL trên khiến một thao tác thay đổi trạng thái bị kích hoạt bởi method có ngữ nghĩa safe. Hãy dùng method phù hợp như POST hoặc DELETE theo thiết kế resource và yêu cầu nghiệp vụ.

### 5.2. POST không mặc nhiên idempotent

Gửi lại POST có thể tạo hai đơn hàng hoặc thực hiện cùng một thanh toán hai lần nếu server không có cơ chế chống lặp. Khi client có thể retry do timeout, API tạo dữ liệu quan trọng nên cân nhắc idempotency key hoặc mã giao dịch duy nhất được lưu và kiểm tra phía server.

Idempotency key là quy ước ở tầng ứng dụng, không phải tự động được bảo đảm chỉ vì dùng một header có tên nhất định. Server cần xác thực key, ràng buộc key với người dùng/operation, lưu kết quả và xử lý request đồng thời có cùng key.

### 5.3. PUT và DELETE idempotent

PUT thường biểu diễn việc đặt representation của resource tại URI đã biết. Gửi cùng một PUT nhiều lần có thể cập nhật cùng một trạng thái cuối cùng. DELETE cũng có hiệu ứng dự kiến là resource không còn tồn tại; lần gọi đầu có thể trả 204, lần gọi tiếp theo có thể trả 404, nhưng tính idempotent nói về hiệu ứng trạng thái chứ không yêu cầu response phải giống nhau.

## 6. doGet(): đọc dữ liệu và trả representation

`doGet()` được gọi khi client gửi GET. Phương thức thường đọc path variable, query parameter, session hoặc dữ liệu lưu trữ rồi trả representation. Với GET, response có thể được cache nếu header và điều kiện cache cho phép.

Ví dụ servlet trả thông tin một sản phẩm theo query parameter:

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class ProductServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String productId = request.getParameter("id");
        if (productId == null || productId.isBlank()) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "Missing product id");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write("Product: " + productId);
    }
}
```

Đây là ví dụ minh họa cách đọc query parameter và ghi response. Ứng dụng thực tế cần xác thực/ủy quyền, kiểm tra định dạng ID, đọc dữ liệu từ service/repository và serialize representation theo định dạng API.

### 6.1. Query parameter và path mapping

Với request:

```http
GET /products?id=42&view=full HTTP/1.1
Host: shop.example.test
Accept: application/json
```

Servlet có thể đọc `id` và `view` bằng `request.getParameter("id")` và `request.getParameter("view")`. Nếu ID nằm trong path như `/products/42`, servlet/framework cần phân tích path hoặc dùng URL mapping phù hợp; `getParameter()` không tự trả về path segment.

### 6.2. Conditional GET và cache

`HttpServlet` có hook `getLastModified(HttpServletRequest)`. Nếu servlet trả về thời điểm sửa đổi hợp lệ, `HttpServlet.service()` có thể xử lý `If-Modified-Since` và trả `304 Not Modified` khi representation chưa thay đổi. Cơ chế này giúp client tiết kiệm băng thông.

Với API hiện đại, cache có thể dựa trên `ETag`/`If-None-Match`, `Cache-Control`, `Expires` và các validator khác. Cần thiết kế cache key theo representation và quyền truy cập; không cache response riêng tư hoặc dữ liệu người dùng ở shared cache nếu header không cho phép.

## 7. doHead(): metadata không có response body

HEAD tương tự GET nhưng server không gửi response body. Client có thể dùng HEAD để kiểm tra resource, metadata, kích thước hoặc cache validator mà không tải toàn bộ nội dung.

Trong `HttpServlet`, mặc định `doHead()` gọi logic GET qua response wrapper loại bỏ body nhưng vẫn theo dõi số byte để hỗ trợ header liên quan như `Content-Length` trong trường hợp có thể xác định. Vì vậy, khi override `doGet()`, servlet thường có thể phục vụ HEAD mà không cần tự viết `doHead()`.

Nếu override `doHead()` riêng, hãy đảm bảo status code và header nhất quán với GET tương ứng, đồng thời không ghi body. HEAD vẫn là method safe và idempotent.

## 8. doPost(): nhận dữ liệu và thực hiện xử lý

POST thường được dùng khi client gửi dữ liệu để server xử lý. Ví dụ: tạo đơn hàng, gửi biểu mẫu, đăng nhập, thực hiện command hoặc gửi nội dung cần được xử lý theo quy tắc nghiệp vụ.

Ví dụ nhận form URL-encoded:

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class ContactServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "Name is required");
            return;
        }

        // Gọi application service để kiểm tra và lưu dữ liệu.
        // String contactId = contactService.create(name);

        response.setStatus(HttpServletResponse.SC_CREATED);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write("Contact accepted: " + name);
    }
}
```

Trong ứng dụng thật, không phản hồi dữ liệu đầu vào trực tiếp nếu chưa encode phù hợp với output context; cần validation, authorization, CSRF protection khi dùng cookie-based authentication và xử lý trùng lặp nếu client retry. Nếu đã tạo resource, response `201 Created` thường nên kèm `Location` trỏ tới resource mới.

### 8.1. Đọc form parameter và request body

Với `application/x-www-form-urlencoded`, container có thể parse body thành parameter; servlet đọc bằng `getParameter()`. Với JSON, servlet thường đọc body qua `getInputStream()` hoặc `getReader()` rồi dùng JSON parser.

Không đọc body bằng reader rồi lại lấy input stream, hoặc ngược lại, trên cùng request. Hai API này đại diện hai cách đọc cùng request body. Nếu cần đọc parameter theo encoding cụ thể, gọi `request.setCharacterEncoding("UTF-8")` trước lần đầu truy cập parameter/body.

Ví dụ request JSON:

```http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json

{"productId":"42","quantity":2}
```

Trong trường hợp này, `getParameter("productId")` không tự phân tích JSON body. Servlet cần đọc input stream và dùng parser phù hợp. Không tự parse JSON bằng thao tác chuỗi đơn giản trong production.

### 8.2. Status code thường dùng cho POST

| Tình huống | Status gợi ý |
|---|---|
| Tạo resource thành công | `201 Created`, thường kèm `Location` |
| Xử lý thành công và có representation kết quả | `200 OK` |
| Xử lý thành công nhưng không cần body | `204 No Content` |
| Request sai cú pháp/thiếu dữ liệu | `400 Bad Request` |
| Chưa xác thực | `401 Unauthorized` |
| Đã xác thực nhưng không có quyền | `403 Forbidden` |
| Conflict với trạng thái hiện tại | `409 Conflict` |
| Media type không được hỗ trợ | `415 Unsupported Media Type` |
| Nội dung hợp lệ về cú pháp nhưng không xử lý được | `422 Unprocessable Content` nếu API áp dụng semantics này |

Chọn status theo hợp đồng API và nguyên nhân lỗi thực tế. Không trả `200 OK` cho mọi tình huống chỉ vì servlet đã chạy xong.

## 9. doPut() và doDelete()

### 9.1. PUT

PUT thường biểu diễn việc tạo hoặc thay thế representation tại URI được chỉ định. Ví dụ:

```http
PUT /api/profiles/42 HTTP/1.1
Content-Type: application/json

{"displayName":"Lan"}
```

Nếu URI đã đại diện resource và server thay representation bằng nội dung request, response có thể là `200 OK` hoặc `204 No Content`. Nếu request tạo resource mới tại URI đó, có thể trả `201 Created`. PUT được định nghĩa là idempotent; client có thể retry cùng một request mà hiệu ứng cuối cùng dự kiến không đổi.

### 9.2. DELETE

DELETE yêu cầu xóa association của resource tại URI:

```http
DELETE /api/profiles/42 HTTP/1.1
Host: api.example.test
```

Nếu xóa thành công và không cần body, server thường trả `204 No Content`; nếu trả mô tả kết quả, có thể dùng `200 OK`. DELETE idempotent theo hiệu ứng dự kiến, nhưng response của lần gọi lặp có thể là 404 nếu resource đã không còn tồn tại.

Khi triển khai `doPut()` hoặc `doDelete()`, vẫn cần kiểm tra authentication, authorization, validation, optimistic locking và CSRF theo kiến trúc ứng dụng. Không dựa vào HTTP method một mình để bảo vệ thao tác.

## 10. OPTIONS và TRACE

### 10.1. OPTIONS

OPTIONS hỏi server/resource hỗ trợ những khả năng nào. `HttpServlet.doOptions()` mặc định có thể xác định các method mà servlet triển khai và thiết lập header `Allow`.

Trình duyệt cũng dùng OPTIONS cho CORS preflight. Preflight thường có các header như `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers`. CORS là cơ chế kiểm soát truy cập từ browser; xử lý OPTIONS cho CORS thường được cấu hình qua Filter hoặc framework chuyên dụng. Không nên nhầm `Allow` với `Access-Control-Allow-Methods`: hai header phục vụ mục đích khác nhau.

### 10.2. TRACE

TRACE là method chẩn đoán được định nghĩa trong HTTP. Nó có thể phản chiếu thông tin request theo cách giao thức quy định. Do nguy cơ làm lộ header hoặc thông tin nhạy cảm trong một số cấu hình, nhiều hệ thống production hạn chế hoặc vô hiệu hóa TRACE ở proxy/container. Chỉ bật khi có nhu cầu kiểm thử được kiểm soát và đã đánh giá bảo mật.

## 11. PATCH và các method mở rộng

`HttpServlet` chuẩn không định nghĩa `doPatch()`. Nếu API cần PATCH để cập nhật một phần resource, có thể dùng framework MVC có hỗ trợ method mapping hoặc xây dựng dispatch tùy chỉnh có kiểm soát.

Nếu override `service(HttpServletRequest, HttpServletResponse)` để xử lý PATCH, cần chuyển mọi method còn lại về `super.service(request, response)` và giữ nguyên các quy tắc cho GET/HEAD/POST/PUT/DELETE/OPTIONS/TRACE. Không nên viết một switch rời rạc làm mất xử lý chuẩn, conditional GET, HEAD hoặc OPTIONS.

Các method mở rộng như WebDAV cũng cần được xử lý bởi servlet/framework tương ứng; không mặc định Tomcat hoặc `HttpServlet` hiểu nghiệp vụ của chúng.

## 12. Header, body và response semantics

### 12.1. Đọc request đúng cách

- Dùng `getParameter()` cho query parameter và form parameter mà container hỗ trợ parse.
- Dùng `getInputStream()` hoặc `getReader()` để đọc raw body, tùy kiểu dữ liệu.
- Kiểm tra `Content-Type` và `Content-Length`/giới hạn kích thước trước khi parse payload lớn.
- Đặt request character encoding trước khi đọc parameter hoặc body dạng text.
- Không tin tưởng tên file, content type hoặc dữ liệu do client tự khai báo mà chưa kiểm tra.

### 12.2. Ghi response đúng cách

- Đặt status, content type và character encoding trước khi lấy writer hoặc ghi body.
- Dùng `getWriter()` cho text và `getOutputStream()` cho byte/binary; không dùng cả hai trên cùng response.
- Trả status phù hợp với kết quả nghiệp vụ.
- Không flush sớm nếu còn cần thay đổi status/header hoặc xử lý error dispatch.
- Với `204 No Content` và `304 Not Modified`, không gửi response body.
- Với redirect, dùng API phù hợp và kiểm soát URL đích để tránh open redirect.

### 12.3. Method và cache validator

GET/HEAD có thể dùng `ETag`, `Last-Modified`, `Cache-Control`, `If-None-Match` và `If-Modified-Since`. Nếu representation không thay đổi, server có thể trả `304 Not Modified` thay vì gửi lại body. Với dữ liệu cá nhân, response thường cần `Cache-Control: private` hoặc `no-store` tùy yêu cầu; tránh để shared cache lưu nội dung riêng tư.

## 13. Cấu hình servlet và URL mapping trong Tomcat

Servlet có thể được khai báo bằng annotation:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "ProductServlet",
    urlPatterns = "/products",
    loadOnStartup = 1
)
public final class ProductServlet extends HttpServlet {
    // Override doGet(), doPost() khi cần.
}
```

Hoặc khai báo trong `WEB-INF/web.xml`:

```xml
<servlet>
    <servlet-name>ProductServlet</servlet-name>
    <servlet-class>com.example.web.ProductServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>ProductServlet</servlet-name>
    <url-pattern>/products</url-pattern>
</servlet-mapping>
```

Nếu cùng một servlet được map tới nhiều URL pattern, các URL đó vẫn đi tới cùng Wrapper/servlet instance theo cấu hình ứng dụng. Khi kiểm tra vì sao `doGet()` không chạy, hãy xác minh request path, Context path, servlet mapping, filter chain và method thực tế.

Với Tomcat 10 trở lên, ví dụ dùng `jakarta.servlet`. Tomcat 9 sử dụng namespace `javax.servlet`. Ứng dụng cần build với API đúng major version; đổi namespace không chỉ là đổi import nếu dependency và framework còn phụ thuộc API cũ.

## 14. Bảo mật khi triển khai HTTP method

HTTP method không phải cơ chế phân quyền. Một endpoint hỗ trợ DELETE vẫn phải xác minh người gọi có quyền xóa resource cụ thể; một endpoint GET cũng có thể chứa dữ liệu riêng tư cần authentication và authorization.

Các điểm cần kiểm tra:

- Xác thực principal trước khi xử lý dữ liệu nhạy cảm.
- Kiểm tra quyền ở cấp resource, không chỉ kiểm tra người dùng đã đăng nhập.
- Bảo vệ CSRF cho request thay đổi trạng thái khi dùng cookie/session authentication; SameSite cookie là một lớp hỗ trợ, không thay thế toàn bộ CSRF defense.
- Không thực hiện thay đổi nghiệp vụ qua GET/HEAD.
- Dùng idempotency key hoặc cơ chế chống xử lý trùng cho operation POST quan trọng có thể được retry.
- Giới hạn kích thước body, timeout và tốc độ request để tránh tiêu thụ tài nguyên quá mức.
- Không trả stack trace, SQL hoặc secret trong error response.
- Hạn chế TRACE và method không cần thiết tại Connector, proxy hoặc ứng dụng.

## 15. Lỗi thường gặp và cách chẩn đoán

**GET chạy nhưng POST trả 405:** servlet chưa override `doPost()`, request mapping tới servlet khác hoặc framework/security filter chặn method. Kiểm tra header `Allow`, mapping và log Filter chain.

**POST đọc được parameter rỗng:** kiểm tra `Content-Type`, body format, request encoding và việc filter đã đọc body trước servlet chưa. JSON body không tự xuất hiện trong `getParameter()`.

**GET làm dữ liệu thay đổi:** rà soát endpoint và side effect trong `doGet()`. Crawler, browser prefetch hoặc cache có thể gửi GET tự động; chuyển thao tác thay đổi sang method có semantics phù hợp.

**POST bị xử lý hai lần:** client hoặc proxy có thể retry sau timeout trong khi server đã thực hiện operation. Với thao tác tạo dữ liệu/thu tiền, dùng idempotency key và transaction semantics.

**HEAD trả body hoặc header khác GET:** kiểm tra override `doHead()`, response wrapper và cách servlet tạo header. Mặc định `HttpServlet` có thể thực thi GET logic để tạo metadata nhưng loại body.

**Method lạ trả 501:** `HttpServlet.service()` không nhận diện method đó. Nếu cần PATCH hoặc method mở rộng, cấu hình framework/servlet dispatch có chủ đích.

**OPTIONS/CORS bị lỗi:** phân biệt `Allow` với CORS response headers; kiểm tra preflight request, Origin, requested method/header và filter xử lý CORS.

**Request bị lỗi khi đọc body:** kiểm tra giới hạn request ở proxy, Connector và ứng dụng; không đọc cùng body qua cả reader và input stream; bảo đảm encoding được đặt trước khi parse.

**Lỗi đồng thời:** servlet dùng instance field mutable cho dữ liệu request, hoặc chia sẻ resource không thread-safe. Dùng biến cục bộ, pool phù hợp và kiểm tra thread dump khi cần.

## 16. Kiểm thử method dispatch

Có thể kiểm tra servlet bằng curl. Thay URL bằng endpoint của ứng dụng đã deploy:

```bash
# Đọc resource
curl -i -X GET "http://localhost:8080/app/products?id=42"

# Chỉ lấy header
curl -I "http://localhost:8080/app/products?id=42"

# Gửi form-urlencoded
curl -i -X POST "http://localhost:8080/app/contacts" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "name=Lan"

# Gửi JSON
curl -i -X POST "http://localhost:8080/app/api/orders" \
  -H "Content-Type: application/json" \
  -d '{"productId":"42","quantity":2}'

# Hỏi method được hỗ trợ
curl -i -X OPTIONS "http://localhost:8080/app/products"

# Gửi method không được servlet hỗ trợ để quan sát phản hồi
curl -i -X PATCH "http://localhost:8080/app/products/42" \
  -H "Content-Type: application/json" \
  -d '{"displayName":"New name"}'
```

Không cần dùng `-X HEAD` khi đã có `curl -I`; `-I` tạo HEAD request. Khi test POST, PUT hoặc DELETE trên dữ liệu thật, dùng môi trường test và resource có thể khôi phục.

### 16.1. Ma trận test cơ bản

| Test | Kỳ vọng cần xác minh |
|---|---|
| GET resource tồn tại | `doGet()` chạy và trả representation/status phù hợp |
| GET thiếu parameter | Validation trả 400 hoặc response theo contract |
| HEAD resource tồn tại | Status/header tương ứng GET, không có body |
| POST dữ liệu hợp lệ | `doPost()` xử lý và trả 201/200/204 theo contract |
| POST dữ liệu sai | 400/415/422 theo loại lỗi |
| POST lặp cùng idempotency key | Operation không bị thực hiện trùng nếu API cam kết hỗ trợ |
| PUT cùng payload nhiều lần | Trạng thái cuối cùng giữ nguyên theo semantics idempotent |
| DELETE lặp | Trạng thái resource cuối cùng vẫn là đã xóa; response theo contract |
| OPTIONS | `Allow` và CORS headers (nếu có) phù hợp |
| PATCH không hỗ trợ | Trả lỗi phù hợp, thường là 501 với HttpServlet dispatch chuẩn nếu không có handler riêng |

## 17. Checklist thiết kế Servlet theo HTTP method

- [ ] Chọn method theo ngữ nghĩa resource và HTTP, không theo thói quen.
- [ ] GET/HEAD chỉ đọc; không tạo side effect nghiệp vụ.
- [ ] POST xử lý body đúng Content-Type và có cơ chế chống lặp khi cần.
- [ ] PUT/DELETE có semantics idempotent và kiểm tra quyền theo resource.
- [ ] `doGet()`, `doPost()` và các `doXxx()` chỉ xử lý phần method tương ứng.
- [ ] Không override `service()` nếu không cần custom dispatch.
- [ ] Status code và header phản ánh đúng kết quả nghiệp vụ.
- [ ] Request encoding được đặt trước khi đọc parameter/body.
- [ ] Không dùng đồng thời `getReader()` và `getInputStream()` cho cùng request; không dùng cả response writer và output stream.
- [ ] Servlet instance an toàn khi nhiều request đồng thời.
- [ ] Authentication, authorization, CSRF, body size và timeout được cấu hình phù hợp.
- [ ] Đã test GET, HEAD, POST, PUT, DELETE, OPTIONS và method không hỗ trợ.

## 18. Những điểm cần nhớ

- Tomcat gọi `service()` sau khi request đã được định tuyến tới servlet và đi qua Filter chain.
- `HttpServlet.service()` phân phối HTTP method tới `doGet()`, `doPost()`, `doPut()`, `doDelete()`, `doHead()`, `doOptions()` hoặc `doTrace()`.
- GET/HEAD có semantics safe; POST không mặc nhiên idempotent; PUT/DELETE idempotent theo hiệu ứng dự kiến.
- Method được nhận diện nhưng servlet không hỗ trợ thường dẫn tới 405; method không được `HttpServlet` nhận diện có thể dẫn tới 501.
- POST body cần được đọc theo Content-Type; JSON không tự trở thành request parameter.
- Servlet instance được tái sử dụng và có thể xử lý request đồng thời; code phải thread-safe.

Khi hiểu `service()` và ngữ nghĩa HTTP method, bạn có thể viết servlet đúng hợp đồng HTTP, xử lý request/response rõ ràng và vận hành ứng dụng Tomcat an toàn hơn.
