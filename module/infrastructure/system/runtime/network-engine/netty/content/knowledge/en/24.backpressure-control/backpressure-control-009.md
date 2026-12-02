# Xử lý bên nhận chậm mà không giữ buffer vô hạn trong Netty

## 1. Bài toán: một client chậm có thể kéo cả server xuống

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty, nắm `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, đồng thời quản lý `ByteBuf`, reference counting và backpressure. Tình huống thực tế rất phổ biến: server sản xuất dữ liệu nhanh, còn một số client nhận hoặc xử lý dữ liệu chậm.

Ví dụ server WebSocket phát sự kiện liên tục cho bảng điều khiển. Mỗi giây server tạo 4 MiB dữ liệu dành cho một client, nhưng đường mạng của client chỉ truyền được 1 MiB/giây. Nếu mọi message đều được giữ lại mà không giới hạn:

```text
Tốc độ phát sinh         : 4 MiB/giây
Tốc độ thoát ra mạng     : 1 MiB/giây
Tốc độ backlog tăng      : 3 MiB/giây
Sau khoảng 60 giây       : 180 MiB dữ liệu tích lũy cho một client
Nếu có 10 client tương tự: khoảng 1.800 MiB backlog, chưa tính overhead
```

Số liệu chỉ là ví dụ ước lượng trong điều kiện tốc độ ổn định; thực tế còn có overhead, các tầng buffer, mức nén, khung giao thức và chính sách điều tiết. Nhưng kết luận không đổi: **nếu tốc độ sản xuất lớn hơn tốc độ tiêu thụ trong thời gian đủ dài, một hàng đợi không giới hạn sẽ tăng không ngừng**.

Trong Netty, gọi `channel.writeAndFlush(msg)` không có nghĩa peer đã đọc message. Một `ChannelFuture` thành công thường phản ánh thao tác ghi đã hoàn thành theo ngữ nghĩa pipeline/transport của Netty, **không phải** xác nhận nghiệp vụ từ client. Dữ liệu có thể chờ trong queue của ứng dụng, handler mã hóa, `ChannelOutboundBuffer`, bộ đệm của TLS hoặc kernel TCP.

Sau bài này, người học có thể:

- Nhận diện slow receiver/slow consumer bằng các tín hiệu có sẵn trong Netty.
- Giới hạn lượng dữ liệu giữ tại **mọi điểm tạo hàng đợi**, thay vì tin rằng `isWritable()` tự ngăn ghi.
- Thiết kế chính sách **pause, reject, coalesce, drop hoặc disconnect** theo ngữ nghĩa message.
- Xây dựng sender WebSocket với queue có hạn mức, drain từng đợt, cleanup rõ ràng.
- Hiểu mối liên hệ giữa backpressure, `ByteBuf` ownership, `EventLoop`, TCP flow control và kiểm thử bằng `EmbeddedChannel`.

## 2. Bên nhận chậm là gì?

**Bên nhận chậm (slow receiver)** là peer mà tốc độ tiêu thụ dữ liệu nhỏ hơn tốc độ ứng dụng muốn gửi trong một khoảng thời gian đáng kể. Chậm có nhiều nguyên nhân:

| Nguyên nhân | Tín hiệu dễ thấy | Điều gì cần lưu ý? |
| --- | --- | --- |
| Mạng di động hoặc Wi-Fi yếu | TCP gửi chậm, pending outbound tăng | Không nhất thiết là lỗi của client |
| Client ngừng đọc socket | TCP receive window thu hẹp; Netty khó flush thêm | Kết nối TCP vẫn có thể báo active |
| Ứng dụng client xử lý dữ liệu chậm | ACK tầng ứng dụng trễ nhưng TCP có thể vẫn nhận bytes | `isWritable()` có thể vẫn là `true` |
| Server phát burst lớn | Outbound pending tăng đột ngột | Có thể là quá tải ngắn hạn, cần dung lượng burst hợp lý |
| Handler/`EventLoop` bị chặn | Nhiều channel cùng chậm, event-loop lag tăng | Vấn đề nằm ở server, không phải tất cả client |
| Proxy/load balancer hoặc TLS nghẽn | Latency tăng ở một tầng trung gian | Cần đo nhiều tầng |

**Phải phân biệt hai kiểu chậm:**

1. **Transport slow consumer:** bytes không thoát khỏi Netty/transport đủ nhanh. `Channel.isWritable()` và write completion latency là những tín hiệu hữu ích.
2. **Application slow consumer:** TCP đã nhận bytes, nhưng ứng dụng phía client chưa thực thi tác vụ hoặc chưa gửi ACK. Cần giao thức tầng ứng dụng có sequence number, ACK/window hoặc demand để quan sát và điều tiết.

Một kết nối TCP active, nhận heartbeat Ping/Pong tốt và vẫn `isWritable() == true` **không chứng minh** UI ở client đã xử lý xong dữ liệu nghiệp vụ.

## 3. Dữ liệu có thể tích lũy ở nhiều tầng

```mermaid
flowchart LR
    U["Publisher / Broker<br/>nguồn phát dữ liệu"] --> A["Queue / task executor<br/>của ứng dụng"]
    A --> B["Encoder / SSL / WS<br/>pipeline"]
    B --> C["ChannelOutboundBuffer<br/>Netty transport"]
    C --> D["Kernel TCP<br/>send buffer"]
    D --> E["Mạng"]
    E --> F["Kernel TCP<br/>receive buffer"]
    F --> G["Queue / logic<br/>ứng dụng client"]
    X["Budget, demand,<br/>giới hạn queue"] -.-> A
    Y["WriteBufferWaterMark,<br/>isWritable"] -.-> C
    Z["ACK / sequence / window<br/>tầng ứng dụng"] -.-> G
