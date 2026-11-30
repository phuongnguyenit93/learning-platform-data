# Truyền lỗi, timeout và hủy thao tác qua chuỗi xử lý

Một API Java nhận yêu cầu đặt hàng, đọc trạng thái từ MongoDB, kiểm tra Redis cache, gọi một dịch vụ tính phí rồi ghi lại sự kiện. Trên đường thành công, chuỗi xử lý bất đồng bộ có vẻ đơn giản: mỗi bước trả `Mono` hoặc `CompletionStage`, bước tiếp theo chờ dữ liệu rồi xử lý. Nhưng điều gì xảy ra nếu Redis mất kết nối, MongoDB phản hồi chậm, client HTTP ngắt kết nối, hoặc timeout đến **sau khi lệnh ghi đã được server áp dụng**?

Nếu ứng dụng coi mọi timeout là “chắc chắn chưa ghi”, tự retry không giới hạn hoặc bắt mọi lỗi rồi trả dữ liệu mặc định, nó có thể tạo thanh toán trùng, làm mất lỗi cần quan sát và khiến các request tiếp tục chạy dù người dùng đã hủy. **Lỗi, hết thời gian và hủy thao tác là ba hiện tượng khác nhau**; chúng cần được truyền qua chuỗi xử lý theo những quy tắc tường minh, đồng thời phải hiểu rằng việc ngừng chờ ở client không đồng nghĩa rollback ở database.

Bài **“Truyền lỗi, timeout và hủy thao tác qua chuỗi xử lý”** thuộc chương **Bất đồng bộ và phản ứng**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách Java truy cập NoSQL document, key–value, wide-column và graph; thực hành driver và thiết kế đọc/ghi với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài dùng **Project Reactor** (API `Mono`/`Flux`) và Spring WebFlux làm trọng tâm; các nguyên tắc cũng áp dụng khi dùng `CompletionStage`, asynchronous driver hoặc reactive driver khác. Những API cụ thể phụ thuộc phiên bản driver/framework triển khai và phải được kiểm thử trên môi trường thật.

**Kết quả mong đợi:** người học có thể thiết kế chuỗi xử lý có deadline rõ ràng, phân biệt lỗi nghiệp vụ với lỗi kỹ thuật, dùng fallback/retry đúng trường hợp, truyền tín hiệu cancellation, quản lý tài nguyên, bảo vệ những lệnh ghi có kết quả chưa xác định, đưa lỗi ra HTTP/API nhất quán và kiểm chứng bằng test thời gian ảo, lỗi mạng, tải song song và fault injection.

## 1. Ba kết quả trên một pipeline không phải một loại sự kiện

Reactive Streams định nghĩa luồng tín hiệu giữa `Publisher`, `Subscriber` và `Subscription`. Với Reactor:

- `onNext(value)` truyền phần tử dữ liệu. `Flux` có thể phát 0..N phần tử; `Mono` thường có 0 hoặc 1 phần tử.
- `onComplete()` kết thúc thành công; nó không nhất thiết đồng nghĩa đã phát một value (một `Mono.empty()` là thành công nhưng rỗng).
- `onError(Throwable)` kết thúc có lỗi; sau đó publisher không tiếp tục phát `onNext`/`onComplete`.
- `cancel()` là tín hiệu **đi ngược từ subscriber lên upstream** để nói không còn nhu cầu nhận phần tử. Nó không phải một tín hiệu `onError` bắt buộc được phát cho downstream.

```text
Subscriber / HTTP caller
       |
       | subscribe() / request(n)
       v
MongoDB -> Redis -> External service -> map DTO
       |
       +---- onNext ------------------------------> subscriber
       +---- onComplete --------------------------> subscriber
       +---- onError(exception) ------------------> subscriber
       ^
       |
Subscriber cancel() ----> operators ----> upstream subscription
```

Đường trên là mô hình **logic**, không hàm ý các bước được thực thi đồng thời hay mọi nguồn đều có thể bị hủy vật lý.

### So sánh theo kết quả quan sát

| Hiện tượng | Tín hiệu Reactor thường thấy | Điều có thể khẳng định | Không được suy diễn |
| --- | --- | --- | --- |
| Có dữ liệu, hoàn tất | `onNext` rồi `onComplete` | Pipeline trả kết quả thành công | Các read model bên ngoài đều đã đồng bộ |
| Không tìm được record | `onComplete` không có `onNext` | Truy vấn hoàn tất và không trả phần tử | Cluster ngừng hoạt động |
| Lỗi validation | `onError` với lỗi input/domain | Yêu cầu không hợp lệ theo hợp đồng | Retry sẽ tự sửa input |
| Lỗi kết nối/timeout | `onError` | Client không nhận kết quả như mong muốn | Lệnh ghi chắc chắn rollback |
| Hủy subscription | `cancel` từ downstream | Caller không cần nhận thêm dữ liệu | Server chắc chắn ngừng lệnh hoặc xóa thay đổi |
| Timeout operator | Thường `onError(TimeoutException)` ở downstream và cancel upstream | Hết hạn chờ theo đồng hồ operator | Đã hủy thành công tác vụ vật lý ở database |

**Cancellation không phải một kết quả nghiệp vụ.** Một lệnh đã commit có thể vẫn commit dù subscriber hủy. Với luồng chỉ đọc, hủy giúp tiết kiệm việc fetch và giải phóng kết nối nếu driver hỗ trợ; với luồng ghi, cần idempotency và đối soát.

## 2. Chuỗi xử lý lazy và ranh giới subscribe

Đa số `Mono`/`Flux` được tạo từ driver reactive là **cold publishers**: mô tả công việc trước, thực thi khi có subscription. Ví dụ:

```java
Mono<String> query = repository.findById(orderId)
    .map(OrderDocument::status)
    .doOnSubscribe(s -> log.debug("Order query subscribed"));

// Ở đây chỉ tạo một pipeline. Khi subscription xảy ra,
// driver mới bắt đầu tương tác theo hợp đồng của publisher.
return query;
```

Đây là snippet trong một service có `repository`, `orderId`, `log` và record `OrderDocument`; không phải class độc lập. Không kết luận mọi publisher đều cold: `share()`, `cache()`, một hot source hoặc code tự `subscribe()` có thể thay đổi lifecycle.

**Không gọi `subscribe()` thủ công ở giữa request handler** rồi trả response “thành công” ngay:

```java
// SAI: tạo subscription độc lập và làm mất ranh giới lỗi/hủy.
public Mono<String> updateOrder(String orderId) {
    repository.updateStatus(orderId, "PAID")
        .subscribe(); // fire-and-forget không được quản lý
    return Mono.just("OK");
}
```

Ở đây HTTP response không biết update thành công, thất bại hay đã bị hủy. Nếu client ngắt kết nối, subscription tự tạo vẫn chạy. Với một chuỗi có ranh giới rõ, trả publisher mà framework sở hữu subscription:

```java
// ĐÚNG HƯỚNG: không subscribe bên trong service.
public Mono<String> updateOrder(String orderId) {
    return repository.updateStatus(orderId, "PAID")
        .thenReturn("OK");
}
```

Nếu nghiệp vụ **thật sự** cần background job, hãy đưa lệnh vào queue/outbox/job scheduler có cơ chế retry/checkpoint, không lấy việc tự `subscribe()` làm durable execution engine.

## 3. Phân loại lỗi trước khi chuyển đổi hoặc retry

Không nên viết `onErrorResume(e -> Mono.empty())` cho cả chuỗi: nó biến lỗi cơ sở dữ liệu thành “không có đơn hàng” và che mất những tín hiệu cần khắc phục.

