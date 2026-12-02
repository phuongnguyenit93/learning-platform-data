# TCP socket, datagram socket và Unix domain socket

Netty giúp xây dựng ứng dụng mạng bất đồng bộ, nhưng trước khi chọn `Channel` và `EventLoopGroup`, ta phải biết **socket đang giao tiếp theo mô hình nào**. TCP cung cấp một **dòng byte có kết nối**, UDP truyền **từng datagram độc lập**, còn Unix domain socket dùng địa chỉ cục bộ của hệ điều hành để các tiến trình trên cùng máy giao tiếp. Những khác biệt này quyết định cách khởi tạo server/client, kiểu thông điệp được nhận, cơ chế phân khung, độ tin cậy và cách triển khai.

Bài thuộc chương **Transport** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Trọng tâm là đọc đúng các kiểu socket, ánh xạ chúng vào Netty, kết hợp `ChannelPipeline`, codec, `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel`; đồng thời giữ các callback I/O ngắn để không chặn event loop.

## 1. Mục tiêu và thuật ngữ nền tảng

Sau bài học, bạn có thể:

1. Phân biệt **giao thức truyền tải** với **họ địa chỉ socket** và không nhầm Unix domain socket với một giao thức IP thứ ba.
2. Giải thích TCP là dòng byte, UDP giữ ranh giới datagram và Unix domain socket thường phục vụ IPC trên cùng máy.
3. Chọn đúng `Bootstrap`/`ServerBootstrap`, `Channel`, `SocketAddress` và `EventLoopGroup` cho từng trường hợp.
4. Viết TCP echo theo dòng, UDP echo theo datagram và Unix domain stream echo trên Linux với Netty.
5. Mô tả các lỗi dễ gặp: “một lần read = một request”, UDP không nhận hồi đáp, pathname Unix socket bị chiếm, nhầm ownership `ByteBuf`, và thiếu backpressure.
6. Chọn phương án giao tiếp theo yêu cầu thực tế: kết nối qua mạng, thông điệp độc lập hay IPC cùng host.

**Khái niệm cơ bản:**

- **Socket** là endpoint I/O do hệ điều hành cung cấp. Trong Netty, endpoint được trừu tượng hóa bằng một `Channel`.
- **Address family** xác định cách biểu diễn địa chỉ: `AF_INET`/`AF_INET6` cho địa chỉ IP; `AF_UNIX` cho địa chỉ cục bộ Unix.
- **Socket type** cho biết cách chuyển dữ liệu: `SOCK_STREAM` là dòng byte, `SOCK_DGRAM` là datagram; kiểu khác có thể tồn tại tùy hệ điều hành.
- **Transport implementation** là lớp hiện thực I/O: Java NIO, native Linux epoll, BSD/macOS kqueue... Đây là lựa chọn implementation của Netty, không đồng nghĩa với TCP/UDP.

Điểm đáng nhớ: **TCP và UDP là giao thức truyền tải trên IP**, trong khi **Unix domain socket thuộc họ địa chỉ cục bộ**. Unix domain cũng có thể có loại stream hoặc datagram; ở Netty, mức hỗ trợ mỗi biến thể phụ thuộc transport và phiên bản.

## 2. Bảng so sánh ba hình thức giao tiếp

| Tiêu chí | TCP socket | UDP datagram socket | Unix domain socket dạng stream |
| --- | --- | --- | --- |
| Họ địa chỉ thường gặp | IPv4/IPv6 | IPv4/IPv6 | Unix domain (`AF_UNIX`) |
| Địa chỉ | IP/hostname + port | IP/hostname + port | Đường dẫn socket, ví dụ `/run/app/worker.sock` |
| Kiểu dữ liệu | **Dòng byte** | **Datagram** giữ ranh giới gói | **Dòng byte** nếu dùng stream |
| Bước kết nối | Có handshake TCP trước khi truyền dữ liệu | Không cần handshake UDP | Có thao tác connect/accept cho stream cục bộ |
| Độ tin cậy transport | Truyền byte đúng thứ tự trong phạm vi kết nối hoạt động; lỗi kết nối vẫn có thể xảy ra | Không bảo đảm giao hàng, thứ tự hay tránh trùng lặp | Stream cục bộ có thứ tự; ứng dụng vẫn phải xử lý lỗi/đóng |
| Ranh giới request | **Tự thiết kế framing** | Thường mỗi datagram là một đơn vị đóng gói | **Tự thiết kế framing** với stream |
| Phạm vi | Qua mạng IP, tùy routing/firewall | Qua mạng IP, tùy routing/firewall | Thông thường giữa tiến trình trên cùng host/kernel |
| Mục tiêu điển hình | API nhị phân, chat, RPC, đường kết nối dài | Telemetry, game realtime, khám phá dịch vụ, DNS | IPC service nội bộ, sidecar, daemon cục bộ |
| Thách thức thường gặp | Framing, half-close, timeout, client chậm | Mất gói, trùng, đảo thứ tự, MTU, xác thực nguồn | Quyền filesystem, pathname tồn tại, hạn chế platform/namespace |

