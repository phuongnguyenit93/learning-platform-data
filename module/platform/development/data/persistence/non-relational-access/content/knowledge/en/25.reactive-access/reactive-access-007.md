# Quản lý tài nguyên, phiên và giao dịch trong ngữ cảnh bất đồng bộ

## 1. Vì sao bất đồng bộ làm bài toán tài nguyên và giao dịch khó hơn?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph) để thực hiện các mẫu đọc/ghi, kiểm soát nhất quán, chỉ mục, giao dịch, mở rộng và lỗi. Khi chuyển từ lối gọi đồng bộ sang **non-blocking asynchronous/reactive access**, vấn đề không chỉ là đổi kiểu trả về từ `T` sang `Mono<T>`, `Flux<T>` hay `CompletionStage<T>`.

Giả sử hệ thống nhận yêu cầu đặt hàng:

```text
HTTP POST /orders
  -> kiểm tra Order tồn tại
  -> ghi Order và outbox event trong MongoDB
  -> cập nhật cache Redis
  -> bổ sung graph Neo4j
  -> ghi audit event Cassandra
  -> trả kết quả
```

Trong luồng blocking, một method có thể giữ một thread và liên kết transaction với nó. Trong luồng reactive, mỗi bước có thể chạy tại **một thời điểm khác**, qua **nhiều threads**, bị **hủy bởi HTTP client**, hoặc được **đăng ký lại** khi retry. Nếu mở session rồi đóng **trước** khi Publisher hoàn tất, những lời gọi thực sự tới database sẽ dùng tài nguyên đã đóng. Nếu giữ transaction bằng một `ThreadLocal` thủ công, transaction context có thể bị thất lạc sau khi đổi scheduler. Nếu retry một cập nhật không idempotent, dữ liệu có thể bị ghi hai lần.

**Câu hỏi cốt lõi:** *Tài nguyên được tạo khi nào, ai sở hữu nó, Publisher nào được phép dùng, khi nào commit/rollback/close và điều gì xảy ra khi error hoặc cancel?*

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Publisher assembly**, **subscription**, **request/demand**, **completion**, **error**, **cancellation** và **resource cleanup**.
2. Quản lý **client, connection, session, cursor, transaction** theo vòng đời phù hợp thay vì theo scope của method tạo Publisher.
3. Sử dụng `Mono.defer`, `usingWhen`, `doFinally`, `timeout`, `retryWhen` và `onErrorResume` mà không gây rò tài nguyên hoặc sai transaction.
4. Phân biệt **Reactor Context** với `ThreadLocal` và giải thích cách Spring reactive transaction quản lý context.
5. Áp dụng các transaction đúng phạm vi với **Spring Data Reactive MongoDB**, **Spring Data Neo4j reactive** và đọc/ghi bất đồng bộ của Redis/Cassandra.
6. Hiểu vì sao `@Transactional` không tạo distributed ACID transaction xuyên MongoDB, Redis, Cassandra, Neo4j.
7. Thiết kế retry idempotent, xử lý cancellation/timeout/unknown commit outcome và bounded concurrency.
8. Viết integration test có fault injection, kiểm tra cleanup, commit/rollback, scheduler switch, concurrency và backpressure.

### 1.2. Phạm vi phiên bản và thuật ngữ

Ví dụ dùng **Java 17+, Project Reactor 3.x, Spring Framework 6.x/Spring Boot 3.x** theo phong cách hiện đại, với Spring Data/driver versions tương thích. API cụ thể của MongoDB, Redis, Cassandra và Neo4j thay đổi giữa các thế hệ; mỗi dự án phải đối chiếu **bom/dependency versions và server topology** trước khi dùng ví dụ.

**Reactive** trong bài chủ yếu là giao diện Reactive Streams/Reactor non-blocking (`Mono`/`Flux`). **Asynchronous** rộng hơn, bao gồm `CompletionStage`/`CompletableFuture` của driver; một thao tác async không nhất thiết cung cấp backpressure end-to-end, còn dùng `Mono.fromFuture` không tự biến JDBC/driver blocking thành non-blocking.

## 2. Vòng đời Publisher khác vòng đời lời gọi method

### 2.1. Assembly không phải execution

```java
import reactor.core.publisher.Mono;

Mono<String> order = Mono.defer(() -> {
    System.out.println("Subscription started");
    return MongoOperation.fetchOrder("o-42"); // API minh họa.
});

System.out.println("Publisher assembled");
// Đến đây chưa gọi MongoOperation.fetchOrder(...)
```

Phần trên chỉ minh họa một interface `MongoOperation` do ứng dụng giả định. Với **cold Publisher** thông thường, đoạn bên trong `defer` được thực thi khi có subscriber, không phải lúc dựng pipeline. Một số nguồn **hot Publisher** hoặc eager Future có hành vi khác: chúng có thể đã chạy trước subscribe.

Một Publisher có thể:

- Được **subscribe 0 lần**: không phát sinh I/O đối với nguồn cold đúng nghĩa.
- Được **subscribe 1 lần**: thực hiện một lần.
- Được **subscribe 2 lần**: có thể thực hiện hai lần, bao gồm hai writes.
- Bị **cancel** giữa chừng: upstream nhận cancellation nhưng tài nguyên hoặc I/O phía server có thể vẫn đang xử lý.

**Không dùng việc gọi một method trả `Mono<Void>` làm bằng chứng write đã thực hiện.** Cần đảm bảo publisher được trả về/cấu thành trong pipeline mà framework sẽ subscribe.

### 2.2. Ví dụ sai: tạo session trước rồi trả Publisher

```java
// PHẢN MẪU: đây chỉ là code khái niệm.
Mono<Order> find() {
    Session session = driver.openSession();
    try {
        return session.findOrder("o-42");
    } finally {
        session.close(); // Đóng TRƯỚC khi findOrder được subscribe.
    }
}
```

Lỗi: `session.findOrder(...)` trả một Publisher được xử lý **sau khi method find() đã return**; `finally` chạy ngay lúc method thoát và đóng session quá sớm. Với các API thật, việc driver có thực hiện I/O ngay khi gọi method hay chờ subscribe phụ thuộc hợp đồng; không được đánh cược vào sự tình cờ.

### 2.3. Vòng đời chuẩn của một thao tác reactive

```mermaid
flowchart TD
    A[Assembly: tạo Mono/Flux] --> B[Subscription]
    B --> C[Acquire resource/session]
    C --> D[Run DB Publisher]
    D --> E{Terminal signal}
    E -->|Complete| F[Commit nếu có transaction]
    E -->|Error| G[Rollback/compensation nếu phù hợp]
    E -->|Cancel| H[Cancel/cleanup best effort]
    F --> I[Release resource]
    G --> I
    H --> I
    I --> J[Notify downstream / terminate]
```

Sơ đồ là **mô hình kỳ vọng**. Trong từng driver, cancel không luôn có khả năng dừng request đã gửi lên server, và commit có thể đã thành công trước khi Java nhận phản hồi. Thao tác close hoặc rollback có thể thất bại; cần phân loại và giám sát, không coi chúng luôn tức thời hay bảo đảm trong mọi crash.

### 2.4. Phân biệt các tín hiệu

| Tín hiệu Reactor | Nghĩa thường gặp | Hệ quả quản lý tài nguyên |
|---|---|---|
| `onNext` | Publisher phát một item | Không đồng nghĩa transaction đã commit |
| `onComplete` | Publisher hoàn tất thành công | Có thể bước cleanup/commit tiếp tục nếu pipeline thiết kế như vậy |
| `onError` | Có lỗi | Cần rollback/release theo contract |
| `cancel` | Subscriber không muốn nhận tiếp | Cần cleanup cancellation; server có thể đã ghi |
| `request(n)` | Subscriber yêu cầu tối đa n items từ upstream | Backpressure cho chuỗi hỗ trợ, không tự giới hạn mọi external producer |
| `subscribe()` | Bắt đầu thực thi nguồn cold | Có thể tạo I/O, session, transaction |

Không xem `doOnComplete` là điểm đóng tài nguyên duy nhất: nó không chạy cho error/cancel. `doFinally` quan sát các terminal signals, nhưng nếu cleanup **bất đồng bộ** cần dùng cấu trúc cho phép **chờ publisher cleanup** như `usingWhen`.

## 3. Phân loại tài nguyên: cái gì được dùng chung, cái gì theo request?

### 3.1. Các tầng tài nguyên

| Tài nguyên | Vòng đời thường hợp lý | Có dùng chung giữa requests không? |
|---|---|---|
| `MongoClient` / MongoDB reactive client | Application singleton, close khi shutdown | Có, client được thiết kế thread-safe |
| `RedisClient`/reactive connection factory/pool | Application lifetime | Factory/client dùng chung; connection tùy API |
| Cassandra `CqlSession` | Application singleton, close khi shutdown | Có, driver session được thiết kế quản lý nhiều requests |
| Neo4j `Driver` | Application singleton, close khi shutdown | Có, dùng pool của driver |
| MongoDB `ClientSession` phục vụ transaction | Theo logical transaction/subscription | **Không** dùng đồng thời giữa các request/transactions |
| Neo4j driver `Session`/transaction | Theo unit of work; close sau completion | **Không** chia sẻ một session tùy tiện giữa nhiều requests |
| Cursor/result stream | Theo query; phải consume/cancel/release | Không coi là object in-memory vĩnh viễn |
| HTTP request scoped data | Theo subscription/request context | Truyền qua Reactor Context/parameters; không phụ thuộc thread |
| Retry state/operation ID | Theo logical command | Ổn định qua các attempts; không random lại mỗi subscribe |

Đặc biệt, tên **CqlSession** của DataStax/Apache Cassandra Java Driver không có cùng lifecycle với **MongoDB ClientSession** hoặc **Neo4j Session**. CqlSession là đối tượng driver cấp cao thường dùng lâu dài; MongoDB/Neo4j per-transaction session có phạm vi hẹp hơn. **Đừng viết một class “GenericSession” rồi áp cùng quy tắc close/reuse cho bốn kho.**

### 3.2. Connection pool không đồng nghĩa session được chia sẻ vô điều kiện

Driver pools giúp tái sử dụng sockets/connections vật lý. Điều đó **không cho phép** lưu một transaction object, cursor hoặc `ClientSession` trong static field rồi cho mọi Reactor subscriptions dùng.

Một ứng dụng có thể có:

```text
Application singleton
  ├─ MongoClient
  ├─ Redis client/connection factory
  ├─ CqlSession
  └─ Neo4j Driver

Per logical operation/subscription
  ├─ transaction context
  ├─ MongoDB ClientSession (nếu transaction)
  ├─ Neo4j Session / managed transaction
  ├─ query cursor/stream
  └─ deadline / cancellation / operation identity
```

### 3.3. Sai lầm phổ biến: đóng client khi kết thúc một request

```java
// PHẢN MẪU
public Mono<Order> find(String id) {
    MongoClient client = MongoClients.create(connectionString);
    return queryWith(client, id)
        .doFinally(signal -> client.close());
}
```

Ví dụ khái niệm (kiểu `MongoClient` phụ thuộc sync/reactive driver), nhưng sai về kiến trúc: **khởi tạo client/connection pool mỗi request**, tăng handshake, sockets, auth overhead, timeouts và rủi ro cạn tài nguyên. Dùng Spring-managed singleton client/factory; cleanup trên request tập trung vào transaction/cursor/session ngắn hạn.

### 3.4. Tài nguyên phải sống đủ lâu nhưng không lâu hơn

Một connection/transaction:

- **Đóng quá sớm:** publisher lỗi khi subscribe/consume sau method return.
- **Đóng quá muộn:** pool cạn khi client giữ stream chậm, subscriber không cancel hoặc error path bỏ cleanup.
- **Chia sẻ sai:** concurrent operations sử dụng cùng transaction/session không được hỗ trợ.
- **Không đóng sau error/cancel:** leak xảy ra đúng lúc lưu lượng/incident cao nhất.

Thiết kế cần **owner** rõ: ai acquire, ai release, ai ghi log nếu release thất bại. Trong pipeline Reactor, **scope resource nên được gắn với subscription**, không phải scope của method tạo Publisher.

## 4. Dùng usingWhen để quản lý tài nguyên bất đồng bộ

### 4.1. Vì sao try-with-resources không đủ?

`try-with-resources` tốt khi toàn bộ thao tác nằm trong một scope đồng bộ. Với một Publisher cold:

```java
// PHẢN MẪU: resource đóng trước khi pipeline chạy.
Mono<String> run() {
    try (SessionHandle session = openSession()) {
        return session.read("key-1"); // Trả Mono chưa thực thi.
    }
}
```

Điều cần là tạo resource **khi subscribe**, sau đó cho Publisher sử dụng và đóng resource theo **terminal signal**. Reactor cung cấp `using` cho resource có cleanup đồng bộ và `usingWhen` khi acquisition/cleanup có thể bất đồng bộ.

### 4.2. Mẫu interface cho tài nguyên có cleanup bất đồng bộ

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// Các interface bên dưới là abstraction minh họa, không phải
// class có sẵn trong MongoDB/Redis/Cassandra/Neo4j driver.
interface AsyncSession {
    Flux<String> readKeys();
    Mono<Void> closeAsync();
}

interface AsyncSessionFactory {
    Mono<AsyncSession> open();
}

