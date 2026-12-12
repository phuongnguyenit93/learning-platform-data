# Retry, backoff và số lần gọi thực tế

## 1. Vấn đề: “retry ba lần” nghĩa là bao nhiêu HTTP requests?

Một Order Service gọi Inventory qua HTTP để giữ hàng. Trong lần gọi đầu, Inventory trả `503 Service Unavailable`; lần sau cũng 503; lần tiếp theo trả `201 Created`. Bài test unit xác nhận `InventoryClient.reserve()` được gọi một lần, nhưng nhật ký Inventory lại ghi **ba HTTP requests**. Một developer khác cấu hình `maxAttempts=3` và mô tả “thử lại ba lần”, trong khi thực tế có **một lần gọi ban đầu + hai lần retry**. Trên CI, sự nhầm lẫn này gây test flaky, kéo dài latency và có thể tạo hai reservation nếu mỗi attempt sinh idempotency key mới.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc ngoài bằng **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**. Bài ở chương **HTTP client và dịch vụ ngoài** tập trung vào **retry, backoff và số lần gọi thực tế**: không chỉ kiểm tra kết quả cuối mà còn xác minh **bao nhiêu HTTP attempts đã đi qua network, vào lúc nào, với headers/body/key gì và để lại side effect nào**.

Sau bài học, bạn có thể:

- Phân biệt **call logic**, **attempt**, **retry**, **subscription**, **redirect** và **physical HTTP request**.
- Cấu hình và kiểm tra `maxAttempts`, `maxRetries`, backoff cố định/hàm mũ, jitter và `Retry-After`.
- Phân loại HTTP 4xx/5xx và lỗi DNS/TCP/TLS/timeout theo chính sách retry thực của client.
- Dùng WireMock/MockWebServer trên port thật để đếm request mà server thực nhận, thay vì chỉ `verify(mockClient).call()`.
- Viết kiểm thử cho `WebClient` với Reactor `Retry`, `RestClient` với Spring Retry và tầng retry do framework khác quản lý.
- Chứng minh **idempotency** qua nhiều attempts và đối soát side effects ở PostgreSQL/Kafka/Inventory.
- Chẩn đoán retry storm, retry lồng nhau, context cache, timeout và state còn sót trên CI.

**Quy tắc kiểm thử:** một bài test retry đáng tin cần xác định trước **đường kết nối nào đang chạy thật**, **số lần gọi ở ranh giới nào** và **kết quả nghiệp vụ cuối**. Một lần gọi Java method không nhất thiết tương đương một HTTP request.

## 2. Ví dụ xuyên suốt: Order → Kafka → Inventory

Giả sử API nhận `POST /orders`, tạo order `PENDING` và outbox row trong một PostgreSQL transaction. Publisher gửi `order.created` tới Kafka. Reservation consumer gọi `POST /reservations` của Inventory qua WebClient/RestClient:

```mermaid
flowchart LR
    API["Order HTTP API"] --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> K[("Kafka broker")]
    K --> CON["ReservationConsumer"]
    CON --> R["HTTP retry policy"]
    R --> HC["WebClient / RestClient"]
    HC --> INV["Inventory service hoặc HTTP stub"]
    CON --> DB
```

Hợp đồng minh họa (không phải tiêu chuẩn áp dụng cho mọi Inventory):

| Tình huống | Request | Response | Hành vi của Order |
| --- | --- | --- | --- |
| Hàng còn | `POST /reservations` với operation key | `201` + `reservationId` | Chuyển order sang `CONFIRMED` |
| Inventory quá tải tạm | Cùng request | `503` | Có thể retry theo policy |
| Inventory rate-limit | Cùng request | `429` với `Retry-After` | Retry có giới hạn nếu policy hỗ trợ |
| Body thiếu SKU/quantity sai | Request không hợp lệ | `400` | **Không** retry lỗi validation |
| Operation key trùng | Gửi lại cùng key | Kết quả cũ hoặc `409` theo contract | Không tạo hai reservation |
| Socket timeout sau khi request tới provider | Có thể đã được xử lý | **Không có HTTP response hoàn chỉnh** | Không biết chắc business effect; cần idempotency/reconciliation |

Ví dụ request:

```http
POST /reservations HTTP/1.1
Host: inventory.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-order-42
X-Correlation-ID: it-order-42

{"orderId":"order-42","sku":"BOOK-001","quantity":2}
```

Response thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-73","status":"RESERVED"}
```

Trong bài test, Inventory có thể được thay bằng **WireMock HTTP server mở cổng thật** để kiểm soát chuỗi 503→503→201. Cách đó kiểm tra HTTP client serialization, request transport và retry, **không chứng minh provider production đang triển khai thật**. Với full-flow integration, kết hợp Kafka/PostgreSQL Testcontainers và kiểm tra trạng thái order đã commit sau khi consumer xử lý.

## 3. Thuật ngữ: attempt, retry và request thực

Để không nhầm trong code review, hãy dùng từ cụ thể:

| Khái niệm | Định nghĩa | Điều có thể được đếm |
| --- | --- | --- |
| Logical operation | Ý định nghiệp vụ “giữ hàng cho order X” | Một operation key xuyên các attempts |
| Method invocation | Lời gọi `reserve(order)` từ service | Một lời gọi có thể phát nhiều HTTP attempts |
| HTTP attempt | Một lần thử thực thi HTTP exchange theo policy | Có thể fail trước khi gửi hết bytes |
| Retry | Lần thử bổ sung sau attempt thất bại | Không bao gồm lần đầu theo cách hiểu thường dùng |
| Physical HTTP request | Request đã đến server/proxy và được ghi nhận | Bằng chứng bằng request journal/access log |
| Redirect | Client nhận 3xx rồi gọi URL tiếp | Có thể tạo thêm requests dù retry policy không kích hoạt |
| Subscription | Kích hoạt một reactive `Mono/Flux` | Resubscribe có thể tái thực hiện HTTP call |
| Broker redelivery | Kafka giao lại một event | Có thể tạo **một logical operation mới ở consumer** nếu không dedupe |

### 3.1. Max attempts khác max retries

Với một policy thường gặp:

\[
\text{Tổng attempts tối đa} = 1 + \text{Số retries tối đa}
\]

| Cấu hình và semantics | Tổng attempts tối đa | Số retries tối đa |
| --- | ---: | ---: |
| `maxAttempts = 1` | 1 | 0 |
| `maxAttempts = 3` | 3 | 2 |
| `Retry.max(2)` của Reactor | 3 subscriptions/attempts *nếu mỗi subscription tạo một HTTP request* | 2 |
| `Retry.backoff(3,...)` của Reactor | 4 subscriptions/attempts theo cùng điều kiện | 3 |

**Quan trọng:** `maxAttempts` của Spring Retry thường tính cả lần đầu; `maxRetries` hoặc `Retry.max(n)` của Reactor là số lần resubscribe **sau** lần đầu. Đây là semantics ở tầng **retry engine**. Nếu một subscription không tới server do connect failure, request journal có thể ghi **ít hơn attempts**. Nếu redirect, auth challenge, proxy hoặc client library có retry nội bộ, số request ở server có thể **nhiều hơn số retries ở tầng business**.

### 3.2. Bảng thử ba responses

```text
Operation key: reserve-order-42

Attempt 1: POST /reservations -> HTTP 503
    backoff 100 ms
Attempt 2: POST /reservations -> HTTP 503
    backoff 200 ms
Attempt 3: POST /reservations -> HTTP 201

Một lần gọi ReserveService.reserve(order-42)
Hai retries, ba HTTP requests mà Inventory mock server nhận.
```

Một test assert `verify(inventoryClient).reserve(...)` đúng **một** lần có thể hoàn toàn đúng ở service layer, nhưng chưa cung cấp bằng chứng về số request HTTP. Nếu policy yêu cầu ba physical requests, đếm tại server/proxy hoặc instrument network adapter theo request ID, không chỉ đếm method call của service.

## 4. Retry có ý nghĩa khi nào?

Retry giúp vượt qua lỗi **tạm thời**, nhưng có thể làm tình huống xấu đi nếu lỗi không hồi phục, request tạo side effect không idempotent, hoặc mọi client retry đồng thời.

| Trường hợp | Có nên retry tự động? | Điều kiện cần |
| --- | --- | --- |
| HTTP 503 tạm thời | Thường có, nếu contract cho phép | Backoff, giới hạn attempts, idempotency |
| HTTP 502/504 qua gateway | Tùy policy | Biết request trước có thể đã tới provider |
| HTTP 429 rate limit | Có thể | `Retry-After`, quota/budget rõ |
| HTTP 500 | Chỉ nếu được phân loại transient | Không mặc định retry mọi 500 |
| HTTP 400 sai body | Thường không | Sửa request, không lặp dữ liệu sai |
| HTTP 401 token hết hạn | Không retry mù quáng cùng token | Refresh token có kiểm soát, giới hạn |
| HTTP 403 thiếu quyền | Không | Sửa authorization/config |
| HTTP 404 | Thường không | Ngoại lệ: resource eventually available nếu contract nói rõ |
| HTTP 409 | Không theo mặc định | Có thể retry riêng cho optimistic concurrency với điều kiện re-read/recompute |
| DNS lookup fail | Tùy phân loại transient | Deadline, endpoint policy; không mask cấu hình sai |
| TCP connection refused | Có thể transient | Backoff; xem host/port đúng chưa |
| Read timeout | Có thể request đã xử lý | Idempotency/reconciliation bắt buộc cho write |
| TLS trust/hostname failure | Không retry mù quáng | Cấu hình certificate, truststore, SAN |
| Invalid JSON response | Không tự động | Contract mismatch có thể persistent |

**Retry decisions phải dựa vào contract và khả năng lặp an toàn**, không chỉ dựa vào HTTP method. `GET` thường idempotent về semantics HTTP, nhưng test vẫn cần giới hạn retry và quan tâm quota. `POST` có side effect có thể retry an toàn khi provider hỗ trợ `Idempotency-Key` đúng ngữ nghĩa; chỉ gửi header không tự bảo đảm provider thực sự dedupe.

### 4.1. “Retry mọi Exception” là một lỗi thiết kế

```java
// Phản ví dụ: lặp lại cả validation/auth/serialization errors.
return callInventory()
    .retryWhen(Retry.max(5));
