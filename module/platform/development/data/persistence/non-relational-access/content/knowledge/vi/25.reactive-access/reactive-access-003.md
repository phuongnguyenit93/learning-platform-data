# Lựa chọn client đồng bộ hoặc phản ứng theo luồng xử lý ứng dụng

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Khi triển khai API, batch job hoặc một luồng sự kiện, người phát triển phải chọn **cách giao tiếp với kho dữ liệu**: chờ kết quả trên luồng gọi (đồng bộ), nhận kết quả bất đồng bộ, hay xử lý một chuỗi dữ liệu theo mô hình phản ứng (reactive). Mỗi lựa chọn mang theo hợp đồng về thread, latency, mức đồng thời, backpressure, transaction và xử lý lỗi.

Trong chương **Bất đồng bộ và phản ứng**, câu hỏi trực tiếp không phải “Reactive có mới hơn và nhanh hơn không?” mà là:

> **Luồng xử lý của ứng dụng cần bao nhiêu I/O đang chờ đồng thời, dữ liệu trả về là một hay nhiều phần tử, framework quản lý request bằng kiểu thread nào, driver có thật sự non-blocking không, và giao thức kiểm soát tải/transaction nào phù hợp?**

Một REST endpoint tìm Order theo ID có thể dùng Java đồng bộ và rất hiệu quả. Một hệ thống WebFlux phải duy trì hàng chục nghìn kết nối chờ I/O có thể hưởng lợi từ **reactive end-to-end** nếu tất cả thao tác chờ đều không chặn event loop. Một batch đơn giản có thể chọn sync driver và virtual threads của Java 21 thay vì tự tạo pipeline reactive phức tạp. Không có lựa chọn nào đúng cho mọi ứng dụng.

Mục tiêu của bài:

- Phân biệt **blocking synchronous**, **asynchronous/future-based** và **Reactive Streams**; không đánh đồng “bất đồng bộ” với “có backpressure”.
- Chọn client theo **luồng MVC, WebFlux, scheduled job, fan-out nhiều kho, streaming, CPU-heavy workload** và giới hạn vận hành.
- Biết nơi cần `Mono`, `Flux`, `CompletionStage`; hiểu **cold publisher**, subscription, cancellation, scheduler và demand.
- Dùng client phù hợp cho MongoDB, Redis, Cassandra, Neo4j mà không vô tình biến event loop thành luồng blocking.
- Đặt ranh giới rõ cho **timeout, retry, idempotency, transaction, consistency và kết quả commit chưa xác định**.
- Thiết kế benchmark và kiểm thử ngữ nghĩa, chức năng, concurrency, backpressure và suy giảm dịch vụ.

Ví dụ hướng đến Java 17/21, Spring MVC hoặc Spring WebFlux, Project Reactor và các Java drivers tương ứng. Chính xác API của các driver có thể thay đổi theo version; hãy kiểm tra **đúng** version dependency/server trước khi áp dụng code. Các ví dụ dùng MongoDB, Redis, Cassandra, Neo4j như **những kho có thể cùng tồn tại**, không khẳng định một transaction xuyên bốn kho khi dùng reactive.

## 1. Bài toán xuất phát từ một luồng xử lý thực tế

Giả sử ứng dụng thương mại có endpoint:

~~~text
GET /tenants/{tenantId}/orders/{orderId}/overview

1. Xác thực actor và tenant.
2. Đọc Order ở MongoDB.
3. Đọc trạng thái cache và rate-limit hints ở Redis.
4. Đọc những OrderEvents gần đây từ Cassandra.
5. Đọc graph Customer -> Order -> Courier ở Neo4j.
6. Áp business policy, map DTO và trả JSON.
~~~

Trong đó:

- `Order` là thực thể gốc ở MongoDB; không thấy Order sau một query thành công có thể là NotFound.
- Redis cache có thể không có key dù Order tồn tại; cache miss **không phải** Order NotFound.
- Cassandra event history và Neo4j relationship có thể là read model **cập nhật trễ**; thiếu event hoặc cạnh không tự chứng minh giao dịch chưa xảy ra.
- Nếu một request thực hiện mutation (đặt hàng, trừ tồn, cấp quyền), việc chọn reactive không thay kiểm soát **nguồn có thẩm quyền, version/conditional write và idempotency**.

Hai triển khai có thể cùng đúng về chức năng:

~~~text
A. Imperative / synchronous
HTTP thread
  -> mongo.findById (wait)
  -> redis.get (wait)
  -> cassandra.execute (wait)
  -> neo4j.executeRead (wait)
  -> build DTO -> return

B. Reactive / non-blocking
HTTP event loop
  -> subscribe pipeline
  -> MongoDB publisher ------+
  -> Redis publisher --------+--> combine results
  -> Cassandra async --------+
  -> Neo4j publisher --------+
  -> map DTO -> write HTTP response on demand
~~~

Mô hình B có thể thực thi các I/O **độc lập** cùng lúc, nhưng làm như vậy cần giới hạn đồng thời, xử lý kết quả rỗng/lỗi và xác định **đâu là phụ thuộc dữ liệu**. Nếu chỉ được đọc Neo4j sau khi xác minh Order thuộc tenant, không được fan-out một cách mù quáng rồi làm lộ thông tin trước authorization.

## 2. Ba mô hình truy cập cần phân biệt

### 2.1. Đồng bộ (synchronous/blocking)

~~~java
OrderRecord order = orderDao.findById(tenantId, orderId);
String cachedStatus = redisDao.getStatus(tenantId, orderId);
return mapView(order, cachedStatus);
~~~

Về mặt API, lời gọi `findById` chỉ trả về sau khi operation kết thúc hoặc lỗi. Luồng Java đang gọi **chờ**; với driver đồng bộ truyền thống nó có thể bị block trong lúc I/O. Ưu điểm là logic tuyến tính, stack trace dễ đọc, `try/catch` rõ ràng, dễ dùng trong Spring MVC và nhiều thư viện Java cũ.

Nhược điểm: nếu mỗi request giữ một **platform thread** trong khi chờ mạng, lượng request đồng thời cao có thể làm tăng số threads, memory stack, context switching và hàng chờ. Tuy nhiên **blocking không đồng nghĩa luôn chậm**; nhiều ứng dụng có throughput/SLA tốt với sync client và concurrency được giới hạn.

### 2.2. Bất đồng bộ dựa trên Future/CompletionStage

~~~java
CompletionStage<OrderRecord> orderStage =
    orderDao.findByIdAsync(tenantId, orderId);

CompletionStage<OrderView> viewStage =
    orderStage.thenApply(this::mapView);
~~~

Lời gọi trả về một **handle cho kết quả tương lai**, thread gọi không nhất thiết phải chờ. Người viết code ghép callback/stages để xử lý tiếp. `CompletionStage<T>` biểu diễn **một kết quả hoặc một lỗi**; tự nó không đưa ra một giao thức demand/backpressure cho hàng triệu phần tử.

Quan trọng: một API “async” có thể dùng driver thực sự non-blocking, hoặc đơn giản đẩy một hàm blocking sang thread pool. **Tên method `findAsync` không đủ chứng minh không còn blocking I/O.**

### 2.3. Reactive Streams

~~~java
Mono<OrderRecord> oneOrder = repository.findById(orderId);

Flux<OrderEvent> events =
    repository.findEventsByOrderId(orderId);
~~~

Trong Reactor:

- **`Mono<T>`** đại diện 0–1 giá trị, completion hoặc error.
- **`Flux<T>`** đại diện 0–N giá trị, completion hoặc error.
- Một `Publisher` được `Subscriber` đăng ký (`subscribe`); subscription có **demand** qua `request(n)` theo hợp đồng Reactive Streams.
- Các operator `map`, `flatMap`, `filter`, `timeout`, `retryWhen` giúp ghép xử lý và kiểm soát lifecycle.

Reactive Streams mô tả **giao thức luồng và demand**, không tự buộc mọi đoạn code bên trong phải non-blocking. Một `Flux` tạo từ I/O blocking trên event-loop thread vẫn có thể chặn event loop. Ngược lại, một `CompletionStage` từ driver native async có thể hoàn toàn non-blocking dù không dùng Reactor.

### 2.4. Bảng so sánh

| Tiêu chí | Sync/blocking | Async/Future | Reactive (Mono/Flux) |
| --- | --- | --- | --- |
| Kiểu kết quả | `T` / exception | `CompletionStage<T>` | `Publisher<T>`, `Mono<T>`, `Flux<T>` |
| Chờ I/O | Luồng gọi thường chờ | Caller nhận handle, không nhất thiết chờ | Luồng subscriber/operators không nên block nếu pipeline non-blocking |
| Xử lý 0–N phần tử | Iterator/Collection/Stream | Cần API riêng cho paging/stream | `Flux` + demand |
| Backpressure chuẩn Reactive Streams | Không | Không có sẵn | Có ở ranh giới Publisher/Subscriber tuân thủ protocol |
| Độ phức tạp composition | Thấp với flow tuyến tính | Vừa, callback/exception chaining | Có thể cao, cần hiểu operator/scheduler |
| Tương tác legacy blocking SDK | Trực tiếp | Qua executor hoặc SDK async | Qua adapter `boundedElastic`, có giới hạn |
| Debugging/stack trace | Thường trực quan | Dựa trên callback chain | Cần observability/assembly hints/context |
| Transaction context | Thường là luồng/imperative framework | Phải theo API/context async | Phải dùng reactive transaction context |
| Phù hợp | MVC, script, job tuyến tính | Async calls một kết quả | WebFlux, streams, nhiều I/O phối hợp |

Không chọn theo số lượng keywords “async” trong documentation. Hãy **đo workload**, kiểm tra native driver, mô hình thread của framework và giới hạn server.

## 3. I/O-bound và CPU-bound khác nhau

Nếu request dành phần lớn thời gian **chờ MongoDB, Redis hay Neo4j phản hồi**, tối ưu cách sử dụng threads trong lúc chờ có thể giúp server phục vụ nhiều requests đồng thời. Nếu request dành phần lớn thời gian **nén dữ liệu, hashing, phân tích ảnh hoặc xử lý graph trong JVM**, đổi sang reactive không giúp tăng năng lực CPU.

