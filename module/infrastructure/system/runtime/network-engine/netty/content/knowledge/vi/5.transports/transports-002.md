# Epoll trên Linux và kqueue trên hệ điều hành phù hợp

> **Chương:** Transport  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Native transport epoll/kqueue của Netty, cơ chế I/O theo sự kiện, lựa chọn transport, khả năng tương thích và triển khai client/server TCP/UDP.

Netty cho phép lập trình client/server bất đồng bộ thông qua một bộ API tương đối thống nhất: **EventLoopGroup**, **Channel**, **ChannelPipeline**, **ChannelFuture** và các handler. Tuy nhiên, phía dưới các API này, cách hệ điều hành thông báo socket sẵn sàng đọc/ghi có thể khác nhau. Trên Linux, cơ chế quan trọng là **epoll**; trên macOS và một số hệ điều hành họ BSD, cơ chế tương ứng là **kqueue**.

Netty cung cấp **native transport** cho những nền tảng được hỗ trợ. Khi ứng dụng chọn đúng transport và có thư viện native tương thích, Netty có thể sử dụng epoll hoặc kqueue thay vì Java NIO Selector thông thường. Bài này tập trung giải thích bản chất, cách chọn và sử dụng chúng, những lợi ích có thể có và các giới hạn cần lưu ý khi vận hành.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, kiến thức transport là nền tảng để xây dựng client/server TCP/UDP, tổ chức pipeline codec và handler, quản lý ByteBuf/reference counting, xử lý backpressure, tích hợp TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

**Kết quả mong đợi:** Sau bài học, bạn có thể phân biệt epoll, kqueue và Java NIO; cấu hình server Netty theo hệ điều hành với fallback; giải thích vì sao readiness không đồng nghĩa dữ liệu đã được xử lý; và đưa ra tiêu chí đánh giá hiệu quả, an toàn khi dùng native transport.

## 1. Vấn đề: một luồng phục vụ nhiều socket

Giả sử một server giữ hàng chục nghìn kết nối TCP. Phần lớn thời gian, các kết nối đang chờ dữ liệu. Mô hình mỗi kết nối một luồng dùng lời gọi đọc chặn sẽ phải duy trì rất nhiều luồng, khiến chi phí bộ nhớ và chuyển ngữ cảnh tăng.

Mô hình **Reactor** thường được dùng thay thế:

1. Đăng ký các socket vào cơ chế theo dõi sự kiện I/O.
2. Một luồng EventLoop chờ hệ điều hành thông báo socket nào **có thể tiến hành** thao tác đọc/ghi.
3. EventLoop xử lý các socket sẵn sàng, phát sự kiện vào **ChannelPipeline** tương ứng.
4. Handler chạy nhanh, sau đó EventLoop quay về xử lý socket khác.

~~~mermaid
flowchart LR
    A[Socket A] --> K[Kernel readiness API]
    B[Socket B] --> K
    C[Socket C] --> K
    K --> E[Netty EventLoop]
    E --> P1[Pipeline A]
    E --> P2[Pipeline B]
    E --> P3[Pipeline C]
    P1 --> H1[Handlers A]
    P2 --> H2[Handlers B]
    P3 --> H3[Handlers C]
~~~

**Readiness** có nghĩa điều kiện I/O cần thiết được quan sát là sẵn sàng tại một thời điểm: ví dụ socket có byte để đọc, socket có trạng thái đóng cần được xử lý, hoặc buffer ghi có chỗ. Nó **không** có nghĩa toàn bộ thông điệp ứng dụng đã đến, một thao tác đọc/ghi bất kỳ luôn hoàn tất ngay, hay bên nhận đã xử lý nghiệp vụ.

Điều này cũng giải thích vì sao Netty trả về **ChannelFuture** cho thao tác bất đồng bộ. Future của lệnh ghi thành công không phải một lời xác nhận ở tầng ứng dụng rằng peer đã đọc, lưu hoặc commit dữ liệu.

## 2. Epoll trên Linux hoạt động thế nào?

**epoll** là cơ chế multiplexing I/O của Linux. Ứng dụng đăng ký các file descriptor/socket cần theo dõi với một đối tượng epoll, rồi chờ những sự kiện sẵn sàng. Ở mức hệ thống, các lời gọi thường được nhắc đến là:

| API Linux | Chức năng ở mức khái niệm |
| --- | --- |
| **epoll_create1** | Tạo đối tượng epoll để theo dõi các descriptor |
| **epoll_ctl** | Thêm, sửa hoặc xóa descriptor và loại sự kiện cần quan sát |
| **epoll_wait** | Chờ/lấy những sự kiện I/O đã sẵn sàng |

