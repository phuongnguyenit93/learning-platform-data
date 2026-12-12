# Tạo lỗi tại đúng dependency và thời điểm cần kiểm tra

> **Chương:** Lỗi và khả năng phục hồi  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, nhằm kiểm tra cơ chế resilience tại **đúng ranh giới và thời điểm thất bại** trong CI.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Xác định dependency, operation, attempt, thời điểm phát lỗi và hậu điều kiện trước khi viết fault injection test.
2. Phân biệt **chưa gửi request**, **dependency nhận nhưng chưa xử lý**, **side effect đã xảy ra nhưng response mất**, **DB đã commit** và **broker đã acknowledgement**.
3. Hiểu vì sao timeout không đồng nghĩa thao tác thất bại, exception trong service không phải lúc nào cũng là DB commit failure, và một mã HTTP 503 không bảo đảm provider chưa thay đổi trạng thái.
4. Chọn WireMock, fake stateful provider, Toxiproxy, PostgreSQL Testcontainers, Kafka Testcontainers hoặc failpoint đúng mục tiêu.
5. Dùng Spring Boot, RestClient, JUnit và WireMock test **503 lần đầu, 201 lần sau**, xác minh payload và idempotency key không đổi qua retry.
6. Tạo read timeout ở **dependency thật của test**, phân biệt client timeout với tình huống provider đã có thể commit.
7. Kiểm tra rollback PostgreSQL khi failpoint được tiêm sau SQL statements nhưng trước transaction commit.
8. Phân tích cửa sổ Kafka ack đã xảy ra nhưng relay chưa đánh dấu outbox published; dùng eventId ổn định và idempotent consumer.
9. Viết oracle có bằng chứng độc lập: HTTP request journal, DB state, outbox row, Kafka record, processed-events và business invariants.
10. Tổ chức fault injection có phạm vi hẹp, deadline, reset/cleanup an toàn, không ảnh hưởng CI runners khác.

## 1. Thất bại phải được định vị, không chỉ được kích hoạt

Giả sử `Enrollment API` tạo đăng ký học, gọi Seat Reservation provider giữ suất, ghi PostgreSQL và phát `EnrollmentCreated` qua Kafka:

```text
POST /enrollments
  -> EnrollmentController
  -> EnrollmentService
       -> PostgreSQL: enrollment, outbox
       -> HTTP SeatReservationProvider
  -> OutboxRelay
       -> Kafka: EnrollmentCreated
  -> ProgressConsumer
       -> read model
```

Một bài test chỉ đặt `when(provider.call()).thenThrow(new RuntimeException())` rồi assert HTTP 500 **không chứng minh** HTTP client đã gửi request, DB có rollback, provider có tạo reservation, hay Kafka có nhận record.

Một fault injection có ý nghĩa phải trả lời:

- **Dependency nào?** PostgreSQL, HTTP provider, Kafka producer, consumer hay scheduler.
- **Operation nào?** `POST /holds`, `INSERT enrollments`, `COMMIT`, `KafkaTemplate.send` hay offset acknowledgement.
- **Attempt nào?** Lần đầu, lần retry thứ hai, hay khi circuit breaker đã OPEN.
- **Thời điểm nào?** Trước request, sau provider side effect, trước DB commit, sau broker ack, sau consumer DB commit.
- **Điều gì quan sát được?** WireMock journal, PostgreSQL row, outbox status, Kafka record, provider lookup, metric.
- **Hậu điều kiện là gì?** Không ghi dữ liệu, một logical effect, pending retry, UNKNOWN hoặc trạng thái cuối hội tụ đúng.

Một mô tả đủ chính xác:

> Khi Seat Reservation provider trả 503 ở **attempt 1 trước khi tạo hold**, client thử lại đúng một lần bằng **cùng Idempotency-Key**; ở attempt 2 provider trả 201. Test kiểm tra cả hai requests và dữ liệu response.

Một mô tả khác:

> Khi Kafka đã append event E nhưng relay lỗi **sau acknowledgement và trước UPDATE outbox**, retry có thể phát E lần nữa; consumer phải chỉ tạo **một business effect** theo eventId.

Hai kịch bản không được gộp làm một “test retry” vì tính chất side effect và oracle khác nhau.

## 2. Lập bản đồ ranh giới của một lời gọi

### 2.1. Timeline HTTP có side effect

```mermaid
sequenceDiagram
    participant A as EnrollmentService
    participant P as SeatReservationProvider
    participant L as Provider ledger
    A->>P: POST /holds, key=K
    Note over A,P: T1: request đã gửi
    P->>L: Reserve one seat
    L-->>P: COMMIT hold H
    Note over P: T2: remote side effect đã commit
    P--xA: Response lost / read timeout
    Note over A: T3: outcome UNKNOWN
    A->>P: Query hold by key=K (nếu hỗ trợ)
    P-->>A: Existing hold H
```

Ở T1 ta chưa chắc provider đã xử lý. Sau T2, provider **đã có thể hoàn tất** dù caller báo timeout. Một retry với key mới có thể giữ thêm suất. Retry với **cùng key** cũng chỉ an toàn nếu provider có idempotency contract phù hợp.

### 2.2. Timeline DB và Kafka

```mermaid
sequenceDiagram
    participant S as Service
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant K as Kafka broker
    participant C as Consumer
    S->>DB: BEGIN + INSERT enrollment + INSERT outbox E
    DB-->>S: COMMIT success
    Note over S,DB: T1: local durable state
    R->>DB: Read pending outbox E
    R->>K: Send E, key=enrollmentId
    K-->>R: Broker acknowledgement
    Note over K,R: T2: Kafka accepted E
    R--xDB: UPDATE outbox published_at failed
    R->>K: Retry E (same eventId)
    K-->>C: E may be delivered twice
    C->>C: Inbox dedup + DB transaction
```

Lỗi trước DB commit, lỗi sau DB commit, lỗi trước broker ack và lỗi sau broker ack cần các **test riêng**. Không có một exception Java chung nào đại diện trung thực cho cả bốn.

### 2.3. Bảng vị trí lỗi

| ID | Dependency | Thời điểm inject | Khả năng side effect đã xảy ra | Oracle chính |
| --- | --- | --- | --- | --- |
| F01 | HTTP provider | Connect fail trước khi mở socket | Chưa có bằng chứng request đến nơi | Client timeout/error type và outbound journal |
| F02 | HTTP provider | Attempt 1: 503 trước reserve | Fake xác nhận không reserve | Retry count, key, response |
| F03 | HTTP provider | Sau reserve commit trước response | **Có** tại fake/provider | Query hold by idempotency key |
| F04 | HTTP provider | 400 validation | Không tạo reservation theo contract | Không retry |
| F05 | PostgreSQL | Sau hai INSERT, trước COMMIT | Chưa commit | Rollback cả hai rows |
| F06 | PostgreSQL | Sau COMMIT, trước status/response | Đã commit | Requery bằng business key |
| F07 | PostgreSQL | Mất kết nối trong COMMIT | Có thể **unknown** | DB state/reconciliation |
| F08 | Kafka producer | Serializer fail trước broker | Chưa gửi bytes | Outbox pending |
| F09 | Kafka relay | Ack rồi mới fail markPublished | Broker có event | Cùng eventId, inbox dedup |
| F10 | Kafka consumer | DB commit rồi offset chưa commit | Business effect có | Redelivery, không duplicate |
| F11 | Scheduler | Worker commit rồi terminal audit fail | Job effect có | RUNNING/UNKNOWN, reconciler |
| F12 | Payment provider | Charge rồi response timeout | Payment có thể đã thành công | Provider lookup/idempotency |

