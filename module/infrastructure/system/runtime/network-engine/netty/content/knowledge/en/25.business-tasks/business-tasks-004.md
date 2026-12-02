# Executor của ứng dụng và trách nhiệm giới hạn hàng đợi trong Netty

> **Chương:** Tác vụ nghiệp vụ  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Xây dựng client/server mạng bất đồng bộ bằng Netty; phân biệt công việc I/O của `EventLoop` với tác vụ nghiệp vụ, bảo vệ `Channel`, pipeline, `ByteBuf`, bộ nhớ và độ trễ khi tải tăng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **không nên chạy tác vụ nghiệp vụ blocking hoặc CPU nặng trên EventLoop** của Netty.
2. Phân biệt `EventLoopGroup`, `EventExecutorGroup`, `ThreadPoolExecutor` và dịch vụ bên ngoài như database/broker.
3. Xác định các nơi công việc có thể tích tụ: pending inbound, task queue của EventLoop, queue của executor, số tác vụ đang chạy, outbound buffer và các yêu cầu đang chờ kết quả.
4. Thiết kế executor với **số worker, queue và số công việc in-flight hữu hạn**, cùng chính sách khi quá tải.
5. Dùng `RejectedExecutionException`, `AUTO_READ`, `Channel.isWritable()` và quota theo Channel đúng mục đích.
6. Bàn giao dữ liệu từ handler Netty sang worker an toàn với `ByteBuf`, không chặn EventLoop và trả kết quả về đúng ngữ cảnh.
7. Kiểm thử sự bão hòa, phục hồi, thứ tự phản hồi, hủy tác vụ, đóng kết nối và tài nguyên khi nhiều client cùng gửi dữ liệu.

## 2. Vấn đề: Netty bất đồng bộ nhưng nghiệp vụ có thể chậm

`EventLoop` là thành phần cốt lõi giúp Netty xử lý nhiều kết nối với số lượng thread hữu hạn. Các callback như `channelRead()`, `channelRead0()` hoặc `channelWritabilityChanged()` thường chạy trên EventLoop gắn với Channel, trừ khi handler được chỉ định executor khác.

Giả sử một TCP server xử lý lệnh:

1. Client gửi yêu cầu.
2. Decoder tạo message.
3. Handler truy vấn database đồng bộ trong 200 ms.
4. Handler trả kết quả.

Nếu bước 3 chạy ngay trên EventLoop, những Channel cùng sử dụng EventLoop đó có thể phải chờ, dù chúng không liên quan đến lệnh đang xử lý.

```mermaid
flowchart LR
    A[Channel A] --> E[EventLoop chung]
    B[Channel B] --> E
    C[Channel C] --> E
    E --> H[Handler gọi nghiệp vụ blocking]
    H --> W[Chờ DB 200 ms]
    W --> R[Callback của các Channel khác mới được chạy]
```

Chuyển phần nghiệp vụ sang executor riêng giúp EventLoop tiếp tục xử lý I/O. Tuy nhiên, điều này tạo một câu hỏi mới:

> Khi client gửi 10.000 yêu cầu mỗi giây, nhưng executor chỉ hoàn thành 2.000 yêu cầu mỗi giây, **8.000 yêu cầu còn lại đi đâu?**

Nếu câu trả lời là “được giữ trong hàng đợi vô hạn”, hệ thống vẫn có thể hết bộ nhớ và tăng độ trễ cho dù EventLoop không còn bị chặn.

## 3. Phân biệt các nhóm thực thi trong Netty

| Thành phần | Vai trò chính | Điều cần chú ý |
| --- | --- | --- |
| `EventLoopGroup` | Quản lý các EventLoop xử lý I/O cho Channel | Không chạy tác vụ blocking lâu trên I/O thread |
| `EventLoop` của Channel | Thực thi callback I/O và task được schedule theo Channel | Một EventLoop có thể phục vụ nhiều Channel |
| `EventExecutorGroup` | Cho phép handler trong pipeline chạy trên executor khác với I/O EventLoop | Phải giới hạn pending tasks và hiểu thứ tự callback |
| `ThreadPoolExecutor` ứng dụng | Chạy tác vụ nghiệp vụ CPU hoặc blocking theo chính sách riêng | Cần workers, bounded queue, rejection và lifecycle |
| Executor async của thư viện ngoài | Thực hiện HTTP/DB/broker hoặc callback | Dù không blocking vẫn phải giới hạn in-flight |
| `ChannelOutboundBuffer` | Giữ dữ liệu đã được write nhưng chưa gửi xong | Điều tiết bằng writability/watermark và quota upstream |

Một cách tách tầng phổ biến:

```mermaid
flowchart TD
    I[TCP bytes] --> C[Netty decoder trên EventLoop]
    C --> A[Admission: quota per-channel và toàn service]
    A -->|Được nhận| P[Business executor bounded]
    A -->|Quá tải| X[Từ chối hoặc giảm đọc theo protocol]
    P --> D[Business service, DB, CPU]
    D --> O[Đưa kết quả về EventLoop của Channel]
    O --> W[write/flush async]
    W --> N[Network]
```

**Ranh giới quan trọng:** tách công việc khỏi EventLoop không tự động tạo backpressure. Người thiết kế ứng dụng phải quyết định **bao nhiêu công việc được chấp nhận** và **điều gì xảy ra khi hết chỗ**.

## 4. Nơi công việc và dữ liệu tích tụ

Giữa lúc nhận yêu cầu và gửi phản hồi, có thể tồn tại các nhóm backlog khác nhau:

| Nơi tích tụ | Ví dụ | Cơ chế bảo vệ |
| --- | --- | --- |
| TCP receive buffer | Client gửi nhanh hơn server đọc | TCP flow control và chính sách đọc |
| Decoder/cumulation | Đang chờ đủ byte để tạo frame | Giới hạn frame length, timeout |
| EventLoop task queue | Handler hoặc producer đặt quá nhiều `execute()` | Admission trước khi schedule, tránh blocking |
| Executor work queue | Công việc đã submit nhưng chưa có worker rảnh | `ArrayBlockingQueue` hữu hạn, rejection |
| Worker đang chạy | Tác vụ chờ DB/file/CPU | Giới hạn concurrency, deadline, circuit breaker |
| Async request in-flight | Hàng nghìn HTTP/DB futures chưa hoàn tất | Semaphore/credit/quota, cancellation |
| Queue phản hồi/callback | Kết quả đã xử lý nhưng EventLoop chưa chạy callback | Tính vào budget in-flight cho tới lúc callback hoàn tất |
| Channel outbound | Write nhanh hơn client đọc | `WriteBufferWaterMark`, `isWritable()` |
| Các nguồn tài nguyên khác | Direct `ByteBuf`, TLS buffer, kết nối DB | Thống kê bộ nhớ, lifecycle và quota riêng |

Một giới hạn `queueCapacity=1000` **chưa đủ** nếu hệ thống còn có 10.000 callback hoặc 10.000 yêu cầu HTTP đang bay ngoài executor đó.

### 4.1. Công thức tăng backlog

Giả sử executor nhận `λ=2.500` yêu cầu/giây và xử lý `μ=1.600` yêu cầu/giây.

```text
Backlog tăng xấp xỉ = λ - μ
                    = 900 yêu cầu/giây

Queue có thể chứa 1.800 yêu cầu:
Thời gian gần đúng để đầy từ trạng thái rỗng
= 1.800 / 900 = 2 giây
```

Đây là xấp xỉ khi tốc độ ổn định. Trong thực tế, burst, thời gian xử lý thay đổi, retry, GC và độ trễ phụ thuộc làm tải dao động.

Theo Little's Law trong trạng thái ổn định:

\[
L = \lambda W
\]

Với `L` là số công việc trung bình trong hệ thống, `λ` là throughput trung bình và `W` là thời gian trung bình mỗi công việc tồn tại trong hệ thống. Nếu throughput là 500 yêu cầu/giây và thời gian toàn hệ thống trung bình 2 giây, số yêu cầu đang hiện diện trung bình khoảng 1.000. Không dùng công thức này để hợp thức hóa queue vô hạn: độ trễ queue kéo dài sẽ làm tình hình xấu đi.

## 5. Vì sao ThreadPoolExecutor mặc định có thể gây bất ngờ?

Trong Java, `ThreadPoolExecutor` điều phối tác vụ theo `corePoolSize`, `maximumPoolSize`, `workQueue` và `RejectedExecutionHandler`.

Một số bẫy thường gặp:

- `Executors.newFixedThreadPool(n)` dùng queue mặc định không giới hạn dung lượng ở cấp ứng dụng (`LinkedBlockingQueue` không truyền capacity), nên có thể tích tụ lượng công việc lớn.
- `Executors.newCachedThreadPool()` có thể tạo rất nhiều worker khi tải tăng, khiến số thread và bộ nhớ tăng khó dự đoán.
- `ThreadPoolExecutor` với `LinkedBlockingQueue` không giới hạn thường ưu tiên xếp queue sau khi đủ core threads; `maximumPoolSize` có thể ít tác dụng hơn kỳ vọng.
- `ThreadPoolExecutor.CallerRunsPolicy` có thể chạy nghiệp vụ ngay trên **EventLoop đang submit** khi queue đầy, vô tình gây blocking/giật latency cho toàn bộ nhóm Channel.
- `DiscardPolicy` và `DiscardOldestPolicy` có thể đánh mất tác vụ mà không phù hợp yêu cầu tính đúng đắn nghiệp vụ.

Với Netty, một lựa chọn dễ kiểm soát là **bounded queue + AbortPolicy + xử lý từ chối rõ ràng ở handler**. Chính sách từ chối có thể phản hồi “busy”, tạm dừng nhận, giảm tải hoặc đóng kết nối; chọn dựa trên protocol.

## 6. Tạo executor có giới hạn rõ ràng

