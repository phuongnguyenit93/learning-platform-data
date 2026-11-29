# HttpSession và dữ liệu gắn với người dùng

HTTP là giao thức request/response: mỗi request có thể được xử lý độc lập. Tuy nhiên, ứng dụng web thường cần nhớ giỏ hàng, ngôn ngữ hiển thị hoặc trạng thái đăng nhập qua nhiều request. Trong Java Servlet, **`HttpSession`** cung cấp một vùng dữ liệu phía server gắn với một phiên làm việc, còn client thường giữ **session identifier** trong cookie để Tomcat tìm lại phiên đó ở request tiếp theo.

Trong Apache Tomcat, mỗi web application (Context) có một **Manager** chịu trách nhiệm tạo, tra cứu, hết hạn và có thể lưu hoặc sao chép session tùy cấu hình. `HttpSession` là API ứng dụng sử dụng; `StandardManager`, `PersistentManager` và các cluster manager là những implementation ở phía Tomcat. Hiểu sự tách biệt này giúp tránh lỗi mất phiên sau restart, session fixation, dữ liệu người dùng bị ghi chồng, rò rỉ bộ nhớ và sự cố khi chạy nhiều node.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mối liên hệ giữa HTTP request, `JSESSIONID`, `HttpSession` và session manager của Tomcat.
- Phân biệt `request.getSession()` với `getSession(false)` và dùng các API session đúng mục đích.
- Lưu thuộc tính vừa đủ, quản lý vòng đời và kiểm soát timeout của session.
- Cấu hình cookie/session trong `web.xml`, Context và CookieProcessor; hiểu giới hạn của URL rewriting.
- Giảm rủi ro session fixation, chiếm đoạt phiên, CSRF và lộ dữ liệu qua log hoặc URL.
- Xử lý request đồng thời, dữ liệu mutable và tính nhất quán khi nhân bản session.
- Phân biệt session trong RAM, persistence qua restart, clustering và session store bên ngoài.
- Chẩn đoán mất session, tăng heap, lỗi serialization, lệch cookie path và lỗi failover.

## 1. Session là gì và không phải là gì?

`HttpSession` đại diện cho một phiên trao đổi giữa client và **một web application**. Nó không phải kết nối TCP, không phải phiên TLS và không phải đối tượng `HttpServletRequest`. Client có thể mở nhiều kết nối HTTP/1.1 hoặc HTTP/2 mà vẫn dùng cùng một session; ngược lại, một kết nối TCP không bảo đảm mọi request bên trong đều thuộc cùng một người dùng.

| Thành phần | Vai trò | Vòng đời điển hình |
|---|---|---|
| HTTP request | Một lượt giao tiếp có method, URI, header và body | Được xử lý và kết thúc riêng |
| Cookie `JSESSIONID` | Mang mã định danh để client gửi lại | Do trình duyệt quản lý theo thuộc tính cookie |
| `HttpSession` | Tập thuộc tính phía server thuộc một Context | Từ khi tạo đến khi timeout, invalidate hoặc bị hủy bởi hệ thống |
| `Session Manager` của Tomcat | Tạo ID, quản lý session, expiration, storage/replication nếu cấu hình | Gắn với Context và lifecycle của ứng dụng |
| User account | Danh tính nghiệp vụ trong hệ thống xác thực | Có thể tồn tại lâu hơn nhiều session |

Một session **không đồng nghĩa** với một người dùng đăng nhập. Ứng dụng có thể tạo session trước khi xác thực để nhớ lựa chọn giao diện. Một người dùng có thể đăng nhập bằng nhiều trình duyệt và tạo nhiều session. Các tab trong cùng trình duyệt thường chia sẻ cookie và do đó có thể truy cập cùng session, miễn là domain, path và các thuộc tính cookie cho phép.

### 1.1. Dữ liệu nằm ở đâu?

Với Manager mặc định lưu session trong bộ nhớ, client thường chỉ giữ ID; Tomcat tra ID để lấy tập attribute trên server:

```text
Browser                                        Tomcat / Context: /catalog
  |                                                     |
  | GET /catalog/cart                                   |
  |---------------------------------------------------->|
  |                                      getSession(true)
  |                                      Manager tạo session S1
  |                                      S1: {locale: "vi"}
  | Set-Cookie: JSESSIONID=<opaque-id>; ...             |
  |<----------------------------------------------------|
  |                                                     |
  | Cookie: JSESSIONID=<opaque-id>                      |
  | GET /catalog/cart                                   |
  |---------------------------------------------------->|
  |                                 Manager tra cứu S1 theo ID
  |                                 Servlet đọc session attribute
  |<----------------------------------------------------|
```

Cookie trong ví dụ **không chứa** `locale` hoặc dữ liệu giỏ hàng. Nội dung session nằm ở storage do Manager quản lý. Đừng đặt tên/email/mật khẩu hoặc đối tượng nghiệp vụ vào giá trị `JSESSIONID`; ID phải là chuỗi khó đoán được tạo bởi container và nên được coi như **bearer credential**: ai sở hữu ID hợp lệ có thể thử dùng phiên tương ứng.

## 2. Tạo và tìm session bằng Servlet API

`HttpServletRequest` cung cấp hai cách lấy session quan trọng:

| API | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `request.getSession()` | Trả session hiện có; nếu không có thì **tạo mới** | Lưu lựa chọn người dùng hoặc tạo session sau xác thực |
| `request.getSession(true)` | Tương đương `getSession()` | Khi chủ động muốn có session |
| `request.getSession(false)` | Trả session hiện có, nếu không có trả `null` | Đọc dữ liệu tùy chọn, kiểm tra đăng nhập, logout |
| `request.getRequestedSessionId()` | ID mà client gửi lên, nếu có | Chẩn đoán có kiểm soát, không log nguyên ID |
| `request.isRequestedSessionIdValid()` | ID do client gửi có ánh xạ đến session hợp lệ không | Phân biệt cookie cũ với session hiện còn |
| `request.isRequestedSessionIdFromCookie()` | Client gửi ID từ cookie? | Kiểm tra cơ chế tracking |
| `request.isRequestedSessionIdFromURL()` | Client gửi ID qua URL? | Phát hiện đường dẫn chứa ID |

**Hạn chế tạo session ngoài ý muốn.** Một endpoint health check, static resource hoặc API đọc công khai không cần session thường nên dùng `getSession(false)`. Gọi `getSession()` ở mọi request có thể tạo ra hàng loạt session vô ích, tăng heap và số cookie phát cho client/crawler.

### 2.1. Các thuộc tính và phương thức chính của HttpSession

| Phương thức | Ý nghĩa |
|---|---|
| `getId()` | Định danh session hiện tại; không dùng làm user ID nghiệp vụ |
| `getAttribute(name)` | Lấy object gắn với khóa; trả `null` nếu không có |
| `setAttribute(name, object)` | Đặt hoặc thay thế giá trị; `null` tương đương xóa theo Servlet API |
| `removeAttribute(name)` | Bỏ attribute khỏi session |
| `getAttributeNames()` | Liệt kê tên attribute |
| `getCreationTime()` | Thời điểm tạo session, mili giây Unix epoch |
| `getLastAccessedTime()` | Thời điểm container nhận request gần nhất liên kết với session |
| `getMaxInactiveInterval()` | Ngưỡng không hoạt động tính bằng **giây** |
| `setMaxInactiveInterval(seconds)` | Cấu hình ngưỡng không hoạt động cho session đó |
| `isNew()` | Cho biết client chưa biết hoặc chưa tham gia lại session theo quy tắc API |
| `invalidate()` | Làm mất hiệu lực session và unbind các attribute |

`isNew()` không phải là kiểm tra “người dùng chưa đăng nhập” và cũng không bảo đảm request này là request đầu tiên của một user. Một client từ chối cookie có thể khiến ứng dụng tạo session mới nhiều lần. `getLastAccessedTime()` phản ánh request được gắn với session, **không** được cập nhật chỉ vì một background thread gọi `getAttribute()`.

## 3. Ví dụ hoàn chỉnh: lưu lựa chọn ngôn ngữ

Ví dụ sau sử dụng namespace `jakarta.servlet`, phù hợp với Tomcat 10.1 và 11. Với Tomcat 9, sử dụng `javax.servlet` và API tương ứng. Endpoint GET chỉ đọc, không tạo session vô ích; POST kiểm tra input rồi lưu một chuỗi nhỏ trong session.

```java
package com.example.catalog.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.Set;

@WebServlet("/preferences/language")
public final class LanguagePreferenceServlet extends HttpServlet {
    private static final Set<String> ALLOWED = Set.of("vi", "en");

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        HttpSession session = request.getSession(false);
        String language = "vi";

        if (session != null) {
            Object stored = session.getAttribute("preferredLanguage");
            if (stored instanceof String
                    && ALLOWED.contains((String) stored)) {
                language = (String) stored;
            }
        }

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(language);
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        String language = request.getParameter("language");

        if (language == null || !ALLOWED.contains(language)) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "Unsupported language");
            return;
        }

        HttpSession session = request.getSession(true);
        session.setAttribute("preferredLanguage", language);

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

Điểm cần chú ý:

1. `getSession(false)` cho phép GET trả giá trị mặc định khi client chưa có session.
2. `getSession(true)` chủ động tạo session ở POST và container sẽ gửi cơ chế tracking phù hợp.
3. Giá trị session là `String` nhỏ, được kiểm tra whitelist; không lưu nguyên request hoặc đối tượng chứa nhiều dữ liệu không cần thiết.
4. `Cache-Control: no-store` giảm nguy cơ cache dữ liệu phiên; chính sách cache cần được xét theo loại response.
5. Endpoint POST thay đổi trạng thái session vẫn cần CSRF protection trong ứng dụng dùng cookie authentication. Whitelist không thay thế CSRF defense.

Ví dụ dùng `Set.of` của Java 9+; nếu chạy Java cũ, thay bằng cấu trúc tập hợp tương thích. Không lưu giá trị mặc định trên mọi GET chỉ để “giữ session sống”.

## 4. Session lifecycle: tạo, truy cập, hết hạn, vô hiệu hóa

Một phiên có vòng đời độc lập với request:

```text
Chưa có session
       |
       | getSession(true)
       v
   CREATED / ACTIVE
       |
       +---- request với ID hợp lệ ---> sử dụng attribute
       |                                 cập nhật last access
       |
       +---- invalidate() -------------> INVALIDATED
       |
       +---- hết thời gian idle -------> EXPIRED
       |
       +---- Context stop/reload ------> có thể lưu, khôi phục
                                         hoặc mất tùy Manager
```

### 4.1. Timeout là thời gian *không hoạt động*

Timeout session không phải thời gian sống tuyệt đối kể từ khi tạo. Trong phần lớn cấu hình, session hết hạn nếu không nhận request gắn với nó trong một khoảng thời gian nhất định. Khi client vẫn gửi request đều đặn, session có thể tồn tại lâu hơn nhiều so với thời gian cấu hình.

Ví dụ trong `WEB-INF/web.xml`:

```xml
<session-config>
    <session-timeout>20</session-timeout>
