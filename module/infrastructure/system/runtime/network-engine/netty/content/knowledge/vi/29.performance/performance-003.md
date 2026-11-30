# EventLoop count, CPU khả dụng và tranh chấp tài nguyên trong Netty

## 1. Bài toán hiệu năng thực tế

Netty xây dựng client/server mạng bất đồng bộ quanh `Channel`, `ChannelPipeline` và `EventLoop`. Khi server TCP xử lý nhiều kết nối, tăng số luồng `EventLoop` nghe có vẻ là cách đơn giản để tăng thông lượng. Tuy nhiên, máy có 4 vCPU không tự động chạy nhanh hơn chỉ vì ta tạo 16 hay 64 event loop. Các luồng vẫn phải chia sẻ thời gian CPU, cache, băng thông mạng, bộ cấp phát bộ nhớ và các tài nguyên của ứng dụng.

Chủ đề **“EventLoop count, CPU khả dụng và tranh chấp tài nguyên”** tập trung vào ba quyết định: cần bao nhiêu worker để phục vụ I/O, máy thực sự cấp bao nhiêu năng lực CPU (kể cả container), và khi p99 latency hoặc throughput xấu đi thì nút thắt nằm ở đâu.

Sau bài này, người học có thể:

- Giải thích quan hệ giữa `EventLoopGroup`, `EventLoop` và `Channel`; phân biệt số kết nối với số luồng.
- Đánh giá số CPU logic JVM nhìn thấy, CPU quota/cpuset và tác động của throttling.
- Lập cấu hình số boss/worker và chọn giá trị bằng benchmark, không dựa vào một “công thức thần kỳ”.
- Nhận diện blocking handler, channel nóng, lock contention, CPU oversubscription, GC và write backlog.
- Sử dụng số đo để kiểm tra cách tối ưu, đồng thời bảo đảm reference counting, backpressure và không chặn event loop.

Bài học dùng **Netty 4.1, Java và TCP/NIO** làm ví dụ. Nguyên lý cũng liên quan HTTP, UDP, WebSocket, TLS và các transport như epoll/kqueue; cần đo lại khi thay đổi hệ điều hành, giao thức hay cách triển khai.

## 2. EventLoop quản lý nhiều Channel như thế nào?

Trong server Netty thông thường, **boss group** chấp nhận kết nối trên `ServerChannel`, còn **worker group** quản lý những `SocketChannel` đã được chấp nhận. Một `Channel` được đăng ký với một `EventLoop`; trong vận hành thông thường, các sự kiện và handler không offload của channel đó chạy trên cùng event loop theo thứ tự. Một event loop có thể quản lý rất nhiều channel; **Netty không tạo một thread cho mỗi connection**.

~~~text
                       TCP clients
                    /      |      \
                   v       v       v
                 ServerSocketChannel
                         |
              Boss EventLoop (accept)
                         |
                   Worker group
              +----------+----------+
              |          |          |
              v          v          v
          EventLoop 0 EventLoop 1 EventLoop 2
          Channel A   Channel B   Channel D
          Channel C   Channel E   Channel F
              |          |          |
       I/O readiness + scheduled task + pipeline callback
~~~

Một `EventLoop` được thực thi bởi một thread và luân phiên xử lý I/O readiness event, task trong hàng đợi, các callback của pipeline. Vì thế, tại một thời điểm **một thread EventLoop chỉ chạy được một đoạn Java trên chính nó**. Nếu `channelRead` của channel A chặn 200 ms thì channel C chung EventLoop 0 có thể phải chờ, dù C không liên quan A.

Nhiều worker có thể tăng khả năng xử lý song song **giữa các channel**, nhưng một kết nối duy nhất rất nóng vẫn có thể giới hạn ở một event loop nếu toàn bộ xử lý chạy tuần tự trên loop đó. Phân bổ số kết nối tương đối đồng đều cũng chưa bảo đảm phân bổ **lượng CPU xử lý** đồng đều: một channel có thể phát sinh nhiều sự kiện hơn hàng nghìn channel nhàn rỗi.

