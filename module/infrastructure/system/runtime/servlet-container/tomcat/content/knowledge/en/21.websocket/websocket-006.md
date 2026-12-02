# Timeout nhàn rỗi và phát hiện kết nối không còn hoạt động

## 1. Mục tiêu và phạm vi

WebSocket tạo một kênh giao tiếp hai chiều, tồn tại lâu hơn một HTTP request thông thường. Sau HTTP Upgrade, Tomcat giữ kết nối để client và server gửi các WebSocket frame bất cứ lúc nào. Nếu điện thoại mất mạng, browser bị treo, proxy thu hồi kết nối hoặc một node Tomcat bị restart, cả hai bên có thể không biết ngay kết nối đã không còn sử dụng được.

Bài này nghiên cứu **timeout nhàn rỗi (idle timeout)**, **heartbeat/Ping-Pong** và **phát hiện kết nối chết** trong Apache Tomcat, trong bối cảnh vận hành Servlet container cho ứng dụng Java. Trọng tâm là phân biệt chính sách đóng kết nối khi không có lưu lượng với việc xác minh peer thực sự còn phản hồi.

Sau khi học, người đọc có thể:

- Phân biệt HTTP keep-alive, Servlet HttpSession timeout và WebSocket Session idle timeout.
- Sử dụng Jakarta WebSocket Session.setMaxIdleTimeout(long), WebSocketContainer default idle timeout và các user properties đặc thù của Tomcat.
- Nắm rõ READ_IDLE_TIMEOUT_MS và WRITE_IDLE_TIMEOUT_MS khác nhau thế nào với timeout tổng.
- Giải thích Ping/Pong control frames theo RFC 6455 và thiết kế heartbeat có deadline phản hồi.
- Phân biệt protocol Ping/Pong với JSON heartbeat do ứng dụng tự định nghĩa.
- Biết giới hạn của browser WebSocket API: không trực tiếp gửi control-frame Ping bằng JavaScript.
- Nhận diện half-open TCP connection và lý do Session.isOpen() không chứng minh peer còn online.
- Thiết lập các timeout trên Tomcat, proxy/load balancer và client một cách nhất quán.
- Thiết kế cleanup scheduler, backpressure, reconnect và resubscribe khi mất kết nối.
- Kiểm thử mất kết nối bằng đóng browser, ngắt mạng, proxy idle timeout hoặc restart node trong môi trường được phép.
- Giám sát close codes, heartbeat latency, số kết nối, reconnect rate và các lỗi liên quan.

Các ví dụ dùng **Tomcat 10.1 và Jakarta WebSocket API 2.1** với package jakarta.websocket. Với Tomcat 9 dùng package javax.websocket; không sao chép nguyên import từ ví dụ này sang Tomcat 9. Tên miền, port và đường dẫn là giá trị minh họa.

## 2. Vòng đời một kết nối WebSocket

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant P as Reverse proxy / LB
    participant T as Tomcat WebSocket Endpoint
    B->>P: HTTPS GET /app/ws + Upgrade websocket
    P->>T: Forward HTTP Upgrade
    T-->>P: HTTP 101 Switching Protocols
    P-->>B: HTTP 101 Switching Protocols
    B->>T: WebSocket data frames qua proxy
    T-->>B: WebSocket data frames
    Note over B,T: Không phải HTTP request mới cho mỗi message
    T->>B: WebSocket Ping (có thể theo lịch)
    B-->>T: WebSocket Pong tương ứng
    Note over B,T: Close handshake hoặc kết nối biến mất bất thường
~~~

Tomcat xử lý HTTP Upgrade ban đầu qua Connector, rồi duy trì WebSocket Session bên trong ứng dụng. Một kết nối có thể kết thúc theo các cách:

1. **Đóng chủ động:** client hoặc server gửi Close frame và thực hiện close handshake.
2. **Hết hạn nhàn rỗi:** container áp dụng timeout vì không có hoạt động theo điều kiện đã đặt.
3. **Không phản hồi heartbeat:** ứng dụng kết luận peer không còn phản hồi và chủ động đóng/giải phóng kết nối.
4. **Lỗi mạng/TLS/proxy:** socket nhận FIN, RST hoặc lỗi I/O; đôi khi thông tin đến trễ.
5. **Thay đổi vòng đời:** Context reload, WAR redeploy, Tomcat shutdown, pod restart hoặc scale-down.

Những trường hợp này tạo tín hiệu khác nhau trong log. Không nên xem mọi lần @OnClose là lỗi hoặc mọi lần không thấy @OnClose tức là socket vẫn khỏe mạnh.

### 2.1. HTTP 101 không có nghĩa WebSocket tồn tại mãi

HTTP 101 chứng minh server đã chấp nhận Upgrade ở thời điểm handshake. Nó không bảo đảm đường truyền luôn tồn tại, thời gian đóng sẽ vô hạn, hoặc authentication/session sẽ luôn hợp lệ. Kết nối còn chịu chính sách của browser, proxy, OS, Tomcat và ứng dụng.

### 2.2. Ba đối tượng được gọi là session

| Đối tượng | Thuộc lớp nào | Timeout có ý nghĩa gì? |
|---|---|---|
| HTTP keep-alive connection | HTTP Connector | Thời gian chờ request HTTP tiếp theo trên kết nối HTTP |
| HttpSession | Jakarta Servlet | Thời gian phiên ứng dụng HTTP không hoạt động; thường tính theo phút |
| jakarta.websocket.Session | Jakarta WebSocket | Kênh WebSocket đã nâng cấp, được tính idle theo hoạt động WebSocket |

Không mặc định rằng HttpSession.setMaxInactiveInterval(1800) có nghĩa WebSocket sẽ bị đóng sau 30 phút. Một số Tomcat version/cấu hình có cơ chế theo dõi WebSocket gắn với authenticated HTTP session, nhưng đó là hành vi cụ thể cần kiểm tra; không đồng nhất hai timeout ở tầng ứng dụng.

Tương tự, Connector connectionTimeout hoặc keepAliveTimeout dùng cho những trạng thái HTTP/Connector tương ứng, **không phải** nút cấu hình chung của mọi WebSocket Session đã Upgrade. Đối với idle WebSocket, sử dụng WebSocket API và kiểm tra các proxy/network timeouts.

## 3. Phân biệt idle, liveness và sức khỏe nghiệp vụ

Ba khái niệm liên quan nhưng không đồng nhất:

- **Idle:** không có hoạt động gửi/nhận được tính vào bộ đếm trong một khoảng thời gian.
- **Liveness:** peer và đường truyền có còn phản hồi các thông điệp kiểm tra hay không?
- **Application readiness:** ứng dụng đối diện có còn xử lý nghiệp vụ đúng hạn không?

Ví dụ server đẩy dữ liệu liên tục cho client nhưng client đã không xử lý được:

- Write activity có thể vẫn xuất hiện một thời gian do buffer của OS.
- Read activity có thể bằng 0 nếu client không gửi gì.
- TCP socket có thể chưa báo lỗi.
- Application-level acknowledgement có thể đã ngừng.

Do đó, **có dữ liệu được gửi không chứng minh client thực sự xử lý dữ liệu**. Nếu nghiệp vụ yêu cầu xác nhận đã nhận/đã xử lý, cần application acknowledgement riêng; Pong chỉ chứng minh WebSocket peer phản hồi control frame tại thời điểm kiểm tra.

### 3.1. Half-open connection

Một bên mất mạng mà không gửi FIN/Close frame có thể để bên còn lại nhìn thấy socket ở trạng thái đang mở. Đây là dạng kết nối half-open hoặc kết nối chết chưa được phát hiện.

Ví dụ:

~~~text
12:00:00  Browser ↔ Tomcat: kết nối hoạt động
12:00:15  Điện thoại mất mạng đột ngột
12:00:16  Tomcat Session.isOpen() vẫn có thể trả true
12:00:30  Tomcat gửi Ping
12:00:40  Không có Pong đến hạn
12:00:40  Ứng dụng chủ động đóng và giải phóng tài nguyên
~~~

Đây là thời gian giả định để minh họa. Không có cam kết rằng Tomcat hoặc OS luôn phát hiện mất mạng sau đúng 25 giây.

### 3.2. Session.isOpen không phải health check từ xa

Session.isOpen() phản ánh trạng thái local mà Jakarta WebSocket runtime đang biết. Khi đường truyền bất ngờ mất, trạng thái local có thể chưa cập nhật. Vì vậy không dùng:

~~~java
if (session.isOpen()) {
    // Sai nếu kết luận peer chắc chắn còn phản hồi
}
~~~

Thay vào đó, kết hợp isOpen với ping/pong hoặc heartbeat có deadline, lỗi send và sự kiện OnClose/OnError.

## 4. Jakarta WebSocket Session.setMaxIdleTimeout

Jakarta WebSocket Session có phương thức:

~~~java
void setMaxIdleTimeout(long milliseconds);
long getMaxIdleTimeout();
~~~

Theo Jakarta WebSocket API 2.1, timeout mô tả thời gian trước khi container đóng Session vì không hoạt động, tức không có message **gửi hoặc nhận** trong khoảng đó. Đơn vị là **mili giây**.

Ví dụ:

~~~java
@OnOpen
public void onOpen(jakarta.websocket.Session session) {
    session.setMaxIdleTimeout(60_000L);
}
~~~

