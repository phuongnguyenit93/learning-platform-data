# Thread safety và điều tiết bên nhận chậm

WebSocket cho phép ứng dụng Java web trên Apache Tomcat giữ kết nối hai chiều lâu dài với trình duyệt hoặc các client khác. Sau HTTP Upgrade, server có thể chủ động gửi sự kiện mà không cần client liên tục polling. Nhưng thiết kế này làm lộ hai vấn đề mà các endpoint HTTP ngắn hạn thường ít thấy: **nhiều luồng có thể cùng tác động lên trạng thái của một kết nối**, và **một client đọc chậm có thể khiến bộ nhớ hoặc tài nguyên gửi của server tăng không kiểm soát**.

Một endpoint theo dõi giá thị trường có thể nhận 100 cập nhật/giây nhưng thiết bị của người dùng chỉ nhận được 20 cập nhật/giây. Nếu ứng dụng liên tục đưa 80 cập nhật còn lại vào một hàng đợi không giới hạn, queue sẽ tăng dù Tomcat còn đủ CPU. Nếu cùng lúc nhiều producer gọi `session.getBasicRemote().sendText(...)` trên cùng kết nối, việc gửi có thể bị lỗi trạng thái hoặc chặn thread. Nếu dùng `getAsyncRemote()` nhưng bỏ qua `SendHandler`, ứng dụng chỉ chuyển vấn đề từ blocking sang một chuỗi thao tác gửi chưa được kiểm soát.

Bài học thuộc chương **WebSocket** trong module vận hành Apache Tomcat. Nội dung giải thích hợp đồng thread safety của Jakarta WebSocket, cách cô lập state theo connection, gửi tuần tự, mô hình backpressure, chính sách đối với slow receiver, cấu hình timeout trên Tomcat, ví dụ Java có hàng đợi giới hạn, giám sát, kiểm thử tải và cách xử lý sự cố production.

Các ví dụ dùng namespace `jakarta.websocket.*` phù hợp với Tomcat hiện đại (như Tomcat 11). Đừng sao chép trực tiếp sang Tomcat 9 vì nhánh đó dùng namespace `javax.websocket.*`; cần kiểm tra phiên bản API và container thực tế.

## 1. Sự khác nhau giữa WebSocket và request HTTP ngắn hạn

Trong HTTP thông thường, một request tới Servlet kết thúc khi server ghi xong response. WebSocket bắt đầu bằng HTTP Upgrade; sau khi handshake thành công, Tomcat giữ một `jakarta.websocket.Session` biểu diễn cuộc trò chuyện với client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat WebSocket Container
    participant E as Endpoint
    participant P as Producer bên ngoài

    C->>T: HTTP GET + Upgrade: websocket
    T-->>C: 101 Switching Protocols
    T->>E: @OnOpen(Session)
    C->>T: Text/Binary message
    T->>E: @OnMessage(...)
    P->>E: Dữ liệu mới cần gửi
    E->>T: RemoteEndpoint.Async.sendText(...)
    T-->>C: WebSocket frame
    T->>E: SendHandler completion
    C->>T: Close frame hoặc mất kết nối
    T->>E: @OnClose / @OnError
~~~

Session WebSocket khác với `jakarta.servlet.http.HttpSession`:

- WebSocket `Session` đại diện cho **một kết nối WebSocket** đang mở.
- `HttpSession` dùng cho trạng thái HTTP như login/session cookie và có thể sống qua nhiều request.
- Một user có thể mở nhiều WebSocket connections từ nhiều tab; mỗi connection cần outbound queue và state riêng.
- Sau khi WebSocket đóng, không được tiếp tục dùng `Session` đó như một kênh gửi hợp lệ.

Nhiều kết nối đồng thời có nghĩa server phải giữ socket, buffer, connection metadata và application state cho từng peer. Chi phí không còn gói trong tuổi thọ một HTTP request.

## 2. Hợp đồng thread safety của Jakarta WebSocket

Đọc chính xác hợp đồng API giúp tránh hai nhận định đều sai: “mỗi WebSocket luôn chạy trên một thread cố định” và “Session thread-safe nên mọi thứ liên quan cũng thread-safe”.

### 2.1 Endpoint instance và callback

Với cách khởi tạo endpoint thông thường, mỗi client connection có endpoint instance riêng. Jakarta WebSocket bảo đảm một endpoint instance **không bị gọi đồng thời bởi hơn một container callback thread cho cùng một connection đang hoạt động**. `MessageHandler` của một session cũng được container gọi bằng tối đa một thread tại một thời điểm.

Điều đó **không** có nghĩa callback luôn chạy trên cùng Java thread, và cũng không bảo vệ khi:

- Một `Configurator.getEndpointInstance(...)` trả về singleton dùng chung giữa nhiều kết nối.
- Một scheduler hoặc message broker callback bên ngoài truy cập endpoint/state.
- `SendHandler` của async send chạy trên thread khác thread khởi phát.
- Một static field/Map/counter được nhiều endpoint instance sửa.
- `@OnClose`, timeout, application cleanup và producer bên ngoài tranh chấp với nhau.

Do đó, thiết kế state theo connection vẫn cần cơ chế đồng bộ rõ ràng tại ranh giới với **các nguồn bất đồng bộ khác**.

### 2.2 Session thread-safe không biến attribute object thành thread-safe

Javadoc `Session` cho phép nhiều thread gọi các phương thức của nó; implementation phải giữ tính toàn vẹn của các thuộc tính có thể thay đổi của session. Nhưng nếu application đặt một `ArrayList` hoặc mutable DTO vào `session.getUserProperties()` rồi nhiều thread sửa cùng object, container **không tự khóa** logic nghiệp vụ đó.

~~~java
// Không an toàn nếu nhiều producer cùng sửa một ArrayList.
List<String> history =
        (List<String>) session.getUserProperties().get("history");
history.add(newEvent);
~~~

Thay bằng một trong các cách: chỉ để một owner thread cập nhật, dùng synchronized đúng phạm vi, cấu trúc concurrent, immutable snapshot hoặc message passing. Chọn theo tính nhất quán và thứ tự của nghiệp vụ; chỉ chuyển mọi collection sang `ConcurrentHashMap` không giải quyết toàn bộ race condition phức hợp.

### 2.3 Shared registry phải có lifecycle rõ ràng

Ví dụ theo dõi các connection để broadcast:

~~~java
import jakarta.websocket.Session;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class LivePeers {
    private final ConcurrentMap<String, PeerOutbox> peers =
            new ConcurrentHashMap<>();

    void add(Session session, PeerOutbox outbox) {
        peers.put(session.getId(), outbox);
    }

    void remove(Session session) {
        PeerOutbox removed = peers.remove(session.getId());
        if (removed != null) {
            removed.stop();
        }
    }

    void broadcast(String event) {
        for (PeerOutbox peer : peers.values()) {
            peer.offer(event);  // Không gửi blocking trong vòng lặp.
        }
    }
}
~~~

`PeerOutbox` sẽ được định nghĩa cụ thể ở phần sau. Ví dụ này giả định registry có **phạm vi application instance**, được quản lý qua lifecycle của web application. Không giữ registry static vĩnh viễn xuyên nhiều lần redeploy; các session cũ, executor và classloader có thể bị giữ lại gây memory leak. Ngoài ra, `ConcurrentHashMap.values()` cho phép duyệt trong lúc có add/remove; đây không phải một snapshot broadcast atomic. Nếu cần nhất quán “mọi subscriber tại thời điểm T”, phải định nghĩa hợp đồng riêng.

## 3. Concurrent send: Basic và Async không giống nhau

Jakarta WebSocket cung cấp hai đường gửi:

| API | Đặc điểm | Vấn đề concurrency cần chú ý |
|---|---|---|
| `session.getBasicRemote().sendText(text)` | Gửi đồng bộ, có thể block tới khi dữ liệu được ghi ra underlying connection | Gọi đồng thời khi một send đang diễn ra có thể ném `IllegalStateException` |
| `session.getAsyncRemote().sendText(text)` | Khởi phát bất đồng bộ, trả về `Future<Void>` | Phải quan sát completion/failure, không fire-and-forget vô hạn |
| `session.getAsyncRemote().sendText(text, handler)` | Khởi phát bất đồng bộ và nhận `SendResult` qua callback | Callback có thể chạy thread khác, cần đồng bộ state và điều khiển outstanding sends |
| `sendBinary(ByteBuffer)` | Gửi binary, đồng bộ hoặc async | Không sửa/tái sử dụng `ByteBuffer` cho đến khi send hoàn tất |

Theo Javadoc, `RemoteEndpoint.Basic` có thể ném `IllegalStateException` nếu kết nối đang bận gửi message khác. Dù một implementation có thể tự serialize một số thao tác, ứng dụng không nên dựa vào điều đó để thiết kế toàn bộ hệ thống.

### Anti-pattern: nhiều thread gửi trực tiếp vào cùng Session

~~~java
// KHÔNG NÊN: nhiều producer có thể gọi đồng thời.
void notifyClient(Session session, String event) throws IOException {
    session.getBasicRemote().sendText(event);
}
~~~

Nếu nhiều scheduler, Kafka consumer hoặc HTTP callback gọi `notifyClient` cùng lúc, chúng sẽ tranh chấp remote endpoint. Ngay cả khi serialize bằng `synchronized(session)`, tất cả producer có thể phải chờ chậm theo tốc độ mạng của client; hàng chờ thread chuyển thành bottleneck và gây cạn thread pool.

### Async không đồng nghĩa peer đã xử lý message

`RemoteEndpoint.Async.sendText` khởi phát việc gửi, còn `SendHandler`/`Future` phản ánh việc container hoàn tất ghi theo hợp đồng API. **Không có bảo đảm** peer đã đọc, xử lý nghiệp vụ hoặc lưu dữ liệu chỉ vì callback báo thành công. Muốn bảo đảm ở tầng ứng dụng cần sequence ID, ACK, timeout và cơ chế replay/resume riêng.

Nếu bỏ qua `SendResult`, ứng dụng mất tín hiệu kết nối lỗi hoặc send timeout. Nếu khởi phát send mới quá nhanh mà không giới hạn outstanding, áp lực có thể dồn vào buffer, callback và trạng thái nội bộ container.

### Khuyến nghị thực tế

Đối với mỗi WebSocket connection, thiết lập một **serialization boundary**:

1. Producer chỉ được **enqueue** một message đã được giới hạn kích thước.
2. Một bộ điều phối duy nhất khởi phát message kế tiếp.
3. Tối đa **một application data send đang chờ completion** trên mỗi connection.
4. Chỉ sau khi completion thành công mới khởi phát send tiếp theo.
5. Nếu send lỗi, timeout hoặc queue đầy: dừng gửi và thực thi chính sách slow client.

Điều này khiến hành vi dễ kiểm thử hơn, giữ thứ tự FIFO theo trình tự enqueue của ứng dụng và tránh nhiều application thread cạnh tranh trực tiếp với remote endpoint. Ping/pong, close, WebSocket control frames và behavior bên trong container vẫn được quản lý bởi WebSocket stack; không coi queue này là một khóa toàn cục cho mọi control frame.

## 4. “Bên nhận chậm” nghĩa là gì?

Bên nhận chậm (slow receiver/slow consumer) là peer tiêu thụ dữ liệu **chậm hơn tốc độ server tạo ra dữ liệu dành cho peer đó** trong một khoảng thời gian đủ dài. Nguyên nhân có thể là:

- Mạng client băng thông thấp, latency cao, packet loss hoặc TCP window nhỏ.
- Client bị chuyển xuống background tab, CPU yếu, event loop JavaScript bị block.
- Client cố ý không đọc hoặc đọc rất ít, nhằm giữ tài nguyên server.
- Frame/JSON quá lớn, codec nặng, compression làm tăng CPU/bộ nhớ.
- Một topic gửi dữ liệu nhanh hơn nhu cầu thực tế của UI.
- Proxy/TLS buffer và idle timeout làm tốc độ thực tế thay đổi mạnh.

Tomcat không thể buộc trình duyệt xử lý message nhanh hơn bằng cách tăng thread pool. Nếu TCP socket không thể ghi nhanh, blocking send có thể chờ; async send có thể pending; nếu ứng dụng vẫn tạo thêm payload thì memory sẽ tăng ở queue ứng dụng hoặc những lớp buffer khác.

### Phân biệt ba loại tồn đọng

~~~text
Message producer
      |
      v
[Application outbound queue]  -- A: chưa khởi phát send
      |
      v
[Async send đang thực hiện]    -- B: Tomcat/transport chưa hoàn tất ghi
      |
      v
[Network / proxy / TCP]        -- C: dữ liệu đang trên đường
      |
      v
[Browser WebSocket handler]    -- D: đã nhận chưa chắc đã xử lý xong
~~~

Đặt giới hạn queue A không tự chặn mọi bộ nhớ bên trong B/C. Ngược lại, cấu hình send timeout không giới hạn **số message đang chờ ở A**. Muốn điều tiết hiệu quả phải xử lý cả tốc độ producer, dung lượng queue, thời gian send và quyền ưu tiên dữ liệu.

## 5. Mô hình dung lượng cho queue và heap

Trong khoảng thời gian ngắn, số byte tồn đọng của một peer có thể ước tính:

\[
Q(t+\Delta t) \approx \max\left(0,\ Q(t) + (\lambda-\mu)\,\overline{s}\,\Delta t\right)
\]

Với:

- `Q`: số byte đang chờ gửi.
- `lambda`: số message/giây server đưa vào queue của peer.
- `mu`: số message/giây peer/transport thực sự tiêu thụ, giả định message size tương tự.
- `s-bar`: kích thước trung bình của message tính bằng byte.

Đây là mô hình gần đúng: TCP buffer, compression, độ biến thiên kích thước message, batching và queue ở nhiều lớp có thể làm sai lệch số đo. Dù vậy, nó cho thấy queue **không thể ổn định** khi `lambda` lớn hơn `mu` quá lâu.

### Ví dụ số học

Giả sử server phát 100 message/giây, mỗi message trung bình 2 KiB, còn client chỉ tiêu thụ 20 message/giây:

~~~text
Tốc độ dồn queue = (100 - 20) × 2 KiB/s = 160 KiB/s
Sau 60 giây       = 9.375 MiB chỉ tính payload
Sau 10 phút       = 93.75 MiB cho một peer
500 peer tương tự = khoảng 45.8 GiB chỉ tính payload sau 10 phút
~~~

Thực tế còn object/String overhead, buffer, thread state, connection metadata và chi phí copy. Chỉ cần một lượng nhỏ slow clients cũng đủ gây tăng heap bất thường trên một Tomcat instance.

### Queue cần giới hạn theo nhiều chiều

| Giới hạn | Mục đích |
|---|---|
| `maxQueuedMessages` | Không để hàng triệu object nhỏ tích lũy |
| `maxQueuedBytes` | Không để một ít message lớn lấn át heap |
| `maxMessageBytes` | Chặn payload đơn lẻ quá lớn |
| `maxQueueAgeMillis` | Không gửi dữ liệu đã cũ, vô nghĩa |
| `maxInFlight` | Giới hạn outstanding send, thường 1/peer |
| `sendTimeoutMillis` | Chấm dứt send quá lâu |
| `globalQueueBudget` | Tránh tổng nhiều peer vượt tài nguyên process |

