# Đối chiếu response cùng trạng thái dữ liệu và tác dụng phụ

## 1. Một HTTP response đúng chưa chắc nghiệp vụ đúng

Xét API tạo đơn hàng:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-72c4

{"productId":"P-100","quantity":2}
```

Ứng dụng trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/O-847

{"orderId":"O-847","status":"CONFIRMED","total":"250000.00"}
```

Một test chỉ làm:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
```

có thể xanh dù PostgreSQL chưa lưu đơn, total trong DB sai, outbox không có event, payment provider bị gọi hai lần, hoặc Kafka consumer chưa cập nhật projection. Ngược lại, khi client nhận HTTP 504 vì mất response **sau lúc database đã commit**, test chỉ assert 504 rồi kết luận “không có đơn nào” cũng có thể sai.

Trong chương **Assertion và bằng chứng** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học kiểm thử tích hợp để xác minh **tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài**. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ test ổn định trong CI. Bài này tập trung vào một năng lực quan trọng: **đối chiếu điều hệ thống nói với điều hệ thống thực sự làm**.

Một bài kiểm thử tích hợp tốt phải trả lời:

1. API đã trả đúng status, headers, body và error contract chưa?
2. Những bản ghi nào thực sự được commit trong database?
3. Có side effect bên ngoài nào đã xảy ra hoặc đã được lên lịch bền vững?
4. Các tác dụng phụ ấy có đúng một lần **về mặt nghiệp vụ** theo contract không?
5. Đối với công việc bất đồng bộ, dấu mốc nào cho phép kết luận **đã hoàn tất**?
6. Khi thất bại, phần nào được rollback, phần nào đã commit, phần nào cần retry hoặc compensation?
7. Bằng chứng đến từ hệ thống thật hay chỉ từ mock/invocation trong test?

**Nguyên tắc:** assertion đúng là assertion nối **hợp đồng quan sát được**, **trạng thái bền vững** và **side effects** tại **cùng một logical operation**. Không bắt buộc mọi test đều kiểm tra mọi boundary, nhưng phải minh bạch bằng chứng nào đã có, bằng chứng nào chưa.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Xây evidence matrix theo một use case thay vì viết assertion rời rạc.
- Phân biệt assertion về HTTP contract, database state, outbox/broker, downstream processing và external provider.
- Xác định completion boundary cho đồng bộ, `202 Accepted`, eventual consistency, Saga và retry.
- Dùng `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers, `JdbcTemplate` và HTTP stub để xác minh transaction, constraints và external calls.
- Viết negative assertions bảo đảm **không có tác dụng phụ sai** sau 400/403/409/5xx.
- Tránh false green do `@Transactional` của JUnit, persistence context cache, mocked gateway, test fixtures hoặc poll quá sớm.
- Kiểm tra idempotency, outbox/inbox, Kafka consumer và compensation không dựa vào HTTP status đơn lẻ.
- Thu thập evidence dễ tái hiện, gắn `requestId`/`operationId` và chạy ổn định trong CI.

## 2. Xây bản đồ bằng chứng xuyên boundary

Một quy trình checkout minh họa:

```mermaid
flowchart LR
    C["HTTP client"] --> A["Order API"]
    A --> S["Order service"]
    S --> D[("PostgreSQL\norders + outbox")]
    D --> R["Outbox relay"]
    R --> K[("Kafka")]
    K --> U["Fulfillment consumer"]
    U --> F[("Projection DB")]
    S --> P["Payment HTTP provider"]
    P --> J["Provider ledger"]

    T["Integration test"] -.-> C
    T -.-> D
    T -.-> K
    T -.-> F
    T -.-> J
```

Tùy kiến trúc thật, Payment có thể được gọi bởi worker sau outbox thay vì trong luồng HTTP. Sơ đồ chỉ mô tả các loại boundary có thể kiểm tra; **không khuyến khích** đặt một HTTP payment request chậm bên trong transaction database dài.

Một bộ assertion đáng tin đối chiếu những lớp:

| Lớp | Câu hỏi | Nguồn bằng chứng |
|---|---|---|
| HTTP ingress | API nhận/validate và trả contract đúng chưa? | Status, headers, body, correlation |
| Domain state | Business rule áp đúng chưa? | Order status/amount/ownership |
| Transaction | Thay đổi được commit hay rollback? | JDBC readback trên connection khác |
| Durable intent | Hành động bất đồng bộ có được lên lịch bền vững? | Outbox row/job row |
| Messaging | Event/command đến broker chưa? | Producer ack, record metadata, test consumer |
| Downstream | Consumer đã áp dụng effect chưa? | Projection DB/inbox/offset |
| External provider | Lệnh đã được thực hiện hay mới chỉ được gọi? | Stub ledger/provider query và request journal |
| Recovery | Retry/replay có nhân side effect không? | Unique constraints, idempotency record, provider reference |
| Audit | Có thể chứng minh cùng operation không? | OperationId, eventId, causation/correlation IDs |

### 2.1. Không đồng nhất ba loại bằng chứng

- **Invocation evidence:** method/gateway được gọi; không bảo đảm downstream thành công.
- **Transport evidence:** HTTP request tới server, Kafka producer ACK, record được broker chấp nhận; không bảo đảm nghiệp vụ downstream commit.
- **Business outcome evidence:** row đã commit, ledger entry tồn tại, trạng thái người dùng đạt đúng điều kiện; mạnh nhất đối với kết luận nghiệp vụ.

`verify(paymentClient).authorize(...)` chỉ là bằng chứng gọi method trong process nếu paymentClient là mock. `WireMock.verify(...)` chứng minh request đi qua HTTP. Muốn nói “đã thu tiền”, cần trạng thái ledger/authorization do fake provider quản lý hoặc provider sandbox/query được xác nhận; request journal đơn lẻ vẫn chưa đủ.

## 3. Định nghĩa test oracle trước khi viết assertion

**Test oracle** là quy tắc độc lập để xác định kết quả đúng. Không nên viết test bằng cách gọi lại cùng business function production để tính expected value rồi so với production output; lỗi có thể lặp ở cả hai nơi.

Ví dụ use case `PlaceOrder`:

> Với tenant T, SKU P, quantity 2, giá đơn vị 125000 VND, tồn kho đủ và payment authorization thành công: API trả một order ID hợp lệ; database có đúng một order T/P với quantity 2, total 250000, trạng thái theo hợp đồng; một ý định phát event được ghi trong cùng transaction; downstream effects không bị nhân đôi.

### Các loại oracle

| Loại | Cách xác định | Ví dụ |
|---|---|---|
| Exact expected value | Fixture đã biết và logic tính độc lập | `2 × 125000 = 250000` |
| Invariant | Ràng buộc không đổi | Một `requestId` chỉ gắn một order |
| Relational | Các state phải tương quan | `response.orderId == db.order_id` |
| Set/multiset | Tập events/rows mong đợi | Có event `OrderCreated` cho đúng ID |
| Negative absence | Effect không được xuất hiện | Không gọi Payment khi validation fail |
| Temporal | Điều kiện phải đạt trong deadline | Projection xuất hiện trong 10 giây |
| Ordering | Thứ tự có ý nghĩa | Void payment trước khi release inventory theo policy |
| Metamorphic | Đầu vào thay đổi có quan hệ dự đoán | Cùng idempotency key + cùng payload không tạo đơn mới |

### Một lỗi oracle thường gặp

```java
BigDecimal expected = pricingService.calculateTotal(request);
BigDecimal actual = orderService.calculateTotal(request);
assertThat(actual).isEqualByComparingTo(expected);
```

Nếu cả hai dùng một `pricingService` bị lỗi, test vẫn pass. Tốt hơn: test fixture biết unitPrice, quantity và công thức đã công bố, sau đó xác minh response **và DB** độc lập.

## 4. Một contract có thể đồng bộ hoặc bất đồng bộ

Cùng endpoint có thể trả 201, 202 hoặc 200 theo cách thiết kế:

| HTTP outcome | Điều nên hiểu | Bằng chứng tối thiểu |
|---|---|---|
| `201 Created` | Resource đã được tạo theo contract tại thời điểm response | Resource ID, dữ liệu đã commit/đọc được qua source of truth; side effects nếu contract yêu cầu |
| `200 OK` | Request trả kết quả thành công theo contract | Kết quả thực, không nhất thiết resource mới |
| `202 Accepted` | Đã chấp nhận xử lý nhưng có thể chưa xong | Durable job/operation record, endpoint theo dõi; eventual terminal state |
| `204 No Content` | Hoàn tất mà không có body | Side effect/state theo use case |
| `400/422` | Input không hợp lệ | Validation error, không có effect bị cấm |
| `401/403` | Chưa xác thực/không đủ quyền | Không leak dữ liệu, không mutation trái phép |
| `409 Conflict` | Xung đột business/idempotency/optimistic version | Trạng thái không bị ghi đè sai |
| `503/504` | Unavailable/timeout | Phân loại outcome trước khi khẳng định rollback hay no effect |

**HTTP status là một phần contract**, không tự cho biết mọi hệ thống ngoài có cùng transaction. `202` chỉ bảo đảm “đã tiếp nhận” theo API semantics được mô tả; nếu hợp đồng yêu cầu durable enqueue thì test phải đọc back job/outbox. Nếu hệ thống chỉ lưu in-memory queue rồi crash mất, `202` có thể vi phạm kỳ vọng bền vững dù status hợp lệ về mặt giao thức.

