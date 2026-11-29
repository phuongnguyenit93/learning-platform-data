# URL rewriting và rủi ro lộ mã phiên

Khi người dùng truy cập một ứng dụng web Java trên Apache Tomcat, HTTP không tự ghi nhớ người dùng giữa các request. Tomcat dùng `HttpSession` kết hợp với một **session identifier** để liên kết các request vào cùng phiên. Cách phổ biến là gửi mã phiên trong cookie `JSESSIONID`. Tuy nhiên, Jakarta Servlet còn hỗ trợ **URL rewriting**: nếu phương thức theo dõi phiên qua URL được bật, ứng dụng có thể gắn mã phiên trực tiếp vào đường dẫn liên kết hoặc URL chuyển hướng.

URL có mã phiên có thể hoạt động như một **bearer credential**: bất kỳ ai lấy được mã phiên còn hợp lệ và được container chấp nhận đều có thể gửi request mang mã đó để sử dụng cùng session. Nguy cơ đặc biệt lớn khi URL xuất hiện trong log, lịch sử trình duyệt, bookmark, công cụ analytics, proxy, ảnh chụp màn hình hoặc header `Referer`. HTTPS bảo vệ đường truyền nhưng không xóa các bản sao URL trong những hệ thống ấy.

Bài học thuộc chương **Phiên làm việc** của module vận hành Apache Tomcat. Mục tiêu là hiểu chính xác URL rewriting trong Servlet, điều kiện dẫn đến `;jsessionid=...`, cách loại bỏ cơ chế này khi dùng cookie được, và cách kiểm tra toàn bộ chuỗi Tomcat–reverse proxy–ứng dụng trước khi đưa vào production.

## 1. URL rewriting trong quản lý phiên là gì?

“URL rewriting” có nhiều nghĩa trong hạ tầng web. Nginx có thể rewrite một đường dẫn vào backend; router có thể đổi route; ứng dụng có thể tạo URL thân thiện. **URL rewriting để theo dõi phiên** là cơ chế riêng của Servlet, trong đó mã phiên được thêm vào **path parameter** của URL.

Ví dụ minh họa, không phải mã phiên thật:

~~~text
Không có mã phiên:
https://shop.example.test/orders/cart

Có URL session tracking:
https://shop.example.test/orders/cart;jsessionid=REDACTED_SESSION_ID

Có query parameter bình thường:
https://shop.example.test/orders/cart;jsessionid=REDACTED_SESSION_ID?view=compact
~~~

Các điểm cần phân biệt:

- `;jsessionid=...` là **tham số trên path**, đứng trước phần query `?view=compact`.
- `?jsessionid=...` là query parameter; **không phải dạng URL session tracking chuẩn** được Jakarta Servlet quy định.
- `#fragment` ở cuối URL do trình duyệt xử lý; nó không phải nơi Servlet đặt mã phiên.
- `JSESSIONID` là tên cookie chuẩn thường gặp; khi ghi vào URL, tên path parameter tiêu chuẩn là `jsessionid`.
- Nếu ứng dụng tùy biến tên session cookie, quy tắc định danh tham số URI có thể thay đổi theo Servlet specification và cấu hình container.

Một URL chứa `;jsessionid=...` có thể trở thành một cách để bên khác mạo danh phiên nếu ID còn hợp lệ. Vì vậy không nên xem URL đó như một liên kết thông thường có thể công khai.

### 1.1. Cookie và URL truyền mã phiên khác nhau ra sao?

| Tiêu chí | Cookie tracking | URL rewriting tracking |
|---|---|---|
| Kênh truyền | Header `Cookie` của HTTP request | Path của URL |
| Minh họa | `Cookie: JSESSIONID=...` | `/cart;jsessionid=...` |
| Có xuất hiện trên thanh địa chỉ? | Thông thường không | Có, nếu người dùng đi theo URL đã rewrite |
| Có thể lọt vào bookmark/copy link? | Không qua URL thông thường | Có |
| Có thể lọt vào access log ghi URI? | Cookie không nằm trong URI; log vẫn có thể ghi header nếu cấu hình | Có |
| Có `HttpOnly`/`SameSite`/`Secure`? | Có thể cấu hình thuộc tính cookie | Không có các thuộc tính cookie tương đương cho path token |
| Khi client không chấp nhận cookie | Không duy trì được session bằng cookie | Có thể dùng URL nếu container/application cho phép |
| Đề xuất cho phiên đăng nhập web | Ưu tiên COOKIE | Tránh dùng khi cookie phù hợp |

Cookie cũng có rủi ro riêng nếu bị lộ, bị đánh cắp qua XSS/thiết bị người dùng, truyền qua HTTP hoặc cấu hình sai. Ưu điểm của cookie tracking là ID được tách khỏi đường dẫn có xu hướng lan truyền rộng.

## 2. URL rewriting hoạt động như thế nào trong Servlet?

Container và ứng dụng phối hợp để đưa ID vào URL khi cần. Container quản lý ID, nhưng **ứng dụng phải tạo liên kết/redirect qua API thích hợp** nếu muốn cơ chế URL tracking hoạt động.

~~~mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant T as Tomcat / Servlet
    participant A as Application
    B->>T: GET /shop/cart (chưa có session cookie)
    T->>A: Dispatch request
    A->>T: request.getSession()
    T-->>A: HttpSession với ID mới
    A->>T: response.encodeURL("/shop/checkout")
    T-->>A: URL có thể mang ;jsessionid=...
    T-->>B: HTML link và/hoặc Set-Cookie
    B->>T: GET URL đã rewrite hoặc request có Cookie
    T-->>A: Tìm session bằng cơ chế tracking còn bật
~~~

Đây là luồng khái niệm: Tomcat chỉ chèn ID nếu xác định URL encoding là cần thiết và session URL tracking được phép. Việc chỉ có `HttpSession` không bắt buộc mọi URL đều bị rewrite.

### 2.1. HttpServletResponse.encodeURL

API:

~~~java
String encoded = response.encodeURL(url);
~~~

`encodeURL(String)` có thể trả về URL kèm mã phiên hoặc giữ nguyên URL nếu không cần/không được URL tracking. Servlet specification giao cho container quyết định có rewrite hay không, dựa trên tracking mode và thông tin request.

Ví dụ dành cho **lab có bật URL tracking**:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/demo-link")
public class DemoLinkServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {

        request.getSession(true); // Chỉ minh họa tạo session trong lab.

        String target = request.getContextPath() + "/next";
        String encoded = response.encodeURL(target);

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(encoded);
    }
}
~~~

