# Điều phối dừng khi có nhiều luồng sản xuất hoặc tiêu thụ

## 1. Vì sao dừng producer/consumer cần một giao thức?

Trong mô hình producer/consumer, nhiều producer có thể cùng đưa công việc vào một `BlockingQueue` và nhiều consumer cùng lấy công việc ra. Khi ứng dụng cần shutdown, chỉ gọi `interrupt()` một thread hoặc gửi một tín hiệu dừng tùy ý chưa đủ để bảo đảm mọi công việc đã nhận được xử lý đúng.

Một giao thức dừng cần trả lời các câu hỏi:

- Khi nào hệ thống ngừng nhận công việc mới?
- Producer đang chạy hoặc đang chờ `put()` được kết thúc ra sao?
- Làm thế nào biết **tất cả producer** đã ngừng thêm phần tử?
- Consumer có phải xử lý hết phần tử đã xếp hàng trước khi thoát không?
- Có bao nhiêu tín hiệu dừng cần gửi khi có nhiều consumer?
- Nếu một thread bị interrupt hoặc một tác vụ lỗi giữa quá trình shutdown thì ai chịu trách nhiệm xử lý phần việc còn lại?

`BlockingQueue<E>` cung cấp cơ chế phối hợp producer và consumer, nhưng bản thân interface **không có phương thức close/shutdown** để phát thông báo kết thúc cho tất cả bên đọc. Ứng dụng phải định nghĩa giao thức vòng đời ở tầng cao hơn.

Bài thuộc chương **BlockingQueue** của module `JAVA_VERSION_JAVA5`. Trọng tâm là phối hợp dừng có trật tự khi có nhiều producer và consumer, sử dụng sentinel/poison pill, `CountDownLatch`, interruption và vòng đời `ExecutorService`. Các API này vẫn được sử dụng trong Java hiện đại; nội dung tập trung vào cơ chế đồng thời chuẩn, không dựa vào các cách quản lý thread đã lỗi thời.

**Nguyên tắc quan trọng:** nếu cần drain công việc đã nhận, hãy ngừng producer trước, chờ mọi producer hoàn tất, rồi mới gửi tín hiệu dừng cho consumer. Nếu gửi poison pill khi producer vẫn có thể thêm việc, consumer có thể thoát sớm và để lại công việc chưa xử lý.

## 2. Phân biệt graceful shutdown và immediate shutdown

Hai mục tiêu shutdown khác nhau dẫn tới hai giao thức khác nhau.

| Mục tiêu | Hành vi mong muốn | Cách điều phối thường dùng |
| --- | --- | --- |
| Graceful shutdown | Ngừng nhận việc mới, xử lý hết công việc đã nhận, rồi cho consumer kết thúc | Ngừng producer, đợi producer hoàn tất, gửi sentinel, đợi consumer |
| Immediate shutdown | Yêu cầu các luồng dừng sớm, chấp nhận còn công việc chưa xử lý | Interrupt/cancel worker, shutdownNow executor, quyết định lưu hoặc bỏ phần việc còn lại |

### 2.1. Graceful shutdown

Một trình tự điển hình:

```text
Ngừng nhận yêu cầu mới
        |
        v
Không tạo thêm producer
        |
        v
Chờ tất cả producer kết thúc
        |
        v
Đưa một sentinel cho mỗi consumer
        |
        v
Consumer xử lý việc trước sentinel rồi thoát
        |
        v
Chờ consumer kết thúc
        |
        v
Shutdown executor
```

Với queue FIFO như `ArrayBlockingQueue` hoặc `LinkedBlockingQueue`, khi mọi producer đã kết thúc và sentinel được thêm sau đó, các công việc đã enqueue trước đó nằm trước sentinel trong thứ tự queue. Consumer lấy các công việc trước, sau đó nhận sentinel và kết thúc.

Đây là **drain**: công việc đã được queue chấp nhận tiếp tục được xử lý theo giao thức.

### 2.2. Immediate shutdown

Khi cần dừng sớm, ví dụ ứng dụng bị đóng khẩn cấp hoặc một lỗi nghiêm trọng khiến pipeline không thể tiếp tục:

1. Ngừng nhận đầu vào mới.
2. Yêu cầu producer và consumer dừng bằng interruption/cancellation.
3. Gọi `shutdownNow()` cho executor do ứng dụng sở hữu.
4. Ghi nhận các công việc chưa xử lý để retry, lưu bền vững hoặc bỏ theo chính sách nghiệp vụ.
5. Không giả định interrupt đã rollback side effect hoặc tự xóa các phần tử trong một `BlockingQueue` do ứng dụng quản lý.

`shutdownNow()` cố gắng interrupt worker và trả về các task executor chưa bắt đầu. Nó **không tự động xóa các phần tử trong một `BlockingQueue` do ứng dụng quản lý**. Queue nghiệp vụ và work queue nội bộ của executor là hai cấu trúc khác nhau.

## 3. Poison pill là gì?

*Poison pill* (sentinel hoặc stop message) là một phần tử đặc biệt được đặt vào queue để báo cho consumer rằng nó nên kết thúc vòng lặp.

Ví dụ với kiểu dữ liệu có cờ dừng:

```java
final class Job {
    final String id;
    final boolean stop;

    Job(String id, boolean stop) {
        this.id = id;
        this.stop = stop;
    }

    static Job work(String id) {
        return new Job(id, false);
    }

    static Job stopSignal() {
        return new Job("STOP", true);
    }
}
```

Consumer nhận và kiểm tra:

```java
while (true) {
    Job job = queue.take();

    if (job.stop) {
        break;
    }

    process(job);
}
```

Poison pill là quy ước của ứng dụng, không phải một giá trị đặc biệt do `BlockingQueue` cung cấp. Nó phải được phân biệt rõ với công việc hợp lệ.

### 3.1. Không dùng null làm poison pill

`BlockingQueue` không cho phép thêm `null`. Các thao tác `poll()` cũng dùng `null` để biểu diễn queue rỗng khi không có phần tử ngay lúc gọi. Vì vậy, `queue.put(null)` là không hợp lệ và không thể dùng null để báo kết thúc.

Dùng một đối tượng sentinel rõ ràng, một kiểu message có trường `stop`, hoặc một kiểu phân biệt dữ liệu và tín hiệu điều khiển.

### 3.2. Một sentinel cho mỗi consumer

Với C consumer đang hoạt động độc lập, giao thức phổ biến là gửi **C sentinel**, mỗi consumer lấy một sentinel rồi thoát.

```text
Queue sau khi producer đã dừng:
[job-1] [job-2] [job-3] [STOP] [STOP] [STOP]
                                  |      |      |
                                  v      v      v
                              Consumer 1  2      3
                              thoát       thoát  thoát
```

Mỗi consumer kết thúc sau khi lấy một sentinel. Không gửi đủ số tín hiệu dừng có thể khiến một số consumer tiếp tục chờ vô hạn trong `take()`.

Số sentinel phải tương ứng với **số consumer thực sự cần kết thúc**, không phải số producer và cũng không phải số worker của executor nếu trong đó còn các loại task khác.

### 3.3. Vì sao phải dừng producer trước khi gửi sentinel?

Giả sử queue FIFO đang có:

```text
[job-A] [STOP]
```

Consumer lấy `job-A` rồi lấy `STOP` và thoát. Nếu một producer khác vẫn chạy và thêm `job-B` sau sentinel, không còn consumer nào để xử lý `job-B`.

Do đó, thứ tự an toàn cho graceful shutdown là:

1. Ngừng tạo producer và ngừng nhận công việc mới.
2. Chờ tất cả producer hiện tại kết thúc việc thêm phần tử.
3. Sau khi chắc chắn không còn producer nào thêm việc, mới đưa sentinel vào queue.
4. Đợi consumer kết thúc.

Không dùng một biến boolean đơn lẻ được đọc/ghi không đồng bộ để phỏng đoán rằng producer đã ngừng. Dùng một cơ chế phối hợp như `CountDownLatch`, `Future.get()` hoặc lifecycle được bảo vệ rõ ràng.

## 4. CountDownLatch phối hợp nhiều producer hoàn tất

`CountDownLatch` phù hợp khi cần một luồng điều phối chờ một nhóm producer hoàn thành.

Khởi tạo latch với số producer:

```java
int producerCount = 3;
CountDownLatch producersDone =
        new CountDownLatch(producerCount);
```

Mỗi producer gọi `countDown()` trong `finally` để bảo đảm báo hoàn tất cả khi có lỗi:

```java
Runnable producer = new Runnable() {
    @Override
    public void run() {
        try {
            produceAndPutItems();
        } finally {
            producersDone.countDown();
        }
    }
};
```

Luồng điều phối chờ:

```java
producersDone.await();

// Tới đây tất cả producer đã đi qua finally.
// Có thể bắt đầu giai đoạn gửi sentinel.
```

Nếu producer bị interrupt trong `queue.put()` và kết thúc, `finally` vẫn chạy, giúp latch không bị kẹt chỉ vì một producer không hoàn tất bình thường.

Tuy nhiên, latch chỉ báo rằng các producer đã đi qua điểm đếm. Nó không tự ngăn một thành phần khác tiếp tục tạo producer mới. Hệ thống phải **đóng cổng nhận việc** trước khi bắt đầu chờ latch để bảo đảm tập producer là cố định.

### 4.1. Memory consistency của CountDownLatch

Các hành động trong một thread trước khi gọi `countDown()` xảy ra trước các hành động sau khi một thread khác `await()` thành công và latch đạt zero theo hợp đồng của `CountDownLatch`.

Điều này giúp luồng điều phối quan sát những hành động producer đã hoàn thành trước khi báo done. Nó cũng hỗ trợ trình tự: producer enqueue công việc, sau đó countDown; coordinator await xong mới enqueue sentinel.

### 4.2. Không đếm latch trong nhánh dễ bị bỏ qua

Nếu producer có nhiều đường thoát, đặt `countDown()` trong `finally`:

```java
try {
    if (shouldSkip()) {
        return;
    }

    produce();
} finally {
    producersDone.countDown();
}
```

Nếu đặt `countDown()` chỉ ở cuối thân phương thức, một exception hoặc return sớm có thể khiến latch không bao giờ về zero và coordinator chờ vô hạn.

## 5. Điều phối nhiều consumer với poison pill

Khi producer đã hoàn tất, coordinator gửi một sentinel cho mỗi consumer:

```java
for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}
```

Dùng `put` thay vì `offer` tức thời nếu cần chờ cho tới khi queue có chỗ. Với bounded queue, coordinator có thể phải chờ consumer lấy bớt phần tử trước khi thêm sentinel tiếp theo.

Các consumer vẫn hoạt động trong lúc coordinator gửi sentinel, nên chúng có thể tiếp tục drain queue và tạo chỗ trống.

### 5.1. Sentinel cũng là một phần tử trong queue

Poison pill chiếm dung lượng như mọi phần tử khác. Nếu queue có capacity nhỏ hơn số sentinel, điều đó không nhất thiết gây lỗi: `put` sẽ chờ, miễn là consumer vẫn chạy và lấy sentinel đã gửi.

Nhưng nếu tất cả consumer đã dừng hoặc bị lỗi trước khi lấy sentinel, coordinator có thể bị block ở `put`. Vì vậy, khi thiết kế shutdown phải có chính sách xử lý consumer failure và timeout cho toàn bộ quá trình đóng.

### 5.2. Không gửi sentinel khi consumer đã bị hủy hết

Nếu đã chọn immediate shutdown và interrupt tất cả consumer, không cần tiếp tục gửi poison pill cho những consumer đó. Việc đưa thêm sentinel vào queue có thể chỉ để lại phần tử điều khiển không được dùng.

Chọn một giao thức kết thúc nhất quán cho từng giai đoạn:

- Graceful drain: producer dừng, sentinel được gửi, consumer thoát sau khi drain.
- Immediate stop: interrupt/cancel, dọn dẹp theo chính sách, không chờ consumer nhận sentinel.

Trộn hai giao thức mà không xác định thứ tự có thể gây treo hoặc để lại dữ liệu chưa xử lý.

## 6. Ví dụ hoàn chỉnh: hai producer và ba consumer

Ví dụ dưới đây dùng:

- `ArrayBlockingQueue` có capacity 2 để thể hiện producer có thể phải chờ khi queue đầy.
- Hai producer chạy trong producer pool riêng.
- Ba consumer chạy trong consumer pool riêng.
- `CountDownLatch` báo tất cả producer đã hoàn tất.
- Ba poison pill được thêm sau khi producer kết thúc.
- `Future` dùng để chờ và quan sát các tác vụ producer/consumer.

