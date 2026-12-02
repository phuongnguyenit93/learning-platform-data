# Cookie, header và chuyển hướng trong xử lý HTTP

## 1. Header và cookie nằm ở đâu trong vòng đời request?

Sau khi Tomcat nhận socket và phân tích request line, bộ xử lý HTTP tiếp tục đọc các header để hiểu request. Header cung cấp metadata như tên host, loại nội dung, độ dài body, thông tin xác thực, cookie và chính sách kết nối. Sau đó Tomcat tạo request object và chuyển vào Catalina để định tuyến đến ứng dụng Servlet.

Trong chiều trả lời, ứng dụng có thể thiết lập status code, response header, cookie và body. Tomcat kiểm tra, đóng khung và ghi response ra socket. Khi response đã được commit, header và status không còn được thay đổi.

Luồng khái quát:

```text
Client
  |
  | Request line + request headers + Cookie
  v
Tomcat Connector / Coyote
  |
  | Parse HTTP, kiểm tra giới hạn và tạo request
  v
Servlet Filter -> Servlet
  |
  | Đọc header/cookie, xử lý session và nghiệp vụ
  | Thiết lập status, response headers, Set-Cookie
  v
Tomcat Coyote Response
  |
  | Commit headers + body
  v
Client
  |
  | Có thể gửi request tiếp theo với cookie mới
  +---------------------------------------------->
```

Header và cookie là dữ liệu giao thức ở tầng HTTP. Servlet API cung cấp cách truy cập thuận tiện, còn Tomcat chịu trách nhiệm parse và ghi chúng theo giao thức. Một ứng dụng không nên tự đọc raw socket hoặc tự ghép HTTP message khi đã chạy bên trong Servlet container.

## 2. Request header: metadata do client gửi

Một request HTTP/1.1 thường có request line, nhiều header, một dòng trống và body nếu có. Ví dụ:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
Accept-Language: vi,en;q=0.8
Authorization: Bearer <access-token>
Cookie: JSESSIONID=abc123; theme=dark
Cache-Control: no-cache

```

Tên header không phân biệt chữ hoa/chữ thường. `Content-Type` và `content-type` được xem là cùng một tên field. Một số header có thể xuất hiện nhiều lần hoặc chứa danh sách giá trị; cách kết hợp phụ thuộc định nghĩa của từng header. Không nên tự ghép mọi header trùng tên thành một chuỗi theo cùng một quy tắc.

Servlet API cung cấp các phương thức chính trên `HttpServletRequest`:

| API | Công dụng |
|---|---|
| `getHeader(name)` | Lấy một giá trị header; thường trả giá trị đầu tiên nếu có nhiều giá trị. |
| `getHeaders(name)` | Lấy tất cả giá trị của header dưới dạng `Enumeration<String>`. |
| `getHeaderNames()` | Liệt kê các tên header có trong request. |
| `getIntHeader(name)` | Đọc header có giá trị số nguyên. |
| `getDateHeader(name)` | Đọc header biểu diễn ngày giờ HTTP. |
| `getContentType()` | Lấy media type của request body nếu được khai báo. |
| `getContentLengthLong()` | Lấy độ dài body theo byte nếu biết trước. |

Ví dụ đọc header trong Servlet:

```java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Enumeration;