| Nhóm | Ví dụ | Ý nghĩa | Chính sách thường phù hợp |
| --- | --- | --- | --- |
| **Validation** | Tenant/ID rỗng, số âm, vector sai dimension | Input không hợp lệ | Trả 400/422 theo API; không retry |
| **Not found** | Query nguồn thành công nhưng không có row | Kết quả hợp lệ, tùy nghiệp vụ | `Mono.empty()`/404, không báo outage |
| **Business conflict** | Version CAS không khớp, trùng operation ID khác payload | Quy tắc nghiệp vụ không thỏa | 409 hoặc lỗi domain rõ; không retry mù |
| **Authentication/authorization** | Token thiếu quyền, caller sai tenant | Không được phép | 401/403 theo chính sách; không fallback qua nguồn khác |
| **Transient infrastructure** | Một node tạm unavailable, network reset | Có thể hồi phục | Retry có hạn nếu thao tác an toàn |
| **Timeout/read budget** | Đọc chậm vượt SLA | Không kịp trả kết quả | Lỗi deadline, fallback đọc nếu chấp nhận được |
| **Write outcome unknown** | Mất response sau khi gửi lệnh ghi | Chưa biết lệnh đã commit chưa | Trả UNKNOWN/tra operation ID, đối soát |
| **Serialization/schema** | Sai kiểu, field mất, codec không hợp lệ | Lỗi contract/code/dữ liệu | Sửa producer/schema; không retry vô hạn |
| **Cancellation** | Client đóng kết nối, `take` đủ phần tử | Không còn demand | Cleanup, quan sát; không coi là exception nghiệp vụ |

Đường reactive nên ánh xạ ngoại lệ driver tới **những loại lỗi ổn định ở application boundary**. Không để business layer phụ thuộc vào việc mọi lỗi có chữ “timeout” đều tương đương. Một lỗi timeout trước khi gửi và timeout sau khi server commit cần xử lý khác nhau, nhưng exception đôi khi không cung cấp đủ bằng chứng để phân biệt: đó là lý do phải có `operationId` và readback.

### Định nghĩa kết quả rõ ràng cho lệnh ghi

```java
public sealed interface WriteOutcome
        permits WriteOutcome.Applied,
                WriteOutcome.PreconditionFailed,
                WriteOutcome.Unknown {
    record Applied(String operationId, long newVersion)
            implements WriteOutcome {}
    record PreconditionFailed(String reasonCode)
            implements WriteOutcome {}
    record Unknown(String operationId)
            implements WriteOutcome {}
}
```

`Unknown` không phải “chắc chắn thất bại”, cũng không phải “đã thành công”. Nó yêu cầu một đường tra cứu trạng thái dựa vào định danh thao tác bền vững.

## 4. Operator xử lý lỗi trong Reactor: chọn đúng vị trí

Những operator quan trọng:

| Operator | Tác dụng | Lưu ý |
| --- | --- | --- |
| `doOnError` | Quan sát/log/metrics lỗi, **không nuốt lỗi** | Tránh đưa bí mật/raw payload vào log |
| `onErrorMap` | Chuyển lỗi kỹ thuật sang loại lỗi khác | Giữ `cause` và context an toàn |
| `onErrorResume` | Thay nhánh lỗi bằng publisher khác | Chỉ áp dụng cho loại lỗi có fallback hợp lệ |
| `onErrorReturn` | Trả một value mặc định sau lỗi | Có thể che dữ liệu sai nếu dùng cho nghiệp vụ quan trọng |
| `onErrorComplete` | Chuyển lỗi thành hoàn tất rỗng | Chỉ khi mất dữ liệu được chấp nhận tường minh |
| `doFinally` | Quan sát terminal reason: complete/error/cancel | Lúc nằm upstream/downstream timeout có thể thấy lý do khác nhau |
| `retryWhen` | Subscribe lại upstream khi lỗi được chọn | Có thể chạy lại những side effects trong upstream |
| `timeout` | Chuyển việc chờ quá hạn thành lỗi hoặc nhánh dự phòng | Thường cancel upstream; không bảo đảm rollback DB |

### Ví dụ: cache Redis có thể bỏ qua, MongoDB thì không

```java
Mono<OrderView> fromCache = redis.get(cacheKey)
    .map(value -> mapCachedOrder(value))
    .onErrorResume(CacheTemporarilyUnavailable.class,
        error -> Mono.empty());

Mono<OrderView> fromSource = Mono.defer(
    () -> mongo.findOrder(authorizedTenant, orderId));

return fromCache.switchIfEmpty(fromSource);
```

Đây là pseudocode theo abstraction `redis`/`mongo`/`mapCachedOrder`, không phải method API của một Java driver cụ thể. Chính sách là: **chỉ khi cache tạm lỗi hoặc cache miss**, đọc từ nguồn. Một lỗi quyền truy cập hoặc mã hóa dữ liệu cache không được mặc định coi là miss nếu điều đó làm mất cảnh báo an toàn.

### Operator đặt ở đâu thay đổi phạm vi

```java
return redisLookup()
    .onErrorResume(CacheConnectionFailure.class, e -> Mono.empty())
    .switchIfEmpty(mongoLookup());
```

Khối fallback chỉ xử lý lỗi ở Redis. Nhưng:

```java
return redisLookup()
    .switchIfEmpty(mongoLookup())
    .onErrorResume(e -> Mono.empty()); // NGUY HIỂM nếu áp cho mọi lỗi
```

Cách thứ hai có thể che cả lỗi MongoDB và làm API trả 404 sai. Với nhiều store, **scope của operator là một quyết định kiến trúc**, không chỉ là cú pháp.

### Vì sao tránh `onErrorContinue` tùy tiện?

`onErrorContinue` có ngữ nghĩa phụ thuộc operator hỗ trợ, có thể ảnh hưởng upstream theo cách khó dự đoán và làm mất record mà không có báo cáo đầy đủ. Nếu pipeline xử lý nhiều sự kiện độc lập và cho phép bỏ qua một sự kiện lỗi, hãy xử lý **bên trong từng nhánh** `flatMap`/`concatMap`, phát một kết quả `Success/Failure` có event ID, rồi tổng hợp có kiểm soát. Đừng biến lỗi bất kỳ thành mất dữ liệu âm thầm.

## 5. Timeout ở ba lớp: driver, thao tác và deadline toàn yêu cầu

Một HTTP request có thể gọi Redis, MongoDB và dịch vụ HTTP khác. Có ít nhất ba khái niệm thời gian:

1. **Connect/pool timeout:** thời gian chờ DNS/TCP/TLS hoặc lấy connection từ pool; tùy client/driver.
2. **Operation timeout:** thời gian chờ một lệnh đọc/ghi trả kết quả (đôi khi còn có server-side max-time/statement timeout).
3. **End-to-end deadline:** tổng thời gian tối đa mà request được phép dùng, gồm mọi bước, retry, backoff và serialization.

Ví dụ SLO: toàn request tối đa `900 ms`, Redis tối đa `120 ms`, MongoDB tối đa `500 ms`, còn lại dành cho mapping, queue, network và overhead.

```text
HTTP request budget:                      900 ms
  Redis cache attempt:      max 120 ms
    |
    +-- cache hit -> return
    |
    +-- cache miss/failure allowed -> MongoDB
                                         max 500 ms
  Service overhead / mapping / response: remaining budget

Any operation waiting beyond outer 900 ms -> request timeout
```

Đây là **ngân sách minh họa**, không phải chuẩn cố định. Không cộng tất cả timeouts như thể từng bước luôn bắt đầu tại T0; deadline phải được đo trên đồng hồ đơn điệu theo thời gian còn lại và được truyền hoặc thực thi xuyên các thành phần khi cần.

### Reactor `timeout(Duration)`

```java
return repository.findById(orderId)
    .timeout(Duration.ofMillis(300));
```

Nếu nguồn chưa phát tín hiệu đáp ứng trước giới hạn, Reactor tạo lỗi `TimeoutException` và thường hủy subscription upstream. Điều đó **không chứng minh** driver đã ngắt request vật lý hoặc database đã không thực thi lệnh.

`timeout` của Reactor không thay cho tất cả cấu hình connect timeout, request timeout hoặc server-side deadline. Cần dùng giới hạn ở **nhiều lớp** để tránh tích tụ connection pool và những thao tác đã hết hữu ích.

### Lưu ý về `timeout` trên Flux

Với `Flux`, overload timeout theo Duration thường đo **khoảng chờ tín hiệu tiếp theo**, không nhất thiết giới hạn tổng thời gian xuất hết một triệu dòng. Một Flux phát mỗi 100 ms có thể chạy mãi dù có `timeout(Duration.ofSeconds(1))`. Muốn deadline tuyệt đối cho luồng dài, cần thiết kế thêm deadline/cancel theo ngữ cảnh, hoặc chia thành các trang/chunk có thời hạn rõ. Đừng coi “không idle quá 1 giây” là “tổng request không quá 1 giây”.

