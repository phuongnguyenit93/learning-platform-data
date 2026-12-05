# Vai trò của workQueue trong quyết định tạo luồng

## 1. Vì sao hàng đợi quyết định quy mô pool?

`ThreadPoolExecutor` quản lý một nhóm worker thread để thực thi các tác vụ `Runnable`. Khi nhận một tác vụ mới, executor phải quyết định: tạo worker mới, đưa tác vụ vào hàng đợi chờ hay từ chối tác vụ. Quyết định này không chỉ phụ thuộc `corePoolSize` và `maximumPoolSize`; **`workQueue` là một phần trực tiếp của thuật toán điều phối**.

Một điểm dễ hiểu nhầm là nghĩ rằng khi tất cả core worker đang bận, `ThreadPoolExecutor` sẽ lập tức tạo thêm worker cho đến `maximumPoolSize`. Thực tế, thứ tự mặc định là:

1. Tạo worker mới nếu số worker hiện tại còn thấp hơn `corePoolSize`.
2. Nếu đã đạt core size, thử đưa tác vụ vào `workQueue`.
3. Chỉ khi không thể xếp hàng, executor mới thử tạo worker vượt core size nhưng không quá maximum size.
4. Nếu vẫn không thể nhận tác vụ, executor gọi `RejectedExecutionHandler`.

Vì vậy, **loại queue và sức chứa queue quyết định khi nào pool bắt đầu tăng worker vượt core size**. Một queue không giới hạn thường khiến pool không cần tăng đến maximum size; queue có giới hạn cho phép pool mở rộng khi hàng đợi đầy; `SynchronousQueue` chuyển tác vụ trực tiếp cho worker và thúc đẩy tạo worker khi không có worker nhận ngay.

`ThreadPoolExecutor`, `BlockingQueue` và các queue tiêu chuẩn vẫn là API nền tảng trong Java hiện đại. Bài này tập trung vào cách chúng phối hợp để kiểm soát concurrency, độ trễ, bộ nhớ và backpressure.

Sau bài học, bạn có thể:

- Mô tả đúng trình tự `corePoolSize → workQueue → maximumPoolSize → rejection`.
- Phân biệt queue không giới hạn, queue có giới hạn và handoff không lưu trữ.
- Dự đoán số worker và số tác vụ chờ trong các cấu hình thường gặp.
- Chọn `LinkedBlockingQueue`, `ArrayBlockingQueue` hoặc `SynchronousQueue` theo workload.
- Thiết kế rejection policy, theo dõi queue và tránh để hàng đợi tăng vô hạn.

## 2. ThreadPoolExecutor gồm những thành phần nào?

Constructor phổ biến có dạng:

```java
ThreadPoolExecutor(
        int corePoolSize,
        int maximumPoolSize,
        long keepAliveTime,
        TimeUnit unit,
        BlockingQueue<Runnable> workQueue,
        ThreadFactory threadFactory,
        RejectedExecutionHandler handler)
```

| Thành phần | Vai trò |
| --- | --- |
| `corePoolSize` | Số worker lõi mà pool cố duy trì theo chính sách mặc định |
| `maximumPoolSize` | Giới hạn số worker tối đa được phép tạo |
| `keepAliveTime` | Thời gian worker vượt core size có thể rảnh trước khi bị loại bỏ |
| `workQueue` | Nơi giữ các tác vụ chờ khi executor đã đạt core size |
| `threadFactory` | Cách tạo worker thread |
| `RejectedExecutionHandler` | Cách xử lý khi executor không nhận thêm được tác vụ |

Trong cấu hình mặc định, worker lõi không bị loại bỏ chỉ vì nhàn rỗi; `keepAliveTime` áp dụng cho worker vượt core size. Có thể gọi `allowCoreThreadTimeOut(true)` để cho phép worker lõi cũng hết hạn khi nhàn rỗi, nếu chính sách ứng dụng phù hợp.

