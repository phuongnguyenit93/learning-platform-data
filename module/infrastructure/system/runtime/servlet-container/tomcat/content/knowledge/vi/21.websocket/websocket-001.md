# WebSocket trong vai trò của Tomcat

Apache Tomcat không chỉ phục vụ các request HTTP thông thường cho Servlet và JSP. Tomcat còn có thể đóng vai trò **WebSocket server**: tiếp nhận yêu cầu thiết lập kết nối, nâng cấp giao thức khi điều kiện phù hợp, rồi chuyển các thông điệp hai chiều giữa client và một **WebSocket Endpoint** của ứng dụng Java. Đây là nền tảng cho chat, thông báo gần thời gian thực, dashboard đang hoạt động, phối hợp nhiều người hoặc những chức năng cần server chủ động gửi dữ liệu tới client.

Khác với việc client liên tục gọi GET để lấy thông tin mới, một kết nối WebSocket thường tồn tại lâu sau bước thiết lập ban đầu. Do đó bài toán vận hành không dừng ở việc trả HTTP 200 nhanh: Tomcat phải quản lý **nhiều kết nối dài hạn, frame, ping/pong, buffer, callback, bảo mật và thời gian chờ**. Load balancer, rolling deployment và session của ứng dụng cũng cần được thiết kế lại cho kiểu kết nối này.

Bài thuộc chương **WebSocket** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, trong bối cảnh học kiến trúc và vận hành Tomcat như servlet container cho ứng dụng web Java. Phạm vi chính là **vai trò của Tomcat trong một WebSocket connection**, API Jakarta WebSocket, luồng handshake, vòng đời endpoint và các lưu ý production. Ví dụ dùng ứng dụng giả định có context path /orders; các host, cổng và version chỉ nhằm minh họa.

## 1. WebSocket giải quyết vấn đề nào?

HTTP request/response thông thường có nhịp:

~~~text
Client -> GET /updates -> Server -> response
Client -> GET /updates -> Server -> response
Client -> GET /updates -> Server -> response
~~~

Polling có thể gây nhiều request không mang dữ liệu mới. WebSocket cho phép client và server trao đổi thông điệp trên một kết nối sau khi handshake thành công:

~~~text
Client -> HTTP WebSocket handshake -> Tomcat
Client <-> WebSocket connection <-> Tomcat WebSocket Endpoint
      <- event/update từ server bất cứ khi nào cần
      -> message/command từ client bất cứ khi nào cần
~~~

WebSocket phù hợp khi cần **giao tiếp hai chiều, thường xuyên, độ trễ thấp**. Tuy nhiên, nó không phải lựa chọn bắt buộc cho mọi chức năng gần thời gian thực:

| Cơ chế | Cách trao đổi | Tình huống phù hợp |
|---|---|---|
| HTTP polling | Client gọi lặp lại | Tần suất cập nhật thấp, yêu cầu đơn giản |
| HTTP long polling | Server giữ request đến khi có sự kiện/timeout | Khi không dùng WebSocket được, môi trường tương thích HTTP |
| Server-Sent Events (SSE) | Stream một chiều server → client qua HTTP | Thông báo/tiến độ chỉ cần chiều server → client |
| WebSocket | Hai chiều qua kết nối có trạng thái | Chat, cập nhật thời gian thực có thông điệp từ hai phía |

WebSocket **không tự đảm bảo** thứ tự toàn hệ thống, lưu trữ bền vững, exactly-once delivery, offline queue, tự khôi phục kết nối hoặc pub/sub giữa nhiều node. Đó là trách nhiệm của giao thức ứng dụng và hạ tầng bổ sung.

## 2. WebSocket dựa trên HTTP như thế nào?

Theo **RFC 6455**, WebSocket qua HTTP/1.1 thường bắt đầu bằng một HTTP GET yêu cầu *Upgrade*:

~~~http
GET /orders/echo HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
~~~

Nếu route, chính sách và phiên bản giao thức hợp lệ, server đáp:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sec-WebSocket-Accept được tính từ giá trị key trong request theo thuật toán chuẩn; ví dụ trên dùng cặp key/accept mẫu của RFC 6455. Header này chứng minh server hiểu handshake, **không phải cơ chế xác thực danh tính người dùng**.

Sau phản hồi **101 Switching Protocols**, với HTTP/1.1, kết nối TCP/TLS đó chuyển sang trao đổi **WebSocket frames**; từng message phía sau **không phải một HTTP request mới** đi qua servlet mapping như GET/POST.

Các thành phần của handshake:

| Thành phần | Vai trò |
|---|---|
| GET và đường dẫn /orders/echo | Chọn Context và Endpoint được đăng ký |
| Upgrade: websocket | Yêu cầu nâng cấp protocol |
| Connection: Upgrade | Chỉ định token Upgrade là hop-by-hop cho HTTP/1.1 |
| Sec-WebSocket-Key | Nonce cho bắt tay; không phải token đăng nhập |
| Sec-WebSocket-Version: 13 | Version WebSocket theo RFC 6455 |
| Sec-WebSocket-Accept | Giá trị server tính để xác nhận handshake |
| Origin | Nguồn trang browser khởi tạo kết nối; cần được server kiểm tra theo policy |
| Sec-WebSocket-Protocol | Thương lượng subprotocol nếu ứng dụng hỗ trợ |
| Sec-WebSocket-Extensions | Thương lượng extension, ví dụ compression, nếu được hỗ trợ |

Nếu handshake không hợp lệ, Tomcat/proxy/ứng dụng có thể trả 400, 401, 403, 404, 426 hoặc một trạng thái khác tùy nguyên nhân và chính sách. **101 chỉ chứng minh thiết lập được kết nối, không chứng minh client đã được phép thực hiện mọi thao tác trong hệ thống.**

### WebSocket qua HTTP/2

Một số triển khai hỗ trợ WebSocket trên HTTP/2 bằng cơ chế **extended CONNECT** theo RFC 8441, khác với chuỗi header Upgrade và status 101 của HTTP/1.1. Hỗ trợ thực tế phụ thuộc phiên bản Tomcat, cấu hình Connector, proxy/ingress và client; không được cho rằng chỉ bật HTTP/2 ở public TLS listener là mọi WebSocket tự dùng extended CONNECT.

Khi điều tra production, xác định đường client → proxy → Tomcat đang chạy HTTP/1.1 Upgrade hay một biến thể WebSocket-over-HTTP/2 được hỗ trợ; nếu có conversion giữa các hop, kiểm tra cả hai đầu.

## 3. Tomcat làm những việc gì trong đường đi WebSocket?

~~~mermaid
flowchart LR
    B["Browser / Native client"] -->|wss://| P["TLS ingress / reverse proxy"]
    P -->|"HTTP Upgrade hoặc giao thức hỗ trợ"| C["Tomcat Connector / Coyote"]
    C --> R["Catalina Host và Context"]
    R --> U["WebSocket handshake / server container"]
    U --> E["Jakarta WebSocket Endpoint trong WAR"]
    E --> A["Application service / message broker"]
    E -->|Message, Close, Ping/Pong| U
    U --> C
    C --> P
    P --> B
~~~

Tomcat chịu trách nhiệm:

1. **Nhận kết nối HTTP/TLS** ở Connector được cấu hình.
2. **Chọn Host và Context** từ tên host, context path và routing của ứng dụng.
3. **Nhận diện WebSocket handshake**, kiểm tra yêu cầu nâng cấp theo cơ chế container và endpoint.
4. **Chuyển giao kết nối** từ xử lý HTTP thường sang xử lý WebSocket khi upgrade thành công.
5. **Parse và tạo WebSocket frames**, theo các quy tắc masking, fragmentation, control frames và close handshake.
6. **Quản lý WebSocket Session, callback, sending API, giới hạn và timeout** ở lớp WebSocket container.
7. **Gọi code Endpoint của ứng dụng** khi mở, nhận message, lỗi hoặc đóng kết nối.
8. **Giải phóng tài nguyên** khi kết nối đóng, timeout hoặc ứng dụng/tiến trình dừng.

Ứng dụng vẫn chịu trách nhiệm xác định danh tính, role, quyền từng message, giao thức payload, lưu trữ, idempotency, giới hạn business action, broadcasting giữa node và reconnect.

### Những điều Tomcat không tự cung cấp

- Không tự biến mỗi WebSocket message thành HTTP request để chạy Servlet Filter chain lại từ đầu.
- Không tự tạo hàng đợi tin nhắn bền vững nếu client offline.
- Không tự đồng bộ danh sách WebSocket session giữa các JVM trong cluster.
- Không tự xác thực và phân quyền từng message chỉ vì handshake đã có 101.
- Không tự bảo đảm client reconnect sau khi load balancer hoặc pod restart.

Tomcat là **server-side transport và runtime container** cho WebSocket; logic sự kiện và sự nhất quán phân tán thuộc ứng dụng/hệ thống.

## 4. Jakarta WebSocket API và phiên bản Tomcat

Tomcat triển khai WebSocket server API trong thế giới Java Servlet. Ứng dụng có thể viết Endpoint theo mô hình annotation hoặc lập trình:

| Mô hình | Thành phần | Ý nghĩa |
|---|---|---|
| Annotation-based | @ServerEndpoint, @OnOpen, @OnMessage, @OnClose, @OnError | Khai báo endpoint và callback |
| Programmatic | Endpoint, EndpointConfig, MessageHandler | Đăng ký và xử lý message tường minh |
| Server-side container | ServerContainer | Quản lý endpoint và các giới hạn mặc định |
| Connection-level | jakarta.websocket.Session | Đại diện cho một WebSocket connection của endpoint |
| Send API | RemoteEndpoint.Basic / RemoteEndpoint.Async | Gửi text/binary đồng bộ hoặc bất đồng bộ |

**Tomcat 9** dùng namespace javax.websocket theo Java EE/Jakarta WebSocket đời cũ. **Tomcat 10.1 và Tomcat 11** sử dụng namespace jakarta.websocket. Khi chuyển WAR từ Tomcat 9 sang 10+, không thể chỉ sao chép nguyên import javax.websocket rồi kỳ vọng tương thích.

Trong ứng dụng WAR chạy trên Tomcat có WebSocket implementation, Jakarta WebSocket API thường được container cung cấp. Khi dùng Maven, dependency WebSocket API nên có scope provided để tránh đóng gói phiên bản API/container không tương thích:

~~~xml
<dependency>
    <groupId>jakarta.websocket</groupId>
    <artifactId>jakarta.websocket-api</artifactId>
    <version>2.1.1</version>
    <scope>provided</scope>
</dependency>
~~~

Version trong ví dụ dành cho nhánh API 2.1; cần đối chiếu phiên bản Jakarta WebSocket thực sự được Tomcat đang chạy hỗ trợ. Không đóng gói các JAR implementation nội bộ của Tomcat vào WEB-INF/lib chỉ để “bật WebSocket”; dễ gây trùng classloader và xung đột API.

### Endpoint được gắn với web application nào?

Nếu WAR được deploy tại context path /orders và có @ServerEndpoint("/echo"), URL thông thường là:

~~~text
ws://localhost:8080/orders/echo
wss://app.example.com/orders/echo
~~~

Từ wss tương ứng WebSocket chạy qua TLS, tương tự HTTPS. Đường bên ngoài có thể khác nếu reverse proxy rewrite context path; phải kiểm tra route thực tế và Host được chuyển tới Tomcat.

## 5. Ví dụ Endpoint WebSocket bằng Java

Ví dụ đơn giản nhất là endpoint *echo*: nhận một text message từ client rồi gửi lại văn bản có tiền tố. API annotation giúp thấy rõ bốn mốc **mở kết nối, nhận message, đóng kết nối và lỗi**.

~~~java
package com.example.orders.websocket;

import jakarta.websocket.CloseReason;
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
        // Giới hạn cho mục đích minh họa; cần điều chỉnh theo workload.
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(8 * 1024);
    }

    @OnMessage
    public String onMessage(String message) {
        // Trả về String để container gửi như một text message.
        if (message.length() > 1024) {
            return "error: message too long";
        }
        return "echo: " + message;
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        // Giải phóng các đăng ký/nguồn lực gắn với connection.
        // Không ghi raw token hoặc dữ liệu người dùng vào log.
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Báo metric/error event có giới hạn thông tin nhạy cảm.
    }
}
~~~

Ví dụ dùng Java API tương ứng Tomcat 10.1+ và giả định Tomcat đã hỗ trợ WebSocket theo bản phân phối. Khi WAR chạy và endpoint được phát hiện/đăng ký thành công, endpoint có đường dẫn /echo **bên trong Context**. Không cần một Servlet riêng xử lý từng text message.

Những giới hạn của ví dụ:

- Kiểm tra chiều dài String ở trên là **giới hạn nghiệp vụ minh họa**, không thay thế giới hạn byte hoặc buffer do container thiết lập.
- Chưa có authentication, authorization, rate limiting, xử lý JSON, quota message hoặc chiến lược reconnect; không dùng nó nguyên dạng cho một hệ thống nhạy cảm.
- Trả String từ @OnMessage là cách API gửi message đơn giản; với hệ thống gửi nhiều hoặc cần backpressure, nên dùng AsyncRemote và quản lý hàng đợi theo từng connection.
- @OnError không phải nơi bảo đảm tất cả disconnect mạng đều được quan sát ngay lập tức. Cần heartbeat, timeout và metrics độc lập.

### Phân biệt Endpoint instance và Session

Theo mô hình annotation mặc định, container thường tạo Endpoint instance cho mỗi connection; cùng một lớp EchoEndpoint có thể có nhiều instance hoạt động đồng thời. **Các trường static, singleton service, registry hoặc shared cache vẫn là tài nguyên dùng chung** cần thread safety.

Đối tượng jakarta.websocket.Session biểu diễn **một WebSocket connection**, cung cấp ID, trạng thái mở/đóng, user principal khi có, negotiated subprotocol, remote endpoints và các thuộc tính. Nó **không phải** jakarta.servlet.http.HttpSession dùng lưu trạng thái HTTP qua request.

## 6. Client trình duyệt: thiết lập và đóng kết nối

API WebSocket có sẵn trên trình duyệt hiện đại:

~~~javascript
const socket = new WebSocket("wss://app.example.com/orders/echo");

socket.addEventListener("open", () => {
  socket.send("Xin chào Tomcat!");
});