Các con số cụ thể phải được chọn theo SLA, payload thực tế, heap headroom và số kết nối đồng thời. `maxQueuedBytes` thường chỉ đo dữ liệu payload; nên chừa hệ số an toàn cho metadata và overhead JVM.

## 6. Chính sách khi client không theo kịp

Không có một chính sách tối ưu cho mọi loại sự kiện. Phải hỏi: **message có thể mất hoặc gộp không?** và **mức độ stale cho phép?**

| Loại dữ liệu | Chính sách có thể chọn | Ví dụ |
|---|---|---|
| Giá trị trạng thái mới nhất | Coalesce/replace theo key, giữ bản mới nhất | Giá cổ phiếu, vị trí GPS, CPU %, tiến độ |
| Telemetry có thể bỏ mẫu | Drop oldest hoặc sampling; kèm counter/sequence | Biểu đồ thời gian thực |
| Sự kiện cần đủ thứ tự | Bounded queue; khi quá tải thì disconnect/resume từ event log | Thông báo thay đổi trạng thái đơn hàng |
| Lệnh nghiệp vụ phải không mất | ACK + durable broker/store, retry/idempotency | Tác vụ tài chính hoặc thay đổi tồn kho |
| Video/âm thanh realtime | Drop stale frame, điều chỉnh bitrate/chất lượng | Luồng media có latency mục tiêu |
| Dữ liệu bí mật/critical | Không tự động chuyển sang một client khác; cần xác thực lại, audit và cơ chế delivery riêng | Sự kiện bảo mật nhạy cảm |

### Phương án A — Đóng kết nối khi vượt ngưỡng

Nếu queue vượt số message/byte hoặc send timeout, ứng dụng đóng connection với một `CloseReason` thích hợp, ví dụ mã WebSocket `1013` (Try Again Later) khi server tạm thời không thể tiếp tục phục vụ. Client có thể reconnect sau khoảng backoff ngẫu nhiên và, nếu nghiệp vụ yêu cầu, resume từ sequence gần nhất.

Điểm mạnh: giữ memory bound và giúp hệ thống ổn định. Điểm yếu: client có thể bỏ lỡ sự kiện nếu không có replay/ACK. Không giả định close frame luôn đến được peer khi đường truyền đang bị tắc.

### Phương án B — Coalesce hoặc drop dữ liệu cũ

Nếu message chỉ phản ánh một snapshot mới nhất, gửi toàn bộ mọi thay đổi là lãng phí. Có thể giữ tối đa một phần tử cho mỗi key và chỉ lấy giá trị cuối lúc có khả năng ghi. Nhưng coalesce làm thay đổi semantics: số lượng message giảm, thứ tự giữa các key không tự bảo toàn. Không dùng cho giao dịch đòi đủ mọi event.

### Phương án C — Điều tiết producer

Khi broker/client hỗ trợ flow control, hạ tốc độ publish hoặc yêu cầu snapshot chậm lại. Với nhiều subscriber, phải phân biệt tốc độ **toàn hệ thống** và tốc độ **một subscriber**: một thiết bị chậm không nên làm gián đoạn mọi client khác. Nếu broker có durable log, tạm dừng việc đọc/ack theo consumer group có thể ảnh hưởng các luồng khác; chính sách backpressure cần được thiết kế ở đúng tầng.

### Phương án D — Dùng durable delivery bên ngoài WebSocket

Nếu message không thể mất, đừng dùng hàng đợi RAM của kết nối như nguồn dữ liệu duy nhất. Dùng database/log/broker có retention, phát event kèm sequence, và cho client yêu cầu phần bị bỏ lỡ sau reconnect. WebSocket lúc đó là **transport trực tuyến**, không phải durable queue.

## 7. Mẫu sai thường gây lỗi thread và bộ nhớ

### 7.1 Fire-and-forget không giới hạn

~~~java
// KHÔNG NÊN: không có giới hạn outstanding sends hoặc queue policy.
for (String event : events) {
    session.getAsyncRemote().sendText(event);
}
~~~

Không có cơ chế đáng tin để biết message nào thành công/thất bại, hoặc bao nhiêu byte đang tồn đọng trong các lớp. Cần đi qua hàng đợi có giới hạn và completion handler.

### 7.2 Blocking send trong broadcast loop

~~~java
// KHÔNG NÊN: một peer chậm giữ thread và làm chậm mọi peer sau nó.
for (Session session : allOpenSessions) {
    session.getBasicRemote().sendText(payload);
}
~~~

Một vòng for chạy trên thread của producer có thể mất nhiều giây nếu một receiver chậm. Nếu gửi từ `@OnMessage`, handler thread bị giữ và làm tăng latency/cạn container threads.

### 7.3 Đợi Future.get() mà không có deadline

~~~java
// KHÔNG NÊN: biến async thành blocking vô thời hạn.
session.getAsyncRemote().sendText(payload).get();
~~~

`Future.get()` chờ completion; nếu không giới hạn timeout, nhiều thread có thể bị block. Cũng đừng gọi `get()` trong callback hoặc trên cùng executor cần chạy để hoàn thành send.

### 7.4 Dùng synchronized toàn hệ thống

~~~java
// KHÔNG NÊN: khóa toàn bộ kết nối chỉ vì một peer đang gửi.
synchronized (globalSendLock) {
    slowSession.getBasicRemote().sendText(payload);
}
~~~

Lock này làm tất cả peer phụ thuộc tốc độ của client chậm nhất. Nếu cần thứ tự, thiết kế **single writer riêng cho mỗi session**, không dùng lock toàn cục quanh I/O.

## 8. Thuật toán outbound queue một-writer-mỗi-session

Kiến trúc tham khảo:

~~~mermaid
flowchart LR
    P1["Broker consumer"] --> O["PeerOutbox.offer()"]
    P2["Scheduler"] --> O
    P3["HTTP callback"] --> O
    O --> Q{"Queue còn giới hạn?"}
    Q -->|"Có"| B["Bounded FIFO per Session"]
    Q -->|"Không"| C["Đóng peer / báo backpressure"]
    B --> W["Chỉ một send đang thực hiện"]
    W --> A["AsyncRemote.sendText"]
    A --> H{"SendHandler result"}
    H -->|"OK"| W
    H -->|"Failure/timeout"| C
~~~

Trình tự:

1. Mọi producer gọi `offer(String)`; method này chỉ làm thao tác bộ nhớ nhanh và không đợi network.
2. Dưới một lock riêng cho peer, kiểm tra connection có còn dùng được không và các budget.
3. Nếu hợp lệ, thêm immutable payload vào FIFO. Chỉ producer đầu tiên chuyển peer từ trạng thái idle sang sending.
4. Bộ điều phối lấy một message, giảm số byte **đang nằm trong queue**, rồi gọi `AsyncRemote.sendText(message, handler)`.
5. Khi handler trả thành công, mới lên lịch lấy message kế tiếp. Không có hai data-send đồng thời cho peer.
6. Khi lỗi, timeout, queue overflow hoặc close, đánh dấu stopped, bỏ pending queue và thực hiện đóng/kết thúc connection theo policy.

Đây là mô hình **bounded per-peer memory**. Để giữ memory toàn process cũng có giới hạn, executor/scheduler phải dùng queue có capacity và chính sách reject; không nên tạo một thread hoặc một unbounded executor queue cho mỗi connection.

## 9. Code mẫu: PeerOutbox giới hạn queue và gửi tuần tự

