# ChannelOutboundBuffer và dữ liệu chưa ghi xong trong Netty

## 1. Vấn đề: ứng dụng tạo dữ liệu nhanh hơn mạng có thể gửi

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng hệ thống mạng bất đồng bộ với Netty, sử dụng `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, `ByteBuf`, reference counting và cơ chế kiểm soát tải. Một server có thể xử lý hàng nghìn kết nối cùng lúc, nhưng tốc độ tạo dữ liệu của ứng dụng không phải lúc nào cũng bằng tốc độ socket có thể gửi dữ liệu đến peer.

Ví dụ: một server WebSocket gửi thông tin giá theo thời gian thực đến 10.000 client. Phần lớn client nhận nhanh, nhưng một số client dùng mạng di động chập chờn. Nếu server cứ gọi `writeAndFlush()` liên tục cho từng client chậm mà không giới hạn nguồn phát, dữ liệu có thể tích tụ trong hàng đợi outbound. Bộ nhớ tăng, độ trễ tăng và cuối cùng các kết nối khỏe mạnh cũng có thể bị ảnh hưởng.

Netty có `ChannelOutboundBuffer` để quản lý các thao tác ghi đã được chuyển tới phần vận chuyển của `Channel` nhưng chưa hoàn tất. Nó là điểm quan trọng để hiểu **dữ liệu đang chờ ghi**, trạng thái `Channel.isWritable()` và chính sách backpressure.

Sau bài học, bạn có thể:

- Giải thích đường đi của một message từ `write()` tới `flush()`, socket và peer.
- Phân biệt các entry **unflushed**, **flushed** và dữ liệu chỉ mới được kernel chấp nhận.
- Hiểu `ChannelOutboundBuffer` theo góc nhìn nội bộ, không phụ thuộc vào API nội bộ trong mã nghiệp vụ.
- Cấu hình `WriteBufferWaterMark`, lắng nghe `channelWritabilityChanged()` và điều tiết producer.
- Xây dựng hàng đợi ứng dụng có giới hạn, quản lý `ByteBuf` đúng vòng đời và kiểm thử khi một kết nối bị chậm.

## 2. Dữ liệu outbound đi qua những lớp nào?

Giả sử ứng dụng gọi:

```java
channel.writeAndFlush(message);
```

Message đi qua các handler outbound trong `ChannelPipeline`, có thể được mã hóa thành `ByteBuf` hoặc nhiều buffer, rồi tới phần ghi của transport. Với kênh TCP dùng NIO, hệ điều hành chỉ chấp nhận lượng byte mà socket send buffer còn chỗ. Nếu chưa ghi hết, Netty phải giữ phần còn lại để thử tiếp khi transport có thể ghi.

```mermaid
flowchart LR
    P["Producer<br/>chat / price feed / RPC"] --> Q["Hàng đợi ứng dụng<br/>(nếu có)"]
    Q --> W["Channel.write(...)"]
    W --> H["Outbound handlers<br/>encode / TLS"]
    H --> B["ChannelOutboundBuffer<br/>pending writes"]
    B --> F["Channel.flush()"]
    F --> O["Transport doWrite<br/>socket send"]
    O --> K["Kernel TCP send buffer"]
    K --> N["Mạng"]
    N --> C["Client/peer"]
```

Sơ đồ là mô hình khái niệm; trong Netty, `flush()` đánh dấu các entry đã có trong outbound buffer là sẵn sàng để transport gửi, chứ không nhất thiết là một bước cấp phát hàng đợi khác. Với TLS, `SslHandler` có thể giữ và biến đổi dữ liệu trước khi tạo các TLS record; các tầng có thể có bộ đệm riêng.

**Phân biệt bốn mốc dễ nhầm:**

1. **Ứng dụng tạo message:** dữ liệu có thể vẫn nằm trong queue của publisher, scheduler hoặc handler; Netty chưa nhìn thấy nó.
2. **Netty chấp nhận yêu cầu write:** message đi qua outbound pipeline và có thể nằm trong `ChannelOutboundBuffer`; chưa chắc đã được flush.
3. **Write future thành công:** thao tác ghi mà Netty quản lý đã hoàn thành theo ngữ nghĩa transport/handler; đối với TCP điều đó không chứng minh bên kia đã nhận hay xử lý bytes.
4. **Peer xử lý nghiệp vụ:** chỉ có thể xác nhận bằng phản hồi hoặc acknowledgment của giao thức ứng dụng nếu ứng dụng cần mức bảo đảm này.

Vì vậy, **“đã gọi write” không đồng nghĩa “đã gửi xong”**, và **“future thành công” không đồng nghĩa “peer đã nhận”**.

## 3. ChannelOutboundBuffer là gì?

`ChannelOutboundBuffer` thuộc phần hạ tầng nội bộ của Netty, được transport sử dụng để theo dõi các message đang chờ hoàn tất ghi. Với nhiều loại `Channel`, mỗi kết nối có hàng đợi outbound của riêng mình.

Một entry thường liên quan đến:

- **Message** được đưa vào write (ví dụ `ByteBuf` hoặc đối tượng transport chấp nhận).
- **Promise** của thao tác write để hoàn tất thành công hay thất bại.
- **Kích thước ước lượng** được tính vào số byte pending, gồm một số chi phí ghi sổ.
- **Tiến độ ghi** đối với message có thể ghi từng phần, chẳng hạn buffer còn các byte chưa được socket chấp nhận.

Điểm quan trọng là Netty theo dõi **cả dữ liệu chưa flush lẫn dữ liệu đã flush nhưng còn pending**. Nói “buffer outbound chỉ chứa những byte đã flush” là chưa đầy đủ.

### 3.1. Unflushed và flushed

Khi `write()` tiến đến transport, entry được thêm vào vùng **unflushed**. Gọi `flush()` đưa các entry thích hợp sang trạng thái **flushed**, khiến transport có thể thử ghi. Nếu socket chỉ chấp nhận một phần byte, entry tương ứng vẫn còn pending để lần ghi sau xử lý.

```mermaid
stateDiagram-v2
    [*] --> UNFLUSHED: write(message)
    UNFLUSHED --> FLUSHED: flush()
    FLUSHED --> FLUSHED: Ghi một phần
    FLUSHED --> DONE: Transport hoàn thành write
    UNFLUSHED --> FAILED: Channel bị đóng / lỗi
    FLUSHED --> FAILED: Lỗi I/O / đóng Channel
    DONE --> [*]: Hoàn tất promise; trả reference
    FAILED --> [*]: Thất bại promise; trả reference
