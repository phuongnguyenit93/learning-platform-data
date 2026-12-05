# corePoolSize, maximumPoolSize và quy tắc nhận tác vụ

## 1. Bài toán: pool nhận task theo thứ tự nào?

`ThreadPoolExecutor` là một implementation quan trọng của `ExecutorService`, được đưa vào từ Java 5. Nó quản lý worker thread, hàng đợi tác vụ và hành vi khi quá tải. Khi cấu hình pool, hai tham số thường được nhắc đến là:

- `corePoolSize`: ngưỡng số worker cốt lõi mà pool cố duy trì theo chính sách mặc định.
- `maximumPoolSize`: giới hạn trên số worker mà pool có thể tạo.

Tuy nhiên, chỉ biết hai con số này chưa đủ để dự đoán số worker được tạo. **Loại hàng đợi (`workQueue`) quyết định bước nhận task tiếp theo sau khi pool đã đạt core size.**

Ví dụ, cấu hình `core = 4` và `max = 16` không có nghĩa pool sẽ lập tức tạo 16 worker. Với queue không giới hạn, task thứ 5 thường được đưa vào queue và pool có thể tiếp tục chỉ dùng 4 worker. Với queue có capacity hữu hạn, pool xếp task chờ trước; khi queue đầy, nó mới thử tăng worker từ core lên maximum.

Bài học tập trung vào thuật toán nhận task của `ThreadPoolExecutor`, quan hệ giữa core, maximum và queue, cách xác định giới hạn công việc đang được giữ, và những tình huống bị từ chối. Đây là kiến thức Java 5 vẫn còn áp dụng trong Java hiện đại; các phần mở rộng về virtual threads được đặt trong bối cảnh để tránh nhầm chúng với platform-thread pool.

## 2. Phân biệt worker, task đang chạy và task đang chờ

Một pool có ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Worker thread | Thread do executor quản lý, có thể đang chạy task hoặc đang rảnh chờ task |
| Active task | Task đang được một worker thực thi tại thời điểm quan sát |
| Queued task | Task đã được nhận vào work queue nhưng chưa được worker lấy ra thực thi |

`corePoolSize` và `maximumPoolSize` nói về **số worker thread**, không phải số task đang chạy và cũng không phải capacity của queue.

Ví dụ `corePoolSize = 4`:

- Có thể có 4 worker, nhưng chỉ 1 worker đang bận và 3 worker đang rảnh.
- Có thể có 4 worker đang bận và 100 task đang chờ trong queue.
- Pool có thể mới được tạo nhưng chưa có worker nào nếu chưa submit task và chưa prestart core threads.

Mặc định, core workers thường được tạo **theo nhu cầu**, khi task được gửi; chúng không nhất thiết tồn tại ngay lúc constructor chạy. Có thể chủ động tạo trước bằng `prestartCoreThread()` hoặc `prestartAllCoreThreads()`.

## 3. Cấu hình ThreadPoolExecutor