public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        String userAgent = request.getHeader("User-Agent");
        Enumeration<String> languages =
                request.getHeaders("Accept-Language");

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println("User-Agent: " + userAgent);
        while (languages.hasMoreElements()) {
            response.getWriter().println(
                    "Accept-Language: " + languages.nextElement());
        }
    }
}
```

Ví dụ dùng Jakarta Servlet API. Với ứng dụng chạy trên Tomcat 9 hoặc Servlet API cũ, thay import `jakarta.servlet.*` bằng `javax.servlet.*` và biên dịch với API tương ứng. Không trộn hai namespace trong cùng ứng dụng.

Giá trị header do client kiểm soát và phải được xem là input không đáng tin cậy. Hãy kiểm tra định dạng, độ dài và miền giá trị trước khi dùng trong truy vấn, log, URL hoặc quyết định bảo mật. Không dùng `User-Agent`, `Referer` hay một header tùy ý để xác thực danh tính người dùng.

## 3. Response header: metadata do ứng dụng trả về

Response header mô tả response cho client và các proxy/cache ở giữa. Những header thường gặp:

| Header | Vai trò |
|---|---|
| `Content-Type` | Cho biết media type và có thể kèm charset của response body. |
| `Content-Length` | Cho biết kích thước body theo byte khi được xác định trước. |
| `Cache-Control` | Điều khiển cách browser và shared cache lưu hoặc tái sử dụng response. |
| `ETag`, `Last-Modified` | Hỗ trợ cache validation và conditional request. |
| `Location` | Chỉ ra URI đích trong response chuyển hướng hoặc một số response khác. |
| `Set-Cookie` | Yêu cầu browser lưu hoặc cập nhật cookie. |
| `Vary` | Cho cache biết response có phụ thuộc vào request header nào. |
| `WWW-Authenticate` | Gửi challenge xác thực, thường đi cùng status `401`. |

`HttpServletResponse` có các phương thức để thiết lập header:

| API | Hành vi |
|---|---|
| `setHeader(name, value)` | Đặt giá trị header; thay thế giá trị đã đặt trước đó cho cùng tên theo API. |
| `addHeader(name, value)` | Thêm một giá trị header khác cùng tên. |
| `setIntHeader(name, value)` | Đặt header dạng số nguyên. |
| `addIntHeader(name, value)` | Thêm giá trị số nguyên cho header. |
| `setDateHeader(name, date)` | Đặt header ngày giờ theo định dạng HTTP. |
| `addDateHeader(name, date)` | Thêm giá trị ngày giờ. |
| `setContentType(type)` | Đặt media type của response. |
| `setCharacterEncoding(encoding)` | Đặt encoding cho nội dung dạng ký tự trước khi writer được sử dụng/response commit. |

Ví dụ:

```java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setHeader("X-Content-Type-Options", "nosniff");
response.getWriter().write("{\"status\":\"ok\"}");
```

Hãy thiết lập content type và encoding trước khi ghi body. Với response JSON, dùng `application/json`; với HTML, thường dùng `text/html` kèm charset phù hợp. `Content-Length` tính theo byte, không phải số ký tự. Nếu body được ghi qua writer, có ký tự đa byte hoặc được nén bởi filter/proxy, để container tự quản lý framing thường an toàn hơn việc tự đặt một độ dài ước lượng.

## 4. Thứ tự, giá trị lặp và thời điểm commit response

Header phải được thiết lập trước khi response commit. Response có thể được commit khi buffer đầy, ứng dụng gọi `flushBuffer()`, đóng writer/output stream hoặc thực hiện thao tác như `sendRedirect()`/`sendError()` theo API. Sau thời điểm đó, việc đổi status hoặc header có thể không còn hiệu lực hoặc phát sinh `IllegalStateException` tùy phương thức.

`setHeader` phù hợp khi ứng dụng muốn xác định một giá trị duy nhất, ví dụ `Cache-Control`. `addHeader` phù hợp khi giao thức cho phép nhiều field cùng tên. Một ví dụ quan trọng là `Set-Cookie`: một response có thể phát nhiều cookie riêng biệt, do đó nên dùng `response.addCookie(cookie)` hoặc thêm từng `Set-Cookie` hợp lệ. Không nối nhiều cookie thành một dòng bằng dấu phẩy vì `Set-Cookie` có cú pháp và thuộc tính `Expires` chứa dấu phẩy.

Không tự tạo header bằng cách ghép chuỗi có dữ liệu người dùng. CR (`\r`) và LF (`\n`) trong giá trị header có thể dẫn đến response splitting hoặc header injection nếu được đưa vào output mà không được kiểm soát. Tomcat có kiểm tra header theo phiên bản, nhưng ứng dụng vẫn phải xác thực dữ liệu và không phản chiếu input thô vào tên/giá trị header.

## 5. Cookie hoạt động như thế nào?

Cookie là một cơ chế lưu dữ liệu nhỏ ở phía client. Server gửi `Set-Cookie` trong response; browser lưu cookie theo các thuộc tính và chính sách của nó. Khi request tiếp theo phù hợp với domain, path, secure context và các điều kiện khác, browser gửi cookie trong request header `Cookie`.

Ví dụ server gửi:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: JSESSIONID=abc123; Path=/shop; Secure; HttpOnly; SameSite=Lax
Content-Type: text/plain

Preferences saved
```

Browser gửi lại cookie phù hợp trong request:

```http
GET /shop/orders HTTP/1.1
Host: shop.example.com
Cookie: theme=dark; JSESSIONID=abc123

```

Điểm cần nhớ:

- `Set-Cookie` là header từ server đến client; `Cookie` là header client gửi lại.
- Browser không gửi lại các thuộc tính `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, `Expires` hay `Max-Age` trong header `Cookie`.
- Client có thể sửa hoặc tự tạo cookie. Không tin giá trị cookie nếu chưa xác thực hoặc ký/mã hóa theo thiết kế phù hợp.
- Cookie có giới hạn kích thước và số lượng do browser áp dụng; không dùng cookie để lưu dữ liệu lớn hoặc bí mật nhạy cảm.

Cookie thường được dùng để duy trì session, lưu tùy chọn giao diện hoặc mang một định danh opaque. Dữ liệu nghiệp vụ quan trọng và quyền truy cập vẫn phải được xác minh ở server.

## 6. Các thuộc tính cookie quan trọng

| Thuộc tính | Ý nghĩa | Cách dùng an toàn |
|---|---|---|
| `Name=Value` | Tên và giá trị cookie. | Dùng tên rõ ràng; tránh đặt dữ liệu bí mật hoặc thông tin cá nhân trực tiếp. |
| `Domain` | Xác định domain được phép nhận cookie. | Bỏ thuộc tính này nếu chỉ cần cookie host-only; không mở rộng sang domain cha nếu không cần. |
| `Path` | Giới hạn các path mà browser gửi cookie. | Chọn path phù hợp ứng dụng; không xem Path là ranh giới bảo mật mạnh. |
| `Expires` | Thời điểm hết hạn tuyệt đối. | Dùng định dạng ngày HTTP; browser có thể điều chỉnh theo chính sách riêng. |
| `Max-Age` | Thời gian tồn tại tính bằng giây. | Giá trị dương đặt tuổi thọ; `0` hoặc số âm thường dùng để xóa cookie. |
| `Secure` | Chỉ gửi cookie qua kết nối bảo mật theo chính sách browser. | Bật cho session cookie và cookie nhạy cảm trên production HTTPS. |
| `HttpOnly` | Không cho JavaScript thông thường đọc cookie qua `document.cookie`. | Bật cho session identifier để giảm nguy cơ đánh cắp qua XSS. |
| `SameSite` | Kiểm soát việc gửi cookie trong ngữ cảnh điều hướng/request cross-site. | Chọn `Lax`, `Strict` hoặc `None` theo luồng đăng nhập và yêu cầu tích hợp. |

`Max-Age` thường được ưu tiên hơn `Expires` khi cả hai cùng xuất hiện theo quy tắc cookie hiện đại. Cookie không có thuộc tính hết hạn thường là session cookie theo cách browser quản lý; điều này không đồng nghĩa với `HttpSession` của Tomcat và cũng không bảo đảm cookie bị xóa ngay khi browser đóng.

Cookie host-only được tạo khi server không khai báo `Domain`. Nếu đặt `Domain=example.com`, cookie có thể được gửi đến các subdomain phù hợp. Mở rộng Domain làm tăng phạm vi nhận cookie và có thể khiến nhiều ứng dụng cùng domain nhận được dữ liệu mà chúng không cần. Chỉ đặt Domain khi thật sự cần chia sẻ giữa subdomain.

`Path` điều khiển khi browser gửi cookie theo đường dẫn, nhưng không phải cơ chế cô lập ứng dụng chống lại mã độc cùng origin. Các ứng dụng trên cùng host cần thiết kế tên cookie, domain và path cẩn thận; không dùng Path thay thế xác thực hoặc phân quyền.

## 7. Secure, HttpOnly và SameSite

Ba thuộc tính này giải quyết các vấn đề khác nhau:

- **Secure:** hạn chế cookie chỉ được gửi qua HTTPS. Nếu TLS kết thúc tại reverse proxy, phải cấu hình Tomcat nhận biết request gốc là secure khi ứng dụng cần tạo cookie hoặc URL đúng. Không nên tắt Secure chỉ vì backend proxy–Tomcat dùng HTTP trong mạng riêng.
- **HttpOnly:** giảm khả năng JavaScript đọc cookie. Thuộc tính này không ngăn XSS thực hiện request thay mặt người dùng; ứng dụng vẫn cần chống XSS và CSRF.
- **SameSite:** giúp giảm việc browser tự động gửi cookie trong một số request cross-site. `Strict` hạn chế mạnh hơn nhưng có thể làm gián đoạn luồng điều hướng từ website bên ngoài; `Lax` thường cho phép một số top-level safe navigation; `None` cho phép gửi trong cross-site context và hiện đại browser yêu cầu đi kèm `Secure`.

Ví dụ cookie session production:

```http
Set-Cookie: JSESSIONID=opaque-value; Path=/shop; Secure; HttpOnly; SameSite=Lax
```

Chọn `SameSite` theo luồng thực tế. Nếu ứng dụng dùng SSO, payment callback hoặc iframe cross-site, cần kiểm thử luồng đăng nhập và callback khi đổi chính sách. `SameSite` là một lớp giảm rủi ro CSRF, không thay thế CSRF token, kiểm tra Origin/Referer phù hợp hoặc xác nhận quyền trên server.

Một số browser hỗ trợ tiền tố cookie:

- `__Secure-`: cookie phải được đặt từ secure context và có thuộc tính `Secure`.
- `__Host-`: yêu cầu secure context, thuộc tính `Secure`, `Path=/` và không có `Domain`, giúp ràng buộc cookie với host tạo ra nó.

Các tiền tố này được browser thực thi theo quy tắc của chúng; hãy kiểm thử trên browser mục tiêu và không coi đó là thay thế cho việc bảo vệ session ở server.

## 8. Đọc cookie trong Servlet

Servlet API cung cấp `getCookies()` để lấy các cookie được parse từ request:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Arrays;

public class PreferenceServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        Cookie[] cookies = request.getCookies();
        String theme = "light";

        if (cookies != null) {
            theme = Arrays.stream(cookies)
                    .filter(cookie -> "theme".equals(cookie.getName()))
                    .map(Cookie::getValue)
                    .findFirst()
                    .orElse("light");
        }

        if (!"dark".equals(theme) && !"light".equals(theme)) {
            theme = "light";
        }

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println("Theme: " + theme);
    }
}
```

