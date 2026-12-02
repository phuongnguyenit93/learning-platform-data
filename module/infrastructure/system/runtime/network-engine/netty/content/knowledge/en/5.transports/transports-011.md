# Đánh giá transport bằng đo đạc thay vì giả định native luôn nhanh hơn

## 1. Vì sao không nên mặc định native transport nhanh hơn?

Trong Netty, **transport** là phần chịu trách nhiệm liên kết `Channel` và `EventLoop` với cơ chế I/O của hệ điều hành. Khi xây dựng client/server bất đồng bộ, đội phát triển thường phân vân giữa **Java NIO transport** và các **native transport** như Epoll (Linux) hoặc KQueue (macOS/BSD trên các nền tảng được bản Netty sử dụng hỗ trợ).

Một kết luận nghe có vẻ hợp lý là: *“Epoll/KQueue chạy sát hệ điều hành hơn nên chắc chắn có latency thấp hơn, throughput cao hơn NIO.”* Kết luận đó **không đủ căn cứ**. Trong nhiều JVM trên Linux, triển khai Java NIO `Selector` cũng có thể tận dụng cơ chế polling của hệ điều hành như epoll. Vì vậy, sự khác biệt thực tế giữa Netty NIO và Netty native **không đơn giản** là “có epoll” so với “không có epoll”; nó phụ thuộc implementation, overhead, tính năng, workload, phiên bản, cấu hình và môi trường.

Đối với module **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu của bài học là đưa ra **phương pháp đánh giá có thể lặp lại** khi triển khai TCP/UDP, `EventLoop`, `ChannelPipeline`, codec, `ByteBuf`, backpressure và TLS. Các tiêu chí lựa chọn phải dựa trên **thông lượng thành công, phân phối độ trễ, tài nguyên tiêu thụ, tỷ lệ lỗi và độ ổn định vận hành**, không dựa vào tên transport.

Sau bài này, bạn cần có khả năng:

- Giải thích native transport khác Java NIO ở đâu, và khác biệt nào có thể đáng đo.
- Thiết kế phép so sánh NIO/Epoll hoặc NIO/KQueue với cùng workload và cấu hình tương đương.
- Đo p50/p95/p99, success throughput, CPU, bộ nhớ, connection churn, hàng đợi và mức độ ổn định.
- Đọc kết quả mà không nhầm tăng throughput do bỏ qua lỗi, giảm tải thực tế hoặc đổi điều kiện thử.
- Chọn transport phù hợp, ghi rõ bằng chứng và lập kế hoạch fallback khi native không khả dụng.

## 2. Những transport nào đang được so sánh?

### 2.1. Java NIO, Epoll và KQueue

| Transport Netty | Các lớp tiêu biểu | Nền tảng | Đặc trưng cần hiểu |
| --- | --- | --- | --- |
| **Java NIO** | `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel` | Chạy trên các hệ điều hành/JVM có Java NIO tương thích. | Dùng API Java NIO `Selector` và các channel của JDK; dễ duy trì tính di động. |
| **Native Epoll** | `EpollEventLoopGroup`, `EpollServerSocketChannel`, `EpollSocketChannel`, `EpollDatagramChannel` | Linux, với native library đúng kiến trúc/bản phân phối hỗ trợ. | Netty gọi cơ chế native qua thành phần JNI; có thể có tính năng hoặc tối ưu theo Linux. |
| **Native KQueue** | `KQueueEventLoopGroup`, `KQueueServerSocketChannel`, `KQueueSocketChannel`, `KQueueDatagramChannel` | Các nền tảng macOS/BSD mà bản Netty/native artifact được dùng hỗ trợ. | Tận dụng kqueue, cần đúng binary native và OS. |

**Không so trực tiếp Epoll trên máy Linux A với KQueue trên máy macOS B rồi kết luận transport nào tốt hơn.** Khác biệt OS, kernel, CPU, NIC và JVM lấn át biến “transport”. Phép so sánh hợp lệ nên là **NIO vs Epoll trên cùng Linux** hoặc **NIO vs KQueue trên cùng nền tảng được hỗ trợ**.

Cũng cần phân biệt hai khái niệm thường đều được gọi là “native”:

1. **Native transport:** xử lý socket/event loop, ví dụ Epoll hay KQueue.
2. **Native TLS provider:** triển khai mã hóa TLS, ví dụ OpenSSL thông qua thư viện tương thích.

Đổi transport và đồng thời đổi TLS provider là **thay hai biến**. Nếu muốn biết hiệu quả của transport, trước tiên giữ nguyên TLS provider, cipher suite và chính sách TLS.

### 2.2. Native có thể mang lại gì ngoài hiệu năng?

Một số native transport cung cấp các tùy chọn socket hoặc cơ chế OS mà Java NIO transport không bộc lộ giống hệt, tùy Netty version và nền tảng. Chẳng hạn, các socket option đặc thù Linux có thể là lý do dùng Epoll dù benchmark throughput thuần không chênh lệch đáng kể.

Nhưng native cũng tạo chi phí:

- Phải cung cấp **artifact native phù hợp OS/CPU architecture**, đúng phiên bản với các Netty module liên quan.
- Cần kiểm tra tính khả dụng khi khởi động, xử lý thiếu thư viện hoặc không tương thích.
- Có thêm đường mã và phụ thuộc native để bảo trì, kiểm thử, cập nhật và chẩn đoán sự cố.
- Có thể phải giữ cấu hình NIO làm phương án chạy trên môi trường khác.

