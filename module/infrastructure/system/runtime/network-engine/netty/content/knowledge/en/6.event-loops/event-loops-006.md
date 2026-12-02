# Chọn số EventLoop theo tải và tài nguyên

## 1. Bài toán: bao nhiêu EventLoop là đủ?

Một Netty server phục vụ 20.000 kết nối TCP đang mở. Có nên tạo 20.000 thread? Có nên đặt số **EventLoop** bằng số CPU, gấp đôi số CPU, hay tăng lên 100 để phòng lúc cao điểm?

Không có một con số cố định phù hợp cho mọi workload. **Số kết nối** là thông tin quan trọng để tính memory/socket/file descriptor và các giới hạn của hệ thống, nhưng **không trực tiếp quyết định số EventLoop**. Điều ảnh hưởng mạnh hơn đến số EventLoop cần thiết là **lượng công việc thực sự chạy trên các I/O thread, cách tải được phân phối, tài nguyên CPU có thể dùng và mục tiêu độ trễ**.

Ví dụ, 20.000 kết nối chỉ gửi heartbeat mỗi phút khác rất nhiều với 20.000 kết nối đều giải mã hàng nghìn message mỗi giây. Một vài kết nối cực kỳ bận có thể làm nghẽn EventLoop của chúng dù phần còn lại của hệ thống đang rảnh.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu là phát triển client/server mạng bất đồng bộ bằng **Netty**, hiểu **EventLoop**, **Channel**, pipeline handler, codec, transport TCP/UDP và quản lý **ByteBuf**, reference counting, backpressure, TLS, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop. Bài thuộc chương **EventLoop** này hướng dẫn cách **chọn, đo và điều chỉnh số EventLoop** dựa trên dữ liệu, thay vì suy từ một công thức duy nhất.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **một EventLoop phục vụ nhiều Channel** và tại sao số kết nối không đồng nghĩa số thread.
2. Phân biệt vai trò **boss EventLoopGroup**, **worker EventLoopGroup** và **business executor**.
3. Ước lượng tải CPU của callbacks bằng message rate và thời gian xử lý, nhận ra giới hạn của phép ước lượng đó.
4. Chọn một cấu hình ban đầu có cơ sở, thực hiện benchmark và đọc các chỉ số **throughput**, **p95/p99 latency**, CPU, memory, queue, writable state và lỗi.
5. Nhận diện trường hợp thêm EventLoop không giúp ích: blocking handler, thiếu CPU quota, hot Channel, quá tải database hoặc client đọc chậm.

## 2. Số EventLoop đại diện cho điều gì?

Một **EventLoop** của Netty quản lý các sự kiện I/O và những tác vụ được lên lịch trên một executor sự kiện; với các implementation phổ biến như **NioEventLoop**, nó được vận hành bởi **một thread**. Nhiều **Channel** được đăng ký lên cùng EventLoop. Trong đời sống bình thường của một Channel đã đăng ký, I/O callbacks của nó được thực hiện theo lịch trên EventLoop tương ứng.

~~~mermaid
flowchart TB
    L["Listening Channel :9000"] --> B["Boss EventLoop"]
    B -->|accept và đăng ký| W["Worker EventLoopGroup"]
    W --> E1["EventLoop #1"]
    W --> E2["EventLoop #2"]
    W --> E3["EventLoop #3"]
    E1 --> C1["Channel A, D, G..."]
    E2 --> C2["Channel B, E, H..."]
    E3 --> C3["Channel C, F, I..."]
    C1 --> P1["Child ChannelPipeline"]
    C2 --> P2["Child ChannelPipeline"]
    C3 --> P3["Child ChannelPipeline"]
~~~

Với TCP server dùng **ServerBootstrap.group(bossGroup, workerGroup)**:

- **Boss group** phục vụ **listening Channel**, chấp nhận các kết nối TCP mới và chuyển child Channel sang worker group. Một boss EventLoop thường là điểm khởi đầu đủ tốt cho **một listening socket**; chỉ tăng khi có lý do kỹ thuật và số liệu phù hợp.
- **Worker group** thực hiện I/O trên **accepted SocketChannel**, gọi pipeline, decode/encode và chạy callbacks theo lịch EventLoop. Khi nói “chọn số EventLoop cho tải xử lý kết nối”, thông thường ta đang điều chỉnh **số thread của worker group**.
- **Business executor** là pool riêng dành cho một số việc CPU nặng hoặc blocking nếu ứng dụng cần; **không đồng nhất** nó với worker EventLoopGroup.

Một server chỉ có một EventLoop vẫn có thể duy trì nhiều socket. Ngược lại, tăng lên 16 EventLoop không tự động khiến một Channel đơn lẻ xử lý callback song song trên 16 thread.

### Tính gắn kết Channel – EventLoop

Khi child Channel được đăng ký, Netty chọn một EventLoop trong group để quản lý Channel đó. Các EventLoopGroup phổ biến phân phối Channel qua bộ chọn executor, nhưng **việc phân phối số Channel tương đối đều không có nghĩa lượng công việc cũng đều**: một Channel gửi 50.000 message/giây có thể nặng hơn 5.000 Channel chỉ giữ kết nối.

**Không giả định rằng tăng số thread sẽ tự chia một Channel đang nóng ra nhiều EventLoop.** Nếu cổ chai nằm trong logic của chính một Channel, cần xem xét cách thiết kế protocol, chuyển phần tính toán ra executor có giới hạn hoặc phân chia kết nối/tải ở cấp cao hơn.

