# Handshake, upgrade và quan hệ với HTTP

WebSocket cho phép client và server trao đổi thông điệp **hai chiều** trên một kết nối được giữ mở, thay vì phải liên tục tạo request HTTP để nhận dữ liệu mới. Khi triển khai trên **Apache Tomcat**, điểm nối giữa HTTP và WebSocket là giai đoạn **handshake**: trong trường hợp WebSocket qua HTTP/1.1 truyền thống, client gửi một HTTP request chứa các header đề nghị nâng cấp, Tomcat kiểm tra điều kiện và trả về `101 Switching Protocols` nếu chấp thuận. Từ sau thời điểm đó, kết nối chuyển sang trao đổi **WebSocket frames** theo giao thức WebSocket, không còn là chuỗi HTTP request/response thông thường.

Hiểu đúng quá trình chuyển đổi này rất quan trọng khi vận hành Tomcat sau Nginx, ingress hoặc load balancer: một trang HTTPS có thể tải tốt nhưng WebSocket vẫn lỗi `400`, `401`, `403`, `404`, `426` hoặc `502`; proxy có thể quên chuyển các header `Upgrade`/`Connection`, timeout làm đóng socket, hoặc ứng dụng kiểm tra `Origin` và session không đúng. Bài học trình bày giao thức theo RFC 6455, mapping trong Tomcat, các API Jakarta WebSocket, bảo mật, kiểm thử và troubleshooting production.

Các ví dụ Jakarta dùng namespace `jakarta.websocket` phù hợp với Tomcat 10.x/11.x; Tomcat 9 dùng `javax.websocket`. Các phiên bản Tomcat khác nhau có hỗ trợ HTTP/2, TLS, endpoint deployment và các giới hạn runtime khác nhau; luôn kiểm tra release/documentation của phiên bản thực tế.

## 1. Vì sao WebSocket bắt đầu từ HTTP?

HTTP truyền thống có mô hình cơ bản: client gửi request, server trả response; mỗi response được hoàn tất theo quy tắc HTTP. Với ứng dụng chat, dashboard thời gian thực hoặc thông báo nhiều người dùng, client thường phải polling hoặc long polling để hỏi server có dữ liệu mới không.

WebSocket giải quyết nhu cầu **full-duplex**: client và server có thể gửi dữ liệu độc lập khi kết nối đang mở. Tuy vậy, trong HTTP/1.1, WebSocket khởi đầu bằng **HTTP opening handshake** để tận dụng cùng địa chỉ host, cơ chế định tuyến và một phần chính sách bảo mật web hiện có.

```mermaid
flowchart TD
    CLIENT["Trình duyệt / WebSocket client"]
    REQ["HTTP/1.1 GET + Upgrade: websocket"]
    TOMCAT["Tomcat WebSocket endpoint"]
    CHECK{"Kiểm tra handshake hợp lệ và được phép?"}
    REJECT["HTTP error hoặc authentication response"]
    ACCEPT["101 Switching Protocols"]
    FRAMES["Trao đổi WebSocket frames hai chiều"]
    CLIENT --> REQ --> TOMCAT --> CHECK
    CHECK -->|"Không"| REJECT
    CHECK -->|"Có"| ACCEPT --> FRAMES
```

Đây là mô hình **HTTP/1.1 Upgrade**. WebSocket qua HTTP/2 có cơ chế mở kết nối khác (extended CONNECT theo RFC 8441) và không sử dụng đúng luồng `GET → 101`; phần sau sẽ phân biệt rõ.

## 2. So sánh HTTP, long polling, SSE và WebSocket

| Cơ chế | Hướng dữ liệu chủ yếu | Cách bắt đầu | Trường hợp phù hợp |
|---|---|---|---|
| HTTP request/response | Client yêu cầu, server trả | HTTP request | CRUD API, tài nguyên, form |
| Short polling | Client hỏi nhiều lần | Nhiều HTTP request | Cập nhật ít, đơn giản |
| Long polling | Client hỏi; server giữ request chờ dữ liệu | HTTP request kéo dài, sau đó hỏi lại | Tương thích HTTP với yêu cầu đẩy dữ liệu |
| Server-Sent Events (SSE) | Server → client | HTTP response `text/event-stream` | Bảng tin, thông báo một chiều |
| WebSocket | Hai chiều, full-duplex | HTTP/1.1 Upgrade hoặc cơ chế tương ứng của HTTP/2 | Chat, collaboration, dữ liệu real-time hai chiều |

WebSocket không phải giải pháp tốt nhất cho mọi API. Nó tạo kết nối dài hạn, cần giới hạn số kết nối, backpressure, heartbeat và quản lý tài nguyên trên nhiều node. Đối với dữ liệu một chiều, SSE hoặc HTTP thường đơn giản hơn.

## 3. URL ws:// và wss:// liên quan đến HTTP/HTTPS

Client thường dùng URL:

```text
ws://app.example.test/chat
wss://app.example.test/chat
```

Ý nghĩa:

- `ws://` là WebSocket không được bảo vệ bởi TLS ở chặng kết nối đó, tương tự ý tưởng HTTP không mã hóa.
- `wss://` chạy WebSocket qua TLS, tương ứng kết nối được bảo vệ như HTTPS.
- `ws`/`wss` không biểu thị một Servlet path đặc biệt: đường dẫn URL vẫn được Tomcat định tuyến tới đúng Context/endpoint.
- Trên trang HTTPS, dùng `wss://` cho WebSocket public để tránh mixed-content blocking và giữ dữ liệu được bảo vệ.

Với HTTP/1.1 Upgrade truyền thống, trình duyệt sử dụng HTTP request tương ứng trên kết nối TCP/TLS rồi chuyển sang WebSocket sau handshake. **TLS đã được thương lượng trước WebSocket handshake** khi sử dụng `wss://`.

## 4. Opening handshake của WebSocket qua HTTP/1.1

Ví dụ request mở WebSocket theo RFC 6455:

```http
GET /chat HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
```

Server chấp thuận có thể trả:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Sau khi nhận và xác minh response `101`, client/server tiếp tục sử dụng cùng kết nối để gửi **WebSocket frames** thay vì các HTTP message độc lập.

