# Giới hạn kích thước thông điệp và bộ đệm

WebSocket cho phép trình duyệt và máy chủ trao đổi dữ liệu hai chiều trên một kết nối lâu dài. Với Apache Tomcat, sau khi HTTP request được nâng cấp thành WebSocket, một `Session` WebSocket có thể nhận nhiều thông điệp text hoặc binary mà không cần tạo HTTP request mới. Chính khả năng truyền liên tục đó tạo ra rủi ro: một client gửi thông điệp quá lớn, nhiều client gửi đồng thời hoặc một client nhận dữ liệu quá chậm có thể gây áp lực **heap, buffer, thread, CPU, đường truyền và hàng đợi gửi** trên toàn JVM.

Để vận hành ổn định, cần phân biệt rõ **WebSocket frame**, **WebSocket message**, **bộ đệm của implementation**, **giới hạn nghiệp vụ** và **backpressure**. Giới hạn `Content-Length` hoặc `maxPostSize` của HTTP Connector **không phải** cơ chế giới hạn payload WebSocket sau khi kết nối đã upgrade. Bài học này trình bày cách thiết kế quota, dùng Jakarta WebSocket API trong Tomcat, nhận dữ liệu phân mảnh mà không gom toàn bộ vào RAM, xử lý message quá lớn, giám sát và kiểm thử trên staging.

## 1. Mục tiêu học tập

Sau bài này, bạn cần có khả năng:

1. Phân biệt HTTP Upgrade, frame, message, fragmentation và buffer.
2. Hiểu vì sao một message nhỏ về mặt nghiệp vụ vẫn có thể tạo chi phí bộ nhớ lớn ở runtime.
3. Thiết lập mặc định và cấu hình theo từng `jakarta.websocket.Session`.
4. Biết phạm vi bảo vệ của `@OnMessage(maxMessageSize = ...)`, whole-message handler và partial-message handler.
5. Tự giới hạn dung lượng tích lũy khi nhận message phân mảnh/streaming.
6. Xử lý tình huống đóng kết nối bằng close code thích hợp, đặc biệt `1009`.
7. Kiểm soát hàng đợi gửi, client chậm, nén WebSocket và số kết nối đồng thời.
8. Tạo bài kiểm thử và dashboard theo dõi memory, close reasons, throughput và lỗi production.

Phạm vi là Tomcat làm servlet container cho ứng dụng Java. Cú pháp dùng namespace `jakarta.websocket.*`, phù hợp với các Tomcat dựa trên Jakarta WebSocket API. Với Tomcat 9/Java EE WebSocket API, import thường là `javax.websocket.*`; không trộn hai namespace trong cùng ứng dụng.

## 2. Một WebSocket message không đồng nghĩa một WebSocket frame

WebSocket có cấu trúc dữ liệu hai tầng:

- **Frame:** đơn vị truyền qua WebSocket protocol, chứa opcode, metadata và một phần payload. Frame đầu có thể khai báo chưa phải phần cuối.
- **Message:** đơn vị text hoặc binary mà ứng dụng xử lý. Một message có thể nằm trong **một frame hoặc nhiều frame phân mảnh**.
- **Control frame:** ping, pong và close; có giới hạn và quy tắc riêng theo protocol, không phải một message ứng dụng lớn.

```mermaid
flowchart LR
    W[WebSocket message: 180 KiB binary] --> F1[Frame 1: 64 KiB]
    W --> F2[Continuation frame 2: 64 KiB]
    W --> F3[Continuation frame 3: 52 KiB]
    F1 --> T[Tomcat WebSocket parser]
    F2 --> T
    F3 --> T
    T --> H[Ứng dụng nhận 1 logical message]
```

**Ví dụ:** ứng dụng cho phép tối đa 128 KiB mỗi message. Client có thể gửi 10 frame, mỗi frame nhỏ hơn 128 KiB, nhưng tổng payload của **một message** vượt ngưỡng. Nếu chỉ kiểm tra kích thước từng frame, hệ thống vẫn có thể nhận dữ liệu vượt hạn mức.

Ngược lại, nhiều message riêng biệt trên cùng kết nối không cần được cộng thành một “message khổng lồ”; nhưng vẫn cần **rate limit, lưu lượng và memory budget theo kết nối/thời gian**.

## 3. Whole message, partial message và streaming

Jakarta WebSocket cho phép xử lý dữ liệu theo nhiều cách:

| Cách xử lý | API minh họa | Đặc tính bộ nhớ |
|---|---|---|
| Nhận text toàn bộ | `@OnMessage void receive(String text)` | Runtime phải cung cấp nội dung text hoàn chỉnh cho callback |
| Nhận binary toàn bộ | `@OnMessage void receive(ByteBuffer data)` | Có thể cần buffer đủ lớn để chứa message |
| Nhận text từng phần | `@OnMessage void receive(String part, boolean last)` | App có thể xử lý tăng dần thay vì nối mọi phần |
| Nhận binary từng phần | `@OnMessage void receive(ByteBuffer part, boolean last)` | App có thể kiểm tra quota và tiêu thụ từng chunk |
| Nhận qua Reader/InputStream | Các handler streaming nếu runtime hỗ trợ theo API | Tránh tự vật chất hóa cả message nhưng cần đóng/tiêu thụ stream đúng vòng đời |

**Whole handler** thuận tiện cho chat hoặc command nhỏ, nhưng không phù hợp với payload không có giới hạn rõ ràng. **Partial/streaming handler** hỗ trợ dữ liệu lớn hơn theo từng phần, nhưng **không tự đảm bảo không có OOM**: nếu ứng dụng nối String, ghi vào một `ByteArrayOutputStream` tăng vô hạn hoặc giữ tất cả chunk trong list, chi phí vẫn tương đương whole message.

Một hạn mức an toàn cần được thực thi **trên tổng message sau khi nhận các phần**, đồng thời giới hạn mức phát sinh tài nguyên tạm.

## 4. Các loại giới hạn cần phân biệt

