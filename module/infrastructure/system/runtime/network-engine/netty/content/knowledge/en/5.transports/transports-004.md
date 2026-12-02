# Kiểm tra native transport thực sự khả dụng

> **Chương: Transport**  
> **Ngữ cảnh:** Module `RUNTIME_NETWORK_ENGINE_NETTY` hướng đến xây client/server mạng bất đồng bộ với Netty. Khi chọn transport cho `EventLoopGroup` và `Channel`, cần kiểm tra khả năng dùng epoll/kqueue ngay trong môi trường chạy, đồng thời giữ khả năng dùng Java NIO. Các kiến thức về pipeline, codec, `ByteBuf`, backpressure, TLS và tránh chặn event loop vẫn áp dụng cho mọi transport.

## 1. “Hỗ trợ native transport” và “đang dùng native transport” là hai điều khác nhau

Netty có nhiều transport thực hiện cùng các giao diện mức cao như `EventLoopGroup` và `Channel`. Những lựa chọn thường gặp cho ứng dụng TCP/UDP là:

| Transport | Nơi thường dùng | EventLoopGroup | TCP server Channel |
|---|---|---|---|
| Java NIO | Java trên nhiều hệ điều hành | `NioEventLoopGroup` | `NioServerSocketChannel` |
| Native epoll | Linux được hỗ trợ | `EpollEventLoopGroup` | `EpollServerSocketChannel` |
| Native kqueue | macOS và một số hệ BSD được hỗ trợ | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` |

Đối với TCP client, các Channel tương ứng là `NioSocketChannel`, `EpollSocketChannel` và `KQueueSocketChannel`. Đối với UDP là `NioDatagramChannel`, `EpollDatagramChannel` và `KQueueDatagramChannel` nếu transport/phiên bản cụ thể cung cấp và hỗ trợ loại Channel ấy.

Native epoll/kqueue cho phép Netty dùng cơ chế I/O của hệ điều hành thông qua thư viện native. Nhưng **chỉ chạy Linux/macOS, hoặc chỉ thấy dependency trong file build, chưa chứng minh native transport khả dụng**.

Cần phân biệt bốn mức:

1. **Có class trên classpath:** ứng dụng tải được `io.netty.channel.epoll.Epoll` hoặc `io.netty.channel.kqueue.KQueue` và các class transport liên quan.
2. **Native library có thể tải và khởi tạo:** `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` trả về `true` ngay trong JVM/container đang chạy.
3. **Ứng dụng thực sự chọn và khởi tạo transport đó:** bootstrap dùng đúng cặp `EventLoopGroup` và `Channel`; listener/client đăng ký và bind/connect thành công.
4. **Transport đáp ứng yêu cầu vận hành:** kiểm thử lưu lượng, TLS, reconnect, ByteBuf, backpressure và các giới hạn tài nguyên trên đúng môi trường triển khai.

Một hệ thống ở mức (2) chưa chắc đạt (3): epoll có thể khả dụng nhưng mã khởi động vẫn tạo `NioEventLoopGroup` và `NioServerSocketChannel`. Mức (3) cũng chưa nói transport nào nhanh hơn: điều đó phải xác minh bằng số liệu trên workload cụ thể.

## 2. Những điều kiện quyết định khả năng dùng native transport

Netty dùng thư viện native được đóng gói theo nền tảng. Những điều kiện sau **đều** có thể ảnh hưởng:

| Điều kiện | Ví dụ | Hậu quả nếu không đúng |
|---|---|---|
| Hệ điều hành và kernel | epoll trên Linux; kqueue trên macOS/FreeBSD được hỗ trợ | Không có API native phù hợp |
| Kiến trúc CPU | `x86_64`, `aarch_64` tùy bản phát hành | Không nạp được thư viện đúng kiến trúc |
| Artifact và classifier | `linux-x86_64` khác `linux-aarch_64` | Thiếu hoặc nạp sai thư viện JNI |
| Phiên bản Netty | Các module `netty-common`, `netty-buffer`, transport, native | Xung đột class/native ABI hoặc API |
| Phân phối JVM và môi trường thực tế | JDK, image Docker, libc, quyền hệ thống | Native load/initialization thất bại |
| Cách đóng gói | Thin JAR, fat JAR, shaded JAR, container image | File native resource có thể bị bỏ sót |
| Vòng đời ứng dụng | Dùng đúng group/channel và cleanup | Có native nhưng code vẫn dùng NIO hoặc khởi động lỗi |

**Kiểm tra tại nơi sẽ chạy ứng dụng.** Kết quả trên laptop không thay thế cho kết quả trong Docker image, Kubernetes pod, server ARM64 hoặc một môi trường CI khác. Container chia sẻ kernel với host nhưng có filesystem, thư viện hệ thống, kiến trúc image và quyền chạy riêng.

Một số cặp artifact/classifier hay gặp trong hệ sinh thái Netty 4.1.x:

| Hệ nền minh họa | Transport | Classifier thường gặp |
|---|---|---|
| Linux x86-64 | epoll | `linux-x86_64` |
| Linux ARM64 | epoll | `linux-aarch_64` |
| macOS Intel | kqueue | `osx-x86_64` |
| macOS Apple Silicon | kqueue | `osx-aarch_64` |
| Windows | Java NIO | Không có epoll/kqueue tương ứng |

Tên classifier, cách chia module và phạm vi hệ điều hành hỗ trợ cần đối chiếu **đúng phiên bản Netty đang dùng**. Bảng minh họa không thay thế kiểm tra artifact có thật và kiểm tra `isAvailable()` khi khởi động.

Không gộp io_uring vào giả định “Netty native luôn có”: io_uring tùy dòng phiên bản, module và mức hỗ trợ riêng. Bài này tập trung vào hai lựa chọn epoll và kqueue đã quen thuộc với Netty 4.1.x.

## 3. API chính thức để kiểm tra epoll và kqueue

Các điểm kiểm tra có ý nghĩa trực tiếp là:

- `Epoll.isAvailable()`: Netty báo epoll có thể sử dụng trong JVM hiện tại.
- `Epoll.unavailabilityCause()`: nguyên nhân khi epoll không sẵn sàng, hữu ích để chẩn đoán.
- `KQueue.isAvailable()` và `KQueue.unavailabilityCause()`: tương tự cho kqueue.

Đừng chỉ viết:

~~~java
boolean nativeEnabled =
    System.getProperty("os.name").toLowerCase().contains("linux");
~~~

Cách này chỉ suy đoán hệ điều hành, bỏ qua kiến trúc CPU, dependency, thư viện JNI và giới hạn của môi trường chạy.

### 3.1. Chương trình kiểm tra đơn giản

Ví dụ dùng API Netty 4.1.x, khi project đã có các class `Epoll` và `KQueue` trong classpath:

~~~java
import io.netty.channel.epoll.Epoll;
import io.netty.channel.kqueue.KQueue;

public final class NativeTransportProbe {
    public static void main(String[] args) {
        System.out.println(
            "OS=" + System.getProperty("os.name")
            + "; arch=" + System.getProperty("os.arch")
            + "; Java=" + System.getProperty("java.version")
        );

        boolean epoll = Epoll.isAvailable();
        boolean kqueue = KQueue.isAvailable();

        System.out.println("epoll available=" + epoll);
        if (!epoll) {
            System.out.println(
                "epoll reason=" + summarize(Epoll.unavailabilityCause()));
        }

        System.out.println("kqueue available=" + kqueue);
        if (!kqueue) {
            System.out.println(
                "kqueue reason=" + summarize(KQueue.unavailabilityCause()));
        }
    }

    private static String summarize(Throwable cause) {
        return cause == null
            ? "No cause reported"
            : cause.getClass().getName() + ": " + cause.getMessage();
    }
}
~~~

Ví dụ kết quả **giả định** trên một máy Linux có native epoll load thành công:

~~~text
OS=Linux; arch=amd64; Java=17.x
epoll available=true
kqueue available=false
kqueue reason=<lý do không được hỗ trợ hoặc nạp thư viện thất bại>
~~~

Kết quả giả định khi thiếu native library có thể có dạng:

~~~text
epoll available=false
epoll reason=java.lang.UnsatisfiedLinkError: ...
~~~

Không suy diễn nguyên nhân chỉ từ kiểu ngoại lệ; **xem thông điệp và chuỗi cause thực tế**. Cũng không nên coi một kết quả `false` trên Windows/macOS đối với epoll là lỗi triển khai: đó thường là kết quả bình thường nếu ứng dụng có fallback NIO.

**Điều kiện để đoạn code compile/run:** những class `Epoll` và `KQueue` phải có trên classpath. Nếu chỉ đưa JAR NIO vào project và không có class native transport, việc tham chiếu trực tiếp có thể dẫn đến lỗi biên dịch hoặc `NoClassDefFoundError`. Trong cấu hình native là tùy chọn hoàn toàn, cần bảo đảm class transport được đóng gói để probe, hoặc cách ly việc probe/khởi tạo trong module tích hợp tùy chọn rồi chọn NIO khi module ấy không có.

### 3.2. Khi `isAvailable() == false`, làm gì tiếp?

Không ném lỗi rồi dừng mọi JVM chỉ vì một native transport không hỗ trợ nền tảng hiện tại. Hãy xác định **chính sách triển khai**:

- **Chế độ tự động (`auto`):** ghi nhận nguyên nhân, chọn native nếu có và hợp lệ; nếu không thì chọn NIO.
- **Chế độ bắt buộc (`epoll` hoặc `kqueue`):** nếu chưa khả dụng, dừng startup với lỗi có ngữ cảnh. Tránh âm thầm chạy NIO khi SLA hoặc hành vi đặc thù phụ thuộc native.
- **Chế độ NIO (`nio`):** chọn NIO chủ động để kiểm thử/fallback hoặc đảm bảo khả năng chạy trên nhiều hệ điều hành.

Điều quan trọng là log **transport được chọn**, chứ không chỉ log kết quả probe.

## 4. Kiểm tra dependency và native classifier

Ứng dụng có thể dùng `NioEventLoopGroup` chỉ với các module Netty phổ thông; epoll/kqueue cần các module transport tương ứng và thư viện native đúng nền tảng.

### 4.1. Phân biệt class Java và file thư viện native

Một artifact chứa Java class giúp project **biên dịch** lời gọi `Epoll.isAvailable()`, nhưng chưa chắc chứa file JNI để hệ điều hành tải. Ngược lại, một native classifier JAR cần tương thích với các Java class/Netty modules đang dùng.

Ví dụ về các artifact cần nhận diện (tùy phiên bản):

~~~text
io.netty:netty-transport-native-epoll
io.netty:netty-transport-native-kqueue
io.netty:netty-transport-classes-epoll
io.netty:netty-transport-classes-kqueue
io.netty:netty-transport
io.netty:netty-common
~~~

Với một số phiên bản Netty 4.1, Java class được chia thành các artifact `netty-transport-classes-*`, còn thư viện JNI đi cùng artifact native có classifier. Vì vậy, hãy xem **dependency tree thực tế**, không phỏng đoán từ một tên artifact. Dùng cùng Netty BOM/phiên bản thống nhất cho các module để tránh xung đột.

Ví dụ một khai báo Maven với native library cho Linux x86-64, minh họa cấu trúc (thay `YOUR_NETTY_VERSION` bằng phiên bản đang dùng):

~~~xml
<dependency>
  <groupId>io.netty</groupId>
  <artifactId>netty-transport-native-epoll</artifactId>
  <version>YOUR_NETTY_VERSION</version>
  <classifier>linux-x86_64</classifier>
</dependency>
~~~

Tương tự, với kqueue trên macOS ARM64, dùng artifact `netty-transport-native-kqueue` và classifier `osx-aarch_64` **nếu** phiên bản đã chọn phát hành artifact đó. Các artifact class và dependency chung vẫn cần được giải quyết đúng bởi hệ thống build.

Đừng cứng mã một classifier cho mọi máy. Một ứng dụng chạy cả Linux x86-64 và ARM64 cần chiến lược đóng gói/triển khai tương ứng: build image theo kiến trúc, khai báo các classifier được hỗ trợ hoặc dùng profile/runtime packaging phù hợp.

### 4.2. Cách xác minh trên dự án có build system

Trên Maven, có thể kiểm tra dependency sau khi ứng dụng đã được cấu hình:

~~~bash
mvn dependency:tree -Dincludes=io.netty
~~~

Trên Gradle, có thể xem runtime classpath:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Các lệnh chỉ mang tính hướng dẫn khi tự thực hành trong dự án, **không phải bằng chứng** đã chạy thành công trong bài học này. Điều cần kiểm tra là artifact native/classifier thật sự nằm trong **runtime classpath**, không chỉ test classpath hoặc compile classpath.

Với JAR có sẵn, có thể liệt kê nội dung để xem resource JNI:

~~~bash
jar tf path/to/netty-transport-native-epoll-PLATFORM.jar
~~~

Tên resource và cấu trúc JAR thay đổi theo bản phát hành. Không nên dựa vào một đường dẫn duy nhất được đoán trước; nếu nghi thiếu native library, đối chiếu nội dung classifier JAR với log `unavailabilityCause()`.

### 4.3. Fat JAR, shaded JAR và container image

Khi đóng gói tất cả dependency vào một JAR lớn, build plugin có thể xử lý sai hoặc bỏ qua tài nguyên native. Một ứng dụng chạy tốt qua IDE nhưng thất bại từ artifact deploy thường cần kiểm tra:

1. Thư viện native có còn trong artifact sau đóng gói không?
2. Có nhiều phiên bản Netty cạnh tranh trên runtime classpath không?
3. Plugin shade/relocation có đổi package hoặc phá cơ chế tìm JNI resource không?
4. Image thực tế có đúng kiến trúc CPU/libc mà native artifact yêu cầu không?
5. Log tại startup có cho biết lý do native load thất bại không?

Nên xác minh bằng cách **khởi động chính image/release artifact** đã định triển khai, thay vì chỉ dựa vào bài test trong IDE.

## 5. Chọn transport và fallback NIO có thể quan sát được

Một lựa chọn đúng phải ghép **đúng EventLoopGroup với đúng Channel class**. Không được cấu hình `EpollEventLoopGroup` với `NioServerSocketChannel` hoặc ngược lại tùy tiện; quá trình đăng ký channel có thể bị từ chối do không tương thích transport.

| Lựa chọn | Group | Server Channel | Child TCP Channel |
|---|---|---|---|
| NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| epoll | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| kqueue | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

### 5.1. Ví dụ TCP server chọn auto/epoll/kqueue/nio

Ví dụ tự chứa dưới đây dùng Java 11+ và các API Netty 4.1.x. Project cần có Java class của cả ba transport và thư viện native/classifier cho các nền tảng mà bạn muốn bật. Nếu một class native hoàn toàn vắng mặt, phải tách cách nạp class trước khi dùng chương trình này làm fallback đa nền tảng.

Lưu thành `TransportAwareEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.SimpleChannelInboundHandler;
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
import java.util.Locale;
import java.util.function.Supplier;