final class KeyReader {
    Flux<String> readKeys(AsyncSessionFactory factory) {
        return Flux.usingWhen(
            factory.open(),
            AsyncSession::readKeys,
            AsyncSession::closeAsync,
            (session, failure) -> session.closeAsync(),
            AsyncSession::closeAsync
        );
    }
}
```

Các tham số của overload đầy đủ:

1. **Resource Publisher:** `factory.open()`, được subscribe khi nguồn kết quả được subscribe.
2. **Resource closure:** `session.readKeys()` — stream tiêu thụ resource.
3. **asyncComplete:** cleanup khi stream hoàn tất.
4. **asyncError:** cleanup khi stream lỗi; có thể nhận error gốc.
5. **asyncCancel:** cleanup khi subscriber hủy.

Nếu gọi hai subscriptions lên `readKeys(factory)`, mỗi subscription thường acquire/release resource riêng **nếu** `factory.open()` là nguồn tạo session mới theo subscription. Không cache kết quả `factory.open()` chứa một session đã mở rồi chia sẻ nó vô điều kiện.

### 4.3. Cleanup có thể thất bại

Một cách triển khai cleanup:

```java
Mono<Void> releaseSafely(AsyncSession session) {
    return session.closeAsync()
        .doOnError(error -> recordCleanupFailure(error));
}

void recordCleanupFailure(Throwable failure) {
    // Giảm rủi ro log secrets; gửi metrics/structured logging.
}
```

Đoạn này **không nuốt lỗi cleanup**. Trong `usingWhen`, lỗi cleanup có thể ảnh hưởng terminal signal mà subscriber nhận, tùy quy tắc Reactor và loại kết quả. Nếu nghiệp vụ muốn fail request khi close/commit lỗi, giữ lỗi; nếu tài nguyên chỉ là best-effort cache lease và có policy khác, phải mô tả rõ cách xử lý.

Tránh phản mẫu:

```java
.onErrorResume(error -> Mono.empty())
```

gắn lên **toàn bộ pipeline** để “không bao giờ báo lỗi”, vì có thể nuốt cả lỗi ghi, commit hoặc cleanup và tạo ấn tượng một thao tác đã thành công.

### 4.4. usingWhen không thay thế transaction manager

`usingWhen` quản lý **acquire/use/release**. Nó không tự biết:

- Khi nào `commitTransaction` và khi nào `abortTransaction`.
- Một session có đang được Spring transaction manager sở hữu hay không.
- Có cần retry commit sau unknown outcome theo quy tắc driver.
- Có nhiều resources được quản lý bởi hai transaction managers khác nhau hay không.

Khi dùng **Spring reactive transaction manager**, nên để manager quản lý session/transaction. Đừng tự close MongoDB `ClientSession` đang do transaction manager giữ bên trong một `usingWhen` khác. Khi tự viết transaction coordinator thấp hơn, mọi nhánh completion/error/cancel và unknown commit đều phải được thiết kế cẩn thận.

### 4.5. doFinally phù hợp cho metric, không phù hợp await cleanup async

```java
import reactor.core.publisher.SignalType;

Flux<String> observed = keyReader.readKeys(factory)
    .doFinally(signal -> {
        metrics.recordTerminalSignal(signal.name());
    });
```

`doFinally` quan sát `CANCEL`, `ON_ERROR`, `ON_COMPLETE` theo kiểu signal. Nó không **tự chờ** một `Mono<Void>` được tạo bên trong callback; gọi:

```java
.doFinally(signal -> session.closeAsync().subscribe()) // PHẢN MẪU
```

sẽ tạo một subscription thứ hai nằm ngoài lifecycle chính và khó xử lý lỗi/termination. Với cleanup bất đồng bộ, sử dụng `usingWhen` hoặc API quản lý transaction/session chuyên dụng.

## 5. Cancellation và timeout: hủy subscription không đồng nghĩa rollback đã xác nhận

### 5.1. Các lý do hủy

Client HTTP đóng kết nối, downstream dùng `take(10)`, timeout, load balancer cắt request hoặc ứng dụng cancel một `Disposable` — tất cả có thể gửi cancellation upstream.

```java
Flux<String> firstTen = keyReader.readKeys(factory)
    .take(10);
```

Khi nhận đủ 10 items, `take(10)` có thể cancel upstream; cleanup của `usingWhen` phải được kích hoạt. Nhưng một query/cursor server-side có thể vẫn còn hoạt động trong thời gian ngắn; driver cần quản lý cancellation và close phù hợp.

### 5.2. Timeout không phải bằng chứng dữ liệu chưa ghi

```text
T1  Java gửi UPDATE/INSERT tới database.
T2  Server áp dụng thao tác và có thể commit.
T3  Network mất ACK hoặc reactive timeout.
T4  Reactor phát onError(TimeoutException).
T5  Java retry hoặc trả HTTP 504.
```

Tại T4, **application không chắc outcome ở server**. Đặc biệt với:

- MongoDB update dùng `$inc`.
- Redis `INCR`.
- Cassandra non-idempotent counter update.
- Neo4j Cypher `CREATE` nếu không có business uniqueness.

gửi lại có thể **nhân side effect**. Thiết kế phải có operation ID/idempotency receipt, business key/conditional writes hoặc đối chiếu trạng thái trước khi retry.

### 5.3. timeout trong và ngoài transaction

```java
Mono<OrderResult> result = orderService.createOrder(command)
    .timeout(java.time.Duration.ofSeconds(2));
```

Đặt `timeout` bên ngoài phương thức có transaction reactive có thể cancel subscription khi hết thời gian. Framework/driver có thể cố rollback/cancel theo contract, nhưng nếu commit đang diễn ra hoặc đã hoàn tất, client vẫn **không biết chắc kết quả**. `timeout` không bảo đảm “transaction chắc chắn chưa commit”.

Nếu đặt `timeout` **bên trong** transaction, lỗi timeout có thể đi theo nhánh rollback, nhưng vẫn phải đánh giá deadline của network/driver và unknown outcomes. Nếu cần hard deadline cho toàn request, hãy kết hợp:

1. Network/driver timeout có cấu hình.
2. Transaction timeout theo API hỗ trợ.
3. Reactive pipeline timeout.
4. Bounded retry và backpressure.
5. Idempotency/resolution cho kết quả không xác định.

Không để timeout application 2 giây nhưng driver/socket timeout 5 phút mà không hiểu hậu quả tồn đọng trên server/pool.

### 5.4. Cancellation không có bảo đảm “undo” đối với mọi datastore

| Store/operation | Điều cần nhớ |
|---|---|
| MongoDB transaction | Có commit/abort trong phạm vi transaction, nhưng cancellation/unknown commit phải xử lý theo driver/manager |
| Redis command | Một lệnh đã gửi và được server thực hiện không tự undo khi subscriber cancel |
| Cassandra async write | Future cancellation không chắc dừng write đã đến coordinator/replicas |
| Neo4j reactive transaction | Có thể rollback khi chưa commit theo contract; cancel không phải xác nhận rollback của kết quả đã commit |
| Search index / API ngoài | Nếu đã ACK/lưu xong, cancel Java không tự xóa document |

Hãy tách **điều khiển luồng phía client** khỏi **đảm bảo transaction phía database**.

## 6. Reactor Context và ThreadLocal: gắn ngữ cảnh theo subscription

### 6.1. Vì sao ThreadLocal dễ sai?

Trong Java blocking, transaction/session hoặc request ID có thể được liên kết với current thread. Trong một pipeline:

```java
return database.read(id)
    .publishOn(reactor.core.scheduler.Schedulers.parallel())
    .flatMap(this::enrich)
    .publishOn(reactor.core.scheduler.Schedulers.boundedElastic())
    .flatMap(this::write);
```

Các bước không nhất thiết chạy trên cùng thread. Một `ThreadLocal<ClientSession>` tự viết có thể rỗng ở scheduler mới hoặc, tệ hơn, chứa state thuộc một request khác trên thread pool được tái sử dụng nếu không cleanup.

### 6.2. Reactor Context là ngữ cảnh theo subscriber

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> currentTenant = Mono.deferContextual(view ->
    Mono.just(view.get("tenantId"))
);

Mono<String> result = currentTenant
    .contextWrite(Context.of("tenantId", "t-7"));
```

`result` khi được subscribe có thể đọc `tenantId` từ subscriber context. Với Reactor, Context thường được truyền theo **subscription chain**, không bị ràng buộc vào một Java thread cụ thể. `contextWrite` ảnh hưởng upstream theo semantics context propagation của Reactor; vị trí operator rất quan trọng.

**Không nhét MongoDB ClientSession hoặc mutable transaction state tùy ý vào Reactor Context và tự gọi đó là Spring transaction.** ReactiveTransactionManager của Spring dùng cơ chế gắn tài nguyên/transaction của framework vào subscriber context; cần để đúng transaction infrastructure kiểm soát nó.

### 6.3. Context không thay authorization logic

Đọc tenantId từ Reactor Context chỉ đúng nếu giá trị được đặt từ **principal đã xác thực**. Nếu HTTP client có thể gắn một header `X-Tenant: t-admin` rồi service tin header đó, context vẫn mang giá trị sai.

Nên:

- Xác thực principal/tenant tại gateway/security layer.
- Truyền business identity, tenant, operation ID bằng **tham số tường minh** tại ranh giới quan trọng.
- Dùng Context cho correlation/tracing/security/transaction theo framework phù hợp.
- Không dùng Context để giữ payload lớn, secret hoặc object state mutable shared.

### 6.4. Context qua các callback ngoài Reactor

Khi gọi thư viện sử dụng `CompletableFuture`, scheduler tự quản, event bus hoặc một callback của SDK không đi qua Reactor chain, **Reactor Context có thể không tự chảy sang callback đó**. Cần quy tắc bridge/context propagation được phiên bản framework hỗ trợ và test với thread hops.

Không lấy `ThreadLocal` trong một callback driver rồi suy rằng đó là transaction hiện tại. Với OpenTelemetry/MDC, cần bridge phù hợp thay vì chuyển trách nhiệm quản lý transaction sang logging context.

### 6.5. subscribeOn/publishOn không phải transaction boundaries

`subscribeOn` ảnh hưởng context thực thi của subscription/upstream, `publishOn` ảnh hưởng execution downstream. Chúng **không tạo, commit hoặc rollback transaction**. Một publisher được đặt `publishOn(Schedulers.parallel())` không biến driver blocking thành non-blocking, và cũng không cho phép sử dụng session có constraint concurrency trên nhiều threads đồng thời.

## 7. Giao dịch reactive trong Spring: ranh giới được gắn với Publisher

### 7.1. Điều kiện cần

Trong Spring, reactive transaction management dùng **ReactiveTransactionManager** và ngữ cảnh subscriber. Điều đó khác với **PlatformTransactionManager** thường quản lý transaction kiểu imperative qua current thread.

Một method reactive transactional cần:

1. Framework thấy lời gọi qua cơ chế proxy/AOP phù hợp hoặc dùng `TransactionalOperator`.
2. Có **ReactiveTransactionManager** đúng datastore.
3. Method trả **Publisher** như `Mono<T>`/`Flux<T>` mà framework quản lý được.
4. Mọi database operations thuộc transaction được **compose trong publisher chain** và dùng infrastructure có hỗ trợ.
5. Publisher được **subscribe**.
6. Error/cancel/commit/rollback được xử lý theo contract transaction manager.

Nếu trong một `@Transactional` reactive method lại gọi một driver synchronous/async ngoài framework context, thao tác đó **không tự gia nhập** transaction reactive.

### 7.2. @Transactional trong reactive service