```

Tất cả exceptions đều có thể bị retry nếu không có filter phù hợp. Kết quả là 400 liên tục tạo sáu lần gọi, tăng tải và kéo dài lỗi không thể tự hồi phục. Cần phân loại response/transport errors rồi filter cụ thể; còn lỗi nghiệp vụ có tính vĩnh viễn phải thoát sớm.

### 4.2. Một lỗi thành công muộn có thể nguy hiểm hơn lỗi nhanh

Giả sử Inventory đã commit reservation nhưng mất response ở đường mạng. Client thấy timeout, retry cùng operation. Nếu key khác lần đầu hoặc provider không dedupe, request thứ hai có thể giữ hàng lần nữa. Vì vậy **không nhận response** không có nghĩa **provider không nhận request**.

## 5. Chính sách retry: số lần, thời gian và giới hạn tổng

Một retry policy hữu ích cần định nghĩa ít nhất:

1. **Retryable condition:** lỗi/status nào được retry, lỗi nào không.
2. **Maximum attempts:** giới hạn toàn operation, tính cả lần đầu.
3. **Backoff:** đợi bao lâu trước mỗi lần tiếp theo.
4. **Jitter:** phân tán requests khi nhiều clients lỗi cùng lúc.
5. **Per-attempt timeout:** một HTTP exchange được chờ bao lâu.
6. **Overall deadline/budget:** cả operation được phép kéo dài bao lâu.
7. **Idempotency:** key/side effect khi retry write.
8. **On-exhaustion behavior:** trả domain error, schedule retry qua Kafka, đánh dấu `PENDING_RETRY` hay dead-letter theo contract.

Với fixed delay `d` và tổng số attempts `N`, thời gian backoff tối đa (chưa tính jitter/timeout/request processing):

\[
T_{\text{backoff}} = (N-1)\,d
\]

Với exponential backoff có initial delay `d_0`, multiplier `m`, cap `d_{\max}`:

\[
d_i = \min(d_{\max},\,d_0 m^{i-1}),\quad i=1,\ldots,N-1
\]

Tổng latency gần đúng:

\[
T_{\text{total}} \approx \sum_{j=1}^{N} T_{\text{attempt},j}
 + \sum_{i=1}^{N-1} d_i
\]

Đây là công thức **xấp xỉ**: connection pool, scheduling, jitter, network queue, server `Retry-After` và request cancellation có thể làm thời gian thực khác.

### 5.1. Ví dụ maxAttempts=4

Giả sử mỗi attempt có timeout 1 giây, exponential delays 100 ms, 200 ms, 400 ms, không jitter:

| Attempt | Kết quả giả định | Delay trước attempt đó |
| --- | --- | --- |
| 1 | 503 hoặc timeout | 0 ms |
| 2 | 503 hoặc timeout | 100 ms |
| 3 | 503 hoặc timeout | 200 ms |
| 4 | 503 hoặc timeout | 400 ms |

Nếu cả bốn attempts đều tiêu tốn 1 giây, operation có thể mất khoảng **4,7 giây** (không kể overhead), mặc dù client đặt “timeout 1 giây”. `per-attempt timeout` **không** tương đương `overall deadline`. Đặt deadline tổng hoặc retry budget để request vào API không treo quá SLA.

### 5.2. Khi nào không retry ngay trong HTTP request thread?

Nếu luồng Order đã nhận `POST /orders` và ghi durable outbox, có thể ưu tiên trả `202 Accepted` rồi để worker retry với state/deadline/attempt count được lưu, thay vì giữ HTTP inbound request nhiều giây. Khi dùng Kafka retries, phải tránh **HTTP client retry + consumer retry + broker redelivery** tạo bội số attempts vô tình.

## 6. Backoff, jitter và Retry-After

**Fixed backoff** giữ nguyên delay. **Exponential backoff** tăng delay theo lần retry, thường có cap. **Jitter** thêm thành phần ngẫu nhiên để giảm khả năng hàng nghìn clients cùng gửi lại vào một thời điểm.

```mermaid
flowchart LR
    A["HTTP 503"] --> B{"Retryable và còn budget?"}
    B -->|Không| X["Propagate error / durable retry state"]
    B -->|Có| C["Tính delay: backoff + jitter + Retry-After policy"]
    C --> D["Đợi mà không chặn event loop"]
    D --> E["Gửi HTTP attempt tiếp theo"]
    E --> F{"Thành công?"}
    F -->|Có| G["Xử lý response + commit business state"]
    F -->|Không| B
```

### 6.1. Jitter và tính ổn định của test

Trong production, jitter thường hữu ích để giảm retry synchronization. Trong test, nếu muốn **assert chính xác khoảng cách**, dùng một chính sách deterministic (jitter=0 hoặc injectable scheduler/clock). Sau đó tách một test khác xác minh jitter nằm trong **khoảng cho phép**, không assert một số millisecond cố định.

Không áp `Thread.sleep(...)` lên Reactor Netty event loop để backoff; đó là blocking. Với WebClient/Reactor, dùng `retryWhen(Retry.backoff(...))` hoặc scheduler phù hợp để không chặn thread xử lý I/O. Với RestClient synchronous, sleeping/backoff trong worker thread có thể phù hợp với policy có giới hạn nhưng ảnh hưởng thread pool/latency.

### 6.2. Retry-After có hai dạng phổ biến

Server có thể gửi:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

hoặc:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2030 07:28:00 GMT
```

`Retry-After` có thể là số giây hoặc HTTP-date. Ở HTTP-date, cần dùng clock và timezone đúng, xử lý giá trị quá khứ, invalid, quá lớn hoặc vượt tổng deadline. Không tự giả định `Retry.backoff()` hoặc Spring Retry **tự đọc** header `Retry-After`; thường phải viết adapter/policy lấy header và quyết định delay theo contract.

Khi kết hợp local backoff với server advice, phải chọn quy tắc như `max(backoff, retryAfter)`, hoặc một policy khác có giới hạn tổng. Test `Retry-After: 3` không nên chờ 3 giây thật ở mọi case: tách test parser/decision thuần với test HTTP stub xác nhận header được nhận, rồi dùng scheduler/clock điều khiển được nếu cần kiểm tra timing.

### 6.3. Retry storm và client amplification

Giả sử API gateway retry 2 lần, Order adapter retry 3 lần và Kafka consumer retry 4 lần. Nếu các tầng retry lồng nhau một cách độc lập, cùng một business operation có thể tạo nhiều HTTP attempts hơn tưởng tượng. Khi các tầng mỗi tầng có tổng attempts 3, 4 và 5, upper bound lý thuyết có thể lên tới `3 × 4 × 5 = 60` downstream attempts trong những path thất bại, trước khi xét redirect hoặc redelivery bổ sung. Con số này là **upper bound lý tưởng hóa**, không phải kết quả bắt buộc; actual count phụ thuộc failures ở đâu và cơ chế nào kích hoạt.

Giảm amplification bằng cách sở hữu retry policy ở một tầng rõ, có **overall budget**, circuit breaker và idempotency; log metric theo operation key để thấy total attempts xuyên các tầng.

## 7. Đếm đúng ranh giới: mock method call khác HTTP request journal

Giả sử `OrderService` gọi:

```java
reservationClient.reserve(orderId, sku, quantity);
```

Với Mockito:

```java
verify(reservationClient, times(1))
    .reserve(orderId, sku, quantity);
```

Assertion này chỉ nói rằng **service đã gọi adapter interface một lần**. Nó không kiểm tra adapter có retry hay không, vì retry nằm **bên trong adapter**. Nếu adapter bị mock, test càng không chạy WebClient, serializer, connection pool hoặc network.

Ngược lại, WireMock/MockWebServer nhận các HTTP requests qua socket và lưu request journal. Assertions:

```java
wireMock.verify(
    3,
    postRequestedFor(urlEqualTo("/reservations"))
);
```

chứng minh **mock HTTP server đã ghi nhận ba POST** theo điều kiện trên, bất kể Java method bên ngoài được gọi bao nhiêu lần. Với test client real transport, đây là bằng chứng trực tiếp ở **HTTP server boundary**.

### 7.1. Ba counters thường khác nhau

| Counter | Đặt ở đâu? | Khi nào tăng? |
| --- | --- | --- |
| `businessOperationCount` | Order service/domain | Mỗi operation được bắt đầu; có thể một lần |
| `retryAttemptCount` | Retry engine/adapter | Mỗi subscription/execute attempt, kể cả fail trước socket |
| `inventoryHttpReceivedCount` | Inventory/WireMock request journal | Khi server đã nhận và ghi request |

Một connect timeout có thể tạo `attemptCount=3` nhưng `HTTP server receivedCount=0`. Một redirect từ `/reservations` tới `/v2/reservations` có thể tạo hai requests cho một attempt ở policy bên ngoài. Khi cần **số lần gọi thực tế**, phải nói rõ đang đo loại count nào.

### 7.2. Đếm cả request payload và operation key

Không chỉ dùng `wireMock.verify(3, postRequestedFor(...))`. Nếu ứng dụng gửi ba requests với ba `Idempotency-Key` khác nhau, count đúng nhưng business behavior sai. Cần xác minh **mỗi request có cùng key, cùng order identity, đúng content type và payload**; nếu endpoint dùng bearer tokens, không in token vào CI log.

### 7.3. Tool đo phải nằm đúng vị trí

Nếu Order client gọi một HTTP proxy có retry nội bộ rồi proxy mới gọi Inventory, request count ở Order client có thể là một, ở Inventory server là ba. Nếu muốn chứng minh **load thực tạo lên Inventory**, đếm ở Inventory boundary hoặc ở proxy outbound logs. WireMock chỉ thấy requests **đến WireMock**, không thấy những requests đã fail tại DNS/connect trước đó.

## 8. Setup JUnit 5 với WireMock server chạy cổng thật

Một test adapter HTTP không nhất thiết phải khởi động toàn Spring Boot application. Dùng JUnit 5 và WireMock server in-process nhưng mở **TCP port thật** là đủ cho phần HTTP client retry.

```java
class InventoryWebClientRetryIT {

    WireMockServer inventory;
    WebClient http;

    @BeforeEach
    void startServer() {
        inventory = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        inventory.start();

        http = WebClient.builder()
            .baseUrl(inventory.baseUrl())
            .build();
    }

    @AfterEach
    void stopServer() {
        if (inventory != null) {
            inventory.stop();
        }
    }
}
```

Ở đây `WireMockServer` chỉ là **stub provider test**. Nó sử dụng HTTP socket thật và cho phép cấu hình response sequence. Test cần dependency `wiremock` tương thích với JUnit/Spring Boot/Jetty và Reactor WebClient; với phiên bản WireMock khác, tên package/imports và APIs có thể khác.

### 8.1. Mỗi test được sở hữu một server/port

Khởi động ở `dynamicPort()` tránh tranh cổng 8080. Một server được tạo mới trong `@BeforeEach` giúp scenario state/request journal độc lập giữa các tests. Có thể dùng một server per-class để tăng tốc, nhưng phải `resetAll()` trước mỗi case và **không chạy các cases song song trên một stateful scenario** nếu cùng endpoint.

### 8.2. WireMock có thể chạy trong Testcontainers

Với suite dùng Docker, có thể khởi động image WireMock và map port 8080 bằng `GenericContainer` rồi đăng ký base URL qua `@DynamicPropertySource`. Khi đó cần thao tác setup stubs qua admin API mà JUnit có thể truy cập. Cả hai cách đều cho **HTTP request thật tới stub**, nhưng **không** dùng provider implementation thật. Dùng Testcontainers chỉ khi việc kiểm tra Docker/network topology thực sự có ích; một HTTP client adapter test hẹp thường đủ với embedded WireMock server.

## 9. Ví dụ hoàn chỉnh: WebClient 503 → 503 → 201, đúng ba HTTP calls

Trong Reactor, `Retry.backoff(maxRetries, initialDelay)` resubscribe upstream tối đa `maxRetries` lần sau failure đầu. Với `maxRetries=2`, scenario 503, 503, 201 phải tạo **ba** HTTP calls, nếu mỗi subscription khởi tạo một exchange.

### 9.1. DTO và domain exception minh họa

```java
record ReservationRequest(
    String orderId, String sku, int quantity
) {}

record ReservationResponse(
    String reservationId, String status
) {}

class InventoryTemporarilyUnavailable extends RuntimeException {
    InventoryTemporarilyUnavailable(String message) {
        super(message);
    }
}
```

### 9.2. Cấu hình WireMock scenario

