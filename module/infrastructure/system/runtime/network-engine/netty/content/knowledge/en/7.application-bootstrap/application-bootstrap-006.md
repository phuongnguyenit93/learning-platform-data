# option và childOption theo phạm vi Channel

## 1. Vấn đề: cùng là ChannelOption, nhưng cấu hình cho Channel nào?

Khi khởi tạo TCP server bằng Netty, hai lời gọi nhìn rất giống nhau:

```java
serverBootstrap.option(ChannelOption.SO_BACKLOG, 256);
serverBootstrap.childOption(ChannelOption.TCP_NODELAY, true);
```

Tại sao có hai phương thức? Vì một TCP server có **hai loại Channel với vai trò khác nhau**:

- **Parent Channel** là listening channel, thường là `NioServerSocketChannel`. Nó bind địa chỉ/cổng và accept kết nối mới.
- **Child Channel** là kết nối TCP đã được accept, thường là `NioSocketChannel`. Nó đọc/ghi dữ liệu ứng dụng và sở hữu `ChannelPipeline` xử lý từng client.

`ServerBootstrap.option(...)` cấu hình **parent listening Channel**. `ServerBootstrap.childOption(...)` cấu hình **những child Channel sẽ được accept**. Trong khi đó, `Bootstrap.option(...)` (không có tiền tố `child`) cấu hình **Channel mà Bootstrap tạo ra**, chẳng hạn một TCP client hoặc một UDP endpoint.

Đây là chủ đề của chương **Khởi tạo ứng dụng** thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server mạng bất đồng bộ, hiểu `EventLoop`, `Channel`, pipeline, codec, TCP/UDP, quản lý `ByteBuf`, reference counting, backpressure, TLS và tránh chặn event loop. Chọn đúng phạm vi option là bước đầu giúp mỗi kết nối có hành vi mong muốn và giúp phép đo hiệu năng có ý nghĩa.

Sau bài học, bạn cần phân biệt được parent/child, biết loại option áp dụng cho từng loại channel, hiểu thời điểm cấu hình có hiệu lực, đọc lại cấu hình trên channel thật và kiểm thử trường hợp sai phạm vi.

## 2. Cây Channel của TCP server

```mermaid
flowchart TB
    B["ServerBootstrap"] --> O["option(...)"]
    B --> C["childOption(...)"]
    B --> H["handler(...)"]
    B --> CH["childHandler(...)"]
    O --> P["Parent ServerSocketChannel\nbind / listen / accept"]
    H --> P
    P --> A["accept TCP connection A"]
    P --> D["accept TCP connection B"]
    C --> A
    C --> D
    CH --> A
    CH --> D
    A --> PA["Child SocketChannel A\nread / write / Pipeline A"]
    D --> PD["Child SocketChannel B\nread / write / Pipeline B"]
```

**Luồng thực thi khái niệm:**

1. Ứng dụng cấu hình `ServerBootstrap`: parent group, child group, loại server channel, các option và handler.
2. Netty tạo **parent listening Channel** và áp dụng `option(...)` tương ứng khi khởi tạo/bind.
3. Khi có client đến, parent accept TCP socket và tạo **child Channel**.
4. Netty áp dụng cấu hình `childOption(...)` cho child channel, gắn `childHandler(...)` và đăng ký child với worker `EventLoopGroup`.
5. Child tiếp nhận byte TCP; decoder, encoder và handler của ứng dụng hoạt động trong pipeline của child channel.

Không có một parent riêng cho mỗi client. **Một listening channel thường quản lý việc accept cho rất nhiều child channel**, và một worker `EventLoop` có thể quản lý nhiều child channel. Mỗi child channel có cấu hình socket, trạng thái đọc/ghi và hàng đợi outbound của riêng nó.

### 2.1. Bốn cặp API cần đặt đúng chỗ

| API | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `ServerBootstrap.option(option, value)` | **Parent** listening `ServerSocketChannel` | Thiết lập tùy chọn khi server channel được tạo/bind. |
| `ServerBootstrap.childOption(option, value)` | **Child** TCP `SocketChannel` | Giá trị cấu hình ban đầu cho các kết nối được accept. |
| `ServerBootstrap.handler(handler)` | Pipeline của **parent** | Xử lý sự kiện liên quan đến server listening channel khi cần. |
| `ServerBootstrap.childHandler(handler)` | Pipeline của **mỗi child** | Gắn framing, codec, TLS và logic nghiệp vụ cho từng kết nối TCP. |

Cặp `handler/childHandler` là **cấu hình pipeline**, còn `option/childOption` là **cấu hình ChannelConfig/socket**. Chúng cùng phân biệt parent và child nhưng thực hiện các công việc khác nhau.

## 3. Option thường gặp theo đúng phạm vi

### 3.1. Tùy chọn cho parent listening Channel