Bảng nói về **UDS dạng stream**, vì đó là biến thể được so sánh trực tiếp với TCP trong ví dụ Netty. UDS dạng datagram cũng tồn tại ở hệ điều hành và có hỗ trợ ở một số native transport/phiên bản Netty; không nên suy ra mọi Channel UDS đều nhận `DatagramPacket` hay mọi platform đều hỗ trợ như nhau.

Một ví dụ chọn phương án: service A gọi service B **qua các máy khác nhau** và cần stream có thứ tự thì thường chọn TCP; cảm biến gửi **các sample độc lập** chấp nhận mất dữ liệu thì có thể dùng UDP; tiến trình API và worker chạy **trên cùng máy** cần kênh IPC riêng thì Unix domain stream đáng cân nhắc.

## 3. Đường đi dữ liệu và những chỗ khác nhau

~~~mermaid
flowchart TB
    subgraph TCP["TCP: connection + byte stream"]
      T0["TCP client"] --> T1["TCP connect / accept"]
      T1 --> T2["Accepted SocketChannel"]
      T2 --> T3["ByteBuf"]
      T3 --> T4["Frame decoder"]
      T4 --> T5["Business handler"]
    end
    subgraph UDP["UDP: individual datagram"]
      U0["UDP sender"] --> U1["DatagramChannel bind"]
      U1 --> U2["DatagramPacket<br/>payload + sender"]
      U2 --> U3["Validation / business handler"]
    end
    subgraph UDS["Unix domain stream: local IPC"]
      D0["Local process"] --> D1["DomainSocketAddress pathname"]
      D1 --> D2["Accepted DomainSocketChannel"]
      D2 --> D3["ByteBuf"]
      D3 --> D4["Frame decoder"]
      D4 --> D5["Business handler"]
    end
~~~

**Đọc sơ đồ:**

- TCP server có **server Channel nhận kết nối** rồi **child Channel cho từng kết nối**. Byte của child Channel được đưa qua inbound pipeline.
- UDP server thường có **một datagram Channel đã bind** để nhận nhiều `DatagramPacket` từ nhiều nguồn. Không có bước accept tạo child TCP Channel cho từng client.
- Unix domain **stream** gần với TCP ở cách xử lý dòng byte và pipeline: cũng accept/connect, cũng cần framing, nhưng địa chỉ là pathname cục bộ, không phải IP:port.

Cả ba đều có thể chạy bất đồng bộ trên EventLoop. Hãy nhớ `EventLoop` là mô hình lập lịch I/O; **một Channel không tương ứng với một thread riêng**, và mỗi handler trong pipeline cũng không tự tạo thread.

## 4. TCP socket: kết nối có trạng thái, dữ liệu là dòng byte

### 4.1. Những điều TCP bảo đảm và không bảo đảm

TCP ghép các byte gửi theo thứ tự thành một dòng ở phía nhận. Nó **không** giữ ranh giới giữa các lần gọi `write()`. Ví dụ client gửi hai message `"ONE\n"` và `"TWO\n"`:

~~~text
Gửi ở phía ứng dụng:
  write("ONE\n")
  write("TWO\n")

Một số cách nhận hợp lệ:
  read #1: "O"       read #2: "NE\nTWO\n"
  read #1: "ONE\n"   read #2: "TWO\n"
  read #1: "ONE\nTWO\n"
~~~

Vì vậy parser không được dựa vào số lần `channelRead()`. Cần **framing**: theo newline, độ dài prefix, độ dài cố định hoặc định dạng giao thức quy định. Netty có `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` và các codec khác hỗ trợ.

TCP bảo đảm trật tự byte trên kết nối hoạt động, nhưng không làm ứng dụng tự biết **đối tác đã hoàn tất xử lý nghiệp vụ**. Future ghi thành công của Netty chỉ phản ánh kết quả thao tác ghi theo hợp đồng API; muốn xác nhận phía nhận đã xử lý phải có ACK/request ID nếu giao thức cần.

### 4.2. Ánh xạ sang Netty

