# Endpoint, phiên WebSocket và vòng đời kết nối

Trong ứng dụng Java web chạy trên **Apache Tomcat**, WebSocket cho phép client và server trao đổi dữ liệu **hai chiều, gần thời gian thực trên một kết nối duy trì lâu dài**. Khác với HTTP request/response truyền thống, sau khi kết nối WebSocket được thiết lập, cả client lẫn server đều có thể chủ động gửi message. Điều này phù hợp cho chat, thông báo tức thời, dashboard giám sát, bảng cộng tác, trò chơi hoặc trạng thái tiến trình.

Tomcat cung cấp WebSocket implementation theo API Java/Jakarta tương ứng với phiên bản container. Để vận hành đúng, cần hiểu ba đối tượng trọng tâm:

- **Endpoint:** điểm xử lý logic WebSocket của ứng dụng; xác định đường dẫn và các callback.
- **WebSocket Session:** một kết nối WebSocket cụ thể với client, khác với HTTP HttpSession.
- **Vòng đời kết nối:** từ HTTP handshake/upgrade, mở session, trao đổi message đến đóng kết nối và dọn tài nguyên.

Bài học thuộc chương **WebSocket** trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung vào cơ chế Endpoint, Session và lifecycle, đồng thời kết nối với những yêu cầu vận hành Tomcat production: TLS, proxy, thread/concurrency, bảo mật, load balancing, logging và troubleshooting.

## 1. WebSocket giải quyết vấn đề gì?

HTTP truyền thống thường theo mẫu:

~~~text
Client -> HTTP request  -> Server
Client <- HTTP response <- Server
Request kết thúc; các request sau là các trao đổi riêng
~~~

Với nhu cầu cập nhật liên tục, một ứng dụng có thể dùng polling hoặc long polling. Nhưng việc định kỳ tạo request có thể gây lãng phí, tăng latency hoặc khiến code phức tạp.

WebSocket cung cấp một kênh lâu dài:

~~~mermaid
sequenceDiagram
    participant C as Browser / WebSocket client
    participant T as Tomcat WebSocket endpoint

    C->>T: HTTP opening handshake
    T-->>C: HTTP 101 Switching Protocols
    C->>T: WebSocket message A
    T-->>C: WebSocket message B
    T-->>C: Server push event C
    C->>T: WebSocket message D
    C->>T: Close frame
    T-->>C: Close frame
~~~

Sau handshake thành công, dữ liệu đi qua **WebSocket frames** trên kết nối đã nâng cấp; mỗi message không phải là một HTTP request độc lập.

### 1.1. Những trường hợp sử dụng phù hợp

- Chat và các thông báo cần đẩy dữ liệu tức thời.
- Dashboard giám sát cập nhật nhiều lần trong một phút/giây.
- Theo dõi tiến trình một tác vụ dài.
- Ứng dụng cộng tác cần đồng bộ trạng thái giữa nhiều người.
- Luồng sự kiện tương tác hai chiều.

Không nhất thiết phải dùng WebSocket cho mọi trường hợp real-time. Nếu chỉ cần server gửi dữ liệu một chiều, **Server-Sent Events (SSE)** có thể đơn giản hơn. Nếu tải thấp và tần suất cập nhật thưa, HTTP polling có thể dễ mở rộng và vận hành hơn.

### 1.2. WebSocket không thay thế HTTP API

Một ứng dụng thường kết hợp:

~~~text
REST API: tạo đơn hàng, lấy dữ liệu ban đầu, lưu dữ liệu
WebSocket: thông báo có đơn hàng mới, trạng thái thay đổi, tin nhắn
~~~

Với thao tác nghiệp vụ cần transaction, idempotency và retry, REST/HTTP có thể vẫn là điểm thực hiện chính; WebSocket chỉ phát sự kiện đã được xác nhận. Đừng để một event WebSocket được hiểu nhầm thành một giao dịch đã commit thành công.

## 2. WebSocket nằm ở đâu trong Tomcat?

Ở tầng web container:

~~~mermaid
flowchart TD
    Client["Client ws:// hoặc wss://"]
    Connector["Tomcat HTTP Connector"]
    Handshake["WebSocket handshake / upgrade"]
    Endpoint["ServerEndpoint hoặc Endpoint"]
    Session["WebSocket Session"]
    App["Service, DB, messaging, cache"]

    Client --> Connector
    Connector --> Handshake
    Handshake --> Endpoint
    Endpoint --> Session
    Endpoint --> App
~~~

Đầu tiên client kết nối tới HTTP Connector của Tomcat. Khi request hợp lệ cho WebSocket endpoint, Tomcat có thể thực hiện chuyển từ HTTP sang giao thức WebSocket, tạo session và giao quyền xử lý message cho endpoint của ứng dụng.

Sau khi upgrade, connection tiếp tục được Tomcat quản lý nhưng **không còn theo mô hình một Servlet request mới cho từng WebSocket message**.

### 2.1. Các tầng cần tách biệt

| Tầng | Trách nhiệm |
|---|---|
| HTTP Connector | Tiếp nhận TCP/TLS, phân tích opening handshake |
| WebSocket implementation | Xác minh handshake, điều khiển frame, ping/pong, close |
| Endpoint | Nhận callback kết nối và message |
| WebSocket Session | Đại diện một peer connection, hỗ trợ gửi/đóng và metadata |
| Service ứng dụng | Kiểm tra quyền nghiệp vụ, quản lý room/subscription và xử lý dữ liệu |

Một Endpoint không cần tự đọc raw TCP frame; implementation WebSocket của Tomcat làm phần giao thức đó. Ứng dụng chỉ cần xử lý message và chính sách kết nối ở mức API.

## 3. Opening handshake: HTTP trước, WebSocket sau

Với WebSocket qua HTTP/1.1, client bắt đầu bằng request upgrade.

Ví dụ minh họa:

~~~http
GET /orders/ws/updates HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
~~~

Server chấp nhận sẽ phản hồi tương tự:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Các giá trị khóa trong ví dụ là giá trị tài liệu minh họa theo giao thức, **không phải token đăng nhập**.

Những điểm chính:

1. URL ban đầu là HTTP(S) và có một đường dẫn endpoint.
2. Các header upgrade/handshake cần đúng.
3. Tomcat xác định ứng dụng/endpoint phù hợp.
4. Các bước authentication, origin/subprotocol hoặc policy tương ứng phải được áp dụng.
5. Nếu chấp nhận, kết nối HTTP/1.1 chuyển sang WebSocket với status **101**.
6. Nếu thất bại trước upgrade, server có thể trả status HTTP thông thường như 400, 401, 403 hoặc 404 tùy nguyên nhân.

Với các giao thức HTTP mới hơn, có những cơ chế thiết lập WebSocket khác như extended CONNECT theo RFC tương ứng. **Không giả định mọi proxy, trình duyệt và Tomcat đều hỗ trợ WebSocket qua HTTP/2 theo cùng một cách**; ví dụ ở đây dùng HTTP/1.1 upgrade phổ biến.

### 3.1. ws:// và wss://

| Scheme | Ý nghĩa | Khuyến nghị |
|---|---|---|
| ws:// | WebSocket không dùng TLS ở chặng hiện tại | Chỉ cân nhắc trong mạng thử nghiệm hoặc kênh nội bộ được đánh giá bảo mật |
| wss:// | WebSocket qua TLS | Dùng khi client truy cập qua Internet hoặc trang HTTPS |

Khi trang web được phục vụ qua HTTPS, client trình duyệt thông thường nên kết nối bằng **wss://** để tránh mixed-content và bảo đảm confidentiality/integrity ở chặng public.

### 3.2. Context path và endpoint path

Giả sử WAR **orders.war** được deploy tại Context **/orders**, còn endpoint khai báo:

~~~java
@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {
    // Các callback
}
~~~

URL public thông thường là:

~~~text
wss://app.example.com/orders/ws/updates
                     ^^^^^^^ ^^^^^^^^^^^
                     Context Endpoint path
~~~

Nếu application deploy dưới ROOT Context, đường dẫn sẽ khác. Không hardcode đường dẫn thiếu context path nếu ứng dụng có thể chạy ở nhiều môi trường.

### 3.3. Header Upgrade không phải authentication