public final class TransportAwareEchoServer {
    private static final int PORT = 9000;
    private static final int WORKER_LOOPS = 2;
    private static final int MAX_LINE_BYTES = 8192;

    private static final class Choice {
        final String name;
        final Supplier<EventLoopGroup> newBoss;
        final Supplier<EventLoopGroup> newWorkers;
        final Class<? extends ServerChannel> serverChannel;

        Choice(
                String name,
                Supplier<EventLoopGroup> newBoss,
                Supplier<EventLoopGroup> newWorkers,
                Class<? extends ServerChannel> serverChannel) {
            this.name = name;
            this.newBoss = newBoss;
            this.newWorkers = newWorkers;
            this.serverChannel = serverChannel;
        }
    }

    private static Choice nio() {
        return new Choice(
            "nio",
            () -> new NioEventLoopGroup(1),
            () -> new NioEventLoopGroup(WORKER_LOOPS),
            NioServerSocketChannel.class
        );
    }

    private static Choice epoll() {
        return new Choice(
            "epoll",
            () -> new EpollEventLoopGroup(1),
            () -> new EpollEventLoopGroup(WORKER_LOOPS),
            EpollServerSocketChannel.class
        );
    }

    private static Choice kqueue() {
        return new Choice(
            "kqueue",
            () -> new KQueueEventLoopGroup(1),
            () -> new KQueueEventLoopGroup(WORKER_LOOPS),
            KQueueServerSocketChannel.class
        );
    }