`getCookies()` có thể trả `null` nếu request không có cookie hợp lệ. Không giả định cookie luôn tồn tại, luôn có thứ tự cố định hoặc có giá trị do server trước đó tạo ra. Hãy kiểm tra tên, định dạng và giá trị cho phép trước khi sử dụng.

Không tự parse header `Cookie` bằng cách split chuỗi tùy tiện nếu Servlet API đã cung cấp cookie. Cú pháp cookie có các quy tắc escaping và tương thích browser; cách tự parse đơn giản dễ tạo sai khác với parser của container.

## 9. Tạo, cập nhật và xóa cookie

Có thể dùng `jakarta.servlet.http.Cookie` và `HttpServletResponse.addCookie()` để tạo cookie:

```java
Cookie preference = new Cookie("theme", "dark");
preference.setPath("/shop");
preference.setMaxAge(60 * 60 * 24 * 30);
preference.setSecure(true);
preference.setHttpOnly(true);
response.addCookie(preference);
```

Các thuộc tính cần đặt theo đúng phạm vi sử dụng. Cookie preference có thể không cần `HttpOnly` nếu ứng dụng chủ động đọc nó từ JavaScript, nhưng session identifier nên để `HttpOnly` trong phần lớn ứng dụng web truyền thống. Cookie nhạy cảm cần `Secure` và chính sách `SameSite` phù hợp.

Để xóa cookie, server gửi cookie cùng tên, Domain và Path với thời hạn đã hết. Ví dụ:

```java
Cookie expired = new Cookie("theme", "");
expired.setPath("/shop");
expired.setMaxAge(0);
expired.setSecure(true);
expired.setHttpOnly(true);
response.addCookie(expired);
```

Nếu cookie ban đầu được tạo với `Domain`, khi xóa phải dùng đúng Domain; nếu không browser có thể giữ cookie cũ vì đây là một cookie khác về phạm vi. Tương tự, xóa cookie ở Path `/` không tự xóa cookie cùng tên ở Path `/shop`.

`Cookie` API chuẩn trong các phiên bản Servlet khác nhau có khả năng biểu diễn thuộc tính khác nhau. Đối với `SameSite`, hãy dùng cơ chế được hỗ trợ bởi phiên bản Tomcat/Servlet đang triển khai thay vì giả định mọi phiên bản đều có cùng setter.

## 10. Cấu hình CookieProcessor trong Tomcat

Tomcat sử dụng `CookieProcessor` để parse cookie từ request và tạo cookie response theo quy tắc tương thích. Một triển khai thường gặp là `Rfc6265CookieProcessor`. Có thể cấu hình chính sách SameSite mặc định cho cookie do Context phát ra bằng thuộc tính `sameSiteCookies` nếu phiên bản Tomcat hỗ trợ.

Ví dụ Context descriptor:

```xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
```

Đây là ví dụ cho các phiên bản Tomcat hỗ trợ thuộc tính trên. Giá trị thường gồm `unset`, `none`, `lax` hoặc `strict`; kiểm tra tài liệu phiên bản cụ thể trước khi triển khai. Cấu hình mặc định của CookieProcessor không thay thế việc thiết lập `Secure`, `HttpOnly`, Path và thời hạn phù hợp cho cookie nhạy cảm.

