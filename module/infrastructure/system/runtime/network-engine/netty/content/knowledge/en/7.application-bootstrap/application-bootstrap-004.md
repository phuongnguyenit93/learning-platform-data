# Lựa chọn Channel class tương thích với transport

> **Chương: Khởi tạo ứng dụng**  
> **Phạm vi:** Chọn đúng `Channel` và `EventLoopGroup` khi khởi tạo TCP server, TCP client hoặc UDP endpoint bằng Netty. Bài thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`, nơi ứng dụng mạng bất đồng bộ cần vận hành ổn định trên Java NIO hoặc native transport, đồng thời sử dụng đúng pipeline, codec, `ByteBuf`, TLS và backpressure.

## 1. Vấn đề: chọn Channel chưa đủ, phải chọn cả EventLoopGroup

Trong Netty, `Channel` biểu diễn một endpoint I/O, còn `EventLoop` đảm nhiệm việc đăng ký và điều phối sự kiện I/O của các channel. `EventLoopGroup` quản lý tập event loop. Từng nhóm transport sử dụng cách làm việc với hệ điều hành khác nhau:

- **Java NIO:** dựa trên API NIO/`Selector` của JDK;
- **epoll:** native transport dùng cơ chế epoll trên Linux được hỗ trợ;
- **kqueue:** native transport dùng cơ chế kqueue trên macOS/BSD được hỗ trợ.

Khi tạo `ServerBootstrap` hay `Bootstrap`, không thể chọn tùy ý một class `Channel` mà bỏ qua nhóm event loop. Một `NioSocketChannel` cần được đăng ký với event loop hỗ trợ NIO; một `EpollSocketChannel` cần nhóm epoll tương ứng.

Ví dụ sai về ý tưởng:

~~~java
EventLoopGroup group = new NioEventLoopGroup();
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(EpollSocketChannel.class); // Sai cặp transport.
~~~

Cặp trên có thể biên dịch vì API chung của `Channel` và `EventLoopGroup`, nhưng khi Netty khởi tạo/đăng ký channel, nó có thể thất bại do event loop không tương thích với channel. Đó là **lỗi khởi tạo**, không phải một client TCP đã hoạt động bằng NIO rồi tự chuyển sang epoll.

Một ví dụ đúng:

~~~java
EventLoopGroup group = new NioEventLoopGroup();
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class);
~~~

**Nguyên tắc:** kiểm tra **loại socket cần tạo** (TCP listener, TCP connection hay UDP datagram) và **transport sử dụng** (NIO/epoll/kqueue), rồi chọn đúng class cho cả hai.

## 2. Ma trận lớp Channel cho TCP server, TCP client và UDP

Bảng dưới đây là ma trận chọn phổ biến với Netty 4.1.x khi các module tương ứng đã có trên classpath và native transport được xác nhận khả dụng.

| Transport | EventLoopGroup | TCP server listener | TCP client/accepted child | UDP endpoint |
|---|---|---|---|---|
| Java NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` | `NioDatagramChannel` |
| Linux epoll | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` | `EpollDatagramChannel` |
| macOS/BSD kqueue | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` | `KQueueDatagramChannel` |

### 2.1. Chọn theo vai trò trước

**TCP server listener** có trách nhiệm bind cổng và accept các socket đến. Đối tượng của nó thường triển khai `ServerChannel`:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class);
~~~

**TCP client** dùng `Bootstrap` với một class triển khai giao tiếp TCP, không dùng server channel:

~~~java
Bootstrap client = new Bootstrap()
    .group(workers)
    .channel(NioSocketChannel.class);
~~~

**UDP** thường dùng `Bootstrap` với một datagram channel:

~~~java
Bootstrap udp = new Bootstrap()
    .group(workers)
    .channel(NioDatagramChannel.class);
~~~

Không dùng `ServerBootstrap` chỉ vì UDP cũng “nhận gói từ nhiều client”: UDP datagram không thực hiện TCP accept và một `DatagramChannel` có thể nhận datagram từ nhiều địa chỉ mà không tạo một child channel riêng cho mỗi peer.

### 2.2. ServerBootstrap không có “child channel class” độc lập để tùy tiện thay

Ở TCP server, cấu hình:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Pipeline cho kết nối TCP đã accept.
        }
    });
~~~

`channel(...)` chọn class của **parent listener**. Khi accept kết nối, Netty/transport tạo **child channel thích hợp** cho listener đó. `childHandler(...)` cấu hình pipeline của child; nó **không** phải nơi chọn child channel class bằng `channel(...)`.

Ví dụ, với `NioServerSocketChannel`, các kết nối được nhận là `NioSocketChannel`. Với `EpollServerSocketChannel`, child TCP thông thường là `EpollSocketChannel`. Worker group phải tương thích với loại child thực tế.

### 2.3. EventLoopGroup có thể chứa nhiều EventLoop

~~~java
EventLoopGroup workers = new NioEventLoopGroup(4);
~~~