Constructor thường dùng:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
```

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                         // corePoolSize
        12,                        // maximumPoolSize
        30,                        // keepAliveTime
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Ý nghĩa:

- Pool tạo worker để chạy task cho đến khi đạt 4 worker core.
- Khi đã có 4 worker, task mới được đưa vào queue nếu queue nhận được.
- Queue có thể giữ tối đa 200 task chờ.
- Khi queue đầy, executor mới thử tạo worker thứ 5, rồi 6... tối đa 12.
- Nếu queue đầy và pool đã có 12 worker, task mới bị từ chối.

Các tham số phải hợp lệ:

- `corePoolSize >= 0`.
- `maximumPoolSize > 0`.
- `maximumPoolSize >= corePoolSize`.
- `keepAliveTime >= 0`; nếu bật timeout cho core worker thì keep-alive phải lớn hơn 0.
- `unit` và `workQueue` không được null.

Constructor đầy đủ còn cho phép cung cấp `ThreadFactory` và `RejectedExecutionHandler` để kiểm soát tạo worker và xử lý task bị từ chối.

## 4. Quy tắc nhận task của execute()

Khi gọi `execute(command)` trong lúc executor đang chạy, logic chính của `ThreadPoolExecutor` có thể diễn đạt như sau:

1. **Nếu số worker hiện tại nhỏ hơn core size:** thử tạo worker mới và giao trực tiếp task cho worker đó.
2. **Nếu đã đạt core size:** thử đưa task vào `workQueue` bằng thao tác không chờ.
3. **Nếu queue không nhận task:** thử tạo worker mới để chạy trực tiếp task, miễn số worker chưa đạt maximum.
4. **Nếu không thể tạo thêm worker:** gọi `RejectedExecutionHandler`.
5. **Nếu executor đã shutdown:** task bị từ chối, dù queue còn chỗ.

Sơ đồ:

```mermaid
flowchart TD
    A["execute(task)"] --> B{"Executor đang RUNNING?"}
    B -->|"Không"| R["Reject task"]
    B -->|"Có"| C{"Worker count < core?"}
    C -->|"Có"| D["Thử tạo worker chạy task"]
    C -->|"Không"| E{"workQueue.offer(task) thành công?"}
    E -->|"Có"| F["Task được queue nhận"]
    E -->|"Không"| G{"Worker count < maximum?"}
    G -->|"Có"| H["Thử tạo worker vượt core"]
    G -->|"Không"| R
    D --> I["Worker xử lý task"]
    H --> I
    F --> J["Worker lấy task từ queue"]
    J --> I
    R --> K["RejectedExecutionHandler"]
```

Đây là thứ tự cốt lõi cần nhớ:

**core → queue → maximum → reject.**

Nó giải thích tại sao một pool có maximum lớn vẫn có thể không tạo thêm worker: nếu queue nhận task, executor không cần bước mở rộng worker.

Trong triển khai thực tế còn có bước kiểm tra lại trạng thái sau khi đưa task vào queue. Nếu shutdown xảy ra đồng thời, executor có thể gỡ task vừa queue và gọi rejection handler. Nếu queue đã nhận task nhưng hiện không còn worker nào, executor cũng cố gắng tạo worker để xử lý queue.

## 5. Ví dụ số: core 2, maximum 4, queue capacity 3

Giả sử:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(3),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Giả sử task chạy lâu để worker chưa rảnh trong lúc ta gửi liên tiếp:

| Lần submit | Số worker trước khi nhận task | Queue trước khi nhận | Hành vi |
|---:|---:|---:|---|
| 1 | 0 | 0 | Tạo worker 1 chạy task 1 |
| 2 | 1 | 0 | Tạo worker 2 chạy task 2 |
| 3 | 2 | 0 | Đã đạt core, queue task 3 |
| 4 | 2 | 1 | Queue task 4 |
| 5 | 2 | 2 | Queue task 5, queue đầy |
| 6 | 2 | 3 | Queue không nhận; tạo worker 3 chạy task 6 |
| 7 | 3 | 3 | Queue vẫn đầy; tạo worker 4 chạy task 7 |
| 8 | 4 | 3 | Queue đầy và đạt maximum; task 8 bị reject |

Trong trạng thái bão hòa này:

- 4 task đang chạy.
- 3 task đang chờ.
- Tổng cộng pool đang giữ 7 task.
- Task thứ 8 không được nhận.

`corePoolSize = 2` không có nghĩa tối đa chỉ chạy hai task; `maximumPoolSize = 4` cho phép mở rộng lên bốn worker khi queue không còn chỗ.

### 5.1. Mô phỏng có kiểm soát bằng CountDownLatch

Có thể giữ worker bận để quan sát quy tắc trên:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class PoolAdmissionDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch release = new CountDownLatch(1);

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(3),
                new ThreadPoolExecutor.AbortPolicy()
        );

        Runnable blockedTask = () -> {
            try {
                release.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            for (int i = 1; i <= 8; i++) {
                try {
                    executor.execute(blockedTask);
                    System.out.printf(
                            "accepted=%d, pool=%d, queue=%d%n",
                            i, executor.getPoolSize(), executor.getQueue().size());
                } catch (RejectedExecutionException ex) {
                    System.out.println("rejected task " + i);
                }
            }
        } finally {
            release.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Các con số quan sát có thể thay đổi tức thời khi worker được tạo và chạy; điều cần xác minh là **sau khi các worker đã bị giữ bận**, hai task đầu dùng core, ba task tiếp theo vào queue, rồi hai task kế tiếp mở rộng pool đến maximum, và task tiếp theo bị từ chối.

## 6. corePoolSize là ngưỡng tạo worker, không phải số task đang chạy

`corePoolSize` thường được hiểu là số worker cốt lõi pool cố giữ lại. Nhưng nó không đồng nghĩa mọi thời điểm đều có đúng từng ấy worker:

- Pool có thể có ít hơn core worker khi chưa nhận đủ task hoặc worker chưa được prestart.
- Worker core có thể đang rảnh, chờ task trong queue.
- Khi `allowCoreThreadTimeOut(true)` được bật, worker core cũng có thể bị thu hồi sau keep-alive.
- Khi worker kết thúc bất thường, pool có thể tạo worker thay thế để duy trì chính sách.

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100)
);

// Mới tạo executor, thường chưa có 4 worker.
System.out.println(executor.getPoolSize());

// Tạo trước tất cả core workers.
int started = executor.prestartAllCoreThreads();
System.out.println("prestarted = " + started);
```