Không bật chế độ tương thích cookie cũ hoặc nới lỏng parser trên toàn instance chỉ để hỗ trợ một client không chuẩn nếu chưa đánh giá ảnh hưởng. Cookie được parse ở container trước khi ứng dụng đọc; thay đổi parser có thể ảnh hưởng nhiều Context dùng chung cấu hình.

## 11. Cookie và HttpSession: vai trò của JSESSIONID

`HttpSession` lưu trạng thái người dùng ở phía server. Tomcat thường dùng cookie `JSESSIONID` để mang session identifier từ browser về server. Cookie chỉ chứa định danh opaque; dữ liệu session thực tế được quản lý trong session manager của Context.

Ví dụ tạo session:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", "cart-42");
```

Lần request tiếp theo, browser gửi cookie `JSESSIONID` nếu cookie còn hợp lệ và phù hợp phạm vi. Tomcat dùng định danh đó để tìm session của Context. Một Context có session riêng; hai ứng dụng khác nhau không tự động chia sẻ session chỉ vì cùng chạy trên một Host.

Khi đăng nhập thành công, nên đổi session identifier để giảm nguy cơ session fixation:

```java
HttpSession session = request.getSession(true);
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
```

`changeSessionId()` có trong các phiên bản Servlet hỗ trợ; kiểm tra API tương ứng với phiên bản Tomcat. Sau logout, gọi `session.invalidate()` và xóa cookie ở đúng Path/Domain nếu ứng dụng cần browser ngừng gửi định danh cũ. Invalidate session ở server là bước quyết định; chỉ xóa cookie phía client không bảo đảm session server đã bị hủy.

Session timeout là chính sách ở server, còn cookie `Max-Age` là tuổi thọ lưu trữ phía browser. Hai thời hạn này khác nhau. Một cookie vẫn còn trong browser không bảo đảm session còn tồn tại; ngược lại, session server có thể còn trong khi browser đã xóa cookie và không thể tiếp tục dùng định danh cũ.

## 12. URL rewriting và encodeURL

Nếu client không chấp nhận cookie, Servlet container có thể hỗ trợ URL rewriting để mang session identifier trong URL, thường dưới dạng `;jsessionid=...`. Servlet API cung cấp:

- `response.encodeURL(url)` cho URL thông thường.
- `response.encodeRedirectURL(url)` cho URL dùng trong redirect.

Ví dụ:

```java
String next = request.getContextPath() + "/checkout";
String encoded = response.encodeURL(next);
response.getWriter().println(
        "<a href=\"" + encoded + "\">Continue</a>");
```

Đối với HTML thực tế, cần escape URL khi chèn vào attribute để tránh lỗi markup hoặc XSS. URL rewriting có thể làm lộ session identifier trong browser history, access log, analytics, bookmark, screenshot và `Referer` khi điều hướng sang site khác. Vì vậy, ưu tiên cookie cho session và chỉ dùng URL rewriting khi có yêu cầu tương thích rõ ràng.

Không tự nối `;jsessionid=` vào URL. Dùng API encode của Servlet để container quyết định có cần mã hóa URL hay không. Nếu cookie đã được dùng thành công, container thường không cần thêm session identifier vào URL.

## 13. Chuyển hướng HTTP là gì?

Redirect là response yêu cầu client gửi request đến một URI khác. Server trả status code chuyển hướng và header `Location`; browser hoặc HTTP client quyết định có tự động theo đích mới hay không.

Ví dụ:

```http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store
Content-Length: 0
```

Redirect là một response hoàn chỉnh. Sau khi nhận redirect, browser thường tạo một request mới đến URI trong `Location`. Đây là điểm khác với `RequestDispatcher.forward()`: forward được xử lý bên trong server và không yêu cầu browser tạo request mới.

## 14. Các status code redirect và khác biệt method

| Status | Ý nghĩa | Hành vi method phổ biến |
|---|---|---|
| `301 Moved Permanently` | Tài nguyên đã chuyển vĩnh viễn. | Client lịch sử có thể đổi POST thành GET; cần cân nhắc khi chuyển request ghi dữ liệu. |
| `302 Found` | Chuyển hướng tạm thời. | Nhiều browser đổi POST thành GET theo hành vi lịch sử; không dùng nếu cần bảo toàn method. |
| `303 See Other` | Client truy cập URI khác để lấy kết quả. | Thường chuyển sang GET (hoặc HEAD khi request ban đầu là HEAD). |
| `307 Temporary Redirect` | Chuyển hướng tạm thời. | Bảo toàn method và body. |
| `308 Permanent Redirect` | Chuyển hướng vĩnh viễn. | Bảo toàn method và body. |

Với form POST, mô hình Post/Redirect/Get thường dùng `303 See Other`: server xử lý POST, sau đó redirect browser đến trang kết quả bằng GET. Cách này giúp refresh trang kết quả không gửi lại form POST.

Nếu cần bảo toàn method/body qua redirect, dùng `307` hoặc `308` và bảo đảm client hỗ trợ hành vi đó. Với request chứa body lớn hoặc thao tác không idempotent, phải xem xét khả năng client tự gửi lại body và nguy cơ tác dụng phụ. Redirect vĩnh viễn cũng có thể được cache; không dùng `301`/`308` cho URL chỉ tạm thời chuyển hướng.

## 15. Redirect bằng HttpServletResponse

`sendRedirect()` là API đơn giản để gửi redirect từ Servlet:

```java
String target = request.getContextPath() + "/login";
response.sendRedirect(response.encodeRedirectURL(target));
```

`sendRedirect(String)` gửi response redirect tạm thời (thông thường là `302 Found`), thiết lập `Location` và commit response. Nó xóa buffer response trước đó theo hợp đồng Servlet. Sau khi gọi, không tiếp tục ghi nội dung như thể response vẫn là trang HTML thông thường.

Nếu cần status code khác, có thể đặt status và `Location` trước khi commit:

```java
String target = response.encodeRedirectURL(
        request.getContextPath() + "/orders/confirmation");

