# Lựa chọn hàng đợi theo thứ tự, dung lượng và chiến lược chờ

Chọn một hàng đợi đồng thời không chỉ là chọn cấu trúc lưu phần tử. Trong Java, các implementation của `BlockingQueue` và các interface liên quan quyết định **thứ tự phần tử được lấy ra, số phần tử có thể chờ, cách producer phối hợp với consumer và hành vi khi hệ thống quá tải**. Chọn sai queue có thể làm backlog tăng không kiểm soát, làm mất thứ tự nghiệp vụ hoặc khiến worker chờ lâu ngoài dự kiến.

Bài thuộc chương **BlockingQueue** của module `JAVA_VERSION_JAVA5`. Mục tiêu của module là hệ thống hóa các API Java 5 vẫn hữu ích trong Java hiện đại; vì vậy bài tập trung vào các queue concurrent còn được sử dụng như `ArrayBlockingQueue`, `LinkedBlockingQueue`, `SynchronousQueue`, `PriorityBlockingQueue`, `DelayQueue`, `LinkedTransferQueue` và `LinkedBlockingDeque`.

## 1. Ba câu hỏi trước khi chọn queue

Trước khi chọn implementation, hãy xác định ba yêu cầu:

1. **Thứ tự lấy phần tử:** FIFO, theo độ ưu tiên, theo thời điểm hết hạn hay chuyển giao trực tiếp cho consumer?
2. **Dung lượng:** cần buffer hữu hạn để giới hạn backlog hay cần queue không giới hạn theo hợp đồng API?
3. **Chiến lược khi không thể thêm ngay:** producer chờ, thử thêm và nhận kết quả, chờ có timeout hay chuyển giao trực tiếp?

Ba câu hỏi này thường quyết định phần lớn lựa chọn. Sau đó mới cân nhắc fairness, bộ nhớ, throughput, độ trễ và cách vận hành.

## 2. Bảng so sánh các implementation phổ biến

| Queue | Thứ tự lấy phần tử | Dung lượng | Hành vi đặc trưng |
| --- | --- | --- | --- |
| `ArrayBlockingQueue` | FIFO | Bounded, capacity cố định | Buffer dạng mảng; có tùy chọn fairness |
| `LinkedBlockingQueue` | FIFO | Có thể bounded; mặc định capacity rất lớn | Buffer liên kết; phù hợp producer-consumer |
| `SynchronousQueue` | Không lưu phần tử | Không có buffer, capacity bằng 0 | Direct handoff giữa producer và consumer |
| `PriorityBlockingQueue` | Theo priority/comparator | Không giới hạn theo capacity nghiệp vụ | Phần tử ưu tiên cao hơn được lấy trước |
| `DelayQueue` | Theo thời điểm delay hết hạn | Không giới hạn theo capacity nghiệp vụ | Chỉ lấy được phần tử đã đến hạn |
| `LinkedTransferQueue` | FIFO theo thứ tự queue | Không giới hạn theo capacity nghiệp vụ | Hỗ trợ transfer để producer chờ consumer nhận |
| `LinkedBlockingDeque` | Hai đầu deque | Có thể bounded; mặc định capacity rất lớn | Thêm/lấy ở đầu hoặc cuối |

Các queue này đều có mục đích riêng. “Không giới hạn” trong bảng mô tả hợp đồng capacity của API, không có nghĩa bộ nhớ máy tính vô hạn. Queue không giới hạn vẫn có thể làm heap tăng đến mức gây áp lực GC hoặc hết bộ nhớ nếu producer vượt consumer trong thời gian dài.

## 3. FIFO: chọn `ArrayBlockingQueue` hoặc `LinkedBlockingQueue`

Nếu nghiệp vụ yêu cầu phần tử được lấy theo thứ tự đưa vào, hai lựa chọn phổ biến là `ArrayBlockingQueue` và `LinkedBlockingQueue`.

### `ArrayBlockingQueue`

`ArrayBlockingQueue` là bounded FIFO queue dùng một mảng có kích thước cố định:

```java
BlockingQueue<Job> jobs = new ArrayBlockingQueue<Job>(500);
```