</session-config>
```

`session-timeout` tính bằng **phút**. Trong Java:

```java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(20 * 60); // giây
```

Theo `HttpSession` API, khoảng thời gian `0` hoặc âm có nghĩa là session **không tự hết hạn do inactivity**; rất không phù hợp cho phiên đăng nhập thông thường. Không dùng nó để né lỗi logout ngẫu nhiên. Ngoài idle timeout, ứng dụng có yêu cầu bảo mật cao nên cân nhắc **absolute session lifetime** và thời hạn tái xác thực riêng.

Tomcat kiểm tra expiration qua background processing, nên thời điểm xóa session thực tế không nhất thiết chính xác từng mili giây ngay khi vượt ngưỡng. Trong cùng request đang được xử lý, các quy tắc về thời gian truy cập và trạng thái session có thể phụ thuộc implementation/thiết lập activity check; không nên dùng timestamp này thay cho cơ chế khóa hoặc giao dịch.

### 4.2. Invalidate và logout

`invalidate()` làm session hiện tại mất hiệu lực và gỡ liên kết attribute. Gọi tiếp nhiều thao tác trên session đã invalidate có thể ném `IllegalStateException`.

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
response.setHeader("Cache-Control", "no-store");
response.setStatus(HttpServletResponse.SC_NO_CONTENT);
```

Đoạn trên thể hiện phần hủy session phía server, không phải toàn bộ quy trình logout: ứng dụng còn cần hủy access/refresh token hoặc security context liên quan nếu có, xử lý cookie theo đúng `name/path/domain`, và bảo vệ endpoint logout khỏi CSRF nếu cơ chế đăng nhập dựa trên cookie.

Một browser có thể tiếp tục gửi cookie `JSESSIONID` đã hết hạn. Tomcat không thể dùng ID cũ để khôi phục phiên nếu Manager không có session tương ứng; servlet chỉ nhận session mới khi chủ động tạo lại.

## 5. Session identifier, cookie và session tracking

Với HTTP session dựa trên cookie, Tomcat thường phát:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<random-opaque-id>; Path=/catalog; Secure; HttpOnly; SameSite=Lax
```

Header trên là **minh họa** khi các thuộc tính tương ứng đã được cấu hình; không có nghĩa mọi Tomcat mặc định đều phát chính xác chuỗi đó. Browser gửi cookie ở request sau nếu domain, path, scheme và chính sách SameSite cho phép.

| Thuộc tính cookie | Mục đích |
|---|---|
| `Name` (thường `JSESSIONID`) | Tên cookie mà Context dùng để nhận session ID |
| `Path` | Giới hạn URL path được phép gửi cookie; thường theo Context path |
| `Domain` | Giới hạn host/domain; nên giữ phạm vi hẹp nếu không cần chia sẻ |
| `Secure` | Chỉ gửi cookie qua kết nối bảo mật theo quy tắc browser |
| `HttpOnly` | Ngăn JavaScript đọc cookie qua `document.cookie` |
| `SameSite=Lax/Strict/None` | Giới hạn gửi cookie trong các ngữ cảnh cross-site |
| `Max-Age/Expires` | Vòng đời cookie phía browser, khác với session timeout phía server |

`HttpOnly` giảm nguy cơ JavaScript lấy ID từ cookie, **không** ngăn XSS gửi request dưới phiên đã đăng nhập. `Secure` cần HTTPS thực sự từ browser tới TLS endpoint. `SameSite` hỗ trợ chống CSRF nhưng không thay thế CSRF token, kiểm tra Origin/Referer theo chính sách hoặc các kiểm soát bổ sung.

### 5.1. Cấu hình trong web.xml

```xml
<session-config>
    <session-timeout>20</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Ví dụ này thường đặt trong `WEB-INF/web.xml`, bên trong phần tử `web-app` có schema Servlet phù hợp. Chọn tracking mode `COOKIE` nghĩa là ứng dụng không dùng URL rewriting như kênh tracking session. `secure=true` yêu cầu trình duyệt truy cập qua HTTPS; nếu lab chỉ dùng HTTP thường, cookie có thể không quay lại và gây cảm giác “mất phiên”.

### 5.2. SameSite trong Tomcat

Tomcat hỗ trợ cấu hình SameSite qua `CookieProcessor` ở cấp Context:

```xml
<Context>
    <CookieProcessor sameSiteCookies="lax" />
</Context>
```

`SameSite=Lax` thường phù hợp với nhiều ứng dụng web; `Strict` hạn chế hơn và có thể ảnh hưởng các luồng điều hướng từ site khác. `SameSite=None` được dùng cho một số tình huống cross-site hợp lệ nhưng browser hiện đại thường yêu cầu cookie có `Secure`. Cần đánh giá SSO, iframe, OAuth redirect, CSRF và chính sách browser trước khi đổi.

Trong Context của Tomcat còn có các thuộc tính như `sessionCookieName`, `sessionCookiePath` và `sessionCookieDomain`. Nếu chúng được đặt, chúng có thể ghi đè cấu hình cookie trong ứng dụng. Không tùy tiện đặt path thành `/` cho mọi ứng dụng: hai Context cùng tên cookie có thể gây va chạm ID và lẫn hành vi tracking, dù bộ dữ liệu session phía server vẫn được quản lý riêng.

### 5.3. URL rewriting và `;jsessionid=...`

Nếu không có cookie và ứng dụng/container cho phép URL-based tracking, mã session có thể xuất hiện trong URL:

```text
/catalog/items;jsessionid=<opaque-session-id>
```

Servlet API có `response.encodeURL(url)` và `response.encodeRedirectURL(url)` để chèn ID khi cần. Tuy nhiên, ID trên URL dễ bị ghi vào access log, history, bookmark, telemetry hoặc chuyển tiếp qua Referer, làm tăng nguy cơ lộ phiên. Với ứng dụng web production hiện đại, nên ưu tiên cookie HTTPS và giới hạn tracking mode `COOKIE` nếu không cần hỗ trợ môi trường từ chối cookie.

