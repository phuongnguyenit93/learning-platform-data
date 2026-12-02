# Phân biệt API đồng bộ, Future, CompletionStage và Reactive Streams

## 1. Một tác vụ đọc NoSQL có thể có bốn hợp đồng gọi khác nhau

Một ứng dụng Java phục vụ theo dõi kiện hàng cần đọc thông tin đơn từ MongoDB, Redis cache, lịch sử quét Cassandra và liên kết vận chuyển Neo4j. Bốn method dưới đây có vẻ cùng làm nhiệm vụ đọc, nhưng biểu diễn khác nhau:

```java
ShipmentView load(String tenantId, String shipmentId);

Future<ShipmentView> loadFuture(
    String tenantId, String shipmentId);

CompletionStage<ShipmentView> loadAsync(
    String tenantId, String shipmentId);

Publisher<ShipmentEvent> streamEvents(
    String tenantId, String shipmentId);
```

- **Đồng bộ**: method trả kết quả hoặc exception khi kết thúc. Với driver synchronous, caller thường **chờ blocking** I/O.
- **`Future<T>`**: handle đại diện một kết quả sau này; có thể dùng `get()` để chờ, `cancel()` để yêu cầu hủy, nhưng không có combinators chuẩn phong phú.
- **`CompletionStage<T>`**: đại diện một kết quả hoàn tất hoặc lỗi, cho phép ghép tác vụ với `thenApply/thenCompose/thenCombine` và callback mà không buộc caller gọi `get()`.
- **Reactive Streams `Publisher<T>`**: một nguồn tín hiệu `0..N` phần tử, hoàn tất hoặc lỗi, có `Subscription.request(n)` để downstream thể hiện **demand** và `cancel()`.

Bài **“Phân biệt API đồng bộ, Future, CompletionStage và Reactive Streams”** thuộc chương **Bất đồng bộ và phản ứng**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá indexes, consistency, transactions, scaling và xử lý lỗi. Bài tập trung vào **execution model, flow control và resource lifecycle** của Java APIs, không giả định mọi database có cùng driver hoặc cùng backpressure semantics.

**Mục tiêu học tập:**

1. Phân biệt async, non-blocking I/O, threading và Reactive Streams.
2. Chọn kiểu trả `T/Future/CompletionStage/Publisher` theo **một hay nhiều phần tử**, latency và nhu cầu điều tiết dữ liệu.
3. Viết Java `Future` và `CompletableFuture` đúng cách với timeout, lỗi và cancellation.
4. Hiểu giao thức `Publisher/Subscriber/Subscription`, `onNext/onError/onComplete` và `request(n)`.
5. Dùng Reactor `Mono/Flux`, hiểu lazy/cold/hot, `map/flatMap`, `subscribeOn/publishOn`.
6. Ghép các NoSQL drivers mà không block event-loop hay làm mất transaction/session.
7. Thiết kế bounded concurrency, retry, idempotency, pagination và observability.
8. Viết unit/integration tests cho backpressure, cancel, timeout, lỗi và dữ liệu lớn.

**Nguyên tắc cốt lõi:** chỉ thay kiểu trả thành `Mono<T>` hoặc `CompletableFuture<T>` **không làm thao tác blocking tự trở thành non-blocking**, không cho I/O miễn phí và không tự tạo giới hạn tài nguyên.

## 2. Các trục khái niệm độc lập

Nên phân tích một API theo nhiều trục:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đồng bộ/bất đồng bộ** | Caller có phải chờ hàm hoàn thành không? | `T` so với `CompletionStage<T>` |
| **Blocking/non-blocking** | Thread có ngủ/chờ I/O hay trả quyền điều khiển để làm việc khác? | JDBC/sync driver so với async network driver |
| **Cardinality** | Một kết quả hay nhiều records? | `Mono<Order>` so với `Flux<Event>` |
| **Demand/backpressure** | Downstream có yêu cầu từng phần trước khi upstream gửi không? | `Subscription.request(n)` |
| **Eager/lazy** | I/O bắt đầu khi tạo object hay khi subscribe? | `supplyAsync` so với `Mono.defer` |
| **Threading/scheduler** | Callback chạy ở thread nào? | `thenApply`, `publishOn`, driver I/O thread |
| **Vòng đời** | Hủy/đóng connection, cursor, transaction lúc nào? | `try-with-resources`, `usingWhen` |

### 2.1. Bảng so sánh

| Tiêu chí | API đồng bộ `T` | `Future<T>` | `CompletionStage<T>` | `Publisher<T>` |
| --- | --- | --- | --- | --- |
| Caller nhận | Kết quả | Handle một kết quả | Stage hoàn tất một kết quả | Nguồn tín hiệu |
| Blocking caller | Có thể | Không tại lúc submit; `get()` block | Không khi compose; `join()` block | Không phải đợi khi lắp pipeline; tín hiệu có thể đồng bộ |
| Số items | Theo kiểu `T` | 1 kết quả (có thể là list) | 1 kết quả (có thể là list) | 0 đến N `onNext` |
| Ghép async | Tự điều phối | Hạn chế | `thenCompose/thenCombine` | `flatMap/concatMap` và các operators |
| Demand protocol | Không | Không | Không | `request(n)` |
| Hủy | API cụ thể | `cancel` best effort | Tùy implementation; `CompletableFuture` có cancellation | `Subscription.cancel` best effort |
| Lỗi | Throw | `ExecutionException` qua `get` | Exceptional completion | `onError` terminal |
| Phù hợp | CRUD đơn giản | Legacy executor task | Nhiều one-shot operations | Streams, pipelines, backpressure |

**Một `Publisher` không mặc định là async**: `Flux.range(1,10)` có thể phát phần tử ngay trên thread đang gọi `request(n)`. Reactive Streams là một **protocol signaling/demand**, còn threading là lựa chọn của implementation.

### 2.2. Async không chắc nhanh hơn về latency

Một truy vấn Redis mất 15 ms không tự giảm thành 1 ms khi dùng callback; async giúp một thread phục vụ nhiều tác vụ I/O đang chờ và có thể cải thiện **concurrency/throughput** khi workload phù hợp. CPU, database capacity, network và memory vẫn là các tài nguyên giới hạn.

### 2.3. Offload blocking khác non-blocking driver

```text
HTTP event-loop  -> submit task -> ExecutorService -> blocking MongoDB sync call
      |                                  |
      | returns quickly                 | worker waits for DB
      v                                  v
serve next request                  complete future later
```

Caller có thể nhận `Future` ngay, nhưng worker vẫn bị chặn. Ngược lại, một driver non-blocking sử dụng callbacks/event-loop để xử lý response mà không cần giữ một worker thread sleeping cho mỗi I/O đang chờ.

Java 21+ có virtual threads, giúp nhiều workload synchronous blocking I/O mở rộng concurrency dễ hơn, nhưng **không tăng capacity database**, không tạo backpressure và vẫn cần giới hạn pool connections/in-flight requests.

## 3. Đồng bộ: hợp với tác vụ đơn giản, không nên block event-loop

Một port đọc đồng bộ:

```java
record ShipmentView(String shipmentId, String status) {}

interface BlockingShipmentReader {
    ShipmentView findById(
        String authenticatedTenantId,
        String shipmentId
    );
}

final class ShipmentService {
    private final BlockingShipmentReader reader;

    ShipmentService(BlockingShipmentReader reader) {
        this.reader = reader;
    }

    ShipmentView load(
        String tenantId, String shipmentId
    ) {
        ShipmentView shipment =
            reader.findById(tenantId, shipmentId);

        if (shipment == null) {
            throw new IllegalArgumentException(
                "Shipment not found");
        }
        return shipment;
    }
}
```

Trong một synchronous MongoDB/Redis/Neo4j call, lời gọi `findById` thường chờ socket/database trả response, giữ thread caller bận ở trạng thái waiting. Với server servlet đủ threads, điều này có thể hoàn toàn hợp lý. Với Spring WebFlux/Netty event-loop, gọi driver đồng bộ trực tiếp có thể khiến **một truy vấn chậm chặn hàng loạt requests** cùng dùng I/O thread.

### 3.1. Đồng bộ không có nghĩa luôn lấy một row

```java
List<ShipmentView> loadAllShipments();
```

Nếu method trên materialize hàng triệu records, heap có thể đầy dù repository trả kết quả đúng. Dù chọn sync hay async, cần page size, cursor, limit, timeout và load-test nếu kết quả lớn.

### 3.2. Ranh giới transaction thường dễ thấy hơn

```text
Open session/transaction
  -> execute query (blocks)
  -> map to DTO
  -> commit/close
  -> return DTO
```

Khi chuyển sang async/reactive, **không được** đóng session ngay sau khi method trả một stage/publisher nếu query sẽ tiếp tục thực thi về sau. Vòng đời phải bao cả giai đoạn thực sự tiêu thụ kết quả.

## 4. `Future<T>`: một handle cho kết quả đang chờ

`java.util.concurrent.Future<T>` có:
- `get()`: chờ hoàn tất, **block** caller.
- `get(timeout, unit)`: dừng chờ và ném `TimeoutException` nếu chưa xong.
- `isDone()/isCancelled()`: kiểm tra trạng thái, không phải callback.
- `cancel(mayInterruptIfRunning)`: yêu cầu hủy; có thể không dừng I/O đã gửi đi.

