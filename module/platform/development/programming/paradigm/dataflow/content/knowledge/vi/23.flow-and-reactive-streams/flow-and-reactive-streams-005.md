# Tạo Processor làm nút biến đổi và nối các giai đoạn

Trong Java Flow API, một **Processor** vừa là **Subscriber** của giai đoạn trước, vừa là **Publisher** của giai đoạn sau. Nó nhận dữ liệu từ upstream, áp dụng một phép biến đổi rồi phát kết quả đến downstream. Vì vậy, Processor là nút trung tâm để ghép một dataflow graph thành nhiều stage có kiểu dữ liệu và trách nhiệm rõ ràng.

Một Processor đúng protocol không chỉ triển khai onNext. Nó phải nhận Subscription từ upstream, quản lý demand, truyền tín hiệu onError/onComplete, xử lý cancellation và không phát nhiều phần tử hơn downstream đã yêu cầu. Nếu biến đổi bất đồng bộ, nó còn phải giới hạn số tác vụ đang chạy và số kết quả đang chờ.

Bài này xây dựng Processor ánh xạ và lọc dữ liệu, nối nhiều giai đoạn thành pipeline, giải thích backpressure xuyên graph, ordering, lỗi và cancellation. Ví dụ Java 17 sử dụng Flow.Processor, SubmissionPublisher và một subscriber cuối để chạy pipeline nhiều stage.

## 1. Processor nằm ở đâu trong dataflow graph?

Một graph có thể được hình dung như sau:

```mermaid
flowchart LR
    S["Source Publisher<Raw>"] --> P1["Normalize Processor"]
    P1 --> P2["Filter Processor"]
    P2 --> P3["Enrich / Map Processor"]
    P3 --> K["Sink Subscriber"]
```

Các thành phần có vai trò:

| Thành phần | Vai trò trong Flow |
| --- | --- |
| Source | Flow.Publisher<T> phát dữ liệu ban đầu |
| Processor | Flow.Processor<T,R> nhận T và phát R |
| Sink | Flow.Subscriber<R> tiêu thụ dữ liệu cuối |
| Subscription | Kết nối một Publisher với một Subscriber, điều khiển demand/cancel |

Một Processor là cầu nối giữa hai hợp đồng:

- Upstream nhìn Processor như một Subscriber<T>.
- Downstream nhìn Processor như một Publisher<R>.

Điều này cho phép ghép các stage mà không cần source biết processor phía sau hoặc sink biết source ban đầu.

## 2. Flow protocol cần được tuân thủ

Java cung cấp các interface trong java.util.concurrent.Flow:

```java
Flow.Publisher<T>
Flow.Subscriber<T>
Flow.Subscription
Flow.Processor<T, R>
```

Flow.Processor<T,R> kế thừa cả Flow.Subscriber<T> và Flow.Publisher<R>.

### 2.1. Vòng đời tín hiệu

Một subscription thường có trình tự:

1. Subscriber gọi publisher.subscribe(subscriber).
2. Publisher gọi subscriber.onSubscribe(subscription).
3. Subscriber gọi subscription.request(n) để yêu cầu dữ liệu.
4. Publisher phát tối đa số phần tử còn được demand bằng onNext(item).
5. Khi kết thúc, publisher gọi đúng một tín hiệu terminal: onComplete() hoặc onError(error).

Subscriber có thể gọi cancel() để yêu cầu ngừng nhận dữ liệu.

### 2.2. Các quy tắc cơ bản

- onSubscribe phải được gửi trước onNext, onError hoặc onComplete.
- request(n) yêu cầu n phải lớn hơn 0.
- Publisher không được phát onNext vượt demand còn lại.
- Tín hiệu onNext phải được tuần tự hóa theo contract; không gọi đồng thời trên cùng subscriber.
- Sau onComplete hoặc onError, không phát thêm onNext.
- Cancellation yêu cầu publisher ngừng phát dữ liệu cho subscription đó.
- null không phải phần tử hợp lệ trong Flow.

Nếu subscriber request 5 phần tử, publisher có thể phát tối đa 5 phần tử chưa được tính vào demand trước đó. Khi subscriber xử lý xong, nó có thể request thêm.

### 2.3. Processor phải quản lý hai phía