    private static Choice choose(String mode) {
        switch (mode) {
            case "nio":
                return nio();
            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "Epoll was explicitly required",
                        Epoll.unavailabilityCause()
                    );
                }
                return epoll();
            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "KQueue was explicitly required",
                        KQueue.unavailabilityCause()
                    );
                }
                return kqueue();
            case "auto":
                if (Epoll.isAvailable()) {
                    return epoll();
                }
                if (KQueue.isAvailable()) {
                    return kqueue();
                }
                System.err.println(
                    "Native transport unavailable; falling back to NIO."
                );
                System.err.println(
                    "epoll: " + Epoll.unavailabilityCause()
                );
                System.err.println(
                    "kqueue: " + KQueue.unavailabilityCause()
                );
                return nio();
            default:
                throw new IllegalArgumentException(
                    "app.transport must be auto, nio, epoll or kqueue: " + mode
                );
        }
    }

    public static void main(String[] args) throws InterruptedException {
        String mode = System.getProperty("app.transport", "auto")
            .trim().toLowerCase(Locale.ROOT);

        System.out.println(
            "os=" + System.getProperty("os.name")
            + ", arch=" + System.getProperty("os.arch")
            + ", epollAvailable=" + Epoll.isAvailable()
            + ", kqueueAvailable=" + KQueue.isAvailable()
        );

        Choice choice = choose(mode);
        EventLoopGroup boss = null;
        EventLoopGroup workers = null;

        try {
            boss = choice.newBoss.get();
            workers = choice.newWorkers.get();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(choice.serverChannel)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    ctx.writeAndFlush(line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE
                                       );
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            // In một lần ở luồng main cho mục đích kiểm chứng.
            System.out.println(
                "selectedTransport=" + choice.name
                + ", listenerChannel=" + listener.getClass().getName()
                + ", listenerEventLoop=" + listener.eventLoop()
                    .getClass().getName()
            );

            listener.closeFuture().sync();
        } finally {
            // Dọn cả group đã tạo nếu bước sau bị lỗi.
            if (boss != null) {
                boss.shutdownGracefully().syncUninterruptibly();
            }
            if (workers != null) {
                workers.shutdownGracefully().syncUninterruptibly();
            }
        }
    }
}
~~~

