# Nhu cầu qua request và điều tiết tốc độ phát

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của Publisher, Subscriber và Subscription trong Java Flow.
- Mô tả vòng đời tín hiệu onSubscribe, onNext, onError và onComplete.
- Giải thích demand được tạo bởi request(n), cộng dồn và tiêu thụ như thế nào.
- Phân biệt backpressure với buffering, batching, throttling và concurrency limit.
- Thiết kế subscriber yêu cầu dữ liệu theo lô và publisher phát đúng số phần tử được yêu cầu.
- Xử lý nguồn push không thể tạm dừng bằng bounded buffer và overflow policy.
- Hiểu request không hợp lệ, cancellation, terminal signal và quy tắc tuần tự tín hiệu.
- Phân biệt protocol Flow với cách một implementation chọn thread và scheduler.
- Dùng SubmissionPublisher để minh họa demand và buffer trong JDK 17.
- Đo queue depth, demand, lag, throughput và thời gian bị backpressure.

Trong **Dataflow Programming**, tốc độ dữ liệu đi vào graph có thể cao hơn tốc độ mà node downstream xử lý. Nếu producer phát không giới hạn, queue và buffer tăng liên tục, dẫn đến latency lớn, memory exhaustion hoặc lỗi toàn pipeline. Reactive Streams giải quyết vấn đề này bằng một giao thức demand: subscriber báo trước số phần tử mình sẵn sàng nhận thông qua request(n).

Java cung cấp giao thức tương thích Reactive Streams trong package java.util.concurrent.Flow từ Java 9. Giao thức này tách bên phát dữ liệu khỏi bên tiêu thụ bằng ba vai trò chính: Publisher, Subscriber và Subscription. Subscriber điều khiển demand; Publisher phải tôn trọng demand khi phát onNext. Cơ chế đó được gọi là backpressure.

Điểm cốt lõi là **request(n) biểu thị nhu cầu nhận tối đa n phần tử bổ sung**, không phải lệnh yêu cầu publisher tạo n thread hoặc xử lý n phần tử song song. Demand kiểm soát số item được phép phát; buffering, scheduling và concurrency là các vấn đề liên quan nhưng có semantics riêng.

## 1. Ba thành phần của Flow

Java Flow định nghĩa bốn interface:

| Thành phần | Vai trò |
| --- | --- |
| Publisher<T> | Đăng ký subscriber và phát các item |
| Subscriber<T> | Nhận tín hiệu và item từ publisher |
| Subscription | Cầu nối điều khiển giữa publisher và subscriber; hỗ trợ request và cancel |
| Processor<T,R> | Vừa là Subscriber<T> vừa là Publisher<R>, nhận rồi biến đổi/phát dữ liệu |

Mối quan hệ cơ bản:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(3)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    S->>P: request(3)
    P->>S: onNext(item 4)
    P->>S: onNext(item 5)
    P->>S: onNext(item 6)
    P->>S: onComplete()