```java
void stub503503201(WireMockServer server) {
    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs(Scenario.STARTED)
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("second")
    );

    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs("second")
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("third")
    );

    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs("third")
            .willReturn(
                aResponse()
                    .withStatus(201)
                    .withHeader(
                        "Content-Type", "application/json"
                    )
                    .withBody("""
                        {"reservationId":"res-73","status":"RESERVED"}
                        """)
            )
    );
}
```

Hai responses 503 được gửi trước 201. Code giả định static imports WireMock DSL và `Scenario.STARTED`; nội dung JSON/DTO thuộc domain minh họa. Không dùng stub match quá rộng nếu suite có nhiều HTTP requests khác nhau: thêm matching `Idempotency-Key`/body khi cần phân biệt operation.

### 9.3. Client code retry có filter chính xác

```java
Mono<ReservationResponse> reserveWithRetry(
        ReservationRequest request, String operationKey) {
    return http.post()
        .uri("/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationKey)
        .bodyValue(request)
        .retrieve()
        .onStatus(
            status -> status.value() == 503,
            response -> Mono.just(
                new InventoryTemporarilyUnavailable(
                    "Inventory returned 503"
                )
            )
        )
        .bodyToMono(ReservationResponse.class)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofMillis(500))
                .jitter(0.0d)
                .filter(
                    InventoryTemporarilyUnavailable.class::isInstance
                )
        );
}
```

`onStatus` ở đây ánh xạ **riêng HTTP 503** thành domain error. Mặc định `retrieve()` có thể phát `WebClientResponseException` cho các HTTP 4xx/5xx khác; `retryWhen` chỉ retry exception được filter chọn. Đặt retry operator **sau** `bodyToMono` khiến resubscription thực hiện lại HTTP exchange trong trường hợp WebClient `Mono` cold.

### 9.4. JUnit test: assert kết quả và số requests

```java
@Test
void givenTwo503s_whenReserving_thenThirdHttpCallSucceeds() {
    stub503503201(inventory);

    String operationKey = "reserve-" + UUID.randomUUID();
    ReservationRequest request =
        new ReservationRequest("order-42", "BOOK-001", 2);

    StepVerifier.create(
            reserveWithRetry(request, operationKey)
        )
        .assertNext(reservation -> {
            assertThat(reservation.reservationId())
                .isEqualTo("res-73");
            assertThat(reservation.status())
                .isEqualTo("RESERVED");
        })
        .expectComplete()
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader(
                "Idempotency-Key",
                equalTo(operationKey)
            )
            .withRequestBody(
                matchingJsonPath("$.orderId", equalTo("order-42"))
            )
    );
}
```

Test này chứng minh: WebClient gửi request qua HTTP socket vào WireMock ba lần; retry policy xử lý hai lỗi 503 và lần ba nhận/parse response 201; cả ba requests có operation key và order ID mong đợi. **Nó chưa chứng minh** Inventory production đã tạo reservation, PostgreSQL commit hay Kafka consumer đã xử lý event.

### 9.5. Vì sao không dùng Mockito verify(times(3)) thay thế?

Một mock `WebClient` ở tầng fluent API có thể tạo ba method invocations nhưng không chứng minh URL, headers và JSON wire format được gửi. Mock `InventoryClient.reserve` ở service layer có thể đếm 1 invocation khi retry thực tạo 3 HTTP exchanges. Để chứng minh **số lần gọi thực tế**, hãy đếm từ HTTP server journal.

## 10. Khi hết retry budget: lỗi cuối và số requests

Nếu WireMock luôn trả 503, `Retry.backoff(2,...)` sẽ cố ba attempts rồi báo lỗi do retries exhausted. Reactor thường bọc nguyên nhân trong một exhausted exception (cách wrapping phụ thuộc phiên bản/config), nên đừng viết test giả định mọi phiên bản đều trả trực tiếp `InventoryTemporarilyUnavailable`.

```java
@Test
void givenAlways503_whenRetriesExhaust_thenOnlyThreeHttpCalls() {
    inventory.stubFor(
        post(urlEqualTo("/reservations"))
            .willReturn(aResponse().withStatus(503))
    );

    String key = "reserve-" + UUID.randomUUID();

    StepVerifier.create(
            reserveWithRetry(
                new ReservationRequest("order-42", "BOOK-001", 2),
                key
            )
        )
        .expectErrorSatisfies(error -> {
            assertThat(Exceptions.isRetryExhausted(error)).isTrue();
            assertThat(error.getCause())
                .isInstanceOf(
                    InventoryTemporarilyUnavailable.class
                );
        })
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader("Idempotency-Key", equalTo(key))
    );
}
```

`Exceptions.isRetryExhausted` thuộc Reactor Core các phiên bản hỗ trợ; nếu ứng dụng dùng `onRetryExhaustedThrow` custom, assert domain error thực được cấu hình thay cho exception wrapper mặc định.

**Cần kiểm tra thêm** service sẽ làm gì khi hết retry: đánh dấu operation `RETRY_SCHEDULED`, phát Kafka event retry, đưa vào DLQ hay trả lỗi HTTP caller? Đừng để bài test dừng ở `StepVerifier` nếu mục tiêu là đảm bảo trạng thái nghiệp vụ cuối.

## 11. Lỗi không retry: 400 phải chỉ tạo một request

Một client chỉ filter 503 không nên retry 400:

```java
@Test
void givenValidation400_whenReserving_thenDoesNotRetry() {
    inventory.stubFor(
        post(urlEqualTo("/reservations"))
            .willReturn(
                aResponse().withStatus(400)
                    .withHeader(
                        "Content-Type", "application/json"
                    )
                    .withBody("""
                        {"code":"INVALID_QUANTITY"}
                        """)
            )
    );

    StepVerifier.create(
            reserveWithRetry(
                new ReservationRequest(
                    "order-42", "BOOK-001", -2
                ),
                "reserve-" + UUID.randomUUID()
            )
        )
        .expectError(WebClientResponseException.BadRequest.class)
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        1,
        postRequestedFor(urlEqualTo("/reservations"))
    );
}
```

Đây là **negative assertion quan trọng**: nó không chỉ chứng minh client trả lỗi đúng mà còn đảm bảo retry engine không làm tăng traffic với request không hợp lệ. Nếu application ánh xạ 400 thành custom validation exception trước `retryWhen`, đổi expected type theo boundary test.

### 11.1. Retry HTTP 401 sau refresh token là policy khác

Một số client có logic khi nhận 401: refresh token **một lần** rồi gửi lại request. Đó là một luồng recovery riêng cần test giới hạn, không phải “mọi 401 retry theo exponential policy”. Assertions nên chứng minh hai attempts (nếu hợp đồng cho phép), token mới được dùng ở attempt thứ hai và không lặp mãi khi refresh cũng fail.

## 12. Transport failure: attempts có thể nhiều hơn requests server thấy

Khi lỗi xảy ra **trước khi HTTP request tới server**, WireMock request journal có thể chỉ ghi 0:

| Fault | Retry engine có attempt không? | Stub server có request không? | Lưu ý |
| --- | --- | --- | --- |
| WireMock trả 503 | Có | **Có** | HTTP response hợp lệ |
| WireMock trả 429 | Có | **Có** | Đọc `Retry-After` nếu policy hỗ trợ |
| DNS không phân giải | Có | Không tại đích | Không có HTTP status |
| TCP connection refused | Có | Không tại đích | Server chưa lắng nghe/port sai |
| TLS handshake thất bại | Có | Thường không có HTTP request được parse | Không retry khi trust/hostname lỗi không hồi phục |
| Connect timeout | Có | Không chắc | Có thể chưa thiết lập socket |
| Read timeout | Có | **Có thể có** | Server có thể đã nhận và xử lý |
| TCP reset sau khi server xử lý | Có | Có thể có | Client không biết commit của provider |

### 12.1. Bắt lỗi đúng họ exception của client

Với `WebClient.retrieve()`:

- HTTP response 503 có thể là `WebClientResponseException.ServiceUnavailable`, hoặc domain exception do `onStatus`.
- Connection/DNS/TLS/timeout thường được biểu diễn qua `WebClientRequestException` hoặc exception/wrapper của connector/timeout operator.
- `Mono.timeout(Duration)` có thể phát `TimeoutException` của Reactor/operator khi hết hạn và cancel upstream.

Chi tiết exception type/cause chain có thể đổi theo client connector và library version. Test adapter nên xác minh **phân loại có ý nghĩa** (transient/nontransient) hơn là assert toàn bộ message hoặc stack trace.

### 12.2. Đếm attempt bằng instrumentation bên client

Khi cần chứng minh retry vẫn kích hoạt dù server chưa nhận, đặt counter ở nơi **mỗi subscription/HTTP attempt được tạo**:

```java
AtomicInteger attempted = new AtomicInteger();

Mono<ReservationResponse> attemptedRequest =
    Mono.defer(() -> {
        attempted.incrementAndGet();
        return rawInventoryCall(request, operationKey);
    })
    .retryWhen(
        Retry.fixedDelay(2, Duration.ofMillis(100))
            .filter(this::isRetryableTransportError)
    );
```

`rawInventoryCall` và `isRetryableTransportError` là helpers giả định. Với một connect-refused fault, `attempted.get()` có thể là 3, trong khi WireMock nhận 0. Đặt `Mono.defer` **bên trong source được retry** để counter tăng trên từng resubscription; nếu đặt counter ngoài retry operator, nó có thể chỉ tăng một lần.

### 12.3. Tránh khẳng định request đã xử lý khi server không có journal

Với proxy hoặc gateway trung gian, request có thể tới proxy nhưng chưa tới Inventory. WireMock journal bằng 0 chứng minh **WireMock không nhận request**, không chứng minh mọi thành phần trước nó chưa thấy request. Nếu cần điều tra mạng thật, dùng request ID xuyên gateway/service access logs, không lấy một counter làm bằng chứng toàn hệ thống.

## 13. RestClient và Spring Retry: maxAttempts tính cả lần đầu

Ứng dụng Spring MVC hoặc một imperative Kafka consumer có thể dùng `RestClient` với `RetryTemplate` của Spring Retry. Cần phân biệt HTTP client với retry engine:

- `RestClient` thực hiện một HTTP exchange.
- `RetryTemplate` quyết định có **thực thi lại callback** sau lỗi hay không.
- Mỗi lần callback được execute có thể sinh thêm một HTTP request nếu callback thực sự gọi RestClient.
- `maxAttempts(3)` thông thường nghĩa là **tối đa ba lần execute**, không phải ba retries sau lần đầu.

### 13.1. Ví dụ RestClient với retry 503 có chọn lọc

```java
final class InventoryRestClient {
    private final RestClient rest;
    private final RetryTemplate retryTemplate;

    InventoryRestClient(String baseUrl) {
        rest = RestClient.builder()
            .baseUrl(baseUrl)
            .build();

        retryTemplate = RetryTemplate.builder()
            .maxAttempts(3)
            .fixedBackoff(100)
            .retryOn(
                HttpServerErrorException.ServiceUnavailable.class
            )
            .build();
    }

    ReservationResponse reserve(
            ReservationRequest request,
            String operationKey) {
        return retryTemplate.execute(context ->
            rest.post()
                .uri("/reservations")
                .header("Idempotency-Key", operationKey)
                .contentType(MediaType.APPLICATION_JSON)
                .body(request)
                .retrieve()
                .body(ReservationResponse.class)
        );
    }
}
```

