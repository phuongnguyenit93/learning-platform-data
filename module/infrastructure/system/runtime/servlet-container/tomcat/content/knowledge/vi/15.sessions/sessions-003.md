# Tạo, truy cập, vô hiệu hóa và hết hạn session

HTTP là giao thức mà mỗi request có thể được xử lý độc lập. Tuy vậy, ứng dụng web Java thường cần ghi nhớ rằng nhiều request đến từ cùng một phiên đăng nhập: người dùng đã xác thực, đã chọn ngôn ngữ nào hoặc đang thực hiện một quy trình nhiều bước. **HttpSession** là cơ chế của Servlet API cho phép Tomcat duy trì trạng thái có phạm vi một phiên làm việc giữa các request.

Trong Apache Tomcat, vòng đời một session không chỉ gồm việc tạo đối tượng Java. Container còn phải phát sinh và kiểm tra session ID, liên kết request với session, theo dõi thời gian không hoạt động, xử lý invalidation, thông báo listener và giải phóng các đối tượng được lưu. Hiểu rõ các điểm chuyển trạng thái này rất quan trọng khi xây dựng chức năng đăng nhập/đăng xuất và khi điều tra các lỗi mất phiên, session không hết hạn hoặc bộ nhớ tăng trên production.

Bài này sử dụng API Jakarta Servlet theo Tomcat 10.1. Với Tomcat 9, tên package tương ứng là javax.servlet; nguyên tắc vòng đời HttpSession vẫn tương tự, nhưng không được trộn hai namespace trong cùng một WAR.

## 1. HttpSession và ranh giới của một phiên làm việc

`HttpSession` đại diện cho trạng thái phiên ở phía server, gắn với một web application. Trình duyệt không nắm giữ chính đối tượng Java; thông thường trình duyệt chỉ lưu một cookie chứa **session ID**, rồi gửi ID đó trong các request tiếp theo để Tomcat tìm đúng session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant S as HttpSession trong Manager
    B->>T: GET /cart (chưa có session ID)
    T->>S: getSession(true): tạo session
    S-->>T: Session ID mới
    T-->>B: Response + Set-Cookie: JSESSIONID=...
    B->>T: GET /cart (Cookie: JSESSIONID=...)
    T->>S: Tìm session theo ID
    S-->>T: Session còn hiệu lực
    T-->>B: Response theo trạng thái session
```

Một số giới hạn phạm vi cần nhớ:

- **Theo ứng dụng:** session của ứng dụng `/shop` không tự trở thành session của ứng dụng `/admin` chỉ vì cùng Tomcat instance.
- **Theo trình duyệt/client:** cookie session ID liên kết client với session; cookie không phải bản sao toàn bộ session attributes.
- **Theo server hoặc cơ chế phân tán:** mặc định session thường tồn tại trong bộ nhớ một Tomcat instance; có thể triển khai persistence, clustering hoặc external store theo kiến trúc riêng.
- **Theo thời gian:** session có thể hết hạn khi không hoạt động, bị ứng dụng gọi `invalidate()` hoặc bị container loại bỏ khi Context dừng hay cơ chế quản lý phiên thay đổi.

Session hỗ trợ quản lý trạng thái, nhưng **không tự chứng minh danh tính**. Ứng dụng phải có quy trình xác thực, phân quyền và bảo vệ session ID đúng cách.

## 2. Tomcat tìm session bằng cách nào?

Trong cấu hình thông dụng, Tomcat dùng cookie mang tên `JSESSIONID`. Trình tự điển hình:

1. Client gửi request đến một Context.
2. Tomcat kiểm tra session tracking mechanism đang cấu hình, thường là cookie.
3. Nếu request mang session ID, container hỏi Session Manager của Context xem có session tương ứng và còn hợp lệ không.
4. Nếu tìm thấy, code Servlet có thể lấy session đã tồn tại.
5. Nếu ID không tồn tại, bị vô hiệu hóa hoặc hết hạn, code chỉ tạo session mới khi API/yêu cầu ứng dụng cho phép.

Ví dụ trao đổi HTTP đã giản lược:

```http
GET /shop/cart HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=opaque-example-id; Path=/shop; HttpOnly; Secure
Content-Type: text/plain