`prestartAllCoreThreads()` hữu ích nếu muốn worker sẵn sàng trước khi request đầu tiên đến, đổi lại pool tiêu thụ tài nguyên sớm hơn.

## 7. maximumPoolSize chỉ phát huy khi queue từ chối nhận task

`maximumPoolSize` là giới hạn worker tối đa mà pool có thể tạo. Nó không phải mục tiêu mà pool luôn cố đạt.

Xét hai cấu hình:

```java
// Cấu hình A: queue không giới hạn
ThreadPoolExecutor a = new ThreadPoolExecutor(
        4, 16, 30, TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);

// Cấu hình B: queue có giới hạn
ThreadPoolExecutor b = new ThreadPoolExecutor(
        4, 16, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Với cấu hình A, `LinkedBlockingQueue` không truyền capacity gần như không giới hạn theo cấu hình. Khi bốn worker core bận, task tiếp theo thường được queue nhận. Vì vậy pool thường không mở rộng tới 16 worker trong điều kiện bình thường.

Với cấu hình B, sau khi queue đầy, thao tác offer thất bại; pool mới thử tạo worker vượt core cho đến 16.

**Nếu muốn maximum có ý nghĩa trong điều kiện quá tải, phải chọn queue có capacity hữu hạn hoặc queue handoff phù hợp.** Tăng maximum mà giữ unbounded queue thường không làm tăng số worker thực tế.

## 8. Ảnh hưởng của từng loại BlockingQueue

### 8.1. Bounded queue

Ví dụ `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)`:

- Queue nhận task cho tới capacity.
- Khi đầy, `offer` trả `false`.
- ThreadPoolExecutor có cơ hội mở rộng worker vượt core.
- Khi đã đạt maximum, task bị reject.

Bounded queue giúp kiểm soát backlog và bộ nhớ, nhưng capacity cần dựa vào kích thước task, latency chờ và throughput.

### 8.2. Unbounded queue

Ví dụ `new LinkedBlockingQueue<>()`:

- Queue thường tiếp tục nhận task.
- Executor không đi tới bước mở rộng worker vượt core.
- `maximumPoolSize` vì thế thường không có tác dụng trong điều kiện bình thường.
- Backlog có thể tích lũy và làm tăng latency hoặc áp lực bộ nhớ.

### 8.3. SynchronousQueue

`SynchronousQueue` không giữ task chờ. Thao tác offer chỉ thành công khi có worker sẵn sàng nhận trực tiếp:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        50,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>()
);
```

Nếu không có worker nhận ngay, offer thất bại và pool thử tạo worker mới tới maximum. Điều này có thể tạo khả năng mở rộng nhanh, nhưng maximum phải hữu hạn và phù hợp với ngân sách tài nguyên.

**Tên BlockingQueue không có nghĩa execute() sẽ gọi put() để chờ queue có chỗ.** ThreadPoolExecutor sử dụng thao tác offer không chờ trong thuật toán nhận task; khi không nhận được, nó mở rộng worker hoặc reject.

