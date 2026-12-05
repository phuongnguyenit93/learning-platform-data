# BlockingQueue trong mô hình bên sản xuất và bên tiêu thụ

## 1. Producer-consumer giải quyết vấn đề gì?

Trong ứng dụng đồng thời, bên sản xuất (*producer*) tạo công việc hoặc dữ liệu, còn bên tiêu thụ (*consumer*) lấy dữ liệu đó để xử lý. Hai bên thường có tốc độ khác nhau: producer có thể tạo công việc theo đợt, trong khi consumer cần thời gian để xử lý từng phần tử.

Nếu tự chia sẻ một danh sách giữa các luồng, ứng dụng phải tự bảo vệ thao tác thêm, lấy, chờ dữ liệu và đánh thức luồng. `BlockingQueue<E>` cung cấp một hàng đợi an toàn luồng, kết hợp thao tác lưu/lấy phần tử với cơ chế chờ khi queue đầy hoặc rỗng.

`BlockingQueue` được đưa vào Java 5 và vẫn là nền tảng của mô hình producer-consumer hiện đại. Nó được dùng trong pipeline xử lý sự kiện, hàng đợi tác vụ, tiếp nhận message, xử lý log, đọc/ghi dữ liệu theo luồng và điều tiết tải giữa các thành phần.

Điểm cốt lõi:

- Producer có thể chờ khi queue đầy, thay vì tạo backlog không giới hạn.
- Consumer có thể chờ khi queue rỗng, thay vì liên tục kiểm tra và tiêu tốn CPU.
- Queue phối hợp an toàn giữa nhiều producer và nhiều consumer.
- Việc chuyển phần tử qua queue tạo quan hệ bộ nhớ để consumer nhìn thấy dữ liệu producer chuẩn bị trước khi enqueue.
- Queue có thể có capacity hữu hạn để tạo backpressure.

## 2. BlockingQueue là gì?

`BlockingQueue<E>` là một interface trong `java.util.concurrent`, mở rộng `Queue<E>`. Nó định nghĩa các thao tác chèn và lấy phần tử có thể **chờ** khi điều kiện hiện tại chưa cho phép thao tác thành công.

Một queue có thể được dùng với một producer và một consumer, hoặc nhiều producer và nhiều consumer cùng truy cập. Các implementation chuẩn đảm nhiệm đồng bộ nội bộ; ứng dụng không cần tự đặt `synchronized` quanh mỗi lần `put()` hay `take()`.

Ví dụ tối giản:

```java
BlockingQueue<String> messages = new ArrayBlockingQueue<>(10);

// Producer
messages.put("order-created");

// Consumer
String message = messages.take();
```

Nếu queue đầy, `put()` chờ đến khi có chỗ. Nếu queue rỗng, `take()` chờ đến khi có phần tử. Luồng chờ có thể bị interrupt.

### 2.1. BlockingQueue không phải một executor

Queue chỉ vận chuyển phần tử giữa producer và consumer. Nó không tự tạo worker, không tự quản lý vòng đời consumer và không quyết định cách xử lý lỗi nghiệp vụ.

`ThreadPoolExecutor` cũng sử dụng `BlockingQueue<Runnable>` để lưu các tác vụ đang chờ worker. Trong trường hợp đó, queue là một phần của chính sách thực thi thread pool. Còn trong producer-consumer, phần tử queue có thể là message, bản ghi, job hoặc đối tượng nghiệp vụ do ứng dụng định nghĩa.

## 3. Bốn nhóm thao tác chèn và lấy phần tử

`BlockingQueue` cung cấp các phương thức theo bốn cách phản ứng khi không thể thực hiện ngay:

| Cách gọi | Khi queue đầy (chèn) | Khi queue rỗng (lấy) |
| --- | --- | --- |
| Ném exception | `add(e)` ném `IllegalStateException` | `remove()` và `element()` ném `NoSuchElementException` |
| Trả giá trị đặc biệt | `offer(e)` trả `false` | `poll()` trả `null`, `peek()` trả `null` |
| Chờ vô hạn | `put(e)` chờ đến khi có chỗ | `take()` chờ đến khi có phần tử |
| Chờ có thời hạn | `offer(e, timeout, unit)` chờ tối đa thời hạn rồi trả `false` | `poll(timeout, unit)` chờ tối đa thời hạn rồi trả `null` |