Ví dụ trên sử dụng cặp key/accept minh họa nổi tiếng từ đặc tả. Trong thực tế, mỗi handshake dùng một `Sec-WebSocket-Key` được tạo mới ngẫu nhiên, không sao chép key mẫu giữa các kết nối.

## 5. Ý nghĩa từng header bắt buộc

| Header / phần request | Vai trò |
|---|---|
| `GET /chat HTTP/1.1` | Request sử dụng HTTP/1.1 GET để đề nghị mở WebSocket |
| `Host` | Xác định logical host/virtual host đích theo HTTP |
| `Upgrade: websocket` | Đề nghị chuyển sang giao thức WebSocket |
| `Connection: Upgrade` | Cho biết trường Upgrade có ý nghĩa ở kết nối HTTP/1.1 hiện tại |
| `Sec-WebSocket-Key` | Nonce ngẫu nhiên 16 byte được mã hóa Base64 |
| `Sec-WebSocket-Version: 13` | Phiên bản WebSocket theo RFC 6455 |
| `Origin` | Nguồn gốc trang web với trình duyệt; hỗ trợ policy cross-origin |
| `Sec-WebSocket-Accept` | Giá trị phía server chứng minh đã xử lý đúng nonce theo thuật toán giao thức |

Các header HTTP không phân biệt chữ hoa/thường ở tên trường. Với `Connection`, token `Upgrade` cần được diễn giải đúng trong danh sách token, không bắt buộc toàn bộ field phải đúng một chuỗi duy nhất. `Upgrade` cũng là một danh sách protocol theo quy tắc HTTP.

**Không dùng `Sec-WebSocket-Key` như password, CSRF token hay định danh phiên.** Nó là nonce phục vụ kiểm chứng handshake, không xác thực người dùng hoặc chống tấn công giả mạo request ở tầng ứng dụng.

## 6. Sec-WebSocket-Accept được tính như thế nào?

Server phải lấy chuỗi giá trị `Sec-WebSocket-Key` theo giao thức, nối với GUID cố định:

```text
258EAFA5-E914-47DA-95CA-C5AB0DC85B11
```

Sau đó tính SHA-1 của chuỗi nối và mã hóa kết quả bằng Base64:

```text
Sec-WebSocket-Accept = Base64(
    SHA-1(Sec-WebSocket-Key + GUID)
)
```

Với key mẫu:

```text
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Ví dụ Java minh họa phép tính (không cần ứng dụng tự viết khi dùng Tomcat API):

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

String key = "dGhlIHNhbXBsZSBub25jZQ==";
String guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
byte[] digest = sha1.digest(
        (key + guid).getBytes(StandardCharsets.US_ASCII));

String accept = Base64.getEncoder().encodeToString(digest);
System.out.println(accept);
// s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

SHA-1 ở đây là **một phần bắt buộc của thuật toán WebSocket handshake theo RFC 6455**, không phải khuyến nghị dùng SHA-1 để băm mật khẩu hoặc ký số hiện đại. Đây cũng không phải chứng minh server là ai: xác minh danh tính server ở kênh `wss://` phải dựa trên **TLS certificate và hostname validation**.

## 7. Khi nào Tomcat trả 101 Switching Protocols?

Một handshake hợp lệ chưa đủ; Tomcat và ứng dụng còn có thể yêu cầu:

1. URL phải được ánh xạ tới endpoint WebSocket được triển khai.
2. Request có phương thức, HTTP version và header đúng với cơ chế handshake được hỗ trợ.
3. Application/context và endpoint đang hoạt động.
4. Security constraint/authentication và chính sách Origin phù hợp.
5. Tài nguyên container còn đủ khả năng chấp nhận kết nối.
6. Extension/subprotocol nếu được thương lượng thì phải tuân thủ yêu cầu của giao thức và ứng dụng.

Khi điều kiện thỏa mãn, server gửi `101 Switching Protocols` trong mô hình HTTP/1.1. Sau đó việc xử lý dữ liệu WebSocket thường chuyển sang API/container websocket thay vì Servlet request/response.

Nếu không thỏa, server có thể trả HTTP status thông thường (tùy lỗi và tầng xử lý), thay vì `101`. Client nên phân biệt **HTTP handshake thất bại** với **WebSocket đã mở nhưng sau đó bị đóng**.

## 8. Upgrade là chuyển giao thức, không phải redirect HTTP

Một số nhầm lẫn phổ biến:

- `101 Switching Protocols` **không** giống `301/302/307/308`; nó không yêu cầu client chuyển sang URL khác.
- `101` không phải body thông báo WebSocket đã kết nối; sau response headers, luồng dữ liệu chuyển thành frames.
- `Upgrade: websocket` là yêu cầu đổi protocol trên kết nối theo cơ chế HTTP/1.1, không chỉ là một header metadata tùy ý.
- `Connection: Upgrade` là **hop-by-hop header**, không nên được proxy chuyển tiếp bừa như một end-to-end header khác.
- Việc WebSocket handshake hoàn thành không có nghĩa user đã đăng nhập hay được phép thực hiện mọi lệnh trong kênh.

Một reverse proxy đứng giữa phải chủ động nhận biết và hỗ trợ luồng Upgrade. Nó không thể giả định kết nối backend sẽ tự đổi protocol chỉ vì trình duyệt đã gửi `Upgrade` đến edge.

## 9. Khác biệt giữa HTTP headers và WebSocket frames

Trước handshake, dữ liệu theo cấu trúc HTTP:

```text
Request line
Headers
Empty line
(Optional HTTP message body, nếu giao thức cho phép)
```

Sau handshake thành công trong HTTP/1.1:

```text
Frame header | Payload
Frame header | Payload
Frame header | Payload
...
```

WebSocket định nghĩa frame và message với dữ liệu text, binary và control frame. Không có `HTTP method`, `status code` hay `Content-Type` cho mỗi WebSocket message theo cách HTTP làm với từng request/response.

Vì thế, một ứng dụng không thể lấy một WebSocket message làm `HttpServletRequest` mới một cách tự động. Việc phân quyền, kiểm tra schema, giới hạn kích thước, đo request rate và lỗi ứng dụng cần được thiết kế cho **giao thức message** của WebSocket.

## 10. Sơ lược WebSocket frames và message

Một WebSocket frame có những thông tin như FIN, opcode, MASK, độ dài payload và phần payload. Một WebSocket **message** có thể nằm trong một frame hoặc nhiều frame phân mảnh.

