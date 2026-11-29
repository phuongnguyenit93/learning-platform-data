# Request, response, header và body

HTTP là giao thức trao đổi dữ liệu theo mô hình request/response. Client gửi một **request** để yêu cầu tài nguyên hoặc thực hiện thao tác; server trả về một **response** mô tả kết quả. Trong ứng dụng Java chạy trên Apache Tomcat, Connector tiếp nhận dữ liệu HTTP, Tomcat phân tích thông điệp và chuyển request đến ứng dụng Servlet. Servlet đọc thông tin request, xử lý nghiệp vụ rồi ghi status, header và body của response.

Muốn xây dựng hoặc xử lý sự cố ứng dụng web, cần phân biệt rõ bốn phần: request line hoặc status line xác định hành động và kết quả; header mô tả thông tin điều khiển và biểu diễn; body mang dữ liệu của thông điệp; quy tắc framing xác định phần dữ liệu kết thúc ở đâu. Những phần này liên kết với nhau nhưng có ý nghĩa khác nhau.

## 1. Vị trí của request và response trong luồng Tomcat

Một request đi qua nhiều lớp trước khi đến mã Servlet:

```mermaid
sequenceDiagram
    participant C as Client / Browser
    participant N as Network / TLS
    participant K as Tomcat Connector
    participant P as Tomcat Pipeline
    participant A as Filter và Servlet
    C->>N: Gửi HTTP request
    N->>K: Byte stream đã giải mã TLS (nếu có)
    K->>K: Phân tích method, target, header, body
    K->>P: Chuyển request vào Catalina
    P->>A: Chọn Context, Wrapper và Filter chain
    A->>A: Đọc request, chạy nghiệp vụ
    A-->>P: Ghi status, header và response body
    P-->>K: Hoàn tất response
    K-->>N: Mã hóa TLS và gửi dữ liệu
    N-->>C: Nhận HTTP response
```

Connector chịu trách nhiệm giao tiếp với client và phân tích giao thức. Phần xử lý HTTP của Tomcat thường được gọi là Coyote; Catalina quản lý cấu trúc container và điều phối request đến ứng dụng. Servlet làm việc với các đối tượng API như `HttpServletRequest` và `HttpServletResponse`, không cần tự phân tích byte stream TCP hay tự tách dòng HTTP.

Trong các ví dụ bên dưới, cú pháp thông điệp thô là HTTP/1.1. HTTP/2 và HTTP/3 dùng framing nhị phân thay cho dạng dòng văn bản của HTTP/1.1, nhưng vẫn giữ các khái niệm ngữ nghĩa như method, status, field header và nội dung. Vì vậy, không nên giả định mọi phiên HTTP hiện đại đều truyền nguyên văn các dòng `GET /path HTTP/1.1` trên mạng.

## 2. Cấu trúc HTTP request

Một HTTP/1.1 request có dạng tổng quát:

```text
METHOD request-target HTTP/version\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
optional message body
```

Các thành phần gồm:

1. **Request line:** method, request target và phiên bản HTTP, được phân cách bằng dấu cách.
2. **Header section:** các field mô tả host đích, kiểu nội dung, thông tin xác thực, khả năng client và các chỉ dẫn xử lý.
3. **Dòng trống:** một dòng CRLF kết thúc header section và đánh dấu vị trí bắt đầu body.
4. **Body:** dữ liệu gửi lên server nếu phương thức và ngữ cảnh request cần nội dung.

Ví dụ client gửi một đơn hàng dưới dạng JSON:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Accept: application/json
Content-Type: application/json; charset=UTF-8
Authorization: Bearer eyJhbGciOi...
Content-Length: 34