Ví dụ khung:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ProductWriteService {
    private final ReactiveProductRepository repository;

    public ProductWriteService(ReactiveProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Mono<Product> updateName(
            String productId, String newName) {
        return repository.findById(productId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Product not found")))
            .flatMap(product -> {
                product.rename(newName);
                return repository.save(product);
            });
    }
}
```

`ReactiveProductRepository` và `Product` là types minh họa do ứng dụng định nghĩa; code chỉ đúng khi repository và configured manager thuộc **cùng một datastore/transaction infrastructure** phù hợp. Với nhiều reactive transaction managers, phải chọn bean/qualifier tường minh; một annotation không tự chọn đúng MongoDB hay Neo4j chỉ dựa vào tên class.

**Transaction bắt đầu khi publisher được subscribe**, không nhất thiết khi Java gọi `updateName()` để nhận một `Mono<Product>`. Nếu publisher được đăng ký lại, một logical invocation có thể tạo **nhiều transaction attempts**.

### 7.3. TransactionalOperator cho ranh giới rõ

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ProductCommandHandler {
    private final TransactionalOperator transactionOperator;
    private final ReactiveProductRepository repository;

    ProductCommandHandler(
            TransactionalOperator transactionOperator,
            ReactiveProductRepository repository) {
        this.transactionOperator = transactionOperator;
        this.repository = repository;
    }

    Mono<Product> rename(String id, String name) {
        Mono<Product> work = repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Product not found")))
            .flatMap(current ->
                repository.save(current.withName(name)));

        return work.as(transactionOperator::transactional);
    }
}
```

Đoạn ví dụ giả định `withName()` tạo Product mới và repository/transaction manager tương thích. `TransactionalOperator` giúp xác định **đoạn pipeline nào ở trong transaction**; đặc biệt hữu ích để tránh nhầm ranh giới khi gọi nhiều services.

### 7.4. Transaction không lan sang publisher tự subscribe

Phản mẫu:

```java
@Transactional
public Mono<Order> saveOrder(Order order) {
    auditService.writeAudit(order).subscribe(); // Sai.
    return repository.save(order);
}
```

Subscription riêng trong method:

- Có lifecycle riêng không được kết hợp vào transaction của Publisher được return.
- Có thể ghi audit dù lưu Order rollback.
- Lỗi audit có thể không đến caller và khó retry/observe.
- Khi method được subscribe lại, audit có thể chạy số lần không xác định.

Nếu thật sự cần hai writes **trong cùng MongoDB transaction**, compose:

```java
return repository.save(order)
    .flatMap(saved ->
        outboxRepository.save(toOutbox(saved))
            .thenReturn(saved));
```

và đảm bảo cả hai reactive repositories được cùng MongoDB ReactiveTransactionManager quản lý. Nếu audit đi sang Cassandra, nó vẫn **không tự thuộc transaction MongoDB** dù dùng `flatMap`. Khi đó dùng outbox và consumer riêng.

### 7.5. onErrorResume có thể khiến transaction commit một phần

Ví dụ:

```java
return repository.save(order)
    .flatMap(saved ->
        outboxRepository.save(toOutbox(saved))
            .onErrorResume(error -> Mono.empty())
            .thenReturn(saved));
```

Nếu lỗi outbox bị chuyển thành **successful completion** trước khi transaction operator nhận tín hiệu, manager có thể commit phần Order thay vì rollback cả unit of work. Không bao giờ nuốt một lỗi **bắt buộc** trong transaction chỉ để giữ HTTP success.

Phân loại lỗi theo nghiệp vụ:

- **Lỗi nên rollback:** ghi outbox thất bại, vi phạm bất biến, không ghi được primary document.
- **Lỗi có thể bỏ qua:** cache best-effort ở **ngoài** primary transaction, nếu hợp đồng cho phép.
- **Lỗi cần trả conflict:** optimistic locking/conditional write mismatch.
- **Lỗi cần reconciliation:** unknown transaction commit outcome.

### 7.6. Transaction manager không phải phép phân phối tự động

```mermaid
flowchart TD
    A[Spring reactive request] --> B[Reactive MongoDB transaction]
    B --> C[Order + Outbox]
    C --> D[Commit MongoDB]
    D --> E[Async relay]
    E --> F[Redis cache]
    E --> G[Neo4j graph]
    E --> H[Cassandra audit]
```

MongoDB transaction bảo vệ **Order + Outbox** trong phạm vi MongoDB. Redis cache, Neo4j graph và Cassandra audit là **consumers riêng** với failure/retry semantics riêng. Spring không cung cấp một ACID transaction xuyên bốn kho chỉ vì các bước dùng `Mono`.

## 8. Spring Data Reactive MongoDB: session và transaction

### 8.1. Khi nào có transaction?

MongoDB hỗ trợ multi-document transactions trên topology phù hợp, thường **replica set hoặc sharded cluster** đáp ứng yêu cầu phiên bản/thiết lập. Một kết nối MongoDB standalone không được giả định hỗ trợ đầy đủ transaction semantics giống replica set.

Spring Data Reactive MongoDB có:

- `ReactiveMongoTemplate`: APIs đọc/ghi MongoDB trả `Mono`/`Flux`.
- `ReactiveMongoRepository`: repository reactive cho document.
- `ReactiveMongoTransactionManager`: quản lý MongoDB session/transaction cho subscriber chain trong phạm vi được hỗ trợ.
- `TransactionalOperator`/`@Transactional`: xác định ranh giới transaction.

### 8.2. Cấu hình transaction manager

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
class MongoReactiveTxConfig {
    @Bean
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }

    @Bean
    TransactionalOperator mongoTransactionalOperator(
            ReactiveMongoTransactionManager manager) {
        return TransactionalOperator.create(manager);
    }
}
```

Đây là **cấu hình minh họa** khi transaction manager chưa được ứng dụng tự cấu hình theo cách khác. Nếu có auto-configuration/bean mang tên khác hoặc nhiều transaction managers, cần tránh tạo duplicate beans mâu thuẫn. Cluster URI, TLS và credentials là cấu hình riêng không được nhúng secret trong code.

### 8.3. Một transaction MongoDB ghi Order và Outbox

Giả sử có các document:

```java
record CreateOrder(
    String tenantId,
    String orderId,
    String productId,
    long quantity,
    String operationId
) {}

record OrderDoc(
    String id,
    String tenantId,
    String productId,
    long quantity,
    String state
) {}

record OutboxDoc(
    String id,
    String aggregateId,
    String eventType,
    long revision
) {}

record OrderReceipt(String orderId, String state) {}
```

Trong ví dụ thực tế, những DTO/document cần mapping Spring Data phù hợp (`@Document`/`@Id`, tên collection, constructors), uniqueness constraints/indexes trên ID/operation ID và validation. Để minh họa **cấu trúc reactive transaction**, giả sử `ReactiveMongoTemplate` đã được cấu hình cho types/collections trên.

```java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class OrderMongoWriter {
    private final ReactiveMongoTemplate template;
    private final TransactionalOperator mongoTx;

    OrderMongoWriter(
            ReactiveMongoTemplate template,
            TransactionalOperator mongoTx) {
        this.template = template;
        this.mongoTx = mongoTx;
    }

    Mono<OrderReceipt> create(CreateOrder cmd) {
        // orderId và operationId phải được cấp/giữ ổn định
        // trước mọi retry của logical command.
        Mono<OrderReceipt> unit = Mono.defer(() -> {
            OrderDoc order = new OrderDoc(
                cmd.orderId(), cmd.tenantId(),
                cmd.productId(), cmd.quantity(), "CREATED");
            OutboxDoc event = new OutboxDoc(
                cmd.operationId(), cmd.orderId(),
                "ORDER_CREATED", 1L);

            return template.insert(order, "orders")
                .flatMap(saved ->
                    template.insert(event, "outbox")
                        .thenReturn(new OrderReceipt(
                            saved.id(), saved.state())));
        });

        return unit.as(mongoTx::transactional);
    }
}
```

**Ý chính:**

1. Cả hai writes được **compose**, không gọi `subscribe()` thủ công.
2. Transaction manager tham gia trên **subscription context** và quản lý session/commit/abort.
3. Nếu ghi Outbox thất bại và lỗi **được propagate**, MongoDB transaction có thể rollback cả hai writes trong phạm vi hỗ trợ.
4. Nếu commit ACK mất, kết quả có thể **unknown**, nên API cần resolve theo `orderId/operationId`, không tạo IDs mới và retry mù.
5. Một transaction không tự ràng buộc việc broker nhận event hoặc Redis/Neo4j được update sau đó.

**Lưu ý mô hình:** `OrderDoc` và `OutboxDoc` bên trên là Java records minh họa payload. Một hệ hoàn chỉnh phải thêm Spring Data mapping/schema, bean/config và request validation; không coi đoạn này là chương trình độc lập có thể chạy khi chưa cấu hình MongoDB và collections.

### 8.4. Vì sao không song song hóa trong cùng MongoDB transaction?

Phản mẫu:

```java
return Mono.when(
    template.insert(order, "orders"),
    template.insert(outbox, "outbox")
).as(mongoTx::transactional);
```

Đoạn trên có thể làm hai operations chạy **đồng thời trong cùng transaction/session**, điều MongoDB driver/transaction API **không hỗ trợ theo cách an toàn**. Nên **xâu chuỗi tuần tự**:

```java
return template.insert(order, "orders")
    .then(template.insert(outbox, "outbox"))
    .as(mongoTx::transactional);
```

`then` và `flatMap` duy trì sự phụ thuộc khi cần; không chỉ vì reactive là non-blocking mà mọi thao tác cùng session đều được phép chạy concurrent.

### 8.5. Session thủ công không nên rò vào application service

MongoDB Reactive Streams Driver có `ClientSession` và API transaction thấp hơn. Nếu Spring đang quản lý transaction, repository/template cần tham gia session do transaction manager ràng buộc. Không đồng thời gọi một raw driver method **không truyền session** và giả định nó thuộc transaction đó.

Nếu bắt buộc tự quản lý `ClientSession`, cần:

- Acquire khi subscribe và close sau complete/error/cancel.
- Truyền đúng session vào **mọi** operation transaction.
- Commit/abort theo contract reactive driver và xử lý transient/unknown errors.
- Không chia sẻ session giữa các concurrent subscriptions.
- Tránh retry callback chứa side effects ngoài MongoDB.

Ưu tiên dùng transaction manager/framework đã kiểm thử thay vì tự viết coordinator và cleanup một cách tùy tiện.

### 8.6. Đọc nhất quán bên trong và bên ngoài transaction

Transaction MongoDB cung cấp tính chất theo read/write concern và isolation semantics được cấu hình; không mặc định một `ReactiveMongoRepository.findById()` bên ngoài transaction có cùng snapshot với các writes bên trong.

Khi transaction commit, **đừng phát Kafka event trước commit** chỉ vì đã phát `onNext` một `OrderDoc` được insert. Outbox relay nên đọc **sự kiện đã commit**; subscriber callback `doOnNext(sendKafka)` trước commit có thể phát event của giao dịch cuối cùng rollback.

## 9. Neo4j reactive: Driver, Session, Transaction và graph scope

### 9.1. Phân biệt Driver với Session

Trong Neo4j Java Driver:

- **Driver** là đối tượng cấp cao, thread-safe và quản lý connection pool; thường tái sử dụng suốt vòng đời ứng dụng.
- **Session** xác định bối cảnh database/routing và phạm vi query; thường **ngắn hạn** và không chia sẻ đồng thời giữa nhiều request.
- **Transaction** có commit/rollback trong phạm vi Neo4j database tương ứng; không bao trùm Redis/Cassandra/MongoDB.
- **Reactive result stream** có thể phát các records theo demand; session/transaction phải còn hợp lệ cho tới khi đã consume hoặc kết thúc stream.

Neo4j Driver qua các thế hệ có tên APIs reactive như `rxSession` hoặc `reactiveSession` và các phương thức trả `Publisher` khác nhau. Không copy đoạn code dùng `RxSession` đời cũ vào driver mới mà chưa kiểm tra bản tương thích.

### 9.2. Ưu tiên Spring Data Neo4j reactive infrastructure

Khi dùng Spring Data Neo4j reactive, có thể sử dụng:

- `ReactiveNeo4jRepository` cho CRUD entity phù hợp.
- `ReactiveNeo4jClient` để chạy Cypher có tham số và trả projection nhỏ.
- Reactive Neo4j transaction manager khi được cấu hình hỗ trợ; chọn đúng manager nếu ứng dụng cũng có MongoDB reactive.

Ví dụ query có tham số:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

record FollowResult(String fromUid, String toUid) {}

final class GraphFollowWriter {
    private final ReactiveNeo4jClient client;

    GraphFollowWriter(ReactiveNeo4jClient client) {
        this.client = client;
    }

    Mono<FollowResult> follow(
            String tenantId, String fromUid, String toUid) {
        return client.query("""
            MATCH (a:User {tenantId:$tenant, uid:$from})
            MATCH (b:User {tenantId:$tenant, uid:$to})
            WHERE a <> b
            MERGE (a)-[:FOLLOWS]->(b)
            RETURN a.uid AS fromUid, b.uid AS toUid
            """)
            .bind(tenantId).to("tenant")
            .bind(fromUid).to("from")
            .bind(toUid).to("to")
            .fetchAs(FollowResult.class)
            .mappedBy((typeSystem, record) ->
                new FollowResult(
                    record.get("fromUid").asString(),
                    record.get("toUid").asString()))
            .one();
    }
}
```

Ví dụ giả định constraints/indexes trên `User(tenantId,uid)` phù hợp với business identity. `MERGE` là công cụ mô tả pattern không trùng trong trường hợp phù hợp, **không thay thế mọi uniqueness/concurrency constraints và idempotency**; cần test requests đồng thời. Kết quả empty có thể do một trong hai User không tồn tại, không nên giải thích mặc định là “người dùng không theo dõi”.

### 9.3. Transaction ở một graph command

Một service cần cùng transaction Neo4j để tạo hai relationships có thể compose hai queries **tuần tự**:

```java
// graphClient là ReactiveNeo4jClient đã inject.
// neo4jTx là TransactionalOperator dùng ReactiveNeo4jTransactionManager.
Mono<Void> graphUnit =
    writeUserToOrderRelationship(orderId, userId)
        .then(writeOrderToProductRelationship(orderId, productId))
        .then();

return graphUnit.as(neo4jTx::transactional);
```

Các method `write...Relationship` là abstractions minh họa, và query phải kiểm tra tenant/identity. Chú ý:

1. Mọi query dùng cùng Neo4j transaction infrastructure.
2. Transaction không được đóng **trước** khi các reactive query results đã được tiêu thụ/kết thúc theo contract.
3. Các thao tác trên cùng transaction/session nên **được xâu chuỗi** thay vì dùng `Mono.when` song song nếu driver/transaction API không hỗ trợ concurrency đó.
4. Một error ở query thứ hai phải propagate để manager rollback toàn unit, nếu nghiệp vụ yêu cầu cả hai cùng có hoặc cùng không.

### 9.4. Query stream lâu và connection pool

Giả sử `Flux<GraphNeighbor>` trả hàng triệu neighbors. Nếu subscriber đọc rất chậm, session/transaction có thể giữ database resources, cursor và connection lâu. Nên:

- Giới hạn số hop, số results và page size ở Cypher.
- Có deadline, backpressure và request cancellation.
- Không truyền một `Flux<Record>` phụ thuộc Session đã đóng ra ngoài resource scope.
- Trả DTO nhỏ, không full graph entity nếu không cần.
- Với job dài, dùng paging/checkpoint hoặc batch query phù hợp thay vì giữ một transaction mở hàng giờ.

### 9.5. Retry và transaction callbacks

Neo4j managed transaction functions ở các driver versions có retry behavior cho transient errors. Dù dùng Spring transaction manager hay raw driver, phải hiểu **callback/Publisher có thể được thực thi lại** theo cơ chế được chọn.

Không đặt các lệnh:

```text
sendEmail()
redis.incr("notificationCount")
chargeCreditCard()
```

bên trong một Neo4j transaction callback có khả năng chạy lại. Nếu graph commit thành công nhưng response mất, retry `CREATE` không có stable business ID/constraint có thể tạo duplicate relationship. Dùng deterministic operation IDs, unique keys, outbox/consumer và reconciliation.

## 10. Redis reactive: lệnh đơn nguyên tử, connection và TTL

### 10.1. Reactive Redis không có nghĩa một transaction liên kho

Spring Data Redis cung cấp `ReactiveRedisTemplate` và `ReactiveStringRedisTemplate`; underlying driver như Lettuce hỗ trợ I/O bất đồng bộ. Nhưng một pipeline:

```java
redis.opsForValue().set("cache:p-42", value)
    .then(neo4jWrite)
    .then(cassandraWrite);
```

**không phải** atomic transaction giữa Redis, Neo4j và Cassandra. Nếu Neo4j lỗi, Redis key đã có thể được cập nhật. Nếu Cassandra lỗi, hai bước trước đã có thể commit.

### 10.2. ReactiveStringRedisTemplate và TTL

```java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

final class ProductCache {
    private final ReactiveStringRedisTemplate redis;

    ProductCache(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<Boolean> cacheForFiveMinutes(
            String tenantId, String productId, String payload) {
        String key = "product:" + tenantId + ":" + productId;
        return redis.opsForValue()
            .set(key, payload, Duration.ofMinutes(5));
    }

    Mono<String> read(String tenantId, String productId) {
        String key = "product:" + tenantId + ":" + productId;
        return redis.opsForValue().get(key);
    }
}
```

`set(key,value,Duration)` có mục tiêu thiết lập giá trị và TTL trong một lệnh Redis phù hợp; nếu ứng dụng gọi `SET` rồi `EXPIRE` tách biệt, timeout/crash giữa hai lệnh có thể để lại key không hết hạn. Cần chuẩn hóa key/tenant và bảo vệ payload/TTL từ nguồn tin cậy.

Redis cache là **best effort projection** trong nhiều kiến trúc. Nếu MongoDB Order đã commit nhưng Redis cache update thất bại, không rollback MongoDB bằng tưởng tượng; dùng invalidation/refresh/TTL theo consistency contract.

### 10.3. SET NX với TTL cho lock/lease tạm thời

```java
Mono<Boolean> acquired = redis.opsForValue().setIfAbsent(
    "lease:tenant:t-7:job:sync",
    operationId,
    Duration.ofSeconds(30)
);
```

Đây là **lease tạm thời**, không phải distributed lock tuyệt đối đảm bảo correctness khi:

- Lease hết hạn trong lúc worker vẫn chạy.
- Worker khác lấy lại key và thực hiện tác vụ trùng.
- Redis failover/persistence thay đổi trạng thái lock.
- Network timeout khiến caller chưa biết SET NX đã thành công.

Nếu lease bảo vệ ghi bền vững, cần **fencing token/guard** ở resource có thẩm quyền hoặc operation ID + idempotency để ngăn worker cũ ghi sai sau khi lease mất hiệu lực. Không dùng Redis NX TTL một mình để bảo đảm exactly-once cho payment/order.

### 10.4. Redis Lua và MULTI/EXEC trong reactive context

Nếu cần “kiểm tra quota rồi trừ một đơn vị” trên **một số keys Redis**, có thể dùng **Lua script** hoặc giao dịch Redis theo giới hạn của engine, nhưng:

- MULTI/EXEC của Redis không có rollback SQL-style cho mọi lỗi runtime và không trở thành ACID với MongoDB.
- Trong Redis Cluster, những keys của một Lua script hoặc multi-key operation thường phải nằm **cùng hash slot** theo quy tắc cluster.
- Script phải được giới hạn thời gian/CPU, không chứa thao tác blocking dài.
- Mọi retry sau unknown outcome phải có operation ID/receipt nếu script không idempotent.
- Tính đúng của command phụ thuộc vào keys, loại dữ liệu, version và khả năng bị eviction/expiration.

Trong Spring Data Redis reactive, transaction support và connection binding không nhất thiết giống imperative `RedisTemplate`. Không chép nguyên mẫu `redisTemplate.setEnableTransactionSupport(true)` rồi coi reactive Redis operations tự cùng một transaction. Với command cần atomicity phức tạp, hãy dùng API/script được **phiên bản reactive client thực tế hỗ trợ** và integration test trên Redis standalone/cluster phù hợp.

### 10.5. Pipelining khác transaction

Pipelining giúp nhiều commands đang in flight/giảm round trips. **Một pipeline Redis gửi 10 lệnh không đồng nghĩa 10 lệnh được commit all-or-nothing**. Nếu dùng `Flux.flatMap(redisWrite, concurrency)`, các commands có thể hoàn thành khác thứ tự kỳ vọng và bị cancel giữa chừng.

Nếu thứ tự theo một key là bất biến nghiệp vụ, dùng `concatMap` hoặc per-key serialization/atomic script phù hợp, đồng thời hạn chế queue. Nếu yêu cầu bảo đảm bền vững, không phụ thuộc đơn thuần vào thứ tự các signals của một client subscription.

## 11. Cassandra asynchronous access: CqlSession khác transaction session

### 11.1. CqlSession là tài nguyên dài hạn

DataStax/Apache Cassandra Java Driver 4.x có `CqlSession` làm driver/session cấp cao, giữ các connection pools và metadata. Nó thường là **singleton managed bean**, thread-safe cho concurrent queries và được close khi application shutdown. Đây là **khác biệt quan trọng** với MongoDB `ClientSession` hoặc Neo4j per-request `Session`.

`CqlSession.executeAsync(statement)` trả một `CompletionStage<AsyncResultSet>`. Có thể bọc nó bằng Reactor để compose với application flow; việc bọc không thay consistency/transaction semantics của Cassandra.

### 11.2. Bọc executeAsync mà không eager-send trước subscription

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import reactor.core.publisher.Mono;

final class CassandraReactiveBridge {
    private final CqlSession session;

    CassandraReactiveBridge(CqlSession session) {
        this.session = session;
    }

    Mono<AsyncResultSet> execute(BoundStatement statement) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(session.executeAsync(statement)));
    }
}
```

`Mono.defer` đảm bảo `executeAsync` được gọi **khi có subscription**. Nếu viết:

```java
var future = session.executeAsync(statement);
Mono<AsyncResultSet> result = Mono.fromCompletionStage(future);
```

thì request đã có thể được gửi **trước subscription**, nên `Mono` chỉ quan sát một công việc async đã bắt đầu. Đây là khác biệt giữa **cold Publisher** và **eager asynchronous Future**.

### 11.3. Cancellation không chắc hủy write phía Cassandra

Nếu downstream cancel `Mono.fromCompletionStage(...)`, JVM có thể ngừng quan sát result hoặc thử cancel Future theo cách Reactor hỗ trợ, nhưng **không được suy rằng coordinator/replica đã hủy mutation**. Khi timeout một INSERT/UPDATE, phải dựa vào idempotent statement/key, conditional semantics hoặc đối chiếu trạng thái để retry an toàn.

### 11.4. Cassandra có consistency/LWT, không có transaction đa kho

Cassandra có lựa chọn **consistency levels**, idempotent statements, batched writes và **lightweight transactions (LWT)** như `INSERT IF NOT EXISTS` cho các bất biến cụ thể. Tuy nhiên:

- Một `CqlSession` không phải một transaction đang mở.
- Cassandra batch không tương đương MongoDB multi-document transaction với mọi semantics.
- LWT có chi phí latency/coordination và phạm vi giới hạn bởi partition/statement/schema.
- Không có ACID transaction tự động với MongoDB, Redis, Neo4j.
- Driver retry policies cần biết một statement có **idempotent** hay không; counters và conditional operations cần đánh giá riêng.

Ví dụ LWT:

```cql
INSERT INTO order_receipts (tenant_id, operation_id, order_id, status)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Kết quả điều kiện áp dụng cần được đọc từ response theo DataStax driver API, không coi mọi successful network response là row đã được chèn. Với `AsyncResultSet`, API như `wasApplied()` có thể cho biết conditional statement có được áp dụng hay không theo semantics của driver/statement.

