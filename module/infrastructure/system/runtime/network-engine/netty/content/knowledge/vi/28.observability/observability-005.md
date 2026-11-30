# Số luồng, tác vụ chờ và độ trễ EventLoop trong Netty

## 1. Vì sao cần quan sát ba tín hiệu này?

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, người học xây dựng client/server mạng bất đồng bộ sử dụng `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel`. Ưu điểm quan trọng của Netty là một số ít luồng I/O có thể phục vụ rất nhiều Channel. Nhưng mô hình đó đòi hỏi các callback trên EventLoop hoàn tất nhanh, tránh chặn I/O và quản lý lượng tác vụ được xếp lịch.

Giả sử server WebSocket có 20.000 kết nối và bốn worker EventLoop. Một handler dùng JDBC blocking mất 400 ms trong `channelRead0()`. Dù JVM có nhiều CPU chưa sử dụng, một EventLoop không thể quay lại phục vụ các Channel khác trên cùng thread trong khoảng chờ JDBC. Các client có thể thấy Ping/Pong trễ, read timeout, response chậm và reconnect storm. Chỉ nhìn CPU trung bình hoặc số request/giây sẽ khó tìm ra vấn đề.

Ba nhóm chỉ số trả lời ba câu hỏi:

1. **Số luồng (thread count):** Có bao nhiêu thread, thread thuộc vai trò nào, có tăng bất thường hay bị giữ lâu?
2. **Tác vụ chờ (pending tasks):** Công việc đã được enqueue đang chờ trong EventLoop hoặc business executor bao nhiêu? Queue nào đang tăng?
3. **Độ trễ EventLoop (scheduling lag):** Một callback được lên lịch cho thời điểm T nhưng thực sự bắt đầu trễ bao lâu?

**Không chỉ số nào đủ một mình.** Một EventLoop đang chặn trong callback dài có thể có rất ít pending tasks; nhiều task queue của broker chưa được đưa vào Netty nên không nằm trong `pendingTasks()`; lag thấp nhưng DB chậm vẫn làm request p99 xấu.

Sau bài học, bạn có thể phân biệt thread I/O và thread nghiệp vụ; đo, giải thích và xuất metric queue/lag; cấu hình bounded executor; liên hệ EventLoop lag với GC, CPU, TLS, backpressure; viết test, dashboard và playbook xử lý sự cố.

## 2. Sơ đồ các loại luồng trong một Netty server

```mermaid
flowchart TB
    C["Nhiều TCP/WebSocket clients"] --> B["Boss EventLoopGroup<br/>accept kết nối"]
    B --> W["Worker EventLoopGroup<br/>I/O và pipeline"]
    W --> H["Handler nonblocking"]
    H -->|"Tác vụ blocking / CPU dài"| E["Bounded business executor"]
    E -->|"Completion"| W
    H -->|"Async I/O"| D["DB/HTTP/broker async"]
    D -->|"Kết quả"| W
```

| Nhóm thread | Vai trò | Chỉ số quan sát chính |
| --- | --- | --- |
| Boss EventLoop | Accept kết nối mới, đăng ký accepted Channel | Số executor, pending tasks, lag, accept/connect rate |
| Worker EventLoop | Đọc/ghi socket, codec, pipeline callbacks, timer | Lag theo loop, pending tasks, số Channel, throughput |
| Business worker pool | SDK blocking, CPU task hoặc xử lý tách EventLoop | Active threads, queue depth/wait, reject, execution time |
| Async client/executor | Callback và I/O của dependency | In-flight, connection-pool wait, timeout |
| JVM/internal threads | GC, JIT, logger, telemetry exporter, scheduler | JVM threads, GC pause, CPU, thread growth |

Ví dụ cấu hình thread count chủ động:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

NioEventLoopGroup boss = new NioEventLoopGroup(1);
NioEventLoopGroup workers = new NioEventLoopGroup(4);

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class);

// Còn cần childHandler(...), option(...) và bind(...).
// Shutdown cả hai group bằng shutdownGracefully().
```

Ví dụ có một boss và bốn worker theo cấu hình, **không có nghĩa JVM chỉ có năm thread**. Pool có thể tạo thread khi cần; JVM còn thread GC/JIT; ứng dụng có thể tạo worker pool, client HTTP, log async. Mặc định số EventLoop thread phụ thuộc phiên bản Netty và cấu hình runtime; không giả định “luôn luôn bằng số CPU”.

**EventLoop không phải một thread cho mỗi Channel.** Một worker có thể xử lý nhiều Channel. Trong đường inbound thông thường, callback của một Channel được thực thi tuần tự trên EventLoop của nó. Nếu callback blocking, nhiều Channel chia sẻ loop bị ảnh hưởng, kể cả khi các client đó không gọi downstream chậm.

### 2.1. Chọn số luồng dựa trên workload

Yếu tố cần cân nhắc: CPU thực được cấp trong container, tỷ lệ TLS/codec/JSON, số kết nối hoạt động, tần suất bytes/messages, tỷ lệ task offload, chi phí scheduling và số replica. Tăng worker từ 4 lên 32 không sửa một truy vấn JDBC blocking trong handler; đôi khi còn tăng số lời gọi đồng thời vào dependency đang quá tải. Quyết định tuning cần load test và telemetry.

## 3. Các loại thời gian chờ thường bị nhầm

| Chỉ số | Từ đâu đến đâu? | Giải thích |
| --- | --- | --- |
| **EventLoop scheduling lag** | Deadline task đã lên lịch → callback thực sự bắt đầu | Loop không được chạy đúng hạn |
| **Executor queue wait** | Task được nhận → worker bắt đầu chạy | Backlog ở business pool |
| **Task execution duration** | Task bắt đầu → task hoàn thành | CPU hoặc blocking time của công việc |
| **Business latency** | Request được nhận → xử lý/phản hồi hoàn tất | SLO nghiệp vụ đầu-cuối |
| **Downstream latency** | Bắt đầu gọi API/DB → completion | Dependency có chậm không |
| **Outbound write latency** | Gọi write → Netty write future hoàn tất | Áp lực pipeline/socket |
| **Client ACK latency** | Server gửi dữ liệu → client xác nhận xử lý | Tốc độ tiêu thụ nghiệp vụ phía peer |

Ví dụ: EventLoop lag 2 ms nhưng p99 request 5 giây có thể do database hoặc connection-pool wait. Ngược lại, một EventLoop lag 600 ms dù business response trung bình tốt cho thấy một nhóm Channel có nguy cơ heartbeat timeout. `ChannelFuture` ghi thành công không chứng minh ứng dụng peer đã xử lý bytes; nếu nghiệp vụ cần xác nhận, phải có app-level ACK.

## 4. Quan sát số luồng: JVM, Netty và executor nghiệp vụ

JVM cung cấp `ThreadMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int liveThreads = bean.getThreadCount();
int daemonThreads = bean.getDaemonThreadCount();
int peakThreads = bean.getPeakThreadCount();
long totalStarted = bean.getTotalStartedThreadCount();