#### Cách đọc ví dụ

- `app.transport=auto`: ưu tiên epoll nếu khả dụng, tiếp đến kqueue, cuối cùng NIO. Đây là **chính sách lựa chọn của ví dụ**, không phải thuật toán Netty tự áp dụng cho mọi ứng dụng.
- `app.transport=epoll` hoặc `kqueue`: yêu cầu bắt buộc; không sẵn sàng thì startup báo lỗi kèm `unavailabilityCause()`.
- `app.transport=nio`: luôn chọn các class NIO, hữu ích để đối chiếu hoặc làm cấu hình cứu hộ.
- `Choice` gắn chặt **cùng loại transport** cho boss/worker groups và server channel class, tránh vô tình trộn các cặp không tương thích.
- Sau `bind(...).sync()`, log `selectedTransport` và **class thực tế của listener**. Điều này cung cấp thêm bằng chứng ứng dụng đang dùng đúng Channel.
- `sync()` ở luồng `main` là để đợi startup/shutdown; không đặt lời gọi chặn vào `channelRead0` chạy trên event loop.
- Pipeline dùng `LineBasedFrameDecoder`, `StringDecoder` và `StringEncoder`, nên phản hồi theo dòng khi client gửi newline. Transport không thay thế framing, codec hoặc quản lý thông điệp.
- Đây là server phục vụ minh họa; production cần quản lý child connections, quota, authentication/TLS khi cần, idle timeout, metrics, chống quá tải và chính sách shutdown.