{"productId":"BK-01","quantity":2}
```

Trong ví dụ này, `POST` là method; `/api/orders` là request target; `Host` xác định host được yêu cầu; `Accept` cho biết client ưu tiên nhận JSON; `Content-Type` mô tả body đang gửi là JSON; `Authorization` mang thông tin xác thực; `Content-Length` khai báo số octet của body. Dữ liệu JSON nằm sau dòng trống.

### 2.1. Method và request target

Method mô tả ý định của client. Các method thường gặp:

| Method | Ý nghĩa thường dùng | Đặc tính ngữ nghĩa |
|---|---|---|
| `GET` | Đọc biểu diễn của tài nguyên | Safe và idempotent |
| `HEAD` | Nhận header tương tự GET nhưng không nhận response body | Safe và idempotent |
| `POST` | Gửi dữ liệu để server xử lý hoặc tạo hành động | Không mặc định idempotent |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên tại URI đích | Idempotent |
| `PATCH` | Áp dụng thay đổi một phần lên tài nguyên | Không mặc định idempotent |
| `DELETE` | Yêu cầu xóa tài nguyên | Idempotent theo ngữ nghĩa HTTP |
| `OPTIONS` | Hỏi các tùy chọn giao tiếp được hỗ trợ | Safe và idempotent |

**Safe** có nghĩa là client không yêu cầu thay đổi trạng thái nghiệp vụ của tài nguyên; **idempotent** có nghĩa là thực hiện cùng một request nhiều lần có cùng hiệu ứng dự kiến như thực hiện một lần. Idempotent không bắt buộc response phải giống hệt nhau. Ví dụ, nhiều lần `DELETE /orders/42` có thể lần đầu trả `204`, các lần sau trả `404`, nhưng hiệu ứng cuối cùng vẫn là tài nguyên không tồn tại.

Request target thường ở dạng origin-form, gồm path và query string:

```text
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.com
```

Một số dạng khác xuất hiện trong ngữ cảnh chuyên biệt: absolute-form có thể được proxy nhận, authority-form dùng với `CONNECT`, còn asterisk-form (`OPTIONS *`) áp dụng cho server nói chung. Khi xử lý trong Servlet, cần phân biệt URI, context path, servlet path, path info và query string; chúng không phải các giá trị đồng nghĩa.

### 2.2. Header của request

Header là các field dạng tên và giá trị, cung cấp metadata và chỉ dẫn cho server. Một số field quan trọng:

| Header | Mục đích | Ví dụ |
|---|---|---|
| `Host` | Host đích trong HTTP/1.1 | `Host: shop.example.com` |
| `Accept` | Kiểu media client có thể nhận | `Accept: application/json` |
| `Content-Type` | Kiểu dữ liệu trong request body | `Content-Type: application/json` |
| `Content-Encoding` | Mã hóa nội dung, ví dụ nén | `Content-Encoding: gzip` |
| `Authorization` | Thông tin xác thực gửi đến server | `Authorization: Bearer ...` |
| `Cookie` | Cookie client gửi lại | `Cookie: SESSION=abc123` |
| `Origin` | Origin của trang khởi tạo request, thường liên quan CORS | `Origin: https://app.example.com` |
| `If-Match` | Điều kiện cập nhật dựa trên entity tag | `If-Match: "v17"` |

Tên header không phân biệt chữ hoa và chữ thường: `Content-Type`, `content-type` và `CONTENT-TYPE` là cùng một tên field. Giá trị có thể phân biệt hoa thường tùy quy tắc của từng field. Một số field có thể xuất hiện nhiều lần; không được tùy tiện ghép mọi field lặp thành một chuỗi phân cách bằng dấu phẩy. Ví dụ `Set-Cookie` trong response thường cần được giữ thành nhiều field riêng.

Với HTTP/1.1, `Host` là field bắt buộc đối với request thông thường. Một server có thể phục vụ nhiều virtual host trên cùng địa chỉ IP; giá trị Host giúp chọn website phù hợp. Khi chạy sau reverse proxy, ứng dụng có thể nhìn thấy host hoặc scheme nội bộ của proxy. Các field như `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-Proto` chỉ nên được tin cậy khi request đến từ proxy đã được cấu hình tin cậy.

### 2.3. Request body