Cart initialized
```

Trong lần request tiếp theo:

```http
GET /shop/cart HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=opaque-example-id
```

Cookie minh họa chỉ mang một giá trị nhận diện phiên. Giá trị thực do container sinh ra và không nên bị ứng dụng đoán, tạo thủ công hoặc ghi vào log công khai.

Tên cookie, Path, Domain, Secure, HttpOnly và SameSite có thể được cấu hình theo phiên bản Tomcat và chính sách ứng dụng. Nếu trình duyệt không gửi đúng cookie trong request tiếp theo, Tomcat có thể không tìm được phiên cũ dù object vẫn còn trong bộ nhớ.

## 3. Tạo session: getSession() và getSession(true)

Servlet API cho phép tạo hoặc lấy session bằng:

```java
HttpSession session = request.getSession();
```

Lệnh trên tương đương cách gọi:

```java
HttpSession session = request.getSession(true);
```

Cả hai đều **trả session hiện có nếu session hợp lệ**; nếu chưa có session hợp lệ thì yêu cầu container tạo session mới.

Ví dụ Servlet đơn giản:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/cart/start")
public class CartStartServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(true);

        if (session.getAttribute("cartCount") == null) {
            session.setAttribute("cartCount", 0);
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                "Session created at: " + session.getCreationTime());
    }
}
```

Ở ví dụ này, session chỉ được tạo khi client gọi endpoint tương ứng. Trong ứng dụng thực tế, nên tạo session khi có nhu cầu nghiệp vụ rõ ràng, thay vì tạo trên tất cả request chỉ để đo số lượt truy cập.

### Khi nào session được tạo?

Việc gọi `getSession(true)` khi chưa có session hợp lệ là một nguyên nhân trực tiếp. Nhưng các thành phần khác cũng có thể khiến session xuất hiện:

- JSP dùng mặc định hỗ trợ session và truy cập implicit session object.
- Framework hoặc security filter tạo session trong luồng xử lý.
- Code nào đó gọi `getSession()` thay vì `getSession(false)`.
- Một thành phần ứng dụng dùng session để giữ trạng thái, ngay cả ở endpoint mà nhóm phát triển nghĩ là stateless.

Nếu một endpoint health check luôn tạo session, hãy kiểm tra Filter Chain, JSP và framework trước khi kết luận Tomcat tự tạo session không rõ lý do.

## 4. Truy cập session hiện có mà không tạo phiên mới

Đối với endpoint chỉ cần **đọc trạng thái nếu có**, dùng:

```java
HttpSession session = request.getSession(false);
```

Khi không có session hợp lệ, kết quả là `null`, thay vì tạo session mới. Đây là phương thức rất hữu ích với request kiểm tra đăng nhập, trang public, health endpoint hoặc logic đăng xuất.

Ví dụ:

```java
@WebServlet("/profile/status")
public class ProfileStatusServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);
        Object userId = session == null
                ? null
                : session.getAttribute("userId");

        response.setContentType("text/plain; charset=UTF-8");

        if (userId == null) {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.getWriter().println("Not authenticated");
            return;
        }

        response.getWriter().println("Authenticated");
    }
}
```

Việc trả `401` hay redirect đến trang đăng nhập tùy hợp đồng API. Dù có session hợp lệ, không nên mặc định người dùng đã đăng nhập: hãy kiểm tra attribute hoặc security principal mà hệ thống xác thực thực sự quản lý.

### Bảng so sánh ba cách gọi

| API | Nếu session hợp lệ đã tồn tại | Nếu không có session hợp lệ |
|---|---|---|
| `request.getSession()` | Trả session cũ | Tạo session mới |
| `request.getSession(true)` | Trả session cũ | Tạo session mới |
| `request.getSession(false)` | Trả session cũ | Trả `null` |

Một request chỉ mang cookie JSESSIONID **không** bảo đảm session đã tồn tại: ID có thể sai, hết hạn, thuộc Context khác hoặc đã bị invalidated.

## 5. Session mới hay cũ: isNew(), creation time và last accessed time

Một số API quan trọng của `HttpSession`:

| Phương thức | Ý nghĩa |
|---|---|
| `getId()` | Lấy ID phiên hiện tại; là thông tin nhạy cảm |
| `getCreationTime()` | Thời điểm session được tạo, tính bằng mili giây từ epoch |
| `getLastAccessedTime()` | Thời điểm gần nhất client gửi request liên kết với session theo container |
| `isNew()` | Cho biết client chưa được container xác nhận là đã tham gia session, thường đúng ở request đầu tạo |
| `getMaxInactiveInterval()` | Thời gian không hoạt động tối đa của session, tính bằng giây |
| `setMaxInactiveInterval(seconds)` | Đặt ngưỡng timeout do không hoạt động |
| `invalidate()` | Vô hiệu hóa session |
| `setAttribute()`, `getAttribute()` | Lưu và đọc dữ liệu gắn với session |