Không bao giờ tự ghép `JSESSIONID` vào query parameter hoặc xây session tracking tùy ý. Nếu bắt buộc dùng URL rewriting vì yêu cầu tương thích, phải đánh giá đầy đủ các kênh lộ dữ liệu và cơ chế bảo vệ.

## 6. Session fixation và thay đổi ID sau xác thực

**Session fixation** xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một ID đã biết trước khi đăng nhập. Nếu ứng dụng giữ nguyên ID đó sau khi xác thực, kẻ tấn công có thể thử sử dụng ID tương tự để chiếm phiên.

Khi xác thực thành công, nên **xoay session ID** bằng `HttpServletRequest.changeSessionId()` (Servlet 3.1+). Phương thức này thay ID của session đang tồn tại mà không cần tự sao chép toàn bộ attribute.

```java
// Chỉ chạy sau khi dịch vụ xác thực thực sự xác minh thông tin đăng nhập.
HttpSession session = request.getSession(true);
request.changeSessionId();
session.setAttribute("authenticatedUserId", verifiedUserId);
```

`verifiedUserId` trong ví dụ là ID đã được **dịch vụ xác thực đáng tin cậy** trả về, không phải chuỗi do client tự khai. Đây là snippet minh họa bước xử lý sau authentication; một luồng login thực tế cần kiểm tra mật khẩu hoặc phương thức SSO, MFA/rate limiting tùy chính sách, session authorization, CSRF và audit. Không dùng mẫu này như một hệ thống đăng nhập hoàn chỉnh.

Tomcat cũng có thể tích hợp xác thực do container quản lý. Với form authentication/SSO framework, kiểm tra cơ chế thay ID đã được framework/container thực hiện để tránh logic xung đột. Khi nâng quyền (privilege elevation), đổi mật khẩu hoặc có sự kiện bảo mật quan trọng, nên xem xét xoay ID hoặc buộc tái xác thực theo yêu cầu hệ thống.

**Session ID không phải định danh người dùng:** không dùng nó làm khóa lâu dài của đơn hàng, lịch sử giao dịch hoặc dữ liệu cần tồn tại sau logout. Dùng user ID/tenant ID đã được xác thực tại tầng nghiệp vụ.

## 7. Đặt dữ liệu gì trong HttpSession?

`HttpSession.setAttribute()` nhận `Object`, nhưng việc cho phép lưu một object bất kỳ không có nghĩa mọi object đều phù hợp. Hãy lưu dữ liệu vừa đủ, dễ kiểm soát, có vòng đời rõ ràng:

| Nên cân nhắc | Nên tránh | Vì sao |
|---|---|---|
| User ID đã xác thực, locale, mã bước trong wizard | Mật khẩu, refresh token dạng rõ, private key | Thông tin nhạy cảm dễ rò rỉ qua memory/dump/persistence |
| ID giỏ hàng thay vì toàn bộ dữ liệu | Kết nối JDBC, EntityManager, HTTP client, stream | Resource không serializable, khó cleanup và có vòng đời riêng |
| DTO nhỏ và immutable khi thực sự cần | Hibernate entity graph rất lớn, cache toàn bộ dữ liệu | Tăng heap, chi phí serialization/replication và rủi ro stale data |
| Trạng thái giao diện ngắn hạn | File upload lớn, byte array khổng lồ | Session memory phụ thuộc số người dùng đồng thời |
| Khóa tham chiếu tới database | Object singleton chứa thread/pool | Dễ giữ tham chiếu qua reload và gây classloader leak |

Ví dụ:

```java
session.setAttribute("userId", authenticatedUserId);
session.setAttribute("preferredLanguage", "vi");

String userId = (String) session.getAttribute("userId");
session.removeAttribute("preferredLanguage");
```

Không lưu vào `HttpSession` dữ liệu mà client có thể tự sửa rồi coi như đáng tin. Hãy lấy quyền truy cập và tenant từ security context đã xác thực; ở mỗi thao tác quan trọng, kiểm tra quyền với resource thực tế. Dữ liệu trong session cũng có thể **cũ** khi quyền hoặc trạng thái tài khoản thay đổi ở database.

### 7.1. Serializable và tính tương thích

Trong một instance dùng session thuần RAM, Tomcat có thể giữ reference tới object. Nhưng khi persistence, replication hoặc migration session được bật, attribute thường cần có khả năng **serialization** theo yêu cầu của Manager. Các kiểu dữ liệu tùy chỉnh nên có chiến lược versioning và tương thích khi deploy:

```java
import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() { return cartId; }
    public int getItemCount() { return itemCount; }
}
```

Không phải cứ thêm `implements Serializable` là an toàn: mọi trường được serialize phải phù hợp, thay đổi schema giữa các phiên bản ứng dụng có thể khiến deserialize thất bại và dữ liệu lưu từ nguồn không tin cậy có thể gây rủi ro bảo mật. Tối ưu hơn thường là lưu `cartId` rồi đọc trạng thái chính thức từ database/Redis theo yêu cầu.

### 7.2. Tránh dữ liệu bí mật và dữ liệu cá nhân quá mức

Session store có thể bị ghi ra file, sao chép sang node khác, giữ trong heap dump hoặc ghi log khi lỗi. Giới hạn dữ liệu nhận dạng cá nhân; mã hóa/bảo vệ đường truyền và storage; kiểm soát quyền đọc/backup; áp dụng chính sách retention và hủy phiên phù hợp. Không in session ID hoặc toàn bộ attribute trong log chẩn đoán production.

## 8. Nhiều request cùng dùng một session: bài toán đồng thời