`workQueue` có kiểu `BlockingQueue<Runnable>` vì executor lưu các tác vụ sẽ được worker lấy ra thực thi. `execute(Runnable)` không chờ caller cho đến khi có chỗ trống trong queue; thuật toán dùng thao tác `offer` để thử xếp hàng và sau đó quyết định mở rộng pool hoặc từ chối.

## 3. Thuật toán execute: core, queue, maximum, reject

Khi gọi `execute(command)`, có thể hình dung thuật toán chính như sau:

```text
Tác vụ mới
   |
   v
Số worker < corePoolSize?
   | Có                         | Không
   v                            v
Tạo worker chạy task       Executor đang RUNNING
                              và queue.offer(task) thành công?
                                  | Có              | Không
                                  v                 v
                         Đưa task vào queue     Tạo worker mới
                         kiểm tra lại trạng thái nếu worker < maximum?
                         và bảo đảm có worker       | Có       | Không
                                  |                 v          v
                                  v             Worker chạy   Reject
                              Worker lấy task       task
                              từ queue
```

Đây là sơ đồ rút gọn; implementation còn kiểm tra trạng thái shutdown và số worker sau khi đưa tác vụ vào queue để xử lý các race condition.

### 3.1. Diễn giải từng bước

**Bước 1 — tạo worker đến core size.** Nếu số worker đang chạy nhỏ hơn `corePoolSize`, executor thử tạo worker mới với tác vụ vừa nhận làm tác vụ đầu tiên.

**Bước 2 — thử queue trước.** Khi số worker đã đạt core size, executor kiểm tra trạng thái còn hoạt động rồi gọi `workQueue.offer(command)`. Nếu offer thành công, tác vụ được xếp hàng và worker hiện có sẽ lấy ra xử lý khi rảnh.

**Bước 3 — kiểm tra lại trạng thái.** Sau khi queue nhận tác vụ, executor kiểm tra lại trạng thái chạy. Nếu executor đã shutdown trong khoảng thời gian đó và có thể gỡ tác vụ vừa thêm ra khỏi queue, nó từ chối tác vụ. Nếu không còn worker nào, executor thử tạo worker để tránh queue có việc nhưng không có ai xử lý.

**Bước 4 — chỉ mở rộng khi queue không nhận.** Nếu queue không nhận tác vụ, executor thử tạo worker mới với giới hạn `maximumPoolSize`. Nếu không thể tạo thêm worker, tác vụ bị từ chối.

Vì thế, trong cấu hình có queue nhận được tác vụ, executor thường **xếp hàng trước khi tăng số worker vượt core size**. Đây là hành vi cốt lõi cần hiểu khi chọn queue.

### 3.2. Pseudocode rút gọn

```java
if (workerCount < corePoolSize) {
    if (addWorker(command, true)) {
        return;
    }
}

if (isRunning() && workQueue.offer(command)) {
    // Recheck trạng thái sau khi enqueue.
    if (!isRunning() && remove(command)) {
        reject(command);
    } else if (workerCount == 0) {
        addWorker(null, false);
    }
} else if (!addWorker(command, false)) {
    reject(command);
}
```

Đây là pseudocode mô tả logic điều phối, không phải mã thay thế implementation của JDK. Các hàm nội bộ như `addWorker`, `remove` và `reject` được dùng để giải thích các nhánh quyết định.

## 4. Ví dụ số: core = 2, max = 5, queue capacity = 3

Giả sử cấu hình:

- `corePoolSize = 2`.
- `maximumPoolSize = 5`.
- `workQueue` có sức chứa 3.
- Cả worker hiện tại đều đang bận khi các tác vụ tiếp theo được gửi.

Khi gửi liên tiếp tác vụ:

| Tác vụ gửi | Số worker trước khi nhận | Queue trước khi nhận | Hành động |
| --- | ---: | ---: | --- |
| T1 | 0 | 0/3 | Tạo worker 1 (đến core) |
| T2 | 1 | 0/3 | Tạo worker 2 (đến core) |
| T3 | 2 | 0/3 | Queue nhận T3 |
| T4 | 2 | 1/3 | Queue nhận T4 |
| T5 | 2 | 2/3 | Queue nhận T5 |
| T6 | 2 | 3/3 | Queue đầy, tạo worker 3 |
| T7 | 3 | 3/3 | Queue đầy, tạo worker 4 |
| T8 | 4 | 3/3 | Queue đầy, tạo worker 5 |
| T9 | 5 | 3/3 | Đạt max, queue đầy: reject |

`T6`, `T7`, `T8` không được queue nhận nên trở thành tác vụ đầu tiên của các worker mới. `T9` không thể vào queue và cũng không thể tạo worker thứ sáu, vì vậy đi qua rejection handler.

Số liệu trên là tình huống minh họa khi worker bận và không lấy task khỏi queue trong lúc gửi. Trong hệ thống thật, worker có thể hoàn tất hoặc lấy task đồng thời; vì thế ranh giới chính xác thay đổi theo thời điểm.

<text></text>

## 5. Queue không giới hạn: vì sao maximumPoolSize thường không phát huy tác dụng?

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        20,
        60,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>());
```

`LinkedBlockingQueue` không truyền capacity có dung lượng mặc định rất lớn (giới hạn gần `Integer.MAX_VALUE`), thường được xem là queue không giới hạn trong thiết kế ứng dụng.

Khi đã có 4 worker:

1. Tác vụ mới thử vào queue.
2. Queue gần như luôn có thể nhận tác vụ.
3. Nhánh tạo worker vượt core size hầu như không được kích hoạt.
4. Pool thường hoạt động với tối đa 4 worker, dù `maximumPoolSize` được đặt là 20.

Điều này không có nghĩa executor đã giới hạn tổng công việc ở mức an toàn. Khi producer gửi nhanh hơn consumer xử lý, queue tích lũy ngày càng nhiều task, tăng bộ nhớ và độ trễ. Tác vụ có thể chờ rất lâu trước khi được thực thi.

**Dùng queue không giới hạn khi** lượng tác vụ chờ được kiểm soát ở nơi khác, tốc độ đầu vào ổn định và chấp nhận độ trễ tăng theo backlog. Không dựa vào `maximumPoolSize` để bảo vệ hệ thống trong cấu hình này.

## 6. Queue có giới hạn: cho phép pool mở rộng khi queue đầy

`ArrayBlockingQueue` có sức chứa cố định:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200));
```

Khi có 4 worker:

- Tác vụ mới được queue nếu còn chỗ.
- Khi 200 vị trí đã đầy, lần offer tiếp theo thất bại.
- Executor thử tạo worker thứ 5, rồi tiếp tục tăng đến tối đa 12 nếu queue vẫn đầy.
- Khi đã có 12 worker và queue vẫn đầy, tác vụ tiếp theo bị từ chối.

Như vậy, queue bounded tạo ra hai vùng chịu tải: **worker đang xử lý** và **tác vụ đang chờ**. Cả hai đều có giới hạn rõ ràng.

### 6.1. Chọn capacity có cơ sở

Queue lớn không phải lúc nào cũng tốt. Capacity cần cân nhắc:

- Mức burst đầu vào mà hệ thống có thể chấp nhận.
- Thời gian xử lý trung bình và độ biến động của task.
- Giới hạn bộ nhớ cho mỗi task và dữ liệu task giữ tham chiếu.
- Độ trễ tối đa mà người dùng/nghiệp vụ chấp nhận.
- Khả năng downstream như database, HTTP service hoặc filesystem.

Một queue quá nhỏ có thể khiến rejection xảy ra thường xuyên; queue quá lớn có thể che giấu tình trạng quá tải và làm task hết hạn trước khi được xử lý. Nên đo độ sâu queue, thời gian chờ và tỷ lệ reject trong tải thực tế.

### 6.2. ArrayBlockingQueue và LinkedBlockingQueue có capacity