// Ghi gauge/counter đúng loại, không in log trong EventLoop mỗi request.
```

**Cách diễn giải:**

- `getThreadCount()` là tổng thread sống của JVM, không phải số Netty worker.
- `getPeakThreadCount()` giúp phát hiện thread count từng bùng lên, nhưng không cho biết hiện có bao nhiêu thread bận.
- `getTotalStartedThreadCount()` có thể tăng kể cả khi số thread đang sống không đổi, cho thấy churn/tạo hủy luồng.
- Thread sống không đồng nghĩa thread sử dụng CPU; có thể đang idle, blocked, waiting hoặc running.

Khi cần điều tra, kết hợp thread dump, profiler, CPU time nếu runtime hỗ trợ, GC pause, CPU throttling và metric per-executor. Đừng tạo thread dump liên tục trong EventLoop; thu thập có kiểm soát từ tooling vận hành.

### 4.1. Số Channel không quyết định số thread

```text
20.000 Channel TCP/WSS
        |
        v
4 EventLoop workers
        |
        +---- worker-0: Channel A, D, G, ...
        +---- worker-1: Channel B, E, H, ...
        +---- worker-2: Channel C, F, I, ...
        +---- worker-3: ...
```

Việc chia Channel tương đối đều về **số lượng** không đảm bảo đều về **chi phí xử lý**. Một Channel phát 10.000 messages/giây có thể nặng hơn hàng nghìn Channel idle. Vì vậy cần cả throughput/CPU theo loại handler và lag theo EventLoop.

## 5. Pending tasks là gì và không phải là gì?

EventLoop phối hợp I/O với các task từ `execute(...)` và các callback/timer từ `schedule(...)`:

```java
channel.eventLoop().execute(() -> refreshSessionState());

channel.eventLoop().schedule(
        () -> checkHeartbeat(),
        5, java.util.concurrent.TimeUnit.SECONDS);
```

Với những EventLoop kế thừa `SingleThreadEventExecutor`, Netty 4.1 cung cấp `pendingTasks()`. Có thể lấy snapshot từ worker group:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.SingleThreadEventExecutor;

public final class QueueSampler {
    private QueueSampler() {}

    public static void sample(EventLoopGroup group) {
        int index = 0;
        for (EventExecutor executor : group) {
            if (executor instanceof SingleThreadEventExecutor) {
                int pending =
                    ((SingleThreadEventExecutor) executor).pendingTasks();
                // Demo: production chuyển thành gauge với loop ID ổn định.
                System.out.println("loop-" + index + ": " + pending);
            }
            index++;
        }
    }
}
```

`System.out.println` trong ví dụ chỉ dành cho CLI/test; không log liên tục trong EventLoop. Exporter nên lấy mẫu nhẹ, theo chu kỳ vừa phải, không tạo một nhãn riêng cho mỗi Channel.

**Giới hạn của chỉ số này:**

1. Không phải số request chưa trả response hay số Channel đang hoạt động.
2. Không nhất thiết gồm toàn bộ scheduled tasks tương lai; cấu trúc queue phụ thuộc implementation.
3. Không đo bytes đang nằm trong kernel socket, Netty outbound buffer, TLS hoặc queue ứng dụng.
4. Không tính một task đang thực thi như một task còn đợi; một handler chạy 500 ms có thể khiến queue gần 0 nhưng lag cao.
5. Là snapshot biến đổi đồng thời với producer/consumer; không nên kiểm tra đẳng thức tuyệt đối tại thời điểm tải cao.

Một anti-pattern là truy cập `Channel.unsafe()` để soi cấu trúc nội bộ vì mục đích metric. Hãy dùng public API và những metric được ứng dụng quản lý trực tiếp.

### 5.1. Những queue khác cần giám sát riêng

```mermaid
flowchart LR
    A["Broker / requests"] --> Q["App mailbox / in-flight"]
    Q --> L["EventLoop task queue"]
    L --> H["Handler / codec"]
    H --> P["Business worker queue"]
    P --> D["Database / API"]
    H --> O["Netty outbound / TLS"]
    O --> S["Socket send buffer"]
```

Nếu worker ngoài liên tục xếp triệu task qua `channel.eventLoop().execute(...)`, queue EventLoop có thể tăng trước khi handler được chạy để kiểm tra quota. Bounded mailbox, demand/credit, hoặc admission **trước điểm schedule** là biện pháp đúng. `channel.isWritable()` phản ánh áp lực outbound chứ không phải số task EventLoop đang chờ.

## 6. Đo EventLoop scheduling lag

Ta xếp lịch một callback nhẹ dự kiến chạy sau một khoảng thời gian cố định. Khi callback bắt đầu, đo chênh lệch giữa thời điểm thực tế và deadline:

```text
scheduledAt = System.nanoTime()
dueAt       = scheduledAt + intervalNanos

Khi callback chạy:
actualAt    = System.nanoTime()
lagNanos    = max(0, actualAt - dueAt)
```