```mermaid
flowchart LR
    U["Upstream Publisher"] -->|"Subscription A"| P["Processor"]
    P -->|"Subscription B"| D["Downstream Subscriber"]
    D -. "request / cancel" .-> P
    P -. "request / cancel" .-> U
```

Processor nhận subscription A từ upstream trong onSubscribe. Khi downstream subscribe vào Processor, Processor cấp cho downstream subscription B.

Khi downstream request thêm dữ liệu, Processor phải dùng capacity của mình để quyết định request bao nhiêu từ upstream. Khi downstream cancel, Processor cần truyền cancellation về upstream và dừng các công việc liên quan khi có thể.

## 3. Processor ánh xạ: một input tạo một output

Một map processor nhận T, biến đổi thành R:

```java
Function<? super T, ? extends R> mapper;
```

Ví dụ:

```java
String normalized = raw.trim().toUpperCase(Locale.ROOT);
```

Processor cần xử lý:

- Lưu subscription từ upstream.
- Nhận item trong onNext.
- Gọi mapper.
- Phát output đến downstream.
- Yêu cầu thêm input khi có capacity.
- Nếu mapper lỗi, hủy upstream và phát onError.
- Khi upstream hoàn tất, đóng output publisher.

### 3.1. Dùng SubmissionPublisher làm output side

SubmissionPublisher<T> là implementation có sẵn của Flow.Publisher<T>. Ta có thể kế thừa nó để xử lý phần output side, đồng thời triển khai Flow.Processor<I,O> cho input side.

```java
final class MapProcessor<T, R>
        extends SubmissionPublisher<R>
        implements Flow.Processor<T, R> {

    private final Function<? super T, ? extends R> mapper;
    private final AtomicReference<Flow.Subscription> upstream =
            new AtomicReference<>();
    private final AtomicBoolean terminated = new AtomicBoolean();

    MapProcessor(
            Executor executor,
            int bufferCapacity,
            Function<? super T, ? extends R> mapper) {
        super(executor, bufferCapacity);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        if (terminated.get()
                || !upstream.compareAndSet(null, subscription)) {
            subscription.cancel();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        if (terminated.get()) {
            return;
        }

        Flow.Subscription current = upstream.get();
        try {
            R output = Objects.requireNonNull(
                    mapper.apply(item),
                    "mapper must not return null");

            // submit may wait when this publisher's buffer is full.
            submit(output);

            // Request the next input only after the output was accepted.
            if (!terminated.get() && current != null) {
                current.request(1);
            }
        } catch (RuntimeException error) {
            if (current != null) {
                current.cancel();
            }
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }
    }

    @Override
    public void onError(Throwable error) {
        if (terminated.compareAndSet(false, true)) {
            closeExceptionally(error);
        }
    }

    @Override
    public void onComplete() {
        if (terminated.compareAndSet(false, true)) {
            close();
        }
    }
}
```

Đây là một Processor ánh xạ đơn giản với một upstream subscription. SubmissionPublisher quản lý subscription và demand ở output side; lớp Processor quản lý subscription upstream và chỉ request từng input một.

### 3.2. Vì sao chỉ request một input?

Processor request một phần tử tại một thời điểm:

1. Upstream phát một input.
2. Processor biến đổi input.
3. Processor gọi submit(output).
4. Khi output được nhận vào buffer của SubmissionPublisher, Processor request input tiếp theo.

Nếu buffer output đầy, submit có thể chờ. Khi đó Processor chưa request input mới, tạo backpressure về upstream. Việc submit hoàn tất chỉ có nghĩa output đã được tiếp nhận vào publisher buffer; nó không có nghĩa sink đã xử lý hoặc ghi bền vững output.

Đây là cách đơn giản để giới hạn số input mà Processor tự nhận. Nó không có nghĩa toàn graph chỉ có một phần tử đang tồn tại: mỗi SubmissionPublisher có buffer riêng và các stage có thể đang xử lý những phần tử khác nhau.

### 3.3. Giới hạn của ví dụ map processor

Lớp trên phù hợp để học cách nối một graph hữu hạn, nhưng chưa phải implementation Reactive Streams production hoàn chỉnh:

- SubmissionPublisher.submit có thể block thread đang gọi khi buffer đầy.
- Cần subscribe downstream trước khi upstream bắt đầu phát; SubmissionPublisher không lưu item để subscriber đến sau nhận lại.
- Cancellation từ subscriber cuối không tự động được nối ngược qua mọi processor trong lớp demo này.
- Mapper chạy đồng bộ trong callback onNext của upstream.
- Processor minh họa một subscription upstream; cần thiết kế riêng nếu cần nhiều upstream.

Trong runtime production, nên quản lý demand và cancellation xuyên suốt graph, có bounded in-flight cho async mapping và tránh block một executor nhỏ dùng chung cho tất cả stage.

## 4. Processor lọc: một input có thể không tạo output

Filter processor chỉ phát phần tử thỏa predicate. Nếu phần tử bị loại, nó vẫn phải tiếp tục đọc upstream để tìm output tiếp theo đáp ứng demand của downstream.

```java
final class FilterProcessor<T>
        extends SubmissionPublisher<T>
        implements Flow.Processor<T, T> {

    private final Predicate<? super T> predicate;
    private final AtomicReference<Flow.Subscription> upstream =
            new AtomicReference<>();
    private final AtomicBoolean terminated = new AtomicBoolean();

    FilterProcessor(
            Executor executor,
            int bufferCapacity,
            Predicate<? super T> predicate) {
        super(executor, bufferCapacity);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        if (terminated.get()
                || !upstream.compareAndSet(null, subscription)) {
            subscription.cancel();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        if (terminated.get()) {
            return;
        }

        Flow.Subscription current = upstream.get();
        try {
            if (predicate.test(item)) {
                submit(item);
            }

            // Also request another input when the current one was filtered out.
            if (!terminated.get() && current != null) {
                current.request(1);
            }
        } catch (RuntimeException error) {
            if (current != null) {
                current.cancel();
            }
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }
    }

    @Override
    public void onError(Throwable error) {
        if (terminated.compareAndSet(false, true)) {
            closeExceptionally(error);
        }
    }

    @Override
    public void onComplete() {
        if (terminated.compareAndSet(false, true)) {
            close();
        }
    }
}
```

Nếu filter loại bỏ một input, nó không phát output nên downstream chưa tiêu thụ demand. Processor vẫn request input kế tiếp để tìm phần tử phù hợp. Nếu predicate giữ phần tử, submit đưa output vào buffer và buffer tạo giới hạn khi downstream chậm.

## 5. Nối nhiều Processor thành pipeline

Khi mỗi Processor implement cả Publisher và Subscriber, có thể nối chúng bằng subscribe:

```java
source.subscribe(normalize);
normalize.subscribe(filter);
filter.subscribe(enrich);
enrich.subscribe(sink);
```

Mỗi lời gọi tạo một cạnh trong graph:

```mermaid
flowchart LR
    S["SubmissionPublisher<String>"] --> N["MapProcessor<String,String>"]
    N --> F["FilterProcessor<String>"]
    F --> E["MapProcessor<String,String>"]
    E --> K["Subscriber<String>"]
```

Thứ tự subscribe quan trọng trong pipeline hữu hạn. Hãy nối sink và các stage downstream trước khi source bắt đầu submit dữ liệu, để subscriber cuối đã sẵn sàng nhận subscription và request demand.

### 5.1. Ví dụ dữ liệu qua từng stage

Input:

```text
  reactive streams
flow api
  processor
backpressure
x
```

Graph:

1. Normalize: trim và chuyển chữ hoa.
2. Filter: giữ chuỗi có độ dài ít nhất 4.
3. Decorate: thêm prefix FLOW: (chuỗi cố định)

Output:

```text
FLOW: REACTIVE STREAMS
FLOW: FLOW API
FLOW: PROCESSOR
FLOW: BACKPRESSURE
```

Phần tử x bị filter loại bỏ nên không đi đến sink.

## 6. Subscriber cuối và demand

Subscriber cuối yêu cầu một phần tử, xử lý nó rồi mới request phần tử tiếp theo:

```java
final class PrintSubscriber<T> implements Flow.Subscriber<T> {
    private final CountDownLatch completed;
    private Flow.Subscription subscription;

    PrintSubscriber(CountDownLatch completed) {
        this.completed = completed;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        System.out.println("SINK " + item);
        try {
            Thread.sleep(25); // Simulate a slower consumer.
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            subscription.cancel();
            completed.countDown();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("PIPELINE failed: " + error);
        completed.countDown();
    }

    @Override
    public void onComplete() {
        System.out.println("SINK complete");
        completed.countDown();
    }
}
```