| Đại lượng | Có nghĩa là | Không có nghĩa là |
| --- | --- | --- |
| Số `Channel` | Số kết nối/đối tượng giao thức đang được phục vụ | Số thread cần tạo |
| Số `EventLoop` | Số luồng điều phối I/O và task thuộc group | Số CPU ứng dụng được cấp |
| Số logical processor | Số CPU logic môi trường/JVM nhận diện | Số lõi vật lý độc lập hoặc CPU quota chắc chắn |
| CPU utilization | Tỷ lệ năng lực CPU đang bị tiêu thụ | Chỉ báo đầy đủ về độ trễ của từng event loop |

## 3. Hiểu đúng CPU khả dụng

**Logical CPU và physical core:** CPU hỗ trợ SMT/hyper-threading có thể cung cấp nhiều logical processor cùng chia sẻ một phần tài nguyên của lõi. VM và container còn đặt thêm giới hạn CPU. Vì vậy, câu “máy có 32 CPU” chưa nói rõ service thực sự được phép dùng bao nhiêu.

- **CPU quota:** cgroup giới hạn lượng CPU time trong chu kỳ. Ví dụ với cgroup v2, `cpu.max` có giá trị `400000 100000` nghĩa là quota tương đương **4 CPU**; `max 100000` biểu thị không đặt quota cứng bằng tham số này.
- **Cpuset/affinity:** giới hạn những CPU logic mà tiến trình được phép chạy.
- **CPU weight/shares:** ưu tiên tương đối trong điều kiện tranh chấp, không đồng nghĩa với quota cứng.
- **CPU throttling:** khi nhóm dùng hết quota, hệ điều hành có thể hoãn việc chạy thread đến chu kỳ tiếp theo; tất cả worker còn task chờ cũng không được tiếp tục ngay.
- **CPU đồng cư trú:** worker chia sẻ ngân sách với GC, TLS, codec, application executor, log collector nội bộ và các công việc khác.

Trong Java, có thể xem con số JVM nhìn thấy:

~~~java
int jvmVisibleProcessors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM visible processors = " + jvmVisibleProcessors);
~~~

Giá trị này là **đầu vào để chọn baseline**, không phải kết quả benchmark. Khả năng JVM nhận diện cgroup/cpuset phụ thuộc JDK, phiên bản cập nhật, cờ JVM và môi trường. Có thể cấu hình `-XX:ActiveProcessorCount=N` trong các trường hợp có chủ đích. Cần đối chiếu số CPU JVM báo với quota, cpuset, mức CPU thực tế và metric throttling.

Trong Netty 4.1, mặc định số luồng của nhóm I/O như `NioEventLoopGroup` (khi không chỉ định số luồng) thường là **2 × `NettyRuntime.availableProcessors()`**, tối thiểu 1; system property `io.netty.eventLoopThreads` có thể thay đổi mặc định. `NettyRuntime.availableProcessors()` có cơ chế cấu hình riêng nên không nhất thiết giống `Runtime.getRuntime().availableProcessors()` mà ứng dụng vừa in ra. Hãy xác minh cấu hình group thực tế theo phiên bản ứng dụng, thay vì mặc định rằng giá trị 2 × CPU là tối ưu.

**Quota 4 CPU không cấm tạo hơn 4 thread**. Một service có thể có nhiều thread đang ngủ, chờ socket hoặc chờ I/O. Vấn đề hiệu năng là có bao nhiêu thread **cùng muốn được chạy** và làm việc bao lâu, ảnh hưởng thế nào tới scheduler, cache và độ trễ.

## 4. Các dạng tranh chấp tài nguyên