## 6. Timeout bên trong, bên ngoài retry: thứ tự thay đổi ngân sách

Xét một phép đọc HTTP:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class CatalogReader {
    private final WebClient webClient;

    public CatalogReader(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> getCatalog(String productId) {
        return webClient.get()
            .uri(uriBuilder -> uriBuilder
                .path("/catalog/{id}")
                .build(productId))
            .retrieve()
            .bodyToMono(String.class)
            // Giới hạn chờ trên mỗi attempt.
            .timeout(Duration.ofMillis(180))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(60))
                .maxBackoff(Duration.ofMillis(150))
                .jitter(0.5)
                .filter(error ->
                    error instanceof TimeoutException
                    || error instanceof WebClientRequestException))
            // Giới hạn toàn bộ attempts + backoff.
            .timeout(Duration.ofMillis(600));
    }
}
```

Ví dụ chỉ retry **GET được định nghĩa là read-only** khi timeout hoặc lỗi request network mà adapter đánh giá phù hợp. Nó **không retry mọi HTTP 4xx/5xx**; muốn retry 429/503 phải phân loại chính xác và tôn trọng `Retry-After`/rate limit. API có thể trả body rỗng hợp lệ hay không phụ thuộc hợp đồng, cần bổ sung xử lý status/body ở tầng ứng dụng.

`Retry.backoff(2, ...)` cho phép **tối đa hai lần retry sau lần đầu** theo hợp đồng Reactor phổ biến; tổng thời gian thực tế còn phụ thuộc scheduling, transport và thời gian từng attempt. `timeout(600 ms)` đặt **sau** retry giới hạn tổng chuỗi trong ví dụ.

### Hai cách đặt timeout không tương đương

```java
// Timeout cho TỪNG lần subscribe/attempt:
source.timeout(Duration.ofMillis(200))
      .retryWhen(retrySpec);

// Timeout cho TOÀN chuỗi bao gồm mọi lần retry:
source.retryWhen(retrySpec)
      .timeout(Duration.ofMillis(500));
```

Nếu chỉ có cách thứ nhất, mỗi retry có thêm thời gian chờ và tổng deadline dễ vượt ngân sách. Nếu chỉ có cách thứ hai, từng attempt có thể chiếm gần hết thời gian trước khi kết thúc. Trong hệ thực, thường cần **cả per-attempt budget và end-to-end deadline**, cùng giới hạn từ driver.

### Retry có thể lặp lại công việc đã xảy ra

`retryWhen` subscribe lại toàn bộ upstream thuộc scope của nó. Nếu upstream chứa `chargeCard()`, tạo event với ID mới hoặc ghi không idempotent, retry có thể nhân tác dụng phụ. Đặt retry càng rộng, càng nhiều bước có nguy cơ được thực hiện lại. Chính sách hợp lệ phải gắn với **idempotency của thao tác** và ranh giới transaction, không chỉ dựa vào loại exception.

## 7. Cancellation đi qua chuỗi xử lý như thế nào?

Cancellation có thể đến từ:

- HTTP client đóng kết nối, hoặc framework quyết định response không còn người nhận.
- Downstream dùng `take(1)`, `next()` hoặc `switchMap` chuyển sang một yêu cầu mới.
- `timeout` yêu cầu hủy upstream sau khi hết hạn chờ.
- Một nhánh `flatMap` gặp lỗi và tổ hợp operator quyết định hủy các nhánh khác.
- Ứng dụng chủ động dispose subscription khi shutdown hoặc thay nhiệm vụ.

```text
HTTP client disconnect
        |
        v
WebFlux response subscriber cancels
        |
        v
Mono/Flux operators (if cancellation is propagated)
        |
        v
Reactive Redis/MongoDB subscription
        |
        v
Driver attempts to release resources/stop further work
        |
        +--> may stop pending fetch
        +--> MAY NOT undo a write already applied by server
```

Điều kiện quan trọng ở đây là "**nếu cancellation được truyền tiếp**". Các operator biến luồng thành hot/shared, một thư viện chuyển đổi future, hoặc một `subscribe()` tự tạo có thể làm luồng thật tiếp tục chạy. Với WebFlux, thông thường subscription gắn với request/response, nhưng không hứa mọi proxy, filter, client hoặc driver dừng tức thì tại thời điểm TCP disconnect.

### `doOnCancel` và `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> source = Mono.<String>never()
    .doOnCancel(() -> metrics.increment("db.cancel.requested"))
    .doFinally(signal -> metrics.count("db.terminal", signal.name()));

return source
    .timeout(Duration.ofMillis(250))
    .doFinally(signal ->
        metrics.count("http.pipeline.terminal", signal.name()));
```

Đây là snippet dùng abstraction `metrics` của ứng dụng. Khi `timeout` xảy ra, `source` ở **upstream** có thể thấy `CANCEL`, trong khi `doFinally` ở **downstream của timeout** thường thấy `ON_ERROR` do `TimeoutException`. Vì vậy không nên thống kê “hủy yêu cầu” bằng cách đếm tất cả lỗi timeout như một event cancellation của client.

### Không được nhầm `dispose()` với rollback

Một lệnh như:

```java
Disposable d = mongoUpdate.subscribe();
d.dispose();
```

không tạo transaction rollback tự động. Nếu MongoDB đã nhận và áp dụng update trước `dispose()`, thay đổi có thể tồn tại. Mã trên còn là anti-pattern vì tự subscribe mà không quản lý kết quả. Tương tự, `CompletableFuture.cancel(true)` không phải lệnh rollback chắc chắn cho Cassandra hay Neo4j.

## 8. Quản lý tài nguyên khi hoàn tất, lỗi và hủy

Tài nguyên cần giải phóng có thể gồm cursor, session, transaction, stream decoder, network connection hoặc lease. Không chỉ test happy path. Reactive API thường quản lý resource lifecycle khi subscription kết thúc, nhưng nếu ứng dụng **tự tạo tài nguyên bất đồng bộ**, phải dùng cơ chế lifecycle phù hợp.

`Flux.usingWhen` cho phép tổ chức acquire/use/cleanup theo ba đường complete, error, cancel. Ví dụ hợp đồng giả lập:

```java
import java.util.Objects;
import java.util.function.Supplier;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

interface AsyncCursor {
    Flux<String> records();
    Mono<Void> close();
}

public final class CursorStream {
    private final Supplier<Mono<AsyncCursor>> cursorFactory;

    public CursorStream(Supplier<Mono<AsyncCursor>> cursorFactory) {
        this.cursorFactory = Objects.requireNonNull(cursorFactory);
    }

    public Flux<String> records() {
        return Flux.usingWhen(
            Mono.defer(cursorFactory),
            AsyncCursor::records,
            AsyncCursor::close,
            (cursor, error) -> cursor.close(),
            AsyncCursor::close
        );
    }
}
```

Đoạn này **mô tả abstraction**: adapter thực tế phải cung cấp `Supplier<Mono<AsyncCursor>>` mở cursor với lifecycle đúng driver, và bảo đảm `close()` idempotent theo hợp đồng. `Mono.defer` chỉ gọi factory khi có subscription. Đây là cách đọc ba nhánh cleanup của `usingWhen`; việc đóng thành công hay lỗi vẫn tùy source và network.

Cần phân biệt:

- **Resource cleanup**: đóng cursor/session, release buffer, giải phóng thread/connection.
- **Transaction rollback**: cơ chế server/backend đảm bảo các mutation chưa commit được hủy theo phạm vi transaction.
- **Business compensation**: hoàn tác tác dụng ngoài transaction, ví dụ hoàn tiền hoặc hủy reservation, thường cần workflow độc lập.

Một lời gọi `close()` hay `cancel()` không đồng thời thực hiện cả ba loại công việc.

### Không phát tán Result ra ngoài vòng đời transaction

Không tạo reactive/async stream bao quanh `Result` rồi đóng session trước khi caller tiêu thụ hết. Với MongoDB Reactive Streams, Neo4j reactive API và Cassandra paging, phải kiểm tra publisher/cursor thuộc lifecycle nào và cancellation có giải phóng resources đúng không. Với luồng dài, chia trang/chunk và deadline ngắn thay vì giữ giao dịch trong hàng giờ.

## 9. Ví dụ Java hoàn chỉnh: Redis cache là tùy chọn, MongoDB là nguồn

Một truy vấn trạng thái đơn hàng chỉ đọc có thể dùng Redis để tăng tốc, nhưng khi Redis không phục vụ vẫn được phép đọc từ MongoDB. Ngược lại, nếu MongoDB — nguồn có thẩm quyền — thất bại, **không** được trả “đơn không tồn tại” chỉ để giấu lỗi.

Dùng Spring Data MongoDB Reactive và Spring Data Redis Reactive:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Mono;

// File riêng hoặc package của persistence adapter.
@Document("orders")
record OrderDocument(
    @Id String id,
    String tenantId,
    String orderId,
    String status
) {}

interface ReactiveOrderRepository
        extends ReactiveCrudRepository<OrderDocument, String> {
    Mono<OrderDocument> findByTenantIdAndOrderId(
        String tenantId, String orderId);
}
```

