# Xây dựng TCP server tối thiểu từ bind đến shutdown

> **Chương:** TCP server  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một TCP server Netty tối thiểu cần thực hiện trọn một vòng đời: **tạo EventLoopGroup → cấu hình ServerBootstrap → bind địa chỉ → nhận kết nối → cài pipeline cho từng client → xử lý dữ liệu bất đồng bộ → đóng server và các client → shutdown EventLoopGroup**.

Phần khó không nằm ở một lệnh `bind()`. Điều quan trọng là hiểu hai nhóm EventLoop khác nhau, biết option nào áp dụng cho listening socket và option nào áp dụng cho socket của từng client, giữ main thread chờ đúng Future, và đóng tài nguyên theo đúng thứ tự. Nếu bỏ sót bước shutdown hoặc gọi thao tác blocking trong EventLoop, một server nhỏ có thể treo, rò rỉ thread hoặc không còn nhận request mới.

Bài này xây dựng một TCP echo server bằng Netty 4.2 NIO, đi từ khởi tạo tới shutdown, sau đó giải thích từng bước, lỗi bind, lifecycle của child Channel, kiểm thử và các quyết định cần có trước khi đưa server vào vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `ServerBootstrap`, listening `Channel` và child `Channel` được tạo cho mỗi TCP connection.
2. Giải thích vai trò của boss group và worker group.
3. Cấu hình `NioServerSocketChannel`, parent options, child options và `ChannelInitializer`.
4. Hiểu `bind()` là thao tác bất đồng bộ và sử dụng `ChannelFuture` đúng cách.
5. Xây dựng pipeline có framing, decoder, encoder và business handler.
6. Theo dõi `closeFuture()` và phân biệt đóng listener với đóng các kết nối client.
7. Thiết kế shutdown idempotent, đóng child channels và gọi `shutdownGracefully()`.
8. Tránh gọi `sync()`, `await()` hoặc I/O blocking trong EventLoop.
9. Kiểm thử logic handler bằng `EmbeddedChannel` và kiểm tra bind/accept bằng integration test.
10. Nhận diện các giới hạn của echo server và những phần phải bổ sung cho production.

## 2. Kiến trúc TCP server trong Netty

`ServerBootstrap` tạo và cấu hình một listening Channel. Listening Channel bind vào địa chỉ/port và chờ các kết nối TCP mới. Khi accept một kết nối, Netty tạo một **child Channel** để trao đổi dữ liệu với client đó.

~~~mermaid
flowchart TB
    C1["TCP client A"] --> L["Listening Channel<br/>NioServerSocketChannel"]
    C2["TCP client B"] --> L
    C3["TCP client C"] --> L
    L --> B["Boss EventLoopGroup<br/>accept connections"]
    B --> W["Worker EventLoopGroup"]
    W --> A["Child Channel A<br/>pipeline A"]
    W --> D["Child Channel B<br/>pipeline B"]
    W --> E["Child Channel C<br/>pipeline C"]
    A --> H1["Decoder → Handler → Encoder"]
    D --> H2["Decoder → Handler → Encoder"]
    E --> H3["Decoder → Handler → Encoder"]
~~~

Hai loại Channel cần phân biệt:

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| Parent/listening Channel | Bind địa chỉ server và accept connection. | `NioServerSocketChannel` |
| Child/client Channel | Đọc và ghi dữ liệu của một connection đã accept. | `NioSocketChannel` |
| Boss EventLoop | Theo dõi accept event của listening Channel. | Một hoặc một số event loop theo cấu hình. |
| Worker EventLoop | Xử lý read/write event cho child Channel. | Một nhóm EventLoop dùng chung nhiều child Channel. |

**Không tạo một worker thread cho mỗi client.** Một EventLoop có thể phục vụ nhiều Channel; Netty phân phối Channel lên các EventLoop trong group. Mỗi Channel thường gắn với một EventLoop trong vòng đời của nó để xử lý I/O và callback theo thứ tự phù hợp.

## 3. Boss group và worker group

Trong mô hình server TCP:

- **Boss group** nhận các sự kiện accept từ listening socket.
- **Worker group** xử lý I/O trên các socket con sau khi kết nối được accept.

Boss group thường có ít thread hơn worker group vì nhiệm vụ accept thường nhẹ. Worker group phục vụ nhiều connection và chịu tải đọc/ghi, codec, callback handler. Số thread mặc định phụ thuộc cấu hình và phiên bản; đừng giả định mỗi group luôn có một thread hoặc luôn bằng số CPU.