Nhóm trên có bốn event loop cho I/O trong cấu hình thông thường, **không** giới hạn server ở bốn kết nối. Mỗi loop có thể phục vụ nhiều channel; số channel đang mở không biểu thị đầy đủ tải của loop vì tốc độ đọc/ghi, TLS, codec và thời gian xử lý nghiệp vụ có thể khác nhau.

## 3. Phân biệt Bootstrap và ServerBootstrap theo tình huống

| Tình huống | API | Class được truyền cho `channel(...)` | Thao tác khởi động |
|---|---|---|---|
| TCP server | `ServerBootstrap` | `NioServerSocketChannel` hoặc native server channel tương ứng | `bind(...)` |
| TCP client | `Bootstrap` | `NioSocketChannel` hoặc native socket channel tương ứng | `connect(...)` |
| UDP server nhận datagram | `Bootstrap` | `NioDatagramChannel` hoặc native datagram channel tương ứng | `bind(...)` |
| UDP client unconnected | `Bootstrap` | Datagram channel | `bind(...)` rồi `writeAndFlush(DatagramPacket)` |
| UDP channel kết nối logic với một peer | `Bootstrap` | Datagram channel | `connect(...)` nếu phù hợp yêu cầu |

Với UDP, `connect()` trên datagram socket **không thiết lập kết nối tin cậy như TCP**. Nó gắn peer mặc định/lọc giao tiếp theo semantics socket; UDP vẫn không bảo đảm datagram đến nơi, có thứ tự hoặc không trùng lặp.

### 3.1. Các lớp có cùng giao diện nhưng không thay thế tùy ý

`NioSocketChannel`, `EpollSocketChannel` và `KQueueSocketChannel` cùng phục vụ lập trình TCP client thông qua các giao diện Netty. Việc sử dụng chung `ChannelHandler`, `ChannelPipeline` và `ChannelFuture` không có nghĩa class runtime của channel có thể dùng với mọi event loop.

Có thể dùng interface trong **business code**:

~~~java
void sendGreeting(Channel channel) {
    channel.writeAndFlush("hello\n");
}
~~~

Nhưng tầng **bootstrap/configuration** phải quyết định class cụ thể phù hợp runtime. Tách lựa chọn transport khỏi handler nghiệp vụ giúp một codebase chạy qua NIO và native mà ít phải đổi logic giao thức.

## 4. Native transport phải khả dụng trên chính JVM đang chạy

Đối với epoll và kqueue, chọn class chỉ sau khi đã kiểm tra native transport:

~~~java
boolean epollAvailable = Epoll.isAvailable();
boolean kqueueAvailable = KQueue.isAvailable();

if (!epollAvailable) {
    Throwable reason = Epoll.unavailabilityCause();
    // Log lỗi với ngữ cảnh, tránh lộ thông tin nhạy cảm.
}
if (!kqueueAvailable) {
    Throwable reason = KQueue.unavailabilityCause();
}
~~~

`isAvailable()` kiểm tra khả năng dùng native trong môi trường hiện tại. Kết quả phụ thuộc hệ điều hành, kiến trúc CPU, Netty modules, thư viện JNI/classifier, cách đóng gói và điều kiện runtime.

**Không suy từ tên OS:**

~~~java
// Chưa đủ để kết luận có thể dùng epoll:
boolean looksLikeLinux =
    System.getProperty("os.name").toLowerCase().contains("linux");
~~~

Linux trên máy phát triển có thể hỗ trợ epoll nhưng image triển khai thiếu native classifier phù hợp. Tương tự, kqueue chỉ nên dùng khi `KQueue.isAvailable()` thực sự trả `true`.

Một chính sách khởi động nên có ba chế độ:

- **`auto`:** ưu tiên native đã khả dụng và hợp lệ; nếu không có thì chọn NIO, log fallback.
- **`nio`:** chủ động chọn NIO, thuận tiện cho đa nền tảng, test hoặc khắc phục sự cố.
- **`epoll` / `kqueue`:** yêu cầu native cụ thể, dừng startup với nguyên nhân khi không khả dụng.

Không nên **nuốt mọi exception khi khởi tạo/bind** rồi chuyển sang NIO: lỗi cổng bị chiếm, cấu hình sai hoặc lỗi ứng dụng không nhất thiết liên quan native availability và cần được báo đúng.

### 4.1. Classpath có đủ để sử dụng native không?

Không. Dù code compile với `EpollSocketChannel.class`, JVM vẫn có thể thiếu file thư viện native hoặc không tải được JNI cho kiến trúc đang chạy.

Các artifact có thể liên quan trong Netty 4.1.x:

~~~text
netty-transport
netty-transport-classes-epoll
netty-transport-native-epoll + classifier như linux-x86_64
netty-transport-classes-kqueue
netty-transport-native-kqueue + classifier như osx-aarch_64
~~~

Cách chia module và classifier phải đối chiếu với **phiên bản Netty cụ thể**; thống nhất phiên bản giữa các Netty modules để tránh lỗi tương thích. Với Linux ARM64, phải chọn artifact đúng kiến trúc thay vì cố dùng `linux-x86_64`. Với image đa kiến trúc, kiểm tra từng biến thể trên runtime thực.