| Option | Thường đặt ở đâu? | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `ChannelOption.SO_BACKLOG` | `ServerBootstrap.option(...)` | Gợi ý độ dài hàng đợi kết nối chờ accept ở tầng socket. Hệ điều hành có thể giới hạn giá trị hiệu lực; **không phải** giới hạn tổng số client đang kết nối. |
| `ChannelOption.SO_REUSEADDR` | `ServerBootstrap.option(...)` | Thiết lập socket option về tái sử dụng địa chỉ theo semantics của OS; thường hữu ích khi khởi động lại server, không mặc nhiên cho phép nhiều process cùng bind một địa chỉ/cổng. |
| `ChannelOption.AUTO_READ` | Có thể áp dụng cho parent, khi thực sự muốn điều khiển việc accept/read trên listening channel | Tắt auto-read tại parent có thể ngăn việc tiếp tục nhận kết nối cho đến khi kích hoạt đọc lại; cần chính sách accept rõ ràng. |
| Các option riêng cho parent transport | Tùy `ServerSocketChannelConfig` và OS | Chỉ dùng khi API/native transport hỗ trợ, có kiểm tra kết quả. |

Ví dụ:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)
    .option(ChannelOption.SO_REUSEADDR, true);
```

**Không hiểu `SO_BACKLOG = 256` là server chỉ cho 256 kết nối đồng thời.** Backlog liên quan đến hàng đợi trong giai đoạn tạo kết nối/accept, trong khi tổng số channel đang mở phụ thuộc file descriptors, RAM, giới hạn nghiệp vụ và hệ điều hành. Hành vi queue đầy còn phụ thuộc kernel và các cơ chế TCP.

### 3.2. Tùy chọn cho child SocketChannel đã kết nối

| Option | Thường đặt ở đâu? | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `ChannelOption.TCP_NODELAY` | `ServerBootstrap.childOption(...)` | Điều khiển Nagle trên TCP socket. Có thể giảm chờ cho message nhỏ nhưng tăng số gói/overhead; phải đo theo workload. |
| `ChannelOption.SO_KEEPALIVE` | `childOption(...)` | Bật TCP keepalive ở tầng OS; không thay thế heartbeat, request timeout hoặc phát hiện lỗi nghiệp vụ. |
| `ChannelOption.SO_SNDBUF` | `childOption(...)` | Đề xuất kích thước kernel socket send buffer; OS có thể điều chỉnh/giới hạn. |
| `ChannelOption.SO_RCVBUF` | `childOption(...)` | Đề xuất kích thước kernel socket receive buffer; không đồng nghĩa kích thước một `ByteBuf` trong handler. |
| `ChannelOption.AUTO_READ` | `childOption(...)` | Quy định channel tự động yêu cầu đọc dữ liệu; có thể điều khiển lúc runtime qua `channel.config().setAutoRead(...)`. |
| `ChannelOption.WRITE_BUFFER_WATER_MARK` | `childOption(...)` | Ngưỡng cao/thấp cho mức pending outbound; phục vụ backpressure, **không phải** giới hạn bộ nhớ cứng. |
| `ChannelOption.ALLOCATOR` | `childOption(...)` khi cần tùy biến | Chọn `ByteBufAllocator` cho child; nên dùng cùng chính sách allocator khi benchmark. |
| `ChannelOption.RCVBUF_ALLOCATOR` | `childOption(...)` khi cần | Điều chỉnh chính sách chọn kích thước vùng nhận I/O, khác với `SO_RCVBUF` của kernel. |

Ví dụ:

```java
server.childOption(ChannelOption.TCP_NODELAY, true)
      .childOption(ChannelOption.SO_KEEPALIVE, true)
      .childOption(ChannelOption.AUTO_READ, true)
      .childOption(
          ChannelOption.WRITE_BUFFER_WATER_MARK,
          new WriteBufferWaterMark(64 * 1024, 256 * 1024)
      );
