# Session fixation và thay mã phiên sau xác thực

Trong ứng dụng web Java chạy trên Apache Tomcat, **HTTP session** cho phép server duy trì trạng thái qua nhiều request: giỏ hàng, tiến trình điền biểu mẫu hoặc danh tính người dùng đã đăng nhập. Client thường mang một cookie phiên có tên **JSESSIONID**; Tomcat dùng giá trị này để tìm session tương ứng trong phạm vi web application. Nếu ứng dụng sử dụng cùng một session ID **trước và sau khi đăng nhập thành công**, kẻ tấn công có thể lợi dụng kỹ thuật **session fixation** để truy cập phiên đã xác thực.

Biện pháp trọng tâm là **thay session ID tại ranh giới xác thực**: sau khi xác minh danh tính thành công, server cấp một mã phiên mới, không tiếp tục chấp nhận mã cũ cho phiên đã đăng nhập. Servlet API cung cấp phương thức HttpServletRequest.changeSessionId() để đổi mã phiên mà vẫn giữ đối tượng HttpSession và những thuộc tính hợp lệ của nó. Tomcat cũng có cơ chế bảo vệ khi dùng container-managed authentication; nhưng với luồng đăng nhập tự viết hoặc framework, người phát triển phải hiểu ai chịu trách nhiệm thực hiện việc đổi mã.

Bài thuộc chương **Phiên làm việc** trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Phạm vi tập trung vào ý nghĩa bảo mật của JSESSIONID, luồng login/logout, API Servlet, cấu hình cookie và các bước kiểm chứng trên hệ thống thực tế. Cần phân biệt session fixation với đánh cắp session sau đăng nhập, CSRF, XSS và các cơ chế token không dựa trên HttpSession.

## 1. HTTP session và JSESSIONID hoạt động thế nào?

HTTP không tự ghi nhớ các request thuộc cùng người dùng. Tomcat có thể tạo một HttpSession cho từng client và trả mã phiên để client gửi lại ở request tiếp theo.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat / Web application
    B->>T: GET /cart
    T->>T: request.getSession(true)
    T-->>B: Set-Cookie: JSESSIONID=S0; Path=/shop; HttpOnly; Secure
    B->>T: GET /cart (Cookie: JSESSIONID=S0)
    T->>T: Tra cứu session tương ứng với S0
    T-->>B: Giỏ hàng của session
~~~

S0 chỉ là tên giả định để giải thích luồng; session ID thật phải được tạo bằng bộ sinh ngẫu nhiên mật mã có độ khó đoán đủ lớn. Trong ví dụ, /shop là context path của ứng dụng.

Một số điểm quan trọng:

- **Session** là trạng thái phía server do HttpSession quản lý, không phải toàn bộ dữ liệu được đóng gói trong cookie.
- **JSESSIONID** là mã định danh mà browser đưa về trong cookie (hoặc, nếu được cho phép, qua URL rewriting). Bản thân giá trị đó không phải mật khẩu nhưng là **bearer credential** để tham chiếu đến phiên.
- **Phạm vi Context:** mỗi web application có session manager riêng. Cùng một cookie name không có nghĩa hai ứng dụng dùng chung dữ liệu session.
- **Timeout:** session có thể hết hạn sau thời gian không hoạt động hoặc bị vô hiệu hóa chủ động. Timeout không thay thế việc thay ID khi đăng nhập.
- **Cookie path/domain:** quyết định browser gửi cookie tới URL hoặc hostname nào; cấu hình sai có thể tạo va chạm cookie hoặc mở rộng nơi giá trị phiên được gửi.

Khi server nhận JSESSIONID, nó không nên coi chỉ việc client mang cookie đó là bằng chứng đã xác thực. Ứng dụng chỉ gắn danh tính cho session sau khi quy trình xác thực hoàn tất. Tomcat thông thường sẽ không tự biến một giá trị phiên tùy ý do client chọn thành session hợp lệ; tấn công fixation cần một ID mà hệ thống thực sự công nhận hoặc một sai sót ở tầng ứng dụng/hạ tầng.

## 2. Session fixation là gì?

**Session fixation** là tình huống kẻ tấn công làm nạn nhân sử dụng một **session ID đã được kẻ tấn công biết trước**. Nạn nhân sau đó đăng nhập thành công, nhưng ứng dụng không đổi session ID. Kẻ tấn công dùng ID đã biết để gửi request và được server nhận diện là session của nạn nhân sau xác thực.

Phân biệt với **session hijacking** thông thường: hijacking có thể xảy ra khi kẻ tấn công đánh cắp ID của một session *đã đăng nhập*. Với fixation, ID được biết hoặc bị “cố định” **trước** khi nạn nhân đăng nhập và trở nên có quyền cao hơn sau đó.

### Luồng dễ bị tấn công

~~~mermaid
sequenceDiagram
    participant A as Kẻ tấn công
    participant V as Nạn nhân / Browser
    participant S as Tomcat / Ứng dụng
    A->>S: Tạo session chưa đăng nhập
    S-->>A: Session ID S0
    A->>V: Khiến browser dùng S0
    V->>S: POST /login (Cookie: JSESSIONID=S0)
    S->>S: Kiểm tra mật khẩu thành công
    S->>S: Lưu user vào session S0, KHÔNG đổi ID
    S-->>V: 302 /account
    A->>S: GET /account (Cookie: JSESSIONID=S0)
    S-->>A: Nội dung session đã xác thực
~~~

Đây là **mô hình phân tích lỗ hổng**, không phải giả định mọi trình duyệt đều cho website bất kỳ đặt cookie của domain khác. Để fixation xảy ra còn cần một con đường thực tế khiến nạn nhân sử dụng ID đó, ví dụ:

- Ứng dụng chấp nhận session ID trong URL và nạn nhân mở đường dẫn mang ID đã được server cấp.
- Một subdomain bị kiểm soát hoặc hệ thống cookie domain quá rộng cho phép tác động lên cookie mà website mục tiêu nhận.
- Ứng dụng có lỗ hổng XSS, response-header injection hoặc cơ chế session handling tự viết cho phép đưa ID đã biết vào browser.
- Hạ tầng proxy hoặc cơ chế login tự tạo session ID sai, tiếp tục chấp nhận cùng ID sau khi đăng nhập.

Không nhất thiết kẻ tấn công phải **đoán** session ID. Vấn đề nằm ở việc biến một ID đã biết từ trạng thái chưa xác thực thành chìa khóa truy cập phiên đã xác thực.

### Điều kiện khiến lỗ hổng trở nên khai thác được

Có thể tóm tắt bằng ba điều kiện:

1. Kẻ tấn công biết hoặc kiểm soát được một ID mà server chấp nhận.
2. Nạn nhân đăng nhập trong session tương ứng với ID đó.
3. Hệ thống không thay ID (hoặc vẫn cho phép ID cũ truy cập session đã đăng nhập).

Chặn được điều kiện thứ ba bằng việc xoay ID sau xác thực sẽ vô hiệu hóa kiểu chiếm quyền cụ thể này ngay cả khi browser từng có một session chưa đăng nhập do kẻ tấn công biết. Tuy nhiên, nếu attacker có XSS và có thể trực tiếp thực thi hành động trong browser nạn nhân, xoay session ID **không giải quyết toàn bộ** tác hại của XSS.

## 3. Ranh giới bảo mật: thay ID lúc nào?

Nguyên tắc là **sau khi chứng thực danh tính thành công, trước khi session trở thành phiên đã đăng nhập có thể sử dụng**. Nên đổi ID trong cùng luồng xử lý xác thực, đồng thời với việc tạo authenticated principal hoặc trạng thái đăng nhập.

| Sự kiện | Có nên thay ID? | Lý do |
|---|---|---|
| Tạo session ẩn danh mới | Tạo ID ngẫu nhiên | Chưa có session trước đó để thay |
| Login thất bại | Không cấp quyền; đổi ID không thay thế kiểm tra login | Cần chống brute force riêng |
| Login thành công từ session ẩn danh | **Có** | Chặn ID biết trước trở thành phiên đăng nhập |
| Chuyển sang quyền cao hơn (admin, re-authentication) | **Nên cân nhắc** theo thiết kế quyền | Giảm rủi ro ID cũ tồn tại qua thay đổi privilege |
| Logout | Vô hiệu hóa session hoặc thu hồi quyền, xóa cookie phù hợp | ID trước logout không được dùng lại để vào tài khoản |
| Hết session timeout | Tạo session mới khi cần, không “hồi sinh” ID cũ | Giới hạn vòng đời session |
| Đổi mật khẩu hoặc thu hồi phiên toàn bộ thiết bị | Có thể cần vô hiệu hóa các session khác | Xoay ID của một session đơn lẻ chưa đủ |

Đừng chỉ thay session ID khi vào trang login hoặc khi người dùng mở form đăng nhập. Nạn nhân có thể tiếp tục đăng nhập bằng session đã biết; điểm bắt buộc là **khi quá trình xác thực thành công**.

Nếu ứng dụng không có session trước login, request.getSession(true) có thể tạo **session mới với ID mới** sau khi xác thực. Nếu có session ẩn danh tồn tại, phải đổi ID trước khi dùng session đó làm session đã xác thực.

## 4. Cách dùng HttpServletRequest.changeSessionId()

Từ Servlet 3.1, API có phương thức:

~~~java
String newId = request.changeSessionId();
~~~

Hành vi quan trọng:

- Đổi ID của **session hiện đang gắn với request**, không cần hủy và tạo một HttpSession khác.
- Giữ lại các thuộc tính còn hợp lệ trong session, ví dụ trạng thái giỏ hàng, nếu ứng dụng muốn duy trì chúng.
- Trả về session ID mới.
- Nếu request không có session hiện hữu, API có thể ném IllegalStateException; cần kiểm tra getSession(false) trước.
- Container thực hiện cơ chế cập nhật tracking ID cho response. Không tự tạo JSESSIONID bằng UUID.randomUUID() rồi ghi cookie mà không đồng bộ với session manager.

### Ví dụ đăng nhập tự viết

Đoạn code sau minh họa nơi đổi ID trong quy trình login. Nó giả định authenticationService đã kiểm tra thông tin đăng nhập theo quy trình bảo mật riêng và trả về principal hợp lệ:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/login")
public class LoginServlet extends HttpServlet {
    private AuthenticationService authenticationService;

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        String username = request.getParameter("username");
        String password = request.getParameter("password");

        UserPrincipal principal =
                authenticationService.authenticate(username, password);
        if (principal == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        HttpSession session = request.getSession(false);
        if (session == null) {
            session = request.getSession(true);
        } else {
            // Không giữ nguyên session ID đã dùng trước khi xác thực.
            request.changeSessionId();
        }

        // Không sao chép bừa các thuộc tính từ session ẩn danh.
        session.setAttribute("AUTHENTICATED_USER_ID", principal.userId());
        response.sendRedirect(request.getContextPath() + "/account");
    }
}
~~~

Đây là **khung minh họa về session rotation**, không phải hệ thống xác thực hoàn chỉnh có thể copy-paste chạy độc lập. Nó chưa trình bày khởi tạo AuthenticationService, CSRF protection, rate limiting, phản hồi lỗi không lộ thông tin, password hashing, multi-factor authentication, xử lý account lockout hay quản lý exception. Trong production, nên dùng cơ chế security đã được kiểm chứng thay vì tự triển khai mọi bước xác thực.

Trong Tomcat 9, đổi các import trên sang namespace javax.servlet.*; Tomcat 10.1 và 11 sử dụng jakarta.servlet.*. changeSessionId() là tính năng Servlet API, không phải hàm mở rộng chỉ có trong Tomcat.