Việc một client gửi **Upgrade: websocket** chỉ yêu cầu đổi giao thức. Nó **không chứng minh danh tính**, không cấp role và không kiểm tra quyền truy cập room/dữ liệu.

Handshake hợp lệ về kỹ thuật vẫn cần những lớp kiểm soát bảo mật phù hợp.

## 4. Hai mô hình Endpoint của Jakarta WebSocket

API server hỗ trợ hai cách tổ chức chủ yếu:

| Cách | Tính chất | Khi phù hợp |
|---|---|---|
| Annotated Endpoint | Dùng @ServerEndpoint và callback @OnOpen/@OnMessage/... | Dễ học, ít boilerplate |
| Programmatic Endpoint | Kế thừa Endpoint và đăng ký bằng ServerEndpointConfig/ServerContainer | Cần cấu hình linh hoạt, lifecycle/integration đặc biệt |

Hai cách đều dùng **jakarta.websocket.Session** ở Tomcat thuộc dòng Jakarta và đều có vòng đời kết nối tương tự.

### 4.1. Phiên bản Javax và Jakarta

Với Tomcat 9, API thường ở namespace:

~~~java
import javax.websocket.Session;
import javax.websocket.server.ServerEndpoint;
~~~

Với Tomcat 10.1+:

~~~java
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
~~~

Tomcat 9 và Tomcat 10.1 không cùng namespace Servlet/WebSocket API. Một WAR sử dụng javax.websocket thường cần được chuyển đổi source/dependencies phù hợp trước khi deploy lên dòng Tomcat Jakarta.

Ứng dụng nên khai báo WebSocket API ở dependency compile theo cách **không đóng gói bản API trùng với bản container cung cấp** (ví dụ scope provided khi dùng Maven), theo đúng phiên bản Tomcat mục tiêu.

## 5. Ví dụ Annotated Endpoint hoàn chỉnh

Ví dụ một Echo Endpoint tối giản trên Tomcat 10.1+:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/echo")
public class EchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(EchoEndpoint.class.getName());

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(16 * 1024);

        LOG.info("WebSocket opened: id=" + session.getId());
    }

    @OnMessage
    public void onText(String text, Session session) {
        if (text == null) {
            return;
        }

        session.getAsyncRemote().sendText(
            "echo: " + text,
            result -> {
                if (!result.isOK()) {
                    LOG.warning(
                        "WebSocket send failed: id="
                        + session.getId());
                }
            }
        );
    }

    @OnError
    public void onError(Session session, Throwable error) {
        String id = session == null ? "<unknown>" : session.getId();

        LOG.log(Level.WARNING,
                "WebSocket error: id=" + id,
                error);
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        LOG.info("WebSocket closed: id=" + session.getId()
                + ", code=" + reason.getCloseCode().getCode());
    }
}
~~~

Với WAR ở Context **/orders**, một browser client có thể kết nối:

~~~javascript
const socket = new WebSocket(
  "wss://app.example.com/orders/ws/echo"
);

socket.addEventListener("open", () => {
  socket.send("hello Tomcat");
});

socket.addEventListener("message", event => {
  console.log("received:", event.data);
});

socket.addEventListener("close", event => {
  console.log("closed:", event.code, event.reason);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});
~~~

Đây là ví dụ học tập, **không phải endpoint production hoàn chỉnh**: chưa có xác thực, kiểm tra dữ liệu nghiệp vụ, quota, distributed messaging hay quản lý slow consumers.

### 5.1. Vì sao dùng @OnOpen?

**@OnOpen** được gọi sau khi endpoint và WebSocket Session được thiết lập thành công. Đây là thời điểm phù hợp để:

- Ghi event kết nối vào log/metrics.
- Đặt idle timeout và một số giới hạn session.
- Xác nhận trạng thái danh tính hoặc subscription ở tầng ứng dụng.
- Đăng ký session vào registry nếu cần phát sự kiện.
- Khởi tạo resource **thuộc riêng connection**, nếu ứng dụng thật sự cần.

Không nên chạy truy vấn blocking rất lâu trong @OnOpen hoặc thực hiện công việc có thể làm cạn tài nguyên Connector/worker threads.

### 5.2. Vì sao dùng @OnMessage?

**@OnMessage** nhận nội dung WebSocket message tương ứng kiểu handler. Trong ví dụ, handler nhận text message và gửi phản hồi bằng **AsyncRemote**.

Không coi message đã nhận là đáng tin: phải kiểm tra loại message, kích thước, cấu trúc JSON, role, quyền trên room/object, và giới hạn tần suất nếu cần.

### 5.3. Vì sao phải có @OnError?

**@OnError** cho phép quan sát lỗi trong quá trình xử lý endpoint hoặc kết nối. Tuy nhiên:

- Không phải mọi network failure sẽ được phát hiện ngay.
- @OnError không nhất thiết đồng nghĩa session đã đóng.
- Lỗi có thể xảy ra trong khi gửi asynchronous; cần xử lý kết quả send.
- Không được để việc ghi log lỗi lại làm lộ payload, token hoặc dữ liệu cá nhân.

### 5.4. Vì sao phải có @OnClose?

**@OnClose** là nơi dọn tài nguyên theo connection: loại session khỏi registry, hủy subscription, cập nhật metric, giải phóng tham chiếu và tài nguyên liên quan.

Phải viết cleanup **idempotent** vì lỗi và đường đóng kết nối có thể xuất hiện theo thứ tự khác nhau. Đồng thời phải tính đến việc TCP bị cắt bất ngờ: callback đóng chỉ xảy ra khi container nhận biết kết nối đã kết thúc; có thể có độ trễ đáng kể.

## 6. Lifecycle của một kết nối WebSocket

Có thể mô hình hóa vòng đời:

~~~mermaid
stateDiagram-v2
    [*] --> HttpHandshake
    HttpHandshake --> Rejected: HTTP error / reject
    HttpHandshake --> Open: Upgrade accepted
    Rejected --> [*]
    Open --> Open: Receive / send message
    Open --> Open: Ping / pong
    Open --> Closing: Local close hoặc peer close
    Open --> Closing: Fatal error / timeout detected
    Closing --> Closed: Close handshake hoặc transport ends
    Closed --> [*]
~~~

Trong thuật toán thực tế, lỗi có thể xảy ra ở bất kỳ giai đoạn nào và có những hành vi không được đảm bảo chỉ bằng sơ đồ.

### 6.1. Trước @OnOpen

- Client mở TCP/TLS connection.
- Gửi HTTP opening handshake.
- Tomcat và các thành phần bảo mật/handshake liên quan kiểm tra request.
- Nếu handshake bị từ chối, **không tạo WebSocket Session mở** cho endpoint và @OnOpen không được gọi.

Vì vậy, một lỗi HTTP 401/403 trong handshake không thể được xử lý hoàn toàn bằng @OnMessage của endpoint.

### 6.2. Trong trạng thái mở

Endpoint có thể nhận nhiều message trong một kết nối. Các message có thể được gửi bởi client hoặc server; chúng có thể chứa text/binary payload, còn ping/pong là WebSocket control frames.

**Session ID** chỉ đại diện connection trong phạm vi API/container; không phải user ID, session login token hoặc một định danh lâu dài cho nghiệp vụ.

### 6.3. Khi đóng kết nối

Đóng chuẩn thường liên quan đến WebSocket Close frame và close handshake. Khi phía peer hoặc application yêu cầu đóng, container chuyển sang trạng thái kết thúc, rồi xử lý cleanup.

Khi mạng bị mất đột ngột, không nhất thiết có Close frame; một phía có thể chưa biết peer đã biến mất cho đến khi phát hiện lỗi đọc/ghi, heartbeat hoặc idle timeout.

## 7. WebSocket Session khác HTTP HttpSession

Đây là điểm rất dễ gây lỗi khi xây dựng tính năng chat hoặc notification.

| Đặc điểm | WebSocket Session | HTTP HttpSession |
|---|---|---|
| Class API | jakarta.websocket.Session | jakarta.servlet.http.HttpSession |
| Đại diện | Một kết nối WebSocket | Phiên HTTP phía server thường gắn với session cookie |
| Tạo khi | WebSocket handshake thành công | Ứng dụng/container tạo HTTP session theo nhu cầu |
| ID | session.getId() | httpSession.getId() |
| Kết thúc | Close/transport failure/timeout | Invalidate/timeout của HTTP session |
| Vai trò | Gửi/nhận WebSocket, metadata connection | Lưu trạng thái phiên web theo thiết kế |
| Quan hệ với user | Có thể gắn Principal nhưng không đồng nhất user | Có thể chứa login/session state |