Ý nghĩa: nếu Tomcat coi session không có hoạt động theo quy tắc của nó trong khoảng 60 giây, container có thể đóng kết nối. Một session liên tục gửi/nhận dữ liệu có thể không hết hạn theo bộ đếm idle tổng, ngay cả khi client không phản hồi một heartbeat kỳ vọng.

### 4.1. Không nhầm với timeout kết nối ban đầu

| Cấu hình | Áp dụng | Ví dụ |
|---|---|---|
| Session.setMaxIdleTimeout | WebSocket đã kết nối, chờ hoạt động | 60_000L |
| WebSocketContainer.setDefaultMaxSessionIdleTimeout | Giá trị mặc định cho các Session thuộc container | 120_000L |
| RemoteEndpoint.Async.setSendTimeout | Giới hạn gửi asynchronous message | 10_000L |
| Tomcat BLOCKING_SEND_TIMEOUT | Giới hạn thời gian gửi blocking | 20.000 ms mặc định ở Tomcat 10.1 |
| Tomcat IO_TIMEOUT_MS ở ClientEndpointConfig | I/O trong quá trình thiết lập **client** WebSocket connection | 5.000 ms mặc định |
| Reverse proxy idle timeout | Thời gian proxy chờ hoạt động theo hướng/cấu hình proxy | Phụ thuộc nhà cung cấp |

Đặt setMaxIdleTimeout không làm handshake timeout, async send timeout và proxy timeout thay đổi theo.

### 4.2. Giá trị không dương

Với Jakarta WebSocket API, giá trị 0 hoặc âm cho maxIdleTimeout có nghĩa cơ chế timeout này không được dùng. Không dùng 0 để biểu thị “đóng ngay”; hành vi thực tế ngược lại.

Một WebSocket Session có idle timeout vô hạn vẫn có thể bị đóng bởi proxy, lỗi I/O, restart hoặc ứng dụng. “Không có idle timeout ở container” khác “kết nối bất tử”.

### 4.3. Set ở đâu?

Giá trị mặc định có thể được cấu hình qua WebSocketContainer hoặc server-specific cơ chế trước khi tạo Session. Với một endpoint cụ thể, thiết lập ngay trong @OnOpen thường dễ hiểu và tránh tác động đến những endpoint có lưu lượng khác:

~~~java
session.setMaxIdleTimeout(90_000L);
~~~

Khi nhiều endpoint có mô hình hoạt động khác nhau, không nên đặt một timeout cực ngắn ở phạm vi toàn ứng dụng mà không đánh giá ảnh hưởng. Một kênh chat, streaming dữ liệu thị trường và kênh thông báo ít gửi message có nhu cầu khác nhau.

### 4.4. Việc kiểm tra hết hạn không nhất thiết chính xác từng mili giây

Tomcat có background processing định kỳ để kiểm tra WebSocket session expiration. Trong Tomcat 10.1, WsWebSocketContainer có process period mặc định liên quan đến chu kỳ kiểm tra khoảng 10 giây; chính sách scheduler và thời điểm load có thể làm thời gian đóng xảy ra sau ngưỡng đã đặt.

Do đó, setMaxIdleTimeout(60_000L) **không phải một SLA đóng socket chính xác ở mốc 60.000 ms**. Nếu có yêu cầu liveness deadline chặt, ứng dụng cần thêm heartbeat deadline và thiết kế xử lý sai lệch scheduler phù hợp.

## 5. Timeout đọc và ghi riêng của Tomcat

Tomcat 10.1 cung cấp hai user properties đặc thù cho từng WebSocket Session:

~~~text
org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS
org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS
~~~

Chúng nằm trong session.getUserProperties(), giá trị phải có kiểu phù hợp, thông thường Long tính bằng mili giây.

### 5.1. READ_IDLE_TIMEOUT_MS

Đóng WebSocket nếu không có WebSocket message được nhận trong thời gian đặt:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
    Long.valueOf(75_000L)
);
~~~

Đây là một bộ đếm theo **hướng đọc**. Nếu server gửi dữ liệu liên tục nhưng client không gửi message nào, read idle vẫn có thể hết hạn. Điều này có thể được mong muốn khi thiết kế client bắt buộc gửi heartbeat.

Ngược lại, nếu client chỉ nhận tin push mà không được yêu cầu gửi gì, read idle ngắn có thể đóng những kết nối vẫn hợp lệ theo thiết kế. Cần tránh áp dụng tùy tiện cho endpoint một chiều.

### 5.2. WRITE_IDLE_TIMEOUT_MS

Đóng WebSocket nếu không có WebSocket message được gửi trong thời gian đặt:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS",
    Long.valueOf(120_000L)
);
~~~

Write idle hữu ích khi kỳ vọng server phải đẩy dữ liệu định kỳ. Nếu ứng dụng chỉ nhận dữ liệu và không gửi response, đặt write idle ngắn có thể làm kết nối bị đóng dù client vẫn gửi bình thường.

### 5.3. Dùng kết hợp với timeout tổng

Tomcat cho phép dùng READ_IDLE_TIMEOUT_MS và WRITE_IDLE_TIMEOUT_MS riêng hoặc đồng thời, có hoặc không kèm Session.setMaxIdleTimeout().

| Hoạt động trên kết nối | Timeout tổng | Read idle | Write idle |
|---|---|---|---|
| Không có gửi và nhận | Có thể kích hoạt | Có thể kích hoạt | Có thể kích hoạt |
| Chỉ server gửi liên tục | Thường được làm mới theo hoạt động gửi | Có thể kích hoạt | Thường được làm mới |
| Chỉ client gửi liên tục | Thường được làm mới theo hoạt động nhận | Thường được làm mới | Có thể kích hoạt |
| Hai chiều đều có hoạt động | Thường chưa kích hoạt | Phụ thuộc tần suất nhận | Phụ thuộc tần suất gửi |

Bảng mô tả ý tưởng, không thay thế kiểm thử phiên bản Tomcat cụ thể với Ping/Pong, fragmentation và background processing. “Message” ở đây cần được kiểm tra theo cách runtime thực sự cập nhật bộ đếm; đừng coi mọi byte TCP đều chắc chắn làm mới tất cả idle timers.

### 5.4. Không dùng read idle để thay cho Pong deadline

Read idle kiểm tra sự xuất hiện của hoạt động đọc; nó không tự xác minh một Pong có đúng payload của Ping vừa gửi hay không. Một client vẫn gửi các message khác nhưng không phản hồi Ping có thể làm read idle không hết hạn theo cách mong đợi.

Khi muốn xác định peer có đáp ứng kiểm tra liveness cụ thể, hãy lưu nonce/timestamp cho từng Ping và kiểm tra Pong trả về trong khoảng deadline.

## 6. Các timeout WebSocket khác không phải idle timeout

Tomcat WebSocket How-To còn ghi nhận:

| Property/API | Chức năng | Điểm cần nhớ |
|---|---|---|
| org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT | Chặn quá lâu khi gửi blocking | Mặc định 20.000 ms ở Tomcat 10.1; giá trị Long |
| org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT | Chờ peer gửi Close frame sau khi phía Tomcat đã gửi Close | Mặc định 30.000 ms |
| org.apache.tomcat.websocket.ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT | Giới hạn thời gian gửi Close frame trong abnormal close | Mặc định 50 ms |
| jakarta.websocket.RemoteEndpoint.Async.setSendTimeout | Giới hạn asynchronous send | Không phải idle receive timeout |
| org.apache.tomcat.websocket.IO_TIMEOUT_MS (Tomcat WebSocket client) | I/O trong bước thiết lập kết nối | Giá trị String, mặc định 5.000 ms |

Ví dụ giới hạn send blocking:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    Long.valueOf(10_000L)
);
~~~

Nếu write bị chặn vì peer không đọc, đây có thể là backpressure chứ không phải idle. Đặt blocking send timeout hữu hạn và xử lý IOException/close phù hợp sẽ tránh giữ mãi worker thread.

Không giả định tăng BLOCKING_SEND_TIMEOUT sẽ chữa kết nối bị proxy đóng vì idle. Ngược lại, tăng READ_IDLE_TIMEOUT_MS không giải quyết write treo khi buffer/đường truyền đầy.

## 7. Ping và Pong ở tầng giao thức WebSocket

RFC 6455 định nghĩa ba loại control frame quan trọng:

| Opcode | Control frame | Mục đích |
|---|---|---|
| 0x8 | Close | Thương lượng đóng kết nối |
| 0x9 | Ping | Kiểm tra peer hoặc tạo lưu lượng keepalive |
| 0xA | Pong | Phản hồi Ping hoặc unsolicited heartbeat |

Khi nhận Ping và chưa nhận Close frame, WebSocket endpoint phải gửi Pong có cùng application data, thực hiện sớm nhất có thể theo yêu cầu giao thức. Những WebSocket implementation tuân thủ chuẩn thường thực hiện **việc đáp Pong tự động**. Ứng dụng không nên tự gửi thêm một Pong trùng lặp chỉ vì thấy Ping khi runtime đã làm điều đó.

~~~mermaid
sequenceDiagram
    participant S as Tomcat
    participant C as WebSocket client
    S->>C: Ping(payload=42)
    C-->>S: Pong(payload=42)
    S->>S: Đối chiếu payload và deadline
    Note over S,C: Nếu không có Pong đúng hạn thì nghi ngờ liveness
~~~

### 7.1. Payload và giới hạn control frame

Theo RFC 6455:

- Control frame không được fragmented.
- Payload control frame tối đa 125 byte.
- Pong phản hồi Ping phải mang cùng application data như Ping đã nhận.
- Pong được gửi không cần Ping trước đó cũng hợp lệ, nhưng không nên coi đó là phản hồi cho một Ping đang chờ.

Nên gửi payload nhỏ chứa nonce hoặc sequence/timestamp để liên hệ từng Pong với Ping trước đó. Không đưa token truy cập, session ID, thông tin khách hàng hoặc mật khẩu vào Ping.

Ví dụ:

~~~text
Ping #45: sequence 45, sentAt monotonicTime
Pong #45: same payload
Round trip time = now - sentAt
~~~

Round trip time phản ánh độ trễ kiểm tra peer; nó không đại diện chính xác cho latency xử lý nghiệp vụ của ứng dụng.

### 7.2. Jakarta WebSocket API gửi Ping

Trên server dùng Jakarta WebSocket:

~~~java
import jakarta.websocket.Session;
import java.io.IOException;
import java.nio.ByteBuffer;

public final class PingSender {
    private PingSender() { }

    public static void sendPing(Session session, long sequence)
            throws IOException {
        if (!session.isOpen()) {
            return;
        }
        ByteBuffer payload =
                ByteBuffer.allocate(Long.BYTES).putLong(sequence);
        payload.flip();

        session.getBasicRemote().sendPing(payload);
    }
}
~~~

Ví dụ là helper gửi một Ping, **không phải một heartbeat scheduler hoàn chỉnh**. Ứng dụng phải gọi theo lịch phù hợp, ghi nhận Ping đang chờ, xử lý Pong và đóng khi quá deadline.

RemoteEndpoint.Basic có thể chặn trong khi gửi. Không đồng thời gọi nhiều phương thức gửi blocking trên một WebSocket session từ các thread không được đồng bộ; có trường hợp runtime báo IllegalStateException khi đang có một message send khác chưa xong. Với lượng kết nối lớn, nên thiết kế điều phối/serialization của sends, timeout và backpressure, không tạo riêng một thread vô hạn cho từng socket.

### 7.3. Nhận Pong trong Jakarta WebSocket endpoint

Jakarta WebSocket hỗ trợ nhận PongMessage bằng MessageHandler hoặc phương thức @OnMessage có tham số kiểu PongMessage.

~~~java
import jakarta.websocket.OnMessage;
import jakarta.websocket.PongMessage;
import jakarta.websocket.Session;
import java.nio.ByteBuffer;

public class PongReceiverExample {
    @OnMessage
    public void onPong(PongMessage pong, Session session) {
        ByteBuffer payload = pong.getApplicationData();
        if (payload.remaining() != Long.BYTES) {
            return; // Không phải payload của protocol heartbeat này
        }

        long sequence = payload.getLong();
        // Tìm đúng pending Ping của session + sequence.
        // Ghi nhận round-trip time và xóa deadline đã chờ.
        // Phần lưu trạng thái phải thread-safe.
    }
}
~~~

Đoạn trên minh họa phương thức handler và logic kiểm tra payload; khi sử dụng thật, đặt handler trong một @ServerEndpoint hoặc đăng ký MessageHandler theo API. Không kết luận session khỏe chỉ vì nhận một Pong bất kỳ: cần đối chiếu **đúng session, đúng nonce/sequence, đúng hạn**.

### 7.4. Những gì Ping/Pong chứng minh và không chứng minh

Pong đúng hạn cho biết WebSocket stack phía đối diện có khả năng phản hồi control frame qua đường truyền tại thời điểm đo. Nó **không** tự đảm bảo:

- Người dùng còn nhìn màn hình.
- Browser JavaScript đang xử lý sự kiện đúng hạn.
- Dữ liệu nghiệp vụ đã được ghi vào database.
- Authorization/session xác thực vẫn còn hợp lệ.
- Client sẽ tiếp tục sống trong giây tiếp theo.

Nếu nghiệp vụ yêu cầu client application thật sự còn xử lý, hãy dùng application-level heartbeat/acknowledgement hoặc message sequence acknowledgement.

## 8. Heartbeat ở tầng ứng dụng

Ngoài protocol control frames, ứng dụng có thể định nghĩa message:

~~~json
{"type":"ping","id":"h-45"}
~~~

và response:

~~~json
{"type":"pong","id":"h-45"}
~~~

Đây là **WebSocket text data message**, không phải Ping/Pong control frame của RFC 6455. Cùng tên ping/pong nhưng xử lý và semantics khác nhau.

### 8.1. Browser WebSocket API không phát control Ping

JavaScript chạy trong browser với WebSocket API truyền thống có:

~~~javascript
const socket = new WebSocket("wss://example.internal/shop/presence");
socket.send("hello"); // Text/Binary message
~~~

Browser tự xử lý protocol Ping/Pong control frames; ứng dụng JavaScript không có phương thức WebSocket.sendPing hoặc callback riêng để nhận Pong control frame. Do đó, nếu muốn JavaScript chủ động kiểm tra liveness của server, cần một message text/binary heartbeat ứng dụng và response tương ứng.

Ngược lại, một client Jakarta WebSocket, Node.js WebSocket library hoặc các công cụ WebSocket chuyên dụng có thể cho phép gửi/nhận control frames trực tiếp.

### 8.2. Dùng JSON heartbeat khi cần kiểm tra application path

Thiết kế message có thể gồm:

| Trường | Vai trò |
|---|---|
| type | Phân biệt heartbeat với message nghiệp vụ |
| id | Nonce/sequence để ghép response |
| sentAt | Timestamp phục vụ quan sát, không dùng làm nguồn xác thực |
| version | Tùy chọn cho protocol versioning |

Một heartbeat request nên nhỏ, không chứa thông tin cá nhân. Server phải xác thực/authorize kết nối theo chính sách, không coi việc client gửi ping là bằng chứng danh tính hợp lệ.

### 8.3. Heartbeat ứng dụng cần timeout độc lập

Ví dụ thiết kế:

~~~text
t = 00s: client gửi ping id=41
t = 03s: server trả pong id=41 => healthy
t = 25s: client gửi ping id=42
t = 35s: chưa thấy pong id=42 => unhealthy
t = 36s: client bỏ connection cũ, bắt đầu reconnect có backoff
~~~

Nếu server vẫn gửi các thông báo khác nhưng không trả pong của heartbeat mới, ứng dụng nên quyết định dựa trên **điều kiện liveness đã cam kết**, không tự xóa pending chỉ vì có bất kỳ message nào.

Nếu event loop của browser bị throttled khi tab nền hoặc thiết bị sleep, timer có thể chạy trễ. Dùng các mốc thời gian monotonic như performance.now() để đo deadline giữa các tick; không giả định setInterval luôn kích hoạt đúng từng giây.

## 9. Ví dụ Jakarta WebSocket endpoint trên Tomcat 10.1

Một endpoint tối giản minh họa cấu hình idle timeout và phản hồi heartbeat message do browser gửi:

~~~java
package com.example.shop.websocket;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.PongMessage;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/presence")
public class PresenceEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Tổng thời gian không có message gửi hoặc nhận.
        session.setMaxIdleTimeout(90_000L);

        // Client mẫu gửi heartbeat mỗi 25 giây;
        // timeout đọc kiểm tra hoạt động gửi từ client.
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
                Long.valueOf(75_000L));

        // Nếu ứng dụng còn dùng gửi blocking, đặt giới hạn
        // cho thao tác send để tránh chờ vô hạn.
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
                Long.valueOf(10_000L));
    }

    @OnMessage
    public String onText(String text, Session session) {
        // Demo protocol: ping:<id> -> pong:<id>.
        // Giới hạn độ dài để tránh lạm dụng và xử lý input tùy ý.
        if (text != null && text.length() <= 80
                && text.matches("ping:[A-Za-z0-9-]{1,64}")) {
            return "pong:" + text.substring(5);
        }
        return "unsupported";
    }

    @OnMessage
    public void onPong(PongMessage message, Session session) {
        // Chỉ cần xử lý nếu server thật sự gửi protocol Ping.
        // Ghép nonce đúng nếu có heartbeat scheduler phía server.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        // Hủy subscriptions, pending heartbeats, references.
        // Không giả định close reason luôn đủ xác định nguyên nhân.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Ghi log có kiểm soát; không log token, cookie hay payload riêng tư.
    }
}
~~~

Đây là ví dụ học tập: text protocol chưa phải schema production và còn thiếu authentication, rate limit, backpressure, message limit, metrics, reconnect protocol và state synchronization. Không triển khai public endpoint này trước khi bổ sung kiểm soát origin, xác thực/ủy quyền và giới hạn tài nguyên.

Đặc biệt, **không đặt READ_IDLE_TIMEOUT_MS ngắn** trên một endpoint chỉ nhận tin push mà client không có nghĩa vụ gửi heartbeat. Chọn các giá trị theo contract của từng loại WebSocket endpoint.

### 9.1. Cấu trúc WAR mẫu

~~~text
shop.war
├── index.html
├── js/presence.js
└── WEB-INF/
    ├── classes/
    │   └── com/example/shop/websocket/PresenceEndpoint.class
    └── lib/
        └── [Các dependency runtime nếu ứng dụng cần]
~~~

Với Tomcat 10.1, Jakarta WebSocket API được container cung cấp, nên dependency jakarta.websocket-api khi build WAR thường có Maven scope provided. Đừng đóng gói một bản API không tương thích để cố ghi đè container runtime.

