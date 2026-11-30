# Thiết lập log, số đo và công cụ chẩn đoán JVM

Một dịch vụ Netty có thể tiếp nhận hàng nghìn kết nối đồng thời, xử lý dữ liệu qua nhiều handler và thực hiện phần lớn công việc trên một nhóm EventLoop nhỏ. Khi độ trễ tăng, kết nối bị ngắt hoặc bộ nhớ trực tiếp cạn, chỉ nhìn vào log lỗi thường không đủ để tìm nguyên nhân. Ta cần kết hợp log có ngữ cảnh, metrics có thể so sánh theo thời gian và công cụ quan sát JVM để trả lời ba câu hỏi: chuyện gì đã xảy ra, mức độ ảnh hưởng ra sao và tài nguyên nào đang bị nghẽn.

Bài học này tập trung vào một dịch vụ client/server Netty dùng TCP hoặc UDP. Các ví dụ dùng Java, SLF4J, Logback và Micrometer; có thể thay thư viện ghi log hoặc metrics bằng lựa chọn tương đương của dự án. Các lệnh JVM áp dụng cho HotSpot/OpenJDK; một số lệnh và tùy chọn phụ thuộc phiên bản JDK, vì vậy cần đối chiếu với runtime đang triển khai.

## 1. Ba lớp quan sát cần phối hợp

| Lớp | Câu hỏi trả lời | Ví dụ trong dịch vụ Netty |
|---|---|---|
| Log | Sự kiện cụ thể nào đã xảy ra, ở kết nối hoặc yêu cầu nào? | Kết nối đóng, TLS handshake thất bại, frame sai định dạng, timeout |
| Metrics | Hiện tượng xảy ra thường xuyên đến đâu và đang tăng hay giảm? | Số channel hoạt động, thông lượng byte, độ trễ handler, số channel không writable |
| Chẩn đoán và profiling | JVM hoặc luồng nào đang tiêu thụ hay chờ tài nguyên? | Thread dump, GC log, JFR, heap/direct memory, CPU profile |

Log giúp điều tra một sự kiện; metrics cho biết phạm vi và xu hướng; profiling giúp tìm nguyên nhân bên trong tiến trình. Ba lớp phải dùng chung các khái niệm như transport, loại thao tác và mã kết quả để có thể nối dữ kiện. Nếu hệ thống có distributed tracing, hãy truyền trace ID qua ranh giới bất đồng bộ và ghi trace ID vào log tại những điểm xử lý quan trọng.

Một bộ quan sát tốt không cần ghi mọi byte hoặc tạo metric cho mọi kết nối. Nó cần cung cấp tín hiệu đủ để phân biệt lỗi mạng, lỗi giao thức, nghẽn EventLoop, backpressure, GC và thiếu bộ nhớ.

## 2. Thiết lập logging

### 2.1. Chọn backend và mức log

Netty sử dụng lớp logging nội bộ và có thể tích hợp với SLF4J khi backend SLF4J hiện diện trên classpath. Trong ứng dụng, nên thống nhất một facade như SLF4J và cấu hình backend tại một nơi. Không thay đổi logger factory sau khi các lớp Netty đã được khởi tạo.

Ví dụ cấu hình Logback tối giản:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="io.netty" level="INFO"/>
    <logger name="com.example.network" level="INFO"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

Trong môi trường phát triển, có thể tăng mức log của package ứng dụng hoặc bật DEBUG cho một thành phần cụ thể. Ở production, giữ mức mặc định vừa đủ và tăng log có thời hạn khi điều tra. Không bật DEBUG/TRACE toàn bộ Netty trong thời gian dài nếu chưa ước lượng dung lượng, chi phí CPU và lượng dữ liệu có thể lộ ra.

| Mức | Nên dùng cho |
|---|---|
| ERROR | Lỗi làm hỏng thao tác hoặc khiến kết nối không thể tiếp tục |
| WARN | Bất thường có thể phục hồi, retry, timeout hoặc cấu hình đáng ngờ |
| INFO | Vòng đời dịch vụ, thay đổi cấu hình, sự kiện vận hành quan trọng |
| DEBUG | Chi tiết xử lý cần để điều tra một luồng hoặc một nhóm kết nối |
| TRACE | Dấu vết rất chi tiết, chỉ bật ngắn hạn và có phạm vi giới hạn |

