# Transport Java NIO và tính khả chuyển

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server bất đồng bộ với Netty, tìm hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`. Ở chương **Transport**, câu hỏi đầu tiên là: Netty đưa dữ liệu từ chương trình đến socket bằng cơ chế nào, và tại sao cùng một ứng dụng có thể chạy trên nhiều hệ điều hành?

**Java NIO transport** là lựa chọn phổ biến để bắt đầu: nó tận dụng các API non-blocking của Java và cơ chế `Selector`, cho phép một số lượng thread tương đối nhỏ xử lý nhiều kết nối. Netty che giấu phần lớn thao tác quản lý selector, registration và buffer phía dưới qua các `Channel` và `EventLoop`. Tuy nhiên, **khả chuyển API không đồng nghĩa mọi hệ điều hành đều có đặc tính mạng, giới hạn và hiệu năng giống nhau**.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích transport trong Netty là gì, Java NIO cung cấp những nguyên liệu nào và khác biệt giữa **readiness-based I/O** với blocking I/O.
2. Chỉ ra vai trò của `Selector`, `SelectionKey`, `EventLoop` và `Channel` khi server có nhiều kết nối.
3. Chọn đúng `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel` và `NioEventLoopGroup` cho TCP/UDP.
4. Xây dựng server/client TCP Echo dùng Java NIO transport, codec có framing và API bất đồng bộ của Netty.
5. Biết ranh giới tính khả chuyển: JDK, dependency, socket options, IPv4/IPv6, môi trường container, TLS và transport native.
6. Xác định khi nào cần thử nghiệm thực tế trên từng OS và cách đo sự khác biệt có ý nghĩa.
7. Tránh blocking event loop, nhầm `OP_WRITE` với `Channel.isWritable()` và giữ `ByteBuf` không đúng vòng đời.

## 2. Transport trong Netty là gì?

**Transport** là lớp thực hiện hoạt động I/O thực tế cho một `Channel`: nhận kết nối, đọc/ghi dữ liệu, gửi/nhận datagram, đăng ký nguồn sự kiện và quản lý tài nguyên tương ứng.

Từ góc nhìn ứng dụng, mã xử lý nghiệp vụ thường làm việc với:

- `Bootstrap` hoặc `ServerBootstrap` để tạo và cấu hình kết nối.
- `Channel` để đại diện cho listener, kết nối TCP hoặc endpoint UDP.
- `ChannelPipeline` cùng decoder, encoder và handler để xử lý message.
- `ChannelFuture` / `ChannelPromise` để theo dõi thao tác bất đồng bộ.
- `EventLoop` để xử lý sự kiện I/O và task.

Transport quyết định **loại Channel** và **cách kết nối Channel với hệ điều hành**. Ví dụ, cùng một logic Echo có thể dùng nhóm channel NIO hoặc nhóm native transport tương ứng, miễn là ứng dụng không phụ thuộc vào tính năng đặc thù của một transport.

```mermaid
flowchart TB
    App["Ứng dụng: business handler, codec, TLS, backpressure"]
    Pip["ChannelPipeline"]
    Ch["Netty Channel + EventLoop"]
    T{"Transport"}
    NIO["Java NIO: Selector / SocketChannel / DatagramChannel"]
    Native["Native: epoll (Linux), kqueue (macOS/BSD)"]
    Other["Local / Embedded: trường hợp chuyên biệt"]
    OS["Hệ điều hành và network stack"]
    App --> Pip --> Ch --> T
    T --> NIO --> OS
    T --> Native --> OS
    T --> Other
```

**Không phải mọi transport đều là socket TCP/UDP:** `LocalChannel` truyền dữ liệu trong phạm vi JVM qua local transport của Netty; `EmbeddedChannel` mô phỏng pipeline khi test. Bài này tập trung vào **Java NIO cho mạng IP**.

## 3. Từ Java I/O blocking đến Java NIO

### 3.1. Cách đọc blocking dễ hiểu nhưng khó mở rộng theo thread

Một server Java truyền thống có thể dùng `ServerSocket.accept()` và một thread chuyên đọc `InputStream.read()` cho mỗi client:

```text
Thread accept -> Client A -> Thread A chờ read()
              -> Client B -> Thread B chờ read()
              -> Client C -> Thread C chờ read()
              ...
```

Khi client không gửi dữ liệu, `read()` có thể chờ. Với số lượng kết nối lớn, mô hình thread-per-connection tiêu thụ tài nguyên cho stack, scheduler và context switching. Mô hình này **không sai với mọi ứng dụng**; chỉ là khả năng mở rộng phụ thuộc số thread và đặc điểm tải.

### 3.2. Java NIO và Selector

Java NIO cung cấp các thành phần thường gặp:

| Thành phần Java NIO | Vai trò |
|---|---|
| `java.nio.channels.SocketChannel` | Kênh TCP của một kết nối |
| `ServerSocketChannel` | Kênh TCP lắng nghe các kết nối mới |
| `DatagramChannel` | Kênh gửi/nhận UDP datagram |
| `Selector` | Chờ và thu thập thông báo kênh nào đã **sẵn sàng** cho loại I/O đã đăng ký |
| `SelectionKey` | Quan hệ đăng ký một `SelectableChannel` với `Selector`, chứa interest/ready operations |
| `ByteBuffer` | Vùng byte do API Java NIO dùng cho I/O |

Một `SocketChannel` Java NIO ở chế độ non-blocking được cấu hình bằng `configureBlocking(false)`. Sau đó, nó có thể được đăng ký với `Selector` để theo dõi readiness.

Các bit sự kiện tiêu biểu:

- `SelectionKey.OP_ACCEPT`: listener có kết nối có thể chấp nhận.
- `SelectionKey.OP_CONNECT`: kết nối non-blocking có thể hoàn thành bước connect (cần xử lý `finishConnect()` trong Java NIO thuần).
- `SelectionKey.OP_READ`: có khả năng đọc được hoặc có trạng thái đọc cần xử lý.
- `SelectionKey.OP_WRITE`: có khả năng ghi dữ liệu vào transport theo trạng thái sẵn sàng hiện tại.

Một event loop khái niệm:

```text
while running:
    selector.select()
    for each ready selection key:
        if acceptable: accept new connections
        if connectable: finish connect
        if readable: read bytes
        if writable: continue pending writes
    run due tasks and scheduled tasks
