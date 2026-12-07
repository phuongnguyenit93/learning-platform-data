# Chặn bên sản xuất, giảm nguồn phát và giới hạn tác vụ đang xử lý

Trong pipeline dataflow, tốc độ dữ liệu đi vào có thể cao hơn tốc độ các node phía sau xử lý. Nếu producer tiếp tục phát mà consumer không theo kịp, dữ liệu sẽ tích tụ trong queue, batch, executor hoặc state của các phép join. Bộ nhớ tăng, độ trễ kéo dài và cuối cùng hệ thống có thể từ chối request hoặc hết tài nguyên.

Có ba cách điều tiết thường được kết hợp:

- **Chặn bên sản xuất (producer blocking):** producer phải chờ khi buffer đã đầy hoặc downstream chưa sẵn sàng nhận thêm dữ liệu.
- **Giảm nguồn phát (rate control):** giới hạn tốc độ tạo/phát dữ liệu, ví dụ tối đa 500 event mỗi giây.
- **Giới hạn tác vụ đang xử lý (in-flight/concurrency limit):** chỉ cho phép tối đa N tác vụ đang chạy hoặc đang chờ hoàn tất tại một thời điểm.

Ba cơ chế giải quyết ba khía cạnh khác nhau. Queue hữu hạn giới hạn lượng dữ liệu chờ; rate limit giới hạn tốc độ đến; concurrency limit giới hạn số công việc đang chiếm tài nguyên. Dùng riêng một cơ chế có thể chưa đủ để bảo vệ toàn pipeline.

Bài học thuộc chương **Điều tiết luồng** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào cách giữ tải trong khả năng phục vụ bằng bounded queue, backpressure, rate limiting, semaphore, Reactive Streams và các chính sách xử lý khi nguồn không thể chờ.

## 1. Vì sao phải điều tiết nguồn phát?

Giả sử một nguồn phát 1.000 sự kiện/giây nhưng node xử lý chỉ hoàn thành 700 sự kiện/giây. Nếu không có điều tiết và không bỏ dữ liệu, backlog tăng trung bình:

```text
backlog growth = arrival rate - service rate
               = 1.000 - 700
               = 300 event/giây
```

Với queue rỗng ban đầu và capacity 600 event, thời gian đầy xấp xỉ:

```text
time to fill = 600 / 300 = 2 giây
```

Đây là mô hình tốc độ ổn định, chưa tính burst, kích thước payload hoặc các queue khác. Nó cho thấy queue hữu hạn chỉ **hấp thụ chênh lệch trong một khoảng thời gian**. Nếu tốc độ đến tiếp tục vượt tốc độ xử lý, queue sẽ đầy và hệ thống phải làm gì đó.

```mermaid
flowchart LR
    P["Producer<br/>1.000/s"] --> Q["Bounded queue<br/>capacity 600"]
    Q --> C["Consumer<br/>700/s"]
    Q -->|Full| B["Producer waits"]
    B -.->|"Flow control"| P
```

Nếu producer có thể chờ, áp lực được truyền ngược. Nếu producer không thể chờ, cần một phương án khác như broker bền vững, ghi xuống disk, giảm mẫu hoặc từ chối dữ liệu mới.

## 2. Phân biệt ba cơ chế điều tiết

| Cơ chế | Giới hạn điều gì? | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|---|
| **Producer blocking** | Lượng dữ liệu đang chờ trong buffer | `queue.put(event)` chờ khi queue đầy | Producer có thể dừng an toàn không? |
| **Rate limiting** | Số phần tử được phát trong một đơn vị thời gian | Tối đa 500 request/giây | Nguồn được phép phát nhanh đến mức nào? |
| **Concurrency limiting** | Số tác vụ đang chạy/chờ hoàn tất | Tối đa 32 request in-flight | Có bao nhiêu công việc được chiếm tài nguyên cùng lúc? |

Ví dụ một service cho phép tối đa 500 request/giây và tối đa 40 request đang xử lý đồng thời. Hai giới hạn này độc lập:

- Nếu mỗi request hoàn tất trong 10 ms, 40 slot có thể đủ cho tốc độ 500 request/giây.
- Nếu độ trễ tăng lên 500 ms, 40 slot có thể trở thành giới hạn throughput trước khi đạt 500 request/giây.
- Nếu request đến thành burst, rate limiter có thể cho phép một nhóm request trong một khoảng ngắn; concurrency limit vẫn bảo vệ số request cùng lúc.