### 4.1. Ví dụ `ExecutorService`

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class FutureReadExample {
    static ShipmentView read(
        BlockingShipmentReader reader,
        String tenantId, String shipmentId
    ) throws Exception {
        ExecutorService executor =
            Executors.newFixedThreadPool(4);

        try {
            Future<ShipmentView> task = executor.submit(
                () -> reader.findById(tenantId, shipmentId)
            );

            try {
                return task.get(500, TimeUnit.MILLISECONDS);
            } catch (TimeoutException timeout) {
                task.cancel(true);
                throw timeout;
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Ví dụ tạo executor trong method để minh họa đầy đủ lifecycle; **production phải tái sử dụng bounded executor được quản lý ở cấp ứng dụng**, không mở một thread pool cho mỗi HTTP request.

### 4.2. Timeout của caller khác timeout của database

`get(500ms)` ngừng **đợi** sau 500 ms; nó không đảm bảo truy vấn chưa chạy hoặc write chưa commit. `cancel(true)` có thể interrupt worker nhưng không nhất thiết rollback một thao tác database. Bên cạnh caller timeout, cần cấu hình request timeout của driver, retry budget và idempotency cho các lệnh ghi.

### 4.3. Điểm yếu của `Future` thuần khi ghép operations

Nếu cần đọc hai `Future` từ MongoDB và Redis, ứng dụng thường phải `get()` hai lần, tự đếm deadline, unwrap `ExecutionException` và quản lý cancel. Nếu các worker cùng chờ nhau trong một pool nhỏ, còn có nguy cơ deadlock do **thread starvation**. `Future` thiếu combinators chuẩn để ghép một cách khai báo, là động lực dùng `CompletionStage`.


## 5. `CompletionStage<T>`: ghép các tác vụ bất đồng bộ

`java.util.concurrent.CompletionStage<T>` diễn đạt một kết quả hoặc lỗi sẽ được hoàn tất. Các phép kết hợp thường dùng:

| Phép | Vai trò | Lưu ý |
| --- | --- | --- |
| `thenApply` | Chuyển `T` thành `R` | Callback có thể chạy trên thread hoàn tất stage |
| `thenCompose` | `T -> CompletionStage<R>` và flatten | Phù hợp hai I/O có phụ thuộc |
| `thenCombine` | Ghép kết quả từ hai stages | Hai nguồn cần khởi tạo độc lập nếu muốn overlap |
| `exceptionally` | Xử lý lỗi bằng giá trị fallback | Có thể che sự cố nếu dùng quá rộng |
| `handle` | Biến đổi success hoặc failure | Cần phân biệt lỗi nghiệp vụ và hạ tầng |
| `whenComplete` | Quan sát success/error | Thường để đo metrics/log |
| `thenApplyAsync` | Đưa callback sang executor | Chỉ định bounded executor khi cần |

`CompletableFuture<T>` implements **cả `Future<T>` và `CompletionStage<T>`**. Nhưng không phải mọi `CompletionStage` đều là một `CompletableFuture` để caller hoàn tất/hủy tùy ý.

### 5.1. `thenApply` và `thenCompose` không giống nhau

```java
import java.util.concurrent.CompletionStage;

interface AsyncShipmentStore {
    CompletionStage<ShipmentView> findShipment(
        String tenantId, String shipmentId
    );
}

interface AsyncHistoryStore {
    CompletionStage<String> findLatestEvent(
        String tenantId, String shipmentId
    );
}

final class StageComposition {
    static CompletionStage<String> latest(
        AsyncShipmentStore shipments,
        AsyncHistoryStore events,
        String tenantId, String shipmentId
    ) {
        return shipments.findShipment(
                tenantId, shipmentId
            ).thenCompose(shipment ->
                events.findLatestEvent(
                    tenantId, shipment.shipmentId()
                )
            );
    }
}
```

`thenCompose` làm phẳng kết quả thành `CompletionStage<String>`. Nếu dùng `thenApply` với callback trả stage, sẽ tạo `CompletionStage<CompletionStage<String>>`: stage lồng nhau chưa được compose đúng.

### 5.2. Ghép hai sources độc lập

```java
record ShipmentAndEta(
    ShipmentView shipment,
    String eta
) {}

CompletionStage<ShipmentAndEta> loadTogether(
    AsyncShipmentStore shipments,
    AsyncHistoryStore etaStore,
    String tenantId, String shipmentId
) {
    CompletionStage<ShipmentView> base =
        shipments.findShipment(tenantId, shipmentId);

    CompletionStage<String> eta =
        etaStore.findLatestEvent(tenantId, shipmentId);

    return base.thenCombine(eta, ShipmentAndEta::new);
}
```

Hai calls đã được khởi tạo trước `thenCombine` nên có thể chạy đồng thời nếu adapters thật sự phát request ngay. Không coi kết quả MongoDB và Redis là **cùng transaction/snapshot** chỉ vì hai stages được ghép.

### 5.3. Stage không có backpressure

Một `CompletionStage<List<Row>>` vẫn chỉ hoàn tất **một lần**, mang toàn bộ danh sách. Consumer không thể `request(20)` qua API này để yêu cầu chỉ 20 rows mỗi đợt. Nếu muốn page-by-page, dùng `CompletionStage<Page<Row>>` và cursor riêng; nếu muốn stream theo demand, dùng Publisher có driver hỗ trợ.

### 5.4. Callback có thể làm nghẽn thread I/O

`thenApply` không có hậu tố Async có thể chạy trên thread hoàn tất stage. Với driver/event-loop, parse dữ liệu rất nặng hoặc gọi blocking API trong callback có thể làm chậm cả nhóm kết nối. Khi cần, dùng `thenApplyAsync(fn, managedExecutor)`; không đẩy mọi blocking task vào common pool mặc định mà không giới hạn.

## 6. `CompletableFuture`: eager scheduling, timeout và lỗi

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<ShipmentView> offloadBlocking(
    BlockingShipmentReader reader,
    Executor boundedBlockingExecutor,
    String tenantId, String shipmentId
) {
    return CompletableFuture.supplyAsync(
        () -> reader.findById(tenantId, shipmentId),
        boundedBlockingExecutor
    );
}
```

`supplyAsync` lên lịch công việc **ngay khi gọi**, không chờ subscription. Đây là **đưa I/O blocking sang worker threads**, chưa phải native non-blocking driver. Executor phải có capacity và queue bounded phù hợp.

### 6.1. Timeout không đồng nghĩa đã dừng database

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<ShipmentView> withDeadline(
    CompletableFuture<ShipmentView> original
) {
    return original.orTimeout(
        500, TimeUnit.MILLISECONDS
    );
}
```

`orTimeout` hoàn tất future exceptionally sau thời hạn nếu chưa xong, **không bảo đảm dừng query hoặc rollback một write đã gửi**. Nó tác động vào chính `original`; nếu nhiều consumers chia sẻ future, timeout có thể ảnh hưởng tất cả.

`completeOnTimeout(defaultValue,...)` còn đổi lỗi thành giá trị mặc định. Chỉ dùng fallback ở thành phần phụ như ETA hiển thị, không dùng làm receipt cho thanh toán hoặc kết luận “ghi chưa xảy ra”.

### 6.2. Lỗi được truyền qua completion channel

`exceptionally` có thể tạo fallback, `handle` xử lý cả success/error, `whenComplete` ghi log/metric. Khi ai đó gọi `get()`, lỗi có thể được bọc trong `ExecutionException`; `join()` thường bọc `CompletionException`. Unwrap để phân loại timeout, validation, auth, network failure, retryable error và unknown write outcome.

`CompletionStage` không có phương thức `cancel()` chung. `CompletableFuture.cancel()` thay trạng thái của future nhưng không hứa hủy thao tác DB thực sự.

## 7. Reactive Streams: hợp đồng `Publisher/Subscriber/Subscription`

Reactive Streams for JVM định nghĩa:

```java
// Hình thức rút gọn, không khai báo lại trong project.
interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T value);
    void onError(Throwable failure);
    void onComplete();
}
interface Subscription {
    void request(long n);
    void cancel();
}
interface Processor<T, R>
    extends Subscriber<T>, Publisher<R> {}
```

```mermaid
sequenceDiagram
    participant D as Downstream Subscriber
    participant U as Upstream Publisher
    D->>U: subscribe(subscriber)
    U-->>D: onSubscribe(subscription)
    D->>U: request(2)
    U-->>D: onNext(row1)
    U-->>D: onNext(row2)
    Note over D,U: Hết demand, chưa được phát row3
    D->>U: request(1)
    U-->>D: onNext(row3)
    U-->>D: onComplete()
```

Quy tắc:
1. Subscriber nhận `Subscription` thông qua `onSubscribe`.
2. Tổng số tín hiệu `onNext` không được vượt quá demand đã yêu cầu.
3. `request(n)` phải có `n > 0`; `request(0)` hoặc số âm là protocol violation và được báo `onError` theo specification.
4. Publisher có thể phát **ít hơn** demand rồi kết thúc bằng `onComplete` hoặc `onError`.
5. Mỗi subscription kết thúc bằng **một** terminal signal; không phát tiếp sau terminal.
6. Các tín hiệu cho một subscriber phải được **serial hóa**, không gọi `onNext` cạnh tranh thiếu đồng bộ.
7. `cancel` là yêu cầu dừng/cleanup, không phải transaction rollback.
8. `null` không phải item hợp lệ trong Reactive Streams.
9. Một publisher có thể hot, cold hoặc chỉ hỗ trợ một subscriber; không giả định mọi publisher đều chạy lại và replay.

### 7.1. Java `Flow` là họ kiểu khác

`java.util.concurrent.Flow.Publisher/Subscriber/Subscription` từ Java 9 có semantics tương tự nhưng không phải cùng Java type với `org.reactivestreams.Publisher` mà Reactor/Spring sử dụng. Nếu kết nối các hệ này cần bridge/adapter, không cast trực tiếp. Neo4j Java Driver có những API reactive qua Java Flow và qua Reactive Streams ở các package khác nhau tùy phiên bản.

## 8. Backpressure: `request(n)` và giới hạn tài nguyên

```text
Không backpressure:
DB: 20,000 rows/s -> queue không giới hạn -> worker: 100 rows/s
                       (tăng heap)

Có điều tiết:
subscriber request(20) -> publisher gửi rows theo demand
xử lý xong -> subscriber request thêm
```

Ví dụ Reactor dùng `BaseSubscriber`:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class DemandExample {
    static void demonstrate() {
        Flux.range(1, 5)
            .doOnRequest(n ->
                System.out.println("demand=" + n))
            .subscribe(new BaseSubscriber<Integer>() {
                @Override
                protected void hookOnSubscribe(
                    Subscription subscription
                ) {
                    request(1);
                }

                @Override
                protected void hookOnNext(Integer value) {
                    System.out.println("received=" + value);
                    request(1);
                }

                @Override
                protected void hookOnComplete() {
                    System.out.println("done");
                }
            });
    }
}
```

Nguồn `Flux.range` đồng bộ, cho thấy reactive protocol **không bắt buộc I/O hoặc thread riêng**. Trên driver thật, `request(1)` có thể quá nhỏ và tạo overhead; đo batch/prefetch.

### 8.1. Demand không bằng số reads từ đĩa

Driver có thể prefetch pages, mạng có socket buffers, operators `flatMap/publishOn` có internal queues, database có server-side processing riêng. `request(10)` giới hạn **số `onNext` tới subscriber**, không hứa disk chỉ đọc 10 rows hoặc memory tuyệt đối tối đa 10 objects.

### 8.2. `subscribe()` thường yêu cầu unbounded

Nhiều overload `Flux.subscribe(...)` với lambda mặc định yêu cầu `Long.MAX_VALUE` (effectively unbounded). Muốn quản lý demand dùng `BaseSubscriber`, operator bounded concurrency hoặc policy cụ thể.

Một `onBackpressureBuffer()` không có giới hạn chỉ chuyển áp lực sang heap. Nếu source nóng không thể chậm lại, đặt buffer hữu hạn, overflow strategy và quy tắc bỏ dữ liệu/chặn producer có ý thức.

## 9. `Mono` và `Flux` của Project Reactor

- `Mono<T>`: kết thúc với 0 hoặc 1 phần tử hoặc lỗi.
- `Flux<T>`: 0..N phần tử; có thể không kết thúc với nguồn live.
- `map`: biến đổi đồng bộ từng giá trị.
- `flatMap`: tạo inner publishers và ghép kết quả, có thể song song/đảo thứ tự.
- `concatMap`: giữ thứ tự các inner publishers, ít concurrency hơn.
- `take(n)`: lấy n phần tử rồi dừng subscription upstream theo khả năng.
- `collectList`: gom mọi phần tử vào RAM, phải đặt bound với luồng lớn.
- `timeout`: báo lỗi theo deadline, không bảo đảm hủy DB write.
- `retryWhen`: có thể subscribe lại nguồn và **chạy lại side effect**.

### 9.1. `map` khác `flatMap`

Giả sử `repository.findById(id)` trả `Mono<ShipmentView>`:

```java
Flux<String> ids = Flux.just("S-1", "S-2", "S-3");

Flux<ShipmentView> result =
    ids.flatMap(repository::findById);
```

Đây là snippet minh họa (`repository` là biến ứng dụng), không phải method tự chạy độc lập. Nếu dùng `map(repository::findById)`, ta nhận `Flux<Mono<ShipmentView>>` chưa được flatten.

### 9.2. Concurrency và thứ tự

```java
Flux<ShipmentView> concurrent =
    ids.flatMap(repository::findById, 8);

Flux<ShipmentView> ordered =
    ids.concatMap(repository::findById);
```

`flatMap(...,8)` giới hạn 8 inner publishers đồng thời **tại toán tử này**, không tự đặt quota trên toàn hệ thống. `concatMap` đảm bảo thứ tự phát tương ứng với nguồn đầu vào, nhưng có thể giảm throughput; `flatMapSequential` có thể kết hợp concurrency với order bằng cách buffer.

### 9.3. `Mono.just(blockingCall())` không reactive

```java
// SAI nếu gọi trên event-loop: method đã block trước khi tạo Mono.
Mono<ShipmentView> incorrect =
    Mono.just(blockingReader.findById("SHOP-A", "S-101"));
```

Một Mono object không tự khiến code khởi tạo giá trị trở thành non-blocking. Nếu chỉ có API blocking, cần bridge bằng dedicated scheduler (phần sau).

## 10. Cold/hot và double subscription

```java
import reactor.core.publisher.Mono;

Mono<String> deferred = Mono.defer(() -> {
    System.out.println("starting work at subscribe");
    return Mono.just("value");
});
```

`Mono.defer` tạo nguồn theo **mỗi lần subscribe**. Nhiều reactive database queries cold có thể gửi query mới cho mỗi subscriber. Một Publisher từ Cassandra Java Driver còn có thể là **cold nhưng unicast/single-subscription**, nên không được tùy ý subscribe hai lần trên cùng instance.

### 10.1. Một write có thể chạy hai lần

```java
// Pseudocode: writeOperation() tạo một cold publisher có side effect.
Mono<Void> write = writeOperation();
write.subscribe();
write.subscribe(); // Có thể gửi hai writes.
```

`retryWhen`, HTTP retry hoặc hai subscriptions cũng có thể kích hoạt lại thao tác ghi. Idempotency/operation ID, conditional writes và DB transactions phù hợp mới bảo vệ correctness; `Mono` không tự đảm bảo exactly-once.

### 10.2. `cache/share` có chi phí và semantics

`share` có thể làm nhiều subscribers dùng chung upstream; `cache` có thể replay/giữ data và terminal signals. Nếu cache một Flux trả hàng triệu rows, memory có thể bùng nổ. Với hot Pub/Sub, dữ liệu phát trước subscription có thể không replay; với Kafka/Redis Streams, cần thiết kế consumer offset/ack riêng.

### 10.3. Resource phải nằm trong vòng đời subscription

Đừng mở Mongo/Neo4j session/transaction ngoài pipeline rồi trả `Flux` nhưng đóng session khi method return. Vì I/O có thể chưa bắt đầu trước `subscribe`, session đã đóng quá sớm hoặc bị giữ vô hạn nếu không có subscriber. Dùng `usingWhen`, resource-scoped operators hoặc transaction framework theo driver, đảm bảo cleanup cho `complete`, `error` và `cancel`.


## 11. Bridge API đồng bộ sang Reactor: cô lập blocking, không giả vờ non-blocking

Khi dự án chỉ có synchronous driver hoặc SDK, vẫn có thể đưa nó vào pipeline Reactor để giữ khả năng tích hợp. Một mẫu phổ biến:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

final class BlockingToReactiveAdapter {
    private final BlockingShipmentReader blockingReader;

    BlockingToReactiveAdapter(
        BlockingShipmentReader blockingReader
    ) {
        this.blockingReader = blockingReader;
    }

    Mono<ShipmentView> findById(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return Mono.fromCallable(() ->
                blockingReader.findById(
                    authenticatedTenantId, shipmentId
                )
            )
            .subscribeOn(Schedulers.boundedElastic())
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Shipment not found")
            ));
    }
}
```

Điểm quan trọng:

- `fromCallable` **trì hoãn việc gọi** tới khi subscribe.
- `subscribeOn(boundedElastic())` chuyển thực thi của source sang scheduler phù hợp cho blocking work, tránh chặn Netty event-loop.
- Code database vẫn **chặn một thread** trong lúc chờ I/O; đây là adapter blocking, không phải native reactive driver.
- `boundedElastic` có giới hạn pool/queue tùy Reactor release và cấu hình; nếu workload quá tải vẫn có thể latency tăng, queue đầy hoặc bị từ chối.
- `Mono.fromCallable` trả `null` sẽ hoàn tất rỗng; `switchIfEmpty` diễn đạt not-found theo contract ví dụ.
- Không dùng `Schedulers.parallel()` cho blocking I/O. Scheduler này chủ yếu phục vụ CPU-bound tasks ngắn.

### 11.1. `subscribeOn` và `publishOn` khác nhau

```text
Source (fromCallable blocking read)
    |
    | subscribeOn(boundedElastic)
    v
Execute read on boundedElastic thread
    |
    v
map (CPU-light)
    |
    | publishOn(parallel)
    v
Further CPU transformations
```

`subscribeOn` ảnh hưởng ngữ cảnh subscribe/upstream source, còn `publishOn` chuyển execution context cho downstream operators từ vị trí ấy. Đặt `publishOn` **sau một lời gọi blocking đã xảy ra** không cứu được event-loop. Không thêm scheduler tùy ý vào mọi bước vì context switching cũng có chi phí.

### 11.2. Một `Mono.just(blockingCall())` là anti-pattern

```java
// Sai: blockingCall thực hiện ngay khi expression được đánh giá.
Mono<ShipmentView> bad =
    Mono.just(blockingReader.findById("SHOP-A", "S-101"));
```

`Mono.just` chỉ bọc **giá trị đã có**, không trì hoãn computation. Với event-loop có nhiều clients, lỗi này rất nguy hiểm dù chữ ký trả `Mono` trông đúng.

### 11.3. Java 21 virtual threads là lựa chọn khác

Trong service dùng Java 21+, virtual threads có thể làm synchronous I/O thuận tiện về mô hình lập trình khi drivers/JDK phù hợp. Nhưng vẫn phải giới hạn DB connections, in-flight queries, tổng rows, retry storm và memory. Không phải mọi library tránh pinning/carrier-thread contention như nhau; đánh giá workload thật trước khi quyết định dùng virtual threads hay reactive end-to-end.

## 12. Bridge `CompletionStage` thành `Mono`: lazy hay eager?

Nếu một driver có one-shot async API:

```java
import reactor.core.publisher.Mono;

final class StageToMonoAdapter {
    private final AsyncShipmentStore store;

    StageToMonoAdapter(AsyncShipmentStore store) {
        this.store = store;
    }

    Mono<ShipmentView> read(
        String tenantId, String shipmentId
    ) {
        return Mono.fromCompletionStage(() ->
            store.findShipment(tenantId, shipmentId)
        );
    }
}
```

Supplier overload của `Mono.fromCompletionStage` khởi tạo stage **khi subscribe** (ở các phiên bản Reactor hỗ trợ overload này). Nếu viết:

```java
CompletionStage<ShipmentView> alreadyStarted =
    store.findShipment("SHOP-A", "S-101");

Mono<ShipmentView> wrapper =
    Mono.fromCompletionStage(alreadyStarted);
```

I/O có thể **đã bắt đầu** trước `subscribe`, vì tạo một stage không nhất thiết lazy. Việc có bao nhiêu subscribers dùng chung stage và tác vụ có bị cancel phụ thuộc adapter/implementation, không mặc định mỗi subscriber tạo request mới.

### 12.1. Cancellation khi bridge không có một kết luận chung

Reactor ở các phiên bản nhất định có thể propagate `cancel` tới `Future/CompletableFuture` khi dùng `fromFuture` hoặc `fromCompletionStage`. Nhưng:
- Một `CompletionStage` có thể không hỗ trợ cancel thông qua API chung.
- Cancel future không bảo đảm database request đã được ngắt.
- Driver có thể đã gửi write hoặc đóng transaction trước khi tín hiệu cancel tới.
- Chi tiết các overload/cờ suppress-cancel khác nhau theo Reactor release.

Kiểm tra **phiên bản Reactor đang dùng** và behavior của driver thay vì tuyên bố chắc chắn “cancel Mono = cancel SQL/NoSQL query”.

### 12.2. Từ stream nhiều phần tử sang một `CompletionStage` là phép gom dữ liệu

Một `Flux<Row>` có thể được chuyển thành `Mono<List<Row>>` bằng `collectList()`, rồi thành future theo API tương ứng. Nhưng việc này **materialize mọi row**. Chỉ làm khi có max rows/bytes trước đó:

```java
Mono<java.util.List<String>> bounded =
    eventIds.take(100)
        .collectList();
```

`eventIds` là `Flux<String>` đã tạo từ một nguồn có giới hạn quyền/partition. `take(100)` yêu cầu tối đa 100 items ở downstream nhưng upstream có thể prefetch theo driver; vẫn cần page size/timeout/response bound.

## 13. MongoDB: synchronous driver khác Reactive Streams driver

MongoDB Java có các đường truy cập đồng bộ và Reactive Streams. Chọn đúng artifact/driver version; **không lấy synchronous `MongoCollection` rồi cho rằng trả `Flux` là tự non-blocking**.

### 13.1. MongoDB Reactive Streams Driver trả `Publisher`

Ví dụ (giả định collection reactive và indexes phù hợp):

```java
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

final class MongoReactiveShipmentReader {
    private final MongoCollection<Document> collection;

    MongoReactiveShipmentReader(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    Mono<Document> findOne(
        String tenantId, String shipmentId
    ) {
        return Mono.from(
            collection.find(
                and(
                    eq("tenantId", tenantId),
                    eq("_id", shipmentId)
                )
            ).first()
        );
    }

    Flux<Document> recent(
        String tenantId, int maxRows
    ) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException(
                "maxRows must be in 1..100");
        }

        return Flux.from(
            collection.find(eq("tenantId", tenantId))
                .sort(descending("eventTime"))
                .limit(maxRows)
        );
    }
}
```

`Mono.from` lấy tối đa một document từ `Publisher`; `Flux.from` xử lý stream. Query MongoDB vẫn phải có **index, predicate tenant, sorting và server-side limit**: backpressure không biến collection scan thiếu index thành rẻ.

### 13.2. Spring Data Reactive MongoDB

`ReactiveMongoTemplate` và reactive repositories có thể trả `Mono`/`Flux` trong Spring Data MongoDB, với transaction/session/codec/error translation do framework hỗ trợ. Không áp một transaction từ synchronous `MongoTemplate` sang `ReactiveMongoTemplate` rồi tin transaction context tự chuyển. Reactive transaction context gắn với subscription/context của framework; phải dùng transaction operator/manager tương thích.

### 13.3. Tài nguyên MongoDB không tự đóng lúc method return

Nếu một pipeline đọc cursor qua nhiều pages, hãy để nó tiêu thụ và cleanup theo vòng đời driver/subscription. `take(n)` có thể yêu cầu cancel cursor, nhưng không hứa server ngay lập tức không còn work hoặc response đã được flush; test cursor lifecycle và server metrics.

## 14. Redis: `ReactiveRedisTemplate`, cache và streams

Spring Data Redis reactive API thường chạy trên Lettuce reactive connection và trả `Mono`/`Flux`. Một GET là **one-shot Mono**, còn việc duyệt `SCAN` hoặc đọc một stream có thể nhiều phần tử.

```java
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.ScanOptions;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveTrackingCache {
    private final ReactiveStringRedisTemplate redis;

    ReactiveTrackingCache(
        ReactiveStringRedisTemplate redis
    ) {
        this.redis = redis;
    }

    Mono<String> latestStatus(
        String tenantId, String shipmentId
    ) {
        String key =
            "tracking:" + tenantId + ":" + shipmentId;
        return redis.opsForValue().get(key);
    }

    Flux<String> scanTrackingKeys() {
        return redis.scan(
            ScanOptions.scanOptions()
                .match("tracking:*")
                .count(100)
                .build()
        ).take(100);
    }
}
```

- `get` thường trả `Mono.empty()` nếu key không tồn tại; cần phân biệt **cache miss** với `onError` do timeout/ACL/cluster failure.
- `scan` có cursor và hỗ trợ streaming; `count(100)` là **hint cho SCAN**, không là số keys chính xác mỗi lệnh. `take(100)` cắt đầu ra; không bảo đảm toàn keyspace đã được xem.
- Không dùng `KEYS tracking:*` trên keyspace lớn để thay `SCAN` chỉ vì nó dễ viết.
- Redis Pub/Sub là push và không lưu message theo kiểu queue bền có ACK; không suy stream reactive sẽ tạo durability/backpressure upstream phù hợp.
- Redis Streams có consumer groups, pending entries và `XACK`; reactive operators không tự xác nhận message sau khi effect thành công.

### 14.1. Cache error khác cache miss

```java
Mono<String> status = redis.opsForValue().get(key)
    .switchIfEmpty(Mono.just("CACHE_MISS"));
```

`switchIfEmpty` chỉ xử lý **empty success**. Nếu Redis bị timeout, `onError` vẫn phải được phân loại. Có thể fallback tới MongoDB base table khi cache là optional, nhưng không fallback bừa nếu Redis đang giữ idempotency/lock/session state có yêu cầu bảo toàn khác.

## 15. Cassandra: sync `ResultSet`, async `CompletionStage` và reactive `Publisher`

Apache Cassandra Java Driver 4.x có nhiều execution models:

| Đường đọc | API thường gặp | Hành vi cần nhớ |
| --- | --- | --- |
| Đồng bộ | `session.execute(statement)` | `ResultSet` iterator có thể tự tải page kế và block |
| Bất đồng bộ | `session.executeAsync(statement)` | `CompletionStage<AsyncResultSet>`; `fetchNextPage` lấy trang có chủ đích |
| Reactive | `session.executeReactive(statement)` | Reactive `Publisher` phát `ReactiveRow`, demand điều tiết hàng trả |

### 15.1. Reactive query

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

import reactor.core.publisher.Flux;

final class CassandraReactiveHistory {
    private final CqlSession session;

    CassandraReactiveHistory(CqlSession session) {
        this.session = session;
    }

    Flux<String> statuses(BoundStatement statement) {
        return Flux.defer(() ->
            Flux.from(session.executeReactive(statement))
                .map(row -> row.getString("status_code"))
        );
    }
}
```

Ví dụ giả định statement đã được chuẩn bị với **partition key đầy đủ**, consistency, timeout và page size theo business contract. Dùng `Flux.defer` để mỗi subscription tạo một **reactive result set mới**: một số implementations của driver có contract **cold, unicast, single-subscription only**. Không dùng cùng instance Publisher với hai subscribers nếu driver không cho phép.

### 15.2. Bất đồng bộ từng page vẫn hữu ích dù không dùng Reactive Streams

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(boundStatement);

CompletionStage<AsyncResultSet> second =
    first.thenCompose(page -> {
        if (!page.hasMorePages()) {
            return java.util.concurrent
                .CompletableFuture.completedFuture(page);
        }
        return page.fetchNextPage();
    });
```

Đây là one-shot async **per page**, phù hợp HTTP API lấy một trang và trả cursor. `AsyncResultSet.currentPage()` cho phép đọc các hàng của page hiện tại mà không tự lấy trang khác; còn một ReactiveResultSet có thể được tiêu thụ qua `request(n)`.

Không đổi sang reactive chỉ vì muốn `fetchNextPage`; nếu consumer chỉ cần một trang, async CompletionStage thường đủ đơn giản.

### 15.3. Reactive write cần được subscribe, kể cả khi không trả rows

Một thao tác `INSERT` thực thi reactively có thể **không phát `onNext`**, chỉ báo `onComplete` hoặc `onError`. Dùng `then()`/completion để biết command đã được subscribe và hoàn tất:

```java
Mono<Void> completedWrite =
    Flux.from(session.executeReactive(writeStatement))
        .then();
```

Nếu chỉ gọi `session.executeReactive(writeStatement)` bên trong `doOnNext` mà **không có ai subscribe Publisher được trả**, command có thể chưa được thực hiện. Đồng thời, completion không chứng minh nhiều kho khác đã commit hay nguồn replica khác đã hội tụ; còn tùy write consistency/durability.

## 16. Neo4j: giữ session sống đến khi stream kết thúc

Neo4j Java Driver có sync, async và reactive APIs. Với những release hiện đại, package `org.neo4j.driver.reactivestreams` dùng Reactive Streams, còn `org.neo4j.driver.reactive` là họ Java Flow. Ví dụ dưới dùng **Reactive Streams variant**, cần xác minh đúng dependency/driver release.

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class Neo4jReactiveHubs {
    private final Driver driver;
    private final String database;

    Neo4jReactiveHubs(
        Driver driver, String database
    ) {
        this.driver = driver;
        this.database = database;
    }

    Flux<String> reachableHubIds(
        String tenantId, String sourceHub
    ) {
        String cypher = """
            MATCH (h:Hub {
                tenantId: $tenantId,
                hubId: $sourceHub
            })-[:NEXT_HOP*1..3]->(destination:Hub)
            WHERE destination.tenantId = $tenantId
            RETURN DISTINCT destination.hubId AS hubId
            LIMIT 100
            """;

        return Flux.usingWhen(
            Mono.fromSupplier(() ->
                driver.session(
                    ReactiveSession.class,
                    SessionConfig.forDatabase(database)
                )
            ),
            rxSession ->
                Mono.fromDirect(
                    rxSession.run(
                        cypher,
                        Map.of(
                            "tenantId", tenantId,
                            "sourceHub", sourceHub
                        )
                    )
                )
                .flatMapMany(ReactiveResult::records)
                .map(record ->
                    record.get("hubId").asString()
                ),
            ReactiveSession::close
        );
    }
}
```

`Flux.usingWhen` cấp phát session **lúc subscription** và đảm bảo cleanup sau complete/error/cancel theo resource lifecycle. `ReactiveResult.records()` phát các records từ Cypher. Không gọi `block()` trong event-loop của Spring WebFlux rồi quay trở lại trả Mono.

**Cảnh báo correctness:** ví dụ chỉ kiểm tra tenant ở start/destination; graph có thể có **node trung gian thuộc tenant khác**. Một graph nhiều tenant cần kiểm tra toàn bộ path/relationships hoặc model loại quan hệ an toàn ngay từ đường ghi. Cú pháp `*1..3` giới hạn chiều dài path, còn `LIMIT 100` chỉ giới hạn rows sau `DISTINCT`: database vẫn có thể phải xét rất nhiều paths. Reactive backpressure **không thay thế** bounded traversal, tenant isolation hoặc `EXPLAIN/PROFILE`.

### 16.1. Managed reactive transactions có thể retry

Với `executeRead/executeWrite`, callback có thể được gọi lại sau transient failure tùy release/driver. Một vài implementation còn có thể đã phát một số records trước retry; phải xem behavior version cụ thể. Không đặt external side effects (gửi payment, ghi Redis, email) trong callback thiếu idempotency, và không giả định mọi `onNext` chỉ đến đúng một lần khi driver đang retry một streaming transaction.

### 16.2. Reactive result không là transaction sau khi session đóng

Không trả một `ReactiveResult` object rồi đóng session ở cuối method; caller sẽ subscribe sau và nhận lỗi do resource không còn hợp lệ. Hãy map thành DTO **trong reactive chain**, cùng resource scope và transaction scope.


## 17. Xử lý lỗi và dữ liệu rỗng: đừng biến `onError` thành `onComplete`

Ở một reactive stream, ba trạng thái quan trọng:

```text
Có dữ liệu:
  onSubscribe -> onNext(Order) -> onComplete

Không có dữ liệu (đọc thành công):
  onSubscribe -> onComplete

Đọc thất bại:
  onSubscribe -> onError(DatabaseTimeoutException)
```

`Mono.empty()` biểu thị một kết quả **không có item khi nguồn hoàn tất thành công**. Nó khác lỗi authorization, driver timeout, partition unavailable hoặc query validation.

### 17.1. `switchIfEmpty` và `onErrorResume` giải quyết hai bài toán khác nhau

```java
import reactor.core.publisher.Mono;

Mono<String> cacheValue(
    Mono<String> redisLookup
) {
    return redisLookup
        .switchIfEmpty(Mono.just("NOT_CACHED"));
}
```

`switchIfEmpty` chỉ xử lý empty success. Nếu Redis lỗi, pipeline vẫn phát `onError`. Khi cache là optional và **nguồn MongoDB mới là có thẩm quyền**, có thể dùng `onErrorResume` có điều kiện để đọc lại MongoDB; nhưng phải phân loại chính xác cache timeout và không che lỗi authentication, data corruption hoặc yêu cầu nhất quán bắt buộc.

```java
Mono<String> optionalCacheRead(
    Mono<String> cache,
    Mono<String> authoritativeFallback
) {
    return cache.onErrorResume(
        error -> isRecoverableCacheFailure(error),
        error -> authoritativeFallback
    );
}
```

Hàm `isRecoverableCacheFailure` là một **policy helper do ứng dụng phải định nghĩa**, không mặc định có trong Reactor. Không dùng `onErrorResume(error -> Mono.empty())` trên mọi lỗi rồi trả API “không có đơn” khi thực chất backend unavailable.

### 17.2. Error có thể đi qua nhiều kiểu wrapper

| Mô hình | Kênh lỗi | Cần lưu ý |
| --- | --- | --- |
| Đồng bộ | `throw` | Error xuất hiện ngay khi call |
| `Future` | `get()` ném `ExecutionException` hoặc lỗi khác | Unwrap cause, timeout gọi `get` riêng |
| `CompletionStage` | Exceptional completion | Callback xử lý `CompletionException` hoặc wrapped error |
| `Mono/Flux` | `onError` terminal | Error không đồng nghĩa empty; xử lý trong chain |
| Cross-store pipeline | Có thể lỗi ở một nguồn phụ | Chọn fallback có phù hợp business contract không? |

Một API trả thành công nhưng không có item phải là **bằng chứng đọc thành công theo đúng nguồn/consistency**, không phải catch-all exception.

### 17.3. Retry có thể subscribe lại và nhân đôi tác dụng phụ

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<Void> writeWithRetry(Mono<Void> write) {
    return write.retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isRetryableFailure)
    );
}
```

`isRetryableFailure` là một policy method ví dụ. **Chỉ retry thao tác ghi khi thực sự idempotent hoặc có operation receipt/conditional write**. Với increment counter, sự kiện thanh toán, Redis `INCR`, Cassandra `COUNTER` hoặc transaction callback có side effects, mạng timeout có thể xảy ra **sau khi write đã commit**; retry tùy tiện làm hiệu ứng lặp.

`retryWhen` có thể subscribe lại một cold Publisher, thực hiện lại query/command. Với reads, retry còn phải giữ budget và lưu ý data có thể đã thay đổi giữa lần đầu và lần hai; nó không tạo snapshot.

## 18. Deadline và cancellation xuyên HTTP, Reactor, driver và database

Một request HTTP có thể có nhiều giới hạn thời gian:

```mermaid
flowchart LR
    HTTP[HTTP client timeout] --> API[Java API deadline]
    API --> REACT[Reactor timeout / cancel]
    REACT --> DRIVER[Driver request timeout / cancel]
    DRIVER --> DB[Server-side query timeout]
    DB --> ACK[Response / commit / failure]
```

Các thời hạn phải được thiết kế như một **ngân sách đầu-cuối**, không độc lập hoàn toàn. Nếu HTTP gateway hết hạn sau 2 giây nhưng driver có timeout 10 giây và retry nhiều lần, nhiều tasks có thể tiếp tục chiếm kết nối sau khi client đã bỏ đi.

### 18.1. Reactor `timeout` và `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<ShipmentView> bounded(
    Mono<ShipmentView> query
) {
    return query
        .timeout(Duration.ofMillis(500))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Record cancellation metric; no raw user IDs.
            }
        });
}
```

Khi timeout, `timeout` báo lỗi downstream và thường hủy subscription upstream theo operator semantics. Nhưng điều đó **không** chứng minh database đã dừng việc đọc hoặc rollback write. Source driver, network và server có thể đã có work in flight.

### 18.2. Cancellation và business effects

Giả sử:
1. Client gửi POST yêu cầu xác nhận vận đơn.
2. Java subscriber bắt đầu `Mono<Void>` ghi Neo4j projection.
3. Client ngắt kết nối.
4. Downstream cancel.
5. Neo4j đã nhận query và có thể commit.

Khi client gửi lại request, hệ thống phải dựa vào **operation ID/idempotency/receipt** để quyết định thao tác đã được thực hiện hay chưa. Không coi việc subscription bị cancel là “chưa ghi” hoặc “đã rollback”.

### 18.3. Một timeout không nên trở thành retry storm

Một cluster vừa failover có thể khiến hàng nghìn `Mono` cùng timeout và retry. Nếu tất cả dùng `retryWhen` không giới hạn, tải có thể tăng lên khi backend yếu nhất. Cần exponential backoff/jitter, concurrency caps, circuit breaker/bulkhead khi phù hợp, metrics và **giới hạn tổng deadline**.

## 19. Bounded concurrency, CPU-bound work và operator prefetch

Reactive Streams backpressure giúp điều tiết phần tử giữa operators nhưng không tự giải quyết **mọi** nguồn tài nguyên:

| Tài nguyên | Cơ chế giới hạn |
| --- | --- |
| Concurrent DB requests | Bounded `flatMap` concurrency, pool/request caps |
| Driver connection pool | Max connections, acquisition timeout, metrics |
| Server query cost | Partition/index/graph depth/paging, read timeout |
| JVM heap | Không `collectList` vô hạn, buffer có giới hạn |
| CPU mapping | Scheduler/CPU quota, tránh blocking trong I/O thread |
| HTTP response | Max rows/bytes/time, network write backpressure |
| Retry | Max attempts, jitter, total deadline |
| Multi-tenant quotas | In-flight requests và API limits theo tenant |

### 19.1. Giới hạn số inner reads

```java
import reactor.core.publisher.Flux;

