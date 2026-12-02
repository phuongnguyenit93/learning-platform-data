# Giữ thứ tự khi kết quả được xử lý song song

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — học cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j; lựa chọn driver, thiết kế đọc/ghi và đánh giá chỉ mục, nhất quán, giao dịch, mở rộng, xử lý lỗi.  
> **Chương:** Bất đồng bộ và phản ứng. Bài này làm rõ cách **giữ thứ tự kết quả trong khi các tác vụ được thực hiện song song** bằng Project Reactor, Reactive Streams và Java asynchronous APIs; đồng thời phân biệt **thứ tự trả về** với **thứ tự ghi dữ liệu hoặc phát sinh tác dụng phụ**.

Một API Java nhận danh sách ba mã sản phẩm `[A, B, C]` và đồng thời đọc MongoDB, Redis, Cassandra hoặc Neo4j để dựng kết quả. Truy vấn B mất 20 ms, C mất 70 ms, A mất 200 ms. Nếu API trả theo thứ tự hoàn thành `[B, C, A]`, client có thể ghép nhầm bản ghi với dòng đầu vào. Một lập trình viên đổi `flatMap` thành `flatMapSequential` và thấy response đã đúng `[A, B, C]`, rồi áp cùng cách này cho ba lệnh cập nhật tài khoản. Tuy nhiên, **ba lệnh ghi vẫn có thể đã thực hiện và commit theo thứ tự B, C, A**. Giữ thứ tự phát kết quả **không tự bảo đảm thứ tự tác dụng phụ ở database**.

Đây là bài học về **hợp đồng thứ tự**, không phải bài học “luôn dùng một toán tử Reactor nhanh nhất”. Mỗi workflow cần trả lời: *thứ tự nào quan trọng, được định nghĩa ở đâu, bảo vệ trên cùng JVM hay qua nhiều instances, và điều gì xảy ra khi một thao tác chậm/lỗi/retry/cancel?*

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thứ tự đầu vào**, **thứ tự bắt đầu**, **thứ tự hoàn thành**, **thứ tự phát ra downstream** và **thứ tự commit/tác dụng phụ**.
2. Chọn `map`, `flatMap`, `concatMap`, `flatMapSequential` và các toán tử khác theo đúng yêu cầu về thứ tự và đồng thời.
3. Viết pipeline Reactor giữ thứ tự đầu vào khi xử lý bất đồng bộ các truy vấn NoSQL, đồng thời giới hạn concurrency và memory.
4. Giải thích **head-of-line blocking** ở `flatMapSequential`, khi nào nên chấp nhận, khi nào nên chuyển sang trả response không có thứ tự nhưng có correlation ID.
5. Giữ thứ tự **theo khóa nghiệp vụ** (ví dụ customerId/orderId) trong khi vẫn chạy song song các khóa độc lập, cùng các giới hạn của `groupBy` và nhiều Java instances.
6. Không nhầm một response có thứ tự với **write ordering, read-your-writes, exactly-once hoặc transaction atomicity** của MongoDB/Redis/Cassandra/Neo4j.
7. Dùng sequence number, version, conditional write, idempotency key và event partitioning để bảo vệ trạng thái khi completion đến sai thứ tự.
8. Xử lý timeout, retries, cancellation, backpressure, item lỗi/thiếu và dead-letter mà không làm lệch vị trí dữ liệu.
9. So sánh cách sắp xếp kết quả bằng `CompletableFuture` với Reactor và đánh giá chi phí phải đợi toàn bộ batch.
10. Viết kiểm thử xác định (deterministic) với `StepVerifier`/virtual time và integration tests cho contention, thứ tự commit và partial failure.

## 2. Thứ tự là một hợp đồng cần đặt tên

Giả sử nguồn phát ba yêu cầu theo thứ tự:

```text
Input:
  index=0, key=A, delay=200ms
  index=1, key=B, delay=20ms
  index=2, key=C, delay=70ms
```

Có ít nhất năm thứ tự phải phân biệt:

| Loại thứ tự | Câu hỏi | Ví dụ có thể quan sát |
| --- | --- | --- |
| **Input/source order** | Nguồn phát các phần tử theo thứ tự nào? | A → B → C |
| **Subscription/start order** | Các thao tác async bắt đầu khi nào? | A, B, C gần như cùng lúc |
| **Completion order** | I/O nào kết thúc trước? | B → C → A |
| **Emission/downstream order** | Subscriber nhìn thấy kết quả theo thứ tự nào? | Có thể A → B → C hoặc B → C → A |
| **Side-effect/commit order** | Lệnh ghi đã làm thay đổi dữ liệu khi nào? | Có thể B → C → A |

**Đọc danh sách** thường cần emission order giống input order để ghép đúng vị trí; còn **cập nhật trạng thái của cùng aggregate** có thể cần bảo đảm *write/commit order*. Hai bài toán có ràng buộc khác nhau và không nên giải bằng một thao tác “sort lại kết quả” chung.

### 2.1. Sơ đồ thời gian

```mermaid
sequenceDiagram
    participant S as Flux input
    participant A as Task A
    participant B as Task B
    participant C as Task C
    participant D as Downstream
    S->>A: subscribe A
    S->>B: subscribe B
    S->>C: subscribe C
    B-->>D: complete B (20ms)
    C-->>D: complete C (70ms)
    A-->>D: complete A (200ms)
    Note over D: Đây là thứ tự flatMap có thể phát ra
```

Với `flatMapSequential`, B và C vẫn có thể hoàn thành sớm, nhưng kết quả B và C phải **đợi A** trước khi được phát downstream. Với `concatMap`, B chỉ bắt đầu sau khi publisher của A hoàn tất, nên cả thời điểm bắt đầu lẫn throughput thay đổi.

### 2.2. Danh sách đầu vào vốn có thứ tự không có nghĩa mọi nơi khác có

`List.of(A,B,C)` có thứ tự. Nhưng khi các tác vụ chạy ở executor, network I/O và database khác nhau, thời gian kết thúc không còn liên quan trực tiếp đến vị trí trong list. Ngay cả kết quả của **một** truy vấn NoSQL cũng không có thứ tự ổn định nếu database không được yêu cầu sort/đọc theo khóa với hợp đồng cụ thể.

Trong MongoDB, muốn phân trang ổn định thường phải chỉ định `sort`, có tie-breaker duy nhất. Trong Cassandra, thứ tự hàng có ý nghĩa gắn với clustering columns **trong phạm vi partition/query phù hợp**, không phải thứ tự tùy ý toàn cụm. Trong Redis, semantics thứ tự phụ thuộc cấu trúc List/Stream/Sorted Set/Set; một `SET` không giữ thứ tự danh sách. Trong Neo4j, `MATCH` không bảo đảm thứ tự hàng khi thiếu `ORDER BY`. **Reactive operator chỉ có thể bảo vệ thứ tự mà upstream thực sự đã định nghĩa.**

## 3. Dòng reactive: phần tử được phát, không nhất thiết được xử lý tuần tự

Trong Project Reactor:

- `Mono<T>` biểu diễn nguồn tối đa một phần tử thành công (hoặc empty/error).
- `Flux<T>` biểu diễn nguồn 0..N phần tử và tín hiệu hoàn tất/lỗi.
- `Publisher`/`Subscriber` thuộc Reactive Streams; nguồn có thể bất đồng bộ và điều tiết theo request demand.
- Thao tác I/O không bắt đầu chỉ vì ta tạo một `Mono` *cold*; nó thường bắt đầu khi có subscription. Với *hot publisher* hoặc external future đã chạy, điều kiện khác.
- **Asynchronous** không đồng nghĩa **parallel CPU**; nhiều I/O có thể chờ bất đồng bộ trên ít threads.
- **Parallel** không nhất thiết là phát kết quả sai thứ tự; cách ghép publishers và toán tử quyết định.

Ví dụ nguồn có thứ tự:

```java
Flux<String> sourceIds = Flux.just("A", "B", "C");
```

Nếu ánh xạ đồng bộ:

```java
Flux<String> upper = sourceIds.map(String::toUpperCase);
// Phát A, B, C theo upstream order.
```

Nhưng nếu mỗi ID tạo một `Mono` có thời gian hoàn thành khác nhau, các toán tử flatten publishers sẽ tạo hành vi khác:

```java
Flux<String> loaded = sourceIds.flatMap(
    id -> fetchNameAsync(id) // Mono<String> do service cung cấp.
);
```

`flatMap` cho phép nhiều inner publishers được subscribe và **merge theo tín hiệu đến**, nên downstream không nên dựa vào input order.

## 4. Bảng so sánh các toán tử Reactor về thứ tự

