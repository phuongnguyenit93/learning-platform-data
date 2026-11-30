# Cấu hình ServerBootstrap cho server

`ServerBootstrap` là điểm khởi đầu để dựng **TCP server bất đồng bộ bằng Netty**. Nó liên kết những thành phần cần thiết để server lắng nghe trên một cổng, chấp nhận kết nối mới, phân công kết nối cho `EventLoop` và khởi tạo `ChannelPipeline` xử lý dữ liệu. Khi cấu hình đúng, ứng dụng không phải trực tiếp viết vòng lặp `Selector` hoặc tự tổ chức thread đọc/ghi cho từng socket.

Bài học thuộc chương **Khởi tạo ứng dụng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là biết **nên đặt cấu hình ở đâu, mỗi tùy chọn tác động đến đối tượng nào**, và làm thế nào để server từ lúc `bind` đến khi `shutdown` hoạt động đúng với các khái niệm `Channel`, `EventLoop`, codec, `ByteBuf`, backpressure và TLS.

## 1. ServerBootstrap tạo và tổ chức những gì?

Một TCP server có hai loại channel với vai trò khác nhau:

- **Listening/parent channel:** đại diện socket server đang lắng nghe, ví dụ `NioServerSocketChannel`. Nó nhận sự kiện có kết nối mới và thực hiện `accept`.
- **Accepted/child channel:** đại diện **một** kết nối TCP đã chấp nhận, thường là `NioSocketChannel`. Mỗi child có pipeline và trạng thái kết nối riêng để đọc/ghi dữ liệu.

Với cách tổ chức boss/worker phổ biến:

~~~text
                         ServerBootstrap
                               |
              .group(bossGroup, workerGroup)
                               |
                    Listening Channel
                  NioServerSocketChannel
                               |
                         boss EventLoop
                          accept()
                               |
                     +---------+---------+
                     |                   |
                 Child A              Child B       ...
                TCP Channel          TCP Channel
                     |                   |
                worker EventLoopGroup phân công
                     |                   |
                 EventLoop X         EventLoop Y
                     |                   |
                 pipeline A          pipeline B
                     |                   |
              decode → handler    decode → handler
                     |                   |
                    outbound response qua Channel
~~~

Sơ đồ mô tả vai trò, không bắt buộc A và B phải dùng hai worker khác nhau. **Một `EventLoop` quản lý nhiều child `Channel`**; mặc định callback I/O trên mỗi child được gọi từ EventLoop mà child đăng ký. Vì thế handler phải xử lý nhanh, tránh chặn thread I/O.

Một điểm hay nhầm: **`ServerBootstrap` chủ yếu cấu hình cách khởi tạo server và child channel; nó không phải đối tượng đại diện một kết nối**. Sau `bind()`, kết quả là một `ChannelFuture` trỏ tới **listening channel**. Mỗi client đến sẽ có child channel riêng.

## 2. Những thành phần bắt buộc và tùy chọn

Bốn phần cốt lõi để khởi động TCP server NIO là **`group(...)`, `channel(...)`, `childHandler(...)` và `bind(...)`**. Những phương thức khác chủ yếu điều chỉnh hành vi.

| Thành phần cấu hình | Tác dụng | Lưu ý |
| --- | --- | --- |
| `group(bossGroup, workerGroup)` | Boss xử lý accept; worker xử lý I/O trên các child channel | Hai group có vòng đời riêng; chúng thường được shutdown cùng nhau |
| `channel(NioServerSocketChannel.class)` | Chọn loại listening channel của NIO transport | Phải tương thích với `EventLoopGroup` và hệ điều hành |
| `childHandler(ChannelInitializer<SocketChannel>)` | Khởi tạo pipeline cho mỗi child khi có kết nối mới | Đặt codec, auth và handler nghiệp vụ tại đây |
| `bind(address/port)` | Yêu cầu mở cổng lắng nghe bất đồng bộ | Trả về `ChannelFuture`; cần kiểm tra thành công hoặc thất bại |
| `option(ChannelOption, value)` | Cấu hình **parent/listening channel** | Ví dụ `SO_BACKLOG` trên socket lắng nghe |
| `childOption(ChannelOption, value)` | Cấu hình **mỗi accepted child channel** | Ví dụ `TCP_NODELAY`, `SO_KEEPALIVE` và write-buffer watermark |
| `handler(parentHandler)` | Handler cho pipeline của **parent/listening channel** | Thường dùng logging/quan sát vòng đời server; không xử lý từng client |
| `localAddress(...)` | Đặt địa chỉ bind mặc định cho bootstrap | Có thể gọi `bind()` không đối số sau khi đặt; không cần nếu `bind(address)` đã chỉ rõ |