Browser có thể gửi nhiều request song song bằng nhiều tab hoặc bằng AJAX. Cả hai request có thể lấy **cùng một `HttpSession`** cùng lúc. Servlet container bảo đảm thao tác nội bộ của session attribute map ở mức container cần thiết, nhưng **không** tự bảo đảm object bạn lưu trong attribute là thread-safe hay một chuỗi read-modify-write sẽ atomic.

Ví dụ logic có race condition:

```java
Integer count = (Integer) session.getAttribute("viewCount");
int next = (count == null ? 0 : count) + 1;
session.setAttribute("viewCount", next);
```

Hai request cùng đọc `viewCount = 3` có thể cùng ghi thành 4, dù kết quả mong muốn là 5. Dùng một `AtomicInteger` lưu trong session có thể giải quyết race tại **một JVM**, nhưng nếu chỉ thay đổi nội bộ object bằng `incrementAndGet()`, cơ chế replication dựa trên thay đổi attribute có thể không biết để gửi bản cập nhật.

Các hướng xử lý:

- Với biến đếm hoặc state có giao dịch quan trọng, đặt vào database/Redis có atomic command và consistency phù hợp; session chỉ lưu khóa tham chiếu.
- Với state nhỏ, xây immutable snapshot và gọi `setAttribute()` sau khi thay đổi; vẫn cần chiến lược chống lost update khi có nhiều request đồng thời.
- Một block `synchronized(session)` có thể phối hợp các thread dùng **cùng đối tượng session trong một JVM**, nhưng không là distributed lock và không bảo đảm đúng khi failover/replication.
- Không giữ lock qua lời gọi network hoặc database lâu; dễ tăng độ trễ, deadlock và tạo điểm nghẽn cho mọi request trong một session.

Lập kế hoạch test với hai request cùng cập nhật giỏ hàng từ hai tab hoặc hai node. Không kết luận “Tomcat quản lý session nên mọi mutation tự an toàn”.

## 9. Listener và sự kiện session

Servlet API có những listener dành riêng cho vòng đời và attribute của session:

| Listener | Callback | Khi nào hữu ích |
|---|---|---|
| `HttpSessionListener` | `sessionCreated`, `sessionDestroyed` | Theo dõi số session, cleanup phụ trợ |
| `HttpSessionAttributeListener` | `attributeAdded`, `attributeRemoved`, `attributeReplaced` | Quan sát thay đổi binding |
| `HttpSessionBindingListener` | `valueBound`, `valueUnbound` trên chính object | Object cần biết khi được gắn/gỡ khỏi session |
| `HttpSessionActivationListener` | `sessionWillPassivate`, `sessionDidActivate` | Phối hợp với persistence/replication khi session passivate/activate |
| `HttpSessionIdListener` | `sessionIdChanged` | Quan sát thay đổi ID của session |

Ví dụ listener đếm creation/destruction ở cấp ứng dụng:

```java
package com.example.catalog.web;

import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicLong;

@WebListener
public final class SessionMetricsListener implements HttpSessionListener {
    private final AtomicLong created = new AtomicLong();
    private final AtomicLong destroyed = new AtomicLong();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        created.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        destroyed.incrementAndGet();
    }
}
```

Các counter này là minh họa, chỉ sống trong instance listener và không phải metric cluster chính thức. Một tiến trình crash có thể không phát callback hủy session, và session có thể được tạo ở node khác; nếu cần metric production, sử dụng JMX/Micrometer/Prometheus với định nghĩa và nhãn phù hợp. Trong listener, tránh làm I/O chậm hoặc gọi hệ thống ngoài không có timeout.

## 10. Tomcat quản lý session bằng Manager nào?

Trong Tomcat, mỗi Context có `org.apache.catalina.Manager`. Nếu không cấu hình Manager riêng, Tomcat tạo manager mặc định phù hợp cho phần lớn ứng dụng; implementation thường là `org.apache.catalina.session.StandardManager`.

```text
Tomcat Server
  |
  +-- Host
       |
       +-- Context /catalog
       |     |
       |     +-- Manager
       |           +-- session ID -> attributes
       |           +-- idle expiration
       |           +-- optional save/reload
       |
       +-- Context /admin
             |
             +-- Manager riêng
```

Hai Context có session manager riêng, dù có thể dùng cùng hostname và JVM. Nhớ rằng cookie path/name có thể gây xung đột ở browser nếu được mở rộng quá mức; tránh cố ý dùng chung `JSESSIONID` của nhiều ứng dụng như cơ chế SSO. SSO thường cần identity provider, security framework hoặc cơ chế container có hợp đồng rõ ràng.

### 10.1. StandardManager: hoạt động trong bộ nhớ, có persistence tùy chọn

`StandardManager` lưu các session active trong RAM. Nó có cơ chế lưu session khi dừng/reload **bình thường** nếu cấu hình `pathname` khác rỗng; điều này không có nghĩa mọi ứng dụng tự động có session persistence.

Ví dụ một Context chọn lưu session khi restart bằng Java serialization:

```xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             pathname="SESSIONS.ser" />
</Context>
```

Đường dẫn tương đối được giải quyết theo vùng làm việc của Context. Bảo vệ file session như dữ liệu nhạy cảm và giới hạn quyền truy cập. Các session được khôi phục chỉ khi chưa hết hạn và attribute có thể deserialize. Một restart bất thường, crash hay `kill -9` không bảo đảm `StandardManager` kịp lưu state.

Nếu không muốn lưu session qua restart, có thể cấu hình `pathname=""` trong Manager, tùy phiên bản và cách cấu hình Context. Tài liệu Tomcat 10.1/11 mô tả `pathname` mặc định là `null`, tức không tự lưu session khi không cấu hình đường dẫn. **Không suy ra behavior từ bản cài đặt khác; hãy xác minh Context hiện có, log và tài liệu chính xác của phiên bản đích.**

