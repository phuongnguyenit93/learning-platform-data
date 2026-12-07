# Publisher, Subscriber, Subscription và Processor

## 1. Reactive Streams giải quyết vấn đề gì?

Trong **Dataflow Programming**, dữ liệu thường đi từ source qua nhiều operator rồi tới sink. Khi source phát dữ liệu nhanh hơn tốc độ downstream xử lý, queue có thể tăng liên tục, làm tiêu thụ bộ nhớ và tăng latency. Một hệ thống stream cần cơ chế để consumer báo cho producer biết mình sẵn sàng nhận bao nhiêu phần tử.

**Reactive Streams** định nghĩa một giao thức bất đồng bộ có backpressure. Bốn vai trò cốt lõi là:

- **Publisher:** phát các phần tử.
- **Subscriber:** nhận các phần tử.
- **Subscription:** kết nối một Subscriber với Publisher và điều khiển demand/cancel.
- **Processor:** vừa là Subscriber của upstream, vừa là Publisher của downstream.

Java cung cấp các interface tương ứng trong package **java.util.concurrent.Flow** từ Java 9. API Flow dựa trên mô hình Reactive Streams và cho phép các thư viện, connector hoặc runtime phối hợp theo một giao thức chung.

```mermaid
flowchart LR
    P["Publisher"] -->|"onSubscribe(subscription)"| S["Subscriber"]
    S -->|"request(n) / cancel()"| U["Subscription"]
    U -. "controls demand" .-> P
    P -->|"onNext / onError / onComplete"| S
    P2["Upstream Publisher"] --> PR["Processor"]
    PR --> P3["Downstream Subscriber"]
```

Backpressure làm cho tốc độ phát có thể được điều tiết theo nhu cầu của consumer. Nó không tự động làm mọi operator nhanh hơn; nó giúp hệ thống giữ giới hạn tài nguyên và truyền áp lực ngược về phía source.

## 2. Bốn thành phần trong Java Flow API

| Thành phần | Interface | Trách nhiệm |
| --- | --- | --- |
| Publisher | Flow.Publisher<T> | Đăng ký Subscriber và phát tín hiệu. |
| Subscriber | Flow.Subscriber<T> | Nhận subscription, item, lỗi hoặc tín hiệu hoàn tất. |
| Subscription | Flow.Subscription | Nhận request(n) và cancel từ Subscriber. |
| Processor | Flow.Processor<T,R> | Nhận T từ upstream và phát R tới downstream. |

Các interface này định nghĩa giao thức. Chúng không cung cấp đầy đủ operator như map, filter, merge, window hay retry. Muốn có các operator đó, có thể dùng thư viện Reactive Streams hoặc tự xây dựng implementation tuân thủ contract.

## 3. Publisher: bên phát dữ liệu

Publisher là nơi Subscriber đăng ký để nhận dữ liệu:

```java
public interface Flow.Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}
```

Publisher chịu trách nhiệm:

- Nhận đăng ký từ Subscriber.
- Tạo Subscription tương ứng cho lần đăng ký đó.
- Gọi onSubscribe trước các tín hiệu khác của subscription.
- Chỉ phát onNext trong phạm vi demand đã được yêu cầu.
- Kết thúc bằng onComplete hoặc onError.
- Tôn trọng cancellation.

### 3.1. Một Publisher có thể có nhiều Subscriber

Mỗi lần gọi subscribe tạo một quan hệ subscription riêng. Các Subscriber có thể có tốc độ tiêu thụ khác nhau và demand khác nhau. Publisher cần xác định semantics broadcast, multicast hoặc phân phối item giữa subscriber theo contract của implementation.

Không nên giả định mọi Publisher đều broadcast cùng item tới mọi Subscriber. Một số source là unicast; một số là multicast; một số có semantics chia tải. Hãy đọc contract của implementation cụ thể.

### 3.2. Cold và hot Publisher

Đây là cách mô tả hành vi thường gặp trong thư viện reactive:

- **Cold:** mỗi Subscriber có thể nhận một luồng riêng bắt đầu từ đầu, ví dụ đọc một file mới cho mỗi subscription.
- **Hot:** dữ liệu phát theo thời gian độc lập với từng Subscriber; Subscriber đến muộn có thể bỏ lỡ item đã phát.

Cold/hot không phải hai method riêng của Flow.Publisher. Đây là semantics của implementation/source. Khi thiết kế graph, cần xác định rõ dữ liệu được replay hay chỉ phát trực tiếp.

## 4. Subscriber: bên nhận dữ liệu

Subscriber có bốn callback:

```java
public interface Flow.Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
```

Ý nghĩa:

| Callback | Khi nào được gọi? | Việc Subscriber thường làm |
| --- | --- | --- |
| onSubscribe | Khi Publisher chấp nhận subscription. | Lưu Subscription và gọi request(n). |
| onNext | Khi có một item được phát theo demand. | Xử lý item rồi yêu cầu thêm nếu cần. |
| onError | Khi luồng kết thúc do lỗi. | Ghi nhận lỗi, giải phóng tài nguyên. |
| onComplete | Khi Publisher kết thúc bình thường. | Flush kết quả và đóng tài nguyên. |

### 4.1. onSubscribe là nơi bắt đầu demand

Subscriber thường lưu subscription và yêu cầu batch đầu tiên:

```java
subscription.request(32);
```

Con số 32 có nghĩa Subscriber đang cho phép Publisher phát tối đa 32 item chưa được tiêu thụ theo demand. Sau khi xử lý đủ số item, Subscriber có thể request thêm.

### 4.2. onNext nên xử lý ngắn gọn

onNext có thể được gọi trên thread do Publisher/runtime chọn. Không giả định đó là thread của caller hoặc một thread cố định. Nếu xử lý blocking lâu, Subscriber có thể làm chậm luồng tín hiệu và ảnh hưởng các subscriber khác tùy implementation.

Nếu cần chuyển công việc sang executor khác, phải thiết kế buffer và demand tương ứng. Chuyển mọi item sang queue vô hạn sẽ làm mất lợi ích backpressure.

### 4.3. onError và onComplete là tín hiệu terminal

Một subscription kết thúc bằng đúng một trong hai tín hiệu terminal:

- onError(Throwable) khi luồng thất bại.
- onComplete() khi Publisher kết thúc bình thường.

Sau tín hiệu terminal, Publisher không được tiếp tục phát item cho subscription đó. Subscriber nên coi terminal signal là thời điểm hoàn tất vòng đời xử lý.

## 5. Subscription: điều khiển demand và cancellation

Subscription kết nối một Publisher với một Subscriber cụ thể:

```java
public interface Flow.Subscription {
    void request(long n);
    void cancel();
}
```

Hai thao tác chính:

- request(n): báo cho Publisher số item Subscriber sẵn sàng nhận thêm.
- cancel(): hủy subscription và báo Publisher ngừng phát dữ liệu cho Subscriber đó.

### 5.1. Demand là số lượng tích lũy

Nếu Subscriber request(10), sau đó request(5), tổng demand chưa được đáp ứng là 15, trừ đi các item đã phát. Publisher không được phát vượt số demand còn lại.

Demand có thể tăng tới Long.MAX_VALUE, thường được hiểu là yêu cầu không giới hạn thực tế. Tuy nhiên, request không giới hạn không có nghĩa hệ thống có thể lưu vô hạn dữ liệu; buffer và downstream vẫn cần giới hạn.

### 5.2. request phải là số dương

Request với n nhỏ hơn hoặc bằng 0 vi phạm protocol. Publisher tuân thủ phải báo lỗi cho subscription, thường bằng onError với IllegalArgumentException.

Subscriber không nên dùng request(0) để "tạm dừng". Khi chưa muốn nhận thêm, đơn giản là chưa request thêm; khi muốn dừng vĩnh viễn, gọi cancel().

### 5.3. cancel là best effort