### Tăng số EventLoop tạo ra những chi phí gì?

Mỗi thread có stack, cấu trúc runtime, tác vụ/queue, chi phí đánh thức và scheduling. Nhiều thread cùng tranh chấp một lượng CPU giới hạn còn gây context switching, giảm hiệu quả cache và làm tăng độ trễ biến động. Tăng số EventLoop chỉ có ích khi có công việc I/O thực tế có thể xử lý song song và **có CPU khả dụng**.

## 3. Đừng dùng số kết nối làm công thức tính số thread

Hãy so sánh bốn workload:

| Tình huống | Số kết nối | Hoạt động trên mỗi kết nối | Vấn đề chính |
| --- | ---: | --- | --- |
| IoT heartbeat | 40.000 | Một heartbeat nhỏ mỗi 30–60 giây | Socket/memory, timeout, burst khi thiết bị gửi cùng thời điểm |
| Game/chat realtime | 10.000 | Nhiều message/giây, payload nhỏ | Codec, nhiều callbacks, latency và fairness |
| Proxy truyền dữ liệu | 2.000 | Dòng byte lớn, client có tốc độ khác nhau | Băng thông, buffer, partial write, backpressure |
| API gọi database đồng bộ | 500 | Mỗi message có truy vấn mất 100 ms | Blocking nghiệp vụ, executor/DB pool, timeout |

Không có thứ tự đơn giản “nhiều kết nối hơn thì cần nhiều EventLoop hơn”. Trong ví dụ cuối, tăng I/O EventLoop không thay được việc cô lập lời gọi database chặn. Trong ví dụ proxy, network bandwidth và client chậm có thể là giới hạn trước CPU.

Số kết nối còn ảnh hưởng đến **file descriptor/handle**, bộ nhớ kernel socket, buffer, trạng thái TLS, số lượng Channel và các đối tượng ứng dụng. Những tài nguyên này phải được sizing **riêng** với số EventLoop.

## 4. Các yếu tố quyết định cấu hình ban đầu

### 4.1. CPU thật sự được cấp cho tiến trình

**Runtime.getRuntime().availableProcessors()** hoặc **NettyRuntime.availableProcessors()** cho biết số processor mà JVM/Netty nhìn thấy theo cấu hình môi trường. Con số này có thể bị ảnh hưởng bởi container CPU quota/cpuset, tùy chọn JVM và cấu hình runtime. Nó là **đầu vào để thử nghiệm**, không nhất thiết phản ánh toàn bộ tài nguyên vật lý trên máy host và cũng không bảo đảm tiến trình có thể chạy từng ấy thread ở 100% cùng lúc.

Ví dụ một máy host có 32 core nhưng container ứng dụng chỉ được sử dụng khoảng 4 CPU theo quota. Tạo 64 I/O thread không biến container thành 64 CPU. Cần kiểm tra **mức CPU thực sự cấp**, CPU throttling và contention với thành phần khác.

Hệ thống cũng có thể đang dùng CPU cho **TLS mã hóa/giải mã**, codec, GC, logging, business pool, HTTP client, kernel networking và những tiến trình khác. Không phải mọi core đều dành riêng cho EventLoop.

### 4.2. Tỷ lệ message và chi phí callback

Nên đo số **message/s**, tổng byte/s, kích thước phân bố payload và thời gian CPU thực sự dùng cho:

- Nhận và dispatch inbound I/O.
- Tách frame, decode/encode, validate dữ liệu.
- Business handler nhẹ chạy ngay trên EventLoop.
- Ghi/flush, callback của ChannelFuture và các tác vụ đã schedule.
- TLS trên pipeline nếu được thực thi trong ngữ cảnh I/O.

**Không tính thời gian chờ network hoặc database blocking như thể đó là CPU hữu ích.** Thời gian chờ vẫn có thể làm tắc EventLoop nếu gọi đồng bộ, nhưng cách khắc phục phải tập trung vào loại bỏ blocking, không suy rằng chỉ cần nhiều EventLoop.

### 4.3. Mục tiêu latency và phân bố tải

Hai cấu hình có thể đạt throughput trung bình giống nhau nhưng khác mạnh ở **p99 latency**. Khi EventLoop bận xử lý callback của một Channel, những Channel khác cùng loop phải chờ. Burst, GC pause, logging đồng bộ và một handler “nóng” có thể tạo ra đuôi độ trễ dài.

Do đó, nên đặt **SLO** cụ thể, ví dụ p99 thời gian đáp ứng ứng dụng dưới một ngưỡng đã chọn trong workload mục tiêu; ngưỡng này phải đến từ yêu cầu sản phẩm. Đừng chỉ tối ưu số request/giây cao nhất.

### 4.4. Transport và hệ điều hành

**NioEventLoopGroup** sử dụng Java NIO. Trên các nền tảng hỗ trợ, **EpollEventLoopGroup** (Linux) và **KQueueEventLoopGroup** (macOS/BSD) cho phép khai thác native transport và tùy chọn socket tương ứng. Native transport có thể thay đổi chi phí I/O, nhưng **không có quy tắc số EventLoop native phải luôn lớn hay nhỏ hơn NIO**.

Ở các phiên bản Netty khác nhau, chi tiết native có thể thay đổi. Trước khi so sánh benchmark, giữ ổn định **phiên bản Netty, JVM, hệ điều hành, CPU quota, codec, TLS và cấu hình socket**.

## 5. Mô hình ước lượng CPU cho I/O EventLoop