Tách hai pool giúp producer không chiếm hết worker trong lúc consumer đang cần worker để lấy phần tử khỏi queue. Đây là cách tránh starvation do dùng một pool quá nhỏ cho cả producer lẫn consumer blocking.

Tạo tệp `MultiProducerConsumerShutdownDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class MultiProducerConsumerShutdownDemo {

    static final class Job {
        final String id;
        final boolean stop;

        Job(String id, boolean stop) {
            this.id = id;
            this.stop = stop;
        }

        static Job work(String id) {
            return new Job(id, false);
        }

        static Job stopSignal() {
            return new Job("STOP", true);
        }
    }

    static final class Producer implements Callable<Void> {
        private final BlockingQueue<Job> queue;
        private final CountDownLatch done;
        private final String producerId;
        private final int itemCount;

        Producer(
                BlockingQueue<Job> queue,
                CountDownLatch done,
                String producerId,
                int itemCount) {
            this.queue = queue;
            this.done = done;
            this.producerId = producerId;
            this.itemCount = itemCount;
        }

        @Override
        public Void call() throws Exception {
            try {
                for (int i = 1; i <= itemCount; i++) {
                    queue.put(Job.work(producerId + "-" + i));
                }
                return null;
            } finally {
                done.countDown();
            }
        }
    }

    static final class Consumer implements Callable<Void> {
        private final BlockingQueue<Job> queue;
        private final String consumerId;

        Consumer(BlockingQueue<Job> queue, String consumerId) {
            this.queue = queue;
            this.consumerId = consumerId;
        }

        @Override
        public Void call() throws Exception {
            while (true) {
                Job job = queue.take();

                if (job.stop) {
                    System.out.println(consumerId + " stopped");
                    return null;
                }

                System.out.println(
                    consumerId + " processed " + job.id
                );
            }
        }
    }

    private static void cancelAll(List<Future<Void>> futures) {
        for (Future<Void> future : futures) {
            future.cancel(true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final int producerCount = 2;
        final int consumerCount = 3;

        BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(2);

        CountDownLatch producersDone =
                new CountDownLatch(producerCount);

        ExecutorService producerPool =
                Executors.newFixedThreadPool(producerCount);

        ExecutorService consumerPool =
                Executors.newFixedThreadPool(consumerCount);

        List<Future<Void>> producerFutures =
                new ArrayList<Future<Void>>();

        List<Future<Void>> consumerFutures =
                new ArrayList<Future<Void>>();

        try {
            // Khởi động consumer trước để queue luôn có bên lấy phần tử.
            for (int i = 1; i <= consumerCount; i++) {
                consumerFutures.add(
                    consumerPool.submit(
                        new Consumer(queue, "consumer-" + i)
                    )
                );
            }

            // Gửi tất cả producer; mỗi producer báo done trong finally.
            producerFutures.add(
                producerPool.submit(
                    new Producer(queue, producersDone, "P1", 4)
                )
            );

            producerFutures.add(
                producerPool.submit(
                    new Producer(queue, producersDone, "P2", 4)
                )
            );

            // Chờ mọi producer kết thúc việc enqueue.
            producersDone.await();
            producerPool.shutdown();

            // Quan sát lỗi producer sau khi tất cả đã kết thúc.
            for (Future<Void> future : producerFutures) {
                try {
                    future.get();
                } catch (ExecutionException ex) {
                    System.err.println(
                        "producer failed: " + ex.getCause()
                    );
                }
            }

            // Không còn producer nào thêm job: gửi đúng một sentinel
            // cho mỗi consumer để consumer drain rồi thoát.
            for (int i = 0; i < consumerCount; i++) {
                queue.put(Job.stopSignal());
            }

            // Đợi tất cả consumer nhận sentinel và kết thúc.
            for (Future<Void> future : consumerFutures) {
                try {
                    future.get();
                } catch (ExecutionException ex) {
                    System.err.println(
                        "consumer failed: " + ex.getCause()
                    );
                }
            }

        } catch (InterruptedException ex) {
            // Immediate fallback nếu luồng điều phối bị ngắt.
            cancelAll(producerFutures);
            cancelAll(consumerFutures);
            producerPool.shutdownNow();
            consumerPool.shutdownNow();
            Thread.currentThread().interrupt();
        } finally {
            producerPool.shutdown();
            consumerPool.shutdown();
        }
    }
}
```