| Giới hạn | Ý nghĩa | Nơi thường thực thi |
|---|---|---|
| Kích thước payload mỗi **frame** | Byte trong một frame riêng | WebSocket protocol parser/implementation |
| Kích thước payload mỗi **message** | Tổng nội dung qua các frame của cùng message | Endpoint/container quota và app logic |
| **Text message buffer** | Lượng text runtime có thể buffer để xử lý | `Session`/`WebSocketContainer` |
| **Binary message buffer** | Lượng binary runtime có thể buffer | `Session`/`WebSocketContainer` |
| Số message/giây | Chống client gửi quá nhiều message nhỏ | App, gateway, quota logic |
| Tổng byte/giây hoặc phút | Chống lạm dụng băng thông và CPU | App/network policy |
| Số connection | Hạn mức session đồng thời | Tomcat, proxy, application, infrastructure |
| Outbound queue/in-flight bytes | Chống client chậm giữ quá nhiều dữ liệu đang chờ gửi | Application send queue, remote endpoint policy |
| Độ lớn sau **decompression** | Chống message nén nhỏ nhưng giải nén rất lớn | Runtime/app quota và extension policy |

Một biến đặt tên `maxMessageSize` trong ứng dụng có thể là **số byte**, còn một API khác giới hạn **số đơn vị ký tự** hoặc kích thước buffer. Luôn ghi rõ đơn vị, loại dữ liệu và thời điểm kiểm tra, không suy ra rằng các giới hạn là tương đương.

## 5. Vòng đời nhận message qua Tomcat

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / LB
    participant T as Tomcat WebSocket runtime
    participant A as Endpoint @OnMessage
    C->>P: wss://... handshake
    P->>T: Upgrade hoặc protocol tương ứng
    T-->>C: Thiết lập WebSocket
    C->>T: Frame / continuation frames
    Note over T: Parse, kiểm tra protocol, áp buffer/limit hỗ trợ
    T->>A: Whole message hoặc các partial chunks
    Note over A: Quota, validation, xử lý nghiệp vụ
    A-->>C: Response / close nếu cần
```

Khi dùng HTTP/1.1, bắt tay WebSocket thường qua HTTP Upgrade với phản hồi `101 Switching Protocols`. Các trường hợp WebSocket chạy qua HTTP/2 dùng cơ chế khác theo hỗ trợ của từng proxy/Connector; không giả định mọi WebSocket luôn có response 101 trên mọi hop.

Sau khi WebSocket được thiết lập, các khung dữ liệu được xử lý bởi **WebSocket parser**, không phải logic HTTP body của Servlet POST. Do đó, giảm `maxPostSize` từ 2 MiB xuống 1 MiB **không có nghĩa WebSocket message bị giới hạn ở 1 MiB**.

## 6. Đặt hạn mức theo nghiệp vụ trước khi cấu hình

Hãy xác định loại message mà ứng dụng thực sự cần:

| Loại message ví dụ | Hạn mức gợi ý cho lab | Lý do |
|---|---:|---|
| Heartbeat/command | 1–4 KiB | Payload thường là status hoặc một ít metadata |
| Chat text thông thường | 16–64 KiB | Giới hạn tránh chat message khổng lồ |
| Event JSON | 32–128 KiB | Cần cân bằng số event và kích thước schema |
| Binary telemetry | 64–256 KiB | Có thể cần stream theo các batch nhỏ |
| Tệp lớn, ảnh, video | Không gửi một message lớn tùy ý | Nên cân nhắc HTTP upload/object storage theo chunk |

Đây chỉ là **giá trị thiết kế minh họa**, không phải mặc định hay lời khuyên cố định của Tomcat. Hạn mức đúng phụ thuộc mobile clients, phiên bản schema, số kết nối, memory headroom, phân phối kích thước thực tế và SLA.

Cần viết rõ: “một event JSON tối đa 65.536 **byte UTF-8 sau giải nén**”, thay vì câu mơ hồ “text buffer bằng 64 KB”.

## 7. Đặt mặc định bằng `ServerContainer`

Với Jakarta WebSocket server, Tomcat cung cấp `ServerContainer` cho web application trong Servlet context. Có thể cấu hình default buffer sizes trong giai đoạn khởi tạo theo API hỗ trợ:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import jakarta.websocket.server.ServerContainer;

@WebListener
public final class WebSocketDefaults implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        Object candidate = event.getServletContext().getAttribute(
                "jakarta.websocket.server.ServerContainer");

        if (!(candidate instanceof ServerContainer container)) {
            throw new IllegalStateException("No Jakarta WebSocket ServerContainer");
        }

        container.setDefaultMaxTextMessageBufferSize(64 * 1024);
        container.setDefaultMaxBinaryMessageBufferSize(256 * 1024);
        container.setDefaultMaxSessionIdleTimeout(120_000L);
    }
}
```

Trong ví dụ, đơn vị buffer là **số nguyên do API sử dụng**, thường diễn đạt theo kích thước byte cho binary và độ dài text buffering theo cơ chế implementation. Timeout `120_000L` là **mili giây**. Kiểm tra Java language level: pattern matching trong `instanceof` yêu cầu JDK phù hợp; trên JDK cũ dùng cast truyền thống.

Lưu ý quan trọng:

- Các giá trị được chọn để minh họa; đừng đặt ngưỡng production mà không đo traffic.
- `ServerContainer` được lấy từ ServletContext sau khi container thiết lập WebSocket integration; phải cấu hình ở thời điểm hợp lệ của quá trình khởi tạo ứng dụng.
- Nếu ứng dụng/framework đã thiết lập default hoặc per-session limit, cần xác định **thứ tự hiệu lực**.
- API buffer **không phải bộ giới hạn duy nhất** cho mọi kiểu streaming, số lượng message hay outbound queue.
- Nếu dùng Tomcat 9, namespace attribute/API tương ứng thường là `javax.websocket.server.ServerContainer`.

## 8. Cấu hình per-session trong `@OnOpen`

Khi cần chính sách khác nhau giữa endpoint hoặc loại phiên, có thể đặt limit trên từng `Session`:

```java
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/events")
public class EventsEndpoint {
    @OnOpen
    public void onOpen(Session session) {
        session.setMaxTextMessageBufferSize(32 * 1024);
        session.setMaxBinaryMessageBufferSize(128 * 1024);
        session.setMaxIdleTimeout(60_000L);
        session.getAsyncRemote().setSendTimeout(10_000L);
    }
}
```