Body mang dữ liệu client gửi cho server, thường gặp trong `POST`, `PUT` và `PATCH`. Body có thể là JSON, XML, form, file hoặc dữ liệu nhị phân. Method không tự quyết định định dạng body; `Content-Type` mới mô tả kiểu media của nội dung.

Ví dụ form URL-encoded:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded
Content-Length: 27

username=linh&remember=true
```

Ví dụ gửi file theo multipart:

```http
POST /documents HTTP/1.1
Host: app.example.com
Content-Type: multipart/form-data; boundary=----UploadBoundary

------UploadBoundary
Content-Disposition: form-data; name="description"

Quarterly report
------UploadBoundary
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

...binary file bytes...
------UploadBoundary--
```

Với multipart, boundary phân tách các phần; mỗi phần có header riêng và nội dung riêng. Không nên tự ghép chuỗi multipart bằng tay trong ứng dụng production nếu thư viện HTTP hoặc API upload của framework có thể tạo đúng định dạng.

## 3. Cấu trúc HTTP response

Response HTTP/1.1 có dạng:

```text
HTTP/version status-code reason-phrase\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
optional message body
```

Ví dụ server tạo đơn hàng thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=UTF-8
Location: /api/orders/42
Cache-Control: no-store
Content-Length: 28

{"id":42,"status":"PENDING"}
```

Response gồm status line, header section, dòng trống và body. `201 Created` biểu thị tài nguyên đã được tạo; `Location` chỉ ra URI của tài nguyên mới; `Content-Type` mô tả JSON response; `Cache-Control: no-store` yêu cầu cache không lưu response theo chỉ dẫn này.

### 3.1. Nhóm status code

| Nhóm | Phạm vi | Ý nghĩa | Ví dụ |
|---|---:|---|---|
| 1xx | 100–199 | Thông tin, giao dịch chưa kết thúc | `100 Continue` |
| 2xx | 200–299 | Request được xử lý thành công | `200 OK`, `201 Created`, `204 No Content` |
| 3xx | 300–399 | Chuyển hướng hoặc điều kiện cache | `301 Moved Permanently`, `302 Found`, `304 Not Modified` |
| 4xx | 400–499 | Request có vấn đề từ phía client hoặc không được phép | `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `405 Method Not Allowed` |
| 5xx | 500–599 | Server hoặc upstream không xử lý được request hợp lệ | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` |

Một số cặp dễ nhầm:

- `401 Unauthorized` thường có nghĩa là thiếu hoặc không có thông tin xác thực hợp lệ; response có thể gửi `WWW-Authenticate` để chỉ cách xác thực. `403 Forbidden` cho biết server từ chối quyền truy cập dù danh tính có thể đã được xác định.
- `404 Not Found` cho biết server không tìm thấy tài nguyên hoặc không muốn tiết lộ sự tồn tại của tài nguyên. `405 Method Not Allowed` cho biết tài nguyên tồn tại nhưng không hỗ trợ method được gửi; response cần nêu các method được phép qua `Allow`.
- `502 Bad Gateway` thường xuất hiện khi gateway hoặc reverse proxy nhận response không hợp lệ từ upstream. `504 Gateway Timeout` cho biết gateway không nhận được phản hồi kịp thời từ upstream.
- `204 No Content` báo thành công nhưng không có response body. Không nên ghi JSON body vào response 204.

### 3.2. Header của response

Response header mô tả kết quả, cách biểu diễn và cách client nên xử lý nội dung:

| Header | Mục đích | Ví dụ |
|---|---|---|
| `Content-Type` | Kiểu media của response body | `Content-Type: application/json` |
| `Content-Encoding` | Cách mã hóa/nén nội dung | `Content-Encoding: gzip` |
| `Content-Length` | Số octet của nội dung theo framing tương ứng | `Content-Length: 128` |
| `Location` | URI đích trong redirect hoặc tài nguyên được tạo | `Location: /orders/42` |
| `Set-Cookie` | Yêu cầu client lưu cookie | `Set-Cookie: SESSION=...; HttpOnly; Secure` |
| `Cache-Control` | Chỉ dẫn cache | `Cache-Control: private, max-age=60` |
| `ETag` | Validator nhận diện phiên bản biểu diễn | `ETag: "order-v42"` |
| `WWW-Authenticate` | Challenge xác thực | `WWW-Authenticate: Basic realm="admin"` |
| `Vary` | Các request header ảnh hưởng đến biến thể response | `Vary: Accept-Encoding` |

