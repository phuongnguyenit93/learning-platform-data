# Dependency phục hồi và khả năng xử lý trở lại

## 1. Bài toán: dependency hoạt động lại chưa có nghĩa hệ thống đã phục hồi

Một ứng dụng đặt hàng dùng PostgreSQL lưu đơn, Kafka để phát sự kiện, Redis làm cache, và HTTP client gọi dịch vụ giá hoặc thanh toán. Khi một dependency gián đoạn, người dùng có thể thấy HTTP 503, job ngừng tiến hoặc consumer tích tụ backlog. Vài giây sau dependency mở lại kết nối; dashboard chuyển xanh. Nhưng ứng dụng có thể vẫn:

- Giữ connection pool chứa các kết nối không còn hợp lệ.
- Có circuit breaker ở trạng thái OPEN và chưa cho request thử nghiệm đi qua.
- Đánh dấu một message đã xử lý dù database transaction chưa commit.
- Bỏ lỡ event trong thời gian consumer dừng hoặc để backlog tồn tại không giảm.
- Trả dữ liệu cache cũ, trả fallback thành công giả hoặc giữ Saga ở trạng thái đang bù.
- Gửi lại một HTTP POST không có idempotency key và tạo hai side effects.
- Chỉ tiếp tục chạy sau khi restart application, trái với yêu cầu tự phục hồi.

Vì thế, **dependency recovery** là việc tài nguyên ngoài có thể phục vụ trở lại, còn **application recovery** là việc ứng dụng thực sự khôi phục khả năng xử lý đúng trên những đường đi mà nghiệp vụ cần. Hai việc có liên hệ nhưng không tương đương.

Trong chương **Lỗi và khả năng phục hồi**, thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học thực hành tư duy này qua **JUnit 5, Spring TestContext, Spring Boot, Testcontainers, WireMock, fixture, transaction và cô lập dữ liệu** để xây bộ kiểm thử ổn định trong CI.

**Nguyên tắc:** một test recovery phải chứng minh cả **trước lỗi → trong lỗi → sau khi dependency phục hồi → ứng dụng xử lý lại thành công**, đồng thời kiểm tra các yêu cầu về dữ liệu, retry, idempotency và backlog. Chỉ assert dependency trả HTTP 200 hoặc `SELECT 1` là chưa đủ.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt khởi tạo dependency thất bại, gián đoạn sau khi đang chạy và phục hồi sau lỗi.
2. Mô tả recovery contract theo chức năng nghiệp vụ, không chỉ theo trạng thái health check.
3. Kiểm chứng timeout, retry có giới hạn, backoff, circuit breaker, half-open và bulkhead.
4. Phát hiện kết nối cũ bị hỏng, session stale, transaction rollback và pool không hồi phục.
5. Kiểm tra HTTP dependency phục hồi bằng client thật và WireMock trên port động.
6. Kiểm tra PostgreSQL reconnect và business write sau sự cố có kiểm soát.
7. Kiểm tra Kafka consumer xử lý tiếp backlog, commit offset đúng và không nhân đôi side effect.
8. Thiết kế negative tests cho unknown outcome, duplicate request và quá trình khôi phục chưa hoàn tất.
9. Dùng fault injection, readiness barrier, Awaitility và resource isolation để giảm flaky tests.
10. Thu thập bằng chứng từ API, DB, broker, dependency journal và metrics thay vì chỉ từ log.

## 2. Năm mốc phục hồi cần quan sát độc lập

```mermaid
flowchart TD
    A["Dependency đang hoạt động"] --> B["Dependency bị gián đoạn"]
    B --> C["Ứng dụng phát hiện lỗi\nvà giới hạn tác động"]
    C --> D["Dependency trả lời trở lại"]
    D --> E["Client/pool/breaker/listener\ncho phép thử xử lý lại"]
    E --> F["Request hoặc event mới\nđược xử lý thành công"]
    F --> G["Dữ liệu đúng, không nhân đôi\nbacklog hội tụ"]
```

| Mốc | Bằng chứng | Chưa chứng minh |
|---|---|---|
| 1. Dependency gặp sự cố | WireMock trả 503; network bị cắt; DB query fail | Ứng dụng đã phát hiện lỗi |
| 2. Ứng dụng phản ứng | HTTP 503/504; retry/backoff; breaker OPEN; job RETRY_PENDING | Dependency đã trở lại |
| 3. Dependency trở lại | Stub trả 200; DB kết nối được; broker nhận lệnh | Ứng dụng sử dụng lại được |
| 4. Processing được thử lại | Request đi qua client/pool; consumer poll trở lại | Mutation đã commit |
| 5. Nghiệp vụ hội tụ | DB readback, outbox/event, offset, đúng kết quả và không duplicate | Mọi topology khác đều đã được kiểm thử |

Một test đầy đủ nên chọn **completion boundary** cụ thể. Với GET giá, đủ có thể là HTTP 200 và JSON hợp lệ sau khi provider trở lại. Với đặt hàng, cần thêm row PostgreSQL commit, idempotency và event/outbox. Với Kafka, cần chứng minh event được tiêu thụ/DB effect xuất hiện và group offset tiến theo policy.

### Recovery deadline khác timeout của một request

- **Connect timeout:** thời gian chờ thiết lập kết nối tới dependency.
- **Read/response timeout:** thời gian chờ phản hồi sau khi kết nối/đã gửi request.
- **Retry backoff:** thời gian giữa các lần thử.
- **Circuit breaker wait duration:** thời gian OPEN trước khi có thể sang HALF_OPEN hoặc cho phép probe.
- **Recovery objective:** thời gian tối đa chấp nhận từ lúc dependency trở lại đến khi use case xử lý thành công.
- **Backlog drain objective:** thời gian để các công việc đã chờ được xử lý hết hoặc xuống ngưỡng cho phép.

Không cộng tùy tiện các timeout để thay cho assertion; hãy định nghĩa deadline có ý nghĩa từ contract/SLO và đo bằng đồng hồ đơn điệu khi phù hợp.

## 3. Phân loại sự cố: lúc startup, khi đang chạy và lúc phục hồi

| Nhóm | Ví dụ | Mục tiêu kiểm thử |
|---|---|---|
| Startup unavailable | PostgreSQL chưa nhận kết nối khi Spring Boot tạo datasource | App fail-fast hoặc chờ theo startup policy; không nhầm với runtime resilience |
| Runtime hard outage | Container bị dừng, proxy chặn TCP | Timeout hữu hạn, không treo request thread vô hạn |
| Runtime soft outage | HTTP 503, 429, gRPC UNAVAILABLE | Mapping lỗi đúng, retry theo chính sách |
| Flapping | 200 → 503 → 200 → 503 liên tiếp | Không retry storm, breaker/health không dao động nguy hiểm |
| Partial degradation | Chỉ GET hoạt động, POST fail; một partition broker chậm | Từng capability được đánh giá riêng |
| Latency spike | Provider trả sau timeout client | Không nhân đôi request mutate khi outcome chưa rõ |
| Stale connection | DB/socket đóng trong khi pool còn tưởng sống | Pool tạo kết nối mới và xử lý thành công sau khôi phục |
| Authentication/secret rotation | Provider đổi credential/cert | Phục hồi sau cập nhật hợp lệ, không leak secret |
| Schema/contract change | Provider trả payload mới không tương thích | Không coi HTTP 200 là xử lý thành công |
| Recovery under backlog | Hàng nghìn events tích tụ | Consumer xử lý tiếp và backlog giảm mà không mất dữ liệu |

**Sự cố thật** cần được đưa vào **sau khi system đã ready** nếu muốn kiểm tra runtime recovery. Cho dependency chưa start ngay từ đầu sẽ kiểm tra initialization behavior; test đó không chứng minh pool/breaker/consumer có thể hồi phục sau khi từng hoạt động thành công.

## 4. Xây recovery contract theo từng capability

Trước khi viết test, định nghĩa rõ:

| Câu hỏi | Ví dụ trả lời với Order API |
|---|---|
| Dependency nào có thể ngừng? | Pricing HTTP API, PostgreSQL, Kafka, Redis |
| Chức năng nào bắt buộc phụ thuộc? | POST order phải commit DB; GET catalog có thể dùng cache |
| Trong outage trả gì? | 503 có mã `PRICING_UNAVAILABLE`, không tạo order |
| Có fallback không? | GET catalog được dùng stale cache tối đa 60 giây theo policy |
| Khi dependency trở lại? | Request hợp lệ mới đi qua trong 10 giây; không cần restart |
| Dữ liệu cũ đang pending xử lý sao? | Outbox/Kafka được drain, không skip offset |
| Có yêu cầu idempotency không? | RequestId giữ cố định giữa retries, một order duy nhất |
| Nếu outcome không rõ? | Tra cứu trạng thái theo requestId trước khi gửi lại thao tác |
| Recovery được xác nhận ở đâu? | HTTP, PostgreSQL readback, event journal, group offsets |
| Ai nhận alert khi không hồi phục? | Thông tin incident/metric rõ, không false green |

Không áp một recovery contract duy nhất cho mọi endpoint. Một GET có thể retry an toàn; một POST thu tiền hoặc đặt vé cần idempotency/reconciliation. Một cache outage có thể cho degraded mode, nhưng database outage khiến mutation không thể hoàn thành.

## 5. Timeout là ranh giới đầu tiên của resilience

Nếu HTTP client không có timeout hợp lý, request tới dependency treo có thể giữ thread/connection quá lâu và làm cạn server resources. Với JDBC, connection acquisition timeout và query timeout có vai trò khác nhau; với Kafka, poll/heartbeat/request timeout có semantics riêng.

### Ví dụ cấu hình HTTP client

Với Spring Boot 3.x và Spring Framework 6.x, có thể cấu hình `RestClient` bằng `ClientHttpRequestFactory` hỗ trợ timeout phù hợp:

```java
@Configuration(proxyBeanMethods = false)
class PricingClientConfiguration {

    @Bean
    RestClient pricingRestClient(
            RestClient.Builder builder,
            @Value("${pricing.base-url}") String baseUrl) {

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2));
        factory.setReadTimeout(Duration.ofSeconds(3));

        return builder
            .requestFactory(factory)
            .baseUrl(baseUrl)
            .build();
    }
}
```

**Phiên bản/API:** signature các timeout setters và request factory có thể thay đổi giữa Spring Framework versions. Khi áp dụng, kiểm tra đúng version, HTTP client implementation, proxy và khả năng timeout thực. Cấu hình connect timeout không thay toàn bộ read timeout. Một timeout request cũng không đảm bảo provider chưa xử lý request.

### Cần kiểm tra điều gì?

- Trong outage, response lỗi xuất hiện trong deadline hữu hạn.
- Không bị block mọi thread vì quá nhiều requests đang chờ.
- Không rò connection hoặc giữ task vô hạn sau timeout.
- Khi provider trở lại, cùng application/client bean xử lý request mới thành công.
- Timeout được chuyển thành lỗi thuộc contract, không lộ stack trace hoặc internal hostnames.

## 6. Retry có giới hạn: phục hồi thay vì khuếch đại outage

Retry giúp vượt lỗi tạm thời, nhưng có thể khuếch đại tải lên dependency vừa phục hồi.

| Chính sách | Ý nghĩa | Cần test |
|---|---|---|
| Max attempts | Không thử vô hạn | Số lần gọi nằm trong giới hạn |
| Exponential backoff | Tăng khoảng cách giữa retries | Không tạo burst đồng loạt |
| Jitter | Phân tán thời điểm retry giữa clients | Hạn chế thundering herd |
| Retryable status | Ví dụ 503 hoặc 429 theo contract | Không retry mọi 4xx |
| Overall deadline | Giới hạn toàn thao tác | Không vượt SLO dù mỗi request có timeout |
| Retry budget | Giới hạn tổng retry dưới tải lớn | Không chiếm hết connections |
| Idempotency policy | Giữ key ổn định cho mutation | Không tạo hai effects |
| Retry-After | Tôn trọng chỉ dẫn server nếu policy có | Không gọi quá sớm một cách vô nghĩa |

### Mẫu retry sai

```java
while (true) {
    try {
        return provider.submitPayment(request);
    } catch (Exception e) {
        // Lặp ngay, không deadline và không idempotency.
    }
}
```

Các vấn đề: loop vô hạn, nuốt cancellation, retry cả business decline, tăng tải và có thể thu tiền nhiều lần.

### Mẫu tư duy đúng

```text
1. Classify failure: transient / permanent / outcome unknown.
2. Check action idempotency and remaining budget.
3. Wait using bounded backoff + jitter.
4. Retry with the same operation key when allowed.
5. If budget exhausted: expose retry-pending/failure state.
6. Upon recovery: reconcile and complete from durable state.
```

**Không dùng `Thread.sleep` cố định làm chiến lược test readiness.** Trong test, quan sát số attempts và trạng thái cuối bằng deadline; với retry scheduler có thể inject test clock để rút ngắn thời gian mà không thay semantics production.

## 7. Timeout sau POST: dependency đã phục hồi nhưng kết quả vẫn chưa rõ

Giả sử payment provider đã nhận `POST /authorize`, tạo authorization, nhưng response bị mất. Client timeout; sau đó provider hoạt động trở lại.

Hai cách xử lý khác nhau:

| Hành vi | Rủi ro |
|---|---|
| Gửi lại POST với idempotency key mới | Có thể tạo hai authorization |
| Tra cứu theo operationId hoặc retry cùng idempotency key | Có thể nhận lại kết quả đã thực hiện, tránh effect thứ hai |

Ví dụ contract:

```http
POST /authorizations HTTP/1.1
Idempotency-Key: order-42:authorize:v1
Content-Type: application/json

{"orderId":"order-42","amount":125000}
```

Nếu timeout, đánh dấu `OUTCOME_UNKNOWN`. Khi upstream phục hồi:

1. Query transaction/authorization theo idempotency key hoặc external reference nếu API hỗ trợ.
2. Nếu provider xác nhận đã tạo, ghi lại reference, không tạo mới.
3. Nếu chắc chắn chưa thực hiện, retry bằng **cùng key và payload** theo provider contract.
4. Nếu chưa thể xác định, giữ trạng thái cần reconciliation/manual review.
5. Kiểm tra DB audit/outbox và downstream event không tạo double effects.

**Lưu ý:** idempotency không có sẵn ở mọi provider. Fake server trong test phải mô phỏng semantics của provider thật, không giả sử chỉ cần gửi header là provider tự chống trùng.

## 8. Circuit breaker: CLOSED, OPEN và HALF_OPEN

Circuit breaker dùng thông tin lỗi gần đây để từ chối một số requests nhanh thay vì tiếp tục gây tải lên dependency không khỏe.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed / test calls permitted
    HALF_OPEN --> CLOSED: permitted calls successful
    HALF_OPEN --> OPEN: permitted calls fail
```

| State | Ý nghĩa | Mục tiêu kiểm thử |
|---|---|---|
| CLOSED | Calls được phép; breaker đo outcome | Lỗi được ghi đúng, threshold hoạt động |
| OPEN | Calls bị từ chối nhanh | Không gọi upstream cho các requests bị chặn |
| HALF_OPEN | Cho phép số calls thử nghiệm hữu hạn | Recovery probe thực sự đi tới upstream |
| CLOSED sau recovery | Cho phép lưu lượng bình thường | Request mới thành công, metrics/state đúng |

### 8.1. Tránh “dependency xanh nhưng request vẫn fail”

Nếu provider vừa trở lại, breaker vẫn OPEN theo cấu hình. Test không nên kết luận “recovery đã xong” chỉ vì provider trả 200 khi gọi trực tiếp. Cần đợi đúng cơ chế transition và **gửi call qua application adapter**, sau đó kiểm tra breaker đóng khi đạt ngưỡng probe thành công.

### 8.2. Cấu hình Resilience4j minh họa

```yaml
resilience4j:
  circuitbreaker:
    instances:
      pricing:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 8
        minimumNumberOfCalls: 4
        failureRateThreshold: 50
        waitDurationInOpenState: 3s
        permittedNumberOfCallsInHalfOpenState: 2
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