Một phép ước lượng hữu ích cho **workload mà các callback thực sự tiêu thụ CPU** là:

\[
W = \lambda \times S_{\mathrm{cpu}}
\]

\[
\rho_{\mathrm{avg}} \approx \frac{W}{N}
\]

Trong đó:

- \(\lambda\): số message hoặc đơn vị công việc được phục vụ mỗi giây.
- \(S_{\mathrm{cpu}}\): số **giây CPU** trung bình dùng trên EventLoop cho một đơn vị công việc, tính cả dispatch/codec/handler liên quan nếu đo được.
- \(W\): số giây CPU EventLoop cần trong một giây thời gian thực (đơn vị **CPU-core tương đương**).
- \(N\): số EventLoop thread có thể chạy song song trên CPU khả dụng.
- \(\rho_{\mathrm{avg}}\): mức sử dụng trung bình lý tưởng trên mỗi EventLoop khi **tải được phân đều**, chưa tính overhead và độ biến thiên.

Đây là **mô hình định hướng để chọn điểm thử nghiệm**, không phải bộ sizing chính xác của Netty. Thời gian CPU phụ thuộc payload, cache, TLS, codec và cạnh tranh tài nguyên; số sự kiện I/O không nhất thiết bằng số message ứng dụng. Hơn nữa, phần tải tập trung vào một Channel không chia đều cho N loop.

### Ví dụ tính tay

Giả sử benchmark thực tế cho thấy:

- 100.000 thông điệp mỗi giây.
- Mỗi thông điệp tốn trung bình **40 micro giây CPU** trên I/O EventLoop, gồm decode và handler nhẹ.
- CPU được cấp đủ cho ít nhất tám thread I/O chạy song song, và workload phân bố tương đối đều.

Khi đó:

~~~text
Tổng CPU cần mỗi giây = 100.000 × 0,000040 s = 4 CPU-s/s

N = 4 EventLoop:   tải trung bình lý tưởng ≈ 4 / 4 = 100%
N = 8 EventLoop:   tải trung bình lý tưởng ≈ 4 / 8 =  50%
N = 12 EventLoop:  tải trung bình lý tưởng ≈ 4 / 12 ≈ 33%
~~~

**Không kết luận ngay “12 chắc chắn tốt hơn 8”.** Nếu máy chỉ có CPU quota 6, hoặc workload có khóa tranh chấp, tăng thread không tạo thêm CPU. Khi số EventLoop quá lớn, overhead cũng có thể làm kết quả thực tế xấu đi.

### Tại sao mức trung bình có thể đánh lừa?

Giả sử 8 EventLoop chia nhau workload, nhưng một Channel riêng tạo ra 30.000 message/s với chi phí 40 µs/message:

\[
30{,}000 \times 40\,\mu s = 1.2\ \text{CPU-s/s}
\]

Chỉ một Channel này đã cần hơn **100% năng lực của một EventLoop thread**. Dù trung bình toàn bộ group dưới 50%, EventLoop phục vụ Channel nóng vẫn có thể bị nghẽn. Tăng số EventLoop **không tự phân tách callback của Channel đó**. Có thể phải giảm chi phí xử lý trên EventLoop, offload phần CPU, phân phối workload thành nhiều kết nối/partition hợp lệ hoặc thay đổi mô hình giao thức.

### Kết luận sử dụng mô hình

Đo lượng CPU công việc, tính một khoảng cấu hình cần thử, sau đó quyết định bằng **throughput thực, p95/p99 latency, event-loop lag, CPU và mức quá tải**. Đừng lấy kết quả ước lượng làm giá trị mặc định bắt buộc.

## 6. Nên chọn bao nhiêu boss và worker EventLoop?

### Boss group

Với **một TCP listening socket**, bắt đầu bằng **một boss EventLoop** là hợp lý. Boss tiếp nhận kết nối và đăng ký child Channel cho worker. Nếu acceptor làm việc nhanh, tăng số boss không có lợi rõ ràng cho phần xử lý thông điệp từ các child Channel.

Số boss lớn hơn chỉ đáng cân nhắc khi có **nhiều listening Channel**, cấu trúc server đặc biệt hoặc phép đo cho thấy accept là cổ chai mà kiến trúc đang dùng có thể tận dụng thêm boss. Không suy rằng cần cùng số boss và worker.

### Worker group

Có hai chiến lược khởi đầu hợp lý:

1. **Dùng mặc định của Netty** rồi đo. Với **Netty 4.1.x**, cấu hình mặc định thông dụng cho **MultithreadEventLoopGroup** dựa trên **2 × available processors**, tối thiểu một thread, trừ khi có cấu hình hệ thống điều chỉnh như **io.netty.eventLoopThreads**. Đây là hành vi implementation/version-specific, không phải định luật chọn thread tối ưu.
2. **Đặt worker thread rõ ràng** theo số CPU thực tế dự kiến dành cho I/O, chẳng hạn bắt đầu quanh số CPU khả dụng trong môi trường thử nghiệm, rồi chạy các biến thể **ít hơn / xấp xỉ / nhiều hơn** để so sánh. Một service có công việc I/O rất nhẹ đôi khi cần ít thread; workload nặng hoặc thời gian xử lý phân bố khác có thể cho kết quả khác.

Trong Netty 4.1, **new NioEventLoopGroup(workerCount)** đặt số thread I/O trong nhóm. **new NioEventLoopGroup()** dùng chính sách mặc định của Netty. Đừng lầm **số thread mặc định** với **số CPU vật lý của host**.