```

### 1.1. Publisher

Publisher cung cấp phương thức subscribe:

```java
public interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
```

Publisher chịu trách nhiệm tạo hoặc quản lý Subscription cho từng subscriber. Nó không được phát onNext tùy ý vượt quá demand mà subscriber đã yêu cầu.

Publisher có thể là nguồn hữu hạn như danh sách hoặc range, hay nguồn vô hạn như event stream, socket và message broker. Với nguồn vô hạn, backpressure đặc biệt quan trọng vì không có điểm tự nhiên mà producer kết thúc.

### 1.2. Subscriber

Subscriber nhận bốn loại callback:

```java
public interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
```

- onSubscribe được gọi để subscriber nhận Subscription và bắt đầu request.
- onNext truyền một item theo demand.
- onError báo stream kết thúc do lỗi.
- onComplete báo stream kết thúc bình thường.

onError và onComplete là terminal signal: sau khi một terminal signal được phát, publisher không được tiếp tục phát onNext hoặc terminal signal khác cho subscription đó.

### 1.3. Subscription

Subscription có hai phương thức:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

request(n) tăng demand. cancel() báo subscriber không còn muốn nhận item. Subscription gắn với một cặp publisher-subscriber; mỗi subscriber thường có subscription và demand riêng.

### 1.4. Processor

Processor kết hợp vai trò subscriber và publisher. Nó có thể nhận item upstream, biến đổi hoặc lọc, rồi phát item downstream. Processor cần quản lý demand ở cả hai phía:

- Nó chỉ nên yêu cầu upstream lượng dữ liệu mà nó có khả năng xử lý/buffer.
- Nó chỉ được phát downstream khi downstream có demand.

Nếu processor yêu cầu upstream không giới hạn nhưng downstream chậm, nó có thể tích lũy backlog trong buffer và làm mất lợi ích backpressure.

## 2. request(n) biểu thị demand

Khi subscriber gọi request(n), nó báo rằng có thể tiếp nhận thêm tối đa n item. Demand thường được hiểu là bộ đếm tích lũy:

\[
D_{new}=D_{current}+n
\]

Mỗi lần publisher phát một onNext hợp lệ, demand giảm một:

\[
D_{after}=D_{before}-1
\]

Publisher không được phát thêm item nếu demand bằng 0.

### 2.1. Ví dụ demand theo lô

Subscriber yêu cầu 3 item:

```java
subscription.request(3);
```

Publisher được phép phát tối đa ba onNext tương ứng. Sau khi nhận đủ ba item, subscriber có thể yêu cầu thêm:

```java
subscription.request(3);
```

Hai lần request tạo tổng demand 6 nếu chưa có item nào được phát giữa hai lần gọi. Nếu đã nhận ba item trước lần request thứ hai, demand còn lại là 3.

### 2.2. Demand không phải số lượng buffer

Demand nói subscriber sẵn sàng nhận bao nhiêu item. Buffer là nơi implementation giữ item đang chờ được chuyển đến subscriber. Một publisher có thể có buffer lớn nhưng demand hiện tại bằng 0; khi đó item có thể chờ trong buffer nhưng không được phát onNext.

Ngược lại, demand có thể lớn hơn buffer capacity. Publisher vẫn phải quản lý nguồn và buffer theo cách phù hợp; demand lớn không buộc publisher phải tạo sẵn toàn bộ item.

### 2.3. request(Long.MAX_VALUE)

Long.MAX_VALUE thường được dùng để biểu thị demand thực tế không giới hạn:

```java
subscription.request(Long.MAX_VALUE);
```

Đây là cách subscriber nói rằng nó không muốn giới hạn số item qua demand. Nó không làm nguồn phát nhanh hơn, không cấp thêm memory và không tạo concurrency. Nếu downstream không theo kịp, implementation vẫn cần chiến lược buffering/overflow phù hợp.

### 2.4. Cộng dồn và overflow

Nhiều request được cộng dồn. Khi phép cộng vượt giới hạn long, publisher nên saturate demand ở Long.MAX_VALUE thay vì để bộ đếm tràn thành số âm.

Ví dụ logic:

```java
static long addCap(long current, long increment) {
    long sum = current + increment;
    return sum < 0L ? Long.MAX_VALUE : sum;
}
```

Đây là phép cộng bão hòa đơn giản cho hai số dương. Trong implementation concurrent, việc cập nhật phải atomic để hai request đồng thời không làm mất demand.

## 3. Quy tắc phát tín hiệu

Backpressure chỉ đúng khi publisher tuân thủ protocol.

### 3.1. onSubscribe trước các tín hiệu khác

Publisher phải gọi onSubscribe trước onNext, onError hoặc onComplete. Subscriber dùng callback này để lưu Subscription và bắt đầu request.

### 3.2. Không phát vượt demand

Nếu subscriber chỉ request 2, publisher không được phát item thứ ba trước khi có request bổ sung.

### 3.3. Tín hiệu phải được tuần tự hóa

Các tín hiệu cho cùng một subscriber phải được phát theo thứ tự và không chồng lấp việc gọi callback. Publisher có thể dùng nhiều thread nội bộ, nhưng cần serialize tín hiệu quan sát được ở subscriber.

Không nên gọi onNext đồng thời từ nhiều producer thread đến cùng subscriber nếu không có cơ chế tuần tự hóa.

### 3.4. Terminal signal

Publisher có thể kết thúc bằng:

- onComplete nếu nguồn hoàn tất bình thường.
- onError nếu có lỗi không thể tiếp tục.

Sau terminal signal, subscription đã kết thúc. request tiếp theo không khởi động lại stream.

### 3.5. request không hợp lệ

request(0) hoặc request số âm vi phạm protocol. Publisher phải báo lỗi cho subscriber bằng onError với IllegalArgumentException theo hợp đồng Flow. Không được diễn giải request âm thành cancel hoặc bỏ qua im lặng.

### 3.6. Subscriber không nên ném exception từ callback

onNext nên xử lý item nhanh và không ném exception ra khỏi callback. Nếu xử lý item thất bại, subscriber có thể cancel subscription và chuyển lỗi sang cơ chế riêng của ứng dụng. Publisher cần giữ protocol signal hợp lệ; không dựa vào exception thoát ra từ callback để làm error handling nghiệp vụ.

## 4. Backpressure điều tiết tốc độ như thế nào?

Giả sử source có thể phát 50.000 item/giây nhưng consumer chỉ xử lý 8.000 item/giây. Nếu không có điều tiết, backlog tăng khoảng 42.000 item mỗi giây. Với item có kích thước lớn, memory có thể cạn rất nhanh.

```mermaid
flowchart LR
    SRC["Fast producer"] --> BUF["Bounded buffer"]
    BUF --> CONS["Slower consumer"]
    CONS -. "request(n)" .-> SRC
    CONS -. "demand" .-> BUF