Ví dụ:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    boolean newlyCreated = session.isNew();
    long createdAt = session.getCreationTime();
    long lastAccessedAt = session.getLastAccessedTime();
    int timeoutSeconds = session.getMaxInactiveInterval();

    // Chỉ dùng những giá trị này cho mục đích xử lý phù hợp.
}
```

Không dùng `isNew()` như tiêu chí kiểm tra xác thực. Trình duyệt chặn cookie có thể khiến client liên tục nhận session mới. Ngoài ra, `getLastAccessedTime()` là dấu thời gian container theo dõi request, không phải đồng hồ đo mọi hoạt động đọc/ghi attribute ở Java.

### Đọc attribute có kéo dài session không?

Vòng đời timeout thường được cập nhật qua **request liên kết với session**, không phải chỉ vì một thread nền gọi `getAttribute()`. Chạy scheduler đọc/ghi attribute không có nghĩa session sẽ được giữ sống theo cách người dùng mong đợi.

Nếu ứng dụng cần nhận biết hoạt động nghiệp vụ như click, heartbeat hoặc WebSocket event, phải thiết kế chính sách và cơ chế cập nhật phù hợp; không dựa vào việc sửa một Java object trong session để mặc định reset idle timeout.

## 6. Lưu, đọc và xóa session attributes

Một session có thể chứa nhiều attribute, được ánh xạ từ tên String sang object Java.

```java
HttpSession session = request.getSession(true);

// Lưu trạng thái phiên.
session.setAttribute("locale", "vi_VN");
session.setAttribute("cartCount", Integer.valueOf(3));

// Đọc lại.
String locale = (String) session.getAttribute("locale");
Integer count = (Integer) session.getAttribute("cartCount");

// Chỉ xóa attribute; session vẫn tồn tại.
session.removeAttribute("cartCount");
```

Phân biệt **xóa attribute** và **vô hiệu hóa session**:

- `removeAttribute("cartCount")` chỉ xóa một entry khỏi session.
- `invalidate()` làm toàn bộ session không còn hợp lệ, kèm xử lý lifecycle của container.

Session có thể chứa object mutable, nhưng container **không tự làm mọi object thread-safe**. Hai request đồng thời của cùng một người dùng có thể được Tomcat xử lý trên hai thread khác nhau, cùng đọc/ghi một attribute.

Ví dụ nguy cơ race condition:

```java
Integer current = (Integer) session.getAttribute("cartCount");
session.setAttribute("cartCount", current + 1);
```

Nếu hai request cùng đọc giá trị 3, cả hai có thể ghi 4; một lần tăng bị mất. Có thể thay bằng object quản lý trạng thái đồng thời, thao tác atomic hoặc thiết kế cập nhật qua kho dữ liệu phù hợp.

```java
AtomicInteger counter =
        (AtomicInteger) session.getAttribute("cartCounter");

if (counter != null) {
    int updated = counter.incrementAndGet();
}
```

Ví dụ thứ hai chỉ an toàn khi cùng một object `AtomicInteger` đã được khởi tạo và được quản lý nhất quán; bước “kiểm tra null rồi khởi tạo và set attribute” cũng cần tránh race condition. Trong cụm Tomcat có session replication, atomicity ở một JVM **không** trở thành atomicity giữa các node.

Không lưu mật khẩu dạng rõ, khóa bí mật, connection JDBC, Thread, executor hoặc ServletRequest/Response trong session.

## 7. Vô hiệu hóa phiên bằng invalidate()

Khi người dùng đăng xuất, ứng dụng thường cần kết thúc khả năng sử dụng phiên cũ. API chính là:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}
```

Sau invalidation:

- Session cũ không còn hợp lệ với container.
- Các attribute gắn với session không còn được dùng như trước.
- Container có thể phát sự kiện listener liên quan đến invalidation/session destruction.
- Thao tác tiếp tục sử dụng object session đã vô hiệu hóa, chẳng hạn đọc nhiều thuộc tính, có thể ném `IllegalStateException`.
- Request tiếp theo mang session ID cũ không được dùng để khôi phục phiên đã invalidated.

Một ví dụ Servlet logout qua POST:

```java
@WebServlet("/logout")
public class LogoutServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);

        if (session != null) {
            session.invalidate();
        }

        response.setHeader("Cache-Control", "no-store");
        response.sendRedirect(request.getContextPath() + "/login");
    }
}
```

Ví dụ dùng POST thay vì GET để tránh biến một liên kết hoặc tải tài nguyên thành hành động đổi trạng thái. Hệ thống thực tế cần áp dụng cơ chế bảo vệ CSRF đối với hành động đăng xuất và các thao tác thay đổi trạng thái khác.