Đặc điểm:

- Capacity phải được chỉ định khi tạo queue và không thay đổi.
- Không cần tạo node liên kết cho từng phần tử; bộ nhớ lưu trữ queue được cấp theo capacity.
- Khi đầy, `put` chờ, `offer` trả `false` hoặc timed `offer` chờ trong giới hạn.
- Constructor có thể nhận tham số fairness để điều phối các producer/consumer đang chờ.

```java
BlockingQueue<Job> fairJobs =
    new ArrayBlockingQueue<Job>(500, true);
```

Nên cân nhắc khi cần giới hạn backlog rõ ràng, muốn biết trước dung lượng buffer và cần FIFO. Capacity cần được chọn theo tốc độ đến, tốc độ xử lý, bộ nhớ cho mỗi job và thời gian chờ chấp nhận được.

### `LinkedBlockingQueue`

`LinkedBlockingQueue` dùng các node liên kết và cho phép chỉ định capacity:

```java
BlockingQueue<Job> jobs =
    new LinkedBlockingQueue<Job>(500);
```

Nếu không truyền capacity, constructor mặc định dùng giới hạn rất lớn `Integer.MAX_VALUE`. Vì vậy, khi cần backpressure hữu hạn, nên chỉ định capacity rõ ràng.

Đặc điểm:

- FIFO.
- Có thể dùng như bounded queue khi truyền capacity.
- Có thể tạo số node theo số phần tử đang được lưu, thay vì cấp trước một mảng có capacity cố định.
- API không cung cấp tham số fairness như `ArrayBlockingQueue`.

### Chọn giữa hai queue FIFO

| Tiêu chí | `ArrayBlockingQueue` | `LinkedBlockingQueue` |
| --- | --- | --- |
| Cấu trúc | Mảng vòng có kích thước cố định | Node liên kết |
| Capacity | Bắt buộc chỉ định | Có thể chỉ định; mặc định rất lớn |
| Bộ nhớ queue | Vùng lưu trữ theo capacity | Node phát sinh theo phần tử |
| Fairness | Có lựa chọn fairness trong constructor | Không có tham số fairness tương ứng |
| Dùng khi | Muốn capacity cố định, dễ kiểm soát buffer | Muốn FIFO và có thể chọn capacity theo tải |

Không nên kết luận queue nào luôn nhanh hơn. Hiệu năng phụ thuộc số producer/consumer, contention, kích thước phần tử, GC, fairness và tải thực tế. Hãy benchmark workload đại diện nếu throughput là yêu cầu quan trọng.

## 4. Direct handoff: chọn `SynchronousQueue`

`SynchronousQueue` không lưu phần tử để consumer lấy sau. Mỗi thao tác thêm cần được ghép với một consumer nhận phần tử:

```java
BlockingQueue<Runnable> handoff =
    new SynchronousQueue<Runnable>();
```

Các phương thức thêm có ý nghĩa:

- `offer(task)` thành công khi có consumer nhận ngay; nếu không có thì trả `false`.
- `put(task)` chờ cho đến khi consumer nhận hoặc producer bị interrupt.
- `offer(task, timeout, unit)` chờ consumer trong thời hạn rồi trả `false` nếu không có handoff.
- `add(task)` ném `IllegalStateException` nếu không thể chuyển giao ngay.

Queue này phù hợp khi producer chỉ muốn giao công việc khi có worker sẵn sàng nhận. Nó được dùng trong một số cấu hình executor có khả năng mở rộng worker theo nhu cầu.

Không chọn `SynchronousQueue` nếu cần buffer để hấp thụ burst. Vì không lưu backlog, producer có thể phải chờ hoặc nhận kết quả từ chối thường xuyên khi consumer không sẵn sàng.

## 5. Priority: chọn `PriorityBlockingQueue`

Khi phần tử cần được lấy theo mức ưu tiên thay vì FIFO, dùng `PriorityBlockingQueue`:

```java
BlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(32, jobComparator);
```

