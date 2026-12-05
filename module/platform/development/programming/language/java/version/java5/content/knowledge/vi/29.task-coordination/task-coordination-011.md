# Chờ có thời hạn để tránh phụ thuộc vô hạn

## 1. Vì sao phối hợp tác vụ cần giới hạn thời gian?

Trong ứng dụng nhiều luồng, một tác vụ thường phải đợi một tác vụ khác, một tài nguyên hoặc một sự kiện xảy ra. Ví dụ:

- Luồng khởi động chờ các thành phần dịch vụ báo sẵn sàng.
- Request chờ kết quả từ một `Future`.
- Worker chờ lấy quyền truy cập tài nguyên qua `Semaphore`.
- Producer chờ queue có chỗ và consumer chờ có phần tử.
- Các worker chờ nhau tại một `CyclicBarrier`.
- Ứng dụng chờ executor kết thúc khi shutdown.

Nếu mọi thao tác chờ đều vô thời hạn, một thành phần bị treo có thể giữ các thread và tài nguyên trong thời gian không xác định. Một lỗi nhỏ ở một worker có thể lan thành đình trệ toàn bộ pipeline.

Các API đồng thời từ Java 5 cung cấp nhiều cách chờ có thời hạn như `Future.get(timeout, unit)`, `CountDownLatch.await(timeout, unit)`, `Semaphore.tryAcquire(timeout, unit)`, `BlockingQueue.poll(timeout, unit)` và `ExecutorService.awaitTermination(timeout, unit)`.

Timeout giúp ứng dụng giới hạn thời gian chờ và chọn phương án dự phòng. Tuy nhiên, **timeout chỉ kết thúc việc chờ của caller theo hợp đồng API; nó không mặc nhiên dừng công việc đang chạy**. Muốn hủy tác vụ, caller cần yêu cầu cancellation và tác vụ phải hợp tác với interruption hoặc cơ chế hủy riêng.

Bài thuộc chương **Phối hợp tác vụ** của module `JAVA_VERSION_JAVA5`. Trọng tâm là dùng timeout đúng chỗ, chia sẻ một deadline cho nhiều bước chờ, phân biệt timeout với interruption và cancellation, đồng thời bảo đảm ứng dụng có đường xử lý khi hết thời gian.

## 2. Các API phối hợp có hỗ trợ timeout

Không phải mọi thao tác chờ trong Java đều dùng cùng một kiểu kết quả. Cần đọc đúng hợp đồng của từng API.

| API | Cách chờ có thời hạn | Kết quả khi hết thời gian |
| --- | --- | --- |
| `CountDownLatch` | `await(timeout, unit)` | Trả `false` nếu latch chưa về zero |
| `Future` | `get(timeout, unit)` | Ném `TimeoutException` nếu kết quả chưa sẵn sàng |
| `CyclicBarrier` | `await(timeout, unit)` | Ném `TimeoutException`; barrier chuyển sang trạng thái broken |
| `Semaphore` | `tryAcquire(timeout, unit)` | Trả `false` nếu chưa lấy được permit |
| `BlockingQueue` | `offer(e, timeout, unit)` | Trả `false` nếu chưa thêm được phần tử |
| `BlockingQueue` | `poll(timeout, unit)` | Trả `null` nếu chưa lấy được phần tử |
| `Condition` | `awaitNanos(nanos)` hoặc overload timed await | Trả thời gian còn lại hoặc kết quả boolean tùy overload |
| `ExecutorService` | `awaitTermination(timeout, unit)` | Trả `false` nếu executor chưa kết thúc |

Các phương thức chờ interruptible thường có thể ném `InterruptedException`. Đây là tín hiệu riêng, không phải một dạng timeout.

### 2.1. Chọn API theo điều kiện cần chờ

- Cần chờ một nhóm tác vụ hoàn tất: dùng `CountDownLatch`.
- Cần lấy kết quả của một tác vụ bất đồng bộ: dùng `Future.get`.
- Cần nhiều worker cùng tới một điểm đồng bộ: dùng `CyclicBarrier`.
- Cần chờ quyền truy cập tài nguyên có giới hạn: dùng `Semaphore`.
- Cần chờ phần tử hoặc chỗ trống trong pipeline: dùng timed `poll` hoặc `offer` của `BlockingQueue`.
- Cần chờ predicate được bảo vệ bởi lock: dùng timed wait của `Condition`.
- Cần chờ các worker kết thúc sau shutdown: dùng `awaitTermination`.