### 9.2. Endpoint @ServerEndpoint dùng instance theo kết nối

Jakarta WebSocket thường tạo endpoint instance riêng cho một WebSocket kết nối theo mô hình annotation endpoint. Dù vậy, callback và các tác vụ bên ngoài vẫn có thể truy cập state từ nhiều thread; các biến trạng thái dùng chung, registry session và heartbeat metadata phải được thiết kế thread-safe.

Không giả định method @OnMessage luôn chạy cùng thread với một scheduler tự tạo. Tránh dùng Map không đồng bộ để lưu pending heartbeat của nhiều session.

### 9.3. Khi cần gửi protocol Ping từ server

PresenceEndpoint trên chỉ **nhận** Pong nếu server có gửi Ping. Muốn có heartbeat Ping do server khởi tạo:

1. Tạo **một scheduler cấp ứng dụng** hoặc service có lifecycle rõ ràng, không tạo một thread riêng cho mỗi WebSocket.
2. Đăng ký Session vào registry lúc @OnOpen, gỡ khỏi registry khi @OnClose hoặc @OnError.
3. Khi đến kỳ, nếu Session còn open và không có Ping chờ quá hạn, gửi Ping với nonce/sequence.
4. Lưu thời điểm gửi bằng monotonic clock và đối chiếu Pong tương ứng qua handler.
5. Nếu quá deadline hoặc send thất bại, đánh dấu kết nối không khỏe, đóng và gỡ tài nguyên.
6. Khi Context dừng, shutdown scheduler, hủy futures và giải phóng tham chiếu tới WebSocket Session.

Việc gửi Ping và ghi nhận pending state phải được thiết kế chống race condition với @OnClose, @OnError và các send đồng thời. Tách scheduler khỏi per-session threads giúp tránh hàng chục nghìn thread khi số kết nối lớn.

## 10. Ví dụ browser heartbeat và reconnect

Browser không gửi protocol Ping trực tiếp, nên đoạn JavaScript dưới đây dùng cặp message ping:id và pong:id mà server mẫu ở mục 9 xử lý.

~~~javascript
(() => {
    const contextPath = "/shop";
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const endpoint = protocol + "//" + location.host
            + contextPath + "/presence";

    const HEARTBEAT_EVERY_MS = 20_000;
    const PONG_DEADLINE_MS = 10_000;

    let ws = null;
    let heartbeatTimer = null;
    let reconnectTimer = null;
    let pending = null;
    let serial = 0;
    let attempts = 0;
    let stopped = false;

    function clearHeartbeat() {
        if (heartbeatTimer !== null) {
            clearInterval(heartbeatTimer);
            heartbeatTimer = null;
        }
        pending = null;
    }

    function scheduleReconnect() {
        if (stopped || reconnectTimer !== null) return;
        const base = Math.min(30_000, 1_000 * 2 ** Math.min(attempts++, 5));
        const jitter = 0.5 + Math.random();
        reconnectTimer = setTimeout(() => {
            reconnectTimer = null;
            connect();
        }, Math.round(base * jitter));
    }

    function connect() {
        if (stopped || ws !== null) return;

        const socket = new WebSocket(endpoint);
        ws = socket;

        function declareUnhealthy() {
            if (ws !== socket) return;
            clearHeartbeat();
            ws = null; // Bỏ tham chiếu kết nối cũ ngay.
            try {
                socket.close();
            } catch (ignored) {
                // Socket đã lỗi/đang đóng.
            }
            scheduleReconnect();
        }

        socket.onopen = () => {
            if (ws !== socket) return;
            attempts = 0;
            clearHeartbeat();

            heartbeatTimer = setInterval(() => {
                if (ws !== socket || socket.readyState !== WebSocket.OPEN) {
                    return;
                }

                const now = performance.now();
                if (pending !== null) {
                    if (now - pending.sentAt > PONG_DEADLINE_MS) {
                        declareUnhealthy();
                    }
                    return;
                }

                const id = String(++serial);
                pending = {id, sentAt: now};
                try {
                    socket.send("ping:" + id);
                } catch (ignored) {
                    declareUnhealthy();
                }
            }, HEARTBEAT_EVERY_MS);
        };

        socket.onmessage = event => {
            if (ws !== socket || typeof event.data !== "string") return;

            if (pending !== null &&
                    event.data === "pong:" + pending.id) {
                const rtt = performance.now() - pending.sentAt;
                pending = null;
                console.debug("WebSocket heartbeat RTT (ms):", rtt);
                return;
            }

            // Xử lý message nghiệp vụ ở nhánh riêng.
        };

        socket.onerror = () => {
            // Browser thường không tiết lộ chi tiết lỗi mạng.
            // Sự kiện close có thể đến sau; không reconnect trùng tại đây.
        };

        socket.onclose = event => {
            if (ws !== socket) return;
            clearHeartbeat();
            ws = null;
            console.debug("WebSocket closed:", event.code);
            scheduleReconnect();
        };
    }

    window.addEventListener("pagehide", () => {
        stopped = true;
        clearHeartbeat();
        if (reconnectTimer !== null) clearTimeout(reconnectTimer);
        reconnectTimer = null;
        if (ws !== null) ws.close(1000, "Page is leaving");
        ws = null;
    });

    connect();
})();
~~~

Đây là ví dụ thực hành cho một trang web đơn giản, chưa phải client library hoàn chỉnh. Trong ứng dụng SPA, còn phải chủ động dừng client khi component unmount, khi logout hoặc khi route không còn cần WebSocket. Việc xử lý pagehide ở ví dụ chỉ nhằm tránh reconnect khi trang rời đi; cần quản lý riêng vòng đời khi dùng bfcache, background page hoặc lifecycle của framework.

### 10.1. Tại sao mã kiểm tra cả websocket instance?

Kết nối cũ có thể phát event close hoặc message **sau khi kết nối mới đã được tạo**. Điều kiện:

~~~javascript
if (ws !== socket) return;
~~~

giúp callback của kết nối cũ không vô tình dọn timer hoặc thay trạng thái của kết nối mới.

### 10.2. Pending heartbeat không được tự xóa khi có message khác

Trong ví dụ, chỉ response pong có **đúng id** mới xóa pending. Một message nghiệp vụ bất kỳ, một Pong cũ hoặc một message từ socket cũ đều không đủ để xác minh liveness.

Với heartbeat interval 20 giây và deadline 10 giây, đoạn mã kiểm tra deadline ở lần tick tiếp theo, vì vậy **thời điểm phát hiện thực tế có thể trễ hơn 10 giây**. Nếu cần kiểm tra chính xác hơn, dùng timer riêng cho pending Pong hoặc tick kiểm tra ngắn hơn; vẫn phải chấp nhận browser timer throttling.

### 10.3. Browser timer không phải đồng hồ SLA

Khi tab ở nền, thiết bị sleep hoặc ứng dụng di động bị đóng băng, setInterval có thể bị trì hoãn đáng kể. Khi hoạt động lại:

- Client nên xác nhận connection state trước khi gửi nghiệp vụ.
- Nếu heartbeat cũ đã quá hạn, có thể bỏ kết nối và reconnect.
- Không giả định một sự kiện online của browser chứng minh WebSocket đã dùng được.
- Tránh reconnect đồng loạt hàng nghìn client bằng exponential backoff + jitter.

### 10.4. Reconnect chưa đồng nghĩa đã phục hồi trạng thái nghiệp vụ

Sau reconnect, server thường tạo một WebSocket Session **mới**. Client có thể phải:

1. Xác thực lại với session/token hợp lệ.
2. Khôi phục subscription topics/rooms.
3. Gửi last received event ID hoặc sequence.
4. Nhận snapshot và bù dữ liệu đã mất nếu protocol hỗ trợ.
5. Loại trùng các event được gửi lại.

WebSocket không tự bảo đảm durable message delivery hoặc replay qua một lần reconnect. Với hệ thống yêu cầu không mất tin, cần sequence, acknowledgement và lưu trữ message/event stream ở tầng ứng dụng.

## 11. Server-side scheduler và phát hiện heartbeat quá hạn

Khi server cần chủ động kiểm tra client, mô hình thường dùng là một service heartbeat cấp ứng dụng:

~~~mermaid
flowchart TD
    A["Scheduled heartbeat tick"] --> B["Lấy snapshot các sessions đang quản lý"]
    B --> C{"Session còn open?"}
    C -->|Không| D["Gỡ registry và cleanup"]
    C -->|Có| E{"Có Ping chờ quá deadline?"}
    E -->|Có| F["Đánh dấu unhealthy, close, cleanup"]
    E -->|Không| G{"Có Ping đang chờ?"}
    G -->|Có| H["Đợi phản hồi; không gửi dồn"]
    G -->|Không| I["Gửi Ping nonce mới, lưu sentAt"]
    I --> J["On Pong: kiểm tra nonce và đo RTT"]
    J --> K["Xóa pending Ping đúng session"]
~~~

### 11.1. Các cấu trúc dữ liệu tối thiểu

Một heartbeat manager cần giữ trạng thái riêng cho từng WebSocket Session:

~~~text
sessionId -> {
  sessionReference,
  lastPingSequence,
  lastPingSentAtMonotonic,
  pendingSequence,
  lastValidPongAtMonotonic,
  connectionState
}
~~~