Cấu hình chỉ có tác dụng khi project tích hợp đúng Resilience4j Spring Boot starter/dependencies, code annotation/decorator và registry. Không giả định Spring Boot tự dùng breaker chỉ từ các YAML keys.

### 8.3. Test chuyển trạng thái

```text
Given: breaker CLOSED, real adapter calls provider fake over HTTP.
When: fail enough calls under configured threshold/window.
Then: breaker OPEN, rejected calls do not hit provider.

When: provider switches to healthy response.
And: open-state wait/transition policy permits probe.
Then: HALF_OPEN calls reach provider, succeed.
And: breaker becomes CLOSED after required successful probes.
And: later business requests succeed without restarting application.
```

Nếu test dùng API test-only `transitionToHalfOpenState()` để tránh chờ thời gian, nó chỉ chứng minh xử lý tại HALF_OPEN, **không** chứng minh chính sách tự chuyển sau wait duration. Giữ ít nhất một test xác minh transition thực tế nếu đó là yêu cầu hệ thống.

### 8.4. State shared giữa tests

Một registry breaker singleton có state/metrics tích lũy. Nếu các tests chạy song song cùng context, test khác có thể làm breaker OPEN ngoài ý muốn. Cần isolation theo test class/instance/name hoặc reset bằng API được hỗ trợ, với scope rõ. Không gọi `@DirtiesContext` tràn lan nếu có cách reset ít tốn hơn.

## 9. Bulkhead, rate limiting và fallback trong giai đoạn phục hồi

Khi provider chỉ vừa hoạt động lại, hàng nghìn clients có thể gửi lại đồng thời. Nếu không giới hạn concurrency, recovery có thể trở thành outage mới.

### Bulkhead

Giới hạn số concurrent calls đến dependency để nó không chiếm hết server threads hoặc DB connections. Test:

- Khi upstream chậm, số active calls không vượt ngưỡng.
- Calls vượt ngưỡng nhận rejection/degraded response nhanh.
- Sau recovery, slots được giải phóng và request mới chạy được.
- Lỗi không để semaphore/permit bị rò.

### Rate limiter

Giới hạn số calls theo thời gian để tránh retry storm. Test không dựa vào đúng thứ tự scheduling từng millisecond; assert trên cửa sổ đo phù hợp.

### Fallback

Fallback có thể giúp GET giá hiển thị cached price, nhưng có thể nguy hiểm nếu POST thu tiền trả `200 OK` dù payment chưa được xử lý.

**Phân biệt hai kết quả:**

- **Degraded success:** trả fallback theo contract, ghi rõ `source=cache` hoặc `stale=true`.
- **Dependency restored:** request qua dependency thật và dữ liệu cập nhật được xử lý thành công.

Test recovery phải xác minh nguồn kết quả, không chỉ assert HTTP 200. Nếu lỗi vẫn còn mà fallback luôn trả 200, metrics/health nên tiếp tục phản ánh dependency degradation.

## 10. Connection pool và stale resources sau outage

Ứng dụng Java thường giữ pools hoặc long-lived clients:

- HikariCP pool cho PostgreSQL.
- HTTP keep-alive connection pool cho RestClient/WebClient.
- Kafka producer/consumer connections và group membership.
- Redis connection pool.
- gRPC channel / HTTP/2 multiplexed connections.

Khi mạng mất, các resources này có thể trở nên stale. Dependency phục hồi không làm mọi socket cũ tự sống lại.

### DB HikariCP

Một connection đang dùng bị cắt giữa transaction không nên được trả lại như transaction đã commit. HikariCP có thể phát hiện/loại connection hỏng và tạo connection mới, nhưng behavior phụ thuộc driver, validation, timeouts và server state.

Cần kiểm thử:

1. Kết nối DB bình thường, ghi baseline.
2. Gây outage **sau khi context đã ready**.
3. Một transaction đang chạy thất bại/rollback hoặc outcome unknown theo ranh giới commit.
4. DB/network được khôi phục.
5. Lấy connection mới từ pool và chạy `SELECT 1`.
6. Thực hiện business write mới, query committed row.
7. Xác nhận không có duplicate/partial rows từ attempt thất bại.
8. Không cần restart Spring ApplicationContext nếu recovery contract yêu cầu tự phục hồi.

Không chỉ assert `HikariPool.getActiveConnections() == 0`. Đó là metric nội bộ, không chứng minh hệ thống có thể query/commit dữ liệu.

### HTTP keep-alive

Connection cũ có thể fail ở request đầu sau idle/outage; pool phải loại socket lỗi và thiết lập kết nối mới. Test nên kiểm tra phục hồi **trong retry budget**, không ép mọi client implementation phải thành công ngay lần đầu nếu contract không yêu cầu.

### DNS và IP rotation

Một số dependency phục hồi ở IP mới, còn client cache DNS hoặc giữ connection cũ. Nếu hệ thống hỗ trợ failover/DNS rotation, cần test riêng resolver TTL, proxy endpoints và client reconnection. Một WireMock server cố định trên cùng localhost port **không chứng minh** failover DNS/IP.

## 11. HTTP dependency phục hồi: kiến trúc ứng dụng minh họa

Ví dụ endpoint `GET /api/prices/{sku}` cần gọi Pricing HTTP service. Khi upstream trả 503, controller trả HTTP 503; khi upstream khôi phục, **cùng RestClient bean** có thể gọi thành công, không cần restart context.

### 11.1. RestClient bean với URL cấu hình động

```java
@Configuration(proxyBeanMethods = false)
class PricingClientConfig {

    @Bean
    RestClient pricingRestClient(
            RestClient.Builder builder,
            @Value("${pricing.base-url}") String baseUrl) {

        return builder.baseUrl(baseUrl).build();
    }
}
```

Trong production, cấu hình timeout và pool như mục trước; ví dụ ngắn để tập trung vào **khả năng recovery khi upstream chuyển từ lỗi sang thành công**.

### 11.2. Service và HTTP controller thật

```java
public record PriceResponse(
    String sku, BigDecimal unitPrice) {}

@Service
class PricingGateway {
    private final RestClient client;

    PricingGateway(RestClient pricingRestClient) {
        this.client = pricingRestClient;
    }

    PriceResponse getPrice(String sku) {
        return client.get()
            .uri("/prices/{sku}", sku)
            .retrieve()
            .body(PriceResponse.class);
    }
}

@RestController
class PricingController {
    private final PricingGateway gateway;

    PricingController(PricingGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/api/prices/{sku}")
    PriceResponse getPrice(@PathVariable String sku) {
        return gateway.getPrice(sku);
    }
}

@RestControllerAdvice
class PricingFailureAdvice {
    @ExceptionHandler(RestClientException.class)
    ResponseEntity<Map<String, String>> upstreamUnavailable(
            RestClientException error) {
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(Map.of("code", "PRICING_UNAVAILABLE"));
    }
}
```

Cần imports Spring Web, `java.math.BigDecimal`, `java.util.Map`, stereotype annotations, `@Value` và DTO package phù hợp. Error mapping ở đây chỉ để mô phỏng contract, không phải production exception taxonomy hoàn chỉnh. Một `404` từ Pricing provider có thể là mã nghiệp vụ `PRICE_NOT_FOUND`, không nhất thiết chuyển thành 503; policy thực phải phân loại status.

### 11.3. Tại sao test không mock PricingGateway?

Nếu `@MockitoBean PricingGateway` trả dữ liệu, test chỉ chứng minh controller mapping. Nó không mở socket, không kiểm tra RestClient giữ base URL, không tạo 503 network response và không có ranh giới phục hồi. Để kiểm tra HTTP dependency recovery, giữ **adapter thật** và dùng **server giả lập thật có port** như WireMock.

## 12. JUnit: outage → restore → request thành công trên cùng context

Test dưới đây chạy Spring Boot embedded HTTP server và WireMock trên cổng động. WireMock có thể chuyển response 503 sang 200 trong cùng test mà không restart application.