```

Đây là **giả mã định hướng**, không phản ánh toàn bộ trình tự nội bộ của Netty. Netty xử lý thêm registration, cancellation, wakeup, task queues, flush, lỗi selector và nhiều tình huống cạnh tranh.

### 3.3. Readiness khác với hoàn tất bất đồng bộ

**Readiness-based** nghĩa là hệ điều hành thông báo một thao tác **có thể tiến hành mà không phải chờ thông thường**, chứ không hứa rằng toàn bộ payload đã có sẵn hay sẽ gửi hết trong một lần.

- `OP_READ` không có nghĩa nhận được trọn vẹn một request. TCP là **byte stream**; có thể chỉ đọc một phần message, và trạng thái EOF/lỗi cũng cần xử lý.
- `OP_WRITE` không có nghĩa gửi hết một `ByteBuf` hoặc peer đã xử lý dữ liệu. Non-blocking write có thể ghi **một phần** hoặc tạm thời không ghi được byte nào.
- Khi một socket thường xuyên writable, việc đăng ký `OP_WRITE` không kiểm soát có thể làm selector đánh thức liên tục; transport phải quản lý interest operations phù hợp.
- Java NIO `Selector` không phải API `AsynchronousSocketChannel` của NIO.2. Netty API vẫn bất đồng bộ đối với **người gọi**, nhưng NIO transport bên dưới chủ yếu dựa trên **readiness**.

## 4. Netty gói Java NIO vào Channel và EventLoop như thế nào?

Java NIO thuần khiến ứng dụng phải trực tiếp quản lý `Selector` và `SelectionKey`. Netty tách phần đó ra khỏi handler nghiệp vụ:

```mermaid
flowchart LR
    Client["TCP client"] --> Socket["OS TCP socket"]
    Socket --> Nio["Java NIO: Selector, SocketChannel"]
    Nio --> Loop["NioEventLoop"]
    Loop --> Ch["NioSocketChannel"]
    Ch --> In["Inbound: decoder / handler"]
    In --> Out["Outbound: encoder / flush"]
    Out --> Ch
```

Các lớp điển hình trong Netty 4.1.x:

| Vai trò | Netty NIO class | Ý nghĩa |
|---|---|---|
| Nhóm event loop | `NioEventLoopGroup` | Quản lý các NIO event loop, registration và task |
| TCP listening channel | `NioServerSocketChannel` | Bao quanh đầu mối chấp nhận kết nối TCP |
| TCP established channel | `NioSocketChannel` | Bao quanh một đầu mối kết nối TCP của client hoặc server child |
| UDP endpoint | `NioDatagramChannel` | Gửi và nhận UDP datagram |
| Server bootstrap | `ServerBootstrap` | Tạo listening channel, khai báo parent/child group và child pipeline |
| Client/UDP bootstrap | `Bootstrap` | Tạo client TCP hoặc UDP endpoint |

**Quan hệ cần nhớ:** Một channel đã được đăng ký có **EventLoop** tương ứng; một event loop có thể phục vụ **nhiều channel**. Mỗi channel có pipeline riêng. Kích thước nhóm event loop và phân bố channel ảnh hưởng hiệu năng, nhưng **một client không có nghĩa một thread**.

### Boss và worker trong TCP server

```text
ServerBootstrap
    boss NioEventLoopGroup  ---> NioServerSocketChannel
                                  | accept
                                  v
    worker NioEventLoopGroup ---> NioSocketChannel #1 --> pipeline #1
                              ---> NioSocketChannel #2 --> pipeline #2
                              ---> NioSocketChannel #3 --> pipeline #3
