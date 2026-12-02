# Bootstrap, ServerBootstrap và ChannelInitializer

## 1. Ba thành phần xuất hiện trước khi ứng dụng xử lý một bản tin

Một TCP server viết bằng Netty thường bắt đầu bằng các câu lệnh như sau:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(/* codec và handler nghiệp vụ */);
        }
    });

ChannelFuture bindFuture = server.bind(9000);
```

Trong đó, `ServerBootstrap` không phải socket đang lắng nghe; `ChannelInitializer` không phải nơi duy nhất xử lý dữ liệu; và `bind()` không phải một lời gọi cam kết server đã sẵn sàng ngay lập tức. Đoạn code chỉ đang **cấu hình cách Netty tạo channel, đăng ký với event loop, gắn pipeline và khởi động I/O**.

Để xây dựng client/server bất đồng bộ trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, ta cần phân biệt rõ vai trò của ba thành phần:

- **`Bootstrap`:** cấu hình và khởi tạo một channel phía client hoặc một loại channel thông thường như UDP.
- **`ServerBootstrap`:** cấu hình và khởi tạo channel lắng nghe của server, đồng thời chỉ định cách cấu hình các channel được chấp nhận từ kết nối client.
- **`ChannelInitializer`:** cung cấp logic thiết lập `ChannelPipeline` cho từng channel khi được khởi tạo/đăng ký. Nó giúp mỗi kết nối có chuỗi codec và handler thích hợp.

Đây là nội dung thuộc chương **Kiến trúc Netty**. Mối liên hệ giữa bootstrap, event loop, channel và pipeline quyết định cách ứng dụng triển khai TCP/UDP, bảo vệ event loop khỏi tác vụ chặn, quản lý `ByteBuf` và reference counting, áp dụng backpressure/TLS và kiểm thử bằng `EmbeddedChannel`.

## 2. Hình dung hành trình khởi tạo server và client

```mermaid
flowchart TD
    SB["ServerBootstrap<br/>group(boss, workers), channel(), childHandler()"]
    B["Bootstrap<br/>group(clientGroup), channel(), handler()"]
    SL["Server Channel<br/>lắng nghe cổng TCP"]
    AC["Kết nối được accept<br/>Child Channel riêng cho client"]
    CC["Client Channel<br/>kết nối tới server"]
    EL["Boss EventLoop<br/>theo dõi lắng nghe/accept"]
    EW["Worker EventLoop<br/>theo dõi child Channel"]
    EC["Client EventLoop"]
    P1["Child ChannelPipeline<br/>decoder → handler → encoder"]
    P2["Client ChannelPipeline<br/>decoder → handler → encoder"]
    SB -->|bind| SL
    SL --> EL
    EL -->|accept| AC
    AC --> EW
    EW --> P1
    B -->|connect| CC
    CC --> EC
    EC --> P2
    CC <-->|TCP| AC