| Hiện tượng | Triệu chứng | Nguyên nhân/hướng kiểm tra |
| --- | --- | --- |
| **CPU oversubscription** | Tăng worker, throughput không đổi nhưng p99 xấu hơn, context switch tăng | Tổng CPU time đã chạm quota; giảm worker thử nghiệm hoặc giảm CPU per-event |
| **Hot channel/hot loop** | Một event loop gần 100% trong khi nhiều loop rảnh | Một channel phát quá nhiều sự kiện hoặc mọi xử lý nặng dồn vào một loop |
| **Blocking handler** | Nhiều channel trên cùng loop chậm đồng loạt | `Thread.sleep()`, `Future.get()`, JDBC, file I/O, gọi HTTP đồng bộ hoặc lock |
| **Lock/shared pool contention** | Các thread đều chờ `synchronized`, lock hoặc một pool nhỏ | State dùng chung, database connection pool, logger đồng bộ hoặc critical section quá dài |
| **TLS/codec/CPU work** | Worker bận giải mã, nén/giải nén, parse payload lớn | Tối ưu xử lý, giới hạn kích thước, cân nhắc offload việc CPU-bound |
| **GC/cấp phát bộ nhớ** | Pause, allocation rate cao, latency dao động | Tạo object trung gian, vòng đời `ByteBuf`, direct memory hoặc thiết lập heap |
| **Network/write backlog** | `Channel.isWritable()` false, queue ghi tăng, CPU có thể còn dư | Peer nhận chậm, NIC/socket bão hòa; cần backpressure và kiểm tra mạng |

Các luồng khác nhau vẫn có thể tranh chấp cùng một cache có lock toàn cục hoặc connection pool database. Khi đó thêm event loop thường làm tăng thời gian chờ, không làm tài nguyên phía sau phục vụ nhanh hơn.

Ví dụ **sai** trong callback Netty:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    blockingDatabaseCall();  // Có thể chờ hàng trăm mili giây
    ctx.fireChannelRead(msg);
}
~~~

Ngay cả khi CPU của host còn rảnh, event loop đang chờ database không xử lý được các channel khác. Cần dùng API I/O bất đồng bộ hoặc offload phần blocking sang executor có giới hạn thread và độ dài hàng đợi. Đưa kết quả về đúng `ctx.executor()` khi thao tác với state của channel. `DefaultEventExecutorGroup` có thể giúp chuyển handler ra pool khác, nhưng vẫn cần theo dõi queue và hành vi khi quá tải.

Không offload vô điều kiện mọi callback: chuyển thread, tạo task, đồng bộ và sao chép dữ liệu đều có chi phí. Khi trao `ByteBuf` cho tác vụ bất đồng bộ, phải thiết kế `retain()/release()` để tránh use-after-release và memory leak; đồng thời bảo vệ thứ tự xử lý yêu cầu trên cùng một kết nối.

## 5. Mô hình ước lượng nhu cầu CPU

Một ước lượng đơn giản cho khối lượng CPU cần phục vụ:

\[
D_{\mathrm{CPU}} = \lambda \times S_{\mathrm{CPU}}
\]

Trong đó:

- \(\lambda\) là số sự kiện cần xử lý trong một giây (event/s).
- \(S_{\mathrm{CPU}}\) là **thời gian CPU thực sự dùng** trung bình cho một sự kiện (giây/event), khác với thời gian wall-clock bao gồm cả chờ I/O.
- \(D_{\mathrm{CPU}}\) có đơn vị **CPU-giây/giây**, tương đương số CPU hoạt động liên tục trong một mô hình lý tưởng.

Ví dụ một dịch vụ TCP có **CPU quota = 4**, nhận **40.000 sự kiện/s** với chi phí trung bình **50 microgiây CPU/sự kiện**:

\[
40{,}000 \times 50 \times 10^{-6} = 2\ \text{CPU-giây/giây}.
\]