Ví dụ Java 8+/Netty 4.1:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessExecutionGate implements AutoCloseable {
    private static final int WORKERS = 8;
    private static final int WAITING_CAPACITY = 120;

    // Tổng đang chạy + đang chờ executor + completion callback
    // chưa được xử lý trên EventLoop, trên toàn server.
    private static final int GLOBAL_IN_FLIGHT_CAPACITY = 128;

    private final Semaphore globalSlots =
        new Semaphore(GLOBAL_IN_FLIGHT_CAPACITY);

    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(
        WORKERS,
        WORKERS,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(WAITING_CAPACITY),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
    );

    boolean tryReserve() {
        // Không gọi acquire() blocking trong EventLoop.
        return globalSlots.tryAcquire();
    }

    void submit(Runnable task) {
        // Có thể ném RejectedExecutionException.
        pool.execute(task);
    }

    void release() {
        globalSlots.release();
    }

    int activeWorkers() {
        return pool.getActiveCount();
    }

    int queuedTasks() {
        return pool.getQueue().size();
    }

    @Override
    public void close() {
        pool.shutdown();
        // Thực hiện shutdown có deadline ở tầng lifecycle,
        // không awaitTermination() trong EventLoop.
    }
}
```

Giải thích:

- Có **8 worker**, tối đa **120 task đợi** trong queue và **128 suất in-flight** cho cả tác vụ chưa hoàn tất callback. Đây là thông số minh họa, không phải cấu hình tối ưu cho mọi server.
- `tryReserve()` diễn ra **trước** khi submit: điều này giới hạn các tác vụ đã được chấp nhận, ngay cả khi phần hoàn tất đang chờ EventLoop xử lý.
- `AbortPolicy` biến bão hòa thành `RejectedExecutionException`. Caller phải trả quota và xử lý overload; không bỏ qua exception.
- `pool.getQueue().size()` phục vụ quan sát và có thể thay đổi giữa lúc đọc; **không** dùng `size()` rồi `offer()` tách biệt làm cơ chế quota cạnh tranh.
- Khi ngừng server, không shutdown executor cho từng client. Pool thường là tài nguyên cấp server và được đóng khi toàn server ngừng nhận việc và hoàn tất chính sách shutdown.

**Giới hạn theo byte vẫn cần thiết:** `GLOBAL_IN_FLIGHT_CAPACITY` giới hạn số item, chưa phải tổng byte. Nếu mỗi task giữ tối đa 4 KiB request thì 128 task giữ tối đa khoảng 512 KiB payload request, nhưng object, kết quả và các buffer khác tiêu thụ thêm. Với dữ liệu kích thước biến thiên lớn, dùng quota byte riêng hoặc đếm theo kích thước payload khi admission.

## 7. Ví dụ server TCP: đưa tác vụ nghiệp vụ sang worker an toàn

Ta xây dựng một giao thức TCP minh họa: mỗi request là **một dòng UTF-8**, tối đa 4 KiB trước khi decoder hoàn tất; mỗi dòng có dạng:

```text
requestId|command\n
```

Business service tạo một dòng phản hồi `requestId|result\n`. Client cần dùng `requestId` để ghép phản hồi với request, vì nhiều task có thể hoàn tất **khác thứ tự nhận**.

Pipeline gồm:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class BusinessInitializer extends ChannelInitializer<SocketChannel> {
    private final BusinessExecutionGate gate;
    private final BusinessService service;

    BusinessInitializer(BusinessExecutionGate gate,
                        BusinessService service) {
        this.gate = gate;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast(new LineBasedFrameDecoder(4096));
        p.addLast(new StringDecoder(StandardCharsets.UTF_8));
        p.addLast(new StringEncoder(StandardCharsets.UTF_8));

        // Handler này chạy trên EventLoop của Channel.
        p.addLast(new BoundedBusinessHandler(gate, service));
    }
}
```

`LineBasedFrameDecoder` quyết định ranh giới message, tránh nhầm TCP packet với request nghiệp vụ. Ở môi trường production, cần quy định rõ encoding, format, kích thước, timeout và cách báo lỗi khi frame vượt ngưỡng.

Dịch vụ xử lý nghiệp vụ được mô tả bằng interface:

```java
interface BusinessService {
    // Chạy trên business worker, không chạy trên EventLoop.
    // Đầu vào và đầu ra là một message nghiệp vụ hoàn chỉnh.
    String process(String request) throws Exception;
}
```

### 7.1. Handler có quota per-channel và toàn server

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;

