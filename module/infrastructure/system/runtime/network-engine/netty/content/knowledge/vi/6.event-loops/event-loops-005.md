# Tiếp nhận kết nối và xử lý kết nối con

> **Chương: EventLoop**  
> Bài học thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`, tập trung vào đường đi của một kết nối TCP: từ khi server lắng nghe cổng, **boss EventLoop tiếp nhận kết nối**, đến khi **worker EventLoop đăng ký và xử lý child Channel**. Nội dung giúp bạn xây dựng client/server mạng bất đồng bộ với Netty, hiểu cách đặt pipeline, codec, quản lý `ByteBuf`, backpressure, TLS và tránh chặn event loop.

## 1. Bài toán cần giải quyết

Một TCP server thường có một cổng lắng nghe và rất nhiều client kết nối đến cổng đó. Mỗi client có thể gửi dữ liệu với tốc độ khác nhau, ngắt mạng bất ngờ, chờ phản hồi lâu hoặc đóng kết nối giữa chừng.

Nếu chỉ nhìn vào socket, dễ nhầm **server lắng nghe** và **mỗi kết nối đã được nhận** là cùng một đối tượng. Trong Netty, cần phân biệt rõ:

- **Parent/server Channel:** đại diện socket đang lắng nghe, ví dụ `NioServerSocketChannel`. Nhiệm vụ chính là nhận các kết nối mới.
- **Child Channel:** đại diện một TCP socket riêng đã được accept, ví dụ `NioSocketChannel`. Nhiệm vụ là đọc/ghi dữ liệu với một client.
- **Boss EventLoopGroup:** nhóm vòng lặp phụ trách I/O của parent Channel, đặc biệt là sự kiện accept.
- **Worker EventLoopGroup:** nhóm vòng lặp đăng ký và xử lý I/O của các child Channel.
- **ChannelPipeline:** chuỗi handler riêng gắn với từng Channel. Pipeline của parent và child phục vụ những trách nhiệm khác nhau.

Một server có thể sử dụng một boss EventLoop và vài worker EventLoop để phục vụ hàng nghìn child Channel. Không có quy tắc “một kết nối phải có một thread riêng”.

Ví dụ: gateway nhận dữ liệu từ 5.000 cảm biến TCP. Parent Channel chỉ cần một listener. Sau khi mỗi kết nối được accept, child Channel được giao cho worker EventLoop để nhận frame nhị phân, xác thực thiết bị, xử lý heartbeat và gửi phản hồi. Việc truy vấn database đồng bộ hoặc tính toán nặng phải tách khỏi luồng I/O để không gây chậm các cảm biến khác.

## 2. Sơ đồ đường đi của một kết nối

~~~mermaid
flowchart TB
    C1["TCP client A"] --> L["ServerSocket: cổng TCP đang lắng nghe"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> P["Parent Channel: NioServerSocketChannel"]
    P --> B["Boss EventLoop: nhận sự kiện ACCEPT"]
    B --> A["accept() tạo child NioSocketChannel"]
    A --> G["Worker EventLoopGroup: chọn EventLoop"]
    G --> W1["Worker EventLoop 1"]
    G --> W2["Worker EventLoop 2"]
    W1 --> K1["Child Channel A"]
    W1 --> K3["Child Channel C"]
    W2 --> K2["Child Channel B"]
    K1 --> X1["Pipeline A: codec → handler"]
    K2 --> X2["Pipeline B: codec → handler"]
    K3 --> X3["Pipeline C: codec → handler"]
~~~

Các bước khái quát:

1. Ứng dụng tạo `ServerBootstrap` với boss group và worker group.
2. `ServerBootstrap.bind(...)` khởi tạo và đăng ký parent Channel, sau đó bind địa chỉ/cổng.
3. Khi hệ điều hành báo có kết nối chờ nhận, boss EventLoop kích hoạt xử lý accept trên parent Channel.
4. Netty nhận một hay nhiều child Channel rồi thiết lập handler và các tùy chọn dành cho kết nối con.
5. Worker group chọn EventLoop để đăng ký child Channel. Việc đăng ký là một thao tác bất đồng bộ có thể thành công hoặc thất bại.
6. Khi child Channel hoạt động, pipeline của nó nhận sự kiện `channelActive`, `channelRead`, `channelReadComplete` và các sự kiện khác theo vòng đời thực tế.
7. Khi peer đóng kết nối, xảy ra lỗi hoặc server chủ động đóng, child Channel phát các sự kiện phù hợp và được giải phóng khỏi hệ thống đăng ký I/O.

**Chú ý:** sơ đồ là mô hình khái niệm. Trình tự chính xác của các callback như `handlerAdded`, khởi tạo handler, `channelRegistered` và `channelActive` phụ thuộc vào thời điểm handler được thêm và cách Netty thực hiện đăng ký. Khi viết logic, nên tuân thủ hợp đồng của từng callback thay vì tự suy ra một chuỗi sự kiện chi tiết áp dụng cho mọi transport.

## 3. Parent Channel và child Channel có trách nhiệm gì?

| Tiêu chí | Parent Channel | Child Channel |
|---|---|---|
| Vai trò | Lắng nghe cổng và accept client | Trao đổi dữ liệu với một kết nối TCP |
| Lớp NIO điển hình | `NioServerSocketChannel` | `NioSocketChannel` |
| EventLoop | Thường thuộc boss group | Thuộc worker group |
| Sự kiện I/O chính | Chấp nhận kết nối mới | Read/write, EOF, đóng kết nối, lỗi |
| Cấu hình handler | `ServerBootstrap.handler(...)` | `ServerBootstrap.childHandler(...)` |
| Socket options | `ServerBootstrap.option(...)` | `ServerBootstrap.childOption(...)` |
| Số lượng | Thường một trên mỗi listener/địa chỉ bind | Nhiều, theo số kết nối |
| Pipeline nghiệp vụ | Thường không decode dữ liệu của client | Đặt framing, codec, TLS, authentication, handler |
| Khi đóng | Ngừng nhận kết nối mới trên listener đó | Ngừng I/O đối với client tương ứng |

### 3.1. Parent không trực tiếp decode payload của client

Một lỗi thiết kế thường gặp là gắn `LineBasedFrameDecoder` hoặc handler đọc message nghiệp vụ vào `ServerBootstrap.handler(...)` và mong handler đó nhận dữ liệu TCP từ client. Với server TCP, dữ liệu ứng dụng của kết nối đã accept được xử lý trên **child Channel**.

Trong sử dụng thông thường:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO))  // Parent pipeline
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LineBasedFrameDecoder(4096))
                .addLast(new StringDecoder(StandardCharsets.UTF_8))
                .addLast(new StringEncoder(StandardCharsets.UTF_8))
                .addLast(new MyBusinessHandler());
        }
    });
~~~

Đoạn này minh họa phân tách trách nhiệm; `MyBusinessHandler` là lớp ứng dụng phải tự định nghĩa. `LoggingHandler` thuộc nhóm handler xử lý/quan sát sự kiện parent. Chuỗi framing, giải mã và nghiệp vụ đặt ở pipeline của child.

### 3.2. Mỗi client có pipeline riêng

`ChannelPipeline` gắn với **Channel**, không gắn trực tiếp với `EventLoopGroup`. Vì vậy:

- Client A có một child Channel và pipeline riêng;
- Client B có một child Channel và pipeline riêng;
- Cả hai có thể chạy trên cùng worker EventLoop nhưng vẫn có channel state khác nhau.

Thông thường, một `ChannelInitializer<SocketChannel>` thêm **các handler instance mới theo từng kết nối**. Nếu handler có biến trạng thái riêng, điều này giúp tránh tình cờ chia sẻ state giữa các client.

Handler được thiết kế để chia sẻ qua nhiều channel và đánh dấu `@Sharable` lại có yêu cầu khác: nếu giữ mutable shared state, nó phải bảo đảm an toàn đồng thời giữa các EventLoop.

## 4. ServerBootstrap quyết định cách kết nối được tiếp nhận

`ServerBootstrap` là công cụ cấu hình TCP server. Các nhóm thiết lập cần nhớ:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .handler(new LoggingHandler(LogLevel.INFO))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            // Thiết lập pipeline cho kết nối mới.
        }
    });
~~~

| API | Ảnh hưởng | Ví dụ |
|---|---|---|
| `group(parentGroup, childGroup)` | Nhóm xử lý listener và nhóm xử lý child | Boss NIO + worker NIO |
| `channel(ServerChannelClass)` | Kiểu listener sẽ khởi tạo | `NioServerSocketChannel.class` |
| `option(key, value)` | Tùy chọn **parent** | `SO_BACKLOG` |
| `childOption(key, value)` | Tùy chọn áp dụng cho các **child** | `TCP_NODELAY`, `SO_KEEPALIVE` |
| `handler(handler)` | Handler cho **parent** pipeline | Logging/diagnostics ở listener |
| `childHandler(handler)` | Handler/initializer cho **child** pipeline | Framing, decode, TLS, nghiệp vụ |
| `bind(address)` | Bind listener bất đồng bộ | Trả về `ChannelFuture` |

### 4.1. SO_BACKLOG không giới hạn tổng client đang phục vụ

`SO_BACKLOG` liên quan hàng đợi kết nối đang chờ được accept ở hệ điều hành và có thể chịu điều chỉnh theo giới hạn kernel. Nó **không phải** giới hạn tối đa số accepted child Channel đang mở.

Ví dụ, cấu hình `SO_BACKLOG=128` không có nghĩa server chỉ phục vụ được 128 client. Một server có thể giữ nhiều kết nối sau khi đã accept. Muốn giới hạn số client đang mở cần cơ chế riêng như quota/connection limiter, giới hạn file descriptor, timeout và chính sách từ chối khi quá tải.

### 4.2. Child options được áp dụng cho kết nối con

`TCP_NODELAY` thường liên quan hành vi Nagle và thời gian ghép gói của TCP. `SO_KEEPALIVE` bật TCP keepalive ở mức socket nếu hệ điều hành hỗ trợ; khoảng thời gian phát hiện kết nối chết phụ thuộc cấu hình OS hoặc tùy chọn riêng, thường không đủ thay thế heartbeat/idle timeout nghiệp vụ.

Khi cần backpressure, ứng dụng còn có thể cân nhắc:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Cần import `WriteBufferWaterMark`. Watermark này giúp thay đổi tín hiệu writable của child Channel theo lượng byte ghi đang chờ. Nó **không** tự giới hạn mọi queue riêng của ứng dụng.

### 4.3. Listener Channel và accepted Channel phải tương thích transport

Ví dụ NIO dùng:

~~~text
NioEventLoopGroup
  ↳ NioServerSocketChannel (parent)
  ↳ NioSocketChannel (child)
~~~

Trên môi trường hỗ trợ, có thể chọn epoll hoặc kqueue với cặp event loop và channel tương ứng. Khi đó phải kiểm tra native transport có thực sự khả dụng ở runtime, không chỉ kiểm tra tên hệ điều hành. Không trộn `EpollEventLoopGroup` với `NioServerSocketChannel` tùy tiện vì channel và event loop có yêu cầu tương thích.

## 5. Bind, accept và đăng ký child là các bước khác nhau

### 5.1. Bind listener

~~~java
ChannelFuture bindFuture = bootstrap.bind("127.0.0.1", 9000);

// Listener để xử lý khi bind hoàn tất, không chặn I/O EventLoop.
bindFuture.addListener((ChannelFuture future) -> {
    if (future.isSuccess()) {
        System.out.println("Listening on " + future.channel().localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
    }
});
~~~

`bind(...)` trả `ChannelFuture` vì thao tác có thể hoàn thành bất đồng bộ. Khi bind thành công, parent Channel đã có listener hoạt động ở địa chỉ/cổng đã chọn. Nếu cổng bị chiếm, quyền bind không đủ hoặc transport có lỗi, future thất bại; không được tiếp tục thông báo “server sẵn sàng” chỉ vì đã gọi `bind()`.

`bindFuture.sync()` có thể dùng trong **main thread** của chương trình để chờ server khởi động; không chờ như vậy trong một callback đang chạy trên event loop.

### 5.2. Accept child Channel

Khi listener có kết nối chờ, parent Channel nhận sự kiện I/O và Netty xử lý accept ở tầng transport. Ở NIO, có thể liên hệ tới sự kiện `OP_ACCEPT` của Java `Selector` và `ServerSocketChannel.accept()`. Netty che phần vòng lặp selector/accept, cung cấp child Channel qua cơ chế nội bộ của server bootstrap.

Trong kiến trúc TCP thông thường:

~~~text
Hệ điều hành: có kết nối mới
       ↓
Boss EventLoop: parent channel sẵn sàng ACCEPT
       ↓
Netty transport accept kết nối
       ↓
Tạo child Channel + áp dụng child options/pipeline
       ↓
Đăng ký child Channel với worker EventLoopGroup
       ↓
Worker EventLoop xử lý I/O của child Channel
~~~

Ứng dụng **thường không phải** viết `while (serverSocket.accept() != null)` hoặc tự gọi `register()` cho từng socket như Java NIO thuần. Phần đó thuộc hạ tầng Netty. Nhưng ứng dụng vẫn phải quyết định giới hạn kết nối, hành vi khi lỗi, timeout, TLS và nghiệp vụ xử lý message.

### 5.3. Đăng ký child vào worker group

Nhóm worker lựa chọn một EventLoop cho child Channel mới, thực hiện đăng ký I/O và kích hoạt các callback vòng đời. Trong triển khai phổ biến, nhiều child được phân phối qua các EventLoop của nhóm theo một chiến lược lựa chọn; không nên phụ thuộc nghiệp vụ vào thuật toán hoặc thứ tự phân phối cụ thể.

Một child Channel được đăng ký thường tiếp tục dùng cùng EventLoop cho I/O trong thời gian đăng ký đó. Ví dụ, worker group có ba EventLoop và sáu child Channel:

| Child Channel | EventLoop minh họa | Ý nghĩa |
|---|---|---|
| A | W1 | A có pipeline và state riêng |
| B | W2 | B có pipeline và state riêng |
| C | W3 | C có pipeline và state riêng |
| D | W1 | A và D chia sẻ thời gian CPU của W1 |
| E | W2 | B và E chia sẻ W2 |
| F | W3 | C và F chia sẻ W3 |

Bảng minh họa cách phân phối có thể xảy ra, không phải cam kết round-robin tuyệt đối cho mọi cấu hình. Một child phát sinh tải CPU lớn có thể làm các child **cùng EventLoop** bị chậm. Worker group không mặc định di chuyển channel đang hoạt động sang loop khác để cân bằng tải.

## 6. Các callback quan trọng trong vòng đời child Channel

Một handler có thể quan sát nhiều sự kiện:

| Callback | Ý nghĩa trong sử dụng thông thường | Việc thường làm |
|---|---|---|
| `handlerAdded(ctx)` | Handler đã được thêm vào pipeline | Khởi tạo tài nguyên handler, nếu cần |
| `channelRegistered(ctx)` | Channel đã được đăng ký vào EventLoop | Quan sát event loop, gắn trạng thái đăng ký |
| `channelActive(ctx)` | Channel chuyển sang trạng thái active | Khởi tạo phiên, theo dõi kết nối mới |
| `channelRead(ctx, msg)` | Inbound message được chuyển qua pipeline | Decode/validate/xử lý hoặc chuyển tiếp |
| `channelReadComplete(ctx)` | Một lượt đọc inbound hoàn tất theo pipeline | Flush/batching hoặc tiếp tục xử lý |
| `channelWritabilityChanged(ctx)` | Trạng thái writable thay đổi | Điều tiết producer/backpressure |
| `userEventTriggered(ctx, evt)` | Sự kiện do handler khác hoặc ứng dụng phát | Idle timeout, handshake events |
| `exceptionCaught(ctx, cause)` | Có exception được chuyển qua pipeline | Log có kiểm soát, đóng/khôi phục theo chính sách |
| `channelInactive(ctx)` | Channel không còn active | Kết thúc phiên, dọn state, metrics |
| `channelUnregistered(ctx)` | Channel không còn đăng ký EventLoop | Cleanup nếu vẫn còn state liên quan |
| `handlerRemoved(ctx)` | Handler được gỡ khỏi pipeline | Dọn tài nguyên do handler quản lý |

### 6.1. Registered và active không đồng nghĩa

`channelRegistered` cho biết channel đã gắn với event loop; `channelActive` cho biết channel chuyển sang trạng thái active theo transport. Với accepted TCP child trong cách triển khai thông dụng, chúng thường xảy ra trong quá trình đăng ký kết nối, nhưng hai callback **biểu đạt hai trạng thái khác nhau**.

Không được coi cứ có `handlerAdded` thì socket đã sẵn sàng gửi/nhận. Một initializer có thể thêm handler vào pipeline **trước** khi channel được đăng ký, vì thế trong một số ngữ cảnh `ctx.executor()` hoặc `channel.eventLoop()` chưa phù hợp để giả định thao tác I/O đã hoạt động.

### 6.2. channelActive nên làm việc ngắn

Ví dụ theo dõi số kết nối qua pipeline:

~~~java
public final class SessionLifecycleHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("active: " + ctx.channel().id());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.println("inactive: " + ctx.channel().id());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

Đây là handler học tập: `System.out.println` có thể thực hiện I/O chặn, nên không ghi log mỗi message theo cách này trên production. Trong handler adapter, việc gọi `ctx.fireChannelActive()` / `ctx.fireChannelInactive()` giúp sự kiện tiếp tục đến handler inbound phía sau. Trong ứng dụng thực, cần đảm bảo cleanup kể cả khi exception trong callback.

### 6.3. ChannelInitializer được dùng để dựng pipeline con

~~~java
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel child) {
        ChannelPipeline p = child.pipeline();

        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("business", new LineRequestHandler());
    }
});
~~~

Trong ví dụ này, `LineRequestHandler` là handler ứng dụng tự triển khai, thường khởi tạo instance riêng trong mỗi lần `initChannel`. `ChannelInitializer` giúp chuẩn hóa cấu hình cho mọi child và tự gỡ mình khỏi pipeline sau khi khởi tạo.

**Thứ tự handler quan trọng:** inbound đi từ frame decoder đến string decoder rồi handler nghiệp vụ; outbound từ handler nghiệp vụ đi ngược qua string encoder đến socket. Nếu có `SslHandler`, nó thường được đặt phía đầu pipeline, trước giải mã giao thức ứng dụng.

## 7. Ví dụ TCP server hoàn chỉnh: nhận child và trả lời theo dòng

Ví dụ dùng Netty 4.1.x, Java 11+ và NIO transport. Server lắng nghe loopback `127.0.0.1:9000`, nhận nhiều client đồng thời và echo lại một dòng được gửi kèm ký tự xuống dòng.

Mỗi child Channel có pipeline riêng. Server quản lý tập child bằng `ChannelGroup` để có thể đóng chúng khi chương trình dừng. Mục tiêu là thấy rõ **boss nhận kết nối**, **worker xử lý child**, và **listener đóng không có nghĩa mọi child tự đóng**.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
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
import io.netty.util.concurrent.GlobalEventExecutor;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ChildConnectionServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    // ChannelGroup là cấu trúc hỗ trợ theo dõi nhiều Channel đồng thời.
    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("trackChild",
                                new ChannelInboundHandlerAdapter() {
                                    @Override
                                    public void channelActive(
                                            ChannelHandlerContext ctx) {
                                        CHILDREN.add(ctx.channel());
                                        ctx.fireChannelActive();
                                    }

                                    @Override
                                    public void channelInactive(
                                            ChannelHandlerContext ctx) {
                                        // ChannelGroup tự loại bỏ Channel đã đóng.
                                        ctx.fireChannelInactive();
                                    }
                                })
                            .addLast("framing",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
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
                                        // Đường xử lý rất ngắn trên worker loop.
                                        ctx.writeAndFlush("echo: " + line + "\n")
                                           .addListener(
                                               ChannelFutureListener
                                                   .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Production: log lỗi/metrics có kiểm soát.
                                        ctx.close();
                                    }
                                });
                    }
                });

            listener = bootstrap
                .bind(new InetSocketAddress("127.0.0.1", PORT))
                .sync()
                .channel();

            System.out.println("Listening: " + listener.localAddress());

            // Chờ yêu cầu đóng listener từ luồng hoặc tác nhân quản trị khác.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            // Đóng các client còn mở; ví dụ ưu tiên cleanup, không drain.
            CHILDREN.close().awaitUninterruptibly();

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 7.1. Đọc đoạn code theo ba phạm vi

**Phạm vi parent:**

~~~java
.group(boss, workers)
.channel(NioServerSocketChannel.class)
.option(ChannelOption.SO_BACKLOG, 128)
~~~

Parent lắng nghe TCP trên loopback. Một boss EventLoop quản lý listener trong cấu hình ví dụ; worker group gồm hai loop có thể quản lý nhiều client.

**Phạm vi child:**

~~~java
.childOption(ChannelOption.TCP_NODELAY, true)
.childOption(ChannelOption.SO_KEEPALIVE, true)
.childHandler(new ChannelInitializer<SocketChannel>() { ... })
~~~

Mỗi accepted socket có options và pipeline riêng. `ChannelInitializer` cấu hình framing, codec, theo dõi phiên và logic echo.

**Phạm vi lifecycle:**

~~~java
listener.closeFuture().sync();
// ...
CHILDREN.close().awaitUninterruptibly();
boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

`closeFuture()` của listener chỉ báo parent channel đã đóng. Accepted child Channel đang mở có vòng đời riêng; vì vậy ví dụ dùng `CHILDREN` để đóng chủ động trước khi shutdown các group. Netty `ChannelGroup` tự loại bỏ channel đã đóng khỏi tập, giúp tránh tích tụ những tham chiếu cũ.

Đây là ví dụ đơn giản: client được thêm vào group lúc `channelActive`. Trong production cần quyết định giới hạn số kết nối và chính sách từ chối **sớm trong lúc accept/đăng ký**, tránh để các kết nối mới tràn vào trong thời gian server đang drain.

### 7.2. Vì sao không xử lý nghiệp vụ trong boss?

Boss thread nên giữ chi phí accept thấp. Nếu chèn công việc truy vấn database hoặc xử lý payload vào parent handler, vòng lặp nhận kết nối mới sẽ bị trì hoãn, có thể khiến backlog tăng và client gặp timeout.

Child worker cũng không phải nơi thích hợp để gọi JDBC đồng bộ hoặc `Thread.sleep()`. Một worker EventLoop phục vụ nhiều child; blocking trên một child làm chậm các child dùng chung loop.

### 7.3. Ghi phản hồi qua ChannelFuture

`ctx.writeAndFlush(...)` là thao tác bất đồng bộ, trả về `ChannelFuture`. Listener `ChannelFutureListener.CLOSE_ON_FAILURE` trong ví dụ đóng child nếu thao tác ghi thất bại.

Khi future thành công, điều đó **không khẳng định** ứng dụng ở đầu bên kia đã xử lý phản hồi. Nếu giao thức cần xác nhận ở mức nghiệp vụ, phải thiết kế ACK, timeout hoặc retry riêng.

### 7.4. Vì sao decoder giới hạn 4096 byte?

TCP là luồng byte: một lần `channelRead` không nhất thiết tương ứng một request hoàn chỉnh. `LineBasedFrameDecoder` gom byte đến khi thấy ký tự kết thúc dòng và giới hạn số byte để tránh client gửi dòng quá dài gây tăng bộ nhớ vô hạn.

Trong ví dụ, handler echo nhận `String`, không trực tiếp giữ `ByteBuf` qua callback. Nếu tự viết handler nhận `ByteBuf` thì phải quản lý ownership/reference counting chính xác: handler giữ sau callback cần `retain()` và `release()` đúng thời điểm; handler chuyển tiếp message phải tuân thủ hợp đồng chuyển quyền sở hữu.

### 7.5. Kiểm thử thủ công trên localhost

Chạy server trong một terminal, sau đó dùng một chương trình Java đơn giản làm client; lời gọi blocking trong **chương trình thử** không ảnh hưởng mô hình event loop của server:

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.BufferedWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoClientProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            BufferedWriter writer = new BufferedWriter(
                new OutputStreamWriter(
                    socket.getOutputStream(), StandardCharsets.UTF_8));
            BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            writer.write("ping\n");
            writer.flush();

            String response = reader.readLine();
            if (!"echo: ping".equals(response)) {
                throw new AssertionError("Unexpected: " + response);
            }

            System.out.println("OK: " + response);
        }
    }
}
~~~

Kết quả mong đợi: `OK: echo: ping`. Dùng thêm nhiều client đồng thời để quan sát nhiều child Channel. Nếu một client đóng socket, những client khác vẫn giữ kết nối và server vẫn có thể tiếp nhận client mới.

**Lưu ý:** đây là code minh họa để học; việc thực thi thực tế đòi hỏi cấu hình dependency Netty đúng phiên bản. Không có benchmark hoặc kết quả thực nghiệm nào được giả định là đã chạy trong bài.

## 8. Những lỗi thường xảy ra giữa accept và xử lý child

### 8.1. Bind thất bại

Các nguyên nhân: cổng bị chiếm, quyền truy cập cổng không phù hợp, địa chỉ bind không tồn tại hoặc cấu hình transport không hợp lệ.

Cách xử lý: kiểm tra `ChannelFuture.cause()`, dừng startup với thông báo rõ, đóng những group đã tạo; không log “ready” khi future còn pending hoặc thất bại.

### 8.2. Accept thành công nhưng child đăng ký thất bại

Việc tạo accepted socket và đăng ký nó vào worker loop là **những bước riêng**. Có thể gặp lỗi do worker group đã shutdown, tài nguyên thiếu hoặc lỗi transport. Netty thường xử lý cleanup khi registration thất bại, nhưng ứng dụng vẫn phải theo dõi lỗi, giới hạn tải và bảo đảm các tài nguyên tự cấp phát trong initializer được thu hồi.

Không tự suy luận “client đã TCP connected nên chắc chắn mọi handler của child đã active và có thể xử lý nghiệp vụ”.

### 8.3. Nhiều client connect đồng thời làm cạn tài nguyên

Khả năng accept nhiều kết nối không đồng nghĩa server có thể giữ mọi kết nối mãi:

- Mỗi child tiêu thụ socket/file descriptor;
- Handler có state riêng, inbound/outbound buffer và timer;
- Nếu có TLS, handshake và context tạo thêm chi phí;
- Có thể xuất hiện nhiều kết nối idle hoặc reconnect storm.

Cần giới hạn client đang mở, thiết lập idle timeout, giới hạn kích thước frame, khả năng xử lý handshake, memory budget và chính sách từ chối kết nối quá tải. `SO_BACKLOG` không thay thế connection quota.

### 8.4. Lỗi trong child không có nghĩa nên đóng listener

Một client gửi frame hỏng hoặc bị ngắt bất ngờ nên chủ yếu ảnh hưởng **child Channel** đó. Handler của child có thể log/metric phù hợp rồi gọi `ctx.close()`. Không nên đóng server listener chỉ vì một message lỗi từ một client, trừ khi sự kiện phản ánh sự cố hệ thống nghiêm trọng hoặc chính sách chủ động yêu cầu dừng.

### 8.5. Đóng parent không tự đóng tất cả child

Nếu chỉ gọi:

~~~java
listener.close();
~~~

thì listener sẽ ngừng nhận kết nối mới, nhưng các TCP child đã accept có thể vẫn đang hoạt động. Khi shutdown, cần thiết kế rõ ba giai đoạn:

1. **Stop accepting:** đóng parent listener và chặn đăng ký client mới.
2. **Drain/close children:** hoàn tất các phản hồi đang xử lý hoặc đóng cưỡng bức sau timeout.
3. **Release resources:** đóng child, hủy timer, dừng executor nghiệp vụ, shutdown boss/worker groups.

Trong code mẫu, `CHILDREN.close()` đóng trực tiếp các client còn lại, nên phù hợp cleanup đơn giản chứ không bảo đảm hoàn thành mọi request đang chờ. Production cần thời hạn drain và xử lý yêu cầu đang chạy.

## 9. Điều tiết tải khi xử lý nhiều kết nối con

Khi client đọc chậm, các phản hồi đang chờ trong outbound buffer của child tăng lên. Nếu ứng dụng tiếp tục tạo phản hồi không giới hạn, memory có thể tăng dù boss vẫn accept bình thường.

Các công cụ cần phối hợp:

- `Channel.isWritable()` và `channelWritabilityChanged(...)` cho biết một tín hiệu về khả năng nhận thêm dữ liệu ghi theo ngưỡng.
- `ChannelOption.WRITE_BUFFER_WATER_MARK` cấu hình ngưỡng low/high cho outbound buffer của mỗi child.
- `ChannelConfig.setAutoRead(false)` hoặc điều khiển `read()` cho phép tạm dừng nhận dữ liệu khi đã thiết kế cơ chế resume.
- Queue có giới hạn, timeout, rate limit và bảo vệ toàn hệ thống cần được triển khai ở tầng ứng dụng.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Chính sách minh họa: phát tín hiệu cho producer của channel này.
    notifyProducer(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`notifyProducer` là API do ứng dụng tự xây, **không phải** method Netty. Không tự động viết `setAutoRead(false)` ở mọi trường hợp: nếu giao thức cần tiếp tục đọc để xử lý tín hiệu cho phép tiến triển, việc ngừng đọc vô điều kiện có thể gây kẹt. Luôn xác định điều kiện bật đọc trở lại và giới hạn tổng lượng dữ liệu đang chờ.

### 9.1. Có thể offload tác vụ chặn sang executor riêng

Một handler child thực hiện JDBC blocking trong 500 ms trên worker EventLoop có thể trì hoãn hàng trăm child khác cùng loop. Đưa tác vụ đó sang pool có giới hạn:

~~~java
// Pseudocode: businessPool có queue giới hạn và được quản lý lifecycle.
try {
    businessPool.execute(() -> {
        Result result = blockingDatabaseCall(requestData);

        channel.eventLoop().execute(() -> {
            if (channel.isActive()) {
                channel.writeAndFlush(encodeResponse(result));
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Từ chối hoặc giảm tải theo chính sách; không queue vô hạn.
}
~~~

`businessPool`, `Result`, `requestData` và `encodeResponse` là thành phần ứng dụng tự xây. Nếu request data bắt nguồn từ `ByteBuf`, phải copy hoặc quản lý retain/release trước khi rời callback. Ngoài ra, nhiều task độc lập có thể hoàn thành không theo thứ tự request; cần thêm sequence/correlation ID hoặc giới hạn đồng thời theo channel nếu giao thức đòi đúng thứ tự.

Offload giúp event loop không bị chặn nhưng không giảm tải tự thân cho database; vẫn cần queue capacity, timeout, cancel, metrics và cleanup.

## 10. Thời điểm thích hợp để đặt TLS và xác thực

Nếu TCP server phải mã hóa kết nối, có thể đặt `SslHandler` ở đầu **child pipeline**, trước codec ứng dụng:

~~~java
SslHandler sslHandler = sslContext.newHandler(child.alloc());

child.pipeline()
    .addLast("tls", sslHandler)
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("decoder", new CustomProtocolDecoder())
    .addLast("auth", new AuthenticationHandler())
    .addLast("business", new ApplicationHandler());
~~~

Ví dụ này là cấu trúc ý tưởng: `sslContext` cần được tạo với chứng thư/trust phù hợp và các handler còn lại do ứng dụng xây dựng. Độ dài frame, phiên bản TLS, client authentication, timeout handshake và kích thước buffer đều phải được xem xét. Cách thức bắt tay TLS diễn ra trên child, **không phải parent listener xử lý payload client**.

Không được coi sự kiện `channelActive` đồng nghĩa TLS handshake đã thành công. Với `SslHandler`, cần xử lý kết quả `handshakeFuture()` hoặc sự kiện handshake liên quan trước khi coi kết nối đã xác thực sẵn sàng cho nghiệp vụ.

### 10.1. Khi nào xác thực nên chạy?

Có nhiều lớp xác thực:

1. **Transport/TLS:** xác thực chứng thư phía server và tùy nhu cầu, mTLS với phía client.
2. **Giao thức ứng dụng:** token, thiết bị, tài khoản hoặc định danh phiên.
3. **Phân quyền theo request:** quyết định thiết bị/client có được thực hiện lệnh cụ thể không.

Không nên tạo session đã xác thực chỉ vì child đã được accept. Với thiết bị TCP gửi frame riêng, thực hiện xác thực sau khi TLS hoàn tất và frame đã parse hợp lệ. Đặt timeout/giới hạn để client không thể giữ mãi kết nối ở trạng thái chưa xác thực.

## 11. Cách quan sát parent và child lúc chạy

Khi vận hành, cần nhận biết liệu hệ thống nghẽn ở **accept**, **đăng ký child**, **xử lý I/O** hay **downstream**:

| Chỉ số/sự kiện | Ý nghĩa |
|---|---|
| Lỗi bind/accept, tốc độ connection mới | Vấn đề listener, kernel backlog, cấu hình bind |
| Số child Channel đang active | Quy mô kết nối đang phục vụ |
| Thời gian/ lỗi đăng ký child | Worker group hoặc tài nguyên trong giai đoạn khởi tạo |
| Số child trên từng EventLoop | Độ phân phối kết nối, không đồng nghĩa tải CPU |
| Độ trễ event loop, task queue, handler duration | Callback chậm hoặc có blocking |
| Số byte pending / trạng thái `isWritable` | Client chậm, outbound pressure |
| TLS handshake failures/latency | Lỗi chứng thư, mã hóa, client không hợp lệ |
| Lỗi decode/frame, read timeout, disconnect | Chất lượng dữ liệu và tình trạng mạng |
| Direct memory/heap/GC, số file descriptor | Rò rỉ hoặc quá tải tài nguyên |

Có thể ghi `ctx.channel().id()`, địa chỉ peer và tên event loop trong log chẩn đoán có kiểm soát, nhưng tránh log dữ liệu nhạy cảm hoặc log đồng bộ quá nhiều từ event loop. Mỗi event loop có thể phục vụ rất nhiều child; số lượng child cân bằng chưa chắc thông lượng/CPU cân bằng.

Trong Netty, `EmbeddedChannel` giúp kiểm thử logic pipeline, framing, handler và reference counting mà không cần TCP socket. Tuy nhiên, **`EmbeddedChannel` không thay thế test thực tế của `ServerBootstrap.bind()`, accept, registration, TLS handshake qua mạng hoặc hành vi nhiều kết nối**.

## 12. Kịch bản thực hành và kiểm thử

### Bài tập 1 — Dự đoán hành vi của hai client

Server có một boss EventLoop và hai worker EventLoop. Client A và B đã được accept; cả hai có pipeline echo riêng.

Hãy giải thích:

1. Tại sao A có thể được xử lý trên cùng worker với B?
2. Khi A đóng kết nối, B có phải đóng theo không?
3. Khi parent listener đóng, B có chắc chắn đóng ngay không?
4. Tại sao callback blocking trong A có thể làm B bị chậm nếu chung worker?

**Gợi ý:** child có vòng đời riêng, còn event loop là tài nguyên xử lý I/O có thể chia sẻ.

### Bài tập 2 — Phân biệt handler và childHandler

Cho cấu hình:

~~~java
bootstrap
    .handler(new LoggingHandler(LogLevel.INFO))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new MyDecoder());
            channel.pipeline().addLast(new MyHandler());
        }
    });
~~~

Trả lời: handler nào nhìn thấy sự kiện accept từ parent? Handler nào xử lý payload của child? Nếu muốn thêm TLS cho từng client, cần đặt ở đâu? Vì sao không đặt decoder ứng dụng trực tiếp vào parent pipeline?

### Bài tập 3 — Thử nhiều client

Khởi chạy `ChildConnectionServer`, sau đó:

- Mở ba TCP client cùng lúc và gửi từng dòng ngắn.
- Đóng client thứ nhất, kiểm tra hai client còn lại vẫn nhận phản hồi.
- Gửi một dòng dài vượt 4096 byte và quan sát cách decoder phát lỗi.
- Tạo client kết nối rồi đứng yên không gửi dữ liệu; giải thích vì sao cần idle timeout.
- Thử đóng listener trong khi còn client, quan sát riêng trạng thái của chúng theo chính sách shutdown.

Ghi lại những thứ đã quan sát thực tế. Với production, bổ sung bộ đếm active connection, metrics và giới hạn tải trước khi chạy thử số lượng lớn.

### Bài tập 4 — Xử lý lỗi khi worker quá tải

Một gateway tăng nhanh từ 1.000 lên 20.000 client trong vài giây. Các child cùng gửi yêu cầu xác thực cần truy vấn database đồng bộ.

Hãy thiết kế cơ chế: giới hạn số kết nối mới và tổng đang mở, timeout xác thực, pool nghiệp vụ có queue giới hạn, chính sách từ chối khi quá tải, và điểm đóng child để không ảnh hưởng listener toàn hệ thống. Giải thích vì sao tăng `SO_BACKLOG` hoặc số worker EventLoop không tự giải quyết nghẽn database.

### Bài tập 5 — Kiểm thử pipeline bằng EmbeddedChannel

Giả sử child pipeline có `LineBasedFrameDecoder` và `StringDecoder`. Hãy kiểm tra rằng chuỗi byte `hello\nworld\n` được tách thành hai message riêng, đồng thời frame vượt ngưỡng bị từ chối.

Ví dụ kiểm thử phần framing bằng API `EmbeddedChannel`:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(64),
    new StringDecoder(StandardCharsets.UTF_8)
);

try {
    channel.writeInbound(
        Unpooled.copiedBuffer("hello\nworld\n", StandardCharsets.UTF_8)
    );

    String first = channel.readInbound();
    String second = channel.readInbound();

    assertEquals("hello", first);
    assertEquals("world", second);
} finally {
    channel.finishAndReleaseAll();
}
~~~

Cần import `EmbeddedChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `Unpooled`, `StandardCharsets` và assertion phù hợp của JUnit. Đoạn test minh họa handler hoạt động đúng khi hai frame tới trong một buffer; nên bổ sung trường hợp một frame đến theo nhiều mảnh và test frame quá dài.

