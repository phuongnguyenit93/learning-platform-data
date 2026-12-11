# Tích hợp Resilience4j với client đồng bộ hoặc reactive

> **Chương:** Ngắt mạch và cô lập  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry và quản lý kết nối; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường.  
> **Phạm vi:** Resilience4j với Java/Spring, HTTP client đồng bộ như `RestClient`/`RestTemplate`/`OpenFeign` và client reactive như `WebClient`/Reactor. Các ví dụ hướng đến Spring Boot 3, Java 17+ và Resilience4j 2.x; đối chiếu API và dependency BOM trong dự án khi dùng phiên bản khác.

## 1. Bối cảnh: một upstream chậm có thể làm hỏng nhiều chức năng khác

Giả sử dịch vụ `OrderService` dùng HTTP client gọi `InventoryService`. Một ngày, InventoryService xử lý chậm và thường trả HTTP `503`. Nếu OrderService tiếp tục gửi hàng nghìn request tới nó:

- Các thread đồng bộ bị giữ khi chờ HTTP response.
- HTTP connection pool bị chiếm và yêu cầu mới phải đợi lease.
- Retry đẩy thêm request tới một upstream đang quá tải.
- CPU có thể vẫn thấp nhưng p95/p99 latency và số request đang chờ tăng.
- Những endpoint khác dùng chung worker/pool có thể bị ảnh hưởng theo.

Resilience4j hỗ trợ những cơ chế **ngắt mạch (Circuit Breaker)**, **cô lập đồng thời (Bulkhead)**, **thử lại có điều kiện (Retry)**, **giới hạn thời gian (TimeLimiter)** và **giới hạn tốc độ (RateLimiter)**. Chúng giải quyết các vấn đề **khác nhau**; không được bật tất cả bằng annotation rồi mặc định hệ thống đã an toàn.

```mermaid
flowchart LR
    U["Incoming requests"] --> A["Admission / deadline"]
    A --> R["Retry policy<br/>nếu được phép"]
    R --> B["Bulkhead<br/>giới hạn đồng thời"]
    B --> C["CircuitBreaker<br/>từ chối khi OPEN"]
    C --> T["HTTP transport<br/>pool, TLS, proxy, timeout"]
    T --> S["Inventory API"]
    C -. "fail fast" .-> E["Domain error / fallback"]
    B -. "reject" .-> E
```

Sơ đồ mô tả trách nhiệm, **không quy định thứ tự decorator cố định**. Thứ tự cụ thể sẽ quyết định phép đếm failures, số retry attempts, việc giữ bulkhead permit trong backoff và quan sát latency. Phần sau sẽ minh họa và kiểm thử từng lựa chọn.

### Mục tiêu học tập

Hoàn thành bài này, bạn cần có khả năng:

1. Giải thích state machine `CLOSED → OPEN → HALF_OPEN` và ý nghĩa failure/slow-call rates.
2. Phân biệt CircuitBreaker, Bulkhead, Retry, RateLimiter, timeout của transport và TimeLimiter.
3. Tích hợp Resilience4j bằng **programmatic decorators** và **Spring AOP annotations**.
4. Bảo vệ HTTP client đồng bộ mà không tự gây nghẽn Servlet threads, HTTP pool hoặc Reactor event-loop.
5. Dùng `CircuitBreakerOperator`, `BulkheadOperator` với `WebClient` mà không phá reactive subscription.
6. Thiết kế error classification, fallback, deadline, retry và idempotency đúng theo endpoint.
7. Kiểm thử bằng server HTTP cục bộ: breaker mở sau failures, không còn request tới origin, half-open probing, bulkhead full, retry và cancellation.
8. Thiết lập metrics/alert có ích mà không tạo high-cardinality labels hoặc rò credential.

## 2. Chọn công cụ theo vấn đề — không theo tên annotation

| Cơ chế | Giới hạn/bảo vệ | Nó không tự làm được |
| --- | --- | --- |
| **CircuitBreaker** | Theo dõi tỷ lệ lỗi/cuộc gọi chậm, tạm từ chối các calls khi downstream suy giảm | Không giới hạn số calls đồng thời khi đang CLOSED |
| **Semaphore Bulkhead** | Giới hạn số calls đồng thời tới một downstream | Không đo tỷ lệ lỗi theo thời gian và không tự mở/ngắt mạch |
| **ThreadPoolBulkhead** | Dành thread pool và queue riêng cho tác vụ blocking/async phù hợp | Không biến một HTTP client đồng bộ thành network I/O non-blocking |
| **Retry** | Phát lại call khi một điều kiện an toàn/transient được thỏa | Không đảm bảo POST idempotent hoặc body replayable |
| **TimeLimiter** | Hạn chế thời gian chờ kết quả async/future/reactive theo cơ chế áp dụng | Không chắc hủy được nghiệp vụ đã bắt đầu trên server |
| **RateLimiter** | Giới hạn tần suất calls theo thời gian | Không thay cho giới hạn đồng thời, pool hoặc timeout |
| **HTTP timeout** | Giới hạn connect/read/response/call theo transport | Không tự quản lý workflow nhiều calls hoặc retry |
| **Connection pool** | Giới hạn/tái sử dụng connections thực | Không bảo đảm không có retry storm hay CircuitBreaker OPEN |

### 2.1. Ví dụ các vấn đề trông giống nhau nhưng khác nguyên nhân

| Quan sát | Nghi ngờ | Ưu tiên |
| --- | --- | --- |
| Inventory trả 503 liên tục | Downstream unavailable | CircuitBreaker + retry classifier |
| Inventory vẫn khỏe nhưng 2.000 calls cùng lúc | Quá nhiều concurrency | Bulkhead/admission control |
| Response p99 tăng nhưng không có lỗi HTTP | Slow calls làm giữ tài nguyên | Slow-call rate, timeout, Bulkhead |
| Mọi call đang retry cùng lúc | Retry amplification | Retry budget/backoff/jitter/rate limit |
| Client đợi connection pool lease | Pool saturation/leak | Pool metrics, lease timeout, response lifecycle |
| WebFlux event-loop block bởi RestClient | Blocking trên sai thread | Offload hoặc chuyển reactive transport |
| POST timeout nhưng đơn đã tạo | Outcome unknown | Idempotency key và đối soát, **không retry mù** |

**Ngắt mạch không sửa lỗi server.** Nó bảo vệ caller và giảm tải tạm thời, tạo thời gian cho downstream hồi phục. Nếu dữ liệu bắt buộc phải chính xác ngay, phải trả lỗi thay vì đưa dữ liệu giả để che một upstream đang hỏng.

## 3. CircuitBreaker state machine

### 3.1. CLOSED: cho phép calls và đo kết quả

Khi `CLOSED`, CircuitBreaker cho phép request đi qua. Sau mỗi call được ghi nhận, nó cập nhật metrics trong **sliding window**:

- Failure rate: tỷ lệ calls được tính là thất bại.
- Slow-call rate: tỷ lệ calls có thời lượng trên ngưỡng slow call.
- Các biến cố success/error và duration tùy cấu hình.

Sau khi đạt `minimumNumberOfCalls`, nếu tỷ lệ lỗi hoặc slow calls vượt ngưỡng, breaker có thể chuyển sang `OPEN`.

### 3.2. OPEN: fail fast

Khi `OPEN`, request mới thông thường bị **từ chối trước khi gọi HTTP client**, dẫn đến `CallNotPermittedException`. Đây là **local rejection**, không phải response HTTP `503` từ origin. Metrics và lỗi trả cho caller phải phân biệt hai nguồn.

### 3.3. HALF_OPEN: phép thử hồi phục

Sau khoảng chờ được cấu hình, breaker chuyển hoặc được cho phép chuyển sang `HALF_OPEN`. Nó chỉ cho phép một số calls thăm dò (`permittedNumberOfCallsInHalfOpenState`).

- Probe thành công/đủ nhanh theo thresholds → có thể quay về `CLOSED`.
- Probe thất bại/chậm vượt thresholds → có thể lại `OPEN`.
- Các calls vượt quota half-open bị từ chối.

Một upstream chậm có thể giữ các half-open permits lâu nếu không có timeout; do đó timeout thực ở HTTP transport và deadline operation vẫn cần thiết.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call rate vượt threshold
    OPEN --> HALF_OPEN: wait interval / manual transition
    HALF_OPEN --> CLOSED: các probe đủ khỏe
    HALF_OPEN --> OPEN: probe lỗi hoặc chậm quá ngưỡng
    CLOSED --> CLOSED: gọi và cập nhật metrics
    OPEN --> OPEN: các calls mới bị từ chối