```java
import java.time.Duration;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PricingDependencyRecoveryIT {

    static final WireMockServer provider =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        provider.start();
    }

    @DynamicPropertySource
    static void dependency(DynamicPropertyRegistry properties) {
        properties.add(
            "pricing.base-url", provider::baseUrl
        );
    }

    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetStub() {
        provider.resetAll();
    }

    @AfterAll
    static void stopStub() {
        provider.stop();
    }

    @Test
    void providerRecovers_sameAppProcessesNextRequest()
            throws Exception {

        provider.stubFor(get(urlEqualTo("/prices/SKU-42"))
            .willReturn(aResponse().withStatus(503)));

        ResponseEntity<String> duringOutage =
            http.getForEntity(
                "/api/prices/SKU-42", String.class
            );

        assertThat(duringOutage.getStatusCode())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);

        // Không restart Spring ApplicationContext.
        // Chỉ thay hành vi của chính dependency.
        provider.resetAll();
        provider.stubFor(get(urlEqualTo("/prices/SKU-42"))
            .willReturn(okJson("""
                {"sku":"SKU-42","unitPrice":125000}
                """)));

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                ResponseEntity<PriceResponse> recovered =
                    http.getForEntity(
                        "/api/prices/SKU-42",
                        PriceResponse.class
                    );

                assertThat(recovered.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
                assertThat(recovered.getBody())
                    .isNotNull();
                assertThat(recovered.getBody().sku())
                    .isEqualTo("SKU-42");
                assertThat(recovered.getBody().unitPrice())
                    .isEqualByComparingTo("125000");
            });

        assertThat(
            provider.findAll(getRequestedFor(
                urlEqualTo("/prices/SKU-42")
            ))
        ).isNotEmpty();
    }
}
```

### 12.1. Bằng chứng test cung cấp

- Spring Boot khởi động một lần với embedded server thật.
- `TestRestTemplate` gửi HTTP request thật tới ứng dụng.
- PricingGateway dùng RestClient thật gọi WireMock qua TCP.
- Trong outage ứng dụng trả error theo contract.
- Sau khi WireMock trả 200, **chính Spring context đang hoạt động** xử lý request mới và parse JSON hợp lệ.
- Không reset application bean giữa hai pha; chỉ reset dependency stub.
- Awaitility có deadline hữu hạn, không cần sleep cố định.
- WireMock request journal chứng minh traffic tới upstream fake thực.

### 12.2. Test chưa chứng minh

- Connection pool tái kết nối sau TCP reset: stub HTTP 503 không cắt socket.
- Circuit breaker half-open nếu example app chưa bật breaker.
- Retry POST có side effect, deduplication hoặc database commit.
- Kafka consumer backlog drain.
- DNS failover, TLS, ingress hoặc topology nhiều nodes.

Test phải có tên/scope trung thực. Một HTTP 503→200 integration test là khởi đầu tốt, nhưng không nên đặt tên `allDependenciesResilientIT`.

### 12.3. Lifecycle context và WireMock

Static WireMock khởi động trước khi `@DynamicPropertySource` được resolve. Ví dụ dùng `@DirtiesContext(AFTER_CLASS)` để tránh Spring TestContext cache giữ client trỏ tới server đã dừng khi class sau tái sử dụng context. Với suite lớn, có thể dùng extension/lifecycle management tương ứng thay vì tạo quá nhiều contexts; hãy chọn một mô hình và kiểm tra nó không giữ ports đã đóng.

## 13. Mô phỏng network timeout, reset và flapping khác HTTP 503

HTTP 503 là **ứng dụng provider trả lời có chủ đích**. Nó không mô phỏng đầy đủ các sự cố dưới tầng HTTP:

| Fault | Cơ chế minh họa | Điều cần phân biệt |
|---|---|---|
| HTTP 503 | WireMock `withStatus(503)` | Server vẫn reachable |
| HTTP 429 | WireMock + `Retry-After` | Rate limiting, retry policy |
| Slow response | WireMock `withFixedDelay(...)` | Client read timeout, thread usage |
| Connection reset | Fault injection TCP/proxy hoặc WireMock fault | Stale socket, retry transport |
| Connection refused | Không có listener trên endpoint | Connect timeout/refused |
| Packet loss/latency | Toxiproxy/toxic proxy | Network instability, backoff |
| Flapping | Chuyển fault on/off theo barrier | Breaker/queue recovery stability |
| DNS switch | Thay backend/resolver có kiểm soát | Cached DNS/client pooling |

### Timeout test cần cấu hình thật

Nếu client read timeout là 500ms, provider delay 2s mới tạo được test timeout có ý nghĩa. Cần xác nhận **effective client request factory** có timeout đó; không tự cho rằng `WebClient`, `RestClient` và underlying HTTP client áp dụng cùng một property.

### Toxiproxy/Testcontainers

Có thể đặt một TCP proxy giữa ứng dụng và DB/broker; khi gây fault, giữ DB process chạy nhưng làm network không khả dụng. Điều này kiểm tra **runtime reconnection** sát thực hơn việc start/stop cả database container.

```mermaid
flowchart LR
    A["Spring application"] --> T["Toxiproxy\nfault on/off"]
    T --> D[("PostgreSQL / Kafka")]
    X["JUnit test control"] -->|"enable/disable toxic"| T
```

Cấu hình proxy host/port, advertised Kafka listeners và Testcontainers network phụ thuộc version và kiến trúc. Không hard-code `localhost` ở bên trong container; dùng mapped port và host phù hợp. Với Kafka nhiều broker, cần hiểu advertised listeners và cách clients kết nối từng broker; proxy bootstrap server **không tự bảo đảm** mọi broker connections đi qua proxy.

## 14. PostgreSQL phục hồi: kết nối lại và commit được dữ liệu mới

Một database trở lại ở mức TCP chưa đủ. Test phải thực hiện một **transaction nghiệp vụ mới** và đọc lại kết quả đã commit.

### 14.1. Test outline

```text
Given:
  Spring Boot context, HikariCP, PostgreSQL Testcontainers ready.
  Flyway/Liquibase migrations finished.
  Baseline order A already committed.

When:
  Network proxy blocks DB connections after app started.
  POST /api/orders with requestId=R1 is attempted.

Then:
  Request fails within bounded deadline.
  No partial transaction is visible.
  If commit outcome is unknown, query by R1 on recovery.

When:
  Restore proxy connectivity.
  POST /api/orders with requestId=R2.

Then:
  HTTP success according to contract.
  JDBC from a separate connection sees one committed R2 row.
  R1 is absent or present exactly once according to commit boundary.
  ApplicationContext was not restarted.
```

### 14.2. Vì sao cần cả `SELECT 1` và business write?

`SELECT 1` cho biết pool lấy được connection và DB có thể trả query, nhưng không chứng minh:

- Transaction manager mở/commit được transaction.
- Repository/ORM đang dùng datasource đúng.
- Migrations và constraints hợp lệ.
- Write path không giữ EntityManager/session stale.
- Application có thể ghi outbox cùng business row.

Nếu test mục tiêu là **xử lý đơn trở lại**, phải đi qua HTTP/service/repository thật, query DB theo `requestId` và kiểm tra outbox nếu workflow cần.

### 14.3. Boundary commit không rõ

Nếu client mất kết nối đúng lúc `COMMIT`, có thể không biết DB đã commit hay chưa. Không mặc định retry `INSERT` với ID mới. Với order creation, dùng unique `request_id` hoặc idempotency record và query lại sau recovery:

```sql
SELECT order_id, status
FROM orders
WHERE request_id = ?;
```

Nếu row tồn tại, trả kết quả đã commit theo contract. Nếu không tồn tại và DB chắc chắn đã ổn định, mới retry với cùng operation identity. **Không khẳng định** một query duy nhất luôn giải quyết mọi unknown outcome trong hệ thống replicated/eventually consistent; cần biết source of truth và replication lag.

### 14.4. JDBC transaction trong JUnit