| Vai trò | Netty class / API |
| --- | --- |
| TCP server | `ServerBootstrap` với `NioServerSocketChannel` |
| Mỗi TCP connection | `NioSocketChannel`, là child Channel của server |
| TCP client | `Bootstrap` với `NioSocketChannel` và `connect(InetSocketAddress)` |
| Luồng I/O | `NioEventLoopGroup` (boss và worker ở server) |
| Địa chỉ | `InetSocketAddress` |
| Nhận byte thô | `channelRead(ctx, ByteBuf)` sau khi transport đọc socket |
| Tách frame | Ví dụ `LineBasedFrameDecoder` |
| Chuyển byte thành chuỗi | `StringDecoder`, chiều trả về dùng `StringEncoder` |

Đoạn Java sau là **TCP line echo server** dùng các API Netty 4.x. Phần import và class đầy đủ để bạn đặt trong project đã cấu hình dependency Netty phù hợp.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class TcpLineEcho {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // Outbound String đi ngược qua StringEncoder.
                                    ctx.writeAndFlush(line + "\n");
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Ví dụ: production phải log có kiểm soát.
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel server = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync().channel(); // Chờ trên main, không phải I/O callback.
            System.out.println("TCP echo at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Thử bằng TCP client hỗ trợ dòng hoặc netcat nếu có: `nc 127.0.0.1 9000`, nhập `xin chao` rồi Enter. Server phản hồi `xin chao`. Nếu client gửi quá 1.024 byte mà chưa có newline, `LineBasedFrameDecoder` sẽ phát hiện frame quá dài theo chính sách của decoder; điều này giúp tránh giữ bộ đệm vô hạn.

**Điểm cần đọc kỹ:**

- `ServerBootstrap` cấu hình server Channel; `childHandler(...)` là pipeline của mỗi socket đã accept. Server Channel không đọc request nghiệp vụ trực tiếp.
- `StringDecoder` nhận frame hoàn chỉnh từ `LineBasedFrameDecoder`; handler nhận `String`, không phải mảnh TCP tùy ý.
- `ctx.writeAndFlush(line + "\n")` được gọi tại cuối pipeline, đi ngược qua `StringEncoder`. Ký tự newline ở phản hồi cần thiết nếu client cũng đọc theo dòng.
- `sync()` được dùng ở **main** để quản lý vòng đời demo. Không gọi `sync()`, `await()` hay `Thread.sleep()` trong callback của worker EventLoop.

## 5. UDP datagram socket: mỗi gói có địa chỉ nguồn và nội dung

UDP gửi và nhận **datagram**. Mỗi datagram có độ dài và ranh giới riêng ở API nhận, khác với TCP stream; tuy nhiên datagram có thể **mất**, **trùng**, **đến sai thứ tự** hoặc **bị loại/truncated** nếu vượt giới hạn xử lý/bộ đệm. Gửi thành công không cho biết phía đối tác có thực sự nhận gói.

UDP thường không cần handshake với peer. Gọi `connect()` trên một UDP socket (khi API/transport hỗ trợ) chủ yếu gắn địa chỉ peer mặc định và hạn chế nhận/gửi theo peer, **không biến UDP thành TCP** và không thêm bảo đảm giao hàng.

### 5.1. Ánh xạ sang Netty

| Vai trò | Netty class / API |
| --- | --- |
| UDP server/client | `Bootstrap` với `NioDatagramChannel` |
| Bind socket nhận | `bind(InetSocketAddress)` hoặc `bind(port)` |
| Đơn vị inbound/outbound | `DatagramPacket` chứa `ByteBuf` và thông tin địa chỉ |
| Địa chỉ phía gửi | `packet.sender()` |
| Địa chỉ phía nhận khi gửi | `new DatagramPacket(payload, recipient)` |
| Luồng I/O | `NioEventLoopGroup` |
| Giao thức tin cậy nếu cần | Tự bổ sung request ID, sequence, timeout, ACK/retry, idempotency... |

Khác TCP, một `NioDatagramChannel` không tạo child Channel riêng cho mỗi IP gửi gói. Nếu logic ứng dụng cần theo dõi phiên, bạn phải quản lý trạng thái theo địa chỉ/ID và giới hạn tài nguyên cho các phiên đó.

### 5.2. UDP echo server hoàn chỉnh

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class UdpEcho {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup();
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket packet) {
                        // Bản nhận tự giải phóng sau channelRead0().
                        // Chuyển thành String trong callback trước khi sử dụng.
                        String text = packet.content().toString(
                            StandardCharsets.UTF_8);

                        ByteBuf reply = Unpooled.copiedBuffer(
                            "echo:" + text, StandardCharsets.UTF_8);
                        // Bàn giao reply cho outbound DatagramPacket.
                        ctx.writeAndFlush(
                            new DatagramPacket(reply, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        // Một lỗi decoder hoặc handler phải được phân loại;
                        // ở demo này chỉ ghi thông tin tối thiểu.
                        cause.printStackTrace();
                    }
                });

            Channel socket = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9001))
                .sync().channel();
            System.out.println("UDP echo at 127.0.0.1:9001");
            socket.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