```

Ngoài ba trạng thái chính, Resilience4j còn hỗ trợ các trạng thái đặc biệt như `DISABLED`, `FORCED_OPEN` và `METRICS_ONLY`. Chỉ dùng khi hiểu tác động đến circuit transitions, thu thập metrics và quyền vận hành; không nhầm với `HALF_OPEN`.

### 3.4. Threshold theo rolling window, không phải đếm mọi lỗi từ khi khởi động

Ví dụ cấu hình:

```text
slidingWindowType = COUNT_BASED
slidingWindowSize = 20
minimumNumberOfCalls = 10
failureRateThreshold = 50%
slowCallDurationThreshold = 2s
slowCallRateThreshold = 70%
waitDurationInOpenState = 30s
permittedNumberOfCallsInHalfOpenState = 3
```

Khi chỉ có ba calls và cả ba lỗi, breaker **chưa nhất thiết OPEN** vì chưa đạt minimum 10. Khi đủ 10 calls, nếu có 6 failures (60%) thì ngưỡng 50% đã bị vượt và breaker có thể mở. Với 20 calls có 15 calls chậm trên 2 giây, tỷ lệ slow 75% cũng có thể kích hoạt OPEN dù nhiều calls trả HTTP 200.

**Đếm chậm không có nghĩa đếm lỗi.** Một call chậm 3 giây rồi trả 200 vẫn có thể là thành công về status, đồng thời bị tính là slow call. Breaker cần phân biệt cả hai metric.

### 3.5. Count-based và time-based sliding window

| Kiểu | Ý nghĩa | Phù hợp |
| --- | --- | --- |
| `COUNT_BASED` | Đánh giá trên N calls gần nhất | Downstream có lưu lượng đủ ổn định, dễ lý giải |
| `TIME_BASED` | Đánh giá trên cửa sổ thời gian gần đây | Lưu lượng nhiều, cần cảm nhận xu hướng theo thời gian |

Chọn `minimumNumberOfCalls` tránh mở breaker chỉ vì 1 lỗi trong lúc ít traffic. Nhưng đặt quá cao có thể khiến breaker không phản ứng với một upstream ít được gọi. Đặt window nhỏ dễ dao động; đặt quá lớn có thể chậm phát hiện suy giảm.

## 4. Phân loại exception: đừng tính mọi 4xx là “downstream hỏng”

Nếu client gọi sai body và nhận HTTP 422, lỗi thuộc phía caller/contract chứ không chứng minh InventoryService không khỏe. Nếu client bị HTTP 403 do thiếu scope, mở CircuitBreaker chỉ làm che lỗi cấu hình/quyền.

### 4.1. Gợi ý theo HTTP status

| Kết quả | CircuitBreaker failure? | Lý do |
| --- | --- | --- |
| 200, 201, 204 hợp đồng | Thường không | HTTP request thành công |
| 202 Accepted | Thường không | Upstream đã nhận việc; **job có thể chưa hoàn tất** |
| 400, 405, 415, 422 | Thường ignore | Lỗi input/method/media type |
| 401, 403 | Thường ignore | Authentication/authorization, không phải độ khỏe chung của upstream |
| 404 | Theo contract, thường ignore | Có thể là resource không tồn tại |
| 409, 412 | Thường ignore | Conflict/ETag/precondition |
| 429 | Tùy policy, thường quản lý bằng RateLimiter/backoff | Downstream đang giới hạn tải; không tự coi là outage |
| 500, 502, 503, 504 | Thường record | Lỗi dịch vụ/gateway tạm thời hoặc kéo dài |
| DNS/TCP/reset/response timeout | Thường record nếu do upstream/network | Cần tách lỗi cấu hình, TLS và local overload |
| TLS hostname mismatch/certificate invalid | Không nên xem là transient retry | Phải sửa trust/cấu hình; circuit policy cần được cân nhắc |
| Local BulkheadFullException | Thường không record vào circuit của upstream | Đây là local admission rejection |
| CallNotPermittedException | Không phải failure từ origin | Circuit đang từ chối call theo policy |

### 4.2. Record failure khác ignore exception

Resilience4j cho phép cấu hình **predicates** hoặc exception lists:

- `recordException`: chọn failures nào làm tăng failure-rate.
- `ignoreException`: bỏ qua lỗi mà breaker **không nên tính là success hay failure**, theo thứ tự ưu tiên trong API.

Một exception không được record làm failure **không mặc nhiên tương đương ignore**. Khi xây health metrics, cần chủ động xác định lỗi 4xx nên được tính thành kết quả thành công về độ khỏe upstream hay bỏ qua hẳn. Không viết predicate ngẫu nhiên rồi nghĩ tất cả lỗi đều được bỏ qua.

Ví dụ dùng với `RestClient` ở phần sau sẽ ignore HTTP 4xx và record HTTP 5xx, lỗi transport có điều kiện. Code cần test trực tiếp trạng thái breaker sau tập response.

## 5. Tích hợp programmatic cho RestClient đồng bộ

### 5.1. Dependencies và phạm vi version

Với Spring Boot 3, một cách thông thường là dùng Resilience4j 2.x và dependencies tương ứng:

```text
Spring RestClient:   spring-web
Resilience4j core:   resilience4j-circuitbreaker
                     resilience4j-bulkhead
                     resilience4j-retry
                     resilience4j-timelimiter (nếu cần)
Spring AOP integration:
                     resilience4j-spring-boot3
                     spring-boot-starter-aop
Reactive operators:  resilience4j-reactor
Metrics:             resilience4j-micrometer
```

Danh sách là **gợi ý tên modules**, không yêu cầu thêm mọi dependency cho mọi dự án. Dùng dependency management/BOM tương thích và kiểm tra artifact/version thực tế. `RestClient` xuất hiện từ Spring Framework 6.1; dự án Framework 6.0 có thể dùng `RestTemplate`/`WebClient` với API tương ứng.

### 5.2. Cấu hình breaker và semaphore bulkhead

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

CircuitBreakerConfig cbConfig = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .slowCallRateThreshold(70.0f)
        .waitDurationInOpenState(Duration.ofSeconds(30))
        .permittedNumberOfCallsInHalfOpenState(3)
        .ignoreException(error ->
                error instanceof RestClientResponseException ex
                && ex.getStatusCode().is4xxClientError())
        .recordException(error ->
                error instanceof ResourceAccessException
                || error instanceof RestClientResponseException ex
                && ex.getStatusCode().is5xxServerError())
        .build();

CircuitBreaker breaker = CircuitBreaker.of("inventory", cbConfig);

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
        .maxConcurrentCalls(8)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead bulkhead = Bulkhead.of("inventory", bulkheadConfig);
```

Điểm cần kiểm tra:

1. `ignoreException` bỏ qua 4xx để tránh coi lỗi caller là tín hiệu upstream không khỏe.
2. `recordException` tính HTTP 5xx và `ResourceAccessException` là failures. Trong production cần phân biệt **TLS config errors** hoặc local errors bên trong loại transport này; không blanket record mọi trường hợp không có status.
3. `maxWaitDuration(Duration.ZERO)` giúp fail fast khi bulkhead đã đầy; không chặn thêm một servlet thread để chờ permit.
4. Các ngưỡng 8/10/20/30 giây **chỉ là mẫu minh họa**, cần đo traffic, p95/p99, pool, SLA và upstream capacity.
5. Breaker và bulkhead nên là instance dùng lại theo downstream/operation, **không tạo mới cho mỗi HTTP request**, nếu không lịch sử lỗi và giới hạn đồng thời sẽ mất tác dụng.

### 5.3. Bọc một lời gọi RestClient bằng hai decorator

```java
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.web.client.RestClient;

public record InventoryItem(
        String sku, int available, String warehouse) {}

public final class InventoryGateway {
    private final RestClient http;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public InventoryGateway(
            RestClient http, CircuitBreaker breaker, Bulkhead bulkhead) {
        this.http = http;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public InventoryItem getItem(String sku) {
        Supplier<InventoryItem> outbound = () ->
                http.get()
                        .uri("/v1/items/{sku}", sku)
                        .retrieve()
                        .body(InventoryItem.class);

        Supplier<InventoryItem> guarded =
                Bulkhead.decorateSupplier(
                        bulkhead,
                        CircuitBreaker.decorateSupplier(
                                breaker, outbound));

        InventoryItem result = guarded.get();
        if (result == null) {
            throw new IllegalStateException(
                    "Unexpected empty inventory response");
        }
        return result;
    }
}
```

Điểm cốt lõi nằm ở thứ tự:

```text
Caller
   -> Bulkhead.acquirePermission()
       -> CircuitBreaker.acquirePermission()
           -> RestClient HTTP call
       -> CircuitBreaker ghi nhận kết quả
   -> Bulkhead.releasePermission()
```