Ví dụ dùng API builder của Spring Retry 2.x và Spring Framework 6.1+/RestClient; imports/dependencies cần phù hợp phiên bản dự án. `RestClient.retrieve()` mặc định có thể phát `HttpServerErrorException.ServiceUnavailable` khi nhận 503, nhưng nếu application custom `onStatus` hoặc `defaultStatusHandler`, exception thực có thể khác. `retryOn(...)` chỉ match những lỗi thuộc type được chọn; nếu cần HTTP 429/502/504, dùng policy classifier riêng được kiểm tra.

**Đặc biệt:** `RetryTemplate` bao quanh callback, nên lần sau thực thi lại toàn bộ đoạn `rest.post()`. Nếu request body được tạo từ `InputStream` chỉ đọc một lần, việc retry không chắc replay được body giống lần đầu. Trong ví dụ, DTO object có thể được serialize lại; test vẫn cần xác minh payload của từng attempt bằng WireMock request journal.

### 13.2. Integration test cho RestClient

```java
@Test
void givenTwo503s_whenSpringRetryRuns_thenThreeRequestsArrive() {
    stub503503201(inventory);

    InventoryRestClient client =
        new InventoryRestClient(inventory.baseUrl());
    String operationKey = "reserve-" + UUID.randomUUID();

    ReservationResponse result = client.reserve(
        new ReservationRequest("order-42", "BOOK-001", 2),
        operationKey
    );

    assertThat(result.status()).isEqualTo("RESERVED");

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader(
                "Idempotency-Key", equalTo(operationKey)
            )
    );
}
```

Đây là test với server thật của WireMock và RestClient thật, không mock client. Khi dùng một scenario 503→503→201 chung, bảo đảm scenario reset trước mỗi test. Nếu dùng `RestClient` có interceptors riêng để retry/redirect, actual HTTP request count có thể khác; vì vậy assertion từ server vẫn có giá trị.

### 13.3. @Retryable và proxy Spring

Một lựa chọn khác là Spring Retry với `@Retryable` trên method được Spring quản lý:

```java
@Service
class InventoryReservationGateway {
    @Retryable(
        retryFor = InventoryTemporarilyUnavailable.class,
        maxAttempts = 3,
        backoff = @Backoff(delay = 100, multiplier = 2.0)
    )
    public ReservationResponse reserve(
            ReservationRequest request,
            String operationKey) {
        return callHttpOnce(request, operationKey);
    }
}
```

Trong Spring Retry annotation-based AOP, cần enable retry support (`@EnableRetry` hoặc auto-configuration phù hợp) và **gọi qua Spring proxy**. `this.reserve(...)` trong cùng bean có thể bypass advice; gọi method bằng `new InventoryReservationGateway(...)` cũng không chứng minh retry AOP. Test phải inject bean từ Spring context và đo cả HTTP request journal. Cấu hình `@Recover`, stateful retry, exception classification và expression-based attempts có phiên bản/semantics riêng; không dùng annotation name làm thay cho assertion.

### 13.4. Retry nằm ở method boundary có thể lặp thêm side effects

Xét:

```java
@Retryable(retryFor = InventoryTemporarilyUnavailable.class)
public void processOrder(Order order) {
    orderRepository.save(order);
    inventoryHttp.reserve(order);
}
```

Nếu retry bao toàn method và method đã ghi DB trước HTTP failure, retry có thể lặp **cả thao tác database**. Khi test tích hợp, không chỉ đếm Inventory calls mà còn assert chỉ một order được commit, transaction rollback/commit rõ và idempotency. Nên đặt retry scope **gần boundary HTTP cần lặp** nhất, tránh lặp lại công việc không idempotent không cần thiết.

## 14. Kiểm tra Retry-After và rate limiting theo hợp đồng

Nếu Inventory trả `429 Too Many Requests` cùng `Retry-After`, một policy có thể chọn chờ theo server advice; không phải mọi ứng dụng đều retry 429.

### 14.1. Parse header trước, quyết định delay sau

Một thành phần `RetryAfterPolicy` nên:

- Nhận status, header `Retry-After`, current clock và overall deadline.
- Parse **delta-seconds** hoặc **HTTP-date** hợp lệ.
- Áp `min/max delay` và policy jitter/cap được định nghĩa.
- Từ chối giá trị âm/không hợp lệ theo policy (fallback hoặc no retry).
- Trả quyết định `retry/delay` thay vì tự chờ trong parser.

Ví dụ DSL logic, không phụ thuộc framework:

```java
record RetryDecision(boolean retry, Duration delay) {}

RetryDecision chooseRetry(
        int status,
        Optional<Duration> parsedRetryAfter,
        Duration exponentialDelay,
        Duration remainingBudget) {
    if (status != 429 && status != 503) {
        return new RetryDecision(false, Duration.ZERO);
    }

    Duration advised = parsedRetryAfter.orElse(Duration.ZERO);
    Duration proposed = advised.compareTo(exponentialDelay) > 0
        ? advised
        : exponentialDelay;

    return new RetryDecision(
        proposed.compareTo(remainingBudget) <= 0,
        proposed
    );
}
```

Đây là helper minh họa nhận `parsedRetryAfter` đã được validate/cap theo policy. Chú ý code không xử lý `Retry-After` HTTP-date trực tiếp, không trừ thời gian một attempt tiếp theo khỏi remaining budget và không có jitter; các phần đó phải được thiết kế nếu cần trong sản phẩm. Test một hàm tính delay riêng giúp tránh chờ 3–60 giây chỉ để kiểm tra parser.

### 14.2. Phân biệt `429` với `503`

Rate limiting có thể có budget theo tenant/token, không chỉ theo service endpoint. Retry cùng một token không làm quota tăng ngay; nếu 429 kèm `Retry-After` dài hơn user deadline, chọn fail fast/defer thay vì tiếp tục gửi 429 nhiều lần. Với 503, server có thể đang quá tải; backoff+jitter giúp giảm peak. Cả hai nên có counters và logs cho policy decision.

### 14.3. Test qua HTTP stub vẫn cần

Sau khi unit-test parser/decision, cấu hình WireMock:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .willReturn(
            aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "3")
        )
);
```

Xác minh actual client đọc header và chọn behavior theo policy. Nếu contract không retry 429, assert request count = 1. Nếu có retry, dùng scheduler/clock test seam hoặc bound phù hợp, đừng cố rút ngắn server advice 3 giây bằng cách tự sửa response trong test mà không kiểm tra đúng semantics.

## 15. Đo backoff thực tế: đừng assert từng millisecond

Muốn chứng minh có delay giữa HTTP requests, cần đo timestamp ở **đúng boundary**. Một lựa chọn là lấy server request journal/ServeEvents và thời điểm ghi nhận các requests, sắp xếp theo timestamp hoặc sequence. Một cách khác là cài request listener cho test stub lưu `System.nanoTime()` lúc mỗi request tới.

Độ trễ giữa hai HTTP arrivals phản ánh:

\[
\Delta_i =
T_{\text{serverReceived},i+1}
 - T_{\text{serverReceived},i}
\]

Nó gồm **thời gian xử lý response attempt trước + backoff + scheduling/network overhead**. Vì vậy, với backoff cấu hình 100 ms, không nên assert `delta == 100ms`. Thay vào đó:

1. Với fixed/exponential policy deterministic, assert số attempts và khoảng delay nằm trong **biên cho phép** hợp lý.
2. Tránh upper bound quá chặt khi CI runner bị scheduling pause; nếu cần, giới hạn overall deadline ở tầng product policy thay vì kiểm tra nanosecond chính xác.
3. Đối với jitter, assert distribution/range theo logic riêng; integration test xác nhận có retry và không gây storm, không yêu cầu đúng sequence random.
4. Test scheduling logic bằng clock/scheduler điều khiển được, còn test HTTP thật chỉ để chứng minh **request transport và count**.

### 15.1. Reactor virtual time có giới hạn

`StepVerifier.withVirtualTime` hữu ích cho `Retry.backoff` trên các publishers/schedulers **thuần Reactor** và phải dựng publisher trong supplier để scheduler được thay thế. Nó **không** làm Docker startup, WireMock HTTP socket, DNS hoặc Netty network I/O chạy theo đồng hồ ảo. Không viết integration test HTTP thật với virtual time rồi giả định read timeout/backoff của connector và server được điều khiển hoàn toàn bằng virtual clock.

### 15.2. Cách tổ chức test ổn định

- **Unit policy test:** tính các delays, jitter bounds, `Retry-After`, maxAttempts.
- **HTTP adapter IT:** WireMock port thật, response sequence, request journal count/headers/body.
- **Resilience IT:** fault proxy/slow server, connection/read timeout, overall budget và recovery.
- **Full-flow IT:** PostgreSQL/Kafka/Inventory, quan sát business outcome sau retries.

Nhờ tách lớp, không phải test nào cũng cần chờ exponential delays dài hoặc khởi động Kafka.

## 16. Idempotency: cùng một logical operation, nhiều HTTP attempts

Một `POST /reservations` có thể tạo side effect. Khi retry, phải xác minh không chỉ số requests mà còn **số reservation thực được tạo**. Một hợp đồng idempotency điển hình:

1. Order tạo **một operation key** cho nghiệp vụ giữ hàng.
2. Mọi attempts của operation đó gửi **cùng `Idempotency-Key`**.
3. Provider định nghĩa kết quả của duplicate key: trả lại cùng resource hoặc conflict có ngữ nghĩa, không tạo hai reservations.
4. Nếu cùng key nhưng body khác, provider có chính sách từ chối rõ.
5. Key sống đủ lâu để chịu retry, redelivery và thời gian đối soát, không chỉ TTL ngắn hơn deadline.

### 16.1. Sinh key bên ngoài vùng retry

Phản mẫu:

```java
Mono<ReservationResponse> wrong =
    Mono.defer(() -> {
        String newKey = UUID.randomUUID().toString();
        return callInventory(request, newKey);
    }).retryWhen(Retry.max(2));
```

Mỗi resubscription sinh key mới; Inventory có thể coi là ba operations khác nhau. Mẫu đúng:

```java
String operationKey = "reserve:" + orderId;

Mono<ReservationResponse> correct =
    Mono.defer(() ->
        callInventory(request, operationKey)
    ).retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(InventoryTemporarilyUnavailable.class::isInstance)
    );
```

`operationKey` cần gắn với một business operation cụ thể; `"reserve:" + orderId` là **quy ước minh họa**, có thể phải thêm version, tenant hoặc reservation sequence nếu một order có nhiều lần reserve hợp lệ. Không gửi PII/token thô qua header key.

### 16.2. Đếm requests khác đếm business effects

| Kết quả | HTTP request count | Provider reservation count | Đánh giá |
| --- | ---: | ---: | --- |
| Một request thành công | 1 | 1 | Hợp lệ |
| Retry hai lần và provider dedupe | 3 | 1 | Hợp lệ nếu contract cho phép |
| Retry hai lần không dedupe | 3 | 3 | Sai, duplicate side effects |
| Read timeout sau provider commit, retry cùng key | 2+ | 1 | Hợp lệ nếu provider bảo đảm idempotency |
| Connect failure trước khi server nhận | 3 attempts, 0 server requests | 0 | Không phải provider conflict |

Một WireMock stub trả ba responses theo thứ tự **không tự bảo đảm provider thật có idempotency semantics**. Để chứng minh **một business effect**, test phải chạy provider implementation thật với test DB, hoặc một stateful fake có invariant được kiểm tra riêng để chứng minh consumer **giữ đúng key**, sau đó provider verification/integration test độc lập chứng minh deduplication.

### 16.3. Không dùng cùng idempotency key cho nhiều tests

Mỗi test cần một business operation ID riêng. Nếu dùng chung stub/provider test DB, keys trùng có thể khiến attempt đầu của test B nhận cached success từ test A, làm request count và state assertions sai. Cô lập theo `testRunId`/`orderId`, nhưng **giữ nguyên key giữa attempts của cùng một test**.

## 17. Retry ở WebClient Reactor: resubscription không phải replay vô hại

Reactor `retryWhen` hoạt động bằng cách **resubscribe upstream** sau error theo policy. Với một publisher là HTTP request cold, điều đó thường tạo exchange mới. Nhưng nếu upstream còn có các side effects khác, chúng cũng có thể lặp.

```java
Mono<ReservationResponse> flow = persistAttempt()
    .then(callInventory(order, operationKey))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