```

**Điểm quyết định:** server có hai loại channel cần phân biệt:

1. **Server channel** (ví dụ `NioServerSocketChannel`): đại diện socket lắng nghe; nhận kết nối mới; thông thường gắn với boss event loop.
2. **Child channel** (ví dụ `NioSocketChannel`): đại diện một kết nối TCP đã được chấp nhận; có pipeline và vòng đời riêng, thường được đăng ký vào worker event loop.

Client dùng `Bootstrap` sẽ tạo một channel đại diện **kết nối ra ngoài**. Với TCP, channel này thường là `NioSocketChannel`. Với UDP, một `Bootstrap` có thể tạo `NioDatagramChannel`; không có thao tác accept tạo child channel giống TCP server.

Lưu ý: sơ đồ mô tả kiến trúc điển hình dùng Java NIO, không ngụ ý mọi môi trường đều chỉ có một boss/worker hoặc mỗi kết nối được cấp một luồng riêng.

## 3. Bootstrap là gì và dùng khi nào?

`Bootstrap` thuộc gói `io.netty.bootstrap`, cung cấp cấu hình để tạo và đăng ký **một channel** phục vụ một mục đích kết nối/đầu mút I/O. Các thao tác thường gặp:

```java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(/* handler của client */);
        }
    });

ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);
```

Các phương thức có vai trò khác nhau:

| Lệnh | Mục đích |
| --- | --- |
| `group(EventLoopGroup)` | Cung cấp nhóm event loop để đăng ký và xử lý channel được tạo |
| `channel(ChannelClass)` hoặc `channelFactory(...)` | Chọn loại channel/transport cần khởi tạo |
| `option(ChannelOption, value)` | Đặt tùy chọn cho channel được tạo, ví dụ timeout kết nối |
| `handler(ChannelHandler)` | Đăng ký handler ban đầu, thường là `ChannelInitializer` để thiết lập pipeline |
| `remoteAddress(...)` | Có thể định sẵn địa chỉ đích cho thao tác connect |
| `connect(...)` | Tạo/đăng ký channel và bắt đầu kết nối ra ngoài, trả `ChannelFuture` |
| `bind(...)` | Bind channel vào địa chỉ cục bộ, thường dùng cho các đầu mút như UDP |

**Không phải mọi `Bootstrap` đều nhất thiết gọi `connect()`.** Với UDP, ứng dụng có thể `bind()` vào cổng local để nhận datagram mà không thiết lập phiên TCP. Với TCP client, `connect()` là thao tác điển hình.

`Bootstrap` giữ cấu hình phục vụ quá trình khởi tạo channel. Mã xử lý dữ liệu theo thời gian chạy nằm trong **pipeline của channel**, không nằm trong chính đối tượng bootstrap.

## 4. ServerBootstrap khác Bootstrap ở đâu?

`ServerBootstrap` được thiết kế cho server kiểu **chấp nhận kết nối**. Một server TCP cần quản lý cả channel lắng nghe và các channel đã accept; vì vậy nó cung cấp cấu hình riêng cho hai phía:

| Khía cạnh | `Bootstrap` | `ServerBootstrap` |
| --- | --- | --- |
| Mục đích điển hình | TCP client, UDP endpoint, kênh kết nối ra ngoài | TCP server và các server có socket lắng nghe |
| Channel gốc | Thường là `NioSocketChannel` hoặc `NioDatagramChannel` | Thường là `NioServerSocketChannel` |
| Event loop | `group(group)` | `group(bossGroup, workerGroup)` |
| Handler cho channel khởi tạo | `handler(...)` | `handler(...)` cho **server channel** |
| Handler cho kết nối được accept | Không có khái niệm child accept | `childHandler(...)` cho **mỗi child channel** |
| Tùy chọn kênh | `option(...)` | `option(...)` cho server channel, `childOption(...)` cho child |
| Khởi động | `connect(...)` hoặc `bind(...)` | `bind(...)` để lắng nghe địa chỉ/cổng |

### 4.1. `group(bossGroup, workerGroup)` làm gì?

- **Boss event loop group** nhận các sự kiện cần chấp nhận kết nối mới ở server channel.
- **Worker event loop group** được dùng để đăng ký những child channel được chấp nhận, rồi xử lý sự kiện đọc/ghi của chúng.
- Một worker event loop **có thể quản lý nhiều kết nối**. Không có quy tắc “một child channel = một thread”.
- Có thể cấu hình server với một group cho cả vai trò khi phù hợp, nhưng cách tách boss/worker giúp giải thích trách nhiệm và là cấu hình phổ biến.

Khi lượng kết nối lớn, tăng số event loop không mặc nhiên tăng thông lượng tuyến tính. Nút nghẽn có thể đến từ handler chặn luồng, CPU, direct memory, TLS, database hoặc tốc độ client đọc dữ liệu.

### 4.2. `handler(...)` khác `childHandler(...)`

Đây là lỗi kiến trúc dễ gặp nhất khi mới dùng `ServerBootstrap`.

```java
ServerBootstrap b = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO))       // Server Channel
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new EchoHandler()
            );                                        // Child Channel
        }
    });
