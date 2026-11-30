# Pipeline riêng cho mỗi kết nối được chấp nhận

## 1. Vì sao mỗi TCP connection cần pipeline riêng?

Một Netty TCP server thường mở một listening socket để nhận kết nối từ nhiều client. Mỗi kết nối được chấp nhận tạo ra một **child Channel** có trạng thái, luồng request, timeout, codec và lifecycle riêng.

Ví dụ server phục vụ ba client cùng lúc:

- Client A đang gửi request DATA và chờ response.
- Client B đang gửi PING.
- Client C đã kết nối nhưng chưa gửi dữ liệu, cần idle timeout.

Ba client không nên chia sẻ một biến mutable như `currentRequest`, một decoder đang tích lũy byte hoặc một handler lưu session của từng connection. Mỗi child Channel có **ChannelPipeline riêng**, được khởi tạo khi connection được chấp nhận. Các handler có thể được tạo riêng cho từng Channel; một số handler stateless và thread-safe có thể được chia sẻ có chủ đích.

Bài học **“Pipeline riêng cho mỗi kết nối được chấp nhận”** thuộc chương **TCP server** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module tập trung xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, handler, codec, transport TCP/UDP, quản lý `ByteBuf`/reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Sau bài này, bạn có thể:

- Phân biệt listening Channel (parent) với accepted connection Channel (child).
- Dùng `ServerBootstrap.childHandler()` và `ChannelInitializer` để cài pipeline cho từng kết nối.
- Hiểu pipeline inbound/outbound và thứ tự handler.
- Quyết định handler nào phải tạo riêng, handler nào có thể chia sẻ bằng `@Sharable`.
- Lưu session/connection state đúng Channel và dọn dẹp theo lifecycle.
- Hiểu EventLoop xử lý nhiều Channel, tránh race condition khi offload.
- Tích hợp TLS, framing, encoder/decoder và business handler.
- Áp dụng backpressure, timeout, graceful shutdown và kiểm thử pipeline isolation.

## 2. Parent Channel và child Channel trong Netty server

### 2.1. Một listening socket nhận nhiều kết nối

```mermaid
flowchart TD
    C1["TCP client A"] --> L["Listening ServerChannel<br/>parent"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> A["Accepted child Channel A"]
    L --> B["Accepted child Channel B"]
    L --> C["Accepted child Channel C"]
    A --> PA["Pipeline A<br/>decoder A → handler A"]
    B --> PB["Pipeline B<br/>decoder B → handler B"]
    C --> PC["Pipeline C<br/>decoder C → handler C"]
```

Server có một parent Channel đại diện cho listening socket. Khi OS báo có kết nối mới, Netty accept socket đó và tạo child Channel. Mỗi child Channel đại diện cho một kết nối TCP cụ thể và có:

- `ChannelPipeline` riêng.
- `ChannelConfig` riêng, bao gồm các child options.
- `Channel` lifecycle riêng: active, inactive, close.
- `EventLoop` được gán để xử lý I/O và callback.
- Buffer/cumulation của decoder và trạng thái connection riêng.
- Remote/local address riêng.

Một server có thể có hàng nghìn child Channels nhưng không tạo một Java thread cho từng connection. Nhiều child Channels thường được đăng ký trên cùng một EventLoop trong worker group.

### 2.2. `handler()` và `childHandler()` khác nhau

`ServerBootstrap` cung cấp hai điểm cấu hình dễ nhầm:

| API | Áp dụng cho | Dùng khi |
| --- | --- | --- |
| `handler(...)` | Parent listening Channel. | Quan sát/điều khiển server socket, accept lifecycle hoặc logging phía server. |
| `childHandler(...)` | Mỗi child Channel được accept. | Cài TLS, codec, idle handler, authentication và business pipeline của client. |
| `option(...)` | Parent Channel options. | Ví dụ `SO_BACKLOG` cho accept queue. |
| `childOption(...)` | Child Channel options. | Ví dụ `TCP_NODELAY`, `SO_KEEPALIVE`, write watermark. |

Không đặt application decoder vào parent pipeline rồi kỳ vọng nó xử lý byte của mọi client. Application bytes đi trên các child Channels. Parent chủ yếu nhận sự kiện accept và quản lý listening socket.

### 2.3. Boss group và worker group

Một server NIO thường có hai nhóm EventLoop:

- **Boss EventLoopGroup:** nhận/accept kết nối trên parent listening Channel.
- **Worker EventLoopGroup:** đăng ký và xử lý I/O cho accepted child Channels.

Boss group thường có ít thread hơn worker group. Worker group không phải thread-per-connection; một worker EventLoop có thể phục vụ nhiều Channel. Số thread tối ưu phụ thuộc CPU, workload, blocking behavior và transport.

## 3. `childHandler` và ChannelInitializer

### 3.1. ChannelInitializer là điểm lắp pipeline cho mỗi child

`ChannelInitializer<SocketChannel>` được truyền vào `ServerBootstrap.childHandler(...)`. Khi một child Channel được đăng ký, Netty gọi `initChannel(ch)` để cài các handler cần thiết vào pipeline của child đó.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new ConnectionHandler());
    }
}
```

`ChannelInitializer` có thể được gắn vào bootstrap và dùng để khởi tạo nhiều child Channels. Nó là cơ chế bootstrap dùng chung; **những handler có state theo connection nên được tạo mới trong mỗi lần initChannel**.

Có thể dùng cùng một instance `ChannelInitializer` cho bootstrap vì initializer được thiết kế để khởi tạo từng Channel một lần. Quy tắc đó không áp dụng cho mọi handler trong pipeline: handler thường phải có instance riêng trừ khi được thiết kế thread-safe và đánh dấu `@Sharable`.

### 3.2. Pipeline được tạo tự động cùng Channel

Không cần tự `new ChannelPipeline()` hoặc lưu một pipeline global. Mỗi Channel sở hữu pipeline của nó; gọi `ch.pipeline()` lấy pipeline tương ứng với Channel đó.

```mermaid
sequenceDiagram
    participant OS as OS listen socket
    participant S as Netty parent Channel
    participant I as ChannelInitializer
    participant P as Child ChannelPipeline
    participant H as ConnectionHandler

    OS->>S: Có kết nối mới
    S->>S: accept socket
    S->>I: Khởi tạo accepted child Channel
    I->>P: initChannel(child)
    I->>P: addLast(handler instances)
    P->>H: Đăng ký handler
    Note over P,H: Channel có pipeline và state riêng
    P->>H: channelActive / channelRead
```

Initializer chạy một lần cho mỗi Channel mà nó khởi tạo; Netty quản lý việc hoàn tất initialization và loại initializer khỏi pipeline sau khi setup. Handler được thêm vào pipeline sẽ nhận lifecycle và I/O events theo thứ tự của pipeline.

### 3.3. Không khởi tạo pipeline cho từng request

Một TCP connection có thể gửi hàng nghìn request trước khi đóng. Pipeline thường được cài **một lần cho vòng đời connection**, không tạo lại cho mỗi request. Mỗi request là một message đi qua các handler hiện có.

Nếu protocol yêu cầu đổi trạng thái sau authentication, có thể thêm/bỏ handler có chủ đích bằng `pipeline.addAfter()`, `pipeline.remove()` hoặc thay đổi state; cần đảm bảo thao tác đúng EventLoop và không tạo nhiều bản handler không cần thiết.

## 4. Cài đặt TCP server với parent và child pipeline

### 4.1. Bootstrap hoàn chỉnh ở mức cơ bản

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void main(String[] args) throws InterruptedException {
        int port = 9000;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 256)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new TcpChildInitializer());

            ChannelFuture bindFuture = bootstrap.bind(port).sync();
            Channel serverChannel = bindFuture.channel();

            // Chờ server socket đóng trên main thread.
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully();
            workerGroup.shutdownGracefully();
        }
    }
}
```