`ArrayBlockingQueue` là queue FIFO có backing array với dung lượng cố định. Nó có thể được tạo với tùy chọn fairness cho các luồng chờ thao tác queue; fairness có thể giảm throughput và không phải cam kết thứ tự hoàn tất tác vụ trong executor.

`LinkedBlockingQueue(capacity)` dùng cấu trúc node liên kết và cho phép cấu hình giới hạn. Hai queue đều hỗ trợ FIFO, nhưng đặc điểm cấp phát bộ nhớ, chi phí đồng bộ và hành vi hiệu năng khác nhau. Không chọn chỉ theo tên; benchmark bằng kích thước task và tải thực tế.

## 7. SynchronousQueue: không lưu tác vụ chờ

`SynchronousQueue` có sức chứa bằng 0 theo nghĩa không giữ phần tử để tiêu thụ sau. Mỗi lần offer cần có một luồng nhận tương ứng; nếu không có worker nhận ngay, `offer` thất bại.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        100,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>());
```

Với queue kiểu handoff trực tiếp:

- Nếu có worker sẵn sàng nhận, tác vụ được chuyển trực tiếp.
- Nếu không có worker và số worker còn dưới maximum, executor có thể tạo worker mới.
- Nếu đã đạt maximum và không có worker nhận ngay, tác vụ bị từ chối.

Đây là lý do `Executors.newCachedThreadPool()` dùng `SynchronousQueue` cùng cấu hình cho phép tạo nhiều worker: tác vụ mới không tích tụ trong queue mà thúc đẩy việc tái sử dụng worker rảnh hoặc tạo worker mới. Cấu hình này phù hợp tải ngắn, không đều, nhưng có nguy cơ tạo nhiều platform thread khi tải tăng đột biến.

**SynchronousQueue không phải queue dung lượng 1.** Nó là cơ chế trao đổi trực tiếp, không có vị trí lưu trữ phần tử chờ.

## 8. So sánh các loại workQueue phổ biến

| Queue | Dung lượng | Thứ tự | Tác động thường gặp đến pool |
| --- | --- | --- | --- |
| `LinkedBlockingQueue()` | Rất lớn, gần không giới hạn | FIFO | Tác vụ dễ được queue sau core size; max thường ít được dùng |
| `LinkedBlockingQueue(capacity)` | Giới hạn theo capacity | FIFO | Pool chỉ mở rộng vượt core khi queue đầy |
| `ArrayBlockingQueue(capacity)` | Cố định | FIFO | Có ngưỡng backlog rõ ràng; đầy thì thử tăng worker |
| `SynchronousQueue` | 0, handoff trực tiếp | Không lưu backlog | Tạo worker hoặc reject khi không có người nhận |
| `PriorityBlockingQueue` | Không giới hạn thực tế | Theo comparator/priority | Queue thường nhận task, nên max thường ít phát huy; không FIFO |
| `DelayQueue` | Không giới hạn thực tế | Theo thời điểm hết delay | Phù hợp phần tử có delay, nhưng không phải queue bounded cho backpressure |

`PriorityBlockingQueue` và `DelayQueue` là queue chuyên dụng. Dùng chúng làm workQueue chỉ khi chính sách lấy task theo ưu tiên hoặc thời điểm thực sự phù hợp. Chúng không tự giới hạn backlog; cần cơ chế giới hạn đầu vào riêng.

Ngoài ra, `ThreadPoolExecutor` coi `workQueue` là một queue `Runnable`. Nếu dùng `submit()`, task thường được bọc thành `FutureTask` rồi đưa vào queue. Do đó, nội dung queue không nhất thiết là chính object lambda hoặc lớp tác vụ ban đầu mà caller đã tạo.

## 9. Tác động của workQueue đến độ trễ và backpressure

Queue là vùng đệm giữa tốc độ gửi và tốc độ xử lý. Khi đầu vào cao hơn khả năng xử lý:

```text
Producer rate > Worker processing rate
              |
              v
        Queue grows
              |
       +------+------+
       |             |
       v             v
  Waiting time    Memory usage
     grows           grows
       |             |
       +------+------+
              |
              v
   Queue full (bounded queue)
              |
       +------+------+
       |             |
       v             v
  Grow workers    Reject task
  until max       after max
