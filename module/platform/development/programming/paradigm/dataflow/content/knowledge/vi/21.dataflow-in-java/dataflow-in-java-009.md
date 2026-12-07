# Tách nguồn, nút xử lý và đầu ra bằng các hợp đồng Java

Trong **dataflow programming**, một chương trình được tổ chức thành đồ thị dữ liệu: nguồn tạo phần tử, các nút xử lý biến đổi phần tử và đầu ra nhận kết quả. Khi triển khai bằng Java, ta có thể biểu diễn mỗi vai trò bằng interface có kiểu dữ liệu rõ ràng. Nhờ đó, graph được ghép từ những thành phần độc lập, dễ thay thế và kiểm thử.

Một hợp đồng tốt phải nói rõ hơn tên method. Nó cần xác định kiểu dữ liệu vào/ra, cách báo lỗi, thời điểm hoàn tất, ai sở hữu tài nguyên, cách hủy công việc và khi nào dữ liệu được xem là đã được chấp nhận. Nếu các thành phần không thống nhất semantics này, pipeline có thể báo hoàn tất quá sớm, mất dữ liệu khi restart hoặc xử lý side effect nhiều lần khi retry.

Bài này xây dựng mô hình **Source → Processor → Sink** bằng Java, so sánh pull, push và asynchronous processing, giới thiệu Java Flow API với demand/backpressure, cách ghép các operator bằng `CompletionStage`, cùng lifecycle, cancellation, state, checkpoint và kiểm thử. Ví dụ cuối bài dùng Java 17 để nối một source, hai processor và một sink bằng các hợp đồng có kiểu.

## 1. Đồ thị dữ liệu và ba vai trò cơ bản

Một graph đơn giản:

```mermaid
flowchart LR
    S["Source<RawOrder>"] --> V["Processor<RawOrder, ValidatedOrder>"]
    V --> E["Processor<ValidatedOrder, EnrichedOrder>"]
    E --> K["Sink<EnrichedOrder>"]
```

Ba vai trò có trách nhiệm riêng:

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Source | Đọc hoặc phát dữ liệu vào graph | Database reader, file reader, message consumer |
| Processor | Biến đổi input thành output | Validate, map, filter, enrich, aggregate |
| Sink | Nhận và hoàn tất output | Database writer, file writer, API client |

Một source không cần biết processor phía sau làm gì. Processor không nên tự mở connection đến source hoặc sink. Sink không nên quyết định cách source đọc offset. Graph/orchestrator chịu trách nhiệm nối các contract và điều phối lifecycle.

### 1.1. Kiểu dữ liệu làm rõ cạnh của graph

Nếu một processor có kiểu:

```java
Processor<RawOrder, ValidatedOrder>
```

thì input của nó phải là `RawOrder` và output là `ValidatedOrder`. Processor tiếp theo nhận `ValidatedOrder`:

```java
Processor<ValidatedOrder, EnrichedOrder>
```

Compiler có thể phát hiện nhiều lỗi nối graph ngay khi biên dịch, thay vì đợi đến runtime mới phát hiện sai kiểu payload.

Generic type không thay thế schema validation. Một object có thể đúng kiểu Java nhưng chứa giá trị sai nghiệp vụ, field thiếu hoặc version schema không tương thích. Vì vậy, contract nên kết hợp kiểu dữ liệu với invariant và validation.

## 2. Thiết kế hợp đồng Source

Source chịu trách nhiệm tạo hoặc đọc dữ liệu và chuyển từng phần tử cho downstream. Có hai mô hình phổ biến:

- **Pull:** downstream chủ động yêu cầu phần tử tiếp theo.
- **Push:** source chủ động phát phần tử khi có dữ liệu.

### 2.1. Pull source

Một pull source có thể dựa trên Iterator:

```java
interface PullSource<T> extends AutoCloseable {
    boolean hasNext() throws Exception;
    T next() throws Exception;
    @Override
    void close() throws Exception;
}
```

Vòng lặp điều phối gọi `hasNext()` và `next()` khi downstream sẵn sàng. Đây là mô hình đơn giản, dễ kiểm soát tốc độ và phù hợp với batch/file reader hoặc JDBC cursor.

Ưu điểm:

- Downstream điều khiển tốc độ đọc.
- Không cần queue lớn để giữ dữ liệu chưa tiêu thụ.
- Luồng lỗi và lifecycle tương đối dễ hiểu.
- Phù hợp với xử lý tuần tự hoặc batch nhỏ.

Hạn chế:

- Một lời gọi `next()` đồng bộ có thể block thread.
- Khó ghép tự nhiên với nguồn event-driven hoặc callback.
- Nếu muốn nhiều tác vụ bất đồng bộ, cần thêm cơ chế điều phối.

### 2.2. Push source

Push source phát phần tử qua callback:

```java
interface PushSource<T> extends AutoCloseable {
    void start(Listener<T> listener) throws Exception;
    void cancel();
    @Override
    void close() throws Exception;
}

interface Listener<T> {
    void onNext(T value);
    void onError(Throwable error);
    void onComplete();
}
```

