# Giới hạn số tác vụ đang chạy và số tác vụ đang chờ

## 1. Vì sao phải giới hạn tác vụ?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu di chuyển qua đồ thị các nút xử lý. Khi đầu vào của một nút đã sẵn sàng, scheduler có thể tạo một invocation để thực hiện phép tính đó. Nếu nguồn phát dữ liệu nhanh hơn khả năng xử lý, số invocation đang chạy và đang chờ có thể tăng liên tục. Hệ thống khi đó tiêu tốn ngày càng nhiều thread, bộ nhớ, kết nối, socket hoặc tài nguyên bên ngoài.

Ví dụ một dịch vụ nhận 5.000 sự kiện mỗi giây. Mỗi sự kiện tạo một tác vụ gọi API mất trung bình 200 ms. Nếu không giới hạn số tác vụ đang hoạt động, nhiều yêu cầu có thể đồng thời chiếm kết nối, bộ nhớ và worker; khi API chậm hơn, các tác vụ chờ tiếp tục tích lũy. Hệ thống có thể tăng độ trễ, timeout hàng loạt hoặc cạn tài nguyên dù từng tác vụ riêng lẻ vẫn đúng.

Vì vậy, scheduler cần hai giới hạn riêng:

- **Concurrency limit:** số tác vụ được phép thực thi đồng thời.
- **Pending limit:** số tác vụ đã được nhận nhưng đang chờ tài nguyên/worker.

```mermaid
flowchart LR
    I["Nguồn / upstream"] --> A["Admission control"]
    A --> Q["Pending queue\ncapacity = K"]
    Q --> W["Worker pool\nmax concurrency = C"]
    W --> O["Kết quả / downstream"]
    A -->|"quá tải"| R["Reject / backpressure"]
```

Hai giới hạn này giúp hệ thống kiểm soát số lượng công việc đang giữ tài nguyên và lượng công việc đang đợi. Chúng là phần quan trọng của lập lịch trong module **DATAFLOW_PROGRAMMING**, nơi tác vụ được kích hoạt theo luồng dữ liệu và có thể được hiện thực bằng `CompletableFuture` hoặc Reactive Streams.

Sau bài học, bạn có thể:

- Phân biệt running, queued, in-flight và rejected tasks.
- Chọn concurrency limit và pending queue capacity phù hợp.
- Hiểu cách `ThreadPoolExecutor`, `Semaphore`, `CompletableFuture` và Reactive Streams áp dụng giới hạn.
- Ước lượng backlog và thời gian queue đầy khi tốc độ đến vượt tốc độ phục vụ.
- Chọn chính sách khi quá tải: chặn, từ chối, caller-runs, backpressure hoặc lưu bền vững.
- Tránh deadlock, starvation và việc tạo queue lớn che giấu tình trạng quá tải.

## 2. Phân biệt running, queued và in-flight