Với Netty 4.2 NIO, ví dụ sử dụng `MultiThreadIoEventLoopGroup` và `NioIoHandler.newFactory()`:

~~~java
EventLoopGroup bossGroup = new MultiThreadIoEventLoopGroup(
    1, NioIoHandler.newFactory());

EventLoopGroup workerGroup = new MultiThreadIoEventLoopGroup(
    NioIoHandler.newFactory());
~~~

Đây là các nhóm EventLoop **dùng lâu dài trong vòng đời server**. Không tạo chúng trong mỗi `channelRead`, mỗi request hoặc mỗi kết nối client. Nếu tạo group mới liên tục, số thread, selector và tài nguyên native có thể tăng không kiểm soát.

### Nếu dùng Netty 4.1

Netty 4.1 thường dùng API transport cụ thể như `NioEventLoopGroup`. Ví dụ trong bài lấy API NIO của Netty 4.2 làm chuẩn; khi project chạy 4.1, hãy dùng constructor và API tương ứng với dependency đã khóa phiên bản, không trộn class của hai thế hệ API trong cùng project.

## 4. ServerBootstrap: nơi khai báo server

`ServerBootstrap` là builder cấu hình server. Các thành phần quan trọng:

| API | Vai trò |
| --- | --- |
| `group(bossGroup, workerGroup)` | Gắn hai group accept và I/O child. |
| `channel(NioServerSocketChannel.class)` | Chọn loại listening Channel. |
| `option(...)` | Cấu hình option cho parent/listening Channel. |
| `childOption(...)` | Cấu hình option cho mỗi child Channel sau accept. |
| `handler(...)` | Cài handler trên parent Channel nếu cần. |
| `childHandler(...)` | Cài pipeline cho từng child Channel. |
| `bind(address)` | Bắt đầu bind và trả `ChannelFuture`. |

Ví dụ:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new EchoHandler());
        }
    });
~~~

`SO_BACKLOG` là option của listening socket, điều khiển gợi ý/giới hạn hàng đợi accept theo semantics của OS. `TCP_NODELAY` và `SO_KEEPALIVE` thường cấu hình cho socket kết nối với client, do đó dùng `childOption`. Giá trị backlog thực tế còn chịu giới hạn hệ điều hành; đặt 128 không có nghĩa server chắc chắn giữ được đúng 128 connection chờ accept trong mọi môi trường.

## 5. Parent options và child options

Nhầm `option` với `childOption` là lỗi cấu hình thường gặp:

| Option | Thường đặt ở | Ý nghĩa |
| --- | --- | --- |
| `SO_BACKLOG` | `.option(...)` | Kích thước backlog accept do OS quản lý. |
| `SO_REUSEADDR` | Parent socket (tùy OS/deployment) | Ảnh hưởng khả năng bind lại địa chỉ trong một số trạng thái socket. |
| `SO_RCVBUF` | Parent hoặc child tùy socket cần cấu hình | Kích thước receive buffer socket. |
| `SO_SNDBUF` | Parent hoặc child tùy socket cần cấu hình | Kích thước send buffer socket. |
| `TCP_NODELAY` | `.childOption(...)` | Tắt Nagle trên từng TCP connection. |
| `SO_KEEPALIVE` | `.childOption(...)` | Bật TCP keepalive theo cấu hình OS. |
| `AUTO_READ` | Thường child | Điều khiển tự động yêu cầu đọc tiếp; có thể dùng cho backpressure nếu quản lý cẩn thận. |
| `ALLOCATOR` | Parent/child theo nhu cầu | Chọn `ByteBufAllocator` cho Channel tương ứng. |
| `WRITE_BUFFER_WATER_MARK` | Thường child | Ngưỡng báo Channel writable/unwritable theo pending outbound bytes. |

Các option có thể phụ thuộc transport và hệ điều hành. Không phải mọi option có hiệu lực trên mọi loại Channel; hãy kiểm tra Javadoc của `ChannelOption` và transport đang dùng.

`TCP_NODELAY=true` tắt Nagle để gửi các đoạn dữ liệu nhỏ mà không đợi gom thêm dữ liệu theo cơ chế đó; điều này có thể giảm latency nhưng tăng số packet. `SO_KEEPALIVE=true` bật TCP keepalive do OS thực hiện; chu kỳ probe và ngưỡng phát hiện thường do hệ điều hành cấu hình, vì vậy nó **không thay thế heartbeat/timeout nghiệp vụ** của protocol.