Để xác minh **accept và worker registration**, hãy viết integration test dùng một TCP client thật kết nối tới listener trên loopback (có thể bind cổng 0 để OS cấp cổng tạm), sau đó kiểm tra `channelActive`, trao đổi frame và cleanup. `EmbeddedChannel` chỉ kiểm tra pipeline theo event giả lập.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Một kết nối TCP là một server Channel.” | Listener là parent; mỗi kết nối đã accept có child Channel riêng. |
| “Boss xử lý mọi byte payload của client.” | Boss thường xử lý accept; child được đăng ký với worker để đọc/ghi. |
| “`handler(...)` và `childHandler(...)` tương đương.” | Cái đầu áp dụng cho parent, cái sau áp dụng cho child. |
| “`option(...)` và `childOption(...)` giống nhau.” | Cấu hình của parent khác socket options của accepted child. |
| “Bind thành công tức tất cả child đều đã active.” | Bind chỉ nói listener đã hoạt động; child có vòng đời riêng khi được accept. |
| “Nhiều worker thread hơn tức có thể phục vụ nhiều client hơn vô hạn.” | Tài nguyên, CPU, buffer, downstream và workload vẫn giới hạn. |
| “`channelActive` nghĩa là TLS và authentication đều thành công.” | TCP active khác handshake/xác thực ở tầng cao. |
| “Đóng listener là mọi child tự động đóng.” | Phải có chính sách quản lý/đóng những child còn mở. |
| “`writeAndFlush` đã chuyển dữ liệu đến ứng dụng phía client.” | Chỉ có future báo kết quả của thao tác ghi trong Netty. |
| “Một client lỗi cần dừng toàn server.” | Thường đóng child lỗi và giữ listener/child khác hoạt động. |
| “Chặn trong child handler chỉ ảnh hưởng một client.” | Một worker EventLoop có thể phục vụ nhiều child. |