Nếu tracking mode chỉ có `COOKIE`, `encodeURL` sẽ không chèn ID để theo dõi session bằng URL. Trường hợp khác, tùy cách Tomcat đánh giá cookie từ client, bạn có thể thấy `;jsessionid=...` trong kết quả.

**Đừng triển khai endpoint minh họa này trong production**: nó cố ý hiển thị kết quả encoding để học cơ chế, và có thể làm lộ ID thật nếu URL tracking đang bật.

### 2.2. HttpServletResponse.encodeRedirectURL

Redirect có API riêng:

~~~java
String redirectUrl = request.getContextPath() + "/checkout";
response.sendRedirect(response.encodeRedirectURL(redirectUrl));
~~~

`encodeRedirectURL(String)` dành cho URL dùng với `sendRedirect`. Quy tắc quyết định có rewrite có thể khác `encodeURL` vì điều kiện của redirect khác liên kết HTML.

Không dùng `encodeURL` thay cho `encodeRedirectURL` chỉ vì hai phương thức thường cho kết quả giống nhau trong một thử nghiệm. Khi chỉ cho phép cookie, cả hai không cần đưa session ID vào đường dẫn.

### 2.3. Ứng dụng có thể vô tình ghi URL đã encode ra nhiều nơi

URL sinh bởi `encodeURL` có thể được đưa vào:

- Thuộc tính `href` của liên kết.
- `action` của form.
- URL tải tài nguyên trong HTML.
- Nội dung JSON nếu backend tự xuất link.
- Header `Location` trong redirect.
- Email, thông báo hoặc đường dẫn dùng lại sau này.

**Không dùng `encodeURL` cho URL bên thứ ba hoặc tự nối `;jsessionid=...` vào URL.** Trên môi trường có chủ đích COOKIE-only, hãy kiểm tra framework/template có còn tự rewrite link hoặc nối session ID không.

## 3. Khi nào Tomcat dùng URL session tracking?

Có ba khái niệm riêng:

1. Session có tồn tại hay không.
2. Những tracking mode nào được bật cho Context.
3. Client có gửi cookie phiên hợp lệ hoặc container có thể xác định sử dụng cookie hay không.

Không phải mọi request không có cookie đều có URL rewritten. Ngược lại, **request đầu tiên** của trình duyệt vẫn có thể nhận link rewritten nếu ứng dụng gọi `encodeURL` trong cấu hình cho phép URL tracking, vì container chưa có bằng chứng client sẽ trả cookie ở request kế tiếp.

Một ứng dụng cũ có thể gọi `encodeURL` ở mọi liên kết để tương thích client không hỗ trợ cookie. Đó là lựa chọn hợp lý trong lịch sử nhưng tạo bề mặt rò rỉ hiện nay.

### 3.1. Các SessionTrackingMode

Jakarta Servlet định nghĩa:

| Tracking mode | Ý nghĩa | Nhận xét |
|---|---|---|
| `COOKIE` | Theo dõi session bằng cookie HTTP | Lựa chọn chính cho web application hiện đại |
| `URL` | Theo dõi session bằng path parameter | Mang nguy cơ lộ mã phiên |
| `SSL` | Theo dõi bằng SSL session | Cơ chế ít phổ biến, phụ thuộc hỗ trợ của container/connector |

Việc một mode được Servlet API định nghĩa không có nghĩa mọi cách kết hợp mode đều có ý nghĩa hoặc được hỗ trợ trong runtime đang dùng. Hãy cấu hình theo đặc tả và xác minh trên bản Tomcat thực tế.

### 3.2. Cấu hình cho phép COOKIE-only bằng web.xml

Đây là cách ưu tiên để loại bỏ URL-based session tracking:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <session-config>
        <session-timeout>20</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

</web-app>
~~~

Ví dụ dành cho Tomcat 10.1 / Jakarta Servlet 6.0, trên ứng dụng được truy cập qua HTTPS. Khi chỉ bật `COOKIE`, trình duyệt không chấp nhận cookie sẽ không giữ được session bằng cách gắn ID vào URL. Đây là hành vi phù hợp với chính sách bảo vệ session; ứng dụng nên thông báo yêu cầu bật cookie thay vì hạ mức an toàn âm thầm.

`<session-timeout>20</session-timeout>` là thời gian không hoạt động của session tính bằng phút trong ví dụ. Nó không đồng nghĩa tất cả session tự mất hiệu lực đúng sau 20 phút kể từ lúc đăng nhập: timeout tính dựa trên truy cập và chính sách ứng dụng.

### 3.3. Cấu hình bằng ServletContext trong startup

Ứng dụng cũng có thể chọn mode bằng API trong giai đoạn khởi tạo Context thích hợp:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.SessionTrackingMode;
import jakarta.servlet.annotation.WebListener;

import java.util.EnumSet;

@WebListener
public class SessionTrackingListener implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext().setSessionTrackingModes(
            EnumSet.of(SessionTrackingMode.COOKIE)
        );
    }
}
~~~

`setSessionTrackingModes` phải được gọi trong giai đoạn được Servlet specification cho phép và bởi listener có quyền cấu hình tương ứng. Thao tác quá muộn có thể ném `IllegalStateException`; một số trường hợp listener không được đăng ký phù hợp có thể gây `UnsupportedOperationException`. Chọn **một nguồn cấu hình có thẩm quyền**, ưu tiên descriptor nếu tổ chức quản lý tập trung chính sách này.

### 3.4. Cảnh báo về cấu hình Tomcat cũ

Trong Tomcat hiện đại:

- Thuộc tính Context `cookies="false"` **tắt cookie**, khiến ứng dụng phải dựa vào URL rewriting nếu muốn duy trì session. Không dùng thuộc tính này để ngăn lộ session ID.
- Thuộc tính Context `disableURLRewriting` từ các phiên bản Tomcat rất cũ đã bị **loại bỏ từ Tomcat 7**. Dùng `session-config/tracking-mode` trong `web.xml` hoặc cấu hình `CATALINA_BASE/conf/web.xml` được tổ chức kiểm soát.
- Không suy luận rằng chỉ cần tránh gọi `encodeURL` ở một servlet là đã khóa toàn bộ URL tracking: framework, JSP tag hoặc route khác có thể còn sử dụng.
- Hãy kiểm tra cấu hình hiệu lực sau deploy vì Context descriptor, global `web.xml` và deployment metadata có thể khác giữa máy chủ.

## 4. Mã phiên rò rỉ theo những con đường nào?

Theo Jakarta Servlet specification, URL session tracking làm ID xuất hiện tại những nơi vốn dành cho URL, như log, bookmark, header `Referer`, cached HTML và thanh địa chỉ.