Flux<ShipmentView> loadMany(
    Flux<String> shipmentIds,
    ReactiveShipmentPort store,
    String tenantId
) {
    return shipmentIds
        .take(500)
        .flatMap(
            id -> store.findById(tenantId, id),
            8
        );
}
```

`ReactiveShipmentPort` là interface ứng dụng được định nghĩa ở phần sau. `flatMap(...,8)` giới hạn 8 inner subscriptions đang chạy tại operator ấy; `take(500)` không cho request danh sách ID vô hạn. Tuy nhiên, nó vẫn có thể phát **500 results**, không giới hạn response bytes nếu mỗi item quá lớn. Phải kết hợp index/pagination và size limit.

### 19.2. `publishOn` có thể có prefetch

Một số Reactor operators thay đổi demand và sử dụng prefetch để tăng throughput. `publishOn` có thể có queue giữa upstream và downstream; `flatMap` có thể subscribe nhiều inner publishers. Vì vậy cần đo:
- Số requests/rows thực sự inflight.
- Buffer size và allocations.
- p95/p99 latency, GC/heap.
- Server CPU/IO/network.
- Tỷ lệ cancel/timeouts dưới tải.

Không lấy `request(1)` ở subscriber cuối làm bằng chứng upstream network chỉ có một row in flight nếu đã có nhiều operators với prefetch.

### 19.3. CPU-bound mapping và blocking work cần scheduler phù hợp

Nếu `map` làm parsing CPU-intensive, nó chạy trên thread mang signal hiện tại, có thể là driver I/O thread. Cần chuyển công việc sang executor/scheduler phù hợp, nhưng không dùng `boundedElastic` như một chỗ thả mọi CPU-heavy operations. `parallel` thích hợp CPU-bound bounded tasks; `boundedElastic` phù hợp cho bridge blocking I/O. Tùy release, scheduler implementation/virtual-thread behavior có thể khác; đo thực tế.

## 20. Từ driver tới WebFlux: ai subscribe, ai đóng response?

Một ứng dụng Spring WebFlux chuẩn thường **trả lại `Mono` hoặc `Flux` cho framework**, không tự gọi `subscribe()` trong controller rồi lập tức trả `200 OK`.

### 20.1. Port không lộ implementation driver

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

record TrackingView(
    String shipmentId,
    String status,
    String eta
) {}

interface ReactiveShipmentPort {
    Mono<ShipmentView> findById(
        String authenticatedTenantId,
        String shipmentId
    );

    Flux<ShipmentView> history(
        String authenticatedTenantId,
        String shipmentId,
        int limit
    );
}
```