Không chọn một API chỉ vì nó có overload timeout. Hãy chọn primitive phản ánh đúng điều kiện phối hợp và ownership của tài nguyên.

## 3. Phân biệt timeout, interruption và cancellation

Ba khái niệm này có mục đích khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Timeout | Caller đã chờ đủ thời gian cho phép mà điều kiện chưa hoàn tất | `Future.get(2, SECONDS)` ném `TimeoutException` |
| Interruption | Thread nhận yêu cầu dừng hoặc đổi hướng từ bên ngoài | `worker.interrupt()` làm `queue.take()` ném `InterruptedException` |
| Cancellation | Một tác vụ được yêu cầu không tiếp tục thực hiện | `future.cancel(true)` yêu cầu hủy Future và có thể interrupt thread chạy nó |

Một timeout có thể dẫn tới quyết định cancellation, nhưng hai việc không tự động gắn với nhau. Ví dụ `Future.get(timeout, unit)` ném `TimeoutException` thì Future vẫn có thể đang chạy.

Tương tự, gọi `Future.cancel(true)` không đảm bảo mã nghiệp vụ đã dừng ngay lập tức. Nó yêu cầu interrupt nếu tác vụ đang chạy; task phải phản ứng với interrupt hoặc dùng các API có timeout riêng.

### 3.1. Timeout không tự dừng tác vụ

Ví dụ:

```java
Future<String> future = executor.submit(task);

try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller đã hết thời gian chờ.
    // Task có thể vẫn đang chạy.
}
```

Nếu bỏ qua Future sau timeout, task có thể tiếp tục tiêu thụ CPU, giữ connection hoặc chiếm worker. Khi chính sách yêu cầu dừng, gọi `future.cancel(true)` và bảo đảm task có thể phản ứng với interruption.

### 3.2. Cancellation cũng không phải rollback

Nếu task đã ghi dữ liệu, gửi request ra ngoài hoặc thực hiện side effect trước khi bị interrupt, cancellation không tự hoàn tác các hành động đó. Thiết kế task cần xác định:

- Điểm kiểm tra interruption.
- Tài nguyên cần đóng trong `finally`.
- Side effect nào có thể đã xảy ra.
- Có cần idempotency hoặc compensation không.
- Kết quả một phần được lưu, retry hay bỏ theo chính sách nào.

Đối với I/O mạng hoặc database, cần cấu hình timeout ngay trên client/driver tương ứng. Interrupt thread không phải lúc nào cũng làm mọi API I/O bên ngoài dừng ngay.

## 4. Dùng một deadline chung cho nhiều bước

Một lỗi phổ biến là đặt timeout đầy đủ cho từng bước nối tiếp.

Giả sử một request có tổng ngân sách 3 giây:

1. Chờ service khởi động 3 giây.
2. Chờ Future 3 giây.
3. Chờ queue 3 giây.

Nếu mỗi bước đều tiêu thụ gần hết timeout, tổng thời gian có thể lên tới gần 9 giây. Điều này vi phạm deadline 3 giây của request.

Cách đúng là tính **deadline tổng một lần**, sau đó mỗi bước chỉ dùng thời gian còn lại.

```text
Bắt đầu request
      |
      | tạo deadline = start + budget
      v
Chờ latch với remaining
      |
      v
Chờ Future với remaining mới
      |
      v
Poll queue với remaining mới
      |
      v
Hoàn tất hoặc hết deadline
```

Một bước chậm sẽ tiêu thụ phần ngân sách của các bước sau. Khi remaining bằng zero hoặc âm, quy trình phải chuyển sang timeout/fallback thay vì bắt đầu một timeout mới.

## 5. Đo khoảng thời gian bằng System.nanoTime()

`System.currentTimeMillis()` biểu diễn thời gian lịch. Đồng hồ hệ thống có thể được điều chỉnh bởi đồng bộ thời gian hoặc thao tác quản trị. Vì vậy, không nên dùng nó để đo khoảng thời gian trôi qua trong timeout tương đối.