```

Trong thực tế có nhiều entry đồng thời. Netty sử dụng chúng để điều phối tiến độ, kích hoạt kết quả của `ChannelPromise` và hoàn trả reference của message khi phần transport sở hữu không còn cần dữ liệu.

### 3.2. Pending bytes không đồng nghĩa số byte đang đi trên dây

Netty ước lượng số byte pending để tính toán khả năng ghi. Số liệu này có thể bao gồm overhead của entry và độ lớn message sau các bước mã hóa tương ứng. Nó **không phải** phép đo chính xác tổng bộ nhớ JVM, tổng bytes trong kernel TCP send buffer, bytes trên mạng, hay bytes chưa được peer đọc.

Ví dụ: một `ByteBuf` 64 KiB đã được kernel nhận hoàn toàn có thể không còn nằm trong outbound buffer của Netty, dù client thực tế chưa đọc gì từ mạng. Ngược lại, một message nằm trong queue của ứng dụng chưa được đưa tới `channel.write()` thì không được tính vào watermark của outbound buffer.

Mặc dù các class/phương thức nội bộ cho phép tìm hiểu cấu trúc, mã ứng dụng thông thường **không nên truy cập `Channel.unsafe()` để lấy `ChannelOutboundBuffer`**. Các public API thích hợp là `Channel.isWritable()`, `Channel.bytesBeforeUnwritable()`, `Channel.bytesBeforeWritable()`, `ChannelFuture` và các event trong pipeline.

## 4. Nguyên nhân dữ liệu không được ghi hết

Không thể kết luận có lỗi chỉ vì write chưa hoàn thành ngay. Những tình huống bình thường hoặc bất thường đều có thể làm tồn đọng:

| Nguyên nhân | Diễn biến |
| --- | --- |
| TCP socket send buffer đang đầy | Lần ghi có thể chấp nhận ít byte, thậm chí tạm thời không chấp nhận byte nào |
| Peer đọc chậm | TCP receive window có thể thu hẹp, hạn chế tốc độ gửi |
| Mạng có RTT cao hoặc mất gói | Số byte đang chờ ACK/khả năng giải phóng send buffer có thể làm tốc độ ghi giảm |
| Application ghi theo burst | Một lượng lớn message được thêm vào pending buffer trước khi socket kịp thoát dữ liệu |
| Chưa gọi `flush()` | Write đã được ghi sổ nhưng transport chưa được yêu cầu đẩy các entry mới |
| TLS hoặc codec đang xử lý | Dữ liệu có thể đang ở buffer/queue trước phần transport hoặc bị biến đổi thành frame/record |
| EventLoop bị chặn | Socket sẵn sàng nhưng ứng dụng không có thời gian xử lý sự kiện ghi tiếp |
| Channel mất kết nối | Các write chưa hoàn thành cuối cùng có thể thất bại; ứng dụng phải có chính sách với message chưa được xác nhận nghiệp vụ |

Với NIO TCP, khi không ghi được hết trong một lượt, Netty thường theo dõi khả năng ghi của socket và tiếp tục khi hệ thống thông báo phù hợp. **Không cần vòng lặp tự gọi write liên tục hoặc busy-spin ở tầng ứng dụng.** Những vòng lặp như vậy dễ làm tăng pending buffer và chặn EventLoop.

## 5. Vì sao write và flush khác nhau?

Trong Netty, `write()` ghi nhận yêu cầu outbound; `flush()` yêu cầu đẩy những write đang chờ đi tiếp. `writeAndFlush()` kết hợp hai thao tác.

```java
ctx.write(firstMessage);
ctx.write(secondMessage);
ctx.flush();