```

Trong đoạn trích, `LoggingHandler` của `handler(...)` thuộc pipeline **server channel**; các decoder và `EchoHandler` thuộc pipeline **socket của từng client**. Muốn xử lý `channelRead` chứa dữ liệu ứng dụng từ mỗi client thì nên cấu hình trong `childHandler(...)`.

Nếu đặt decoder nghiệp vụ TCP vào `handler(...)` của server channel, decoder đó sẽ không nhận dòng byte của các kết nối client như mong đợi.

## 5. ChannelInitializer: tạo pipeline đúng lúc, đúng channel

`ChannelInitializer<C extends Channel>` là một `ChannelInboundHandler` chuyên dùng cho giai đoạn thiết lập pipeline. Bạn hiện thực phương thức:

```java
@Override
protected void initChannel(SocketChannel channel) {
    channel.pipeline()
        .addLast("frameDecoder", new LineBasedFrameDecoder(8192))
        .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
        .addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8))
        .addLast("business", new EchoHandler());
}
```

Netty chạy logic khởi tạo này khi channel được chuẩn bị/đăng ký, để handler thực sự xử lý sự kiện cho channel đó. Khi thiết lập xong, `ChannelInitializer` được gỡ khỏi pipeline; các handler đã thêm tiếp tục hoạt động.

Tính chất cần hiểu:

- **Mỗi channel có một pipeline riêng.** Một TCP server nhận 1.000 kết nối thường có 1.000 child channel và 1.000 pipeline riêng.
- **Không giữ trạng thái từng kết nối trong biến dùng chung của initializer.** Hãy tạo handler có trạng thái cho từng channel trong `initChannel`, hoặc dùng `Channel.attr(...)` để gắn trạng thái vào từng channel.
- **Không dùng chung một handler không hỗ trợ chia sẻ.** Handler có trạng thái riêng, như decoder đang tích lũy byte, thường phải được tạo mới cho từng channel.
- **Thứ tự thêm handler quan trọng.** Bộ giải khung, decoder, xác thực và handler nghiệp vụ cần được bố trí theo giao thức; outbound encoder cũng phải nằm ở vị trí phù hợp để thao tác ghi đi qua nó.
- **Không thực hiện công việc chặn dài trong `initChannel`.** Khởi tạo pipeline là bước ngắn trong vòng đời I/O; truy vấn database hoặc gọi HTTP đồng bộ tại đây làm chậm việc đăng ký kết nối.

### 5.1. Vì sao không tạo một decoder rồi gắn vào nhiều pipeline?

Ví dụ sau **sai** với loại decoder có trạng thái:

```java
// Không chia sẻ ByteToMessageDecoder giữa các kết nối.
LineBasedFrameDecoder sharedDecoder = new LineBasedFrameDecoder(8192);