Biên dịch và chạy:

```bash
javac MultiProducerConsumerShutdownDemo.java
java MultiProducerConsumerShutdownDemo
```

Kết quả có thể thay đổi thứ tự các dòng `processed` do nhiều producer và consumer chạy đồng thời. Những điều cần quan sát:

- Cả P1 và P2 có thể thêm công việc xen kẽ.
- Mỗi consumer lấy công việc từ cùng queue.
- Chỉ sau khi cả hai producer hoàn tất, coordinator mới thêm ba sentinel.
- Mỗi consumer in thông báo dừng sau khi lấy một sentinel.
- Các công việc đã được queue chấp nhận trước sentinel được xử lý trước tín hiệu dừng trong queue FIFO.

### 6.1. Vì sao ví dụ dùng hai executor?

Nếu dùng một pool chung có ít worker, các consumer gọi `take()` có thể chiếm hết worker trong lúc producer vẫn đang chờ được chạy. Khi không còn worker để chạy producer, hệ thống có thể chờ mãi dù queue đang rỗng.

Ví dụ tách producer pool và consumer pool, đồng thời dành đúng số worker cho từng nhóm. Trong hệ thống lớn, có thể dùng chung executor nếu đã tính đủ worker và có chiến lược scheduling phù hợp, nhưng phải kiểm tra nguy cơ thread starvation khi task chặn lâu.

### 6.2. Nếu một producer thất bại thì sao?

Trong ví dụ, mỗi producer gọi `countDown()` trong `finally`. Vì vậy, coordinator vẫn biết producer đó đã kết thúc ngay cả khi `call()` ném exception. Khi `Future.get()` quan sát lỗi, coordinator ghi nhận lỗi rồi vẫn có thể gửi sentinel sau khi **tất cả producer đã kết thúc**.

Đây là điểm quan trọng: lỗi producer không đồng nghĩa được gửi sentinel ngay lập tức. Các producer khác có thể vẫn đang thêm công việc. Chỉ khi mọi producer đã ngừng enqueue, coordinator mới có thể bắt đầu kết thúc consumer theo giao thức drain.

Nếu nghiệp vụ không cho phép tiếp tục sau một producer failure, hãy chọn fail-fast: yêu cầu hủy các producer còn lại, chờ chúng dừng, rồi quyết định lưu/loại bỏ các công việc còn trong queue trước khi kết thúc consumer.

## 7. Interruption trong lúc shutdown

Luồng điều phối có thể bị interrupt khi đang:

- Chờ `producersDone.await()`.
- Chờ chỗ trống khi gửi sentinel bằng `queue.put()`.
- Chờ Future hoàn tất bằng `future.get()`.

Nếu interruption xảy ra trong quá trình graceful shutdown, ứng dụng cần chuyển sang chính sách fallback rõ ràng. Không được bắt ngoại lệ rồi tiếp tục gửi sentinel như thể mọi producer đã hoàn tất.

Mẫu xử lý:

```java
try {
    producersDone.await();
    // Gửi sentinel sau khi producer đã hoàn tất.
} catch (InterruptedException ex) {
    cancelAllProducerTasks();
    cancelAllConsumerTasks();
    producerPool.shutdownNow();
    consumerPool.shutdownNow();

    Thread.currentThread().interrupt();
}
```

`InterruptedException` thường xóa cờ interrupt khi được ném. Nếu không truyền ngoại lệ lên, khôi phục cờ trước khi kết thúc để tầng gọi cao hơn nhận biết yêu cầu dừng.

### 7.1. Không gửi sentinel trước khi producer được dừng

Một lỗi phổ biến:

```java
// Sai: producer vẫn có thể đang chạy.
for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}

// Sau đó mới chờ producer.
producersDone.await();
```

Consumer có thể lấy sentinel và thoát trước khi producer đưa các công việc còn lại vào queue. Các phần tử được thêm sau sentinel có thể bị bỏ lại.

Đúng:

```java
producersDone.await();

for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}
```

Điều kiện tiên quyết là hệ thống đã ngừng nhận producer mới và latch đếm đúng toàn bộ producer đang hoạt động.

## 8. FIFO, PriorityBlockingQueue và vị trí của sentinel