response.setStatus(HttpServletResponse.SC_SEE_OTHER);
response.setHeader("Location", target);
response.setHeader("Cache-Control", "no-store");
```

Ví dụ trên tạo redirect `303`. Hãy bảo đảm target là URI hợp lệ và được xây dựng từ đường dẫn đã kiểm soát. Nếu target là URL bên ngoài, kiểm tra allowlist host/scheme để tránh open redirect. Không nối trực tiếp một query parameter do client gửi vào `Location` mà không xác thực.

Nếu dùng URL rewriting để hỗ trợ session, `encodeRedirectURL()` giúp container thêm session identifier khi cần. Không tự tạo `Location` chứa `jsessionid` bằng tay.

## 16. Forward, redirect và sendError khác nhau thế nào?

| Cơ chế | Có request mới từ browser? | URL trên browser | Trường hợp sử dụng |
|---|---|---|---|
| `RequestDispatcher.forward()` | Không | Giữ URL ban đầu | Chuyển xử lý nội bộ đến Servlet/JSP khác trong server. |
| `HttpServletResponse.sendRedirect()` | Có, browser tạo request mới | Thay đổi theo `Location` | Chuyển trang, Post/Redirect/Get, điều hướng đăng nhập. |
| `HttpServletResponse.sendError()` | Không nhất thiết | Giữ URL ban đầu | Báo lỗi HTTP và để container/error page xử lý. |

Forward giữ nguyên request và response ở phía server, chia sẻ request attributes. Redirect tạo một vòng request mới nên request attributes không tự được mang sang; dữ liệu cần tồn tại qua redirect phải được lưu theo cơ chế phù hợp như session hoặc lưu trữ phía server. Không dùng redirect chỉ để gọi một Servlet khác trong cùng ứng dụng nếu forward đáp ứng đúng yêu cầu.

## 17. Open redirect và bảo vệ header Location

Open redirect xảy ra khi ứng dụng nhận URL đích từ client rồi redirect đến đó mà không kiểm tra. Kẻ tấn công có thể tạo liên kết mang tên miền đáng tin cậy nhưng cuối cùng đưa nạn nhân đến trang phishing hoặc trang độc hại.

Ví dụ nguy hiểm:

```java
String next = request.getParameter("next");
response.sendRedirect(next);
```

Không sử dụng trực tiếp giá trị trên. Một cách an toàn hơn là ánh xạ mã lựa chọn sang đường dẫn nội bộ đã biết:

```java
String destination = switch (request.getParameter("next")) {
    case "orders" -> request.getContextPath() + "/orders";
    case "profile" -> request.getContextPath() + "/profile";
    default -> request.getContextPath() + "/home";
};

response.sendRedirect(response.encodeRedirectURL(destination));
```

Nếu nghiệp vụ cần redirect đến URL ngoài, parse URL và kiểm tra scheme, host, port theo allowlist; không chỉ kiểm tra chuỗi bắt đầu bằng `https://trusted.example` vì hostname giả mạo có thể theo sau bằng ký tự hoặc domain khác. Từ chối CR/LF và dữ liệu bất thường trong URI. Không đưa access token, session ID hoặc thông tin bí mật vào query string của URL redirect.