Ví dụ task cần chạy lúc T+100 ms nhưng thực tế chạy tại T+260 ms, lag quan sát được gần 160 ms. Phép đo chịu ảnh hưởng từ handler blocking, CPU-heavy code, GC pause, CPU throttling, task queue và độ phân giải timer. Nó **không tự khẳng định nguyên nhân**; cần đối chiếu CPU, GC và handler duration.

Sử dụng `System.nanoTime()` để đo duration, không dùng `System.currentTimeMillis()` vì wall clock có thể thay đổi. Convert nanoseconds sang seconds/milliseconds thống nhất khi xuất metric. Không lập một timer đo lag cho **mỗi Channel**: một probe nhẹ cho **mỗi EventLoop** thường thích hợp hơn.

### 6.1. Cần đo theo từng loop và cả toàn group

Nếu ba EventLoop có lag 2 ms nhưng một EventLoop lag 500 ms, trung bình toàn group có thể che mất nhóm Channel bị ảnh hưởng. Nên có phân bố lag toàn nhóm và một tín hiệu phát hiện loop nóng như max lag gần nhất hoặc gauge gần nhất theo loop. Nhãn loop nên là ID ổn định có số lượng nhỏ, ví dụ `worker-0`, `worker-1`, không phải request ID hoặc Channel ID.

## 7. Code: probe đo lag bất đồng bộ không chặn EventLoop

Lớp dưới đây sở hữu một timer theo mỗi EventLoop. Nó đặt lịch lần đo kế tiếp sau khi xử lý sample trước đó, nhờ vậy không tạo burst các task “bù lịch” sau một lần pause dài. Callback thu metric phải là thao tác **rất nhẹ**, không làm HTTP request, ghi file hay gọi logger đồng bộ.

```java
import io.netty.channel.EventLoop;

import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.LongConsumer;

public final class EventLoopLagProbe {
    private final EventLoop loop;
    private final long periodNanos;
    private final LongConsumer metric;

    // Chỉ sửa state này trên chính EventLoop.
    private boolean running;
    private ScheduledFuture<?> scheduled;

    public EventLoopLagProbe(
            EventLoop loop, long periodMillis, LongConsumer metric) {
        if (periodMillis <= 0) {
            throw new IllegalArgumentException("periodMillis must be > 0");
        }
        this.loop = Objects.requireNonNull(loop);
        this.metric = Objects.requireNonNull(metric);
        this.periodNanos = TimeUnit.MILLISECONDS.toNanos(periodMillis);
    }

    public void start() {
        onLoop(() -> {
            if (running) return;
            running = true;
            scheduleNext();
        });
    }

    public void stop() {
        onLoop(() -> {
            running = false;
            if (scheduled != null) {
                scheduled.cancel(false);
                scheduled = null;
            }
        });
    }

    private void scheduleNext() {
        if (!running) return;
        long dueAt = System.nanoTime() + periodNanos;

        try {
            scheduled = loop.schedule(() -> {
                if (!running) return;
                long actualAt = System.nanoTime();
                long lag = lagNanos(dueAt, actualAt);

                try {
                    metric.accept(lag);
                } catch (RuntimeException instrumentationFailure) {
                    // Không để lỗi metric ngăn EventLoop chạy tiếp.
                    // Theo dõi exporter/metric failure ở subsystem khác.
                } finally {
                    if (running) scheduleNext();
                }
            }, periodNanos, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException shuttingDown) {
            running = false;
            scheduled = null;
        }
    }

    static long lagNanos(long dueAt, long actualAt) {
        return Math.max(0L, actualAt - dueAt);
    }

    private void onLoop(Runnable action) {
        if (loop.inEventLoop()) {
            action.run();
        } else {
            try {
                loop.execute(action);
            } catch (RejectedExecutionException shuttingDown) {
                // Group đang shutdown; không xếp timer mới.
            }
        }
    }
}
```

**Những giới hạn của probe:**

1. Nó đo **scheduling lag của chính probe**, không đo thời gian từng handler hoặc p99 của request.
2. Nếu EventLoop chặn một lần 700 ms, callback probe chờ qua khoảng đó sẽ ghi lag cao; không nhất thiết có đủ sample cho từng 100 ms bị bỏ lỡ.
3. Độ chính xác phụ thuộc scheduler/timer OS, JVM và container. Cần hiệu chuẩn với baseline thực.
4. Nếu exporter metric chậm mà được gọi đồng bộ từ probe, bản thân phép đo làm EventLoop chậm thêm; phải tách exporter.
5. Khi shutdown, hủy probe trước khi shutdown group. Không có sample trong một khoảng thời gian có thể là exporter/scrape lỗi, không nhất thiết là lag bằng 0.

### 7.1. Gắn một probe cho từng worker EventLoop

```java
import io.netty.channel.EventLoop;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.util.concurrent.EventExecutor;

import java.util.ArrayList;
import java.util.List;

NioEventLoopGroup workers = new NioEventLoopGroup(4);
List<EventLoopLagProbe> probes = new ArrayList<>();

int index = 0;
for (EventExecutor executor : workers) {
    EventLoop loop = (EventLoop) executor;
    final String loopId = "worker-" + index++;

    EventLoopLagProbe probe = new EventLoopLagProbe(
            loop, 100, nanos -> {
                // Hàm do ứng dụng cung cấp, ghi vào histogram đã tạo sẵn.
                recordLagMetric(loopId, nanos);
            });

    probes.add(probe);
    probe.start();
}

// Khi shutdown:
// for (EventLoopLagProbe probe : probes) probe.stop();
// workers.shutdownGracefully();
```

`recordLagMetric` là hàm minh họa do adapter observability của ứng dụng định nghĩa. Có thể dùng Micrometer/OpenTelemetry với histogram hoặc recorder in-memory. Không đăng ký meter mới mỗi tick; giữ số label có giới hạn.

### 7.2. Chu kỳ đo chọn thế nào?

Một probe mỗi 100 ms/loop cho khoảng 10 mẫu/giây/loop khi EventLoop khỏe. Chu kỳ quá thưa có thể bỏ sót đỉnh ngắn, chu kỳ quá dày tạo thêm scheduling và metric overhead. Thử 100–500 ms là một **điểm khởi đầu minh họa**, rồi kiểm tra chi phí thực và yêu cầu SLO. Một hệ thống đòi deadline rất thấp có thể chọn chu kỳ khác, nhưng phải đo độ phân giải timer và overhead của instrumentation.