Mô hình này phù hợp với event listener, callback API hoặc message consumer. Tuy nhiên, nếu source phát nhanh hơn downstream xử lý, callback có thể tạo backlog. Hợp đồng push cần quy định rõ cách source biết downstream đã đầy: request/credit, pause/resume, bounded queue hoặc reject.

### 2.3. Source bất đồng bộ theo CompletionStage

Một contract tối giản cho pipeline bất đồng bộ:

```java
@FunctionalInterface
interface Emitter<T> {
    CompletionStage<Void> emit(T value);
}

interface Source<T> extends AutoCloseable {
    CompletionStage<Void> run(Emitter<? super T> downstream);

    @Override
    default void close() throws Exception {}
}
```

Ở đây, source gọi `emit(value)` và nhận lại một CompletionStage. Hợp đồng có thể quy định stage chỉ hoàn tất khi downstream đã xử lý xong phần tử đó. Khi source đợi stage trước khi phát phần tử tiếp theo, tốc độ được điều tiết từ đầu đến cuối.

Đây là backpressure kiểu completion-based. Nó dễ hiểu và hữu ích cho pipeline tuần tự, nhưng không tận dụng tối đa parallelism. Nếu muốn xử lý nhiều phần tử đồng thời, cần một giới hạn in-flight hữu hạn và chỉ phát thêm khi còn capacity.

### 2.4. Metadata đi cùng dữ liệu

Trong pipeline cần checkpoint hoặc deduplication, source thường nên phát một envelope chứa payload và metadata:

```java
record RecordEnvelope<T>(
        T value,
        String sourceId,
        String partition,
        long sequence,
        String eventId
) {}
```

Metadata có thể bao gồm:

- Partition/offset hoặc cursor để phục hồi vị trí đọc.
- Event ID để chống xử lý trùng.
- Sequence/version để phát hiện event cũ.
- Event time và ingestion time.
- Schema version và source identity.

Không phải source nào cũng có offset hoặc sequence đơn điệu. Hợp đồng nên cho phép metadata tùy chọn hoặc dùng kiểu riêng cho từng connector, thay vì gán giá trị giả có thể gây hiểu nhầm.

## 3. Thiết kế hợp đồng Processor

Processor nhận một kiểu input và tạo một kiểu output:

```java
@FunctionalInterface
interface Processor<I, O> {
    CompletionStage<O> process(I input);
}
```

Đây là contract cho phép xử lý đồng bộ hoặc bất đồng bộ. Một processor đồng bộ có thể trả về `CompletableFuture.completedFuture(result)`; processor gọi API có thể trả về `CompletableFuture.supplyAsync(...)`.

### 3.1. Processor nên biểu diễn một trách nhiệm

Ví dụ:

```java
Processor<RawOrder, ValidatedOrder> validate;
Processor<ValidatedOrder, EnrichedOrder> enrich;
Processor<EnrichedOrder, RiskDecision> assessRisk;
```

Mỗi bước có input/output cụ thể. Có thể thay đổi cách triển khai enrichment mà không thay đổi validation hoặc risk assessment nếu contract giữ nguyên.

### 3.2. Map, filter và flat-map

Các phép biến đổi thường gặp:

| Phép toán | Ý nghĩa | Kiểu khái niệm |
| --- | --- | --- |
| Map | Một input tạo một output | `I → O` |
| Filter | Giữ hoặc bỏ input | `I → Optional<I>` hoặc predicate |
| Flat-map | Một input tạo 0..n output | `I → Collection<O>` hoặc publisher |
| Aggregate | Nhiều input cập nhật state/kết quả | `(State, I) → State` |
| Join | Ghép dữ liệu từ nhiều nhánh | `(A, B) → O` |

Không nên dùng `null` để biểu diễn filter vì downstream khó phân biệt dữ liệu bị loại với lỗi lập trình. Dùng `Optional`, kết quả kiểu sum type hoặc operator filter riêng sẽ rõ hơn.

Ví dụ filter đồng bộ:

```java
Optional<ValidatedOrder> validateAndFilter(RawOrder input) {
    if (input.amountCents() <= 0) {
        return Optional.empty();
    }
    return Optional.of(new ValidatedOrder(
            input.orderId(), input.customerId(), input.amountCents()));
}
```

Với flat-map, cần quy định thứ tự output và giới hạn số phần tử một input có thể tạo. Một event tạo hàng nghìn output có thể làm fan-out bùng nổ nếu không có bounded concurrency.

### 3.3. Processor thuần và processor có side effect

Processor thuần (pure) chỉ phụ thuộc input và không thay đổi trạng thái bên ngoài. Nó dễ kiểm thử, retry và chạy song song.

Processor có side effect có thể:

- Ghi database.
- Gọi API tạo payment.
- Ghi file.
- Cập nhật state ngoài.

Side effect cần idempotency, timeout, transaction hoặc compensation phù hợp. Nên đặt side effect ở adapter/sink khi có thể để operator nghiệp vụ dễ kiểm thử.

## 4. Thiết kế hợp đồng Sink

Sink nhận output và thực hiện hành động cuối:

```java
interface Sink<T> extends AutoCloseable {
    CompletionStage<Void> write(T value);

    default CompletionStage<Void> complete() {
        return CompletableFuture.completedFuture(null);
    }

    default void abort(Throwable cause) {}

    @Override
    default void close() throws Exception {}
}
```

Các method có ý nghĩa riêng:

- `write(value)`: nhận một phần tử.
- `complete()`: báo không còn input mới và hoàn tất phần ghi/flush/commit cuối.
- `abort(cause)`: hủy hoặc đánh dấu output chưa hoàn tất.
- `close()`: giải phóng resource.

Một contract thực tế cần nói rõ khi nào `write` hoàn tất:

1. Khi sink chỉ nhận phần tử vào memory queue.
2. Khi dữ liệu được ghi vào buffer.
3. Khi thao tác được gửi đến hệ thống ngoài.
4. Khi server/database xác nhận commit bền vững.

Bốn thời điểm này không tương đương. Nếu source commit offset sau khi `write` hoàn tất ở bước 1, nhưng process crash trước khi sink flush, dữ liệu có thể mất. Nếu cần durable processing, `write` phải hoàn tất theo semantics commit đã định nghĩa hoặc pipeline phải phối hợp checkpoint với sink transaction.

### 4.1. Sink theo batch

Một số sink hiệu quả hơn khi ghi nhiều phần tử cùng lúc:

```java
interface BatchSink<T> extends AutoCloseable {
    CompletionStage<Void> writeBatch(List<T> values);
    CompletionStage<Void> commit();
    CompletionStage<Void> abort(Throwable cause);
    @Override
    void close() throws Exception;
}
```

Batch contract cần định nghĩa partial failure: nếu 99/100 row ghi thành công thì batch có rollback toàn bộ, retry toàn bộ hay trả danh sách record lỗi? Nếu không định nghĩa, caller có thể retry batch và tạo duplicate cho 99 row đã commit.

## 5. Java Flow API: contract chuẩn cho stream có backpressure

Java cung cấp `java.util.concurrent.Flow` từ Java 9, dựa trên mô hình Reactive Streams. API này tách rõ publisher, subscriber, subscription và processor.

| Interface | Vai trò |
| --- | --- |
| `Flow.Publisher<T>` | Phát các phần tử đến subscriber |
| `Flow.Subscriber<T>` | Nhận phần tử, lỗi và tín hiệu hoàn tất |
| `Flow.Subscription` | Cho subscriber yêu cầu demand hoặc cancel |
| `Flow.Processor<T, R>` | Vừa là subscriber của upstream, vừa là publisher cho downstream |

### 5.1. Vòng đời Subscriber

Một subscriber nhận subscription trước, sau đó yêu cầu số phần tử muốn nhận. Các callback chính của `Flow.Subscriber<T>` (rút gọn) là:

```java
void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
```

`onSubscribe` thường lưu subscription và gọi `request(n)`. Publisher không được phát nhiều hơn số phần tử subscriber đã request. Khi subscriber không còn quan tâm, nó gọi `cancel()`.

### 5.2. Demand là backpressure protocol

`Flow.Subscription` có hai thao tác chính:

```java
void request(long n);
void cancel();
```

Nếu subscriber gọi `request(10)`, nó tăng demand thêm 10 phần tử. Publisher không được phát `onNext` vượt quá tổng demand còn lại. Khi subscriber xử lý xong phần tử, nó có thể request thêm. `request(n)` với n nhỏ hơn hoặc bằng 0 là vi phạm protocol và publisher phải báo lỗi theo Flow API.

Demand giới hạn lượng dữ liệu publisher có thể đẩy đến subscriber. Nó không tự giới hạn mọi tài nguyên downstream, ví dụ số request API mà processor đã khởi chạy bất đồng bộ; processor phải phối hợp demand với concurrency budget riêng.

### 5.3. Flow.Processor

`Flow.Processor<T, R>` kết hợp hai vai trò:

```text
upstream Publisher<T>
        |
        v
Processor<T, R>
        |
        v
downstream Subscriber<R>
```

Processor phải chuyển demand từ downstream về upstream và bảo đảm không phát vượt demand. Nếu nó nhận nhiều input rồi xếp vào queue nội bộ không giới hạn, backpressure đã bị phá vỡ dù interface dùng Flow.

### 5.4. SubmissionPublisher

`SubmissionPublisher<T>` là implementation có sẵn của `Flow.Publisher`:

- Gửi phần tử bất đồng bộ đến subscriber.
- Có buffer cho mỗi subscriber.
- Hỗ trợ executor và capacity buffer.
- `submit(item)` có thể block khi buffer đầy cho đến khi có chỗ.
- `offer(item, ...)` cho phép chọn cách xử lý khi buffer không còn chỗ.
- `close()` phát tín hiệu hoàn tất; `closeExceptionally(error)` kết thúc với lỗi.

Buffer capacity của SubmissionPublisher không thay thế global in-flight budget của toàn pipeline. Nếu có nhiều subscriber hoặc nhiều stage, cần tính tổng buffer và số tác vụ đã được khởi chạy.

### 5.5. Flow không phải message broker

Flow định nghĩa protocol truyền phần tử trong ứng dụng Java. Nó không tự cung cấp:

- Lưu trữ message bền vững.
- Offset có thể phục hồi sau process restart.
- Replay từ một vị trí lịch sử.
- Transaction giữa source và sink.
- Exactly-once side effect xuyên hệ thống.

Nếu cần các khả năng này, source/sink phải tích hợp với broker/database và bổ sung checkpoint, transaction hoặc idempotency.

## 6. CompletionStage và Flow giải quyết hai bài toán khác nhau

`CompletionStage<T>` mô tả một kết quả bất đồng bộ sẽ có trong tương lai. `Flow.Publisher<T>` mô tả một chuỗi 0..n phần tử có demand và lifecycle.

| Tiêu chí | CompletionStage | Flow |
| --- | --- | --- |
| Số kết quả | Một kết quả hoặc lỗi | 0..n phần tử rồi complete/error |
| Điều khiển tốc độ | Qua thời điểm hoàn tất và giới hạn in-flight do ứng dụng xây dựng | Qua request(n)/cancel |
| Ghép tác vụ | thenApply, thenCompose, allOf | subscribe, onNext, demand |
| Phù hợp | Request/response, async I/O, một bước pipeline | Event stream, nhiều phần tử, backpressure |
| Persistence/replay | Không có sẵn | Không có sẵn |

Có thể dùng CompletionStage bên trong một operator Flow, nhưng phải giữ giới hạn số operation bất đồng bộ đang chạy. Nếu onNext khởi chạy future cho mọi phần tử mà không giới hạn, processor sẽ tích lũy future và phá tác dụng của backpressure.

## 7. Ghép các hợp đồng thành graph có kiểu

Với processor đơn input/đơn output, composition có thể được biểu diễn:

```java
static <I, M, O> Processor<I, O> compose(
        Processor<I, M> first,
        Processor<M, O> second) {
    return input -> first.process(input)
            .thenCompose(second::process);
}
```

Kiểu trung gian `M` buộc output của processor đầu tương thích với input processor sau. Graph được ghép mà không cần processor biết danh tính hoặc implementation của processor kế tiếp.

Kết nối processor cuối với sink:

```java
static <I, O> Emitter<I> connect(
        Processor<I, O> processor,
        Sink<O> sink) {
    return input -> processor.process(input)
            .thenCompose(sink::write);
}
```

Kết nối source với emitter:

```java
source.run(connect(graph, sink));
```

Đây là composition tối giản. Graph phức tạp hơn có thể cần fan-out/fan-in, routing theo key, buffering, retry, checkpoint và supervision policy.

### 7.1. Compile-time contract và runtime contract

Compiler kiểm tra kiểu generic, nhưng không thể tự kiểm tra:

- Processor có giữ thứ tự không.
- Sink hoàn tất khi ghi bền vững hay chỉ enqueue.
- Source có phát duplicate không.
- Cancellation có dừng request đang chạy không.
- Một processor có thread-safe khi được gọi đồng thời không.
- Resource có được đóng đúng một lần không.

Những thuộc tính này cần tài liệu hóa trong contract và kiểm thử.

## 8. Lifecycle: start, complete, cancel và close

Mỗi thành phần nên có lifecycle rõ ràng:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start / subscribe
    Running --> Completing: source complete
    Completing --> Completed: sink commit
    Running --> Cancelling: cancel
    Cancelling --> Cancelled: resources released
    Running --> Failed: unrecoverable error
    Completing --> Failed: commit error
    Completed --> [*]
    Cancelled --> [*]
    Failed --> [*]
```

Các tín hiệu không nên bị gộp:

- **Complete:** upstream không còn phần tử mới; downstream có thể flush/commit.
- **Cancel:** consumer không muốn nhận thêm; upstream nên ngừng phát và giải phóng resource.
- **Error:** một bước thất bại; graph cần fail, retry hoặc route lỗi theo policy.
- **Close:** đóng connection/file/client theo ownership.

Không phải mọi cancellation đều có thể rollback side effect đã gửi. Nếu API đã nhận request tạo payment, cancel future ở client không đảm bảo payment bị hủy. Cần idempotency hoặc một nghiệp vụ compensation riêng.

### 8.1. Ai sở hữu resource?

Nên xác định owner:

| Resource | Owner thường gặp |
| --- | --- |
| JDBC connection/cursor | Database source hoặc repository adapter |
| File handle | File source/sink |
| HTTP client/connection pool | Service adapter hoặc application lifecycle |
| Executor | Graph runtime hoặc application container |
| Subscription | Subscriber/processor giữ subscription |
| Checkpoint store | Runtime/source coordinator |

Không nên để nhiều operator cùng đóng một shared client. Resource nên được tạo, chia sẻ và đóng theo lifecycle đã xác định.

## 9. Error contract và chiến lược phục hồi

Một graph cần phân loại lỗi để quyết định hành vi:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Invalid data | Thiếu customer ID, amount âm | Reject/quarantine hoặc dead-letter |
| Transient I/O | Connection reset, HTTP 503 | Retry có giới hạn và backoff |
| Permanent I/O | Credential sai, schema không hỗ trợ | Fail hoặc yêu cầu can thiệp |
| Business conflict | Version cũ, trạng thái không hợp lệ | Đọc lại state hoặc áp dụng policy nghiệp vụ |
| Resource exhaustion | Queue đầy, rate limit, pool cạn | Backpressure, giảm tốc hoặc reject |
| Cancellation | Caller hủy, shutdown | Dừng nhận việc và cleanup |

### 9.1. Lỗi ở processor

Với CompletionStage, lỗi được truyền thành exceptional completion. Các bước nối bằng `thenApply`/`thenCompose` thường không chạy khi stage trước thất bại, trừ khi có recovery như `exceptionally` hoặc `handle`.

Ví dụ:

```java
CompletionStage<EnrichedOrder> safeEnrich =
        enrich.process(order)
              .exceptionally(error -> fallback(order, error));