Cookie là một ví dụ quan trọng về trao đổi header hai chiều. Server gửi `Set-Cookie`; client lưu cookie và gửi lại qua `Cookie` trong các request sau. Với cookie session, cần cân nhắc `Secure`, `HttpOnly`, `SameSite`, thời hạn và phạm vi `Path`/`Domain` phù hợp. Không đưa token hoặc dữ liệu bí mật vào cookie thiếu bảo vệ.

### 3.3. Response body

Body chứa biểu diễn được trả về cho client: HTML, JSON, ảnh, file tải xuống hoặc dữ liệu khác. Response không phải lúc nào cũng có body. Các response cho request `HEAD`, status `1xx`, `204` và `304` không mang nội dung response như một response thông thường. Với `HEAD`, server gửi metadata tương ứng với GET nhưng không gửi body.

Khi trả dữ liệu, cần chọn status phù hợp và đặt `Content-Type` chính xác. Ví dụ JSON nên dùng `application/json`; HTML dùng `text/html`; file PDF dùng `application/pdf`. Nếu body là văn bản, charset cần thống nhất giữa header, dữ liệu thực tế và cách client giải mã.

## 4. Phân biệt Content-Type, Content-Encoding và cách kết thúc body

Ba khái niệm này thường bị nhầm lẫn:

- **`Content-Type`** trả lời câu hỏi: dữ liệu được biểu diễn theo định dạng nào? Ví dụ `application/json`, `text/html; charset=UTF-8`, `image/png`.
- **`Content-Encoding`** cho biết representation đã được mã hóa hoặc nén ra sao, ví dụ `gzip` hoặc `br`. Client giải mã theo encoding trước khi xử lý định dạng nội dung.
- **Message framing** cho biết phần nội dung kết thúc ở đâu trên kết nối. Với HTTP/1.1, điều này có thể dựa vào `Content-Length`, `Transfer-Encoding: chunked` hoặc quy tắc riêng của status/method.

Ví dụ, một response JSON được nén gzip có thể có:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 84

...84 octets dữ liệu gzip...
```

`Content-Length` tính theo octet sau khi representation được mã hóa để truyền, không phải số ký tự Java trong chuỗi trước khi chuyển thành byte. Vì vậy, không thể lấy `String.length()` để tính chính xác Content-Length cho UTF-8 hoặc nội dung nén.

### 4.1. Content-Length và chunked transfer coding

Trong HTTP/1.1, `Content-Length` khai báo độ dài body bằng octet. Khi biết trước độ dài, server có thể gửi header này để phía nhận biết chính xác số byte cần đọc.

Khi độ dài chưa biết trước, HTTP/1.1 có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8
Transfer-Encoding: chunked

5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
```

Mỗi chunk bắt đầu bằng độ dài dữ liệu viết ở dạng hexadecimal, tiếp theo là CRLF, dữ liệu và CRLF. Chunk có độ dài `0` kết thúc phần body. Ví dụ này minh họa cú pháp HTTP/1.1; ứng dụng Servlet thông thường không cần tự tạo chunk. Tomcat và Connector quản lý framing phù hợp với giao thức kết nối.

Không chủ động gửi đồng thời `Content-Length` và `Transfer-Encoding` trong cùng thông điệp HTTP/1.1. Sự không nhất quán giữa hai cách xác định ranh giới body có thể khiến proxy và server diễn giải request khác nhau, tạo nguy cơ HTTP request smuggling. Hãy để server hoặc thư viện giao thức quản lý framing và bảo đảm reverse proxy cùng backend xử lý thông điệp nhất quán.

