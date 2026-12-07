# SubmissionPublisher, Executor và bộ đệm cho bên nhận

Trong Java Flow API, **SubmissionPublisher** là một publisher có sẵn trong JDK để phát dữ liệu bất đồng bộ tới nhiều subscriber. Nó nhận một **Executor** để thực thi callback của subscriber và duy trì buffer riêng cho từng subscriber. Cách kết hợp này giúp tách producer khỏi consumer, hấp thụ burst ngắn và áp dụng backpressure khi bên nhận xử lý chậm.

Tuy nhiên, ba cơ chế cần được hiểu riêng:

- **Demand** cho biết subscriber sẵn sàng nhận bao nhiêu phần tử qua **Subscription.request(n)**.
- **Subscriber buffer** giữ những phần tử đã submit nhưng subscriber chưa tiêu thụ.
- **Executor** quyết định callback được chạy trên thread nào và có đủ năng lực dispatch hay không.

Đặt buffer lớn không làm subscriber xử lý nhanh hơn. Tăng số thread cũng không thay thế demand. Nếu producer phát dữ liệu lâu dài nhanh hơn consumer, hệ thống vẫn cần điều tiết, từ chối hoặc lưu dữ liệu bền vững.

Bài học thuộc chương **Flow và Reactive Streams** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào cách cấu hình SubmissionPublisher, lựa chọn Executor, hiểu buffer theo từng subscriber, chọn submit hay offer, và xử lý subscriber chậm trong pipeline.

## 1. Flow API trong Java

Từ Java 9, java.util.concurrent.Flow cung cấp các interface tương ứng với mô hình Reactive Streams:

| Interface | Vai trò |
| --- | --- |
| Flow.Publisher<T> | Phát các phần tử kiểu T cho subscriber |
| Flow.Subscriber<T> | Nhận subscription, phần tử, lỗi và tín hiệu hoàn tất |
| Flow.Subscription | Điều khiển demand và cancellation |
| Flow.Processor<T,R> | Vừa là subscriber của T, vừa là publisher của R |

Luồng tín hiệu cơ bản:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(n)
    P->>S: onNext(item) x tối đa n
    S->>P: request(m)
    P->>S: onNext(item) x tối đa m
    P->>S: onComplete() hoặc onError(error)
```

Subscriber chỉ được nhận tối đa số phần tử đã yêu cầu và chưa tiêu thụ. Publisher có thể phát ít hơn demand hiện tại nếu chưa có dữ liệu.

### Vì sao cần demand?

Giả sử source tạo 10.000 event/giây, nhưng subscriber chỉ xử lý được 2.000 event/giây. Nếu publisher phát tất cả mà không có cơ chế điều tiết, dữ liệu chờ sẽ tích tụ trong memory hoặc queue của executor.

Reactive Streams cho phép subscriber yêu cầu số phần tử mà nó có khả năng xử lý. Khi capacity được giải phóng, subscriber có thể request thêm. Demand là một hợp đồng điều khiển luồng dữ liệu, không phải số thread hoặc số CPU core.

## 2. Hợp đồng của Subscriber và Subscription

Một subscriber nhận bốn loại callback:

- **onSubscribe(subscription):** publisher cấp subscription; subscriber quyết định request hoặc cancel.
- **onNext(item):** nhận một phần tử theo demand.
- **onError(error):** kết thúc do lỗi.
- **onComplete():** publisher hoàn tất bình thường.

### Quy tắc quan trọng

1. onSubscribe được gọi trước các callback tín hiệu khác.
2. onNext chỉ được phát theo demand còn lại.
3. onError hoặc onComplete là terminal signal; sau đó không phát thêm onNext.
4. cancel() yêu cầu publisher ngừng gửi dữ liệu cho subscription đó.
5. request(n) phải dùng số dương; request không hợp lệ dẫn tới xử lý lỗi theo Reactive Streams contract.
6. Callback của cùng một subscriber phải được tuần tự hóa; publisher không gọi đồng thời các tín hiệu của cùng subscriber.

### Subscriber phải tự quyết định khi nào request thêm

Nếu subscriber gọi request(Long.MAX_VALUE), nó biểu thị demand không giới hạn. Điều này tiện cho consumer luôn có khả năng nhận dữ liệu, nhưng có thể khiến buffer và downstream work tăng nếu callback thực tế chậm hoặc đẩy tiếp sang một queue khác.

Với workload cần kiểm soát, nên request theo batch nhỏ hoặc chỉ request phần tử tiếp theo sau khi xử lý xong phần tử hiện tại.

## 3. SubmissionPublisher là gì?

SubmissionPublisher<T> là implementation của Flow.Publisher<T> và AutoCloseable. Nó hỗ trợ:

- Nhiều subscriber cùng đăng ký;
- Phát item bất đồng bộ qua một Executor;
- Buffer riêng cho mỗi subscriber;
- Demand/backpressure qua Flow.Subscription;
- Hai cách phát chính là submit và offer;
- Đóng publisher bình thường hoặc kết thúc bằng lỗi;
- Theo dõi một số thông tin về subscriber, demand và lag.

### Broadcast, không phải competing consumers

Khi có ba subscriber A, B và C đang đăng ký, mỗi item được submit sẽ được đưa tới cả ba subscriber. Đây là fan-out/broadcast. Nó không phân chia item để mỗi item chỉ tới một consumer như competing-consumer queue.

```mermaid
flowchart TD
    P["SubmissionPublisher"] --> BA["Buffer for subscriber A"]
    P --> BB["Buffer for subscriber B"]
    P --> BC["Buffer for subscriber C"]
    BA --> A["Subscriber A"]
    BB --> B["Subscriber B"]
    BC --> C["Subscriber C"]
