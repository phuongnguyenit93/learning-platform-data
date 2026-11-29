# JSESSIONID, cookie và nhận diện phiên

HTTP về cơ bản là giao thức không lưu trạng thái giữa các request. Khi một người dùng mở giỏ hàng, đăng nhập rồi gửi yêu cầu tiếp theo, ứng dụng Java web vẫn cần nhận ra những request đó thuộc cùng một **phiên làm việc (session)**. Servlet API cung cấp `HttpSession` để quản lý trạng thái ở phía server; Apache Tomcat triển khai Session Manager và cơ chế nhận diện session trên mỗi HTTP request.

Trong cấu hình phổ biến, Tomcat gửi một cookie tên **`JSESSIONID`** cho trình duyệt. Giá trị của cookie là một định danh khó đoán, dùng để tìm session tương ứng trong phạm vi ứng dụng. Cookie **không chứa toàn bộ dữ liệu `HttpSession`** và bản thân nó không chứng minh người dùng đã đăng nhập. Cách tạo, gửi, nhận, xoay vòng và bảo vệ định danh này ảnh hưởng trực tiếp đến bảo mật, trải nghiệm đăng nhập, cân bằng tải và xử lý sự cố production.

## 1. Phân biệt HTTP request, cookie và session

Ba khái niệm thường đi cùng nhau nhưng đảm nhiệm nhiệm vụ khác nhau:

| Khái niệm | Nằm ở đâu? | Chức năng |
|---|---|---|
| HTTP request/response | Giữa client, proxy và Tomcat | Truyền dữ liệu của một lần tương tác |
| Cookie `JSESSIONID` | Lưu ở user agent và được gửi trong HTTP header | Mang định danh để server tìm session ở request sau |
| `HttpSession` | Do Servlet container quản lý ở phía server, theo cấu hình Manager | Giữ các attribute và vòng đời session của web application |
| Authentication state | Do ứng dụng/container/security framework quản lý | Xác định ai đã đăng nhập và được phép làm gì |

Ví dụ, `HttpSession` của ứng dụng bán hàng có thể giữ mã giỏ hàng, lựa chọn giao diện hoặc một tham chiếu tới trạng thái đăng nhập. Trình duyệt chỉ cần mang định danh để server truy xuất đúng session. Dữ liệu nhạy cảm không nên được đưa vào giá trị cookie hoặc giữ vô thời hạn trong session.

**Quan trọng:** Session ID là một bearer token: ai có định danh hợp lệ có thể có khả năng truy cập trạng thái gắn với session nếu các lớp bảo vệ khác không ngăn chặn. Vì vậy cần bảo vệ `JSESSIONID` như thông tin nhạy cảm và không log nguyên giá trị.

## 2. Luồng tạo và nhận diện session

Khi người dùng truy cập endpoint chưa có session, ứng dụng có thể quyết định tạo một session bằng `request.getSession(true)` hoặc `request.getSession()`. Tomcat cấp định danh, lưu session và gửi cookie qua response. Ở các request tiếp theo, browser gửi cookie phù hợp với host/path và các thuộc tính bảo mật; Tomcat tra định danh trong Session Manager của Context.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant T as Tomcat
    participant S as Session Manager
    participant A as Servlet / App
    B->>P: GET /orders/cart (chưa có session)
    P->>T: Forward request
    T->>A: HttpServletRequest
    A->>T: request.getSession(true)
    T->>S: Tạo HttpSession với ID ngẫu nhiên
    T-->>B: Set-Cookie: JSESSIONID=...; Path=/orders; HttpOnly; Secure
    B->>P: GET /orders/cart + Cookie: JSESSIONID=...
    P->>T: Chuyển tiếp Cookie
    T->>S: Tra session theo ID và Context
    S-->>T: HttpSession còn hiệu lực
    T->>A: Request gắn với session
    A-->>B: Trả nội dung giỏ hàng
```

Sơ đồ rút gọn các bước qua proxy. Trên thực tế, `Set-Cookie` chỉ xuất hiện khi cần tạo/cập nhật cookie, không bắt buộc ở mọi response. Nếu ứng dụng không tạo session thì request không nhất thiết nhận `JSESSIONID`.

## 3. Cookie `JSESSIONID` trông như thế nào?

Một phản hồi minh họa khi server tạo session:

```http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Set-Cookie: JSESSIONID=<opaque-random-id>; Path=/orders; Secure; HttpOnly; SameSite=Lax