Vì vậy, quyết định có hai chiều: **tính năng bắt buộc** và **giá trị hiệu năng đo được**. Nếu một native-only feature là yêu cầu thiết kế, lựa chọn có thể xuất phát từ tính năng; nếu mục tiêu chỉ là tối ưu hiệu năng, cần chứng minh lợi ích bằng đo đạc.

## 3. Về bản chất, cần đo cái gì?

Đánh giá transport không nên chỉ có một con số requests/second. Ít nhất phải theo dõi ba nhóm: **kết quả client**, **tài nguyên server**, **tính ổn định và giới hạn**.

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Kết quả client | **Success throughput** (request/s, message/s) | Số request/message hoàn tất **thành công** mỗi giây. |
| Kết quả client | **Latency p50/p95/p99**, nếu đủ mẫu có thể p99.9 | Độ trễ đầu cuối, gồm thời gian chờ và xử lý. |
| Kết quả client | Error, timeout, refused, connection reset | Một cấu hình “nhanh” mà rớt request có thể không đạt yêu cầu. |
| Kết quả client | Offered load và achieved load | Client đã cố gửi bao nhiêu; server thực sự hoàn thành bao nhiêu. |
| Tài nguyên | CPU theo core, CPU time/request | Khả năng tận dụng CPU; có tiết kiệm CPU tại cùng thông lượng không? |
| Tài nguyên | Heap, direct memory, RSS, GC | Áp lực bộ nhớ, đặc biệt khi dùng pooled `ByteBuf` và TLS. |
| Tài nguyên | Context switches, syscall/perf counters khi có | Gợi ý nguyên nhân khác biệt trong event loop và kernel. |
| I/O/Netty | EventLoop lag, callback duration, queue depth | Có bị handler block hoặc hàng đợi kéo dài không? |
| I/O/Netty | Outbound pending bytes, `isWritable()` | Peer/network có tạo backpressure không? |
| Mạng/OS | Throughput byte/s, retransmissions, drops, fd/socket count | Nút cổ chai có nằm ở NIC, TCP hay tài nguyên kernel không? |
| Vận hành | Startup success, native availability, crash/fallback | Transport có đáng tin trong môi trường triển khai không? |

**Định nghĩa latency trước khi đo:** ví dụ “từ khi client phát một request đầy đủ đến khi client nhận và decode xong response tương ứng”. Đừng lấy thời gian chạy `channelRead0()` làm toàn bộ latency đầu cuối. `ChannelFuture` thành công sau `writeAndFlush()` cũng không chứng minh phía nhận đã xử lý xong thông điệp.

**Định nghĩa throughput rõ đơn vị:** 5.000 message/s với payload 1 KiB khác với 5.000 message/s với payload 128 KiB. Ngoài request/s, nên báo payload goodput (byte/s dữ liệu hữu ích) và traffic thực tế qua interface mạng.

## 4. Hình thành giả thuyết có thể bị bác bỏ

Trước khi bật benchmark, hãy viết một giả thuyết đủ cụ thể. Ví dụ:

> Trên cùng máy Linux, cùng JVM/Netty version, cùng pipeline và 10.000 TCP connections đang mở, Epoll giúp giảm CPU trung bình ít nhất 10% khi xử lý 40.000 echo message/s, đồng thời p99 latency không vượt mức NIO quá 5% và tỷ lệ lỗi không tăng.

Giả thuyết này có thể đo và **bác bỏ**. Nếu CPU chỉ giảm 1–2%, biến động giữa các lượt chạy là 4%, chưa thể khẳng định hiệu quả đáng kể. Nếu CPU giảm nhưng p99 tăng gấp đôi, cấu hình đó có thể không đáp ứng SLO.

Đối với bài thực hành, có thể đặt tiêu chí nghiệm thu:

- Ở cùng **offered load**, success throughput và error/timeout được báo cáo đầy đủ.
- Trong vùng tải dưới ngưỡng bão hòa, so **p50/p95/p99** và CPU time trên mỗi request thành công.
- Ở vùng tải cao, xác định **mức tải tối đa còn đạt SLO**; không dùng peak RPS có tỷ lệ lỗi cao.
- Lặp lại nhiều lượt, xem phân tán kết quả và công bố cấu hình.
- Chấp nhận native nếu cải thiện có ý nghĩa vận hành hoặc cần tính năng đặc thù, và không tạo rủi ro triển khai vượt giá trị thu được.

Ngưỡng 10%, 5% trong giả thuyết chỉ là **ví dụ quyết định**, không phải quy tắc chung của Netty.

## 5. Thiết kế phép thử công bằng

### 5.1. Chỉ thay đổi một biến chính

Một bài thử so NIO và Epoll nên giống nhau ở:

1. **Máy chủ:** CPU model, số core thực tế và quota container, RAM, NIC, kernel, governor và tài nguyên dành cho tiến trình.
2. **Runtime:** JDK vendor/version, Netty version, heap/direct-memory limit, garbage collector và JVM flags.
3. **Ứng dụng:** cùng protocol, framing decoder, codec, `ChannelPipeline`, handler, xử lý nghiệp vụ và chính sách lỗi.
4. **EventLoop:** cùng **số boss/worker thread**, cách bind, số socket và số kết nối.
5. **Socket options:** timeout, `TCP_NODELAY`, `SO_KEEPALIVE`, send/receive buffer, watermark và các option dùng chung.
6. **Security:** có TLS hay không; nếu có, cùng TLS provider, certificate, cipher suite, phiên bản giao thức và mức tái sử dụng connection.
7. **Workload:** cùng phân phối payload, read/write ratio, arrival rate, số kết nối, thời gian ramp-up, warm-up và thời lượng đo.
8. **Môi trường:** cùng đường truyền, client load generator, hệ thống nền và chính sách resource limiting.

