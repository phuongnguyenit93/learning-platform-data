# Điều tiết client chậm khi phát thông điệp tới nhiều kết nối WebSocket trong Netty

## 1. Bài toán và mục tiêu

Trong hệ thống WebSocket, một máy chủ thường **phát cùng một sự kiện tới hàng trăm hoặc hàng nghìn kết nối**: bảng giá, trạng thái trận đấu, log theo thời gian thực, thông báo hoặc dữ liệu của dashboard. Các client không tiêu thụ dữ liệu với cùng tốc độ. Một thiết bị có mạng yếu, tab trình duyệt bị treo hoặc kết nối TCP tạm nghẽn có thể nhận chậm hơn tốc độ phát của server.

Nếu ứng dụng tiếp tục `writeAndFlush()` không giới hạn, các thông điệp dành cho client chậm sẽ tích lũy trong hàng đợi outbound, làm tăng bộ nhớ, độ trễ và nguy cơ ảnh hưởng các kết nối khác.

Bài này thuộc chương **WebSocket** của module **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server mạng bất đồng bộ bằng Netty, vận dụng `Channel`, `EventLoop`, `ByteBuf`, reference counting, backpressure, pipeline và kiểm thử. Sau bài học, bạn có thể:

- Giải thích dòng dữ liệu từ một producer tới nhiều kết nối WebSocket và nơi backlog phát sinh.
- Dùng `Channel.isWritable()`, `WriteBufferWaterMark` và sự kiện `channelWritabilityChanged()` đúng mục đích.
- Thiết kế hàng đợi có giới hạn cho **từng client**, với chính sách rõ ràng khi một client quá chậm.
- Phát message bất đồng bộ, giữ thứ tự trên từng kết nối, không chặn `EventLoop` và không rò `ByteBuf`.
- Phân biệt việc ghi được vào Netty, ghi tới socket và việc ứng dụng ở phía client thực sự xử lý thành công.
- Kiểm thử/giám sát backpressure và tính toán ngân sách bộ nhớ toàn dịch vụ.

## 2. Vì sao một client chậm có thể gây hại?

Giả sử một server nhận dữ liệu mới 100 lần/giây và mỗi lần tạo một WebSocket message 8 KiB để phát cho 5.000 client.

Nếu một client chỉ tiêu thụ được 100 KiB/giây, trong khi server cố gửi tới client đó khoảng 800 KiB/giây, tốc độ tồn đọng xấp xỉ:

```text
Tốc độ backlog ≈ 800 KiB/s − 100 KiB/s = 700 KiB/s

Sau 60 giây ≈ 42.000 KiB ≈ 41 MiB
```

Đây mới là một client. Khi nhiều client chậm đồng thời, tổng bộ nhớ có thể tăng nhanh. Việc server gọi `writeAndFlush()` thành công **không chứng minh rằng client đọc kịp**: lệnh ghi bất đồng bộ có thể được đưa vào bộ đệm trước khi dữ liệu rời khỏi máy chủ.

```mermaid
flowchart LR
    P[Producer sự kiện] --> F[Fanout/Broadcaster]
    F --> A[Channel A - nhanh]
    F --> B[Channel B - chậm]
    F --> C[Channel C - mất kết nối]
    A --> OA[Backlog thấp]
    B --> OB[Backlog tăng]
    C --> OC[Phát hiện lỗi/đóng]
    OB --> D[Giới hạn queue và chính sách slow client]
```

**Nguyên tắc thiết kế:** mỗi kết nối có trạng thái và giới hạn outbound riêng, để client B không giữ vô hạn dữ liệu hoặc khiến client A phải chờ.

### 2.1. Các lớp bộ đệm khác nhau