### Chọn completion boundary

- **Đồng bộ:** method/DB transaction commit trước khi API trả; query DB sau response.
- **Bất đồng bộ:** API trả operation ID; test chờ status endpoint/job state đến `COMPLETED` và readback downstream.
- **Eventual projection:** nguồn chính commit trước, read model cập nhật sau; chờ bằng Awaitility.
- **Saga:** không kết luận `COMPENSATED` khi mới phát lệnh bù; chờ participant xác nhận.
- **External side effect:** completion theo provider result/ledger, không chỉ khi network request được gửi.

## 5. Ma trận Given–When–Then–Evidence cho từng scenario

Ví dụ endpoint tạo đơn:

| Scenario | API response | Database | Messaging | External effect |
|---|---|---|---|---|
| Thành công | 201 + ID/total đúng | Một order + outbox | `OrderCreated` đến broker theo contract | Payment authorization đúng một operation |
| Payload không hợp lệ | 400/422 + code | Không order mới | Không outbox | Không gọi provider |
| Không có quyền | 403, không leak | Không mutation | Không event | Không effect |
| Hết tồn kho | 409 hoặc 422 theo contract | Không order confirmed | Không confirmed event | Không charge |
| Retry cùng key | Replay 201/200 | Vẫn một order | Không thêm business event | Không thêm authorization |
| Cùng key payload khác | 409 | Không đổi order cũ | Không event mới | Không effect mới |
| Payment declined | Error/pending theo domain | Failed/cancelled state hợp lệ | Có thể có `OrderRejected` | Provider decline, không authorization active |
| HTTP timeout sau DB commit | Client có thể không nhận response | Có một order | Outbox/relay tiếp tục | Cần reconcile nếu provider outcome unknown |
| Kafka consumer retry | API có thể đã trả 201 | Order giữ nguyên | Record có thể replay | Projection chỉ một effect |
| Compensation fail | Không tuyên bố cancelled hoàn tất | Saga `MANUAL_REVIEW` | Retry/DLT theo policy | Side effect cần đối soát |

Trước khi implement, hãy chọn những cột **thuộc scope test**, ghi rõ cái gì được thay bằng stub, cái gì là tài nguyên thật. Một test slice chỉ dùng mock có thể hợp lệ nhưng không được gắn nhãn “đã kiểm chứng PostgreSQL/Kafka/provider thật”.

## 6. Assertion ở HTTP layer: ngoài mã trạng thái

### Những thứ nên kiểm tra

- Status code đúng nghiệp vụ, không chỉ nằm trong dải 2xx.
- Content-Type, charset nếu contract yêu cầu.
- `Location` khi tạo resource, trỏ tới ID thật.
- JSON schema: field bắt buộc, kiểu giá trị, enum/wire code.
- Business fields: `orderId`, status, total, currency, quantity.
- Correlation header hoặc operation ID khi có.
- Error body: mã lỗi ổn định và thông báo phù hợp, không lộ stack trace.
- Idempotency replay semantics (cùng business ID, header replay nếu có).
- Không lộ secret, private fields hoặc dữ liệu tenant khác.

### Ví dụ AssertJ/Jackson

```java
ResponseEntity<String> response =
    http.postForEntity("/api/orders", request, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
assertThat(response.getHeaders().getContentType())
    .isCompatibleWith(MediaType.APPLICATION_JSON);

JsonNode body = objectMapper.readTree(response.getBody());
assertThat(body.path("orderId").asText()).isNotBlank();
assertThat(body.path("status").asText()).isEqualTo("CONFIRMED");
assertThat(new BigDecimal(body.path("total").asText()))
    .isEqualByComparingTo("250000.00");
assertThat(body.path("currency").asText()).isEqualTo("VND");
```

**Quan trọng:** `body.path("total").asText()` trong ví dụ giả định field có thể parse thành decimal chính xác. Nếu JSON dùng number và policy cho phép, dùng `decimalValue()`, không chuyển qua double làm mất precision. Với Jackson `MissingNode`, `path(...).asText()` có thể trả chuỗi rỗng; nếu cần lỗi missing-field rõ, assert `hasNonNull("total")` trước.

### Không hard-code dữ liệu ngẫu nhiên

Nếu order ID là UUID do server tạo, đừng kỳ vọng một chuỗi cố định. Parse UUID hợp lệ rồi dùng **chính ID từ response** làm khóa đối chiếu DB, nhưng xác minh ID thuộc đúng tenant/request; không chỉ tin response tự trỏ tới hàng nào đó.

## 7. Bằng chứng bền vững: đọc trạng thái sau commit

Ví dụ order trả 201; test phải query PostgreSQL bằng một connection độc lập sau response:

```sql
SELECT order_id,
       tenant_id,
       product_id,
       quantity,
       total_amount,
       currency,
       status
FROM orders
WHERE order_id = :orderId;
```

Kiểm tra:

- **Exactly one row** cho orderId/tenant đúng.
- Product, quantity, price/total, currency đúng fixture.
- Status khớp response và workflow contract.
- Các ràng buộc liên quan, ví dụ tồn kho giảm đúng, ledger/reservation.
- Không có row thứ hai cho cùng `requestId` nếu operation yêu cầu idempotency.
- Outbox/job được ghi cùng transaction khi có asynchronous work.

### Đừng kiểm tra `COUNT(*) > 0` chung chung

```java
Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders",
    Long.class
);
assertThat(count).isPositive();
```

Test có thể pass vì row từ lần chạy trước. Phải filter đúng **operationId, tenantId, requestId** hoặc resource ID cụ thể, và có fixture isolation.

### Đừng chỉ đọc qua EntityManager đang cache entity

Một test JPA gọi `save` rồi `repository.findById` trong cùng persistence context có thể nhận lại entity nằm trong first-level cache, dù chưa flush/commit. Để chứng minh state bền vững:

- Chờ transaction production kết thúc;
- Query từ `JdbcTemplate`/connection khác hoặc `entityManager.flush(); entityManager.clear();` khi phù hợp scope;
- Không coi flush == commit;
- Với async transaction, dùng polling trên nguồn đã commit.

`flush` có thể gửi SQL nhưng vẫn rollback được; chỉ một transaction đã commit mới là durable outcome theo database contract.

## 8. `@Transactional` trên JUnit không rollback mọi boundary

Một lỗi dễ gặp:

```java
@Transactional
@Test
void createsOrder() {
    // Gửi HTTP thật tới server đang chạy RANDOM_PORT.
}
```

Transaction của **test thread** không bao trùm HTTP server request ở thread khác, Kafka listener, outbox relay hoặc provider HTTP. Khi controller trả 201, transaction ở server có thể đã commit; cuối test rollback JUnit chỉ rollback phần transaction thuộc test method.

| Code path | Transaction/lifecycle thường thấy |
|---|---|
| `@Transactional` test trực tiếp gọi repository cùng thread | Có thể tham gia test-managed transaction |
| HTTP client gọi `RANDOM_PORT` | Server thread, transaction khác |
| `@KafkaListener` | Listener thread, container transaction độc lập |
| Background job/`@Async` | Worker thread khác |
| WireMock/provider | HTTP server process hoặc fake server state riêng |
| Redis/Kafka | Tài nguyên ngoài PostgreSQL transaction |
| Testcontainers service | Database/broker thực, không tự rollback theo JUnit |

**Kết quả:** không dùng “test method rollback” làm bằng chứng mutation không tồn tại. Cleanup theo operation IDs trên DB thật, reset stub/provider journal, và đợi worker bất đồng bộ kết thúc trước khi dọn.

## 9. Tác dụng phụ là gì và đo bằng cách nào?

Một `side effect` là thay đổi quan sát được ngoài giá trị return của method. Không chỉ gồm “gọi một API khác”.

| Tác dụng phụ | Bằng chứng thực tế | Không đủ nếu chỉ… |
|---|---|---|
| Database write | Row/state sau commit | Verify `repository.save` trên mock |
| Inventory reservation | Reservation row/stock invariant | Verify `reserve()` được gọi |
| Payment authorization | Provider fake ledger/authorization reference | WireMock đếm HTTP POST |
| Kafka publish | Record broker đã nhận hoặc outbox durable intent | Verify `kafkaTemplate.send` |
| Kafka consume | Projection DB + inbox dedupe | Listener invoked counter |
| Cache invalidation | Đọc lại qua cache thấy version mới | Verify `cache.evict` |
| Email enqueue | Durable mail job/outbox | Verify email service mock |
| Email delivery | Provider mailbox/sandbox delivery receipt | Chỉ thấy request gửi email |
| Object storage | Object metadata/bytes tồn tại | Verify storage adapter method |
| Audit trail | Audit record commit có correlation | Log string hoặc code chạy qua nhánh |
| Saga compensation | Participant đã void/release/refund | Chỉ gửi compensation command |

Một test chỉ nên hứa những gì nguồn bằng chứng thực sự bảo đảm. Với SMS/email, fake inbox có thể chứng minh request đã được nhận bởi fake provider, **không** chứng minh người nhận thực có thể đọc được ở production.

## 10. Phân biệt “không gọi” với “không có effect”

Negative scenario thường yêu cầu “không tạo order, không charge, không phát event”. Có ba mức:

1. **Không có invocation** trong request journal/adapter spy.
2. **Không có durable intent** (outbox/job không tạo).
3. **Không có business effect** (không có payment/stock/order mutation).

Ví dụ: khi payload quantity = -1, assert HTTP 400, không row order, không outbox, không payment request. Nếu payment request không được gửi nhưng một job đã enqueue, có nguy cơ side effect xảy ra sau khi test kết thúc. Ngược lại, đã có POST retry do timeout nhưng provider idempotency giữ một authorization, **invocation > 1** không đồng nghĩa duplicate business effect.

### Negative assertion cần đúng thời điểm

Một query `COUNT(*) = 0` ngay khi API trả 202 có thể pass vì background worker chưa chạy; vài giây sau worker mới tạo effect trái phép. Nếu muốn khẳng định effect **không bao giờ** xảy ra trong window liên quan, cần:

- Xác định terminal workflow state hoặc rejection đã durable;
- Chờ điều kiện xử lý background đã hoàn tất/queue đã drain;
- Quan sát không có effect trong bounded observation window theo contract;
- Không giả vờ chứng minh “không bao giờ” bằng một kiểm tra ở thời điểm duy nhất.

Absence trong hệ thống bất đồng bộ khó chứng minh hơn presence. Phải xác định **scope và deadline** rõ.

## 11. Mẫu bằng chứng cho một lệnh tạo đơn đồng bộ

Giả định application contract:

- Input `CreateOrderRequest` gồm `productId` và `quantity`.
- Product P-100 có unit price 125000 VND, tồn kho đủ.
- API trả `201 Created` + `orderId`, `total`, `status=CONFIRMED`.
- Trong một transaction, ghi `orders` và `outbox_event` type `OrderCreated`.
- Payment provider được gọi qua HTTP adapter theo contract (ví dụ tạo authorization trước khi đánh dấu confirmed, có idempotency).
- Outbox relay publish sau commit, không nhất thiết trước HTTP response.

Test matrix:

```text
Given:
  tenant T, requestId R, key K
  product P-100, unitPrice 125000, quantity 2
  payment stub accepts authorization

When:
  POST /api/orders via real embedded server

Then (synchronous boundary):
  HTTP 201, orderId O, amount 250000 VND
  DB orders has O once, tenant T, status CONFIRMED
  DB outbox has OrderCreated for O and eventId E
  Payment provider has one authorization for operation K

Eventually (asynchronous boundary):
  Kafka has corresponding event E, or downstream projection E exists
  Consumer DB/inbox marks event E processed
```

Đừng gộp toàn bộ assertions vào một `await().untilAsserted(...)` mà không biết bước nào đồng bộ hay bất đồng bộ. Hãy assert synchronous state **ngay sau response** nếu contract yêu cầu, rồi await phần async riêng. Nếu synchronous assertion thỉnh thoảng không có row, đó là bug contract/transaction ordering cần sửa, không tự che bằng retry polling.

## 12. Môi trường integration test: nguồn bằng chứng thật, phụ thuộc có kiểm soát

Để kiểm tra checkout mà không gọi payment production, một cấu hình hữu ích:

- **PostgreSQL Testcontainers:** schema, constraints, transactions thật.
- **Spring Boot RANDOM_PORT:** HTTP server và controller/service/repository thật.
- **WireMock:** payment HTTP provider fake qua socket thật, có request journal và scripted result.
- **Kafka Testcontainers:** khi mục tiêu gồm producer/broker/consumer, không dùng embedded fake để suy ra broker semantics.
- **JdbcTemplate:** readback commit, tránh JPA cache.
- **Awaitility:** chờ eventual state với deadline rõ.
- **TestRestTemplate/WebTestClient:** gọi API qua contract được chọn.

### Những điều chưa được kiểm chứng khi dùng fake provider

WireMock giúp kiểm tra HTTP protocol, request headers, retry, timeout và mapping response. Nhưng fake không phải hệ thống thanh toán thật: settlement rules, fraud, auth, signature và provider sandbox có thể khác. Nếu claim là “đã có authorization”, fake cần mô phỏng ledger state hoặc test sandbox cung cấp reference đáng tin. Không đánh đồng `WireMock.verify(1, postRequestedFor(...))` với “một authorization duy nhất”.

## 13. Thiết lập PostgreSQL Testcontainers + WireMock với Spring Boot

Ví dụ minh họa dựa trên Spring Boot 3.x, JUnit 5, Testcontainers và WireMock. Các repository, controller, schema, DTO và authentication fixtures là thành phần **giả định** của ứng dụng học tập; không tuyên bố đoạn code dưới đây tự build nếu thiếu chúng.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("evidence_it");

    static final WireMockServer payment =
        new WireMockServer(
            WireMockConfiguration.wireMockConfig().dynamicPort()
        );

    static {
        payment.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "payment.base-url",
            payment::baseUrl
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @BeforeEach
    void resetProvider() {
        payment.resetAll();
    }

    @AfterAll
    static void stopProvider() {
        payment.stop();
    }
}
```

### Lưu ý về lifecycle

- PostgreSQL container phải sẵn sàng trước khi datasource tạo connection; `@Container` và `@DynamicPropertySource` dùng theo contract của Testcontainers/JUnit.
- `payment.start()` ở static initializer làm server hoạt động trước khi Spring resolve dynamic property. Có thể thay bằng JUnit extension với lifecycle được quản lý phù hợp.
- `@DirtiesContext` tránh reuse cached Spring context với `payment.base-url` chỉ tới cổng đã dừng trong test class sau, đổi lại suite chậm hơn. Có thể dùng shared lifecycle đúng cách cho suite lớn.
- Migrations Flyway/Liquibase phải chạy trong context; không tự tạo bảng ngoài phạm vi test một cách lệch schema production.
- Nếu integration test có `@Transactional` ở class, cần xem lại phạm vi rollback như mục 8.
- Phần `payment.base-url` chỉ cấu hình đúng khi HTTP adapter thật dùng property đó; mock adapter sẽ bỏ qua WireMock.

## 14. Happy path: nối response, order row và outbox

Giả sử test app có `POST /api/orders` trả JSON `orderId`, `total`, `status`. Auth fixture tạo một tenant đã xác thực; test không tự tin header `X-Tenant` trong production.

```java
@Test
void createOrder_responseMatchesCommittedOrderAndOutbox()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    UUID tenantId = authenticatedTestTenantId();
    String key = "checkout-" + requestId;

    payment.stubFor(
        post(urlPathEqualTo("/authorizations"))
            .willReturn(okJson("""
                {"authorizationId":"auth-100","status":"AUTHORIZED"}
                """))
    );

    HttpHeaders headers = authenticatedJsonHeaders();
    headers.set("Idempotency-Key", key);

    String payload = """
        {"productId":"P-100","quantity":2}
        """;

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, headers),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.CREATED);

    JsonNode json = mapper.readTree(response.getBody());
    String orderId = json.path("orderId").asText();

    assertThat(orderId).isNotBlank();
    assertThat(json.path("status").asText())
        .isEqualTo("CONFIRMED");
    assertThat(new BigDecimal(
        json.path("total").asText()
    )).isEqualByComparingTo("250000.00");

    Map<String, Object> row = jdbc.queryForMap(
        """
        SELECT tenant_id, product_id, quantity,
               total_amount, currency, status
          FROM orders
         WHERE order_id = ?
        """,
        UUID.fromString(orderId)
    );

    assertThat(row.get("tenant_id")).isEqualTo(tenantId);
    assertThat(row.get("product_id")).isEqualTo("P-100");
    assertThat(row.get("quantity")).isEqualTo(2);
    assertThat((BigDecimal) row.get("total_amount"))
        .isEqualByComparingTo("250000.00");
    assertThat(row.get("currency")).isEqualTo("VND");
    assertThat(row.get("status")).isEqualTo("CONFIRMED");

    Long outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_event
         WHERE aggregate_id = ?
           AND event_type = 'OrderCreated'
        """,
        Long.class,
        UUID.fromString(orderId)
    );

    assertThat(outboxCount).isEqualTo(1L);
}
```

### Đây là ví dụ có fixture giả định

`authenticatedTestTenantId()` và `authenticatedJsonHeaders()` là test helpers cần triển khai theo Spring Security/project. `orders` và `outbox_event` là schema **minh họa**; `product_id` có thể là `UUID` thay vì `VARCHAR`. PostgreSQL `COUNT(*)` trả kiểu bigint, do đó ví dụ dùng `Long.class` và so `1L`. Cần điều chỉnh schema/driver/fixture thực tế trước khi chạy. `authorizationId` hard-code trong stub phải reset giữa tests hoặc sinh riêng nếu provider stateful. Không coi `@Test` này đã chạy khi chưa có application classes.

**Điểm học thuật:** có quan hệ đối chiếu cùng `orderId` từ response → committed DB row → outbox, và expected amount tính từ fixture độc lập. Khi áp dụng, bổ sung kiểm tra payment request và provider authorization theo mục 15.

## 15. Side effect qua HTTP: request journal khác provider ledger

Nếu Payment adapter gửi `POST /authorizations`:

```java
payment.verify(
    1,
    postRequestedFor(urlPathEqualTo("/authorizations"))
        .withHeader(
            "Idempotency-Key",
            equalTo("checkout-" + requestId)
        )
);
```

Assertion này chứng minh ứng dụng **đã gửi đúng một HTTP request** tới WireMock trong tình huống mô phỏng đó. Nó **không** chứng minh payment provider ở production chỉ ghi một charge, vì:

- Server có thể nhận request rồi fail trước khi commit.
- Response có thể bị mất sau khi provider đã ghi effect.
- Retry có thể tạo nhiều HTTP requests nhưng provider vẫn chỉ một authorization nhờ idempotency.
- Fake trả 200 không có persistence nếu chỉ stub tĩnh.

### Muốn chứng minh business effect, fake phải có state

Một provider fake có thể duy trì:

```text
ledger:
  idempotencyKey -> {authorizationId, amount, status}

POST /authorizations with key K:
  absent K -> create authorization exactly once
  existing K + same payload -> replay same authorization
  existing K + different payload -> conflict
GET /authorizations/by-key/K:
  return stored authorization state
```

Test rồi query `GET /authorizations/by-key/K` hoặc inspect fake ledger. WireMock thuần response-stubbing chỉ cung cấp request journal, cần stateful extension hoặc một HTTP fake service nhỏ nếu muốn kiểm tra ledger. Phân biệt rõ mức bằng chứng; không tăng độ tin cậy bằng cách đặt tên test “paymentExactlyOnce” khi chỉ verify một call.

### Khi không nên assert đúng một HTTP attempt

Nếu retry policy cho phép 503 rồi retry, số HTTP POST có thể là 2–3. Contract cần khẳng định **một authorization hợp lệ**, không bắt buộc chỉ một network attempt. Test có thể assert attempts trong retry budget và một ledger entry.

## 16. Negative path: response lỗi phải đối chiếu không có side effect sai

### Kịch bản quantity âm

```java
@Test
void invalidQuantity_doesNotWriteOrderOrContactPayment()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    String key = "invalid-" + requestId;

    HttpHeaders headers = authenticatedJsonHeaders();
    headers.set("Idempotency-Key", key);

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            """
            {"productId":"P-100","quantity":-1}
            """,
            headers
        ),
        String.class
    );

    assertThat(response.getStatusCode().value())
        .isBetween(400, 499);

    JsonNode error = mapper.readTree(response.getBody());
    assertThat(error.path("code").asText())
        .isEqualTo("INVALID_QUANTITY");

    Long orders = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE idempotency_key = ?",
        Long.class,
        key
    );

    assertThat(orders).isZero();

    Long outbox = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM outbox_event
         WHERE payload->>'idempotencyKey' = ?
        """,
        Long.class,
        key
    );

    assertThat(outbox).isZero();

    payment.verify(
        0,
        postRequestedFor(
            urlPathEqualTo("/authorizations")
        )
    );
}
```

**Điều kiện:** test chỉ có một scenario dùng `payment` sau `resetAll()`, và không chạy các methods dùng chung journal song song. Nếu có nhiều operations/test contexts cùng dùng server, verify 0 calls tổng cộng là quá rộng: filter theo idempotency key/tenant/correlation.

**Phân biệt scope:** test này chứng minh negative path của validation không có DB/HTTP side effect. Nếu ứng dụng có async worker bị enqueue sai nhưng chưa chạy, cần kiểm tra thêm job/outbox và terminal state để tránh false green.

### Không chỉ kiểm tra status 4xx

Một controller có thể save row rồi mới phát hiện validation lỗi, trả 400; nếu transaction không rollback đúng, row vẫn tồn tại. Negative assertions là phần quan trọng của bài học, không phải trang trí.

## 17. Failure path: không suy “5xx → chưa commit”

Giả sử order transaction commit, sau đó ứng dụng mất kết nối khi trả response. Client thấy timeout/502/504 dù order đã tồn tại. Hoặc payment provider trả 503 sau khi đã xử lý authorization nhưng response bị mất.

Bốn trạng thái cần phân biệt:

| Trạng thái kết quả | Bằng chứng | Hành động test |
|---|---|---|
| Definitely not executed | Validation reject trước mutation | Assert absence rõ ràng |
| Rolled back | Transaction fail trước commit; DB readback không effect | Retry cùng operation identity nếu policy cho phép |
| Committed | Row đã commit và result durable | Replay/return existing result |
| Outcome unknown | Mất phản hồi tại boundary commit/provider | Reconcile theo requestId/idempotency key |

**Không** viết:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.GATEWAY_TIMEOUT);
assertThat(orderCount()).isZero(); // giả định không có cơ sở
```

