# channelActive và channelInactive

> **Chương: Channel và vòng đời**  
> Bài học thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là hiểu chính xác hai sự kiện vòng đời `channelActive` và `channelInactive`, cách chúng xuất hiện trên client/server TCP, cách quản lý tài nguyên của mỗi kết nối, và quan hệ với `EventLoop`, `ChannelPipeline`, TLS, `ByteBuf`, backpressure và kiểm thử `EmbeddedChannel`.

## 1. Hai callback giải quyết việc gì?

Với một server TCP dùng Netty, mỗi kết nối đã được accept thường có một `SocketChannel` và một `ChannelPipeline` riêng. Kết nối không tồn tại mãi: có thể vừa được mở, đang trao đổi dữ liệu, gặp lỗi, bị đóng cục bộ hoặc bị peer ngắt.

`ChannelInboundHandler` cung cấp hai callback quan trọng để ứng dụng phản ứng với những chuyển trạng thái đó:

- **`channelActive(ChannelHandlerContext ctx)`:** Netty thông báo `Channel` **đã chuyển sang trạng thái active**. Với TCP socket client/server thông thường, đây là thời điểm kết nối TCP đã hoạt động để giao tiếp I/O.
- **`channelInactive(ChannelHandlerContext ctx)`:** Netty thông báo `Channel` **đã chuyển sang trạng thái inactive**. Với TCP socket thông thường, kết nối ấy không còn hoạt động như trước; ứng dụng cần dọn trạng thái và ngừng xử lý trên channel đó.

Đây là các sự kiện về **vòng đời của Channel**, không phải sự kiện “người dùng đăng nhập” hay “giao thức đã hoàn thành bắt tay bảo mật”.

Ví dụ gateway thiết bị:

1. Khi child TCP Channel active, ứng dụng ghi nhận một kết nối mới và bắt đầu theo dõi thời gian hoạt động.
2. Client gửi các frame nhị phân. Decoder và handler nghiệp vụ xử lý trên worker `EventLoop`.
3. Thiết bị ngắt kết nối. Handler nhận `channelInactive` và xóa session, hủy timeout, cập nhật bộ đếm.
4. Nếu thiết bị kết nối lại, Netty tạo **một child Channel mới** với vòng đời mới; không mở lại Channel cũ đã đóng.

**Quy tắc cốt lõi:** `channelActive` phù hợp để **khởi tạo trạng thái theo kết nối**, `channelInactive` phù hợp để **dọn trạng thái theo kết nối**. Logic phải xử lý được trường hợp kết nối đóng rất sớm và trường hợp chưa bao giờ thiết lập được TCP.

## 2. Channel active khác registered, TLS-ready và authenticated

### 2.1. Các khái niệm thường bị gộp làm một

| Trạng thái/sự kiện | Câu hỏi nó trả lời | Điều **chưa** được bảo đảm |
|---|---|---|
| `channelRegistered` | Channel đã được đăng ký với `EventLoop` chưa? | TCP đã kết nối, TLS đã hoàn tất |
| `channelActive` | Channel đã trở nên active theo transport chưa? | TLS thành công, ứng dụng đã xác thực |
| `SslHandshakeCompletionEvent` thành công hoặc `SslHandler.handshakeFuture()` thành công | TLS handshake đã thành công chưa? | Token/thiết bị đã được ứng dụng cấp quyền |
| Handler xác thực nghiệp vụ báo thành công | Đã đủ điều kiện xử lý nghiệp vụ chưa? | Kết nối sẽ sống mãi hoặc không gặp lỗi |
| `channelInactive` | Channel đã mất trạng thái active chưa? | Nguyên nhân cụ thể là peer đóng bình thường |
| `channelUnregistered` | Channel còn đăng ký với EventLoop không? | Đã biết nguyên nhân mất kết nối |

Có thể xem một kết nối đi qua **nhiều lớp readiness**:

~~~text
Channel được tạo
   ↓
Channel đăng ký với EventLoop
   ↓
TCP Channel active
   ↓
TLS handshake thành công       [nếu dùng TLS]
   ↓
Đăng nhập / xác thực thành công [nếu giao thức yêu cầu]
   ↓
Sẵn sàng xử lý yêu cầu nghiệp vụ
~~~

Không nên dùng một biến boolean `connected` để thay thế toàn bộ các trạng thái này. Một TCP Channel active có thể đang chờ client gửi chứng thư, có thể vừa bị từ chối xác thực hoặc đã được đánh dấu đang drain để chuẩn bị shutdown.

### 2.2. Diễn tiến điển hình ở TCP server

~~~mermaid
sequenceDiagram
    participant C as Client TCP
    participant B as Boss EventLoop
    participant W as Worker EventLoop
    participant P as Child ChannelPipeline

    C->>B: TCP connect
    B->>B: Accept child SocketChannel
    B->>W: Đăng ký child Channel
    W->>P: channelRegistered
    W->>P: channelActive
    Note over P: TCP đã active; TLS/auth có thể chưa xong
    C->>W: Bytes từ socket
    W->>P: channelRead / channelReadComplete
    P-->>C: writeAndFlush (bất đồng bộ)
    C->>W: FIN hoặc mất kết nối được phát hiện
    W->>P: channelInactive
    W->>P: channelUnregistered (khi deregister)
~~~

Đây là **luồng phổ biến** của một child TCP Channel. Thứ tự chi tiết một số callback còn phụ thuộc cách thêm handler, transport và nguyên nhân đóng; ứng dụng không nên suy luận rằng mọi Channel đều phải đi qua đầy đủ mọi mốc.