```

Mỗi subscriber có tốc độ xử lý và demand riêng. Một subscriber chậm có thể đầy buffer riêng dù hai subscriber còn lại xử lý nhanh.

### Publisher không replay lịch sử

SubmissionPublisher không phải event store. Subscriber mới nhận những item được phát sau khi đăng ký theo semantics của publisher; nó không tự phát lại toàn bộ lịch sử trước đó. Nếu cần replay, retention hoặc consumer offset độc lập, hãy dùng broker/log bền vững hoặc một publisher được xây trên nguồn lưu trữ có replay.

## 4. Kiến trúc: buffer, demand và Executor

Một cách nhìn hữu ích là phân tách data path và execution path:

```mermaid
flowchart LR
    PR["Producer"] --> SP["SubmissionPublisher"]
    SP --> A["Subscriber A buffer"]
    SP --> B["Subscriber B buffer"]
    A --> EA["Executor dispatch"]
    B --> EB["Executor dispatch"]
    EA --> SA["Subscriber A callback"]
    EB --> SB["Subscriber B callback"]
    SA -->|request more| SP
    SB -->|request more| SP
```

Sơ đồ khái niệm trên cho thấy buffer thuộc về subscriber, còn executor chịu trách nhiệm chạy callback. Trong implementation thực tế, một executor có thể được dùng chung cho nhiều subscriber; không nhất thiết mỗi subscriber có một executor riêng.

### Ba giới hạn khác nhau

| Thành phần | Giới hạn gì? | Không giới hạn được |
| --- | --- | --- |
| Subscriber buffer | Số item chờ cho subscriber | Thời gian xử lý callback |
| Subscription demand | Số item publisher được phép phát thêm | Số thread thực thi |
| Executor/thread pool | Số callback/task chạy đồng thời và nơi chạy | Số item mà producer cố submit nếu buffer/queue khác không giới hạn |

Nếu executor có queue riêng, tổng buffering còn gồm cả queue đó. Một hệ thống có subscriber buffer 128 item nhưng executor queue không giới hạn vẫn có thể tích tụ công việc ở executor.

## 5. Buffer riêng cho từng subscriber

SubmissionPublisher tạo một buffer cho mỗi subscriber. Constructor cho phép truyền maxBufferCapacity; giá trị này là capacity tối đa được yêu cầu cho từng subscriber buffer. JDK có thể điều chỉnh capacity nội bộ theo ràng buộc triển khai; hãy dùng `getMaxBufferCapacity()` để kiểm tra capacity publisher báo cáo và không coi nó là một byte budget chính xác.

Ví dụ:

```java
Executor executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 64);
```

Với ba subscriber, có ba buffer subscriber độc lập, mỗi buffer có capacity cấu hình tương ứng. Nếu mỗi event trung bình 2 KB, ba buffer đầy có thể giữ xấp xỉ 3 × 64 × 2 KB payload, chưa tính object overhead, reference, queue metadata và dữ liệu downstream.

### Buffer đầy khi subscriber chậm

Một subscriber có thể chậm vì:

- Xử lý CPU lâu;
- Gọi API/database blocking trong onNext;
- Chỉ request thêm sau một batch lớn;
- Executor bị bão hòa;
- Consumer downstream có queue riêng đã đầy.

Khi buffer subscriber đầy, publisher phải áp dụng semantics của phương thức phát: submit có thể chờ capacity; offer có thể drop item cho subscriber bị đầy hoặc gọi drop handler.

### Buffer quá nhỏ và quá lớn

| Cấu hình | Hệ quả |
| --- | --- |
| Quá nhỏ | Producer dễ bị chặn hoặc offer dễ drop khi có burst |
| Quá lớn | Tăng memory, queue wait và nguy cơ xử lý item hết deadline |
| Phù hợp | Hấp thụ burst ngắn trong giới hạn latency và memory đã chọn |

Buffer là bộ đệm cho chênh lệch tốc độ tạm thời. Nó không thể làm throughput dài hạn của consumer vượt tốc độ xử lý thật.

### Ước lượng buffer theo burst

Giả sử subscriber có thể xử lý 4.000 item/giây, producer có burst 6.000 item/giây kéo dài 100 ms. Phần chênh lệch tích tụ xấp xỉ:

\[
buffer\ needed \approx (6000 - 4000) \times 0.1 = 200\ items
\]

Đây là ước lượng lý tưởng cho một burst đơn giản. Khi chọn capacity còn phải xét burst lặp lại, service-time variance, demand batch, memory budget và queue ở các stage khác.

## 6. Executor thực thi callback của subscriber

Constructor của SubmissionPublisher nhận Executor:

```java
Executor executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 128);
```

Executor được dùng để dispatch các tín hiệu tới subscriber, bao gồm onSubscribe, onNext, onError và onComplete theo lifecycle của subscription.

### Dùng chung pool hay tách pool?

Một pool dùng chung giúp quản lý ít resource hơn, nhưng subscriber callback chậm có thể chiếm worker và ảnh hưởng subscriber khác. Tách pool theo workload có thể cô lập latency, nhưng làm tăng số thread, queue và complexity.

| Kiểu executor | Ưu điểm | Rủi ro |
| --- | --- | --- |
| ForkJoinPool.commonPool() | Không cần tự tạo pool | Có thể tranh chấp với tác vụ async khác trong JVM |
| Fixed thread pool | Số worker dễ dự đoán | Queue mặc định của factory không phải bounded queue |
| ThreadPoolExecutor tùy chỉnh | Kiểm soát worker, queue và rejection | Cần thiết kế saturation/rejection cẩn thận |
| Direct executor (Runnable::run) | Không cần thread pool riêng | Callback có thể chạy ngay trên thread submit/subscribe và block producer |

### Tránh callback blocking

onNext không nên làm công việc blocking lâu nếu publisher dùng chung executor. Nếu phải gọi service blocking, hãy chuyển phần việc đó sang executor/adapter phù hợp và giữ giới hạn in-flight. Nhưng việc đẩy mọi item sang một queue mới không giới hạn chỉ chuyển overload sang chỗ khác.

### Direct executor có thể làm mất tính bất đồng bộ

Executor Runnable::run thực thi command ngay trong thread gọi execute. Nếu dùng với SubmissionPublisher, callback có thể chạy đồng bộ trong luồng submit/subscribe. Điều này hữu ích cho test đơn giản nhưng không mô phỏng dispatch bất đồng bộ và có thể gây reentrancy hoặc block producer.

## 7. Cấu hình SubmissionPublisher

Các constructor thường dùng:

```java
SubmissionPublisher<Event> defaultPublisher =
    new SubmissionPublisher<>();