trừ khi application contract bảo đảm timeout xảy ra **trước khi mutation được phép bắt đầu** và test kiểm soát đúng ranh giới ấy.

### Test lost-response đúng nghĩa

Tạo test seam hoặc network proxy có kiểm soát **sau DB commit, trước khi response đến client**:

1. Gửi request `key=K`.
2. Server commit order O và idempotency result.
3. Client mất response.
4. Truy vấn PostgreSQL từ test thấy O đã commit.
5. Gửi lại **cùng K và payload**.
6. API trả cùng O; DB vẫn chỉ một order, provider effect không nhân đôi.

Một mock controller throw exception **trước** khi gọi service không chứng minh failure window này.

## 18. Idempotency: response replay phải đi cùng trạng thái đã commit

Hai attempts cùng `Idempotency-Key`:

```text
A: POST /api/orders, key K, payload P
B: POST /api/orders, key K, payload P
```

Kết quả mong đợi tùy contract:

- Cùng order ID và business result.
- Một `orders` row duy nhất cho (`tenant`, `key`).
- Một logical payment authorization.
- Một logical `OrderCreated` event (có thể relay/consume duplicate delivery nhưng không duplicate business effect).
- A/B có thể trả `201` hoặc B trả `200`/`202` tùy replay semantics đã công bố.

### Cùng key nhưng payload khác

```text
A: key K, quantity=2
B: key K, quantity=3
```

B phải nhận conflict theo contract hoặc yêu cầu dùng key khác; không âm thầm trả order của A như kết quả của quantity 3. Test đối chiếu:

- HTTP `409`/error code ổn định;
- Database chỉ còn original order với quantity 2;
- Không thêm payment/outbox;
- Stored fingerprint vẫn tương ứng payload A.

### Atomicity dưới đồng thời

Test retry tuần tự không phát hiện `check-then-insert` race. Dùng `CountDownLatch`/barrier cho requests qua `RANDOM_PORT`, PostgreSQL unique constraint bảo vệ key; assert **DB one row và provider one effect**. Một request thắng không được đoán trước nếu cả hai tranh đồng thời. Nếu dùng async claim, response `IN_PROGRESS` hợp lệ và cần chờ hoàn tất trước khi kết luận.

## 19. Outbox: “event intent đã commit” khác “event đã publish”

Transactional outbox ghi business state và publish intent trong **một local transaction**:

```sql
BEGIN;
INSERT INTO orders (...);
INSERT INTO outbox_event (
    event_id, aggregate_id, event_type, payload
) VALUES (
    :eventId, :orderId, 'OrderCreated', :payload
);
COMMIT;
```

Sau đó relay đọc outbox, publish Kafka, đánh dấu published. Vì relay có thể crash giữa broker ACK và cập nhật `published_at`, cùng event có thể được publish nhiều lần.

### Các assertions nên tách

| Stage | Bằng chứng | Kết luận hợp lệ |
|---|---|---|
| Sau API 201 | `orders` + `outbox_event` cùng commit | Intent bền vững |
| Sau relay | Kafka record khớp `eventId` | Broker đã nhận event |
| Sau consumer | Inbox + projection committed | Business read model đã cập nhật |
| Sau replay | Projection vẫn một effect | Idempotent consumption |

Đừng dùng `outbox.published_at IS NOT NULL` làm chứng cứ tuyệt đối rằng consumer đã xử lý. Nó chỉ thể hiện chính sách của relay. Ngược lại, test chỉ thấy Kafka record mà không thấy order row là dấu hiệu dual-write inconsistency nếu event đã được phát trước DB commit.

### Rollback assertion

Inject lỗi trước commit và xác minh **cả order lẫn outbox** không tồn tại. Nếu order rollback nhưng outbox vẫn có event, chúng không nằm cùng transaction hoặc có code publish bypass outbox.

## 20. Kafka: producer ACK, consumer ACK và DB commit không đồng nhất

Một sự kiện có thể đi qua:

```mermaid
sequenceDiagram
    participant O as Order service
    participant D as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    participant R as Projection DB
    O->>D: Commit order + outbox
    O->>K: Publish OrderCreated(E)
    K-->>O: Producer ACK
    K->>C: Deliver E
    C->>R: Begin + inbox(E) + projection
    R-->>C: DB COMMIT
    C->>K: Commit group offset
```

**Ba thời điểm độc lập:**

1. Producer nhận ACK từ broker.
2. Consumer transaction commit business effect.
3. Consumer group commit offset tiếp theo.

Nếu consumer commit DB xong nhưng crash trước offset commit, record có thể replay. Idempotency/inbox chặn nhân đôi effect. Nếu offset commit trước DB commit, có nguy cơ mất business effect. Vì thế test cần kết hợp readback projection và committed offset khi claim bao gồm consumer reliability.

### Chỉ `KafkaTemplate.send(...)` thành công chưa đủ