Phân biệt các dòng:

- `setMaxTextMessageBufferSize`: giới hạn kích thước **buffer text** của runtime cho session.
- `setMaxBinaryMessageBufferSize`: giới hạn **buffer binary**.
- `setMaxIdleTimeout`: thời gian session không hoạt động trước khi bị timeout theo container; không phải message-size limit.
- `setSendTimeout` trên AsyncRemote: giới hạn thời gian gửi bất đồng bộ nếu runtime hỗ trợ, không phải số byte trong hàng đợi.

Với một số endpoint, whole-message handler có thể bị từ chối khi nội dung vượt khả năng buffer; với partial/streaming handler, cần xây hạn mức **tổng message** rõ ràng. Không coi cấu hình buffer là một “firewall” đảm bảo chặn mọi loại payload bất thường.

## 9. Giới hạn qua annotation `@OnMessage(maxMessageSize)`

Jakarta WebSocket có thuộc tính `maxMessageSize` cho handler được annotate. Ví dụ endpoint nhận JSON command nhỏ:

```java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/commands")
public class CommandsEndpoint {
    private static final long MAX_MESSAGE_SIZE = 64L * 1024L;

    @OnMessage(maxMessageSize = MAX_MESSAGE_SIZE)
    public void onCommand(String json) {
        // Parse và validate JSON sau khi runtime chấp nhận message.
        // Không log toàn bộ payload và không làm việc nặng trên I/O thread.
    }
}
```

Điểm cần hiểu:

1. `maxMessageSize` là metadata của **handler**; container xử lý theo hợp đồng API và kiểu handler đang dùng.
2. Hành vi từ chối và close thực tế có thể phụ thuộc provider/Tomcat version, đặc biệt với các kiểu partial/stream handler.
3. Giới hạn buffer mặc định và `maxMessageSize` có thể là hai cơ chế khác nhau. Test toàn bộ đường thực tế.
4. Không dùng riêng annotation để giới hạn **rate**, số connection, tổng dữ liệu/ngày, độ sâu JSON hoặc chi phí xử lý.
5. Trường hợp gửi thông điệp lớn liên tục vẫn có thể làm cạn CPU/bandwidth dù mỗi message nhỏ hơn ngưỡng.

Với workload quan trọng, hãy định nghĩa **quota ở lớp nghiệp vụ**, dùng annotation/buffer như lớp kiểm soát bổ sung và thực hiện negative tests.

## 10. Text: byte UTF-8 khác `String.length()`

WebSocket text truyền dữ liệu theo UTF-8, trong khi Java `String.length()` trả về số **UTF-16 code units**. Chúng không đồng nhất với số byte trên wire hoặc số ký tự người dùng nhìn thấy.

Ví dụ:

```java
import java.nio.charset.StandardCharsets;

String value = "Xin chào 🌏";

int utf16Units = value.length();
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

System.out.println("UTF-16 units=" + utf16Units);
System.out.println("UTF-8 bytes=" + utf8Bytes);
```

Vì vậy:

- Nếu chính sách là **64 KiB byte UTF-8**, đừng chỉ kiểm tra `text.length() <= 65_536`.
- Nếu chính sách là **số ký tự hoặc độ dài giao diện**, hãy dùng tiêu chí riêng; số code points cũng khác số grapheme clusters mà người dùng thấy.
- Khi đã nhận cả `String` trong whole-message handler, ứng dụng **đã trả một chi phí cấp phát**. Chỉ kiểm tra sau đó không bảo vệ được mọi cấp phát trước callback.
- Nếu dùng partial text chunks và đo byte bằng cách mã hóa lại từng phần, phải xác định chính sách đối với ký tự Unicode có thể được giao qua các ranh giới chunk; không coi `String.length()` là byte size.

Ví dụ ở tầng ứng dụng cho một message nhỏ:

```java
private static final int MAX_UTF8_BYTES = 64 * 1024;

private boolean withinLimit(String text) {
    return text.getBytes(StandardCharsets.UTF_8).length <= MAX_UTF8_BYTES;
}
```

Đoạn này tiện để **kiểm tra thêm sau khi đã có String**, nhưng tạo thêm một byte array để đếm. Với traffic lớn, cân nhắc bộ đếm UTF-8 có giới hạn hoặc xử lý streaming phù hợp để giảm cấp phát và luôn giữ container buffer limit hợp lý.

## 11. Binary: giới hạn tổng số byte của từng message

Với binary message, `ByteBuffer.remaining()` cho biết số byte còn đọc được trong chunk hiện tại. Nếu dùng partial handler, cần cộng dồn byte từ **các phần thuộc cùng logical message**, sau đó reset ở phần cuối.

Ví dụ endpoint xử lý chunk mà không gom toàn bộ message vào RAM:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnMessage;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import java.io.IOException;
import java.nio.ByteBuffer;

@ServerEndpoint("/binary-stream")
public class BinaryStreamEndpoint {
    private static final long MAX_BYTES_PER_MESSAGE = 1024L * 1024L;
    private long receivedInCurrentMessage;

    @OnMessage
    public void onChunk(ByteBuffer chunk, boolean last, Session session)
            throws IOException {
        int chunkBytes = chunk.remaining();

        // Phép so sánh dạng trừ tránh overflow khi cộng trước.
        if (chunkBytes > MAX_BYTES_PER_MESSAGE - receivedInCurrentMessage) {
            receivedInCurrentMessage = 0L;
            session.close(new CloseReason(
                    CloseReason.CloseCodes.TOO_BIG,
                    "Binary message exceeds permitted size"));
            return;
        }

        receivedInCurrentMessage += chunkBytes;

        // Xử lý có giới hạn: stream tới storage được kiểm soát
        // hoặc parse chunk. Không lưu mọi chunk trong một list.
        processChunk(chunk);

        if (last) {
            receivedInCurrentMessage = 0L;
        }
    }

