# Fallback sang transport khác và kiểm chứng hành vi

## 1. Vấn đề: chạy được khi native transport không khả dụng

Netty hỗ trợ nhiều cách triển khai hoạt động I/O. Một TCP server có thể sử dụng **Java NIO** để chạy đa nền tảng; trên hệ điều hành tương ứng, Netty còn cung cấp các **native transport** như **epoll** (Linux) hoặc **kqueue** (macOS/BSD được hỗ trợ). Native transport có thể cung cấp tùy chọn hoặc đặc tính hiệu năng hữu ích, nhưng việc có thể tải và sử dụng nó còn phụ thuộc hệ điều hành, kiến trúc CPU, dependency, thư viện native và môi trường triển khai.

**Fallback transport** là cơ chế lựa chọn một transport khác khi transport ưu tiên không đáp ứng điều kiện sử dụng. Ví dụ:

> Dịch vụ ưu tiên epoll trên Linux; nếu native epoll không khả dụng khi khởi động, chọn Netty NIO để vẫn phục vụ kết nối TCP theo cùng một giao thức ứng dụng.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, bài toán này liên quan trực tiếp tới việc xây dựng client/server bất đồng bộ, lựa chọn `EventLoopGroup`, `Channel`, pipeline, codec, TCP/UDP, `ByteBuf`, backpressure, TLS và kiểm thử `EmbeddedChannel`. Mục tiêu là hiểu **những thành phần cần thay đồng bộ khi đổi transport** và **chứng minh hành vi ứng dụng vẫn đúng**, thay vì chỉ nhìn thấy dòng log “đã fallback”.

Cần phân biệt ba khái niệm:

- **Fallback giữa các Netty transport tương thích:** thay `EpollEventLoopGroup` + `EpollServerSocketChannel` bằng `NioEventLoopGroup` + `NioServerSocketChannel` để vẫn phục vụ **TCP**.
- **Đổi giao thức truyền tải:** chuyển từ **TCP sang UDP** là đổi semantics của giao tiếp. UDP không có byte stream đáng tin cậy và kết nối TCP; cần thay thiết kế ứng dụng, không thể coi là fallback trong suốt.
- **Failover dịch vụ hoặc kết nối:** đổi server đích, mở lại kết nối, khôi phục phiên hay phát lại request là bài toán cấp ứng dụng/hệ thống. Chỉ chọn transport ở lúc khởi động **không** tự cung cấp cơ chế failover đó.

## 2. Các Netty transport được so sánh

| Netty transport | Môi trường thường dùng | EventLoopGroup | TCP server channel | TCP client/accepted channel |
| --- | --- | --- | --- | --- |
| Java NIO | Đa nền tảng có Java NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| Native epoll | Linux với native dependency tương thích | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| Native kqueue | macOS/BSD được Netty hỗ trợ, có native dependency | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

Đối với UDP, các channel tương ứng thường là `NioDatagramChannel`, `EpollDatagramChannel` và `KQueueDatagramChannel`. Không được đưa các channel TCP vào bootstrap UDP chỉ vì cả hai đều triển khai Netty `Channel`.

### Tại sao NIO là lựa chọn fallback hợp lý?

Netty NIO dùng API Java NIO nền tảng, được triển khai rộng và phù hợp để cung cấp khả năng hoạt động đa nền tảng. Khi native transport không thể tải hoặc không được hỗ trợ trên môi trường chạy, **NIO thường là lựa chọn dự phòng thực tế** cho cùng loại giao tiếp TCP/UDP.

Tuy nhiên, không nên suy ra rằng NIO có hiệu năng hoặc đầy đủ mọi **native-only feature** giống epoll/kqueue. Những tùy chọn như một số socket option riêng của kernel, Unix domain socket hoặc chế độ đặc thù phải được đánh giá riêng; fallback có thể cần vô hiệu hóa một tính năng tùy chọn, hoặc **từ chối khởi động** nếu tính năng đó là yêu cầu bắt buộc.

**Netty EventLoop và transport không phải cùng một thứ:** `EventLoop` là mô hình thực thi sự kiện; epoll, kqueue và NIO là các cơ chế/triển khai I/O được Netty sử dụng. Handler nghiệp vụ thường không cần biết socket dùng epoll hay NIO, nhưng cấu hình `EventLoopGroup` và lớp `Channel` phải tương thích.

## 3. Xác định thế nào là “không khả dụng”

Trong Netty 4.x, các native transport có các hàm kiểm tra:

~~~java
boolean linuxNativeReady = Epoll.isAvailable();
boolean bsdNativeReady   = KQueue.isAvailable();
~~~

Khi thư viện Java tương ứng có mặt, `Epoll.unavailabilityCause()` và `KQueue.unavailabilityCause()` hỗ trợ chẩn đoán lý do không dùng được native transport.