Nhu cầu CPU sơ bộ là \(2 / 4 = 50\%\) ngân sách. Nếu tăng đến 80.000 sự kiện/s mà chi phí mỗi sự kiện giữ nguyên, nhu cầu trở thành **4 CPU-giây/giây**, chạm trần quota **trước khi tính thêm** GC, TLS, ghi log hoặc xử lý nghiệp vụ. Tăng từ 4 lên 8 event loop không biến quota 4 CPU thành 8 CPU.

Đây là mô hình định hướng: sự kiện thật không đồng nhất về chi phí; payload lớn, mã hóa, cache locality, syscall, sự phân bố tải và thời gian đỉnh có thể làm p99 xấu hơn nhiều so với dự đoán từ giá trị trung bình. Khi một loop bận sát 100%, task mới có thể tích tụ trong queue dù tổng mức sử dụng CPU toàn tiến trình chưa chạm 100%.

**Kết luận kỹ thuật của mô hình:** số event loop ảnh hưởng cách chia công việc và độ trễ lập lịch, trong khi CPU quota quyết định ngân sách CPU tổng cộng. Cần kiểm tra cả hai.

## 6. Chọn số EventLoop ban đầu

Không có một số worker tối ưu chung cho mọi server. Phương pháp nên theo một vòng lặp có kiểm chứng:

1. **Xác định ngân sách:** ghi lại quota, cpuset, CPU logic JVM thấy, JDK, Netty version, transport và các dịch vụ đồng cư trú.
2. **Phân loại workload:** nhiều kết nối nhàn rỗi hay ít kết nối rất nóng; request nhỏ hay lớn; TLS, codec, nghiệp vụ CPU-bound hay blocking.
3. **Chọn baseline:** với server TCP một cổng, có thể bắt đầu bằng **1 boss event loop** và worker count gần với CPU quota thực tế (ví dụ 4 worker nếu quota 4 CPU), rồi đo. Đây là giả thuyết, không phải giá trị chuẩn.
4. **Thử các cấu hình cạnh nhau:** chẳng hạn 2, 4, 6, 8 worker trên cùng quota 4 CPU; giữ nguyên tải, JVM, client, mạng và các biến khác.
5. **Chọn theo SLO:** không chỉ lấy throughput cao nhất mà còn xem p95/p99, error/timeout, headroom CPU, throttling, lag và memory.

Boss group thường chỉ cần một thread để accept ở server có **một listener**; không mặc định boss count phải bằng worker count. Một Netty client dùng event loop cho connect và I/O, không nhất thiết có boss/worker tách biệt. Việc đánh giá phải dựa trên vai trò thực của ứng dụng.

### Ví dụ cấu hình với Netty 4.1

Chương trình TCP echo dưới đây **chỉ định rõ số worker**, có thể dùng để thử thay đổi cấu hình. Đây là minh họa về thread-count và reference counting, không phải server echo hoàn chỉnh cho production.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class EventLoopSizingServer {
    public static void main(String[] args) throws InterruptedException {
        int reportedCpu = Runtime.getRuntime().availableProcessors();

        // Chạy với: java -Dapp.netty.ioThreads=4 ...
        // Mặc định ở đây là baseline tùy ứng dụng, không phải tối ưu sẵn.
        int ioThreads = Integer.getInteger(
            "app.netty.ioThreads", Math.max(1, reportedCpu)
        );
        if (ioThreads < 1) {
            throw new IllegalArgumentException(
                "app.netty.ioThreads must be >= 1"
            );
        }

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(ioThreads);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    // SimpleChannelInboundHandler auto-release
                                    // msg sau callback. Giữ reference
                                    // cho thao tác write bất đồng bộ.
                                    ctx.writeAndFlush(msg.retainedDuplicate());
                                }
                            }
                        );
                    }
                });

            // Chỉ block ở thread main để chờ server chạy/đóng.
            // Không gọi sync()/await() trong callback EventLoop.
            ChannelFuture bound = server.bind(8080).sync();
            bound.channel().closeFuture().sync();
        } finally {
            // Yêu cầu cả hai shutdown rồi mới chờ hoàn tất.
            io.netty.util.concurrent.Future<?> stopBoss =
                boss.shutdownGracefully();
            io.netty.util.concurrent.Future<?> stopWorkers =
                workers.shutdownGracefully();
            stopBoss.sync();
            stopWorkers.sync();
        }
    }
}
~~~