Sau cancel, Publisher cần cố gắng dừng phát dữ liệu cho subscription. Tuy nhiên, một callback hoặc item đang được phát tại thời điểm cancel có thể đã bắt đầu. Không dùng cancellation như rollback cho side effect đã thực hiện.

Cancellation nên được truyền xuống source, network request hoặc resource đang hoạt động nếu implementation hỗ trợ.

## 6. Giao thức tín hiệu và thứ tự hợp lệ

Một subscription thông thường tuân theo trình tự:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(2)
    P-->>S: onNext(item 3)
    P-->>S: onNext(item 4)
    P-->>S: onComplete()
```

Các nguyên tắc cần nhớ:

- onSubscribe phải đến trước onNext, onError hoặc onComplete.
- Không phát onNext vượt demand.
- Tín hiệu của cùng một subscription phải được tuần tự hóa; không gọi đồng thời nhiều onNext trên cùng Subscriber.
- onError và onComplete là terminal; không phát thêm tín hiệu sau đó.
- onNext không được truyền null.
- Sau cancel, Publisher không nên tiếp tục phát tín hiệu.

Publisher có thể phát tín hiệu đồng bộ ngay trong lúc xử lý request(n), hoặc xếp lịch phát bất đồng bộ. Subscriber không nên giả định request luôn chỉ cập nhật một counter và callback sẽ đến sau.

## 7. Backpressure hoạt động như thế nào?

Giả sử source có thể phát 100.000 item/giây nhưng sink chỉ xử lý 10.000 item/giây. Nếu source tiếp tục phát và hệ thống chỉ đẩy item vào queue, queue sẽ tăng cho tới khi memory cạn hoặc latency không thể chấp nhận.

Với backpressure, Subscriber chỉ request số item mà nó có khả năng tiếp nhận. Khi buffer gần đầy hoặc xử lý chưa xong, nó trì hoãn request tiếp theo.

```mermaid
flowchart LR
    S["Source"] --> P["Publisher"]
    P --> Q["Bounded buffer"]
    Q --> C["Subscriber / Consumer"]
    C -->|"request(n)"| P
    C -->|"slow processing"| Q
```

### 7.1. Batch demand

Một Subscriber có thể request theo batch:

1. Request 32 item.
2. Xử lý item.
3. Khi đã xử lý đủ hoặc còn ít demand, request thêm 32.
4. Lặp lại tới terminal signal.

Batch lớn giảm số lần điều khiển demand nhưng có thể tăng số item đang nằm trong pipeline. Batch nhỏ kiểm soát memory tốt hơn nhưng có thể làm tăng overhead.

### 7.2. Backpressure không đồng nghĩa với queue

Queue là một cách buffer dữ liệu. Backpressure là giao thức điều tiết demand/capacity. Một hệ thống có thể dùng bounded queue, request(n), pause/resume hoặc admission control để thực hiện flow control.

Queue vô hạn chỉ che giấu chênh lệch tốc độ trong một khoảng thời gian; nó không giải quyết được nguồn phát nhanh hơn consumer lâu dài.

### 7.3. Backpressure xuyên qua nhiều operator

Trong graph nhiều tầng, nếu sink chậm, demand giảm dần từ sink qua operator trung gian tới source. Mỗi operator phải tính toán demand của output và số input cần lấy để tạo output.

Ví dụ filter bỏ 90% record. Nếu downstream request 10 output, filter có thể cần request upstream nhiều hơn 10 input để tìm đủ 10 record được chấp nhận. Đây là lý do Processor phải quản lý demand theo semantics của operator.

## 8. Processor: vừa nhận vừa phát

Processor kết hợp hai interface:

```java
public interface Flow.Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {
}
```

Processor nhận T từ upstream và phát R tới downstream. Các ví dụ:

- MapProcessor: đổi kiểu hoặc biến đổi record.
- FilterProcessor: chỉ phát record thỏa predicate.
- BatchProcessor: gom nhiều record thành một batch.
- AggregateProcessor: giữ state và phát kết quả tổng hợp.
- ValidationProcessor: phát record hợp lệ và định tuyến lỗi.

```mermaid
flowchart LR
    U["Upstream Publisher<T>"] -->|"onNext(T)"| PR["Processor<T,R>"]
    PR -->|"onNext(R)"| D["Downstream Subscriber<R>"]
    D -->|"request(n)"| PR
    PR -->|"request(m)"| U