### 3.1. Chèn phần tử

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

queue.add("A");
queue.add("B");
// queue.add("C"); // ném IllegalStateException vì queue đầy

boolean accepted = queue.offer("C");
System.out.println(accepted); // false
```

`add()` phù hợp khi queue đầy là tình huống cần báo lỗi ngay. `offer()` phù hợp khi caller muốn tự quyết định nếu queue chưa nhận được phần tử, ví dụ trả lỗi quá tải hoặc thử lại sau.

Khi muốn chờ:

```java
queue.put("C"); // Chờ cho đến khi consumer lấy bớt phần tử.
```

Khi chỉ muốn chờ tối đa một khoảng thời gian:

```java
boolean accepted = queue.offer("C", 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Không có chỗ trong thời hạn đã chọn.
}
```

`put()` và overload `offer` có timeout khai báo `InterruptedException`. Producer cần xử lý interruption đúng cách thay vì nuốt exception.

### 3.2. Lấy phần tử

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);
queue.offer("A");

String first = queue.poll(); // "A", lấy và xóa
String absent = queue.poll(); // null vì queue rỗng
String next = queue.peek(); // null, chỉ xem head
```

Nếu consumer cần chờ dữ liệu:

```java
String message = queue.take();
```

Nếu chỉ chờ trong thời hạn:

```java
String message = queue.poll(500, TimeUnit.MILLISECONDS);
if (message == null) {
    // Hết thời hạn mà chưa có phần tử.
}
```

`take()` phù hợp với consumer chạy liên tục. `poll(timeout, unit)` hữu ích khi consumer cần định kỳ kiểm tra một điều kiện khác hoặc cần phản ứng khi không có dữ liệu trong một khoảng thời gian.

### 3.3. BlockingQueue không chấp nhận null

Các implementation `BlockingQueue` chuẩn không cho phép chèn `null`. Điều này quan trọng vì `poll()` dùng `null` để biểu thị queue rỗng hoặc hết thời hạn chờ.

Không dùng `null` làm message hoặc tín hiệu kết thúc. Nếu cần tín hiệu dừng, hãy dùng một sentinel object riêng (*poison pill*) hoặc cơ chế lifecycle/cancellation rõ ràng.

## 4. Bounded queue và unbounded queue

Capacity quyết định queue có thể giữ bao nhiêu phần tử đang chờ:

- **Bounded queue:** có capacity hữu hạn. Khi đầy, producer phải chờ, thử lại, từ chối hoặc áp dụng chính sách khác.
- **Unbounded queue:** không có giới hạn capacity hữu ích do ứng dụng đặt ra. Producer có thể tiếp tục thêm phần tử cho đến khi gặp giới hạn tài nguyên như heap.

Ví dụ bounded:

```java
BlockingQueue<Job> queue = new ArrayBlockingQueue<>(500);
```

Ví dụ `LinkedBlockingQueue` với capacity tường minh:

```java
BlockingQueue<Job> queue = new LinkedBlockingQueue<>(500);
```

Nếu tạo `new LinkedBlockingQueue<>()` không truyền capacity, queue dùng capacity mặc định rất lớn, gần `Integer.MAX_VALUE`. Trong thiết kế ứng dụng, nên xem đây là queue không giới hạn thực tế.

### 4.1. Bounded queue tạo backpressure

Giả sử producer tạo 1.000 job/giây nhưng consumer chỉ xử lý được 600 job/giây. Nếu queue không giới hạn, backlog tăng khoảng 400 job mỗi giây trong thời gian mất cân bằng. Khi đó:

- Bộ nhớ bị giữ bởi các job chờ tăng dần.
- Thời gian từ lúc enqueue đến lúc xử lý tăng.
- Dữ liệu có thể đã hết hạn trước khi consumer nhận được.
- Áp lực có thể lan sang downstream khi backlog được xử lý dồn dập.

Với bounded queue, khi đủ capacity, producer phải chờ hoặc xử lý tình huống không thể enqueue. Cơ chế này gọi là **backpressure**: tốc độ tiếp nhận được điều tiết theo khả năng tiêu thụ.

```text
Producer nhanh hơn Consumer
          |
          v
     Bounded Queue
          |
     Queue đầy?
       /     \
     Chưa     Có
      |        |
      v        v
  Enqueue    Producer chờ,
             retry hoặc reject
      |
      v
   Consumer xử lý
```