| Lớp | Có thể chứa gì? | Ai điều khiển? |
| --- | --- | --- |
| Nguồn sự kiện | Sự kiện mới chưa fanout | Producer, broker, stream processor |
| Hàng đợi ứng dụng theo client | Message đang chờ quyền ghi vào `Channel` | Ứng dụng; phải đặt giới hạn |
| Netty outbound buffer | Các write đã nhận nhưng chưa được xử lý hết bởi transport | Netty; theo dõi qua writability/watermark |
| TLS, encoder và tầng vận chuyển | Dữ liệu sau xử lý giao thức, có thể có buffer riêng | Pipeline và transport |
| TCP send buffer/đường truyền | Byte chờ OS và mạng chuyển đi | TCP/OS |

Một giới hạn ở Netty **không tự giới hạn** queue do ứng dụng tạo, số tác vụ đang chờ trong `EventLoop` hoặc mọi bộ đệm bên ngoài Netty.

## 3. Cơ chế backpressure outbound của Netty

Netty cung cấp `WriteBufferWaterMark` gồm hai mốc: `low` và `high`. Khi lượng byte đang chờ ghi trong outbound buffer tăng vượt mốc cao, `Channel.isWritable()` có thể chuyển thành `false`. Khi lượng byte giảm xuống dưới mốc thấp, channel có thể trở về `true`, đồng thời pipeline nhận sự kiện thay đổi khả năng ghi.

Ví dụ:

```java
import io.netty.channel.WriteBufferWaterMark;

channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(32 * 1024, 128 * 1024)
);
```

- `low = 32 KiB`: mốc để khôi phục khả năng ghi sau thời gian bị chặn.
- `high = 128 KiB`: mốc cảnh báo backlog outbound đang cao.
- Hai mốc tạo **hysteresis**, tránh chuyển trạng thái liên tục khi số byte dao động sát một ngưỡng.

`WriteBufferWaterMark` là **ngưỡng điều tiết**, không phải giới hạn cứng toàn bộ bộ nhớ. Một message lớn hoặc dữ liệu ở các tầng khác vẫn có thể khiến mức sử dụng thực tế vượt ngưỡng.

Các API cần nhớ:

| API/sự kiện | Cách dùng |
| --- | --- |
| `channel.isWritable()` | Có nên tiếp tục đưa thêm data frame vào outbound buffer lúc này? |
| `channelWritabilityChanged(ctx)` | Nhận tín hiệu channel có thể ghi lại để tiếp tục drain queue |
| `channel.bytesBeforeUnwritable()` | Tham khảo dung lượng outbound còn lại trước khi chạm ngưỡng không ghi được |
| `channel.bytesBeforeWritable()` | Tham khảo số byte cần giải phóng trước khi có thể ghi lại |
| `ChannelFuture` của `write()/writeAndFlush()` | Nhận kết quả bất đồng bộ của thao tác ghi trong Netty |
| `channel.config().setAutoRead(false)` | Tạm ngừng đọc inbound; **không** giải quyết riêng backlog outbound khi broadcast |

Khi `isWritable() == false`, `write()` **không tự bị từ chối**. Nếu tiếp tục ghi bất chấp trạng thái này, ứng dụng vẫn có thể làm bộ đệm tăng lên. Vì vậy phải tự đặt chính sách điều tiết.

### 3.1. Đừng chờ `ChannelFuture` theo kiểu blocking

Sai trong `EventLoop`:

```java
// KHÔNG thực hiện trong handler Netty:
channel.writeAndFlush(frame).sync();
```

Thao tác đồng bộ như `sync()`/`await()` trong EventLoop có thể gây deadlock hoặc chặn luồng xử lý của nhiều kết nối. Thay vào đó:

```java
channel.writeAndFlush(frame)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

`ChannelFuture` hoàn tất thành công nghĩa là thao tác ghi đã hoàn thành ở mức Netty/transport tương ứng. Nó **không phải xác nhận ứng dụng client đã đọc, hiển thị hoặc lưu message**. Nếu cần bảo đảm xử lý nghiệp vụ, thiết kế cơ chế ACK và replay riêng ở tầng ứng dụng.

## 4. Chọn chính sách cho client chậm trước khi viết code

Không phải mọi luồng WebSocket đều cần cùng một mức bảo đảm giao hàng.

| Dữ liệu | Chính sách phù hợp | Lý do |
| --- | --- | --- |
| Giá thị trường hoặc trạng thái dashboard chỉ cần giá trị mới nhất | Gộp các cập nhật theo key, thay bản cũ bằng bản mới | Tránh gửi thông tin đã hết giá trị |
| Telemetry/biểu đồ thời gian thực mang tính best-effort | Bỏ cập nhật cũ hoặc lấy mẫu, có đếm số lần bỏ | Giữ độ trễ thấp, kiểm soát bộ nhớ |
| Chat, trạng thái đặt hàng, thông báo quan trọng | Giới hạn queue; nếu quá tải thì đóng kết nối, yêu cầu đồng bộ lại | Không được âm thầm làm mất một phần lịch sử có thứ tự |
| Dữ liệu bắt buộc giao đủ | Lưu bền vững, offset/sequence, ACK, reconnect/replay | WebSocket/TCP tự nó không xác nhận xử lý tại ứng dụng |

Trong ví dụ triển khai bên dưới, ta chọn chính sách **đóng client quá chậm** khi queue chạm giới hạn. Chính sách này dễ kiểm tra, bảo vệ các client khác và tránh gây nhầm lẫn về thứ tự message. Khi đóng, client có thể kết nối lại và lấy trạng thái mới hoặc replay theo thiết kế ứng dụng.

Nếu chọn drop/coalesce, phải làm trên **message nghiệp vụ hoàn chỉnh**, không tùy ý bỏ một `ContinuationWebSocketFrame` giữa chuỗi frame đã phát. Bỏ mảnh giữa có thể làm hỏng một WebSocket message.

## 5. Kiến trúc fanout có giới hạn cho từng kết nối

Một broadcaster tin cậy nên có ba tầng:

1. **Producer/fanout:** chuẩn bị payload một lần, chuyển tới từng subscriber mà không gọi I/O blocking.
2. **Hàng đợi theo client:** giữ các message chờ, đếm cả **byte và số message**; từ chối quá tải trước khi tạo thêm frame/`ByteBuf`.
3. **Outbound Netty:** chỉ `write` khi channel còn writable; `flush` theo lô; tiếp tục khi có `channelWritabilityChanged`.

Điểm tinh tế là producer có thể chạy trên luồng **khác** `EventLoop`. Nếu chỉ kiểm tra và thêm queue sau khi đã gửi `eventLoop().execute()`, hàng triệu tác vụ đang chờ có thể tích lũy **trước** khi bộ đếm queue được cập nhật. Giải pháp: **đặt chỗ quota ngay tại thời điểm nhận message**, rồi mới lập lịch thao tác trên EventLoop.

### 5.1. Quản lý quota của một client

Ví dụ Netty 4.1 sau giới hạn: payload tối đa 32 KiB, tối đa 256 KiB hoặc 128 message đang chờ xử lý theo client. Kích thước và hạn mức chỉ là giá trị minh họa, cần đo theo lưu lượng thực tế.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.ArrayDeque;
import java.util.concurrent.RejectedExecutionException;

final class ClientMailbox {
    static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private static final long MAX_STAGED_BYTES = 256 * 1024;
    private static final int MAX_STAGED_MESSAGES = 128;
    private static final int MAX_WRITES_PER_DRAIN = 32;

    private final Channel channel;
    private final ArrayDeque<byte[]> queue = new ArrayDeque<>();
    private final Object quotaLock = new Object();

    // guarded by quotaLock
    private long stagedBytes;
    private int stagedMessages;

    private volatile boolean closed;

    ClientMailbox(Channel channel) {
        this.channel = channel;
    }

    // Có thể được gọi từ producer thread bất kỳ.
    void offer(byte[] immutableUtf8) {
        if (immutableUtf8.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Message exceeds limit");
        }

        boolean admitted;
        synchronized (quotaLock) {
            admitted = !closed
                && stagedMessages < MAX_STAGED_MESSAGES
                && stagedBytes + immutableUtf8.length <= MAX_STAGED_BYTES;

            if (admitted) {
                stagedMessages++;
                stagedBytes += immutableUtf8.length;
            }
        }

        if (!admitted) {
            if (!closed) closeSlowClient();
            return;
        }

        try {
            channel.eventLoop().execute(() -> {
                if (closed || !channel.isActive()) {
                    releaseQuota(immutableUtf8);
                    return;
                }

                // Chỉ EventLoop sở hữu và sửa queue này.
                queue.addLast(immutableUtf8);
                drain();
            });
        } catch (RejectedExecutionException rejected) {
            releaseQuota(immutableUtf8);
            closeSlowClient();
        }
    }

    // Chỉ gọi trên EventLoop của channel.
    void drain() {
        if (closed || !channel.isActive()) {
            clearQueue();
            return;
        }

        int writes = 0;
        while (channel.isWritable()
                && !queue.isEmpty()
                && writes < MAX_WRITES_PER_DRAIN) {

            byte[] payload = queue.removeFirst();

            // Mỗi channel có ByteBuf riêng. Netty sở hữu frame
            // sau khi write(); không tự release frame đã write.
            TextWebSocketFrame frame = new TextWebSocketFrame(
                true, 0, Unpooled.copiedBuffer(payload));

            channel.write(frame)
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // Message đã chuyển sang outbound buffer của Netty.
            releaseQuota(payload);
            writes++;
        }

        if (writes > 0) channel.flush();

        // Nhường EventLoop xử lý tác vụ khác sau mỗi lô.
        if (!queue.isEmpty() && channel.isWritable()) {
            channel.eventLoop().execute(this::drain);
        }
        // Nếu chưa writable, chờ channelWritabilityChanged().
    }

    void onWritable() {
        // Gọi từ handler trên cùng EventLoop.
        if (channel.isWritable()) drain();
    }

    void onDisconnected() {
        // Gọi từ handler trên EventLoop; tác vụ offer tới sau
        // sẽ thấy closed và tự hoàn quota đã đặt chỗ.
        closed = true;
        clearQueue();
    }

    private void clearQueue() {
        byte[] payload;
        while ((payload = queue.pollFirst()) != null) {
            releaseQuota(payload);
        }
    }

    private void releaseQuota(byte[] payload) {
        synchronized (quotaLock) {
            stagedBytes -= payload.length;
            stagedMessages--;
        }
    }

    private void closeSlowClient() {
        closed = true;
        // close() an toàn khi gọi từ thread khác EventLoop:
        // Netty sẽ điều phối thao tác với channel.
        channel.close();
    }
}
```