| Toán tử / cách dùng | Chạy nhiều inner cùng lúc? | Giữ input order khi phát downstream? | Thích hợp |
| --- | --- | --- | --- |
| `map(fn)` | Không tự tạo inner async | Có, theo upstream | Biến đổi đồng bộ nhẹ |
| `flatMap(fn, concurrency)` | Có, tới giới hạn | **Không** | I/O độc lập; trả kết quả kèm key |
| `concatMap(fn)` | **Tuần tự subscribe inner** | **Có** | Workflow cần theo thứ tự tác vụ |
| `flatMapSequential(fn, concurrency)` | Có | **Có** | Đọc nhiều I/O đồng thời nhưng trả theo input |
| `flatMap(...).sort(...)` | Có | Chỉ sau khi buffer và sort toàn bộ | Batch nhỏ, có index rõ; không dành stream vô hạn |
| `parallel(n).runOn(...).sequential()` | Có trên nhiều rails | Không dùng để hứa input order tổng thể | CPU-bound transformations độc lập |
| `merge(publishers)` | Thường subscribe song song | Không | Hợp nhất nhiều nguồn theo arrival |
| `concat(publishers)` | Subscribe lần lượt | Có theo nguồn | Ghép từng nguồn tuần tự |
| `zip(publishers)` | Có thể subscribe đồng thời | Ghép theo vị trí mỗi nguồn | Pairwise join theo index khi nguồn phù hợp |

Bảng giả định mỗi inner của `flatMap`/`flatMapSequential` có một kết quả, hoặc toàn bộ các kết quả của một inner được coi là một nhóm. Nếu inner phát nhiều phần tử, `flatMapSequential` giữ **thứ tự giữa các inner theo nguồn**, đồng thời giữ thứ tự vốn có bên trong từng inner. `flatMap` có thể trộn phần tử giữa các inner.

**Lưu ý quan trọng:** Không phải `flatMapSequential` bảo vệ write ordering. Nó chỉ điều phối **khi nào kết quả được phát ra**, trong khi tác vụ bên trong đã được chạy đồng thời.

## 5. Ví dụ có thời gian xác định: flatMap, flatMapSequential, concatMap

Dùng `Mono.delay` để mô phỏng I/O bất đồng bộ. Đây không phải thao tác thực hiện trên database, nên thích hợp minh họa thứ tự mà không cần cluster.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

record Job(int index, String id, long delayMs) {}

static Mono<String> loadAsync(Job job) {
    return Mono.delay(Duration.ofMillis(job.delayMs()))
        .map(tick -> job.id());
}

var jobs = Flux.just(
    new Job(0, "A", 200),
    new Job(1, "B", 20),
    new Job(2, "C", 70)
);

Flux<String> completionOrder =
    jobs.flatMap(job -> loadAsync(job), 3);

Flux<String> orderedResults =
    jobs.flatMapSequential(job -> loadAsync(job), 3);

Flux<String> serialResults =
    jobs.concatMap(job -> loadAsync(job));
```

Mỗi pipeline là **cold** trong ví dụ, khi subscribe riêng sẽ khởi chạy lại các `Mono.delay`. Kỳ vọng trong môi trường có timers không bị chặn:

```text
flatMap:           B, C, A
flatMapSequential: A, B, C
concatMap:         A, B, C
```

### 5.1. Tại sao thời gian tổng khác nhau?

Với các khoảng 200, 20 và 70 ms:

- `flatMap` và `flatMapSequential` có thể subscribe cả ba sớm, nên thời gian hoàn tất bị chi phối bởi khoảng **200 ms** cộng overhead.
- `concatMap` subscribe B sau A, C sau B, nên khoảng **290 ms** cộng overhead.
- `flatMapSequential` không phát B/C sớm dù chúng đã hoàn thành; downstream phải chờ A, gây **head-of-line blocking**.

Các con số chỉ minh họa, không phải cam kết scheduler sẽ hoàn thành đúng mili giây trên một JVM bận.

### 5.2. Đừng biến ví dụ dựa trên sleep thành test không ổn định

`Thread.sleep(250)` rồi assert thứ tự dễ flaky do CPU load và thread scheduling. Dùng Reactor `StepVerifier.withVirtualTime` với timers khi cần kiểm thử hành vi delay, hoặc publishers được test chủ động bằng `Sinks.One` để điều khiển thứ tự hoàn thành. Các test phải xác minh logic của operator chứ không yêu cầu scheduler hoàn tất ở mốc tuyệt đối trên máy CI.

## 6. flatMap: throughput cao khi thứ tự không quan trọng

Một truy vấn độc lập theo product ID, với `ids` là danh sách có thứ tự từ HTTP request:

```java
record ProductResult(String requestedId, String name) {}

List<String> ids = List.of("A", "B", "C");

Flux<ProductResult> output = Flux.fromIterable(ids)
    .flatMap(id ->
        mongoProductRepository.findById(id)
            .map(product -> new ProductResult(
                id, product.getName()
            ))
    , 16);
```

Giả định `mongoProductRepository.findById` trả `Mono<Product>` từ repository reactive thực sự. `flatMap(...,16)` giới hạn số inner subscriptions đồng thời, nhưng:

- Kết quả có thể phát **không đúng vị trí input**.
- Nếu một ID không có product và `Mono.empty()`, output có thể **thiếu dòng** mà không có placeholder.
- Nếu một truy vấn lỗi, mặc định lỗi có thể **terminate toàn pipeline**; các inner đang chạy có thể bị cancel.
- `requestedId` trong DTO giúp client không phải đoán kết quả thứ i thuộc ID thứ i.

Nếu API contract là một danh sách “các kết quả nào có thì trả” và client dùng `requestedId` để ghép, `flatMap` có thể phù hợp. Nếu API contract yêu cầu **đúng một result cho mỗi input theo đúng vị trí**, hãy đổi chiến lược mapping và operator.

## 7. flatMapSequential: xử lý đồng thời, phát đúng thứ tự đầu vào

Một lựa chọn thường phù hợp cho batch reads:

```java
record ProductRow(
    String requestedId,
    boolean found,
    String name,
    String errorCode
) {}

Mono<ProductRow> lookup(String id) {
    return mongoProductRepository.findById(id)
        .map(product ->
            new ProductRow(id, true, product.getName(), null)
        )
        .switchIfEmpty(Mono.just(
            new ProductRow(id, false, null, "NOT_FOUND")
        ));
}

Flux<ProductRow> results = Flux.fromIterable(ids)
    .flatMapSequential(id -> lookup(id), 8);
```

- Tới **8 lookups** có thể hoạt động cùng lúc; không mất input order khi phát kết quả.
- `switchIfEmpty` đảm bảo một input không tìm thấy vẫn có **một output** ở vị trí tương ứng.
- Nếu cần biểu diễn lỗi từng item mà không làm đứt cả batch, phải bổ sung chính sách typed error (xem mục xử lý lỗi).
- Với request có nhiều ID trùng, mỗi ID vẫn là một vị trí; nếu muốn de-duplicate, phải có hợp đồng mapping kết quả về vị trí ban đầu.

### 7.1. Một kết quả chậm có thể giữ lại nhiều kết quả đã xong

Giả sử A mất 5 giây nhưng 7 truy vấn khác hoàn thành sau 50 ms. `flatMapSequential` phải giữ chúng cho tới khi có thể phát A trước, khiến:

- Latency của B–H nhìn từ downstream tăng.
- Bộ đệm nội bộ tăng nếu upstream tiếp tục phát và concurrency/prefetch lớn.
- Cancellation do client ngắt kết nối làm các kết quả đã tính không còn được sử dụng.
- Trong trường hợp một inner không bao giờ hoàn tất, pipeline có thể bị kẹt ở đầu dòng.

Vì vậy, “giữ thứ tự mà vẫn xử lý song song” **có chi phí**. Nên đặt `timeout` cho từng inner, giới hạn concurrency và xét UX có thật sự cần thứ tự tổng thể hay chỉ cần correlation key.

### 7.2. Thứ tự được giữ từ **source Flux**

`flatMapSequential` không tự sort theo `createdAt`, `id`, `sequenceNumber` hay “thứ tự nghiệp vụ” nào khác. Nó chỉ giữ **vị trí các phần tử mà upstream phát ra**. Nếu query MongoDB/Neo4j trả rows không có sort, việc áp `flatMapSequential` chỉ giữ một thứ tự đã bất định.

Muốn thứ tự nghiệp vụ:

```java
Flux<Order> orders = Flux.from(
    mongoCollection.find(filter)
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
);
```

Ở đây `Sorts` thuộc MongoDB Java driver; cú pháp là ví dụ về điều kiện sort khi đọc. Cần chọn sort key có ý nghĩa/tie-breaker và index theo workload. Không dùng `Flux.sort` để sửa nguồn vô hạn hoặc query đã tạo quá nhiều row.

## 8. concatMap: khi phải xử lý lần lượt theo thứ tự upstream

Nếu một account có ba thay đổi **phụ thuộc** nhau:

```text
event seq=41: balance 100 -> 150
event seq=42: balance 150 -> 120
event seq=43: balance 120 -> 140
```

Chạy cùng lúc ba writes trên cùng account có thể làm trạng thái cuối sai. Với một nguồn đã bảo đảm sự kiện được phát theo seq tăng và chỉ có **một owner xử lý account đó**, có thể dùng:

```java
Flux<AccountEvent> eventsForOneAccount = ...;

Flux<WriteAck> acknowledgments = eventsForOneAccount
    .concatMap(event ->
        persistEventInDatabase(event)
    );