// Tương đương về ý định flush từng message, nhưng không cùng chiến lược batching:
ctx.writeAndFlush(thirdMessage);
```

Nếu flush mỗi byte hoặc mỗi message cực nhỏ, hệ thống có thể tốn thêm công việc ở pipeline, codec, TLS và syscall. Nếu trì hoãn flush quá lâu, latency tăng và các entry unflushed vẫn tiêu tốn tài nguyên.

**Một mẫu batching gắn với vòng đọc inbound:** tích lũy outbound writes khi Netty đang xử lý một đợt read, rồi flush khi `channelReadComplete()`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class BatchedEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // autoRelease của SimpleChannelInboundHandler sẽ release msg.
        // retain() cấp reference riêng cho outbound write.
        ctx.write(msg.retain())
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Flush các echo đã ghi trong đợt read.
        ctx.fireChannelReadComplete();
    }
}
```

Mẫu này minh họa echo TCP trực tiếp với `ByteBuf`. Với HTTP/WebSocket, hãy dùng frame và codec tương ứng, không viết raw bytes tùy ý xuống một pipeline đang yêu cầu message kiểu khác. Nếu ứng dụng có message chủ động phát ra ngoài các đợt đọc inbound, cần một cơ chế flush theo thời gian hoặc theo batch khác; chỉ flush trong `channelReadComplete` có thể khiến những message ấy nằm chờ vô hạn.

Không gọi `future.sync()`, `await()` hoặc `Thread.sleep()` từ `EventLoop` để “đợi socket ghi xong”. Hãy dùng listener bất đồng bộ và cơ chế báo writability.

## 6. WriteBufferWaterMark: cảnh báo sớm với ngưỡng cao và thấp

`WriteBufferWaterMark` định nghĩa hai ngưỡng theo **số byte pending outbound do Netty ước lượng**:

- **High watermark:** khi pending vượt ngưỡng cao, Channel có thể trở thành **unwritable**.
- **Low watermark:** khi pending giảm xuống dưới ngưỡng thấp, Channel có thể trở lại **writable**.

Hai ngưỡng tạo ra **hysteresis**: tránh trạng thái writable/unwritable đổi liên tục khi pending bytes dao động gần một con số duy nhất.

```mermaid
flowchart LR
    A["Writability = true"] -->|"Pending tăng quá HIGH"| B["Writability = false"]
    B -->|"Pending giảm dưới LOW"| A
    B -->|"Pending vẫn ≥ LOW"| B
    A -->|"Pending vẫn ≤ HIGH"| A
```

Ví dụ minh họa cấu hình:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap.childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
// LOW = 32 KiB, HIGH = 64 KiB.
// Cần cấu hình group, channel, childHandler, bind... ở phần bootstrap khác.
```

Hoặc cấu hình trực tiếp cho một Channel trước khi đưa vào luồng xử lý chính:

```java
channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

**Hai con số này chỉ để học.** Trong production, phải chọn watermark theo tốc độ dữ liệu, kích thước frame, giới hạn per-client, bộ nhớ tổng, TLS overhead, RTT và SLA về độ trễ. Kích thước watermarks không nhất thiết tương ứng với một message; một write rất lớn có thể làm pending vượt HIGH đáng kể trong một lần.

### 6.1. Một dòng thời gian đơn giản

Giả sử LOW = 32 KiB, HIGH = 64 KiB. Xét các giá trị pending **ước lượng** sau:

| Thời điểm | Pending bytes | Writability | Quyết định của producer |
| --- | ---: | --- | --- |
| T0 | 10 KiB | true | Có thể tiếp tục theo quota |
| T1 | 50 KiB | true | Đã gần ngưỡng, cân nhắc giảm batch |
| T2 | 80 KiB | false | Dừng hoặc giới hạn nguồn phát |
| T3 | 45 KiB | false | Chưa trở lại writable vì vẫn trên LOW |
| T4 | 20 KiB | true | Producer có thể được đánh thức để gửi tiếp |

Trong Netty, `Channel.isWritable()` còn có thể chịu ảnh hưởng từ các cờ writability do thành phần khác đặt. Vì vậy bảng minh họa **trường hợp cơ bản do watermark điều khiển**; một Channel không nhất thiết chuyển sang true chỉ vì pending giảm nếu còn nguyên nhân khác làm nó unwritable.

**Watermark không phải hard cap.** Netty không tự động từ chối mọi `write()` sau khi Channel trở thành unwritable. Nếu ứng dụng vẫn cứ ghi, buffer vẫn có thể tăng. Chính producer phải tôn trọng tín hiệu này và áp dụng quota/bounded queue.

## 7. Những public API cần dùng

| API | Mục đích | Lưu ý |
| --- | --- | --- |
| `channel.isWritable()` | Kiểm tra hiện Channel có thể nhận thêm outbound theo trạng thái writability | Tín hiệu flow-control, không cam kết write sẽ lập tức đi ra mạng |
| `channel.bytesBeforeUnwritable()` | Ước lượng còn bao nhiêu pending bytes trước khi Channel không writable | Có ý nghĩa đặc biệt khi đang writable |
| `channel.bytesBeforeWritable()` | Ước lượng cần giảm bao nhiêu pending bytes để có thể writable lại | Có ý nghĩa đặc biệt khi đang unwritable; các cờ writability khác cũng có thể ảnh hưởng |
| `channel.config().setWriteBufferWaterMark(...)` | Đặt low/high watermark | Đặt chính sách cho từng Channel |
| `channelWritabilityChanged(ctx)` | Nhận thông báo khi trạng thái thay đổi | Phải chuyển tiếp event nếu handler sau cũng cần |
| `ChannelFuture` / `ChannelPromise` | Biết từng write đã hoàn tất hay thất bại | Không chứng minh ứng dụng peer đã xử lý |
| `channel.config().setAutoRead(false)` | Ngừng đọc tự động dữ liệu mới từ socket | Chỉ giảm áp lực inbound; không dừng publisher bên ngoài |