```

Với backpressure:

1. Consumer yêu cầu một lượng item phù hợp với capacity.
2. Publisher chỉ phát trong giới hạn demand.
3. Consumer xử lý item.
4. Consumer yêu cầu thêm khi có capacity.
5. Khi consumer chậm, demand giảm hoặc bằng 0; publisher tạm ngừng phát.

### 4.1. Pull signal trong một giao thức push

Flow vẫn sử dụng callback onNext để publisher đẩy item đến subscriber. Nhưng subscriber chủ động cấp demand trước. Vì thế đây là mô hình push được điều tiết bởi pull-based demand.

Subscriber không nhất thiết gọi request ngay sau từng onNext. Nó có thể yêu cầu theo batch, theo low-watermark hoặc dựa trên số slot buffer còn trống.

### 4.2. Backpressure không xóa được overload

Backpressure điều tiết tốc độ truyền trong graph. Nếu tốc độ đầu vào lâu dài cao hơn capacity của toàn hệ thống, hệ thống vẫn cần quyết định:

- Giảm tốc hoặc pause source.
- Lưu backlog vào durable queue.
- Reject/drop một phần dữ liệu theo policy.
- Scale consumer nếu có tài nguyên và workload chia được.
- Áp dụng quota hoặc admission control.

Không có cơ chế nào làm cho capacity hữu hạn xử lý được input vô hạn với tốc độ lớn hơn mãi mãi.

### 4.3. Nguồn có thể pause và nguồn không thể pause

Nguồn pull hoặc broker có ack/flow-control thường có thể giảm lượng dữ liệu phát khi demand thấp.

Một callback API hoặc thiết bị có thể tiếp tục đẩy event bất kể subscriber có demand hay không. Adapter khi đó cần bounded buffer và overflow policy. Giao thức request không thể buộc một nguồn ngoài không hỗ trợ pause tự dừng lại.

## 5. Bounded buffer và overflow policy

Buffer hữu hạn giúp giới hạn memory. Khi buffer đầy mà nguồn vẫn phát, adapter cần quyết định rõ.

| Policy | Hành vi | Trường hợp phù hợp |
| --- | --- | --- |
| Pause upstream | Dừng yêu cầu thêm dữ liệu | Source hỗ trợ pause/demand |
| Reject/error | Báo lỗi và kết thúc hoặc từ chối item | Không được phép mất dữ liệu |
| Drop latest | Bỏ item mới đến | Dữ liệu mới ít quan trọng hơn backlog |
| Drop oldest | Bỏ item cũ để giữ item mới | Dashboard/telemetry cần trạng thái gần hiện tại |
| Spill to durable storage | Ghi backlog xuống storage | Cần giữ dữ liệu qua thời gian quá tải |
| Block producer | Chờ consumer giải phóng buffer | Chỉ phù hợp nếu producer thread có thể block an toàn |

Không có policy mặc định đúng cho mọi hệ thống. Với payment hoặc order event, drop có thể không chấp nhận được. Với telemetry hiển thị realtime, drop oldest có thể hợp lý hơn giữ dữ liệu đã quá cũ.

### 5.1. Vì sao queue vô hạn nguy hiểm?

Queue vô hạn biến overload thành memory growth. Ban đầu hệ thống có thể vẫn trả request, nhưng latency tăng theo backlog. Khi heap đầy, garbage collection tăng và cuối cùng process có thể crash.

Bounded queue buộc hệ thống bộc lộ overload sớm, để có thể pause, reject, spill hoặc scale.

### 5.2. Kích thước buffer

Chọn capacity theo:

- Kích thước trung bình và p95 của item.
- Tốc độ producer/consumer.
- Thời gian burst dự kiến.
- Memory budget dành cho subscription.
- Số subscriber.
- Chi phí serialization/copy.

Capacity tính theo số item có thể không đủ nếu item có kích thước thay đổi rất lớn. Khi cần, adapter phải quản lý thêm byte budget.

## 6. Yêu cầu theo batch và low-watermark

Subscriber có thể request theo lô để giảm overhead callback và giảm số lần điều phối.

Ví dụ subscriber yêu cầu 10 item một lần:

```java
subscription.request(10);
```

Sau khi nhận đủ 10, nó yêu cầu thêm 10. Đây là batching ở mức demand.

### 6.1. Request từng item

Ưu điểm:

- Điều tiết sát capacity.
- Ít item chờ trong buffer.
- Phù hợp khi xử lý từng item tốn nhiều memory.

Nhược điểm:

- Nhiều lần gọi request.
- Có thể tăng coordination overhead.
- Dễ tạo pipeline thiếu dữ liệu nếu request quá muộn.

### 6.2. Request theo batch

Ưu điểm:

- Giảm số lần gọi request.
- Giữ một lượng công việc sẵn sàng cho consumer.
- Có thể tăng throughput khi callback/dispatch có overhead.

Nhược điểm:

- Cần buffer cho số item được yêu cầu.
- Tăng memory và số item in-flight.
- Nếu consumer chậm đột ngột, batch lớn làm tăng latency và backlog.

### 6.3. Low-watermark replenishment

Một chiến lược phổ biến là request batch ban đầu B, sau đó khi số item còn lại trong batch giảm xuống ngưỡng L thì request thêm B:

\[
request\ more\ when\ outstanding\ demand \leq L
\]

Ví dụ B = 100 và L = 25. Subscriber yêu cầu 100 item ban đầu. Khi đã nhận 75 item, nó yêu cầu thêm 100 để duy trì lượng công việc sẵn sàng.

Đây là chiến lược quản lý buffer/demand; cần tránh request thêm quá sớm làm tổng in-flight vượt memory budget.

### 6.4. Demand và số item đang xử lý

Demand là số item publisher được phép phát, không nhất thiết là số item consumer đã xử lý xong. Nếu subscriber request 100 rồi đưa item vào một worker queue nội bộ, nó có thể nhận 100 item nhưng chỉ xử lý được 5. Vì vậy, subscriber nên tính cả queue nội bộ và công việc đang in-flight khi quyết định request thêm.

## 7. Cancellation và vòng đời subscription

Subscriber gọi cancel khi không còn muốn nhận dữ liệu:

```java
subscription.cancel();
```

Sau khi publisher nhận biết cancellation, nó phải ngừng phát thêm item cho subscription đó. Cancellation là best-effort đối với công việc đang chạy hoặc request đã gửi đến hệ thống ngoài.

### 7.1. Cancel không phải rollback

Nếu onNext đã đưa item đến một HTTP request hoặc database write, cancel subscription không tự đảo ngược effect đó. Cần transaction, idempotency hoặc compensation nếu nghiệp vụ yêu cầu.

### 7.2. Cancel theo subscriber

Một publisher có nhiều subscriber thường quản lý subscription riêng cho từng subscriber. Một subscriber cancel không nhất thiết làm các subscriber khác dừng.

### 7.3. Tài nguyên cần giải phóng

Khi cancel, implementation nên giải phóng:

- Buffer dành riêng cho subscriber.
- Timer và scheduled task.
- Network request hoặc subscription upstream nếu có thể hủy.
- Reference đến callback/state không còn cần thiết.
- Resource lease hoặc connection nếu subscription sở hữu chúng.

### 7.4. Cancellation race

Cancel có thể xảy ra đồng thời với request hoặc onNext. Publisher phải bảo đảm tín hiệu được serialize và không phát thêm item sau khi cancellation đã được xử lý. Subscriber không nên dựa vào việc callback đang chạy sẽ bị dừng ngay tức thì.

## 8. Threading và Flow protocol

Flow xác định protocol tín hiệu và demand, nhưng không áp đặt một scheduler cụ thể.

Điều này có nghĩa:

- onSubscribe/onNext/onError/onComplete có thể được gọi trên thread do implementation chọn.
- Flow không quy định mỗi subscriber có một thread riêng.
- Flow không tự tạo thread pool.
- Flow không bảo đảm callback chạy song song.
- Flow không tự biến subscriber thành thread-safe.

Implementation phải serialize tín hiệu cho mỗi subscription. Nếu cần chuyển execution context, adapter hoặc processor có thể dùng Executor.

### 8.1. SubmissionPublisher

SubmissionPublisher là implementation Publisher có sẵn trong JDK. Nó dùng Executor để dispatch tín hiệu và buffer cho subscriber.

Các điểm cần hiểu:

- Có thể cấu hình executor và maximum buffer capacity.
- submit(item) gửi item đến subscriber; khi buffer đầy, submit có thể block để chờ capacity.
- offer(item, onDrop) cho phép xử lý tình huống không thể đưa item vào buffer theo chính sách offer.
- close() báo publisher kết thúc bình thường sau khi các item đã được xử lý theo semantics của implementation.
- closeExceptionally(error) kết thúc publisher bằng lỗi.

SubmissionPublisher hữu ích cho ví dụ và một số pipeline trong process. Nó không thay thế message broker bền vững nếu cần lưu dữ liệu qua process restart.

### 8.2. Không block event loop

Nếu publisher dùng một event-loop thread để dispatch, callback onNext không nên thực hiện blocking I/O lâu. Việc block có thể làm chậm mọi subscriber/task được phục vụ bởi event loop đó.

Chuyển công việc nặng sang executor riêng, nhưng cần bounded queue và giới hạn concurrency để không tạo backlog mới ngoài tầm kiểm soát.

## 9. Fan-out, nhiều subscriber và demand độc lập

Một publisher có thể phục vụ nhiều subscriber. Mỗi subscriber có tốc độ và demand khác nhau.

```mermaid
flowchart TD
    PUB["Publisher"] --> SUB1["Subscriber A"]
    PUB --> SUB2["Subscriber B"]
    PUB --> SUB3["Subscriber C"]
    SUB1 -. "request(100)" .-> PUB
    SUB2 -. "request(10)" .-> PUB
    SUB3 -. "request(0) / paused" .-> PUB