Queue lấy phần tử có thứ tự ưu tiên theo `Comparable` hoặc `Comparator`. Phần tử có thứ tự ưu tiên cao hơn theo quy tắc comparator sẽ nằm ở đầu và được lấy trước.

Các điểm cần nhớ:

- `PriorityBlockingQueue` không giới hạn số phần tử theo capacity nghiệp vụ; constructor capacity chỉ là gợi ý kích thước ban đầu.
- `put` không chờ vì queue đầy theo capacity; queue không có giới hạn đầy hữu hạn để áp dụng backpressure.
- `offer` thông thường nhận phần tử, trừ các lỗi như null hoặc lỗi so sánh.
- Iterator không bảo đảm duyệt theo thứ tự priority; muốn lấy theo priority, dùng `poll()` hoặc `take()` lặp lại.
- Các phần tử có cùng mức ưu tiên không được bảo đảm FIFO nếu comparator không thêm tiêu chí phụ.

Ví dụ comparator:

```java
final class Job {
    final int priority;
    final long sequence;
    final String name;

    Job(int priority, long sequence, String name) {
        this.priority = priority;
        this.sequence = sequence;
        this.name = name;
    }
}

Comparator<Job> order =
    Comparator.comparingInt((Job job) -> job.priority)
              .thenComparingLong(job -> job.sequence);
```

Ví dụ trên sắp xếp priority tăng dần; nếu quy ước số nhỏ hơn là ưu tiên cao hơn, job có priority nhỏ được lấy trước. `sequence` tạo thứ tự phụ ổn định cho các job cùng mức ưu tiên. Nếu số lớn hơn mới là ưu tiên cao, cần đảo comparator theo quy ước nghiệp vụ.

Priority queue có thể gây starvation: job ưu tiên thấp có thể chờ rất lâu nếu job ưu tiên cao liên tục đến. Nếu cần bảo đảm thời gian chờ, cân nhắc aging (tăng priority theo thời gian), chia nhiều queue theo mức ưu tiên hoặc scheduler có chính sách công bằng.

## 6. Delay: chọn `DelayQueue`

`DelayQueue` là queue không giới hạn chứa phần tử triển khai `Delayed`. Phần tử chỉ có thể được lấy khi delay của nó đã hết:

```java
public interface Delayed extends Comparable<Delayed> {
    long getDelay(TimeUnit unit);
}
```

Ví dụ một phần tử hết hạn theo thời gian tương đối:

```java
final class ExpiringTask implements Delayed {
    private final long deadlineNanos;
    private final String id;

    ExpiringTask(String id, long delay, TimeUnit unit) {
        this.id = id;
        this.deadlineNanos =
            System.nanoTime() + unit.toNanos(delay);
    }

    public long getDelay(TimeUnit unit) {
        long remaining = deadlineNanos - System.nanoTime();
        return unit.convert(remaining, TimeUnit.NANOSECONDS);
    }

    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }
        ExpiringTask that = (ExpiringTask) other;
        return Long.compare(this.deadlineNanos, that.deadlineNanos);
    }

    public String getId() {
        return id;
    }
}
```

Sử dụng:

```java
DelayQueue<ExpiringTask> expirations =
    new DelayQueue<ExpiringTask>();

expirations.put(
    new ExpiringTask("session-42", 30, TimeUnit.SECONDS)
);

ExpiringTask expired = expirations.take();
```

`take()` chờ cho đến khi phần tử ở đầu queue hết delay. Phần tử có thời gian còn lại ngắn nhất được xét trước.

Phù hợp với:

- Quản lý tác vụ cần chạy sau một khoảng delay.
- Hết hạn session/cache entry theo thời gian tương đối.
- Retry có lịch chờ hoặc tác vụ trì hoãn trong một process.

Không dùng `DelayQueue` như một bộ lập lịch bền vững. Phần tử nằm trong heap của process; khi process dừng, queue trong bộ nhớ không tự lưu lại lịch. Nếu cần lịch tồn tại qua restart, cần lưu deadline ở storage bền vững hoặc dùng scheduler chuyên dụng.

## 7. Transfer: chọn `LinkedTransferQueue`