## 18. Reverse proxy, forwarded header và redirect HTTPS

Trong production, TLS thường kết thúc ở reverse proxy hoặc load balancer. Client truy cập `https://shop.example.com`, nhưng proxy có thể kết nối backend Tomcat bằng HTTP. Nếu Tomcat không được cấu hình nhận biết scheme gốc, ứng dụng có thể nghĩ request là HTTP và tạo redirect về `http://...`, hoặc phát cookie thiếu thuộc tính `Secure`.

Các header thường gặp:

- `Forwarded` theo RFC 7239, ví dụ `proto=https;host=shop.example.com`.
- `X-Forwarded-Proto` cho biết scheme client dùng ở chặng ngoài.
- `X-Forwarded-Host` cho biết host gốc.
- `X-Forwarded-For` chứa địa chỉ client qua chuỗi proxy.

Các header này có thể bị client giả mạo nếu proxy không xóa giá trị đầu vào và ghi lại giá trị tin cậy. Tomcat chỉ nên tin forwarded header từ proxy nằm trong danh sách internal/trusted proxy. Có thể cấu hình `RemoteIpValve` để cập nhật thông tin remote address, scheme, secure và server name theo header đã được xác thực nguồn.

Ví dụ cấu hình minh họa trong `server.xml`:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Valve
        className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10\.20\.0\.\d+"
        remoteIpHeader="x-forwarded-for"
        protocolHeader="x-forwarded-proto"
        hostHeader="x-forwarded-host" />

    <Host name="shop.example.com" appBase="webapps" />
</Engine>
```

Địa chỉ regex là ví dụ; hãy thay bằng dải IP proxy thật. Cấu hình proxy phải ghi đè forwarded header do client gửi trước khi chuyển tiếp. Nếu không, client có thể giả mạo scheme/host/IP và ảnh hưởng đến redirect, URL tuyệt đối, cookie hoặc log.

Sau khi cấu hình, kiểm tra trong ứng dụng các giá trị `request.getScheme()`, `request.isSecure()`, `request.getServerName()` và `request.getServerPort()`. Không sửa thủ công các giá trị này trong từng Servlet để bù cho một trust configuration sai.

## 19. Cookie, cache và redirect

Redirect và cookie thường được sử dụng cùng nhau trong luồng đăng nhập. Ví dụ server xác thực thành công, đổi session ID, gửi cookie session mới rồi trả redirect đến trang tài khoản. Browser lưu cookie từ response redirect và gửi cookie trong request tiếp theo nếu các thuộc tính phù hợp.

Với dữ liệu nhạy cảm, response đăng nhập và redirect nên có chính sách cache phù hợp, thường là `Cache-Control: no-store`. Không để shared cache lưu response có nội dung riêng tư hoặc header `Set-Cookie` ngoài ý muốn. Khi response thay đổi theo header như `Accept-Language`, cần dùng `Vary: Accept-Language` để cache không dùng nhầm representation.

Redirect không tự xóa cookie cũ. Nếu logout, server cần invalidate session và gửi `Set-Cookie` hết hạn với đúng tên, Domain và Path. Nếu chuyển sang domain khác, browser có thể không gửi cookie cũ đến đích vì cookie được ràng buộc theo domain; không truyền session ID qua query string để “giải quyết” việc này.

## 20. Giới hạn header và cookie trong Tomcat

Header và cookie đều được gửi trong request header, vì vậy chịu giới hạn kích thước request header của Connector. Các cookie lớn hoặc quá nhiều cookie có thể khiến request vượt giới hạn và bị Tomcat hoặc proxy từ chối trước khi Servlet chạy.

Một số cấu hình thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| `maxHttpRequestHeaderSize` | Giới hạn tổng kích thước request line và request headers ở các phiên bản hỗ trợ. |
| `maxHeaderCount` | Giới hạn số lượng header được chấp nhận. |
| `maxCookieCount` | Giới hạn số cookie được parse; thuộc tính nằm trong cấu hình CookieProcessor ở các phiên bản hỗ trợ. |

Ví dụ minh họa Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
```

Không tăng giới hạn chỉ để che một cookie phình to do lưu quá nhiều dữ liệu trong session phía client. Cookie nên nhỏ, chứa định danh hoặc tùy chọn tối thiểu; dữ liệu nghiệp vụ giữ ở server. Đồng thời kiểm tra giới hạn tương ứng ở CDN, reverse proxy, load balancer và browser vì request phải vượt qua tất cả các tầng.