```

Chỉ quan sát `ChannelOutboundBuffer` là chưa đủ. Ví dụ, message có thể chưa được đưa vào `write()` vì nằm trong `ArrayDeque` của ứng dụng, trong queue của thread pool, hoặc trong các callback đã được xếp lịch bằng `eventLoop.execute(...)`.

| Nơi giữ dữ liệu | Ai quản lý | Đã được watermark Netty tính vào chưa? |
| --- | --- | --- |
| Broker hoặc upstream publisher | Dịch vụ phát dữ liệu | Chưa |
| Queue riêng của ứng dụng | Mã nghiệp vụ | Chưa |
| Các task chờ trên EventLoop | Scheduler/EventLoop | Thường chưa, nếu task chưa gọi write |
| Handler/encoder có giữ buffer riêng | Thành phần pipeline | Tùy vị trí và thời điểm, không nên giả định đã được tính |
| `ChannelOutboundBuffer` | Transport Netty | Có trong ước lượng pending bytes của nó |
| Kernel socket send buffer | Hệ điều hành | Không còn nhất thiết nằm trong pending Netty |
| Hàng đợi client sau khi TCP nhận | Ứng dụng phía nhận | Không thể suy ra từ pending Netty |

Vì vậy, giới hạn ở một tầng có thể cần thêm cơ chế ở các tầng trước đó. Nếu producer tiếp tục tạo vô hạn đối tượng chờ trên EventLoop, Netty vẫn có thể hết bộ nhớ dù transport watermark hoạt động chính xác.

## 4. Backpressure trong Netty: tín hiệu và giới hạn

Với một Channel thông thường, `WriteBufferWaterMark` đặt hai ngưỡng ước lượng pending bytes: **high** và **low**.

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Đặt trên các child Channel của server TCP.
bootstrap.childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
// LOW = 32 KiB, HIGH = 64 KiB, chỉ là ví dụ để học.
```

Thông thường, khi pending bytes **vượt HIGH**, Channel chuyển thành unwritable; khi pending giảm xuống **dưới LOW**, trạng thái có thể trở lại writable. Netty còn có thể dùng các cờ writability khác, nên việc chỉ giảm pending không luôn đủ để trở lại `true`.

```mermaid
stateDiagram-v2
    [*] --> WRITABLE
    WRITABLE --> UNWRITABLE: Pending vượt HIGH
    UNWRITABLE --> WRITABLE: Pending xuống dưới LOW<br/>và không còn cờ chặn khác
    WRITABLE --> WRITABLE: Pending vẫn trong vùng cho phép
    UNWRITABLE --> UNWRITABLE: Pending chưa xuống dưới LOW
```

Các API chính:

| API | Ý nghĩa thực hành |
| --- | --- |
| `channel.isWritable()` | Tín hiệu tổng hợp cho producer biết **có nên tiếp tục đưa thêm dữ liệu** vào outbound pipeline hay không |
| `channelWritabilityChanged(ctx)` | Event để producer tạm dừng hoặc được đánh thức khi tình trạng thay đổi |
| `channel.bytesBeforeUnwritable()` | Ước lượng khoảng cách đến ngưỡng không writable khi đang writable |
| `channel.bytesBeforeWritable()` | Ước lượng lượng pending cần giảm để hồi phục khi đang unwritable |
| `ChannelFuture` | Kết quả của thao tác write cụ thể; có thể gắn listener để ghi metric và xử lý lỗi |
| `channel.config().setAutoRead(false)` | Ngừng đọc tự động từ inbound socket; hữu ích với một số request-response flow, không trực tiếp chặn server push |

**Watermark không phải giới hạn cứng.** Khi `channel.isWritable() == false`, một ứng dụng vẫn có thể gọi `write()`. Nếu nó bỏ qua tín hiệu và tiếp tục ghi, pending bytes vẫn có thể tăng. Hơn nữa, một message riêng lẻ lớn có thể làm pending vượt HIGH nhiều lần trong một lượt ghi.

Với server push, `setAutoRead(false)` **không dừng** scheduler, Kafka consumer, callback futures hay event broker đang sinh dữ liệu gửi cho client. Phải áp dụng backpressure trực tiếp tại nguồn phát hoặc hàng đợi nhận message từ nguồn ấy.

## 5. Thiết lập ngân sách bộ nhớ, không chỉ một watermark

Để tránh giữ buffer vô hạn, cần phát biểu rõ các bất biến của hệ thống. Ví dụ cho một kết nối WebSocket:

```text
MAX_MESSAGE_BYTES      = 64 KiB    (giới hạn một message)
MAX_APP_QUEUE_BYTES    = 256 KiB   (message còn ở queue ứng dụng)
MAX_APP_QUEUE_MESSAGES = 128       (giới hạn số phần tử)
WRITE_LOW_WATERMARK    = 32 KiB    (tín hiệu Netty)
WRITE_HIGH_WATERMARK   = 64 KiB    (tín hiệu Netty)
MAX_UNWRITABLE_TIME    = 30 giây   (ngưỡng vận hành minh họa)
GLOBAL_QUEUE_BUDGET    = theo khả năng mỗi node
```

**Ý nghĩa:**

- `MAX_MESSAGE_BYTES` ngăn một message cực lớn chiếm gần hết ngân sách hoặc vượt qua watermark trong một lần.
- `MAX_APP_QUEUE_BYTES` giới hạn lượng payload chờ trước khi gọi `write`, còn `MAX_APP_QUEUE_MESSAGES` ngăn hàng triệu message nhỏ làm tăng overhead đối tượng.
- `WRITE_HIGH_WATERMARK` là tín hiệu để ngừng drain, không phải một heap cap tuyệt đối.
- `MAX_UNWRITABLE_TIME` giúp xử lý những kết nối liên tục không tiến triển, nhưng không nên dùng một lần mất writability ngắn làm lý do ngắt ngay.
- `GLOBAL_QUEUE_BUDGET` ngăn hàng nghìn queue “đều dưới giới hạn riêng” cộng lại gây quá tải cả node.

Ví dụ 20.000 client, mỗi client có queue tối đa 256 KiB: ngân sách tối đa riêng cho payload queue đã xấp xỉ **4,9 GiB**, chưa tính đối tượng Java, Netty outbound, TLS và các bộ nhớ khác. Vì vậy **budget per-client và budget toàn server phải được thiết kế cùng nhau**.