Ví dụ không “fallback sau mọi lỗi bind”. Nếu port 9000 đã bị chiếm, credentials TLS sai, cấu hình socket lỗi hoặc gặp bug khi khởi động, việc âm thầm retry bằng NIO có thể che giấu vấn đề. Nên **fail fast và giữ nguyên chẩn đoán** cho những lỗi không phải "native transport không khả dụng".

#### Vì sao phải có cả probe và kiểm tra listener class?

Một ứng dụng có thể in `epollAvailable=true` nhưng vẫn chọn cấu hình NIO vì biến môi trường hoặc nhánh khởi tạo. Log `selectedTransport=...` cùng `listenerChannel=...` giúp nhận biết cấu hình **được dùng thực tế**. Muốn xác nhận sâu hơn, có thể quan sát class của accepted child channel một lần trên môi trường thử nghiệm và kiểm tra server/client có truyền dữ liệu thành công.

## 6. Smoke test xác minh transport hoạt động thật

Probe chỉ là bước đầu. Sau khi native được báo available, cần chạy một **smoke test trên đúng image và môi trường triển khai**:

1. Khởi động ứng dụng với `-Dapp.transport=epoll` (Linux), hoặc `kqueue` trên hệ được hỗ trợ. Chế độ bắt buộc khiến chương trình báo lỗi rõ nếu native không dùng được.
2. Ghi log hệ điều hành, kiến trúc CPU, phiên bản Java/Netty, transport được chọn, class listener và event loop.
3. Bind listener lên một cổng thử nghiệm; mở kết nối TCP từ client và gửi ít nhất một frame hợp lệ.
4. Đọc phản hồi, gửi frame dài quá ngưỡng, đóng kết nối bất ngờ và thử connect/disconnect nhiều lần.
5. Chạy lại bằng `-Dapp.transport=nio` trên cùng workload để đảm bảo fallback vẫn hoạt động.

Một client Java tối giản (dùng blocking socket trong **chương trình kiểm thử**, không ảnh hưởng non-blocking server):

~~~java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoSmokeClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            byte[] request = "ping\n".getBytes(StandardCharsets.UTF_8);
            socket.getOutputStream().write(request);
            socket.getOutputStream().flush();

            // Server phản hồi lại đúng "ping\n" = 5 byte.
            byte[] reply = socket.getInputStream().readNBytes(5);
            String text = new String(reply, StandardCharsets.UTF_8);
            if (!"ping\n".equals(text)) {
                throw new AssertionError("Unexpected response: " + text);
            }
            System.out.println("Smoke test OK: " + text.trim());
        }
    }
}
~~~

Kết quả `Smoke test OK: ping` chứng minh **đường kết nối và pipeline của bản demo** hoạt động. Chỉ khi kết hợp cùng startup log về group/channel và chế độ yêu cầu native, mới có bằng chứng rõ ứng dụng thực sự sử dụng native transport trong lần chạy đó.

Chạy `-Dapp.transport=nio` giúp kiểm tra cùng giao thức theo đường fallback. Không được coi test echo nhỏ là bằng chứng native nhanh hơn hoặc production-ready.

### 6.1. Kiểm tra UDP nếu ứng dụng dùng UDP

Với UDP, cần chọn đồng bộ transport group và `DatagramChannel`: ví dụ `EpollEventLoopGroup` đi cùng `EpollDatagramChannel` nếu hỗ trợ; tương tự kqueue và NIO. Smoke test phải gửi/nhận **datagram** thật, không chỉ bind TCP listener.