## 6. ChannelInitializer và pipeline của từng client

`childHandler(new ChannelInitializer<SocketChannel>() { ... })` được gọi khi một child Channel được tạo. Đây là nơi cài các handler **riêng cho từng kết nối**.

Một pipeline text protocol thường có dạng:

~~~text
Inbound:
socket → LineBasedFrameDecoder → StringDecoder → EchoHandler

Outbound:
EchoHandler → StringEncoder → socket
~~~

TCP là byte stream. Một lần `channelRead` có thể chứa nửa dòng hoặc nhiều dòng; vì vậy ví dụ dùng `LineBasedFrameDecoder` để tách frame trước khi chuyển bytes thành String. `StringEncoder` chỉ mã hóa String thành bytes; nó không tự thêm newline, do đó handler phải ghi rõ `\n` khi phản hồi.

`ChannelInitializer` là một loại handler đặc biệt tự hoàn tất khởi tạo và được loại khỏi pipeline sau khi cấu hình. Không tạo một instance `LineBasedFrameDecoder` dùng chung cho mọi Channel: decoder tích lũy bytes và có state theo connection. Mỗi child Channel cần decoder riêng.

`LineBasedFrameDecoder` nhận LF và CRLF; với cấu hình mặc định, delimiter bị bỏ khỏi frame. Echo handler ở bài này thêm LF vào response, nên response được chuẩn hóa về LF kể cả khi client gửi CRLF. Nếu protocol yêu cầu CRLF nghiêm ngặt, cấu hình delimiter/validation tương ứng thay vì dùng line decoder lenient.

## 7. TCP echo handler

Handler tối giản nhận một dòng, rồi gửi lại cùng nội dung với LF:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoHandler extends SimpleChannelInboundHandler<String> {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Client connected: " + ctx.channel().remoteAddress());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        ctx.writeAndFlush(line + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.println("Client disconnected: " + ctx.channel().remoteAddress());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Client pipeline error: " + cause);
        ctx.close();
    }
}
~~~

Handler này không giữ `ByteBuf`: `StringDecoder` đã chuyển frame thành String, nên `channelRead0` chỉ làm việc với object Java. `SimpleChannelInboundHandler` quản lý message inbound được nhận theo cơ chế auto-release của base class; nếu handler nhận `ByteBuf` và muốn giữ qua callback thì phải copy/retain theo ownership contract.

`System.out.println` ở ví dụ phù hợp cho demo. Với server tải cao, dùng logger bất đồng bộ hoặc metric phù hợp, tránh ghi log đồng bộ quá nhiều trong EventLoop.

## 8. Chương trình hoàn chỉnh: bind, serve, close và shutdown

Ví dụ dưới đây dùng **Java 17 và Netty 4.2 NIO**. Nó:

- Tạo boss và worker group.
- Cấu hình `ServerBootstrap`.
- Bind địa chỉ wildcard `0.0.0.0:8080`.
- Theo dõi listener và child Channels.
- Chờ listener đóng trên main thread.
- Đóng listener, đóng child Channels rồi shutdown worker/boss group.
- Dùng `AtomicBoolean` để shutdown có thể gọi lặp mà không thực hiện cleanup hai lần.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MinimalTcpServer implements AutoCloseable {
    private final EventLoopGroup bossGroup =
        new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
    private final EventLoopGroup workerGroup =
        new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

    // Theo dõi các socket client đã accept; listener được giữ riêng.
    private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
    private final AtomicBoolean stopping = new AtomicBoolean();
    private volatile Channel serverChannel;

    public synchronized void start(InetSocketAddress address)
            throws InterruptedException {
        if (stopping.get()) {
            throw new IllegalStateException("Server đã shutdown");
        }
        if (serverChannel != null) {
            throw new IllegalStateException("Server đã bind");
        }

        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    childChannels.add(ch);
                    ch.pipeline()
                        .addLast("frameDecoder",
                            new LineBasedFrameDecoder(8192))
                        .addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8))
                        .addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8))
                        .addLast("echo", new EchoHandler());
                }
            });

        // bind() trả ChannelFuture; sync() chờ trên thread gọi start().
        ChannelFuture bindFuture = bootstrap.bind(address).sync();
        serverChannel = bindFuture.channel();
    }

    public void awaitClose() throws InterruptedException {
        Channel listener = serverChannel;
        if (listener == null) {
            throw new IllegalStateException("Server chưa bind");
        }
        listener.closeFuture().sync();
    }

    @Override
    public synchronized void close() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // 1. Ngừng nhận kết nối mới.
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close().syncUninterruptibly();
        }

        // 2. Đóng các connection đã accept.
        childChannels.close().awaitUninterruptibly();

        // 3. Dừng các EventLoop sau khi Channel đã đóng.
        workerGroup.shutdownGracefully().syncUninterruptibly();
        bossGroup.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) {
        MinimalTcpServer server = new MinimalTcpServer();
        Thread shutdownHook = new Thread(server::close, "tcp-server-shutdown");
        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try {
            server.start(new InetSocketAddress("0.0.0.0", 8080));
            System.out.println("TCP echo server listening on 0.0.0.0:8080");
            server.awaitClose();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            server.close();
            try {
                Runtime.getRuntime().removeShutdownHook(shutdownHook);
            } catch (IllegalStateException shuttingDown) {
                // JVM đã bắt đầu shutdown và hook đang được chạy.
            }
        }
    }
}
~~~