Nếu Bulkhead từ chối do đã đủ 8 concurrent calls, **CircuitBreaker bên trong không bị gọi**, nên local rejection không làm tăng failure-rate của InventoryService. Ngược lại, nếu đặt breaker bên ngoài bulkhead, `BulkheadFullException` có thể bị tính thành breaker failure nếu không được ignore.

Một trade-off khác: khi CircuitBreaker đang OPEN, caller vẫn xin một bulkhead permit trong thời gian rất ngắn trước khi bị từ chối. Nếu muốn fail fast trước bulkhead, đảo thứ tự nhưng phải cấu hình exception classification để breaker **không đếm local bulkhead rejection**. **Không có thứ tự duy nhất đúng cho mọi hệ thống**.

### 5.4. Breaker không thay HTTP timeout

Nếu `RestClient` đợi mãi ở socket read hoặc pool lease, CircuitBreaker **không tự cắt request đang chạy**. Nó ghi duration khi call hoàn tất, trừ khi đã có giới hạn từ client/timeout wrapper.

Cần cấu hình:

- Connect/read/response/pool lease timeout trên `ClientHttpRequestFactory`/Apache HC5/JDK client.
- Deadline tổng nghiệp vụ bao gồm queue, token refresh, retry và parsing.
- Bulkhead để giới hạn số simultaneous calls.
- CircuitBreaker để từ chối khi downstream đã suy giảm.

Một breaker `OPEN` giảm calls mới, nhưng không phải công cụ hủy tất cả HTTP requests đã được gửi trước khi mở.

## 6. Spring Boot 3: dùng registry, cấu hình YAML và AOP annotations

Resilience4j có Spring Boot integration giúp tạo và quản lý instances theo tên.

### 6.1. application.yml minh họa

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventory:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 70
        slowCallDurationThreshold: 2s
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: true
  bulkhead:
    instances:
      inventory:
        maxConcurrentCalls: 8
        maxWaitDuration: 0
  retry:
    instances:
      inventoryRead:
        maxAttempts: 2
        waitDuration: 250ms
  timelimiter:
    instances:
      inventoryAsync:
        timeoutDuration: 3s
        cancelRunningFuture: true
```

Trong cấu hình này, `maxAttempts: 2` thường là **tổng hai attempts**, không phải hai retries sau lần đầu như `Reactor.retry(2)`. Đừng nhầm hai API. `automaticTransitionFromOpenToHalfOpenEnabled` thay đổi cách breaker tự chuyển trạng thái; nếu tắt, chuyển trạng thái vẫn có thể được kích hoạt khi có call thăm dò tùy implementation.

**Đây chưa phải cấu hình production** vì `retry` chưa có exception policy/status allowlist, bulkhead 8 chưa được cân bằng với pool/upstream và timelimiter chưa được đặt trong execution path phù hợp. Cấu hình `cancelRunningFuture` cũng không chứng minh server-side job bị hủy.

### 6.2. Annotation trên một method bên ngoài boundary

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.bulkhead.annotation.Bulkhead.Type;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryService {
    private final RestClient api;

    public InventoryService(RestClient api) {
        this.api = api;
    }

    @Bulkhead(name = "inventory", type = Type.SEMAPHORE)
    @CircuitBreaker(name = "inventory",
            fallbackMethod = "inventoryUnavailable")
    public InventoryItem getItem(String sku) {
        return api.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }

    private InventoryItem inventoryUnavailable(
            String sku, Throwable cause) {
        // Chỉ minh họa chữ ký fallback. Không được bịa tồn kho.
        throw new InventoryUnavailableException(sku, cause);
    }
}
```

`InventoryUnavailableException` là domain exception do ứng dụng định nghĩa. Chữ ký fallback phải tương thích method gốc (tham số và exception cuối) theo annotation integration/version. **Fallback không nên trả `available = 999` hoặc `available = 0` nếu đó là dữ liệu giả**, bởi vì upstream không khỏe không chứng minh hàng còn hay hết.

### 6.3. AOP proxy có thể không chạy khi tự gọi method trong cùng bean

Phản mẫu:

```java
@Service
class InventoryApplicationService {
    public InventoryItem process(String sku) {
        return this.getItem(sku); // Self-invocation bỏ qua proxy Spring AOP.
    }

    @CircuitBreaker(name = "inventory")
    public InventoryItem getItem(String sku) {
        return httpCall(sku);
    }
}
```

Với Spring AOP proxy thông thường, gọi `this.getItem(...)` **không đi qua proxy**, nên annotation có thể không được áp dụng. Giải pháp thường là tách gateway thành bean khác rồi inject qua Spring, hoặc dùng programmatic decorator khi cần kiểm soát rõ đường thực thi. Test phải chứng minh breaker mở và không gửi request, chứ không chỉ kiểm tra annotation tồn tại.

### 6.4. Nhiều annotations không đảm bảo thứ tự theo thứ tự hiển thị

`@CircuitBreaker`, `@Bulkhead`, `@Retry`, `@TimeLimiter` và `@RateLimiter` được triển khai qua các Spring aspects với thứ tự riêng (có thể cấu hình). Thứ tự **không được suy từ thứ tự các dòng annotation trên method**.

Điều cần chốt:

- Breaker thấy **mỗi attempt** hay **toàn workflow sau retries**?
- Bulkhead permit được giữ **trong cả backoff** hay chỉ trong attempt?
- TimeLimiter bao quanh phần nào? Nó có đếm chờ pool/queue không?
- Fallback đặt ở đâu, có che tất cả failures trước khi breaker ghi nhận không?

Khi thứ tự quan trọng, **programmatic composition** dễ kiểm soát và kiểm thử hơn. Nếu dùng annotations, hãy xác minh aspect order trong phiên bản đang triển khai.

## 7. OpenFeign/JDK HttpClient đồng bộ: cơ chế vẫn bảo vệ lời gọi blocking

Resilience4j bọc **hành vi gọi Java**, không phụ thuộc method do HTTP client nào thực hiện:

```java
Supplier<InventoryItem> protectedFeign =
        Bulkhead.decorateSupplier(
                bulkhead,
                CircuitBreaker.decorateSupplier(
                        breaker,
                        () -> feignInventory.getItem("P-42")));

InventoryItem item = protectedFeign.get();
```

Biến `feignInventory` là Spring Cloud OpenFeign client đã được tạo. Lời gọi Feign vẫn đồng bộ: nếu upstream chậm 2 giây, **thread gọi Feign bị chặn 2 giây**, trừ khi transport timeout trước. CircuitBreaker không chuyển nó sang non-blocking.

### 7.1. Nếu gọi từ WebFlux event-loop thì sao?

Phản mẫu:

```java
@GetMapping("/stock/{sku}")
Mono<InventoryItem> unsafe(@PathVariable String sku) {
    InventoryItem item = protectedFeignGateway.getItem(sku);
    return Mono.just(item);
}
```

Nếu callback/controller đang chạy trên Reactor Netty event-loop, điều này **block event-loop**. Bọc Feign trong breaker không giải quyết execution model.

Bridge tạm:

```java
public Mono<InventoryItem> getItemReactiveBridge(String sku) {
    return Mono.fromCallable(() ->
                    protectedFeignGateway.getItem(sku))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`boundedElastic` giúp offload blocking call, nhưng **vẫn giữ worker trong lúc chờ network**. Cần giới hạn worker/queue, bulkhead và HTTP pool; cancellation từ Mono không chắc hủy ngay Feign socket I/O đang chạy. Với workloads đòi non-blocking thật, xem `WebClient`.

### 7.2. ThreadPoolBulkhead khác semaphore bulkhead

| Loại | Cơ chế | Cần chú ý |
| --- | --- | --- |
| `Bulkhead` semaphore | Xin permit trước call và release sau; thường thực thi trên caller thread | Dùng tốt với đồng bộ hoặc reactive operator nếu không block khi chờ permit |
| `ThreadPoolBulkhead` | Đưa tác vụ vào pool/queue riêng, trả kết quả async theo API | Không sử dụng một worker pool vô hạn; cần queue cap, timeout và shutdown |

ThreadPoolBulkhead có thể cô lập các blocking HTTP calls mà không chặn thread khởi tạo, nhưng trong một MVC request cuối cùng `join()`/`get()` vẫn làm caller chờ; ở WebFlux phải compose async result đúng cách, không block event-loop. Không kết luận “đã dùng ThreadPoolBulkhead nên socket I/O trở thành reactive”.

### 7.3. Tránh double isolation không kiểm soát

Đặt ThreadPoolBulkhead bên ngoài `Mono.fromCallable(...).subscribeOn(boundedElastic())` có thể tạo **hai lớp scheduler/queue**. Có thể chấp nhận khi thiết kế rõ, nhưng thường làm tăng latency và gây khó chẩn đoán. Chọn một mô hình điều phối công việc blocking, phối hợp với semaphore bulkhead nếu cần cap concurrency.

## 8. Reactive WebClient: transformDeferred với Reactor operators

Resilience4j có module Reactor để tích hợp circuit breaker, bulkhead và các policy bằng operators theo Reactive Streams.

### 8.1. Dependencies và imports chủ yếu

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
```