Hãy xem ba nhóm dễ nhầm qua ví dụ:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)          // parent
    .childOption(ChannelOption.TCP_NODELAY, true)   // child
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new BusinessHandler());
        }
    });

// bind() tạo listening channel; BusinessHandler ở mỗi child.
// Những biến và class ở đoạn rút gọn được khai báo trong server thực tế.
~~~

**`option(...)` khác `childOption(...)`:** dùng `childOption(ChannelOption.SO_BACKLOG, ...)` là sai đối tượng vì backlog thuộc listening socket. Tương tự, đặt `TCP_NODELAY` vào `option(...)` không phải cách cấu hình tất cả client connection; đây là thuộc tính TCP của child socket.

**`handler(...)` khác `childHandler(...)`:** handler đặt bằng `handler(...)` nhận event của listening channel; khi cần nhận byte của từng client, hãy dùng `childHandler(...)`.

## 3. Chọn EventLoopGroup và transport

### Boss group và worker group

Một cấu hình thông dụng:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

// bossGroup: 1 event-loop thread phục vụ listening channel.
// workerGroup: Netty chọn số thread mặc định theo môi trường/cấu hình.
~~~

Có thể chỉ định số worker cụ thể bằng `new NioEventLoopGroup(n)` khi có cơ sở đo đạc. Số thread nên dựa vào workload và tài nguyên CPU, không dựa trực tiếp vào số lượng client: 5.000 kết nối đang rảnh không đòi hỏi 5.000 worker thread.

Với NIO transport, sử dụng đồng bộ **`NioEventLoopGroup`** và **`NioServerSocketChannel`**. Nếu dùng native epoll/kqueue trong môi trường phù hợp, phải chọn **đúng cặp** EventLoopGroup và loại ServerChannel tương ứng; không ghép tùy tiện NIO group với epoll channel. Khi vận hành đa nền tảng, nên kiểm tra khả năng hỗ trợ transport trước khi chọn.

### Tại sao không chặn EventLoop?

Boss cần xử lý accept nhanh. Worker thường chịu trách nhiệm đọc/ghi và gọi pipeline của nhiều connection. Nếu đặt JDBC blocking, `Thread.sleep()`, thao tác đọc file chậm hoặc `Future.sync()` bên trong `channelRead0()`, một client có thể giữ worker thread và làm chậm các client khác.

Giải pháp là decode/validate nhanh trên EventLoop, giao tác vụ nặng sang executor có giới hạn hoặc API async, rồi đưa response về channel khi công việc hoàn tất. Việc chọn thread của `EventLoopGroup` không thay thế thiết kế concurrency và backpressure của ứng dụng.

## 4. ServerBootstrap hoàn chỉnh: server nhận lệnh dạng dòng

Ví dụ dưới đây tạo server TCP trên **`127.0.0.1:9000`**, với giao thức tối giản: mỗi lệnh UTF-8 kết thúc bằng `\n`. Khi nhận `PING`, server trả về `PONG\n`; với lệnh khác, trả về `ERR:UNKNOWN_COMMAND\n`. Chọn bind loopback để thử nghiệm cục bộ; triển khai thật cần cấu hình địa chỉ listen phù hợp.