Với HTTP/2 và HTTP/3, dữ liệu được truyền trong frame hoặc stream theo quy tắc của phiên bản giao thức; không dùng chunked transfer coding theo cách của HTTP/1.1. `Content-Length`, nếu có, vẫn mô tả độ dài nội dung theo ngữ nghĩa của thông điệp và cần khớp dữ liệu thực tế.

## 5. Header và body trong Servlet API

Tomcat chuyển request HTTP đã phân tích thành đối tượng Servlet API. Ứng dụng thường đọc request thông qua `HttpServletRequest` và tạo response qua `HttpServletResponse`.

### 5.1. Đọc request

Các phương thức thường dùng:

| API | Thông tin nhận được |
|---|---|
| `getMethod()` | HTTP method như GET hoặc POST |
| `getRequestURI()` | Request URI, không gồm query string |
| `getContextPath()` | Context path của ứng dụng |
| `getServletPath()` | Phần path được ánh xạ đến servlet |
| `getPathInfo()` | Phần path bổ sung sau servlet mapping, nếu có |
| `getQueryString()` | Query string thô |
| `getHeader(name)` | Giá trị header đầu tiên theo tên |
| `getHeaders(name)` | Các giá trị của header có thể lặp |
| `getContentType()` | Content-Type của request body |
| `getContentLengthLong()` | Độ dài body nếu biết trước |
| `getParameter(name)` | Giá trị parameter từ query hoặc form phù hợp |
| `getInputStream()` / `getReader()` | Đọc request body dưới dạng byte hoặc ký tự |

Ví dụ, request `POST /shop/api/orders?source=mobile` có thể được xử lý trong Context `/shop`. Nếu servlet được ánh xạ `/api/*`, các giá trị path có thể là context path `/shop`, servlet path `/api` và path info `/orders`. Query string là `source=mobile`. Kết quả chính xác phụ thuộc mapping được cấu hình cho servlet.

`getParameter()` hữu ích với query string và form `application/x-www-form-urlencoded`. Với body JSON, ứng dụng nên đọc body qua `getReader()` hoặc `getInputStream()` rồi dùng JSON parser. Không nên giả định `getParameter()` tự phân tích mọi định dạng body.