Không nên nhầm **worker count** với **in-flight limit**. Có 8 worker không có nghĩa chỉ có 8 task đang tồn tại; executor có thể giữ thêm hàng nghìn task pending trong queue. Ngược lại, giới hạn 16 in-flight không có nghĩa cả 16 task đều đang chạy; một phần có thể đang chờ worker hoặc I/O.

## 3. Chặn producer bằng queue có giới hạn

Một bounded queue có capacity hữu hạn. Khi queue đầy, thao tác gửi có thể:

- Chặn producer cho tới khi consumer lấy bớt dữ liệu.
- Chờ tối đa một khoảng thời gian rồi trả kết quả thất bại.
- Trả ngay `false` để ứng dụng quyết định retry, từ chối hoặc lưu bền vững.

Với Java `BlockingQueue`:

| API | Hành vi khi queue đầy | Dùng khi |
|---|---|---|
| `put(item)` | Chặn cho đến khi có chỗ hoặc thread bị interrupt | Producer có thể chờ |
| `offer(item)` | Trả `false` ngay nếu không có chỗ | Muốn tự quyết định khi quá tải |
| `offer(item, timeout, unit)` | Chờ có thời hạn, rồi trả `false` | Muốn có deadline rõ |
| `add(item)` | Ném exception nếu không thêm được | Ít phù hợp với flow control thông thường |

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    P->>Q: put(event 1)
    Q-->>P: Đã nhận
    P->>Q: put(event 2)
    Q-->>P: Đã nhận
    Note over Q: Queue đầy
    P->>Q: put(event 3)
    Note over P: Producer chờ
    C->>Q: take()
    Q-->>P: Có chỗ trống
    Q-->>P: put(event 3) hoàn tất
```

Khi producer bị chặn, nó không tạo thêm backlog ở queue đó. Tuy nhiên, cần kiểm tra xem dữ liệu có đang tích tụ ở một nơi khác hay không: buffer của socket, queue của broker client, executor, callback hoặc bộ nhớ phía nguồn.

### 3.1. Ví dụ Java: producer chờ consumer

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerBlockingDemo {
    record Event(int id, boolean end) {
        static Event data(int id) {
            return new Event(id, false);
        }

        static Event stop() {
            return new Event(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        // Queue chỉ giữ tối đa 4 event đang chờ.
        BlockingQueue<Event> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            try {
                for (int id = 1; id <= 12; id++) {
                    queue.put(Event.data(id));
                    System.out.println("Produced " + id);
                }
                queue.put(Event.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    Event event = queue.take();
                    if (event.end()) {
                        break;
                    }
                    System.out.println("Consumed " + event.id());
                    Thread.sleep(150); // Giả lập xử lý chậm.
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
```

Lưu thành `ProducerBlockingDemo.java`, biên dịch bằng `javac ProducerBlockingDemo.java` và chạy `java ProducerBlockingDemo` (Java 17 trở lên). Thứ tự log của producer và consumer có thể xen kẽ khác nhau mỗi lần chạy.

Queue không giữ quá bốn event đang chờ. Khi đủ bốn phần tử, producer phải đợi consumer gọi `take()`. Bộ nhớ còn bao gồm event producer đang chuẩn bị và event consumer đang xử lý; capacity queue không phải giới hạn tổng số object của toàn chương trình.

### 3.2. Khi nào không được chặn producer?

Không gọi `put()` hoặc thao tác blocking lâu trên thread mà chính nó cần để tiếp tục xử lý downstream, ví dụ:

- Event loop đang nhận và phát callback.
- Thread scheduler cần kích hoạt timer hoặc completion.
- UI thread.
- Thread duy nhất đọc socket nếu việc chặn nó làm ngừng nhận tín hiệu cần thiết để giải phóng queue.
- Worker trong một pool nhỏ khi consumer hoặc task giải phóng queue cũng cần cùng pool đó.

Nếu chặn nhầm thread điều phối, pipeline có thể ngừng tiến triển. Khi đó nên dùng demand bất đồng bộ, `offer` có timeout, queue bền vững hoặc admission control thay vì block tại vị trí đó.