**Giới hạn quan trọng của ví dụ code sau:** mã tham chiếu trực tiếp các class epoll/kqueue nên **Java class** của các transport đó phải tồn tại trên classpath, kể cả khi native JNI chỉ có ở một số môi trường. Nếu thư viện/module Java của transport không hề được đóng gói, `NoClassDefFoundError` có thể xuất hiện; cần đặt probe/lựa chọn vào module tích hợp tùy chọn hoặc cơ chế tải lớp thích hợp. `isAvailable()` không tự giải quyết việc thiếu class mà chương trình cần để chạy.

## 5. Thiết kế một lựa chọn transport nhất quán

Thay vì chọn `EventLoopGroup` và `Channel` riêng rẽ tại nhiều nơi, hãy gom chúng vào một cấu hình **duy nhất**. Cấu hình đó biết:

1. Transport được chọn có tên gì;
2. Tạo boss và worker group bằng lớp nào;
3. Dùng class nào cho TCP listener;
4. Dùng class nào cho TCP client;
5. Dùng class nào cho UDP datagram.

Ví dụ dưới đây dùng Netty 4.1.x và Java 11+, minh họa ba transport chính. Class này **không tự mở kết nối**, chỉ chọn cặp loại đúng cho bootstrap.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;

import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.socket.nio.NioDatagramChannel;

import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.epoll.EpollDatagramChannel;

import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.kqueue.KQueueSocketChannel;
import io.netty.channel.kqueue.KQueueDatagramChannel;

import java.util.Locale;

public final class TransportChoice {
    public enum Kind { NIO, EPOLL, KQUEUE }

    private final Kind kind;

    private TransportChoice(Kind kind) {
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }

    public static TransportChoice select(String requestedMode) {
        String mode = requestedMode.trim().toLowerCase(Locale.ROOT);

        switch (mode) {
            case "nio":
                return new TransportChoice(Kind.NIO);

            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "Epoll is required but unavailable",
                        Epoll.unavailabilityCause()
                    );
                }
                return new TransportChoice(Kind.EPOLL);

            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "KQueue is required but unavailable",
                        KQueue.unavailabilityCause()
                    );
                }
                return new TransportChoice(Kind.KQUEUE);

            case "auto":
                if (Epoll.isAvailable()) {
                    return new TransportChoice(Kind.EPOLL);
                }
                if (KQueue.isAvailable()) {
                    return new TransportChoice(Kind.KQUEUE);
                }

                // Production: dùng logger và ghi nguyên nhân phù hợp.
                System.err.println(
                    "Native transport unavailable; using Java NIO. "
                    + "epoll=" + Epoll.unavailabilityCause()
                    + ", kqueue=" + KQueue.unavailabilityCause()
                );
                return new TransportChoice(Kind.NIO);

            default:
                throw new IllegalArgumentException(
                    "Unknown transport mode: " + requestedMode
                );
        }
    }

    public EventLoopGroup newGroup(int numberOfThreads) {
        switch (kind) {
            case EPOLL:
                return new EpollEventLoopGroup(numberOfThreads);
            case KQUEUE:
                return new KQueueEventLoopGroup(numberOfThreads);
            case NIO:
                return new NioEventLoopGroup(numberOfThreads);
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends ServerChannel> tcpServerChannel() {
        switch (kind) {
            case EPOLL:
                return EpollServerSocketChannel.class;
            case KQUEUE:
                return KQueueServerSocketChannel.class;
            case NIO:
                return NioServerSocketChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends Channel> tcpClientChannel() {
        switch (kind) {
            case EPOLL:
                return EpollSocketChannel.class;
            case KQUEUE:
                return KQueueSocketChannel.class;
            case NIO:
                return NioSocketChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }

    public Class<? extends Channel> udpChannel() {
        switch (kind) {
            case EPOLL:
                return EpollDatagramChannel.class;
            case KQUEUE:
                return KQueueDatagramChannel.class;
            case NIO:
                return NioDatagramChannel.class;
            default:
                throw new IllegalStateException("Unknown transport: " + kind);
        }
    }
}
~~~

### 5.1. Vì sao cấu hình này tránh lỗi trộn transport?

Giả sử chọn `TransportChoice.select("epoll")`. Cả `newGroup(...)`, `tcpServerChannel()`, `tcpClientChannel()` và `udpChannel()` đều trả về class thuộc epoll. Nếu `isAvailable()` thất bại trong chế độ bắt buộc, chương trình dừng **trước khi** tạo group sai.

Ở chế độ `auto`, đoạn code chọn một transport có native availability rồi ghép các class nhất quán. Đó là **chính sách của ứng dụng**, không phải cơ chế Netty tự chuyển đổi transport cho mọi `Bootstrap`.

Việc kiểm tra `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` xác nhận khả năng native loader. Nó chưa bảo đảm listener có thể bind vào cổng hoặc client connect thành công. Phải kiểm thử cả thao tác I/O thật.

### 5.2. Không phụ thuộc thuật toán phân phối Channel bên trong group

`EventLoopGroup` có thể phân phối nhiều channel lên các event loop thành viên, thường theo cách cân bằng lượt chọn trong các triển khai phổ biến. Không nên cố suy ra chính xác “Channel thứ năm luôn rơi vào event loop thứ mấy” rồi dùng để điều khiển logic nghiệp vụ.

Một channel sau khi đăng ký thường ổn định trên event loop của nó. Một event loop có thể phục vụ nhiều channel; handler blocking trong một channel có thể gây chậm các channel khác cùng loop bất kể transport là NIO hay epoll/kqueue.

## 6. Sử dụng TransportChoice với TCP server

Server TCP cần hai nhóm event loop: **boss** xử lý listener/accept, **worker** xử lý các child connection. Chọn cùng cấu hình transport cho hai nhóm và parent channel.

~~~java
TransportChoice selected = TransportChoice.select(
    System.getProperty("app.transport", "auto")
);

EventLoopGroup boss = selected.newGroup(1);
EventLoopGroup workers = selected.newGroup(4);
Channel serverChannel = null;

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(selected.tcpServerChannel())
        .option(ChannelOption.SO_BACKLOG, 128)
        .childOption(ChannelOption.TCP_NODELAY, true)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline()
                    .addLast(new LineBasedFrameDecoder(4096))
                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                    .addLast(new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String request) {
                            // Xử lý nhanh trên worker EventLoop.
                            ctx.writeAndFlush("echo: " + request + "\n")
                               .addListener(
                                   ChannelFutureListener.CLOSE_ON_FAILURE);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable cause) {
                            ctx.close();
                        }
                    });
            }
        });

    serverChannel = bootstrap.bind("127.0.0.1", 9000)
        .sync().channel();

    System.out.println(
        "transport=" + selected.kind()
        + ", listenerClass=" + serverChannel.getClass().getName()
        + ", listenerLoop=" + serverChannel.eventLoop()
            .getClass().getName()
    );

    serverChannel.closeFuture().sync();
} finally {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }

    boss.shutdownGracefully().syncUninterruptibly();
    workers.shutdownGracefully().syncUninterruptibly();
}
~~~