Đặc biệt, **đừng so mặc định 1 thread NIO với 8 thread Epoll** rồi ghi kết luận “Epoll nhanh hơn”. Đó là bài thử thay cả transport lẫn mức độ song song.

### 5.2. Phân biệt số connection và số request đang xử lý

Một workload có 30.000 TCP connections idle và 100 request/s khác hoàn toàn với 30.000 connections liên tục gửi payload. Báo rõ:

- Số connection mở; tỷ lệ active/idle.
- Số request/message mỗi giây được gửi theo kế hoạch.
- Số request đang xử lý (in-flight).
- Kích thước request/response và thời gian kết nối được giữ mở.
- Phân phối tải giữa các connection (đều hay có vài connection rất “nóng”).

Trong hệ thống ổn định, có thể dùng **định luật Little** làm kiểm tra tính nhất quán:

\[
L = \lambda W
\]

Ở đây `L` là số request trung bình đang trong hệ thống, `λ` là tốc độ hoàn tất request trung bình và `W` là thời gian trung bình request lưu trong hệ thống. Ví dụ 20.000 request/s với latency **trung bình** 50 ms gợi ý khoảng 1.000 request in-flight. Đây **không phải số TCP connections**. Không thay p99 vào `W`.

### 5.3. Một ma trận workload tối thiểu

| Nhóm | Connections | Payload | Tải | Điều cần quan sát |
| --- | ---: | --- | --- | --- |
| Baseline latency | 100 | 64 B request / 64 B response | Thấp, dưới bão hòa | Overhead mỗi message, p50/p99. |
| Many idle sockets | 20.000 | Ít message, heartbeat định kỳ | Rất thấp trên mỗi connection | Memory/socket, event loop idle cost, connection stability. |
| Many active sockets | 10.000 | 1 KiB / 1 KiB | Tăng từng mức | CPU, throughput, lag, fairness, p99. |
| Large payload | 1.000 | 64 KiB / 64 KiB | Đủ để gây áp lực băng thông | NIC, copy, direct memory, backpressure. |
| Connection churn | 1.000–5.000 đang mở | Request nhỏ | Tăng connect/disconnect mỗi giây | Accept/connect latency, fd, handshake. |
| Slow consumer | 1.000 | Response lớn | Client đọc phản hồi chậm | Pending outbound, `isWritable()`, bộ nhớ. |
| TLS-heavy | 5.000 | 1 KiB / 1 KiB | Cả connection reuse và churn | Handshake, CPU crypto, latency. |

Các con số là **kịch bản minh họa**; điều chỉnh để phù hợp máy đo. Không nên ép 20.000 connections khi máy client hoặc giới hạn descriptor không cho phép rồi quy mọi lỗi cho transport.

## 6. Ví dụ Netty TCP server chuyển được NIO/Epoll/KQueue

Mục tiêu của ví dụ là giữ **cùng business handler và pipeline**, chỉ thay nhóm `EventLoop` và loại server `Channel`. Demo nhận TCP frame gồm **4 byte length big-endian + payload**, sau đó echo lại payload kèm header. Giới hạn payload inbound là 64 KiB.

Ví dụ dành cho dòng API quen thuộc **Netty 4.1.x**. Khi chạy Epoll hoặc KQueue, project cần có transport native artifact đúng phiên bản và classifier tương ứng OS/CPU. Mã Java sau cần các module Netty liên quan trên compile classpath; không đặt native artifact của hệ điều hành khác làm yêu cầu runtime không cần thiết.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.ServerSocketChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import java.util.Locale;

public final class CompareTransportsServer {

    enum Kind { NIO, EPOLL, KQUEUE }

    private static EventLoopGroup newGroup(Kind kind, int threads) {
        switch (kind) {
            case NIO:    return new NioEventLoopGroup(threads);
            case EPOLL:  return new EpollEventLoopGroup(threads);
            case KQUEUE: return new KQueueEventLoopGroup(threads);
            default: throw new IllegalArgumentException("Unsupported " + kind);
        }
    }

    private static Class<? extends ServerSocketChannel> serverChannel(Kind kind) {
        switch (kind) {
            case NIO:    return NioServerSocketChannel.class;
            case EPOLL:  return EpollServerSocketChannel.class;
            case KQUEUE: return KQueueServerSocketChannel.class;
            default: throw new IllegalArgumentException("Unsupported " + kind);
        }
    }