Các điểm cần hiểu trong ví dụ:

- `NioEventLoopGroup(ioThreads)` nhận số luồng tại lúc tạo group. Đổi `app.netty.ioThreads` sau đó không tự động tăng hoặc giảm số worker đã chạy.
- `SO_BACKLOG` kiểm soát phần hàng đợi kết nối chờ accept; `TCP_NODELAY` ảnh hưởng cách gửi TCP. Chúng không thay thế câu hỏi số worker.
- `SimpleChannelInboundHandler<ByteBuf>` tự giải phóng reference của inbound `msg` sau `channelRead0`. `retainedDuplicate()` tăng reference count cho outbound write và tránh giải phóng buffer trước khi gửi xong. Chuyển sang `ChannelInboundHandlerAdapter` đòi hỏi xem xét lại quyền sở hữu.
- Echo có thể tích lũy dữ liệu outbound nếu peer đọc chậm; cần theo dõi `Channel.isWritable()`, watermarks và tốc độ peer trong bài thử, không kết luận server tốt chỉ nhờ chịu được nhiều kết nối.
- So sánh trên `EpollEventLoopGroup`/`KQueueEventLoopGroup` nếu môi trường triển khai dùng transport tương ứng. Không suy thẳng kết quả NIO sang transport khác.

### Nhiều kết nối không đồng nghĩa cần nhiều event loop

Giả sử server có 20.000 socket mở, chỉ 200 socket phát sinh request liên tục. Một event loop có thể multiplex rất nhiều socket nhàn rỗi; tạo 20.000 thread sẽ tiêu thụ tài nguyên quản trị và scheduler mà không tăng ngân sách CPU. Trái lại, một connection gửi stream lớn có thể chiếm một loop dù toàn hệ thống chỉ có vài connection.

Việc channel được phân bổ tương đối đều vào các worker không đồng nghĩa **khối lượng tính toán** được chia đều. Nếu một channel tạo 80% workload, tăng worker thường không chữa bottleneck tại channel đó. Cần xem lại tính độc lập của các tác vụ, kiến trúc stream/connection và thứ tự xử lý giao thức trước khi song song hóa.

## 7. Đo dấu hiệu nghẽn tài nguyên

| Chỉ số | Cho biết điều gì? | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Messages/s, requests/s, bytes/s | Throughput đã hoàn thành | Thông lượng bền vững có tăng sau khi thay worker không? |
| p50/p95/p99, timeout/error | Độ trễ và chất lượng phục vụ | p99 có tăng đột biến ngay trước điểm bão hòa không? |
| CPU usage, quota, throttled time | CPU có đang cạn ngân sách không? | Có throttling do cgroup hay không? |
| Per-thread CPU, thread dump, CPU profile | Phân bố công việc và vị trí block | Chỉ một loop nóng hay tất cả cùng nóng/chờ khóa? |
| Event-loop scheduling delay | Task trễ so với thời điểm dự kiến | Loop có queue task hoặc bị callback chặn quá lâu không? |
| Pending tasks, executor queue | Việc đang chờ thực thi | Hàng đợi có tăng liên tục khi tải ổn định không? |
| GC pause, allocation rate, direct memory | Bộ nhớ và GC gây nhiễu latency | Có cấp phát quá mức hoặc lỗi reference counting không? |
| Write backlog, packet drop/retransmit | Khả năng gửi và tốc độ peer | NIC, socket hoặc downstream có đang nghẽn không? |