```

`concatMap` chỉ subscribe publisher xử lý seq 42 **sau khi** publisher seq 41 hoàn tất. Nếu `persistEventInDatabase` **chỉ hoàn tất khi write đã được database xác nhận** theo contract driver và không tự tách lệnh ghi fire-and-forget, việc subscription tuần tự giúp giữ trình tự **gửi và quan sát ACK** trong pipeline này.

**Nhưng** đừng suy từ đó mọi thứ đã tuyệt đối theo thứ tự:

- Một Java instance khác vẫn có thể ghi cùng account nếu không có giao thức phân quyền/lock/conditional version.
- Một ACK có thể mất sau khi server đã commit; outcome cần đối soát.
- Các side effects được tạo bên trong publisher có thể tách riêng nếu code `subscribe()` lén hoặc gọi async API rồi trả `Mono.just(...)` sớm.
- Một event seq 41 bị xử lý lặp sau seq 43 có thể ghi ngược nếu thiếu version/idempotency guard.
- Nếu nguồn vốn đã phát seq 43 trước seq 42, `concatMap` sẽ thực thi theo **thứ tự sai** ấy.

### 8.1. Anti-pattern: subscribe ở trong map

```java
Flux<WriteAck> broken = events.map(event -> {
    persistEventInDatabase(event).subscribe(); // Fire-and-forget.
    return new WriteAck(event.id(), "SENT");
});
```

Dòng `map` đã phát `SENT` khi write có thể chưa hoàn tất. `concatMap` bọc phía ngoài **không quản lý được** tác vụ đã tự subscribe. Các lỗi từ write có thể không được phản ánh đúng ở caller, cancellation không được liên kết và retry dễ lặp tác dụng phụ.

**Đúng:** Trả publisher của work vào pipeline:

```java
Flux<WriteAck> controlled = events
    .concatMap(event -> persistEventInDatabase(event));
```

Trong Reactor, compose thay vì subscribe thủ công ở sâu bên trong service.

## 9. Thứ tự **phát kết quả** không bảo vệ **thứ tự commit**

Ví dụ một lệnh ghi bất đồng bộ kết thúc không đều:

```java
Flux<WriteAck> visibleInInputOrder = events
    .flatMapSequential(event -> saveToNoSql(event), 8);
```

Giả sử cùng một document có ba sự kiện:

```text
input:           V7, V8, V9
save completes:  V9, V7, V8
emitted result:  ACK(V7), ACK(V8), ACK(V9)
final DB value:  Có thể V8 thay vì V9
```

**Mấu chốt:** `flatMapSequential` có thể sắp thứ tự **ACKs** trước khi phát ra, nhưng các writes đã được gửi đồng thời. Nó **không rollback**, **không serialize commits**, và **không tự chọn last-write-wins theo event version**.

Nếu invariant là “trạng thái cuối phải tương ứng sự kiện mới nhất”, thường cần một trong các chiến lược:

1. **Serialize per key:** chỉ một writer xử lý các sự kiện cho cùng aggregate theo thứ tự nguồn có ý nghĩa.
2. **Conditional write/CAS:** chỉ cập nhật nếu version nguồn mới hơn version đã lưu.
3. **Operation ID + idempotency:** không áp lặp cùng effect khi event redeliver.
4. **Aggregate transaction/lock:** các thay đổi liên quan phải atomically commit theo khả năng database.
5. **Reconciliation:** có thể đối soát source of truth sau lỗi/timeout/late event.

Sắp xếp kết quả downstream **không thay thế** các cơ chế đó.

## 10. Giữ thứ tự theo key, vẫn song song các key khác nhau

Một hệ có nhiều khách hàng:

```text
customer-A: events A1, A2, A3  (phải giữ thứ tự)
customer-B: events B1, B2     (độc lập với A)
customer-C: events C1, C2     (độc lập với A/B)
```

Cần **serial processing trong mỗi customer**, không cần khóa toàn hệ. Nếu nguồn sự kiện là một `Flux` có ordering hợp lệ theo key, một phương án Reactor:

```java
Flux<AccountEvent> source = ...;

Flux<WriteAck> acks = source
    .groupBy(AccountEvent::accountId)
    .flatMap(group ->
        group.concatMap(event ->
            writeAndAck(event)
        ),
        32
    );
```

Ý nghĩa:

- `groupBy` tạo các `GroupedFlux` theo accountId.
- `concatMap` trong mỗi group giữ thứ tự **sự kiện được group đó nhận** và chỉ chạy một inner một lần.
- `flatMap(...,32)` cho phép nhiều group được xử lý đồng thời.
- **Không có thứ tự tổng thể** giữa acks của account A/B/C; đó là điều được phép nếu invariant độc lập theo account.

### 10.1. Giới hạn quan trọng của groupBy

`groupBy` không tự là hệ thống phân vùng phân tán. Nó hoạt động trong **một subscription/pipeline** và có thể tạo vấn đề khi:

- Có hàng triệu keys khác nhau, group cardinality rất cao.
- Số groups phát ra vượt concurrency nên các groups không được tiêu thụ kịp, kéo theo backpressure/stall.
- Một group có một task chậm giữ phần tử cùng key ở phía sau.
- Source là luồng vô hạn; mỗi group giữ tài nguyên cho tới khi hoàn tất/cancel theo semantics của operator.
- Có hai JVM instances cùng nhận sự kiện một account mà không chia shard/key-owner; mỗi instance có `groupBy` riêng nên vẫn ghi cạnh tranh.

Với key cardinality rất lớn, nên dùng **broker partitioning theo key**, số workers/shards cố định, hàng đợi per-key có giới hạn, hoặc conditional writes thay vì mở một GroupedFlux sống lâu cho mỗi ID.

### 10.2. Thứ tự trong group vẫn dựa trên thứ tự đến

Nếu broker/event source gửi:

```text
account-A seq=13, rồi seq=12
```

`concatMap` sẽ xử lý 13 trước 12. Nó **không tự biết sequenceNumber phải tăng**. Thứ tự phải được thiết lập **trước khi xử lý**, hoặc event writer áp điều kiện version để không cho seq 12 ghi đè seq 13. Không giải bài toán out-of-order source chỉ bằng `groupBy`.

## 11. Cách giữ thứ tự xuyên JVM và các dịch vụ

Một process Java có thể giữ thứ tự trong pipeline của nó, nhưng hệ phân tán có nhiều producers/consumers, retries và network delays. Cần thêm hợp đồng ngoài Reactor.

### 11.1. Partition key của broker

Nếu dùng Kafka hoặc hệ event bus có phân vùng tương tự:

```text
event key = tenantId + "|" + accountId
events cùng key -> cùng partition (theo cấu hình/contract)
consumer đọc partition theo offset order
```

Điều này giúp bảo toàn thứ tự **trong một partition** khi producer/broker cấu hình và giao thức tương ứng được duy trì. Nó **không** bảo đảm thứ tự giữa nhiều partitions, và việc consumer nhận theo offset không tự buộc nhiều writes gửi song song đến database commit cùng thứ tự.

Cần chú ý producer retries, số producers cho cùng key, partition reassignment, consumer rebalances và deduplication. Nếu một consumer đọc đúng offset order rồi dùng `flatMap(save, 32)` cho **cùng key**, vẫn có thể ghi ngược.

### 11.2. Sequence number nghiệp vụ khác offset của broker

Một event có thể chứa:

```json
{
  "eventId": "ev-1048",
  "tenantId": "tenant-a",
  "aggregateId": "account-17",
  "aggregateVersion": 42,
  "type": "BalanceChanged"
}
```

`aggregateVersion` là thứ tự **nghiệp vụ** do nguồn sự thật cấp trong một transaction/aggregate update. Offset/sequence của broker chỉ thể hiện vị trí trong log, không thay thế version ở database khi đổi topology, replay hoặc nhập nhiều nguồn.

### 11.3. Nếu thiếu event version thì sao?

Có thể dùng một **ingestion sequence** được cấp trước khi parallelize, nếu mọi sự kiện đi qua cùng sequencer và business contract chỉ yêu cầu thứ tự nhận. Nhưng số thứ tự `Flux.index()` phát sinh sau khi đã merge hai streams **không thể phục hồi** thứ tự nghiệp vụ trước đó. Cần xác định rõ nguồn gốc sequence thay vì gắn một số rồi coi nó là timeline toàn hệ.

## 12. Conditional write: bảo vệ trạng thái khỏi kết quả về sai thứ tự

Giả sử MongoDB giữ một document projection:

```json
{
  "_id": "tenant-a|account-17",
  "aggregateVersion": 42,
  "balanceMinor": 14000
}
```

Khi nhận event version 41 sau version 42, application không được áp bản cũ. Một cách là cập nhật **có điều kiện** theo business version:

```java
// MongoDB Java Reactive Streams Driver: Publisher<UpdateResult>.
// Ví dụ áp dụng khi document đích đã tồn tại.
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import reactor.core.publisher.Mono;