<html>...</html>
```

Ở request sau, browser gửi phần tên và giá trị cookie, **không gửi lại các thuộc tính** như Path, Secure hoặc HttpOnly:

```http
GET /orders/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=<opaque-random-id>
```

Các phần của `Set-Cookie`:

- `JSESSIONID`: tên cookie theo quy ước session tracking phổ biến của Servlet/Tomcat; có thể được cấu hình lại khi thực sự cần.
- `<opaque-random-id>`: định danh do server sinh; ứng dụng không nên suy diễn user, role hoặc quyền từ cấu trúc chuỗi này.
- `Path=/orders`: browser chỉ gửi cookie tới các đường dẫn phù hợp với path này.
- `Secure`: browser chỉ gửi cookie qua kết nối HTTPS theo quy tắc của user agent.
- `HttpOnly`: không cho JavaScript phía trang truy cập cookie bằng `document.cookie`.
- `SameSite=Lax`: hướng dẫn browser hạn chế gửi cookie trong một số bối cảnh cross-site; cần đánh giá theo luồng xác thực thực tế.

Đây là ví dụ **đã được harden**, không phải khẳng định tất cả thuộc tính có cùng giá trị mặc định trên mọi Tomcat, mọi Context hoặc mọi cách triển khai. Đặc biệt, `SameSite` và `Secure` cần được xác nhận trên response thật.

## 4. Browser quyết định khi nào gửi cookie

Cookie được gửi lại khi request thỏa các điều kiện của browser và các thuộc tính cookie:

1. **Host/Domain:** cookie host-only thường chỉ gửi tới đúng host đã đặt nó. Nếu khai báo `Domain`, phạm vi có thể mở rộng tới các subdomain phù hợp.
2. **Path:** cookie chỉ được gửi tới request path khớp. `Path=/orders` không tự gửi tới `/inventory`.
3. **Secure:** cookie `Secure` chỉ được gửi qua HTTPS theo hành vi bảo mật của browser.
4. **SameSite:** điều khiển gửi cookie trong bối cảnh same-site/cross-site theo chính sách browser.
5. **Expires/Max-Age:** cookie hết hạn ở browser sẽ không còn được gửi, nhưng điều đó khác với session timeout phía server.
6. **Cookie policy:** chế độ chặn cookie, third-party cookie policy hoặc profile riêng tư có thể ảnh hưởng.

Với ứng dụng Context `/orders`, cookie thường có path gắn với Context đó; Context root có thể dùng `/`. Không tự mở rộng `Path=/` để nhiều ứng dụng dùng chung cookie trừ khi có thiết kế phiên và bảo mật rõ ràng.

Một request có thể mang nhiều cookie. Tomcat cần chọn cookie có tên và quy tắc tracking phù hợp. Khi browser lưu các cookie cùng tên nhưng khác Path/Domain, request có thể chứa giá trị gây nhầm lẫn; đây là nguyên nhân thường gặp của lỗi đăng nhập lúc được lúc không khi nhiều ứng dụng chạy trên cùng host.

## 5. `HttpSession` thuộc về Context, không phải toàn JVM

Tomcat quản lý session theo web application Context. Hai ứng dụng `/orders` và `/inventory` chạy trên cùng instance không tự chia sẻ toàn bộ `HttpSession` chỉ vì cùng dùng tên cookie `JSESSIONID`.

```text
Tomcat instance
├── Context /orders
│   ├── Session Manager của orders
│   └── HttpSession A
└── Context /inventory
    ├── Session Manager của inventory
    └── HttpSession B
```

Ngay cả khi hai Context cùng nhận một chuỗi session ID do cấu hình cookie dùng chung, session attribute của chúng vẫn thuộc Session Manager riêng. **Cùng ID không đồng nghĩa dùng chung session object hoặc trạng thái đăng nhập.**

Nếu cần Single Sign-On (SSO) giữa các ứng dụng, hãy thiết kế bằng cơ chế xác thực liên ứng dụng như OpenID Connect, một identity provider phù hợp, hoặc cơ chế SSO container có kiểm soát. Không coi việc đổi `sessionCookiePath` thành `/` hoặc đặt cùng tên cookie là một hệ thống SSO hoàn chỉnh.

## 6. Tạo và đọc session bằng Servlet API

Các phương thức thường dùng trên `HttpServletRequest`:

| API | Ý nghĩa |
|---|---|
| `getSession()` | Trả session hiện tại; tạo mới nếu chưa có |
| `getSession(true)` | Tương tự: cho phép tạo session mới |
| `getSession(false)` | Trả session hiện tại nếu tồn tại và còn hiệu lực; không tạo mới |
| `getRequestedSessionId()` | ID được client gửi trong request, có thể không hợp lệ |
| `isRequestedSessionIdValid()` | Kiểm tra định danh request có ánh xạ tới session hợp lệ trong Context hay không |
| `isRequestedSessionIdFromCookie()` | Client truyền ID bằng cookie theo cơ chế tracking |
| `isRequestedSessionIdFromURL()` | Client truyền ID theo URL rewriting |
| `changeSessionId()` | Đổi ID của session hiện tại; cần session đang tồn tại |

Ví dụ Servlet chỉ tạo session nếu người dùng thực sự cần giỏ hàng:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/cart/session")
public class CartSessionServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);

        if (session == null) {
            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
            return;
        }

        Object cartId = session.getAttribute("cartId");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(cartId == null ? "empty" : "has-cart");
    }
}
```

Mã ví dụ không xuất session ID hoặc dữ liệu người dùng ra response. Dùng `getSession(false)` cho các endpoint chỉ cần kiểm tra sự tồn tại giúp tránh tạo hàng loạt session không cần thiết khi crawler, health check hoặc request vô danh truy cập.

## 7. Khi nào `JSESSIONID` được tạo và gửi?

Không phải cứ truy cập một URL trên Tomcat là có cookie `JSESSIONID`. Cookie có thể được tạo khi:

- Servlet hoặc framework gọi `getSession()`/`getSession(true)`.
- Security framework hoặc container-managed authentication cần session để lưu trạng thái xác thực.
- Một JSP, tag hoặc framework tạo session theo hành vi của nó.

Nếu ứng dụng thực sự stateless, không chủ động dùng session và không có framework nào tạo session, response có thể hoàn toàn không có cookie này.