Khi quan sát trạng thái, một consumer chậm có thể khiến `bytesBeforeWritable()` tăng; đó là dấu hiệu cần giảm backlog. Tuy nhiên không nên dùng những giá trị này làm thước đo tổng bộ nhớ vì các bộ đệm khác của ứng dụng không nằm trong phép ước lượng.

## 8. Phản ứng với channelWritabilityChanged

Đối với ứng dụng echo/request-response, một cách backpressure là **tạm ngừng đọc inbound** khi outbound bị dồn. Khi lượng pending giảm, bật đọc lại:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class AutoReadBackpressureHandler
        extends ChannelInboundHandlerAdapter {

    private boolean pausedByThisHandler;

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {

        if (!ctx.channel().isWritable()) {
            if (!pausedByThisHandler && ctx.channel().config().isAutoRead()) {
                pausedByThisHandler = true;
                ctx.channel().config().setAutoRead(false);
            }
        } else if (pausedByThisHandler) {
            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }

        // Handler phía sau vẫn có cơ hội quan sát event.
        ctx.fireChannelWritabilityChanged();
    }
}
```

Handler này có ý nghĩa khi nó **sở hữu chính sách bật/tắt AUTO_READ** của Channel. Nếu nhiều thành phần độc lập có thể tạm dừng đọc (ví dụ chưa xác thực, đang shutdown, đã đạt quota), phải dùng một bộ điều phối chung để tránh bật đọc lại trong khi lý do tạm dừng khác vẫn còn.

**Điều gì xảy ra khi tắt `AUTO_READ`?**

1. Netty ngừng tự động phát lệnh đọc tiếp ở thời điểm thích hợp, giảm lượng dữ liệu mới đổ vào pipeline.
2. Dữ liệu đã đọc vào buffer, dữ liệu đang trên đường xử lý và một số read đã lên lịch vẫn có thể được giao cho handler; không có ranh giới cắt tuyệt đối.
3. Peer chưa nhận thấy dừng ngay; TCP flow control sẽ tác động qua cửa sổ nhận và hệ điều hành khi dữ liệu phía nhận không được tiêu thụ.
4. **Publisher chủ động khác vẫn chạy:** timer, message broker hoặc thread khác có thể tiếp tục gọi `write()`. Muốn backpressure thực sự, phải điều tiết cả những nguồn đó.

Với WebSocket, cần xét Ping/Pong/Close và thời gian heartbeat khi tạm dừng đọc: nếu giữ Channel không đọc quá lâu, có thể làm cơ chế liveness hoặc close handshake thất bại. Chính sách phải phù hợp giao thức và giới hạn thời gian riêng.

## 9. Một producer chủ động cần hàng đợi có giới hạn

Server push, chat fan-out và price feed không thể dựa vào `AUTO_READ` để điều tiết vì nguồn dữ liệu có thể đến từ broker hoặc scheduler, không phải inbound của cùng Channel. Một producer đúng cần:

1. **Hạn mức dữ liệu chờ** ở tầng ứng dụng cho mỗi kết nối.
2. **Chỉ drain khi writable**, và chia nhỏ mỗi đợt để không độc chiếm EventLoop.
3. **Quyết định rõ khi quá hạn mức**: từ chối, coalesce, drop một số cập nhật có thể bỏ, hoặc đóng client chậm theo yêu cầu nghiệp vụ.
4. **Dọn queue khi Channel đóng**.

Ví dụ sau gửi Text WebSocket frame từ một queue giới hạn. Giả định Channel đã hoàn tất TLS/HTTP WebSocket handshake và lớp gọi chỉ chạy trên **EventLoop của chính Channel**.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;

public final class BoundedTextSender {
    private static final long MAX_QUEUE_BYTES = 512L * 1024;
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final int MAX_BATCH_BYTES = 64 * 1024;
    private static final int MAX_FRAMES_PER_DRAIN = 64;

    private final Channel channel;
    private final ArrayDeque<byte[]> pending = new ArrayDeque<>();
    private long queuedBytes;
    private boolean drainScheduled;
    private boolean closed;

    public BoundedTextSender(Channel channel) {
        this.channel = channel;
    }

    // Trả false: caller cần áp dụng chính sách từ chối/drop/retry có kiểm soát.
    public boolean offerText(String message) {
        checkEventLoop();
        if (closed || !channel.isActive()) {
            return false;
        }

        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_MESSAGE_BYTES
                || queuedBytes > MAX_QUEUE_BYTES - bytes.length) {
            return false;
        }

        pending.addLast(bytes);
        queuedBytes += bytes.length;
        scheduleDrain();
        return true;
    }

    // Được gọi từ channelWritabilityChanged trên EventLoop.
    public void onWritabilityChanged() {
        checkEventLoop();
        if (channel.isWritable()) {
            scheduleDrain();
        }
    }

    public void close() {
        checkEventLoop();
        closed = true;
        pending.clear(); // Queue chỉ giữ byte[], chưa tạo ByteBuf.
        queuedBytes = 0;
    }

    private void scheduleDrain() {
        if (!closed && !drainScheduled && !pending.isEmpty()
                && channel.isWritable()) {
            drainScheduled = true;
            channel.eventLoop().execute(this::drain);
        }
    }

    private void drain() {
        drainScheduled = false;
        if (closed || !channel.isActive()) {
            close();
            return;
        }

        int batchBytes = 0;
        int frames = 0;
        while (channel.isWritable() && !pending.isEmpty()
                && batchBytes < MAX_BATCH_BYTES
                && frames < MAX_FRAMES_PER_DRAIN) {

            byte[] bytes = pending.removeFirst();
            queuedBytes -= bytes.length;
            batchBytes += bytes.length;
            frames++;

            // Chỉ tạo ByteBuf khi chuẩn bị write.
            // Sau write, pipeline sở hữu frame và bộ đệm.
            channel.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(bytes)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        if (frames > 0) {
            channel.flush();
        }

        // Nếu còn dữ liệu nhưng vẫn writable, nhường EventLoop một lượt.
        // Nếu unwritable, chờ channelWritabilityChanged đánh thức.
        if (!pending.isEmpty() && channel.isWritable()) {
            scheduleDrain();
        }
    }

    private void checkEventLoop() {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("Must run on channel EventLoop");
        }
    }
}
```