### 10.2. Giới hạn active session

Tomcat Manager có thuộc tính `maxActiveSessions` để giới hạn số session đang active trong một Context. Giá trị `-1` trong tài liệu Tomcat 10.1 nghĩa là không đặt giới hạn số session ở cấp manager. Giá trị không giới hạn không đồng nghĩa máy có đủ RAM.

```xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="5000"
             pathname="" />
</Context>
```

Đây là **giá trị lab**, không phải khuyến nghị mặc định. Nếu chạm giới hạn, ứng dụng có thể không tạo thêm session mới, dẫn tới lỗi hoặc chức năng bị gián đoạn. Chọn ngưỡng dựa trên dữ liệu tải, footprint/session và chính sách bảo vệ dịch vụ.

### 10.3. PersistentManager và session store

`PersistentManager` có thể lưu hoặc swap session ít hoạt động sang `Store` phù hợp (file hoặc cơ sở dữ liệu theo implementation), giúp giảm số session giữ trong RAM và hỗ trợ một số kịch bản persistence. Cấu hình phức tạp hơn StandardManager và có giới hạn về serialization, tính nhất quán và hiệu năng.

```text
Context
  |
  +-- PersistentManager
          |
          +-- Active sessions in memory
          |
          +-- Store
                +-- File-based / database-backed store
```

Theo tài liệu Tomcat 10.1, `PersistentManager` cần `Store` được khai báo và có điều kiện activity checking để xử lý swap session đúng. Không tự chọn một `FileStore` cho production chỉ vì nó có thể ghi file: số lượng file, I/O, backup, tính an toàn serialization và kịch bản lỗi cần được đánh giá. Persistence không thay thế database cho dữ liệu nghiệp vụ.

## 11. Session trên nhiều node: sticky sessions, replication và external store

Trong hệ thống đặt load balancer trước nhiều Tomcat, nếu mỗi node chỉ lưu session trong RAM thì client đi sang node khác có thể không tìm thấy ID cũ:

```text
Browser -- JSESSIONID=S1 --> Load Balancer
                                  |
                         +--------+--------+
                         |                 |
                         v                 v
                      Tomcat A          Tomcat B
                      Manager A         Manager B
                      S1 tồn tại        S1 không tồn tại
```

Các cách tiếp cận chính:

| Cách | Ưu điểm | Hạn chế |
|---|---|---|
| Sticky session/affinity | Dễ triển khai, request thường quay lại cùng node | Khi node chết, dữ liệu session trên node đó có thể mất |
| Tomcat session replication | Cho phép failover nếu đồng bộ/replication hoạt động | Overhead mạng, serialization, đồng bộ và cấu hình cluster |
| Persistent/distributed session store | Tách state khỏi một JVM; có thể phục vụ nhiều node | Cần thiết kế timeout, atomic update, HA, consistency và version dữ liệu |
| Stateless authentication cho API phù hợp | Giảm phụ thuộc vào session RAM | Thu hồi token, rotation, bảo mật và trạng thái nghiệp vụ vẫn cần giải pháp riêng |

Tomcat có `DeltaManager` (replicate delta sang các thành viên cluster) và `BackupManager` (replicate sang một node backup phù hợp). `DeltaManager` dễ triển khai ở cluster nhỏ nhưng tăng lưu lượng theo số node; tài liệu Tomcat lưu ý không nên mặc định dùng all-to-all cho cluster lớn. Thường cần đánh dấu ứng dụng `<distributable/>`, cấu hình Cluster, load balancer và kiểm thử failover đầy đủ.

```xml
<!-- Ví dụ khai báo trong WEB-INF/web.xml cho ứng dụng phân tán -->
<distributable/>
```

`<distributable/>` **không tự động bật cluster**; đây là tín hiệu metadata của ứng dụng cho biết session có thể phân phối theo quy tắc Servlet. Tomcat vẫn cần Manager/Cluster thực tế, các node có ứng dụng tương thích, khả năng serialize attribute và cấu hình mạng/route.

Trong một số cách triển khai replication của Tomcat, delta được phát hiện khi gọi `setAttribute()` hoặc `removeAttribute()`. Thay đổi field bên trong một object mutable mà không rebind attribute có thể không được gửi như mong muốn. Đừng coi `HttpSession` là distributed database: cần test tính đồng nhất của cart/account state và xử lý khi node mất kết nối giữa chừng.

## 12. Tương quan với session authentication, CSRF và browser

Khi login dùng cookie, browser tự đính kèm cookie cho các request phù hợp. Điều đó thuận tiện, nhưng là nguyên nhân dẫn đến rủi ro CSRF nếu một trang bên ngoài có thể khiến browser gửi request thay đổi trạng thái.

Những nguyên tắc chính:

1. Dùng HTTPS cho toàn bộ luồng đăng nhập; đánh dấu cookie `Secure`, `HttpOnly` và chọn `SameSite` theo luồng thật.
2. Thay ID khi xác thực hoặc nâng quyền; hủy session hoặc security context đúng cách khi logout.
3. Dùng CSRF token hoặc biện pháp tương đương cho operation thay đổi trạng thái khi xác thực dựa trên cookie; không chỉ dựa vào `SameSite` hay CORS.
4. Kiểm tra authorization cho từng resource; một session hợp lệ không có nghĩa user có quyền đối với mọi ID trong URL.
5. Chọn idle timeout phù hợp và, với ứng dụng nhạy cảm, thêm absolute timeout/re-authentication.
6. Không truyền session ID qua URL, analytics, log, query string hay hệ thống theo dõi lỗi.
7. Không tin tưởng cookie name, user ID trong request header hoặc client-side storage như bằng chứng xác thực nếu chưa được kiểm tra.