socket.addEventListener("message", (event) => {
  console.log("Server message:", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket error; kiểm tra Network và server logs");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.reason, event.wasClean);
});

// Khi không cần connection nữa:
// socket.close(1000, "Client finished");
~~~

Trình duyệt thường chỉ cho phép WebSocket chạy từ trang HTTPS qua **wss://**. Một trang được bảo vệ HTTPS không nên mở đường ws:// không mã hóa vì mixed-content policy và nguy cơ bị nghe lén. Với trang dev localhost có thể dùng ws:// trong môi trường kiểm thử phù hợp.

Browser WebSocket API **không cho ứng dụng tùy ý đặt mọi HTTP request header**, ví dụ không thể tự thêm Authorization: Bearer ... theo cách thông thường của fetch. Thiết kế xác thực vì thế thường dựa vào cookie phiên an toàn, một gateway/handshake có hỗ trợ, hoặc cơ chế token được thiết kế riêng; không đưa token dài hạn vào URL query chỉ để tiện lập trình vì URL có thể vào access log, lịch sử và hệ thống theo dõi.

### Trạng thái phía client

| readyState | Ý nghĩa |
|---|---|
| CONNECTING (0) | Đang thực hiện kết nối/handshake |
| OPEN (1) | Connection sẵn sàng gửi/nhận |
| CLOSING (2) | Đang bắt đầu close handshake |
| CLOSED (3) | Đã đóng hoặc chưa thể kết nối |

Lệnh send() khi socket chưa OPEN hoặc đã đóng có thể gây lỗi hoặc không gửi như mong đợi. Application cần quản lý trạng thái UI, retry có backoff, tối đa số lần thử và cách khôi phục dữ liệu khi reconnect; không lặp kết nối liên tục trong vòng lặp không giới hạn khi backend không sẵn sàng.

## 7. Vòng đời một WebSocket connection trong Tomcat

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant T as Tomcat / WebSocket runtime
    participant E as Endpoint của ứng dụng
    B->>P: GET + Upgrade (hoặc handshake được hỗ trợ)
    P->>T: Forward handshake đúng protocol
    T->>E: Kiểm tra route, origin và auth policy
    T-->>B: HTTP/1.1 101 Switching Protocols
    T->>E: @OnOpen(Session)
    B->>T: Text/Binary frame
    T->>E: @OnMessage(...)
    E->>T: Send text/binary
    T-->>B: WebSocket frame
    B->>T: Close frame
    T->>E: @OnClose(Session, reason)
    T-->>B: Close frame và giải phóng kết nối
~~~

Sơ đồ lược bớt các callback cụ thể của handshake/configurator. Thứ tự callback/đóng phụ thuộc trường hợp và lỗi, nên không suy luận rằng mọi sự cố mạng luôn tạo @OnClose theo đúng thời điểm người dùng mất mạng.

### Các event API cốt lõi

| Event | Khi nào xảy ra | Ứng dụng cần làm |
|---|---|---|
| @OnOpen | Sau khi WebSocket connection được thiết lập | Xác minh context bảo mật, đăng ký connection, thiết lập giới hạn |
| @OnMessage | Khi nhận thông điệp đúng loại đã đăng ký | Validate payload, kiểm tra quyền, xử lý không chặn dài |
| @OnClose | Kết nối đóng theo close handshake hoặc runtime nhận biết đã mất | Gỡ connection khỏi registry, giải phóng state |
| @OnError | Container phát hiện lỗi liên quan Endpoint/session | Ghi audit/metric, tránh lộ secret và phân loại lỗi |

Một Endpoint có thể được gọi bởi các worker thread khác nhau theo thời điểm. Không giữ mutable state dùng chung mà thiếu cơ chế đồng bộ; tránh blocking database call, scan file hoặc tác vụ CPU nặng trực tiếp trong callback nếu gây nghẽn tài nguyên Tomcat.

## 8. Frame, message, masking và control frames

WebSocket truyền **frames**, có thể phân mảnh một message thành nhiều frame. API ở mức MessageHandler hoặc @OnMessage thường thao tác với **message đã được container tái hợp** khi dùng handler nhận nguyên thông điệp.

| Loại | Đặc điểm |
|---|---|
| Text | Payload UTF-8; ứng dụng có thể định nghĩa JSON hoặc văn bản riêng |
| Binary | Byte payload, ví dụ dữ liệu nhị phân nhỏ hoặc streaming |
| Ping | Control frame để kiểm tra kết nối; peer thường phản hồi Pong |
| Pong | Phản hồi Ping hoặc có thể được gửi theo giao thức |
| Close | Thương lượng đóng kết nối với code/reason phù hợp |

Một yêu cầu quan trọng của RFC 6455: **client → server phải masking frame payload**; server → client không masking. Tomcat xử lý kiểm tra masking và format frame theo runtime. Application không nên tự viết frame parser nếu đã sử dụng Jakarta WebSocket API.

Một message có thể lớn hơn một frame và một kết nối có thể tồn tại rất lâu. Vì thế cần phân biệt **max frame/message size, buffer, số connection và message rate**; chỉ chặn một text message quá dài ở code mà không có giới hạn buffer phía container là chưa đủ.

### Close codes thường gặp

| Code | Ý nghĩa phổ biến |
|---|---|
| 1000 | Normal closure |
| 1001 | Going away, ví dụ endpoint đang shutdown |
| 1002 | Protocol error |
| 1003 | Unsupported data type |
| 1008 | Policy violation |
| 1009 | Message too big |
| 1011 | Server gặp tình huống không thể hoàn thành yêu cầu |
| 1006 | Giá trị biểu diễn đóng bất thường ở phía quan sát; **không được gửi như close status trên wire** |

Không đưa stack trace, token, thông tin nội bộ hoặc nguyên nhân bảo mật chi tiết vào close reason gửi client. Lỗi handshake xảy ra **trước 101** thường là HTTP status; lỗi **sau 101** được quan sát qua WebSocket close/error hoặc TCP/TLS disconnect, không phải HTTP 500 cho từng frame.

## 9. Xác thực và phân quyền: handshake khác với từng message

Một kết nối WebSocket có thể mang cookie phiên HTTP trong **handshake ban đầu**. Tomcat có thể sử dụng cơ chế bảo mật container hoặc các thành phần tích hợp của ứng dụng để xác thực yêu cầu này. Sau khi upgrade, các frame được xử lý trên **WebSocket Session**, không phải một Servlet request mới với Filter chain chạy lại mỗi lần có message.

| Kiểm tra | Thời điểm | Trách nhiệm |
|---|---|---|
| HTTPS/wss và server certificate | Trước/trong TLS handshake | TLS endpoint, proxy và client |
| Route/Endpoint và cấu trúc Upgrade | WebSocket handshake | Proxy, Connector và WebSocket server container |
| Cookie, HTTP authentication, principal | Trước/ở handshake | Container/framework/gateway và ứng dụng |
| Origin được phép | Handshake, đặc biệt với browser | Configurator/ứng dụng và proxy theo thiết kế |
| Quyền subscribe vào channel | Mỗi yêu cầu subscribe | Ứng dụng, service authorization |
| Quyền đọc/sửa object | Mỗi message có thao tác nghiệp vụ | Ứng dụng, policy theo user/tenant/object |
| Session logout/thu hồi quyền | Trong toàn bộ connection lifetime | Ứng dụng đóng hoặc vô hiệu hóa connection liên quan |

**Không coi kết nối đã có 101 là quyền truy cập mọi room, mọi user hoặc mọi dữ liệu.** Một client có thể mở connection hợp lệ nhưng gửi message yêu cầu xem dữ liệu đơn hàng thuộc tenant khác; ứng dụng vẫn phải kiểm tra quyền theo từng thao tác.

### Phân biệt WebSocket Session và HttpSession

Hai kiểu session khác nhau:

- **jakarta.websocket.Session:** định danh một connection WebSocket; tồn tại khi socket còn mở.
- **jakarta.servlet.http.HttpSession:** lưu state HTTP phía server; được tham chiếu bằng JSESSIONID trong những cơ chế có session cookie.

Khi bắt tay, API server có thể cung cấp HandshakeRequest.getHttpSession() nếu có HttpSession liên quan, nhưng không được giả định luôn tồn tại. Việc một HttpSession hết hạn hoặc bị logout **không mặc nhiên đóng ngay tất cả WebSocket connections đã mở từ trước**. Ứng dụng cần có chính sách thu hồi: theo dõi connection theo danh tính đã xác thực, đóng connection sau logout/role change hoặc kiểm tra quyền và thời hạn token trong khi xử lý.

Nếu dùng container-managed security, Session.getUserPrincipal() có thể phản ánh principal tại thời điểm connection được tạo. Nếu ứng dụng chỉ dùng một framework authentication context riêng, phải kiểm tra cơ chế tích hợp handshake của framework; không giả định giá trị principal được điền tự động ở mọi kiến trúc.

## 10. Origin, cookie và Cross-Site WebSocket Hijacking

Browser có thể gửi cookie phù hợp khi tạo WebSocket connection. Nếu ứng dụng chỉ kiểm tra cookie và chấp nhận handshake từ bất kỳ Origin nào, một website độc hại có thể thử mở WebSocket tới ứng dụng thay người dùng đang đăng nhập. Rủi ro này thường được gọi là **Cross-Site WebSocket Hijacking (CSWSH)**.

Với WebSocket, browser **không áp dụng CORS giống fetch/XHR** để tự ngăn mọi cross-origin WebSocket handshake. Server cần kiểm tra Origin theo danh sách website được phép và áp dụng xác thực/authorization/CSRF-like handshake protection khi phù hợp.

Ví dụ Configurator kiểm tra Origin cho một ứng dụng chỉ có một frontend origin:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public final class StrictOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        return "https://app.example.com".equals(originHeaderValue);
    }
}
~~~