Một handler làm cầu nối cho sender:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class SenderWritabilityHandler
        extends ChannelInboundHandlerAdapter {

    private final BoundedTextSender sender;

    public SenderWritabilityHandler(BoundedTextSender sender) {
        this.sender = sender;
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        sender.onWritabilityChanged();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        sender.close();
        super.channelInactive(ctx);
    }
}
```

Tại `initChannel` có thể tạo một `BoundedTextSender(ch)` và một `SenderWritabilityHandler(sender)` cho đúng Channel, rồi để handler nghiệp vụ của phiên sử dụng cùng sender. Không dùng một instance stateful của hai lớp này cho mọi client.

Ví dụ trên trình bày **hạn mức queue byte[] ở ứng dụng**, chưa phải một thành phần production hoàn chỉnh. Cần thêm cách xử lý task scheduling bị từ chối trong lúc EventLoop shutdown, chính sách ghi lỗi/đóng, hạn mức toàn server và backpressure cho publisher trước khi enqueue. Nếu một thread bên ngoài tạo hàng triệu task `eventLoop.execute(() -> sender.offerText(...))`, hàng đợi task của EventLoop vẫn có thể tăng trước khi `offerText()` kiểm tra quota. Phải giới hạn đầu vào **trước** ranh giới chuyển thread hoặc dùng một luồng publish có demand rõ ràng.

### 9.1. Vì sao lưu byte[] thay vì giữ sẵn WebSocketFrame?

Trong queue trên, các mục chờ là `byte[]` độc lập; chỉ tạo `ByteBuf` khi chuẩn bị ghi. Nếu queue bị bỏ khi Channel đóng, chỉ cần bỏ các mảng đã giữ, không phải xử lý reference counting của frame chưa được gửi.

Nếu queue phải giữ `ByteBuf` hoặc `WebSocketFrame` sẵn, **mỗi phần tử queue phải có quyền sở hữu hợp lệ**: `retain()` khi nhận một reference từ nơi sẽ release nó, và `release()` ở nhánh loại bỏ, timeout, cancel hoặc shutdown. Khi đã chuyển frame vào `write()`, quyền sở hữu đi tới pipeline; queue không được release reference đó lần nữa.

Không nên dùng `Channel.isWritable()` làm giới hạn duy nhất. Một message lớn có thể vượt high watermark trong một lần, và upstream cũng có thể tiếp tục nạp queue ứng dụng khi Channel unwritable.

## 10. Lựa chọn chính sách khi client chậm

Tùy dữ liệu, cách giải quyết backlog khác nhau:

| Loại dữ liệu | Chiến lược thường phù hợp | Lưu ý |
| --- | --- | --- |
| Cập nhật giá/sensor mới nhất | Coalesce theo key; thay giá trị cũ bằng mới | Chỉ áp dụng khi trung gian bị bỏ không phá hỏng ý nghĩa |
| Trạng thái UI/tải tiến độ | Drop bản cập nhật cũ, giữ snapshot mới | Thông báo rõ cho client về ngữ nghĩa snapshot |
| Chat cần thứ tự và độ bền | Lưu ở hệ thống bền vững, dùng sequence/ack, giới hạn cửa sổ | Không coi write future thành công là đã lưu/hiển thị |
| RPC response | Backpressure từ request producer, timeout hoặc hủy request | Phải có giới hạn in-flight và chính sách lỗi |
| Log/telemetry không bắt buộc đầy đủ | Bounded queue + drop/sample theo policy | Theo dõi số bị bỏ; tránh làm EventLoop nghẽn |
| Control frame TLS/WebSocket | Ưu tiên đường xử lý giao thức, đóng phiên quá chậm | Không tự ý drop control frame để giữ kết nối “sống” giả |

Với các thông điệp mang dữ liệu quan trọng, “không ghi được” thường cần **dừng nguồn phát, lưu bền vững hoặc phản hồi lỗi rõ ràng**. Với trạng thái mới nhất, coalesce có thể tốt hơn tích lũy backlog đã lỗi thời.

Khi client chậm kéo dài, đóng Channel có kiểm soát đôi khi là lựa chọn hợp lý. Cần báo lý do phù hợp nếu giao thức cho phép, giải phóng pending, cập nhật session state và hỗ trợ client reconnect/synchronize. Không để một client chiếm vô hạn dung lượng vì muốn bảo toàn một hàng đợi không có giới hạn.

## 11. WriteFuture và vòng đời ByteBuf

Mã thường gặp:

```java
ByteBuf payload = ctx.alloc().buffer(1024);
payload.writeZero(1024);