```

Ở đây mức low watermark là **64 KiB**, high watermark là **256 KiB**. Khi outbound pending bytes vượt ngưỡng cao, Netty có thể báo child channel không còn writable; khi giảm xuống dưới ngưỡng thấp, channel có thể chuyển lại writable. Đây là **tín hiệu để ứng dụng điều tiết**, không tự ngăn mọi lời gọi `writeAndFlush()` hoặc khống chế queue do ứng dụng tạo ra.

### 3.3. Không phải option nào cũng có ý nghĩa trên mọi Channel

Một `ServerSocketChannel` chỉ nhận kết nối; nó không phải TCP socket đang gửi từng thông điệp ứng dụng. Bởi vậy `TCP_NODELAY` của **child SocketChannel** không có ý nghĩa tương ứng ở parent listening channel. Tương tự, `SO_BACKLOG` chỉ liên quan quá trình listen/bind, không phù hợp để cấu hình child channel đã kết nối.

Một số option có tên chung nhưng có thể hỗ trợ khác nhau giữa transport NIO, Epoll và KQueue, giữa stream socket và datagram socket, hoặc giữa phiên bản Netty/OS. Với option không được `ChannelConfig` hiện tại hỗ trợ, việc set có thể không được áp dụng và Netty có thể ghi log cảnh báo tùy đường khởi tạo. **Không dựa vào việc code biên dịch để kết luận option đã có hiệu lực.** Hãy đọc lại config và kiểm tra hành vi thực tế.

## 4. Ví dụ sai phạm vi và cách sửa

### Sai 1: Tưởng `option(TCP_NODELAY)` áp dụng cho client đã accept

```java
// SAI phạm vi: cấu hình TCP_NODELAY lên parent listening Channel.
server.option(ChannelOption.TCP_NODELAY, true);
```

Đoạn trên không đảm bảo `TCP_NODELAY` cho accepted connections; parent có thể không hỗ trợ option. Cấu hình đúng:

```java
server.childOption(ChannelOption.TCP_NODELAY, true);
```

### Sai 2: Đặt backlog vào childOption

```java
// SAI: accepted SocketChannel không phải listening Channel.
server.childOption(ChannelOption.SO_BACKLOG, 512);
```

Sửa thành:

```java
server.option(ChannelOption.SO_BACKLOG, 512);
```

### Sai 3: Đặt watermark ở parent rồi mong chặn outbound trên các client

```java
// SAI mục đích: parent không trực tiếp gửi phản hồi ứng dụng qua TCP child.
server.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Sửa:

```java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Một parent channel có thể có `ChannelConfig` hỗ trợ một số option chung, nhưng việc đặt tại parent **không truyền giá trị sang child một cách tự động**. Phải chọn đúng đối tượng mang traffic cần điều tiết.

### Sai 4: Nghĩ `childOption` là cấu hình cho worker EventLoopGroup

```java
server.group(bossGroup, workerGroup)
      .childOption(ChannelOption.TCP_NODELAY, true);
```

`childOption` **không cấu hình trực tiếp** số thread, selector hay event loop; nó cấu hình từng child `Channel` được worker group quản lý. Số thread của worker group được lựa chọn tại bước tạo `EventLoopGroup`:

```java
NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
NioEventLoopGroup workerGroup = new NioEventLoopGroup(4);
```

Một worker loop có thể xử lý nhiều child channels; `TCP_NODELAY` không tạo thêm thread hoặc tăng khả năng xử lý CPU của pipeline.

## 5. Ví dụ TCP server hoàn chỉnh với option và childOption

Đoạn chương trình sau dùng API Netty 4.1.x quen thuộc. Nó có một parent listening channel, chấp nhận nhiều TCP clients, dùng framing theo dòng để tránh nhầm một lần đọc TCP với một message, và in lại cấu hình của child channel sau khi kết nối.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class ChannelOptionEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(4);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Chỉ parent Channel: bind/listen/accept.
                .option(ChannelOption.SO_BACKLOG, 256)
                .option(ChannelOption.SO_REUSEADDR, true)

                // Chỉ child Channels: TCP connections được accept.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.AUTO_READ, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    Boolean noDelay = ctx.channel()
                                        .config()
                                        .getOption(ChannelOption.TCP_NODELAY);
                                    Boolean keepAlive = ctx.channel()
                                        .config()
                                        .getOption(ChannelOption.SO_KEEPALIVE);

                                    System.out.printf(
                                        "Child=%s, TCP_NODELAY=%s, SO_KEEPALIVE=%s%n",
                                        ctx.channel().id(), noDelay, keepAlive
                                    );
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // I/O EventLoop: xử lý nhanh, không block.
                                    ctx.writeAndFlush("ECHO: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            // Chỉ dùng sync() trong main thread, không trong handler.
            Channel listening = server.bind("127.0.0.1", 8080)
                                      .sync().channel();

            Integer configuredBacklog = listening.config()
                .getOption(ChannelOption.SO_BACKLOG);
            System.out.println(
                "Listening on 127.0.0.1:8080; SO_BACKLOG="
                + configuredBacklog
            );

            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Cách kiểm tra bằng tay:** chạy server, mở TCP client bằng `nc 127.0.0.1 8080` (khi môi trường có netcat) và gửi một dòng văn bản. Server trả về `ECHO: <dòng vừa gửi>`. Mỗi client tạo một child channel có các option riêng được cấu hình khi accept. Lệnh demo bind loopback; muốn phục vụ mạng bên ngoài phải chủ động chọn địa chỉ bind phù hợp cùng chính sách bảo mật.

**Những điểm cần đọc ra từ ví dụ:**

1. `SO_BACKLOG` được đặt bằng `option(...)` vì parent mới thực hiện bind/listen.
2. `TCP_NODELAY`, `SO_KEEPALIVE` và watermark được đặt bằng `childOption(...)` vì chúng liên quan trực tiếp socket/ghi dữ liệu của từng client.
3. `childHandler(...)` tạo pipeline cho từng child, trong đó `LineBasedFrameDecoder` chờ đủ dấu kết thúc dòng trước khi giải mã. Giới hạn frame 8.192 byte bảo vệ khỏi message quá dài.
4. `channelActive()` đọc option từ **chính accepted Channel đang hoạt động**, tránh suy đoán từ các lời gọi trên bootstrap.
5. `StringEncoder` nằm trước handler nghiệp vụ trên pipeline; khi business handler gọi `ctx.writeAndFlush(String)`, outbound sẽ đi ngược qua encoder để trở thành `ByteBuf`.
6. `writeAndFlush()` trả về future để quan sát lỗi ghi. Thành công ở tầng Netty **không đồng nghĩa** ứng dụng client đã xử lý xong phản hồi.
7. `sync()` trong `main` dùng chờ khởi động và đóng server; không gọi blocking wait trong `EventLoop`.
8. Demo chưa có TLS, xác thực, quota connection, rate limiting, timeout idle hay xử lý toàn diện khi quá tải; phải bổ sung theo mục tiêu của hệ thống.

Giá trị đọc bằng `getOption(...)` xác nhận trạng thái/config của Channel; ví dụ `SO_BACKLOG` được báo từ cấu hình parent **không tự chứng minh** kích thước hàng đợi accept thực tế của kernel đang bằng con số đó. Kiểm chứng năng lực accept cần đo ở môi trường triển khai.

## 6. So sánh với Bootstrap dành cho TCP client

`Bootstrap` là API thường dùng cho **một TCP client connection**. Nó không phân biệt parent/child vì không lắng nghe/accept kết nối:

```mermaid
flowchart LR
    B["Bootstrap"] --> O["option(...)"]
    B --> H["handler(...)"]
    O --> C["Client NioSocketChannel"]
    H --> C
    C --> N["connect tới server"]
    N --> P["Pipeline đọc/ghi TCP"]