Đoạn trên là phần chương trình khởi tạo, giả định đang đặt trong một method cho phép ném `InterruptedException`, có các import tương ứng từ `io.netty.bootstrap`, `io.netty.channel`, `io.netty.channel.socket`, `io.netty.handler.codec` và `java.nio.charset.StandardCharsets`; `TransportChoice` là class ở mục 5. 

**Các điểm cần quan sát:**

- `ServerBootstrap.channel(...)` chọn parent class; các accepted child do transport tạo tương thích với class listener.
- `ChannelInitializer<SocketChannel>` nhận được child socket ở dạng interface chung, nên handler/codec phần lớn không đổi khi chuyển NIO ↔ native.
- `option(SO_BACKLOG)` tác động parent; `childOption(TCP_NODELAY)` tác động socket TCP con.
- Listener được bind trên loopback để thử nghiệm, không mở trực tiếp ra mạng ngoài.
- `bind(...).sync()` là lời gọi chặn từ thread quản lý khởi động. **Không** gọi `sync()` trên một future phụ thuộc chính event loop từ callback đang chạy trên loop đó.
- `shutdownGracefully()` giải phóng group. Một ứng dụng production vẫn phải theo dõi và drain/close những child connections đang hoạt động khi tắt server; đóng listener không tự hoàn tất mọi yêu cầu của child.

Ví dụ chỉ echo theo dòng và giới hạn frame 4096 byte để không nhầm **TCP byte stream** với message. Khi chuyển transport, những yêu cầu về codec, `ByteBuf`, backpressure, TLS, authentication và quản lý tài nguyên **vẫn giữ nguyên**.

## 7. Sử dụng TransportChoice với TCP client

TCP client cũng phải chọn event loop group và socket channel tương thích. Khác với server listener, client khởi động bằng `Bootstrap` và `connect()`:

~~~java
TransportChoice selected = TransportChoice.select("auto");
EventLoopGroup group = selected.newGroup(2);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(selected.tcpClientChannel())
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .handler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline()
                    .addLast(new LineBasedFrameDecoder(4096))
                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                    .addLast(new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String response) {
                            // Không xử lý blocking ở đây.
                            System.out.println("response=" + response);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable error) {
                            ctx.close();
                        }
                    });
            }
        });

    Channel channel = bootstrap.connect("127.0.0.1", 9000)
        .sync().channel();

    System.out.println(
        "clientClass=" + channel.getClass().getName()
        + ", eventLoop=" + channel.eventLoop().getClass().getName()
    );

    channel.writeAndFlush("hello\n")
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

    // Trong ứng dụng thật, quản lý vòng đời theo giao thức.
    channel.closeFuture().sync();
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
~~~

Tương tự ví dụ server, đoạn này là phần thân một method có import phù hợp và chủ yếu dùng để minh họa bootstrap. `System.out.println` trong callback chỉ phục vụ quan sát khi học; log đồng bộ trong handler có thể chặn event loop. Để kết thúc chương trình thử, client hoặc server cần đóng channel theo giao thức; lệnh `closeFuture().sync()` trong thread chính có thể chờ nếu kết nối tiếp tục mở.