Không dùng method `decorateSupplier` trực tiếp để gọi `Mono.block()` bên trong WebFlux. Với WebClient, hãy **giữ publisher reactive** và dùng operator ở đúng vị trí.

### 8.2. Một gateway reactive không block

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryGateway {
    private final WebClient api;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public ReactiveInventoryGateway(
            WebClient api, CircuitBreaker breaker, Bulkhead bulkhead) {
        this.api = api;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public Mono<InventoryItem> getItem(String sku) {
        return Mono.defer(() -> api.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryItem.class))
                .timeout(Duration.ofSeconds(3))
                .transformDeferred(CircuitBreakerOperator.of(breaker))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }
}
```

Trong ví dụ, thứ tự theo luồng tín hiệu:

```text
Subscriber
  -> BulkheadOperator (cap concurrent subscriptions)
     -> CircuitBreakerOperator (permission / record terminal result)
        -> Reactor timeout (tạo TimeoutException nếu upstream chậm)
           -> WebClient HTTP exchange
```

Vì `timeout` nằm **bên trong** CircuitBreakerOperator, khi timeout phát `onError(TimeoutException)` và được cấu hình record, breaker có thể ghi nhận failure. Nếu đưa `timeout` **ra ngoài CircuitBreakerOperator**, timeout từ phía downstream có thể chỉ hủy subscription vào breaker thay vì đi qua nó dưới dạng error, dẫn đến metrics khác. Luôn test thực tế với phiên bản Resilience4j/Reactor đang dùng.

**Quan trọng:** `Mono.defer` giúp xây request ở subscription, nhưng không thay thế SSL/connection/response timeout ở Reactor Netty. Một timeout Reactor thường hủy subscription phía client; **không chứng minh server chưa xử lý side effect**.

### 8.3. Một Mono có thể bị subscribe nhiều lần

```java
Mono<InventoryItem> pending = reactiveGateway.getItem("P-42");

// Hai subscriptions vào Mono lạnh thường tạo hai HTTP GET.
pending.subscribe(item -> use(item));
pending.subscribe(item -> use(item));
```

CircuitBreaker/Bulkhead permission cũng được xin theo từng subscription. Với POST side effect, hai subscriptions có thể tạo hai POST. Đừng dùng `subscribe()` trong service rồi trả Mono đó cho WebFlux controller để framework subscribe lần nữa.

### 8.4. Circuit OPEN được biểu diễn thế nào trong reactive chain?

Khi breaker đang OPEN, `CircuitBreakerOperator` từ chối subscription bằng `onError(CallNotPermittedException)` theo Reactor contract. Caller nhận **error signal**, không phải HTTP 503 từ upstream. Nếu policy fallback muốn trả status 503 ở **API server của chính bạn**, đó là mapping tại inbound boundary và cần phân biệt local rejection với origin response.

### 8.5. Bulkhead full khác 429 từ upstream

Khi semaphore Bulkhead hết permit, `BulkheadOperator` có thể phát `BulkheadFullException` mà **không gửi HTTP request**. Đây là **local overload**. HTTP `429` là status thực được server/gateway trả về. Không trộn cả hai vào cùng metric `origin_http_429`.

## 9. Thứ tự Retry, CircuitBreaker và Bulkhead tác động đến metrics

Giả sử GET có thể retry khi HTTP 503. Xem hai cách:

### 9.1. Breaker bên trong Retry: đo từng attempt

```java
Mono<InventoryItem> result = Mono.defer(() ->
                api.get().uri("/v1/items/P-42")
                        .retrieve()
                        .bodyToMono(InventoryItem.class))
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .transformDeferred(BulkheadOperator.of(bulkhead))
        .retryWhen(reactor.util.retry.Retry.backoff(
                        1, Duration.ofMillis(250))
                .filter(error ->
                        error instanceof org.springframework.web.reactive
                                .function.client.WebClientResponseException ex
                        && ex.getStatusCode().value() == 503))
        .timeout(Duration.ofSeconds(5));
```

Một subscription ngoài cùng có thể tạo **hai HTTP attempts** (một lần đầu, một retry). Vì CircuitBreaker/Bulkhead được subscribe lại trên mỗi attempt, chúng có thể ghi hai calls và giải phóng permit giữa attempts. `Retry.backoff(1, ...)` là **một retry**, không phải tổng một attempt.

Điểm hay: Bulkhead không giữ permit trong lúc Reactor chờ backoff. Điểm cần kiểm tra: khi breaker chuyển OPEN sau attempt đầu, retry thứ hai có thể bị từ chối với `CallNotPermittedException`; filter retry phải **không retry** local rejection.

### 9.2. Breaker bên ngoài Retry: đo logical operation

```java
Mono<InventoryItem> result = Mono.defer(() -> api.get()
                .uri("/v1/items/P-42")
                .retrieve()
                .bodyToMono(InventoryItem.class))
        .retryWhen(reactor.util.retry.Retry.backoff(
                1, Duration.ofMillis(250))
                .filter(this::isTransientReadFailure))
        .transformDeferred(CircuitBreakerOperator.of(breaker));
```

Ở đây breaker theo dõi **một operation** hoàn tất sau retry, có thể ghi success sau khi attempt đầu 503 và attempt sau 200. Nó cũng có thể đánh dấu slow do tổng thời gian gồm backoff. Nếu không đo attempts riêng, bạn có thể bỏ lỡ thực tế origin nhận nhiều requests.

`this::isTransientReadFailure` là method do ứng dụng định nghĩa, phải phân biệt HTTP 429/503 và transport transient với 401/403/422 hoặc POST outcome unknown. Ví dụ này nhằm minh họa **thứ tự**, chưa có toàn bộ retry budget/deadline.

### 9.3. Tiêu chí chọn thứ tự

| Câu hỏi | Breaker theo attempt | Breaker theo logical operation |
| --- | --- | --- |
| Origin đang nhận bao nhiêu failures thật? | Thể hiện rõ hơn từng attempt | Có thể che lỗi đầu nếu retry thành công |
| Caller cuối cùng thất bại bao nhiêu? | Cần metric operation riêng | Thể hiện rõ hơn kết quả cuối |
| Slow duration gồm backoff? | Thường không | Có thể có |
| Breaker OPEN giữa chuỗi retry | Có thể chặn attempt tiếp theo | Breaker đã cấp permission cho workflow hiện tại |
| Cần request-level HTTP metrics | Vẫn cần transport instrumentation | Vẫn cần transport instrumentation |

Một production system nên đo **hai tầng**: HTTP attempts và logical operations. Không dùng duy nhất breaker metric để suy số requests trên wire.

### 9.4. Retry và TimeLimiter không xóa nghĩa vụ idempotency

Nếu WebClient POST tạo payment bị timeout sau khi server đã commit, `retryWhen` có thể phát lại POST dù circuit và bulkhead đều hoạt động đúng. CircuitBreaker chỉ biết caller thấy failure; nó không biết payment đã được ghi.

Với POST/PATCH non-idempotent:

- Phải có server-supported idempotency key hoặc tra cứu/đối soát.
- Giữ nguyên key/payload qua các attempts của một operation.
- Kiểm tra request body replayable; InputStream một lần không phát lại được.
- Không retry vì `CallNotPermittedException` hoặc `BulkheadFullException`.
- Dừng khi vượt total deadline, không reset ngân sách cho từng attempt.

## 10. TimeLimiter: giới hạn chờ nhưng không đảm bảo remote cancellation

### 10.1. Blocking call và TimeLimiter

Một `RestClient`/Feign synchronous call chạy trên caller thread **không tự trở thành cancellable** chỉ nhờ annotation `@TimeLimiter`. TimeLimiter thường được áp dụng cho **CompletionStage/Future** hoặc các kiểu return reactive được integration hỗ trợ.

Nếu dùng `CompletableFuture`, timeout có thể kết thúc waiting/completion phía caller. Nhưng một HTTP call blocking đã chạy trên worker **có thể tiếp tục giữ thread/socket** nếu transport không hỗ trợ hủy ngay. Cần timeout thực ở HTTP request factory/client, queue cap và shutdown policy.

### 10.2. Reactive timeout trong WebClient

```java
Mono<InventoryItem> guarded = reactiveGateway.getItem("P-42")
        .timeout(Duration.ofSeconds(4));