Đăng ký Configurator với Endpoint:

~~~java
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint(
    value = "/private-events",
    configurator = StrictOriginConfigurator.class
)
public class PrivateEventsEndpoint {
    // @OnOpen, @OnMessage, ... và logic auth riêng.
}
~~~

Đây chỉ là **kiểm tra Origin**, chưa phải cơ chế login. Client không phải browser có thể tự đặt hoặc giả mạo Origin, vì thế phải tiếp tục dùng authentication, authorization và network controls. Nếu có nhiều Origin hợp lệ, phải so khớp URL được chuẩn hóa theo chính sách, tránh chấp nhận suffix mơ hồ như *.example.com khi không kiểm soát mọi subdomain.

### Những biện pháp liên quan

- Dùng **wss://** và cookie Secure, HttpOnly, SameSite phù hợp với flow thật.
- Giới hạn các Origin browser được phép trong handshake.
- Không đặt access token dài hạn trong query string vì có thể bị ghi vào access log hoặc telemetry.
- Nếu dùng token ngắn hạn cho handshake, xác minh nó có thời hạn, audience, gắn với người dùng/phiên và không bị phát lại tùy ý.
- Thực hiện phân quyền từng subscribe, channel, object ID và message.
- Validate JSON schema, kích thước, số thao tác mỗi giây và nội dung.
- Sau khi logout hoặc quyền bị thu hồi, đóng connection hoặc bảo đảm message mới không còn được xử lý với quyền cũ.

Không dùng Sec-WebSocket-Key như CSRF token: giá trị này phục vụ handshake protocol, **không xác thực người dùng** và không thay thế CSRF/CSWSH protection.

## 11. Subprotocol, extension và định dạng message

WebSocket chỉ định nghĩa đường truyền message. **Ý nghĩa của payload** do ứng dụng quyết định. Ví dụ ứng dụng orders có thể dùng JSON với các trường type, requestId, channel và payload:

~~~json
{
  "type": "subscribe",
  "requestId": "req-100",
  "channel": "order-status",
  "orderId": "42"
}
~~~

Khi nhận message trên, server phải kiểm tra client có quyền xem order 42 trước khi đăng ký nhận thông báo; không tin orderId do client tự gửi là bằng chứng sở hữu.

### Sec-WebSocket-Protocol

Ứng dụng có thể thương lượng một **subprotocol** trong handshake, chẳng hạn orders.v1. Client đưa ra danh sách subprotocol hỗ trợ, server chọn một giá trị phù hợp theo cấu hình Endpoint:

~~~java
@ServerEndpoint(
    value = "/events",
    subprotocols = {"orders.v1"}
)
public class EventsEndpoint {
    // Xử lý message theo hợp đồng orders.v1.
}
~~~

~~~javascript
const socket = new WebSocket(
  "wss://app.example.com/orders/events",
  ["orders.v1"]
);
~~~

Không dùng subprotocol như một kênh giấu mật khẩu hoặc bearer token. Nếu hợp đồng message thay đổi không tương thích, version subprotocol/schema rõ ràng giúp kiểm tra khả năng tương thích giữa client cũ và backend mới.

### Extensions và compression

WebSocket có thể thương lượng extension như **permessage-deflate** khi stack hai phía hỗ trợ. Compression giảm băng thông cho text nhưng làm tăng CPU, memory và có thể có rủi ro side channel trong những trường hợp trộn dữ liệu bí mật với dữ liệu do attacker kiểm soát.

Không bật compression vô điều kiện trên mọi endpoint; cân nhắc kích thước message, dữ liệu nhạy cảm, CPU load, khả năng proxy và hành vi của implementation Tomcat đang chạy. Đừng giả định cấu hình HTTP gzip của DefaultServlet tự áp dụng cho mọi WebSocket frame.

## 12. Giới hạn tài nguyên của WebSocket trong Tomcat

Với WebSocket, giữ 20.000 connection chủ yếu rảnh có mô hình tiêu thụ tài nguyên khác với xử lý 20.000 HTTP request ngắn. Một connection vẫn cần socket/file descriptor, TLS state, WebSocket session, buffer và state của ứng dụng. **Số connection, kích thước message và outbound backlog** là ba loại giới hạn độc lập.

| Tài nguyên | Rủi ro | Hàng rào nên có |
|---|---|---|
| Socket/file descriptor | Quá nhiều connection dài hạn | Proxy/Connector connection limits, OS ulimit và per-user connection quota |
| TLS state/buffers | Connection idle vẫn có memory footprint | Connection capacity planning, timeout và load shedding |
| Text/binary message buffer | Client gửi message quá lớn | WebSocketContainer/Session buffer limits |
| Callback threads | Xử lý message blocking lâu | Worker/Executor, async processing, giới hạn nghiệp vụ |
| Outbound queue | Client nhận chậm, server gửi nhanh | Bounded queue và slow-consumer policy |
| Message frequency | Spam nhiều message nhỏ | Per-connection/user rate limit |
| CPU | JSON parse, serialization, compression, crypto | Payload schema/depth limits và worker quota |
| Cluster | Một node chứa quá nhiều connection | Load distribution, per-node connection budget và admission control |