UDP không bảo đảm độ tin cậy hay thứ tự, và datagram có thể bị mất. Kiểm tra native availability không thay thế kiểm tra giới hạn MTU, kích thước datagram, codec, thông lượng, drop rate và chính sách xử lý message.

### 6.2. TLS và ByteBuf không thay đổi bản chất khi đổi transport

Netty pipeline vẫn có thể dùng `SslHandler`, codec và handler nghiệp vụ với các transport phù hợp. Tuy nhiên, khi có TLS phải thử handshake/certificate, timeout, đóng kết nối và hiệu năng mã hóa trên **cấu hình thực tế**. Sự khả dụng của epoll/kqueue không tự làm TLS an toàn hoặc nhanh hơn.

Với `ByteBuf`, vẫn phải tuân thủ quy tắc `retain()`/`release()`, ownership, giới hạn buffer và backpressure. Native transport không miễn trách nhiệm này; direct-memory pressure và client đọc chậm vẫn có thể là nút thắt.

## 7. Xác minh trong CI/CD, Docker và Kubernetes

Điểm yếu thường gặp là kiểm tra native trên **máy build** rồi đưa artifact sang **máy chạy** khác môi trường.

Ví dụ ma trận xác minh:

| Nơi chạy | Mục tiêu kỳ vọng | Điều cần xác minh |
|---|---|---|
| Linux x86-64 container | epoll hoặc NIO nếu không có native | Image x86-64, JAR có classifier tương ứng, probe + bind |
| Linux ARM64 container | epoll hoặc NIO | JAR ARM64, ABI/libc phù hợp, runtime classpath |
| macOS Intel/ARM64 | kqueue hoặc NIO | Đúng classifier, probe + bind |
| Windows | NIO cho epoll/kqueue | `auto` fallback NIO và không lỗi startup |
| Kubernetes nhiều loại node | Chính sách có thể khác nhau theo node | Log transport per-pod, smoke test đúng pod/arch |

**Các bước triển khai nên lặp lại:**

- Build cùng bộ phiên bản Netty, kiểm tra dependency resolution, tránh hai phiên bản Netty cạnh tranh.
- Đóng gói native classifier đúng kiến trúc; nếu dùng multi-arch images, kiểm thử từng biến thể.
- Trong startup, công bố transport đã chọn như một metadata/metric có giá trị thấp về cardinality (ví dụ `transport=epoll`, `transport=nio`).
- Với workload yêu cầu epoll, dùng chế độ bắt buộc và readiness/startup fail rõ ràng khi native không khả dụng.
- Với workload chấp nhận NIO, cho phép auto fallback nhưng phát log cảnh báo/thống kê để biết hiệu năng có thể khác.
- Sau khi rollout, kiểm tra pod logs, tỷ lệ lỗi kết nối, p95/p99 latency, CPU, memory, số lượng connection và timeout.

Không dùng `os.name` hoặc `os.arch` như bằng chứng độc lập cuối cùng. Hai thuộc tính này mô tả nền tảng theo JVM, không xác minh thành công việc tải native library.

## 8. Phân tích nguyên nhân native không khả dụng

Khi `isAvailable()` trả false, xem `unavailabilityCause()` trước. Sau đó thu thập tối thiểu: nền tảng JVM, runtime classpath, Netty version, artifact có classifier và đường đi đóng gói/deploy.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `NoClassDefFoundError` với `Epoll`/`KQueue` | Thiếu module Java classes khi compile/runtime hoặc bị loại khỏi artifact | Kiểm tra dependency tree, nội dung artifact; thêm class module phù hợp |
| `UnsatisfiedLinkError` về thư viện JNI | Sai classifier, thiếu native resource, ABI/libc không tương thích, đóng gói sai | Kiểm tra OS/arch thực, classifier, build image và resource |
| `isAvailable() == false` trên nền tảng khác | Native transport không hỗ trợ hệ điều hành đó | Chọn NIO; coi là expected fallback nếu đã thiết kế |
| `isAvailable() == true` nhưng listener là NIO | Logic bootstrap chọn NIO, cờ cấu hình bị override | Log mode, selected choice, group và channel class thực tế |
| Bind/registration thất bại | Trộn loại group/channel, cổng bị chiếm, quyền bind, giới hạn tài nguyên | Kiểm tra pairing, cause và môi trường; không tự động che bằng fallback |
| Chỉ lỗi khi chạy fat JAR | Native resource bị bỏ sót hoặc relocation làm sai cách nạp | So sánh classpath IDE và artifact phát hành; kiểm tra shade config |
| Chỉ lỗi trên ARM64 | Artifact classifier sai kiến trúc hoặc image không đúng CPU | Chọn artifact ARM64 đúng version, xây multi-arch image |
| Native chạy nhưng p99 tệ hơn NIO | Tải khác kỳ vọng, event loop bị chặn, queue/TLS/GC | Benchmark cùng workload; profile, đo event-loop latency |
| Native chỉ hoạt động trên host, không trong container | Thư viện/permission/libc/image khác host | Probe và smoke test trong container; đọc nguyên nhân load thực tế |