```

- **Boss group** nhận/đăng ký sự kiện kết nối mới trên listener.
- **Worker group** xử lý các kết nối đã accept: đọc, ghi, callback và các task được gắn với child channel.
- Với `ServerBootstrap`, `handler(...)` thuộc pipeline của **listener**; `childHandler(...)` tạo pipeline cho **mỗi child**. Đặt decoder nghiệp vụ vào `childHandler`.
- Một thread event loop có thể phục vụ nhiều kết nối nên callback phải ngắn, không chặn I/O.

Số event loop hợp lý phụ thuộc CPU, workload, handler và đo thực tế; không thể suy ra “nhiều thread hơn luôn nhanh hơn”.

## 5. Lựa chọn Channel NIO đúng cho TCP và UDP

| Yêu cầu | Bootstrap | Channel | Ý nghĩa |
|---|---|---|---|
| Server TCP lắng nghe | `ServerBootstrap` | `NioServerSocketChannel` | Chấp nhận các kết nối mới |
| Một kết nối TCP phía server | Tạo khi listener accept | `NioSocketChannel` | Child phục vụ một peer |
| TCP client chủ động kết nối | `Bootstrap` | `NioSocketChannel` | Connect đến remote IP/port |
| UDP receiver/sender | `Bootstrap` | `NioDatagramChannel` | Bind/send/receive datagram; nhiều sender trên một channel |

**TCP:** các bản ghi là byte stream, không có ranh giới message theo các lần gọi `write` hoặc `read`. Cần framing/codec (ví dụ length-field hoặc dòng kết thúc bằng newline).

**UDP:** mỗi `DatagramPacket` mang thông tin sender/recipient và nội dung datagram; không có bảo đảm về delivery, thứ tự hay retransmission từ giao thức UDP thuần. `NioDatagramChannel` có thể bind mà `remoteAddress()` vẫn là `null`; để biết người gửi gói hãy đọc `packet.sender()`.

**Không được ghép nhầm group và channel:** `NioEventLoopGroup` phải kết hợp với loại channel NIO. Khi dùng native epoll/kqueue, nhóm event loop và lớp channel cũng phải chuyển thành cặp tương ứng, đồng thời bảo đảm dependency native hợp lệ.

## 6. Ví dụ hoàn chỉnh: TCP Echo server dùng Java NIO transport

Bài thực hành sử dụng **Netty 4.1.x**; project cần dependency Netty phù hợp, ví dụ `io.netty:netty-all` (hoặc các module Netty cần thiết theo cách quản lý dependency của dự án). Đoạn mã Java dưới đây minh họa chạy trên JDK hỗ trợ phiên bản Netty đã chọn.

**Giao thức thử nghiệm:** mỗi message là một dòng UTF-8 kết thúc bằng `\n`. Server giải mã thành `String` rồi gửi lại chuỗi `echo: <message>\n`. Dùng `LineBasedFrameDecoder` để tránh nhầm ranh giới TCP.

Tạo `NioEchoServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

public final class NioEchoServer {
    private NioEchoServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            // Inbound: ByteBuf -> một dòng ByteBuf -> String.
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            // Outbound: String -> ByteBuf.
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            // Loopback IPv4: chỉ kết nối từ cùng network namespace.
            Channel listener = bootstrap.bind("127.0.0.1", 8080)
                .sync() // Chờ ở main, không chờ trong EventLoop handler.
                .channel();

            System.out.println("Echo server: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("Client connected: " +
                ctx.channel().remoteAddress());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            // Ghi qua outbound StringEncoder đứng trước handler.
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener((ChannelFutureListener) result -> {
                    if (!result.isSuccess()) {
                        System.err.println(
                            "Write failed: " + result.cause()
                        );
                        result.channel().close();
                    }
                });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }
}
```

**Phân tích từng phần:**

1. `NioServerSocketChannel` tạo listening endpoint TCP. Port `8080` chỉ để demo; nếu đã bị dùng, `bind` sẽ lỗi. Có thể thay bằng port `0` và lấy `listener.localAddress()` để biết cổng thực được cấp.
2. `NioEventLoopGroup(1)` dành cho listener; worker group phục vụ các child đã accept. Các child có pipeline riêng.
3. `LineBasedFrameDecoder(1024)` cắt dòng và giới hạn độ dài frame; `StringDecoder` giải mã nội dung thành chuỗi UTF-8.
4. `StringEncoder` biến outbound `String` thành byte. Khi `ctx.writeAndFlush(...)` được gọi **từ `EchoHandler`**, outbound đi ngược về phía đầu pipeline nên sẽ gặp encoder đứng trước nó.
5. `TCP_NODELAY` điều chỉnh thuật toán Nagle cho child TCP socket trong trường hợp hỗ trợ; không tạo guarantee về độ trễ tuyệt đối.
6. `WRITE_BUFFER_WATER_MARK` tạo tín hiệu cho chiến lược backpressure sau này; **riêng tùy chọn này không tự chặn mọi write**. Ví dụ echo ngắn chưa triển khai cơ chế điều tiết một nguồn tạo dữ liệu liên tục.
7. `.sync()` được dùng **trong luồng khởi động `main`**, không đặt trong `channelRead0` hay callback event loop.

Ví dụ đơn giản này chưa làm xác thực, giới hạn số kết nối, timeout ứng dụng, TLS và chính sách overload đầy đủ; các mục đó cần khi triển khai ra mạng thật.

## 7. Ví dụ TCP client NIO cùng giao thức

Tạo `NioEchoClient.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

public final class NioEchoClient {
    private NioEchoClient() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new ReplyHandler());
                    }
                });

            Channel channel = bootstrap.connect("127.0.0.1", 8080)
                .sync()
                .channel();

            channel.writeAndFlush("xin chao Netty\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Server response: " + response);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

Chạy server trước, sau đó chạy client trong tiến trình khác với cùng dependency Netty. Kết quả minh họa:

```text
Echo server: /127.0.0.1:8080
Client connected: /127.0.0.1:<ephemeral-port>
```

```text
Server response: echo: xin chao Netty
```