Giao thức poison pill đơn giản dựa trên giả định queue có thứ tự FIFO. `ArrayBlockingQueue` và `LinkedBlockingQueue` duy trì thứ tự FIFO.

Nhưng `BlockingQueue` là interface; không phải mọi implementation đều FIFO. Ví dụ `PriorityBlockingQueue` lấy phần tử theo comparator. Nếu sentinel có ưu tiên cao nhất hoặc đứng đầu theo comparator, consumer có thể lấy sentinel trước các công việc còn lại và thoát sớm.

Khi dùng queue ưu tiên:

- Comparator phải đặt sentinel sau tất cả công việc cần drain.
- Hoặc dùng một kênh điều khiển dừng riêng.
- Hoặc quản lý trạng thái đóng và số công việc outstanding bằng một giao thức phối hợp khác.
- Không giả định chỉ vì một đối tượng được enqueue sau cùng thì nó sẽ được dequeue sau cùng.

Với queue có thứ tự tùy chỉnh, cần kiểm tra semantics của implementation và comparator trước khi dùng poison pill để drain.

## 9. Một sentinel relay cho nhiều consumer: khi nào nên dùng?

Một biến thể là chỉ gửi một sentinel. Consumer đầu tiên lấy sentinel sẽ đưa nó trở lại queue rồi thoát, để consumer tiếp theo lấy và relay:

```java
while (true) {
    Job job = queue.take();

    if (job.stop) {
        queue.put(job); // Chuyển tín hiệu cho consumer tiếp theo.
        return;
    }

    process(job);
}
```

Cách relay có thể giảm số sentinel cần gửi, nhưng thêm các điều kiện và rủi ro:

- Chỉ dùng khi tất cả consumer dùng chung queue và có thể tiếp tục lấy sentinel.
- Consumer phải relay thành công trước khi thoát; queue bounded có thể khiến `put` chờ.
- Phải bảo đảm không còn producer thêm công việc sau sentinel.
- Nếu consumer bị lỗi sau khi lấy sentinel nhưng trước khi relay, tín hiệu có thể mất.
- Với queue không FIFO hoặc comparator, sentinel vẫn có thể xuất hiện sai thứ tự.
- Khi consumer dừng theo nhiều nguyên nhân khác nhau, việc đếm và giám sát khó hơn.

Vì vậy, **một sentinel cho mỗi consumer** thường dễ kiểm chứng hơn. Relay chỉ nên dùng khi đã có lý do rõ ràng và kiểm thử đầy đủ giao thức.

## 10. Giới hạn khi consumer hoặc producer gặp lỗi

Poison pill không tự giải quyết mọi tình huống lỗi.

### 10.1. Consumer chết trước khi nhận sentinel

Nếu một consumer ném exception và kết thúc sớm, số consumer còn hoạt động giảm. Coordinator vẫn gửi số sentinel theo số consumer ban đầu thì có thể còn sentinel không được lấy.

Với queue bounded, coordinator vẫn có thể hoàn tất việc gửi nếu các consumer còn lại tiếp tục lấy, nhưng có thể có sentinel dư sau khi tất cả consumer sống sót đã thoát. Hệ thống cần giám sát Future của consumer và xác định lại số consumer còn sống hoặc chuyển sang fail-fast.

Không nên chỉ đếm thread được submit ban đầu; cần quan tâm số consumer thực sự đang tham gia giao thức drain.

### 10.2. Producer bị lỗi khi đang put

Nếu producer bị interrupt trong `put()`, phần tử của lần put bị ngắt không được xem là đã enqueue thành công. Producer nên kết thúc hoặc xử lý retry theo chính sách, rồi báo done trong `finally`.

Coordinator chỉ gửi sentinel sau khi tất cả producer đã kết thúc, nên không có producer còn tiếp tục enqueue sau giai đoạn drain bắt đầu.

### 10.3. Xử lý một job thất bại không nhất thiết phải dừng consumer

Nếu `process(job)` ném lỗi nghiệp vụ, ứng dụng cần quyết định:

- Ghi nhận lỗi và tiếp tục với job kế tiếp.
- Đưa job sang retry queue hoặc dead-letter mechanism.
- Dừng consumer và chuyển pipeline sang fail-fast.
- Bảo đảm idempotency nếu job có thể được retry sau khi side effect đã xảy ra một phần.