```

Ví dụ phần cấu hình client:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

// clientGroup cần được shutdownGracefully() khi ứng dụng dừng.
NioEventLoopGroup clientGroup = new NioEventLoopGroup(1);

Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
            ch.pipeline().addLast(
                new StringDecoder(StandardCharsets.UTF_8));
            ch.pipeline().addLast(
                new StringEncoder(StandardCharsets.UTF_8));
            // Thêm handler nhận phản hồi của ứng dụng.
        }
    });

// client.connect("127.0.0.1", 8080) trả về ChannelFuture.
// Dùng addListener(...) cho xử lý bất đồng bộ, không sync() trong EventLoop.
```

`CONNECT_TIMEOUT_MILLIS` có ý nghĩa trong quá trình một **outbound client channel** chủ động kết nối. Đặt nó ở `ServerBootstrap.childOption(...)` cho một accepted TCP channel không giải quyết việc client kết nối chậm, vì child đó vốn đã được accept. Client connect timeout cũng **khác** request timeout, TCP read timeout hay TLS handshake timeout.

Nếu cần tạo nhiều client connections bằng cùng một `Bootstrap`, các channel được tạo sau mỗi lời gọi connect sẽ nhận các option tương ứng. Mỗi channel vẫn có config và trạng thái riêng.

## 7. UDP có childOption không?

**UDP endpoint thường dùng `Bootstrap`**, ví dụ `NioDatagramChannel` với `bind(...)`. Nó **không có bước TCP accept** tạo một `SocketChannel` mới cho mỗi peer gửi packet. Một datagram channel có thể nhận nhiều `DatagramPacket` từ các địa chỉ khác nhau.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;

NioEventLoopGroup udpGroup = new NioEventLoopGroup(1);

Bootstrap udp = new Bootstrap()
    .group(udpGroup)
    .channel(NioDatagramChannel.class)
    .option(ChannelOption.SO_RCVBUF, 256 * 1024)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            // Đọc packet.content() tại đây; nếu dùng async, copy/retain.
            // DatagramPacket input được auto-release theo handler mặc định.
        }
    });