```

`Mono.timeout` có thể kết thúc publisher bằng `TimeoutException` và hủy subscription; không bảo đảm upstream chưa thực hiện side effect. Khi đặt bên ngoài/đằng sau resilience operators, kiểm tra metrics: **cancellation không nhất thiết được ghi thành CircuitBreaker failure** nếu exception được phát ra sau breaker.

### 10.3. Transport timeout, reactive timeout và workflow deadline

| Mức | Cấu hình ví dụ | Điều kiểm soát |
| --- | --- | --- |
| TCP connect | Reactor Netty/JDK/Apache HC5/OkHttp | Chờ tạo kết nối theo transport |
| HTTP response/read | Reactor Netty `responseTimeout`, Apache HC5 `responseTimeout`, OkHttp `readTimeout` | Chờ phản hồi/dữ liệu theo semantics |
| Reactor publisher | `Mono.timeout(Duration)` | Chờ tín hiệu Mono theo operator |
| Per-attempt cap | Timeout trong source của retry | Mỗi HTTP attempt |
| Total operation deadline | Timeout bên ngoài retries, hoặc deadline context | Toàn workflow được bao phủ |

Nếu retries chạy ba lần, mỗi attempt timeout ba giây thì total operation có thể lâu hơn chín giây vì còn backoff/pool/queue. Luôn có một **deadline tổng** khi SLA yêu cầu.

### 10.4. Flux streaming cần policy khác Mono

Với `Flux<EventDto>` từ SSE/NDJSON, `timeout(Duration)` thông thường là **khoảng im lặng giữa tín hiệu**, không phải tổng lifetime. Stream gửi event mỗi vài giây có thể sống hàng giờ. Nếu cần cắt tuổi đời tối đa, thiết kế cancellation/lifetime limit riêng và kiểm tra việc giải phóng connector resources. Không dùng một timeout ngắn có thể cắt legitimate long-lived stream một cách mù quáng.

## 11. Bulkhead: isolation và capacity planning

### 11.1. Một downstream không nên chiếm mọi tài nguyên

Giả sử:

```text
OrderService inbound concurrency = 300
HTTP pool tổng = 100 connections
InventoryService max concurrent capacity = 20
PaymentService cần một phần pool/threads riêng
```

Nếu InventoryService chậm, 300 callers đều chờ vào cùng một pool có thể khiến request tới PaymentService chịu ảnh hưởng. Bulkhead dành một giới hạn có kiểm soát cho InventoryService (ví dụ 12 concurrent calls), và các request vượt giới hạn có thể được từ chối nhanh.

### 11.2. Bulkhead, pool, RateLimiter khác nhau

| Thành phần | Đơn vị giới hạn | Rủi ro khi nhầm |
| --- | --- | --- |
| Bulkhead | Số calls **đang chạy đồng thời** | Đặt lớn hơn upstream capacity gây quá tải |
| Connection pool | Số connections có thể lease/reuse | Chờ lease dù Bulkhead còn permit |
| RateLimiter | Số calls trong **một khoảng thời gian** | Burst có thể chiếm đồng thời nhiều connections |
| Scheduler/worker pool | Số threads/tasks và queue | Blocking calls giữ worker dù chưa lấy được HTTP connection |

Một cấu hình bulkhead 100 cùng connection pool per-route 10 khiến tối đa 90 calls có thể chờ pool lease. Ngược lại, bulkhead 8 với pool 100 có thể để nhiều sockets rảnh nhưng bảo vệ upstream khỏi concurrency vượt 8. Điều quan trọng là ngân sách tài nguyên và throughput đo được.

### 11.3. Công thức ước lượng theo Little's Law

Một ước lượng cho concurrency ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\): số calls đồng thời trung bình.
- \(\lambda\): tốc độ calls thành công/được chấp nhận mỗi giây.
- \(W\): thời gian mỗi call giữ tài nguyên (giây).

Ví dụ 40 calls/giây, latency trung bình 0,2 giây → trung bình khoảng 8 calls concurrent. Nhưng sizing **không dùng trung bình duy nhất**: phải tính peak, p95/p99, retry, streaming lâu và sự khác biệt giữa admitted và completed requests.

### 11.4. Không chờ permit vô hạn

Semaphore bulkhead `maxWaitDuration(Duration.ZERO)` giúp fail fast khi đầy. Một policy chờ permit 30 giây có thể giữ nhiều servlet threads và vượt SLA ngay cả khi HTTP response sau đó nhanh.

Với reactive integration, dùng operator không-blocking phù hợp và xác nhận semantics chờ permit trên phiên bản đang dùng; đừng gọi `Semaphore.acquire()` trực tiếp trên Reactor event-loop.

## 12. Fallback: đúng nghiệp vụ trước khi “luôn trả 200”

Fallback là kết quả thay thế khi downstream không đáp ứng. Nó **không nhất thiết là một giá trị mặc định**.

### 12.1. Fallback tương đối an toàn

Các trường hợp có thể cân nhắc:

- GET nội dung công khai: trả **last-known-good cache** với TTL và chỉ rõ dữ liệu đã cũ.
- Recommendation service: trả danh sách rỗng nếu contract cho phép chức năng giảm chất lượng.
- Search suggestions: trả “tạm thời không khả dụng”, giữ chức năng chính.
- Inventory read chỉ mang tính tham khảo: trả “chưa xác minh” thay vì số lượng giả.

### 12.2. Fallback nguy hiểm

Không tự động trả:

- `available = 999` khi InventoryService lỗi.
- `paymentApproved = true` khi PaymentService timeout.
- `orderCreated = true` khi POST order không có response.
- Một token cũ/hết hạn để vượt qua security checks.

Những giá trị ấy có thể biến lỗi khả dụng tạm thời thành sai lệch dữ liệu hoặc giao dịch tài chính.

### 12.3. Domain result biểu diễn tình trạng chưa xác minh

```java
sealed interface InventoryLookupResult
        permits InventoryAvailable, InventoryUnavailable {}

record InventoryAvailable(InventoryItem item)
        implements InventoryLookupResult {}

record InventoryUnavailable(
        String sku, String reasonCode)
        implements InventoryLookupResult {}
```

Thay vì bịa một `InventoryItem` với `available=0`, adapter có thể trả `InventoryUnavailable("P-42", "DOWNSTREAM_OPEN")` cho chức năng cho phép trạng thái chưa biết. Với thao tác bắt buộc xác nhận tồn kho để giữ hàng, có thể phải **fail closed** theo nghiệp vụ.

### 12.4. Fallback không xóa dấu vết sự cố

Khi breaker OPEN, vẫn cần:

- Metric local rejection.
- Trace/span ghi circuit state và reason.
- Alert theo downstream và business impact.
- Log không lộ Authorization, Cookie, body hoặc PII.

Nếu fallback luôn trả HTTP 200 cho caller, availability dashboard có thể “xanh” trong khi nghiệp vụ không còn hoạt động. Đo **degraded outcomes** tách khỏi success.

## 13. Error classification: nguyên tắc cho Resilience4j + HTTP

### 13.1. Ba sự kiện cần phân biệt

1. **HTTP error từ origin:** client nhận status 503; có request đi qua mạng.
2. **Transport failure:** client không nhận response hoàn chỉnh, có thể DNS/TCP/TLS/reset/timeout.
3. **Local resilience rejection:** CircuitBreaker OPEN hoặc Bulkhead full; **không có request mới tới origin**.

Việc mapping ba loại này về cùng `UpstreamUnavailableException` có thể hữu ích ở domain boundary, nhưng metrics kỹ thuật vẫn cần giữ nguồn chính xác.

### 13.2. 401, 403, 407 và auth token refresh

| Status | Nguồn | Cách xử lý |
| --- | --- | --- |
| 401 | Origin API | Kiểm tra `WWW-Authenticate`, refresh hữu hạn theo principal |
| 403 | Origin API | Sửa quyền/scope; không retry liên tục |
| 407 | Forward proxy | Proxy auth theo `Proxy-Authenticate`; khác token origin |

Nếu 401 tạo refresh token follow-up, cần giới hạn số lần và tránh refresh storm. CircuitBreaker của InventoryService không nên OPEN chỉ vì client cấu hình sai credential của chính nó. Các calls tới identity provider có thể cần breaker/bulkhead riêng với policy và security boundary riêng.

### 13.3. Outcome unknown sau POST

Server có thể commit transaction rồi connection reset trước response. CircuitBreaker ghi failure vì caller không nhận kết quả, nhưng **không biết business operation đã thất bại**.

```mermaid
sequenceDiagram
    participant C as OrderService + Breaker
    participant S as InventoryService
    C->>S: POST /reservations (idempotency key)
    S->>S: Commit reservation R-42
    Note over C,S: Kết nối reset trước response
    S--xC: Không nhận được 201
    Note over C: CircuitBreaker ghi lỗi transport
    Note over S: Reservation R-42 vẫn tồn tại