### Invalidating ở server không đồng nghĩa cookie đã biến mất trên browser

Sau khi server invalidates session, cookie session ID cũ có thể vẫn được trình duyệt lưu cho đến khi bị thay thế hoặc xóa. Giá trị cũ **không còn hợp lệ ở server**. Nếu muốn xóa cookie ở client, cần gửi Set-Cookie với tên, Path/Domain và các thuộc tính phù hợp để trình duyệt thay cookie. Không được xem việc xóa cookie ở client là thay thế cho `invalidate()` trên server.

Đừng gọi `getSession(true)` sau logout chỉ để kiểm tra trạng thái, vì việc đó có thể tạo session mới ngay trong response đăng xuất.

## 8. Hết hạn tự động khi không hoạt động

Khác với invalidation chủ động, **session expiration** là việc container xác định một session đã quá giới hạn không hoạt động và loại bỏ nó.

Ví dụ:

- Session có maxInactiveInterval = 20 phút.
- Người dùng gửi request hợp lệ ở phút 0.
- Nếu tiếp tục gửi request gắn với session trước khi timeout, thời điểm hoạt động có thể được cập nhật.
- Nếu không có request liên kết với session trong hơn khoảng được cấu hình, session đủ điều kiện hết hạn.
- Khi request đến sau đó, container không dùng lại session đã hết hạn.

Ngưỡng timeout là **idle timeout**, không phải thời gian sống tuyệt đối kể từ khi tạo. Một session có thể tồn tại lâu hơn 20 phút tổng cộng nếu thường xuyên được truy cập hợp lệ.

Thời điểm Tomcat thực sự dọn session hết hạn còn phụ thuộc cơ chế kiểm tra của Session Manager, background processing và các sự kiện request. Không nên coi thời điểm session bị loại bỏ như một timer chính xác đến mili giây.

### Cấu hình timeout mặc định trong web.xml

Ví dụ timeout 30 phút:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0">

    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>
</web-app>
```

Giá trị `session-timeout` trong deployment descriptor được tính theo **phút**.

### Đặt timeout riêng cho session đang hoạt động

```java
HttpSession session = request.getSession(true);

// 15 phút: API nhận số giây.
session.setMaxInactiveInterval(15 * 60);
```

`setMaxInactiveInterval()` nhận **giây**, khác với `session-timeout` trong XML. Giá trị âm thường biểu thị session không timeout vì không hoạt động theo hợp đồng Servlet API; nên tránh trong ứng dụng cần kiểm soát bảo mật và tài nguyên.

Không dùng `setMaxInactiveInterval()` như timer hẹn giờ chạy code nghiệp vụ đúng một thời điểm. Nếu cần hết hạn token sau 10 phút từ lúc phát hành bất kể hoạt động, phải kiểm tra một **absolute expiry timestamp** riêng, không chỉ dựa vào idle timeout của HttpSession.

## 9. So sánh các cách kết thúc hoặc thay đổi phiên

| Thao tác | Ai khởi phát | Kết quả |
|---|---|---|
| `session.removeAttribute(name)` | Code ứng dụng | Xóa một attribute, session vẫn còn |
| `session.invalidate()` | Code ứng dụng | Session mất hiệu lực chủ động |
| Idle expiration | Tomcat Session Manager | Session quá hạn không hoạt động bị loại bỏ |
| Đổi session ID | Code ứng dụng/container | Session có thể tiếp tục tồn tại, nhưng ID được xoay vòng |
| Xóa cookie ở browser | Client hoặc Set-Cookie | Browser ngừng gửi cookie cũ; object server có thể chưa hết hạn |
| Stop/redeploy Context | Container hoặc vận hành | Phiên có thể bị dừng, mất hoặc được lưu/khôi phục theo cấu hình Manager |
| Đóng trình duyệt | Browser | Không bảo đảm session phía server bị invalidate ngay |

Một người dùng có thể đã đóng trình duyệt nhưng session ở Tomcat còn tồn tại đến khi timeout hoặc đến lúc container xử lý lifecycle. Ngược lại, một session có thể đã hết hạn trong khi browser vẫn còn cookie JSESSIONID.

## 10. Sơ đồ vòng đời đầy đủ của HttpSession

```mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> Active: getSession(true)
    NoSession --> NoSession: getSession(false) -> null
    Active --> Active: Request hợp lệ / đọc ghi attributes
    Active --> Active: changeSessionId()
    Active --> Invalidated: invalidate()
    Active --> Expired: idle timeout
    Invalidated --> NoSession: Request tiếp theo không có phiên hợp lệ
    Expired --> NoSession: Request tiếp theo không có phiên hợp lệ
    NoSession --> Active: Tạo phiên mới nếu cần