Đây là một implementation minh họa bằng Java 17+, theo namespace `jakarta.websocket`. Mỗi connection sở hữu một `PeerOutbox`; các producer có thể gọi `offer` đồng thời. Một `Executor` dùng chung, được ứng dụng quản lý lifecycle, chỉ thực thi tác vụ **khởi phát** send tiếp theo. Phần I/O thực tế dùng `AsyncRemote` và completion handler.

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class PeerOutbox {
    private static final int MAX_QUEUED_MESSAGES = 128;
    private static final int MAX_QUEUED_BYTES = 256 * 1024;
    private static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private record Message(String text, int bytes) {}

    private final Object lock = new Object();
    private final ArrayDeque<Message> queue = new ArrayDeque<>();
    private final Session session;
    private final Executor coordinator;

    // Tất cả state bên dưới chỉ truy cập dưới lock.
    private int queuedBytes;
    private boolean sending;
    private boolean stopped;

    public PeerOutbox(Session session, Executor coordinator) {
        this.session = Objects.requireNonNull(session);
        this.coordinator = Objects.requireNonNull(coordinator);
        this.session.getAsyncRemote().setSendTimeout(5_000L);
    }

    public boolean offer(String text) {
        Objects.requireNonNull(text);

        // Chặn message quá lớn trước khi cấp phát mảng UTF-8.
        if (text.length() > MAX_MESSAGE_BYTES) {
            stopAndClose(CloseReason.CloseCodes.TOO_BIG,
                    "Message too large");
            return false;
        }

        int bytes = text.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_MESSAGE_BYTES) {
            stopAndClose(CloseReason.CloseCodes.TOO_BIG,
                    "Message too large");
            return false;
        }

        boolean start = false;
        boolean overflow = false;

        synchronized (lock) {
            if (stopped || !session.isOpen()) {
                return false;
            }

            if (queue.size() >= MAX_QUEUED_MESSAGES
                    || queuedBytes + bytes > MAX_QUEUED_BYTES) {
                overflow = true;
            } else {
                queue.addLast(new Message(text, bytes));
                queuedBytes += bytes;

                if (!sending) {
                    sending = true;
                    start = true;
                }
            }
        }

        // Không gọi network I/O khi đang giữ lock.
        if (overflow) {
            stopAndClose(CloseReason.CloseCodes.TRY_AGAIN_LATER,
                    "Slow receiver");
            return false;
        }
        if (start) {
            scheduleNext();
        }
        return true;
    }

    private void scheduleNext() {
        try {
            coordinator.execute(this::sendNext);
        } catch (RejectedExecutionException rejected) {
            stopAndClose(CloseReason.CloseCodes.TRY_AGAIN_LATER,
                    "Server overloaded");
        }
    }

    private void sendNext() {
        Message next;

        synchronized (lock) {
            if (stopped) {
                sending = false;
                return;
            }
            next = queue.pollFirst();
            if (next == null) {
                sending = false;
                return;
            }
            queuedBytes -= next.bytes();
        }

        if (!session.isOpen()) {
            stop();
            return;
        }

        try {
            session.getAsyncRemote().sendText(next.text(), result -> {
                if (result.isOK()) {
                    // Chỉ sau completion mới lên lịch message tiếp.
                    scheduleNext();
                } else {
                    stopAndClose(
                            CloseReason.CloseCodes.UNEXPECTED_CONDITION,
                            "Send failed");
                }
            });
        } catch (RuntimeException failedToInitiate) {
            stopAndClose(CloseReason.CloseCodes.UNEXPECTED_CONDITION,
                    "Send failed");
        }
    }

    public int queuedMessages() {
        synchronized (lock) {
            return queue.size();
        }
    }

    public int queuedBytes() {
        synchronized (lock) {
            return queuedBytes;
        }
    }

    public void stop() {
        synchronized (lock) {
            stopped = true;
            queue.clear();
            queuedBytes = 0;
            sending = false;
        }
    }

    private void stopAndClose(CloseReason.CloseCode code, String reason) {
        stop();
        try {
            if (session.isOpen()) {
                session.close(new CloseReason(code, reason));
            }
        } catch (IOException | IllegalStateException ignored) {
            // Kết nối có thể đã mất; ghi metrics/log đã ẩn dữ liệu nhạy cảm.
        }
    }
}
~~~

### Những invariant mà ví dụ bảo vệ

- `queue`, `queuedBytes`, `sending` và `stopped` đều được bảo vệ bởi một lock **riêng cho peer**, không dùng global lock.
- Tối đa một data send được khởi phát trên mỗi peer trước khi completion callback được xử lý.
- Queue chứa tối đa 128 message và 256 KiB payload. Message đang in-flight được tách khỏi queue và bị giới hạn thêm 32 KiB. Đây không phải giới hạn chính xác tổng heap, vì Java objects và Tomcat buffers có overhead.
- Khi enqueue thành công, producer không chờ socket: `offer` chỉ bổ sung dữ liệu và lên lịch. **Riêng nhánh overload** trong mã mẫu gọi `session.close(...)` trực tiếp, thao tác này có thể phải chờ transport/container; nếu cần latency chặt trên producer, production implementation phải giao việc đóng cho một cleanup executor có giới hạn và vẫn giữ cơ chế fail-closed khi executor quá tải.
- Callback có thể chạy trên thread khác; nó không đọc/sửa `queue` trực tiếp mà lên lịch cho coordinator.
- Không gọi `sendText` trong `synchronized`, tránh giữ lock xuyên qua I/O.
- Khi executor bị quá tải và từ chối task, connection được đóng theo chính sách; không chuyển task sang một queue vô hạn khác.
- `@OnClose` hoặc ứng dụng hủy subscription phải gọi `stop()` để giải phóng queue.

### Những giới hạn của mã mẫu

Đây là mẫu kiến trúc để học và kiểm thử, **không phải thư viện production hoàn chỉnh**. Một ứng dụng thực tế cần thêm:

- Metrics/counters cho queue overflow, send latency, timeout, close reason và dropped messages.
- Giới hạn tổng số outbound bytes trên **toàn ứng dụng** để hàng nghìn peer không cùng đạt mức tối đa.
- Chính sách age/deadline cho message đã chờ quá lâu.
- Quy trình close không block các event-loop/callback quan trọng; có thể cần cleanup executor riêng.
- Đường đi rõ ràng cho reconnect/replay và tình huống `@OnError` tới cùng lúc với send callback.
- Lựa chọn overflow theo semantics từng event; ở ví dụ mọi overflow đều dẫn tới đóng kết nối.
- Circuit breaker và rate limit ở nguồn upstream/broker để ngăn producer tạo payload vô ích.
- Test integration đúng Tomcat/JDK/Connector/proxy được triển khai.

Gọi `text.getBytes(UTF_8)` để đo kích thước cấp phát một mảng tạm; với lưu lượng rất cao, có thể tối ưu bằng một envelope đã mã hóa sẵn hoặc công thức tính size, đồng thời đo cả CPU/GC. Không bỏ byte budget chỉ vì muốn giảm một lần cấp phát.

## 10. Quản lý executor và endpoint lifecycle

**Không tạo một Thread hoặc ExecutorService cho từng WebSocket session.** Nếu có 50.000 kết nối thì việc tạo 50.000 thread sẽ tốn bộ nhớ, scheduler overhead và khó shutdown.

Để minh họa, một coordinator dùng chung cho một web application có thể được tạo theo mẫu:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class OutboundRuntime {
    static final ThreadPoolExecutor COORDINATOR =
            new ThreadPoolExecutor(
                    1, 1,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(1024),
                    task -> {
                        Thread thread =
                                new Thread(task, "ws-send-coordinator");
                        thread.setDaemon(true);
                        return thread;
                    },
                    new ThreadPoolExecutor.AbortPolicy());

    private OutboundRuntime() {}
}
~~~