```

Backpressure là cách làm chậm, giới hạn hoặc từ chối đầu vào khi hệ thống không thể xử lý thêm. Queue bounded kết hợp rejection policy giúp tạo ranh giới chịu tải, nhưng chính sách cần gắn với yêu cầu nghiệp vụ.

Ví dụ:

- API có thể trả lỗi quá tải hoặc yêu cầu client retry sau khoảng thời gian phù hợp.
- Pipeline nội bộ có thể dùng `CallerRunsPolicy` để làm chậm luồng producer.
- Tác vụ không quan trọng có thể được bỏ theo chính sách rõ ràng, có metric và cảnh báo.
- Tác vụ quan trọng cần lưu bền vững hoặc retry có kiểm soát thay vì bỏ âm thầm.

## 10. Rejection handler khi queue đầy hoặc executor đã shutdown

Khi executor không thể nhận tác vụ, `RejectedExecutionHandler` được gọi. Bốn handler chuẩn:

| Handler | Hành vi | Khi cân nhắc |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Muốn caller biết ngay tác vụ không được nhận |
| `CallerRunsPolicy` | Caller tự chạy task nếu executor chưa shutdown | Tạo áp lực ngược đơn giản cho producer |
| `DiscardPolicy` | Bỏ task mới mà không báo lỗi | Chỉ khi mất task được chấp nhận |
| `DiscardOldestPolicy` | Bỏ task ở đầu queue rồi thử gửi lại task mới | Chỉ khi bỏ task cũ phù hợp chính sách |

Ví dụ dùng `AbortPolicy` tường minh:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());

try {
    executor.execute(() -> processRequest());
} catch (RejectedExecutionException overloaded) {
    // Trả tín hiệu quá tải, ghi metric hoặc áp dụng retry có giới hạn.
}
```

`CallerRunsPolicy` có thể làm chậm producer vì caller phải tự thực thi tác vụ. Nhưng nếu executor đã shutdown, handler này không chạy task. Đừng xem nó là bảo đảm mọi tác vụ luôn được chạy.

`DiscardOldestPolicy` loại bỏ phần tử ở đầu queue rồi thử gửi lại. Với FIFO queue, phần tử đầu thường là task chờ lâu nhất; bỏ nó có thể phá thứ tự nghiệp vụ hoặc làm mất công việc đã đợi. Cần cân nhắc kỹ trước khi dùng.

## 11. Ví dụ đầy đủ: cấu hình bounded queue và quan sát trạng thái pool

Ví dụ sau dùng Java 8+ để cấu hình worker, queue, rejection và theo dõi các chỉ số vận hành:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Executors;