Backpressure không làm consumer xử lý nhanh hơn. Nó giúp hệ thống phản ứng có giới hạn khi đầu vào vượt năng lực xử lý, tránh để backlog tăng vô hạn.

### 4.2. Chọn capacity như thế nào?

Capacity cần dựa trên:

- Mức burst đầu vào mà hệ thống phải hấp thụ.
- Thời gian tối đa một job có thể chờ mà vẫn còn giá trị.
- Kích thước dữ liệu mỗi phần tử giữ trong heap.
- Số consumer và tốc độ xử lý thực tế.
- Khả năng downstream như database, HTTP service hoặc message broker.
- Chính sách khi queue đầy: chờ, trả lỗi, retry hay bỏ phần tử.

Queue lớn không mặc nhiên tốt hơn. Nó có thể che giấu việc consumer đang chậm và làm latency tăng trong thời gian dài. Queue nhỏ cũng không mặc nhiên tốt; nếu quá nhỏ so với burst bình thường, producer sẽ bị chặn thường xuyên.

## 5. Mô hình producer-consumer với nhiều luồng

Một cấu trúc cơ bản:

```text
       Producer A -----+
                       |
       Producer B -----+----> BlockingQueue ----+----> Consumer 1
                       |                        |
       Producer C -----+                        +----> Consumer 2
                                                |
                                                +----> Consumer 3
```

Các producer có thể cùng `put()` hoặc `offer()` phần tử vào queue. Các consumer có thể cùng `take()`; mỗi phần tử được một consumer lấy khỏi queue, nên cùng một phần tử không bị hai consumer cùng nhận qua thao tác lấy thông thường.

Queue FIFO như `ArrayBlockingQueue` và `LinkedBlockingQueue` giữ thứ tự phần tử theo thứ tự chèn thành công. Với nhiều producer đồng thời, thứ tự này là thứ tự queue thực sự nhận phần tử, không nhất thiết là thứ tự thời gian producer bắt đầu gọi `put()`.

Consumer xử lý phần tử sau khi lấy khỏi queue. Nếu xử lý thất bại, queue không tự đưa phần tử trở lại. Việc retry, dead-letter, ghi nhận lỗi hoặc bảo đảm xử lý đúng một lần là trách nhiệm của ứng dụng hoặc hệ thống message bên ngoài.

## 6. Ví dụ hoàn chỉnh: bounded queue, một producer và hai consumer