## 14. Checklist thiết kế một TCP server dùng Netty

- [ ] Chọn đúng `ServerBootstrap`, parent/child group và Channel class cho transport đang dùng.
- [ ] Phân biệt rõ `handler`/`childHandler` và `option`/`childOption`.
- [ ] Chỉ thông báo readiness sau khi bind future thành công.
- [ ] Đặt codec, framing, TLS và xác thực vào **child pipeline** đúng thứ tự.
- [ ] Tách thao tác blocking/nặng khỏi worker event loop.
- [ ] Xử lý EOF, lỗi decode, timeout và ngắt kết nối theo từng child.
- [ ] Dùng `ChannelFuture`/listener để xử lý thao tác ghi bất đồng bộ.
- [ ] Giới hạn active connections, frame size, outbound buffers và task queues.
- [ ] Khi cần giữ `ByteBuf` ngoài callback, quản lý reference counting đúng quyền sở hữu.
- [ ] Giám sát accept errors, active child count, event-loop latency, TLS failures và backpressure.
- [ ] Khi shutdown, dừng accept, drain/close children và shutdown boss/worker groups.
- [ ] Kiểm thử pipeline bằng `EmbeddedChannel` và đường accept/registration bằng integration test có socket thật.

**Điểm mấu chốt:** `ServerBootstrap` tổ chức hai luồng trách nhiệm: **parent Channel do boss EventLoop tiếp nhận kết nối**, còn **child Channel được đăng ký vào worker EventLoop để xử lý dữ liệu**. Mỗi child có pipeline, trạng thái và vòng đời riêng, nhưng chia sẻ tài nguyên I/O với các child khác. Hiểu ranh giới này là nền tảng để thiết kế server Netty có khả năng mở rộng, kiểm soát bộ nhớ, xử lý lỗi cục bộ và dừng hệ thống đúng cách.