Port mô tả **cardinality và business read contract**, không buộc domain trả raw MongoDB `Document`, Cassandra `Row`, Neo4j `Record` hay Redis bytes. Adapter chịu trách nhiệm codec, session, consistency, retries và query limits.

### 20.2. Composition với nguồn chính và cache tùy chọn

```java
import reactor.core.publisher.Mono;

final class TrackingService {
    private final ReactiveShipmentPort shipments;
    private final ReactiveTrackingCache cache;

    TrackingService(
        ReactiveShipmentPort shipments,
        ReactiveTrackingCache cache
    ) {
        this.shipments = shipments;
        this.cache = cache;
    }

    Mono<TrackingView> load(
        String tenantId, String shipmentId
    ) {
        return shipments.findById(tenantId, shipmentId)
            .flatMap(shipment ->
                cache.latestStatus(tenantId, shipmentId)
                    .defaultIfEmpty("NOT_CACHED")
                    .map(cached ->
                        new TrackingView(
                            shipment.shipmentId(),
                            shipment.status(),
                            cached
                        )
                    )
            );
    }
}
```

Đây là ví dụ **truyền tín hiệu lỗi** khi Redis hỏng, không âm thầm coi nó như cache miss. Nếu cache có thể degrade, thêm `onErrorResume` đã được policy hóa. Nếu cần đảm bảo read-after-write cho trạng thái vận đơn, chỉ đọc một Redis cache eventual có thể không đủ; lấy dữ liệu authoritative MongoDB trước là lựa chọn có chủ đích.