Ví dụ sau dùng queue có capacity 4. Producer gửi 10 job; hai consumer lấy job bằng `take()`. Khi producer hoàn tất, main thread gửi một poison pill cho mỗi consumer để báo kết thúc.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ProducerConsumerDemo {
    private static final int CONSUMER_COUNT = 2;

    private static final class Job {
        private final int id;

        Job(int id) {
            this.id = id;
        }

        int id() {
            return id;
        }
    }

    private static final Job STOP = new Job(-1);

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        BlockingQueue<Job> queue = new ArrayBlockingQueue<>(4);
        ExecutorService producerExecutor =
                Executors.newSingleThreadExecutor();
        ExecutorService consumerExecutor =
                Executors.newFixedThreadPool(CONSUMER_COUNT);

        List<Future<?>> consumers = new ArrayList<>();

        try {
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                consumers.add(consumerExecutor.submit(() -> {
                    consume(queue);
                    return null;
                }));
            }

            Future<?> producer = producerExecutor.submit(() -> {
                for (int id = 1; id <= 10; id++) {
                    queue.put(new Job(id));
                    System.out.println("Produced " + id);
                }
                return null;
            });

            // Chờ producer gửi xong mọi job trước khi gửi tín hiệu dừng.
            producer.get();

            // Mỗi consumer cần nhận một poison pill.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                queue.put(STOP);
            }

            for (Future<?> consumer : consumers) {
                consumer.get();
            }
        } finally {
            producerExecutor.shutdownNow();
            consumerExecutor.shutdownNow();
        }
    }

    private static void consume(BlockingQueue<Job> queue)
            throws InterruptedException {
        while (true) {
            Job job = queue.take();
            if (job == STOP) {
                System.out.println("Consumer stopped");
                return;
            }
            process(job);
        }
    }

    private static void process(Job job) {
        System.out.println(
                "Consumed " + job.id()
                + " by " + Thread.currentThread().getName());
    }
}
```

### 6.1. Vì sao dùng poison pill?

`BlockingQueue` không có phương thức `close()` hoặc `complete()`. Khi producer hoàn tất, consumer đang chờ trong `take()` không tự biết rằng sẽ không còn dữ liệu mới.

Poison pill là một phần tử đặc biệt theo quy ước của ứng dụng:

- Consumer nhận sentinel thì kết thúc vòng lặp.
- Producer phải gửi sentinel sau khi đã gửi hết dữ liệu bình thường.
- Nếu có nhiều consumer, thường cần một sentinel cho mỗi consumer.
- Sentinel phải phân biệt chắc chắn với dữ liệu hợp lệ; ví dụ trên dùng cùng một object và so sánh identity bằng `==`.

Không gửi poison pill trước khi producer hoàn tất, nếu không consumer có thể dừng trước khi xử lý hết dữ liệu. Với nhiều producer, cần đợi tất cả producer hoàn tất rồi mới gửi sentinel.

### 6.2. Khi nào nên dùng interruption thay poison pill?

Nếu executor quản lý vòng đời consumer, có thể hủy consumer task bằng `cancel(true)` hoặc gọi `shutdownNow()` để gửi interrupt. Consumer đang chờ ở `take()` sẽ nhận `InterruptedException` và có thể kết thúc.

Poison pill thể hiện tín hiệu kết thúc ở cấp giao thức dữ liệu và có thể cho phép consumer hoàn thành các phần tử đã xếp hàng trước sentinel. Interruption là tín hiệu hủy luồng/tác vụ; nó có thể làm consumer dừng ngay và bỏ lại dữ liệu chưa xử lý. Chọn theo yêu cầu shutdown của ứng dụng.

Trong code production, cần xác định rõ điều gì xảy ra nếu producer lỗi, consumer lỗi hoặc main thread bị interrupt. Ví dụ trên gọi `shutdownNow()` trong `finally` để không giữ executor sống khi luồng điều phối kết thúc bất thường; nếu cần shutdown graceful, hãy chờ producer hoàn tất, gửi đủ sentinel, chờ consumer hoàn tất và dùng `awaitTermination()` với timeout.

## 7. Các implementation BlockingQueue phổ biến

Không có một implementation phù hợp cho mọi workload. Một số lựa chọn chuẩn:

| Implementation | Đặc điểm | Trường hợp thường gặp |
| --- | --- | --- |
| `ArrayBlockingQueue` | Mảng cố định, bounded, FIFO | Muốn capacity rõ ràng và giới hạn backlog |
| `LinkedBlockingQueue` | Danh sách liên kết, có thể bounded hoặc gần unbounded | Cần queue FIFO và chọn capacity qua constructor |
| `SynchronousQueue` | Không lưu phần tử; handoff trực tiếp giữa producer và consumer | Producer chỉ chuyển khi có consumer nhận ngay |
| `PriorityBlockingQueue` | Lấy phần tử theo thứ tự ưu tiên, không FIFO | Công việc có mức ưu tiên; cần comparator hợp lệ |
| `DelayQueue` | Chỉ cho lấy phần tử khi delay đã hết | Hàng đợi sự kiện hoặc tác vụ đến hạn |
| `LinkedTransferQueue` | Queue liên kết hỗ trợ transfer trực tiếp hoặc enqueue | Mô hình truyền phần tử linh hoạt giữa producer-consumer |

### 7.1. ArrayBlockingQueue

`ArrayBlockingQueue` là bounded FIFO queue dựa trên mảng. Capacity được xác định khi khởi tạo và không thay đổi.

```java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(1_000);
```

Constructor có tham số `fair`. Khi bật fairness, các luồng chờ thao tác queue được phục vụ theo chính sách công bằng hơn; điều này có thể giảm throughput. Fairness của queue không có nghĩa consumer xử lý xong theo đúng thứ tự thời gian hoặc mọi tầng khác của hệ thống đều công bằng.

### 7.2. LinkedBlockingQueue

`LinkedBlockingQueue` dựa trên node liên kết và có thể giới hạn capacity:

```java
BlockingQueue<Event> bounded =
        new LinkedBlockingQueue<>(1_000);