**Kiểm tra tư duy về transport:** phần lớn logic giao thức nằm ở `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và `EchoHandler`/`ReplyHandler`. Hai chỗ gắn trực tiếp Java NIO transport là **loại channel** và **event loop group**. Đây chính là lợi ích của việc Netty tách transport và pipeline.

Lưu ý chương trình sẽ tiếp tục đợi nếu server không bao giờ gửi phản hồi dù kết nối chưa đóng; `CONNECT_TIMEOUT_MILLIS` chỉ giới hạn **thời gian thiết lập kết nối**, không phải thời gian chờ response. Ứng dụng thật cần response timeout/idle detection riêng và cách đóng kết nối khi hết hạn.

## 8. UDP qua Java NIO: một channel, nhiều datagram

Java NIO transport của Netty không chỉ dành cho TCP. Với UDP:

```java
// Minh họa trong hàm khởi động có xử lý InterruptedException.
EventLoopGroup group = new NioEventLoopGroup(1);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioDatagramChannel.class)
        .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
            @Override
            protected void channelRead0(ChannelHandlerContext ctx,
                                        DatagramPacket packet) {
                System.out.println("From " + packet.sender() +
                    " to " + packet.recipient());

                ByteBuf reply = ctx.alloc().buffer(2);
                reply.writeByte('O');
                reply.writeByte('K');

                ctx.writeAndFlush(
                    new DatagramPacket(reply, packet.sender())
                );
                // Inbound packet được handler tự release theo mặc định.
            }
        });

    Channel socket = bootstrap.bind("127.0.0.1", 0)
        .sync()
        .channel();

    // Cần logic xác định khi nào dừng endpoint.
    socket.closeFuture().sync();
} finally {
    group.shutdownGracefully().sync();
}
```

Đoạn này là **minh họa cần đặt trong class Java cùng các imports**: `Bootstrap`, `NioDatagramChannel`, `NioEventLoopGroup`, `SimpleChannelInboundHandler`, `DatagramPacket`, `ByteBuf`, `Channel`, `ChannelHandlerContext`, `EventLoopGroup`. Nếu triển khai thực, phải thêm handler lỗi và thời điểm đóng channel; đoạn `closeFuture().sync()` sẽ đợi đến khi channel được đóng từ bên ngoài.

Các đặc điểm cần phân biệt:

- `NioDatagramChannel` đại diện cho **một UDP endpoint local**, nhận datagram từ nhiều sender; không tạo một accepted child channel cho mỗi peer.
- `packet.sender()` cho biết bên gửi **datagram cụ thể**, còn `channel.remoteAddress()` có thể là `null` khi UDP chưa đặt peer mặc định.
- UDP **giữ ranh giới datagram** nhưng không bảo đảm message sẽ đến, đúng thứ tự hoặc duy nhất.
- Datagrams lớn có thể bị phân mảnh/lỗi đường truyền; cần giới hạn kích thước payload phù hợp mục tiêu và đo MTU thực tế.
- `isWritable()` và khả năng gửi trong Netty không tạo ra flow control xuyên mạng theo kiểu TCP. UDP cần rate limiting, pacing hoặc reliability/congestion control ở tầng ứng dụng nếu cần.

## 9. Tính khả chuyển của NIO transport là gì?

Khả chuyển (**portability**) nghĩa là mã Java và API Netty **có thể được sử dụng trên nhiều môi trường hỗ trợ JVM/Netty** mà không cần viết riêng logic epoll/kqueue hoặc system call cho từng OS.

Ví dụ hai lớp sau là **API Netty dùng chung**:

```java
// Logic nghiệp vụ dùng API chung.
Channel channel = ctx.channel();
boolean readyForMoreWrites = channel.isWritable();
channel.writeAndFlush(outboundMessage);
```

```java
// Lựa chọn transport NIO cho TCP khi bootstrap.
EventLoopGroup workers = new NioEventLoopGroup();
Class<? extends Channel> tcpClientType = NioSocketChannel.class;
```

Chương trình NIO có thể được triển khai trên Linux, Windows hoặc macOS **khi** JDK, phiên bản Netty, dependency và cấu hình môi trường tương thích. Chính Java NIO trừu tượng hóa các cơ chế poll/selector ở tầng hệ điều hành. Nhưng ứng dụng vẫn chịu ảnh hưởng của network stack và cách JVM thực thi selector trên từng nền tảng.

Khả chuyển có ít nhất **ba tầng**:

1. **Khả chuyển mã nguồn:** API Netty NIO của ứng dụng giống nhau khi compile đúng dependency.
2. **Khả chuyển runtime:** binary Java có thể chạy ở JVM được hỗ trợ, với điều kiện dependency, kiến trúc và môi trường mạng tương thích.
3. **Khả chuyển hành vi:** ứng dụng giữ **ngữ nghĩa đúng** trước khác biệt IPv6, buffer, resource limits, DNS, timing, quy tắc socket và timeout; tầng này luôn cần kiểm thử.

Điều thứ ba khó nhất: **chạy được** không đồng nghĩa **chạy với cùng độ trễ hoặc cùng lịch sự kiện**.

## 10. Những khác biệt giữa hệ điều hành vẫn cần kiểm tra

| Vấn đề | Điều có thể khác giữa môi trường | Cách thiết kế/kiểm tra |
|---|---|---|
| IPv4/IPv6 | `localhost` có thể phân giải `127.0.0.1` hoặc `::1`; dual-stack và wildcard bind khác cấu hình | Test riêng hai IP family; dùng địa chỉ cụ thể khi cần |
| Socket buffers | Mặc định và mức giới hạn `SO_SNDBUF`, `SO_RCVBUF` có thể khác | Đo throughput/latency; đặt mức hợp lý và kiểm tra hiệu lực |
| Cổng và quyền bind | Port bị chiếm, chính sách firewall, quyền hệ điều hành | Xử lý `BindException`; dùng port `0` cho demo/test |
| TCP options | Hành vi và phạm vi hỗ trợ của `TCP_NODELAY`, `SO_KEEPALIVE` và các option đặc thù | Ưu tiên option chung; test thực tế, không xem đây là lời hứa về hiệu năng |
| Selector/wakeup | Cách JDK hiện thực selector và thứ tự sự kiện có thể khác | Không phụ thuộc thứ tự callback giữa các channel/thread |
| Giới hạn tài nguyên | Số file descriptor/socket, bộ nhớ, thread, backlog, quotas | Kiểm thử tải theo hệ điều hành và giới hạn triển khai |
| DNS và routing | Hostname, interface, search path, VPN, container namespace | Log local/remote endpoint; kiểm tra đường đi mạng |
| Độ trễ/loss và TCP tuning | RTT, congestion control, retransmission và send buffering | Benchmark với tải đặc trưng thay vì suy từ một máy |
| TLS/SSL | Provider và cấu hình cipher/protocol/certificate | Kiểm tra handshake, policy và trust trên từng môi trường |
| Native dependency | Binary JNI/native transport cần đúng OS và kiến trúc | Có đường NIO fallback hoặc đóng gói dependency chính xác |

Ví dụ nếu server bind vào `127.0.0.1`, client ở máy khác không truy cập được dù NIO hoạt động đúng. Nếu bind `0.0.0.0`, server lắng nghe các địa chỉ IPv4 thích hợp trong **network namespace hiện tại**; còn firewall và ánh xạ port của container vẫn cần cấu hình riêng. Địa chỉ `0.0.0.0` dùng để **bind**, không phải remote destination mà client nên kết nối.

**Địa chỉ và thời gian không cố định:** `Channel.localAddress()`/`remoteAddress()` phụ thuộc thực tế network và thời điểm bind/connect; `ChannelFuture` hoàn thành ở thời điểm khác nhau giữa các máy. Đừng viết kiểm thử dựa vào một port tạm cố định hay thứ tự callback của hai event loop khác nhau.

## 11. NIO transport và native transport: nên chọn cách nào?

Netty có transport native dùng cơ chế riêng của hệ điều hành. Chúng có thể cung cấp các tính năng đặc thù hoặc khác biệt hiệu năng khi phần mềm và môi trường phù hợp.

| Lựa chọn | Nền tảng / yêu cầu | Điểm mạnh | Đánh đổi |
|---|---|---|---|
| Java NIO: `NioEventLoopGroup` + `Nio*Channel` | JVM có Java NIO và phiên bản Netty tương thích | Dễ triển khai đa nền tảng; ít phụ thuộc native | Không phải lúc nào tận dụng được tính năng OS đặc thù |
| Linux epoll: `EpollEventLoopGroup` + `Epoll*Channel` | Linux và module native Netty phù hợp | Có thể khai thác tính năng Linux và đường I/O native | Phụ thuộc thư viện native, OS và kiến trúc |
| kqueue: `KQueueEventLoopGroup` + `KQueue*Channel` | Nền tảng BSD/macOS được Netty hỗ trợ cùng module native | Truy cập cơ chế event notification native | Phụ thuộc binary native và môi trường cụ thể |
| Local/Embedded transports | Ngữ cảnh nội bộ JVM hoặc test | Phù hợp kiểm thử, IPC nội bộ Netty | Không thay thế được TCP/UDP mạng thật |

Các cặp tên tiêu biểu trên Linux:

```text
NIO:    NioEventLoopGroup  + NioServerSocketChannel + NioSocketChannel
epoll:  EpollEventLoopGroup + EpollServerSocketChannel + EpollSocketChannel
```

Trên macOS/BSD được hỗ trợ:

```text
kqueue: KQueueEventLoopGroup + KQueueServerSocketChannel + KQueueSocketChannel
```

**Không chọn transport dựa vào cảm tính “native chắc chắn nhanh hơn”.** Kết quả phụ thuộc workload, bản Netty/JDK, OS, số kết nối, tần suất message, TLS, GC, codec và cách đo. Với nhiều hệ thống thông thường, NIO đã đáp ứng đầy đủ nhu cầu.

Khi thiết kế cơ chế lựa chọn runtime, ứng dụng có thể kiểm tra availability của native transport (ví dụ `Epoll.isAvailable()` và `KQueue.isAvailable()` khi đã đóng gói dependency cần thiết), rồi chọn **cùng cặp group/channel tương thích**. Nếu native không khả dụng, NIO thường là đường mặc định dễ duy trì. Những kiểm tra này cần triển khai riêng trong module cấu hình transport; không nên rải `if (OS == Linux)` vào từng handler nghiệp vụ.

Các đặc điểm như `SO_REUSEPORT`, các option native chuyên biệt hoặc một số kỹ thuật truyền file/zero-copy **không phải hợp đồng chung cho mọi transport và hệ điều hành**. Tránh biến chúng thành yêu cầu ngầm của lớp nghiệp vụ nếu mục tiêu là portability.

## 12. Vấn đề hiệu năng: NIO giúp gì và không giúp gì?

**NIO giải quyết khả năng quản lý nhiều nguồn I/O bằng ít thread hơn**, nhưng không loại bỏ giới hạn phần cứng và mạng:

- **Số kết nối:** một `NioEventLoop` quản lý nhiều channel, không tạo thread tương ứng với mỗi client.
- **CPU:** giải mã, nén, mã hóa, TLS handshake hoặc xử lý business logic vẫn cần CPU; callback dài làm mọi channel cùng event loop chậm theo.
- **Bộ nhớ:** mỗi connection vẫn có metadata, buffer, queues; dùng ít thread không có nghĩa memory không tăng theo lượng kết nối.
- **Băng thông:** socket vẫn chịu giới hạn NIC, đường truyền, TCP flow/congestion control và receiver.
- **Độ trễ:** event-loop scheduling, queue, GC, syscall và network đều ảnh hưởng; không có bảo đảm tuyệt đối “NIO không chặn nên luôn nhanh”.

Thực hiện một benchmark có ý nghĩa cần cố định:

1. Phiên bản JDK/Netty, transport, cấu hình TLS, codec, message size.
2. Số kết nối, tần suất message, tỷ lệ đọc/ghi, số client chậm và kích thước queue.
3. Phần cứng/OS/giới hạn container, CPU affinity nếu có, warmup và cách lấy mẫu.
4. Các chỉ số latency **p50/p95/p99**, throughput, CPU, GC, direct memory, lỗi và tail latency khi tăng tải.

**Đừng so sánh transport khi vô tình đổi cả handler, codec hoặc cấu hình buffer.** Những thay đổi đó có thể che lấp nguyên nhân thực sự.

## 13. Bất đồng bộ không đồng nghĩa có thể chặn EventLoop

Sự kiện inbound/outbound trong Netty thường chạy trên `EventLoop` của channel. Một event loop phục vụ nhiều kết nối, do đó tránh:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Thread.sleep(2000);      // Sai ý tưởng: chặn toàn bộ EventLoop.
    // syncDbQuery();        // Cũng gây blocking nếu chạy trực tiếp ở đây.
    ctx.fireChannelRead(msg);
}
```