**Event-loop lag** có thể được ước lượng bằng cách lên lịch một task đo rất nhẹ trên từng event loop và so sánh thời điểm thực thi với deadline dự kiến, sử dụng đồng hồ đơn điệu như `System.nanoTime()`. Xuất histogram/aggregate, chọn tần suất nhỏ để phép đo không làm tăng tải nhiều. Lag đo thời gian **chờ được thực thi**, không đồng nghĩa thời gian CPU của callback.

Khi chẩn đoán bằng profile/thread dump, nên phân biệt:

- **CPU-bound:** loop thực thi codec, mã hóa, giải nén hoặc phép tính dài; cải thiện CPU per-event và cân nhắc offload tính toán nếu thích hợp.
- **Blocked:** loop đợi `Future.get()`, `Thread.sleep()`, JDBC, file I/O hay lock; sửa đường code đang chặn loop.
- **External dependency:** database/API/pool kết nối không đáp ứng kịp; tăng I/O worker không làm hệ thống phụ thuộc nhanh hơn.
- **Throttled:** task sẵn sàng nhưng OS không cấp CPU vì quota; tăng thread sẽ không tăng tổng CPU được cấp.

Nếu `Channel.isWritable() == false`, dữ liệu gửi có thể đang vượt tốc độ tiêu thụ. Cần áp dụng backpressure có kiểm soát, watermark và giới hạn khối lượng chờ. Điều chỉnh `AUTO_READ` chỉ khi có chiến lược bật lại và hiểu tác động đến giao thức; tránh khiến channel bị starvation hoặc giữ quá nhiều dữ liệu.

## 8. Thiết kế benchmark để chọn cấu hình

Xét dịch vụ Netty TCP chạy trong container có **quota 4 CPU**, xử lý payload nhỏ và trả về kết quả sau bước decode nhẹ. Muốn xác định số worker phù hợp, hãy thử `N = 2, 4, 6, 8` trên **cùng một môi trường**. Đây là các **giá trị thử nghiệm**, không phải khuyến nghị cố định.

1. **Giữ điều kiện so sánh:** cùng mã ứng dụng, JDK, Netty version, GC, memory limit, quota, cpuset, transport, TLS, client, số kết nối và kích thước payload.
2. **Warm-up:** cho JVM/JIT, connection pool và đường đi mạng hoạt động ổn định trước khi lấy số đo. Đừng chọn kết quả chỉ từ vài giây đầu.
3. **Tăng tải theo từng nấc:** đo khi client gửi 25%, 50%, 75%, 100% và cao hơn mức tải mục tiêu; ghi cả tốc độ *gửi vào* và tốc độ *hoàn tất* để không bỏ qua request tồn đọng.
4. **Giữ steady state:** mỗi mức tải phải chạy đủ lâu để thấy GC, throttling, tăng queue và timeout. Ghi nhận histogram p95/p99 thay vì chỉ lấy thời gian trung bình.
5. **Lặp lại:** thực hiện nhiều lượt đo để giảm ảnh hưởng nhiễu từ máy, mạng và JVM. Xem xu hướng chung và khoảng dao động.
6. **Chọn theo SLO:** ví dụ chỉ chấp nhận cấu hình có p99 dưới ngưỡng nghiệp vụ, tỷ lệ lỗi thấp, không tồn đọng tăng mãi và còn headroom CPU. Nếu mọi giá trị đều thất bại, điều tra bottleneck khác.

Ít nhất cần thử **hai dạng tải**: (a) nhiều kết nối nhàn rỗi và các burst nhỏ; (b) số kết nối nóng ít hơn nhưng frame/payload lớn. HTTP keep-alive, request pipelining (nếu có), WebSocket frame hoặc TLS handshake có thể làm chi phí khác hẳn TCP echo.

### Mẫu bảng ghi đo