Service có kiểm soát timeout và fallback:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

public final class ReactiveOrderReader {
    private final ReactiveStringRedisTemplate cache;
    private final ReactiveOrderRepository orders;

    public ReactiveOrderReader(
            ReactiveStringRedisTemplate cache,
            ReactiveOrderRepository orders) {
        this.cache = cache;
        this.orders = orders;
    }

    public Mono<OrderView> get(
            String authorizedTenant, String orderId) {
        checkKey(authorizedTenant, "tenantId");
        checkKey(orderId, "orderId");

        // Chỉ dùng định dạng này vì input được whitelist ký tự.
        String cacheKey = "order-status:"
            + authorizedTenant + ":" + orderId;

        Mono<OrderView> fromCache = cache.opsForValue()
            .get(cacheKey)
            .map(status -> new OrderView(orderId, status, "REDIS"))
            .timeout(Duration.ofMillis(120))
            .onErrorResume(error ->
                    error instanceof TimeoutException
                    || error instanceof DataAccessResourceFailureException,
                error -> Mono.empty());

        return fromCache
            .switchIfEmpty(Mono.defer(() ->
                orders.findByTenantIdAndOrderId(
                        authorizedTenant, orderId)
                    .map(doc -> new OrderView(
                        doc.orderId(), doc.status(), "MONGO"))
                    .timeout(Duration.ofMillis(500))))
            .timeout(Duration.ofMillis(800));
    }

    private static void checkKey(String value, String name) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                name + " has invalid format");
        }
    }

    public record OrderView(
        String orderId, String status, String source
    ) {}
}
```

**Giả định của ví dụ:**

- `authorizedTenant` đến từ security context do backend xác thực; không tin tenant tùy ý do client gửi.
- Regex chỉ phù hợp với **hợp đồng ID minh họa**. Nếu ID thực cho phép dấu `:`, Unicode hoặc giá trị dài hơn, thiết kế một canonical encoder cho cache key, không tự động cắt dữ liệu hợp lệ.
- `ReactiveOrderRepository` và MongoDB schema có các field tương ứng; cần index trên `(tenantId,orderId)` theo access pattern và unique constraint nếu đây là business key duy nhất.
- Redis được dùng như cache **có thể bỏ qua** trong use case này. Fallback chỉ áp dụng với timeout/resource failure đã chọn. Lỗi decode, lỗi quyền và logic bất thường **không** bị âm thầm nuốt.
- Cache có thể cũ hơn MongoDB. Nếu request đòi read-your-write hoặc độ mới tuyệt đối, không được dùng cache chỉ vì nó khỏe; cần version/invalidation policy và hợp đồng đọc khác.
- `switchIfEmpty(Mono.defer(...))` làm nhánh MongoDB chỉ được subscribe khi cache miss hoặc lỗi cache đã được chuyển thành empty.
- Timeout ngoài cùng bảo vệ thời gian tổng trong scope pipeline. Nếu HTTP gateway có deadline ngắn hơn, phải chỉnh ngân sách đồng bộ.
- Đây là **đường đọc**, có thể bỏ qua cache. Không lấy chính sách này áp nguyên xi lên các phép ghi thanh toán.

### Vì sao không trả `onErrorReturn("UNKNOWN")`?

Nếu MongoDB timeout, `OrderView(status="UNKNOWN")` có thể bị hiểu thành trạng thái nghiệp vụ thật. Trạng thái “không biết do hệ thống lỗi” khác với “đơn hàng đang ở trạng thái UNKNOWN” được lưu trong database. API cần biểu diễn **source unavailable** hoặc outcome chưa rõ riêng, không ngụy tạo domain state.

## 10. Lệnh ghi timeout: kết quả chưa xác định và idempotency

Đọc chậm thường có thể retry (theo deadline và tính nhất quán), nhưng ghi có thể đã tạo tác dụng ngay trước lúc client thấy timeout.

```text
T0  API nhận operationId=op-9001
T1  MongoDB nhận UPDATE Order version=4 -> 5
T2  MongoDB commit thay đổi
T3  Network response bị mất
T4  Reactor timeout, cancel subscription
T5  Client gửi lại operation
```

Nếu lần gửi lại dùng một `operationId` mới hoặc thực hiện `counter += 1` không điều kiện, có thể tăng hai lần. Nếu lệnh cần cập nhật hai tài liệu, chỉ vì Reactor chain chứa `then(...)` không có nghĩa hai thao tác được transaction hóa.

### Ví dụ conditional update một document MongoDB

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import reactor.core.publisher.Mono;

public final class ReactiveOrderWriter {
    private final ReactiveMongoTemplate mongo;

    public ReactiveOrderWriter(ReactiveMongoTemplate mongo) {
        this.mongo = mongo;
    }

    public Mono<WriteReceipt> confirm(
            String authorizedTenant,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query condition = Query.query(
            Criteria.where("tenantId").is(authorizedTenant)
                .and("orderId").is(orderId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion)
        );
        Update mutation = new Update()
            .set("status", "CONFIRMED")
            .inc("version", 1L)
            .set("lastOperationId", operationId);

        return mongo.updateFirst(
                condition, mutation, "orders")
            .map(result -> {
                if (result.getModifiedCount() == 1) {
                    return new WriteReceipt(
                        operationId, "APPLIED");
                }
                return new WriteReceipt(
                    operationId, "PRECONDITION_NOT_MET");
            })
            .timeout(Duration.ofMillis(500))
            .onErrorMap(TimeoutException.class,
                error -> new UnknownWriteOutcomeException(
                    operationId, error));
    }

    public record WriteReceipt(
        String operationId, String status
    ) {}

    public static final class UnknownWriteOutcomeException
            extends RuntimeException {
        private final String operationId;

        public UnknownWriteOutcomeException(
                String operationId, Throwable cause) {
            super("Write outcome unknown", cause);
            this.operationId = operationId;
        }

        public String operationId() {
            return operationId;
        }
    }
}
```

Ví dụ dùng overload `ReactiveMongoTemplate.updateFirst(Query,Update,String collectionName)` và giả định collection `orders` chứa đúng schema. **Cần bổ sung** validation input/tenant, đối soát operation ID, constraint business key, xử lý lỗi network khác, logging và quyền. Nó chỉ bảo vệ điều kiện nguyên tử của **một document**, không tạo outbox transaction cùng document khác.

Nếu `getModifiedCount()==0`, có thể không tìm thấy order, version/status không khớp hoặc tenant không đúng. Repository không nên tự đặt tên tất cả là “đã ghi rồi”; cần readback theo quyền để phân loại business conflict. Nếu kết quả update bị timeout, `UnknownWriteOutcomeException` chỉ chỉ ra **không biết**, không tự xác nhận rollback. Ngoài timeout, một số lỗi transport cũng có thể gây kết quả chưa rõ và cần phân loại theo driver error semantics.

### Một write phải giữ operation ID bền

Để retry an toàn dài hạn:

1. Caller cấp hoặc nhận `operationId` ổn định gắn với một ý định nghiệp vụ.
2. Server ghi `operationId`/payload hash và kết quả vào một marker/ledger phù hợp, tốt nhất **cùng transaction** với mutation nếu dữ liệu nằm trong một database hỗ trợ.
3. Khi gặp timeout, API trả trạng thái chưa rõ hoặc đối soát marker và business version.
4. Request lặp cùng ID nhưng payload khác phải báo **IDEMPOTENCY_CONFLICT**.
5. Chỉ retry những thao tác có mô tả idempotent và giới hạn thời gian/tổng lần thử.

Nếu dùng MongoDB multi-document transaction để ghi Order + Outbox, phải cấu hình transaction manager/reactive session context và topology phù hợp; khi timeout/cancel cũng không được suy ra client biết chắc commit outcome. Redis, Cassandra, Neo4j hay dịch vụ thanh toán vẫn nằm ngoài transaction MongoDB.

## 11. Reactive driver không đồng nhất với bất kỳ API async nào

Trong module này, các driver có mô hình lập trình và tính năng khác nhau:

| Công nghệ | Một đường Java thường gặp | Điểm cần kiểm chứng khi truyền lỗi/hủy |
| --- | --- | --- |
| **MongoDB** | MongoDB Reactive Streams Driver hoặc Spring Data ReactiveMongoTemplate | Subscription/cursor lifecycle, operation timeout, write concern/transaction outcome |
| **Redis** | Lettuce reactive API, Spring Data Reactive Redis | Cache fallback vs command bắt buộc, TCP/pool timeout, lệnh đã gửi và cancellation |
| **Cassandra** | Java Driver async `CompletionStage`; reactive wrapper tùy thư viện | Future cancellation có thật sự ngừng in-flight CQL? page fetch, CL và unknown write outcome |
| **Neo4j** | Neo4j Java Driver reactive/async API theo phiên bản; Spring Data Neo4j reactive | Session/transaction lifecycle, managed retries, commit/cancel, paging và resource release |
| **HTTP external** | Spring WebClient/Reactor Netty | Connect/response timeout, disconnect, 429/503 và Retry-After |
| **Vector/search store** | Reactive client hoặc HTTP adapter | Retrieval timeout, partial results, model/version/schema validation |

**Không** tuyên bố một method có `Mono` nghĩa là backend có transaction cancellation. Có library chỉ **wrap một future** đã được chạy, làm API nhìn như reactive nhưng không kiểm soát thực thi, thread hoặc lệnh đã gửi.

### CompletableFuture và `orTimeout`

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> future = issueAsyncRead();

CompletableFuture<String> timed =
    future.orTimeout(300, TimeUnit.MILLISECONDS);
```

Đây là snippet với `issueAsyncRead()` do adapter implement. `orTimeout` hoàn tất future bằng lỗi nếu chờ quá lâu; nó **không đảm bảo** driver underlying ngừng network operation hoặc server hủy query. Tương tự, `future.cancel(true)` chỉ diễn đạt cancellation ở abstraction Future, không phải cơ chế rollback phân tán. Chi tiết `Mono.fromFuture(...)`/`fromCompletionStage(...)`, việc truyền cancel về future và khả năng suppress cancellation phụ thuộc overload/phiên bản Reactor; phải chọn và test theo hợp đồng thật.

### Blocking adapter không trở thành non-blocking chỉ vì có Mono

```java
// SAI trên event loop: gọi JDBC/driver blocking ngay trước khi trả Mono.
Mono<String> wrong() {
    String result = blockingClient.read();
    return Mono.just(result);
}
```

Nếu buộc dùng blocking library, một adapter có thể đặt công việc trên scheduler riêng:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> adapted = Mono.fromCallable(
        () -> blockingClient.read())
    .subscribeOn(Schedulers.boundedElastic());
```

Cách này **cách ly blocking khỏi event loop**, không biến blocking I/O thành non-blocking và không bảo đảm interrupt/cancel dừng công việc đã bắt đầu. Đặt giới hạn số tác vụ, deadline và khả năng từ chối tải; nếu có driver reactive thật phù hợp thì thường nên ưu tiên nó cho một chuỗi thuần reactive.

## 12. Lỗi của một nhánh `flatMap` có thể hủy các nhánh khác

Khi xử lý danh sách 100 tenant-scoped IDs:

```java
return Flux.fromIterable(orderIds)
    .flatMap(id -> repository.findByTenantIdAndOrderId(
        authorizedTenant, id), 4)
    .map(this::toDto)
    .collectList();
```

Ví dụ trên giới hạn **tối đa 4 inner publishers đồng thời** theo semantics `flatMap`. Nếu một inner publisher phát lỗi, `flatMap` mặc định có thể kết thúc toàn luồng và **cancel các inner đang chạy**. Những inner đã ghi side effect bên ngoài (nếu có) không được tự động rollback.

### Xử lý lỗi từng phần có chủ đích

Nếu đây là một batch **đọc độc lập** mà API cho phép trả cả dữ liệu và thông tin lỗi theo từng ID, hãy chuyển lỗi thành một `ItemResult` **ngay trong inner publisher**:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public sealed interface ItemResult
        permits ItemResult.Found,
                ItemResult.Missing,
                ItemResult.Failed {
    record Found(String id, OrderDto value)
            implements ItemResult {}
    record Missing(String id)
            implements ItemResult {}
    record Failed(String id, String errorCode)
            implements ItemResult {}
}

// Pseudocode trong service đã có repository, mapper và IDs:
Flux<ItemResult> results = Flux.fromIterable(orderIds)
    .flatMap(id ->
        repository.findByTenantIdAndOrderId(authorizedTenant, id)
            .map(doc -> (ItemResult) new ItemResult.Found(
                id, toDto(doc)))
            .switchIfEmpty(Mono.just(
                new ItemResult.Missing(id)))
            .onErrorResume(error ->
                Mono.just(new ItemResult.Failed(
                    id, classifySafeCode(error)))),
        4
    );
```

Đây là **minh họa có các abstraction cần triển khai** (`OrderDto`, `toDto`, `classifySafeCode`); trong dự án phải bổ sung import/class tương ứng. Nếu muốn chỉ bỏ qua transient read của một item, `onErrorResume` phải được lọc theo loại lỗi; **không** biến lỗi authorization hoặc data-integrity thành `Failed` nếu điều đó vi phạm API security contract. Có thể dùng `concatMap` nếu thứ tự và mức đồng thời 1 là yêu cầu; `flatMap` không mặc định giữ thứ tự input.

### Khi nào không được cho partial success?

Một workflow “phải ghi tất cả 10 mutations hoặc không ghi cái nào” không thể đạt bằng `Flux.flatMap(write...)` + `collectList()`. Nhiều lệnh đã thành công trước khi một nhánh lỗi. Cần transaction của **chính database** trong phạm vi được hỗ trợ hoặc thiết kế saga/compensation; operator Reactor chỉ phối hợp tín hiệu, **không tạo atomicity**.

## 13. `switchMap`, `take`, `cache` và backpressure làm thay đổi cancellation

Một số operator thường có tính chất quan trọng:

- `take(n)`: sau khi đã có đủ `n` phần tử, downstream có thể cancel upstream; hữu ích cho streams có giới hạn nhưng không thay thế `LIMIT`/paging ở database.
- `switchMap`: khi có input mới, hủy nhánh inner cũ theo semantics operator; hợp với **tìm kiếm gợi ý** khi query mới thay thế query cũ, không hợp để tự ý hủy một giao dịch thanh toán đang ghi.
- `flatMap`: chạy nhiều nhánh đồng thời; cần giới hạn concurrency và ghi rõ thứ tự/partial-failure behavior.
- `concatMap`: xử lý theo thứ tự, thường một inner tại một thời điểm; giảm concurrency nhưng không tự tạo transaction.
- `cache()`/`share()`: có thể thay đổi cold/hot behavior, số subscription và cancellation; không mặc định cancel của một subscriber sẽ dừng nguồn nếu những subscriber khác vẫn dùng hoặc source đã được cache.
- `publishOn`/`subscribeOn`: thay đổi context thread/scheduler cho một phần luồng; không tự sửa blocking I/O, deadline hay khả năng rollback.

### Tìm kiếm gợi ý: hủy request cũ là hợp lý

```java
Flux<String> queries = userInputChanges();