### 2.2. Ghi log có ngữ cảnh

Một log hữu ích thường có thời điểm, mức độ, tên thành phần, tên sự kiện và một tập trường có ý nghĩa ổn định. Với Netty, các trường thường hữu ích gồm:

- **channelId**: định danh channel do Netty cấp, thuận tiện nối các sự kiện trong cùng vòng đời kết nối.
- **remoteAddress**: địa chỉ peer khi thực sự cần điều tra kết nối; cân nhắc che hoặc loại bỏ theo chính sách riêng tư.
- **transport**: giá trị giới hạn như tcp hoặc udp.
- **event** và **result**: tên sự kiện và kết quả như connected, closed, timeout, rejected.
- **protocol** và **handler**: giao thức hoặc giai đoạn pipeline liên quan.
- **traceId/requestId**: định danh yêu cầu nếu đã có cơ chế truyền context phù hợp.

Ví dụ log sự kiện đóng kết nối:

~~~java
private static final Logger log =
        LoggerFactory.getLogger(ConnectionLifecycleHandler.class);

@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    log.info("event=channel_closed channelId={} remoteAddress={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
    super.channelInactive(ctx);
}
~~~

Hãy ghi log tại một ranh giới chịu trách nhiệm xử lý lỗi. Nếu một exception đi qua nhiều handler, việc mỗi handler đều ghi stack trace sẽ tạo nhiều bản ghi cho cùng một lỗi. Handler trung gian có thể bổ sung ngữ cảnh hoặc chuyển tiếp exception; điểm cuối chịu trách nhiệm quyết định log, đóng channel hay trả lỗi cho phía gọi.

Không ghi payload tùy tiện. Dữ liệu mạng có thể chứa mật khẩu, token, cookie, dữ liệu cá nhân hoặc nội dung độc hại được thiết kế để làm hỏng log viewer. Nếu cần kiểm tra giao thức, chỉ ghi metadata, độ dài, loại frame và một đoạn dữ liệu đã được lọc trong môi trường kiểm soát. Không ghi khóa TLS, bí mật xác thực hoặc toàn bộ header nhạy cảm.

### 2.3. Cẩn thận với MDC trong xử lý bất đồng bộ

MDC của nhiều backend logging dựa trên ThreadLocal. Trong Netty, một yêu cầu có thể đi qua các thread khác nhau khi chuyển từ EventLoop sang worker pool rồi quay lại. Việc đặt MDC ở thread nhận yêu cầu không đảm bảo giá trị sẽ có mặt ở thread xử lý tiếp theo; một thread cũng có thể phục vụ nhiều channel theo thời gian.

Với thông tin gắn với kết nối, có thể lưu metadata có vòng đời rõ ràng trong Channel Attribute:

~~~java
static final AttributeKey<String> CONNECTION_ID =
        AttributeKey.valueOf("connectionId");

channel.attr(CONNECTION_ID).set(connectionId);
~~~

Với thông tin riêng của từng request, hãy truyền nó trong message/context hoặc dùng cơ chế context propagation của tracing framework. Nếu tự đặt MDC quanh một đoạn xử lý, luôn khôi phục hoặc xóa giá trị trong finally. Không dùng một request ID lưu ở cấp channel cho giao thức multiplex nhiều request đồng thời, vì các request có thể ghi đè context của nhau.

### 2.4. Dùng LoggingHandler đúng phạm vi

Netty cung cấp **LoggingHandler** để quan sát sự kiện channel và pipeline:

~~~java
pipeline.addLast("diagnosticLogger",
        new LoggingHandler(LogLevel.DEBUG));
~~~