Netty che giấu phần lớn lời gọi hệ thống đó sau **EpollEventLoop**, **EpollEventLoopGroup** và các Channel như **EpollServerSocketChannel** hoặc **EpollSocketChannel**. Người viết handler vẫn nhận sự kiện qua **channelRead**, **channelActive**, **channelInactive**, và vẫn ghi bằng **writeAndFlush**.

### Level-triggered và edge-triggered

Hai kiểu thông báo thường được so sánh:

- **Level-triggered (LT):** khi điều kiện còn đúng, lần chờ tiếp theo có thể tiếp tục báo socket sẵn sàng. Ví dụ còn byte chưa đọc trong socket.
- **Edge-triggered (ET):** thông báo tập trung vào sự thay đổi trạng thái sẵn sàng. Nếu không xử lý hết dữ liệu sẵn có trước khi ngừng, ứng dụng có thể không nhận một thông báo mới như mong đợi chỉ vì dữ liệu cũ vẫn còn đó.

~~~text
Ví dụ: socket có 100 byte sẵn sàng

LT: đọc 30 byte -> còn 70 byte -> cơ chế chờ có thể tiếp tục báo readable
ET: nhận dấu hiệu readable -> cần đọc cho đến khi socket tạm hết dữ liệu
    hoặc thao tác không chặn báo chưa có thêm byte (EAGAIN/EWOULDBLOCK)
~~~

Ở mức Netty, cơ chế đọc thực tế thuộc transport và EventLoop, nên handler thông thường **không tự gọi epoll_wait, không tự viết vòng đọc tới EAGAIN**. Hãy dùng API của Netty và tránh sửa các tùy chọn kích hoạt sự kiện nếu chưa hiểu hệ quả. Native epoll có thể cung cấp tùy chọn **EpollChannelOption.EPOLL_MODE** khi phiên bản và Channel hỗ trợ; đây là tùy chọn riêng của epoll, không phải một ChannelOption dùng được trên NIO/kqueue.

**Lưu ý về độ trễ:** Epoll giúp EventLoop theo dõi nhiều descriptor hiệu quả trong những điều kiện phù hợp, nhưng không bảo đảm ứng dụng nhanh hơn chỉ vì chuyển từ NIO sang epoll. Số lượng Channel, CPU, codec, TLS, GC, bộ nhớ, cấu hình mạng và cách handler sử dụng EventLoop vẫn có thể là nút thắt chính.

## 3. Kqueue trên macOS và các hệ điều hành phù hợp

**kqueue** cung cấp cơ chế theo dõi sự kiện ở các hệ điều hành có hỗ trợ, điển hình là **macOS** và một số biến thể BSD. Lời gọi **kqueue()** tạo queue theo dõi; **kevent()** thường được dùng để đăng ký/thay đổi bộ lọc sự kiện và nhận các sự kiện đã xảy ra.

Một số khái niệm cơ bản:

| Khái niệm kqueue | Ý nghĩa |
| --- | --- |
| **kqueue()** | Tạo đối tượng hàng đợi sự kiện |
| **kevent()** | Đăng ký/thay đổi theo dõi và chờ/lấy sự kiện |
| **EVFILT_READ** | Theo dõi điều kiện có thể đọc |
| **EVFILT_WRITE** | Theo dõi điều kiện có thể ghi |
| **EV_ADD / EV_DELETE** | Bổ sung hoặc loại bỏ bộ lọc |
| **EV_CLEAR** | Một cờ có ý nghĩa đối với cách trạng thái sự kiện được xóa/ghi nhận |

Các chi tiết mức kernel và cờ kích hoạt không hoàn toàn giống epoll; không nên tự coi **EV_CLEAR** là bản sao tương đương mọi ngữ nghĩa của **EPOLLET**. Netty cung cấp những lớp native tương ứng như **KQueueEventLoopGroup**, **KQueueServerSocketChannel** và **KQueueSocketChannel** để giữ giao diện ứng dụng thống nhất.

Kqueue có thể hỗ trợ nhiều loại bộ lọc ở cấp hệ điều hành. Trong bối cảnh Netty network transport, phần cần tập trung là **socket readiness và vòng đời Channel**; không suy luận rằng mọi bộ lọc kqueue đều được Netty transport phơi bày thành API trực tiếp.

## 4. So sánh Java NIO, epoll và kqueue