### 8.1. Nguyên nhân cần được log theo chuỗi cause

Một lỗi loader có thể được bọc trong exception khác. Ở môi trường kiểm thử, ngoài một dòng tóm tắt, nên giữ **exception chain/stack trace** có giới hạn và không tiết lộ thông tin nhạy cảm. Chỉ in:

~~~text
native epoll: false
~~~

là chưa đủ để quyết định cần đổi classifier, sửa dependency hay dùng NIO.

Không nên tự sửa bằng cách bắt `Throwable` rồi bỏ qua mọi thứ. Lỗi nghiêm trọng của JVM, bug lập trình hoặc lỗi bootstrap không liên quan transport cần được phát hiện và xử lý theo chính sách riêng.

### 8.2. Đừng tự kích hoạt native khi chưa biết transport có mặt

Một cách viết rủi ro:

~~~java
// Sai: có thể thất bại ngay trên máy không hỗ trợ epoll.
EventLoopGroup group = new EpollEventLoopGroup();
~~~

Cách viết an toàn hơn (giả định các Java class native có trong runtime classpath):

~~~java
EventLoopGroup group = Epoll.isAvailable()
    ? new EpollEventLoopGroup()
    : new NioEventLoopGroup();
~~~

Đoạn rút gọn này chỉ minh họa **chọn group**. Ứng dụng vẫn phải chọn Channel cùng transport và gọi `shutdownGracefully()` khi dừng. Ví dụ đầy đủ ở mục 5 thực hiện cả ba việc.

## 9. Native transport có chắc nhanh hơn NIO?

Không. Native transport có thể cung cấp những tùy chọn socket/notification đặc thù và mang lại cải thiện trên workload phù hợp. Nhưng tốc độ cuối cùng phụ thuộc vào:

- Kiểu lưu lượng: nhiều kết nối nhàn rỗi, số message nhỏ, frame lớn hoặc client đọc chậm;
- Codec và chi phí copy/parse dữ liệu;
- TLS handshake, CPU, memory và lựa chọn direct/heap buffer;
- Mức sử dụng event loop, task queue và các handler blocking;
- Network stack, kernel, container quotas, tài nguyên downstream;
- Hành vi backpressure và cách ứng dụng xử lý connection churn.

Một phép đo công bằng nên giữ nguyên protocol, codec, TLS mode, kích thước frame, số lượng client, CPU/memory limit, cấu hình JVM và điều kiện downstream. Chỉ thay transport và thu thập:

| Nhóm chỉ số | Cần theo dõi |
|---|---|
| Tính đúng | Thành công bind/connect, echo/response, lỗi đọc/ghi, reconnect |
| Latency | p50/p95/p99 và timeout ở tải thường/cao |
| Thông lượng | Request/s, messages/s, bytes/s, kết nối mới/s |
| CPU | Process CPU, thread/event-loop CPU, system CPU |
| Bộ nhớ | Heap, direct memory, pending outbound bytes, GC |
| Điều tiết tải | `Channel.isWritable()`, queue backlog, client đọc chậm |
| Bảo mật | TLS handshake error, certificate validation, timeout |

Nếu `auto` chọn NIO trên môi trường mới, đó không nhất thiết là sự cố. Nhưng nếu phiên bản production đòi native để đáp ứng SLA đã đo, việc fallback cần hiển thị rõ, có cảnh báo hoặc đặt `transport=epoll`/`kqueue` bắt buộc.

## 10. Các ngộ nhận và lựa chọn sai thường gặp

- **“Linux thì chắc chắn dùng epoll.”** Không đủ. Cần classifier/library, API probe và kiểm tra group/channel thực tế.
- **“Đã thêm dependency native thì Netty tự chuyển mọi channel sang native.”** Không mặc định. Code phải chọn đúng `EventLoopGroup` và `Channel`, hoặc dùng framework có cơ chế chọn đã được kiểm chứng.
- **“`isAvailable() == true` chứng minh server đang dùng epoll.”** Nó mới xác minh native loader; phải kiểm tra bootstrap và listener/child channel thực tế.
- **“Probe thành công trên laptop thì Docker/Kubernetes cũng vậy.”** Runtime classpath, OS/CPU/libc và filesystem có thể khác.
- **“Native transport sửa được lỗi nghẽn EventLoop.”** Handler blocking vẫn gây nghẽn các channel cùng event loop.
- **“Native transport tự quản lý TLS và backpressure.”** Ứng dụng vẫn phải cấu hình TLS, kiểm soát `ByteBuf`, quota và queue.
- **“Fallback sau mọi exception là an toàn.”** Có thể che lỗi bind, misconfiguration hoặc bug; chỉ fallback có chủ đích theo chính sách.
- **“Native chạy nhanh hơn theo mọi benchmark.”** Không có kết luận hợp lệ nếu chưa đo cùng workload và tiêu chí.