```

Ở ví dụ này, retry có thể subscribe lại **cả `persistAttempt()` và HTTP call**. Nếu `persistAttempt` insert row mỗi subscription, có nguy cơ duplicate hoặc tăng attempt count không mong muốn. Cần tách phạm vi:

```java
Mono<ReservationResponse> better = persistAttempt()
    .then(
        callInventory(order, operationKey)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                    .filter(this::isRetryableInventoryFailure)
            )
    );
```

`persistAttempt`, `callInventory` và classifier là helpers minh họa. Vị trí retry operator kiểm soát **đoạn pipeline nào được resubscribe**, chứ không chỉ delay.

### 17.1. Mono vs Flux phát một phần dữ liệu rồi lỗi

Với `Flux` stream có vài `onNext` trước `onError`, retry sẽ **resubscribe** và có thể phát lại các phần tử đầu; nếu consumer downstream đã commit side effect cho từng phần tử, cần idempotency/dedupe. Nếu `Retry.maxInARow` được dùng, số errors liên tiếp có thể reset sau mỗi `onNext`; không suy nó tương đương total retries cho cả một Flux.

### 17.2. Cancellation hủy lịch retry còn chờ

Nếu HTTP caller/người dùng hủy reactive subscription trong lúc backoff, scheduler thường ngừng chuỗi retry đó. Test cần kiểm tra **không có requests mới sau cancellation** theo window/lifecycle đã xác định; không chỉ `StepVerifier.thenCancel()` mà không quan sát HTTP journal. Tuy nhiên request **đã gửi trước cancel** có thể vẫn được provider xử lý; rollback side effects không tự xảy ra.

### 17.3. Retry exhaustion mapping

`Retry.backoff` có thể ném exception wrapper sau khi hết retries. Một adapter có thể dùng `onRetryExhaustedThrow` để đưa về domain exception ổn định:

```java
Retry policy = Retry.backoff(2, Duration.ofMillis(100))
    .filter(InventoryTemporarilyUnavailable.class::isInstance)
    .onRetryExhaustedThrow(
        (spec, signal) ->
            new InventoryRetriesExhausted(
                "Inventory retry budget exhausted",
                signal.failure()
            )
    );
```

`InventoryRetriesExhausted` là custom runtime exception minh họa. Test ở HTTP adapter nên assert final error/domain mapping **và** number of requests. Chỉ assert class của Reactor wrapper mặc định sẽ dễ gãy nếu business code có chủ ý đổi exhaustion policy.

## 18. Retry của Kafka consumer và retry của HTTP client có thể nhân nhau

Trong luồng Order, một event `order.created` có thể được Kafka giao **nhiều lần** nếu consumer xử lý lỗi hoặc chưa commit offset. Mỗi lần xử lý event lại có HTTP client retry riêng. Nếu không ghi số lần và state, cùng một operation có thể kích hoạt số HTTP requests lớn:

\[
\text{HTTP requests tối đa}
\leq \text{event deliveries}
\times \text{HTTP attempts mỗi delivery}
\]

Ví dụ:

| Kafka deliveries | HTTP maxAttempts mỗi delivery | Số request HTTP tối đa nếu mọi attempt đều tới server |
| ---: | ---: | ---: |
| 1 | 3 | 3 |
| 2 | 3 | 6 |
| 4 | 3 | 12 |

Đây là **giới hạn theo mô hình đơn giản**, không phải cam kết số thực tế: consumer có thể dedupe event trước HTTP, event có thể bị đẩy sang DLQ, hoặc attempts fail trước socket. Nếu Kafka listener/framework/gateway còn retry riêng, phải tính thêm các tầng phù hợp.

### 18.1. Minh họa chuỗi 503 và broker redelivery

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as ReservationConsumer
    participant H as Inventory HTTP adapter
    participant I as Inventory provider
    participant DB as PostgreSQL
    K->>C: order.created event E
    C->>H: reserve(order, key=E)
    H->>I: POST attempt 1
    I-->>H: 503
    Note over H: backoff
    H->>I: POST attempt 2
    I-->>H: 503
    Note over H: backoff
    H->>I: POST attempt 3
    I-->>H: timeout after side effect
    H-->>C: retries exhausted
    C--xDB: business commit chưa hoàn tất
    K->>C: Redeliver event E
    C->>H: reserve(order, same key=E)
    H->>I: POST attempt 1 of next delivery
    I-->>H: Idempotent result
    C->>DB: COMMIT CONFIRMED + inbox/dedupe marker
```

**Điểm quan trọng:** lần gửi thứ ba timeout không chứng minh Inventory chưa giữ hàng. Redelivery phải dùng **cùng operation key**, nếu không Inventory có thể tạo reservation khác.

### 18.2. Test cần đếm ở cả Kafka và HTTP

Một full-flow test có thể có ba counters:

1. `eventDeliveryCount`: consumer xử lý event E bao nhiêu lần (qua test probe/log theo eventId).
2. `inventoryHttpReceivedCount`: WireMock nhận bao nhiêu POST cho operation key E.
3. `committedReservationEffectCount`: nghiệp vụ ghi nhận bao nhiêu reservation/Order CONFIRMED.

Test chỉ assert HTTP requests = 3 trong trường hợp Kafka listener được cấu hình **không redeliver** hoặc một delivery duy nhất. Nếu listener retry thêm, test phải kiểm soát/giới hạn retry tầng broker và ghi rõ tổng attempts kỳ vọng. Không coi count lớn hơn 3 là “lỗi WebClient retry” nếu do Kafka redelivery hợp lệ.

### 18.3. Cách giảm amplification

- Phân vai: HTTP adapter xử lý vài lỗi transient nhanh; Kafka consumer xử lý delayed retries dài hơn.
- Dùng retry budget xuyên operation thay vì reset vô hạn ở mỗi delivery.
- Ghi `eventId`/operation key vào durable inbox/idempotency state.
- Đảm bảo retries không tạo duplicate side effects ở Inventory và PostgreSQL.
- Khi vượt budget, ghi state `RETRY_EXHAUSTED` hoặc đưa vào DLQ theo policy quan sát được; không để workflow `PENDING` vô hạn.

## 19. PostgreSQL transaction và tác dụng phụ của HTTP retry

Trong một consumer transaction, điều gì xảy ra nếu gọi Inventory trước khi commit PostgreSQL?

```java
@Transactional
public void handle(OrderCreated event) {
    ReservationResponse reservation =
        inventoryGateway.reserve(
            event.reservationRequest(),
            event.operationKey()
        );
    orderRepository.markConfirmed(
        event.orderId(), reservation.reservationId()
    );
}
```

Ví dụ này có thể chạy đồng bộ trên consumer thread. Nếu Inventory tạo reservation rồi PostgreSQL commit fail, external effect vẫn tồn tại dù transaction DB rollback. `@Transactional` chỉ bảo đảm các database operations thuộc transaction manager, không rollback remote HTTP side effect. Vì thế, retry và idempotency policy không thể chỉ được đánh giá bằng số HTTP requests.

### 19.1. Kiểm tra atomicity khi outbox và Order cùng database

Một test DB integration độc lập nên xác minh:

- `POST /orders` commit `orders` và `outbox_events` cùng transaction.
- Nếu outbox insert lỗi, order insert cũng rollback.
- Publisher chỉ đọc **committed** outbox rows.

Điều này bảo vệ ý định phát event, nhưng không làm HTTP Inventory call nằm trong transaction đó. Kafka producer ack và HTTP response cũng không phải là PostgreSQL commit.

### 19.2. Assertion sau retry nên là committed business state

Với test full-flow:

```java
@Test
void givenInventory503ThenSuccess_whenProcessing_thenOrderConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventory503ThenCreated(externalId);

    UUID orderId = submitOrderOverRealHttp(externalId);

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            assertThat(readCommittedOrderStatus(orderId))
                .isEqualTo("CONFIRMED");
        });

    verifyInventoryRequestsHaveSameOperationKey(externalId);
    assertThat(countCommittedOrderRows(orderId)).isEqualTo(1);
}
```

Helpers là API minh họa; cần hiện thực bằng Spring Boot `RANDOM_PORT`, PostgreSQL/Kafka Testcontainers và Inventory WireMock. Chỉ dùng `countCommittedOrderRows` không chứng minh provider idempotency; muốn xác minh **single reservation effect**, cần provider test state hoặc stub stateful có invariant được định nghĩa/kiểm tra riêng.

### 19.3. @Transactional trên JUnit test không rollback HTTP/Kafka effects

Một `@SpringBootTest(RANDOM_PORT)` gửi HTTP qua socket để server thread xử lý; Kafka listener cũng chạy thread/process riêng. Test-managed transaction của JUnit nếu có thường không bao trùm những commits đó. Vì vậy fixture phải cô lập bằng IDs/schema riêng, cleanup theo ownership hoặc disposable database; không dùng rollback test method làm bằng chứng mọi side effect đã được thu hồi.

## 20. Lỗi timeout: request đã tới server hay chưa?

Để kiểm tra timeout có ý nghĩa, phân biệt:

- **Connection timeout:** không thiết lập được socket đến endpoint đúng hạn.
- **Response/read timeout:** kết nối đã mở nhưng không có response/data đúng hạn.
- **Reactor `Mono.timeout`:** một operator báo lỗi khi publisher không emit signal theo deadline (có thể cancel upstream).
- **Overall operation deadline:** tổng retries+backoff+processing bị giới hạn.
- **Business workflow deadline:** Order quá lâu chưa `CONFIRMED` và được chuyển trạng thái theo policy.

### 20.1. Một read timeout có thể ghi request trong WireMock journal