### 20.3. HTTP streaming khác `collectList`

Một endpoint trả `Flux<ShipmentView>` có thể được framework serialize theo nhiều cách:
- JSON array có thể cần framing và chờ hoàn tất trước khi client coi response hoàn chỉnh.
- NDJSON hoặc Server-Sent Events có thể flush từng record, phù hợp streaming.
- Nếu tải toàn bộ `Flux` thành `List` trước khi trả, mất lợi ích bounded memory.
- Proxy/gateway/client cũng có buffering, timeout và giới hạn dòng riêng.

Phải xác định HTTP representation và network backpressure thực tế. Không mặc định “controller trả Flux” là client chắc chắn nhận từng row ngay và có thể giữ connection vô hạn.

### 20.4. Không gọi `subscribe` rồi quên kiểm soát lifecycle

```java
// Anti-pattern trong WebFlux controller:
service.save(shipment).subscribe();
return Mono.just("saved");
```

`Mono.just("saved")` hoàn tất gần như ngay, không chờ việc ghi thành công; lỗi có thể bị bỏ qua và cancellation/transaction không gắn HTTP response. Đúng hơn là **trả chuỗi phụ thuộc vào completion của write**:

```java
Mono<String> saveAndReply(
    Mono<Void> saveOperation
) {
    return saveOperation.thenReturn("saved");
}
```