Đây là dữ liệu trong bộ nhớ server phục vụ kết nối đang hoạt động. Không nhất thiết phải lưu mỗi Pong vào database. Session ID ở đây là định danh WebSocket Session trong JVM, không phải HttpSession ID và không nên được dùng làm token xác thực.

### 11.2. Tạo một scheduler dùng chung, không tạo một thread mỗi socket

Thiết kế không nên làm:

~~~text
@OnOpen:
  new Thread(() -> while connectionOpen: sleep(20s); sendPing())
~~~

Với 50.000 kết nối, một thread riêng cho mỗi socket gây tiêu hao bộ nhớ và scheduler overhead nghiêm trọng. Thay vào đó sử dụng ScheduledExecutorService với một số worker giới hạn hoặc event-loop/timer service phù hợp.

Cần lập kế hoạch tránh việc một Ping blocking kéo dài làm chậm tất cả các session trong cùng scheduler thread. Có thể phân tách điều phối deadline và thao tác I/O, đặt send timeout, giới hạn số Ping in-flight và tránh buffer vô hạn.

### 11.3. Cleanup khi đóng hoặc redeploy

Với @OnClose/@OnError:

- Gỡ session khỏi registry.
- Hủy pending heartbeat/deadline và subscription.
- Dọn mọi reference tới Session, Endpoint hoặc object do webapp classloader tạo.
- Không retry một session đã đóng như thể nó vẫn có thể gửi được.

Khi Context dừng, một ServletContextListener hoặc lifecycle service phải shutdown scheduler dùng chung, cancel các task và giải phóng registry. Nếu không, thread còn sống có thể giữ Webapp ClassLoader cũ và gây leak qua nhiều lần WAR redeploy.

### 11.4. Deadline và race condition

Có thể xảy ra thứ tự:

~~~text
t0: Deadline checker quyết định Pong quá hạn
t0+1ms: Pong đến ngay khi đang close
t0+2ms: @OnClose cleanup
~~~

Vì vậy state transition cần được đồng bộ hoặc dùng các cấu trúc concurrent/atomic; mục tiêu không phải ngăn mọi close đã quyết định, mà là đảm bảo chỉ cleanup một lần và không hồi sinh một kết nối đã bị đánh dấu terminal.

Đừng ghi log một heartbeat bị trễ là “client cố ý ngắt kết nối”. Có thể là network partition, thread starvation, GC pause, proxy timeout hoặc scheduler delay.

## 12. Timeout của proxy và load balancer

Một WebSocket đi qua reverse proxy có thể bị đóng bởi thành phần trung gian **trước** khi Tomcat idle timeout hoặc heartbeat deadline của ứng dụng kích hoạt.

~~~mermaid
flowchart LR
    B["Browser"]
    P["Ingress / Nginx / Load Balancer"]
    T["Tomcat WebSocket endpoint"]
    B <-->|"WSS / WebSocket"| P
    P <-->|"HTTP Upgrade + WebSocket frames"| T
~~~

Mỗi thành phần có thể đếm “idle” khác nhau:

| Lớp | Idle timeout có thể dựa trên | Hậu quả |
|---|---|---|
| Tomcat WebSocket Session | Message được gửi/nhận theo Jakarta API | Container đóng Session |
| Tomcat read/write idle | Message nhận hoặc gửi theo từng chiều | Đóng nếu một hướng ngừng |
| Nginx proxy_read_timeout | Không nhận dữ liệu từ upstream server trong một khoảng | Nginx đóng kết nối proxy |
| Load balancer/ingress | TCP flow/connection idle hoặc timeout do nhà cung cấp định nghĩa | Kết nối được thu hồi |
| Firewall/NAT | Không thấy lưu lượng/không còn state trong bảng NAT | Kết nối có thể trở thành half-open |
| Browser/OS | Network switch, sleep, power saving | Client bị ngắt hoặc timer chậm |

Theo tài liệu Nginx WebSocket proxying, proxy đọc từ upstream có timeout mặc định 60 giây. Nếu server không truyền dữ liệu trong thời gian đó, proxy có thể đóng kết nối; server gửi WebSocket Ping frame định kỳ là một cách làm mới bộ đếm phù hợp.

### 12.1. Ví dụ Nginx proxy WebSocket

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.internal;

    location /shop/presence {
        proxy_pass http://tomcat_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 100s;
        proxy_send_timeout 100s;
    }
}
~~~

Đây là **đoạn cấu hình minh họa**, chưa khai báo upstream và certificates/TLS policy, chưa đủ để triển khai production. Thuộc tính proxy_http_version 1.1 được khai báo tường minh để tương thích với nhiều phiên bản Nginx; WebSocket proxy cần các header Upgrade/Connection đúng.

### 12.2. Chọn heartbeat interval nhỏ hơn proxy idle

Một cấu hình tham khảo cho endpoint app-level heartbeat:

~~~text
Client application ping:       mỗi 20 giây
Expected application pong:     trong 10 giây
Tomcat READ_IDLE_TIMEOUT_MS:   75 giây
Tomcat max idle tổng:          90 giây
Nginx proxy_read_timeout:     100 giây
~~~

Nếu server phản hồi pong ứng dụng sau mỗi ping, các response server→proxy đủ thường xuyên để tránh proxy_read_timeout 100 giây trong điều kiện bình thường. Tuy nhiên thứ tự ngưỡng không tự đảm bảo mọi trường hợp: cần dự phòng trễ mạng, JVM GC pauses, event-loop scheduling và browser background throttling.

Với **server protocol Ping** mỗi 25 giây, Nginx có thể quan sát dữ liệu server→proxy và làm mới proxy_read_timeout, theo hướng dẫn WebSocket proxying của Nginx. Nếu chỉ **client gửi text message** nhưng server không phản hồi, lưu lượng client→proxy có thể không làm mới bộ đếm proxy_read_timeout theo hướng đọc từ upstream.

### 12.3. LB idle timeout không có một con số chung

Cloud LB, API gateway, ingress controller, service mesh và CDN có những giá trị mặc định, giới hạn và cách áp dụng timeout riêng. Không giả định “mọi load balancer đều 60 giây”. Kiểm tra đúng sản phẩm, phiên bản, cài đặt listener/route và thời điểm thay đổi configuration.

Nếu một LB không hỗ trợ WebSocket lâu dài hoặc có idle timeout không thể tăng, tăng Tomcat Session.setMaxIdleTimeout sẽ không giúp giữ kết nối qua LB đó.

### 12.4. Timeout không phải giải pháp cho NAT/đường truyền quá tải

Nếu NAT/firewall thu hồi state, heartbeat tạo lưu lượng có thể giúp giữ đường truyền. Nhưng nếu kết nối thật sự bị mất, heartbeat chỉ **phát hiện** và giúp khởi động reconnect; nó không hồi sinh socket TCP cũ.

Chọn interval quá ngắn sẽ tăng traffic/CPU và có thể làm pin thiết bị di động hao nhanh. Chọn interval quá dài tạo thời gian phát hiện mất mạng lâu, làm UI hiển thị online sai hoặc giữ resource server không cần thiết.

## 13. TCP keepalive và WebSocket heartbeat khác nhau

TCP có cơ chế keepalive ở hệ điều hành, nhưng không nên đồng nhất nó với WebSocket Ping/Pong:

| Cơ chế | Tầng | Đang kiểm tra điều gì? | Giới hạn |
|---|---|---|---|
| TCP keepalive | OS / TCP stack | Khả năng phản hồi của TCP peer theo probes | Chu kỳ OS có thể rất dài; không chứng minh WebSocket handler khỏe |
| WebSocket protocol Ping/Pong | RFC 6455 | WebSocket peer phản hồi control frame | Không chứng minh nghiệp vụ đã xử lý |
| Application-level ping/pong | Protocol của app | App handler và event loop có thể phản hồi message | Cần tự viết, giám sát và bảo vệ |
| Application acknowledgement | Protocol của app | Message nghiệp vụ đã được nhận/xử lý theo định nghĩa | Đòi hỏi lưu trạng thái/idempotency/replay |

TCP keepalive có thể hỗ trợ phát hiện một số kết nối chết ở tầng mạng nhưng mặc định thường không đủ nhanh cho yêu cầu cập nhật presence theo giây. Mức thời gian phụ thuộc OS và Connector; đừng dựa vào “TCP tự biết” để đảm bảo UI cập nhật nhanh sau khi người dùng mất mạng.

Trong nhiều hệ thống, **protocol Ping/Pong** phù hợp để duy trì connection liveness với overhead thấp; **application heartbeat** phù hợp khi cần biết browser JavaScript hoặc logic client thực sự đáp ứng. Có thể dùng một hoặc cả hai, nhưng cần tránh gửi dư nhiều loại Ping dẫn đến tải không cần thiết.

### 13.1. Một người dùng có nhiều kết nối

Người dùng có thể mở nhiều tab, điện thoại và máy tính cùng lúc. Một WebSocket connection đã timeout không đồng nghĩa tài khoản đã offline hoàn toàn.

Presence nên được thiết kế dựa trên tập connection của người dùng, có TTL/liveness cho từng connection, rồi tổng hợp trạng thái online. Không xóa trạng thái online toàn bộ tài khoản khi chỉ một tab phát sự kiện @OnClose.

## 14. Close frame, close codes và lý do đóng