~~~text
I/O-bound request
  CPU: authorize/map     [###]
  Wait DB:              [------------]
  CPU: serialize                      [##]

CPU-bound request
  CPU: complex transform [###############]
  Wait DB:                               [-]
~~~

Với I/O-bound, nhiều request có thể **chờ chồng nhau**. Với CPU-bound, số cores vẫn là giới hạn chủ yếu, và chạy hàng nghìn callbacks CPU nặng trên event loop có thể làm chậm toàn bộ service.

### 3.1. Little's Law và số request in flight

Trong trạng thái ổn định, **lượng công việc đang xử lý trung bình** có quan hệ gần đúng:

\[
L \approx \lambda W
\]

Trong đó `L` là số request/work items đang xử lý trung bình, `λ` là throughput và `W` là thời gian mỗi item ở trong hệ. Đây là phép ước lượng để suy nghĩ về concurrency/latency, **không phải công thức chứng minh reactive nhanh hơn**.

Nếu application nhận nhiều I/O requests và mỗi request chờ network lâu, số lượng in-flight có thể cao. Sync trên platform threads cần đủ threads hoặc queue; reactive có thể dùng ít threads hơn khi I/O thực sự non-blocking. Tuy nhiên **DB connection pool, số coordinator, Redis server, MongoDB throughput và resource quotas** vẫn giới hạn năng lực tổng thể.

### 3.2. Không “chữa” DB chậm bằng cách tăng concurrency vô hạn

~~~text
1000 HTTP requests
  -> 1000 reactive subscriptions
       -> 1000 MongoDB queries
            -> connection pool queue
                 -> DB overload
~~~

Số threads thấp hơn không có nghĩa database chịu tải vô hạn. Hãy giới hạn in-flight operations, bulkheads, buffer sizes, timeout/deadline và backpressure thực tế tới nơi nhận; xem cả server metrics lẫn client metrics.

## 4. Chọn theo luồng xử lý, không theo phong trào

| Luồng ứng dụng | Lựa chọn mặc định đáng cân nhắc | Vì sao |
| --- | --- | --- |
| Spring MVC CRUD, latency thấp, lượng concurrent vừa | **Sync client** | Code đơn giản, dễ transaction/debug |
| Spring MVC nhiều I/O blocking, Java 21 | **Sync + virtual threads** hoặc async theo benchmark | Giảm chi phí thread chờ; không cần reactive toàn stack |
| Spring WebFlux với request path non-blocking | **Native reactive client** | Không chặn event loop và ghép `Mono`/`Flux` tự nhiên |
| API lấy một dữ liệu đơn, đã có native async SDK | **CompletionStage** hoặc `Mono` bridge | Không cần ép mọi tầng thành reactive |
| Streaming sự kiện/sổ thay đổi với demand/flow-control | **Reactive Streams/Flux** nếu driver hỗ trợ | Truyền nhiều phần tử, lifecycle/cancellation/backpressure |
| Batch ETL/CLI có concurrency hữu hạn | **Sync/virtual threads hoặc async** | Dễ kiểm soát chunk/checkpoint; reactive chỉ khi đem lại lợi ích |
| Fan-out 3–4 nguồn I/O độc lập | Async composition, `Mono.zip`, virtual threads hoặc structured orchestration | Có thể overlap latency nhưng phải giới hạn và kiểm soát lỗi |
| CPU-intensive transformation | Bounded CPU pool/parallelism có kiểm soát | Không block event loop; đổi client không tăng cores |
| Legacy driver chỉ có blocking API | Sync/virtual threads; reactive bridge với scheduler bounded | `Mono.fromCallable` không biến DB driver thành non-blocking |
| Distributed transaction/commit nhạy cảm | Chọn theo **authority/transaction semantics** trước | Không có atomicity xuyên kho nhờ Mono/Flux |

### 4.1. Bốn câu hỏi trước khi đổi client

1. **Entry point** là thread-per-request, virtual-thread-per-task hay event loop?
2. **Client thực sự có native non-blocking I/O không?** Hay reactive wrapper chạy blocking work trên scheduler?
3. **Dữ liệu trả về** là một item, một danh sách hữu hạn, hay stream lâu dài cần demand?
4. **Bảo đảm nghiệp vụ** nào bắt buộc: exact NotFound, tenant ACL, transaction, idempotency, paging consistency, rollback, deadline?

Trả lời xong mới chọn API/driver. Chuyển toàn bộ codebase từ imperative sang reactive chỉ để giảm một dòng `.block()` thường không giải quyết nút thắt thực.

## 5. Spring MVC với client đồng bộ: đường tuyến tính rõ ràng

Một ứng dụng Spring MVC có thể dùng `MongoTemplate` đồng bộ:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import java.util.UUID;

record OrderView(String orderId, String status) {}

final class SynchronousOrderReader {
    private final MongoTemplate mongo;

    SynchronousOrderReader(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    OrderView read(String authorizedTenantId, String orderId) {
        Query query = Query.query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(authorizedTenantId)
        );
        OrderDoc doc = mongo.findOne(query, OrderDoc.class);
        if (doc == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found");
        }
        return new OrderView(doc.getId(), doc.getStatus());
    }
}
~~~

`OrderDoc` là lớp entity MongoDB thuộc project; ví dụ giả định có `getId()`, `getStatus()` và mapping `tenantId`. Trong ứng dụng thật, `authorizedTenantId` phải đến từ security context đã được kiểm tra. Không để client truyền tenant tùy ý rồi coi query scoped là authorization.

Ưu điểm: một HTTP handler/controller gọi `reader.read(...)`, có thể ném exception theo đường Java quen thuộc, đóng resource trong framework và dễ test. Một driver sync thường dùng pool, nhưng **mỗi request chờ I/O vẫn chiếm một execution thread** (trừ khi virtual-thread arrangement được cấu hình).

### 5.1. Khi sync vẫn là lựa chọn tốt

- Số request đồng thời không lớn, DB query nhanh và có SLO rõ.
- Phần lớn dependencies đã là blocking/imperative; chuyển sang reactive làm phức tạp mọi tầng.
- Workflow có nhiều state transitions cần transaction rõ ràng, chưa có native reactive client phù hợp.
- Đội ngũ vận hành có monitoring tốt cho thread pools và DB pools; benchmark cho thấy không thiếu threads.

**Không dùng code sync trong WebFlux event loop một cách vô ý.** Nếu cùng `MongoTemplate.findOne` được gọi bên trong một reactive handler trên Netty event loop, có thể chặn luồng phục vụ nhiều request khác.

## 6. Spring WebFlux: trả Mono, không chặn event loop

Với Spring Data MongoDB reactive, có thể dùng `ReactiveMongoOperations`:

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoOperations;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

final class ReactiveOrderReader {
    private final ReactiveMongoOperations mongo;

    ReactiveOrderReader(ReactiveMongoOperations mongo) {
        this.mongo = mongo;
    }

    Mono<OrderView> read(
            String authorizedTenantId, String orderId) {
        Query query = Query.query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(authorizedTenantId)
        );
        return mongo.findOne(query, OrderDoc.class)
            .map(doc -> new OrderView(doc.getId(), doc.getStatus()))
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found")));
    }
}
~~~

Controller WebFlux có thể trả trực tiếp `Mono<OrderView>`; framework đăng ký subscriber và viết HTTP response khi có tín hiệu. **Không** cần controller tự gọi `subscribe()` hoặc `block()`.

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

interface AuthorizedTenantResolver {
    // Implementation đọc principal/Reactive SecurityContext đã xác thực.
    Mono<String> currentTenantId();
}

@RestController
final class OrderController {
    private final ReactiveOrderReader reader;
    private final AuthorizedTenantResolver tenantResolver;

    OrderController(ReactiveOrderReader reader,
                    AuthorizedTenantResolver tenantResolver) {
        this.reader = reader;
        this.tenantResolver = tenantResolver;
    }

    @GetMapping("/orders/{orderId}")
    Mono<OrderView> get(
            @PathVariable String orderId) {
        return tenantResolver.currentTenantId()
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "No authenticated tenant")))
            .flatMap(tenantId -> reader.read(tenantId, orderId));
    }
}
~~~

Đoạn controller minh họa **return type và ranh giới xác thực**; `AuthorizedTenantResolver` phải được ứng dụng triển khai thực sự bằng principal/`ReactiveSecurityContextHolder` hoặc cơ chế xác thực tương đương, không lấy tenant tùy ý từ client. Nếu chưa có thông tin xác thực, pipeline kết thúc bằng 401 thay vì query kho dưới tenant mặc định. Cách này tránh giả định rằng một `ThreadLocal` được bảo toàn sau mọi async hop.

### 6.1. Mono.empty không giống database error

`mongo.findOne(...)` hoàn tất không có document sẽ thành `Mono.empty()`; query timeout, network fail hoặc codec mismatch sẽ kết thúc bằng **error signal**. `switchIfEmpty` ở đây chỉ map **empty thành NotFound**; không làm mất lỗi hạ tầng.

Sai:

~~~java
return mongo.findOne(query, OrderDoc.class)
    .onErrorResume(error -> Mono.empty()); // SAI: lỗi thành 404 giả.
~~~

Đúng là phân loại lỗi và giữ semantic:

~~~java
return mongo.findOne(query, OrderDoc.class)
    .switchIfEmpty(Mono.error(
        new OrderNotFoundException(orderId)));
~~~

Trong thực tế `OrderNotFoundException` là exception của domain/service và được API layer ánh xạ HTTP thích hợp; nếu cần, 503 cho unavailable và 500 cho lỗi mapping, không chuyển mọi exception thành 404.

### 6.2. WebFlux không bắt buộc mọi phần của application phải reactive

Một chương trình có thể dùng WebFlux vì cần streaming nhưng vẫn có một legacy blocking SDK. Cần cách ly blocking work đúng scheduler **hoặc** thay bằng native reactive driver. Một ứng dụng Spring MVC cũng có thể gọi một native async service. Chọn **ranh giới tại nơi cần**, tránh tạo những adapter vừa chặn vừa chuyển đổi type chỉ để “đẹp” về mặt cú pháp.

## 7. Sự khác biệt giữa non-blocking thật và bọc code blocking

Đây là anti-pattern phổ biến:

~~~java
Mono<OrderRecord> load(String orderId) {
    // Hàm sync chạy NGAY khi load(...) được gọi,
    // trước cả khi có Reactor subscriber.
    return Mono.just(blockingOrderDao.findById(orderId));
}
~~~

`Mono.just(...)` nhận **giá trị đã được tính**. Vì thế `blockingOrderDao.findById` chạy tức thời trên luồng gọi method. Nếu đó là WebFlux event loop, event loop đã bị block **trước khi operator/scheduler có cơ hội chạy**.

### 7.1. Đưa blocking call vào lambda được thực thi khi subscribe

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<OrderRecord> loadBlockingSafely(String orderId) {
    return Mono.fromCallable(
            () -> blockingOrderDao.findById(orderId))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Mẫu này:

1. **Hoãn** blocking call cho tới khi subscription xảy ra.
2. Chạy blocking call trên scheduler có số worker/queue được quản lý (bounded elastic), tránh block event loop mặc định.
3. Phát một giá trị, empty nếu `Callable` trả `null` theo semantics của Reactor `Mono.fromCallable`, hoặc error nếu callable ném exception.

**Nhưng đây không phải native non-blocking I/O.** Thread trong bounded elastic **vẫn chờ** driver sync. Nếu có hàng nghìn tác vụ bị block, pool/queue vẫn có giới hạn và có thể từ chối công việc hoặc làm latency tăng. Dùng bridge khi không thể thay driver ngay, có phép đo và bulkhead, chứ không coi `subscribeOn(boundedElastic)` là lý do để bỏ mọi capacity planning.

### 7.2. `subscribeOn` và `publishOn` không thay thế nhau

~~~java
Mono.fromCallable(() -> blockingDao.load(id))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toView);
~~~

`subscribeOn` ảnh hưởng scheduler dùng để subscribe/khởi động upstream, nên thường đặt gần nguồn blocking (về ngữ nghĩa dù vị trí operator có thể linh hoạt). `publishOn` chuyển **downstream signals** sang scheduler, hữu ích để cách ly một đoạn xử lý sau đó; không tự đảm bảo nguồn blocking ở upstream đã được chuyển đúng chỗ.

~~~java
Mono.fromCallable(() -> blockingDao.load(id))
    .publishOn(Schedulers.boundedElastic());
// Cảnh báo: publishOn nằm SAU source không chắc đã
// chuyển execution của callable sang boundedElastic.
~~~

Nếu cần CPU-intensive work sau một publisher, dùng scheduler/bounded executor phù hợp và đo overhead chuyển thread. Không nhầm `Schedulers.parallel()` với một pool dành cho blocking I/O; giữ event loop và parallel worker khỏi các thao tác chờ mạng blocking kéo dài.

### 7.3. `block()` là một boundary blocking có chủ đích

~~~java
OrderRecord order = repository.findById(id).block();
~~~

Trong một **CLI/test/bootstrap chạy trên luồng blocking được phép**, `block()` có thể là boundary thực dụng, nhưng phải có **timeout/lifecycle** phù hợp. Trong WebFlux event loop hoặc bên trong operator reactive, `block()` có thể gây lỗi hoặc starvation/deadlock.

Sai:

~~~java
return repository.findById(id)
    .map(order -> reactiveRedis.get("order:" + id).block());
~~~

Đúng hơn:

~~~java
return repository.findById(id)
    .flatMap(order ->
        reactiveRedis.get("order:" + id)
            .map(cached -> combine(order, cached)));
~~~

Với biến Redis không có key, `get` có thể hoàn thành empty và `map` không được gọi. Phải định nghĩa rõ **cache miss fallback** trong phần composition, không chỉ thay `block` bằng `flatMap` rồi vô tình trả empty cho một Order tồn tại.

### 7.4. Các cách làm hỏng reactive mà không dễ nhìn thấy

- `Thread.sleep(...)` để retry hoặc đợi TTL trong pipeline.
- `synchronized` bao quanh một đoạn chờ database/network I/O.
- `Future.get()/join()` trong callback chạy trên event loop.
- File I/O, JDBC, DNS resolver hoặc crypto quá nặng chạy trực tiếp trên event loop.
- Gọi `subscribe()` thủ công trong controller và trả 200 trước khi write hoàn tất.
- Dùng `Mono.just(blockingCall())` thay vì nguồn lazy.
- Dùng `onErrorContinue` để nuốt lỗi dữ liệu/transaction và khiến API báo hoàn tất thiếu phần tử.
- Dùng `onBackpressureBuffer()` không giới hạn trên luồng có producer nhanh hơn consumer.

