# Xây dựng luồng xử lý có BlockingQueue và ExecutorService

## 1. Bối cảnh bài thực hành tổng hợp

Một dịch vụ nhận nhiều công việc độc lập: kiểm tra giao dịch, chuyển đổi bản ghi hoặc xử lý yêu cầu gửi đến từ hệ thống khác. Công việc được tạo ra nhanh hơn tốc độ một thread có thể xử lý. Nếu tạo thread mới cho từng công việc hoặc giữ mọi công việc trong một danh sách không giới hạn, ứng dụng dễ gặp quá nhiều thread, hàng đợi phình to và tăng độ trễ khi quá tải.

Giải pháp nền tảng là mô hình **producer–consumer**:

- **Producer** tạo công việc và đưa vào một hàng đợi có sức chứa hữu hạn.
- **`BlockingQueue`** giữ công việc chưa được xử lý, đồng thời tạo cơ chế chờ/backpressure.
- **Consumer** lấy công việc khỏi hàng đợi và xử lý.
- **`ExecutorService`** quản lý vòng đời các worker thread thay vì tạo thread thủ công cho từng phần tử.
- **`Future`** giúp bên điều phối biết các worker đã kết thúc hay gặp lỗi.
- Các kiểu `AtomicBoolean`, `AtomicInteger` và `AtomicLong` dùng để truyền trạng thái và cộng số liệu giữa các thread an toàn.

Đây đều là những nền tảng đồng thời xuất hiện từ Java 5 và **vẫn có giá trị trong Java hiện đại**. Bài học không dùng API quản lý thread đã lỗi thời, không dựa vào `Thread.stop()` và không đánh đồng `shutdownNow()` với khả năng hủy cưỡng bức mọi tác vụ.

Bài thực hành tạo một chương trình Java chạy độc lập: đưa 60 công việc vào `ArrayBlockingQueue` có capacity 8, sử dụng 3 consumer chạy trong `ExecutorService`, nhân đôi giá trị mỗi công việc và cộng kết quả.

## 2. Mục tiêu và tiêu chí nghiệm thu

Sau khi hoàn thành, bạn cần có thể:

1. Giải thích cách `BlockingQueue` phối hợp producer và consumer.
2. Phân biệt `put/take` với `offer/poll` và các biến thể timeout.
3. Chọn queue có giới hạn để tránh backlog tăng vô hạn.
4. Khởi tạo và quản lý nhóm worker qua `ExecutorService`.
5. Xử lý trạng thái producer kết thúc mà không để consumer chờ mãi.
6. Sử dụng `Future.get()` để nhận lỗi và xác nhận worker đã hoàn tất.
7. Thiết lập timeout, cancellation và quy trình shutdown.
8. Diễn giải happens-before và visibility giữa các thread.
9. Phân biệt throughput, concurrency và độ dài queue.
10. Viết kiểm thử cho thành công, quá tải, lỗi xử lý và interrupt.

**Kết quả đúng** của chương trình mẫu: nhận và xử lý đủ 60 công việc; mỗi công việc có giá trị bằng ID từ 1 đến 60; tổng sau khi nhân đôi là `3660`. Thứ tự consumer xử lý không được đảm bảo nhưng tổng phải chính xác.

## 3. Kiến trúc producer–queue–consumer

```mermaid
flowchart LR
    P["Producer: main thread"] -->|offer(timeout)| Q["ArrayBlockingQueue<br/>capacity = 8"]
    Q -->|poll(timeout)| C1["Worker 1"]
    Q -->|poll(timeout)| C2["Worker 2"]
    Q -->|poll(timeout)| C3["Worker 3"]
    C1 --> A["Atomic counters"]
    C2 --> A
    C3 --> A
    E["ExecutorService: fixed pool 3"] -.-> C1
    E -.-> C2
    E -.-> C3
    F["Future results + deadline"] -.-> E
```

Hàng đợi là ranh giới giữa tốc độ sinh và tốc độ xử lý công việc:

- Khi consumer nhanh, hàng đợi thường trống; `poll(timeout)` đợi mà không bận CPU.
- Khi producer nhanh, hàng đợi dần đầy; `offer(timeout)` có thể phải chờ có chỗ trống.
- Nếu hệ thống không giải phóng được chỗ trống trong thời gian quy định, producer nhận thất bại và áp dụng chính sách từ chối thay vì giữ thêm công việc không giới hạn.
- Khi producer báo đã hoàn tất và hàng đợi đã rỗng, consumer có thể thoát.

Trong chương trình, producer chạy ngay ở main thread. Ba tác vụ consumer chạy trong pool cố định; không đưa từng `Job` vào `ExecutorService.submit()`. Nhờ vậy, queue có giới hạn là nơi duy nhất chứa backlog các công việc của bài thực hành.

## 4. BlockingQueue cung cấp những thao tác nào?

`BlockingQueue<E>` thuộc `java.util.concurrent`. Các method thông dụng có semantics khác nhau khi queue đầy hoặc rỗng.

| Mục đích | Không chờ | Chờ không giới hạn | Chờ tối đa |
| --- | --- | --- | --- |
| Thêm phần tử | `add(e)` (có thể ném exception), `offer(e)` (trả false) | `put(e)` | `offer(e, timeout, unit)` |
| Lấy phần tử | `remove()` (có thể ném exception), `poll()` (trả null) | `take()` | `poll(timeout, unit)` |

Với thiết kế có chính sách timeout, ta dùng:

```java
boolean accepted =
        queue.offer(job, 2, TimeUnit.SECONDS);

Job job = queue.poll(200, TimeUnit.MILLISECONDS);
```

Các method có thể ném `InterruptedException` khi đang chờ. Đây là một phần của hợp đồng hủy/chấm dứt tác vụ, không phải lỗi nên lờ đi.

`BlockingQueue` không chấp nhận phần tử `null`. Điều này giúp `poll()` dùng `null` làm tín hiệu không lấy được phần tử trước khi timeout. Không dùng `null` làm sentinel dừng worker.

## 5. Chọn ArrayBlockingQueue và dung lượng hàng đợi

`ArrayBlockingQueue<E>` là queue có capacity cố định ngay khi khởi tạo:

```java
BlockingQueue<Job> queue =
        new ArrayBlockingQueue<Job>(8);
```

Với capacity 8, tối đa 8 `Job` nằm trong queue tại một thời điểm. Các job đã được consumer lấy khỏi queue đang xử lý và không còn tính vào số phần tử trong queue. Vì vậy, giới hạn **tổng in-flight** phải tính cả queue và số worker đang chạy.

Các lựa chọn queue khác vẫn được sử dụng hiện nay:

| Queue | Tính chất | Khi nào phù hợp |
| --- | --- | --- |
| `ArrayBlockingQueue` | Capacity cố định, dựa trên mảng | Giới hạn backlog rõ ràng, dễ kiểm soát bộ nhớ |
| `LinkedBlockingQueue` | Có thể cấu hình capacity; mặc định rất lớn | Khi muốn queue liên kết và đặt capacity tường minh |
| `SynchronousQueue` | Không giữ phần tử; bàn giao trực tiếp | Khi producer cần consumer nhận ngay |
| `PriorityBlockingQueue` | Ưu tiên theo comparator; không phải queue bounded theo số phần tử | Khi có chính sách ưu tiên và admission control riêng |

Không coi queue “unbounded” là vô hạn bộ nhớ thực tế: heap vẫn hữu hạn, và backlog quá dài có thể gây `OutOfMemoryError`. Đối với dữ liệu từ mạng hoặc tải không tin cậy, luôn chọn giới hạn backlog và cơ chế từ chối phù hợp.

`ArrayBlockingQueue` có tùy chọn fairness, nhưng fairness không mặc định làm throughput tốt hơn. Không nên bật theo thói quen nếu chưa đo contention và yêu cầu fairness.

## 6. Vì sao dùng ExecutorService thay vì tự tạo Thread?

`ExecutorService` tách việc **định nghĩa tác vụ** khỏi việc **quản lý thread**. Nó có những khả năng quan trọng:

- Chạy một tập `Runnable`/`Callable` bằng worker có thể tái sử dụng.
- Cấp `Future` để chờ kết quả, nhận lỗi và gửi yêu cầu hủy.
- Nhận lệnh `shutdown()` hoặc `shutdownNow()` để kết thúc vòng đời pool.
- `awaitTermination()` giúp chờ các tác vụ còn lại hoàn thành có giới hạn thời gian.

Ví dụ:

```java
ExecutorService workers =
        Executors.newFixedThreadPool(3);
```

Đoạn code tạo pool cố định 3 worker. Trong bài này, ta **submit đúng 3 consumer task sống lâu**, không liên tục submit mỗi công việc phát sinh. Điều đó rất quan trọng: `newFixedThreadPool` có hàng đợi nội bộ không giới hạn theo cấu hình thông thường; nếu đẩy hàng triệu `Job` trực tiếp vào `submit()`, queue bên trong executor có thể tích lũy công việc không kiểm soát.

Vì vậy, phần backlog của pipeline này được giới hạn bởi `ArrayBlockingQueue`; executor chỉ chạy số consumer cố định.

## 7. Hợp đồng của Job và kết quả xử lý

Mỗi công việc gồm:

- `id`: định danh để đối chiếu khi debug.
- `value`: giá trị nguyên đầu vào.

Kết quả xử lý giả lập bằng `value * 2`. Với `id` chạy từ 1 đến 60, tổng mong đợi:

\[
2 \times \sum_{i=1}^{60} i = 2 \times \frac{60 \times 61}{2} = 3660
\]

`Job` là đối tượng bất biến: tất cả field là `final`, khởi tạo trong constructor, không có setter. Consumer không sửa `Job` đang được truyền giữa các thread.

Ví dụ là công việc CPU rất nhỏ kết hợp `Thread.sleep()` để mô phỏng latency của I/O. Trong ứng dụng thật, `process(job)` có thể gọi database, viết file hoặc thực hiện transformation; cần thêm timeout tương ứng với từng dependency.

## 8. Quyết định về chính sách hoàn thành pipeline

Có nhiều cách báo consumer rằng producer đã hết dữ liệu:

- Đưa một **poison pill** riêng cho từng consumer.
- Đóng channel/stream bằng abstraction có khái niệm completion.
- Dùng một trạng thái producer đã kết thúc và cho consumer `poll(timeout)`, sau đó thoát khi không còn job.

Bài thực hành dùng cách thứ ba với `AtomicBoolean producerDone`.

Quy tắc:

1. Producer chỉ đặt `producerDone = true` **sau khi không còn thêm job**.
2. Consumer lấy được job thì xử lý.
3. Nếu `poll()` trả `null`, consumer kiểm tra `producerDone` và `queue.isEmpty()`.
4. Khi producer đã kết thúc và queue rỗng, consumer thoát.
5. Điều phối dùng `Future.get()` để xác nhận consumer thực sự hoàn tất, thay vì chỉ tin cờ.

Cách này phù hợp với **một producer được điều phối trực tiếp** và không có nguồn nào thêm job sau lúc đặt cờ. Với nhiều producer, cần cơ chế đếm producer còn hoạt động hoặc protocol đóng queue; một cờ đơn có thể làm consumer thoát sớm.

## 9. Chương trình Java hoàn chỉnh

Tạo một file tên `BoundedPipelineDemo.java`. Đoạn code dùng cú pháp tương thích Java 5, đồng thời sử dụng các API concurrency vẫn được hỗ trợ trong JDK hiện đại.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public final class BoundedPipelineDemo {

    private static final int JOB_COUNT = 60;
    private static final int WORKER_COUNT = 3;
    private static final int QUEUE_CAPACITY = 8;

    private static final class Job {
        final int id;
        final long value;

        Job(int id, long value) {
            this.id = id;
            this.value = value;
        }
    }

    public static void main(String[] args) throws Exception {
        final BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(QUEUE_CAPACITY);

        final AtomicBoolean producerDone = new AtomicBoolean(false);
        final AtomicReference<Throwable> firstFailure =
                new AtomicReference<Throwable>();

        final AtomicInteger processed = new AtomicInteger();
        final AtomicLong doubledSum = new AtomicLong();

        ExecutorService executor =
                Executors.newFixedThreadPool(WORKER_COUNT);

        List<Future<Integer>> workers =
                new ArrayList<Future<Integer>>();

        long startNanos = System.nanoTime();
        boolean succeeded = false;

        try {
            // Chỉ submit số consumer cố định.
            for (int i = 0; i < WORKER_COUNT; i++) {
                workers.add(executor.submit(
                        newConsumer(queue, producerDone,
                                firstFailure, processed, doubledSum)));
            }

            // Producer chạy ở main thread: tạo 60 job.
            for (int id = 1; id <= JOB_COUNT; id++) {
                if (firstFailure.get() != null) {
                    throw new IllegalStateException(
                            "Consumer failed", firstFailure.get());
                }

                Job job = new Job(id, id);

                // Chờ tối đa 2 giây để được nhận vào queue.
                boolean accepted =
                        queue.offer(job, 2, TimeUnit.SECONDS);

                if (!accepted) {
                    throw new TimeoutException(
                            "Queue full when submitting job " + id);
                }
            }

            // Không còn nguồn nào đưa job vào queue.
            producerDone.set(true);

            // Deadline dùng chung cho toàn bộ Future.get().
            long waitStart = System.nanoTime();
            long waitBudget = TimeUnit.SECONDS.toNanos(15);
            int completedByWorkers = 0;

            for (Future<Integer> future : workers) {
                long elapsed = System.nanoTime() - waitStart;
                long remaining = waitBudget - elapsed;

                if (remaining <= 0L) {
                    throw new TimeoutException(
                            "Consumers did not finish in time");
                }

                completedByWorkers +=
                        future.get(remaining, TimeUnit.NANOSECONDS);
            }

            if (firstFailure.get() != null) {
                throw new IllegalStateException(
                        "Consumer failed", firstFailure.get());
            }

            if (processed.get() != JOB_COUNT ||
                    completedByWorkers != JOB_COUNT) {
                throw new IllegalStateException(
                        "Missing or duplicate processed jobs");
            }

            // Kiểm tra kết quả tính toán của ví dụ.
            if (doubledSum.get() != 3660L) {
                throw new IllegalStateException(
                        "Unexpected sum: " + doubledSum.get());
            }

            long elapsedNanos = System.nanoTime() - startNanos;

            System.out.printf(Locale.US,
                    "OK: accepted=%d, processed=%d, " +
                    "doubledSum=%d, elapsedMs=%.2f%n",
                    JOB_COUNT,
                    processed.get(),
                    doubledSum.get(),
                    elapsedNanos / 1_000_000.0);

            succeeded = true;

        } finally {
            // Thông báo dừng sinh job kể cả khi producer lỗi.
            producerDone.set(true);

            if (!succeeded) {
                // Yêu cầu interrupt những consumer còn chạy.
                for (Future<Integer> future : workers) {
                    future.cancel(true);
                }
            }

            shutdownExecutor(executor);
        }
    }

    private static Callable<Integer> newConsumer(
            final BlockingQueue<Job> queue,
            final AtomicBoolean producerDone,
            final AtomicReference<Throwable> firstFailure,
            final AtomicInteger processed,
            final AtomicLong doubledSum) {

        return new Callable<Integer>() {
            public Integer call() throws Exception {
                int localCount = 0;

                try {
                    while (true) {
                        if (firstFailure.get() != null) {
                            throw new IllegalStateException(
                                    "Another consumer has failed");
                        }

                        Job job = queue.poll(
                                200, TimeUnit.MILLISECONDS);

                        if (job == null) {
                            // Không còn job và producer đã dừng.
                            if (producerDone.get() && queue.isEmpty()) {
                                return Integer.valueOf(localCount);
                            }
                            continue;
                        }

                        long output = transform(job);

                        doubledSum.addAndGet(output);
                        processed.incrementAndGet();
                        localCount++;
                    }
                } catch (RuntimeException failure) {
                    firstFailure.compareAndSet(null, failure);
                    throw failure;
                }
            }
        };
    }

    private static long transform(Job job)
            throws InterruptedException {

        // Mô phỏng thao tác I/O ngắn, có thể bị interrupt.
        Thread.sleep(10L);
        return job.value * 2L;
    }

    private static void shutdownExecutor(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Some workers did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Đây là ví dụ tự chứa, không cần dependency ngoài JDK. Các method `Math.addExact()`, lambda, stream hay virtual thread không cần thiết để hiểu bài; code dùng đúng các primitive Java 5 còn áp dụng.

**Giới hạn có chủ đích của ví dụ:** `transform()` luôn thành công nếu không bị interrupt, nên nhánh lỗi consumer được thiết kế để minh họa propagation mà không chủ động kích hoạt trong dữ liệu mẫu. Với hệ thống thật, lỗi nghiệp vụ cần phân loại retryable/permanent, có retry budget và dead-letter strategy chứ không chỉ hủy toàn pipeline.

## 10. Biên dịch và chạy

Dùng JDK hiện đại để biên dịch file nguồn:

```text
javac -encoding UTF-8 BoundedPipelineDemo.java
java BoundedPipelineDemo
```

Kết quả có dạng:

```text
OK: accepted=60, processed=60, doubledSum=3660, elapsedMs=215.64
```

Giá trị `elapsedMs` chỉ minh họa. Nó biến đổi theo máy chạy, mức tải CPU, scheduler và thời gian chờ `Thread.sleep()`. Không dùng số thời gian mẫu làm chuẩn benchmark.

Các điều kiện **phải đúng mỗi lần chạy thành công**:

- `accepted = 60` vì producer đã đưa toàn bộ job vào queue.
- `processed = 60` vì không có job nào bị mất hoặc xử lý thiếu.
- `doubledSum = 3660` theo công thức toán học.
- Mọi `Future` consumer đều kết thúc.
- Executor được shutdown và tài nguyên worker được giải phóng.

**Thứ tự xử lý job và thứ tự consumer hoàn thành không xác định.** Chỉ tổng và số lượng là kết quả ổn định.

## 11. Vì sao gọi offer(timeout) thay vì put()?

`put(job)` chờ tới khi có chỗ trống, trừ khi bị interrupt. Nếu mọi consumer bị block vĩnh viễn ở I/O hoặc chết vì lỗi, producer có thể tiếp tục đợi ở `put()` mà không có giới hạn thời gian nghiệp vụ.

Trong ví dụ:

```java
boolean accepted = queue.offer(job, 2, TimeUnit.SECONDS);

if (!accepted) {
    throw new TimeoutException("Backpressure timeout");
}
```

Khi queue đầy quá hai giây, chương trình chọn **fail-fast**: từ chối tiếp tục nhận job, báo lỗi và cleanup.

Trong production có thể dùng chính sách khác:

- Retry có backoff và giới hạn tổng thời gian.
- Trả HTTP 429/503 với retry policy phù hợp.
- Dừng đọc tạm thời từ upstream khi giao thức cho phép.
- Ghi vào durable broker nếu công việc cần được lưu bền vững.
- Chuyển sang hàng đợi lưu đĩa có giới hạn.

Không dùng `offer(job)` rồi bỏ qua giá trị false, vì sẽ làm mất công việc âm thầm. Không tăng capacity cho tới khi hết memory để tránh queueing; throughput xử lý thực tế phải được đo trước.

## 12. Vì sao consumer dùng poll(timeout) thay vì take()?

`take()` chờ đến khi có job hoặc bị interrupt. Nếu không có sentinel hoặc cơ chế đóng kênh, consumer có thể chờ mãi khi producer đã kết thúc.

Ở đây:

```java
Job job = queue.poll(200, TimeUnit.MILLISECONDS);

if (job == null) {
    if (producerDone.get() && queue.isEmpty()) {
        return Integer.valueOf(localCount);
    }
    continue;
}
```

Timeout 200 ms giúp consumer định kỳ kiểm tra tín hiệu hoàn tất. Việc `poll(timeout)` chờ bằng cơ chế blocking của queue, không phải vòng lặp bận. Tuy vậy, nó có độ trễ phát hiện kết thúc tối đa khoảng một chu kỳ poll trong điều kiện bình thường.

Có thể chọn timeout ngắn hoặc dài hơn theo yêu cầu shutdown và overhead. Nếu cần consumer thức dậy ngay khi đóng luồng, cân nhắc protocol sentinel hoặc abstraction channel có tính năng close/cancel rõ ràng.

Lưu ý mẫu có đúng một producer và không thêm job sau khi đặt `producerDone`. Nếu vi phạm hợp đồng đó, consumer có thể nhìn thấy queue trống rồi thoát trước khi job mới được thêm.

## 13. Future giúp nhận kết quả và lỗi như thế nào?

`ExecutorService.submit(Callable<T>)` trả về `Future<T>`. Nó cho phép:

- `get()`: chờ vô hạn cho tới khi tác vụ hoàn tất, hoặc ném lỗi.
- `get(timeout, unit)`: chờ tối đa thời lượng chỉ định.
- `cancel(true)`: yêu cầu interrupt tác vụ đang chạy.
- `isDone()`: biết tác vụ đã kết thúc, bao gồm thành công, lỗi hoặc hủy.

Trong bài, mỗi consumer trả về số job nó đã xử lý. Điều phối cộng các số đó để đối chiếu với bộ đếm atomic chung. Nếu consumer ném exception, `Future.get()` ném `ExecutionException` và giữ nguyên nguyên nhân trong `getCause()`.

`Future.get()` không đảm bảo task đã có kết quả hợp lệ chỉ vì `isDone() == true`: task có thể bị hủy hoặc kết thúc do lỗi. Hãy gọi `get()` và xử lý `ExecutionException`, `CancellationException`, `TimeoutException` và `InterruptedException` theo contract.

## 14. Một deadline tổng thay vì timeout riêng cho từng Future

Nếu có 100 Future và gọi `get(10, SECONDS)` cho từng cái, tổng thời gian chờ trong trường hợp xấu có thể lớn hơn nhiều so với 10 giây.

Code mẫu dùng một ngân sách chung:

```java
long start = System.nanoTime();
long budget = TimeUnit.SECONDS.toNanos(15);

for (Future<Integer> future : workers) {
    long remaining = budget - (System.nanoTime() - start);

    if (remaining <= 0) {
        throw new TimeoutException("Overall deadline exceeded");
    }

    future.get(remaining, TimeUnit.NANOSECONDS);
}
```

`System.nanoTime()` dùng để đo elapsed time trong cùng JVM; không phải timestamp lịch. Phép trừ dựa trên hiệu hai lần đọc phù hợp cho thời lượng thực tế ngắn hơn giới hạn của `long`.

Deadline bao gồm **thời gian đợi các consumer sau khi producer đã hoàn tất**, không bao gồm thời gian producer bị backpressure trong ví dụ. Nếu yêu cầu hệ thống là “toàn bộ pipeline phải hoàn thành trong 15 giây”, đặt mốc deadline từ đầu request và dùng cùng ngân sách cho cả offer và Future.get.

## 15. Visibility và happens-before của BlockingQueue

Java Memory Model quy định các cơ chế đồng bộ giúp thread nhìn thấy dữ liệu do thread khác công bố.

Với `BlockingQueue`, các hành động của producer **trước khi đưa** một object vào queue happen-before các hành động của consumer **sau khi lấy** object đó khỏi queue. Điều này giúp công bố trạng thái của `Job` đúng cách mà không cần tự đặt một lock quanh mọi field của job.

Ngoài ra:

- `Job` sử dụng các trường `final` và không bị sửa sau constructor.
- `AtomicBoolean` đảm bảo visibility khi producer báo hoàn tất.
- `AtomicInteger` và `AtomicLong` cung cấp phép đọc/cập nhật atomic theo hợp đồng API.
- Các hành động của task hoàn tất happen-before bên gọi `Future.get()` đọc kết quả sau khi lấy được thành công.

Không nên suy diễn rằng một cặp phép đọc `processed.get()` và `doubledSum.get()` luôn tạo ra **snapshot nhất quán tại cùng thời điểm** nếu consumer vẫn đang chạy. Ví dụ có thể đã cập nhật tổng trước khi cập nhật số lượng. Sau khi tất cả Future đã hoàn tất, các giá trị là kết quả cuối và có thể đối chiếu an toàn.

## 16. Atomic counter khác gì synchronized collection?

`AtomicInteger` và `AtomicLong` phù hợp với những phép cập nhật đơn giản như `incrementAndGet()` và `addAndGet()`. Chúng không tự khiến mọi phép tính liên quan đến nhiều biến trở thành một transaction.

Nếu mỗi worker cập nhật chung `HashMap` hoặc `ArrayList` không đồng bộ, vẫn có race condition; atomic counter riêng lẻ không bảo vệ cấu trúc dữ liệu đó.

Trong pipeline mẫu, worker chỉ cập nhật các atomic và giữ state cục bộ `localCount`. Nếu cần phân nhóm kết quả theo kênh hoặc trạng thái:

- Có thể dùng `ConcurrentHashMap` và các phép cập nhật phù hợp.
- Có thể để mỗi worker trả về một kết quả tổng hợp bất biến, rồi merge trên main thread sau `Future.get()`.
- Có thể dùng một aggregator consumer chuyên trách, với queue riêng và chính sách backpressure.

Cách thứ hai thường dễ kiểm thử khi kết quả là map hoặc báo cáo phức tạp. Không đặt một `synchronized` toàn cục quanh mọi job nếu làm mất lợi ích xử lý song song.

## 17. Interruption và cancellation đúng cách

`InterruptedException` là tín hiệu phổ biến để tác vụ biết một thread bị yêu cầu dừng trong khi đang chờ. Các thao tác `poll(timeout)` và `Thread.sleep()` trong ví dụ đều có thể bị interrupt.

Trong `Callable.call()`, method khai báo `throws Exception` nên `InterruptedException` được truyền ra cho executor ghi nhận trạng thái lỗi/hủy của Future. Không bắt exception rồi tiếp tục lặp vô hạn như chưa có tín hiệu dừng.

Nếu cần bắt để cleanup trong worker:

```java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Thoát theo chính sách shutdown.
    return;
}
```

Trong ví dụ khác có method không thể ném `InterruptedException`, sau khi bắt cần khôi phục interrupt flag nếu không xử lý tín hiệu ở tầng đó.

`Future.cancel(true)` và `ExecutorService.shutdownNow()` **yêu cầu** interrupt; chúng không thể bảo đảm dừng công việc đang giữ lock, vòng lặp CPU không kiểm tra interrupt hoặc I/O không hỗ trợ hủy. Thiết kế production cần timeout của dependency và khả năng hủy hợp tác.

## 18. Quy trình shutdown an toàn

`ExecutorService` dùng thread không tự biến mất chỉ vì main method đã tạo xong công việc. Cần kết thúc vòng đời executor:

1. Ngừng chấp nhận công việc mới.
2. Ra tín hiệu producer đã kết thúc hoặc hủy.
3. Khi thành công, chờ consumer xử lý hết queue và lấy kết quả Future.
4. Gọi `shutdown()` để không nhận thêm task.
5. Chờ `awaitTermination(timeout, unit)`.
6. Nếu quá hạn, gọi `shutdownNow()` và kiểm tra việc worker đã dừng.
7. Nếu thread điều phối bị interrupt, yêu cầu dừng, khôi phục interrupt flag và thoát theo policy.

Mẫu `shutdownExecutor()` trong code áp dụng chuỗi này với giới hạn thời gian. Nếu không thể dừng một tác vụ bị kẹt trong thư viện bên ngoài, cần có runbook để xử lý cấp process và xác định nguồn gây treo.

Không dùng `Thread.stop()`, `Thread.suspend()` hoặc `Thread.resume()`. Các cách này đã lỗi thời và có thể phá invariant của chương trình.

Trên JDK hiện đại, `ExecutorService` có các tiện ích quản lý lifecycle bổ sung; dù dùng cú pháp nào, phải hiểu rằng đóng executor thường liên quan tới việc chờ hoặc hủy các task đang chạy. Mã ví dụ vẫn dùng lifecycle tường minh để làm rõ mục tiêu học tập.

## 19. Poison pill: một thiết kế thay thế

Một thiết kế khác là producer đưa một sentinel đặc biệt vào queue sau khi hết việc:

```java
final Job poisonPill = new Job(-1, -1L);

for (int i = 0; i < workerCount; i++) {
    queue.put(poisonPill);
}
```

Consumer gặp đúng object sentinel thì dừng:

```java
Job job = queue.take();

if (job == poisonPill) {
    return;
}

process(job);
```

Đây là **minh họa rút gọn**, không phải phương thức thay thế có thể dán trực tiếp vào chương trình chính mà không sửa logic còn lại. Cần bảo đảm:

- Đưa **một poison pill cho mỗi consumer** nếu mỗi consumer chỉ nhận một.
- Chỉ đưa pill sau khi mọi producer đã ngừng thêm job thật.
- Không dùng giá trị job hợp lệ có thể trùng sentinel.
- Không bị kẹt vô hạn khi queue đầy và mọi worker đã dừng vì lỗi.
- Xử lý interrupt hoặc timeout khi gửi pill.
- Không để pill bị xử lý như dữ liệu nghiệp vụ.

Nếu consumer gặp lỗi và rời khỏi pool, có thể không còn đủ worker để lấy pill. Vì vậy, sentinel cần được thiết kế cùng failure policy; không phải lúc nào cũng đơn giản hơn cờ completion và timed poll.

## 20. Nhiều producer và thứ tự dữ liệu

Khi có nhiều producer, một `AtomicBoolean` do một producer đặt `true` không đủ để tuyên bố mọi producer đều kết thúc. Consumer có thể nhìn thấy queue trống và thoát trong khi producer khác chuẩn bị gửi job.

Có thể dùng `CountDownLatch` đếm số producer hoặc `AtomicInteger activeProducers`:

- Đặt số producer trước khi khởi chạy.
- Mỗi producer giảm bộ đếm trong `finally` khi thực sự không còn đưa job.
- Consumer thoát chỉ khi mọi producer đã kết thúc và queue rỗng.
- Cần cơ chế thất bại chung và hủy đồng bộ nếu bất kỳ producer nào dừng do lỗi.

`BlockingQueue` đảm bảo an toàn khi nhiều producer/consumer đưa vào và lấy ra đồng thời, nhưng không đảm bảo consumer **hoàn tất xử lý** theo thứ tự dequeue. Worker nhận job A trước có thể hoàn tất sau job B.

Nếu báo cáo cần thứ tự output ổn định, gắn sequence number và sắp xếp/merge theo sequence sau khi xử lý. Không dựa vào thứ tự của log từ các worker để suy ra thứ tự đầu vào.

## 21. Tại sao không dùng một hàng đợi vô hạn?

Giả sử producer nhận 1.000 job/s nhưng consumer chỉ xử lý được 700 job/s. Backlog tăng xấp xỉ 300 job/s:

\[
Q(t) \approx (1000 - 700) \times t
\]

Sau 10 phút, backlog có thể tăng khoảng 180.000 job nếu không có giới hạn hay cơ chế từ chối. Mỗi job có thể giữ payload, buffer, context hoặc tham chiếu tới object khác, làm heap usage và GC pressure tăng.

Queue bounded giúp chuyển việc thiếu năng lực xử lý thành **backpressure có thể quan sát và kiểm soát**. Nhưng capacity 8 trong demo không phải cấu hình đúng cho mọi hệ thống.

Chọn capacity theo:

- Tốc độ producer và consumer trong tải bình thường/peak.
- Kích thước trung bình và lớn nhất của mỗi job.
- Độ trễ queue tối đa có thể chấp nhận.
- Bộ nhớ dành cho backlog.
- Chiến lược retry/rejection và upstream backpressure.
- SLO về end-to-end latency, không chỉ throughput.

Không dùng capacity lớn để che việc consumer quá chậm. Cần đo queue wait, service time và saturation point.

## 22. Đo throughput và latency của pipeline

Các metric hữu ích:

| Metric | Ý nghĩa | Nơi đo |
| --- | --- | --- |
| `accepted_total` | Số job đã đưa vào queue | Sau `offer()` thành công |
| `rejected_total` | Số job bị từ chối | Khi `offer()` timeout/fail |
| `processed_total` | Số job hoàn thành | Sau `transform()` thành công |
| `failed_total` | Số job thất bại | Trong nhánh xử lý lỗi |
| `queue_depth` | Số phần tử đang đợi | `queue.size()` |
| `queue_wait` | Thời gian từ enqueue đến dequeue | Timestamp monotonic mỗi job |
| `service_time` | Thời gian xử lý bên consumer | Bao quanh `transform()` |
| `end_to_end_latency` | Tổng thời gian job ở hệ thống | Từ nhận tới hoàn tất |
| `active_workers` | Số consumer đang xử lý | Instrumentation riêng |

`queue.size()` chỉ là snapshot nhất thời. Không dùng kết quả đó làm cơ chế check-then-act như `if (queue.size() < capacity) queue.add(job)` vì producer khác có thể chèn job trước. Hãy dùng `offer()` để thao tác atomic theo hợp đồng queue.

Dùng `System.nanoTime()` cho duration trong cùng JVM; dùng timestamp lịch cho log/tracing. Khi đọc latency, xem histogram/p95/p99, không chỉ trung bình.

Cảnh báo khi queue depth tăng liên tục, rejection tăng, thời gian chờ queue vượt SLO hoặc consumer gặp lỗi. Một queue trống không tự chứng minh hệ thống khỏe mạnh nếu producer đã ngừng gửi do lỗi upstream.

## 23. Kiểm thử tính đúng và điều kiện tranh chấp

| Kịch bản | Kỳ vọng |
| --- | --- |
| 60 job, 3 consumer, queue capacity 8 | Xử lý đủ 60 job, tổng 3660 |
| Chỉ 1 consumer | Kết quả vẫn đúng; thời gian có thể tăng |
| Capacity 1 | Backpressure mạnh hơn, không mất job |
| Producer nhanh, consumer chậm | `offer(timeout)` có thể thất bại có chủ đích |
| Queue rỗng trước khi producer kết thúc | Consumer tiếp tục chờ, không thoát sớm |
| Producer đặt `producerDone=true` khi đã gửi hết | Consumer thoát sau khi xử lý hết queue |
| Consumer xử lý ném exception | `Future.get()` nhận lỗi, không báo success |
| Consumer bị interrupt khi `poll()` | Task kết thúc theo chính sách |
| Timeout tổng khi chờ Future | Hủy các task còn lại, shutdown pool |
| Hai consumer hoàn thành khác thứ tự | Kết quả tổng vẫn chính xác |
| Job duplicate hoặc thiếu | Kiểm tra số lượng/tổng và tracking ID nếu cần |
| Tải kéo dài | Queue không vượt capacity; process memory ổn định tương đối |

Trong unit test, không dựa vào `Thread.sleep()` như đồng hồ xác minh thứ tự. Dùng `CountDownLatch` hoặc barrier để tạo interleaving có kiểm soát. Cần test nhiều lần trên máy có nhiều core để phát hiện race condition có thể không xảy ra ở một lần chạy.

Khi cần kiểm tra **exactly-once effect**, đếm số lượng và tổng chưa đủ: hai job khác nhau có thể bù trừ tổng. Thêm một tập ID đã xử lý được kiểm soát đồng bộ hoặc một hệ thống idempotency key tùy domain.

## 24. Các lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Submit từng job vào fixed pool không giới hạn | Queue nội bộ executor tích lũy không kiểm soát | Bounded queue/admission control hoặc mô hình consumer cố định |
| Gọi `put()` vô hạn trong mọi tình huống | Producer có thể treo khi consumer chết | Timeout, failure signal và chính sách dừng |
| Gọi `poll()` không timeout liên tục | Busy spin làm tốn CPU | `poll(timeout)` hoặc `take()` có shutdown protocol |
| Dùng `queue.size()` để quyết định atomic | Race giữa kiểm tra và thêm | `offer()` |
| Đặt completion flag trước khi gửi hết | Consumer thoát sớm, mất job | Chỉ đóng sau khi mọi producer hoàn tất |
| Dùng `null` làm poison pill | BlockingQueue cấm null | Sentinel object khác biệt |
| Một poison pill cho nhiều consumer | Một worker dừng, worker khác chờ vô hạn | Một pill cho mỗi worker hoặc completion protocol |
| Chia sẻ `HashMap` không đồng bộ | Race condition và kết quả sai | Concurrent collection hoặc merge sau Future |
| Bỏ qua `InterruptedException` | Không hủy được worker | Thoát hoặc restore interrupt flag |
| Coi `shutdownNow()` là hủy cưỡng bức | Task không hợp tác có thể vẫn chạy | Timeout dependency và interrupt-aware code |
| Không gọi `Future.get()` | Lỗi trong consumer có thể bị bỏ sót | Kiểm tra kết quả và nguyên nhân exception |
| Lấy throughput từ số `submit()` | Đếm việc nhận thay vì hoàn thành | Đo `processed_total` riêng |
| Tăng queue để sửa consumer chậm | Heap/latency tăng mà capacity không cải thiện | Profiling và backpressure |
| Coi atomic counters là transaction nhiều biến | Snapshot sai thời điểm | Đọc sau khi worker hoàn tất hoặc dùng đồng bộ thêm |

## 25. Bài tập mở rộng

**Bài 1.** Đổi `WORKER_COUNT` từ 3 sang 1. Kết quả tổng có đổi không? Vì sao elapsed time có thể khác?

**Gợi ý:** Thứ tự, scheduling và concurrency đổi; giá trị xử lý là phép cộng độc lập và không được thay đổi.

**Bài 2.** Đổi `QUEUE_CAPACITY` từ 8 sang 1. Phân tích thời gian producer chờ `offer()` và thời gian consumer xử lý.

**Gợi ý:** Queue nhỏ gây backpressure sớm hơn; cần ghi metric chờ queue để phân biệt với service time.

**Bài 3.** Cho `transform()` ném `IllegalStateException` với `job.id == 17`. Điều gì xảy ra với `Future.get()`, `firstFailure` và shutdown?

**Gợi ý:** Không báo thành công; dữ liệu đã xử lý là kết quả một phần. Nếu cần retry, phải bổ sung policy có idempotency.

**Bài 4.** Thay `poll(timeout)` bằng poison pill. Thiết kế cách gửi pill an toàn khi producer thất bại và queue đang đầy.

**Gợi ý:** Cần tính số consumer, giới hạn gửi, interrupt và khả năng không còn worker nào nhận pill.

**Bài 5.** Thêm nhiều producer dùng `CountDownLatch` và chứng minh consumer không thoát trước khi mọi producer kết thúc.

**Gợi ý:** Mỗi producer giảm latch trong `finally`; không dùng flag từ producer đầu tiên.

**Bài 6.** Thêm bộ đếm `failed_total` và kết quả có ID. Làm sao phân biệt lỗi retryable với permanent?

**Gợi ý:** Định nghĩa retry budget, deadline, dead-letter và idempotency theo nghiệp vụ.

**Bài 7.** Đo p95 queue wait bằng cách lưu `enqueueNanos` trong Job. Giá trị đó có thể dùng làm timestamp giữa các JVM không?

**Gợi ý:** Không. `nanoTime()` có mốc tùy ý, chỉ phù hợp với elapsed time trong cùng JVM.

**Bài 8.** Nếu consumer xử lý dựa vào state mutable bên ngoài Job, vì sao `BlockingQueue` không tự bảo vệ mọi cập nhật sau khi đã enqueue?

**Gợi ý:** Happens-before chỉ bảo đảm công bố các hành động trước `put/offer`; việc sửa tiếp object chia sẻ cần đồng bộ riêng.

## 26. Checklist trước khi sử dụng trong production

1. Queue có capacity và ngân sách memory rõ ràng không?
2. Tất cả job được tạo và công bố an toàn trước enqueue không?
3. Có xác định số producer và consumer, cũng như ai có quyền đóng pipeline không?
4. Chính sách `offer()` khi queue đầy là chờ, retry, reject hay durable enqueue?
5. Timeout và cancellation có được truyền tới toàn bộ dependency không?
6. Consumer có xử lý interrupt mà không nuốt tín hiệu không?
7. Có phân biệt kết quả thành công, thất bại và bị hủy của Future không?
8. Có deadline tổng thay vì cộng dồn timeout vô hạn không?
9. Có dùng `shutdown()`/`shutdownNow()`/`awaitTermination()` đúng vòng đời không?
10. Worker có được giới hạn concurrency theo CPU, I/O và downstream capacity không?
11. Có xử lý job lỗi theo retry/dead-letter/idempotency policy không?
12. Queue và collections dùng chung có đảm bảo thread safety không?
13. Có phân biệt `accepted_total` và `processed_total` không?
14. Có đo queue depth, queue wait, service time và latency histogram không?
15. Có test tải cao, timeout, consumer failure và multi-producer race không?
16. Khi process crash, có chấp nhận mất job chỉ nằm trong memory không?
17. Nếu yêu cầu durability, có hệ thống lưu trữ/broker phù hợp ngoài in-memory queue không?
18. Có tài liệu xử lý lỗi, cảnh báo và giới hạn backlog theo SLO không?

## 27. Tài liệu tham khảo

- [Java SE 26 API — BlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `put`, `take`, `offer`, `poll`, happens-before và đặc điểm queue.
- [Java SE 26 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded array-backed blocking queue.
- [Java SE 26 API — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, shutdownNow, awaitTermination.
- [Java SE 26 API — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancellation và memory consistency.
- [Java SE 26 API — AtomicBoolean](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): trạng thái chia sẻ với visibility.
- [Java SE 26 API — AtomicInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): bộ đếm atomic.
- [Java SE 26 API — TimeUnit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html): đơn vị timeout.
- [Java Language Specification, `17](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): thread và Java Memory Model.

**Ghi nhớ:** `BlockingQueue` an toàn cho việc trao đổi công việc giữa producer và consumer; queue bounded giúp tạo backpressure và giới hạn backlog. `ExecutorService` quản lý worker, `Future` mang kết quả và lỗi, các primitive atomic hỗ trợ công bố trạng thái/đếm kết quả. Một pipeline đúng phải có hợp đồng hoàn tất, timeout, interruption, failure policy và shutdown, chứ không chỉ có một queue và nhiều thread.