| Opcode / khái niệm | Ý nghĩa |
|---|---|
| `0x1` | Text frame; payload của message text phải hợp lệ theo UTF-8 |
| `0x2` | Binary frame |
| `0x0` | Continuation frame cho message đang phân mảnh |
| `0x8` | Close control frame |
| `0x9` | Ping control frame |
| `0xA` | Pong control frame |
| FIN | Đánh dấu frame cuối của một message |
| MASK | Client → server phải mask payload theo RFC 6455 |

**Client gửi frame có MASK; server gửi frame không MASK** theo RFC 6455. Masking không phải encryption: dữ liệu bí mật cần `wss://` và authentication/authorization. Control frame có quy tắc kích thước và fragmentation riêng; không gửi control frame như dữ liệu lớn tùy ý.

Thông điệp ứng dụng có thể là JSON, Protobuf hoặc binary tự định nghĩa, nhưng WebSocket **không tự định nghĩa schema business**. Bất kỳ JSON message nào cũng cần validate và giới hạn.

## 11. Quan hệ giữa Servlet và WebSocket endpoint trên Tomcat

Tomcat là Servlet container đồng thời có triển khai WebSocket API cho ứng dụng web Java. Trong Tomcat 10.1, ứng dụng thường sử dụng Jakarta WebSocket:

```java
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/echo")
public class EchoEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        System.out.println("WS opened: " + session.getId());
    }

    @OnMessage
    public String onMessage(String message) {
        return "echo: " + message;
    }

    @OnClose
    public void onClose(Session session) {
        System.out.println("WS closed: " + session.getId());
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Ghi log đã được kiểm soát, không để lộ nội dung nhạy cảm.
    }
}
```

Khi WAR được deploy và endpoint được phát hiện hợp lệ, URL thường gồm **context path của WAR** cộng với đường dẫn endpoint. Ví dụ WAR `chat.war` tạo Context `/chat`, endpoint `@ServerEndpoint("/echo")` có URL:

```text
ws://localhost:8080/chat/echo
wss://app.example.test/chat/echo
```

Đường dẫn thứ hai giả định proxy/TLS routing đã ánh xạ đúng. Không tự thêm Context path lần hai vào `@ServerEndpoint`; kiểm tra context path thực tế và mapping của container.

## 12. WebSocket Session khác HttpSession

Cả hai API đều có tên Session nhưng quản lý những phạm vi khác nhau:

| Thuộc tính | `jakarta.websocket.Session` | `jakarta.servlet.http.HttpSession` |
|---|---|---|
| Đối tượng | Kết nối WebSocket đã mở | Phiên HTTP phía server |
| Định danh | `getId()` của kết nối WebSocket | `getId()` của HTTP session |
| Dữ liệu gắn kèm | `getUserProperties()` theo phiên WS | `getAttribute()/setAttribute()` |
| Vòng đời | Mở, trao đổi frames, close/error | Tạo, truy cập request, invalidate/timeout |
| Timeout | Idle WebSocket và policy của container/ứng dụng | HTTP session maxInactiveInterval |
| Quan hệ với xác thực | Có thể có principal gắn với handshake | Có thể được authenticator/framework dùng để lưu trạng thái |

Một HTTP session có thể tồn tại trước WebSocket handshake và cookie `JSESSIONID` có thể được browser gửi khi mở WebSocket. Nhưng **HTTP session hết hạn không nhất thiết tự đóng ngay WebSocket đã mở**, và **WebSocket hoạt động không mặc nhiên làm mới idle timer của HttpSession** như một HTTP request mới.

Nếu cần kết thúc WebSocket khi user logout hoặc quyền bị thu hồi, ứng dụng phải có chiến lược chủ động thông báo/đóng kết nối và kiểm tra authorization trong suốt phiên WS.

## 13. Giai đoạn bắt tay có dùng cookie và xác thực HTTP không?

WebSocket handshake trên HTTP/1.1 là một HTTP request. Vì vậy, request có thể mang:

- Cookie phù hợp với domain/path/SameSite/Secure policy, bao gồm session cookie.
- Authentication credentials do client và trình duyệt hỗ trợ theo luồng HTTP tương ứng.
- HTTP Origin header từ browser.
- Headers do reverse proxy bổ sung khi đã được kiểm soát.

Tomcat có thể áp dụng các cơ chế bảo mật của ứng dụng/container trong quá trình handshake, nhưng **không có bảo đảm mọi framework bảo mật được cấu hình cho HTTP API sẽ tự thực thi policy tương đương cho từng WebSocket message**.

Cần phân biệt:

1. **Authentication tại handshake:** danh tính ban đầu của kết nối.
2. **Authorization tại handshake:** client có được mở kênh này không.
3. **Authorization theo message:** user có quyền gửi loại hành động và thao tác trên dữ liệu cụ thể không.
4. **Revocation:** nếu user bị logout/thu hồi quyền khi kết nối còn mở, cần xử lý như thế nào.

Không coi cookie hợp lệ ở handshake là giấy phép vĩnh viễn để thao tác mọi tài nguyên qua WebSocket.

## 14. Origin và nguy cơ Cross-Site WebSocket Hijacking

Trình duyệt thường gửi header `Origin` trong handshake để cho biết nguồn gốc trang web đã tạo WebSocket. Ví dụ:

```http
Origin: https://app.example.test
```

**WebSocket không hoạt động theo cùng cơ chế CORS preflight của `fetch()`**. Trình duyệt có thể cho phép JavaScript ở origin khác cố gắng tạo WebSocket; server cần chính sách Origin phù hợp để chấp nhận/từ chối handshake.

Một kiểu tấn công **Cross-Site WebSocket Hijacking (CSWSH)** có thể xảy ra nếu:

- Cookie session được tự động gửi đến endpoint WebSocket.
- Endpoint không xác minh Origin của browser theo allowlist.
- Hệ thống chỉ dựa vào cookie để xác thực.
- JavaScript từ website không tin cậy có thể thiết lập và sử dụng socket đã xác thực.

Một policy an toàn hơn:

- Chỉ cho phép những Origin public cụ thể đã được phê duyệt.
- Kiểm tra chính xác scheme, host và port theo policy; không chỉ kiểm tra chuỗi có chứa tên miền.
- Xác thực và phân quyền độc lập với Origin.
- Thiết kế SameSite cookie và các biện pháp chống CSRF/CSWSH bổ sung.
- Với client không phải browser, coi Origin là thông tin có thể giả mạo; không dùng như bằng chứng danh tính.

## 15. Ví dụ Configurator kiểm tra Origin trong Jakarta WebSocket

Có thể tùy chỉnh handshake bằng `ServerEndpointConfig.Configurator` để áp dụng policy Origin.

```java
package com.example.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        // Ví dụ chỉ cho một Origin được phê duyệt.
        return "https://app.example.test".equals(originHeaderValue);
    }
}
```

Gắn vào endpoint:

```java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint(
    value = "/events",
    configurator = AllowedOriginConfigurator.class
)
public class EventsEndpoint {
    @OnMessage
    public String reply(String incoming) {
        return "ack";
    }
}
```

Ví dụ từ chối Origin null hoặc không khớp; vì vậy client không phải browser không gửi Origin cũng bị từ chối theo policy này. Nếu ứng dụng cần phục vụ cả browser và machine clients, nên thiết kế các nhóm client và cơ chế authentication phù hợp thay vì nới Origin tùy tiện.

**Origin check không phải authentication.** Client ngoài browser có thể đặt Origin giả. Chính sách production còn cần xác thực user/service, authorization, giới hạn message và bảo vệ đường truyền.

## 16. HandshakeRequest và truy cập ngữ cảnh HTTP

Ứng dụng đôi khi cần đọc thông tin HTTP ở thời điểm WebSocket handshake. Jakarta WebSocket có các API như `HandshakeRequest` và `HandshakeResponse` cho Configurator.

Ví dụ khái quát:

```java
import jakarta.websocket.HandshakeResponse;
import jakarta.websocket.server.HandshakeRequest;
import jakarta.websocket.server.ServerEndpointConfig;

public class HandshakeContextConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public void modifyHandshake(
            ServerEndpointConfig config,
            HandshakeRequest request,
            HandshakeResponse response) {

        Object httpSession = request.getHttpSession();

        // Chỉ lưu dữ liệu tối thiểu, không copy token vào log.
        config.getUserProperties().put(
                "hadHttpSession",
                Boolean.valueOf(httpSession != null));
    }
}
```

`HandshakeRequest.getHttpSession()` có thể trả về null nếu không có HTTP session, và không phải cơ chế tự tạo HTTP session. Nếu cần truyền identity hoặc thuộc tính vào WebSocket Session, phải cân nhắc phân quyền, vòng đời, khả năng nhiều kết nối đồng thời và việc Principal có thể thay đổi theo thời gian.

Không lưu nguyên credential, private token hay object servlet request sống ngắn trong WebSocket session để dùng vô thời hạn. Thông tin phục vụ audit nên có giá trị tối thiểu, được bảo vệ và có thời hạn.

## 17. Subprotocol qua Sec-WebSocket-Protocol

Một kết nối WebSocket có thể thương lượng **application subprotocol**, ví dụ một giao thức message tên `chat.v1` hoặc `json.rpc.v2`.

Client đề nghị:

```http
Sec-WebSocket-Protocol: chat.v1, chat.v2
```

Server chọn một giá trị được hỗ trợ và được client đề nghị:

```http
Sec-WebSocket-Protocol: chat.v2
```

Với Jakarta WebSocket, endpoint có thể công bố subprotocol được hỗ trợ:

```java
@ServerEndpoint(
    value = "/chat",
    subprotocols = {"chat.v1", "chat.v2"}
)
public class ChatEndpoint {
    // ...
}
```

Subprotocol **không tương đương authentication role**. Một client nói nó hỗ trợ `chat.v2` không chứng minh quyền truy cập; đây chỉ là lựa chọn format/semantics của thông điệp. Server không nên chọn một subprotocol chưa được client đề nghị.

Nếu thiết kế mới làm thay đổi schema message, version subprotocol và kiểm tra tương thích giúp client/server triển khai độc lập mà không lẫn message format.

## 18. Extension và Sec-WebSocket-Extensions

Client/server có thể thương lượng extension như `permessage-deflate` để nén dữ liệu trong WebSocket messages, tùy hỗ trợ của container/proxy/client.

Ví dụ đề nghị:

```http
Sec-WebSocket-Extensions: permessage-deflate
```

Lưu ý vận hành:

- Extension phải được thương lượng hợp lệ; không tự áp dụng một extension chưa được hai bên đồng ý.
- Nén có thể giảm băng thông nhưng tăng CPU và bộ nhớ.
- Với dữ liệu nhạy cảm bị nén cùng dữ liệu do attacker kiểm soát, cần đánh giá nguy cơ side-channel theo threat model.
- Nén không thay thế giới hạn kích thước message đã giải nén.
- Không mặc định mọi Tomcat version và WebSocket client có cùng hỗ trợ hoặc mặc định về nén.

Cần kiểm tra handshake response thực tế để biết extension nào đã được chọn, thay vì suy từ request header của client.

## 19. Kết nối dài hạn và thread model của Tomcat

WebSocket giữ TCP/TLS connection mở, nhưng không đồng nghĩa Tomcat luôn gán **một Java thread chặn** cho mỗi socket trong suốt vòng đời. Tomcat dùng Connector và cơ chế I/O để quản lý nhiều kết nối; khi có event/message, container chuyển xử lý đến callback thích hợp.

Tuy nhiên, code ứng dụng vẫn có thể làm nghẽn worker:

- `@OnMessage` thực hiện truy vấn database chậm.
- Ghi message lớn hoặc xử lý CPU nặng ngay trong callback.
- Gửi dữ liệu đồng bộ đến client mạng chậm.
- Tạo không giới hạn task trong executor khi message rate tăng.
- Dùng khóa đồng bộ giữ lâu giữa nhiều client.

Ứng dụng nên tránh thao tác blocking kéo dài trong callback, giới hạn executor queue và tốc độ message, đồng thời quan sát thread pool của container.

**Một connection dài hạn vẫn chiếm socket, state phiên, buffer và bộ nhớ**. Dù không giữ một thread chuyên dụng, hàng chục nghìn kết nối có thể làm cạn file descriptor, buffer hoặc các giới hạn runtime nếu sizing không phù hợp.