Mono<UpdateResult> applyIfNewer(AccountEvent event) {
    String id = event.tenantId() + "|" + event.accountId();

    return Mono.from(collection.updateOne(
        Filters.and(
            Filters.eq("_id", id),
            Filters.lt("aggregateVersion", event.version())
        ),
        Updates.combine(
            Updates.set("balanceMinor", event.balanceMinor()),
            Updates.set("aggregateVersion", event.version())
        )
    ));
}
```

**Đây là pseudocode Java theo driver API**, giả định `collection` là reactive Mongo collection và các types như `UpdateResult`/`AccountEvent` đã định nghĩa. Nó **không** tự tạo document vắng mặt; `matchedCount=0` có thể nghĩa là document không tồn tại **hoặc** version không nhỏ hơn event. Caller cần phân biệt bằng policy hoặc quản lý việc tạo có uniqueness/condition phù hợp. Nếu event cùng version nhưng payload khác, đó là conflict cần điều tra, không được báo duplicate an toàn vô điều kiện.

MongoDB hỗ trợ atomicity ở **một document** theo giao dịch/cơ chế update tương ứng. Nếu một thay đổi gồm nhiều documents và relationships, phạm vi transaction và idempotency phải được thiết kế riêng; một conditional update không tự giải quyết multi-store atomicity.

### 12.1. Nhiều NoSQL stores, nhiều điều kiện khác nhau

| Store/đường truy cập | Cơ chế nên cân nhắc | Phạm vi cần xác minh |
| --- | --- | --- |
| MongoDB | Filter theo `_id + version` trong một update; transaction nếu nhiều documents | Atomicity trên document, transaction config và retry semantics |
| Redis | Lua script/transaction phù hợp để so version và set atomically trong phạm vi hỗ trợ | Redis single-key/shard, failover/durability, script behavior |
| Cassandra | LWT `IF`/conditional update khi thật sự cần compare-and-set | Paxos cost, partition scope, consistency, timeouts |
| Neo4j | Write transaction, constraint, lock/optimistic version trên aggregate node | Thứ tự writers và cardinality của relationships |
| DynamoDB | `ConditionExpression` với `UpdateItem`/`PutItem` | Atomicity item, conflict vs throttle/timeout |
| Search/vector projection | Engine-side version/seq conditions hoặc sequencer theo ID | Ngăn late event ghi đè, delete/tombstone và refresh |

Không giả định mỗi store có API “setIfNewer” giống nhau. Chọn cơ chế dựa trên invariant và **tài liệu của phiên bản triển khai**, đo chi phí khi contention cao.

### 12.2. Đừng chỉ kiểm tra version rồi ghi

Sai:

```text
GET aggregateVersion = 41
if event.version == 42:
    UPDATE document with version 42  // unconditional
```

Một writer khác có thể ghi version 43 giữa GET và UPDATE. Muốn bảo vệ **race**, điều kiện phải được kiểm tra **trong cùng thao tác atomic/transaction** nơi thực hiện ghi.

## 13. Khi chỉ cần giữ thứ tự JSON trả về

Có những use case **không cần serialize database reads**:

```text
Input:  [ID-A, ID-B, ID-C]
Output: [Result-A, Result-B, Result-C]
```

Giải pháp trong Reactor:

```java
Flux.fromIterable(requestedIds)
    .flatMapSequential(id ->
        repository.findById(id)
            .map(doc -> Lookup.found(id, doc))
            .switchIfEmpty(Mono.just(Lookup.missing(id)))
            .onErrorResume(error ->
                Mono.just(Lookup.failed(id, errorCategory(error)))
            ),
        12
    )
    .collectList();
```

Đầu ra có **một phần tử cho mỗi input** khi mỗi inner chỉ phát tối đa một kết quả và mọi lỗi đều được chuyển thành typed result. Các lookup vẫn có thể chạy đồng thời; response JSON sau `collectList()` có thứ tự input.

Nếu data rất lớn, `collectList()` giữ toàn bộ kết quả trong memory; cần giới hạn request size/page size. Với API streaming, có thể vẫn dùng `flatMapSequential` nhưng cần dự tính buffer và head-of-line latency.

### 13.1. Khi có request IDs trùng

Input `[A, B, A]` có ba vị trí, dù chỉ hai ID khác nhau. Nếu tối ưu bằng cách dedupe queries:

1. Giữ mỗi vị trí `(index, requestedId)`.
2. Tạo bản đồ `id → fetched value` hoặc một `Mono.cache` có vòng đời **theo request** nếu phù hợp.
3. Map kết quả trở lại từng vị trí, không loại mất lần xuất hiện thứ hai.
4. Không dùng cache xuyên tenant nếu identity/authorization khác.

Đừng dùng `distinct()` trên input rồi trả hai results mà API hứa ba vị trí. Thứ tự output là contract, không phải hệ quả của database.

### 13.2. Khi response có thể chấp nhận thứ tự hoàn thành

Nếu API trả SSE/websocket hoặc events kiểu:

```json
{"requestIndex": 2, "id": "C", "state": "DONE"}
{"requestIndex": 1, "id": "B", "state": "DONE"}
{"requestIndex": 0, "id": "A", "state": "DONE"}
```

client có thể hiển thị ngay kết quả hoàn thành, **không cần chặn sau A**, miễn mỗi message có correlation ID và application contract cho phép out-of-order. Đây thường là lựa chọn trải nghiệm tốt hơn nếu một tác vụ hiếm khi rất chậm.

## 14. Gắn chỉ số trước khi parallelize và reassemble kết quả

Một cách giữ tính liên kết vị trí khi merge kết quả bất đồng bộ:

```java
record IndexedResult(long index, String id, Result value) {}

Flux<IndexedResult> completedAsReady =
    Flux.fromIterable(ids)
        .index()
        .flatMap(tuple -> {
            long position = tuple.getT1();
            String id = tuple.getT2();

            return lookupAsync(id)
                .map(value -> new IndexedResult(
                    position, id, value
                ))
                .switchIfEmpty(Mono.just(
                    new IndexedResult(
                        position, id, Result.missing(id)
                    )
                ));
        }, 16);
```

`index()` gắn số `0,1,2,...` theo **thứ tự upstream phát ra tại thời điểm đó**. Sau `flatMap`, tuple có thể đến sai thứ tự nhưng vẫn giữ chỉ số gốc. Cách này hữu ích để:

- Trả streaming completion-order kèm index.
- Tập hợp một **batch hữu hạn** rồi sort theo index.
- Ghi trace theo request position.
- Dò xem query nào chậm/lỗi.

### 14.1. Sort lại phải có giới hạn

```java
Mono<List<IndexedResult>> ordered = completedAsReady
    .collectSortedList(
        java.util.Comparator.comparingLong(
            IndexedResult::index
        )
    );
```

Thứ tự được khôi phục **sau khi toàn bộ Flux hoàn tất**. Đánh đổi:

- Không streaming ordered results sớm.
- Giữ mọi item trong memory.
- Nếu một inner không hoàn tất, whole batch treo.
- Nếu có lỗi làm terminate pipeline, cần error policy.
- Không bảo vệ write side-effect order.

Với input hữu hạn nhỏ, cách này đơn giản và chính xác; với input dài/unbounded, ưu tiên `flatMapSequential` hoặc thuật toán reorder buffer có giới hạn.

### 14.2. Reorder buffer cho streaming

Một reorder buffer có trạng thái:

```text
nextExpectedIndex = 0
pending = map<index, result>

OnResult(i, value):
  pending[i] = value
  while pending contains nextExpectedIndex:
      emit pending.remove(nextExpectedIndex)
      nextExpectedIndex++

OnTimeout(i):
  emit a typed failure/timeout placeholder for i
  then release later buffered results in order
```

Muốn đúng trong production cần giới hạn số pending, xử lý duplicate indexes/gap/cancellation, single-threaded state owner hoặc synchronization, và hiểu demand/backpressure. Đây là lý do `flatMapSequential` thường thích hợp hơn việc tự viết reorder buffer, trừ khi API có yêu cầu timeout/partial release rất đặc thù.

## 15. CompletableFuture: xử lý song song nhưng trả theo danh sách đầu vào

Không phải ứng dụng Java nào cũng dùng Reactor. Với `CompletableFuture` có thể bảo toàn output order nếu giữ futures theo vị trí:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record LookupResult(String id, String value) {}

ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    List<String> ids = List.of("A", "B", "C");
    List<CompletableFuture<LookupResult>> futures =
        new ArrayList<>();

    for (String id : ids) {
        futures.add(CompletableFuture.supplyAsync(
            () -> blockingRead(id),
            pool
        ));
    }

    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).join();

    List<LookupResult> results = futures.stream()
        .map(CompletableFuture::join)
        .toList();

    // results cùng thứ tự với futures, tức cùng thứ tự ids.
} finally {
    pool.shutdown();
}
```

Đoạn ví dụ dùng cách quản lý executor tương thích **Java 17**. Trong ứng dụng server, thường dùng executor do framework/quy trình khởi tạo quản lý, thay vì tạo và đóng thread pool cho từng HTTP request.

