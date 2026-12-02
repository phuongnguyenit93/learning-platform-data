# Thời điểm lời gọi thực sự được thực thi và nguy cơ đăng ký xử lý nhiều lần

## 1. Một lệnh ghi nhưng hai lần tác động: chuyện gì đã xảy ra?

Giả sử Java Order Service nhận sự kiện `OrderPaid` và lưu một dòng timeline vào MongoDB bằng một API reactive. Lập trình viên muốn log kết quả nên tự gọi `subscribe()`, sau đó trả chính `Mono` đó cho Spring WebFlux:

~~~java
// PHẢN VÍ DỤ: không dùng trong một handler ghi thực tế.
Mono<OrderEvent> write = reactiveMongoTemplate.insert(event);
write.subscribe(saved -> log.info("Inserted {}", saved.getEventId()));
return write;
~~~

Nếu nguồn `write` là **cold publisher**, lời gọi `subscribe()` trong handler tạo **một subscription**; khi WebFlux xử lý response, framework tạo **subscription khác**. Vì mỗi subscription có thể khởi chạy một thao tác insert mới, ứng dụng có thể cố ghi **hai lần** dù mã nguồn chỉ thấy một lời gọi `insert(event)`.

Nếu có unique constraint trên `eventId`, một lần ghi có thể thành công và lần còn lại nhận duplicate-key error. Nếu không có identity ổn định, có thể phát sinh hai bản ghi. Nếu thay lệnh insert bằng tăng counter Redis, cả hai subscriptions có thể **tăng số đếm hai lần** mà không phát hiện bằng duplicate key.

**Vấn đề không phải “Reactor tự lỗi”**, mà là hợp đồng thực thi của pipeline: *khi nào tạo mô tả công việc, khi nào đăng ký một người tiêu thụ, và mỗi lần đăng ký có kích hoạt lại I/O hay không?*

Bài thuộc chương **Bất đồng bộ và phản ứng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách ứng dụng Java truy cập NoSQL theo mô hình document, key–value, wide-column và graph, thực hành MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá driver, truy vấn, nhất quán, giao dịch, mở rộng và xử lý lỗi. Ở đây trọng tâm là **thời điểm thực thi và số lần thực thi** khi dùng `Mono`, `Flux`, `CompletionStage` hoặc reactive driver; không coi reactive là sự đảm bảo giao dịch hay exactly-once.

**Sau bài học, bạn có thể:**

- Phân biệt **assembly**, **subscription**, **request/demand**, **I/O**, **emission** và **terminal signal**.
- Nhận diện **cold/hot source**, cùng sự khác nhau giữa Java `CompletableFuture` và Reactor `Mono.defer`.
- Giải thích vì sao **mỗi subscription có thể tạo một DB operation** và tại sao `retry`/`repeat` cũng có thể chạy lại.
- Tránh `subscribe()`, `block()`, `toFuture()` hoặc logging/metrics đặt sai vị trí trong WebFlux service.
- Thiết kế reactive access tới MongoDB, Redis, Neo4j và cầu nối Cassandra async đúng lifecycle.
- Bảo vệ các tác vụ ghi bằng **stable identity, conditional write, idempotency, transaction và outbox**.
- Viết test với StepVerifier/virtual time để đo chính xác số subscriptions, I/O attempts và hậu quả khi cancel/retry.

## 2. “Gọi một method” có thể mang nhiều nghĩa

Xét các bước sau:

~~~mermaid
sequenceDiagram
    participant H as HTTP Handler
    participant P as Publisher Pipeline
    participant S as Subscriber / WebFlux
    participant D as NoSQL Driver
    H->>P: Assembly: tạo Mono/Flux
    Note over P: Thường chưa I/O với cold source
    H-->>S: Return Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(Subscription)
    S->>P: request(n)
    P->>D: Thực hiện DB operation theo nguồn/driver
    D-->>P: Kết quả hoặc lỗi
    P-->>S: onNext(value) nếu có
    P-->>S: onComplete / onError
~~~

Đây là **mô hình điển hình** với cold source. Thời điểm gửi packet thực tế có thể phụ thuộc driver và demand: một số publisher bắt đầu việc khi subscribe, số khác đợi `request(n)`; một số nguồn **eager/hot** có thể bắt đầu trước khi có subscriber. Không suy thứ tự chính xác từ chữ `Mono` hoặc `Flux` một mình.

### 2.1. Sáu khái niệm cần tách bạch

| Giai đoạn/khái niệm | Điều đang xảy ra | Ngộ nhận phổ biến |
|---|---|---|
| **Assembly** | Tạo/ghép các operator: `map`, `flatMap`, `then`, `retry` | “Đã thực thi DB query” |
| **Subscription** | Một subscriber gắn vào publisher, tạo một chuỗi xử lý | “Chỉ có một subscription trên mỗi publisher object” |
| **Demand/request(n)** | Subscriber yêu cầu số lượng signal/data | “Lúc gọi subscribe là chắc chắn đã lấy mọi hàng” |
| **I/O** | Driver gửi request/thực hiện DB operation | “Mọi nguồn reactive đều bắt đầu I/O cùng thời điểm” |
| **Emission** | Phát `onNext` và terminal `onComplete`/`onError` | “Mono<Void> không phát value nên không làm gì” |
| **Cancellation** | Downstream báo không còn cần nhận signal | “Database chắc chắn rollback hoặc lệnh chưa được áp dụng” |

### 2.2. Mono và Flux không tự chứa transaction

`Mono<T>` biểu diễn 0–1 giá trị; `Flux<T>` biểu diễn 0–N giá trị. Chúng là **abstraction của luồng tín hiệu**, không phải kiểu dữ liệu chứng minh server đã commit hay có exactly-once behavior. `Mono<Void>` có thể thực hiện một lệnh xóa hoặc ghi rồi **chỉ phát onComplete**, nên không được bỏ subscription vì thấy “không có giá trị”.

### 2.3. Java method chạy rồi vẫn có thể trả pipeline chưa chạy

~~~java
Mono<String> operation() {
    System.out.println("Method called"); // Chạy ngay khi gọi method.
    return Mono.fromSupplier(() -> {
        System.out.println("Supplier invoked"); // Theo từng subscription.
        return "done";
    });
}
~~~

Khi gọi `Mono<String> p = operation();`, dòng `Method called` xuất hiện **ngay**. Nếu subscribe hai lần thì `Supplier invoked` thường in **hai lần**. Do đó câu “reactive không chạy trước subscribe” chỉ chính xác cho **phần công việc được defer đúng cách trong cold publisher**, không đúng với mọi code đã thực thi lúc assembly.

## 3. Cold publisher: mỗi subscription là một lần thực thi nguồn

Một **cold publisher** tạo chuỗi dữ liệu/công việc **riêng cho mỗi subscriber**. Cùng một đối tượng `Mono` được subscribe hai lần vẫn có thể gọi supplier/driver hai lần.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger attempts = new AtomicInteger();
Mono<Integer> cold = Mono.fromSupplier(attempts::incrementAndGet);

cold.subscribe(v -> System.out.println("First = " + v));
cold.subscribe(v -> System.out.println("Second = " + v));

System.out.println("attempts = " + attempts.get());
// First = 1
// Second = 2
// attempts = 2
~~~

Trong ví dụ đồng bộ trên, `Mono.fromSupplier` gọi supplier mỗi lần có subscription và demand. Đây **không phải Java memoization**.

### 3.1. Cold không có nghĩa luôn “nhanh” hoặc “không tốn tài nguyên”

Nếu supplier thực hiện blocking I/O, mỗi subscription có thể block thread. Nếu gọi driver reactive, mỗi subscription có thể tạo một DB operation, connection/session activity hoặc server cursor. Sự “lười thực thi” chỉ thay đổi **thời điểm**, không làm chi phí biến mất.

### 3.2. Cold read thường phù hợp; cold write cần thận trọng

`findById` được gọi hai lần có thể tạo hai DB reads và quan sát hai states khác nhau. Với một số use case đây là điều bình thường. Nhưng `insert`, `INCR`, `CREATE relationship`, publish message hoặc gửi email **không được mặc định an toàn khi thực hiện lại**.

### 3.3. Lập trình viên không sở hữu subscriber duy nhất trong ứng dụng framework

Trong Spring WebFlux, khi controller trả một `Mono<ResponseEntity<?>>` hoặc `Flux<T>`, tầng framework **tiêu thụ publisher để tạo HTTP response**. Bạn thường **không cần tự subscribe**. Một `subscribe()` do service tự gọi tạo ra **một đường thực thi riêng** không được framework quản lý giống pipeline được return.

## 4. Hot publisher, giá trị eager và chia sẻ kết quả

Một **hot source** có thể phát dữ liệu mà không đợi subscriber, hoặc chia sẻ một nguồn giữa subscribers. Hai subscribers có thể nhận một phần khác nhau, hoặc cùng được replay một giá trị đã phát; điều này phụ thuộc loại source/operator.

~~~java
import reactor.core.publisher.Mono;

String captured = expensiveValue();
Mono<String> eagerValue = Mono.just(captured);

eagerValue.subscribe(System.out::println);
eagerValue.subscribe(System.out::println);
~~~

Lời gọi `expensiveValue()` chạy **trước khi `Mono.just` được tạo**, vì Java phải đánh giá argument. `Mono.just` chỉ giữ/replay **giá trị đã có**, không chạy lại `expensiveValue()` theo mỗi subscriber.

**Đối chiếu:**

~~~java
Mono<String> lazyValue = Mono.fromSupplier(
    () -> expensiveValue()
);
~~~

Giờ `expensiveValue()` được gọi **mỗi lần subscribe**, không phải lúc assembly. Nếu `expensiveValue()` có side effect, cách thứ hai **không đảm bảo chỉ gọi đúng một lần**. Nó chỉ defer side effect tới thời điểm subscription.

### 4.1. Hot/cold không hoàn toàn là nhãn cố định của một kiểu

Không nói “mọi Mono cold” hoặc “mọi Flux hot”. `Mono.just` eager capture, `Mono.defer` cold factory, `Mono.cache` memoize signals, `Flux.share` multicast trong lifecycle của nó, `Sinks.Many` có thể được feed từ producer độc lập. Hành vi phải được suy từ **source/operator** và lifecycle, không suy từ return type.

## 5. Các operator tạo nguồn: biết thời điểm nào chạy

| Mẫu Reactor | Thời điểm code người dùng chạy | Đặc tính lặp |
|---|---|---|
| `Mono.just(run())` | `run()` chạy ngay khi xây Mono | Subscribe nhiều lần replay giá trị |
| `Mono.fromSupplier(() -> run())` | Chạy khi subscribe/demand | Mỗi subscription gọi lại |
| `Mono.fromCallable(() -> run())` | Chạy khi subscribe/demand; có thể ném checked exception | Mỗi subscription gọi lại |
| `Mono.fromRunnable(() -> action())` | Runnable chạy theo subscription, phát complete rỗng | Mỗi subscription gọi lại |
| `Mono.defer(() -> createMono())` | Tạo một source Mono mới theo subscription | Mỗi subscription tạo lại |
| `Mono.deferContextual(ctx -> ...)` | Tạo source theo Context của subscription | Mỗi subscription có context riêng |
| `Mono.fromFuture(existingFuture)` | Future có thể **đã chạy** trước khi bọc | Không restart Future bằng subscribe |
| `Mono.fromFuture(() -> startFuture())` | Future được **tạo theo subscription** | Mỗi subscription có thể gọi dịch vụ lại |
| `Mono.cache()` | Subscribe đầu kích hoạt source rồi cache signal | Subsequent subscribers thường không resubscribe source |
| `Flux.share()` | Multicast nguồn đang hoạt động | Behavior khi subscribers đến/mất tùy lifecycle |