Các tình huống điển hình gồm:

- Chạy một native transport trên hệ điều hành không được hỗ trợ.
- Thiếu artifact thư viện native phù hợp hệ điều hành và kiến trúc CPU.
- Native library không tải được do phiên bản hoặc môi trường chạy không tương thích.
- Thư viện bị hạn chế bởi cách đóng gói, quyền hoặc chính sách triển khai.

**Hai mức thiếu dependency phải được phân biệt:**

1. **Có lớp Java của native transport nhưng không tải được native library:** lời gọi `isAvailable()` thường trả về `false`, và ứng dụng có thể chọn NIO.
2. **Thiếu cả lớp Java như `io.netty.channel.epoll.Epoll` khỏi runtime classpath:** code tham chiếu trực tiếp tới lớp đó có thể gặp `NoClassDefFoundError`. Đoạn ví dụ dùng import trực tiếp bên dưới **giả định đã đóng gói các lớp Java native transport cần tham chiếu**. Với một bản phân phối hoàn toàn không có các module đó, cần bố trí provider/adapter tùy chọn hoặc thiết kế nạp lớp an toàn, thay vì trông đợi `isAvailable()` xử lý việc thiếu class.

Đặc biệt, classifier của artifact native có thể khác nhau giữa Linux x86-64, Linux ARM64 hoặc các nền tảng được hỗ trợ. Cần chọn dependency đúng với **phiên bản Netty và môi trường chạy thực tế**, bảo đảm các module Netty thống nhất phiên bản.

### Không gộp mọi lỗi startup thành “transport không khả dụng”

Lỗi `bind()` do cổng đã bị chiếm, địa chỉ không hợp lệ hoặc quyền hệ thống **không chứng minh epoll bị lỗi**. Nếu tự động thử NIO sau bất kỳ `BindException` nào, tiến trình thường sẽ lại thất bại trên cùng địa chỉ/cổng, nhưng log che khuất nguyên nhân thật.

Vì vậy nên tách riêng:

- **Quyết định khả dụng của transport** trước khi tạo server.
- **Khởi tạo các event loop/channel và bind.**
- **Lỗi cấu hình, quyền, cổng, TLS, nghiệp vụ** — xử lý theo chính nguyên nhân của chúng.

Không nên dùng `catch (Throwable) { fallbackToNio(); }` không phân loại: nó có thể nuốt lỗi logic, lỗi thiếu bộ nhớ hoặc tình trạng startup không an toàn.

## 4. Quy trình chọn transport khi khởi động

Một chiến lược đơn giản cho TCP server là ưu tiên native transport nếu khả dụng, sau đó chọn NIO:

~~~text
Khởi động ứng dụng
        |
        v
Xác định nhu cầu: TCP, các tùy chọn bắt buộc, TLS, framing
        |
        v
Native epoll khả dụng? ---- Có ---> chọn EPOLL (Linux phù hợp)
        |
       Không
        |
        v
Native kqueue khả dụng? --- Có ---> chọn KQUEUE (hệ điều hành phù hợp)
        |
       Không
        |
        v
Chọn NIO
        |
        v
Tạo EventLoopGroup + ServerChannel **cùng loại transport**
        |
        v
Gắn child pipeline (framing, codec, nghiệp vụ, TLS nếu có)
        |
        v
bind(host, port) / chờ kết quả future
        |
   +----+---------------------+
   |                          |
Thành công                 Thất bại
   |                          |
Phục vụ                    Phân loại lỗi, dọn resource
   |
Log transport đã chọn + kiểm thử hành vi
~~~

Trên một host Linux thông thường, kqueue sẽ không khả dụng; trên host macOS thông thường, epoll sẽ không khả dụng. Hai nhánh native trong sơ đồ chủ yếu giúp một codebase chạy trên nhiều nền tảng.

### Ba quy tắc chọn cấu hình

1. **Chọn transport trước, sau đó tạo đúng group và channel.** Không ghép `NioServerSocketChannel` với `EpollEventLoopGroup` hoặc `EpollServerSocketChannel` với `NioEventLoopGroup`.
2. **Giữ pipeline ứng dụng giống nhau** nếu các transport cung cấp cùng luồng TCP. Một `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` phải hoạt động tương đương trên chuỗi byte.
3. **Phân tách socket option phổ thông với option riêng của native transport.** Chỉ cấu hình option native khi lựa chọn thật sự là native và đã xác minh hỗ trợ.

Các group được tạo thường sống suốt vòng đời server. Không nên tạo một `EventLoopGroup` mới cho mỗi connection.

## 5. Ví dụ Netty 4.x: tự chọn epoll, kqueue hoặc NIO