`System.nanoTime()` được thiết kế để đo elapsed time. Giá trị trả về không phải timestamp lịch và không có ý nghĩa khi hiển thị ngày giờ.

Một mẫu tính remaining:

```java
long budgetNanos = TimeUnit.SECONDS.toNanos(3);
long startedAt = System.nanoTime();

// ... thực hiện một bước ...

long elapsed = System.nanoTime() - startedAt;
long remaining = budgetNanos - elapsed;

if (remaining <= 0L) {
    // Deadline đã hết.
}
```

Dùng phép trừ `System.nanoTime() - startedAt` để đo elapsed time. Không so sánh trực tiếp `nanoTime()` với `currentTimeMillis()`.

### 5.1. Lớp Deadline nhỏ để dùng lại ngân sách

Có thể đóng gói phép tính vào một lớp đơn giản:

```java
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long startedAt;
    private final long budgetNanos;

    Deadline(long timeout, TimeUnit unit) {
        if (unit == null) {
            throw new NullPointerException("unit");
        }

        this.startedAt = System.nanoTime();
        this.budgetNanos = unit.toNanos(timeout);
    }

    long remainingNanos() {
        long elapsed = System.nanoTime() - startedAt;
        long remaining = budgetNanos - elapsed;
        return remaining > 0L ? remaining : 0L;
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

Ví dụ sử dụng:

```java
Deadline deadline = new Deadline(3, TimeUnit.SECONDS);

long remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("request deadline expired");
}

boolean ready = latch.await(
        remaining,
        TimeUnit.NANOSECONDS
);
```

Với thời lượng timeout thực tế nhỏ hơn khoảng nửa miền `long` nanosecond, phép tính elapsed bằng hiệu hai lần `nanoTime()` xử lý được việc bộ đếm nanoTime quay vòng. Không dùng một giá trị nanoTime như timestamp để gửi sang process hoặc máy khác; mốc của nó chỉ phù hợp để đo thời gian trong cùng JVM.

### 5.2. Dùng remaining cho từng API

Giả sử một luồng điều phối phải chờ latch, lấy kết quả Future rồi lấy một message:

```java
Deadline deadline = new Deadline(5, TimeUnit.SECONDS);

long remaining = deadline.remainingNanos();
if (remaining == 0L ||
        !readyLatch.await(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("startup timed out");
}

remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("request timed out");
}

String result = future.get(
        remaining,
        TimeUnit.NANOSECONDS
);

remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("queue wait timed out");
}

Message message = queue.poll(
        remaining,
        TimeUnit.NANOSECONDS
);

if (message == null) {
    throw new TimeoutException("message not available");
}
```

Đây là mẫu minh họa một ngân sách thời gian chung. Trong code thực tế, cần xử lý `InterruptedException`, `ExecutionException` và cancellation theo hợp đồng của từng bước. Không bắt các ngoại lệ đó rồi chuyển tất cả thành timeout vì chúng biểu diễn các tình huống khác nhau.

### 5.3. Không truyền nanoTime giữa các dịch vụ

`System.nanoTime()` có mốc gốc tùy ý. Không gửi giá trị `nanoTime()` từ service A sang service B rồi yêu cầu B so sánh với `System.nanoTime()` của nó.

Nếu deadline đi qua ranh giới mạng:

- Truyền ngân sách thời gian còn lại trong metadata/request nếu giao thức hỗ trợ.
- Hoặc truyền deadline thời gian lịch theo giao thức đã thống nhất và tính đến clock skew.
- Mỗi service chuyển ngân sách nhận được thành deadline đơn điệu cục bộ.
- Trừ thời gian xử lý và truyền mạng khỏi ngân sách trước khi gọi downstream.

Cách này tránh việc mỗi tầng tự đặt lại timeout đầy đủ và làm tổng latency vượt mục tiêu của request.

## 6. Chờ nhóm tác vụ bằng CountDownLatch

`CountDownLatch.await(timeout, unit)` trả về boolean:

- `true`: latch đã về zero trước khi timeout.
- `false`: thời gian chờ kết thúc nhưng latch vẫn chưa về zero.
- `InterruptedException`: thread điều phối bị interrupt trong lúc chờ.

Ví dụ chờ ba thành phần khởi động:

```java
final CountDownLatch started = new CountDownLatch(3);