## 4. Giảm nguồn phát bằng rate limiting

Rate limiter đặt giới hạn tốc độ phát độc lập với tình trạng queue hiện tại. Ví dụ nguồn chỉ được phát tối đa 100 event/giây, hoặc tối đa 10.000 request mỗi phút.

### 4.1. Fixed window

Chia thời gian thành các cửa sổ cố định, ví dụ mỗi giây cho phép tối đa 100 request. Cách này dễ triển khai nhưng có thể tạo burst tại ranh giới cửa sổ: 100 request ngay cuối giây trước và 100 request ngay đầu giây sau.

### 4.2. Sliding window

Theo dõi số request trong khoảng thời gian trượt gần nhất. Cách này kiểm soát giới hạn theo thời gian sát hơn, nhưng cần lưu timestamp hoặc bộ đếm theo bucket.

### 4.3. Token bucket

Token bucket có dung lượng tối đa B token. Token được bổ sung theo tốc độ r token/giây. Mỗi event cần một hoặc nhiều token; nếu không đủ token, producer phải chờ hoặc bị từ chối.

```mermaid
flowchart LR
    R["Refill<br/>r token/s"] --> T["Token bucket<br/>capacity B"]
    T --> D{"Có token?"}
    D -->|Có| A["Cho phép phát"]
    D -->|Không| W["Chờ hoặc reject"]
    A --> P["Producer"]
```

Token bucket cho phép burst tối đa theo lượng token tích lũy, đồng thời kiểm soát tốc độ trung bình trong dài hạn. Ví dụ bucket có capacity 20 và refill 10 token/giây có thể cho phép một burst 20 event nếu bucket đầy, sau đó tốc độ ổn định bị giới hạn theo tốc độ bổ sung token.

### 4.4. Leaky bucket

Leaky bucket xử lý công việc theo tốc độ đầu ra cố định hoặc gần cố định. Các request đến nhanh được xếp hàng; đầu ra được làm đều. Nếu queue đầy, phải chờ hoặc từ chối.

| Thuật toán | Đặc điểm | Đánh đổi |
|---|---|---|
| Fixed window | Đơn giản, dễ đếm | Burst ở ranh giới cửa sổ |
| Sliding window | Giới hạn chính xác hơn theo khoảng trượt | Tốn state hơn |
| Token bucket | Cho phép burst có giới hạn, kiểm soát rate trung bình | Cần quản lý token và đồng hồ |
| Leaky bucket | Làm đều tốc độ đầu ra | Có thể tăng thời gian chờ trong queue |

Rate limiter nên đặt ở ranh giới phù hợp: theo producer, tenant, API, partition hoặc loại event. Một giới hạn toàn cục có thể khiến một tenant phát nhiều chiếm hết quota của các tenant khác; quota riêng giúp cô lập tải nhưng cần quản lý tổng capacity.

## 5. Giới hạn số tác vụ đang xử lý

Một task có thể giữ thread, memory, connection hoặc request tới dịch vụ ngoài. Giới hạn concurrency bảo đảm chỉ có tối đa N tác vụ đang in-flight.

Với Java, `Semaphore` là một cơ chế đơn giản:

- `acquire()` lấy một permit; nếu không có permit thì thread chờ.
- `release()` trả permit khi tác vụ hoàn tất.
- Số permit xác định số công việc được phép in-flight.

```mermaid
flowchart LR
    P["Task producer"] --> S["Semaphore<br/>N permits"]
    S -->|Permit| W["Worker / I/O"]
    W -->|Complete| S
    S -.->|"Không còn permit: chờ"| P
```

Cần giữ permit trong toàn bộ thời gian tác vụ còn chiếm tài nguyên. Nếu tác vụ chỉ submit sang executor rồi trả permit ngay, giới hạn chỉ bao phủ thời gian submit chứ không giới hạn công việc thực tế.