Khi một phía muốn đóng kết nối một cách lịch sự, nó gửi Close control frame. Peer có thể trả Close, sau đó TCP connection được giải phóng theo RFC 6455.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: Close(code=1000, reason)
    B-->>A: Close(code=1000)
    Note over A,B: Hoàn tất close handshake và kết thúc TCP
~~~

Một số close codes thường gặp:

| Code | Ý nghĩa theo giao thức | Khi gặp |
|---|---|---|
| 1000 | Normal Closure | Kết nối đóng chủ động, đúng quy trình |
| 1001 | Going Away | Peer rời đi, server shutdown hoặc page navigation |
| 1002 | Protocol Error | Frame không tuân thủ giao thức |
| 1003 | Unsupported Data | Peer nhận loại dữ liệu không hỗ trợ |
| 1006 | Abnormal Closure (reserved) | Chỉ báo quan sát cục bộ khi không có Close frame hợp lệ |
| 1008 | Policy Violation | Ứng dụng hoặc endpoint từ chối theo policy |
| 1009 | Message Too Big | Message vượt kích thước cho phép |
| 1011 | Unexpected Condition | Server gặp tình trạng bất ngờ, không thể tiếp tục |

**Không gửi code 1006 trong Close frame**. Theo RFC 6455, 1006 dành để mô tả trường hợp đóng bất thường khi không có close status từ peer. Browser onclose có thể thấy event.code=1006 nhưng application không được gọi socket.close(1006).

### 14.1. 1000 và 1006 không thể hiện toàn bộ nguyên nhân

1000 có thể đến từ logout hoặc tab rời đi; 1006 có thể do Wi-Fi mất, proxy cắt, crash hoặc TLS/socket error. Dựa vào close code đơn lẻ không phân biệt được root cause.

Cần bổ sung:

- Context path, instance/node và connection ID tạm thời.
- Thời gian kết nối được mở.
- Last inbound/outbound message timestamp.
- Last Ping/Pong timestamp và RTT (nếu có).
- Có heartbeat quá deadline hay send failure không.
- Proxy/server deployment event gần thời điểm đóng.

Không log raw cookie, authorization header hay payload có thông tin riêng tư chỉ để tìm nguyên nhân close.

### 14.2. Thao tác close từ server

Trong Jakarta WebSocket:

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;

public final class SessionCloser {
    private SessionCloser() { }

    public static void closeNormally(Session session) throws IOException {
        if (session.isOpen()) {
            session.close(new CloseReason(
                    CloseReason.CloseCodes.NORMAL_CLOSURE,
                    "Client requested disconnect"));
        }
    }
}
~~~

Close reason theo RFC 6455 phải ngắn và hợp lệ với encoding UTF-8; không đưa exception stack trace, session ID hoặc secret vào reason. Nếu kết nối đã chết ở tầng transport, gửi Close frame có thể thất bại; application phải sẵn sàng cleanup ngay cả khi không nhận được Close từ peer.

### 14.3. @OnClose, @OnError và sự kiện bất thường

@OnClose là điểm thích hợp để cleanup khi runtime biết Session đóng; @OnError hữu ích để ghi nhận lỗi WebSocket runtime. Tuy nhiên:

- Một số mất mạng đột ngột không tạo sự kiện ngay.
- @OnError không phải một event bắt buộc cho mọi tình huống close bình thường.
- Lỗi có thể xảy ra trong scheduler/send trước khi @OnClose chạy.
- Context shutdown có thể dọn Session theo trình tự khác với client nhấn Disconnect.

Thiết kế cleanup **idempotent**: gọi hai lần không gây lỗi, không để lại registry hoặc pending task.

## 15. Authentication, session hết hạn và security

Kết nối WebSocket thường khởi tạo qua HTTP Upgrade, có thể nhận cookie hoặc credential theo chính sách ứng dụng. Sau khi Upgrade, không có nghĩa mỗi WebSocket message sẽ đi qua lại mọi Filter hoặc interceptor của HTTP Servlet stack.

Các tình huống cần xét:

- Người dùng logout ở một tab nhưng WebSocket tab khác vẫn đang mở.
- HttpSession hết hạn, nhưng WebSocket Session chưa bị đóng ngay do idle timeout dài.
- Access token hết hạn giữa phiên WebSocket.
- Quyền người dùng bị thu hồi trong khi connection vẫn hoạt động.
- Reverse proxy đổi node sau sự cố và client reconnect.

Không xem Ping/Pong là chứng minh authentication còn hiệu lực. Heartbeat chỉ giúp kiểm tra đường truyền hoặc khả năng phản hồi.

### 15.1. Liên hệ HttpSession và WebSocket Session

Jakarta Servlet HttpSession lưu trạng thái phiên HTTP; jakarta.websocket.Session đại diện WebSocket connection. Tomcat có cơ chế riêng trong một số trường hợp để theo dõi WebSocket connections liên quan authenticated HTTP session, nhưng behavior cần kiểm tra theo bản Tomcat và security configuration.

Nếu nghiệp vụ yêu cầu đóng WebSocket ngay khi logout hoặc khóa tài khoản:

1. Lưu mapping account/session → tập WebSocket connection có kiểm soát.
2. Khi logout/revoke, gửi close hoặc thông báo reauthentication, rồi dọn mapping.
3. Với cluster, phát thông điệp thu hồi sang các node đang giữ WebSocket tương ứng.
4. Không coi việc xóa browser cookie là tự đóng socket đã Upgrade.

### 15.2. Origin, WSS và rate limit

Một endpoint WebSocket công khai cần:

- Dùng wss:// khi trang chạy HTTPS; tránh mixed content hoặc ws:// trên mạng không tin cậy.
- Xác minh Origin theo các origin được phép với browser clients. CORS thông thường cho fetch không tự bảo vệ WebSocket handshake theo cùng cách.
- Xác thực và phân quyền connection lẫn message nghiệp vụ quan trọng.
- Giới hạn số connection theo người dùng/IP/tenant, kích thước message và tần suất heartbeat.
- Tránh làm lộ session ID hoặc bearer token qua URL/log.
- Kiểm tra idle connection cleanup sau khi authentication không hợp lệ.

Nếu dùng cookie xác thực và không kiểm tra Origin, ứng dụng có thể đối mặt với cross-site WebSocket hijacking trong một số kịch bản. SameSite có thể giúp giảm rủi ro nhưng không nên là lớp bảo vệ duy nhất.

### 15.3. Không dùng heartbeat để vượt qua chính sách hết hạn

Một heartbeat đều đặn có thể giữ kết nối khỏi idle timeout, nhưng **không nên tự gia hạn session xác thực vô hạn**. Cần phân biệt thời hạn truy cập logic, TTL đăng nhập và liveness của kết nối.

Ví dụ nếu chính sách yêu cầu người dùng đăng nhập lại sau 8 giờ, việc browser gửi ping cứ 20 giây không được vô hiệu hóa chính sách này. Ứng dụng phải đánh giá authentication expiry độc lập với heartbeat.

## 16. Backpressure, heartbeat và quá tải

Khi server gửi nhanh hơn mức client tiêu thụ, buffer và hàng đợi gửi có thể tăng. WebSocket frame gửi thành công ở phía server có thể chỉ có nghĩa dữ liệu đã đi vào buffer local/network stack; nó không đảm bảo client đã xử lý.

Các dấu hiệu:

- blocking send lâu hoặc timeout.
- Async send future/callback có lỗi hoặc chậm.
- Hàng đợi outbound ngày càng lớn.
- Heap/direct memory tăng theo số kết nối.
- Heartbeat Ping bị chậm vì nhiều message đang chờ.
- Tỷ lệ Pong timeout tăng khi CPU/GC hoặc I/O bị quá tải.

### 16.1. Liveness false positive khi server bị nghẽn

Nếu server không có thời gian chạy scheduler hoặc không gửi Ping đúng kỳ, một thuật toán kiểm tra deadline chỉ dựa trên wall-clock có thể đánh dấu nhiều kết nối khỏe là đã chết.

Để giảm false positive:

- Dùng monotonic clock như System.nanoTime() để đo elapsed time.
- Theo dõi scheduler delay và JVM GC pauses.
- Phân biệt deadline tính từ lúc **Ping đã gửi thành công** với thời điểm scheduler định gửi.
- Có ngưỡng grace phù hợp với latency/GC thực tế.
- Tránh gửi Ping mới khi Ping cũ còn chờ.
- Giới hạn số send đang chờ và đóng slow consumers theo chính sách rõ ràng.

### 16.2. Blocking send và async send

RemoteEndpoint.Basic.sendText thường chặn tới khi message được ghi vào underlying connection; khi socket đang busy, send đồng thời có thể gặp IllegalStateException. RemoteEndpoint.Async hỗ trợ gửi không đồng bộ, có SendHandler/Future và send timeout.

Với nhiều kết nối, chọn model gửi phù hợp, đặt giới hạn queue và đảm bảo scheduler heartbeat không bị khóa bởi I/O chậm. Thử kịch bản client cố tình không đọc message để xem hệ thống giải phóng resource đúng cách.

### 16.3. Không tăng timeout vô hạn để che backpressure

Nếu một kết nối mất mạng, không có Pong và mọi write đều bị kẹt, tăng mọi timeout lên hàng giờ chỉ giữ thêm memory/queues/FD. Trước tiên tìm nguyên nhân và xử lý slow consumer, send timeout, heartbeat deadline, connection cleanup.

## 17. Monitoring và phân tích kết nối bất thường

