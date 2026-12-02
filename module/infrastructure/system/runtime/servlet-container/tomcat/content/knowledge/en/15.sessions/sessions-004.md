# Cookie session với Secure, HttpOnly và SameSite

## 1. Mục tiêu bài học

Apache Tomcat quản lý phiên làm việc (HTTP session) cho từng web application. Trong cách phổ biến nhất, browser lưu một cookie chứa định danh phiên, thường có tên JSESSIONID, rồi gửi lại định danh này trong những request tiếp theo. Nếu định danh phiên bị lộ hoặc bị sử dụng sai ngữ cảnh, kẻ tấn công có thể chiếm phiên ngay cả khi mật khẩu người dùng không bị lộ.

Bài học tập trung vào ba thuộc tính bảo vệ session cookie: Secure, HttpOnly và SameSite. Chúng hoạt động ở browser, phải được cấu hình phù hợp với TLS, context path, reverse proxy và kiến trúc xác thực của ứng dụng.

Sau bài này, người học có thể:

- Phân biệt đối tượng HttpSession ở phía server với session ID lưu trên cookie ở client.
- Đọc chính xác Set-Cookie và Cookie headers, hiểu vai trò của Path, Domain, Max-Age bên cạnh ba thuộc tính bảo mật.
- Giải thích Secure, HttpOnly và SameSite ngăn được những kiểu rủi ro nào, cùng những giới hạn của từng thuộc tính.
- Chọn SameSite=Strict, Lax hoặc None cho một luồng đăng nhập, điều hướng và tích hợp cross-site.
- Cấu hình session cookie trong WEB-INF/web.xml, Tomcat Context và CookieProcessor trên Tomcat 10.1.
- Hiểu cách HTTPS termination tại reverse proxy ảnh hưởng request.isSecure() và Secure flag.
- Tạo, đổi ID và vô hiệu hóa session an toàn khi đăng nhập, đăng xuất và nâng quyền.
- Kiểm thử cookie bằng DevTools, curl và các tình huống cross-site có kiểm soát.
- Chẩn đoán việc browser không lưu cookie, mất đăng nhập sau redirect, cookie không gửi trong iframe hoặc JavaScript không đọc được JSESSIONID.

Ví dụ chính dùng Tomcat 10.1, Servlet API Jakarta 6.0 và ứng dụng shop.war triển khai tại /shop. Với Tomcat 9, các lớp Servlet sử dụng namespace javax.servlet thay vì jakarta.servlet và tùy chọn cấu hình cần đối chiếu tài liệu đúng nhánh.

## 2. HttpSession và JSESSIONID: trạng thái nằm ở đâu?

HTTP là giao thức request/response. Nếu không có cơ chế nhận diện bổ sung, hai request độc lập không tự xác định được chúng thuộc về cùng một người dùng. HttpSession là cơ chế Servlet giúp web application liên kết nhiều request với một phiên logic.

Trong mô hình session bằng cookie:

1. Client gọi endpoint cần phiên.
2. Ứng dụng gọi request.getSession() khi cần tạo hoặc lấy session.
3. Nếu phải tạo phiên mới, Tomcat sinh một session ID khó đoán, lưu trạng thái phiên trong Session Manager của ứng dụng.
4. Response có thể gửi Set-Cookie chứa JSESSIONID để browser ghi nhớ ID.
5. Browser gửi Cookie: JSESSIONID=... ở các request phù hợp với domain, path và chính sách cookie.
6. Tomcat dùng ID nhận được để tìm HttpSession tương ứng. Nếu không có session hợp lệ, ứng dụng phải xử lý như request chưa có phiên hoặc chưa xác thực.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Connector/Context
    participant S as Session Manager
    participant A as Web application
    B->>T: GET /shop/profile
    T->>A: Request không có session ID
    A->>S: getSession() nếu nghiệp vụ cần
    S-->>A: Session mới và ID ngẫu nhiên
    A-->>T: Response
    T-->>B: Set-Cookie: JSESSIONID=...; Secure; HttpOnly; SameSite=Lax
    B->>T: GET /shop/cart + Cookie: JSESSIONID=...
    T->>S: Tìm session theo ID
    S-->>T: HttpSession tương ứng
    T->>A: Xử lý request với session
    A-->>B: Response
~~~

Điểm mấu chốt: cookie thường chỉ chứa session ID, không chứa toàn bộ thuộc tính HttpSession. Dữ liệu như userId, giỏ hàng hay trạng thái xác thực thường được server lưu trong Session Manager hoặc kho session bên ngoài tùy kiến trúc. Một số framework dùng cơ chế token/cookie tự chứa khác, nhưng không được nhầm chúng với cookie HttpSession chuẩn của Tomcat.

### 2.1. Ví dụ header trên đường truyền

Response sau khi session được tạo:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=a1b2c3d4example; Path=/shop; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html;charset=UTF-8
~~~

Request tiếp theo:

~~~http
GET /shop/orders HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=a1b2c3d4example
~~~

Các thuộc tính Secure, HttpOnly, SameSite, Path và Domain là chỉ dẫn nằm trong Set-Cookie ở response. Khi browser gửi request lại, header Cookie thường chỉ chứa cặp tên=giá trị; không gửi lại các flag đó. Do đó không thể nhìn Cookie header của một request rồi kết luận cookie trước đây đã được cấp với Secure hay SameSite nào.

ID a1b2c3d4example chỉ là minh họa; không dùng giá trị tĩnh, tuần tự hoặc có thể đoán làm session ID thực tế.

### 2.2. Phiên chưa chắc đồng nghĩa đã đăng nhập

HttpSession có thể tồn tại trước khi người dùng đăng nhập, ví dụ để lưu giỏ hàng hoặc thông tin đa bước. Việc có JSESSIONID không chứng minh request đã được xác thực.

Ứng dụng phải kiểm tra trạng thái xác thực và quyền truy cập phía server; không cấp quyền chỉ vì request chứa một cookie mang tên JSESSIONID. Một ID hợp lệ nhưng thuộc session vô danh vẫn chỉ đại diện cho một phiên vô danh.

## 3. Các thành phần của một session cookie

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| Name | JSESSIONID | Tên cookie mà Tomcat hoặc ứng dụng sử dụng để nhận diện session |
| Value | ID khó đoán | Khóa tra cứu session trong Session Manager |
| Path | /shop | Phạm vi URL path browser sẽ gửi cookie |
| Domain | Không khai báo | Mặc định host-only, chỉ áp dụng cho hostname đã cấp cookie |
| Secure | Có | Browser chỉ gửi cookie qua kênh HTTPS bảo mật, với một số ngoại lệ localhost phụ thuộc trình duyệt |
| HttpOnly | Có | Ngăn JavaScript trong trang đọc cookie qua các API như document.cookie |
| SameSite | Lax | Giới hạn gửi cookie trong các request cross-site theo quy tắc tương ứng |
| Max-Age/Expires | Không khai báo | Thường là session cookie ở phía browser, không đặt thời hạn tồn tại tuyệt đối trên đĩa theo header |