Giải thích các lựa chọn trong code:

- `quotaLock` chỉ khóa việc tăng/giảm **bộ đếm ngắn hạn**; không khóa network I/O. Việc kiểm tra **cả byte và số message** tránh trường hợp hàng loạt message rỗng hoặc cực nhỏ vượt giới hạn đếm.
- `stagedBytes/stagedMessages` bao gồm message **đã được chấp nhận nhưng tác vụ chưa chạy** và message đang nằm trong `queue`. Khi chuyển vào Netty qua `write()`, quota được trả lại; phần đã chuyển tiếp được điều tiết bằng outbound watermarks.
- Mọi thao tác trên `ArrayDeque` xảy ra ở **EventLoop của chính channel**, không cần đồng bộ bổ sung cho queue.
- `MAX_WRITES_PER_DRAIN` tránh xử lý hàng nghìn message trong một callback duy nhất. Nếu channel tiếp tục writable, lượt drain tiếp theo được xếp vào EventLoop.
- `channel.write()` được gom rồi gọi `channel.flush()` một lần cho mỗi lô. Gọi `writeAndFlush()` trên từng message có thể tạo quá nhiều lần flush khi broadcast dày đặc.
- `Unpooled.copiedBuffer(payload)` tạo dữ liệu outbound riêng cho mỗi client; chuỗi byte `immutableUtf8` chia sẻ giữa các subscriber chỉ được **đọc**, không bị sửa. Khi tối ưu zero-copy phải hiểu rõ reference counting, `retainedDuplicate()` và quyền sở hữu buffer.
- `ChannelFutureListener.CLOSE_ON_FAILURE` đóng kết nối khi ghi lỗi. Các frame đã giao cho Netty được xử lý/release theo vòng đời outbound của channel. Các payload còn trong queue ứng dụng được dọn qua `onDisconnected()`.