Các lời gọi `sync()` ở đây chạy trên main thread điều phối server. Không gọi `sync()` hoặc `await()` từ chính EventLoop đang xử lý Channel, vì có thể block thread I/O và gây deadlock.

`SO_BACKLOG` là option của parent listening socket. `TCP_NODELAY`, `SO_KEEPALIVE` và write watermark là ví dụ child options; giá trị cụ thể cần dựa trên workload và OS.

### 4.2. Child initializer tạo handler mới

```java
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.timeout.IdleStateHandler;

import java.util.concurrent.TimeUnit;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("idle", new IdleStateHandler(
            60, 0, 0, TimeUnit.SECONDS));

        p.addLast("frameDecoder", new RequestFrameDecoder());
        p.addLast("messageDecoder", new RequestDecoder());
        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
        p.addLast("messageEncoder", new ResponseEncoder());

        // Stateful connection handler: tạo instance mới cho child này.
        p.addLast("connection", createConnectionHandler());
        p.addLast("protocolErrors", new ProtocolErrorHandler());
    }

    static ConnectionHandler createConnectionHandler() {
        return new ConnectionHandler();
    }
}
```

Đây là pipeline minh họa. `RequestFrameDecoder`, `RequestDecoder`, `ResponseEncoder` và `ConnectionHandler` là các class protocol/application do dự án cung cấp; cần đảm bảo frame decoder có giới hạn kích thước và encoder tương ứng đúng wire format. `LengthFieldPrepender(4)` được đặt trước `ResponseEncoder` trong pipeline để outbound traversal từ `ConnectionHandler` đi qua encoder trước, rồi mới prepend length.

### 4.3. Child pipeline có thể tùy biến theo cấu hình

Nếu server hỗ trợ nhiều protocol/profile, initializer có thể chọn pipeline theo listener hoặc cấu hình đã biết. Không nên tin một byte do peer gửi để tự ý bật handler nguy hiểm hoặc thay đổi security policy. Việc chọn protocol cần có negotiation rõ ràng, giới hạn timeout và không để parser ở trạng thái mơ hồ.

## 5. Inbound và outbound đi theo hai chiều khác nhau

### 5.1. Inbound events: HEAD đến TAIL

Khi child Channel nhận bytes:

1. Transport đọc bytes vào buffer.
2. Các inbound handlers lần lượt nhận sự kiện từ HEAD về TAIL.
3. Frame decoder tích lũy và phát frame hoàn chỉnh.
4. Message decoder tạo object domain.
5. Business handler xử lý message.

Một inbound handler muốn chuyển message cho handler kế tiếp gọi `ctx.fireChannelRead(msg)`. Nếu handler consume message, nó phải tuân thủ ownership của loại handler đang dùng.

### 5.2. Outbound operations: đi ngược về HEAD

Khi business handler gọi `ctx.writeAndFlush(response)`, outbound traversal bắt đầu từ context đó và đi về HEAD. Với pipeline:

```text
HEAD
  SslHandler
  LengthFieldPrepender
  ResponseEncoder
  ConnectionHandler
TAIL
```

Outbound từ `ConnectionHandler` đi theo thứ tự:

1. `ResponseEncoder`: object response → ByteBuf.
2. `LengthFieldPrepender`: thêm length header.
3. `SslHandler`: mã hóa plaintext thành TLS records.
4. Transport ghi bytes.

Nếu thêm các handler outbound sai vị trí, write có thể bypass encoder hoặc TLS. Inbound handlers và outbound handlers có thể cùng tồn tại trong một pipeline; mỗi loại chỉ xử lý chiều event tương ứng.

### 5.3. `ctx.write()` và `channel.write()` có điểm bắt đầu khác nhau

- `ctx.writeAndFlush(msg)` bắt đầu outbound từ context hiện tại, đi về các handler phía HEAD.
- `channel.writeAndFlush(msg)` bắt đầu từ tail của pipeline, đi ngược về HEAD.

Vì vậy một encoder đặt trước business handler có thể được `ctx.writeAndFlush()` gọi từ business handler đi qua. Với `channel.writeAndFlush()`, toàn pipeline outbound được duyệt từ tail. Hãy vẽ chiều traversal và test pipeline order thay vì dựa vào tên handler.

```mermaid
flowchart LR
    subgraph Inbound["Inbound: HEAD → TAIL"]
      A["TLS decrypt"] --> B["Frame decoder"] --> C["Message decoder"] --> D["Business handler"]
    end
    subgraph Outbound["Outbound: TAIL → HEAD"]
      E["Business write"] --> F["Message encoder"] --> G["Length prepender"] --> H["TLS encrypt"] --> I["Socket"]
    end
```

## 6. Handler nào phải tạo mới, handler nào có thể chia sẻ?

### 6.1. Handler có state theo connection phải có instance riêng

Ví dụ handler giữ số request của connection:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ConnectionHandler
        extends SimpleChannelInboundHandler<Request> {

    private long requestsSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Request request) {
        requestsSeen++;

        Response response = handle(request);
        ctx.writeAndFlush(response);
    }

    private Response handle(Request request) {
        return new Response(request.id(), "OK");
    }
}
```

`requestsSeen` là mutable state của một connection. Nếu dùng cùng instance `ConnectionHandler` cho nhiều child Channels, các kết nối sẽ ghi vào cùng biến; chúng có thể chạy đồng thời trên nhiều EventLoop threads và tạo race condition. Cách đúng là `new ConnectionHandler()` trong `initChannel()`.

### 6.2. Vì sao thêm lại cùng non-sharable handler gây lỗi?

Netty handler mặc định không được chia sẻ giữa các pipeline. Nếu cùng một instance non-sharable đã được thêm vào pipeline A rồi lại thêm vào pipeline B, Netty thường ném `ChannelPipelineException`. Quy tắc này ngăn một handler có state nội bộ bị gắn đồng thời vào nhiều Channel.

Không chữa lỗi bằng cách tự đặt cờ hoặc bỏ qua exception. Hãy tạo instance riêng cho mỗi Channel hoặc chỉ chia sẻ handler khi nó thật sự an toàn.

### 6.3. `@Sharable` dành cho handler stateless/thread-safe

Một handler có thể được đánh dấu `@ChannelHandler.Sharable` khi cùng instance được thiết kế để thêm vào nhiều pipeline. Điều kiện thực tế:

- Không giữ mutable state riêng cho từng connection trong field.
- Nếu có counters dùng chung, dùng atomic/concurrent primitive phù hợp.
- Không lưu `ChannelHandlerContext` cuối cùng vào một field dùng chung.
- Không giữ inbound `ByteBuf` qua callback mà không chuyển ownership đúng.
- Các dependency được chia sẻ cũng phải thread-safe.

Ví dụ metrics handler stateless:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedMetricsHandler
        extends ChannelInboundHandlerAdapter {

    private final LongAdder inboundEvents = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundEvents.increment();
        ctx.fireChannelRead(msg);
    }

    public long inboundEvents() {
        return inboundEvents.sum();
    }
}
```

Một instance như vậy có thể được chia sẻ nếu không thêm state per-channel vào field. `LongAdder` phù hợp cho counter contention cao; nó không tạo transaction hoặc snapshot chính xác tức thời giữa nhiều updates.

### 6.4. Đừng gắn `@Sharable` để né tạo object

Annotation không làm handler tự thread-safe, không serialize callbacks và không tạo state riêng. Nó chỉ tuyên bố rằng instance có thể được dùng chung. Nếu handler giữ decoder state, pending request map riêng, timeout riêng hoặc buffer reference riêng, phải đánh giá lại thiết kế trước khi chia sẻ.