Đây là công cụ hữu ích khi kiểm tra thứ tự handler, sự kiện active/inactive, read/write hoặc lỗi pipeline. Tuy nhiên, log ở mức chi tiết có thể hiển thị nội dung ByteBuf dưới dạng hex dump. Chỉ thêm handler này vào pipeline cần điều tra, trong môi trường phù hợp hoặc trong một khoảng thời gian ngắn. Xác nhận chính sách dữ liệu trước khi bật log nội dung.

Log sink cũng có thể gây nghẽn. Tránh thực hiện I/O đồng bộ, serialize đối tượng lớn hoặc dựng stack trace tốn kém trên EventLoop cho mỗi thông điệp. Nếu dùng async appender, đặt giới hạn hàng đợi, theo dõi số log bị loại bỏ và chọn hành vi khi hàng đợi đầy. Một appender bất đồng bộ với hàng đợi vô hạn chỉ chuyển vấn đề nghẽn sang nơi khác và có thể làm heap tăng liên tục.

## 3. Thiết kế metrics cho Netty

### 3.1. Chọn tín hiệu theo vòng đời và điểm nghẽn

Metrics nên bao phủ cả vòng đời kết nối lẫn đường đi của dữ liệu. Bảng sau là bộ khởi đầu; không nhất thiết phải thu mọi chỉ số ngay từ ngày đầu.

| Nhóm | Metrics gợi ý | Ý nghĩa |
|---|---|---|
| Kết nối | netty.channels.active, số kết nối mở/đóng, số handshake thành công/thất bại | Phát hiện connection leak, churn hoặc lỗi TLS |
| Lưu lượng | byte và message vào/ra, theo transport và loại message giới hạn | Đo throughput và thay đổi tải |
| Độ trễ | thời gian xử lý handler, thời gian request, thời gian TLS handshake | Tìm giai đoạn làm tăng latency |
| Lỗi | timeout, decode failure, write failure, connection reset | Phân biệt lỗi ứng dụng và lỗi kết nối |
| Backpressure | số channel không writable, thời gian ở trạng thái không writable, số message bị từ chối | Nhận biết outbound buffer hoặc producer bị nghẽn |
| EventLoop | pending task, độ trễ thực thi task, số channel phân bổ trên loop | Nhận biết loop quá tải hoặc có tác vụ chặn |
| Bộ nhớ | heap, direct memory, allocator usage, GC pause, allocation rate | Phân biệt heap pressure và direct-buffer pressure |

Đối với TCP, số channel đang hoạt động và thời gian kết nối có ý nghĩa lớn. Với UDP, không có vòng đời kết nối tương tự; nên tập trung vào datagram nhận/gửi, lỗi decode, packet bị loại và kích thước payload. Với TLS, theo dõi handshake latency, handshake failure và timeout để phân biệt vấn đề chứng chỉ, cấu hình và tải CPU.

### 3.2. Đăng ký metrics với Micrometer

Micrometer cung cấp facade để xuất metrics sang Prometheus hoặc backend khác. Ví dụ dưới đây đăng ký một gauge cho số channel hoạt động và counter cho byte vào/ra:

~~~java
public final class NettyMetrics {
    private final AtomicInteger activeChannels = new AtomicInteger();
    private final Counter inboundBytes;
    private final Counter outboundBytes;

    public NettyMetrics(MeterRegistry registry) {
        Gauge.builder("netty.channels.active",
                        activeChannels, AtomicInteger::get)
                .description("Number of active Netty channels")
                .register(registry);

        inboundBytes = Counter.builder("netty.bytes")
                .tag("direction", "in")
                .register(registry);
        outboundBytes = Counter.builder("netty.bytes")
                .tag("direction", "out")
                .register(registry);
    }

    public void channelOpened() {
        activeChannels.incrementAndGet();
    }

    public void channelClosed() {
        activeChannels.decrementAndGet();
    }

    public void recordInboundBytes(long count) {
        inboundBytes.increment(count);
    }

    public void recordOutboundBytes(long count) {
        outboundBytes.increment(count);
    }
}
~~~

Một handler có thể gọi bộ metrics dùng chung:

~~~java
public final class TrafficMetricsHandler extends ChannelDuplexHandler {
    private final NettyMetrics metrics;

