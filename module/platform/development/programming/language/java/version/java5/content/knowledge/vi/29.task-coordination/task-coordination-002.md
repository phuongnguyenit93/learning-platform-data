# CountDownLatch và bộ đếm hoàn tất một lần

`CountDownLatch` là công cụ phối hợp thread trong package `java.util.concurrent`, được giới thiệu từ Java 5. Nó giữ một bộ đếm khởi tạo trước; mỗi lần một sự kiện hoàn tất gọi `countDown()`, bộ đếm giảm một đơn vị. Thread gọi `await()` chờ cho đến khi bộ đếm về 0.

Mẫu này phù hợp khi một thread cần đợi một nhóm công việc hoàn tất, nhiều worker cần báo hiệu đã sẵn sàng trước khi cùng bắt đầu, hoặc ứng dụng phải chờ một số bước khởi tạo độc lập. `CountDownLatch` là **one-shot**: khi về 0, mọi lần await tiếp theo đều đi qua ngay và latch không thể reset để dùng cho vòng công việc mới.

Điểm cần thiết kế cẩn thận là mỗi sự kiện logic chỉ được tính một lần. `CountDownLatch` không nhận diện worker nào đã báo hiệu; gọi `countDown()` lặp có thể làm bộ đếm về 0 sớm hơn dự kiến. Vì vậy, đặt countdown trong `finally` của mỗi công việc hoặc bảo vệ tín hiệu hoàn tất bằng một token nguyên tử khi nhiều đường kết thúc có thể cùng chạy.

## 1. CountDownLatch hoạt động như thế nào?

Khi tạo latch, truyền số sự kiện cần chờ. Giá trị này phải không âm:

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch latch = new CountDownLatch(3);
```

Truyền số âm sẽ gây `IllegalArgumentException`. Nếu count bằng 0, latch đã mở ngay từ lúc tạo: mọi lần `await()` đều trả về ngay và `countDown()` sau đó không làm thay đổi trạng thái.

Với bộ đếm ban đầu bằng 3:

1. Thread chờ gọi `latch.await()`.
2. Mỗi worker hoàn tất một đơn vị công việc và gọi `latch.countDown()`.
3. Bộ đếm lần lượt giảm từ 3 xuống 2, 1 rồi 0.
4. Khi về 0, các thread đang chờ được đánh thức.
5. Các lần `await()` gọi sau thời điểm đó trả về ngay.

```text
                CountDownLatch(3)
                       |
             +---------+---------+
             |         |         |
           Worker A  Worker B  Worker C
             |         |         |
         countDown countDown countDown
             |         |         |
             v         v         v
                 3 -> 2 -> 1 -> 0
                               |
                               v
                         await() tiếp tục
```

`countDown()` không chờ và không trả kết quả. `await()` chờ có thể bị interrupt. Latch chỉ quản lý tín hiệu và thời điểm giải phóng thread; nó không tự chạy task, thu thập kết quả hoặc xác định task thành công hay thất bại.

## 2. Đợi nhiều worker hoàn tất

Một trường hợp phổ biến là chia batch thành nhiều phần độc lập, chạy trên executor rồi để thread điều phối chờ tất cả worker:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class BatchCoordinator {
    public static void main(String[] args) {
        final int taskCount = 3;
        final CountDownLatch completed =
                new CountDownLatch(taskCount);
        ExecutorService pool = Executors.newFixedThreadPool(taskCount);

        for (int i = 0; i < taskCount; i++) {
            final int taskId = i;
            pool.execute(new Runnable() {
                public void run() {
                    try {
                        processPartition(taskId);
                    } catch (RuntimeException ex) {
                        recordFailure(taskId, ex);
                    } finally {
                        // Mỗi task báo hoàn tất đúng một lần.
                        completed.countDown();
                    }
                }
            });
        }

        pool.shutdown();
        try {
            boolean allDone = completed.await(30, TimeUnit.SECONDS);
            if (!allDone) {
                pool.shutdownNow();
                reportTimeout();
            } else {
                reportBatchFinished();
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private static void processPartition(int id) {
        // Xử lý một phần dữ liệu.
    }

    private static void recordFailure(int id, RuntimeException ex) {
        // Ghi nhận lỗi của partition.
    }

    private static void reportTimeout() {
        // Báo batch chưa hoàn tất trong thời hạn.
    }

    private static void reportBatchFinished() {
        // Tất cả task đã báo hoàn tất.
    }
}
```