Điểm chung: **hợp đồng thread, lỗi hoặc dữ liệu** đã bị thay đổi không chủ đích.

## 8. Java 21 virtual threads: một lựa chọn thứ ba giữa blocking và reactive

**Virtual threads** (Java 21) giúp Java tạo rất nhiều luồng thực thi kiểu imperative với chi phí thấp hơn platform thread trong nhiều tác vụ I/O blocking hỗ trợ cơ chế park/unmount. Chúng **không biến driver sync thành reactive** và không thêm backpressure theo Reactive Streams.

Ví dụ batch đọc nhiều Order IDs bằng blocking driver:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

List<String> ids = List.of("O-101", "O-102", "O-103");

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<OrderRecord>> tasks = new ArrayList<>();
    for (String id : ids) {
        tasks.add(executor.submit(
            () -> blockingOrderDao.findById(id)));
    }
    List<OrderRecord> orders = new ArrayList<>();
    for (Future<OrderRecord> task : tasks) {
        orders.add(task.get());
    }
    // Xử lý dữ liệu sau khi đã thu kết quả hoặc lỗi.
}
~~~

`ExecutorService` trong ví dụ là feature của Java 21; code cần `try/catch` cho checked exceptions ở method thật. Đây là một mẫu đơn giản giúp nhiều calls chờ mạng có thể chồng nhau **mà code vẫn imperative**. Tuy nhiên:

- Virtual thread không tăng số DB connections, số MongoDB operations server có thể xử lý hoặc Redis throughput.
- Tạo unbounded virtual threads có thể tạo **quá nhiều in-flight DB queries**; cần semaphore/bulkhead hoặc pool limits và deadline.
- Locking, thư viện native/legacy và một số thao tác có thể **pin carrier thread** hoặc có hành vi khác tùy JDK/driver; cần đo trên workload thực.
- Cần xử lý cancellation, interruption, timeouts và cleanup; `Future.get()` chờ kết quả, không tự thiết kế idempotency.
- Virtual threads không có hợp đồng demand cho `Flux` streaming/Reactive Streams.

### 8.1. Virtual thread phù hợp ở đâu?

Một Spring MVC app Java 21 sử dụng MongoDB synchronous driver và Neo4j synchronous driver có thể chọn virtual threads cho request execution, nếu framework/container/config hỗ trợ, để giảm chi phí thread chờ. Với pipeline WebFlux vốn dựa trên event loop, việc bọc mọi bước bằng virtual-thread executor **không tự đem lại lợi ích** nếu native reactive driver đã non-blocking.

### 8.2. Giới hạn đồng thời dù dùng virtual threads

~~~java
import java.util.concurrent.Semaphore;

Semaphore dbSlots = new Semaphore(32); // chỉ là con số minh họa

OrderRecord callBounded(String id)
        throws InterruptedException {
    dbSlots.acquire();
    try {
        return blockingOrderDao.findById(id);
    } finally {
        dbSlots.release();
    }
}
~~~

Đây là một **bulkhead** đơn giản để giữ tối đa 32 blocking calls đang chờ cho đoạn xử lý ấy; con số phải được đo theo DB pool, SLA và topology. Nếu nhiều service instances dùng cùng DB, mỗi instance có 32 slots vẫn có thể khiến tổng tải vượt cluster capacity. Semaphore không thay queue/deadline/fairness và metrics.

### 8.3. Không dùng virtual threads làm bằng chứng mọi transaction an toàn

Một transaction Neo4j chạy trên virtual thread vẫn cần đóng `Session` đúng, dùng write lock/CAS nếu thay nhiều quan hệ đồng thời và tránh ngoại tác không idempotent trong retry. Một Cassandra counter increment hoặc Redis `INCR` timeout sau commit vẫn có kết quả chưa chắc chắn. **Concurrency model của Java không quyết định tính đúng đắn của database.**

## 9. MongoDB: synchronous driver hay Reactive Streams driver?

MongoDB Java ecosystem có các lựa chọn riêng:

| Nhu cầu | Lựa chọn điển hình | Đặc điểm |
| --- | --- | --- |
| CRUD sync trong MVC | `com.mongodb.client.MongoClient`, `MongoTemplate` | API blocking, thread-per-operation |
| WebFlux end-to-end | Reactive Streams driver, Spring Data `ReactiveMongoTemplate` | Publisher; không chặn event loop nếu dùng đúng |
| Async single-result trong stack Future | API async tương ứng hoặc adapter đã kiểm chứng | Hoàn tất bằng callback/future, không bắt buộc Reactor |
| Change streams/streaming | Native reactive publisher với demand/limits | Lifecycle lâu dài, resume tokens/checkpoint |

### 9.1. Synchronous Mongo Java driver

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

MongoClient client = MongoClients.create(mongoUri);
MongoCollection<Document> orders =
    client.getDatabase("commerce").getCollection("orders");

Document order = orders.find(and(
    eq("tenantId", authorizedTenantId),
    eq("_id", orderId)
)).first(); // blocking: một document hoặc null
~~~

`MongoClient` cần được tạo và quản lý theo lifecycle ứng dụng, **không tạo mới cho từng request**; driver quản lý connection pools. Code bỏ qua `try-with-resources` vì giả định client được dependency injection quản lý và đóng khi app dừng. Nếu truy vấn không có document, đó là một **lookup hoàn tất, trả null**; nếu MongoDB timeout, exception **không** nên được map thành null.

### 9.2. Reactive Streams MongoDB Java driver + Reactor

~~~java
import com.mongodb.reactivestreams.client.MongoClient;
import com.mongodb.reactivestreams.client.MongoClients;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Mono;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

MongoClient reactiveClient = MongoClients.create(mongoUri);
MongoCollection<Document> orders =
    reactiveClient.getDatabase("commerce")
                  .getCollection("orders");

Mono<Document> orderMono = Mono.from(
    orders.find(and(
        eq("tenantId", authorizedTenantId),
        eq("_id", orderId)
    )).first()
);
~~~

Đây là **reactive MongoClient khác package** với sync client. `Mono.from(Publisher)` dùng Publisher native reactive; Mongo driver thực hiện I/O theo mô hình riêng. Không gọi `block()` trong WebFlux handler. Client cũng nên được tạo một lần, cấu hình server selection/connection pool/timeouts/TLS/authentication và đóng đúng lifecycle.

### 9.3. Query documents lớn cần phân trang/giới hạn

~~~java
import reactor.core.publisher.Flux;
import static com.mongodb.client.model.Filters.eq;

Flux<Document> orderEvents = Flux.from(
    reactiveClient.getDatabase("commerce")
        .getCollection("order_events")
        .find(eq("tenantId", authorizedTenantId))
        .batchSize(100)
);
~~~

`batchSize(100)` điều chỉnh số document mỗi batch của cursor, **không** có nghĩa luồng chỉ trả tối đa 100 documents. Nếu collection lớn, subscriber có thể tiêu thụ vô hạn theo query. Cần keyset/time range, bounded amount, index, maximum response size, client cancellation và MongoDB cursor cleanup.

Không dùng `Flux.collectList()` vô điều kiện trên một query có thể trả hàng triệu documents; việc đó gom hết vào RAM, loại bỏ lợi ích streaming. Khi dùng MongoDB change streams, cần lưu **resume token** và xử lý redelivery, không coi cancel/resubscribe là business exactly-once.

### 9.4. Transactions MongoDB và reactive không thay đổi điều kiện triển khai

MongoDB multi-document transactions phụ thuộc server topology/config và phiên bản hỗ trợ; reactive transaction thường cần driver session/context được quản lý đúng. Spring Data có `ReactiveMongoTransactionManager` và `TransactionalOperator`. Không dùng transaction object sync trong reactive chain hoặc mong `ThreadLocal` sẽ luôn giữ MongoDB session khi Reactor đổi scheduler.

Với một write đã gửi tới server rồi `Mono.timeout`, cancellation ở client **không** chứng minh MongoDB rollback. Các transaction/commit outcomes mơ hồ và retryable writes phải được xử lý theo driver spec cùng operation ID và nghiệp vụ.

## 10. Redis Lettuce: sync, async và reactive trên cùng một kết nối

Lettuce cung cấp các nhóm API đồng bộ, bất đồng bộ và reactive. Một connection Lettuce không giống MongoDB `MongoClient`; quản lý client, stateful connection, codec và pool theo workload, chú ý những thao tác transaction hoặc connection-scoped state.

### 10.1. Thiết lập client/kết nối

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient redisClient =
    RedisClient.create("redis://localhost:6379");

StatefulRedisConnection<String, String> connection =
    redisClient.connect();

// Trong ứng dụng thật, tạo/đóng trong lifecycle:
// khi shutdown: connection.close(); redisClient.shutdown();
~~~

Ví dụ dùng Redis cục bộ không có TLS/auth chỉ để học. Production cần xác thực, TLS nếu phù hợp, retry/timeout/topology, Redis Cluster/Sentinel configuration và quản lý secrets. Không tạo `RedisClient` mỗi request.

### 10.2. API đồng bộ

~~~java
String key = "shop-a:order:O-101:status";
String value = connection.sync().get(key); // blocking
~~~

Với cache miss, Redis `GET` trả nil và API Java tương ứng thường là `null`. Nil không tự có nghĩa Order gốc không tồn tại, đặc biệt khi Redis là cache với TTL/failover.

### 10.3. API bất đồng bộ

~~~java
import io.lettuce.core.RedisFuture;

RedisFuture<String> future = connection.async().get(key);
future.thenAccept(value -> {
    // value có thể null nếu key không tồn tại.
    System.out.println(value);
});
~~~

`RedisFuture` hỗ trợ kiểu completion-stage; một lệnh async có thể được gửi khi gọi API, chứ không chờ một subscription Reactor. Không gọi `future.get()` trên event loop rồi nói rằng ứng dụng non-blocking.

### 10.4. API reactive

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

RedisReactiveCommands<String, String> redis =
    connection.reactive();

Mono<String> statusMono =
    redis.get(key); // một giá trị hoặc empty nếu nil
~~~

Lettuce reactive API dùng Reactor types ở các phiên bản tương ứng, giúp ghép `GET`, `SET`, hashes hoặc các lệnh khác trong WebFlux pipeline. Tuy nhiên `Mono` chỉ diễn đạt một kết quả: **Redis server không tự có Reactive Streams backpressure cho mọi luồng push/pubsub/stream consumption**. Khi nhận sự kiện nhanh hơn xử lý, ứng dụng vẫn phải giới hạn in-flight, buffer, consumer group và xử lý checkpoint/ack.

### 10.5. Phối hợp cache hit/miss với MongoDB

~~~java
Mono<OrderView> loadOrderWithCache(
        String cacheKey, String tenantId, String orderId) {

    Mono<OrderView> cached = redis.get(cacheKey)
        .map(this::decodeOrderView);

    Mono<OrderView> fromSource = Mono.defer(
        () -> mongoOrderReader.read(tenantId, orderId)
    );

    return cached.switchIfEmpty(fromSource);
}
~~~

`switchIfEmpty` chỉ chạy nguồn fallback khi Redis **không trả giá trị**. Nếu Redis outage tạo error, không tự chuyển error thành miss trừ khi có một chính sách degrade rõ, có timeout và không dùng cache làm authorization authority.

**Quan trọng:** ví dụ không tự xử lý stale cache/ACL. Với Order có chứa thông tin nhạy cảm, cần kiểm tra caller được phép ở request hiện tại, key phải scoped tenant và có hợp đồng về dữ liệu/expiry. Nếu user mất quyền nhưng cache còn dữ liệu cũ, việc lấy cache hit **không** được bỏ qua authorization.

### 10.6. Không chia sẻ connection có trạng thái transaction một cách vô tình

Redis `MULTI/EXEC`, `WATCH` và một số blocking commands gắn với connection/state. Dù Lettuce connection có thể dùng đồng thời cho các commands thông thường, **không nên chạy nhiều transaction độc lập cùng lúc trên một connection chia sẻ** rồi tin rằng command queues không xen lẫn. Dùng connection riêng/đúng transaction abstraction và kiểm thử concurrency, không suy từ “API reactive” rằng mọi command group atomic.

### 10.7. Cache miss không phải database NotFound

~~~text
Redis GET -> Mono.empty()
   |
   v