### Cấu hình chuẩn qua ServerContainer

Khi WebSocket server container được khởi tạo cho web application, có thể lấy từ ServletContext theo tên attribute chuẩn:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.websocket.server.ServerContainer;

ServerContainer websocketContainer =
    (ServerContainer) servletContext.getAttribute(
        "jakarta.websocket.server.ServerContainer");

if (websocketContainer == null) {
    throw new IllegalStateException("WebSocket server container unavailable");
}

websocketContainer.setDefaultMaxSessionIdleTimeout(120_000L);
websocketContainer.setDefaultMaxTextMessageBufferSize(32 * 1024);
websocketContainer.setDefaultMaxBinaryMessageBufferSize(64 * 1024);
~~~

Đoạn này minh họa việc cấu hình từ code khởi tạo web application khi biến servletContext đã có; nó không tự định nghĩa một ServletContextListener hoàn chỉnh. Giới hạn mặc định áp dụng theo hợp đồng Jakarta WebSocket cho các session liên quan, có thể được override ở mức Session/Endpoint. **Đây không phải giới hạn byte của HTTP POST** và không thay thế rate limit, message schema hoặc size limit của proxy.

Khi triển khai thực tế, xác nhận WebSocket runtime đã được khởi tạo trước khi gọi và kiểm tra các giá trị có hiệu lực theo đúng phiên bản Tomcat/Jakarta WebSocket. Đối với các thuộc tính nội bộ của implementation Tomcat, cần xem tài liệu WebSocket How-To đúng nhánh và không sao chép tùy tiện thiết lập từ các bản Tomcat cũ.

### Backpressure và AsyncRemote

Một client đọc chậm trong khi server liên tục gửi event có thể khiến dữ liệu chờ gửi tăng. Đổi từ BasicRemote sang AsyncRemote **không tự tạo backpressure hữu hạn**.

~~~java
import jakarta.websocket.Session;

public void sendUpdate(Session session, String payload) {
    if (session == null || !session.isOpen()) {
        return;
    }

    session.getAsyncRemote().setSendTimeout(5_000L);
    session.getAsyncRemote().sendText(payload, result -> {
        if (!result.isOK()) {
            // Ghi metric, phân loại lỗi và dọn connection theo policy.
        }
    });
}
~~~

Ví dụ chỉ minh họa completion callback và send timeout. Production cần **giới hạn số byte/message đang chờ theo connection**, tránh phát lệnh send chồng chéo không được điều phối và lựa chọn cách xử lý slow consumer: bỏ event có thể bỏ, gom latest-state, báo quá tải hoặc đóng connection theo policy. Không cho một client chậm kéo đầy heap của toàn JVM.

### Heartbeat, idle timeout và Ping/Pong

Tomcat và proxy có thể đóng connection không hoạt động đủ lâu. WebSocket Ping/Pong control frames giúp kiểm tra liveness và duy trì luồng dữ liệu qua một số proxy. WebSocket API của browser thường tự xử lý Pong ở lớp protocol nhưng **không cho JavaScript gửi control-frame Ping trực tiếp**.

Ứng dụng có thể dùng heartbeat ở tầng JSON nếu cần đo liveness từ JS; nhưng thông điệp này **không thay** protocol Ping/Pong và phải giới hạn tần suất. Đồng bộ thời gian giữa:

- Server idle timeout của WebSocket Session.
- Read/idle timeout của reverse proxy hoặc load balancer.
- Khoảng heartbeat và ngưỡng phát hiện mất kết nối.
- Thời gian retry/backoff của client.

Không đặt heartbeat quá ngắn làm mọi client gửi flood, cũng không đặt proxy timeout ngắn hơn khoảng im lặng dự kiến để rồi kết nối bị đóng ngẫu nhiên.

## 13. Reverse proxy, TLS và WebSocket Upgrade

Trong production, browser thường dùng **wss://app.example.com** qua HTTPS port 443. TLS có thể kết thúc tại reverse proxy, rồi proxy chuyển HTTP/1.1 Upgrade tới Tomcat Connector nội bộ, ví dụ port 8080. WebSocket **không bắt buộc mở một cổng TCP hoàn toàn riêng** nếu Connector và proxy hiện hữu có thể xử lý giao thức phù hợp.

~~~text
Browser
  wss://app.example.com/orders/echo :443
         |
         v
Reverse proxy / TLS termination
         |
         |  HTTP/1.1 Upgrade tới backend
         v
Tomcat HTTP Connector :8080
         |
         v
WAR /orders -> @ServerEndpoint("/echo")
~~~

### Ví dụ Nginx cho WebSocket qua HTTP/1.1

~~~nginx
# Khai báo map ở phạm vi http, không đặt bên trong location.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    # Cần cấu hình chứng chỉ TLS, hardening và các location khác.
    location /orders/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 90s;
        proxy_send_timeout 90s;
    }
}
~~~

Đây là **trích đoạn**, không phải cấu hình TLS hoàn chỉnh, và các timeout chỉ là giá trị minh họa. proxy_read_timeout thường là thời gian chờ giữa các hoạt động đọc từ upstream, **không phải giới hạn tổng thời lượng WebSocket connection**. Nếu ứng dụng có khoảng im lặng dài hơn, proxy có thể đóng connection; hãy thiết kế heartbeat và timeout thống nhất.

Kiểm tra các điểm:

1. Proxy có forward **Upgrade** và **Connection** đúng cho HTTP/1.1 backend không?
2. Route có giữ đúng context path /orders/echo hay vô tình rewrite thành /echo?
3. Host được forward có khớp virtual Host của Tomcat không?
4. Timeout/buffer/firewall có cho kết nối sống lâu không?
5. Nếu proxy terminate TLS, WebSocket endpoint có biết origin HTTPS gốc qua header do **proxy đáng tin cậy** cung cấp khi cần không?
6. Có nhiều tầng proxy, CDN, WAF hoặc API gateway không hỗ trợ WebSocket hoặc đang áp dụng chính sách riêng không?

Không tin X-Forwarded-For hoặc X-Forwarded-Proto do client trực tiếp gửi đến backend; chỉ chấp nhận từ lớp proxy đã được cấu hình và giới hạn mạng. Không mở cổng Tomcat backend ra Internet chỉ để xử lý lỗi Upgrade.

### HTTP/2 ở phía client, HTTP/1.1 ở phía backend

Trong một số topology, public proxy có thể nói HTTP/2 với client cho các request thường nhưng sử dụng **HTTP/1.1 Upgrade** cho WebSocket tới backend. Điều đó không đồng nghĩa Tomcat đang trực tiếp nhận extended CONNECT. Hãy kiểm tra protocol từng hop và cấu hình sản phẩm proxy/ingress đang dùng.

## 14. Kết nối dài hạn và vai trò của load balancer

Một khi handshake thành công, các frame của một WebSocket connection đi trên **cùng kết nối TCP/TLS đã thiết lập**, nên load balancer không chọn lại backend **cho từng message**. Việc lựa chọn backend xảy ra khi kết nối được tạo; các lần reconnect có thể rơi vào node khác.

Tình huống với hai node Tomcat:

~~~mermaid
flowchart TD
    B["Browser"] --> LB["Load balancer"]
    LB --> A["Tomcat node A"]
    LB --> C["Tomcat node B"]
    A --> SA["Local WebSocket sessions A"]
    C --> SB["Local WebSocket sessions B"]
    SA <--> BROKER["Shared event broker"]
    SB <--> BROKER
~~~

Nếu node A có 500 WebSocket sessions và node B có 700, những session đó là đối tượng runtime trong **hai JVM khác nhau**. Một lời gọi broadcast trên node A không tự động đến session trên node B.

### Vì sao cần message broker cho broadcast toàn cụm?

Ứng dụng chat/orders thường cần phát event cho người dùng có thể kết nối ở bất kỳ node nào. Cách phổ biến:

1. Service nghiệp vụ ghi thay đổi vào database hoặc event stream.
2. Một broker/pub-sub layer chuyển event tới các node cần thiết.
3. Mỗi node quản lý danh sách WebSocket sessions **cục bộ**.
4. Node gửi event tới những session cục bộ có subscription hợp lệ.
5. Client có cơ chế nhận diện event ID và bắt kịp dữ liệu nếu vừa bị disconnect.

Tomcat không tự cung cấp pub/sub bền vững cho WebSocket giữa các JVM. Dùng Redis Pub/Sub, Kafka, message broker khác hay một service chuyên dụng là quyết định kiến trúc; mỗi lựa chọn khác nhau về độ bền, ordering, retry và delivery semantics.

**Sticky session** có thể cần cho HTTP session nếu backend dùng session store local, nhưng sticky session **không giải quyết broadcast liên node**. Nó cũng không bảo đảm reconnect luôn vào đúng JVM sau khi node bị thay thế.

### Tính đúng đắn khi reconnect

Khi connection rớt, message đang gửi có thể chưa đến hoặc client đã nhận nhưng chưa xác nhận. Ứng dụng nên cân nhắc:

- Gắn **event ID/sequence** cho event quan trọng.
- Cung cấp cơ chế lấy lại snapshot hoặc events bị thiếu qua HTTP/stream.
- Có idempotency key cho hành động của client có thể gửi lại.
- Không tin một WebSocket connection đang OPEN là đồng nghĩa user đã nhìn thấy và xử lý mọi event.
- Có giới hạn retries/backoff để tránh reconnect storm khi một cụm đang bảo trì.

Đối với ứng dụng chỉ cần latest state, có thể gửi snapshot mới sau reconnect thay vì replay mọi event. Đối với tác vụ tài chính/đơn hàng, cần một kho sự kiện hoặc trạng thái bền vững thay vì dùng WebSocket như nguồn sự thật.

## 15. Redeploy, shutdown và graceful draining

Khi deploy WAR phiên bản mới, reload Context hoặc dừng Tomcat, các kết nối WebSocket lâu dài có thể bị đóng. Session WebSocket không được giả định tồn tại qua **redeploy hoặc JVM restart**, ngay cả khi HttpSession được lưu/replicate theo cơ chế khác.

Kế hoạch vận hành an toàn:

1. Đánh dấu node **không nhận handshake mới** tại load balancer trước khi dừng.
2. Nếu ứng dụng hỗ trợ, phát thông báo chuẩn bị reconnect hoặc close với code phù hợp, chẳng hạn 1001 (going away).
3. Giữ một khoảng drain có giới hạn cho message đang xử lý, không chờ vô thời hạn.
4. Đóng các sessions còn lại và giải phóng registry/threads/queue.
5. Deploy/start node mới; kiểm tra endpoint hoạt động và auth policy đúng.
6. Cho phép traffic mới, theo dõi handshake success, active connections và reconnect failure.
7. Với client, reconnect có backoff và khôi phục subscription/state theo event ID hoặc snapshot.

Không chỉ kiểm tra HTTP health endpoint trả 200. Một Servlet bình thường có thể khỏe trong khi WebSocket handshake bị proxy chặn hoặc message callback lỗi. Cần một phép thử **mở connection → gửi message hợp lệ → nhận phản hồi → đóng sạch**.

### Parallel deployment trong Tomcat

Tomcat hỗ trợ parallel deployment của web application thông qua các Context version. Session HTTP hiện có có thể tiếp tục gắn với Context version cũ theo quy tắc routing; WebSocket connections đã thiết lập cũng gắn với runtime Endpoint/Context đang phục vụ chúng. **Không giả định nâng cấp Context tự di chuyển một WebSocket session sống sang code của WAR mới.**

Trong lúc rollout, client cũ và mới có thể sử dụng hai phiên bản schema message. Dùng versioned protocol, kiểm tra tương thích và thời hạn drain để không tạo lỗi giữa frontend asset mới và backend cũ. Nếu ứng dụng cần subscription liên node, kiểm tra cả broker và các phiên bản node đang hoạt động.

## 16. Quan sát hoạt động và phát hiện sự cố WebSocket

Một ứng dụng WebSocket có thể có **nhiều kết nối đang mở nhưng rất ít HTTP request**. HTTP access log truyền thống thường giúp truy vết handshake, nhưng **không ghi một dòng cho mỗi WebSocket message**. Đừng dùng số request HTTP để ước lượng số message xử lý hoặc số client online.

Những chỉ số cần theo dõi:

| Lớp | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Proxy/ingress | Số handshake, status 101, handshake errors, active connections | Đường mạng và khả năng upgrade |
| Tomcat Connector | Connections, bytes, busy threads, errors | Công suất nhận kết nối và vận chuyển |
| WebSocket runtime/ứng dụng | Active sessions theo node/endpoint | Số connection sống tại một JVM |
| Application protocol | Messages in/out, rate, size, validation errors | Tải nghiệp vụ và request bất thường |
| Outbound sending | Pending messages/bytes, send timeout, slow-consumer disconnect | Áp lực backpressure |
| Connection lifecycle | Close codes, abnormal disconnects, session duration | Vấn đề mạng, idle timeout hoặc restart |
| Security | Origin denied, auth denied, subscription denied, rate limited | Chính sách handshake và message |
| Cluster/broker | Publish latency, subscriber lag, reconnect/replay failures | Độ trễ và nhất quán liên node |
| JVM/OS | Heap/GC, direct memory, file descriptors, CPU, network | Dung lượng và độ ổn định |

Tomcat có JMX/MBeans và metrics của Connector/JVM giúp quan sát phần nền; các chỉ số như **active WebSocket sessions và queue length theo kênh** thường cần ứng dụng hoặc monitoring agent bổ sung. Không giả định một MBean Tomcat duy nhất luôn cung cấp toàn bộ thông tin WebSocket qua mọi phiên bản.

### Ghi log có correlation ID, tránh lộ nội dung nhạy cảm

Một sự kiện chẩn đoán hữu ích:

~~~text
utc=2026-11-28T10:02:12Z
event=websocket_connection_closed
instance=tomcat-node-a
context=/orders
endpoint=/events
connection_ref=opaque-connection-47
principal_ref=masked-user-ref
close_code=1001
duration_ms=190532
outbound_queue_bytes=0
~~~

connection_ref là mã nội bộ không dùng làm chứng cứ xác thực. Không ghi nguyên JSESSIONID, bearer token, payload tin nhắn riêng tư, key xác thực hoặc password vào log. Nếu có request ID ở handshake, liên kết nó với mã connection nội bộ và các message audit được kiểm soát thay vì sao chép cookie.