Một pipeline đủ để xử lý hai vấn đề thường gặp: TCP có thể chia/gộp byte, và dữ liệu outbound dạng `String` phải được mã hóa ra byte.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LineCommandServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 8 * 1024;

    private LineCommandServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)

                    // Tùy chọn của listening channel (parent).
                    .option(ChannelOption.SO_BACKLOG, 256)

                    // Tùy chọn của từng kết nối TCP (child).
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))

                    // Pipeline riêng cho từng child Channel.
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ChannelPipeline p = ch.pipeline();

                            // TCP bytes -> một frame mỗi dòng.
                            p.addLast("frame",
                                    new LineBasedFrameDecoder(MAX_LINE_BYTES));
                            p.addLast("textDecoder",
                                    new StringDecoder(StandardCharsets.UTF_8));

                            // Outbound: String -> UTF-8 bytes.
                            p.addLast("textEncoder",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            p.addLast("command", new CommandHandler());
                        }
                    });

            // Chờ bind trên main thread; không gọi sync() trong EventLoop.
            ChannelFuture bound = bootstrap.bind("127.0.0.1", PORT).sync();
            Channel listeningChannel = bound.channel();

            System.out.println("Listening on 127.0.0.1:" + PORT);
            // Demo duy trì server cho tới khi listening channel bị đóng.
            listeningChannel.closeFuture().sync();
        } finally {
            // Kể cả khi bind thất bại vẫn giải phóng các event-loop thread.
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            String reply = "PING".equals(command)
                    ? "PONG\n"
                    : "ERR:UNKNOWN_COMMAND\n";

            ctx.writeAndFlush(reply).addListener(
                    (ChannelFutureListener) future -> {
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production cần ghi log có ngữ cảnh và xử lý lỗi phù hợp.
            ctx.close();
        }
    }
}
~~~

**Cách chạy và quan sát:** dùng một chương trình TCP client hoặc công cụ gửi dữ liệu mạng tới `127.0.0.1:9000`, gửi `PING\n`. Server trả `PONG\n`. Gửi `PING\nNOPE\n` trong cùng một lần ghi sẽ tạo **hai** response riêng. Đừng kỳ vọng một lần TCP `read` tương ứng một dòng; `LineBasedFrameDecoder` mới là thành phần xác định ranh giới.

### Phân tích từng phần quan trọng

1. **`group(bossGroup, workerGroup)`:** boss theo dõi listening channel, worker điều phối các kết nối đã chấp nhận. Các child khác nhau có thể dùng chung một worker thread.
2. **`channel(NioServerSocketChannel.class)`:** chọn loại listening channel; Netty tạo child socket channel thích hợp khi accept.
3. **`option(SO_BACKLOG, 256)`:** yêu cầu kích thước hàng đợi kết nối pending ở listening socket; **không phải giới hạn tổng số kết nối đang hoạt động**. Hệ điều hành có thể điều chỉnh/giới hạn giá trị thực tế.
4. **`childOption(TCP_NODELAY, true)`:** điều chỉnh Nagle của TCP cho từng child. Nó không thay thế framing và không đảm bảo một lần `write` bằng một lần `read`.
5. **`childOption(SO_KEEPALIVE, true)`:** bật TCP keepalive ở hệ điều hành. Chu kỳ phát hiện lỗi tùy cấu hình OS; nếu cần heartbeat/idle timeout ứng dụng, thiết kế riêng.
6. **`childOption(WRITE_BUFFER_WATER_MARK, ...)`:** cấu hình ngưỡng thấp/cao cho pending outbound bytes của child. Khi `isWritable()` đổi trạng thái, ứng dụng còn phải tự kiểm soát producer và hàng đợi của mình.
7. **`childHandler(ChannelInitializer)`:** khởi tạo các handler trên mỗi child channel. Ở đây tạo một `CommandHandler` mới cho từng connection; không tái sử dụng nhầm một handler có trạng thái giữa nhiều client.
8. **`LineBasedFrameDecoder`:** nhận byte TCP, tích lũy tới `\n`/`\r\n`, tách từng frame và giới hạn kích thước. `StringDecoder` chỉ nhận frame đầy đủ nên tránh cắt giữa ký tự UTF-8 đa byte.
9. **`StringEncoder`:** chuyển chuỗi phản hồi thành `ByteBuf` khi đi outbound. Vì business handler gọi `ctx.writeAndFlush(reply)`, outbound chạy ngược qua các outbound handler đứng **trước** nó trong pipeline.
10. **`bind().sync()`:** chờ bind kết thúc trên **main thread** của chương trình ví dụ. Trong handler chạy trên EventLoop, hãy dùng listener/callback thay vì chặn bằng `sync()`.
11. **`closeFuture().sync()` và `shutdownGracefully()`:** giúp demo sống tới khi listening channel đóng rồi giải phóng group. Khi xây dựng cơ chế tắt chủ động, ứng dụng cần gọi `listeningChannel.close()` và phối hợp drain các child connection theo yêu cầu nghiệp vụ.