### 11.5. Phân trang bất đồng bộ và tài nguyên

Cassandra async query có thể trả page đầu trước khi toàn bộ results được đọc. Một `AsyncResultSet` có phương thức lấy thêm page bất đồng bộ theo API driver. Nếu Java convert page đầu thành `Flux` rồi bỏ qua continuation, dữ liệu **bị cắt trang**; nếu fetch mọi page không giới hạn, có thể gây heap/network pressure.

Thiết kế cần:

- Page size và concurrency budget.
- Không gọi I/O khi không còn demand, nếu bridge hỗ trợ.
- Xử lý cancellation/timeout, lưu paging state phù hợp cho API.
- Tránh deserialize hàng triệu rows vào List.
- Giữ CqlSession lâu dài, không close mỗi page.

### 11.6. Spring Data Cassandra reactive

Spring Data Cassandra có các abstraction reactive (như `ReactiveCassandraTemplate`/reactive repositories ở các versions phù hợp). Chúng giúp expose `Mono/Flux` nhưng **không biến một chuỗi nhiều CQL writes thành transaction ACID** như reactive MongoDB.

Nếu Spring context có ReactiveMongoTransactionManager cho một chuỗi Mono mà bên trong gọi Cassandra reactive repository, Cassandra write vẫn ở ngoài MongoDB transaction trừ khi có một cơ chế khác được **thiết kế và xác minh riêng**. Dùng outbox/receipt/reconciliation cho workflow cross-store.

## 12. Backpressure, concurrency và pool exhaustion

### 12.1. Non-blocking không phải xử lý vô hạn requests

Reactive I/O giảm nhu cầu giữ một thread blocking trên mỗi request, nhưng database và mạng vẫn có giới hạn:

- Số sockets/connection pool đang mở.
- Số operations đồng thời mỗi database node/shard.
- CPU/heap và thời gian serialize/deserialize JSON/BSON/rows.
- MongoDB/Neo4j transaction slots, timeouts và locks.
- Redis command queue, event loop/server latency.
- Cassandra coordinator/partition hotspots và async request queue.

Một `Flux` có thể phát hàng triệu command nhanh hơn database xử lý. Nếu không có **demand/concurrency bounds**, chương trình có thể tăng heap, latency, timeout và retry storm thay vì tăng throughput.

### 12.2. flatMap(concurrency) là một hàng rào quan trọng

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<WriteReceipt> receipts = commands
    .flatMap(command -> writeToMongo(command), 16);
```

`commands` là `Flux<Command>`; `writeToMongo` trả `Mono<WriteReceipt>`. Số `16` **giới hạn số inner Publishers đang hoạt động đồng thời** trong operator, không phải lời hứa chỉ có 16 sockets hoặc bảo đảm database không quá tải. Driver/pool/retry có thể còn concurrency riêng; sizing phải dựa trên metrics và latency.

Để tránh một tenant noisy-neighbor chiếm toàn service, có thể có **quota/concurrency limit theo tenant**, nhưng không tạo hàng triệu labels hay một scheduler riêng cho mỗi user.

### 12.3. Khi cần thứ tự theo key

```java
Flux<WriteReceipt> serialized = commands
    .concatMap(command -> writeToMongo(command));
```

`concatMap` xử lý tuần tự trong **một subscription**, hữu ích nếu business yêu cầu các events theo đúng thứ tự nguồn. Nhưng dùng một `concatMap` toàn hệ có thể tạo head-of-line blocking: một event chậm làm nghẽn mọi users.

Các lựa chọn nâng cao:

1. Phân vùng Kafka/queue theo `(tenantId, aggregateId)` và xử lý tuần tự mỗi partition/group.
2. Giới hạn concurrency giữa các keys khác nhau.
3. Dùng revision guard để không phụ thuộc hoàn toàn vào arrival ordering.
4. Không bảo đảm global order xuyên nhiều partitions nếu không có coordinator/sequence riêng.

### 12.4. limitRate và buffer không chữa overload vĩnh viễn

```java
Flux<Command> bounded = commands
    .limitRate(64)
    .onBackpressureBuffer(1000);
```

`limitRate` điều chỉnh demand tới upstream hỗ trợ Reactive Streams; `onBackpressureBuffer(1000)` là một buffer có giới hạn minh họa, nhưng nếu producer thực sự phát nhanh hơn downstream lâu dài, buffer vẫn có thể đầy và phát lỗi hoặc tuân chính sách overflow. Không coi việc thêm buffer là giải pháp capacity vĩnh viễn.

Nếu nguồn dữ liệu là broker có khả năng pause/commit offsets, cần thực hiện backpressure tại **source boundary**. Một `Flux.create` tự đọc vô hạn trong background thread không nhất thiết dừng sản xuất chỉ vì downstream gọi `request(1)`.

### 12.5. Không chạy blocking driver trên event loop

Phản mẫu trong Spring WebFlux:

```java
public Mono<Product> getProduct(String id) {
    Product product = blockingRepository.findById(id);
    return Mono.just(product); // Blocking đã xảy ra trước Mono.
}
```

Điều này block thread gọi method; nếu đó là Netty event loop, throughput toàn ứng dụng có thể giảm mạnh. Nếu chưa có reactive driver/adapter, cô lập blocking work:

```java
import reactor.core.scheduler.Schedulers;