```

Trong broadcast/fan-out, implementation cần quyết định:

- Mỗi subscriber có buffer riêng hay dùng buffer chung?
- Producer có phải chờ subscriber chậm nhất không?
- Có thể drop cho subscriber chậm mà vẫn tiếp tục cho subscriber khác không?
- Subscriber mới có nhận lại dữ liệu cũ hay chỉ nhận dữ liệu từ lúc subscribe?

Flow protocol không tự quy định chính sách multicast/replay. Đó là trách nhiệm của Publisher hoặc thư viện xây trên Flow.

### 9.1. Slow subscriber

Một subscriber chậm có thể gây:

- Buffer riêng của nó đầy.
- submit bị block nếu implementation chờ mọi subscriber.
- Dữ liệu bị drop nếu dùng offer với drop handler.
- Latency tăng nếu publisher buộc fan-out phải đồng bộ.

Không nên để subscriber telemetry chậm làm chặn luồng xử lý giao dịch nếu hai luồng có yêu cầu khác nhau. Có thể tách publisher hoặc dùng policy buffer riêng.

### 9.2. Multicast và replay

Multicast phát cùng dữ liệu đến nhiều subscriber đang đăng ký. Replay phát lại dữ liệu đã lưu cho subscriber mới. Đây là semantics bổ sung của implementation; Publisher interface cơ bản không cung cấp replay tự động.

## 10. Java 17: SubmissionPublisher và request theo batch

Ví dụ sau tạo publisher có buffer hữu hạn và subscriber yêu cầu 3 item mỗi batch. Subscriber xử lý item rồi request thêm khi đã nhận đủ batch.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class FlowDemandDemo {
    static final class BatchSubscriber implements Flow.Subscriber<Integer> {
        private final int batchSize;
        private final CountDownLatch completed;
        private Flow.Subscription subscription;
        private int receivedInBatch;

        BatchSubscriber(int batchSize, CountDownLatch completed) {
            this.batchSize = batchSize;
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println("Subscribed; request " + batchSize);
            subscription.request(batchSize);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("Received " + item);
            receivedInBatch++;

            if (receivedInBatch == batchSize) {
                receivedInBatch = 0;
                System.out.println("Batch consumed; request " + batchSize);
                subscription.request(batchSize);
            }
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("Stream failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("Stream completed");
            completed.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 4)) {
            publisher.subscribe(new BatchSubscriber(3, completed));

            for (int value = 1; value <= 10; value++) {
                int lag = publisher.submit(value);
                System.out.println("Submitted " + value + ", estimated lag=" + lag);
            }

            publisher.close();
            completed.await();
        } finally {
            executor.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac FlowDemandDemo.java
java FlowDemandDemo
```