`EchoHandler` là lớp ở phần trước và nằm cùng package với server. Code có thể đặt trong một project Maven/Gradle với các artifact Netty 4.2 tương thích; không trộn các API NIO của Netty 4.1 và 4.2.

### Vì sao dùng ChannelGroup?

Đóng listening Channel chỉ dừng accept kết nối mới. Các child Channel đã accept là các socket độc lập; chúng có thể vẫn đang đọc/ghi. `ChannelGroup` lưu các child Channel để shutdown có thể đóng chúng trước khi dừng worker group.

Nếu ứng dụng muốn **drain** request thay vì đóng ngay, cần thay bước `childChannels.close()` bằng chính sách riêng: ngừng nhận request mới, chờ pending request hoàn tất tới deadline, rồi đóng các child còn lại. Ví dụ hiện tại chọn shutdown đơn giản: đóng các kết nối hiện có.

## 9. Giải thích từng bước khởi động

### Bước 1 — tạo EventLoopGroup

`bossGroup` nhận accept event; `workerGroup` xử lý child I/O. Hai group có vòng đời dài bằng server, không phải vòng đời request.

### Bước 2 — cấu hình bootstrap

`group`, `channel`, `option`, `childOption`, `childHandler` xác định cách server tạo listener và child Channels. Có thể cấu hình thêm allocator, receive buffer, write watermarks và child `AUTO_READ` khi có yêu cầu cụ thể.

### Bước 3 — bind

`bootstrap.bind(address)` bắt đầu mở/bind server socket và trả `ChannelFuture`. Thao tác này bất đồng bộ; gọi `.sync()` sẽ chờ Future hoàn tất. Nếu bind thành công, lấy listening Channel qua `bindFuture.channel()`.

### Bước 4 — chờ close

`serverChannel.closeFuture()` hoàn tất khi listening Channel đóng. Main thread chờ Future này để process tiếp tục chạy trong khi EventLoop xử lý I/O. Chỉ chờ trên main/lifecycle thread, không chờ trong `channelRead`, `channelActive` hoặc callback EventLoop.

### Bước 5 — shutdown

Khi close được yêu cầu:

1. Đóng listening Channel để ngừng accept.
2. Đóng các child Channels đang được theo dõi.
3. Gọi `shutdownGracefully()` cho worker group.
4. Gọi `shutdownGracefully()` cho boss group.
5. Chờ shutdown Future trên thread lifecycle nếu cần bảo đảm process đã hoàn tất cleanup.

## 10. Bind là bất đồng bộ: hiểu ChannelFuture

`bind()` không trả về một `Channel` đã sẵn sàng ngay lập tức; nó trả `ChannelFuture`. Có ba cách thường gặp:

~~~java
// Cách A: chờ bind hoàn tất trên main/lifecycle thread.
ChannelFuture bind = bootstrap.bind(address).sync();
Channel serverChannel = bind.channel();