### Vì sao không chỉ gọi session.setAttribute()?

Giả sử session trước login đã có ID S0. Nếu sau khi xác thực ta chỉ gọi:

~~~java
session.setAttribute("AUTHENTICATED_USER_ID", userId);
~~~

thì ID vẫn có thể là S0. Nếu kẻ tấn công biết và tiếp tục sử dụng S0, session đã có thuộc tính cho biết user đăng nhập; ranh giới giữa ẩn danh và có quyền không được bảo vệ. Thay ID trước khi gắn quyền là bước thiết yếu.

### Khi nào invalidate và tạo lại session?

Một chiến lược khác là:

~~~java
HttpSession old = request.getSession(false);
if (old != null) {
    old.invalidate();
}
HttpSession fresh = request.getSession(true);
fresh.setAttribute("AUTHENTICATED_USER_ID", userId);
~~~

Chiến lược này vừa thay ID vừa tạo đối tượng session mới. Nó phù hợp khi muốn **xóa sạch** state ẩn danh, nhưng các thuộc tính cũ không được giữ tự động, session listeners sẽ nhận lifecycle events và code cần quyết định có chuyển giỏ hàng hoặc CSRF token sang session mới hay không.

changeSessionId() thường đơn giản hơn để giữ các thuộc tính hợp lệ; invalidate() rồi getSession(true) phù hợp khi muốn cô lập toàn bộ state. **Cả hai phải được thiết kế cẩn thận**: giữ session cũ sau login mà không kiểm tra thuộc tính nguy hiểm có thể đưa dữ liệu ẩn danh do attacker ảnh hưởng vào phiên đã xác thực.

## 5. Giữ và loại bỏ thuộc tính phiên đúng cách

Session fixation là lỗ hổng về **ID**, nhưng thuộc tính phiên cũng là một ranh giới dữ liệu:

- Giỏ hàng trước login có thể cần được giữ, nhưng phải kiểm tra mặt hàng, giá, owner và quy tắc nghiệp vụ sau login.
- URL chuyển tiếp sau login (returnTo) phải được validate tránh open redirect.
- Trạng thái OAuth/OIDC như state và PKCE verifier phải được quản lý đúng giao dịch đăng nhập; không chấp nhận dữ liệu tùy ý do attacker cung cấp.
- Các giá trị cho biết đã xác thực, vai trò, tenant hoặc quyền không được phép xuất phát từ session ẩn danh mà chưa được server xác minh.
- CSRF token có thể cần được thay hoặc đồng bộ lại khi login/logout theo framework và chiến lược bảo mật; không để một trang cũ tiếp tục sử dụng token sai trạng thái.

Ví dụ, nếu trước đăng nhập có một thuộc tính IS_ADMIN=true do client tự truyền để hệ thống ghi vào session, việc đổi session ID mà vẫn giữ thuộc tính đó không sửa được lỗ hổng phân quyền. Session rotation xử lý một lớp rủi ro cụ thể, không thay thế validation và authorization.

## 6. Vòng đời hoàn chỉnh: đăng nhập thành công

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Login Servlet / Security Filter
    participant S as Tomcat Session Manager
    B->>A: GET /login, cookie JSESSIONID=S0
    A->>S: Tra cứu session ẩn danh S0
    A-->>B: Trả form và CSRF token phù hợp
    B->>A: POST /login, cookie S0 + credentials
    A->>A: Xác minh credentials và CSRF
    A->>S: request.changeSessionId()
    S-->>A: Session ID mới S1
    A->>S: Gắn principal/thuộc tính được tin cậy
    A-->>B: Set-Cookie: JSESSIONID=S1; redirect
    B->>A: GET /account, cookie S1
    A-->>B: Nội dung đã xác thực
~~~

Kết quả mong đợi:

1. S0 và S1 là hai giá trị khác nhau.
2. Browser nhận tracking cookie mới hoặc ID mới theo session tracking mode.
3. Gửi request mới chỉ với S0 không truy cập được trạng thái đã đăng nhập.
4. Gửi request với S1 truy cập được tài nguyên theo đúng quyền đã cấp.
5. Nội dung giỏ hàng hoặc state khác chỉ tồn tại nếu ứng dụng chủ động quyết định giữ lại và đã validate.

**Không ghi session ID thật vào application log hoặc access log** như một chứng cứ mặc định. Trong môi trường test cô lập có thể so sánh giá trị đã mask hoặc băm bằng công cụ kiểm thử có kiểm soát; production nên quan sát event “session ID rotated” với user/trace ID an toàn thay vì lưu trực tiếp bearer credential.

## 7. Xác thực do Tomcat quản lý và các framework

Không phải ứng dụng nào cũng trực tiếp gọi changeSessionId(). Khi dùng cơ chế xác thực của container, Tomcat có các **Authenticator Valve** như FormAuthenticator. Chúng quản lý quá trình xác thực theo cấu hình của web application, kết hợp Realm và security constraints.

Tomcat cung cấp thuộc tính **changeSessionIdOnAuthentication** trên những Authenticator Valve hỗ trợ nó. Trong Tomcat 10.1, tài liệu Valve Configuration mô tả thuộc tính này dùng để đổi session ID khi xác thực người dùng và session đã tồn tại; mặc định là **true**. Đây là thuộc tính của **Authenticator Valve**, không phải thuộc tính chung của Connector và cũng không nên tự thêm vào thẻ Context như một cách cấu hình tùy ý.

### Container-managed FORM authentication

Ứng dụng có thể khai báo login config qua web.xml:

~~~xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

Với FORM authentication thực sự do Tomcat quản lý, bộ xác thực của container sẽ nhận thông tin đăng nhập theo hợp đồng Servlet và thực hiện bước session fixation protection khi được cấu hình bật. Không tự cho rằng một servlet tự viết tên LoginServlet sẽ được Tomcat tự xoay ID nếu nó trực tiếp tự kiểm tra password và đặt userId vào session.