Coordinator đơn luồng trong ví dụ chỉ **khởi phát async sends**, không ngồi chờ client đọc socket. Dùng bounded task queue để nó không tích lũy hàng triệu drain tasks. Với throughput lớn, có thể dùng nhiều coordinator theo **session affinity/striping**, nhưng phải giữ ràng buộc tối đa một in-flight send cho mỗi peer.

### Endpoint tích hợp mẫu

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/events")
public class EventsEndpoint {
    private volatile PeerOutbox outbox;

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxTextMessageBufferSize(8 * 1024);
        outbox = new PeerOutbox(session, OutboundRuntime.COORDINATOR);
    }

    @OnMessage
    public void onMessage(String text) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.offer("echo: " + text);
        }
    }

    @OnClose
    public void onClose(CloseReason reason) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.stop();
        }
    }

    @OnError
    public void onError(Throwable error) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.stop();
        }
        // Ghi log nguyên nhân đã lọc; không log payload/token.
    }
}
~~~

Ví dụ echo minh họa đường đi; việc broadcast từ broker có thể lấy `PeerOutbox` của các peer từ registry do ứng dụng quản lý. Với một endpoint được custom `Configurator` trả về dưới dạng singleton, `outbox` như instance field không còn đại diện duy nhất cho một peer; lúc đó phải thiết kế khác, ví dụ Map theo session ID.

### Shutdown khi WAR undeploy/redeploy

Một static executor có thể giữ classloader cũ sau redeploy nếu không dừng. Hãy cho một `ServletContextListener` quản lý vòng đời:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class OutboundShutdown implements ServletContextListener {
    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Trước đó, ứng dụng cần đánh dấu tất cả PeerOutbox stopped,
        // hủy đăng ký broker, đóng WebSocket nếu cần và dọn registry.
        OutboundRuntime.COORDINATOR.shutdownNow();
    }
}
~~~

Ứng dụng có registry các peer phải dọn tất cả khi Context dừng; chỉ shutdown executor mà vẫn để producer ngoài ứng dụng giữ session/reference là chưa đủ. Trong hệ thống dùng dependency injection, quản lý executor bằng bean lifecycle/ServletContext thay vì dùng static field có thể giúp kiểm soát khởi tạo và dừng rõ hơn.

Một điểm cần thử nghiệm là **callback khi đóng kết nối**: callback send có thể chạy sau `@OnClose` hoặc sau khi `stop` được gọi. `PeerOutbox.scheduleNext()` khi ấy có thể được gọi thêm, nhưng `sendNext` kiểm tra `stopped` và không gửi tiếp. Nếu executor đã shutdown, scheduling bị reject và cleanup phải an toàn. Những race này phải có test, không chỉ dựa vào luồng happy path.

## 11. Cấu hình timeout trên Tomcat: mỗi loại giải quyết một vấn đề

Tomcat hỗ trợ cấu hình đặc thù cho WebSocket bên cạnh API chuẩn. Phân biệt:

| Cơ chế | Phạm vi | Liên hệ với slow receiver |
|---|---|---|
| `AsyncRemote.setSendTimeout(ms)` | Deadline của một async message send | Đặc biệt hữu ích để phát hiện write bị treo |
| `org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT` | Deadline khi dùng blocking send; mặc định Tomcat 11 là 20 giây | Tránh giữ blocking thread quá lâu |
| `Session.setMaxIdleTimeout(ms)` | Idle tổng quát khi không gửi/nhận message | Không trực tiếp giới hạn số pending messages |
| `READ_IDLE_TIMEOUT_MS` | Khoảng không nhận WebSocket message; Tomcat-specific | Phát hiện không có inbound activity |
| `WRITE_IDLE_TIMEOUT_MS` | Khoảng không gửi WebSocket message; Tomcat-specific | Giám sát đầu ra, nhưng không thay byte budget |
| `SESSION_CLOSE_TIMEOUT` | Thời gian chờ peer gửi close sau close handshake; mặc định 30 giây | Quản lý vòng đời đóng, không phải flow control |
| `ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT` | Deadline ghi close frame khi đóng bất thường; mặc định 50 ms trên bản Tomcat 11 hiện hành | Hạn chế chờ ở đường xử lý close bất thường |

### Cấu hình async send timeout

~~~java
@OnOpen
public void onOpen(Session session) {
    session.getAsyncRemote().setSendTimeout(5_000L);
}
~~~

Đơn vị là milliseconds. Giá trị `0` hoặc âm nghĩa **không giới hạn timeout async send** theo Javadoc `RemoteEndpoint.Async`, vì vậy không đặt `0` khi muốn bảo vệ trước receiver chậm. Giá trị minh họa 5 giây phải được hiệu chỉnh theo mạng, payload và SLA.

### Cấu hình blocking send timeout

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    5_000L);
~~~

Thuộc tính Tomcat-specific phải nhận `Long` theo tài liệu. Mặc định cho blocking send là 20.000 ms. Theo tài liệu Tomcat hiện hành, có thể dùng `-1L` để cho phép infinite blocking timeout, nhưng production thường không nên lựa chọn vô hạn khi không có lý do rõ ràng.

**Blocking timeout không tự áp dụng cho async send.** Nếu code dùng `AsyncRemote`, đặt timeout của `AsyncRemote` hoặc default async send timeout ở WebSocketContainer theo đúng nhu cầu.

### Idle timeout không đồng nghĩa queue timeout

~~~java
session.setMaxIdleTimeout(60_000L);
session.getUserProperties().put(
    "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
    120_000L);
session.getUserProperties().put(
    "org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS",
    30_000L);
~~~

Tomcat hỗ trợ read/write idle riêng. Nhưng một kết nối đang nhận ping hoặc gửi dữ liệu đều đặn có thể không bị coi là idle dù application queue đang tăng. Vì vậy **không dùng idle timeout thay cho per-peer queue budget**.

`WRITE_IDLE_TIMEOUT_MS` cũng có thể đóng những connection khỏe mạnh nhưng **không có gì cần gửi** nếu đặt quá thấp. Phải phân biệt “không có message để gửi” với “có message pending nhưng socket không thể ghi”; ứng dụng tự đo queue age và in-flight send latency sẽ cung cấp tín hiệu rõ hơn.

### Incoming buffer không phải outgoing queue

Khi không dùng `MessageHandler.Partial`, Tomcat có thể phải buffer toàn bộ incoming text/binary message. Tài liệu Tomcat 11 nêu default input buffer là 8192 cho text và binary, có thể thay qua ServletContext initialization parameters:

~~~xml
<context-param>
    <param-name>org.apache.tomcat.websocket.textBufferSize</param-name>
    <param-value>16384</param-value>
</context-param>

<context-param>
    <param-name>org.apache.tomcat.websocket.binaryBufferSize</param-name>
    <param-value>16384</param-value>
</context-param>
~~~

Và ở từng Session:

~~~java
session.setMaxTextMessageBufferSize(16 * 1024);
session.setMaxBinaryMessageBufferSize(16 * 1024);
~~~

Các giới hạn này điều khiển **input buffering** khi nhận message; chúng **không giới hạn byte trong hàng đợi outbound** mà ứng dụng tự tạo. Trong API Jakarta, max text message buffer được diễn giải theo ký tự trong tài liệu `Session`; khi tùy chỉnh, cần dùng đúng đơn vị theo property/API, không coi mọi giới hạn text đều là số byte UTF-8.

## 12. Batching, compression và binary frames

### Batching

`RemoteEndpoint.setBatchingAllowed(true)` cho phép implementation gom dữ liệu trước khi ghi. Nó có thể giảm overhead syscall/frames khi có nhiều message nhỏ, nhưng cũng làm tăng độ trễ và dữ liệu chờ nếu không có chính sách flush. Theo Jakarta WebSocket, khi bật batching, send completion **có thể chỉ có nghĩa message đã vào batch cục bộ, chưa được gửi lên mạng**. Vì vậy, one-writer queue ở phần trước giả định batching **không bật**; nếu muốn dùng batching phải thiết kế thêm `flushBatch()`, giới hạn bộ đệm batch và completion semantics tương ứng.