`finally` bảo đảm worker vẫn gọi `countDown()` nếu `processPartition()` ném `RuntimeException`. Vì vậy latch biểu thị **task đã kết thúc xử lý**, không có nghĩa mọi task đều thành công. Kết quả lỗi phải được lưu ở một nơi khác, chẳng hạn danh sách lỗi thread-safe, trạng thái kết quả theo partition hoặc `Future`.

Ví dụ giả định mọi task đều được executor tiếp nhận. Trong hệ thống có thể shutdown đồng thời hoặc dùng queue có giới hạn, `execute()` có thể ném `RejectedExecutionException`. Nếu latch đã tính cả task bị từ chối mà caller không giảm bộ đếm cho slot đó, `await()` có thể chờ mãi. Phần 7 trình bày cách tính đúng cho trường hợp này.

### 2.1. Không gọi await từ chính worker cần đếm

Nếu pool có ba worker, mỗi worker chạy task rồi gọi `completed.await()` trong khi latch cần cả ba worker gọi `countDown()` ở cuối task, các worker có thể tự giữ hết thread pool và không bao giờ đến được đoạn countdown. Thread điều phối bên ngoài mới là nơi phù hợp để chờ batch.

### 2.2. CountDownLatch không thu thập kết quả

Latch chỉ báo rằng đủ số tín hiệu đã đến. Nó không mang giá trị trả về của worker và không lưu exception. Nếu cần lấy kết quả, dùng `Future`, `ExecutorCompletionService` hoặc một cấu trúc kết quả an toàn cho nhiều thread; có thể kết hợp latch nếu cần một tín hiệu tổng hợp.

## 3. Đảm bảo mỗi công việc chỉ countDown một lần

`CountDownLatch` không biết danh tính thread hay task nào gọi `countDown()`. Nếu latch bắt đầu ở 3 và một worker vô tình gọi hai lần, hai lần gọi đó được tính là hai tín hiệu:

```text
Bộ đếm ban đầu: 3
Worker A gọi countDown hai lần: 3 -> 2 -> 1
Worker B gọi countDown một lần: 1 -> 0

await() được mở dù Worker C chưa hoàn tất.
```

Khi bộ đếm đã về 0, các lần `countDown()` tiếp theo không làm nó âm và không ném exception. Nhưng điều đó không ngăn việc giảm trùng **trước khi** bộ đếm về 0.

### 3.1. Đặt countdown trong một finally duy nhất

Nếu mỗi task chỉ có một đường chạy và một nơi chịu trách nhiệm hoàn tất, cách đơn giản nhất là gọi đúng một lần trong `finally`:

```java
Runnable task = new Runnable() {
    public void run() {
        try {
            doWork();
        } finally {
            completed.countDown();
        }
    }
};
```

Tránh gọi `countDown()` ở nhiều nhánh `return`, `catch` và `finally` của cùng task. Một `finally` bao trọn công việc giúp việc đếm dễ kiểm tra.

### 3.2. Dùng token hoàn tất khi nhiều đường kết thúc có thể cạnh tranh

Một task có thể kết thúc qua nhiều đường: chạy xong, bị hủy trước khi chạy, hoặc bị từ chối khi submit. Nếu các đường đó có thể cùng cố báo hoàn tất, dùng một token riêng cho từng đơn vị công việc:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

final class CompletionSignal {
    private final CountDownLatch latch;
    private final AtomicBoolean signalled = new AtomicBoolean(false);

    CompletionSignal(CountDownLatch latch) {
        this.latch = latch;
    }