Cũng không nên thêm thủ công một FormAuthenticator Valve trùng lặp khi Tomcat đã thiết lập authenticator từ web.xml. Hãy đọc cấu hình security đang sử dụng, xác định ai tạo authenticated principal và kiểm thử hành vi cookie trước/sau login.

### Programmatic Servlet authentication

Servlet API còn có request.login(username, password), request.authenticate(response) và request.logout() để tương tác với cơ chế xác thực của container. Khi dùng những API này, cần kiểm tra implementation và cấu hình Authenticator thực tế: container có thể quản lý việc đổi ID, khác với quy trình login ứng dụng tự viết hoàn toàn.

### Spring Security hoặc framework khác

Các framework phổ biến thường có cơ chế session fixation protection ở bước authentication success. Với Spring Security Servlet, chiến lược trên Servlet container hiện đại có thể dùng changeSessionId; các lựa chọn khác có thể là tạo session mới hoặc migrate các thuộc tính. Tuy nhiên:

- Xác nhận đúng **phiên bản framework** và cấu hình SecurityFilterChain.
- Nếu ứng dụng vô hiệu hóa session fixation protection vì một lý do tương thích, cần đánh giá rủi ro thay thế.
- Nếu authentication diễn ra qua nhiều chain, API gateway hoặc SSO callback, phải kiểm thử đúng flow.
- Không vừa tự gọi đổi ID ở nhiều vị trí vừa để framework thao tác không đồng bộ; có thể làm mất CSRF state, login redirect hoặc tạo hành vi khó dự đoán.

Khi framework tự quản lý authentication, ưu tiên extension point/security strategy của framework thay vì thêm code đổi ID tùy tiện trong mọi controller.

## 8. Bảo vệ session cookie

Thay session ID sau login là yêu cầu quan trọng nhưng **không đủ** để bảo vệ session. Cookie cũng cần được truyền và giới hạn phạm vi an toàn.

| Thuộc tính hoặc cơ chế | Tác dụng | Giới hạn |
|---|---|---|
| Secure | Browser chỉ gửi cookie qua HTTPS | Backend/proxy phải triển khai HTTPS public đúng; không chữa session fixation nếu ID không đổi |
| HttpOnly | JavaScript không thể đọc cookie qua document.cookie | Không ngăn XSS thực hiện request trong chính browser |
| SameSite=Lax hoặc Strict | Hạn chế một số bối cảnh gửi cookie cross-site | Không thay CSRF token, không bảo vệ hoàn toàn trước các trường hợp cùng site hoặc XSS |
| Domain để trống (host-only) | Giới hạn cookie theo hostname được cấp | Cần kiểm tra thiết kế subdomain/SSO |
| Path phù hợp | Thu hẹp đường dẫn gửi cookie | Path không phải ranh giới bảo mật tuyệt đối giữa ứng dụng cùng host |
| HTTPS/HSTS | Hạn chế bị lộ session qua truy cập HTTP hoặc downgrade | Không thay cơ chế xác thực và xoay session ID |
| Timeout, invalidation | Giới hạn thời gian/phạm vi sống của session | Không sửa lỗ hổng cố định session trong lúc login |

### Cấu hình session cookie trong web.xml

Ví dụ cấu hình Servlet cho web application triển khai hoàn toàn qua HTTPS:

~~~xml
<session-config>
    <session-timeout>20</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

session-timeout trong ví dụ tính bằng **phút**. Đây là một chính sách minh họa; thời lượng phù hợp phụ thuộc rủi ro ứng dụng, yêu cầu trải nghiệm và cách framework cấu hình session. Đặt Secure cho cookie phải phù hợp đường HTTPS thực tế mà client sử dụng. Khi có TLS termination tại reverse proxy, cần kiểm tra Forwarded/X-Forwarded-Proto chỉ được tin từ proxy đáng tin cậy và kiểm tra cookie mà browser thực nhận.

**Chú ý:** nếu ứng dụng dựa vào URL rewriting để duy trì session khi browser không chấp nhận cookie, cấu hình chỉ COOKIE sẽ tắt nhánh dự phòng đó. Với ứng dụng nhạy cảm, tránh session ID xuất hiện trong URL vì URL có thể nằm trong lịch sử trình duyệt, Referer, log proxy hoặc được chia sẻ.

### SameSite trong Tomcat

Ở Tomcat 10.1, có thể cấu hình CookieProcessor bên trong Context descriptor:

~~~xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Ví dụ cấu hình một Context riêng, không phải cấu hình bắt buộc cho mọi ứng dụng. Tomcat hỗ trợ các giá trị như unset, none, lax, strict theo tài liệu của phiên bản. Khi chọn SameSite=None, trình duyệt hiện đại thường yêu cầu cookie có Secure; đồng thời nên đánh giá nguy cơ CSRF. Lax và Strict có thể ảnh hưởng SSO/OIDC callback, iframe hoặc những luồng hợp lệ sử dụng cross-site navigation. Cần thử đủ các flow xác thực.

CookieProcessor xử lý cookie của Context, không chỉ một cookie JSESSIONID; do đó hãy kiểm tra những cookie ứng dụng và framework khác bị tác động.

### Tránh cookie Domain/Path quá rộng

Trong mô hình nhiều ứng dụng cùng host, không tự đặt sessionCookiePath="/" chỉ để các ứng dụng “dùng chung session”. Tomcat cảnh báo rằng cách dùng cùng path này có thể khiến nhiều ứng dụng cùng host dùng lại một session ID, làm **session fixation protection khó hơn** và có thể đòi hỏi xử lý đặc thù Tomcat. Nếu cần SSO, dùng một cơ chế xác thực tập trung đúng chuẩn; không cố chia sẻ JSESSIONID đơn thuần.