// Cách B: callback khi bind hoàn tất.
bootstrap.bind(address).addListener(future -> {
    if (future.isSuccess()) {
        Channel channel = ((ChannelFuture) future).channel();
        System.out.println("Bound: " + channel.localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
    }
});

// Cách C: giữ future để quản lý lifecycle ở một service khác.
ChannelFuture bindFuture = bootstrap.bind(address);
~~~

Chọn một cách phù hợp với lifecycle của ứng dụng. Cách A dễ hiểu cho chương trình server nhỏ. Cách B hữu ích trong service startup bất đồng bộ. Cách C chỉ có ý nghĩa khi một thành phần khác thật sự quản lý trạng thái bind và cleanup.

**Không gọi `.sync()` trong EventLoop.** Nếu listener được gọi trên EventLoop mà lại chờ một thao tác cần chính EventLoop đó hoàn tất, hệ thống có thể deadlock hoặc ném `BlockingOperationException`.

### Bind thất bại

Bind có thể thất bại vì:

- Port đã được process khác sử dụng.
- Không đủ quyền bind port đặc quyền trên hệ điều hành.
- Địa chỉ IP không tồn tại trên host.
- Socket hoặc tài nguyên hệ thống không cấp phát được.
- Cấu hình transport/Channel không tương thích.

Khi bind thất bại, `sync()` báo lỗi và `finally` vẫn phải shutdown các group đã tạo. Trong startup framework, hãy chỉ đánh dấu service **READY** sau khi bind Future success; không công bố health check thành công trước đó.

## 11. Bind địa chỉ và port

| Địa chỉ | Ý nghĩa |
| --- | --- |
| `127.0.0.1:8080` | Chỉ nhận kết nối IPv4 loopback trên host. |
| `0.0.0.0:8080` | Lắng nghe trên các interface IPv4 phù hợp. |
| `localhost:8080` | Phụ thuộc name resolution và cấu hình loopback của host. |
| `new InetSocketAddress(0)` | Yêu cầu OS chọn port trống; đọc port thực từ `serverChannel.localAddress()`. |
| Một địa chỉ interface cụ thể | Chỉ bind interface/địa chỉ đó nếu host đang sở hữu. |

Trong môi trường container/cloud, bind `0.0.0.0` thường cần để service có thể được truy cập qua network namespace hoặc port mapping. Trên laptop khi chỉ test local, bind `127.0.0.1` giảm phạm vi truy cập. Firewall, security group và port mapping vẫn là lớp cấu hình riêng.

Nếu bind port `0`, không in cứng port cấu hình mà lấy địa chỉ thực:

~~~java
InetSocketAddress actual =
    (InetSocketAddress) serverChannel.localAddress();
System.out.println("Listening port = " + actual.getPort());
~~~

## 12. Listening Channel và child Channel có lifecycle riêng

Đóng listener không đồng nghĩa đã đóng tất cả client connection:

~~~text
ServerChannel.close()
       |
       +--> ngừng accept connection mới
       |
       +--> child Channel A có thể vẫn mở
       +--> child Channel B có thể vẫn mở
       +--> child Channel C có thể vẫn mở

Child ChannelGroup.close()
       |
       +--> đóng các connection đã accept
       |
       +--> worker EventLoopGroup có thể shutdown sau đó
~~~

Nếu không theo dõi child Channels, ứng dụng khó biết còn bao nhiêu kết nối và khó thực hiện shutdown/drain có kiểm soát. `ChannelGroup` cũng có thể dùng để broadcast, thống kê hoặc đóng tất cả connection theo một chính sách chung.

Không đưa listening Channel vào group child nếu code xử lý lifecycle cần phân biệt hai loại. Listener đóng trước; child group đóng sau.

## 13. Graceful shutdown và shutdown hook

`shutdownGracefully()` yêu cầu EventLoopGroup dừng nhận công việc mới, xử lý các task theo policy shutdown và kết thúc thread. Nó trả một Future; gọi `syncUninterruptibly()` trên thread lifecycle sẽ chờ quá trình shutdown hoàn tất.

**Thứ tự quan trọng:**

| Thứ tự | Hành động | Mục tiêu |
| ---: | --- | --- |
| 1 | Đánh dấu server đang stopping | Ngăn start/close lặp hoặc nhận request mới theo policy. |
| 2 | Đóng listening Channel | Ngừng accept kết nối mới. |
| 3 | Drain hoặc đóng child Channels | Hoàn tất/đóng các connection hiện có. |
| 4 | Shutdown worker group | Dừng EventLoop xử lý child I/O. |
| 5 | Shutdown boss group | Dừng EventLoop accept. |
| 6 | Chờ các shutdown Future | Bảo đảm thread đã kết thúc trước khi process/service báo dừng. |

Ví dụ dùng shutdown hook:

~~~java
Thread hook = new Thread(server::close, "tcp-server-shutdown");
Runtime.getRuntime().addShutdownHook(hook);
~~~

Shutdown hook chạy trên thread riêng của JVM. Không thực hiện thao tác blocking trong EventLoop; shutdown hook/main thread là nơi thích hợp để chờ close/shutdown Future. Cleanup cần idempotent vì `close()` có thể được gọi từ shutdown hook và từ `finally`.

**Lưu ý vận hành:** shutdown hook không thay thế cơ chế orchestrator. Trong Kubernetes hoặc service manager, cần cấu hình thời gian grace period đủ cho drain/close; nếu process bị kill cưỡng bức trước deadline, cleanup bất đồng bộ có thể không hoàn tất.

## 14. Không chặn EventLoop

EventLoop phục vụ nhiều Channel. Một handler block 2 giây có thể làm tất cả Channel được gán cho EventLoop đó bị chậm đọc/ghi và callback.

Không làm:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ChannelFuture future = ctx.writeAndFlush(msg);
    future.sync(); // SAI: chờ blocking trong EventLoop.
}
~~~