new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(sharedDecoder); // SAI.
    }
};
```

`LineBasedFrameDecoder` là decoder có trạng thái và không được thiết kế để dùng chung một instance giữa nhiều channel. Việc dùng lại có thể bị Netty từ chối hoặc tạo lỗi nghiêm trọng về trạng thái, tùy loại handler. Cách đúng là:

```java
new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
    }
};
```

Các handler thực sự không có trạng thái dùng chung và được đánh dấu `@ChannelHandler.Sharable` có thể tái sử dụng **khi lập trình viên bảo đảm logic thread-safe và đúng quy tắc chia sẻ**. Bản thân initializer có thể được bootstrap dùng cho nhiều channel; chính các handler tạo bên trong mới cần được lựa chọn theo trạng thái thực tế.

### 5.2. ChannelInitializer không phải bộ giải mã dữ liệu

`ChannelInitializer` chỉ **cài đặt pipeline**, còn `LineBasedFrameDecoder`, `StringDecoder`, `SslHandler` và handler nghiệp vụ mới hoạt động khi có dữ liệu. Để thay đổi pipeline động sau kết nối (ví dụ sau khi bắt tay hoặc xác thực giao thức), code có thể thao tác trên `ChannelPipeline`; không cần gọi lại `initChannel` cho mỗi message.

## 6. Ví dụ hoàn chỉnh: TCP echo server

Server sau đây nhận dòng văn bản UTF-8 và trả lại `ECHO: <nội dung>`. Mỗi kết nối có pipeline riêng. Ví dụ dùng API **Netty 4.x**; dự án Java cần dependency Netty tương thích và Java version phù hợp.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.logging.LogLevel;
import io.netty.handler.logging.LoggingHandler;

import java.nio.charset.StandardCharsets;

public final class EchoServer {
    private static final int PORT = 9000;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)

                // handler() áp dụng cho server channel nhận kết nối.
                .handler(new LoggingHandler(LogLevel.INFO))

                // childHandler() áp dụng cho từng TCP client channel.
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ChannelFuture writeFuture =
                                        ctx.writeAndFlush("ECHO: " + line + "\n");
                                    writeFuture.addListener(
                                        ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // bind() là bất đồng bộ; sync() ở main chờ bind thành công.
            Channel serverChannel =
                bootstrap.bind(PORT).sync().channel();
            System.out.println("Server listening on " + PORT);

            // Chờ đóng server channel ở luồng main.
            serverChannel.closeFuture().sync();
        } finally {
            // Khởi động đóng cả hai group kể cả khi bind thất bại.
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

### Dòng thời gian của server

1. Tạo hai `NioEventLoopGroup`. Chúng cung cấp event loop cho server channel và child channel.
2. Tạo `ServerBootstrap`, chọn `NioServerSocketChannel` cho TCP listening socket.
3. Đặt `SO_BACKLOG` cho server channel và `SO_KEEPALIVE` cho những client socket được accept.
4. Đăng ký một handler quan sát sự kiện của server channel; cấu hình child initializer cho mọi kết nối mới.
5. `bind(PORT)` bắt đầu tạo, đăng ký và bind server channel. `ChannelFuture` báo kết quả khi hoàn tất.
6. Khi có client kết nối, Netty tạo child channel và thực hiện khởi tạo pipeline của channel này.
7. `LineBasedFrameDecoder` gom byte tới khi đủ một dòng; `StringDecoder` biến frame thành `String`; handler nghiệp vụ viết phản hồi; `StringEncoder` biến `String` trả về thành byte.
8. Khi server dừng, đóng server channel và shutdown hai event loop group để giải phóng tài nguyên.

Chạy server trong một tiến trình Java. Với TCP client có thể gửi dòng, ví dụ `nc 127.0.0.1 9000` nếu máy đã cài `netcat`, nhập `hello` rồi Enter. Server phản hồi:

```text
ECHO: hello
```

Cần có `LineBasedFrameDecoder` vì **TCP không giữ ranh giới mỗi lần ghi**. Một lần đọc có thể chứa nửa dòng hoặc nhiều dòng; decoder tích lũy byte để handler chỉ nhận bản tin đã đủ dấu kết thúc. Đây là ranh giới giao thức do ứng dụng định nghĩa.

### Tại sao code có `sync()` nhưng vẫn là bất đồng bộ?

`bootstrap.bind(...)` trả về `ChannelFuture`. Trong chương trình trên, `sync()` được gọi ở **luồng `main`** để điều phối vòng đời server: chỉ tiếp tục khi bind hoàn tất. Cách chờ này phù hợp với chương trình khởi động từ CLI.

**Không gọi `sync()` hoặc `await()` trong callback của event loop** (ví dụ `channelRead0`, `channelActive` hoặc `initChannel`) để đợi I/O: điều đó có thể làm nghẽn hoặc deadlock vì cùng event loop phải xử lý kết quả đang được chờ. Trong handler, gắn listener vào future:

```java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        ctx.close();
    }
});
```

Future ghi thành công cho biết lời ghi đã hoàn thành ở phía local theo API của Netty; **không phải lời xác nhận rằng ứng dụng client đã xử lý message**.

## 7. Ví dụ hoàn chỉnh: TCP client dùng Bootstrap

Client kết nối vào server bên trên, gửi một dòng, đọc một dòng phản hồi rồi đóng kết nối.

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

import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    ctx.writeAndFlush("xin chao Netty\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String reply) {
                                    System.out.println("Server: " + reply);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel ch = bootstrap.connect("127.0.0.1", 9000)
                                  .sync()
                                  .channel();
            ch.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

Khi chạy client với server đã khởi động, đầu ra dự kiến:

```text
Server: ECHO: xin chao Netty
```

Client có **một** group dùng để thực thi I/O của channel được kết nối. Không có boss group vì client TCP này không lắng nghe/accept các kết nối đến.

Ở client, `channelActive()` được gọi khi channel trở nên active; code gửi dòng có ký tự `\n`. Phía server giải mã và phản hồi; phía client nhận dòng qua decoder rồi đóng kết nối. Nếu server không chạy, `connect(...).sync()` thất bại và phần `finally` vẫn bắt đầu shutdown group.

Cả client và server tạo `StringEncoder` trong pipeline **trước handler nghiệp vụ**. Khi handler gọi `ctx.writeAndFlush(...)`, sự kiện outbound đi ngược qua encoder phù hợp, vì thế chuỗi được mã hóa thành byte trước khi gửi.

## 8. Cấu hình ChannelOption đúng nơi

Netty hỗ trợ cấu hình tại bootstrap để áp dụng cho channel mới. Tuy nhiên, **parent channel** và **child channel** là hai đối tượng khác nhau.

| Phương thức | Đối tượng được cấu hình | Ví dụ |
| --- | --- | --- |
| `ServerBootstrap.option(...)` | Server channel lắng nghe | `SO_BACKLOG` |
| `ServerBootstrap.childOption(...)` | Child channel được accept | `SO_KEEPALIVE`, `TCP_NODELAY`, `WRITE_BUFFER_WATER_MARK` |
| `Bootstrap.option(...)` | Channel của client hoặc endpoint được tạo | `CONNECT_TIMEOUT_MILLIS`, `TCP_NODELAY` |
| `Channel.config().setOption(...)` | Channel cụ thể đã tồn tại, nếu option được hỗ trợ | Thay đổi một tùy chọn ở thời điểm vận hành |

### Những tùy chọn thường thấy

- `SO_BACKLOG` là kích thước backlog yêu cầu cho socket lắng nghe, nhưng hệ điều hành có thể giới hạn cách áp dụng. Nó **không phải** độ dài queue nghiệp vụ của ứng dụng.
- `SO_KEEPALIVE` bật TCP keepalive theo cấu hình hệ điều hành; **không thay thế** heartbeat ứng dụng hoặc logic kiểm tra phiên đăng nhập.
- `TCP_NODELAY` tác động đến thuật toán Nagle của TCP; **không biến TCP thành message transport**.
- `CONNECT_TIMEOUT_MILLIS` điều khiển khoảng thời gian Netty chờ hoàn tất quá trình connect.
- `WRITE_BUFFER_WATER_MARK` quy định các ngưỡng byte ghi chờ để điều khiển tín hiệu `Channel.isWritable()`. Tín hiệu này có ích cho backpressure, nhưng không tự làm producer ngừng sinh dữ liệu.
- `AUTO_READ` có thể điều chỉnh việc channel tự tiếp tục đọc. Khi tắt, ứng dụng phải có chiến lược đọc lại và hiểu tác động với protocol.

Cấu hình mẫu cho child TCP channel trong `ServerBootstrap`:

```java
bootstrap
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
```

Phải import `io.netty.channel.WriteBufferWaterMark` khi dùng cấu hình trên. Giá trị ví dụ cần được điều chỉnh theo throughput, payload, bộ nhớ và tốc độ client. Chỉ tăng watermark mà không giới hạn producer có thể làm server tích lũy dữ liệu nhiều hơn.

## 9. Pipeline của ChannelInitializer: inbound, outbound và TLS

Khởi tạo pipeline theo đúng thứ tự quan trọng hơn việc chỉ “có đủ handler”.

Ví dụ server nhận frame dạng dòng qua TLS:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(
        sslContext.newHandler(ch.alloc()),   // TLS cho kết nối.
        new LineBasedFrameDecoder(8192),    // Khôi phục ranh giới dòng.
        new StringDecoder(StandardCharsets.UTF_8),
        new StringEncoder(StandardCharsets.UTF_8),
        new AuthHandler(),                   // Handler ứng dụng tự viết.
        new BusinessHandler()                // Handler ứng dụng tự viết.
    );
}
```