Tương tự, đặt Domain thành một parent domain quá rộng có thể khiến cookie được gửi đến nhiều subdomain hơn mong muốn. Ưu tiên cookie host-only nếu không có nhu cầu đặc biệt đã được thẩm định.

## 9. Sinh session ID, độ khó đoán và tên phiên

Biện pháp đổi ID chỉ có tác dụng khi **ID mới không thể dự đoán hoặc suy ra từ ID cũ**. Tomcat có SessionIdGenerator quản lý việc sinh ID. Trong cấu hình tiêu chuẩn, implementation tạo ID dựa trên nguồn ngẫu nhiên mật mã; một số thuộc tính và cách cấu hình phụ thuộc Tomcat Manager/SessionIdGenerator của phiên bản.

Không nên tự xây ID bằng:

- Tăng dần số thứ tự.
- Username, email, timestamp hoặc địa chỉ IP.
- UUID hoặc random generator không được xem xét kỹ về yêu cầu bảo mật session.
- Hash đơn giản từ ID cũ có thể liên hệ được với nhau.

Tomcat 10.1 cung cấp SessionIdGenerator với thông số **sessionIdLength** (số byte ngẫu nhiên trong implementation mặc định), có thể bổ sung hậu tố **jvmRoute** để load balancer thực hiện sticky routing. Hậu tố route không phải secret và không làm yếu thuật toán sinh phần ID ngẫu nhiên nếu triển khai đúng; tuy nhiên không nên đưa toàn bộ ID vào log chỉ để tìm node.

Những cấu hình độ dài/ngẫu nhiên khác mặc định phải được đánh giá theo phiên bản cụ thể. Tăng độ dài ID không khắc phục vấn đề căn bản nếu hệ thống **không đổi ID khi login** hoặc lộ cookie qua kết nối không an toàn.

## 10. Logout và những thay đổi quyền sau đăng nhập

Logout an toàn thường cần hai tầng:

1. Gỡ danh tính xác thực theo cơ chế container hoặc framework đang dùng.
2. Vô hiệu hóa session chứa quyền, hoặc bảo đảm mọi dữ liệu cho phép truy cập tài khoản đã bị thu hồi.

Ví dụ cho ứng dụng quản lý session trực tiếp:

~~~java
@Override
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response) throws IOException {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    response.setHeader("Cache-Control", "no-store");
    response.sendRedirect(request.getContextPath() + "/login");
}
~~~

Đoạn này là minh họa logout trong kiến trúc tự quản lý session; nếu dùng container/framework-managed security, phải gọi API logout tương ứng và dùng cơ chế xóa session/cookie do hệ thống đó hướng dẫn. Chỉ xóa cookie phía browser mà không vô hiệu hóa session ở server có thể cho phép ID đã biết tiếp tục hoạt động.

Khi xóa cookie thủ công, Path/Domain phải phù hợp cookie ban đầu; nếu sai, browser có thể giữ lại JSESSIONID cũ. Nên để Tomcat/framework quản lý việc ghi/xóa cookie trong flow tương ứng. Đừng đăng session ID ra response hoặc in log trong lúc xử lý lỗi logout.

Với thay đổi privilege như bật role admin hoặc xác nhận thao tác nguy hiểm, nhiều hệ thống yêu cầu re-authentication, rotate session ID hoặc phát hành session mới rồi thu hồi quyền cũ. Đối với thay mật khẩu và sự cố tài khoản bị chiếm, cần có cơ chế thu hồi các session **trên thiết bị khác**: việc đổi ID của trình duyệt hiện tại không tự thu hồi mọi session đã phát hành.

## 11. Cluster, sticky session và parallel deployment

Trong cụm nhiều Tomcat instance, một request có thể được chuyển tới node khác sau login. Các điểm cần xem:

- **Sticky session:** load balancer có thể route dựa trên session cookie, route suffix hoặc cơ chế riêng. Khi ID đổi, cookie mới phải được browser nhận và routing phải nhất quán.
- **Session replication/distributed store:** mỗi node cần nhìn thấy trạng thái xác thực và ID mới theo chiến lược session management. Cấu hình replication sai có thể khiến node khác không nhận diện session hoặc vẫn giữ mapping cũ.
- **Rolling deployment:** bản mới và cũ có thể nhận traffic đồng thời. Session ID rotation phải được hỗ trợ nhất quán trên mọi node đang phục vụ login.
- **Tomcat parallel deployment:** Context version mới có thể phục vụ request chưa có session, còn session đang tồn tại tiếp tục gắn với Context version cũ. Xoay session ID không đồng nghĩa tự động chuyển session sang Context version mới.
- **SSO:** JSESSIONID của một web application không phải token đăng nhập của identity provider; thay ID của Tomcat không thay hay thu hồi toàn bộ token SSO.

Nếu sau login xuất hiện vòng lặp redirect hoặc logout ngẫu nhiên, hãy kiểm tra response Set-Cookie, route backend, context path, session store và timestamp trên từng node thay vì tắt session fixation protection để “chữa” lỗi. Không duy trì chấp nhận ID cũ sau rotation chỉ nhằm hỗ trợ request đến muộn mà chưa đánh giá đầy đủ rủi ro.

### Request đồng thời tại thời điểm xoay ID

Trình duyệt có thể gửi nhiều AJAX request gần thời điểm đăng nhập. Một request đang xử lý với S0 có thể hoàn tất muộn trong khi response login đã gửi S1. Request sau đó dùng S0 có thể bị trả 401, tạo session ẩn danh mới hoặc cần retry tùy ứng dụng.

Đây có thể là tác dụng phụ có thể dự kiến của rotation, không phải lý do bỏ bảo vệ. Thiết kế frontend nên hoàn tất login và nhận cookie mới trước khi khởi động các request cần danh tính; server nên trả lỗi có thể hiểu được và hỗ trợ retry an toàn khi phù hợp. Không cho ID cũ truy cập quyền đã xác thực chỉ để loại bỏ một số 401 trong race condition.