// udp.bind(9000) trả về ChannelFuture.
// Shutdown udpGroup sau khi đóng endpoint.
```

`SO_RCVBUF` thuộc kernel socket receive buffer và có thể bị hệ điều hành điều chỉnh; nó không giới hạn trực tiếp tổng kích thước dữ liệu mà handler có thể giữ trong ứng dụng.

Một số tùy chọn dành cho UDP như `SO_BROADCAST` chỉ có ý nghĩa nếu ứng dụng cần broadcast và môi trường mạng/OS cho phép. `SO_BACKLOG` của listening TCP socket không áp dụng cho UDP, và không có `childOption` trong `Bootstrap` theo mô hình này.

| Loại chương trình | Bootstrap | Channel được tạo | Cách cấu hình option |
| --- | --- | --- | --- |
| TCP server | `ServerBootstrap` | Parent listening + nhiều child TCP | `option(...)` cho parent; `childOption(...)` cho child. |
| TCP client | `Bootstrap` | Client `SocketChannel` | `option(...)` của client channel. |
| UDP receiver/sender | `Bootstrap` | Một hoặc nhiều `DatagramChannel` theo cách tạo | `option(...)` cho từng datagram channel được tạo. |
| HTTP/WebSocket TCP server | `ServerBootstrap` | Cùng mô hình parent/child TCP | Socket options theo parent/child; HTTP/WebSocket protocol ở child pipeline. |

## 8. Thời điểm option có hiệu lực và cấu hình động

### 8.1. Cấu hình trên Bootstrap là cấu hình khởi tạo

Thông thường, bạn cấu hình `ServerBootstrap` **trước** khi gọi `bind()`. Các option parent được áp dụng khi tạo/bind parent channel. Khi một kết nối mới được accept, Netty áp dụng child options cho child channel tương ứng.

Điều này có các hệ quả:

- Nếu đổi `server.childOption(ChannelOption.TCP_NODELAY, false)` **sau khi server đã bind**, đừng kỳ vọng tất cả kết nối đang mở sẽ lập tức chuyển `TCP_NODELAY=false`. Child Channel đang tồn tại có config riêng.
- Cập nhật cấu hình của một `Bootstrap` sau khi đã có kết nối **không phải cách đổi hàng loạt cấu hình những Channel đang hoạt động**.
- Những option liên quan đến **bind/listen**, như backlog, thường cần thiết lập trước khi bind. Đổi trên parent sau bind không có nghĩa kernel tự mở rộng hàng đợi accept.
- Khi muốn điều chỉnh một thuộc tính hỗ trợ thay đổi runtime, thao tác trên `channel.config()` của **đúng Channel** và kiểm tra giá trị hiệu lực.

Ví dụ điều chỉnh một child channel đang hoạt động:

```java
// Chạy từ logic điều phối trên EventLoop của child Channel.
Channel channel = ctx.channel();
channel.config().setAutoRead(false);  // Tạm ngừng chủ động đọc.
channel.config().setAutoRead(true);   // Phải có điều kiện kích hoạt lại.
```

Đây chỉ là minh họa API. Trong ứng dụng thật, không gọi hai dòng liên tiếp vì chúng triệt tiêu mục đích điều tiết; hãy đặt logic rõ ràng và bảo đảm channel được bật đọc lại. Khi nhiều thành phần cùng quản lý `AUTO_READ`, cần tránh việc một thành phần bật đọc trong khi thành phần khác vẫn yêu cầu tạm dừng.

### 8.2. Đọc lại option trên Channel thật

Bạn có thể lấy option qua:

```java
// Parent:
Integer backlog = listeningChannel.config()
    .getOption(ChannelOption.SO_BACKLOG);

// Child (ví dụ trong channelActive):
Boolean noDelay = ctx.channel().config()
    .getOption(ChannelOption.TCP_NODELAY);
WriteBufferWaterMark waterMark = ctx.channel().config()
    .getOption(ChannelOption.WRITE_BUFFER_WATER_MARK);
```

Một số option có thể trả về `null` nếu không được hỗ trợ; một số option chịu ảnh hưởng và giới hạn của OS. Khi đo chính sách socket ở production, nên kết hợp kiểm tra `ChannelConfig` với công cụ quan sát socket/kernel phù hợp, thay vì dựa duy nhất vào log bootstrap.

### 8.3. Không giả định option giống nhau giữa NIO và native transports

Cấu hình trên `NioServerSocketChannel` khác với cấu hình trên `EpollServerSocketChannel` hoặc `KQueueServerSocketChannel` ở những tính năng đặc thù hệ điều hành. Các `ChannelOption` phổ biến có thể dùng tương tự, nhưng **các option native riêng phải được kiểm tra theo transport và phiên bản được triển khai**.

Nếu benchmark NIO và Epoll, giữ nhất quán các option hỗ trợ chung như `TCP_NODELAY`, socket buffer, watermark, số worker thread, payload, codec và TLS provider. Khi một transport hỗ trợ tùy chọn native mà bên kia không có, hãy ghi rõ đó là **bài thử khác biến số**, không gán mọi lợi ích cho việc chỉ đổi transport.

## 9. option và childOption liên quan thế nào đến backpressure?

Cấu hình đúng `WRITE_BUFFER_WATER_MARK` trên **child channel** là bước khởi đầu để xử lý client đọc chậm. Nhưng ngưỡng watermark không tự điều tiết lượng dữ liệu ứng dụng tạo ra:

```mermaid
flowchart LR
    M["Handler sinh response"] --> W["Child Channel outbound queue"]
    W --> S["TCP socket / client đọc"]
    W -. "pending bytes vượt high watermark" .-> N["isWritable() = false"]
    N --> P["Giảm tốc / tạm tạo response / bounded queue"]
    P --> M