| Kênh | Tình huống cụ thể | Hậu quả |
|---|---|---|
| Thanh địa chỉ | Người dùng vào `/profile;jsessionid=...` | Người đứng gần màn hình, ảnh chụp hoặc screen share có thể thấy |
| Lịch sử trình duyệt | Browser lưu URL đầy đủ | ID còn lại trong history, sync hoặc backup |
| Bookmark | Người dùng lưu đường dẫn hiện tại | Link mang session ID có thể được gửi cho người khác |
| Access log | Proxy/Tomcat ghi request URI hoặc request line | Nhân sự/ứng dụng đọc log có thể thấy ID |
| APM/tracing | Span attribute `http.url` hoặc target thô | ID lan sang hệ thống observability |
| Analytics | Script gửi URL hiện tại | ID có thể tới nhà cung cấp bên ngoài |
| `Referer` | Trang chuyển hoặc tải tài nguyên khác origin | URL hiện tại có thể được chia sẻ tùy Referrer-Policy |
| Redirect `Location` | Backend trả đường dẫn đã encode | ID xuất hiện trong response header, proxy log và URL đích |
| Cache HTML | Link chứa `;jsessionid` nằm trong trang được cache | Người dùng khác có thể nhận URL từ phiên trước |
| Clipboard/chat/email | Copy link trực tiếp | ID bị truyền cho người nhận hoặc bot quét link |

Độ nguy hiểm phụ thuộc ID có còn hợp lệ không, ứng dụng có chấp nhận session từ URL không, chính sách login/role và thời gian session còn sống. Không nên “đánh giá nhẹ” chỉ vì token có entropy cao: entropy chống đoán ID, không ngăn **rò ID đã tạo**.

### 4.1. Một đường rò qua Referer

~~~mermaid
sequenceDiagram
    participant U as Browser người dùng
    participant T as Tomcat: shop.example.test
    participant X as Website/Service khác

    U->>T: GET /account;jsessionid=REDACTED
    T-->>U: Trang có link/tài nguyên đi ra ngoài
    U->>X: Request đến origin khác
    Note over U,X: Tùy Referrer-Policy và browser, Referer có thể chứa URL nguồn
    X-->>U: Response
~~~

Không phải mọi trình duyệt đều gửi full URL cross-origin; giá trị phụ thuộc chính sách referrer hiện hành. Một cấu hình giảm thiểu như `Referrer-Policy: no-referrer` giúp giảm đường rò qua header này, nhưng **không xử lý lịch sử, bookmark, log hoặc ID trong HTML**.

### 4.2. HTTPS không giải quyết việc ID nằm trong URL

HTTPS mã hóa kết nối giữa các điểm kết thúc TLS. Sau khi proxy, gateway hoặc ứng dụng giải mã request, URL có thể vẫn được ghi vào log hoặc gửi sang công cụ theo dõi.

Cookie có cờ `Secure` cũng không làm URL session ID được an toàn; thuộc tính này chỉ điều khiển cách browser gửi **cookie**.

## 5. Session hijacking và session fixation: giống và khác gì?

### 5.1. Session hijacking bằng mã bị lộ

Kịch bản đơn giản:

1. Người dùng đăng nhập và có một session hợp lệ.
2. Ứng dụng phát ra URL mang `;jsessionid=REDACTED`.
3. URL bị lưu vào một nơi người khác có quyền đọc.
4. Bên đó thử dùng URL khi session còn hiệu lực.
5. Nếu Tomcat còn chấp nhận URL tracking và không có cơ chế bảo vệ bổ sung, request có thể được gắn vào session của người dùng.

Mã phiên là credential nhạy cảm. Không phải mật khẩu nhưng có thể cho phép sử dụng trạng thái xác thực hiện có. Một token đã lộ phải được xử lý theo cùng tinh thần với việc mất credential phiên.

### 5.2. Session fixation

Session fixation xảy ra khi bên tấn công khiến nạn nhân sử dụng **mã phiên mà bên tấn công biết**, sau đó phiên đó được nâng quyền khi nạn nhân đăng nhập mà ID không được đổi.

URL rewriting làm việc gửi một ID cố định trong link dễ hình dung hơn. Tuy nhiên, khả năng fixation thực tế còn phụ thuộc container có chấp nhận ID đã được tạo sẵn và ứng dụng có rotate session ID lúc login hay không.

**Biện pháp quan trọng:** đổi mã phiên khi xác thực thành công hoặc khi quyền truy cập tăng, chẳng hạn bằng `HttpServletRequest.changeSessionId()`.

### 5.3. Phân biệt với CSRF và XSS

- **Hijacking:** bên khác có được ID để sử dụng session.
- **Fixation:** bên khác biết/chủ động gắn ID trước bước nâng quyền.
- **CSRF:** trình duyệt của nạn nhân tự gửi request có cookie xác thực đến server theo hành động được bên tấn công kích hoạt.
- **XSS:** mã script không đáng tin được thực thi trên origin của ứng dụng; nó có thể thao tác thay mặt người dùng, và tùy mức phòng vệ có thể gây lộ dữ liệu.

`SameSite` cookie và anti-CSRF token hỗ trợ giảm CSRF, nhưng không thay thế việc bỏ ID khỏi URL. `HttpOnly` chống script đọc cookie trực tiếp, nhưng không bảo vệ ID nếu chính trang đưa ID vào link hoặc DOM.

### 5.4. Không dùng IP/User-Agent làm biện pháp bảo vệ chính

Ràng buộc session tuyệt đối vào IP dễ làm người dùng di động, NAT hoặc proxy bị logout; IP cũng không chứng minh danh tính. User-Agent có thể giống nhau hoặc bị giả. Các tín hiệu này có thể hỗ trợ đánh giá rủi ro, nhưng không thể thay thế secret của session, cookie protection và session rotation.

## 6. Phòng ngừa chính: chỉ dùng COOKIE tracking

Cách hiệu quả nhất để tránh rò qua `;jsessionid=...` là **không cho mã phiên xuất hiện trong URL ngay từ đầu**.

Khuyến nghị thực tế:

1. Cấu hình `<tracking-mode>COOKIE</tracking-mode>` tại web application.
2. Bật HTTPS cho toàn luồng đăng nhập và request có session.
3. Đặt `HttpOnly` và `Secure` cho cookie phiên.
4. Chọn `SameSite` theo luồng authentication/cross-site thực tế.
5. Đổi session ID sau login và khi tăng đặc quyền.
6. Dùng timeout phù hợp, logout thực sự invalidate session.
7. Kiểm tra mọi link, form action và redirect không chứa session ID.
8. Giảm khả năng log ghi credential, không gửi URL nhạy cảm tới analytics.

### 6.1. Có nên vô hiệu URL rewriting trên toàn server?