- `send` có thể trả future; gọi method không chứng minh future hoàn thành.
- Future success thường chứng minh broker đã nhận theo config ACK; không chứng minh consumer processed.
- Record có `eventId`, `aggregateId`, schema version; test nên kiểm tra chúng, không chỉ payload chứa một chuỗi tên event.
- Topic/global offset có thể chứa records từ tests khác; filter bằng `eventId`/group riêng.

## 21. Integration test với Kafka thật và eventual projection

Khi muốn kiểm chứng broker và consumer, khởi tạo Kafka Testcontainers theo phiên bản thư viện được pin, cấu hình `spring.kafka.bootstrap-servers` qua `@DynamicPropertySource` hoặc Spring Boot service connection phù hợp.

Một **khung** (chưa đủ chạy nếu không khai báo Kafka container/topic/schema):

```java
@Testcontainers
@SpringBootTest
class OrderProjectionIT {

    // @Container
    // static KafkaContainer kafka = ...;
    // Kafka image/module tùy Testcontainers version.

    @DynamicPropertySource
    static void dynamicDependencies(
            DynamicPropertyRegistry registry) {
        // registry.add(
        //     "spring.kafka.bootstrap-servers",
        //     kafka::getBootstrapServers
        // );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired KafkaTemplate<String, String> kafkaTemplate;

    @Test
    void createdEvent_isEventuallyReflectedInProjection() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        // Publish real OrderCreated with eventId and orderId.
        publishOrderCreated(eventId, orderId);

        await().atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                Long count = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                      FROM order_projection
                     WHERE order_id = ?
                       AND source_event_id = ?
                    """,
                    Long.class,
                    orderId, eventId
                );

                assertThat(count).isEqualTo(1L);
            });
    }
}
```

`publishOrderCreated(...)` là helper giả định. Muốn nói đã test Kafka, **phải** bật broker thật, tạo topic/listener group, serializer, schema và consumer. Không để Kafka container/properties ở comment rồi kết luận Kafka integration PASS.

### Vì sao dùng Awaitility ở đây?

Projection được cập nhật bất đồng bộ sau khi HTTP/API hoặc producer đã thành công. Query tức thời có thể thấy row chưa xuất hiện; đây không nhất thiết là bug nếu contract là eventual consistency. Awaitility chờ **điều kiện nghiệp vụ** có deadline, không đoán bằng `Thread.sleep(1000)`.

### Khi nào không nên dùng Awaitility?

Nếu API `201` tuyên bố order row **đã commit đồng bộ** trước response, query order row vắng ngay sau response là lỗi. Dùng Awaitility để “đợi cho có row” có thể che lỗi trả response trước commit. Chỉ poll boundary có eventual semantics.

## 22. Bằng chứng Kafka offset và inbox khi test duplicate/replay

Giả sử `OrderCreated` được giao hai lần. Test cần:

1. Publish event E với `eventId=E`.
2. Đợi consumer ghi projection và inbox E.
3. Publish **lại event E** với cùng eventId nhưng Kafka record offset có thể khác.
4. Đợi consumer đi qua lần giao thứ hai bằng một completion marker/test probe hoặc committed offset thích hợp.
5. Query projection: một order-effect, không tăng double count.
6. Query inbox: một marker cho (`consumerName`, E), nếu pattern được dùng.

```sql
SELECT COUNT(*)
FROM consumed_event
WHERE consumer_name = :consumer
  AND event_id = :eventId;
```

### Không coi offset tự nó là business success

`AdminClient.listConsumerGroupOffsets(groupId)` có thể quan sát committed offsets cho các partitions, nhưng:

- Group phải có assignment và offset đã được commit.
- Theo Kafka, committed offset là **next position**, không phải offset của record vừa xử lý.
- Auto-commit/error-handler có thể khiến offset tiến dù business effect chưa đúng.
- DLT có thể ghi nhận record thất bại và listener tiến tiếp; đó không phải nghiệp vụ thành công.

Kết hợp group offset với DB readback/inbox. Dùng group/topic namespace riêng, so offset theo `RecordMetadata` của event test, không assert các offset tuyệt đối `0`/`1` trong topic có dữ liệu ngoài.

## 23. Đừng so mọi event count tuyệt đối bằng 1

At-least-once delivery có thể cho nhiều **transport attempts**:

```text
Outbox row:          1
Kafka records E:     2 (relay retry)
Consumer attempts:   2
Inbox marker E:      1
Projection effect:   1
Payment ledger:      1 authorization
```

Nếu contract công bố at-least-once, `Kafka records E = 2` chưa hẳn là bug. “Exactly once” thường là **bất biến nghiệp vụ** (projection và charge không nhân đôi), không phải khẳng định mọi hop chỉ có một network invocation.

### Định nghĩa trước khi assert

| Đơn vị | Có thể đếm | Nên đặt kỳ vọng |
|---|---|---|
| Logical user operation | `operationId` | 1 |
| Database order | `tenant + requestId` | 1 |
| Outbox intent | `eventId` | 1 theo design |
| Broker record | topic-partition-offset | Có thể ≥1 khi retry/republish |
| Consumer delivery | attempts | Có thể ≥1 |
| Inbox applied event | consumer + eventId | 1 |
| Provider POST attempts | request journal | Có thể ≥1 |
| Provider authorization | ledger/idempotency key | 1 |

Tránh đặt expectation transport count = business count nếu kiến trúc có retry. Khi app contract cam kết gửi duy nhất một HTTP attempt (ví dụ validate fail), verify zero/exact có giá trị; với failure recovery, cần linh hoạt đúng semantics.

## 24. Negative assertions trong workflow bất đồng bộ

### Case: API trả 400 nhưng queue worker vẫn còn event cũ

Một test gửi invalid request và query DB ngay `COUNT=0` có thể pass, trong khi một job đã enqueue và worker commit sau đó. Để xác minh **không tạo effect trái phép**, cần biết:

- Invalid request được reject **trước** durable enqueue hay không?
- Có `outbox_event`/job row không?
- Worker có thể được kích hoạt bởi events từ request ấy không?
- Pipeline đã đi đến terminal no-work/error state chưa?
- Observation window theo SLA là bao lâu?

### Kỹ thuật phù hợp

- Assert outbox/job absence **sau khi transaction request kết thúc**.
- Nếu có message/event, chờ consumer xử lý tới terminal state và inspect DB.
- Dùng barrier điều khiển giữa enqueue và consumer để bắt lỗi “xếp hàng dù validation fail”.
- Không suy “không thấy row trong 100ms” nghĩa là không có effect mãi mãi.

### Bằng chứng phủ định hữu hạn

Một test có thể chứng minh không tồn tại record với `requestId=R` **tại thời điểm** hoặc **sau trạng thái terminal đã xác định**, không thể chứng minh tuyệt đối “không bao giờ” nếu không có invariant/guard ngăn đường đi sau. Đưa negative assertion gắn với database constraint hoặc durable state sẽ mạnh hơn một khoảng đợi tùy ý.

## 25. Transaction rollback và partial failure: ba nguồn bằng chứng

Ví dụ một use case:

1. Insert order.
2. Insert inventory reservation.
3. Insert outbox.
4. Commit.

Inject lỗi ở bước 3. Kết quả đúng nếu ba writes nằm cùng transaction:

```text
HTTP: 5xx hoặc domain error theo contract
orders:             0 row for requestId R
inventory_reserve:  0 row for requestId R
outbox_event:       0 row for requestId R
```

Nếu test chỉ check `orders=0`, có thể bỏ sót reservation/orphan outbox. Bất biến cần xem **cả write set**.

### Giả sử payment đã gọi bên ngoài trước khi lỗi

DB rollback không rollback Payment provider. Test phải đo:

- Có authorization không?
- App có durable compensation/void intent không?
- Provider được void thành công hay đang retry?
- API có trả một trạng thái có thể đối soát không?

Không kết luận transaction atomic toàn hệ thống khi có external HTTP side effect.

### Isolation fault injection

Tạo hook test-only ở ranh giới sau DB mutation trước commit hoặc sau provider success trước result persist. Dùng latch/barrier, không đặt `Thread.sleep` rồi hy vọng lỗi xảy ra đúng lúc. Hooks không được thay đổi logic production hoặc vô tình commit trước khi đáng ra rollback.

## 26. Saga: response không đồng nghĩa tất cả bước bù xong

Giả sử tạo shipment thất bại sau Inventory reserve và Payment authorize:

```mermaid
sequenceDiagram
    participant API as Order API
    participant O as Saga Orchestrator
    participant D as Saga DB
    participant P as Payment
    participant I as Inventory
    API->>O: Start saga
    O->>D: Store saga + outbox
    O->>P: Authorize
    P-->>O: Authorized
    O->>O: Shipping failed
    O->>P: Void authorization
    P-->>O: Voided
    O->>I: Release reservation
    I-->>O: Released
    O->>D: Commit COMPENSATED
```

Trong lúc bù có thể còn:

- Order `PENDING_CANCELLATION`.
- Payment authorization active.
- Inventory reservation active.
- Saga `COMPENSATING_PAYMENT` hoặc `COMPENSATING_INVENTORY`.

Một assertion “API trả 409/500, không còn order” có thể sai business model; order vẫn tồn tại để audit và compensation. Test nên đối chiếu **sau terminal state**:

| State | DB | External provider |
|---|---|---|
| `COMPENSATING_PAYMENT` | Saga đang bù, chưa completed | Payment có thể còn active |
| `COMPENSATING_INVENTORY` | Void đã xác nhận, release đang pending | Payment voided; inventory có thể còn reserved |
| `COMPENSATED` | Tất cả required compensations confirmed | Payment voided, reservation released |
| `MANUAL_REVIEW` | Có lỗi bù chưa xử lý | External state có thể còn dở dang |

**Điểm cốt lõi:** không set `COMPENSATED` chỉ vì ghi command `VoidPayment` vào outbox. Phải có participant confirmation và business state tương ứng.

## 27. Data consistency: response, read replica và cache

Một test đọc DB qua **read replica** có replication lag có thể không thấy row ngay sau write, dù primary đã commit. Nếu contract là `read-your-writes` qua API, test phải kiểm tra API hoặc storage path theo cơ chế bảo đảm consistency ấy. Nếu không có guarantee, cần eventual semantics rõ.

### Ba nguồn đọc khác nhau

| Đọc ở đâu | Có thể trả gì? | Cách assert |
|---|---|---|
| Primary PostgreSQL | Latest committed data theo isolation | Synchronous readback |
| Read replica | Dữ liệu trễ | Poll trong consistency budget, kiểm tra replication |
| Redis/cache | Dữ liệu stale hoặc chưa invalidated | API read path, version/TTL |
| Elasticsearch/search index | Eventually indexed | Await matching document/version |
| Consumer projection DB | Eventually updated | Await source event ID |

Một API `POST` thành công nhưng `GET` ngay lập tức trả 404 có thể là bug nếu contract yêu cầu read-your-writes; hoặc được chấp nhận nếu API nêu rõ eventual read model. Không tự đoán.

### Cache invalidation phải kiểm tra bằng client thật

`verify(cache).evict(orderId)` chỉ chứng minh lời gọi method. Nếu bug cache key sai hoặc Redis TTL không được cập nhật, GET vẫn có thể trả stale data. Test nên:

1. Seed version cũ của order vào cache qua đường thật.
2. Update order qua API.
3. GET theo read path cần xác minh.
4. Assert trả version mới/theo eventual consistency contract.
5. Query DB để biết nguồn chính đã commit.

## 28. Phép so dữ liệu: semantic equality thay vì so raw string

Không phải mọi field cần `isEqualTo` byte-for-byte.

| Dữ liệu | Rủi ro | So sánh nên dùng |
|---|---|---|
| `BigDecimal` | `250000.0` vs `250000.00` khác scale | `isEqualByComparingTo` nếu contract không yêu cầu scale |
| `Instant`/`OffsetDateTime` | Offset khác biểu diễn cùng instant | `toInstant()` và precision phù hợp |
| UUID | Chữ hoa/thường, representation | Parse UUID rồi so identity |
| JSON object | Field order không có ý nghĩa | `JsonNode`/JSONPath |
| JSON array | Order có thể có nghĩa | Chọn ordered/unordered theo contract |
| Database timestamp | Microseconds vs Java nanoseconds | Contract precision |
| Error messages | Localization biến đổi | Stable `error.code` |
| HTTP headers | Dynamic Date/Request-ID | Assert fields có nghĩa |
| Kafka records | Offset thay đổi khi republish | `eventId` và payload schema |

### Đừng chuẩn hóa quá mức

Nếu contract **yêu cầu** currency scale 2 hoặc order line items sorted, test phải assert. Nếu API wire timestamp bắt buộc ISO UTC với `Z`, snapshot string tại serialization boundary cũng có ý nghĩa. Dùng semantic comparison cho dữ liệu không có ý nghĩa formatting; dùng strict comparison cho formatting **được công bố**.

### Canonical amounts

```java
BigDecimal responseTotal = new BigDecimal(
    responseJson.path("total").asText()
);

BigDecimal dbTotal = (BigDecimal) row.get("total_amount");

assertThat(responseTotal)
    .isEqualByComparingTo(dbTotal);
assertThat(dbTotal)
    .isEqualByComparingTo("250000.00");
```

Nếu chỉ so response với DB mà cả hai đều sai cùng một giá trị, test vẫn xanh. Cần **oracle độc lập** từ fixture/contract, ngoài cross-layer equality.

## 29. Bằng chứng tương quan: operationId, eventId, requestId

Không nên lấy row “mới nhất”:

```sql
SELECT * FROM orders ORDER BY created_at DESC LIMIT 1;
```

Parallel CI, async processing, clock precision và concurrent requests khiến kết quả không đáng tin. Mỗi scenario cần IDs riêng:

| Định danh | Vai trò |
|---|---|
| `requestId` | Một HTTP attempt |
| `operationId`/idempotency key | Một logical user operation |
| `orderId` | Domain entity |
| `eventId` | Một logical event, giữ ổn định qua redelivery |
| `correlationId` | Nối trace/logs xuyên hệ thống |
| `causationId` | Event/command sinh ra event tiếp theo |
| `providerReference` | Đối soát state bên ngoài |
| `sagaId` | Một workflow phân tán |

### Trace cùng operation

```text
HTTP request       operationId=K, requestId=R1
orders row         operationId=K, orderId=O1
outbox event       eventId=E1, aggregateId=O1, operationId=K
Kafka record       eventId=E1, key=O1
consumer inbox     consumer=projection, eventId=E1
projection row     orderId=O1, sourceEventId=E1
payment ledger     providerRef=A1, idempotencyKey=K:authorize
```

Có thể thêm test diagnostics in IDs khi failure, nhưng không log bearer tokens, payment card data, raw PII hoặc secrets.

## 30. Tránh tự làm test ô nhiễm bằng fixtures

### Không dùng dữ liệu cố định có khả năng đụng nhau

`orderId="O-1"` cho mọi tests có thể va chạm với chạy song song hoặc retained data. Dùng `UUID.randomUUID()` cho **identity**, còn expected **business values** (quantity, price, status) nên cố định để dễ kiểm tra.

### Lưu ý seed transaction

Nếu JUnit `@Transactional` seed product nhưng chưa commit, HTTP server thread không thấy sản phẩm; test fail bất thường. Seed bằng transaction đã commit hoặc `TransactionTemplate`/`@Sql` với lifecycle rõ ràng.

### Cleanup sau async workers

Không xóa order/outbox trước khi consumer xong; event muộn có thể tự tạo row “mồ côi”. Test nên chờ terminal state và dừng consumers khi dọn schema. Với Testcontainers riêng test, container teardown xử lý isolation nhưng phải cân nhắc session/port và Spring context reuse.

### Reset WireMock đúng scope

`payment.resetAll()` xóa stubs và request journal. Nếu test classes chạy song song cùng WireMockServer, reset có thể phá test khác. Chọn một server/test class hoặc isolation theo correlation và lifecycle được quản lý.

### Tránh mock nguồn bằng chứng muốn kiểm tra

Nếu mục tiêu là PostgreSQL commit, đừng `@MockitoBean OrderRepository`. Nếu mục tiêu là HTTP Payment adapter, đừng `@MockitoBean PaymentGateway`. Mock chỉ boundary **ngoài phạm vi chứng minh**; mô tả rõ phạm vi còn lại.

## 31. Assertion helpers không nên che bằng chứng

Một helper tốt làm rõ ý định:

```java
void assertCommittedOrder(
        UUID orderId,
        UUID tenantId,
        BigDecimal expectedTotal) {

    Map<String, Object> row = jdbc.queryForMap(
        """
        SELECT tenant_id, total_amount, status
          FROM orders
         WHERE order_id = ?
        """,
        orderId
    );

    assertThat(row.get("tenant_id")).isEqualTo(tenantId);
    assertThat((BigDecimal) row.get("total_amount"))
        .isEqualByComparingTo(expectedTotal);
    assertThat(row.get("status")).isEqualTo("CONFIRMED");
}
```

Nhưng helper kiểu `assertSuccess()` chỉ gọi `assertThat(count).isPositive()` che toàn bộ ý nghĩa. Helper tốt:

- Dùng ID cụ thể.
- In thông tin expected/actual có ích khi fail.
- Không mutate state trong lúc assert.
- Không tự retry synchronous outcome để che race.
- Không dùng lại production code để tính oracle.
- Phân biệt `assertCommittedOrder`, `awaitProjection`, `assertNoPaymentEffect`.
- Không chứa `Thread.sleep` không có giải thích.

### Awaitility helper có giới hạn

```java
void awaitProjection(UUID eventId, UUID orderId) {
    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            Long count = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM order_projection
                 WHERE order_id = ?
                   AND source_event_id = ?
                """,
                Long.class,
                orderId, eventId
            );
            assertThat(count).isEqualTo(1L);
        });
}
```

Khi timeout, nên dump state của đúng eventId (outbox, inbox, DLT, consumer assignment) để phân biệt test môi trường hỏng với product bug. Không tăng timeout vô hạn thay vì tìm nguyên nhân.

## 32. Chọn ranh giới kiểm thử: slice, service, full context