## 7. State riêng cho từng connection

### 7.1. Dùng Channel attribute cho state gắn với Channel

Một lựa chọn là `AttributeKey`:

```java
import io.netty.util.AttributeKey;

public final class ConnectionAttributes {
    private ConnectionAttributes() {}

    public static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("netty.connection.state");
}
```

Trong initializer:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.attr(ConnectionAttributes.STATE)
      .set(new ConnectionState());

    ch.pipeline().addLast(new ConnectionHandler());
}
```

Trong handler:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) throws Exception {
    ConnectionState state =
        ctx.channel().attr(ConnectionAttributes.STATE).get();

    state.markConnected();
    ctx.fireChannelActive();
}
```

Attribute thuộc Channel nên A và B có giá trị riêng. `AttributeKey` là định danh dùng chung; **giá trị state** mới là object được tạo cho từng child.

### 7.2. Field trong handler hay Channel attribute?

| Cách lưu | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Field trong handler instance riêng | Handler sở hữu state và lifecycle của state. | Handler phải được tạo mới cho mỗi child. |
| Channel attribute | State cần truy cập từ nhiều handlers hoặc từ code có Channel. | Dùng key tĩnh; quản lý cleanup rõ. |
| External session store | State cần chia sẻ giữa nhiều services/replicas hoặc tồn tại sau disconnect. | Cần TTL, consistency, ownership và bảo mật. |
| Static mutable map theo Channel ID | Chỉ khi có lý do rõ ràng và lifecycle/eviction chắc chắn. | Dễ leak, race và stale entry; ưu tiên Channel attribute khi state chỉ thuộc connection. |

Không lưu mọi thứ vào attribute chỉ vì có thể. State nhỏ, gắn với một handler và không cần truy cập nơi khác có thể nằm ngay trong field của handler instance riêng.

### 7.3. Không lưu ByteBuf lâu dài như session state

Nếu state cần giữ payload giữa các callback, copy sang domain data hoặc retain ByteBuf với cleanup path rõ. Một Channel attribute giữ ByteBuf không tự release khi Channel đóng. Hãy dọn reference ở `channelInactive()`/`handlerRemoved()` và khi timeout/cancel.

## 8. Lifecycle của child Channel và handler

### 8.1. Các event quan trọng

| Event/callback | Ý nghĩa | Việc thường làm |
| --- | --- | --- |
| `handlerAdded()` | Handler được thêm vào pipeline. | Khởi tạo tài nguyên handler cần thiết. |
| `channelRegistered()` | Channel được đăng ký với EventLoop. | Chuyển event nếu override. |
| `channelActive()` | Connection đã active. | Khởi tạo session, bắt đầu handshake/ready state. |
| `channelRead()` / `channelRead0()` | Có message inbound. | Parse/dispatch nhanh, không block. |
| `channelReadComplete()` | Một batch read hoàn tất. | Có thể flush/điều phối read policy. |
| `channelWritabilityChanged()` | Trạng thái writable thay đổi. | Pause/resume producer. |
| `userEventTriggered()` | User-defined event, ví dụ idle event. | Xử lý timeout/heartbeat. |
| `channelInactive()` | Connection không còn active. | Cleanup session, pending tasks/references. |
| `handlerRemoved()` | Handler rời pipeline. | Dọn tài nguyên handler-owned. |
| `exceptionCaught()` | Exception đi qua pipeline. | Log có kiểm soát, fail request hoặc close. |

Một handler override event cần gọi `ctx.fire...()` nếu muốn chuyển tiếp cho handlers tiếp theo. Không gọi tiếp có thể cố ý consume event, nhưng phải là quyết định rõ ràng.

### 8.2. Cleanup nên idempotent

Connection có thể đóng do peer disconnect, idle timeout, TLS failure, protocol error hoặc server shutdown. Nhiều nhánh có thể cạnh tranh hoàn tất cleanup. Hãy thiết kế cleanup idempotent:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    try {
        cleanupConnectionState(ctx.channel());
    } finally {
        ctx.fireChannelInactive();
    }
}