### Một bảng định hướng, không phải benchmark giả

| Hiện tượng được đo | Có nên tăng worker EventLoop ngay? | Hành động ưu tiên |
| --- | --- | --- |
| CPU I/O thấp, latency tốt, nhiều socket nhàn | Thường không | Giữ đơn giản, đo bộ nhớ/socket/timeout |
| I/O threads bận đều, CPU vẫn còn, p99 xấu | Có thể thử | Tăng có kiểm soát, benchmark lại |
| CPU tiến trình/quota đã đầy, throttling cao | Thường không giúp | Tối ưu codec, CPU, giới hạn tải hoặc cấp thêm CPU |
| Một EventLoop nóng, các loop khác rảnh | Chưa chắc | Xác định hot Channel/handler và sự lệch tải |
| Handler gọi JDBC/HTTP đồng bộ | Không phải giải pháp chính | Offload blocking; giới hạn executor/queue |
| Outbound queue tăng do client đọc chậm | Không giải quyết gốc | Backpressure, hạn chế bộ nhớ, giảm nguồn phát |
| Chỉ có accept/bind lỗi do giới hạn hệ thống | Không trực tiếp | Kiểm tra backlog, fd limit, tài nguyên và lỗi hệ điều hành |

## 7. Ví dụ Netty 4.1: cấu hình worker thread từ tham số runtime

Ví dụ TCP line server sau tạo **một boss EventLoop** và số worker EventLoop xác định từ tham số chạy **-Ddemo.ioWorkers=N**, nếu không có thì lấy **NettyRuntime.availableProcessors()** làm **điểm khởi đầu thực nghiệm**. Client gửi một dòng UTF-8 kết thúc bằng **newline**, server phản hồi **ACK**.

**Không coi giá trị mặc định trong ví dụ là khuyến nghị tối ưu cho mọi môi trường.** Cấu hình có thể thay đổi sau khi đo tải. Để chạy trên dự án Java, dùng các module Netty 4.1.x phù hợp (bài thực hành nhỏ có thể dùng artifact **io.netty:netty-all** thuộc cùng một phiên bản).

**EventLoopSizingServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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
import io.netty.util.NettyRuntime;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class EventLoopSizingServer {
    static final int MAX_LINE_BYTES = 4 * 1024;

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            // Handler phải nhanh: không có JDBC/sleep/HTTP blocking.
            ctx.writeAndFlush("ACK " + message + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int workerThreads = Integer.getInteger(
            "demo.ioWorkers", NettyRuntime.availableProcessors());
        if (workerThreads < 1) {
            throw new IllegalArgumentException(
                "demo.ioWorkers phải >= 1");
        }

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup(workerThreads);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("stringDecoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind(
                    new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();

            System.out.println("Boss=1, worker=" + workerThreads);
            System.out.println("Server đang nghe 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

Chạy trên một môi trường phù hợp, ví dụ:

~~~text
java -Ddemo.ioWorkers=2 EventLoopSizingServer
java -Ddemo.ioWorkers=4 EventLoopSizingServer
java -Ddemo.ioWorkers=8 EventLoopSizingServer
~~~

Đây là cú pháp truyền tham số JVM mang tính minh họa: khi chạy ứng dụng có dependency và build tool, cần dùng classpath hoặc lệnh chạy của dự án tương ứng. Các lần thử **phải thực hiện lần lượt**, vì cùng bind **127.0.0.1:9000**; không chạy đồng thời ba server trên một cổng.

### Tại sao ví dụ có một boss?

**ServerBootstrap.group(bossGroup, workerGroup)** dùng group thứ nhất để vận hành parent/listening Channel và group thứ hai cho child SocketChannel. **ReplyHandler** chạy theo EventLoop của từng child Channel; số lượng **workerThreads** giới hạn số I/O thread xử lý các child Channel của server.

**ServerBootstrap.handler(...)** (nếu dùng) chỉ thêm handler vào parent Channel; **childHandler(...)** tạo pipeline cho socket client. Vì mục tiêu là xử lý line message từ client, framing và business handler phải đặt ở **childHandler**.

### Vì sao không chạy blocking trong ví dụ?

**bind(...).sync()** và **closeFuture().sync()** ở **main thread**, nên có thể dùng để đồng bộ quá trình khởi động/chờ đóng. Trong **channelRead0**, ứng dụng chỉ thao tác với String và gửi phản hồi bất đồng bộ; không gọi **sync()**, **await()**, **Thread.sleep(...)**, truy vấn DB hay chờ network.

**LineBasedFrameDecoder** xử lý ranh giới thông điệp trên **TCP byte stream**. Một lần socket read có thể mang một phần hoặc nhiều dòng; điều đó không ảnh hưởng đến số lượng message được handler xử lý khi codec có đủ dữ liệu. Với **UDP**, mỗi datagram có ranh giới riêng và không có bước accept child SocketChannel như TCP.

### Một cấu hình thực tế cần gì thêm?

Ví dụ chỉ bind **loopback** để thực hành. Nếu triển khai ra mạng ngoài, cần bổ sung **TLS/SslHandler**, xác thực, timeouts, giới hạn kích thước request, connection limits, logging có kiểm soát và chính sách backpressure. Chỉ tăng EventLoop **không thay thế các yêu cầu bảo mật hoặc vận hành**.

## 8. Quy trình đo và tinh chỉnh số EventLoop

Một benchmark có ý nghĩa phải xác định trước **workload đại diện** và **SLO**. Quy trình sau dùng được với **NIO** hoặc native transport, miễn là cố định biến cấu hình ngoài số worker thread.

### Bước 1 — Mô tả workload và tài nguyên

Ghi lại:

- Số kết nối TCP/UDP, tỷ lệ kết nối nhàn, kết nối mới mỗi giây.
- Message/giây, byte/giây, phân bố kích thước, phần trăm đọc/ghi, burst và số hot Channel.
- Codec/framing, TLS có hay không, dữ liệu có được nén hay không.
- Số CPU hiệu dụng/container quota, RAM, giới hạn file descriptor, JVM heap/direct memory, phiên bản Netty, JDK, hệ điều hành và transport.
- Tỷ lệ tác vụ nghiệp vụ được thực thi ngay trên EventLoop so với được offload.

### Bước 2 — Chọn một baseline có thể lặp lại

Chạy cấu hình mặc định hoặc một giá trị explicit hợp lý, cho JVM/ứng dụng warm up. Thu thập nhiều lần trong điều kiện tương đương và tránh trộn warmup với phép đo chính.

Tạo các mốc tải: **thấp**, **tải mong đợi**, **cao điểm**, **quá tải có kiểm soát**. Đừng chỉ test 1.000 kết nối nhưng dùng kết quả để chọn cấu hình production cho 100.000 kết nối với traffic pattern khác.

### Bước 3 — Thử các giá trị worker có chủ đích

Ví dụ nếu baseline là 4, lần lượt thử **2, 4, 6, 8** hoặc một dải phù hợp CPU quota và phép đo. Giữ các yếu tố khác cố định. Khi mỗi cấu hình tăng tải, xác định điểm p99 bắt đầu xấu rõ rệt, lỗi/timeout tăng hoặc throughput không còn cải thiện.

### Bước 4 — Đọc nhiều chỉ số đồng thời

| Chỉ số | Vì sao cần | Gợi ý giải thích |
| --- | --- | --- |
| Throughput thành công | Khả năng phục vụ thực | Throughput cao nhưng lỗi cao không phải cải thiện |
| p50, p95, p99 latency | Đo đuôi độ trễ | p99 xấu khi một số EventLoop/Channel bị kẹt |
| CPU của process và quota throttling | Phát hiện trần tính toán | CPU đầy thì thêm thread có thể chỉ tăng scheduling |
| EventLoop scheduling delay | Đo độ trễ tác vụ chờ được chạy | Cao khi loop bận, blocking hoặc GC |
| GC pauses và heap/direct memory | Nhận diện áp lực bộ nhớ | Tăng thread và backlog có thể kéo theo allocation |
| Active Channel và connection failures | Đánh giá accept/connection limit | Không được nhầm socket limit với I/O thread count |
| Outbound writability, queue và send failures | Đánh giá client chậm/backpressure | Queue tăng ngay cả khi CPU còn rảnh |
| Decoder errors, request timeouts, TLS failures | Chất lượng phục vụ | Cần xác định lỗi phát sinh ở tầng nào |

Netty không có một metric “% busy cho mọi EventLoop” hoàn toàn portable trong API công khai. Có thể đo **độ trễ của tác vụ được schedule**, lấy số liệu executor theo implementation khi hỗ trợ và quan sát profiler/JFR để xem thread nào bận ở codec, TLS, logging hay business code. **Không đo scheduling delay bằng cách đưa thêm tác vụ blocking vào EventLoop.** Cần hạn chế overhead của instrumentation khi benchmark.

### Bước 5 — Kết luận dựa trên giới hạn rõ ràng

Chọn cấu hình **nhỏ nhất đáp ứng SLO với headroom phù hợp** trong workload mục tiêu, thay vì cấu hình có số EventLoop lớn nhất. Ghi lại quyết định, số liệu baseline, CPU quota, transport và tải. Khi service thay đổi codec, TLS, traffic hoặc tài nguyên, benchmark lại.

### Dữ liệu ví dụ giả định để luyện cách đọc

Bảng dưới đây là **số minh họa giả lập**, không phải benchmark Netty:

| Worker EventLoop | Throughput hợp lệ (req/s) | p99 latency | CPU process | Nhận xét |
| ---: | ---: | ---: | ---: | --- |
| 2 | 30.000 | 65 ms | 48% tổng quota | I/O loops có thể đang là giới hạn |
| 4 | 51.000 | 24 ms | 73% tổng quota | Cải thiện rõ |
| 8 | 53.000 | 21 ms | 91% tổng quota | Lợi ích thêm thấp |
| 16 | 51.500 | 34 ms | 98% tổng quota | Có thể xuất hiện overhead/contension |

Với bộ số giả này, **4 hoặc 8** là ứng viên để kiểm tra tiếp, tùy SLO và headroom. Không kết luận ngay **8** là tối ưu: cần xác định vì sao CPU/latency biến đổi, kiểm tra tải cao điểm và lặp lại phép đo. Không được sử dụng các giá trị minh họa này làm hướng dẫn cấu hình production.

## 9. EventLoop bị chặn: thêm thread chỉ che bớt triệu chứng

Ví dụ sai thường gặp:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    // Sai trong EventLoop: JDBC đồng bộ có thể chặn hàng trăm ms.
    String reply = database.lookupSync(request);
    ctx.writeAndFlush(reply + "\n");
}
~~~

Nếu worker EventLoop xử lý 500 Channel, một lời gọi blocking dài ở một Channel có thể khiến các Channel còn lại bị trì hoãn. Tăng số EventLoop có thể chia bớt kết nối để giảm phạm vi ảnh hưởng, nhưng **không sửa nguyên nhân** và có thể làm tăng số truy vấn DB đồng thời ngoài khả năng của database.

### Chuyển công việc blocking sang executor có giới hạn

Ví dụ dưới đây là phần logic minh họa cho handler đang nhận **String**; **businessPool** là **ThreadPoolExecutor có số thread và hàng đợi giới hạn**, được tạo và quản lý vòng đời bên ngoài:

~~~java
// Mảnh code bên trong channelRead0(ctx, request), không phải lớp độc lập:
try {
    businessPool.execute(() -> {
        String result;
        try {
            result = database.lookupSync(request); // Thread nghiệp vụ.
        } catch (Exception failure) {
            result = "ERROR";
        }

        final String reply = result;
        // Trả quyền thao tác logic Channel về executor của ctx.
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(reply + "\n");
            }
        });
    });
} catch (java.util.concurrent.RejectedExecutionException overloaded) {
    ctx.writeAndFlush("BUSY\n");
}
~~~