~~~java
// Chỉ minh họa API; yêu cầu xử lý IOException và lịch flush rõ ràng.
try {
    session.getAsyncRemote().setBatchingAllowed(true);
    // Sau khi gửi những message được phép batch, phải gọi flushBatch()
    // theo cadence/byte budget của ứng dụng.
} catch (java.io.IOException batchingError) {
    // Ghi log đã ẩn dữ liệu nhạy cảm và chuyển sang xử lý lỗi kết nối.
}
~~~

Khi dùng batching, cần quan sát latency tới client, memory footprint, timeout, `flushBatch()` và semantics callback. Không bật chỉ để “chữa” client chậm; gom nhiều dữ liệu hơn không làm peer xử lý nhanh hơn.

### Compression

WebSocket permessage-deflate có thể giảm byte truyền mạng cho payload phù hợp, nhưng đổi lại tăng CPU, memory và nguy cơ tiêu tốn tài nguyên khi payload khó kiểm soát. Compression không thay queue capacity: payload nén nhỏ trên đường truyền có thể vẫn chiếm nhiều heap khi biểu diễn thành object/String trước khi gửi.

### Binary data

Với `sendBinary(ByteBuffer)`, Javadoc cảnh báo **không để thread khác sử dụng hoặc sửa ByteBuffer tới khi send hoàn tất**. Nếu producer tái sử dụng một buffer pool ngay sau lời gọi async, nội dung frame có thể sai hoặc trạng thái buffer bị thay đổi.

Hãy dùng immutable payload/owned buffer cho mỗi in-flight send, hoặc copy dữ liệu một cách có kiểm soát. Đặt max frame/message size, tính memory buffer pool và giải phóng lease sau completion. Không giữ một direct ByteBuffer rất lớn cho từng connection vô hạn.

## 13. ACK, replay và ngữ nghĩa giao nhận

WebSocket cung cấp kết nối hai chiều và thứ tự frame/message trên một connection, nhưng bản thân `RemoteEndpoint.Async` không cung cấp giao thức “người dùng đã xử lý event và lưu thành công”. Một TCP write hoàn tất không đồng nghĩa JavaScript callback đã chạy hoặc một bản ghi đã được persist.

Nếu dữ liệu không thể mất, thêm một protocol ở tầng ứng dụng:

~~~json
{
  "type": "order_status",
  "sequence": 1842,
  "event_id": "evt-1842",
  "order_id": "order-007",
  "status": "SHIPPED"
}
~~~

Client gửi ACK sau khi đã xử lý theo chính sách:

~~~json
{
  "type": "ack",
  "last_applied_sequence": 1842
}
~~~

Khi reconnect, client gửi last applied sequence; server trả lại các event bị thiếu từ **durable event log** hoặc tạo snapshot mới nếu log đã hết retention. Không đặt durable backlog toàn bộ vào RAM WebSocket session.

### Các điều kiện phải được định nghĩa

1. Sequence tăng trong phạm vi nào: toàn hệ thống, từng room, tenant hay user?
2. Nếu client nhận message nhưng mất kết nối trước ACK, replay có tạo duplicate không? Consumer phải idempotent.
3. Nếu client ACK trước khi xử lý xong, có thể mất event sau crash không?
4. Nếu mất event và không còn replay, client phải yêu cầu snapshot hay báo lỗi?
5. Khi disconnect vì backpressure, client cần backoff/jitter và limit retry để tránh reconnect storm.
6. Replay có giới hạn byte/time/concurrency để không tạo cùng vấn đề slow receiver thêm lần nữa không?

ACK window bản thân cũng là một loại backpressure: server chỉ phát thêm khi số event chưa được application ACK dưới ngưỡng. Nhưng nó khác với transport send completion và chỉ dùng khi cả server/client hỗ trợ cùng giao thức.

### Đừng biến heartbeat thành ACK nghiệp vụ

WebSocket Ping/Pong giúp kiểm tra liveness ở mức transport, không xác nhận một event như `order_status` đã được xử lý. Một client có thể trả Pong đều đặn nhưng JavaScript main thread hoặc logic nghiệp vụ vẫn không theo kịp. Đo transport liveness và application progress là hai chỉ số riêng.

## 14. Broadcast trong cluster và load balancer

Trong một Tomcat cluster, WebSocket connection là một kết nối mạng được giữ tại **một node** trong thời gian nó tồn tại. `HttpSession` replication của Tomcat không tự biến một WebSocket connection thành đối tượng có thể chuyển liên tục sang node khác.

Ví dụ:

~~~text
                     Event broker / event log
                        /        |       \
                       v         v        v
                   Tomcat A  Tomcat B  Tomcat C
                       |         |        |
                    Peers A   Peers B  Peers C
                       \         |        /
                         Load balancer
                               |
                       WebSocket clients
~~~

Các điểm thiết kế:

- Event broker phân phối sự kiện tới những node có subscriber liên quan.
- Mỗi node có registry và bounded outbound queue riêng cho các connection của node đó.
- Trạng thái subscription quan trọng có thể lưu trong một registry/broker, nhưng không chia sẻ trực tiếp object `jakarta.websocket.Session` giữa JVM.
- Khi node fail/redeploy, kết nối cũ bị đóng. Client reconnect qua load balancer và xác thực lại; nếu cần thì resume từ sequence.
- Load balancer và reverse proxy phải hỗ trợ Upgrade, timeout phù hợp và đường WSS/HTTPS an toàn.
- Sticky session có thể hữu ích với một số mô hình HTTP session, nhưng không làm WebSocket connection tự migrate khi node mất.

### Tránh một slow subscriber làm kẹt toàn fan-out

Nếu broker callback đang nhận một event và broadcast tới 10.000 peers, nó không nên gọi `getBasicRemote().sendText` lần lượt. Chỉ enqueue nhanh vào từng per-peer queue hoặc dùng fan-out executor có giới hạn. Nếu một peer đầy queue, xử lý riêng peer đó, không giữ lock toàn cục hoặc block broker consumer của mọi topic.

Với một workload quá lớn, việc lặp qua 10.000 peers và mã hóa lại cùng một JSON cho từng peer vẫn tốn CPU. Có thể pre-encode immutable payload, chia nhóm subscriber, cache snapshot hợp lệ và phân vùng fan-out — nhưng phải bảo vệ ranh giới quyền truy cập, không tái sử dụng dữ liệu cá nhân của một user cho user khác.

## 15. Bảo mật trước slow-client và resource-exhaustion

Một kết nối WebSocket mở lâu đồng nghĩa kẻ tấn công có thể thử giữ nhiều connection, gửi frame lớn hoặc chủ động không đọc đầu ra để gây áp lực server. Backpressure là một phần của bảo mật availability.

Biện pháp nên kết hợp:

- Xác thực và phân quyền ngay tại handshake/subscribe; kiểm tra user/tenant/room trước mỗi subscription.
- Xác định allowlist Origin theo threat model với browser; Origin không phải chứng cứ danh tính cho non-browser client.
- Giới hạn kết nối trên user/IP/tenant và tổng số connection trên node.
- Giới hạn incoming message size, số subscriptions và tốc độ event inbound.
- Giới hạn outbound queued messages, queued bytes và in-flight send timeout.
- Không enqueue vô hạn các message không cần thiết tới client đã disconnect.
- Đặt rate limit và concurrency budget cho reconnect/replay.
- Sử dụng WSS/TLS đúng topology; bảo vệ credential/token trong handshake.
- Không lưu token/session ID hoặc dữ liệu nhạy cảm trong log hoặc close reason.
- Giám sát heap, direct memory, threads, file descriptors, TLS/network buffers và GC.
- Định kỳ cập nhật Tomcat và dependency Jakarta WebSocket, codec, compression theo bản vá bảo mật.