public Mono<Product> getProduct(String id) {
    return Mono.fromCallable(() -> blockingRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`boundedElastic` là **biện pháp chuyển tiếp có giới hạn**, không thay driver thành non-blocking và không cung cấp reactive transaction semantics cho repository blocking. Nó có giới hạn threads/queue; nếu requests vào nhanh hơn khả năng xử lý blocking I/O, vẫn cần rate limiting và capacity planning.

### 12.6. Không đẩy mọi tác vụ sang parallel scheduler

`Schedulers.parallel()` phù hợp với một số tác vụ CPU-bound ngắn. Nếu đưa socket I/O blocking, driver sync hoặc một phép phân tích CPU nặng kéo dài vào đó, có thể chặn worker threads. Ngược lại, driver reactive I/O vốn non-blocking thường không cần `publishOn(boundedElastic())` chỉ để “làm nó asynchronous”.

Một số operators như `map` chạy CPU synchronous theo signal, dù upstream non-blocking. Nếu deserialize BSON/JSON rất lớn, chạy regex nặng hoặc crypto trong `map`, bạn vẫn phải đo latency/event-loop stall và cân nhắc tách công việc/giới hạn đầu vào.

### 12.7. Pool exhaustion: triệu chứng và nguyên nhân

```text
Active DB connections gần max
Pending borrow requests tăng
p99 DB latency tăng
Timeouts tăng
Retries tăng
 -> Pending requests tăng thêm
```

Nguyên nhân có thể là:

- Stream/transaction không đóng khi cancel.
- Giữ cursor quá lâu hoặc chờ subscriber chậm.
- Transaction bao gồm network calls tới service khác.
- Dùng quá nhiều `flatMap` inner operations.
- Retry cùng lúc trên hàng nghìn requests.
- Một hot partition/key khiến một số operations chậm bất thường.

**Không chỉ tăng pool size** nếu server database đã quá tải; tăng số connections có thể làm contention tệ hơn. Hãy xem active/idle/pending, duration, error types và workload distribution.

## 13. Retry, timeout và transaction scope: đặt operator ở đâu?

### 13.1. Retry là re-subscribe

Một pipeline:

```java
Mono<Receipt> operation = commandWriter.execute(command)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
                3, java.time.Duration.ofMillis(100))
            .jitter(0.5)
            .filter(this::isRetryable)
    );
```

`isRetryable(Throwable)` là hàm phân loại lỗi do ứng dụng cài đặt theo datastore/driver. `retryWhen` **resubscribe** nguồn; với cold Publisher thông thường, code ghi có thể chạy lại. Điều này khác với “chờ thêm rồi đọc cùng response”.

Do đó:

- Tạo `commandId/orderId` **trước** các retry attempts và giữ nguyên.
- Không đặt `UUID.randomUUID()` trong mỗi `Mono.defer` khi nó thay identity nghiệp vụ.
- Không retry lỗi validation, authorization hoặc conflict business vô điều kiện.
- Retry transient errors có deadline/budget và quan sát attempt count.
- Khi **outcome unknown**, phải resolve/idempotency chứ không chỉ dựa vào error class.

### 13.2. Retry bên trong và bên ngoài transaction

Hai cách có behavior khác:

```java
// A: Transactional unit được hoàn tất trước retryWhen;
// mỗi re-subscription có thể tạo transaction attempt mới.
Mono<Receipt> a = writeUnit(command)
    .as(mongoTx::transactional)
    .retryWhen(retryPolicy);

// B: retryWhen nằm trong transactional Publisher;
// có thể retry bước nào đó trong cùng context transaction,
// không tương đương một transaction mới.
Mono<Receipt> b = writeUnit(command)
    .retryWhen(retryPolicy)
    .as(mongoTx::transactional);
```

**A** thường rõ nghĩa hơn nếu muốn retry **toàn bộ transaction** sau một lỗi transient đã phân loại an toàn: mỗi subscription phải bắt đầu unit of work mới và reconcile unknown commits khi cần. **B** có thể retry bên trong transaction đã bị đánh dấu lỗi hoặc trạng thái không còn hợp lệ, đặc biệt nếu driver/transaction đã abort. Không chọn B chỉ vì có ít code hơn.

Lưu ý: thứ tự subscription và lệnh được thực thi còn phụ thuộc transaction manager và API. Phải test trực tiếp loại lỗi mà driver phát ra. Với MongoDB, có các nhãn transient transaction error/unknown transaction commit result trong những điều kiện cụ thể; không coi mọi lỗi mạng là an toàn để replay toàn transaction.

### 13.3. Không retry một phần transaction làm mất bất biến

Giả sử một transaction:

```text
1. INSERT Order
2. INSERT OutboxEvent
3. COMMIT
```

Nếu chỉ retry bước 2 trong khi bước 1 có outcome không xác định, có thể tạo trạng thái không hợp lệ. Nên xác định rõ **unit of retry** là logical command và transaction, hoặc dùng receipt để nhận diện đã hoàn tất. Không trộn retry ở SDK, repository, service và HTTP gateway mà không biết tổng attempts.

### 13.4. Timeout + retry có thể sinh zombie work

Một request HTTP timeout rồi subscriber mới retry trong khi request cũ ở database vẫn đang hoàn tất có thể dẫn tới hai writes cạnh tranh. Việc cancel tín hiệu client **không phải fencing token**.

Nếu workflow dùng lease hoặc lock tạm thời:

- Gắn **operation ID** ổn định.
- Có fencing token/version ở resource được ghi.
- Không để worker cũ commit state đã hết quyền sau khi worker mới chạy.
- Nếu không thể hủy side effect, phải thiết kế dedup/compensation.

### 13.5. onErrorResume cần đặt sau transaction khi biến lỗi thành HTTP response

Ví dụ:

```java
return orderWriter.create(command)
    .onErrorResume(DuplicateOrderException.class,
        error -> resolveExistingReceipt(command.operationId()))
    .onErrorMap(this::toPublicError);
```

Nếu `orderWriter.create()` đã chứa transaction và chỉ hoàn tất sau commit/rollback semantics đúng, tầng API có thể chuyển một số lỗi thành domain response. Nhưng `resolveExistingReceipt` phải đọc dữ liệu có thẩm quyền để phân biệt duplicate thành công với conflict; không mặc định mọi duplicate đều thành công.

**Không nuốt lỗi ghi outbox bên trong transaction** rồi trả `Mono.empty()`, vì manager có thể coi stream đã hoàn tất thành công và commit phần việc còn lại.

## 14. Quy tắc nhất quán và transaction giữa bốn kho

### 14.1. Bốn kho có bốn loại bảo đảm

| Kho | Công cụ bất đồng bộ phổ biến | Bảo đảm giao dịch/atomicity chủ yếu | Giới hạn cần nhớ |
|---|---|---|---|
| MongoDB | ReactiveMongoTemplate/Repository, reactive driver | Single-document atomicity và multi-document transaction trên topology hỗ trợ | Transaction/session scope, read/write concerns, không bao trùm kho khác |
| Redis | ReactiveRedisTemplate/Lettuce | Atomic command, Lua hoặc MULTI/EXEC trong phạm vi Redis hỗ trợ | Không SQL rollback; TTL/failover; không distributed ACID |
| Cassandra | CqlSession.executeAsync, reactive template/repository | Atomicity/consistency theo row/partition/statement, LWT cho conditional invariants | Không giả định general multi-partition ACID transaction |
| Neo4j | ReactiveNeo4jClient/Repository, reactive driver | Graph transaction trong Neo4j database | Session/transaction lifecycle, retry, không bao trùm MongoDB/Redis/Cassandra |

**Thứ tự gọi API** không tự tạo atomicity giữa các kho, kể cả khi các bước được compose trong một Reactor chain.

### 14.2. Mono.when không phải two-phase commit

```java
return Mono.when(
    mongoWriter.writeOrder(order),
    redisWriter.invalidateCache(order.id()),
    cassandraWriter.insertAudit(order),
    neo4jWriter.addOrderEdge(order)
);
```

Pipeline trên có thể chạy đồng thời nhiều writes. Nếu một Publisher lỗi, Reactor có thể cancel các Publisher còn lại theo semantics của operator, nhưng **cancellation không hủy được những side effects đã commit**. Kết quả có thể là:

```text
MongoDB  -> Order committed
Redis    -> Cache invalidated
Cassandra-> Audit not written
Neo4j    -> Edge committed
Mono.when -> onError
```

Do đó `Mono.when` không phải “giao dịch 4 kho”. Nên dùng source transaction + outbox và consumers idempotent.

### 14.3. Transaction trong MongoDB + outbox

Một sơ đồ kiến trúc:

```mermaid
flowchart TD
    A[HTTP Order command] --> B[Stable operation ID]
    B --> C[MongoDB reactive transaction]
    C --> D[Order + OutboxEvent]
    D --> E[Commit / resolve unknown outcome]
    E --> F[Outbox relay]
    F --> G[Redis cache invalidation]
    F --> H[Neo4j graph projection]
    F --> I[Cassandra audit projection]
    G --> J[Retry / reconcile]
    H --> J
    I --> J
```

Outbox relay có thể redeliver event; consumers phải:

- Dùng event ID và revision để chống duplicate.
- Có stable key và conditional/uniqueness guard phù hợp ở từng kho.
- Có chính sách replay/out-of-order và DLQ.
- Chỉ checkpoint sau khi outcome đã được xử lý bền vững.
- Có reconciliation job để sửa projection bị bỏ sót.

### 14.4. Mô hình trạng thái nhận lệnh

Một receipt nghiệp vụ có thể có:

```text
operationId    = op-20261129-42
aggregateId    = order-o-42
status         = IN_PROGRESS | COMPLETED | REJECTED
payloadHash    = SHA256(canonical command)
sourceRevision = 7
updatedAt      = source timestamp
```

Quy tắc:

1. Reuse cùng operation ID với **payload khác** phải bị từ chối.
2. Thao tác đã COMPLETED có thể trả kết quả đã lưu.
3. Thao tác đang IN_PROGRESS cần chính sách lease/recovery, không chạy lại vô hạn.
4. Lỗi timeout không rõ phải query receipt/source để resolve.
5. Receipt retention phải lớn hơn cửa sổ retries/replay được hợp đồng công bố.

Nếu các fields trên ở Redis có TTL, cần hiểu nó có thể bị expire/evict và **không tự đủ** làm receipt có độ bền cao cho lệnh tài chính.

### 14.5. Khác biệt consistency của projection

Ví dụ:

```text
MongoDB Order = CREATED (committed at T0)
Redis cache   = old value until T0+1s
Neo4j edge    = absent until T0+3s
Cassandra log = visible according to CL at T0+2s
```

Đó có thể là trạng thái **hợp lệ** nếu hệ định nghĩa eventual consistency/lag SLA cho các projections. Nhưng nếu API trả `ORDER_NOT_FOUND` dựa riêng trên Neo4j edge còn thiếu, sẽ nhầm “projection lag” với “Order không tồn tại”. Hãy lấy quyết định nghiệp vụ từ source of truth và mô tả độ mới của read models.

### 14.6. Khi nào cần saga/compensation?

Với workflow có nhiều nguồn dữ liệu **đều là authoritative cho một phần** (ví dụ Order ở MongoDB, payment provider ngoài, inventory Cassandra), outbox projection đơn thuần chưa giải quyết invariant xuyên hệ. Có thể cần **saga**:

```text
CREATE_ORDER -> RESERVE_STOCK -> CHARGE_PAYMENT -> CONFIRM_ORDER
                     |                  |
                  rollback/          refund/
                  release           compensate
```

Các bước phải có:

- Command IDs/idempotency keys.
- State machine rõ ràng và logs bền vững.
- Retry budget, timeout, confirmation/correction.
- Compensation semantics (không phải rollback ACID).
- Observability cho stuck states và manual reconciliation.

Reactive pipeline là **cách tổ chức I/O**, không phải một giao thức giao dịch phân tán. 

## 15. Streaming, cursor và ranh giới HTTP request

### 15.1. Đừng trả stream gắn với session đã đóng

Một endpoint có thể muốn trả:

```java
Flux<EventDto> readEvents(String tenantId, String userId);
```

Nếu query từ MongoDB/Cassandra/Neo4j trả cursor lazy, phải **giữ tài nguyên hợp lệ trong suốt lúc stream được tiêu thụ**, không chỉ trong lúc method `readEvents` return. Với Spring-managed reactive repository/template, driver/framework có thể quản lý cursor theo Publisher; với raw session/cursor, dùng `usingWhen` hoặc API lifecycle đúng.

Nếu endpoint trả stream lâu:

- Có thể giữ connection/cursor nhiều phút.
- Client có thể đọc rất chậm hoặc ngắt kết nối.
- Authentication/authorization có thể thay đổi trong lúc streaming.
- Pool bị cạn nếu mỗi client giữ một transaction mở quá lâu.

Với danh sách lớn, **phân trang có cursor/checkpoint** thường phù hợp hơn một transaction/cursor mở suốt phiên người dùng.

### 15.2. Không chạy một transaction xuyên thời gian người dùng đọc HTTP stream

Giả sử endpoint trả 10.000 records trong một `Flux`, và HTTP client nhận 1 item/s. Nếu transaction chỉ commit khi toàn bộ Publisher hoàn tất, transaction có thể kéo dài **hàng giờ**, giữ locks/snapshot/resources và tăng nguy cơ timeout.

Một số lựa chọn:

1. Query trả DTO/page nhỏ với transaction read ngắn.
2. Tạo snapshot/materialized read model cho báo cáo.
3. Dùng paging state/cursor có giới hạn tồn tại theo API.
4. Nếu cần read consistency mạnh qua nhiều trang, xác định giao thức snapshot/continuation riêng, không coi từng HTTP request là cùng một database transaction.

### 15.3. Cursor không phải List

Phản mẫu:

```java
Mono<List<EventDto>> all = repository.findAllByTenantId(tenantId)
    .collectList();
```

Nếu tenant có 20 triệu events, `collectList()` có thể gây OOM, dù database driver phát items non-blocking. Reactive streaming **không tự tiết kiệm memory** khi downstream gom mọi phần tử.

Ưu tiên:

- `take(maxResults)` với semantics query được giới hạn ở database.
- `buffer(100)` nếu xử lý chunk thực sự cần thiết, kèm bounded concurrency.
- Page API có deadline và cursor.
- Export jobs ghi ra durable sink theo từng chunk, không tạo một List toàn dataset.

### 15.4. Dữ liệu thay đổi giữa các trang

MongoDB, Cassandra, Neo4j và Redis có pagination semantics khác nhau. Nếu giữa page 1 và page 2 có insert/delete:

- Offset-based pagination có thể duplicate/skip.
- Continuation token/cursor của driver không nhất thiết là snapshot bất biến.
- Transactional snapshot có chi phí và giới hạn thời gian.
- Một token bị expired/invalid phải được xử lý minh bạch.

Định nghĩa API contract: “latest eventually consistent list” hay “snapshot đúng thời điểm”, các field sort/tie-breaker và tuổi cursor. **Không hứa exactly-once page traversal chỉ vì dùng Flux**.

### 15.5. Cancellation khi HTTP disconnect

Khi client disconnect, server có thể cancel response Publisher. Những thao tác đã gửi đến database vẫn có thể hoàn tất. Với read-only query, tài nguyên cần được cleanup; với write transaction, phải có timeout/rollback policy và idempotency/unknown outcome resolution. Với outbox relay/consumer dài hạn, **đừng liên kết công việc bền vững với lifecycle ngắn của HTTP connection** nếu nghiệp vụ yêu cầu tiếp tục sau disconnect.

## 16. Observability và quản lý lỗi vận hành

### 16.1. Ghi nhận trạng thái chứ không chỉ thời gian request

| Nhóm quan sát | Chỉ số/câu hỏi |
|---|---|
| Client pools | Active/idle connections, pending borrows, pool timeout, connection lifetime |
| Reactive stream | Subscriptions, cancellations, errors, completion, in-flight operations |
| Transactions | Begun, committed, rolled back, commit failures, unknown outcomes, duration |
| Session cleanup | Sessions opened/closed, close errors, resources retained unexpectedly |
| Backpressure | Buffer depth, overflow, paused sources, hot producers, demand saturation |
| Retry | Attempts by reason, cumulative latency, retry budget exhaustion |
| MongoDB | Transaction duration, conflicts, driver pool, replica set health |
| Redis | Latency, command queue, connection/failover, eviction/expiration |
| Cassandra | In-flight requests, coordinator latency, timeout, LWT contention |
| Neo4j | Active transactions, pool wait, query time, page cache/DB hits |
| Cross-store | Outbox lag, queue age, DLQ, projection revision lag, reconciliation failures |

Không dùng một metric nhãn `userId`/`operationId` cho mỗi request: cardinality sẽ bùng nổ và có nguy cơ rò dữ liệu. Sử dụng labels ít cardinality như service, datastore, operation type, error class, tenant tier và sampling trace IDs theo chính sách.

### 16.2. Transaction duration và connection pool có quan hệ

Một ước tính theo **Little's Law**:

\[
\text{average in-flight operations}
\;\approx\;
\text{arrival rate per second}\times
\text{average operation duration in seconds}.
\]

Ví dụ 500 requests/s với thời gian giữ connection trung bình 0,1 giây có thể cần cỡ 50 operations in flight theo mô hình ổn định. Nếu latency tăng lên 0,5 giây, con số ước tính tăng lên 250. **Không lấy ví dụ làm công thức xác định cứng pool size**, vì request mix, multiplexing, server processing, percentiles, timeouts và concurrency per connection còn khác nhau.

Việc giữ transaction trong lúc gọi HTTP ngoài có thể tăng duration rất nhiều so với chính database I/O. Rút ngắn transaction scope thường quan trọng hơn tăng pool size.

### 16.3. Runbook khi pool cạn

1. Xác định datastore nào và resource type nào: Mongo session, Neo4j session, Redis connections hay Cassandra driver pool.
2. Đo active/pending/idle, request in-flight, timeout và cancellation.
3. Tìm các transaction/cursor tồn tại quá lâu.
4. Kiểm tra `collectList()` trên stream lớn, `flatMap` concurrency và queue không giới hạn.
5. Kiểm tra `subscribe()` thủ công hoặc `usingWhen` thiếu cleanup error/cancel.
6. Nếu có blocking call trên event loop, cô lập và đo tác động.
7. Giảm upstream concurrency, tạm dừng consumer/broker khi cần.
8. Kiểm tra server database có đang quá tải/hot partition không.
9. Khôi phục theo thứ tự: giảm lỗi/retries, queue lag, p99, active sessions.
10. Bổ sung failure injection test để phát hiện đường leak trước rollout tiếp.

**Không chỉ tăng pool size trong sự cố**: số connections nhiều hơn có thể tăng server contention và làm downtime kéo dài.

### 16.4. Runbook khi transaction “thành công” nhưng dữ liệu sai

Một dấu hiệu:

```text
HTTP 200, MongoDB Order tồn tại,
nhưng OutboxEvent thiếu hoặc Neo4j/Redis chưa được update.
```

Kiểm tra:

- Outbox có thật sự nằm trong **cùng MongoDB transaction** không?
- Có `onErrorResume(Mono.empty())` che lỗi outbox không?
- Có một `subscribe()` riêng làm audit write không?
- Có ReactiveTransactionManager đúng loại và publisher được Spring proxy quản lý không?
- Có một raw driver API không tham gia session của transaction không?
- Có cần đợi asynchronous projection, hay business contract đã hứa đồng bộ quá mức?
- Có event replay/out-of-order hoặc idempotency receipt sai không?

Đừng kết luận “Reactor mất dữ liệu”; trước hết xác minh transaction scope và các đường write thực tế.

### 16.5. Runbook khi một timeout làm tạo duplicate

1. Tìm logical operation ID và toàn bộ attempts.
2. Xác định timeout xảy ra ở client, proxy, driver hay server.
3. Xem server đã commit/ack ở thời điểm nào nếu có telemetry.
4. Kiểm tra retries có tạo UUID/new key hoặc lặp non-idempotent update không.
5. Đọc receipt/source-of-truth theo business key; không sửa dữ liệu từ cache stale.
6. Thêm uniqueness/conditional guard và dedup cho event consumers.
7. Kiểm thử tình huống ACK lost sau commit, không chỉ timeout trước khi gửi request.

Kết quả chưa xác định nên được biểu diễn rõ trong logs/state machine, không ép thành `FAILED_NOT_APPLIED` khi thiếu bằng chứng.

### 16.6. Shutdown phải có thứ tự

Khi ứng dụng dừng:

```text
1. Ngừng nhận jobs/HTTP writes mới khi có thể.
2. Pause upstream/broker và stop scheduling new subscriptions.
3. Cho in-flight operations thời gian hoàn tất trong deadline.
4. Cancel/release streams còn lại theo policy.
5. Flush/checkpoint durable outbox/retry queues theo contract.
6. Đóng client pools/Drivers/CqlSession khi không còn operations.
```

Nếu đóng `MongoClient` hoặc `Neo4j Driver` trước khi active streams hoàn tất, chúng có thể lỗi và tạo unknown outcomes. Không hứa mọi request sẽ hoàn tất nếu pod bị SIGKILL/crash; outbox/idempotency/recovery phải xử lý cả trường hợp không graceful.

## 17. Bảo mật trong ngữ cảnh session và tracing bất đồng bộ

### 17.1. Không trộn tenant giữa các subscriptions

Một request thuộc tenant A không được dùng MongoDB/Neo4j session giữ state của tenant B. Những phản mẫu:

```java
static String currentTenant;           // Sai: shared mutable.
static Object currentTransaction;       // Sai: shared state.
static ThreadLocal<String> TENANT = new ThreadLocal<>(); // Dễ sai khi thread hop.
```

Thay bằng **principal đã được xác thực**, tham số tenant tường minh, Reactor Context của security infrastructure theo contract và query filters/permissions ở từng datastore. Một singleton Driver/CqlSession có thể dùng chung, nhưng **transaction state hoặc tenant-specific authorization context** không thể chia sẻ vô điều kiện.

### 17.2. Không đặt secrets và raw payload vào Context/log

Reactor Context, MDC và tracing baggage **không phải kho chứa secret**. Không lưu toàn JWT, password, API key, raw payment payload hoặc customer PII. Khi log lỗi session/transaction, redaction connection strings và bind parameters theo chính sách.

### 17.3. Timeout/rollback không phải thu hồi quyền

Nếu user bị thu hồi quyền trong lúc một long-running stream đang mở, transaction đã đọc dữ liệu hoặc cursor còn tồn tại có thể đã giữ kết quả. Với tài nguyên nhạy cảm cần:

- Giới hạn thời gian streams.
- Kiểm tra authorization trước mỗi thao tác quan trọng.
- Không cache permission quá lâu.
- Giao thức revocation và auditing theo business requirements.

Hủy một HTTP response không bảo đảm dữ liệu đã bị xóa khỏi caches, audit logs hoặc projections. Transaction lifecycle và privacy deletion là hai vấn đề riêng.

## 18. Kiểm thử resource lifecycle, context, transaction và cancellation

Một test chỉ assert kết quả `onNext` không đủ. Cần kiểm tra **tài nguyên đã release**, lỗi cleanup có được propagate, transaction có rollback, retry có nhân side effects và downstream cancellation có gây leak không.

### 18.1. StepVerifier cho complete + cleanup

Thư viện `reactor-test` có `StepVerifier` để kiểm tra signals của Publisher. Ví dụ tự chứa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ResourceLifecycleTest {
    @Test
    void closesOnceAfterSuccessfulStream() {
        AtomicInteger opened = new AtomicInteger();
        AtomicInteger closed = new AtomicInteger();

        Flux<String> stream = Flux.usingWhen(
            Mono.fromSupplier(() -> {
                opened.incrementAndGet();
                return "session-1";
            }),
            session -> Flux.just("a", "b"),
            session -> Mono.fromRunnable(() ->
                closed.incrementAndGet()),
            (session, failure) -> Mono.fromRunnable(() ->
                closed.incrementAndGet()),
            session -> Mono.fromRunnable(() ->
                closed.incrementAndGet())
        );

        StepVerifier.create(stream)
            .expectNext("a", "b")
            .verifyComplete();

        assertEquals(1, opened.get());
        assertEquals(1, closed.get());
    }
}
```

Trong test này resource chỉ là một String marker. Mục tiêu là kiểm tra **cấu trúc usingWhen**, không giả lập MongoDB transaction. Với driver thật phải đo connection/session và kiểm tra thực tế trong integration test.

### 18.2. Kiểm thử error branch

```java
Flux<String> stream = Flux.usingWhen(
    resourceFactory.open(),
    session -> session.readKeys()
        .concatWith(Mono.error(
            new IllegalStateException("injected failure"))),
    AsyncSession::closeAsync,
    (session, failure) -> session.closeAsync(),
    AsyncSession::closeAsync
);
```

Giả sử `resourceFactory` trả session có instrumentation. Test cần xác nhận:

1. Upstream phát lỗi như đã bơm vào.
2. Cleanup error branch được gọi **đúng session**.
3. Session không bị leak sau khi operation kết thúc.
4. Nếu cleanup cũng lỗi, exception cuối cùng được ghi nhận/alert đúng (không nuốt cả lỗi gốc).

Không dùng `onErrorResume(Mono.empty())` toàn pipeline trong test rồi coi `verifyComplete()` là bằng chứng write đã thành công.

### 18.3. Kiểm thử cancel

Với một stream nhiều items:

```java
Flux<String> first = keyReader.readKeys(factory)
    .take(1);

StepVerifier.create(first)
    .expectNextCount(1)
    .verifyComplete();
```

`take(1)` có thể hủy upstream sau item đầu; test phải quan sát cleanup cancellation bằng instrumentation/connection pool và **chờ xác nhận cleanup async nếu nó hoàn tất sau tín hiệu cancel**. Không assert mù rằng `closeAsync` đã hoàn tất tức thì ở mọi driver.

Tạo thêm test subscriber chủ động cancel trước first element; kiểm tra session/transaction được release và không có cursor giữ lâu hơn ngân sách.

### 18.4. Context đi qua scheduler switch

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ContextTest {
    @Test
    void tenantComesFromSubscriberContext() {
        Mono<String> result = Mono.deferContextual(view ->
                Mono.just(view.get("tenantId")))
            .publishOn(Schedulers.parallel())
            .contextWrite(Context.of("tenantId", "t-7"));

        StepVerifier.create(result)
            .expectNext("t-7")
            .verifyComplete();
    }
}
```

Test cho thấy Reactor Context không đòi **cùng Java thread** để đọc dữ liệu, nhưng nó **không kiểm tra authorization**. Cần integration test với security principal thật và tenant-scoped database queries.

### 18.5. Virtual time cho backoff

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class RetryTest {
    @Test
    void retriesBoundedly() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                if (attempts.incrementAndGet() < 3) {
                    return Mono.error(
                        new IllegalStateException("transient"));
                }
                return Mono.just("ok");
            }).retryWhen(Retry.fixedDelay(2, Duration.ofSeconds(1))))
            .thenAwait(Duration.ofSeconds(2))
            .expectNext("ok")
            .verifyComplete();

        org.junit.jupiter.api.Assertions.assertEquals(
            3, attempts.get());
    }
}
```

Đây là test **số lần subscribe/retry theo virtual clock**, không chứng minh retry một database write là an toàn. Hãy bổ sung operation ID cố định và tests có database để bảo đảm **không nhân side effect** khi response bị mất.

### 18.6. Ma trận transaction integration tests

| Test | Môi trường | Điều phải kiểm chứng |
|---|---|---|
| MongoDB commit hai writes | Replica set/sharded test phù hợp | Order và Outbox cùng tồn tại |
| MongoDB outbox insert lỗi | Transaction cùng session | Cả Order lẫn Outbox rollback hoặc logic đúng theo contract |
| MongoDB transaction cancellation | Timeout/disconnect có kiểm soát | Cleanup xảy ra, outcome được đối chiếu |
| MongoDB unknown commit ACK | Fault injection ngắt sau commit | Stable IDs/receipt, không tạo hai orders |
| Neo4j hai relationship writes | Neo4j test instance | Transaction tạo đủ hai hoặc rollback |
| Neo4j writer có cycle/supernode | Graph lớn đại diện | Stream có bounded results/timeout |
| Redis SET NX TTL | Redis test phù hợp | Hai writers không nhận lock cùng lúc trong điều kiện bình thường |
| Redis lease expires | Worker cũ chạy tiếp | Fencing/idempotency ngăn stale side effect |
| Cassandra LWT duplicate insert | Cassandra test instance | Một logical receipt được áp dụng, xử lý `wasApplied()` |
| Cassandra timeout | Điều khiển network | Unknown outcome không được coi chưa ghi |
| Cross-store MongoDB + Redis failure | Mongo commit, Redis unavailable | Outbox/replay sửa cache; không giả rollback Mongo |
| Two subscribers same Mono | Source cold có write | Hiểu duplicate executions, có business dedup |
| Pipeline with subscribe() inside | Fake/stub services | Test phát hiện side effect ngoài transaction |
| Wrong ReactiveTransactionManager | Multi-database Spring config | Transaction không được gán nhầm resource |
| Pool exhaustion | Nhiều Flux chậm/cancel | Bounded concurrency, cleanup và alert hoạt động |

### 18.7. Fake/mocks không chứng minh transaction semantics

Mock repository có thể trả `Mono.just(order)` dù không có MongoDB session. Test đó không cho biết transaction rollback hay session được bind đúng. MongoDB integration tests phải dùng topology có hỗ trợ transaction (ví dụ Testcontainers replica set phù hợp), Neo4j test dùng server/harness tương thích, Cassandra/Redis tests dùng những features tương ứng.

Đừng dùng một Redis mock rồi tuyên bố chứng minh lease/failover atomicity. Cũng đừng dùng Cassandra local fake rồi suy ra LWT under concurrent coordinators hoạt động giống production.

### 18.8. Test event-loop blocking

Với WebFlux/Netty, những call bất ngờ như:

```java
Thread.sleep(1000);
future.get();
mono.block();
synchronousDatabaseQuery();
```

trong reactive request path có thể chiếm event-loop thread. Dùng profiling/BlockHound trong test environment khi phù hợp (tương thích JVM/version), đo stalled event loops và thời gian scheduler. Không đợi đến khi production p99 tăng mới phát hiện một interceptor/logging callback đang thực hiện blocking I/O.

### 18.9. Test dựa trên invariant, không chỉ số lần onNext

Với một lệnh tạo Order, hãy assert:

```text
1 logical operationId
  -> at most 1 authoritative Order
  -> at most 1 committed OutboxEvent cho command
  -> eventual Redis/Neo4j/Cassandra projections đúng revision
  -> không có sessions/transactions bị leak