Ví dụ Servlet đọc request body văn bản và trả kết quả. Đoạn mã dùng namespace `jakarta.servlet` của Jakarta Servlet (Tomcat 10 trở lên); các ứng dụng chạy trên Tomcat 9 hoặc cũ hơn dùng namespace `javax.servlet` tương ứng. Không trộn hai namespace trong cùng ứng dụng.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/api/echo")
public class EchoServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        request.setCharacterEncoding("UTF-8");
        String contentType = request.getContentType();
        String body;
        body = request.getReader().lines()
                .collect(java.util.stream.Collectors.joining("\n"));

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        java.io.PrintWriter writer = response.getWriter();
        writer.println("Content-Type: " + contentType);
        writer.println(body);
    }
}
```

Ví dụ này minh họa cách lấy body văn bản; trong ứng dụng thực tế, cần xác thực Content-Type, giới hạn kích thước body, xử lý dữ liệu lỗi và dùng parser phù hợp. Đối với JSON, không nên nối chuỗi để tạo JSON response vì có thể sai escaping; hãy dùng thư viện JSON.

`setCharacterEncoding("UTF-8")` cần được gọi trước khi đọc body hoặc trước khi API phân tích parameter cần charset. Đối với form, encoding không đúng có thể làm hỏng tiếng Việt hoặc ký tự ngoài ASCII. `getInputStream()` đọc byte; `getReader()` đọc ký tự theo encoding. Trong một request, không được tùy tiện trộn hai cách đọc này.

Với upload multipart, cấu hình servlet bằng `@MultipartConfig` hoặc cấu hình tương ứng rồi đọc từng `Part` qua `request.getPart()`/`getParts()`. Cần đặt giới hạn kích thước file và request, kiểm tra tên file, loại nội dung và vị trí lưu; không tin tên file do client gửi.

### 5.2. Tạo response

Các API thường dùng:

| API | Tác dụng |
|---|---|
| `setStatus(code)` | Đặt status code |
| `sendError(code)` | Kết thúc xử lý bằng lỗi HTTP và có thể kích hoạt error page |
| `sendRedirect(location)` | Trả response chuyển hướng |
| `setHeader(name, value)` | Đặt hoặc thay giá trị header |
| `addHeader(name, value)` | Thêm một giá trị header khác |
| `setContentType(type)` | Đặt kiểu media của body |
| `setCharacterEncoding(charset)` | Đặt charset cho body dạng ký tự |
| `setContentLengthLong(length)` | Khai báo độ dài nội dung nếu ứng dụng biết chính xác |
| `getOutputStream()` | Ghi dữ liệu byte |
| `getWriter()` | Ghi dữ liệu ký tự |

Ví dụ response JSON đơn giản với một thư viện serializer được trừu tượng qua phương thức `toJson`:

```java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setHeader("Location", "/api/orders/42");
response.getWriter().write(toJson(order));
```

Hãy đặt status và header trước khi body được commit. Trong Servlet API, `getWriter()` và `getOutputStream()` loại trừ nhau cho cùng response; chọn Writer cho nội dung ký tự và OutputStream cho byte như PDF, ảnh hoặc file. Container quản lý việc đóng luồng response khi request kết thúc; ứng dụng không nên tự đóng luồng do container cấp trong khi response còn cần được ghi.

Tomcat thường đệm response trước khi gửi. Khi buffer được flush hoặc đầy, response được **commit**: status và header đã gửi ra mạng, ứng dụng không thể thay đổi chúng như trước. Gọi `flush()` hoặc ghi đủ nhiều dữ liệu có thể làm response commit sớm. Nếu cần kiểm tra, có thể dùng `response.isCommitted()`. `resetBuffer()` xóa body chưa commit; `reset()` xóa cả buffer và metadata khi response chưa commit. Sau khi commit, việc đặt status hoặc header mới không thể sửa response đã gửi.

### 5.3. Header không đồng nghĩa với parameter

Header là metadata của giao thức; parameter là dữ liệu đầu vào được API Servlet trích xuất theo quy tắc. Ví dụ:

- `Accept: application/json` là header mô tả định dạng response client chấp nhận.
- `?page=3` là query parameter trong URL.
- `Content-Type: application/json` là header mô tả định dạng body.
- `{"page":3}` là dữ liệu JSON trong body, không tự động trở thành Servlet parameter.
- `Cookie: SESSION=abc` là header request; API session của Servlet có thể dùng cookie để nhận diện session, nhưng cookie và HTTP session là hai khái niệm khác nhau.

Không nên chuyển mọi dữ liệu đầu vào thành header hoặc đưa dữ liệu nghiệp vụ lớn vào URL. URL có thể xuất hiện trong browser history, access log, proxy log và referrer; dữ liệu nhạy cảm nên được gửi qua kênh phù hợp và bảo vệ bằng TLS.

## 6. Charset, media type và dữ liệu nhị phân

HTTP body về bản chất là chuỗi octet. Khi nội dung là văn bản, client và server cần thống nhất cách chuyển giữa byte và ký tự. UTF-8 là lựa chọn phổ biến cho ứng dụng web hiện đại.

Một số điểm cần nhớ:

- `Content-Type: application/json` mô tả JSON. Nếu framework và hệ sinh thái đã thống nhất UTF-8, không cần tự thêm charset vào mọi response JSON; quan trọng là byte thực tế phải được mã hóa đúng.
- Với `text/html` hoặc `text/plain`, có thể khai báo `charset=UTF-8` trong Content-Type và tạo body bằng cùng charset.
- `Content-Encoding: gzip` là nén representation, không phải charset.
- File ảnh, PDF và archive là dữ liệu nhị phân; dùng `getOutputStream()` để tránh chuyển đổi byte qua Writer.
- Độ dài nội dung được tính bằng byte/octet, không phải số ký tự hiển thị.

Ví dụ ghi file PDF từ byte array:

```java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/pdf");
response.setHeader("Content-Disposition", "attachment; filename=report.pdf");
response.setContentLengthLong(pdfBytes.length);
response.getOutputStream().write(pdfBytes);
```

Trong thực tế, nếu stream file lớn hoặc độ dài chưa biết, để container quản lý truyền dữ liệu và framing phù hợp. Khi đặt `Content-Disposition`, cần xử lý tên file an toàn và tương thích encoding; không nối trực tiếp chuỗi do người dùng nhập vào header.

## 7. Cache, validator và điều kiện request

Header cũng hỗ trợ giảm tải và bảo đảm cập nhật có điều kiện. Server có thể trả `ETag` hoặc `Last-Modified`; client lưu validator rồi gửi lại trong request sau.

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v7"
```

