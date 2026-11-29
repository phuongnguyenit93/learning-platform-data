# Xác thực, phân quyền và kiểm tra nguồn kết nối

WebSocket cho phép trình duyệt hoặc ứng dụng client thiết lập một kênh hai chiều lâu dài với Apache Tomcat. Sau bước **HTTP handshake**, kết nối có thể tồn tại nhiều phút hoặc nhiều giờ và truyền các thông điệp liên tiếp mà không đi qua quy trình xác thực HTTP truyền thống ở mỗi message. Đây là lợi ích về độ trễ, nhưng cũng tạo ra những rủi ro rõ rệt: người không được phép kết nối, website độc hại lợi dụng cookie của người dùng, hoặc một client đã đăng nhập cố đăng ký nhận dữ liệu của tenant khác.

Để bảo vệ WebSocket, cần phân biệt **ba lớp kiểm soát**:

1. **Xác thực (authentication):** ai đang thiết lập kết nối và bằng chứng danh tính nào được chấp nhận?
2. **Phân quyền (authorization):** danh tính đó được phép kết nối tới endpoint nào, gửi command nào và nhận dữ liệu của resource/tenant nào?
3. **Kiểm tra nguồn kết nối (Origin validation):** một trang web từ origin nào được phép yêu cầu browser mở WebSocket đến server? Đây là lớp chống *Cross-Site WebSocket Hijacking* (CSWSH), **không phải** bằng chứng danh tính.

Bài học đi từ HTTP Upgrade tới Jakarta WebSocket API trên Tomcat, chiến lược cookie/token/mTLS, kiểm tra Origin, thực thi quyền ở từng message và cách kiểm thử bảo mật trong production.

## 1. WebSocket bắt đầu bằng HTTP handshake

Với trường hợp phổ biến qua HTTP/1.1, browser gửi request đề nghị nâng cấp kết nối:

~~~http
GET /shop/ws/private/events HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://shop.example.com
Cookie: JSESSIONID=example-session-id
~~~

Nếu các điều kiện hợp lệ, server có thể trả:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Các giá trị ví dụ lấy theo định dạng handshake; chúng không phải credential dùng thật. `Sec-WebSocket-Key` là nonce phục vụ handshake, **không phải token xác thực**. `Sec-WebSocket-Accept` chứng minh server đã xử lý nonce theo giao thức, **không chứng minh client được phép truy cập dữ liệu nghiệp vụ**.

Luồng tổng thể:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant T as Tomcat
    participant S as Security/Identity
    participant E as Jakarta WebSocket Endpoint

    B->>P: HTTPS/WSS handshake + Cookie + Origin
    P->>T: Chuyển request tới backend đã giới hạn
    T->>S: Xác thực và kiểm tra quyền mở endpoint
    S-->>T: Chấp nhận hoặc từ chối
    T->>T: Kiểm tra Origin và WebSocket handshake
    alt Bị từ chối trước upgrade
        T-->>B: HTTP 401/403 hoặc lỗi phù hợp
    else Được phép upgrade
        T-->>B: HTTP 101 Switching Protocols
        T->>E: @OnOpen / Session
        B->>E: Message subscribe/publish
        E->>S: Kiểm tra quyền của hành động và resource
        S-->>E: Cho phép hoặc từ chối
        E-->>B: Message được phép hoặc close policy
    end
~~~

Sơ đồ mô tả mục tiêu bảo vệ; thứ tự thực thi cụ thể của security filter, container authentication, WebSocket filter và Configurator cần được kiểm chứng trên phiên bản Tomcat/framework đang chạy.

**Điểm phân biệt quan trọng:** từ chối **trước khi gửi HTTP 101** ngăn kết nối WebSocket hình thành. Nếu chỉ đóng kết nối trong `@OnOpen`, bước upgrade đã thành công; lúc đó server gửi WebSocket close frame (ví dụ close code 1008) chứ không còn là HTTP 401/403.

## 2. Xác thực, phân quyền và Origin giải quyết các câu hỏi khác nhau

| Lớp | Câu hỏi | Ví dụ kiểm tra | Không thay thế được |
|---|---|---|---|
| Authentication | Client là ai? | Session cookie hợp lệ, principal, access token, client certificate | Không tự nói user được xem đơn hàng nào |
| Authorization | Danh tính được phép làm gì? | Quyền `VIEW_ORDER`, membership của room, tenant ownership | Không chứng minh request xuất phát từ website hợp lệ |
| Origin validation | Trang nào khởi tạo kết nối trong browser? | Allowlist `https://shop.example.com` | Không xác minh user hoặc non-browser client |
| Transport security | Kênh có được bảo vệ không? | WSS/TLS, certificate, mTLS nếu cần | Không quyết định quyền dữ liệu ứng dụng |
| Rate/size limits | Client có vượt tải cho phép không? | Số connection/user, message size, send rate | Không thay thế authentication/authorization |

Ví dụ một người dùng đăng nhập hợp lệ tại `shop.example.com` có thể vẫn **không** được quyền subscribe tới room `tenant-B`. Tương tự, một website có Origin hợp lệ không trở thành người dùng được xác thực nếu request không có credential hợp lệ.

Mô hình an toàn là **kiểm tra nhiều lớp, không chọn một kiểm tra duy nhất**.

## 3. Vì sao WebSocket cần kiểm tra Origin?

Browser thường áp dụng Same-Origin Policy đối với nhiều API như `fetch`, nhưng **WebSocket không tự chịu cùng cơ chế CORS preflight và Access-Control-Allow-Origin như một request fetch bình thường**. JavaScript trên một trang có thể cố tạo WebSocket tới một hostname khác.

Nếu server dùng cookie session để nhận diện user, browser có thể gửi cookie theo chính sách cookie đang áp dụng cho WebSocket handshake. Khi đó một trang do kẻ tấn công kiểm soát có thể tìm cách mở socket tới ứng dụng đã đăng nhập và đọc/gửi thông điệp nếu server không kiểm tra nguồn.

Ví dụ:

~~~javascript
// Đoạn mô phỏng hành vi nguy hiểm, không chạy trong production.
// Được thực thi trên trang https://attacker.invalid
const socket = new WebSocket(
  "wss://shop.example.com/shop/ws/private/events"
);
socket.onmessage = event => {
  console.log("Untrusted page received data:", event.data);
};
~~~

Nếu browser gửi cookie còn hiệu lực và server chỉ dựa vào cookie, kênh này có thể được xác thực như nạn nhân. Rủi ro gọi là **Cross-Site WebSocket Hijacking (CSWSH)**, tương tự CSRF nhưng nghiêm trọng hơn khi attacker còn có thể trao đổi dữ liệu hai chiều.

**Origin validation** giúp server nhận ra trang khởi tạo WebSocket không nằm trong danh sách nguồn đã cho phép.

## 4. Origin header có dạng nào?

Ví dụ trang HTML được mở tại:

~~~text
https://shop.example.com/orders
~~~

Khi JavaScript của trang mở:

~~~javascript
new WebSocket("wss://ws.example.com/shop/ws/private/events");
~~~

Origin thường là:

~~~http
Origin: https://shop.example.com
~~~

**Origin biểu thị origin của trang khởi tạo kết nối, không nhất thiết là hostname của WebSocket endpoint.** Nó gồm scheme, host và port nếu cần; không gồm URL path/query. Các ví dụ:

| Trang mở WebSocket | Giá trị Origin thường gặp |
|---|---|
| `https://shop.example.com/cart` | `https://shop.example.com` |
| `https://shop.example.com:8443/cart` | `https://shop.example.com:8443` |
| `https://admin.example.com/` | `https://admin.example.com` |
| `http://localhost:3000/` | `http://localhost:3000` |
| Trang có opaque origin | Có thể là `null` |
| Non-browser client | Có thể không gửi Origin hoặc tự đặt giá trị bất kỳ |

Vì Origin của trang HTTPS bắt đầu bằng `https://`, **không** so sánh Origin với chuỗi `wss://shop.example.com` theo cách máy móc.

Nếu sản phẩm phục vụ chỉ một trang web chính thức, nên cho phép **exact origin** đó thay vì mọi subdomain hoặc giá trị chứa chuỗi "example.com". Origin `https://shop.example.com.attacker.invalid` rõ ràng không tương đương `https://shop.example.com`.

## 5. Origin không phải phương thức xác thực

Browser thường kiểm soát cách JavaScript thiết lập giá trị Origin. Nhưng một client không phải browser (CLI, bot, service) có thể tự gửi:

~~~http
Origin: https://shop.example.com
~~~

Do đó:

- `Origin` là một **tín hiệu để chống browser cross-site request**, không phải chữ ký hay credential.
- Origin hợp lệ không đủ để cấp quyền kết nối.
- Client không gửi Origin có thể là non-browser hợp lệ, nhưng cũng có thể là công cụ giả mạo.
- Với endpoint **chỉ dành cho browser**, có thể yêu cầu Origin phải tồn tại và khớp allowlist.
- Với endpoint phục vụ **máy–máy**, nên xây dựng chính sách authentication riêng (mTLS, bearer token qua client hỗ trợ header...) và quyết định rõ có cần Origin hay không.

Không viết code “nếu Origin là domain của mình thì bỏ qua kiểm tra session/token”.

## 6. Kiểm tra Origin trong Jakarta WebSocket Configurator

Jakarta WebSocket API hỗ trợ `ServerEndpointConfig.Configurator.checkOrigin(String originHeaderValue)`. Có thể ghi đè để áp dụng allowlist cố định theo endpoint.

Ví dụ trên Tomcat 10.1, sử dụng namespace `jakarta.websocket`:

~~~java
package com.example.ws;

import jakarta.websocket.server.ServerEndpointConfig;
import java.util.Set;

public final class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    private static final Set<String> ALLOWED_ORIGINS = Set.of(
        "https://shop.example.com",
        "https://admin.example.com"
    );

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        // Chính sách: endpoint này chỉ dành cho browser.
        // Từ chối Origin vắng mặt, null và giá trị không có trong allowlist.
        return originHeaderValue != null
            && ALLOWED_ORIGINS.contains(originHeaderValue);
    }
}
~~~

Khi client từ một Origin khác hoặc không có Origin, Configurator trả `false` để container từ chối handshake. Mã HTTP cụ thể do Tomcat/proxy trả ra cần được quan sát thực tế; không nên phụ thuộc vào một mã lỗi duy nhất.

**Lưu ý thiết kế:**

- Allowlist trên là dữ liệu ví dụ; đưa các giá trị đã phê duyệt vào cấu hình môi trường phù hợp nếu cần.
- Exact match an toàn hơn so sánh chuỗi bằng `endsWith("example.com")` hay `contains("example.com")`.
- Phân biệt `http://` và `https://`, và port không mặc định.
- Không chấp nhận `*` cho kênh dùng cookie/credential nhạy cảm.
- Không chấp nhận `null` chỉ vì đây là giá trị có thể xuất hiện trong một số browser context.
- Khi application và WebSocket server khác domain, allowlist **origin của trang web hợp lệ**, không chỉ hostname endpoint WebSocket.
- Không lưu thông tin người dùng trong **field mutable của Configurator**: instance Configurator có thể được dùng qua nhiều kết nối.

Trên Tomcat 9 và ứng dụng Jakarta WebSocket đời cũ, import có thể là `javax.websocket.*`; Tomcat 10.1 sử dụng `jakarta.websocket.*`. Không trộn hai namespace trong cùng WAR.

## 7. Gắn Configurator với endpoint WebSocket

Ví dụ endpoint:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.security.Principal;

@ServerEndpoint(
    value = "/ws/private/events",
    configurator = AllowedOriginConfigurator.class
)
public class PrivateEventsEndpoint {

    @OnOpen
    public void onOpen(Session connection) throws IOException {
        Principal principal = connection.getUserPrincipal();

        if (principal == null) {
            // Phòng vệ bổ sung: handshake đã upgrade rồi.
            // Ưu tiên từ chối HTTP trước 101 ở lớp xác thực.
            connection.close(new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "Authentication required"
            ));
            return;
        }