Subscriber chỉ request thêm sau khi xử lý xong phần tử hiện tại. Điều này tạo demand rõ ràng ở cuối graph.

### 6.1. Demand được truyền qua từng stage

Với các Processor tuân thủ protocol, demand đi ngược từ sink về source:

```mermaid
sequenceDiagram
    participant S as Source
    participant P1 as Normalize
    participant P2 as Filter
    participant P3 as Enrich
    participant K as Sink
    K->>P3: request(1)
    P3->>P2: request input
    P2->>P1: request input
    P1->>S: request input
    S-->>P1: onNext(raw)
    P1-->>P2: onNext(normalized)
    P2-->>P3: onNext(if accepted)
    P3-->>K: onNext(enriched)
    K->>P3: request(1) after processing
```

Filter có thể cần request nhiều input upstream để tạo một output downstream vì một số input bị loại. Do đó, demand ở hai phía Processor không phải lúc nào cũng bằng nhau.

## 7. Backpressure và buffer giữa các stage

Backpressure ngăn upstream phát dữ liệu nhanh hơn khả năng tiếp nhận của downstream. Một graph có nhiều stage cần kiểm soát cả:

- Demand được yêu cầu từ upstream.
- Số phần tử đang xử lý.
- Buffer của từng publisher.
- Số tác vụ bất đồng bộ đang in-flight.
- Số phần tử đang chờ ghi ở sink.

### 7.1. SubmissionPublisher buffer

SubmissionPublisher giữ buffer riêng cho mỗi subscriber. Constructor nhận maxBufferCapacity; implementation có thể làm tròn capacity thực tế lên lũy thừa hai gần nhất.

submit(item):

- Gửi item đến các subscriber hiện tại.
- Có thể block caller khi subscriber buffer đạt giới hạn.
- Trả về ước lượng độ trễ lớn nhất (maximum lag) của các subscriber.

offer(item, ...):

- Thử gửi mà không chờ buffer có chỗ.
- Cho phép xác định hành vi khi subscriber không nhận kịp, ví dụ bỏ item hoặc thử lại theo handler.
- Nếu dữ liệu không được phép mất, handler phải có chiến lược giữ lại/retry; không được chọn drop tùy tiện.

Buffer hữu hạn chỉ hấp thụ chênh lệch tốc độ trong một khoảng thời gian. Nếu source tiếp tục nhanh hơn sink lâu dài, backpressure phải làm source chậm lại hoặc dữ liệu phải được chuyển sang durable storage.

### 7.2. Cẩn thận khi submit có thể block

Nếu onNext gọi submit và submit block, thread đang xử lý upstream callback cũng bị giữ. Nếu tất cả stage dùng chung một executor nhỏ, nhiều thread có thể cùng block khi buffer đầy; subscriber cần executor đó để tiêu thụ buffer lại không có thread chạy. Đây là thread starvation/deadlock.

Các lựa chọn thiết kế:

- Dùng executor tách biệt cho stage có khả năng block.
- Giới hạn số task và buffer để tránh dồn tải.
- Dùng offer với overflow policy rõ ràng nếu có thể xử lý non-blocking.
- Dùng custom Processor truyền demand trực tiếp thay vì buffer lớn.
- Không thực hiện blocking I/O trong callback onNext.

## 8. Biến đổi bất đồng bộ trong Processor

Processor ánh xạ đồng bộ gọi mapper ngay trong onNext. Nếu cần gọi API bất đồng bộ, mapper có thể trả CompletionStage<R>:

```java
Function<T, CompletionStage<R>> asyncMapper;
```

Nhưng không nên làm đơn giản như sau:

```java
public void onNext(T item) {
    asyncMapper.apply(item).thenAccept(this::submit);
    upstream.request(1);
}
```

Đoạn này request input tiếp theo ngay lập tức và không giới hạn số future đang chạy. Nếu upstream phát nhanh, processor có thể tích lũy hàng triệu future dù output buffer nhỏ.

### 8.1. Giới hạn in-flight

```mermaid
flowchart LR
    U["Upstream"] --> A["Bounded admission window"]
    A --> T1["Async task 1"]
    A --> T2["Async task 2"]
    A --> TN["Async task N"]
    T1 --> Q["Bounded output queue"]
    T2 --> Q
    TN --> Q
    Q --> D["Downstream"]
    D -. "capacity released" .-> A
```