ctx.writeAndFlush(payload).addListener(future -> {
    if (!future.isSuccess()) {
        // Log/metric theo chính sách; phần write đã thuộc pipeline.
        ctx.close();
    }
});

// Không release(payload) thêm ở đây:
// quyền sở hữu đã được chuyển cho Netty outbound pipeline.
```

Khi một write chưa hoàn tất, dữ liệu có thể còn nằm trong Netty outbound buffer, TLS handler hoặc transport. **Không sửa nội dung của `ByteBuf` sau khi đã giao cho write** trừ khi có cơ chế đồng bộ và ownership rất cụ thể; một transport có thể đọc từ buffer bất đồng bộ khi bạn không còn kiểm soát thời điểm.

Nếu callback nằm trong `SimpleChannelInboundHandler<ByteBuf>` mặc định, inbound message sẽ được auto-release. Muốn echo trực tiếp:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    ctx.writeAndFlush(inbound.retain())
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

`retain()` cấp một reference cho outbound write trước khi lớp cha auto-release reference inbound. Nếu chỉ `ctx.writeAndFlush(inbound)`, handler có thể release buffer dù outbound còn cần đọc. Nếu tự `release(inbound)` sau khi write đã tiếp quản reference, có nguy cơ double-release.

Khi `ChannelOutboundBuffer` loại bỏ một entry được transport sở hữu, Netty xử lý hoàn tất promise và giải phóng reference theo con đường tương ứng. Đường lỗi hoặc đóng Channel cũng phải dọn các entry còn chờ. **Nhưng Netty không thể tự giải phóng các `ByteBuf` mà ứng dụng vẫn giữ trong một queue riêng**; đó là trách nhiệm của ứng dụng.

### 11.1. Vì sao future thành công chưa đủ cho giao dịch?

Giả sử server gửi thông điệp `"payment-accepted"` qua WebSocket. `ChannelFuture` thành công cho biết phần ghi ở Netty hoàn tất, nhưng peer vẫn có thể mất mạng sau đó, hoặc ứng dụng client chưa xử lý message.

Nếu nghiệp vụ cần bảo đảm client đã tiếp nhận, hãy thiết kế message ID, ACK và quy trình retry/idempotency. Cơ chế đó thuộc tầng ứng dụng, **tách biệt với `ChannelOutboundBuffer`**.

## 12. Phối hợp với TLS, HTTP/2 và WebSocket

Trong pipeline nhiều tầng, số byte ứng dụng tạo ra có thể khác số byte transport phải ghi:

- **TLS:** plaintext được `SslHandler` mã hóa thành TLS records; handshake và close_notify cũng tạo traffic. TLS handler/provider có trạng thái và buffer riêng.
- **WebSocket:** dữ liệu mang overhead frame; fragment, ping/pong và close có quy tắc riêng. `TextWebSocketFrame` và `BinaryWebSocketFrame` chứa `ByteBuf` có reference count.
- **HTTP/2:** ngoài khả năng ghi của TCP, mỗi stream còn chịu flow-control window của HTTP/2; `Channel.isWritable()` không thay thế kiểm tra trạng thái stream hoặc việc chờ WINDOW_UPDATE.
- **Ứng dụng:** message broker, queue, coroutine/future, publish-subscribe hoặc retry buffer vẫn có thể tích dữ liệu trước khi gọi `write()`.

Vì vậy một policy backpressure đúng thường điều tiết **từ tầng dưới lan ngược lên producer**. Nên thiết kế rõ ai được phép tiếp tục tạo message, ai chịu trách nhiệm giữ dữ liệu, và khi nào phải trả về lỗi hoặc drop có chủ đích.

Ví dụ một hệ thống chat có WebSocket frame đi qua `SslHandler`: với các client chậm, cần quan sát writability của Channel và backlog của session; với các client khỏe, không nên để một tác vụ broadcast lớn xử lý liền hàng trăm nghìn frame trên cùng EventLoop. Chia fan-out thành các batch và chuyển quyền gửi hợp lý giữa các EventLoop.

## 13. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra handler, sự kiện writability và lifecycle mà không mở socket thật. Tuy nhiên, nó không mô phỏng đầy đủ việc kernel send buffer đầy, congestion control hoặc client đọc chậm trên mạng thật. Dùng test socket thực hoặc network emulation khi cần xác minh transport-level backpressure.

### 13.1. Kiểm tra watermark với write chưa flush

Đoạn test minh họa kiểm chứng rằng một write lớn chưa flush có thể làm Channel trở thành unwritable:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelBackpressureTest {

    @Test
    void pendingUnflushedWriteChangesWritability() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(128, 256));

        assertTrue(ch.isWritable());

        ByteBuf payload = Unpooled.buffer(1024).writeZero(1024);
        ch.write(payload); // Chưa flush.
        ch.runPendingTasks();
        assertFalse(ch.isWritable());

        ch.flush();
        ByteBuf outbound = ch.readOutbound();
        assertNotNull(outbound);
        assertEquals(1024, outbound.readableBytes());
        assertTrue(ch.isWritable());

        outbound.release(); // Test đã nhận quyền sở hữu outbound.
        ch.finishAndReleaseAll();
    }
}
```