```

Nếu test chỉ `expectNextCount(1)`, nó không phát hiện Order đã bị tạo hai lần qua retries hoặc Redis counter bị tăng lặp.

## 19. Những lỗi thiết kế thường gặp

### 19.1. Vòng đời Publisher và cleanup

| Cách làm sai | Vì sao sai? | Cách khắc phục |
|---|---|---|
| Mở session trong method, đóng trong `finally` rồi trả `Mono` | Publisher có thể chạy sau khi session đã đóng | Acquire/release theo subscription bằng `usingWhen` hoặc transaction manager |
| Dùng `doOnComplete` để close | Không chạy trên error/cancel | Dùng resource scope đủ ba nhánh |
| Gọi `session.closeAsync().subscribe()` trong `doFinally` | Cleanup có subscription riêng, lỗi/ordering khó kiểm soát | Compose async cleanup bằng `usingWhen` |
| Dùng chung một MongoDB ClientSession cho mọi requests | Trộn transaction state, không an toàn concurrency | Session theo logical transaction |
| Đóng singleton MongoClient/CqlSession sau mỗi call | Pool churn, handshake và lỗi in-flight | Client/session cấp cao sống cùng ứng dụng |
| Dùng chung Neo4j Session từ static field | Race/resource lifecycle sai | Driver singleton, session ngắn hạn |
| Trả raw cursor sau khi đóng transaction | Stream cần resource nhưng resource hết hạn | Consume/stream trong resource scope |
| Dùng `collectList()` trên hàng triệu documents | OOM dù upstream reactive | Paging/streaming/bounded windows |
| Quên cancellation cleanup | Pool leak khi client disconnect/`take(1)` | Test complete/error/cancel |

### 19.2. Context và execution

| Cách làm sai | Hệ quả | Hướng sửa |
|---|---|---|
| Dùng `ThreadLocal` tùy ý giữ transaction trong reactive chain | Scheduler switch làm mất hoặc trộn state | Reactive transaction manager/Reactor Context |
| Dùng Reactor Context như cache lớn hoặc secret store | Memory/privacy, context propagation khó kiểm soát | Context nhỏ, immutable, controlled |
| Lấy tenant từ untrusted HTTP header rồi đặt vào Context | Cross-tenant access | Xác thực principal, domain authorization |
| Gọi `subscribe()` bên trong service | Tách work khỏi lifecycle/transaction | Compose Publisher và return |
| Gọi `block()` ở WebFlux event loop | Thread starvation và deadlock risk | Dùng reactive flow hoặc boundedElastic cho legacy blocking |
| Dùng `Mono.just(blockingCall())` | Blocking xảy ra trước khi có subscription | `fromCallable` + boundedElastic hoặc true reactive driver |
| Tưởng `publishOn` tạo database transaction | Không có commit/rollback | ReactiveTransactionManager/TransactionalOperator |
| Dùng `Mono.fromFuture(alreadyStartedFuture)` và gọi là cold | I/O chạy trước subscription | `Mono.defer` quanh lời gọi async |

### 19.3. Transaction, retry và dữ liệu

| Cách làm sai | Hệ quả | Hướng sửa |
|---|---|---|
| `@Transactional` trả `Mono` nhưng không có reactive transaction manager | Transaction behavior sai/không hoạt động | Config đúng manager và test transaction |
| Self-invocation tới method `@Transactional` | Spring proxy có thể không intercept | Gọi qua bean/proxy hoặc TransactionalOperator |
| Dùng `Mono.when` cho hai Mongo writes trong một transaction | Parallel operations trên session không được hỗ trợ | Chuỗi tuần tự bằng `then/flatMap` |
| `onErrorResume(Mono.empty())` che lỗi outbox | Order có thể commit thiếu event | Propagate lỗi bắt buộc đến manager |
| Cùng một `Mono` được subscribe hai lần mà không có dedup | Hai logical attempts, duplicate side effects | Stable IDs, transaction/idempotency receipts |
| Retry `$inc`, Redis INCR, Cassandra counter sau timeout | Có thể nhân side effect | Event ledger/conditional update |
| Tạo UUID mới trong mỗi retry | Một lệnh tạo nhiều Orders | Tạo ID trước retry, lưu receipt |
| Coi cancellation là rollback đã xác nhận | Có thể đã commit trên server | Unknown outcome resolution |
| Coi Cassandra `CqlSession` là Mongo transaction session | Nhầm lifecycle và ACID guarantee | Driver CqlSession singleton, LWT theo phạm vi |
| Coi Redis MULTI/EXEC như cross-store transaction | Partial cross-store state | Outbox/saga/reconciliation |
| Neo4j MERGE được coi là exactly-once của mọi workflow | Side effects ngoài graph vẫn trùng | Constraint, operation ID, consumer dedup |
| Một Spring `@Transactional` bao cả bốn kho | Không có distributed ACID tự động | Source of truth, outbox và saga khi cần |
| Retry bên trong transaction đã abort | Transaction không còn hợp lệ | Retry toàn transaction ngoài boundary, có guard |

### 19.4. Hiệu năng, vận hành và bảo mật

| Cách làm sai | Hệ quả | Hướng sửa |
|---|---|---|
| `flatMap` không giới hạn với traffic lớn | Pool saturation/OOM/retry storm | Giới hạn concurrency, queue, backpressure |
| Dùng `concatMap` toàn hệ cho mọi user events | Một key chậm làm nghẽn tất cả | Per-key ordering/partitioned processing |
| Buffer vô hạn và không pause broker | Memory tăng không giới hạn | Bounded queue + source backpressure |
| Tăng pool size để chữa database hot partition | Server càng nghẽn | Đo key distribution, capacity và latency |
| Giữ transaction mở khi gọi HTTP payment service | Transaction quá lâu, lock/pool contention | Saga + tách database transactions ngắn |
| Log toàn database URI hoặc JWT khi lỗi | Lộ secret/PII | Redaction, structured metrics, least privilege |
| Không theo dõi cleanup error/cancel | Leak chỉ xuất hiện dưới tải | Metrics terminal signal và resource counts |
| Đóng driver khi còn in-flight requests | Unknown write results tăng lúc shutdown | Graceful drain + durable recovery |

## 20. Bài tập thực hành

### Bài tập 1 — Phát hiện session đóng quá sớm

Cho code:

```java
Mono<String> load() {
    SessionHandle s = factory.open();
    try {
        return s.readOne();
    } finally {
        s.close();
    }
}
```

1. Giải thích thứ tự **assembly, return, close, subscribe**.
2. Dự đoán điều gì xảy ra khi `readOne()` là cold Publisher.
3. Viết lại với `Mono.usingWhen` và cleanup complete/error/cancel.
4. Viết `StepVerifier` kiểm tra session được đóng đúng một lần.
5. Thêm trường hợp `take(1)` và cancel trước khi có item.
6. Giải thích vì sao test giả với một `Mono.just("ok")` không chứng minh driver thật xử lý session đúng.

### Bài tập 2 — Spring reactive transaction: Order và Outbox

Hệ dùng MongoDB replica set:

```text
Order {
  orderId, tenantId, state, version
}
OutboxEvent {
  operationId, orderId, type, revision
}
```

1. Cấu hình `ReactiveMongoTransactionManager` và `TransactionalOperator`.
2. Viết method trả `Mono<OrderReceipt>` thực hiện insert Order rồi insert Outbox.
3. Không tự gọi `subscribe()` bên trong method.
4. Bơm lỗi Outbox insert, xác minh cả transaction rollback.
5. Thử `onErrorResume(Mono.empty())` bên trong transaction và giải thích nguy cơ.
6. Thử hai subscriptions vào cùng returned Mono; cần business key/constraint gì để không duplicate?
7. Nếu commit ACK bị mất, thiết kế read receipt theo operationId để resolve.

### Bài tập 3 — Context qua publishOn

Một request có tenantId và correlationId:

1. Dùng `Mono.deferContextual` đọc hai giá trị.
2. Thêm `publishOn(Schedulers.parallel())` giữa các bước.
3. Test với `StepVerifier` để xác nhận Context còn đúng.
4. Thử thay bằng `ThreadLocal` và nêu điều gì có thể sai.
5. Chỉ ra tenantId phải được kiểm tra với principal, không tin raw header.
6. Với `CompletableFuture` ngoài Reactor, giải thích khi nào cần context propagation bridge.

### Bài tập 4 — Cancellation và timeout

Giả sử:

```text
T1  MongoDB write gửi đi.
T2  Server có thể commit.
T3  HTTP client disconnect.
T4  Publisher bị cancel.
T5  User gửi lại cùng POST.
```

1. Vì sao `cancel` không phải xác nhận rollback?
2. Đề xuất operation ID và receipt.
3. Thêm `timeout(2s)` và driver timeout; nêu sự khác nhau.
4. Viết test fault injection làm mất ACK sau commit.
5. Nếu lệnh dùng `$inc`, vì sao retry nguy hiểm?
6. Thiết kế API trả outcome chưa xác định và cho client truy vấn trạng thái theo requestId.

### Bài tập 5 — Backpressure và hot key

Một Kafka consumer nhận 50.000 events/s, Cassandra chỉ xử lý được 10.000 writes/s khi payload hiện tại:

1. Viết pipeline dùng `flatMap(command -> write(command), 16)`.
2. Đo số in-flight requests và queue age.
3. Đề xuất cách pause partitions/không commit offset quá sớm.
4. Vì sao chỉ thêm `onBackpressureBuffer(1_000_000)` không giải quyết chênh lệch dài hạn?
5. Nếu một Cassandra partition key chiếm 80% traffic, nêu giải pháp bên cạnh việc tăng threads.
6. Nếu events cùng aggregate phải có thứ tự, dùng `concatMap` toàn hệ có nhược điểm gì?

### Bài tập 6 — Redis lease và fencing

Hai workers đồng thời muốn thực thi một nhiệm vụ đồng bộ:

1. Dùng `setIfAbsent(key, operationId, TTL)` để tạo lease.
2. Giả lập worker A treo lâu hơn TTL, worker B lấy lease mới.
3. Chứng minh cả hai có thể cùng nghĩ mình “đang sở hữu” trong một khoảng thời gian.
4. Đề xuất fencing/version guard ở nguồn có thẩm quyền.
5. Tạo rule release chỉ khi value vẫn là operationId của chủ cũ (thao tác atomic phù hợp), không xóa lease của người khác.
6. Giải thích vì sao Redis lease không biến MongoDB + Neo4j thành one transaction.

### Bài tập 7 — Cassandra async bridge

Với `CqlSession.executeAsync(BoundStatement)`:

1. Viết Java `Mono.defer(() -> Mono.fromCompletionStage(...))`.
2. So sánh với Future được tạo trước `Mono.fromCompletionStage(future)`.
3. Test subscription 0, 1, 2 lần và đếm số requests thực tế.
4. Với `INSERT ... IF NOT EXISTS`, đọc `AsyncResultSet.wasApplied()` đúng nghĩa.
5. Tạo timeout sau khi coordinator đã nhận lệnh, giải thích unknown outcome.
6. Thiết kế đọc nhiều pages mà không gom mọi row vào RAM.
7. Xác định vì sao không dùng CqlSession như một transaction-scoped object cần close mỗi request.

### Bài tập 8 — Neo4j graph writes trong transaction reactive

Một use case cần:

```text
(User)-[:PLACED]->(Order)-[:CONTAINS]->(Product)
```

1. Viết hai Cypher queries có tham số và business identity constraints.
2. Compose hai queries tuần tự trong một reactive transaction Neo4j.
3. Không gọi `Mono.when` để chạy hai writes song song trên cùng session transaction.
4. Bơm lỗi ở query thứ hai, verify rollback cả unit.
5. Simulate retry sau timeout, kiểm tra không tạo duplicate edges ngoài policy.
6. Cho Order nguồn chính ở MongoDB, giải thích tại sao transaction Neo4j vẫn không commit MongoDB.

### Bài tập 9 — Giao dịch xuyên bốn kho

Kiến trúc:

```text
MongoDB: Order + Outbox (authoritative)
Redis: Order cache
Cassandra: Audit event timeline
Neo4j: User-Order graph
```

1. Vẽ transaction boundary.
2. Chỉ ra điều gì sai nếu dùng `Mono.when` cho cả bốn writes.
3. Thiết kế outbox event và sourceRevision.
4. Định nghĩa idempotent consumer cho từng kho.
5. Khi Redis lỗi nhưng Neo4j thành công, hệ khôi phục như thế nào?
6. Khi Cassandra event đến sai thứ tự, lưu/tái dựng state ra sao?
7. Nếu Order bị xóa ở revision 8 nhưng revision 7 đến muộn, ngăn projection hồi sinh.
8. Thiết kế DLQ, checkpoint và reconciliation policy.

### Bài tập 10 — Blocking bridge và đo tài nguyên

Một service dùng synchronous MongoDB driver trong Spring WebFlux:

1. Chỉ ra lỗi của `Mono.just(syncClient.findById(...))`.
2. Sửa bằng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`.
3. Đo event-loop stall, boundedElastic queue và p99 latency.
4. Chuyển sang driver reactive thực sự, so sánh resource behavior.
5. Giải thích vì sao `boundedElastic` không tạo reactive MongoDB transaction tự động.
6. Đo số active Mongo clients/connections trước và sau sửa.