### 7.1. Client không dùng server channel

Một cấu hình sai:

~~~java
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(NioServerSocketChannel.class); // Sai vai trò.
~~~

`NioServerSocketChannel` dùng cho listener, không phải một TCP client socket để `connect()` theo cách thông thường. Hãy chọn `NioSocketChannel`, `EpollSocketChannel` hoặc `KQueueSocketChannel` cho client.

### 7.2. Transport có thể khác nhau ở hai đầu mạng

Một TCP client dùng NIO có thể kết nối tới TCP server dùng epoll, kqueue hoặc một stack networking khác. Client và server **không cần cùng transport nội bộ**; điều cần giống nhau là giao thức TCP, địa chỉ/port, framing/codec, TLS và quy ước message.

**Yêu cầu “matching pair” chỉ áp dụng ở bên trong mỗi ứng dụng**: `EventLoopGroup` và `Channel` của ứng dụng đó phải tương thích. Đừng nhầm với việc hai máy khác nhau phải dùng chung class Java.

## 8. Sử dụng TransportChoice với UDP

Với UDP, chọn `Bootstrap` cùng một datagram channel phù hợp transport. Datagram handler nhận `DatagramPacket` với địa chỉ gửi và nội dung:

~~~java
TransportChoice selected = TransportChoice.select("auto");
EventLoopGroup group = selected.newGroup(1);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(selected.udpChannel())
        .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, DatagramPacket packet) {
                ByteBuf request = packet.content();

                // Đọc phần dữ liệu ngắn trên EventLoop.
                // Phải giới hạn datagram và kiểm tra đầu vào.
                String text = request.toString(StandardCharsets.UTF_8);

                ByteBuf response = Unpooled.copiedBuffer(
                    "echo: " + text, StandardCharsets.UTF_8
                );

                ctx.writeAndFlush(
                    new DatagramPacket(response, packet.sender())
                ).addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }

            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                ctx.close();
            }
        });

    Channel channel = bootstrap.bind("127.0.0.1", 9001)
        .sync().channel();

    System.out.println(
        "udpChannelClass=" + channel.getClass().getName()
    );

    channel.closeFuture().sync();
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
~~~

Các import cần có: `Bootstrap`, `Channel`, `EventLoopGroup`, `SimpleChannelInboundHandler`, `ChannelHandlerContext`, `ChannelFutureListener`, `DatagramPacket`, `ByteBuf`, `Unpooled` và `StandardCharsets`; `TransportChoice` là lớp mục 5.

**Quy tắc quan trọng:**

- UDP không có listener/accepted child giống TCP. Một datagram channel có thể nhận nhiều peer.
- Handler gửi phản hồi tới `packet.sender()`; khi dùng `packet.recipient()` phải hiểu đó là địa chỉ đích của datagram đã nhận, không phải peer cần echo.
- `SimpleChannelInboundHandler<DatagramPacket>` mặc định giải phóng inbound message sau callback. Không lưu `packet.content()` để dùng bất đồng bộ sau callback khi chưa có `retain()` hoặc copy.
- Buffer `response` được chuyển cho outbound `DatagramPacket`; không tự release cùng buffer ngay sau `writeAndFlush` khi Netty đã nhận quyền xử lý thông điệp outbound.
- UDP có thể mất, trùng hoặc đảo thứ tự datagram. Native transport không bổ sung bảo đảm delivery như TCP.
- Trong môi trường thực, tránh echo dữ liệu không xác thực trên Internet vì có rủi ro khuếch đại traffic; ví dụ chỉ bind loopback và phục vụ học tập.

## 9. Xác minh loại Channel thực sự chạy

Một cấu hình `auto` có thể in `Epoll.isAvailable() == true` nhưng code khởi tạo vẫn chọn NIO ở nhánh khác. Vì vậy, cần kiểm tra **sau khi bind/connect thành công**:

~~~java
Channel channel = ...;

System.out.println("Channel=" + channel.getClass().getName());
System.out.println(
    "EventLoop=" + channel.eventLoop().getClass().getName()
);
System.out.println(
    "local=" + channel.localAddress()
    + ", remote=" + channel.remoteAddress()
);
~~~

Với TCP server, listener là parent channel; để xác nhận lớp **child thực tế**, tạm in một lần trong `ChannelInitializer<SocketChannel>` hoặc một handler kiểm thử:

~~~java
@Override
protected void initChannel(SocketChannel child) {
    System.out.println(
        "child=" + child.getClass().getName()
        + ", loop=" + child.eventLoop().getClass().getName()
    );
    // Tiếp tục cấu hình pipeline.
}
~~~

Trong một số thời điểm khởi tạo rất sớm, channel có thể chưa được đăng ký. Khi cần chắc chắn `eventLoop()` đã sẵn sàng, quan sát trong `channelRegistered` hoặc `channelActive`; không giả định mọi initializer luôn chạy sau registration trên mọi đường khởi tạo.

**Không sử dụng `System.out.println` như logging production cho mỗi kết nối/request.** Trong ứng dụng thật, dùng logger/metrics có kiểm soát, tránh gọi I/O blocking và tránh ghi địa chỉ hoặc payload nhạy cảm không cần thiết.