Khi có session tồn tại nhưng client không gửi cookie hợp lệ, Tomcat có thể cấp một session mới sau khi code yêu cầu. Với một cookie ID không còn hiệu lực, `getRequestedSessionId()` vẫn có thể trả chuỗi ID client gửi, trong khi `isRequestedSessionIdValid()` trả `false`.

Đừng xây logic theo giả định `getRequestedSessionId() != null` nghĩa là người dùng đã đăng nhập hoặc có session hợp lệ. Phải kiểm tra phiên còn hiệu lực và xác thực người dùng qua cơ chế security của ứng dụng.

## 8. Phân biệt ID được yêu cầu và ID của session hiện tại

Ví dụ dùng để kiểm tra trong môi trường test:

```java
String suppliedId = request.getRequestedSessionId();
boolean valid = request.isRequestedSessionIdValid();
boolean fromCookie = request.isRequestedSessionIdFromCookie();
HttpSession active = request.getSession(false);

// Không ghi suppliedId hoặc active.getId() nguyên văn vào log production.
log.info("sessionSupplied={}, valid={}, cookieSource={}, active={}",
        suppliedId != null, valid, fromCookie, active != null);
```

Một số tình huống:

| Request | `getRequestedSessionId()` | `isRequestedSessionIdValid()` | `getSession(false)` |
|---|---|---|---|
| Chưa từng có cookie/ID | Thường `null` | `false` | `null` nếu code chưa tạo session |
| Có cookie ID còn hiệu lực | Có giá trị | `true` | Session tương ứng |
| Có cookie ID đã hết hạn/không tồn tại | Có thể có giá trị cũ | `false` | `null` nếu không có session mới |
| URL có session ID, nếu cho phép URL tracking | Có giá trị theo URL | Tùy session có tồn tại | Session tương ứng nếu còn hiệu lực |

Đây là hình dung thường gặp khi request bắt đầu. Nếu các Filter hoặc Servlet khác đã tạo session trước khi điểm kiểm tra chạy, kết quả `getSession(false)` có thể khác. Cần xem toàn bộ filter chain và framework đang dùng.

## 9. Vòng đời của một session

Một session có thể được tạo, truy cập nhiều lần, thay đổi attribute rồi bị hết hạn hoặc vô hiệu hóa:

```mermaid
stateDiagram-v2
    [*] --> Absent
    Absent --> Active: getSession(true)
    Active --> Active: request hợp lệ / cập nhật lastAccessedTime
    Active --> Rotated: changeSessionId()
    Rotated --> Active: session tiếp tục với ID mới
    Active --> Invalid: invalidate()
    Active --> Expired: idle timeout
    Invalid --> [*]
    Expired --> [*]
```

Vòng đời ở đây là khái niệm. Container có thể phát hiện session hết hạn theo thời điểm truy cập hoặc tác vụ housekeeping; không nhất thiết xóa object đúng từng mili giây ngay khi chạm ngưỡng.

`HttpSession` cung cấp `getCreationTime()`, `getLastAccessedTime()`, `getMaxInactiveInterval()`, `setMaxInactiveInterval(seconds)`, `invalidate()` và các phương thức quản lý attribute. Đây là API Servlet tiêu chuẩn. Tomcat hiện thực cơ chế lưu trữ và dọn session qua Manager của Context.

## 10. Đổi session ID để chống session fixation

**Session fixation** xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một session ID mà kẻ tấn công biết trước, rồi nạn nhân đăng nhập và ứng dụng tiếp tục giữ ID đó. Nếu hệ thống không đổi ID khi nâng đặc quyền, kẻ tấn công có thể thử sử dụng lại ID ấy.

Servlet API hỗ trợ đổi định danh của session đang tồn tại:

```java
HttpSession session = request.getSession(false);

if (session == null) {
    session = request.getSession(true);
}

// Gọi ở ranh giới xác thực thành công / nâng đặc quyền.
String newId = request.changeSessionId();

// Không log hoặc trả newId ra client theo cách không an toàn.
session.setAttribute("authenticatedUserId", trustedUserId);
```

Ví dụ minh họa API, không phải hệ thống login hoàn chỉnh. Việc xác thực credential, role, CSRF và xác nhận đăng nhập phải được thực hiện bởi container/framework có bảo mật phù hợp. Nếu framework đã xoay session ID khi login, không tự lặp lại mà không hiểu chính sách của nó.

`changeSessionId()` thay ID của **session hiện tại**, không cần tạo một object session mới để giữ attribute. Tùy yêu cầu, khi chuyển từ phiên vô danh sang phiên xác thực có thể cần xóa một số attribute cũ hoặc cấp session mới theo chính sách security. Dù dùng cách nào, ID cũ không được tiếp tục là chìa khóa hợp lệ cho phiên đã nâng đặc quyền.

## 11. Logout: invalidation phía server và xử lý cookie phía client

Khi logout, bước quan trọng là **vô hiệu hóa session phía server** để ID cũ không thể tiếp tục truy cập trạng thái phiên:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}