## 8. Quan sát worker pool: active threads, queue và thời gian chờ

Khi ứng dụng offload JDBC blocking hoặc tính toán nặng, queue nghiệp vụ phải được giới hạn độc lập với Netty EventLoop. Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

// 8 worker threads tối đa; 64 task chờ trong queue.
// AbortPolicy giúp reject thay vì chặn EventLoop khi pool đầy.
```

Các metric có thể lấy từ `ThreadPoolExecutor`:

```java
int threads = businessPool.getPoolSize();
int active = businessPool.getActiveCount();
int queued = businessPool.getQueue().size();
long completed = businessPool.getCompletedTaskCount();
long scheduled = businessPool.getTaskCount();

// Snapshot xấp xỉ vì executor đang được cập nhật đồng thời.
```

| Metric | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `getPoolSize()` | Số thread hiện có | Không phải số thread đang bận |
| `getActiveCount()` | Ước lượng thread đang chạy task | Snapshot biến đổi theo thời gian |
| `getQueue().size()` | Số task đang chờ worker | Không bao gồm task đã bắt đầu chạy |
| `getCompletedTaskCount()` | Tổng task đã hoàn tất | Không đủ để biết latency |
| `getTaskCount()` | Ước lượng số task đã được executor nhận/lên lịch | Không thay thế counter request/reject |

**Cần thêm queue wait và execution time**, vì queue 20 task có thể hoàn toàn bình thường nếu mỗi task mất 1 ms, nhưng nghiêm trọng nếu mỗi task chờ 5 giây.

### 8.1. Wrapper đo queue wait bằng đồng hồ đơn điệu

```java
import java.util.Objects;
import java.util.concurrent.Executor;

public final class TimedExecutor implements Executor {
    public interface Metrics {
        void queueWaitNanos(long elapsed);
        void executeNanos(long elapsed);
    }

    private final Executor delegate;
    private final Metrics metrics;