**Không xem một HTTP status hoặc thrown exception là bằng chứng đủ cho mọi hệ thống.** Luôn định nghĩa expected state ở từng resource.

## 3. Phân loại lỗi trước khi chọn retry

| Nhóm lỗi | Ví dụ | Chính sách gợi ý | Điều phải kiểm |
| --- | --- | --- | --- |
| **Transient** | HTTP 503, một số 429, lock contention | Retry bounded, backoff/jitter | Retry chỉ khi operation an toàn |
| **Permanent** | HTTP 400, schema mismatch, constraint nghiệp vụ | Không retry cùng payload vô hạn | Một attempt hoặc error mapping |
| **Ambiguous** | Read timeout sau POST, lost ack/response | Reconcile hoặc retry **cùng business key** | Không báo fail chắc chắn |
| **Capacity** | Pool cạn, 429, queue full | Backpressure, shed load, circuit/bulkhead | Không tạo retry storm |
| **Security** | 401/403, TLS/mTLS lỗi | Điều chỉnh quyền/cấu hình, không fail-open | Không bỏ authentication |
| **Consumer poison** | Payload sai codec/schema | Quarantine/DLT theo policy | Không chặn partition vô hạn |

### 3.1. HTTP 503 khác read timeout

`503 Service Unavailable` nghĩa là caller nhận được **response HTTP**. Nó **không tự khẳng định** provider chưa thực hiện side effect: một số service có thể commit rồi thất bại ở bước dựng response.

Read timeout nghĩa là caller **không nhận được response trong deadline**. Request có thể chưa đến, đang chạy, đã commit hoặc response đã gửi nhưng bị mất.

Để test “503 trước side effect”, **fake phải có hành vi đó**. Để test “provider commit rồi mất response”, fake phải ghi state **trước khi delay/reset**, hoặc sandbox thật phải có endpoint query state. Chỉ dùng WireMock `withFixedDelay` không tự chứng minh business commit.

### 3.2. Retry phải có budget và ranh giới

Một policy phải nói rõ:

- Tối đa **bao nhiêu attempts tổng**, không nhầm attempts với retries.
- Loại lỗi retry (503, 429, connect reset, read timeout hay không).
- Timeout **mỗi attempt** và **toàn operation**.
- Backoff/exponential + jitter và tuân thủ `Retry-After` khi có.
- Idempotency key, payload và correlation ID có được giữ nguyên.
- Khi nào circuit breaker ngăn call và bulkhead từ chối.
- Khi hết attempts, caller ghi trạng thái gì: FAILED, UNKNOWN hay PENDING_RECONCILIATION.
- Những tầng nào khác cũng retry (gateway, library, queue), tránh retry nhân lên.

Ví dụ 2 retries ở HTTP library × 3 retries ở service × 2 retries ở gateway có thể tạo nhiều hơn số attempts dự kiến. Bài integration test phải đếm **request thực đến dependency**.

## 4. Chọn công cụ fault injection

| Công cụ | Thử tốt nhất | Không chứng minh |
| --- | --- | --- |
| Mockito/test double | Mapping exception, nhánh fallback, decision policy | Socket, TLS, serialization, real timeout |
| WireMock | HTTP 400/429/503, response headers, delay, scenario N-th request | Remote business semantics của provider thật |
| Stateful fake provider | Commit remote effect rồi drop response; idempotency | Provider production nếu fake chưa verified |
| Toxiproxy | TCP latency, reset, outage, bandwidth | Side effect commit nếu thiếu state oracle |
| PostgreSQL Testcontainers | Migration, constraint, locks, transaction rollback | Broker/remote provider |
| Test-only failpoint | Sau SQL trước commit; sau ack trước local update | Lỗi hạ tầng vật lý nếu chỉ throw Java |
| Kafka Testcontainers | Producer/consumer thực, ack/redelivery/offset | Consumer DB effect nếu không chạy handler |
| Publisher decorator | Broker ack thành công rồi application không biết | Mọi kiểu packet loss |
| Fake Clock/test scheduler | Retry window, lease, TTL | Real network timeout |
| Controlled provider sandbox | Contract/idempotency của provider | Mọi điều kiện của production |

**Chọn công cụ dựa vào ranh giới được đo.** Nếu muốn chứng minh Spring transaction rollback, không cần làm Kafka broker chết. Nếu muốn chứng minh RestClient timeout, không nên mock method RestClient bằng Mockito rồi gọi đó là integration test HTTP.

## 5. Hợp đồng mẫu: Seat Reservation HTTP provider

Một request có business identity:

```http
POST /v1/holds HTTP/1.1
Content-Type: application/json
Idempotency-Key: 75693757-2ef3-49ef-bafe-e698b5fc8bfa
X-Correlation-Id: it-enrollment-7569

{"sku":"BOOK-1","quantity":2}
```

Response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"holdId":"HOLD-42","state":"HELD"}
```

Trong ví dụ, provider giả lập cam kết:

1. Mỗi `Idempotency-Key` đại diện một **logical hold**.
2. Retry cùng key và cùng body không tạo logical hold thứ hai.
3. Key giống nhau nhưng payload khác phải được xử lý conflict theo contract.
4. Correlation ID phục vụ logs/tracing, không phải authentication.
5. Attempt 1 có thể nhận 503 **trước** reserve; attempt 2 có thể success.
6. Nếu timeout sau request, caller không được mặc định provider chắc chắn chưa reserve.

Đừng mang giả định “mọi provider hỗ trợ idempotency” áp dụng cho dịch vụ ngoài thật khi chưa đọc contract hoặc kiểm sandbox.

## 6. Spring Boot RestClient: dependency call thực

### 6.1. DTO và client

Ví dụ Java 17+ / Spring Boot 3.2+:

```java
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

record HoldRequest(String sku, int quantity) {}
record HoldResponse(String holdId, String state) {}

@Component
class InventoryHttpClient {

    private final RestClient restClient;

    InventoryHttpClient(
            RestClient.Builder builder,
            @Value("${inventory.base-url}") String baseUrl) {

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2_000);
        factory.setReadTimeout(300);