```

Fallback chỉ phù hợp khi nghiệp vụ cho phép kết quả thay thế. Không nên biến mọi lỗi thành object mặc định vì điều đó có thể che giấu dữ liệu sai.

### 9.2. Retry ở đúng ranh giới

Retry nên được đặt gần adapter biết loại lỗi và semantics của operation. Retry một processor thuần thường an toàn; retry sink/API có side effect cần idempotency key hoặc version.

Một policy retry nên xác định:

- Loại lỗi được retry.
- Số lần tối đa và tổng deadline.
- Exponential backoff và jitter.
- Retry budget toàn hệ thống.
- Hành vi sau khi hết retry.
- Event ID/idempotency key ổn định qua các lần retry.

### 9.3. Error channel và dead-letter

Với stream dài hạn, một record lỗi không nhất thiết phải làm hỏng toàn graph. Có thể định nghĩa:

```java
record ProcessingFailure<T>(
        T input,
        String stage,
        String errorCode,
        Throwable cause
) {}
```

Error sink có thể ghi record lỗi cùng metadata để điều tra và replay sau. Tuy nhiên, lỗi hạ tầng nghiêm trọng như mất kết nối toàn bộ database có thể cần dừng graph thay vì gửi mọi record vào dead-letter.

## 10. Backpressure và giới hạn in-flight

Backpressure giữ tốc độ phát dữ liệu phù hợp với capacity downstream. Nếu source phát 10.000 event/s nhưng sink chỉ ghi 2.000 event/s, queue sẽ tăng nếu không có giới hạn.

Một contract cần xác định khi nào source được phép phát tiếp:

- Khi processor đã nhận input.
- Khi processor hoàn tất.
- Khi sink đã nhận vào buffer.
- Khi sink commit bền vững.

Mốc càng muộn thì giới hạn outstanding work càng chặt, nhưng latency và throughput có thể khác. Hợp đồng phải nhất quán với mục tiêu reliability.

### 10.1. Completion-based backpressure

Trong mô hình `Emitter<T>` ở phần trước, `emit(value)` trả CompletionStage. Source đợi stage hoàn tất rồi mới phát phần tử kế tiếp:

```text
read item 1 -> process -> sink commit -> emit completes
read item 2 -> process -> sink commit -> emit completes
...
```

Cách này đơn giản và chỉ có một phần tử in-flight tại một thời điểm. Nó phù hợp batch nhỏ hoặc connector có throughput vừa phải.

### 10.2. Bounded concurrency

Muốn xử lý đồng thời N phần tử, source/runtime có thể cấp tối đa N permit. Mỗi phần tử chiếm một permit đến khi sink hoàn tất; khi permit được trả, source mới phát thêm.

```mermaid
flowchart LR
    S["Source"] --> A["Admission window: N permits"]
    A --> P1["Processor task"]
    A --> P2["Processor task"]
    A --> PN["Processor task"]
    P1 --> K["Sink"]
    P2 --> K
    PN --> K
    K -. "release permit" .-> A