## 12. Kiểm thử bảo vệ session fixation theo đúng ranh giới

Kiểm thử cần chứng minh **không chỉ ID mới xuất hiện**, mà **ID cũ không còn được dùng để lấy quyền của phiên đã xác thực**. Nên thực hiện trên môi trường được phép kiểm thử với tài khoản thử nghiệm, không thu thập hay công bố session ID của người dùng thật.

### Kịch bản kiểm thử chính

| Bước | Tác động | Kết quả mong đợi |
|---|---|---|
| 1 | Truy cập ứng dụng khi chưa đăng nhập; tạo session ẩn danh nếu ứng dụng sử dụng | Có thể nhận JSESSIONID=S0, chưa có quyền vào tài nguyên riêng |
| 2 | Gửi thông tin đăng nhập hợp lệ kèm session S0 và CSRF token hợp lệ | Server xác thực thành công |
| 3 | Quan sát session cookie sau login | Browser nhận S1 khác S0, trừ trường hợp không có session trước đó thì có một ID mới |
| 4 | Gửi request với S1 tới tài nguyên chỉ dành cho người đăng nhập | Được xử lý theo đúng quyền của user |
| 5 | Gửi request mới **chỉ với S0** tới tài nguyên đó | Không được truy cập danh tính vừa đăng nhập |
| 6 | Logout với S1 | Session xác thực bị invalidated/thu hồi, tùy security stack |
| 7 | Gửi request mới chỉ với S1 sau logout | Không còn quyền truy cập tài khoản |
| 8 | Lặp lại qua từng node đang nhận traffic | Không node nào chấp nhận S0 làm session đã login |

Kiểm thử **không** nên chỉ dựa vào việc thấy hai header Set-Cookie khác nhau. Browser có thể có nhiều cookie tên JSESSIONID nhưng khác Path/Domain; cần chắc chắn đã xác định đúng cookie của Context và đúng phiên bản session.

### Dùng DevTools trong môi trường kiểm thử

1. Mở browser profile riêng hoặc cửa sổ kiểm thử đã đăng xuất.
2. Trong DevTools → Application/Storage → Cookies, tìm cookie JSESSIONID của đúng Host/Path.
3. Mở trang login và quan sát session ID ban đầu nếu có; không chụp hoặc chia sẻ nguyên giá trị.
4. Đăng nhập bằng tài khoản test; xem response của POST/callback và thay đổi cookie sau xác thực.
5. Xác nhận thuộc tính Secure, HttpOnly, SameSite và Path phù hợp.
6. Kiểm thử phiên ẩn danh cũ bằng bộ test/harness tách biệt, không cố thay cookie ngay trên môi trường người dùng thực.
7. Đăng xuất và kiểm tra phiên đã xác thực không còn tác dụng.

Nếu request POST /login trả 302, Set-Cookie có thể nằm ở response redirect chứ không phải GET /account sau đó. Hãy bật Preserve log trong Network khi xem toàn bộ chuỗi redirect và SSO callback.

### Dùng curl theo kịch bản test có kiểm soát

Trong môi trường test, công cụ có thể lưu cookie jar trước và sau xác thực:

~~~bash
# Bước tạo session ẩn danh. Endpoint có thể tạo hoặc không tạo session.
curl --silent --show-error --dump-header pre.headers \
  --output /dev/null --cookie-jar pre.jar \
  https://app.example.com/shop/login

# Bước login phải do test harness thực hiện đúng CSRF token,
# credentials thử nghiệm và logic của ứng dụng.
# Harness lưu cookie jar sau login thành post.jar.

# Kiểm tra trạng thái HTTP bằng ID cũ, không in token ra terminal.
curl --silent --show-error --output /dev/null \
  --write-out 'old-session-status=%{http_code}\n' \
  --cookie pre.jar \
  https://app.example.com/shop/account

# Kiểm tra bằng ID mới.
curl --silent --show-error --output /dev/null \
  --write-out 'new-session-status=%{http_code}\n' \
  --cookie post.jar \
  https://app.example.com/shop/account
~~~

Hai cookie jar chỉ được tạo hoặc giữ trên máy thử nghiệm an toàn, phải xóa sau khi hoàn thành và không commit vào source control. Các mã HTTP cụ thể có thể là 302 redirect đến login, 401 hoặc 403 tùy kiến trúc. Điều kiện quan trọng không phải bắt buộc một mã cố định mà là **request cũ không còn truy cập nội dung/identity đã xác thực**; request mới được nhận diện chính xác.

Khi dùng OAuth/OIDC, login có nhiều redirect và các cookie phụ trợ. Script đơn giản không thay thế một test flow đầy đủ có xử lý state, nonce, PKCE và callback đúng chuẩn.

### Test tự động nên kiểm tra những gì?

Một bài integration test hoặc end-to-end test có thể:

- Tạo anonymous session và ghi nhận ID ở test harness.
- Submit login thành công qua flow chính thức của ứng dụng.
- Assert sau login có session mới về mặt ID.
- Assert các thuộc tính cần giữ vẫn hợp lệ hoặc đã được xóa theo chính sách.
- Assert ID cũ không truy cập được tài nguyên đã xác thực.
- Assert request sau logout bằng ID mới cũng không truy cập được.
- Assert trên mỗi instance hoặc session store trong môi trường cluster.

Không dùng unit test với mock HttpSession như bằng chứng duy nhất; lỗi thực tế có thể đến từ cookie Path/Domain, proxy, Tomcat Authenticator, session replication hoặc cách browser xử lý Set-Cookie.

## 13. Quan sát sự kiện đổi ID bằng Servlet listener

Servlet API có **HttpSessionIdListener** để nhận sự kiện ID của một session được thay đổi. Đây là điểm tích hợp tốt cho telemetry bảo mật mà không cần in giá trị ID thật.

