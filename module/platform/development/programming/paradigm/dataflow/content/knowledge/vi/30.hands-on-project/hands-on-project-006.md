# Xây pipeline BlockingQueue có bộ đệm hữu hạn và kết thúc rõ ràng

Một pipeline producer-consumer thường có tốc độ tạo dữ liệu khác tốc độ xử lý. Nếu producer phát nhanh hơn consumer, một hàng đợi không giới hạn có thể giữ ngày càng nhiều object trong heap, làm tăng garbage collection và cuối cùng gây OutOfMemoryError. Nếu hàng đợi quá nhỏ hoặc cách kết thúc không rõ ràng, producer có thể bị chặn mãi, consumer có thể thoát quá sớm hoặc chương trình không kết thúc.

Dự án này xây một pipeline Java 17 sử dụng BlockingQueue có sức chứa hữu hạn. Nhiều producer gửi công việc vào queue; nhiều consumer lấy công việc và xử lý. Khi queue đầy, producer chờ bằng cơ chế blocking thay vì tiếp tục tích lũy dữ liệu. Khi tất cả producer đã kết thúc, coordinator gửi một poison pill cho mỗi consumer để báo kết thúc một cách tường minh.

Bài thuộc chương **Dự án thực hành** của module DATAFLOW_PROGRAMMING. Dự án tập trung vào thiết kế bounded buffer, backpressure, đồng bộ producer-consumer, kết thúc nhiều consumer, xử lý interruption và kiểm thử các invariant của pipeline.

## 1. Mục tiêu dự án

Sau khi hoàn thành, bạn có thể:

1. Xây dựng pipeline producer-consumer bằng Java BlockingQueue.
2. Chọn ArrayBlockingQueue để giới hạn số phần tử được giữ trong buffer.
3. Giải thích backpressure khi producer nhanh hơn consumer.
4. Chạy nhiều producer và consumer đồng thời.
5. Phân biệt queue rỗng, queue đầy và queue đã kết thúc.
6. Thiết kế poison pill có kiểu dữ liệu riêng.
7. Bảo đảm chỉ gửi tín hiệu kết thúc sau khi tất cả producer đã dừng.
8. Gửi đúng số poison pill cho nhiều consumer.
9. Dùng interruption để hủy pipeline có kiểm soát.
10. Đo queue depth, throughput và thời gian chờ.
11. Kiểm thử không mất record, không xử lý trùng và không treo khi kết thúc.
12. Mở rộng project với retry, dead-letter queue và graceful shutdown.

## 2. Bài toán cần giải quyết

Xây một pipeline xử lý WorkItem với cấu hình ban đầu:

| Thành phần | Giá trị |
| --- | ---: |
| Producer | 3 |
| Consumer | 2 |
| Số item mỗi producer | 10 |
| Queue capacity | 5 |
| Tổng item dự kiến | 30 |

Mỗi producer tạo 10 item. Consumer lấy item từ queue và xử lý. Queue chỉ được giữ tối đa 5 item cùng lúc. Khi queue đầy, lời gọi put của producer phải chờ cho tới khi có consumer lấy bớt item.

Sau khi cả ba producer kết thúc, chương trình phải gửi hai tín hiệu STOP. Mỗi consumer nhận một tín hiệu rồi thoát. Main thread đợi producer và consumer kết thúc trước khi in kết quả.

### 2.1. Điều kiện hoàn thành

- Có đúng 30 data item được tạo trong lần chạy bình thường.
- Mỗi item có identity duy nhất theo cặp producerId và sequence.
- Queue không vượt quá capacity 5.
- Consumer chỉ xử lý data item, không xem STOP là dữ liệu nghiệp vụ.
- Không gửi STOP khi còn producer đang hoạt động.
- Có đúng một STOP cho mỗi consumer.
- Chương trình kết thúc sau khi mọi consumer đã nhận STOP.
- Không dùng vòng lặp busy-wait để kiểm tra queue.