```

Không nên nhầm worker count với in-flight limit. Một executor có 8 thread nhưng queue 100.000 task vẫn có thể giữ 100.008 công việc. Cần giới hạn cả active work và queued/outstanding work.

### 10.3. Reactive Streams demand

Với Flow, subscriber gọi `request(n)` để báo capacity. Publisher chỉ được phát trong phạm vi demand. Processor bất đồng bộ cần:

- Theo dõi demand downstream.
- Giữ bounded queue cho input/output chưa xử lý.
- Chỉ request upstream khi còn capacity.
- Không phát output vượt demand.
- Propagate cancel về upstream và các task đang chạy khi có thể.

## 11. Stateful processor và partitioning

Processor stateless có thể chạy song song trên nhiều instance. Processor stateful cần xác định state được chia và cập nhật thế nào.

Ví dụ:

```java
Map<String, Long> totalsByCustomer;
// state[customerId] += amountCents
```

Nếu hai worker cùng cập nhật state của một customer mà không đồng bộ, có thể mất update. Các lựa chọn:

- Partition theo key để mọi event cùng key đến một owner.
- Dùng concurrent state store với atomic update.
- Dùng actor/mailbox đảm bảo tuần tự theo key.
- Dùng database/remote state store với version/transaction.

### 11.1. Checkpoint state

Stateful processor cần checkpoint state cùng source position tương ứng. Nếu state được lưu nhưng offset chưa lưu, event có thể được áp dụng lại. Nếu offset được lưu trước state, event có thể bị bỏ qua khi restart.

Có thể phối hợp bằng transaction, snapshot protocol hoặc idempotent state update. Cần ghi rõ checkpoint bao gồm:

- State của processor.
- Source offset/sequence.
- Pending output hoặc sink transaction ID nếu cần.
- Schema/state version.

### 11.2. Rebalance

Khi partition chuyển worker, cần dừng owner cũ, checkpoint state, chuyển quyền và khôi phục state ở owner mới. Fencing/version có thể ngăn owner cũ tiếp tục ghi sau khi quyền đã chuyển.

## 12. Thread-safety và execution context

Một contract processor cần ghi rõ có thể được gọi đồng thời hay không:

- **Thread-safe:** nhiều invocation đồng thời được hỗ trợ.
- **Single-threaded:** runtime phải tuần tự hóa invocation.
- **Per-key serialized:** các event cùng key tuần tự, key khác có thể song song.

Không nên mặc định mọi callback chạy trên thread riêng. Với CompletableFuture:

- `thenApply` thường chạy trên thread hoàn tất stage trước nếu không chỉ định executor.
- `thenApplyAsync` mặc định dùng common pool nếu không truyền executor.
- `supplyAsync` cũng dùng common pool nếu không truyền executor.

Trong pipeline production, nên chỉ định executor theo loại công việc và tránh chạy blocking I/O trên common ForkJoinPool.

## 13. Kiểm thử contract của từng thành phần

### Source contract

- Phát đúng số phần tử và đúng thứ tự nếu contract yêu cầu.
- Báo complete đúng một lần.
- Báo error khi đọc lỗi.
- Dừng phát sau cancel.
- Đóng cursor/file/connection khi kết thúc hoặc cancel.
- Không vượt demand hoặc in-flight limit.

### Processor contract

- Output đúng schema và invariant.
- Lỗi được truyền đúng.
- Không sửa input nếu contract yêu cầu immutable.
- Hỗ trợ concurrency đúng như tài liệu.
- Không tạo side effect trùng khi retry.
- State và checkpoint phục hồi nhất quán.

### Sink contract

- Ghi đúng output.
- Phân biệt accepted, flushed và committed.
- Xử lý duplicate theo idempotency contract.
- Không báo complete trước khi flush/commit.
- Abort/close giải phóng resource.
- Partial batch failure có semantics rõ.

### Graph contract

- Nối đúng kiểu giữa các node.
- Lỗi truyền đến supervision/error path.
- Cancellation đi ngược về source.
- Backpressure không bị phá bởi unbounded queue.
- Checkpoint tương thích với commit semantics của sink.

## 14. Ví dụ Java 17: ghép Source, Processor và Sink

Ví dụ dưới đây định nghĩa các contract bất đồng bộ và ghép chúng thành graph:

- Source phát danh sách đơn hàng.
- Processor thứ nhất validate input.
- Processor thứ hai enrich đơn hàng bằng executor riêng.
- Sink ghi kết quả audit bằng executor riêng.
- Source đợi completion của downstream trước khi phát phần tử kế tiếp, tạo backpressure đơn giản.

Các adapter trong ví dụ dùng dữ liệu giả lập để chương trình tự chạy mà không cần database hoặc API thật.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class JavaDataflowContractsDemo {
    record RawOrder(
            String orderId,
            String customerId,
            long amountCents
    ) {}

    record ValidatedOrder(
            String orderId,
            String customerId,
            long amountCents
    ) {}

    record EnrichedOrder(
            String orderId,
            String customerId,
            long amountCents,
            String riskLabel
    ) {}

    @FunctionalInterface
    interface Emitter<T> {
        CompletionStage<Void> emit(T value);
    }

    interface Source<T> extends AutoCloseable {
        CompletionStage<Void> run(Emitter<? super T> downstream);

        @Override
        default void close() throws Exception {}
    }

    @FunctionalInterface
    interface Processor<I, O> {
        CompletionStage<O> process(I input);
    }

    interface Sink<T> extends AutoCloseable {
        CompletionStage<Void> write(T value);

        default CompletionStage<Void> complete() {
            return CompletableFuture.completedFuture(null);
        }

        default void abort(Throwable cause) {}

        @Override
        default void close() throws Exception {}
    }

    static <T> Source<T> fromIterable(List<T> values) {
        List<T> snapshot = List.copyOf(values);
        return downstream -> {
            CompletableFuture<Void> chain =
                    CompletableFuture.completedFuture(null);
            for (T value : snapshot) {
                chain = chain.thenCompose(
                        ignored -> downstream.emit(value).toCompletableFuture());
            }
            return chain;
        };
    }

    static <I, M, O> Processor<I, O> compose(
            Processor<I, M> first,
            Processor<M, O> second) {
        return input -> first.process(input)
                .thenCompose(second::process);
    }

    static <I, O> Emitter<I> connect(
            Processor<I, O> processor,
            Sink<O> sink) {
        return input -> processor.process(input)
                .thenCompose(sink::write);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService apiPool = Executors.newFixedThreadPool(2);
        ExecutorService sinkPool = Executors.newFixedThreadPool(1);

        Source<RawOrder> source = fromIterable(List.of(
                new RawOrder("O-101", "customer-1", 125_000),
                new RawOrder("O-102", "customer-2", 89_000),
                new RawOrder("O-103", "customer-1", 240_000)
        ));

        Processor<RawOrder, ValidatedOrder> validate = raw -> {
            if (raw.orderId() == null || raw.orderId().isBlank()
                    || raw.customerId() == null || raw.customerId().isBlank()
                    || raw.amountCents() <= 0) {
                return CompletableFuture.failedFuture(
                        new IllegalArgumentException("Invalid order: " + raw));
            }
            return CompletableFuture.completedFuture(
                    new ValidatedOrder(
                            raw.orderId(),
                            raw.customerId(),
                            raw.amountCents()));
        };

        Processor<ValidatedOrder, EnrichedOrder> enrich = order ->
                CompletableFuture.supplyAsync(() -> {
                    // Replace this calculation with a bounded remote call.
                    String risk = order.amountCents() >= 200_000
                            ? "REVIEW"
                            : "LOW";
                    return new EnrichedOrder(
                            order.orderId(),
                            order.customerId(),
                            order.amountCents(),
                            risk);
                }, apiPool);

        Sink<EnrichedOrder> sink = new Sink<>() {
            @Override
            public CompletionStage<Void> write(EnrichedOrder value) {
                return CompletableFuture.runAsync(
                        () -> System.out.println("SINK " + value),
                        sinkPool);
            }
        };

        Processor<RawOrder, EnrichedOrder> graph =
                compose(validate, enrich);
        Emitter<RawOrder> terminal = connect(graph, sink);

        try (source; sink) {
            source.run(terminal).toCompletableFuture().join();
            sink.complete().toCompletableFuture().join();
            System.out.println("PIPELINE completed");
        } catch (RuntimeException error) {
            sink.abort(error);
            throw error;
        } finally {
            apiPool.shutdown();
            sinkPool.shutdown();
            if (!apiPool.awaitTermination(5, TimeUnit.SECONDS)) {
                apiPool.shutdownNow();
            }
            if (!sinkPool.awaitTermination(5, TimeUnit.SECONDS)) {
                sinkPool.shutdownNow();
            }
        }
    }
}
```