final class BoundedBusinessHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int PER_CHANNEL_MAX_IN_FLIGHT = 4;

    private final BusinessExecutionGate gate;
    private final BusinessService business;

    // Chỉ truy cập các field này trên EventLoop của Channel.
    private int channelInFlight;
    private boolean closing;

    BoundedBusinessHandler(BusinessExecutionGate gate,
                           BusinessService business) {
        this.gate = gate;
        this.business = business;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        if (closing || !ctx.channel().isActive()) {
            return;
        }

        // AUTO_READ=false không thu hồi message decoder đã phát
        // trong cùng một đợt đọc; giữ hard cap ở admission.
        if (channelInFlight >= PER_CHANNEL_MAX_IN_FLIGHT) {
            rejectAndClose(ctx);
            return;
        }

        if (!gate.tryReserve()) {
            rejectAndClose(ctx);
            return;
        }

        channelInFlight++;
        if (channelInFlight >= PER_CHANNEL_MAX_IN_FLIGHT) {
            ctx.channel().config().setAutoRead(false);
        }

        try {
            gate.submit(() -> runBusinessAndReport(ctx, command));
        } catch (RejectedExecutionException rejected) {
            // Pool đã bão hòa hoặc đang shutdown.
            channelInFlight--;
            gate.release();
            rejectAndClose(ctx);
        }
    }

    private void runBusinessAndReport(
            ChannelHandlerContext ctx, String command) {
        boolean completionScheduled = false;
        try {
            String reply;
            try {
                reply = business.process(command);
            } catch (Exception businessError) {
                // Ghi metric/log có kiểm soát ở hệ thống thật.
                reply = "ERR|PROCESSING";
            }

            // Kiểm soát kích thước và định dạng reply trong ứng dụng thật:
            // không cho business chèn dòng ngoài giao thức.
            final String completedReply = reply;

            ctx.executor().execute(() -> {
                try {
                    channelInFlight--;

                    if (!closing && ctx.channel().isActive()) {
                        ctx.writeAndFlush(completedReply + "\n")
                           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

                        if (channelInFlight < PER_CHANNEL_MAX_IN_FLIGHT) {
                            ctx.channel().config().setAutoRead(true);
                        }
                    }
                } finally {
                    // Chỉ trả suất sau khi callback đã được xử lý.
                    gate.release();
                }
            });
            completionScheduled = true;
        } finally {
            if (!completionScheduled) {
                // EventLoop không nhận callback hoặc worker lỗi nặng:
                // không giữ quota; đóng Channel để tránh kẹt state local.
                gate.release();
                ctx.close();
            }
        }
    }

    private void rejectAndClose(ChannelHandlerContext ctx) {
        if (closing) return;
        closing = true;
        ctx.channel().config().setAutoRead(false);

        // Giao thức ví dụ thông báo quá tải rồi ngắt kết nối.
        ctx.writeAndFlush("ERR|BUSY\n")
           .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        closing = true;
        // Task đã được nhận có thể vẫn chạy; khi hoàn tất,
        // callback sẽ không ghi phản hồi vào Channel đã đóng
        // và vẫn trả global quota.
        ctx.fireChannelInactive();
    }
}
```

**Điều gì được bảo đảm bởi ví dụ?**

- `channelRead0()` chỉ làm validation tối thiểu, quota và submit; nghiệp vụ chạy trong worker pool.
- Có **4 request tối đa đang chấp nhận trên mỗi Channel**. Khi đạt ngưỡng, tắt auto-read để giảm lượng inbound mới.
- Quota **128 in-flight toàn server** bao gồm task đang chờ worker, đang chạy, và callback kết quả chưa được xử lý trên EventLoop.
- Khi business hoàn thành, callback về `ctx.executor()` để cập nhật `channelInFlight` và quyết định mở lại `AUTO_READ` trên đúng EventLoop.
- Nếu pool từ chối `submit()`, quota đã giữ được trả ngay. Nếu Channel ngắt kết nối sau khi task được nhận, worker vẫn có thể hoàn tất và release quota mà không ghi vào Channel đã đóng.
- Nếu kết quả business hoàn thành **khác thứ tự**, phản hồi có thể khác thứ tự request; giao thức phải có `requestId`, hoặc thay kiến trúc thành xử lý tuần tự/reorder buffer có giới hạn.

**Những gì ví dụ chưa triển khai:** parser/validation cho `requestId`, giới hạn byte thực tế của response, cancel business khi client đóng, timeout truy vấn DB, logging có kiểm soát và graceful shutdown. Đây là một skeleton để học cơ chế admission/queue; khi sản xuất phải bổ sung những điểm đó.

### 7.2. Vì sao phải trả quota ở callback EventLoop?

Giả sử worker xử lý 100 request rất nhanh, nhưng EventLoop đang bị chậm vì một handler khác. Nếu worker trả quota ngay khi tính xong, producer có thể tiếp tục nhận thêm vô hạn những kết quả **đang chờ callback ghi response**.

Giữ quota tới lúc callback xử lý xong giúp tính cả backlog ở đường hoàn tất. Tuy nhiên, quota này vẫn chưa bao phủ toàn bộ Netty outbound buffer và TCP send buffer; phần đó cần `isWritable()`/watermarks và ngân sách outbound độc lập.

### 7.3. Trường hợp decoder phát nhiều message cùng một lần đọc

`setAutoRead(false)` có thể ngăn các **read mới**, nhưng nhiều dòng đã có trong cumulation buffer có thể được decoder đẩy xuống cùng một read loop. Nếu đạt quota, handler ví dụ chọn **từ chối và đóng** kết nối thay vì giữ request vượt hạn.

Với giao thức cho phép client gửi nhiều lệnh liên tục (pipelining), giải pháp khác là có **queue per-channel hữu hạn** với parser rõ ràng; tạm dừng đọc ở ngưỡng cao, chỉ nhận đến hard cap và áp dụng chính sách lỗi nếu vượt. Không giả định “tắt auto-read ⇒ chắc chắn không còn callback channelRead nào nữa”.

## 8. Không dùng CallerRunsPolicy với EventLoop

Xét cấu hình:

```java
new ThreadPoolExecutor(
    8, 8, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(120),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Khi pool có 8 worker bận và queue đầy, `CallerRunsPolicy` chạy task ngay trên thread đã gọi `execute()`. Trong ví dụ của chúng ta, thread đó là **Netty EventLoop**.

Nếu business task đang chờ database 2 giây, EventLoop bị kẹt 2 giây. Các client khác chung EventLoop bị tăng độ trễ, heartbeat/timeout xử lý chậm và outbound có thể backlog.

Các policy thường gặp:

| Policy | Hành vi khi đầy | Đánh giá với Netty |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Dễ chủ động báo overload hoặc pause/close; thường phù hợp |
| `CallerRunsPolicy` | Caller thực hiện task | Dễ vô tình block EventLoop; tránh khi task có thể chậm |
| `DiscardPolicy` | Bỏ task mà không báo lỗi rõ | Nguy hiểm với request cần phản hồi/nhất quán |
| `DiscardOldestPolicy` | Bỏ task chờ cũ nhất rồi thử lại | Có thể phá thứ tự/ngữ nghĩa nghiệp vụ |
| Rejection handler tự viết | Chính sách riêng | Phải non-blocking, không giữ thêm queue vô hạn |

Có thể xây dựng rejection handler báo metric, nhưng không nên thao tác Channel tùy tiện từ thread khác; trả phản hồi về EventLoop hoặc dùng API Channel thread-safe đúng cách.

## 9. Điều tiết inbound trước khi gửi việc sang executor

Có ba tầng backpressure cần phối hợp:

1. **Admission:** tại thời điểm nhận message, thử giữ quota theo Channel và toàn service; thất bại thì từ chối hoặc không nhận thêm.
2. **Read control:** khi số request pending của một Channel gần ngưỡng, `channel.config().setAutoRead(false)` để giảm đầu vào; khi hồi phục, bật lại.
3. **Downstream control:** khi database/HTTP service chậm, dùng semaphore/credit riêng của dependency, deadline và circuit breaker; tránh tạo request bất đồng bộ vô hạn chỉ vì executor còn chỗ.

```mermaid
flowchart TD
    R[Inbound message] --> L{Per-channel quota còn?}
    L -->|Không| P[Pause / reject theo protocol]
    L -->|Có| G{Global quota còn?}
    G -->|Không| P
    G -->|Có| E{Executor nhận task?}
    E -->|Không| Q[Release quota + overload]
    E -->|Có| B[Business work]
    B --> F[Completion trên EventLoop]
    F --> U[Release quota / resume read]
```

### 9.1. Tránh blocking khi admission

**Không** dùng các thao tác sau trong EventLoop:

```java
// Sai: có thể chặn EventLoop khi queue đầy.
blockingQueue.put(task);

// Sai: chờ giấy phép mà không có giới hạn thời gian.
semaphore.acquire();

// Sai: chờ business hoàn tất.
future.get();
```

Thay bằng `tryAcquire()`, `offer()` không blocking, hoặc `ThreadPoolExecutor.execute()` với bounded queue và rejection. Nếu cần retry, đừng thực hiện vòng retry nóng trên EventLoop; thiết kế lịch thử lại có budget, deadline và cancellation.

### 9.2. Giới hạn inbound khác outbound

`AUTO_READ=false` giảm việc đọc inbound từ client; nó **không** ngăn handler khác tiếp tục `writeAndFlush()` tới client chậm. Với outbound cần dựa trên `Channel.isWritable()`, `WriteBufferWaterMark` và quota đối với response.

Một hệ thống xử lý nghiệp vụ nhanh nhưng client nhận chậm vẫn có thể đầy `ChannelOutboundBuffer`. Ngược lại, client gửi nhanh nhưng business chậm cần admission và inbound control, dù outbound buffer luôn trống.

## 10. Quyền sở hữu ByteBuf khi chuyển sang worker

Nếu handler nhận `ByteBuf` hoặc `FullHttpRequest` có reference counting, việc chuyển sang executor tạo thêm ranh giới sở hữu.

### 10.1. Nguyên tắc

- `SimpleChannelInboundHandler<T>` mặc định **tự release** message inbound sau khi `channelRead0()` kết thúc, nếu message có reference count.
- Nếu worker cần dữ liệu sau callback, hãy **copy dữ liệu cần thiết** sang object độc lập, hoặc `retain()` trước khi giao.
- Nếu đã `retain()`, phải `release()` đúng một lần trong mọi nhánh: xử lý xong, bị từ chối, timeout, cancel, lỗi.
- Nếu gửi `ByteBuf` hoặc `WebSocketFrame` qua `write()`, quyền sở hữu có thể chuyển sang outbound pipeline; không release lần hai sau khi giao thành công.
- Quota nên tính cả **kích thước payload**, không chỉ số Runnable.

### 10.2. Ví dụ retain/release khi work được chấp nhận

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

final class ByteBufWorkHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final ThreadPoolExecutor pool;

    ByteBufWorkHandler(ThreadPoolExecutor pool) {
        this.pool = pool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        ByteBuf retained = input.retainedDuplicate();
        try {
            pool.execute(() -> {
                try {
                    int length = retained.readableBytes();
                    // Xử lý dữ liệu ở worker, không sửa
                    // underlying bytes khi có nhiều owner.
                    inspect(length);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Chưa có worker nhận quyền sở hữu.
            retained.release();
            ctx.close();
        }
    }

    private void inspect(int length) {
        // Logic ví dụ, có thể thay bằng business service.
    }
}
```

Đây chỉ là ví dụ về ownership: trước khi dùng thật phải thêm **bounded admission**, giới hạn kích thước frame/message, xử lý hủy tác vụ, shutdown và lựa chọn chính sách overload. `retainedDuplicate()` tạo reference riêng nhưng **chia sẻ vùng byte vật lý**; nếu dữ liệu có thể bị thay đổi, dùng copy độc lập.

Trong ví dụ `BoundedBusinessHandler` ở phần 7, `StringDecoder` chuyển frame thành `String` độc lập, nên worker không giữ `ByteBuf`. Dù vậy vẫn phải tính **bộ nhớ của String/message** trong quota.

## 11. Thứ tự phản hồi, idempotency và timeout

Đẩy request sang worker chạy song song có thể làm hoàn thành **khác thứ tự**. Với giao thức yêu cầu thứ tự nghiêm ngặt, cần chọn một trong các cách:

- Xử lý tuần tự theo Channel (chỉ 1 task thực thi cho mỗi Channel), kèm queue hữu hạn.
- Cho phép song song nhưng đánh số request/response, giữ reorder buffer có giới hạn và timeout.
- Thiết kế protocol có `requestId` để client ghép phản hồi theo ID; khi đó thứ tự hoàn tất không cần khớp thứ tự gửi, nếu semantics cho phép.

**Không giả định TCP bảo toàn thứ tự phản hồi nghiệp vụ khi chính executor tạo phản hồi ngoài thứ tự.** TCP giữ thứ tự byte **đã write**, nhưng nếu task B hoàn thành trước task A và được write trước, client vẫn nhận B trước A.

### 11.1. Timeout và cancellation

Cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Request deadline | Thời điểm muộn nhất còn ý nghĩa nghiệp vụ |
| Executor wait timeout | Thời gian tối đa task được phép đợi trước khi chạy |
| Business processing timeout | Giới hạn thời gian gọi DB/service hay tính toán |
| Channel write timeout | Giới hạn chờ ghi outbound tiến triển |
| Client disconnect | Không còn ai nhận response; có thể hủy work còn chờ |
| Shutdown | Dừng nhận task mới, xử lý/cancel task theo policy |

`Future.cancel(true)` chỉ **yêu cầu** ngắt nếu task hỗ trợ interruption; không bảo đảm DB query hoặc công việc I/O sẽ dừng ngay. Kết quả quá deadline phải được bỏ hoặc chuyển sang quy trình nghiệp vụ phù hợp, và quota không được trả **hai lần** nếu đồng thời xảy ra cancel/complete.

Nếu một request có side effect (ghi giao dịch, gửi email, cập nhật trạng thái), việc client ngắt kết nối không tự động có nghĩa thao tác nghiệp vụ đã rollback. Cần hợp đồng về **idempotency key**, commit/rollback và retry an toàn ở tầng ứng dụng.

## 12. Fairness: ngăn một client chiếm hết executor

Giới hạn **global 128 task** vẫn có thể bị một client spam chiếm hết nếu không có quota từng Channel.

Ví dụ:

```text
Client A: 100 task đang chờ
Client B:   1 task
Client C:   1 task
...
```

Nếu công việc của A tốn nhiều thời gian, B và C có thể bị tăng latency dù tổng task chưa vượt giới hạn.

Giải pháp:

- Dùng **quota per-channel** để ngăn một kết nối chiếm tất cả slot.
- Khi có nhiều người dùng hoặc tenant, thêm quota per-tenant/priority.
- Với các loại work khác tính chất (CPU nặng, DB blocking, công việc nhanh), cân nhắc **executor tách biệt** để tránh head-of-line blocking.
- Tránh một global lock bao quanh toàn bộ `business.process()`; lock có thể vô hiệu hóa lợi ích của executor.
- Khi dùng ưu tiên, có cơ chế chống starvation và định nghĩa rõ class nào được ưu tiên.

Dùng quá nhiều pool cũng có chi phí (số thread, scheduling, operational overhead). Chọn theo các nhóm tài nguyên có bottleneck và nhu cầu cách ly thực tế.

## 13. CPU-bound và I/O-bound cần sizing khác nhau

| Loại tác vụ | Đặc tính | Gợi ý chính sách |
| --- | --- | --- |
| CPU-bound (mã hóa JSON lớn, tính toán) | Chiếm CPU khi chạy | Workers gần giới hạn CPU khả dụng, queue ngắn, batch hợp lý |
| Blocking I/O (JDBC đồng bộ, filesystem) | Thread thường chờ | Workers phụ thuộc latency và pool downstream, cần timeout và concurrency limit |
| Async I/O (nonblocking HTTP/DB client) | Không cần worker chờ suốt | Ưu tiên giới hạn in-flight/futures và callback |
| Tác vụ chạy rất lâu | Có thể giữ tài nguyên hàng phút | Tách job queue/broker có lifecycle riêng, trả job ID nếu protocol cho phép |
| Streaming | Nhiều chunk theo thời gian | Backpressure theo byte/credit và flow-control đầu cuối |

Ví dụ nếu database pool chỉ cho tối đa 16 truy vấn đồng thời, tăng executor lên 200 worker không khiến database xử lý được 200 truy vấn cùng lúc. Nên giới hạn **in-flight query** phù hợp, và dùng queue bounded/timeout tại tầng trước database.

Tương tự, virtual threads (với JDK hỗ trợ) giúp giảm chi phí chờ của một số blocking task, nhưng **không loại bỏ** nhu cầu giới hạn request đồng thời, kết nối database, RAM hoặc downstream throughput.

## 14. Sizing queue và ngân sách bộ nhớ

Đừng chọn `queueCapacity` chỉ theo một con số tiện tay. Cần xác định:

1. Tốc độ request trung bình/đỉnh, phân bố kích thước payload.
2. Thời gian chạy trung bình, p95/p99 và timeout.
3. Số worker, CPU, số kết nối DB và sức chứa hệ thống phụ thuộc.
4. Mức latency chờ có thể chấp nhận.
5. Số Channel, tỷ lệ client chậm, ngân sách heap/direct memory.
6. Semantics khi quá tải: reject, retry, pause, drop hay store-and-forward.

Ví dụ:

```text
Executor: 8 worker, mỗi task trung bình 50 ms.
Năng lực lý thuyết (nếu CPU/downstream đủ): 8 / 0,05 = 160 task/s.

Nguồn đến: 200 task/s ổn định.
Backlog tăng khoảng 40 task/s.

Queue tối đa: 120 task.
Nếu không điều tiết, queue có thể đầy sau ~3 giây.
```

Đây chỉ là mô hình đơn giản; thực tế phân bố thời gian xử lý thường có đuôi dài. Queue capacity càng cao chưa chắc càng tốt: nó có thể khiến người dùng đợi lâu rồi **timeout sau khi đã chiếm nhiều tài nguyên**.

### 14.1. Ngân sách tổng

Giả sử 20.000 connection, mỗi connection có tối đa 4 request in-flight, và tối đa 128 request toàn node. Ngưỡng toàn node (128) mới thực sự giới hạn tổng request được chấp nhận; quota per-channel (4) giới hạn mức công bằng. Cần có giới hạn riêng cho response outbound và các buffer của kernel/Netty.

Với request chứa `ByteBuf` lớn, có thể đặt `GlobalByteBudget` bằng CAS hoặc semaphore có trọng số, ví dụ reserve `readableBytes()` trước khi bàn giao, release khi hoàn tất. Không cố dùng `Semaphore` cho nhiều GiB qua số permit vượt phạm vi `int`; chọn kiểu dữ liệu và overflow handling phù hợp.

## 15. Metric và quan sát hệ thống

Đo cả năng lực, độ trễ và tín hiệu từ chối:

| Metric | Ý nghĩa |
| --- | --- |
| `executor_active_threads` | Worker đang bận |
| `executor_queue_depth` | Task chờ worker |
| `executor_rejected_total` | Số task bị từ chối |
| `business_inflight_global` | Request đã chấp nhận nhưng chưa hoàn tất callback |
| `business_inflight_per_channel` (phân phối, không label mỗi channel) | Độ công bằng theo client |
| `business_queue_wait_ms` | Thời gian từ lúc submit đến lúc bắt đầu chạy |
| `business_execution_ms` | Thời gian thực thi nghiệp vụ |
| `business_end_to_end_ms` | Từ lúc nhận đến khi response được đưa vào outbound |
| `eventloop_lag_ms` | Mức EventLoop bị nghẽn |
| `channels_auto_read_disabled` | Số Channel đang giảm nhận inbound |
| `channels_unwritable` | Số Channel đang gặp backpressure outbound |
| `direct_memory_used`, heap, RSS, GC | Áp lực bộ nhớ |
| DB pool saturation, HTTP in-flight, timeout | Nút nghẽn downstream |

Khi thấy `executor_queue_depth` tăng, xác định nguyên nhân là nhiều request hơn, task xử lý chậm hơn hay dependency nghẽn. Nếu `EventLoop` lag tăng cùng với `CallerRunsPolicy`, có thể chính EventLoop đang bị ép chạy việc nghiệp vụ.

Tránh gắn ID của từng request hoặc Channel vào metric label vì sẽ tạo cardinality lớn. Thay bằng log có lấy mẫu/tracing khi cần điều tra chi tiết.

## 16. Kiểm thử với EmbeddedChannel và kiểm thử tải

### 16.1. Kiểm thử đơn vị

`EmbeddedChannel` hữu ích để kiểm tra handler, pipeline, response và chính sách reject. Khi tác vụ được chuyển sang worker thật, kiểm thử phải điều phối việc hoàn tất của worker và chạy pending task của EmbeddedChannel theo cách xác định, tránh test phụ thuộc timing/sleep ngẫu nhiên.

Ma trận test:

| Tình huống | Kết quả cần kiểm chứng |
| --- | --- |
| 1 request hợp lệ, executor rảnh | Task chạy ở worker, phản hồi đúng ID |
| 4 request đang chạy trên một Channel | Channel ngừng auto-read theo policy |
| Nhiều message đã decode trong cùng một lần read | Hard cap không bị vượt, overload xử lý rõ |
| Queue executor đầy | Ném reject, trả quota đúng, phản hồi/thông báo theo protocol |
| 1 client spam, nhiều client bình thường | Per-channel limit ngăn client spam chiếm hết slot |
| Nghiệp vụ hoàn thành khác thứ tự | Response vẫn có requestId để ghép |
| Client đóng khi task còn chạy | Không write vào Channel đã đóng, global quota được trả |
| Worker xử lý lỗi | Không kẹt inFlight, trả lỗi phù hợp |
| EventLoop shutdown trước callback | Không rò quota đã giữ |
| `ByteBuf` worker giữ lâu | Retain/release cân bằng, không `IllegalReferenceCountException` |
| Thời gian dài với producer > consumer | Bộ nhớ và queue không tăng vô hạn |
| Response lớn/receiver chậm | Outbound writability/quota được xử lý riêng |

### 16.2. Kiểm thử tích hợp

Dùng socket thật và một business service mô phỏng latency bằng cơ chế có kiểm soát **trong worker**, không trong EventLoop. Tăng số client, phân phối độ trễ và kích thước request để xem:

- Throughput bền vững, p95/p99 latency, tỷ lệ overload.
- Số task còn chờ có vượt queue capacity không.
- Có request nào bị treo vĩnh viễn vì quên release permit không.
- Khi ngừng tải, queue về mức thấp và auto-read được bật lại.
- Bản thân hệ thống retry client có tạo retry storm không.
- Kết nối chậm hoặc không đọc response có làm outbound RAM tăng vô hạn không.

Kiểm tra giai đoạn **hồi phục sau bão hòa** quan trọng không kém kiểm tra lúc bão hòa: một channel bị tắt đọc mà không có cơ chế resume sẽ trông giống như “không còn tải” nhưng thực chất đã kẹt.

## 17. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi JDBC đồng bộ ngay trong `channelRead0()` | Chặn EventLoop, tăng latency nhiều Channel | Chuyển sang executor hoặc client async thực sự |
| `newFixedThreadPool()` mà không xét queue | Pending work tăng rất lớn | Tạo `ThreadPoolExecutor` với bounded queue |
| `CallerRunsPolicy` trong handler Netty | Task chậm chạy trên EventLoop | `AbortPolicy` + xử lý overload |
| `execute()` trước rồi mới kiểm quota | Task queue đã tích tụ | Admission trước submit/schedule |
| Chỉ giới hạn queue, không giới hạn in-flight | Async callback/downstream vẫn phình to | Quota toàn vòng đời request |
| Chỉ có quota global | Client spam chiếm năng lực chung | Thêm quota per-channel/per-tenant |
| `AUTO_READ=false` được xem là hard cap | Decoder vẫn có thể phát message đã đọc | Kiểm tra quota ở mọi request |
| Bỏ qua `RejectedExecutionException` | Mất task, không trả permit hoặc không phản hồi | Release và reject rõ |
| Trả permit ngay khi business tính xong | Callback đợi EventLoop vẫn tích tụ | Giữ permit tới lúc callback xử lý |
| Worker giữ `ByteBuf` nhưng không retain | Use-after-release | Copy hoặc retain/release đúng |
| Giữ reference sau khi request bị cancel | Leak direct memory | Cleanup mọi đường hủy/lỗi |
| Response chạy ngoài thứ tự không có requestId | Ghép phản hồi sai request | Correlation ID hoặc queue tuần tự |
| Executor chung cho tất cả việc nặng/nhẹ | Task nhẹ bị xếp sau task lâu | Cách ly theo loại bottleneck khi cần |
| Đợi `Future.get()` trên EventLoop | Chặn hoặc deadlock | Listener/callback bất đồng bộ |
| Không shutdown pool khi service dừng | Thread/task còn sống, khó release tài nguyên | Lifecycle shutdown có deadline |

## 18. Quy trình thiết kế executor production

1. **Đo workload:** loại CPU/IO, tốc độ và kích thước request, phân phối thời gian xử lý, mục tiêu latency.
2. **Chọn execution boundary:** giữ decoder và thao tác Channel ngắn trên EventLoop, chạy business có thể block ở executor phù hợp.
3. **Đặt quota:** per-channel, per-tenant (nếu cần), global count/byte và dependency in-flight.
4. **Chọn pool bounded:** kích thước worker/queue và `RejectedExecutionHandler` có hành vi được kiểm chứng.
5. **Thiết kế overload:** response quá tải/đóng kết nối, pause/resume inbound, retry có backoff và idempotency.
6. **Quản lý ownership:** copy/retain `ByteBuf`, cancel/timeout, release permit trong mọi lối thoát.
7. **Giữ semantics nghiệp vụ:** thứ tự kết quả, requestId, timeout, side effects và exactly-once khi hệ thống có cơ chế riêng.
8. **Quan sát & kiểm thử:** saturation, hồi phục, multi-client fairness, load test kéo dài, slow receiver và shutdown.
9. **Cập nhật bằng dữ liệu:** chọn worker count, quota và latency budget từ metric thay vì suy đoán.

## 19. Câu hỏi ôn tập

1. Vì sao thêm 32 thread vào executor không bảo đảm server xử lý được nhiều request hơn nếu database pool chỉ có 8 kết nối?
2. `Executors.newFixedThreadPool(8)` có thể tích tụ công việc ở đâu khi client gửi quá nhanh?
3. Vì sao `CallerRunsPolicy` nguy hiểm khi `execute()` được gọi từ Netty EventLoop?
4. Khi worker đã tính xong nhưng callback trên EventLoop chưa được chạy, request còn chiếm quota hay không?
5. `setAutoRead(false)` có bảo đảm một lần đọc sẽ chỉ sinh một `channelRead0()` không?
6. Khi nhận `ByteBuf` bằng `SimpleChannelInboundHandler` và chuyển sang executor, ai chịu trách nhiệm release?
7. Tại sao quota toàn server và quota theo Channel cần tồn tại đồng thời?
8. Nếu response B hoàn tất trước response A, TCP có tự sắp chúng theo thứ tự request gốc không?
9. Tại sao một executor không có task chờ vẫn có thể làm hệ thống quá tải nếu nó tạo hàng nghìn HTTP futures?
10. Khi client ngắt kết nối giữa một thao tác cập nhật dữ liệu, đâu là ranh giới giữa hủy xử lý mạng và hủy giao dịch nghiệp vụ?

## 20. Tài liệu tham khảo

- **Netty 4.1 API:** `EventLoopGroup`, `EventExecutorGroup`, `ChannelHandlerContext`, `SimpleChannelInboundHandler`, `ByteBuf`, `ChannelConfig` và `EmbeddedChannel`.
- **Java Concurrency API:** `ThreadPoolExecutor`, `ArrayBlockingQueue`, `Semaphore`, `RejectedExecutionException`, `RejectedExecutionHandler`, `Future`.
- **Netty pipeline:** cách gắn handler với `EventExecutorGroup` và tác động của offload lên callback, thứ tự và bộ đệm.
- **Queueing theory:** Little's Law và quan hệ giữa throughput, thời gian chờ, số yêu cầu in-flight.

> **Ghi nhớ:** Executor ứng dụng giải phóng EventLoop khỏi công việc chậm **chỉ khi** nó có giới hạn nhận việc và cơ chế xử lý bão hòa. Mọi queue, worker, callback và request in-flight đều tiêu thụ tài nguyên; trách nhiệm của ứng dụng là giới hạn lượng đã chấp nhận, trả tín hiệu quá tải đúng lúc và bảo toàn quyền sở hữu dữ liệu.