Thuộc tính không thể thay thế cho nhau. Secure không che cookie khỏi JavaScript; HttpOnly không chặn trình duyệt tự động gửi cookie; SameSite không mã hóa nội dung; Path không tạo ranh giới phân quyền.

### 3.1. Set-Cookie khác với Cookie

Set-Cookie do server trả về để tạo/cập nhật cookie. Cookie do browser gửi khi thực hiện request đủ điều kiện. Một response có thể chứa nhiều header Set-Cookie. Không gộp các Set-Cookie thành một header phân cách bằng dấu phẩy theo cách tùy tiện.

Cookie không được lưu nếu browser từ chối chính sách của nó, ví dụ SameSite=None nhưng thiếu Secure trên các browser hiện đại, domain không hợp lệ hoặc cookie bị chặn bởi chính sách third-party cookies.

## 4. Secure: chỉ gửi session ID trên kết nối bảo mật

Flag Secure báo browser chỉ gửi cookie trên kết nối được xem là bảo mật, thường là HTTPS. Khi ứng dụng phục vụ qua Internet, session ID cần được bảo vệ trong quá trình truyền để tránh bị quan sát hoặc đánh cắp từ lưu lượng HTTP không mã hóa.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure
~~~

Với HTTPS:

~~~text
https://shop.example.com/shop/orders -> Browser có thể gửi JSESSIONID
~~~

Với HTTP thông thường:

~~~text
http://shop.example.com/shop/orders -> Browser không gửi Secure cookie
~~~

Không coi flag Secure là biện pháp thay thế TLS. Toàn bộ trang đăng nhập, các redirect liên quan và endpoint có dữ liệu người dùng phải dùng HTTPS, không chỉ endpoint đầu tiên cấp cookie.

### 4.1. Secure không tự bật HTTPS

Đặt Secure trên cookie không tự tạo chứng chỉ TLS, không redirect HTTP thành HTTPS và không bảo đảm mọi request khác đều an toàn. Nếu server vẫn cho phép người dùng gửi credentials bằng HTTP, vẫn có nguy cơ lộ thông tin.

Trong production nên:

- Dùng HTTPS trên đường đi công khai của người dùng.
- Redirect HTTP sang HTTPS tại reverse proxy hoặc tầng ứng dụng phù hợp trước khi thiết lập phiên xác thực.
- Cân nhắc HSTS cho hostname đã vận hành HTTPS ổn định, sau khi đánh giá subdomain và rollback.
- Không truyền session ID qua URL, query string hoặc log truy cập.
- Không gửi session ID nhạy cảm đến endpoint hoặc subdomain không cần thiết.

### 4.2. Lưu ý môi trường local

Một số browser có ngoại lệ đối với localhost khi kiểm tra Secure cookie; không dựa vào ngoại lệ đó cho môi trường staging/production. Khi kiểm thử bảo mật, dùng hostname và HTTPS tương đương cấu hình thật.

Nếu ứng dụng bật Secure=true nhưng developer truy cập http://127.0.0.1:8080, browser có thể không lưu hoặc không gửi cookie như mong đợi. Đây có thể là hậu quả chính xác của chính sách bảo mật, không phải lỗi Session Manager.

## 5. HttpOnly: giảm rủi ro JavaScript đọc session ID

HttpOnly khiến cookie không hiển thị qua document.cookie và các API JavaScript có thể đọc cookie của trang. Nó giúp giảm khả năng kẻ tấn công trích xuất session ID qua một lỗ hổng XSS đơn giản.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; HttpOnly
~~~

Giả sử JavaScript trong trang thực thi:

~~~javascript
console.log(document.cookie);
~~~

Nếu JSESSIONID có HttpOnly, giá trị JSESSIONID không được trả về trong chuỗi document.cookie. Các cookie khác không có HttpOnly vẫn có thể được hiển thị.

Tuy nhiên, HttpOnly **không** chặn browser tự gắn JSESSIONID vào request phù hợp. Một script độc hại chạy cùng origin vẫn có thể gọi fetch đến endpoint của ứng dụng và browser có thể đính kèm cookie theo quy tắc credentials/SameSite. Vì vậy HttpOnly không làm XSS vô hại và không thay thế xử lý input, output escaping, Content Security Policy hay kiểm tra phân quyền server-side.

### 5.1. Giá trị mặc định trên Tomcat

Trong Tomcat 10.1, Context có thuộc tính useHttpOnly, mặc định true. Do đó session cookie do Tomcat tạo thường đã mang HttpOnly. Tuy nhiên cần xác minh response thực tế, vì phiên bản Tomcat, cấu hình Context, API ứng dụng, custom session handler và reverse proxy có thể thay đổi kết quả.

Nếu một ứng dụng chủ động tạo cookie khác để lưu preference, flag HttpOnly của session cookie không tự động có nghĩa là mọi cookie của ứng dụng đều có HttpOnly. Phải đặt thuộc tính phù hợp cho từng cookie theo mục đích.

### 5.2. Khi nào một cookie không nên HttpOnly?

Một số cookie hiển thị ngôn ngữ hoặc UI preference có thể được JavaScript phía browser đọc nếu thiết kế yêu cầu. Cookie định danh phiên xác thực không nên cần JavaScript đọc trực tiếp; thông tin mà frontend cần nên được trả qua API được bảo vệ thay vì đọc JSESSIONID.

Không tắt HttpOnly chỉ để frontend “biết user đã đăng nhập”. Frontend có thể gọi endpoint /me hoặc /session-status và hiển thị trạng thái trả về, trong khi session ID vẫn được giữ ngoài tầm đọc trực tiếp của script.

## 6. SameSite: quy tắc gửi cookie giữa các site

SameSite kiểm soát khi nào browser gửi cookie trong một request được xem là cùng site (same-site) hay khác site (cross-site). Nó đặc biệt quan trọng đối với rủi ro CSRF và các luồng tích hợp đăng nhập hoặc nhúng ứng dụng.

Khái niệm site không hoàn toàn giống origin:

- Origin thường phân biệt scheme, hostname và port.
- Site theo browser hiện đại thường dựa trên scheme và registrable domain (eTLD+1); subdomain cùng registrable domain có thể là same-site nhưng khác origin.
- Hai trang có cùng hostname nhưng khác scheme HTTP/HTTPS có thể bị xem là cross-site trong cơ chế schemeful same-site.

Ví dụ https://app.example.com và https://api.example.com thường cùng site nhưng khác origin. Dù SameSite cho phép cookie, JavaScript gọi API khác origin vẫn chịu chính sách CORS và quy tắc credentials của fetch.

### 6.1. Bốn chế độ cần phân biệt