        connection.setMaxIdleTimeout(120_000L);
        connection.setMaxTextMessageBufferSize(16 * 1024);
        connection.getUserProperties()
                  .put("principalName", principal.getName());
    }

    @OnMessage
    public void onMessage(String message, Session connection)
            throws IOException {
        // Demo chỉ chấp nhận một command vô hại.
        // Command nghiệp vụ cần phân quyền theo từng message.
        if (!"ping".equals(message)) {
            connection.close(new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "Unsupported command"
            ));
            return;
        }
        connection.getBasicRemote().sendText("pong");
    }
}
~~~

Ví dụ minh họa WebSocket endpoint bảo vệ hai tầng: `AllowedOriginConfigurator` kiểm tra Origin và `@OnOpen` kiểm tra có Principal. **Nó chưa cung cấp cơ chế tạo Principal.** Muốn bảo vệ hoàn chỉnh, ứng dụng phải cấu hình authentication ở HTTP handshake path (Servlet container/Realm, framework security hoặc lớp handshake được kiểm chứng). Nếu authentication không chạy trước upgrade, `getUserPrincipal()` có thể là `null` dù browser có cookie.

`connection.getUserProperties()` thuộc **WebSocket Session của kết nối hiện tại**, thích hợp hơn việc ghi dữ liệu user vào field dùng chung hoặc `ServerEndpointConfig.getUserProperties()` rồi giả định luôn có isolation mỗi handshake.

## 8. Từ chối trước HTTP 101 là ưu tiên

Nếu muốn user chưa đăng nhập nhận `401` hoặc user không đủ role nhận `403`, việc kiểm tra nên được thực hiện **trong request HTTP trước upgrade**.

Có nhiều cách tùy stack:

- **Container-managed authentication:** cấu hình Realm/login mechanism và `security-constraint` cho URL WebSocket.
- **Framework security:** bảo vệ HTTP handshake path bằng filter chain được tích hợp đúng với Tomcat WebSocket.
- **Custom handshake guard:** Filter hoặc thành phần tương đương chỉ khi đã xác nhận nó thực thi **trước khi WebSocket Upgrade được chấp nhận**.
- **API gateway:** kiểm tra danh tính ở edge, nhưng backend phải có cơ chế xác minh/kênh tin cậy và không cho client bypass.

Không mặc định rằng mọi `@WebFilter` khai báo trong WAR sẽ chặn handshake theo thứ tự mong muốn khi Tomcat hoặc framework đăng ký WebSocket filter khác. Cần kiểm chứng thực tế thứ tự filter và response cho unauthenticated/unauthorized client.

Dùng `@OnOpen` để đóng một connection không được phép là **phòng vệ bổ sung**, nhưng không thay được quyết định từ chối trước handshake.

## 9. Ví dụ giới hạn URL bằng Servlet security-constraint

Nếu ứng dụng sử dụng **container-managed authentication**, có thể bảo vệ URL WebSocket bằng deployment descriptor phù hợp với version Servlet.