Thay bằng listener:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg).addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
~~~

Nếu xử lý cần JDBC, filesystem blocking, gọi HTTP client blocking hoặc tính toán nặng, offload sang executor có giới hạn. Khi worker hoàn tất, gửi kết quả về EventLoop bằng `ctx.executor().execute(...)` và kiểm tra Channel còn active trước khi ghi.

**Không dùng cached thread pool không giới hạn** cho mọi request. Một peer có thể gửi nhiều request và làm số worker/memory tăng vô hạn; dùng bounded queue, admission control và backpressure.

## 15. Backpressure và các option thường dùng

TCP có flow control ở transport, nhưng application vẫn có thể tạo queue không giới hạn. Khi client đọc chậm, outbound pending bytes tăng và Channel có thể chuyển sang trạng thái unwritable.

Một số option hữu ích:

| Option / API | Ý nghĩa |
| --- | --- |
| `WRITE_BUFFER_WATER_MARK` | Ngưỡng low/high watermark cho pending outbound bytes. |
| `channel.isWritable()` | Cho biết Channel có đang writable theo watermark. |
| `channelWritabilityChanged()` | Callback khi trạng thái writable thay đổi. |
| `AUTO_READ` | Tắt/bật yêu cầu đọc tự động; cần quản lý bật lại đúng lúc. |
| `SO_RCVBUF` | Receive buffer socket theo OS. |
| `SO_SNDBUF` | Send buffer socket theo OS. |

Ví dụ phản ứng khi Channel unwritable:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

`pauseProducerFor` và `resumeProducerFor` là logic ứng dụng. Chúng phải hoạt động theo từng Channel, thread-safe và có giới hạn queue. Không dùng `isWritable()` làm bằng chứng rằng write tiếp theo chắc chắn thành công; trạng thái có thể thay đổi ngay sau khi kiểm tra.

## 16. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` kiểm thử pipeline và handler mà không cần mở TCP socket. Ví dụ kiểm tra echo handler:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class EchoHandlerTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new EchoHandler()
        );

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));
            channel.flushOutbound();

            Object outbound = channel.readOutbound();
            if (!(outbound instanceof io.netty.buffer.ByteBuf)) {
                throw new AssertionError("Outbound phải là ByteBuf");
            }
            io.netty.buffer.ByteBuf bytes =
                (io.netty.buffer.ByteBuf) outbound;
            try {
                String actual = bytes.toString(StandardCharsets.UTF_8);
                if (!"PING\n".equals(actual)) {
                    throw new AssertionError("Echo sai: " + actual);
                }
            } finally {
                bytes.release(); // Test đã lấy ownership từ outbound queue.
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Echo handler: PASS");
    }
}
~~~

Test này xác nhận pipeline tách line, decode String, handler tạo echo và encoder phát ByteBuf. Nó không xác nhận bind, accept, firewall hoặc socket options trên OS.

### Integration test cho bind và kết nối thật

Một smoke test end-to-end nên:

1. Khởi động server trên port `0`.
2. Lấy port thực từ `serverChannel.localAddress()`.
3. Tạo Netty client `Bootstrap` với `NioSocketChannel`.
4. Connect, gửi một dòng có LF và đọc response.
5. Đóng client, xác nhận child Channel inactive.
6. Đóng listener và server, xác nhận `closeFuture()`/shutdown Future hoàn tất.