**Giới hạn của ví dụ:** queue riêng mới bảo vệ từng client. Hệ thống production còn phải có quota tổng cho toàn máy chủ, chỉ số giám sát, nguồn dữ liệu bền vững nếu cần replay, chính sách lỗi/đóng rõ ràng và kiểm thử race/đứt kết nối. Với payload rất lớn, cần điều tiết ngay ở producer và cân nhắc chia thông điệp hoặc thiết kế streaming.

### 5.2. Fanout và tích hợp vào pipeline

Một hub lưu danh sách mailbox của các client đã hoàn thành WebSocket handshake:

```java
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class FanoutHub {
    private final Set<ClientMailbox> clients =
        ConcurrentHashMap.newKeySet();

    void subscribe(ClientMailbox mailbox) {
        clients.add(mailbox);
    }

    void unsubscribe(ClientMailbox mailbox) {
        clients.remove(mailbox);
    }

    void broadcast(String message) {
        byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);

        if (utf8.length > ClientMailbox.MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Broadcast is too large");
        }

        for (ClientMailbox client : clients) {
            client.offer(utf8);
        }
    }
}
```

Mỗi lần `broadcast()` chỉ mã hóa UTF-8 một lần. Từng mailbox tạo `TextWebSocketFrame` và `ByteBuf` của mình khi có quyền gửi, tiết kiệm bộ nhớ cho các message đang chờ so với việc tạo toàn bộ outbound frame từ trước.

Handler phía server chỉ đăng ký client **sau khi WebSocket handshake thành công**; sự kiện TCP `channelActive()` chưa có nghĩa là kết nối đã được nâng cấp lên WebSocket:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class SubscriberHandler extends ChannelInboundHandlerAdapter {
    private final FanoutHub hub;
    private ClientMailbox mailbox;

    SubscriberHandler(FanoutHub hub) {
        this.hub = hub;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
            mailbox = new ClientMailbox(ctx.channel());
            hub.subscribe(mailbox);
        }
        super.userEventTriggered(ctx, evt);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (mailbox != null) mailbox.onWritable();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cleanup();
    }

    private void cleanup() {
        if (mailbox != null) {
            hub.unsubscribe(mailbox);
            mailbox.onDisconnected();
            mailbox = null;
        }
    }
}
```

Đặt handler này **sau** `WebSocketServerProtocolHandler` để nhận sự kiện handshake. Mỗi `Channel` phải nhận **một instance `SubscriberHandler` riêng**, vì handler giữ field `mailbox`; không dùng `@Sharable` cho handler dạng này.

Ví dụ khởi tạo pipeline ở server:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class WsInitializer extends ChannelInitializer<SocketChannel> {
    private final FanoutHub hub;

    WsInitializer(FanoutHub hub) {
        this.hub = hub;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(32 * 1024, 128 * 1024));

        ChannelPipeline p = ch.pipeline();
        p.addLast(new HttpServerCodec());
        p.addLast(new HttpObjectAggregator(64 * 1024));
        p.addLast(new WebSocketServerProtocolHandler("/ws"));
        p.addLast(new SubscriberHandler(hub));
    }
}
```

`HttpObjectAggregator` ở đây chỉ gom **HTTP request trước handshake**. Nếu ứng dụng cần ghép các WebSocket data fragment đi vào từ client, phải cấu hình xử lý inbound tương ứng; điều đó là một vấn đề khác với việc điều tiết fanout outbound.

### 5.3. Dòng thời gian của một client chậm