SubmissionPublisher<Event> configuredPublisher =
    new SubmissionPublisher<>(executor, 128);

SubmissionPublisher<Event> monitoredPublisher =
    new SubmissionPublisher<>(
        executor,
        128,
        (subscriber, error) ->
            logger.error("Subscriber callback failed", error)
    );
```

Ý nghĩa:

- Constructor mặc định dùng `ForkJoinPool.commonPool()` và buffer capacity mặc định từ `Flow.defaultBufferSize()`.
- Constructor thứ hai cho phép chỉ định executor và maximum buffer capacity.
- Constructor thứ ba thêm handler để nhận lỗi phát sinh khi subscriber callback ném exception.

SubmissionPublisher không sở hữu lifecycle của executor mà caller truyền vào. Đóng publisher không đồng nghĩa shutdown executor dùng chung. Thành phần tạo executor phải xác định ai chịu trách nhiệm đóng pool.

### Đặt tên thread

Thread factory có tên giúp quan sát callback trong thread dump và log:

```java
AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task ->
    new Thread(task, "flow-subscriber-" + sequence.incrementAndGet());

ExecutorService executor = Executors.newFixedThreadPool(4, factory);
```

Trong production, cần đặt tên phân biệt pool/role, quản lý uncaught exception handler nếu cần và có quy trình shutdown.

## 8. Demand và cách subscriber điều khiển tốc độ

Subscriber gọi request(n) trên subscription để cấp thêm demand. Mỗi onNext tiêu thụ một đơn vị demand.

### Request từng item

```java
final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        process(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
```

Đây là skeleton minh họa; các hàm process, report và finish thuộc ứng dụng. Request thêm sau khi xử lý xong giúp giới hạn số item mà subscriber nhận trước mỗi lần hoàn tất.

### Request theo batch

```java
final class BatchSubscriber<T> implements Flow.Subscriber<T> {
    private static final long BATCH_SIZE = 32;
    private Flow.Subscription subscription;
    private long remaining;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        requestNextBatch();
    }

    @Override
    public void onNext(T item) {
        process(item);
        remaining--;
        if (remaining == 0) {
            requestNextBatch();
        }
    }

    private void requestNextBatch() {
        remaining = BATCH_SIZE;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
```

Batch demand giảm số lần gọi request và có thể tăng throughput. Nhưng batch lớn làm tăng số item được publisher phép gửi trước khi subscriber cần cấp demand mới. Hãy chọn batch dựa trên khả năng xử lý và buffer budget.

### Demand không phải acknowledgement bền vững

request(n) chỉ báo khả năng nhận thêm item theo Reactive Streams. Nó không tự xác nhận item đã được ghi database hoặc commit offset. Nếu cần delivery guarantee, ack, replay hoặc exactly-once semantics, phải thiết kế thêm ở source/sink hoặc dùng broker/transaction phù hợp.

## 9. submit: phát item và chờ capacity

Phương thức **submit(item)** gửi item tới các subscriber hiện tại. Nếu một hoặc nhiều subscriber chưa tiêu thụ hết item trước đó và buffer không còn chỗ, submit có thể block producer cho tới khi có capacity. Nếu subscriber không request thêm, buffer có thể không bao giờ được giải phóng và producer có thể chờ vô thời hạn. Không gọi nó trên event loop hoặc thread điều phối cần tiếp tục chạy callback.

```java
try (SubmissionPublisher<String> publisher =
         new SubmissionPublisher<>(executor, 32)) {
    publisher.subscribe(new PrintSubscriber());

    for (int i = 0; i < 100; i++) {
        int estimatedLag = publisher.submit("event-" + i);
        System.out.println("estimated lag = " + estimatedLag);
    }
}
```

Giá trị trả về là ước lượng maximum lag trên các subscriber hiện tại sau lần submit, không phải acknowledgement cho từng subscriber và cũng không phải số byte đang nằm trong buffer.

### Khi nào submit phù hợp?

- Producer có thể block an toàn khi downstream thiếu capacity;
- Không được phép âm thầm bỏ item;
- Producer chạy trên thread chuyên dụng, không phải event loop hoặc thread điều phối;
- Hệ thống chấp nhận tốc độ producer bị giới hạn bởi subscriber chậm nhất.

### submit có thể làm nghẽn producer

Nếu producer gọi submit trong thread xử lý HTTP request, event loop hoặc callback của một executor nhỏ, việc chờ buffer có thể giữ thread quan trọng. Nếu producer và subscriber callback còn dùng chung một pool, nhiều producer thread bị block có thể làm executor không còn worker để subscriber tiêu thụ buffer.

Không gọi submit blocking từ chính executor thread cần thiết để dispatch subscriber callback nếu có thể tạo vòng starvation. Dùng dedicated producer thread, pull source hoặc offer với policy rõ ràng.

### Submit không phải durable publish

Item chỉ được giữ trong bộ nhớ của publisher và subscriber buffer. Nếu process crash, item chưa được xử lý có thể mất. Với dữ liệu cần durability, phải ghi vào broker/log hoặc storage bền vững trước khi xác nhận nhận dữ liệu.

## 10. offer: thử phát và xử lý drop

**offer(item, onDrop)** thử đưa item vào buffer của các subscriber hiện tại mà không chờ vô hạn. Khi buffer của một subscriber không nhận được item, drop handler được gọi để quyết định có thử lại hay bỏ item cho subscriber đó.

```java
AtomicLong dropped = new AtomicLong();

int lag = publisher.offer(
    event,
    (subscriber, item) -> {
        dropped.incrementAndGet();
        return false; // Do not retry; drop for this subscriber.
    }
);

if (lag < 0) {
    System.out.println("At least one subscriber dropped an item");
}
```

Kết quả âm cho biết đã xảy ra drop ở ít nhất một subscriber; giá trị trả về là estimate, không nên dùng như counter chính xác để đối soát. Hãy tự đếm drop trong handler và gắn metric theo subscriber/workload nếu cần.

### Drop là theo subscriber

Publisher fan-out item tới nhiều subscriber. Nếu subscriber A đầy buffer nhưng B còn chỗ, cùng một lần offer có thể drop item cho A và vẫn giao item cho B. Vì vậy, một item không nhất thiết bị mất với mọi subscriber khi offer báo có drop.

### Drop handler trả về true hoặc false

- Trả về **true** yêu cầu offer thử lại việc thêm item cho subscriber đó; có thể được gọi lại nếu buffer vẫn chưa có chỗ.
- Trả về **false** chấp nhận drop item cho subscriber đó.

Drop handler nên nhanh, không block và không gọi lại offer trên cùng publisher theo cách gây recursion. Nếu handler trả true liên tục trong lúc consumer không tiến triển, producer có thể tiêu tốn CPU để retry mà không cải thiện throughput.

### Offer có timeout

Overload có timeout cho phép chờ capacity trong một khoảng hữu hạn:

```java
int lag = publisher.offer(
    event,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, item) -> false
);

if (lag < 0) {
    recordDrop(event);
}
```

Ở đây producer có thể chờ tối đa khoảng thời gian cấu hình cho capacity, sau đó drop theo handler. Chọn timeout dựa trên latency budget của producer; không dùng timeout dài đến mức làm nghẽn thread ingress.

### Chọn submit hay offer

| Nhu cầu | Phương thức | Điều phải xử lý |
| --- | --- | --- |
| Không chấp nhận drop và producer có thể chờ | submit | Block time, thread ownership và shutdown |
| Không muốn block producer | offer(item, onDrop) | Drop metric và policy theo subscriber |
| Chờ ngắn rồi drop | offer(item, timeout, unit, onDrop) | Timeout, drop count và retry policy |
| Cần durability/replay | Durable broker trước, rồi publish | Offset, acknowledgement và recovery |

Không chọn offer chỉ vì nó không block. Nếu drop làm mất event nghiệp vụ, phải có policy lưu bền vững hoặc retry phù hợp.

## 11. Subscriber chậm và hiệu ứng slowest consumer

Mỗi subscriber có buffer riêng nhưng producer phát item tới tất cả subscriber hiện tại. Khi một subscriber không request hoặc callback xử lý chậm, buffer của nó sẽ đầy trước các subscriber nhanh.

```mermaid
flowchart TD
    P["Producer"] --> SP["SubmissionPublisher"]
    SP --> FA["Fast subscriber buffer"]
    SP --> SA["Slow subscriber buffer"]
    FA --> F["Fast consumer"]
    SA --> S["Slow consumer"]
    F -->|Consumes quickly| FA
    S -->|Consumes slowly| SA
```

Với submit, buffer chậm có thể làm producer chờ capacity, ảnh hưởng tốc độ phát chung. Với offer, publisher có thể drop cho subscriber chậm trong khi subscriber nhanh vẫn nhận item.

### Chọn semantics theo subscriber

| Subscriber | Có thể drop? | Cách xử lý gợi ý |
| --- | --- | --- |
| Audit/event nghiệp vụ | Thường không | Durable log hoặc publisher riêng có policy giữ dữ liệu |
| Dashboard realtime | Có thể cho phép | Offer/drop có metric, giữ dữ liệu mới nhất nếu phù hợp |
| Alerting | Tùy mức độ nghiêm trọng | Buffer đủ, durable handoff hoặc fail rõ khi quá tải |
| Analytics sampling | Có thể lấy mẫu | Drop/sample theo policy có thể quan sát |
| Sink ghi dữ liệu | Thường không | Backpressure, retry budget và durable offset |

Nếu hai subscriber có SLA rất khác nhau, có thể tách thành hai pipeline hoặc hai publisher downstream từ durable source. Một subscriber dashboard chậm không nên làm chặn đường ghi dữ liệu quan trọng nếu semantics và kiến trúc cho phép cô lập.

### Tách subscriber không xóa chi phí fan-out

Mỗi subscriber mới thêm một buffer và một luồng callback. Nhiều subscriber làm tăng memory, dispatch task và số lần xử lý. Nếu nhiều subscriber cần cùng phép biến đổi đắt tiền, cân nhắc tạo một shared upstream stage rồi fan-out kết quả, hoặc materialize kết quả ở một nơi phù hợp.

## 12. Subscriber callback và xử lý lỗi

Subscriber cần xử lý đủ lifecycle, đặc biệt là lỗi trong onNext:

```java
final class LoggingSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(16);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
        } catch (RuntimeException error) {
            subscription.cancel();
            report(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        flush();
    }
}
```

Đây là skeleton; cách request tiếp cần gắn với xử lý hoàn tất thực tế. Nếu xử lý đồng bộ và subscriber muốn duy trì batch 16, sau khi xử lý batch cần request thêm. Nếu callback tự ném exception ra ngoài, SubmissionPublisher gọi exception handler được cấu hình cho publisher và subscription có thể bị hủy; không nên dựa vào việc onError chắc chắn được gọi để xử lý exception do chính subscriber callback ném ra.

### Handler nhận lỗi callback

Constructor có thể nhận handler dạng BiConsumer<Subscriber<? super T>, Throwable>. Handler giúp log và đếm subscriber callback failure:

```java
BiConsumer<Flow.Subscriber<? super Event>, Throwable> handler =
    (subscriber, error) -> {
        callbackFailures.increment();
        logger.error("Subscriber callback failed: {}", subscriber, error);
    };

SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 128, handler);
```

Handler không thay thế việc subscriber tự xử lý lỗi nghiệp vụ. Nó dành cho exception thoát ra khỏi callback. Tránh ném exception mới từ handler hoặc thực hiện công việc blocking trong handler.

### Lỗi publisher và lỗi subscriber

- Producer gặp lỗi nghiệp vụ trước khi submit: xử lý ở producer, không nhất thiết đóng publisher.
- Publisher cần kết thúc luồng do lỗi terminal: gọi closeExceptionally(error).
- Subscriber xử lý một item thất bại: có thể ghi nhận, cancel subscription hoặc áp dụng policy riêng.
- Subscriber callback ném exception: exception handler của SubmissionPublisher nhận lỗi callback theo contract của implementation.

Không dùng closeExceptionally cho một item lỗi đơn lẻ nếu những item khác vẫn có thể xử lý và publisher cần tiếp tục sống.

## 13. Đóng publisher và kết thúc stream

SubmissionPublisher hỗ trợ:

- **close():** ngừng nhận item mới, giao các item đã submit theo lifecycle rồi phát onComplete cho subscriber.
- **closeExceptionally(error):** kết thúc publisher bằng lỗi và thông báo onError cho subscriber.

Sau khi publisher đóng, không submit/offer item mới. Các callback terminal có thể vẫn được dispatch bất đồng bộ sau khi close được gọi; close không có nghĩa mọi subscriber đã xử lý xong ngay tại thời điểm return.

### Ví dụ lifecycle

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 128);

try {
    publisher.subscribe(subscriber);
    publisher.submit(firstEvent);
    publisher.submit(secondEvent);
} catch (RuntimeException error) {
    publisher.closeExceptionally(error);
    throw error;
} finally {
    if (!publisher.isClosed()) {
        publisher.close();
    }
    if (!publisher.awaitTermination(5, TimeUnit.SECONDS)) {
        System.err.println("Publisher did not terminate in time");
    }
    executor.shutdown();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
}
```