private void cleanupConnectionState(Channel channel) {
    ConnectionState state =
        channel.attr(ConnectionAttributes.STATE).getAndSet(null);

    if (state != null) {
        state.closeOnce();
    }
}
```

`closeOnce()` cần được thiết kế để không giải phóng cùng một tài nguyên hai lần. Nếu worker thread có thể đồng thời hoàn tất request, dùng concurrency primitive/state transition phù hợp hoặc đưa cleanup về EventLoop của Channel.

### 8.3. Cancel timer và task

Nếu connection có heartbeat schedule hoặc request deadline, hãy giữ handle của scheduled future trong state và cancel khi close. Worker tasks cần timeout/cancellation policy; một callback tới sau `channelInactive()` phải kiểm tra Channel còn active và request còn hợp lệ trước khi write.

Không giữ Channel/ConnectionState trong global map vô hạn sau disconnect. Nếu cần metrics lịch sử, chuyển dữ liệu cần thiết sang aggregate counters rồi xóa session state.
# Pipeline riêng cho mỗi kết nối được chấp nhận

## 1. Vì sao mỗi TCP connection cần pipeline riêng?

Một Netty TCP server thường mở một listening socket để nhận kết nối từ nhiều client. Mỗi kết nối được chấp nhận tạo ra một **child Channel** có trạng thái, luồng request, timeout, codec và lifecycle riêng.

Ví dụ server phục vụ ba client cùng lúc:

- Client A đang gửi request DATA và chờ response.
- Client B đang gửi PING.
- Client C đã kết nối nhưng chưa gửi dữ liệu, cần idle timeout.

Ba client không nên chia sẻ một biến mutable như `currentRequest`, một decoder đang tích lũy byte hoặc một handler lưu session của từng connection. Mỗi child Channel có **ChannelPipeline riêng**, được khởi tạo khi connection được chấp nhận. Các handler có thể được tạo riêng cho từng Channel; một số handler stateless và thread-safe có thể được chia sẻ có chủ đích.

Bài học **“Pipeline riêng cho mỗi kết nối được chấp nhận”** thuộc chương **TCP server** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module tập trung xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, handler, codec, transport TCP/UDP, quản lý `ByteBuf`/reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Sau bài này, bạn có thể:

- Phân biệt listening Channel (parent) với accepted connection Channel (child).
- Dùng `ServerBootstrap.childHandler()` và `ChannelInitializer` để cài pipeline cho từng kết nối.
- Hiểu pipeline inbound/outbound và thứ tự handler.
- Quyết định handler nào phải tạo riêng, handler nào có thể chia sẻ bằng `@Sharable`.
- Lưu session/connection state đúng Channel và dọn dẹp theo lifecycle.
- Hiểu EventLoop xử lý nhiều Channel, tránh race condition khi offload.
- Tích hợp TLS, framing, encoder/decoder và business handler.
- Áp dụng backpressure, timeout, graceful shutdown và kiểm thử pipeline isolation.

## 2. Parent Channel và child Channel trong Netty server

### 2.1. Một listening socket nhận nhiều kết nối

```mermaid
flowchart TD
    C1["TCP client A"] --> L["Listening ServerChannel<br/>parent"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> A["Accepted child Channel A"]
    L --> B["Accepted child Channel B"]
    L --> C["Accepted child Channel C"]
    A --> PA["Pipeline A<br/>decoder A → handler A"]
    B --> PB["Pipeline B<br/>decoder B → handler B"]
    C --> PC["Pipeline C<br/>decoder C → handler C"]
```

Server có một parent Channel đại diện cho listening socket. Khi OS báo có kết nối mới, Netty accept socket đó và tạo child Channel. Mỗi child Channel đại diện cho một kết nối TCP cụ thể và có:

- `ChannelPipeline` riêng.
- `ChannelConfig` riêng, bao gồm các child options.
- `Channel` lifecycle riêng: active, inactive, close.
- `EventLoop` được gán để xử lý I/O và callback.
- Buffer/cumulation của decoder và trạng thái connection riêng.
- Remote/local address riêng.

Một server có thể có hàng nghìn child Channels nhưng không tạo một Java thread cho từng connection. Nhiều child Channels thường được đăng ký trên cùng một EventLoop trong worker group.

### 2.2. `handler()` và `childHandler()` khác nhau

`ServerBootstrap` cung cấp hai điểm cấu hình dễ nhầm:

| API | Áp dụng cho | Dùng khi |
| --- | --- | --- |
| `handler(...)` | Parent listening Channel. | Quan sát/điều khiển server socket, accept lifecycle hoặc logging phía server. |
| `childHandler(...)` | Mỗi child Channel được accept. | Cài TLS, codec, idle handler, authentication và business pipeline của client. |
| `option(...)` | Parent Channel options. | Ví dụ `SO_BACKLOG` cho accept queue. |
| `childOption(...)` | Child Channel options. | Ví dụ `TCP_NODELAY`, `SO_KEEPALIVE`, write watermark. |

Không đặt application decoder vào parent pipeline rồi kỳ vọng nó xử lý byte của mọi client. Application bytes đi trên các child Channels. Parent chủ yếu nhận sự kiện accept và quản lý listening socket.

### 2.3. Boss group và worker group

Một server NIO thường có hai nhóm EventLoop:

- **Boss EventLoopGroup:** nhận/accept kết nối trên parent listening Channel.
- **Worker EventLoopGroup:** đăng ký và xử lý I/O cho accepted child Channels.

Boss group thường có ít thread hơn worker group. Worker group không phải thread-per-connection; một worker EventLoop có thể phục vụ nhiều Channel. Số thread tối ưu phụ thuộc CPU, workload, blocking behavior và transport.

## 3. `childHandler` và ChannelInitializer

### 3.1. ChannelInitializer là điểm lắp pipeline cho mỗi child

`ChannelInitializer<SocketChannel>` được truyền vào `ServerBootstrap.childHandler(...)`. Khi một child Channel được đăng ký, Netty gọi `initChannel(ch)` để cài các handler cần thiết vào pipeline của child đó.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new ConnectionHandler());
    }
}
```

`ChannelInitializer` có thể được gắn vào bootstrap và dùng để khởi tạo nhiều child Channels. Nó là cơ chế bootstrap dùng chung; **những handler có state theo connection nên được tạo mới trong mỗi lần initChannel**.

### 3.2. Pipeline được tạo tự động cùng Channel

Không cần tự `new ChannelPipeline()` hoặc lưu một pipeline global. Mỗi Channel sở hữu pipeline của nó; gọi `ch.pipeline()` lấy pipeline tương ứng với Channel đó.

```mermaid
sequenceDiagram
    participant OS as OS listen socket
    participant S as Netty parent Channel
    participant I as ChannelInitializer
    participant P as Child ChannelPipeline
    participant H as ConnectionHandler

    OS->>S: Có kết nối mới
    S->>S: accept socket
    S->>I: Khởi tạo accepted child Channel
    I->>P: initChannel(child)
    I->>P: addLast(handler instances)
    P->>H: Đăng ký handler
    Note over P,H: Channel có pipeline và state riêng
    P->>H: channelActive / channelRead
```

Initializer chạy một lần cho mỗi Channel mà nó khởi tạo; Netty quản lý việc hoàn tất initialization và loại initializer khỏi pipeline sau khi setup. Handler được thêm vào pipeline sẽ nhận lifecycle và I/O events theo thứ tự của pipeline.

### 3.3. Không khởi tạo pipeline cho từng request

Một TCP connection có thể gửi hàng nghìn request trước khi đóng. Pipeline thường được cài **một lần cho vòng đời connection**, không tạo lại cho mỗi request. Mỗi request là một message đi qua các handler hiện có.

Nếu protocol yêu cầu đổi trạng thái sau authentication, có thể thêm/bỏ handler có chủ đích bằng `pipeline.addAfter()`, `pipeline.remove()` hoặc thay đổi state; cần đảm bảo thao tác đúng EventLoop và không tạo nhiều bản handler không cần thiết.

## 4. Cài đặt TCP server với parent và child pipeline

### 4.1. Bootstrap hoàn chỉnh ở mức cơ bản

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void main(String[] args) throws InterruptedException {
        int port = 9000;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 256)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new TcpChildInitializer());

            ChannelFuture bindFuture = bootstrap.bind(port).sync();
            Channel serverChannel = bindFuture.channel();

            // Chờ server socket đóng trên main thread.
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully();
            workerGroup.shutdownGracefully();
        }
    }
}
```

Các lời gọi `sync()` ở đây chạy trên main thread điều phối server. Không gọi `sync()` hoặc `await()` từ chính EventLoop đang xử lý Channel, vì có thể block thread I/O và gây deadlock.

`SO_BACKLOG` là option của parent listening socket. `TCP_NODELAY`, `SO_KEEPALIVE` và write watermark là ví dụ child options; giá trị cụ thể cần dựa trên workload và OS.

### 4.2. Child initializer tạo handler mới

```java
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.timeout.IdleStateHandler;

import java.util.concurrent.TimeUnit;

public final class TcpChildInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("idle", new IdleStateHandler(
            60, 0, 0, TimeUnit.SECONDS));

        p.addLast("frameDecoder", new RequestFrameDecoder());
        p.addLast("messageDecoder", new RequestDecoder());
        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
        p.addLast("messageEncoder", new ResponseEncoder());

        // Stateful connection handler: tạo instance mới cho child này.
        p.addLast("connection", new ConnectionHandler());
        p.addLast("protocolErrors", new ProtocolErrorHandler());
    }
}
```

Đây là pipeline minh họa. `RequestFrameDecoder`, `RequestDecoder`, `ResponseEncoder` và `ConnectionHandler` là các class protocol/application do dự án cung cấp; cần đảm bảo frame decoder có giới hạn kích thước và encoder tương ứng đúng wire format. `LengthFieldPrepender(4)` được đặt trước `ResponseEncoder` trong pipeline để outbound traversal từ `ConnectionHandler` đi qua encoder trước, rồi mới prepend length.

### 4.3. Child pipeline có thể tùy biến theo cấu hình

Nếu server hỗ trợ nhiều protocol/profile, initializer có thể chọn pipeline theo listener hoặc cấu hình đã biết. Không nên tin một byte do peer gửi để tự ý bật handler nguy hiểm hoặc thay đổi security policy. Việc chọn protocol cần có negotiation rõ ràng, giới hạn timeout và không để parser ở trạng thái mơ hồ.

## 5. Inbound và outbound đi theo hai chiều khác nhau

### 5.1. Inbound events: HEAD đến TAIL

Khi child Channel nhận bytes:

1. Transport đọc bytes vào buffer.
2. Các inbound handlers lần lượt nhận sự kiện từ HEAD về TAIL.
3. Frame decoder tích lũy và phát frame hoàn chỉnh.
4. Message decoder tạo object domain.
5. Business handler xử lý message.

Một inbound handler muốn chuyển message cho handler kế tiếp gọi `ctx.fireChannelRead(msg)`. Nếu handler consume message, nó phải tuân thủ ownership của loại handler đang dùng.

### 5.2. Outbound operations: đi ngược về HEAD

Khi business handler gọi `ctx.writeAndFlush(response)`, outbound traversal bắt đầu từ context đó và đi về HEAD. Với pipeline:

```text
HEAD
  SslHandler
  LengthFieldPrepender
  ResponseEncoder
  ConnectionHandler