    private static void checkAvailable(Kind kind) {
        if (kind == Kind.EPOLL && !Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Epoll unavailable", Epoll.unavailabilityCause());
        }
        if (kind == Kind.KQUEUE && !KQueue.isAvailable()) {
            throw new IllegalStateException(
                "KQueue unavailable", KQueue.unavailabilityCause());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length < 1 || args.length > 3) {
            System.err.println("Usage: nio|epoll|kqueue [port] [workers]");
            return;
        }

        Kind kind = Kind.valueOf(args[0].toUpperCase(Locale.ROOT));
        int port = args.length >= 2 ? Integer.parseInt(args[1]) : 9000;
        int workers = args.length >= 3 ? Integer.parseInt(args[2]) : 4;

        if (workers < 1) throw new IllegalArgumentException("workers < 1");
        checkAvailable(kind);

        // Cùng 1 boss, cùng số worker cho cả ba chế độ.
        EventLoopGroup bossGroup = newGroup(kind, 1);
        EventLoopGroup workerGroup = newGroup(kind, workers);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(serverChannel(kind))
                .option(ChannelOption.SO_BACKLOG, 512)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                65_540, 0, 4, 0, 4
                            )
                        );
                        ch.pipeline().addLast(new LengthFieldPrepender(4));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf payload) {
                                    // Echo giữ cùng bytes, không xử lý nặng.
                                    // Auto-release inbound sau callback:
                                    // retain để outbound sở hữu 1 reference.
                                    ctx.writeAndFlush(payload.retain())
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE
                                       );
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

            Channel listener = bootstrap.bind(port).sync().channel();
            System.out.printf("Transport=%s, port=%d, workers=%d%n",
                              kind, port, workers);
            listener.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

**Những điểm cần hiểu từ code:**

1. `newGroup(kind, threads)` và `serverChannel(kind)` thay cả **EventLoopGroup lẫn Channel implementation** theo cùng transport. Không ghép `NioEventLoopGroup` với `EpollServerSocketChannel`.
2. `checkAvailable()` kiểm tra native support và lưu nguyên nhân thất bại để chẩn đoán. Với một ứng dụng production cần fallback, có thể quyết định quay về NIO theo chính sách; **đối với benchmark, phải ghi nhận cấu hình không chạy được thay vì âm thầm fallback** rồi gắn nhãn kết quả là Epoll/KQueue.
3. Cùng `ChannelPipeline`, `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender` và handler `ByteBuf` giúp hạn chế thay đổi code nghiệp vụ giữa các lần đo.
4. `SimpleChannelInboundHandler<ByteBuf>` mặc định release input sau callback. Lệnh `payload.retain()` chuyển một reference cho outbound; không release thủ công lần nữa ngay sau `writeAndFlush()`.
5. `writeAndFlush()` cho **mỗi frame** giữ hành vi flush giống nhau ở ba transport. Đây không phải cấu hình được chứng minh nhanh nhất; muốn so batching, làm **thí nghiệm riêng**.
6. `sync()` chỉ dùng trên main thread để bind/chờ đóng. Callback của EventLoop không gọi phương thức chờ blocking.
7. Demo này chưa phải production server: chưa có xác thực, TLS, rate limit, giới hạn connections/in-flight, xử lý overload hoàn chỉnh và metrics.

Ví dụ khởi động sau khi biên dịch và chuẩn bị classpath phù hợp:

```text
# Trên máy hỗ trợ Java NIO:
java CompareTransportsServer nio 9000 4

# Trên Linux có Netty Epoll native artifact khả dụng:
java CompareTransportsServer epoll 9000 4

# Trên môi trường được KQueue native artifact hỗ trợ:
java CompareTransportsServer kqueue 9000 4
```

Chạy **từng chế độ một** trên cùng port, tắt và khởi động lại giữa các lượt; không khởi động đồng thời hai server dùng cùng địa chỉ/cổng để rồi coi đó là thí nghiệm giống nhau. Khi chạy trong container, kiểm tra libc/architecture, kernel capabilities và classifier thực sự đóng gói trong artifact. Phiên bản Netty và native module phải tương thích nhau.

### 6.1. Vì sao không nên tự chọn transport dựa trên tên OS?

Việc đọc `os.name` rồi giả định `Linux → Epoll` hoặc `Mac → KQueue` vẫn có thể thất bại: native jar thiếu, architecture không khớp, liên kết thư viện lỗi, container hạn chế hoặc phiên bản không hỗ trợ. Kiểm tra `Epoll.isAvailable()`, `KQueue.isAvailable()` và `unavailabilityCause()` rồi đưa ra quyết định rõ ràng. Một số hệ thống có thể ưu tiên NIO vì tính di động và giảm chi phí vận hành dù native khả dụng.

## 7. Đo hai cách: cùng offered load và cùng mức dịch vụ

### 7.1. Cùng offered load để so khả năng phục vụ

Ví dụ client gửi **30.000 request/s** tới hai cấu hình dưới cùng 5.000 connections, payload 512 byte:

- NIO: hoàn thành 29.990 request/s, p99 = 45 ms, timeout 0,03%.
- Epoll: hoàn thành 29.985 request/s, p99 = 43 ms, timeout 0,05%.

Các số này là **giả định**. Chênh lệch p99 2 ms có thể nằm trong nhiễu của hệ thống đo. Trước khi kết luận, cần đo nhiều lượt, so phân bố kết quả và kiểm tra CPU, connection drops, GC, network.

Nếu cấu hình thứ hai đạt peak 60.000 RPS nhưng lỗi 15%, trong khi cấu hình đầu ổn định 50.000 RPS với lỗi 0,1%, **không thể** nói transport thứ hai phục vụ tốt hơn chỉ vì số request được gửi/tạo ra mỗi giây cao hơn.

### 7.2. Cùng success throughput để so chi phí tài nguyên