```

Điểm cần chú ý:

1. Client không thể trực tiếp tạo một HttpSession server-side chỉ bằng cách tự chọn session ID.
2. Việc nhận request có cookie hợp lệ không đồng nghĩa ứng dụng bắt buộc tạo session mới.
3. Đổi session ID khi đăng nhập không nhất thiết làm mất attributes.
4. Invalidation và expiration đều khiến phiên cũ không còn hợp lệ; nguyên nhân và thời điểm phát sinh khác nhau.
5. Tạo session mới sau logout hoặc timeout tạo một phạm vi trạng thái mới, không tự phục hồi attribute đăng nhập cũ.

## 11. Chống session fixation khi xác thực

**Session fixation** xảy ra khi attacker khiến nạn nhân dùng một session ID đã biết trước, rồi tận dụng việc session đó trở thành authenticated sau khi nạn nhân đăng nhập.

Giảm rủi ro bằng cách **xoay session ID khi nâng trạng thái xác thực**, đồng thời dùng HTTPS và cookie an toàn.

Servlet API cung cấp:

```java
String newId = request.changeSessionId();
```

Phương thức này thay ID của session hiện hành mà không bắt buộc tạo lại toàn bộ session và attribute. Chỉ dùng khi request có session hiện hữu và theo luồng xác thực đã thiết kế; nếu không có session thì cần tạo session trước.

Ví dụ minh họa phần **sau khi thông tin đăng nhập đã được kiểm tra thành công**:

```java
// Chỉ chạy trong nhánh đã xác thực thành công.
HttpSession session = request.getSession(true);

// Thay ID cũ để ngăn sử dụng ID đã tồn tại trước đăng nhập.
request.changeSessionId();

// Lưu nhận diện tối thiểu cần thiết.
session.setAttribute("userId", authenticatedUserId);
```

Biến `authenticatedUserId` đại diện cho user đã được hệ thống xác thực trước đó; ví dụ **không triển khai** xử lý mật khẩu hay authentication provider.

Ngoài xoay ID:

- Không chấp nhận session ID từ URL nếu không thật sự cần; ưu tiên tracking bằng cookie.
- Không đưa session ID vào log, URL, analytics hoặc response JSON.
- Thiết lập cookie Secure và HttpOnly khi dùng HTTPS.
- Cấu hình SameSite, CSRF protection và XSS defenses đúng với luồng ứng dụng.
- Đặt timeout theo mức rủi ro, không dùng session kéo dài vô hạn.
- Thu hồi session khi logout, khóa tài khoản hoặc phát hiện sự kiện rủi ro nếu chính sách yêu cầu.

Xoay ID không thay thế xác thực và phân quyền. Một session hợp lệ vẫn cần kiểm tra quyền cho mỗi hành động nhạy cảm.

## 12. Session cookie: Secure, HttpOnly và SameSite

Cookie mang session ID là điểm kết nối giữa client và server, nên cấu hình cookie là một phần của bảo vệ phiên.

| Thuộc tính | Tác dụng |
|---|---|
| `Secure` | Browser chỉ gửi cookie qua kết nối an toàn theo quy tắc browser |
| `HttpOnly` | Hạn chế JavaScript truy cập cookie qua `document.cookie` |
| `SameSite` | Ảnh hưởng việc gửi cookie trong bối cảnh cross-site |
| `Path` | Giới hạn URL path mà browser gửi cookie |
| `Domain` | Xác định phạm vi domain khi được cấu hình |
| `Max-Age/Expires` | Giới hạn thời gian lưu cookie tại client, không đồng nghĩa timeout session server |

Trong `web.xml`, có thể khai báo cấu hình cookie session cơ bản:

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

Một số thuộc tính cookie khác, bao gồm SameSite, được quản lý theo cấu hình Tomcat. Ví dụ minh họa cấu hình Context cho Tomcat hỗ trợ `Rfc6265CookieProcessor`:

```xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="Lax" />
</Context>
```

Các giá trị và thuộc tính hỗ trợ cần được kiểm tra với đúng nhánh Tomcat. SameSite=Lax không thay thế CSRF token hoặc kiểm soát origin khi ứng dụng có hành động đổi trạng thái.

Nếu TLS được kết thúc ở reverse proxy, Tomcat có thể nhận HTTP từ proxy. Hãy cấu hình proxy, các forwarded headers đáng tin cậy và Connector/RemoteIpValve phù hợp để container nhận biết request gốc là HTTPS. Tránh tin cậy các header Forwarded/X-Forwarded-* trực tiếp từ client bên ngoài.

## 13. Cookie tracking và URL rewriting

Ngoài cookie, Servlet API có thể hỗ trợ URL rewriting để mang session ID trong URL khi client không chấp nhận cookie. Ví dụ đường dẫn có dạng khái niệm:

```text
/shop/cart;jsessionid=some-session-id
```

Khi ứng dụng dùng URL rewriting, có thể cần `response.encodeURL()` hoặc `encodeRedirectURL()` để container quyết định cách gắn ID.

Tuy nhiên, session ID trong URL dễ bị lộ qua browser history, bookmark, server access log, link được chia sẻ và nhiều hệ thống theo dõi. Với ứng dụng hiện đại, nên ưu tiên cookie-based tracking và cân nhắc giới hạn tracking mode chỉ còn COOKIE khi không cần hỗ trợ URL rewriting.

Không nên tự ghép `;jsessionid=...` vào URL. Mọi đường dẫn và redirect phải được kiểm soát để tránh vô tình đưa session ID đến domain bên ngoài.

## 14. HttpSessionListener và các sự kiện lifecycle

Servlet API cung cấp listener theo dõi session được tạo và hủy:

- `HttpSessionListener.sessionCreated()`.
- `HttpSessionListener.sessionDestroyed()`.

Ví dụ:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCountListener implements HttpSessionListener {
    private final AtomicInteger active = new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        active.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        active.decrementAndGet();
    }

    public int currentCount() {
        return active.get();
    }
}
```