MongoDB read -> Mono<Order>
   |
   +-- có Order: trả view, có thể cập nhật cache
   +-- hoàn tất empty: Order NotFound
   +-- timeout: infrastructure error
~~~

Nếu dùng `Mono.zip(orderMono, cacheMono)` mà `cacheMono` empty, cả kết quả zip có thể complete empty **dù Order tồn tại**. Đây là bug composition thường gặp; khi cache optional phải có fallback hoặc biểu diễn absence thành một giá trị rõ (xem mục 13).

## 11. Cassandra: đồng bộ, `CompletionStage` và reactive paging

Java Driver 4.x có API sync và async, đồng thời một số phiên bản có Reactive Streams API. Với các project dùng Reactor, có thể bắt đầu từ **native async** rồi chuyển sang `Mono` mà không chặn thread:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import reactor.core.publisher.Mono;

PreparedStatement select = cassandra.prepare(
    "SELECT status, version FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement statement = select.bind(tenantId, orderId);

Mono<AsyncResultSet> firstPage = Mono.defer(() ->
    Mono.fromCompletionStage(cassandra.executeAsync(statement))
);
~~~

Ở đây `cassandra` là `CqlSession` được quản lý bởi application. Câu CQL giả định bảng đúng schema và full partition key; nếu thiếu key hoặc sai query pattern, reactive **không** cải thiện dữ liệu/hiệu năng. `Mono.defer` bảo đảm `executeAsync` **chỉ được gọi khi có subscription**, không chạy trước khi pipeline được đăng ký.

### 11.1. Đọc một row từ trang đầu

~~~java
Mono<String> status = firstPage.flatMap(page -> {
    var it = page.currentPage().iterator();
    if (!it.hasNext()) return Mono.empty();
    return Mono.just(it.next().getString("status"));
});
~~~

Đoạn trên chỉ hợp lý khi query theo khóa trả **tối đa một row** và `status` được domain bảo đảm không null. Nếu column nullable, `Mono.just(null)` sẽ ném exception; phải kiểm tra `row.isNull("status")` và định nghĩa domain result cho “row có nhưng status null”. Nếu query có nhiều rows hoặc có `hasMorePages()`, ví dụ **chỉ đọc trang đầu** và không được coi đó là toàn bộ kết quả.

### 11.2. AsyncResultSet paging không tự thành Flux toàn bộ

Với Cassandra async:

~~~java
CompletionStage<AsyncResultSet> stage =
    cassandra.executeAsync(statement);
~~~

`AsyncResultSet.currentPage()` cho các rows đã có của một trang; `hasMorePages()` và `fetchNextPage()` điều khiển trang kế tiếp. Chuyển trang đầu sang `Mono` **không tự biến toàn bộ pages thành Flux có backpressure**. Khi dựng `Flux` từ paging cần:

- Đọc `currentPage` với giới hạn rows và memory.
- Chỉ fetch trang tiếp theo khi downstream còn demand và budget.
- Giới hạn số rows tổng, byte size, số concurrent fetches và request deadline.
- Xử lý cancellation/page fetch failure và driver resources.
- Không đưa `subscribe()` đệ quy vô hạn trong một vòng tự viết không có checkpoint.

Một vài bản driver hỗ trợ native reactive execution; hãy đối chiếu Reactive Streams interfaces cụ thể theo version và mức hỗ trợ backpressure của driver. Không dùng cùng một ví dụ API trên mọi driver 4.x rồi giả định `Publisher` luôn được cung cấp với đúng type.

### 11.3. Khi nào Cassandra sync tốt hơn?

Một microservice imperative đọc đúng một partition với `CqlSession.execute` trong Spring MVC có thể đơn giản hơn. Nếu latency chính là server/quorum và throughput hiện tại đủ, chuyển sang Reactor chỉ thêm operator và debugging overhead. Nếu ứng dụng đã WebFlux với nhiều paginated queries trên nhiều partitions, native async/reactive có thể giảm số threads chờ I/O, nhưng **hot partition, consistency level, LWT và backpressure** vẫn là ràng buộc chính.

### 11.4. Reactive không biến LWT thành transaction đa partition

Một Cassandra conditional update `IF version = ?` có thể được gọi qua sync/async/reactive API, nhưng kết quả vẫn phải kiểm tra `[applied]`. Driver timeout sau khi gửi write có thể không xác định outcome; không tự retry một counter increment vì pipeline có `retryWhen`. Việc chọn Publisher **không thêm isolation, atomicity hoặc exactly-once**.

## 12. Neo4j: chọn API theo cách bạn truy vấn graph

Neo4j Java Driver hỗ trợ mô hình đồng bộ, bất đồng bộ và reactive API với tên/mức hỗ trợ phụ thuộc phiên bản. Spring Data Neo4j cũng có repository reactive cho Spring WebFlux. Một graph query có thể trả **một customer**, **một path** hoặc **nhiều quan hệ**; lựa chọn client phải theo cardinality và transaction semantics.

### 12.1. Neo4j Java Driver đồng bộ trong MVC

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String lookupCourier(Driver driver,
        String tenantId, String orderId) {
    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (o:Order {
                  tenantId: $tenantId, orderId: $orderId
                })
                OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
                RETURN c.courierId AS courierId
                """, Map.of(
                    "tenantId", tenantId,
                    "orderId", orderId));
            if (!result.hasNext()) {
                throw new IllegalArgumentException(
                    "ORDER_NOT_FOUND");
            }
            var value = result.single().get("courierId");
            return value.isNull() ? null : value.asString();
        });
    }
}
~~~

Nếu một Order có nhiều Courier links, `single()` có thể ném vì query trả nhiều rows; điều này nên được **phát hiện như data-integrity issue**, không xử lý bằng `LIMIT 1` che lỗi. Một `null` của Courier nghĩa Order tồn tại nhưng không có optional relationship; 0 record nghĩa Order gốc không tìm thấy theo tenant scope. Tình huống graph projection lag còn phụ thuộc nguồn có thẩm quyền của Order.

### 12.2. Spring Data Neo4j reactive repository

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import reactor.core.publisher.Mono;

interface OrderGraphRepository
        extends ReactiveNeo4jRepository<OrderNode, String> {

    @Query("""
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        RETURN o
        """)
    Mono<OrderNode> findForTenant(
        @Param("tenantId") String tenantId,
        @Param("orderId") String orderId);
}
~~~

`OrderNode` là entity được ánh xạ bằng các annotation/ID của Spring Data Neo4j; code giả định đã thiết kế node identity phù hợp. `ReactiveNeo4jRepository` cần **reactive configuration/driver/version** tương thích và không nên được dùng chung một transaction manager kiểu imperative rồi tin rằng context tự di chuyển giữa threads.

Nếu query cần lưu mối quan hệ, dùng reactive transaction semantics tương ứng và kiểm tra version/lock/unique constraints. Việc `Mono<OrderNode>` hoàn tất **không** mang bảo đảm “Neo4j đã ghi cùng MongoDB”, kể cả khi cả hai service cùng dùng Reactor.

### 12.3. Khi nào graph stream phù hợp reactive?

- Truy vấn nhiều paths/nodes phục vụ một job/graph traversal dài, có cách phân trang/hạn chế path expansion.
- Pipeline cần kết hợp graph candidate IDs với Redis/MongoDB (đã kiểm tra tenant và authority).
- Server đẩy một luồng kết quả hữu hạn mà downstream có thể xử lý dần.

Không dùng `collectList()` trên toàn graph rồi cho rằng “reactive đã giải quyết memory”; hãy giới hạn depth, relationship types, số bản ghi và query plan, dùng `EXPLAIN/PROFILE` cho truy vấn đọc và quan sát memory/DB hits.

### 12.4. Graph transaction callback có thể retry

Với Neo4j managed `executeWrite`/reactive equivalent, một callback có thể được retry khi có transient failure. Không gửi email/charge payment bên trong callback. Khi mutation liên kết timeout sau commit, cần operation ID/decision ledger để phân biệt đã commit hay chưa. Reactive `timeout` có thể cancel subscriber **nhưng không khẳng định server đã rollback**.

### 12.5. Bảng vai trò của mỗi driver

| Kho | Sync path | Async/Reactive path | Điều không đổi |
| --- | --- | --- | --- |
| MongoDB | `MongoClient`, `MongoTemplate` | Reactive Streams driver, `ReactiveMongoTemplate` | Write concern, transactions, indexing, source consistency |
| Redis | Lettuce `sync()` | Lettuce `async()`, `reactive()` | Atomic command/Lua, cache misses, TTL, failover |
| Cassandra | `CqlSession.execute` | `executeAsync`, reactive API theo driver version | Partition keys, CL/LWT, paging, indeterminate writes |
| Neo4j | `Session.executeRead/Write` | Native async/reactive, Spring Data reactive | Graph cardinality, transaction/locking, tenant scope |

**Không chọn cả bốn client reactive chỉ để bảng dependency trông đồng nhất**. Xác định đường nào thực sự cần non-blocking streaming hoặc overlap I/O, đường nào có authority/transaction riêng và khả năng vận hành của đội ngũ.

## 13. Ghép nhiều I/O: tuần tự, song song và phụ thuộc dữ liệu

Khi một HTTP request cần dữ liệu từ nhiều kho, **các phép truy vấn độc lập có thể overlap**, nhưng một phép truy vấn phụ thuộc kết quả khác cần giữ đúng thứ tự.

~~~text
Authorization -> MongoDB Order
                       |
                       +-- Redis cache status
                       +-- Cassandra recent events
                       +-- Neo4j customer graph
                                      |
                                      v
                                 Combine DTO
~~~

Nếu Order không có hoặc thuộc tenant khác, không cần bắt đầu các truy vấn tới Redis/Neo4j/Cassandra có thể làm lộ dữ liệu. Đầu tiên xác nhận identity/authority; sau đó có thể fan-out các nhánh **được phép** và giới hạn.

### 13.1. `flatMap` cho phụ thuộc; `zip` cho nhánh độc lập

~~~java
import java.util.Optional;
import reactor.core.publisher.Mono;

Mono<OrderOverview> overview(
        String authorizedTenantId, String orderId) {

    return mongoOrderReader.read(authorizedTenantId, orderId)
        .flatMap(order -> {
            Mono<Optional<String>> cachedStatus =
                redis.get(cacheKey(authorizedTenantId, orderId))
                    .map(Optional::of)
                    .defaultIfEmpty(Optional.empty());

            Mono<java.util.List<OrderEvent>> events =
                cassandraEvents.recentForOrder(
                    authorizedTenantId, orderId, 30)
                    .collectList();

            Mono<Optional<CourierView>> courier =
                neo4jReader.findCourier(
                    authorizedTenantId, orderId)
                    .map(Optional::of)
                    .defaultIfEmpty(Optional.empty());

            return Mono.zip(cachedStatus, events, courier)
                .map(tuple -> new OrderOverview(
                    order, tuple.getT1(),
                    tuple.getT2(), tuple.getT3()));
        });
}
~~~

`OrderOverview`, `OrderEvent`, `CourierView`, `cacheKey` và các repositories là types của ứng dụng minh họa; đoạn code tập trung vào composition. **Không dùng `Optional` ở mọi nơi chỉ cho đẹp**: dùng nó ở đây để biến “có thể không có value” thành **một emission cụ thể**, tránh một nhánh `Mono.empty()` làm `zip` complete rỗng.

### 13.2. Bẫy `Mono.zip` khi nguồn optional là empty

~~~java
Mono<OrderRecord> order = mongoOrderReader.read(tenant, id);
Mono<String> cache = redis.get(cacheKey);

// Nếu cache là Mono.empty(), zip có thể complete empty:
Mono<Tuple2<OrderRecord, String>> combined =
    Mono.zip(order, cache);
~~~

Trong trường hợp đó, Order vẫn tồn tại nhưng client có thể nhận một pipeline empty và nhầm với NotFound. **Đừng dùng `zip` như phép join nullable tự động**. Chuyển optional branch thành `Optional<T>`, một domain value, hoặc phân biệt cache miss bằng `switchIfEmpty` trước khi zip. Với những repository ném error, `zip` có thể cancel các nhánh khác; thiết kế cleanup và outcome tương ứng.

### 13.3. `flatMap` cho concurrency, `concatMap` cho thứ tự

~~~java
Flux<OrderView> results = Flux.fromIterable(orderIds)
    .flatMap(
        id -> mongoOrderReader.read(tenantId, id),
        16 // tối đa 16 subscriptions tới inner publishers đồng thời
    );
~~~

`flatMap` có thể phát phần tử **khác thứ tự input** vì latency mỗi lookup khác nhau. Số 16 là **giới hạn concurrency trong operator ấy**, không phải giới hạn toàn cluster. Nếu cần giữ thứ tự xử lý và giảm tranh chấp:

~~~java
Flux<OrderView> inOrder = Flux.fromIterable(orderIds)
    .concatMap(id -> mongoOrderReader.read(tenantId, id));
~~~

`concatMap` thực thi inner publishers tuần tự theo thứ tự input; có thể giảm throughput. `flatMapSequential` cho phép overlap nhưng phát theo thứ tự gốc, đổi lại phải có buffering nội bộ; test với dữ liệu lớn và latency lệch nhau.

### 13.4. Tránh fan-out theo cấp số nhân

Giả sử một request tìm 50 customers; mỗi customer truy vấn 20 orders và mỗi order gọi ba kho. Nếu không giới hạn:

~~~text
50 customers
  x 20 orders/customer
  x 3 downstream calls/order
  = 3000 downstream operations/request
~~~

Reactive có thể khiến 3.000 operations được phát rất nhanh. Điều đó không chứng minh ứng dụng scalable; nó có thể làm quá tải Redis/MongoDB/Cassandra/Neo4j. Cần **batch lookup**, giới hạn per-request và global concurrency, tránh N+1, cache có kiểm soát và query data model phù hợp.

### 13.5. `Mono.zip` không tạo transaction xuyên kho

~~~text
Mono.zip(
  mongo.update(...),
  redis.set(...),
  neo4j.createRelationship(...)
)
~~~

Ba writes có thể bắt đầu đồng thời; nếu Redis thất bại sau MongoDB commit, `zip` trả error **không tự rollback MongoDB**. Không dùng composition operators thay transaction coordination. Với quyết định nhiều kho, chọn authority, outbox/idempotency, saga/compensation và đối soát.

## 14. Backpressure: ai được quyền yêu cầu bao nhiêu phần tử?

Reactive Streams tiêu chuẩn hóa cách một `Subscriber` yêu cầu `n` signals từ `Publisher` thông qua `Subscription.request(n)`. Mục đích là tránh producer phát nhanh hơn consumer có thể nhận **theo đúng ranh giới Reactive Streams**, nhưng end-to-end flow control còn phụ thuộc từng nguồn và adapter.

~~~text
Publisher                    Subscriber
   |--- onSubscribe ---------->|
   |<----- request(10) --------|
   |------ onNext(item 1) ---->|
   |            ...            |
   |------ onNext(item 10) --->|
   |<----- request(10) --------|
   |------ ... ---------------->|
   |------ onComplete -------->|
~~~

Không có nghĩa một driver không bao giờ prefetch bytes/rows vào memory: network buffers, MongoDB/Cassandra cursor pages, driver queues và Reactor operators có thể có prefetch nội bộ. Backpressure là **một giao thức và áp lực truyền ngược**, không phải cam kết dùng memory O(1) dưới mọi tình huống.

### 14.1. Ba giới hạn khác nhau

| Giới hạn | Ví dụ | Bảo vệ gì? |
| --- | --- | --- |
| **Demand của subscriber** | `request(n)`, `limitRate(n)` | Luồng signals ở một ranh giới |
| **Concurrent I/O** | `flatMap(..., 16)`, semaphore/bulkhead | Số database requests đồng thời |
| **Dataset bound** | CQL `LIMIT`, Mongo `limit`, time buckets | Tổng số bản ghi/scans được phép |

Thiếu một trong ba vẫn có thể gây overload. `limitRate(64)` chỉ điều tiết demand upstream, **không** giới hạn số rows toàn bộ như `take(64)` hoặc database query limit; và `take(64)` có thể cancel sau 64 items nhưng các bytes đã prefetch vẫn tồn tại.

### 14.2. Xử lý một stream hữu hạn với giới hạn rõ

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = cassandraEvents
    .eventsByOrder(authorizedTenantId, orderId)
    .take(500)
    .limitRate(64);
~~~

Đây là cách hạn chế **số phần tử phát đến subscriber** ở tối đa 500; tốt hơn nữa là thiết kế query/Cassandra partition/time ranges phù hợp để **không đọc nhiều dữ liệu rồi mới cắt**. Với stream không giới hạn (change feed/pubsub), `take` có thể là quyết định dừng theo use case, nhưng phải biết đóng cursor/subscription và checkpoint ra sao.

### 14.3. Buffering không giới hạn là một nguy cơ

~~~java
// Anti-pattern với producer không có giới hạn:
Flux<OrderEvent> unsafe = incomingEvents
    .onBackpressureBuffer();
~~~

Nếu downstream chậm hơn mãi, buffer có thể lớn tới khi cạn RAM. Dùng buffer **có giới hạn và chính sách overflow rõ**; không được “drop cho nhanh” những sự kiện có ý nghĩa nghiệp vụ như `PaymentCaptured` hay `InventoryReserved`. Với events cần at-least-once, phải có durable broker, consumer group/ack, replay và xử lý fail, không dựa vào memory buffer của Reactor.

### 14.4. Tín hiệu lỗi/hoàn tất khác business message

Reactive Publisher có `onNext`, `onError` và `onComplete`. `onComplete` có nghĩa luồng publisher đã kết thúc bình thường, **không** tự chứng minh toàn bộ Order workflow đã commit. `onError` là lỗi truyền qua pipeline, không đảm bảo tất cả upstream writes bị rollback. Và một `onNext` “Saved” được emit trước database commit có thể làm client hiểu sai.

### 14.5. Backpressure trên streaming HTTP

Spring WebFlux có thể phục vụ Server-Sent Events (SSE) hoặc streaming JSON cho client đọc chậm. Khi client disconnect, subscription thường bị cancel; upstream có thể nhận tín hiệu này và giải phóng resources. Nhưng **HTTP cancellation không phải transaction rollback**. Nếu stream chứa một thao tác tạo PaymentEvent, phải commit/quyết định trước khi phát event xác nhận.

### 14.6. Broker và Reactive Streams không phải cùng bảo đảm

Redis Pub/Sub không bảo đảm replay cho subscriber disconnect; Redis Streams có IDs, consumer groups và acknowledgment theo cơ chế riêng. Cassandra paging có page tokens; MongoDB change streams có resume tokens. **Publisher/Flux chỉ là giao diện tiêu thụ**, không làm các nguồn ấy có cùng delivery semantics. Khi dùng cho business events, xác định rõ: at-most-once, at-least-once, replay, duplicate handling và checkpoint.

## 15. Timeout, retry và circuit breaker: an toàn phụ thuộc thao tác

Chuyển một câu lệnh từ `blockingDao.load()` sang `Mono` hoặc `CompletionStage` không giải quyết lỗi mạng, consistency hoặc retry. Với read operation, retry có thể tương đối an toàn khi có bounded attempts; với một mutation có side effects, tự động resubscribe/retry có thể **thực hiện lại mutation**.

### 15.1. Bounded retry chỉ cho lỗi transient và replay-safe

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderView> readOrderWithPolicy(
        String tenantId, String orderId) {
    return mongoOrderReader.read(tenantId, orderId)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofMillis(500))
                .filter(this::isTransientReadFailure)
        )
        .timeout(Duration.ofSeconds(2));
}
~~~

`isTransientReadFailure` là predicate do application viết, nhận diện **lỗi hạ tầng tạm thời** theo class/error code của driver, không phải `return true` với mọi exception. Ví dụ trên có **tối đa hai lần retry sau lần đầu** trong điều kiện retry policy cho phép. `timeout` đặt sau `retryWhen` giới hạn **thời gian toàn pipeline ấy** chứ không hoàn toàn bằng timeout của từng attempt; phải quy định riêng deadline còn lại từ HTTP request hoặc công việc ngoài.

Không retry:

- Business NotFound/PermissionDenied/VersionConflict.
- Query sai, schema/codec lỗi, input không hợp lệ.
- Write không idempotent khi không biết server đã áp dụng chưa.
- Một downstream outage kéo dài với exponential fan-out làm tăng tải.

### 15.2. Retry tạo lại subscription

Với nhiều cold Publishers, `retryWhen` sẽ **subscribe lại upstream**, có thể làm database query được thực hiện lại. Ví dụ:

~~~java
Mono<String> unsafeWrite = reactiveRedis.incr("global-counter")
    .map(String::valueOf)
    .retry(3); // SAI: INCR có thể tăng nhiều lần.
~~~

`INCR` là atomic trên Redis nhưng việc chạy lại command **không idempotent**. Nếu response mất sau khi tăng, lệnh có thể tăng hai lần dù caller chỉ muốn một. Cần operation ID/decision record và thiết kế tính đúng đắn riêng, không chỉ đổi `retry(3)` thành `retryWhen(...)`.

### 15.3. Error transformation phải có ý nghĩa

~~~java
return redis.get(key)
    .onErrorResume(error -> Mono.empty());
~~~

Đoạn này có thể hợp lý **chỉ khi** Redis thuần cache và policy cho phép coi một số lỗi cache tạm thời là cache miss, sau đó fallback nguồn. Nếu đọc authorization token hoặc quota tại Redis, một lỗi không thể bị biến thành “không có gì xảy ra” theo cách làm mất quyền hoặc cho phép request. Hơn nữa, mã trên bỏ qua **mọi lỗi**, gồm bug/config, khiến giám sát khó khăn.

Tốt hơn:

~~~java
return redis.get(key)
    .onErrorResume(
        this::isTransientCacheFailure,
        error -> fallbackToCatalog(tenantId, orderId));
~~~

`fallbackToCatalog` phải được bảo đảm có quyền đọc và trả đúng domain state. Không biến database timeout từ MongoDB thành NotFound hoặc HTTP 200 chứa giá trị tự bịa.

### 15.4. Timeout là kết quả client quan sát, không phải bằng chứng rollback

~~~text
Client subscribes to write Publisher
        |
        v
Database receives write
        |
        +-- commit succeeds
        |
        +-- response lost / timeout at client
                |
                v
           Reactor emits TimeoutException

Outcome at database: MAY HAVE COMMITTED.
~~~

`Mono.timeout` có thể cancel subscription. Tác động của cancellation lên driver/network/server tùy thời điểm và API; ngay cả khi driver gửi cancel, server có thể đã commit. Với payment, reserve stock, LWT, graph relationship update hoặc counter, phải có **operation ID ổn định, kết quả Indeterminate và đường đối soát**, không retry mù.

### 15.5. Tổng thời gian và retry amplification

Giả sử controller retry 3 lần, service retry 3 lần, Redis adapter retry 3 lần: tổng cộng có thể lên đến **27 lần downstream attempts** cho một yêu cầu. Thêm `flatMap` concurrency cao có thể gây retry storm trên một hệ đang quá tải. Chọn **một lớp chịu trách nhiệm retry**, overall deadline và budget, có backoff+jitter, circuit breaker/bulkhead khi phù hợp.

## 16. Reactive transaction: context và boundary là yêu cầu bắt buộc

Trong imperative Spring transaction, nhiều thiết kế truyền transaction context qua thread-bound state. Trong reactive transaction, pipeline có thể đổi thread; framework cần **reactive transaction manager và Reactor context** để các hoạt động tham gia đúng transaction.

### 16.1. Ví dụ transaction reactive chỉ trong MongoDB

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ReactiveOrderCommandService {
    private final TransactionalOperator mongoTx;
    private final ReactiveMongoOrderAdapter orders;

    ReactiveOrderCommandService(
            TransactionalOperator mongoTx,
            ReactiveMongoOrderAdapter orders) {
        this.mongoTx = mongoTx;
        this.orders = orders;
    }

    Mono<OrderRecord> moveToReserved(
            String tenantId, String orderId,
            long expectedVersion) {

        Mono<OrderRecord> operation =
            orders.conditionalTransition(
                tenantId, orderId,
                expectedVersion, "RESERVED");

        return mongoTx.transactional(operation);
    }
}
~~~

Đoạn trên chỉ có ý nghĩa khi `mongoTx` được tạo từ **ReactiveMongoTransactionManager** và `orders.conditionalTransition` dùng cùng database/resource/transaction context một cách tương thích. Class `ReactiveMongoOrderAdapter` là một abstraction của bài, không phải Spring Data built-in. Nội dung quan trọng là transaction quản lý **Publisher được subscribe** và commit/rollback theo tín hiệu completion/error.

Không dùng `@Transactional` imperative trên một method trả `Mono` rồi cho rằng transaction thread-local sẽ ở lại đến lúc Publisher thực thi. Kiểm tra chính xác transaction manager đang hoạt động; gọi `subscribe()` bên trong transaction service có thể làm work chạy ngoài boundary do framework quản lý.

### 16.2. Transaction không tự mở rộng tới kho khác

~~~java
return mongoTx.transactional(
    mongoOrders.updateOrder(orderId)
        .then(redisCache.set(cacheKey, value))
);
~~~

Việc đặt `Redis SET` vào trong một MongoDB reactive transaction **không khiến Redis participate trong MongoDB commit**. Nếu MongoDB rollback, Redis SET đã thực thi vẫn có thể tồn tại. Nên:

1. Commit nguồn có thẩm quyền với event/outbox nếu bảo đảm cần thiết.
2. Đồng bộ Redis/Cassandra/Neo4j như projections có thể replay/idempotent.
3. Xử lý lag và reconcile khi consumer thất bại.

Reactive composition chỉ là **điều phối execution**, không phải giao thức two-phase commit.

### 16.3. Một lỗi phổ biến: chèn blocking call giữa transaction reactive

~~~java
return reactiveMongoTx.transactional(
    reactiveOrders.update(orderId)
        .map(result -> {
            // SAI nếu sync Neo4j driver chạy trên event loop:
            blockingNeo4jDao.updateRelationship(orderId);
            return result;
        })
);
~~~

Điều này vừa có nguy cơ block event loop, vừa không có atomicity xuyên Neo4j và MongoDB. Nếu cần coordination, thiết kế command workflow/outbox/saga riêng, có nguồn quyết định và recovery policy.

### 16.4. Completion signal không hoàn toàn giống commit acknowledgment

Tùy driver/transaction manager, `onComplete` của **transactional Publisher** thường gắn với thành công ở boundary quản lý, nhưng lỗi mạng ngay khi commit có thể khiến outcome **không xác định** ở client. Đừng tự phát `onNext("APPLIED")` trước khi persistence/commit đã xác nhận theo hợp đồng; đừng gửi HTTP 200 sớm chỉ vì đã gọi `subscribe()`.

### 16.5. Context mang transaction/session, không phải ThreadLocal tùy tiện

Reactor scheduler có thể chuyển thread giữa operators. Không dùng một field mutable singleton hoặc `ThreadLocal<OrderTransaction>` tự tạo rồi giả định giá trị luôn đúng ở mọi callback. Dùng transaction abstraction chuẩn và truyền identity/version/business context có kiểm soát.

## 17. Cancellation và resource lifecycle: dừng đọc không chắc dừng ghi

Trong reactive, một subscriber có thể cancel vì client ngắt kết nối, timeout, `take(n)` hoặc downstream error. Cancellation là tín hiệu **không còn nhu cầu nhận dữ liệu** ở downstream, không phải mệnh lệnh rollback mọi effect đã xảy ra.

### 17.1. Ví dụ bị cancel ở HTTP layer

~~~text
HTTP client disconnects
        |
        v
WebFlux cancels subscription
        |
        +--> MongoDB cursor may be closed
        +--> Cassandra page fetching may stop
        +--> Redis command may already be sent
        +--> Neo4j transaction may already be committed
~~~

Nội dung chính xác tùy driver/server/protocol và thời điểm. Khi test, phải xác định có giải phóng cursor, connection, subscription và memory đúng hay không. **Không** giả định `doFinally(CANCEL)` chứng minh write đã rollback.

### 17.2. `doFinally` để cleanup/metrics, không để commit nghiệp vụ

~~~java
import reactor.core.publisher.SignalType;
import reactor.core.publisher.Flux;

Flux<OrderEvent> stream = eventReader.stream(tenantId, orderId)
    .doFinally(signal -> {
        // Chỉ telemetry/cleanup phù hợp; SignalType.CANCEL
        // không phải bằng chứng rollback.
        metrics.recordTermination(signal);
    });
~~~

Nếu cần cleanup một resource do application mở riêng cho subscription, dùng `usingWhen`/resource scope hoặc API close hỗ trợ async đúng semantics; tránh đóng một connection chia sẻ toàn ứng dụng khi một subscriber cancel. Với streaming transactions/cursors, kiểm tra driver cleanup và server resource limits.

### 17.3. Cold vs hot Publisher

Một cold publisher thường tạo lại work cho mỗi subscriber:

~~~java
Mono<OrderRecord> cold = Mono.defer(
    () -> repository.findById(orderId));

// Hai subscriptions có thể tạo hai DB operations:
cold.subscribe();
cold.subscribe();
~~~

Trong một controller WebFlux **không tự gọi `subscribe()`** chỉ để “khởi động” truy vấn; framework quản lý một subscription theo HTTP response. Với mutating Publisher, subscribe hai lần có thể tạo **hai write attempts**.

Một hot/shared stream (ví dụ Pub/Sub) có đặc tính khác: subscribers có thể nhận phần tử đang diễn ra chứ không replay toàn bộ quá khứ. `share()`, `publish()`, `cache()`, `replay()` có semantics khác nhau, không phải bộ công cụ xóa mọi vấn đề consistency.

### 17.4. `cache()` của Reactor không giống cache dữ liệu có authority

~~~java
Mono<OrderView> cachedMono =
    mongoOrderReader.read(tenantId, orderId).cache();
~~~

`Mono.cache()` có thể lưu lại tín hiệu thành công/empty/error và dùng lại cho subscribers tùy operator configuration. Nó không tự có chính sách thu hồi quyền, dữ liệu thay đổi, versioning, TTL phù hợp hoặc cache key cho nhiều user. Dùng `cache()` vô điều kiện ở singleton service với data nhạy cảm có thể phục vụ state đã cũ; phải xác định lifecycle/scope rất rõ.

## 18. Security context và logging xuyên async boundaries

Một ứng dụng nhiều tenant phải chắc chắn request nào cũng truy vấn đúng tenant được cấp quyền. Với luồng sync, code thường đọc principal từ request context rồi gọi DAO. Với reactive, code có thể chạy trên nhiều threads; **ThreadLocal/MDC mặc định không luôn truyền đúng qua mọi operator**.

### 18.1. Reactor Context dành cho dữ liệu scoped theo subscription

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<OrderView> loadOrderFromContext(String orderId) {
    return Mono.deferContextual(ctx -> {
        String tenantId = ctx.get("authorizedTenantId");
        return mongoOrderReader.read(tenantId, orderId);
    });
}

// Chỉ minh họa: authorizedTenant được tạo sau khi xác thực.
Mono<OrderView> result = loadOrderFromContext(orderId)
    .contextWrite(
        Context.of("authorizedTenantId", authorizedTenant));
~~~

`Context` scoped với subscription là công cụ truyền thông tin qua reactive chain. **Không chấp nhận tenant do client tự khai rồi cho vào Context với tên “authorizedTenantId”**; thông tin đó phải được xác thực từ security principal/policy trước. Trong Spring Security reactive, dùng cơ chế security context tương ứng, không invent một `ThreadLocal` bên ngoài pipeline.

### 18.2. Structured logs và tracing

Log nên có:

- Correlation/trace ID; service/operation name và backend type.
- Query shape/statement name, không log raw secrets hoặc PII.
- Latency từng MongoDB/Redis/Cassandra/Neo4j call, retries, queue wait, cancellation.
- Tenant group/partition theo chính sách bảo mật, không dùng raw ID làm high-cardinality metric label.
- Source version/operation ID cho reconciliation được bảo vệ quyền truy cập.

MDC có thể không tự propagate qua scheduler đổi thread; cần context propagation bridge thích hợp hoặc log từ các giá trị scoped explicit. Không đọc `Thread.currentThread().getName()` để suy ra request identity hay transaction ownership.

### 18.3. Reactive chain không phải security boundary

Một pipeline có thể bị tái subscribe/retry, hoặc một request bị cancel khi role/ACL đổi. Phải áp kiểm tra quyền hiện hành ở nơi đọc nội dung nhạy cảm/thực hiện mutation theo threat model, chứ không dựa vào việc `subscribe` đã xuất phát từ một HTTP request từng được xác thực.

## 19. Chọn mô hình dựa trên số liệu, không chỉ số threads

Một benchmark so sánh sync, virtual threads và reactive chỉ hữu ích nếu **cùng access pattern, dataset, consistency, pool sizes và failure policy**. Nếu một phiên bản chạy ba queries tuần tự còn phiên bản khác dùng `Mono.zip` để fan-out, bạn đang so sánh **cả orchestration strategy**, không chỉ blocking với non-blocking.

### 19.1. Ma trận kịch bản thử nghiệm

| Kịch bản | Sync platform threads | Sync virtual threads | Native reactive |
| --- | --- | --- | --- |
| Đọc một Order theo ID, latency thấp | Baseline đơn giản | Có thể tương đương; cần đo | Có thêm operator overhead nhưng ít thread chờ |
| 5 backend calls độc lập, I/O latency cao | Tuần tự hoặc thread pool | Overlap dễ với executor | `zip`/`flatMap` overlap |
| 10.000 HTTP connections chủ yếu chờ | Có thể cần nhiều platform threads/queue | Có thể giảm chi phí thread chờ | Có thể dùng ít event-loop threads nếu end-to-end non-blocking |
| Nén JSON/crypto CPU-heavy | Phụ thuộc CPU pool | Phụ thuộc CPU pool | Không lợi hơn về cores, có nguy cơ block loop |
| Streaming nhiều rows/events | Iterator/cursor rõ nhưng tiêu thụ thread | Thread rẻ hơn, vẫn thiếu demand protocol | Flux/backpressure/cancellation có thể hợp |
| Driver chỉ có blocking API | Native, ít complexity | Thường đáng thử | `boundedElastic` bridge, vẫn thread chờ |
| Transaction nhiều writes có rule nghiêm | Có thể đơn giản trong imperative API | Cùng correctness boundary | Cần reactive transaction manager/context |
| Multi-store saga/outbox | Đòi hỏi idempotency/recovery | Đòi hỏi tương tự | Đòi hỏi tương tự; composition không tự atomic |

Không đánh đồng “reactive có ít threads” với “reactive đáp ứng nhanh hơn”. Khi DB đã saturated, tăng concurrent in-flight có thể **làm latency p99 xấu đi** dù CPU Java giảm.

### 19.2. Điều kiện benchmark tối thiểu

1. Cố định **Java version, heap, GC, machine/container quotas, driver versions** và network topology.
2. Dùng cùng dataset, keys, query shapes, consistency levels/driver options và cache hit rate.
3. Khởi động warmup đủ trước khi thu mẫu; tách connection startup khỏi request steady state.
4. Tăng offered load có kiểm soát, từ concurrency thấp đến gần saturation.
5. Đo throughput, p50/p95/p99 latency, request timeout/error, retry count, số in-flight và queue depth.
6. Theo dõi CPU, heap/off-heap, thread/carrier thread, event-loop lag, GC, driver pool utilization, coordinator/Redis server load.
7. Thử **một backend chậm**, **một backend mất kết nối**, **client disconnect** và giới hạn request deadline.
8. Chạy đủ mẫu lặp lại, không kết luận từ một biểu đồ hoặc một request.

Với WebFlux, bật **event-loop blocking detection**/profiling phù hợp và xem stack traces; với virtual threads, đo pinning, scheduler/carrier behavior và connection pool. Một pipeline Reactor có thể dùng rất ít threads nhưng giữ hàng trăm MB pending buffers nếu backpressure/paging sai.

### 19.3. Các metric nên đặt cạnh nhau

| Metric | Diễn giải |
| --- | --- |
| `http_in_flight` / p99 latency | Request volume và thời gian chờ tổng |
| `backend_in_flight` theo kho | Số operations đang chờ từng database |
| `db_pool_wait_ms` | Tải vượt connection pool hay không |
| `event_loop_blocked_ms` | Có blocking work trên event loop không |
| `bounded_elastic_queue_depth` | Bridge blocking đang tích tụ hay không |
| `virtual_thread_count`/pinning | Chi phí virtualization thực tế |
| `reactive_buffer_size`/drops | Có overflow hoặc mất events không |
| `page_fetch_count` / rows received | Có fetch/scan quá nhiều không |
| `transaction_retry_total` | Transient errors, side effect replay risk |
| `indeterminate_write_total` | Commit chưa rõ cần reconciliation |
| `source_version_lag` | Projection/cache trễ, không liên quan sync/reactive |
| `authorization_failures` | Tính đúng đắn và bảo mật của pipeline |

Tên metrics là **đề xuất cho ứng dụng**, không nhất thiết là tên exporter chuẩn có sẵn ở mọi driver. Không đưa raw order ID, user ID hoặc operation ID làm metric labels vô giới hạn.

### 19.4. Bảng chọn cuối cho một đội Java

| Điều kiện đang có | Quyết định có cơ sở |
| --- | --- |
| Ứng dụng MVC dùng blocking Mongo/Neo4j, đáp ứng tốt | **Giữ sync**, tối ưu query, index, data model và pool trước |
| MVC nhiều I/O-bound requests, đang thiếu threads, Java 21 | **Benchmark virtual threads** với giới hạn backend concurrency |
| WebFlux có native Mongo/Redis reactive drivers, many I/O waits | **Giữ pipeline non-blocking**, không chèn `.block()` |
| WebFlux chỉ có một thư viện Cassandra/Neo4j sync | Thử **native async** hoặc cô lập bằng `boundedElastic`; đo queue, không giấu blocking |
| Batch đọc hàng triệu events, consumer chậm | **Publisher/backpressure + bounded paging**, durable checkpoint khi cần |
| Transaction phải bảo đảm business invariant | Chọn **authority và locking/conditional write** trước, rồi chọn API |
| Hệ đang có lỗi stale projection, cross-tenant, duplicate writes | Sửa **consistency/security/idempotency** trước khi tối ưu thread model |

## 20. Kiểm thử đúng ngữ nghĩa reactive với Reactor Test

Unit tests chỉ dùng mocks có thể kiểm tra logic composition, nhưng không chứng minh driver native non-blocking, connection cleanup, timeout semantics hoặc backpressure tới server. Cần test ở nhiều tầng.

### 20.1. `StepVerifier` kiểm tra emissions, empty và error

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveOrderReaderTest {

    @Test
    void foundEmitsOrderAndCompletes() {
        Mono<OrderView> result =
            Mono.just(new OrderView("O-101", "NEW"));

        StepVerifier.create(result)
            .expectNextMatches(
                view -> "O-101".equals(view.orderId())
                        && "NEW".equals(view.status()))
            .verifyComplete();
    }

    @Test
    void missingOrderIsNotTheSameAsDatabaseTimeout() {
        Mono<OrderView> missing =
            Mono.error(new OrderNotFoundException("O-404"));

        StepVerifier.create(missing)
            .expectError(OrderNotFoundException.class)
            .verify();

        Mono<OrderView> failed =
            Mono.error(new IllegalStateException("DB unavailable"));

        StepVerifier.create(failed)
            .expectError(IllegalStateException.class)
            .verify();
    }
}
~~~

`OrderNotFoundException` là một exception domain tự định nghĩa trong ứng dụng. Các tests trên là **mẫu kiểm tra tín hiệu**, chưa là suite compile/run hoàn chỉnh nếu chưa có dependency `reactor-test` và các types/domain classes. Trong thực tế phải kết nối test với `ReactiveOrderReader`, không chỉ kiểm tra Reactor `Mono.just`; mục đích ở đây là hiểu cách `StepVerifier` phân biệt completion và error.

### 20.2. Kiểm tra lazy subscription

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger executions = new AtomicInteger();
Mono<String> cold = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("O-101");
});

assertEquals(0, executions.get()); // mới lắp pipeline

StepVerifier.create(cold).expectNext("O-101").verifyComplete();
assertEquals(1, executions.get());

StepVerifier.create(cold).expectNext("O-101").verifyComplete();
assertEquals(2, executions.get()); // mỗi subscription là một run
~~~

Thử tương tự với một mock native async driver để chứng minh code **chưa gửi network request trước subscription** khi dùng `Mono.defer`. Nếu một write Publisher được subscribe hai lần, test phải thấy hai write attempts hoặc idempotency mechanism hợp lệ, không giả định Reactor tự chống lặp.

### 20.3. Kiểm tra demand/backpressure

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 10);

StepVerifier.create(source, 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenRequest(7)
    .expectNextCount(7)
    .verifyComplete();
~~~

Test trên chứng minh `Flux.range` tuân thủ demand, **không** chứng minh MongoDB cursor hoặc Redis pubsub có backpressure end-to-end. Muốn đánh giá driver, cần integration test với nhiều rows, downstream chậm, theo dõi page fetch/buffer/bytes và đảm bảo cancellation giải phóng tài nguyên.

### 20.4. Kiểm tra không chặn event loop

Tạo một WebFlux endpoint thực gọi MongoDB/Redis/Neo4j trong test container; trong quá trình tải:

- Không có `Thread.sleep`/`Future.get()`/`block()` trên event-loop threads.
- Block detector/profiler (ví dụ công cụ thích hợp theo Reactor/JDK) không ghi nhận blocking I/O bất ngờ.
- p99 latency của endpoints độc lập không tăng mạnh vì một query chậm chạy trên event loop.
- `boundedElastic` bridge có queue/threads tối đa và không nuốt lỗi khi saturated.

Đừng nhầm “HTTP response vẫn tới” với “event loop không bị block”. Một endpoint có thể hoạt động khi một người dùng thử nhưng gây starvation dưới tải.

### 20.5. Kiểm tra concurrency và output ordering

Với `Flux.fromIterable(ids).flatMap(load, 16)`:

1. Instrument số concurrent `load` operations đang active.
2. Assert không vượt quá 16 **trong pipeline đó**.
3. Cho các calls hoàn tất khác thứ tự input; `flatMap` có thể phát khác thứ tự.
4. Nếu hợp đồng yêu cầu đúng thứ tự, thử `concatMap` hoặc `flatMapSequential`.
5. Đo memory buffering khi query đầu rất chậm còn các query sau rất nhanh.

### 20.6. Kiểm tra caching và fallback

- Redis `Mono.empty` → fallback MongoDB.
- Redis timeout → fallback **chỉ theo policy**; có metric.
- MongoDB empty → Order NotFound; **không** bị `zip` với optional cache làm mất/hợp thức hóa.
- MongoDB timeout → infrastructure error; không transform thành NotFound.
- Cached Order thuộc tenant khác hoặc ACL cũ → bị từ chối.
- Hai requests đồng thời cache miss → đánh giá cache stampede/single-flight/budget, không giả định reactive giúp tránh được.

### 20.7. Kiểm tra cancellation sau write

Fault test trong staging:

~~~text
T0 create write Publisher
T1 subscribe và gửi mutation với operationId=op-7
T2 server có thể commit
T3 client timeout/cancel trước khi nhận response
T4 lookup decision by operationId ở authority
T5 xác nhận không ghi hai lần khi retry/recover
~~~

Không chạy `retryWhen` vô điều kiện cho Redis increment hoặc Cassandra counter. Đối với Mongo/Neo4j conditional write, kiểm thử đúng expected version/transaction state và unknown commit semantics.

### 20.8. Ma trận test đa kho

| Kho | Trường hợp bắt buộc |
| --- | --- |
| MongoDB | Sync vs native reactive mapping, empty vs timeout, cursor/page limit, transaction/commit ambiguity |
| Redis | Sync/async/reactive GET, nil vs error, TTL, atomic commands, connection-scoped transactions, cancellation |
| Cassandra | Full partition key, consistency level, async page boundary, LWT `[applied]`, timeout/unknown write |
| Neo4j | Optional edge vs root missing, reactive mapping, duplicate relationships, transaction retries/version CAS |
| Cross-store | Source authority vs projection lag, ACL scope, deadline, outbox/replay, idempotency và reconciliation |

Unit test một `Mono` với `StepVerifier` không thay thế các loại test này. Worker chỉ soạn nội dung ở STEP 4; các tests được triển khai/chạy và vòng QA chuyên môn thuộc các bước kiểm định tiếp theo.

## 21. Chiến lược chọn và chuyển đổi client theo ranh giới ứng dụng

Không cần chuyển đổi toàn bộ hệ thống sang reactive cùng một lúc. Một lộ trình thực tế có thể bắt đầu bằng **đo nút thắt**, chọn một endpoint I/O-bound phù hợp, thử triển khai thay thế và giữ nguyên business invariants.

### 21.1. Giai đoạn 1 — lập bản đồ call graph

~~~text
HTTP GET /orders/{id}
  |
  +-- Auth (JWT verification, policy)       CPU / optional I/O
  +-- MongoDB Order                         blocking / reactive?
  +-- Redis cache                           blocking / reactive?
  +-- Cassandra recent events               blocking / async?
  +-- Neo4j Courier graph                   blocking / reactive?
  +-- JSON serialization                    CPU
~~~

Với từng cạnh, ghi:

- Lời gọi có blocking không, có native async/reactive API không?
- Trung bình/p95/p99 latency, timeout/deadline, retry policy.
- Dependency nào phải chạy sau auth/Order, dependency nào có thể fan-out.
- Trả 0–1 hay N values, cursor/paging lifecycle ra sao.
- Có source-of-truth/transaction/mutation không, ảnh hưởng rollback/cancel thế nào.
- Ai sở hữu connection/session/transaction và khi nào đóng?

Không đánh giá bằng tên class `Reactive*` mà chưa kiểm tra implementation và SDK thực tế.

### 21.2. Giai đoạn 2 — làm sạch ngữ nghĩa trước khi tối ưu

Đảm bảo:

1. MongoDB Order missing khác MongoDB timeout.
2. Redis cache miss khác source NotFound.
3. Cassandra/Neo4j projection lag không trở thành business false.
4. Tenant/ACL được xác thực, không bị mất khi đổi scheduler.
5. Write có operation ID/conditional write và đường đối soát unknown commit.
6. HTTP deadline và retry budget nhất quán.

Nếu version imperative đang map mọi exception thành `null` hoặc không có idempotency, chuyển sang Reactor có thể chỉ làm những lỗi đó **khó debug hơn**.

### 21.3. Giai đoạn 3 — thử từng phương án trên cùng endpoint

- **Phương án A:** giữ MVC sync, tối ưu index/query/caching trước.
- **Phương án B:** Java 21 virtual threads + sync driver, giữ concurrency budget.
- **Phương án C:** WebFlux/native reactive drivers, ghép publishers và giữ context.
- **Phương án D:** native async driver + `CompletionStage`, có thể hợp khi chỉ có một kết quả và không cần streaming.

Đo cùng fixture/load, network delays và failure injection. Chọn phương án có **correctness, maintainability, operability và hiệu năng** đáp ứng SLA; không có yêu cầu phải dùng một mô hình duy nhất cho mọi service.

### 21.4. Giai đoạn 4 — migrate có kiểm soát

~~~text
Legacy endpoint
  |
  +-- Instrument latency/errors
  |
  +-- Add integration tests for business outcomes
  |
  +-- Introduce new data-access interface
  |
  +-- Implement native async/reactive adapter
  |
  +-- Canary route limited traffic
  |
  +-- Compare responses, throughput, p99 and DB load
  |
  +-- Promote if all correctness and SLO gates pass
  |
  +-- Roll back if cancellation/retry/backpressure breaks
~~~

Đừng chuyển các class repository sang `Mono` trong khi implementation còn `Mono.just(blockingCall())`, rồi tuyên bố đã chuyển sang non-blocking. Nếu còn blocking dependency, **thể hiện rõ ở architecture** và cách ly/budget nó.

### 21.5. Tiêu chí chấp nhận khi chuyển đổi

| Gate | Cần xác minh |
| --- | --- |
| **Correctness parity** | Cùng input/authority state cho cùng output; không biến timeout thành empty |
| **Security parity** | Tenant/ACL được kiểm tra đúng sau scheduler hops và retries |
| **Transaction parity** | Commit/rollback, version CAS, idempotency đúng theo backend |
| **Resource lifecycle** | Sessions, cursors, connections, subscriptions được đóng khi complete/error/cancel |
| **Demand/concurrency** | Không vượt in-flight budget, buffer không tăng vô hạn |
| **Latency & throughput** | p95/p99, error/timeout rate đạt SLA dưới tải giống thực tế |
| **Fallback** | Search/cache outage không phá nguồn có thẩm quyền hoặc fail-open quyền |
| **Observability** | Có traces/metrics cho scheduler queue, backend retry, unknown commit |
| **Rollback plan** | Có cách quay về sync path khi canary không đạt |

### 21.6. Một số lựa chọn không nên thực hiện

- Đổi mọi DAO thành `Mono` và gọi `.block()` ở tầng service/controller.
- Tạo một `Session`/`MongoClient` cho từng element phát ra từ `Flux`.
- Dùng `parallel()`/`flatMap` không giới hạn để “tối đa throughput”.
- Gửi fire-and-forget `subscribe()` cho write rồi trả HTTP 200.
- Retry mọi `onError` kể cả business conflict, validation hoặc payment write không idempotent.
- Lưu `Mono.cache()` chung trên toàn service cho dữ liệu theo tenant mà không có phạm vi auth.
- Cho rằng MongoDB reactive transaction bao gồm Redis, Cassandra và Neo4j.
- Thay `SELECT/MATCH` sai data model bằng reactive rồi kỳ vọng query trở nên rẻ.

## 22. Bài tập tình huống: chọn client theo từng đường xử lý

Một nền tảng Java có bốn luồng:

~~~text
Flow A: GET /orders/{id}
  MongoDB single document + Redis cache

Flow B: GET /orders/{id}/overview
  MongoDB Order + Cassandra recent events + Neo4j Courier

Flow C: GET /orders/{id}/events/stream
  Long-lived event stream, slow HTTP clients

Flow D: POST /orders/{id}/reserve
  Inventory conditional write + Order state + outbox
~~~

Hệ thống đang dùng Spring MVC, MongoDB sync driver và Neo4j sync driver. Redis đã dùng Lettuce, Cassandra dùng Java Driver 4.x. Đội ngũ dự định thêm WebFlux và Java 21. **Không phải bốn flows đều bắt buộc reactive.**

### 22.1. Nhiệm vụ 1: xác định return type và mô hình execution

Đối với từng flow, chọn một hoặc nhiều phương án: `T` sync, `CompletionStage<T>`, `Mono<T>`, `Flux<T>`, virtual threads. Giải thích:

- Entry point dùng thread-per-request hay event loop?
- Đường xử lý có native non-blocking drivers không?
- Data cardinality là 0–1 hay 0–N?
- Backend nào là authority, backend nào là cache/projection?
- Có cần backpressure, explicit cursor/ack hay chỉ một response?
- Expected concurrency, latency budget và hạn chế database?

Một phương án hợp lý có thể là **A sync, B async, C Flux, D sync/transaction** nếu transaction manager/domain hiện tại phù hợp. Nhưng nếu cả service đã WebFlux native reactive, **A/B cũng có thể dùng Mono**. Điểm chấm là lý do và bằng chứng, không phải số lượng Mono/Flux.

### 22.2. Nhiệm vụ 2: dựng hai implementation của Flow A

1. Viết `MongoTemplate.findOne` đồng bộ với tenant scope.
2. Viết `ReactiveMongoOperations.findOne` reactive và trả `Mono<OrderView>`.
3. Redis cache miss phải fallback MongoDB; lỗi cache phải có policy rõ.
4. Tạo test: Order missing; cache miss; MongoDB timeout; wrong tenant; cache stale.
5. Đo latency và CPU/threads/pool utilization dưới cùng tải; không bỏ qua warmup và index.

### 22.3. Nhiệm vụ 3: Flow B có fan-out hạn chế

~~~text
Authorized tenant
  -> MongoDB Order exists?
      |-- no  -> NotFound
      |-- yes -> Mono.zip(
                   Redis optional cache,
                   Cassandra recent events capped at 30,
                   Neo4j optional Courier
                 )
              -> DTO
~~~

Kiểm tra:

- Cassandra chưa có events ⇒ trả `events=[]`, không làm Order biến mất.
- Neo4j không có Courier ⇒ nullable/optional Courier hợp lệ.
- Redis key missing ⇒ không làm `Mono.zip` complete empty.
- MongoDB timeout ⇒ hạ tầng lỗi, không NotFound.
- Cross-tenant Courier link ⇒ không trả dữ liệu trái quyền.
- Tổng downstream calls và concurrency nằm trong budget.

### 22.4. Nhiệm vụ 4: Flow C và backpressure

1. Chọn nguồn event cụ thể: Redis Streams, Cassandra paging, MongoDB change stream hoặc một broker có bảo đảm phù hợp.
2. Viết `Flux<OrderEvent>` với max in-flight/buffer, per-request limits và checkpoint nếu cần replay.
3. Dùng `StepVerifier` yêu cầu từng `n` items rồi xác minh publisher tuân thủ demand trong test.
4. Giả lập client SSE chậm, client disconnect và reconnection.
5. Trả lời: `cancel()` có giải phóng driver cursor/stream resources không? Những events nào đã được ack/commit? Khi reconnect có duplicate hay loss?
6. Không dùng `onBackpressureDrop` cho payment/order state events nếu business cần bảo đảm không mất.

### 22.5. Nhiệm vụ 5: Flow D với giao dịch và retry đúng

1. Định nghĩa source-of-truth cho Inventory/Order và invariant “không reserve quá số hàng”.
2. Ghi reserve bằng conditional write/transaction có idempotency key.
3. Nếu hai requests cùng muốn món cuối, nhiều nhất một reservation được commit theo rule.
4. Test client timeout **sau server commit**, đọc decision bằng operation ID và không trừ tồn lần hai.
5. Chứng minh `Mono.timeout`, `retryWhen`, virtual threads và `CompletionStage` **không thay** database transaction boundary.
6. Nếu Redis/Cassandra/Neo4j cần cập nhật sau quyết định, thiết kế outbox/consumer idempotent và đo lag.

### 22.6. Nhiệm vụ 6: kiểm thử performance và recovery

Thực hiện cùng một workload bằng:

| Bản thử | API/entry point | Điều cần đo |
| --- | --- | --- |
| A | Spring MVC + sync Mongo/Neo4j drivers | Platform threads, p99 latency, pool wait |
| B | Spring MVC + Java 21 virtual threads | Carrier/pinning, concurrency budget, p99 |
| C | WebFlux + native reactive Mongo/Redis, Cassandra async | Event-loop lag, scheduler queues, DB in-flight |
| D | WebFlux + `boundedElastic` bridge cho legacy blocking driver | boundedElastic queue/threads, event-loop responsiveness |

Mỗi bản phải có **cùng data model, timeout policy, số queries, business outcomes và authorization**; nếu có thay đổi khác (fan-out vs sequential), hãy báo cáo riêng ảnh hưởng đó. Chạy benchmark có warmup, tải tăng dần, một downstream bị làm chậm và workload hỗn hợp read/write.

### 22.7. Bài tập lỗi cố ý: tìm và sửa

Xem đoạn sau:

~~~java
Mono<OrderView> broken(String id) {
    return Mono.just(blockingMongoDao.find(id))
        .flatMap(order -> {
            redis.reactive().incr("global-counter")
                .retry(5)
                .subscribe(); // fire and forget mutation
            return neo4jReactiveReader.findCourier(id)
                .map(c -> new OrderView(id, c.status()));
        })
        .onErrorResume(error -> Mono.empty());
}
~~~

Liệt kê ít nhất tám vấn đề:

1. `blockingMongoDao.find` chạy eager khi gọi `broken`.
2. Chạy trên WebFlux event loop có thể block toàn server.
3. `Mono.just(null)` ném lỗi khi Order không có, không có NotFound contract rõ.
4. `INCR` không idempotent nhưng bị retry mù.
5. `subscribe()` thủ công khiến transaction/HTTP response không chờ mutation và khó cancel/reconcile.
6. Không có tenant scope/authorization cho Mongo/Neo4j calls.
7. Neo4j Courier optional empty có thể làm toàn pipeline thành empty dù Order tồn tại.
8. `onErrorResume -> Mono.empty` nuốt cả database outage/schema errors.
9. Không có timeout/budget/operation ID cho mutation.
10. Cross-store writes không có authority/transaction boundary.

Viết lại theo mô hình đã chọn, với **nguồn Order có thẩm quyền**, Redis chỉ đọc cache nếu cần, Courier optional được biểu diễn rõ và mọi mutation được chuyển sang một command flow riêng có idempotency/conditional write.

### 22.8. Tiêu chí chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Phân biệt sync/async/reactive | Trình bày đúng blocking, future và publisher/backpressure |
| Chọn đúng entry point | Không block WebFlux event loop; biết sync/virtual threads cũng hợp lệ |
| Xử lý optional/empty | Cache miss, Order NotFound, missing Courier khác nhau |
| Giới hạn tải | Có concurrency/page/bytes/deadline budget, không unbounded buffer |
| Error semantics | Timeout không thành NotFound, retry không trùm mọi lỗi |
| Transaction | Reactive transaction đúng context/backend; không nói cross-store atomic |
| Idempotency | Cancellation/timeout sau commit không tự replay non-idempotent write |
| Security | Tenant/ACL không bị mất do async scheduler/context |
| Performance evidence | p95/p99, in-flight, pool wait và load được đo công bằng |
| Failure testing | Có test subscriber cancel, driver error, index/projection lag và unknown commit |

## 23. Tổng kết và tài liệu tham khảo

**Sync client** hợp với luồng imperative rõ ràng, CRUD/batch vừa phải hoặc workload cần tính đơn giản, nhất là khi performance đã đáp ứng. **Native asynchronous client** giúp chờ một kết quả mà không nhất thiết giữ thread chờ. **Reactive client** hữu ích cho pipeline I/O-bound non-blocking, nhiều dữ liệu và backpressure, nhưng chỉ khi cả đường đi thực sự tuân thủ lifecycle/scheduling/demand.

**Virtual threads của Java 21** có thể giúp code blocking phục vụ nhiều I/O tasks với chi phí thread tốt hơn, nhưng không tự tăng sức chứa database, không có Reactive Streams backpressure và không cải thiện transaction semantics. `Mono.fromCallable(...).subscribeOn(boundedElastic)` là một adapter cách ly blocking, **không phải native non-blocking database driver**.

Khi kết hợp MongoDB, Redis, Cassandra và Neo4j, phải giữ những ranh giới sau:

- **Đọc entity gốc thành công nhưng không có row** khác **cache miss, optional relationship thiếu và database timeout**.
- **`Mono.zip` và `flatMap` không tạo giao dịch phân tán**; writes có commit/rollback riêng.
- **Retry và resubscribe có thể chạy lại side effects**; timeout/cancellation sau write không chứng minh rollback.
- **Backpressure không thay dataset limits**; driver buffers, cursor paging và database pool vẫn cần kiểm soát.
- **Tenant security, version/CAS và source-of-truth** phải được kiểm tra cả trong reactive pipeline lẫn imperative code.
- **Số threads thấp hơn không đủ chứng minh tốt hơn**; cần so sánh latency p95/p99, throughput, memory, connection saturation, failures và khả năng bảo trì.

### Tài liệu kỹ thuật chính thức để đối chiếu version

- [Reactive Streams Specification](https://www.reactive-streams.org/): protocol `Publisher/Subscriber/Subscription` và backpressure.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, operator, scheduler và retry.
- [Reactor FAQ — Wrapping a synchronous blocking call](https://projectreactor.io/docs/core/release/reference/faq.html#faq.wrap-blocking): `Mono.fromCallable` và `boundedElastic`.
- [Spring WebFlux Reference](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive web server, execution và WebFlux integration.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): synchronous/reactive operations và transactions.
- [MongoDB Java Reactive Streams Driver](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/): MongoDB native reactive publishers.
- [Lettuce Reference — Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/): Redis sync/async/reactive command models.
- [Apache Cassandra Java Driver 4.x — Asynchronous API](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/): async results và paging.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sync/async/reactive models, sessions, transactions.
- [Spring Data Neo4j Reference](https://docs.spring.io/spring-data/neo4j/reference/): reactive repositories và graph mapping.
- [Java 21 Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual threads và giới hạn.

**Thông điệp cuối:** *Chọn client theo cách ứng dụng nhận request, chờ I/O, truyền nhiều phần tử, chịu tải và commit quyết định — không chọn chỉ vì chữ “reactive” trong API. Một pipeline đúng phải vừa nhanh đủ mức, vừa giữ nguyên ý nghĩa của dữ liệu, lỗi, quyền và giao dịch.*