```

Nếu policy retry operation, phải có server-supported idempotency/deduplication hoặc cơ chế tra cứu/đối soát; giữ cùng key/payload qua attempts. Breaker, Bulkhead và Retry **không tự cung cấp exactly-once semantics**.

## 14. Spring Boot annotations với reactive và fallback đúng kiểu

Một example minh họa reactive method:

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.bulkhead.annotation.Bulkhead.Type;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveStockService {
    private final WebClient client;

    public ReactiveStockService(WebClient client) {
        this.client = client;
    }

    @CircuitBreaker(
            name = "inventory",
            fallbackMethod = "fallback")
    @Bulkhead(name = "inventory", type = Type.SEMAPHORE)
    public Mono<InventoryItem> lookup(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryItem.class);
    }

    private Mono<InventoryItem> fallback(
            String sku, Throwable cause) {
        return Mono.error(
                new InventoryUnavailableException(sku, cause));
    }
}
```

Chữ ký fallback kiểu `Mono<InventoryItem>` tương thích phương thức reactive, trả error signal có ý nghĩa thay vì phản hồi dữ liệu giả. Cần `resilience4j-reactor` và Spring Boot integration tương thích. Nếu Spring AOP không đi qua proxy (self-invocation), annotation không được áp dụng.

**Cẩn thận:** nếu method có fallback bên ngoài breaker/annotation, hoặc fallback chạy trước khi aspect quan sát failure, metrics có thể không giống kỳ vọng. Hãy thử 503 liên tiếp và đếm server requests để xác nhận circuit OPEN thực tế.

## 15. Metrics và quan sát các trạng thái

### 15.1. Các metrics cần thiết

| Metric/event | Ý nghĩa vận hành |
| --- | --- |
| CircuitBreaker state: CLOSED/OPEN/HALF_OPEN | Circuit đang cho phép hay từ chối calls |
| Failure rate và slow-call rate | Mức suy giảm theo window |
| Calls: successful/failed/ignored | Kết quả đã ghi vào breaker |
| Not permitted calls | Calls bị từ chối khi breaker OPEN |
| Bulkhead available/max permits | Còn khả năng phục vụ đồng thời |
| Bulkhead rejected calls | Local overload/capacity reached |
| HTTP attempts và status | Requests thực sự tới origin, khác logical operation |
| Retry attempts/backoff | Khả năng amplification và tải tăng |
| Timeout by phase | Pool lease/connect/read/response/workflow |
| Caller business outcomes | Completed, degraded, failed, outcome unknown |

Micrometer/Actuator có thể xuất Resilience4j metrics khi có dependency/binding tương ứng, nhưng tên meter và tags phải được xác nhận theo version và cấu hình. Tránh viết alert dựa trên một tên metric không tồn tại trong deployment.

### 15.2. Circuit event publisher

```java
breaker.getEventPublisher()
        .onStateTransition(event ->
                logger.info(
                        "circuit={} transition={}",
                        event.getCircuitBreakerName(),
                        event.getStateTransition()));
```

`logger` là logger do ứng dụng cung cấp. Tên breaker nên là **low-cardinality** như `inventoryRead` hoặc `paymentWrite`, không tạo instance tên `inventory-user-<id>` cho mỗi user, tenant ngẫu nhiên hoặc URI có query. Nếu cần per-tenant isolation, cần ngân sách số instances và lifecycle rõ.

### 15.3. Circuit OPEN có nên làm Kubernetes liveness DOWN?

Không mặc định. Một downstream suy giảm không có nghĩa **process hiện tại bị hỏng không thể tự phục hồi**. Nếu liveness probe phụ thuộc breaker OPEN, Kubernetes có thể liên tục restart một service đang khỏe về process, làm trạng thái breaker reset và tạo thêm retry storm.

Readiness có thể liên quan khả năng phục vụ chức năng trọng yếu, nhưng phải phản ánh **tổng khả năng phục vụ** theo contract chứ không đơn giản đánh dấu DOWN mỗi khi một downstream phụ đóng circuit. Tách alerts “degraded dependency” khỏi “process liveness failure”.

## 16. Kiểm thử đồng bộ: CircuitBreaker OPEN phải chặn HTTP mới

Đây là test có giá trị cao hơn việc mock một Java interface. Nó tạo `RestClient` thực, gọi một HTTP server cục bộ và đếm requests.

### 16.1. JUnit + MockWebServer: 2 lỗi mở circuit

Ví dụ dùng OkHttp MockWebServer 4.x với `okhttp3.mockwebserver` (ở OkHttp 5, package test có thể khác), JUnit Jupiter, Spring Framework 6.1+:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