return queries
    .distinctUntilChanged()
    .switchMap(text ->
        searchReadOnly(text)
            .timeout(Duration.ofMillis(200))
            .onErrorResume(TimeoutException.class,
                error -> Mono.empty()));
```

Đây là snippet có `userInputChanges()` và `searchReadOnly()` do ứng dụng định nghĩa. Với autocomplete, một query mới thay thế query cũ là hợp lý. Tuy nhiên, `switchMap` hủy subscription **không chắc** dừng mọi search request ở cluster; cần server-side bounds/limit để tránh tải kéo dài. Không dùng pattern này cho charge/payment hoặc cập nhật tồn kho có tác dụng không thể hủy tùy tiện.

### Backpressure không hủy được mọi tài nguyên đã cấp

Reactive Streams điều phối demand qua `request(n)`, nhưng query server-side có thể phải sort/aggregate nhiều dữ liệu trước khi phát phần tử đầu. `collectList()` trong Java sẽ gom toàn bộ đầu ra và có thể gây OOM. Khi lấy hàng triệu bản ghi MongoDB/Cassandra/Neo4j, nên dùng phân trang/chunk, bounded buffers, DB query limits và kết thúc resource scope rõ.

## 14. Reactor Context và tương quan lỗi: không dựa vào ThreadLocal

Trong một chuỗi reactive, quá trình xử lý có thể đổi thread nhiều lần. `ThreadLocal` được set ở HTTP filter không tự đồng hành qua mọi scheduler. Reactor cung cấp `Context` gắn với subscription để truyền metadata như correlation ID, tenant đã xác thực hoặc deadline logic.

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> pipeline = Mono.deferContextual(context -> {
    String tenant = context.get("authorizedTenant");
    String traceId = context.get("traceId");

    return repository.findTenantScoped(tenant)
        .doOnError(error -> logger.warn(
            "traceId={} operation=findTenantScoped errorType={}",
            traceId, error.getClass().getSimpleName()))
        .map(this::toSafeResponse);
});

return pipeline.contextWrite(Context.of(
    "authorizedTenant", authorizedTenantFromSecurity,
    "traceId", trustedCorrelationId
));
```

Đây là snippet trong service có `repository`, `logger`, `toSafeResponse` và dữ liệu security đã xác định; không phải class độc lập. Không cho người dùng truyền một chuỗi `tenantId` rồi đặt nó vào `Context` như bằng chứng phân quyền.

### Context không phải transaction boundary

`Context` có thể mang thông tin, nhưng tự đặt `"transactionId"` vào đó không làm MongoDB/Neo4j tự tham gia transaction. Spring reactive transaction manager dùng cơ chế context/session đặc thù với cấu hình phù hợp, và chỉ bao gồm tài nguyên thuộc phạm vi transaction manager đó. Không gọi `block()` hoặc tách subscription tùy tiện trong luồng có transaction rồi kỳ vọng context tự chuyển qua mọi adapter.

### Deadline context qua nhiều tầng

Một HTTP deadline có thể được biểu diễn bằng một thời điểm kết thúc trên đồng hồ phù hợp. Trước mỗi bước, adapter tính thời gian còn lại và chọn `timeout(min(perHopBudget, remaining))`. Nếu đã hết thời gian, trả lỗi deadline mà không mở thêm một request vô ích. Khi gọi HTTP downstream, truyền một deadline/header theo giao thức tin cậy nếu hệ đó hỗ trợ; không truyền thời điểm client tùy ý không có kiểm tra.

## 15. Ranh giới HTTP: mapping lỗi rõ, không che kết quả chưa hoàn tất

API cần chuyển error taxonomy thành response ổn định thay vì để exception driver lộ nguyên văn.

| Trường hợp | HTTP thường cân nhắc | Nội dung nên trả |
| --- | --- | --- |
| Input không hợp lệ | 400/422 | Mã validation, field hợp lệ/không hợp lệ |
| Không có entity trong scope | 404 | Không tiết lộ tenant khác có entity hay không |
| Version/operation conflict | 409 | Business conflict, có thể kèm current version nếu được phép |
| Forbidden | 403 | Mã quyền, không lộ thông tin nội bộ |
| Cache lỗi nhưng nguồn trả thành công | 200 | DTO từ nguồn; metrics cache fallback |
| Nguồn read timeout | 503/504 tùy gateway/API contract | Mã nguồn tạm không phục vụ hoặc deadline |
| Write outcome unknown | Trạng thái nghiệp vụ riêng (ví dụ 202 + operation lookup) | `operationId`, đường kiểm tra trạng thái |
| Request đã bị client hủy | Có thể không gửi response | Cleanup/metrics, không cố phát thêm body |

**HTTP 202 không tự chứng minh server đã nhận và lưu bền một job**. Chỉ trả 202 kèm operation lookup khi backend thật sự có ledger/queue/protocol xử lý trạng thái. Với write timeout không có bằng chứng, có thể trả lỗi có mã `OUTCOME_UNKNOWN` và hướng đối soát, tùy thiết kế API. Không tuyên bố mọi gateway đều dùng cùng status cho timeout; quan trọng là hợp đồng **không đánh đồng UNKNOWN với FAILED**.

### Streaming HTTP đã gửi một phần

```text
Server -> client:
  {"id":"O-1"}
  {"id":"O-2"}
  <network disconnects>
```

Hai dòng đã gửi không thể thu hồi. Nếu đây là API xuất dữ liệu, phải có cursor/checkpoint/idempotent consumer để resume, và phân biệt “response đầy đủ” với “đã nhận một phần”. Nếu là nghiệp vụ cần all-or-nothing response, nên trả một trang bounded sau khi query hoàn tất hoặc dùng job có manifest/checksum thay vì stream dài không có hồi phục.

### Không đưa stack trace ra response

Ghi log loại lỗi, phase, sanitized driver code, operation ID, deadline và đường nguồn; trả cho client mã lỗi ổn định. Không đưa connection string, credential, CQL/Cypher chứa dữ liệu nhạy cảm, raw Redis cache key hay MongoDB document toàn phần vào lỗi HTTP.

## 16. Nhiều kho dữ liệu: truyền tín hiệu không tạo giao dịch phân tán

Một pipeline Reactive có thể nối nhiều hệ:

```text
HTTP
  |
  v
MongoDB (Order update)
  |
  v
Redis (invalidate cache)
  |
  v
Cassandra (append history)
  |
  v
Neo4j (MERGE graph projection)
  |
  v
return success
```

Về mặt code, `then`/`flatMap` có thể giữ **thứ tự** lời gọi và truyền lỗi: nếu Neo4j lỗi thì downstream nhận `onError`. Nhưng MongoDB/Redis/Cassandra đã chạy trước đó **không được rollback tự động**. Timeout hoặc cancellation càng làm outcome của từng bước khó quan sát.

### Phân biệt transaction, workflow và projection

- **MongoDB single-document update**: có tính nguyên tử của một document theo MongoDB.
- **MongoDB multi-document transaction**: cần session/topology và transaction manager phù hợp; chỉ trong phạm vi MongoDB được hỗ trợ.
- **Redis MULTI/EXEC/Lua**: có semantics riêng trong Redis, không bao gồm MongoDB/Neo4j.
- **Cassandra batch/LWT**: không tương đương SQL transaction nhiều kho.
- **Neo4j transaction**: bao các graph mutation trong phạm vi Neo4j database/cluster đã hỗ trợ.
- **Reactor chain**: điều phối thời điểm subscription và tín hiệu thành công/lỗi/cancel, **không tự thêm atomicity giữa chúng**.

Hướng phù hợp cho nhiều read model:

```text
MongoDB source transaction
  update Order + insert Outbox(eventId, aggregateVersion)
                   |
                   v
              publisher
                   |
                   +--> Redis invalidation
                   +--> Cassandra append/dedup
                   +--> Neo4j projection/idempotency marker
                   |
                   v
             reconciliation
```