response.sendRedirect(request.getContextPath() + "/login");
```

Không nên coi việc browser xóa cookie là đủ để logout: một session ID cũ có thể vẫn còn hiệu lực phía server nếu ứng dụng chưa invalidate. Ngược lại, invalidate phía server giải quyết việc dùng lại ID; xóa cookie trong browser giúp giao diện và luồng client tránh gửi lại ID cũ.

Nếu cần chủ động xóa cookie, response phải gửi một cookie có **cùng tên và phạm vi Path/Domain phù hợp** với cookie ban đầu cùng `Max-Age=0`. Ví dụ minh họa khi Context path là `/orders` và cookie gốc là host-only:

```http
Set-Cookie: JSESSIONID=; Path=/orders; Max-Age=0; Secure; HttpOnly
```

Việc gửi cookie xóa phụ thuộc cấu hình cookie đang sử dụng; không hard-code `Path=/orders` cho tất cả ứng dụng hoặc dùng `Domain` khác cookie gốc. Một số framework/container thực hiện phần này tự động theo chính sách logout.

Nếu hệ thống dùng SSO, refresh token hoặc session ở IdP, `HttpSession.invalidate()` chỉ hủy session của ứng dụng hiện tại. Đăng xuất toàn hệ thống đòi hỏi thêm quy trình logout của identity provider và các phiên liên quan.

## 12. Các thuộc tính bảo mật quan trọng của session cookie

| Thuộc tính | Mục tiêu | Lưu ý |
|---|---|---|
| `Secure` | Hạn chế gửi cookie qua kết nối không mã hóa | Cần HTTPS ở phía browser; cấu hình proxy/TLS đúng |
| `HttpOnly` | Ngăn JS đọc trực tiếp giá trị cookie bằng `document.cookie` | Không ngăn hoàn toàn XSS, CSRF hay request giả mạo |
| `SameSite` | Hạn chế cookie trong một số request cross-site | Cần phù hợp OAuth/OIDC, SAML, cross-site POST và embedded app |
| `Path` | Giới hạn URL path browser gửi cookie | Không phải ranh giới bảo mật thay thế phân quyền |
| `Domain` | Quy định phạm vi host/subdomain | Không mở rộng không cần thiết; ưu tiên host-only |
| `Max-Age` / `Expires` | Thời gian lưu cookie phía browser | Độc lập với session timeout phía server |

Một cấu hình production dùng HTTPS thường đặt `Secure` và `HttpOnly`. `SameSite` nên được quyết định từ luồng tích hợp thay vì bật `Strict` một cách máy móc: đăng nhập liên miền, cổng thanh toán hoặc SSO có thể cần hành vi khác.

Thuộc tính `Secure` không tự mã hóa cookie; TLS bảo vệ dữ liệu trên đường truyền. `HttpOnly` giảm khả năng JavaScript đọc trực tiếp ID, nhưng script độc hại trong cùng origin vẫn có thể gửi request mang cookie. XSS prevention và content security policy vẫn quan trọng.

## 13. `SameSite` và CSRF: hai lớp bảo vệ khác nhau

`SameSite` giúp browser hạn chế gửi cookie khi request xuất phát từ bối cảnh cross-site. Các chế độ thường gặp:

- `Strict`: hạn chế mạnh, có thể làm gián đoạn điều hướng từ trang bên ngoài vào trạng thái đã đăng nhập.
- `Lax`: cho phép một số điều hướng top-level an toàn hơn, hạn chế nhiều loại cross-site request khác.
- `None`: cho phép các tình huống cross-site phù hợp; browser hiện đại thường yêu cầu cookie có `Secure` khi dùng `SameSite=None`.

`SameSite` **không thay thế** kiểm soát CSRF ở những endpoint thay đổi dữ liệu. Với ứng dụng sử dụng cookie session để xác thực, vẫn cần CSRF token hoặc biện pháp chống CSRF phù hợp, kiểm tra phương thức HTTP và chính sách `Origin`/`Referer` khi cần.

Ví dụ một ứng dụng tích hợp IdP trả về bằng cross-site POST có thể gặp lỗi mất session nếu cookie đang dùng `SameSite=Lax` hoặc `Strict`. Hãy kiểm thử luồng đăng nhập trên browser thực tế và thiết kế session/state phù hợp trước khi đổi sang `None`; không vô hiệu hóa các biện pháp CSRF chỉ để giải quyết một lỗi redirect.

## 14. Cấu hình session cookie theo Servlet API

Servlet API cung cấp `SessionCookieConfig` thông qua `ServletContext.getSessionCookieConfig()`. Có thể cấu hình tên, path, HttpOnly, Secure và một số thuộc tính khác **trong giai đoạn khởi tạo ứng dụng**, trước khi Context hoàn thành startup.

Ví dụ listener với Servlet API namespace `jakarta.servlet`:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.SessionTrackingMode;
import jakarta.servlet.annotation.WebListener;
import java.util.EnumSet;

@WebListener
public class SessionConfiguration implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        SessionCookieConfig cookie = context.getSessionCookieConfig();

        cookie.setHttpOnly(true);
        cookie.setSecure(true); // Chỉ dùng khi browser truy cập qua HTTPS.
        context.setSessionTrackingModes(
                EnumSet.of(SessionTrackingMode.COOKIE));
    }
}
```

Ví dụ dùng khi ứng dụng được truy cập qua HTTPS và muốn chỉ theo dõi session bằng cookie. Trong Tomcat độc lập, `server.xml`, Context descriptor hoặc framework cũng có thể điều khiển cookie. Phải biết nơi nào có hiệu lực và tránh cấu hình mâu thuẫn. Nếu ứng dụng dùng Servlet API cũ, import tương ứng là `javax.servlet.*`.

Đừng đặt `SessionCookieConfig` trong một request handler sau khi Context đã khởi tạo: Servlet container có thể từ chối việc sửa cấu hình ở thời điểm đó. Ngoài ra, không cần đổi tên `JSESSIONID` nếu chưa có lý do tương thích rõ ràng.