## 11. Bài tập thực hành

### Bài tập 1 — Phân loại kết quả probe

Với mỗi tình huống dưới đây, hãy chọn startup behavior và giải thích:

1. Windows: `Epoll.isAvailable() == false`; ứng dụng chạy ở chế độ `auto`.
2. Linux x86-64: `Epoll.isAvailable() == false`; `unavailabilityCause()` báo không nạp được native library; ứng dụng bắt buộc epoll.
3. Linux x86-64: `Epoll.isAvailable() == true` nhưng startup log `listenerChannel=...NioServerSocketChannel`.
4. macOS ARM64: `KQueue.isAvailable() == true`; `KQueueServerSocketChannel` bind thành công.
5. Linux ARM64: native artifact đóng gói classifier dành cho x86-64; chương trình yêu cầu epoll.

**Gợi ý:** phân biệt không hỗ trợ, thiếu dependency, native load thành công, native được chọn thật và chế độ bắt buộc/fallback.

### Bài tập 2 — Kiểm tra cùng ứng dụng ở ba chế độ

Triển khai ví dụ `TransportAwareEchoServer` với dependency/classifier phù hợp. Chạy với:

~~~text
-Dapp.transport=nio
-Dapp.transport=auto
-Dapp.transport=epoll     (chỉ trên Linux có epoll khả dụng)
~~~

Ghi lại cho mỗi lần: `os.name`, `os.arch`, kết quả `Epoll.isAvailable`/`KQueue.isAvailable`, transport được chọn, class listener, kết quả smoke test và thông báo thất bại (nếu có). Nếu thử trên macOS được hỗ trợ, thay epoll bằng kqueue cho chế độ bắt buộc.

### Bài tập 3 — Chẩn đoán native thất bại trong container

Một dịch vụ chạy thành công trong IDE nhưng trong container in `epoll available=false`. Viết quy trình điều tra tối đa tám bước, bao gồm kiểm tra image architecture, native classifier, runtime classpath, log `unavailabilityCause()`, cách đóng gói JAR và smoke test trong đúng container.

**Yêu cầu:** không đề xuất “ép dùng EpollEventLoopGroup rồi xem có chạy được không” khi `isAvailable()` đang false.

### Bài tập 4 — Quy tắc vận hành

Thiết kế hai policy:

- Dịch vụ A ưu tiên ổn định và hỗ trợ đa nền tảng; native chỉ là lựa chọn tăng tốc tùy chọn.
- Dịch vụ B đã đo tải và chứng minh cấu hình epoll là điều kiện bắt buộc để đạt SLA production.

Nêu rõ chế độ `auto`/`epoll`, cách ghi log, metric, điều kiện fail startup, test phát hành và giải pháp khi một pod ARM64 không có native library phù hợp.

## 12. Checklist đưa native transport vào vận hành

- [ ] Có class và artifact native transport đúng phiên bản Netty, đúng classifier cho target OS/CPU.
- [ ] Đã kiểm tra dependency tree và artifact deploy thực tế, không chỉ môi trường IDE.
- [ ] Đã gọi `Epoll.isAvailable()` / `KQueue.isAvailable()` trên chính môi trường runtime.
- [ ] Khi không khả dụng, đã đọc `unavailabilityCause()` và áp dụng chính sách fallback/fail fast rõ ràng.
- [ ] Boss/worker `EventLoopGroup` và `Channel` cùng loại transport.
- [ ] Đã log transport **được chọn** và class listener (và khi cần, child channel) sau khi bind thành công.
- [ ] Đã smoke test kết nối, đọc/ghi, EOF/lỗi, timeout, frame sai và NIO fallback.
- [ ] Có chính sách TLS, quản lý `ByteBuf`, backpressure, giới hạn kết nối/queue, không blocking trên event loop.
- [ ] Đã so sánh native với NIO trên cùng workload trước khi tuyên bố lợi ích hiệu năng.
- [ ] Đã có quan sát vận hành và quy trình shutdown/cleanup cho mọi group/channel.

**Kết luận:** kiểm tra native transport “thực sự khả dụng” phải kết hợp **runtime probe**, **đúng artifact/classifier**, **khởi tạo group/channel tương thích** và **smoke test trên môi trường deploy**. `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` là điểm xuất phát quan trọng, còn bằng chứng ứng dụng *đang dùng* native nằm ở cấu hình bootstrap và các Channel/EventLoop được tạo thực tế. NIO fallback giúp giữ khả năng chạy đa nền tảng khi được chọn có chủ đích và được giám sát.