## 3. Kiến trúc tổng thể

~~~mermaid
flowchart LR
    P1["Producer 1"] --> Q["ArrayBlockingQueue<br/>capacity = 5"]
    P2["Producer 2"] --> Q
    P3["Producer 3"] --> Q
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    C1 --> S["Processing result"]
    C2 --> S
    M["Coordinator"] -->|Start producers| P1
    M -->|Start consumers| C1
    M -->|After all producers join: STOP x N| Q
~~~

Queue là ranh giới trao đổi dữ liệu giữa hai nhóm tác vụ. Producer không cần biết consumer nào sẽ nhận item. Consumer cũng không cần biết producer nào tạo item ngoài metadata nằm trong WorkItem.

Coordinator chịu trách nhiệm vòng đời:
1. Khởi động consumer.
2. Khởi động producer.
3. Đợi mọi producer kết thúc.
4. Đưa STOP vào queue.
5. Đợi mọi consumer kết thúc.
6. Báo cáo số lượng xử lý.

## 4. Vì sao dùng BlockingQueue?

BlockingQueue cung cấp các thao tác đồng bộ hóa sẵn có:

| Phương thức | Khi queue đầy/rỗng | Cách dùng |
| --- | --- | --- |
| put(item) | Chờ nếu đầy | Producer cần backpressure |
| take() | Chờ nếu rỗng | Consumer đợi dữ liệu |
| offer(item) | Trả false nếu đầy | Không muốn chờ |
| offer(item, timeout, unit) | Chờ tối đa timeout | Cần giới hạn thời gian chờ |
| poll() | Trả null nếu rỗng | Đọc không chờ |
| poll(timeout, unit) | Chờ tối đa timeout | Consumer cần timeout |

Trong project này, dùng put và take. Producer bị chặn khi buffer đầy; consumer bị chặn khi buffer rỗng. JVM và queue phối hợp đánh thức thread khi trạng thái thay đổi.

Không dùng cách kiểm tra queue.isEmpty() liên tục rồi gọi poll. Cách đó vừa tốn CPU vừa có race condition: queue có thể đổi trạng thái ngay sau lần kiểm tra.

## 5. Chọn bounded buffer

ArrayBlockingQueue có capacity cố định khi khởi tạo:

~~~java
BlockingQueue<WorkItem> queue = new ArrayBlockingQueue<>(5);
~~~

Capacity phải lớn hơn 0. Khi đã tạo, queue không tự tăng kích thước.

Lợi ích:
- Giới hạn số item chờ trong memory.
- Tạo backpressure tự nhiên lên producer.
- Giúp ước lượng upper bound cho số phần tử trong buffer.
- Làm hành vi overload rõ ràng hơn.

Capacity không phải giới hạn tổng số item trong toàn pipeline. Ngoài queue, còn có item đang được consumer xử lý, object tạm trong producer và buffer của source/sink. Với C consumer, số item đang xử lý có thể lên tới C; vì vậy một ước lượng đơn giản cho số item đang được giữ bởi queue và consumer là capacity + consumerCount, chưa tính các bản sao và buffer khác.

### 5.1. Công bằng giữa thread

ArrayBlockingQueue cho phép chọn fair hoặc non-fair lock qua constructor. Fair mode ưu tiên thread chờ lâu hơn theo cơ chế lock fairness nhưng có thể giảm throughput. Project dùng non-fair mặc định để giữ ví dụ đơn giản. Chỉ bật fair mode khi yêu cầu fairness có căn cứ từ đo đạc hoặc semantics.

## 6. Backpressure khi queue đầy

Giả sử producer tạo 100 item/giây nhưng consumer chỉ xử lý được 60 item/giây. Queue sẽ tăng dần. Với queue hữu hạn, đến khi queue đầy, producer phải chờ tại put.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    P->>Q: put(item 1)
    P->>Q: put(item 2)
    P->>Q: put(item 3)
    Note over Q: Queue reaches capacity
    P->>Q: put(item 4)
    Note over P: Producer blocks
    C->>Q: take()
    Q-->>P: Capacity becomes available
    P->>Q: put(item 4) completes