// Mỗi thành phần gọi started.countDown() sau khi sẵn sàng.

boolean allStarted = started.await(5, TimeUnit.SECONDS);

if (!allStarted) {
    // Một hoặc nhiều thành phần chưa sẵn sàng.
    // Ghi nhận lỗi và bắt đầu fallback/shutdown.
}
```

`countDown()` không chờ và có thể được gọi từ thread hoàn tất thành phần. `await(timeout)` giới hạn thời gian của thread điều phối.

### 6.1. Timeout không cho biết thành phần nào chưa xong

Latch chỉ cho biết bộ đếm đã về zero hay chưa. Nếu cần biết thành phần cụ thể nào chưa sẵn sàng, phải lưu trạng thái hoặc kết quả riêng cho từng thành phần, ví dụ qua `Future`, map trạng thái hoặc một đối tượng kết quả được đồng bộ.

Không suy ra danh sách lỗi từ giá trị `getCount()` một cách thiếu kiểm soát nếu nhiều thành phần vẫn đang thay đổi trạng thái.

### 6.2. Latch không tự hủy các task còn lại

Nếu `await` trả `false`, các task khởi động vẫn có thể đang chạy. Coordinator cần giữ Future của chúng hoặc một cơ chế cancellation khác để yêu cầu dừng theo chính sách. Latch chỉ phối hợp chờ; nó không sở hữu vòng đời task.

## 7. Chờ kết quả Future có giới hạn

`Future.get(timeout, unit)` chờ tối đa thời gian chỉ định để lấy kết quả.

Nó có thể:

- Trả kết quả nếu task hoàn tất.
- Ném `TimeoutException` nếu thời gian hết trước khi có kết quả.
- Ném `ExecutionException` nếu task kết thúc bằng exception.
- Ném `CancellationException` nếu Future đã bị hủy.
- Ném `InterruptedException` nếu thread chờ bị interrupt.

Ví dụ:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return Integer.valueOf(calculate());
    }
});

try {
    Integer result = future.get(2, TimeUnit.SECONDS);
    use(result.intValue());
} catch (TimeoutException ex) {
    future.cancel(true);
    handleSlowTask();
} catch (ExecutionException ex) {
    handleTaskFailure(ex.getCause());
} catch (InterruptedException ex) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
```

Trong ví dụ, timeout dẫn tới yêu cầu hủy. Nếu task không phản ứng với interrupt, nó có thể vẫn chạy; executor cần được quản lý và giám sát riêng.

### 7.1. Đừng biến mọi lỗi thành TimeoutException

`ExecutionException` cho biết task đã kết thúc nhưng lỗi. `CancellationException` cho biết Future đã bị hủy. `InterruptedException` cho biết thread caller bị ngắt. Chỉ `TimeoutException` mới biểu diễn việc caller hết thời gian chờ cho `get`.

Giữ riêng các loại kết quả này giúp logging, retry và chính sách fallback chính xác hơn.

## 8. Chờ nhiều worker tại CyclicBarrier

`CyclicBarrier.await(timeout, unit)` cho phép worker chờ nhau tại một điểm đồng bộ với thời hạn.

Ví dụ:

```java
final CyclicBarrier barrier = new CyclicBarrier(3);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            prepareData();
            barrier.await(5, TimeUnit.SECONDS);
            startParallelPhase();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (BrokenBarrierException ex) {
            handleBarrierFailure(ex);
        } catch (TimeoutException ex) {
            handleBarrierTimeout(ex);
        }
    }
};
```

Nếu một thread timeout hoặc bị interrupt khi chờ, barrier có thể chuyển sang trạng thái broken và các thread đang chờ khác nhận `BrokenBarrierException`.

Điều này khác với `CountDownLatch`: `CyclicBarrier` là điểm rendezvous cho một nhóm thread và có thể được tái sử dụng sau khi barrier được reset theo giao thức phù hợp. Timeout tại một generation cần được xử lý như lỗi phối hợp của cả nhóm.

### 8.1. Không chỉ thread timeout mới cần xử lý

Khi một worker phá vỡ barrier, các worker còn lại cần biết pha làm việc hiện tại không thể tiếp tục bình thường. Không để một nhóm thread tiếp tục giả định tất cả thành viên đã tới điểm đồng bộ.