WebSocket thường có số lượng kết nối đồng thời lớn, thời gian sống dài và message rate biến động. Chỉ giám sát HTTP 101 hoặc tổng request HTTP là không đủ.

Các chỉ số nên thiết kế ở tầng WebSocket:

| Metric gợi ý | Kiểu | Ý nghĩa |
|---|---|---|
| websocket_connections_active | Gauge | Kết nối đang được server registry quản lý |
| websocket_connections_opened_total | Counter | Tổng số connection mới |
| websocket_connections_closed_total | Counter | Tổng số connection được cleanup |
| websocket_close_abnormal_total | Counter | Close không có handshake bình thường hoặc failure |
| websocket_idle_timeout_total | Counter | Kết nối hết hạn idle do policy |
| websocket_heartbeat_sent_total | Counter | Tổng heartbeat/Ping đã gửi |
| websocket_heartbeat_pong_total | Counter | Số response Pong hợp lệ đã nhận |
| websocket_heartbeat_timeout_total | Counter | Số kiểm tra liveness thất bại |
| websocket_heartbeat_rtt_seconds | Histogram | Phân bố RTT của heartbeat |
| websocket_reconnect_total | Counter phía client | Số lần client phải reconnect |
| websocket_send_failures_total | Counter | Lỗi gửi/backpressure |
| websocket_send_queue_depth | Gauge | Số message chờ gửi nếu có queue |
| websocket_heartbeat_scheduler_lag_seconds | Gauge/Histogram | Độ trễ chạy heartbeat tick |

Các tên là quy ước minh họa, không phải metric chuẩn mặc định mà Tomcat tự cung cấp. Khi triển khai, chọn tên/đơn vị phù hợp hệ thống metrics đang dùng.

### 17.1. Phân biệt close bình thường và mất mạng

Một connection có thể được dọn khi:

- User đóng tab.
- Server chủ động ngắt do authorization expiry.
- Proxy đóng vì idle.
- Heartbeat timeout.
- Tomcat context reload.
- Lỗi send.

Ghi một reason code nội bộ có cardinality thấp, chẳng hạn normal, idle, heartbeat_timeout, send_failure, shutdown, auth_expired, transport_error. Không dùng raw exception text hoặc user ID làm nhãn metrics.

### 17.2. Ước lượng tỷ lệ heartbeat lỗi

Ví dụ trong cửa sổ 5 phút:

~~~text
heartbeat sent delta   = 100000
heartbeat timeout delta = 320
heartbeat timeout ratio = 320 / 100000 = 0.32%
~~~

Chỉ số này có ý nghĩa nếu xác định rõ một heartbeat request chỉ sinh tối đa một kết quả success/timeout và xử lý pending heartbeat khi đóng kết nối. Nếu một session bị đóng trước khi hết hạn, cần quyết định cách gán kết quả để không đếm sai.

Theo dõi theo cụm node, endpoint class, client version, vùng mạng nếu phù hợp; không gắn tên tài khoản hay IP cá nhân trực tiếp vào metric label có cardinality cao.

### 17.3. Phân biệt downtime với lượng kết nối ít

websocket_connections_active giảm có thể do traffic giảm tự nhiên, deployment drain hoặc lỗi hạ tầng. Kết hợp:

- số request WebSocket Upgrade thành công/thất bại;
- thời gian kết nối trung vị và phân vị;
- tỷ lệ Close 1006/heartbeat timeout;
- số client reconnect;
- error rate/latency của API HTTP liên quan;
- trạng thái proxy và node Tomcat.

Không báo động ngay khi có 1006 đơn lẻ; cần tần suất/tỷ lệ và bối cảnh. Ngược lại, nhiều kết nối đứng yên mãi không có Pong có thể là leak chứ không phải “ổn định”.

## 18. Bộ kiểm thử thực tế

Nên thực hành ở staging với quyền vận hành, client test và dữ liệu thử nghiệm. Tránh ngắt mạng hoặc restart production chỉ để kiểm tra heartbeat.

### 18.1. Kiểm tra idle timeout khi không có lưu lượng

1. Tạo endpoint thử nghiệm có setMaxIdleTimeout(30_000L).
2. Kết nối một WebSocket client không gửi/nhận message sau handshake.
3. Quan sát thời điểm @OnClose và metric idle.
4. Đối chiếu khoảng trễ với chu kỳ background expiration của Tomcat.
5. Lặp lại khi không có reverse proxy để xác định container behavior.

Kỳ vọng: phiên có thể được Tomcat đóng khi không hoạt động, nhưng không nhất thiết đúng từng mili giây; đừng định nghĩa test là phải close đúng ở t=30.000ms.

### 18.2. Test read idle và write idle riêng

**Case A: server chỉ gửi dữ liệu.** Nếu đặt READ_IDLE_TIMEOUT_MS ngắn mà client không gửi, kết nối có thể bị đóng mặc dù server vẫn push. Đây là dấu hiệu policy sai nếu mô hình ứng dụng chỉ yêu cầu client nhận.

**Case B: client chỉ gửi dữ liệu.** Nếu đặt WRITE_IDLE_TIMEOUT_MS ngắn và server không có nhiệm vụ gửi, kết nối có thể bị đóng dù client gửi đều.

**Case C: hai chiều có hoạt động.** Nếu cả read và write idle được cấu hình, xác minh không một hướng nào vượt ngưỡng.

Mục đích kiểm thử là chứng minh chính sách phù hợp **mô hình lưu lượng**, không phải tối thiểu hóa mọi con số timeout.

### 18.3. Test protocol Ping/Pong

Dùng client library/công cụ hỗ trợ WebSocket control frames để:

1. Kết nối và nhận Ping từ server.
2. Xác minh client trả Pong với cùng payload.
3. Cố tình ngăn phản hồi Pong trong một client test được kiểm soát.
4. Quan sát pending heartbeat timeout, close/cleanup và reconnect.
5. Kiểm tra ứng dụng không gửi vô hạn Ping mới khi một Ping chưa được phản hồi.

Browser DevTools có thể hiển thị các WebSocket messages/frames tùy trình duyệt, nhưng JavaScript WebSocket API không cho phép phát protocol Ping trực tiếp. Đối với browser, dùng application ping/pong như ví dụ mục 10.

### 18.4. Test mất mạng không có Close frame

Trong môi trường kiểm thử:

- Ngắt mạng của client khi session đang mở, không gọi WebSocket.close().
- Quan sát local readyState và @OnClose/@OnError từ hai phía.
- Đo thời gian tới khi deadline heartbeat phát hiện không có phản hồi.
- Khôi phục mạng, kiểm tra reconnect và resubscribe.

Kỳ vọng: không có đảm bảo hai bên nhận close event ngay thời điểm mạng mất. Ứng dụng phải dựa trên timeout và reconnect policy chứ không chỉ sự kiện Close được truyền đúng cách.

### 18.5. Test proxy idle timeout

1. Kết nối qua Nginx/ingress, ghi lại proxy_read_timeout đang áp dụng.
2. Tạm thời tắt server heartbeat trong môi trường test và không gửi message outbound.
3. Quan sát proxy đóng kết nối theo timeout tương ứng.
4. Bật server protocol Ping hoặc application response định kỳ với interval nhỏ hơn timeout.
5. Xác minh kết nối hoạt động lâu hơn mà không làm tăng heartbeat timeout bất thường.

Đừng thay đổi proxy toàn cụm production chỉ để xác minh một endpoint thử nghiệm; ưu tiên route staging riêng.

### 18.6. Test restart, redeploy và scale-down

Khi Context reload hoặc node bị drain:

- Server nên gửi close reason phù hợp khi có điều kiện, không hứa luôn gửi được nếu process bị kill.
- Client nhận onclose hoặc heartbeat timeout nếu đường truyền mất đột ngột.
- Reconnect không đổ đồng loạt vào một node (có jitter).
- Client khôi phục subscriptions, authorization và dữ liệu chưa đồng bộ.
- Registry/scheduler trên node cũ giải phóng tài nguyên.

Nếu load balancer có sticky sessions, cần kiểm tra kế hoạch reconnect khi node cũ đã bị xóa; session stickiness không đảm bảo client tiếp tục tới node cũ mãi mãi.

### 18.7. Test browser background và thiết bị di động

Đưa tab vào background, khóa màn hình và cho máy sleep. Khi resume:

1. Kiểm tra timer bị trễ bao lâu.
2. Đảm bảo heartbeat deadline không gây loop reconnect liên tục.
3. Nếu socket vẫn mở nhưng ứng dụng cần tính chính xác trạng thái, yêu cầu xác minh lại.
4. Giới hạn retry để tránh bão kết nối khi hàng nghìn client online cùng lúc.

Không giả định số giây đặt trong setInterval luôn được thực thi đúng trên mọi trình duyệt và hệ điều hành.

### 18.8. Chọn công cụ kiểm tra

- Browser DevTools: xem WebSocket handshake, Frames/Messages, close codes và headers.
- JDK Jakarta WebSocket client: gửi/nhận protocol Ping/Pong, mô phỏng timeout có kiểm soát.
- WebSocket CLI như wscat/websocat: kết nối, gửi text heartbeat hoặc giả lập một số kịch bản tùy chức năng cụ thể.
- Proxy log: xem thời điểm Upgrade, upstream disconnect và timeout.
- Tomcat application log: ghi @OnOpen, @OnClose, @OnError và cleanup reason với connection ID đã ẩn danh.
- Metrics/trace: đo heartbeat RTT, reconnect và tần suất close.