`thenReturn` chỉ phát khi `saveOperation` hoàn tất thành công; lỗi vẫn được truyền downstream. Không biến HTTP 200 thành bằng chứng cross-store commit nếu còn projections async ở Redis/Neo4j.

## 21. Transaction, consistency và side effects xuyên nhiều kho

Không một trong bốn kiểu API sync/Future/Stage/Publisher tự cung cấp transaction phân tán cho MongoDB, Redis, Cassandra và Neo4j.

```text
MongoDB write succeeds
   |
   v
Neo4j projection update begins reactively
   |
   +-- timeout --> Unknown whether it was applied
   |
   v
Redis cache invalidation may fail
```

`flatMap` nối các operations **theo thứ tự** không làm cả chuỗi thành một ACID transaction xuyên các kho. Khi lỗi ở bước ba, hai bước đầu có thể đã commit.

### 21.1. Managed transactions và retries cần idempotency

- MongoDB reactive transaction có ranh giới session/transaction trong reactive context.
- Neo4j `executeRead/executeWrite` callbacks có thể được chạy lại khi transient failure.
- Cassandra consistency level/conditional writes có semantics riêng; reactive Publisher không làm nhiều CQL writes tự atomic.
- Redis pipeline/transactions/Lua/Streams có constraints riêng; Reactor `then` không thay `MULTI/EXEC`, scripting hoặc idempotency.

Khi cần cross-store updates, cân nhắc **transactional outbox**, idempotent consumers, projection watermark, compensating actions hoặc mô hình dữ liệu khác. Không đặt external side effect trực tiếp trong một callback có thể retry mà thiếu guard.

### 21.2. `onComplete` là hoàn tất Publisher, không là bằng chứng mọi replica đã hội tụ

Một write Publisher `onComplete` nghĩa là request đã hoàn tất **theo command/driver contract**. Nó không tự chứng minh:
- GSI MongoDB/khác đã cập nhật.
- Cassandra read replica sẽ lập tức thấy write dưới bất kỳ consistency nào.
- Redis cache đã invalidated.
- Neo4j graph projection đã xử lý event.
- Mọi downstream event đã có exactly-once delivery.

Cần chỉ ra write concern/consistency, transaction commit, durability, outbox status và watermark cụ thể theo sản phẩm.

## 22. Cây lựa chọn: dùng kiểu API nào cho một access pattern?

| Bài toán | Lựa chọn thường phù hợp | Vì sao |
| --- | --- | --- |
| Đọc một MongoDB document, service đồng bộ nhỏ | Synchronous driver | Đơn giản, đủ cho concurrency vừa |
| Cần overlap hai reads độc lập nhưng kết quả là một DTO | `CompletionStage` | Combinators một kết quả, không cần streaming protocol |
| Legacy `ExecutorService` trả handle task | `Future` | Có trong API cũ; chuyển sang Stage khi cần compose |
| API GET một page Cassandra với cursor | `CompletionStage<AsyncResultSet>` hoặc stage trả DTO page | Lấy một page, explicit continuation |
| Duyệt nhiều Cassandra rows theo consumer demand | Reactive `Publisher<ReactiveRow>` | Demand/backpressure cho stream nhiều phần tử |
| Spring WebFlux + Reactive MongoDB/Redis | `Mono/Flux` native drivers | Non-blocking end-to-end nếu không chèn blocking |
| Neo4j graph query nhiều records xử lý chậm | Reactive driver hoặc async có paging | Kiểm soát fetch/records, nhưng vẫn bound Cypher |
| Driver chỉ có blocking API trong WebFlux | `fromCallable().subscribeOn(boundedElastic())` | Bridge có giới hạn, không native non-blocking |
| Một POST write quan trọng cần idempotency | Kiểu API theo stack **kèm** receipt/conditional write | Kiểu async/reactive không bảo vệ retry |
| Java 21+ synchronous API với concurrency I/O cao | Virtual threads có thể phù hợp | Dễ viết; vẫn cần quotas và performance testing |

### 22.1. Cách quyết định tuần tự

```mermaid
flowchart TD
    A[Use case cần đọc bao nhiêu phần tử?] --> B{Một kết quả hay stream?}
    B -->|Một / một page| C{Cần compose async I/O?}
    C -->|Không| D[Sync hoặc virtual threads nếu phù hợp]
    C -->|Có| E[CompletionStage hoặc Mono theo stack]
    B -->|Nhiều rows liên tục| F{Consumer cần demand/backpressure?}
    F -->|Có| G[Reactive Publisher với driver hỗ trợ]
    F -->|Không / bounded dataset| H[Paging + async hoặc sync có giới hạn]
    G --> I[Kiểm tra query, prefetch, cancel, transaction]
    E --> I
    H --> I
    D --> I
```