### 5.1. Ví dụ Java: giới hạn task in-flight

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public class InFlightLimitDemo {
    static void process(int eventId) {
        try {
            Thread.sleep(100); // Mô phỏng I/O blocking.
            System.out.println("Processed " + eventId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Task bị ngắt", ex);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        Semaphore inFlight = new Semaphore(16);

        try {
            for (int id = 1; id <= 100; id++) {
                inFlight.acquire(); // Chặn producer khi đủ 16 task in-flight.

                final int eventId = id;
                try {
                    CompletableFuture
                            .runAsync(() -> process(eventId), ioPool)
                            .whenComplete((ignored, error) -> {
                                if (error != null) {
                                    System.err.println(
                                            "Failed " + eventId + ": " + error);
                                }
                                inFlight.release();
                            });
                } catch (RejectedExecutionException rejected) {
                    // Submit thất bại thì phải trả permit ngay.
                    inFlight.release();
                    throw rejected;
                }
            }
        } finally {
            inFlight.acquire(16); // Chờ tất cả permit được trả về.
            ioPool.shutdown();
        }
    }
}
```

Lưu thành `InFlightLimitDemo.java`, chạy `javac InFlightLimitDemo.java` và `java InFlightLimitDemo` (Java 17 trở lên).

Trong ví dụ, tối đa 16 task đã được submit nhưng chưa hoàn tất. Pool chỉ có 8 worker nên một phần task có thể nằm trong executor queue; semaphore vẫn giới hạn tổng số task đang chạy cộng với đang chờ. Nếu bỏ semaphore, `newFixedThreadPool` có thể giữ rất nhiều task pending trong queue.

Ví dụ dùng `acquire()` trên thread submit để minh họa producer blocking. Nếu thread submit là event loop, cách này không phù hợp; cần cơ chế bất đồng bộ hoặc một dispatcher riêng. Trong ứng dụng thực, cần xử lý interruption và shutdown theo chính sách rõ ràng, đồng thời không giữ permit nếu task bị hủy trước khi callback hoàn tất.

## 6. Định luật Little giúp ước lượng concurrency

Trong một hệ thống ổn định, định luật Little mô tả:

```text
L = λ × W
```

Trong đó:

- `L`: số tác vụ trung bình đang ở trong hệ thống (in-flight).
- `λ`: throughput thực tế, số tác vụ hoàn tất mỗi giây.
- `W`: thời gian trung bình một tác vụ ở trong hệ thống, tính bằng giây.

Ví dụ service xử lý 200 request/giây và mỗi request mất trung bình 0,25 giây:

```text
L = 200 × 0,25 = 50 request in-flight
```

Nếu muốn giữ in-flight tối đa 40, hệ thống không thể duy trì đồng thời throughput 200/s và latency 250 ms trong trạng thái ổn định. Cần giảm tốc độ vào, giảm latency, hoặc tăng capacity phù hợp.

Đây là mối liên hệ hữu ích khi chọn semaphore permit hoặc giới hạn concurrency. Tuy nhiên, dùng latency trung bình có thể che giấu tail latency; nên theo dõi P95/P99 và có headroom cho biến động.

## 7. Kết hợp bounded queue, rate limit và concurrency limit

Ba cơ chế nên được đặt ở các ranh giới khác nhau:

```mermaid
flowchart LR
    S["External source"] --> R["Rate limiter"]
    R --> Q["Bounded input queue"]
    Q --> C["Concurrency limiter"]
    C --> W["Workers"]
    W --> D["Downstream"]
    D -.->|"Completion / demand"| C
    Q -.->|"Queue full"| R
    R -.->|"Reduce emission"| S
```

- **Rate limiter** kiểm soát tốc độ producer phát vào pipeline.
- **Bounded queue** hấp thụ burst trong giới hạn bộ nhớ.
- **Concurrency limiter** bảo vệ downstream và tài nguyên đang bị chiếm.
- **Completion/demand** cho biết khi nào có thể nhận thêm công việc.

Ví dụ cấu hình:

| Thành phần | Giới hạn mẫu | Mục đích |
|---|---:|---|
| Rate limiter | 500 event/s | Giữ tốc độ trung bình dưới mức nguồn/sink cho phép |
| Input queue | 1.000 event | Hấp thụ burst ngắn |
| Worker pool | 8 worker | Giới hạn số tác vụ thực thi đồng thời |
| In-flight semaphore | 16 task | Giới hạn cả task chạy và task đang chờ |
| Downstream connection pool | 12 connection | Tránh vượt capacity DB/API |

Các con số chỉ là ví dụ. Nếu semaphore cho phép 16 task nhưng connection pool chỉ có 12 connection, một phần task vẫn chờ connection. Có thể đặt concurrency gần giới hạn downstream hoặc dùng timeout và queue riêng cho việc lấy connection.

**Không nên xếp nhiều queue không giới hạn nối tiếp nhau.** Queue sau executor, queue trong client HTTP và buffer broker có thể cùng tích lũy. Hãy tính ngân sách tổng và đo tuổi dữ liệu ở từng ranh giới.

## 8. Reactive Streams: demand thay cho việc block callback

Reactive Streams dùng tín hiệu demand để consumer cho publisher biết có thể nhận bao nhiêu phần tử. Trong Java, `Flow.Subscription.request(n)` cấp quyền nhận tối đa n phần tử chưa được yêu cầu trước đó.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: Demand đã dùng hết
    S->>P: request(1)
    P->>S: onNext(C)
```

Khác với `queue.put()`, subscriber không cần chặn một thread để chờ chỗ trống. Nó chỉ yêu cầu thêm khi có năng lực xử lý. Publisher tuân thủ giao thức không được phát `onNext` vượt quá demand còn lại.

Một subscriber xử lý tuần tự từng phần tử có thể yêu cầu tiếp sau khi xử lý xong:

```java
import java.util.concurrent.Flow;

public class OneAtATimeSubscriber
        implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        process(item);
        subscription.request(1);
    }

    private void process(String item) {
        System.out.println("Processed " + item);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

Đây là ví dụ minh họa demand một phần tử tại một thời điểm. Nếu `process(item)` blocking lâu, callback `onNext` có thể giữ thread phát; trong hệ thống event-driven nên offload công việc có kiểm soát và chỉ yêu cầu thêm khi slot xử lý thực sự sẵn sàng.

`request(n)` tính theo **số phần tử kiểu T**, không phải byte. Nếu `T` là batch gồm 100 record, `request(10)` có thể cho phép 10 batch, tức tối đa 1.000 record nếu mọi batch đều đầy. Cần giới hạn cả kích thước batch và số byte khi payload biến động.

## 9. Nếu nguồn không thể bị chặn thì sao?

Không phải nguồn nào cũng có thể dừng phát:

- Cảm biến vật lý có thể tiếp tục tạo số đo.
- Webhook bên ngoài có thể tiếp tục gửi request.
- Broker có thể tiếp tục nhận message từ producer khác.
- Log từ hệ điều hành hoặc thiết bị có thể không hỗ trợ pause.
- Một nguồn multicast có nhiều subscriber với tốc độ khác nhau.

Khi không thể block nguồn, chọn chính sách tại ranh giới tiếp nhận:

| Chính sách | Cách làm | Khi phù hợp |
|---|---|---|
| **Durable buffering** | Ghi vào broker/log/disk trước khi xử lý | Không được mất dữ liệu |
| **Reject** | Trả lỗi/quota exceeded để caller retry | Caller có thể nhận phản hồi và thử lại |
| **Retry with backoff** | Chờ theo exponential backoff và jitter | Lỗi tạm thời, nguồn hỗ trợ retry |
| **Load shedding** | Bỏ một phần dữ liệu theo quy tắc | Dữ liệu có thể mất có kiểm soát |
| **Sampling** | Lấy mẫu theo tỷ lệ hoặc chu kỳ | Telemetry/metrics tần suất cao |
| **Coalescing/latest-only** | Gộp cập nhật hoặc chỉ giữ trạng thái mới nhất | Chỉ cần trạng thái hiện tại |
| **Partition/quota** | Cô lập nguồn hoặc tenant | Một nguồn không được chiếm hết capacity |

Nếu yêu cầu không mất dữ liệu, durable buffering cần có capacity, retention và cảnh báo khi gần đầy. Disk/broker cũng hữu hạn; khi đạt giới hạn phải có chính sách từ chối hoặc mở rộng dung lượng, không thể giả định lưu trữ là vô hạn.

## 10. Chặn producer có thể gây deadlock nếu đặt sai chỗ

Producer blocking là một cách backpressure, nhưng chỉ an toàn nếu thread bị chặn không phải thread cần thiết để consumer hoặc dependency tiến triển.

Ví dụ nguy hiểm:

1. Event loop nhận event và gọi `queue.put()`.
2. Queue đầy nên event loop bị chặn.
3. Consumer cần callback hoặc completion được lên lịch trên chính event loop đó.
4. Event loop không thể chạy callback vì đang chờ queue có chỗ trống.
5. Queue không được giải phóng.

Đây là một vòng chờ do thiết kế scheduler. Có thể tránh bằng cách:

- Không block event loop; dùng demand bất đồng bộ hoặc `offer` có timeout.
- Chạy consumer trên executor riêng có capacity phù hợp.
- Không để producer và consumer phụ thuộc vào cùng một worker duy nhất nếu producer có thể giữ worker khi chờ.
- Truyền cancellation/timeout khi downstream không thể tiếp tục.
- Dùng queue bền vững hoặc reject nếu nguồn không thể chờ.

Tương tự, không chặn UI thread, scheduler thread hoặc thread duy nhất nhận dữ liệu điều khiển của một giao thức.

## 11. Chọn chính sách overflow và fairness

Khi queue đầy, hệ thống cần một hành vi đã định nghĩa:

| Hành vi | Kết quả | Rủi ro |
|---|---|---|
| Block | Producer chờ | Có thể giữ thread hoặc gây deadlock nếu sai vị trí |
| Timed offer | Chờ đến deadline | Cần xử lý khi hết hạn |
| Reject | Không nhận event mới | Caller phải biết cách retry hoặc báo lỗi |
| Drop newest | Bỏ event mới | Mất dữ liệu mới |
| Drop oldest | Bỏ event cũ | Mất lịch sử hoặc thứ tự |
| Latest-only | Chỉ giữ trạng thái mới nhất | Không phù hợp audit/event log |
| Spill to disk | Đưa phần dư sang storage | Tăng I/O, cần retention và replay |

Với nhiều tenant hoặc producer, queue chung có thể bị một nguồn chiếm hết. Có thể dùng queue riêng, quota theo tenant, weighted fair scheduling hoặc rate limit riêng. Cần xác định fairness theo số event, byte hay chi phí xử lý; một event 5 MB không tương đương event 1 KB.

## 12. Retry, timeout và circuit breaker

Khi downstream chậm, retry không giới hạn có thể làm tải tăng thêm. Nhiều producer cùng retry ngay lập tức dễ tạo retry storm.

Nên kết hợp:

- **Timeout:** giới hạn thời gian chờ queue, connection và downstream.
- **Exponential backoff:** tăng khoảng nghỉ giữa các lần retry.
- **Jitter:** thêm ngẫu nhiên có giới hạn để tránh các client retry cùng thời điểm.
- **Retry budget:** giới hạn số lần hoặc tổng thời gian retry.
- **Circuit breaker:** tạm ngừng gửi đến dependency đang lỗi.
- **Idempotency:** bảo vệ side effect khi request được gửi lại.
- **Dead-letter/quarantine:** giữ dữ liệu không thể xử lý để điều tra.

Timeout ở caller không chứng minh thao tác phía server đã dừng. Nếu server đã commit nhưng phản hồi bị mất, caller có thể retry; sink cần idempotency key hoặc transaction để tránh hiệu ứng lặp.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Queue không giới hạn giữa hai node | Backlog tăng đến cạn memory | Bounded queue và flow control |
| Chỉ giới hạn worker count | Executor queue vẫn có thể tăng không giới hạn | Giới hạn pending/in-flight |
| Dùng rate limit nhưng không giới hạn concurrency | Request chậm tích tụ và chiếm nhiều resource | Kết hợp rate và concurrency limit |
| Chặn event loop bằng `put()` | Callback cần giải phóng queue không chạy | Demand bất đồng bộ hoặc executor riêng |
| Gọi `request(n)` rồi offload vào queue không giới hạn | Áp lực bị chuyển sang queue ẩn | Cấp demand theo slot downstream thực tế |
| Semaphore release ngay sau submit | Không giới hạn thời gian task thực sự chạy | Release khi completion/cancel đã được xử lý |
| Retry ngay và vô hạn | Retry storm, khuếch đại tải | Backoff, jitter, budget và circuit breaker |
| Dùng drop cho dữ liệu nghiệp vụ quan trọng | Mất giao dịch/sự kiện | Durable buffering hoặc reject/retry |
| Chỉ đo queue depth | Không biết event đã chờ bao lâu hoặc chiếm bao nhiêu byte | Đo queue age, bytes và in-flight |
| Scale worker mà không kiểm tra sink | Tăng contention và queue downstream | Scale tại bottleneck, xét capacity toàn tuyến |

## 14. Quy trình thiết kế flow control

Khi thêm một cạnh hoặc node vào pipeline, hãy trả lời:

1. **Nguồn có thể chờ không?** Nếu có, chặn ở thread nào và có thể làm dừng dependency không?
2. **Tốc độ tối đa là bao nhiêu?** Cần rate limit toàn cục hay theo tenant/partition?
3. **Có bao nhiêu task được in-flight?** Giới hạn cả task đang chạy và task đang chờ.
4. **Queue giữ tối đa bao nhiêu?** Xét count, bytes và tuổi dữ liệu.
5. **Khi đầy thì làm gì?** Block, timed wait, reject, durable spill, drop hay coalesce?
6. **Demand được truyền ngược tới đâu?** Có queue ẩn hoặc adapter không tôn trọng backpressure không?
7. **Downstream có capacity nào?** Connection pool, API quota, database throughput và CPU.
8. **Retry/cancellation có an toàn không?** Có idempotency và timeout không?
9. **Đo và cảnh báo bằng gì?** Arrival/service rate, queue depth/age, in-flight, rejection, dropped events và latency.

Một cấu hình flow control tốt phải bảo vệ **toàn bộ đường đi**, không chỉ một queue riêng lẻ.

## 15. Bài tập vận dụng

Một pipeline nhận 1.200 event/giây. Node xử lý có thể hoàn tất 900 event/giây. Queue đầu vào có capacity 3.000 event. Mỗi event trung bình 2 KiB payload. Node có 10 worker và muốn giới hạn tối đa 20 task đang in-flight.

**Câu hỏi:**

1. Nếu không điều tiết, backlog tăng bao nhiêu event/giây?
2. Queue rỗng sẽ đầy sau khoảng bao lâu nếu tốc độ không đổi?
3. Payload trong queue khi đầy chiếm khoảng bao nhiêu MiB, chưa tính overhead?
4. Queue capacity 3.000 có đồng nghĩa chỉ có tối đa 3.000 event trong toàn hệ thống không?
5. Giới hạn 20 in-flight có đồng nghĩa 20 task chạy đồng thời không?
6. Nếu nguồn có thể chờ, cơ chế nào có thể truyền áp lực ngược?
7. Nếu nguồn không thể chờ và event không được mất, nên làm gì?
8. Nếu node chạy trên event loop, có nên gọi `queue.put()` khi queue đầy không?

**Đáp án gợi ý:**

1. (1.200 - 900 = 300) event/giây.
2. (3.000 / 300 = 10) giây.
3. (3.000 × 2	ext{ KiB} = 6.000	ext{ KiB} approx 5,86	ext{ MiB}) payload.
4. Không. Còn event đang được producer tạo, consumer xử lý, executor queue, network buffer, retry queue và các buffer khác.
5. Không. Tối đa 20 task đang chạy **cộng với** đang chờ hoàn tất; pool 10 worker chỉ chạy tối đa 10 task tại một thời điểm.
6. Bounded queue với `put()`, demand `request(n)` hoặc cơ chế pause/resume nguồn.
7. Ghi vào durable broker/log hoặc storage có giới hạn và retention; theo dõi lag, rồi từ chối/điều tiết khi storage gần đầy.
8. Không. Block event loop có thể ngăn callback cần thiết chạy; dùng demand bất đồng bộ, timed offer hoặc chuyển công việc sang executor riêng có giới hạn.

### Ghi nhớ

**Producer blocking giới hạn dữ liệu chờ, rate limiting giới hạn tốc độ phát, concurrency limiting giới hạn số tác vụ in-flight.** Kết hợp cả ba theo capacity của từng node và downstream để giữ pipeline ổn định. Chặn đúng thread có thể truyền backpressure; chặn nhầm event loop hoặc worker cần cho dependency có thể gây starvation/deadlock. Nếu nguồn không thể chờ, hãy chọn durable buffering, reject/retry hoặc chính sách giảm dữ liệu phù hợp với yêu cầu nghiệp vụ.