| Cấu hình | Ý nghĩa | Hệ quả thường gặp |
|---|---|---|
| SameSite=Strict | Chỉ gửi cookie cho ngữ cảnh same-site | Hạn chế cross-site mạnh; người dùng mở link từ site ngoài có thể chưa được nhận diện trong request đầu |
| SameSite=Lax | Gửi cookie khi same-site; có thể gửi khi điều hướng top-level cross-site bằng phương thức an toàn như GET | Thường cân bằng bảo mật và trải nghiệm cho web app thông thường |
| SameSite=None | Cho phép cookie trong ngữ cảnh cross-site theo chính sách browser | Browser hiện đại thường yêu cầu đồng thời Secure; vẫn có thể chịu chặn third-party cookie |
| Không có SameSite | Server không chỉ định chính sách | Phụ thuộc mặc định và phiên bản browser; không được coi là giống hệt Lax tường minh |

Tomcat Rfc6265CookieProcessor dùng giá trị cấu hình sameSiteCookies: unset, lax, strict hoặc none. Trong Tomcat 10.1, giá trị mặc định của thuộc tính này là unset, tức Tomcat không tự thêm SameSite cho cookie được processor xử lý nếu không được cấu hình.

### 6.2. SameSite=Strict

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Strict
~~~

Nếu người dùng đang đăng nhập vào shop.example.com và nhấn một link từ website khác trỏ tới trang đơn hàng, browser có thể không gửi session cookie ở request điều hướng ban đầu do ngữ cảnh cross-site. Kết quả có thể là trang được coi như chưa đăng nhập ở lần tải đầu.

Strict phù hợp khi ưu tiên hạn chế cross-site cao và đã kiểm tra luồng điều hướng thực tế. Nó có thể gây bất tiện cho link trong email, search engine, hệ thống thanh toán hoặc cổng SSO.

### 6.3. SameSite=Lax

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Lax thường gửi cookie trong request same-site và trong một số điều hướng top-level từ site khác dùng phương thức HTTP an toàn, điển hình GET khi người dùng nhấn link.

Ngược lại, một form POST cross-site hoặc một iframe cross-site thường không được gửi cookie Lax theo cơ chế mặc định. Đây là một lớp giảm rủi ro CSRF, không phải bảo đảm toàn diện: GET vẫn có thể mang cookie khi điều hướng top-level, nên mọi endpoint thay đổi trạng thái phải tuân thủ semantics HTTP và có biện pháp chống CSRF phù hợp.

Browser có thể áp dụng biến thể mặc định cho cookie không khai báo SameSite. Đừng dựa vào các ngoại lệ tương thích của browser; đặt SameSite tường minh khi chính sách cần dự đoán được.

### 6.4. SameSite=None

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=None
~~~

None cho phép browser gửi cookie trong ngữ cảnh cross-site nếu các điều kiện khác thỏa mãn. Cookie này phải đi kèm Secure để được browser hiện đại chấp nhận. Dù có SameSite=None; Secure, browser vẫn có thể từ chối cookie theo chính sách chống third-party tracking, chế độ riêng tư, chặn cookie bên thứ ba hoặc cơ chế partitioned cookies.

Các trường hợp có thể cần đánh giá None:

- Web application được nhúng trong iframe trên site khác.
- Ứng dụng phải hỗ trợ luồng POST cross-site xác thực qua cookie.
- Một tích hợp liên domain được thiết kế rõ và không thể dùng cơ chế thay thế.

Không chọn None chỉ để khắc phục mọi lỗi mất session. Hãy xác định request bị xem là cross-site vì lý do gì, có thật sự cần cookie trong ngữ cảnh đó không, rồi bổ sung bảo vệ CSRF, kiểm tra Origin/Referer phù hợp và các kiểm soát xác thực khác.

### 6.5. Ma trận tình huống

Giả sử browser đang giữ JSESSIONID của https://shop.example.com/shop với Path=/shop, cookie có Secure và HttpOnly:

| Tình huống request | Strict | Lax | None |
|---|---|---|---|
| Người dùng truy cập tiếp một trang cùng site | Gửi nếu khớp Path/Domain | Gửi | Gửi |
| Người dùng nhấp link GET từ website khác tới shop | Thường không gửi ở request đầu | Thường gửi vì là top-level navigation an toàn | Có thể gửi |
| Website khác tự submit POST tới shop | Không | Không theo Lax tường minh | Có thể gửi |
| Shop nằm trong iframe của website khác | Không | Không | Có thể gửi nếu browser cho phép third-party cookie |
| Script từ site khác gọi fetch tới shop | Không | Không theo ngữ cảnh cross-site | Chỉ có thể gửi khi credentials, CORS và browser policy phù hợp |

Bảng này minh họa quy tắc SameSite thông thường; kết quả còn phụ thuộc domain, path, scheme, trạng thái cookie, loại navigation và chính sách browser. SameSite không phải phép thay thế toàn bộ cơ chế kiểm soát truy cập.

## 7. SameSite không thay thế CSRF protection

CSRF là tình huống một trang do kẻ tấn công kiểm soát khiến browser của nạn nhân gửi request tới ứng dụng đang có phiên xác thực. Khi browser tự gắn cookie vào request, server có thể nhầm request do chính người dùng chủ động thực hiện.

SameSite giúp giảm những trường hợp cross-site, nhưng:

- Same-site không đồng nghĩa cùng origin. Một subdomain khác có thể vẫn thuộc cùng site nhưng không đáng tin cậy.
- GET top-level navigation với Lax có thể vẫn mang cookie, nên GET không được dùng để thực hiện thanh toán, xóa dữ liệu hoặc đổi mật khẩu.
- SameSite=None cho phép các request cross-site có cookie theo chính sách browser, đòi hỏi bảo vệ CSRF rõ ràng.
- Một số ngữ cảnh legacy hoặc browser policy có hành vi khác nhau.
- XSS trong origin của ứng dụng không được giải quyết bằng SameSite.

Các biện pháp nên kết hợp gồm:

1. Dùng token chống CSRF có kiểm chứng phía server hoặc cơ chế framework tương đương cho request thay đổi trạng thái.
2. Kiểm tra Origin/Referer hoặc Fetch Metadata phù hợp với chính sách của endpoint.
3. Tuân thủ semantics GET/HEAD không thay đổi trạng thái quan trọng.
4. Xác thực và phân quyền server-side cho mọi thao tác.
5. Thiết kế CORS chặt chẽ, không cho phép credential tùy tiện từ origin không tin cậy.

Secure, HttpOnly và SameSite là những lớp bổ sung cho nhau, không phải bộ ba tự động khiến mọi request an toàn.

## 8. Cấu hình session cookie bằng WEB-INF/web.xml

Servlet Specification cho phép ứng dụng khai báo session-config trong deployment descriptor. Cách này phù hợp khi muốn cookie theo phiên có Secure và HttpOnly nhất quán với một web application. Ví dụ cho Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Shop Web Application</display-name>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <name>JSESSIONID</name>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

</web-app>
~~~

Giải thích:

- session-timeout là thời gian timeout của HttpSession, đơn vị phút trong web.xml.
- cookie-config/name xác định tên session tracking cookie; JSESSIONID là tên phổ biến.
- cookie-config/http-only đặt thuộc tính HttpOnly.
- cookie-config/secure yêu cầu cookie session được tạo với Secure, kể cả khi ứng dụng nhận request HTTP ở backend.
- tracking-mode COOKIE yêu cầu cơ chế theo dõi session bằng cookie, tránh phụ thuộc URL rewriting với session ID trong URL.

Không nên đổi tên JSESSIONID hoặc Path chỉ vì mục đích làm khó người khác đoán tên cookie; độ bảo mật đến từ ID đủ ngẫu nhiên, TLS, thuộc tính cookie và kiểm soát phiên. Nếu cần đổi tên theo chính sách, phải kiểm thử cân bằng tải, reverse proxy, authentication framework và các thành phần đọc cookie đó.

### 8.1. SameSite không phải thẻ cookie-config phổ thông trong web.xml

Trong Tomcat 10.1, cách cấu hình SameSite rõ ràng và quen thuộc là Rfc6265CookieProcessor nằm trong Context, không phải thêm một phần tử same-site tùy ý vào web.xml.

Ví dụ sau **không** phải cấu hình hợp lệ để sao chép vào schema Servlet 6.0:

~~~xml
<!-- Sai: không tự tạo thẻ này trong cookie-config -->
<cookie-config>
    <same-site>Lax</same-site>
</cookie-config>
~~~

Nếu thêm phần tử XML không thuộc schema, web.xml có thể không hợp lệ hoặc cấu hình không được container áp dụng. Hãy chọn thuộc tính được chính Servlet API hoặc Tomcat documentation hỗ trợ.

### 8.2. Session timeout khác cookie lifetime

session-timeout=30 không đồng nghĩa browser tự xóa cookie JSESSIONID đúng sau 30 phút. Session timeout do Session Manager tính dựa trên thời gian không hoạt động theo quy tắc của server; session ID có thể vẫn nằm trong browser khi session đã hết hạn.

Sau khi session hết hạn, browser có thể tiếp tục gửi JSESSIONID cũ. Server không được tự xem ID đó là một phiên xác thực còn tồn tại; ứng dụng thường nhận được request không có HttpSession hợp lệ và phải xử lý lại luồng đăng nhập.

Nếu cookie không có Max-Age hoặc Expires, browser thường xem nó là session cookie, nhưng một số browser có khả năng khôi phục session qua tính năng restore. Vì vậy, không dùng thời gian sống của cookie phía client làm ranh giới duy nhất bảo vệ phiên.

## 9. Cấu hình SameSite bằng Rfc6265CookieProcessor

Tomcat 10.1 dùng Rfc6265CookieProcessor để parse Cookie header nhận vào và ghi Set-Cookie khi application/container tạo cookie qua các API chuẩn. Có thể đặt một CookieProcessor riêng bên trong Context.

Ví dụ cho SameSite=Lax:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Ví dụ cho SameSite=Strict:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="strict" />
</Context>
~~~

Ví dụ cho ứng dụng thật sự cần cookie cross-site:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="none" />
</Context>
~~~

Trong trường hợp none, bảo đảm cookie thực tế có Secure và toàn bộ luồng client dùng HTTPS; nếu thiếu Secure, browser hiện đại thường từ chối cookie SameSite=None.

### 9.1. Vị trí đặt Context

Tomcat thường hỗ trợ Context descriptor riêng ngoài WAR, ví dụ:

~~~text
CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── shop.xml
~~~

Nội dung shop.xml:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Tên descriptor shop.xml tương ứng với Context /shop trong trường hợp triển khai tự động thông thường. Nếu ứng dụng đóng gói META-INF/context.xml và Host cho phép cấu hình Context nhúng, CookieProcessor cũng có thể được khai báo ở đó. Tuy nhiên, chính sách copyXML/deployXML và Context descriptor của môi trường có thể ảnh hưởng file thực sự được áp dụng.

Khi cấu hình CookieProcessor ở CATALINA_BASE/conf/context.xml dùng chung, thay đổi có thể ảnh hưởng nhiều web application; hãy ưu tiên cấu hình theo từng Context nếu các ứng dụng có chính sách SameSite khác nhau.

### 9.2. Các giá trị sameSiteCookies

| Giá trị trong Context | Header Set-Cookie dự kiến | Ghi chú |
|---|---|---|
| unset | Không thêm SameSite từ CookieProcessor | Mặc định theo tài liệu Tomcat 10.1 |
| lax | SameSite=Lax | Thường phù hợp web app thông thường |
| strict | SameSite=Strict | Cần kiểm tra luồng điều hướng từ site ngoài |
| none | SameSite=None | Cần Secure và kiểm tra third-party cookie restrictions |

CookieProcessor hoạt động với cookie do ứng dụng/container ghi qua cơ chế tương ứng, không chỉ riêng JSESSIONID. Vì vậy cấu hình sameSiteCookies có thể ảnh hưởng cookie nghiệp vụ khác do response.addCookie tạo. Nếu một ứng dụng có nhiều loại cookie cần chính sách khác nhau, phải kiểm tra API Servlet phiên bản đang dùng và cách container/framework tạo header để áp dụng đúng theo từng cookie.

Đừng cho rằng sửa CookieProcessor đã tự bổ sung Secure và HttpOnly cho mọi cookie. Ba thuộc tính cần kiểm soát và xác minh độc lập.

### 9.3. Servlet 6.0 có API đặt thuộc tính cookie tùy chọn

Jakarta Servlet 6.0 bổ sung SessionCookieConfig.setAttribute để đặt một thuộc tính tùy ý của session cookie ở giai đoạn khởi tạo ứng dụng. Ví dụ minh họa trong ServletContextListener:

~~~java
package com.example.shop;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class SessionCookiePolicy implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        SessionCookieConfig config = event.getServletContext()
                .getSessionCookieConfig();
        config.setHttpOnly(true);
        config.setSecure(true);
        config.setAttribute("SameSite", "Lax");
    }
}
~~~

Các setter này chỉ được gọi trong giai đoạn cho phép cấu hình ServletContext trước khi Context hoàn tất khởi tạo; gọi muộn có thể gây IllegalStateException. Đây là API chuẩn Servlet 6.0, không khả dụng dưới cùng hình thức trên các Servlet API cũ hơn.

Nếu dùng cả SessionCookieConfig.setAttribute("SameSite", ...) và CookieProcessor.sameSiteCookies, cần kiểm tra thứ tự áp dụng và Set-Cookie thực tế trên bản Tomcat/framework đang chạy. Tránh cấu hình hai chính sách mâu thuẫn ở nhiều tầng rồi đoán tầng nào được ưu tiên.

### 9.4. Cấu hình HttpOnly ở cấp Tomcat