Khi MongoDB transaction commit, outbox tồn tại; mỗi consumer dùng `eventId`/version để xử lý phát lại, chậm, đảo thứ tự và thời điểm lỗi. Nếu HTTP request đã timeout sau commit, backend vẫn có thể tìm lại trạng thái theo `operationId`. Nếu worker nhận cancel, event vẫn ở outbox và có thể được xử lý sau bởi durable worker.

**Một pipeline reactive chạy nhanh không đảm bảo “đúng một lần”**. Exactly-once business effect cần danh tính sự kiện, ràng buộc unique/conditional write, transaction của từng kho, retry policy và đối soát.

## 17. Observability: biết lỗi xuất phát từ tầng nào và ai hủy

Một hệ vận hành tốt cần nhìn thấy không chỉ số exception mà còn **giai đoạn**, **đơn vị công việc** và **kết quả nghiệp vụ**.

| Metric / log field | Mục đích | Cảnh báo |
| --- | --- | --- |
| `request_total_duration` | Thời gian toàn API, P50/P95/P99 | Đo cả retry/backoff, không chỉ DB call |
| `mongo_read_timeout_total` | Timeout tại source read | Không gom với not-found |
| `redis_cache_fallback_total` | Cache lỗi/miss dẫn đến source | Phân biệt timeout, connection và miss |
| `reactive_cancel_total` | Subscriber/hủy upstream | Không đồng nhất với rollback |
| `write_unknown_outcome_total` | Lệnh ghi mất bằng chứng commit | Cần operation ID để đối soát |
| `retry_attempt_total` | Số lần subscribe lại theo nhóm lỗi | Cảnh báo retry storm |
| `in_flight_requests` | Tải đang bay theo adapter | Gắn với concurrency/pool/backpressure |
| `connection_pool_wait` | Chờ lấy connection | Đo theo nguồn/role |
| `projection_lag_seconds` | Độ trễ read model Redis/Cassandra/Neo4j | Không suy từ HTTP success |
| `event_replay_detected_total` | Event đã áp dụng được nhận lại | Phân biệt replay bình thường và conflict |
| `resource_cleanup_error_total` | Cursor/session/lease không đóng | Điều tra khi cancel/timeout |

Không dùng `tenantId`, `orderId`, raw query, email hay nội dung payload làm **metric labels cardinality cao**. Trong trace/log có kiểm soát truy cập, có thể dùng correlation ID và mã operation đã làm sạch. Để không nhân đôi log do retry, định nghĩa đâu là **attempt-level metrics** và đâu là **business-operation outcome**.

### Cách đọc một trace lỗi

```text
traceId=req-123, opId=op-9001
  0ms   HTTP request accepted
  15ms  Redis lookup started
  135ms Redis lookup timed out (cache fallback)
  139ms MongoDB read started
  410ms MongoDB read completed
  422ms Response sent

Final outcome: SUCCESS_FROM_SOURCE
Cache incident: REDIS_TIMEOUT
Business write outcome: NOT_APPLICABLE
```

Một trace khác:

```text
traceId=req-124, opId=op-9002
  0ms   confirm write subscribed
  280ms MongoDB command sent
  500ms HTTP deadline exceeded
  501ms upstream cancellation requested
  ?     MongoDB commit outcome not observed

Final outcome: UNKNOWN
Required next step: reconcile operationId=op-9002
```

Không chuyển trace thứ hai thành “ROLLBACK SUCCESS” chỉ vì thấy `CANCEL`.

## 18. Kiểm thử lỗi, timeout, cancellation bằng Reactor Test

Unit test cần chứng minh **thứ tự tín hiệu và hành vi operator**. Integration test cần chứng minh những điều unit test không thể: driver có hủy cursor thật không, lệnh ghi đã commit chưa, connection pool được giải phóng chưa, và failover tạo loại lỗi nào.