Một cách tính ngân sách thực tế:

```text
Khả năng giữ payload toàn node
  ≤ min(globalBudget, tổng các quota kết nối được phép)

Tổng tiêu thụ bộ nhớ thật
  = queue ứng dụng
  + buffer Netty/TLS/HTTP hoặc WebSocket
  + tác vụ chờ, object overhead, allocator
  + các thành phần khác của process
```

Nếu nhiều tenant dùng chung dịch vụ, có thể thêm quota per-tenant để tránh một nhóm khách hàng hoặc một room chat tạo quá nhiều backlog.

## 6. Chọn chính sách khi hàng đợi đầy theo ngữ nghĩa dữ liệu

Không có một chính sách phù hợp cho mọi message. Trước khi viết code, phải quyết định **được phép đánh mất thông điệp nào**:

| Dữ liệu | Chính sách khi client chậm | Điều kiện áp dụng |
| --- | --- | --- |
| Giá mới nhất / trạng thái sensor / vị trí con trỏ | **Coalesce**: thay bản cũ bằng bản mới cùng key | Dữ liệu cũ không còn giá trị độc lập |
| Tiến độ cập nhật UI | **Drop old / giữ snapshot mới** | Client được quyền đồng bộ lại snapshot |
| Sự kiện giao dịch, thay đổi số dư | **Pause nguồn phát, lưu bền vững, ACK và replay** | Không được âm thầm mất event |
| Tin nhắn chat có lịch sử | **Giới hạn in-flight + sequence + lấy bù từ kho** | Cần xác định thứ tự, trùng lặp và khả năng phục hồi |
| Telemetry có thể lấy mẫu | **Drop/sample có đo lường** | Có chính sách cho dữ liệu không bắt buộc |
| RPC request/response | **Reject/timeout sớm**, giới hạn số request đang chờ | Bên gọi có cách xử lý lỗi rõ ràng |
| Client chậm kéo dài không khắc phục | **Disconnect** có giới hạn thời gian | Có cơ chế reconnect/resync phù hợp |

Với dữ liệu cần bảo đảm, **đừng tự động drop message chỉ vì queue đầy**. Có thể trả `OVERLOADED` cho producer, giảm demand từ message broker, lưu event vào nguồn bền vững rồi cho client lấy lại theo offset hoặc đóng phiên và yêu cầu đồng bộ lại.

Với thông tin chỉ có giá trị mới nhất, coalescing giúp tránh gửi hàng trăm trạng thái trung gian đã lỗi thời. Nhưng phải làm rõ logic client: nó có nhận snapshot hay delta? Nếu một delta phụ thuộc delta trước, drop sẽ làm client mất trạng thái nhất quán.

## 7. Kiến trúc gửi dữ liệu có giới hạn

Một sender dành cho server push cần hai ranh giới rõ ràng:

1. **Admission:** kiểm tra message size, số phần tử queue, số byte queue và hạn mức toàn node trước khi nhận thêm.
2. **Drain:** chỉ lấy một lượng giới hạn khi Channel writable; gửi theo batch để nhường thời gian cho những Channel khác cùng EventLoop.

```mermaid
flowchart TD
    P["Producer muốn gửi message"] --> A{"Có quota byte/message,<br/>global budget?"}
    A -->|Không| R["Trả reject / coalesce / drop<br/>theo chính sách nghiệp vụ"]
    A -->|Có| Q["Đưa vào bounded queue"]
    Q --> W{"Channel.isWritable()?"}
    W -->|Không| H["Đợi writability event<br/>và áp dụng slow-client deadline"]
    W -->|Có| B["Drain batch giới hạn<br/>byte và số message"]
    B --> F["ctx.write... / ctx.flush"]
    F --> C{"Còn message?"}
    C -->|Có, writable| W
    C -->|Không| D["Chờ message mới"]
    H -->|Writability phục hồi| W
    H -->|Quá deadline| X["Đóng phiên, dọn queue,<br/>resync theo protocol"]
```

**Nhường EventLoop:** dù `isWritable()` vẫn là `true`, không nên drain một queue rất lớn trong một callback duy nhất. Giới hạn số frame/byte mỗi lượt, sau đó xếp công việc tiếp vào EventLoop để các Channel khác có cơ hội xử lý I/O.

## 8. Ví dụ Netty: WebSocket sender với queue có hạn mức

Ví dụ sau sử dụng Netty 4.1, các `TextWebSocketFrame` chứa JSON hoặc chuỗi UTF-8 đã hoàn chỉnh, chỉ gửi **sau khi WebSocket handshake đã thành công**. Đây là sender cho thông điệp có thể bị từ chối; caller quyết định có retry, coalesce, lưu bền vững hay đóng client.

Để đơn giản hóa ownership, queue lưu `byte[]` độc lập; chỉ tạo `ByteBuf` tại lúc thực sự đưa message vào pipeline. State của sender thuộc **một Channel và một EventLoop**, không dùng `@Sharable`.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;

public final class BoundedWsSender extends ChannelDuplexHandler {

    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final long MAX_QUEUE_BYTES = 256L * 1024;
    private static final int MAX_QUEUE_MESSAGES = 128;

    private static final int MAX_BATCH_BYTES = 64 * 1024;
    private static final int MAX_BATCH_MESSAGES = 16;

    private final ArrayDeque<byte[]> queue = new ArrayDeque<>();
    private ChannelHandlerContext ctx;
    private long queuedBytes;
    private boolean drainScheduled;
    private boolean closed;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Chỉ gọi trên EventLoop của Channel và sau WebSocket handshake.
    // false nghĩa là từ chối nhận thêm; caller phải xử lý.
    public boolean offerText(String text) {
        requireEventLoop();

        if (closed || !ctx.channel().isActive()) {
            return false;
        }

        // Sàng lọc chiều dài trước khi tạo mảng UTF-8 lớn.
        if (text.length() > MAX_MESSAGE_BYTES) {
            return false;
        }
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_MESSAGE_BYTES
                || queue.size() >= MAX_QUEUE_MESSAGES
                || queuedBytes > MAX_QUEUE_BYTES - bytes.length) {
            return false;
        }