```

Nếu bỏ capacity, constructor mặc định dùng giới hạn rất lớn. Hãy truyền capacity tường minh nếu queue được dùng để điều tiết tải.

### 7.3. SynchronousQueue

`SynchronousQueue` có capacity bằng 0 theo nghĩa không lưu phần tử để consumer lấy sau. Mỗi lần chèn phải được ghép với một consumer nhận phần tử:

```java
BlockingQueue<Runnable> handoff = new SynchronousQueue<>();
```

Nó phù hợp khi producer chỉ có thể chuyển công việc nếu consumer nhận ngay, ví dụ chính sách handoff của một thread pool. Không dùng nó khi cần buffer để hấp thụ burst.

### 7.4. PriorityBlockingQueue và DelayQueue

`PriorityBlockingQueue` lấy phần tử theo thứ tự tự nhiên hoặc comparator. Nó không bảo đảm FIFO cho phần tử đồng hạng và không có capacity hữu hạn theo constructor thông thường. Nếu cần giới hạn backlog, phải thêm cơ chế điều tiết ở tầng producer.

`DelayQueue` chỉ cho phép lấy phần tử khi thời gian delay của phần tử đã hết. Phần tử phải triển khai `Delayed`. Đây là queue chuyên dụng cho thời điểm đủ điều kiện xử lý, không phải lựa chọn mặc định cho pipeline FIFO.

## 8. Memory consistency: dữ liệu được công bố qua queue

`BlockingQueue` không chỉ bảo vệ cấu trúc queue khỏi truy cập đồng thời. API còn có bảo đảm bộ nhớ:

> Các hành động của một luồng trước khi đặt một đối tượng vào `BlockingQueue` xảy ra trước các hành động của luồng khác sau khi truy cập hoặc lấy đối tượng đó khỏi queue.

Ví dụ:

```java
final class Message {
    int code;
    String text;
}

BlockingQueue<Message> queue = new ArrayBlockingQueue<>(10);

// Producer
Message message = new Message();
message.code = 200;
message.text = "accepted";
queue.put(message);

// Consumer
Message received = queue.take();
System.out.println(received.code); // 200
System.out.println(received.text); // accepted
```

Các thao tác ghi trường trước `put()` được công bố cho consumer sau khi `take()` lấy phần tử. Đây là một quan hệ happens-before được API queue bảo đảm.

Tuy nhiên, queue chỉ chuyển giao an toàn trạng thái đã được chuẩn bị trước khi enqueue. Nếu producer tiếp tục sửa `message.code` hoặc `message.text` sau `put()` trong khi consumer đọc, ứng dụng lại có truy cập mutable state đồng thời. Nên dùng message bất biến (`final` fields/record) hoặc quy định quyền sở hữu: sau khi enqueue, producer không sửa đối tượng nữa.

## 9. Nhiều producer và consumer: các điểm cần thiết kế

### 9.1. Thứ tự với nhiều producer

Với queue FIFO, phần tử được lấy theo thứ tự queue chấp nhận thao tác chèn thành công. Khi nhiều producer chạy đồng thời, không có bảo đảm thứ tự theo thời điểm producer bắt đầu tạo dữ liệu.

Nếu nghiệp vụ cần thứ tự toàn cục theo thời gian hoặc theo sequence, hãy gắn sequence ID khi tạo message bằng cơ chế cấp số an toàn luồng, sau đó thiết kế consumer/reorder logic phù hợp. FIFO queue tự nó không tạo ra thứ tự nghiệp vụ giữa các producer độc lập.

### 9.2. Nhiều consumer không bảo đảm thứ tự hoàn tất

Queue FIFO quyết định thứ tự lấy phần tử. Nhưng nếu consumer 1 lấy A rồi xử lý lâu, consumer 2 lấy B và xử lý nhanh, B có thể hoàn tất trước A.

```text
Queue:       A -> B -> C
               |    |
Consumer 1:    A -------- xử lý lâu -------- hoàn tất
Consumer 2:         B -- hoàn tất