**Một user có thể mở nhiều WebSocket Session**: nhiều tab, thiết bị hoặc reconnect. Một HTTP session có thể liên hệ với nhiều WebSocket connections, nhưng không được suy ra mỗi HttpSession tương ứng một WebSocket Session.

### 7.1. Các API quan trọng trên WebSocket Session

~~~java
String id = session.getId();
boolean open = session.isOpen();

session.getRequestURI();
session.getPathParameters();
session.getRequestParameterMap();

session.getUserPrincipal();
session.getNegotiatedSubprotocol();
session.getNegotiatedExtensions();

session.getBasicRemote();
session.getAsyncRemote();

session.setMaxIdleTimeout(60_000L);
session.getMaxIdleTimeout();

session.close();
~~~

Không phải mọi property đều có giá trị; ví dụ getUserPrincipal() có thể trả null khi endpoint không có cơ chế xác thực.

### 7.2. userProperties để lưu metadata ngắn hạn

Session cung cấp map metadata:

~~~java
session.getUserProperties().put("roomId", "room-123");

Object roomId =
        session.getUserProperties().get("roomId");
~~~

Nên lưu những giá trị **nhỏ, cần thiết và thuộc connection** như roomId, subscription ID hoặc user ID đã được xác minh.

Không đặt password, token bí mật, entity chứa dữ liệu nhạy cảm hoặc object lớn vào userProperties. Khi kết nối kết thúc, cần giải phóng tham chiếu và resource liên quan theo lifecycle.

### 7.3. HttpSession logout có tự đóng WebSocket không?

**Không nên giả định** invalidating HttpSession hoặc logout HTTP sẽ lập tức đóng mọi kết nối WebSocket đã được thiết lập. Việc xác thực handshake chỉ là một thời điểm; connection đã mở có thể tồn tại lâu hơn thay đổi quyền.

Nếu ứng dụng cần revoke quyền ngay:

1. Liên kết các WebSocket Session đang mở với user/session identity phù hợp.
2. Khi logout/revoke, phát sự kiện đóng connection có liên quan.
3. Kiểm tra authorization cho từng message hoặc mỗi thao tác nhạy cảm.
4. Thực hiện cleanup và không để token/role cũ tiếp tục điều khiển nghiệp vụ.

Với nhiều node Tomcat, logout/revoke cần được truyền tới những node khác qua cơ chế chia sẻ sự kiện.

## 8. Vòng đời của Endpoint instance và thread safety

Theo mô hình annotated endpoint thông thường, WebSocket container tạo **một Endpoint instance cho mỗi peer connection**. Điều này làm field của instance có thể phù hợp cho một số state chỉ thuộc connection.

Ví dụ:

~~~java
@ServerEndpoint("/ws/counter")
public class CounterEndpoint {

    private long received;

    @OnMessage
    public String onText(String text) {
        received++;
        return "messages=" + received;
    }
}
~~~

Đây là ví dụ minh họa, không phải một giải pháp đồng thời tổng quát cho mọi runtime/extension.

### 8.1. Custom Configurator có thể thay đổi quy tắc instance

Một cấu hình programmatic hoặc **ServerEndpointConfig.Configurator** có thể tùy biến cách tạo Endpoint instance. Nếu application chủ động trả về một singleton instance cho nhiều kết nối, dữ liệu trong field instance có thể trở thành shared mutable state.

Không giả định mọi @ServerEndpoint đều được cô lập theo connection nếu project đã thay đổi cơ chế khởi tạo endpoint.

### 8.2. Static fields luôn cần xem xét tính đồng thời

Ví dụ registry:

~~~java
private static final Map<String, Session> SESSIONS =
        new ConcurrentHashMap<>();
~~~

Nhiều connection có thể thêm/xóa cùng lúc, vì vậy dùng HashMap thường với mutation đồng thời không an toàn.

ConcurrentHashMap chỉ giúp bảo vệ các thao tác map theo hợp đồng concurrency của nó; **không tự bảo đảm WebSocket send an toàn**, không kiểm soát backpressure và không đồng bộ dữ liệu nghiệp vụ trong database.

### 8.3. Callback không đồng nghĩa một thread cố định

Các callback của cùng một session không nên được thiết kế dựa trên giả định "luôn được gọi trên cùng thread". Server container quản lý các thread phục vụ I/O và dispatch.

Một Endpoint dùng thêm scheduler, async send callback hoặc message broker có thể có công việc song song với callback nhận message. Vì vậy, mọi shared state cần được thiết kế thread-safe và có lifecycle rõ ràng.

Không sử dụng **ThreadLocal** làm nơi lưu connection identity xuyên nhiều WebSocket messages; callback sau có thể chạy trên thread khác, còn thread của Tomcat thường được tái sử dụng.

## 9. Nhận text và binary message

WebSocket có thể mang text hoặc binary data. API endpoint có nhiều kiểu message handler.

### 9.1. Text message

~~~java
@OnMessage
public void onText(String text, Session session) {
    // Parse JSON, kiểm tra quyền và xử lý nghiệp vụ
}
~~~

Text payload thường chứa JSON, nhưng JSON **không tự được WebSocket xác minh**. Hãy kiểm tra schema, độ dài, kiểu dữ liệu, thứ tự event và các giá trị cho phép.

### 9.2. Binary message

~~~java
@OnMessage
public void onBinary(
        java.nio.ByteBuffer payload,
        Session session) {

    int bytes = payload.remaining();
    // Xử lý binary theo protocol riêng của ứng dụng.
}
~~~

Không mặc định mọi binary message là ảnh, file hoặc dữ liệu được nén. Cần xác định content format ở mức application protocol.

### 9.3. Whole message và partial message

Một WebSocket message có thể gồm nhiều frames. API cho phép xử lý message ở dạng **whole** hoặc **partial**, tùy handler.

Ví dụ một handler partial text theo kiểu minh họa:

~~~java
@OnMessage
public void onPartialText(
        String fragment,
        boolean last,
        Session session) {

    // Tích lũy dữ liệu có giới hạn theo connection,
    // xử lý khi last == true.
}
~~~

Nếu tự tích lũy fragment, phải giới hạn tổng dung lượng và xử lý lỗi giữa chừng. **Không tạo StringBuilder không giới hạn** vì một client có thể gửi dữ liệu kéo dài làm cạn heap.

Không khai báo nhiều handler mâu thuẫn cho cùng loại message ở một endpoint mà không theo hợp đồng API.

### 9.4. Decoder và Encoder

Jakarta WebSocket có khái niệm **Decoder** và **Encoder** để chuyển giữa message payload với object ứng dụng. Ví dụ có thể khai báo encoder/decoder tại @ServerEndpoint.

Dù dùng decoder, vẫn cần validate schema và quyền. Decoder chỉ là bước chuyển dữ liệu, không được hiểu là đã làm sạch mọi payload hoặc xác thực người gửi.

## 10. Gửi message: BasicRemote và AsyncRemote

Một WebSocket Session cung cấp hai hình thức gửi:

| API | Cách sử dụng | Cảnh báo |
|---|---|---|
| session.getBasicRemote() | Gửi theo lời gọi đồng bộ/blocking tùy operation | Có thể giữ thread trong lúc I/O |
| session.getAsyncRemote() | Gửi bất đồng bộ và nhận kết quả qua callback/Future | Phải quản lý lỗi, queue và tiến độ send |
| @OnMessage trả về giá trị | Container có thể gửi kết quả như response message | Phù hợp handler đơn giản, không thay cơ chế dispatch phức tạp |

Ví dụ gửi một text message đồng bộ:

~~~java
try {
    session.getBasicRemote().sendText("hello");
} catch (IOException e) {
    // Ghi log có kiểm soát và dọn connection nếu cần.
}
~~~

Ví dụ bất đồng bộ:

~~~java
session.getAsyncRemote().sendText(
    "hello",
    result -> {
        if (!result.isOK()) {
            // Thu thập send failure, áp dụng chính sách cleanup.
        }
    }
);
~~~

### 10.1. Không gửi đồng thời một cách thiếu kiểm soát