Session cookie thường là **session cookie phía browser** (không đặt Max-Age cố định), nhưng browser có thể khôi phục tab/session sau restart tùy cấu hình. Vì vậy, “đóng trình duyệt” không được coi là cách logout chắc chắn; server phải có cơ chế invalidate và thời hạn phiên.

## 13. Quan sát và tối ưu session trong production

Các MBean Manager của Tomcat, metric ứng dụng và log cho phép quan sát sức khỏe session. Tên ObjectName/JMX attribute chi tiết phụ thuộc phiên bản và Context, nhưng các chỉ số thường quan trọng là:

- `activeSessions`: số session hiện còn active.
- `sessionCounter`: tổng session được tạo theo bộ đếm manager.
- `expiredSessions`: số session hết hạn theo thống kê manager.
- `rejectedSessions`: số lần từ chối tạo mới khi chạm giới hạn.
- `maxActive` và `maxActiveSessions`: đỉnh session từng thấy và giới hạn cấu hình.
- Heap, GC pause, thời gian serialize/deserialize, kích thước payload replication nếu sử dụng cluster.
- Số request có cookie không hợp lệ, login/logout rate và lỗi 401/403 theo cách tổng hợp không làm lộ ID.

Không dùng số session làm số user online tuyệt đối: một user có thể có nhiều session, một session có thể thuộc user ẩn danh, và cluster có thể đếm nhiều bản sao. Nếu phải ước lượng active user, cần định nghĩa metric nghiệp vụ rõ ràng thay vì suy từ `HttpSession`.

### 13.1. Dự toán footprint

Giả sử một session giữ khoảng 8 KiB dữ liệu trung bình và có 30.000 session:

```text
30.000 × 8 KiB ≈ 234 MiB (chỉ phần dữ liệu ước lượng)
```

Đây chỉ là **ví dụ số học**. Thực tế còn overhead của object graph, hashmap, session manager, string, reference, cache, GC và framework; heap thực tế có thể cao hơn nhiều. Nếu cluster có nhiều bản sao, tổng bộ nhớ toàn hệ thống tăng tương ứng. Cần đo heap histogram/heap dump hoặc profiler trên staging với tải gần thực tế.

### 13.2. Cần log gì?

Nên log các sự kiện tổng hợp: session created/expired/invalidation reason, lỗi serialization, manager startup/shutdown, cluster member join/leave và metric latency. Nếu cần liên kết request, dùng correlation ID độc lập; tránh log nguyên `JSESSIONID` hoặc raw `Cookie` header. Trước khi bật heap dump hoặc full debug log, xem xét chính sách bảo vệ dữ liệu vì session attribute có thể chứa thông tin người dùng.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| F5 là “mất đăng nhập” | Client không gửi cookie vì `Secure`/HTTP, domain/path sai, SameSite hoặc proxy | Xem `Set-Cookie` và `Cookie` qua DevTools; xác minh HTTPS/host/context path |
| Mỗi request có session ID mới | Gọi `getSession(true)` liên tục khi cookie bị từ chối/không quay lại | Dùng `getSession(false)` ở endpoint chỉ đọc và kiểm tra cookie tracking |
| Logout rồi vẫn truy cập được | Security context/token khác chưa bị thu hồi hoặc cache response | Kiểm tra invalidate, token revocation, session store và `Cache-Control` |
| Session mất khi restart | Chỉ có in-memory StandardManager, persistence không bật hoặc save/load lỗi | Kiểm tra Context Manager, `pathname`, log startup/shutdown |
| Session biến mất khi chuyển node | Không có sticky session/replication hoặc cluster state chưa đồng bộ | Kiểm tra affinity, cluster manager, deployment symmetry và failover |
| Serialization thất bại | Attribute không `Serializable`, class thay đổi giữa bản deploy hoặc cấu hình filter serialize | Tìm root cause trong log và kiểm tra class version của object |
| Giỏ hàng bị ghi đè | Concurrent request có read-modify-write race | Test nhiều tab/node, dùng transaction/atomic store |
| Heap tăng theo số phiên | Attribute lớn, không có timeout phù hợp hoặc session bị tạo cho crawler | Đo active sessions, heap retained size, tỷ lệ create/expire |
| Cookie bị va chạm giữa hai ứng dụng | Cùng tên cookie và path quá rộng như `/` | Kiểm tra Cookie name/path/domain của từng Context |
| Session ID vẫn giữ sau login | Không rotate ID khi thay đổi trạng thái xác thực | Kiểm tra framework/container và `changeSessionId()` |
| Người dùng bị yêu cầu login lại ngẫu nhiên | Idle timeout, node restart, failover không có state, lỗi clock/replication | Ghép timestamp, node ID, Manager stats và request trace |

### 14.1. Quy trình điều tra có hệ thống

1. Xác định URL, Context path, browser và node Tomcat phục vụ request.
2. Trong DevTools, xác minh response có `Set-Cookie` đúng và request sau có gửi cookie trở lại không; tuyệt đối không chia sẻ raw cookie trong ticket.
3. Kiểm tra session ID do client gửi có hợp lệ bằng API hoặc log nội bộ đã ẩn thông tin, tránh in ID ra ngoài.
4. Kiểm tra `getSession(false)` có trả `null` không; xác minh endpoint không chủ động tạo session ngoài ý muốn.
5. So sánh timeout trong `web.xml`, giá trị đặt bằng API và thời điểm request cuối cùng.
6. Kiểm tra loại Manager, cấu hình persistence/cluster và log startup/shutdown/reload.
7. Nếu lỗi khi multi-node, tái hiện có/không có affinity và kiểm tra dữ liệu session có được replicate hoặc lưu ngoài không.
8. Nếu lỗi bộ nhớ, đo kích thước attribute graph và số lượng session, không chỉ tăng heap hoặc tăng timeout.
9. Sửa đúng tầng: cookie, API, Manager, load balancer, storage hoặc code concurrent; kiểm thử lại và có rollback.