`@Transactional` trên test method không tự rollback transaction do HTTP server thread hoặc Kafka listener thực hiện. Với `RANDOM_PORT`, seed fixture phải commit trước khi server đọc; cleanup cần theo requestId/schema/ephemeral container, không chỉ dựa vào test rollback.

## 15. Kafka phục hồi: consumer chạy lại và xử lý hết message đang chờ

Kafka có hai khía cạnh khác nhau:

1. Producer có thể publish lại sau broker outage.
2. Consumer group có thể đọc lại, xử lý đúng và commit offsets sau dependency recovery.

### 15.1. Consumer recovery sequence

```mermaid
sequenceDiagram
    participant P as Event Producer
    participant K as Kafka Broker
    participant C as Spring Kafka Consumer
    participant D as PostgreSQL
    P->>K: Publish E1
    K-->>P: Producer ACK
    K->>C: Deliver E1
    C->>D: Apply E1 + inbox in transaction
    D-->>C: COMMIT
    C->>K: Commit next offset
    Note over K,C: Kafka/network becomes unavailable
    P--xK: Publish E2 fails / retry-pending
    Note over K,C: Connectivity restored
    P->>K: Retry E2 with stable eventId
    K-->>P: Producer ACK
    K->>C: Deliver E2 / possible duplicate
    C->>D: Idempotent apply + inbox
    D-->>C: COMMIT
    C->>K: Commit next offset
```

### 15.2. Điều cần xác minh sau outage

- Kafka broker/coordinator kết nối trở lại và listener container hoạt động.
- Consumer đã nhận assignment sau rebalance, không chỉ `container.isRunning() == true`.
- Records pending/replayed được tiêu thụ theo group/topic/partition hợp lệ.
- Business effect được commit đúng một lần theo `eventId`.
- Committed group offset tiến sau business processing, không vượt record chưa xử lý.
- Backlog giảm theo mục tiêu (có thể cần chờ consumer catch up).
- Không có DLT messages bất ngờ hoặc failures bị swallow.
- Nếu DLT policy được kích hoạt, test xác nhận recovery isolation thay vì gọi là business success.

### 15.3. Offset commit không phải business completion

Kafka group committed offset biểu thị vị trí đọc tiếp. Nếu listener commit offset trước khi DB transaction hoàn tất, broker có thể báo lag 0 nhưng business projection thiếu dữ liệu. Ngược lại, DB commit xong nhưng offset chưa commit, record có thể được giao lại. Vì vậy inbox/idempotency là cần thiết cho at-least-once effects.

### 15.4. `auto.offset.reset` không phải recovery strategy

Một group có committed offsets hợp lệ sẽ tiếp tục từ vị trí đó khi reconnect. Đổi `auto.offset.reset=earliest` không tự phát lại mọi record đã commit. Để kiểm tra replay, cần chủ động tạo group mới/seek/reset offsets với tác động được hiểu rõ trong môi trường test, và không làm ảnh hưởng group production.

## 16. Kafka Testcontainers: khung kiểm chứng liveness và progress

```java
@Testcontainers
@SpringBootTest
class KafkaRecoveryIT {

    // Khởi tạo KafkaContainer phù hợp Testcontainers version:
    // static KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // Inject KafkaTemplate, JdbcTemplate, listener registry.
    // 1. Ensure partition assignment.
    // 2. Send E1, await committed DB projection.
    // 3. Inject network interruption after E1.
    // 4. Validate bounded failure/retry state.
    // 5. Remove interruption.
    // 6. Send or replay E2 with stable eventId.
    // 7. Await projection and group committed offset.
    // 8. Assert E2 effect one time, backlog converges.
}
```

Đây là **khung kiến trúc**, không phải test đầy đủ có Kafka thật vì container/broker property đang được comment. Phải bật KafkaContainer, tạo topic/group, cấu hình serializers, migration và error handler trước khi chạy. Module/package KafkaContainer thay đổi theo Testcontainers version; không copy class cũ thiếu dependency.

### Probe bằng AdminClient khi cần chứng minh offset

Có thể dùng `AdminClient.listConsumerGroupOffsets(groupId)` và đọc `OffsetAndMetadata` cho topic-partition; assert committed position đi **qua** offset của event vừa xử lý. Kết hợp DB readback để tránh false green do consumer auto-commit/handler swallowing errors.

Đừng dùng message count tuyệt đối của topic chung cho song song tests. Dùng `eventId` riêng và group/topic namespace test.

## 17. Redis/cache phục hồi: trả giá trị mới chứ không chỉ mở TCP

Redis outage có thể dẫn tới fallback memory hoặc cache miss. Khi Redis quay lại, một client có thể reconnect thành công nhưng:

- Đọc stale value.
- Cache stampede khi nhiều requests cùng miss.
- Dùng cache write-behind chưa flush.
- Không invalidate sau DB transaction.
- Đẩy lỗi Redis thành HTTP 500 cho endpoint lẽ ra được phép degraded.

### Các case nên có

| Case | Trong outage | Sau recovery |
|---|---|---|
| Cache-aside, DB source of truth | DB query tiếp tục nếu policy cho phép | Cache được refresh theo TTL/invalidation |
| Cache-only session | Session có thể inaccessible; auth fail closed | Session được tải lại nếu còn TTL, không tạo quyền sai |
| Redis rate limiter | Policy fail-open/fail-closed đã định nghĩa | Rate limiting hoạt động trở lại, counter scope đúng |
| Redis distributed lock | Không cấp lock sai khi store mất | Fencing/lease semantics, không hai workers giữ cùng quyền |
| Write-behind cache | Queue pending được lưu bền nếu yêu cầu | Flush/reconciliation không mất/nhân đôi writes |

**Cảnh báo:** Spring Session Redis chứa session authentication khác cache dữ liệu catalog. Không áp chính sách “nếu Redis hỏng thì cứ cho qua” cho authentication nếu điều đó cấp quyền sai. Fail-open/fail-closed phải được xác định theo domain/security requirement.

## 18. Health, readiness và liveness: phục hồi của component nào?

Spring Boot Actuator có thể cung cấp health indicators và Kubernetes probes. Nhưng:

- **Liveness** hỏi process có đang sống/có thể tiếp tục tiến không. Không nên phụ thuộc mọi external service đến mức DB outage làm cluster restart tất cả pods trong vòng lặp.
- **Readiness** hỏi instance có nên nhận traffic cho những capabilities được định nghĩa không; có thể tính dependency critical theo configuration.
- **Dependency health** hỏi tài nguyên riêng có trả lời không.
- **Business readiness** hỏi use case (HTTP/DB/Kafka processing) đã có thể xử lý đúng chưa.

### Ví dụ kết quả khác nhau

| Điều kiện | Liveness | Readiness | Business test |
|---|---|---|---|
| PostgreSQL down, API chỉ dùng DB | UP có thể hợp lý | DOWN/OUT_OF_SERVICE nếu DB critical | POST order fail bounded |
| Pricing down, catalog có cache fallback | UP | Có thể UP hoặc DEGRADED theo policy | GET trả stale marker; POST payment bị chặn |
| Kafka consumer paused trong khi API còn hoạt động | UP | Có thể UP theo HTTP-only readiness | Projection backlog không tiến |
| PostgreSQL restored, pool còn stale | UP | Health có thể dao động | Business write test mới quyết định |
| Provider restored, breaker OPEN | UP | Provider ping UP | App requests vẫn có thể bị từ chối |

Actuator không tự đưa mọi dependency vào readiness group ở mọi phiên bản/cấu hình. Nếu mục tiêu deployment là chặn traffic khi DB mất, cần cấu hình health group và xác minh nó. Đừng dùng `/actuator/health` trả UP như bằng chứng rằng mọi business workflow đã hồi phục.

### Khi nào nên restart ứng dụng?

Một số lỗi cấu hình/credential hoặc memory corruption có thể cần restart. Nhưng nếu resilience contract hứa **tự phục hồi khi dependency trở lại**, integration test phải giữ nguyên Spring context/process qua outage và kiểm tra request mới thành công. Restart application giữa hai pha sẽ chỉ kiểm tra **startup lại**, không chứng minh runtime recovery.