Ví dụ giới hạn 32 task:

- Processor chỉ request thêm input khi còn permit.
- Mỗi input chiếm một permit.
- Khi async transform hoàn tất và output được bàn giao theo contract, permit được trả.
- Khi không còn permit, Processor dừng request upstream.

Phải quyết định permit được trả ở thời điểm nào: khi transform xong, khi output vào buffer hay khi downstream đã xử lý. Mốc càng muộn thì giới hạn outstanding work càng chặt, nhưng có thể giảm throughput.

### 8.2. Ordering khi xử lý song song

Giả sử input đến theo thứ tự A, B, C nhưng async task hoàn tất theo B, C, A. Nếu processor phát output ngay khi từng future hoàn tất, downstream nhận B, C, A.

Nếu cần giữ thứ tự:

- Gắn sequence number cho input.
- Lưu kết quả hoàn tất vào reorder buffer.
- Chỉ phát phần tử có sequence tiếp theo.
- Giới hạn reorder buffer để tránh một task đầu chuỗi chậm làm memory tăng vô hạn.

Nếu không cần ordering toàn cục, có thể partition theo key và chỉ giữ thứ tự trong từng key.

## 9. Error và terminal signal

Processor phải truyền lỗi theo graph:

```mermaid
flowchart TD
    P["Processor"] -->|"onNext"| D["Downstream"]
    P -->|"onComplete"| C["Downstream complete"]
    P -->|"onError(error)"| E["Downstream error"]
```

### 9.1. Lỗi trong mapper

Nếu mapper ném exception:

1. Ngừng nhận thêm input.
2. Cancel upstream subscription.
3. Gọi closeExceptionally(error) hoặc downstream.onError(error).
4. Giải phóng resource và dừng task liên quan khi có thể.

Không được nuốt exception rồi tiếp tục phát dữ liệu như thể phần tử đã xử lý thành công.

### 9.2. Lỗi từ upstream

Nếu upstream gọi onError, Processor phải truyền terminal error đến downstream. Không được gọi onComplete sau onError.

### 9.3. Complete

Khi upstream gọi onComplete, Processor không còn input mới. Nó cần:

- Chờ các async task đang in-flight nếu có.
- Phát hết output đã được chấp nhận.
- Flush/commit sink theo semantics của graph.
- Sau đó mới gửi onComplete downstream.

Một AsyncProcessor gửi onComplete ngay khi upstream complete trong khi future còn chạy sẽ làm mất output.

### 9.4. Cancellation

Khi downstream cancel:

- Processor ngừng request upstream.
- Gọi cancel() trên upstream subscription.
- Hủy hoặc đánh dấu bỏ các task async đang chạy nếu adapter hỗ trợ.
- Giải phóng queue và resource.
- Không phát thêm onNext sau cancellation.

Flow cancellation là tín hiệu hợp tác. Nó không thể tự rollback side effect đã gửi đến API hoặc database. Những operation có side effect cần idempotency hoặc compensation.

## 10. Broadcast và work sharing

Một Publisher có thể có nhiều subscriber. Với SubmissionPublisher, mỗi subscriber có buffer và nhận bản sao của các item được submit:

```mermaid
flowchart TD
    P["Publisher"] --> A["Subscriber A"]
    P --> B["Subscriber B"]
    P --> C["Subscriber C"]
```

Đây là **broadcast/fan-out**, không phải work sharing. Nếu có ba subscriber, mỗi subscriber có thể nhận cùng một event.

Nếu mục tiêu là chia mỗi event cho đúng một worker trong nhóm, cần cơ chế competing consumers, partitioning hoặc broker consumer group. Không nên tạo nhiều subscriber rồi giả định Flow sẽ tự chia tải giữa họ.

### 10.1. Slow subscriber

Một subscriber chậm có thể làm buffer riêng của nó đầy. Với submit, publisher có thể bị block bởi subscriber chậm nhất. Với offer, ứng dụng có thể áp dụng overflow policy nhưng phải cân nhắc dữ liệu bị mất.

Do đó, khi broadcast đến nhiều nhánh:

- Đánh giá nhánh nào bắt buộc và nhánh nào optional.
- Tách tài nguyên hoặc buffer cho nhánh có latency khác nhau.
- Có policy rõ khi một nhánh không theo kịp.
- Không để nhánh analytics làm nghẽn nhánh giao dịch nếu nghiệp vụ cho phép tách.

## 11. Ví dụ Java 17: nối Source, Map, Filter và Sink

Ví dụ hoàn chỉnh:

- SubmissionPublisher<String> làm source.
- MapProcessor<String,String> chuẩn hóa chuỗi.
- FilterProcessor<String> giữ chuỗi đủ độ dài.
- Một MapProcessor<String,String> thêm prefix.
- PrintSubscriber<String> tiêu thụ output và request từng phần tử.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;
import java.util.function.Predicate;

public class FlowProcessorPipelineDemo {
    static final class MapProcessor<T, R>
            extends SubmissionPublisher<R>
            implements Flow.Processor<T, R> {

        private final Function<? super T, ? extends R> mapper;
        private final AtomicReference<Flow.Subscription> upstream =
                new AtomicReference<>();
        private final AtomicBoolean terminated = new AtomicBoolean();

        MapProcessor(
                ExecutorService executor,
                int capacity,
                Function<? super T, ? extends R> mapper) {
            super(executor, capacity);
            this.mapper = Objects.requireNonNull(mapper);
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (terminated.get()
                    || !upstream.compareAndSet(null, subscription)) {
                subscription.cancel();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            if (terminated.get()) {
                return;
            }

            Flow.Subscription current = upstream.get();
            try {
                R output = Objects.requireNonNull(
                        mapper.apply(item), "mapper returned null");
                submit(output);
                if (!terminated.get() && current != null) {
                    current.request(1);
                }
            } catch (RuntimeException error) {
                if (current != null) {
                    current.cancel();
                }
                if (terminated.compareAndSet(false, true)) {
                    closeExceptionally(error);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }

        @Override
        public void onComplete() {
            if (terminated.compareAndSet(false, true)) {
                close();
            }
        }
    }

    static final class FilterProcessor<T>
            extends SubmissionPublisher<T>
            implements Flow.Processor<T, T> {

        private final Predicate<? super T> predicate;
        private final AtomicReference<Flow.Subscription> upstream =
                new AtomicReference<>();
        private final AtomicBoolean terminated = new AtomicBoolean();

        FilterProcessor(
                ExecutorService executor,
                int capacity,
                Predicate<? super T> predicate) {
            super(executor, capacity);
            this.predicate = Objects.requireNonNull(predicate);
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (terminated.get()
                    || !upstream.compareAndSet(null, subscription)) {
                subscription.cancel();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            if (terminated.get()) {
                return;
            }

            Flow.Subscription current = upstream.get();
            try {
                if (predicate.test(item)) {
                    submit(item);
                }
                if (!terminated.get() && current != null) {
                    current.request(1);
                }
            } catch (RuntimeException error) {
                if (current != null) {
                    current.cancel();
                }
                if (terminated.compareAndSet(false, true)) {
                    closeExceptionally(error);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }

        @Override
        public void onComplete() {
            if (terminated.compareAndSet(false, true)) {
                close();
            }
        }
    }

    static final class PrintSubscriber<T> implements Flow.Subscriber<T> {
        private final CountDownLatch completed;
        private Flow.Subscription subscription;

        PrintSubscriber(CountDownLatch completed) {
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            System.out.println("SINK " + item);
            try {
                Thread.sleep(25);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                subscription.cancel();
                completed.countDown();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("PIPELINE failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("SINK complete");
            completed.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try (SubmissionPublisher<String> source =
                     new SubmissionPublisher<>(executor, 8);
             MapProcessor<String, String> normalize =
                     new MapProcessor<>(
                             executor, 8,
                             value -> value.trim().toUpperCase(Locale.ROOT));
             FilterProcessor<String> keepLong =
                     new FilterProcessor<>(
                             executor, 8,
                             value -> value.length() >= 4);
             MapProcessor<String, String> decorate =
                     new MapProcessor<>(
                             executor, 8,
                             value -> "FLOW: " + value)) {

            CountDownLatch completed = new CountDownLatch(1);

            // Connect downstream first, then upstream.
            decorate.subscribe(new PrintSubscriber<>(completed));
            keepLong.subscribe(decorate);
            normalize.subscribe(keepLong);
            source.subscribe(normalize);

            source.submit("  reactive streams  ");
            source.submit("flow api");
            source.submit("  processor  ");
            source.submit("backpressure");
            source.submit("x");
            source.close();

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Pipeline timed out");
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

Lưu thành FlowProcessorPipelineDemo.java, biên dịch và chạy trên JDK 17+:

```text
javac FlowProcessorPipelineDemo.java
java FlowProcessorPipelineDemo
```

Kết quả dự kiến:

```text
SINK FLOW: REACTIVE STREAMS
SINK FLOW: FLOW API
SINK FLOW: PROCESSOR
SINK FLOW: BACKPRESSURE
SINK complete
```

Các stage giữ thứ tự phần tử của source trong ví dụ này. Thời điểm callback và thread thực thi có thể khác nhau.

### Phân tích ví dụ

- SubmissionPublisher phát dữ liệu ban đầu và buffer tối đa theo cấu hình cho mỗi subscriber.
- MapProcessor chuẩn hóa hoặc thêm prefix, đồng thời chuyển onError/onComplete xuống output publisher.
- FilterProcessor loại item không đạt predicate và tiếp tục request upstream để tìm item tiếp theo.
- PrintSubscriber request một item, xử lý rồi mới request item kế tiếp.
- Mỗi processor request một input tại một thời điểm; submit tạo thêm giới hạn khi output buffer đầy.
- Các subscriber được nối trước khi source submit để tránh phát dữ liệu trước khi graph sẵn sàng.

Ví dụ dùng một executor chung và submit có thể block. Với tải lớn hoặc subscriber chậm, production nên đánh giá thread starvation; có thể tách executor theo stage hoặc triển khai processor truyền demand trực tiếp. Demo cũng không truyền cancellation từ subscriber cuối ngược qua mọi processor; đây là phần cần bổ sung trong runtime thực tế.

## 12. Kiểm thử Processor

### Kiểm thử mapping

- Input hợp lệ tạo output đúng.
- Mapper không trả null.
- Mapper ném exception thì downstream nhận onError.
- Không có output nào phát sau terminal signal.

### Kiểm thử filter

- Phần tử thỏa predicate được phát.
- Phần tử không thỏa predicate không được phát.
- Filter vẫn request upstream tiếp khi loại phần tử.
- Source complete vẫn truyền complete dù không có output nào.

### Kiểm thử demand/backpressure

- Subscriber request 1 thì chỉ nhận tối đa một phần tử trước khi request tiếp.
- Processor không request upstream khi không còn capacity.
- Buffer đầy không làm mất dữ liệu ngoài policy đã định.
- Slow subscriber không khiến queue tăng vô hạn.

### Kiểm thử lỗi và cancellation

- Upstream error được truyền xuống downstream.
- Mapper lỗi làm upstream bị cancel.
- Downstream cancel làm source ngừng phát trong implementation production.
- Task async đang chạy được cancel hoặc đánh dấu bỏ kết quả nếu adapter hỗ trợ.
- Complete chỉ phát sau khi output đang chờ đã được xử lý theo contract.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Processor chỉ implement onNext mà bỏ qua terminal signal | Graph không biết khi nào kết thúc hoặc thất bại | Triển khai đủ lifecycle |
| Không lưu/cancel upstream subscription | Không điều khiển được source | Quản lý subscription và propagate cancel |
| Phát output vượt demand | Vi phạm Flow protocol | Theo dõi demand và chỉ phát khi được phép |
| Filter loại item nhưng không request thêm | Pipeline dừng dù source còn dữ liệu | Tiếp tục request khi item bị loại |
| Async transform không giới hạn future | In-flight và memory tăng vô hạn | Bounded admission window |
| submit block trên executor dùng chung nhỏ | Thread starvation/deadlock | Tách executor hoặc dùng flow control không block |
| Gọi onComplete ngay khi upstream complete dù task còn chạy | Mất output đang xử lý | Drain in-flight trước terminal signal |
| Nhầm broadcast với work sharing | Mỗi subscriber nhận bản sao, không chia việc | Dùng partition/consumer group khi cần competing consumers |
| Không xử lý mapper trả null | Vi phạm Flow contract | Reject null và phát onError |
| Không kiểm tra ordering | Output đảo thứ tự khi xử lý song song | Sequence và bounded reorder buffer |

## 14. Bài tập áp dụng

### Bài 1 — Thiết kế MapProcessor

Tạo Processor nhận Integer và phát String theo format value=<n>. Cần xử lý thế nào nếu mapper ném exception?

**Gợi ý:** Hủy upstream subscription, phát onError đến downstream và không phát thêm output.

### Bài 2 — Filter và demand

Giả sử filter truyền demand chính xác và không prefetch. Subscriber request 2 output. Source phát lần lượt A, x, B, C, trong đó x bị filter loại. Processor cần tiêu thụ tối thiểu bao nhiêu input để đáp ứng demand?

**Gợi ý:** Nó cần tiếp tục đọc qua phần tử bị loại; để tạo hai output A và B, phải tiêu thụ tối thiểu ba input. Processor dùng SubmissionPublisher trong ví dụ có thể prefetch thêm đến khi buffer đầy, nên hành vi đó khác với demand propagation chính xác.

### Bài 3 — Nối graph

Một pipeline gồm parse JSON, validate, enrich và persist. Hãy xác định kiểu input/output của từng Processor và vị trí Sink.

**Gợi ý:** Mỗi cạnh nên có kiểu cụ thể, ví dụ Processor<String, RawOrder>, Processor<RawOrder, ValidOrder>, Processor<ValidOrder, EnrichedOrder> rồi Sink<EnrichedOrder>.

### Bài 4 — Async Processor

Một processor gọi API mất trung bình 200 ms. Source phát 5.000 event/s. Nếu mỗi input tạo một future mà không giới hạn, điều gì xảy ra?

**Gợi ý:** Future và request in-flight tăng nhanh, tiêu thụ memory và có thể vượt quota API. Cần bounded concurrency và demand propagation.

### Bài 5 — Ordering

Ba input có sequence 1, 2, 3 hoàn tất theo thứ tự 2, 3, 1. Downstream yêu cầu thứ tự gốc. Cần cơ chế gì?

**Gợi ý:** Sequence number và reorder buffer bounded; chỉ phát sequence tiếp theo.

### Bài 6 — Broadcast

Một publisher có hai subscriber: billing và analytics. Cả hai đều nhận mỗi event. Nếu muốn chia mỗi event cho một trong hai worker thì có thể chỉ thêm subscriber không?

**Gợi ý:** Không. Flow publisher broadcast đến từng subscriber; work sharing cần partition hoặc competing-consumer mechanism.

## 15. Checklist tạo và nối Processor

Trước khi đưa Processor vào graph, hãy xác định:

1. Input/output type của Processor là gì?
2. Nó là map, filter, flat-map, aggregate hay join?
3. Có một upstream và một downstream hay nhiều nhánh?
4. Subscription upstream được lưu và chỉ nhận một lần chưa?
5. Demand downstream được chuyển thành request upstream ra sao?
6. Buffer và in-flight limit có hữu hạn không?
7. Mapper đồng bộ hay bất đồng bộ?
8. Nếu async, permit được trả ở thời điểm nào?
9. Ordering cần giữ toàn cục hay theo key?
10. onError, onComplete và cancellation được truyền thế nào?
11. Resource và executor thuộc owner nào?
12. Slow subscriber hoặc buffer đầy có policy gì?
13. Broadcast có đúng mục tiêu hay cần work sharing?
14. Có test demand, mapper error, cancellation và terminal ordering không?

## 16. Tổng kết

Flow.Processor<T,R> là một node vừa nhận T từ upstream, vừa phát R đến downstream. Để nối các stage đúng cách, Processor phải quản lý subscription, demand, biến đổi dữ liệu, terminal signal và cancellation. SubmissionPublisher giúp triển khai output side với buffer hữu hạn; Processor có thể kết hợp nó với mapper hoặc predicate để tạo các node map/filter.

Khi graph có nhiều stage, demand đi ngược từ sink về source còn dữ liệu đi xuôi qua từng Processor. Filter có thể cần đọc nhiều input để tạo một output; async transform cần bounded in-flight và quy tắc ordering; sink chậm cần backpressure thay vì queue vô hạn.

Một pipeline Flow tốt không chỉ nối được các subscribe call. Nó phải giữ **protocol correctness, bounded buffering, failure propagation và cancellation** xuyên suốt graph.