- Futures có thể **hoàn thành B, C, A**, nhưng list `futures` được tạo theo A, B, C.
- `allOf().join()` đợi toàn bộ, rồi `stream().map(join)` trả theo list order.
- Nếu một future lỗi, `allOf().join()` có thể ném `CompletionException`; phải xác định trả lỗi batch hay per-item result.
- Nếu tác vụ I/O là blocking, executor phải có số threads/queue/budget phù hợp.
- `join()` chặn thread gọi; không dùng bừa trong Reactor event loop/HTTP non-blocking thread.
- Tương tự `flatMapSequential`, việc list đã có thứ tự **không bảo vệ thứ tự write commits**.

### 15.1. Java 17: vòng đời executor rõ ràng

```java
ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    // Tạo futures, allOf().join(), map kết quả như trên.
} finally {
    pool.shutdown();
}
```

Nếu việc dừng cần chờ/interrupt tasks, thiết kế shutdown policy và cancellation phù hợp; `shutdown()` không tự hủy ngay mọi tác vụ. Trong ứng dụng server, thường dùng **executor được quản lý lâu dài** thay vì tạo pool cho mỗi HTTP request.

### 15.2. allOf không tạo thứ tự hoàn thành

`CompletableFuture.allOf(...)` chỉ cung cấp completion signal khi các futures đã hoàn tất theo semantics của nó. Nó **không** tự trả danh sách kết quả đã sắp xếp. Chính việc giữ `List<CompletableFuture<...>>` theo input position và truy cập theo thứ tự là cơ chế đảm bảo output order.

## 16. Scheduler và blocking I/O trong Reactor

Đổi toán tử không tự biến một driver blocking thành non-blocking. Các lưu ý:

- **Reactive MongoDB driver/Spring Data Reactive MongoDB** trả Reactive Streams publishers; compose trực tiếp.
- **Lettuce reactive Redis** có API dựa trên reactive types và cơ chế thread/event-loop riêng; không đặt xử lý blocking trên event loop.
- **Cassandra driver async** trả kiểu future/CompletionStage; có thể bridge sang `Mono`.
- **Neo4j reactive API** dùng publisher/reactive transaction theo phiên bản driver; cần chọn đúng abstraction, không tự trộn reactive với blocking transaction.
- Các SDK NoSQL khác có thể cung cấp `CompletableFuture` hoặc async API; bridge và quản lý cancellation/timeout phù hợp.