### 9.1. Smoke test cho ba loại bootstrap

| Loại bootstrap | Thao tác cần thử | Bằng chứng nên thu |
|---|---|---|
| TCP server | Bind cổng, client kết nối, gửi/nhận một frame | Class listener, class child, response hợp lệ |
| TCP client | Connect tới listener thử, gửi frame, nhận response | Class client, kết quả `connectFuture`, response |
| UDP | Bind datagram channel, gửi/nhận ít nhất một datagram | Class datagram channel, sender/recipient đúng |
| NIO fallback | Chạy lại cùng protocol với mode `nio` | Group/channel NIO và test còn thành công |
| Native bắt buộc | Chạy mode `epoll`/`kqueue` trên OS hỗ trợ | Probe thành công, class native và test I/O PASS |

Lần thử đầu có thể dùng `127.0.0.1` và cổng tạm (bind cổng `0` trong integration test để OS chọn cổng rảnh). Trên CI/container, chạy trong **chính runtime image** dự kiến triển khai; cùng binary có thể khác behavior khi thay kiến trúc CPU hoặc thiếu native library.

### 9.2. Kiểm thử lỗi khi chọn sai loại transport

Một smoke test chất lượng cần kiểm tra **đường thất bại**:

1. Cố tình dùng chế độ `epoll` trên môi trường không hỗ trợ; startup phải có lỗi rõ thay vì âm thầm chọn NIO.
2. Dùng mode `nio` khi native đang khả dụng; channel vẫn phải là NIO.
3. Dùng `auto` trên môi trường thiếu native; xác minh fallback NIO được chọn và log có lý do.
4. Cố tình ghép sai `EpollEventLoopGroup` với `NioSocketChannel` trong test riêng; xác minh lỗi đăng ký được báo và tài nguyên đã được đóng.
5. Đổi transport nhưng giữ nguyên framing/codec; test TCP chia frame, UDP datagram, TLS handshake nếu có.

Không nên dựa vào nội dung chính xác của exception text giữa các phiên bản Netty. Kiểm tra tính chất lỗi, lớp transport được chọn và việc cleanup; diagnostic nên giữ cause chain.

## 10. Những lỗi phổ biến khi chọn Channel class

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `IllegalStateException` hoặc lỗi đăng ký Channel | `NioSocketChannel` bị gắn với `EpollEventLoopGroup` hoặc ngược lại | Ghép đúng cặp group/channel và kiểm thử bind/connect |
| `NoClassDefFoundError` với class epoll/kqueue | Thiếu module transport Java class trên runtime classpath | Kiểm tra dependency tree và artifact deploy |
| `UnsatisfiedLinkError` khi dùng native | Thiếu/sai thư viện JNI, classifier hoặc ABI | Kiểm tra `unavailabilityCause()` và kiến trúc OS/CPU/libc |
| `isAvailable() == true` nhưng vẫn thấy `NioSocketChannel` | Logic bootstrap chọn NIO hoặc cấu hình mode bị override | Log mode và class channel thực tế |
| `ClassCastException` khi xử lý accepted child | Cast child sang subclass không đúng transport | Dùng `io.netty.channel.socket.SocketChannel` làm interface |
| TCP client không connect | Dùng server channel hoặc địa chỉ/port sai | Dùng client socket channel, đọc cause của connect future |
| UDP không nhận datagram | Dùng TCP channel, bind sai địa chỉ hoặc handler sai message type | Dùng DatagramChannel phù hợp, xử lý `DatagramPacket` |
| Chỉ thất bại trên ARM64/container | Native classifier sai hoặc mất resource khi đóng gói | Build/test đúng image/architecture, kiểm tra classpath |
| Bind thành công nhưng không đọc được frame | Pipeline/codec/framing sai, không liên quan transport | Kiểm tra input decoder, giới hạn frame, handler và TLS |
| Memory tăng khi client đọc chậm | Queue outbound không giới hạn, `ByteBuf` bị giữ lâu | Áp watermark, backpressure, reference counting đúng |
| Loop bị lag | Handler blocking hoặc tính toán nặng | Offload công việc, giảm tải, đo event loop latency |

### 10.1. Đừng bắt lỗi từ mọi nơi rồi fallback

Ví dụ dễ che lỗi:

~~~java
try {
    // Mọi loại lỗi khi bind bằng native...
} catch (Throwable ignored) {
    // ...đều chuyển sang NIO.
}
~~~

Cách này có thể che lỗi port đang bị chiếm, thiếu quyền bind, race condition hoặc lỗi hệ thống nghiêm trọng. Một chính sách tốt hơn:

- Khi **probe native không khả dụng** và mode là `auto`, chọn NIO trước khi khởi tạo group.
- Khi mode là `epoll`/`kqueue` bắt buộc, báo startup failure kèm cause.
- Khi đã chọn transport và bind/connect thất bại, trả lỗi với context để người vận hành xử lý; chỉ retry/fallback nếu đã có chính sách cụ thể phù hợp loại lỗi đó.