Nếu dùng `reset()`, cần điều phối rõ generation mới và bảo đảm worker cũ không tiếp tục tác động lên dữ liệu của generation trước.

## 9. Chờ permit bằng Semaphore.tryAcquire

`Semaphore.tryAcquire(timeout, unit)` chờ tối đa thời gian để lấy permit:

```java
Semaphore connections = new Semaphore(20, true);

boolean acquired = connections.tryAcquire(
        500,
        TimeUnit.MILLISECONDS
);

if (!acquired) {
    rejectOrDeferRequest();
    return;
}

try {
    useConnection();
} finally {
    connections.release();
}
```

Nếu hết thời gian mà không lấy được permit, phương thức trả `false`. Nếu bị interrupt trong lúc chờ, nó ném `InterruptedException`.

### 9.1. Chỉ release khi đã acquire thành công

Không gọi `release()` vô điều kiện nếu `tryAcquire` trả `false`. Làm vậy sẽ tăng số permit và phá vỡ giới hạn tài nguyên.

Nếu acquire thành công, đặt phần sử dụng tài nguyên trong `try/finally` để permit được trả lại kể cả khi có exception.

### 9.2. Fairness và timeout

Semaphore có thể được tạo với fairness. Fairness ảnh hưởng thứ tự cấp permit dưới cạnh tranh, nhưng không bảo đảm request sẽ được cấp permit trong một thời gian tối đa. Timeout mới là giới hạn thời gian chờ của caller.

Nếu tài nguyên thực tế là connection pool, nên cân nhắc timeout và chính sách chờ do connection pool cung cấp thay vì tạo một semaphore thứ hai không đồng bộ với số connection thực tế.

## 10. Chờ phần tử hoặc chỗ trống trong BlockingQueue

`BlockingQueue` có hai thao tác timed thường dùng:

- `offer(e, timeout, unit)`: chờ có chỗ để thêm phần tử; trả `false` khi timeout.
- `poll(timeout, unit)`: chờ có phần tử để lấy; trả `null` khi timeout.

Ví dụ producer:

```java
boolean accepted = queue.offer(
        job,
        300,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordBackpressure();
    rejectOrPersist(job);
}
```

Ví dụ consumer:

```java
Job job = queue.poll(1, TimeUnit.SECONDS);

if (job == null) {
    checkIdleOrShutdownState();
} else {
    process(job);
}
```

Timed operation phù hợp khi ứng dụng cần giới hạn backpressure hoặc định kỳ kiểm tra trạng thái khác. Nếu consumer chỉ cần chờ công việc vô thời hạn cho tới khi có phần tử và được quản lý bằng interruption/shutdown, `take()` có thể đơn giản hơn.

Không dùng `isEmpty()` rồi mới `take()` để suy ra chắc chắn sẽ có phần tử. Trạng thái queue có thể thay đổi giữa hai thao tác; hãy dùng trực tiếp thao tác chờ.

## 11. Chờ predicate có thời hạn bằng Condition

Khi trạng thái cần chờ được bảo vệ bởi `Lock`, dùng `Condition.awaitNanos` hoặc overload timed wait.

Mẫu với ngân sách còn lại:

```java
long nanos = TimeUnit.SECONDS.toNanos(2);

lock.lockInterruptibly();
try {
    while (!ready) {
        if (nanos <= 0L) {
            return false;
        }

        nanos = readyCondition.awaitNanos(nanos);
    }

    useReadyState();
    return true;
} finally {
    lock.unlock();
}
```

`awaitNanos` nhả lock khi chờ và lấy lại lock trước khi trả về. Nó có thể thức dậy do signal, interruption, timeout hoặc đánh thức giả. Vì vậy predicate `ready` vẫn phải được kiểm tra trong `while`.

Nếu nhiều bước trong một quy trình cùng chia sẻ deadline, hãy dùng một `Deadline` chung và truyền `remainingNanos()` vào `awaitNanos`, không đặt lại ngân sách ban đầu sau mỗi lần thức dậy.

## 12. Chờ executor kết thúc đúng cách

`ExecutorService.awaitTermination(timeout, unit)` chỉ có ý nghĩa sau khi đã gọi `shutdown()` hoặc `shutdownNow()`.

Trình tự graceful shutdown:

```java
executor.shutdown();

if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
    executor.shutdownNow();

    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        recordWorkersStillRunning();
    }
}
```

- `shutdown()` ngừng nhận task mới nhưng cho task đã submit cơ hội hoàn tất.
- `awaitTermination` chờ executor kết thúc trong thời hạn.
- Nếu hết thời gian, `shutdownNow()` yêu cầu interrupt worker và trả về các task chưa bắt đầu.
- Lần `awaitTermination` thứ hai kiểm tra worker đã thực sự kết thúc chưa.

`shutdownNow()` là yêu cầu dừng best-effort. Nếu task bỏ qua interruption hoặc mắc trong một API không phản ứng với interrupt, executor có thể chưa kết thúc sau timeout thứ hai.

### 12.1. Xử lý interruption khi đang chờ executor

Nếu thread điều phối bị interrupt trong `awaitTermination`, phương thức ném `InterruptedException`. Một mẫu xử lý:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException ex) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Sau khi bắt interruption, khôi phục cờ nếu phương thức không truyền ngoại lệ lên. Nếu cần chờ thêm sau khi đã khôi phục cờ, phải thiết kế lại trình tự cleanup để không vô tình gọi một thao tác interruptible rồi lập tức bị ngắt lần nữa.

## 13. Ví dụ tổng hợp: Future timeout và dừng executor

Ví dụ sau minh họa caller chỉ chờ hai giây. Task có thể chạy lâu hơn, nên khi timeout caller yêu cầu hủy Future. Executor sau đó được shutdown và chờ kết thúc trong một khoảng giới hạn.

Tạo tệp `TimedFutureDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimedFutureDemo {

    private static String performWork() throws InterruptedException {
        Thread.sleep(5000);
        return "completed";
    }

    private static void shutdownAndAwait(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("executor did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<String> future = executor.submit(new Callable<String>() {
            @Override
            public String call() throws Exception {
                return performWork();
            }
        });

        try {
            String result = future.get(2, TimeUnit.SECONDS);
            System.out.println("result=" + result);
        } catch (TimeoutException ex) {
            System.out.println("request timed out; cancellation requested");
            future.cancel(true);
        } catch (ExecutionException ex) {
            System.err.println("task failed: " + ex.getCause());
        } catch (InterruptedException ex) {
            future.cancel(true);
            Thread.currentThread().interrupt();
        } finally {
            shutdownAndAwait(executor);
        }
    }
}
```

Biên dịch và chạy:

```bash
javac TimedFutureDemo.java
java TimedFutureDemo
```

Trong điều kiện task chưa hoàn tất sau hai giây, caller nhận timeout và gọi `cancel(true)`. `Thread.sleep` phản ứng với interruption nên task ví dụ có thể kết thúc sớm. Nếu thay `performWork` bằng một lời gọi I/O hoặc mã tính toán không kiểm tra interrupt, việc hủy có thể không dừng task ngay.

Ví dụ cũng cho thấy timeout của `Future.get` và timeout chờ executor là hai giới hạn riêng. Tổng thời gian shutdown có thể cộng thêm thời gian chờ executor; nếu cần một deadline end-to-end duy nhất, hãy tính remaining từ cùng một `Deadline` cho cả hai giai đoạn.

## 14. Lan truyền deadline qua nhiều tầng

Trong hệ thống nhiều tầng, mỗi tầng thường gọi một tầng khác. Nếu mọi tầng đặt timeout riêng bằng toàn bộ ngân sách ban đầu, tổng thời gian có thể tăng theo số tầng.

Ví dụ request có ngân sách 2 giây:

```text
API Gateway       Service A       Service B       Database
    |                 |               |               |
    |---- 2s -------->|               |               |
    |                 |---- 2s ------>|               |
    |                 |               |---- 2s ------>|
    |                 |               |               |
    |<----------- tổng thời gian có thể vượt 2s -------|
```

Cách phối hợp tốt hơn:

1. Gateway xác định ngân sách tổng.
2. Mỗi service nhận ngân sách còn lại.
3. Service trừ thời gian xử lý nội bộ trước khi gọi downstream.
4. Nếu remaining đã hết, service không bắt đầu một lời gọi mới.
5. Mỗi client I/O đặt timeout phù hợp với ngân sách còn lại.
6. Khi timeout, service chọn retry, fallback hoặc trả lỗi theo chính sách.