### Bài tập 11 — Chuẩn bị integration test suite

Lập ma trận ít nhất 12 cases gồm:

1. Complete cleanup.
2. Error cleanup.
3. Cancel cleanup.
4. Duplicate subscription.
5. Concurrent transaction conflict.
6. Unknown commit result.
7. MongoDB outbox rollback.
8. Neo4j graph rollback.
9. Redis lease expiry/fencing.
10. Cassandra LWT condition false.
11. Queue/backpressure under overload.
12. Multi-tenant Context isolation.

Với mỗi case, ghi rõ setup, cách inject lỗi, observable metrics, expected database state và cleanup evidence. Test phải chạy trên **topology đúng semantics**; mock-only không đủ chứng minh transaction correctness.

### Câu hỏi tự kiểm tra

1. Khác biệt giữa assembly và subscription là gì?
2. Một Publisher cold được subscribe hai lần có thể gây hai writes không?
3. Vì sao try-with-resources quanh method trả Mono dễ đóng session quá sớm?
4. `usingWhen` hỗ trợ những nhánh cleanup nào?
5. `doFinally` có tự await một cleanup Publisher không?
6. Vì sao cancellation không chứng minh mutation chưa đến database?
7. MongoClient có nên khởi tạo mỗi HTTP request không?
8. Vì sao CqlSession của Cassandra không có vòng đời giống MongoDB ClientSession?
9. Reactor Context khác ThreadLocal ở đặc tính nào?
10. Spring reactive transaction manager gắn transaction vào đâu?
11. `@Transactional` trả Publisher chưa subscribe đã commit chưa?
12. Tại sao `@Transactional` gọi qua self-invocation có thể không hiệu lực?
13. Vì sao `subscribe()` bên trong service làm vỡ transaction composition?
14. `onErrorResume(Mono.empty())` bên trong Mongo transaction có thể gây gì?
15. Vì sao không nên dùng `Mono.when` cho hai Mongo operations dùng cùng transaction?
16. Đặt `retryWhen` bên ngoài transaction khác đặt bên trong thế nào?
17. Vì sao lệnh Redis INCR retry sau timeout có thể sai?
18. SET NX với TTL bảo đảm được điều gì và không điều gì?
19. Cassandra LWT có thay thế multi-document ACID transaction không?
20. Neo4j Driver singleton khác Neo4j Session ở lifecycle nào?
21. `flatMap(concurrency)` hạn chế điều gì và không tự hạn chế điều gì?
22. Tại sao `collectList()` có thể làm OOM dù Flux non-blocking?
23. `publishOn` có biến sync driver thành reactive driver không?
24. Khi nào dùng `boundedElastic` là giải pháp chuyển tiếp?
25. Reactive cancellation có rollback Redis command đã thực thi không?
26. Vì sao transactional outbox phù hợp hơn dual-write?
27. Khi projection Neo4j chưa có edge, có thể kết luận MongoDB Order không tồn tại không?
28. Điều gì phải đo khi một connection pool cạn?
29. Tại sao source operationId phải ổn định qua retries?
30. Integration test cần chứng minh điều gì ngoài `StepVerifier.expectNextCount(1)`?