## 20. Gửi message, backpressure và outbound buffer

Jakarta WebSocket có các cơ chế gửi dữ liệu, ví dụ `Session.getBasicRemote()` và `Session.getAsyncRemote()`.

Ví dụ gửi message bất đồng bộ:

```java
import jakarta.websocket.Session;

public void sendUpdate(Session session, String json) {
    if (!session.isOpen()) {
        return;
    }

    session.getAsyncRemote().sendText(json, result -> {
        if (!result.isOK()) {
            // Metric/log có kiểm soát; chuẩn bị dọn session.
        }
    });
}
```

Chỉ kiểm tra `session.isOpen()` không ngăn mọi race condition: kết nối có thể đóng ngay sau bước kiểm tra. Ứng dụng vẫn phải xử lý lỗi gửi, timeout, queue và shutdown.

Backpressure nghĩa là khi client nhận chậm hơn tốc độ server phát, dữ liệu chờ gửi tăng lên. Nếu không giới hạn:

- Heap hoặc buffer tăng.
- Độ trễ message tăng.
- Nhiều client chậm kéo ảnh hưởng đến client khác.
- OOM hoặc ngắt kết nối đột ngột.

Đặt chính sách rõ: tối đa message pending, timeout, drop/coalesce event không quan trọng, hoặc chủ động đóng kết nối khi vượt giới hạn. Không để queue outbound tăng vô hạn theo mỗi client.

## 21. Ping/Pong, idle timeout và heartbeat

WebSocket có control frame `Ping` (`0x9`) và `Pong` (`0xA`). Chúng giúp kiểm tra trạng thái đường truyền ở mức giao thức và có thể hỗ trợ phát hiện kết nối đã chết.

Các điểm cần phân biệt:

- Trình duyệt JavaScript WebSocket API thông thường **không** cung cấp method để tự gửi protocol Ping frame; một client có thể dùng application-level heartbeat message nếu cần.
- Server hoặc client library có thể gửi Ping control frame theo API thích hợp.
- Một proxy có idle timeout có thể đóng kết nối nếu không có dữ liệu trong thời gian dài; hành vi heartbeat có tương tác với timer nhưng phải kiểm tra cấu hình cụ thể.
- `Session.setMaxIdleTimeout(...)` của WebSocket tính theo mili giây theo API, khác với HTTP `HttpSession.setMaxInactiveInterval(...)` tính theo giây.
- Idle timeout không phải cơ chế đảm bảo authentication còn hiệu lực.

Ví dụ thiết lập timeout WebSocket:

```java
@OnOpen
public void onOpen(Session session) {
    // 5 phút, đơn vị mili giây.
    session.setMaxIdleTimeout(5 * 60 * 1000L);
}
```

Trong ứng dụng production, cần phối hợp heartbeat interval, server timeout, proxy timeout, mobile network và chính sách reconnect để tránh ngắt socket hợp lệ quá thường xuyên.

## 22. Đóng kết nối và close code

Khi một bên muốn kết thúc WebSocket, nó thường gửi Close frame theo giao thức, kèm code/lý do nếu phù hợp, rồi hoàn tất quá trình đóng kết nối.

Một số close code cần biết:

| Code | Ý nghĩa thường gặp |
|---|---|
| `1000` | Normal closure |
| `1001` | Going away, ví dụ server shutdown hoặc tab bị đóng |
| `1002` | Protocol error |
| `1003` | Unsupported data |
| `1008` | Policy violation |
| `1009` | Message too big |
| `1011` | Server gặp điều kiện lỗi không mong đợi |
| `1006` | Abnormal closure **chỉ là code báo cáo cục bộ**, không được gửi trong Close frame |

Không dùng WebSocket close code làm HTTP status. Sau handshake thành công, gửi `403` như HTTP response không còn là cơ chế lỗi chuẩn của WebSocket; có thể gửi Close frame `1008` cho policy violation, rồi ghi metric/log theo tình huống.

Ví dụ đóng có chủ đích:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;

public void closeForPolicy(Session session) throws Exception {
    session.close(new CloseReason(
        CloseReason.CloseCodes.VIOLATED_POLICY,
        "Policy violation"
    ));
}
```

Lý do đóng phải ngắn, không tiết lộ dữ liệu nội bộ; client có thể không nhận đầy đủ reason nếu kết nối bị ngắt bất thường.

## 23. Reverse proxy: phải chuyển đúng Upgrade/Connection

Một lỗi phổ biến là HTTP API bình thường hoạt động qua proxy nhưng WebSocket không mở vì proxy không hỗ trợ handshake trên backend.

Ví dụ Nginx (giả định TLS kết thúc tại Nginx, Tomcat ở `127.0.0.1:8080`):

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location /chat/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

Giải thích:

- `proxy_http_version 1.1` giúp upstream request dùng HTTP/1.1 để hỗ trợ Upgrade.
- `Upgrade` và `Connection` được proxy **chủ động thiết lập** vì đây là các header hop-by-hop.
- `proxy_read_timeout` giới hạn khoảng chờ đọc giữa các lần nhận dữ liệu từ upstream, **không phải thời hạn sống tuyệt đối** của WebSocket.
- `proxy_pass` và `location` phải giữ đúng mapping context path tới Tomcat; hành vi rewrite dấu `/` của Nginx cần kiểm thử.
- Cần bảo vệ network path Nginx → Tomcat; không mở backend cổng 8080 công khai.

Ví dụ không bao gồm toàn bộ TLS hardening, authentication, IP forwarding hoặc chính sách nhiều host. Không copy nguyên vào production mà chưa kiểm tra topology và các location khác.

## 24. Header nào bị proxy/ingress ảnh hưởng?

Trên hành trình client → ingress → Tomcat có những dữ liệu cần giữ hoặc chuẩn hóa:

| Header / thông tin | Hành vi cần xác minh |
|---|---|
| `Upgrade: websocket` | Upstream nhận đúng yêu cầu đổi protocol |
| `Connection: Upgrade` | Proxy tạo header hop-by-hop đúng ở backend HTTP/1.1 |
| `Host` | Routing vào Host/Context đúng, không bị thay bằng hostname nội bộ |
| `Origin` | Giữ policy kiểm tra Origin, không tự coi Origin là xác thực |
| `Cookie` | Cookie/session được chuyển đúng theo security policy |
| `Authorization` | Nếu dùng, cần policy chặt chẽ và không log bí mật |
| `X-Forwarded-Proto` | Do trusted proxy tạo, không dùng giá trị do client tự khai |
| `X-Forwarded-For` | Chỉ tin sau khi xử lý đúng trust chain |
| TLS SNI/certificate | Đúng public hostname và certificate trước HTTP handshake |

**Không dùng WebSocket handshake để bỏ qua chính sách proxy.** Nếu proxy có WAF, authentication hoặc rate limit cho HTTP API, cần xác nhận những control đó cũng áp dụng cho đường handshake và có biện pháp tương ứng cho traffic WebSocket sau upgrade.

## 25. HTTP/2: không phải Upgrade 101 truyền thống

Một nhầm lẫn quan trọng: WebSocket qua HTTP/2 không dùng cùng dạng HTTP/1.1 request:

```http
GET /chat HTTP/1.1
Upgrade: websocket
Connection: Upgrade
```

RFC 8441 định nghĩa cơ chế **extended CONNECT** cho WebSocket trên HTTP/2, với pseudo-header `:protocol` mang giá trị `websocket` và điều kiện peer hỗ trợ mở rộng qua thiết lập giao thức.

Dòng xử lý khái niệm:

```text
HTTP/2 connection negotiated
  → SETTINGS_ENABLE_CONNECT_PROTOCOL được hỗ trợ
  → Extended CONNECT stream với :protocol = websocket
  → Kết nối WebSocket qua stream HTTP/2