        queue.addLast(bytes);
        queuedBytes += bytes.length;
        scheduleDrain();
        return true;
    }

    private void scheduleDrain() {
        if (!closed && !drainScheduled && !queue.isEmpty()
                && ctx.channel().isWritable()) {
            drainScheduled = true;
            ctx.executor().execute(this::drain);
        }
    }

    private void drain() {
        drainScheduled = false;
        if (closed || !ctx.channel().isActive()) {
            discardPending();
            return;
        }

        int count = 0;
        int batchBytes = 0;

        while (ctx.channel().isWritable() && !queue.isEmpty()
                && count < MAX_BATCH_MESSAGES) {
            byte[] next = queue.peekFirst();
            if (count > 0 && batchBytes + next.length > MAX_BATCH_BYTES) {
                break;
            }

            queue.removeFirst();
            queuedBytes -= next.length;
            count++;
            batchBytes += next.length;

            // ctx.write chuyển quyền sở hữu frame sang outbound pipeline.
            // Không release frame tại đây hoặc trong listener thành công.
            ctx.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(next)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        if (count > 0) {
            ctx.flush();  // Flush cả batch.
        }

        // Nếu vẫn writable, xử lý phần còn lại ở một lượt EventLoop khác.
        // Nếu unwritable, đợi channelWritabilityChanged.
        scheduleDrain();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            scheduleDrain();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        discardPending();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        discardPending();
        this.ctx = null;
        super.handlerRemoved(ctx);
    }

    private void discardPending() {
        closed = true;
        queue.clear();    // Queue chỉ giữ byte[], không giữ ByteBuf ref.
        queuedBytes = 0;
    }

    private void requireEventLoop() {
        if (ctx == null || !ctx.executor().inEventLoop()) {
            throw new IllegalStateException("Use Channel EventLoop only");
        }
    }
}
```

### 8.1. Những quyết định quan trọng trong đoạn code

- **Queue có hai quota:** số byte và số message. Dù payload nhỏ, mỗi message vẫn có overhead; nếu chỉ giới hạn byte có thể giữ rất nhiều message rỗng.
- **Giới hạn kích thước từng message:** một message 2 MiB bị từ chối từ đầu, không đẩy một burst bất thường vào Netty.
- **Không drain khi unwritable:** `scheduleDrain()` chỉ xếp task khi Channel có tín hiệu writable. Nếu ở giữa batch Netty vượt watermark, vòng lặp dừng trước message tiếp theo.
- **Batch có giới hạn:** tối đa 16 frame và 64 KiB mỗi lượt trong tình huống thông thường, rồi nhường EventLoop. Các con số chỉ để minh họa.
- **Chỉ tạo `ByteBuf` khi write:** nếu queue bị dọn do đóng Channel, không cần gọi `release()` trên các `byte[]`. Những frame đã write thuộc pipeline.
- **Đã đưa vào Netty thì Netty phụ trách write:** đừng gọi `frame.release()` sau `ctx.write(...)`. Listener `CLOSE_ON_FAILURE` đóng Channel khi write thất bại; `channelInactive` sẽ dọn dữ liệu chưa được nhận vào pipeline.
- **Mỗi Channel một instance:** các trường `queue`, `ctx` và `drainScheduled` thuộc trạng thái của một kết nối.

Đây là mẫu dạy cách tổ chức bộ nhớ có giới hạn, **chưa phải thư viện sender production**. Cần bổ sung chính sách global quota, metric, phân quyền, đóng peer chậm và xử lý executor từ chối task khi shutdown. Trong phần `drain()`, nếu ứng dụng dùng codec khác, cần tạo loại message đúng với outbound pipeline.

Một điểm tinh tế: `queue` chỉ đếm message **chưa giao** cho `ctx.write()`. Sau khi gọi `write()`, message chuyển vào outbound pipeline và không còn bị tính vào `queuedBytes`. Vì vậy tổng bộ nhớ có thể lớn hơn 256 KiB; phải phối hợp với watermark và ngân sách tầng khác. Không nên mô tả `MAX_QUEUE_BYTES` là giới hạn tuyệt đối của bộ nhớ cho Channel.

### 8.2. Tích hợp vào pipeline WSS

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

public final class WssInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext tlsContext;

    public WssInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        BoundedWsSender sender = new BoundedWsSender();

        ch.pipeline()
                .addLast("tls", tlsContext.newHandler(ch.alloc()))
                .addLast("http", new HttpServerCodec())
                .addLast("aggregate", new HttpObjectAggregator(65536))
                .addLast("ws", new WebSocketServerProtocolHandler("/ws"))
                .addLast("boundedSender", sender);

        // Handler nghiệp vụ thực tế được thêm sau boundedSender.
        // Chỉ bắt đầu gọi sender.offerText(...) sau WS HandshakeComplete.
    }
}
```

Khi một handler đứng sau sender gọi `ctx.write(...)`, outbound message đi qua các handler ở phía trước và được WebSocket encoder, TLS handler xử lý theo vị trí pipeline. Cần xác minh thứ tự thực tế của codec và protocol handler trong ứng dụng.

Nếu publisher chạy ở thread khác, **không gửi hàng triệu task** kiểu:

```java
// SAI nếu upstream có thể tạo số lượng task không giới hạn:
channel.eventLoop().execute(() -> sender.offerText(payload));
```

Ngay cả khi `offerText()` có quota, hàng triệu callback có thể đã nằm trong task queue của EventLoop trước khi quota được kiểm tra. Phải kiểm tra và giới hạn **trước khi chuyển thread**, dùng bounded mailbox, demand hoặc cơ chế token/quota đồng bộ. Sau khi được nhận, chỉ một số task có giới hạn mới chuyển dữ liệu vào EventLoop.