## 19. Thiết kế fault injection có kiểm soát

Tạo lỗi ở boundary có ý nghĩa, không tắt môi trường bừa bãi:

| Mục tiêu | Fault injection | Cơ sở xác minh |
|---|---|---|
| HTTP status handling | WireMock 503/429 | Status mapping, retryable classification |
| Read timeout | Fixed delay vượt read timeout | Deadline, cancellation/resource cleanup |
| TCP reset | Fault injection reset/close socket | Client/pool reconnection |
| PostgreSQL outage | Proxy cut sau app startup | Transaction rollback, Hikari reconnect |
| Kafka broker outage | Proxy/broker pause có kiểm soát | Retry, rejoin, offset/backlog |
| Redis unavailable | Proxy cut hoặc container stop trong test riêng | Cache/session recovery theo policy |
| Flapping upstream | Lặp trạng thái lỗi/healthy qua barrier | Breaker/retry storm limits |
| Outbox relay fail | Ngừng relay sau DB commit | Outbox replay, no missing command |
| Worker crash | Stop consumer sau DB commit trước ACK | Idempotent replay, offset correctness |

### Điều kiện tiên quyết

- Dependency đã ready và baseline request/event thành công **trước** khi inject lỗi.
- Test có quyền điều khiển đúng dependency test, không đánh vào endpoint dùng chung.
- Fault được kích hoạt/khôi phục bằng API điều khiển có xác nhận, không dựa trên đồng hồ mơ hồ.
- Cleanup fault trong `finally` hoặc lifecycle hook kể cả khi assertion fail.
- Khi fault không được inject thành công, test phải fail/blocked, không tự ghi nhận là recovery PASS.

### Phân biệt failure của harness với failure sản phẩm

Nếu Docker daemon không chạy, Testcontainers không start, WireMock port bị giữ hoặc Kafka topic chưa được tạo, đó là **test environment/setup failure**. Chưa có bằng chứng rằng application resilience sai. Báo rõ root cause để pipeline không che lỗi bằng skip.

## 20. Test theo bảy pha để tránh false green

Một integration recovery scenario nên đi theo thứ tự:

```text
Phase 0: Provision isolated dependencies and migrate schema
Phase 1: Establish healthy baseline, prove app can process
Phase 2: Inject a specific fault and verify injection took effect
Phase 3: Observe bounded degradation and safe failure behavior
Phase 4: Restore dependency and prove it is actually reachable
Phase 5: Observe app-side recovery without restarting the context
Phase 6: Verify business state, retries, duplicates and backlog
Phase 7: Cleanup isolation and record evidence
```

### Phase 1: baseline

Không bỏ qua. Nếu `GET /api/prices` chưa từng thành công trước outage, test không thể nói lỗi đến từ fault injection. Nếu Kafka listener chưa assigned, gửi event rồi mong đợi replay là một test race.

### Phase 2–3: có bằng chứng lỗi thật

WireMock request journal phải thấy calls khi giả lập 503. Với proxy, nên xác minh traffic bị chặn hoặc DB query fail trong deadline. Không chỉ gọi `toxic.enable()` rồi giả định fault đã áp dụng.

### Phase 4–5: dependency và application là hai readiness khác nhau

Sau khi restore, ping dependency trực tiếp có thể thành công nhưng application breaker vẫn OPEN hoặc pool stale. Chỉ khi request qua adapter/consumer trở lại thành công mới đạt application recovery.

### Phase 6: kiểm tra các bất biến

- Record đã commit trước outage vẫn tồn tại.
- Request thất bại không tạo side effect trái hợp đồng.
- Retry không tạo duplicate payment/order/event.
- Kafka offset không vượt record chưa được xử lý.
- Retry queue/DLT không chứa dữ liệu thất lạc ngoài policy.
- Không có stale cache mà API gọi là dữ liệu mới.
- Recovery ổn định qua nhiều requests, không chỉ một probe may mắn.

## 21. Awaitility, barriers và deadline: chờ theo tín hiệu

### 21.1. Await business outcome thay vì sleep

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

Polling phù hợp khi kết quả eventually consistent. Nếu controller commit đồng bộ và đã trả 201, query ngay sau response có thể đủ. Đừng biến mọi test thành retry polling vô thời hạn.

### 21.2. Dùng barrier cho fault windows

Nếu muốn test crash đúng sau DB commit/trước Kafka ACK, tạo hook/latch được cài đúng boundary trong test profile:

```text
1. Consumer processes E, commits DB.
2. Test hook signals "after-db-commit".
3. Test pauses before acknowledgment.
4. Stop/restart listener process or trigger rebalance.
5. Restore; record replays.
6. Verify inbox dedupe + committed business state.
```

Một sleep 500ms không đảm bảo rơi vào cửa sổ mong muốn.

### 21.3. Timeout không phải là chứng minh đã fail

Một assertion `assertThatThrownBy(...).isInstanceOf(TimeoutException.class)` chỉ chứng minh operation vượt deadline trong điều kiện test. Nếu timeout do CI quá tải, không phải do dependency fault, test không có giá trị. Cần correlation của fault activation và probe tới dependency.

## 22. Ma trận kịch bản regression

| Kịch bản | Hành động khi lỗi | Hành động sau phục hồi | Assertion tối thiểu |
|---|---|---|---|
| HTTP 503 → 200 | GET giá nhận 503 | Gọi GET qua cùng RestClient | HTTP 200 + giá đúng |
| HTTP socket reset | Request đang dùng pooled connection bị reset | Request mới qua pool | Không cần restart; bounded recovery |
| HTTP slow response | Client read timeout | Provider nhanh trở lại | Success trong deadline; không leak |
| HTTP 429 rate limit | Backoff/Retry-After | Giới hạn được gỡ | Không retry storm; request mới thành công |
| Circuit breaker OPEN | Short-circuit calls | HALF_OPEN probes | Breaker CLOSED, upstream được gọi |
| Bulkhead saturated | Rejection trong giới hạn | Slow calls kết thúc | Permit giải phóng, request mới chạy |
| PostgreSQL network cut | Transaction fail/rollback/unknown | Query + business write | Row mới commit, không partial/duplicate |
| Hikari stale connection | Pool giữ socket chết | Acquire connection mới | App vẫn xử lý được |
| Kafka broker outage | Producer/consumer retry-pending | Broker ready/group rejoin | Event được xử lý, offset tiến |
| Kafka duplicate replay | DB commit trước offset commit | Replay record | Một business effect |
| Redis unavailable | Cache fallback/fail policy | Redis trở lại | Cache/source-of-truth đúng |
| Provider recovery after unknown POST | Operation outcome chưa rõ | Query/retry same key | Không double charge |
| Dependency flapping | Breaker/retry limits | Upstream ổn định | Throughput hội tụ, không meltdown |
| Schema invalid after restore | HTTP 200 nhưng payload sai | Contract fixed | App chỉ mark healthy sau valid payload |
| Saga compensation pending | Compensation provider outage | Provider restored | Compensation completed, state đúng |

Có thể chia nhỏ fast integration suite và resilience/fault-injection suite để giữ CI nhanh, nhưng phải biết nhóm nào đảm nhiệm bằng chứng nào.

## 23. Quan sát lỗi và phục hồi qua metrics/log/tracing

Một recovery test dễ chẩn đoán cần lưu dữ liệu **đã làm sạch**:

| Signal | Giá trị |
|---|---|
| `testRunId`/`requestId`/`eventId` | Tách fixture giữa test runs |
| `dependencyName`/endpoint | Tìm boundary bị lỗi |
| Fault type + activation time | Xác định fault đã thực sự bật |
| Failure category | Timeout, 503, auth, invalid payload, reset |
| Circuit breaker state/metrics | OPEN/HALF_OPEN/CLOSED, rejected calls |
| Hikari pool metrics | Active/idle/pending connections, connection timeout |
| Kafka group assignment/offset/lag | Thấy consumer rejoin và tiến độ |
| DB transaction outcome | Commit, rollback hoặc unknown |
| Retry attempts/backoff | Phân biệt retry hợp lệ và storm |
| Recovery time | Dependency restore → first successful business operation |
| Backlog drain time | Event pending → processed/committed |
| Duplicate suppression count | Biết replay đã xảy ra nhưng không tạo effect trùng |
| DLT/recovery queue | Không nhầm isolated failure với completed |