Mẫu đếm chỉ minh họa listener và đồng thời trong **một JVM/Context**; nó không phải hệ đo lường phân tán đáng tin cậy. Khi ứng dụng redeploy, counter mới bắt đầu lại; trong cluster, mỗi node có state và event riêng. Nếu cần metric production, ưu tiên số liệu của Manager/JMX hoặc hệ đo lường có semantics được xác định.

Các listener liên quan khác:

| Listener | Khi sử dụng |
|---|---|
| `HttpSessionAttributeListener` | Theo dõi attribute được thêm, thay thế hoặc xóa |
| `HttpSessionBindingListener` | Object attribute tự nhận callback khi được bind/unbind |
| `HttpSessionActivationListener` | Object nhận callback khi session passivate/activate theo cơ chế Manager |

Không làm việc nặng hoặc chờ network kéo dài trong listener lifecycle vì callback có thể chạy trên thread quản lý của container. Khi một session bị hủy, attribute listener/binding event có thể xảy ra theo cơ chế của Servlet container; không giả định một thứ tự callback không được bảo đảm.

## 15. Tomcat Session Manager: lưu trữ và dọn dẹp

Mỗi Context có một Session Manager chịu trách nhiệm tạo, tìm, theo dõi và hết hạn session. Cấu hình mặc định thường sử dụng cơ chế session trong bộ nhớ của Tomcat, nhưng ứng dụng có thể chọn manager hoặc kiến trúc persistence khác.

Một cách nhìn khái quát:

```mermaid
flowchart LR
    CLIENT["HTTP request + JSESSIONID"]
    VALVE["Connector / Container"]
    MANAGER["Manager của Context"]
    STORE["Active sessions"]
    TIMER["Background expiration"]
    CLIENT --> VALVE --> MANAGER
    MANAGER <--> STORE
    TIMER --> MANAGER
    MANAGER -->|"session không hoạt động"| EXPIRE["Expire / destroy"]
```

Một số điểm vận hành:

- Session Manager có phạm vi Context; hai web application có các tập session riêng.
- Timeout có thể được đánh giá khi request truy cập và/hoặc trong tác vụ bảo trì của container.
- Số session active, session bị từ chối, số phiên hết hạn và trạng thái quản lý khác có thể quan sát qua JMX hoặc monitoring API theo phiên bản Tomcat.
- Session trong bộ nhớ chiếm heap; session có nhiều attribute lớn làm tăng pressure lên GC.
- Việc persist/restore session khi restart phụ thuộc cấu hình Manager, shutdown bình thường hay crash, và tính tương thích của dữ liệu được lưu. Không mặc định mọi session sống sót qua restart.

Các cơ chế như StandardManager, PersistentManager hoặc manager hỗ trợ replication có trách nhiệm khác nhau; phải kiểm tra tài liệu của phiên bản Tomcat mục tiêu và chính sách vận hành của instance.

## 16. Restart, redeploy và nhiều Tomcat node