Nếu phải gọi một hàm **blocking**:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Product> product = Mono.fromCallable(
        () -> blockingRepository.loadProduct(productId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` dành cho blocking work được giới hạn/budget, **không** làm blocking call trở nên non-blocking ở mức tài nguyên. Nếu có reactive/async driver thật, ưu tiên dùng chúng thay vì bọc hàng nghìn blocking calls bằng nhiều threads.

### 16.1. parallel() không phải thuốc giữ thứ tự

`Flux.parallel(n).runOn(Schedulers.parallel())` tạo rails phù hợp cho CPU-bound transformations. Khi ghép rails lại bằng `sequential()`, không nên dựa vào thứ tự toàn cục như hợp đồng nghiệp vụ nếu không có bảo đảm cụ thể từ operator/phiên bản/cách phân chia. Với ordered async I/O, `flatMapSequential` hoặc `concatMap` thể hiện ý định rõ ràng hơn.

### 16.2. Không dùng block() trong event-loop

Sai:

```java
Flux<Result> results = ids.map(id ->
    reactiveRepository.findById(id).block()
);
```

Việc `block()` có thể gây deadlock/stall, giảm throughput và mất lợi ích non-blocking; trong một số scheduler thread Reactor còn từ chối blocking operation. Hãy dùng `flatMapSequential`/`concatMap` để compose các `Mono` đúng cách.

## 17. Backpressure, concurrency và tài nguyên

**Giữ thứ tự** khi chạy đồng thời thường cần buffer cho các tác vụ hoàn thành sớm. Không có toán tử nào biến mọi nhu cầu thành vô hạn memory.

Ví dụ:

```java
Flux<ProductRow> rows = Flux.fromIterable(ids)
    .flatMapSequential(
        id -> lookup(id)
            .timeout(java.time.Duration.ofSeconds(2)),
        16,
        32
    );
```

Tham số cuối là `prefetch` theo overload tương ứng; ý nghĩa tài nguyên phụ thuộc đặc điểm publishers và implementation của Reactor. Chỉ số `concurrency=16` hạn chế số inner được subscribe đồng thời **trong pipeline đó**, không phải quota toàn bộ cluster khi có 100 HTTP requests cùng lúc.

### 17.1. Các nguồn khiến buffer tăng

- Source phát quá nhanh, downstream subscriber chậm.
- Một inner đầu dòng chậm và nhiều inner sau hoàn thành.
- Mỗi inner trả hàng nghìn records, prefetch lớn.
- Một bước `collectList()` cố materialize toàn bộ stream.
- Retry/timeout làm một số inner giữ tài nguyên lâu.
- App tự buffer ngoài Reactor bằng List/Map không giới hạn.

### 17.2. Đặt giới hạn ở nhiều lớp

| Tầng | Giới hạn cần cân nhắc | Nếu thiếu |
| --- | --- | --- |
| API | Max IDs/page size, deadline | Một request giữ hàng triệu lookups |
| Reactor | Concurrency/prefetch, buffer bounds | Memory và scheduler quá tải |
| Driver | Connection pool, max in-flight requests | Throttling/pool exhaustion |
| Database | Query paging, index, rate limits | Latency tăng và timeouts |
| Service fleet | Global/per-tenant concurrency | 100 instances cùng tạo spike |
| Recovery | Retry attempts, backoff/jitter, DLQ | Retry storm và work mất trạng thái |

### 17.3. Backpressure không thay quota nghiệp vụ

Reactive Streams `request(n)` điều tiết nhu cầu từ downstream, nhưng:

- Source là hot producer/queue hoặc SDK đã tạo futures có thể không dừng theo demand.
- Một lệnh DB đã gửi đi có thể vẫn chạy sau cancellation.
- Fleet-wide throttling cần rate limiter/bulkhead ở tầng khác.
- Giới hạn concurrency không tự đảm bảo fairness giữa tenants.

Đừng chỉ tăng `prefetch`/concurrency khi throughput thấp mà chưa đo connection pool, database saturation và p99.

## 18. Error handling: thứ tự không có nghĩa bỏ lỗi hoặc bỏ vị trí

Giả sử một request có `[A,B,C]`; B bị timeout. Nếu dùng:

```java
Flux.fromIterable(ids)
    .flatMapSequential(this::load, 8)
    .onErrorContinue((error, object) -> { /* ignored */ });
```

thì logic có thể **bỏ B** và làm lệch số lượng kết quả. `onErrorContinue` còn có semantics khó dự đoán với một số operators và không phải cách chung để quản lý lỗi I/O. Thay vào đó, tạo một **typed outcome** cho mỗi input:

```java
sealed interface LookupOutcome
    permits Found, Missing, Failed {}

record Found(String id, Product product)
    implements LookupOutcome {}

record Missing(String id)
    implements LookupOutcome {}

record Failed(String id, String errorCode)
    implements LookupOutcome {}

Mono<LookupOutcome> safeLookup(String id) {
    return reactiveRepository.findById(id)
        .<LookupOutcome>map(
            product -> new Found(id, product)
        )
        .switchIfEmpty(Mono.just(new Missing(id)))
        .timeout(java.time.Duration.ofSeconds(2))
        .onErrorResume(error ->
            Mono.just(new Failed(
                id, classifyError(error)
            ))
        );
}

Flux<LookupOutcome> outcomes = Flux.fromIterable(ids)
    .flatMapSequential(this::safeLookup, 12);
```

Lợi ích: mỗi ID có **một outcome**; thứ tự response không đổi, ngay cả khi lookup fail. Nhưng không nên coi mọi lỗi là “FAILED có thể chấp nhận”: với lỗi authorization hoặc cấu hình sai, API có thể phải fail toàn request. Đây là chính sách nghiệp vụ, không chỉ vấn đề toán tử.

### 18.1. Timeout và thứ tự

Nếu đầu dòng A chậm, `timeout` chuyển A thành `Failed(A,TIMEOUT)` sau deadline và cho phép B/C đã hoàn thành được phát tiếp, giữ thứ tự. Nếu không có timeout, một publisher bị treo có thể giữ toàn bộ ordered output. Timeout per-item cộng overall API deadline; không để 1000 items lần lượt timeout 2 giây khiến request kéo dài khó lường.

### 18.2. Retry làm thay đổi thời gian hoàn thành

```java
Mono<Result> request = load(id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            3, java.time.Duration.ofMillis(100)
        ).maxBackoff(java.time.Duration.ofSeconds(1))
    );
```

Retry có thể tăng delay của một inner và làm buffer của `flatMapSequential` lớn hơn. Với read-only operations, retry transient thường dễ hơn write. Với writes, **trước khi retry** phải xét idempotency, version/CAS, unknown outcome và side effects ngoài database.

### 18.3. Không phát kết quả “thành công” khi database chưa xác nhận

`Mono.just(new Ack(...))` được trả trước khi I/O publisher hoàn tất khiến chain báo success giả. Tương tự, gọi email/Redis publish bên trong `doOnNext` rồi kỳ vọng transaction DB rollback được side effect đó là sai phạm vi. Dùng một contract ACK rõ: **accepted, persisted, committed, replicated, projection-visible** là các mốc khác nhau.

## 19. Cancellation: dừng subscription không phải rollback toàn hệ

Client đóng HTTP connection khi request đang lookup/ghi. Reactive framework có thể cancel subscription, nhưng:

- Lệnh database **đã gửi** có thể vẫn được xử lý/commit tùy driver và server.
- Cancel `Mono` không đồng nghĩa đã undo một write.
- Một `CompletableFuture.cancel(true)` không bảo đảm remote request đã hủy.
- Nếu event đã ACK queue trước khi DB commit, cancellation có thể làm mất event.
- Nếu DB đã commit nhưng event chưa ACK, redelivery có thể gây thao tác lặp.

Với **read-only batch**, cancellation có thể tiết kiệm tài nguyên nếu driver hỗ trợ. Với **commands có business effects**, workflow cần operation ID, trạng thái bền vững và reconciliation; không dựa vào client còn kết nối mới dám hoàn tất nghĩa vụ ghi.

### 19.1. Hủy bỏ làm gì với ordered buffer?

`flatMapSequential` có thể đã có kết quả B/C trong buffer khi A bị cancel. Nếu whole subscription bị cancel, B/C có thể không bao giờ được phát. Điều này phù hợp reactive semantics, nhưng nếu B/C chứa writes đã commit, việc không có ACK downstream **không** có nghĩa writes chưa xảy ra.

## 20. Transaction scope và thứ tự trong các NoSQL stores

| Bối cảnh | Thứ tự cần bảo vệ | Thiết kế phù hợp hơn |
| --- | --- | --- |
| Đọc 20 MongoDB documents độc lập | Thứ tự output theo IDs yêu cầu | `flatMapSequential` hoặc indexed batch mapping |
| Cập nhật cùng MongoDB document theo version | Không ghi ngược trạng thái | Conditional update/CAS, serialize per ID |
| Redis cache refresh nhiều keys độc lập | Có thể không cần tổng thứ tự | `flatMap` có giới hạn, keys ổn định |
| Redis commands trên một key | Command semantics, atomicity/ordering | Lua/transaction/version gate theo nhu cầu |
| Cassandra writes theo cùng partition | Business version và ordering | Query model, conditional write khi cần, consistency policy |
| Neo4j tạo/xóa cạnh liên quan | Invariant transaction/cardinality | Neo4j write transaction, lock/version theo aggregate |
| CDC cập nhật search/vector projection | Event ordering theo document ID | Key partition + sourceVersion/conditional index write |
| Trả batch HTTP gồm N kết quả | Một outcome per input | `flatMapSequential` + typed outcomes |
| Phát SSE khi từng việc xong | Ưu tiên nhanh, kết quả có ID | `flatMap` + correlation/sequence |
| Ghi MongoDB rồi Redis | Không có atomicity xuyên store | Outbox/eventual consistency và idempotent consumer |

**Không có toán tử Reactive Streams nào tự biến nhiều database writes thành một distributed ACID transaction.** Khi ứng dụng cập nhật MongoDB rồi Redis, hoặc MongoDB và Neo4j, cần xác định source of truth và outbox/reconciliation. `concatMap` chỉ tuần tự hóa những publishers mà ứng dụng quản lý; nó không cấp rollback toàn hệ thống.

### 20.1. Reactive transaction còn phụ thuộc context

Trong Spring Reactive Transaction Management, transaction context có thể gắn với Reactor context/subscription theo framework/driver. Tự tạo một `subscribe()` mới hoặc chuyển sang imperative client/session riêng có thể **thoát khỏi transaction boundary** mà developer tưởng đang có. Cần kiểm tra khả năng transactional thực của từng reactive driver (Mongo, Neo4j, Redis…) và dùng `TransactionalOperator`/API được hỗ trợ cho đúng phạm vi; không mặc định `@Transactional` bao trùm mọi nguồn reactive và mọi store.

### 20.2. Thứ tự ACK không bằng read-your-writes trên replica

Ngay cả khi `concatMap` đợi write A hoàn tất rồi mới đọc B, một read hướng sang replica/eventually consistent index có thể chưa thấy write A theo semantics database. Cần chọn read concern/consistency level/bookmarks/causal session hoặc đọc ở source thích hợp. **Emission order ≠ visibility order**.

## 21. Thiết kế batch response: một vị trí, một trạng thái

Một API nhận:

```json
{
  "ids": ["p-100", "p-101", "p-102"]
}
```

Hợp đồng đề xuất:

```json
{
  "results": [
    {"requestIndex": 0, "id": "p-100", "status": "FOUND", "name": "A"},
    {"requestIndex": 1, "id": "p-101", "status": "NOT_FOUND"},
    {"requestIndex": 2, "id": "p-102", "status": "TIMEOUT"}
  ]
}
```

Điều quan trọng:

1. Response giữ **thứ tự input** nếu contract nói là ordered batch.
2. Mỗi phần tử có `requestIndex` để xác minh và xử lý trường hợp ID trùng.
3. Item không tồn tại phải có placeholder `NOT_FOUND`; đừng lặng lẽ bỏ nó.
4. Item timeout/lỗi có trạng thái riêng; không biến thành NOT_FOUND.
5. Nếu API chỉ hỗ trợ all-or-nothing, trả lỗi batch có mô tả rõ thay vì partial success trá hình.
6. Không trả thông tin tài liệu tenant khác khi filter/authorization fail.
7. Có `maxBatchSize` và timeout tổng; đừng giữ HTTP response vô hạn chờ một item.

### 21.1. Không dựa vào index của result để gắn với request khi đã dùng flatMap

Sai:

```java
List<Result> result = flatMapped.collectList().block();
for (int i = 0; i < ids.size(); i++) {
    render(ids.get(i), result.get(i));  // Có thể ghép sai.
}
```

Nếu `flatMap` phát theo completion order, `result.get(i)` không tương ứng `ids.get(i)`. Dùng `flatMapSequential` hoặc gắn `requestIndex` trước khi parallelize rồi sort bounded.

## 22. Hiệu năng: throughput, head-of-line và độ trễ đuôi

Xét ba lookups A=400ms, B=10ms, C=10ms:

| Chiến lược | I/O đồng thời | Thứ tự emit | Khi nào B hiện với client? |
| --- | --- | --- | --- |
| `flatMap` | Có | B,C,A | ~10 ms |
| `flatMapSequential` | Có | A,B,C | Sau A, ~400 ms |
| `concatMap` | Không | A,B,C | Sau A rồi B, ~410 ms |
| futures + `allOf` | Có | A,B,C khi assemble | Sau toàn bộ, ~400 ms |

Các mốc là minh họa, không bao gồm queue, network, scheduler/serialization và database latency. Bài toán lựa chọn:

- **Thứ tự output bắt buộc:** chấp nhận head-of-line hoặc dùng API batch chờ hoàn thành.
- **Phản hồi sớm quan trọng:** phát completion-order nhưng gắn key/index.
- **Thứ tự write bắt buộc:** serialize per aggregate hoặc dùng version/conditional writes, dù throughput trên một key giảm.
- **SLO latency đuôi nghiêm ngặt:** đặt per-item timeout, max concurrency, bulkhead và không để một key nóng ảnh hưởng mọi tenant.

### 22.1. Tại sao tăng concurrency có thể làm chậm hơn?

Nếu driver pool chỉ có 20 connections nhưng mỗi HTTP request tạo `flatMapSequential(...,100)` và có 50 requests cùng lúc, tổng 5000 inner publishers tranh tài nguyên. Có thể xuất hiện:

- Queue wait và timeouts.
- DB throttling, replica lag.
- Nhiều pending results bị giữ do head-of-line.
- Memory/GC pressure.
- Retries đồng pha tăng tải.
- Tenant fairness kém.

Concurrency phải được chọn theo **pool capacity, partition hotness, query size, memory và workload thực tế**, không phải số CPU cores đơn lẻ.

## 23. Quan sát thứ tự và tracing

Một trace trên mỗi item nên có:

```text
requestId
requestIndex / sourceSequence
aggregateIdHash / tenantScope
operationId / eventId
subscribedAt
startedAt
dbAckAt
completedAt
emittedAt
attemptCount
outcome
database/partition
expectedVersion / observedVersion
```

Nhờ đó phân biệt:

- `completedAt(B) < completedAt(A)` nhưng `emittedAt(A) < emittedAt(B)`: **ordered emission buffering**.
- `dbAckAt(V9) < dbAckAt(V8)`: **write ordering risk**, cần kiểm tra trạng thái cuối/version.
- `requestIndex` khác `sourceSequence`: source đã phát theo thứ tự nào?
- Retry làm một inner bị chậm hay driver pool bị kẹt?
- Một group bị hot và chiếm tài nguyên ra sao?

Metrics cần theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| `reactive_inflight_inner` | Inner publishers đang active |
| `reactive_ordered_buffer_items` | Kết quả đã xong nhưng chưa được emit nếu có instrument được |
| `reactive_lookup_latency_p95_p99` | Thời gian I/O |
| `reactive_emit_lag_p95_p99` | Chênh lệch completion → emission |
| `reactive_batch_total_latency` | Thời gian end-to-end |
| `reactive_timeout_total` | Số item/batch timeout |
| `reactive_retry_total` | Retry theo loại lỗi |
| `reactive_cancel_total` | Client/downstream cancel |
| `aggregate_stale_version_skipped` | Event cũ bị từ chối bằng version guard |
| `aggregate_out_of_order_detected` | Phát hiện sequence không kỳ vọng |
| `db_pool_wait_p95` | Thời gian đợi connection |
| `per_key_queue_depth` | Backlog cho hot keys |

Đây là **tên metric ứng dụng gợi ý**, không phải mọi chỉ số được Reactor cung cấp sẵn. Tránh gắn raw userId/tenantId làm metric labels cardinality cao hoặc log dữ liệu nhạy cảm.

## 24. Kiểm thử xác định bằng StepVerifier

Có thể kiểm thử thứ tự mà không chờ đồng hồ thật bằng `reactor-test`.

### 24.1. Virtual time cho delay publishers

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.time.Duration;

class OrderTests {
    record Job(String id, long delayMs) {}

    static Mono<String> work(Job j) {
        return Mono.delay(Duration.ofMillis(j.delayMs()))
            .map(ignore -> j.id());
    }

    static Flux<Job> jobs() {
        return Flux.just(
            new Job("A", 200),
            new Job("B", 20),
            new Job("C", 70)
        );
    }

    @Test
    void flatMapEmitsByCompletion() {
        StepVerifier.withVirtualTime(
            () -> jobs().flatMap(OrderTests::work, 3)
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("B", "C", "A")
        .verifyComplete();
    }

    @Test
    void flatMapSequentialPreservesInputOrder() {
        StepVerifier.withVirtualTime(
            () -> jobs().flatMapSequential(
                OrderTests::work, 3
            )
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("A", "B", "C")
        .verifyComplete();
    }

    @Test
    void concatMapSubscribesSerially() {
        StepVerifier.withVirtualTime(
            () -> jobs().concatMap(OrderTests::work)
        )
        .thenAwait(Duration.ofMillis(500))
        .expectNext("A", "B", "C")
        .verifyComplete();
    }
}
```

`StepVerifier.withVirtualTime` cần tạo publisher **trong Supplier** để các timers được gắn với virtual scheduler phù hợp. Các assertions thể hiện thứ tự mong đợi khi timers hoàn tất; không dùng kết quả này làm bảo đảm rằng network I/O thực sẽ có chính xác completion order B,C,A trên mọi lần chạy.

### 24.2. Test concurrent results bằng publishers điều khiển được

Một cách khác là tạo ba `Sinks.One` và chủ động hoàn thành theo thứ tự B,C,A rồi kiểm tra `flatMapSequential` vẫn emit A,B,C. Cách này tách thứ tự hoàn thành khỏi OS scheduling, hữu ích khi kiểm thử mapper và cancellation.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.One<String> a = Sinks.one();
Sinks.One<String> b = Sinks.one();
Sinks.One<String> c = Sinks.one();

Flux<String> ordered = Flux.just(
    a.asMono(), b.asMono(), c.asMono()
).flatMapSequential(mono -> mono, 3);

StepVerifier.create(ordered)
    .then(() -> b.tryEmitValue("B"))
    .then(() -> c.tryEmitValue("C"))
    .then(() -> a.tryEmitValue("A"))
    .expectNext("A", "B", "C")
    .verifyComplete();
```

Kiểm thử này chỉ chứng minh **emission order**, không chứng minh transaction commit order. Muốn kiểm tra writes, cần test integration thật có hai workers và version assertions.

## 25. Integration tests: NoSQL, lỗi và cạnh tranh

| Trường hợp | Thiết lập | Điều cần chứng minh |
| --- | --- | --- |
| Three async reads | A chậm, B/C nhanh | `flatMapSequential` giữ input order |
| flatMap independent reads | Completion đảo thứ tự | Kết quả có correlation key, client không ghép sai |
| Mono.empty | ID không tồn tại | Có `NOT_FOUND` placeholder theo contract |
| Một lookup timeout | B bị treo | A/B/C vẫn đúng vị trí, B có trạng thái TIMEOUT |
| Một lookup error | DB lỗi transient | Policy fail batch hoặc per-item outcome rõ ràng |
| Client cancel | Hủy subscription | Không báo dữ liệu/ghi chưa được xác minh là rollback |
| High concurrency | Nhiều requests, pool hữu hạn | Không vượt SLO hoặc gây memory không giới hạn |
| Đọc unsorted | Mongo/Neo4j query không sort | Không khẳng định upstream có thứ tự nghiệp vụ |
| Read sorted | Sort + unique tie-breaker | Thứ tự source đúng rồi mới giữ bằng Reactor |
| Same-key writes với flatMap | V7/V8/V9 gửi đồng thời | Phát hiện có thể commit sai thứ tự |
| Same-key writes với concatMap | Source seq tăng | Subscription/ACK xử lý tuần tự trong một consumer |
| Other writer bypasses consumer | Two JVMs ghi cùng ID | Version guard ngăn stale overwrite |
| groupBy per-key | A1,A2,B1,B2,A3 | A1→A2→A3, B1→B2; A/B có thể interleave |
| groupBy many keys | Rất nhiều groups, concurrency nhỏ | Phát hiện/backpressure tránh treo và quá tải |
| Event source out-of-order | Seq 13 đến trước seq 12 | Không giả định concatMap tự sửa source order |
| Duplicate event | Event V8 tới hai lần | Idempotency policy xử lý |
| Timeout after commit | ACK bị mất | Không retry write mù, có outcome reconciliation |
| Cassandra conditional write | Hai updates tranh version | Conflict được phân loại, không ghi ngược |
| Neo4j relationship update | Một aggregate có nhiều edges | Transaction/invariant riêng, không chỉ emission order |
| Cross-store write | Mongo commit, Redis fail | Outbox/retry consumer, không hứa atomicity chung |
| Response with duplicate IDs | [A,B,A] | Trả đủ ba vị trí, có index |
| Sort after flatMap | Batch hữu hạn | Khôi phục index order nhưng chi phí buffer đo được |
| Long-lived stream | Không bao giờ hoàn tất | Không dùng `collectSortedList` vô hạn |
| Reactive transaction context | Nested subscribe bên trong tx | Test phát hiện work thoát khỏi tx scope |

### 25.1. Test writes cùng aggregate

```text
Given:
  Account account-17 version=40
  Event V41, V42, V43 mô tả snapshot chính xác
When:
  Hai workers nhận event theo thứ tự khác nhau
  Có delay/throttle làm completion V43 trước V42
Then:
  Stored version cuối không nhỏ hơn 43 nếu V43 đã áp thành công
  V42 đến muộn bị skip/conflict theo policy
  Không có event trùng tạo side effect lặp
  Có log/metric cho stale event
```

Test này phải chạy với **database thật**/integration environment, vì một unit test Reactor không thể kiểm tra atomicity hoặc lock behavior của server.

### 25.2. Test source-order bị mất trước pipeline

```text
Given:
  Source emits events [V43, V41, V42]
When:
  .concatMap(write)
Then:
  Operator vẫn subscribe theo [V43, V41, V42]
  Database chỉ an toàn nếu có version gate/ordering policy
```

Mục đích là buộc người học phân biệt **source order** với **semantic version order**.

## 26. Sai lầm thường gặp

1. **Dùng `flatMap` mà hứa kết quả luôn cùng vị trí input.** Completion order có thể khác.
2. **Thay `flatMap` bằng `flatMapSequential` rồi kết luận writes commit đúng thứ tự.** Chỉ thứ tự phát ra được giữ.
3. **Dùng `concatMap` cho mọi đọc độc lập.** Có thể làm throughput thấp và latency cao không cần thiết.
4. **Nghĩ `parallel()` là cách dễ nhất để giữ thứ tự.** Rails không thay hợp đồng sequence.
5. **Không có sort trong truy vấn NoSQL nguồn.** Reactor không biết thứ tự nghiệp vụ cần là gì.
6. **Dựa vào ID tự nhiên/tên hiển thị để suy thứ tự.** Cần sequence/sort key.
7. **Bỏ qua kết quả empty.** Batch response bị lệch vị trí.
8. **Dùng `onErrorContinue` để nuốt mọi lỗi.** Có thể âm thầm bỏ item.
9. **`subscribe()` bên trong `map`.** Tạo fire-and-forget work không do pipeline quản lý.
10. **`block()` trên event loop.** Phá mô hình reactive và có thể gây deadlock.
11. **Không đặt timeout cho inner đầu dòng.** Giữ cả ordered stream.
12. **Tăng concurrency vô hạn.** Tắc pool, memory và DB bị throttle.
13. **Dùng `collectList()`/`sort()` trên stream vô hạn.** Không hoàn tất hoặc OOM.
14. **Không giữ correlation key/index.** Khó debug request có IDs trùng.
15. **Dùng groupBy cho hàng triệu keys mà không tính tài nguyên.** Có thể stall/leak/backpressure.
16. **Coi groupBy một JVM là bảo đảm cross-instance.** Writers khác vẫn cạnh tranh.
17. **Nguồn phát seq 13 trước 12 nhưng nghĩ concatMap sẽ sửa.** Nó giữ thứ tự đến.
18. **Chỉ GET version rồi unconditional UPDATE.** Race làm ghi ngược.
19. **Dùng sort ACK như một transaction.** Side effects đã xảy ra độc lập.
20. **Retry write không có idempotency.** Có thể tạo duplicate hoặc ghi đè sau timeout.
21. **Coi cancel là rollback.** Server có thể đã commit.
22. **Coi write ACK là mọi replica/search projection đã visible.** Consistency boundary khác nhau.
23. **Chia nhỏ event của một aggregate sang nhiều partitions không có sequencer.** Mất thứ tự và khó phục hồi.
24. **Gọi `allOf` rồi tưởng kết quả future được tự trả theo thứ tự.** Cần giữ list positions.
25. **Chỉ kiểm tra happy path.** Race/timeout/cancellation mới bộc lộ sai lệch.
26. **Trộn reactive và imperative transactions rồi hứa chung một scope.** Framework/driver có thể không cùng context.

## 27. Bài tập thực hành

**Bối cảnh:** Một dịch vụ Java lưu Product trong MongoDB, Redis cache, Cassandra activity feed và Neo4j quan hệ nhóm sản phẩm. API nhận danh sách 50 product IDs, đồng thời một consumer nhận các sự kiện thay đổi Product. Yêu cầu: API giữ thứ tự kết quả; consumer không được ghi ngược phiên bản sản phẩm khi events đến muộn.

### Bài tập A — So sánh ba toán tử

Cho:

```text
Input: A (200ms), B (20ms), C (70ms)
```

Dự đoán thứ tự và thời điểm:

- `flatMap(work, 3)`.
- `flatMapSequential(work, 3)`.
- `concatMap(work)`.

Giải thích toán tử nào subscribe nhiều work cùng lúc, toán tử nào làm B bị chặn bởi A và tại sao **không** dùng flatMapSequential để bảo vệ ba writes phụ thuộc nhau.

### Bài tập B — API ordered batch read

Cài đặt:

```java
Mono<List<ProductLookupOutcome>> findInRequestOrder(
    List<String> productIds, AuthenticatedPrincipal principal
);
```

Yêu cầu:

1. Giới hạn batch size tối đa 100.
2. Dùng reactive repository, không `block()`.
3. Có tối đa 16 lookups in-flight per batch.
4. Trả **đúng một outcome/ID đầu vào** kể cả NOT_FOUND/timeout.
5. Không trả Product tenant khác; có tenant/authorization check.
6. Giữ thứ tự của những ID trùng, không tự `distinct()`.
7. Test bằng virtual time và publisher điều khiển được.

### Bài tập C — Same-key writes và version guard

Consumer nhận events:

```text
Product SKU-7: V8, V9, V10
Product SKU-8: V3, V4
```

Thiết kế xử lý theo Product ID:

- Thực hiện song song hai products nhưng giữ thứ tự mỗi product.
- Nếu V9 đến sau V10 do retry/rebalance, không ghi đè V10.
- Dùng conditional version update của MongoDB hoặc cơ chế đúng store.
- Phân biệt duplicate event, stale version và data conflict.
- Bảo vệ khi consumer A/B thuộc hai JVM instances.

### Bài tập D — Reactor vs CompletableFuture

Cùng bài toán 10 HTTP/db lookups, viết hai phiên bản:

- Reactor `flatMapSequential` với concurrency 4.
- `CompletableFuture.supplyAsync` dùng thread pool 4 và giữ list futures theo input.

So sánh throughput, memory, chặn thread, lỗi một task, cancellation và thời điểm response được gửi. Chỉ ra vì sao `CompletableFuture.allOf(...).join()` trong event loop không phù hợp với WebFlux.

### Bài tập E — Streaming result theo thứ tự hoàn thành

Thiết kế SSE feed để client nhận kết quả nào xong trước thì hiển thị trước. Mỗi event phải có `requestIndex`, `requestedId`, trạng thái và correlation ID. Giải thích vì sao lựa chọn này có thể giảm cảm nhận latency nhưng không được cho client ghép theo vị trí arrival.

### Bài tập F — Concurrency/load test

Chạy 100 requests, mỗi request đọc 50 IDs, với 1% IDs chậm 2 giây. So sánh:

```text
flatMap      concurrency=8
flatMapSeq   concurrency=8
concatMap
flatMapSeq   concurrency=32
```

Đo p50/p95/p99, inflight, buffer, driver pool wait, timeouts, memory, số queries/s. Nêu vì sao concurrency=32 có thể tệ hơn 8 trên DB đang throttling.

### Bài tập G — Fault injection và recovery

Mô phỏng:

1. MongoDB update V8 đã commit nhưng response mất.
2. Consumer retry V8 sau khi V9 đã commit.
3. Java client cancel batch giữa chừng.
4. Redis projection update đến muộn.
5. Một event thiếu sequence number.

Đề xuất operation ledger/version gate/outbox/reconciliation, quy tắc ACK queue và metrics để không báo trạng thái sai.

**Tiêu chí chấm:** Bài làm phải nêu rõ **thứ tự đang bảo vệ**, dùng toán tử Reactor đúng ý nghĩa, không mất item khi async lookup trả empty/error, không nhầm ordered response với write ordering, và có kiểm thử concurrent writes/idempotency trên database thực.

## 28. Checklist trước khi đưa xử lý song song có thứ tự vào production

- [ ] Đã định nghĩa input order/semantic version order/output order/commit order và đâu là invariant.
- [ ] Nguồn upstream có thứ tự rõ (sort/sequence/partition), không chỉ dựa vào “tự nhiên”.
- [ ] Chỉ dùng `flatMap` khi out-of-order emission được phép hoặc có correlation key.
- [ ] Dùng `flatMapSequential` cho parallel read + ordered output, không nhầm với serial writes.
- [ ] Dùng `concatMap` hoặc per-key serialization khi cần phụ thuộc giữa các operations.
- [ ] Nếu dùng `groupBy`, kiểm soát key cardinality và concurrency, tránh group bị bỏ không consume.
- [ ] Có chiến lược phân vùng/single owner/version guard cho nhiều JVM instances.
- [ ] Mọi output có `requestIndex`/ID nếu client có thể ghép nhầm.
- [ ] Item không tìm thấy/lỗi có typed outcome, không bị silently drop làm lệch vị trí.
- [ ] Không `subscribe()` lồng trong service, không `block()` trên event-loop.
- [ ] Reactive drivers và transaction management dùng đúng resource/context.
- [ ] Writes có version/CAS/idempotency theo aggregate khi có race hoặc retry.
- [ ] Không dùng việc sắp ACK để khẳng định database commit đúng thứ tự.
- [ ] Không coi client timeout/cancel là rollback; có unknown-outcome reconciliation.
- [ ] Có retry budget, backoff+jitter, error classification và cancellation policy.
- [ ] Có per-item + overall timeout, max batch size và giới hạn memory/buffers.
- [ ] Có giới hạn concurrency/prefetch gắn với driver pool và DB throughput.
- [ ] Không dùng `collectSortedList`/`collectList` trên stream unbounded.
- [ ] Query NoSQL có sort/tie-breaker khi API yêu cầu thứ tự ổn định.
- [ ] Read-your-writes/replica consistency được cấu hình theo store, không suy từ operator.
- [ ] Đã phân biệt output ordering với multi-store transaction/CDC projection visibility.
- [ ] Có test StepVerifier virtual time và controlled completions, không flaky sleep.
- [ ] Có integration test 2 writers, stale event, duplicate, timeout after commit và failover.
- [ ] Đo p95/p99 I/O, emit lag, head-of-line, queue depth, pool wait và memory.
- [ ] Không hi sinh tenant/ACL vì muốn lấy kết quả nhanh, không log dữ liệu nhạy cảm.
- [ ] Khi throughput/latency xung đột với thứ tự tổng thể, product/API contract nêu rõ trade-off.

**Tiêu chí hoàn thành:** Với câu hỏi “Tôi chạy 20 truy vấn NoSQL song song nhưng vẫn muốn kết quả đúng thứ tự”, bạn phải xác định **(1)** thứ tự của upstream có ý nghĩa gì, **(2)** chọn `flatMapSequential`, `concatMap` hay `flatMap` và vì sao, **(3)** xử lý phần tử chậm/lỗi/không tồn tại mà không lệch vị trí, **(4)** tại sao ordered result không chứng minh các writes commit theo thứ tự, và **(5)** dùng per-key serialization, version/CAS, idempotency cùng kiểm thử nào để bảo vệ invariant xuyên nhiều Java instances và NoSQL stores. Nắm được năm điểm này giúp ứng dụng Java vừa xử lý bất đồng bộ hiệu quả vừa **không đánh đổi tính đúng đắn lấy tốc độ hoàn thành**.