Các dòng log submit và receive có thể xen kẽ vì SubmissionPublisher dispatch bất đồng bộ. Thứ tự item của một subscription vẫn theo thứ tự phát. Subscriber chỉ yêu cầu thêm sau mỗi ba item, vì vậy demand được cấp theo batch thay vì request không giới hạn ngay từ đầu.

Buffer capacity trong ví dụ là 4. Nếu producer submit nhanh hơn subscriber và buffer đạt giới hạn, submit có thể phải chờ capacity. Đây là biểu hiện của điều tiết/backpressure ở implementation. Thời gian chờ thực tế phụ thuộc executor và tốc độ subscriber.

**Lưu ý về ví dụ:** subscriber request thêm batch ngay trong onNext sau khi nhận đủ item. Đây là cách đơn giản để minh họa demand; production nên xử lý lỗi trong onNext, có deadline, quản lý cancellation và cân nhắc việc callback chạy trên executor của publisher. Không thực hiện blocking I/O dài trong onNext.

## 11. Xử lý nguồn push không hỗ trợ demand

Không phải nguồn nào cũng có thể dừng phát khi subscriber hết demand. Ví dụ:

- Callback từ thiết bị.
- Event listener của thư viện cũ.
- UDP datagram.
- Hook nhận log từ process khác.
- API đẩy notification không có pause/resume.