## 21. Checklist triển khai và kết luận

### 21.1. Quy trình thiết kế một thao tác bất đồng bộ có giao dịch

```mermaid
flowchart TD
    A[Business command + stable operation ID] --> B[Chọn source of truth / transaction scope]
    B --> C[Chọn driver/reactive API đúng datastore]
    C --> D[Client/Driver singleton và pool settings]
    D --> E[Resource acquisition theo subscription]
    E --> F[Compose operations, không tự subscribe]
    F --> G[Transaction boundary + version/condition guard]
    G --> H[Complete / error / cancel cleanup]
    H --> I[Retry budget, timeout, unknown outcome resolution]
    I --> J[Outbox / idempotent consumers cho cross-store]
    J --> K[Integration tests + metrics + runbooks]
```

### 21.2. Bảng kiểm tra tài nguyên

| Câu hỏi | Bằng chứng triển khai |
|---|---|
| Client/Driver cấp cao có được tái sử dụng đúng cách không? | Spring beans/lifecycle, pool metrics, shutdown hooks |
| Session/transaction được mở lúc nào? | Subscription-scoped acquisition, không eager trước khi subscribe |
| Ai đóng resource? | Owner rõ, usingWhen/transaction manager |
| Complete/error/cancel đều cleanup? | StepVerifier và leak integration tests |
| Có close async nào bị subscribe riêng? | Code review: không gọi subscribe trong doFinally |
| Có dùng ThreadLocal cho transaction/tenant trong reactive chain không? | Reactor Context/ReactiveTransactionManager |
| Có Publisher được reuse/subscribed nhiều lần không? | Source identity và idempotency tests |
| Cursor/stream có giới hạn không? | Page size, max items, deadlines, timeout |
| Có blocking call trong event loop không? | Profiling/BlockHound/test và scheduler config |
| Pool có thể bị cạn khi khách đọc chậm không? | Bounded concurrency, duration metrics, cancellation |

### 21.3. Bảng kiểm tra transaction và retry

| Câu hỏi | Bằng chứng triển khai |
|---|---|
| Transaction manager đúng MongoDB/Neo4j chưa? | Bean config, qualifier và rollback integration test |
| Có chạy song song các thao tác trên cùng session không? | Review `Mono.when`/`flatMap` trong transaction, sequential order |
| Error có bị nuốt trước transaction boundary? | Fault injection outbox write failure |
| Có side effect ngoài DB trong transaction callback? | Outbox thay cho email/payment/cache update |
| Retry ở ngoài hay bên trong transaction? | Operator placement và verified recovery semantics |
| Command ID/revision giữ nguyên qua retries? | Duplicate subscription + ACK-loss tests |
| Timeout/cancel có unknown outcome policy? | Receipt lookup, conflict resolution, no duplicate writes |
| Các kho có source-of-truth rõ không? | Data ownership contract |
| Cross-store workflow có outbox/saga khi cần? | Event schema, checkpoint, DLQ, reconciliation |
| Giao dịch/stream có timeout và max duration? | Configured budgets và metrics/alerts |

### 21.4. Bảng kiểm tra theo từng kho

| Datastore | Cần xác minh trước production |
|---|---|
| **MongoDB** | Replica set/sharded transaction support; read/write concerns; ReactiveMongoTransactionManager; session participation; commit unknown outcomes |
| **Redis** | Reactive client API; atomic command/Lua; TTL/lease; cluster hash slots; failover/eviction; không giả định cross-store rollback |
| **Cassandra** | CqlSession singleton; async stage lifecycle; statement idempotence; CL/LWT; paging; timeout/unknown writes |
| **Neo4j** | Driver singleton; Session/transaction short-lived; reactive manager; query result consumption; constraints; graph fan-out |
| **Các consumers** | Stable event ID/revision; at-least-once retry; out-of-order policy; metrics và reconciliation |

### 21.5. Tóm tắt sự khác nhau giữa ba tầng

**Tầng 1 — Reactive execution:** `Mono/Flux` mô tả khi nào I/O được bắt đầu, how demand/cancellation propagates, khi nào Publisher hoàn tất và async cleanup phải chạy ra sao.

**Tầng 2 — Database transaction:** MongoDB/Neo4j có transaction management trong phạm vi tương ứng; Redis/Cassandra cung cấp atomicity/consistency theo cơ chế riêng. Transaction không tự lan từ một kho sang kho khác qua Reactor chain.

**Tầng 3 — Business correctness:** Idempotency, revision, source of truth, outbox, compensation và reconciliation bảo vệ workflow trước retries, cancellation, lost ACK và cross-store partial success.

Ba tầng liên quan nhưng **không thay thế nhau**. Một codebase có thể hoàn toàn non-blocking nhưng vẫn sai nghiệp vụ vì retry non-idempotent; một pipeline có cleanup đúng nhưng vẫn sai vì transaction manager không ràng buộc raw driver write; một unit of work commit thành công ở MongoDB nhưng Neo4j projection vẫn có thể chậm.

### 21.6. Nguyên tắc ghi nhớ

1. **Publisher không phải kết quả đã thực thi**: nhận một `Mono` chưa bảo đảm I/O đã xảy ra, và re-subscribe có thể làm I/O chạy lại.
2. **Tài nguyên sống theo subscription/transaction**, không theo method scope. Client/Driver thường dùng chung, session/cursor/transaction có phạm vi ngắn.
3. **Cleanup phải bao phủ complete, error và cancel**. Với cleanup async, dùng `usingWhen` hoặc framework lifecycle tương ứng.
4. **Transaction reactive phụ thuộc subscriber Context và ReactiveTransactionManager**, không phụ thuộc một ThreadLocal tự viết.
5. **Transaction trong một kho không phải distributed transaction**: `Mono.when`, `flatMap` hay `@Transactional` không bảo đảm atomicity giữa MongoDB, Redis, Cassandra và Neo4j.
6. **Cancel/timeout không chứng minh chưa commit**. Giữ operation ID và version/receipt ổn định, chỉ retry khi có chính sách an toàn.
7. **Backpressure cần hiện diện tại boundary**: giới hạn concurrent operations/queues và đo pool/server capacity thay vì chỉ tăng threads.
8. **Kiểm thử cả lỗi và tài nguyên**: rollback, conflict, cancellation, unknown outcomes, tenant context và DB state phải có bằng chứng.

**Kết luận:** Quản lý tài nguyên, phiên và giao dịch trong ngữ cảnh bất đồng bộ đòi hỏi hiểu **vòng đời subscription, vòng đời database resource và vòng đời business command** như ba khái niệm riêng. Trong hệ Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy sử dụng client/driver đúng lifecycle, transaction manager đúng datastore, pipeline được compose không có subscription ẩn, resource cleanup đầy đủ, backpressure và retry có kiểm soát. Khi cần đồng bộ nhiều kho, đặt nguồn có thẩm quyền và outbox/idempotent consumers ở trung tâm thiết kế; **Reactive Streams giúp tổ chức I/O hiệu quả, nhưng tính đúng của giao dịch vẫn phải được bảo vệ bằng ranh giới dữ liệu và bằng chứng kiểm thử.**