`LinkedTransferQueue` triển khai `TransferQueue` và `BlockingQueue`. Nó hỗ trợ cả enqueue thông thường lẫn thao tác chuyển giao có thể chờ consumer:

```java
TransferQueue<Message> messages =
    new LinkedTransferQueue<Message>();
```

Các thao tác đáng chú ý:

| Phương thức | Ý nghĩa |
| --- | --- |
| `put(e)` | Đưa phần tử vào queue; không chờ consumer nhận |
| `offer(e)` | Đưa phần tử vào queue ngay |
| `transfer(e)` | Chờ cho đến khi consumer nhận phần tử |
| `tryTransfer(e)` | Chỉ chuyển giao nếu consumer có thể nhận ngay; nếu không trả `false` |
| `tryTransfer(e, timeout, unit)` | Chờ consumer nhận trong thời hạn |
| `hasWaitingConsumer()` | Ước lượng có consumer đang chờ nhận hay không |

Khác biệt quan trọng: `LinkedTransferQueue` có thể giữ phần tử trong queue, nhưng `transfer` yêu cầu producer đợi đến khi consumer nhận. Đây là lựa chọn khi một số message cần xác nhận handoff ở mức consumer đã lấy, trong khi các message khác có thể enqueue bình thường.

Queue này không có capacity hữu hạn để tạo backpressure theo số phần tử. Nếu producer liên tục dùng `put` hoặc `offer` mà consumer không theo kịp, backlog vẫn có thể tăng. Dùng `transfer` không thay thế chính sách timeout, lưu bền vững hay giới hạn tải toàn hệ thống.

## 8. Hai đầu: chọn `LinkedBlockingDeque`

`BlockingDeque` mở rộng `BlockingQueue` và cho phép thêm/lấy phần tử ở cả đầu và cuối. `LinkedBlockingDeque` là implementation liên kết, có thể bounded:

```java
BlockingDeque<String> deque =
    new LinkedBlockingDeque<String>(100);
```

Các thao tác tiêu biểu:

- `putFirst(e)` / `putLast(e)`: chờ capacity rồi thêm ở đầu/cuối.
- `offerFirst(e)` / `offerLast(e)`: thử thêm ngay.
- `takeFirst()` / `takeLast()`: chờ phần tử rồi lấy ở đầu/cuối.
- `pollFirst(timeout, unit)` / `pollLast(timeout, unit)`: chờ lấy phần tử trong thời hạn.

Deque có thể được dùng như FIFO khi thêm cuối và lấy đầu, hoặc như LIFO khi thêm/lấy cùng một đầu. LIFO hữu ích trong một số thuật toán work stack, nhưng có thể khiến phần tử cũ chờ lâu nếu phần tử mới liên tục được thêm vào.

Chỉ dùng deque khi nghiệp vụ thật sự cần thao tác hai đầu hoặc cần mô hình work queue/stack. Nếu chỉ cần FIFO producer-consumer, `BlockingQueue` thường thể hiện ý định rõ hơn.

## 9. Chọn theo dung lượng và backpressure

Dung lượng queue quyết định số công việc có thể chờ trong bộ nhớ:

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Phải giới hạn backlog hữu hạn | `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)` |
| Không cần buffer, chỉ giao khi consumer sẵn sàng | `SynchronousQueue` |
| Ưu tiên theo comparator, chấp nhận không có capacity hữu hạn | `PriorityBlockingQueue` |
| Chờ đến thời điểm hết delay | `DelayQueue` |
| Có enqueue bình thường và handoff chờ consumer | `LinkedTransferQueue` |
| Cần thêm/lấy từ cả hai đầu và có thể giới hạn capacity | `LinkedBlockingDeque(capacity)` |

Khi queue bounded đầy, lựa chọn thao tác thêm quyết định backpressure:

- `put` chặn producer đến khi có chỗ.
- `offer` trả `false` ngay để caller xử lý overload.
- `offer(timeout, unit)` chờ trong ngân sách thời gian rồi trả `false` nếu vẫn đầy.
- `add` ném exception nếu không thêm được ngay.