Adapter chuyển nguồn push thành Flow Publisher cần một buffer hữu hạn.

### 11.1. Cầu nối push-to-pull

```mermaid
flowchart LR
    PUSH["External push source"] --> ADAPTER["Adapter"]
    ADAPTER --> BUFFER["Bounded queue"]
    BUFFER --> PUB["Flow Publisher"]
    SUB["Subscriber demand"] -. "request(n)" .-> PUB
    PUB --> SUB
    BUFFER -. "capacity / overflow" .-> ADAPTER
```

Adapter tiếp tục nhận callback từ nguồn, nhưng chỉ publisher phát item khi demand còn. Nếu buffer đầy, adapter phải thực thi overflow policy.

### 11.2. Chọn overflow policy

- Nếu event không được mất, ghi durable queue hoặc báo lỗi/đẩy áp lực về upstream nếu có thể.
- Nếu event telemetry cũ ít giá trị, drop oldest có thể phù hợp.
- Nếu cần bảo toàn thứ tự và không được mất, pause source hoặc spill bền vững.
- Nếu nguồn không pause được và không có storage, phải chấp nhận một giới hạn: reject/drop hoặc fail subscription.

### 11.3. Đừng dùng queue vô hạn để che vấn đề

Queue vô hạn không phải backpressure. Nó chỉ trì hoãn thời điểm hệ thống thất bại và làm khó dự đoán memory. Đặt capacity rõ và đo overflow để phát hiện nguồn phát nhanh hơn consumer.

## 12. request(n), throttling, batching và concurrency limit

Các cơ chế này liên quan nhưng không thay thế nhau:

| Cơ chế | Điều khiển | Ví dụ |
| --- | --- | --- |
| Backpressure/request | Số item downstream sẵn sàng nhận | request(50) |
| Buffer | Số item chờ xử lý | Queue capacity 100 |
| Batching | Số item gom vào một lần xử lý/ghi | Ghi database 500 row/lần |
| Throttling/rate limit | Tốc độ theo thời gian | Tối đa 200 request/giây |
| Concurrency limit | Số operation đồng thời | Tối đa 16 HTTP call in-flight |

Một subscriber có thể request 100 item nhưng chỉ cho phép 8 HTTP call đồng thời. Các item còn lại được giữ trong bounded work queue. Khi một call hoàn tất, slot được giải phóng và worker xử lý item tiếp theo.

### 12.1. Request theo batch không phải batch processing

request(100) cho phép publisher phát tối đa 100 item bổ sung. Nó không có nghĩa subscriber phải gom đủ 100 item rồi mới xử lý. Subscriber có thể xử lý từng item, hoặc gom batch theo policy riêng.

### 12.2. Rate limit

Nếu dịch vụ ngoài cho phép 100 request/giây, request demand không tự đảm bảo rate limit đó. Subscriber cần token bucket, leaky bucket hoặc limiter phù hợp.

### 12.3. Byte-based flow control

Flow request đếm item, không đếm byte. Nếu item có kích thước khác nhau rất lớn, 100 item có thể chiếm vài KB hoặc vài GB. Adapter có thể cần byte budget bổ sung, giới hạn payload và queue theo tổng kích thước.

## 13. Quan sát backpressure và demand

Các metric nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| demand_requested_total | Tổng item subscriber yêu cầu |
| demand_outstanding | Demand còn lại chưa tiêu thụ |
| on_next_total | Số item đã phát |
| buffer_items | Số item đang chờ trong buffer |
| buffer_bytes | Dung lượng buffer theo byte |
| buffer_capacity | Giới hạn buffer |
| buffer_overflow_total | Số lần buffer đầy/overflow |
| submit_blocked_seconds | Thời gian producer bị block khi submit |
| subscriber_processing_seconds | Thời gian xử lý item |
| subscriber_lag | Độ trễ subscriber so với publisher |
| cancellation_total | Số subscription bị cancel |
| invalid_request_total | Số request không hợp lệ |
| backpressured_time_seconds | Thời gian publisher/upstream bị điều tiết |