    private void processChunk(ByteBuffer chunk) {
        // Chỉ minh họa vị trí xử lý; implement với quota I/O thực tế.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        receivedInCurrentMessage = 0L;
        // Cleanup temporary files / resources nếu có.
    }
}
```

Đoạn mã minh họa giả định một endpoint instance được gắn với một kết nối theo cách triển khai tiêu chuẩn và các callback message không thao tác đồng thời lên state này. Nếu dùng `Configurator` tái sử dụng endpoint instance, executor riêng hoặc cơ chế concurrency không chuẩn, phải đồng bộ trạng thái **theo session**, không dùng một field global.

**Không biến `processChunk` thành nơi ghi dữ liệu không giới hạn.** Nếu ghi file tạm cần quota disk, quota theo user, quyền truy cập, checksum, cleanup khi disconnect, transaction/commit cuối message và logic xử lý phần bị bỏ dở. Kích thước message nhỏ hơn giới hạn WebSocket vẫn có thể không hợp lệ về mặt nghiệp vụ.

## 12. Đừng đánh đồng fragment với application chunk

Fragmentation là chức năng ở **protocol** WebSocket. Khi container gọi `@OnMessage(ByteBuffer part, boolean last)`, chunk được chuyển tới app dựa trên cách implementation phân phối message; không bắt buộc chunk callback khớp chính xác từng frame TCP hoặc WebSocket frame mà client gửi.

Do đó:

- Không dựa vào “mỗi phần đúng 16 KiB” để tính limit.
- Không tính `last=true` là message riêng; nó đánh dấu hoàn tất **message đang nhận**.
- Không reset bộ đếm khi thấy một chunk mới; reset sau khi message hoàn tất hoặc bị hủy/đóng.
- Với nhiều message liên tiếp, counter/temporary state phải được khởi tạo lại rõ ràng.
- Với message text, parser phải kiểm tra UTF-8 hợp lệ; app không nên tự coi mọi chuỗi byte là text mà chưa giải mã chuẩn.

Nếu ứng dụng cần chunking ở mức business (ví dụ upload một tệp lớn qua **nhiều WebSocket messages**), cần **application protocol** có upload ID, sequence number, tổng quota, checksum, timeout và cơ chế khôi phục. Không dựa vào WebSocket fragmentation để xây cơ chế resume giữa các connection.

## 13. Message quá lớn: close code 1009

WebSocket Close frame có **status code** thể hiện lý do đóng. `1009` (“Message Too Big”) thường phù hợp khi endpoint nhận message vượt khả năng/quota.

Ví dụ đóng session có kiểm soát:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;

public void rejectTooLarge(Session session) throws IOException {
    if (session.isOpen()) {
        session.close(new CloseReason(
                CloseReason.CloseCodes.TOO_BIG,
                "Message size limit exceeded"));
    }
}
```

Lưu ý:

- `1009` biểu đạt thông điệp vượt giới hạn; không bảo đảm client luôn nhận close frame nếu socket đã bị lỗi hay cắt ngay ở proxy/runtime.
- `1008` thường liên quan policy violation rộng hơn; chọn code phản ánh nguyên nhân thực tế.
- `1006` là mã dành để **báo cáo đóng bất thường tại client/runtime**, không được gửi như Close frame trên wire.
- Không nhét dữ liệu nhạy cảm, nội dung payload hoặc stack trace vào close reason; Close frame có giới hạn kích thước.
- Tomcat có thể tự chấm dứt connection trước khi callback ứng dụng được gọi nếu bộ đệm/protocol limit bị vượt; phải giám sát `@OnError` và log của runtime.

Ứng dụng nên thống nhất mã lỗi **trong application protocol** nếu client cần hiển thị thông báo chi tiết trước khi đóng, nhưng không gửi lượng dữ liệu khổng lồ hoặc phản hồi dài vào một connection đang quá tải.

## 14. `@OnError`, `@OnClose` và cleanup

Khi một connection lỗi hoặc bị đóng, cần giải phóng state thuộc session:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.Session;

@OnClose
public void onClose(Session session, CloseReason reason) {
    // Xóa mapping user → session, hủy task, dọn buffer/file tạm.
    // Metric close code; không log session token hoặc payload.
}

@OnError
public void onError(Session session, Throwable error) {
    // Ghi exception category và correlation ID đủ để điều tra.
    // Không in toàn bộ nội dung message.
}
```

Các callback minh họa nằm trong endpoint class đang sử dụng, không phải một file Java độc lập. Tùy lỗi parser, network, memory pressure và thời điểm đóng, thứ tự/số lần callback có thể khác nhau. Cleanup quan trọng phải **idempotent** để chạy lại không gây lỗi.

Một kết nối bị ngắt khi đang nhận partial message có thể để lại file upload tạm, transaction hoặc buffer chưa được flush. Nên có cơ chế dọn theo TTL/quota bên ngoài callback để tránh rác khi process crash hoặc callback không chạy vì lỗi nghiêm trọng.

## 15. Input buffer khác outbound queue

Giới hạn nhận message giải quyết **chiều client → server**. Nhưng một vấn đề khác là **server → client**: Tomcat hoặc ứng dụng tạo thông điệp nhanh hơn client đọc chúng. Các lời gọi gửi bất đồng bộ có thể làm tăng lượng dữ liệu đang chờ hoặc tạo áp lực tài nguyên.

```mermaid
flowchart LR
    P[Producer: 500 events/s] --> Q[Application send queue]
    Q --> R[WebSocket AsyncRemote]
    R --> C[Slow browser: 20 events/s]
    Q --> M[Memory growth if unbounded]