**Lưu ý:** `retry`/`repeat`, `cache` và pooling là các operator ảnh hưởng nguồn/đăng ký; đây không phải chính sách database transaction.

### 5.1. defer giúp đúng thời điểm, không giúp exactly-once

~~~java
Mono<String> operation = Mono.defer(() -> {
    System.out.println("Construct DB operation now");
    return Mono.just("ok");
});

operation.subscribe();
operation.subscribe();
// Construct DB operation now -> hai lần.
~~~

`defer` rất hữu ích khi mỗi subscriber cần transaction, context hoặc resource **riêng**, nhưng nó **không chống subscription lặp**. Nếu “operation” là charge tiền, tạo event hoặc counter increment thì vẫn cần idempotency ở tầng nghiệp vụ.

## 6. Đừng nhầm assembly callback với subscription callback

~~~java
Mono<String> source = Mono.fromSupplier(() -> "value");

System.out.println("Assembly begins");
Mono<String> pipeline = source
    .map(String::toUpperCase)
    .doOnSubscribe(s -> System.out.println("Subscribed"))
    .doOnNext(v -> System.out.println("Received " + v))
    .doFinally(signal -> System.out.println("Finally " + signal));

System.out.println("Assembly ends");
// Tới đây chưa có "Subscribed", "Received", "Finally".
pipeline.subscribe();
~~~

Với cold pipeline, các callbacks `doOnSubscribe`, `doOnNext` và `doFinally` gắn với lifecycle một subscription. `doOnSubscribe` có thể chạy trước khi DB thực hiện xong; nó **không phải thông báo ghi thành công**. `doOnNext` là value emission, không thay cho xác nhận commit nếu protocol còn có cleanup/transaction work phải hoàn tất. `doFinally` thấy cả cancel, complete và error — nó phục vụ cleanup/metrics, không tự rollback DB.

### 6.1. doOnSuccess và Mono.empty()

`Mono.doOnSuccess` có thể được gọi với **null** khi Mono hoàn thành rỗng. Không dùng `doOnSuccess(value -> value.getId())` mà không kiểm tra null khi pipeline có thể trả empty; và đừng gán “Mono hoàn thành rỗng” thành “không có hoạt động DB”.

### 6.2. Context và ThreadLocal

Reactor `Context` được gắn **theo subscription**, không tự động giống Java `ThreadLocal` trên toàn luồng xử lý bất đồng bộ. Nếu tenant/trace/correlation ID được lấy từ ThreadLocal lúc assembly hoặc trong callback chạy trên thread khác, có thể xảy ra mất hoặc nhầm context.

~~~java
import reactor.core.publisher.Mono;

Mono<String> forTenant = Mono.deferContextual(ctx -> {
    String tenantId = ctx.get("tenantId");
    return Mono.just("tenant=" + tenantId);
});

Mono<String> requestScoped = forTenant
    .contextWrite(c -> c.put("tenantId", "T-01"));
~~~

Trong production, **tenantId phải được xác định từ principal/authorization server-side** và đưa vào context bởi boundary tin cậy. `deferContextual` chỉ đọc context đúng subscription; nó không tự cấp quyền cho tenant hoặc giải quyết correlation xuyên message broker.

## 7. CompletableFuture khác Mono lạnh: công việc có thể đã chạy

Một số Java drivers cung cấp API bất đồng bộ dạng `CompletionStage<T>` hoặc `CompletableFuture<T>`. Nhiều phương thức `executeAsync(...)` **bắt đầu lên lịch/gửi I/O ngay khi được gọi**, sau đó trả một đối tượng future đại diện cho kết quả. Việc **bọc future vào Mono** không làm lời gọi đã phát trở nên lazy.

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

CompletableFuture<String> started =
    CompletableFuture.supplyAsync(() -> {
        System.out.println("Work is already scheduled");
        return "stored";
    });

Mono<String> observable = Mono.fromFuture(started);
// Tới đây work có thể đã bắt đầu hoặc hoàn tất, dù chưa subscribe.
~~~

`Mono.fromFuture(started)` chỉ theo dõi **future đã tồn tại**. Khi hai người subscribe vào Mono này, cả hai quan sát **cùng một future**, không tạo lại supplier/future. Điều này khác hẳn `Mono.defer(() -> Mono.fromFuture(startNewFuture()))`.

### 7.1. Cách tạo Future theo mỗi subscription

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

final class AsyncWrites {
    CompletableFuture<String> sendAsync(String key) {
        // Ví dụ: gọi SDK async thật ở đây.
        return CompletableFuture.completedFuture("ok:" + key);
    }

    Mono<String> writeOnSubscribe(String key) {
        return Mono.fromFuture(() -> sendAsync(key));
    }
}
~~~

Với overload `Mono.fromFuture(Supplier<CompletableFuture<T>>)` trong Reactor hiện hành, supplier được gọi **mỗi khi subscribe**. `Mono.fromCompletionStage(Supplier<CompletionStage<T>>)` có mục đích tương tự với API không trả `CompletableFuture` trực tiếp.

### 7.2. So sánh retry trên Future đã tạo và Future supplier

~~~java
CompletableFuture<String> eagerFuture = asyncWrites.sendAsync("K-1");
Mono<String> eager = Mono.fromFuture(eagerFuture);

Mono<String> lazy = Mono.fromFuture(
    () -> asyncWrites.sendAsync("K-1")
);

Mono<String> retriedEager = eager.retry(2);
Mono<String> retriedLazy = lazy.retry(2);
~~~

Nếu future lỗi:

- `retriedEager` chỉ **resubscribe vào chính Future đã thất bại**; thường không gửi request mới. `retry(2)` ở đây không phải retry I/O thật.
- `retriedLazy` mỗi lần resubscribe có thể **gọi lại sendAsync**; nếu gửi write thì phải xét idempotency.

**Không chuyển máy móc từ callback/future sang Reactor rồi thêm `retry` mà chưa xác minh nguồn được tạo ở thời điểm nào.**

### 7.3. Bảng “đếm lời gọi thật”

| Đoạn code | Tạo Future/driver call | Hai subscriptions có thể tạo mấy calls? |
|---|---|---|
| `var f = client.executeAsync(); Mono.fromCompletionStage(f)` | Lúc gọi `executeAsync` | **Một** call/future đã tạo |
| `Mono.fromCompletionStage(() -> client.executeAsync())` | Theo subscription | **Hai** calls |
| `Mono.defer(() -> Mono.fromCompletionStage(client.executeAsync()))` | Theo subscription | **Hai** calls |
| `Mono.just(client.execute())` | Blocking `execute` ngay tại assembly | **Một** call, nhưng đã block |
| `Mono.fromCallable(() -> client.execute())` | Theo subscription | **Hai** calls, blocking nếu không chuyển scheduler |

Cách viết trong bảng là schematic; những phương thức `executeAsync/execute` cần parameters theo driver cụ thể. **Không tự động kết luận** `CompletionStage` nào cũng khởi chạy ngay khi được tạo, nhưng với SDK Java async thông thường, **lời gọi client** mới là thời điểm tạo operation, không phải thời điểm `Mono.fromFuture` subscribe.

## 8. Cassandra: executeAsync là async nhưng không phải reactive publisher lạnh

Với Apache Cassandra Java Driver 4.x:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(boundStatement);
~~~

Lời gọi `executeAsync` tạo **operation bất đồng bộ**; stage đại diện cho kết quả. Bọc nó sau đó bằng `Mono.fromCompletionStage(stage)` không làm DB call hoãn tới subscription.

### 8.1. Adapter lazy cho Cassandra

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import reactor.core.publisher.Mono;

final class CassandraReactiveAdapter {
    private final CqlSession session;

    CassandraReactiveAdapter(CqlSession session) {
        this.session = session;
    }

    Mono<AsyncResultSet> executeLazily(BoundStatement statement) {
        return Mono.fromCompletionStage(
            () -> session.executeAsync(statement)
        );
    }
}
~~~

**Hai subscriptions** vào kết quả `executeLazily(statement)` có thể gửi **hai requests**. Với `SELECT`, đó có thể chỉ là tốn thêm I/O; với `INSERT`, counter update, LWT hoặc lệnh có external effect, phải xác định tính idempotent và semantics ghi.

### 8.2. Một stage không phải kết quả nhiều trang

`AsyncResultSet.currentPage()` chỉ trả trang hiện tại. `fetchNextPage()` tạo thêm **lời gọi bất đồng bộ** khi được kích hoạt; không coi việc xây Mono bằng `executeAsync` là đã fetch toàn bộ rows. Khi viết `Flux` đọc nhiều trang, cần kiểm soát request demand, max pages, bytes, timeouts và concurrent fetches.

### 8.3. Cancellation không đồng nghĩa Cassandra transaction rollback

Cancel một `Mono` theo dõi `CompletionStage` có thể ngăn phát kết quả cho subscriber và trong một số tình huống cố hủy future. Điều đó **không chứng minh** Cassandra chưa xử lý lệnh. Một write timeout/cancel sau khi request đã tới server có thể thuộc nhóm **UNKNOWN_OUTCOME**; dùng eventId/version và reconciliation thay vì gửi lại increment mù.

### 8.4. Giới hạn concurrency vẫn cần thiết

`flatMap(..., 8)` giới hạn concurrent inner operations **trong một pipeline**, không tự giới hạn 1.000 HTTP requests chạy đồng thời trên nhiều instances. Cần global/per-tenant admission control, driver throttler, giới hạn paging và metrics pool stream IDs; tạo Future theo subscription không tự giải quyết overload.

## 9. MongoDB reactive: insert/save/find khác nhau khi subscribe lại

Với `ReactiveMongoTemplate` của Spring Data MongoDB, các thao tác reactive thông thường trả về `Mono`/`Flux` để **thực thi khi được subscribe**. Đó là **đường truy cập khác** với blocking `MongoTemplate`.

### 9.1. Một event được insert hai lần

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("order_events")
public class OrderEvent {
    @Id
    private String eventId;
    private String orderId;
    private String status;

    public OrderEvent() {}