~~~

Backpressure ở đây truyền ngược từ consumer tới producer qua thao tác blocking. Producer giảm tốc độ phát theo tốc độ queue được giải phóng.

Điều này bảo vệ memory nhưng có tác động:
- Producer có thể giữ tài nguyên trong lúc chờ.
- Nếu producer thread dùng chung pool với consumer, có nguy cơ starvation.
- Nếu downstream ngừng hoạt động, producer có thể chờ vô thời hạn.
- Throughput toàn pipeline bị giới hạn bởi stage chậm nhất.

Bounded queue không làm hệ thống tự xử lý được overload kéo dài. Nó biến overload thành một điểm chờ có giới hạn để hệ thống có thể kiểm soát.

## 7. Mô hình dữ liệu và tín hiệu kết thúc

Không dùng null làm tín hiệu kết thúc vì BlockingQueue không cho phép null. Không dùng một giá trị nghiệp vụ như số âm hoặc chuỗi rỗng làm sentinel nếu giá trị đó có thể là dữ liệu hợp lệ.

Dùng một loại message có hai trạng thái rõ ràng:

~~~java
enum Kind {
    DATA,
    STOP
}

record WorkItem(Kind kind, int producerId, int sequence) {
    static WorkItem data(int producerId, int sequence) {
        return new WorkItem(Kind.DATA, producerId, sequence);
    }

    static WorkItem stop() {
        return new WorkItem(Kind.STOP, -1, -1);
    }
}
~~~

STOP không phải WorkItem nghiệp vụ. Nó là control message để báo consumer dừng vòng lặp.

Nếu hệ thống cần giữ payload tổng quát, có thể dùng sealed interface với Data và Stop làm hai record riêng. Cách đó giúp compiler và pattern matching biểu diễn rõ các loại message.

## 8. Quy tắc gửi poison pill với nhiều producer

Điểm quan trọng nhất của project là thứ tự kết thúc.

Đúng:
1. Khởi động consumer.
2. Khởi động tất cả producer.
3. Đợi tất cả producer kết thúc bằng join.
4. Coordinator gửi một STOP cho mỗi consumer.
5. Đợi tất cả consumer kết thúc.

Sai:
- Mỗi producer tự gửi STOP ngay khi producer đó xong.
- Gửi STOP ngay sau khi khởi động producer.
- Chỉ gửi một STOP trong khi có nhiều consumer.
- Gửi STOP trước khi producer cuối cùng hoàn tất.

Nếu producer A gửi STOP nhưng producer B vẫn còn dữ liệu, một consumer có thể nhận STOP và thoát trước khi B gửi hết item. Khi đó dữ liệu còn lại có thể không được xử lý.

Với N consumer, gửi N STOP. Mỗi consumer thoát ngay khi lấy được STOP đầu tiên. Vì consumer đã thoát sẽ không lấy STOP tiếp theo, các STOP còn lại sẽ được các consumer khác nhận.

## 9. Thực hiện project bằng Java 17

Tạo file BoundedQueuePipeline.java. Mã dưới đây là một chương trình hoàn chỉnh, dùng ba producer, hai consumer và ArrayBlockingQueue capacity 5.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;

public class BoundedQueuePipeline {
    private static final int PRODUCER_COUNT = 3;
    private static final int CONSUMER_COUNT = 2;
    private static final int ITEMS_PER_PRODUCER = 10;
    private static final int QUEUE_CAPACITY = 5;

    enum Kind {
        DATA,
        STOP
    }

    record WorkItem(Kind kind, int producerId, int sequence) {
        static WorkItem data(int producerId, int sequence) {
            return new WorkItem(Kind.DATA, producerId, sequence);
        }

        static WorkItem stop() {
            return new WorkItem(Kind.STOP, -1, -1);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<WorkItem> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);