**Các ràng buộc phải giữ:**

1. **Executor có giới hạn** thread và queue, kèm rejection policy phù hợp. Không dùng **CallerRunsPolicy** cho tác vụ blocking được submit từ EventLoop, vì nó có thể khiến chính EventLoop phải chạy tác vụ bị từ chối.
2. **Timeout và hủy**: các nhiệm vụ đã xếp có thể tiếp tục chạy sau khi Channel đóng. Cần deadline và cơ chế dọn dẹp/hủy hợp lý.
3. **Thứ tự phản hồi**: hai nhiệm vụ của cùng Channel có thể hoàn tất đảo thứ tự. Nếu protocol đòi hỏi thứ tự, phải gắn request ID hoặc điều phối lại kết quả.
4. **ByteBuf ownership**: đoạn ví dụ offload một String bất biến. Nếu offload ByteBuf, phải chuyển ownership hoặc **retain/release** theo đúng hợp đồng; handler inbound có thể tự release buffer ngay khi callback kết thúc.
5. **Bảo vệ downstream**: nếu DB connection pool là giới hạn, phải điều tiết số truy vấn đang chạy. Nhiều I/O thread không tạo thêm kết nối DB hoặc năng lực xử lý của dịch vụ bên ngoài.

Netty có **DefaultEventExecutorGroup** cho phép lắp một số handler vào executor khác thông qua **pipeline.addLast(group, handler)**. Cơ chế này hữu ích trong những tình huống phù hợp, nhưng không miễn trừ yêu cầu **giới hạn công việc, quản lý thứ tự, timeout và vòng đời executor**.

## 10. Hot Channel, fairness và CPU bị phân bố lệch

Một **worker EventLoop** thường phục vụ nhiều Channel, nhưng lượng CPU không tự chia đều:

~~~text
Worker EventLoop #1: Channel A (rất bận) + B + C  -> p99 cao
Worker EventLoop #2: Channel D + E + F            -> còn rảnh
Worker EventLoop #3: Channel G + H + I            -> còn rảnh
Worker EventLoop #4: Channel J + K + L            -> còn rảnh
~~~

Nếu **Channel A** decode dữ liệu rất lớn liên tục, EventLoop #1 có thể không kịp chạy những callback khác. Việc thêm EventLoop #5 không chắc khiến A được di chuyển hoặc phân chia; Channel đã được gắn EventLoop trong vòng đời đăng ký.

Các chiến lược xử lý:

- **Giảm thời gian callback:** xử lý nhanh các bước framing/validation, tránh cấp phát hoặc logging vô ích.
- **Tách phần CPU thuần nặng:** đưa sang bounded business pool nếu phù hợp, giữ lại logic I/O ngắn; cân nhắc thứ tự và ownership.
- **Giới hạn công việc theo Channel:** message size, số message đang chờ, hạn mức rate và policy chống một peer độc chiếm.
- **Phân phối workload ở tầng ứng dụng:** nhiều shard/partition hoặc nhiều kết nối khi semantics cho phép; không cố buộc một TCP Channel được xử lý đồng thời trên nhiều EventLoop.
- **Đo độ lệch:** CPU profiler, thread dump khi cần, handler latency và per-peer message rate giúp xác định nơi nóng.

**Tăng worker count có thể cải thiện fairness trong nhóm kết nối có tải tương đối độc lập**, nhưng không khắc phục một callback dài đang giữ độc quyền trên một EventLoop.

## 11. Backpressure, TLS, codec và transport ảnh hưởng ra sao?

### 11.1. Backpressure không biến mất khi thêm EventLoop

Khi client đọc chậm, dữ liệu đang chờ ghi có thể tích tụ trong Netty và các queue ứng dụng. **Channel.isWritable()** phản ánh trạng thái writability theo cơ chế/threshold của Netty, trong đó có **WriteBufferWaterMark**. Ứng dụng nên dùng **channelWritabilityChanged(...)**, giới hạn số byte/message đang pending và giảm/đóng nguồn phát có chủ đích.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Tín hiệu để tiếp tục gửi từ hàng đợi có giới hạn nếu còn việc.
        // Không xếp mọi pending message vào Channel cùng một lúc.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Đây chỉ là hình dạng callback, chưa phải thuật toán backpressure hoàn chỉnh. **isWritable()** không xác nhận peer đã đọc dữ liệu. **ChannelFuture của writeAndFlush** thông báo kết quả thao tác ghi của Netty/transport, không phải acknowledgment nghiệp vụ.