TAIL
```

Outbound từ `ConnectionHandler` đi theo thứ tự:

1. `ResponseEncoder`: object response → ByteBuf.
2. `LengthFieldPrepender`: thêm length header.
3. `SslHandler`: mã hóa plaintext thành TLS records.
4. Transport ghi bytes.

Nếu thêm các handler outbound sai vị trí, write có thể bypass encoder hoặc TLS. Inbound handlers và outbound handlers có thể cùng tồn tại trong một pipeline; mỗi loại chỉ xử lý chiều event tương ứng.

### 5.3. `ctx.write()` và `channel.write()` có điểm bắt đầu khác nhau

- `ctx.writeAndFlush(msg)` bắt đầu outbound từ context hiện tại, đi về các handler phía HEAD.
- `channel.writeAndFlush(msg)` bắt đầu từ tail của pipeline, đi ngược về HEAD.

Vì vậy một encoder đặt trước business handler có thể được `ctx.writeAndFlush()` gọi từ business handler đi qua. Với `channel.writeAndFlush()`, toàn pipeline outbound được duyệt từ tail. Hãy vẽ chiều traversal và test pipeline order thay vì dựa vào tên handler.

```mermaid
flowchart LR
    subgraph Inbound["Inbound: HEAD → TAIL"]
      A["TLS decrypt"] --> B["Frame decoder"] --> C["Message decoder"] --> D["Business handler"]
    end
    subgraph Outbound["Outbound: TAIL → HEAD"]
      E["Business write"] --> F["Message encoder"] --> G["Length prepender"] --> H["TLS encrypt"] --> I["Socket"]
    end
```

## 6. Handler nào phải tạo mới, handler nào có thể chia sẻ?

### 6.1. Handler có state theo connection phải có instance riêng

Ví dụ handler giữ số request của connection:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ConnectionHandler
        extends SimpleChannelInboundHandler<Request> {

    private long requestsSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Request request) {
        requestsSeen++;

        Response response = handle(request);
        ctx.writeAndFlush(response);
    }

    private Response handle(Request request) {
        return new Response(request.id(), "OK");
    }
}
```

`requestsSeen` là mutable state của một connection. Nếu dùng cùng instance `ConnectionHandler` cho nhiều child Channels, các kết nối sẽ ghi vào cùng biến; chúng có thể chạy đồng thời trên nhiều EventLoop threads và tạo race condition. Cách đúng là `new ConnectionHandler()` trong `initChannel()`.

### 6.2. Vì sao thêm lại cùng non-sharable handler gây lỗi?

Netty handler mặc định không được chia sẻ giữa các pipeline. Nếu cùng một instance non-sharable đã được thêm vào pipeline A rồi lại thêm vào pipeline B, Netty thường ném `ChannelPipelineException`. Quy tắc này ngăn một handler có state nội bộ bị gắn đồng thời vào nhiều Channel.

Không chữa lỗi bằng cách tự đặt cờ hoặc bỏ qua exception. Hãy tạo instance riêng cho mỗi Channel hoặc chỉ chia sẻ handler khi nó thật sự an toàn.

### 6.3. `@Sharable` dành cho handler stateless/thread-safe

Một handler có thể được đánh dấu `@ChannelHandler.Sharable` khi cùng instance được thiết kế để thêm vào nhiều pipeline. Điều kiện thực tế:

- Không giữ mutable state riêng cho từng connection trong field.
- Nếu có counters dùng chung, dùng atomic/concurrent primitive phù hợp.
- Không lưu `ChannelHandlerContext` cuối cùng vào một field dùng chung.
- Không giữ inbound `ByteBuf` qua callback mà không chuyển ownership đúng.
- Các dependency được chia sẻ cũng phải thread-safe.

Ví dụ metrics handler stateless:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedMetricsHandler
        extends ChannelInboundHandlerAdapter {

    private final LongAdder inboundEvents = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundEvents.increment();
        ctx.fireChannelRead(msg);
    }

    public long inboundEvents() {
        return inboundEvents.sum();
    }
}
```

Một instance như vậy có thể được chia sẻ nếu không thêm state per-channel vào field. `LongAdder` phù hợp cho counter contention cao; nó không tạo transaction hoặc snapshot chính xác tức thời giữa nhiều updates.

### 6.4. Đừng gắn `@Sharable` để né tạo object

Annotation không làm handler tự thread-safe, không serialize callbacks và không tạo state riêng. Nó chỉ tuyên bố rằng instance có thể được dùng chung. Nếu handler giữ decoder state, pending request map riêng, timeout riêng hoặc buffer reference riêng, phải đánh giá lại thiết kế trước khi chia sẻ.

## 7. State riêng cho từng connection

### 7.1. Dùng Channel attribute cho state gắn với Channel

Một lựa chọn là `AttributeKey`:

```java
import io.netty.util.AttributeKey;

public final class ConnectionAttributes {
    private ConnectionAttributes() {}

    public static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("netty.connection.state");
}
```

Trong initializer:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.attr(ConnectionAttributes.STATE)
      .set(new ConnectionState());

    ch.pipeline().addLast(new ConnectionHandler());
}
```

Trong handler:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) throws Exception {
    ConnectionState state =
        ctx.channel().attr(ConnectionAttributes.STATE).get();

    state.markConnected();
    ctx.fireChannelActive();
}
```

Attribute thuộc Channel nên A và B có giá trị riêng. `AttributeKey` là định danh dùng chung; **giá trị state** mới là object được tạo cho từng child.

### 7.2. Field trong handler hay Channel attribute?

| Cách lưu | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Field trong handler instance riêng | Handler sở hữu state và lifecycle của state. | Handler phải được tạo mới cho mỗi child. |
| Channel attribute | State cần truy cập từ nhiều handlers hoặc từ code có Channel. | Dùng key tĩnh; quản lý cleanup rõ. |
| External session store | State cần chia sẻ giữa nhiều services/replicas hoặc tồn tại sau disconnect. | Cần TTL, consistency, ownership và bảo mật. |
| Static mutable map theo Channel ID | Chỉ khi có lý do rõ ràng và lifecycle/eviction chắc chắn. | Dễ leak, race và stale entry; ưu tiên Channel attribute khi state chỉ thuộc connection. |

Không lưu mọi thứ vào attribute chỉ vì có thể. State nhỏ, gắn với một handler và không cần truy cập nơi khác có thể nằm ngay trong field của handler instance riêng.

### 7.3. Không lưu ByteBuf lâu dài như session state

Nếu state cần giữ payload giữa các callback, copy sang domain data hoặc retain ByteBuf với cleanup path rõ. Một Channel attribute giữ ByteBuf không tự release khi Channel đóng. Hãy dọn reference ở `channelInactive()`/`handlerRemoved()` và khi timeout/cancel.

## 8. Lifecycle của child Channel và handler

### 8.1. Các event quan trọng

| Event/callback | Ý nghĩa | Việc thường làm |
| --- | --- | --- |
| `handlerAdded()` | Handler được thêm vào pipeline. | Khởi tạo tài nguyên handler cần thiết. |
| `channelRegistered()` | Channel được đăng ký với EventLoop. | Chuyển event nếu override. |
| `channelActive()` | Connection đã active. | Khởi tạo session, bắt đầu handshake/ready state. |
| `channelRead()` / `channelRead0()` | Có message inbound. | Parse/dispatch nhanh, không block. |
| `channelReadComplete()` | Một batch read hoàn tất. | Có thể flush/điều phối read policy. |
| `channelWritabilityChanged()` | Trạng thái writable thay đổi. | Pause/resume producer. |
| `userEventTriggered()` | User-defined event, ví dụ idle event. | Xử lý timeout/heartbeat. |
| `channelInactive()` | Connection không còn active. | Cleanup session, pending tasks/references. |
| `handlerRemoved()` | Handler rời pipeline. | Dọn tài nguyên handler-owned. |
| `exceptionCaught()` | Exception đi qua pipeline. | Log có kiểm soát, fail request hoặc close. |

Một handler override event cần gọi `ctx.fire...()` nếu muốn chuyển tiếp cho handlers tiếp theo. Không gọi tiếp có thể cố ý consume event, nhưng phải là quyết định rõ ràng.

### 8.2. Cleanup nên idempotent

Connection có thể đóng do peer disconnect, idle timeout, TLS failure, protocol error hoặc server shutdown. Nhiều nhánh có thể cạnh tranh hoàn tất cleanup. Hãy thiết kế cleanup idempotent:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    try {
        cleanupConnectionState(ctx.channel());
    } finally {
        ctx.fireChannelInactive();
    }
}

private void cleanupConnectionState(Channel channel) {
    ConnectionState state =
        channel.attr(ConnectionAttributes.STATE).getAndSet(null);

    if (state != null) {
        state.closeOnce();
    }
}
```