## 9. Bên nhận chậm lâu: nên chờ hay ngắt?

Một client có thể chậm trong vài giây rồi phục hồi; đóng ngay khi vừa unwritable dễ làm phiên bị dao động. Ngược lại, giữ vô hạn một client không có tiến triển làm tăng tài nguyên phiên và backlog.

Một chính sách có thể dùng:

1. Khi chuyển sang **unwritable**, ghi thời điểm bắt đầu và ngừng drain.
2. Nếu trạng thái tự hồi phục trong khoảng cho phép, tiếp tục từng batch và xóa dấu thời gian cũ.
3. Nếu **unwritable liên tục quá deadline**, ngừng chấp nhận message mới và đóng phiên theo chính sách của giao thức.
4. Sau đóng, dọn queue ứng dụng, hủy timer, cập nhật metric; đối với sự kiện bền vững, client cần reconnect và replay từ offset đã ACK.

Có thể đặt một nhiệm vụ giám sát định kỳ trên EventLoop:

```java
// Mẫu logic, đặt trong handler quản lý trạng thái của một Channel.
long unwritableSinceNanos = -1;

void onWritability(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        unwritableSinceNanos = -1; // Kênh đã hồi phục.
    } else if (unwritableSinceNanos < 0) {
        unwritableSinceNanos = System.nanoTime();
    }
}

void checkSlowReceiver(ChannelHandlerContext ctx) {
    if (unwritableSinceNanos >= 0
            && !ctx.channel().isWritable()
            && System.nanoTime() - unwritableSinceNanos
               >= java.util.concurrent.TimeUnit.SECONDS.toNanos(30)) {
        ctx.close(); // Đóng theo policy; cleanup ở channelInactive.
    }
}
```

Đây là hai phương thức minh họa ý tưởng, không phải toàn bộ handler. Khi dùng thật, phải gọi `onWritability()` từ `channelWritabilityChanged()`, đặt timer gọi `checkSlowReceiver()`, và hủy timer trong `channelInactive()`/`handlerRemoved()`. Một cách khác là lên lịch kiểm tra **một lần cho mỗi lần chuyển sang unwritable**, kèm mã thế hệ để tránh timer cũ đóng nhầm phiên đã phục hồi.

Đừng đọc thời điểm và trạng thái từ thread khác mà không có đồng bộ; nên giữ state trên EventLoop của Channel. Có thể dùng thời gian đơn điệu `System.nanoTime()` để đo khoảng thời gian, không so chênh lệch dựa vào đồng hồ wall-clock.

### 9.1. Khi nào nên đóng WebSocket đúng giao thức?

Nếu phiên WSS còn hoạt động, ứng dụng có thể gửi `CloseWebSocketFrame` với status phù hợp chính sách (chẳng hạn mã 1013, *Try Again Later*, nếu thực sự phản ánh tình trạng tạm thời), rồi đóng sau deadline. Nhưng **nếu outbound đã tắc kéo dài**, Close frame cũng có thể mắc trong hàng đợi; phải có thời hạn đóng transport để tránh chờ vô hạn.

Không được gửi mã close tùy ý hoặc coi việc ghi Close frame thành công là client đã nhận và xử lý lý do. Với TCP thuần, việc đóng kênh cần tương thích protocol của ứng dụng. Với TLS, kết nối qua `SslHandler` còn có cơ chế `close_notify` và timeout đóng riêng.

## 10. Khi cần bảo đảm không mất message: điều tiết từ upstream

Queue có hạn mức sẽ **từ chối** khi đầy. Với message quan trọng, cách đúng là dừng sinh thêm dữ liệu hoặc dùng nơi lưu bền vững. Ví dụ service nhận event từ broker và gửi tới WebSocket client:

```text
Message broker / event log có offset
            |
            v
Subscription có demand / in-flight window giới hạn
            |
            v
Bounded queue của từng client
            |
            v
Netty write + transport feedback
            |
            v
Client gửi ACK(sequenceId)
            |
            +--> Chỉ sau ACK mới xác nhận tiến độ tiêu thụ ở tầng ứng dụng
```

Nếu client chưa ACK được message theo cửa sổ cho phép, ngừng tăng demand. Nếu client disconnect, có thể khôi phục từ offset đã xác nhận. Cơ chế này phải xử lý:

- **At-least-once:** replay có thể tạo bản sao, nên client phải xử lý idempotency hoặc duplicate detection.
- **Thứ tự:** bảo đảm sequence theo stream/partition cần thiết.
- **Cấp lại tài nguyên:** đóng session không đồng nghĩa event đã được xử lý; tài liệu phải định nghĩa rõ khi nào message được coi là hoàn thành.
- **Chính sách TTL:** message cũ quá hạn có thể cần thông báo thất bại thay vì gửi muộn.

Nếu nguồn phát nằm ngoài quyền kiểm soát (ví dụ broadcast live từ thiết bị không thể pause), phải quyết định có chuyển sang snapshot/coalescing, giảm chất lượng, drop có đo lường hay disconnect client. Không thể đồng thời giữ **mọi** message, **không giới hạn bộ nhớ** và phục vụ peer **chậm vô hạn**.

### 10.1. Bên nhận đã đọc TCP nhưng xử lý ứng dụng chậm

TCP ACK xác nhận tiếp nhận ở tầng transport, không phải business ACK. Vì vậy `Channel.isWritable()` có thể ổn định trong khi client mất vài phút để lưu dữ liệu.

Để điều tiết tốc độ nghiệp vụ, ứng dụng có thể dùng:

```json
{"type":"event","sequence":42,"payload":{"status":"running"}}
```

và:

```json
{"type":"ack","sequence":42}
```

Server giới hạn số lượng event chưa được ACK trên mỗi session. Nếu client không ACK đúng thời hạn, server tạm dừng, gửi thông báo phù hợp hoặc đóng và yêu cầu resync. Đây là cơ chế ở tầng ứng dụng, **khác** với Netty write future và TCP flow control.

## 11. ByteBuf, reference counting và cleanup khi bị overload