Trong Netty, số pending bytes sử dụng estimator và overhead nên không nên viết unit test đòi đúng từng byte trong bộ đếm nội bộ. Bài test trên dùng message lớn hơn nhiều so với watermark để kiểm tra **chuyển trạng thái**, không gắn với công thức overhead cụ thể.

### 13.2. Các kịch bản cần có

| Kịch bản | Kỳ vọng |
| --- | --- |
| Nhiều write chưa flush | Pending tích lũy, Channel có thể thành unwritable |
| Flush và drain hoàn tất | Writability phục hồi khi xuống dưới low watermark |
| Handler quan sát `channelWritabilityChanged` | Producer tạm dừng và được đánh thức trở lại |
| App queue đạt giới hạn | `offerText()` từ chối có kiểm soát; không tăng queue vô hạn |
| Channel đóng khi app queue còn dữ liệu | Queue được dọn; không còn buffer do ứng dụng giữ |
| Outbound write thất bại | Listener nhận failure; không double-release |
| `SimpleChannelInboundHandler` echo dữ liệu | Không leak hoặc dùng ByteBuf đã release |
| Fan-out có một client chậm | Client chậm không khiến mọi Channel tích backlog tương ứng |
| Producer chạy trên thread ngoài EventLoop | Không tạo hàng đợi task vô hạn trước quota |
| Có TLS hoặc HTTP/2 | Deadline, flow control và việc ghi tại từng tầng đều được kiểm thử |

Khi tích hợp socket thật, có thể cho peer tạm ngừng đọc để làm TCP send buffer căng dần, sau đó quan sát số pending, độ trễ write future và event writability. Mạng loopback quá nhanh có thể khó tạo pressure; trong môi trường test nên giới hạn tốc độ đọc hoặc dùng network emulation có kiểm soát. Không dùng cách chặn `EventLoop` bằng `Thread.sleep()` để giả lập mạng chậm: nó tạo ra một loại nghẽn khác.

## 14. Quan sát hệ thống trong production

Cần theo dõi cả ba lớp: ứng dụng, Netty và transport.

| Metric/điều kiện | Ý nghĩa |
| --- | --- |
| Số Channel đang unwritable | Mức phổ biến của hiện tượng outbound pressure |
| Thời gian Channel ở trạng thái unwritable | Client chậm nhất thời hay bị kẹt lâu |
| Số byte và phần tử trong queue ứng dụng | Phát hiện backlog bên ngoài Netty |
| Số message bị từ chối/drop/coalesce | Xác nhận chính sách shedding đang hoạt động |
| Độ trễ của write future | Có thể phản ánh congestion hoặc pipeline quá tải |
| Số write thất bại, close do quá tải | Phát hiện lỗi network/transport và chính sách ngắt |
| Direct memory, pooled allocator, leak detector | Quan sát rò rỉ `ByteBuf` và áp lực bộ nhớ |
| Độ trễ EventLoop, GC pause | Phân biệt client chậm với server bị chặn |
| Tổng backlog theo node và theo tenant | Tránh nhiều queue nhỏ cộng thành áp lực toàn máy |

Nên ghi metric khi Channel **chuyển trạng thái**, thay vì liên tục tăng counter trong mỗi lần gọi `isWritable()`. Đặt nhãn có cardinality thấp (dịch vụ, cụm, loại client) và có sampling phù hợp nếu cần gỡ lỗi từng kết nối.