Nếu hai thread gửi message vào cùng một Session cùng lúc, có thể phát sinh lỗi trạng thái gửi hoặc trộn thao tác không hợp lệ. Cách xử lý phụ thuộc implementation và loại send.

Với hệ thống production, thường cần **hàng đợi gửi theo connection** và chiến lược serialize các send operations theo đúng API/container mà ứng dụng sử dụng.

Một thiết kế:

~~~text
Events / business producers
         |
         v
Per-session bounded outbound queue
         |
         v
Một send operation đang thực hiện
         |
    send completion callback
         |
         v
Gửi message tiếp theo hoặc đóng khi lỗi
~~~

Đừng dùng một lock giữ suốt thời gian gửi blocking đến client chậm trong thread xử lý nghiệp vụ.

### 10.2. isOpen() không bảo đảm send chắc chắn thành công

Ví dụ:

~~~java
if (session.isOpen()) {
    session.getAsyncRemote().sendText("event");
}
~~~

Giữa lúc kiểm tra isOpen() và lúc gửi, peer có thể đóng connection. Vì vậy cần xử lý send failure ngay cả khi isOpen() vừa trả true.

### 10.3. Thứ tự gửi message

Nếu ứng dụng cần thứ tự tuyệt đối của các sự kiện, nó phải định nghĩa một thứ tự tại tầng nghiệp vụ và quản lý hàng đợi send tương ứng.

Không nên để nhiều worker threads gọi AsyncRemote cùng lúc rồi ngầm giả định thứ tự thông điệp đúng theo thứ tự hoàn tất transaction.

## 11. Quản lý nhiều kết nối và broadcast

Một chat room thường có nhiều connection cần nhận cùng sự kiện.

Registry khái niệm:

~~~java
private static final
    java.util.concurrent.ConcurrentMap<String, Session> CLIENTS =
        new java.util.concurrent.ConcurrentHashMap<>();
~~~

Trong @OnOpen:

~~~java
CLIENTS.put(session.getId(), session);
~~~

Trong @OnClose và các nhánh lỗi kết thúc:

~~~java
CLIENTS.remove(session.getId(), session);
~~~

Đây chỉ là phác thảo logic, không phải toàn bộ chương trình production.

### 11.1. Tại sao không lưu session mà không có cleanup?

Session giữ tham chiếu đến tài nguyên connection và metadata. Nếu registry giữ Session sau khi client đóng, ứng dụng có thể:

- Tăng heap theo thời gian.
- Liên tục gửi vào connection không còn hoạt động.
- Giữ classloader của phiên WAR cũ sau redeploy.
- Làm sai số liệu users online.

Cleanup cần idempotent và được gắn với lifecycle, timeout, logout/revoke hoặc quá trình undeploy.

### 11.2. Broadcast không đồng nghĩa gửi vô hạn

Một vòng lặp:

~~~java
for (Session client : CLIENTS.values()) {
    client.getAsyncRemote().sendText("event");
}
~~~

mang tính minh họa và **chưa xử lý concurrency/backpressure/send completion**. Nếu có hàng chục nghìn client và một số client quá chậm, bộ đệm outbound có thể tăng mạnh.

Cần giới hạn queue, theo dõi send latency, có retry/skip/close policy và không để một client chậm cản trở các client khác.

### 11.3. Mỗi node Tomcat chỉ biết session của chính mình

Nếu có Tomcat A và B sau load balancer:

~~~text
Client A --> Tomcat A (Session A)
Client B --> Tomcat B (Session B)
~~~

Registry trong JVM A không nhìn thấy Session B ở JVM B. Muốn broadcast cross-node, cần dùng một **message broker/pub-sub/shared event layer** phù hợp, còn mỗi node chỉ gửi tới connection mà nó đang sở hữu.

Không nhân bản hoặc serialize trực tiếp WebSocket Session để truyền sang node khác.

## 12. Giới hạn message và phòng chống dùng quá nhiều tài nguyên

Một kết nối duy trì lâu có thể tiêu thụ:

- TCP connection và socket/file descriptor.
- Buffer nhận/gửi.
- Metadata Session và Endpoint.
- Queue outbound.
- Thread/CPU khi xử lý message.
- Memory cho payload, decoder và subscription.

Đặt giới hạn theo tải thực tế:

~~~java
@OnOpen
public void configure(Session session) {
    session.setMaxTextMessageBufferSize(16 * 1024);
    session.setMaxBinaryMessageBufferSize(64 * 1024);
    session.setMaxIdleTimeout(120_000L);
}
~~~

Các giá trị là ví dụ. Cần hiểu đơn vị và hợp đồng của WebSocket API/runtime khi chọn ngưỡng; giới hạn message ở tầng application vẫn cần thiết, đặc biệt đối với dữ liệu nén, fragment hoặc payload sau khi decode.

### 12.1. Kiểm soát inbound

- Giới hạn message size và số message mỗi giây.
- Giới hạn số connection trên user/IP khi phù hợp.
- Giới hạn số room/subscription mỗi connection.
- Validate JSON schema và data types.
- Dừng connection vi phạm policy thay vì tiếp tục cấp phát vô hạn.
- Không dùng nội dung message làm tên file/SQL/command trực tiếp.

### 12.2. Kiểm soát outbound

- Dùng bounded queue theo connection.
- Có timeout khi send.
- Ưu tiên bỏ thông báo không quan trọng hoặc đóng slow consumer theo chính sách.
- Chỉ giữ state cần thiết.
- Quan sát độ sâu queue và tốc độ gửi thành công.

### 12.3. Compression và memory

WebSocket extension như **permessage-deflate** có thể giảm bandwidth nhưng tốn CPU/memory và ảnh hưởng giới hạn payload sau giải nén.

Chỉ bật extension khi hiểu hành vi của client/server/proxy và đã kiểm thử lưu lượng thực. Không mặc định dữ liệu nén từ client là vô hại.

## 13. Ping, pong và phát hiện connection chết

WebSocket có **Ping** và **Pong** control frames. Chúng giúp hai phía kiểm tra đường truyền còn hoạt động hoặc phát hiện peer không phản hồi.

Ví dụ server gửi Ping qua BasicRemote:

~~~java
import java.nio.ByteBuffer;

session.getBasicRemote().sendPing(
    ByteBuffer.wrap(new byte[] { 1, 2, 3 })
);
~~~

Đây là ví dụ thao tác, không nên gọi liên tục trong request handler. Cần cơ chế scheduler/lifecycle phù hợp, giới hạn tần suất và xử lý lỗi send.

### 13.1. Browser WebSocket API và ping/pong

JavaScript WebSocket API của browser không cung cấp phương thức chung để application trực tiếp gửi WebSocket Ping control frame hoặc đọc mọi Pong control frame. Browser/network stack xử lý một phần logic protocol.

Nếu ứng dụng cần heartbeat ở tầng nghiệp vụ xuyên browser, có thể định nghĩa message JSON:

~~~json
{"type": "ping", "requestId": "heartbeat-123"}
~~~

và phản hồi:

~~~json
{"type": "pong", "requestId": "heartbeat-123"}
~~~

Đây là **application-level ping/pong**, khác với WebSocket control frames của giao thức.

### 13.2. Idle timeout không phải heartbeat

**setMaxIdleTimeout** giới hạn khoảng thời gian không hoạt động theo điều kiện implementation/API. Nó không phải luôn tương đương một heartbeat được gửi tự động.

Nếu peer bị mất mạng mà không có traffic, phía server có thể chưa biết ngay. Heartbeat và timeout ở Tomcat, proxy và LB cần được cấu hình nhất quán.

### 13.3. Một ping/pong handler trong API

Endpoint cũng có thể xử lý PongMessage theo Jakarta WebSocket API:

~~~java
@OnMessage
public void onPong(jakarta.websocket.PongMessage pong) {
    java.nio.ByteBuffer payload =
            pong.getApplicationData();

    // Ghi thời điểm nhận pong hoặc cập nhật heartbeat state.
}
~~~

Hạn chế log toàn bộ payload ping/pong. Chỉ giữ metadata cần thiết để phát hiện connection quá hạn.

## 14. Close handshake và CloseReason

Khi ứng dụng chủ động đóng WebSocket Session:

~~~java
session.close(
    new CloseReason(
        CloseReason.CloseCodes.NORMAL_CLOSURE,
        "server shutdown"
    )
);
~~~

Phương thức close có thể ném IOException, cần xử lý trong code production. Reason nên ngắn và không chứa dữ liệu nhạy cảm.

### 14.1. Các close code thường gặp

| Code | Ý nghĩa thực tế thường gặp |
|---|---|
| 1000 | Đóng bình thường |
| 1001 | Endpoint rời đi, ví dụ service shutdown |
| 1002 | Lỗi giao thức |
| 1003 | Loại dữ liệu không được hỗ trợ |
| 1008 | Vi phạm chính sách |
| 1009 | Message quá lớn |
| 1011 | Server gặp điều kiện không mong đợi |
| 1006 | Phía client quan sát đóng bất thường; **không được gửi 1006 trong Close frame** |

Code 1005 và 1006 là những giá trị dành riêng cho biểu diễn trạng thái theo giao thức, không phải mọi code đều được gửi trên wire.

Với custom application close code, sử dụng dải dành cho application theo RFC và hợp đồng API được chọn; không tùy ý sử dụng mã reserved.

### 14.2. Lỗi thường gặp: nhầm error với close

Không nên code:

~~~text
@OnError xảy ra
  => luôn đóng ngay mà không xét trạng thái/lý do
~~~

Một lỗi trong xử lý message có thể được ứng dụng kiểm soát hoặc là lỗi fatal. Cần chính sách rõ: ghi nhận lỗi, phản hồi lỗi nghiệp vụ phù hợp, đóng connection nếu không thể tiếp tục an toàn.

Dù ứng dụng đóng hay container đóng, cleanup cuối cùng phải tránh giữ session cũ.

### 14.3. Client reconnect không phải continuation của Session cũ

Khi browser tạo connection mới, Tomcat tạo một **WebSocket Session mới**. ID có thể khác, state connection ban đầu không tự được khôi phục.

Nếu sản phẩm cần tiếp tục luồng sự kiện, application protocol phải có cơ chế:

- Re-authentication hoặc xác minh lại danh tính.
- Resubscribe room/topic.
- Resume cursor/last event ID nếu hỗ trợ.
- Chống xử lý trùng và mất event theo yêu cầu nghiệp vụ.
- Reconciliation với HTTP API hoặc datastore.

Không coi reconnect là "mở lại cùng Session" của Jakarta WebSocket.

## 15. Xác thực và phân quyền tại WebSocket handshake

WebSocket ban đầu đi qua HTTP, nên cookie/session và cơ chế security của ứng dụng có thể liên quan đến quá trình handshake. Nhưng WebSocket không tự tạo authorization chỉ vì đường dẫn được upgrade.

Các rủi ro:

- Endpoint công khai chưa yêu cầu authentication.
- Client truy cập room hoặc tenant khác bằng một roomId tùy ý.
- Cookie phiên đăng nhập được browser gửi kèm từ một website khác.
- Token được đưa trong query URL và bị ghi vào access log.
- Quyền bị revoke sau khi session đã mở nhưng server vẫn cho gửi message.

### 15.1. Kiểm tra Principal

Nếu endpoint được xác thực bằng cơ chế tích hợp phù hợp, có thể đọc Principal từ WebSocket Session:

~~~java
@OnOpen
public void onOpen(Session session) throws IOException {
    java.security.Principal principal =
            session.getUserPrincipal();

    if (principal == null) {
        session.close(
            new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "authentication required"
            )
        );
        return;
    }

    // Gắn user ID an toàn vào connection metadata.
    session.getUserProperties().put(
        "principalName",
        principal.getName()
    );
}
~~~

Đây là **defense-in-depth trong @OnOpen**, không phải cách duy nhất hay sớm nhất để chặn handshake. Nếu cần từ chối **trước khi upgrade**, hãy thiết kế bảo vệ URL/handshake ở Servlet/container/gateway và kiểm tra áp dụng thật.

### 15.2. Phân quyền trên từng message

Ví dụ:

~~~json
{"type":"subscribe","roomId":"finance-room"}
~~~

Không chấp nhận roomId chỉ vì client gửi JSON đúng cú pháp. Endpoint phải:

1. Xác định user từ một nguồn đã xác thực.
2. Kiểm tra user có quyền subscribe finance-room không.
3. Chỉ đăng ký subscription sau khi kiểm tra pass.
4. Kiểm tra lại quyền khi thao tác nhạy cảm xảy ra hoặc khi quyền thay đổi.
5. Revoke/close subscription khi account/logout bị vô hiệu hóa.

Một người có role thông thường không có nghĩa được xem mọi room hoặc tenant.

### 15.3. Query parameters không phải kho secret

Ví dụ không nên dùng làm mặc định:

~~~text
wss://app.example.com/orders/ws/chat?access_token=SECRET
~~~

URL có thể đi vào browser history, access logs, proxy tracing hoặc diagnostic data. Nếu cần token cho WebSocket, nên thiết kế cơ chế xác thực phù hợp với browser/client, vòng đời token và mức độ bảo vệ log; tránh truyền secret dài hạn trong query string.

## 16. Origin và Cross-Site WebSocket Hijacking

WebSocket từ browser có thể mang cookie tương ứng domain kết nối, nhưng WebSocket **không chịu cùng mô hình CORS preflight như fetch/XHR**. Vì vậy, cần kiểm tra **Origin** ở bước handshake nếu sử dụng browser cookie authentication.

Một trang độc hại có thể thử mở WebSocket tới dịch vụ khác bằng cookie mà browser tự đính kèm. Nếu server không kiểm tra Origin và không kiểm soát session/authorization, có nguy cơ **Cross-Site WebSocket Hijacking (CSWSH)**.

### 16.1. Ví dụ Configurator kiểm tra Origin

~~~java
package com.example.orders.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        return "https://app.example.com"
                .equals(originHeaderValue);
    }
}
~~~

Gắn vào endpoint:

~~~java
@ServerEndpoint(
    value = "/ws/secure",
    configurator = AllowedOriginConfigurator.class
)
public class SecureEndpoint {
    // Callback và logic xác thực/phân quyền.
}
~~~

Giới hạn của ví dụ:

- Origin kiểm tra **nguồn trang web của browser**, không phải danh tính user.
- Origin header có thể vắng mặt ở một số non-browser client; phải quyết định policy cụ thể.
- Non-browser clients có thể tự đặt Origin; không dùng nó làm authentication.
- Proxy có thể thay đổi hostname public; danh sách origin hợp lệ phải khớp kiến trúc thực.
- Nếu cần nhiều origin, dùng một allowlist chính xác về scheme, host và port.

Cần kết hợp Origin validation với session/token authentication và quyền của từng message.

## 17. Subprotocol và extension negotiation

WebSocket có thể thương lượng **application subprotocol** và các extension khi handshake.

Ví dụ endpoint hỗ trợ subprotocol:

~~~java
@ServerEndpoint(
    value = "/ws/chat",
    subprotocols = { "chat.v1" }
)
public class ChatEndpoint {
    // Xử lý message tuân theo contract chat.v1.
}
~~~

Browser client:

~~~javascript
const ws = new WebSocket(
  "wss://app.example.com/orders/ws/chat",
  ["chat.v1"]
);

ws.addEventListener("open", () => {
  console.log("chosen protocol:", ws.protocol);
});
~~~

Chỉ chọn subprotocol khi client và server đã thống nhất schema, message types và version tương ứng.

**Sec-WebSocket-Protocol không phải một nơi lưu bearer token tùy ý theo mặc định.** Dùng nó để thương lượng giao thức ứng dụng hoặc khi có một thiết kế xác thực rõ ràng, được kiểm chứng và có chính sách che log.

### 17.1. Extensions

WebSocket extensions như permessage-deflate được thương lượng giữa hai phía. Ứng dụng cần hiểu tác động lên:

- CPU và heap.
- Kích thước dữ liệu sau giải nén.
- Buffer allocation và fragmentation.
- Tương thích client/proxy.
- Lỗi framing hoặc extension negotiation.

Không bật extension chỉ vì browser hỗ trợ nếu tải production và policy bảo mật chưa được kiểm thử.

## 18. Programmatic Endpoint và ServerContainer