```

Processor cần phối hợp hai phía:

- Nhận Subscription từ upstream.
- Cung cấp Subscription cho từng downstream Subscriber.
- Chuyển demand downstream thành demand upstream phù hợp.
- Chuyển đổi item, lỗi và completion.
- Quản lý buffer/state nếu tốc độ hai phía khác nhau.

### 8.1. MapProcessor

Với map một input tạo đúng một output, demand có thể truyền gần như một-một: downstream cần n output thì Processor cần tối đa n input, cộng phần input đã buffer hoặc đang xử lý.

### 8.2. FilterProcessor

Filter có thể bỏ item. Để đáp ứng n output, Processor có thể phải request hơn n input. Nếu request đúng n rồi có nhiều item bị loại, downstream sẽ không nhận đủ demand đã yêu cầu.

### 8.3. Batch/Aggregate Processor

BatchProcessor có thể cần nhận đủ k input mới phát một batch. AggregateProcessor có thể chỉ phát khi nhận watermark, timer hoặc completion. Demand downstream vì vậy không nhất thiết chuyển thành cùng số demand upstream.

### 8.4. Processor có thể có nhiều Subscriber

Nếu Processor broadcast output cho nhiều Subscriber, mỗi subscriber có demand riêng. Processor cần quyết định policy khi một subscriber chậm: giữ buffer riêng, làm chậm tất cả, bỏ item theo policy hay hủy subscriber chậm. Đây là quyết định semantics quan trọng, không chỉ là chi tiết thread.

## 9. Triển khai Subscriber theo batch demand

Ví dụ một Subscriber nhận số nguyên và request thêm hai item sau mỗi hai item đã xử lý:

```java
import java.util.concurrent.Flow;