Nếu các ứng dụng đều chấp nhận chính sách COOKIE-only, có thể chuẩn hóa qua `$CATALINA_BASE/conf/web.xml` hoặc deployment policy tương ứng của Tomcat, sau đó xác minh Context nhận chính sách nào.

Cần lưu ý:

- Không sửa mù quáng global config nếu có ứng dụng legacy thật sự cần URL tracking.
- Cấu hình của từng ứng dụng và chính sách của container cần được kiểm tra kết hợp.
- Khi chuyển sang COOKIE-only, người dùng đã chặn cookie sẽ không còn duy trì session như trước.
- Nếu thay đổi global Tomcat config, phải kiểm tra tác động tới tất cả Context trên instance.

Phương án quản trị tốt là đặt chính sách trong artifact và kiểm tra tự động, đồng thời có quy định ở cấp hạ tầng để phát hiện ứng dụng sai cấu hình.

### 6.2. Nếu ứng dụng không cần session

Không gọi `getSession(true)` một cách mặc định cho mọi endpoint. Với endpoint stateless, dùng `getSession(false)` nếu chỉ cần kiểm tra session đã tồn tại:

~~~java
HttpSession session = request.getSession(false);

if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}
~~~

Tránh tạo session cho tài nguyên không cần phiên: nó làm tăng state và có thể tạo ra token trên những response không cần thiết.

## 7. Củng cố session cookie khi dùng COOKIE-only

Cookie tracking cần được bảo vệ đúng cách. Các thuộc tính điển hình:

| Thuộc tính | Tác dụng | Lưu ý |
|---|---|---|
| `Secure` | Browser chỉ gửi cookie qua HTTPS | Cần TLS và cấu hình proxy/Tomcat phản ánh đúng request scheme |
| `HttpOnly` | JavaScript không đọc được cookie qua API thông thường | Không ngăn XSS thực hiện request thay người dùng |
| `SameSite=Lax` | Hạn chế phần lớn request cross-site không phù hợp | Vẫn cho một số top-level navigation an toàn; không thay CSRF protection |
| `SameSite=Strict` | Hạn chế cross-site chặt hơn | Có thể ảnh hưởng đăng nhập/điều hướng từ trang khác |
| `SameSite=None` | Cho phép cross-site cookie | Browser hiện đại yêu cầu `Secure`; chỉ dùng khi luồng nghiệp vụ cần |
| `Path` | Giới hạn đường dẫn gửi cookie | Dùng theo Context, tránh chia sẻ rộng ngoài ý muốn |
| `Domain` | Điều khiển phạm vi host | Ưu tiên host-only nếu không cần chia sẻ subdomain |

### 7.1. Tomcat CookieProcessor và SameSite

Trong Tomcat 10.1, có thể cấu hình `Rfc6265CookieProcessor` dưới Context:

~~~xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Đây là **một fragment** của Context descriptor, không phải file cấu hình đầy đủ để ghi đè. `sameSiteCookies` hỗ trợ các giá trị như `unset`, `none`, `lax` và `strict`; cần chọn theo hợp đồng SSO, embedded app hoặc luồng cross-origin.

Không dùng `SameSite=None` chỉ để tránh việc người dùng phải login lại nếu không có luồng cross-site cần thiết.

### 7.2. Cấu hình TLS sau reverse proxy

Nếu TLS kết thúc ở ingress rồi gửi HTTP nội bộ đến Tomcat, ứng dụng có thể nhìn thấy scheme khác với HTTPS của client. Kiểm tra Connector/proxy configuration, `RemoteIpValve` nếu sử dụng, forwarded headers và biên giới tin cậy.

Không tin `X-Forwarded-Proto` do client Internet tự gửi. Chỉ nhận forwarded metadata từ reverse proxy được tin cậy. Xác minh thực tế response `Set-Cookie` chứa `Secure` và không xuất hiện qua endpoint HTTP công khai.

### 7.3. Không hardcode JSESSIONID theo cách làm hỏng môi trường

Cookie mặc định thường tên `JSESSIONID`, nhưng application/Context có thể cấu hình tên khác. Các filter, log redactor hoặc công cụ giám sát nên dựa vào cấu hình hiệu lực nếu cần nhận biết ID, thay vì mặc định mọi môi trường dùng một tên.

## 8. Rotation, timeout và logout

Đổi kênh truyền ID chưa đủ. Cần bảo vệ vòng đời session.

### 8.1. Đổi session ID sau đăng nhập

Ví dụ:

~~~java
HttpSession session = request.getSession(true);

// Sau khi xác thực thông tin người dùng thành công:
request.changeSessionId();
session.setAttribute("authenticatedUser", authenticatedUser);
~~~

`changeSessionId()` đổi định danh của session hiện tại mà không nhất thiết xóa toàn bộ attribute. Việc này giảm rủi ro fixation khi ID trước đăng nhập đã bị biết.

Trong ứng dụng có framework security, ưu tiên dùng cơ chế session-fixation protection sẵn có của framework. Không trộn hai chiến lược rotation gây mất state hoặc tạo session ngoài ý muốn.

### 8.2. Hủy session khi logout

~~~java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}

response.sendRedirect(request.getContextPath() + "/login");
~~~

`invalidate()` làm session phía server không còn hợp lệ. Việc xóa cookie của trình duyệt là một phần UI cleanup hữu ích nhưng **không thay thế** server-side invalidation.

### 8.3. Timeout có nhiều lớp

- `HttpSession.setMaxInactiveInterval` hoặc `<session-timeout>`: timeout vì không hoạt động.
- Absolute session lifetime: ứng dụng/security framework tự áp dụng khi yêu cầu.
- Authentication recheck: thao tác nhạy cảm có thể yêu cầu xác thực lại.
- Token rotation/revocation: làm ID đã lộ hết giá trị khi session bị thu hồi.

Không dựa chỉ vào timeout dài hoặc đóng tab để kết thúc session. URL đã bị rò có thể tiếp tục hoạt động đến khi ID bị vô hiệu theo chính sách runtime.

## 9. Link, form, redirect và các tài nguyên bên ngoài

### 9.1. Tự tạo URL chứa session ID là sai

Không làm:

~~~java
// MẪU SAI: chỉ minh họa anti-pattern.
String unsafe = "/orders/checkout;jsessionid=" + session.getId();
response.sendRedirect(unsafe);
~~~

Nó phát tán mã phiên và bỏ qua logic quyết định của container. Không đưa `session.getId()` vào URL, HTML, JavaScript, email, analytics hay log.

### 9.2. Tránh đưa token vào link được chia sẻ