Integration test nên có timeout rõ ràng để tránh treo build nếu bind hoặc connect không thành công.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `Address already in use` | Port đã có process khác bind. | Dùng port khác hoặc xác định process đang chiếm port. |
| Server báo started nhưng client không connect được | Bind sai interface, firewall, container port mapping hoặc server chưa READY. | Kiểm tra `localAddress`, interface, firewall và startup Future. |
| Client gửi một dòng nhưng handler nhận nhiều mảnh | TCP stream không giữ message boundary. | Cài frame decoder trước business handler. |
| Nhiều dòng trong một lần đọc nhưng chỉ xử lý một | Handler giả định một `channelRead` = một message. | Dùng decoder hỗ trợ phát nhiều frame từ một input. |
| `SO_BACKLOG` không có tác dụng như mong đợi | OS có giới hạn riêng; backlog chỉ là tham số socket. | Kiểm tra kernel và load test accept burst. |
| `TCP_NODELAY` đặt bằng `.option()` nhưng client socket không nhận | Đặt nhầm parent option. | Dùng `.childOption(ChannelOption.TCP_NODELAY, true)`. |
| Process không thoát sau khi server đóng | EventLoopGroup hoặc worker thread còn sống. | Đóng Channel và shutdown tất cả group/executor do service sở hữu. |
| Chỉ đóng listener nhưng client connection còn mở | Listening Channel và child Channel có lifecycle riêng. | Theo dõi child bằng `ChannelGroup`, drain hoặc close chúng. |
| Server treo khi xử lý request | Gọi `sync()/await()` hoặc blocking I/O trên EventLoop. | Dùng listener và offload blocking work. |
| Memory tăng theo số client | Giữ state/ByteBuf, queue không giới hạn hoặc không release. | Kiểm tra ownership, frame size, pending queue và leak detector. |
| Shutdown hook và `finally` cleanup hai lần | Cleanup không idempotent. | Dùng atomic state hoặc lifecycle manager chỉ đóng một lần. |
| Bind lỗi nhưng thread group vẫn chạy | Không shutdown group trong nhánh startup failure. | Tạo group trong lifecycle có `finally` và đóng khi bind thất bại. |
| Log kết nối làm giảm throughput | Log đồng bộ trong callback I/O. | Dùng logger/metrics không block và giảm log ở hot path. |
| Server accept được nhưng response chậm | Worker EventLoop bị block hoặc outbound backpressure. | Profile EventLoop, queue và write watermarks. |

## 18. Checklist trước khi chạy server

- Đã khóa phiên bản Netty và dùng API transport phù hợp.
- Boss và worker group được tạo một lần cho vòng đời server.
- `ServerBootstrap` dùng `NioServerSocketChannel`.
- Parent options và child options đặt đúng vị trí.
- `ChannelInitializer` tạo pipeline riêng cho từng child Channel.
- TCP framing được xác định; giới hạn frame phù hợp protocol.
- Charset được chỉ định tường minh.
- Business handler không block EventLoop.
- `ChannelFuture` bind được kiểm tra thành công trước khi báo READY.
- Listening Channel và child Channels được quản lý riêng.
- Shutdown đóng listener, drain/close child Channels và dừng cả hai group.
- Shutdown hook hoặc lifecycle manager gọi cleanup idempotent.
- Queue, frame size, write watermarks và timeout có giới hạn.
- Có unit test pipeline và integration test bind/connect.
- Có metric active connections, bind failure, exception, pending writes và shutdown duration.

## 19. Bài tập thực hành