```

Ví dụ cách nhận sự kiện writable ở handler:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Ứng dụng cần giảm/tạm dừng producer cho child channel này.
        // Đồng thời áp dụng giới hạn queue và request in-flight.
    } else {
        // Khôi phục có kiểm soát khi outbound đã hạ tải.
    }
    ctx.fireChannelWritabilityChanged();
}
```

**Không hiểu `isWritable()==true` là có thể write vô hạn.** Một message lớn có thể khiến pending bytes vượt watermark ngay sau đó; ứng dụng vẫn cần hạn mức bộ nhớ, số request chờ, timeout và chiến lược xử lý overload.

`SO_SNDBUF` chỉ điều chỉnh buffer ở tầng kernel cho socket, còn `WRITE_BUFFER_WATER_MARK` theo dõi pending outbound trong Netty. Hai cơ chế nằm ở **những lớp khác nhau**. Tăng `SO_SNDBUF` không tự sửa hàng đợi ứng dụng không giới hạn.

Trong hệ thống có nhiều client, một client đọc chậm có thể giữ nhiều `ByteBuf` outbound lâu hơn. Việc chuyển ownership của buffer cho `writeAndFlush()` phải đúng: không release sớm trong khi write còn dùng; nếu tự retain dữ liệu để broadcast cho nhiều child, cần tính chính xác mỗi reference được release ở đâu.

## 10. Những gì không thể cấu hình chỉ bằng ChannelOption

`ChannelOption` chủ yếu điều khiển hành vi của channel/transport. Các yêu cầu sau cần cơ chế khác:

| Yêu cầu | Cơ chế phù hợp | Vì sao không chỉ là option? |
| --- | --- | --- |
| **TLS/HTTPS/WSS** | `SslContext` và `SslHandler` trong child pipeline | Cần handshake, certificate, mã hóa và xác minh peer. |
| **TCP message framing** | `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` | TCP là luồng byte không có message boundary. |
| **JSON/protobuf codec** | Encoder/decoder trong `ChannelPipeline` | Biến đổi message theo protocol ứng dụng. |
| **Idle timeout/heartbeat** | `IdleStateHandler` và quy tắc ứng dụng | TCP keepalive không đủ để biết request nghiệp vụ còn khỏe. |
| **HTTP request size** | HTTP codec/aggregator có giới hạn và streaming logic | `SO_RCVBUF` không giới hạn một request HTTP ở tầng ứng dụng. |
| **Backpressure đầy đủ** | Watermark + bounded queue + admission control | Outbound watermark không chặn mọi nguồn tạo task/buffer. |
| **Số kết nối tối đa** | Admission control, tracking channel/limits, OS resources | `SO_BACKLOG` không giới hạn số active connections. |
| **Không chặn EventLoop** | Handler ngắn, API async, bounded business executor | Đổi socket option không biến JDBC blocking thành async. |

Ví dụ muốn thêm TLS cho mỗi accepted connection:

```java
@Override
protected void initChannel(SocketChannel ch) {
    // sslContext được tạo/cấu hình hợp lệ ở vòng đời ứng dụng.
    // Trong production: certificate, private key, trust policy phù hợp.
    ch.pipeline().addLast(sslContext.newHandler(ch.alloc()));
    ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
    ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
    // Các handler nghiệp vụ khác.
}
```

Ở đây `sslContext` là biến được tạo trước theo vai trò server. TLS mã hóa/giải mã nằm ở pipeline; `childOption(SO_KEEPALIVE, true)` không thể thay thế TLS hoặc xác thực client.

## 11. Kiểm thử đúng phạm vi bằng kết nối thật

`EmbeddedChannel` phù hợp để kiểm tra pipeline handler, framing, encode/decode và quản lý `ByteBuf` mà không mở socket. Tuy nhiên, **nó không tạo ServerSocketChannel thực và không thực hiện TCP accept**, nên **không đủ** để xác minh sự khác nhau giữa `ServerBootstrap.option` và `ServerBootstrap.childOption`.