class SyncBreakerHttpTest {
    @Test
    void twoFailuresOpenCircuitAndThirdCallNeverReachesServer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("down"));
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("down"));
        // Nếu breaker không mở, response này sẽ bị nhận ngoài ý muốn:
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"P-42\","
                        + "\"available\":10,\"warehouse\":\"HCM\"}"));
        server.start();

        try {
            CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
                    .slidingWindowSize(2)
                    .minimumNumberOfCalls(2)
                    .failureRateThreshold(50f)
                    .waitDurationInOpenState(Duration.ofMinutes(1))
                    .build();
            CircuitBreaker cb = CircuitBreaker.of(
                    "inventory-test", cfg);
            Bulkhead bh = Bulkhead.of(
                    "inventory-test",
                    BulkheadConfig.custom()
                            .maxConcurrentCalls(2)
                            .maxWaitDuration(Duration.ZERO)
                            .build());

            RestClient http = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            InventoryGateway gateway =
                    new InventoryGateway(http, cb, bh);

            assertThrows(RestClientResponseException.class,
                    () -> gateway.getItem("P-42"));
            assertThrows(RestClientResponseException.class,
                    () -> gateway.getItem("P-42"));
            assertEquals(2, server.getRequestCount());
            assertEquals(CircuitBreaker.State.OPEN, cb.getState());

            assertThrows(CallNotPermittedException.class,
                    () -> gateway.getItem("P-42"));
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

**Kỳ vọng quan trọng:** sau hai 503, lần thứ ba bị từ chối **tại client**, origin vẫn chỉ thấy hai requests. Trong test, breaker mới được tạo có window nhỏ/threshold để quan sát dễ; production cần window phù hợp lưu lượng.

### 16.2. Test half-open phải tính cả successful và slow probes

Kịch bản kiểm thử:

1. Làm breaker OPEN bằng tập failures được record.
2. Cho breaker chuyển HALF_OPEN theo timer/điều khiển trạng thái phục vụ test.
3. Chỉ một số probe được phép; request vượt quota bị từ chối.
4. Nếu probes thành công và dưới slow threshold, breaker chuyển CLOSED.
5. Nếu probes thất bại/chậm vượt threshold, breaker quay OPEN.

Tránh test phụ thuộc `Thread.sleep` quá sát ngưỡng, dễ flaky trên CI. Nếu cần, dùng điều khiển transition trong test, virtual clock/testable scheduler hoặc chênh lệch thời gian đủ lớn và cleanup đầy đủ. **Manual transition để test** không nên trở thành logic business ở production.

### 16.3. Test không đếm 404 thành upstream failure

Với `RestClient` và custom `ignoreException` cho 4xx:

```text
Fixture:
  GET /items/missing -> 404
  GET /items/missing -> 404
  GET /items/P-42    -> 200

Assert:
  Caller nhận mapping NotFound theo contract.
  CircuitBreaker không OPEN chỉ vì hai 404.
  Origin vẫn nhận request P-42 sau đó.
```

Nếu 404 là do base URL sai, không nên retry, nhưng nó vẫn cần cảnh báo configuration/contract drift riêng; không đặt toàn bộ 404 vào “upstream unhealthy” một cách tự động.

## 17. Kiểm thử bulkhead bằng concurrency có kiểm soát

### 17.1. Test semaphore: một call giữ permit, call thứ hai bị từ chối

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

class BulkheadConcurrencyTest {
    @Test
    void rejectsSecondConcurrentCall() throws Exception {
        Bulkhead bulkhead = Bulkhead.of(
                "inventory-one-slot",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Supplier<String> guarded = Bulkhead.decorateSupplier(
                bulkhead, () -> {
                    entered.countDown();
                    try {
                        if (!release.await(3, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Test worker was not released");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "ok";
                });

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            Future<String> first = executor.submit(guarded::get);
            assertTrue(entered.await(2, TimeUnit.SECONDS));

            assertThrows(BulkheadFullException.class, guarded::get);
            // Local rejection không phải HTTP 429 từ origin.

            release.countDown();
            assertEquals("ok", first.get(2, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
```

Test chứng minh **admission control**. Nó không đo response time hoặc trạng thái breaker, vì không có HTTP server. Kết hợp thêm MockWebServer test nếu muốn chứng minh số HTTP requests thực tế khi bulkhead đầy.

### 17.2. Test cần bao gồm cancellation và release permit

Với WebClient reactive, thử:

- Call #1 subscribe và giữ stream SSE lâu.
- Call #2 bị BulkheadFullException khi permit còn bị giữ.
- Cancel subscription #1.
- Đợi cleanup hoàn tất, call #3 được phép.
- Không bị “leaked permission” khi upstream ném exception, timeout, body decode lỗi hoặc downstream cancel.

Cần kiểm tra phiên bản operator có release permit đúng khi `cancel` và `onError`. Đừng chỉ thử luồng thành công `onComplete`.

## 18. Kiểm thử WebClient Reactor: subscriptions và OPEN

Ví dụ `CircuitBreakerOperator` với `WebClient` và HTTP server mock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;

class ReactiveBreakerHttpTest {
    @Test
    void openCircuitPreventsThirdSubscriptionFromSendingHttp()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse().setResponseCode(503));
        server.start();
        try {
            CircuitBreaker cb = CircuitBreaker.of(
                    "reactive-inventory-test",
                    CircuitBreakerConfig.custom()
                            .slidingWindowSize(2)
                            .minimumNumberOfCalls(2)
                            .failureRateThreshold(50f)
                            .waitDurationInOpenState(
                                    Duration.ofMinutes(1))
                            .build());

            WebClient web = WebClient.create(
                    server.url("/").toString());

            Mono<String> operation = Mono.defer(() ->
                            web.get().uri("/items/P-42")
                                    .retrieve()
                                    .bodyToMono(String.class))
                    .transformDeferred(CircuitBreakerOperator.of(cb));

            // Tạo Mono chưa tự gửi network request.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(operation)
                    .expectError(WebClientResponseException
                            .ServiceUnavailable.class)
                    .verify();
            StepVerifier.create(operation)
                    .expectError(WebClientResponseException
                            .ServiceUnavailable.class)
                    .verify();
            assertEquals(2, server.getRequestCount());

            StepVerifier.create(operation)
                    .expectError(CallNotPermittedException.class)
                    .verify();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

**Tại sao phải dùng `StepVerifier.verify`?** Nó tạo subscription, khiến WebClient thực hiện HTTP call. Chỉ khởi tạo `Mono<String> operation` và assert object non-null không chứng minh request mapping. Test reactive còn cần kiểm tra retries, bulkhead permits và cancellation ngoài kịch bản đơn giản trên.

## 19. Fault-injection matrix: phép thử nào chứng minh điều gì?

| Fixture / hành vi upstream | CircuitBreaker | Bulkhead/TimeLimiter | Điều phải xác minh |
| --- | --- | --- | --- |
| 200 JSON nhanh | Ghi success | Permit được release | Đúng DTO/headers |
| 204 body rỗng | Theo contract; không tự coi là lỗi | Release | Không cố decode DTO bắt buộc nếu contract không yêu cầu |
| 404 Resource missing | Thường ignored | Release | Domain NotFound, breaker không mở |
| 401 token expired | Auth follow-up có giới hạn | Không refresh storm | 401 ≠ 403 ≠ 407 |
| 403 Forbidden | Không retry mù | Release | Phát hiện lỗi scope/config |
| 429 Retry-After | Theo policy, thường xử lý rate | RateLimiter/backoff | Không retry trước thời gian server yêu cầu |
| 503 lặp lại | OPEN sau đủ calls | Release sau lỗi | Lần sau không ra wire |
| 200 nhưng chậm > threshold | Slow-call rate tăng | Worker/permit bị giữ | Breaker có thể OPEN do slow calls |
| Pool lease timeout | Có thể lỗi local/transport | Giới hạn admission | Không vội kết luận origin hỏng |
| Connect timeout | Có thể record | Release | Có connect timeout và deadline |
| TLS certificate invalid | Không retry mù | Release | Không tắt verify, sửa trust |
| Reset sau POST commit | Failure nhìn từ caller | Release | Outcome unknown, idempotency/đối soát |
| Circuit OPEN | `CallNotPermittedException` | Thường không tới HTTP | Không tăng origin request count |
| Bulkhead full | Nếu decorator đúng, breaker không bị record | `BulkheadFullException` | Không tăng origin request count |
| Cancel reactive subscription | Theo operator semantics | Permit release | Không tiếp tục phát thêm HTTP calls |
| Slow trickle body | Có thể slow khi hoàn tất | Timeout tổng | Read timeout không luôn chặn trickle |
| HALF_OPEN 3 probes | Chỉ nhận số probes được phép | Kiểm tra resource | Transition về CLOSED/OPEN đúng |
| Fallback cache cũ | Circuit vẫn quan sát lỗi | Không che business degradation | Staleness/TTL và provenance rõ |

### 19.1. Test đo số HTTP attempts không chỉ số Java method calls

Một Feign proxy hoặc RestClient có thể retry nội bộ, gateway có thể retry và redirect/auth challenge có thể tạo follow-up. Một `CircuitBreaker.executeSupplier` không nhất thiết tương ứng **đúng một network attempt**.

Luôn đo:

1. Logical business operations.
2. Resilience4j protected invocations.
3. HTTP attempts thực tại connector/proxy.
4. Response statuses và transport failures.
5. Final business outcomes.

Đây là cách điều tra “một người dùng click một lần, downstream thấy sáu requests” mà không đổ lỗi sai cho breaker.

## 20. Những phản mẫu hay gặp

### 20.1. Tạo CircuitBreaker mới mỗi lần gọi

```java
// Sai: mỗi invocation mất lịch sử lỗi trước đó.
public InventoryItem getItem(String sku) {
    CircuitBreaker cb = CircuitBreaker.ofDefaults(
            "inventory-" + java.util.UUID.randomUUID());
    return cb.executeSupplier(() -> httpGet(sku));
}
```

CircuitBreaker cần instance được chia sẻ theo một ranh giới downstream/operation hợp lý. Dùng registry/bean scope đúng; tránh naming high-cardinality và memory growth.

### 20.2. Bật breaker mà không có HTTP timeout

Nếu mỗi call giữ connection 5 phút, breaker có thể chưa ghi duration/failure cho đến khi call kết thúc; trong khi đó tài nguyên đã cạn. Dùng connect/read/response/call timeouts và deadline tổng.

### 20.3. Coi local circuit rejection là origin 503

`CallNotPermittedException` phát sinh **trước HTTP call**. Nếu map thành `503` tại inbound API, phải ghi metric `local_circuit_open`, không tăng `origin_http_503` như thể server Inventory đã trả status.

### 20.4. Đếm HTTP 400/401/403 là upstream down

Điều này có thể làm breaker mở vì caller nhập sai hoặc cấu hình token sai. Dùng ignore/record predicates phù hợp; alert riêng cho authentication/contract failures.

### 20.5. Fallback “tồn kho = 0” để tránh lỗi

Downstream lỗi không có nghĩa hết hàng. Trả dữ liệu giả có thể làm mất giao dịch hoặc tạo quyết định sai. Dùng trạng thái `UNAVAILABLE` hoặc fail theo nghiệp vụ.

### 20.6. Retry mọi exception bên ngoài breaker

Điều này có thể retry 400, 403, TLS error, Circuit OPEN và Bulkhead full, làm quá tải hệ thống. Dùng status/cause/idempotency classifier và retry budget.

### 20.7. Đặt bulkhead bên ngoài cả chuỗi backoff dài

Nếu bulkhead permit được giữ xuyên một backoff 30 giây, concurrency hữu dụng giảm vì những tasks không thực hiện I/O vẫn giữ slot. Cân nhắc giới hạn theo **mỗi attempt** và đặt admission gate tổng riêng nếu cần.

### 20.8. Dùng `block()` trên WebFlux event-loop

Không dùng `Mono.block()` hay gọi Feign/RestClient trực tiếp từ callback event-loop. Resilience4j không sửa blocking; offload blocking hoặc dùng WebClient reactive.

### 20.9. Hiểu `timeout()` là server rollback

HTTP request POST có thể đã commit dù caller nhận TimeoutException. Cần idempotency key/đối soát, không retry mù.

### 20.10. Liveness probe phụ thuộc mọi downstream circuit

Một upstream lỗi làm breaker OPEN có thể kích hoạt restart loop ở service khỏe. Thiết kế health checks theo vai trò liveness/readiness và đo degraded state riêng.

## 21. Bài tập tình huống có lời giải định hướng

### Bài A — Hai 503 rồi 200 nhưng breaker vẫn CLOSED?

CircuitBreaker's `minimumNumberOfCalls=10`, `slidingWindowSize=20` và `failureRateThreshold=50%`. Chỉ có 3 calls, 2 lỗi 503.

**Định hướng:** Chưa đạt minimum number of calls nên dù tỷ lệ lỗi tạm tính cao, breaker thường chưa OPEN. Test threshold cần đủ số calls; chọn cấu hình theo lưu lượng, không giảm minimum đến 1 cho production chỉ để test dễ.

### Bài B — Downstream 200 chậm 6 giây, không lỗi

Breaker có `slowCallDurationThreshold=2s`, `slowCallRateThreshold=60%`. Tập 10 calls có 8 calls trả 200 nhưng mất 4 giây.

**Định hướng:** Slow-call rate là 80%, có thể mở breaker nếu đã đủ minimum calls; không cần HTTP 5xx. Nhưng breaker không cắt một call đang chạy; phải có HTTP/whole-call timeout.

### Bài C — 500 requests, bulkhead max 8

RestClient dùng semaphore bulkhead `maxConcurrentCalls=8`, `maxWaitDuration=0`, HTTP pool 50, upstream p95=1 giây.

**Định hướng:** Tối đa 8 calls được qua bulkhead đồng thời. Các calls khác có thể bị từ chối tại local boundary, không thành HTTP 429 của origin. Khi cap nhỏ, đo business impact và cân nhắc queue/admission policy; không tăng lên 500 tùy tiện.

### Bài D — Circuit mở vì người dùng nhập sai mã sản phẩm

API trả 404 cho các mã không tồn tại, CircuitBreaker cấu hình record mọi exception, sau nhiều 404 breaker OPEN.

**Định hướng:** Phân loại 404 theo domain contract, thường ignore khỏi health failure rate hoặc biểu diễn kết quả rỗng. Test 404 không khiến breaker mở. 404 do route sai cần alert contract/configuration riêng.

### Bài E — @CircuitBreaker không chạy trong Spring

Một bean gọi `this.fetch()` và `fetch()` có annotation. Test nhận 503 liên tục nhưng không có `CallNotPermittedException`.

**Định hướng:** Self-invocation bỏ qua Spring AOP proxy. Chuyển decorated method sang bean khác, hoặc dùng programmatic decorator. Test bằng HTTP mock request count.

### Bài F — BulkheadFullException làm circuit OPEN

Decorator đặt CircuitBreaker bên ngoài Bulkhead. Bulkhead full do local load, nhưng failure-rate breaker tăng.

**Định hướng:** Outer breaker có thể thấy `BulkheadFullException`. Đổi thứ tự để Bulkhead ở ngoài breaker hoặc thêm ignore predicate; xác minh metrics. Local overload không có nghĩa origin down.

### Bài G — Retry + circuit + timeout gây bốn requests

`retry(3)` nằm ngoài breaker, mỗi retry resubscribe vào WebClient Mono lạnh, origin nhận bốn GET.

**Định hướng:** `retry(3)` thường là ba retries sau initial attempt, không phải tổng ba. Đặt giới hạn attempts, retryable status allowlist, overall deadline và kiểm tra breaker metrics theo per-attempt hoặc per-operation.

### Bài H — POST đã tạo payment nhưng timeout

CircuitBreaker ghi failure. Retry tạo payment lần nữa vì key mới mỗi attempt.

**Định hướng:** Breaker chỉ biết caller không có success response. Outcome unknown. Sinh idempotency key một lần theo logical operation; server phải hỗ trợ deduplication; nếu không, tra cứu/đối soát.

### Bài I — Một breaker dùng chung Inventory và Payment

Inventory lỗi làm breaker chung OPEN, PaymentService vẫn khỏe nhưng toàn bộ payment calls bị từ chối.

**Định hướng:** Tách circuit/bulkhead theo downstream và operation/SLA thích hợp; không quá chi tiết tới mức tạo một instance cho mỗi request/user. Bảo vệ tài nguyên và metrics theo low-cardinality names.

### Bài J — TimeLimiter 2 giây nhưng Feign vẫn chiếm worker 30 giây

Adapter trả async future wrapping một blocking Feign call; Timelimiter timeout phía caller sau 2 giây, network read timeout Feign là 30 giây.

**Định hướng:** Không đảm bảo interruption kết thúc blocking I/O. Đặt Feign transport timeout phù hợp, bulkhead/queue cap, kiểm thử cancel và time budget tổng. Không tăng threads vô hạn để che worker leak.

## 22. Checklist tích hợp Resilience4j vào HTTP client

### Thiết kế boundary

- [ ] Biết Resilience4j bảo vệ downstream nào, operation nào, SLA nào.
- [ ] Dùng CircuitBreaker instance được chia sẻ qua bean/registry, không tạo per request.
- [ ] Tách circuit/bulkhead của các downstream có failure domain khác nhau.
- [ ] Chọn count-based/time-based window, minimum calls, failure/slow thresholds theo traffic.
- [ ] Có chính sách HALF_OPEN probes, thời gian OPEN và alert/operational overrides rõ.
- [ ] Không xem CircuitBreaker là rate limiter, thread pool, timeout hay cơ chế retry.

### HTTP và lỗi

- [ ] Phân loại 2xx, 401/403/404/409/412/429, 5xx và transport failures theo contract.
- [ ] Không tính mọi HTTP 4xx là lỗi sức khỏe upstream.
- [ ] Phân biệt local `CallNotPermittedException`/`BulkheadFullException` với HTTP status origin.
- [ ] Cấu hình TLS/proxy/connection pool và connect/read/response timeout ở transport thật.
- [ ] Không retry POST/PATCH outcome unknown nếu thiếu server idempotency/đối soát.
- [ ] Body stream replayable và idempotency key ổn định nếu có retry.
- [ ] Không để retry ở app/gateway/mesh nhân attempts không kiểm soát.

### Đồng bộ và reactive

- [ ] RestClient/OpenFeign/JDK blocking được bảo vệ bằng decorators hoặc Spring AOP đúng boundary.
- [ ] Không gọi blocking client trực tiếp trên Reactor Netty event-loop.
- [ ] Nếu offload blocking, dùng bounded workers/queue và HTTP pool cap.
- [ ] WebClient dùng `CircuitBreakerOperator`/`BulkheadOperator` reactive và giữ lazy subscription.
- [ ] Test cancellation, timeout và release bulkhead permits trên `onError`/`cancel`/`onComplete`.
- [ ] Chốt thứ tự breaker/bulkhead/retry/time limiter; đo per-attempt và per-operation.
- [ ] Không dùng `Mono.block()` hoặc `subscribe()` lặp để “ép” một request đi.

### Fallback, bảo mật và metrics

- [ ] Fallback đúng nghiệp vụ, không bịa tồn kho/thanh toán thành công.
- [ ] Cache fallback có TTL, provenance và scope theo tenant/principal.
- [ ] Không log bearer token, cookie, refresh token, PII hoặc raw sensitive body.
- [ ] Metrics phân biệt circuit states, local rejection, origin status, retries, pool và business outcome.
- [ ] Dùng circuit names/cardinality kiểm soát; không tạo breaker riêng cho mỗi user ID.
- [ ] Health liveness không phụ thuộc máy móc vào một upstream circuit OPEN.

### Kiểm thử

- [ ] Test 503 lặp lại mở circuit và request tiếp theo **không đến origin**.
- [ ] Test 404/401 không mở circuit chỉ vì caller error, nếu policy quy định ignore.
- [ ] Test HALF_OPEN probe thành công/thất bại/chậm và giới hạn probe.
- [ ] Test Bulkhead full, local rejection, concurrency và permit release.
- [ ] Test timeout chậm headers/body, TCP reset, proxy 407 và body streaming.
- [ ] Test retry order/thứ tự decorators, tránh giữ permit xuyên backoff.
- [ ] Test outcome unknown sau POST, deduplication và idempotency-key reuse.
- [ ] Có quan sát p95/p99, breaker metrics và downstream request count trước rollout.

**Kết luận:** Resilience4j giúp HTTP client **phát hiện upstream suy giảm và từ chối calls khi cần**, đồng thời **cô lập số cuộc gọi đồng thời** để lỗi không lan sang toàn hệ thống. Nhưng CircuitBreaker, Bulkhead, Retry và TimeLimiter có trách nhiệm riêng: breaker không thay timeout, bulkhead không thay pool, retry không bảo đảm idempotency, cancellation không rollback giao dịch server. Tích hợp đúng cần phân loại status/transport/local errors, chọn thứ tự decorators có chủ đích, phân biệt blocking với reactive, bảo vệ deadline và side effects, rồi **kiểm thử số HTTP requests thật và trạng thái circuit dưới lỗi mạng thực tế**.