`closeOnce()` cần được thiết kế để không giải phóng cùng một tài nguyên hai lần. Nếu worker thread có thể đồng thời hoàn tất request, dùng concurrency primitive/state transition phù hợp hoặc đưa cleanup về EventLoop của Channel.

### 8.3. Cancel timer và task

Nếu connection có heartbeat schedule hoặc request deadline, hãy giữ handle của scheduled future trong state và cancel khi close. Worker tasks cần timeout/cancellation policy; một callback tới sau `channelInactive()` phải kiểm tra Channel còn active và request còn hợp lệ trước khi write.

Không giữ Channel/ConnectionState trong global map vô hạn sau disconnect. Nếu cần metrics lịch sử, chuyển dữ liệu cần thiết sang aggregate counters rồi xóa session state.

## 9. EventLoop, thread-safety và chia sẻ handler

### 9.1. Một Channel thường được gắn với một EventLoop

Khi child Channel được đăng ký, Netty chọn một EventLoop trong worker group. Các I/O events và handler callbacks của Channel thường được thực thi tuần tự trên EventLoop đó. Vì vậy state mutable thuộc riêng Channel có thể được cập nhật tuần tự nếu mọi truy cập đều diễn ra trên đúng EventLoop.

Điều này **không** có nghĩa mọi Channel dùng cùng thread. Channel A và Channel B có thể nằm trên hai EventLoop threads khác nhau.

### 9.2. Shared handler có thể nhận callback đồng thời

Nếu một `@Sharable` handler instance được thêm vào nhiều Channel, callback của Channel A và B có thể chạy đồng thời trên các EventLoop khác nhau. Do đó field dùng chung phải thread-safe hoặc immutable.

Ngược lại, một handler per-channel không cần synchronize mọi field nếu tất cả truy cập state chỉ diễn ra trên EventLoop của Channel đó. Nếu offload sang worker thread hoặc truy cập từ management thread, giả định này không còn đúng.

### 9.3. Offload blocking work

Không chạy JDBC/HTTP blocking, file I/O chậm, lock chờ lâu hoặc `Future.get()` trong EventLoop. Chuyển sang bounded executor và quay về EventLoop khi cần cập nhật connection state/write:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Request request) {

    try {
        businessExecutor.execute(() -> {
            Response response;
            try {
                response = blockingService.handle(request);
            } catch (Exception error) {
                response = Response.failure(request.id());
            }

            Response completed = response;
            try {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(completed);
                    }
                });
            } catch (java.util.concurrent.RejectedExecutionException shuttingDown) {
                // EventLoop đang shutdown; bỏ kết quả theo policy.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        ctx.close(); // Ví dụ overload policy đơn giản.
    }
}
```

Đây là snippet minh họa: `businessExecutor` phải bounded, `blockingService` do ứng dụng cung cấp, request phải immutable hoặc được copy an toàn, và cần xử lý deadline/cancellation. Không retain inbound ByteBuf để worker dùng nếu chưa xác định ownership; nếu request đã được decode thành immutable POJO thì dễ offload hơn.

### 9.4. Dùng EventExecutorGroup có chủ đích

Netty cho phép gắn handler với một `EventExecutorGroup` khi thêm vào pipeline. Cơ chế này có thể chuyển callback của handler sang executor khác, nhưng không tự biến code thành an toàn:

- Một executor có thể được chọn cho handler theo Channel; cần hiểu semantics của version đang dùng.
- Thứ tự callback và tương tác với các handler khác phải được kiểm tra.
- Handler dùng chung giữa nhiều Channel vẫn phải xử lý concurrency theo contract.
- Executor cần giới hạn tài nguyên và có shutdown policy.
- Blocking công việc nặng vẫn cần bounded worker pool; không chuyển vô hạn tasks sang một executor không giới hạn.

Offload là quyết định kiến trúc; chỉ thêm executor vào pipeline không giải quyết ownership của ByteBuf, timeout hoặc backpressure.

## 10. TLS và codec trong child pipeline

### 10.1. Tạo SslHandler riêng cho mỗi Channel

`SslContext` thường được xây dựng/cấu hình một lần và có thể được chia sẻ theo contract của Netty. Tuy nhiên, mỗi connection cần một `SslHandler` riêng, tạo từ context:

```java
SslHandler sslHandler = sslContext.newHandler(ch.alloc());
ch.pipeline().addLast("tls", sslHandler);
```

Không tạo một `SslHandler` rồi gắn vào nhiều child pipelines. TLS handler có handshake/session state gắn với connection.

### 10.2. Pipeline TCP+TLS điển hình

```java
ChannelPipeline p = ch.pipeline();