### 18.1. StepVerifier kiểm tra terminal error

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.<String>never()
            .timeout(Duration.ofSeconds(3)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
```

Với `VirtualTimeScheduler` do `withVirtualTime` điều khiển, test không cần ngủ thực 3 giây. Tạo operator bên trong supplier để time-based scheduler được gắn phù hợp; không dùng test thời gian ảo như bằng chứng MongoDB/Redis thực sự hủy network I/O.

### 18.2. Phân biệt upstream cancel với downstream error

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicBoolean sourceCancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(
        () -> Mono.<String>never()
            .doOnCancel(() -> sourceCancelled.set(true))
            .timeout(Duration.ofSeconds(2)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectError(TimeoutException.class)
    .verify();

if (!sourceCancelled.get()) {
    throw new AssertionError("Upstream was not cancelled");
}
```

Kiểm tra `sourceCancelled` cho biết operator **đã phát cancellation upstream**. Nó **không** chứng minh một CQL write hay MongoDB update đã rollback ở server.

### 18.3. Test fallback chỉ cho đúng loại lỗi

```java
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> cache = Mono.error(
    new TimeoutException("cache timeout"));

Mono<String> result = cache
    .onErrorResume(TimeoutException.class,
        error -> Mono.empty())
    .switchIfEmpty(Mono.just("MONGO_SOURCE"));

StepVerifier.create(result)
    .expectNext("MONGO_SOURCE")
    .verifyComplete();
```

Thêm một test khác cho `IllegalArgumentException` hoặc lỗi authorization: xác nhận nó đi ra `onError`, **không** rẽ sang MongoDB. Đó là một phần quan trọng của việc bảo toàn lỗi.

### 18.4. Test backpressure và hủy

Với `TestPublisher`, `PublisherProbe` hoặc publisher giả có khả năng ghi lại subscription/cancel, kiểm tra:

- `take(1)` cancel upstream sau khi đã nhận đủ phần tử theo operator semantics.
- `switchMap` bỏ request đọc cũ khi có input mới.
- `flatMap` khi một inner lỗi có cancel nhánh khác đúng chính sách.
- `onErrorResume` không khiến nhánh phụ được subscribe trên happy path.
- `timeout`/client disconnect dẫn đến cleanup tài nguyên và không giữ connection mãi.
- Dữ liệu đã phát từng phần không bị ghi nhận là một page/export thành công.

### Ma trận integration/fault test

| Tình huống | Thiết lập | Oracle |
| --- | --- | --- |
| Redis cache hit | Redis trả record đúng scope | Không gọi MongoDB; DTO đúng |
| Redis cache timeout | Cache chậm hơn 120 ms | Fallback MongoDB, không che source error |
| MongoDB không có order | Query nguồn hoàn tất rỗng | 404/empty, không báo outage |
| MongoDB timeout | Trễ hơn operation deadline | Lỗi source timeout, không trả NOT_FOUND |
| Tenant khác cùng order ID | Hai tenant có cùng ID | Không đọc chéo tenant |
| Operator retry trên GET | Network transient | Retry có giới hạn trong total deadline |
| Retry trên lỗi validation | Invalid ID | Không retry |
| Client disconnect trước read | Hủy subscription | Upstream cleanup theo driver contract |
| Cancel sau write đã gửi | Response bị cắt trước commit ACK | UNKNOWN, đối soát operation ID |
| Commit success nhưng response mất | Fault proxy có kiểm soát | Không ghi trùng khi retry cùng operation |
| Hai writer version=4 | Cùng order, CAS cạnh tranh | Không cả hai cùng chuyển state |
| Flux 100 IDs, một lỗi | Một inner thất bại | Error policy và cancellation/partial-result đúng |
| Source phát vô hạn | Dùng `take`, giới hạn buffer | Không giữ toàn bộ flux trong RAM |
| Blocking call trên event loop | Adapter cố tình blocking | Thread/latency test phát hiện; chuyển hoặc dùng reactive driver |
| Cassandra async Future canceled | Request đã gửi trước cancel | Không giả định backend đã rollback |
| Neo4j transaction callback retry | Transient failover | Không thực hiện side effect bên ngoài lặp |
| Outbox publisher retry | Event phát hai lần | Consumer xử lý đúng một hiệu lực nghiệp vụ |
| Gateway timeout trước source timeout | Outer deadline ngắn hơn | Không để nguồn chạy vô hạn ngoài nhu cầu |
| HTTP stream giữa chừng | Client nhận một phần rồi đóng | Resume/partial contract có bằng chứng |
| Load test nhiều request | High concurrency, transient failures | Không OOM, không retry storm, P95/P99 trong SLO |

**Không** dùng unit test mock `Mono.just(...)` như bằng chứng driver thật đã dừng lệnh ở server. Fault injection phải diễn ra trong môi trường được phép; test mất network tại thời điểm commit rất khó xác định nếu không có marker/operation ledger, khi đó ghi nhận **INCONCLUSIVE** thay vì tùy tiện PASS/FAIL.

## 19. Runbook xử lý sự cố trong chuỗi reactive

Khi API có tỷ lệ timeout/hủy tăng đột ngột:

1. **Xác nhận endpoint và contract:** đây là đọc tùy chọn/cache, đọc nguồn hay một lệnh ghi bắt buộc?
2. **Xác định tầng lỗi:** validation, auth, acquire pool, connect, query execution, fetch cursor, mapping hay response serialization?
3. **Đọc deadline tree:** request còn bao nhiêu thời gian, per-attempt và total timeout đang đặt ở đâu, có retry nhân thời gian không?
4. **Kiểm tra tín hiệu:** `onError`, `onComplete` rỗng hay `cancel`? Có code `subscribe()` tự tạo ngoài lifecycle không?
5. **Với lệnh ghi:** đánh dấu `APPLIED`, `PRECONDITION_FAILED` hoặc `UNKNOWN` dựa trên bằng chứng; readback theo `operationId`/version, không tự suy diễn rollback.
6. **Với cache:** chỉ bật fallback khi business contract cho phép; không để dữ liệu cũ hoặc lỗi auth biến thành 404 sai.
7. **Xem in-flight/connection pools:** có pending requests, queue, GC, blocking calls trên event loop hoặc leak session/cursor không?
8. **Phân loại retry:** transient vs permanent, HTTP 429/Retry-After, attempts và jitter; tắt vòng lặp retry tự khuếch đại khi cần.
9. **Xác minh consistency:** nếu MongoDB source đã commit nhưng Redis/Cassandra/Neo4j projection trễ, đo watermark/event version, không sửa bằng HTTP retry không kiểm soát.
10. **Khắc phục và test lại:** lặp lỗi bằng integration test/chaos có kiểm soát, xác nhận cleanup, latency, dữ liệu và business invariants chứ không chỉ hết exception.

Một dashboard có “cancellation tăng” chưa đủ kết luận user hủy nhiều hơn: timeout của Reactor cũng có thể cancel upstream. Phải phân tích **vị trí operator và terminal reason** để phân biệt timeout, client disconnect, `switchMap` và shutdown.

## 20. Bài tập tổng hợp: API đơn hàng Java với Redis, MongoDB và projection

Một service Java/Spring WebFlux có:

- MongoDB là **nguồn dữ liệu chuẩn** của Order và OutboxEvent.
- Redis giữ cache trạng thái `OrderStatus`, nhưng API đọc được phép fallback MongoDB khi Redis lỗi.
- Cassandra lưu lịch sử sự kiện để hiển thị, Neo4j giữ quan hệ khách–đơn để gợi ý.
- Endpoint `GET /orders/{orderId}` có budget tổng 800 ms.
- Endpoint `POST /orders/{orderId}/confirm` nhận `operationId` và `expectedVersion`; ghi Order + Outbox cùng MongoDB transaction khi cấu hình hợp lệ.
- Outbox worker cập nhật Redis/Cassandra/Neo4j bất đồng bộ. Client có thể hủy, proxy có thể drop response sau commit.

**Yêu cầu thực hành:**

1. Vẽ các tín hiệu `onNext`/`onComplete`/`onError`/`cancel` của đường GET khi Redis hit, Redis timeout, MongoDB không có record và client disconnect.
2. Thiết kế `Mono<OrderView>` với timeout Redis 120 ms, MongoDB 500 ms và tổng 800 ms. Giải thích vì sao fallback chỉ áp dụng cho cache transient failures.
3. Viết `onErrorMap` biến lỗi transport của MongoDB thành một mã lỗi nguồn ổn định, giữ nguyên nguyên nhân trong log nhưng không lộ secrets ra API.
4. Tạo test `StepVerifier.withVirtualTime` cho `Mono.never().timeout(300 ms)`; kiểm tra source nhận cancel và downstream nhận TimeoutException.
5. Thử đặt `retryWhen` trước/sau `timeout`, tính số attempts và worst-case deadline, không để GET retry vô hạn.
6. Với 100 order IDs, dùng `flatMap(..., 4)` và thiết kế hai contract: “fail-fast toàn request” hoặc “trả từng item outcome”; nêu rõ khác nhau về cancellation và kết quả.
7. Chứng minh một `onErrorResume(error -> Mono.empty())` đặt sau toàn chuỗi có thể biến lỗi MongoDB thành 404 giả.
8. Viết conditional MongoDB update theo `tenantId + orderId + expectedVersion` và xác định cách giữ `operationId`/outbox marker. Giải thích vì sao `timeout` không bảo đảm rollback.
9. Khi response POST bị mất sau MongoDB commit, thiết kế API check `GET /operations/{operationId}` và readback đủ để phân biệt ALREADY_APPLIED với IDEMPOTENCY_CONFLICT.
10. Thiết kế publisher/consumer cập nhật Redis, Cassandra và Neo4j, có dedup eventId/version và watermark; giải thích không có distributed transaction nhờ `then()`.
11. Thử `switchMap` cho autocomplete trên Neo4j và giải thích vì sao không dùng nó để hủy một payment side effect.
12. Đưa thông tin traceId/authorized tenant vào Reactor Context, phân biệt với ThreadLocal và không coi context là chứng cứ authorization nếu đầu vào chưa được xác thực.
13. Lập ma trận test gateway timeout, cache outage, DB failover, cancel sau write, event replay, stream partial response, cleanup và high concurrency.
14. Định nghĩa các metrics cần thiết để phân biệt **user cancellation**, **deadline timeout**, **unknown write outcome** và **source failure**.

### Gợi ý đối chiếu

- **Đường đọc:** cache là tối ưu tùy chọn; MongoDB là nguồn. Một lỗi Redis được phân loại có thể dẫn đến fallback, nhưng lỗi MongoDB phải xuất hiện ở API theo mã nguồn unavailable, không bị đổi thành not-found.
- **Thời hạn:** đặt deadline từng bước và tổng; `timeout` hủy việc chờ subscription nhưng không hứa dừng network/server command. `Flux` cần phân biệt idle timeout và total duration.
- **Truyền lỗi:** `onErrorResume` theo loại lỗi và **đúng vị trí**, `doOnError` chỉ quan sát, `onErrorMap` giữ cause, tránh `onErrorContinue` và giá trị mặc định che lỗi quan trọng.
- **Lệnh ghi:** conditional update/transaction giữ invariant trong MongoDB; operation ID/ledger và outbox bảo vệ replay/unknown commit; không coi hủy sau gửi là rollback.
- **Đa nguồn:** Redis/Cassandra/Neo4j projection được cập nhật qua event có idempotency/đối soát, không tham gia ACID vì nằm trong cùng Reactor chain.
- **Kiểm thử:** StepVerifier chứng minh operator semantics; integration test/fault injection mới kiểm chứng driver cancellation, resource cleanup và kết quả thực tế tại server.
- **Bảo mật:** tenant lấy từ authentication và được dùng ở toàn bộ query/cache keys; không tiết lộ raw payload/driver trace cho client.

**Điểm cần nhớ:** chuỗi bất đồng bộ đúng không chỉ là chuỗi các `flatMap`. Phải **giữ lỗi đúng loại, đặt timeout đúng phạm vi, truyền cancellation có kiểm soát, đóng tài nguyên và không suy diễn rollback từ việc client dừng chờ**. Với đường đọc, fallback và retry phải theo độ tin cậy của nguồn; với đường ghi, idempotency, transaction của từng kho và đối soát operation ID mới bảo vệ trạng thái khi timeout/cancel. Một pipeline Reactor có thể truyền tín hiệu qua MongoDB, Redis, Cassandra và Neo4j, nhưng **không tự tạo giao dịch phân tán hay bảo đảm một thao tác đã bị hủy thật sự tại server**.