Với `packet.sender()`, server gửi phản hồi về đúng địa chỉ nguồn của datagram vừa nhận. `DatagramPacket` là `ByteBufHolder` có reference counting; `SimpleChannelInboundHandler<DatagramPacket>` mặc định tự release gói inbound sau `channelRead0()`. Không giữ `packet.content()` trong một task async sau callback nếu chưa chuyển giao ownership đúng cách. `reply` được cấp phát mới và chuyển cho outbound `DatagramPacket`; hãy để outbound pipeline/transport chịu trách nhiệm vòng đời sau khi giao quyền sở hữu.

Một đoạn gửi UDP ở client sau khi đã tạo và bind `NioDatagramChannel` (cần handler xử lý phản hồi nếu muốn đọc lại):

~~~java
ByteBuf body = Unpooled.copiedBuffer(
    "ping", StandardCharsets.UTF_8);
channel.writeAndFlush(new DatagramPacket(
    body, new InetSocketAddress("127.0.0.1", 9001)));
~~~

Để thử bằng công cụ CLI (nếu có), dùng chương trình UDP client hoặc `nc -u 127.0.0.1 9001`; hành vi flags của netcat khác nhau giữa các hệ điều hành. Đừng suy ra không có phản hồi nghĩa là `writeAndFlush` chắc chắn thất bại: UDP không có ACK ở tầng transport.

### 5.3. MTU, kích thước gói và rủi ro

IP packet đi qua các liên kết có **MTU**. Datagram UDP lớn có thể gặp phân mảnh IP, bị loại, hoặc cần cơ chế giảm kích thước; ứng dụng Internet thường nên giữ payload đủ nhỏ để hạn chế phân mảnh, tùy đường đi và giao thức. Không áp đặt một con số MTU duy nhất cho mọi mạng.

Thực hành an toàn: đặt giới hạn kích thước payload, kiểm tra phiên bản và trường dữ liệu, không tin địa chỉ nguồn như bằng chứng xác thực, giới hạn tốc độ gói và số trạng thái phiên lưu trong RAM. Nếu cần giao hàng chính xác, trật tự, chống gửi lại hoặc mã hóa, cần thiết kế lớp ứng dụng hoặc chọn transport/protocol đáp ứng yêu cầu đó.

**TLS cho TCP không đồng nghĩa TLS cho UDP**: không lắp trực tiếp `SslHandler` của TLS dạng stream vào `NioDatagramChannel` rồi coi đó là DTLS. UDP cần cơ chế bảo mật phù hợp như DTLS hay giao thức khác được triển khai riêng.

## 6. Unix domain socket: kênh cục bộ giữa các tiến trình

Unix domain socket dùng **địa chỉ cục bộ**, thường là một pathname như `/run/my-app/api.sock` hoặc `/tmp/demo.sock`. Với UDS stream, ứng dụng cũng gọi bind, accept/connect, đọc và ghi dòng byte như TCP, nhưng **không dùng IP và port**. Dữ liệu đi trong cơ chế IPC của kernel, không thể trực tiếp định tuyến sang máy khác bằng hostname.

Các lợi ích hay gặp: dễ tách socket quản trị khỏi cổng mạng public, tránh đi qua IP network stack cho giao tiếp nội bộ và có thể dùng quyền filesystem/đặc điểm của hệ điều hành để giới hạn truy cập. Tuy nhiên, **socket path không tự xác thực mọi caller**; vẫn phải thiết kế xác thực/phân quyền phù hợp với yêu cầu.

### 6.1. Phân biệt “Unix domain” và “native transport”

Trong Netty, **native epoll/kqueue** là implementation I/O theo hệ điều hành; **Unix domain socket** là một loại endpoint/địa chỉ. Chúng thường đi cùng nhau, nhưng không phải một khái niệm.

| Môi trường/nhóm API | Server Channel | Accepted/client Channel | Ghi chú |
| --- | --- | --- | --- |
| Linux native epoll | `EpollServerDomainSocketChannel` | `EpollDomainSocketChannel` | `EpollEventLoopGroup`, `DomainSocketAddress`; cần native epoll library phù hợp |
| macOS/BSD native kqueue | `KQueueServerDomainSocketChannel` | `KQueueDomainSocketChannel` | `KQueueEventLoopGroup`, phụ thuộc native kqueue |
| Java NIO ở các bản Netty 4.1 có hỗ trợ UDS | `NioServerDomainSocketChannel` | `NioDomainSocketChannel` | API Netty công bố yêu cầu **Java 16+**; cần kiểm tra JDK/OS/Netty và loại `SocketAddress` tương ứng |