Đây là **anti-pattern minh họa**; `Thread.sleep` còn cần xử lý `InterruptedException` nên snippet này không phải một handler Java hoàn chỉnh để copy chạy.

Thay vào đó, hẹn giờ việc không cần blocking:

```java
ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        // Thực hiện tác vụ nhỏ, không blocking.
        ctx.writeAndFlush("heartbeat\n");
    }
}, 2, TimeUnit.SECONDS);
```

Đoạn trên chỉ an toàn về **kiểu scheduling** khi pipeline thực sự có encoder hỗ trợ `String`. Cần import `TimeUnit` và đặt trong một handler có `ctx` phù hợp.

Nếu công việc là blocking (truy cập legacy API, đọc I/O blocking), hãy chuyển sang executor phù hợp **có giới hạn thread và queue**; khi hoàn tất, phối hợp kết quả trở về event loop nếu cần bảo đảm thứ tự state của channel. Không tạo hàng triệu task chỉ để “chạy bất đồng bộ”; hàng đợi task cũng có thể trở thành nút nghẽn.

### DNS cũng là một phần của đường đi kết nối

Khi kết nối bằng hostname, phải xác định quá trình resolution diễn ra ở đâu. Nếu sử dụng thao tác phân giải đồng bộ trên event loop, chính DNS lookup có thể làm chậm nó. Netty cung cấp các resolver bất đồng bộ trong những cấu hình thích hợp, nhưng ứng dụng vẫn cần cấu hình đúng và xử lý timeout/lỗi phân giải. Đừng suy rằng mọi lời gọi API nhận hostname đều hoàn toàn không blocking trong tất cả cấu hình.