Lưu thành `JavaDataflowContractsDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac JavaDataflowContractsDemo.java
java JavaDataflowContractsDemo
```

Kết quả:

```text
SINK EnrichedOrder[orderId=O-101, customerId=customer-1, amountCents=125000, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-102, customerId=customer-2, amountCents=89000, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-103, customerId=customer-1, amountCents=240000, riskLabel=REVIEW]
PIPELINE completed
```

### Phân tích ví dụ

- `Source<T>` phát dữ liệu qua `Emitter<T>`; nó không cần biết processor cụ thể.
- `Processor<I,O>` giữ quan hệ kiểu input/output và trả CompletionStage.
- `compose` ghép hai processor bằng thenCompose mà không block thread để chờ kết quả trung gian.
- `connect` chuyển output của processor đến sink.
- `fromIterable` nối các lần emit tuần tự; lần emit kế tiếp chỉ bắt đầu khi downstream hoàn tất lần trước.
- Executor riêng giúp API/enrichment và sink không dùng chung worker pool.
- Sink.complete được gọi sau khi source hoàn tất để thể hiện ranh giới flush/commit cuối.

Ví dụ dùng một phần tử in-flight tại một thời điểm nên dễ hiểu semantics backpressure, nhưng throughput thấp hơn pipeline có bounded concurrency. Production có thể mở rộng source thành cửa sổ N phần tử, hoặc dùng Flow demand, đồng thời vẫn phải giữ queue và số request đang chạy ở mức hữu hạn.

## 15. Khi nào chọn interface riêng, khi nào chọn Flow?

| Tình huống | Lựa chọn phù hợp |
| --- | --- |
| Batch tuần tự, source pull đơn giản | Iterator/PullSource |
| Một request async tạo một kết quả | CompletionStage/CompletableFuture |
| Nhiều event liên tục và cần demand | Flow.Publisher/Subscriber |
| Cần một processor vừa nhận vừa phát stream | Flow.Processor |
| Cần ghi theo batch/transaction | BatchSink với commit/abort rõ |
| Cần persistence/replay sau restart | Broker/database connector và checkpoint |
| Cần orchestration nhiều bước có side effect | Typed contracts + transaction/outbox/saga phù hợp |