Ngoài annotation, có thể xây dựng Endpoint theo API:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.Endpoint;
import jakarta.websocket.EndpointConfig;
import jakarta.websocket.MessageHandler;
import jakarta.websocket.Session;

public class ProgrammaticEchoEndpoint extends Endpoint {

    @Override
    public void onOpen(
            Session session,
            EndpointConfig config) {

        session.addMessageHandler(
            String.class,
            (MessageHandler.Whole<String>) message -> {
                session.getAsyncRemote().sendText(
                    "echo: " + message);
            }
        );
    }
}
~~~

Để đăng ký endpoint bằng chương trình, ứng dụng có thể dùng **jakarta.websocket.server.ServerContainer** và **ServerEndpointConfig** trong giai đoạn startup được container hỗ trợ.

Một ví dụ khái niệm:

~~~java
ServerEndpointConfig config =
    ServerEndpointConfig.Builder
        .create(ProgrammaticEchoEndpoint.class, "/ws/programmatic")
        .build();

serverContainer.addEndpoint(config);
~~~

Những thao tác này có thể ném DeploymentException và phải thực hiện ở **thời điểm deployment/startup hợp lệ** theo API, không tùy tiện thêm endpoint sau khi web application đã triển khai hoàn tất.

### 18.1. Lấy ServerContainer trong ứng dụng

Container thường công bố ServerContainer qua ServletContext attribute được Jakarta WebSocket specification định nghĩa, với key tương ứng namespace API:

~~~java
Object value = servletContext.getAttribute(
    "jakarta.websocket.server.ServerContainer"
);

if (value instanceof jakarta.websocket.server.ServerContainer) {
    jakarta.websocket.server.ServerContainer container =
        (jakarta.websocket.server.ServerContainer) value;

    // Chỉ đăng ký endpoint ở giai đoạn hợp lệ.
}
~~~

Trên Tomcat 9, tên thuộc tính và types thuộc namespace javax tương ứng.

Không thay thế WebSocket implementation của Tomcat bằng cách đóng gói tùy tiện các API/server implementation JAR trùng nhau vào WAR.

### 18.2. Khi nào cần programmatic endpoint?

- Cần cấu hình động có kiểm soát tại startup.
- Cần custom Encoder/Decoder/Configurator phức tạp.
- Có integration với lifecycle/service framework.
- Cần mô hình khởi tạo endpoint khác annotated endpoint mặc định.

Nếu một endpoint đơn giản chỉ nhận/gửi message và không cần dynamic registration, annotated @ServerEndpoint thường dễ hiểu hơn.

## 19. Handshake metadata và mối liên hệ với HTTP session

Một **ServerEndpointConfig.Configurator** có thể điều chỉnh handshake bằng các hook của API.

Ví dụ lấy danh tính Principal trong handshake và lưu bản sao thông tin tối thiểu:

~~~java
public class IdentityConfigurator
        extends jakarta.websocket.server.ServerEndpointConfig.Configurator {

    @Override
    public void modifyHandshake(
            jakarta.websocket.server.ServerEndpointConfig config,
            jakarta.websocket.server.HandshakeRequest request,
            jakarta.websocket.HandshakeResponse response) {

        java.security.Principal principal =
                request.getUserPrincipal();

        if (principal != null) {
            config.getUserProperties().put(
                "principalName",
                principal.getName()
            );
        }
    }
}
~~~

Trong Endpoint, metadata có thể được lấy từ userProperties của WebSocket Session theo cách container triển khai hợp đồng handshake.

**Chú ý:** tên Principal chỉ là dữ liệu định danh, không nhất thiết đủ để kiểm tra mọi quyền. Cần một cơ chế authorization có hiệu lực, bao gồm refresh/revocation nếu role có thể thay đổi.

### 19.1. Không giữ HttpSession dài hạn một cách vô ý

HandshakeRequest có thể cung cấp tham chiếu đến HTTP session liên quan, nhưng không nên giữ một HttpSession mutable như kho dữ liệu lớn trong mọi WebSocket Session mà không có nhu cầu/lifecycle rõ ràng.

Rủi ro:

- Giữ object/attribute lâu hơn thời hạn HTTP login.
- Race condition giữa Servlet request và WebSocket callback.
- Session serialization/replication trở nên phức tạp.
- Rò rỉ tham chiếu khi redeploy.
- State cũ bị dùng sau logout.

Ưu tiên lưu ID hoặc claims đã xác minh ở dạng nhỏ và có cơ chế revalidation theo chính sách.

## 20. Reverse proxy và WebSocket Upgrade trên Tomcat

Trong production, client có thể truy cập WebSocket qua Nginx/HAProxy hoặc ingress trước Tomcat.

Ví dụ Nginx qua HTTP/1.1:

~~~nginx
# Phần map được đặt trong context http.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location /orders/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_read_timeout 300s;
    }
}
~~~

Đây là cấu hình minh họa, cần bổ sung chính sách TLS, proxy trust, timeouts và bảo vệ backend phù hợp thực tế.

### 20.1. Vì sao cần Upgrade và Connection?

HTTP/1.1 sử dụng những header này để thiết lập chuyển đổi giao thức. Nếu proxy không chuyển handshake đúng cách, browser có thể không nhận 101 và WebSocket không mở được.

Khi request đã upgrade, proxy cần chuyển dữ liệu hai chiều cho kết nối kéo dài, không chỉ xử lý như một HTTP response thông thường.

### 20.2. Giữ đúng Context path

Ví dụ Tomcat deploy WAR **orders** tại /orders, endpoint path /ws/echo.

Nginx dùng:

~~~nginx
location /orders/ws/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

để giữ path tương ứng theo nguyên tắc proxy_pass không có URI thay thế.

Nếu thêm dấu / sau upstream theo cơ chế rewrite khác, Tomcat có thể nhận path thiếu prefix /orders và trả 404 cho handshake.

### 20.3. Timeout và heartbeat

WebSocket có thể ít traffic nhưng phải duy trì kết nối. Nếu proxy timeout quá ngắn, một connection không gửi frame trong thời gian đó có thể bị đóng dù phía ứng dụng còn muốn giữ.

Không đơn giản đặt timeout rất dài trên tất cả endpoint. Cần thiết kế heartbeat, idle timeout, giới hạn số connection, resource capacity và thời gian drain khi deploy.

### 20.4. TLS termination

Nếu client dùng **wss://app.example.com**, chứng chỉ public có thể nằm ở proxy. Nếu proxy → Tomcat dùng HTTP, đó là một hop riêng không mã hóa bằng TLS. Nếu backend cần TLS, proxy phải kiểm tra chứng chỉ backend theo hostname tương ứng.

Forwarded headers chỉ truyền metadata; **không tạo TLS cho chặng backend**.

## 21. Load balancing, sticky connection và reconnect

Khi WebSocket connection đã upgrade, các frame của connection đó đi qua cùng tuyến TCP/proxy tới backend được chọn trong suốt thời gian connection còn sống.

Nhưng **khi client reconnect**, load balancer có thể chọn node khác.

~~~text
Lần 1:
Browser -> LB -> Tomcat A (WebSocket Session A)

Mạng đứt / deploy:
Browser -> LB -> Tomcat B (WebSocket Session B mới)
~~~

Hệ quả:

- Session Java WebSocket ở A không được chuyển sang B.
- Registry local của A không chứa Session B.
- Subscription và state theo connection phải được tạo lại.
- Broadcast giữa nhiều node cần pub/sub hoặc broker chung.
- Authentication/authorization phải được kiểm tra lại.
- Client cần xử lý duplicate/missing events theo application protocol.

### 21.1. Sticky load balancing có cần thiết?

Affinity có thể giúp ổn định HTTP session hoặc giảm chuyển node ở những reconnect gần nhau, nhưng không phải điều kiện mặc định để WebSocket frame đi đúng backend sau upgrade: **một connection đã được proxy gắn vào một upstream**.

Không coi sticky session là giải pháp cho mọi yêu cầu state sharing. Node lỗi vẫn có thể làm connection đứt; cần reconnect và cơ chế khôi phục trạng thái ứng dụng.

### 21.2. Graceful shutdown khi redeploy

Trong rolling deployment:

1. Đưa node ra khỏi pool cho connection mới.
2. Thông báo cho client nếu protocol hỗ trợ.
3. Cho phép một khoảng thời gian drain phù hợp.
4. Đóng WebSocket connections có kiểm soát.
5. Dọn session registry, scheduler và message subscriptions.
6. Undeploy/redeploy WAR.
7. Chỉ đưa node vào pool khi startup/health check đạt.

**WebSocket có thể giữ connection rất lâu**, nên việc chờ mọi client tự đóng trước khi deploy không phải lúc nào khả thi. Cần policy về thời gian drain, close reason và reconnect backoff.

## 22. Cleanup, memory leak và redeploy

WebSocket endpoint có thể giữ session, callback, queue và scheduler trong toàn bộ đời kết nối. Khi ứng dụng undeploy, nếu còn thread hoặc static object ở loader sống lâu hơn webapp giữ tham chiếu, ClassLoader cũ có thể không được thu hồi.

Những nguyên nhân thường gặp:

- Static session registry không loại session đã đóng.
- Scheduler tự tạo và không shutdown.
- Listener trong message broker chưa unregister.
- ThreadLocal giữ object thuộc WAR.
- Shared classloader cache giữ Endpoint Class hoặc callback.
- Queue chứa message và context của session chết.
- Custom configurator singleton giữ state qua nhiều lần deploy.

### 22.1. Cleanup idempotent

Một mẫu cleanup khái niệm:

~~~java
private static final
    java.util.concurrent.ConcurrentMap<String, Session> ACTIVE =
        new java.util.concurrent.ConcurrentHashMap<>();

private static void forget(Session session) {
    if (session != null) {
        ACTIVE.remove(session.getId(), session);
    }
}
~~~

Gọi forget khi @OnClose và ở những nhánh phát hiện connection không còn hợp lệ. Không chỉ dựa vào @OnError vì callback lỗi không phải lời bảo đảm connection đã đóng.

### 22.2. Dọn resource ở lifecycle ứng dụng

Nếu ứng dụng có ExecutorService hoặc subscription broker riêng, cần giải phóng chúng ở **ServletContextListener.contextDestroyed** hoặc lifecycle hook được framework quản lý.

Không dùng một unmanaged thread chạy vĩnh viễn chỉ để giữ WebSocket alive; hãy dùng cơ chế scheduler có lifecycle và shutdown rõ ràng.

## 23. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HTTP 404 trong handshake | Context path/endpoint path sai, endpoint không được deploy | WAR, @ServerEndpoint, servlet context và proxy rewrite |
| HTTP 400 khi upgrade | Header handshake/WebSocket version không hợp lệ | Request headers và proxy Upgrade/Connection |
| HTTP 401/403 | Authentication, Origin hoặc security policy từ chối | Container/framework logs, Origin, cookies, role |
| Không thấy HTTP 101 | Proxy chặn Upgrade hoặc route không đúng | Browser network inspector, proxy access/error logs |
| Browser báo mixed content | Trang HTTPS mở ws:// | Dùng wss:// hoặc policy phù hợp |
| @OnOpen chạy nhưng @OnMessage không chạy | Client chưa gửi, sai handler type, lỗi protocol | Client events, message format, log callback |
| Message bị cắt/đóng với 1009 | Quá giới hạn message/buffer | Session limits, payload size, compressed data |
| Send thất bại ngẫu nhiên | Peer đóng, concurrent sends, network failure | Async send callback, per-session send queue |
| Browser đóng 1006 | Mất transport/close frame hoặc proxy cắt kết nối | Proxy idle timeout, TLS/network, heartbeat |
| 1008 policy violation | Server từ chối theo policy ứng dụng | Authentication/authorization và protocol schema |
| Connection chết sau vài phút idle | Proxy/LB/Tomcat timeout | Idle timeout của từng hop, ping/pong |
| Nhiều connection cùng user | Nhiều tab/reconnect, registry không cleanup | Session registry và browser lifecycle |
| Broadcast chỉ đến một phần users | Session chia giữa nhiều Tomcat node | Pub/sub/shared broker và node assignment |
| Memory tăng sau redeploy | Session/static/thread/scheduler rò | Heap dump, thread dump, lifecycle cleanup |
| Cookie login có nhưng WebSocket bị từ chối | Origin, SameSite, path hoặc auth check | Handshake headers và session policy |
| WebSocket hoạt động trực tiếp, lỗi qua proxy | Upgrade headers, path rewrite, timeout | Proxy config và request logs |
| Endpoint duplicate/deploy exception | Khai báo annotation và programmatic path trùng | Deployment logs, scanning và ServerContainer |
| Cannot find jakarta.websocket.* | Sai namespace/API dependency | Tomcat 9 vs Tomcat 10+, dependency provided |

### 23.1. Khác biệt HTTP error và WebSocket close code

Nếu upgrade chưa thành công, client nhận **HTTP status** như 400/401/403/404.

Nếu connection đã mở rồi mới kết thúc, client có thể quan sát **WebSocket CloseEvent code** hoặc lỗi transport, ví dụ 1000, 1008 hoặc 1006.

Không nên nhầm 403 trong handshake với WebSocket close code 1008; chúng thuộc hai giai đoạn khác nhau.

### 23.2. Vì sao browser nhận 1006?

**1006** là giá trị biểu diễn đóng bất thường ở phía client, không phải close code được peer gửi bình thường trên wire. Có thể do:

- Proxy hoặc load balancer đóng connection.
- Tomcat node restart/kill.
- TLS/network interruption.
- Resource exhaustion.
- Kết nối bị cắt trước close handshake.

Cần xem đồng thời log proxy, Tomcat và client; không thể kết luận nguyên nhân chỉ từ số 1006.

## 24. Kiểm thử endpoint và vòng đời kết nối

Một bài test cơ bản nên bao phủ từ handshake đến cleanup:

1. Deploy WAR vào Context dự kiến.
2. Xác minh endpoint được Tomcat tìm thấy.
3. Kết nối từ WebSocket client với ws:// trong môi trường test hoặc wss:// ngoài môi trường nội bộ.
4. Kiểm tra HTTP 101 khi handshake hợp lệ.
5. Gửi text message và nhận response tương ứng.
6. Gửi dữ liệu invalid hoặc payload quá lớn để xác minh policy.
7. Kiểm tra close bình thường và callback @OnClose.
8. Kiểm tra phía client đóng tab hoặc network interruption.
9. Kiểm tra idle timeout, heartbeat và reconnect.
10. Kiểm tra số session đang mở trở về mức ban đầu sau khi test.

### 24.1. Test bằng browser

Ví dụ:

~~~javascript
const ws = new WebSocket(
  "wss://app.example.com/orders/ws/echo"
);

ws.onopen = () => {
  console.log("OPEN");
  ws.send("hello");
};

ws.onmessage = event => {
  console.log("MESSAGE", event.data);
  ws.close(1000, "test completed");
};

ws.onclose = event => {
  console.log("CLOSE", event.code, event.wasClean);
};

ws.onerror = () => {
  console.error("ERROR");
};
~~~

Cần kiểm tra tab Network → WS trong browser developer tools: request URL, response handshake, headers, frames/messages và close reason. Không dùng developer tools để log token/password thực ra báo cáo public.

### 24.2. Test đa client

Mở nhiều tab hoặc tạo nhiều client riêng:

- Xác minh mỗi kết nối có Session ID riêng.
- Mỗi tab đóng không làm đóng tab khác ngoài chính sách.
- Broadcast tới đúng danh sách subscriptions.
- User không có quyền room bị từ chối.
- Đóng một connection dọn đúng registry entry.
- Sau reconnect, client nhận Session mới và cần resubscribe.

### 24.3. Test bằng cách ngắt kết nối

Trong môi trường kiểm thử, có thể:

- Tắt trình duyệt hoặc ngắt mạng.
- Restart reverse proxy hoặc Tomcat test node.
- Tạm giảm idle timeout để quan sát close behavior.
- Gửi nhiều message và kiểm tra queue/memory.
- Chuyển LB backend sau khi connection cũ mất.

Không cố tình ngắt node production đang phục vụ traffic thực nếu chưa có kế hoạch bảo trì.

## 25. Thiết kế protocol ứng dụng trên WebSocket

WebSocket chỉ cung cấp framing và kết nối, **không tự định nghĩa protocol nghiệp vụ**. Một ứng dụng nên có schema thông điệp rõ ràng.

Ví dụ:

~~~json
{
  "version": 1,
  "type": "subscribe",
  "requestId": "req-123",
  "payload": {
    "roomId": "orders-live"
  }
}
~~~

Server response:

~~~json
{
  "version": 1,
  "type": "subscribed",
  "requestId": "req-123",
  "payload": {
    "roomId": "orders-live"
  }
}
~~~

Event chủ động:

~~~json
{
  "version": 1,
  "type": "order.updated",
  "eventId": "event-456",
  "payload": {
    "orderId": "order-99",
    "status": "SHIPPED"
  }
}
~~~

### 25.1. Các nguyên tắc protocol

- Có version và message type rõ ràng.
- Validate schema ở cả client và server.
- Có requestId hoặc correlation ID khi cần.
- Dùng event ID/sequence để hỗ trợ resume/deduplicate.
- Phân biệt command, acknowledgement và event.
- Xác định error payload không tiết lộ stack trace.
- Dùng authorization với từng loại message.
- Quy định maximum payload size và throughput.
- Không log token, dữ liệu nhạy cảm hoặc full payload tùy tiện.

### 25.2. Delivery semantics

Một message được gửi qua WebSocket **không tự bảo đảm đã được lưu vào database hoặc được client xử lý nghiệp vụ thành công**.

Nếu ứng dụng yêu cầu at-least-once/exactly-once ở mức nghiệp vụ, cần cơ chế acknowledgement, idempotency, event log hoặc transactional outbox phù hợp.

Kết nối mở không đồng nghĩa dữ liệu đã được đồng bộ đầy đủ.

## 26. Tình huống thực hành: realtime order notifications

Giả sử hệ thống Orders có REST API và WebSocket:

~~~text
REST:
  POST /orders/api/orders
  GET  /orders/api/orders/{id}

WebSocket:
  wss://app.example.com/orders/ws/updates
~~~

Client đăng nhập, mở WebSocket rồi subscribe channel của chính mình. Khi một đơn hàng thay đổi trạng thái, service ghi database và phát event tới broker; các Tomcat node nhận event và chuyển tới những WebSocket Session đang subscribe.

~~~mermaid
flowchart LR
    Browser["Browser"]
    Proxy["Reverse proxy / LB"]
    TA["Tomcat A"]
    TB["Tomcat B"]
    DB["Orders database"]
    Broker["Event broker / pub-sub"]

    Browser -->|"wss"| Proxy
    Proxy --> TA
    Proxy --> TB
    TA --> DB
    TB --> DB
    TA <--> Broker
    TB <--> Broker
~~~

### 26.1. Các bước xây dựng

1. Tạo @ServerEndpoint("/ws/updates").
2. Kiểm tra authentication và Origin khi handshake.
3. Trong @OnOpen, ghi connection ID và tạo metadata nhỏ.
4. Khi nhận subscribe, xác minh user có quyền theo order/tenant.
5. Lưu subscriptions vào registry thread-safe của node.
6. Khi broker phát order.updated, đưa event tới queue của đúng sessions.
7. Dùng AsyncRemote với completion/error handling và backpressure policy.
8. Theo dõi heartbeat, idle timeout và session count.
9. Khi @OnClose, loại subscriptions và session.
10. Khi user logout/revoke, đóng những connections liên quan.
11. Khi redeploy, drain connections và shutdown listeners/scheduler.
12. Khi client reconnect, thực hiện resubscribe và replay khi cần.

### 26.2. Những lỗi cố tình cần kiểm thử

- Client subscribe room không có quyền.
- Client gửi message JSON sai schema.
- Client gửi payload vượt giới hạn.
- Client mở nhiều tab rồi đóng từng tab.
- Tomcat A mất giữa khi đang gửi event.
- Load balancer chuyển reconnect sang Tomcat B.
- Một client tiêu thụ quá chậm, queue outbound đầy.
- Quyền user bị thu hồi khi connection còn mở.
- Proxy đóng idle connection do timeout.
- Sau redeploy, số session cũ và listener phải về không.

### 26.3. Tiêu chí hoàn thành

- Endpoint xử lý open/message/close đúng lifecycle.
- Session/Principal không bị nhầm với HttpSession hoặc user ID.
- Không gửi event trái quyền object/tenant.
- Concurrency và outbound queue có giới hạn.
- Lỗi send và disconnect được phát hiện, cleanup an toàn.
- Multi-node broadcast hoạt động nhờ broker, không phụ thuộc static map một JVM.
- Client reconnect có thể khôi phục subscription theo protocol.
- Có log/metrics nhưng không lộ secret hoặc payload nhạy cảm.

## 27. Checklist vận hành production

- [ ] URL WebSocket tính đúng Context path và hostname public.
- [ ] Dùng **wss://** cho kết nối bên ngoài môi trường thử nghiệm.
- [ ] Tomcat và dependency WebSocket dùng đúng namespace javax/jakarta.
- [ ] Endpoint được phát hiện/đăng ký đúng; không trùng path.
- [ ] Handshake hợp lệ nhận HTTP 101; request sai bị từ chối có kiểm soát.
- [ ] Kiểm tra authentication và Origin phù hợp client.
- [ ] Role và quyền trên từng room/tenant/message được kiểm tra.
- [ ] Không chứa token dài hạn trong WebSocket URL hoặc log.
- [ ] @OnOpen tạo state nhỏ, không blocking lâu.
- [ ] @OnMessage validate schema, độ dài và tần suất.
- [ ] Session registry thread-safe; cleanup idempotent trong các đường đóng.
- [ ] Không nhầm WebSocket Session với HttpSession.
- [ ] Logout/revocation ảnh hưởng đến connection đang mở theo chính sách.
- [ ] Outbound sends có serialization và bounded queue.
- [ ] Async send completion/error được quan sát.
- [ ] Message size, binary buffer, idle timeout có giá trị phù hợp.
- [ ] Ping/pong hoặc application heartbeat được thiết kế và đo.
- [ ] Close codes/reasons phù hợp; không gửi code reserved như 1006.
- [ ] Proxy hỗ trợ HTTP/1.1 Upgrade và đúng Connection header.
- [ ] Proxy/LB timeouts đủ cho heartbeat và thời lượng kết nối mong muốn.
- [ ] TLS frontend/backend và forwarded headers có trust policy đúng.
- [ ] Multiple Tomcat nodes dùng event broker cho broadcast cross-node.
- [ ] Reconnect không giả định Session cũ còn tồn tại.
- [ ] Rolling deployment có drain/close và client reconnect strategy.
- [ ] Thread, scheduler, broker listener và session registry được shutdown khi undeploy.
- [ ] Có metrics connection count, close reasons, send failure, queue depth và latency.
- [ ] Đã kiểm thử multi-tab, slow client, đứt mạng, node restart và quyền thay đổi.

## 28. Tổng kết

**Endpoint, WebSocket Session và vòng đời kết nối** là ba mảnh ghép cốt lõi của WebSocket trên Tomcat:

1. **Endpoint** là nơi triển khai logic và các callback như @OnOpen, @OnMessage, @OnError và @OnClose. Có thể sử dụng annotated hoặc programmatic API.
2. **WebSocket Session** đại diện một connection đang mở, cung cấp metadata và kênh gửi message; nó **khác HttpSession**, khác user ID và không tự sống sót sau reconnect.
3. **Vòng đời WebSocket** bắt đầu bằng HTTP handshake, chuyển thành kết nối hai chiều sau khi upgrade, tiếp tục qua message/ping/pong và kết thúc bằng close hoặc network failure được phát hiện.
4. **Concurrency, backpressure và cleanup** quan trọng ngang việc xử lý message: một client chậm hoặc registry không được dọn có thể làm cạn tài nguyên của Tomcat.
5. **Handshake authentication không thay thế authorization liên tục**, đặc biệt với room, tenant, logout/revocation và browser Origin.
6. **Reverse proxy và multi-node deployment** yêu cầu Upgrade, timeout, TLS, routing, reconnect và pub/sub đúng; static session map chỉ áp dụng trong một JVM.

Một endpoint hoạt động tốt không chỉ echo được message. Nó phải **thiết lập kết nối an toàn, xử lý thông điệp đúng hợp đồng, giới hạn tài nguyên, đóng và dọn dẹp đúng lúc, rồi phục hồi được ở tầng ứng dụng khi kết nối mất**.