## 5. `option`, `childOption` và những tùy chọn dễ hiểu sai

| Thiết lập | Đối tượng nhận | Mục đích / lưu ý |
| --- | --- | --- |
| `SO_BACKLOG` | Listening channel, qua `option` | Gợi ý độ dài hàng đợi kết nối chờ accept; tùy OS |
| `SO_REUSEADDR` | Thường dùng với listening channel, qua `option` | Kiểm soát một số quy tắc sử dụng lại địa chỉ socket; semantics khác nhau theo OS |
| `TCP_NODELAY` | Child TCP socket, qua `childOption` | Điều khiển Nagle; chọn dựa trên đặc điểm các gói nhỏ/độ trễ |
| `SO_KEEPALIVE` | Child TCP socket, qua `childOption` | Bật cơ chế keepalive kernel; không thay thế application heartbeat |
| `SO_RCVBUF` / `SO_SNDBUF` | Child socket, qua `childOption` nếu cần | Gợi ý kích cỡ socket buffer; OS có thể điều chỉnh |
| `AUTO_READ` | Child channel, qua `childOption` | Khi false, ứng dụng chịu trách nhiệm kích hoạt đọc khi sẵn sàng |
| `WRITE_BUFFER_WATER_MARK` | Child channel, qua `childOption` | Ngưỡng kiểm soát trạng thái writable của pending write; không tự giới hạn queue nghiệp vụ |
| `ALLOW_HALF_CLOSURE` | Child socket, qua `childOption` khi giao thức cần | Giữ chiều ghi còn hoạt động sau khi peer đã kết thúc chiều gửi |

**Không cấu hình mọi tùy chọn chỉ vì chúng tồn tại.** Một số socket option phụ thuộc transport hoặc hệ điều hành. Cần đo hành vi thực tế và xử lý cảnh báo nếu cấu hình không được hỗ trợ. Ví dụ thay `SO_RCVBUF` không khắc phục việc EventLoop bị chặn bởi truy vấn đồng bộ.

`AUTO_READ=false` có thể được dùng trong backpressure inbound, nhưng nếu tắt mà không có cơ chế `read()` hoặc bật lại, channel sẽ ngừng tự động nhận dữ liệu mới. Với server cơ bản, mặc định tự đọc thường đủ.

### `SO_BACKLOG` không phải giới hạn kết nối

Giá trị backlog chỉ liên quan đến việc chờ accept ở listening socket. Nó không trả lời các câu hỏi: “Tối đa bao nhiêu child channel được phép tồn tại?”, “Một user mở bao nhiêu kết nối?”, “Bao nhiêu request đang chờ xử lý?”. Các giới hạn đó phải được thiết kế thêm ở ứng dụng hoặc ở tầng hệ thống, có thể dựa trên connection counter, admission control, rate limit và quotas.