WireMock có thể trả response chậm hơn timeout client:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withFixedDelay(2000)
                .withHeader(
                    "Content-Type", "application/json"
                )
                .withBody("""
                    {"reservationId":"res-late","status":"RESERVED"}
                    """)
        )
);
```

Nếu client timeout sau 500 ms, HTTP client có thể phát lỗi trong khi WireMock đã nhận POST. Một request **đã đến stub** chưa chắc đã có **provider side effect thật**, trừ khi stub/test provider được lập trình để ghi state tại thời điểm xác định.

### 20.2. Test timeout cần cấu hình đúng deadline

Một WebClient có thể có Reactor Netty response timeout ở connector và `Mono.timeout` ở operator. Hai timeout khác nhau có thể chạy đua, cho ra những exception khác nhau. Chỉ assert exact exception khi test cố tình cấu hình **một tầng timeout** chiếm ưu thế. Nếu scope là business retry policy, map transport errors sang domain classifications ổn định và assert số attempts/timeout budget.

### 20.3. Không dùng sleep để đồng bộ race

Đừng chỉ làm:

```java
Thread.sleep(500);
assertThat(server.getAllServeEvents()).hasSize(2);
```

Khi retry chạy async, 500 ms có thể chưa đủ trên CI. Dùng Awaitility để chờ journal đạt count mong đợi trước deadline, và sau operation completion kiểm tra **không vượt budget**. Với một retry flow có trạng thái cuối, `StepVerifier.verify(Duration)` hoặc `Future.get(timeout)` có thể đồng bộ completion trước khi assert request journal.

## 21. Kiểm chứng backoff policy và bảo vệ service khỏi retry storm

Retry không chỉ có “đếm đúng”; nó cần không tạo tải vượt kiểm soát:

| Thành phần | Ý nghĩa | Test phù hợp |
| --- | --- | --- |
| Exponential backoff | Giảm tần suất trong một operation | Unit policy/scheduler test, bound HTTP intervals |
| Jitter | Phân tán lịch retry giữa clients | Logic distribution/range, concurrency resilience test |
| Max attempts | Chặn lặp vô hạn | Server request journal và exhaustion result |
| Overall deadline | Giữ SLA end-to-end | Fault slow server, assert completed/failed trong budget |
| Circuit breaker | Ngừng gửi HTTP khi downstream lỗi liên tục | Sau khi OPEN, assert không có requests mới |
| Bulkhead / connection pool | Giới hạn concurrency vào downstream | Test concurrent requests với bounded resources |
| Retry budget | Giới hạn retry trên toàn hệ thống/operation | Instrument attempts qua gateway/client/consumer |

### 21.1. Circuit breaker OPEN không phải một HTTP 503

Nếu client dùng Resilience4j CircuitBreaker và circuit đã OPEN, lời gọi có thể bị chặn **trước khi gửi HTTP**; server journal count không tăng. Test phải assert **không có outbound HTTP request** trong khi circuit open, đồng thời kiểm tra local rejection/error mapping. Đừng gán mọi local circuit rejection thành lỗi Inventory trả HTTP 503.

### 21.2. Thứ tự đặt retry và circuit breaker thay đổi semantics

```text
CircuitBreaker( Retry( HTTP ) )
   -> CircuitBreaker nhìn một operation có retries bên trong.

Retry( CircuitBreaker( HTTP ) )
   -> Mỗi retry attempt có thể đi qua CircuitBreaker.
```

Hai cấu hình có thể có cùng số HTTP requests khi mọi thứ khỏe nhưng khác nhau khi breaker OPEN, metric failure rate và retry budget. Hãy viết test theo **effective composition của product**, không chỉ kiểm tra annotations tồn tại. Nếu dùng framework annotations (Resilience4j/Spring Retry), thứ tự AOP advices cũng cần được xác minh; đừng suy trực tiếp từ thứ tự annotation trong source.

### 21.3. Retry không thể sửa dữ liệu sai

Khi Inventory trả 200 với JSON body thiếu `reservationId` hoặc sai `status`, retry tự động có thể che một lỗi contract. Phân biệt:

- HTTP transient (503, rate-limit, tạm mất mạng).
- Parse/schema failure (provider contract mismatch).
- Business rejection (out of stock, invalid SKU).
- Local configuration (wrong path/credentials/TLS).

Chỉ những lỗi được policy cho phép mới có retries. Phần còn lại cần error mapping/alert/sửa cấu hình hoặc contract, không phải tăng maxAttempts.

## 22. Mô hình fault injection cho HTTP adapter

| Fault cần tạo | Công cụ phù hợp | Số requests có thể thấy | Kết luận đúng |
| --- | --- | --- | --- |
| 503→503→201 | WireMock scenario | 3 nếu policy maxAttempts=3 | Retry và parse success |
| Luôn 503 | WireMock static 503 | Bằng retry budget | Exhaustion đúng |
| HTTP 400 | WireMock static 400 | 1 nếu không retry | Validation không bị lặp |
| HTTP 429 + Retry-After | WireMock header | Theo policy | Rate-limit handling |
| Malformed JSON 200 | WireMock raw body | Thường 1 nếu không retry decode | Contract/parse failure |
| Connection refused | Cổng không có listener | 0 ở đích | Transport error và attempts local |
| DNS failure | Hostname không phân giải được từ client | 0 ở đích | DNS/endpoint configuration |
| TLS handshake failure | HTTPS stub với test CA sai/trust config | Có thể 0 HTTP requests được parse | TLS safety không bị bỏ qua |
| Response delay | WireMock `withFixedDelay` | Có thể đã nhận request | Read/operator timeout |
| TCP reset/packet loss | Fault proxy/Toxiproxy hoặc test server socket control | Thay đổi theo lúc reset | Network-level resilience |
| Cấu hình circuit OPEN | Resilience4j hoặc wrapper thực | 0 outbound HTTP | Local rejection policy |
| Concurrent 503 storm | Multi-client test + controlled stub | Nhiều operations, requests theo budget | Backoff/bulkhead phù hợp |

**Chú ý:** WireMock trả HTTP 503 **không mô phỏng mất mạng**. Toxiproxy có thể làm đứt TCP, nhưng nếu proxy đứng giữa client và WireMock, phải phân biệt số requests client gửi đến proxy với requests WireMock thực nhận. Một response timeout được cấu hình từ `Mono.timeout` không tự chứng minh TCP timeout hoặc TLS.

## 23. Testcontainers và Spring TestContext: tránh cấu hình nhầm endpoint

Với `@SpringBootTest`, có thể dùng WireMock Testcontainer và đăng ký base URL:

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("integration")
class InventoryAdapterWithContainersIT {

    @Container
    static final GenericContainer<?> INVENTORY =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void externalServices(
            DynamicPropertyRegistry registry) {
        registry.add(
            "inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }
}
```

Đây là **khung kết nối**, chưa có WireMock stubs hoặc test method. Cần cấu hình mappings qua WireMock admin API ở địa chỉ host-mapped và bảo đảm Spring app đọc `inventory.base-url` thật. Đừng chỉ kiểm tra property tồn tại mà bỏ qua effective WebClient/RestClient base URL.

### 23.1. Host JVM vs Docker container

Với application chạy trong JUnit host JVM, `getHost()/getMappedPort()` là endpoint phù hợp để gọi Testcontainer. Với application chạy trong một container riêng trong Docker network, nó có thể cần network alias và container port, không tự dùng `localhost` hoặc host-mapped URL. Nếu HTTP client trỏ nhầm endpoint, test có thể đếm 0 WireMock requests dù retry engine báo đã thử ba lần.

### 23.2. Spring context cache và vòng đời containers

Spring TestContext có thể tái sử dụng ApplicationContext giữa test classes. Nếu context giữ Inventory WebClient base URL của container class A đã stop, class B có thể reuse endpoint cũ và gặp connection refused. Cần cho container sống ít nhất bằng context được chia sẻ, hoặc tạo context riêng khi dynamic endpoints khác. `@DirtiesContext` có chủ đích có thể hữu ích; không dùng nó tràn lan vì làm suite chậm.

### 23.3. Kubernetes/staging/prod không được kết luận từ WireMock

Một WireMock Testcontainer chứng minh HTTP adapter và network path **đến test stub**; nó không chứng minh Inventory production DNS/TLS/token/gateway configuration. Nếu hệ thống yêu cầu compatibility với provider thật, dùng contract verification và integration smoke ở môi trường được phép, gắn bằng chứng đúng versions.

## 24. Fixture, isolation và cleanup: request journal cũng là state

Trong một retry test, state không chỉ nằm trong PostgreSQL hay Kafka. WireMock scenario và HTTP request journal cũng là **mutable shared state**:

| Resource | State tồn dư | Hậu quả |
| --- | --- | --- |
| WireMock scenario | `STARTED` chuyển thành `second`/`third` | Test sau bắt đầu ở response 201 thay vì 503 |
| WireMock request journal | Requests từ method trước | `verify(3)` fail hoặc pass giả |
| WebClient connection pool | Connection/HTTP/2 stream in-flight | Request đến sau teardown hoặc reuse stale connection |
| Retry scheduler | Backoff timer còn chờ | Gửi thêm request sau test hoàn thành |
| Spring context singleton | Client base URL, circuit breaker state | Test B trỏ port/stub của A |
| Kafka consumer group | Offset, redelivery, retries | Một event có nhiều deliveries |
| PostgreSQL | Order/outbox/inbox/dedupe records | Duplicate key hoặc logic “đã xử lý” từ lần trước |
| Provider idempotency store | Operation key từ test khác | Response cũ, không tạo effect như mong đợi |

### 24.1. Reset WireMock có phạm vi

Nếu dùng **một WireMock server cho mỗi test**, `@AfterEach` stop server là đủ cho request journal/scenarios trong instance đó, nhưng background HTTP retries có thể tiếp tục và kết nối tới port đã đóng. Nên đợi operation kết thúc, cancel in-flight subscriptions đúng cách, rồi mới stop server.

Nếu dùng **một server chung cho cả class** để giảm chi phí startup, có thể reset mappings/scenarios/request journal ở `@BeforeEach` thông qua `resetAll()`. Tuy nhiên, nếu các test methods chạy parallel và chia sẻ cùng server, reset của test B có thể xóa stubs/requests của test A. Giải pháp là **per-test server**, hoặc isolate endpoints/scenarios/ports và không dùng global reset giữa các cases concurrent.

### 24.2. Mỗi test có một operation key độc lập

```java
String testId = UUID.randomUUID().toString();
String orderId = "it-order-" + testId;
String operationKey = "reserve:" + orderId;
String correlationId = "it-" + testId;
```

Dùng **một operationKey xuyên các retries của cùng logical operation**, nhưng **key khác giữa các tests**. Không dùng `reserve-order-42` cố định cho tất cả integration tests khi chia sẻ provider idempotency store; keys trùng có thể khiến provider trả cached response từ run trước.

### 24.3. Cleanup committed state

Với HTTP full-flow, Order/PostgreSQL có thể đã commit dù Inventory retry fail. Rollback của JUnit test transaction không xóa committed rows của HTTP server thread hoặc Kafka listener. Cleanup theo `orderId`/event IDs hoặc dùng disposable database/schema, sau khi worker không còn xử lý key đó. Không `TRUNCATE` bảng chung trong teardown nếu CI chạy parallel.

### 24.4. Timeouts và tests đang chạy parallel

Hai test cùng cố gửi requests vào một WireMock server chậm có thể bị ảnh hưởng connection limits/scheduling, làm đo backoff timing sai. Kiểm tra delay bằng test cô lập với tolerance, hoặc điều khiển scheduler thuần; không viết assertion “sau đúng 100 ms phải có request thứ hai” khi runner chịu scheduling jitter.

## 25. Quan sát thực tế: metrics, logs và cách suy luận request count

Một observability model tốt đặt counters ở từng tầng:

```text
operationId      = reserve:order-42
eventId          = evt-17
deliveryAttempt  = 2
clientAttempt    = 3
httpStatus       = 503
retryReason      = inventory_transient_503
nextBackoffMs    = 400
retryBudgetLeft  = 0
outcome          = RETRIES_EXHAUSTED
```

Giá trị trên chỉ là ví dụ minh họa. Trong production, tránh dùng `operationId`, user ID, URL chứa PII hay dynamic order IDs làm **metric labels** vì có thể bùng cardinality hoặc lộ dữ liệu; dùng high-cardinality IDs trong traces/logs đã được kiểm soát. Đừng ghi Authorization tokens hoặc toàn raw bodies chứa dữ liệu nhạy cảm.

### 25.1. Nên log gì khi test fail?