## 9. Giới hạn tổng số task được pool giữ

Với queue bounded có capacity `Q` và maximum worker `M`, trong trạng thái hoạt động bình thường, pool có thể giữ xấp xỉ tối đa:

```text
Số task đang chạy tối đa = M
Số task đang chờ tối đa   = Q

Tổng task được giữ ≈ M + Q
```

Ví dụ `maximumPoolSize = 12` và queue capacity `200` cho phép tối đa khoảng 212 task được giữ trong pool: 12 task đang chạy và 200 task chờ. Task tiếp theo bị reject nếu không có task hoàn tất và giải phóng chỗ.

Đây là giới hạn **task được pool nhận và giữ**, không bao gồm:

- Request còn nằm ở tầng HTTP/server trước khi submit.
- Task mà producer giữ trong bộ nhớ nhưng chưa gửi vào executor.
- Công việc được chuyển sang một queue khác.
- Task đã hoàn tất và kết quả đang được lưu trong Future hoặc nơi khác.

Với unbounded queue, không có capacity hữu ích `Q` để tạo một giới hạn backlog tương đương.

## 10. Rejection xảy ra khi nào?

Một task có thể bị từ chối trong hai tình huống chính:

1. Executor đã shutdown hoặc không còn ở trạng thái nhận task.
2. Queue không nhận được task, worker count đã đạt maximum và không thể tạo worker mới.

Các handler phổ biến:

| Handler | Hành vi |
|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` |
| `CallerRunsPolicy` | Nếu executor chưa shutdown, chạy task trên thread gọi submit/execute |
| `DiscardPolicy` | Bỏ task mới mà không báo lỗi |
| `DiscardOldestPolicy` | Bỏ task ở đầu queue rồi thử submit task mới |

Ví dụ chính sách mặc định:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(3),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::process);
} catch (RejectedExecutionException ex) {
    // Ghi nhận quá tải hoặc trả lỗi phù hợp cho caller.
}
```

`CallerRunsPolicy` có thể tạo backpressure vì thread submit phải tự thực thi task, nhưng cần tránh nếu caller là event loop hoặc thread cần phản hồi nhanh. `DiscardPolicy` có thể làm mất task âm thầm, không phù hợp với công việc bắt buộc.

### 10.1. submit() và Future có một rủi ro khi dùng discard

`submit(task)` thường bọc task vào `FutureTask` rồi chuyển nó qua `execute`. Nếu rejection handler âm thầm bỏ task, Future có thể không bao giờ hoàn tất:

- `DiscardPolicy` bỏ FutureTask mà không chạy hoặc cancel nó.
- `CallerRunsPolicy` khi executor đã shutdown không chạy task; FutureTask có thể vẫn ở trạng thái pending.
- Caller gọi `future.get()` có thể chờ vô hạn nếu không đặt timeout và không có cơ chế khác hoàn tất Future.

Vì vậy, với task cần biết chắc được nhận hoặc bị từ chối, `AbortPolicy` thường dễ kiểm soát hơn. Nếu dùng handler tùy chỉnh để discard, hãy **cancel FutureTask bị bỏ** hoặc báo trạng thái từ chối qua một kênh rõ ràng.

## 11. Queue còn chỗ nhưng executor shutdown vẫn có thể reject

Một tình huống race cần hiểu: thread A gọi `execute(task)` trong khi thread B gọi `shutdown()`.

Executor có thể đã đưa task vào queue, sau đó kiểm tra lại trạng thái và phát hiện pool không còn RUNNING. Khi đó nó cố gắng gỡ task vừa thêm ra và gọi rejection handler. Vì thế:

**Queue còn capacity không bảo đảm task chắc chắn được nhận nếu executor đã shutdown.**

Ngoài ra, nếu task đã được queue nhận nhưng worker count bằng 0, executor cố tạo worker để xử lý queue. Nếu không thể tạo worker theo trạng thái hiện tại, task có thể bị từ chối theo logic triển khai.