Ví dụ điều tra: nếu 15% Channel unwritable nhưng EventLoop lag thấp và write future tăng chậm, có thể có nhóm client/network chậm. Nếu gần như mọi Channel đồng thời unwritable, EventLoop lag cao và CPU tăng, phải kiểm tra server/proxy, lượng publish và các handler có blocking. Không kết luận nguyên nhân chỉ từ một metric.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi `writeAndFlush()` là gửi xong ngay | Producer phát không giới hạn | Theo dõi writability, future và queue |
| Coi HIGH watermark là giới hạn cứng | Bộ nhớ vẫn tăng khi ứng dụng tiếp tục write | Thiết kế quota và quyết định overload |
| Chỉ tắt `AUTO_READ` | Publisher bên ngoài vẫn ghi như trước | Điều tiết nguồn dữ liệu, bounded queue, demand |
| Không gọi `flush()` | Message nằm chờ dù socket còn khả năng ghi | Đặt chính sách flush phù hợp latency/throughput |
| Flush mọi message cực nhỏ | Tăng overhead, throughput giảm | Batching có giới hạn và deadline flush |
| Dùng `future.sync()` trên EventLoop | Chặn nhiều Channel, có nguy cơ deadlock | Dùng listener bất đồng bộ |
| Truy cập `Channel.unsafe().outboundBuffer()` từ business code | Phụ thuộc chi tiết nội bộ dễ thay đổi | Dùng public writability API |
| Giữ frame/ByteBuf trong queue mà quên release | Leak pooled/direct memory | Quy ước ownership cho từng nhánh |
| Release một frame sau khi giao cho write | Double release và lỗi reference count | Chuyển giao ownership đúng lần |
| Dựa vào `isWritable()` cho ACK nghiệp vụ | Nhầm thành công ghi với peer đã xử lý | Thêm ACK/idempotency ở tầng ứng dụng |
| Drain queue trong một vòng không giới hạn | EventLoop bị độc chiếm | Giới hạn số frame/bytes mỗi lượt |
| Không xét các cờ writability khác | Bật producer khi Channel vẫn không writable | Chỉ resume khi trạng thái tổng hợp trở lại true |

## 16. Bài tập vận dụng

**Bài 1 — Phân tích trạng thái.** Cho watermark LOW = 48 KiB, HIGH = 96 KiB, dữ liệu pending lần lượt là 20, 120, 80, 40 KiB. Hãy chỉ ra khi nào Channel chuyển từ writable sang unwritable và khi nào phục hồi. Giải thích vì sao mức 80 KiB vẫn có thể unwritable.

**Bài 2 — Echo có backpressure.** Viết server TCP Netty dùng `SimpleChannelInboundHandler<ByteBuf>`, batching flush ở `channelReadComplete()` và `AutoReadBackpressureHandler`. Thử với client nhận chậm, quan sát `channelWritabilityChanged()` và kiểm tra reference count.

**Bài 3 — Fan-out WSS.** Một nguồn cập nhật trạng thái phát 100 message/giây, mỗi message 2 KiB, đến 2.000 client. Thiết kế chính sách per-channel queue và toàn node; quyết định coalesce hay drop khi có client ở mạng yếu. Giải thích tại sao chỉ dựa vào HIGH watermark chưa đủ.

**Bài 4 — Test lỗi.** Giả lập Channel đóng trong khi queue ứng dụng còn dữ liệu. Xác minh queue được dọn, không còn future chờ vô hạn và message outbound không bị giải phóng hai lần.

**Bài 5 — So sánh mốc hoàn tất.** Phân biệt ba tình huống: `write()` đã được gọi, `ChannelFuture` thành công, ứng dụng client đã ghi ACK. Nêu chính sách retry phù hợp nếu server gửi thông điệp cần bảo đảm ít nhất một lần và client có thể reconnect.

### Gợi ý trả lời trọng tâm

- Bài 1: vượt HIGH ở 120 KiB thì trở thành unwritable; 80 KiB chưa xuống dưới LOW; 40 KiB mới đủ điều kiện phục hồi trong ví dụ chỉ có watermark.
- Bài 2: `SimpleChannelInboundHandler` sẽ auto-release inbound; `retain()` trước khi forward chính buffer sang outbound.
- Bài 3: giới hạn theo client và node, điều tiết producer và dùng coalescing nếu thông điệp chỉ mang snapshot mới nhất.
- Bài 4: queue ứng dụng tự dọn phần mình còn sở hữu; các entry đã write để Netty xử lý completion/cleanup.
- Bài 5: ba mốc có ngữ nghĩa khác nhau; ACK có ID, retry có kiểm soát và idempotency giúp tránh xử lý trùng.

## 17. Kết luận

`ChannelOutboundBuffer` là cơ chế Netty dùng để theo dõi các message outbound **chưa hoàn tất write**, gồm cả entry chưa flush và entry đã flush nhưng transport còn phải xử lý. Nó liên quan trực tiếp đến `WriteBufferWaterMark` và trạng thái `Channel.isWritable()`, nhưng bản thân watermark chỉ **báo áp lực**, không tự ngăn ứng dụng tạo thêm dữ liệu.

Một thiết kế backpressure vững cần phản hồi tín hiệu writability, giới hạn hàng đợi ứng dụng, chia nhỏ công việc theo EventLoop, xử lý overflow theo ngữ nghĩa message và tôn trọng ownership của `ByteBuf`. Khi có TLS, HTTP/2 hoặc WebSocket, phải quan sát thêm các tầng đệm và flow control tương ứng. Những nguyên tắc này giúp hệ thống Netty duy trì độ trễ có kiểm soát và tránh để một kết nối chậm gây quá tải toàn bộ server.

### Tài liệu tham khảo

- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html).
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