- HTTP method/path, client type (WebClient, RestClient), actual base URL đã sanitize.
- Operation key và correlation ID test (không phải secret).
- Số **logical operations**, **retry attempts**, **WireMock requests received**.
- Sequence status/errors: 503, 503, 201; hoặc connect refused không có response.
- Retry policy configuration: max retries/attempts, backoff, jitter, `Retry-After`, overall deadline.
- Kafka eventId/topic/group/redelivery attempts nếu workflow có messaging.
- PostgreSQL committed business state: PENDING/CONFIRMED/RETRY_EXHAUSTED và outbox/inbox markers.
- WireMock scenario state/request journal (đã redact headers/bodies nhạy cảm).

### 25.2. Cẩn thận khi đọc WebClient retry hooks

`Retry.doBeforeRetry` và `RetrySignal.totalRetries()` giúp ghi nhận retry decisions. Một số API đếm từ **0** cho retry signal đầu tiên: `totalRetries()` mô tả số retries đã xảy ra **trước signal hiện tại** theo semantics Reactor. Đừng tự cộng vào HTTP request count mà không kiểm tra điều đang được đo. Số tín hiệu `doBeforeRetry` không bao gồm lần HTTP attempt đầu, còn những errors không retry cũng không tạo một `doBeforeRetry` cho attempt tiếp theo.

Để đếm HTTP thật, ưu tiên server journal hoặc instrumentation ở HTTP transport boundary. Trong adapter, dùng counter `Mono.defer`/retry listener theo đúng vị trí operator để đo **client attempt**.

## 26. Ma trận test gợi ý: response, retry, count và side effect

| Mã | Given | When | Then / bằng chứng chính |
| --- | --- | --- | --- |
| `HTTP01` | Inventory 201 | POST một lần | 1 request, parse ID thành công |
| `HTTP02` | 503→201 | Retry max=2 | 2 requests, cùng operation key |
| `HTTP03` | 503→503→201 | Retry max=2 | 3 requests, success |
| `HTTP04` | Luôn 503 | Retry max=2 | 3 requests, exhaustion error đúng |
| `HTTP05` | HTTP 400 | Reserve request sai | 1 request, không retry |
| `HTTP06` | HTTP 401 | Token không hợp lệ | Không retry mù quáng; refresh flow nếu contract cho phép |
| `HTTP07` | HTTP 403 | Thiếu quyền | 1 request, không retry |
| `HTTP08` | HTTP 404 | Resource không tồn tại | Policy không retry, trừ special contract |
| `HTTP09` | HTTP 409 | Idempotency/optimistic conflict | Mapping/re-read theo policy; không duplicate |
| `HTTP10` | HTTP 429 + Retry-After | Quota tạm bị chặn | Delay/skip theo budget, request count đúng |
| `HTTP11` | HTTP 503 + Retry-After | Server khuyến nghị delay | Delay policy rõ, không vượt deadline |
| `HTTP12` | HTTP 500 lỗi persistent | Reserve | Không retry vô hạn; policy classifier đúng |
| `HTTP13` | JSON malformed 200 | Reserve | Decode failure, không confirm sai |
| `NET01` | DNS failure | Client request | Client attempts có thể > 0, server nhận 0 |
| `NET02` | Connection refused | Client retry | Bounded attempts, không có HTTP status |
| `NET03` | Read timeout sau request | Client retry | Server có thể nhận request, same operation key |
| `NET04` | TLS trust failure | Client request | Fail bảo mật, không disable hostname verification |
| `POL01` | Fixed backoff | Retry nhiều lần | Số attempts và delay lower bounds hợp lý |
| `POL02` | Exponential + cap | Retry nhiều lần | Delay tính đúng với cap theo policy |
| `POL03` | Jitter bật | Nhiều operations | Delay range hợp lệ, không yêu cầu exact timestamp |
| `POL04` | Overall budget thấp hơn tổng delays | Retry operation | Không gửi request sau budget |
| `POL05` | Circuit OPEN | Request mới | Local rejection, 0 outbound HTTP |
| `POL06` | Subscription cancel giữa backoff | WebClient retry | Không phát thêm request sau cancel theo scope |
| `IDEM01` | 503→201 cùng operation | Retry | Tất cả requests cùng Idempotency-Key |
| `IDEM02` | Provider commit nhưng response mất | Retry | Một reservation nghiệp vụ nếu provider idempotent |
| `IDEM03` | Hai operations khác nhau | Hai keys khác nhau | Không reuse kết quả của test/operation khác |
| `FLOW01` | Kafka giao một event | HTTP client 3 attempts | 3 HTTP requests, 1 committed Order effect |
| `FLOW02` | Kafka redelivery cùng event | HTTP attempts mỗi delivery | Tổng count theo layer; dedupe business effect |
| `FLOW03` | Outbox committed, Inventory 503 | Consumer retry/fail | Outbox/inbox/Order state retryable đúng |
| `FLOW04` | Inventory 201 sau retries | Consumer commit DB | Order eventually CONFIRMED |
| `CI01` | Chạy test parallel | Mỗi test WireMock/ID riêng | Không đếm request test khác |
| `CI02` | Spring context reused | Container đổi port | Client không trỏ tới endpoint đã stop |

Một bộ test cân bằng không cần mỗi dòng là một full-flow `@SpringBootTest`. Dùng **unit tests** cho policy math, **HTTP adapter integration** cho request count/wire format và **full-flow integration** cho Kafka/PostgreSQL/outcome. Tên test nên nói rõ ranh giới.

## 27. Quy trình thiết kế test retry có thể review

### Bước 1 — Xác định chính xác contract

Viết ra:

```text
Operation            = Reserve stock for order
HTTP method/path     = POST /reservations
Retryable HTTP       = 503, 429 (with bounded Retry-After)
Nonretryable HTTP    = 400, 401, 403
Transport retry      = selected transient connect/read errors
Maximum attempts     = 3 INCLUDING first
Backoff              = 100 ms, then 200 ms, capped
Jitter               = production enabled; test deterministic
Overall deadline     = bounded by operation SLA
Idempotency key      = stable per order reservation operation
On retries exhausted = mark retryable state / propagate domain error
Proof of HTTP count  = WireMock requests received
Proof of business    = committed state / provider idempotency ledger
```

Đây là **policy minh họa**, không mặc định 429/503 luôn retry với mọi API. Cần thiết kế lại theo SLA, rate-limit agreement và mức độ an toàn của operation.

### Bước 2 — Kiểm tra một request thành công

Trước khi thêm retry, test `201` một lần: request path/headers/JSON đúng, DTO decode đúng. Nếu không làm bước này, lỗi serialization có thể bị hiểu nhầm thành lỗi retry policy.

### Bước 3 — Kiểm tra response sequence qua HTTP server thật

Dùng WireMock scenario 503→503→201, chạy adapter với retry config thực và assert:

- Success response.
- Server nhận đúng **ba** POST.
- Mọi requests có cùng operation key và đúng body.
- Không có extra attempts sau success.

### Bước 4 — Kiểm tra negative/no-retry và exhaustion

Test HTTP 400→một request, luôn 503→ba requests rồi error, 429→delay policy; dùng fault network riêng cho connect/read timeout.

### Bước 5 — Xác minh deadline/backoff

Policy unit test kiểm tra delays/jitter/budget; HTTP test với timing tolerance hoặc scheduler injection khi cần. Không phụ thuộc `sleep` để chờ chính xác số requests.

### Bước 6 — Tích hợp Kafka/PostgreSQL nếu nghiệp vụ cần

Khởi động PostgreSQL/Kafka Testcontainers, Inventory WireMock, tạo một order/event ID riêng. Bật publisher/consumer thực, chờ readiness; inject 503→success rồi assert **Order đã commit CONFIRMED** và request count theo **cả tầng Kafka lẫn HTTP**. Khi broker redeliver, giữ operation key và bảo đảm không nhân đôi side effect.

### Bước 7 — Kiểm tra chạy lại và CI parallel

Chạy tests đổi thứ tự/nhiều lượt. Với WireMock per-class phải reset state rõ, per-test thì stop sau khi retry flow kết thúc; không cleanup PostgreSQL trước khi worker quiescent. Nếu chạy một shared broker/DB, namespace keys/topic/group và ownership data phải xác định.

### Bước 8 — Ghi bằng chứng và kết luận vừa phạm vi

Báo cáo “three requests received by WireMock, parsed final 201, stable idempotency key” thay vì “Inventory production luôn retry đúng và không tạo reservation trùng”. Nếu chưa chạy provider implementation với persistence, **chưa có bằng chứng provider deduplication**.

## 28. Chẩn đoán khi số lần gọi thực tế sai dự kiến

```mermaid
flowchart TD
    A["Test đếm HTTP requests khác dự kiến"] --> B{"WireMock nhận request nào?"}
    B -->|"0 request"| C["Kiểm tra base URL, DNS/TCP/TLS, app context, circuit OPEN"]
    B -->|"1 request"| D{"Retryable error? Retry policy/proxy có kích hoạt?"}
    B -->|"Nhiều hơn dự kiến"| E["Kiểm tra retry lồng, Kafka redelivery, redirect, nhiều subscriptions"]
    B -->|"Đúng số lượng"| F{"Headers/body và business effect đúng?"}
    C --> G["So sánh client attempt counter với server journal"]
    D --> H["Xem exception classifier, operator order, @Retryable proxy"]
    E --> I["Đếm theo operationId, eventId, deliveryAttempt"]
    F -->|Không| J["Kiểm tra idempotency, JSON, DB commit, provider state"]
    F -->|Có| K["PASS theo boundary đã chứng minh"]
```

### Lỗi A: MaxAttempts=3 nhưng WireMock chỉ nhận một request

Kiểm tra có phải lỗi 503 đã được map thành response bình thường hay không. Với RestClient, nếu `onStatus` không ném exception, `RetryTemplate` không thấy failure để retry. Với WebClient, `onErrorResume` đặt **trước** `retryWhen` có thể hấp thụ lỗi thành fallback, khiến retry không kích hoạt. Một nguyên nhân khác: adapter method đã bị mock, hoặc `@Retryable` self-invocation bypass proxy.

### Lỗi B: WebClient `Retry.backoff(2)` tạo bốn HTTP requests

Kiểm tra request cuối có phải HTTP redirect hoặc retry nội bộ của HTTP client/proxy không, hoặc publisher bị subscribe **hai lần** trong test (một lần để log, một lần để assert). Xem Operator placement: có `retryWhen` ở tầng WebClient và Spring Retry ở tầng wrapper hay không. Nếu flow Kafka redeliver event, số HTTP requests ở một class test cũng có thể tăng dù adapter đúng policy.

### Lỗi C: WireMock nhận 0 requests nhưng retry counter là 3

Client có thể fail ở DNS, TCP connection, TLS hoặc circuit breaker trước khi tới stub. In effective base URL (không lộ secrets), check `getHost()/getMappedPort()`, Docker namespace và container readiness. Không thay `verify(3)` bằng `verify(0)` để bỏ qua sự thiếu kết nối.

### Lỗi D: Test 503→201 chạy riêng xanh nhưng chạy cả suite đỏ

WireMock scenario state/request journal có thể còn từ test trước; cùng server bị reset giữa hai methods concurrent; WebClient giữ base URL port cũ; hoặc request từ một background retry đến sau teardown. Tạo server riêng per-test, reset state theo đúng lifecycle, đợi retry flow quiescent và dùng operation IDs riêng.

### Lỗi E: Test đủ ba requests nhưng Order vẫn PENDING