Đặc biệt, nếu TCP client **connect thất bại trước khi active**, sẽ không có một lần `channelActive` thành công để ứng dụng “đảo ngược” bằng `channelInactive`. Xử lý connect failure bằng chính `ChannelFuture`/`ChannelFutureListener` của thao tác kết nối và dọn tài nguyên đã tạo.

### 2.3. TCP listener và UDP cũng có trạng thái active

- `ServerChannel` (listener) có thể phát `channelActive` sau khi bind thành công. Điều này nói listener đã sẵn sàng nhận kết nối, **không** nói có một client nào đã kết nối.
- TCP **child Channel** phát `channelActive` trong vòng đời của kết nối riêng. Khi muốn đếm client, đặt handler ở `ServerBootstrap.childHandler(...)`.
- Với UDP `DatagramChannel`, active thường gắn với trạng thái bind/hoạt động của datagram channel. Một Channel có thể phục vụ nhiều peer; `channelActive` không có nghĩa có một UDP peer mới. Muốn theo dõi thiết bị UDP phải quản lý state theo địa chỉ/định danh giao thức.

Vì vậy, phải đặt cùng một callback vào đúng **loại Channel** trước khi diễn giải ý nghĩa nghiệp vụ của nó.

## 3. Đọc chính xác các callback trong ChannelPipeline

Có thể triển khai callback bằng `ChannelInboundHandlerAdapter`, `ChannelDuplexHandler` hoặc handler inbound phù hợp:

~~~java
public final class LifecycleHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Được gọi khi channel trở nên active.
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Được gọi khi channel không còn active.
        ctx.fireChannelInactive();
    }
}
~~~

Hai lệnh `ctx.fireChannelActive()` và `ctx.fireChannelInactive()` **chuyển tiếp sự kiện inbound** cho các handler tiếp theo trong pipeline. Với `ChannelInboundHandlerAdapter`, nếu override callback và không gọi `fire...`, bạn có thể vô tình chặn handler phía sau nhận thông báo vòng đời.

Ví dụ một pipeline:

~~~text
HEAD
  ↓ inbound
ConnectionMetricHandler
  ↓
SslHandler (nếu có TLS)
  ↓
FrameDecoder
  ↓
AuthenticationHandler
  ↓
BusinessHandler
  ↓
TAIL
~~~

Nếu `ConnectionMetricHandler.channelActive()` không gọi `ctx.fireChannelActive()`, những handler phía sau có thể không thấy event. Một handler đôi khi cố ý kết thúc propagation theo thiết kế, nhưng đó cần là quyết định có lý do, không phải vì quên lời gọi.

**Lưu ý:** Netty có các implementation handler khác nhau với hành vi mặc định khác nhau. Khi override callback, hãy kiểm tra hợp đồng của lớp cha. Với `ChannelInboundHandlerAdapter`, dùng `ctx.fire...` là quy tắc dễ quan sát và an toàn cho event forwarding.

### 3.1. Không lẫn `channelActive` với `channelRead`

`channelActive` là **sự kiện vòng đời**, không chứa inbound message. Dữ liệu đến qua `channelRead(ctx, msg)`, có thể là `ByteBuf`, một frame đã giải mã hoặc đối tượng do codec tạo.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // Có thể khởi tạo session/timeout hoặc gửi lời chào
    // nếu giao thức cho phép gửi ngay khi TCP active.
    ctx.fireChannelActive();
}

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Xử lý hoặc chuyển tiếp message đã nhận.
    ctx.fireChannelRead(msg);
}
~~~

Nếu tiêu thụ `ByteBuf` ở `channelRead` thì handler phải tuân thủ ownership/release; nếu chỉ chuyển tiếp, không tự release message đã giao cho handler tiếp theo. Hai callback vòng đời **không** tự cấp phát/giải phóng toàn bộ `ByteBuf` giúp bạn.

### 3.2. `channelInactive` khác `exceptionCaught`

`exceptionCaught(ctx, cause)` cho biết có exception được chuyển qua pipeline; `channelInactive` báo trạng thái Channel không còn active. Một exception **không nhất thiết** khiến Channel đóng ngay lập tức; một kết nối đóng bình thường có thể **không có exception**.

Một cách xử lý phổ biến:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Ghi log/metric có kiểm soát rồi đóng nếu lỗi là fatal.
    ctx.close(); // Bất đồng bộ; channelInactive sẽ xuất hiện khi đóng.
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    // Cleanup dùng chung cho nhiều nguyên nhân đóng.
    cleanupSession(ctx.channel());
    ctx.fireChannelInactive();
}
~~~

Không đặt **toàn bộ** cleanup chỉ trong `exceptionCaught`: peer có thể đóng kết nối TCP bình thường và không gửi exception tới handler. Ngược lại, một thao tác thất bại trước khi Channel được active có thể phải cleanup ở future/đường khởi tạo. `cleanupSession` ở ví dụ trên là phương thức ứng dụng tự định nghĩa.

## 4. Khi nào channelActive chạy?

### 4.1. TCP client connect thành công

Với client dùng `Bootstrap`:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new LifecycleHandler());
        }
    });

ChannelFuture connection = bootstrap.connect("127.0.0.1", 9000);
connection.addListener((ChannelFuture future) -> {
    if (future.isSuccess()) {
        // TCP connect đã thành công; không suy ra TLS/auth đã xong.
        Channel connected = future.channel();
        onConnected(connected);
    } else {
        // Đường kết nối thất bại có thể không phát channelActive.
        onConnectFailed(future.cause());
    }
});
~~~

`onConnected` và `onConnectFailed` là callback ứng dụng minh họa; cần định nghĩa ở mã thực. Cơ chế đăng ký và kết nối có thể bất đồng bộ, callback future không thay thế việc thiết kế pipeline lifecycle.