Ứng dụng nên quản lý lifecycle rõ ràng: ngừng nhận request mới trước khi shutdown executor, và không coi queue capacity là bằng chứng pool còn hoạt động.

## 12. keepAliveTime và worker vượt core

`keepAliveTime` là khoảng thời gian worker vượt core có thể nhàn rỗi trước khi bị thu hồi. Theo mặc định, worker core được giữ lại ngay cả khi rảnh.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Khi tải cao, pool có thể tăng tới 12 worker. Khi tải giảm và worker vượt core không còn task, chúng có thể bị thu hồi sau khoảng keep-alive.

`keepAliveTime` không làm task đang chạy bị dừng sau 30 giây; nó chỉ áp dụng cho worker nhàn rỗi chờ task.

Có thể cho phép worker core cũng timeout:

```java
executor.allowCoreThreadTimeOut(true);
```

Khi bật, core workers có thể bị thu hồi sau keep-alive. Keep-alive phải lớn hơn 0. Điều này phù hợp với pool cần giải phóng tài nguyên khi idle lâu, nhưng có thể làm tăng chi phí tạo worker khi tải quay lại.

## 13. Thay đổi core và maximum khi pool đang chạy

`ThreadPoolExecutor` cho phép thay đổi một số tham số:

```java
executor.setCorePoolSize(6);
executor.setMaximumPoolSize(20);
executor.setKeepAliveTime(45, TimeUnit.SECONDS);
```

Tác động khái quát:

- Tăng core size có thể khiến pool tạo thêm worker để xử lý task đang chờ.
- Giảm core size khiến các worker vượt mức core mới có thể bị thu hồi khi rảnh.
- Tăng maximum cho phép pool mở rộng xa hơn khi queue không nhận task.
- Giảm maximum có thể làm số worker giảm dần khi worker dư trở nên idle.
- Thay đổi keep-alive ảnh hưởng thời gian giữ worker nhàn rỗi.

Các setter phải giữ điều kiện `maximumPoolSize >= corePoolSize`. Nếu muốn đổi capacity của `ArrayBlockingQueue`, không thể đơn giản thay một con số trong queue đã tạo; thường phải tạo executor/queue mới và chuyển giao task theo một kế hoạch lifecycle an toàn.

Không nên thay cấu hình liên tục theo từng request. Cấu hình động cần có ngưỡng, metric và quy tắc điều chỉnh để tránh dao động worker/queue.

## 14. Worker count khác active count

Các API quan sát thường dùng:

```java
int poolSize = executor.getPoolSize();
int activeCount = executor.getActiveCount();
int largestPoolSize = executor.getLargestPoolSize();
long completed = executor.getCompletedTaskCount();
int queued = executor.getQueue().size();
```

Cách đọc:

- `getPoolSize()`: số worker hiện có trong pool.
- `getActiveCount()`: ước lượng số worker đang thực thi task.
- `getLargestPoolSize()`: số worker lớn nhất từng tồn tại đồng thời.
- `getCompletedTaskCount()`: số task đã hoàn tất theo bộ đếm của pool.
- `getQueue().size()`: số task đang chờ trong queue.

Đây là các giá trị quan sát, phần lớn chỉ mang tính ước lượng khi pool đang thay đổi đồng thời. Không dùng chúng như snapshot atomic để ra quyết định đúng/sai tuyệt đối cho nghiệp vụ.

Một pool có `poolSize = 8` và `activeCount = 2` có thể có sáu worker đang idle. Điều này không mâu thuẫn với `corePoolSize = 4` hoặc `maximumPoolSize = 12`.

## 15. Liên hệ với các factory method của Executors

Một số factory method cấu hình sẵn `ThreadPoolExecutor`:

| Factory | Hành vi chính | Điều cần chú ý |
|---|---|---|
| `newFixedThreadPool(n)` | Core và maximum đều bằng `n` | Dùng queue không giới hạn; backlog có thể tăng |
| `newSingleThreadExecutor()` | Một worker tuần tự | Queue không giới hạn; không có backpressure mặc định |
| `newCachedThreadPool()` | Core 0, maximum rất lớn, `SynchronousQueue` | Có thể tạo rất nhiều platform thread khi tải tăng |
| `newWorkStealingPool()` | Dùng `ForkJoinPool` | Không phải ThreadPoolExecutor; semantics worker/queue khác |