| Tiêu chí | Java NIO transport | Native epoll transport | Native kqueue transport |
| --- | --- | --- | --- |
| Lớp EventLoopGroup | **NioEventLoopGroup** | **EpollEventLoopGroup** | **KQueueEventLoopGroup** |
| TCP server Channel | **NioServerSocketChannel** | **EpollServerSocketChannel** | **KQueueServerSocketChannel** |
| TCP client Channel | **NioSocketChannel** | **EpollSocketChannel** | **KQueueSocketChannel** |
| UDP Channel | **NioDatagramChannel** | **EpollDatagramChannel** | **KQueueDatagramChannel** |
| Cơ chế ở dưới | Java NIO Selector, implementation tùy JDK/OS | Native epoll trên Linux | Native kqueue trên nền tảng tương thích |
| Thư viện native đi kèm | Thông thường không cần dependency transport native riêng | Cần artifact/native library tương thích | Cần artifact/native library tương thích |
| Tùy chọn chuyên biệt | Các tùy chọn ChannelOption chuẩn phù hợp Channel | Có các option chỉ riêng epoll | Có các option chỉ riêng kqueue |
| Tính di động | Thường thuận tiện nhất khi chạy đa nền tảng | Chỉ chọn được khi epoll native khả dụng | Chỉ chọn được khi kqueue native khả dụng |
| Hiệu năng | Phụ thuộc JDK, OS, workload, cấu hình | Cần đo thực tế | Cần đo thực tế |

**Epoll và kqueue đều là cơ chế thông báo trạng thái sẵn sàng (readiness).** Chúng không biến một lệnh TCP write thành xác nhận ứng dụng đã nhận hoặc xử lý thông điệp. Chúng cũng không tự giải quyết vấn đề một handler làm việc quá lâu trên EventLoop.

### Java NIO có thể cũng sử dụng epoll/kqueue bên dưới

**NioEventLoopGroup** sử dụng **Java NIO Selector** — một API trừu tượng do JDK cung cấp. Trên nhiều bản JDK/Linux, implementation của Selector **cũng có thể dùng epoll**; trên một số JDK/macOS, nó có thể dựa vào kqueue hoặc cơ chế hệ điều hành khác. Vì vậy so sánh native epoll với NIO trên Linux **không đơn giản là “epoll so với select() cổ điển”**.

Khác biệt chính là Netty native transport có đường tích hợp và các tùy chọn chuyên biệt riêng, trong khi NIO đi qua lớp trừu tượng Selector của JDK. Cơ chế kernel thực tế của Java NIO thay đổi theo JDK và hệ điều hành. Muốn kết luận native nhanh hơn trong trường hợp nào, cần benchmark cùng workload và môi trường.

### Những nền tảng cần lưu ý

- **Linux:** epoll tồn tại ở cấp kernel, nhưng Netty native epoll chỉ khả dụng khi có bộ thư viện phù hợp với kiến trúc, môi trường chạy và phiên bản Netty.
- **macOS:** thường dùng native kqueue khi có dependency đúng cho CPU/OS; nếu không có, NIO là phương án fallback hợp lý.
- **FreeBSD/họ BSD:** có thể có kqueue ở hệ điều hành, nhưng phải kiểm tra **Netty có phát hành binary native tương thích với đúng OS/CPU/phiên bản đang dùng hay không**. Có API kqueue của kernel không đồng nghĩa Netty native transport sẵn sàng.
- **Windows:** không sử dụng epoll hay kqueue native của Netty; với ví dụ này, chọn NIO.
- **Container và WSL:** phải xét **hệ điều hành kernel thực tế, CPU, thư viện native, libc, môi trường runtime**, không chỉ tên hệ điều hành máy phát triển. Container Linux chạy trên kernel Linux có thể dùng epoll khi native library tương thích.

Chỉ căn cứ vào **os.name** để quyết định dùng native transport là chưa đủ. Trong mã sản phẩm, hãy dùng **Epoll.isAvailable()** và **KQueue.isAvailable()** rồi fallback nếu cần.

## 5. Chuẩn bị dependency native transport

Các lớp Netty chuẩn như **Bootstrap**, **ServerBootstrap**, **ChannelPipeline**, codec và handler được dùng tương tự trên mọi transport. Để **biên dịch mã Java tham chiếu cả Epoll và KQueue**, dự án phải có module Java tương ứng trên classpath. Để native thực sự hoạt động, runtime còn cần thư viện native có **classifier** phù hợp với hệ điều hành và kiến trúc CPU.

Ví dụ Maven dùng một phiên bản Netty thống nhất (thay **NETTY_VERSION** bằng phiên bản thực tế tương thích):

~~~xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>

    <!-- Chứa API Java của native epoll transport. -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>

    <!-- Chứa API Java của native kqueue transport. -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-kqueue</artifactId>
        <version>NETTY_VERSION</version>
    </dependency>
</dependencies>
~~~

Thêm binary native **theo môi trường triển khai**. Chẳng hạn, một artifact thường dùng cho Linux x86-64:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <version>NETTY_VERSION</version>
    <classifier>linux-x86_64</classifier>
</dependency>
~~~

Ví dụ macOS chạy trên Apple Silicon:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-kqueue</artifactId>
    <version>NETTY_VERSION</version>
    <classifier>osx-aarch_64</classifier>