    void completeOnce() {
        if (signalled.compareAndSet(false, true)) {
            latch.countDown();
        }
    }
}
```

Tạo một `CompletionSignal` cho mỗi task. Đường chạy trong `finally` và đường xử lý rejection/cancellation cùng gọi `completeOnce()`. Chỉ lần gọi đầu tiên làm latch giảm. `AtomicBoolean` ở đây bảo vệ việc phát tín hiệu một lần trong cùng JVM.

Không dùng chung một token cho nhiều task: mỗi đơn vị được tính trong latch cần token riêng. Cũng không dùng `getCount()` để quyết định token nào đã được tính; trạng thái đếm tổng không cho biết danh tính sự kiện.

## 4. Dùng latch làm cổng bắt đầu chung

`CountDownLatch` cũng có thể giữ các worker tại vạch xuất phát cho đến khi thread điều phối phát tín hiệu bắt đầu. Khởi tạo latch ở 1; mỗi worker gọi `await()` trước khi làm việc; thread điều phối gọi `countDown()` khi tất cả đã được chuẩn bị:

```java
final int workerCount = 4;
final CountDownLatch ready = new CountDownLatch(workerCount);
final CountDownLatch start = new CountDownLatch(1);
final CountDownLatch finished = new CountDownLatch(workerCount);