Các factory này tiện cho trường hợp đơn giản, nhưng không phải lúc nào cũng cho phép kiểm soát đầy đủ queue capacity và rejection policy. Khi cần giới hạn rõ worker và backlog, khởi tạo `ThreadPoolExecutor` trực tiếp.

## 16. Sizing: chọn core và maximum theo workload

Không có một con số phù hợp cho mọi ứng dụng. Trước khi chọn, cần phân loại workload:

### 16.1. CPU-bound

Tác vụ chủ yếu dùng CPU. Số worker gần số CPU khả dụng thường là điểm khởi đầu để benchmark:

```java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        cpuCount,
        cpuCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(500)
);
```

Tăng worker vượt xa số CPU có thể làm tăng context switching mà không tăng throughput.

### 16.2. I/O-bound

Tác vụ thường chờ database, HTTP hoặc filesystem. Có thể cần nhiều worker hơn số CPU, nhưng phải xét giới hạn connection pool, rate limit và năng lực downstream.

Một ước lượng truyền thống:

```text
N_threads ≈ N_cpu × (1 + W_wait / W_compute)

W_wait: thời gian chờ trung bình
W_compute: thời gian xử lý CPU trung bình
```

Đây chỉ là điểm bắt đầu để thử nghiệm. Nếu tăng worker khiến database hết connection hoặc dịch vụ phụ thuộc quá tải, hiệu năng toàn hệ thống có thể giảm.

### 16.3. Core và maximum nên phản ánh hai mức tải khác nhau

- `corePoolSize` có thể đặt gần mức worker thường xuyên cần để phục vụ tải bình thường.
- `maximumPoolSize` có thể cho phép mở rộng trong burst ngắn.
- Queue capacity quyết định lượng backlog được chấp nhận trước khi mở rộng.
- Rejection policy quyết định hệ thống phản ứng khi vượt khả năng.

Không dùng maximum lớn để che giấu tình trạng producer liên tục nhanh hơn consumer. Khi tải cao kéo dài, cần giảm tốc đầu vào, giới hạn concurrency hoặc tăng năng lực xử lý thực tế.

## 17. ThreadPoolExecutor và virtual threads trong Java hiện đại