```

Vì vậy:

- Không chờ `101 Switching Protocols` khi đang dùng extended CONNECT theo HTTP/2.
- Không đưa header `Connection: Upgrade` của HTTP/1.1 vào HTTP/2; HTTP/2 có quy tắc riêng cấm các connection-specific header.
- Không khẳng định “Tomcat có HTTP/2 là WebSocket qua HTTP/2 chắc chắn hoạt động”. Cần kiểm tra **hỗ trợ thực tế của Tomcat, browser, reverse proxy, ALPN và cả hai chặng**.

Một kiến trúc phổ biến vẫn là browser kết nối HTTPS/HTTP/2 đến edge cho lưu lượng web, trong khi **đường WebSocket sử dụng HTTP/1.1 Upgrade ở chặng phù hợp**. Điều này không nhất thiết là lỗi hay cấu hình kém hiện đại.

## 26. Browser client: mở, nhận và đóng WebSocket

Ví dụ JavaScript cơ bản:

```javascript
const socket = new WebSocket("wss://app.example.test/chat/echo");

socket.addEventListener("open", () => {
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Message received", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed", event.code, event.reason);
});
```

Trình duyệt không cho JavaScript tùy ý gắn header `Authorization` vào constructor `new WebSocket(url)` như với `fetch()`. Nếu hệ thống dùng cookie session, cần bảo vệ Origin và CSWSH; nếu dùng token, hãy thiết kế luồng truyền token phù hợp và tránh đưa bearer token dài hạn vào URL hoặc log.

Một số thư viện hỗ trợ token qua application subprotocol hoặc message ban đầu, nhưng cách này có rủi ro logging, replay và quyền truy cập riêng. Không xem `Sec-WebSocket-Protocol` là header Authorization mặc định; phải có policy rõ, bảo vệ bằng TLS và xử lý token an toàn.

## 27. Dùng curl/OpenSSL để kiểm tra HTTP/1.1 handshake

Có thể xem tầng HTTP handshake mà không cần viết WebSocket client hoàn chỉnh. Ví dụ với endpoint staging `wss://app.example.test/chat/echo`:

```bash
curl -i --http1.1 \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Origin: https://app.example.test' \
  https://app.example.test/chat/echo
```

Nếu server chấp nhận, có thể thấy `101` và `Sec-WebSocket-Accept`. Lệnh `curl` ở đây **không phải** WebSocket client đầy đủ để đọc/ghi frames sau khi upgrade; công cụ sẽ có giới hạn tùy phiên bản và môi trường.

Có thể kiểm tra handshake trên kết nối TLS bằng OpenSSL:

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_return_error
```

Sau khi TLS handshake thành công, có thể gửi request HTTP/1.1 Upgrade thủ công nếu công cụ terminal hỗ trợ kết nối tương tác phù hợp. Cần phân biệt lỗi TLS certificate/SNI với lỗi HTTP WebSocket handshake.

Khi muốn kiểm tra message sau khi mở kênh, dùng WebSocket client được hỗ trợ trong môi trường staging (ví dụ client Java/Jakarta, browser DevTools hoặc CLI WebSocket chuyên dụng) thay vì tự gõ binary frames bằng curl.

## 28. Xác minh trong DevTools của trình duyệt

Đối với browser WebSocket, DevTools thường giúp xem:

1. Request URL thực: `ws://` hay `wss://` và đúng context path chưa.
2. Handshake HTTP version và status nhận được.
3. Request headers `Upgrade`, `Connection`, `Sec-WebSocket-*`, `Origin`.
4. Response headers `Sec-WebSocket-Accept` và subprotocol/extension được chọn.
5. Message/frames sau khi kết nối mở (tùy browser).
6. Close code/reason, thời điểm disconnect.
7. Cookie/SameSite/Secure và hành vi authentication.
8. Lỗi mixed-content, certificate hoặc network từ browser console.

Đừng ghi nguyên session ID, cookie hoặc token vào ticket debug chia sẻ rộng. Khi cần bằng chứng, che nội dung nhạy cảm và dùng correlation ID đã kiểm soát.