**Không trả về close reason chứa payload hoặc thông tin người dùng.** Close reason có giới hạn protocol và có thể được client/log ghi lại. Các chuỗi ngắn như `Slow receiver` hoặc `Server overloaded` đủ dùng; chi tiết nội bộ nên ở server-side structured logs.

## 16. Monitoring: đo queue ở application, không chỉ số socket

Tomcat có JMX và các thống kê Connector/JVM, nhưng một queue `ArrayDeque` do ứng dụng viết sẽ không tự xuất hiện như một metric chuẩn trên Tomcat. Cần instrumentation ở cấp ứng dụng.

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| `websocket_connections_active` | Số connection đang mở | Xu hướng và phân bố theo node/tenant |
| `websocket_outbound_queue_messages` | Message đang chờ/peer | Phát hiện peer bắt đầu tụt hậu |
| `websocket_outbound_queue_bytes` | Payload bytes đang chờ/peer | Dấu hiệu heap pressure |
| `websocket_outbound_queue_age_ms` | Tuổi message cũ nhất chưa gửi | Dữ liệu có đang stale không? |
| `websocket_send_inflight_ms` | Thời gian từ send tới completion | Nhạy với receiver chậm, network/proxy |
| `websocket_send_failures_total` | SendHandler failure | Lỗi mạng, timeout, đóng session |
| `websocket_slow_receiver_closes_total` | Số peer bị đóng vì queue/timeout | Dấu hiệu backpressure |
| `websocket_messages_dropped_total` | Message chủ động drop/coalesce | Tỷ lệ mất mẫu hợp lệ/không hợp lệ |
| `websocket_publish_rate` | Tốc độ producer event | So với tốc độ send completion |
| `websocket_reconnects_total` | Reconnect/second | Phát hiện reconnect storm |
| `websocket_replay_backlog` | Event còn cần replay | Kiểm tra khả năng khôi phục |
| `jvm_memory_used_bytes` | Heap/direct memory tương ứng | Kết hợp với queue bytes và GC |
| `tomcat_threads_busy` / connector throughput | Tài nguyên request của container | Phát hiện blocking trong callback |

### Không label metric theo từng session ID

Nếu dùng Prometheus hoặc metrics backend có cardinality cost, **không** tạo time-series riêng cho mỗi WebSocket session ID hoặc user ID. Hãy dùng histogram/summary cho queue depth, send duration và counter theo một vài nhãn ổn định như application, node, topic class hoặc close reason.

Log sự cố có thể dùng correlation ID/session ID đã được rút gọn/băm theo policy, nhưng tránh ghi bearer token, URL query chứa secret hoặc toàn bộ message body. Dữ liệu người dùng phải được bảo vệ ngay cả trong hệ thống giám sát.

### Alert có thể hành động

Một vài điều kiện tham khảo:

1. Queue p95/p99 vượt một tỷ lệ đáng kể của per-peer budget trong nhiều phút.
2. Send completion p99 tăng rõ rệt trong khi producer rate ổn định.
3. Số connection bị đóng vì slow receiver tăng đột biến.
4. Outbound queue bytes toàn node và heap-after-GC tăng cùng chiều.
5. Executor coordinator rejected tasks bắt đầu xuất hiện.
6. Reconnect rate tăng và durable replay backlog không giảm.
7. Số connection cao bất thường so với auth/traffic baseline.

Giới hạn cảnh báo cần hiệu chỉnh theo payload, heap, số peer, các ca mạng yếu và SLA. Đừng alert chỉ vì queue có 1–2 message trong lúc send bình thường.

## 17. Load test: tạo receiver chậm có chủ đích

Một load test chỉ dùng client nhanh ở localhost thường bỏ sót bug backpressure. Cần mô phỏng client bị giới hạn băng thông, RTT cao, packet loss, không đọc đều và disconnect giữa chừng.

### Kịch bản kiểm thử

| Tình huống | Cách giả lập | Kỳ vọng |
|---|---|---|
| Một client chậm | Network shaping hoặc client test chủ động đọc chậm | Queue riêng của peer tăng rồi bị giới hạn/đóng |
| Nhiều client chậm | 10% kết nối bị giới hạn | Heap vẫn nằm trong global budget |
| Hai producer một session | Hai task cùng gọi `offer` | Không có concurrent send exception, queue không hỏng |
| Send completion rất chậm | Delay/error ở transport giả lập | Không có hơn một send in-flight/peer |
| Client disconnect khi đang gửi | Đóng socket giữa send | Callback/`@OnClose` cleanup an toàn |
| Executor queue đầy | Dồn nhiều drain tasks | Rejection được xử lý, không OOM |
| Incoming frame lớn | Gửi text/binary vượt limit | Session bị từ chối/đóng theo policy |
| Ping/Pong bình thường nhưng app không ACK | Client đáp Pong, không xử lý event | Business backlog/ACK timeout được nhận ra |
| Reconnect storm | Nhiều client reconnect có jitter/thử lỗi | Có backoff/rate limit, cluster không sập |
| Deploy/reload WAR | Đổi Context lúc còn nhiều peer | Session/worker/broker subscription được cleanup |

### Công cụ và cách mô phỏng

Sử dụng test client có thể chủ động điều chỉnh đọc, một network proxy có bandwidth/latency shaping hoặc công cụ chaos-testing trong lab. Trên Linux, `tc netem` có thể làm tăng delay/loss, nhưng chỉ dùng khi đã cô lập interface/network namespace kiểm thử; tránh thay cấu hình mạng host production.

Lưu ý: chỉ trì hoãn `onmessage` trong JavaScript không phải lúc nào cũng tái hiện chính xác một TCP receiver không đọc socket, vì browser có thể buffer WebSocket message ở tầng khác. Nếu mục tiêu là backpressure transport, nên kiểm thử bằng client/socket/proxy có thể kiểm soát **tốc độ nhận thật**.

### Các invariant phải được assert tự động

- Không có hai `AsyncRemote.sendText` outstanding trên cùng peer trong mẫu single-writer.
- Queue depth ≤ `MAX_QUEUED_MESSAGES` và queued payload bytes ≤ `MAX_QUEUED_BYTES`.
- Với mỗi peer, thêm tối đa một in-flight message có kích thước đã giới hạn.
- `offer` không bị block theo thời gian network send.
- Một peer slow không gây backlog vô hạn cho những peer khỏe.
- Mỗi completion thành công khởi phát tối đa một drain task kế tiếp.
- Send failure/timeout/overflow làm peer ngừng nhận message mới.
- Mọi path `@OnClose`, `@OnError`, redeploy đều dọn queue và registry.
- Session ID không được tái sử dụng làm nguồn quyền/người dùng mà không xác thực.
- Không có classloader/thread leak khi redeploy lặp lại.

Nếu có cơ chế drop/coalesce, test thêm sequence/gap handling và tính đúng đắn nghiệp vụ: đôi khi server “ổn định heap” nhưng dữ liệu client hiển thị sai vì đã bỏ một event quan trọng.

## 18. Sự cố production: client chậm làm heap tăng

Ví dụ một ứng dụng dashboard có 8.000 kết nối WebSocket. Sau khi thêm bảng biểu mới, server publish 50 event/giây/peer, payload trung bình 4 KiB. Trên một số điện thoại chạy background tab, tốc độ tiêu thụ chỉ khoảng 10 event/giây.