## 14. Backpressure: transport NIO không tự giới hạn producer

Trong TCP, client có thể đọc chậm và network có thể tắc nghẽn. Hệ điều hành sẽ điều tiết theo TCP flow/congestion control, nhưng ứng dụng server vẫn có thể gọi `writeAndFlush` nhanh hơn tốc độ transport tiêu thụ.

Netty cung cấp:

- `channel.isWritable()`: trạng thái writability do Netty quản lý.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: ngưỡng low/high cho pending outbound data.
- `channelWritabilityChanged(...)`: callback khi trạng thái writability thay đổi.
- `ChannelFuture` của write: theo dõi kết quả của từng write cụ thể.

Ví dụ cấu hình **trên accepted TCP channel**:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Ý nghĩa: khi pending outbound vượt ngưỡng cao, channel có thể trở thành **không writable**; khi giảm xuống dưới ngưỡng thấp, writable có thể phục hồi. Đó là tín hiệu để producer **tạm ngừng hoặc giảm tốc**, không phải giới hạn RAM cứng. Việc vẫn gọi `write` liên tục có thể tiếp tục làm buffer tăng.

```text
Producer -> Netty outbound buffer -> OS socket send buffer -> mạng -> client
  |                  |
  |                  +-- pending tăng -> isWritable() = false
  |
  +-- phải dừng/giảm tạo dữ liệu, không đẩy vô hạn sang queue khác
```

Phân biệt:

- `OP_WRITE` của Java NIO biểu thị trạng thái **transport có thể ghi** tại một thời điểm.
- `Channel.isWritable()` của Netty là tín hiệu quản lý **khả năng nhận thêm outbound writes** dựa trên watermark và những yếu tố writability khác. **Không được đồng nhất** hai giá trị.
- `writeFuture.isSuccess()` không có nghĩa client đã xử lý message. Nếu nghiệp vụ cần xác nhận, thiết kế ACK ở tầng ứng dụng.

Đối với UDP, không có TCP receive window để tự điều tiết sender. Cần pacing, rate limiting và giới hạn queue; nếu yêu cầu delivery, phải thiết kế cơ chế reliability thích hợp hoặc cân nhắc transport khác.

## 15. Java NIO transport, ByteBuf và codec

Java NIO API dùng `ByteBuffer`; Netty dùng **`ByteBuf`** ở tầng ứng dụng. Netty thực hiện tương tác giữa chúng theo implementation của transport và allocator. Các handler thông thường **không cần** thao tác trực tiếp với `Selector` hay `ByteBuffer`.

Các điểm dễ sai:

| Tình huống | Điều cần làm |
|---|---|
| `ChannelInboundHandlerAdapter.channelRead` nhận `ByteBuf` | Chuyển tiếp message hoặc giải phóng bằng `ReferenceCountUtil.release(...)` khi tiêu thụ xong |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định giải phóng inbound `ByteBuf` sau `channelRead0` |
| Đã chuyển `ByteBuf` cho `channel.writeAndFlush` | Không tự `release` ngay; quyền sở hữu thường được chuyển cho pipeline |
| Cần giữ `ByteBuf` sau callback hoặc dùng đồng thời | Cân nhắc copy hoặc `retain()` trước khi chuyển, `release()` cân bằng khi xong |
| Dữ liệu TCP bị chia/gộp ở các lần đọc | Dùng decoder framing như `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` |
| Gắn `SslHandler` vào pipeline | Cân nhắc buffer/overhead và cấu hình TLS độc lập với transport |

**Vòng đời ByteBuf phụ thuộc handler và message thực tế.** Không suy rằng chỉ vì transport là NIO thì buffer không cần release. Reference counting thuộc tầng quản lý bộ nhớ Netty, có thể dẫn đến leak direct memory hoặc `IllegalReferenceCountException` nếu xử lý sai.

### Sử dụng TLS có phá tính khả chuyển không?

Không nhất thiết. `SslHandler` là một phần pipeline và có thể dùng với NIO, còn `SSLEngine`/TLS provider cụ thể quyết định phần triển khai mật mã. Tuy nhiên, phiên bản TLS, cipher suites, certificate trust, SNI và bộ nhớ của TLS handler cần được kiểm tra trên những môi trường triển khai thực tế. Native TLS provider có thể phát sinh dependency riêng.

## 16. Khả chuyển trong kiểm thử: EmbeddedChannel và TCP thật

`EmbeddedChannel` có ích để test handler/codec độc lập với socket hoặc network thực tế:

```java
EmbeddedChannel test = new EmbeddedChannel(
    new LineBasedFrameDecoder(64),
    new StringDecoder(CharsetUtil.UTF_8)
);

try {
    test.writeInbound(Unpooled.copiedBuffer("A\n", CharsetUtil.UTF_8));

    String frame = test.readInbound();
    if (!"A".equals(frame)) {
        throw new AssertionError("Expected A, actual " + frame);
    }
} finally {
    test.finishAndReleaseAll();
}
```