~~~java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionIdListener;

@WebListener
public class SessionRotationListener implements HttpSessionIdListener {
    @Override
    public void sessionIdChanged(HttpSessionEvent event,
                                 String oldSessionId) {
        // Ghi sự kiện không chứa raw session ID cũ hoặc mới.
        recordSecurityEvent("session_id_rotated");
    }

    private void recordSecurityEvent(String eventName) {
        // Gửi vào hệ thống audit nội bộ đã kiểm soát quyền truy cập.
    }
}
~~~

Listener này chỉ là ví dụ cấu trúc. Một ứng dụng production nên dùng logger/telemetry của hệ thống, correlation ID không nhạy cảm, thông tin user/tenant đã được xác thực và hạn chế thu thập dữ liệu cá nhân. Tránh ghi full Cookie, Authorization hoặc session ID trong debug log.

**Lưu ý:** nếu chiến lược là invalidate session cũ và tạo session mới, sự kiện tạo/hủy session thuộc HttpSessionListener; không nhất thiết nhận sessionIdChanged vì ID không được thay đổi trên cùng một đối tượng session. Nếu dùng framework hoặc distributed session store ngoài, cần xác định event nào được phát thật sự.

## 14. Các triệu chứng thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng | Cách kiểm tra |
|---|---|---|
| Login thành công nhưng JSESSIONID không thay | Luồng login tự viết không gọi changeSessionId, hoặc framework cấu hình tắt bảo vệ | Xác định authentication handler; so sánh session ID theo test |
| ID đã đổi nhưng request dùng ID cũ vẫn xem được tài khoản | Session store/cluster chấp nhận ID cũ, token khác vẫn hợp lệ, hoặc test đang gửi thêm cookie mới | Đảm bảo request test chỉ mang ID cũ; kiểm tra backend/store và cơ chế auth |
| Vừa login xong lại bị chuyển về trang login | Set-Cookie sai Path/Domain/Secure, proxy không trả cookie, node khác không có session | Xem response Set-Cookie, request Cookie, route và session store |
| Một số người dùng bị logout khi login | AJAX chạy song song còn mang ID cũ, race condition hoặc cookie trùng tên | Dùng Network timeline, so sánh Path/Domain và thời gian response |
| SSO callback bị lỗi sau khi bật SameSite=Strict | Cookie cần cho OAuth state không được gửi ở cross-site callback | Kiểm tra redirect flow và lựa chọn SameSite phù hợp |
| JSESSIONID xuất hiện trong URL | URL rewriting đang được cho phép hoặc application dùng encodeURL | Kiểm tra tracking-mode, URL và log proxy |
| Session đổi liên tục ở mỗi request | Browser không lưu/gửi cookie, nhiều Context path, cấu hình session manager sai | Theo dõi Set-Cookie/Cookie qua các request, không chỉ event đổi ID |
| Một node login tốt, node khác báo unauthorized | Sticky session hoặc replication chưa đúng | Gọi từng backend, kiểm tra route suffix và session store |
| Cookie Secure không được gửi khi client dùng HTTP | Hành vi bảo vệ đúng; public URL hoặc TLS termination không thống nhất | Ép HTTPS từ client, kiểm tra cấu hình proxy |
| Logout xong ID vẫn truy cập được | Ứng dụng chỉ xóa cookie, chưa thu hồi session/auth state | Kiểm tra invalidate và server-side session store |

### Quy trình điều tra có kiểm soát

1. Xác định ứng dụng đang dùng Tomcat FORM auth, programmatic login, Spring Security hay login tự viết.
2. Chỉ dùng account test; ghi timestamp UTC, endpoint, request ID và node xử lý.
3. Đọc login response Set-Cookie và các request sau redirect trong browser DevTools.
4. So sánh ID cũ và mới bằng test harness, không đưa raw ID vào ticket/log.
5. Xác minh ID cũ không mở tài nguyên đã xác thực trên mọi node.
6. Kiểm tra cấu hình tracking-mode, cookie Secure/HttpOnly/SameSite/Path/Domain.
7. Với container-managed auth, kiểm tra thuộc tính changeSessionIdOnAuthentication của Authenticator tương ứng.
8. Với framework, kiểm tra session fixation strategy và login success handler.
9. Với cluster, đối chiếu sticky routing, session replication/store và Context version.
10. Sửa nguyên nhân rồi kiểm thử lại login, logout, CSRF, session timeout và mọi flow SSO.

Không tắt bảo vệ session fixation chỉ vì một số request bị 401 sau login. Đó có thể là dấu hiệu client chưa đồng bộ cookie mới hoặc có nhiều request đồng thời; hướng sửa là tìm nguyên nhân và tổ chức lại luồng xác thực.

## 15. Phân biệt session fixation với các rủi ro liên quan

| Rủi ro | Điểm khai thác | Biện pháp trọng tâm |
|---|---|---|
| Session fixation | ID đã biết trước login được giữ sau login | Rotate session ID tại authentication boundary |
| Session hijacking | ID của phiên đã xác thực bị lấy cắp | HTTPS, Secure/HttpOnly, chống XSS, quản lý thời hạn và thu hồi |
| CSRF | Browser tự gửi cookie xác thực trong request không mong muốn | CSRF token, SameSite, kiểm tra Origin/Referer theo mô hình bảo mật |
| XSS | Script độc hại chạy trong origin ứng dụng | Output encoding, CSP, lọc dữ liệu và dependency security |
| Session prediction | ID quá dễ đoán hoặc có entropy yếu | CSPRNG và session ID generator phù hợp |
| Broken authorization | Session hợp lệ truy cập tài nguyên không thuộc quyền | Kiểm tra quyền trên từng request và từng object |
| Token/session replay | Bearer token đã bị lộ được dùng lại | Kết nối an toàn, thời hạn, rotation/revocation tùy loại token |