Ví dụ dưới đây là một TCP server theo dòng: gửi `PING\n` sẽ nhận `PONG\n`. Nó chọn transport khi khởi động, tạo **đúng cặp EventLoopGroup và ServerChannel** rồi gắn chung pipeline.

**Điều kiện chạy:** mã nguồn được biên dịch với các lớp Java của epoll và kqueue cùng Netty 4.x; khi muốn dùng native transport, cần đóng gói đúng thư viện native tương thích. Nếu dự án chỉ bao gồm Netty NIO mà không có các lớp epoll/kqueue, hãy dùng cấu hình NIO thuần hoặc tách native provider thành module tùy chọn. Ví dụ không dùng logic phản chiếu để xử lý trường hợp class vắng mặt.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class TransportFallbackServer {

    enum TransportKind { EPOLL, KQUEUE, NIO }

    static TransportKind chooseTransport() {
        if (Epoll.isAvailable()) {
            return TransportKind.EPOLL;
        }
        if (KQueue.isAvailable()) {
            return TransportKind.KQUEUE;
        }
        return TransportKind.NIO;
    }

    static EventLoopGroup newGroup(TransportKind kind, int threads) {
        switch (kind) {
            case EPOLL:
                return new EpollEventLoopGroup(threads);
            case KQUEUE:
                return new KQueueEventLoopGroup(threads);
            case NIO:
                return new NioEventLoopGroup(threads);
            default:
                throw new IllegalArgumentException("Unknown transport");
        }
    }

    static Class<? extends ServerChannel> serverChannelClass(
            TransportKind kind) {
        switch (kind) {
            case EPOLL:
                return EpollServerSocketChannel.class;
            case KQUEUE:
                return KQueueServerSocketChannel.class;
            case NIO:
                return NioServerSocketChannel.class;
            default:
                throw new IllegalArgumentException("Unknown transport");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        TransportKind selected = chooseTransport();
        System.out.println("Selected transport: " + selected);

        EventLoopGroup boss = null;
        EventLoopGroup workers = null;

        try {
            boss = newGroup(selected, 1);
            workers = newGroup(selected, 0); // 0: số thread mặc định của Netty.

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(serverChannelClass(selected))
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String message) {
                                        String reply = "PING".equals(message)
                                            ? "PONG\n" : "UNKNOWN\n";
                                        ctx.writeAndFlush(reply)
                                            .addListener(
                                                ChannelFutureListener
                                                    .CLOSE_ON_FAILURE);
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

            // Được chờ sync() tại thread main, không ở I/O handler.
            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening: " + server.localAddress());
            server.closeFuture().sync();
        } finally {
            if (workers != null) {
                workers.shutdownGracefully().sync();
            }
            if (boss != null) {
                boss.shutdownGracefully().sync();
            }
        }
    }
}
~~~

### Vì sao cấu trúc này fallback được?

- `chooseTransport()` quyết định **một** loại transport nhất quán cho server.
- `newGroup()` và `serverChannelClass()` được chọn theo cùng `TransportKind`, tránh ghép sai group/channel.
- `ChannelInitializer<SocketChannel>` làm việc với abstraction TCP socket channel: accepted `NioSocketChannel`, `EpollSocketChannel` hoặc `KQueueSocketChannel` đều đi qua pipeline có cùng decoder/handler.
- `LineBasedFrameDecoder` không giả định mỗi lần đọc socket là một message. Dù Netty chia byte thành các `ByteBuf` khác nhau ở mỗi transport, handler chỉ nhận message khi gặp dấu kết thúc dòng.
- `StringEncoder` được đặt phía trước business handler trong pipeline để outbound `ctx.writeAndFlush(String)` đi qua encoder đúng hướng.
- Nhóm boss/worker được shutdown sau khi server kết thúc, kể cả nếu bind gặp lỗi trong khối `try`.

**Giới hạn:** đây là ví dụ chọn transport *một lần tại startup*, chưa triển khai hot migration khi ứng dụng đang phục vụ, chưa có TLS, authentication, giới hạn request hay quan sát hiệu năng sản xuất. `bind(9000)` có thể thất bại do cổng bận; đó không phải tín hiệu để tự động thử lại NIO.

### Kiểm tra nguyên nhân native không khả dụng

Có thể thêm log chẩn đoán vào bước chọn transport:

~~~java
if (!Epoll.isAvailable()) {
    System.out.println("epoll unavailable: " + Epoll.unavailabilityCause());
}
if (!KQueue.isAvailable()) {
    System.out.println("kqueue unavailable: " + KQueue.unavailabilityCause());
}
~~~

Cần thực hiện khi các **lớp Java native transport có mặt**. Log chỉ nên phục vụ chẩn đoán; không mặc định coi việc kqueue unavailable trên Linux là một sự cố.

## 6. Fallback khi khởi động và thay transport khi đang chạy là hai bài toán khác nhau

### 6.1. Startup fallback

Có thể quyết định dùng NIO **trước khi mở server socket** nếu native transport không khả dụng. Lúc này, chưa có client connection và không cần di chuyển state của kết nối.

Nếu một native transport thông báo available nhưng việc khởi tạo resource native đặc thù thực sự thất bại, hệ thống có thể có **quy trình retry có phân loại**:

1. Ghi rõ transport ưu tiên và nguyên nhân không dùng được.
2. Dừng những group/channel đã được tạo, giải phóng tài nguyên.
3. Xác nhận lỗi đủ điều kiện fallback và các yêu cầu chức năng vẫn được đáp ứng.
4. Dựng **một bộ group/channel mới tương thích** với transport dự phòng.
5. Thực hiện bind mới và xác minh, nếu lỗi vẫn tồn tại thì báo startup thất bại.

Không dùng retry vô hạn. Lỗi do cổng bận, cấu hình TLS sai hoặc giao thức không tương thích không nên bị che bằng việc đổi transport.

### 6.2. Runtime transport failure

Một `NioSocketChannel` đang có TCP connection không thể đơn giản biến thành `EpollSocketChannel` bằng cách đổi trường cấu hình trên `ServerBootstrap`. `Bootstrap` cấu hình việc tạo **channel mới**; nó không thay triển khai transport của những channel đang hoạt động.

Nếu cần chuyển một dịch vụ đang phục vụ từ epoll sang NIO:

- Có thể phải khởi tạo **listener mới** và đóng listener cũ theo quy trình triển khai; khả năng bind đồng thời cùng cổng tùy OS, socket options và kiến trúc triển khai.
- Các kết nối hiện hữu cần được xử lý đúng vòng đời: phục vụ đến khi kết thúc, đóng có kiểm soát hoặc yêu cầu client kết nối lại.
- Các request đã gửi nhưng chưa xác nhận nghiệp vụ cần chính sách retry, request ID và idempotency khi phù hợp.
- Kết nối TCP mới phải được tạo và handshake lại; với TLS, phiên bảo mật tương ứng cũng cần thiết lập theo cách được hệ thống hỗ trợ.

Fallback native sang NIO **không tự tái sử dụng TCP session, TLS state hoặc ByteBuf đang nằm trong pipeline cũ**. Muốn zero-downtime deployment hoặc failover dịch vụ cần thêm kiến trúc routing, load balancing và quản lý phiên, nằm ngoài việc chọn `EventLoopGroup`.

## 7. Hành vi nào cần giữ nguyên sau fallback?

Mục tiêu là **tính tương đương về hợp đồng giao thức ứng dụng**, không phải từng chi tiết nội bộ hoàn toàn trùng nhau.

| Nhóm hành vi | Cần kiểm chứng | Không nên giả định |
| --- | --- | --- |
| **Bind/connect** | Bind đúng địa chỉ/cổng, accept client, đóng/shutdown sạch | Cùng số thread hoặc cùng thứ tự timing event |
| **Framing TCP** | Byte chia nhỏ/gộp vẫn decode đúng message | Một `channelRead()` = một request |
| **Codec** | Encoding, chiều dài frame, endian, giới hạn kích thước giống nhau | Native transport tự sửa lỗi schema |
| **Inbound/outbound** | Thứ tự byte TCP, response đúng giao thức, exception hợp lý | Callback được gọi đúng một số lần giống hệt |
| **ByteBuf** | Ownership và release đúng; không rò rỉ/bị release sớm | Direct/heap allocation và số lần cấp phát giống nhau |
| **TLS** | Handshake và request/response qua kênh mã hóa vẫn hợp lệ | Native transport tự cấu hình TLS |
| **Backpressure** | Server kiểm soát queue khi client chậm, phản hồi hoặc giảm tải hợp lý | Watermark chuyển trạng thái tại cùng một thời điểm |
| **Socket options** | Option bắt buộc có sẵn hoặc startup từ chối rõ ràng | Native-only option luôn tồn tại trên NIO |
| **UDP nếu hỗ trợ** | Giữ ranh giới datagram, địa chỉ sender/recipient và quy tắc message | UDP đột nhiên có độ tin cậy/thứ tự như TCP |
| **Hiệu năng** | Đáp ứng SLA đã định nghĩa khi đo tải thực | NIO và epoll/kqueue có p99 latency giống nhau |

Netty có thể cho caller cùng một abstraction `Channel` nhưng những chi tiết kernel, thời điểm readiness, kích thước buffer và lịch flush có thể khác. Test bền vững nên tập trung vào **kết quả quan sát được và invariants**, không phụ thuộc số lần `channelRead` hay độ lớn `ByteBuf` từng lượt.

### Các bất biến tiêu biểu của một TCP protocol theo dòng

Giả sử protocol quy định mỗi request kết thúc bằng `\n`:

1. Với `PING\n`, server trả đúng `PONG\n`.
2. Với dữ liệu đến thành `PI` rồi `NG\n`, server chỉ xử lý một message hoàn chỉnh.
3. Với hai dòng trong một lần gửi, server xử lý hai message theo quy định.
4. Với frame dài hơn giới hạn, server không cấp phát/giữ dữ liệu vô hạn; có chính sách lỗi hoặc đóng kết nối.
5. Khi client đóng kết nối, handler được giải phóng resource đúng và server tiếp tục phục vụ client khác.
6. Khi quá tải, queue, số request đồng thời và số lượng ByteBuf còn sống vẫn trong giới hạn thiết kế.

## 8. Phân tầng kiểm thử: unit pipeline, socket integration và tải thực

### 8.1. Unit test pipeline bằng EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm tra framing và handler mà không cần mạng thật. Vì không gắn với NIO/epoll/kqueue socket, test này giúp đảm bảo logic ứng dụng **không vô tình phụ thuộc transport**.

Ví dụ sau tái sử dụng `TransportFallbackServer` về ý tưởng handler `PING/PONG`, nhưng tự xây pipeline tương đương để kiểm tra:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TransportNeutralPipelineCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String message) {
                    ctx.writeAndFlush(
                        "PING".equals(message) ? "PONG\n" : "UNKNOWN\n");
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));
            if (ch.readOutbound() != null) {
                throw new AssertionError("Response before complete frame");
            }

            ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            if (response == null) {
                throw new AssertionError("Missing response");
            }
            try {
                String decoded =
                    response.toString(StandardCharsets.UTF_8);
                if (!"PONG\n".equals(decoded)) {
                    throw new AssertionError(decoded);
                }
                System.out.println("PASS: PING -> PONG");
            } finally {
                response.release();  // Test sở hữu outbound ByteBuf.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Bài test này chứng minh decoder có thể ghép hai phần dữ liệu do test đưa vào và encoder tạo phản hồi đúng. Nó **không chứng minh** `EpollEventLoopGroup` tải thành công, `bind()` hoạt động trên máy, TLS handshake đúng hay latency dưới tải đủ tốt.

### 8.2. Integration test với socket thật

Để xác minh transport thực tế, mỗi test phải **khởi động một server với transport cụ thể**, bind cổng, kết nối bằng socket thật, trao đổi dữ liệu và đóng tài nguyên.

Trong test, nên bind `127.0.0.1:0` để hệ điều hành chọn một cổng tạm, tránh tranh chấp cổng cố định:

~~~java
// Đoạn khung đặt trong integration test với ServerBootstrap
// được cấu hình theo transport đang kiểm tra.
Channel server = bootstrap.bind("127.0.0.1", 0).sync().channel();

try {
    int port = ((java.net.InetSocketAddress)
        server.localAddress()).getPort();

    try (java.net.Socket client = new java.net.Socket(
            "127.0.0.1", port)) {
        client.setSoTimeout(3000);

        java.io.OutputStream out = client.getOutputStream();
        out.write("PI".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();
        out.write("NG\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();

        java.io.BufferedReader reader = new java.io.BufferedReader(
            new java.io.InputStreamReader(
                client.getInputStream(),
                java.nio.charset.StandardCharsets.UTF_8));

        if (!"PONG".equals(reader.readLine())) {
            throw new AssertionError("Unexpected response");
        }
    }
} finally {
    server.close().sync();
    // Test còn phải shutdown EventLoopGroup do nó đã tạo.
}
~~~

**Lưu ý:** đây là đoạn code trong test, cần có biến `bootstrap` và quản lý `EventLoopGroup` tương ứng. Việc tách `"PI"` và `"NG\n"` thành hai lần ghi **không bảo đảm** phía server nhận thành hai lượt `channelRead`: TCP có quyền gộp hoặc chia byte. Kiểm tra chia frame một cách xác định dùng `EmbeddedChannel`; integration test xác nhận socket thật và protocol hoạt động.

Test bằng JDK `Socket` là một phép thử liên thông tốt: client không dùng cùng Netty transport, nhưng vẫn phải giao tiếp chính xác qua **giao thức TCP chuẩn**. Nếu cũng muốn xác minh Netty native client, tạo `Bootstrap` với **client EventLoopGroup và lớp client Channel cùng transport được chọn**, chẳng hạn `EpollSocketChannel` cùng `EpollEventLoopGroup`.

### 8.3. Test matrix theo môi trường

| Môi trường | Test lựa chọn transport | Kết quả mong đợi |
| --- | --- | --- |
| Máy chỉ triển khai NIO | Chạy bản phân phối/provider NIO | Server dùng `NioServerSocketChannel`, TCP request/response PASS |
| Linux có epoll tương thích | `Epoll.isAvailable() == true` | Chọn epoll; test TCP/TLS/backpressure với socket thật PASS |
| Linux thiếu native lib đúng classifier nhưng còn lớp Java | `Epoll.isAvailable() == false` | Chọn NIO; ghi rõ nguyên nhân; cùng protocol test PASS |
| macOS/BSD được Netty hỗ trợ với kqueue | `KQueue.isAvailable() == true` | Chọn kqueue; test TCP/TLS/backpressure PASS |
| Nền tảng không có epoll/kqueue | Cả hai không khả dụng | Chọn NIO nếu đáp ứng yêu cầu |
| Native feature bắt buộc nhưng NIO không hỗ trợ | Native unavailable | Startup báo lỗi có chủ đích; **không âm thầm bỏ yêu cầu** |

Bảng là **kế hoạch test**, không phải kết quả đã chạy. Trong CI, nếu native transport không có mặt, đánh dấu test native được **skip có lý do**; chỉ báo PASS cho những transport thực sự đã khởi tạo và chạy.

## 9. Kiểm chứng bằng những tình huống biên

Bộ kiểm thử chỉ gửi một chuỗi ngắn qua localhost chưa đủ. Nên bao phủ:

### 9.1. Framing và xử lý message

- Một frame chia thành nhiều lần nhận; nhiều frame đến cùng một lần nhận.
- Unicode/UTF-8 có ký tự nhiều byte bị chia ngang ranh giới `ByteBuf`.
- Frame ở đúng giới hạn và vượt giới hạn; dữ liệu không hợp lệ; client gửi tiền tố độ dài nhưng không gửi đủ payload.
- Nhiều kết nối đồng thời; lỗi trên một channel không khiến mọi channel bị đóng.

### 9.2. Vòng đời kết nối

- Bind thất bại do cổng đã bị sử dụng: báo lỗi chính xác, đóng group, không retry vô hạn.
- Client đóng kết nối bình thường; client đóng khi server đang ghi.
- Socket timeout, idle timeout, TLS handshake thất bại và xử lý `exceptionCaught`.
- Shutdown đang có kết nối; kiểm tra không còn worker group, channel hoặc buffer tồn đọng.

Tính năng **TCP half-closure** và một số socket option có thể khác giữa transport/configuration. Nếu ứng dụng cần half-close, phải bật và kiểm thử rõ ràng theo transport thay vì giả định callback giống hệt.

### 9.3. Bộ nhớ, TLS và luồng dữ liệu chậm

- `SimpleChannelInboundHandler<ByteBuf>` với `autoRelease=true` không được dùng buffer sau callback nếu chưa `retain()`.
- `ByteBuf` được chuyển sang worker bất đồng bộ phải bảo đảm ownership và `release()` cân bằng.
- `SslHandler` được gắn trước codec ứng dụng theo hướng inbound; xác minh handshake, request/response và policy chứng chỉ phù hợp.
- Client đọc rất chậm: đo write queue, `Channel.isWritable()`, `channelWritabilityChanged()` và phản ứng giảm tải.
- Handler không chạy JDBC đồng bộ, `Thread.sleep()` hoặc `Future.get()` kéo dài trên I/O EventLoop.

Fallback transport không khắc phục lỗi rò rỉ `ByteBuf`, callback chặn event loop hay thiếu cơ chế backpressure. Những lỗi này có thể lặp lại trên cả NIO và native transport.

## 10. Với UDP, điều gì được fallback và điều gì không?

Netty có các DatagramChannel tương ứng với NIO/native:

~~~text
UDP server (giữ nguyên giao thức datagram)
    |
    +-- Linux epoll khả dụng -> EpollDatagramChannel
    |
    +-- macOS/BSD kqueue phù hợp -> KQueueDatagramChannel
    |
    +-- còn lại -> NioDatagramChannel
~~~

Để fallback giữa các **UDP transport**, vẫn phải thay đúng cặp group/channel. Business handler có thể tiếp tục nhận `DatagramPacket` và giải mã `packet.content()` nếu giao thức ứng dụng không đổi. Test cần kiểm tra sender/recipient, ranh giới datagram, kích thước, lỗi và quy tắc retry của ứng dụng.

**Không thể thay thế** `NioDatagramChannel` bằng `NioSocketChannel` rồi kỳ vọng cùng message semantics:

- UDP không bảo đảm gói tới đích hay đến theo thứ tự.
- TCP là byte stream, cần framing; UDP là datagram, giữ ranh giới datagram ở API.
- Kết nối, xử lý lỗi, state theo peer và chính sách gửi/nhận khác nhau.

Nếu một sản phẩm cần chuyển giao thức từ TCP sang UDP khi mạng không cho TCP đi qua, đó là **thiết kế đa giao thức**: phải định nghĩa lại độ tin cậy, thứ tự, xác thực, framing, replay protection, timeout và kiểm thử liên thông. Không thể coi đó là thay đổi cấu hình Netty đơn thuần.

## 11. Socket options, TLS và năng lực có điều kiện

Một native transport có thể hỗ trợ các tùy chọn chỉ có trên kernel của nền tảng đó. Thiết kế cấu hình nên phân loại:

- **Bắt buộc:** nếu thiếu, **fail fast** với thông báo rõ ràng vì giao thức hoặc SLA không còn được đáp ứng.
- **Tùy chọn:** khi fallback, vô hiệu hóa hoặc thay bằng cơ chế tương đương nếu đã kiểm chứng.
- **Chung giữa các transport:** đặt trên bootstrap/channel tương ứng, kiểm tra kết quả theo điều kiện môi trường.

Ví dụ, một số tính năng riêng của epoll được thể hiện qua các `EpollChannelOption` thay vì `ChannelOption` chung. Không đưa chúng vô điều kiện vào đường khởi tạo NIO và mong Netty tự mô phỏng tính năng đó.

**TLS không phụ thuộc vào lựa chọn NIO/epoll/kqueue ở mức quy tắc ứng dụng.** Pipeline có thể dùng `SslHandler` trên các TCP channel phù hợp, nhưng vẫn phải kiểm tra chứng chỉ, trust, server name, phiên bản/cipher policy và handshake ở **cả** native lẫn fallback. Nếu một môi trường hỗ trợ tính năng TLS hoặc offload đặc thù, không mặc định transport khác có cùng đường tối ưu.

## 12. Quan sát để biết fallback có hoạt động thật

Mỗi lần server khởi động, ghi nhận tối thiểu:

1. Transport được **yêu cầu** (ưu tiên) và transport thực tế được **chọn**.
2. Hệ điều hành, kiến trúc runtime và thông tin Netty hữu ích khi chẩn đoán tương thích.
3. Trạng thái `isAvailable()` và `unavailabilityCause()` với native module có mặt.
4. Lớp server `Channel` / `EventLoopGroup` thực tế; địa chỉ/cổng bind thành công.
5. Các tính năng native-only bị vô hiệu hóa và lý do.
6. Kết quả startup và metric: kết nối, error, queue, event-loop delay, CPU, direct memory, throughput và p95/p99 latency.

Đặc biệt, log `Selected transport: NIO` mới chứng minh **quyết định chọn NIO**, chưa chứng minh NIO đã bind thành công hay xử lý request đúng. Cần theo dõi kết quả `bindFuture` và test nghiệp vụ qua TCP/UDP thật.

### So sánh hiệu năng đúng cách

Không kết luận “epoll nhanh hơn NIO trong mọi trường hợp”. Benchmark nên giữ ổn định:

- Cùng machine/OS/CPU, JVM, Netty version, thông số buffer và TLS.
- Cùng codec, payload size, số kết nối, mức đồng thời, mô hình request/response.
- Cùng cách đo CPU, memory/direct memory, GC, p50/p95/p99, throughput và packet loss/timeout.
- Có warm-up hợp lý, lặp lại nhiều lần và xác định tải bão hòa.

Nếu NIO cho hành vi đúng nhưng SLA thấp hơn, vẫn cần xử lý năng lực triển khai, đo đạc và yêu cầu vận hành. “Có fallback” không đồng nghĩa “mất native mà không ảnh hưởng performance”.

## 13. Các lỗi thiết kế dễ mắc

| Cách làm sai | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn `EpollServerSocketChannel` nhưng tạo `NioEventLoopGroup` | Channel và event loop không tương thích | Chọn cả group/channel theo một transport |
| Gọi `Epoll.isAvailable()` nhưng lớp `Epoll` không có trên runtime classpath | Có thể gặp `NoClassDefFoundError` trước khi kiểm tra được | Đóng gói lớp Java đầy đủ hoặc dùng provider tùy chọn/NIO-only |
| Bất kỳ lỗi `bind()` nào cũng fallback sang NIO | Che lỗi cổng bận/quyền/cấu hình | Phân loại lỗi, chỉ fallback lỗi native thực sự |
| Tắt option bắt buộc để server “vẫn lên” | Vi phạm yêu cầu chức năng/bảo mật | Fail fast với thông báo rõ |
| Đổi class Channel trên listener đang phục vụ | Không chuyển được kết nối TCP hiện tại | Tạo listener mới và xử lý reconnect/draining |
| Chỉ chạy `EmbeddedChannel` test | Không biết native module có tải/bind được không | Thêm integration test với socket thật theo transport |
| So sánh số `channelRead` trên NIO và epoll | Test giòn vì cách phân chia sự kiện I/O khác nhau | Kiểm tra message và invariants của protocol |
| Cho rằng TCP có thể fallback trong suốt sang UDP | Mất thứ tự, độ tin cậy và framing | Xây thiết kế đa giao thức nếu thật sự cần |
| Fallback nhưng vẫn giữ code handler blocking | EventLoop vẫn bị chặn | Tách blocking work và giới hạn queue |
| Không kiểm tra release của `ByteBuf` | Leak hoặc use-after-release trên mọi transport | Test ownership, cân bằng retain/release |

## 14. Bài tập tình huống

**Tình huống 1.** Một dịch vụ Netty chạy trên Linux. Bản build có lớp Java epoll, nhưng thiếu native library phù hợp nên `Epoll.isAvailable() == false`. Dịch vụ chỉ dùng TCP, codec và socket option chung.

**Hướng xử lý:** chọn `NioEventLoopGroup` + `NioServerSocketChannel`, ghi lại nguyên nhân thiếu native library, bind và chạy TCP integration test. Không có lý do đổi giao thức nghiệp vụ.

**Tình huống 2.** Dịch vụ dùng epoll nhưng cổng `9000` đã có tiến trình khác giữ. Có nên retry với NIO?

**Không.** Đây là lỗi địa chỉ/cổng bind. NIO trên cùng cổng cũng có thể thất bại; cần xử lý nguyên nhân cổng bận, không che lỗi dưới nhãn fallback.

**Tình huống 3.** Test `EmbeddedChannel` cho thấy decoder đúng ở mọi máy. Có thể tuyên bố “kqueue fallback đã PASS trên macOS” chưa?

**Chưa.** Unit test pipeline độc lập với transport, cần xác nhận kqueue thật sự available, khởi tạo được group/channel và hoàn thành giao tiếp qua socket, sau đó kiểm tra đóng và dọn tài nguyên.

**Tình huống 4.** Sau khi fallback sang NIO, handler xử lý `PING\n` đúng nhưng p99 latency tăng khi 20.000 kết nối đồng thời.

**Hướng xử lý:** tính đúng đắn giao thức đã đạt nhưng yêu cầu hiệu năng cần đo thêm. Kiểm tra số thread, event-loop delay, TLS, buffer, client chậm, memory và service dependency. Không suy ra nguyên nhân chỉ từ tên transport.

**Tình huống 5.** Một TCP connection đang chạy trên epoll. Người vận hành muốn “đổi nóng” sang NIO và giữ nguyên kết nối.

**Không thể** chỉ thay lớp channel hay `EventLoopGroup` để chuyển socket hiện hữu. Cần thiết kế vòng đời listener, đóng hoặc drain connection, client reconnect, bảo toàn state và retry/idempotency ở tầng ứng dụng nếu cần.

**Tình huống 6.** Ứng dụng đang dùng `EpollDatagramChannel`, fallback sang `NioDatagramChannel`. Có cần thay UDP message schema không?

**Thông thường không**, nếu cả hai transport hỗ trợ các tính năng UDP cần thiết. Vẫn cần test datagram, địa chỉ sender/recipient, kích thước và xử lý lỗi. Điều này **khác** với thay UDP thành TCP.

## 15. Checklist trước khi công bố hỗ trợ fallback

- [ ] Đã định nghĩa fallback **giữa transport của cùng giao thức** hay chuyển cả giao thức truyền tải.
- [ ] Đã khai báo rõ transport ưu tiên, transport dự phòng, điều kiện lựa chọn và tính năng bắt buộc.
- [ ] Đã đóng gói đúng Java classes/native libraries; có log lý do unavailable.
- [ ] `EventLoopGroup` và `Channel` luôn cùng họ transport.
- [ ] Bind/connect có kiểm tra `ChannelFuture`; resource được dọn khi startup thất bại.
- [ ] Codec, TLS, ownership `ByteBuf` và backpressure đã được kiểm thử.
- [ ] Unit test `EmbeddedChannel` PASS cho logic framing/handler.
- [ ] Integration test với socket thật PASS cho từng transport thực sự available.
- [ ] Native transport không available được ghi là skipped/đã fallback, không báo sai thành test native PASS.
- [ ] Có số liệu tải/latency phù hợp SLA và kế hoạch khôi phục các connection khi triển khai lại.

**Điểm cần nhớ:** fallback Netty thành công đòi hỏi **chọn đúng transport, dựng đúng EventLoopGroup + Channel, giữ nguyên hợp đồng ứng dụng và xác minh bằng I/O thật**. NIO là phương án dự phòng hữu ích cho epoll/kqueue khi đáp ứng các yêu cầu cần thiết, nhưng việc đổi transport không tự chuyển TCP connection đang mở, không đổi semantics TCP/UDP và không thay thế kiểm thử TLS, framing, backpressure hay quản lý `ByteBuf`.