**Điều kiện quan trọng hơn kiểu API:** xác định read pattern, partition/index, consistency, cost, concurrency, deadline và error semantics. Ví dụ một Cassandra `SELECT` bỏ qua partition key vẫn có thể tốn tài nguyên dù trả `Flux`, còn MongoDB `find` thiếu index vẫn chậm dù dùng native reactive driver.


## 23. Kiểm thử các ranh giới của sync, Future, Stage và Reactive Streams

Kiểm thử chia thành:
1. **Unit tests** cho ordering, composition, demand, error mapping và cancellation signals.
2. **Integration tests** với MongoDB/Redis/Cassandra/Neo4j đúng driver version/topology để xem query execution, session lifecycle, timeout và retry.
3. **Load/failure tests** có kiểm soát cho slow consumer, connection pool exhaustion, failover, DB backpressure, network disconnect và memory limits.

Một mock `Flux.just(...)` có thể chứng minh ứng dụng map record đúng, **không chứng minh native driver backpressure hay cursor cleanup**. Tương tự, một `CompletableFuture.completedFuture` không chứng minh lời gọi SDK thật sự non-blocking.

### 23.1. Unit test `request(n)` với Reactor Test

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

final class BackpressureTest {

    @Test
    void sendsOnlyAccordingToDemand() {
        StepVerifier.create(Flux.range(1, 3), 0)
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(2)
            .expectNext(2, 3)
            .verifyComplete();
    }

    @Test
    void errorIsNotEmptyResult() {
        StepVerifier.create(
            Flux.<String>error(
                new IllegalStateException("backend unavailable")
            )
        )
        .expectError(IllegalStateException.class)
        .verify();
    }
}
```

`StepVerifier.create(..., 0)` khởi đầu với **0 demand**. Sau đó test yêu cầu một item, rồi hai items, chứng minh luồng được tiêu thụ theo demand. Đây là **unit test của Flux.range**, không phải chứng minh Cassandra đã gửi đúng ba network rows; việc đó cần integration/load test.

### 23.2. Kiểm thử thời gian mà không chờ thật

Reactor Test có `StepVerifier.withVirtualTime(...)` để kiểm tra nhiều operators dựa vào scheduler/time khi thiết lập đúng môi trường. Ví dụ:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

final class TimeoutOperatorTest {
    @Test
    void timesOutWithoutRealSleep() {
        StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofSeconds(5))
                .timeout(Duration.ofSeconds(2))
        )
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify();
    }
}
```

Test virtual time xác minh **operator-level timeout**, không mô phỏng được database thật đã commit hay chưa khi response network mất. Kiểm thử cancellation của một driver cần fault injection hoặc môi trường phù hợp, không chỉ kiểm tra tín hiệu Reactor đã cancel.

### 23.3. Ma trận kiểm thử

| ID | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| R01 | Sync driver trên thread servlet thông thường | Caller chờ I/O theo contract |
| R02 | Sync driver gọi trên Netty event-loop | Nhận diện blocking/latency, không coi là reactive |
| R03 | `Future.get()` chưa hoàn tất | Caller bị block |
| R04 | `Future.get(timeout)` hết hạn | Timeout dừng chờ, không hứa dừng DB request |
| R05 | `Future.cancel(true)` | Cancellation best effort; driver behavior được xác minh |
| R06 | `thenApply` với hàm trả Stage | Tạo nested stage, không flatten |
| R07 | `thenCompose` | Trả kết quả sau dependent I/O đúng thứ tự |
| R08 | `thenCombine` hai independent stages | Hai kết quả được ghép; không hứa cùng snapshot |
| R09 | `thenApply` làm CPU-heavy trên completion thread | Phát hiện tác động tới driver event loop |
| R10 | `supplyAsync` được gọi nhưng chưa ai `get` | Task có thể đã bắt đầu (eager) |
| R11 | `CompletableFuture.orTimeout` | Future lỗi sau deadline, DB task có thể vẫn tiếp tục |
| R12 | `Mono.fromCompletionStage(() -> stage)` | Stage chỉ được tạo khi subscribe |
| R13 | Bridge null stage result sang Mono | Không phát `onNext(null)`, tuân empty semantics |
| R14 | `request(0)` hoặc `request(-1)` | Publisher báo lỗi protocol theo specification |
| R15 | Không `request` | Không có `onNext` trước demand |
| R16 | `request(2)` và source có 5 rows | Không phát quá hai rows trước request thêm |
| R17 | Publisher đã hết dữ liệu trước demand đủ | `onComplete` có thể đến khi emit ít hơn requested |
| R18 | Publisher lỗi | `onError` terminal, không phát data tiếp |
| R19 | Subscriber `cancel` giữa stream | Upstream được yêu cầu cleanup; không đòi rollback |
| R20 | `Flux.range` trên thread caller | Reactive có thể phát đồng bộ |
| R21 | `subscribe()` lambda mặc định | Phân tích demand có thể là unbounded |
| R22 | `onBackpressureBuffer` không giới hạn | Test phát hiện memory risk; dùng buffer bounded |
| R23 | Một cold Publisher subscribe hai lần | Nguồn có thể chạy hai lần |
| R24 | Single-subscriber Cassandra reactive result | Không subscribe trùng một result set |
| R25 | `Mono.cache()` trên stream lớn | Có chính sách memory/TTL, không giữ vô hạn |
| R26 | `Mono.just(blockingCall())` trên event loop | Blocking xảy ra lúc assembly trước subscription |
| R27 | `fromCallable.subscribeOn(boundedElastic)` | Blocking được cô lập khỏi event loop |
| R28 | `publishOn` đặt sau blocking source | Không biến một source đã block thành an toàn |
| R29 | Blocking executor queue saturation | Có concurrency bound và signal failure/latency |
| R30 | `flatMap` với concurrency 8 | Không có hơn tám inner publishers tại operator |
| R31 | `flatMap` sources hoàn tất đảo thứ tự | Không hứa preserving source order |
| R32 | `concatMap` | Results giữ thứ tự input theo semantic |
| R33 | `collectList` trên dữ liệu lớn | Có `take/page/byte` bounds, tránh OOM |
| R34 | MongoDB reactive driver `find().first` | `Mono` 0/1 và connection lifecycle đúng |
| R35 | MongoDB `find` không index | Reactive không cứu query plan kém |
| R36 | Redis key không có | `Mono.empty` được phân biệt với `onError` |
| R37 | Redis `SCAN` cursor | Demand/cursor làm việc, count là hint |
| R38 | Cassandra `executeAsync()` | `CompletionStage<AsyncResultSet>`, page tiếp không auto-fetch |
| R39 | Cassandra `executeReactive(INSERT)` không subscribe | Write chưa chắc được gửi; test phải subscribe completion |
| R40 | Cassandra reactive read slow consumer | Prefetch/pages/buffers được đo, không phỏng đoán |
| R41 | Neo4j `usingWhen` hoàn tất thành công | Session đóng sau khi records được dùng |
| R42 | Neo4j `usingWhen` lỗi hoặc cancel | Resource cleanup đúng theo driver/library |
| R43 | Neo4j managed transaction retry | Callback/records có nguy cơ lặp theo version, effects idempotent |
| R44 | HTTP client cancel sau write đã gửi | Không tuyên bố write rollback khi không có biên nhận |
| R45 | `retryWhen` trên increment không idempotent | Test phát hiện double effects hoặc chặn retry |
| R46 | Backend trả lỗi thay vì missing | API không trả 404/empty giả cho timeout |
| R47 | WebFlux controller tự `subscribe()` | Test chống trả 200 trước khi write hoàn tất |
| R48 | HTTP streaming chậm | Bounded buffers, cancellation và latency |
| R49 | Multi-store reactive chain | Không giả định ACID transaction xuyên MongoDB/Redis/Neo4j |
| R50 | Tenant A gửi ID tenant B | Adapter/query scope từ authentication chặn đọc chéo |
| R51 | Driver connection pool cạn | Request timeout, metrics, không tạo unbounded pending work |
| R52 | Result stream paginated vượt API limit | Không auto-materialize toàn dataset |
| R53 | Stage/Publisher lỗi trước khi trả value | Logs/metrics đủ correlation, không lộ PII |
| R54 | Local mock vs server failover | Tách unit proof khỏi integration proof và load test |

### 23.4. Integration test chuẩn không được chỉ gọi `StepVerifier`

Nếu kiểm tra MongoDB, cần xác minh async cursor, transaction boundaries và index-backed query thực tế. Với Redis, cần đo scan và Pub/Sub/Streams behaviors trong server topology đúng. Với Cassandra, cần kiểm tra reactive result set single-subscriber, async page continuation, consistency/timeout. Với Neo4j, cần kiểm tra session cleanup và retry semantics theo driver release.

Chỉ dùng data test, account giới hạn quyền và môi trường có thể reset. Những tests như failover, large graph traversal và memory pressure **không nên chạy tùy tiện trên production**.

## 24. Bài thực hành: một endpoint tracking với bốn kho và hai kiểu consumer

Hệ thống giao vận có các thành phần:

- MongoDB lưu shipment/order **nguồn có thẩm quyền**.
- Redis cache trạng thái tracking/ETA (có thể bị miss/evict).
- Cassandra lưu nhiều triệu events theo shipment/time partition.
- Neo4j lưu graph tuyến vận chuyển, query bounded hops.
- Java service cung cấp REST API tra cứu chi tiết và API stream lịch sử sự kiện.

Product có hai yêu cầu:

**A.** `GET /shipments/{id}` chỉ cần một DTO trong giới hạn p95 được công bố. Có thể chấp nhận cache ETA thiếu nhưng không được nhầm shipment không tồn tại với lỗi MongoDB.