### 10.2. Số event loop không tự sửa lỗi transport

Thay `new NioEventLoopGroup(2)` thành `new NioEventLoopGroup(8)` có thể thay đổi số luồng I/O, nhưng vẫn không làm `EpollSocketChannel` đăng ký hợp lệ với NIO group. Việc chọn class tương thích là **điều kiện cấu hình**, còn sizing số luồng là quyết định hiệu năng riêng.

## 11. Liên hệ với EventLoop, codec, ByteBuf và TLS

Quyết định chọn transport thường nằm ở **rìa khởi tạo ứng dụng**, còn pipeline xử lý nghiệp vụ nên dùng các API trừu tượng của Netty.

~~~mermaid
flowchart TB
    A["Cấu hình mode: auto/nio/epoll/kqueue"] --> B["Probe native availability"]
    B --> C["Chọn TransportChoice"]
    C --> D{"Loại endpoint"}
    D -->|"TCP server"| E["ServerBootstrap + ServerChannel phù hợp"]
    D -->|"TCP client"| F["Bootstrap + SocketChannel phù hợp"]
    D -->|"UDP"| G["Bootstrap + DatagramChannel phù hợp"]
    E --> H["EventLoopGroup cùng transport"]
    F --> H
    G --> H
    H --> I["Pipeline: TLS/codec/handler"]
    I --> J["I/O: ChannelFuture, ByteBuf, backpressure"]
~~~

### 11.1. Pipeline tương đối độc lập với class transport

Các handler như `LengthFieldBasedFrameDecoder`, `StringDecoder`, `SslHandler`, codec tùy biến và handler nghiệp vụ thường dựa trên giao diện `ChannelHandler`. Bởi vậy, một pipeline TCP đúng về semantics có thể được tái sử dụng giữa NIO và native nếu cùng giao thức, ngoại trừ những API hoặc socket options đặc thù.

**Đổi transport không thay thế framing:** TCP vẫn là byte stream, một lần đọc không chắc là một message. Với UDP, handler vẫn nhận datagram và phải xử lý độ dài/cấu trúc message đúng cách.

### 11.2. ByteBuf vẫn cần ownership và reference counting

Netty dùng `ByteBuf` ở nhiều đường I/O. Nếu handler tự giữ buffer sau khi callback kết thúc, phải dùng `retain()`/`release()` hoặc tạo bản sao theo hợp đồng ownership. `SimpleChannelInboundHandler<ByteBuf>` thường auto-release message đã nhận theo mặc định; chuyển message đi mà không quản lý vòng đời có thể dẫn đến leak hoặc use-after-release.

Native transport không “tự sửa” leak reference count. Cần kiểm thử handler, codec và logic đường lỗi, trong đó `EmbeddedChannel` hữu ích cho kiểm thử pipeline độc lập với socket thật.

### 11.3. TLS cũng không tự bật khi chuyển sang native

`SslHandler` hoạt động ở pipeline của TCP channel nếu được cấu hình đúng, độc lập với việc transport là NIO hay native. Native epoll/kqueue không đồng nghĩa TLS được mã hóa bằng native SSL engine; đây là hai mối quan tâm khác nhau.

Ứng dụng phải cấu hình chứng thư/trust, yêu cầu mTLS nếu cần, timeout handshake và chính sách lỗi. `channelActive` của TCP không đồng nghĩa TLS handshake đã hoàn tất và client đã xác thực.

### 11.4. Tránh chặn event loop và thiết kế backpressure

Một worker `EventLoop` có thể phục vụ nhiều child channel. Dù chọn NIO hay epoll/kqueue, callback chặn bằng JDBC, `Thread.sleep()` hoặc gọi service đồng bộ lâu sẽ làm các kết nối cùng loop chậm.

`Channel.isWritable()`, `channelWritabilityChanged()`, `WRITE_BUFFER_WATER_MARK`, queue có giới hạn và chiến lược giảm tải vẫn cần thiết. Việc chọn native transport có thể thay đổi hiệu năng I/O, nhưng không thay thế backpressure ở tầng ứng dụng.

## 12. Cách chọn thực tế cho các môi trường triển khai

| Môi trường | Điểm khởi đầu | Điều cần kiểm chứng |
|---|---|---|
| Laptop Windows, ứng dụng TCP/UDP đơn giản | NIO | Khả năng bind/connect, codec, TLS |
| Linux x86-64, native JNI đúng phiên bản | Probe epoll, chọn epoll hoặc NIO theo policy | `Epoll.isAvailable()` và class listener/client thực tế |
| Linux ARM64/container | Probe epoll sau khi đóng gói đúng kiến trúc | Native classifier ARM64, image, runtime smoke test |
| macOS trên máy phát triển | Probe kqueue | `KQueue.isAvailable()`, classifier, class channel |
| CI nhiều OS | Mode `auto` và test `nio` riêng | Fallback rõ ràng, cùng logic giao thức |
| Production yêu cầu native theo SLA đã đo | Mode bắt buộc | Fail startup khi không đáp ứng, giám sát transport được chọn |