Không log bearer token, session cookies, database password, full payment body, provider secrets hoặc PII. Khi provider down, logging quá nhiều per-retry cũng có thể làm hệ thống quá tải; test và vận hành nên dùng sampling/aggregation phù hợp.

### Correlation xuyên hệ thống

Dùng cùng `requestId`/`eventId` từ API → DB/outbox → Kafka → consumer → provider. Đừng dùng Kafka offset làm business event identity. Replay/republish có thể đặt cùng eventId tại một offset khác.

## 24. Test fixture, transaction và cô lập dữ liệu trong CI

### 24.1. Đảm bảo test không ảnh hưởng người khác

- PostgreSQL container/schema riêng hoặc keys mang namespace test.
- Kafka topic/group ID riêng cho test class/run nếu cần.
- WireMock server riêng và reset request journal/stubs trước từng method.
- Redis namespace/DB test riêng; không flush dữ liệu chung.
- Circuit breaker registry/test bean state được reset hợp lệ giữa scenarios.
- Fault proxy chỉ trỏ tới dependencies test, không tắt container dùng chung.
- Không cleanup DB khi listener/worker còn đang xử lý event cũ.

### 24.2. Spring TestContext cache

Một context có property động trỏ tới mapped port Testcontainers/WireMock. Nếu server bị stop và class khác tái sử dụng cache key giống nhau, HTTP client có thể giữ endpoint không còn sống. Chọn lifecycle context/container khớp nhau; cân nhắc `@DirtiesContext` cho tests thay đổi bean config/port hoặc reset state được kiểm soát, tránh lạm dụng làm suite chậm.

### 24.3. JUnit transaction scope

Khi gọi HTTP thật đến `RANDOM_PORT`, server xử lý transaction ở thread khác; khi Kafka consumer xử lý, transaction lại ở listener thread. `@Transactional` trên JUnit method không rollback các transaction đã commit ở hai bên. Muốn cleanup, query theo ID và xóa có trật tự sau khi async workers đã dừng, hoặc dùng disposable database.

### 24.4. Build discovery

Không coi build success là resilience verified nếu test class `*IT` không được Gradle/Maven chạy. Kiểm tra JUnit XML testcase count, skipped count, tags, test tasks và requirement Docker/CI network. Nếu critical tests cần container mà Docker unavailable, báo infrastructure blocker thay vì tự động mock rồi gọi PASS.

## 25. Bài thực hành: dependency khôi phục và hệ thống xử lý trở lại

**Bối cảnh:** Order API tạo đơn trong PostgreSQL, gọi Pricing HTTP, ghi outbox và phát Kafka event để cập nhật projection. Có circuit breaker cho Pricing và idempotency key cho order submission.

### Bài A — HTTP dependency trở lại

**Given:** Pricing WireMock trả giá 125000 cho SKU-42.

**When:** baseline GET thành công; chuyển provider sang 503; GET nhận lỗi theo contract; chuyển provider lại 200.

**Then:** không restart Spring context, GET qua HTTP thật trở lại thành công; response JSON hợp lệ, WireMock journal ghi request, breaker (nếu bật) trở lại CLOSED theo policy.

### Bài B — PostgreSQL mất kết nối trong khi ứng dụng chạy

**Given:** DB/Testcontainers/migration ready; order baseline đã commit.

**When:** proxy cắt kết nối tới DB, gọi POST với requestId R1.

**Then:** request fail/unknown outcome hữu hạn; không partial commit trái contract; sau khi restore, gọi POST với R2 thành công và JDBC readback thấy row R2; R1 được reconcile bằng cùng identity.

### Bài C — Kafka broker gián đoạn

**Given:** consumer assigned, event E1 đã xử lý và commit DB.

**When:** broker/network outage, event E2 pending; restore broker.

**Then:** producer/consumer retry hợp lệ; E2 được xử lý vào projection, group committed offset tiến qua E2 sau business effect; không nhân đôi E1/E2 khi replay.

### Bài D — Timeout sau provider đã thực hiện POST

**Given:** Payment stub tạo authorization nhưng response bị mất.

**When:** client timeout rồi provider được phục hồi.

**Then:** lookup hoặc retry cùng idempotency key, chỉ một authorization tồn tại; status của order phản ánh kết quả thật; không gửi thanh toán lần hai với key mới.

### Bài E — Circuit breaker HALF_OPEN

**Given:** breaker mở sau số lỗi đủ threshold.

**When:** Pricing hồi phục và breaker cho phép trial calls.

**Then:** HALF_OPEN requests thật được gửi, đủ thành công để CLOSED; requests sau đó thành công và không bị short-circuit. Không coi test trực tiếp WireMock 200 là bằng chứng breaker đã hồi phục.

### Bài F — Flapping và backlog drain

**Given:** upstream luân phiên 503/200, Kafka có backlog E1..E20.

**When:** dependency ổn định trở lại.

**Then:** concurrency/retry budget được giữ, consumer xử lý các events trong deadline và business DB projection đúng; failed/DLT events được phân loại, không bị nuốt âm thầm.

### Phiếu bằng chứng

| Mốc | Expected | Nơi kiểm tra |
|---|---|---|
| Baseline | Use case hoạt động trước outage | HTTP/DB/event |
| Fault activation | Fault thật sự ảnh hưởng request | WireMock journal/proxy/DB error |
| Degraded behavior | Lỗi giới hạn thời gian, không side effect sai | HTTP status, DB readback |
| Dependency restored | Dependency trực tiếp reachable | Health/query/stub |
| Application restored | Request/consumer xử lý lại, không restart | API, listener progress |
| Business data | Commit đúng, không duplicate | JDBC/inbox/outbox |
| Kafka progress | Records được xử lý, offsets đúng | AdminClient group offsets |
| Resilience controls | Breaker/permit/retry hoạt động đúng | Metrics/state/journal |
| Cleanup | Không rò consumer, session, proxy faults | CI fixtures/lifecycle |

**Tiêu chí đạt:** ít nhất một test chứng minh **healthy → unavailable → healthy** trên dependency thật hoặc HTTP fake có socket, và xác minh ứng dụng xử lý lại request qua **cùng context**. Với workflow có persistence/messaging, phải thêm readback DB và group/broker progress theo contract.

## 26. Sai lầm thường gặp và cách sửa

### Sai lầm 1 — Health UP được coi là nghiệp vụ phục hồi

Health có thể chỉ ping dependency. **Sửa:** gửi request thật qua adapter/service và assert outcome.

### Sai lầm 2 — Restart Spring context khi dependency trở lại

Đó là startup test, không chứng minh self-healing. **Sửa:** giữ nguyên context/client bean giữa outage và recovery.

### Sai lầm 3 — Dùng `@MockitoBean` cho dependency adapter

Không có kết nối/network/timeout/pool thật. **Sửa:** dùng adapter thật và fake server qua socket, hoặc Testcontainers cho DB/broker.

### Sai lầm 4 — Lỗi 503 rồi stub 200, không gửi request mới

Chỉ dependency khỏe trở lại, chưa biết app có xử lý được. **Sửa:** request sau recovery và assert payload đúng.

### Sai lầm 5 — Retry POST với key mới sau timeout

Có thể tạo side effect thứ hai. **Sửa:** idempotency/reconciliation theo operation key.

### Sai lầm 6 — Circuit breaker OPEN mãi sau outage

Provider đã khỏe nhưng app short-circuit. **Sửa:** kiểm tra open wait/HALF_OPEN trial/close transition.

### Sai lầm 7 — Fallback trả 200 được coi là recovery

Cache có thể cũ. **Sửa:** assert nguồn dữ liệu và đánh dấu degraded mode.

### Sai lầm 8 — Tăng timeout để che lỗi readiness