`ThreadPoolExecutor` quản lý **platform thread** và số worker bị ràng buộc bởi core/maximum. Java 21 đưa virtual threads thành tính năng chính thức; executor tạo virtual thread cho mỗi task có mô hình khác:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result =
            executor.submit(() -> callRemoteService());

    System.out.println(result.get());
}
```

`newVirtualThreadPerTaskExecutor()` không phải `ThreadPoolExecutor` và không có `corePoolSize`/`maximumPoolSize` để giới hạn số virtual thread. Nó giảm chi phí thread cho nhiều tác vụ blocking, nhưng không làm database, remote API hay bộ nhớ trở nên vô hạn.

Nếu cần giới hạn số lời gọi đồng thời tới một downstream, dùng semaphore, connection pool hoặc rate limiter. Nếu cần giới hạn số task được nhận trước khi tạo thêm công việc, cần admission control ở tầng submit. Đừng áp dụng tư duy “maximum worker count” của platform-thread pool một cách máy móc cho virtual-thread-per-task.

## 18. Quy trình kiểm tra cấu hình trước khi triển khai

1. Ghi rõ core size, maximum size, loại queue và capacity.
2. Tạo workload giữ worker bận để kiểm chứng task được nhận theo thứ tự core → queue → maximum.
3. Gửi vượt quá `maximumPoolSize + queue capacity` để kiểm tra rejection.
4. Đo pool size, active count, queue depth, task wait time và task execution time.
5. Kiểm tra handler khi executor shutdown.
6. Xác minh task bị từ chối không bị mất âm thầm và Future không bị pending vô hạn.
7. Kiểm thử tải burst và tải cao kéo dài.
8. Kiểm thử shutdown, interrupt và task có cleanup.
9. Điều chỉnh core/maximum/capacity theo latency và năng lực downstream, không chỉ theo số CPU.

## 19. Bài thực hành

**Bối cảnh:** Một dịch vụ xử lý báo cáo có tải bình thường 4 tác vụ đồng thời và có thể burst lên cao hơn. Mục tiêu là giữ backlog có giới hạn và trả lỗi rõ khi quá tải.

### Bài A — Dự đoán quy tắc nhận task

Tạo executor với:

- `corePoolSize = 2`
- `maximumPoolSize = 4`
- `ArrayBlockingQueue<>(3)`
- `AbortPolicy`

Giữ task đang chạy bằng `CountDownLatch`. Gửi tám task liên tiếp và dự đoán:

1. Hai task nào chạy ở core?
2. Ba task nào vào queue?
3. Task nào làm pool tăng worker vượt core?
4. Task nào bị reject?
5. Vì sao tổng số task được nhận là 7 trong trạng thái bão hòa?

### Bài B — Thay loại queue

Giữ nguyên core/maximum và thử:

- `LinkedBlockingQueue<>()`.
- `LinkedBlockingQueue<>(3)`.
- `SynchronousQueue<>()`.

Ghi lại số worker, queue size và số task bị từ chối. Giải thích vì sao unbounded queue thường khiến maximum không được sử dụng, còn SynchronousQueue có thể làm pool tăng worker sớm.

### Bài C — Thay core và maximum lúc runtime

1. Bắt đầu với core 2, max 4.
2. Gửi task chờ để pool có worker và queue.
3. Tăng core lên 3, quan sát worker.
4. Tăng maximum lên 6, tạo thêm áp lực để queue đầy.
5. Giảm maximum khi pool đang có nhiều worker; quan sát việc thu hồi worker khi rảnh.

### Bài D — Kiểm tra rejection handler

Thử `AbortPolicy` và `CallerRunsPolicy` khi pool bão hòa. Đo thời gian submit và kiểm tra task chạy trên thread nào. Thử `DiscardPolicy` với `submit` và giải thích nguy cơ Future không hoàn tất.

### Bài E — So sánh với virtual threads

Tạo một virtual-thread-per-task executor, giới hạn 20 lời gọi đồng thời tới dịch vụ giả lập bằng `Semaphore`. Giải thích vì sao semaphore giới hạn tài nguyên downstream nhưng không tự giới hạn số task đã submit đang chờ permit; đề xuất admission control bổ sung.

**Tiêu chí hoàn thành:** giải thích đúng thứ tự nhận task, vai trò queue trong việc mở rộng worker, phân biệt worker với task, tính được giới hạn task được giữ và chọn rejection policy theo nghiệp vụ.

## 20. Ghi nhớ trọng tâm

- `corePoolSize` và `maximumPoolSize` là ngưỡng worker, không phải capacity queue hoặc số task tối đa.
- Thuật toán nhận task khi pool chạy theo thứ tự: **tạo worker tới core → thử queue.offer → tạo worker tới maximum → reject**.
- `maximumPoolSize` chỉ phát huy khi queue không nhận thêm task; unbounded queue thường khiến pool dừng ở core size.
- Bounded queue giúp giới hạn backlog; với capacity `Q` và maximum `M`, pool thường giữ tối đa khoảng `M + Q` task đang chạy và chờ.
- `SynchronousQueue` không lưu task; nếu không có worker nhận trực tiếp, pool thử tạo worker hoặc reject.
- `BlockingQueue` không có nghĩa `execute()` chờ capacity; ThreadPoolExecutor dùng offer không chờ.
- `keepAliveTime` quản lý worker nhàn rỗi; `allowCoreThreadTimeOut` cho phép cả core worker bị thu hồi.
- Rejection handler là một phần hợp đồng quá tải; discard có thể làm task/Future mất hoặc pending nếu không xử lý rõ.
- `shutdown` có thể khiến task bị reject ngay cả khi queue còn chỗ; cần quản lý lifecycle.
- Virtual-thread-per-task không có core/max pool size; giới hạn downstream và admission control theo tài nguyên thực tế.

### Tài liệu tham khảo chuẩn

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html)
- [Java SE API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