Context useHttpOnly của Tomcat quyết định việc đặt HttpOnly cho session cookies; mặc định true. Ví dụ:

~~~xml
<Context useHttpOnly="true" />
~~~

Cần phân biệt useHttpOnly với CookieProcessor.sameSiteCookies và cookie-config/secure. Tomcat không dùng thuộc tính tên sessionCookieSecure như một thay thế mặc nhiên cho cookie-config/secure của Servlet. Khi muốn luôn tạo Secure session cookie, dùng phần tử secure trong web.xml hoặc SessionCookieConfig.setSecure(true), đồng thời bảo đảm HTTPS thực sự trên đường client.

## 10. Path và Domain: phạm vi gửi session cookie

Secure, HttpOnly và SameSite chỉ là một phần của phạm vi cookie. Browser còn quyết định gửi cookie theo hostname và đường dẫn.

### 10.1. Path mặc định theo Context

Với ứng dụng /shop, session cookie thường có Path phù hợp với Context:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Khi đó cookie được browser gửi tới các URL đủ điều kiện như /shop/orders. Nó không phải cookie toàn site / theo mặc định.

Nếu đặt cookie Path=/ để chia sẻ rộng, nhiều ứng dụng trên cùng hostname có thể nhận cùng tên cookie, dẫn đến va chạm session ID và rủi ro session fixation cao hơn. Tomcat có cảnh báo đặc biệt khi dùng sessionCookiePath="/" để chia sẻ session ID giữa nhiều Context.

Path không phải biện pháp ngăn một ứng dụng không đáng tin cậy cùng hostname truy cập cookie trong mọi trường hợp; browser và các ứng dụng cùng origin có thể ảnh hưởng lẫn nhau. Muốn cô lập ứng dụng không tin cậy, ưu tiên hostname hoặc môi trường triển khai riêng.

### 10.2. Domain host-only và domain chia sẻ

Nếu Set-Cookie không có Domain, cookie là host-only và chỉ gửi cho hostname cấp cookie, chẳng hạn shop.example.com.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Nếu server đặt Domain=example.com, cookie có thể được gửi tới các subdomain thỏa quy tắc browser:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Đừng mở rộng Domain chỉ để “tiện SSO”. Việc này khiến session ID đi tới nhiều host hơn mức cần thiết và tăng rủi ro nếu một subdomain kém tin cậy hoặc bị chiếm quyền.

Tomcat Context có sessionCookieDomain, sessionCookiePath và sessionCookieName để điều chỉnh những giá trị này. Nếu cấu hình Context override cookie-config của ứng dụng, kết quả cần được kiểm tra tại HTTP response thực tế.

### 10.3. Prefix bảo vệ tên cookie

Browser hiện đại có các prefix cookie đặc biệt:

- __Secure- yêu cầu cookie được tạo với Secure từ ngữ cảnh bảo mật theo quy tắc browser.
- __Host- yêu cầu Secure, Path=/ và không có Domain, nhằm ràng buộc cookie với hostname đã cấp.

Có thể cân nhắc đặt tên __Host-... cho cookie nhạy cảm nếu ứng dụng dùng root path, host-only cookie và kiến trúc hỗ trợ đầy đủ. Không áp dụng __Host- tùy tiện cho các ứng dụng chạy chung hostname với context path khác nhau, vì nó yêu cầu Path=/ và có thể gây va chạm phạm vi cookie.

Đổi tên session cookie để dùng prefix cần được kiểm thử với Servlet session tracking, proxy và framework; không tự thay đổi tên cookie bằng JavaScript.

## 11. HTTPS ở reverse proxy và Secure flag

Rất nhiều hệ thống production kết thúc TLS tại Nginx, HAProxy, ingress controller hoặc load balancer:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS 443| P[Trusted reverse proxy]
    P -->|HTTP 8080 trên mạng riêng| T[Tomcat Connector]
    T --> W[Web application /shop]
~~~

Browser thấy kết nối HTTPS; Tomcat có thể thấy kết nối HTTP từ proxy. Nếu không cấu hình nhận diện scheme gốc, request.isSecure() trong Tomcat có thể trả false. Hậu quả có thể là:

- Framework tự tạo redirect dùng http:// thay vì https://.
- Thành phần tạo cookie dựa vào request.isSecure() không tự gắn Secure khi cần.
- Các kiểm tra yêu cầu HTTPS nhận diện sai trạng thái.

Nếu session cookie luôn cần Secure, đặt secure=true trong cookie-config giúp loại bỏ phụ thuộc vào cách Tomcat nhìn thấy kết nối backend. Dù vậy vẫn phải cấu hình scheme/port chính xác cho redirect và các chức năng khác.

### 11.1. Dùng RemoteIpValve với proxy đáng tin cậy

Tomcat có RemoteIpValve để sử dụng thông tin forwarded từ reverse proxy, bao gồm X-Forwarded-Proto. Ví dụ khái quát tại Engine hoặc Host:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https" />
~~~

Đây là ví dụ cấu hình thành phần, không phải chính sách trust hoàn chỉnh. Trong production cần xác định chính xác các proxy đáng tin cậy bằng cấu hình internalProxies hoặc trustedProxies phù hợp với topology. Reverse proxy phải xóa/ghi đè forwarded headers đến từ client không đáng tin cậy để tránh spoofing scheme và IP.

Khi được thiết lập đúng, Tomcat có thể báo request.getScheme() là https và request.isSecure() là true cho request đã qua TLS ở proxy. Không đặt niềm tin vào X-Forwarded-Proto do người dùng Internet tự gửi.

### 11.2. Dùng scheme và secure tường minh trên Connector

Với Connector dành riêng cho lưu lượng từ một reverse proxy luôn tiếp nhận HTTPS ở phía client, có thể cấu hình:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           scheme="https"
           secure="true"
           proxyPort="443" />
~~~

Cấu hình này cho Tomcat biết cách biểu diễn scheme và secure trong request nhận qua Connector. Chỉ dùng khi mọi request qua Connector thực sự tương ứng với client HTTPS hoặc đã được kiểm soát chặt; nếu Connector còn nhận trực tiếp HTTP không an toàn, khai báo secure=true có thể tạo nhận định sai.

Không cho phép truy cập trực tiếp cổng backend từ Internet. Dùng firewall/security group, bind address hoặc mạng riêng để giới hạn đường đến Tomcat; nếu mạng nội bộ không đáng tin hoặc yêu cầu compliance, cân nhắc TLS cả trên đoạn proxy–Tomcat.

### 11.3. HSTS và chuyển hướng HTTP

HSTS gửi qua response HTTPS để yêu cầu browser ưu tiên HTTPS cho hostname về sau. Nó có thể bổ sung cho Secure cookie nhưng không thay thế Secure.

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Chỉ bật includeSubDomains hoặc preload khi mọi subdomain và quy trình khôi phục đều đáp ứng yêu cầu, vì sai cấu hình HSTS có thể gây gián đoạn truy cập. Việc chuyển hướng HTTP sang HTTPS cần được kiểm thử trước khi tạo session ở HTTP endpoint.