Theo dõi abnormal closures 1006 từ phía client/ứng dụng đúng cách: 1006 là tình trạng quan sát, không phải mã close frame đã được peer gửi. Một spike 1006 có thể gắn với proxy idle timeout, mất mạng, deploy hoặc node crash; không kết luận là lỗi Endpoint ngay khi thấy con số này.

## 17. Kiểm thử từ client đến Tomcat

Kiểm thử WebSocket cần **client hiểu giao thức WebSocket thật**. Kiểm tra TCP port hoặc dùng một request HTTP GET thông thường không chứng minh handshake, message framing và close handshake hoạt động.

### Kiểm tra trực tiếp bằng browser DevTools

1. Mở trang test trên đúng domain; mở Developer Tools → Network.
2. Lọc theo WS/WebSocket nếu trình duyệt hỗ trợ; tạo kết nối đến endpoint.
3. Xác nhận request có đúng Host, path, Origin, cookie/credential phù hợp và protocol.
4. Nếu dùng HTTP/1.1 Upgrade, xem status 101 và các header Upgrade/Sec-WebSocket-Accept.
5. Mở tab Frames/Messages để xem message text/binary và thời điểm truyền.
6. Thử gửi text nhỏ, nhận echo; kiểm tra connection close đúng cách.
7. Thử dùng Origin không được phép trong test harness có quyền, kỳ vọng handshake bị từ chối.
8. Thử payload quá lớn, session không có quyền, message không hợp lệ và nhiều message liên tiếp.
9. Kiểm tra reconnect, session expiry, proxy idle timeout và shutdown node.

Ở HTTP/2 extended CONNECT, handshake sẽ không giống chuỗi status 101 HTTP/1.1. Tránh viết test cứng rằng mọi kết nối WebSocket hợp lệ phải có 101 mà không kiểm tra protocol đang dùng.

### Client dòng lệnh

Một công cụ có hỗ trợ WebSocket thực, ví dụ wscat hoặc websocat, có thể giúp gửi/nhận message trong môi trường staging. Ví dụ cú pháp với wscat:

~~~bash
wscat -c ws://127.0.0.1:8080/orders/echo
~~~

Sau khi kết nối, gửi:

~~~text
hello
~~~

Phản hồi dự kiến từ EchoEndpoint:

~~~text
echo: hello
~~~

Lệnh chỉ minh họa cú pháp khi công cụ đã được cài đúng cách. Không cài công cụ tùy ý lên production host nếu policy không cho phép; ưu tiên chạy ở máy test được cấp quyền. Khi cần authentication, dùng phương pháp của công cụ đã được phê duyệt để truyền credential an toàn, không đặt cookie/token thô trong command history hoặc tài liệu công khai.

### Ma trận test khuyến nghị

| Test | Kỳ vọng |
|---|---|
| HTTP/1.1 handshake hợp lệ | Upgrade/connection được chấp nhận |
| Sai URL hoặc Context | Không vào Endpoint; lỗi route rõ ràng |
| Thiếu/không hợp lệ credentials | Không nhận quyền; handshake hoặc message bị từ chối theo policy |
| Origin ngoài allowlist | Browser handshake bị từ chối |
| Message hợp lệ, dưới giới hạn | Nhận xử lý và phản hồi theo schema |
| Message quá lớn/JSON sai | Bị từ chối có kiểm soát, không làm đầy heap |
| Client gửi hàng loạt message | Rate/backpressure limit hoạt động |
| Client đọc chậm | Không tích lũy queue vô hạn |
| Proxy idle timeout | Heartbeat hoặc reconnect theo thiết kế |
| Kết nối trên nhiều node | Message routing và broadcast đúng |
| Restart/redeploy | Drain và reconnect/replay đúng; không mất state quan trọng |
| Logout trong khi socket đang mở | Không tiếp tục nhận event có quyền của tài khoản đã logout |
| HTTP endpoint bình thường | Không bị ảnh hưởng đáng kể khi WebSocket load tăng |

Các phép thử tải/concurrency phải dùng môi trường có quota và được phê duyệt. Không thử hàng nghìn WebSocket connections ngoài kế hoạch trên cluster production vì có thể chiếm tài nguyên của người dùng thật.

## 18. Chẩn đoán lỗi WebSocket theo tầng

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng ưu tiên |
|---|---|---|
| 404 khi bắt tay | Sai Context path, endpoint chưa được đăng ký, rewrite của proxy | Tomcat deploy log, endpoint mapping, Host/path |
| 400/426 tại handshake | Header Upgrade/Connection/Version sai, proxy không forward đúng | Request/response headers của từng hop |
| 401 hoặc redirect login | Cookie/token không hợp lệ hoặc endpoint yêu cầu xác thực | Authenticator/framework logs, cookie scope |
| 403 tại handshake | Origin bị chặn, WAF/Valve/authorization từ chối | Proxy rule log, configurator/security audit |
| 502/504 từ proxy | Backend không reachable, upstream timeout hoặc handshake bị lỗi | Proxy upstream address/status, Connector logs |
| 101 thành công nhưng không nhận message | Endpoint handler không match, send queue blocked, schema lỗi | Browser WS frames, Endpoint metrics |
| Ngắt sau khoảng thời gian cố định | Proxy idle timeout, WebSocket idle timeout, heartbeat sai | Connection duration, timeout config, close code |
| Browser thấy 1006 ngẫu nhiên | Network reset, proxy restart, JVM crash, mất kết nối không có close frame | Client timeline, proxy/system events |
| Hai node nhận event khác nhau | Không có pub/sub liên node hoặc subscription state cục bộ | Node metrics, broker logs, message IDs |
| CPU/heap tăng khi nhiều socket | Buffer, message size, compression, outbound queue hoặc shared registry | Heap/GC, connection count, queue length |
| Đăng xuất nhưng vẫn nhận event | WebSocket chưa bị thu hồi hoặc permission chỉ check lúc handshake | Auth lifecycle, session registry, per-message authorization |
| Sau redeploy client liên tục reconnect | Rollout chưa drain, retry thiếu backoff, URL/protocol mismatch | LB routing, reconnect metrics, build/protocol version |

### Quy trình khoanh vùng từng bước

1. Xác định URL chính xác, scheme ws/wss, Host, Context path và version app.
2. Lấy timestamp, client type, handshake status, headers và proxy upstream.
3. Đối chiếu Tomcat access/deploy log để biết request đã tới runtime nào.
4. Nếu handshake thất bại, kiểm tra HTTP route, TLS, Origin, session và security policy.
5. Nếu handshake thành công, xem WS frames và sự kiện @OnOpen/@OnMessage/@OnError/@OnClose.
6. Kiểm tra idle timeout, outbound send timeout, message size, CPU/memory và network resets.
7. Nếu là lỗi phát event, xác nhận broker/subscription và đúng user/tenant trên từng node.
8. Nếu liên quan deploy, kiểm tra drain, client reconnect và message protocol versions.
9. Sửa đúng tầng; xác minh lại cả ca hợp lệ và ca thiếu quyền.

## 19. Tình huống thực tế: 101 thành công nhưng sau 60 giây socket tự đóng

Một dashboard WebSocket trên Tomcat hoạt động tốt khi người dùng liên tục tương tác, nhưng khi không có event nào trong khoảng một phút thì client nhận close bất thường và bắt đầu reconnect. Kiểm tra ban đầu cho thấy:

- Endpoint /orders/events được đăng ký đúng, handshake HTTP/1.1 có 101.
- Tomcat không có error lớn và không có @OnError tương ứng với mọi lần đóng.
- Reverse proxy có idle/read timeout khoảng 60 giây.
- Ứng dụng không gửi heartbeat trong thời gian dashboard yên lặng.

**Nguyên nhân khả dĩ:** Proxy đóng connection vì không thấy upstream data trong thời gian quy định. Điều đó không phải Servlet session timeout hoặc lỗi mapping Endpoint.

**Cách chẩn đoán và sửa:**

1. Đo connection duration trong log/proxy metrics; xác nhận ngắt tập trung quanh cùng một ngưỡng.
2. Đọc proxy_read_timeout/idle timeout của toàn tuyến, gồm load balancer bên ngoài.
3. Xác nhận có Ping/Pong hoặc heartbeat app-level thực sự đi qua đường network.
4. Thiết kế heartbeat có interval nhỏ hơn timeout của tầng mạng với đủ headroom, tránh phát quá dày.
5. Nếu cần, điều chỉnh timeout proxy theo rủi ro và công suất connection, không để vô hạn.
6. Kiểm tra reconnect backoff và đảm bảo client lấy lại state sau reconnect.
7. Test cả lúc yên lặng, lúc mất mạng và lúc backend restart.

Một biến thể khác: tất cả client cùng reconnect khi deploy phiên bản mới. Khi đó nguyên nhân phù hợp hơn là **Tomcat Context shutdown/redeploy hoặc load balancer drain thiếu**, không phải chỉ tăng idle timeout.

## 20. Tình huống thực tế: chat chỉ nhận tin nhắn từ cùng một node

Ứng dụng chat deploy trên hai Tomcat node A và B. Người dùng kết nối vào A chỉ thấy tin của những người trên A, còn người dùng ở B chỉ thấy tin từ B. Mỗi node sử dụng một danh sách Session in-memory:

~~~text
Node A: open sessions [u1, u3, u5]
Node B: open sessions [u2, u4, u6]
~~~

Ứng dụng dùng Session.getOpenSessions() hoặc một registry cục bộ rồi gửi tới từng session. Cách này **chỉ biết các connection trong runtime hiện tại**, không tự truy cập sessions của JVM khác.

Hướng khắc phục:

1. Phân biệt **danh sách connection cục bộ** với **subscription toàn hệ thống**.
2. Đưa việc truyền event liên node qua broker/event bus được chọn theo yêu cầu độ bền và thứ tự.
3. Mỗi node chỉ gửi tới những WebSocket session tại JVM của nó sau khi kiểm tra quyền subscription.
4. Dùng message/event ID để tránh xử lý lặp hoặc phát hiện thiếu dữ liệu khi reconnect.
5. Test khi một node mất kết nối broker, restart hoặc client chuyển node.

Không dùng sticky session làm giải pháp chính: sticky routing có thể cố giữ một người dùng trên một node nhưng **không phát tin từ node này sang node kia**. Nếu ứng dụng yêu cầu phát tin đã gửi cho người dùng offline, cần thêm storage/replay; pub/sub thông thường không mặc nhiên lưu lại mọi message.

## 21. Checklist production cho WebSocket trên Tomcat

1. Xác định chức năng cần hai chiều thật hay HTTP polling/SSE đã phù hợp.
2. Đối chiếu Tomcat version và Jakarta WebSocket API tương ứng; tránh xung đột javax/jakarta và JAR trong WAR.
3. Đăng ký Endpoint đúng Context path và xác nhận route qua Host/proxy.
4. Kiểm tra handshake theo protocol thật: HTTP/1.1 Upgrade/101 hoặc cơ chế khác được stack hỗ trợ.
5. Sử dụng wss:// và kiểm tra TLS certificate, trust chain, Host và đường backend.
6. Chặn các Origin browser không được phép; không xem Origin là authentication cho non-browser clients.
7. Xác thực user/session ở handshake hoặc theo security integration; kiểm tra quyền từng subscribe/message.
8. Không gửi token dài hạn trong URL; không ghi Cookie/JSESSIONID/payload nhạy cảm vào log.
9. Đặt max text/binary message buffer size, validate schema và số message mỗi giây.
10. Giới hạn số connection mỗi user/tenant/IP theo threat model, có tính đến NAT.
11. Thiết kế outbound queue hữu hạn, send timeout và slow-consumer policy.
12. Đồng bộ heartbeat, WebSocket Session idle timeout và proxy/load balancer idle timeout.
13. Không chạy tác vụ blocking dài trong WebSocket callback nếu nó làm nghẽn thread/IO.
14. Nếu có nhiều JVM, thiết kế broker/pub-sub và trạng thái/authorization subscription phù hợp.
15. Có reconnect với backoff, message ID/snapshot/replay tùy nghiệp vụ.
16. Khi logout, token hết hạn hoặc quyền thay đổi, bảo đảm connection không tiếp tục nhận dữ liệu trái phép.
17. Khi rolling deploy, drain handshake, đóng socket và kiểm thử client reconnect.
18. Theo dõi active connections, message rate, close codes, abnormal closures, heap/GC và outbound backlog.
19. Kiểm thử cả WebSocket và HTTP APIs bình thường khi tải WebSocket tăng.
20. Lặp lại regression test sau khi nâng cấp Tomcat, JVM, proxy, framework security hoặc protocol schema.

## 22. Tài liệu tham khảo

- RFC 6455 — The WebSocket Protocol: https://www.rfc-editor.org/rfc/rfc6455
- RFC 8441 — Bootstrapping WebSockets with HTTP/2: https://www.rfc-editor.org/rfc/rfc8441
- Jakarta WebSocket Specification và API: https://jakarta.ee/specifications/websocket/
- Apache Tomcat 10.1 — WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html

Các URL là tài liệu tham chiếu để tiếp tục tra cứu, **không thay thế việc kiểm tra đúng nhánh và bản vá** Tomcat/JDK/proxy đang chạy. Khi sử dụng Tomcat 9, cần dùng tài liệu và API javax.websocket tương ứng; Tomcat 10.1/11 dùng Jakarta namespace với phiên bản API do container hỗ trợ. Những thuộc tính cấu hình WebSocket nội bộ của Tomcat có thể thay đổi theo phiên bản.

## Kết luận

**Tomcat đóng vai trò WebSocket server runtime**: nhận HTTP handshake qua Connector, chuyển kết nối sang giao thức WebSocket khi hợp lệ, xử lý frames và điều phối callback của Endpoint trong WAR. Sau handshake, một message WebSocket **không phải** HTTP request riêng, và một WebSocket Session **không phải** HttpSession. Vì kết nối sống lâu, vận hành phải tính thêm tài nguyên socket/buffer/queue, heartbeat, close, reconnect, chính sách Origin/auth và phân quyền từng message. Khi chạy nhiều Tomcat node, cần một lớp phân phối sự kiện/khôi phục state riêng cho các yêu cầu toàn cụm. Thiết kế thành công là thiết kế mà **handshake được bảo vệ, dữ liệu đúng quyền, slow clients không gây cạn tài nguyên, và hệ thống phục hồi được khi proxy hoặc Tomcat node thay đổi**.