Không để một exception không được kiểm soát làm consumer biến mất mà coordinator vẫn giả định nó sẽ nhận sentinel.

## 11. Quản lý executor và queue là hai vòng đời riêng

Một hệ thống producer/consumer thường có ít nhất hai nhóm tài nguyên:

1. Executor quản lý thread thực thi producer/consumer.
2. Queue ứng dụng giữ các job đang chờ xử lý.

`ExecutorService.shutdown()` chỉ ngừng nhận tác vụ executor mới và cho phép các task đã được nhận hoàn tất. Nó không đóng `BlockingQueue` nghiệp vụ và không tự tạo poison pill.

Ngược lại, đưa sentinel vào queue chỉ báo consumer theo giao thức ứng dụng; nó không shutdown executor. Sau khi consumer nhận sentinel và kết thúc, executor vẫn cần được shutdown.

Một thứ tự graceful điển hình:

```java
// 1. Ngừng nhận producer mới ở tầng ứng dụng.
// 2. Chờ tất cả producer hiện tại kết thúc.
// 3. Gửi sentinel cho consumer.
// 4. Chờ Future consumer hoàn tất.
// 5. Shutdown executor sở hữu các task.
producerPool.shutdown();
consumerPool.shutdown();
```

Nếu producer và consumer dùng chung executor, phải bảo đảm các consumer không bị shutdown trước khi nhận và xử lý sentinel; các task consumer đã được submit vẫn có thể tiếp tục sau `shutdown()`, nhưng executor không nhận task mới.

### 11.1. Đừng nhầm work queue của executor với BlockingQueue nghiệp vụ

`ThreadPoolExecutor` cũng có một work queue riêng để lưu `Runnable` chờ worker. Queue nghiệp vụ có thể lưu `Job`. Hai queue này khác nhau:

| Queue | Chứa gì? | Ai tiêu thụ? |
| --- | --- | --- |
| Work queue của executor | `Runnable`/`Callable` đã được bọc thành task chờ thực thi | Worker của executor |
| Queue nghiệp vụ | Message/job do producer tạo | Consumer của ứng dụng |

Sentinel cho consumer phải được đặt vào **queue nghiệp vụ**. Không đặt một `Job.stopSignal()` vào work queue của executor rồi kỳ vọng consumer tự nhận được nó.

## 12. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gửi sentinel trước khi mọi producer dừng | Consumer có thể thoát trước khi job cuối được enqueue | Ngừng intake, chờ producer hoàn tất rồi mới gửi sentinel |
| Chỉ gửi một sentinel cho nhiều consumer | Một consumer thoát, consumer khác có thể chờ vô hạn | Gửi một sentinel cho mỗi consumer hoặc dùng relay có kiểm soát |
| Dùng `null` làm sentinel | `BlockingQueue` không chấp nhận null | Dùng message sentinel có kiểu rõ ràng |
| Gửi sentinel theo số producer | Số tín hiệu không khớp số consumer | Đếm consumer cần kết thúc |
| Đếm latch không trong finally | Producer lỗi có thể làm coordinator chờ mãi | `countDown()` trong `finally` |
| Tạo producer mới sau khi latch đã đạt zero | Coordinator tưởng đã drain nhưng producer mới vẫn enqueue | Đóng cổng tạo producer trước khi await latch |
| Dùng poison pill trên queue ưu tiên mà không xét comparator | Sentinel có thể được lấy trước job | Định nghĩa thứ tự sentinel hoặc dùng kênh điều khiển riêng |
| Dùng một executor quá nhỏ cho cả producer/consumer blocking | Worker bị chiếm hết bởi nhóm chờ, nhóm kia không được chạy | Tách pool hoặc bảo đảm đủ worker và scheduling |
| Bỏ qua consumer failure | Số consumer thực tế thấp hơn số sentinel | Theo dõi Future, lỗi worker và điều chỉnh giao thức |
| Nghĩ shutdown executor tự đóng queue nghiệp vụ | Consumer vẫn có thể chờ trong `take()` | Dùng sentinel hoặc interruption |
| Nghĩ sentinel tự shutdown executor | Worker kết thúc nhưng pool vẫn còn lifecycle | Gọi shutdown/awaitTermination |
| Dùng shutdownNow nhưng nghĩ job trong queue ứng dụng bị xóa | Job vẫn có thể còn trong queue | Xác định chính sách drain/lưu/retry/bỏ riêng |
| Trộn graceful drain và immediate interrupt không có thứ tự | Có thể bỏ job hoặc treo điều phối | Chọn một giao thức chính và fallback rõ ràng |