        this.restClient = builder
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }

    HoldResponse hold(
            UUID requestId,
            String correlationId,
            HoldRequest body) {

        return restClient.post()
            .uri("/v1/holds")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", requestId.toString())
            .header("X-Correlation-Id", correlationId)
            .body(body)
            .retrieve()
            .body(HoldResponse.class);
    }
}
```

`RestClient.retrieve()` mặc định xử lý HTTP 4xx/5xx như nhóm response exceptions. Lỗi connect/read timeout thường được biểu diễn dưới dạng `ResourceAccessException` do I/O. Kiểu exception cụ thể phụ thuộc client request factory/version, nên test chạy với **cấu hình thật của ứng dụng**.

### 6.2. Retry giới hạn cho 503

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;

@Service
class InventoryReservationService {

    private final InventoryHttpClient client;

    InventoryReservationService(InventoryHttpClient client) {
        this.client = client;
    }

    HoldResponse reserveWithRetry(
            UUID requestId,
            String correlationId,
            HoldRequest command) {

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                return client.hold(
                    requestId, correlationId, command);
            } catch (
                HttpServerErrorException.ServiceUnavailable ex) {
                if (attempt == 2) {
                    throw ex;
                }
            }
        }
        throw new IllegalStateException(
            "Unreachable retry state");
    }
}
```

Đây là **2 attempts tổng**, không phải 2 retries sau lần đầu. Đoạn minh họa cố ý chưa có backoff/jitter, rate limits, total operation timeout và breaker. Production nên dùng policy Resilience4j/Spring Retry nếu phù hợp và kiểm tra cấu hình đó. **Không tự retry mọi read timeout của POST** nếu chưa có idempotency/reconciliation contract.

### 6.3. Controller qua HTTP inbound

```java
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/holds")
class InventoryReservationController {

    private final InventoryReservationService service;

    InventoryReservationController(
            InventoryReservationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<HoldResponse> hold(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestHeader("X-Correlation-Id") String correlationId,
            @RequestBody HoldRequest command) {

        var result = service.reserveWithRetry(
            requestId, correlationId, command);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(result);
    }
}
```

Đây là API **minh họa riêng cho fault-injection**, chưa có security, Bean Validation, persistence, error mapping và provider reconciliation; khi áp dụng dự án phải thêm những phần đúng contract.

## 7. WireMock scenario: fail đúng attempt 1

### 7.1. Tại sao scenario quan trọng?

Nếu WireMock luôn trả 503, ta chỉ thử hết retry budget, không chứng minh client **phục hồi ở attempt 2**. Một scenario có trạng thái `STARTED` → `READY` cho phép tạo chuỗi response xác định.

```text
POST /api/holds (TestRestTemplate)
   -> Controller thật
   -> InventoryReservationService thật
   -> RestClient POST /v1/holds (WireMock)
       attempt 1 -> HTTP 503, state STARTED -> READY
       attempt 2 -> HTTP 201 + JSON
   -> HTTP 201 từ ứng dụng
```

### 7.2. Integration test live Spring server + WireMock

```java
import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class Inventory503RecoveryHttpIT {

    static final WireMockServer provider =
        new WireMockServer(
            WireMockConfiguration.options().dynamicPort());

    static {
        provider.start();
    }

    @AfterAll
    static void stop() {
        provider.stop();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", provider::baseUrl);
    }

    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetStub() {
        provider.resetAll();
    }

    @Test
    void first503Then201RetainsIdempotencyAndCorrelation()
            throws Exception {
        UUID key = UUID.randomUUID();
        String correlation = "it-" + UUID.randomUUID();

        provider.stubFor(post(urlEqualTo("/v1/holds"))
            .inScenario("one-503")
            .whenScenarioStateIs(STARTED)
            .willReturn(
                aResponse().withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"error\":\"TEMP_UNAVAILABLE\"}"))
            .willSetStateTo("READY"));

        provider.stubFor(post(urlEqualTo("/v1/holds"))
            .inScenario("one-503")
            .whenScenarioStateIs("READY")
            .willReturn(okJson("""
                {"holdId":"HOLD-IT-42","state":"HELD"}
                """).withStatus(201)));

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", key.toString());
        headers.set("X-Correlation-Id", correlation);

        ResponseEntity<HoldResponse> result = http.exchange(
            "/api/holds",
            HttpMethod.POST,
            new HttpEntity<>(
                Map.of("sku", "BOOK-1", "quantity", 2),
                headers),
            HoldResponse.class);

        assertThat(result.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(result.getBody()).isNotNull();
        assertThat(result.getBody().holdId())
            .isEqualTo("HOLD-IT-42");
        assertThat(result.getBody().state())
            .isEqualTo("HELD");

        provider.verify(2, postRequestedFor(
                urlEqualTo("/v1/holds"))
            .withHeader("Idempotency-Key",
                equalTo(key.toString()))
            .withHeader("X-Correlation-Id",
                equalTo(correlation))
            .withRequestBody(matchingJsonPath(
                "$.sku", equalTo("BOOK-1")))
            .withRequestBody(matchingJsonPath(
                "$.quantity", equalTo("2"))));
    }
}
```

### 7.3. Các bằng chứng đạt được

- HTTP request thực qua Spring server ở cổng ngẫu nhiên.
- Controller/service/RestClient được chạy, không dùng Mockito để giả HTTP.
- WireMock nhận **2 POST** theo đúng scenario.
- Cả hai attempts mang cùng business key, correlation ID và body.
- Client decode được response cuối 201 thành DTO.

**Chưa chứng minh:** provider sản xuất giữ một reservation thật, PostgreSQL rollback, Kafka consumer đã xử lý hay TLS/network production. Muốn chứng minh remote effect, dùng fake có state hoặc sandbox được kiểm chứng.

### 7.4. Reset test state

`resetAll()` reset stub mappings, request journal và scenario state. Nếu test chạy song song trong cùng context, chúng có thể reset lẫn nhau. Với parallel tests, cần WireMock instance/port riêng cho từng context, hoặc chạy tuần tự theo policy.

Bean Spring RestClient được xây từ dynamic property khi context khởi tạo; thay property sau đó không tự chuyển endpoint của bean đã tạo.

## 8. Permanent error: 400 không nên retry

Trong cùng Spring context nhưng gọi service thật trực tiếp:

```java
@Test
void invalidPayload400IsNotRetried() {
    UUID key = UUID.randomUUID();
    String correlation = "it-" + UUID.randomUUID();

    provider.stubFor(post(urlEqualTo("/v1/holds"))
        .willReturn(
            aResponse().withStatus(400)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"INVALID_SKU\"}")));

    assertThatThrownBy(() ->
        reservationService.reserveWithRetry(
            key, correlation,
            new HoldRequest("INVALID-SKU", 2)))
        .isInstanceOf(
            HttpClientErrorException.BadRequest.class);

    provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
        .withHeader("Idempotency-Key",
            equalTo(key.toString())));
}
```