**SameSite không thay thế CSRF protection** và **HttpOnly không chống XSS** theo nghĩa ngăn được script độc hại gọi API của chính trang. Tương tự, thay JSESSIONID trên Tomcat không tự xoay JWT, refresh token hoặc cookie phiên của hệ thống SSO bên ngoài.

## 16. Tình huống thực tế: đổi ID nhưng người dùng mất giỏ hàng

Một ứng dụng thương mại điện tử chạy Tomcat có session ẩn danh chứa giỏ hàng. Nhóm phát triển sửa session fixation bằng cách invalidate toàn bộ session khi login, rồi tạo session mới. Kiểm thử xác minh ID cũ không còn truy cập được tài khoản, nhưng người dùng phản ánh giỏ hàng biến mất sau khi đăng nhập.

Nguyên nhân không phải do xoay ID sai mà do **chiến lược xóa state**:

1. Trước login, giỏ hàng gắn với session ẩn danh.
2. Handler gọi session.invalidate() mà chưa đọc dữ liệu cần chuyển.
3. Session mới chỉ có thông tin user, không có giỏ hàng.
4. Browser nhận cookie mới, bảo vệ fixation đạt nhưng tính năng nghiệp vụ bị mất.

Hai hướng giải quyết:

- Dùng changeSessionId() nếu muốn giữ cùng HttpSession và các thuộc tính hợp lệ; kiểm soát kỹ dữ liệu giữ lại.
- Nếu muốn tạo session mới, trước khi invalidate chỉ lấy **những thuộc tính được allowlist**, validate lại (owner, giá, stock, quyền truy cập), sau đó gắn vào session mới.

Không nên sao chép toàn bộ thuộc tính ẩn danh sang session mới chỉ để giữ trải nghiệm. Một thuộc tính session chứa redirect target, tenant hoặc quyền không được xác thực có thể bị lợi dụng dù ID đã thay. Khi hoàn thiện, cần có test cả hai chiều: **ID cũ không còn quyền** và **dữ liệu hợp lệ được giữ đúng nghiệp vụ**.

## 17. Checklist bảo vệ session trong Tomcat

1. Xác định cơ chế xác thực: container FORM, framework hay custom servlet.
2. Tìm ranh giới login thành công; bảo đảm session ID được thay tại đây hoặc session mới được tạo an toàn.
3. Kiểm thử old ID không còn nhận quyền mới sau login; không chỉ kiểm tra có Set-Cookie.
4. Bảo đảm session ID mới được tạo từ nguồn ngẫu nhiên mật mã; không dùng mã dự đoán được.
5. Bật HTTPS public; cấu hình session cookie Secure và HttpOnly, Path/Domain đúng phạm vi.
6. Chọn SameSite dựa trên các luồng đăng nhập thật; tiếp tục dùng CSRF protection.
7. Tránh URL session tracking; ưu tiên chỉ COOKIE và không để JSESSIONID trong URL hoặc log.
8. Quyết định rõ thuộc tính session ẩn danh nào được phép giữ sau xác thực.
9. Với container-managed authentication, kiểm tra chính sách Authenticator; với framework, kiểm tra session fixation strategy.
10. Logout phải thu hồi session/auth state phía server, không chỉ xóa cookie phía browser.
11. Xác thực lại hoặc nâng quyền phải được xem là một ranh giới bảo mật cần đánh giá khả năng rotate/revoke.
12. Nếu dùng cluster, kiểm chứng rotation và thu hồi ID cũ trên tất cả node đang phục vụ.
13. Ghi event rotation một cách an toàn, không log raw session ID hoặc Cookie.
14. Test đồng thời login, redirect, AJAX, SSO callback, timeout, logout và rollback.
15. Sau mỗi lần thay cấu hình bảo mật hoặc phiên bản Tomcat/framework, chạy lại regression test cho cả user chưa đăng nhập lẫn đã đăng nhập.

## 18. Tài liệu tham khảo

- Apache Tomcat 10.1, The Valve Component (Authenticator, changeSessionIdOnAuthentication): https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1, The Cookie Processor Component (sameSiteCookies): https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html
- Apache Tomcat 10.1, The Context Container (sessionCookiePath và phạm vi cookie): https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1, The SessionIdGenerator Component: https://tomcat.apache.org/tomcat-10.1-doc/config/sessionidgenerator.html
- Jakarta Servlet Specification và API: https://jakarta.ee/specifications/servlet/
- OWASP Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html

Khi triển khai trên Tomcat 9, 10.1 hoặc 11, phải đối chiếu tài liệu **đúng nhánh và bản vá** đang chạy. Namespace javax.servlet/jakarta.servlet, thuộc tính của Authenticator, CookieProcessor và loại session manager có thể khác nhau giữa những môi trường; ví dụ trong bài tập trung vào cách tư duy và API phổ biến, không thay thế kiểm thử thực tế.

## Kết luận

**Session fixation xảy ra khi một session ID đã biết trước login vẫn có thể dùng để truy cập session sau khi nạn nhân xác thực.** Bảo vệ căn bản là thay ID ngay tại ranh giới authentication: dùng HttpServletRequest.changeSessionId() khi muốn giữ các thuộc tính session đã được kiểm soát, hoặc invalidate session cũ rồi tạo session mới nếu muốn tách toàn bộ state. Tomcat Authenticator có cơ chế đổi ID khi xác thực theo cấu hình của nó; ứng dụng tự viết hoặc framework cần xác định rõ ai đảm nhiệm bước này. Bảo vệ cookie bằng Secure, HttpOnly, SameSite phù hợp, dùng HTTPS, tránh URL tracking và thu hồi session đúng cách khi logout. Cuối cùng, tiêu chí nghiệm thu quan trọng nhất không chỉ là **S1 khác S0** mà là **S0 không còn khả năng truy cập phiên đã đăng nhập** trong toàn bộ đường đi qua Tomcat, proxy và các node của hệ thống.