Giữ cố định khoảng **25.000 success request/s** và cùng độ trễ SLO, sau đó đo:

- CPU utilization và CPU time/request.
- Heap/direct memory, GC và RSS.
- Context switches, thời gian EventLoop bận và pending outbound bytes.
- Tỷ lệ lỗi và độ ổn định khi chạy kéo dài.

Ví dụ nếu NIO cần 3,8 CPU-core tương đương ở tải đó, Epoll cần 3,2 core tương đương và độ trễ không xấu đi đáng kể, đây là dấu hiệu **Epoll có thể tiết kiệm CPU** cho workload được thử. Nhưng vẫn cần lặp lại và kiểm tra điều kiện khác.

Cách ước lượng CPU time/request:

\[
\text{CPU ms/request}
  = \frac{\text{CPU seconds tiêu thụ}}{\text{số request thành công}} \times 1000
\]

Ví dụ 320 CPU-second trong 100 giây với 2.500.000 request thành công: `0,128 ms CPU/request`. Đây là CPU time cộng trên các core, **khác** latency đầu cuối theo đồng hồ thực. Nếu server có TLS hoặc nghiệp vụ khác, cùng phép tính phải giữ nguyên những thành phần đó.

### 7.3. Giữ đủ mẫu đo tail latency

p99 yêu cầu đủ số quan sát. Với 1.000 request, “1% chậm nhất” chỉ có khoảng 10 mẫu; giá trị p99 dễ dao động mạnh. Nên ghi số mẫu, khoảng thời gian, phương pháp percentile và timeout. Nếu load generator ghi “thành công” mà bỏ timeout, phân phối latency có thể bị đẹp giả tạo.

**Coordinated omission:** trong test closed-loop, client đợi phản hồi trước khi phát request mới. Khi server chậm, tốc độ request thực tế giảm khiến phần nghẽn bị lấy mẫu thiếu. Nếu cần đánh giá latency theo arrival rate cố định, dùng kịch bản phát tải định thời (open-loop) hoặc công cụ có cách điều chỉnh phù hợp; vẫn phải đếm request không hoàn tất đúng hạn.

## 8. Thí nghiệm đúng thứ tự để tìm nguyên nhân

Một quy trình khả thi gồm các bước:

1. **Ghi cấu hình:** OS/kernel, CPU, NUMA, cgroup CPU quota, RAM, NIC, JDK, GC, Netty/native artifact, TLS, số worker, socket options, pipeline và payload.
2. **Kiểm tra tính năng:** mỗi transport khởi động, bind/connect, echo đúng frame, không leak, đóng connection đúng và xử lý lỗi tương đương.
3. **Warm-up:** chạy đủ để JIT/class loading, allocator pool và kết nối đạt trạng thái tương đối ổn định; loại warm-up khỏi báo cáo chính.
4. **Baseline:** chạy ở offered load thấp với độ trễ và lỗi gần như không đáng kể; xác minh client generator chưa bão hòa.
5. **Tăng tải theo bậc:** ví dụ 10k → 20k → 30k → 40k message/s, mỗi mức đo đủ lâu và có thời gian ổn định.
6. **Thử các profile khác nhau:** message nhỏ/lớn, ít/nhiều connection, connection churn, peer đọc chậm, TLS bật/tắt như một biến phụ trong thử nghiệm riêng.
7. **Lặp lại:** xen kẽ thứ tự NIO–native qua các lượt (ví dụ A/B/B/A) để giảm ảnh hưởng nhiệt máy, JIT, background load và biến động theo thời gian.
8. **Báo cáo thống kê:** median hoặc trung bình trên các lượt, độ phân tán, p50/p95/p99 trong từng lượt, error rate, CPU/memory và giới hạn quan sát.
9. **Kiểm chứng nút cổ chai:** nếu NIC hoặc DB đã bão hòa, thay transport khó tạo thay đổi có ý nghĩa; đo hệ thống quanh nút cổ chai.
10. **Đưa ra quyết định:** so lợi ích với SLO và chi phí triển khai, đồng thời có fallback/rollback plan.

Không cần theo đuổi con số “max RPS” bằng mọi giá. Một kết quả có thể lặp lại **ở vùng tải đáp ứng SLO** hữu ích hơn một điểm peak không ổn định.

### 8.1. Kiểm soát load generator

Load generator cũng có event loop, socket, CPU và băng thông. Nếu cùng một máy vừa chạy server vừa chạy client, hai tiến trình tranh nhau tài nguyên. Dù chạy máy riêng, client có thể chạm giới hạn CPU, số file descriptor, ephemeral ports, NAT hoặc NIC trước server. Phải đo **offered rate, achieved rate và lỗi phía client** để biết load generator có phát được đúng tải không.

Với kết nối TCP lâu dài, phân biệt **connect rate** và **message rate**. Nếu benchmark cứ kết nối–gửi một message–ngắt, kết quả bị chi phối bởi accept, TCP handshake và TLS handshake thay vì throughput xử lý byte của connection đã tồn tại.

### 8.2. Điều kiện CPU và container

Trong container, CPU quota có thể làm tiến trình bị throttling dù `top` không cho thấy tất cả core bận. Nếu số worker EventLoop vượt xa CPU quota, context switching và tail latency có thể tăng. Cần ghi:

- Số CPU được cấp thực tế; core pinning/affinity nếu có.
- CPU throttling và scheduling delay của container.
- Trạng thái frequency scaling và background jobs.
- NUMA locality khi máy có nhiều socket CPU.
- GC và các pause của JVM.

Không chỉ đổi `EventLoopGroup` rồi nhìn `process CPU %` mà bỏ qua bối cảnh.

## 9. Bảng kết quả minh họa: đọc con số thế nào cho đúng?

Bảng sau là **số liệu giả định phục vụ học tập**, không phải benchmark Netty đã thực hiện. Hai transport được thử trên **cùng Linux**, cùng máy/JVM và cùng workload TCP echo 1 KiB, 5.000 connections, bốn worker EventLoop.

| Offered RPS | Transport | Success RPS | p50 | p99 | Lỗi/timeout | CPU tương đương |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 10.000 | NIO | 9.999 | 3,8 ms | 18 ms | 0,01% | 1,2 core |
| 10.000 | Epoll | 9.999 | 3,7 ms | 17 ms | 0,01% | 1,2 core |
| 30.000 | NIO | 29.985 | 7,0 ms | 70 ms | 0,05% | 3,3 core |
| 30.000 | Epoll | 29.991 | 6,5 ms | 54 ms | 0,03% | 3,0 core |
| 45.000 | NIO | 37.800 | 65 ms | 940 ms | 16% | 4,0 core |
| 45.000 | Epoll | 40.500 | 58 ms | 740 ms | 10% | 4,0 core |

Phân tích mẫu:

- Ở 10.000 RPS, kết quả gần tương đương; chưa có bằng chứng đáng giá cho việc thay đổi.
- Ở 30.000 RPS, Epoll có thể có lợi ích CPU và p99; cần **lặp nhiều lượt** để khẳng định khác biệt nằm ngoài nhiễu.
- Ở 45.000 RPS, **cả hai** đều có lỗi lớn; không chọn cấu hình này cho dịch vụ yêu cầu độ tin cậy cao dù Epoll có success RPS nhỉnh hơn.
- Nếu SLO là `p99 < 100 ms` và lỗi < 0,1%, cần tìm **mức tải tối đa đạt cả hai điều kiện** rồi so giữa các transport; bảng chưa đủ bậc thử để suy ra chính xác mức tối đa.

Cần công bố số mẫu và độ phân tán qua các lượt. Một bảng một lần đo chỉ là tín hiệu điều tra, chưa phải bằng chứng khẳng định native **luôn** nhanh hơn.

## 10. ByteBuf, codec và backpressure phải giữ tương đương

### 10.1. ByteBuf và reference counting

Hai transport có thể dùng allocator/chiến lược buffer khác nhau tùy cấu hình. Nếu muốn biết chênh lệch do transport, hãy giữ **cùng chính sách cấp phát** (ví dụ `ctx.alloc()` và cấu hình `ByteBufAllocator`), giới hạn frame và lifecycle message.