```

Đây là hiện tượng **backpressure**: tốc độ sản xuất vượt quá tốc độ tiêu thụ.

Một giới hạn `setMaxTextMessageBufferSize` **không nhất thiết giới hạn hàng đợi gửi** của ứng dụng hoặc của các call `AsyncRemote.sendText`. Tương tự, `setSendTimeout` giúp chấm dứt gửi chậm/hỏng theo chính sách implementation nhưng không phải quota memory queue.

Các hệ thống broadcast hoặc push notification phải có chiến lược loại bỏ client chậm, gộp/dropped events có kiểm soát, giới hạn in-flight bytes và đặt timeout.

## 16. Chính sách chống client chậm

Có bốn chiến lược thường dùng:

| Chính sách | Phù hợp với | Đánh đổi |
|---|---|---|
| Giới hạn **một send đang chờ** mỗi session | Telemetry đơn giản, không được phép chồng send | Bỏ qua/gộp event mới khi bận |
| Queue bounded theo số message và byte | Thông điệp cần phát theo thứ tự | Cần xử lý khi đầy và kiểm soát kích thước từng item |
| Gộp trạng thái mới nhất (coalescing) | Giá hiện tại, progress, dashboard | Mất một số trạng thái trung gian |
| Đóng client chậm theo policy | Realtime nhiều client, tránh một client kéo cả server | Client phải reconnect và phục hồi state |

Ví dụ giới hạn **một lần gửi bất đồng bộ đang hoạt động** với dữ liệu có thể bỏ qua (không dùng cho giao dịch cần delivery guarantee):

```java
import jakarta.websocket.Session;
import java.util.concurrent.atomic.AtomicBoolean;

public final class LossyTelemetrySender {
    private final AtomicBoolean inFlight = new AtomicBoolean();

    public boolean trySend(Session session, String event) {
        if (!session.isOpen()) {
            return false;
        }
        if (!inFlight.compareAndSet(false, true)) {
            return false; // Event này bị bỏ theo chính sách lossy.
        }

        try {
            session.getAsyncRemote().sendText(event, result -> {
                inFlight.set(false);
                if (!result.isOK()) {
                    // Ghi metric lỗi; cleanup/close theo lifecycle phù hợp.
                }
            });
            return true;
        } catch (RuntimeException failure) {
            inFlight.set(false);
            throw failure;
        }
    }
}
```

**Một instance `LossyTelemetrySender` cần thuộc một WebSocket session** nếu dùng kiểu này. Nếu được chia sẻ toàn cục, client A có thể vô tình chặn client B. Trong trường hợp cần đảm bảo không mất message, dùng hàng đợi có quota và persistent broker/ack/retry phù hợp thay vì bỏ event.

## 17. Ước lượng memory budget theo số kết nối

Đặt buffer rất lớn cho mọi session có thể tạo áp lực heap nếu hàng nghìn kết nối cùng tồn tại. Một mô hình ước lượng thô:

```text
Potential memory ≈
    active_connections × per_connection_buffer_budget
  + total_outbound_queued_bytes
  + application_session_state
  + runtime/protocol/TLS overhead