**B.** `GET /shipments/{id}/events` phục vụ 100 events đầu và một chế độ export dài; một client có thể rất chậm hoặc ngắt kết nối giữa chừng.

### Nhiệm vụ

1. Vẽ timeline một synchronous MongoDB read so với API trả `CompletionStage` và `Mono`.
2. Viết `BlockingShipmentReader` và giải thích trường hợp đồng bộ là lựa chọn đủ tốt.
3. Viết `Future` dùng bounded executor với `get(timeout)` và giải thích cancellation không phải rollback.
4. Viết `CompletionStage` đọc hai I/O độc lập rồi `thenCombine`; dùng `thenCompose` cho dependent lookup.
5. Xử lý ngoại lệ: MongoDB timeout khác item missing, Redis cache miss khác cache error.
6. Viết bridge `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` cho legacy blocking driver.
7. Viết bridge `Mono.fromCompletionStage(() -> adapter.fetchAsync(...))`; chứng minh nó lazy nếu stage supplier chỉ được gọi lúc subscribe.
8. Dùng `StepVerifier` chứng minh `request(0)`, `request(2)` và `cancel` theo protocol.
9. Giải thích `Publisher` khác `CompletableFuture<List<Row>>` về cardinality và demand.
10. Viết `Flux` đọc MongoDB reactive collection, có tenant/key/index và server-side limit.
11. Viết `Mono` đọc Redis cache; khi lỗi cache thì fallback MongoDB chỉ nếu hợp đồng cho phép.
12. Dùng Cassandra `executeAsync` cho một trang và `executeReactive` cho stream; khi nào cách nào hợp lý hơn?
13. Tạo nguồn Cassandra reactive write không phát row; chứng minh `doOnNext(session::executeReactive)` không có nghĩa đã subscribe write inner publisher.
14. Tạo Neo4j reactive query bounded depth, giữ session trong `usingWhen`, trả DTO thay vì raw `Record`.
15. So sánh `flatMap(concurrency=8)` và `concatMap` khi cần giữ thứ tự sự kiện.
16. Nếu consumer xử lý 100 events/s còn Cassandra có thể phát nhanh hơn, mô tả `request(n)`, driver prefetch và network buffers; không tuyên bố `request(10)` ngăn mọi read-ahead.
17. Viết một test `retryWhen` trên write không idempotent để chứng minh nguy cơ double effects; bổ sung operation ID.
18. Mô tả khi HTTP client ngắt sau khi MongoDB ghi thành công nhưng trước Redis cache invalidation.
19. Nếu muốn streaming NDJSON/SSE, xác định giới hạn rows, bytes, deadlines, proxy buffers và cancellation.
20. Lập bảng metrics theo mỗi driver: inflight requests, connection pool, completion latency, throughput, cancellation, retry, buffering và error.
21. Thiết kế failure-path khi Redis unavailable, Cassandra timeout, Neo4j projection trễ, MongoDB primary unavailable.
22. Đề xuất phương án Java 21 virtual threads thay cho reactive đối với một endpoint CRUD đơn giản và so sánh tradeoffs.
23. Viết ít nhất 15 integration tests, trong đó có slow subscriber, double subscribe, failover, data-too-large, IAM/ACL và cross-tenant isolation.
24. Giải thích rõ trong tài liệu API loại dữ liệu nào là authoritative, cached, eventual và giá trị nào chưa thể xác định sau timeout.

**Tiêu chí đạt:** code tách đúng **một kết quả** với **stream nhiều kết quả**, không block event-loop, có bounded concurrency/resource budgets, không nhầm cancel với rollback, không dùng reactive như cách che query thiếu index/partition, và không gửi một write lần hai vô điều kiện khi outcome chưa xác định.

## 25. Checklist trước khi chọn và triển khai API truy cập NoSQL

1. **Số lượng kết quả:** cần một item, một page hay nhiều rows liên tục?
2. **Access pattern:** MongoDB index, Redis key/scan, Cassandra partition/page, Neo4j bounded path có đúng không?
3. **Caller có được block?** Thread servlet, worker hay event-loop?
4. **Driver thực sự là gì?** Synchronous, async `CompletionStage` hay native Reactive Streams?
5. **Loại bỏ reactive giả:** không dùng `Mono.just(blockingCall())` trên event-loop.
6. **Nếu bridge blocking:** dùng `fromCallable/subscribeOn(boundedElastic)` với quotas.
7. **Nếu `Future`:** `get()` có thể block; timeout/hủy không bảo đảm DB rollback.
8. **Nếu `CompletionStage`:** `thenCompose` vs `thenApply`, callback thread, lỗi và timeout rõ.
9. **Nếu `Publisher`:** hiểu `onSubscribe`, `request(n)`, `onNext`, terminal signals và `cancel`.
10. **Không nhầm Publisher với Async:** reactive source có thể phát đồng bộ.
11. **Không nhầm demand với server read:** prefetch, pages, buffers cần kiểm thử.
12. **Không dùng unbounded `subscribe()` khi cần flow control:** downstream request policy rõ.
13. **Không `collectList()` dữ liệu vô hạn:** đặt max rows/bytes/pages.
14. **Giới hạn concurrency:** `flatMap` và connection pool/tenant quota.
15. **Thứ tự dữ liệu:** dùng `concatMap` hoặc cơ chế preserve order nếu cần.
16. **Cold/hot semantics:** subscribe nhiều lần có chạy nguồn/side effect lại không?
17. **Retry an toàn:** không retry counter/payment/transaction callback không idempotent.
18. **Hủy đúng nghĩa:** cancel/timeout không phải bằng chứng không commit.
19. **Resource cleanup:** session/cursor/transaction sống đến khi subscribe đã tiêu thụ xong.
20. **Không thủ công `subscribe()` trong WebFlux controller:** trả publisher cho framework quản lý.
21. **Lỗi khác missing:** empty, `onError`, timeout và unauthorized phải phân biệt.
22. **Cross-store consistency rõ:** Mono/Flux composition không tạo distributed transaction.
23. **Dùng đúng driver/API version:** Mongo reactive driver, Lettuce/Redis reactive, Cassandra ReactiveSession, Neo4j Reactive Streams vs Flow.
24. **Giám sát p95/p99 và throughput:** heap, GC, inflight, timeouts, queue/connection saturation.
25. **HTTP contract:** JSON page, NDJSON hay SSE; có giới hạn response/network buffers.
26. **Bảo vệ tenant và dữ liệu:** auth context, parameter binding, secrets, logs/metrics masking.
27. **Có unit tests cho protocol:** `StepVerifier`, demand, error, lazy/eager, cleanup.
28. **Có integration tests:** driver thật, topology/ACL, failover, slow consumer và cancel.
29. **Có benchmark workload:** reactive không tự nhanh hơn sync về latency một query.
30. **Chọn đơn giản nhất đủ đúng:** synchronous/virtual threads, CompletionStage hoặc Reactive Streams tùy use case.

### 25.1. Tài liệu kỹ thuật tham khảo theo phiên bản

- [Reactive Streams Specification for JVM](https://github.com/reactive-streams/reactive-streams-jvm): quy tắc `Publisher`, `Subscriber`, `Subscription` và backpressure.
- [Reactive Streams API 1.0.4 — Subscription](https://www.reactive-streams.org/reactive-streams-1.0.4-javadoc/org/reactivestreams/Subscription.html): `request(n)`, `cancel()`.
- [Project Reactor Core Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, schedulers, request reshaping, cold/hot, testing.
- [Project Reactor Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `fromCallable`, `fromCompletionStage`, `fromFuture`, cancellation version notes.
- [MongoDB Java Reactive Streams Driver](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/): async Publisher và collection query APIs.
- [Spring Data Redis Reactive APIs](https://docs.spring.io/spring-data/redis/reference/): `ReactiveRedisTemplate`, Redis Streams và `SCAN`.
- [Apache Cassandra Java Driver 4.x — Reactive Streams](https://apache.github.io/cassandra-java-driver/4.18.0/core/reactive/): `executeReactive`, single-subscription behavior và demand.
- [Apache Cassandra Java Driver — Non-blocking](https://apache.github.io/cassandra-java-driver/4.18.0/core/non_blocking/): phân biệt sync/async/reactive execution models.
- [Neo4j Java Driver — Reactive Streams](https://neo4j.com/docs/java-manual/current/reactive/): `ReactiveSession`, session lifetime, transaction retry và Java Flow variant.
- [Spring Data MongoDB — Reactive](https://docs.spring.io/spring-data/mongodb/reference/): `ReactiveMongoTemplate`, repositories, reactive transaction integration.
- [Java `CompletionStage` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletionStage.html) và [`Future` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): JDK concurrency contracts.

**Lưu ý phiên bản:** Project Reactor, Spring Data, MongoDB/Cassandra/Neo4j drivers và Java có APIs được cập nhật liên tục. Những ví dụ minh họa cần đối chiếu **đúng version, package và dependency BOM** được triển khai; đặc biệt cần xác minh cách chuyển cancellation sang network, transaction retry, single/multi-subscription và khả năng tương tác giữa `Flow.Publisher` với Reactive Streams. Bài này không tuyên bố các ví dụ đã chạy trên mọi release.

**Kết luận:** `Future`, `CompletionStage` và Reactive Streams đều có thể giúp ứng dụng Java tách nơi phát sinh I/O khỏi nơi xử lý kết quả, nhưng chúng giải quyết **những bài toán khác nhau**. `Future` là handle cho một kết quả; `CompletionStage` có composable callbacks cho một lần hoàn tất; Reactive Streams có protocol **demand/cancellation** cho luồng 0..N phần tử. Khi truy cập MongoDB, Redis, Cassandra và Neo4j, hiệu quả thật đến từ **driver đúng execution model, query/index/partition đúng, giới hạn tài nguyên và transaction/cancellation/retry đúng ngữ nghĩa** — không phải chỉ từ chữ `reactive` xuất hiện trong tên phương thức.