```text
t0: Channel writable=true
    → producer gửi A, B, C; mailbox chuyển sang channel.write()

t1: outbound buffer vượt high watermark
    → Netty báo channelWritabilityChanged; isWritable=false

t2: producer tiếp tục phát D, E, F...
    → mailbox giữ message trong queue có quota hữu hạn
    → không tiếp tục write vào channel đang unwritable

t3: TCP/Netty tiêu thụ bớt outbound, thấp hơn low watermark
    → isWritable=true; channelWritabilityChanged
    → mailbox.drain() phát một lô, rồi flush()

t4: queue ứng dụng vượt giới hạn trước khi client hồi phục
    → từ chối thêm dữ liệu, đóng client theo chính sách
    → các client khác tiếp tục nhận bình thường
```

## 6. Điểm cần cảnh giác khi fanout song song

### 6.1. Thứ tự message trên từng kết nối

WebSocket/TCP giữ thứ tự **các frame đã thực sự được ghi vào cùng một Channel**. Nhưng nếu hai producer đồng thời gọi `broadcast(A)` và `broadcast(B)`, thứ tự hai lời gọi ở các luồng khác nhau không mặc nhiên tạo ra một thứ tự nghiệp vụ duy nhất trên toàn hệ thống.

Nếu mọi client phải thấy sự kiện theo thứ tự xác định, hãy gán `sequenceId` ở nguồn và tuần tự hóa sự kiện qua một dispatcher/broker trước bước fanout. Client cần có quy tắc khử trùng lặp, phát hiện khoảng trống và đồng bộ lại nếu có reconnect.

### 6.2. Không để client chậm chiếm EventLoop

Nhiều channel có thể dùng chung một `EventLoop`. Khi một handler chạy tính toán nặng hoặc I/O đồng bộ, tất cả channel gắn vào EventLoop đó bị ảnh hưởng. `drain()` nên ngắn, có ngân sách mỗi lượt và chỉ thực hiện thao tác Netty bất đồng bộ.

Các việc tốn tài nguyên như serialize JSON lớn, nén ứng dụng, truy vấn database, ghi file hoặc đọc broker blocking nên được xử lý trước fanout hoặc chuyển sang executor phù hợp. Tuy nhiên, chuyển sang executor cũng phải có **hàng đợi hữu hạn**, tránh dời backlog sang nơi khác.

### 6.3. Những API dễ bị hiểu nhầm

- `ChannelGroup.writeAndFlush(...)` thuận tiện để broadcast, nhưng nếu cần queue quota, coalesce, chính sách disconnect và số liệu theo từng client, vẫn cần điều phối riêng; một thao tác broadcast đơn giản không tự cung cấp slow-client policy.
- `AUTO_READ=false` giảm **dữ liệu inbound được đọc từ socket**; nó không ngăn một broadcaster khác liên tục ghi outbound tới client này.
- `ChannelTrafficShapingHandler` có thể hạn chế tốc độ traffic nhưng không thay thế ngân sách hàng đợi và chính sách khi downstream quá chậm.
- `writeAndFlush()` được gọi mà không kiểm tra `isWritable()` có thể tiếp tục làm backlog tăng.
- `writeBufferWaterMark` đo pending bytes theo cơ chế Netty, không là giới hạn cứng trên RAM, và không thể thay cho quota cấp ứng dụng.

## 7. Tính ngân sách bộ nhớ và tải hệ thống

Giả sử cấu hình minh họa:

| Tham số | Giá trị |
| --- | ---: |
| Queue ứng dụng tối đa mỗi client | 256 KiB |
| High watermark mỗi channel | 128 KiB |
| Message tối đa mỗi lần broadcast | 32 KiB |
| Số kết nối đồng thời | 10.000 |

Nếu mọi client cùng chậm, chỉ hai lớp đầu đã có quy mô lý thuyết khoảng:

```text
10.000 × (256 + 128) KiB
= 3.840.000 KiB
≈ 3,66 GiB
```