Nếu queue không giới hạn, mỗi peer chậm có thể tích lũy:

~~~text
(50 - 10) × 4 KiB/s = 160 KiB/s
160 KiB/s × 60 = 9.375 MiB/phút
200 peer chậm = ~1.83 GiB/phút, chưa tính object overhead
~~~

Sau ít phút, old-generation heap tăng, GC pause kéo dài và HTTP endpoints khác cũng bị chậm dù không dùng WebSocket.

### Hướng xử lý theo thứ tự

1. **Bảo vệ dịch vụ:** giới hạn publish rate, ngừng topic không thiết yếu, giảm fan-out hoặc tạm cắt bớt connection quá tải theo runbook. Không kill hàng loạt mọi kết nối nếu chỉ một nhóm peer chậm.
2. **Thu thập metrics:** connection count, queue bytes/age, send completion latency, timeout, heap after GC, direct memory, error rate, reconnect rate.
3. **Xác định choke point:** producer tạo event quá nhanh, JSON payload lớn, executor bị nghẽn hay network/proxy thực sự không ghi được.
4. **Tìm anti-pattern:** `getBasicRemote` trong broadcast loop, `Future.get()` vô hạn, unbounded `LinkedBlockingQueue`, callback không xử lý failure.
5. **Cô lập peer:** áp bounded queue + disconnect/coalesce/drop phù hợp semantics; không dùng global lock làm chậm mọi subscriber.
6. **Điều chỉnh timeout:** dùng `AsyncRemote.setSendTimeout` cùng queue budget; không chỉ giảm `setMaxIdleTimeout`.
7. **Khắc phục nền:** giảm kích thước payload, gửi delta/snapshot, dùng broker durable + replay khi cần, rate limit và client ACK.
8. **Thử tải lại:** mô phỏng 1%, 10%, 50% slow clients để chứng minh memory bound và tính đúng của trạng thái.

Đừng cho rằng tăng `-Xmx` giải quyết gốc. Nếu `lambda > mu` tiếp tục kéo dài, queue không giới hạn sẽ lấp đầy cả heap lớn hơn.

### Bảng troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `IllegalStateException` khi gọi `sendText` | Gửi đồng thời vào remote endpoint đang bận | Tìm mọi call site, kiểm tra one-writer invariant |
| `getBasicRemote().sendText` mất nhiều giây | Receiver chậm hoặc network nghẽn | Thread dump, send timeout, proxy/TCP stats |
| Heap tăng theo số WebSocket connections | Per-peer queue hoặc session/userProperties lớn | Heap dump, queue metric, retained graph |
| Async send trả ngay nhưng memory tiếp tục tăng | Outbound queue/outstanding buffering không giới hạn | SendHandler completion, queue bytes, executor queue |
| Message hiển thị trễ nhiều phút | Queue FIFO giữ dữ liệu cũ | Queue age, drop/coalesce policy |
| SendHandler callback báo lỗi | Socket đóng, network error hoặc timeout | Result exception, close code, proxy logs |
| Một peer chậm làm mọi peer chậm | Broadcast loop blocking hoặc global lock | Thread dump, flame graph, lock contention |
| Tăng maxMessageBuffer nhưng không cải thiện | Chỉnh incoming buffer thay vì outbound queue | Kiểm tra nơi dữ liệu thực sự tích lũy |
| WebSocket đóng dù vẫn có user online | Idle timeout, proxy timeout, send timeout hoặc lỗi transport | Phân biệt close reason, reverse proxy và heartbeat |
| Reconnect liên tục khi overload | Không có exponential backoff/jitter và replay limit | Client reconnect metric, auth/handshake rate |
| WAR redeploy xong còn thread cũ | Executor/broker subscription không shutdown | Thread dump, classloader leak logs |
| Mất business event sau khi drop | Dùng lossy policy cho luồng cần reliable | Sequence/ACK/replay và SLA |

## 19. Checklist thiết kế và vận hành

- [ ] Phân biệt WebSocket `Session` với HTTP `HttpSession` và vòng đời của từng loại.
- [ ] Hiểu container callback threading, không mặc định endpoint chạy trên một Java thread cố định.
- [ ] Shared mutable state được đồng bộ hoặc thiết kế immutable/message-passing.
- [ ] Không dùng chung endpoint instance làm singleton mà không bảo vệ state theo connection.
- [ ] Không gọi `BasicRemote.sendText` đồng thời trên cùng peer hoặc blocking trong broadcast loop.
- [ ] Mỗi connection có serialization boundary và tối đa một application data send outstanding.
- [ ] Dùng `SendHandler`/`Future` để biết completion và lỗi, không bỏ qua kết quả.
- [ ] Có giới hạn `maxMessageBytes`, `maxQueuedMessages` và `maxQueuedBytes`.
- [ ] Đã có budget tổng trên node và chính sách khi executor queue đầy.
- [ ] Có chính sách riêng cho lossless, lossy, coalesced và stale message.
- [ ] Không dùng hàng đợi RAM WebSocket làm durable event store.
- [ ] Có timeout cho async send; hiểu khác biệt với blocking/idle timeout.
- [ ] Không nhầm incoming text/binary buffer limit với outbound backpressure.
- [ ] Không tái sử dụng `ByteBuffer` async trước khi send completion.
- [ ] Có queue age, in-flight latency, send failure và slow-close metrics.
- [ ] Có reconnect backoff/jitter; nếu cần, ACK/idempotency/replay được định nghĩa.
- [ ] Khi cluster, mỗi node quản lý connection riêng và nhận event qua broker phù hợp.
- [ ] Auth/permission tại handshake/subscribe và giới hạn connection/rate.
- [ ] Executor, peer registry, broker subscription đều cleanup khi close/redeploy.
- [ ] Load test có client mạng yếu, disconnect giữa send, callback lỗi và race đa producer.
- [ ] Có runbook giảm publish rate, xử lý slow peer và giám sát heap/GC.

## Kết luận

Thread safety trong WebSocket không chỉ là lựa chọn `ConcurrentHashMap` hay thêm `synchronized`. Jakarta WebSocket quản lý các lệnh gọi container và state nội bộ của `Session`, nhưng **ứng dụng chịu trách nhiệm về state được chia sẻ, nguồn publish bất đồng bộ và thứ tự gửi lên một remote endpoint**. `RemoteEndpoint.Basic` có thể block hoặc ném `IllegalStateException` khi send chồng lấn; `RemoteEndpoint.Async` giúp tránh giữ producer thread nhưng chỉ hiệu quả khi completion được xử lý và outstanding sends được giới hạn.

Với bên nhận chậm, nguyên tắc quan trọng nhất là **không tạo hàng đợi vô hạn**. Mỗi peer cần byte/count/time budget, one-writer send queue, send timeout và chính sách rõ ràng khi quá tải: coalesce/drop cho dữ liệu có thể mất, disconnect/replay cho dữ liệu cần đủ sự kiện hoặc durable store/ACK cho dữ liệu quan trọng. Giám sát queue age, completion latency và heap thực sẽ chứng minh hệ thống có backpressure đúng, thay vì chỉ còn hoạt động được khi tất cả client đều nhanh.

## Tài liệu tham khảo

- [Apache Tomcat 11 — WebSocket How-To và cấu hình timeout/buffer](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — WebSocket API Javadocs](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/index.html)
- [Jakarta WebSocket API — Session](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/Session.html)
- [Jakarta WebSocket API — RemoteEndpoint.Basic](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/RemoteEndpoint.Basic.html)
- [Jakarta WebSocket API — RemoteEndpoint.Async](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/RemoteEndpoint.Async.html)
- [Jakarta WebSocket API — MessageHandler](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/MessageHandler.html)
- [Jakarta WebSocket API — Endpoint](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/Endpoint.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