## 12. Xác thực, đổi session ID và logout

Ngay cả khi cookie có ba thuộc tính bảo vệ, một ứng dụng vẫn có thể dễ bị session fixation nếu giữ nguyên ID phiên trước/sau đăng nhập. Kẻ tấn công có thể cố khiến nạn nhân sử dụng một ID đã biết rồi chờ nạn nhân xác thực.

Servlet API cung cấp request.changeSessionId() để thay ID của session hiện tại mà vẫn giữ đối tượng session và các thuộc tính cần thiết.

### 12.1. Đổi ID sau khi xác thực thành công

Ví dụ phương thức xử lý sau khi credentials đã được kiểm tra bởi một dịch vụ xác thực đáng tin cậy:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class SessionSecurity {
    private SessionSecurity() {
    }

    public static void onAuthenticationSuccess(
            HttpServletRequest request, String userId) {
        HttpSession session = request.getSession(true);
        request.changeSessionId();
        session.setAttribute("authenticatedUserId", userId);
    }
}
~~~

Trong thực tế, nếu dùng cơ chế authentication của Servlet container hoặc framework, hãy kiểm tra nó đã thực hiện session ID rotation chưa để tránh xoay ID không cần thiết nhiều lần. Sau đăng nhập và khi nâng quyền đáng kể, việc cấp ID mới là một biện pháp quan trọng để chống session fixation.

### 12.2. Logout phải vô hiệu hóa trạng thái server

Ví dụ:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class LogoutHandler {
    private LogoutHandler() {
    }

    public static void logout(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
    }
}
~~~

Invalidate session khiến server không còn chấp nhận session ID đó làm một phiên hợp lệ. Ứng dụng có thể bổ sung Set-Cookie để xóa cookie trên browser nếu muốn:

~~~http
Set-Cookie: JSESSIONID=; Path=/shop; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

Để xóa đúng cookie, Path và Domain trong lệnh xóa phải khớp phạm vi của cookie đang được lưu. Không chỉ xóa cookie client rồi bỏ qua session server; session đã bị đánh cắp có thể vẫn tiếp tục dùng được nếu chưa bị vô hiệu hóa.

Không coi logout hoàn tất chỉ vì frontend đã xóa dữ liệu localStorage hoặc đổi trang.

### 12.3. Cookie session và URL rewriting

Servlet container có cơ chế theo dõi session qua URL rewriting khi ứng dụng cho phép và cookie không được dùng, thường biểu diễn session ID dưới dạng tham số đường dẫn:

~~~text
/shop/cart;jsessionid=opaque-id
~~~

Session ID trên URL có thể bị đưa vào browser history, log, đường dẫn copy hoặc hệ thống phân tích lưu lượng. Nếu ứng dụng chỉ hỗ trợ cookie, đặt:

~~~xml
<session-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Khi tắt URL session tracking, client từ chối cookie sẽ không thể duy trì session theo cách này. Đó thường là lựa chọn bảo mật có chủ đích đối với ứng dụng xác thực trên Internet.

## 13. Kiểm thử Set-Cookie bằng curl

Browser là nơi thực thi phần lớn chính sách Secure, HttpOnly, SameSite, Path và Domain. curl giúp quan sát header do server cấp nhưng không thay thế hoàn toàn kiểm thử browser thực tế, nhất là những trường hợp cross-site, third-party cookie và CORS.

Giả sử hệ thống có endpoint https://shop.example.com/shop/demo/session chỉ dùng để tạo session trong môi trường kiểm thử.

### 13.1. Kiểm tra response có tạo JSESSIONID không

~~~sh
curl -i https://shop.example.com/shop/demo/session
~~~

Tìm Set-Cookie trong response. Ví dụ chính sách kỳ vọng:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Nếu không thấy Set-Cookie:

- Endpoint có thực sự tạo HttpSession chưa? getSession(false) không tạo session mới.
- Session có được tạo trước khi response commit không?
- Browser hoặc proxy có đang sửa/xóa Set-Cookie không?
- Ứng dụng có dùng một loại cookie/session manager khác Tomcat mặc định không?

### 13.2. Kiểm tra nhiều request với cookie jar

Dùng cookie jar của curl để quan sát một client duy trì session:

~~~sh
curl -i -c cookies.txt \
  https://shop.example.com/shop/demo/session

curl -i -b cookies.txt \
  https://shop.example.com/shop/demo/session
~~~

File cookies.txt có thể chứa session ID hoạt động. Chỉ dùng trong môi trường kiểm thử được phép, hạn chế quyền đọc, không commit file vào Git, không gửi vào ticket hoặc chat công khai và xóa file theo quy trình sau khi kiểm tra.

curl không mô phỏng đầy đủ trình duyệt đối với SameSite và mọi chính sách privacy. Nếu curl gửi cookie trong một request mà browser không gửi, không nhất thiết có lỗi ở Tomcat; cần kiểm tra bối cảnh browser.

### 13.3. Phát hiện cờ Secure thiếu

Ở response HTTPS, nếu thấy:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; HttpOnly; SameSite=Lax
~~~

thì Secure đang thiếu. Kiểm tra web.xml cookie-config/secure, SessionCookieConfig.setSecure, framework tạo session, có nhiều app/context tương ứng với request hay không, và HTTPS termination tại proxy.

Đừng suy đoán Secure đã có vì request URL bắt đầu https://. Header trả về là bằng chứng cần kiểm tra.

### 13.4. Không lưu ID thật trong log kiểm thử

Nếu phải thu thập bằng chứng production, chỉ ghi:

- Tên cookie.
- Các flag Secure, HttpOnly, SameSite.
- Path, Domain và response status.
- Session ID đã che hoặc đã băm với cơ chế phù hợp, không thể đảo ngược.

Không chụp và chia sẻ nguyên giá trị JSESSIONID hoạt động. Người khác có ID còn hiệu lực có thể dùng nó để thử chiếm phiên.

## 14. Kiểm thử bằng DevTools của browser

Trong Chrome, Edge hoặc trình duyệt có DevTools tương đương:

1. Truy cập website qua HTTPS.
2. Mở tab Network và chọn request cấp cookie.
3. Xem Response Headers, đặc biệt các dòng Set-Cookie.
4. Xem thông báo blocked/rejected cookie nếu browser không chấp nhận.
5. Mở phần Application hoặc Storage để xem cookies hiện được lưu, cột Secure, HttpOnly, SameSite, Path và Domain.
6. Gửi request tiếp theo và xem Request Headers để xác định JSESSIONID có được đính kèm không.
7. Kiểm tra trang qua link external, form POST cross-site hoặc iframe nếu ứng dụng có các luồng này.

Nếu HttpOnly=true, JavaScript document.cookie không thấy JSESSIONID. Nhưng DevTools dành cho người vận hành vẫn có thể hiển thị metadata và giá trị cookie; HttpOnly không được thiết kế để giấu cookie khỏi chính người dùng máy đó hoặc công cụ debug.

