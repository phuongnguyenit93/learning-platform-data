# Biểu diễn kênh hữu hạn bằng BlockingQueue

## Mục tiêu bài học

Trong **Dataflow Programming**, các operator thường chạy trên những thread khác nhau và trao đổi record qua các cạnh dữ liệu. Trong Java, một cách đơn giản để biểu diễn cạnh giữa producer và consumer là **BlockingQueue**. Khi queue có capacity hữu hạn, nó trở thành một kênh có giới hạn: producer phải chờ hoặc áp dụng overflow policy khi queue đầy, còn consumer chờ khi queue rỗng.

Kênh hữu hạn giúp kiểm soát lượng công việc đang chờ, tạo backpressure và giới hạn bộ nhớ. Tuy nhiên, queue chỉ là cơ chế truyền dữ liệu trong bộ nhớ; nó không tự cung cấp durability, retry, checkpoint hoặc exactly-once processing.

Sau bài học, người học có thể:

- Mô hình hóa edge của dataflow bằng BlockingQueue.
- Phân biệt queue bounded, unbounded và rendezvous.
- Chọn ArrayBlockingQueue, LinkedBlockingQueue hoặc SynchronousQueue.
- Dùng put/take, offer/poll và timed operations đúng mục đích.
- Giải thích cách capacity tạo backpressure và cách ước lượng buffer.
- Xây dựng producer-consumer pipeline với nhiều worker.
- Thiết kế tín hiệu kết thúc, interruption và graceful shutdown.
- Giữ ordering khi có nhiều producer hoặc consumer.
- Xử lý lỗi, retry và ACK mà không làm mất record.
- Nhận biết giới hạn của BlockingQueue so với Reactive Streams và broker bền vững.

## 1. BlockingQueue là một kênh giữa các operator

Một dataflow đơn giản có thể được biểu diễn:

~~~mermaid
flowchart LR
    S["Producer / Source"] --> Q[("Bounded BlockingQueue")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
~~~

Producer đưa record vào queue. Consumer lấy record ra và xử lý. Queue tách thời điểm sản xuất dữ liệu khỏi thời điểm tiêu thụ dữ liệu, nhờ đó hai phía không cần chạy đồng bộ từng lời gọi.

Trong Java, BlockingQueue<E> là một interface thread-safe dành cho producer-consumer. Những thao tác cơ bản:

- put(element): chờ cho tới khi có chỗ trống rồi thêm phần tử.
- take(): chờ cho tới khi có phần tử rồi lấy ra.
- offer(element): thêm ngay nếu còn chỗ; trả false nếu queue đầy.
- poll(): lấy ngay nếu có phần tử; trả null nếu queue rỗng.
- offer(element, timeout, unit): chờ tối đa một khoảng thời gian để thêm.
- poll(timeout, unit): chờ tối đa một khoảng thời gian để lấy.

BlockingQueue không chấp nhận null. Giá trị null được dùng bởi poll để biểu thị không có phần tử, nên null không thể là một message hợp lệ trong queue.

### Queue tạo ra ranh giới giữa hai stage

Không có queue, producer có thể gọi trực tiếp consumer và bị ràng buộc bởi tốc độ xử lý của consumer trong cùng call stack. Có queue, producer có thể tiếp tục trong giới hạn capacity, còn consumer xử lý độc lập.

Queue cũng tạo ra một ranh giới cần thiết kế:

- Bao nhiêu record được phép chờ?
- Producer làm gì khi queue đầy?
- Consumer làm gì khi queue rỗng?
- Có bao nhiêu consumer cùng lấy record?
- Thứ tự nào được giữ?
- Khi shutdown, làm sao biết không còn record?
- Khi worker lỗi sau khi take, record được phục hồi thế nào?

### Thread safety và visibility

BlockingQueue hỗ trợ trao đổi dữ liệu an toàn giữa các thread. Các hành động trước khi một object được đưa vào queue xảy ra-before các hành động sau khi một thread khác lấy và truy cập object đó thông qua queue.

Điều này giúp publish object giữa thread có visibility đúng. Tuy nhiên queue không tự copy object. Nếu producer tiếp tục sửa một object mutable sau khi enqueue, consumer có thể quan sát thay đổi ngoài dự kiến. Nên dùng immutable record hoặc chuyển quyền sở hữu rõ ràng sau khi enqueue.

## 2. Kênh bounded và unbounded

Một queue bounded có giới hạn số phần tử. Khi đạt capacity, producer phải chờ hoặc xử lý theo overflow policy.

~~~mermaid
flowchart TD
    P["Producer"] --> F{"Queue còn chỗ?"}
    F -->|"Có"| E["Enqueue"]
    F -->|"Không"| B["Block / wait"]
    B --> F
    E --> Q[("Bounded queue")]
    Q --> C["Consumer"]
    C -->|"take frees capacity"| F
~~~

### Bounded queue

Ví dụ ArrayBlockingQueue với capacity 100:

~~~java
BlockingQueue<Order> channel = new ArrayBlockingQueue<>(100);
~~~

Queue không nhận quá 100 phần tử cùng lúc. Nếu consumer chậm, producer bị chặn ở put hoặc phải xử lý kết quả false từ offer.

Lợi ích:

- Giới hạn số object đang chờ trong queue.
- Giới hạn backlog trong một edge.
- Tạo backpressure cho producer nếu dùng put hoặc timed offer.
- Giúp sizing bộ nhớ dễ dự đoán hơn.

### Unbounded queue

Một số queue không có giới hạn capacity thực tế. Ví dụ:

~~~java
BlockingQueue<Order> channel = new LinkedBlockingQueue<>();
~~~

Constructor không truyền capacity của LinkedBlockingQueue sử dụng giới hạn rất lớn (Integer.MAX_VALUE). Nếu producer liên tục nhanh hơn consumer, queue có thể giữ backlog tăng dần cho tới khi JVM thiếu memory.

Unbounded queue có thể làm hệ thống trông ổn định trong thời gian ngắn vì producer không bị chặn, nhưng nó có thể chỉ trì hoãn biểu hiện quá tải. Latency tăng và memory pressure tích lũy phía sau.

### Capacity theo số phần tử chưa chắc giới hạn đúng memory

Capacity 1.000 record không có nghĩa queue chỉ dùng một lượng memory cố định nhỏ. Một record có thể chứa payload vài byte hoặc hàng chục megabyte.

Với payload biến thiên lớn, cần thêm giới hạn tổng byte in-flight, giới hạn kích thước record hoặc lưu payload lớn ngoài heap và chỉ enqueue reference.

## 3. Chọn implementation phù hợp

| Implementation | Đặc điểm | Trường hợp phù hợp |
|---|---|---|
| ArrayBlockingQueue | Mảng cố định, bounded, FIFO; có tùy chọn fairness | Kênh bounded đơn giản, capacity ổn định |
| LinkedBlockingQueue | Node liên kết; bounded nếu truyền capacity, nếu không gần như unbounded | Workload cần queue linked và capacity cấu hình |
| SynchronousQueue | Không lưu phần tử; mỗi put cần được ghép với take | Handoff trực tiếp giữa producer và consumer |
| PriorityBlockingQueue | Lấy theo comparator/priority, không phải FIFO; unbounded | Ưu tiên task, không dùng khi cần capacity hữu hạn |
| DelayQueue | Chỉ lấy phần tử đã hết delay; unbounded | Công việc có thời điểm eligible |
| LinkedBlockingDeque | Queue hai đầu, có thể bounded bằng capacity | Cần put/take ở hai đầu hoặc work-stealing có kiểm soát |

### ArrayBlockingQueue

~~~java
BlockingQueue<Event> channel = new ArrayBlockingQueue<>(500);
~~~

Queue dùng một mảng có kích thước cố định. Capacity không tăng khi runtime chạy. Có constructor nhận fairness flag:

~~~java
BlockingQueue<Event> fairChannel =
    new ArrayBlockingQueue<>(500, true);
~~~

Fairness ưu tiên thread đã chờ lâu hơn trong các tình huống cạnh tranh. Nó có thể giảm throughput so với chế độ không fair; chỉ bật khi fairness giữa producer/consumer là yêu cầu đáng giá.

### LinkedBlockingQueue

~~~java
BlockingQueue<Event> channel = new LinkedBlockingQueue<>(500);
~~~

Truyền capacity tường minh để có giới hạn. Linked queue có overhead node và allocation riêng; không mặc định nhanh hơn ArrayBlockingQueue.

### SynchronousQueue

~~~java
BlockingQueue<Task> handoff = new SynchronousQueue<>();
~~~

SynchronousQueue có capacity bằng 0. put chỉ hoàn tất khi có consumer nhận phần tử tương ứng. Nó biểu diễn rendezvous/handoff thay vì buffer. Dùng khi muốn producer giao trực tiếp cho worker đang sẵn sàng.

### Chọn queue không chỉ theo tên

Hãy đánh giá capacity, memory allocation, fairness, throughput, latency, contention, payload size và shutdown behavior. Queue là một phần của edge contract; thay implementation có thể thay đổi buffering và scheduling behavior.

## 4. Blocking operations và non-blocking operations

### put và take

~~~java
channel.put(event);       // Chờ nếu queue đầy.
Event event = channel.take(); // Chờ nếu queue rỗng.
~~~

put và take phù hợp khi producer/consumer có thể block và backpressure được truyền bằng việc chờ thread. Cả hai có thể ném InterruptedException.

### offer và poll

~~~java
boolean accepted = channel.offer(event);
Event event = channel.poll();
~~~

Hai phương thức này không chờ. Producer phải quyết định làm gì nếu accepted là false: retry, pause source, ghi overflow store hoặc reject theo contract.

### Timed offer và poll

~~~java
boolean accepted = channel.offer(event, 200, TimeUnit.MILLISECONDS);
Event event = channel.poll(200, TimeUnit.MILLISECONDS);
~~~

Timed operations hữu ích khi muốn chờ có giới hạn. Timeout phải được kết hợp với deadline end-to-end; nếu mỗi lần offer timeout 200 ms nhưng caller retry vô hạn, thời gian tổng vẫn không có giới hạn.

### remainingCapacity không phải reservation

Không nên viết:

~~~java
if (channel.remainingCapacity() > 0) {
    channel.put(event);
}
~~~

Giữa lúc kiểm tra và lúc put, thread khác có thể chiếm chỗ cuối cùng. Đây là race condition kiểu check-then-act. Hãy dùng offer hoặc put trực tiếp để queue tự xử lý đồng thời.

remainingCapacity chỉ là thông tin quan sát tại một thời điểm, không bảo đảm lần enqueue tiếp theo sẽ thành công ngay.

### drainTo để lấy theo batch

~~~java
List<Event> batch = new ArrayList<>(100);
channel.drainTo(batch, 100);
~~~

drainTo chuyển tối đa số phần tử chỉ định từ queue sang collection. Batch có thể giảm overhead gọi take và tăng hiệu quả sink. Nhưng cần xác định:

- Batch có được commit nguyên tử không?
- Nếu xử lý thất bại ở phần tử giữa batch, phần tử nào được retry?
- Source ACK theo từng record hay cả batch?
- Batch size ảnh hưởng latency và memory thế nào?

## 5. Capacity và backpressure

Backpressure là cơ chế làm upstream giảm tốc khi downstream không thể tiếp nhận thêm công việc. Với BlockingQueue bounded, put bị chặn khi queue đầy, nên tốc độ producer bị giới hạn gián tiếp bởi consumer.

### Ví dụ tốc độ producer và consumer

Giả sử:

- Producer tạo 1.000 record/giây.
- Consumer xử lý 800 record/giây.
- Queue capacity là 2.000 record.

Backlog tăng trung bình 200 record/giây khi tải kéo dài. Nếu không có thay đổi, queue đầy sau khoảng:

\[
2000 / (1000 - 800) = 10 \text{ giây}
\]

Sau đó producer bị block khi gọi put. Queue không làm consumer xử lý nhanh hơn; nó chỉ hấp thụ burst trong một khoảng thời gian hữu hạn.

### Little's Law để ước lượng buffer

Trong hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- L là số phần tử trung bình trong hệ thống.
- λ là throughput trung bình.
- W là thời gian trung bình một phần tử ở trong hệ thống.

Nếu throughput là 500 record/giây và thời gian chờ trung bình trong queue là 0,2 giây, số record trung bình đang chờ xấp xỉ 100. Đây là mức trung bình để tham khảo, không phải capacity tối đa.

Capacity cần thêm headroom cho burst, nhưng quá lớn làm backlog có thể tồn tại lâu và tăng tail latency. Hãy chọn theo SLA, kích thước payload, burst profile và khả năng phục hồi.

### Queue đầy: chọn overflow policy

| Policy | Hành vi | Khi phù hợp |
|---|---|---|
| Block | Chờ consumer giải phóng chỗ | Không được phép mất record, producer có thể block |
| Timed offer | Chờ trong thời hạn rồi trả false | Cần deadline hoặc timeout |
| Pause upstream | Tạm ngừng poll/đọc source | Source hỗ trợ pause/resume |
| Spill to durable storage | Ghi backlog ra storage bền vững | Burst lớn, cần giữ dữ liệu |
| Reject | Từ chối record có phản hồi | API có thể báo retry cho caller |
| Drop | Bỏ record theo quy tắc | Chỉ với telemetry/lossy stream được cho phép rõ ràng |

Không chọn drop cho đơn hàng, giao dịch hoặc event có yêu cầu không mất dữ liệu nếu contract chưa cho phép.

### Backpressure có thể bị chặn ở đâu?

Nếu producer thread gọi put, nó bị block tại queue. Nhưng nếu producer đang chạy trong một thread pool nhỏ và mọi thread đều bị block khi enqueue, các task cần chạy để giải phóng queue có thể không còn thread. Đây là thread starvation/deadlock.

Không chạy producer và consumer phụ thuộc lẫn nhau trong cùng một executor quá nhỏ nếu producer có thể block. Tách executor hoặc dùng cơ chế admission/demand phù hợp.

## 6. Producer-consumer với một producer và một consumer

Ví dụ nhỏ:

~~~java
BlockingQueue<String> channel = new ArrayBlockingQueue<>(3);

Thread producer = new Thread(() -> {
    try {
        channel.put("A");
        channel.put("B");
        channel.put("C");
        channel.put("STOP");
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

Thread consumer = new Thread(() -> {
    try {
        while (true) {
            String value = channel.take();
            if ("STOP".equals(value)) {
                break;
            }
            System.out.println("Consume " + value);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

consumer.start();
producer.start();
~~~

Đây là ví dụ minh họa ngắn. Dùng chuỗi STOP làm sentinel chỉ an toàn nếu STOP không thể là dữ liệu hợp lệ. Nếu producer bị interrupt trước khi enqueue STOP, consumer có thể chờ vô hạn; phần tiếp theo dùng message type riêng và gửi tín hiệu dừng trong finally.

## 7. Tín hiệu kết thúc và poison pill

BlockingQueue không có phương thức close hoặc complete. Queue rỗng không cho biết producer đã kết thúc hay chỉ đang tạm thời chưa có dữ liệu.

Một cách phổ biến là đưa một **poison pill** hoặc stop message vào queue. Consumer nhận marker thì kết thúc vòng lặp.

### Dùng message type riêng

~~~java
sealed interface Message permits Data, Stop {}

record Data(Order order) implements Message {}

enum Stop implements Message {
    INSTANCE
}
~~~

Data và Stop là hai loại message khác nhau, nên không thể nhầm một Order hợp lệ với marker kết thúc.

### Thứ tự gửi stop marker

Với một producer và một consumer:

1. Producer enqueue tất cả data.
2. Producer enqueue Stop sau data.
3. Consumer đọc theo FIFO.
4. Consumer xử lý hết data trước Stop rồi mới kết thúc.

Với nhiều consumer, cần một Stop cho mỗi consumer đang chạy. Một Stop chỉ làm một consumer kết thúc.

Với nhiều producer, coordinator phải đợi tất cả producer hoàn tất trước khi gửi Stop. Nếu một producer gửi Stop trong khi producer khác vẫn đang enqueue, consumer có thể lấy Stop và thoát trước khi data đến sau được gửi.

### Stop marker và failure

Poison pill phù hợp cho graceful shutdown. Nếu consumer đã chết hoặc không còn lấy dữ liệu, producer có thể block khi cố enqueue Stop vào queue đầy. Production cần supervisor theo dõi worker và có cơ chế forced shutdown/interruption.

Stop marker không phải durable. Process crash làm mất cả queue và marker trong heap.

## 8. Java 17: bounded channel với nhiều consumer

Ví dụ sau dùng một producer, ba consumer và ArrayBlockingQueue capacity bằng 4. Message type riêng phân biệt data với stop marker. Producer gửi marker trong finally; nếu bị interrupt khi đang gửi dữ liệu, producer vẫn cố gắng gửi đủ marker để consumer có thể kết thúc sau khi xử lý phần dữ liệu đã enqueue.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    record Order(int id, String customerId, long amountCents) {}

    sealed interface Message permits Data, Stop {}

    record Data(Order order) implements Message {}

    enum Stop implements Message {
        INSTANCE
    }

    static void process(int workerId, Order order) {
        System.out.printf(
            "worker=%d order=%d customer=%s amount=%d%n",
            workerId, order.id(), order.customerId(), order.amountCents()
        );
    }

    static void consume(
            int workerId,
            BlockingQueue<Message> channel) {
        try {
            while (true) {
                Message message = channel.take();
                if (message == Stop.INSTANCE) {
                    return;
                }

                Data data = (Data) message;
                process(workerId, data.order());
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void sendStopUninterruptibly(
            BlockingQueue<Message> channel,
            int consumerCount) {
        boolean interrupted = false;

        for (int i = 0; i < consumerCount; i++) {
            boolean sent = false;
            while (!sent) {
                try {
                    channel.put(Stop.INSTANCE);
                    sent = true;
                } catch (InterruptedException e) {
                    interrupted = true;
                }
            }
        }

        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    static void produce(
            BlockingQueue<Message> channel,
            int consumerCount) {
        boolean interrupted = false;
        try {
            for (int i = 1; i <= 12; i++) {
                Order order = new Order(i, "customer-" + (i % 3), i * 100L);
                channel.put(new Data(order));
            }
        } catch (InterruptedException e) {
            interrupted = true;
        } finally {
            // Mỗi consumer cần một marker để thoát.
            // Helper chờ queue có chỗ và khôi phục interrupt sau khi gửi xong.
            boolean wasInterrupted = Thread.interrupted();
            sendStopUninterruptibly(channel, consumerCount);
            if (interrupted || wasInterrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int consumerCount = 3;
        BlockingQueue<Message> channel = new ArrayBlockingQueue<>(4);

        Thread[] consumers = new Thread[consumerCount];
        for (int i = 0; i < consumerCount; i++) {
            int workerId = i + 1;
            consumers[i] = new Thread(
                () -> consume(workerId, channel),
                "consumer-" + workerId
            );
            consumers[i].start();
        }

        Thread producer = new Thread(
            () -> produce(channel, consumerCount),
            "producer"
        );
        producer.start();

        producer.join();
        for (Thread consumer : consumers) {
            consumer.join();
        }
    }
}
~~~

### Đọc cách hoạt động

1. Queue chỉ giữ tối đa bốn message tại một thời điểm.
2. Producer dùng put nên tự chờ khi queue đầy.
3. Ba consumer cùng take; mỗi message data được một consumer lấy để xử lý.
4. Sau khi producer dừng phát data, nó gửi ba Stop marker.
5. Mỗi consumer lấy một Stop và kết thúc.
6. Main join producer và tất cả consumer để đợi chương trình hoàn tất.

### Ordering trong ví dụ

ArrayBlockingQueue giữ FIFO theo thứ tự enqueue thành công. Nhưng có ba consumer, nên thứ tự bắt đầu hoặc hoàn thành process có thể khác thứ tự enqueue. Ví dụ order 4 có thể hoàn tất trước order 3 nếu worker xử lý order 3 chậm hơn.

Nếu cần output theo sequence, cần xử lý tuần tự hoặc dùng sequence/reorder buffer ở downstream. FIFO queue không tự bảo đảm completion order khi có nhiều consumer.

### Giới hạn của ví dụ

- Queue nằm trong heap và mất dữ liệu khi process crash.
- Ví dụ không có source offset, checkpoint hoặc sink commit.
- Consumer demo không có lỗi nghiệp vụ; production phải có error channel và worker supervision.
- Nếu consumer chết bất thường, producer có thể block khi queue đầy; coordinator cần phát hiện và dừng producer.
- Stop marker chỉ mô tả graceful completion, không thay thế forced cancellation.
- Nếu consumer bị interrupt, nó thoát vòng lặp; record đã take nhưng chưa xử lý có thể cần replay từ source bền vững.

## 9. Nhiều producer và nhiều consumer

### Nhiều producer

Nhiều producer có thể cùng gọi put trên một BlockingQueue. Queue đảm bảo cấu trúc thread-safe và FIFO theo thứ tự enqueue thực tế.

Tuy nhiên, nếu producer A có event sequence 1 và 3 còn producer B có sequence 2, interleaving giữa các thread không nhất thiết là 1, 2, 3. Nếu cần ordering theo key hoặc sequence, phải định tuyến hoặc sắp xếp riêng.

### Nhiều consumer

Nhiều consumer cạnh tranh lấy phần tử từ cùng queue. Mỗi phần tử chỉ được một consumer lấy thành công, nhưng thời điểm hoàn thành không theo FIFO.

Mô hình này phù hợp khi:

- Các record độc lập.
- Không yêu cầu xử lý tuần tự toàn cục.
- Sink hỗ trợ concurrent writes hoặc có partitioning phù hợp.
- Side effect có idempotency nếu retry/redelivery có thể xảy ra.

### Một queue cho tất cả hay một queue mỗi partition?

| Thiết kế | Ưu điểm | Nhược điểm |
|---|---|---|
| Shared queue | Đơn giản, worker lấy việc khi rảnh | Không giữ per-key order; contention tại queue |
| Queue theo partition/key | Dễ giữ ordering và state affinity | Nhiều queue, phân phối tải và lifecycle phức tạp |
| Queue theo worker | Ít contention khi routing tốt | Có thể lệch tải nếu một worker nhận quá nhiều |

Nếu state được partition theo customerId, queue theo partition/key giúp mọi event của cùng customer đến đúng owner. Nếu chỉ dùng shared queue với nhiều consumer, hai event của cùng customer có thể được xử lý đồng thời.

### Poison pill trong nhiều producer

Coordinator cần biết mọi producer đã kết thúc trước khi gửi stop markers:

~~~text
start all producers
wait for all producers to finish
send one Stop per consumer
wait for all consumers to finish
~~~

Không để mỗi producer tự gửi một marker nếu marker có thể làm worker thoát trong khi producer khác còn data. Với nhiều source độc lập, có thể dùng producer completion counter hoặc supervisor để phát tín hiệu đóng duy nhất.

## 10. Ordering và fairness

### FIFO của queue

ArrayBlockingQueue và LinkedBlockingQueue giữ FIFO theo thứ tự phần tử được enqueue thành công. FIFO này không tự tạo thứ tự nghiệp vụ giữa nhiều producer cạnh tranh.

### Fairness giữa thread

Một số queue như ArrayBlockingQueue cho phép bật fairness. Fairness điều phối thread chờ lâu hơn trước trong các tình huống tranh chấp. Nó không phải là bảo đảm ordering của business event và có thể giảm throughput.

### Giữ per-key ordering

Một cách thiết kế:

1. Chọn partition key, ví dụ customerId.
2. Dùng partitioner ổn định để định tuyến cùng key vào cùng queue/worker.
3. Xử lý tuần tự trong từng partition.
4. Cho phép các partition khác nhau chạy song song.

Nếu một key nóng làm partition quá tải, cần chiến lược riêng. Không thể chia cùng key ra nhiều worker mà vẫn giữ state tuần tự nếu không có một phép tính mergeable hoặc protocol đồng bộ.

### Sequence và reorder buffer

Nếu phải xử lý song song nhưng phát output theo sequence:

~~~text
Input sequence:     1, 2, 3, 4
Worker completion:  2, 4, 1, 3
Ordered output:     1, 2, 3, 4
~~~

Reorder buffer cần giới hạn số phần tử và byte, có timeout cho sequence bị thiếu và gap policy rõ ràng. Nếu sequence đầu bị treo, các output sau phải chờ; đó là head-of-line blocking.

## 11. Interrupt, cancellation và shutdown

Các thao tác put và take có thể bị interrupt. InterruptedException là tín hiệu hợp tác để thread dừng chờ và thực hiện cleanup.

### Không nuốt interrupt

Thông thường:

~~~java
try {
    Message message = channel.take();
    process(message);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không nên bắt InterruptedException rồi bỏ qua. Nếu không thể ném exception tiếp, khôi phục interrupt status hoặc chuyển tín hiệu hủy tới coordinator.

### Graceful shutdown

1. Ngừng nhận input mới từ source.
2. Đợi producer hoàn tất hoặc dừng phát record mới.
3. Gửi Stop marker theo số consumer.
4. Đợi consumer xử lý hết data trước marker.
5. Flush và commit sink.
6. Commit source offset/checkpoint.
7. Đóng executor, client và resource.

Stop marker chỉ đóng vòng lặp consumer. Nó không tự flush sink hoặc commit source offset; các bước này thuộc completion protocol.

### Forced cancellation

Khi shutdown deadline hết:

- Interrupt worker đang block ở put/take hoặc I/O có hỗ trợ interruption.
- Hủy task đang chạy theo cooperative cancellation.
- Không ACK record chưa có durable outcome.
- Đóng resource và giữ checkpoint/replay position để phục hồi.

Interrupt không bảo đảm dừng mọi I/O hoặc mọi computation. API bên dưới phải hỗ trợ cancellation hoặc timeout.

### Race khi producer và consumer cùng dừng

Nếu producer gửi Stop trước khi tất cả producer hoàn tất, data có thể bị bỏ lại phía sau marker. Nếu consumer bị interrupt trước khi lấy hết queue, các message còn lại vẫn nằm trong heap nhưng có thể không được xử lý. Supervisor cần quyết định resume, replay hoặc fail job.

## 12. Error handling và retry

BlockingQueue chỉ truyền message; nó không quyết định xử lý lỗi.

### Lỗi trong consumer

Consumer cần phân biệt:

- Lỗi record permanent: route record sang DLQ hoặc rejection sink.
- Lỗi dependency transient: retry có backoff và giới hạn.
- Lỗi worker/invariant: báo supervisor và có thể restart worker/partition.

Không để exception thoát khỏi worker mà không có giám sát. Nếu worker chết, số consumer giảm và queue có thể đầy, khiến producer block mãi.

### Record đã take nhưng xử lý thất bại

take loại message khỏi queue. Nếu consumer crash sau take nhưng trước khi commit sink, queue trong memory không tự đưa message trở lại.

Để không mất record:

- Giữ source offset chưa ACK cho tới khi sink commit.
- Hoặc ghi message vào durable log trước khi enqueue.
- Dùng event ID/idempotency key để an toàn khi replay.
- Dùng retry queue có giới hạn hoặc để source phát lại.

Không xem việc message đã được take là đã được xử lý thành công.

### Không sleep worker để chờ retry dài

Nếu consumer gọi Thread.sleep trong lúc chờ backoff, worker slot bị giữ dù không xử lý record. Với retry delay dài, nên đưa retry vào scheduler/delayed queue hoặc source retry mechanism. Queue retry cần bounded capacity và deadline.

### DLQ cũng có thể đầy

Nếu error sink chậm hoặc không sẵn sàng, consumer không thể bỏ lỗi. Cần backpressure, durable overflow policy và alert. Không ACK source trước khi record lỗi đã được bàn giao bền vững.

## 13. BlockingQueue không phải durable broker

| Khả năng | BlockingQueue | Durable broker/log |
|---|---|---|
| Thread-safe handoff | Có | Có |
| Bounded in-memory capacity | Tùy implementation | Có thể có quota/retention riêng |
| Dữ liệu tồn tại sau process crash | Không | Thường có |
| Replay theo offset | Không tự có | Thường có |
| Consumer group/partition ownership | Không tự có | Tùy broker |
| Durable ACK/commit | Không | Có cơ chế riêng |
| Exactly-once transaction | Không tự có | Tùy hệ thống và sink integration |
| Backpressure | Blocking/timed operation | Pause, demand, quota hoặc flow control |

BlockingQueue phù hợp để nối stage trong một JVM, làm buffer bounded hoặc handoff giữa thread. Nếu cần dữ liệu sống qua restart, replay, phân phối qua nhiều máy hoặc consumer độc lập, cần durable broker/log hoặc state store.

### BlockingQueue và Reactive Streams

BlockingQueue tạo backpressure bằng cách block thread hoặc yêu cầu caller xử lý offer=false. Reactive Streams biểu diễn demand qua request(n), cho phép publisher biết subscriber sẵn sàng nhận bao nhiêu phần tử.

| Tiêu chí | BlockingQueue | Reactive Streams |
|---|---|---|
| Cơ chế | put/take, offer/poll | Publisher/Subscriber/Subscription |
| Chờ | Thường block thread | Có thể điều phối bất đồng bộ |
| Demand | Suy ra từ capacity và consumer progress | Biểu diễn tường minh qua request(n) |
| Capacity | Queue capacity | Buffer policy của operator/runtime |
| Hủy | Interrupt/flag và lifecycle riêng | cancel subscription |
| Phù hợp | Thread handoff trong một JVM | Asynchronous stream với backpressure contract |

Không dùng BlockingQueue như một stream API bất đồng bộ nếu producer không thể block và không có cơ chế pause hoặc admission control.

## 14. Quan sát và kiểm thử bounded channel

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| queue_depth | Số phần tử đang chờ |
| queue_capacity | Capacity cấu hình |
| queue_utilization | queue_depth / queue_capacity |
| enqueue_wait_seconds | Thời gian producer chờ put/offer |
| enqueue_rejected_total | Số lần offer thất bại hoặc overflow |
| dequeue_wait_seconds | Thời gian consumer chờ take |
| consumer_processing_seconds | Thời gian xử lý record |
| in_flight_records | Số record đã take nhưng chưa settle |
| worker_active_count | Số consumer đang hoạt động |
| worker_failure_total | Số worker thất bại |
| oldest_message_age | Tuổi message chờ lâu nhất |

Queue utilization cao liên tục thường báo hiệu consumer capacity thấp hơn input hoặc có key skew. Queue luôn rỗng có thể báo hiệu source chậm hoặc consumer thừa; không phải lúc nào queue rỗng cũng là lỗi.

### Test cases

1. put vào queue rỗng và take nhận đúng phần tử.
2. put khi queue đầy phải block cho tới khi có chỗ.
3. offer khi queue đầy trả false.
4. timed offer hết thời gian trả false.
5. take trên queue rỗng chờ tới khi có phần tử hoặc bị interrupt.
6. Nhiều consumer cùng lấy: mỗi message chỉ được một consumer nhận.
7. Nhiều producer cùng enqueue: queue không hỏng cấu trúc.
8. Gửi đủ Stop markers: mọi consumer kết thúc.
9. Producer kết thúc trước khi gửi Stop: data được xử lý trước marker.
10. Một consumer crash sau take: source chưa ACK để có thể replay.
11. Queue đầy và sink chậm: producer bị backpressure hoặc pause theo policy.
12. Interrupt trong put/take: thread xử lý interruption và cleanup.

### Invariant

- queue_depth không vượt capacity.
- Không enqueue null.
- Mỗi message data có một consumer nhận trong một lần enqueue thành công.
- Không gửi Stop trước khi mọi producer đã ngừng phát data.
- Số Stop marker đủ cho số consumer cần kết thúc.
- Source chỉ ACK sau durable output hoặc durable error handoff.
- Queue không được dùng như nơi lưu dữ liệu duy nhất nếu cần phục hồi sau crash.
- Bounded capacity và overflow policy được cấu hình rõ ràng.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng LinkedBlockingQueue không capacity | Backlog tăng và có thể hết heap | Truyền capacity rõ ràng |
| Capacity quá lớn | Tail latency và memory tăng | Sizing theo burst/SLA và byte |
| Dùng remainingCapacity rồi mới put | Race condition | Dùng offer/put trực tiếp |
| Drop khi queue đầy mà không có contract | Mất record | Block, pause, spill hoặc reject rõ ràng |
| Chạy producer/consumer trên pool quá nhỏ | Thread starvation/deadlock | Tách executor hoặc dùng non-blocking admission |
| Một Stop cho nhiều consumer | Chỉ một worker thoát | Gửi một marker cho mỗi consumer |
| Gửi Stop trước khi producer khác xong | Data đến sau marker bị bỏ lại | Coordinator đợi mọi producer |
| Dùng sentinel trùng với data hợp lệ | Consumer thoát nhầm | Message type riêng |
| Nghĩ FIFO bảo đảm completion order | Output bị đảo khi nhiều consumer | Sequence hoặc xử lý tuần tự theo key |
| Nuốt InterruptedException | Shutdown không phản hồi | Khôi phục interrupt và cleanup |
| Nghĩ take là ACK | Crash có thể làm mất record | ACK sau sink commit |
| Retry bằng sleep trong consumer | Giảm worker capacity | Delayed retry scheduler/queue |
| Nghĩ queue bền vững sau crash | Mất toàn bộ backlog trong heap | Durable broker/log |

## 16. Bài tập vận dụng

### Bài 1 — Chọn capacity

Producer phát 2.000 event/giây, consumer xử lý 1.500 event/giây trong burst kéo dài 4 giây. Ước lượng backlog tăng thêm nếu không có thay đổi. Chọn capacity có headroom và nêu vì sao capacity không giải quyết được overload kéo dài.

### Bài 2 — Chọn implementation

So sánh ArrayBlockingQueue(1.000), LinkedBlockingQueue(1.000) và SynchronousQueue cho ba tình huống: batch processing, worker handoff trực tiếp và workload cần queue capacity cố định.

### Bài 3 — Queue đầy

Một HTTP handler không thể block lâu khi enqueue. Hãy thiết kế timed offer, response khi queue đầy và cách upstream retry mà không tạo retry storm.

### Bài 4 — Nhiều producer

Producer A phát sequence 1, 3, 5; producer B phát sequence 2, 4, 6. Vì sao một FIFO queue chưa bảo đảm consumer thấy 1..6? Đề xuất cách giữ global hoặc per-key ordering.

### Bài 5 — Nhiều consumer và state

Ba consumer cùng xử lý event cập nhật số dư cho một tài khoản. Nêu race có thể xảy ra và thiết kế partition/keyed queue để giữ thứ tự trong tài khoản.

### Bài 6 — Poison pill

Có 4 producer và 3 consumer. Ai chịu trách nhiệm gửi Stop? Tại sao không để mỗi producer gửi một Stop khi hoàn tất? Hãy mô tả protocol shutdown.

### Bài 7 — Crash sau take

Consumer lấy message khỏi queue rồi process crash trước sink commit. Vì sao message không tự quay lại queue? Thiết kế source ACK/replay và idempotency để phục hồi.

### Bài 8 — Interruption

Producer bị interrupt trong lúc queue đầy. Hãy mô tả cách dừng phát data, gửi stop markers an toàn, khôi phục interrupt status và chờ consumer kết thúc.

### Checklist trước khi triển khai BlockingQueue channel

- Queue implementation có capacity hữu hạn đúng nhu cầu không?
- Capacity được tính theo burst, latency và kích thước payload chưa?
- Producer dùng put, offer hay timed offer theo contract nào?
- Queue đầy sẽ block, pause, spill, reject hay drop?
- Producer và consumer có nằm trên executor đủ thread không?
- Data message và stop marker có type riêng không?
- Coordinator có đợi tất cả producer trước khi gửi Stop không?
- Có đủ Stop marker cho số consumer cần kết thúc không?
- Ordering là FIFO enqueue, per-key hay cần sequence/reorder buffer?
- Worker failure và interruption có supervisor/cleanup không?
- Source ACK chỉ sau sink commit hoặc durable error handoff chưa?
- Có durable source để replay khi process crash không?
- Metrics có theo dõi depth, wait time, utilization và oldest message age không?

BlockingQueue là một cách trực tiếp để biểu diễn kênh dữ liệu giữa các thread Java. Capacity hữu hạn giới hạn backlog và tạo backpressure; put/take cung cấp cơ chế chờ đơn giản; stop marker và interruption hỗ trợ vòng đời producer-consumer. Thiết kế đúng cần thêm capacity/overflow policy, ordering contract, worker supervision và completion protocol. Vì queue chỉ nằm trong memory, dữ liệu cần phục hồi sau crash vẫn phải dựa vào source hoặc sink bền vững và chỉ được ACK sau durable outcome.