**Thực hành:** không tạo một “session đã xác thực” ngay trong `onConnected` nếu ứng dụng còn yêu cầu TLS handshake hoặc token. Nên có state rõ như `TCP_ACTIVE`, `TLS_READY`, `AUTHENTICATED`.

### 4.2. TCP server đã accept child

Với server:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LifecycleHandler())
                .addLast(new ApplicationHandler());
        }
    });
~~~

Listener dùng boss EventLoop; child thường đăng ký với worker EventLoop. `LifecycleHandler.channelActive` ở **child pipeline** mới mang nghĩa “TCP client này đã active”.

Nếu đặt handler vào `ServerBootstrap.handler(...)` thay vì `childHandler(...)`, bạn sẽ quan sát vòng đời parent listener, không phải vòng đời mỗi client. Đây là nguyên nhân rất thường gặp khi chương trình chỉ log một lần active dù có nhiều kết nối.

### 4.3. Không nên làm gì trong channelActive?

Đó là callback thường chạy trên I/O EventLoop; mỗi loop có thể phục vụ nhiều Channel. Tránh:

- Truy vấn JDBC đồng bộ hoặc gọi HTTP client blocking.
- `Thread.sleep(...)`, `Future.get()`, `ChannelFuture.sync()` ngay trên loop.
- Ghi log đồng bộ với khối lượng lớn, đọc tệp chặn hoặc nén dữ liệu lớn.
- Tự tạo một `Thread` mới cho mỗi kết nối nếu không có lý do và giới hạn.
- Giữ `ByteBuf` sau callback mà chưa làm rõ ownership.

Công việc phù hợp: khởi tạo state nhẹ, tăng counter, đăng ký một timeout, ghi metric, thiết lập điều kiện đọc/ghi hoặc gửi handshake cấp ứng dụng **theo đúng protocol**.

## 5. Khi nào channelInactive chạy?

Với TCP, những tình huống phổ biến dẫn đến inactive là:

| Tình huống | Ví dụ | Phản ứng |
|---|---|---|
| Peer đóng kết nối bình thường | Client gửi FIN rồi đóng socket | Thu hồi session, hủy timer, giảm counter |
| Server chủ động đóng | `ctx.close()`, giới hạn kết nối, shutdown | Cleanup như mọi đường đóng khác |
| Lỗi I/O khiến Channel đóng | Connection reset/lỗi socket | Ghi nhận lỗi nếu có, cleanup |
| Read timeout/idle policy chủ động đóng | Handler xử lý idle event rồi gọi `close()` | Phân loại lý do, hủy tác vụ |
| TLS handshake thất bại và pipeline đóng Channel | Chứng thư hoặc handshake lỗi | Không đánh dấu kết nối là đã xác thực |
| Client reconnect | Một Channel cũ đóng, Channel mới được tạo | Session và state không chuyển tự động |

**Không kết luận “client đã gửi lệnh logout” chỉ từ `channelInactive`.** Nguyên nhân mất kết nối có thể là chủ động từ server, lỗi mạng, timeout hoặc đóng bình thường. Nếu nghiệp vụ cần phân biệt, hãy ghi lại một **close reason** khi ứng dụng tự quyết định đóng và kết hợp thêm lỗi/timeout quan sát được. Không phải mọi sự cố TCP đều xác định được nguyên nhân chính xác ở tầng ứng dụng.

### 5.1. Đóng bất đồng bộ và closeFuture

~~~java
ChannelFuture closeOperation = channel.close();

closeOperation.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        // Phân tích lỗi thao tác đóng nếu có.
    }
});
~~~

`channel.close()` là thao tác có future. `channel.closeFuture()` là future báo Channel đã đóng, hữu ích để bên quản trị chờ ngừng hoạt động. Trong các thiết kế thông thường, callback `channelInactive` sẽ được pipeline xử lý khi Channel chuyển sang inactive; không nên viết business logic dựa trên một thứ tự chính xác giữa mọi listener/future/callback trong mọi trường hợp.

Không gọi `closeFuture().sync()` từ chính event loop đang cần hoàn thành việc đóng: điều đó có thể khóa tiến trình hoặc bị Netty phát hiện. Dùng listener hoặc await trên luồng quản trị bên ngoài I/O loop khi thật sự cần.

### 5.2. TCP half-close là ngoại lệ cần hiểu

TCP hỗ trợ **half-close**: phía gửi ngừng gửi (FIN) nhưng phía còn lại vẫn có thể gửi dữ liệu trong một thời gian. Với Netty TCP Channel, nếu bật chính sách cho phép half-closure (ví dụ `ChannelOption.ALLOW_HALF_CLOSURE` khi transport hỗ trợ), việc peer đóng chiều input có thể phát sự kiện người dùng như `ChannelInputShutdownEvent` trong `userEventTriggered` thay vì lập tức đóng toàn bộ Channel.

Ví dụ xử lý ý tưởng:

~~~java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof ChannelInputShutdownEvent) {
        // Peer đã ngừng gửi; có thể flush nốt outbound data.
        // Quyết định lúc nào đóng cả Channel theo protocol.
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Không xem mọi FIN là một `channelInactive` tức thì nếu hệ thống đã chủ động bật half-close. **`channelInactive` biểu đạt Channel không còn active**, còn sự kiện tắt input chỉ thể hiện một nửa kết nối TCP đã kết thúc. Với TLS, half-close cần xem xét riêng quy ước đóng phiên bảo mật; không áp dụng ví dụ thuần TCP một cách máy móc.

## 6. Thiết kế trạng thái kết nối gọn và an toàn

Một TCP session có thể cần:

- Thời điểm `channelActive` để tính thời lượng kết nối;
- Định danh phiên và thông tin thiết bị/client sau xác thực;
- Bộ đếm messages/bytes, thời gian hoạt động gần nhất;
- Timer cho heartbeat/authentication timeout;
- Tác vụ nghiệp vụ đang chạy hoặc queue chờ phản hồi;
- Cờ draining/close reason để quản lý shutdown.

**Tránh đặt tất cả state mutable của mọi client vào field của một `@Sharable` handler** nếu không bảo vệ đồng thời. Cùng một handler instance có thể được gọi trên nhiều EventLoop.

Với state chỉ thuộc một Channel, `Channel.attr(AttributeKey<T>)` là một lựa chọn:

~~~java
private static final AttributeKey<Session> SESSION =
    AttributeKey.valueOf("demo.lifecycle.session");

// Khởi tạo khi active:
ctx.channel().attr(SESSION).set(new Session(System.nanoTime()));

// Thu hồi khi inactive:
Session removed = ctx.channel().attr(SESSION).getAndSet(null);
if (removed != null) {
    removed.cancelTimers();
}
~~~

Đây là ví dụ mô hình hóa: `Session` và `cancelTimers()` là lớp/phương thức ứng dụng. `getAndSet(null)` giúp lấy và xóa tham chiếu theo cách tránh cleanup hai lần bởi các nhánh ứng dụng khác, nhưng vẫn phải bảo đảm các thành phần thực hiện cleanup **an toàn khi gọi lặp**.

### 6.1. Dọn tài nguyên đúng thứ tự

Một trình tự hợp lý khi Channel inactive:

1. Đánh dấu kết nối không còn được nhận thêm công việc mới.
2. Hủy timer, heartbeat, task định kỳ gắn với Channel.
3. Đánh dấu kết quả bất đồng bộ đến muộn là không còn hợp lệ; giảm số tác vụ đang chờ nếu có hợp đồng hủy.
4. Thu hồi state và tham chiếu của phiên, xóa khỏi registry/group theo cơ chế phù hợp.
5. Cập nhật số kết nối đang active và chỉ số thời lượng.
6. Chuyển tiếp `channelInactive` cho phần còn lại của pipeline.

Không nên đợi database trả lời đồng bộ trong `channelInactive`. Nếu cần lưu lịch sử phiên, hãy enqueue công việc sang executor/dịch vụ thích hợp có giới hạn; việc dọn local state phải không phụ thuộc một I/O chậm ngoài mạng.

### 6.2. Cleanup cần idempotent

Nếu code chủ động gọi `close()` ở nhiều nhánh lỗi, một kết nối có thể đồng thời có timeout, ghi thất bại và peer disconnect. Đừng dùng nhiều nhánh cùng giảm counter mà không kiểm tra đã giảm chưa.

Ý tưởng tốt là gắn một marker/session riêng vào Channel và khi cleanup, **lấy rồi xóa** marker:

~~~java
Session session = ctx.channel().attr(SESSION).getAndSet(null);
if (session != null) {
    activeConnectionCount.decrementAndGet();
    session.cleanup();
}
~~~

Nếu một phiên chưa bao giờ được ghi nhận là active, không được giảm `activeConnectionCount`. Tình huống này xảy ra tự nhiên ở các kết nối bị từ chối hoặc `connect()` thất bại trước khi active.

## 7. Ví dụ thực hành: server đếm kết nối đang active

Ví dụ sau sử dụng Netty 4.1.x, Java 11+ và Java NIO transport. Server TCP echo theo dòng để người học dễ gửi yêu cầu, đồng thời có handler:

- Tạo trạng thái phiên trong `channelActive`;
- Theo dõi số Channel active bằng `AtomicInteger`;
- Ghi nhận thời lượng khi `channelInactive`;
- Xóa trạng thái bằng `getAndSet(null)` để cleanup không lặp;
- Dùng `ChannelGroup` giữ registry các child Channel và đóng chúng khi shutdown;
- Giữ logic đọc/ghi ngắn trên worker EventLoop.

Lưu mã thành `LifecycleEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class LifecycleEchoServer {
    private static final int PORT = 9000;
    private static final AtomicInteger ACTIVE_CLIENTS = new AtomicInteger();
    private static final LongAdder CLOSED_CLIENTS = new LongAdder();

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final AttributeKey<Long> ACTIVE_SINCE =
        AttributeKey.valueOf("lifecycle.demo.activeSinceNanos");

    private static final class ClientLifecycleHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel client = ctx.channel();

            // Mốc monotonic để tính thời lượng, không phải thời gian lịch.
            client.attr(ACTIVE_SINCE).set(System.nanoTime());
            ACTIVE_CLIENTS.incrementAndGet();

            // ChannelGroup tự xóa tham chiếu khi Channel đã đóng.
            CHILDREN.add(client);

            // Handler inbound phía sau vẫn cần thấy lifecycle event.
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            try {
                Long startedAt = ctx.channel()
                    .attr(ACTIVE_SINCE).getAndSet(null);

                if (startedAt != null) {
                    long livedNanos = System.nanoTime() - startedAt;
                    ACTIVE_CLIENTS.decrementAndGet();
                    CLOSED_CLIENTS.increment();

                    // Production: gửi metrics vào collector không blocking.
                    // livedNanos có thể dùng cho histogram lifetime.
                    if (livedNanos < 0) {
                        // Trường hợp cực hiếm: không dùng duration âm.
                        livedNanos = 0;
                    }
                }
            } finally {
                ctx.fireChannelInactive();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable error) {
            // Production: ghi metrics/log theo loại lỗi, không log payload nhạy cảm.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel serverChannel = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("lifecycle",
                                new ClientLifecycleHandler())
                            .addLast("framing",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String line) {
                                        ctx.writeAndFlush(
                                            "echo: " + line + "\n"
                                        ).addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE
                                        );
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        ctx.close();
                                    }
                                });
                    }
                });

            serverChannel = server.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println(
                "Listening: " + serverChannel.localAddress()
            );
            serverChannel.closeFuture().sync();
        } finally {
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }

            // Dọn client còn hoạt động trước khi tắt worker loops.
            CHILDREN.close().awaitUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // In ở main thread sau shutdown, không block I/O handler.
            System.out.println(
                "active=" + ACTIVE_CLIENTS.get()
                + ", closed=" + CLOSED_CLIENTS.sum()
            );
        }
    }
}
~~~

### 7.1. Các điểm quan trọng trong code

- `ClientLifecycleHandler` được tạo **mới cho mỗi child**; `ACTIVE_CLIENTS` và `CLOSED_CLIENTS` dùng kiểu dữ liệu an toàn khi nhiều worker loop cùng cập nhật.
- `ACTIVE_SINCE` là attribute thuộc **từng Channel**, không phải một biến thời gian dùng chung giữa client.
- Trong `channelActive`, tăng counter và đưa child vào `CHILDREN`. Một client khác được accept sẽ có callback riêng trên child riêng.
- Trong `channelInactive`, `getAndSet(null)` giúp chỉ giảm counter khi đã có mốc active. Từ đó tránh giảm vì một nhánh cleanup khác đã xóa marker.
- `ctx.fireChannelActive()` và `ctx.fireChannelInactive()` chuyển event cho các handler tiếp theo. Không có chúng, event có thể bị chặn ở handler này.
- `LineBasedFrameDecoder` bảo vệ kích thước frame; một TCP read không tương đương một message hoàn chỉnh.
- `writeAndFlush` trả future, và `CLOSE_ON_FAILURE` xử lý lỗi ghi bằng cách đóng kết nối. Không có nghĩa remote application đã xử lý phản hồi.
- `CHILDREN.close()` là cleanup **đóng ngay** để phục vụ demo; hệ thống production cần thời gian drain và chính sách hoàn tất request.
- `System.out.println` chỉ chạy từ `main` sau bind/shutdown; không tạo I/O logging đồng bộ cho mỗi lifecycle callback.

Giới hạn: ví dụ chưa cấu hình TLS, xác thực, idle timeout, quota kết nối hoặc metrics exporter. Bộ đếm active có thể trở về 0 khi shutdown hoàn tất; không suy ra giá trị từ code nếu chưa chạy kiểm thử thực tế.

### 7.2. Thử kết nối và ngắt kết nối

Chạy server, sau đó mở một TCP client đơn giản:

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LifecycleClientProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            OutputStreamWriter out = new OutputStreamWriter(
                socket.getOutputStream(), StandardCharsets.UTF_8);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("hello\n");
            out.flush();

            String reply = in.readLine();
            if (!"echo: hello".equals(reply)) {
                throw new AssertionError("Wrong echo: " + reply);
            }
            System.out.println("response=" + reply);
        } // Socket.close() khiến server quan sát việc client rời đi.
    }
}
~~~

Chạy nhiều client và thử đóng ở thời điểm khác nhau. Trong ứng dụng thật, dùng metrics/gauge của `ACTIVE_CLIENTS` và counter `CLOSED_CLIENTS` để quan sát thay vì log từng client từ EventLoop.

**Kỳ vọng logic:** khi một child active, gauge tăng; khi child inactive và marker được thu hồi, gauge giảm. Đây là hành vi được thiết kế trong code; cần chạy integration test với socket thật để xác minh trong môi trường cụ thể.

### 7.3. Vì sao dùng ChannelGroup?

`ChannelGroup` giúp quản lý tập nhiều child Channel. Một `DefaultChannelGroup` tự loại bỏ những channel đã đóng khỏi tập; vì vậy khi server shutdown, bạn có thể đóng tất cả child còn lại. Đây là tiện ích quản lý kết nối, không phải cơ chế chống quá tải toàn diện.

Không coi đóng parent listener là đủ để dừng các child. Trong production, khi cần graceful shutdown:

1. Đóng listener để ngừng accept;
2. Dừng nhận yêu cầu mới, xử lý phản hồi đã nhận trong thời hạn nhất định;
3. Đóng các child còn mở;
4. Hủy timeout/worker task và shutdown boss/worker EventLoopGroups.

## 8. TLS: TCP active chưa có nghĩa handshake thành công

Khi dùng TLS, pipeline thường đặt `SslHandler` trước decoder giao thức ứng dụng:

~~~java
child.pipeline()
    .addLast("tls", sslContext.newHandler(child.alloc()))
    .addLast("lifecycle", new LifecycleHandler())
    .addLast("protocol", new MyProtocolDecoder())
    .addLast("business", new ApplicationHandler());
~~~

`sslContext` là đối tượng `SslContext` đã được cấu hình chứng thư/trust; `MyProtocolDecoder` và `ApplicationHandler` là lớp do ứng dụng định nghĩa. Với kết nối TLS, xử lý dữ liệu nghiệp vụ phải tuân thủ điều kiện handshake và xác thực.

Một handler có thể theo dõi sự kiện:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent handshake =
            (SslHandshakeCompletionEvent) evt;

        if (handshake.isSuccess()) {
            // TLS đã sẵn sàng; tiếp tục authentication ứng dụng.
        } else {
            // TLS thất bại; không coi session đã đăng nhập.
            ctx.close();
        }
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Cần import `SslHandshakeCompletionEvent`. Có thể theo dõi `SslHandler.handshakeFuture()` thay thế; hai cách đều thể hiện trạng thái bảo mật riêng với TCP active. **`channelInactive` có thể xảy ra trước khi TLS handshake xong**, ví dụ client cắt kết nối sớm; cleanup phải chịu được session chưa được xác thực.

Không gửi dữ liệu bí mật chỉ vì `channelActive` được gọi. Nên thiết kế mốc **TCP_ACTIVE → TLS_READY → AUTHENTICATED** và loại bỏ mọi đường xử lý dữ liệu ứng dụng vượt qua bước kiểm tra tương ứng.

## 9. Idle timeout không đồng nghĩa inactive

Ứng dụng có thể muốn đóng những kết nối TCP không gửi/nhận dữ liệu trong khoảng thời gian nhất định. Netty cung cấp `IdleStateHandler` để phát các sự kiện `IdleStateEvent` qua `userEventTriggered`, nhưng **handler này tự nó không nhất thiết đóng channel**.

Ví dụ:

~~~java
ch.pipeline()
    .addLast("idle", new IdleStateHandler(60, 0, 0))
    .addLast("idleClose", new ChannelInboundHandlerAdapter() {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) evt;
                if (idle.state() == IdleState.READER_IDLE) {
                    ctx.close(); // Chính sách ứng dụng: đóng khi đọc idle.
                }
            }
            ctx.fireUserEventTriggered(evt);
        }
    });
~~~

Các import liên quan từ `io.netty.handler.timeout`. Khi `ctx.close()` hoàn thành và Channel chuyển inactive, `channelInactive` sẽ xử lý cleanup như những trường hợp đóng khác. Không giảm counter ngay trong cả idle callback **và** inactive callback nếu cả hai cùng xử lý cùng một session.

**Cần phân biệt:** chỉ không có dữ liệu inbound trong 60 giây không chắc client chết. Với WebSocket hoặc IoT protocol có heartbeat riêng, thiết kế timeout dựa trên SLA, heartbeat và giao thức thực tế.

## 10. Đối phó với task bất đồng bộ hoàn tất sau khi channelInactive

Một lỗi khó phát hiện xảy ra khi handler nhận request, gửi công việc sang executor nghiệp vụ rồi client đóng kết nối trước khi công việc hoàn tất:

~~~text
T0  channelActive: có Session A
T1  channelRead: request 42 → gửi sang worker pool
T2  channelInactive: Session A được cleanup
T3  worker pool trả kết quả request 42
T4  callback cố ghi vào Channel đã đóng
~~~

Nếu callback giữ `ByteBuf` hoặc session state đã release, còn có nguy cơ memory leak/use-after-release. Cần áp dụng quy ước:

- Sao chép payload hoặc `retain()` có kiểm soát trước khi offload; release đầy đủ ở đường hoàn tất/hủy/lỗi.
- Dùng request ID/correlation ID và đánh dấu request đang chờ; hủy hoặc bỏ kết quả đến muộn nếu session đã kết thúc.
- Khi cần cập nhật trạng thái Channel, chuyển công việc về event loop gắn với Channel và kiểm tra điều kiện hiện tại trước khi ghi.
- Giới hạn queue và concurrency của worker pool, tránh quá tải khi client kết nối/ngắt liên tục.
- Không block event loop để chờ worker pool trong `channelInactive`.

Mã ý tưởng (các API nghiệp vụ ở đây chưa định nghĩa):

~~~java
String requestCopy = request;
Channel channel = ctx.channel();

businessPool.submit(() -> {
    Result result = blockingLookup(requestCopy);

    // Chuyển lại về event loop nếu loop còn chấp nhận task.
    channel.eventLoop().execute(() -> {
        if (!channel.isActive()) {
            return; // Session cũ đã inactive.
        }
        if (!isCurrentSession(channel, requestCopy)) {
            return; // Request/session không còn hợp lệ.
        }

        channel.writeAndFlush(encode(result));
    });
});
~~~

`businessPool`, `Result`, `blockingLookup`, `isCurrentSession` và `encode` là thành phần minh họa. Trong production cần xử lý việc executor/event loop từ chối task khi shutdown, callback trả lỗi, cancellation và thứ tự kết quả (worker khác nhau có thể hoàn tất sai thứ tự request). Kiểm tra `isActive()` là **điều kiện cần**, chưa đủ nếu hệ thống có nhiều phiên nghiệp vụ trên cùng Channel.

## 11. Reconnect: không tái sử dụng Channel đã đóng

Ở TCP client, nhiều ứng dụng cần tự động kết nối lại. Khi `channelInactive` báo Channel cũ mất kết nối, ta có thể cân nhắc lên lịch kết nối **một Channel mới**. Tuy nhiên:

- Không gọi `connect()` lại trên chính Channel đã đóng.
- Không đưa logic retry chặn hay vòng lặp `while (!connected)` vào event loop.
- Tránh lập lịch kết nối lại **hai lần** từ cả `channelInactive` và connect-failure listener.
- Dùng exponential backoff, jitter, giới hạn retry và chính sách khi server down lâu.
- Không retry khi ứng dụng đang chủ động shutdown.
- Mỗi lần kết nối lại cần handshake/xác thực/session mới theo giao thức; không tự đánh dấu phiên cũ là còn hợp lệ.

Một sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["TCP client muốn kết nối"] --> B["Bootstrap.connect()"]
    B --> C{"Connect future success?"}
    C -->|Có| D["Channel active → TLS/auth → nghiệp vụ"]
    C -->|Không| E["Ghi lỗi, lên lịch thử lại nếu được phép"]
    D --> F["Channel inactive"]
    F --> G{"Ứng dụng đang shutdown?"}
    G -->|Có| H["Dừng retry, cleanup"]
    G -->|Không| E
    E --> I["Tạo Channel mới sau backoff"]
    I --> B
~~~

Một coordinator duy nhất nên sở hữu state `CONNECTING`, `CONNECTED`, `BACKING_OFF`, `STOPPING` và quyền tạo attempt mới. Trong một pipeline gắn với Channel, `channelInactive` chỉ báo vòng đời của **một kết nối cụ thể**; nó không nên tự đảm nhiệm toàn bộ chính sách reconnect cho cả ứng dụng.

## 12. Kiểm thử channelActive và channelInactive

### 12.1. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra callback và state của handler mà không cần mở socket thật. Ví dụ dùng JUnit 5:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class LifecycleHandlerTest {
    private static final class Probe extends ChannelInboundHandlerAdapter {
        int activeCalls;
        int inactiveCalls;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            activeCalls++;
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            inactiveCalls++;
            ctx.fireChannelInactive();
        }
    }

    @Test
    void activeThenInactive() {
        Probe probe = new Probe();
        EmbeddedChannel channel = new EmbeddedChannel(probe);

        try {
            // EmbeddedChannel mặc định register/activate khi khởi tạo.
            assertTrue(channel.isActive());
            assertEquals(1, probe.activeCalls);
            assertEquals(0, probe.inactiveCalls);

            channel.close();
            channel.runPendingTasks();

            assertEquals(1, probe.inactiveCalls);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Bài test minh họa vòng đời **của EmbeddedChannel**, phù hợp để xác minh handler ghi nhận lifecycle và chuyển tiếp event. Nó không tái tạo mọi tình huống TCP thực, TLS handshake, half-close, kernel socket state hoặc connect failure.

Để kiểm thử cleanup idempotent, bạn có thể đưa một session giả vào `Channel.attr(...)` rồi xác nhận số lần giải phóng theo đường đóng. Để kiểm thử frame/codec, thêm `LengthFieldBasedFrameDecoder` hoặc `LineBasedFrameDecoder` vào `EmbeddedChannel` và xác minh inbound messages cùng reference counting.

### 12.2. Kiểm thử thật với TCP socket

Một integration test bổ sung nên:

1. Bind server trên `127.0.0.1` với cổng `0` để OS chọn cổng rảnh.
2. Gắn lifecycle handler vào **child pipeline**, đếm các `channelActive`/`channelInactive`.
3. Tạo TCP client thật, kết nối thành công, gửi một frame và nhận response.
4. Đóng socket client, đợi event inactive bằng `CountDownLatch` hoặc future ở **test thread**, không chặn event loop.
5. Xác nhận session/connection counter được cleanup đúng một lần.
6. Thử thêm server chủ động đóng, client connect thất bại, frame sai, idle timeout và TLS handshake thất bại nếu có.

Không dùng `Thread.sleep` cố định rồi khẳng định test ổn: máy CI chậm có thể tạo false failure. Dùng cơ chế chờ có timeout bên ngoài event loop để xác nhận event thực sự đến.

### 12.3. Những đường lỗi cần thử riêng

| Kịch bản | Điều cần kiểm tra |
|---|---|
| TCP client connect thất bại từ đầu | Connect future báo lỗi; không kỳ vọng active đã xảy ra |
| Client đóng ngay sau connect | Có thể active/inactive gần như liên tiếp; cleanup không phụ thuộc thời lượng tối thiểu |
| Server chủ động gọi `close()` | `channelInactive` xử lý cleanup, không cần exception |
| Lỗi decode khiến handler đóng Channel | Session giải phóng, counter không bị giảm hai lần |
| TLS handshake thất bại | Không đánh dấu authenticated; cleanup state chưa hoàn chỉnh |
| Cho phép TCP half-close | Input-shutdown event khác inactive toàn Channel |
| Nhiều Channel trên cùng worker | State của từng Channel tách biệt |
| Worker pool hoàn thành task muộn | Không ghi phản hồi tới session đã inactive |
| Shutdown nhiều lần/timeout trùng | Không leak Channel/ByteBuf/timer, counter không âm |

## 13. Quan sát và xử lý lỗi vận hành

Nên thu thập số liệu với chi phí thấp trên EventLoop và làm phần nặng ở hệ thống giám sát:

| Metric/Log | Gợi ý sử dụng |
|---|---|
| Active TCP child Channels (gauge) | Tăng ở `channelActive`, giảm ở `channelInactive` khi có marker |
| Channel opens/closes (counter) | Phát hiện connection churn và reconnect storm |
| Connection lifetime (histogram) | Phát hiện client đóng quá sớm hoặc kết nối treo |
| TLS handshake thành công/thất bại | Phân biệt TCP active và security-ready |
| Authentication success/fail/timeout | Theo dõi session cấp ứng dụng |
| Exception/close reason | Hiểu lỗi decoder, timeout, reset và server shutdown |
| Pending outbound bytes/`isWritable()` | Xác định client đọc chậm và áp lực backpressure |
| EventLoop lag/callback duration | Phát hiện blocking trên loop |

Cần tránh metric labels có cardinality quá lớn, ví dụ tạo một series riêng cho từng `ChannelId` hoặc địa chỉ IP. Định danh kết nối có thể dùng trong log có kiểm soát, còn metric nên gộp theo transport, loại kết nối hoặc nguyên nhân lỗi.

Ngoài ra, `channelInactive` **không cho phép suy ra lỗi mạng chính xác** nếu không có tín hiệu bổ sung. Việc log “client bị mất mạng” cho mọi sự kiện inactive sẽ tạo dữ liệu sai khi server tự đóng kết nối.

## 14. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`channelActive` nghĩa là client đã đăng nhập.” | Nó chỉ nói Channel active ở tầng transport; TLS và xác thực có mốc riêng. |
| “Có `channelRegistered` tức TCP đã kết nối.” | Registered và active là hai trạng thái khác nhau. |
| “Một TCP client kết nối lại dùng lại Channel cũ.” | Kết nối mới thường cần Channel mới, state mới. |
| “`channelInactive` luôn đi kèm exception.” | Đóng bình thường có thể không phát exception. |
| “Mọi connect failure đều có active rồi inactive.” | Connect có thể thất bại trước khi Channel active. |
| “`channelInactive` chứng minh peer chủ động logout.” | Có thể do server đóng, timeout, lỗi I/O hoặc nhiều nguyên nhân khác. |
| “Đóng nửa đầu vào TCP luôn làm Channel inactive ngay.” | Half-close được cho phép có event input-shutdown riêng. |
| “Quên `fireChannelInactive` không sao.” | Handler phía sau có thể không nhận được lifecycle event để cleanup. |
| “Đã gọi `close()` thì được giảm active count ở mọi nơi.” | Nên quản lý một đường cleanup idempotent, tránh trùng counter. |
| “Callback vòng đời chạy trên thread tùy ý.” | Thường chạy trên EventLoop/executor của handler; state dùng chung vẫn cần thread-safe. |
| “`channelInactive` là chỗ hợp lý để ghi database đồng bộ.” | Blocking cleanup làm chậm nhiều Channel cùng EventLoop. |
| “Native transport tự giải phóng session/ByteBuf.” | Ownership của state/ByteBuf vẫn là trách nhiệm ứng dụng. |

## 15. Bài tập vận dụng

### Bài tập 1 — Xác định callback theo tình huống

Hãy điền những sự kiện có thể xuất hiện, giải thích cái gì chắc chắn và cái gì phụ thuộc cấu hình:

1. TCP client kết nối thành công, gửi một frame, rồi tự đóng kết nối.
2. TCP client kết nối tới cổng không có server đang nghe.
3. Child Channel đã active, client không gửi dữ liệu rồi bị server đóng do idle timeout.
4. TCP Channel có half-closure được bật, client gửi FIN chiều input.
5. TCP handshake thành công nhưng TLS handshake thất bại.

**Yêu cầu:** không đồng nhất `channelActive` với đã xác thực; không giả định mọi kết nối đều phát tất cả callback.

### Bài tập 2 — Sửa lỗi cleanup hai lần

Đoạn code sau có vấn đề:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable error) {
    activeCount.decrementAndGet();
    ctx.close();
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    activeCount.decrementAndGet();
    ctx.fireChannelInactive();
}
~~~

Hãy chỉ ra trường hợp counter bị giảm hai lần và trường hợp giảm dù chưa từng tăng. Sửa bằng marker riêng trên Channel, đặt cleanup tập trung ở `channelInactive` và xử lý connect failure theo đường future riêng.

### Bài tập 3 — Thêm TLS và xác thực

Một client TCP kết nối, handshake TLS thành công, sau đó gửi token đăng nhập sai. Hãy mô tả trạng thái:

~~~text
TCP_REGISTERED → TCP_ACTIVE → TLS_READY → AUTH_REJECTED → INACTIVE
~~~

Nêu callback hoặc future tương ứng cho từng giai đoạn, cách ngăn handler nghiệp vụ đọc request trước khi xác thực thành công, và tài nguyên cần cleanup khi đóng.

### Bài tập 4 — Đo số kết nối

Từ `LifecycleEchoServer`, tạo 10 client đồng thời. Cho năm client đóng trước, năm client còn lại giữ kết nối. Hãy nêu kỳ vọng của active gauge, tổng close counter, và cách kiểm chứng bằng integration test thay vì đoán thứ tự thực thi của nhiều EventLoop.

### Bài tập 5 — Xử lý kết quả đến muộn

Request A gửi truy vấn database chặn ở worker pool; client đóng TCP trước khi query trả kết quả. Hãy thiết kế:

- Cơ chế nhận biết kết nối/session đã inactive;
- Hợp đồng hủy hoặc bỏ kết quả muộn;
- Quản lý payload `ByteBuf` khi offload;
- Giới hạn queue của worker pool;
- Điều kiện thử lại kết nối, nếu ứng dụng là TCP client.

## 16. Checklist tự đánh giá

- [ ] Phân biệt `channelRegistered` và `channelActive`, `channelInactive` và `channelUnregistered`.
- [ ] Hiểu listener TCP, child TCP, TCP client và UDP channel có semantics active khác nhau.
- [ ] Không đánh đồng TCP active với TLS-ready hoặc authenticated.
- [ ] Forward lifecycle events với `ctx.fireChannelActive()` / `ctx.fireChannelInactive()` khi override handler adapter.
- [ ] Khởi tạo state riêng từng Channel; tránh mutable shared state không được bảo vệ.
- [ ] Cleanup session/timer/queue theo một đường idempotent.
- [ ] Xử lý connect failure trước active bằng connect future.
- [ ] Không gọi blocking database/API hoặc wait trong callback vòng đời.
- [ ] Có chính sách với half-close, timeout, reconnect, close reason và late asynchronous task.
- [ ] Quản lý `ByteBuf` ownership, reference counting và backpressure riêng với lifecycle.
- [ ] Kiểm thử handler bằng `EmbeddedChannel` và kiểm thử vòng đời TCP thật bằng integration test.

**Điểm cần nhớ:** `channelActive` và `channelInactive` là hai mốc quan trọng của **vòng đời Channel ở tầng transport**. Chúng rất hữu ích để đếm kết nối và quản lý tài nguyên theo session, nhưng không thay cho TLS handshake, xác thực, xử lý dữ liệu hay chẩn đoán nguyên nhân disconnect. Với Netty, hãy giữ callback ngắn trên `EventLoop`, forward event đúng chỗ, cleanup idempotent và kiểm thử cả đường thành công lẫn đường lỗi.