Đặc biệt, một số bản Netty 4.1 cũ chỉ có lựa chọn native cho Unix domain; các bản mới cung cấp thêm lớp NIO dựa trên Java 16+. Vì vậy **đừng kết luận Netty luôn cần native library để dùng UDS**, cũng không nên giả định mọi dự án Netty 4.x đều có các lớp NIO UDS hiện đại.

Ví dụ kế tiếp chọn **native epoll trên Linux** để tập trung vào một cấu hình cụ thể, có kiểm tra khả dụng. Dependency phải có `netty-transport-native-epoll` với classifier đúng CPU/OS và phiên bản tương thích với các dependency Netty còn lại. Đừng phối `NioEventLoopGroup` với `EpollServerDomainSocketChannel`.

### 6.2. Unix domain stream echo server trên Linux

Code sử dụng thư mục tạm riêng để tránh đụng pathname của ứng dụng khác. Nó áp dụng framing bằng newline **giống TCP** vì UDS stream vẫn là dòng byte.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollDomainSocketChannel;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerDomainSocketChannel;
import io.netty.channel.unix.DomainSocketAddress;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class UnixStreamEcho {
    public static void main(String[] args) throws Exception {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Native epoll unavailable", Epoll.unavailabilityCause());
        }

        Path dir = Files.createTempDirectory("netty-uds-");
        Path socketPath = dir.resolve("echo.sock");
        EventLoopGroup boss = new EpollEventLoopGroup(1);
        EventLoopGroup workers = new EpollEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(EpollServerDomainSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<EpollDomainSocketChannel>() {
                        @Override
                        protected void initChannel(
                                EpollDomainSocketChannel ch) {
                            ch.pipeline()
                                .addLast(new LineBasedFrameDecoder(1024))
                                .addLast(new StringDecoder(
                                    StandardCharsets.UTF_8))
                                .addLast(new StringEncoder(
                                    StandardCharsets.UTF_8))
                                .addLast(
                                    new SimpleChannelInboundHandler<String>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                String line) {
                                            ctx.writeAndFlush(line + "\n");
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

            Channel server = bootstrap.bind(
                new DomainSocketAddress(socketPath.toString()))
                .sync().channel();
            System.out.println("Unix domain socket: " + socketPath);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
            // Demo chỉ xóa path do chính nó tạo trong thư mục tạm.
            Files.deleteIfExists(socketPath);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Trên Linux có `socat`, một client thử nghiệm có thể kết nối tới pathname in ra bởi server:

~~~bash
socat - UNIX-CONNECT:/tmp/netty-uds-XXXXXX/echo.sock
~~~

Thay phần pathname minh họa bằng **đường dẫn thực tế** mà chương trình vừa in. Khi gửi một dòng, server phản hồi dòng đó. Trong ứng dụng thực tế, chọn thư mục có quyền truy cập phù hợp, giới hạn số client, kiểm tra quyền của socket file, xác minh tiến trình cùng host, và xử lý shutdown/cleanup không làm ảnh hưởng socket thuộc ứng dụng khác. Các cơ chế kiểm tra danh tính peer có thể phụ thuộc hệ điều hành và native transport.

**Những điều khác TCP:** địa chỉ là pathname thay vì `InetSocketAddress`; loại Channel/EventLoop thay đổi theo UDS implementation; không có TCP/IP routing giữa các máy. **Những điều giống TCP stream:** vẫn là luồng byte, vẫn cần frame decoder, vẫn có outbound queue và vẫn cần tránh blocking callback.

### 6.3. Unix domain datagram có tồn tại không?

Có. Hệ điều hành Unix có thể hỗ trợ UDS dạng `SOCK_DGRAM` và một số Netty native transport/phiên bản cung cấp implementation cho domain datagram. Nhưng ví dụ trên là **Unix domain stream**, không thể chỉ thay địa chỉ rồi giả định nhận một `DatagramPacket` IP như `NioDatagramChannel`. Hãy kiểm tra lớp Channel và message type thực tế trên phiên bản đang dùng trước khi chọn.

## 7. Những khác biệt trong Bootstrap và vòng đời

~~~mermaid
flowchart TD
    Start["Chọn nhu cầu giao tiếp"] --> Across{"Cần qua máy khác?"}
    Across -->|"Có"| Need{"Cần dòng byte tin cậy,<br/>có thứ tự?"}
    Need -->|"Có"| TCP["TCP + ServerBootstrap / Bootstrap"]
    Need -->|"Chấp nhận datagram,<br/>tự xử lý độ tin cậy nếu cần"| UDP["UDP + Bootstrap / DatagramChannel"]
    Across -->|"Không, IPC cùng host"| Local{"Cần stream hay datagram?"}
    Local -->|"Stream"| UDS["Unix domain stream<br/>kèm framing"]
    Local -->|"Datagram"| UDGD["Unix domain datagram<br/>kiểm tra OS và Netty API"]
~~~

| Câu hỏi triển khai | TCP | UDP | Unix domain stream |
| --- | --- | --- | --- |
| Khởi động server bằng gì? | `ServerBootstrap` | Thường `Bootstrap` | `ServerBootstrap` |
| Server tạo child Channel? | Có, sau accept | Không | Có, sau accept |
| Dữ liệu thường đưa vào handler? | `ByteBuf` sau transport, rồi frame/object sau decoder | `DatagramPacket` chứa `ByteBuf`, sender/recipient | `ByteBuf` và frame/object sau decoder |
| Lệnh gửi cần biết peer nào? | Ghi trên Channel của kết nối | Chỉ rõ `recipient` cho datagram, trừ khi có default peer phù hợp | Ghi trên Channel của kết nối cục bộ |
| Server bind vào đâu? | IP/port | IP/port | Pathname của Unix socket |
| Có thể dùng cùng codec theo dòng TCP? | Có | Thường không cần stream framing; mỗi gói đã có ranh giới | Có, nếu UDS là stream |
| Shutdown? | Đóng server/child Channels, shutdown group | Đóng datagram Channel, shutdown group | Đóng server/child Channels, shutdown group; dọn path do mình sở hữu |

**Lifecycle cần nhớ:** `ChannelFuture` của `bind()`/`connect()` có thể thất bại; kiểm tra `isSuccess()` hoặc `sync()` ở luồng điều phối phù hợp. Sau khi thao tác bất đồng bộ được yêu cầu, **không được chặn EventLoop** bằng `await()`/`sync()`. Đóng group bằng `shutdownGracefully()` và bảo đảm xử lý lỗi/timeout.

## 8. ByteBuf, ownership và backpressure trên từng loại socket

### 8.1. Reference counting

`ByteBuf` được Netty sử dụng rộng rãi và thường được quản lý bằng **reference counting**. Khi handler nhận một message `ByteBuf`/`DatagramPacket`, cần biết ai sẽ giải phóng nó.

| Tình huống | Quy tắc ownership |
| --- | --- |
| `ChannelInboundHandlerAdapter` nhận `ByteBuf` rồi xử lý xong | Giải phóng message theo hợp đồng, thường bằng `ReferenceCountUtil.release(msg)` trong `finally` |
| Handler chuyển message tới handler kế tiếp | `ctx.fireChannelRead(msg)` chuyển quyền sở hữu; không release cùng tham chiếu đã chuyển |
| `SimpleChannelInboundHandler<DatagramPacket>` | Mặc định auto-release inbound packet sau `channelRead0()`; không giữ `content()` qua callback khi chưa `retain()` |
| Tạo payload mới cho outbound `DatagramPacket` | Giao ownership bộ đệm cho outbound packet; không đồng thời tự release khi write đã nhận quyền sở hữu |
| Chuyển `ByteBuf` sang executor/task async để dùng sau | Phải chuyển ownership rõ ràng; sử dụng `retain()` khi cần giữ thêm tham chiếu và `release()` đúng nhánh kết thúc, kể cả lỗi/hủy |

**Không có ngoại lệ cho UDP hay UDS:** nếu message dùng reference-counted object, quy tắc retain/release vẫn có hiệu lực. Lỗi thường gặp là dùng `packet.content()` sau khi `SimpleChannelInboundHandler` đã tự release, hoặc giữ một `ByteBuf` trong queue không có chính sách dọn khi kết nối đóng.

### 8.2. Backpressure khác nhau theo transport

- **TCP/Unix stream:** nguồn gửi có thể sinh dữ liệu nhanh hơn người nhận. Theo dõi `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` và hàng đợi ứng dụng có giới hạn. Trường hợp phù hợp có thể điều tiết đọc bằng `AUTO_READ`, nhưng phải bật lại có kiểm soát.
- **UDP:** không có cơ chế điều tiết từ đầu nhận theo kiểu TCP. Ứng dụng cần **rate limit**, giới hạn outstanding datagram, xử lý hàng đợi outbound, loss/retry nếu giao thức có yêu cầu; `Channel.isWritable()` không bảo đảm datagram đã đến đích.
- **Cả ba:** tránh log đồng bộ quá nhiều, truy vấn DB chặn hoặc xử lý CPU nặng ngay trong I/O callback. Nếu offload, giới hạn queue/concurrency và kiểm soát ownership dữ liệu khi chuyển qua thread.

### 8.3. Bảo mật phù hợp

- **TCP:** thêm `SslHandler` và cấu hình `SslContext` khi cần TLS. Quản lý xác minh peer, chứng chỉ, timeout handshake và giới hạn frame.
- **UDP:** sử dụng cơ chế bảo mật datagram phù hợp như DTLS hoặc giao thức thiết kế trên UDP; `SslHandler` cho stream TLS không thay thế trực tiếp DTLS.
- **Unix domain:** đặt socket trong thư mục có quyền phù hợp, kiểm soát người dùng/tiến trình có quyền mở path, xem xét peer credentials nếu OS hỗ trợ và bổ sung xác thực ở tầng ứng dụng khi cần. Không xem “cùng host” là bằng chứng tự động đáng tin cậy.

## 9. Kiểm thử theo đúng mức trừu tượng

`EmbeddedChannel` kiểm thử **handler và codec** mà không cần socket thực. Với TCP và Unix domain **stream**, bài test quan trọng là một frame có thể bị chia thành nhiều lần đọc:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StreamFramingTest {
    @Test
    void splitFrameOnlyProducesOneMessage() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "HEL", StandardCharsets.UTF_8)));
            assertTrue(ch.writeInbound(Unpooled.copiedBuffer(
                "LO\n", StandardCharsets.UTF_8)));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Với UDP, tạo inbound `DatagramPacket` trong `EmbeddedChannel` và kiểm tra handler có giữ đúng địa chỉ sender, giới hạn payload, giải phóng inbound và tạo outbound `DatagramPacket` hợp lệ. Trường hợp cần kiểm chứng **mất gói, delay, thứ tự** có thể mô phỏng ở tầng ứng dụng. `EmbeddedChannel` **không chứng minh transport thật accept socket, routing UDP hay quyền pathname Unix**; cần integration test có socket thật cho các phần đó.

| Loại test | TCP | UDP | Unix domain |
| --- | --- | --- | --- |
| Unit test codec/handler | Framing chia/gộp, max frame, xử lý lỗi | Payload, packet boundary, sender/recipient, validation | Framing như stream TCP |
| Integration test socket | Bind/connect, nhiều client, slow consumer, TLS | Datagram echo, timeout/loss, gói quá kích thước | Bind path, quyền truy cập, kết nối cùng host, cleanup |
| Resource test | `ByteBuf` leak, outbound queue | Packet/ByteBuf leak, queue/rate limit | ByteBuf leak, file path, descriptor, shutdown |
| Platform test | NIO/native theo cấu hình | IPv4/IPv6, multicast nếu dùng | Native epoll/kqueue hoặc NIO UDS theo version/JDK/OS |

## 10. Lỗi thường gặp khi đổi transport

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| TCP handler nhận nửa JSON | Tưởng mỗi `channelRead` là một request | Thêm framing decoder, kiểm tra frame vượt giới hạn |
| TCP ghi nhiều nhưng client đọc chậm, RAM tăng | Không kiểm soát queue/backpressure | Giới hạn queue, `Channel.isWritable()`, pause/resume |
| UDP gửi xong nhưng không có phản hồi | UDP không có ACK; sai port, firewall, mất gói, server không chạy | Kiểm tra bind/recipient, timeout và giao thức retry |
| UDP gửi hai gói và nhận sai thứ tự | UDP không bảo đảm ordering | Sequence number, window/order policy hoặc chọn TCP |
| UDP server báo lỗi xử lý payload sau callback | Giữ `DatagramPacket.content()` đã auto-release | Sao chép dữ liệu cần giữ hoặc retain/release đúng cách |
| UDS bind báo “address already in use” | Path cũ còn tồn tại hoặc server khác đang giữ | Kiểm tra tiến trình/quyền sở hữu; không xóa mù pathname |
| UDS hoạt động trên Linux nhưng lỗi trên platform khác | Thiếu native binary, lớp Channel khác hoặc JDK/version chưa hỗ trợ | Kiểm tra `Epoll.isAvailable()`/`KQueue.isAvailable()` và API NIO UDS |
| UDS bị từ chối dù path tồn tại | Permission của thư mục/socket hoặc namespace khác | Kiểm tra quyền và mount/namespace |
| Thêm TLS cho UDP nhưng không handshake | Nhầm stream TLS với DTLS | Chọn thư viện/giao thức bảo mật datagram đúng |
| Future của ghi thành công nhưng đối tác không xử lý request | Nhầm completion I/O với ACK ứng dụng | Thiết kế phản hồi mang request ID và timeout |

**Quan sát vận hành:** ghi nhận số kết nối TCP/UDS, số datagram nhận/gửi/mất (nếu giao thức đo được), kích thước hàng đợi, độ trễ handler, lỗi bind/connect, lỗi decoder, handshake TLS và mức tiêu thụ bộ nhớ. Đừng lấy một metric duy nhất “đã ghi thành công” thay cho kết luận nghiệp vụ.

## 11. Bài tập có đầu ra kiểm chứng

1. **So sánh cùng một payload:** triển khai TCP line echo và UDP echo ở trên, gửi chuỗi `xin chao` hai lần. Ghi rõ TCP nhận qua `StringDecoder` sau `LineBasedFrameDecoder`, còn UDP nhận qua `DatagramPacket` có sender. Vì sao UDP không cần newline để xác định ranh giới gói?
2. **Đổi framing:** chuyển TCP từ newline sang giao thức `[4-byte length][payload]`. Dùng `LengthFieldBasedFrameDecoder` và encoder chiều ra. Kiểm thử một frame bị chia làm ba lần đọc, rồi hai frame được nhận trong một lần đọc.
3. **Tạo client chậm:** với TCP, sinh nhiều phản hồi trong lúc client không đọc; theo dõi `Channel.isWritable()` và giới hạn queue. Đối chiếu với UDP: hành vi nào có thể dựa vào trạng thái Channel, hành vi nào phải dùng tốc độ gửi/ACK nghiệp vụ?
4. **IPC cùng host:** chạy `UnixStreamEcho` trên Linux có native epoll phù hợp; dùng `socat` kết nối đúng path. Đóng server và kiểm tra socket path của demo được dọn; thử đổi quyền thư mục để quan sát lỗi truy cập trong môi trường thử nghiệm.
5. **So sánh dependency:** ghi các lớp EventLoopGroup/Channel/SocketAddress dùng cho TCP NIO, UDP NIO và UDS epoll. Giải thích vì sao không nên ghép `NioEventLoopGroup` với `EpollServerDomainSocketChannel`.
6. **Tình huống thiết kế:** một worker chạy cùng host với API gateway, một trò chơi gửi vị trí định kỳ và một API đòi hỏi phản hồi có thứ tự qua nhiều máy. Chọn transport và liệt kê thứ tự, xác thực, giới hạn tải, timeout cần bổ sung.

Tự trả lời trước khi chuyển bài: **Một Unix domain stream socket có cần frame decoder không?** (Có, nếu giao thức ứng dụng cần phân ranh giới message.) **Có thể gọi UDP `connect()` rồi coi nó đã bảo đảm delivery không?** (Không.) **Có cần `release()` inbound `DatagramPacket` trong `SimpleChannelInboundHandler` mặc định không?** (Thông thường handler đã tự release; release lặp có thể lỗi.)

## 12. Tài liệu tham khảo chính thức

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — cách dùng Bootstrap, Channel, EventLoop và pipeline.
- [Netty NIO socket package](https://netty.io/4.1/api/io/netty/channel/socket/nio/package-summary.html) — `NioSocketChannel`, `NioDatagramChannel` và các lớp UDS NIO của những bản có hỗ trợ.
- [Netty `DatagramPacket` API](https://netty.io/4.1/api/io/netty/channel/socket/DatagramPacket.html) — content, sender và recipient.
- [Netty native transports](https://netty.io/wiki/native-transports.html) — epoll/kqueue và phụ thuộc native theo nền tảng.
- [Netty `EpollServerDomainSocketChannel` API](https://netty.io/4.1/api/io/netty/channel/epoll/EpollServerDomainSocketChannel.html) — server Unix domain socket bằng epoll.
- [Netty `DomainSocketAddress` API](https://netty.io/4.1/api/io/netty/channel/unix/DomainSocketAddress.html) — pathname của socket Unix native.
- [Netty `NioServerDomainSocketChannel` API](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerDomainSocketChannel.html) — khả năng UDS dựa trên Java 16+ ở các bản Netty có class này.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — cách chuyển ownership `ByteBuf` đúng.

*Giới hạn áp dụng:* ví dụ viết cho API Netty 4.x và trình bày các lớp hỗ trợ đã được tài liệu Netty 4.1 ghi nhận; **khả dụng thực tế phụ thuộc phiên bản artifact, JDK, hệ điều hành và native dependency**. Chạy kiểm thử trên môi trường triển khai thực trước khi sử dụng production.