Không nên nói native luôn nhanh hơn Java NIO. Để so sánh, cần đo trên workload tương đương: số kết nối, số message, frame size, TLS mode, CPU/memory limit, direct-memory pressure, queue, p95/p99 latency và throughput. Một cấu hình chuẩn xác về class transport là điều kiện cần cho phép thử, **chưa phải kết quả benchmark**.

## 13. Bài tập thực hành

### Bài tập 1 — Ghép đúng cặp

Điền class còn thiếu trong mỗi tình huống:

1. TCP server trên Java NIO: `NioEventLoopGroup` + __________.
2. TCP client trên Linux epoll đã khả dụng: `EpollEventLoopGroup` + __________.
3. UDP endpoint trên macOS kqueue đã khả dụng: `KQueueEventLoopGroup` + __________.
4. TCP server NIO dùng boss/worker: listener __________, accepted child thường __________.
5. TCP client Windows không có epoll/kqueue: `Bootstrap` + __________ + __________.

**Gợi ý:** sử dụng bảng ở mục 2; phân biệt server listener, client socket và datagram channel.

### Bài tập 2 — Sửa cấu hình sai

Đoạn code:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(EpollSocketChannel.class)
    .handler(myHandler);

bootstrap.connect("127.0.0.1", 9000);
~~~

Hãy nêu: (a) nguyên nhân lỗi, (b) hai cách sửa hợp lệ nếu môi trường hỗ trợ native, (c) cách quan sát class thực tế sau khi connect thành công, (d) nơi shutdown group và lý do không gọi `sync()` trong event loop.

### Bài tập 3 — Thiết kế mode auto và mode bắt buộc

Một dịch vụ TCP triển khai trên cả Linux x86-64, Linux ARM64 và Windows. Hãy viết quy tắc:

- Khi nào chọn epoll?
- Khi nào phải chọn NIO?
- Chế độ `epoll` bắt buộc phải làm gì khi unavailable?
- Làm thế nào tránh phụ thuộc cứng vào một native classifier sai kiến trúc?
- Nên log thông tin gì để chứng minh đang dùng native thật?

### Bài tập 4 — TCP và UDP trong cùng ứng dụng

Một gateway cần TCP server nhận lệnh và UDP receiver thu telemetry. Nêu bootstrap cần dùng, class channel và group cho mỗi endpoint khi runtime chọn Java NIO. Nếu runtime chọn epoll, hãy chỉ ra các class phải thay đổi. Giải thích vì sao một UDP peer không nhất thiết có accepted child channel riêng.

### Bài tập 5 — Viết smoke test

Thiết kế integration test mở TCP listener trên cổng tạm, tạo client thật và gửi một frame có length-prefix hoặc newline. Test cần:

1. Xác nhận bind future và connect future thành công;
2. Kiểm tra class parent/child/client đúng profile;
3. Xác nhận decoder và phản hồi hoạt động đúng;
4. Đóng connection/group trong `finally`;
5. Lặp lại bằng NIO và một native transport khả dụng trên nền tảng thử nghiệm.

**Phân biệt:** `EmbeddedChannel` kiểm thử logic pipeline rất hữu ích nhưng không chứng minh tổ hợp `EventLoopGroup`–`Channel` đã được đăng ký với socket thật; phần đó cần integration test.

## 14. Checklist trước khi triển khai

- [ ] Đã xác định endpoint là TCP listener, TCP client hay UDP datagram.
- [ ] Đã chọn `ServerBootstrap` hay `Bootstrap` theo đúng vai trò.
- [ ] Đã ghép `EventLoopGroup` và `Channel` cùng transport; với TCP server, cả boss và worker đều tương thích parent/child.
- [ ] Đã xác minh `Epoll.isAvailable()`/`KQueue.isAvailable()` tại runtime nếu chọn native.
- [ ] Đã đối chiếu OS/CPU, classifier JNI, classpath và phiên bản Netty trong artifact triển khai.
- [ ] Có chính sách `auto`, `nio` và native bắt buộc rõ ràng, không che lỗi bind/connect.
- [ ] Đã log mode và class `Channel`/`EventLoop` thực tế sau khi bind/connect.
- [ ] Có kiểm thử TCP/UDP với socket thật, NIO fallback và đường lỗi native không khả dụng.
- [ ] Có framing, codec, TLS và authentication đúng tầng giao thức.
- [ ] Có quản lý `ByteBuf`/reference counting, backpressure, timeout và giới hạn queue.
- [ ] Không gọi tác vụ blocking trong event loop; có kế hoạch shutdown groups và child channels.

**Điểm cần nhớ:** **Transport, EventLoopGroup và Channel class phải được chọn như một bộ tương thích**. Dùng đúng `ServerBootstrap` với server channel cho TCP listener, `Bootstrap` với socket channel cho TCP client và datagram channel cho UDP; kiểm tra native availability trước khi chọn epoll/kqueue và xác minh class thực tế sau khi khởi động. Khi tầng khởi tạo đúng, phần pipeline/codec có thể tập trung vào giao thức, bảo mật và quản lý tài nguyên thay vì xử lý lỗi đăng ký Channel do cấu hình sai.