Đây **không phải upper bound chính xác**: outbound buffer có thể vượt high watermark, encoder/TLS/OS và đối tượng Java còn tốn tài nguyên khác. Quan trọng là giới hạn theo client **không đủ**; cần kiểm tra thêm ngân sách tổng cấp node và quy mô deploy.

Đặt ngưỡng dựa trên:

- Kích thước và tốc độ event thực tế, đỉnh burst, độ trễ chấp nhận được.
- Số kết nối mỗi node và ngân sách RAM.
- Chính sách replay/khả năng chịu mất message của từng loại dữ liệu.
- Đặc điểm RTT, băng thông, TCP congestion và tỷ lệ client có mạng yếu.

Ví dụ nếu dashboard chỉ cần trạng thái mới nhất, gửi 50 bản cập nhật cũ cho client vừa hồi phục thường kém hữu ích hơn gửi **snapshot mới nhất**, sau đó tiếp tục delta.

## 8. Quan sát hệ thống và kiểm thử

Một dashboard giám sát nên theo dõi ít nhất:

| Metric | Ý nghĩa |
| --- | --- |
| Số channel đang kết nối | Quy mô fanout |
| Số channel `isWritable()=false` | Tỷ lệ client đang gặp backpressure |
| Queue message/byte mỗi client, p95/p99 và giá trị lớn nhất | Mức độ tồn đọng và client bất thường |
| Số lần đóng vì slow client | Tác động của chính sách bảo vệ |
| Số message drop/coalesce, nếu áp dụng | Độ mất mát dữ liệu best-effort |
| Thời gian từ khi publish tới khi message được đưa vào outbound | Độ trễ queue ứng dụng |
| Kết quả `ChannelFuture`, lỗi write và reset kết nối | Sức khỏe đường gửi |
| EventLoop task delay, CPU và RAM của node | Liệu fanout đang quá tải tài nguyên chung |

Khi đọc metric, cần phân biệt thời điểm `write` hoàn tất với thời điểm client xử lý message. Không đặt tên một số liệu `deliveryLatency` nếu thực chất chỉ đo đến `ChannelFuture`.

### 8.1. Các bài kiểm thử cần có

| Kịch bản | Điều phải xác nhận |
| --- | --- |
| 10 client nhanh, 1 client chậm | Client nhanh tiếp tục nhận; backlog client chậm bị giới hạn |
| Client chậm rồi hồi phục | Nhận tiếp các message theo thứ tự sau sự kiện writable |
| Client không bao giờ hồi phục | Queue chạm quota, kết nối được đóng, bộ nhớ được thu hồi |
| Producer gửi đồng thời trên nhiều thread | Quota vẫn đúng, không lỗi dữ liệu; thứ tự nghiệp vụ được thiết kế rõ |
| 128 message rỗng hoặc cực nhỏ | Vẫn bị chặn bởi giới hạn **số message** |
| Message vượt 32 KiB | Producer nhận lỗi xác thực kích thước trước khi fanout |
| Disconnect khi còn tác vụ chờ trong EventLoop | Không leak reservation hoặc buffer, tác vụ đến muộn không ghi |
| Ghi thất bại | Listener đóng channel, cleanup chạy đúng |
| Nhiều channel cùng vượt watermark | RAM tổng của node vẫn trong ngân sách |
| Tốc độ producer lớn hơn tốc độ mạng trong thời gian dài | Policy được kích hoạt, không tăng bộ nhớ vô hạn |

`EmbeddedChannel` hữu ích để kiểm tra logic pipeline, writability và vòng đời message trong phạm vi Netty. Để kiểm tra client thực sự chậm, cần thêm **integration/load test qua socket thật** (có thể dùng network shaping để giảm băng thông và tăng RTT), vì `EmbeddedChannel` không tái hiện đầy đủ TCP send buffer, TLS và các tác động của mạng.

Một phép thử tải có ích: phát đều 100 message/giây, cho một nhóm client ngừng đọc socket trong một khoảng thời gian, đo queue p99, số channel unwritable, bộ nhớ, sự hồi phục của nhóm client nhanh và thời gian đóng slow client.