**AUTO_READ=false** có thể được sử dụng để điều tiết inbound trong kiến trúc thích hợp, nhưng phải có điều kiện **đọc lại** khi năng lực xử lý hồi phục. Với TCP, việc dừng đọc có thể tác động điều khiển luồng ở các tầng dưới; với UDP, datagram có thể bị drop khi receive queue quá tải. Số EventLoop cao không bảo đảm UDP không mất gói.

### 11.2. Codec và ByteBuf

Pipeline như **LengthFieldBasedFrameDecoder**, **ByteToMessageDecoder** hoặc codec ứng dụng có thể tiêu thụ nhiều CPU và cấp phát bộ nhớ. Nếu một payload chứa dữ liệu phức tạp, hãy đo CPU của decoder và giới hạn message size trước khi tăng EventLoop.

**ByteBuf** có thể dùng direct memory và reference counting. **SimpleChannelInboundHandler** mặc định có thể tự release inbound message sau callback. Khi một tác vụ bất đồng bộ giữ ByteBuf quá callback hoặc chuyển buffer sang outbound, cần **retain()/release()** đúng ownership. Tăng số EventLoop không sửa rò rỉ reference count hoặc double release.

### 11.3. TLS và native transport

**SslHandler** chạy các bước TLS handshake và mã hóa/giải mã trên pipeline. TLS có thể tăng đáng kể CPU/message, làm thay đổi \(S_{\mathrm{cpu}}\) trong mô hình sizing. Benchmark **TLS bật** nếu production dùng TLS. Không lấy kết quả echo TCP không mã hóa làm cơ sở quyết định worker count cho hệ thống HTTPS/TLS thực.

**NioEventLoopGroup**, **EpollEventLoopGroup** và **KQueueEventLoopGroup** có chi phí vận hành khác nhau tùy nền tảng. Khi chuyển transport, đo lại cùng workload và phiên bản Netty; native transport không đồng nghĩa luôn cần ít EventLoop hơn.

## 12. Kiểm thử pipeline với EmbeddedChannel và giới hạn của unit test

**EmbeddedChannel** dùng để kiểm tra handler/codec trong bộ nhớ; nó **không mở socket thật** và không tạo một nhóm NioEventLoopGroup theo cấu hình server. Vì vậy không dùng kết quả unit test EmbeddedChannel để kết luận số worker thread tối ưu.

Test JUnit 5 dưới đây xác minh handler mẫu ở mục 7 xử lý hai line message riêng khi cả hai đến trong **cùng một ByteBuf**. Đặt test cùng package với **EventLoopSizingServer** để có thể truy cập nested **ReplyHandler**:

**EventLoopSizingServerTest.java**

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

class EventLoopSizingServerTest {
    @Test
    void twoLinesProduceTwoResponses() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(EventLoopSizingServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new EventLoopSizingServer.ReplyHandler());

        ByteBuf first = null;
        ByteBuf second = null;
        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PING\nPONG\n", StandardCharsets.UTF_8));