Để kiểm tra phạm vi option, một integration test dùng loopback socket sẽ trực tiếp xem parent và accepted child. Ví dụ JUnit 5 + Netty 4.1.x:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChildOptionScopeTest {
    @Test
    void parentAndChildReceiveTheirOwnOptions() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(1);
        CountDownLatch accepted = new CountDownLatch(1);
        AtomicReference<Boolean> childNoDelay = new AtomicReference<>();
        Channel listening = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 64)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    childNoDelay.set(
                                        ctx.channel().config().getOption(
                                            ChannelOption.TCP_NODELAY
                                        )
                                    );
                                    accepted.countDown();
                                    ctx.fireChannelActive();
                                }
                            }
                        );
                    }
                });

            // Port 0: hệ điều hành chọn một cổng còn trống.
            listening = bootstrap.bind("127.0.0.1", 0)
                                 .sync().channel();
            assertEquals(Integer.valueOf(64), listening.config()
                         .getOption(ChannelOption.SO_BACKLOG));

            InetSocketAddress address =
                (InetSocketAddress) listening.localAddress();
            try (Socket client = new Socket()) {
                client.connect(address);
                assertTrue(accepted.await(5, TimeUnit.SECONDS));
                assertEquals(Boolean.TRUE, childNoDelay.get());
            }
        } finally {
            if (listening != null) {
                listening.close().sync();
            }
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Điều test xác minh:** parent có cấu hình backlog được khai báo; child accept có `TCP_NODELAY=true`. Nó **không** chứng minh backlog thực tế của kernel bằng 64 hoặc hiệu năng accept là 64 connections/s. Test mạng loopback cần được chạy trên một OS và phiên bản Netty hỗ trợ các option tương ứng; nếu cấu hình socket bị OS thay đổi, phải diễn giải theo khả năng của nền tảng.

**Bổ sung `EmbeddedChannel` cho codec:** có thể tạo riêng pipeline gồm `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và handler, rồi kiểm tra dữ liệu inbound bị chia làm hai lần `writeInbound()` vẫn thành một thông điệp. Với reference-counted `ByteBuf`, mọi buffer được test lấy ra phải release đúng ownership. Đây là **test logic**, còn kiểm tra phạm vi option thuộc integration test thực.

## 12. Đo hiệu năng trước khi điều chỉnh socket option

Thay đổi option có thể tạo trade-off. Ví dụ bật `TCP_NODELAY` thường hữu ích với message nhỏ nhạy latency, nhưng có thể tăng số packet. Tăng `SO_RCVBUF`/`SO_SNDBUF` có thể phù hợp mạng RTT cao hoặc workload nhất định, nhưng gây áp lực tài nguyên khi hàng chục nghìn kết nối mở. Tăng watermark chỉ trì hoãn tín hiệu backpressure nếu producer vẫn quá nhanh.

Một phép đo tốt giữ nguyên các điều kiện ngoài option cần thử:

- **Workload:** số connections (idle/active), request/message arrival rate, payload size, request-response ratio.
- **Runtime:** JVM/Netty version, transport NIO/Epoll/KQueue, số worker EventLoop, allocator, TLS provider, CPU/memory quota.
- **Kết quả:** success throughput, latency p50/p95/p99, tỷ lệ timeout/lỗi, connect latency và connection churn.
- **Tài nguyên:** CPU theo core, heap/direct memory, outbound pending bytes, queue depth, OS socket counts, TCP retransmission.
- **Quy trình:** warm-up, mỗi lần chỉ đổi một option, đo nhiều lượt và công bố phạm vi sai số.

Bảng ví dụ **giả định**, không phải benchmark Netty đã thực hiện:

| Cấu hình | p50 | p99 | Success RPS | Pending outbound | Diễn giải |
| --- | ---: | ---: | ---: | --- | --- |
| `TCP_NODELAY=false` | 11 ms | 95 ms | 18.000 | Thấp | Baseline cần kiểm chứng. |
| `TCP_NODELAY=true` | 9 ms | 66 ms | 18.000 | Thấp | Có thể giảm latency cho message nhỏ. |
| Watermark high quá lớn, không điều tiết producer | 9 ms | 850 ms | 16.400 | Tăng liên tục | Buffer tích tụ; vấn đề là backpressure, không chỉ option. |

Để so công bằng, giữ cùng load generator và thời lượng đo. Nếu client thực tế gửi ít hơn khi server chậm (closed-loop), có thể che mất tail latency do **coordinated omission**; đo cả offered load và achieved success load. Không kết luận cấu hình nhanh hơn nếu p99 đẹp nhưng lỗi/timeout tăng hoặc workload đã thay đổi.

## 13. Bảng chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Hướng sửa |
| --- | --- | --- |
| `TCP_NODELAY` không đúng như kỳ vọng trên client được accept | Đã đặt `option` thay vì `childOption`? Đọc `child.config().getOption(...)`. | Chuyển sang `childOption(ChannelOption.TCP_NODELAY, ...)`. |
| Backlog đã cấu hình nhưng server không chịu được lượng kết nối lớn | Nhầm `SO_BACKLOG` với số active connections? Kernel/FD/CPU có giới hạn? | Đo accept queue, connection count, file descriptor và load. |
| Client TCP chủ động connect timeout không như mong đợi | Đặt `CONNECT_TIMEOUT_MILLIS` ở đâu? | Đặt trên `Bootstrap.option(...)` của client; bổ sung request/TLS timeouts riêng. |
| UDP endpoint không nhận cấu hình | Có dùng `Bootstrap.option` trên `DatagramChannel`? Option có tương thích transport không? | Kiểm tra `ChannelConfig` của datagram socket, log và OS. |
| Server bind được nhưng child không xử lý dữ liệu | Codec/handler gắn vào `handler` thay vì `childHandler`? | Gắn pipeline nghiệp vụ vào `childHandler(...)`. |
| `AUTO_READ=false` khiến client “đứng im” | Channel nào bị dừng đọc, có điều kiện bật lại? | Xây chính sách resume đúng lifetime và lý do pause. |
| Pending writes/heap tăng mãi dù đặt watermark | Có producer không kiểm tra `isWritable()` hoặc queue không giới hạn? | Điều tiết producer, giới hạn in-flight và queue. |
| Lỗi khi dùng native transport | Option không được hỗ trợ hoặc thư viện native không tương thích? | Kiểm tra API theo transport, availability và OS cụ thể. |
| p99 cao dù socket option đã “tối ưu” | EventLoop bị blocking, codec/TLS nặng, DB chậm, client đọc chậm? | Profile end-to-end và sửa nút cổ chai thực tế. |

## 14. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành A — quan sát phạm vi Channel

Dùng TCP server ở mục 5; chạy hai client đồng thời. Ghi lại ID parent listening channel, ID của hai child, `SO_BACKLOG` parent, `TCP_NODELAY` và `SO_KEEPALIVE` trên mỗi child. Thử cố tình chuyển `TCP_NODELAY` từ `childOption` sang `option` trong môi trường test: đọc log về option không được hỗ trợ (nếu có) và đọc lại config trên child để biết kết quả. Sau đó sửa lại.

### Bài thực hành B — thay đổi runtime có kiểm soát

Tạo một handler theo dõi `channelWritabilityChanged()` và `isWritable()`. Mô phỏng client đọc chậm, theo dõi queue/outbound. Khi nước lên ngưỡng, tạm giảm producer hoặc điều khiển `AUTO_READ` có điều kiện bật lại. Chỉ thay đổi **child channel** cần điều tiết; đo xem các child khác có bị ảnh hưởng hay không.

### Bài thực hành C — phân biệt option với protocol

Tạo hai pipeline cho TCP child: một plain TCP có length-prefixed framing; một có `SslHandler` đứng trước framing để chạy TLS. Giữ cùng `childOption(TCP_NODELAY, true)`. Giải thích vì sao socket option chỉ giải quyết tầng transport, còn TLS, message boundary và business protocol do handler/codec đảm nhận.

### Câu hỏi tự kiểm tra

1. `ServerBootstrap.option(...)` và `childOption(...)` tác động lên những channel nào?
2. Vì sao đặt `TCP_NODELAY` trên parent listening channel không cấu hình cho các accepted TCP connections?
3. Tại sao `SO_BACKLOG=256` không có nghĩa server chỉ nhận tối đa 256 kết nối?
4. Khi viết TCP client bằng `Bootstrap`, có cần dùng `childOption` không? Tại sao?
5. Với UDP `NioDatagramChannel`, điểm khác biệt nào khiến mô hình parent/child của TCP không áp dụng?
6. Sau khi gọi `bind()`, đổi childOption trên bootstrap có tự cập nhật mọi child channel đang tồn tại không?
7. Nếu cần đổi hành vi đọc của một connection đang hoạt động, nên chỉnh ở bootstrap hay `channel.config()`?
8. `WRITE_BUFFER_WATER_MARK` khác `SO_SNDBUF` như thế nào?
9. Vì sao `childOption(SO_KEEPALIVE,true)` không thay thế `IdleStateHandler` và request timeout?
10. Vì sao `EmbeddedChannel` một mình không chứng minh được `childOption` đã áp dụng cho accepted socket?
11. Khi so NIO với Epoll, việc đổi cả số worker và socket options cùng lúc làm kết luận bị sai lệch thế nào?
12. Vì sao TLS, codec, authentication và quản lý `ByteBuf` vẫn cần pipeline dù các socket options đều đúng?

**Ghi nhớ:** `option` và `childOption` khác nhau vì **phạm vi Channel**, không phải vì một phương thức “mạnh hơn”. Với TCP server, hãy xem **parent** là socket *listen/accept* và **child** là socket *đọc/ghi dữ liệu cho mỗi client*. Với TCP client hoặc UDP endpoint dùng `Bootstrap`, `option` áp dụng cho channel mà bootstrap tạo. Sau khi cấu hình, **đọc lại trên channel thật và đo hành vi** để tránh những giả định gây lỗi hoặc làm sai kết luận hiệu năng.