Một tác vụ trong pipeline có thể đi qua các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Rejected: Không được nhận
    Created --> Queued: Được nhận, chờ worker
    Created --> Running: Có worker ngay
    Queued --> Running: Worker lấy tác vụ
    Running --> Completed: Thành công
    Running --> Failed: Lỗi
    Running --> Cancelled: Bị hủy
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    Rejected --> [*]
```

| Thuật ngữ | Ý nghĩa | Tài nguyên đang chiếm |
|---|---|---|
| **Created** | Tác vụ vừa được tạo ở upstream | Có thể đã giữ payload hoặc metadata |
| **Queued / pending** | Đã được nhận nhưng chưa bắt đầu thực thi | Queue slot, bộ nhớ của task và dữ liệu đính kèm |
| **Running / active** | Worker đang thực thi tác vụ | Worker/thread, stack, CPU hoặc I/O đang dùng |
| **In-flight** | Tác vụ đã được nhận nhưng chưa hoàn tất | Bao gồm running và queued; đôi khi cả tác vụ đang chờ downstream acknowledgment |
| **Completed** | Tác vụ hoàn tất thành công | Không còn chiếm slot thực thi, nhưng kết quả có thể chờ tiêu thụ |
| **Failed / cancelled** | Tác vụ kết thúc lỗi hoặc bị hủy | Cần giải phóng permit, queue slot và tài nguyên đã đặt chỗ |
| **Rejected** | Hệ thống từ chối nhận tác vụ do quá tải hoặc shutdown | Caller phải xử lý kết quả từ chối |

Nếu worker pool có concurrency tối đa \(C\) và pending queue capacity \(K\), số tác vụ được executor giữ đồng thời thường bị giới hạn bởi:

\[
N_{accepted}\le C+K.
\]

Đây là giới hạn cho các task do executor nhận giữ, không nhất thiết bao gồm payload đang nằm ở upstream, task do caller chạy theo `CallerRunsPolicy`, tác vụ nội bộ trong thư viện hoặc dữ liệu đang chờ ở broker. Khi tính ngân sách toàn pipeline, phải xác định rõ **ranh giới đếm**.

### 2.1. Concurrency limit không phải queue limit

Concurrency limit `C=8` nghĩa là tối đa 8 tác vụ đang chạy trong pool tại một thời điểm. Nó không giới hạn số tác vụ chờ nếu queue không giới hạn. Pending limit `K=100` giới hạn 100 tác vụ trong queue, nhưng không quyết định có bao nhiêu worker chạy đồng thời. Cần cấu hình cả hai theo mục tiêu tài nguyên và latency.

Một queue vô hạn có thể khiến hệ thống nhìn bề ngoài vẫn nhận được mọi yêu cầu, nhưng thời gian chờ tăng dần. Khi task giữ payload lớn hoặc kết nối đã mở trước khi được chạy, bộ nhớ và tài nguyên có thể cạn trước khi CPU đạt mức cao.

## 3. Điều gì xảy ra khi không giới hạn?

Giả sử một upstream gửi tác vụ với tốc độ \(\lambda\) task/giây, còn hệ thống hoàn thành \(\mu\) task/giây. Khi tốc độ đến duy trì cao hơn tốc độ phục vụ:

\[
\lambda>\mu\quad\Rightarrow\quad backlog\ tăng.
\]

Nếu tốc độ ổn định và chưa có giới hạn, tốc độ tăng backlog xấp xỉ:

\[
\frac{dQ}{dt}\approx\lambda-\mu.
\]

Ví dụ, upstream gửi 1.500 task/giây, downstream hoàn thành 1.000 task/giây. Backlog tăng khoảng 500 task mỗi giây. Sau 60 giây có thể có khoảng 30.000 task chờ, chưa tính burst hoặc biến động xử lý.

### 3.1. Tác động dây chuyền

- **Độ trễ tăng:** task mới phải chờ các task cũ.
- **Bộ nhớ tăng:** mỗi task giữ closure, payload, context, trace và đối tượng kết quả.
- **Cạn pool hoặc kết nối:** tác vụ có thể giữ connection, file handle hoặc permit trong thời gian dài.
- **Timeout và retry:** timeout làm caller gửi lại; retry tạo thêm tải trong lúc hệ thống đã quá tải.
- **Giảm throughput:** GC, context switching và contention chiếm tài nguyên dành cho công việc thật.
- **Hỏng dây chuyền:** một nút chậm làm queue upstream đầy, sau đó lan áp lực ngược tới nhiều nguồn.

Một queue lớn không làm tăng năng lực xử lý. Nó chỉ cho phép hệ thống giữ thêm công việc chờ trước khi phải thể hiện tình trạng quá tải.

## 4. Thiết kế giới hạn concurrency

Concurrency limit cần dựa vào loại công việc và tài nguyên bị giới hạn.

### 4.1. Công việc CPU-bound

Với tác vụ chủ yếu dùng CPU, số worker chạy song song thường được chọn quanh số lõi CPU khả dụng, sau đó đo hiệu năng thực tế. Tăng worker quá nhiều có thể làm tăng context switching và tranh chấp cache mà không tăng throughput.

### 4.2. Công việc I/O-bound

Với tác vụ chủ yếu chờ mạng hoặc đĩa, số tác vụ đang hoạt động có thể lớn hơn số lõi CPU. Tuy nhiên, concurrency phải bị giới hạn theo connection pool, quota API, file descriptor, bộ nhớ và khả năng chịu tải của dịch vụ đích.

### 4.3. Giới hạn theo tài nguyên cụ thể

Một pipeline có thể có nhiều giới hạn đồng thời:

| Tài nguyên | Ví dụ giới hạn |
|---|---|
| Worker | Tối đa 16 tác vụ chạy trong executor |
| Database connection | Tối đa 8 truy vấn đồng thời |
| External API | Tối đa 20 request in-flight theo quota |
| GPU | Tối đa 2 batch đang chạy |
| Bộ nhớ | Tổng payload đang giữ không vượt ngân sách |
| Tenant | Mỗi tenant tối đa 5 tác vụ active |

Giới hạn tổng thể có thể là giá trị nhỏ nhất trong các ràng buộc liên quan, nhưng nếu một task dùng nhiều loại tài nguyên ở các giai đoạn khác nhau thì cần cấp permit tại đúng ranh giới và giải phóng khi hoàn tất tài nguyên đó. Không giữ database permit trong lúc task chỉ đang chờ một dịch vụ không liên quan.

## 5. Pending queue: giới hạn số tác vụ đang chờ

Queue là nơi giữ tác vụ đã được nhận nhưng chưa có worker. Capacity `K` xác định số task tối đa có thể chờ. Khi queue đầy, executor phải áp dụng một chính sách rõ ràng.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue\n0 ≤ size ≤ K"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker C"]
    P -->|"queue full"| H["Overflow policy"]
```