| Worker | CPU quota | Throughput bền vững | p99 | CPU throttling | Event-loop lag | Nhận xét |
| ---: | ---: | --- | --- | --- | --- | --- |
| 2 | 4 CPU | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Ít luồng |
| 4 | 4 CPU | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Baseline |
| 6 | 4 CPU | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Tăng song song |
| 8 | 4 CPU | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Kiểm tra oversubscription |

Bảng chỉ minh họa **quy trình thu thập dữ liệu**, không chứa kết quả benchmark giả định. Nếu chỉ nhìn throughput, bạn có thể chọn cấu hình xử lý nhiều request hơn ở tải trung bình nhưng làm p99 hoặc timeout tăng mạnh khi gần bão hòa.

Đừng dùng `EmbeddedChannel` để đo CPU/thread scheduling của `NioEventLoopGroup`: `EmbeddedChannel` phù hợp test logic codec, pipeline, outbound/inbound, backpressure giả lập và vòng đời buffer trong đơn vị; nó không đại diện hoàn chỉnh cho selector của hệ điều hành, socket thật, NIC hoặc scheduler. Với tối ưu `EventLoop count` cần load test end-to-end trên máy/VM/container mục tiêu.

## 9. Năm tình huống chẩn đoán điển hình

### A. CPU đã gần hết quota, tăng từ 4 lên 8 worker thì p99 xấu hơn

Có thể có thêm thread ở trạng thái ready-to-run nhưng CPU time không tăng. Chuyển ngữ cảnh và tranh chấp cache nhiều hơn, quota dễ hết sớm, task phải chờ lâu hơn. Kiểm tra throttled time, CPU per-thread và context switches. Thử giảm worker và giảm CPU per-event; chỉ đề xuất tăng quota khi bằng chứng cho thấy service thật sự cần thêm năng lực CPU.

### B. CPU toàn tiến trình thấp nhưng có request chậm hàng trăm mili giây

CPU thấp không loại trừ một loop bị `Thread.sleep()`, chờ `Future.get()` hoặc chờ một lock. Dùng thread dump, event-loop lag và thời gian ở từng handler để tìm đoạn chặn. Chuyển blocking sang asynchronous API hoặc pool có bounded queue, thời hạn xử lý và cách trả lời khi từ chối yêu cầu; không để hàng đợi executor tăng vô hạn.

### C. Chỉ một CPU logic bận, các CPU khác rảnh

Một channel quá nóng có thể gắn vào một event loop, trong khi các loop khác ít việc. Đừng tự ý chạy nhiều handler của cùng channel đồng thời nếu giao thức yêu cầu thứ tự. Có thể tách những phép tính độc lập khỏi loop, sử dụng nhiều kết nối/stream nếu protocol cho phép hoặc chia tải theo khóa nghiệp vụ; kiểm chứng lại bảo toàn thứ tự và reference counting.

### D. Throughput đứng yên, outbound memory tăng

Nút thắt có thể là peer đọc chậm hoặc đường truyền bão hòa. Kiểm tra `Channel.isWritable()`, độ dài write queue, retransmission và tốc độ drain. Tăng worker có thể khiến dữ liệu dồn nhanh hơn. Cần backpressure, watermark, giới hạn dữ liệu đang chờ và kiểm tra `ByteBuf.release()`; memory leak không được sửa bằng tăng thread.

### E. Đưa handler sang `DefaultEventExecutorGroup` rồi vẫn timeout

Mặc dù I/O loop rảnh hơn, queue của executor nghiệp vụ có thể tăng hoặc các worker nghiệp vụ chạm CPU quota. Đo queue wait, execution time, pending tasks, CPU và phụ thuộc bên ngoài. Với việc CPU-bound, tăng thread quá năng lực CPU thường không giúp. Với việc blocking I/O, số thread có thể lớn hơn số core, nhưng phải giới hạn concurrency và không làm cạn connection pool downstream.