Nếu consumer chưa assigned, timeouts dài không bảo đảm event được đọc. **Sửa:** barrier đúng tại group assignment/subscription readiness.

### Sai lầm 9 — Hikari query 1 thành công được xem là transaction phục hồi

Query ping không kiểm tra business commit. **Sửa:** thực hiện write thật và JDBC readback.

### Sai lầm 10 — Kafka lag bằng 0 được xem là business effect thành công

Offset có thể đã commit trước transaction. **Sửa:** kiểm tra inbox/projection, offset và DLT cùng nhau.

### Sai lầm 11 — `Thread.sleep` cố định để chờ dependency

Không xác nhận điều kiện đã đạt. **Sửa:** dùng Awaitility deadline/probe/barrier.

### Sai lầm 12 — Không rollback/cleanup khi test recovery fail

Fault proxy còn bật hoặc socket/container còn sống phá test sau. **Sửa:** `finally` và lifecycle test rõ.

### Sai lầm 13 — Fault injection thất bại nhưng test vẫn xanh

Test chưa thực sự mô phỏng outage. **Sửa:** assert phase outage có error/timeout tương ứng.

### Sai lầm 14 — Test chạy với DB trong-memory nhưng kết luận PostgreSQL reconnect

H2 không có pool/server network semantics như PostgreSQL. **Sửa:** dùng PostgreSQL Testcontainers thật khi scope cần.

### Sai lầm 15 — Đọc Kafka offset tuyệt đối bằng 0 ở mọi test run

Topic/group có thể có state cũ. **Sửa:** so offset theo record metadata của event test và group riêng.

## 27. Checklist review trước khi merge

- [ ] Test có baseline thành công **trước** khi gây outage?
- [ ] Fault được inject vào đúng dependency, sau application startup?
- [ ] Có assertion fault đã có hiệu lực, không chỉ gọi API inject?
- [ ] Request trong outage fail/degrade trong deadline hữu hạn?
- [ ] Retry phân loại transient/permanent/unknown outcome và giới hạn attempts?
- [ ] Có backoff/jitter hoặc giới hạn retry storm khi nhiều clients?
- [ ] POST mutating dùng idempotency key ổn định/reconciliation khi timeout?
- [ ] Circuit breaker OPEN/HALF_OPEN/CLOSED được kiểm tra theo policy?
- [ ] Fallback không bị nhầm với dependency đã phục hồi?
- [ ] Connection pool stale có thể thay connection, không cần app restart?
- [ ] Recovery được chứng minh bằng request/event đi qua **adapter thật**?
- [ ] Với DB, đã query business row sau commit, không chỉ `SELECT 1`?
- [ ] Với Kafka, listener được assigned và backlog/offset theo group đúng?
- [ ] Offset commit không đi trước business effect chưa hoàn tất?
- [ ] Inbox/outbox và deduplication bảo vệ replay/duplicate?
- [ ] Redis/session/cache recovery theo chính sách fail-open/fail-closed?
- [ ] Readiness/liveness được diễn giải đúng, không thay business probe?
- [ ] Có timeout hữu hạn và Awaitility/barrier thay sleep tùy ý?
- [ ] Có case flapping hoặc recovery ổn định qua nhiều requests?
- [ ] Docker/Testcontainers setup failure được tách khỏi product failure?
- [ ] Test resources, fault proxy, WireMock và consumer được cleanup?
- [ ] Test IDs/topic/group/schema và breaker state được cô lập?
- [ ] Không dựa vào JUnit rollback cho HTTP/Kafka transactions riêng?
- [ ] CI thực sự chạy required IT và không âm thầm skip tests?
- [ ] Logs/metrics đủ trace nhưng không lộ token, password hoặc PII?

## 28. Câu hỏi tự kiểm tra

**1. Dependency trả lại HTTP 200 có đủ để kết luận ứng dụng đã phục hồi không?** Không. Phải gọi qua ứng dụng và quan sát business outcome hợp lệ.

**2. Vì sao cần baseline healthy trước fault injection?** Để chứng minh sự cố phát sinh do fault được kiểm soát chứ không phải app vốn chưa sẵn sàng.

**3. HTTP 503 khác connection reset thế nào?** 503 là response HTTP từ server; connection reset là lỗi transport và có thể ảnh hưởng pool/reconnection.

**4. Vì sao read timeout cần phân biệt connect timeout?** Kết nối có thể đã thiết lập nhưng provider không trả response; hai pha chờ khác nhau.

**5. Retry mọi exception vô hạn có giúp resilience không?** Không. Nó có thể tạo retry storm, cạn resources và nhân đôi side effects.

**6. Vì sao POST thanh toán bị timeout cần idempotency key?** Provider có thể đã xử lý nhưng response mất; retry với key khác có thể tạo hai khoản thanh toán.

**7. Circuit breaker HALF_OPEN dùng để làm gì?** Cho phép số requests thử nghiệm hữu hạn để xác định dependency đã khỏe và quyết định trở về CLOSED.

**8. Provider khỏe nhưng breaker OPEN: ứng dụng đã phục hồi chưa?** Chưa theo consumer-visible contract nếu requests vẫn bị short-circuit.

**9. Fallback cache trả 200 có nghĩa dependency recovered không?** Không. Cần phân biệt degraded success và dữ liệu thực từ provider.

**10. HikariCP lấy connection mới rồi `SELECT 1` thành công có đủ chưa?** Chưa nếu mục tiêu là business write; phải xác minh transaction commit và data readback.

**11. Vì sao `@Transactional` của JUnit không rollback API qua RANDOM_PORT?** HTTP server xử lý ở thread/transaction riêng, test transaction không bao trùm nó.

**12. Kafka group lag 0 có chứng minh projection đúng không?** Không. Offset có thể tiến trước effect hoặc DLT handler đã skip record; cần DB assertion.

**13. Sau broker outage, consumer cần chứng minh gì ngoài `isRunning()`?** Partition assignment, record processing, DB effect, offset progress và backlog convergence.

**14. `auto.offset.reset=earliest` có bắt group cũ replay toàn bộ không?** Không khi group có committed offsets hợp lệ.

**15. Vì sao cần Toxiproxy thay vì chỉ trả HTTP 503?** Khi mục tiêu là TCP/network outage, stale connection hoặc pool reconnection mà 503 không mô phỏng.

**16. Readiness UP có luôn nghĩa tất cả workflows chạy được không?** Không. Health group chỉ kiểm tra những indicators được cấu hình; business probe vẫn cần.

**17. Vì sao không nên restart app trong bài test runtime recovery?** Vì restart có thể xóa state lỗi và chỉ chứng minh startup lại, không chứng minh client/pool tự phục hồi.

**18. Một test dùng `Thread.sleep(1000)` để chờ consumer ready có ổn định không?** Không có guarantee dưới tải CI; dùng assignment/ready barrier và deadline.

**19. Khi DB commit outcome unknown, có nên gửi lại INSERT với ID mới?** Không tự động. Cần truy vấn theo operation identity và dedupe/reconcile để tránh duplicate.

**20. Câu hỏi cốt lõi khi nói hệ thống đã phục hồi là gì?** Dependency đã sẵn sàng, **ứng dụng đã xử lý lại qua đường tích hợp thật**, business state đúng và không mất/nhân đôi công việc còn pending hay chưa?

**Kết luận:** Khả năng phục hồi không phải một khoảnh khắc health check chuyển xanh. Một hệ thống chỉ thực sự **xử lý trở lại** khi client/pool/breaker/consumer kết nối được, request hoặc event mới đi qua application boundary, transaction và side effects đạt trạng thái đúng, công việc tồn đọng được xử lý, và retry không tạo dữ liệu trùng. Với JUnit, Spring TestContext, WireMock, PostgreSQL/Kafka Testcontainers, fault injection có kiểm soát, Awaitility và fixture cô lập, integration tests có thể chứng minh cả giai đoạn lỗi lẫn giai đoạn hồi phục mà không phụ thuộc vào restart ứng dụng hoặc những giả định chỉ dựa trên trạng thái dependency.