Đây là **đoạn method test bổ sung**, cần inject `InventoryReservationService reservationService` và import `HttpClientErrorException`. Nó kiểm chính sách: service chỉ catch 503; 400 đi ra ngay, không retry.

Tùy provider, 409/422/429 có semantics riêng. Không tự coi 409 là transient hoặc 429 luôn an toàn retry. Lỗi 401/403 không được “phục hồi” bằng cách bỏ authorization hoặc đổi token tùy tiện.

## 9. Read timeout: request đã đến nơi, outcome chưa rõ

### 9.1. Delay đúng ở provider

Vì client ở mục 6 có read timeout 300ms, một WireMock stub trả response sau 1200ms có thể buộc client timeout:

```java
@Test
void responseTimeoutAfterRequestReachedProvider()
        throws Exception {
    UUID key = UUID.randomUUID();
    String correlation = "it-" + UUID.randomUUID();

    provider.stubFor(post(urlEqualTo("/v1/holds"))
        .willReturn(
            aResponse().withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody(
                "{\"holdId\":\"HOLD-LATE\",\"state\":\"HELD\"}")
            .withFixedDelay(1200)));

    assertThatThrownBy(() -> inventoryClient.hold(
        key, correlation, new HoldRequest("BOOK-1", 2)))
        .isInstanceOf(ResourceAccessException.class);

    provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
        .withHeader("Idempotency-Key",
            equalTo(key.toString())));
}
```

Đây cũng là **method test bổ sung**, cần inject `InventoryHttpClient inventoryClient` và import `ResourceAccessException`. Nếu request factory/runtime có ngoại lệ timeout cụ thể khác, điều chỉnh theo exception contract đã xác minh.

`withFixedDelay` ở WireMock làm server chậm phản hồi; nó **không phải** `Thread.sleep` trong JUnit dùng để đoán kết quả.

### 9.2. Kết luận có thể và không thể

Test chứng minh:

- WireMock quan sát request với key đúng.
- Client gặp timeout khi chờ HTTP response.
- Không có retry tự phát trong lời gọi `inventoryClient.hold` này.

Test **không chứng minh** provider production commit reservation. Một HTTP fake stateful có thể ghi ledger trước khi delay, rồi test query ledger theo key. Chỉ khi đó mới chứng minh được tình huống “remote effect đã xảy ra trước response lost” **ở fake**.

Cần tách hai test:

- **503 trước reserve:** retry an toàn theo provider contract.
- **Timeout sau commit:** outcome UNKNOWN; retry cùng key hoặc reconciliation, không tạo key mới.

### 9.3. Kết nối thất bại khác timeout đọc

| Fault | Vị trí | Điều ta có thể biết |
| --- | --- | --- |
| Connection refused | Trước TCP session | Client chưa establish kết nối đó |
| TLS handshake fail | Trong quá trình thiết lập trust | Application-level request có thể chưa gửi |
| DNS resolution fail | Trước kết nối | Không có connection tới hostname mục tiêu |
| Read timeout | Sau khi chờ response | Request/side effect có thể đã diễn ra |
| Connection reset | Có thể trước/sau request body | Cần traffic trace/provider journal để định vị |
| HTTP 503 | Provider/proxy trả response | Có response; side effect tùy contract |
| Gateway 504 | Gateway hết thời gian chờ upstream | Upstream có thể vẫn tiếp tục xử lý |

Không dùng một `RestClientResponseException` giả để tuyên bố đã test TCP reset. Nếu mục tiêu là network fault, dùng Toxiproxy hoặc HTTP fake điều khiển connection.

## 10. Stateful fake: commit trước rồi mới mất response

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Fake provider
    participant L as In-memory/DB ledger
    C->>F: POST key=K, body=B
    F->>L: insert hold(K,B)
    L-->>F: HOLD-42 committed
    F--xC: response delayed/dropped
    Note over C: outcome UNKNOWN
    C->>F: GET /holds/by-idempotency-key/K
    F->>L: lookup K
    L-->>F: HOLD-42
    F-->>C: existing hold
```

Một fake tốt có:

1. `insert-if-absent(key,body)` **atomic** trong fake.
2. Cùng key và body trả lại cùng `holdId`.
3. Cùng key nhưng body khác trả conflict.
4. Test nhìn ledger **sau request** và trước/không phụ thuộc response.
5. Timeout/dropped response được tạo **sau khi ledger ghi thành công**.
6. Recovery query theo key tìm được hold cũ.
7. Eventual state đúng dù caller thấy timeout.

Cần nhớ: fake chỉ phản ánh **contract được giả lập**. Phải có contract verification/sandbox nếu muốn khẳng định provider thật hành xử như vậy.

## 11. PostgreSQL: lỗi sau SQL nhưng trước COMMIT

### 11.1. Bảo vệ transaction thật

Giả sử lệnh ghi enrollment và outbox:

```sql
CREATE TABLE enrollment_commands (
    request_id    UUID PRIMARY KEY,
    learner_sub   VARCHAR(160) NOT NULL,
    course_id     VARCHAR(120) NOT NULL,
    status        VARCHAR(30) NOT NULL
                  CHECK (status IN ('PENDING','CONFIRMED'))
);

CREATE TABLE outbox_events (
    event_id      UUID PRIMARY KEY,
    request_id    UUID NOT NULL
                  REFERENCES enrollment_commands(request_id),
    event_type    VARCHAR(120) NOT NULL,
    payload       JSONB NOT NULL,
    published_at  TIMESTAMPTZ
);
```

Migration được Flyway/Liquibase chạy trên PostgreSQL Testcontainers. Không tạo bảng thủ công trong JUnit rồi suy migration production đúng.

### 11.2. Test-only hook đặt sau cả hai INSERT

```java
interface EnrollmentFailureProbe {
    void afterWrites();
}

@Component
class NoopEnrollmentFailureProbe
        implements EnrollmentFailureProbe {
    public void afterWrites() {}
}

class InjectedBeforeCommit extends RuntimeException {
    InjectedBeforeCommit() {
        super("Injected after SQL, before COMMIT");
    }
}

class OnceEnrollmentFailureProbe
        implements EnrollmentFailureProbe {
    private final AtomicBoolean failNext =
        new AtomicBoolean(false);

    void failNext() {
        failNext.set(true);
    }

    void reset() {
        failNext.set(false);
    }

    @Override
    public void afterWrites() {
        if (failNext.compareAndSet(true, false)) {
            throw new InjectedBeforeCommit();
        }
    }
}