Với queue không giới hạn theo API như `PriorityBlockingQueue` hoặc `LinkedTransferQueue`, `put` không tạo backpressure do capacity. Cần một giới hạn ở tầng khác như semaphore, rate limiter, admission control hoặc queue bounded phía trước nếu cần kiểm soát lượng công việc đang chờ.

## 10. Fairness: công bằng giữa luồng chờ

Fairness là chính sách chọn producer/consumer đang chờ được tiếp cận queue. Nó khác với thứ tự phần tử:

- FIFO là thứ tự các phần tử được lấy ra.
- Priority là thứ tự phần tử theo comparator.
- Fairness là chính sách phân phối cơ hội cho các luồng đang chờ.

`ArrayBlockingQueue` cho phép chọn fairness trong constructor:

```java
BlockingQueue<Job> queue =
    new ArrayBlockingQueue<Job>(100, true);
```

`SynchronousQueue` cũng có constructor nhận fairness. Fairness có thể giảm starvation giữa các luồng đang chờ, nhưng thường làm giảm throughput hoặc tăng chi phí điều phối.

Không nên suy ra rằng mọi queue FIFO đều công bằng giữa các producer. `LinkedBlockingQueue` không cung cấp tham số fairness tương ứng. Chỉ bật fairness khi tính công bằng giữa các luồng là yêu cầu có ý nghĩa, và đo lại hiệu năng.

## 11. Chiến lược chờ khi lấy phần tử

Chọn queue còn cần quyết định consumer chờ như thế nào:

| Phương thức lấy | Khi queue rỗng |
| --- | --- |
| `remove()` | Ném `NoSuchElementException` |
| `poll()` | Trả `null` ngay |
| `take()` | Chờ đến khi có phần tử |
| `poll(timeout, unit)` | Chờ trong thời hạn; hết hạn trả `null` |

`null` không phải message hợp lệ của `BlockingQueue`. Vì vậy, `poll()` trả `null` có thể được dùng để biểu thị chưa có phần tử; với `take()`, luồng chỉ trở về khi đã lấy được phần tử hoặc bị interrupt.

Ví dụ consumer dùng timeout để kiểm tra tín hiệu dừng:

```java
while (!Thread.currentThread().isInterrupted()) {
    Job job = queue.poll(500, TimeUnit.MILLISECONDS);
    if (job != null) {
        process(job);
    } else {
        checkShutdownSignal();
    }
}
```

Nếu dùng `take()`, consumer có thể chờ vô hạn khi queue rỗng và cần interrupt hoặc một giao thức sentinel để dừng. Chọn cách chờ theo yêu cầu latency, tải và vòng đời consumer.

## 12. Ví dụ chọn queue cho pipeline xử lý công việc

Giả sử hệ thống nhận job từ API và xử lý ở worker:

```java
BlockingQueue<Job> queue =
    new ArrayBlockingQueue<Job>(300);

ExecutorService consumers = Executors.newFixedThreadPool(4);

for (int i = 0; i < 4; i++) {
    consumers.submit(() -> {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    });
}

boolean accepted = queue.offer(
    incomingJob, 100, TimeUnit.MILLISECONDS
);

if (!accepted) {
    respondOverloaded();
}
```

Lựa chọn ở đây:

- FIFO bảo toàn thứ tự enqueue trong queue.
- Capacity 300 giới hạn số job chờ trong bộ nhớ.
- Timed `offer` giới hạn thời gian request producer phải chờ.
- Consumer dùng `take` để chờ khi queue rỗng.
- Nếu queue đầy quá 100 ms, API phản hồi overload thay vì giữ request thread vô hạn.

Ví dụ minh họa chính sách queue, chưa phải toàn bộ thiết kế shutdown của service. Trong ứng dụng thật, cần xác định cách dừng consumer, xử lý job đang chạy, bảo đảm dữ liệu không mất và đóng executor theo đúng owner.

## 13. Memory consistency và quyền sở hữu phần tử

`BlockingQueue` có memory consistency effect: **các hành động của luồng A trước khi đặt object vào queue happen-before các hành động của luồng B sau khi truy cập hoặc lấy object đó khỏi queue**. Quan hệ happens-before này công bố các thay đổi đã thực hiện trước enqueue; nó không đồng bộ những lần sửa object diễn ra sau đó.