Tên metric cụ thể tùy implementation. Với SubmissionPublisher, estimated lag là ước lượng số item đã submit nhưng subscriber chưa xử lý; không nên coi đây là số đo chính xác cho mọi mục đích.

### 13.1. Dấu hiệu cần điều tra

- Buffer luôn gần đầy: consumer chậm hoặc capacity quá nhỏ so với burst.
- submit block kéo dài: producer bị downstream điều tiết.
- Demand lớn nhưng throughput thấp: subscriber có thể đang xử lý chậm hoặc block.
- Buffer tăng dù demand thấp: implementation/adapter có thể đang nhận push và tích lũy nội bộ.
- Overflow tăng: nguồn không pause được hoặc policy không phù hợp.
- Cancellation tăng bất thường: subscriber timeout, lỗi hoặc lifecycle không ổn định.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không gọi request trong onSubscribe | Không có demand, subscriber không nhận item | Lưu Subscription và request theo capacity |
| Gọi request(Long.MAX_VALUE) mặc định | Mất giới hạn demand hữu ích | Chọn batch theo buffer và xử lý |
| Nghĩ request(100) tạo 100 thread | Kỳ vọng sai về concurrency | Quản lý scheduler/concurrency riêng |
| Publisher phát vượt demand | Vi phạm protocol | Theo dõi demand và serialize drain |
| request(0) hoặc số âm | Invalid demand | Gửi onError IllegalArgumentException |
| Dùng queue vô hạn | Memory tăng không giới hạn | Bounded buffer và overflow policy |
| Dùng drop cho dữ liệu giao dịch | Mất event nghiệp vụ | Durable queue hoặc reject/error |
| Block event-loop trong onNext | Làm chậm các subscription khác | Chuyển việc nặng sang executor riêng |
| Gọi onNext đồng thời từ nhiều thread | Tín hiệu chồng lấp, race trong subscriber | Serialize signals |
| Nghĩ cancel rollback HTTP write | Effect có thể vẫn xảy ra | Idempotency và reconciliation |
| Nhầm backpressure với rate limit | Vượt quota dịch vụ | Thêm limiter theo thời gian |
| Nhầm demand với byte budget | Item lớn làm cạn memory | Giới hạn bytes và kích thước payload |
| Cho rằng Flow quy định scheduler | Threading khó dự đoán | Đọc implementation và cấu hình executor |

## 15. Quy trình thiết kế request và backpressure

1. **Xác định source:** pull, push, hữu hạn hay vô hạn.
2. **Đo tốc độ:** producer rate, consumer throughput và burst size.
3. **Đo kích thước item:** trung bình, p95 và giới hạn payload.
4. **Chọn buffer budget:** theo item và byte.
5. **Chọn demand batch:** request theo item, batch hoặc low-watermark.
6. **Tính concurrency riêng:** số operation đang chạy và số worker.
7. **Chọn overflow policy:** pause, reject, drop, spill hoặc block.
8. **Định nghĩa cancellation:** tài nguyên nào được giải phóng và effect nào cần reconciliation.
9. **Đảm bảo protocol:** onSubscribe trước, không vượt demand, signal tuần tự và terminal signal một lần.
10. **Thiết kế threading:** tránh blocking callback và dùng executor có giới hạn.
11. **Kiểm thử overload:** producer nhanh, consumer chậm, buffer đầy, cancel và request invalid.
12. **Quan sát production:** demand, lag, buffer, submit blocking, overflow và processing latency.

## 16. Bài tập thực hành

### Bài 1: tính demand

Subscriber gọi request(5), sau đó nhận 3 item rồi gọi request(4).

1. Demand còn lại trước request thứ hai là bao nhiêu?
2. Demand mới sau request thứ hai là bao nhiêu?
3. Publisher được phép phát tối đa bao nhiêu item tiếp theo?

### Bài 2: request(Long.MAX_VALUE)

1. Giá trị này biểu thị điều gì?
2. Nó có tạo thêm thread không?
3. Nó có bảo vệ memory khi subscriber xử lý chậm không?

### Bài 3: invalid request

Subscriber gọi request(0).

1. Đây có phải demand hợp lệ không?
2. Publisher cần báo tín hiệu gì?
3. Sau terminal error, subscriber có thể request để khởi động lại subscription không?

### Bài 4: producer nhanh hơn consumer