for (int i = 0; i < workerCount; i++) {
    pool.execute(new Runnable() {
        public void run() {
            ready.countDown();
            try {
                start.await();
                performWork();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        }
    });
}

// Thread điều phối đợi các worker đến vạch xuất phát.
ready.await();
// Mở cổng để các worker bắt đầu.
start.countDown();
// Chờ toàn bộ worker kết thúc.
finished.await();
```

Ba latch có ba vai trò khác nhau:

- `ready`: đếm số worker đã đến điểm sẵn sàng.
- `start`: cổng một lần, chỉ mở khi bộ đếm về 0.
- `finished`: đếm số worker đã kết thúc hoặc bị interrupt trong ví dụ.

Trong code chạy thật, cần đặt timeout cho các lần chờ và xử lý interruption ở thread điều phối. Nếu điều phối bị interrupt trước khi mở cổng, cần quyết định có mở cổng để worker thoát hay hủy executor; không để worker bị giữ mãi ở `start.await()`.

Mẫu start gate giả định tất cả `workerCount` task được executor tiếp nhận và pool có đủ worker để tất cả cùng chạy tới `ready.countDown()`. Nếu pool có ít worker hơn số task, các worker đầu tiên có thể chiếm hết thread khi chờ `start.await()`; task còn lại vẫn nằm trong queue nên không thể báo ready và thread điều phối chờ mãi. Nếu có task bị rejection, latch ready cũng không thể về 0 trừ khi caller xử lý slot bị từ chối và hủy hoặc điều chỉnh đợt khởi động.

Lưu ý: `ready.countDown()` báo worker đã tới điểm chờ, không chứng minh mọi tài nguyên bên ngoài đã sẵn sàng. Nếu worker còn phải khởi tạo connection hoặc nạp dữ liệu, hãy đặt tín hiệu ready sau các bước chuẩn bị cần thiết.

## 5. await, timed await và interruption

`CountDownLatch` có hai dạng chờ chính:

```java
// Chờ vô hạn cho đến khi count về 0.
latch.await();

// Chờ tối đa 5 giây.
boolean completed = latch.await(5, TimeUnit.SECONDS);
```

- `await()` chỉ trả về khi count về 0 hoặc thread chờ bị interrupt.
- `await(timeout, unit)` trả `true` nếu count về 0 trong thời hạn, `false` nếu hết thời gian trước khi latch mở.
- Cả hai đều ném `InterruptedException`.
- Timeout không tự hủy worker, không reset latch và không làm count giảm.

Ví dụ xử lý timeout:

```java
boolean completed = false;
try {
    completed = latch.await(10, TimeUnit.SECONDS);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    cancelOutstandingWork();
}

if (!completed) {
    cancelOutstandingWork();
    reportIncomplete();
}
```

Nếu `await()` bị interrupt, thread điều phối cần thực hiện chính sách dừng phù hợp. Khi không truyền `InterruptedException` lên tầng gọi, khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()`.

Không dùng `await()` vô hạn trong luồng có SLA nếu worker có thể treo hoặc không bao giờ được submit. Timeout giúp caller phát hiện batch không hoàn tất đúng hạn; caller vẫn cần cơ chế hủy hoặc phục hồi riêng.

## 6. Memory consistency: dữ liệu trước countDown được công bố cho await

`CountDownLatch` có bảo đảm memory consistency: các hành động trong một thread trước khi gọi `countDown()` happens-before các hành động tiếp theo sau khi một thread khác `await()` thành công khi count đã về 0.

Điều này cho phép worker ghi kết quả trước khi báo hoàn tất; thread điều phối đọc kết quả sau khi `await()` trả về:

```java
final String[] results = new String[3];
final CountDownLatch done = new CountDownLatch(3);

// Worker A
results[0] = "part-A";
done.countDown();

// Worker B
results[1] = "part-B";
done.countDown();

// Worker C
results[2] = "part-C";
done.countDown();

// Thread điều phối
done.await();
consume(results);
```

Ví dụ minh họa hợp đồng publication khi mỗi vị trí chỉ do một worker ghi và thread điều phối chỉ đọc sau khi latch mở. Nếu nhiều worker cùng ghi một vị trí hoặc còn tiếp tục sửa dữ liệu sau `countDown()`, cần đồng bộ riêng. Latch không bảo vệ các cập nhật xảy ra sau tín hiệu hoàn tất.

Không cần thêm `volatile` cho từng phần tử chỉ để công bố các ghi trước `countDown()` cho thread đã chờ thành công trên cùng latch. Tuy nhiên, cấu trúc dữ liệu được chia sẻ vẫn phải tuân thủ quy tắc ownership và không có data race khác.

## 7. Submission bị từ chối, cancellation và task không bao giờ chạy

Một lỗi thường gặp là tạo latch với số task dự kiến, sau đó một số task không được executor tiếp nhận. Vì task không chạy nên `finally` của task không thể gọi `countDown()`. Thread điều phối sẽ chờ mãi nếu không tính đến các trường hợp này.

Ví dụ, nếu latch khởi tạo 5 nhưng chỉ 4 task được submit thành công, một tín hiệu sẽ không bao giờ đến nếu caller không xử lý task bị từ chối.

### 7.1. Tính cả task bị từ chối

Với chính sách rejection ném `RejectedExecutionException`, caller có thể báo hoàn tất cho slot không được chạy:

```java
final CountDownLatch done = new CountDownLatch(taskCount);
final ExecutorService executor = Executors.newFixedThreadPool(4);

for (int i = 0; i < taskCount; i++) {
    final int id = i;
    final CompletionSignal signal = new CompletionSignal(done);

    Runnable task = new Runnable() {
        public void run() {
            try {
                process(id);
            } finally {
                signal.completeOnce();
            }
        }
    };

    try {
        executor.execute(task);
    } catch (RejectedExecutionException ex) {
        try {
            recordRejected(id, ex);
        } finally {
            // Task không chạy nên caller kết thúc slot này.
            signal.completeOnce();
        }
    }
}
```

`CompletionSignal` bảo đảm nếu task và đường xử lý khác cùng cố báo hoàn tất, latch chỉ giảm một lần. Ví dụ này giả định rejection handler báo từ chối bằng exception. Tránh handler âm thầm bỏ task nếu caller cần biết task có được thực thi hay không.

### 7.2. shutdownNow có thể lấy task khỏi queue trước khi chúng chạy

`shutdownNow()` yêu cầu interrupt task đang chạy và trả về danh sách task đang chờ chưa bắt đầu. Những task bị lấy khỏi queue sẽ không đi qua `run()` nên `finally` của chúng không chạy.

Nếu latch đang đếm các task đó, phải xử lý các task chưa bắt đầu bằng giao thức completion/cancellation riêng. Ví dụ, giữ wrapper cho từng task với `CompletionSignal`, rồi khi `shutdownNow()` trả danh sách task chưa chạy, xác định wrapper tương ứng và gọi `completeOnce()`. Nếu không thể nhận diện và đối soát task bị lấy khỏi queue, không dùng latch như nguồn duy nhất để khẳng định toàn bộ batch đã kết thúc.

Task đang chạy chỉ báo hoàn tất khi thực sự thoát khỏi phần xử lý hoặc khi chính sách cancellation xác định nó đã kết thúc. `cancel(true)` chỉ yêu cầu interrupt; task phải hợp tác với interruption. Đừng giảm latch ngay khi gửi yêu cầu hủy nếu công việc vẫn có thể đang chạy và còn ghi dữ liệu.

### 7.3. Không nhầm task hoàn tất với task thành công

Nếu task ném exception nhưng `finally` gọi `countDown()`, latch vẫn giảm. Vì vậy latch phù hợp để đợi **mọi slot có trạng thái kết thúc**, còn kết quả thành công/thất bại phải được theo dõi riêng.

Có thể kết hợp:

- `CountDownLatch` để chờ tất cả slot kết thúc.
- `Future` để lấy kết quả hoặc exception của task.
- Một collection thread-safe để ghi nhận lỗi theo task ID.
- Một trạng thái cancellation/rejection riêng cho task chưa chạy.

## 8. getCount và giới hạn quan sát

`getCount()` trả về số tín hiệu còn cần tại thời điểm đọc:

```java
long remaining = latch.getCount();
```

Giá trị này hữu ích cho log, metrics và chẩn đoán. Nó không phải reservation và không cho biết worker cụ thể nào chưa hoàn tất. Một thread khác có thể gọi `countDown()` ngay sau khi `getCount()` trả về.

Không viết logic đồng bộ dựa trên kiểm tra rồi hành động:

```java
if (latch.getCount() > 0) {
    latch.countDown();
}
```

Đoạn code trên không bảo đảm một sự kiện chỉ được tính một lần. Nếu nhiều thread cùng đi qua, tất cả đều có thể giảm count. Hãy quản lý một token riêng cho từng đơn vị công việc hoặc bảo đảm chỉ có một nơi duy nhất chịu trách nhiệm gọi `countDown()`.

## 9. So sánh với các công cụ phối hợp khác

`CountDownLatch` phù hợp với một đợt phối hợp một lần. Những công cụ khác có semantics riêng:

| Công cụ | Mô hình | Khi phù hợp |
| --- | --- | --- |
| `CountDownLatch` | Nhiều tín hiệu giảm về 0, mở cổng một lần | Chờ nhóm task hoàn tất hoặc chờ nhóm worker sẵn sàng |
| `CyclicBarrier` | Một nhóm party cùng chờ tại điểm rendezvous; barrier có thể dùng lại | Nhiều thread cần đồng bộ ở các vòng tính toán |
| `Phaser` | Đăng ký/deregister party động và đồng bộ nhiều phase | Số participant thay đổi hoặc có nhiều giai đoạn |
| `Semaphore` | Quản lý số permit có thể acquire/release | Giới hạn số hoạt động đồng thời hoặc tài nguyên có hạn |
| `CompletableFuture` | Biểu diễn kết quả bất đồng bộ, nối tiếp hoặc kết hợp stage | Cần kết quả/exception và composition bất đồng bộ |

`CyclicBarrier` cũng có từ Java 5; `Phaser` và `CompletableFuture` được bổ sung ở các phiên bản sau (Java 7 và Java 8). Đây đều là API chuẩn hiện vẫn dùng được. Không thay `CountDownLatch` bằng công cụ khác nếu bài toán chỉ cần một tín hiệu hoàn tất một lần.

### 9.1. CountDownLatch không phải semaphore

Latch chỉ giảm về 0 và không phát permit trở lại. Semaphore có thể acquire/release permit nhiều lần để giới hạn số hoạt động đồng thời. Nếu mục tiêu là “tối đa 10 task chạy cùng lúc”, dùng `Semaphore(10)` hoặc giới hạn worker pool; không dùng `CountDownLatch(10)`.

### 9.2. CountDownLatch không phải barrier tái sử dụng

Sau khi latch về 0, nó không thể được reset. Nếu mỗi vòng cần chờ tất cả thread đến cùng một điểm rồi tiếp tục vòng sau, dùng `CyclicBarrier` hoặc `Phaser` theo semantics tương ứng.

## 10. Các mẫu sử dụng phổ biến

### 10.1. Chờ nhiều dịch vụ khởi tạo xong

Một thành phần khởi động có thể chờ các bước độc lập như nạp cấu hình, kết nối cache và chuẩn bị metadata:

```java
CountDownLatch initialized = new CountDownLatch(3);

startConfigLoader(initialized);
startCacheConnector(initialized);
startMetadataLoader(initialized);

if (!initialized.await(20, TimeUnit.SECONDS)) {
    throw new IllegalStateException("startup timed out");
}

startAcceptingTraffic();
```

Mỗi bước khởi tạo phải gọi `countDown()` đúng một lần trong `finally` hoặc báo hoàn tất slot kể cả khi thất bại. Nếu bước khởi tạo thất bại, cần ghi nhận lỗi để quyết định startup có được tiếp tục hay phải fail fast. Latch về 0 chỉ nói các bước đã kết thúc, không chứng minh chúng thành công.

### 10.2. Benchmark đồng thời với start gate

Start gate giúp nhiều worker bắt đầu gần cùng thời điểm sau khi tất cả đã sẵn sàng. Điều này hữu ích cho benchmark hoặc kiểm thử tải có kiểm soát:

```java
final CountDownLatch ready = new CountDownLatch(workerCount);
final CountDownLatch start = new CountDownLatch(1);

// Mỗi worker:
ready.countDown();
start.await();
runMeasuredOperation();

// Thread điều phối:
ready.await();
long startedAt = System.nanoTime();
start.countDown();
```

Đây là cơ chế đồng bộ điểm bắt đầu, không phải đồng hồ thời gian thực. Scheduler của hệ điều hành và JVM vẫn quyết định thời điểm từng worker thực sự được chạy sau khi cổng mở.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `countDown()` nhận diện từng worker | Một worker có thể giảm count nhiều lần | Một token cho mỗi đơn vị hoàn tất |
| Gọi countdown ở nhiều nhánh và thêm `finally` | Một task có thể bị tính hai lần | Một điểm countdown duy nhất hoặc guard nguyên tử |
| Không gọi countdown khi task ném exception | `await()` có thể chờ mãi | Đặt countdown trong `finally` |
| Đếm cả task chưa submit nhưng không xử lý rejection | Latch không về 0 | Báo hoàn tất slot bị từ chối hoặc điều chỉnh mô hình đếm |
| Nghĩ `shutdownNow()` làm mọi task chạy finally | Task đang chờ có thể bị lấy khỏi queue trước khi chạy | Đối soát task chưa bắt đầu và cancellation |
| Coi latch về 0 là tất cả task thành công | Latch chỉ đếm tín hiệu kết thúc | Theo dõi result/exception riêng |
| Dùng latch cho nhiều batch liên tiếp | Latch đã mở không thể reset | Tạo latch mới cho mỗi batch hoặc dùng barrier/phaser |
| Dùng `getCount()` như reservation | Giá trị có thể đổi ngay sau khi đọc | Dùng token riêng và thao tác nguyên tử |
| Gọi `await()` trên worker pool đang cần chính các worker đó countdown | Có thể cạn worker và deadlock | Để thread điều phối bên ngoài chờ |
| Chờ vô hạn khi task có thể treo | Caller không có cơ hội phục hồi | Timed await và chính sách cancellation |
| Dùng latch để giới hạn số task đồng thời | Latch chỉ mở một lần, không phát permit lại | Dùng Semaphore hoặc giới hạn executor |

## 12. Bài tập thực hành

### Bài 1 — Đếm số tín hiệu

Một latch được tạo với `new CountDownLatch(4)`. Ba worker đã gọi `countDown()`. Thread điều phối gọi `await()`. Nó có tiếp tục ngay không?

**Đáp án:** không. Count còn 1 nên thread tiếp tục chờ cho đến khi có thêm một lần countdown hoặc bị interrupt.

### Bài 2 — Countdown trong finally

Một task ném `RuntimeException` khi xử lý. Nếu `countDown()` nằm trong `finally`, latch có giảm không?

**Đáp án:** có. `finally` chạy khi exception thoát khỏi `try`; latch biểu thị task đã kết thúc, còn thành công hay thất bại phải được ghi nhận riêng.

### Bài 3 — Gọi countDown hai lần

Latch bắt đầu ở 2. Worker A gọi `countDown()` hai lần; worker B chưa chạy. Thread chờ có thể được mở không?

**Đáp án:** có. Count giảm 2 về 0 và waiter được mở dù worker B chưa hoàn tất. Latch không nhận diện caller; mỗi đơn vị công việc phải có đúng một tín hiệu.

### Bài 4 — Timed await trả false

`await(2, TimeUnit.SECONDS)` trả `false`. Điều đó có nghĩa worker đã bị hủy không?

**Đáp án:** không. Nó chỉ có nghĩa latch chưa về 0 trong thời hạn. Worker có thể vẫn đang chạy hoặc đang chờ; caller phải tự áp dụng cancellation/shutdown nếu cần.

### Bài 5 — Task bị từ chối

Latch khởi tạo bằng số task dự kiến là 5 nhưng executor chỉ nhận 4 task. Vì sao waiter có thể chờ mãi?

**Đáp án:** task bị từ chối không chạy nên không có `finally` để countdown. Caller phải ghi nhận rejection và hoàn tất slot tương ứng bằng một token exactly-once hoặc thiết kế lại số đếm theo số task được chấp nhận.

### Bài 6 — Latch hay Semaphore?

Một service cần giới hạn tối đa 8 request truy cập tài nguyên cùng lúc trong suốt vòng đời ứng dụng. Nên dùng công cụ nào?

**Đáp án:** dùng `Semaphore(8)` vì permit được acquire khi bắt đầu và release khi kết thúc từng request. `CountDownLatch` chỉ đếm giảm một lần, không tái cấp permit.

### Bài 7 — Latch hay CyclicBarrier?

Bốn worker phải đợi nhau sau mỗi vòng tính toán rồi cùng bước sang vòng kế tiếp. Nên dùng công cụ nào?

**Đáp án:** dùng `CyclicBarrier` hoặc `Phaser`; `CountDownLatch` đã về 0 thì không thể reset để đồng bộ vòng tiếp theo.

## Ghi nhớ

- `CountDownLatch` đếm giảm từ giá trị khởi tạo về 0 và mở mọi thread đang `await()`; nó là one-shot, không reset.
- Mỗi đơn vị công việc chỉ được gọi `countDown()` một lần. Latch không nhận diện participant và không ngăn countdown trùng trước khi về 0.
- Đặt countdown trong `finally`; dùng token `AtomicBoolean` nếu completion, rejection và cancellation có thể cùng báo cho một task.
- `await()` có thể bị interrupt; timed `await()` trả `false` khi hết hạn và không tự hủy worker.
- Latch báo task đã kết thúc, không nói task thành công. Thu thập kết quả và exception bằng cơ chế riêng.
- Tính đến task bị rejection hoặc bị `shutdownNow()` lấy khỏi queue trước khi chạy; các task đó không đi qua `finally`.
- Các hành động trước `countDown()` happens-before hành động sau khi thread khác `await()` thành công trên latch.
- Dùng latch cho phối hợp một lần; dùng `CyclicBarrier`/`Phaser` cho nhiều phase và `Semaphore` để giới hạn số hoạt động đồng thời.