Ví dụ:

```java
final class Job {
    int input;
}

Job job = new Job();
job.input = 42;
queue.put(job);
```

Consumer:

```java
Job received = queue.take();
System.out.println(received.input); // 42
```

Các thay đổi trước khi enqueue được công bố cho consumer theo hợp đồng memory consistency. Tuy nhiên, queue không làm object mutable trở thành thread-safe:

- Producer không nên tiếp tục sửa object sau khi enqueue nếu consumer có thể đọc cùng lúc.
- Nếu nhiều consumer cùng nhận một tham chiếu qua kênh khác và sửa object, cần đồng bộ riêng.
- Ưu tiên message immutable hoặc quy ước chuyển quyền sở hữu rõ ràng sau enqueue.

## 14. Các tiêu chí vận hành cần theo dõi

Không chọn queue chỉ từ benchmark throughput. Trong vận hành, cần theo dõi:

| Chỉ số | Điều cần biết |
| --- | --- |
| Queue depth | Backlog đang tăng hay giảm? |
| Enqueue wait time | Producer phải chờ bao lâu để thêm phần tử? |
| Offer rejection count | Bao nhiêu công việc bị từ chối do queue đầy hoặc không có consumer? |
| Queue residence time | Công việc chờ bao lâu trước khi consumer lấy? |
| Consumer processing time | Consumer xử lý có chậm hơn tốc độ producer không? |
| Oldest item age | Có phần tử nào bị chờ quá lâu hoặc bị starvation không? |
| Heap/GC pressure | Backlog có giữ quá nhiều object trong bộ nhớ không? |

Với `PriorityBlockingQueue`, theo dõi thời gian chờ theo từng mức ưu tiên để phát hiện starvation. Với `DelayQueue`, theo dõi số phần tử đến hạn nhưng chưa được xử lý. Với `SynchronousQueue`, theo dõi số lần handoff thất bại hoặc producer phải chờ.

## 15. Những lỗi thường gặp khi chọn queue

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng queue không giới hạn cho tải có thể tăng đột biến | Backlog tăng đến khi gây áp lực heap/GC | Dùng bounded queue và chính sách overload rõ ràng |
| Dùng `PriorityBlockingQueue` nhưng kỳ vọng FIFO | Thứ tự xử lý khác thứ tự enqueue | Dùng FIFO queue hoặc comparator thể hiện thứ tự nghiệp vụ |
| Kỳ vọng iterator của priority queue theo thứ tự ưu tiên | Iterator không bảo đảm thứ tự priority | Dùng `poll()`/`take()` để lấy theo priority |
| Dùng `SynchronousQueue` làm buffer | Producer không thể tích lũy task khi consumer bận | Chọn queue bounded nếu cần hấp thụ burst |
| Dùng `DelayQueue` cho lịch bền vững qua restart | Phần tử trong queue chỉ ở bộ nhớ process | Lưu deadline bền vững và khôi phục lịch khi khởi động |
| Dùng `LinkedTransferQueue.put()` nhưng nghĩ producer chờ consumer nhận | `put()` chỉ enqueue, không chờ handoff | Dùng `transfer()` nếu cần đợi consumer nhận |
| Chọn fairness mặc định mà không đo | Có thể giảm throughput hoặc không giải quyết đúng starvation | Xác định yêu cầu công bằng và benchmark |
| Dùng deque nhưng không quy định đầu thêm/lấy | Thứ tự FIFO/LIFO không rõ ràng | Quy định rõ `putFirst/putLast` và `takeFirst/takeLast` |
| Chỉ đo queue size | Không thấy thời gian chờ và độ trễ xử lý | Theo dõi residence time, enqueue wait và oldest age |
| Cho rằng queue thread-safe bảo vệ object bên trong | Có thể phát sinh data race khi object tiếp tục bị sửa | Dùng immutable message hoặc ownership transfer |

## 16. Bài thực hành

### Bài 1: Chọn FIFO bounded

