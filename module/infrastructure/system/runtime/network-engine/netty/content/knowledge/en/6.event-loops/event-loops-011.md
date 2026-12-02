# Độ trễ vòng lặp và phát hiện EventLoop bị nghẽn

## 1. Vì sao cần đo độ trễ EventLoop?

Một Netty server có thể dùng socket non-blocking, nhận kết nối bình thường và có CPU trung bình chưa cao nhưng các client vẫn gặp **độ trễ tăng đột biến**. Nguyên nhân thường bị bỏ sót là một hoặc nhiều thread `EventLoop` không kịp quay lại xử lý sự kiện I/O: chúng bị giữ bởi handler chặn, công việc CPU quá lâu, hàng đợi task lớn, GC pause hoặc việc lập lịch của hệ điều hành.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, người học xây dựng client/server bất đồng bộ bằng `Channel`, `EventLoop`, handler pipeline, codec và TCP/UDP; đồng thời phải kiểm soát `ByteBuf`, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Việc đo *event-loop lag* giúp nối các kiến thức này thành một câu hỏi vận hành cụ thể:

> “Sự kiện đã sẵn sàng hoặc task đã đến hạn, nhưng thread EventLoop phải chờ thêm bao lâu mới bắt đầu thực thi?”

**Độ trễ EventLoop** không phải chỉ số duy nhất của độ trễ ứng dụng. Nó là tín hiệu về khả năng **phản ứng kịp thời của vòng lặp I/O**. Nếu lag tăng, một kết nối có thể chậm đọc, chậm xử lý callback, chậm ghi hoặc chậm kích hoạt timeout dù chính nó không thực hiện công việc nặng.

### Phân biệt ba độ trễ

| Chỉ số | Khoảng thời gian quan sát | Câu hỏi được trả lời |
| --- | --- | --- |
| **Event-loop scheduling lag** | Từ lúc task được lên lịch *đến hạn* tới lúc nó thực sự bắt đầu | EventLoop đang bị trì hoãn bao lâu? |
| **Handler execution time** | Từ lúc một handler/callback bắt đầu tới khi nó trả quyền điều khiển | Handler có chiếm thread quá lâu không? |
| **End-to-end request latency** | Từ thời điểm bắt đầu yêu cầu theo quy ước đo đến khi nhận phản hồi/kết quả | Người dùng phải chờ bao lâu? |

Ba số này có liên hệ nhưng **không thể hoán đổi**. Một request có thể chậm vì DB, queue nghiệp vụ hoặc mạng dù event loop lag thấp. Ngược lại, một handler giữ event loop lâu có thể làm tăng latency của **nhiều request khác**, kể cả những request chỉ cần một phép xử lý đơn giản.

## 2. EventLoop xử lý những công việc nào?

Với transport NIO thông dụng của Netty 4.x, `NioEventLoopGroup` quản lý nhiều `EventLoop`. Một `Channel` đã đăng ký thường được gắn với một event loop; **nhiều channel có thể dùng chung cùng event loop**. Vòng lặp xử lý các sự kiện I/O và các task được giao cho executor của nó.

~~~text
NioEventLoopGroup
    |
    +-- EventLoop-1 (một thread)
    |      |-- Channel A: đọc TCP
    |      |-- Channel B: giải mã frame
    |      |-- Channel C: ghi phản hồi
    |      +-- Scheduled task / listener / task do ứng dụng enqueue
    |
    +-- EventLoop-2 (một thread)
           |-- Channel D
           |-- Channel E
           +-- Scheduled task ...
~~~

Ví dụ Channel A chạy callback `channelRead0()` trong 500 ms trên EventLoop-1. Trong 500 ms đó, chính thread ấy không thể đồng thời chạy callback cho B, C hoặc các scheduled task của cùng loop. EventLoop-2 có thể vẫn hoạt động tốt, vì vậy **một số kết nối chậm, số khác vẫn nhanh**.

Một số API Netty thường gặp cũng được điều phối qua event loop/executor gắn với channel:

- `channelRead()`, `channelReadComplete()`, `channelActive()`, `channelInactive()` và `exceptionCaught()` trong pipeline.
- `ChannelFutureListener` và các thao tác ghi/đóng channel theo mô hình thực thi của Netty.
- Task được gọi qua `eventLoop.execute(...)` hoặc `eventLoop.schedule(...)`.
- Công việc xử lý nội bộ như chuyển sự kiện socket thành message trong pipeline.

**Phân biệt:** gọi `Selector.select()` để chờ I/O ở trạng thái idle là hoạt động bình thường của Reactor. Điều làm tăng lag là khi đã có công việc đến hạn nhưng thread không thể quay lại xử lý đúng lúc, chẳng hạn vì đang chờ JDBC đồng bộ hoặc bị một đoạn xử lý dài chiếm dụng.

## 3. Event-loop lag được định nghĩa và đo như thế nào?

Giả sử định kỳ lên lịch một task nhẹ chạy sau mỗi 50 ms. Ta ghi lại **thời điểm dự kiến chạy** theo đồng hồ monotonic:

\[
t_{\text{due}} = t_{\text{scheduled}} + \Delta
\]

Khi task thực sự bắt đầu, đọc thời điểm hiện tại:

\[
\text{lag} = \max(0,\ t_{\text{actual}} - t_{\text{due}})
\]

Trong đó `Δ` là khoảng trì hoãn đã đặt (ví dụ 50 ms). Nếu task đến hạn lúc 100 ms nhưng tới 470 ms mới chạy, lag xấp xỉ **370 ms**.

~~~text
Thời gian:    0       50       100         200       300       470 ms
              |--------|---------|----------|---------|---------|
Task probe:           đến hạn                              chạy thật
                       |<-------- ~420 ms nếu due=50 ------>|
EventLoop:     [            handler đang chặn ...            ]
~~~

Con số thực tế còn chịu ảnh hưởng bởi độ phân giải timer, cách Netty lên lịch, JVM/JIT, scheduler hệ điều hành, GC và cách thu thập chỉ số. Đó là lý do gọi phép đo này là **scheduling lag ước lượng**, không phải độ trễ socket thuần.

### Vì sao dùng System.nanoTime()?

`System.nanoTime()` thích hợp đo **khoảng thời gian đã trôi qua**, còn `System.currentTimeMillis()` là thời gian đồng hồ hệ thống và có thể thay đổi khi đồng hồ được chỉnh. Cần lấy hiệu giữa hai giá trị `nanoTime()`, không so sánh nó với epoch timestamp hoặc truyền thẳng thành thời gian ngày giờ.

### Không chỉ nhìn giá trị trung bình

Nếu 999 lần probe trễ 1 ms và một lần trễ 600 ms, số trung bình có thể vẫn nhỏ dù client vừa gặp một đợt nghẽn nghiêm trọng. Các thống kê hữu ích:

- **Số mẫu và tần suất lấy mẫu** cho từng event loop.
- **p50, p95, p99** của lag trên một cửa sổ thời gian.
- **Max lag** trong cửa sổ: dễ thấy sự kiện bất thường ngắn.
- **Số mẫu vượt ngưỡng**, ví dụ lớn hơn 50 ms hay 100 ms theo mục tiêu dịch vụ.
- **Lag theo từng EventLoop**, tránh một loop bị nghẽn bị che bởi nhiều loop khỏe.

Phải ghi rõ độ phân giải và kỳ quan sát. Nếu probe chỉ chạy mỗi 1 giây, nó có thể bỏ sót một số lần nghẽn ngắn xảy ra hoàn toàn giữa hai lần probe.

## 4. Vì sao task lên lịch có thể chạy trễ?

| Nhóm nguyên nhân | Dấu hiệu gợi ý | Cách xác minh |
| --- | --- | --- |
| **Handler gọi I/O blocking** | Event loop thread nằm ở JDBC, HTTP `send()`, file I/O, `Future.get()` | Thread dump, Java Flight Recorder (JFR), thời gian handler |
| **Handler dùng CPU quá lâu** | CPU core bận; stack ở nén, mã hóa, parse hoặc vòng lặp tính toán | CPU profiling, JFR, đo execution time |
| **Nhiều task ngắn nối tiếp** | Không có một handler rất chậm nhưng task queue tăng, lag có xu hướng kéo dài | Đo queue wait, task count, độ dài công việc |
| **Stop-the-world GC** | Nhiều event loop trễ cùng lúc, khớp với GC pause | GC logs, JFR, pause metrics |
| **Thread bị thiếu CPU** | Lag tăng khi CPU quota/container throttling hoặc host bão hòa | CPU usage, cgroup throttling, OS scheduler metrics |
| **Khóa/tranh chấp** | Stack ở monitor/lock/park; có nhiều thread đợi cùng tài nguyên | Thread dump có lock owner, JFR lock events |
| **Logging đồng bộ chậm** | Nhiều callback ghi log vào disk/console hoặc appender có lock | Profiling logger, thử giảm log trên hot path |
| **TLS/codec xử lý nặng** | Lag khớp với handshake, chứng chỉ, frame rất lớn hoặc decode tốn CPU | Handler spans, JFR, giới hạn frame/payload |

Một biểu hiện có thể có nhiều nguyên nhân cùng lúc. Ví dụ DB chậm làm tăng số request in-flight, các client timeout và retry, cuối cùng queue tăng thêm; hoặc GC pause gây lag trên mọi loop trong thời gian ngắn.

**Không nên kết luận “Netty có bug” chỉ từ một biểu đồ event-loop lag cao.** Cần nối số đo đó với stack trace, thread state, thời gian handler và tài nguyên của hệ thống.

## 5. Ví dụ tối thiểu: đo EventLoop lag bằng scheduled task

Đoạn Java sau minh họa trên **Netty 4.x**. Chương trình tạo một `NioEventLoopGroup` có một event loop, đặt một probe rất nhẹ chạy sau mỗi 50 ms, rồi **cố tình** gửi task `Thread.sleep(400)` vào event loop để nhìn thấy lag tăng.