## 13. Bài tập tự kiểm tra

Giả sử có 4 producer, 3 consumer và một `ArrayBlockingQueue` có capacity 5.

1. Nếu muốn xử lý hết job đã enqueue trước khi dừng, phải chờ nhóm nào kết thúc trước?
2. Sau khi tất cả producer hoàn tất, cần gửi bao nhiêu poison pill theo giao thức một sentinel cho mỗi consumer?
3. Nếu chỉ gửi một sentinel, điều gì có thể xảy ra với hai consumer còn lại?
4. Vì sao `queue.put(null)` không thể dùng làm tín hiệu dừng?
5. Nếu queue đang đầy khi coordinator gửi sentinel, `put` có thể làm gì?
6. Vì sao không nên gửi sentinel khi producer vẫn còn chạy?
7. `CountDownLatch` nên được giảm trong khối nào của producer?
8. Nếu một producer bị interrupt trong lúc `put()`, coordinator cần đợi điều gì trước khi gửi sentinel?
9. Nếu dùng `PriorityBlockingQueue`, vì sao sentinel thêm sau cùng vẫn có thể được lấy trước job?
10. `ExecutorService.shutdown()` có đóng queue nghiệp vụ không?
11. Nếu một consumer lỗi trước khi nhận sentinel, coordinator cần theo dõi điều gì?
12. Khi shutdown khẩn cấp, vì sao vẫn cần chính sách cho job còn nằm trong queue?
13. Vì sao tách producer pool và consumer pool có thể tránh thread starvation?
14. Trong ví dụ, tại sao `CountDownLatch.await()` xảy ra trước vòng gửi sentinel?

**Gợi ý đáp án:**

1. Chờ tất cả producer kết thúc việc enqueue.
2. Ba sentinel, một cho mỗi consumer.
3. Một consumer nhận sentinel và thoát; các consumer còn lại có thể tiếp tục chờ queue.
4. `BlockingQueue` không cho phép null.
5. Chờ tới khi consumer lấy bớt phần tử hoặc thread điều phối bị interrupt.
6. Consumer có thể lấy sentinel và thoát trước khi producer thêm các job còn lại.
7. Trong `finally` để bảo đảm báo hoàn tất kể cả khi có lỗi hoặc return sớm.
8. Đợi tất cả producer đã dừng, kể cả producer bị interrupt, thông qua latch hoặc Future.
9. Queue ưu tiên lấy theo comparator, không theo thứ tự thêm.
10. Không. Nó quản lý executor task, không đóng queue nghiệp vụ.
11. Future consumer, số consumer còn sống và số sentinel còn cần phát.
12. Vì các job có thể chưa xử lý; cần lưu, retry, chuyển nơi khác hoặc bỏ theo nghiệp vụ.
13. Producer có thể block ở put và consumer block ở take; pool riêng bảo đảm nhóm này không chiếm hết worker của nhóm kia.
14. Để chứng minh không còn producer nào có thể enqueue sau khi sentinel được thêm.

## 14. Tài liệu tham khảo

- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng producer/consumer, put/take và giới hạn null.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): phối hợp chờ nhiều tác vụ hoàn tất và memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown, shutdownNow và vòng đời executor.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái, cancellation và chờ tác vụ.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): queue FIFO có giới hạn dung lượng.
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): queue ưu tiên và khác biệt với FIFO.

**Ghi nhớ:** `BlockingQueue` không có thao tác close chung cho producer và consumer. Với graceful shutdown, hãy ngừng nhận việc mới, chờ tất cả producer kết thúc, rồi gửi một sentinel cho mỗi consumer; consumer xử lý các phần tử trước sentinel và thoát. Với immediate shutdown, dùng interruption/cancellation và quyết định rõ số job còn lại sẽ được lưu, retry hay bỏ. Theo dõi Future của producer/consumer, bảo đảm latch luôn được giảm trong `finally`, và đừng giả định executor shutdown tự đóng queue nghiệp vụ.