Trong ví dụ này `sslContext` phải được tạo/cấu hình phù hợp từ trước; `AuthHandler` và `BusinessHandler` chỉ là những class minh họa do ứng dụng tự hiện thực.

```mermaid
flowchart LR
    I["Byte TCP mã hóa"] --> T["SslHandler<br/>giải mã TLS"]
    T --> F["Frame decoder"]
    F --> D["Decoder dữ liệu"]
    D --> A["AuthHandler"]
    A --> H["BusinessHandler"]
    H --> E["Encoder dữ liệu<br/>outbound"]
    E --> O["SslHandler<br/>mã hóa TLS outbound"]
    O --> W["Ghi byte tới TCP"]
```

Sơ đồ là **luồng xử lý logic**. Trong pipeline thật, sự kiện inbound đi từ đầu tới cuối qua các inbound handler; thao tác outbound đi ngược về phía đầu pipeline qua các outbound handler tương ứng. Vì vậy, vị trí encoder và điểm gọi `ctx.writeAndFlush(...)` có thể quyết định outbound handler nào được duyệt.

### Reference counting và việc chia sẻ handler

- Inbound `ByteBuf` có thể được giải phóng bởi decoder hoặc handler tự động release, tùy class và cấu hình. Khi chuyển buffer cho tác vụ bất đồng bộ, cần copy hoặc `retain()` rồi `release()` đúng quyền sở hữu.
- Một `SimpleChannelInboundHandler<ByteBuf>` thường tự release message sau `channelRead0` nếu dùng chế độ mặc định. Không giữ reference tới buffer sau callback mà không quản lý ref count.
- Decoder có trạng thái không nên chia sẻ giữa các channel. Handler không có trạng thái có thể cân nhắc `@Sharable` nếu thật sự an toàn.
- Sử dụng `SslHandler` tạo đúng cho từng kết nối; một phiên TLS có trạng thái riêng, không được chia sẻ một instance handler cho nhiều socket.