    public TrafficMetricsHandler(NettyMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        metrics.channelOpened();
        super.channelActive(ctx);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        metrics.channelClosed();
        super.channelInactive(ctx);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        metrics.recordInboundBytes(readableBytes(msg));
        super.channelRead(ctx, msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        metrics.recordOutboundBytes(readableBytes(msg));
        super.write(ctx, msg, promise);
    }

    private static int readableBytes(Object msg) {
        if (msg instanceof ByteBuf) {
            return ((ByteBuf) msg).readableBytes();
        }
        if (msg instanceof ByteBufHolder) {
            return ((ByteBufHolder) msg).content().readableBytes();
        }
        return 0;
    }
}
~~~

Đặt handler ở vị trí phù hợp với câu hỏi cần đo. Nếu đặt trước decoder, số byte phản ánh dữ liệu thô nhận từ transport; nếu đặt sau decoder, handler có thể nhận object đã giải mã và không còn thấy ByteBuf. Tương tự, vị trí trước hoặc sau encoder sẽ làm thay đổi ý nghĩa số byte outbound. Không gọi retain/release trong handler đo lường; chỉ đọc readableBytes rồi chuyển tiếp message như bình thường.

Đây là ví dụ minh họa. Trong ứng dụng thật, bảo đảm mỗi channel chỉ tăng active một lần và giảm active một lần; kiểm thử cả đường đóng bình thường lẫn exception. Đăng ký gauge một lần khi khởi tạo bộ metrics, không tạo gauge mới cho mỗi channel.

### 3.3. Đo latency và lỗi

Dùng Timer để đo thời gian của một thao tác có ranh giới rõ ràng, chẳng hạn thời gian xử lý request hoặc thời gian chạy một handler. Với thao tác bất đồng bộ, bắt đầu đo khi nhận request và kết thúc khi promise/future hoàn tất; không kết thúc timer ngay sau khi gọi write nếu thao tác thực tế vẫn đang chờ I/O.

~~~java
Timer requestTimer = Timer.builder("netty.request.duration")
        .tag("protocol", "example")
        .register(registry);

Timer.Sample sample = Timer.start(registry);
// Khi kết quả xử lý request đã hoàn tất:
sample.stop(requestTimer);
~~~

Tạo counter riêng cho các loại kết quả có tập giá trị hữu hạn, ví dụ success, timeout, rejected và decode_error. Dùng histogram/percentile phù hợp để quan sát p50, p95 và p99; giá trị trung bình có thể che khuất một nhóm request rất chậm.

### 3.4. Đo backpressure và tải EventLoop

Netty dùng high/low write buffer watermarks để điều khiển trạng thái writable dựa trên lượng byte đang chờ ghi. Trong trường hợp mặc định, khi pending outbound bytes vượt high watermark, **channel.isWritable()** trả về false; khi lượng byte giảm xuống dưới low watermark, channel có thể trở lại writable. Ứng dụng cũng có thể thay đổi user-defined writability, vì vậy trạng thái false không phải lúc nào cũng chỉ do outbound buffer. Handler có thể quan sát chuyển trạng thái:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        // Tăng counter hoặc ghi nhận thời điểm bắt đầu bị backpressure.
        // Không log từng lần chuyển trạng thái ở mức INFO.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Khi channel không writable, producer nên giảm tốc, tạm dừng phát dữ liệu hoặc đưa công việc vào hàng đợi có giới hạn. Có thể dùng **bytesBeforeUnwritable()** và **bytesBeforeWritable()** để quan sát khoảng đệm còn lại. Không tiếp tục thêm message vào một hàng đợi vô hạn; việc đó làm tăng heap và khiến hệ thống sụp muộn hơn thay vì giải quyết nghẽn.

Với EventLoop, cần theo dõi số task đang chờ và độ trễ từ lúc task được lên lịch đến lúc bắt đầu chạy. Một số implementation Netty cung cấp **pendingTasks()** trên executor cụ thể; khả năng truy cập phụ thuộc loại executor và phiên bản. Nếu dùng chỉ số này, lấy mẫu định kỳ và xác nhận API của phiên bản Netty đang chạy. Đo thêm thời gian thực thi handler để phát hiện callback dài. Không chạy một phép đo nặng hoặc quét toàn bộ channel trên EventLoop.

### 3.5. Giữ cardinality có giới hạn

Label của metrics phải có số giá trị hữu hạn. Những label như **channelId**, **requestId**, **userId**, IP peer, URL đầy đủ hoặc exception message có thể tạo ra hàng triệu time series và làm backend metrics quá tải. Đưa định danh chi tiết vào log hoặc trace; trong metrics chỉ dùng nhóm ổn định như transport, protocol, handler, result và instance.

Tránh tạo meter động theo từng channel. Nếu cần quan sát channel cụ thể, dùng log có channelId hoặc một công cụ tracing có sampling. Khi thêm metric mới, hãy xác định câu hỏi vận hành mà nó trả lời, cách tính, đơn vị, nhãn và ngưỡng cảnh báo trước khi triển khai.

## 4. Chẩn đoán JVM và Netty

### 4.1. Bật tín hiệu nền ngay từ lúc khởi động

Với JDK 9 trở lên, có thể bật unified GC logging:

~~~text
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Tạo thư mục log trước khi khởi động và bảo đảm tiến trình có quyền ghi. Chính sách rotation phải phù hợp dung lượng đĩa và thời gian cần lưu dữ liệu. GC log cho biết thời gian và loại GC, thời gian dừng safepoint, kích thước heap trước/sau và các dấu hiệu allocation pressure.

Có thể thêm:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=logs/
~~~

Heap dump hỗ trợ điều tra OutOfMemoryError trên heap nhưng có thể rất lớn và chứa dữ liệu nhạy cảm trong bộ nhớ. Bảo vệ quyền truy cập, dung lượng đĩa và thời gian lưu. Heap dump cũng không tự giải thích đầy đủ direct-memory exhaustion.

Nếu cần theo dõi native memory bằng Native Memory Tracking (NMT), phải bật từ lúc JVM khởi động, ví dụ:

~~~text
-XX:NativeMemoryTracking=summary
~~~

NMT có chi phí tài nguyên và không thay thế metrics của Netty allocator. Chỉ bật khi cần và đánh giá overhead trên workload thực tế.

### 4.2. Các công cụ dòng lệnh thường dùng

| Công cụ | Lệnh hoặc thao tác | Dùng để |
|---|---|---|
| jcmd | jcmd -l | Liệt kê JVM đang chạy và PID |
| jcmd | jcmd <pid> VM.version và VM.flags | Xem phiên bản JVM, cờ khởi động |
| jcmd | jcmd <pid> Thread.print -l | Lấy thread dump kèm thông tin khóa |
| jcmd | jcmd <pid> GC.heap_info | Xem thông tin heap |
| jcmd | jcmd <pid> GC.class_histogram | Xem số lượng/kích thước instance theo lớp |
| jstat | jstat -gcutil <pid> 1000 10 | Lấy mẫu trạng thái GC mỗi giây, 10 lần |
| jstack | jstack -l <pid> | Lấy thread dump khi jcmd không thuận tiện |
| JFR | jcmd <pid> JFR.start ... | Ghi lại sự kiện JVM để phân tích |
| JMC | Mở file .jfr | Phân tích CPU, allocation, GC, lock và I/O |

Thay **<pid>** bằng PID thực tế. Ví dụ lấy ba thread dump cách nhau vài giây:

~~~text
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
jcmd <pid> Thread.print -l > thread-3.txt
~~~

Một snapshot đơn lẻ có thể bắt gặp chờ đợi tạm thời. So sánh nhiều snapshot giúp nhận ra thread bị kẹt lâu, lặp lại cùng stack hoặc tranh chấp lock. Khi đọc dump, tìm các thread có tên dạng **nioEventLoopGroup-...** hoặc tên EventLoop do ứng dụng đặt. Nếu stack của EventLoop thường xuyên nằm trong JDBC, HTTP client đồng bộ, file I/O, sleep hoặc chờ lock, có khả năng một handler đang chặn loop.

**GC.class_histogram** có thể tạo safepoint và gây tác động đáng kể trên heap lớn. Chỉ chạy khi cần, ưu tiên thời điểm đã đánh giá ảnh hưởng. Không dùng lệnh chẩn đoán nặng liên tục trong lúc hệ thống đang quá tải.

### 4.3. Ghi Java Flight Recorder

JFR thu thập sự kiện JVM với overhead thường phù hợp cho điều tra ngắn hạn và một số cấu hình chạy dài hạn. Ví dụ ghi profile trong 60 giây:

~~~text
jcmd <pid> JFR.start name=NettyProfile settings=profile duration=60s filename=netty-profile.jfr
~~~

Mở file bằng Java Mission Control (JMC) và kiểm tra:

- CPU usage và execution samples để tìm phương thức chiếm CPU.
- Allocation và object statistics để tìm nơi tạo nhiều object.
- Garbage collection và heap summary để hiểu áp lực bộ nhớ.
- Java monitor enter, thread park và lock contention để phát hiện tranh chấp hoặc chờ đợi.
- Socket read/write và các sự kiện I/O nếu cấu hình JFR/runtime ghi nhận chúng.

JFR giúp xác định vùng cần đọc code sâu hơn; nó không thay thế log nghiệp vụ hoặc metrics về trạng thái channel. Khi ghi profile trên production, giới hạn thời lượng, đặt nơi lưu file an toàn và theo dõi ảnh hưởng tài nguyên.

### 4.4. Phân biệt heap, direct memory và ByteBuf

Netty thường dùng pooled allocator và có thể cấp phát ByteBuf trên direct memory. Vì vậy heap có thể còn dung lượng trong khi tiến trình vẫn gặp lỗi cấp phát direct buffer. Theo dõi riêng:

- Heap usage, allocation rate và GC pause từ JVM.
- Direct memory usage và giới hạn direct memory của JVM.
- Metrics của allocator Netty nếu ứng dụng dùng PooledByteBufAllocator.
- Số channel, lưu lượng và thời gian giữ buffer ở các tầng xử lý.

Ví dụ đọc số liệu allocator mặc định khi ứng dụng thực sự dùng allocator này:

~~~java
PooledByteBufAllocatorMetric allocatorMetric =
        PooledByteBufAllocator.DEFAULT.metric();

long usedDirectMemory = allocatorMetric.usedDirectMemory();
long usedHeapMemory = allocatorMetric.usedHeapMemory();
~~~

Nếu channel được cấu hình allocator riêng, hãy đo allocator đang được dùng thay vì giả định luôn là DEFAULT. Một số giá trị có thể chưa khả dụng hoặc thay đổi theo phiên bản Netty và loại allocator.

Khi nghi ngờ rò rỉ ByteBuf, bật leak detector ở mức phù hợp trong môi trường kiểm thử:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Mức **paranoid** kiểm tra thường xuyên hơn và có overhead cao; chỉ dùng trong kiểm thử có kiểm soát. Leak detector là công cụ phát hiện hỗ trợ, không thay thế việc tuân thủ ownership và reference counting. Kiểm tra mọi đường đi của buffer: ai cấp phát, ai chuyển quyền sở hữu, ai retain và ai release khi thành công, exception, timeout hoặc hủy request.

Lệnh **jcmd <pid> VM.native_memory summary** chỉ hữu ích khi NMT đã được bật từ lúc khởi động. Kết quả NMT giúp xem các nhóm native memory của JVM; để hiểu riêng Netty direct buffer, hãy kết hợp với allocator metrics và giới hạn direct memory như **-XX:MaxDirectMemorySize** nếu ứng dụng có cấu hình giới hạn đó. Đừng tăng giới hạn bộ nhớ trước khi xác định buffer có được giải phóng đúng và có hàng đợi nào tăng không giới hạn.

## 5. Đọc tín hiệu theo triệu chứng

| Triệu chứng | Tín hiệu cần đối chiếu | Hướng điều tra đầu tiên |
|---|---|---|
| Latency tăng, CPU không cao | p95/p99 request, thread dump, EventLoop pending task, JFR thread park/lock | Tìm I/O đồng bộ, lock hoặc callback dài trên EventLoop |
| CPU tăng cao | CPU profile/JFR execution samples, allocation rate, throughput | Tìm vòng lặp tốn CPU, encode/decode, copy buffer hoặc log quá nhiều |
| GC pause tăng | GC log, allocation rate, heap occupancy, JFR allocation | Tìm object ngắn hạn tạo nhiều, cache tăng hoặc queue phình |
| Direct memory tăng hoặc cấp phát thất bại | allocator direct usage, channel count, leak detector, NMT | Rà soát ownership ByteBuf, buffer giữ quá lâu và hàng đợi outbound |
| Throughput giảm, write chậm | channel không writable, bytesBeforeWritable, write failure, queue depth | Kiểm tra peer chậm, watermark và cơ chế backpressure |
| Kết nối/TLS thất bại tăng | connect error, handshake duration/failure, timeout, exception đã phân loại | Kiểm tra mạng, chứng chỉ, cấu hình TLS và tải CPU |

Đừng kết luận từ một chỉ số đơn lẻ. Ví dụ, heap thấp không chứng minh bộ nhớ đang an toàn nếu direct memory tăng; CPU thấp không chứng minh EventLoop khỏe nếu các loop đang chờ một lời gọi đồng bộ; số channel active cao có thể là tải hợp lệ hoặc là kết nối không được đóng đúng.

## 6. Quy trình điều tra sự cố

1. **Xác định phạm vi và mốc thời gian.** Ghi nhận thời điểm bắt đầu, phiên bản triển khai, transport bị ảnh hưởng, tỷ lệ lỗi và nhóm khách hàng bị ảnh hưởng. Dùng log và dashboard để xác định sự kiện đầu tiên.
2. **Đối chiếu metrics.** So sánh lưu lượng, active channel, latency p95/p99, error rate, backpressure, EventLoop và bộ nhớ với baseline bình thường.
3. **Thu thập bằng chứng JVM.** Khi nghi ngờ thread bị chặn, lấy nhiều thread dump. Khi nghi ngờ CPU, allocation, GC hoặc lock, ghi JFR trong khoảng thời gian ngắn. Giữ lại GC log cùng mốc thời gian.
4. **Khoanh vùng pipeline.** Xác định handler/decoder/encoder liên quan, vị trí đo byte, thời gian xử lý và exception. Kiểm tra xem tác vụ blocking có chạy trên EventLoop hay không.
5. **Kiểm tra quyền sở hữu buffer và backpressure.** Theo dõi channel writability, queue có giới hạn hay không và mọi đường release ByteBuf, kể cả đường lỗi/hủy.
6. **Thay đổi một yếu tố và đo lại.** Dùng cùng workload hoặc cùng cửa sổ tải để so sánh latency, throughput, lỗi, GC và direct memory. Lưu lại lệnh, thời điểm và kết quả để người khác có thể lặp lại.

Không bật tất cả log TRACE, leak detector paranoid, heap histogram và profiling nặng cùng lúc trên production. Chọn công cụ theo giả thuyết cần kiểm chứng, giới hạn thời gian thu thập và đánh giá overhead.

## 7. Những lỗi quan sát thường gặp

- **Log mọi message hoặc payload:** làm tăng CPU, I/O và dung lượng lưu trữ; có thể làm lộ dữ liệu. Hãy ghi sự kiện và metadata có chọn lọc.
- **Đưa ID duy nhất vào label metrics:** gây cardinality cao. Đưa định danh vào log/trace và giữ label ở tập hữu hạn.
- **Đo thời gian đến lúc gọi write thay vì lúc hoàn tất:** báo latency thấp giả tạo. Với API bất đồng bộ, kết thúc phép đo khi future/promise hoàn tất.
- **Đo buffer sau khi decoder đã tiêu thụ:** có thể thu được số byte khác với dữ liệu transport. Đặt handler theo đúng lớp dữ liệu muốn đo.
- **Chạy chẩn đoán nặng trên EventLoop:** làm chính sự cố nặng hơn. Thu thập từ thread quản trị hoặc công cụ ngoài tiến trình.
- **Coi heap là toàn bộ bộ nhớ:** bỏ sót direct memory và native memory. Theo dõi từng vùng bằng công cụ tương ứng.
- **Tăng watermark hoặc giới hạn memory để che nghẽn:** có thể chỉ trì hoãn lỗi. Trước hết tìm producer nhanh hơn consumer, peer chậm hoặc queue không giới hạn.
- **Dựa hoàn toàn vào MDC:** context có thể mất khi chuyển thread. Truyền context tường minh qua ranh giới bất đồng bộ.

## 8. Bài thực hành

Giả sử một server TCP Netty nhận request, giải mã frame, xử lý nghiệp vụ rồi ghi response. Khi tải tăng, p99 latency tăng và direct memory cũng tăng.

**Nhiệm vụ A — Tạo tín hiệu nền**

1. Cấu hình backend logging với INFO mặc định và DEBUG cho package ứng dụng trong môi trường phát triển.
2. Ghi log có channelId cho connect, close, timeout và lỗi pipeline. Không ghi payload hoặc thông tin xác thực.
3. Đăng ký gauge active channel, counter byte vào/ra và timer xử lý request.
4. Thêm số channel không writable và một chỉ số queue depth có giới hạn.

**Nhiệm vụ B — Thu thập bằng chứng**

1. Chạy tải ổn định để ghi baseline throughput, p99, active channel, direct memory và GC pause.
2. Tạo một tình huống consumer xử lý chậm để quan sát channel chuyển sang non-writable. Xác nhận producer giảm tốc hoặc từ chối công việc khi queue đạt giới hạn.
3. Lấy ba thread dump trong lúc latency tăng. Kiểm tra EventLoop có nằm trong I/O đồng bộ, chờ lock hoặc xử lý handler quá lâu hay không.
4. Ghi JFR ngắn và xem CPU, allocation, thread park, lock contention cùng GC.
5. Bật leak detector advanced trong môi trường kiểm thử và kiểm tra các đường giải phóng ByteBuf khi decode lỗi hoặc request bị hủy.

**Nhiệm vụ C — Viết kết luận có bằng chứng**

Ghi lại triệu chứng, thời điểm, metrics trước/sau, stack hoặc sự kiện JFR liên quan, giả thuyết nguyên nhân và phép đo xác nhận. Đề xuất thay đổi cụ thể như chuyển blocking I/O sang bounded worker pool, giới hạn queue, sửa ownership ByteBuf hoặc giảm allocation. Chạy lại cùng workload và so sánh p99, throughput, error rate, GC và direct memory để xác nhận kết quả.

## 9. Tiêu chí hoàn thành

- Log có cấu trúc và đủ ngữ cảnh để nối các sự kiện trong vòng đời channel; không làm lộ payload nhạy cảm.
- Metrics bao phủ kết nối, lưu lượng, latency, lỗi, backpressure và bộ nhớ; label có cardinality hữu hạn.
- Việc đo lường không chặn EventLoop, không thay đổi ownership ByteBuf và không tạo hàng đợi không giới hạn.
- Có thể lấy thread dump, GC log và JFR để điều tra một sự cố JVM thực tế.
- Phân biệt được heap, direct memory và native memory; biết khi nào dùng leak detector và allocator metrics.
- Báo cáo sự cố nêu rõ bằng chứng, giả thuyết, thay đổi đã thử và số liệu xác nhận.

Khi hoàn thành các bước này, nhóm vận hành có thể nối sự kiện ở tầng ứng dụng với tình trạng channel, EventLoop và JVM. Điều đó giúp khoanh vùng sự cố Netty bằng dữ kiện có thể kiểm tra và so sánh qua các lần triển khai.