    public TimedExecutor(Executor delegate, Metrics metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public void execute(Runnable work) {
        long acceptedAt = System.nanoTime();
        delegate.execute(() -> {
            long startedAt = System.nanoTime();
            try {
                metrics.queueWaitNanos(
                        Math.max(0, startedAt - acceptedAt));
                work.run();
            } finally {
                long finishedAt = System.nanoTime();
                metrics.executeNanos(
                        Math.max(0, finishedAt - startedAt));
            }
        });
    }
}
```

Code minh họa measurement; ứng dụng thật phải bảo đảm metric callback không ném lỗi làm thay đổi kết quả task và không làm việc blocking. Nếu delegate `execute()` từ chối trước khi nhận task, cần đếm **rejected tasks** riêng ở caller; task chưa có execution time.

### 8.2. Vì sao queue bounded và reject là dấu hiệu tốt?

Khi pool 8 worker + queue 64 đầy, cách xử lý an toàn thường là từ chối có kiểm soát, áp dụng backpressure hoặc trả response `BUSY` theo protocol. Nếu dùng queue vô hạn, triệu task có thể giữ heap/`ByteBuf` và gây OOM trước khi có cảnh báo rõ. Nếu dùng `CallerRunsPolicy` từ I/O EventLoop, task blocking có thể chạy trực tiếp trên EventLoop làm lag tăng đột biến.

**Không tự động tăng queue lên 100.000** để loại bỏ metric reject. Điều đó thường chỉ chuyển lỗi quá tải thành latency cực lớn và memory pressure. Cần xử lý nguyên nhân ở downstream, rate limit, quota per-client/global và deadline.

## 9. Kết hợp ba tín hiệu để chẩn đoán

| Quan sát | Giả thuyết cần xác minh |
| --- | --- |
| Lag cao, pending tasks tăng liên tục | Task được xếp nhanh hơn EventLoop xử lý hoặc có callback lâu |
| Lag cao, pending tasks gần 0 | Một callback dài, blocking I/O, GC pause, CPU throttling |
| Lag thấp, business pool queue tăng | Backend hoặc worker pool nghẽn; I/O vẫn phản hồi tốt |
| Pool active gần max, queue tăng, reject tăng | Pool đã bão hòa, cần giảm admission/điều tra dependency |
| JVM thread count tăng dù tải không đổi | Tạo pool mới liên tục, thread leak, lifecycle shutdown sai |
| Channel unwritable nhiều nhưng lag thấp | Outbound/backpressure hoặc slow receiver, không nhất thiết nghẽn EventLoop |
| Mọi loop cùng lag đột biến | GC stop-the-world, throttling, CPU contention hoặc task storm đồng loạt |
| Một worker có lag rất cao, worker khác ổn | Hot Channel, CPU-heavy handler hoặc blocking callback cục bộ |
| Business p99 cao nhưng lag/queue đều ổn | Remote API, DB locks, client ACK hoặc network latency |

Ví dụ 1:

```text
10:00:00  Database bắt đầu chậm.
10:00:03  Business pool active = 8/8, queue = 60/64.
10:00:04  Pool rejects tăng.
10:00:05  Business p99 tăng từ 200 ms lên 5 s.
10:00:06  EventLoop lag vẫn dưới 5 ms.
```

Khả năng lớn: nghẽn ở backend/business pool, không phải số I/O thread quá ít. Cần đo DB latency, connection pool wait, retry, và chính sách admission.

Ví dụ 2:

```text
11:00:00  Deploy handler giải nén dữ liệu lớn trên EventLoop.
11:00:02  worker-2 ghi lag 850 ms; các worker khác khoảng 3 ms.
11:00:03  Channel trên worker-2 xuất hiện Ping/Pong timeout.
11:00:04  Reconnect tăng, có thể làm tải tiếp tục dâng.
```

Khả năng lớn: một đường xử lý nặng/không giới hạn trên worker-2. Cần CPU profiler, timing handler và kiểm tra frame/decompression limit; không chỉ tăng số EventLoop.

## 10. Metric nên là gauge, counter hay histogram?

| Tên gợi ý | Kiểu | Nhãn nên dùng | Ý nghĩa |
| --- | --- | --- | --- |
| `jvm_threads_live` | Gauge | instance | JVM thread count hiện tại |
| `netty_eventloop_pending_tasks` | Gauge | role, loop ID cố định | Task đang chờ theo EventLoop |
| `netty_eventloop_lag_seconds` | Histogram | role, optional loop ID | Phân bố scheduling lag |
| `netty_eventloop_lag_threshold_total` | Counter | role, threshold class | Số tick vượt ngưỡng |
| `business_executor_active_threads` | Gauge | pool | Thread đang thực thi |
| `business_executor_queue_depth` | Gauge | pool | Task chờ |
| `business_executor_rejected_total` | Counter | pool, reason | Task bị từ chối |
| `business_executor_queue_wait_seconds` | Histogram | pool, task class | Thời gian chờ worker |
| `business_executor_duration_seconds` | Histogram | pool, task class | Task chạy bao lâu |
| `netty_channels_active` | Gauge | listener | Số Channel active |
| `netty_channels_unwritable` | Gauge | listener | Áp lực outbound |
| `netty_write_completion_seconds` | Histogram | message class | Độ trễ hoàn tất write |
| `jvm_gc_pause_seconds` | Runtime metric | cause | Thời gian JVM pause |
| `container_cpu_throttled_total` | Counter theo nguồn | instance | Thời gian/lần throttling CPU |

Tên này là **gợi ý thiết kế**, không phải Netty tự động cung cấp toàn bộ. Các public API của Netty và JVM được nối vào Micrometer/OpenTelemetry hoặc hệ thống metric trong ứng dụng. Không dùng request ID, Channel ID hay user ID như một label riêng ở mọi sample: cardinality sẽ rất lớn.

### 10.1. Ví dụ với Micrometer

Nếu ứng dụng đã có Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

Timer lagTimer = Timer.builder("netty.eventloop.lag")
        .description("Delay of scheduled EventLoop probe")
        .tag("role", "worker")
        .publishPercentileHistogram()
        .register(registry);

EventLoopLagProbe probe = new EventLoopLagProbe(
        loop, 100,
        nanos -> lagTimer.record(nanos, TimeUnit.NANOSECONDS));

probe.start();
```

`registry` và `loop` do ứng dụng cấp, dependency Micrometer phải có trong project. Recorder được khởi tạo **một lần**, sau đó ghi sample in-memory; không tạo histogram mới mỗi tick. Cách tính p95/p99 và đơn vị xuất ra phụ thuộc registry/backend và cấu hình metric.

### 10.2. Không làm telemetry trở thành nguyên nhân tạo lag

```java
// Anti-pattern: KHÔNG chạy kiểu này trong EventLoop callback.
String json = expensiveSerializeForLog(message);
remoteHttpMetricsClient.sendSynchronously(json);
Thread.sleep(10);
```

Synchronous logs, exporter HTTP hoặc tạo stack trace lớn ở tốc độ cao có thể làm EventLoop lag. Exporter nên chạy bất đồng bộ trên thread riêng và dùng bounded queue; hệ thống giám sát cũng cần sampling/rate limit khi xảy ra lỗi hàng loạt.

## 11. Liên hệ với Channel, TLS và backpressure

Một EventLoop có thể lag thấp nhưng client vẫn đọc response rất chậm. `Channel.isWritable()` cho biết trạng thái writability liên quan đến outbound pending bytes và các cờ khác, **không phải** số pending EventLoop tasks.

```text
EventLoop pendingTasks = 0
Channel isWritable()   = false
```

Điều đó có thể xảy ra khi TCP send buffer không thoát dữ liệu đủ nhanh. Ngược lại:

```text
EventLoop pendingTasks = 1000
Channel isWritable()   = true
```

Có thể callback từ ứng dụng đang xếp hàng nhưng transport chưa bị nghẽn. Vì vậy nên kết hợp `channelWritabilityChanged()`, `WriteBufferWaterMark`, outbound queue bytes, write future latency với event-loop lag.

TLS còn có CPU/buffer và deadline riêng: handshake, mã hóa TLS record và đóng `close_notify` có thể tăng tải. Khi handshake timeouts đồng loạt tăng, hãy xem TLS CPU, EventLoop lag, auth latency và connection storm trước khi đơn giản tăng timeout. Với HTTP/2, stream flow-control có thể hạn chế dữ liệu ngay cả khi Channel TCP còn writable.

## 12. Nguyên nhân thường làm EventLoop lag tăng

### 12.1. Blocking I/O trong pipeline handler

```java
// SAI: chạy SDK database đồng bộ trên I/O EventLoop.
@Override
protected void channelRead0(ChannelHandlerContext ctx, Request request) {
    Result result = jdbcClient.query(request); // Có thể chờ rất lâu.
    ctx.writeAndFlush(result);
}
```

Handler blocking làm các Channel chung EventLoop phải chờ. Thay bằng async client có callback hoặc offload sang bounded executor, không gọi `Future.get()`/`sync()` để đợi worker trên EventLoop. Nếu dependency chậm, metric downstream và worker queue phải phản ánh điều đó; EventLoop lag nên thấp khi offload đúng cách.

### 12.2. CPU-heavy decoder/handler

JSON nesting sâu, regex có catastrophic backtracking, giải nén payload lớn, mã hóa TLS, thao tác mật mã hoặc vòng lặp xử lý một batch quá lớn đều có thể chiếm một callback dài. Giới hạn frame/size/nesting, chia việc thành batch hữu hạn và offload tác vụ CPU phù hợp; dùng CPU profiler và timing handler để xác định vị trí nóng.

### 12.3. Timer và scheduled task storm

Nếu 50.000 Channel đều đặt heartbeat đúng mỗi 30 giây, server có thể nhận một đỉnh callback đồng pha. Cân nhắc jitter, chia lịch hợp lý, gom công việc định kỳ khi phù hợp và chỉ tạo số task cần thiết. Đừng tự đặt timer lag cho từng Channel; một probe nhẹ cho mỗi EventLoop là đủ cho mục tiêu quan sát scheduling health.

### 12.4. Đồng bộ ghi log hoặc exporter

Ghi stack trace liên tục, gọi remote logging HTTP blocking, format JSON lớn trong EventLoop hoặc quét heap khi có lỗi hàng loạt gây thêm lag. Dùng asynchronous logger có queue bounded, sampling và rate limiting; kiểm tra overhead observability khi load test.

### 12.5. GC, CPU throttling và áp lực bộ nhớ

GC pause có thể làm tất cả EventLoop trễ cùng lúc. Khi container bị throttling, timer vẫn trễ ngay cả khi thread không gọi blocking API. Theo dõi GC duration/count, CPU utilization, throttled time, allocation rate, direct-memory pressure và số thread runnable. Không quy mọi lag spike cho lỗi của một handler.

### 12.6. Fan-out và outbound bão hòa

Broadcast tới nhiều nghìn Channel rồi `writeAndFlush()` từng message nhỏ có thể tiêu tốn nhiều callback, codec invocation và write attempts. Batch ở mức phù hợp, kiểm tra `isWritable()`, queue bounded và nhường EventLoop mỗi lượt. Khi peer không đọc, watermark chỉ báo pressure, **không cấm** ứng dụng tiếp tục write vô hạn.

## 13. Đo thời gian handler mà không làm sai kết quả

Ngoài scheduling lag, có thể gắn một handler đo thời gian xử lý đồng bộ của các handler phía sau trong pipeline.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.function.LongConsumer;

public final class InboundTimingHandler
        extends ChannelInboundHandlerAdapter {

    private final LongConsumer recorder;

    public InboundTimingHandler(LongConsumer recorder) {
        this.recorder = recorder;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        long start = System.nanoTime();
        try {
            ctx.fireChannelRead(msg);
        } finally {
            long elapsed = Math.max(0L, System.nanoTime() - start);
            recorder.accept(elapsed); // Chỉ ghi metric nhanh, không blocking.
        }
    }
}
```

**Giới hạn:** phép đo này đo thời gian truyền sự kiện **đồng bộ** qua phần pipeline tiếp theo được gọi ngay trên stack đó. Nếu handler sau dispatch sang executor khác hoặc khởi tạo async request rồi return, nó **không** đo toàn bộ thời gian nghiệp vụ. Để đo request end-to-end phải gắn timestamp/correlation ID từ khi nhận request đến lúc completion theo hợp đồng. Với recorder có thể throw, production cần cách bảo vệ lỗi instrumentation để không biến một event hợp lệ thành lỗi chỉ vì metric thất bại.

### 13.1. Offload đúng cách và đo queue wait

Ví dụ rút gọn một handler có input `ByteBuf`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.ReferenceCountUtil;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadedMessageHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor boundedWorkerPool;

    public OffloadedMessageHandler(Executor boundedWorkerPool) {
        this.boundedWorkerPool = boundedWorkerPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        if (inbound.readableBytes() > 4096) {
            ctx.close();
            return;
        }

        // Snapshot độc lập; SimpleChannelInboundHandler sẽ release inbound.
        byte[] copy = new byte[inbound.readableBytes()];
        inbound.getBytes(inbound.readerIndex(), copy);

        try {
            boundedWorkerPool.execute(() -> {
                // Xử lý nghiệp vụ blocking/CPU trên worker, không trên EventLoop.
                byte[] response = processBusiness(copy);
                try {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive() &&
                                ctx.channel().isWritable()) {
                            ctx.writeAndFlush(
                                    io.netty.buffer.Unpooled.wrappedBuffer(response));
                        } else {
                            ctx.close();
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop đã ngừng nhận task; bỏ response chưa được write.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            ctx.close();
        }
    }

    private static byte[] processBusiness(byte[] request) {
        // Placeholder nghiệp vụ; production phải có error/deadline policy.
        return request;
    }
}
```

Đây là mẫu minh họa ranh giới thread, **chưa phải handler production hoàn chỉnh**: cần xử lý lỗi worker, callback bị hủy, order của response, quota per-channel/global và giới hạn số completion task đang chờ EventLoop. Bản thân `Executor` chỉ đảm bảo queue bounded nếu implementation bên dưới được cấu hình đúng; không nên dùng một queue vô hạn rồi gọi là đã offload an toàn. Nếu một worker trả response lớn, phải thêm response size/budget và backpressure. Handler không gọi `release()` trên inbound vì `SimpleChannelInboundHandler` mặc định auto-release; response `ByteBuf` được chuyển quyền sở hữu cho outbound pipeline khi write.

## 14. Dashboard: từ JVM tới trải nghiệm client

Một dashboard hữu ích thường có bốn nhóm panel:

### 14.1. EventLoop và Channel

- Lag p50, p95, p99 theo boss/worker.
- Max lag gần nhất, pending tasks theo loop.
- Số Channel active, số Channel unwritable và thời gian unwritable.
- Bytes/messages inbound/outbound, connection và handshake rate.

### 14.2. Worker pool và downstream

- Pool size, active threads, queue depth, queue utilization.
- Queue wait p95/p99, task execution p95/p99.
- Rejected tasks/s, backend timeout, DB/HTTP connection-pool wait.
- In-flight request, saturation theo dependency.

### 14.3. JVM và hạ tầng

- Live/peak threads, CPU, CPU throttling.
- Heap/direct memory, pooled allocator, allocation rate.
- GC pause, file descriptors và socket count.
- Event loop probe sample count/liveness, exporter errors.

### 14.4. Đầu-cuối nghiệp vụ

- Request p50/p95/p99 và error rate.
- TLS handshake p95/p99, authentication latency.
- Outbound write completion và application ACK latency.
- Reconnect attempts, các session đã thật sự READY.

Nên vẽ các trục thời gian trên **cùng thang thời gian** để thấy mối liên hệ: ví dụ worker queue tăng trước business p99, hoặc CPU throttle tăng trước các spike lag đồng thời.

### 14.5. Một ví dụ diễn giải dashboard

| Thời điểm | Worker active | Worker queue | EventLoop lag p99 | Business p99 |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 2/8 | 0 | 3 ms | 150 ms |
| 09:05 | 8/8 | 60/64 | 4 ms | 2.500 ms |
| 09:06 | 8/8 | 64/64 | 5 ms | 5.000 ms |
| 09:10 | 3/8 | 3/64 | 3 ms | 250 ms |

Đây là dữ liệu giả lập. Nó gợi ý backend/worker pool đang bão hòa trong khi EventLoop vẫn được scheduling đúng hạn. Tăng I/O threads không phải phản ứng ưu tiên; cần xem dependency, queue wait, retry và admission.

## 15. Đặt cảnh báo và SLO mà không báo động sai

Một số ngưỡng **minh họa**, phải hiệu chỉnh theo baseline và SLO:

| Điều kiện | Hành động được gợi ý |
| --- | --- |
| Worker EventLoop lag p99 > 25 ms liên tục 5 phút | Kiểm tra GC, CPU, callback blocking |
| Max lag > 200 ms lặp nhiều lần trong một phút | Tìm loop nóng/pauses/timer storm |
| Pending tasks liên tục tăng 5 phút | Kiểm tra task producer và khả năng xử lý |
| Business queue > 80% giới hạn 3 phút | Xem backend latency và worker pool saturation |
| Rejects tăng kèm business p99 xấu | Áp dụng overload policy, điều tra downstream |
| Live threads tăng dù tải ổn định | Kiểm tra thread leak/lifecycle của pool |
| Nhiều Channel unwritable và memory pressure | Điều tiết producer, bounded queue và slow receiver |

Không cảnh báo cứng vì **một tick lag cao đơn lẻ** nếu yêu cầu nghiệp vụ cho phép jitter; GC hoặc scheduler có thể tạo spike tạm thời. Với hệ thống real-time có deadline ngắn, cần ngưỡng mạnh hơn. Nên dùng phân vị, tỷ lệ samples vượt ngưỡng, khoảng thời gian kéo dài và service error rate.

**Sampling bias:** Probe mỗi 100 ms không bắt được mọi đoạn blocking ngắn nằm giữa hai tick. p99 của probe **không phải** p99 của mọi callback. Muốn biết handler nào chậm, đo execution duration/traces và dùng profiler khi cần.

## 16. Kiểm thử từ phép tính tới Netty thật

### 16.1. Unit test công thức lag

Hàm `lagNanos()` trong `EventLoopLagProbe` có thể kiểm tra deterministically:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EventLoopLagProbeTest {
    @Test
    void lagIsNonNegativeAndUsesMonotonicDeadline() {
        assertEquals(0L, EventLoopLagProbe.lagNanos(1_000, 900));
        assertEquals(0L, EventLoopLagProbe.lagNanos(1_000, 1_000));
        assertEquals(300L, EventLoopLagProbe.lagNanos(1_000, 1_300));
    }
}
```

Test này chỉ kiểm tra phép toán, không chứng minh timer thật của Netty có độ chính xác nanoseconds. Với timing test, có thể trừu tượng hóa clock và scheduler để inject nguồn thời gian giả.

### 16.2. EmbeddedChannel kiểm thử task scheduling

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ScheduledHandlerTest {
    @Test
    void queuedCallbackRunsWhenPendingTasksAreDrained() {
        AtomicInteger counter = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
                new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelRead(ChannelHandlerContext ctx,
                                            Object msg) {
                        ctx.executor().execute(counter::incrementAndGet);
                        ReferenceCountUtil.release(msg);
                    }
                });

        channel.writeInbound("hello");
        channel.runPendingTasks();
        assertEquals(1, counter.get());
        channel.finishAndReleaseAll();
    }
}
```

`EmbeddedChannel` giúp kiểm tra thứ tự callback, scheduled task và cleanup ở handler, nhưng **không** mô phỏng network throughput, kernel selector, TCP congestion hoặc tình trạng CPU throttle/GC thực. Với số liệu EventLoop lag thật cần integration/load test dùng `NioEventLoopGroup`.

### 16.3. Ma trận kiểm thử quan sát

| Kịch bản | Tác động trong test | Metric kỳ vọng |
| --- | --- | --- |
| Hàng nghìn Channel idle | Tăng kết nối nhưng không gửi data | Thread count ổn định tương đối; lag thấp |
| Burst inbound hợp lệ | Gửi nhiều message cùng thời điểm | Pending tasks/lag có thể tăng rồi hồi phục |
| Downstream chậm | Bounded worker pool có task chờ | Worker active/queue wait tăng; lag EventLoop thấp nếu offload đúng |
| CPU-heavy handler | Tạo tải CPU có giới hạn | Lag tăng trên loop thực thi, handler duration cao |
| GC pause trong test | Tạo allocation pressure có kiểm soát | GC duration và lag có thể tăng cùng lúc |
| Client đọc rất chậm | Tạm ngừng đọc socket của client | Unwritable/write latency tăng, lag có thể thấp |
| Worker pool đầy | Submit vượt thread+queue limit | Rejections tăng, queue không vượt cap |
| Reconnect storm | Nhiều client quay lại sau outage | Accept/TLS lag, retry/reconnect metrics tăng |
| Shutdown | Đóng Channel và EventLoopGroup | Probe dừng, timer và thread lifecycle sạch |

Không dùng `Thread.sleep()` bên trong một I/O handler production để “mô phỏng” mạng chậm. Trong môi trường test cô lập, có thể tạo workload có kiểm soát hoặc giả lập backend chậm trên worker pool, rồi so sánh telemetry với mức tải chuẩn. Khi thử nghiệm, phải có timeout và cleanup để tránh kẹt tiến trình test.

### 16.4. Đo overhead của instrumentation

Chạy cùng workload với/không có lag probe và metric ghi log; so sánh CPU, throughput, business p99, GC và memory. Ví dụ 100 EventLoop × probe mỗi 1 ms có thể tạo số lượng sample và histogram cập nhật lớn. Chu kỳ 100–500 ms chỉ là điểm khởi đầu, không bảo đảm phù hợp tất cả dịch vụ.

## 17. Playbook điều tra khi lag tăng

1. **Xác nhận phạm vi:** một loop, một node hay toàn cụm? Boss hay worker? Có trùng với deploy, spike traffic hoặc GC không?
2. **So queue theo đúng executor:** pending EventLoop tăng hay business pool queue tăng? Có queue ứng dụng/broker ngoài Netty không?
3. **Kiểm tra CPU/GC/throttling:** có pause hoặc runnable threads bị tranh CPU?
4. **Lấy thread dump/profiler có kiểm soát:** stack EventLoop đang chạy parser, JDBC, HTTP blocking call, synchronized lock, disk/log I/O hay vòng lặp fan-out?
5. **Đối chiếu Channel traffic:** hot tenant, hot Channel, message rất lớn, TLS handshake nhiều hay Ping timers đồng pha?
6. **Xem downstream:** DB/API response latency và connection-pool wait có tăng trước lag không?
7. **Xem outbound:** `isWritable()`, queue bytes, write latency và slow receivers.
8. **Giảm áp lực đúng tầng:** offload blocking task, giới hạn concurrency, bounded queue, giảm batch, sửa parser, tách pool hoặc điều chỉnh hạ tầng.
9. **Xác minh sau sửa:** so sánh lag, pending, rejects, business p99, GC, CPU và error rate với baseline.

Tăng số EventLoop thread **không nên là phản xạ đầu tiên**. Nếu root cause là một API blocking, tăng thread có thể che triệu chứng và đẩy nhiều cuộc gọi đồng thời hơn vào backend chậm. Nếu root cause là container CPU throttling, thêm thread còn có thể làm tranh CPU trầm trọng hơn.

## 18. Bài tập vận dụng

**Bài 1 — Số luồng.** Server cấu hình `NioEventLoopGroup(1)` cho boss, `NioEventLoopGroup(8)` cho workers và pool nghiệp vụ 12 thread. Vì sao `ThreadMXBean.getThreadCount()` không nhất thiết bằng 21? Vì sao 50.000 Channel không cần 50.000 thread?

**Bài 2 — Chẩn đoán loop nóng.** Trong 10 phút, worker-3 lag p99 = 400 ms nhưng pending tasks khoảng 0–3; các worker khác dưới 5 ms. Đề xuất bốn giả thuyết và cách kiểm tra từng giả thuyết.

**Bài 3 — Executor queue.** Tạo `ThreadPoolExecutor` có 4 thread, queue 16 và `AbortPolicy`. Đo active threads, queue depth, queue wait và rejects khi chạy 100 yêu cầu. Giải thích nguy cơ dùng `CallerRunsPolicy`.

**Bài 4 — Lag probe.** Thêm counter số tick lag vượt 50 ms và gauge last lag vào `EventLoopLagProbe`, nhưng không tạo meter mới mỗi tick. Viết unit test có clock giả để kiểm tra deadline và cơ chế stop.

**Bài 5 — Slow receiver.** EventLoop pending tasks = 0 nhưng một Channel có `isWritable() == false`. Giải thích hiện tượng và những metric/bounded queue cần có để bảo vệ bộ nhớ.

**Bài 6 — Upstream task flood.** Một broker đẩy 100.000 callback/giây qua `eventLoop.execute(...)`, trong khi handler chỉ xử lý 100/giây. Bạn phải đặt admission ở đâu để EventLoop task queue không tăng vô hạn?

**Bài 7 — Dashboard.** Thiết kế dashboard gồm thread count, pending tasks, EventLoop lag, worker queue, GC, CPU throttling, TLS handshake, Channel unwritable, business p99. Diễn giải một sự cố dựa trên **ít nhất hai metric** có quan hệ thời gian.

### Gợi ý đáp án

- Bài 1: JVM còn GC/JIT/logger/other pools; thread có thể được tạo lazily; một EventLoop multiplex nhiều Channel.
- Bài 2: callback blocking, CPU-heavy parser, thread scheduling, lock contention hoặc GC; xem profiler, thread dump, GC và traffic theo loop.
- Bài 3: `CallerRunsPolicy` có thể chạy task blocking ngay trên EventLoop, gây lag.
- Bài 4: `System.nanoTime()` đo duration; record metric nhẹ, timer ownership rõ ràng và dọn khi shutdown.
- Bài 5: pendingTasks không đo outbound pending bytes; kiểm tra watermark/writability và producer queue.
- Bài 6: đặt quota trước khi schedule task: bounded mailbox, demand hoặc credit upstream.
- Bài 7: nếu worker queue tăng trước p99 trong khi lag thấp, ưu tiên điều tra downstream/business pool.

## 19. Kết luận

Netty phục vụ nhiều Channel bằng số luồng I/O tương đối nhỏ, vì vậy ba tín hiệu **số luồng**, **pending tasks** và **EventLoop scheduling lag** phải được xem cùng nhau. Thread count phản ánh cấu trúc/lifecycle executor; pendingTasks phản ánh một loại backlog theo implementation; lag cho biết khả năng thực thi task đúng hạn.

Một hệ thống quan sát đáng tin cần phân biệt EventLoop queue với queue của worker, broker và outbound; đo lag bằng probe không blocking, giữ telemetry cardinality thấp và xác minh bằng integration test. Kết hợp GC/CPU, Channel writability và business p99 giúp tránh kết luận sai hoặc tăng luồng vô ích.

Điều quan trọng nhất trong vận hành là biến số liệu thành hành động đúng tầng: **không block EventLoop, giới hạn backlog, đo queue wait, xử lý slow clients và bảo vệ các dependency**, thay vì chỉ xem số thread hoặc lượng CPU trung bình.

### Tài liệu tham khảo

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — EventLoopGroup](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html).
- [Netty 4.1 API — SingleThreadEventExecutor](https://netty.io/4.1/api/io/netty/util/concurrent/SingleThreadEventExecutor.html).
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html).
- [Java SE 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()).
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/).