### 14.1. Kiểm thử SameSite theo kịch bản

Kiểm tra ít nhất ba tình huống:

| Kịch bản | Thiết lập | Quan sát |
|---|---|---|
| Điều hướng top-level từ site khác | Nhấn link GET từ một trang ở domain khác tới /shop | Với Lax, session cookie thường được gửi; với Strict có thể bị bỏ |
| POST cross-site | Form POST từ site kiểm thử được phép tới /shop/action | Với Lax/Strict tường minh, session cookie không được gửi trong ngữ cảnh cross-site điển hình |
| Nhúng iframe cross-site | Nhúng /shop trong trang ở site khác | None có thể cần thiết nhưng browser vẫn có thể chặn third-party cookie |

Không thực hiện bài kiểm thử cross-site nhắm vào hệ thống không thuộc quyền quản lý. Với môi trường được phép, dùng các tài khoản thử nghiệm và endpoint vô hại để tránh thay đổi dữ liệu thật.

### 14.2. Cross-origin fetch và credentials

Giả sử frontend https://front.example.net gọi API https://shop.example.com. Đây là cross-site. Với fetch:

~~~javascript
fetch("https://shop.example.com/shop/api/me", {
    method: "GET",
    credentials: "include"
});
~~~

credentials: include cho phép browser cân nhắc gửi cookie và nhận credentialed response. Nó không ghi đè SameSite=Strict/Lax hoặc chính sách chặn third-party cookie. Server còn phải khai báo CORS phù hợp nếu JavaScript cần đọc response.

Ví dụ header server **chỉ** dành cho một origin đã được cho phép:

~~~http
Access-Control-Allow-Origin: https://front.example.net
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không dùng Access-Control-Allow-Origin: * cùng cơ chế cấp quyền đọc response có credentials. CORS không phải CSRF protection; một request vẫn có thể được gửi ngay cả khi browser chặn JavaScript đọc response, tùy loại request và cơ chế preflight.

Nếu API có thể được thiết kế chung site/origin với frontend, giải pháp đó thường giảm nhu cầu đặt SameSite=None và giảm phụ thuộc third-party cookie.

## 15. Ví dụ Servlet kiểm thử vòng đời session

Ví dụ dưới đây minh họa cách tạo session và đọc ID phía server. Chỉ dùng endpoint có khả năng hiển thị ID trong môi trường local/staging; không đưa session ID vào response công khai production.

~~~java
package com.example.shop;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/demo/session")
public class SessionDemoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        HttpSession session = request.getSession(true);
        Integer visits = (Integer) session.getAttribute("visits");
        visits = visits == null ? 1 : visits + 1;
        session.setAttribute("visits", visits);

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("visits=" + visits);
        response.getWriter().println(
                "requestedSessionIdValid="
                + request.isRequestedSessionIdValid());
        response.getWriter().println(
                "secureRequest=" + request.isSecure());
    }
}
~~~

Endpoint này không trả session ID; giá trị ID nằm trong Set-Cookie mà browser/curl nhận được. Khi gọi liên tiếp bằng cookie jar, visits có thể tăng từ 1 lên 2 nếu cùng session còn hợp lệ.

Lưu ý request.isRequestedSessionIdValid() phản ánh ID mà client gửi trong request hiện tại; ở request đầu tiên trước khi browser có cookie, nó có thể trả false dù Servlet vừa tạo một session mới. Không dùng thuộc tính này một mình làm điều kiện xác thực.

Khi triển khai nhiều node, nếu mỗi node dùng session lưu trong bộ nhớ riêng mà không có sticky session hoặc cơ chế session replication/shared store, lần truy cập sau có thể gặp session khác. Đừng nhầm lỗi routing giữa node với lỗi SameSite hay Secure.

## 16. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Điều tra |
|---|---|---|
| Browser không lưu JSESSIONID | SameSite=None thiếu Secure, Domain/Path không hợp lệ, cookie bị chặn hoặc header sai | DevTools blocked reasons và Set-Cookie thô |
| Browser có cookie nhưng request không gửi | Khác host, Path, scheme, Secure, SameSite hoặc browser privacy policy | DevTools Request Cookies và cookie storage |
| Đăng nhập qua HTTPS rồi quay về login | Cookie không gửi sau redirect, session hết hạn, context path khác hoặc node khác | Chuỗi redirect, Path/Domain, scheme, sticky session |
| Chỉ iframe cross-site mất session | Lax/Strict chặn hoặc browser chặn third-party cookies | Kiểm tra ngữ cảnh top-level site, SameSite, third-party restrictions |
| Login từ hệ thống SSO bị lỗi ở POST callback | Cookie không gửi trong cross-site POST do Lax/Strict | Xem flow SSO, callback method, state/nonce và cấu hình phù hợp |
| JavaScript không đọc được JSESSIONID | HttpOnly hoạt động đúng | Không tắt HttpOnly; dùng endpoint /me cho trạng thái |
| Cookie thiếu Secure sau khi đi qua ingress | Backend nhận HTTP và không ép Secure trong cookie-config; hoặc header bị ghi đè | Web.xml/SessionCookieConfig, request.isSecure, proxy và Set-Cookie |
| Cookie được gửi tới subdomain không mong muốn | Domain khai báo quá rộng | Ưu tiên host-only; rà soát cấu hình Context |
| Hai web app dùng sai session với nhau | Cùng tên và Path=/, sessionCookiePath chia sẻ hoặc proxy sửa cookie path | Thu hẹp Path và không chia sẻ session ID tùy tiện |
| Session không mất sau logout | Chưa gọi invalidate, chỉ xóa cookie, hoặc session store chưa thu hồi | Kiểm tra server-side session lifecycle và cookie xóa đúng Path |
| Session đổi liên tục mỗi request | Browser không gửi cookie, session ID không được tìm thấy hoặc session manager thay đổi node | Browser network, cookies và backend session store |
| Ứng dụng cũ yêu cầu jsessionid trên URL | URL rewriting còn bật hoặc client không có cookie | Dùng tracking-mode COOKIE và kiểm thử client không dùng cookie |
| Browser có SameSite=Lax dù server không khai báo | Browser áp dụng mặc định đối với cookie không có SameSite | Phân biệt giá trị mặc định browser với header do server phát |
| Session mất sau restart | Session Manager lưu RAM và không có persist/replication phù hợp | Kiểm tra cấu hình Manager, restart policy và session store |

Khi điều tra, luôn ghi rõ các giá trị:

- URL ngoài cùng mà browser truy cập, scheme HTTP/HTTPS, hostname và path.
- URL thực giữa proxy và Tomcat, cùng cơ chế forwarded header đáng tin cậy.
- Response Set-Cookie và Request Cookie, đã che ID.
- Chính sách Secure/HttpOnly/SameSite/Path/Domain của cookie thực tế.
- Trạng thái session ở server, cấu hình timeout, có nhiều Tomcat node hay không.
- Phiên bản Tomcat, browser và luồng tích hợp có liên quan.