Nếu chỉ có một Tomcat node giữ session trong bộ nhớ, client đang gắn với node đó có thể mất trạng thái khi node crash, restart hoặc Context được redeploy.

Với nhiều node sau load balancer, ba cách tiếp cận phổ biến:

| Kiến trúc | Ý tưởng | Trade-off |
|---|---|---|
| Sticky session | Load balancer cố gắng gửi client về node giữ session | Đơn giản nhưng failover khó khi node mất |
| Session replication | Các node trao đổi session data theo cấu hình cluster | Tăng chi phí mạng/serialization và độ phức tạp |
| External session store | State lưu trong kho chung do framework/hệ thống quản lý | Cần quản lý consistency, latency và tính sẵn sàng của store |

Nếu session attributes cần replication hoặc passivation, các object liên quan thường phải serializable theo cơ chế sử dụng, và vẫn cần đảm bảo thread safety và dữ liệu hợp lệ. Không giữ connection JDBC, executor hoặc object tham chiếu trực tiếp đến classloader trong session.

Session ID được lưu ở client không bảo đảm load balancer gửi request đến node đang có dữ liệu. Nếu người dùng thỉnh thoảng bị logout sau mỗi vài request, hãy kiểm tra route/sticky policy, replication hoặc external session store, cùng cookie Path/Domain và khả năng session hết hạn.

## 17. Troubleshooting: vì sao session không tồn tại hoặc mất sớm?

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra |
|---|---|---|
| `getSession(false)` luôn trả null | Browser không gửi cookie hoặc session đã hết hạn | DevTools cookie, Set-Cookie, request Cookie, Context path |
| Mỗi request có session ID mới | Cookie bị chặn, không lưu hoặc sai Path/Domain/Secure | So sánh cookie response và request tiếp theo |
| Session tồn tại nhưng userId null | Code chưa set attribute hoặc session chưa xác thực | Luồng login, Filter, attribute names |
| Login xong redirect lại login | Session cookie không được gửi sau redirect | HTTPS/proxy, domain, path, SameSite, URL |
| Logout xong “vẫn đăng nhập” | Session không bị invalidate, auth cache hoặc token khác còn hiệu lực | Kiểm tra server state và mọi cơ chế xác thực |
| Session hết hạn dù người dùng nghĩ đang hoạt động | Không có HTTP request gắn với session, timeout quá ngắn | Last accessed time, request thực, timeout configuration |
| Session không tự hết hạn như dự kiến | Max inactive interval âm, request nền duy trì hoạt động, hoặc kỳ vọng timeout tuyệt đối | Kiểm tra web.xml, per-session override, request cadence |
| Nhiều tab làm mất trạng thái | Request đồng thời cập nhật cùng attribute không an toàn | Race condition, atomic operation, session state design |
| Logout ở node A nhưng node B vẫn có state | Session sharing/replication và invalidation không đồng bộ | Cluster/replication config, topology, consistency |
| Session mất sau redeploy | Manager không persist hoặc attribute không restore được | Context lifecycle, serialization, startup logs |
| Bộ nhớ tăng theo số session | Attributes quá lớn, timeout dài, không cleanup | JMX Manager metrics, heap dump, histogram |
| `IllegalStateException` khi dùng session | Code sử dụng object đã bị invalidate | Thứ tự invalidate, callbacks, concurrent requests |

Không log nguyên session ID. Khi cần correlating request, dùng request ID hoặc giá trị băm có kiểm soát và tuân thủ chính sách bảo mật; tránh ghi Cookie hoặc Authorization nguyên văn vào access log.

## 18. Kiểm tra session bằng curl và browser

Dùng curl cookie jar để mô phỏng trình duyệt giữ cookie. Ví dụ với endpoint minh họa của ứng dụng:

```bash
# Lưu cookie do server thiết lập.
curl -i -c cookies.txt http://localhost:8080/shop/cart

# Gửi lại cookie đã lưu ở request kế tiếp.
curl -i -b cookies.txt http://localhost:8080/shop/cart

# Gọi endpoint đăng xuất qua POST với cùng cookie.
curl -i -X POST -b cookies.txt \
  http://localhost:8080/shop/logout
```

Các URL mang tính minh họa; phải có endpoint tương ứng trong WAR. File `cookies.txt` chứa session token nên phải bảo vệ như dữ liệu nhạy cảm và xóa sau kiểm thử.

Trong trình duyệt:

1. Mở DevTools và quan sát response `Set-Cookie`.
2. Kiểm tra cookie name, Path, Domain, Secure, HttpOnly và SameSite.
3. Xem request kế tiếp có gửi `Cookie: JSESSIONID=...` không.
4. Xác minh chuyển hướng HTTP/HTTPS, subdomain và reverse proxy.
5. Dùng cùng browser tab và nhiều tab để thử cập nhật session đồng thời.
6. Đợi idle timeout vượt ngưỡng rồi kiểm tra hành vi request tiếp theo.
7. Thử logout và xác nhận session cũ không được chấp nhận nữa.

Đừng tắt Secure/HttpOnly trên production chỉ để dễ debug. Hãy tái hiện trên môi trường kiểm thử với HTTPS và proxy tương đương production.

## 19. Kịch bản thiết kế đăng nhập, truy cập và đăng xuất

Một luồng tối thiểu và có chủ đích:

```mermaid
flowchart TD
    LOGIN["POST /login"]
    VERIFY{"Xác thực hợp lệ?"}
    DENY["Trả 401/ thông báo lỗi<br/>không tạo phiên đăng nhập"]
    START["Lấy hoặc tạo HttpSession"]
    ROTATE["changeSessionId()"]
    SAVE["Lưu userId / trạng thái tối thiểu"]
    USE["Request tiếp theo<br/>getSession(false)"]
    CHECK{"Có userId hợp lệ?"}
    ACCESS["Thực hiện kiểm tra phân quyền"]
    UNAUTH["401 hoặc redirect login"]
    LOGOUT["POST /logout"]
    INVALID["invalidate()"]
    LOGIN --> VERIFY
    VERIFY -->|"Không"| DENY
    VERIFY -->|"Có"| START --> ROTATE --> SAVE --> USE
    USE --> CHECK
    CHECK -->|"Không"| UNAUTH
    CHECK -->|"Có"| ACCESS
    ACCESS --> LOGOUT --> INVALID
```

Các quyết định kỹ thuật:

- Chỉ lưu thông tin tối thiểu cần thiết trong session.
- Không lấy sự tồn tại của session làm bằng chứng xác thực.
- Xoay session ID khi privilege tăng, đặc biệt sau login.
- Áp dụng phân quyền ở endpoint, không chỉ dựa vào giao diện.
- Logout dùng POST, CSRF protection, invalidation server-side và cache control phù hợp.
- Phân biệt session idle timeout với thời hạn token xác thực hoặc chính sách reauthentication.
- Không giữ trạng thái phiên vĩnh viễn chỉ để tránh người dùng đăng nhập lại; dùng cơ chế refresh/token riêng nếu nghiệp vụ yêu cầu và được thiết kế bảo mật.

## 20. Checklist production

- [ ] Phân biệt `getSession()`, `getSession(true)` và `getSession(false)`.
- [ ] Không tạo session vô tình ở endpoint public, health hoặc API stateless.
- [ ] Dùng attributes cho dữ liệu phiên cần thiết, không lưu secret hoặc resource không serializable cần cleanup.
- [ ] Bảo đảm cập nhật attribute mutable an toàn khi nhiều request chạy đồng thời.
- [ ] Cấu hình timeout mặc định trong `web.xml`, ghi rõ đơn vị phút.
- [ ] Khi override bằng `setMaxInactiveInterval()`, ghi rõ đơn vị giây.
- [ ] Không dùng idle timeout để thay thế absolute expiration của token hoặc chính sách bảo mật.
- [ ] Dùng `invalidate()` cho logout và ngăn session cũ tiếp tục được chấp nhận.
- [ ] Xoay session ID sau xác thực bằng cơ chế phù hợp, như `changeSessionId()`.
- [ ] Bật HTTPS, Secure, HttpOnly và cấu hình SameSite phù hợp.
- [ ] Ưu tiên COOKIE tracking; hạn chế URL rewriting mang session ID.
- [ ] Áp dụng CSRF protection và phân quyền độc lập với session ID.
- [ ] Theo dõi số session active, expired, heap và GC bằng monitoring phù hợp.
- [ ] Kiểm thử timeout, logout, nhiều tab, nhiều request đồng thời và cookie bị chặn.
- [ ] Kiểm tra hành vi khi restart, redeploy và cluster failover.
- [ ] Không ghi session ID hoặc nội dung session nhạy cảm vào log.

**Session được tạo khi ứng dụng cần, được truy cập theo session ID và Context, rồi kết thúc qua invalidation, inactivity timeout hoặc lifecycle container.** Nắm rõ sự khác nhau giữa `getSession(false)` và `getSession(true)`, giữa logout và timeout, giữa cookie tại client và object phía Tomcat, sẽ giúp ứng dụng quản lý đăng nhập nhất quán và vận hành ổn định trong production.