```

Ví dụ minh họa:

- 10.000 kết nối WebSocket đang mở.
- Mỗi kết nối được **giả định** giữ trung bình 128 KiB các buffer/working state.
- Chỉ phần đó tương đương khoảng 1,22 GiB, **chưa tính** object Java, heap của business app, outbound queue, TLS/IO và GC overhead.

**Đây không phải cam kết Tomcat cấp sẵn toàn bộ buffer tối đa cho từng connection.** Runtime có thể cấp phát theo nhu cầu, tái sử dụng, giải phóng hoặc giữ nhiều vùng nhớ khác nhau. Dùng profiler/heap dump/JFR, chỉ số active session và test tải thực tế để hiệu chỉnh ngân sách.

Mục tiêu là chọn cặp tham số **kích thước buffer × số connection** đủ nhỏ để hệ thống có headroom ngay cả khi nhiều client gửi song song.

## 18. Compression và rủi ro “nhỏ trên wire, lớn sau giải nén”

WebSocket có thể dùng extension như `permessage-deflate` để nén dữ liệu. Payload nhỏ trên wire có thể giải nén thành dữ liệu lớn hơn đáng kể, làm tăng CPU và bộ nhớ.

Ví dụ về điều cần phân biệt:

| Kích thước | Ý nghĩa |
|---|---|
| 5 KiB compressed bytes | Dung lượng mạng của payload sau nén |
| 500 KiB uncompressed content | Dữ liệu cần giải mã/xử lý sau giải nén |
| 1 MiB parsed JSON objects | Chi phí memory object graph có thể vượt kích thước text |

Một limit đặt tại proxy chỉ theo số byte đã nén có thể **không tương đương** hạn mức message sau giải nén ở ứng dụng. Tùy phiên bản Tomcat/extension, việc giải nén và buffer có thể diễn ra trước `@OnMessage`.

Các biện pháp phòng vệ:

1. Chỉ bật compression nếu có lợi ích đo được cho workload.
2. Giới hạn payload **sau giải nén** theo khả năng WebSocket implementation và app logic.
3. Dùng quota CPU/thời gian xử lý, số concurrent messages và heap headroom.
4. Kiểm thử payload có khả năng nén cao trên staging, không dùng traffic phá hoại.
5. Với schema JSON sâu, cần giới hạn độ sâu/cấu trúc khi parse, không chỉ tổng byte.
6. Đánh giá khả năng rò dữ liệu do nén trong các thông điệp trộn secret và dữ liệu attacker kiểm soát theo threat model.

Nếu extension không cần thiết, tắt negotiation bằng cách cấu hình endpoint/server phù hợp, sau khi kiểm thử tương thích client và phiên bản Tomcat.

## 19. CPU và độ sâu JSON cũng là một loại “kích thước”

Một JSON message 40 KiB có thể chứa cấu trúc lồng quá sâu, mảng lớn hoặc dữ liệu gây chi phí parse/validation cao. Ngược lại, một binary message nhỏ có thể yêu cầu giải nén/giải mã phức tạp ở tầng nghiệp vụ.

Quy tắc thiết kế:

- Giới hạn **số byte** và **độ sâu/độ phức tạp** của dữ liệu sau parse.
- Chỉ cho phép message type/schema đã định nghĩa; từ chối payload không hợp lệ sớm.
- Áp authentication/authorization cho hành động được yêu cầu, không chỉ bảo vệ handshake.
- Đặt quota theo user/tenant, connection và thời gian.
- Tránh thao tác blocking lâu trực tiếp trong thread xử lý I/O.
- Không cấp phát array theo chiều dài hoặc count do client tự khai báo khi chưa kiểm tra.
- Đối với lệnh phát dữ liệu lớn, trả job ID qua WebSocket và thực hiện upload/download theo HTTP/object storage có quota.

Một giới hạn WebSocket 1 MiB không đảm bảo một JSON 1 MiB luôn rẻ để xử lý.

## 20. Các tham số HTTP Connector không thay thế hạn mức WebSocket

Trong Tomcat có những thuộc tính HTTP quen thuộc, nhưng phạm vi của chúng khác nhau:

| Cấu hình | Phạm vi đúng | Không nên hiểu thành |
|---|---|---|
| `maxHttpRequestHeaderSize` | Kích thước header HTTP, bao gồm request handshake | Max WebSocket message |
| `maxPostSize` | Giới hạn có ngữ nghĩa đặc thù khi Tomcat parse form parameters | Giới hạn mọi message WebSocket |
| `maxSwallowSize` | Cách Tomcat xử lý một số trường hợp HTTP body còn lại | Giới hạn frame sau Upgrade |
| `connectionTimeout` | Một số trạng thái chờ của HTTP Connector | Quy tắc timeout cho từng WebSocket message |
| `maxConnections` | Khả năng nhận connection theo Connector | Quota message byte/session |
| `maxThreads` | Số thread xử lý theo Executor/Connector cấu hình | Backpressure và buffer per WebSocket session |

WebSocket sử dụng cùng các tài nguyên hệ thống với Connector/Tomcat, nhưng **sau khi protocol được upgrade** thì message framing không còn là HTTP POST body. Dùng đúng WebSocket API và chính sách app để hạn chế payload.

Tomcat có thể có các thuộc tính cấu hình riêng của implementation cho buffer/timeout và WebSocket extension; các property name/mặc định có thể thay đổi theo nhánh. Không copy một property từ tài liệu Tomcat khác phiên bản mà không xác minh bằng API, log và bài test thực tế.

## 21. Reverse proxy và load balancer: giới hạn ở hop nào?

Một topology production thường là:

```mermaid
flowchart LR
    B[Browser wss://] --> E[CDN / Nginx TLS termination]
    E -->|HTTP Upgrade / upstream WS| T[Tomcat WebSocket]
    T --> A[Endpoint /ws]
```

Những điểm cần làm rõ:

- Proxy có thể giới hạn **kích thước HTTP Upgrade request** và header.
- Sau khi tunnel WebSocket được tạo qua HTTP/1.1, `client_max_body_size` của Nginx **không phải** quota đáng tin cậy cho từng WebSocket message.
- Proxy có thể đặt timeout idle/read/write của đường tunnel và giới hạn tổng connection.
- Có dịch vụ gateway/WAF hỗ trợ các WebSocket message/frame quota riêng; phải xác minh semantics thực và sự tương thích với backend.
- Nếu backend dùng thêm TLS, cần bảo vệ kết nối proxy–Tomcat theo topology.
- Khi scale nhiều Tomcat node, cần thiết kế routing/sticky hoặc pub/sub cho trạng thái connection và broadcast.

Ví dụ Nginx hỗ trợ HTTP/1.1 Upgrade, với `map` được khai báo trong context `http`:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_ws {
    server 127.0.0.1:8080;
}

server {
    listen 443 ssl;
    server_name ws.example.com;
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privatekey.pem;

    location /ws/ {
        proxy_pass http://tomcat_ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host ws.example.com;
        proxy_read_timeout 75s;
    }
}
```

Đây là minh họa một proxy và backend trên cùng host. Không sử dụng loopback khi proxy và Tomcat ở khác máy. Ngoài ra cần trusted `X-Forwarded-*`, chính sách Origin, authentication, TLS, timeout, connection limit và cấu hình streaming theo ứng dụng. `proxy_read_timeout` **không giới hạn kích thước message**; nó liên quan thời gian chờ dữ liệu từ upstream trên kết nối.

## 22. Idle timeout, ping/pong và connection lâu sống

WebSocket có kết nối lâu dài, vì vậy timeout là một phần của resource budget:

- `Session.setMaxIdleTimeout(long)`: thời gian inactivity theo container; giá trị theo **mili giây**.
- Ping/Pong: các control frame để kiểm tra tính sống và giữ kết nối theo thiết kế.
- Proxy idle timeout: có thể đóng tunnel nếu không nhận dữ liệu trong khoảng nhất định.
- Client reconnect: có thể tạo bão kết nối nếu nhiều client đồng thời reconnect mà không có backoff.

Ví dụ ứng dụng dùng heartbeat mỗi 30 giây, idle timeout ứng dụng/proxy phù hợp có thể cần lớn hơn chu kỳ heartbeat và độ trễ mạng. Không suy ra một công thức cố định cho mọi topology.

Timeout nhỏ quá gây disconnect ngẫu nhiên; timeout quá lớn giữ connection/queue không hoạt động và tăng tiêu thụ bộ nhớ. Test với mobile network, sleep/wake browser, failover và load balancer thực tế.

## 23. Chặn lạm dụng số lượng message nhỏ

Giới hạn 64 KiB/message sẽ không bảo vệ được server nếu một client gửi **10.000 message 1 KiB mỗi giây**. Vì vậy cần thêm:

1. Message rate per connection (ví dụ token bucket).
2. Tổng byte inbound theo một cửa sổ thời gian.
3. Quota user/tenant across connections.
4. Giới hạn connection/user/IP theo threat model, tránh khóa nhầm nhiều user sau NAT.
5. Timeout parse và số tác vụ xử lý đồng thời.
6. Bounded work queue, thread pool và database connection pool.
7. Cơ chế phản hồi theo application protocol và close connection khi vi phạm nghiêm trọng.

Không đồng nhất connection count với người dùng duy nhất: một user có thể mở nhiều tab và nhiều WebSocket; một IP NAT có thể chứa rất nhiều user thật.

Nếu yêu cầu phân phối sự kiện đáng tin cậy, dùng message broker/ack/durable queue thay vì chỉ tăng outbound buffer khi client không kịp đọc.

## 24. Quan sát trong production

Các metric hữu ích theo endpoint, version và node:

| Metric | Mục tiêu |
|---|---|
| Active WebSocket connections | Kiểm soát connection quota và xu hướng tải |
| Incoming messages/sec, bytes/sec | Nhận diện traffic tăng đột biến |
| Message size p50/p95/p99 và histogram | Chọn ngưỡng dựa trên dữ liệu |
| Rejected/closed-too-big count, close code `1009` | Phát hiện payload vượt quota |
| Invalid payload / schema failure count | Tách lỗi protocol với lỗi nghiệp vụ |
| Outbound queued messages/bytes | Cảnh báo client chậm và nguy cơ OOM |
| Async send latency và timeout | Đánh giá backpressure |
| WebSocket error count theo nguyên nhân | Phát hiện parser/IO/implementation error |
| Heap, Metaspace, direct memory và GC | Quan sát áp lực JVM |
| Active connections theo node | Phân bổ LB và phát hiện node không đều |

Không dùng WebSocket session ID hoặc user ID làm metric label có cardinality không giới hạn. Không log nguyên payload, session cookie, bearer token, thông tin cá nhân hoặc khóa truy cập.

Một WebSocket `1009` được ghi ở runtime có thể chưa từng đi vào `@OnMessage`; kết hợp log container, application event và log reverse proxy theo correlation ID để điều tra đúng tầng.

## 25. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Client bị đóng khi gửi message lớn | Vượt buffer, annotation limit hoặc quota app | Close code `1009`, Tomcat log, kích thước sau decode |
| Mỗi frame nhỏ nhưng message vẫn lỗi | Tổng message sau fragmentation vượt giới hạn | Tổng byte của một logical message |
| Gửi text có emoji thường bị reject bất ngờ | Nhầm UTF-16 units với UTF-8 byte hoặc parser limit khác | Đơn vị chính sách và cấu trúc Unicode |
| Heap tăng khi upload qua WebSocket | Whole handler hoặc app gom tất cả chunks | Heap histogram, allocation, partial handler |
| Heap tăng dù message inbound nhỏ | Outbound queue không giới hạn, client chậm | Queue bytes, send latency, websocket connection |
| Chỉ fail khi bật compression | Kích thước sau giải nén hoặc CPU pressure | Negotiated extensions và inflate ratio |
| Proxy trả 413 trước khi WebSocket mở | HTTP handshake/request ở proxy bị chặn | HTTP request, header/body, chưa phải WS data |
| Proxy đóng sau 60 giây | Idle/read timeout khác heartbeat | Proxy timeout, Ping/Pong, network path |
| Người dùng A làm node quá tải | Quota theo connection nhưng không theo user/tenant | Number of tabs, per-principal traffic |
| `@OnMessage` không được gọi | Parser hoặc buffer đã từ chối trước callback | `@OnError`, close reason và Tomcat log |
| Binary stream giữ file tạm sau disconnect | Cleanup chưa thực hiện, process crash | TTL cleanup, temp quota và ownership |
| Lỗi khi nâng version Tomcat | Default/protocol property/implementation thay đổi | Release notes và regression suite |

Không chẩn đoán chỉ từ thông báo “WebSocket disconnected”. Phải xác định message đang gửi, close code, HTTP Upgrade status, node nhận, proxy timeout và áp lực tài nguyên theo thời điểm.

## 26. Bài thực hành 1: kiểm tra message-size threshold

Dựng một ứng dụng staging riêng, ví dụ `wss://staging.example.internal/ws/commands`, với `@OnMessage(maxMessageSize = 64L * 1024L)` và text buffer được cấu hình thích hợp.

Các bước:

1. Tạo kết nối WebSocket hợp lệ và xác minh handshake thành công.
2. Gửi payload text rất nhỏ (1 KiB), xác nhận endpoint xử lý.
3. Tăng dần tới gần ngưỡng đã xác định; ghi lại loại dữ liệu, byte UTF-8 và response.
4. Gửi payload vừa vượt ngưỡng **trên staging có giới hạn tài nguyên**, kiểm tra close code/lỗi được runtime báo.
5. Lặp lại với ký tự Unicode đa byte để xác minh đơn vị đo byte/ký tự.
6. Gửi cùng tổng message bằng nhiều fragment với client/test harness hỗ trợ fragmentation; xác nhận tổng hạn mức được áp.
7. Kiểm tra ứng dụng và Tomcat log, số active connections và heap.
8. Đảm bảo không có raw payload/session token được log.
9. Tinh chỉnh ngưỡng và chạy lại test cho mỗi thay đổi Tomcat/WebSocket implementation.

Ví dụ browser JavaScript chỉ dùng với endpoint thử nghiệm:

```javascript
const socket = new WebSocket("wss://staging.example.internal/ws/commands");

socket.addEventListener("open", () => {
  socket.send("x".repeat(1024)); // Payload lab nhỏ, có kiểm soát.
});

socket.addEventListener("close", event => {
  console.log("close code", event.code);
  console.log("clean closure", event.wasClean);
});
```

Browser API không cho bạn trực tiếp quyết định fragmentation của WebSocket frame. Để test phân mảnh, cần công cụ client/harness cho phép kiểm soát frame ở môi trường lab đã được cho phép. Không chạy stress test hay malformed traffic trên production.

## 27. Bài thực hành 2: kiểm tra client chậm và outbound backpressure

Mục tiêu: chứng minh inbound buffer limit **không ngăn** memory tăng khi gửi nhiều data ra client chậm.

1. Tạo một endpoint staging phát telemetry với tốc độ nhỏ và có thể tăng dần có kiểm soát.
2. Đo send latency, số in-flight messages, queue bytes và heap khi client đọc bình thường.
3. Mô phỏng client chậm trong mạng lab; **không** gửi vào hệ thống thật.
4. Quan sát độ dài outbound queue nếu code đang enqueue mọi event.
5. Thêm policy queue bounded hoặc chỉ một in-flight send cho dữ liệu được phép bỏ.
6. Nếu đầy, áp dụng drop/coalesce/close có chủ đích theo nghiệp vụ.
7. Đo lại memory, GC và latency; xác nhận không còn tăng liên tục.
8. Với dữ liệu phải giao đảm bảo, thay queue vô hạn bằng durable broker/ack/reconnect protocol phù hợp.

Bài test phải có giới hạn đồng thời, thời gian chạy và dung lượng traffic. Nếu thấy node đạt ngưỡng cảnh báo, dừng thử nghiệm và kiểm tra cleanup các connection.

## 28. Quy trình triển khai giới hạn trong production

Một quy trình thay đổi hạn mức nên có:

1. **Khảo sát traffic:** đo phân phối kích thước text/binary message, số connection và outbound queue.
2. **Phân loại endpoint:** chat, notifications, telemetry, upload không nhất thiết dùng cùng quota.
3. **Chọn số liệu:** byte sau decode, độ dài text, message count/rate, in-flight bytes và heap budget.
4. **Thiết lập policy:** limit per message, rate per connection, user quota, timeout, close code/error contract.
5. **Cấu hình Tomcat/API:** default buffer và per-session/handler limit ở thời điểm đúng.
6. **Bổ sung kiểm tra app:** quota cho partial/streaming, schema validation và tổng byte công việc.
7. **Kiểm thử staging:** thông điệp sát ngưỡng, Unicode, binary fragmentation, compression, slow consumer.
8. **Kiểm thử proxy:** WSS Upgrade, idle timeout và connection routing qua load balancer.
9. **Rollout từng node:** quan sát close 1009, lỗi client, heap, send latency và tỷ lệ reconnect.
10. **Rollback và truyền thông:** nếu có client hợp lệ bị chặn, điều chỉnh policy qua release an toàn; tránh mở giới hạn vô hạn để chữa tạm.

Nếu có breaking change (ví dụ client cũ từng gửi JSON 5 MiB), cần nâng client protocol hoặc cung cấp upload endpoint có quota rõ thay vì cho phép payload lớn vô thời hạn.

## 29. Checklist production

- [ ] Mọi endpoint có định nghĩa rõ kích thước message tối đa, đơn vị đo và hành vi reject.
- [ ] Đã phân biệt frame/fragment với logical message; không chỉ giới hạn mỗi chunk.
- [ ] Text UTF-8 bytes và Java `String.length()` không bị coi là cùng đơn vị.
- [ ] `ServerContainer` default buffers phù hợp với loại workload và Tomcat version.
- [ ] Session hoặc `@OnMessage(maxMessageSize)` được cấu hình nơi hỗ trợ.
- [ ] Partial/stream handlers **cộng tổng** byte của message và cleanup khi bất thường.
- [ ] Không giữ String/ByteBuffer/array/file tạm tăng vô hạn khi xử lý message.
- [ ] Message quá lớn được xử lý với close reason phù hợp, thường `1009`.
- [ ] Có giới hạn inbound rate/byte theo connection và user/tenant, không chỉ size/message.
- [ ] Có outbound bounded queue, timeout và chính sách client chậm/backpressure.
- [ ] Compression/`permessage-deflate` được đánh giá về inflate ratio, CPU và heap.
- [ ] JSON/parser có quota về nesting, complexity và số object.
- [ ] Proxy/WebSocket tunnel không bị hiểu nhầm `client_max_body_size` là message limit.
- [ ] Đã kiểm thử WebSocket Upgrade, `wss://`, heartbeat và proxy idle timeout.
- [ ] Có monitoring connection count, message-size histogram, `1009`, send errors và queue bytes.
- [ ] Có test staging cho boundary, Unicode, fragmentation, compression và slow consumers.
- [ ] Log không chứa raw payload, cookie, access token hoặc secret.
- [ ] Có runbook rollback và xác minh sau mỗi lần nâng cấp Tomcat/Java/runtime.

## 30. Câu hỏi tự kiểm tra

1. WebSocket frame và message khác nhau như thế nào? Vì sao một message có thể vượt limit dù mỗi frame nhỏ?
2. Whole-message handler tạo áp lực bộ nhớ khác partial-message handler ra sao?
3. `Session.setMaxTextMessageBufferSize` có tự bảo vệ mọi giới hạn inbound/outbound không?
4. `ServerContainer.setDefaultMaxBinaryMessageBufferSize` nên được gọi ở giai đoạn nào?
5. `@OnMessage(maxMessageSize)` giải quyết trường hợp nào, và tại sao vẫn cần quota nghiệp vụ?
6. `String.length()` có phải số byte UTF-8 của text message không?
7. Với partial binary message, nên cộng byte và reset bộ đếm khi nào?
8. Close code `1009` có nghĩa gì? Vì sao không gửi `1006` trên wire?
9. Vì sao một client chậm có thể gây OOM dù không gửi message inbound quá lớn?
10. `AsyncRemote.setSendTimeout` khác outbound queue-size limit như thế nào?
11. Tại sao payload nén nhỏ không đồng nghĩa chi phí memory nhỏ sau giải nén?
12. Vì sao `maxPostSize` và `client_max_body_size` không giới hạn WebSocket message sau Upgrade?
13. Cần đo những metric nào khi tăng WebSocket connections lên nhiều nghìn?
14. Khi nào nên chuyển việc upload file lớn từ WebSocket sang HTTP/object storage?
15. Hãy thiết kế một lab kiểm thử message lớn/fragmentation và backpressure không gây ảnh hưởng production.

## 31. Kết luận

Trong Tomcat, việc giới hạn WebSocket không thể thu gọn thành một tham số `bufferSize`. **Message** có thể gồm nhiều **frame**, và app có thể nhận **whole**, **partial** hoặc **streaming** data. Vì vậy cần kết hợp buffer defaults, handler limit, tổng quota theo message, giới hạn tốc độ, số kết nối và khả năng xử lý client chậm. Cần phân biệt byte UTF-8, dữ liệu sau giải nén, chi phí object Java và outbound queue. Những giới hạn HTTP như `maxPostSize` không thay thế WebSocket quota sau handshake. Khi dùng monitoring, close code `1009`, bounded queues, cleanup, kiểm thử staging và rollout có kiểm soát, hệ thống WebSocket trên Tomcat sẽ có ranh giới tài nguyên rõ ràng và bền vững hơn khi lưu lượng tăng trong production.