## 15. Khai báo `web.xml` cho session tracking và timeout

Có thể cấu hình session theo deployment descriptor chuẩn:

```xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

`session-timeout` trong `web.xml` tính bằng **phút**; `HttpSession.setMaxInactiveInterval(int)` tính bằng **giây**. Nhầm hai đơn vị có thể dẫn tới phiên hết hạn sớm hoặc tồn tại quá lâu.

Ví dụ ứng dụng muốn timeout 30 phút cho session hiện tại:

```java
HttpSession session = request.getSession(true);
session.setMaxInactiveInterval(30 * 60); // giây
```

Timeout inactivity phía server không phải giá trị `Max-Age` của cookie. Browser có thể giữ cookie trong khi session trên Tomcat đã bị hủy vì không hoạt động; khi gửi ID cũ, request không tự khôi phục session cũ.

## 16. `SameSite` trong Tomcat: cấu hình riêng của container

Tùy phiên bản Tomcat, có thể cấu hình `SameSite` cho cookie bằng `CookieProcessor` trong Context descriptor. Ví dụ:

```xml
<Context>
    <CookieProcessor className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
                     sameSiteCookies="lax" />
</Context>
```

Đây là **cấu hình Tomcat-specific**, không phải `@WebServlet` hay thuộc tính Servlet API dùng được ở mọi container. Tên thuộc tính và chế độ hỗ trợ cần được kiểm tra theo đúng Tomcat version. Lưu ý CookieProcessor có thể ảnh hưởng đến nhiều cookie do Context xử lý, không chỉ riêng `JSESSIONID`.

Các phiên bản Servlet/Jakarta mới có thể cung cấp thêm API thao tác thuộc tính cookie; đừng giả định một thuộc tính Tomcat riêng luôn có cùng cách cấu hình trên container khác. Kiểm tra `Set-Cookie` thực tế sau khi thay đổi và kiểm thử trên browser mục tiêu.

## 17. Reverse proxy và TLS termination

Nhiều hệ thống triển khai:

```text
Browser --HTTPS--> Nginx/Ingress/Load Balancer --HTTP nội bộ--> Tomcat
```

Browser nhận HTTPS nhưng Tomcat có thể thấy kết nối nội bộ HTTP. Nếu ứng dụng hoặc container dựa vào `request.isSecure()` mà không được cấu hình nhận biết proxy tin cậy, nó có thể suy ra sai scheme của request gốc, tạo redirect `http://...` hoặc thiết lập cookie `Secure` không đúng với chính sách mong muốn.

Cách tiếp cận:

1. Chỉ cho phép proxy đáng tin cậy kết nối trực tiếp tới Connector nội bộ.
2. Cấu hình `RemoteIpValve` hoặc thuộc tính proxy của Connector phù hợp với topology.
3. Chỉ tin các forwarded header do proxy được kiểm soát cung cấp; không chấp nhận client giả mạo `X-Forwarded-Proto`.
4. Đặt `Secure` cho session cookie nếu browser luôn truy cập bằng HTTPS; xác minh trong response thật.
5. Kiểm tra cookie qua browser DevTools và các lớp proxy để tránh rewrite `Set-Cookie` ngoài ý muốn.

Ví dụ đơn giản của một số cấu hình Tomcat khi ở sau proxy cố định:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           scheme="https"
           secure="true"
           proxyName="shop.example.com"
           proxyPort="443" />