## 29. Troubleshooting: 400, 401, 403, 404, 426 và 502

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| `400 Bad Request` | Header thiếu/sai, key/version không hợp lệ, protocol không đúng | Xem request handshake và Tomcat logs |
| `401 Unauthorized` | Handshake bị authenticator yêu cầu credentials | Kiểm tra cookie/session/Realm/SSO |
| `403 Forbidden` | Origin policy, authz, WAF, IP restriction hoặc security framework | Xác định tầng trả 403, role và Origin |
| `404 Not Found` | Sai Context path/endpoint, WAR chưa deploy, proxy rewrite sai | Mapping, context logs và URL |
| `426 Upgrade Required` | Server/ứng dụng yêu cầu protocol nâng cấp hoặc version không được hỗ trợ | Header và phản hồi `Sec-WebSocket-Version` khi phù hợp |
| `502 Bad Gateway` | Proxy không kết nối backend, upstream trả lỗi hoặc handshake upstream sai | Reverse proxy logs, Tomcat port/health |
| Browser báo handshake failed | TLS, policy, status non-101 hoặc lỗi proxy | DevTools Network + TLS certificate |
| Kết nối mở rồi đóng sau `60s` | Proxy idle timeout, WS idle timeout hoặc heartbeat thiếu | So sánh timestamp và timeout từng hop |
| Code `1006` ở browser | Kết nối mất bất thường không nhận Close frame hợp lệ | Network, proxy, server restart, OOM |
| Client nhận `1009` | Message vượt giới hạn | Message size, payload, quota |
| HTTP API tốt nhưng WebSocket hỏng | Proxy chưa chuyển Upgrade/Connection hoặc sai location | Nginx/ingress WebSocket support |
| Một node chạy, node khác lỗi | WAR/endpoint/config version lệch, routing không nhất quán | Deployment, LB và node logs |
| User logout nhưng WS còn hoạt động | Không có chiến lược revocation/close kết nối | Session/auth event, WS session registry |
| Browser từ origin khác vẫn kết nối | Thiếu Origin policy hoặc policy quá rộng | Configurator, cookie/CSWSH protection |

**Status HTTP 426 không phải mã lỗi bắt buộc cho mọi handshake sai.** RFC 6455 có quy tắc phản hồi cho version không được hỗ trợ; còn lỗi endpoint, auth hoặc proxy có thể tạo các status khác. Luôn quan sát response thực tế thay vì đoán chỉ dựa vào một số.

## 30. Load balancing, sticky sessions và chia sẻ message

Trong cluster Tomcat có nhiều node, một WebSocket connection đã mở thường được giữ ở **một node backend** trong thời gian kết nối tồn tại. Load balancer không tự di chuyển kết nối đang mở sang node khác như một HTTP request mới.

```mermaid
flowchart LR
    C1["Client A"]
    C2["Client B"]
    LB["Load balancer / ingress"]
    N1["Tomcat node 1<br/>WS sessions A"]
    N2["Tomcat node 2<br/>WS sessions B"]
    BUS["Pub/Sub broker hoặc shared event bus"]
    C1 --> LB --> N1
    C2 --> LB --> N2
    N1 <--> BUS <--> N2
```

Điểm cần thiết kế:

- **Connection affinity:** TCP/WebSocket connection ở node đã được chọn; sticky HTTP sessions có thể cần nếu authentication phụ thuộc HttpSession lưu local.
- **Reconnect:** khi node chết hoặc deploy lại, client phải tạo kết nối mới; có thể đến node khác.
- **Thông điệp broadcast:** `Session.getOpenSessions()` chỉ phản ánh phạm vi container/endpoint và không tự chia sẻ sự kiện xuyên JVM.
- **Phân phối dữ liệu:** nếu chat room có người dùng ở nhiều node, dùng pub/sub, broker hoặc shared state phù hợp.
- **Khả năng mở rộng:** giới hạn số connections/node, heap, outbound buffers, file descriptors và thời gian drain.
- **Thứ tự/idempotency:** reconnect có thể làm mất message hoặc gửi trùng theo thiết kế ứng dụng; cần sequence ID, ack và replay nếu business yêu cầu.

WebSocket không tự mang đặc tính “exactly once delivery” hay lưu message bền vững. Những yêu cầu đó cần protocol/architecture của ứng dụng.

## 31. Graceful shutdown và redeploy

Khi Tomcat Context dừng, container có thể đóng các WebSocket sessions đang mở. Từ phía người dùng, shutdown hoặc rolling deployment có thể khiến kết nối bị ngắt và ứng dụng client cần reconnect.

Quy trình production:

1. Ngừng nhận kết nối mới trên node đang bảo trì (load balancer drain).
2. Phát sự kiện báo sắp ngắt nếu ứng dụng có protocol tương ứng.
3. Cho các message đang xử lý đủ thời gian hoàn tất theo giới hạn.
4. Đóng WebSocket sessions có kiểm soát và ghi metric close reason.
5. Dừng executors, cleanup registry/cache và release các reference đến endpoint/Context.
6. Redeploy và kiểm tra node mới có endpoint/subprotocol tương thích.
7. Client reconnect với exponential backoff + jitter, có giới hạn retry.
8. Nếu cần, resubscribe room và replay event theo sequence number.

Không giữ static map WebSocket sessions của WAR trong Common ClassLoader xuyên redeploy. Điều đó có thể giữ Webapp ClassLoader cũ và gây memory leak.

## 32. Bảo mật WebSocket sau khi upgrade

Một WebSocket có handshake hợp lệ vẫn có bề mặt tấn công riêng:

| Rủi ro | Kiểm soát |
|---|---|
| CSWSH qua cookie | Kiểm tra Origin cho browser, xác thực phù hợp |
| User gửi message không được phép | Authorization theo action, resource và tenant |
| JSON/schema lỗi | Validate message, giới hạn nesting/kích thước |
| Message flood | Rate limits, quotas, backpressure |
| Client chậm | Bounded outbound queues, timeout/close policy |
| Binary payload không kiểm soát | Kích thước, MIME/payload validation và business policy |
| Token/session hết hạn giữa phiên | Revocation, periodic authorization checks hoặc close |
| Cross-tenant broadcast | Registry session theo tenant, không dựa vào room ID tự khai |
| Mở quá nhiều connections | Limits trên IP/user/account và system capacity |
| Ghi log bí mật | Không log raw payload/token/cookie, redact theo policy |

Có thể hạn chế kích thước message ở cấp container/WebSocket Session và ngay trong code. Giá trị tối ưu tùy ứng dụng; không chọn giới hạn tùy ý mà không đo message hợp lệ, heap, nén, phân mảnh và số client đồng thời.

Đặc biệt: nếu API HTTP chỉ trả dữ liệu sau kiểm tra `@RolesAllowed` hoặc Filter, không được mặc định WebSocket message tương tự cũng đi qua chính Filter/annotation đó. Kiểm tra quyền trong logic message handler hoặc ở lớp bảo mật WebSocket được tích hợp.