Producer phát 20.000 item/giây, consumer xử lý 5.000 item/giây trong 10 giây.

1. Nếu không điều tiết, backlog tăng xấp xỉ bao nhiêu item?
2. Vì sao queue vô hạn nguy hiểm?
3. Nêu hai policy có thể dùng khi buffer đầy.

### Bài 5: batch request

Subscriber request 100 item ban đầu và request thêm 100 khi demand còn 25.

1. Khi nào subscriber yêu cầu batch kế tiếp?
2. Ưu điểm của low-watermark là gì?
3. Rủi ro khi batch quá lớn?

### Bài 6: nguồn push

Một event listener không hỗ trợ pause và tiếp tục gọi callback khi subscriber chưa request thêm.

1. Adapter cần thành phần gì?
2. Nếu buffer đầy, có thể chọn policy nào?
3. Vì sao không nên tạo queue vô hạn?

### Bài 7: cancellation

Subscriber cancel sau khi đã nhận một item và item đó đang được xử lý bởi HTTP client.

1. Cancel subscription có dừng HTTP request không?
2. Cần hỗ trợ gì ở adapter để hủy request?
3. Nếu server đã thực hiện write, cần xử lý outcome thế nào?

### Bài 8: phân biệt cơ chế

Một subscriber request 200 item, chỉ cho phép 10 HTTP request đồng thời và giới hạn 50 request/giây.

1. request(200) kiểm soát điều gì?
2. Concurrency limit 10 kiểm soát điều gì?
3. Rate limit 50/giây kiểm soát điều gì?

### Đáp án tham khảo

- **Bài 1:** Sau request(5) và nhận 3 item, demand còn 2. Request thêm 4 tạo demand 6. Publisher được phép phát tối đa 6 item tiếp theo nếu không có request/cancel khác.
- **Bài 2:** Long.MAX_VALUE biểu thị demand thực tế không giới hạn. Nó không tạo thread và không tăng memory. Buffer/overflow vẫn cần policy.
- **Bài 3:** request(0) không hợp lệ. Publisher báo onError với IllegalArgumentException. Subscription đã terminal, không thể khởi động lại bằng request; cần subscribe lại theo lifecycle mới nếu publisher cho phép.
- **Bài 4:** Backlog tăng khoảng (20.000 - 5.000) × 10 = 150.000 item. Queue vô hạn có thể làm heap tăng đến OOM. Policy: pause source nếu hỗ trợ, spill durable, reject/error, drop theo nghiệp vụ hoặc block producer nếu an toàn.
- **Bài 5:** Khi demand còn 25, subscriber yêu cầu thêm 100. Low-watermark duy trì item sẵn sàng và giảm khoảng trống giữa các batch. Batch quá lớn tăng in-flight, buffer và memory.
- **Bài 6:** Cần adapter với bounded queue. Khi đầy có thể drop, reject/error, spill hoặc block nếu callback thread được phép block. Queue vô hạn chỉ che overload và làm memory tăng không giới hạn.
- **Bài 7:** Không. Cancel chỉ báo ngừng nhận item, không tự hủy request đã gửi. Adapter cần request handle/cancellation token và API abort. Nếu server có thể đã ghi, dùng idempotency key và query/reconciliation.
- **Bài 8:** request(200) kiểm soát số item publisher được phép phát thêm. Concurrency 10 giới hạn số HTTP operation đang chạy cùng lúc. Rate limit 50/giây giới hạn tốc độ khởi chạy request theo thời gian.

## Tổng kết

Flow/Reactive Streams điều tiết luồng dữ liệu bằng demand. Subscriber nhận Subscription trong onSubscribe rồi gọi request(n); publisher chỉ được phát số onNext trong giới hạn demand và phải tuần tự hóa tín hiệu, kết thúc bằng onComplete hoặc onError. Demand được cộng dồn, giảm theo từng item và request không hợp lệ phải dẫn đến lỗi. request(Long.MAX_VALUE) gần như bỏ giới hạn demand nhưng không tạo worker hay tăng capacity. Backpressure khác buffer, batching, throttling và concurrency limit. Với nguồn push không thể pause, adapter cần bounded buffer và overflow policy rõ ràng. Cancellation không rollback effect đang chạy. Flow protocol không quy định scheduler; implementation quyết định threading và buffering. Khi thiết kế pipeline, hãy đo tốc độ producer/consumer, kích thước item, demand, lag và buffer; chọn batch/low-watermark theo capacity; kiểm thử overload và cancellation. Làm đúng các bước này giúp pipeline giữ memory trong giới hạn và điều tiết tốc độ phát theo khả năng xử lý downstream.