```

Chỉ dùng nếu Connector thực sự chỉ nhận traffic đi qua HTTPS tại proxy tin cậy. Nếu cùng Connector vừa nhận HTTP trực tiếp vừa nhận request từ proxy, cấu hình cố định trên có thể tạo thông tin sai; khi đó cần thiết kế lại đường vào hoặc dùng cơ chế xử lý proxy phù hợp.

## 18. URL rewriting: `;jsessionid=...` và rủi ro

Servlet API hỗ trợ session tracking qua URL khi cookie không khả dụng và chế độ tracking URL được cho phép. Tomcat có thể gắn ID vào URL dạng path parameter:

```text
/orders/cart;jsessionid=<opaque-random-id>
```

Đây **không phải** query parameter thông thường `?jsessionid=...`. Với `HttpServletResponse.encodeURL()` hoặc `encodeRedirectURL()`, container có thể bổ sung ID vào URL khi cần theo chính sách tracking:

```java
String url = response.encodeURL(request.getContextPath() + "/cart");
response.getWriter().println("<a href=\"" + url + "\">Cart</a>");
```

Trong production ưu tiên cookie-only session tracking nếu ứng dụng không cần hỗ trợ client từ chối cookie. URL chứa session ID có nhiều rủi ro: bị ghi trong access log, lịch sử browser, bookmark, proxy, chia sẻ liên kết hoặc bị rò qua `Referer` tùy điều kiện. Phần lớn ứng dụng nên vô hiệu hóa URL-based session tracking và đảm bảo chức năng dựa vào cookie an toàn.

Nếu ứng dụng legacy còn dùng URL rewriting, không đưa URL có ID ra log/analytics và phải có biện pháp chống session fixation/hijacking, đồng thời lập kế hoạch chuyển sang cookie-only. Việc bật `HttpOnly` không bảo vệ session ID đã nằm trong URL.

## 19. Cookie path và nhiều ứng dụng trên cùng host

Một Tomcat có thể chạy `/orders` và `/inventory` dưới cùng `shop.example.com`. Khi cookie dùng Path theo Context, browser có thể giữ hai cookie tên `JSESSIONID` nhưng Path khác nhau:

```http
Set-Cookie: JSESSIONID=<id-orders>; Path=/orders; Secure; HttpOnly
Set-Cookie: JSESSIONID=<id-inventory>; Path=/inventory; Secure; HttpOnly
```

Request tới `/orders/cart` thường chỉ gửi cookie phù hợp với `/orders`. Đây là cách cô lập tracking cookie theo đường dẫn; dữ liệu session còn được cô lập bởi Session Manager của Context.

Tomcat có tùy chọn như `sessionCookiePath` để đặt path khác mặc định. Nếu đặt `sessionCookiePath="/"` cho nhiều ứng dụng, tất cả có thể nhận cùng tên cookie trên một host; điều đó làm tăng nguy cơ các ứng dụng ghi đè cookie, dùng lại ID theo hành vi cấu hình cụ thể hoặc gây sai lệch khi login/logout. Không sử dụng cấu hình path chung như một thủ thuật SSO.

Nếu ứng dụng được public dưới prefix khác với `contextPath` nội bộ (ví dụ proxy chuyển `/shop/orders` tới `/orders`), cần kiểm tra `Path` của cookie có khớp URL **phía browser** hay không. Proxy có thể cần cấu hình rewrite cookie path rõ ràng; tránh sửa cả hai phía khiến browser không bao giờ gửi lại cookie.

## 20. Session timeout và thời gian lưu cookie là hai đồng hồ

Giả sử:

- Session Manager đặt inactivity timeout 30 phút.
- Browser lưu một session cookie không có `Max-Age`/`Expires` cố định.

Người dùng rời trang trong 40 phút; browser có thể vẫn giữ cookie (kể cả sau cơ chế browser session restore), nhưng phía Tomcat đã có thể hết hạn session. Khi người dùng quay lại, Tomcat nhận ID cũ nhưng không tìm thấy session hợp lệ. Ứng dụng cần đưa người dùng tới trạng thái phù hợp, ví dụ đăng nhập lại hoặc tạo một phiên vô danh mới.

Ngược lại, nếu cookie bị xóa trước khi session phía server hết hạn, phiên server có thể chưa được dọn ngay nhưng client không còn ID để tiếp tục sử dụng. Hãy đặt session timeout, cookie lifetime, absolute timeout của chính sách xác thực và logout theo mục tiêu bảo mật, không chỉ sửa một tham số rồi cho rằng chúng đồng bộ.

Trong các hệ thống có dữ liệu bền vững, việc session hết hạn không được làm mất đơn hàng hoặc giao dịch đã xác nhận. Lưu trạng thái nghiệp vụ vào database và coi session là trạng thái giao diện/xác thực có thời hạn.

## 21. Session trên nhiều instance: sticky session và replication

Khi hai Tomcat instance nằm sau load balancer, request liên tiếp có thể đi tới hai JVM khác nhau. Nếu session chỉ nằm trong RAM của instance A, request tới B có thể không tìm thấy session đó:

```mermaid
flowchart TD
    B[Browser: JSESSIONID] --> LB[Load Balancer]
    LB --> A[Tomcat A / Session Manager A]
    LB --> C[Tomcat B / Session Manager B]
    A --> SA[HttpSession A trong RAM]
    C --> SB[Không có HttpSession A nếu không chia sẻ trạng thái]