| Test scope | Có gì thật? | Bằng chứng hợp lệ | Chưa chứng minh |
|---|---|---|---|
| Controller unit / `@WebMvcTest` | MVC mapping, validation | HTTP status/body với mocked service | Transaction/DB/provider |
| `@DataJpaTest` + PostgreSQL | JPA/repository/SQL | Mapping, constraint, query, transaction | Full API, Kafka, HTTP provider |
| `@SpringBootTest` service+DB | Spring services, DB | Business transaction/outbox | TCP server nếu không RANDOM_PORT |
| `@SpringBootTest(RANDOM_PORT)` + DB | HTTP server, service, DB | Response ↔ committed state | Provider/broker nếu mocked |
| Full integration + WireMock | HTTP provider adapter thật tới stub | Request/retry/status mapping | Provider production semantics |
| Full integration + Kafka TC | Broker/listeners thật | Publish/consume/offset + downstream DB | Multi-broker topology nếu chỉ một broker |
| End-to-end staging/sandbox | Nhiều dịch vụ triển khai thật | Contract vận hành thực tế hơn | Tuyệt đối không bảo đảm mọi failure window |

Không chọn full context cho mọi tình huống nhỏ nếu test repository slice đã đủ oracle. Nhưng với tiêu đề bài này, cần ít nhất một test **đối chiếu từ response sang database và tác dụng phụ thực** để chứng minh kỹ năng xuyên boundary.

## 33. Failure injection để kiểm tra bằng chứng sau sự cố

Mỗi fault làm rõ một bất biến:

| Fault window | Có thể xảy ra | Assertion cần có |
|---|---|---|
| Trước DB transaction | Validation/security reject | Không row/intent/provider call |
| Sau `INSERT orders` trước commit | Transaction rollback | Orders/outbox/stock rollback cùng |
| Sau commit trước HTTP response | Client mất response | DB vẫn một order, retry replay |
| Sau outbox commit trước publish | Pending event | Relay restart phát event |
| Sau Kafka producer ACK trước mark published | Duplicate publish | Consumer effect vẫn một lần |
| Sau consumer DB commit trước offset commit | Record replay | Inbox dedupe, projection không double |
| Sau provider success trước local persist | Outcome unknown | Reconcile same key, không double authorization |
| Khi Saga compensation provider fail | Partial compensated | Không mark terminal success |
| Read model cập nhật chậm | Eventual consistency | Await trong deadline, không che synchronous inconsistency |

### Kiểm soát lỗi đúng chỗ

Dùng test hooks/latches ở ranh giới transaction, WireMock fault/timeout, Toxiproxy cho network hoặc stop/restart listener theo contract. `Thread.sleep(200)` không chứng minh crash xảy ra đúng failure window. Nếu fault injection thực tế không kích hoạt, test phải fail/blocked; không ghi nhận PASS.

### Khi test môi trường bị lỗi

Docker daemon unavailable, migration lỗi, Kafka listener chưa assigned hoặc WireMock port conflict là **test setup failure**, không phải bằng chứng product business logic sai. Phân loại rõ trong CI report.

## 34. Điều tra false green và false red

| Triệu chứng | Khả năng xảy ra | Cách xác minh |
|---|---|---|
| Test 201 PASS nhưng order không có | Chỉ assert HTTP | JDBC readback theo response ID |
| Test 201 PASS nhưng payment gọi hai lần | Không assert side effect | Provider ledger/journal theo key |
| Test 400 PASS nhưng outbox có row | Mutation trước validation | Assert negative write set |
| Test đếm row >0 PASS dù không tạo mới | Dữ liệu fixture cũ | Filter operationId/test namespace |
| Test DB pass nhưng Kafka event chưa tới | Mới kiểm tra outbox | Broker + consumer projection |
| Test Kafka consumer PASS dù projection thiếu | Chỉ thấy listener invoked/offset | Query projection + inbox |
| Test thỉnh thoảng 404 sau 201 | Read replica lag/response trước commit | Xem consistency contract & source |
| Test fail vì `250000.0 != 250000.00` | BigDecimal scale | Semantic compare hoặc contract scale |
| Test fail vì timestamp offset khác | Cùng instant nhưng biểu diễn khác | Compare `toInstant()` |
| Test fail khi chạy parallel | Shared key/server/journal/reset | Per-test isolation và correlation |
| Test pass với `@Transactional` nhưng server row lưu lại | Rollback khác thread | Cleanup đúng boundary |
| Test poll mãi không xong | Consumer not assigned, DLT, missing outbox | Inspect lifecycle/offset/DB |
| Test luôn thấy entity đúng | First-level JPA cache | Fresh connection/JdbcTemplate readback |
| Test verify mocked adapter | Không có HTTP/network thật | WireMock và adapter thực |
| Test đếm Kafka records bằng 1 rồi fail | At-least-once transport replay | Assert logical event and one business effect |

**Đọc assertion như một lập luận:** “Vì X, Y, Z được xác minh từ các nguồn độc lập, ta có thể kết luận W.” Nếu chỉ có một status code mà kết luận “mọi side effects đã đúng” thì lập luận thiếu tiền đề.

## 35. Case study: 201 Created nhưng fulfillment không nhận event

### Hiện tượng

Checkout endpoint trả 201, order row tồn tại. Nhưng service fulfillment không tạo shipment. Nguyên nhân có thể:

- Order commit thành công nhưng publish trực tiếp Kafka fail; không có outbox.
- Có outbox nhưng relay không publish.
- Kafka nhận record nhưng consumer group chưa assigned.
- Consumer deserialize fail và gửi DLT.
- Consumer xử lý nhưng projection transaction rollback.
- Consumer commit offset trước khi ghi DB rồi crash.
- Event payload thiếu tenant/orderId hoặc schema không tương thích.

### Chia nhỏ bằng chứng

```mermaid
flowchart TD
    A["HTTP 201"] --> B{"Order row committed?"}
    B -->|"No"| X["API/transaction contract bug"]
    B -->|"Yes"| C{"Outbox row present?"}
    C -->|"No"| Y["Missing durable intent"]
    C -->|"Yes"| D{"Kafka record E visible?"}
    D -->|"No"| R["Relay/publish failure"]
    D -->|"Yes"| F{"Consumer inbox/projection?"}
    F -->|"No"| G["Listener/deserialize/DLT/DB failure"]
    F -->|"Yes"| H["Full evidence chain satisfied"]
```

Cần định danh `eventId=E` xuyên các hệ thống. Nhìn một log “published event” mà không có broker ACK hoặc DB state không đủ. Hãy lấy readback đúng boundary: orders, outbox, topic/group, inbox, projection.

### Nâng cấp regression test

Tạo event E có tên riêng cho test; kiểm tra synchronous order/outbox sau 201; chờ Kafka consumer projection; nếu fail, report last known boundary. Một test tốt không chỉ phát hiện lỗi mà còn thu hẹp “mất tại hop nào”.

## 36. Case study: HTTP 504 nhưng payment đã authorize

### Diễn tiến

1. Client gửi `POST /orders` key K.
2. Payment provider nhận `Authorize(K)`, tạo authorization A1.
3. Response từ provider mất; app không biết kết quả.
4. API trả timeout hoặc status pending.
5. Client retry key K.

### Assertion sai

`assert HTTP 504; assert provider authorization count == 0`.

### Assertion đúng theo contract an toàn

- Trong provider fake ledger có A1 nếu fault injection mô phỏng success-then-lost-response.
- Application giữ durable `OUTCOME_UNKNOWN`/reconciliation intent, không kết luận thất bại chắc chắn.
- Retry dùng cùng key K hoặc query provider K.
- Sau recovery, order có một authorization reference A1.
- Không tạo A2; response cuối phản ánh trạng thái đã xác minh.
- Nếu Saga không thể reconcile, vào trạng thái chờ/manual review thay vì mark `COMPLETED` hoặc `COMPENSATED` sai.

Đây là minh họa vì sao **response lỗi không đủ để suy ra không có side effect**, và vì sao test phải có provider state ngoài request journal.

## 37. Bài thực hành: lập evidence matrix cho API tạo đơn

**Bối cảnh:** Spring Boot có REST endpoint, PostgreSQL, transactional outbox, Kafka consumer cập nhật projection, Payment adapter qua HTTP. Test dùng JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers và WireMock có trạng thái giả lập thích hợp.

### Bài A — Happy path

**Given:** tenant T, product P giá 125000 VND, quantity 2, payment authorize thành công.

**When:** gửi POST với `Idempotency-Key=K`.

**Then:**

- Response `201`, `Location` khớp ID, body total 250000 VND.
- PostgreSQL có đúng một order O thuộc T/P, quantity 2, total 250000.
- Một outbox intent `OrderCreated(E)` tương ứng O.
- Payment provider có authorization đúng amount và key.
- Sau relay/consumer: projection của E tồn tại và đúng order ID/status.
- Không có row/effect thừa cho cùng K.

### Bài B — Validation failure

**Given:** quantity âm.

**When:** POST cùng auth hợp lệ.

**Then:** 400/422 code rõ; không order, không outbox, không payment call. Nếu kết quả có async behavior, xác minh absence sau terminal boundary.

### Bài C — Duplicate request

**Given:** K/P đã hoàn thành.

**When:** retry cùng K/P và thêm concurrent requests cùng key.

**Then:** một order, một logical payment authorization, một logical domain event; responses đúng replay/in-progress policy.

### Bài D — Payload mismatch

**Given:** K/P1 đã tạo order với quantity 2.

**When:** K/P2 với quantity 3.

**Then:** conflict; order P1 không đổi, không thêm outbox/provider effect.