Thứ tự lấy: A, B
Thứ tự hoàn tất: B, A
```

Nếu nghiệp vụ cần xử lý và hoàn tất theo thứ tự, có thể dùng một consumer, phân vùng theo khóa để các phần tử cùng khóa đi cùng một luồng tuần tự, hoặc thêm cơ chế sequence/reorder. Giảm số consumer có thể giảm throughput, vì vậy chỉ áp dụng khi thứ tự là yêu cầu thật sự.

### 9.3. Xử lý lỗi sau khi dequeue

Khi consumer đã `take()` một phần tử, phần tử không còn nằm trong queue. Nếu xử lý thất bại:

- Ghi nhận lỗi và quyết định retry có giới hạn.
- Đưa vào dead-letter queue nếu cần điều tra hoặc xử lý sau.
- Bảo đảm thao tác idempotent nếu có khả năng xử lý lại.
- Không retry vô hạn khiến một message lỗi chặn toàn bộ pipeline.

`BlockingQueue` không cung cấp acknowledgement, visibility timeout hoặc lưu bền vững. Nếu cần những khả năng đó, cân nhắc message broker hoặc cơ chế lưu trữ phù hợp thay vì kỳ vọng queue trong bộ nhớ có semantics của hệ thống messaging.

## 10. Các phương thức hỗ trợ hữu ích

Ngoài nhóm chèn/lấy cơ bản, một số phương thức hữu ích:

| Phương thức | Công dụng | Lưu ý |
| --- | --- | --- |
| `remainingCapacity()` | Ước lượng số phần tử có thể thêm mà không chờ | Giá trị có thể thay đổi ngay sau khi đọc |
| `size()` | Số phần tử hiện tại | Không dùng làm điều kiện đồng bộ |
| `contains(o)` | Kiểm tra phần tử có trong queue | Thường tốn O(n), không phải cơ chế deduplicate nguyên tử |
| `remove(o)` | Xóa một phần tử cụ thể | Không phải thao tác lấy head |
| `drainTo(collection)` | Chuyển nhiều phần tử hiện có sang collection đích | Có thể giảm số lần consumer tương tác với queue |

Ví dụ lấy theo batch:

```java
List<Event> batch = new ArrayList<>(100);
int drained = queue.drainTo(batch, 100);