## 15. Bài thực hành: xác minh session cookie và timeout

Trong môi trường lab, deploy `LanguagePreferenceServlet` ở mục 3 trong ứng dụng có Context path `/catalog`. Dùng cùng cookie jar để mô phỏng browser:

```bash
# GET chưa có cookie: dùng giá trị mặc định, không tạo session mới.
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/catalog/preferences/language

# POST lưu lựa chọn: tạo session, kiểm tra Set-Cookie.
curl -i -c cookies.txt -b cookies.txt \
  -d 'language=en' \
  http://localhost:8080/catalog/preferences/language

# GET có cookie: giá trị phải là en nếu session còn hợp lệ.
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/catalog/preferences/language
```

**Lưu ý bảo mật:** `cookies.txt` chứa session ID thực; chỉ tạo trong thư mục lab không chia sẻ, không commit vào Git và xóa đúng cách khi kết thúc thử nghiệm. Với cấu hình `secure=true`, cần dùng HTTPS tương ứng; bài thực hành HTTP thuần chỉ phù hợp nếu lab cố ý không bật `Secure`.

Thực hiện tiếp:

1. Đặt `<session-timeout>1</session-timeout>` trong `web.xml`, chờ hơn một phút không gửi request gắn với session rồi xác minh GET quay về `vi`. Thời gian expire có thể trễ do background sweep.
2. Thử gọi hai POST đồng thời để thảo luận lost update nếu attribute là object mutable.
3. Kiểm tra `HttpOnly`, `Secure`, `SameSite` và `Path` của cookie trong browser DevTools.
4. Đặt một endpoint logout lab gọi `invalidate()`; xác minh request sau không còn attribute cũ.
5. Trong staging, thử restart Context với StandardManager không persistence và so sánh với cấu hình `pathname`; ghi lại thay đổi và log.
6. Nếu có hai node, thử chuyển route sau khi tạo session, kiểm tra kết quả khi không sticky và khi có giải pháp replication/store phù hợp.

## 16. Checklist thiết kế session cho production

- [ ] Chỉ tạo session khi thực sự cần; endpoint public/health check dùng `getSession(false)`.
- [ ] Không dùng session ID làm user ID, token nghiệp vụ hoặc khóa dữ liệu lâu dài.
- [ ] Cookie có HTTPS, `Secure`, `HttpOnly`, `Path`/`Domain` hẹp và `SameSite` được đánh giá theo luồng thực tế.
- [ ] Không dùng URL-based session tracking trừ khi có yêu cầu tương thích đã chấp nhận rủi ro.
- [ ] Xoay session ID sau authentication/privilege change; logout invalidate đúng phía server và token liên quan.
- [ ] Có CSRF protection cho thao tác thay đổi trạng thái sử dụng cookie authentication.
- [ ] Chỉ lưu attribute nhỏ, cần thiết; không lưu password, key, stream, JDBC connection hay object graph lớn.
- [ ] Có thiết kế concurrency và consistency; không dựa vào `HttpSession` làm kho giao dịch.
- [ ] Idle timeout và absolute/session re-authentication policy phù hợp yêu cầu bảo mật.
- [ ] Đã xác định Manager đang dùng và hành vi khi reload/restart/crash.
- [ ] Nếu chạy nhiều node, đã kiểm thử sticky/replication/external store và failover.
- [ ] Theo dõi active/expired/rejected sessions, heap/GC và lỗi persistence/serialization.
- [ ] Không log cookie/session ID hoặc dump session attributes ra nơi truy cập rộng.
- [ ] Có thử nghiệm browser cookie, logout, timeout, concurrent tabs, restart và failover.

## 17. Tổng kết

- `HttpSession` là **state phía server theo Context**, còn `JSESSIONID` thường chỉ là khóa để client yêu cầu lấy lại state.
- `getSession()` có thể tạo session; `getSession(false)` cho phép đọc mà không tạo mới.
- Session timeout phụ thuộc **idle time** và khác vòng đời cookie browser; session có thể bị invalidate thủ công.
- Sau xác thực cần xử lý session fixation, cookie security, CSRF và authorization; giữ session hợp lệ không tự động chứng minh có quyền thao tác.
- Attribute trong session không mặc nhiên thread-safe, serializable hoặc replicate đúng khi thay đổi object tại chỗ.
- Manager mặc định của Tomcat chủ yếu phục vụ state trong RAM; persistence và cluster cần cấu hình/kiểm thử riêng.
- Giám sát, giới hạn kích thước state và phân biệt mất cookie với mất dữ liệu trên server là chìa khóa xử lý sự cố production.

## Tài liệu tham khảo

- [Jakarta Servlet 6.0 — HttpSession API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html)
- [Apache Tomcat 10.1 — Manager Component](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html)
- [Apache Tomcat 11 — Manager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 10.1 — Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html)
- [Apache Tomcat 10.1 — Cookie Processor](https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html)
- [Apache Tomcat 10.1 — Clustering / Session Replication How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html)

Khi xem `HttpSession` là một cơ chế **quản lý state tạm thời có giới hạn**, thay vì kho dữ liệu hoặc bản thân danh tính người dùng, bạn có thể thiết kế trải nghiệm nhất quán cho nhiều request đồng thời và vận hành Tomcat an toàn hơn qua restart, deploy và failover.