Trích đoạn `WEB-INF/web.xml`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Private WebSocket</web-resource-name>
        <url-pattern>/ws/private/*</url-pattern>
    </web-resource-collection>

    <auth-constraint>
        <role-name>APP_USER</role-name>
    </auth-constraint>

    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-role>
    <role-name>APP_USER</role-name>
</security-role>
~~~

Đoạn XML chỉ có ý nghĩa bên trong cấu hình `web-app` đúng namespace/schema. Đồng thời phải có **Realm, phương thức xác thực và mapping role** phù hợp; tự thêm `security-constraint` không làm Tomcat tự biết ai là user đăng nhập.

Cần kiểm tra đường dẫn thực tế: nếu ứng dụng có context path `/shop`, pattern trong descriptor thường là `/ws/private/*`, **không** gồm tiền tố context `/shop`.

Nếu TLS được terminate tại reverse proxy, backend cần được bảo vệ và Tomcat phải nhận đúng `scheme/secure` qua cơ chế **proxy metadata có trust boundary**; nếu không `CONFIDENTIAL` có thể tạo redirect bất thường hoặc loop. Không đặt `secure=true` trên Connector HTTP có thể bị truy cập trực tiếp từ mạng không tin cậy chỉ để cho qua constraint.

## 10. Dùng cookie HttpSession để xác thực

Với ứng dụng web có đăng nhập và cookie `JSESSIONID`, luồng điển hình:

1. User đăng nhập qua HTTPS bằng cơ chế ứng dụng/framework.
2. Server tạo một phiên xác thực hợp lệ; browser giữ cookie session.
3. JavaScript mở `wss://...` tới endpoint WebSocket.
4. Browser gửi cookie nếu chính sách Domain/Path/SameSite/Secure cho phép.
5. Trước upgrade, security layer ánh xạ cookie tới danh tính server-side và role.
6. WebSocket handshake chỉ được chấp nhận nếu **authentication + authorization + Origin** đều hợp lệ.
7. Sau khi kết nối, mỗi command nhạy cảm vẫn phải được phân quyền riêng.

Không nên gọi `request.getSession()` chỉ để kiểm tra danh tính, vì thao tác này có thể tạo session mới cho client chưa đăng nhập. Nếu kiểm tra session từ HTTP handshake, dùng cách không tự tạo phiên như `getSession(false)` hoặc API tương đương của framework.

### HttpSession và WebSocket Session là hai đối tượng khác nhau

| Đối tượng | API | Vòng đời |
|---|---|---|
| HTTP session | `jakarta.servlet.http.HttpSession` | Các HTTP request của người dùng; idle timeout/container manager |
| WebSocket connection session | `jakarta.websocket.Session` | Một WebSocket connection từ khi open tới close |
| Principal | `java.security.Principal` | Danh tính được container/security layer gắn với kết nối/request |

Không dùng `Session.getId()` của WebSocket như thể đó là `JSESSIONID`. WebSocket Session ID không phải cookie session ID.

Một HttpSession có thể hết hạn hoặc bị invalidate trong khi một WebSocket đang mở. **Đừng giả định container sẽ tự đóng mọi WebSocket tương ứng ngay khi user logout.** Cần chính sách revoke/close khi đăng xuất, khi hết hạn tuyệt đối hoặc khi quyền thay đổi, đặc biệt với kênh sống lâu.

## 11. Cookie SameSite, Secure và CSWSH

Cookie authentication chỉ an toàn khi phối hợp nhiều biện pháp:

- `Secure`: cookie chỉ được browser gửi trên kết nối HTTPS/WSS phù hợp.
- `HttpOnly`: JavaScript trên trang không đọc được cookie qua `document.cookie`.
- `SameSite`: giới hạn một số tình huống gửi cookie trong cross-site context.
- Domain/Path: giảm phạm vi nơi cookie được gửi.
- Session ID rotation: đổi ID khi login thành công để giảm session fixation.
- Server-side logout: vô hiệu hóa HttpSession và credential liên quan.

Ví dụ deployment descriptor:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Chính sách `SameSite` có thể được cấu hình qua `CookieProcessor` của Tomcat hoặc framework theo phiên bản. Khi UI và WebSocket endpoint thuộc **hai origin khác nhau**, cần kiểm thử tương tác SameSite/cookie/Origin; đừng vô điều kiện chuyển cookie sang `SameSite=None` để hết lỗi kết nối.

**SameSite không thay cho Origin validation.** Hai subdomain có thể khác origin nhưng vẫn cùng site trong quy tắc cookie; một trang bị chiếm quyền trên subdomain vẫn có thể tạo rủi ro CSWSH nếu WebSocket chấp nhận mọi origin trong site.

## 12. Browser JavaScript không tùy ý đặt Authorization header

WebSocket API thông thường trong browser:

~~~javascript
const socket = new WebSocket(
    "wss://shop.example.com/shop/ws/private/events"
);

socket.addEventListener("open", () => {
    socket.send("ping");
});

socket.addEventListener("message", event => {
    console.log(event.data);
});

socket.addEventListener("close", event => {
    console.log("close code", event.code);
});
~~~

Khác `fetch`, constructor `new WebSocket(...)` **không cho JavaScript đặt các HTTP header tùy ý**, ví dụ `Authorization: Bearer ...`. Điều này ảnh hưởng thiết kế authentication:

- Ứng dụng browser thường sử dụng cookie session đã được bảo vệ.
- Non-browser client có thể chủ động gửi `Authorization` nếu thư viện client hỗ trợ.
- Có thể thiết kế **vé kết nối một lần, thời gian sống rất ngắn** do HTTPS API cấp trước khi mở WebSocket.
- Một hệ thống khác có thể gửi message xác thực đầu tiên sau upgrade, nhưng chưa được cấp quyền nhận/gửi dữ liệu trước khi xác thực hoàn tất.

Tránh nhét access token nhạy cảm vào URL query như một giải pháp mặc định: URL dễ xuất hiện trong access log, proxy logs, telemetry hoặc công cụ debug. Không lạm dụng `Sec-WebSocket-Protocol` để mang secret; header đó được thiết kế cho lựa chọn subprotocol, không phải kênh credential chung.

Nếu bắt buộc dùng vé kết nối qua URL, cần vé ngắn hạn, một lần, scope hẹp, loại bỏ khỏi log/telemetry, bảo vệ WSS và chống replay. Không dùng access token dài hạn tại đó.

## 13. Xác thực token cho non-browser client và service-to-service

Một service backend hoặc CLI có thể thiết lập WebSocket kèm credential khi thư viện hỗ trợ tùy biến handshake headers:

~~~http
GET /shop/ws/private/events HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: example-base64-nonce
Authorization: Bearer REDACTED_TOKEN
~~~

Đây là request minh họa; client thực tế phải sinh nonce hợp lệ. Security layer cần kiểm tra:

- Chữ ký/MAC token, issuer, audience và thời hạn.
- Danh tính service hoặc user và quyền theo scope.
- Thu hồi/rotation và cách xử lý token hết hạn trên kết nối dài.
- Quota, rate limit, số connection đồng thời.
- TLS certificate server và policy mạng.

Một token hợp lệ lúc handshake không đồng nghĩa mãi mãi còn hợp lệ. Với kênh sống nhiều giờ, phải có chính sách re-authentication, absolute lifetime, revoke hoặc tái kiểm tra quyền theo thời gian. Không chỉ dựa vào `exp` lúc mở socket rồi để connection tồn tại vô hạn.

## 14. Mutual TLS khi cần xác thực thiết bị hoặc dịch vụ

Với hệ thống nội bộ hoặc giao tiếp service-to-service, **mTLS** có thể xác thực client bằng chứng thư ngay trong TLS handshake.

~~~text
Service A -- WSS + client certificate --> TLS endpoint
                                         |
                                         v
                              Xác minh CA/cert/identity
                                         |
                                         v
                              Tomcat WebSocket endpoint
~~~

Nếu Tomcat trực tiếp xử lý TLS/mTLS, danh tính client có thể được cung cấp qua các API/attribute tương ứng của Servlet/container, tùy cấu hình. Nếu TLS terminate tại reverse proxy:

- Proxy phải xác minh client certificate.
- Backend chỉ chấp nhận kết nối từ proxy đáng tin cậy.
- Nếu chuyển metadata certificate/principal vào header, proxy phải **xóa header do client gửi** và phát hành metadata đã được xác minh.
- Backend không tin trực tiếp `X-Client-Cert` hoặc `X-User` từ Internet.
- Ứng dụng vẫn cần ánh xạ chứng thư tới user/service account và role/tenant cụ thể.

mTLS mạnh ở tầng nhận diện service/client nhưng không quyết định endpoint đó có quyền subscribe room của tenant nào.

## 15. Phân quyền phải xảy ra trước và sau Upgrade

Cần hai loại authorization:

**Quyền mở endpoint:** user có được phép mở `/ws/private/events` không? Đây là kiểm tra tại HTTP handshake qua security layer phù hợp; ví dụ role `APP_USER`.

**Quyền trên dữ liệu và command:** sau khi mở socket, user có được phép `SUBSCRIBE order:123` hoặc `SEND room:tenant-B` không? Đây là quyết định trong handler/backend cho từng hành động và resource.

Ví dụ bảng chính sách:

| Hành động | Kiểm tra cần thiết |
|---|---|
| Mở endpoint private | Authentication, quyền truy cập endpoint, Origin allowlist |
| Subscribe room của một user | Đúng user ID hoặc membership được server xác minh |
| Subscribe room của tenant | Membership tenant hiện tại, role và quyền xem topic |
| Gửi thông điệp cho user khác | Quyền gửi, anti-spam và kiểm tra người nhận |
| Sửa trạng thái đơn hàng | Quyền trên đơn hàng, validation dữ liệu, transaction/idempotency |
| Nhận thông báo quản trị | Admin role, scope phù hợp và channel audit |
| Thay đổi subscription đang hoạt động | Reauthorize, không tin membership client cũ |

Không dùng `roomId`, `tenantId`, `userId` do browser gửi như bằng chứng quyền sở hữu. Đây chỉ là **resource identifier** cần được tra cứu và kiểm tra với principal.

## 16. Mẫu xử lý command theo quyền resource

Ví dụ pseudocode cho message `SUBSCRIBE` với payload JSON:

~~~text
onWebSocketMessage(connection, rawMessage):
    user = getAuthenticatedUser(connection)
    if user is null or user is revoked:
        close(connection, policy_violation)
        return

    command = parseAndValidate(rawMessage)

    if command.type == "SUBSCRIBE":
        resource = loadResource(command.resourceId)

        if resource is null:
            sendGenericNotFound(connection)
            return

        if !authorizationService.canView(user, resource):
            sendGenericForbidden(connection)
            return

        subscribe(connection, resource.channelId)
        sendAck(connection, command.requestId)
        return

    if command.type == "UPDATE":
        if !authorizationService.canUpdate(user, command.resourceId):
            sendGenericForbidden(connection)
            return

        updateInTransactionWithIdempotency(command)
        sendAck(connection, command.requestId)
        return

    close(connection, unsupported_command)
~~~

Đây là **pseudocode**, không phải mã Java chạy trực tiếp. Những quyết định `canView` và `canUpdate` phải được thực hiện server-side dựa trên identity đã xác thực và dữ liệu hiện tại, không phải cờ `isAdmin` hoặc `owner` do client gửi.

Nếu một kết nối có thể chuyển từ tenant A sang tenant B, phải reauthorize subscription. Khi quyền bị thu hồi, nên chủ động hủy subscription và ngừng gửi sự kiện tương ứng.

## 17. Ngăn rò rỉ dữ liệu khi broadcast và subscribe

Một lỗi thường gặp là endpoint có bảo vệ đăng nhập nhưng sau đó broadcast mọi message tới mọi kết nối:

~~~text
User A -> subscribe("orders")
User B -> subscribe("orders")
Server -> broadcast(Order A) tới cả A và B
~~~

Nếu `orders` chứa thông tin của nhiều tenant hoặc user, mô hình này rò rỉ dữ liệu. Cần:

- Thiết kế channel theo **user/tenant/resource**.
- Gắn membership vào principal thực, không theo chuỗi client tự khai báo.
- Kiểm tra quyền ngay lúc subscribe và khi quyền thay đổi.
- Kiểm soát quyền của publisher đối với từng resource.
- Không phát nội dung nhạy cảm vào topic dùng chung công khai.
- Dọn subscription khi connection đóng, session hết hạn hoặc user bị revoke.
- Bảo vệ log/metrics để không ghi nội dung thông điệp bí mật.

Với scale nhiều Tomcat instance, broker/pubsub bên ngoài có thể phân phối event, nhưng broker cũng phải có ACL và message routing đúng tenant. Không coi việc gửi từ một worker đáng tin là bằng chứng tất cả subscribers đều được phép đọc.

## 18. Quyền thay đổi trong lúc WebSocket còn mở

Một WebSocket có thể sống lâu hơn HttpSession hoặc access token dùng để thiết lập nó. Trong thời gian đó:

- User có thể logout.
- Session ở backend có thể hết hạn.
- Admin có thể thu hồi quyền xem một dự án.
- User có thể bị loại khỏi room/tenant.
- Token có thể bị revoke.
- Kết nối có thể chuyển qua failover sau reconnect.

Vì vậy cần một chính sách phiên cho WebSocket:

| Cơ chế | Mục đích |
|---|---|
| Absolute connection lifetime | Buộc reconnect/re-authentication sau một khoảng thời gian |
| Periodic identity check | Phát hiện credential hết hạn hoặc tài khoản bị khóa |
| Per-command authorization | Không dùng quyền mở connection thay cho quyền nghiệp vụ |
| Subscription revocation | Ngừng gửi event ngay khi membership bị thu hồi |
| Logout propagation | Đóng socket hoặc vô hiệu hóa quyền ở server |
| Reconnect authentication | Kiểm tra lại toàn bộ khi thiết lập connection mới |

Cần cân bằng độ trễ và chi phí revalidation. Với dữ liệu tài chính, y tế hoặc quản trị nhạy cảm, có thể cần xác minh quyền thường xuyên hơn và đóng connection ngay khi có sự kiện thu hồi.

**Không giả định `HttpSession.invalidate()` tự động gửi close frame tới mọi WebSocket connection**: phải kiểm thử và thực thi phối hợp qua registry/auth service hoặc framework.

## 19. Thứ tự kiểm tra an toàn cho một WebSocket request

Một chuỗi kiểm tra nên có:

~~~text
1. TCP/TLS hoặc WSS được thiết lập
           |
           v
2. Chỉ proxy/host hợp lệ chuyển tới backend
           |
           v
3. HTTP request tới đúng endpoint WebSocket
           |
           v
4. Kiểm tra authentication và quyền mở endpoint
           |
           v
5. Kiểm tra Origin theo chính sách client browser
           |
           v
6. Kiểm tra WebSocket handshake và resource limits
           |
           v
7. Trả 101 Switching Protocols
           |
           v
8. @OnOpen: kiểm tra phòng vệ, gắn trạng thái theo connection
           |
           v
9. Mỗi message: validate + authorize + rate limit
           |
           v
10. @OnClose/@OnError: cleanup + audit
~~~

Thứ tự thực thi giữa bước 4–6 phụ thuộc container/framework; **điều quan trọng là các kiểm tra cần thiết phải hoàn tất trước khi cấp quyền hoặc gửi dữ liệu**. Chỉ dùng `@OnOpen` để xác thực khiến server đã chấp nhận WebSocket handshake và phải xử lý đóng kết nối sau đó.

## 20. Proxy, WSS và HTTP Upgrade

Trong production, WebSocket thường đi qua reverse proxy:

~~~text
Browser -- WSS --> Nginx / Load balancer
                       |
                       | HTTP/1.1 Upgrade hoặc TLS tới backend
                       v
                  Tomcat Connector
                       |
                       v
                @ServerEndpoint
~~~

Ví dụ Nginx tối giản cho WebSocket, với `map` đặt trong khối `http`:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location /shop/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 75s;
    }
}
~~~

Đây là ví dụ định hướng, chưa bao gồm đầy đủ giới hạn connection, trusted client IP, default server từ chối host lạ hoặc chính sách TLS production.

**Điều cần kiểm tra:**

- Reverse proxy chuyển đúng `Upgrade` và `Connection` headers theo giao thức HTTP/1.1 khi sử dụng handshake kiểu này.
- Backend Connector không mở public ngoài ý muốn; ví dụ loopback chỉ đúng nếu proxy cùng máy.
- Proxy **không được ghi đè Origin của trang độc hại thành Origin hợp lệ**. Làm vậy sẽ vô hiệu hóa Origin validation.
- Proxy phải xác thực hostname và kiểm soát `X-Forwarded-*`; backend không tin header do client gửi trực tiếp.
- `proxy_read_timeout` và heartbeat cần nhất quán để socket nhàn rỗi không bị đóng bất ngờ.
- Nếu dùng HTTP/2 giữa client và proxy, cơ chế WebSocket qua HTTP/2 có thể cần Extended CONNECT và hỗ trợ tương ứng; không giả định mọi proxy/Tomcat hỗ trợ như nhau. Kiểm thử thực tế luồng WebSocket đang dùng.

Không giải quyết CSWSH bằng cách gắn cố định `Origin: https://shop.example.com` tại proxy cho **mọi** request; Origin phải được kiểm tra dựa trên trang khởi tạo kết nối.

## 21. WSS và certificate bảo vệ điều gì?

`wss://` là WebSocket qua TLS. Nó giúp bảo vệ kết nối và xác minh server certificate khi client kiểm tra trust chain, SAN và hostname.

Một WebSocket qua `ws://` đi trên kết nối không mã hóa và có thể bị quan sát/sửa đổi bởi tác nhân trên đường truyền. Với môi trường production sử dụng browser, nên dùng WSS cho endpoint có dữ liệu hoặc cookie nhạy cảm.

Tuy nhiên:

- WSS không tự xác thực user.
- WSS không cấp quyền xem room/tenant.
- WSS không kiểm tra Origin thay ứng dụng/container.
- Nếu proxy terminate TLS rồi gửi HTTP nội bộ, hop proxy → Tomcat vẫn cần mạng/ACL an toàn hoặc TLS re-encryption theo chính sách.
- Client phải xác minh certificate; tắt TLS verification không phải phương án khắc phục an toàn.

Nếu sử dụng mTLS hoặc identity headers ở proxy, cần kiểm tra hệ thống không thể bypass qua cổng Tomcat trực tiếp.

## 22. Giới hạn kích thước, số connection và tần suất message

Một WebSocket hợp lệ vẫn có thể gây quá tải nếu client gửi quá nhiều message, giữ quá nhiều connection hoặc gửi payload rất lớn.

Cần áp dụng đồng thời:

| Kiểm soát | Ví dụ | Mục đích |
|---|---|---|
| Số connection/user hoặc IP | Giới hạn theo danh tính đã xác thực | Ngăn mở hàng nghìn socket cho một account |
| Handshake rate limit | Giới hạn upgrade mỗi phút | Giảm brute force/reconnect storms |
| Max text/binary message size | Sử dụng Jakarta WebSocket Session limits | Tránh payload bất thường |
| Idle timeout/heartbeat | Timeout và Ping/Pong phù hợp | Dọn socket chết, tránh giữ tài nguyên vô hạn |
| Send queue/backpressure | Giới hạn message chờ gửi | Tránh heap tăng không kiểm soát khi client chậm |
| Validation/authorization | Kiểm tra từng command/resource | Ngăn truy cập sai quyền ngay cả khi socket hợp lệ |
| Absolute lifetime | Buộc xác thực lại sau một thời gian | Hạn chế connection giữ quyền cũ quá lâu |

Ví dụ trong `@OnOpen`:

~~~java
connection.setMaxIdleTimeout(120_000L);
connection.setMaxTextMessageBufferSize(16 * 1024);
connection.setMaxBinaryMessageBufferSize(64 * 1024);
connection.getAsyncRemote().setSendTimeout(5_000L);
~~~

Đây là thông số **tham khảo để thảo luận**, không phải mặc định khuyến nghị cho mọi workload. Một ứng dụng truyền tệp cần chính sách binary size và streaming khác với ứng dụng nhận notification nhỏ.

Rate limit ở proxy chỉ xử lý một phần: sau HTTP Upgrade, thông điệp không còn là từng HTTP request, nên giới hạn HTTP request rate thông thường không tự giới hạn message rate. Cần quota trong WebSocket handler hoặc lớp messaging service.

## 23. Trạng thái kết nối và lỗi dùng chung mutable state

Không đặt thông tin danh tính hiện tại vào field static của Endpoint:

~~~java
// SAI: mọi client có thể cùng truy cập/ghi đè trạng thái này.
private static String currentUserId;
~~~

Các kết nối đồng thời có thể làm thông tin user bị lẫn, thậm chí gửi event cho sai người. Dùng `Session.getUserProperties()` của **WebSocket session hiện tại**, hoặc một connection context riêng được quản lý theo connection ID.

Lưu ý với `ServerEndpointConfig.Configurator`:

- Không lưu thông tin user vào field mutable trên Configurator rồi đọc lại ở `@OnOpen` cho connection tương ứng; Configurator không được mặc định dành riêng cho một handshake.
- Cần thận trọng với `ServerEndpointConfig.getUserProperties()` trong `modifyHandshake`: cấu hình endpoint có thể được dùng chung theo triển khai, nên không coi đó là nơi chứa state riêng từng user nếu chưa xác minh contract/implementation.
- Ưu tiên đọc Principal được container gắn vào WebSocket Session, rồi tạo state riêng trên connection.
- Các map quản lý connection cần thread-safe, cleanup trong `@OnClose/@OnError` và không giữ reference sau khi đóng.

Nếu endpoint cần truy cập authentication service, nên tích hợp qua cách dependency injection/lifecycle đã được framework hỗ trợ, không tự tạo global mutable singleton không kiểm soát.

## 24. Logging và theo dõi truy cập WebSocket

WebSocket tạo request handshake rồi truyền nhiều message trên cùng kết nối. Access log HTTP thông thường không ghi toàn bộ vòng đời và payload của từng message. Cần metrics/log ở cả proxy và WebSocket layer:

| Tín hiệu | Ý nghĩa |
|---|---|
| Handshake attempts và rejections | Phát hiện lỗi auth, Origin hoặc policy |
| HTTP status trước upgrade | 401/403/400/404/101 theo ngữ cảnh |
| Active connections | Số WebSocket sống trên mỗi node/user |
| Messages in/out | Tải hệ thống và sự bất thường |
| Authorization denials | Command/room/resource bị từ chối |
| Close codes | 1000 bình thường, 1008 policy, 1009 quá lớn... |
| Reconnect rate | Proxy timeout, node deploy hoặc client lỗi |
| Send queue/latency | Slow consumers và backpressure |
| Session revocations | Kết nối cần đóng/hủy subscription |
| Origin mismatch | Dò quét hoặc lỗi cấu hình frontend |

**Không ghi** cookie `JSESSIONID`, bearer token, connection ticket, Authorization header hoặc nội dung thông điệp nhạy cảm vào log. Có thể dùng correlation ID/connection ID tách khỏi credential để nối handshake và các event sau đó.

Nếu lượng handshake 403 tăng, cần phân biệt tấn công CSWSH với cấu hình frontend mới hoặc Origin thiếu port. Điều tra bằng dữ liệu đã được lọc/bảo vệ, không bật log full-header chứa secret.

## 25. Kiểm thử handshake và Origin trên staging

Mục tiêu kiểm chứng không chỉ là “browser kết nối được”, mà còn đảm bảo kết nối bị từ chối khi thiếu quyền.

Một ma trận test:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Origin hợp lệ + cookie/credential hợp lệ + đúng role | Upgrade được chấp nhận; message hợp lệ hoạt động |
| Origin của website ngoài allowlist + credential hợp lệ | Bị từ chối trước upgrade do Origin policy |
| Origin hợp lệ + thiếu credential | Bị từ chối trước upgrade bởi authentication |
| Origin hợp lệ + user thiếu role | Bị từ chối trước upgrade bởi authorization |
| Không có Origin tại endpoint chỉ dành cho browser | Bị từ chối theo chính sách endpoint |
| Non-browser client tự gắn Origin hợp lệ nhưng không có token | Bị từ chối; chứng minh Origin không phải auth |
| User A subscribe resource thuộc user/tenant B | Bị từ chối sau khi kiểm tra quyền resource |
| User logout trong lúc socket còn mở | Socket bị đóng hoặc mất quyền theo chính sách |
| Token/session hết hạn trong lúc socket mở | Tái xác thực/close theo thời hạn đã thiết kế |
| Message quá lớn hoặc quá nhiều | Bị giới hạn mà không làm hỏng hệ thống |
| Proxy backend có thể truy cập trực tiếp từ Internet | **Không được phép** theo thiết kế network |

### Dùng curl để quan sát HTTP handshake (không thay WebSocket client đầy đủ)

Ví dụ **kiểm thử từ chối** trên hệ thống staging của chính bạn:

~~~bash
curl --http1.1 -i -N \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://attacker.invalid" \
  "https://shop.example.com/shop/ws/private/events"
~~~

Nếu cấu hình có allowlist exact-origin, request này cần bị từ chối trước `101`, ngay cả khi endpoint được deploy. Một số stack sẽ chọn `403` hoặc mã lỗi khác; quan trọng nhất là **không có kết nối WebSocket được chấp nhận**.

`curl` trong ví dụ chỉ dùng để quan sát HTTP Upgrade response, **không đóng vai trò client WebSocket hoàn chỉnh** để gửi/nhận frame sau 101. Để kiểm thử message, close code và reconnect, dùng một WebSocket test client hoặc browser script phù hợp.

Với origin hợp lệ nhưng không có cookie/token, việc thay `Origin` cũng không được phép tự biến request thành authenticated.

## 26. Bài lab Tomcat: endpoint bảo vệ và thử CSWSH

**Bối cảnh:** ứng dụng `/shop` trên Tomcat 10.1 phục vụ người dùng đã đăng nhập; WebSocket `/ws/private/events` dùng để gửi thông báo đơn hàng. Trang hợp lệ chạy tại `https://shop.example.com`. Một trang ngoài `https://attacker.invalid` không được kết nối bằng cookie người dùng.

Thực hiện trên staging:

1. Tạo `AllowedOriginConfigurator` với allowlist `https://shop.example.com`.
2. Khai báo `@ServerEndpoint` gắn Configurator đúng đường dẫn.
3. Tích hợp authentication ở HTTP handshake bằng container/framework theo đúng stack, kiểm tra user có role `APP_USER`.
4. Bảo đảm phía frontend chỉ dùng `wss://` và cookie session có chính sách Secure/HttpOnly/SameSite phù hợp.
5. Đăng nhập bằng tài khoản thử, mở WebSocket từ trang hợp lệ, quan sát `101`, message `ping/pong` và Principal.
6. Mở trang thử ở Origin khác, dùng cùng browser profile và yêu cầu mở socket; phải bị từ chối theo Origin policy.
7. Thử non-browser client không có credential nhưng tự gửi Origin hợp lệ; phải bị từ chối theo auth.
8. Thử user hợp lệ thiếu quyền xem một `orderId` hoặc một `tenantId`, bảo đảm subscription bị từ chối.
9. Đăng xuất, vô hiệu hóa session và quan sát chính sách đóng socket/hủy đăng ký.
10. Qua Nginx/proxy, xác nhận Origin được giữ đúng nguồn, không bị rewrite thành allowlist một cách vô điều kiện.
11. Kiểm tra connection/Origin/auth rejection metrics, close code và lượng log không lộ secret.
12. Rollback phiên bản staging nếu lỗi handshake/auth sau deploy.

Kết quả chỉ đạt khi **cả ba lớp** xác thực, phân quyền và Origin validation được kiểm tra độc lập. Một bài demo mà chỉ kiểm tra Origin rồi nhận mọi message từ user bất kỳ chưa đạt tiêu chuẩn bảo mật.

## 27. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Browser gửi cookie nhưng bị 401 | Cookie Domain/Path/SameSite sai, session hết hạn hoặc handshake chưa qua auth layer | Browser network tab, session store, filter/container auth |
| User đăng nhập nhưng `getUserPrincipal()` null | Framework chỉ giữ identity trong attribute/context riêng, chưa bridge tới container principal | Handshake security integration, framework configuration |
| Đúng user nhưng bị Origin reject | Sai scheme/port, frontend chạy ở subdomain khác, allowlist chưa cập nhật | Header `Origin` thực tế, chính sách allowlist |
| Kết nối từ website ngoài vẫn mở được | Chưa check Origin hoặc proxy thay Origin thành hợp lệ | Configurator, proxy header forwarding, CSWSH test |
| Non-browser client giả mạo Origin vẫn được dữ liệu | Server coi Origin là auth | Bổ sung authentication và quyền riêng |
| Upgrade trả 101 rồi socket đóng 1008 | Auth chỉ được kiểm tra trong `@OnOpen` | Chuyển kiểm tra HTTP auth trước upgrade, giữ close 1008 làm fallback |
| User A đọc được dữ liệu tenant B | Thiếu per-resource authorization hoặc room membership validation | Command handler, subscription registry, tenant policy |
| Logout nhưng socket vẫn nhận message | Không revoke/hủy subscription của WebSocket đang hoạt động | Session lifecycle, connection registry, authorization refresh |
| Socket bị đóng liên tục sau vài chục giây | Proxy idle timeout, heartbeat không đủ hoặc token lifetime quá ngắn | Proxy read timeout, ping/pong, close reason |
| `403` chỉ khi qua proxy | Proxy/Origin/Host/trusted headers khác direct path | TLS termination, Origin forwarding, Host, ACL |
| WebSocket không upgrade sau thêm proxy | Thiếu HTTP/1.1 Upgrade/Connection handling hoặc route rewrite sai | Nginx/ingress config, handshake log |
| Nhiều socket làm heap tăng | Quá nhiều connection hoặc queue send không giới hạn | Limits theo user, idle timeout, backpressure |
| Message lớn gây lỗi/close | Vượt text/binary buffer hoặc app parser/decoder limit | Session buffer size, message codec, 1009 close code |
| Kết nối đúng WSS nhưng nhận nhầm domain | Public Host/SNI/Origin và Catalina Context mapping không thống nhất | DNS/SNI, host policy, proxy route, endpoint path |

Không giải quyết lỗi 403 bằng cách cho `checkOrigin()` luôn trả `true` khi ứng dụng dùng cookie. Làm vậy có thể biến một lỗi cấu hình frontend thành lỗ hổng CSWSH.

## 28. Checklist production cho WebSocket authentication và authorization

- [ ] Mỗi endpoint đã có chính sách authentication rõ ràng (cookie session, token hoặc mTLS).
- [ ] Đã xác minh security layer thực thi **trước HTTP 101** với client thiếu quyền.
- [ ] `@OnOpen` có phòng vệ nếu Principal thiếu và không gửi dữ liệu khi chưa hợp lệ.
- [ ] Endpoint browser có Origin allowlist exact scheme/host/port phù hợp.
- [ ] Origin `null`/vắng mặt có chính sách rõ ràng; không chấp nhận mặc định cho private browser endpoint.
- [ ] Không dùng Origin làm bằng chứng danh tính non-browser client.
- [ ] Không trông chờ CORS preflight tự bảo vệ WebSocket.
- [ ] Cookie session dùng Secure, HttpOnly và SameSite phù hợp; CSWSH được kiểm thử.
- [ ] Browser không bị buộc nhét access token dài hạn vào query URL hoặc subprotocol.
- [ ] Mọi subscribe/publish/update được kiểm tra quyền theo resource, user và tenant.
- [ ] Room membership không dựa vào userId/tenantId do client tự khai báo.
- [ ] Có chính sách xử lý logout, token expiry, quyền bị thu hồi và reconnect.
- [ ] Kết nối dài có absolute lifetime/reauth và heartbeat phù hợp.
- [ ] WebSocket Session state độc lập; không lưu identity trong static mutable field.
- [ ] Có giới hạn connection/user, message size/rate và send queue/backpressure.
- [ ] Proxy giữ đúng Origin, Upgrade và Host, không cho header spoofing.
- [ ] Backend Tomcat không bị truy cập vòng qua proxy/gateway đáng tin.
- [ ] WSS certificate hợp lệ; mTLS/trusted identity headers được xác minh nếu có.
- [ ] Đã kiểm thử Origin sai, thiếu token, sai role, cross-tenant subscribe và logout.
- [ ] Access log/metrics có handshake denials và close codes nhưng không lộ secret.
- [ ] Có bài thử failover/reconnect và rollback khi thay đổi auth hoặc proxy policy.

**Kết luận:** trong Apache Tomcat, bảo vệ WebSocket bắt đầu **trước HTTP Upgrade** bằng xác thực và kiểm tra quyền mở endpoint, kết hợp **Origin validation** để chống website không tin cậy lợi dụng cookie trong browser. Sau khi kết nối thành công, mỗi subscription, command và quyền nhận dữ liệu vẫn cần được kiểm tra theo user/tenant/resource; socket sống lâu còn phải phản ứng với logout và quyền bị thu hồi. Origin không phải credential, WSS không phải authorization, và một lần kiểm tra tại handshake không thay thế kiểm soát toàn bộ vòng đời kết nối.