@TestConfiguration(proxyBeanMethods = false)
class EnrollmentFaultTestBeans {
    @Bean
    @Primary
    OnceEnrollmentFailureProbe testProbe() {
        return new OnceEnrollmentFailureProbe();
    }
}
```

`AtomicBoolean` phù hợp cho test tuần tự/context riêng. Nếu parallel, dùng hook keyed theo request ID hoặc isolate context; không chia sẻ một flag có thể bị test khác tiêu thụ.

### 11.3. Service chạy @Transactional thật

```java
@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final EnrollmentFailureProbe probe;

    EnrollmentCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper,
            EnrollmentFailureProbe probe) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.probe = probe;
    }

    @Transactional(
        rollbackFor = JsonProcessingException.class)
    public UUID create(
            UUID requestId, String learner, String course)
            throws JsonProcessingException {
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollment_commands(
                request_id, learner_sub, course_id, status)
            VALUES (?, ?, ?, 'PENDING')
            """, requestId, learner, course);

        String json = mapper.writeValueAsString(
            Map.of(
                "eventId", eventId.toString(),
                "requestId", requestId.toString(),
                "courseId", course));

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, request_id, event_type, payload)
            VALUES (?, ?, 'EnrollmentRequested', ?::jsonb)
            """, eventId, requestId, json);

        // Sau SQL, nhưng method chưa trở về/commit.
        probe.afterWrites();
        return eventId;
    }
}
```

Một `InjectedBeforeCommit` là RuntimeException đi qua Spring transaction interceptor nên giao dịch rollback theo cấu hình thông thường. `rollbackFor` ở đây làm rõ checked serialization exception. Đoạn này kiểm rollback, **không mô phỏng network timeout trong COMMIT**.

### 11.4. JUnit + PostgreSQL Testcontainers

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(EnrollmentFaultTestBeans.class)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentTransactionFaultIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired EnrollmentCommandService service;
    @Autowired JdbcTemplate jdbc;
    @Autowired OnceEnrollmentFailureProbe probe;

    private int count(String table, UUID requestId) {
        // Chỉ dùng constant table names đã biết, không input người dùng.
        String sql = switch (table) {
            case "commands" -> """
                SELECT COUNT(*) FROM enrollment_commands
                WHERE request_id = ?
                """;
            case "outbox" -> """
                SELECT COUNT(*) FROM outbox_events
                WHERE request_id = ?
                """;
            default -> throw new IllegalArgumentException();
        };
        return jdbc.queryForObject(
            sql, Integer.class, requestId);
    }

    @AfterEach
    void reset() {
        probe.reset();
    }

    @Test
    void failureAfterWritesRollsBackBothTables() {
        UUID requestId = UUID.randomUUID();
        probe.failNext();

        assertThatThrownBy(() -> service.create(
            requestId, "learner-it", "course-it"))
            .isInstanceOf(InjectedBeforeCommit.class);

        assertThat(count("commands", requestId)).isZero();
        assertThat(count("outbox", requestId)).isZero();
    }

    @Test
    void successCommitsBothTables() throws Exception {
        UUID requestId = UUID.randomUUID();

        try {
            UUID eventId = service.create(
                requestId, "learner-it", "course-it");
            assertThat(eventId).isNotNull();
            assertThat(count("commands", requestId))
                .isEqualTo(1);
            assertThat(count("outbox", requestId))
                .isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_id = ?",
                requestId);
            jdbc.update(
                "DELETE FROM enrollment_commands WHERE request_id = ?",
                requestId);
        }
    }
}
```

Ví dụ giả định Spring Boot 3.1+ `@ServiceConnection`, migration thật, JDBC/DataSource và các beans trên được nạp. Các imports JUnit, Spring Boot, Testcontainers, AssertJ và JDBC được lược bớt để tập trung logic.

### 11.5. Những gì được chứng minh

- PostgreSQL thật thực hiện SQL và transaction.
- Failpoint ném lỗi **sau hai INSERT nhưng trước commit**.
- Spring rollback cả business row và outbox row.
- Happy path commit cùng nhau.
- Đọc DB sau method kết thúc bằng connection thuộc test, không chỉ xem Java return object.

**Chưa chứng minh:** database crash trong COMMIT, server HTTP hoặc Kafka đã xử lý. Đừng đặt tên test “commitTimeout” cho một exception application trước commit.

### 11.6. @Transactional trên test method có thể làm nhiễu

Nếu test có `@Transactional`, service có thể tham gia test transaction; fixture chưa commit và rollback lúc test kết thúc có thể che lỗi ranh giới. Với HTTP `RANDOM_PORT`, server xử lý request ở thread/transaction khác, rollback trên JUnit thread không rollback server.

Trong các bài cần nhìn commit/rollback của application, nên thiết kế fixture đã commit và query state từ ranh giới độc lập.

## 12. DB fault thực: constraint, lock, connection và commit ambiguity

### 12.1. Constraint là lỗi DB thật nhưng thường permanent

`UNIQUE(request_id)` từ chối lần INSERT thứ hai. Điều đó không phải “PostgreSQL chập chờn”, mà có thể là duplicate business command. Test cần kiểm cùng request ID và payload được dedup hoặc báo conflict theo contract; không retry với key mới để né unique constraint.

### 12.2. Lock timeout/deadlock cần transactions đồng thời

Để kiểm lock contention:

1. Transaction A giữ lock bằng `SELECT ... FOR UPDATE` hoặc UPDATE chưa commit.
2. Transaction B cố lấy lock cùng row, với `lock_timeout`/statement timeout được cấu hình rõ.
3. Dùng `CountDownLatch`/barrier bảo đảm A giữ lock trước B.
4. Assert lỗi và thời gian/rollback của B.
5. Release/rollback A trong `finally`.
6. Nếu app retry, retry **cả transaction** có kiểm soát và giữ business key.

Không dùng `Thread.sleep` để đoán thứ tự locks trên CI.

### 12.3. Mất kết nối khi COMMIT có thể là UNKNOWN

Nếu connection tới PostgreSQL mất trong khi COMMIT đang diễn ra, caller có thể không biết DB đã commit hay chưa. Tắt container ngẫu nhiên không bảo đảm lỗi đúng lúc COMMIT; thường nó sẽ chỉ gây lỗi connect/statement trước đó.

Để kiểm case này, cần fault proxy hoặc seam đúng transaction boundary và **query state bằng request ID sau khi DB phục hồi**. Khi outcome chưa rõ, không tự ghi FAILED hoặc retry với business key mới gây duplicate.

## 13. Kafka: lỗi trước broker ack khác lỗi sau ack

### 13.1. Publish direct và outbox

`KafkaTemplate.send(...)` trả future. Lỗi ngay trước serialization khác lỗi sau broker đã append record. Outbox bảo đảm **business change + durable intent phát event** commit cùng PostgreSQL transaction:

```text
BEGIN PostgreSQL
  INSERT enrollment
  INSERT outbox E
COMMIT
  -> Relay reads pending E
  -> Kafka send E
  -> Broker ACK
  -> UPDATE outbox published_at
```

Nếu relay chết sau ACK trước UPDATE, outbox vẫn pending và E có thể được phát lại. Đây là at-least-once, không phải lỗi cần che giấu bằng việc đổi event ID mỗi lần.