</dependency>
~~~

Các classifier này là **ví dụ phổ biến**, không phải danh sách hỗ trợ đầy đủ hay cam kết cho mọi bản Netty. Tên artifact, native binaries sẵn có và quan hệ dependency có thể khác giữa các dòng phiên bản. Khi build sản phẩm, kiểm tra kho phát hành thực tế của đúng **Netty version + OS + CPU**; với Linux ARM64 hoặc macOS x86-64, chọn classifier tương ứng nếu phiên bản cung cấp. Nếu ứng dụng đóng gói cho nhiều nền tảng, dùng profile/điều kiện build phù hợp hoặc phân phối các runtime artifact cần thiết.

**Quy tắc:** Các module Netty nên dùng cùng phiên bản và cùng nhánh tương thích. Trộn các phiên bản của **netty-common**, **netty-transport**, **netty-handler** và native artifacts có thể gây lỗi liên kết lớp, lỗi runtime hoặc thất bại khi tải native library.

## 6. Chọn native transport có fallback bằng Java

Ví dụ dưới đây minh họa một **TCP echo server Netty**. Nó ưu tiên epoll nếu khả dụng; nếu không, thử kqueue; cuối cùng dùng NIO. Cả ba đường đi dùng **cùng pipeline nghiệp vụ**, nên thay transport mà không cần viết lại decoder hoặc handler.