Retry cũng phải tiêu thụ cùng ngân sách. Không khởi động lại timeout đầy đủ cho mỗi lần retry; nếu làm vậy, một request có thể kéo dài rất lâu dù mỗi lần gọi riêng đều có timeout.

### 14.1. Timeout downstream phải nhỏ hơn hoặc bằng remaining

Nếu service còn 400 ms trong deadline, không nên gọi database với timeout 2 giây. Hãy chuyển phần ngân sách còn lại sang driver/client và giữ một phần nhỏ cho xử lý response, cleanup và trả kết quả nếu kiến trúc cần.

Timeout ở tầng ứng dụng không tự hủy socket hoặc query. Dùng timeout đúng trên HTTP client, JDBC driver, RPC framework hoặc thư viện I/O đang thực hiện công việc.

### 14.2. Retry chỉ khi còn ngân sách và lỗi có thể retry

Trước mỗi retry:

- Kiểm tra remaining.
- Xác định lỗi có tính tạm thời hay là lỗi nghiệp vụ.
- Bảo đảm thao tác có thể retry an toàn hoặc idempotent.
- Áp dụng backoff phù hợp nhưng không vượt deadline.
- Giới hạn số lần thử để tránh tạo tải dây chuyền.

Retry vô hạn hoặc retry với timeout reset có thể biến một sự cố cục bộ thành quá tải toàn hệ thống.

## 15. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng chờ vô hạn cho dependency có thể treo | Thread và tài nguyên bị giữ không giới hạn | Chọn timeout phù hợp |
| Reset timeout đầy đủ ở mỗi bước | Tổng thời gian vượt deadline request | Dùng deadline chung và remaining |
| Nghĩ `Future.get(timeout)` tự dừng task | Task có thể tiếp tục chạy trong executor | Gọi cancel theo chính sách và thiết kế task hợp tác |
| Nghĩ `cancel(true)` luôn dừng ngay | Task bỏ qua interrupt vẫn chạy | Kiểm tra interruption và đặt timeout ở API I/O |
| Chuyển mọi exception thành timeout | Mất thông tin lỗi task, cancellation và interruption | Giữ riêng từng loại ngoại lệ |
| Bỏ qua boolean từ `CountDownLatch.await` | Tiếp tục dù thành phần chưa sẵn sàng | Xử lý nhánh `false` |
| Bỏ qua `false` từ `Semaphore.tryAcquire` | Dùng tài nguyên dù chưa có permit | Từ chối, defer hoặc fallback |
| Release semaphore khi acquire thất bại | Tăng permit sai và phá giới hạn | Chỉ release sau acquire thành công |
| Coi `null` từ timed queue poll là interruption | Nhầm timeout với tín hiệu dừng | Phân biệt `null` và `InterruptedException` |
| Quên `shutdown()` trước `awaitTermination` | Executor chưa vào giai đoạn chờ kết thúc | Shutdown trước rồi await |
| Dùng nanoTime như timestamp liên dịch vụ | Mốc thời gian giữa process không tương thích | Truyền remaining duration hoặc wall-clock deadline có quy ước |
| Retry với timeout mới đầy đủ | Một request có thể kéo dài vô hạn | Retry trong ngân sách tổng |
| Timeout rồi bỏ Future và quên cleanup | Task có thể giữ worker/connection | Cancel, đóng tài nguyên và giám sát executor |
| Chỉ đặt timeout ở caller, không đặt timeout I/O | Thread có thể mắc trong lời gọi I/O không phản ứng interrupt | Cấu hình timeout ở client/driver |
| Dùng một timeout chung cho mọi dependency | Tài nguyên và độ trễ khác nhau bị xử lý sai | Chọn budget theo SLA và đặc tính từng dependency |

## 16. Checklist thiết kế timeout

Trước khi đưa một luồng phối hợp vào production, hãy trả lời:

1. Điều kiện nào đang được chờ?
2. Có API timed phù hợp hay cần xây dựng deadline ở tầng gọi?
3. Timeout được tính cho một thao tác hay toàn bộ request?
4. Mỗi bước có dùng remaining từ cùng deadline không?
5. Hết timeout thì trả lỗi, fallback, retry hay bỏ request?
6. Task đang chạy có cần cancellation không?
7. Task có phản ứng với interruption không?
8. Tài nguyên nào cần đóng trong `finally`?
9. API I/O bên ngoài có timeout riêng không?
10. Interruption có được truyền lên hoặc khôi phục đúng cách không?
11. Executor có được shutdown và kiểm tra termination không?
12. Retry có giới hạn và có an toàn với side effect không?
13. Metric nào được ghi: timeout count, latency, cancellation, task vẫn chạy sau timeout?
14. Deadline có được truyền qua các tầng mà không reset ngân sách không?

Timeout nên là một phần của hợp đồng vận hành: caller biết mình chờ bao lâu, hệ thống biết phải làm gì khi hết thời gian và tài nguyên được giải phóng theo một trình tự xác định.

## 17. Bài tập tự kiểm tra

1. `CountDownLatch.await(2, SECONDS)` trả về gì khi latch chưa về zero sau hai giây?
2. `Future.get(2, SECONDS)` ném ngoại lệ nào khi task chưa hoàn tất?
3. Sau `TimeoutException` từ `Future.get`, task có tự dừng không?
4. `Future.cancel(true)` yêu cầu điều gì đối với thread đang chạy task?
5. Vì sao cancellation không phải rollback?
6. `CyclicBarrier.await(timeout, unit)` có thể ảnh hưởng các thread đang chờ khác như thế nào?
7. `Semaphore.tryAcquire(timeout, unit)` trả `false` trong tình huống nào?
8. Vì sao chỉ release permit sau khi acquire thành công?
9. `BlockingQueue.poll(timeout, unit)` trả gì khi hết thời gian?
10. `ExecutorService.awaitTermination` nên được gọi sau thao tác nào?
11. Vì sao dùng `System.nanoTime()` cho timeout tương đối?
12. Vì sao không gửi một giá trị nanoTime từ service này sang service khác?
13. Một request có ba bước, mỗi bước đặt timeout 3 giây. Tổng thời gian có thể vượt 3 giây không?
14. Khi nào cần cấu hình timeout ngay trong HTTP client hoặc JDBC driver?
15. Vì sao retry phải dùng ngân sách còn lại của deadline tổng?

**Gợi ý đáp án:**

1. Trả `false`.
2. `TimeoutException`.
3. Không. Future có thể tiếp tục chạy.
4. Yêu cầu hủy và có thể interrupt thread thực thi nếu task đang chạy.
5. Side effect đã xảy ra không tự được hoàn tác.
6. Barrier có thể chuyển sang broken và các waiter khác nhận `BrokenBarrierException`.
7. Hết thời gian mà chưa lấy được permit.
8. Release khi chưa acquire sẽ làm tăng permit sai.
9. Trả `null`.
10. Sau `shutdown()` hoặc `shutdownNow()`.
11. Vì nó đo thời gian trôi qua, không phụ thuộc điều chỉnh đồng hồ lịch.
12. Vì mốc nanoTime không phải timestamp dùng chung giữa process.
13. Có thể lên gần 9 giây nếu mỗi bước chờ hết timeout riêng.
14. Khi công việc bên trong client/driver có thể tiếp tục dù caller timeout hoặc thread bị interrupt.
15. Để tổng thời gian request không vượt ngân sách đã cam kết.

## 18. Tài liệu tham khảo

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get` có timeout, cancellation và trạng thái task.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): chờ nhóm tác vụ với thời hạn.
- [Java SE API — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): rendezvous và timeout của barrier.
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): timed permit acquisition.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): timed offer/poll và phối hợp producer/consumer.
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): timed await và interruption.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown và awaitTermination.
- [Java SE API — System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): đo elapsed time bằng đồng hồ đơn điệu.

**Ghi nhớ:** Timeout giới hạn thời gian caller chờ; interruption là tín hiệu yêu cầu thread hợp tác dừng; cancellation là yêu cầu hủy tác vụ. Dùng API timed phù hợp với điều kiện cần chờ, chia sẻ một deadline bằng `System.nanoTime()` cho toàn bộ request, truyền remaining qua từng bước và đặt timeout cả ở API I/O bên ngoài. Khi hết thời gian, chọn rõ fallback, cancellation, cleanup và chính sách retry; đừng giả định timeout tự dừng công việc đang chạy.