Một pipeline cần giữ thứ tự nhận job và giới hạn tối đa 1.000 job chờ trong bộ nhớ.

**Gợi ý:** `ArrayBlockingQueue` hoặc `LinkedBlockingQueue<>(1000)`. Chọn theo đặc điểm contention, fairness và benchmark; cả hai đều đáp ứng FIFO bounded.

### Bài 2: Chuyển giao trực tiếp

Producer chỉ được gửi job khi có consumer sẵn sàng nhận ngay, không muốn lưu backlog.

**Đáp án:** `SynchronousQueue`. Dùng `offer` nếu muốn thử ngay hoặc `put` nếu producer được phép chờ consumer nhận.

### Bài 3: Ưu tiên job khẩn cấp

Job có mức ưu tiên, số nhỏ hơn nghĩa là khẩn cấp hơn. Nếu cùng priority, job đến trước cần được lấy trước.

**Gợi ý:** `PriorityBlockingQueue` với comparator sắp priority tăng dần rồi sequence tăng dần. Nếu cần giới hạn backlog, bổ sung admission control hoặc queue bounded ở tầng tiếp nhận.

### Bài 4: Tác vụ chỉ được chạy sau thời điểm hết hạn

Mỗi phần tử có deadline tương đối và consumer không được lấy trước khi hết delay.

**Đáp án:** `DelayQueue` với phần tử triển khai `Delayed`; tính delay bằng thời gian đơn điệu như `System.nanoTime()`.

### Bài 5: Chờ đến khi consumer nhận message

Một producer phải biết consumer đã nhận message trước khi tiếp tục.

**Đáp án:** `LinkedTransferQueue.transfer(e)` hoặc timed `tryTransfer` nếu cần giới hạn thời gian. `put(e)` không có bảo đảm chờ consumer nhận.

### Bài 6: Chọn FIFO hay LIFO

Một thuật toán cần xử lý phần tử mới nhất trước để mô phỏng stack công việc.

**Gợi ý:** `LinkedBlockingDeque`; thêm và lấy cùng một đầu để có hành vi LIFO. Nếu cần FIFO, thêm cuối và lấy đầu.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Bắt đầu từ yêu cầu thứ tự: FIFO dùng `ArrayBlockingQueue`/`LinkedBlockingQueue`; priority dùng `PriorityBlockingQueue`; delay dùng `DelayQueue`; direct handoff dùng `SynchronousQueue`.
2. Dùng queue bounded khi cần giới hạn backlog và tạo backpressure; đặt capacity hữu hạn rõ ràng cho `LinkedBlockingQueue` nếu dùng implementation này.
3. Hiểu queue không giới hạn theo API vẫn có giới hạn bộ nhớ thực tế; theo dõi backlog và có admission control khi cần.
4. Chọn `put`, `offer` hoặc timed `offer` theo ngân sách chờ và chính sách khi quá tải.
5. Dùng `LinkedTransferQueue.transfer` khi cần producer chờ consumer nhận; `put` chỉ enqueue phần tử.
6. Dùng `LinkedBlockingDeque` khi nghiệp vụ cần thao tác hai đầu; quy định rõ FIFO hay LIFO.
7. Bật fairness chỉ khi cần công bằng giữa các luồng chờ và đã đánh giá ảnh hưởng hiệu năng.
8. Không dựa vào iterator của priority queue để lấy thứ tự ưu tiên; dùng thao tác lấy phần tử.
9. Ưu tiên message immutable hoặc chuyển quyền sở hữu sau enqueue; memory consistency của queue không bảo vệ các thay đổi tiếp theo.
10. Đo queue depth, thời gian chờ, rejection, residence time và oldest item age để xác nhận queue phù hợp với tải thực tế.

Lựa chọn queue tốt bắt đầu từ **thứ tự xử lý, giới hạn backlog và cách producer chịu tải ngược**. Khi các yêu cầu này được xác định rõ, implementation của Java giúp thể hiện chính sách đồng thời ngay trong API và làm cho pipeline producer-consumer dễ dự đoán, giám sát và vận hành hơn.