## 6. `handler` hay `childHandler`? Đặt pipeline đúng cấp

Nếu cần quan sát parent channel, có thể thêm một handler phụ:

~~~java
// Biến bootstrap được tạo trong quá trình khởi tạo server.
bootstrap.handler(new LoggingHandler(LogLevel.INFO));
~~~

Đoạn minh họa yêu cầu import `io.netty.handler.logging.LoggingHandler` và `LogLevel`. Handler thêm bằng `handler` thuộc **listening channel** nên không được dùng để parse từng request TCP. Muốn log/parse từng child, hãy thêm `LoggingHandler` hoặc codec vào pipeline trong `childHandler(new ChannelInitializer<SocketChannel>() {...})`.

Với các handler có **trạng thái theo kết nối** (ví dụ số lần đăng nhập, tích lũy request, authentication state), tạo **một instance mới mỗi child**. Chỉ tái sử dụng một handler giữa các channel khi nó thực sự thread-safe, đáp ứng hợp đồng `@ChannelHandler.Sharable` và không chứa state riêng gây race.

~~~text
Parent listening Channel:
  pipeline: [parent logging / accept-related handling]

Child A:
  pipeline: [frame decoder A] -> [auth A] -> [business A]

Child B:
  pipeline: [frame decoder B] -> [auth B] -> [business B]
~~~

Đặc biệt, `ByteToMessageDecoder` và các frame decoder tích lũy trạng thái nhận **không được chia sẻ tùy tiện** giữa nhiều channel. Mỗi kết nối có thể nhận một frame dở dang độc lập.

## 7. Bind là bất đồng bộ: biết khi nào server sẵn sàng

`ServerBootstrap.bind(...)` trả về `ChannelFuture`. Nếu bind thất bại do cổng đã dùng, địa chỉ không tồn tại, quyền mở cổng hoặc cấu hình transport sai, ứng dụng không được tiếp tục công bố rằng server sẵn sàng.

Có hai mẫu thường gặp:

**Chờ trên thread khởi động:**

~~~java
// Chỉ dùng sync() ở thread khởi động, không ở EventLoop callback.
ChannelFuture bindFuture = bootstrap.bind(port).sync();
Channel listening = bindFuture.channel();
// Tại đây bind đã thành công hoặc sync() ném ngoại lệ.
~~~

**Phản ứng bằng listener bất đồng bộ:**

~~~java
bootstrap.bind(port).addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        System.out.println("Server bound: "
                + future.channel().localAddress());
    } else {
        System.err.println("Bind failed: " + future.cause());
        // Ứng dụng phải kích hoạt quy trình cleanup/lỗi startup.
    }
});
~~~

Đoạn thứ hai chỉ minh họa việc quan sát kết quả; mã thực tế cần liên kết lỗi startup với vòng đời ứng dụng và đóng group theo đúng chủ sở hữu tài nguyên. Listener không biến server thành sẵn sàng trước khi `future.isSuccess()` được xác nhận.

**Phân biệt bind và accept:** bind thành công nghĩa là listening channel được mở và đang lắng nghe; nó **không** chứng minh đã có client, TLS handshake thành công, authentication hoàn tất hoặc dịch vụ nghiệp vụ phụ thuộc đã sẵn sàng. Health/readiness check production cần đánh giá thêm các điều kiện của ứng dụng.

## 8. Xử lý vòng đời và graceful shutdown

Netty cho phép shutdown EventLoopGroup theo cách bất đồng bộ thông qua `shutdownGracefully()`. Nhưng “graceful” ở hạ tầng thread **không tự đồng nghĩa** mọi request của ứng dụng đã xử lý xong.

Một quy trình shutdown của TCP server thường gồm:

1. **Ngừng chấp nhận kết nối mới:** đóng listening channel bằng `close()` và theo dõi future.
2. **Dừng/giảm lưu lượng mới:** phát tín hiệu shutdown cho ứng dụng, ngừng tạo các request mới hoặc gửi tín hiệu đóng phiên theo giao thức nếu cần.
3. **Xử lý request đang chạy:** cho các tác vụ hiện có kết thúc trong hạn mức thời gian; đóng hoặc hủy những tác vụ vượt thời hạn.
4. **Đóng child channel:** quản lý các channel đang mở, ví dụ bằng `ChannelGroup` nếu ứng dụng cần theo dõi và đóng hàng loạt.
5. **Dừng boss/worker groups:** gọi `shutdownGracefully()` và đợi kết quả ở thread điều phối shutdown, tránh chặn EventLoop.

~~~text
Startup                                 Shutdown
  |
  +-- tạo boss/worker                    close(parent)
  +-- cấu hình bootstrap                      |
  +-- bind() thành công                   ngừng accept
  +-- accept child Channels                   |
  +-- xử lý I/O                          drain/close child
                                               |
                                        shutdownGracefully()
                                               |
                                        giải phóng thread
~~~

Ví dụ vòng đời trong mục 4 dùng `try/finally` nên giải phóng group cả khi bind thất bại. Nhưng nếu chương trình phải chạy nền với quản lý qua dịch vụ, bạn cần thiết kế signal/stop hook riêng và trạng thái readiness; không thể chỉ dựa vào `closeFuture().sync()` để tự đóng server.

### Child channel đóng khác parent đóng

Khi một child client disconnect, Netty đóng **child Channel** và phát `channelInactive()` vào pipeline của kết nối đó; server vẫn có thể chấp nhận client khác. Khi đóng parent listening channel, việc accept mới dừng nhưng **các child channel đang tồn tại không nhất thiết tự đóng ngay**. Bởi vậy, cần có chiến lược quản lý và dọn các child connection khi shutdown.

Nếu giao thức cần đóng một chiều TCP (`shutdownOutput()`) để gửi hết request rồi vẫn đọc response, hãy cấu hình `ALLOW_HALF_CLOSURE` và event xử lý EOF phù hợp. `Channel.close()` là hành động đóng Channel ở phía ứng dụng; không được coi một sự kiện đọc `channelReadComplete()` là EOF.

## 9. Mở rộng cấu hình: TLS, giới hạn tài nguyên và backpressure

### TLS: khởi tạo trong child pipeline

Trong ứng dụng có TLS, `SslHandler` phải xuất hiện **trước frame decoder** ở chiều inbound để byte được giải mã TLS rồi mới đưa vào protocol decoder. Ý tưởng:

~~~java
// sslContext được cấu hình trước từ chứng chỉ/khóa hợp lệ của server.
protected void initChannel(SocketChannel ch) {
    ChannelPipeline p = ch.pipeline();
    p.addLast("tls", sslContext.newHandler(ch.alloc()));
    p.addLast("frame", new LineBasedFrameDecoder(8192));
    p.addLast("text", new StringDecoder(StandardCharsets.UTF_8));
    p.addLast("business", new ApplicationHandler());
}
~~~

`sslContext` và `ApplicationHandler` là các thành phần do ứng dụng chuẩn bị; đoạn này **chỉ minh họa vị trí handler**, không phải chương trình hoàn chỉnh. Khi client/server dùng TLS, phải cấu hình key/trust, theo dõi kết quả handshake, quản lý authentication/authorization và không cho phép request chưa đạt điều kiện bảo mật đi vào tầng nghiệp vụ. Với TLS, nếu phải trả chuỗi, pipeline vẫn cần outbound encoder đúng kiểu thông điệp.

### Backpressure: cấu hình watermark là bước đầu

`WRITE_BUFFER_WATER_MARK` giúp Netty đánh dấu child channel không writable khi lượng pending outbound bytes đạt ngưỡng cao, và có thể writable trở lại sau khi giảm dưới ngưỡng thấp. Ứng dụng cần **phản ứng** với `channelWritabilityChanged()`, ví dụ tạm dừng producer nghiệp vụ hoặc giới hạn request mới:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canWriteMore = ctx.channel().isWritable();

    // Hai phương thức sau do ứng dụng tự định nghĩa.
    adjustUpstreamProducer(ctx.channel(), canWriteMore);

    super.channelWritabilityChanged(ctx);
}
~~~