Trong `SimpleChannelInboundHandler<ByteBuf>` của ví dụ trên:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
    // Handler mặc định sẽ auto-release input sau callback.
    // retain() dành cho outbound, tránh use-after-release.
    ctx.writeAndFlush(payload.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

Nếu không `retain()`, việc handler auto-release có thể làm outbound tham chiếu vùng nhớ đã giải phóng. Ngược lại, retain mà không có bên release sẽ gây leak. Lỗi ownership có thể khiến một transport trông chậm hơn vì memory pressure; phải sửa lỗi correctness trước khi phân tích hiệu năng.

Một `ByteBuf` direct/pooled có thể có chi phí khác heap/unpooled. Đổi direct allocator, codec, `copy()`, `slice()` hay tỷ lệ message size đồng thời với transport làm phép thử mất khả năng quy nguyên nhân.

### 10.2. Backpressure không biến mất khi dùng native

Nếu client gửi request nhanh hơn server hoặc peer nhận response, dữ liệu có thể tích tụ:

```mermaid
flowchart LR
    C["Producer / client"] --> I["Inbound Channel"]
    I --> D["Decode / Handler"]
    D --> Q["Outbound pending ByteBuf"]
    Q --> S["Socket / peer nhận chậm"]
    Q -. "high watermark" .-> B["isWritable() = false"]
    B --> P["Giảm tốc / bounded queue / từ chối"]
    P -. "điều tiết" .-> C
```

`Channel.isWritable()` và `channelWritabilityChanged()` phản ánh watermark của outbound buffer. `WriteBufferWaterMark` là **tín hiệu điều tiết**, không phải hard cap tổng bộ nhớ. Ngoài queue Netty còn có queue nghiệp vụ, executor và buffer phía client. Một native transport không thể làm hệ thống an toàn nếu ứng dụng tiếp tục tạo message không giới hạn.

Khi đo slow-consumer scenario, cần ghi pending bytes, số lần non-writable, direct memory/RSS, p99 và timeout. Nếu dùng `AUTO_READ=false` để hạn chế inbound, phải bảo đảm có chính sách bật lại và không gây nghẽn giao thức.

### 10.3. EventLoop không được block

Epoll/KQueue và NIO đều dùng `EventLoop` để xử lý nhiều `Channel`. Nếu handler gọi JDBC đồng bộ, `Thread.sleep()`, `Future.get()`, `sync()` trên event loop hoặc tính toán CPU quá dài, các connection cùng loop sẽ chờ.

Vì vậy, việc native “không nhanh hơn” đôi khi chỉ phản ánh **nút cổ chai nằm ở xử lý nghiệp vụ**, không phải transport. Trước khi tinh chỉnh native socket options, đo callback duration, event loop lag, executor queue, downstream time và GC. Chuyển tác vụ blocking sang API bất đồng bộ hoặc executor bounded khi cần, đồng thời tính đến ownership `ByteBuf` và thứ tự phản hồi.

## 11. TLS, HTTP, WebSocket và UDP cần kịch bản riêng

### 11.1. TLS là một biến độc lập

Với TCP+TLS, `SslHandler` thêm handshake, mã hóa/giải mã, bộ nhớ session và xử lý certificate. So sánh transport hợp lý thường gồm:

- **Kịch bản không TLS:** cô lập phần I/O/framework.
- **Kịch bản cùng TLS provider:** đo workload giống production, có sẵn kết nối.
- **Kịch bản churn với TLS:** đo số handshake/s, connection establishment latency và tỷ lệ thất bại.

Không đổi từ JDK TLS sang OpenSSL chỉ cho Epoll trong bài thử đầu tiên; điều đó đánh giá **transport + TLS provider**, không còn cô lập transport. Client vẫn phải xác minh certificate và hostname đúng cách; không tắt bảo mật để có con số đẹp hơn.

### 11.2. HTTP/1.1 và WebSocket

HTTP codec, header parsing, aggregation, compression, WebSocket handshake và logic broadcast có thể chiếm CPU/bộ nhớ đáng kể. Nếu thử native với một `HttpObjectAggregator` có giới hạn 64 KiB, NIO cũng phải dùng cùng giới hạn. Đối với request body lớn, việc gom toàn bộ message trong RAM có thể làm số liệu phụ thuộc allocator/GC nhiều hơn transport; thử streaming riêng.

WebSocket giữ nhiều connection lâu dài. Cần đo **idle connections** tách khỏi **active messages**, vì 100.000 WebSocket connections idle không tương đương 100.000 message in-flight. Một endpoint gửi broadcast cho nhiều người dùng còn bị chi phối bởi tốc độ nhận của client chậm, cách chia sẻ buffer và backpressure.

### 11.3. UDP cần định nghĩa thành công theo datagram

Với UDP, dùng `NioDatagramChannel`, `EpollDatagramChannel` hoặc `KQueueDatagramChannel` tùy platform/version. UDP không bảo đảm gói đến, đúng thứ tự hoặc không trùng lặp. Khi so transport:

- Ghi **datagrams sent, received, lost, duplicate/out-of-order** nếu protocol theo dõi được.
- Đo latency trên datagram nhận được nhưng **không bỏ qua loss rate**.
- Giữ kích thước datagram, MTU, receiver buffer và cách batching tương đương.
- Nếu ứng dụng tự retry/acknowledge, tính overhead đó vào workload.

Không suy kết quả UDP từ benchmark TCP; mô hình message và hành vi OS khác nhau.

## 12. Kiểm thử đúng chức năng trước khi tối ưu transport

### 12.1. EmbeddedChannel kiểm tra pipeline, không đo native transport

`EmbeddedChannel` cho phép gửi byte/frame qua decoder, handler và encoder trong bộ nhớ mà không mở socket. Điều này hữu ích để xác nhận **cùng logic giao thức** chạy đúng trước khi benchmark. Ví dụ đơn giản:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Đặt bên trong một phương thức test JUnit 5.
EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4)
);

ch.writeInbound(Unpooled.buffer(2).writeShort(0));
assertNull(ch.readInbound());  // Chưa đủ 4-byte header.

ByteBuf rest = Unpooled.buffer(7)
    .writeShort(5)
    .writeBytes("hello".getBytes(StandardCharsets.UTF_8));
ch.writeInbound(rest);