public final class BatchSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(2);
    }

    @Override
    public void onNext(Integer item) {
        System.out.println("received: " + item);
        received++;

        if (received % 2 == 0) {
            subscription.request(2);
        }
    }

    @Override
    public void onError(Throwable throwable) {
        System.err.println("stream failed: " + throwable);
    }

    @Override
    public void onComplete() {
        System.out.println("stream completed");
    }
}
```

Subscriber này minh họa demand theo batch. Trong ứng dụng thực tế, cần xử lý thêm cancellation, trạng thái terminal, thread safety nếu state được chia sẻ, và tránh để exception thoát khỏi onNext ngoài ý muốn.

Không request thêm trước khi có khả năng tiếp nhận item mới nếu mục tiêu là giữ buffer nhỏ. Với xử lý bất đồng bộ bên trong onNext, chỉ request tiếp sau khi công việc tương ứng đã hoàn tất hoặc đã được chuyển vào một bounded buffer có kiểm soát.

## 10. SubmissionPublisher trong JDK

Java cung cấp SubmissionPublisher<T> như một implementation Publisher tiện dụng. Nó gửi item bất đồng bộ tới Subscriber thông qua Executor và dùng buffer có giới hạn cho mỗi Subscriber.

Các khả năng chính:

- subscribe(subscriber): đăng ký subscriber.
- submit(item): phát item và có thể chặn khi buffer cần chờ chỗ trống.
- offer(item, onDrop): thử phát không chặn theo overload và drop policy.
- close(): kết thúc bình thường.
- closeExceptionally(error): kết thúc bằng lỗi.
- getNumberOfSubscribers() và estimateMaximumLag(): quan sát trạng thái gần đúng.

### 10.1. submit và offer khác nhau

submit có thể block khi buffer đầy cho tới khi có chỗ. Điều này tạo áp lực ngược lên thread gọi submit, nhưng có nghĩa thread đó có thể bị chặn.

offer cho phép thử phát mà không chờ vô hạn; nếu không thể giữ item, callback drop policy được gọi theo overload được sử dụng. Giá trị trả về cần được diễn giải theo API contract, trong đó kết quả âm báo có item bị drop ở overload tương ứng.

Không chọn drop policy tùy tiện. Nếu item là giao dịch tài chính hoặc lệnh nghiệp vụ, drop có thể làm mất dữ liệu. Nếu item là telemetry có thể chấp nhận mất mẫu, drop policy có thể phù hợp.

### 10.2. Buffer capacity

SubmissionPublisher có buffer cho từng subscriber. Capacity là giới hạn buffer được yêu cầu, nhưng implementation có thể làm tròn lên mức phù hợp nội bộ. Khi có nhiều subscriber, tổng memory có thể tăng theo số subscriber và kích thước item.

### 10.3. Executor

Constructor cho phép truyền Executor và maximum buffer capacity. Nếu không truyền executor, SubmissionPublisher sử dụng default asynchronous execution facility của JDK. Trong ứng dụng server, nên cân nhắc executor riêng để cô lập workload và kiểm soát lifecycle.

## 11. Ví dụ Java 17: Publisher và Subscriber có backpressure

Ví dụ sử dụng SubmissionPublisher, Subscriber request hai phần tử mỗi lần và publisher phát một dãy số hữu hạn.

Lưu thành FlowBatchDemo.java:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public final class FlowBatchDemo {
    static final class BatchSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch done;
        private Flow.Subscription subscription;
        private int received;

        BatchSubscriber(CountDownLatch done) {
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(2);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("received " + item);
            received++;
            if (received % 2 == 0) {
                subscription.request(2);
            }
        }

        @Override
        public void onError(Throwable error) {
            try {
                error.printStackTrace();
            } finally {
                done.countDown();
            }
        }

        @Override
        public void onComplete() {
            try {
                System.out.println("completed after " + received + " items");
            } finally {
                done.countDown();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 8)) {
            publisher.subscribe(new BatchSubscriber(done));

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Subscriber yêu cầu hai item ban đầu. Sau mỗi hai item đã nhận, nó request thêm hai. Publisher có buffer giới hạn 8; nếu subscriber không theo kịp, submit có thể chờ cho đến khi buffer có chỗ.

### 11.1. Lưu ý về ví dụ

- SubmissionPublisher phát callback bất đồng bộ qua executor.
- submit có thể block; không gọi nó trên event loop hoặc thread nhạy latency nếu không chấp nhận blocking.
- CountDownLatch chỉ dùng để main chờ terminal signal trong ví dụ.
- Production cần timeout/shutdown policy, error reporting và cancellation phù hợp.
- Buffer capacity 8 là ví dụ cấu hình, không phải giá trị tối ưu cho mọi workload.

## 12. Thiết kế Processor: demand mapping

Processor là phần khó nhất vì nó phải chuyển demand từ downstream sang upstream. Công thức phụ thuộc vào operator:

| Loại Processor | Quan hệ input/output | Demand upstream |
| --- | --- | --- |
| Map | 1 input -> 1 output | Gần 1:1 |
| Filter | 1 input -> 0 hoặc 1 output | Có thể cần nhiều hơn demand downstream |
| FlatMap | 1 input -> 0..N output | Phải giới hạn concurrency và inner demand |
| Batch(k) | k input -> 1 output | Cần đủ input cho batch |
| Aggregate | N input -> 1 hoặc nhiều output | Phụ thuộc trigger/window/flush |
| Buffer | 1 input -> 1 output sau lưu tạm | Cần giới hạn capacity |

### 12.1. Map một-một

Nếu downstream request 10 và không có item đang buffer, map processor có thể request 10 từ upstream. Khi nhận một input, nó map rồi phát một output.

### 12.2. Filter

Nếu downstream request 10 nhưng 8 trong 10 input đầu bị loại, Processor chỉ phát được 2 output. Nó cần request thêm input cho tới khi đủ demand, upstream hoàn tất hoặc lỗi xảy ra.

### 12.3. FlatMap

Một input có thể tạo nhiều inner publisher. Processor phải quản lý số inner subscription đang hoạt động, demand tổng hợp và buffer. Không giới hạn inner concurrency có thể tạo hàng nghìn request đồng thời và làm mất kiểm soát tài nguyên.

### 12.4. Batch

BatchProcessor nhận đủ k item mới phát một List hoặc batch object. Nếu downstream request một batch, upstream có thể cần demand k item. Nếu source kết thúc khi batch chưa đủ, processor cần policy: phát batch cuối chưa đầy, bỏ batch hoặc báo lỗi.

## 13. Threading và signal serialization

Reactive Streams cho phép bất đồng bộ, nhưng các signal của một subscription cần được tuần tự hóa theo protocol. Subscriber không nên nhận đồng thời hai onNext từ cùng subscription.

Một số lưu ý:

- Publisher quyết định thread thực thi callback.
- request(n) có thể làm Publisher phát signal đồng bộ hoặc schedule signal.
- Không giữ lock khi gọi request/cancel nếu callback có thể được gọi reentrantly.
- Không gọi blocking I/O lâu trong onNext.
- Nếu dispatch sang executor khác, dùng bounded queue và gắn demand với số slot còn trống.

SubmissionPublisher cung cấp dispatch bất đồng bộ và buffer. Một implementation custom phải tự đảm bảo serialization, memory visibility, cancellation và terminal signal.

## 14. Error handling và terminal signals

Khi Publisher gặp lỗi, nó gọi onError và subscription kết thúc. Không dùng onError như một item dữ liệu thông thường.

Nếu muốn tiếp tục xử lý record lỗi riêng, hãy biểu diễn lỗi như data ở side output hoặc dùng một wrapper result:

```java
record ProcessingResult<T>(
        T value,
        Throwable error
) {
    static <T> ProcessingResult<T> success(T value) {
        return new ProcessingResult<>(value, null);
    }

    static <T> ProcessingResult<T> failure(Throwable error) {
        return new ProcessingResult<>(null, error);
    }
}
```

Khi đó một record lỗi có thể được route tới DLQ mà không kết thúc toàn bộ stream. Cần phân biệt:

- **Stream failure:** toàn subscription kết thúc bằng onError.
- **Record failure:** một item không hợp lệ, nhưng stream có thể tiếp tục theo policy.

### 14.1. Không gọi onError rồi tiếp tục onNext

onError là terminal. Sau khi phát onError, Publisher không được gửi thêm onNext hoặc onComplete trên subscription đó.

### 14.2. Exception trong Subscriber callback

Subscriber nên bắt và xử lý lỗi nội bộ trong onNext. Nếu callback ném exception, hành vi phục hồi không thể được giả định là Publisher sẽ tự gọi onError cho cùng subscriber; cần thiết kế callback không ném hoặc tự quản lý lỗi theo implementation contract.

## 15. Cancellation và resource lifecycle

Cancellation có thể bắt đầu từ:

- Subscriber không còn cần dữ liệu.
- Client ngắt kết nối.
- Deadline hết hạn.
- Một nhánh của graph thất bại và policy yêu cầu hủy các nhánh còn lại.
- Ứng dụng shutdown.

Publisher/Processor nên giải phóng:

- Socket hoặc broker consumer.
- Database cursor.
- Timer và scheduled task.
- Queue/buffer.
- Inner subscriptions.
- Executor/resource do chính nó sở hữu.

Không đóng shared executor nếu component không sở hữu executor đó. Phải phân biệt resource được inject từ bên ngoài với resource do Publisher tự tạo.

## 16. Kết nối Flow với các thư viện Reactive Streams

Flow API và Reactive Streams dùng cùng mô hình bốn vai trò, nhưng package/type khác nhau. Một thư viện có thể cung cấp adapter để chuyển đổi giữa java.util.concurrent.Flow và các interface Reactive Streams của thư viện.

Khi tích hợp:

- Kiểm tra adapter có giữ nguyên demand và cancellation không.
- Kiểm tra cách chuyển lỗi và terminal signal.
- Tránh tạo queue vô hạn ở ranh giới adapter.
- Kiểm tra null policy.
- Kiểm tra threading và executor.
- Dùng TCK hoặc contract test phù hợp nếu tự viết Publisher/Processor.

Không chỉ đổi tên interface là đủ. Adapter phải giữ đúng protocol semantics.

## 17. Observability cho Reactive Streams

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| Requested demand | Subscriber đã yêu cầu bao nhiêu item. |
| Emitted items | Publisher đã phát bao nhiêu item. |
| Buffered items / lag | Số item đang chờ subscriber. |
| Processing latency | Thời gian xử lý mỗi item/batch. |
| Request-to-emission delay | Thời gian từ request tới khi nhận item. |
| Cancel count | Số subscription bị hủy. |
| Error count | Số stream kết thúc bằng lỗi. |
| Drop count | Số item bị bỏ theo policy. |
| Subscriber lag | Subscriber nào đang tiêu thụ chậm. |

Không dùng customer ID hoặc event ID có cardinality rất cao làm metric label. Có thể dùng trace/log cho từng event và metric tổng hợp theo operator, source hoặc partition.

## 18. Kiểm thử Publisher, Subscriber và Processor

Các nhóm test quan trọng:

1. Subscriber nhận onSubscribe trước onNext.
2. Publisher không phát vượt demand.
3. Request thêm làm phát tiếp đúng số lượng.
4. Request(0) hoặc request âm dẫn tới lỗi protocol.
5. Cancel ngăn các lần phát tiếp theo theo contract.
6. onError/onComplete chỉ xuất hiện một lần và là terminal.
7. Không có onNext đồng thời trên cùng subscription.
8. Processor chuyển đổi item và demand đúng.
9. Subscriber chậm không làm buffer vượt giới hạn đã thiết kế.
10. Lỗi và cancellation được truyền qua nhiều operator.

Nếu tự triển khai Publisher, Subscriber hoặc Processor tổng quát, nên chạy Reactive Streams TCK tương ứng. Với code ứng dụng dùng implementation có sẵn, vẫn cần integration test cho buffer, drop policy, cancellation và shutdown.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Request(Long.MAX_VALUE) cho mọi source | Hầu như bỏ qua demand control ở subscriber đó. | Request theo batch hoặc capacity. |
| Dùng queue vô hạn giữa operator | Memory tăng không giới hạn khi downstream chậm. | Bounded buffer và demand propagation. |
| Request(0) để pause | Vi phạm protocol. | Không request thêm hoặc cancel. |
| Gọi blocking I/O trong onNext | Chặn signal thread và giảm throughput. | Dùng async I/O hoặc executor có giới hạn. |
| Processor filter request đúng n input | Có thể phát ít hơn n output. | Bù demand cho item bị loại. |
| Không xử lý cancel upstream | Source vẫn tiêu thụ tài nguyên. | Propagate cancellation và cleanup. |
| Gọi onError rồi tiếp tục onNext | Vi phạm terminal semantics. | Kết thúc subscription hoặc route lỗi thành data. |
| Dùng submit trên event loop | Thread event loop có thể bị block khi buffer đầy. | Dùng cơ chế non-blocking hoặc executor riêng. |
| Dùng offer rồi bỏ qua drop result | Mất dữ liệu không được phát hiện. | Đo drop và chọn policy nghiệp vụ. |
| Giả định nhiều subscriber luôn nhận cùng item | Sai với Publisher có semantics chia tải/unicast. | Xác định broadcast/multicast contract. |
| Đóng executor dùng chung | Làm hỏng component khác. | Chỉ đóng resource mình sở hữu. |
| Không test signal ordering | Race và protocol violation khó phát hiện. | Contract test/TCK và concurrency test. |

## 20. Quy trình thiết kế một Flow pipeline

### Bước 1 — Xác định source và sink

Xác định nguồn dữ liệu, tốc độ phát, kích thước item, số subscriber và yêu cầu replay/broadcast.

### Bước 2 — Chọn Publisher implementation

Dùng implementation có sẵn nếu phù hợp. Nếu tự viết, phải tuân thủ signal ordering, demand, cancellation và terminal semantics.

### Bước 3 — Định nghĩa Subscriber demand

Chọn request theo batch hoặc theo capacity. Đặt giới hạn số item đang xử lý và số tác vụ async in-flight.

### Bước 4 — Thiết kế Processor contract

Ghi rõ input/output cardinality, state, ordering, error route và cách chuyển demand. Với filter/flatMap/batch, tính demand theo số output cần tạo.

### Bước 5 — Chọn buffer và overflow policy

Chọn bounded capacity dựa trên memory budget và latency. Quyết định block, drop, reject hoặc fail khi buffer đầy.

### Bước 6 — Chọn executor và threading model

Phân tách CPU, I/O và event loop. Tránh blocking trong callback và kiểm soát lifecycle của executor.

### Bước 7 — Định nghĩa lỗi và cancellation

Phân biệt stream failure với record failure. Quy định terminal behavior, retry, DLQ và resource cleanup.

### Bước 8 — Đo và kiểm thử

Theo dõi demand, lag, buffer, latency, drop, error và cancellation. Kiểm thử protocol, subscriber chậm và shutdown.

## 21. Bài tập tự đánh giá

**Bài A — Vai trò.** Thành phần nào phát item, thành phần nào yêu cầu demand và thành phần nào vừa nhận vừa phát?

**Gợi ý:** Publisher phát item; Subscriber gọi request trên Subscription; Processor là Subscriber ở upstream và Publisher ở downstream.

**Bài B — Demand.** Subscriber request(5), sau đó nhận 3 item. Còn bao nhiêu demand chưa được đáp ứng?

**Gợi ý:** Còn 2 item.

**Bài C — Filter.** Downstream request 10 output nhưng filter loại 7 trong 10 input đầu. Processor cần làm gì?

**Gợi ý:** Tiếp tục request upstream để tìm đủ output, đồng thời giữ buffer/concurrency trong giới hạn.

**Bài D — Terminal signal.** Sau onError, Publisher có được phát onNext tiếp không?

**Gợi ý:** Không. onError là terminal signal.

**Bài E — Buffer.** Vì sao queue vô hạn không phải giải pháp backpressure?

**Gợi ý:** Nó chỉ trì hoãn vấn đề; nếu producer liên tục nhanh hơn consumer, memory vẫn tăng không giới hạn.

**Bài F — SubmissionPublisher.** Khi nào submit có thể block và khi nào offer có thể drop item?

**Gợi ý:** submit có thể chờ khi buffer không còn chỗ; offer có thể không nhận item và gọi drop policy theo overload được dùng.

**Bài G — Cancellation.** Subscriber gọi cancel thì Publisher có thể rollback side effect đã thực hiện không?

**Gợi ý:** Không. Cancellation dừng xử lý tiếp theo theo best effort; rollback cần transaction/compensation riêng.

**Bài H — Processor.** Vì sao Processor batch 10 item không thể luôn truyền nguyên request(1) từ downstream thành request(1) upstream?

**Gợi ý:** Một output batch cần tối đa 10 input, nên demand cần được quy đổi theo cardinality của operator.

## 22. Ghi nhớ

**Publisher phát dữ liệu, Subscriber nhận dữ liệu, Subscription điều khiển demand/cancel, còn Processor kết hợp vai trò nhận và phát.** Flow API trong Java chuẩn hóa giao thức này để các thành phần bất đồng bộ phối hợp với nhau.

Backpressure được thực hiện qua request(n), không phải bằng cách tạo queue vô hạn. Publisher phải tôn trọng demand và terminal signals; Subscriber phải yêu cầu theo khả năng tiếp nhận; Processor phải chuyển demand theo cardinality của operator. Khi triển khai, cần quản lý buffer, threading, lỗi, cancellation và resource lifecycle như một phần của contract.