Một sender có thể dùng nhiều kiểu dữ liệu:

| Dữ liệu giữ trong queue | Trách nhiệm cleanup |
| --- | --- |
| `String` hoặc `byte[]` độc lập | Gỡ tham chiếu khi loại bỏ; GC sẽ thu hồi |
| `ByteBuf` có ownership riêng | Phải `release()` đúng một lần cho mỗi reference mà queue còn sở hữu |
| `WebSocketFrame` giữ để gửi sau | Cần giữ reference hợp lệ; release nếu drop/cancel/close trước khi write |
| Message đã được `ctx.write(...)` tiếp quản | Không release thêm ở caller; pipeline quản lý completion/failure |
| Buffer đã được `retain()` để xử lý bất đồng bộ | Phải release ở nhánh success, error, cancel và shutdown phù hợp |

Ví dụ với một queue giữ `ByteBuf`:

```java
// Queue đã nhận ownership của các buffer, nhưng CHƯA write.
ByteBuf item;
while ((item = pendingBuffers.poll()) != null) {
    item.release();
}
```

Khi buffer đã chuyển sang `ctx.write(item)`, phải **xóa nó khỏi queue của ứng dụng** và không release reference đó lần nữa trong cleanup. Điều này yêu cầu tổ chức mã sao cho một entry không thể vừa bị drain vừa bị cleanup đồng thời; giữ mọi thao tác queue trên một EventLoop là cách đơn giản để đạt bất biến.

Với `SimpleChannelInboundHandler<ByteBuf>` mặc định, inbound frame được auto-release sau `channelRead0()`. Khi chuyển chính buffer inbound sang outbound:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    // Cấp reference riêng trước khi lớp cha auto-release inbound.
    ctx.writeAndFlush(inbound.retain())
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

Nếu cần giữ frame này trong queue trước khi ghi, phải `retain()` đúng thời điểm và `release()` ở mọi nhánh không chuyển giao. Không lưu buffer borrowed hoặc view `duplicate()` mà không tăng reference count rồi sử dụng sau callback; nó có thể đã bị giải phóng.

## 12. Tránh starvation và bảo vệ nhiều Channel cùng lúc

Backpressure là một phần của kiểm soát công bằng trên EventLoop. Một kết nối có thể có queue chờ vừa dưới watermark, nhưng nếu handler xử lý hàng triệu message trong cùng callback thì các kết nối khác vẫn bị ảnh hưởng.

Các biện pháp:

1. **Drain có quota theo lượt:** giới hạn frame, byte và thời gian xử lý mỗi lượt; ở ví dụ mục 8, một lượt có tối đa 16 message.
2. **Không blocking:** tuyệt đối tránh `sleep`, chờ `Future.sync()`, file I/O hoặc gọi database blocking trong callback EventLoop.
3. **Hạn mức per-client:** mỗi Channel có queue riêng; client chậm không chiếm vô hạn.
4. **Hạn mức global/per-tenant:** tổng payload, số channel unwritable và số pending task phải có ngưỡng hành động.
5. **Bảo vệ producer:** quota cần được áp dụng trước khi tạo một lượng lớn task gửi trên EventLoop; nếu thread khác sản xuất nhanh, dùng giao thức demand/bounded mailbox.
6. **Phân biệt ưu tiên:** không để hàng đợi bulk data làm lỡ deadline của thông điệp điều khiển, heartbeat hoặc thao tác đóng; chính sách phải tôn trọng tính đúng đắn của giao thức.

Với fan-out, cần tránh **một Channel chậm giữ shared reference tới payload lớn mãi**. Dù `retainedDuplicate()` tiết kiệm copy, buffer nền sẽ còn sống đến khi reference cuối được release. Có thể cần snapshot theo nội dung nhỏ, TTL, hoặc trả payload về kho để replay thay vì giữ vô hạn trong các queue.

## 13. Phối hợp TLS, WebSocket, HTTP/2 và TCP

Backpressure có cùng mục tiêu nhưng tín hiệu ở mỗi tầng khác nhau:

| Tầng | Điều cần quan tâm |
| --- | --- |
| TCP | Hệ điều hành quản lý send/receive windows; việc peer không đọc có thể hạn chế tốc độ đẩy dữ liệu |
| Netty Channel | `ChannelOutboundBuffer`, writability, write completion và các queue do handler giữ |
| TLS | `SslHandler` tạo TLS records, có trạng thái và buffer riêng; heartbeat/close cần deadline |
| WebSocket | Frame control, phân mảnh và lifetime `ByteBuf`; client chậm có thể làm frame chờ lâu |
| HTTP/2 | Flow-control window ở cả connection và từng stream; HTTP/2 stream có thể bị chặn dù TCP Channel vẫn writable |
| Broker / reactive stream | Demand, số message đang in-flight, acknowledgement và retry |

Với HTTP/2, **`channel.isWritable()` không thay thế flow control per-stream**. Với WebSocket dùng TLS, data frame có thể trải qua WebSocket encoder và `SslHandler` trước transport; memory tại mỗi tầng cần được đánh giá khi đặt quota.

Một số ứng dụng muốn “tắt đọc để khỏi quá tải outbound”. Điều đó có thể giúp một luồng request-response theo TCP, nhưng với WSS cần thận trọng: ngừng đọc kéo dài có thể khiến server không xử lý Ping/Pong, Close hay thông điệp điều khiển, gây timeout. Khi nguồn gửi là broker, điều tiết upstream thường thích hợp hơn.

## 14. Kiểm thử với EmbeddedChannel và socket thật

`EmbeddedChannel` giúp kiểm tra logic bounded queue, chu kỳ `channelWritabilityChanged`, ownership và cleanup. Nó **không mô phỏng đầy đủ** kernel TCP send buffer, congestion control hoặc hành vi client chậm qua mạng thực. Vì vậy cần cả unit test và integration test với socket hoặc network emulation.

### 14.1. Kiểm thử quota của queue