### 13.2. Failpoint sau ack

```java
interface EventPublisher {
    void publish(OutboxEvent event) throws Exception;
}

class AckLostAfterSuccess extends RuntimeException {
    AckLostAfterSuccess() {
        super("Injected after broker accepted event");
    }
}

class FailOnceAfterAckPublisher implements EventPublisher {
    private final EventPublisher delegate;
    private final AtomicBoolean once =
        new AtomicBoolean(true);

    FailOnceAfterAckPublisher(EventPublisher delegate) {
        this.delegate = delegate;
    }

    @Override
    public void publish(OutboxEvent event) throws Exception {
        delegate.publish(event);  // PHẢI đợi Kafka ack.
        if (once.compareAndSet(true, false)) {
            throw new AckLostAfterSuccess();
        }
    }
}
```

Failpoint trên là **decorator trong test**, không phải network packet loss thật. Điểm bắt buộc: `delegate.publish` chờ producer acknowledgement trước khi return. Nếu delegate chỉ gọi `send(...)` async rồi return, failpoint **chưa chắc** nằm sau ack.

### 13.3. Test Kafka Testcontainers cần thấy gì?

1. DB commit enrollment + outbox event E.
2. Relay publish E, broker ACK.
3. Decorator throw trước `markPublished(E)`.
4. Outbox E vẫn pending; retry cùng `eventId`.
5. Kafka consumer dùng group/topic riêng đọc records E thật.
6. Business consumer ghi `processed_events` trong cùng DB transaction với projection.
7. Hai copies E (nếu có) chỉ tạo **một logical business effect**.

Đừng chỉ mock publisher ném lỗi **trước** gọi Kafka và tuyên bố đã test “ack lost”.

### 13.4. Inbox idempotent consumer

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL
                  DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer có thể:

```java
@Transactional
public void applyOnce(OrderCreated event) {
    int inserted = jdbc.update("""
        INSERT INTO processed_events(consumer_name,event_id)
        VALUES ('billing',?)
        ON CONFLICT DO NOTHING
        """, event.eventId());

    if (inserted == 0) {
        return;
    }

    // Business effect và inbox cùng DB transaction.
    jdbc.update("""
        INSERT INTO invoice_projection(order_id,amount_minor)
        VALUES (?,?)
        ON CONFLICT (order_id) DO UPDATE
        SET amount_minor = EXCLUDED.amount_minor
        """, event.orderId(), event.amountMinor());
}
```

Đoạn này là skeleton; cần schema `invoice_projection` và rule xử lý event **out-of-order** nếu có nhiều event cùng aggregate. Nếu handler đã commit DB nhưng Kafka offset chưa commit, redelivery phải vào lại inbox và bỏ qua duplicate.

Gọi trực tiếp `applyOnce` hai lần chỉ chứng minh business idempotency, **chưa chứng minh** Kafka listener container/offset behavior. Muốn kiểm ack/redelivery phải chạy Kafka Testcontainers và cấu hình listener thực.

## 14. Toxiproxy và fault mạng

WireMock trả HTTP 503 là lỗi **ở tầng HTTP**; Toxiproxy phù hợp khi muốn tạo TCP fault:

```text
Spring RestClient
   -> Toxiproxy dynamic endpoint
   -> WireMock / provider

Spring JDBC / Kafka client
   -> Toxiproxy
   -> PostgreSQL / Kafka broker
```

Một test proxy có kiểm soát:

1. Start dependency và proxy theo dynamic ports.
2. Cấu hình application dùng địa chỉ proxy **trước khi** tạo client/connection pool.
3. Chạy happy path qua proxy để chứng minh đường đi.
4. Dùng barrier hoặc provider journal xác nhận request đã tới mốc cần tiêm.
5. Bật một toxic (latency, cut/reset, bandwidth), chỉ trên proxy của test.
6. Assert timeout/reconnect/error classification và state phía sau.
7. Tắt toxic trong `finally`, khôi phục kết nối.
8. Test recovery trong deadline.

**Không** giả định mỗi TCP reset là “provider chưa commit”. Connection reuse, keep-alive và request buffering có thể khiến lỗi xảy ra trước hoặc sau side effect. Cần provider-side state/journal để định vị.

## 15. Circuit breaker, bulkhead và timeouts

### 15.1. Circuit breaker phải được kiểm cùng dependency requests

Nếu policy mở breaker sau ngưỡng lỗi, test cần:

- Cấu hình test profile với window/minimum calls xác định.
- Phát đủ số calls lỗi **qua đúng protected method**.
- Assert state `CLOSED → OPEN`.
- Khi OPEN, verify provider journal **không tăng số outbound calls**.
- Sau wait duration/fake clock, kiểm `HALF_OPEN` và call recovery.
- Reset registry/state giữa tests.

Nếu chỉ assert “breaker OPEN” mà không assert provider không nhận request, bài test có thể sai wiring/decorator.

### 15.2. Bulkhead kiểm concurrency, không phải chỉ exception

Cho N requests giữ tại provider fake qua barrier; request thứ N+1 phải bị reject hoặc queue theo contract. Sau đó release barrier trong `finally`, đợi tất cả futures. Đừng dùng `Thread.sleep` tùy ý để giả concurrency.

### 15.3. Timeout thuộc nhiều lớp

| Timeout | Boundary | Ý nghĩa |
| --- | --- | --- |
| Connect timeout | Thiết lập socket | Request có thể chưa được gửi |
| Read timeout | Chờ HTTP response | Provider có thể đã commit |
| Per-attempt timeout | Một lần gọi | Không nhất thiết là total deadline |
| Total retry deadline | Toàn chuỗi attempts/backoff | Giới hạn chi phí request |
| DB lock/query timeout | SQL/transaction | Cần rollback/retry transaction đúng |
| Kafka delivery timeout | Publish/ack | Kết quả broker có thể không rõ |
| Gateway timeout | Client chờ application | Backend có thể vẫn tiếp tục |
| JUnit/Awaitility deadline | Test observer | Không phải timeout dependency |

Nếu JUnit timeout trước khi RestClient chạm read timeout, test không chứng minh chính sách client timeout.

## 16. Oracle: kiểm dữ liệu và side effect, không chỉ status

| Mục tiêu | Assert có ý nghĩa |
| --- | --- |
| HTTP 503 attempt 1 | WireMock journal 2 calls, cùng key/body, success response |
| 400 permanent | Chỉ 1 call, không retry |
| Response lost after request | Caller timeout; fake/provider state được query, UNKNOWN handling |
| DB rollback | Sau method kết thúc, business row 0 và outbox row 0 |
| DB commit rồi audit fail | Business row tồn tại; không báo rollback sai |
| Kafka ack ambiguity | Outbox pending rồi retry E cùng eventId |
| Consumer replay | Inbox unique, một projection/invoice effect |
| Circuit OPEN | Outbound call count không tăng |
| Bulkhead | Concurrent calls không vượt quota; permits được giải phóng |
| Recovery | Dependency được khôi phục; state cuối đúng trong deadline |