Capacity nên được tính theo cả số lượng lẫn kích thước dữ liệu. Một queue 1.000 task có thể nhỏ nếu mỗi task chỉ giữ ID, nhưng rất lớn nếu mỗi task giữ payload 5 MB. Khi payload có kích thước biến đổi, có thể cần giới hạn theo byte, weighted semaphore hoặc chỉ giữ tham chiếu/ID và tải dữ liệu sau khi worker sẵn sàng.

### 5.1. Chọn capacity theo ngân sách thời gian chờ

Nếu consumer xử lý ổn định khoảng \(\mu\) task/giây và queue có \(K\) task, thời gian chờ xấp xỉ trong điều kiện không có burst mới là:

\[
W_q\approx\frac{K}{\mu}.
\]

Ví dụ consumer xử lý 500 task/giây. Queue 5.000 task có thể tương ứng khoảng 10 giây chờ khi queue đầy và worker tiếp tục phục vụ đều. Nếu SLA yêu cầu task bắt đầu trong 2 giây, queue 5.000 có thể quá lớn; một giới hạn khoảng 1.000 task là cận thô theo mô hình này.

Đây chỉ là phép ước lượng đơn giản. Thời gian phục vụ thay đổi, task có thời gian xử lý khác nhau, nhiều worker và thứ tự ưu tiên sẽ ảnh hưởng phân bố thời gian chờ. Cần đo percentile latency và oldest-task age trong tải thực.

### 5.2. Queue lớn có thể làm tăng latency

Một queue lớn giúp hấp thụ burst ngắn nhưng cũng cho phép task cũ chờ lâu trước khi hệ thống từ chối tải mới. Nếu task có deadline, một task đã hết hạn vẫn có thể chiếm queue slot và worker. Có thể cần:

- deadline/TTL để loại task đã quá hạn trước khi chạy;
- queue riêng theo mức ưu tiên hoặc loại công việc;
- giới hạn số task mỗi tenant;
- admission control dựa trên queue depth và thời gian chờ dự kiến.

Không nên tăng queue capacity chỉ để giảm số lần rejection nếu nguyên nhân là tốc độ phục vụ thấp hơn tốc độ đến trong thời gian dài.

## 6. Chính sách khi queue đầy

Khi hết slot, hệ thống phải quyết định hành vi tiếp theo. Mỗi chính sách có ngữ nghĩa và tác động khác nhau:

| Chính sách | Hành vi | Khi phù hợp | Rủi ro |
|---|---|---|---|
| **Block / wait** | Caller chờ tới khi có slot | Caller là worker có thể chờ an toàn | Có thể gây deadlock nếu caller đang giữ tài nguyên cần thiết cho consumer |
| **Reject / fail fast** | Từ chối ngay task mới | API cần phản hồi quá tải rõ ràng | Caller cần retry hoặc trả lỗi cho người dùng |
| **Caller runs** | Caller tự chạy task khi executor đầy | Producer có thể chậm lại bằng cách thực thi công việc | Có thể block event loop hoặc thread phục vụ request |
| **Drop newest** | Bỏ task mới đến | Dữ liệu mới có thể bỏ theo hợp đồng | Mất sự kiện mới |
| **Drop oldest** | Bỏ task cũ trong queue | Chỉ cần trạng thái mới nhất | Mất lịch sử và có thể phá thứ tự |
| **Coalesce** | Gộp nhiều task cùng key thành một cập nhật | Telemetry hoặc trạng thái có thể gộp | Không phù hợp với giao dịch cần xử lý từng sự kiện |
| **Spill / durable queue** | Lưu task ra broker hoặc đĩa | Cần giữ dữ liệu qua burst hoặc restart | Tăng latency và cần quản lý retention/replay |