## 10. Vòng đời: từ Bootstrap tới ChannelFuture và shutdown

Điều kiện để một server hoạt động bình thường không chỉ là “gọi được `bind()`”. Cần quan sát vòng đời khởi tạo, I/O và đóng.

```mermaid
sequenceDiagram
    participant M as Main thread
    participant B as ServerBootstrap
    participant G as EventLoopGroup
    participant S as Server Channel
    participant C as Child Channel
    participant P as Child ChannelPipeline
    M->>B: group + channel + childHandler
    M->>B: bind(port)
    B->>G: Tạo/đăng ký server channel
    G->>S: Bind và lắng nghe
    S-->>M: bind ChannelFuture hoàn tất
    Note over M: Chờ sync() chỉ ở main nếu cần
    C->>S: TCP connection tới server
    S->>G: Chấp nhận kết nối mới
    G->>C: Đăng ký child channel
    C->>P: ChannelInitializer cấu hình pipeline
    C->>P: channelActive / channelRead / write ...
    C-->>P: channelInactive / đóng
    M->>S: close() khi dừng server
    M->>G: shutdownGracefully()
```

Trình tự nội bộ cụ thể của lời gọi initializer, đăng ký channel và sự kiện pipeline có thể phụ thuộc loại channel và transport. Điều quan trọng cho lập trình ứng dụng là **pipeline phải sẵn sàng khi các sự kiện I/O cần xử lý bắt đầu**, và mỗi channel có vòng đời độc lập.

### Nhận biết các Future

| Future | Đại diện cho kết quả gì? | Thao tác thường làm |
| --- | --- | --- |
| `bootstrap.bind(...).sync()` | Kết quả bind server channel | Ở `main`, kiểm tra server có mở cổng thành công hay không |
| `bootstrap.connect(...).sync()` | Kết quả kết nối client | Ở `main` hoặc code orchestration, xác nhận client kết nối thành công |
| `channel.writeAndFlush(msg)` | Kết quả thao tác ghi phía local | Gắn listener để xử lý lỗi, không block event loop |
| `channel.closeFuture()` | Sự kiện channel đóng | Theo dõi vòng đời hoặc chờ dừng trong `main` |
| `group.shutdownGracefully()` | Tiến trình đóng event loop group | Dừng nhận tác vụ và giải phóng tài nguyên theo cơ chế graceful shutdown |

**Không gọi shutdown `EventLoopGroup` ngay sau khi gửi một request rồi mong pending I/O hoàn tất.** Cần quyết định lúc nào channel đã đóng và thao tác chờ/ghi còn lại được xử lý theo chính sách. Trong server, group thường sống xuyên suốt vòng đời tiến trình hoặc dịch vụ.

### Đừng vô tình tạo lại group cho mỗi kết nối