Không cần dùng Reactive Streams cho mọi pipeline. Với batch nhỏ, một pull source và CompletionStage có thể đủ. Với event stream dài hạn, demand/cancellation rõ ràng của Flow có thể giúp tránh queue không giới hạn. Hãy chọn theo lifecycle, throughput và semantics cần bảo đảm.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng raw Object hoặc Map ở mọi cạnh | Sai kiểu chỉ phát hiện lúc runtime | Generic contract và schema validation |
| Source tự gọi trực tiếp processor cụ thể | Các node phụ thuộc chặt | Nối qua interface/graph orchestrator |
| Processor vừa transform vừa quản lý connection | Khó test và khó thay connector | Đưa I/O vào adapter |
| Sink báo hoàn tất khi mới enqueue | Checkpoint có thể tiến trước durable commit | Định nghĩa write/commit semantics |
| Push source không có demand | Queue và memory tăng vô hạn | Flow demand, bounded queue hoặc pause |
| Mỗi onNext khởi chạy future không giới hạn | In-flight task bùng nổ | Bounded concurrency window |
| Dùng common pool cho blocking I/O | Chiếm worker dùng chung | Executor riêng và timeout |
| Nuốt exception rồi trả object mặc định | Dữ liệu sai bị xem như thành công | Error contract và quarantine/fallback có chủ đích |
| Retry side effect không idempotent | Ghi/gọi trùng | Stable event ID và idempotency key |
| Cancel future nhưng không dừng resource | Request/file/connection tiếp tục chạy | Propagate cancellation và cleanup |
| Không quy định thread-safety | Race condition trong stateful processor | Single-threaded hoặc keyed serialization |
| Đóng shared client từ từng node | Node khác mất kết nối | Quy định resource ownership |

## 17. Bài tập áp dụng

### Bài 1 — Chọn hợp đồng source

Một file reader đọc 10 triệu dòng theo batch. Nên chọn pull hay push?

**Gợi ý:** Pull source hoặc iterator giúp downstream điều khiển tốc độ đọc và tránh phải giữ nhiều dòng trong memory. Có thể đọc theo chunk để tăng throughput.

### Bài 2 — CompletionStage hay Flow?

Một HTTP request lấy hồ sơ khách hàng trả về đúng một response. Một topic phát event không giới hạn. Nên dùng abstraction nào?

**Gợi ý:** CompletionStage phù hợp request/response; Flow phù hợp stream nhiều phần tử có demand và cancellation.

### Bài 3 — Sink complete

Sink ghi dữ liệu vào buffer nội bộ và trả completed future ngay. Pipeline commit source offset ngay sau đó. Rủi ro là gì?

**Gợi ý:** Process có thể crash trước khi buffer được flush; source offset đã tiến nên dữ liệu có thể mất. Cần định nghĩa write completion là durable commit hoặc phối hợp checkpoint/transaction.

### Bài 4 — Backpressure

Subscriber chỉ có thể xử lý 5 event đồng thời. Nó nên request bao nhiêu event ban đầu?

**Gợi ý:** Có thể request 5, sau đó request thêm khi hoàn tất phần tử và còn capacity. Nếu mỗi event tạo nhiều child task, phải tính cả fan-out.

### Bài 5 — Stateful processor

Processor tính tổng theo customerId được chạy trên 4 worker. Điều gì cần bảo đảm?

**Gợi ý:** Mọi event cùng customerId phải đến cùng owner hoặc state store có atomic update/version; cần checkpoint state cùng source position.

### Bài 6 — Retry API

Sink gửi request tạo shipment, server xử lý thành công nhưng response timeout. Retry thế nào?

**Gợi ý:** Dùng idempotency key ổn định theo shipment command và tra cứu kết quả; không tạo key mới cho mỗi attempt.

## 18. Checklist thiết kế Source, Processor và Sink

Trước khi ghép graph, hãy xác định:

1. Source dùng pull, push hay Flow publisher?
2. Kiểu dữ liệu input/output của từng node là gì?
3. Processor trả một output, Optional, nhiều output hay stream?
4. Processor có stateless, thread-safe hay per-key serialized?
5. Sink hoàn tất khi accepted, flushed hay durable committed?
6. Ai sở hữu connection, file handle, executor và subscription?
7. Error được propagate, retry, fallback hay dead-letter?
8. Cancellation có truyền ngược về source và request đang chạy không?
9. Backpressure dùng demand, completion, semaphore hay bounded queue?
10. In-flight limit tính cả queued task và retry-pending không?
11. Checkpoint bao gồm source position và state nào?
12. Output/offset có transaction hoặc idempotency để phục hồi không?
13. Có test duplicate, crash, cancellation, queue full và partial failure không?
14. Metrics nào đo demand, queue depth, service time và commit lag?

## 19. Tổng kết

Trong Java dataflow, **Source** tạo dữ liệu, **Processor** biến đổi dữ liệu và **Sink** hoàn tất output. Generic interface làm rõ kiểu input/output; CompletionStage biểu diễn một bước bất đồng bộ; Flow API biểu diễn stream nhiều phần tử với demand và cancellation.

Hợp đồng cần mô tả cả lifecycle, error, thread-safety, resource ownership, backpressure và thời điểm commit. Đặc biệt, phải phân biệt dữ liệu đã được nhận vào buffer với dữ liệu đã được ghi bền vững. Checkpoint chỉ nên tiến theo semantics mà sink thực sự bảo đảm.

Khi các contract được xác định rõ, graph có thể được ghép từ node độc lập, thay implementation mà không làm thay đổi logic nghiệp vụ và kiểm thử từng ranh giới. Một Java dataflow program tốt giữ được **type safety, bounded execution, failure semantics và khả năng phục hồi** từ source đến sink.