> `Thread.sleep(400)` trong ví dụ là lỗi được cố ý tạo ra để quan sát hiện tượng. Không đưa đoạn chặn này vào handler của server thực.

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.util.concurrent.EventExecutor;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class EventLoopLagDemo {
    private static final long PERIOD_NS =
        TimeUnit.MILLISECONDS.toNanos(50);

    private static void armProbe(
            EventExecutor loop, AtomicLong maxLagNanos) {
        // Thời điểm lẽ ra task phải bắt đầu.
        long dueNanos = System.nanoTime() + PERIOD_NS;

        try {
            loop.schedule(() -> {
                long lagNanos = Math.max(
                    0L, System.nanoTime() - dueNanos);

                // Ghi số lớn nhất bằng atomic, không block để log ở đây.
                maxLagNanos.accumulateAndGet(lagNanos, Math::max);

                // Self-reschedule: luôn chỉ có một probe đang chờ/được chạy
                // cho event loop này.
                if (!loop.isShuttingDown()) {
                    armProbe(loop, maxLagNanos);
                }
            }, PERIOD_NS, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException e) {
            if (!loop.isShuttingDown()) {
                throw e;
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        AtomicLong maxLagNanos = new AtomicLong();

        try {
            EventExecutor eventLoop = group.next();
            armProbe(eventLoop, maxLagNanos);

            // CỐ TÌNH chặn event loop ~400 ms để thử phát hiện.
            eventLoop.execute(() -> {
                try {
                    Thread.sleep(400);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            // Chờ trên thread main, không chặn I/O EventLoop.
            Thread.sleep(1000);

            long worst = maxLagNanos.getAndSet(0L);
            System.out.println(
                "Maximum observed lag (ms): " +
                TimeUnit.NANOSECONDS.toMillis(worst));
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Cách đọc kết quả:** giá trị max lag thường lớn hơn nhiều so với trạng thái idle của loop khi task blocking 400 ms. Số đo **không nhất thiết chính xác 400 ms**, vì thời điểm bắt đầu ngủ, thời điểm probe đến hạn và lịch chạy JVM/OS có thể khác. Không nên viết test khẳng định chính xác một con số cố định theo mili giây trên mọi máy.

Trong ví dụ:

1. `armProbe()` tính hạn thực thi theo `System.nanoTime()`.
2. `loop.schedule()` thêm một tác vụ hẹn giờ vào event loop.
3. Khi event loop chạy probe, nó lấy hiệu giữa thời gian thực thi thực tế và hạn dự kiến.
4. Probe cập nhật `AtomicLong`; thread `main` đọc giá trị và in ra. In console thường xuyên trên event loop có thể tự tạo nhiễu.
5. Probe tự đặt lịch lần kế tiếp, nếu executor chưa ở trạng thái shutdown.
6. `shutdownGracefully()` giúp group dừng đúng vòng đời.

### Giới hạn của phép đo tự lập lịch

Probe tự đặt lịch sau mỗi lần chạy giúp tránh một loạt task “bù” khi loop vừa bị chặn lâu. Nhưng cũng có nghĩa lần đặt lịch mới bắt đầu **sau khi lần trước thực thi xong**. Nó đo độ muộn của những lần đã đến hạn, không khôi phục tất cả các mốc dự kiến bị bỏ qua trong thời gian ngừng dài.

Muốn biết khoảng thời gian loop **không phản ứng ngay khi vẫn đang bị chặn**, cần một cơ chế watchdog bên ngoài (phần tiếp theo). Muốn thống kê p99, phải thu thập nhiều mẫu vào một histogram hoặc công cụ metric có phân vị phù hợp; ví dụ trên chỉ lưu giá trị lớn nhất.

## 6. Phát hiện nghẽn đang diễn ra bằng watchdog ngoài EventLoop

Nếu probe nằm trên event loop bị nghẽn, **chính probe cũng không thể chạy** cho đến khi loop được giải phóng. Do vậy, một metric ghi nhận “lag 400 ms” thường chỉ xuất hiện **sau khi** sự kiện nghẽn kết thúc.

Một watchdog độc lập có thể quan sát tuổi của **heartbeat**:

~~~text
EventLoop-1                          Watchdog thread
    |                                      |
    +-- cập nhật lastTickNanos             |
    |                                      +-- kiểm tra now-lastTick
    +-- xử lý handler                      |
    |   [kẹt/chặn lâu]                      +-- phát hiện heartbeat quá cũ
    |                                      |
    +-- cập nhật lại heartbeat             +-- tình trạng trở về bình thường
~~~

Cách triển khai khái niệm:

~~~java
// Trạng thái được chia sẻ giữa event loop và watchdog.
AtomicLong lastTickNanos =
    new AtomicLong(System.nanoTime());

// Một task nhỏ chạy định kỳ trên event loop cập nhật:
lastTickNanos.set(System.nanoTime());

// Trên MỘT thread watchdog độc lập, đo:
long ageMs = TimeUnit.NANOSECONDS.toMillis(
    System.nanoTime() - lastTickNanos.get());

// Ví dụ ngưỡng cảnh báo, không phải chuẩn chung.
if (ageMs > 500) {
    reportPotentiallyStalledEventLoop(ageMs);
}
~~~

Đoạn này là **khung minh họa**: ứng dụng phải thật sự đặt lịch task cập nhật heartbeat trên từng event loop, tạo watchdog có vòng đời rõ ràng và triển khai `reportPotentiallyStalledEventLoop()`. Không cập nhật heartbeat từ timer thread ngoài loop, vì như vậy dù event loop kẹt watchdog vẫn thấy heartbeat mới.

Một heartbeat cũ không nhất thiết chứng minh một handler đang chặn: JVM có thể đang stop-the-world GC; cả watchdog có thể bị dừng; host có thể thiếu CPU; quá trình shutdown có thể đã bắt đầu. Cần ghi trạng thái loop, lịch GC và hệ thống để giảm báo động giả.

### Khi dùng nhiều EventLoop

Trong server thật, nên đặt probe cho **từng** event loop, không chỉ gọi `workerGroup.next()` một lần rồi suy ra cả group khỏe. Có thể duyệt executor trong group:

~~~java
// Với Netty EventLoopGroup của server:
for (EventExecutor executor : workerGroup) {
    armProbe(executor, maxLagForThatLoop(executor));
}
~~~

Đây là khung tích hợp với ví dụ trên. `maxLagForThatLoop()` do ứng dụng định nghĩa để cung cấp bộ ghi metric **riêng** cho từng executor. Cũng nên quan sát boss group, vì boss event loop bị nghẽn có thể khiến **kết nối mới được accept chậm**, trong khi các kết nối đã hoạt động trên worker vẫn có vẻ bình thường.

Giữ số metric label theo số lượng event loop/configuration; không dùng ID mỗi kết nối làm label của metric lag theo loop vì có thể tạo cardinality rất lớn.

## 7. Phân biệt nghẽn EventLoop với request nghiệp vụ chậm

Hai trường hợp cùng tạo ra request latency 500 ms nhưng cách xử lý khác nhau:

**Trường hợp A – nghiệp vụ bất đồng bộ chậm, event loop vẫn khỏe**

~~~text
EventLoop nhận request
    -> gọi DB async
    -> trả quyền điều khiển ngay
    -> xử lý các Channel khác
    ...
    -> callback DB hoàn tất sau 500 ms
    -> trả response
~~~

Request đầu mất 500 ms nhưng event loop vẫn nhận và xử lý những request khác. **Event-loop lag có thể thấp**.

**Trường hợp B – nghiệp vụ chặn trên EventLoop**

~~~text
EventLoop nhận request
    -> gọi JDBC đồng bộ
    -> giữ thread đợi DB 500 ms
    -> các Channel cùng loop phải chờ
    -> trả response và quay lại phục vụ
~~~

Ở trường hợp B, những task hẹn giờ và callback khác cùng loop có thể bị trì hoãn. Khi probe đến hạn trong khoảng chờ, **event-loop lag tăng**.

### Đặt số đo tại đúng ranh giới

Có thể đo thời gian thực thi một handler với `System.nanoTime()`:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    long started = System.nanoTime();
    try {
        processRequest(request); // Giả định xử lý đồng bộ.
    } finally {
        long elapsed = System.nanoTime() - started;
        handlerTimingRecorder.record(elapsed);
    }
}
~~~

Đoạn trên là pseudocode Java: `processRequest()` và `handlerTimingRecorder` là thành phần của ứng dụng. Khi xử lý callback có thể mất lâu, nên đo rồi gửi dữ liệu tới bộ thu metric **nhẹ, không chặn**; không log từng message qua console hoặc đồng bộ đĩa trong vòng lặp.

Thời gian handler giúp phát hiện **đoạn công việc cụ thể chiếm event loop**. Nhưng một handler có thời gian 2 ms vẫn có thể xếp hàng nhiều lần; nếu hàng chục nghìn task ngắn nối tiếp, lag cũng có thể tăng. Cần quan sát thêm queue wait, số task và lưu lượng.

## 8. Các vị trí dễ chặn EventLoop dù code “trông async”

| Mẫu code | Tác hại | Hướng thay đổi |
| --- | --- | --- |
| `Thread.sleep(200)` trong `channelRead0()` | Giữ event loop, trì hoãn các channel khác | Dùng timer/schedule cho trì hoãn, không sleep |
| `jdbcStatement.executeQuery()` | Đợi DB đồng bộ trên I/O thread | Worker pool có giới hạn hoặc driver async thật |
| `httpClient.send(...)` | Chờ HTTP response đồng bộ | Dùng `sendAsync()` và callback đúng cách |
| `future.join()` / `future.get()` | Biến future thành chờ blocking | Composition/listener, không chờ trên loop |
| `channelFuture.sync()` trong handler | Có thể báo `BlockingOperationException` hoặc deadlock | `addListener()`; chỉ chờ khi phù hợp ngoài loop |
| Parse file hoặc nén payload rất lớn | CPU chiếm loop dài | Giới hạn input, tách phần CPU nặng có đo lường |
| `synchronized` với tranh chấp dài | Thread đợi lock | Giảm tranh chấp, tách shared state hoặc executor |
| Log quá nhiều với appender đồng bộ | Chờ I/O/lock logger | Log không chặn, sampling, log ngoài hot path |
| Callback từ API “async” chạy code nặng | Callback có thể chạy trên I/O thread | Xác định executor của callback, chuyển công việc cần thiết |
| `ByteBuf` decode frame quá lớn | CPU/memory cao; có thể gây GC và lag | Frame limit, memory budget, backpressure |

**Netty không tự phát hiện và di chuyển handler blocking sang worker.** Chọn vị trí chạy handler là trách nhiệm thiết kế.

Đặc biệt, tránh gọi `Thread.sleep()` trong các callback như `channelActive()`, `exceptionCaught()`, `userEventTriggered()`, listener ghi và timer; chúng cũng có thể chạy trên I/O event loop.

## 9. Khắc phục: giải phóng I/O EventLoop mà vẫn kiểm soát công suất

### 9.1. Chỉ offload phần nghiệp vụ bắt buộc phải chặn

Với Netty 4.x, có thể gắn handler nghiệp vụ vào `DefaultEventExecutorGroup` riêng. Ví dụ trong `ChannelInitializer.initChannel()`:

~~~java
// Khởi tạo một lần ở vòng đời server:
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(8);

// Trong initChannel() của từng TCP client:
channel.pipeline()
    .addLast(new LineBasedFrameDecoder(1024))
    .addLast(new StringDecoder(StandardCharsets.UTF_8))
    .addLast(new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BlockingBusinessHandler());
~~~

Ở đây chỉ `BlockingBusinessHandler` được chuyển sang executor thuộc `businessGroup`; các decoder nhẹ tiếp tục chạy trên I/O loop. Khi server dừng, phải đóng `businessGroup.shutdownGracefully()` cùng các group I/O.

**Offload giảm lag của event loop, nhưng không làm công việc blocking biến mất.** Nếu 8 worker mỗi task chờ 200 ms thì công suất lý tưởng là:

\[
\mu \approx \frac{8}{0{,}2} = 40\ \text{task/giây}
\]

Nếu vào 100 task/giây liên tục mà không giới hạn, backlog sẽ tiếp tục tăng. Con số trên chỉ minh họa, chưa tính overhead hay việc phân phối không đều.

### 9.2. Bounded executor cho công việc blocking

Một cách kiểm soát tài nguyên là sử dụng worker pool có **hàng đợi hữu hạn** và chính sách từ chối rõ ràng:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8, 8,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi giao task từ handler, bắt `RejectedExecutionException` và xử lý quá tải theo giao thức, chẳng hạn trả BUSY hoặc tạm ngừng nhận yêu cầu. Tránh vô tình dùng chính sách `CallerRunsPolicy` khi caller là I/O EventLoop, vì khi pool đầy **task blocking có thể chạy ngay trên event loop**, làm tái xuất hiện nghẽn cần xử lý.

Đối với một handler nhận `String` đã giải mã, có thể dùng mẫu:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    try {
        businessPool.execute(() -> {
            String result;
            try {
                result = blockingService(request);
            } catch (Exception e) {
                result = "ERROR";
            }
            String response = result + "\n";

            // Quay về executor của handler để ghi kết quả gọn nhẹ.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(response);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY\n");
    }
}
~~~

Đây là **khung code** trong `SimpleChannelInboundHandler<String>`, không phải chương trình độc lập: `businessPool` và `blockingService()` do ứng dụng cung cấp. Pool phải được shutdown đúng vòng đời. Trong thực tế cần xử lý timeout, lỗi ghi, trạng thái channel đã đóng và thứ tự phản hồi giữa các request. Nếu `ctx.executor()` đang shutdown thì callback có thể bị từ chối; cần xử lý hủy hoặc kết thúc có kiểm soát.

Với `ByteBuf` reference-counted, không giữ tham chiếu để worker dùng sau khi handler đã tự giải phóng. Phải copy sang dạng bất biến hoặc `retain()`/`release()` cân bằng và tránh đọc/ghi cùng vùng nhớ đồng thời giữa nhiều thread. `String` trong ví dụ không gặp yêu cầu reference counting đó.

### 9.3. Ưu tiên API non-blocking thật nếu phù hợp

Nếu DB/HTTP/RPC client trả về future mà **không thực hiện blocking trên thread gọi**, handler có thể trả quyền điều khiển ngay và gắn callback:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    service.fetchAsync(request).whenComplete((result, error) -> {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(encode(result) + "\n");
            }
        });
    });
}
~~~

Đây là khung minh họa với `service` và `encode()` do ứng dụng định nghĩa. Không gọi `join()` ngay sau `fetchAsync()`; làm vậy lại chặn thread. Cần hiểu future thực sự được hoàn thành bởi event loop, worker hay client library nào.

**Công việc CPU nặng** vẫn có thể phải tách riêng dù I/O là async. Đồng thời không được xếp vô hạn request đang chờ: một client async có thể ngập connection pool, queue hoặc bộ nhớ nếu thiếu giới hạn in-flight.

## 10. Backpressure, write queue và độ trễ vòng lặp

Event-loop lag và backpressure có liên hệ nhưng đo những áp lực khác nhau:

- `Channel.isWritable()` và sự kiện `channelWritabilityChanged()` phản ánh điều kiện **outbound write-buffer watermarks** trên channel. Chúng không trực tiếp đo handler có bị chặn hay DB worker queue có đầy không.
- `ChannelConfig.setAutoRead(false)` có thể ngăn Netty tiếp tục tự động đọc từ channel. Nhưng các frame đã decode hoặc task đã xếp hàng vẫn tồn tại. Nếu muốn giới hạn chính xác một số request đồng thời, cần quản lý **in-flight request** và trạng thái riêng.
- TCP có flow control ở tầng transport; ứng dụng vẫn cần admission control cho xử lý nghiệp vụ. Với UDP, không có cơ chế flow control như TCP, nên giới hạn datagram và chính sách quá tải càng quan trọng.

Một vòng lặp khỏe có thể vẫn bị quá tải ở worker pool. Ngược lại, write queue tăng liên tục hoặc frame decoder làm việc nặng có thể kéo lag tăng theo. Vì vậy dashboard cần có ít nhất **lag theo loop, độ dài/thời gian xử lý, số request in-flight và trạng thái writable của channel**.

### TLS và codec cũng có thể ảnh hưởng

`SslHandler` giải mã/mã hóa TLS trong pipeline, và các bước bắt tay/chứng chỉ hoặc xử lý dữ liệu lớn có thể tạo tải CPU. `ByteBuf`, pooling và reference counting ảnh hưởng allocation/direct memory và GC. Một lỗi rò rỉ `ByteBuf` hoặc tạo quá nhiều buffer có thể gây áp lực bộ nhớ, kéo dài GC rồi làm tăng lag hàng loạt.

Nếu TLS handshake chậm, phải đo cả thời gian handshake và nguyên nhân riêng; chỉ số lag không đủ để khẳng định TLS là thủ phạm. Nếu decoder có frame không giới hạn, cần giới hạn message size trước khi tối ưu số thread.

## 11. Quy trình chẩn đoán một đợt nghẽn thực tế

Giả sử dashboard báo p99 request latency từ 20 ms tăng lên 700 ms, và có cảnh báo max lag 500 ms trên một worker event loop.

### Bước 1 — Kiểm tra độ phủ của metric

Xác nhận probe đang gắn vào **tất cả worker event loop cần theo dõi**, số mẫu đủ và timestamp ghi đúng. Một giá trị max bất thường duy nhất cần được đối chiếu với khung thời gian và tải; đừng suy ra toàn bộ group đang hỏng.

### Bước 2 — Phân biệt ảnh hưởng cục bộ hay toàn JVM

- Nếu **một hoặc vài event loop** lag cao, có khả năng một handler hoặc một chuỗi task đang giữ những thread cụ thể.
- Nếu **hầu hết loop lag cùng thời điểm**, xem GC stop-the-world, CPU throttling, host scheduling và các thành phần dùng chung.
- Nếu event-loop lag thấp nhưng request chậm, kiểm tra dependency DB/HTTP, queue nghiệp vụ, rate limit hoặc mạng tới client.

Đây là những dấu hiệu ưu tiên điều tra, **không phải kết luận tuyệt đối**.

### Bước 3 — Lấy thread dump và JFR

Khi có lag cao lặp lại, thu thập thread dump/JFR trong thời gian vấn đề diễn ra nếu có thể. Tìm event loop thread đang ở:

~~~text
io.netty.channel.nio.NioEventLoop
  -> ChannelPipeline / user handler
     -> JDBC executeQuery / Future.get / Thread.sleep / ...
~~~

Stack ở `NioEventLoop.select(...)` lúc idle bình thường không đủ kết luận nghẽn; thời điểm lấy dump rất quan trọng. Thread dump sau khi sự cố kết thúc có thể không còn dấu vết. JFR có thể hỗ trợ xem CPU, allocation, monitor/lock, thread park, GC và thời gian thực thi theo khoảng thời gian.

### Bước 4 — So với các metric liên quan

| Tín hiệu | Nếu tăng cùng event-loop lag | Cần tìm thêm |
| --- | --- | --- |
| Handler execution time | Có thể handler giữ loop | Handler cụ thể, input size, stack |
| DB/HTTP blocking latency | Có thể chặn thread ngay trong callback | API blocking/async, pool saturation |
| Worker queue wait | Offload đang chưa đủ công suất | Queue length, rejection, concurrency |
| GC pause | JVM có thể dừng nhiều loop | Heap/direct memory, allocation rate |
| CPU throttling | JVM thiếu thời gian CPU để chạy loop | Container CPU quota, host load |
| Outbound pending bytes | Client chậm hoặc ghi quá tải | Watermark, channel writability |
| Accept latency | Có thể boss event loop nghẽn | Boss lag, backlog, giới hạn hệ điều hành |

### Bước 5 — Sửa đúng chỗ rồi kiểm chứng

Nếu nguyên nhân là JDBC chặn event loop, chuyển nó sang worker pool có giới hạn hoặc dùng driver async phù hợp. Nếu nguyên nhân là decoder xử lý frame quá lớn, đặt giới hạn kích thước và tối ưu. Nếu do GC, xử lý allocation, memory budget và cấu hình. Nếu do host CPU quota, cần xem lại tài nguyên triển khai.

Kiểm chứng lại dưới **cùng mô hình tải**, so sánh event-loop lag theo loop, p99 request latency, throughput, memory và lỗi. Chuyển tác vụ sang worker chỉ có ý nghĩa nếu không tạo backlog hoặc timeout mới ở nơi khác.

## 12. Cảnh báo thế nào để tránh báo động sai?

Không có một ngưỡng event-loop lag duy nhất phù hợp cho tất cả hệ thống. Ví dụ một server game thời gian thực có yêu cầu khác hẳn dịch vụ xử lý batch TCP.

Một phương án khởi đầu có thể là:

- Probe mỗi **50–100 ms**, thu thập histogram và max theo từng event loop.
- Cảnh báo khi **lag vượt ngân sách latency** trong nhiều cửa sổ liên tiếp; ví dụ 100 ms lặp lại trong một hệ thống có mục tiêu xử lý ngắn hơn nhiều. Các con số chỉ để minh họa, phải hiệu chỉnh theo SLA thật.
- Dùng cảnh báo cấp cao hơn nếu lag lớn đi kèm p99 request latency, timeout hoặc backlog tăng.
- Gắn thông tin ***transport*** đang dùng (NIO/epoll/kqueue), vai trò boss/worker, JVM, instance và thời điểm để dễ khoanh vùng.

Đừng đặt probe quá dày rồi ghi log từng mẫu trên event loop: công cụ giám sát khi đó có thể trở thành nguồn nghẽn. Cũng không nên lưu một histogram dùng chung cho mọi loop mà bỏ mất loop gây sự cố.

Chỉ số max trong một cửa sổ dễ thấy spike; p99 cần đủ mẫu. Với probe 100 ms, mỗi loop chỉ có tối đa khoảng 600 mẫu mỗi phút khi khỏe; p99 một phút có độ phân giải/độ tin cậy khác với p99 của hàng triệu request.

## 13. Kiểm thử phát hiện và khắc phục nghẽn

### 13.1. Kiểm thử đơn vị cho probe

Có thể kiểm tra hàm tính lag, cách đặt ngưỡng, tích lũy max và cách hiển thị metric bằng các đầu vào thời gian giả lập. Những kiểm tra đó ổn định hơn việc khẳng định timer hệ điều hành phải chạy đúng từng mili giây.

Ví dụ:

~~~text
scheduled at t = 1_000_000 ns
due at       t = 51_000_000 ns
actual at    t = 75_000_000 ns

lag = max(0, 75_000_000 - 51_000_000)
    = 24_000_000 ns = 24 ms
~~~

### 13.2. Kiểm thử tác động giữa nhiều kết nối

Với test tích hợp hoặc load test, tạo server có thể cấu hình **một worker EventLoop** để đảm bảo các kết nối cùng chia sẻ loop. Gửi đồng thời:

1. Client A yêu cầu một handler cố tình chặn 300–500 ms.
2. Client B gửi một request `PING` rất nhẹ.
3. Đo latency của B và các mẫu scheduling lag.
4. Chuyển handler A sang executor riêng; lặp lại cùng tải, kiểm tra B có bớt bị ảnh hưởng không.
5. Tăng lưu lượng tới mức worker queue gần đầy để kiểm tra admission control và timeout.

Không đặt ngưỡng cứng kiểu “bắt buộc lag chính xác 300 ms” vì timing của OS/JVM dao động. Để phát hiện nghẽn đáng tin cậy, kết hợp thời lượng blocking kiểm soát được, khoảng chấp nhận hợp lý, nhiều lần lặp và quan sát giá trị max.

### 13.3. EmbeddedChannel giúp kiểm tra gì?

`EmbeddedChannel` kiểm tra handler và codec trong bộ nhớ: có thể xác nhận frame decoder, xử lý lỗi, ownership của `ByteBuf`, outbound response và một số tác vụ hẹn giờ trong môi trường test.

Nhưng **`EmbeddedChannel` không mô phỏng đầy đủ Netty NIO EventLoop, socket thực, OS scheduling, GC hoặc tải nhiều kết nối**, nên không đủ để kết luận p99 event-loop lag của server production. Các kiểm chứng scheduling lag và nghẽn cần dùng event loop thật và, nếu đo tác động lên client, dùng kết nối thật.

## 14. Những sai lầm dễ gặp

| Nhận định hoặc cách làm | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| “Dùng non-blocking socket nên EventLoop không thể chặn” | Handler và callback vẫn có thể blocking | Rà soát toàn bộ đoạn chạy trên loop |
| “Một lần lag cao nghĩa là một request đã timeout” | Lag và request latency đo khác phạm vi | Kết hợp trace, timeout, request metrics |
| “Đo lag bằng `currentTimeMillis()` là đủ” | Đồng hồ wall time có thể thay đổi | Dùng `nanoTime()` để đo elapsed time |
| “Chỉ đo một worker loop là đủ” | Có thể bỏ sót loop bị nghẽn | Đo từng loop, phân biệt boss/worker |
| “Đặt probe trên loop là sẽ báo ngay trong lúc kẹt” | Probe cũng phải chờ loop được giải phóng | Thêm watchdog bên ngoài khi cần phát hiện đang kẹt |
| “Nếu task chạy trễ thì chắc chắn handler chặn” | GC, CPU quota, lock và scheduler cũng có thể gây lag | Dùng JFR, GC metrics, thread dump để tìm nguyên nhân |
| “Tăng số EventLoop luôn giải quyết” | Công việc blocking còn đó, thêm overhead | Offload đúng đoạn, giới hạn concurrency |
| “Dùng async rồi gọi `join()` vẫn async” | `join()` có thể chặn | Dùng callback/composition không blocking |
| “Offload xong không cần backpressure” | Worker queue vẫn có thể tăng vô hạn | Giới hạn in-flight/queue, timeout, reject |
| “Log mỗi lần probe để debug” | Logging làm nhiễu timer và có thể gây stall mới | Thu metric nhẹ, xuất từ thread khác |
| “Một test EmbeddedChannel là đủ” | Không đo scheduler/socket thực | Bổ sung integration/load test |

## 15. Bài tập suy luận

**Tình huống:** Một gateway TCP có 8 worker EventLoop và hàng nghìn `Channel`. Một dashboard cho thấy trong 60 giây, EventLoop #3 có max lag 600 ms, các loop còn lại dưới 20 ms. Cùng lúc, nhiều client timeout khi gửi một loại message cần DB.

1. **Tại sao không phải tất cả client đều timeout?** Các channel có thể được phân trên nhiều event loop. Nếu chỉ EventLoop #3 bị giữ, nhóm client trên nó chịu ảnh hưởng rõ hơn.
2. **Lag 600 ms có chứng minh DB là nguyên nhân?** Chưa. Cần thread dump/JFR, handler execution time và DB latency để liên hệ nguyên nhân.
3. **Nếu thread dump chỉ thấy `NioEventLoop.select()` thì có thể khẳng định không có nghẽn?** Không. Sự cố có thể đã qua trước thời điểm dump; kiểm tra dữ liệu theo thời gian và lấy profile khi sự cố đang diễn ra.
4. **Nếu chuyển JDBC sang pool 8 worker mà queue tăng không giới hạn thì đã giải quyết xong?** Chưa. Event loop có thể khỏe hơn nhưng request vẫn timeout ở queue; cần giới hạn concurrency, queue và timeout.
5. **Nếu tất cả 8 loop cùng có spike lag 800 ms trong thời gian GC pause 750 ms?** Đây là dấu hiệu điều tra GC/host-level stall trước khi quy cho một handler; cần đối chiếu log GC và JFR.
6. **Có thể dùng `Channel.isWritable()` để đo chính xác EventLoop lag không?** Không. Nó phản ánh khả năng ghi dựa trên outbound buffer watermark, không đo timer scheduling delay.
7. **Tại sao phải tách chỉ số boss loop?** Boss loop bị nghẽn có thể làm chậm accept connection mới ngay cả khi worker xử lý kết nối hiện tại bình thường.

### Checklist áp dụng cho server Netty

- [ ] Gắn probe nhẹ vào tất cả EventLoop cần theo dõi; ghi vai trò boss/worker và transport.
- [ ] Đo bằng đồng hồ monotonic, giữ số mẫu/p95/p99/max theo cửa sổ rõ ràng.
- [ ] Có đường báo động không phụ thuộc event loop nếu cần phát hiện stall đang diễn ra.
- [ ] Thu thập handler execution time, GC, CPU quota, worker queue và outbound backlog để đối chiếu.
- [ ] Không gọi sleep, JDBC/HTTP blocking, `join()`/`get()` lâu trên I/O EventLoop.
- [ ] Offload đúng công việc; quản lý `ByteBuf` khi chuyển thread; áp dụng giới hạn tải và timeout.
- [ ] Test trên event loop/socket thật để xác nhận giảm lag, giữ nguyên tính đúng của codec, TLS và backpressure.

**Điểm cần nhớ:** *Event-loop lag* là độ muộn khi một công việc **đến hạn nhưng EventLoop chưa thể chạy nó**. Nó giúp nhận diện sự thiếu phản ứng của vòng lặp I/O, nhưng không tự xác định thủ phạm. Đo per-loop bằng task nhẹ, kết hợp watchdog khi cần, đối chiếu handler/GC/CPU/queue, sau đó offload hoặc tối ưu đúng chỗ và kiểm chứng lại trên server Netty chạy thực tế.