Mô hình sau không phù hợp cho server thông dụng:

```java
// Phản ví dụ: mỗi khi accept lại tự tạo một EventLoopGroup.
EventLoopGroup perClientGroup = new NioEventLoopGroup();
// Tạo quá nhiều thread, overhead và tài nguyên khó quản lý.
```

Hãy tạo group với cấu hình phù hợp, dùng lại để điều phối nhiều channel, và đóng một cách có kiểm soát. Mỗi channel vẫn có pipeline và handler cần thiết để giữ trạng thái riêng.

## 11. Lỗi cấu hình thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Server bind thành công nhưng không nhận được dữ liệu nghiệp vụ | Đặt handler đọc TCP vào `ServerBootstrap.handler(...)` | Đưa decoder/handler vào `childHandler(...)` |
| `IllegalStateException` khi accept nhiều kết nối | Tái sử dụng non-sharable handler trong nhiều pipeline | Tạo mới handler trong `initChannel` |
| Server bind lỗi “address already in use” | Cổng đã có process khác chiếm hoặc cấu hình bind không phù hợp | Chọn cổng/địa chỉ hợp lệ; kiểm tra socket đang lắng nghe |
| Client kết nối timeout | Sai host/port, firewall hoặc server không sẵn sàng | Kiểm tra `connect` future, địa chỉ, timeout và mạng |
| Server xử lý một client khiến client khác chậm | Handler blocking hoặc CPU nặng trên worker event loop | Offload tác vụ blocking/CPU nặng sang executor phù hợp |
| Client gửi `String` nhưng pipeline outbound không xử lý được | Thiếu `StringEncoder` hoặc encoder đặt sai vị trí | Bố trí encoder trong đường outbound đúng với điểm gọi write |
| Nhận message dính nhau hoặc thiếu một phần | Chưa có framing decoder, giả định một lần đọc là một message | Dùng `LineBasedFrameDecoder` hoặc length-field decoder |
| Bộ nhớ tăng theo số kết nối/traffic | Nhiều handler/buffer giữ lâu, thiếu release, outbound queue không giới hạn | Kiểm tra `ByteBuf` ownership, giới hạn pending writes |
| TLS handshake không hoàn tất | Sai chứng chỉ, trust, protocol, vị trí `SslHandler` hoặc kết nối không cùng giao thức TLS | Kiểm tra handshake future, chứng chỉ và pipeline hai đầu |
| Gọi `.sync()` trong handler gây treo | Chờ kết quả từ chính event loop đang bị chặn | Gắn listener hoặc dùng xử lý bất đồng bộ |

### Tình huống thực tế: gateway nhiều kết nối thiết bị

Một gateway TCP nhận trạng thái từ 20.000 thiết bị. Cấu hình phù hợp thường có **một ServerBootstrap**, một boss group và một worker group dùng lại cho nhiều child channels. Mỗi child channel có decoder frame nhị phân, handler nhận dạng thiết bị, handler xử lý bản tin và encoder ACK.

Việc có 20.000 kết nối không buộc phải tạo 20.000 worker thread, nhưng mỗi kết nối vẫn tiêu thụ tài nguyên kernel và JVM. Ứng dụng phải đặt giới hạn số kết nối, kích thước frame, thời gian chờ, dung lượng queue và số tác vụ nghiệp vụ đang chạy. Nếu backend lưu trữ chậm, worker event loop không nên chờ JDBC đồng bộ; cần đưa công việc sang bộ thực thi phù hợp, đồng thời áp dụng backpressure.

## 12. Kiểm thử và quan sát