Nếu biểu diễn chưa thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: private, max-age=60
```

Response `304` không gửi representation body; client sử dụng bản cache đã lưu. Khi nội dung thay đổi, server trả response mới với ETag khác. Với dữ liệu cá nhân hoặc response phụ thuộc quyền truy cập, cần cấu hình cache phù hợp, thường dùng `private` hoặc `no-store` theo yêu cầu bảo mật.

Các điều kiện như `If-Match` còn giúp tránh ghi đè dữ liệu đã thay đổi bởi người khác. Ví dụ client gửi `PUT` với ETag cũ; server có thể trả `412 Precondition Failed` nếu phiên bản hiện tại không còn khớp. Cơ chế này hữu ích cho cập nhật đồng thời và kiểm soát lost update.

## 8. Các lỗi thường gặp khi xử lý request/response

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `400 Bad Request` trước khi vào Servlet | Request line hoặc header sai cú pháp, framing không hợp lệ, request không đáp ứng parser | Kiểm tra request thô, proxy và log Connector |
| Servlet nhận body rỗng | Client không gửi body, body đã bị filter đọc, sai framing hoặc ứng dụng đọc nhầm API | Kiểm tra Content-Length/transfer, Filter và cách đọc stream |
| Tiếng Việt bị lỗi ký tự | Charset không thống nhất hoặc đặt encoding quá muộn | Kiểm tra Content-Type, byte thực tế và thời điểm gọi `setCharacterEncoding` |
| `415 Unsupported Media Type` | Ứng dụng không hỗ trợ Content-Type được gửi | Kiểm tra header Content-Type và parser của endpoint |
| `413 Content Too Large` hoặc request bị từ chối | Body vượt giới hạn ở proxy, Connector hoặc ứng dụng | Kiểm tra giới hạn tại từng lớp và log tương ứng |
| Response bị cắt hoặc client báo lỗi độ dài | Content-Length không khớp số byte thực tế, lỗi stream hoặc proxy timeout | Đối chiếu byte ghi ra, framing và access/error log |
| Header/status không thay đổi như mong đợi | Response đã commit hoặc bị ghi/flush trước khi đặt header | Kiểm tra thứ tự ghi response và `isCommitted()` |
| `404` dù servlet có tồn tại | Sai context path, servlet mapping, virtual host hoặc proxy rewrite | Kiểm tra request URI, mapping và cấu hình Host |
| `405 Method Not Allowed` | Endpoint không triển khai method đó | Kiểm tra `doGet`, `doPost`, mapping và header `Allow` |
| Request qua proxy có sai scheme/host | Forwarded header không được cấu hình hoặc không được tin cậy đúng cách | Kiểm tra proxy, Tomcat và cấu hình nhận diện request gốc |

Khi điều tra, nên thu thập một request mẫu gồm method, URL, header cần thiết và body đã loại bỏ dữ liệu bí mật. Dùng `curl -i` để xem status và response header; dùng `curl -v` để quan sát quá trình trao đổi ở mức verbose. Không đưa Authorization, Cookie, mật khẩu, token hoặc dữ liệu cá nhân vào log chia sẻ.

Ví dụ kiểm tra endpoint JSON:

```bash
curl -i \
  -X POST 'https://shop.example.com/api/orders' \
  -H 'Accept: application/json' \
  -H 'Content-Type: application/json' \
  --data '{"productId":"BK-01","quantity":2}'