Đây là ví dụ handler, `adjustUpstreamProducer(...)` chưa có triển khai. Thay đổi watermark **không** tự ngăn hàng đợi ở Kafka consumer, database stream hoặc executor của ứng dụng tăng vô hạn.

### Những giới hạn khác cũng cần cân nhắc

- **Frame limit:** `LineBasedFrameDecoder(8192)` tránh tích lũy một dòng quá lớn. Protocol nhị phân nên dùng frame decoder có giới hạn và cấu hình length field đúng.
- **Connection/handshake limit:** `SO_BACKLOG` không phải quota; cần tính thêm giới hạn connection, tốc độ accept, timeout TLS/auth và giới hạn request in-flight.
- **Idle:** `IdleStateHandler` có thể phát event idle, nhưng chính ứng dụng phải quyết định heartbeat hay close.
- **Buffer ownership:** `SimpleChannelInboundHandler<String>` đã xử lý message ở tầng chuỗi. Với `SimpleChannelInboundHandler<ByteBuf>`, mặc định Netty release inbound message sau callback; khi truyền buffer sang tác vụ async cần `retain()/release()` cân bằng.
- **Không chặn EventLoop:** TLS, codec và ghi dữ liệu đều tiêu thụ thời gian EventLoop; không đưa tác vụ đồng bộ nặng hoặc gọi `sync()` trong callback.

## 10. Kiểm thử pipeline được cấu hình bởi childHandler