### Bài E — Kafka replay

**Given:** `OrderCreated(E)` đã ghi projection.

**When:** deliver cùng E lần hai (có thể broker offset khác).

**Then:** consumer inbox chỉ một marker; projection effect một lần; group offset tiến theo policy.

### Bài F — Payment timeout sau khi thành công

**Given:** fake provider ghi authorization A1 rồi làm mất response.

**When:** client/app retry theo key K.

**Then:** reconciliation tìm A1; không tạo A2; persisted order/provider reference nhất quán.

### Bài G — Rollback giữa transaction

**Given:** inject fault sau insert order và trước commit outbox.

**When:** use case thất bại.

**Then:** không còn order/stock reservation/outbox cùng operation; không external effect nếu contract cấm gọi ngoài trước commit.

### Bài H — Saga compensation

**Given:** shipping fail sau inventory reserved và payment authorized.

**When:** orchestrator bù.

**Then:** trước terminal state còn intermediate evidence; sau `COMPENSATED`, DB state, payment void và inventory released khớp; nếu compensation fail, `MANUAL_REVIEW` thay vì false success.

### Phiếu bằng chứng

| Boundary | Expected | Probe | Thời điểm |
|---|---|---|---|
| HTTP | Status, body, Location | TestRestTemplate + Jackson | Sau response |
| Domain DB | Order/amount/status | JDBC query theo orderId | Sau commit |
| Side-effect intent | Outbox/job có hoặc không | JDBC query theo operationId | Sau commit |
| Payment adapter | Request/headers đúng | WireMock journal | Sau HTTP step |
| Payment outcome | Authorization/void thật trong fake ledger | Query provider by key | Sau provider completion |
| Kafka publish | Record E | Broker consumer/metadata | Eventually |
| Kafka processing | Projection/inbox | DB readback | Sau listener commit |
| Failure cleanup | Không partial writes | Query tất cả write tables | Sau rollback |
| Idempotency | Một logical effect | Unique operation rows + provider | Sau retry/terminal |
| Compensation | Đúng eventual state | Saga DB + participant state | Sau completion |
| CI diagnostics | Correlation IDs + errors không nhạy cảm | JUnit report/logs | Khi fail |

**Tiêu chí đạt:** ít nhất một test xuyên HTTP thật → PostgreSQL commit → outbox và một side-effect boundary thật; kèm một negative test chứng minh không có effect sai. Nếu sản phẩm dùng Kafka, thêm consumer/projection assertions thay vì chỉ verify publish method.

## 38. Checklist review trước khi merge

- [ ] Scenario có contract rõ cho status, body, state và side effects?
- [ ] Expected value độc lập với business implementation, không gọi lại production calculation?
- [ ] Response được kiểm tra status **cụ thể**, schema, headers và business values?
- [ ] ID từ response được dùng để đối chiếu row thuộc đúng tenant/request?
- [ ] DB readback là committed state, không chỉ entity trong JPA cache?
- [ ] Không suy transaction test thread rollback HTTP server/listener/provider?
- [ ] Có assertion tổng write set và constraints, không chỉ một row?
- [ ] Positive path có source-of-truth amount, status, currency và invariant?
- [ ] Negative 400/403/409 path không tạo order/outbox/payment effect trái contract?
- [ ] Absence assertion async có terminal boundary/deadline rõ, không chỉ query tức thời?
- [ ] Có phân biệt call invocation, transport acceptance và business completion?
- [ ] WireMock journal test đúng request/headers, provider fake ledger hoặc sandbox kiểm tra effect?
- [ ] Retry có thể tạo nhiều transport attempts nhưng business effect chỉ một theo contract?
- [ ] Outbox intent và Kafka publish không bị đánh đồng?
- [ ] Producer ACK khác consumer DB commit và group offset commit?
- [ ] Kafka replay/at-least-once được kiểm tra bằng eventId/inbox/projection?
- [ ] DLT/failure isolation không bị tính thành business success?
- [ ] Synchronous boundary được assert ngay, không che bằng Awaitility?
- [ ] Eventual projection được await theo condition và deadline phù hợp?
- [ ] Saga compensation chỉ terminal khi participant effects đã xác nhận?
- [ ] HTTP 5xx/timeout không bị mặc định là no side effects?
- [ ] Idempotency key, operationId, eventId và provider reference có correlation xuyên boundary?
- [ ] BigDecimal, timestamp, UUID, JSON được so theo semantics contract?
- [ ] Tests tách data bằng tenant/UUID/topic/group/schema, không dựa “latest row”?
- [ ] WireMock reset không phá tests song song và không che extra requests?
- [ ] Cleanup diễn ra sau khi jobs/listeners đạt terminal state?
- [ ] Fault injection thật sự kích hoạt và có evidence đúng failure window?
- [ ] PostgreSQL/Kafka Testcontainers thật được dùng nếu test tuyên bố kiểm chứng những boundary ấy?
- [ ] CI khám phá và chạy required IT, không âm thầm skip?
- [ ] Failures có diagnostics theo operationId, không log secrets/PII?

## 39. Câu hỏi tự kiểm tra

**1. Vì sao HTTP 201 chưa đủ chứng minh tạo đơn thành công?** Vì response có thể được tạo trước commit, sai body, không ghi durable state, hoặc thiếu side effects bắt buộc.

**2. Nếu response.total bằng db.total thì đã chứng minh đúng giá chưa?** Chưa; cả hai có thể cùng sai. Cần oracle độc lập từ fixture/contract.

**3. `verify(repository.save)` có phải evidence DB commit không?** Không. Nó chỉ chứng minh method được gọi trong test sử dụng mock/spy.

**4. JDBC đọc từ fresh connection có ích gì?** Giúp xác minh trạng thái sau commit và tránh first-level persistence context cache.

**5. `@Transactional` trên JUnit rollback được Kafka listener/HTTP server khác thread không?** Không. Chúng có transaction độc lập.

**6. Kiểm tra không có order ngay sau 202 có đủ chứng minh không có effect không?** Không nếu worker chưa chạy; cần terminal state/deadline và durable intent assertions.

**7. Vì sao request journal không đồng nghĩa payment authorization?** Vì đã gửi HTTP không đảm bảo provider tạo/commit effect; cần ledger/query outcome.

**8. At-least-once Kafka có bắt buộc record chỉ xuất hiện một lần không?** Không. Giao lại có thể hợp lệ; business effect và inbox phải tránh duplicate.

**9. Kafka producer ACK chứng minh consumer xử lý thành công chưa?** Chưa. Nó chỉ thuộc boundary producer/broker.

**10. Group committed offset có chứng minh projection đã commit không?** Không. Có thể auto-commit/error handler; phải đối chiếu DB.

**11. Vì sao outbox row quan trọng sau 201?** Nó chứng minh intent publish được lưu bền vững cùng business transaction, nếu thiết kế dùng transactional outbox.

**12. Khi 5xx sau payment timeout, có thể assert không charge không?** Không nếu outcome unknown; cần reconciliation theo key/provider reference.

**13. Khi nào Awaitility là phù hợp?** Khi contract eventual consistency: Kafka projection, async job, compensation, chứ không để che synchronous commit bug.

**14. Vì sao filter SQL theo operationId tốt hơn đếm mọi row?** Tránh dữ liệu test trước/song song làm false green.

**15. `BigDecimal("250000.0")` và `BigDecimal("250000.00")` khác scale có luôn là bug không?** Không nếu contract chỉ quan tâm giá trị; dùng compareTo/assert semantics phù hợp.

**16. Response, DB và provider đều có một orderId giống nhau nhưng provider amount sai; test đã pass được không?** Không. Phải assert từng field business độc lập, không chỉ correlation ID.

**17. DLT có nghĩa event xử lý nghiệp vụ thành công không?** Không. Nó có thể chỉ là cách ly record lỗi.

**18. Saga state `COMPENSATING` có thể được gọi `COMPENSATED` chưa?** Chưa. Phải chờ confirmation của mọi action bù cần thiết.

**19. Một test controller dùng mock gateway có chứng minh HTTP provider adapter không?** Không. Cần adapter thật gọi HTTP stub/socket.

**20. Câu hỏi trung tâm khi đọc một bộ integration assertions là gì?** **Mỗi kết luận đang dựa trên evidence nào, evidence ấy thuộc boundary nào, và có điều gì chưa được chứng minh nhưng test đang ngầm giả định hay không?**

**Kết luận:** Đối chiếu HTTP response với **trạng thái dữ liệu đã commit** và **tác dụng phụ nghiệp vụ** là nền tảng của kiểm thử tích hợp đáng tin cậy. Một response xanh không thay thế database readback; một lời gọi method không chứng minh external effect; broker ACK không chứng minh consumer completion; response lỗi không bảo đảm chưa có side effect. Hãy xác định oracle độc lập, completion boundary rõ, correlation ID xuyên các hệ thống, positive và negative invariants, rồi thu thập evidence đúng tại PostgreSQL, Kafka, HTTP provider và read model. Với JUnit, Spring TestContext, Testcontainers, WireMock, fixture cô lập và Awaitility có giới hạn, bộ test sẽ phát hiện các sai lệch mà assertions chỉ nhìn status code thường bỏ sót, đồng thời cung cấp bằng chứng đủ chính xác để điều tra trong CI.