public class WorkQueuePolicyDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                20,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(3),
                Executors.defaultThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            for (int i = 1; i <= 20; i++) {
                final int taskId = i;
                try {
                    executor.execute(() -> {
                        try {
                            Thread.sleep(500);
                            System.out.println("Finished " + taskId);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    });
                    printStats(executor, "accepted " + taskId);
                } catch (RejectedExecutionException e) {
                    System.out.println("Rejected " + taskId);
                    printStats(executor, "rejected " + taskId);
                }
            }
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void printStats(
            ThreadPoolExecutor executor, String event) {
        System.out.printf(
                "%s: pool=%d, active~=%d, queued=%d, remaining=%d%n",
                event,
                executor.getPoolSize(),
                executor.getActiveCount(),
                executor.getQueue().size(),
                executor.getQueue().remainingCapacity());
    }
}
```

Import này cung cấp `defaultThreadFactory()` được dùng để tạo worker:

```java
import java.util.concurrent.Executors;
```

Với core 2, max 4 và queue 3, khi hai worker bận thì ba task tiếp theo có thể xếp hàng; sau đó pool mới có cơ hội tăng worker thứ ba và thứ tư. Khi worker và queue đều đạt giới hạn, task tiếp theo bị `AbortPolicy` từ chối.

Số liệu in ra không cố định vì worker có thể hoàn thành task trong lúc vòng gửi đang chạy. `getActiveCount()` là giá trị ước lượng; metric dùng để quan sát xu hướng, không dùng làm điều kiện đồng bộ hoặc kiểm tra correctness.

Trong ứng dụng thật, tránh gọi `getQueue().remove` hoặc tự thao tác queue để điều khiển logic thông thường. Hãy để executor quản lý queue; dùng metric để quan sát và dùng API như `remove(task)` hoặc `purge()` chỉ khi có lý do quản trị tác vụ rõ ràng.

## 12. Cách chọn workQueue theo workload

| Tình huống | Lựa chọn khởi đầu | Lý do và điều cần theo dõi |
| --- | --- | --- |
| Tác vụ có tải ổn định, backlog được kiểm soát bên ngoài | `LinkedBlockingQueue(capacity)` hoặc queue bounded khác | Giới hạn số task chờ và tránh backlog vô hạn |
| Cần giới hạn chính xác số task chờ trong bộ nhớ | `ArrayBlockingQueue(capacity)` | Capacity cố định, dễ dự đoán |
| Muốn handoff trực tiếp, không tích lũy task chờ | `SynchronousQueue` | Tạo worker hoặc từ chối thay vì giữ backlog |
| Tác vụ cần lấy theo ưu tiên | `PriorityBlockingQueue` | Phải có comparator hợp lệ và cơ chế giới hạn đầu vào riêng |
| Tác vụ có thời điểm hết delay | `DelayQueue` hoặc scheduler chuyên dụng | Không dùng như queue bounded thông thường |
| Cần FIFO và một worker xử lý tuần tự | Queue FIFO với core/max phù hợp | Vẫn cần kiểm soát backlog và chính sách quá tải |

Không có queue tối ưu cho mọi trường hợp. Hãy thử tải gần với thực tế và quan sát:

- `queue.size()`, `remainingCapacity()` và thời gian chờ trung bình/p95/p99.
- `getPoolSize()`, `getActiveCount()`, `getLargestPoolSize()`.
- `getTaskCount()` và `getCompletedTaskCount()`.
- Số task bị từ chối, bị hủy hoặc hết hạn trước khi chạy.
- Bộ nhớ giữ bởi task, độ trễ downstream và mức sử dụng CPU.

Đặc biệt, nếu queue thường xuyên đầy, chỉ tăng capacity có thể làm vấn đề kéo dài hơn và tăng độ trễ. Cần tìm nguyên nhân: worker xử lý chậm, downstream nghẽn, task quá lớn hay tốc độ đầu vào quá cao.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nghĩ pool tăng đến max ngay khi core worker bận | Dự đoán sai số worker | Nhớ rằng executor thử queue trước |
| Dùng queue không giới hạn và đặt max rất cao | Max thường không được dùng; backlog tăng bộ nhớ | Dùng queue bounded hoặc giới hạn đầu vào |
| Nghĩ `ArrayBlockingQueue` đầy sẽ chặn caller | `execute` dùng `offer` và có thể tăng worker/reject | Thiết kế rejection/backpressure rõ ràng |
| Xem `SynchronousQueue` như queue có một slot | Hiểu sai handoff trực tiếp | Nhớ capacity bằng 0 |
| Dùng `PriorityBlockingQueue` để giới hạn backlog | Queue này không có capacity hữu hạn theo constructor thông thường | Thêm giới hạn đầu vào hoặc cấu trúc khác |
| Dùng `CallerRunsPolicy` nhưng không tính thời gian caller | Luồng nhận request có thể bị giữ chạy task | Đánh giá latency và chỉ dùng khi backpressure phù hợp |
| Bỏ task quan trọng bằng discard policy | Mất công việc không được báo | Chọn Abort/ghi bền vững/retry có kiểm soát |
| Xem metric active count là số chính xác tại mọi thời điểm | Race khi worker thay đổi trạng thái | Chỉ dùng metric cho giám sát |
| Tăng queue capacity để che downstream chậm | Task chờ lâu và tốn bộ nhớ hơn | Tối ưu consumer, giới hạn tải, đặt deadline |

## 14. Bài tập tự kiểm tra

### Bài 1: Dự đoán thời điểm tăng worker

Pool có `corePoolSize = 3`, `maximumPoolSize = 10` và queue còn chỗ. Có 3 worker đang bận. Khi gửi task mới, executor làm gì trước?

**Đáp án:** Thử `workQueue.offer(task)` trước. Nếu queue nhận được task, chưa cần tạo worker vượt core size.

### Bài 2: Queue không giới hạn

Một pool có core 4, max 16 và dùng `new LinkedBlockingQueue<>()`. Khi tải tăng lâu dài, tại sao pool có thể vẫn chỉ có 4 worker?

**Đáp án:** Sau khi đạt core size, queue gần như luôn nhận task. Nhánh tạo worker vượt core chỉ chạy khi queue không nhận task, nên maximum thường không phát huy tác dụng.

### Bài 3: Queue bounded

Pool có core 2, max 5, queue capacity 3. Giả sử hai worker luôn bận và không lấy task khỏi queue trong lúc gửi. Sau khi gửi T1 đến T8, trạng thái worker/queue là gì?

**Đáp án:** T1/T2 tạo hai worker lõi; T3/T4/T5 vào queue; T6/T7/T8 làm tạo worker 3/4/5. Trạng thái là 5 worker, queue có 3 task. Tác vụ tiếp theo bị từ chối nếu cả worker và queue vẫn đầy.

### Bài 4: Chọn SynchronousQueue

Một ứng dụng không muốn giữ backlog trong bộ nhớ; nếu không có worker nhận ngay, hệ thống chấp nhận tạo worker đến giới hạn hoặc từ chối. Queue nào phù hợp?

**Đáp án:** `SynchronousQueue`. Nó không lưu phần tử chờ; offer cần handoff trực tiếp.

### Bài 5: Rejection policy

Một hệ thống xử lý lệnh tài chính dùng queue bounded. Khi pool đầy, có nên chọn `DiscardPolicy` để request không nhận exception?

**Đáp án:** Không nếu lệnh không được phép mất. Dùng chính sách báo lỗi hoặc backpressure và để tầng gọi xử lý retry có giới hạn/idempotency.

### Bài 6: Đo lường

`getActiveCount()` trả 4 tại một thời điểm. Có thể kết luận chính xác rằng không có worker nào vừa hoàn thành hoặc vừa nhận task trong lúc đọc metric không?

**Đáp án:** Không. Đây là số liệu ước lượng tại thời điểm quan sát; worker có thể thay đổi trạng thái đồng thời. Dùng metric để giám sát, không dùng để đồng bộ.

## 15. Tài liệu đối chiếu

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): thuật toán tạo worker, queue, core/max và rejection handler.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng queue dùng trong môi trường đồng thời.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): queue FIFO có dung lượng cố định.
- [Java SE 25 API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): queue liên kết có thể giới hạn dung lượng.
- [Java SE 25 API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): cơ chế trao đổi trực tiếp không lưu phần tử.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): queue ưu tiên và giới hạn về capacity.

**Ghi nhớ:** `ThreadPoolExecutor` tạo worker đến `corePoolSize` trước, sau đó ưu tiên đưa task vào `workQueue`. Chỉ khi queue không nhận được task mới, pool mới tăng worker đến `maximumPoolSize`; nếu cả hai giới hạn đều đạt, task bị từ chối. Vì vậy, chọn queue chính là chọn thời điểm mở rộng pool, lượng backlog được phép giữ và cách hệ thống phản ứng khi quá tải.