Link chia sẻ, link tải hóa đơn, link xác nhận email và link đến tài nguyên public phải có cơ chế định danh/phân quyền riêng. Không dựa vào `JSESSIONID` trong URL để “giữ đăng nhập” khi người dùng chia sẻ đường dẫn.

Nếu nghiệp vụ buộc phải có link một lần, dùng token riêng có mục đích rõ ràng, thời hạn ngắn, ràng buộc hành động, thu hồi sau sử dụng và lưu/so khớp an toàn. Token chia sẻ **không được là session ID dùng cho cả phiên đăng nhập**.

### 9.3. Redirect và external origin

Nếu ứng dụng redirect ra domain khác, tuyệt đối không đưa session ID của ứng dụng vào URL. Ngoài rủi ro leak, còn cần kiểm soát open redirect.

Đối với URL quay về sau login, chỉ chấp nhận relative path đã được validate hoặc allowlist origin được duyệt. Không lấy URL đầy đủ do client cung cấp rồi đưa trực tiếp vào `sendRedirect`.

### 9.4. Cache và Referrer-Policy

Các response chứa thông tin riêng nên có cache policy phù hợp, ví dụ:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

`Cache-Control: no-store` hạn chế cache lưu response theo chính sách HTTP; `Referrer-Policy: no-referrer` tránh gửi referrer URL của trang nguồn. Hai header này là **giảm thiểu bổ sung**, không phải lý do để tiếp tục phát hành mã phiên trong URL.

## 10. Reverse proxy, load balancer và semicolon path parameter

Trong production, Tomcat thường đứng sau Nginx, Apache HTTP Server, ingress controller hoặc service mesh. Một URL có `;jsessionid=...` có thể trải qua nhiều tầng.

~~~mermaid
flowchart LR
    A["Browser"] --> B["CDN/WAF"]
    B --> C["Reverse Proxy"]
    C --> D["Tomcat Connector"]
    D --> E["Servlet / HttpSession"]
    B -. "Access / security logs" .-> F["Log pipeline"]
    C -. "Request URI / trace" .-> F
    D -. "Access log / application trace" .-> F
    F --> G["Observability storage"]
~~~

### 10.1. Proxy có thể giữ hoặc biến đổi dấu chấm phẩy

`;jsessionid` là path parameter. Một số proxy, router và middleware có hành vi khác nhau đối với dấu chấm phẩy, URL normalization hoặc encoded path. Nếu legacy URL tracking còn được bật, cần thử qua **toàn bộ đường đi**, không chỉ truy cập trực tiếp Tomcat.

Tuy nhiên, tránh việc “sửa proxy để truyền session ID trong URL tốt hơn” nếu nghiệp vụ có thể dùng cookie. Hướng an toàn hơn là COOKIE-only và loại bỏ token khỏi mọi link.

### 10.2. Session affinity khác URL rewriting

Load balancer có thể dùng sticky session để chuyển client đến cùng backend Tomcat. Điều đó **không bắt buộc** phải dùng `;jsessionid` trong URL.

Sticky session, session replication và session persistence liên quan cách session state được tìm thấy giữa các node. URL rewriting liên quan **kênh truyền mã phiên từ client**. Hai vấn đề cần được cấu hình và kiểm thử riêng.

Một số Tomcat cluster gắn route suffix vào session ID khi dùng `jvmRoute`. Suffix không làm ID bớt nhạy cảm, và không nên phân tích nó trong log như thể phần còn lại của ID có thể được hiển thị công khai.

### 10.3. Access log và APM

Các format log ghi request line hoặc request URI có nguy cơ chứa `;jsessionid`. Ví dụ những trường mang URL/path có thể xuất hiện trong access log, CDN, WAF, tracing hoặc dashboard.

**Không coi việc chuyển từ log request line sang log path đơn thuần là đủ**: path vẫn có thể chứa `;jsessionid`. Cần bảo đảm pipeline có cơ chế redaction trước khi lưu/truyền log và không tạo bản sao thô ở tầng khác.

Tránh đưa `getRequestedSessionId()` hoặc `session.getId()` vào metric label hoặc trace attribute. Những giá trị động còn gây vấn đề cardinality.

## 11. Phát hiện request dùng URL session ID

Servlet API có phương thức giúp xác định nguồn session ID:

~~~java
boolean fromCookie = request.isRequestedSessionIdFromCookie();
boolean fromUrl = request.isRequestedSessionIdFromURL();
String requestedId = request.getRequestedSessionId();
boolean valid = request.isRequestedSessionIdValid();
~~~

Ý nghĩa:

| API | Trả lời câu hỏi |
|---|---|
| `isRequestedSessionIdFromCookie()` | Request đã cung cấp ID phiên theo cơ chế cookie? |
| `isRequestedSessionIdFromURL()` | Request đã cung cấp ID theo cơ chế URL tracking? |
| `getRequestedSessionId()` | ID được client yêu cầu là gì? |
| `isRequestedSessionIdValid()` | ID được yêu cầu có gắn với session hợp lệ không? |

Không cần đọc `getRequestedSessionId()` để làm metric hoặc chặn URL tracking; chỉ dùng boolean nguồn và trạng thái hợp lệ. Không log raw ID.

### 11.1. Một Filter chặn path có ;jsessionid

Nếu chính sách ứng dụng là COOKIE-only, có thể chặn rõ ràng URL chứa tham số session để phát hiện link cũ hoặc hoạt động bất thường:

~~~java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Locale;