Ví dụ dùng API Netty thuộc nhánh **4.1.x**; đảm bảo compile classpath có các lớp native tương ứng như phần dependency ở trên. Kiểu fallback khi native binary không tải được dựa vào **isAvailable()**; nếu thiếu cả module Java ở compile/runtime classpath, bạn phải bổ sung dependency hoặc dùng cấu trúc build riêng cho nền tảng.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ServerChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NativeTransportEchoServer {
    private static final class Selected {
        final String name;
        final EventLoopGroup boss;
        final EventLoopGroup workers;
        final Class<? extends ServerChannel> serverChannelType;

        Selected(String name, EventLoopGroup boss, EventLoopGroup workers,
                 Class<? extends ServerChannel> serverChannelType) {
            this.name = name;
            this.boss = boss;
            this.workers = workers;
            this.serverChannelType = serverChannelType;
        }
    }

    private static Selected chooseTransport() {
        if (Epoll.isAvailable()) {
            return new Selected("epoll",
                new EpollEventLoopGroup(1),
                new EpollEventLoopGroup(),
                EpollServerSocketChannel.class);
        }
        if (KQueue.isAvailable()) {
            return new Selected("kqueue",
                new KQueueEventLoopGroup(1),
                new KQueueEventLoopGroup(),
                KQueueServerSocketChannel.class);
        }
        return new Selected("nio",
            new NioEventLoopGroup(1),
            new NioEventLoopGroup(),
            NioServerSocketChannel.class);
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       future.cause().printStackTrace();
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Selected selected = chooseTransport();
        System.out.println("Transport: " + selected.name);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(selected.boss, selected.workers)
                .channel(selected.serverChannelType)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            // Chỉ chờ ở main, không sync() trong callback EventLoop.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Listening on 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            selected.boss.shutdownGracefully().syncUninterruptibly();
            selected.workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Nếu có công cụ **netcat**, sau khi chạy server, mở terminal khác và nhập:

~~~text
nc 127.0.0.1 8080
xin chao
echo: xin chao
~~~

Bạn cũng có thể mở nhiều kết nối tới server và gửi các dòng khác nhau. Cùng một ứng dụng sẽ in ra **Transport: epoll**, **Transport: kqueue** hoặc **Transport: nio** tùy khả năng thực tế của runtime.

### Vì sao EventLoopGroup và Channel phải cùng họ?

Mỗi nhóm EventLoop có cách đăng ký và xử lý sự kiện I/O dành cho loại Channel tương ứng:

~~~text
EpollEventLoopGroup  <-> EpollServerSocketChannel / EpollSocketChannel
KQueueEventLoopGroup <-> KQueueServerSocketChannel / KQueueSocketChannel
NioEventLoopGroup    <-> NioServerSocketChannel / NioSocketChannel
~~~

Không nên trộn **EpollEventLoopGroup** với **NioServerSocketChannel** hoặc dùng **NioEventLoopGroup** cho **KQueueSocketChannel**; các kiểu transport này không được thiết kế để đăng ký chéo tùy ý. Nguyên tắc tương tự áp dụng với nhóm boss/worker: khi server dùng native transport, các Channel con được nhận phải đăng ký vào worker group tương thích.

**ChannelPipeline không đổi:** LineBasedFrameDecoder đóng khung dòng byte TCP; StringDecoder chuyển ByteBuf thành String; EchoHandler xử lý nghiệp vụ; StringEncoder mã hóa String outbound. ByteBuf ownership, thứ tự handler và hành vi ghi bất đồng bộ vẫn cần tuân thủ như khi dùng NIO.

### Lựa chọn rõ ràng hay tự động?

Trong môi trường sản xuất, có thể cho phép cấu hình **transport=nio|epoll|kqueue|auto**:

- **auto:** dùng native khi có thể, fallback NIO; phù hợp công cụ và ứng dụng cần chạy đa nền tảng.
- **epoll/kqueue bắt buộc:** nếu native không khả dụng, báo lỗi khởi động kèm nguyên nhân để tránh vô tình chạy khác yêu cầu vận hành.
- **nio:** hữu ích khi cần một baseline ổn định hoặc khi native transport chưa được xác minh trên nền tảng đích.

Khi cần biết vì sao native không tải được, kiểm tra **Epoll.unavailabilityCause()** hoặc **KQueue.unavailabilityCause()** trong nhánh không khả dụng và ghi log nguyên nhân có kiểm soát. Không cần log stack trace thất bại của một transport không phù hợp với hệ điều hành mỗi khi ứng dụng khởi động thành công nhờ fallback.

## 7. Native transport có áp dụng cho client và UDP không?

Có. Việc chọn transport không chỉ dành cho server TCP. Với **Bootstrap** dành cho client TCP, cần chọn EventLoopGroup và Channel phù hợp:

| Tình huống | Java NIO | Linux epoll | Kqueue tương thích |
| --- | --- | --- | --- |
| TCP client | **NioSocketChannel** | **EpollSocketChannel** | **KQueueSocketChannel** |
| TCP server lắng nghe | **NioServerSocketChannel** | **EpollServerSocketChannel** | **KQueueServerSocketChannel** |
| UDP datagram | **NioDatagramChannel** | **EpollDatagramChannel** | **KQueueDatagramChannel** |

Ví dụ TCP client **chỉ dùng epoll trên Linux khi native khả dụng**. Client kết nối với echo server ở mục 6, gửi một dòng, in phản hồi rồi đóng kênh:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class EpollEchoClient {
    public static void main(String[] args) throws InterruptedException {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Epoll native không khả dụng", Epoll.unavailabilityCause());
        }

        EventLoopGroup group = new EpollEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(EpollSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String reply) {
                                    System.out.println("Server: " + reply);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    error.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel channel = bootstrap.connect("127.0.0.1", 8080)
                                       .sync().channel();
            channel.writeAndFlush("xin chao\n").sync();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Client dùng cặp **EpollEventLoopGroup + EpollSocketChannel**. Các lệnh **sync()** trong ví dụ chỉ chạy ở luồng **main** để đơn giản hóa chương trình chạy một lần; handler nhận phản hồi vẫn chạy bất đồng bộ trên EventLoop và không chờ blocking. Với client giữ kết nối lâu, nên xử lý connect/write future bằng listener, quản lý retry và chỉ shutdown group khi ứng dụng kết thúc.

**UDP:** Với datagram, pipeline thường nhận **DatagramPacket** có địa chỉ người gửi và nội dung ByteBuf. UDP bảo toàn ranh giới datagram nhưng không đảm bảo giao hàng, thứ tự hoặc không trùng lặp. Chuyển từ NioDatagramChannel sang EpollDatagramChannel/KQueueDatagramChannel không bổ sung các bảo đảm này. Nếu ứng dụng cần xác nhận, retry, chống trùng hay sequencing, phải thiết kế ở tầng giao thức.

**Unix domain socket:** Một số native transport của Netty hỗ trợ Channel dành cho Unix domain socket với API riêng. Khả năng hỗ trợ phụ thuộc transport, OS và phiên bản Netty; không mặc định coi chúng là drop-in replacement của TCP qua địa chỉ IP.

## 8. Native options: chỉ dùng khi có căn cứ

Epoll và kqueue có thể cho phép cấu hình một số tính năng ở mức socket/OS mà transport Java NIO thông thường không phơi bày theo cùng cách. Ví dụ, một số bản Netty epoll hỗ trợ **EpollChannelOption** cho những hành vi như **EPOLL_MODE** hoặc tùy chọn socket Linux đặc thù.

Khi sử dụng:

1. Kiểm tra **đúng loại Channel** và API của phiên bản Netty đã chọn.
2. Xác minh **kernel/OS** có thực thi tùy chọn đó như mong muốn.
3. Áp dụng vào **ServerBootstrap.option(...)** cho socket lắng nghe hoặc **childOption(...)** cho socket kết nối mới, tùy mục đích.
4. Giữ fallback hoặc cấu hình thay thế khi chạy NIO/kqueue.
5. Đo hiệu quả dưới workload của ứng dụng thay vì bật mọi tùy chọn tối ưu hóa theo cảm tính.

Một ví dụ về **SO_REUSEPORT** (khi OS, Netty version và loại Channel cung cấp hỗ trợ) là cho phép nhiều socket phù hợp cùng bind một địa chỉ/cổng theo cơ chế của kernel. Đây không phải tùy chọn có thể đặt tùy ý bằng một cờ socket chung trong mọi môi trường; khi sử dụng cần xác minh điều kiện bind, quyền và phân phối kết nối.

**Thận trọng:** Native transport thường cung cấp thêm khả năng nhưng không tự động bảo đảm hành vi giống nhau trên mọi kernel. Tránh coi tên option tương tự trên các transport là bằng chứng ngữ nghĩa giống hệt.

## 9. EventLoop, ByteBuf và backpressure không thay đổi trách nhiệm

### EventLoop vẫn phải được giữ thông thoáng

Một EventLoop của epoll hoặc kqueue có thể phục vụ nhiều Channel. Nếu **channelRead** gọi SQL đồng bộ, chờ HTTP blocking, **Thread.sleep()** hay **Future.sync()**, EventLoop đang chờ thay vì xử lý kết nối khác. Native transport **không làm các thao tác blocking đó trở nên bất đồng bộ**.

Nếu cần xử lý nghiệp vụ blocking, offload sang executor có giới hạn, quan sát hàng đợi và trả kết quả qua ChannelFuture/pipeline. Đối với callback nặng CPU, cần cân nhắc số worker, bộ xử lý, batch và khối lượng công việc. Chỉ tăng số luồng EventLoop có thể làm tăng contention mà không giải quyết phần gây chậm.

### ByteBuf vẫn dùng reference counting

Netty dùng **ByteBuf** với mô hình quyền sở hữu rõ ràng; nhiều trường hợp có reference count. Khi handler nhận ByteBuf:

- **Chuyển tiếp** bằng **ctx.fireChannelRead(msg)** thì nhường quyền xử lý cho downstream.
- **Tiêu thụ** buffer và không bàn giao cho nơi khác thì release đúng lúc.
- **Giữ lại** sau callback hay truyền sang đường ghi khác thì retain hoặc sao chép tùy hợp đồng.
- Với **SimpleChannelInboundHandler<ByteBuf>**, mặc định handler tự giải phóng thông điệp sau **channelRead0**; không được dùng buffer sau auto-release nếu không retain.

Native transport không làm thay đổi quy tắc ownership này. Rò rỉ ByteBuf direct/pooled có thể khiến ứng dụng hết bộ nhớ ngay cả khi GC heap bình thường.

### Backpressure vẫn cần kiểm soát

Khi phía nhận đọc chậm, **writeAndFlush** bất đồng bộ không có nghĩa bạn được xếp hàng vô hạn. Kênh có thể chuyển sang trạng thái **không writable** khi pending outbound bytes vượt ngưỡng cấu hình; theo dõi **Channel.isWritable()**, **channelWritabilityChanged** và **WriteBufferWaterMark**.

Một chính sách thường dùng: giới hạn số thông điệp đang chờ, tạm giảm nguồn sản xuất dữ liệu, khôi phục khi Channel writable, và gắn deadline cho từng request. Nếu ứng dụng dùng **AUTO_READ=false** để giảm tải inbound, phải thiết kế lúc gọi **read()** hoặc bật đọc lại; nếu không, kết nối có thể đứng yên.

### TLS vẫn thuộc pipeline

TLS thường được xử lý qua **SslHandler**. Với inbound, byte mã hóa đi qua SslHandler trước các decoder ứng dụng; với outbound, phản hồi cần đi qua encoder ứng dụng rồi SslHandler trước khi tới socket.

**Channel active** không nhất thiết là handshake TLS đã thành công. Kiểm tra **handshakeFuture**, timeout, xác thực peer và lỗi TLS riêng. So sánh hiệu năng NIO/epoll/kqueue phải giữ cấu hình TLS tương đương, vì chi phí mã hóa và handshake có thể lớn hơn khác biệt giữa các transport.

## 10. Chẩn đoán khi native transport không khả dụng

Một server chạy tốt trên máy phát triển nhưng chọn NIO hoặc không khởi động native trên server khác có thể do:

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| **Epoll.isAvailable() == false** trên Linux | Thiếu native artifact, CPU/classifier sai, thư viện không tải được, môi trường hạn chế | Kiểm tra **unavailabilityCause()**, dependency và runtime |
| **KQueue.isAvailable() == false** trên macOS | Artifact native sai kiến trúc, binary không tương thích, thiếu phụ thuộc | Kiểm tra classifier, OS/CPU thực tế và nguyên nhân tải |
| **UnsatisfiedLinkError** hoặc lỗi tải JNI | Native binary vắng mặt/không tương thích, bị chặn khi load hoặc thư mục tạm có vấn đề | Kiểm tra bản phân phối và môi trường load native |
| **NoClassDefFoundError / NoSuchMethodError** | Thiếu module Java native hoặc xung đột phiên bản Netty | Rà soát dependency tree và thống nhất phiên bản |
| Server khởi động với NIO nhưng không như kỳ vọng | Fallback chạy do native không khả dụng | Log transport được chọn, xác minh mục tiêu deploy |
| **IllegalArgumentException** khi đăng ký Channel | EventLoopGroup và Channel không tương thích hoặc option không hỗ trợ | Ghép đúng transport family và loại Channel |
| Throughput giảm sau khi chuyển native | Workload/bộ nhớ/CPU/TLS/backpressure hoặc cấu hình khác | Benchmark có kiểm soát, tìm nút thắt bằng metric |

Khi fallback thành công, ứng dụng nên ghi lại **transport đã chọn** và nguyên nhân không dùng native ở mức log phù hợp. Nếu native là yêu cầu bắt buộc, cấu hình chế độ strict để ứng dụng báo lỗi rõ ràng ngay khi khởi động.

### Khó khăn riêng của triển khai container

Đừng chỉ xem kiến trúc CPU của máy build. Image chạy có thể dựa trên một họ **libc** khác, hoặc được deploy lên CPU khác so với máy CI. JNI/native library, quyền tải thư viện và cơ chế trích xuất file tạm có thể ảnh hưởng đến khả năng sử dụng native transport. Dùng **isAvailable()** trên chính môi trường runtime và kiểm tra log gốc trước khi suy luận rằng epoll/kqueue gặp lỗi kernel.

## 11. Đánh giá hiệu năng đúng cách

Epoll và kqueue có tiềm năng giảm một số chi phí I/O trên những nền tảng phù hợp, nhưng không có công thức rằng **native luôn nhanh hơn NIO**. Khi benchmark, cần giữ các điều kiện tương đương:

| Nhóm chỉ số | Điều nên đo |
| --- | --- |
| Khối lượng | Kết nối đồng thời, yêu cầu/giây, byte/giây, kích thước thông điệp |
| Độ trễ | p50/p95/p99 end-to-end, độ trễ kết nối và thời gian ghi/đọc |
| Tài nguyên | CPU process và kernel, RAM heap/direct, GC, số thread |
| Độ ổn định | Timeout, connection reset, lỗi ghi/đọc, hàng đợi outbound |
| EventLoop | Thời gian callback, độ trễ tác vụ được lên lịch, mức tải mỗi EventLoop |
| Vận hành | Khả năng tái hiện, cách build và deploy native libraries, fallback |

Thực hiện lần lượt trên cùng máy/JDK, cùng codec, số luồng, cấu hình TCP/TLS, client generator và thời gian chạy. Tạo đủ tải để thấy điểm bão hòa; nếu client sinh tải là nút thắt, kết quả đo server sẽ gây hiểu nhầm. Quan sát cả tail latency và lỗi khi quá tải, không chỉ throughput trung bình.

Các yếu tố thường quan trọng hơn transport được chọn: handler chặn EventLoop, frame decoder xử lý dữ liệu quá lớn, bộ nhớ ByteBuf bị giữ, ghi mà không điều tiết, giới hạn kernel/socket, TLS hoặc độ trễ của cơ sở dữ liệu.

## 12. Kiểm thử transport và pipeline

### Unit test logic pipeline không phụ thuộc OS

Để kiểm tra framing và codec, dùng **EmbeddedChannel**. Ví dụ JUnit 5:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TransportIndependentPipelineTest {
    @Test
    void decodesOnlyWhenLineIsComplete() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertTrue(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));
            assertEquals("xin chao", channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test trên kiểm tra hợp đồng của decoder/pipeline: một dòng TCP bị chia thành nhiều mảnh vẫn phải được ghép lại đúng. **EmbeddedChannel không dùng epoll/kqueue thật** và không chứng minh native transport có thể tải hoặc hoạt động trên máy deploy.

### Integration test cần thực hiện trên hệ điều hành đích

1. **Linux có native:** xác nhận **Epoll.isAvailable()**, khởi động **EpollEventLoopGroup + EpollServerSocketChannel**, kết nối client thật, gửi nhiều frame chia nhỏ và kiểm tra response.
2. **macOS hoặc hệ phù hợp:** tương tự với **KQueue.isAvailable()**, KQueueEventLoopGroup và KQueueServerSocketChannel.
3. **Fallback:** chạy khi native library không có/không khả dụng nhưng module Java vẫn tồn tại, xác nhận NIO khởi động và giao thức không đổi.
4. **Lỗi kết nối và đóng socket:** thử connect timeout, server đóng bất ngờ, ghi khi peer đọc chậm, TLS handshake lỗi; kiểm tra future và dọn pending request.
5. **Rò rỉ và backpressure:** chạy tải đủ lâu, theo dõi direct memory, ByteBuf leak detector, writable state và pending outbound bytes.
6. **UDP:** nếu dùng DatagramChannel, kiểm tra datagram lớn/sai định dạng, gói mất/trùng/đảo thứ tự do môi trường test chủ động tạo, và hành vi retry ở tầng ứng dụng.

Nếu môi trường CI không có OS/native tương ứng, có thể **bỏ qua có chủ đích** những integration test chỉ dành cho OS đó, nhưng cần chạy chúng ở môi trường đích trước khi kết luận tính tương thích. Test đơn vị với EmbeddedChannel nên vẫn chạy trên mọi nền tảng.

## 13. Lỗi hiểu sai thường gặp

| Nhận định sai | Cách hiểu chính xác |
| --- | --- |
| “Epoll là bất đồng bộ, còn kqueue là đồng bộ.” | Cả hai là cơ chế event readiness; Netty trình bày API bất đồng bộ trên chúng. |
| “Có Linux thì chắc chắn Epoll.isAvailable() luôn true.” | Netty còn cần native binary/classifier/runtime phù hợp. |
| “Chọn epoll là mọi handler sẽ tự chạy song song.” | Callback trên một EventLoop vẫn chia sẻ luồng và cần nhanh. |
| “Native transport thay đổi logic TCP framing.” | TCP vẫn là dòng byte; phải dùng framing và codec như thường. |
| “writeFuture thành công nghĩa client đã xử lý.” | Future phản ánh thao tác I/O của Netty, không xác nhận nghiệp vụ đầu xa. |
| “Kqueue dùng ở bất kỳ OS nào có kqueue API.” | Native transport còn phụ thuộc binary Netty hỗ trợ OS/CPU cụ thể. |
| “Đổi sang native giải quyết tự động backpressure.” | Ứng dụng vẫn phải giới hạn outbound queue và điều tiết tải. |
| “Mọi native option đều portable giữa epoll, kqueue và NIO.” | Mỗi transport có tập option và ngữ nghĩa hỗ trợ riêng. |
| “EmbeddedChannel đã kiểm thử được epoll/kqueue.” | EmbeddedChannel kiểm tra pipeline trong bộ nhớ; native cần integration test trên OS thật. |

## 14. Bài thực hành và câu hỏi tự đánh giá

1. Vẽ đường đi dữ liệu từ socket Linux qua **epoll → EpollEventLoop → ChannelPipeline** tới handler nghiệp vụ. Đâu là thông báo **readiness**, đâu là phản hồi ứng dụng?
2. Trình bày sự khác nhau giữa **level-triggered** và **edge-triggered**. Vì sao vòng đọc không chặn phải chú ý điều kiện hết dữ liệu khi dùng edge-triggering?
3. Nêu các cặp **EventLoopGroup** và **Channel class** hợp lệ cho server/client TCP trên Linux, macOS và NIO.
4. Sửa ví dụ server để khi cấu hình **transport=epoll** nhưng native không khả dụng, ứng dụng báo lỗi kèm **Epoll.unavailabilityCause()** thay vì fallback.
5. Chạy ví dụ với NIO và native trên cùng Linux, đo p95 latency, CPU và throughput khi có nhiều kết nối idle; sau đó lặp lại với tải lớn và so sánh.
6. Xây dựng UDP echo bằng **NioDatagramChannel** rồi thay bằng native datagram tương ứng; giải thích những bảo đảm giao hàng nào **không** thay đổi.
7. Đưa một tác vụ blocking 2 giây vào handler và quan sát tác động tới nhiều kết nối dùng chung EventLoop. Cần sửa kiến trúc ở đâu?
8. Một ứng dụng chạy trên Linux ARM64 nhưng chỉ đóng gói native classifier dành cho Linux x86-64. Dự đoán kết quả của **Epoll.isAvailable()**, hướng chẩn đoán và hành vi fallback an toàn.

**Ghi nhớ:** Epoll trên Linux và kqueue trên các hệ điều hành tương thích giúp Netty nhận sự kiện I/O bằng cơ chế native của hệ điều hành. Ứng dụng vẫn dùng Channel, EventLoop và pipeline quen thuộc; điều cần thay là **cặp EventLoopGroup/Channel**, thư viện native và cấu hình phù hợp môi trường. Chọn transport dựa trên **khả năng runtime thực tế**, kiểm chứng bằng integration test và đo hiệu năng có kiểm soát; luôn giữ đúng nguyên tắc không chặn EventLoop, quản lý ByteBuf và backpressure.