## 10. Thực hành và câu hỏi đánh giá

**Bài tập 1 — Nhận diện CPU thật.** Server có quota 2 CPU nhưng host có 16 logical CPU. Ứng dụng đang dùng mặc định `NioEventLoopGroup()` và pipeline có TLS + JSON codec. Hãy giải thích vì sao 16 logical CPU không bảo đảm 16 CPU cho service, cách kiểm tra số worker thực tế, và đề xuất ba cấu hình worker cần benchmark kèm metric đi theo.

**Bài tập 2 — Chặn EventLoop.** Trên môi trường thử nghiệm, cho một handler gọi `Thread.sleep(100)` với nhiều channel. Quan sát các channel cùng EventLoop chậm đi ra sao; sau đó thay bằng giải pháp offload có hàng đợi giới hạn. So sánh event-loop lag, p99, executor queue và hành vi khi queue đầy. Không đưa handler có `sleep` này vào môi trường vận hành.

**Bài tập 3 — Tải theo kết nối.** Thử 2/4/8 worker trên quota 4 CPU ở hai tình huống: 1.000 kết nối chủ động và 20.000 kết nối chủ yếu nhàn rỗi. Đo throughput, p99, throttling, CPU per-thread và network backlog; giải thích theo dấu hiệu thực nghiệm, không tự động quy mọi khác biệt cho số worker.

**Bài tập 4 — Giao thức và memory.** Chọn một pipeline HTTP, TCP custom, UDP hoặc WebSocket. Đánh dấu bước I/O ngắn, bước CPU-bound, bước blocking, state có khóa, điểm backpressure và nơi sử dụng `ByteBuf`. Đề xuất cách offload an toàn có quản lý `retain()/release()` và thứ tự thông điệp.

**Câu hỏi suy luận:** Nếu tăng worker từ 4 lên 8 làm throughput tăng 3% nhưng p99 tăng 80%, CPU throttling tăng và hàng đợi executor lớn dần, bạn sẽ chọn cấu hình nào? Không thể kết luận chỉ từ một số; cần so với SLO, đo nhiều lượt và xác định chi phí của việc tăng worker trước khi ra quyết định.

## 11. Checklist trước khi tối ưu EventLoop

- [ ] Xác định CPU JVM nhìn thấy, CPU quota/cpuset thật, CPU throttling và transport Netty đang dùng.
- [ ] Xác minh số boss/worker thực tế và cách cấu hình default/tường minh.
- [ ] Hiểu rằng mỗi event loop phục vụ nhiều channel và một channel nóng có thể làm một loop thành bottleneck.
- [ ] Handler trên EventLoop tránh `Thread.sleep()`, `Future.get()`, DB/file/network đồng bộ và critical section dài.
- [ ] Có số đo throughput, p95/p99, timeout, CPU per-thread, event-loop lag, GC, pending tasks và write backlog.
- [ ] Executor offload có giới hạn thread, bounded queue và chính sách rõ ràng khi quá tải.
- [ ] Việc offload giữ đúng thứ tự cần thiết của giao thức và quyền sở hữu `ByteBuf`.
- [ ] Benchmark có warm-up, kịch bản tải phù hợp, điều kiện đo ổn định và thử nghiệm lặp lại; không dùng `EmbeddedChannel` làm bằng chứng sizing I/O production.
- [ ] Số EventLoop cuối cùng được chọn theo SLO và số đo; đo lại sau khi thay quota, CPU, payload, TLS, codec hoặc handler.

**Điểm cần nhớ:** `EventLoop count` điều khiển cách phân phối và lập lịch công việc I/O; **CPU khả dụng** quyết định ngân sách thực thi; còn **tranh chấp tài nguyên** xác định nơi thời gian bị mất. Netty hiệu quả khi handler đủ ngắn, pipeline quản lý buffer đúng, backpressure hoạt động và số worker được lựa chọn bằng đo đạc.