Ví dụ JUnit 5, giả định class `BoundedWsSender` ở mục 8:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SlowConsumerTest {

    @Test
    void fullQueueRejectsUntilChannelBecomesWritable() {
        BoundedWsSender sender = new BoundedWsSender();
        EmbeddedChannel ch = new EmbeddedChannel(sender);

        // Làm Channel unwritable bằng một write chưa flush.
        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(32, 64));
        ByteBuf blocker = Unpooled.buffer(1024).writeZero(1024);
        ch.write(blocker);
        assertFalse(ch.isWritable());

        for (int i = 0; i < 128; i++) {
            assertTrue(sender.offerText("message-" + i));
        }
        assertFalse(sender.offerText("overflow"));

        // Flush blocker, đọc outbound và giải phóng buffer test sở hữu.
        ch.flush();
        ByteBuf flushed = ch.readOutbound();
        assertNotNull(flushed);
        flushed.release();

        // Sender được đánh thức khi Channel trở lại writable.
        ch.runPendingTasks();
        int count = 0;
        TextWebSocketFrame frame;
        while ((frame = ch.readOutbound()) != null) {
            count++;
            frame.release();
        }
        assertEquals(128, count);
        ch.finishAndReleaseAll();
    }
}
```

Tùy phiên bản Netty, việc xử lý các task đã được xếp lịch trong `EmbeddedChannel` có thể cần gọi `runPendingTasks()` thêm tại các điểm thích hợp để drain các batch liên tiếp. Bài test cố tình sử dụng 128 message nhỏ, mỗi message ước tính ít hơn 64 KiB, nên chạm **giới hạn số phần tử** trước giới hạn byte của queue.

Mô hình kiểm thử này chỉ chạy qua handler trong EmbeddedChannel, không chạy WebSocket handshake hay TLS thật. Outbound `TextWebSocketFrame` đọc ra từ test phải được `release()` để tránh rò buffer.

### 14.2. Ma trận tình huống kiểm tra

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Producer gửi trong mức quota, channel writable | Message được drain theo batch và ghi đúng thứ tự |
| Channel unwritable | Sender không drain thêm; queue không vượt hạn mức |
| Hàng đợi đủ byte nhưng đầy phần tử | Message mới bị từ chối |
| Hàng đợi đủ phần tử nhưng đầy byte | Message mới bị từ chối |
| Một message vượt MAX_MESSAGE_BYTES | Từ chối trước khi enqueue |
| Writability phục hồi | Sender tiếp tục drain ở lượt EventLoop sau |
| Channel đóng khi queue còn dữ liệu | Cleanup mọi phần tử chưa chuyển giao |
| Write lỗi | Future báo thất bại; Channel đóng theo policy |
| Sender bị tháo khỏi pipeline | Không để task đã xếp lịch dùng ctx không còn hợp lệ |
| Producer ngoài EventLoop phát burst lớn | Bounded mailbox/admission ngăn task queue tăng vô hạn |
| Client không ACK nghiệp vụ dù TCP vẫn gửi được | App-level in-flight window chặn phát mới |
| Nhiều slow client đồng thời | Per-client và global budget đều được tôn trọng |

Ngoài unit test, nên có integration test: cho một client TCP kết nối nhưng đọc rất chậm hoặc tạm ngừng đọc. Quan sát `isWritable()`, thời gian unwritable, queue usage, write latency và khả năng phục hồi khi client đọc lại. Dùng network emulation hoặc socket buffer phù hợp; không dùng `Thread.sleep()` trong EventLoop để mô phỏng mạng yếu vì đó là lỗi blocking trên server.

### 14.3. Bài toán của các task đã được lên lịch

Nếu producer dùng `eventLoop.execute(...)`, kiểm thử chỉ quota ở `offerText()` chưa đủ: có thể hàng nghìn task đang đợi trước khi một task nào kịp gọi `offerText()`. Trong integration test hoặc load test, hãy đo cả kích thước queue của executor, độ trễ giữa lúc publish và lúc admission, đồng thời xác nhận nguồn phát sẽ dừng/từ chối trước khi xếp thêm task.

## 15. Quan sát và vận hành trong production

Chỉ log một dòng “client slow” là chưa đủ. Một bảng chỉ số phù hợp:

| Chỉ số | Ý nghĩa vận hành |
| --- | --- |
| `channel_unwritable_current` | Số Channel đang chịu outbound pressure |
| `channel_unwritable_duration_seconds` | Histogram khoảng thời gian bị chặn |
| `app_pending_messages` | Tổng phần tử trong bounded queues |
| `app_pending_bytes` | Tổng payload chờ ở application level |
| `messages_rejected_total{reason}` | Nguồn phát bị từ chối do quota/overload |
| `messages_coalesced_total`, `messages_dropped_total` | Mức độ dữ liệu bị gộp/bỏ theo policy |
| `slow_receiver_disconnect_total` | Số kết nối đóng do chậm kéo dài |
| `write_completion_latency_seconds` | Độ trễ write do Netty ghi nhận |
| `event_loop_lag_seconds` | Phát hiện nghẽn EventLoop và starvation |
| `application_ack_lag_seconds` | Độ trễ bên nhận xử lý ở tầng nghiệp vụ |
| JVM direct memory, pooled allocator metrics | Quan sát áp lực bộ nhớ và leak |

Nên phân loại theo dịch vụ, cluster, phiên bản client hoặc khu vực mạng với cardinality phù hợp. Tránh dùng nguyên `connectionId`, IP riêng hoặc user ID làm nhãn Prometheus có cardinality quá lớn. Khi cần điều tra từng Channel, có thể liên kết một ID đã được kiểm soát trong log tracing.

**Phân tích kết hợp:** nếu nhiều Channel unwritable nhưng event-loop lag thấp, vấn đề có thể ở mạng/client. Nếu hầu hết Channel đồng thời chậm và event-loop lag tăng, hãy kiểm tra handler blocking, downstream TLS, producer burst hoặc tài nguyên server trước khi đóng hàng loạt client.

Khi vận hành thực tế, cần có dashboard và cảnh báo cho **tổng queue bytes, số lượng slow consumers, thời gian pending và tỷ lệ disconnect**, bên cạnh số request/giây. Nếu mọi queue còn dưới giới hạn riêng nhưng tổng node vượt ngân sách, chính sách global admission phải bắt đầu từ chối hoặc shed load.

## 16. Các sai lầm cần tránh

| Sai lầm | Vì sao nguy hiểm? | Cách xử lý |
| --- | --- | --- |
| Gọi `writeAndFlush()` liên tục dù `isWritable() == false` | Netty có thể tiếp tục giữ pending data | Tôn trọng writability, giới hạn nguồn phát |
| Coi high watermark là hard cap | Một message lớn hoặc nhiều write tiếp theo vẫn làm buffer tăng | Per-message limit và bounded queue |
| Chỉ giới hạn queue ứng dụng, bỏ qua task queue | Task chờ trên EventLoop có thể tăng vô hạn | Admission trước khi schedule |
| Chỉ giới hạn per-client | Hàng nghìn client cộng dồn vượt RAM | Global/per-tenant budget |
| Bỏ mọi event khi queue đầy | Làm mất dữ liệu giao dịch hoặc phá thứ tự delta | Dựa vào ngữ nghĩa và khả năng replay |
| Retain `ByteBuf` trong queue mà không release khi drop | Leak pooled/direct memory | Quy tắc ownership rõ ràng |
| Ghi rồi tự release cùng frame | Double-release hoặc hỏng dữ liệu outbound | Sau write, chuyển quyền cho pipeline |
| Drain queue đến hết trong một callback | EventLoop bị độc chiếm, các Channel khác chậm theo | Batch theo số frame/byte và nhường scheduler |
| Tắt `AUTO_READ` để điều tiết mọi server push | Broker/scheduler vẫn phát; có thể ảnh hưởng control frame | Backpressure upstream có giới hạn |
| Đồng nhất write-future success với client đã xử lý | Phá bảo đảm delivery | App-level ACK/sequence |
| Đóng ngay lần đầu unwritable | Kết nối bị churn do burst tạm thời | Thời hạn và tín hiệu tiến triển |
| Chỉ dùng EmbeddedChannel để kết luận về mạng thật | Không có TCP congestion thực | Bổ sung integration/network tests |

## 17. Bài thực hành: hệ thống thông báo real-time

**Bối cảnh:** server Netty gửi thông báo trạng thái tác vụ cho hàng chục nghìn client WSS. Một số client đọc chậm, một số chuyển app sang background, một số mất mạng trong vài phút.

Thiết kế theo các bước:

1. Cấu hình `WriteBufferWaterMark` và ghi metric lúc chuyển writable/unwritable.
2. Mỗi client có một `BoundedWsSender`, giới hạn cả bytes và message count.
3. Trạng thái tiến độ chỉ cần phiên bản mới nhất: bổ sung coalescing theo `taskId` thay vì xếp mọi snapshot cũ.
4. Các thông báo cần bền vững (ví dụ “tác vụ hoàn tất”) được ghi vào event store với sequence number; khi reconnect, client gửi offset đã ACK để đồng bộ lại.
5. Khi client unwritable quá hạn, ngừng gửi business messages và đóng session theo deadline.
6. Kiểm thử ít nhất ba loại client: nhanh, chậm ngắn hạn rồi hồi phục, và chậm liên tục.
7. Quan sát tổng queue bytes, số message bị coalesce/drop, thời gian unwritable và hiệu ứng tới độ trễ của các client khỏe mạnh.

### Câu hỏi tự đánh giá

1. Vì sao `isWritable()` trở lại `true` chưa chứng minh client đã xử lý mọi message?
2. Vì sao giới hạn 256 KiB per-client vẫn có thể khiến node hết RAM khi có rất nhiều kết nối?
3. Khi queue chứa `ByteBuf` chưa write, ai phải `release()` nếu client đóng?
4. Với một stream delta có thứ tự, vì sao không được xóa delta cũ tùy ý?
5. Một publisher liên tục gọi `eventLoop.execute(...)` rồi kiểm tra quota trong callback có vấn đề gì?
6. Khi nào coalescing tốt hơn disconnect, và khi nào cần ACK/replay?
7. Tại sao nên giới hạn số message trong một đợt drain ngay cả khi Channel vẫn writable?

**Đáp án gợi ý:** (1) `isWritable()` chỉ nói về khả năng ghi của transport/pipeline; (2) tổng ngân sách bằng nhiều quota cộng lại và còn overhead; (3) phía queue đang sở hữu reference; (4) client có thể mất trạng thái nhất quán; (5) task queue có thể phình trước admission; (6) coalescing phù hợp snapshot thay thế được, ACK/replay dành cho dữ liệu cần bảo đảm; (7) để nhường EventLoop và bảo đảm công bằng giữa các Channel.

## 18. Kết luận

Xử lý bên nhận chậm trong Netty cần nhiều hơn việc theo dõi `ChannelOutboundBuffer`. Tín hiệu `isWritable()` và `WriteBufferWaterMark` giúp biết khi nào phải giảm tốc độ gửi, nhưng **không tự giới hạn mọi bộ nhớ** và không nói chắc ứng dụng phía client đã xử lý dữ liệu.

Một hệ thống ổn định cần **admission có quota**, **queue có giới hạn**, **drain theo batch**, **chính sách overflow dựa trên ngữ nghĩa dữ liệu**, **timeout cho client không tiến triển**, và **cleanup reference-counted buffers đúng vòng đời**. Với sự kiện quan trọng, hãy đẩy backpressure về upstream, dùng ACK và replay có kiểm soát. Những nguyên tắc này giúp bảo vệ heap/direct memory, tránh block EventLoop và giữ cho một client chậm không gây ảnh hưởng dây chuyền đến toàn bộ dịch vụ.

### Tài liệu tham khảo

- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html).
- [Netty 4.1 API — ChannelDuplexHandler](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