p.addLast("tls", sslContext.newHandler(ch.alloc()));
p.addLast("idle", new IdleStateHandler(60, 0, 0, TimeUnit.SECONDS));
p.addLast("frameDecoder", new RequestFrameDecoder());
p.addLast("messageDecoder", new RequestDecoder());
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("messageEncoder", new ResponseEncoder());
p.addLast("connection", new ConnectionHandler());
p.addLast("errors", new ProtocolErrorHandler());
```

Inbound: TLS decrypt → idle/frame/message decoder → business handler. Outbound từ connection handler: response encoder → length prepender → TLS encrypt → socket. Tên class codec ở đây đại diện cho implementation của ứng dụng.

### 10.3. Handshake và application readiness

Child Channel có thể active trước khi TLS handshake hoàn tất. Nếu protocol chỉ cho phép business messages sau handshake, hãy theo dõi `sslHandler.handshakeFuture()` và trạng thái authentication. Xử lý handshake timeout/failure, certificate/hostname validation ở client và không coi `channelActive()` đơn thuần là đã xác thực peer.

### 10.4. Pipeline có thể thêm handler theo giai đoạn

Một số server chỉ bật application decoder sau khi hoàn tất protocol negotiation hoặc authentication. Có thể thay đổi pipeline theo state, nhưng cần:

- Chỉ thực hiện mutation pipeline trên EventLoop của Channel.
- Định nghĩa byte nào thuộc negotiation và byte nào thuộc application protocol.
- Không bỏ qua bytes đang chờ trong decoder cumulation.
- Tránh thêm decoder hai lần hoặc để handler cũ giữ reference/session.
- Có timeout nếu peer không hoàn tất negotiation.

Không thay pipeline tùy tiện từ worker thread trong lúc inbound events đang chạy.

## 11. Backpressure và read control theo từng child Channel

### 11.1. Write watermark áp dụng trên child Channel

Mỗi child có outbound buffer và trạng thái writable riêng. Có thể cấu hình watermark qua `childOption` hoặc ChannelConfig phù hợp. Khi `channelWritabilityChanged()` báo non-writable, producer của **connection đó** cần giảm tốc, tạm dừng hoặc giới hạn response generation.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        pauseResponsesFor(ctx.channel());
    } else {
        resumeResponsesFor(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

`pauseResponsesFor()` và `resumeResponsesFor()` là policy ứng dụng. Watermark là tín hiệu dựa trên pending outbound bytes, không phải hard cap tổng heap/direct memory; code vẫn có thể ghi tiếp nếu bỏ qua trạng thái này.

### 11.2. AUTO_READ và bounded queues

Khi worker queue của một connection vượt ngưỡng, server có thể tạm gọi `channel.config().setAutoRead(false)` rồi bật lại bằng `channel.config().setAutoRead(true)` khi backlog giảm. Thực hiện thay đổi trên EventLoop của Channel và đảm bảo có đường resume; tắt đọc mà không có điều kiện bật lại sẽ treo connection.

Ví dụ minh họa khi queue drain:

```java
ctx.executor().execute(() -> {
    if (connectionQueueBelowLowWatermark(ctx.channel())) {
        ctx.channel().config().setAutoRead(true);
    }
});
```

`connectionQueueBelowLowWatermark` là policy ứng dụng; cần tránh bật đọc lại khi global quota hoặc queue toàn server vẫn quá tải.

Một thiết kế đơn giản:

- Giới hạn request in-flight theo Channel và toàn server.
- Dùng bounded executor queue.
- Từ chối hoặc close khi quá tải theo policy.
- Giới hạn frame size và thời gian nhận frame.
- Giảm/tạm dừng response khi child Channel non-writable.
- Thu hồi session state khi close.

### 11.3. Không dùng một client chậm làm nghẽn mọi connection

Mỗi child pipeline giúp theo dõi trạng thái writable/queue/timeout riêng. Nếu một global queue không giới hạn nhận request từ mọi child, một client chậm vẫn có thể làm cạn memory toàn server. Cần cả quota per-connection lẫn quota toàn process.

### 11.4. Không block EventLoop để chờ writable

Không dùng `Thread.sleep()`, `Future.get()` hoặc `ChannelFuture.sync()` trong handler để chờ outbound buffer giảm. Khi Channel non-writable, hãy pause producer và tiếp tục khi nhận writability event hoặc khi queue-drain callback báo có capacity. Busy-wait trên EventLoop làm mọi Channel dùng thread đó bị trì hoãn.

## 12. Lỗi, close và graceful shutdown

### 12.1. Exception policy ở pipeline

Một handler có thể bắt lỗi protocol và đóng child Channel:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ProtocolErrorHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Log có giới hạn, không ghi payload nhạy cảm.
        ctx.close();
    }
}
```

Trong hệ thống thực, có thể phân loại lỗi TLS, malformed frame, authentication và business exception. Không gửi stack trace nội bộ hoặc payload không tin cậy trực tiếp cho peer. Nếu handler đã xử lý exception, không cần forward tiếp; nếu chưa xử lý, có thể gọi `ctx.fireExceptionCaught(cause)`.

### 12.2. Close một child không đóng server listener

`childChannel.close()` chỉ đóng connection tương ứng. Parent listening Channel vẫn tiếp tục accept các client mới. Đóng parent Channel sẽ dừng accept; các child hiện hữu có thể vẫn cần được drain/close theo shutdown policy.

### 12.3. Quản lý tập child Channels

Nếu cần drain/close toàn bộ connections, có thể dùng `ChannelGroup` để theo dõi child Channels:

```java
import io.netty.channel.Channel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

private final ChannelGroup children =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

public void onChildAccepted(Channel child) {
    children.add(child);
}

// Khi server shutdown:
public void closeChildren() {
    children.close();
}
```

Đây là ví dụ khái niệm; cần đưa `children.add(child)` vào đúng lifecycle của child và phối hợp với việc loại Channel đã đóng. ChannelGroup giữ references tới Channel cho mục đích quản lý, nên không thay thế cleanup connection state và không nên dùng như một kho session vô hạn.

### 12.4. Graceful shutdown

Một trình tự thường dùng:

1. Ngừng accept kết nối mới bằng cách đóng parent listening Channel.
2. Theo dõi các child Channels đang hoạt động bằng `ChannelGroup` nếu cần quản lý tập trung.
3. Cho request in-flight hoàn tất trong deadline.
4. Từ chối công việc mới, cancel timer và dọn state/reference.
5. Đóng các child Channels còn lại.
6. Gọi `shutdownGracefully()` cho boss/worker groups và business executor.
7. Quan sát close futures và log các request bị timeout.

Không block EventLoop trong lúc chờ drain. Shutdown orchestration nên chạy trên thread điều phối; các thao tác Channel được schedule đúng executor.

## 13. Kiểm thử pipeline isolation bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra handler instances, state và thứ tự event mà không cần mở socket thật. Các ví dụ dùng JUnit 5 và Netty 4.1.x; class ứng dụng như `ConnectionHandler`/`ConnectionState` là các kiểu minh họa được định nghĩa trong module.

### 13.1. Test 1 — mỗi Channel nhận một handler instance riêng

Test dùng cùng factory tạo handler với child initializer để chứng minh mỗi Channel nhận object riêng:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelPipeline;