Chọn chính sách dựa trên hợp đồng dữ liệu. Không nên drop giao dịch, lệnh hoặc sự kiện kiểm toán nếu nghiệp vụ yêu cầu xử lý đầy đủ. Với trạng thái cảm biến, gộp nhiều cập nhật thành giá trị mới nhất có thể hợp lý nếu consumer không cần lịch sử từng mẫu.

## 7. Giới hạn bằng `ThreadPoolExecutor` trong Java

`ThreadPoolExecutor` cho phép cấu hình số worker và hàng đợi chờ riêng biệt. Với queue hữu hạn, ta có thể đặt cận cho cả số task đang chạy trong pool và số task đang chờ.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedExecutorDemo {
    public static void main(String[] args) throws InterruptedException {
        int workers = 4;
        int pendingCapacity = 8;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(pendingCapacity),
                new ThreadPoolExecutor.AbortPolicy());

        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();
        AtomicInteger accepted = new AtomicInteger();
        AtomicInteger rejected = new AtomicInteger();

        try {
            for (int id = 1; id <= 40; id++) {
                final int taskId = id;
                try {
                    executor.execute(() -> {
                        int now = active.incrementAndGet();
                        maxActive.accumulateAndGet(now, Math::max);
                        try {
                            // Giả lập một công việc I/O hoặc xử lý ngắn.
                            Thread.sleep(100);
                            System.out.println("Completed task " + taskId);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                        } finally {
                            active.decrementAndGet();
                        }
                    });
                    accepted.incrementAndGet();
                } catch (RejectedExecutionException ex) {
                    rejected.incrementAndGet();
                    System.out.println("Rejected task " + taskId);
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.println("Accepted: " + accepted.get());
        System.out.println("Rejected: " + rejected.get());
        System.out.println("Max active: " + maxActive.get());
        System.out.println("Largest queue capacity: " + pendingCapacity);
    }
}
```

Lưu thành `BoundedExecutorDemo.java`, biên dịch và chạy với JDK 17 trở lên:

```bash
javac BoundedExecutorDemo.java
java BoundedExecutorDemo
```

Trong ví dụ:

- `workers=4` giới hạn tối đa 4 task do executor thực thi đồng thời.
- `ArrayBlockingQueue<>(8)` giới hạn tối đa 8 task đang chờ.
- `AbortPolicy` ném `RejectedExecutionException` khi executor không thể nhận thêm task.
- Số task được executor giữ tại một thời điểm tối đa là 12, nếu tính running và queued.
- Số accepted/rejected cụ thể có thể thay đổi theo tốc độ scheduler và máy chạy; chương trình không giả định luôn reject đúng 28 task.

### 7.1. Quy tắc nhận task của `ThreadPoolExecutor`

Khi nhận task, `ThreadPoolExecutor` thường thực hiện theo thứ tự:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, tạo worker mới để chạy task.
2. Nếu đã đạt core size, thử đưa task vào queue.
3. Nếu queue đầy, tạo thêm worker nếu số worker còn nhỏ hơn `maximumPoolSize`.
4. Nếu không thể tạo thêm worker, áp dụng `RejectedExecutionHandler`.

Với cấu hình ví dụ `corePoolSize = maximumPoolSize = 4`, executor không mở rộng worker vượt quá 4; khi 4 worker bận và queue có đủ 8 task, task mới bị reject. Nếu dùng queue không giới hạn, bước enqueue thường tiếp tục thành công nên `maximumPoolSize` hầu như không có tác dụng mở rộng beyond core size.

### 7.2. Cẩn thận với `CallerRunsPolicy`

`CallerRunsPolicy` thực thi task ngay trên thread gọi `execute()` nếu executor chưa shutdown. Nó tạo một dạng backpressure tự nhiên: producer phải tự làm việc thay vì tiếp tục gửi task. Nhưng nếu caller là event loop, UI thread hoặc thread xử lý request nhạy latency, chính sách này có thể làm chậm toàn bộ luồng đó. Khi executor đã shutdown, handler này không chạy task; task có thể bị bỏ qua theo hành vi của policy. Nếu cần biết chắc task đã được nhận hay chưa, hãy chọn API/policy có kết quả từ chối rõ ràng.

## 8. Giới hạn tổng số task in-flight bằng `Semaphore`

Đôi khi queue và worker pool không phải nơi duy nhất giữ task. Ví dụ pipeline tạo `CompletableFuture` từ nhiều nguồn; task có thể đang chờ API bên ngoài mà không chiếm worker thread. Khi đó, giới hạn số worker không đồng nghĩa giới hạn số request in-flight.

`Semaphore` có thể giới hạn tổng số công việc được nhận ở một ranh giới. Ví dụ sau dùng `tryAcquire()` để từ chối nhanh nếu đã đủ số permit:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public class InFlightLimiter {
    private final Semaphore permits = new Semaphore(20, true);
    private final Executor executor;

    public InFlightLimiter(Executor executor) {
        this.executor = executor;
    }

    public <T> CompletableFuture<T> submit(Supplier<T> operation) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Too many in-flight tasks"));
        }

        try {
            return CompletableFuture.supplyAsync(() -> {
                try {
                    return operation.get();
                } finally {
                    permits.release();
                }
            }, executor);
        } catch (RuntimeException ex) {
            // Ví dụ executor reject đồng bộ trước khi task được chạy.
            permits.release();
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

Ở đây, permit được giữ từ lúc nhận invocation đến khi phép tính hoàn tất, kể cả trong thời gian chờ worker. Nếu executor từ chối ngay khi submit, `catch` giải phóng permit để không rò giới hạn. `finally` giải phóng permit khi task kết thúc bình thường hoặc ném lỗi.

`CompletableFuture.failedFuture` có từ Java 9. Với Java 8 cần tạo future lỗi bằng cách hoàn tất một `CompletableFuture` thủ công. Giới hạn 20 trong ví dụ là giá trị minh họa; thực tế cần lấy từ ngân sách kết nối, dịch vụ đích và latency. Ví dụ tập trung vào hoàn tất thành công/lỗi và rejection của executor; nó chưa cung cấp cơ chế hủy an toàn cho task đang nằm trong queue. `CompletableFuture.cancel()` không bảo đảm gỡ task khỏi executor queue hoặc ngắt công việc đang chạy. Nếu hệ thống cần hủy, phải quản lý việc remove task chưa chạy và giải phóng permit đúng một lần; không giải phóng permit sớm khi công việc vẫn còn thực thi.

### 8.1. Permit phải gắn với đúng vòng đời

Nếu giải phóng permit ngay sau khi tạo `CompletableFuture`, giới hạn chỉ kiểm soát thời điểm submit chứ không kiểm soát thời gian task thực sự đang chờ hoặc chạy. Nếu quên release khi lỗi hoặc cancel, hệ thống dần hết permit dù không còn task hoạt động. Nếu task tạo các tác vụ con, phải quyết định permit áp dụng cho **tác vụ cha**, từng tác vụ con hay tổng công việc; không nên vô tình nhân số permit vượt ngân sách.

## 9. Kết hợp `CompletableFuture` với executor có giới hạn

`CompletableFuture` biểu diễn kết quả bất đồng bộ và quan hệ phụ thuộc. Executor quyết định nơi callback được thực thi và có thể đặt giới hạn worker/queue. Hai thành phần giải quyết hai khía cạnh khác nhau.

```java
ExecutorService cpuPool = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());

CompletableFuture<Result> result = fetchAsync(request)
        .thenApplyAsync(this::parse, cpuPool)
        .thenApplyAsync(this::calculate, cpuPool);
```

Đoạn trên minh họa cách chuyển các bước CPU-bound sang executor riêng. `fetchAsync` có thể dùng executor khác hoặc client I/O bất đồng bộ. Nếu executor CPU đầy, việc submit callback có thể bị từ chối; ứng dụng cần xử lý lỗi đó và không tạo thêm task vô hạn ở upstream.

Một số điểm quan trọng:

- `thenApply` không có hậu tố `Async` có thể chạy trên thread hoàn tất future trước đó hoặc thread gọi nếu future đã hoàn tất. Callback nặng có thể chiếm thread ngoài dự kiến.
- `thenApplyAsync(fn, executor)` đưa callback vào executor chỉ định; queue và rejection policy của executor vẫn có hiệu lực.
- `thenCompose` nối một future tiếp theo, nhưng không tự giới hạn số future đang tồn tại.
- Gọi `join()` hoặc `get()` bên trong worker để chờ một task khác trên cùng pool có thể làm cạn worker và gây thread starvation/deadlock.
- Retry tạo thêm task; phải giới hạn số lần, thêm backoff/jitter và tính tải retry vào concurrency budget.

## 10. Reactive Streams: demand và số phần tử đang in-flight

Reactive Streams dùng `Subscription.request(n)` để subscriber báo số phần tử mà nó sẵn sàng nhận. Publisher không được phát vượt quá demand tích lũy theo hợp đồng. Đây là cơ chế **backpressure** để điều tiết luồng dữ liệu.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(8)
    P-->>S: onNext(item 1..8)
    Note over S: Xử lý các phần tử
    S->>P: request(8)
    P-->>S: onNext(item tiếp theo)
```

Nếu subscriber chỉ gọi `request(1)` sau khi xử lý xong phần tử hiện tại, số phần tử được yêu cầu nhưng chưa hoàn tất có thể giữ ở mức 1. Nếu yêu cầu `request(100)`, subscriber cho phép tối đa 100 phần tử được phát theo demand, nhưng việc xử lý song song cần thêm giới hạn số task đang chạy và queue nội bộ.

### 10.1. Demand không đồng nghĩa concurrency

Demand điều tiết số phần tử publisher được phép phát. Nó không tự quyết định có bao nhiêu thread chạy song song. Một subscriber có thể nhận 32 phần tử rồi xử lý tuần tự; hoặc nhận 32 phần tử và chuyển chúng vào 32 task async. Trong trường hợp thứ hai, cần giới hạn concurrency riêng và chỉ xin thêm demand khi có capacity.

Một nguyên tắc hữu ích:

```text
available = maxInFlight - activeTasks - queuedTasks
request(min(available, prefetchLimit))

when a task completes:
    release its slot
    request more only if downstream still has capacity
```

Các thư viện stream thường có tham số `concurrency` và `prefetch` cho operator như `flatMap` hoặc `merge`; cần hiểu rõ chúng giới hạn số inner publisher, số phần tử được buffer hay số callback đang chạy. Không nên suy ra chỉ từ tên tham số.

## 11. Tính concurrency và queue capacity từ tải

Một cách ước lượng ban đầu là dùng tốc độ đến, thời gian xử lý và số worker. Giả sử mỗi worker hoàn thành trung bình một task trong \(S\) giây, với \(C\) worker đồng nhất, năng lực phục vụ lý tưởng xấp xỉ:

\[
\mu\approx\frac{C}{S}\quad\text{task/giây}.
\]

Để hệ thống ổn định trong thời gian dài, tốc độ đến \(\lambda\) cần thấp hơn năng lực phục vụ:

\[
\lambda<\mu.
\]

Ví dụ mỗi task chiếm worker trung bình 0,1 giây, 8 worker có năng lực lý tưởng khoảng 80 task/giây. Nếu nguồn gửi 100 task/giây trong thời gian dài, queue sẽ tăng dù capacity ban đầu lớn đến đâu.

Đây là ước lượng thô: task có thời gian xử lý phân bố rộng, worker tranh chấp CPU, external service có quota và queueing overhead làm throughput thực tế thấp hơn. Nên đo service time theo percentile và tải thực tế.

### 11.1. Little's Law

Với hệ thống ổn định, định luật Little liên hệ số lượng trung bình, throughput và thời gian lưu lại:

\[
L=\lambda W,
\]

trong đó `L` là số task trung bình trong hệ thống, `λ` là throughput trung bình và `W` là thời gian trung bình từ lúc vào tới lúc ra khỏi ranh giới đo. Nếu hệ thống xử lý 200 task/giây và mỗi task ở trong hệ thống trung bình 0,5 giây, số task trung bình trong hệ thống là khoảng 100.

Little's Law mô tả **trung bình trong trạng thái ổn định**, không cho biết queue capacity tối đa hoặc percentile latency. Nó không chứng minh hệ thống ổn định nếu tốc độ đến lâu dài vượt năng lực phục vụ.

### 11.2. Capacity theo latency budget

Nếu muốn thời gian chờ queue không vượt quá ngân sách \(W_q\), có thể dùng xấp xỉ:

\[
K\lesssim\mu W_q.
\]

Ví dụ năng lực phục vụ khoảng 80 task/giây và mục tiêu chờ queue tối đa 2 giây, capacity ước lượng không nên vượt khoảng 160 task nếu muốn tránh tạo hàng chờ dài hơn ngân sách. Cần thêm kiểm thử burst và task dài/ngắn khác nhau; đây không phải bảo đảm latency cứng.

## 12. Giới hạn theo tenant, loại tác vụ và fairness

Một queue chung có thể bị một tenant hoặc loại công việc chiếm hết. Dù tổng concurrency bị giới hạn, các yêu cầu khác vẫn có thể chờ quá lâu. Có thể dùng quota riêng:

| Cơ chế | Mục đích |
|---|---|
| Per-tenant concurrency | Mỗi tenant chỉ chiếm tối đa một số worker/permit |
| Weighted fair queue | Chia worker theo trọng số hoặc quota |
| Bulkhead | Cô lập pool cho các dịch vụ/loại tác vụ khác nhau |
| Priority queue | Cho tác vụ khẩn cấp chạy trước |
| Deadline-aware scheduling | Bỏ hoặc ưu tiên tác vụ theo deadline |
| Rate limiter | Giới hạn số lần submit theo đơn vị thời gian |

Priority cần được thiết kế kèm fairness. Nếu task ưu tiên cao liên tục đến, task ưu tiên thấp có thể starvation. Có thể dùng aging để tăng dần ưu tiên theo thời gian chờ, hoặc dành một phần capacity cho từng nhóm.

Bulkhead giúp một dịch vụ chậm không chiếm hết worker phục vụ các dịch vụ khác. Tuy nhiên, quá nhiều pool nhỏ làm phân mảnh worker và có thể khiến tài nguyên nhàn rỗi ở pool này trong khi pool khác quá tải. Chọn ranh giới pool theo dependency và failure domain.

## 13. Hủy tác vụ, deadline và retry

Giới hạn queue chỉ hiệu quả nếu task không còn hữu ích được loại bỏ đúng cách. Một request có deadline 2 giây nhưng đã chờ queue 5 giây không nên chiếm worker để thực hiện nếu kết quả chắc chắn không còn giá trị.

Khi task hết hạn hoặc bị hủy:

- Nếu task còn trong queue, dùng cơ chế của scheduler để loại khỏi queue nếu có thể, rồi giải phóng permit đúng một lần. Chỉ gọi `CompletableFuture.cancel()` không đồng nghĩa task đã được lấy khỏi executor queue.
- Nếu task đang chạy, dùng cơ chế cancellation hợp tác; interrupt không tự dừng mọi I/O hoặc thư viện.
- Nếu task đã tạo tác vụ con, truyền cancellation/deadline xuống các bước phụ thuộc.
- Nếu task đã ghi side effect, xác định có cần bù trừ hoặc idempotency key không.

Retry cần backoff và giới hạn số lần. Retry ngay lập tức khi dịch vụ đích đang quá tải có thể làm tăng \(\lambda\), khiến backlog tăng nhanh hơn. Nên phân biệt lỗi tạm thời (timeout mạng, 503) với lỗi dữ liệu xác định (schema sai, validation thất bại) không có ích khi retry.

## 14. Kiểm thử và quan sát giới hạn tác vụ

Các chỉ số cần theo dõi:

| Chỉ số | Điều cần phát hiện |
|---|---|
| Active workers | Đạt concurrency limit trong bao lâu |
| Queue depth / queue bytes | Backlog có tăng liên tục hoặc chạm capacity không |
| Rejected task count | Admission control đang từ chối bao nhiêu việc |
| Queue wait time | Task phải đợi bao lâu trước khi chạy |
| Execution time | Worker thực hiện mất bao lâu |
| In-flight count | Tổng task đã nhận nhưng chưa hoàn tất |
| Timeout/cancel/retry count | Task không còn hữu ích hoặc bị thử lại |
| Per-tenant usage | Có một nguồn chiếm phần lớn capacity không |

Kiểm thử nên bao gồm:

1. **Tải dưới ngưỡng:** queue không tăng lâu dài, task hoàn tất trong SLA.
2. **Burst ngắn:** queue hấp thụ burst nhưng trở về mức bình thường sau đó.
3. **Tải vượt năng lực:** queue không vượt capacity; hệ thống từ chối hoặc backpressure theo hợp đồng.
4. **Consumer chậm/dừng:** không tạo backlog vô hạn hoặc cạn bộ nhớ.
5. **Task lỗi và bị hủy:** permit/slot được giải phóng chính xác.
6. **Retry storm:** retry không làm quá tải tăng theo cấp số nhân.
7. **Tenant nóng:** tenant khác vẫn có tiến triển theo chính sách fairness.
8. **Shutdown:** task đang chờ được hoàn tất, hủy hoặc trả lỗi theo chính sách rõ ràng.

Một invariant hữu ích cho executor có bounded queue và không dùng `CallerRunsPolicy` là:

\[
active\le C,\qquad queued\le K,\qquad accepted\le C+K.
\]

Với giới hạn in-flight dùng semaphore, kiểm tra thêm `permitsInUse ≤ limit` trên mọi đường thành công, lỗi, rejection và cancellation. Test cần chạy đồng thời để bắt lỗi race condition khi hai task hoàn tất và giải phóng permit cùng lúc.

## 15. Bài tập tự thực hành

**Bài 1 — Tính năng lực phục vụ.** Một worker xử lý trung bình một tác vụ trong 80 ms. Nếu có 10 worker, năng lực phục vụ lý tưởng là bao nhiêu task/giây? Nguồn phát 150 task/giây có ổn định lâu dài không?

**Bài 2 — Tính thời gian đầy queue.** Queue đang có 100 task, capacity 1.000. Tốc độ đến là 600 task/giây, tốc độ xử lý là 450 task/giây. Bỏ qua burst và biến động, còn bao lâu queue đầy?

**Bài 3 — Chọn chính sách overflow.** Một hệ thống xử lý lệnh thanh toán và một hệ thống thu thập telemetry chỉ cần trạng thái mới nhất. Với mỗi hệ thống, hãy chọn giữa reject, backpressure, spill, drop oldest và coalesce; giải thích rủi ro nghiệp vụ.

**Bài 4 — Phân biệt demand và concurrency.** Subscriber gọi `request(50)` rồi chuyển mọi phần tử vào executor có 4 worker và queue 100. Điều gì được giới hạn bởi demand? Điều gì được giới hạn bởi executor? Có thể có bao nhiêu task chờ trong executor theo cấu hình đó?

**Bài 5 — Phân tích `CallerRunsPolicy`.** Executor có 4 worker và queue đầy. Caller là một event-loop thread đang phục vụ nhiều connection. Vì sao dùng `CallerRunsPolicy` có thể gây vấn đề dù nó làm chậm producer?

**Bài 6 — Permit lifecycle.** Một hàm dùng semaphore acquire permit rồi gọi `CompletableFuture.supplyAsync`. Hãy nêu hai đường phải release permit: task được nhận và chạy; executor reject trước khi task chạy. Điều gì xảy ra nếu chỉ release trong `finally` bên trong supplier?

### Gợi ý đáp án

- **Bài 1:** Một worker có năng lực lý tưởng `1 / 0,08 = 12,5` task/giây. Mười worker khoảng 125 task/giây. Nguồn 150 task/giây cao hơn năng lực nên backlog tăng lâu dài.
- **Bài 2:** Tốc độ tăng backlog `600 - 450 = 150` task/giây. Còn 900 slot; queue đầy sau khoảng `900 / 150 = 6 giây`.
- **Bài 3:** Thanh toán cần bảo toàn: ưu tiên backpressure, reject có kiểm soát hoặc spill bền vững; drop/coalesce có thể làm mất lệnh. Telemetry trạng thái mới nhất có thể coalesce/drop oldest nếu không cần lịch sử, nhưng phải công bố ngữ nghĩa mất mẫu.
- **Bài 4:** `request(50)` cho phép publisher phát tối đa 50 phần tử bổ sung theo demand chưa được tiêu thụ. Executor giới hạn 4 task đang chạy và queue tối đa 100 task chờ; trong tình huống này 50 task từ demand có thể nằm ở executor, tối đa 4 running và tối đa 46 queued nếu tất cả đã được submit, chưa tính các task khác.
- **Bài 5:** Khi đầy, event loop tự chạy tác vụ có thể block trên I/O hoặc CPU lâu, làm chậm xử lý tất cả connection khác trên cùng event loop. Caller-runs chỉ phù hợp khi caller có thể thực thi công việc đồng bộ an toàn.
- **Bài 6:** Nếu task chạy, release trong `finally` của supplier khi kết thúc. Nếu `supplyAsync` ném rejection đồng bộ trước khi supplier chạy, phải release trong `catch` ở nơi submit. Nếu chỉ release trong supplier, permit bị rò khi executor reject.

## 16. Tổng kết

Giới hạn số tác vụ đang chạy và số tác vụ đang chờ là hai cơ chế riêng: **concurrency limit** bảo vệ worker và tài nguyên downstream; **pending limit** giới hạn backlog và thời gian chờ. Một executor có `C` worker và queue capacity `K` thường chỉ nhận giữ tối đa `C+K` task, còn giới hạn in-flight bằng semaphore hoặc demand có thể kiểm soát cả công việc đang chờ I/O.

Trong **DATAFLOW_PROGRAMMING**, scheduler cần admission control rõ ràng, queue hữu hạn, chính sách overflow phù hợp với ý nghĩa dữ liệu và quan sát queue wait/active/in-flight/rejection. `CompletableFuture` không tự giới hạn số future, còn Reactive Streams demand không tự bảo đảm concurrency của callback. Hãy kết hợp các giới hạn tại đúng ranh giới tài nguyên, giải phóng slot trên mọi đường hoàn tất và kiểm thử khi tải vượt năng lực để pipeline giữ được tính ổn định.