Lệnh curl -I/GET đơn giản không thay thế một WebSocket client có khả năng thực hiện Upgrade và trao đổi frames sau HTTP 101. Để chẩn đoán đầy đủ, dùng công cụ hiểu giao thức WebSocket.

## 19. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/xử lý |
|---|---|---|
| Kết nối đóng gần đúng mỗi 60 giây | Nginx proxy_read_timeout mặc định hoặc middlebox timeout tương tự | Kiểm tra proxy config và server→proxy frames |
| Tomcat đóng dù server vẫn push đều | READ_IDLE_TIMEOUT_MS đặt ngắn, client không gửi | Kiểm tra hướng inbound, heartbeat contract |
| Tomcat đóng dù client vẫn gửi đều | WRITE_IDLE_TIMEOUT_MS đặt ngắn, server không gửi | Kiểm tra outbound policy |
| Kết nối không bao giờ tự hết hạn | maxIdleTimeout không dương, không có read/write timeout | Đặt timeout theo nghiệp vụ, thêm heartbeat nếu cần |
| Kết nối mất mạng nhưng isOpen vẫn true | Half-open TCP chưa được phát hiện | Ping/Pong có deadline, theo dõi send failure |
| Browser không thấy Ping control frame trong JS | WebSocket browser API không expose protocol Ping | Dùng application-level heartbeat |
| Nhận Pong nhưng client UI vẫn treo | Protocol Pong do runtime trả, app event loop không khỏe | Dùng application ack/heartbeat cho kiểm tra ứng dụng |
| Nhiều kết nối timeout cùng lúc | JVM GC pause, scheduler lag, proxy/LB restart | Quan sát GC/scheduler/infra events, tăng grace hợp lý |
| onclose có code 1006 | Đóng bất thường không nhận Close frame hợp lệ | So proxy logs, network, node restart; không gửi 1006 |
| Reconnect storm sau lỗi mạng diện rộng | Client retry ngay, không có backoff/jitter | Exponential backoff, jitter, retry budget |
| Sau reconnect không nhận topic cũ | Subscription state gắn WebSocket Session cũ | Resubscribe và sync message offsets |
| Memory tăng theo lần redeploy | Scheduler/session registry không shutdown | Dọn trong contextDestroyed, @OnClose, hủy futures |
| Heartbeat làm CPU tăng cao | Tick quá dày, một task mỗi connection, log quá nhiều | Một scheduler dùng chung, lấy mẫu metrics, giới hạn tần suất |
| Send Ping có IOException hoặc IllegalStateException | Socket lỗi hoặc send đồng thời | Serialize sends, timeout, close & cleanup |
| Client bị nhận 401/403 trước khi mở WebSocket | Authentication/authorization handshake bị từ chối | Kiểm tra HTTP Upgrade auth và Origin |
| Server trả 101 nhưng client lập tức lỗi | Proxy không forward frames đúng, TLS/network hoặc protocol failure | Xem WS Frames và log cả hai phía |
| Phiên đã logout nhưng socket vẫn nhận dữ liệu | WebSocket Session không bị revoke đồng bộ | Mapping session–connection, close khi logout/revoke |
| App ping không được coi là Pong | Protocol mismatch: ping:id vs JSON, id không khớp | Đối chiếu message schema/correlation ID |
| Proxy gửi client→server liên tục nhưng vẫn đóng | proxy_read_timeout đo upstream→proxy | Server trả heartbeat hoặc protocol Ping phù hợp |

### 19.1. Thứ tự tìm nguyên nhân

1. Xác định có HTTP 101 thành công không.
2. Xác định disconnect xảy ra trước hay sau Upgrade.
3. Ghi thời gian kết nối sống được và close code.
4. Đối chiếu idle timeout ở Tomcat và proxy/LB.
5. Xem có protocol Ping/Pong hay application heartbeat không.
6. Xem last inbound/outbound activity và pending Ping deadline.
7. Kiểm tra scheduler lag, GC pauses, blocked send, backpressure.
8. Kiểm tra restart/redeploy, proxy failover và mạng của client.
9. Xem reconnect state machine và cleanup old sessions.
10. Điều chỉnh **một** tham số/lớp một lần và kiểm chứng lại.

### 19.2. Không ghi log làm lộ thông tin nhạy cảm

Log điều tra nên có connection ID tạm, endpoint, node, close reason nội bộ và thời gian. Không ghi đầy đủ cookie, session token, access token, dữ liệu cá nhân hoặc body message. Heartbeat payload nên không mang secret để việc trace/debug an toàn hơn.

## 20. Checklist triển khai production

1. Đã xác định rõ WebSocket endpoint hai chiều, chỉ nhận hay chỉ gửi.
2. Có Session.setMaxIdleTimeout hữu hạn phù hợp hoặc lý do rõ nếu dùng vô hạn.
3. Nếu dùng READ_IDLE_TIMEOUT_MS/WRITE_IDLE_TIMEOUT_MS, đã thử với traffic thực tế của từng hướng.
4. Đã kiểm tra timeout cấp Tomcat, Nginx, ingress, LB, service mesh và firewall/NAT.
5. Interval heartbeat có khoảng đệm so với timeout của proxy.
6. Protocol Ping có payload ngắn, nonce đối chiếu và deadline hợp lý.
7. Nếu client là browser, dùng application heartbeat khi cần JS xác minh phản hồi.
8. Không đánh dấu peer healthy chỉ dựa vào isOpen hoặc vừa gọi send thành công.
9. Không có nhiều pending Ping chồng chất vô hạn trên cùng Session.
10. Có send timeout, backpressure handling và giới hạn message queues.
11. Không tạo một thread riêng cho mỗi WebSocket connection.
12. Scheduler/registry được hủy sạch lúc đóng kết nối và khi Context shutdown.
13. Cleanup idempotent, thread-safe trước callback trễ và reconnect trùng.
14. Không gửi reserved close code 1006 trong Close frame.
15. Client có retry exponential backoff, jitter và giới hạn tần suất.
16. Sau reconnect, client xác thực lại, resubscribe và khôi phục missed messages khi cần.
17. Authentication/session expiry được đánh giá độc lập với heartbeat.
18. Endpoint dùng WSS, kiểm tra Origin, authorization và giới hạn resource.
19. Có metrics connection active, timeout, close, RTT, reconnect và scheduler lag.
20. Alert kết hợp nhiều tín hiệu, không chỉ một lỗi 1006 hoặc một số busy connection.
21. Đã thử mất Wi-Fi, browser background, proxy idle, node restart và client chậm trên staging.
22. Đã kiểm tra từng node/backend sau deploy và có quy trình rollback.
23. Không công khai URL debug, raw payload hoặc secret trong log/metrics.
24. Đã xác nhận cấu hình tương thích đúng nhánh Tomcat/Jakarta WebSocket API.

## 21. Kết luận

WebSocket kết nối lâu dài cần **hai chính sách độc lập**: một chính sách quản lý tài nguyên khi nhàn rỗi và một cơ chế kiểm tra peer vẫn còn phản hồi khi cần. Trong Tomcat, Jakarta WebSocket Session.setMaxIdleTimeout cho phép đặt timeout tổng; hai user properties READ_IDLE_TIMEOUT_MS và WRITE_IDLE_TIMEOUT_MS bổ sung kiểm soát cho từng hướng.

Để phát hiện kết nối chết, Ping/Pong theo RFC 6455 hoặc heartbeat do ứng dụng tự định nghĩa cần có nonce/sequence, deadline và cleanup. Browser WebSocket API không phát protocol Ping trực tiếp; JavaScript cần application message ping/pong nếu muốn đo liveness ở cấp browser.

Kết nối có thể bị proxy thu hồi trước Tomcat, đặc biệt khi phía server không gửi dữ liệu đủ thường xuyên. Vì vậy cấu hình timeout phải được kiểm tra trên **toàn đường đi từ browser qua proxy/LB tới Tomcat**, không chỉ trong @OnOpen. Hệ thống production còn cần chống reconnect storm, quản lý session/authorization, giới hạn send queue và dọn sạch scheduler khi WAR redeploy.

Một thiết kế đúng không cố làm WebSocket tồn tại mãi; nó **phát hiện hỏng đủ nhanh, đóng và giải phóng đúng cách, rồi tái kết nối và khôi phục trạng thái có kiểm soát**.

## 22. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 - WsWebSocketContainer API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/tomcat/websocket/WsWebSocketContainer.html
- Apache Tomcat 10.1 - WebSocket Constants API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/tomcat/websocket/Constants.html
- Apache Tomcat 10.1 - HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Jakarta WebSocket 2.1 Specification: https://jakarta.ee/specifications/websocket/2.1/
- Jakarta WebSocket 2.1 - Session API: https://jakarta.ee/specifications/websocket/2.1/apidocs/
- Jakarta WebSocket - RemoteEndpoint API: https://jakarta.ee/specifications/websocket/2.1/apidocs/
- RFC 6455 - The WebSocket Protocol, Ping/Pong/Close control frames: https://www.rfc-editor.org/rfc/rfc6455
- Nginx - WebSocket proxying and proxy_read_timeout: https://nginx.org/en/docs/http/websocket.html
- MDN - WebSocket API: https://developer.mozilla.org/en-US/docs/Web/API/WebSocket
- MDN - CloseEvent codes: https://developer.mozilla.org/en-US/docs/Web/API/CloseEvent/code