## 33. Quan sát metrics và log phục vụ vận hành

Với WebSocket production, ngoài HTTP metrics cần theo dõi:

- Số handshake attempts/success/failure theo endpoint và HTTP status.
- Số WebSocket connections đang mở, tạo mới và đóng theo thời gian.
- Close codes và thời lượng kết nối.
- Số message/bytes inbound và outbound.
- Message handler latency và lỗi nghiệp vụ.
- Outbound pending queue và send failures.
- Ping/Pong latency hoặc heartbeat failure theo policy.
- Số connections/node, file descriptor, heap/direct memory và GC.
- Reconnect rate, reconnect storm khi node hoặc proxy restart.
- TLS/proxy read/write timeout và LB connection counts.

Các con số hiện diện tùy Tomcat version, monitoring agent và cách ứng dụng instrument; không giả định mọi metric đều có sẵn trong JMX mặc định.

HTTP access log thường ghi **handshake request** với status 101, nhưng không phải mỗi WebSocket message. Muốn điều tra hoạt động sau handshake, cần metrics/log ở WebSocket handler, có giới hạn độ chi tiết và bảo vệ dữ liệu.

## 34. Bài thực hành: quan sát HTTP → WebSocket trên staging

**Mục tiêu:** nhận ra ranh giới handshake, xác minh Upgrade và quan sát lỗi proxy, auth, Origin, timeout.

1. Deploy WAR mẫu với `@ServerEndpoint("/echo")` trên Tomcat staging.
2. Kết nối trực tiếp bằng browser hoặc WebSocket client tới `ws://localhost:8080/chat/echo` (với context path đúng).
3. Xem Network/WS tab để ghi lại request Upgrade và response 101.
4. Gửi message text và quan sát `@OnMessage` phản hồi echo.
5. Dùng `curl --http1.1` để kiểm tra headers và thuật toán accept mẫu.
6. Triển khai Nginx staging với `proxy_http_version 1.1`, `Upgrade` và `Connection` đúng.
7. Kết nối bằng `wss://`, xác minh certificate và đúng URL/Context mapping.
8. Cố tình bỏ cấu hình Upgrade ở proxy thử nghiệm; quan sát status/log rồi khôi phục.
9. Thử Origin khác và xác minh `AllowedOriginConfigurator` từ chối handshake.
10. Kiểm tra cookie/session và role bảo vệ endpoint, không nhầm WebSocket Session với HttpSession.
11. Đặt idle timeout thấp trong staging, quan sát close/reconnect.
12. Restart node có kiểm soát và xác minh client reconnect không làm mất quyền kiểm tra.
13. Đo nhiều connections đồng thời, latency, heap và file descriptors trong giới hạn staging.
14. Thu hồi thay đổi thử nghiệm và ghi kết quả.

Cần ghi rõ từ test: request URL, HTTP version, status, subprotocol, Origin policy, proxy hop, TLS endpoint, close code, metric và hành vi client. Không lưu session ID, token hoặc payload nhạy cảm trong báo cáo.

## 35. Checklist production: WebSocket và HTTP Upgrade

- [ ] Dùng `wss://` cho kết nối public; TLS certificate/SNI được kiểm tra đúng.
- [ ] Biết chính xác Context path và `@ServerEndpoint` mapping trên từng node.
- [ ] Phân biệt HTTP/1.1 Upgrade (101) và HTTP/2 extended CONNECT (không phải 101).
- [ ] Reverse proxy/ingress hỗ trợ WebSocket và chuyển đúng Upgrade/Connection cho backend HTTP/1.1.
- [ ] Không tin X-Forwarded-* hoặc Host header do client tự khai; proxy phải sanitize.
- [ ] Kiểm tra Origin allowlist cho browser WebSocket và cơ chế chống CSWSH.
- [ ] Xác thực handshake, đồng thời kiểm tra quyền cho **từng message/action nhạy cảm**.
- [ ] Thiết kế revoke/logout/session timeout tác động tới kết nối WS đã mở.
- [ ] Không dùng `Sec-WebSocket-Key` như authentication secret.
- [ ] Không để bearer token dài hạn trong query string hoặc log.
- [ ] Kiểm tra schema, length, rate và quota của mỗi loại message.
- [ ] Có giới hạn inbound/outbound buffers và backpressure.
- [ ] Heartbeat/idle timeout phù hợp Tomcat, proxy, LB và mobile clients.
- [ ] Xử lý Ping/Pong/Close đúng; phân biệt code 1006 là abnormal local report.
- [ ] Đảm bảo code handler không giữ worker thread quá lâu bằng blocking operation.
- [ ] Có chính sách phân phối message xuyên node qua broker nếu business cần broadcast.
- [ ] Client reconnect có backoff/jitter, sequence/ack/replay nếu nghiệp vụ yêu cầu.
- [ ] Có rolling deployment/drain và cleanup WebSocket Session/registry/executor.
- [ ] Theo dõi handshake failures, open connections, close codes, send queue, memory và file descriptors.
- [ ] Kiểm thử lỗi 400/401/403/404/426/502, Origin giả, proxy timeout và node failure.
- [ ] Không giả định HTTP access log ghi từng WebSocket message.
- [ ] Dùng đúng namespace `javax.websocket` hoặc `jakarta.websocket` theo Tomcat target.
- [ ] Test cả direct Tomcat và đường đi production qua proxy/TLS/LB, không chỉ test local.

**WebSocket bắt đầu bằng một thỏa thuận HTTP rồi chuyển sang giao thức trao đổi frames riêng.** HTTP/1.1 handshake hợp lệ dẫn tới `101 Switching Protocols`; sau đó kết nối được giữ mở và dữ liệu đi theo semantics WebSocket, không còn các HTTP response lặp lại cho mỗi message. Vận hành WebSocket trên Tomcat đòi hỏi kiểm tra cùng lúc hai mặt: **handshake/routing/security của HTTP** và **vòng đời, tài nguyên, phân quyền message của kết nối dài hạn**. Hiểu ranh giới này giúp chẩn đoán chính xác lỗi Upgrade, proxy, TLS, session và scale-out khi ứng dụng chạy production.