`EmbeddedChannel` kiểm thử chuỗi handler trong bộ nhớ mà **không cần bind cổng**. Ta có thể tạo pipeline tương ứng phần childHandler của server và đưa dữ liệu từng phần vào để xem kết quả.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LineCommandServerTest {

    @Test
    void nhanMotDongBiChiaVaHaiDongLienTiep() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new LineCommandServer.CommandHandler());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Chưa có delimiter.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nOTHER\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("PONG\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("ERR:UNKNOWN_COMMAND\n",
                        second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test xác nhận **framing, thứ tự pipeline và phản hồi nghiệp vụ**, chứ không xác nhận `ServerBootstrap.bind`, socket option, phân công boss/worker, TLS hoặc network I/O thật. Với các phần đó, bổ sung **integration test** dùng cặp server/client Netty, kiểm tra bind thất bại khi cổng bị chiếm, nhiều client đồng thời, shutdown trong lúc còn kết nối, TLS handshake và luồng backpressure.

`EmbeddedChannel.readOutbound()` trả quyền sở hữu `ByteBuf` cho test; phải release sau khi assert. Khi test thất bại giữa chừng, cần bảo đảm không để lại buffer chưa giải phóng; `finishAndReleaseAll()` dọn những message còn trong EmbeddedChannel.

## 11. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân phổ biến | Hướng xử lý |
| --- | --- | --- |
| Server bind lỗi | Cổng đã dùng, địa chỉ bind không tồn tại, quyền truy cập hoặc transport sai | Kiểm tra `ChannelFuture.cause()`, địa chỉ, cổng và cấu hình OS |
| Client kết nối được nhưng không thấy handler | Chỉ dùng `handler` trên parent; thiếu `childHandler` hoặc pipeline child không đúng | Đặt business handler vào `childHandler(ChannelInitializer)` |
| Gọi `TCP_NODELAY` nhưng nhận dữ liệu bị chia/gộp | Hiểu nhầm ranh giới TCP stream | Dùng frame decoder và hợp đồng protocol |
| Không thể gửi chuỗi phản hồi | Outbound thiếu `StringEncoder` hoặc handler đặt sai vị trí | Thêm encoder trước business handler khi gọi `ctx.writeAndFlush` |
| Handler nhận dữ liệu không giải mã đúng | Sai thứ tự codec, charset hoặc framing | Đặt framing trước text decoder và kiểm thử byte bị chia |
| Một client chậm làm các client khác chậm | Handler chặn worker EventLoop | Offload DB/CPU blocking; giới hạn hàng đợi và theo dõi latency |
| Bộ nhớ tăng khi peer đọc chậm | Outbound buffer/app queue không có chính sách backpressure | Theo dõi `isWritable()` và dừng producer khi cần |
| Rò rỉ `ByteBuf` | Ownership/ref counting không được xử lý đúng | Tuân thủ hợp đồng release, kiểm thử decoder và logging leak |
| Tắt server nhưng process chưa thoát | EventLoopGroup hoặc tài nguyên ứng dụng chưa shutdown | Đảm bảo `shutdownGracefully()` trong đường đi thành công và lỗi |
| Bật `SO_KEEPALIVE` nhưng không phát hiện ứng dụng treo kịp thời | Keepalive kernel không phải heartbeat nghiệp vụ | Thêm idle/heartbeat với timeout phù hợp |

## 12. Tình huống thiết kế và câu hỏi tự kiểm tra

**Tình huống:** server Netty cho 8.000 thiết bị IoT truyền các frame nhị phân. Mỗi frame có tiền tố độ dài 4 byte; cần xác thực qua TLS, phản hồi ACK sau khi ghi dữ liệu thành công vào storage, và hệ thống phải chịu được client nhận chậm.

Một cấu hình có thể bắt đầu bằng `ServerBootstrap` với boss group nhận kết nối, worker group đọc/ghi, `NioServerSocketChannel` hoặc transport tương thích, backlog được đo đạc và các `childOption` phù hợp. Trong `childHandler`, pipeline có `SslHandler`, `LengthFieldBasedFrameDecoder` (giới hạn frame), codec, auth và business handler. Ứng dụng tách truy vấn storage khỏi EventLoop, chỉ gửi ACK sau khi storage xác nhận theo hợp đồng, kiểm soát request in-flight và dừng producer khi child không writable. Quá trình shutdown cần ngừng accept, drain công việc và đóng child trước khi giải phóng group.

**Tự kiểm tra:**

1. *`childOption(TCP_NODELAY, true)` được áp dụng cho listening channel?* Không. Nó cấu hình cho các **child TCP channel** được accept.
2. *`handler(new MyBusinessHandler())` có bảo đảm mọi client đều đi qua business handler không?* Không. Với server TCP, business handler cho từng client phải nằm trong **`childHandler`**.
3. *`bind().sync()` thành công nghĩa là user đã đăng nhập hoặc TLS handshake xong?* Không. Nó chỉ xác nhận thao tác bind của listening channel thành công.
4. *Một child channel có nhất thiết sở hữu một thread riêng?* Không. Nhiều child có thể chia sẻ một worker EventLoop.
5. *`SO_BACKLOG = 256` có giới hạn tối đa 256 client đang hoạt động?* Không. Đây là tham số liên quan đến hàng đợi kết nối chờ accept, không phải quota active connections.
6. *Bật watermark có tự động dừng mọi producer tạo response?* Không. Ứng dụng phải triển khai chính sách backpressure.
7. *Có thể đợi `bind().sync()` trong `channelRead0()`?* Không nên. Đợi/block trong EventLoop có thể làm nghẽn toàn bộ các channel thuộc EventLoop đó.

**Ghi nhớ:** Khi cấu hình `ServerBootstrap`, hãy đặt đúng **group, channel, parent option, child option và child pipeline**; chỉ xác nhận server sẵn sàng sau khi `bind` thành công; quản lý vòng đời và giải phóng EventLoopGroup. Netty giúp phần hạ tầng bất đồng bộ; ứng dụng vẫn chịu trách nhiệm về giao thức, bảo mật, resource limits, xử lý nghiệp vụ và quan sát hệ thống.