ByteBuf payload = ch.readInbound();
try {
    assertEquals("hello", payload.toString(StandardCharsets.UTF_8));
} finally {
    payload.release();
    ch.finishAndReleaseAll();
}
```

Test logic này **không** đo CPU của epoll/kqueue, context switch, TCP retransmission, syscall, NIC, TLS handshake thực hoặc kernel scheduler. Cần **socket integration test** và load generator trên platform thật để so transport.

### 12.2. Tập kiểm tra correctness tối thiểu trước benchmark

| Nhóm | Trường hợp cần thử |
| --- | --- |
| Framing | Frame chia nhỏ; hai frame liền nhau; frame rỗng; frame vượt giới hạn; dữ liệu sai header. |
| Buffer ownership | Không leak, không double-release, không dùng buffer sau auto-release. |
| Ordering | Request/response đúng ID và thứ tự nếu giao thức quy định. |
| Connection lifecycle | Connect, disconnect, reconnect, timeout, peer reset, server shutdown. |
| Backpressure | Peer đọc chậm, queue có giới hạn, phản ứng `isWritable()`. |
| TLS | Handshake thành công/thất bại, certificate/hostname validation, session reuse. |
| Native readiness | `isAvailable()`, nguyên nhân unavailable, cấu hình fallback có thể dự đoán. |

Đối với bài viết này, việc so sánh API và thực thi một số unit test không thay thế vòng Content QA chuyên môn ở giai đoạn sau. Nhưng một benchmark hiệu năng chỉ có ý nghĩa khi hệ thống **đã đúng về mặt giao thức và vòng đời bộ nhớ**.

## 13. Kết luận lựa chọn từ bằng chứng

Một ghi nhận thử nghiệm tốt nên có dạng:

> Trên Linux [phiên bản kernel], JDK [phiên bản], Netty [phiên bản], 4 worker EventLoop, 5.000 TCP connections, echo payload 1 KiB, không TLS: Epoll giảm CPU trung vị X% so với NIO ở offered load 30.000 RPS qua N lượt chạy; p99 thay đổi Y ms và success rate tương đương. Ở workload nhiều idle connections, không thấy khác biệt đáng kể. Quyết định dùng Epoll cho profile A vì [lợi ích đã đo], giữ NIO cho profile B vì [tính di động/chi phí]. 

Các chữ `X`, `Y`, `N` là chỗ điền kết quả **sau đo**. Không tự thay chúng bằng số giả định và gọi là kết quả thật.

Bảng quyết định:

| Kết quả thực tế | Quyết định thường hợp lý |
| --- | --- |
| Native giảm đáng kể CPU hoặc cải thiện p99 và ổn định qua nhiều lượt | Cân nhắc dùng native cho platform đó, có cơ chế kiểm tra availability. |
| Chênh lệch nhỏ hơn biến động thử nghiệm | Ưu tiên cấu hình dễ vận hành hơn; đo lại nếu workload thay đổi. |
| Native có p50 tốt nhưng p99/timeout xấu hơn | Không vội chọn; điều tra queue, GC, socket options, tài nguyên. |
| Native cần cho socket feature đặc thù | Chọn trên cơ sở feature, bổ sung kiểm thử và fallback phù hợp. |
| NIO đạt SLO, giảm dependency và chạy đa nền tảng | NIO có thể là lựa chọn chính đáng dù native khả dụng. |
| Cả hai cùng bão hòa do network/DB/handler blocking | Sửa nút cổ chai trước, rồi đánh giá lại transport. |

## 14. Bài thực hành: xây bảng đánh giá transport có thể kiểm chứng

**Bài tập A — thiết kế phép đo:** trên một máy Linux tương thích, chọn cùng JVM/Netty version, cùng số worker, cùng TCP echo pipeline và so `nio`/`epoll`. Chạy ba profile: ít kết nối hoạt động, nhiều kết nối nhàn rỗi và nhiều kết nối gửi message nhỏ. Mỗi profile tăng offered RPS theo bậc và lặp nhiều lượt.

Báo cáo ít nhất:

1. Cấu hình máy, OS, kernel, JVM, Netty/native dependency và event loop.
2. Số connections, rate gửi theo kế hoạch, success RPS và error/timeout.
3. p50, p95, p99, số mẫu và thời gian đo.
4. CPU-core tương đương, CPU ms/request, RSS, direct memory, GC.
5. Mức tải tối đa còn đạt SLO, sự phân tán giữa các lượt và giới hạn của phép thử.
6. Quyết định lựa chọn transport kèm số liệu; nêu rõ nếu kết quả chưa đủ bằng chứng.

**Bài tập B — kiểm tra độ nhạy:** giữ transport cố định, thay đúng **một biến** mỗi lần: worker count 2/4/8, payload size 128 B/4 KiB/64 KiB, TLS bật/tắt, hoặc client đọc chậm. Ghi rõ đây là các **thí nghiệm mới** để không gán nhầm chênh lệch cho transport.

**Bài tập C — chứng minh native không phải thuốc chữa mọi vấn đề:** trong môi trường thử nghiệm, thêm handler giả lập xử lý blocking 20 ms hoặc giới hạn downstream xử lý 1.000 request/s; đo queue, p99 và success rate của cả NIO/Epoll. Giải thích vì sao đổi cơ chế polling của socket không xóa được bottleneck ở handler/downstream.

### Câu hỏi tự kiểm tra

1. Vì sao NIO trên Linux không đồng nghĩa “không có epoll ở mức kernel”?
2. Khi so NIO và Epoll, tại sao phải giữ cùng số `EventLoop` và pipeline codec?
3. Vì sao nên so cả **offered RPS** lẫn **success RPS**?
4. Vì sao peak throughput khi 10% request timeout không đủ để chứng minh một transport tốt hơn?
5. Chênh lệch p99 2 ms giữa hai lần chạy có thể kết luận được không nếu chưa lặp và chưa xem nhiễu?
6. Native transport và native TLS provider có phải cùng một biến đo không?
7. `Epoll.isAvailable()`/`KQueue.isAvailable()` giúp kiểm tra điều gì mà `os.name` không cho biết?
8. Khi hệ thống có 50.000 connection idle, metric nào cần thêm ngoài số connections?
9. Vì sao `EmbeddedChannel` không đánh giá được độ trễ do kernel/NIC?
10. Làm thế nào để giải thích trường hợp CPU giảm nhưng p99 tăng?
11. Vì sao backpressure và quản lý `ByteBuf` vẫn quan trọng với native transport?
12. Khi nào chọn NIO dù native đã cài đặt và hoạt động?

**Điều cần ghi nhớ:** **native transport là một lựa chọn triển khai, không phải bảo đảm hiệu năng**. Chỉ có phép thử giữ điều kiện tương đương, báo đủ throughput thành công, latency, lỗi, tài nguyên và độ biến động mới cho biết NIO hay native phù hợp hơn với hệ thống Netty cụ thể.