```

Các phương án:

| Phương án | Cách hoạt động | Giới hạn |
|---|---|---|
| Sticky session | Load balancer cố gửi request của client về cùng một node | Node chết có thể làm mất session nếu không replicate/persist |
| Tomcat session replication | Chia sẻ session giữa node theo cơ chế clustering hỗ trợ | Chi phí mạng/serialization và yêu cầu cấu hình đúng |
| External session store | Session được lưu qua hệ thống bên ngoài hoặc framework tích hợp | Cần quản lý availability, TTL, serialization và bảo mật |
| Stateless authentication | Request có token và server kiểm tra mà không phụ thuộc session RAM cho xác thực | Không tự thay thế mọi dữ liệu session nghiệp vụ |

Tomcat có cấu hình `jvmRoute` ở Engine dùng trong một số thiết kế sticky session, dẫn tới ID dạng có hậu tố route, chẳng hạn `<random-id>.nodeA`. Route giúp hệ thống định tuyến, không phải bằng chứng xác thực, và tên/hậu tố cụ thể phụ thuộc topology. Không parse hậu tố route trong mã nghiệp vụ để quyết định quyền của user.

Khi làm rolling deployment, phải kiểm tra chuyện request chuyển node, session migration và session attribute serialize tương thích với phiên bản ứng dụng mới. Chỉ giữ cookie của browser không giúp duy trì session nếu phía node mới không có bản trạng thái tương ứng.

## 22. Session ID là dữ liệu nhạy cảm: phòng chống chiếm phiên

Một số đường tấn công phổ biến:

- **Session hijacking:** kẻ tấn công lấy được session ID còn hiệu lực qua XSS, log, thiết bị bị xâm nhập hoặc kênh mạng không an toàn.
- **Session fixation:** người dùng bị ép dùng một ID có sẵn trước đăng nhập và ID không được đổi khi nâng đặc quyền.
- **Session leakage qua URL:** ID xuất hiện trong log, liên kết chia sẻ hoặc lịch sử browser.
- **Cookie overwrite/tossing:** cookie có cùng tên nhưng scope khác gây nhầm lẫn hoặc bị lạm dụng nếu Domain/Path quá rộng.
- **CSRF:** browser tự đính kèm cookie session khi gửi một số request, nên attacker có thể khai thác endpoint thay đổi trạng thái nếu không có phòng vệ CSRF.

Các biện pháp cần phối hợp: HTTPS mọi nơi, HSTS khi phù hợp, `Secure`, `HttpOnly`, `SameSite`, xoay session ID khi login/nâng quyền, timeout và invalidation, CSRF token, chống XSS, phân quyền theo server, quản trị secret và log an toàn.

Không bao giờ dùng `JSESSIONID` do client cung cấp để tự dựng principal hoặc cho phép truy cập mà chưa kiểm tra session/authentication còn hợp lệ. Tránh lưu ID nguyên vẹn trong URL, log, analytics, crash report hoặc database audit không cần thiết. Nếu cần truy vết, dùng correlation ID độc lập hoặc hash có khóa theo chính sách quan sát của tổ chức.

## 23. Debug cookie và session bằng browser và HTTP client

Khi người dùng báo mất đăng nhập hoặc bị tạo session mới liên tục, nên kiểm tra theo trình tự:

1. Response tạo session có header `Set-Cookie: JSESSIONID=...` hay không?
2. Browser có chấp nhận cookie không? DevTools có cảnh báo `Secure`, `SameSite`, Domain/Path hoặc cookie policy không?
3. Request kế tiếp có gửi header `Cookie` tương ứng không?
4. Cookie ID có được Tomcat xác nhận còn hiệu lực không? Kiểm tra flag validity thay vì log ID thật.
5. Request đã đến đúng Context và đúng Tomcat instance chưa?
6. Nếu load balancer đổi node, session có được replicate/persist hoặc định tuyến sticky không?
7. Ứng dụng có gọi `invalidate()`, `changeSessionId()` hoặc tạo session mới theo vòng đời authentication không?

Ví dụ minh họa với một endpoint test **được thiết kế chủ động tạo session**, không phải endpoint production bất kỳ:

```bash
# Lưu cookie nhận được ở lần truy cập đầu.
curl --silent --show-error --dump-header headers.txt \
  --cookie-jar cookiejar.txt \
  https://shop.example.com/orders/demo/create-session

# Gửi cookie đã lưu ở request kế tiếp.
curl --silent --show-error --cookie cookiejar.txt \
  https://shop.example.com/orders/demo/check-session