Các import cần thiết: `EmbeddedChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `Unpooled` và `CharsetUtil`.

**Giới hạn:** `EmbeddedChannel` kiểm tra logic pipeline và message flow, nhưng không thực hiện TCP connect/accept, socket buffering, selector readiness hoặc hành vi thực của hệ điều hành. Vì vậy một chiến lược kiểm thử tốt dùng **hai tầng**:

1. **Unit test bằng EmbeddedChannel:** framing, lỗi frame quá dài, exception propagation, decoder/encoder, ByteBuf lifetime.
2. **Integration test với NIO channel thật:** loopback IPv4/IPv6, đóng kết nối đột ngột, bind port, timeout, client đọc chậm, TLS và các lỗi socket thực tế.

Nếu tổ chức triển khai cả Linux/Windows/macOS, chạy integration tests quan trọng trên **đúng môi trường được hỗ trợ**; một test chạy trên Linux không thể chứng minh cấu hình IPv6 hoặc native library trên Windows cũng đúng.

## 17. Các lỗi thường gặp khi chọn hoặc dùng NIO transport

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách tiếp cận |
|---|---|---|
| `BindException: Address already in use` | Port/IP đã được bind; cấu hình bind trùng | Dùng port khác hoặc port `0` cho test; kiểm tra listener |
| Client `Connection refused` | Không có TCP listener tại địa chỉ đích hoặc bị từ chối | Kiểm tra IP/port, trạng thái server, container/firewall |
| Server chạy nhưng client bên ngoài không kết nối được | Bind loopback, network namespace, routing, firewall | Xem `listener.localAddress()`, IP thật và port mapping |
| `localhost` lúc hoạt động, lúc lỗi | Khác biệt resolve IPv4/IPv6 | Dùng `127.0.0.1`/`::1` rõ ràng khi test |
| Netty báo loại Channel/EventLoop không tương thích | Ghép NIO group với native channel hoặc ngược lại | Dùng cặp group/channel đúng transport |
| NIO server nhiều connection nhưng rất chậm | Handler blocking, CPU quá tải hoặc queue tích tụ | Đo event loop delay, tách task blocking, kiểm soát backpressure |
| `isWritable() == false` kéo dài | Client chậm, mạng nghẽn, pending writes lớn | Giảm tốc producer; theo dõi pending/queue/timeouts |
| Echo TCP gửi được nhưng nhận chuỗi “dính” hoặc thiếu | Thiếu framing/decoder | Dùng newline/length-field framing |
| `IllegalReferenceCountException` hoặc direct memory leak | Release sai hoặc buffer bị giữ quá lâu | Rà soát quyền sở hữu `ByteBuf` và handler |
| Chạy được trên OS này nhưng lỗi transport native trên OS khác | Thiếu binary native hoặc môi trường không hỗ trợ | Kiểm tra availability và fallback sang NIO |
| Benchmark native chậm hơn NIO | Tải đo, JDK, option, tuning, codec khác nhau | Đo lại cùng workload, tránh kết luận từ số liệu riêng lẻ |

## 18. Bài thực hành và câu hỏi tự kiểm tra

### Thực hành 1 — Quan sát nhiều TCP client

Chạy `NioEchoServer`, mở nhiều phiên `NioEchoClient` gần đồng thời hoặc viết client gửi nhiều dòng. Ghi lại `Channel.id()`, tên event-loop thread, `localAddress()` và `remoteAddress()` trên từng child. Chứng minh rằng **nhiều child channels có thể chia sẻ worker EventLoop**, nhưng vẫn giữ pipeline và trạng thái kết nối riêng.

### Thực hành 2 — Chuyển bind address

Đổi server từ `127.0.0.1:8080` sang `0.0.0.0:8080` (chỉ trong mạng kiểm thử được phép). Dùng IP interface thực của server từ một máy khác, cấu hình firewall phù hợp. Giải thích vì sao `0.0.0.0` có ý nghĩa tại `bind` nhưng không phải một địa chỉ đích kết nối đúng cho client.

### Thực hành 3 — Kiểm tra framing

Gửi hai dòng liên tiếp bằng một `writeAndFlush`, sau đó gửi một dòng bị chia làm hai lần `write` trước khi flush. Quan sát `LineBasedFrameDecoder` vẫn tạo ra các dòng logic đúng; nếu bỏ decoder, handler nhận raw bytes sẽ không được đảm bảo một read cho một message.

### Thực hành 4 — Portability checklist

Thử chạy cùng bài demo trên hai môi trường có OS/JDK khác nhau. Ghi rõ JDK, Netty version, OS, địa chỉ bind/connect, kết quả IPv4/IPv6, timeout và throughput cơ bản. Nếu khác biệt xuất hiện, xác định xem do code, DNS, routing, firewall, TCP socket hay transport.

### Câu hỏi nhanh kèm đáp án

1. **Netty NIO dùng `Selector` để làm gì?** Để theo dõi readiness của nhiều nguồn I/O và điều phối các thao tác không chặn trên một số event loop.
2. **`OP_WRITE` có nghĩa peer đã đọc hết dữ liệu chưa?** Chưa. Nó chỉ liên quan khả năng ghi của transport tại thời điểm quan sát.
3. **Có phải mỗi TCP client cần một Java thread?** Không. Một NIO event loop có thể quản lý nhiều channel.
4. **NIO transport có hoạt động trên Windows/macOS/Linux không?** Có trên các JVM/phiên bản Netty được hỗ trợ, nhưng môi trường và hành vi mạng cần được kiểm tra.
5. **Có thể dùng `NioServerSocketChannel` cho UDP không?** Không; UDP dùng `NioDatagramChannel` với `Bootstrap`.
6. **Thay NIO bằng epoll chỉ cần đổi một class Channel?** Không. Cần cặp event loop group/channel native tương ứng, dependency và điều kiện chạy phù hợp.
7. **`ChannelFuture` ghi thành công có chứng minh message tới logic ứng dụng phía nhận?** Không. Cần acknowledgment ở tầng ứng dụng nếu nghiệp vụ yêu cầu.
8. **`EmbeddedChannel` có tái hiện TCP retransmission/selector của OS không?** Không. Nó dùng để test pipeline; cần test TCP thật cho những hành vi transport đó.

## 19. Những nguyên tắc cần mang sang các phần Netty tiếp theo

**Java NIO transport** là nền tảng phù hợp để học và triển khai client/server Netty đa nền tảng: các lớp `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel` và `NioDatagramChannel` cho phép ứng dụng sử dụng Java NIO mà không trực tiếp quản lý `Selector`.

Khi thiết kế hệ thống, hãy giữ rõ ranh giới:

- **Transport** chịu trách nhiệm tương tác I/O với socket/hệ điều hành.
- **Channel và EventLoop** cung cấp vòng đời, context thực thi và API bất đồng bộ.
- **Pipeline và handler** quản lý framing, codec, TLS, message và nghiệp vụ.
- **Ứng dụng** phải điều tiết producer, quản lý `ByteBuf` và xác định chính sách timeout, retry, backpressure.

Tính khả chuyển của Netty giúp tái sử dụng code trên nhiều môi trường; **tính đúng của hệ thống** còn đến từ kiểm thử các giả định về địa chỉ mạng, scheduler, buffer và giới hạn của OS. Nắm vững NIO trước khi chọn epoll/kqueue sẽ giúp bạn đánh giá transport phù hợp bằng bằng chứng đo đạc, không chỉ bằng tên công nghệ.