### 16.1. Vì sao status-only dễ false green?

Một controller có thể trả 503 vì local validation/security, trước khi gọi provider. Test assert HTTP 503 vẫn xanh dù WireMock chưa nhận request nào. Vì vậy cần verify đúng dependency bằng request journal, SQL trace, broker record hoặc controlled failpoint counter.

### 16.2. Oracle semantic độc lập

Nếu event JSON và row DB đều ghi sai `amountMinor=1500`, phép kiểm `event.amountMinor == database.amountMinor` vẫn xanh. Dùng fixture authoritative như `unitPriceMinor=1500` và `quantity=2`, nên expected là `3000`.

### 16.3. Negative assertions cho async

DB rollback có thể query ngay sau khi transaction kết thúc để chứng minh row không còn. Nhưng một consumer/relay còn chạy async có thể phát effect sau query. “Không thấy Kafka event sau 100ms” không chứng minh “sẽ không bao giờ có”; cần kiểm worker lifecycle, durable outbox và deadline theo contract.

## 17. Điều khiển thời gian và tránh flaky test

- Business time/TTL: `Clock.fixed` hoặc input `Instant`.
- Retry delay/backoff: test scheduler/fake clock phù hợp.
- Network timeout: request factory và server delay thật.
- DB lock: hai transactions + latch/barrier, không đoán bằng sleep.
- Kafka/eventual state: polling với deadline và correlation/event ID.
- Async worker: future/completion signal, không chỉ log “started”.