HTTP success response không đồng nghĩa Kafka consumer đã commit PostgreSQL. Kiểm tra consumer transaction, outbox, event delivery, response decode, state machine và eventual completion. Dùng `Awaitility` trên committed DB/HTTP GET; nếu provider trả success nhưng `reservationId` thiếu, không được cập nhật CONFIRMED.

### Lỗi F: Ba requests cùng status, nhưng ba reservations thực

HTTP request count đúng nhưng **idempotency sai**. Kiểm tra key có đổi giữa retries, provider có chính sách dedupe thực và TTL đủ dài không, body có bị thay đổi không, server có lưu result theo key không. Đếm reservations ở provider test DB hoặc một API stateful có bằng chứng, không chỉ nhìn WireMock response sequence.

### Lỗi G: Backoff 100 ms nhưng test đo 150–300 ms

Đó có thể là scheduling và network overhead bình thường. Nếu test đo server-arrival intervals, nó bao gồm thời gian response trước và request tiếp theo. Kiểm tra lower bounds và overall deadline, không assert exact milliseconds. Nếu delay **nhỏ hơn cấu hình** hoặc bằng 0 liên tục, kiểm tra retry engine có đang dùng immediate retry hoặc `Retry-After` policy bị bỏ qua không.

### Lỗi H: Sau khi test cancel, WireMock còn nhận thêm POST

Kiểm tra có một subscription thứ hai, scheduler retry ở service khác, Kafka redelivery hoặc một request đã được gửi trước khi cancel nhưng đến server muộn. Dùng correlation IDs/timestamps và quan sát cancellation ở cả client/server. Không kết luận từ một lần `thenCancel()` rằng mọi HTTP side effect đã hoàn toàn bị thu hồi.

### Lỗi I: HTTP 429 lặp nhiều lần dù có Retry-After

Framework không tự động đọc header, parser có thể hiểu số giây thành milliseconds hoặc không dùng HTTP-date. Kiểm tra rate-limit policy, overall deadline và retry scheduler. Với quota dài hơn deadline, nên dừng/defer thay vì bombard provider.

### Lỗi J: Retry exhaustion trả HTTP 500 nhưng order đã commit

Đây có thể là **committed-before-external-failure**: Order đã persist và worker gọi Inventory sau commit. Client retry `POST /orders` phải dùng idempotency để không tạo order mới. Test kiểm tra committed Order/outbox và trạng thái retryable trước khi kết luận lỗi 500 đồng nghĩa rollback.

## 29. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài A — Đếm requests qua WebClient thật

Khởi động WireMock dynamic port với scenario 503→503→201, dùng `WebClient` và `Retry.backoff(2,100ms)`:

1. Gửi `POST /reservations` qua network thật, parse JSON response.
2. Assert HTTP status cuối tương ứng success, `reservationId` không rỗng.
3. Assert journal nhận **ba** POST, với cùng operation key và cùng body.
4. Thay `Retry.backoff(2,...)` thành `Retry.backoff(3,...)` và giải thích tổng attempts tối đa đổi thế nào.
5. Dùng một `Mono.defer` counter riêng để so sánh số subscriptions với số HTTP requests stub nhận.

### Bài B — Lỗi không retry và retry exhaustion

Tạo các response cố định: 400, 401, 503, 429:

- Với 400/401: nếu policy không refresh token, assert đúng **một request**.
- Với luôn 503: maxRetries=2, assert **ba requests** và lỗi exhaustion/domain.
- Với 429 + `Retry-After`: test parser/delay policy riêng, sau đó gửi HTTP thật và xác minh behavior.
- Thử một JSON body malformed nhưng status 200, xác minh không retry parse error trừ khi contract có lý do rõ.

### Bài C — RestClient và Spring Retry

Viết `InventoryRestClient` dùng `RetryTemplate.maxAttempts(3)`. Dùng cùng WireMock scenario và đếm ba requests. Sau đó chuyển sang `@Retryable` trên Spring bean; gọi method trực tiếp bằng `new` rồi gọi qua Spring proxy, quan sát vì sao AOP retry có thể không chạy trong cách gọi đầu.

### Bài D — Read timeout và số calls thực tế

Cho WireMock nhận request nhưng delay response 2 giây, client có response timeout 500 ms:

1. Assert client phát lỗi timeout/transport theo adapter policy.
2. Kiểm tra WireMock có nhận request dù client không nhận response hay không.
3. Nếu retry, giữ cùng idempotency key.
4. Giải thích tại sao không thể kết luận provider chưa tạo reservation.
5. Đề xuất provider-state verification cho một reservation sau nhiều attempts.

### Bài E — Retry lồng Kafka và HTTP

Dùng PostgreSQL/Kafka Testcontainers + Inventory WireMock:

1. Tạo order và outbox committed với `eventId` riêng.
2. Kafka consumer nhận event, WebClient retry ba lần rồi fail; consumer được redeliver event một lần có kiểm soát.
3. Đếm consumer deliveries và HTTP requests theo `eventId`.
4. Buộc retry tiếp nhận success, assert Order eventually `CONFIRMED`.
5. Kiểm tra idempotency key không đổi giữa mọi deliveries/attempts.
6. Đảm bảo chỉ một committed business effect và cleanup không xóa dữ liệu test khác.

### Bài F — Backoff, jitter và overall deadline

Viết một policy thuần trả delays cho các retry attempts 1–3 với exponential multiplier=2 và max cap. Kiểm tra:

- Dãy delay không vượt cap.
- Jitter nằm trong khoảng chính sách (không hardcode random value).
- Header `Retry-After: 3` được parse là ba giây, không phải 3 ms.
- Nếu delay dự kiến dài hơn remaining deadline, không gửi HTTP attempt tiếp theo.
- Khi circuit breaker OPEN, không có outbound HTTP request.

### Câu hỏi tự kiểm tra

1. `maxAttempts=3` của Spring Retry và `Retry.max(3)` của Reactor khác nhau thế nào?
2. Vì sao `verify(inventoryGateway.reserve())` một lần không chứng minh chỉ có một HTTP request?
3. Vì sao một connect refusal có thể tạo ba retry attempts nhưng WireMock nhận 0 requests?
4. Retry 503 và retry 400 khác nhau ở điểm nào?
5. `Retry-After` có bắt buộc mọi HTTP client library tự xử lý không?
6. Khi bật jitter, vì sao không nên assert thời gian cách hai requests chính xác 100 ms?
7. Vì sao tạo `Idempotency-Key` trong `Mono.defer` bị resubscribe có thể gây duplicate reservations?
8. `WebClient.retryWhen` có retry cả những thao tác trước nó trong publisher chain không?
9. `@Retryable` bị ảnh hưởng ra sao bởi Spring self-invocation?
10. Nếu Kafka giao cùng event hai lần và mỗi delivery có ba HTTP attempts, upper bound đơn giản là bao nhiêu?
11. HTTP server trả 201 có chứng minh Order consumer đã commit `CONFIRMED` vào PostgreSQL không?
12. Trong một HTTP write timeout, provider có thể đã commit effect không?
13. Vì sao `CircuitBreakerOpenException` không nên bị hiểu là Inventory HTTP 503?
14. Test socket thật tới WireMock chứng minh được gì mà contract verification/provider test vẫn cần kiểm tra thêm?
15. Nếu test chạy song song và cùng reset WireMock scenario, có thể gây false pass/fail gì?

## 30. Checklist trước khi merge HTTP retry integration tests

- [ ] Policy xác định rõ **max attempts tính cả lần đầu** hay **max retries sau lần đầu**.
- [ ] Retryable statuses/exception types được phân loại tường minh; không retry mù quáng 400/401/403.
- [ ] Đã tính **per-attempt timeout**, tổng backoff và **overall operation deadline**.
- [ ] Backoff/jitter có cap; `Retry-After` được xử lý theo contract chứ không giả định tự động.
- [ ] Kiểm thử policy math/scheduler tách khỏi bài test HTTP transport có timing jitter.
- [ ] HTTP client thật gọi WireMock/MockWebServer trên port động, không chỉ Mockito verify method.
- [ ] Request journal xác minh count, HTTP method, path, headers, body và operation key.
- [ ] Test tách **client attempts** với **requests thực server nhận**.
- [ ] Có scenario thành công 503→503→201 với ba requests theo policy mẫu.
- [ ] Có scenario luôn 503 và exhaustion với đúng request budget.
- [ ] Có scenario 400/validation nonretry với đúng một request.
- [ ] Có test 429/Retry-After nếu provider contract yêu cầu.
- [ ] Có test DNS/TCP/TLS/read timeout đúng fault layer khi thuộc scope.
- [ ] `WebClient` `retryWhen` đặt đúng vị trí để không replay persistence side effect không cần thiết.
- [ ] Spring Retry `@Retryable` được gọi qua proxy nếu dùng AOP; test không chỉ tạo bean bằng `new`.
- [ ] Mọi attempts của một operation gửi cùng idempotency key; các tests khác có keys khác nhau.
- [ ] Đếm HTTP requests **không bị nhầm** thành số reservations nghiệp vụ đã tạo.
- [ ] Với write timeout, test không giả định provider chưa xử lý request.
- [ ] Kafka retry/redelivery và HTTP retry budgets được xét đồng thời, tránh amplification.
- [ ] Full-flow test đọc **committed PostgreSQL state** sau workflow, không dừng ở HTTP 202/Kafka producer ack.
- [ ] WireMock scenario/request journal được reset theo scope, không ảnh hưởng cases chạy parallel.
- [ ] Context cache và Testcontainers lifecycle không giữ base URL/port container đã dừng.
- [ ] CI không gọi nhầm production/staging endpoints hoặc dùng credentials thật.
- [ ] Test cleanup chờ retry tasks quiescent, xóa đúng order/event/resource thuộc test.
- [ ] Test failure logs có sequence status/errors, request count và correlation ID đã sanitize, không lộ token/PII.
- [ ] Tên test và báo cáo nói rõ đang chứng minh policy thuần, HTTP stub request count hay full-flow business effect.

## 31. Tổng kết

**Retry, backoff và số lần gọi thực tế** không thể được kiểm chứng chỉ bằng một assertion “cuối cùng thành công”. Cần phân biệt lần gọi nghiệp vụ, lần thực thi callback, số retries, subscription, physical HTTP requests và business side effects. Với Spring Retry, `maxAttempts=3` thông thường tính cả lần đầu; với Reactor `Retry.max(2)` có thể tạo ba subscriptions/HTTP exchanges. Backoff, jitter, `Retry-After` và timeout tổng quyết định **chi phí thời gian và tải xuống dependency**, không phải những tùy chọn chỉ để làm test xanh.

Hãy dùng **JUnit 5 và HTTP stub trên socket thật** để đếm requests mà server thực nhận, kiểm tra status sequence, headers/body và idempotency key. Tách test lỗi HTTP 503 với DNS/TCP/TLS failures vì ba attempts của client không nhất thiết bằng ba requests ở provider. Với hệ thống Order có Kafka và PostgreSQL, còn phải tính **redelivery, transaction đã commit, retry lồng nhau và provider side effects**; một HTTP request có thể đã tạo reservation dù response bị timeout. Kết hợp **Spring TestContext, Testcontainers, fixture cô lập, polling có giới hạn và cleanup đúng phạm vi** để bảo đảm suite ổn định trong CI. Kết luận chính xác nhất của một bài test retry là: **ở ranh giới đã xác định, có đúng số attempts/requests được phép, trong đúng retry budget, với cùng operation identity và với trạng thái nghiệp vụ cuối đúng hợp đồng**.