static void installConnectionHandlers(Channel ch) {
    ChannelPipeline p = ch.pipeline();
    p.addLast("connection", TcpChildInitializer.createConnectionHandler());
}
```

Test:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChildPipelineIsolationTest {
    @Test
    void eachChildGetsItsOwnStatefulHandler() {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            installConnectionHandlers(a);
            installConnectionHandlers(b);

            ConnectionHandler handlerA =
                a.pipeline().get(ConnectionHandler.class);
            ConnectionHandler handlerB =
                b.pipeline().get(ConnectionHandler.class);

            assertNotNull(handlerA);
            assertNotNull(handlerB);
            assertNotSame(handlerA, handlerB);
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

Nếu test cho thấy cùng instance, factory/initializer đang chia sẻ stateful handler sai cách.

### 13.2. Test 2 — Channel attributes độc lập

```java
import io.netty.channel.Channel;
import io.netty.util.AttributeKey;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionAttributeTest {
    private static final AttributeKey<String> USER =
        AttributeKey.valueOf("test.user");

    @Test
    void attributesBelongToTheirOwnChannel() {
        Channel a = new EmbeddedChannel();
        Channel b = new EmbeddedChannel();

        try {
            a.attr(USER).set("alice");
            b.attr(USER).set("bob");

            assertEquals("alice", a.attr(USER).get());
            assertEquals("bob", b.attr(USER).get());
        } finally {
            a.close();
            b.close();
        }
    }
}
```

Key được chia sẻ, nhưng mỗi Channel giữ value riêng. Không dùng cùng một mutable `ConnectionState` object làm value cho tất cả Channels.

### 13.3. Test 3 — inbound HEAD-to-TAIL, outbound TAIL-to-HEAD

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PipelineDirectionTest {
    @Test
    void inboundAndOutboundUseOppositeDirections() {
        List<String> events = new ArrayList<>();

        ChannelDuplexHandler head = new ChannelDuplexHandler() {
            @Override
            public void channelRead(
                    ChannelHandlerContext ctx, Object msg) {
                events.add("in-head");
                ctx.fireChannelRead(msg);
            }

            @Override
            public void write(
                    ChannelHandlerContext ctx, Object msg,
                    io.netty.channel.ChannelPromise promise) {
                events.add("out-head");
                ctx.write(msg, promise);
            }
        };

        ChannelDuplexHandler tail = new ChannelDuplexHandler() {
            @Override
            public void channelRead(
                    ChannelHandlerContext ctx, Object msg) {
                events.add("in-tail");
                ctx.fireChannelRead(msg);
            }

            @Override
            public void write(
                    ChannelHandlerContext ctx, Object msg,
                    io.netty.channel.ChannelPromise promise) {
                events.add("out-tail");
                ctx.write(msg, promise);
            }
        };

        EmbeddedChannel ch = new EmbeddedChannel(head, tail);
        try {
            ch.writeInbound("request");
            assertEquals("request", ch.readInbound());

            ch.writeOutbound("response");
            assertEquals("response", ch.readOutbound());

            assertEquals(
                Arrays.asList("in-head", "in-tail", "out-tail", "out-head"),
                events);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Inbound chạy theo thứ tự add handler; outbound bắt đầu từ TAIL và đi ngược lại. Đây là lý do vị trí encoder/TLS cần được kiểm tra bằng test.

### 13.4. Test 4 — đóng Channel kích hoạt cleanup

Tạo handler có cờ `closed` hoặc `AtomicBoolean` và override `channelInactive()`. Đóng EmbeddedChannel rồi assert cleanup được gọi đúng một lần. Nếu cleanup có thể được gọi từ nhiều đường như timeout và disconnect, hãy test idempotency thay vì chỉ test callback đơn lẻ.

Ví dụ kiểm tra callback cleanup:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelCleanupTest {
    @Test
    void channelCloseTriggersCleanupOnce() {
        AtomicInteger cleanupCalls = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelInactive(ChannelHandlerContext ctx) {
                    cleanupCalls.incrementAndGet();
                    ctx.fireChannelInactive();
                }
            }
        );

        try {
            ch.close();
            assertEquals(1, cleanupCalls.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### 13.5. Giới hạn của EmbeddedChannel

EmbeddedChannel không mô phỏng accept socket, kernel TCP, handshake TLS thật, packet loss hoặc network congestion. Dùng nó để test pipeline structure, handler ordering, state isolation và reference counting. Dùng loopback/integration/load tests để kiểm tra bootstrap, nhiều client đồng thời, TLS, timeout và backpressure thực.

## 14. Các lỗi thường gặp khi tạo pipeline cho TCP server

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Client kết nối được nhưng không nhận message decode | Đặt codec trong `handler()` của parent. | Dùng `childHandler()` cho accepted Channels. |
| Client A thấy state của client B | Dùng chung stateful handler hoặc static mutable field. | Tạo handler/state mới mỗi child. |
| `ChannelPipelineException` khi accept client thứ hai | Thêm cùng non-sharable handler instance vào pipeline khác. | Tạo instance mới hoặc chứng minh handler sharable. |
| Counter shared handler bị sai | Handler `@Sharable` nhưng mutable field không thread-safe. | Atomic/concurrent primitive hoặc per-channel state. |
| Outbound message không được encode | Encoder nằm sai phía so với context write hoặc thiếu encoder. | Kiểm tra outbound traversal từ context về HEAD. |
| TLS không mã hóa response | Outbound write bypass `SslHandler`. | Đặt TLS trên đường outbound bắt buộc. |
| Một connection idle làm leak timer/state | Không cancel scheduled tasks khi inactive. | Cleanup ở `channelInactive()`/`handlerRemoved()`. |
| EventLoop bị block khi gọi DB | Blocking code chạy trong handler. | Offload bounded executor. |
| Một client chậm làm cạn memory toàn server | Queue global/per-channel không giới hạn. | Watermark, bounded queue, quotas, timeout. |
| Đóng child làm server ngừng accept | Nhầm child close với parent close. | Quản lý parent và child lifecycle riêng. |
| Server shutdown treo | Chờ future trên EventLoop hoặc không drain/cancel task. | Điều phối shutdown từ thread ngoài EventLoop. |

## 15. Bài thực hành và câu hỏi tự kiểm tra

### 15.1. Bài tập A — bootstrap nhiều client

Viết TCP server dùng boss/worker groups, `NioServerSocketChannel`, parent `SO_BACKLOG` và child `TCP_NODELAY`. Dùng `childHandler(new ChannelInitializer<SocketChannel>...)` để mỗi connection có idle handler, frame decoder, message decoder/encoder và business handler riêng.

### 15.2. Bài tập B — chứng minh pipeline isolation

Mở ít nhất ba `EmbeddedChannel` hoặc ba TCP clients. Mỗi connection có state riêng: request count, authenticated user và last activity. Gửi xen kẽ message từ các clients và xác minh không có state bị trộn.

### 15.3. Bài tập C — phân loại sharable handler

Viết hai handlers: một metrics handler stateless dùng `@Sharable`, một connection handler có mutable counter. Chứng minh metrics handler có thể chia sẻ an toàn và connection handler phải tạo mới. Thử cố tình thêm cùng non-sharable instance vào hai pipeline để quan sát lỗi trong test cô lập.

### 15.4. Bài tập D — kiểm tra chiều pipeline

Dùng `EmbeddedChannel` ghi lại thứ tự inbound/outbound. Đặt encoder, length prepender và TLS mock/stub theo thứ tự; xác minh response từ business handler đi qua đúng encoder rồi mới tới TLS/transport.

### 15.5. Bài tập E — backpressure per connection

Tạo hai client: A đọc response nhanh, B đọc chậm. Quan sát `isWritable()`, pending outbound bytes và queue riêng. Xác minh server giảm tốc hoặc giới hạn response của B mà không làm state/queue của A bị ảnh hưởng.

### 15.6. Câu hỏi tự kiểm tra

1. Parent listening Channel khác accepted child Channel ở trách nhiệm nào?
2. `ServerBootstrap.handler()` và `childHandler()` áp dụng cho Channel nào?
3. Vì sao application codec thường nằm trong child pipeline?
4. `ChannelInitializer.initChannel()` được gọi khi nào và cho đối tượng nào?
5. Mỗi child Channel có pipeline riêng hay dùng chung pipeline server?
6. Vì sao Netty không tạo một thread riêng cho mỗi TCP connection?
7. Handler nào cần instance riêng cho từng connection?
8. Điều kiện nào cho phép một handler được đánh dấu `@Sharable`?
9. Vì sao một shared handler có thể được gọi đồng thời từ nhiều EventLoop threads?
10. `Channel AttributeKey` được chia sẻ như thế nào và value thuộc về đâu?
11. Khi nào nên dùng field của handler thay vì Channel attribute?
12. Những lifecycle events nào cần cleanup connection state?
13. Vì sao cleanup phải idempotent?
14. Inbound events và outbound writes đi theo hướng nào?
15. `ctx.writeAndFlush()` khác `channel.writeAndFlush()` ở điểm bắt đầu nào?
16. Vì sao `SslHandler` phải nằm đúng trên outbound path?
17. Khi nào nên offload business work khỏi EventLoop?
18. Vì sao bounded executor queue quan trọng cho nhiều child Channels?
19. `WriteBufferWaterMark` có tự ngăn mọi write vượt ngưỡng không?
20. Tắt `AUTO_READ` cần có điều kiện resume nào?
21. Đóng child Channel có đóng parent listening Channel không?
22. Graceful shutdown cần xử lý những child connections và worker tasks nào?
23. EmbeddedChannel kiểm chứng được pipeline isolation nào và không kiểm chứng được điều gì của socket thật?

**Kết luận:** `ServerBootstrap.childHandler()` và `ChannelInitializer` là điểm khởi đầu để tạo **pipeline riêng cho từng accepted child Channel**. Mỗi connection có handler/state/lifecycle của nó; chỉ chia sẻ handler khi instance thực sự stateless hoặc thread-safe và được đánh dấu `@Sharable` đúng cách. Hiểu parent/child, chiều inbound/outbound, EventLoop, cleanup, TLS và backpressure giúp một TCP server phục vụ nhiều clients đồng thời mà không trộn trạng thái hoặc làm nghẽn toàn bộ hệ thống.