Ví dụ Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        int rows = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM processed_events
            WHERE consumer_name = 'billing'
              AND event_id = ?
            """, Integer.class, eventId);

        assertThat(rows).isEqualTo(1);
    });
```

Đây là method-body minh họa, cần Awaitility, JdbcTemplate, schema và eventId test. Một row inbox chỉ chứng minh processed marker; còn phải assert business projection nếu muốn chứng minh effect đúng.

## 18. CI isolation và an toàn

### 18.1. Chỉ làm hỏng resource mà test sở hữu

- Dùng WireMock hoặc provider sandbox test, không tác động production provider.
- PostgreSQL/Kafka qua Testcontainers; không stop database/broker dùng chung giữa runners.
- Dynamic ports, `@DynamicPropertySource` và `@ServiceConnection` thay hardcoded localhost port.
- Mỗi test có requestId/eventId/correlationId/consumer group riêng.
- Reset WireMock scenarios, journals, failpoint flags và proxy toxics.
- Không `TRUNCATE CASCADE` trên shared database, không xóa shared Kafka topic.
- Spring context cache có thể trỏ tới container đã dừng; quản lý lifecycle hoặc `@DirtiesContext(AFTER_CLASS)`.
- Khi test parallel, không dùng một static `AtomicBoolean` để fail đúng một request nếu tests khác có thể kích hoạt nó.
- Tất cả waits/retries có bounded deadline và teardown trong `finally`.

### 18.2. Logs và metrics

Một báo cáo failure hữu ích:

```text
testCase=HTTP_503_FIRST_ATTEMPT
dependency=inventory-provider
operation=POST /v1/holds
faultAt=attempt_1_before_effect
expectedAttempts=2
observedAttempts=2
businessKey=<synthetic UUID>
correlationId=<synthetic ID>
expectedResult=201
observedResult=201
dbBoundary=not_tested
kafkaBoundary=not_tested
```

Sử dụng metric labels cardinality thấp: `dependency`, `operation`, `failure_category`, `outcome`. Không đặt requestId/UUID/learner ID làm metric labels, cũng không dump Bearer token, session cookie, provider secret hoặc PII trong log/trace.

## 19. Bảng chẩn đoán lỗi test

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm |
| --- | --- | --- |
| Test 503 pass nhưng WireMock journal 0 | Local handler trả lỗi trước provider | Verify base-url, path, request journal |
| Retry 4 lần thay vì 2 | Nhiều layers cùng retry | Đếm outbound attempts tại provider |
| Timeout test không timeout | Request factory khác config, stub không delay | Verify factory/read timeout và journal |
| Timeout nhưng provider fake không nhận POST | Fault ở connect/TLS thay vì response | Network/proxy path, request journal |
| Idempotency key đổi | Retry loop tự sinh UUID | Sinh key trước attempts, verify headers |
| 400 được retry | Exception classification quá rộng | Assert 1 call |
| Rollback test còn row | Transaction annotation bypass, commit trước failpoint | Kiểm proxy và SQL/transaction order |
| DB commit fail case thành connect fail | Fault inject sai mốc | Barrier/commit instrumentation |
| Kafka ack fault không có record | Throw trước broker append | Delegate await ACK rồi throw |
| Kafka records trùng | Retry sau ack ambiguity | Same eventId và consumer dedup |
| Consumer effect trùng | Inbox/transaction sai | Unique constraint, commit/offset order |
| Circuit OPEN nhưng provider vẫn thấy calls | Sai breaker instance hoặc wiring | Verify protected method/registry |
| Test fail ngẫu nhiên trong CI | Shared stub, pool, topic, port hoặc sleep | Isolation, barrier, deadlines |
| Test không thấy async effect ngay | Consumer đang xử lý | Await durable state theo ID |
| Exception bị nuốt làm success giả | Handler swallow/retry config | Negative test side effects |
| Alert không phản ánh đúng lỗi | Metric tags/category hoặc instrumentation thiếu | Trace từng boundary |
| Security error bị fallback thành success | Fail-open policy | 401/403/mTLS negative tests |

## 20. Bài tập: Enrollment API với ba fault windows

**Bối cảnh:** Enrollment API ghi enrollment + outbox PostgreSQL; Seat Reservation provider giữ chỗ qua HTTP; Kafka phát `EnrollmentRequested`; consumer tạo read model. API có stable `requestId`/idempotency key.

### 20.1. Case A — HTTP 503 trước side effect

1. Dựng WireMock provider trả 503 attempt đầu, 201 attempt tiếp.
2. Gửi HTTP request thật đến Spring API.
3. Assert đúng 2 provider calls với cùng key/body/correlation.
4. Assert final response đúng, không tạo hai logical enrollments theo DB policy.
5. Ghi rõ WireMock chưa chứng minh provider production idempotency.

### 20.2. Case B — provider commit nhưng response timeout

1. Dựng stateful fake provider có ledger keyed by `Idempotency-Key`.
2. Fake commit reservation trước khi làm chậm/cắt response.
3. Caller gặp read timeout, lưu UNKNOWN/PENDING theo workflow.
4. Reconcile với provider lookup bằng key cũ.
5. Assert tìm lại hold cũ và không tạo reservation thứ hai.
6. Không retry với idempotency key mới.

### 20.3. Case C — DB/Kafka sau commit

1. Ghi enrollment và outbox E trong PostgreSQL transaction thật.
2. Test lỗi trước COMMIT: cả hai rows rollback.
3. Test publish E qua Kafka Testcontainers; broker ACK.
4. Tiêm lỗi sau ACK, trước mark published.
5. Retry E với cùng eventId; consumer inbox dedup.
6. Assert một business effect cuối và outbox hoàn tất khi retry thành công.

### 20.4. Bảng bài tập mở rộng

| Case | Dependency | Fault point | Expected |
| --- | --- | --- | --- |
| E01 | HTTP provider | Connect refused | Bounded failure, không success giả |
| E02 | HTTP provider | 503 attempt 1 | Retry cùng key, attempt 2 success |
| E03 | HTTP provider | 400 validation | Không retry |
| E04 | HTTP provider | Commit rồi timeout response | UNKNOWN/reconciliation |
| E05 | HTTP provider | Cùng key, body khác | Idempotency conflict |
| E06 | PostgreSQL | Sau INSERT trước COMMIT | Business + outbox rollback |
| E07 | PostgreSQL | Sau COMMIT trước response | Query bằng requestId |
| E08 | PostgreSQL | Row lock timeout | Retry cả transaction có kiểm soát |
| E09 | Kafka producer | Broker unavailable | Outbox pending |
| E10 | Kafka relay | ACK trước mark published | Republish cùng eventId |
| E11 | Kafka consumer | DB commit trước offset | Redelivery; inbox dedup |
| E12 | Kafka consumer | Poison bytes | DLT/quarantine, không DB effect |
| E13 | Scheduler | Hai pods chạy job | Lease/lock + business idempotency |
| E14 | Circuit breaker | Threshold reached | Không gửi thêm calls khi OPEN |
| E15 | Bulkhead | N+1 concurrent calls | Reject/queue theo quota |
| E16 | HTTP client | 401/403 | Không fail-open |
| E17 | Redis cache | Unavailable | Fallback theo security/business rule |
| E18 | CI | Fault flags chia sẻ | Không nhiễu test khác |

### 20.5. Câu hỏi tự đánh giá

1. Vì sao cần biết provider đã commit trước response timeout hay chưa?
2. Vì sao 503 không đủ chứng minh chưa có side effect?
3. Read timeout sau POST có nghĩa chắc chắn request thất bại không?
4. Tại sao retry phải giữ idempotency key và payload?
5. Vì sao Mockito ném exception không test socket/HTTP timeout thật?
6. Khi nào WireMock đủ, khi nào cần stateful fake?
7. Vì sao application exception sau SQL không phải commit network fault?
8. Tại sao dùng PostgreSQL Testcontainers cho transaction/lock?
9. Khi Kafka ACK rồi nhưng relay chưa mark, tại sao có duplicate?
10. Tại sao consumer inbox phải cùng transaction với business effect?
11. Vì sao Kafka producer idempotence không loại mọi duplicate relay replay?
12. Circuit breaker OPEN cần assert gì ở provider?
13. Vì sao test timeout JUnit không thay timeout HTTP client?
14. Vì sao test không thấy async effect ngay không chứng minh effect không thể xảy ra?
15. Vì sao không retry 401/403 bằng cách bỏ authentication?
16. Tại sao metrics không nên gắn UUID mỗi request vào label?
17. Cách kiểm fault đã thật sự chạm đúng dependency là gì?
18. Khi nào cần reconciliation thay vì đánh dấu FAILED?
19. Cái gì khác nhau giữa một record Kafka và một logical event?
20. Vì sao kết luận test phải ghi rõ boundary **chưa** được kiểm?

## 21. Checklist trước khi kết luận fault injection test đạt

- [ ] Đã ghi rõ dependency, operation, attempt và mốc **trước/sau side effect/commit/ACK**.
- [ ] Lỗi được tạo tại đúng boundary, không phải từ mock phía trên khi đang test real dependency.
- [ ] Fault type đúng: HTTP status, read timeout, connect reset, SQL rollback, commit ambiguity, broker ack hay offset.
- [ ] Có bằng chứng WireMock request journal/SQL rows/Kafka record hoặc failpoint counter.
- [ ] Retry được bounded theo attempts, operation deadline, error classification và backoff policy.
- [ ] Idempotency key và correlation ID giữ ổn định khi retry cùng ý định.
- [ ] Permanent errors không bị retry mù; authentication errors không gây fail-open.
- [ ] HTTP timeout được cấu hình tại request factory thật.
- [ ] Kịch bản timeout-after-effect có stateful fake/provider lookup, không suy từ WireMock delay.
- [ ] Test PostgreSQL dùng migration thật, transaction Spring proxy thật.
- [ ] Test pre-commit failure assert cả business và outbox rollback.
- [ ] Không nhầm Java failpoint trước commit với connection loss trong COMMIT.
- [ ] Commit outcome ambiguous được coi UNKNOWN đến khi có bằng chứng durable state.
- [ ] Outbox không được mark published trước Kafka ack theo policy.
- [ ] Ack-lost-after-success test giữ nguyên logical eventId khi retry.
- [ ] Consumer inbox/dedup có unique constraint và chung transaction với business effect.
- [ ] Kafka redelivery test có listener/offset thật nếu tuyên bố thử offset.
- [ ] Circuit breaker test assert state **và** số outbound calls.
- [ ] Bulkhead test dùng barrier, không chỉ sleep.
- [ ] Async effects được quan sát bằng deadline + correlation/event IDs.
- [ ] Oracle semantic độc lập với output của component đang được thử.
- [ ] Test fixture IDs, topic, group, port và failpoint state được cô lập.
- [ ] Proxy toxic/failpoint được reset trong teardown/finally.
- [ ] Không làm hỏng production/shared CI resource.
- [ ] Logs/test reports không lộ Bearer token, secret hoặc PII.
- [ ] Kết luận ghi rõ loại lỗi đã tiêm và những ranh giới chưa chứng minh.

## Ghi nhớ

**Tạo được lỗi chưa đủ; phải tạo đúng lỗi.** Một fault injection hữu ích luôn nêu **dependency**, **operation**, **attempt** và **thời điểm** trước hoặc sau request, side effect, database commit hay Kafka acknowledgement. HTTP read timeout sau POST có thể là **outcome UNKNOWN**, không phải rollback chắc chắn; ném exception sau SQL nhưng trước commit khác mất kết nối lúc COMMIT; Kafka đã ACK chưa đồng nghĩa consumer đã hoàn tất. Hãy dùng **JUnit, Spring TestContext, WireMock, PostgreSQL/Kafka Testcontainers, failpoint, idempotency, outbox/inbox và polling có deadline** để kiểm tra cả response lẫn durable business effects, rồi ghi rõ giới hạn của bằng chứng trong CI.