if (drained > 0) {
    processBatch(batch);
}
```

`drainTo` hữu ích khi xử lý theo lô giúp giảm overhead. Tuy nhiên, các phần tử đã được chuyển khỏi queue trước khi `processBatch` hoàn tất. Nếu xử lý batch thất bại, cần có chính sách retry hoặc phục hồi; queue không tự khôi phục các phần tử.

Không nên viết logic kiểu:

```java
if (queue.remainingCapacity() > 0) {
    queue.put(event);
}
```

Giữa lần đọc `remainingCapacity()` và `put()`, producer khác có thể chiếm chỗ trống. Hãy gọi thẳng `offer()` hoặc `put()` và xử lý kết quả/interrupt theo hợp đồng.

## 11. BlockingQueue và các cách phối hợp khác

| Cách tiếp cận | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| `BlockingQueue` | Cần buffer trong bộ nhớ và producer-consumer tách rời | Không lưu bền vững, không có acknowledgement |
| `ConcurrentLinkedQueue` | Cần queue không blocking và caller tự xử lý khi rỗng | Không có `take()` chờ và không có capacity/backpressure tích hợp |
| `ExecutorService` | Cần giao `Runnable`/`Callable` cho worker và quản lý Future/lifecycle | Queue nội bộ tùy implementation/configuration |
| Message broker | Cần truyền message qua tiến trình/máy, lưu bền vững hoặc acknowledgement | Có thêm vận hành, latency và cấu hình broker |

Chọn công cụ theo semantics cần bảo đảm. `BlockingQueue` là lựa chọn gọn cho phối hợp trong một JVM; không nên dùng nó thay thế một message broker khi cần dữ liệu tồn tại qua restart hoặc trao đổi giữa nhiều process.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer dùng `poll()` trong vòng lặp liên tục | Queue rỗng thì trả ngay, gây busy waiting | Dùng `take()` hoặc `poll(timeout, unit)` |
| Producer dùng queue không giới hạn | Backlog tăng khi consumer chậm | Dùng bounded queue và backpressure |
| Dùng `null` làm tín hiệu kết thúc | BlockingQueue không chấp nhận null | Dùng sentinel riêng hoặc interruption |
| Gửi một poison pill cho nhiều consumer | Chỉ một consumer nhận được sentinel | Gửi đủ sentinel hoặc dùng cơ chế cancellation |
| Gửi sentinel trước khi producer xong | Consumer có thể dừng khi còn dữ liệu | Đợi tất cả producer hoàn tất rồi mới gửi sentinel |
| Cho rằng FIFO bảo đảm thứ tự hoàn tất | Consumer xử lý song song với thời gian khác nhau | Dùng một consumer hoặc sequence/reorder nếu bắt buộc |
| Sửa message sau khi enqueue | Producer và consumer cùng truy cập mutable state | Dùng immutable message hoặc chuyển quyền sở hữu |
| Dựa vào `size()` để quyết định enqueue | Trạng thái queue có thể đổi ngay sau khi đọc | Dùng `offer`, `put` hoặc timed offer |
| Xem BlockingQueue như message broker | Queue trong bộ nhớ không lưu bền vững/ack | Dùng broker khi cần durability và acknowledgement |

## 13. Bài tập tự kiểm tra

### Bài 1: Queue đầy

Một `ArrayBlockingQueue` có capacity 2 và đã chứa hai phần tử. Gọi `offer("C")` trả về gì?

**Đáp án:** Trả `false` ngay vì queue đầy. Nếu muốn chờ có chỗ, dùng `put("C")` hoặc `offer("C", timeout, unit)`.

### Bài 2: Queue rỗng

Consumer gọi `take()` khi queue rỗng. Điều gì xảy ra?

**Đáp án:** Consumer chờ đến khi có phần tử hoặc bị interrupt. Nếu không muốn chờ vô hạn, dùng `poll(timeout, unit)`.

### Bài 3: Backpressure

Producer tạo 1.000 message/giây nhưng consumer chỉ xử lý 500 message/giây. Điều gì có thể xảy ra với unbounded queue?

**Đáp án:** Backlog tăng theo thời gian, làm tăng bộ nhớ và thời gian chờ. Bounded queue buộc producer chờ hoặc xử lý tình huống quá tải, giúp giới hạn backlog.

### Bài 4: Poison pill

Có bốn consumer đang chờ `take()`. Producer đã gửi xong dữ liệu. Nếu dùng poison pill để dừng tất cả consumer, cần gửi bao nhiêu sentinel?

**Đáp án:** Thông thường gửi bốn sentinel, mỗi consumer nhận một sentinel. Cần gửi sau khi mọi producer đã hoàn tất.

### Bài 5: FIFO và nhiều consumer

Queue nhận A rồi B. Consumer xử lý A lâu hơn B. Phần tử nào có thể hoàn tất trước?

**Đáp án:** B có thể hoàn tất trước dù A được lấy trước. FIFO bảo đảm thứ tự lấy phần tử, không bảo đảm thứ tự hoàn tất khi có nhiều consumer.

### Bài 6: Chọn implementation

Một pipeline cần giới hạn backlog ở 200 phần tử và giữ FIFO. Nên bắt đầu với implementation nào?

**Đáp án:** `ArrayBlockingQueue<>(200)` hoặc `LinkedBlockingQueue<>(200)`. Chọn giữa hai loại bằng benchmark và đặc điểm cấp phát/bộ nhớ của workload; cả hai đều có capacity hữu hạn và FIFO.

### Bài 7: Message mutable

Producer tạo một object, enqueue rồi tiếp tục thay đổi trường của object đó. Consumer lấy object và đọc cùng trường. Vì sao có rủi ro?

**Đáp án:** Queue công bố các thao tác trước khi enqueue, nhưng không tự đồng bộ các thay đổi xảy ra sau khi enqueue. Dùng message bất biến hoặc không sửa object sau khi chuyển vào queue.

## 14. Tài liệu đối chiếu

- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng chèn/lấy, các nhóm phương thức, null và memory consistency.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO queue dựa trên mảng.
- [Java SE 25 API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): queue liên kết và capacity.
- [Java SE 25 API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): handoff trực tiếp không lưu phần tử.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): queue ưu tiên.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): phối hợp task và quản lý vòng đời executor.

**Ghi nhớ:** `BlockingQueue` là điểm trao đổi an toàn luồng giữa producer và consumer. Dùng `put`/`take` khi cần chờ, `offer`/`poll` khi cần kiểm soát kết quả hoặc timeout, và chọn bounded capacity khi cần backpressure. Queue bảo vệ việc chuyển giao phần tử; ứng dụng vẫn phải thiết kế shutdown, xử lý lỗi, thứ tự nghiệp vụ và quyền sở hữu dữ liệu.