            first = channel.readOutbound();
            second = channel.readOutbound();
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("ACK PING\n",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("ACK PONG\n",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (first != null) {
                first.release();
            }
            if (second != null) {
                second.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test bảo đảm framing/handler đúng và dọn outbound ByteBuf. Để kiểm tra lựa chọn **EventLoop count**, cần thêm **integration/load test với socket thật**: nhiều Channel, nhiều mức message rate, cài đặt workerThreads khác nhau, đo CPU và p99. Nếu kiểm tra event-loop lag, phải đưa nguồn tải đủ đại diện và đo từ nhiều góc độ; test chỉ chạy một EmbeddedChannel không phản ánh tranh chấp thread, queue kernel hay scheduling của hệ điều hành.

## 13. Những sai lầm thường gặp khi sizing

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Có 50.000 kết nối thì cần 50.000 EventLoop.” | Một EventLoop phục vụ nhiều Channel | Sizing theo công việc I/O thực và tài nguyên |
| “Số worker bắt buộc luôn bằng 2 × CPU.” | Đó có thể là default của phiên bản, không phải tối ưu mọi workload | Bắt đầu bằng default hoặc baseline đo được rồi benchmark |
| “Tăng thread đủ nhiều sẽ chữa handler blocking.” | Thread I/O vẫn bị chặn; downstream có thể quá tải | Offload blocking với executor/queue giới hạn |
| “CPU trung bình thấp nghĩa là mọi EventLoop đều rảnh.” | Hot Channel làm tải lệch mạnh | Quan sát per-thread/per-peer và p99 |
| “Càng nhiều EventLoop càng ít latency.” | Scheduling/cache/context switching có overhead | So sánh cùng workload, CPU quota và SLO |
| “Benchmark không TLS dùng được cho server TLS.” | TLS thay đổi CPU, memory và handshake | Benchmark đúng codec/TLS production |
| “isWritable() là thước đo CPU EventLoop.” | Writability liên quan đường ghi và outbound queue | Đo latency, CPU, profiler, queue riêng |
| “Đã dùng EventLoop là thread-safe toàn hệ thống.” | Nhiều Channel/EventLoop và business pool có thể chạy song song | Xác định ownership và đồng bộ trạng thái dùng chung |
| “Nhiều worker sẽ làm database nhanh hơn.” | DB connection pool/CPU/IO là giới hạn độc lập | Giới hạn concurrency và đo downstream |
| “EmbeddedChannel test chứng minh thông số thread tối ưu.” | EmbeddedChannel không vận hành socket/I/O worker thật | Load test với TCP/UDP socket và tài nguyên giống production |

## 14. Bài tập thực hành và tự đánh giá

### Bài tập A — Sizing theo CPU

Một Netty server có **80.000 message/s**, mỗi message tiêu thụ trung bình **25 µs CPU** trên EventLoop (đã đo bằng workload đại diện):

1. Tính \(W\) theo CPU-s/s.
2. Ước lượng \(\rho_{\mathrm{avg}}\) nếu có 2, 4 hoặc 8 worker EventLoop, giả định tải được phân đều và đủ CPU.
3. Nếu container chỉ được cấp quota 2 CPU, giải thích vì sao tăng từ 4 lên 8 worker không tạo ra thêm năng lực CPU thực.
4. Nêu ít nhất ba yếu tố khiến con số thực tế khác dự đoán.

*Gợi ý:* \(W = 80{,}000 \times 25\,\mu s = 2\) CPU-s/s. Với 4 EventLoop, mức bận lý tưởng trung bình là khoảng 50% **nếu** được cấp đủ CPU, không nghẽn ở chỗ khác và phân phối đều.

### Bài tập B — Phát hiện hot Channel

Có tám worker EventLoop, CPU trung bình toàn process chỉ 40%, nhưng **EventLoop #2** gần như luôn 100% và p99 của một nhóm client tăng cao. Một TCP connection gửi 30.000 message/s, mỗi message cần 40 µs xử lý trên EventLoop.

Hãy tính tải CPU của connection đó, giải thích vì sao thêm tám EventLoop chưa chắc cải thiện và đề xuất ba cách giảm chi phí trên EventLoop hoặc phân chia workload hợp lệ.

### Bài tập C — Thử cấu hình thực nghiệm

Chạy server ở mục 7 lần lượt với **2**, **4** và **8** worker EventLoop trên môi trường kiểm soát. Gửi nhiều line message với mức kết nối/tải cố định. Tạo bảng gồm throughput hợp lệ, p95/p99, CPU process, tỷ lệ lỗi và event-loop scheduling delay; giải thích lựa chọn cuối dựa trên SLO. Không tự tạo số liệu nếu chưa chạy phép đo.

### Bài tập D — Handler blocking và giới hạn downstream

Một handler đang gọi JDBC đồng bộ mất 200 ms. Hãy vẽ kiến trúc gồm **I/O EventLoop → bounded business executor → DB pool → trả kết quả về Channel**. Xử lý rõ tình huống queue đầy, Channel đóng trước khi query xong, hai response hoàn tất ngược thứ tự và yêu cầu cleanup.

### Bài tập E — Backpressure

Một server có 5.000 client; 100 client trong số đó gần như ngừng đọc phản hồi. Mô tả cách **WriteBufferWaterMark**, **isWritable()**, **channelWritabilityChanged(...)**, buffer giới hạn và điều tiết nguồn phát phối hợp để tránh tăng memory. Giải thích vì sao chỉ tăng worker EventLoop từ 8 lên 32 không giải quyết được client đọc chậm.

### Câu hỏi tự kiểm tra

1. Vì sao số **Channel** có thể lớn hơn nhiều số **EventLoop thread**?
2. Vai trò của **boss** và **worker** trong ServerBootstrap khác nhau thế nào?
3. Mặc định số thread thường gặp trong Netty 4.1 dựa trên yếu tố nào, và vì sao vẫn cần đo thực tế?
4. 100.000 message/s × 40 µs CPU/message tương ứng bao nhiêu CPU-s/s?
5. Điều gì xảy ra khi một Channel quá nóng nhưng các EventLoop khác rảnh?
6. Vì sao CPU quota của container quan trọng hơn số core vật lý của host khi sizing?
7. Vì sao một phép benchmark echo TCP không có TLS không đủ để chọn số EventLoop cho dịch vụ có TLS và nhiều codec?
8. Khi nào nên chuyển tác vụ ra business executor, và vì sao phải giới hạn queue?
9. Vì sao **EmbeddedChannel** hữu ích cho codec nhưng không đo được hiệu năng EventLoopGroup với socket thật?
10. Trong bài toán client chậm, **backpressure** khác với **tăng workerThreads** ở mục tiêu nào?

**Tiêu chí hoàn thành:** Người học biết tính điểm khởi đầu bằng workload và CPU hiệu dụng, phân biệt boss/worker/business executor, giải thích được hot Channel và blocking handler, tự benchmark các mức worker để so sánh **throughput, p95/p99, CPU, queue và lỗi**, và không dùng số kết nối hoặc một công thức mặc định làm đáp án tuyệt đối.

## 15. Tài liệu tham khảo

- **Netty 4.1 — EventLoopGroup / EventLoop:** https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html và https://netty.io/4.1/api/io/netty/channel/EventLoop.html.
- **Netty 4.1 — NioEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html.
- **Netty 4.1 — ServerBootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html.
- **Netty 4.1 — MultithreadEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/MultithreadEventLoopGroup.html, tham khảo cấu hình số EventLoop thread mặc định.
- **Netty 4.1 — NettyRuntime:** https://netty.io/4.1/api/io/netty/util/NettyRuntime.html, xem cách Netty nhận biết processor khả dụng.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html.