1. **Khởi chạy echo server:** chạy `MinimalTcpServer`, kết nối bằng `nc 127.0.0.1 8080`, gửi `PING` và xác nhận nhận lại `PING`.
2. **Nhiều client:** mở 20 kết nối song song, gửi dòng độc lập và quan sát mỗi child Channel có pipeline riêng.
3. **Port ephemeral:** đổi bind port thành `0`, in port thực từ `localAddress()` và dùng client kết nối tới port đó.
4. **Parent/child option:** thay đổi `SO_BACKLOG`, `TCP_NODELAY`, `SO_KEEPALIVE`; giải thích option nào áp dụng lên listening socket và option nào áp dụng cho child.
5. **Bind failure:** khởi chạy hai server cùng port. Xác nhận server thứ hai không báo READY và vẫn shutdown group.
6. **Child lifecycle:** giữ một client đang kết nối, đóng listener và quan sát child còn mở; sau đó dùng `ChannelGroup` để đóng tất cả.
7. **Frame fragmentation:** gửi `HELLO\n` thành nhiều lần write; xác nhận business handler chỉ nhận một String hoàn chỉnh.
8. **Backpressure:** tạo client đọc chậm, quan sát `isWritable()` và viết producer có giới hạn queue.
9. **Không block EventLoop:** cố ý thêm `Thread.sleep` trong handler để quan sát latency; sau đó offload sang worker pool có giới hạn.
10. **Shutdown:** gửi SIGINT hoặc gọi `close()` từ lifecycle manager; đo thời gian listener, child Channel và EventLoopGroup dừng.
11. **TLS:** thêm `SslHandler` trước frame decoder, kiểm thử handshake và echo qua kết nối TLS.
12. **Integration test:** bind port `0`, tạo client Netty, gửi request/response, rồi đóng cả client và server.

## 20. Câu hỏi tự đánh giá

1. **`ServerBootstrap` tạo loại Channel nào để bind?** Listening Channel, ví dụ `NioServerSocketChannel`.
2. **Child Channel là gì?** Socket Channel đại diện một TCP connection đã accept, ví dụ `NioSocketChannel`.
3. **Boss group làm gì?** Theo dõi accept event của listening Channel.
4. **Worker group làm gì?** Xử lý I/O cho các child Channels.
5. **`option()` khác `childOption()` thế nào?** `option()` cấu hình parent/listener; `childOption()` cấu hình socket của từng client.
6. **`bind()` có trả Channel ngay không?** Nó trả `ChannelFuture`; lấy Channel sau khi bind Future hoàn tất.
7. **`closeFuture()` khác bind Future thế nào?** Bind Future báo kết quả bind; close Future hoàn tất khi Channel đóng.
8. **Đóng listener có đóng mọi child Channel không?** Không; cần quản lý child riêng hoặc chính sách lifecycle phù hợp.
9. **Có nên gọi `sync()` trong `channelRead()`?** Không; có thể block/deadlock EventLoop.
10. **Vì sao cần frame decoder?** TCP không giữ ranh giới message.
11. **`StringEncoder` có tự thêm newline không?** Không; ứng dụng phải ghi delimiter hoặc thêm encoder riêng.
12. **`shutdownGracefully()` thay thế `ByteBuf.release()` không?** Không; buffer do ứng dụng giữ vẫn phải release theo ownership.
13. **Vì sao shutdown cần idempotent?** Nhiều đường lifecycle có thể cùng yêu cầu đóng server.
14. **Khi nào báo service READY?** Sau khi bind Future success và listener đã sẵn sàng nhận kết nối.
15. **`EmbeddedChannel` có kiểm thử được bind socket thật không?** Không; cần integration test với NIO client/server.

**Tiêu chí hoàn thành:** Bạn có thể chạy một TCP server Netty từ bind tới shutdown, giải thích parent/child Channel và boss/worker group, xử lý một protocol có framing, quản lý child connections và shutdown an toàn mà không block EventLoop.

## 21. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ServerBootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/ServerBootstrap.html): cấu hình parent/child Channel, bind và bootstrap server.
- [Netty 4.2 — `Bootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/Bootstrap.html): cấu hình Netty client để integration test.
- [Netty 4.2 — `MultiThreadIoEventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/MultiThreadIoEventLoopGroup.html): EventLoopGroup cho I/O handler factory.
- [Netty 4.2 — `NioIoHandler`](https://netty.io/4.2/api/io/netty/channel/nio/NioIoHandler.html): NIO I/O handler factory.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html) và [`Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): bind, close và lifecycle.
- [Netty 4.2 — `ChannelGroup`](https://netty.io/4.2/api/io/netty/channel/group/ChannelGroup.html): quản lý nhiều child Channels.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): socket options, allocator và write watermarks.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html), [`StringDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringDecoder.html) và [`StringEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringEncoder.html): framing và text codec.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử handler/pipeline trong bộ nhớ.

> **Ghi nhớ:** Server lifecycle có bốn mốc không được nhầm: **bind thành công → accept và phục vụ child Channels → đóng listener/child Channels → shutdown EventLoopGroup**. Dùng `ChannelFuture` để theo dõi thao tác, `closeFuture()` để chờ Channel đóng, và chỉ chờ blocking trên thread lifecycle, không chờ trong EventLoop.