## 9. Những lỗi phổ biến và cách sửa

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| `writeAndFlush()` liên tục tới mọi client | Một số kết nối tích lũy outbound bytes | Kiểm tra writable, thêm queue quota/client |
| Tạo task EventLoop trước rồi mới tính quota | Task queue phình ra dù queue dữ liệu còn nhỏ | Đặt chỗ quota **trước** khi schedule |
| Chỉ giới hạn byte, không giới hạn count | Message rất nhỏ/rỗng tạo quá nhiều đối tượng | Giới hạn cả byte và số message |
| Lưu một `WebSocketFrame` rồi gửi lại cho nhiều channel | Sai ownership/reference count hoặc double release | Tạo frame riêng hoặc dùng retain/duplicate đúng cách |
| Dùng `sync()` trong handler | Chặn EventLoop, có thể gây deadlock | Dùng listener bất đồng bộ |
| Drop các fragment ngẫu nhiên | Hỏng message WebSocket | Coalesce/drop theo đơn vị message nghiệp vụ |
| Coi write future là ACK client | Tưởng giao thành công dù client chưa xử lý | Sequence, ACK, replay ở tầng ứng dụng |
| Không dọn queue khi disconnect | Giữ payload và reservation lâu hơn cần thiết | Cleanup khi `channelInactive()/handlerRemoved()` |
| Không đo tổng quota của node | Hàng nghìn queue “nhỏ” vẫn tốn nhiều GiB | Giới hạn toàn node, scale và kiểm thử tải |

## 10. Checklist triển khai và câu hỏi ôn tập

Trước khi đưa fanout WebSocket vào vận hành, hãy bảo đảm:

1. Payload có kích thước tối đa và chính sách dữ liệu rõ ràng (lossless, best-effort, latest-state).
2. Mỗi channel có queue riêng, giới hạn theo byte **và** số message; producer không thể enqueue vô hạn tác vụ.
3. Watermarks phù hợp với RAM và số connection; `channelWritabilityChanged` kích hoạt drain trở lại.
4. Công việc gửi bất đồng bộ, không chặn EventLoop; `write`/`flush` được gom thành lô hợp lý.
5. Message và `ByteBuf` có quyền sở hữu rõ; disconnect hoặc lỗi ghi đều dọn tài nguyên.
6. Có metric và test cho client chậm, ngắt kết nối, burst, nhiều producer, race và giới hạn tổng.

Tự trả lời:

- Vì sao `isWritable() == false` không ngăn `channel.write()` tiếp tục nhận thêm dữ liệu?
- Vì sao đặt quota sau `eventLoop().execute()` là không đủ khi producer phát rất nhanh?
- Hệ thống bảng giá nên làm gì khác hệ thống chat khi client chậm?
- Đóng một client quá chậm có bảo đảm message đã được xử lý ở phía client chưa?
- Đặt `high=128 KiB` có nghĩa mỗi client chắc chắn không bao giờ tiêu thụ quá 128 KiB RAM không?
- `setAutoRead(false)` có giải quyết được một subscriber nhận outbound chậm không?

### Tài liệu tham khảo

- **Netty 4.1 API:** `Channel.isWritable()`, `Channel.bytesBeforeUnwritable()`, `Channel.bytesBeforeWritable()`, `ChannelInboundHandler.channelWritabilityChanged()`, `ChannelConfig.setWriteBufferWaterMark()`, `WriteBufferWaterMark`.
- **Netty 4.1 API:** `ChannelFuture`, `ChannelFutureListener`, `WebSocketServerProtocolHandler.HandshakeComplete`, `TextWebSocketFrame` và `ByteBuf`.
- **RFC 6455:** WebSocket frame, fragmentation, control frames, close handshake. 
- **Lưu ý triển khai:** số liệu, hạn mức và chính sách trong bài là ví dụ để học; chọn thông số production bằng đo đạc tải thực tế của dịch vụ.