@WebFilter(urlPatterns = "/*")
public final class RejectUrlSessionIdFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest httpRequest = (HttpServletRequest) request;
        HttpServletResponse httpResponse = (HttpServletResponse) response;

        String path = httpRequest.getRequestURI()
                .toLowerCase(Locale.ROOT);

        if (httpRequest.isRequestedSessionIdFromURL()
                || path.contains(";jsessionid=")) {
            httpResponse.sendError(
                HttpServletResponse.SC_BAD_REQUEST,
                "URL-based session tracking is not supported"
            );
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

Giới hạn của ví dụ:

- Bộ lọc dùng tên tham số mặc định `jsessionid` và giả định đường request còn giữ pattern này.
- Container/proxy có thể xử lý hoặc chuẩn hóa path trước khi Filter thấy request.
- Nếu ứng dụng dùng tên session parameter tùy biến, cần điều chỉnh quy tắc kiểm tra.
- Reject rule có thể ảnh hưởng ứng dụng sử dụng path parameter hợp lệ; phải kiểm thử trên staging.
- Filter là bước phòng vệ bổ sung; **cấu hình tracking-mode COOKIE mới là biện pháp chính**.

Dùng mã lỗi 400 minh họa cho yêu cầu không đúng chính sách. Một số hệ thống có thể chọn 403 tùy hợp đồng API. Không redirect tới URL mang lại chính ID cũ, vì thao tác đó chỉ chuyển nơi rò rỉ.

### 11.2. Quan sát mà không lưu ID

Có thể đếm request bị chặn với metric dạng:

~~~text
session_tracking_rejected_total{source="url",route="orders"} 18
~~~

Không thêm session ID, URL thô, email, customer ID hoặc query string làm label. Event log cần ghi loại vi phạm, route tổng quát, request correlation ID và thời gian, nhưng phải redact token trước khi lưu.

## 12. Phòng ngừa rò rỉ trong log và tracing

Ngay cả khi tắt URL rewriting, log có thể chứa URL cũ do bookmark hoặc bot gửi tới. Vì vậy cần bảo vệ tầng observability.

### 12.1. Những trường nên rà soát

- HTTP request target / raw request line.
- `request.getRequestURI()` và `request.getRequestURL()`.
- Header `Referer` và `Location`.
- HTTP tracing attributes như `url.full`, `http.target` hoặc tên trường do APM sử dụng.
- Web server access log và WAF event.
- Error report có đính kèm URL.
- Query string, request body hoặc header cookie nếu log ứng dụng ghi thô.

### 12.2. Redaction theo pattern

Pattern minh họa để che session ID dạng mặc định trong URL:

~~~text
(?i);jsessionid=[^/?#;]*

Thay bằng:
;jsessionid=[REDACTED]
~~~

Regex này chỉ là ví dụ; nếu giá trị chứa ký tự được encode, proxy đổi tên, hoặc hệ thống có session parameter tùy biến, phải mở rộng quy tắc. Tránh ghi lại ID gốc trong quá trình debug regex.

### 12.3. Phòng thủ nhiều tầng

Hướng triển khai tốt:

1. Ngăn ứng dụng sinh token trong URL.
2. Bỏ các field nhạy cảm khỏi log khi có thể.
3. Redact URL/header trước khi gửi vào central logging.
4. Giới hạn quyền truy cập log và thời gian lưu trữ.
5. Kiểm tra sample log thực tế sau deploy bằng dữ liệu thử nghiệm.
6. Nếu token thật từng bị ghi, xử lý vòng đời session và quyền truy cập log như một sự cố bảo mật.

Không xem access log đã redact là bằng chứng rằng CDN, load balancer hoặc trình duyệt cũng đã không lưu URL.

## 13. Chuyển ứng dụng cũ từ URL tracking sang COOKIE-only

Một ứng dụng legacy có thể phụ thuộc vào `response.encodeURL` vì từng hỗ trợ browser không lưu cookie, thiết bị nhúng hoặc trình duyệt cũ. Chuyển sang COOKIE-only cần kiểm tra hợp đồng client.

### 13.1. Kiểm kê trước khi đổi

Tìm trong code và template:

- `encodeURL` và `encodeRedirectURL`.
- `;jsessionid=` được nối thủ công.
- JSP tag/framework helper xây dựng link.
- Redirect sau login, logout và thanh toán.
- Client kiểm thử gửi ID qua path.
- Kiosk, thiết bị nhúng hoặc integration được cấu hình tắt cookie.

Không cần xóa mọi lời gọi `encodeURL` ngay khi đổi tracking mode: Servlet API có thể trả về URL giữ nguyên trong cấu hình COOKIE-only. Tuy nhiên, kiểm tra code chủ động nối ID và mọi nơi xuất link là bắt buộc.

### 13.2. Phương án cho client không hỗ trợ cookie

Tùy nghiệp vụ:

- Web browser: yêu cầu bật cookie cần thiết và giải thích rõ.
- API client: sử dụng cơ chế token xác thực trong header theo hợp đồng API, có scopes, expiry, revocation và bảo vệ TLS.
- Tác vụ server-to-server: dùng client credentials hoặc mTLS/OAuth phù hợp.
- Link một lần: token riêng giới hạn hành động, tránh dùng session login.
- Thiết bị cũ: đánh giá nâng cấp client hoặc proxy có quản lý state an toàn.

**Không thay `;jsessionid` bằng `?token=...` hoặc `/token/...`** nếu token vẫn cấp toàn bộ quyền như session ID. Thay tên/định dạng token trong URL không xóa rủi ro URL leakage.

### 13.3. Triển khai thay đổi an toàn

1. Bật COOKIE-only trên staging.
2. Thử luồng login, logout, redirect, form, CSRF và session timeout.
3. Kiểm thử browser bật cookie; xác nhận không có `;jsessionid`.
4. Kiểm thử browser chặn cookie; xác nhận ứng dụng không phát hành token URL.
5. Kiểm thử API client/legacy client còn hoạt động theo phương án thay thế.
6. Đảm bảo log/analytics không giữ URL session cũ.
7. Rollout có giám sát session errors và support cases.
8. Có kế hoạch rollback cấu hình ứng dụng nhưng không tự động bật lại URL tracking nếu đã phát hiện rủi ro rò credential.

## 14. Khi nghi ngờ session ID đã bị lộ

Một URL session có thể là dữ liệu nhạy cảm còn hiệu lực. Nếu xuất hiện trong ticket, log, analytics, screenshot hoặc kênh công khai, đừng chỉ che chuỗi ID trong một nơi rồi coi sự cố kết thúc.

### 14.1. Quy trình phản ứng

1. Xác định môi trường, ứng dụng, thời gian và kênh xuất hiện URL.
2. Hạn chế quyền truy cập và ngừng phát tán thêm bản sao.
3. Kiểm tra ứng dụng có chấp nhận session ID từ URL tại thời điểm đó không.
4. Vô hiệu session hoặc nhóm session liên quan theo năng lực ứng dụng/session store.
5. Xem log truy cập đã được bảo vệ để tìm dấu hiệu dùng session khác thường.
6. Xóa/redact token tại các nơi lưu giữ theo chính sách và đánh giá backup/retention.
7. Cập nhật cấu hình COOKIE-only hoặc sửa code tạo URL.
8. Xác minh bằng test regression và ghi lại sự cố.

### 14.2. Không dùng chính ID bị lộ cho việc điều tra thông thường

Tránh sao chép URL đầy đủ vào chat/ticket hoặc gửi email để nhờ người khác kiểm tra. Có thể dùng mã tham chiếu nội bộ, timestamp, route đã redact và request correlation ID để điều tra.

Nếu bắt buộc xử lý ID gốc trong quy trình forensic, lưu trong hệ thống có quyền phù hợp, giới hạn thời gian và cân nhắc rotate/invalidate nhanh chóng.

### 14.3. Hiệu lực session có thể nằm ngoài một Tomcat instance

Với session replication, Redis-backed session store, sticky session hoặc clustered Tomcat, invalidate ở một node chưa chắc đủ nếu cơ chế đồng bộ chưa đúng. Xác minh chính sách invalidation trên toàn cụm.

Khi logout hoặc revoke, cần kiểm tra cả session được lưu trong memory, session persistence nếu bật, và framework security session registry nếu đang dùng.

## 15. Kiểm thử URL tracking bằng trình duyệt và công cụ HTTP

### 15.1. Kiểm thử có cookie

Trong browser Developer Tools:

1. Mở trang login qua HTTPS.
2. Xác minh response `Set-Cookie` của `JSESSIONID` (hoặc tên tùy chỉnh).
3. Kiểm tra `Secure`, `HttpOnly`, `SameSite`, `Path`.
4. Điều hướng nhiều trang và kiểm tra URL trên thanh địa chỉ, `href`, `form action`, redirect `Location`.
5. Xác nhận không có mã phiên trong path/query/body, analytics event hoặc URL được copy.

**Đừng chụp màn hình hoặc chia sẻ giá trị cookie thật** trong báo cáo. Khi tạo test artifact, dùng session thử nghiệm và redact ID.

### 15.2. Kiểm thử khi cookie bị chặn

Dùng browser profile riêng hoặc chặn cookie cho domain thử nghiệm:

1. Truy cập ứng dụng từ trạng thái không có cookie.
2. Đăng nhập theo flow lab, nếu hệ thống cho phép.
3. Kiểm tra xem app tạo `;jsessionid` trong link/redirect không.
4. Với chính sách COOKIE-only, dự kiến session không duy trì được khi cookie bị chặn; ứng dụng phải xử lý có kiểm soát.
5. Không xem việc “session không hoạt động khi chặn cookie” là lỗi của chính sách bảo mật.

### 15.3. Kiểm thử curl có cookie jar

Ví dụ trên môi trường lab:

~~~bash
# Lấy trang và lưu cookie vào file test riêng.
curl --silent --show-error \
  --cookie-jar cookies-lab.txt \
  --dump-header headers-lab.txt \
  https://shop.example.test/orders/demo

# Gửi lại cookie trong request tiếp theo.
curl --silent --show-error \
  --cookie cookies-lab.txt \
  --dump-header headers-next.txt \
  https://shop.example.test/orders/cart
~~~

Cookie jar và header dump có thể chứa ID còn hiệu lực; **chỉ dùng tài khoản/session thử nghiệm** và bảo vệ/xóa file sau lab. Không commit file này vào Git hoặc đính kèm raw output vào ticket.

Với test không cookie, gọi endpoint không dùng `--cookie` và không lưu cookie jar, rồi kiểm tra link/redirect được trả về. Không dùng raw session ID trong command history.

### 15.4. Kiểm tra URL chứa marker giả

Một test nhẹ có thể gửi marker không có giá trị xác thực thực:

~~~bash
curl --path-as-is \
  --dump-header - \
  "https://shop.example.test/orders/cart;jsessionid=INVALID_TEST_MARKER"
~~~

Nếu app có Filter chặn URL session token, kỳ vọng response 400/403 theo chính sách. Nếu không chặn, URL tracking mode COOKIE-only vẫn phải bảo đảm marker này không được dùng để phục hồi phiên. **Chỉ làm trên môi trường được phép kiểm thử**; kết quả 404 hoặc 200 không tự chứng minh cấu hình session đã an toàn nếu chưa kiểm tra state/cookie.

## 16. Bài lab: quan sát leak và chặn URL rewriting

Bài lab gồm hai cấu hình riêng trên Tomcat 10.1: một cấu hình legacy có URL tracking để quan sát, và cấu hình an toàn COOKIE-only để đối chiếu. Dùng session test, không dùng tài khoản thật.

### Bước 1. Chuẩn bị ứng dụng

Tạo WAR nhỏ có:

- Endpoint `/demo` tạo một session test và trả link được xử lý bằng `response.encodeURL`.
- Endpoint `/redirect` dùng `encodeRedirectURL` để chuyển đến `/next`.
- Endpoint `/whoami` chỉ trả về nguồn session (`cookie`, `url`, `none`) và trạng thái ID hợp lệ, tuyệt đối không trả ID.
- Endpoint logout gọi `invalidate()`.

### Bước 2. Chạy chế độ quan sát URL tracking

Trong môi trường lab, dùng tracking mode cho phép URL và COOKIE theo cơ chế được Servlet/Tomcat hỗ trợ. Không đưa cấu hình này vào production có thông tin đăng nhập thật.

Không gửi cookie trong request đến `/demo`; xem kết quả link/redirect có thêm `;jsessionid` không. Nếu không, kiểm tra session đã được tạo, URL có cùng Context và tracking mode thực sự cho phép URL.

**Không ghi ID thật trong báo cáo lab.** Thay mọi giá trị sau `;jsessionid=` bằng `[REDACTED]`.

### Bước 3. Kiểm tra các đường rò

Quan sát ở môi trường lab:

- Thanh địa chỉ và browser history.
- Redirect `Location` trong Network tab.
- Access log của Tomcat và reverse proxy.
- HTML/JS chứa link đã encode.
- APM/tracing nếu cấu hình.
- Header `Referer` theo Referrer-Policy đang dùng.

Ghi nhận vị trí xuất hiện ID, không chép nguyên giá trị.

### Bước 4. Chuyển sang COOKIE-only

Thêm vào `web.xml`:

~~~xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Deploy lại và lặp test. Kiểm tra `encodeURL`/`encodeRedirectURL` không tạo `;jsessionid`, session hợp lệ qua cookie hoạt động, và browser chặn cookie không nhận được fallback qua URL.

### Bước 5. Thêm Filter reject URL token

Áp dụng Filter ở mục 11 trên staging, dùng marker giả. Kiểm tra:

- Request chứa marker bị từ chối theo chính sách.
- Request bình thường không bị ảnh hưởng.
- Proxy không làm sai logic của Filter.
- Log không chứa mã phiên đầy đủ.

### Bước 6. Tổng hợp kết quả

| Tình huống | Legacy URL-enabled | COOKIE-only |
|---|---|---|
| Có cookie hợp lệ | Ghi nguồn session | Ghi nguồn session |
| Không có cookie | Có thể nhận link rewrite | Không phát hành token trong URL |
| `encodeURL` | Có thể thêm `;jsessionid` | Không dùng URL session tracking |
| Redirect | Có thể chứa path token | Không chứa path token |
| Link được copy | Có nguy cơ mang ID | Không mang session ID |
| Access log nhận URI | Có thể ghi ID | Không có ID do server tạo |
| Client chặn cookie | Có thể tiếp tục qua URL | Cần bật cookie hoặc flow thay thế |
| Guard request `;jsessionid` | Tùy cấu hình | Chặn nếu bật Filter |

### Bước 7. Điều kiện nghiệm thu

Lab đạt khi người học chứng minh được:

- Vì sao ID trong URL có thể làm lộ phiên.
- `encodeURL` và `encodeRedirectURL` có mục đích khác nhau.
- COOKIE-only giải quyết nguy cơ phát hành URL token ở cấp tracking.
- Cookie có `Secure` và `HttpOnly` trong luồng HTTPS.
- Đăng nhập đổi ID và logout vô hiệu session.
- Log/tracing không phát tán token do test tạo ra.
- Reverse proxy và Tomcat xử lý URL theo cùng chính sách.

## 17. Các nhầm lẫn thường gặp

| Nhận định | Đánh giá đúng |
|---|---|
| “Có HTTPS rồi nên `;jsessionid` trong URL an toàn” | Sai; URL vẫn có thể nằm trong lịch sử, log và hệ thống giám sát |
| “`HttpOnly` bảo vệ ID trên URL” | Sai; HttpOnly chỉ áp dụng cho cookie |
| “`SameSite=Lax` ngăn kẻ khác dùng ID bị lộ” | Không; SameSite điều khiển cookie cross-site, không phải path token |
| “Chỉ cần không gọi `encodeURL` là xong” | Chưa đủ; framework và route khác có thể phát URL, cấu hình tracking vẫn cần khóa |
| “`cookies=false` sẽ tắt URL rewriting” | Sai; Tomcat dùng tùy chọn này để tắt cookie, có thể khiến ứng dụng dựa vào URL |
| “Tomcat còn `disableURLRewriting=true` trong Context” | Không đúng với Tomcat hiện đại; thuộc tính cũ đã bị loại bỏ |
| “`;jsessionid` nằm trong query string” | Sai; chuẩn Servlet dùng path parameter |
| “Đổi tên `jsessionid` làm token an toàn” | Sai; bản chất rủi ro là bearer token trong URL |
| “Xóa cookie ở client đủ để logout” | Sai; cần invalidate session phía server |
| “Chỉ cần xóa log chứa token” | Chưa đủ; session còn hiệu lực và các bản sao khác có thể tồn tại |

## 18. Checklist áp dụng trên production

### Cấu hình

- [ ] Ứng dụng chỉ bật `SessionTrackingMode.COOKIE`.
- [ ] Global `web.xml`/deployment descriptor không bật lại URL tracking ngoài ý muốn.
- [ ] Không dùng `cookies=false` để cố tắt URL rewriting.
- [ ] Cookie phiên có `Secure` và `HttpOnly`.
- [ ] `SameSite` được chọn theo mô hình đăng nhập và luồng cross-site.
- [ ] Toàn bộ session traffic đi qua HTTPS; proxy forwarding được kiểm soát.
- [ ] Cookie Domain/Path phù hợp với Context.

### Code ứng dụng

- [ ] Không nối `session.getId()` vào link, redirect hoặc payload.
- [ ] Framework/Servlet/JSP không sinh `;jsessionid` trong chế độ COOKIE-only.
- [ ] Không tạo session ngoài nhu cầu; endpoint stateless dùng `getSession(false)`.
- [ ] Sau login/đổi quyền, session ID được rotate.
- [ ] Logout invalidate session phía server.
- [ ] Phòng vệ CSRF/XSS, open redirect và cache policy được kiểm tra.
- [ ] Không dùng link chứa session ID làm link chia sẻ.

### Hạ tầng và quan sát

- [ ] Reverse proxy/CDN/WAF không ghi session ID trong raw URL.
- [ ] Access log/APM/tracing có redaction hoặc không lưu raw URL nhạy cảm.
- [ ] Có cảnh báo/tín hiệu phát hiện `;jsessionid` tại ingress.
- [ ] Cache không tái sử dụng HTML chứa link từ session cũ.
- [ ] Referrer-Policy phù hợp với trang nhạy cảm.
- [ ] Session store cluster tuân thủ invalidation và timeout.
- [ ] Browser test cả khi có cookie và khi chặn cookie.

### Release và vận hành

- [ ] Đã kiểm thử `encodeURL` và `encodeRedirectURL` trên staging.
- [ ] Đã kiểm tra header `Location` và `Set-Cookie` thực tế.
- [ ] Đã smoke test login, logout, redirect, timeout và session rotation.
- [ ] Có phương án cho client legacy không hỗ trợ cookie.
- [ ] Có runbook xử lý session ID lộ trong log/ticket.
- [ ] Không gửi raw session ID trong bug report hay screenshot.

## 19. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao Servlet hỗ trợ URL rewriting và nhận diện `;jsessionid` là path parameter.
2. Phân biệt cookie session tracking với URL session tracking và các giới hạn của từng cơ chế.
3. Dùng `encodeURL`/`encodeRedirectURL` đúng ngữ cảnh, hiểu điều kiện Tomcat có thể rewrite.
4. Cấu hình `<tracking-mode>COOKIE</tracking-mode>` trên Tomcat 10.1.
5. Nhận diện các kênh leak như log, browser history, bookmark, `Referer`, analytics và cached HTML.
6. Phân biệt session hijacking và session fixation, biết sử dụng `changeSessionId()` và `invalidate()`.
7. Hardening session cookie, TLS, reverse proxy và log redaction.
8. Thử nghiệm cookie-enabled/cookie-blocked, ngăn legacy URL token và đối chiếu hành vi staging.
9. Xử lý mã phiên có nguy cơ đã lộ theo quy trình thu hồi và điều tra có kiểm soát.

## Tài liệu tham khảo

- [Jakarta Servlet 6.0 Specification — Chương Sessions](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.html): cookie, SSL, URL rewriting và những nơi session ID có thể bị lộ.
- [Jakarta Servlet 6.0 API — HttpServletResponse](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletresponse): `encodeURL` và `encodeRedirectURL`.
- [Jakarta Servlet 6.0 API — SessionTrackingMode](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/sessiontrackingmode): các mode COOKIE, URL và SSL.
- [Jakarta Servlet 6.0 API — ServletContext](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletcontext): `setSessionTrackingModes` và cấu hình trong startup.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `cookies`, `sessionCookieName`, `sessionCookiePath` và cấu hình Context.
- [Apache Tomcat 10.1 — Cookie Processor](https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html): thuộc tính `sameSiteCookies` và parser cookie.
- [Apache Tomcat — Migration Guide 7](https://tomcat.apache.org/migration-7): lưu ý việc loại bỏ thuộc tính Context `disableURLRewriting`.