Có thể kiểm thử **pipeline do initializer dự kiến cấu hình** bằng `EmbeddedChannel` mà không mở TCP socket. Ví dụ dưới đây đưa dữ liệu dạng dòng vào pipeline và xác minh phản hồi:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EchoPipelineTest {
    @Test
    void repliesToCompleteLineOnly() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    ctx.writeAndFlush("ECHO: " + line + "\n");
                }
            }
        );

        try {
            // Chưa có \n, decoder chưa phát message.
            ch.writeInbound(
                Unpooled.copiedBuffer("hel", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Phần còn lại làm đủ frame "hello\n".
            ch.writeInbound(
                Unpooled.copiedBuffer("lo\n", StandardCharsets.UTF_8));

            ByteBuf reply = ch.readOutbound();
            try {
                assertNotNull(reply);
                assertEquals(
                    "ECHO: hello\n",
                    reply.toString(StandardCharsets.UTF_8));
                assertNull(ch.readOutbound());
            } finally {
                if (reply != null) {
                    reply.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Đoạn test trên kiểm tra codec và handler giống pipeline được tạo bởi initializer, **không trực tiếp kiểm tra `bind()`, `connect()`, backlog hay accept socket**. Để kiểm tra thực tế bootstrap, cần thêm kiểm thử tích hợp mở server trên cổng được hệ điều hành cấp, tạo client kết nối, gửi frame và xác minh response, timeout và đóng kết nối.

Nên quan sát thêm các thông tin:

- Kết quả bind/connect qua `ChannelFuture`, số channel đang active và tốc độ accept.
- Độ trễ event loop và thời gian các handler chiếm luồng.
- Kích thước frame, số lỗi decoder, `ByteBuf` và direct memory.
- Số byte pending ghi, `isWritable()` và số lần backpressure kích hoạt.
- TLS handshake success/failure khi triển khai kết nối bảo mật.

Log metadata liên quan channel ID, remote address, thời điểm kết nối và mã lỗi có thể giúp gỡ lỗi; tránh ghi nguyên payload nhạy cảm khi không cần thiết.

## 13. Câu hỏi tự kiểm tra

1. Vì sao server TCP cần `ServerBootstrap`, còn TCP client có thể dùng `Bootstrap`?
2. `ServerBootstrap.handler(...)` và `ServerBootstrap.childHandler(...)` được áp dụng cho hai loại channel nào?
3. Một worker `EventLoop` có thể xử lý 100 kết nối TCP không? Vì sao điều đó khác với “một thread cho mỗi socket”?
4. `ChannelInitializer` được gọi khi nào và pipeline còn cần initializer tồn tại để đọc bản tin sau khi khởi tạo không?
5. Vì sao không nên chia sẻ một `LineBasedFrameDecoder` cho nhiều kết nối? Khi nào `@Sharable` mới phù hợp?
6. Khi `bootstrap.connect()` trả về `ChannelFuture`, có thể kết luận đã kết nối thành công ngay chưa?
7. Vì sao gọi `ctx.writeAndFlush(String)` đòi hỏi một encoder phù hợp trên đường outbound?
8. Bạn đặt `SO_BACKLOG`, `TCP_NODELAY` và `WRITE_BUFFER_WATER_MARK` vào `option` hay `childOption` của server? Giải thích.
9. Trong cấu hình TLS + length-prefix + JSON, pipeline nên giải mã TLS, tách frame, giải mã JSON và xử lý nghiệp vụ theo thứ tự logic nào?
10. Khi client đọc chậm, `ServerBootstrap` có tự làm queue ghi ngừng tăng không? Ứng dụng cần bổ sung chính sách gì?

**Bài thực hành:** triển khai server và client theo hai ví dụ hoàn chỉnh. Thêm log `channelActive`/`channelInactive` ở child handler để thấy mỗi kết nối có vòng đời riêng; gửi đồng thời nhiều client; thay `LineBasedFrameDecoder` bằng `LengthFieldBasedFrameDecoder` và encoder độ dài tương ứng; cuối cùng cấu hình watermark và đo trạng thái `isWritable()` khi một client không đọc kịp.

## 14. Ghi nhớ

`Bootstrap` cấu hình cách tạo một client/endpoint channel; `ServerBootstrap` cấu hình server channel cùng cách tạo các child channel; `ChannelInitializer` thiết lập pipeline cho từng channel được khởi tạo. `EventLoopGroup` điều phối I/O bất đồng bộ, `ChannelPipeline` ghép codec/handler, còn `ChannelFuture` biểu diễn trạng thái thao tác kết nối, bind hoặc ghi. Khi sử dụng ba thành phần này, cần xác định đúng ranh giới parent/child channel, tránh chia sẻ handler có trạng thái, quản lý vòng đời group, không chặn event loop và bổ sung framing, TLS, backpressure, `ByteBuf` ownership theo yêu cầu giao thức thực tế.