## 21. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Người dùng liên tục bị đăng xuất | Cookie session không được gửi, Path/Domain sai, Secure không phù hợp với TLS proxy hoặc session hết hạn. | Kiểm tra `Set-Cookie`, request `Cookie`, scheme mà Tomcat nhận và session timeout. |
| Cookie được tạo nhưng browser không lưu | Domain/Path không khớp, `SameSite=None` thiếu Secure, browser chặn third-party cookie hoặc response bị proxy sửa. | Xem developer tools của browser và response thực tế ở client. |
| JavaScript không đọc được cookie | Cookie có `HttpOnly`. | Đây là hành vi mong muốn với session cookie; dùng server API thay vì hạ bảo vệ. |
| Cookie bị gửi đến subdomain không mong muốn | Thuộc tính `Domain` quá rộng. | Chuyển sang host-only cookie nếu không cần chia sẻ. |
| Logout xong vẫn còn session | Chỉ xóa cookie mà chưa invalidate session hoặc xóa sai Path/Domain. | Gọi `session.invalidate()` và gửi cookie hết hạn với cùng phạm vi. |
| Redirect về HTTP sau khi đăng nhập HTTPS | Tomcat không nhận biết scheme gốc do TLS kết thúc tại proxy hoặc forwarded header không được tin đúng cách. | Kiểm tra RemoteIpValve, proxy header và `request.isSecure()`. |
| POST bị đổi thành GET sau redirect | Dùng 301/302 và client áp dụng hành vi lịch sử. | Dùng 303 cho Post/Redirect/Get hoặc 307/308 nếu cần giữ method/body. |
| Redirect đến domain lạ | URL đích được lấy trực tiếp từ input client. | Dùng allowlist đích và từ chối open redirect. |
| Request trả 400 khi cookie tăng kích thước | Tổng request header vượt giới hạn Tomcat hoặc proxy. | Đo kích thước Cookie header, giảm dữ liệu cookie và đối chiếu giới hạn từng tầng. |
| Có nhiều `Set-Cookie` nhưng chỉ cookie cuối còn | Ứng dụng dùng `setHeader` nhiều lần cho cùng tên. | Dùng `addCookie()` hoặc `addHeader("Set-Cookie", ...)` cho từng cookie. |

Khi điều tra cookie, cần xem response `Set-Cookie` ở browser và request `Cookie` ở lần gọi tiếp theo. Khi điều tra redirect, xem status code, `Location`, scheme/host mà Tomcat nhìn thấy và request thực tế sau redirect. Log phía server có thể không chứa cookie đầy đủ vì nhiều ứng dụng chủ động che dữ liệu nhạy cảm.

## 22. Checklist triển khai production

- Đọc request header bằng Servlet API và kiểm tra mọi giá trị do client gửi.
- Dùng `setHeader` và `addHeader` đúng mục đích; không gộp nhiều `Set-Cookie` bằng dấu phẩy.
- Thiết lập content type, charset và cache policy trước khi response commit.
- Dùng cookie nhỏ, không lưu dữ liệu nghiệp vụ hoặc secret thô phía client.
- Bật `Secure` và `HttpOnly` cho session cookie; chọn `SameSite` theo luồng xác thực thực tế.
- Giới hạn Domain và Path đúng nhu cầu; không xem chúng là ranh giới bảo mật.
- Đổi session ID sau đăng nhập; invalidate session khi logout.
- Xóa cookie với đúng tên, Domain và Path; phân biệt cookie expiry với server session timeout.
- Dùng `encodeURL`/`encodeRedirectURL` nếu cần hỗ trợ URL rewriting; ưu tiên cookie session.
- Chọn status redirect theo semantics: 303 cho Post/Redirect/Get, 307/308 khi cần giữ method/body.
- Không redirect đến URL do client cung cấp nếu chưa kiểm tra allowlist.
- Cấu hình forwarded header chỉ từ proxy tin cậy và bảo đảm proxy ghi đè giá trị client gửi.
- Kiểm tra giới hạn header/cookie ở Tomcat, proxy, load balancer và browser.
- Không ghi session ID, access token hoặc cookie nhạy cảm vào log.
- Kiểm thử luồng login, logout, SSO, callback, redirect HTTPS và browser chặn third-party cookie.

Cookie, header và redirect phối hợp để duy trì trạng thái client, truyền metadata và điều hướng giữa các tài nguyên HTTP. Khi dùng đúng Servlet API, giới hạn phạm vi cookie, bảo vệ session, chọn status redirect phù hợp và thiết lập trust boundary cho reverse proxy, ứng dụng Tomcat sẽ xử lý luồng HTTP nhất quán và an toàn hơn.