    public String getEventId() { return eventId; }
    public void setEventId(String id) { eventId = id; }
    public String getOrderId() { return orderId; }
    public void setOrderId(String id) { orderId = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
~~~

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import reactor.core.publisher.Mono;

final class MongoEventWriter {
    private final ReactiveMongoTemplate template;

    MongoEventWriter(ReactiveMongoTemplate template) {
        this.template = template;
    }

    Mono<OrderEvent> insertEvent(OrderEvent event) {
        return template.insert(event);
    }
}
~~~

~~~java
Mono<OrderEvent> write = writer.insertEvent(event);
write.subscribe();  // Subscription #1: có thể insert.
write.subscribe();  // Subscription #2: có thể insert lần nữa.
~~~

Nếu `eventId` là ổn định và ánh xạ làm MongoDB `_id`, lần hai có thể nhận **duplicate-key error** sau lần đầu thành công; không có gì bảo đảm hai subscriptions được tuần tự hóa trừ khi code xếp thứ tự. Nếu dùng auto-generated ID hoặc mỗi attempt tự sinh ID, hai lần có thể tạo **hai events khác nhau**.

### 9.2. insert khác save

`insert` cố tạo document mới; `save` có thể thay/upsert document theo `_id` và mapping semantics. Dùng `save` để “khỏi duplicate error” **không tự làm command idempotent**: một snapshot cũ có thể ghi đè dữ liệu mới, field mapping có thể thay đổi và mất bản ghi khác khi thay cả document.

Với event replay, xác định ý định:

- **Append-only event:** ID ổn định, unique constraint, xử lý duplicate theo event payload.
- **Latest-state projection:** version guard/conditional update theo `sourceVersion`.
- **Counter/aggregate:** mỗi event ID cần dedup hoặc thao tác atomic có điều kiện, không đơn giản `save` snapshot cũ.

### 9.3. Reactive query cũng có thể chạy lại và đọc khác

~~~java
Mono<OrderEvent> find =
    template.findById("evt-42", OrderEvent.class);

// Hai subscriptions có thể tạo hai DB reads,
// không nhất thiết quan sát cùng một version của document.
~~~

Không giả định một `Mono<OrderEvent>` được lưu vào biến là “giá trị immutable đã fetch”. Nó thường là **mô tả phép đọc**; muốn chia sẻ một snapshot cho những consumer cần đúng cùng dữ liệu, phải chọn chia sẻ/cache có lifetime rõ.

## 10. Redis reactive: hai subscriptions có thể tăng counter hai lần

Với `ReactiveRedisTemplate`, các thao tác key–value thường trả `Mono`/`Flux`; mỗi subscription vào nguồn lạnh có thể thực hiện lại lệnh Redis.

~~~java
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import reactor.core.publisher.Mono;

final class RedisViewCounter {
    private final ReactiveRedisTemplate<String, String> redis;

    RedisViewCounter(ReactiveRedisTemplate<String, String> redis) {
        this.redis = redis;
    }

    Mono<Long> incrementViews(String key) {
        return redis.opsForValue().increment(key);
    }
}
~~~

~~~java
Mono<Long> increment = counters.incrementViews("views:product:BOOK-01");
increment.subscribe(v -> log.info("views={}", v));
increment.subscribe(v -> log.info("again={}", v));
// Hai subscriptions có thể gửi hai lệnh INCR riêng.
~~~

`INCR` là nguyên tử ở Redis **cho một lần thực thi**, nhưng không idempotent khi cùng business event bị xử lý hai lần. Atomicity **không đồng nghĩa exactly-once**.

### 10.1. Redis SET NX và idempotency cần thiết kế atomic

Nếu dùng `SET NX` một receipt key trước khi `INCR`:

~~~text
SET processed:eventId 1 NX
INCR views:product:BOOK-01
~~~

Hai lệnh **rời nhau** có cửa sổ crash: receipt đã được ghi nhưng counter chưa tăng; hoặc một logic ngược có thể tăng rồi chưa ghi receipt. Nếu cần cả “đánh dấu đã xử lý” và “tăng một lần” trong Redis, có thể dùng **Lua script/transaction** nguyên tử trong đúng Redis keyspace/cluster slot mà thiết kế hỗ trợ, đồng thời xem TTL/retention của receipt.

Khi Redis chỉ là cache/read model, giải pháp an toàn hơn có thể tính counter từ event ledger nguồn hoặc aggregate có version, rồi cập nhật cache idempotent.

### 10.2. Redis Pub/Sub là hot stream có ngữ nghĩa khác

Một `Flux` đến từ Redis Pub/Sub có thể biểu diễn những thông điệp **đang xuất hiện từ lúc đăng ký**, không phải phép đọc lại toàn bộ lịch sử. Hai subscribers không nhất thiết nhận các messages cũ giống nhau; dùng shared `Flux`/container nếu cần chia sẻ connection/subscription. **Không dùng Pub/Sub như event log bền để đảm bảo replay**, trừ khi có cơ chế lưu bền khác như Streams/broker theo contract.

## 11. WebFlux: framework subscribe, service trả pipeline

Đối với một controller dạng:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
final class OrderController {
    private final OrderReadService service;

    OrderController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/orders/{id}")
    Mono<ResponseEntity<OrderSummary>> get(@PathVariable String id) {
        return service.find(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

Trong WebFlux, **return publisher** cho framework để nó gắn subscription và tạo HTTP response. `OrderReadService`/`OrderSummary` là domain interfaces/types ở service, không phải imports từ SDK. Không gọi `service.find(id).subscribe()` trong controller rồi lại trả `service.find(id)`; đó sẽ là hai reads độc lập.

### 11.1. Reactive handler không làm mọi code bên trong non-blocking

~~~java
// PHẢN VÍ DỤ: blocking MongoTemplate trên event-loop
Mono<OrderSummary> get(String id) {
    OrderSummary result = blockingRepository.find(id);
    return Mono.just(result);
}
~~~

Blocking I/O đã xảy ra **trước** khi `Mono.just` được tạo. Nếu phải tích hợp blocking dependency:

~~~java
Mono<OrderSummary> get(String id) {
    return Mono.fromCallable(() -> blockingRepository.find(id))
        .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
}
~~~

Đây là giải pháp cô lập tạm thời cho **blocking dependency**, không biến blocking driver thành reactive database driver, không cung cấp backpressure tới DB và vẫn cần giới hạn concurrency/timeout. Với MongoDB/Redis có reactive driver thực, ưu tiên dùng adapter không blocking trên critical path.

### 11.2. Không tự subscribe để “làm chắc chắn write đã chạy”

~~~java
// PHẢN VÍ DỤ:
Mono<OrderReceipt> submit(OrderCommand command) {
    commandService.execute(command).subscribe(); // side effect bị tách.
    return commandService.execute(command);      // chạy thêm lần nữa.
}
~~~

Nếu cần ghi trước khi trả response, chỉ **return một pipeline** kết thúc sau khi write/transaction hoàn thành:

~~~java
Mono<OrderReceipt> submit(OrderCommand command) {
    return commandService.execute(command);
}
~~~

Không để ngoại lệ của đường subscribe đầu bị log rồi bỏ qua trong khi HTTP response đến từ subscription thứ hai với kết quả khác.

## 12. Neo4j reactive: session có lifecycle, không phải một field giữ mãi

Neo4j Java Driver có các API reactive cho truy vấn và transaction. Một truy vấn có thể được **đăng ký để chạy** và trả `Publisher`; publisher là mô tả công việc, không có nghĩa query đã chạy tới kết thúc. Khi Neo4j session được tạo **ngoài** reactive pipeline rồi không có subscriber, session có thể giữ tài nguyên không cần thiết.

### 12.1. Phản ví dụ: tạo session trước khi có nhu cầu

~~~java
// PHẢN VÍ DỤ về lifecycle:
ReactiveSession rxSession =
    driver.session(ReactiveSession.class);

Mono<ReactiveResult> result =
    Mono.fromDirect(rxSession.run("RETURN 1 AS n"));

// Không có subscriber nào, nhưng session đã được tạo.
// Không có cleanup chain chắc chắn gắn với completion/cancel.
~~~

Ở đây `ReactiveSession`/`ReactiveResult` là các API của Neo4j Java Driver reactive-streams variant. Những phiên bản driver mới cũng có các kiểu `java.util.concurrent.Flow.Publisher`; **phải dùng adapter và namespace tương thích với phiên bản thực tế**, không ép `Flow.Publisher` trực tiếp vào Reactor khi không tương thích.

### 12.2. Mẫu usingWhen gắn session với subscription

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import org.neo4j.driver.Record;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveNeo4jReader {
    private final Driver driver;

    ReactiveNeo4jReader(Driver driver) {
        this.driver = driver;
    }

    Flux<Record> findCustomer(String tenantId, String customerId) {
        return Flux.usingWhen(
            Mono.fromSupplier(() -> driver.session(
                ReactiveSession.class,
                SessionConfig.forDatabase("neo4j")
            )),
            rxSession -> Flux.from(
                rxSession.executeRead(tx ->
                    Mono.fromDirect(tx.run("""
                        MATCH (c:Customer {
                            tenantId: $tenantId,
                            customerId: $customerId
                        })
                        RETURN c.customerId AS id
                        """, Map.of(
                            "tenantId", tenantId,
                            "customerId", customerId
                        )))
                        .flatMapMany(ReactiveResult::records)
                )
            ),
            ReactiveSession::close
        );
    }
}
~~~

**Giải thích:**

- `Mono.fromSupplier` tạo session **khi có subscription**, thay vì tạo ngay khi service method được gọi.
- `Flux.usingWhen` quản lý session trong resource lifecycle và chạy cleanup khi pipeline kết thúc/cancel.
- `executeRead` là **managed read transaction** của Neo4j; kết quả cuối phải được tiêu thụ đúng và transaction đóng.
- Một lần subscribe có session riêng; hai subscriptions có thể tạo hai sessions/queries. Điều này **đúng cho đọc** khi caller muốn hai reads; có thể là lỗi nếu cùng logic được dùng để `CREATE` hai lần.
- `ReactiveResult::records` được tiêu thụ **trong phạm vi transaction**, không trả `ReactiveResult` sống vượt transaction.

Ví dụ là khung sử dụng Reactor với **reactive-streams API** mà hướng dẫn Neo4j hiện hành mô tả. Khi dùng dòng driver `Flow.Publisher` mới, cần chọn module/adapter tương ứng và kiểm tra chữ ký `ReactiveSession` trước khi copy.

### 12.3. Không share Session giữa các subscribers độc lập

Một `ReactiveSession` không phải tài nguyên để nhiều transactions concurrent tùy ý dùng chung. Nếu có hai subscribers vào cùng publisher query nhưng session được tạo ngoài pipeline, có thể gặp sử dụng đồng thời sai, session đóng sớm hoặc pool leak. Hãy đảm bảo **mỗi đơn vị làm việc có resource scope riêng**, transaction ngắn và bounded concurrency.

### 12.4. Retry của managed transaction còn tạo một tầng lặp nữa

Neo4j managed transaction có thể tự retry callback trên lỗi transient. Nếu ngoài đó còn `retryWhen` ở Reactor, tổng số attempts có thể lớn hơn dự kiến. **Không đặt external side effect** như gửi email, charge tiền, ghi Redis counter trong callback có thể thực thi lại. Bookmark/causal consistency cũng **không ngăn business command bị áp dụng hai lần**.

## 13. Operator chain có thể giấu nhiều subscriptions

Không chỉ `subscribe()` tường minh gây lặp. `retry`, `repeat`, một số phép kết hợp hoặc nhiều lời gọi test cũng có thể tạo thêm subscriptions.

### 13.1. zip với cùng cold source hai lần

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger calls = new AtomicInteger();
Mono<Integer> read = Mono.fromSupplier(calls::incrementAndGet);

Mono<reactor.util.function.Tuple2<Integer, Integer>> both =
    Mono.zip(read, read);

both.subscribe(tuple -> System.out.println(tuple));
// Đây là hai subscriptions vào cùng cold source.
// calls có thể bằng 2.
~~~

Nếu `read` là một lệnh `incrementViews` thay vì supplier demo, `Mono.zip(increment, increment)` có thể tạo **hai lần tăng counter**. Nếu muốn đọc hai dữ liệu độc lập, tạo hai nguồn có ý nghĩa riêng; nếu muốn dùng **một giá trị** ở hai nơi, dùng `map` hoặc `flatMap` trên cùng emission, không zip cùng source.

### 13.2. Mono.when không phải “chỉ một lần”

~~~java
Mono<Void> write =
    reactiveMongoTemplate.insert(event).then();

Mono<Void> twice = Mono.when(write, write);
// Khi subscribe vào twice, cả hai branch có thể subscribe
// vào write: hai thao tác ghi, không phải “đợi một thao tác”.
~~~

`Mono.when` dùng khi cần đợi **nhiều nguồn độc lập** hoàn tất, không phải để hợp nhất **hai tham chiếu đến cùng command** và mong nó chạy một lần. Nếu một branch lỗi, những branch khác có thể đã khởi chạy/tác động; `when` không biến nhiều stores thành một distributed transaction.

### 13.3. toFuture và block cũng tạo subscription

~~~java
Mono<String> cold = Mono.fromSupplier(() -> "value");

String one = cold.block();                 // Một subscription.
String two = cold.block();                 // Subscription khác.
var future = cold.toFuture();              // Đăng ký để nhận kết quả.
~~~

Trong ứng dụng WebFlux, `block()` còn có thể khóa event-loop hoặc bị từ chối ở thread không cho blocking. Chỉ dùng trong tool/test/boundary được phép và có timeout rõ, không chèn vào reactive service để “chờ chắc kết quả”.

### 13.4. Logging không cần subscribe

**Sai:**

~~~java
Mono<OrderEvent> saved = template.insert(event);
saved.subscribe(v -> log.info("Saved {}", v.getEventId()));
return saved;
~~~

**Đúng khi chỉ cần log cùng pipeline:**

~~~java
return template.insert(event)
    .doOnNext(v -> log.info("Saved {}", v.getEventId()))
    .doOnError(e -> log.warn("Save failed", e));
~~~

`doOnNext` và `doOnError` quan sát **pipeline đang được tiêu thụ**, không tạo subscription phụ. Tuy nhiên **nếu chính pipeline ấy bị subscribe nhiều lần**, log và I/O vẫn lặp; `doOnNext` không phải cơ chế exactly-once hoặc audit bền.

## 14. retry, repeat và resubscription: biết rõ khi nào command chạy lại

### 14.1. retry chỉ chạy khi source phát onError

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderEvent> saved = Mono.defer(
    () -> reactiveMongoTemplate.insert(event)
);

Mono<OrderEvent> bounded = saved.retryWhen(
    Retry.backoff(2, Duration.ofMillis(100))
        .maxBackoff(Duration.ofSeconds(1))
        .filter(this::isTransientInfrastructureFailure)
);
~~~

`isTransientInfrastructureFailure` là **phương thức của adapter** do ứng dụng tự viết, không phải built-in Reactor API. Ví dụ minh họa tối đa **2 lần retry sau attempt đầu** khi xảy ra lỗi được coi là tạm thời; phải có overall request deadline và giới hạn SDK-level retries.

**Không đánh dấu mọi lỗi là transient:**

- Duplicate-key có thể là replay hoặc business conflict, cần tra ID/payload.
- Validation/authorization failures không tự hồi phục bằng retry.
- Timeout sau khi gửi write có thể là **unknown outcome**, không chứng minh “lần trước chưa ghi”.
- Redis `INCR` và Cassandra counter update không an toàn khi retry mù.

### 14.2. repeat chạy khi nguồn hoàn tất thành công

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger count = new AtomicInteger();
Mono<Integer> once = Mono.fromSupplier(count::incrementAndGet);

once.repeat(1).collectList()
    .subscribe(System.out::println); // Có thể in [1, 2].
~~~

`repeat(1)` tạo **thêm một subscription sau khi nguồn hoàn thành**, tổng cộng **hai attempts** (ở ví dụ không lỗi). Nếu `once` là write, `repeat` nhân side effect ngay cả khi lần đầu thành công. `repeat()` vô hạn chỉ hợp lý cho vòng lặp có điều kiện/dừng rõ, không dùng với write command không idempotent.

### 14.3. Retry sau timeout còn nguy hiểm hơn retry sau lỗi trước gửi

~~~mermaid
sequenceDiagram
    participant C as Reactor subscriber
    participant D as NoSQL server
    C->>D: WRITE eventId=evt-42
    D->>D: Commit thành công
    D--xC: Mất ACK
    Note over C: timeout hoặc connection reset
    C->>D: retry cùng command
    Note over D: Có thể là lần ghi thứ hai
~~~

Nếu write là **MongoDB insert với stable `_id`**, lần retry có thể nhận duplicate-key sau lần commit đầu. Với `SET status=PAID` idempotent theo key/field, lặp có thể ít nguy hiểm hơn (vẫn phải xét version/order). Với `INCR` hoặc payment side effect, lặp có thể gây sai số/thiệt hại thật.

**Quy tắc:** retry read phù hợp với deadline/overload; retry write phải chứng minh idempotency hoặc có điều kiện và đối soát.

### 14.4. Retry tầng driver và tầng Reactor có thể nhân nhau

Nếu driver đã retry 3 attempts, Reactor lại `retry(2)`, tổng số lần gọi hoặc network attempts có thể lớn hơn dự kiến; không cộng một cách máy móc vì chính sách nội bộ khác nhau, nhưng phải đo cả **logical operation attempts** và **driver request attempts**. Retry storm có thể tăng tải đúng lúc Cassandra/Redis/MongoDB đang yếu.

## 15. Cancellation và timeout: ngừng nhận kết quả không có nghĩa ngừng DB write

Một người dùng đóng tab hoặc gateway hủy HTTP request. WebFlux có thể propagate cancellation tới publisher. Tuy nhiên:

- Cancel trước khi cold source được subscribe có thể ngăn **khởi tạo I/O**.
- Cancel trong lúc driver đang xử lý có thể chỉ dừng **đợi/nhận signal**; server có thể vẫn commit.
- `Mono.fromFuture` mặc định có cơ chế chuyển cancellation tới `CompletableFuture` tùy overload và kiểu future; điều đó không đảm bảo rollback lệnh đã gửi.
- Một số nguồn/resource có thể vẫn chạy sau khi downstream cancel, cần cleanup/timeout và quan sát đúng.
- Với `Mono.cache`, nguồn đã kích hoạt có semantics chia sẻ và cancellation khác cold publisher thuần.

### 15.1. Timeout là một signal của pipeline

~~~java
Mono<OrderReceipt> command = commandService.execute(cmd)
    .timeout(java.time.Duration.ofSeconds(2));
~~~

Nếu timeout xảy ra sau khi request write đã được gửi, subscriber nhận lỗi timeout nhưng backend **có thể đã áp dụng command**. Không trả HTTP “chắc chắn chưa ghi” khi không có cơ sở. Thiết kế API có thể dùng `commandId` trả trạng thái pending/unknown, cho client tra cứu `GET /commands/{commandId}` và đối soát.

### 15.2. Cleanup resource không thay thế compensation

`doFinally` và `usingWhen` giúp đóng session/connection, dừng tiêu thụ hoặc xử lý cleanup theo terminal signal. Chúng **không tự thực hiện rollback xuyên MongoDB, Redis, Cassandra, Neo4j**. Nếu nghiệp vụ cần compensation, phải thiết kế saga/workflow riêng với idempotency và điều kiện theo version.

### 15.3. Future cancellation và suppressCancel

Reactor hiện hành cung cấp overload `Mono.fromFuture(future, suppressCancel)` hoặc supplier tương ứng. `suppressCancel=true` ngăn Reactor propagate cancellation tới future; nó **không phải** một tùy chọn “bảo đảm commit”, cũng không ngăn client ngừng quan sát kết quả. Chỉ dùng khi hiểu rõ lifecycle và cần thao tác tiếp tục ngoài subscriber; với command bền, tốt hơn đưa nó vào **queue/outbox/workflow có giám sát** thay vì dựa vào future sống trong memory.

## 16. Reactive transaction: mỗi subscription có thể tạo một transaction mới

Spring hỗ trợ giao dịch reactive bằng `ReactiveTransactionManager` và `TransactionalOperator`, gắn transaction context với **Reactor Context/subscription**. Khác với imperative `ThreadLocal` transaction, một pipeline reactive có thể chuyển threads nhưng vẫn bảo toàn transaction context khi được kết hợp đúng.

### 16.1. Một transaction nguồn gồm thay đổi Order và outbox

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ReactiveOrderCommand {
    private final ReactiveMongoTemplate template;
    private final TransactionalOperator tx;

    ReactiveOrderCommand(
        ReactiveMongoTemplate template,
        TransactionalOperator tx
    ) {
        this.template = template;
        this.tx = tx;
    }

    Mono<Order> updateAndEnqueue(Order next, OutboxEvent event) {
        Mono<Order> operation = template.save(next)
            .flatMap(saved ->
                template.insert(event)
                    .thenReturn(saved)
            );

        return tx.transactional(operation);
    }
}
~~~

Đây là ví dụ **khung Java**: `Order`/`OutboxEvent` là application/persistence models, `TransactionalOperator` phải được cấu hình với `ReactiveMongoTransactionManager` và deployment MongoDB hỗ trợ transactions theo topology. Với versioning, `template.save(next)` cần được thay/bao bởi **conditional update** nếu có concurrent writers; transaction không tự khiến dữ liệu snapshot cũ trở nên đúng.

**Điểm chính:** một subscription thực thi một transaction scope cho chuỗi thao tác; subscription thứ hai vào **cùng Mono** có thể mở **transaction khác** và chạy lại `save` cùng `insert outbox`. Transaction atomic bảo vệ **một attempt**, không bảo vệ exactly-once **giữa attempts**.

### 16.2. Hai subscriptions có thể khiến outbox bị ghi trùng

Nếu `OutboxEvent` có eventId ổn định và unique key, attempt thứ hai có thể bị từ chối; nếu eventId được tạo ngẫu nhiên **mỗi lần subscription**, có thể xuất hiện hai events đại diện cho cùng command. Hãy sinh `commandId/eventId` tại **business request boundary** và giữ nguyên qua retries/consumer redelivery. Không tự dùng `UUID.randomUUID()` bên trong `Mono.defer` cho mỗi attempt của **một command duy nhất**.

### 16.3. Không ghép Redis/Neo4j vào MongoDB transaction rồi mong atomic

~~~java
// PHẢN VÍ DỤ: MongoDB transaction không rollback Redis.
return tx.transactional(
    template.save(order)
        .flatMap(saved ->
            redis.opsForValue().increment("orders:paid")
                .thenReturn(saved))
);
~~~

Redis increment có thể hoàn tất rồi MongoDB transaction rollback hoặc callback được retry. Đặt outbox trong MongoDB transaction và để downstream projectors cập nhật Redis/Cassandra/Neo4j bằng eventId/version và cơ chế retry độc lập.

## 17. Backpressure, concurrency và sự khác biệt với “một lần”

Reactive Streams có protocol `request(n)` để downstream thông báo mức demand. Đây là nền tảng của **backpressure**, nhưng không phải lời hứa rằng backend sẽ chỉ nhận đúng `n` network requests hoặc rằng lệnh ghi không bị gửi lại.

### 17.1. flatMap tạo nhiều subscriptions bên trong

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ParallelOrderReader {
    private final ReactiveOrderReader reader;

    ParallelOrderReader(ReactiveOrderReader reader) {
        this.reader = reader;
    }

    Flux<OrderSummary> readMany(List<String> orderIds) {
        return Flux.fromIterable(orderIds)
            .flatMap(reader::findById, 8);
    }
}
~~~

`ReactiveOrderReader.findById` là interface ứng dụng trả `Mono<OrderSummary>`. `flatMap(..., 8)` giới hạn **tối đa khoảng tám inner subscriptions đồng thời trong một subscription của pipeline**, tùy hành vi và prefetch. Nếu ứng dụng xử lý **100 HTTP requests cùng lúc**, mỗi request có thể phát tới tám DB operations — tổng số calls có thể lớn hơn tám rất nhiều.

### 17.2. Những operator có tác động khác nhau

| Operator | Đặc tính chính | Không tự bảo đảm |
|---|---|---|
| `flatMap(mapper, concurrency)` | Nhiều inner subscriptions song song, có giới hạn | Thứ tự output ban đầu, global DB limit |
| `concatMap(mapper)` | Xử lý inner sources lần lượt | Exactly-once khi có retry/HTTP replay |
| `flatMapSequential(mapper, concurrency)` | Có thể khởi chạy song song nhưng phát theo thứ tự nguồn | Loại bỏ concurrent side effects |
| `limitRate(n)` | Điều tiết request demand lên upstream | Giới hạn tổng network requests toàn cluster |
| `publishOn(scheduler)` | Chuyển nơi tiêu thụ/tín hiệu | Chuyển blocking I/O thành non-blocking |
| `subscribeOn(scheduler)` | Điều phối subscription và upstream signal | Xử lý server overload hoặc CAS |
| `buffer(n)` | Gom items thành batches | Giới hạn tổng memory nếu downstream không được kiểm soát |

Nếu một stream xử lý event cùng aggregate theo thứ tự, `flatMap` có thể gây reorder ngay cả khi list input đã được sắp. Chọn **partitioning theo aggregate và per-key serialization** hoặc **version guard**; `concatMap` toàn global stream có thể đúng thứ tự nhưng làm mất throughput.

### 17.3. Một subscription vào outer Flux có thể sinh hàng trăm inner subscriptions

Một subscriber HTTP gắn vào `Flux<OrderEvent>` không có nghĩa chỉ một DB request: mỗi `flatMap` có thể tạo một network request, mỗi cursor page có thể fetch thêm và `retry` lại resubscribe. Đếm **subscription vào nguồn I/O thực** chứ không chỉ `subscribe` của controller.

### 17.4. Global admission control

Cho workload write/scan nhiều partitions, có thể dùng:

- Semaphore/admission gate ở Java adapter cho số logical in-flight operations.
- Driver/connection pool limits, Cassandra driver throttler.
- Quota theo tenant, request body size, maximum pages/rows và deadlines.
- Bounded queues/consumer backpressure tới broker.
- Giám sát traffic từ **tất cả service instances** và retries/speculative attempts.

Nếu một pipeline bị cancel nhưng DB request vẫn đang chạy, **không trả permit quá sớm** để ngay lập tức phát thêm work khi backend chưa giải phóng capacity. Resource/permit lifetime phải phản ánh request thực, không chỉ downstream observer.

## 18. Cache, share và replay: chia sẻ nguồn không đồng nghĩa chỉ ghi một lần mãi mãi

Khi hai subscriber muốn **cùng một read result**, Reactor cung cấp cách chia sẻ:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<OrderSummary> readOnceForShortWindow =
    repository.findById("O-1024")
        .cache(Duration.ofSeconds(2));
~~~

Theo tài liệu Reactor, `Mono.cache(Duration)` giúp các subscribers cùng nhận signal đã được cache trong khoảng TTL; khi cache trống/hết hạn, subscription tiếp theo có thể kích hoạt source trở lại. Các `onComplete(empty)` và `onError` cũng có thể được cache tùy overload/TTL.

### 18.1. Khi cache một read là hợp lý

Trong một workflow đọc nhiều projection views cho **cùng aggregate/version và cùng quyền**, nếu cần dùng cùng snapshot, có thể để một lần đọc trả value rồi dùng `flatMap`/`map`. `cache` hữu ích khi nhiều subscribers độc lập thực sự cần một read tốn kém và chấp nhận lifetime/freshness rõ.

**Đừng đặt Mono được cache lâu dài trong singleton service nếu nó đóng băng tenant/query/authorization của request đầu.** Một `Mono<OrderSummary>` cache theo `O-1024` không tự an toàn để dùng cho tenant khác, người dùng khác hoặc trạng thái thay đổi.

### 18.2. cache trên lệnh ghi không phải giải pháp idempotency bền

~~~java
// PHẢN VÍ DỤ khi coi cache là biên đúng nghiệp vụ:
Mono<PaymentReceipt> payment =
    paymentClient.charge(request).cache();
~~~

Điều này có thể giúp **những subscribers của cùng một Mono object** chia sẻ một signal, nhưng:

- Request khác tạo object Mono mới → có thể charge thêm.
- Process restart → cache trong RAM mất.
- Cache error/empty có thể làm những lần thử hợp lệ tiếp theo nhận stale failure.
- Nếu producer đã chạy trước assembly, cache không thay đổi chuyện request đã gửi.
- Cancellation/lifecycle khác cold source và không bảo vệ distributed commands.

Exactly-once **business effect** cần idempotency key/receipt hoặc conditional state transition tại owner/đối tác, không dựa vào cache Mono trong một JVM.

### 18.3. share, publish/refCount và hot streams

`Flux.share()`, `publish().refCount(n)` hoặc `Sinks.Many` cho phép nhiều subscribers quan sát **cùng nguồn phát** trong thời gian nhất định. Khác với cold query, late subscriber có thể **bỏ lỡ emissions đã qua** nếu không có replay. Với streams sự kiện dùng để rebuild/recovery, chỉ hot multicast trong RAM là không đủ; cần durable log/offset/retention.

**Chọn operator theo câu hỏi:** cần “mỗi subscriber tự thực thi một read”, “nhiều subscriber chia sẻ một read”, hay “nhiều subscriber nghe event stream hiện tại”? Không thay đổi operator chỉ vì muốn giảm duplicate writes mà chưa sửa business invariant.

## 19. Sự kiện lặp đến từ nhiều nguồn, không chỉ double subscribe

Ngay cả khi controller chỉ có đúng một subscriber và không gọi `retry`, **cùng command** có thể tới server hai lần do:

1. HTTP client retry sau network timeout.
2. Gateway/load balancer resend idempotent requests theo policy.
3. Broker consumer redelivery khi crash trước ACK.
4. Scheduler job restart hoặc worker failover.
5. Multiple service instances xử lý cùng aggregate/key.
6. Operator resubscription trong reactive pipeline.
7. Driver-level retry/speculative requests.
8. Manual reprocessing/DLQ replay/reindex.

**Do đó, “kiểm tra số subscription bằng 1” không đủ để bảo đảm hiệu ứng nghiệp vụ chỉ xảy ra một lần.** Mỗi effect cần hợp đồng idempotency/uniqueness/ordering ở nơi thực thi có thẩm quyền.

### 19.1. Phân biệt ba loại “đã làm một lần”

| Mức độ | Câu hỏi | Biện pháp |
|---|---|---|
| **Một subscription trong process** | Có gọi DB adapter hai lần từ code branch không? | Composition và tests |
| **Một lần áp dụng trong một database** | Retry/concurrent writers có tạo bản thứ hai? | Unique constraint, conditional write, CAS, LWT |
| **Một lần tác động nghiệp vụ xuyên hệ** | Event bị giao lặp có charge/cộng điểm hai lần? | Idempotency key, receipts, outbox, reconciliation |

Một transaction MongoDB bảo vệ atomicity của một attempt. `MERGE` Neo4j bảo vệ một pattern trong điều kiện phù hợp. Cassandra `INSERT` vào cùng full primary key có upsert semantics, nhưng không bảo vệ duplicate **counter**. Redis `INCR` nguyên tử nhưng có thể tăng hai lần. Các biện pháp phải gắn đúng tầng.

## 20. Bản đồ side effects khi thay đổi số subscription

| Thao tác | Hai lần thực thi thường gây gì? | Giảm rủi ro |
|---|---|---|
| MongoDB `findById` | Hai reads, có thể quan sát hai revisions | Cùng snapshot khi cần, giới hạn I/O |
| MongoDB `insert` với stable `_id` | Lần sau có thể duplicate key | Unique ID + phân loại already applied |
| MongoDB `save` cùng ID | Có thể ghi đè snapshot mới hoặc upsert | CAS/sourceVersion và optimistic locking |
| Redis `GET` | Hai network reads | Cache/compose khi phù hợp |
| Redis `INCR` | Counter tăng hai lần | Event dedup + atomic receipt/increment hoặc aggregate nguồn |
| Redis `SET key value` | Có thể ghi cùng value; vẫn có TTL/race considerations | Stable value + version guard khi cần |
| Cassandra `SELECT` | Hai DB requests | Rate-limit/paging, share read trong workflow |
| Cassandra `INSERT` cùng full key | Upsert cùng key, có thể thay payload theo timestamp | Stable event ID/time, schema/version policy |
| Cassandra counter update | Có thể cộng hai lần | Avoid blind retry; event-driven reconciliation |
| Cassandra LWT `IF NOT EXISTS` | Một lần applied, lần sau not applied | Parse `wasApplied()`, không coi falsy là network error |
| Neo4j `CREATE` | Có thể tạo hai nodes/edges | Stable identity + uniqueness/`MERGE` đúng pattern |
| Neo4j `MERGE` + `ON MATCH SET count=count+1` | Count có thể tăng khi replay | Receipt/idempotent event accounting |
| Payment/email/API bên ngoài | Có thể charge/gửi hai lần | Provider idempotency key/outbox |

**Không cố biến mọi operation thành một cache hit.** Điều phải giữ là **nghĩa nghiệp vụ trước và sau retries**, không chỉ số network calls.

## 21. Một mẫu idempotent projection với MongoDB nguồn và nhiều kho đọc

Giả sử Order Service xác nhận `OrderPaid` trong MongoDB với `aggregateVersion=8` và tạo outbox event `evt-42` trong cùng transaction. Consumer nhận event có thể bị gọi lại do subscribe, broker redelivery hoặc retry.

~~~mermaid
flowchart LR
    H["HTTP Handler trả một Mono command"] --> M[("MongoDB Order + Outbox")]
    M --> B["Relay / durable broker"]
    B --> C["Reactive projection consumer"]
    C --> R[("Redis cache/status")]
    C --> CA[("Cassandra event timeline")]
    C --> N[("Neo4j graph")]
    C --> S[("Search index")]
    C -. "ACK sau effect an toàn" .-> B
~~~

Các projection paths thực tế có thể được tách thành nhiều consumers độc lập; sơ đồ gộp để thấy **một nguồn có thẩm quyền, nhiều đích có thể lặp**.

### 21.1. Java consumer trả Mono để caller điều khiển subscription

~~~java
import reactor.core.publisher.Mono;

interface IdempotentProjectionPort {
    Mono<Void> apply(OrderEventEnvelope event);
}

final class OrderProjectionHandler {
    private final IdempotentProjectionPort projection;

    OrderProjectionHandler(IdempotentProjectionPort projection) {
        this.projection = projection;
    }

    Mono<Void> handle(OrderEventEnvelope event) {
        return Mono.defer(() -> projection.apply(event))
            .doOnError(ex -> log.warn(
                "Projection failure for event {}", event.eventId(), ex
            ));
    }
}
~~~

`OrderEventEnvelope` là record của application có `eventId`/`aggregateVersion`/`aggregateId`; `log` là logger đã được cấu hình. Đây là **skeleton**, chưa cung cấp broker adapter/ACK. Nó thể hiện **không tự subscribe trong handler**: adapter sở hữu execution từ broker/consumer framework sẽ **subscribe và chỉ ACK khi pipeline được xác nhận thành công** theo delivery contract.

### 21.2. Side effect mỗi kho có invariant riêng

| Projection | Cách triển khai lặp an toàn hơn |
|---|---|
| Redis | SET snapshot với sourceVersion guard/Lua, tránh cộng counter mù |
| Cassandra | Prepared INSERT cùng full primary key và stable event ID/timestamp; không replay counter update vô điều kiện |
| Neo4j | MERGE node/relationship theo immutable key/eventId, unique constraints, version guard |
| Search | Stable document ID, external sourceVersion, deletion ledger và conflict reconciliation |

### 21.3. ACK consumer và việc thực thi bền

Nếu consumer **ACK trước khi DB write hoàn tất**, crash có thể làm mất effect. Nếu consumer **ACK sau khi commit** rồi crash trước ACK, broker có thể phát event lại. Do đó hãy thiết kế **at-least-once delivery + idempotent effect** và giữ cursor/receipt có trách nhiệm, không tin rằng `Mono.then()` tự tạo exactly-once message processing.

## 22. Observability: đếm subscription khác đếm attempt và commit

Một hệ thống có thể hiển thị “HTTP requests = 1” nhưng “DB statements = 3” do retry/paging hoặc nhiều inner sources. Để chẩn đoán, nên phân biệt:

- **Logical commands** nhận từ user/broker.
- **Subscriptions vào command publisher**.
- **DB adapter invocations** khởi tạo I/O.
- **Driver network attempts** (bao gồm retries/speculative).
- **DB acknowledgments/commits** (chỉ khi chắc chắn).
- **Business effects applied** theo stable command/event ID.
- **Timeout, cancellation, errors, duplicate/already-applied outcomes**.

### 22.1. Vị trí đặt doOnSubscribe ảnh hưởng số đo

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger sourceSubscriptions = new AtomicInteger();

Mono<String> source = Mono.defer(() -> Mono.just("ok"))
    .doOnSubscribe(s -> sourceSubscriptions.incrementAndGet());

Mono<String> pipeline = source.retry(2);
~~~

Nếu source phát lỗi rồi được retry, hook **trước `retry`** có thể chạy theo mỗi resubscription. Nhưng `pipeline.doOnSubscribe(...)` đặt **sau retry** thường chỉ quan sát subscription tới pipeline ngoài, không nói lên số source attempts bên trong.

Không đếm `doOnNext` như một commit: một read có thể emit nhiều rows; một write có thể return `Mono<Void>` không emit; callback có thể chạy trên retries và cancellation. Commit metrics phải đo theo **driver/server outcome có căn cứ**.

### 22.2. Đề xuất metrics

| Metric | Mục đích |
|---|---|
| `logical_commands_total` | Tổng command/request do application nhận |
| `source_subscriptions_total` | Resubscriptions ở I/O source cần giám sát |
| `db_operation_attempts_total` | Driver calls thật theo store/operation |
| `driver_retries_total` | Số attempts nội bộ khi SDK hỗ trợ đo |
| `business_effect_applied_total` | Hiệu ứng được xác nhận theo outcome |
| `already_applied_total` | Replay idempotent được nhận diện |
| `unknown_outcome_total` | Write có kết quả không chắc chắn |
| `publisher_cancel_total` | Cancellation của pipeline |
| `publisher_timeout_total` | Timeout ở subscription |
| `inflight_db_operations` | Tải đang xử lý thực |
| `projection_consumer_lag_seconds` | Độ trễ read model so với source |

Các tên trên là **metrics đề xuất của ứng dụng**, không khẳng định Spring/driver đều có sẵn. Giữ labels hữu hạn như `store`, `operation`, `outcome`, `tenantTier`; không đưa PII, raw query, token, eventId hoặc orderId vào Prometheus labels.

### 22.3. Trace và Reactor Context

Truyền correlation ID/tenant context qua reactive operators và trace hooks đúng phiên bản. Nếu log dùng MDC/ThreadLocal, kiểm tra context-propagation integration để không trộn thông tin giữa requests trên cùng event loop. **Một log “subscribe started” không phải bằng chứng HTTP request đã commit**; phải ghi trạng thái transaction/broker ACK ở đúng boundary.

## 23. Quy trình điều tra khi DB bị gọi nhiều hơn một lần

~~~mermaid
flowchart TD
    A["Một command nhưng DB thấy nhiều operations"] --> B{"Có subscribe/block/toFuture thủ công?"}
    B -- "Có" --> C["Bỏ subscription phụ, return/composition trong một pipeline"]
    B -- "Không" --> D{"Có retry/repeat/zip/when cùng cold source?"}
    D -- "Có" --> E["Đếm resubscriptions, xác định read/write effect"]
    D -- "Không" --> F{"Future được tạo eager hay lazy?"}
    F --> G["Đo actual driver invocations"]
    E --> G
    C --> G
    G --> H{"Request xuất hiện từ broker/gateway/client lần nữa?"}
    H -- "Có" --> I["Kiểm tra commandId/eventId + consumer ACK"]
    H -- "Không" --> J["Kiểm tra driver retries, pagination, speculative attempts"]
    I --> K["Xác nhận business effect và reconciliation"]
    J --> K
~~~

**Hướng dẫn điều tra:**

1. Phân biệt **số logical commands**, **subscriptions**, **I/O calls**, **network attempts** và **committed effects**.
2. Tìm những `subscribe()`, `block()`, `toFuture()` tự thêm ở controller/service/logging/tests.
3. Kiểm tra nơi tạo `Future` trước hay sau `Mono.fromFuture`/`fromCompletionStage`.
4. Kiểm tra `retryWhen`, `repeat`, `zip`, `when`, `flatMap` và các nhánh dùng chung một cold publisher.
5. Xác minh driver/SDK có retry tự động và có nhiều concurrent workers/instances không.
6. Đối chiếu eventId/commandId với unique keys/receipt để thấy có hai attempts hay hai **business effects**.
7. Không sửa sự cố bằng cách cache tất cả commands; sửa **publisher composition** lẫn **business idempotency**.

### 23.1. Trường hợp hoàn toàn ngược lại: không có subscription nào

Nếu Java method xây:

~~~java
void saveWithoutSubscription(OrderEvent event) {
    reactiveMongoTemplate.insert(event);
    // Không return, không subscribe: cold source bị bỏ.
}
~~~

Thì thường **không có lệnh insert nào được thực hiện**. Sự cố này dễ gặp khi developer chuyển từ `MongoTemplate` imperative sang `ReactiveMongoTemplate` rồi vẫn xử lý return value như void.

**Cách sửa:** trả `Mono<OrderEvent>` để caller/framework chịu trách nhiệm subscribe; hoặc tổ chức command ở một managed consumer/scheduler có owner rõ, không dùng `subscribe()` vô chủ trong helper.

### 23.2. Không dùng “fire-and-forget” khi cần có kết quả bền

~~~java
void accept(OrderCommand c) {
    service.write(c).subscribe(); // Lỗi không về HTTP/broker ACK boundary.
}
~~~

Nếu mục đích thực sự là background work, dùng **durable queue/outbox/job runner** và thiết kế ACK, retry, DLQ, timeout, shutdown/drain. Một subscription trả về `Disposable` trong process không tự tạo durability; khi JVM crash, task có thể mất, còn DB có thể đã commit.

## 24. Unit test: StepVerifier cho thấy chính xác số lần subscribe

`reactor-test` cung cấp `StepVerifier` để kiểm tra signals và kích hoạt subscription theo test. Những test dưới đây **chỉ minh họa**; chưa được chạy ở bước viết nội dung.

### 24.1. Hai subscriptions vào cold Mono

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ColdPublisherTest {
    @Test
    void eachSubscriptionCallsSourceAgain() {
        AtomicInteger sourceCalls = new AtomicInteger();
        Mono<Integer> source =
            Mono.fromSupplier(sourceCalls::incrementAndGet);

        assertEquals(0, sourceCalls.get()); // assembly: chưa chạy

        StepVerifier.create(source)
            .expectNext(1)
            .verifyComplete();

        StepVerifier.create(source)
            .expectNext(2)
            .verifyComplete();

        assertEquals(2, sourceCalls.get());
    }
}
~~~

Hai `StepVerifier.create(...).verifyComplete()` là **hai subscriptions**, không chỉ “một test đọc hai lần từ biến”. Điều này giúp tái hiện lỗi được tạo bởi controller/logger tự subscribe.

### 24.2. Future eager khác Supplier lazy

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FutureBoundaryTest {
    @Test
    void eagerFutureIsCreatedOnce() {
        AtomicInteger invocations = new AtomicInteger();
        CompletableFuture<Integer> existing =
            CompletableFuture.completedFuture(invocations.incrementAndGet());
        Mono<Integer> observable = Mono.fromFuture(existing);

        assertEquals(1, invocations.get()); // trước subscribe
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        assertEquals(1, invocations.get());
    }

    @Test
    void lazyFutureIsCreatedPerSubscription() {
        AtomicInteger invocations = new AtomicInteger();
        Mono<Integer> observable = Mono.fromFuture(() ->
            CompletableFuture.completedFuture(
                invocations.incrementAndGet()));

        assertEquals(0, invocations.get());
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        StepVerifier.create(observable).expectNext(2).verifyComplete();
        assertEquals(2, invocations.get());
    }
}
~~~

Đây là test bằng `completedFuture` nên kiểm tra **thời điểm tạo Future**, không đo network I/O thực; với Cassandra async/HTTP client thật, instrument chính lời gọi `executeAsync`.

### 24.3. Retry là resubscription của cold source

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetrySubscriptionTest {
    @Test
    void retryCreatesSecondAttempt() {
        AtomicInteger attempts = new AtomicInteger();

        Mono<String> unstable = Mono.defer(() -> {
            int n = attempts.incrementAndGet();
            if (n == 1) {
                return Mono.error(
                    new IllegalStateException("temporary failure"));
            }
            return Mono.just("ok");
        });

        StepVerifier.create(unstable.retry(1))
            .expectNext("ok")
            .verifyComplete();

        assertEquals(2, attempts.get());
    }
}
~~~

Đây là ví dụ **retry hợp lệ cho một source demo**. Trong production, retry phải lọc exception, backoff/deadline, và với write phải xét unknown outcome/idempotency; không thêm `retry(1)` bừa bãi cho counter increment.

### 24.4. Cancellation được phát hiện nhưng chưa chứng minh rollback

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CancellationTest {
    @Test
    void cancelSignalsDownstream() {
        AtomicInteger cancellations = new AtomicInteger();
        Mono<String> never = Mono.<String>never()
            .doOnCancel(cancellations::incrementAndGet);

        StepVerifier.create(never)
            .thenCancel()
            .verify();

        assertEquals(1, cancellations.get());
    }
}
~~~

Test này chỉ khẳng định **Reactor cancel hook** đã chạy, không khẳng định MongoDB/Cassandra/Neo4j operation rollback. Muốn biết tác động server, cần integration test có trạng thái nguồn/transaction cụ thể.

### 24.5. Vì sao StepVerifier kiểm tra signal vẫn chưa đủ?

Một test `expectNext("ok")` có thể pass nhưng DB đã ghi hai lần nếu mock trả cùng response. Kết hợp **attempt counter**, verification của mock client, **integration unique constraint** và kiểm tra trạng thái nguồn. Với các lệnh `Mono<Void>`, `verifyComplete()` không tự nói rõ bao nhiêu events đã được áp dụng ở ngoài process.

## 25. Ma trận tích hợp và thử lỗi cho NoSQL reactive access

| Tình huống | Điều cần xác nhận |
|---|---|
| Xây `Mono.fromSupplier` nhưng không subscribe | Chưa thực thi supplier |
| Cùng cold Mono subscribe hai lần | Hai source executions |
| `Mono.just(blockingCall())` | Blocking call đã chạy ở assembly |
| `Mono.fromFuture(existingFuture)` | Future không được tạo lại trên subscribe |
| `Mono.fromFuture(() -> future())` | Future được tạo theo subscription |
| `retry(2)` trên eager failed Future | Không tạo RPC mới chỉ vì resubscribe |
| `retry(2)` trên future supplier | Có thể tạo RPC mới (cần idempotency) |
| `repeat(1)` sau completion | Tổng hai source subscriptions |
| `Mono.zip(write, write)` | Có hai inner subscriptions |
| WebFlux handler tự subscribe rồi return Mono | Có hai independent executions |
| Controller trả Mono không tự subscribe | Framework tiêu thụ pipeline đúng boundary |
| Redis `INCR` subscribe/retry hai lần | Đếm tăng nhiều lần nếu không dedup |
| MongoDB `insert` replay cùng `_id` | Duplicate-key và correct event outcome |
| MongoDB `save` snapshot stale | Có nguy cơ overwrite nếu thiếu version guard |
| Cassandra `executeAsync` stage tạo trước Mono | RPC không chờ subscription |
| Cassandra lazy `fromCompletionStage(Supplier)` | RPC phát khi subscribed |
| Cassandra LWT cùng key | `wasApplied=false` không phải network failure |
| Neo4j session ngoài pipeline | Nguy cơ session tồn tại không được dùng/đóng |
| Neo4j `usingWhen` | Session được tạo/cleanup theo subscription |
| Reactive Mongo transaction subscribe hai lần | Có thể tạo hai separate transactions |
| WebFlux cancel giữa DB write | Chưa thể khẳng định chưa commit |
| `Mono.cache` trên read | Có TTL và có thể cache error/empty |
| `Mono.cache` trên command | Không đủ bảo vệ replay xuyên requests/restarts |
| 100 HTTP requests, `flatMap` concurrency 8 | Tổng số DB calls có thể tới hàng trăm |
| Broker redelivery cùng eventId | Chỉ một business effect được áp dụng |
| Source v8 rồi v7 | Projection không lùi sourceVersion |
| Cross-store outbox → Redis/Neo4j/Cassandra | ACK/retry/consistency contract đúng |

### 25.1. Cần môi trường thử thật để chứng minh điều gì?

- MongoDB test replica set phù hợp nếu kiểm tra transaction; kiểm thử unique index/conditional update.
- Redis sandbox/test instance cho `INCR`, Lua/script receipt, reconnect.
- Cassandra test cluster cho async driver, pagination, timeout after write, LWT, admission control.
- Neo4j test instance/cluster cho session lifecycle, transaction retry, duplicate relationships.
- Broker/test fixture hoặc synthetic redelivery cho consumer ACK, crash và offset.

Không dùng phép thử phá hủy hoặc tắt cluster trên production để chứng minh double subscription. Bước tạo knowledge **chỉ viết test kế hoạch và ví dụ**, chưa chạy bất kỳ project test nào.

## 26. Tối ưu vận hành: không chỉ sửa double subscribe

Sửa code để chỉ tạo một subscription trong HTTP handler giúp giảm I/O lặp không cần thiết, nhưng hệ thống vẫn cần kiểm soát:

- **Timeout budget** bao gồm HTTP request, acquisition/queue, driver retry và DB response.
- **Concurrency ceiling** theo store/instance/tenant, không chỉ `flatMap` concurrency từng request.
- **Backpressure** tới consumer/broker; không nhận vô hạn sự kiện rồi giữ Mono trong heap.
- **Idempotency** theo commandId/eventId và dữ liệu nguồn; xử lý duplicate/stale/unknown outcome.
- **Reactive transaction scope** và việc commit/ACK đúng thời điểm.
- **Context propagation** cho authorization/correlation; tránh ThreadLocal leak.
- **Resource cleanup** khi onComplete/onError/cancel, nhất là Neo4j sessions/cursors.
- **Reconciliation** với MongoDB nguồn nếu Redis/Cassandra/Neo4j projection thiếu hoặc lệch.

### 26.1. Runbook khi p99 tăng sau khi “chuyển sang reactive”

~~~text
1. Kiểm tra số HTTP logical requests và source DB attempts.
2. Tìm subscribe() thủ công, fromFuture eager/lazy, retry/repeat/zip.
3. Đo in-flight calls và queue/pool usage theo store.
4. Xác minh event loop có gọi block()/blocking MongoTemplate hay không.
5. Kiểm tra retry storm, hot keys/partitions, paging không giới hạn.
6. So business effect IDs, xác minh duplicate hoặc unknown outcomes.
7. Giảm fan-out/backpressure, thêm admission và điều chỉnh deadline.
8. Chạy lại integration/load test trên workload đại diện và theo dõi p99.
~~~

Nếu bỏ double subscribe làm request giảm một nửa nhưng p99 vẫn cao, có thể do query/index/partition design ở DB, pool waits hoặc retry. Reactive là **cách tổ chức I/O và concurrency**, không thay thế capacity planning hay thiết kế truy vấn.

## 27. Bài tập thực hành: tìm chỗ công việc bắt đầu và số lần thực hiện

**Bối cảnh:** Java Commerce Service dùng Spring WebFlux, MongoDB giữ Order và transactional outbox; Redis cache trạng thái, Cassandra lưu event timeline, Neo4j lưu quan hệ mua hàng. Một worker chuyển đổi sang reactive để giảm blocked threads nhưng sau deployment, Redis counters tăng nhanh bất thường, Cassandra request count tăng và vài Order events xuất hiện hai lần.

### Bài A — Điều gì in ra, vào lúc nào?

~~~java
Mono<Integer> p = Mono.fromSupplier(() -> {
    System.out.println("SOURCE");
    return 42;
});
System.out.println("ASSEMBLED");
p.subscribe(System.out::println);
p.subscribe(System.out::println);
~~~

**Yêu cầu:** xác định thứ tự output trong ví dụ đồng bộ này, số lần `SOURCE` xuất hiện, và thay `fromSupplier` bằng `just(expensiveCall())` sẽ thay đổi điều gì.

### Bài B — Double subscribe trong WebFlux

~~~java
Mono<OrderEvent> write = template.insert(event);
write.subscribe(v -> audit.log(v));
return write;
~~~

**Yêu cầu:**

1. Xác định hai subscriptions và ai sở hữu chúng.
2. Vì sao `audit.log(v)` có thể chạy cho một subscription, còn HTTP response đến từ subscription khác?
3. Viết lại pipeline chỉ có **một** đường thực thi do WebFlux subscribe.
4. Nếu audit phải bền, nên ghi nó vào đâu thay vì chỉ doOnNext logger?

### Bài C — Future Cassandra eager

~~~java
CompletionStage<AsyncResultSet> stage =
    cassandraSession.executeAsync(statement);
Mono<AsyncResultSet> result = Mono.fromCompletionStage(stage);
Mono<AsyncResultSet> retried = result.retry(2);
~~~

**Yêu cầu:** xác định lúc nào `executeAsync` đã được gọi; `retry(2)` có tạo thêm Cassandra requests không? Viết phiên bản lazy bằng `Mono.fromCompletionStage(() -> ...)` và giải thích nguy cơ retry một counter increment.

### Bài D — Redis INCR và repeat

~~~java
Mono<Long> increment = redis.opsForValue().increment("views:BOOK-01");
Mono<Long> twice = increment.repeat(1).next();
~~~

**Yêu cầu:** phân tích vì sao việc thêm `repeat(1)` có thể gây lặp side effect, nhưng `next()` có thể hủy chuỗi sau giá trị đầu và làm cho test quan sát không thấy lần hai. Viết một test phù hợp **không dùng `next()`** để đếm chính xác số increments. Thiết kế idempotency khi event được redeliver.

### Bài E — zip một nguồn ghi

~~~java
Mono<OrderReceipt> payment = payments.charge(command);
Mono<Tuple2<OrderReceipt, OrderReceipt>> both =
    Mono.zip(payment, payment);
~~~

**Yêu cầu:** vì sao đây không phải cách lấy hai bản copy của một receipt an toàn? Phân biệt khi `payments.charge` trả cold Mono với khi nó tạo Future eager đã bắt đầu. Nếu muốn cùng một receipt dùng cho nhiều phép biến đổi, hãy thiết kế một đường `flatMap/map` sau khi đã nhận receipt, không tạo hai subscriptions vào charge.

### Bài F — Chặn duplicate mà không che lỗi

MongoDB có unique `eventId`. Lần insert thứ nhất thành công nhưng client timeout; lần retry nhận duplicate-key. 

**Yêu cầu:** trình bày điều kiện nào cho phép phân loại `ALREADY_APPLIED`, khi nào phải trả `DATA_CONFLICT`, vì sao không thể catch mọi duplicate và trả success, và phương án reconciliation với source document/event payload.

### Bài G — TransactionalOperator và outbox

~~~java
Mono<Order> transaction = tx.transactional(
    template.save(order)
        .flatMap(saved ->
            template.insert(outbox).thenReturn(saved)
        )
);
~~~

**Yêu cầu:** một subscription có thể mở một transaction; hai subscriptions sẽ xảy ra chuyện gì? Tại sao transaction không khiến cả hai attempts thành một? Nơi nào phải tạo commandId/eventId và vì sao không sinh ngẫu nhiên trong `Mono.defer` khi retry cùng command?

### Bài H — Neo4j reactive session

~~~java
ReactiveSession session =
    driver.session(ReactiveSession.class);
Mono<ReactiveResult> result =
    Mono.fromDirect(session.run("RETURN 1 AS n"));
~~~

**Yêu cầu:** nêu rủi ro resource lifecycle nếu không có subscriber hoặc subscriber cancel. Viết lại bằng `Flux.usingWhen`/`Mono.fromSupplier`, đảm bảo session đóng sau query/transaction và có session riêng cho mỗi subscription.

### Bài I — 50 HTTP requests, mỗi request flatMap 8

Mỗi GET /orders gọi:

~~~java
return Flux.fromIterable(orderIds)
    .flatMap(reader::findById, 8)
    .collectList();
~~~

**Yêu cầu:** ước lượng số DB operations có thể đồng thời khi có 50 requests đang chạy, phân biệt limit 8 **per subscription** với limit toàn instance; đề xuất admission gate, paging cap, timeout và query budgets. Nếu `reader.findById` blocking, chỉ đổi thành Mono có đủ không?

### Bài J — Cancel sau khi write đã gửi

Một `Mono<OrderReceipt>` timeout sau 2 giây, trong khi MongoDB có thể đã commit ở 1,9 giây nhưng ACK mất.

**Yêu cầu:** API nên trả trạng thái nào, caller retry ra sao, có nên tự chạy bù `DELETE` ngay lúc cancel không, và vì sao signal cancellation không là bằng chứng rollback?

### Bài K — Cache command như một giải pháp “đảm bảo một lần”

Một developer đề xuất:

~~~java
Mono<PaymentReceipt> chargeOnce =
    payments.charge(cmd).cache();
~~~

**Yêu cầu:** giải thích lợi ích **trong phạm vi một Mono object**, các giới hạn khi có request khác/process khác, cách cache errors/empty và giải pháp idempotency key/provider receipt.

### Bài L — Phân biệt read model với owner

OrderPaid v8 đã commit ở MongoDB, nhưng Redis cache còn v7 và Cassandra timeline chưa có event. WebFlux handler muốn “gọi lại tất cả projectors bằng cách subscribe hai lần”.

**Yêu cầu:** giải thích vì sao double subscribe không giải quyết tính đúng, đề xuất outbox/consumer replay/offset và version guard, phân biệt projection lag với reactive publisher chưa được subscribe.

## 28. Hướng giải ngắn và ma trận quyết định

| Bài | Kết luận bắt buộc |
|---|---|
| A | Assembly chạy trước; supplier theo mỗi subscribe; `just` đánh giá argument ngay |
| B | Bỏ `subscribe()` thủ công; trả một Mono; audit bền nằm trong source/outbox hoặc system có delivery guarantee |
| C | Stage `executeAsync` thường đã bắt đầu; retry vào cùng stage không phát request mới; supplier tạo stage theo attempt |
| D | `repeat` resubscribe khi complete, nhưng `next` có thể cancel sớm; test cần consume cả sequence |
| E | `zip(source,source)` tạo hai subscriptions vào cold source; payment effect cần idempotency thật |
| F | So `eventId` và payload/command contract; duplicate sau unknown commit không đồng nghĩa lúc nào cũng success |
| G | Một subscription là một transaction attempt; subscribe lại có thể tạo transaction khác |
| H | Tạo/đóng session trong resource-aware pipeline, không giữ session được tạo sớm |
| I | 50 × 8 có thể là khoảng **400** operations đồng thời trong trường hợp đủ dữ liệu/demand; cần global limit |
| J | Timeout/cancel có thể là unknown outcome; dùng commandId/receipt/reconcile, không bù mù |
| K | Cache chỉ chia sẻ signal trong một lifecycle; không chống distributed replay |
| L | Chỉ owner là truth; projections catch up qua outbox, idempotent consumer và version guard |

### 28.1. Cách chọn pipeline theo mục đích

~~~mermaid
flowchart TD
    A["Có một Java API cần dùng trong reactive pipeline"] --> B{"API trả kiểu gì?"}
    B -- "Publisher lạnh từ reactive driver" --> C["Compose và return; không subscribe phụ"]
    B -- "CompletionStage/Future eager" --> D["Xem công việc đã bắt đầu khi gọi API"]
    B -- "Blocking result" --> E["Đổi sang reactive driver hoặc defer + boundedElastic"]
    D --> F{"Cần tạo lại mỗi subscription?"}
    F -- "Có" --> G["fromCompletionStage/fromFuture Supplier"]
    F -- "Không" --> H["Theo dõi existing Future, không kỳ vọng retry tạo request"]
    C --> I{"Write có thể lặp do retry/redelivery?"}
    G --> I
    H --> I
    E --> I
    I -- "Có" --> J["Idempotency key, CAS, receipt và reconciliation"]
    I -- "Không" --> K["Vẫn cần deadline, concurrency và error mapping"]
    J --> L["Đo actual attempts + confirmed effects"]
    K --> L
~~~

### 28.2. Ba quy tắc khi code review

1. **Xác định thời điểm I/O thật.** Điều gì chạy trước subscription, điều gì theo subscription, điều gì do SDK gọi lại?
2. **Xác định số attempts có thể có.** Một subscription, nhiều inner subscriptions, retry/repeat, broker redelivery hay SDK retries?
3. **Bảo vệ business effect.** Sau tất cả attempts, domain có còn đúng không nếu một lần commit thành công nhưng phản hồi bị mất?

Nếu không trả lời được ba câu đó, chưa nên khẳng định pipeline reactive có semantics giống imperative implementation cũ.

## 29. Checklist triển khai production

1. **Assembly:** các hàm có side effect tại lúc tạo `Mono/Flux` đã được xác định?
2. **Cold/hot:** mỗi publisher source có behavior rõ, không suy từ return type?
3. **Future boundary:** `fromFuture(existing)` và `fromFuture(Supplier)` được dùng đúng mục đích?
4. **No hidden I/O:** `Mono.just(blockingCall())` không làm blocking ở assembly trên event loop?
5. **Subscription owner:** controller/service trả pipeline; WebFlux/broker adapter sở hữu subscription ở boundary?
6. **No manual subscribe:** không có `subscribe()` để logging/audit hoặc fire-and-forget vô chủ?
7. **No block:** không có `block()`/`join()` trên event-loop hoặc driver I/O callback?
8. **Mono<Void>:** kết quả không phát value vẫn phải được compose/subscribe để công việc thực thi?
9. **Operator review:** `zip`/`when` có vô tình nhận cùng cold write hai lần?
10. **Retry:** `retryWhen` lọc lỗi đúng, bounded attempts/backoff/jitter/deadline và business effect idempotent?
11. **Repeat:** `repeat` chỉ có trên stream đọc/polling có guard, không lặp blind writes?
12. **Future retry:** Retry trên stage eager không bị hiểu nhầm là retry driver call?
13. **Cache/share:** `cache/share` có TTL, scope, security, freshness và không bị dùng thay idempotency?
14. **Transaction:** reactive transaction scope gắn với subscription/Context; hai subscriptions là hai attempts?
15. **MongoDB:** `insert/save`, stable `_id` và sourceVersion/unique constraints được phân biệt?
16. **Redis:** `INCR`/counter receipt không bị nhân qua subscribe, retry hoặc reconnect?
17. **Cassandra:** `executeAsync`/`CompletionStage`, paging/LWT/counter idempotency có chính sách riêng?
18. **Neo4j:** reactive session tạo và đóng đúng lifecycle; `CREATE/MERGE` không tạo trùng unintended?
19. **Cross-store:** MongoDB owner/outbox, Redis/Cassandra/Neo4j projections có consumer idempotent?
20. **Cancellation:** không suy cancel/timeout là chắc chắn rollback hoặc chưa gửi?
21. **UNKNOWN_OUTCOME:** API có commandId/receipt/status lookup hoặc reconciliation?
22. **Resource cleanup:** `usingWhen`/doFinally xử lý đúng complete/error/cancel mà không làm bù mù?
23. **Backpressure:** flux demand/paging, max pages/bytes và bounded queue phù hợp workload?
24. **Concurrency:** `flatMap` limit không bị nhầm là global limit trên nhiều requests/instances?
25. **Driver capacity:** có throttler/pool configuration, admission gate và metrics?
26. **Context:** principal/tenant/correlation ID được truyền theo Reactor Context đúng, không tin client tự ghi?
27. **Observability:** đo subscriptions, I/O attempts, SDK retries, commits, already-applied và cancel riêng?
28. **Error taxonomy:** duplicate, stale, conditional-not-met, timeout, overload và authorization không bị gộp?
29. **Tests:** có StepVerifier kiểm tra 0/1/2 subscriptions, eager/lazy, retry/repeat, timeout/cancel?
30. **Integration:** test MongoDB/Redis/Cassandra/Neo4j thật, broker redelivery và concurrent writers?
31. **Security:** logging/metric labels không làm lộ orderId, token, PII hoặc query payload nhạy cảm?
32. **Rollout:** có kế hoạch rollback/reconciliation khi đổi từ imperative sang reactive và số attempts tăng?

## 30. Ghi nhớ

**Tạo một `Mono` hoặc `Flux` không nhất thiết thực thi I/O.** Với cold source, **subscription** thường là bước kích hoạt công việc; subscribe lại, `retry` hoặc `repeat` có thể chạy lại. Nhưng Java code lúc assembly, `Mono.just(operation())` và những `CompletableFuture`/`CompletionStage` đã được khởi tạo có thể **bắt đầu công việc trước subscription**. Vì vậy phải truy vết **nguồn thực** chứ không chỉ nhìn return type.

Trong Spring WebFlux, hãy **compose và return publisher**, để framework/consumer boundary quản lý subscription; không tự `subscribe()` chỉ để log hoặc “đảm bảo đã lưu”. Khi tích hợp Cassandra async, dùng `Mono.fromCompletionStage(() -> session.executeAsync(...))` nếu thực sự cần tạo operation theo subscription; với Neo4j reactive, gắn tạo/đóng session vào `usingWhen`; với MongoDB/Redis reactive, cẩn thận insert/counter chạy lại.

**Một subscription không đảm bảo một hiệu ứng nghiệp vụ.** HTTP retries, broker redelivery, SDK retry, transaction callback retry và nhiều workers vẫn có thể cùng tác động. Hãy dùng **stable commandId/eventId, unique constraint, conditional write/version guard, idempotent receipt, transactional outbox và reconciliation**. Backpressure/concurrency/timeout giúp hệ thống chịu tải; chúng không thay thế các invariant.

Một thiết kế reactive đúng phải trả lời được **khi nào I/O được khởi động, ai đăng ký và nhận kết quả, bao nhiêu lần thao tác có thể xảy ra, và điều gì chứng minh hiệu ứng nghiệp vụ vẫn đúng khi thao tác lặp**.

### Tài liệu chính thức để đối chiếu phiên bản

- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html)
- [Project Reactor — Mono API: defer, fromFuture, cache, retry](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor — Flux API: flatMap, usingWhen, repeat](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Spring Framework — WebFlux controller return types](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Data MongoDB — Reactive transactions and ClientSession](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html)
- [Spring Data MongoDB — ReactiveMongoTemplate](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-api.html)
- [Spring Data Redis — Reactive Redis support](https://docs.spring.io/spring-data/redis/reference/redis/reactive.html)
- [Apache Cassandra Java Driver 4.x — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Reactive query and resource management](https://neo4j.com/docs/java-manual/current/reactive/)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