```

File `cookiejar.txt` và `headers.txt` có thể chứa session ID; hãy giữ chúng trong môi trường thử nghiệm, hạn chế quyền đọc và xóa sau khi dùng. Không đưa file đó vào repository hoặc đính kèm vào ticket không được bảo vệ. Nếu kiểm thử trong browser, có thể dùng tab Network và Application/Storage để xem thuộc tính cookie; tránh chụp ảnh lộ giá trị ID.

## 24. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có `JSESSIONID` trong response | Chưa tạo session, framework stateless hoặc response chưa tới điểm tạo | Kiểm tra `getSession()` và filter/security framework |
| Browser nhận `Set-Cookie` nhưng không gửi lại | Path/Domain không khớp, `Secure` trên HTTP, SameSite hoặc cookie bị chặn | Xem cookie warning trong DevTools và URL phía browser |
| Session mới ở mỗi request | ID không được gửi, ID không hợp lệ, Context/path đổi hoặc load balancer đổi node | So sánh cookie scope, `isRequestedSessionIdValid()` và node route |
| Login thành công nhưng POST callback mất session | SameSite quá chặt hoặc cookie policy ảnh hưởng cross-site flow | Kiểm thử SSO/callback và chính sách SameSite/CSRF |
| Login trên `/orders` làm `/inventory` mất phiên | Cookie cùng tên với Path rộng hoặc bị proxy rewrite | Kiểm tra nhiều cookie JSESSIONID, path và sessionCookiePath |
| Logout rồi vẫn có thể sử dụng ID cũ | Chỉ xóa cookie client mà chưa invalidate session server | Kiểm tra logout handler và Session Manager |
| HTTP 403 sau login | Có thể do CSRF, role, security constraint; không nhất thiết session mất | Kiểm tra log security, CSRF và authorization |
| Request sang node B không còn giỏ hàng | Session không replicate/persist, sticky routing không hoạt động | Xem topology LB, jvmRoute và Manager per node |
| URL có `;jsessionid=` | URL rewriting đang bật hoặc code gọi encodeURL trong client không có cookie | Kiểm tra session tracking mode và đường liên kết |
| Cookie `Secure` không xuất hiện sau proxy TLS | Tomcat chưa nhận đúng scheme hoặc cấu hình cookie chưa được bật | Kiểm tra proxy/RemoteIpValve, cấu hình cookie và Set-Cookie thực tế |
| Session hết hạn trước mong muốn | `session-timeout` nhầm phút/giây hoặc inactivity timeout ngắn | Kiểm tra web.xml, Manager, setMaxInactiveInterval và thời gian truy cập |

Nên xây dựng timeline gồm thời điểm tạo ID, thời điểm login/rotation, request nào không gửi cookie, node nhận request, và thời điểm session hết hạn. Timeline thường giúp phân biệt lỗi browser cookie với lỗi Session Manager hoặc cấu hình cluster.

## 25. Lab: chứng minh cookie giữ định danh, không giữ dữ liệu session

Một bài thực hành trong môi trường staging:

1. Tạo WAR `/sessions-lab` có servlet `/counter` gọi `getSession(true)` và lưu `Integer counter` vào session attribute.
2. Gọi `/counter` lần đầu bằng `curl --cookie-jar`; kiểm tra header `Set-Cookie` và số đếm bằng `1`.
3. Gọi lần thứ hai bằng `--cookie`; số đếm tăng nếu server nhận lại ID hợp lệ.
4. Gọi cùng endpoint **không gửi cookie**; một session mới được tạo và bộ đếm bắt đầu lại.
5. Gọi `invalidate()` ở endpoint dành riêng cho lab; thử sử dụng cookie cũ và kiểm tra `isRequestedSessionIdValid()` trả `false`.
6. Thêm thao tác `changeSessionId()` sau bước login giả lập; xác nhận client nhận ID mới và ID cũ không còn ánh xạ tới cùng phiên đã được nâng quyền.
7. Cấu hình ngưỡng timeout rất ngắn ở staging; quan sát thời điểm server hủy phiên trong khi browser có thể vẫn giữ cookie.
8. Nếu có hai instance, tắt sticky routing và không replicate session để quan sát việc mất trạng thái khi request chuyển node; sau đó bật cơ chế được thiết kế và kiểm tra lại.

Đừng xuất ID thật ra endpoint công khai. Có thể trả trạng thái boolean hoặc short-lived test marker, đồng thời giới hạn URL lab trong mạng thử nghiệm. Không dùng dữ liệu người dùng thật khi thử session fixation, session timeout hoặc điều chỉnh bảo mật cookie.

## 26. Checklist production cho `JSESSIONID`

- Phân biệt `HttpSession` phía server với cookie ID phía browser; không coi ID là payload chứa user/role.
- Chỉ tạo session khi cần, nhất là với API stateless, health check hoặc request anonymous.
- Dùng HTTPS và đặt `Secure`, `HttpOnly` nhất quán với cách triển khai thực tế.
- Chọn `SameSite` theo luồng browser, SSO và yêu cầu CSRF; không dựa riêng vào SameSite để chống CSRF.
- Giới hạn `Path`/`Domain`, tránh vô tình dùng chung `JSESSIONID` giữa nhiều Context.
- Xoay session ID sau xác thực thành công/nâng quyền hoặc dựa vào security framework đã bảo đảm hành vi này.
- Invalidate phía server khi logout và xử lý cookie phía browser đúng scope.
- Ưu tiên cookie-only tracking; tránh URL chứa `;jsessionid` làm lộ token.
- Đồng bộ session timeout server, cookie lifetime và chính sách authentication timeout.
- Thiết kế sticky/replication/external store cho deployment nhiều node; không giả định cùng cookie là đủ.
- Cấu hình proxy tin cậy và kiểm tra `Set-Cookie` qua đường đi TLS thực tế.
- Không log session ID nguyên vẹn; bảo vệ file curl, log, trace và dữ liệu support.
- Kiểm thử login, logout, timeout, refresh, SSO callback, rolling deployment và failover.
- Có metric số session, session creation/expiration và tỷ lệ invalid ID nhưng không dùng session ID làm metric label.

## 27. Câu hỏi tự kiểm tra

1. Tại sao ứng dụng Java web cần `HttpSession` trong khi HTTP là stateless?
2. `JSESSIONID` có chứa object session hoặc password của người dùng không?
3. Khi nào Tomcat gửi `Set-Cookie`, và browser gửi lại phần nào của cookie?
4. Vì sao `getRequestedSessionId() != null` chưa chứng minh có session hợp lệ?
5. Phân biệt `getSession(false)` với `getSession(true)`.
6. `changeSessionId()` giúp giảm rủi ro session fixation như thế nào?
7. Vì sao xóa cookie ở browser không đủ để logout an toàn?
8. `Secure`, `HttpOnly` và `SameSite` bảo vệ những rủi ro khác nhau nào?
9. Lệnh `session-timeout` trong `web.xml` dùng đơn vị gì, còn `setMaxInactiveInterval` dùng đơn vị gì?
10. Vì sao `/orders` và `/inventory` không tự chia sẻ session dù cùng chạy trên một Tomcat?
11. Một ứng dụng ở sau reverse proxy HTTPS nhưng browser không gửi lại cookie. Cần kiểm tra những tầng nào?
12. Sticky session giải quyết điều gì và tại sao nó không tự bảo đảm failover khi node chết?
13. Tại sao URL rewriting với `;jsessionid=` rủi ro hơn cookie-only tracking?

## 28. Kết luận

`JSESSIONID` là định danh do client gửi để Tomcat tìm **`HttpSession` thuộc một web application Context**; nó không phải toàn bộ session và không tự chứng minh danh tính người dùng. Nhận diện phiên an toàn cần phối hợp Servlet API, cookie scope, `Secure`/`HttpOnly`/`SameSite`, cơ chế xoay ID sau login, invalidate khi logout, timeout phía server và chính sách chống CSRF/XSS. Trong môi trường có reverse proxy hoặc nhiều Tomcat instance, cần kiểm tra URL phía browser, TLS termination, route, Session Manager và khả năng chia sẻ trạng thái. Hiểu đúng các ranh giới này giúp tránh mất đăng nhập ngẫu nhiên, lỗi session fixation và gián đoạn người dùng khi triển khai ứng dụng trong production.