```

Nếu request thất bại, xác định nó dừng ở lớp nào: client không gửi đúng dữ liệu, proxy từ chối, Connector không phân tích được thông điệp, mapping không tìm thấy servlet, Filter chặn request hay mã nghiệp vụ tạo lỗi. Access log giúp xác định status và thời gian; log ứng dụng cho biết request đã đến Servlet hay chưa. Có thể thêm correlation ID để liên kết log giữa proxy, Tomcat và dịch vụ phía sau, nhưng cần kiểm tra và giới hạn giá trị do client cung cấp.

## 9. Các nguyên tắc an toàn khi xử lý header và body

- Giới hạn kích thước request body, header, số parameter và file upload ở proxy, Tomcat và tầng ứng dụng theo nhu cầu thực tế. Đọc body không giới hạn có thể gây cạn heap hoặc tài nguyên tạm.
- Kiểm tra Content-Type và cấu trúc dữ liệu trước khi parse. Không tin phần mở rộng file, tên file hoặc MIME type do client khai báo; kiểm tra nội dung và lưu file ngoài vùng thực thi ứng dụng khi phù hợp.
- Không phản chiếu nguyên văn header hoặc body không tin cậy vào response HTML. Escape dữ liệu theo ngữ cảnh để tránh XSS.
- Không ghép dữ liệu người dùng trực tiếp vào header. Ký tự CR/LF không được phép tạo thêm header tùy ý; luôn dùng API header của Servlet và xác thực giá trị.
- Không log Authorization, Cookie, token, mật khẩu hoặc body chứa thông tin nhạy cảm. Nếu cần chẩn đoán, che hoặc loại bỏ các trường này.
- Khi đứng sau reverse proxy, chỉ tin forwarded header từ proxy đáng tin cậy; nếu tin header client tự gửi, ứng dụng có thể hiểu sai scheme, host hoặc địa chỉ IP nguồn.
- Giữ nhất quán cách xử lý message framing giữa proxy và Tomcat. Cấu hình proxy và backend để từ chối request mơ hồ, tránh diễn giải khác nhau giữa Content-Length và Transfer-Encoding.
- Dùng TLS cho dữ liệu nhạy cảm trên đường truyền và đặt cookie session với thuộc tính bảo vệ thích hợp.

## 10. Checklist đọc một HTTP exchange

Khi đọc một request/response, hãy lần lượt xác định:

1. **Request line:** method nào được gọi, target là path nào, có query string không?
2. **Request headers:** Host có đúng không; Content-Type và Content-Length/Transfer-Encoding có phù hợp không; Accept, Authorization và Cookie có cần thiết không?
3. **Request body:** dữ liệu có đúng định dạng, encoding và giới hạn kích thước không?
4. **Response status:** kết quả là 2xx, redirect, lỗi client hay lỗi server?
5. **Response headers:** Content-Type, Content-Encoding, Cache-Control, Location, Set-Cookie và các header bảo mật có đúng không?
6. **Response body:** body có tồn tại theo status/method không; dữ liệu có đúng byte, charset và schema không?
7. **Đường đi trong Tomcat:** request đã qua Connector, Host, Context, Filter và Servlet nào; lỗi xuất hiện ở lớp nào?

## Kết luận

Request và response là hai thông điệp cốt lõi của HTTP. Method và status mô tả ý định cùng kết quả; header mang metadata và chỉ dẫn; body chứa representation; framing xác định ranh giới dữ liệu trên kết nối. Trong Tomcat, Connector phân tích giao thức và Servlet API cung cấp giao diện để ứng dụng đọc request, tạo response. Hiểu đúng vai trò của từng phần giúp xây dựng endpoint nhất quán, xử lý charset và file chính xác, kiểm soát cache, bảo vệ dữ liệu và định vị lỗi từ client đến Servlet.