Đoạn code chỉ minh họa thứ tự đơn giản. Trong ứng dụng thật, cần dừng producer trước, gọi close, chờ publisher/subscriber hoàn tất trong deadline, sau đó mới shutdown executor mà publisher dùng. Nếu closeExceptionally đã được gọi, không cần gửi thêm close bình thường.

### Await termination

SubmissionPublisher cung cấp các phương thức kiểm tra trạng thái như isClosed, isTerminated, awaitTermination và getClosedException. Có thể dùng awaitTermination trong shutdown coordinator để chờ publisher kết thúc, nhưng phải có timeout và xử lý interrupt.

### Publisher và Executor có ownership riêng

Nếu executor được chia sẻ bởi nhiều publisher hoặc thành phần ứng dụng, publisher chỉ đóng luồng dữ liệu của nó. Chủ sở hữu executor chịu trách nhiệm shutdown pool sau khi mọi thành phần dùng chung đã dừng.

## 14. Ví dụ Java 17 hoàn chỉnh

Ví dụ sau tạo publisher với buffer capacity 16 cho mỗi subscriber, dùng executor tường minh và subscriber request một item sau khi xử lý xong item trước.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SubmissionPublisherDemo {
    record Event(int id, String payload) {}

    static final class PrintSubscriber implements Flow.Subscriber<Event> {
        private Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Event event) {
            System.out.printf(
                "%s received %s%n",
                Thread.currentThread().getName(),
                event
            );
            process(event);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            error.printStackTrace();
        }

        @Override
        public void onComplete() {
            System.out.println("subscriber completed");
        }

        private static void process(Event event) {
            // Replace with application processing.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task ->
            new Thread(task, "flow-worker-" + sequence.incrementAndGet());
        ExecutorService executor = Executors.newFixedThreadPool(2, factory);

        SubmissionPublisher<Event> publisher =
            new SubmissionPublisher<>(executor, 16);

        try {
            publisher.subscribe(new PrintSubscriber());

            for (int i = 0; i < 100; i++) {
                int lag = publisher.submit(new Event(i, "payload-" + i));
                System.out.println("estimated lag = " + lag);
            }
        } finally {
            publisher.close();
            if (!publisher.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Publisher did not terminate in time");
            }
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Ví dụ trên là một file Java 17 có thể biên dịch độc lập. Subscriber chỉ request item kế tiếp sau khi process hoàn tất, do đó demand phản ánh khả năng xử lý tuần tự. Producer có thể bị block ở submit nếu subscriber buffer đầy.

Lưu ý: Executors.newFixedThreadPool dùng queue công việc không có capacity hữu hạn. Ví dụ này giúp thấy rõ API và lifecycle, nhưng trong production cần xem cả executor queue. Subscriber buffer hữu hạn không tự động làm mọi lớp queue trong ứng dụng trở thành bounded.

### Nếu subscriber xử lý bất đồng bộ

Nếu onNext chỉ submit công việc vào executor khác rồi request ngay, demand chỉ giới hạn số callback được chuyển giao, không giới hạn số operation downstream chưa hoàn tất. Khi đó cần semaphore/bulkhead hoặc một subscriber adapter chỉ request thêm khi operation thực sự hoàn tất.

## 15. Ví dụ offer với drop policy cho subscriber chậm

Với dữ liệu telemetry có thể mất một phần, producer có thể chọn offer và ghi nhận số lần drop:

```java
AtomicLong dropped = new AtomicLong();

int lag = publisher.offer(
    metric,
    (subscriber, item) -> {
        dropped.incrementAndGet();
        return false;
    }
);

if (lag < 0) {
    logger.warn("Metric dropped for at least one subscriber");
}
```

Drop handler được gọi với subscriber mà buffer không thể nhận item. Trả false để bỏ item cho subscriber đó. Subscriber khác vẫn có thể nhận item nếu buffer của họ còn chỗ.

Với dữ liệu quan trọng, drop policy phải được thay bằng backpressure, durable queue hoặc failure rõ ràng. Không dùng offer rồi bỏ qua kết quả âm.

### Offer retry có kiểm soát

Có thể trả true từ drop handler để yêu cầu thử lại. Chỉ làm vậy khi có khả năng consumer sớm giải phóng capacity và retry có giới hạn:

```java
int lag = publisher.offer(
    event,
    50,
    TimeUnit.MILLISECONDS,
    (subscriber, item) -> shouldRetryOnce(subscriber)
);
```

Drop handler có thể được gọi nhiều lần trong quá trình retry. Nếu policy cần retry tối đa một lần, phải theo dõi attempt phù hợp; không tạo vòng retry vô hạn. Với workload lớn, nên dùng counter/policy thread-safe và tránh block handler.

## 16. Quan sát SubmissionPublisher

SubmissionPublisher cung cấp các phương thức estimate/inspection hữu ích:

| Phương thức | Thông tin |
| --- | --- |
| getNumberOfSubscribers() | Số subscriber hiện tại |
| getMaxBufferCapacity() | Maximum capacity của mỗi subscriber buffer theo publisher |
| estimateMaximumLag() | Ước lượng lag lớn nhất giữa các subscriber |
| estimateMinimumDemand() | Ước lượng demand nhỏ nhất giữa các subscriber |
| hasSubscribers() | Có subscriber đang đăng ký hay không |
| isClosed() | Publisher đã đóng hay chưa |
| isTerminated() | Publisher đã kết thúc hoàn toàn hay chưa |
| getClosedException() | Lỗi dùng để đóng publisher bất thường, nếu có |

Các giá trị estimate là gần đúng và có thể thay đổi ngay sau khi đọc do publisher/subscriber hoạt động đồng thời. Không dùng chúng như số liệu kế toán hoặc quyết định correctness cần atomic snapshot.

### Metric cần tự ghi

- Số lần submit và offer;
- Số lần submit block và thời gian block;
- Số drop theo subscriber và lý do;
- Số callback onNext, onError, onComplete;
- Callback duration và callback failure;
- Demand/prefetch theo subscriber;
- Subscriber buffer lag ước lượng;
- Executor active count, queue size, completed task và rejection;
- Số subscriber hiện tại và thời gian subscription tồn tại.

### Đừng dùng subscriber object làm metric label

Subscriber object có thể tạo cardinality cao hoặc không có định danh ổn định. Hãy gán subscriber ID/role rõ ràng trong adapter và dùng các nhãn hữu hạn như analytics, audit, dashboard hoặc sink.

## 17. Executor queue là buffer thứ hai

SubmissionPublisher có buffer cho từng subscriber, nhưng callback dispatch cũng cần Executor. Nếu executor dùng ThreadPoolExecutor với queue riêng, hệ thống có thêm một lớp buffering:

```mermaid
flowchart LR
    P["SubmissionPublisher"] --> B["Per-subscriber buffer"]
    B --> Q["Executor work queue"]
    Q --> W["Executor worker"]
    W --> C["Subscriber callback"]
```

Do đó, memory budget tổng không chỉ là subscriber buffer:

\[
total\ buffered\ work \approx
\sum subscriber\ buffers + executor\ queue + downstream\ queues
\]

Đây là mô hình ước lượng, không phải công thức byte chính xác. Cần tính payload size, object overhead và số queue ở từng stage.

### Fixed thread pool có queue không giới hạn

Executors.newFixedThreadPool(n) giới hạn số worker nhưng dùng queue công việc có capacity rất lớn. Nếu task dispatch được submit nhanh hơn worker thực thi, queue đó vẫn có thể tích tụ.

Nếu cần executor bounded, hãy thiết kế ThreadPoolExecutor, queue capacity và rejection policy cùng với cách SubmissionPublisher dispatch callback. Rejection có thể làm hỏng đường dispatch hoặc subscriber lifecycle; không chọn AbortPolicy/CallerRunsPolicy một cách máy móc. Kiểm thử overload với đúng JDK/runtime và workload thực tế.

### CallerRunsPolicy có trade-off

CallerRunsPolicy có thể làm thread submit task thực hiện callback khi pool quá tải. Điều đó tạo feedback bằng cách làm chậm submitter, nhưng callback có thể chạy trên producer thread và gây blocking/reentrancy. Chỉ dùng nếu caller thread được phép chạy subscriber callback và semantics đã được kiểm thử.

### Tránh deadlock do dùng chung pool

Nếu producer block trong submit trên pool, trong khi subscriber callback cần worker của chính pool đó để drain buffer, pool nhỏ có thể bị starvation. Tách producer khỏi dispatch pool hoặc dùng offer/backpressure theo pull source để không block worker dispatch.

## 18. Tích hợp SubmissionPublisher vào pipeline

SubmissionPublisher phù hợp làm cầu nối giữa producer Java và một nhóm consumer bất đồng bộ trong cùng process:

```mermaid
flowchart LR
    S["Source adapter"] --> P["SubmissionPublisher"]
    P --> V["Validation subscriber"]
    P --> A["Analytics subscriber"]
    V --> DB["Database sink"]
    A --> M["Metrics sink"]
```

### Dùng làm fan-out nội bộ

Một source có thể phát event tới nhiều nhánh: validation, analytics, notification hoặc monitoring. Mỗi nhánh có demand và buffer riêng. Cần quyết định nhánh nào có quyền gây backpressure toàn producer và nhánh nào được phép drop.

### Dùng với Processor

Flow.Processor có thể nhận item từ upstream, biến đổi rồi phát sang downstream. Khi xây processor, cần chuyển tiếp demand và cancellation đúng cách; không chỉ gọi submit vô hạn vào SubmissionPublisher vì điều đó có thể tạo queue mới và mất backpressure xuyên suốt graph.

### Khi nào nên dùng broker thay vì SubmissionPublisher?

| Nhu cầu | SubmissionPublisher | Durable broker/log |
| --- | --- | --- |
| Fan-out trong một JVM | Phù hợp | Có thể quá nặng |
| Async callback và demand | Có sẵn Flow API | Tùy client/connector |
| Replay sau restart | Không có retention tích hợp | Có retention/offset |
| Consumer độc lập theo thời gian | Không phù hợp nếu subscriber chưa tồn tại lúc phát | Phù hợp |
| Cross-process distribution | Không | Có |
| Durable acknowledgement | Không tự cung cấp | Thường có cơ chế ack/commit |
| Backpressure trong process | Có demand và buffer | Tùy broker/client |

SubmissionPublisher là công cụ in-process. Nó không thay thế message broker khi cần durability, replay, partition ownership hoặc giao tiếp giữa process.

## 19. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi SubmissionPublisher là event store | Subscriber mới không replay lịch sử | Dùng durable log nếu cần replay |
| Coi fan-out là competing consumers | Mỗi subscriber đều nhận item, tăng chi phí xử lý | Chọn broadcast hoặc work queue đúng semantics |
| Buffer quá lớn | Memory và queue wait tăng | Chọn capacity theo burst, latency và payload |
| Chỉ giới hạn subscriber buffer | Executor queue/downstream queue vẫn có thể tăng | Tính tất cả lớp buffering |
| Subscriber request Long.MAX_VALUE nhưng xử lý chậm | Demand không phản ánh downstream capacity thực | Request theo batch/processing completion |
| onNext gọi blocking I/O lâu | Executor dispatch bị chiếm | Tách I/O stage và giới hạn in-flight |
| Dùng submit trên event loop | Event loop có thể bị block | Offer/pull/pause hoặc producer thread riêng |
| Offer rồi bỏ qua lag âm | Mất dữ liệu không được quan sát | Drop counter, alert và policy rõ |
| Drop handler retry vô hạn | CPU spin khi buffer vẫn đầy | Retry hữu hạn hoặc trả false |
| Direct executor trong production | Callback chạy trên caller thread | Dùng executor dispatch phù hợp |
| Executor bounded nhưng không kiểm tra rejection | Callback dispatch có thể bị từ chối | Kiểm thử saturation và thiết kế rejection |
| Shutdown executor ngay sau close | Callback terminal chưa chạy xong | Close, await publisher, rồi shutdown executor |
| Dùng closeExceptionally cho lỗi một item | Toàn stream bị kết thúc | Xử lý lỗi item riêng nếu stream còn tiếp tục |
| Không theo dõi subscriber chậm | Một nhánh kéo chậm publisher | Lag/demand metrics và cô lập workload |

## 20. Kiểm thử buffer và backpressure

Kiểm thử cần mô phỏng subscriber nhanh, subscriber chậm và subscriber không request:

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Một subscriber request từng item | Không phát vượt demand |
| Subscriber request theo batch | Batch được tôn trọng và request tiếp đúng lúc |
| Subscriber không request | Buffer tăng tới giới hạn; submit/offer theo đúng semantics |
| Một subscriber chậm, một subscriber nhanh | Lag/demand khác nhau; offer drop đúng nhánh |
| submit khi buffer đầy | Producer chờ capacity và không block thread quan trọng |
| offer khi buffer đầy | Drop handler được gọi và drop metric tăng |
| close khi còn item | Item đã submit được xử lý theo lifecycle trước terminal signal |
| closeExceptionally | Subscriber nhận terminal error |
| Subscriber callback ném exception | Exception handler ghi nhận và subscription được xử lý theo contract |
| Executor saturation | Rejection/dispatch behavior được kiểm thử |
| Cancel subscription | Subscriber không nhận thêm item sau cancellation có hiệu lực |

### Kiểm tra demand

Có thể dùng subscriber test giữ bộ đếm số item nhận được và số item đã request. Trước mỗi lần request mới, xác minh số item nhận không vượt demand cấp phát. Test nên chạy với nhiều lần submit và nhiều subscriber.

### Kiểm tra drop theo subscriber

Tạo hai subscriber: A request liên tục, B không request. Phát nhiều item bằng offer. Xác minh A vẫn nhận item trong khi drop handler được gọi cho B khi buffer B đầy. Không chỉ kiểm tra return value của offer; ghi nhận drop theo subscriber trong handler.

### Kiểm tra shutdown

Sau close, chờ awaitTermination trong timeout. Xác minh onComplete/onError được nhận đúng một lần theo lifecycle và executor vẫn hoạt động cho tới khi callback hoàn tất.

## 21. Bài tập tự kiểm tra

**Câu 1.** SubmissionPublisher có ba subscriber. Mỗi subscriber nhận item giống nhau hay publisher chia item thành ba nhóm?

*Đáp án:* Mỗi subscriber hiện tại nhận cùng item theo broadcast/fan-out. Đây không phải competing-consumer queue.

**Câu 2.** Một subscriber không gọi request. Điều gì xảy ra khi buffer của nó đầy?

*Đáp án:* submit có thể chờ capacity; offer có thể gọi drop handler và bỏ item cho subscriber đó. Các subscriber khác có buffer riêng.

**Câu 3.** Vì sao giới hạn maxBufferCapacity chưa đủ để giới hạn toàn bộ memory?

*Đáp án:* Executor có thể có work queue riêng; subscriber callback có thể tạo downstream queue/request khác. Cần tính tất cả lớp buffering.

**Câu 4.** Khi nào dùng submit và khi nào dùng offer?

*Đáp án:* Dùng submit khi producer có thể block an toàn và không muốn drop; dùng offer khi cần kiểm soát không block/timeout và có drop policy rõ ràng.

**Câu 5.** Vì sao không nên dùng direct executor cho subscriber callback trong production?

*Đáp án:* Callback có thể chạy ngay trên producer/subscribe thread, làm mất tính bất đồng bộ, block caller và gây reentrancy.

**Câu 6.** Đóng publisher rồi shutdown executor ngay có an toàn không?

*Đáp án:* Không nhất thiết. Callback onNext/onComplete/onError có thể còn được dispatch. Cần chờ publisher kết thúc rồi mới shutdown executor mà nó dùng.

## Ghi nhớ

SubmissionPublisher phát dữ liệu theo kiểu broadcast và giữ buffer riêng cho từng subscriber. Subscription demand điều khiển số item publisher được phép phát; Executor dispatch callback; buffer hấp thụ chênh lệch tốc độ tạm thời. Ba thành phần này có vai trò riêng và không thể thay thế nhau.

Chọn submit khi producer có thể chờ capacity; chọn offer khi có drop/timeout policy được xác định và đo lường. Theo dõi subscriber lag, minimum demand, callback duration, drop count và executor queue. Khi một subscriber chậm, hãy quyết định nhánh đó có được phép làm chậm producer hay cần cô lập. Đóng publisher, chờ callback kết thúc rồi mới shutdown executor. Với durability, replay hoặc cross-process delivery, dùng broker/log phù hợp thay vì xem SubmissionPublisher như một message store.