Không chỉ kiểm tra server-side log: nhiều trường hợp cookie bị browser từ chối trước khi request tiếp theo được gửi.

## 17. Một số kịch bản quyết định chính sách

### 17.1. Ứng dụng bán hàng độc lập trên một hostname

Ứng dụng https://shop.example.com/shop dùng trang HTML và API cùng site, không nhúng iframe cross-site. Lựa chọn thực tế:

- Secure=true.
- HttpOnly=true.
- SameSite=Lax làm điểm khởi đầu, sau đó cân nhắc Strict nếu đã kiểm thử luồng điều hướng.
- Host-only cookie nếu không cần chia sẻ cho subdomain.
- Path theo Context /shop.
- COOKIE tracking, xác thực server-side và CSRF token cho các thao tác thay đổi dữ liệu.

### 17.2. Ứng dụng xác thực sau reverse proxy TLS

Browser kết nối HTTPS với ingress, ingress kết nối HTTP đến Tomcat trong mạng riêng:

- Ép HTTPS trên cổng public, hạn chế truy cập trực tiếp backend.
- Cookie-config/secure=true để bảo đảm session cookie có Secure.
- Cấu hình RemoteIpValve hoặc Connector scheme/secure đúng topology, chỉ tin forwarded headers từ proxy.
- Kiểm thử location redirects, request.isSecure() và Set-Cookie ngoài cùng qua proxy.

Nếu chỉ sửa Nginx để thêm Secure vào mọi Set-Cookie sau khi response ra khỏi Tomcat, cần đánh giá nguy cơ header trùng, cookie đặc biệt, policy không đồng nhất và việc framework tự sinh cookie khác. Cấu hình tại lớp sở hữu session thường dễ kiểm soát hơn, nhưng vẫn xác minh kết quả đầu cuối.

### 17.3. Trang giao dịch được nhúng trên site đối tác

Website khác nhúng ứng dụng qua iframe hoặc dùng POST cross-site. SameSite=Lax có thể làm cookie không đi kèm request:

- Xác định có thật sự cần dùng session cookie trong iframe không.
- Nếu cần, xem xét None + Secure và chính sách third-party cookie hiện hành của browser.
- Thiết kế CSRF protection và xác thực thông điệp/nguồn tích hợp.
- Xem khả năng chuyển luồng sang top-level redirect, OAuth/OIDC hoặc token trao đổi ngắn hạn thay vì phụ thuộc cookie bên thứ ba.
- Kiểm thử trên những browser, môi trường privacy và chế độ mobile thực tế.

Không mở rộng Domain hoặc bỏ HttpOnly như biện pháp chữa lỗi iframe; hai thay đổi đó không giải quyết nguyên nhân SameSite và làm tăng rủi ro.

## 18. Checklist bảo mật production

1. Website có HTTPS đầu cuối phía client, không có đường HTTP cho phép gửi thông tin xác thực.
2. Session cookie thực tế có Secure trên response production.
3. Session cookie có HttpOnly; frontend không cần tự đọc giá trị ID.
4. SameSite được chọn có chủ đích, không chỉ dựa vào mặc định browser.
5. SameSite=None chỉ dùng khi có nhu cầu cross-site thật sự và đi kèm Secure.
6. Đã kiểm tra luồng external link, SSO callback, iframe và API cross-origin có liên quan.
7. Cookie có Path và Domain hẹp nhất đáp ứng ứng dụng.
8. Không chia sẻ JSESSIONID giữa nhiều Context/hostname một cách vô thức.
9. Mọi thao tác thay đổi trạng thái có CSRF protection phù hợp.
10. Không dùng GET để tạo giao dịch thay đổi dữ liệu quan trọng.
11. ID phiên được sinh ngẫu nhiên bởi Session Manager đáng tin cậy.
12. Có đổi session ID sau đăng nhập hoặc chuyển quyền quan trọng.
13. Logout invalidate session server-side; xóa cookie client đúng Path/Domain khi cần.
14. Đã đánh giá session timeout và session store, đặc biệt khi chạy nhiều node.
15. Session tracking qua URL đã bị tắt nếu ứng dụng chỉ hỗ trợ cookie.
16. Reverse proxy truyền scheme/IP theo cơ chế tin cậy; backend không truy cập trực tiếp từ Internet.
17. Log và tracing không chứa JSESSIONID nguyên văn.
18. Đã kiểm tra Set-Cookie và request cookie bằng DevTools cùng HTTPS thực tế.
19. Đã kiểm thử khi cookie bị từ chối, session hết hạn, node restart và browser mở lại.
20. Chính sách cookie của các ứng dụng khác chạy trên cùng Host đã được rà soát nếu dùng cấu hình Context hoặc CookieProcessor toàn cục.

## 19. Kết luận

JSESSIONID là chìa khóa để Tomcat liên kết request với HttpSession, nên cần được bảo vệ như một thông tin xác thực có khả năng truy cập phiên. Secure bảo vệ phạm vi truyền trên HTTPS; HttpOnly ngăn JavaScript đọc ID trực tiếp; SameSite kiểm soát các ngữ cảnh cross-site mà browser được phép gửi cookie.

Không thuộc tính nào thay thế hai thuộc tính còn lại. Một cookie Secure vẫn có thể bị truy cập bởi JavaScript nếu thiếu HttpOnly; một cookie HttpOnly vẫn có thể bị browser tự động gửi trong CSRF; SameSite không thay thế HTTPS hoặc xác thực server-side.

Với Tomcat, dùng web.xml hoặc SessionCookieConfig để đặt Secure/HttpOnly, dùng CookieProcessor.sameSiteCookies hoặc API tương ứng để quản lý SameSite, và cấu hình nhận diện HTTPS khi Tomcat đứng sau proxy. Đặt Path/Domain hẹp, xoay ID sau xác thực, invalidate khi logout và triển khai CSRF protection. Cuối cùng, chỉ kết luận cấu hình thành công sau khi đã nhìn thấy Set-Cookie thực tế từ browser ở môi trường HTTPS giống production.

## 20. Tài liệu tham khảo

- Apache Tomcat 10.1 - Cookie Processor Component: https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 - Servlet API SessionCookieConfig: https://tomcat.apache.org/tomcat-10.1-doc/servletapi/jakarta/servlet/SessionCookieConfig.html
- Apache Tomcat 10.1 - Session Management: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta Servlet 6.0 SessionCookieConfig API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/SessionCookieConfig.html
- RFC 6265 - HTTP State Management Mechanism: https://www.rfc-editor.org/rfc/rfc6265
- RFC 6265bis draft (đối chiếu SameSite hiện đại): https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html
- MDN - Set-Cookie header: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie
- OWASP - Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP - Cross-Site Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