        LongAdder processed = new LongAdder();
        AtomicReference<Throwable> producerFailure =
            new AtomicReference<>();

        List<Thread> producers = new ArrayList<>();
        List<Thread> consumers = new ArrayList<>();

        try {
            // Start consumers first so producers always have active receivers.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                Thread consumer = new Thread(
                    () -> consume(queue, processed),
                    "consumer-" + i
                );
                consumers.add(consumer);
                consumer.start();
            }

            // Start all producers.
            for (int i = 0; i < PRODUCER_COUNT; i++) {
                final int producerId = i;
                Thread producer = new Thread(
                    () -> produce(
                        queue,
                        producerId,
                        ITEMS_PER_PRODUCER,
                        producerFailure
                    ),
                    "producer-" + producerId
                );
                producers.add(producer);
                producer.start();
            }

            // Wait until no producer can enqueue more data.
            for (Thread producer : producers) {
                producer.join();
            }

            // One control message for each consumer.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                queue.put(WorkItem.stop());
            }

            // Wait until every consumer has received its STOP message.
            for (Thread consumer : consumers) {
                consumer.join();
            }
        } catch (InterruptedException interrupted) {
            // Cancellation path: stop workers and preserve interrupt status.
            producers.forEach(Thread::interrupt);
            consumers.forEach(Thread::interrupt);
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        Throwable failure = producerFailure.get();
        if (failure != null) {
            throw new IllegalStateException(
                "A producer failed; inspect source progress before restart",
                failure
            );
        }

        int expected = PRODUCER_COUNT * ITEMS_PER_PRODUCER;
        System.out.println("expected=" + expected);
        System.out.println("processed=" + processed.sum());
        System.out.println("queueCapacity=" + QUEUE_CAPACITY);
    }

    private static void produce(
            BlockingQueue<WorkItem> queue,
            int producerId,
            int itemCount,
            AtomicReference<Throwable> producerFailure) {

        try {
            for (int sequence = 0; sequence < itemCount; sequence++) {
                WorkItem item = WorkItem.data(producerId, sequence);

                // Blocks while the bounded queue is full.
                queue.put(item);
            }
        } catch (InterruptedException interrupted) {
            producerFailure.compareAndSet(null, interrupted);
            Thread.currentThread().interrupt();
        } catch (RuntimeException failure) {
            producerFailure.compareAndSet(null, failure);
        }
    }

    private static void consume(
            BlockingQueue<WorkItem> queue,
            LongAdder processed) {

        try {
            while (true) {
                // Blocks while the queue is empty.
                WorkItem item = queue.take();

                if (item.kind() == Kind.STOP) {
                    return;
                }

                process(item);
                processed.increment();
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static void process(WorkItem item) {
        // Replace with the actual transformation or sink operation.
        System.out.printf(
            "%s processed producer=%d sequence=%d%n",
            Thread.currentThread().getName(),
            item.producerId(),
            item.sequence()
        );
    }
}
~~~

### 9.1. Chạy chương trình

Dùng JDK 17:

~~~text
javac BoundedQueuePipeline.java
java BoundedQueuePipeline
~~~

Kết quả log của hai consumer sẽ xen kẽ tùy lịch chạy. Dòng tổng kết trong lần chạy bình thường phải cho thấy:

~~~text
expected=30
processed=30
queueCapacity=5
~~~

Thứ tự xử lý không được bảo đảm theo producerId hoặc sequence toàn cục. Queue giữ thứ tự FIFO theo thứ tự item được enqueue; nhiều producer cạnh tranh nên thứ tự enqueue có thể khác nhau giữa các lần chạy.

## 10. Đọc luồng thực thi

### 10.1. Consumer khởi động trước

Consumer bắt đầu gọi take và chờ nếu queue chưa có dữ liệu. Khi producer put item đầu tiên, một consumer được đánh thức để nhận item.

Khởi động consumer trước giúp producer không phải chờ một khoảng thời gian dài khi queue đầy trước lúc có receiver.

### 10.2. Producer dùng put

Mỗi producer tạo WorkItem và gọi put. Nếu queue còn chỗ, item được thêm vào. Nếu queue đầy, producer thread chờ cho tới khi consumer lấy item.

Producer không cần kiểm tra size trước khi put. Việc kiểm tra trước rồi put không tạo bảo đảm vì trạng thái queue có thể thay đổi giữa hai thao tác.

### 10.3. Consumer dùng take

Consumer gọi take. Nếu queue rỗng, thread chờ. Khi có item, consumer phân biệt DATA và STOP.

Với DATA, consumer gọi process rồi tăng processed counter. Với STOP, consumer kết thúc vòng lặp và thread hoàn tất.

### 10.4. Coordinator đợi producer

Join trên từng producer bảo đảm coordinator chỉ chuyển sang giai đoạn kết thúc sau khi mọi producer thread đã hoàn tất. Không producer nào còn có thể thêm DATA sau điểm này.

### 10.5. Coordinator gửi STOP

Coordinator dùng put để gửi số STOP bằng số consumer. Nếu queue đầy, coordinator chờ cho tới khi consumer lấy bớt dữ liệu. Điều này bảo đảm STOP không ghi đè hoặc loại bỏ DATA đang chờ.

### 10.6. Coordinator đợi consumer

Mỗi consumer lấy STOP và thoát. Join trên consumer bảo đảm tất cả consumer đã dừng trước khi chương trình báo kết quả.

## 11. Các invariant cần giữ

| Invariant | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| queue size không vượt capacity | Buffer hữu hạn | Snapshot size và capacity |
| Mỗi DATA có identity duy nhất | Phát hiện duplicate | producerId + sequence |
| Không có DATA sau STOP | Producer đã kết thúc trước khi gửi STOP | Kiểm tra thứ tự lifecycle |
| Số STOP bằng số consumer | Tất cả consumer đều thoát | Đếm control message |
| Consumer không xử lý STOP như DATA | Control và data tách biệt | Kiểm tra kind |
| Mỗi DATA bình thường được xử lý một lần trong run | Không mất hoặc lặp trong happy path | So expected với processed |
| Main chỉ kết thúc sau consumer | Không bỏ lại worker | Join tất cả thread |

Các invariant này chỉ áp dụng cho lần chạy bình thường trong process. Nếu process bị kill đột ngột, queue trong memory mất theo process. Muốn phục hồi dữ liệu phải có durable source hoặc log để replay.

## 12. Đo queue depth và backpressure

Có thể ghi nhận các số đo:
- Queue depth: queue.size().
- Remaining capacity: queue.remainingCapacity().
- Processed total: LongAdder hoặc counter.
- Producer blocked time: thời gian quanh thao tác put.
- Consumer processing time: thời gian quanh process.
- Throughput: số item xử lý chia cho thời gian đo.

Ví dụ đo thời gian put:

~~~java
long startedAt = System.nanoTime();
queue.put(item);
long putDurationNanos = System.nanoTime() - startedAt;
~~~

putDurationNanos gồm cả thời gian thực hiện thao tác và thời gian chờ nếu queue đầy. Nếu muốn tách riêng, đo queue depth trước khi put như một tín hiệu tham khảo, nhưng snapshot không đảm bảo trạng thái chính xác tại thời điểm put bắt đầu.

Dùng System.nanoTime() để đo duration. Không dùng currentTimeMillis() cho khoảng thời gian vì wall clock có thể bị điều chỉnh.

### 12.1. Occupancy ratio

Với queue capacity cố định:

\[
Occupancy = \frac{QueueDepth}{QueueCapacity}
\]

Nếu capacity là 5 và queue đang có 4 item, occupancy là 80%.

Đây là snapshot. Queue có thể thay đổi ngay sau khi đọc. Không dùng occupancy như một khóa đồng bộ hoặc điều kiện quyết định có thể put hay không.

## 13. Backpressure và throughput

Giả sử:
- Producer tạo tổng cộng 120 item/giây.
- Hai consumer mỗi consumer xử lý trung bình 50 item/giây.
- Tổng capacity xử lý gần 100 item/giây.

Trong thời gian dài, arrival rate lớn hơn service rate. Queue sẽ đầy và producer phải chờ. Bounded queue làm tốc độ producer quan sát được tiến gần khả năng tiêu thụ của pipeline.

Nếu producer tạo chậm hơn consumer, queue thường rỗng và consumer dành thời gian chờ. Nếu tốc độ tương đương, queue dao động quanh một mức tùy burst và scheduling.

Tăng capacity có thể hấp thụ burst ngắn nhưng không giải quyết thiếu capacity kéo dài. Khi downstream chậm liên tục, cần tăng khả năng xử lý, giảm công việc, giới hạn admission hoặc điều chỉnh nguồn phát.

## 14. Vì sao không dùng chung một thread pool tùy tiện?

Nếu submit consumer vào một fixed thread pool và tất cả worker của pool đều bị chặn ở take, producer task chưa được schedule sẽ không thể chạy để đưa dữ liệu vào queue. Đây là thread starvation.

Tương tự, nếu mọi worker đang chạy producer bị block ở put trong khi consumer chưa có thread để chạy, pipeline có thể deadlock.

Cách thiết kế:
- Dùng nhóm thread riêng cho producer và consumer trong project.
- Hoặc bảo đảm executor có đủ worker cho cả hai nhóm và không để mọi worker cùng chờ một điều kiện chỉ task chưa được schedule mới giải quyết.
- Với tác vụ blocking I/O, tách blocking executor khỏi CPU executor.
- Theo dõi active threads, queue wait và blocked time.

## 15. Interruption và hủy pipeline

Interruption là cơ chế hợp tác để báo thread dừng. put và take ném InterruptedException khi thread bị interrupt trong lúc chờ.

Trong code:
- Producer ghi nhận failure/cancellation, khôi phục interrupt status rồi kết thúc.
- Consumer khôi phục interrupt status rồi kết thúc.
- Nếu main bị interrupt, main interrupt các worker và ném tiếp InterruptedException.

Cancellation có thể khiến một số item còn trong queue chưa được xử lý. Đây là hành vi dừng khẩn cấp; không được báo pipeline hoàn tất thành công. Trong hệ thống thực, source offset chỉ nên commit theo tiến độ bền vững để phần chưa hoàn tất có thể được replay.

### 15.1. Graceful shutdown và immediate cancellation

Graceful shutdown:
1. Ngừng nhận input mới.
2. Đợi producer hoàn tất.
3. Gửi STOP sau DATA.
4. Đợi consumer drain queue.
5. Đóng sink và tài nguyên.

Immediate cancellation:
1. Gửi interrupt.
2. Dừng producer/consumer theo policy.
3. Ghi nhận phần công việc chưa hoàn tất.
4. Phục hồi bằng replay hoặc retry từ nguồn bền vững.

Không dùng poison pill như một cách thay thế cho cancellation tức thời nếu worker cần dừng ngay. Poison pill được đặt sau dữ liệu và thường yêu cầu consumer tiếp tục drain queue.

## 16. Xử lý lỗi trong consumer

Ví dụ chính giả định process không ném lỗi để tập trung vào lifecycle queue. Trong ứng dụng thực, phải chọn một policy rõ ràng:

| Policy | Hành vi | Điều kiện |
| --- | --- | --- |
| Retry tại consumer | Thử lại item | Lỗi tạm thời, có giới hạn và backoff |
| Dead-letter queue | Ghi item lỗi sang nơi riêng | Có thể tiếp tục xử lý item khác |
| Fail pipeline | Dừng consumer/job | Không thể bỏ qua lỗi mà vẫn đúng |
| Skip có kiểm soát | Ghi nhận item bị bỏ | Nghiệp vụ cho phép mất item đó |

Không chỉ tăng failed counter rồi bỏ item nếu pipeline yêu cầu không mất dữ liệu. Với DLQ, chỉ đánh dấu item thất bại sau khi ghi DLQ thành công. DLQ cũng nên có capacity, retention và policy retry riêng.

Nếu consumer chết bất ngờ, coordinator cần giám sát để không tiếp tục gửi STOP vào một queue không còn receiver. Trong production, dùng worker supervisor hoặc executor Future để phát hiện task kết thúc bất thường và hủy pipeline theo policy.

## 17. Kiểm thử project

Các kiểm thử cần xác minh cả dữ liệu và vòng đời.

| Kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Happy path | 3 producer, 2 consumer, 30 item | processed = 30 |
| Bounded capacity | Queue capacity = 5, producer nhanh | Queue không vượt 5 |
| Consumer chậm | Tăng thời gian process | Producer có thời gian chờ put |
| Queue rỗng | Khởi động consumer trước producer | Consumer chờ take, không busy-spin |
| Nhiều consumer | 2 hoặc nhiều consumer | Mỗi consumer nhận một STOP |
| Producer hoàn tất lệch nhau | Một producer tạo chậm hơn | Không consumer nào thoát trước producer cuối |
| Interruption | Interrupt worker đang block | Worker thoát và giữ interrupt status |
| Producer lỗi | Một producer kết thúc bất thường | Coordinator vẫn kết thúc có kiểm soát và báo lỗi |
| Duplicate identity | Kiểm tra cặp producerId/sequence | Mỗi identity chỉ xuất hiện một lần trong run |

### 17.1. Kiểm thử bounded capacity có đồng bộ

Dùng CountDownLatch để giữ consumer chưa lấy item, sau đó đưa dữ liệu tới khi queue đầy. Xác minh producer tiếp theo chưa hoàn tất put. Khi release consumer, producer có thể tiếp tục.

Không dùng Thread.sleep để đoán queue đã đầy. Dùng latch, barrier hoặc test hook để điều khiển trạng thái.

### 17.2. Kiểm thử poison pill

Tạo nhiều consumer và queue capacity nhỏ. Đợi tất cả producer hoàn tất, gửi đúng số STOP. Xác minh mọi consumer kết thúc trong timeout.

Một test quan trọng là cho producer cuối cùng chậm hơn các producer khác. Nếu STOP được gửi bởi từng producer ngay khi nó hoàn thành, test có thể phát hiện consumer thoát trước khi producer chậm nhất gửi xong.

### 17.3. Kiểm tra identity và số lượng

Trong test, lưu identity của từng item đã xử lý vào một concurrent set. Sau khi consumer kết thúc:
- Số identity phải bằng tổng số item dự kiến.
- Không identity nào xuất hiện hai lần.
- Không có identity ngoài tập input.
- Không tính STOP vào số item nghiệp vụ.

## 18. Bài tập mở rộng

Sau khi chạy project cơ bản, thực hiện các phần sau:

1. Thay ArrayBlockingQueue capacity 5 bằng capacity 1, 10 và 100; đo throughput và thời gian producer chờ.
2. Thử fair queue và non-fair queue; so sánh throughput và phân phối thời gian chờ.
3. Tăng consumer từ 1 lên 2, 4 và 8; tìm điểm throughput không tăng thêm.
4. Tăng thời gian process để tạo backpressure.
5. Thay put bằng offer có timeout; định nghĩa rõ hành vi khi hết timeout.
6. Thêm graceful shutdown khi source ngừng phát.
7. Thêm cancellation bằng interrupt và ghi nhận item còn trong queue.
8. Thêm DLQ có giới hạn và kiểm tra điều gì xảy ra khi DLQ đầy.
9. Thêm retry có backoff nhưng giữ nguyên identity của item.
10. Thêm metrics queue depth, producer wait, consumer service time và processed rate.
11. Thêm nhiều loại message nhưng giữ riêng control message.
12. Chạy stress test nhiều producer và consumer trong nhiều lần.
13. Tạo test producer cuối kết thúc muộn để kiểm chứng thứ tự gửi STOP.
14. Thử consumer lỗi và thiết kế supervisor phát hiện worker đã chết.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng queue không giới hạn | Backlog tăng tới khi cạn memory | Dùng bounded queue |
| Producer dùng offer rồi bỏ qua false | Mất item âm thầm | Xử lý kết quả hoặc dùng put |
| Consumer dùng poll trong vòng lặp liên tục | Busy-spin, tốn CPU | Dùng take hoặc poll có timeout |
| Gửi một STOP cho nhiều consumer | Một consumer thoát, consumer khác chờ mãi | Gửi một STOP cho mỗi consumer |
| Producer tự gửi STOP khi hoàn tất | Consumer có thể thoát trước producer khác | Coordinator đợi tất cả producer |
| Gửi STOP trước khi DATA được enqueue hết | Mất xử lý phần dữ liệu đến sau STOP | Chỉ gửi STOP sau khi producer kết thúc |
| Dùng null làm sentinel | BlockingQueue không chấp nhận null | Dùng message type riêng |
| Dùng giá trị nghiệp vụ làm sentinel | Có thể xung đột dữ liệu thật | Dùng Kind.STOP |
| Dùng chung pool thiếu worker | Thread starvation hoặc deadlock | Tách pool hoặc cấp đủ worker |
| Swallow InterruptedException | Không thể hủy thread đúng cách | Khôi phục interrupt hoặc truyền lỗi |
| Tăng capacity để xử lý overload kéo dài | Chỉ trì hoãn thời điểm đầy queue | Điều chỉnh service capacity/admission |
| Đếm STOP như dữ liệu | Sai throughput và processed count | Tách control/data |

## 20. Kết quả cần nộp

Hoàn thành project khi có:

- File Java BoundedQueuePipeline.java.
- Cấu hình producer, consumer và queue capacity.
- Kết quả chạy happy path cho 30 item.
- Bảng đo queue depth và thời gian chờ put ở ít nhất ba capacity.
- Kiểm thử nhiều consumer nhận đủ STOP.
- Kiểm thử producer cuối kết thúc muộn.
- Mô tả cancellation và item còn lại khi interrupt.
- Thiết kế xử lý lỗi consumer bằng retry, DLQ hoặc fail pipeline.
- Giải thích vì sao queue hữu hạn tạo backpressure nhưng không làm tăng service capacity.

## 21. Ghi nhớ

- ArrayBlockingQueue giới hạn số item chờ trong buffer.
- put chờ khi queue đầy; take chờ khi queue rỗng.
- Bounded queue tạo backpressure tự nhiên lên producer.
- Queue capacity không phải giới hạn tổng memory của pipeline.
- Control message phải tách biệt với data message.
- Với nhiều consumer, cần một poison pill cho mỗi consumer.
- Coordinator chỉ gửi poison pill sau khi tất cả producer đã kết thúc.
- Join giúp bảo đảm thứ tự lifecycle giữa producer, coordinator và consumer.
- Interruption dùng cho cancellation; dữ liệu chưa xử lý cần được replay từ nguồn bền vững.
- Consumer failure phải có policy retry, DLQ hoặc fail pipeline; không âm thầm bỏ item.
- Dùng metric và test có đồng bộ để xác minh capacity, backpressure và termination.

Dự án hoàn thành khi pipeline vừa giới hạn được backlog, vừa điều tiết producer theo khả năng consumer, vừa có quy tắc kết thúc không mơ hồ. Hãy xem bounded queue là một phần của hợp đồng giữa các stage: nó xác định lượng công việc được phép chờ, cách áp lực truyền ngược và thời điểm hệ thống ngừng nhận thêm dữ liệu.
