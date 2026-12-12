# Phân biệt bằng chứng từ contract test với bằng chứng từ kết nối thật

## 1. Mục tiêu: một bài test xanh đang chứng minh điều gì?

Một consumer gửi HTTP request đến Inventory API. Consumer contract test xanh vì WireMock/Pact mock trả đúng JSON đã thỏa thuận. Provider contract verification cũng xanh vì phiên bản Inventory hiện tại có thể trả JSON đó. Nhưng khi Order Service được triển khai lên một môi trường thật, lời gọi vẫn có thể thất bại: DNS phân giải sai, TLS không tin CA, token không hợp lệ, cổng bị chặn hoặc client không kết nối được đến provider. **Hợp đồng tương thích không tự tạo ra đường kết nối hoạt động.**

Chiều ngược lại cũng xảy ra: một bài HTTP integration test gọi được Inventory staging và nhận `200 OK`, nhưng một consumer đời cũ vẫn có thể bị lỗi nếu provider bỏ trường `reservationId` hoặc thay đơn vị `expiresAt` mà bài test không kiểm tra. **Kết nối thành công không tự chứng minh mọi phiên bản consumer còn tương thích.**

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**. Công cụ thực hành gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để xây dựng suite ổn định trên CI. Bài trong chương **Dữ liệu và hợp đồng** tập trung vào việc xác định loại **bằng chứng** mà mỗi phương pháp kiểm thử cung cấp, giới hạn của bằng chứng đó và cách kết hợp thành một chiến lược đáng tin.

Sau bài học, bạn có thể:

- Phân biệt **consumer contract test**, **provider verification**, **schema compatibility check** và **integration test kết nối thật**.
- Chỉ rõ mỗi bài test có thể và không thể chứng minh về HTTP, Kafka, database, DNS/TLS, authentication, transaction và dữ liệu.
- Thiết kế fixtures/matchers thực tế để contract test không chỉ xác nhận ví dụ quá đơn giản.
- Sử dụng JUnit 5, Spring Boot, Testcontainers và HTTP stub để xây lớp bằng chứng bổ sung, không trùng lặp vô ích.
- Đề xuất quality gates cho CI trước khi publish contract, deploy provider hoặc phát hành consumer.
- Đọc một kết quả test xanh mà không tuyên bố vượt quá phạm vi đã được kiểm chứng.

**Thông điệp chính:** contract test chứng minh **một tập tương tác được mô tả phù hợp với thỏa thuận đã được kiểm tra**; integration test với dependency thật chứng minh **một kết nối và hành trình chạy cụ thể hoạt động trong điều kiện test**. Cả hai đều cần thiết khi rủi ro tồn tại ở cả biên giới dữ liệu lẫn biên giới vận hành.

## 2. Ví dụ xuyên suốt: Order, Inventory, PostgreSQL và Kafka

Giả sử hệ thống Order nhận `POST /orders` rồi:

1. `OrderService` ghi đơn `PENDING` và `outbox_events` trong cùng PostgreSQL transaction.
2. Outbox publisher gửi event `order.created` tới Kafka.
3. `ReservationConsumer` xử lý event, gửi `POST /reservations` tới Inventory HTTP API.
4. Inventory trả reservation ID hoặc thông tin từ chối; consumer cập nhật order thành `CONFIRMED` hoặc `REJECTED`.
5. Client truy vấn `GET /orders/{id}` để biết trạng thái cuối.

```mermaid
flowchart LR
    U["HTTP Client"] --> OA["Order API"]
    OA --> OS["Order Service"]
    OS --> DB[("PostgreSQL")]
    DB --> OP["Outbox Publisher"]
    OP --> K[("Kafka topic order.created")]
    K --> RC["Reservation Consumer"]
    RC --> IC["Inventory HTTP Client"]
    IC --> INV["Inventory Provider"]
    RC --> DB
```

Trong luồng này tồn tại những **hợp đồng** và những **kết nối** khác nhau:

| Ranh giới | Hợp đồng cần thống nhất | Điều kiện kết nối/chạy thực |
| --- | --- | --- |
| Client ↔ Order API | Method, path, status, JSON fields, lỗi, authentication semantics | HTTP listener, routing, filters, TLS/gateway nếu có |
| Outbox producer ↔ Kafka consumer | Topic, key, event schema, version, optional/required fields | Bootstrap/advertised listener, topic/ACL, subscription, offset, serialization |
| Order/consumer ↔ PostgreSQL | Bảng/cột/constraint, transaction semantics, migration | Driver, connection URL, credentials, schema, commit/isolation |
| ReservationConsumer ↔ Inventory | Request/response schema, status, timeout/retry expectations | DNS, proxy, TLS, token, socket, rate-limit, provider availability |
| Order client ↔ trạng thái cuối | Ý nghĩa `202`, idempotency, eventual consistency | Publisher/consumer thực chạy, dữ liệu đã commit, retry/compensation |

Một công cụ không thể tự kiểm chứng mọi hàng của bảng. Hãy luôn trả lời: **test nằm ở phía nào của ranh giới, thành phần nào là thật, thành phần nào được giả lập, và kết quả nào được quan sát?**

## 3. Định nghĩa contract test: tương thích của giao diện quan sát được

**Contract test** kiểm tra một tập kỳ vọng cụ thể về cách hai hệ thống trao đổi dữ liệu hoặc xử lý interaction. Có hai hướng thường gặp:

- **Consumer-driven contract (CDC):** consumer mô tả những request nó sẽ gửi và những phần của response nó thực sự dựa vào; provider xác minh implementation của mình có thể đáp ứng các kỳ vọng đã công bố.
- **Provider-owned contract/schema testing:** provider công bố OpenAPI/AsyncAPI/JSON Schema/Avro/Protobuf hoặc các hợp đồng khác; tests kiểm tra implementation và consumer tương thích với hợp đồng đã chọn.

Contract không nhất thiết chỉ là hình dạng JSON. Nó có thể gồm **method, path, headers, status, mandatory fields, kiểu dữ liệu, enum, business identifier, lỗi dự kiến và một số quy tắc ngữ nghĩa**. Tuy nhiên, một contract quá rộng thành toàn bộ business flow có thể khó ổn định; một contract quá lỏng chỉ kiểm tra `status=200` thì không có giá trị ngăn incompatibility.

### 3.1. Consumer contract test làm gì?

Consumer test thường:

1. Khai báo một interaction (request đúng kiểu, response cần thiết).
2. Dùng mock provider được cấu hình từ contract/DSL để consumer gọi thật vào mock server.
3. Assert consumer có thể gửi request hợp lệ và **parse/use dữ liệu** theo business behavior.
4. Sinh một artifact contract (ví dụ pact) hoặc so với contract được lưu/phiên bản hóa.

Nó chứng minh **consumer code tương tác được với mô hình provider được khai báo**, không chứng minh provider production đang chạy.

### 3.2. Provider verification làm gì?

Provider verification lấy những interactions trong contract (và provider states tương ứng), gọi provider implementation theo harness, rồi kiểm tra response so với những matchers/rules từ contract. Nó chứng minh **phiên bản provider được chạy trong lần verify đáp ứng các interactions đã thử**.

Nó không tự chứng minh provider đang deploy cùng binary, secret, ingress và network ở production. Provider có thể được verify trong process test, ở random port hoặc trên một endpoint được phép dùng; ý nghĩa **network** còn phụ thuộc topology cụ thể.

### 3.3. Schema compatibility check là một lớp khác

Một event schema registry có thể xác nhận thay đổi Avro/Protobuf/JSON Schema thỏa quy tắc compatibility đã cấu hình. Đây là **bằng chứng ở mức schema**, không đồng nghĩa:

- Producer thật đã serialize event thành công.
- Kafka broker nhận được message.
- Consumer đúng phiên bản giải mã và xử lý business logic đúng.
- Trường mới/missing giữ nguyên ý nghĩa nghiệp vụ.

Schema tương thích về cú pháp vẫn có thể sai ngữ nghĩa, ví dụ cùng kiểu `integer` nhưng đổi từ **đơn vị cent** sang **đơn vị đồng** mà không đổi field name.

## 4. Định nghĩa “kết nối thật”: cần nói rõ thật ở tầng nào

**Integration test kết nối thật** sử dụng những thành phần triển khai thực để thực hiện một interaction qua protocol hoặc dependency thực. Có nhiều mức “thật”:

| Kiểu test | Có socket tới server? | Có database/broker thật? | Có provider bên ngoài thật? |
| --- | --- | --- | --- |
| JUnit gọi trực tiếp `OrderService` | Không nhất thiết | Tùy cấu hình | Tùy cấu hình |
| `@WebMvcTest` + `MockMvc` | Không mở HTTP server socket | Thường không | Thường không |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | **Có** tới Order server | Chỉ khi cấu hình DB/broker thật | Chỉ khi trỏ tới provider thật |
| `@DataJpaTest` + PostgreSQL Testcontainers | Driver kết nối PostgreSQL thật | **PostgreSQL thật** | Không |
| WebClient → WireMock trên port thật | **Có** HTTP socket tới stub | Không bắt buộc | **Không**: stub không phải provider |
| Kafka producer/consumer → broker Testcontainers | TCP đến Kafka broker thật | **Kafka thật** | Không có bên ngoài nếu test tự sở hữu broker |
| E2E staging đã được cho phép | Có, theo topology staging | Có thể có | Có, nếu thật sự gọi provider staging |

Một HTTP client thực sự mở TCP socket tới **WireMock** là bằng chứng có HTTP transport, headers và request serialization qua socket — nhưng **không** phải bằng chứng Inventory provider đã triển khai contract. Ngược lại, một provider verification sử dụng `MockMvc` không có socket thật vẫn có giá trị lớn trong kiểm tra compatibility.

### 4.1. “Thật” không phải chỉ một cờ boolean

Hãy mô tả bốn chiều:

1. **Implementation:** handler, serializer, repository, consumer có dùng code sản phẩm hay fake/mock?
2. **Transport:** gọi Java method, mock servlet exchange hay socket/protocol thật?
3. **Dependency:** PostgreSQL/Kafka/HTTP stub hay provider thực, và version nào?
4. **Environment:** local JVM/Testcontainers/CI runner/staging/production-like network có DNS/TLS/auth như thế nào?

Một test có thể rất thật ở trục transport nhưng dùng dữ liệu giả; một test contract có thể dùng provider implementation thật nhưng không kết nối network bên ngoài. Sự khác biệt này phải xuất hiện trong tên test, mô tả suite và báo cáo CI.

## 5. Ma trận bằng chứng: một kết quả PASS không bao trùm tất cả

| Khẳng định cần chứng minh | Consumer contract test | Provider verification | Schema compatibility | Integration test kết nối thật |
| --- | --- | --- | --- | --- |
| Consumer xây đúng HTTP request theo contract | **Có**, với tương tác đã mô tả | Không trực tiếp | Không | **Có**, với request đã chạy nếu assert |
| Provider implementation đáp ứng interactions | Không | **Có**, với provider state/harness được verify | Không | Có thể, nếu gọi provider thật và assert sâu |
| JSON/event fields có kiểu và required/optional đúng | Có, cho dữ liệu đã kiểm | Có, cho provider response | **Có**, theo schema/rule | Có, cho payload đã chạy |
| Phiên bản cũ và mới tương thích | Có thể hỗ trợ qua contract versions | Có thể qua matrix verify | Có theo compatibility mode | Chỉ nếu suite chạy đủ version combinations |
| HTTP/TCP/DNS/TLS/ACL tới đích đang hoạt động | **Không** với mock | Chỉ nếu verification dùng đúng network cần chứng minh | Không | **Có**, trong môi trường và route đã thử |
| Kafka broker, topic, offset, subscriber hoạt động | Không, nếu chỉ mock consumer | Không | Không | **Có**, khi producer/broker/consumer thật được chạy và quan sát |
| PostgreSQL constraint/transaction thật | Không | Không nếu provider state giả lập DB | Không | **Có**, với PostgreSQL thật và assertion commit/rollback |
| Retry, idempotency, eventual outcome | Chỉ phần đã mô hình hóa | Chỉ behavior có thể kích hoạt trong verify | Không | Có, nếu có fault/scenario và business assertions |
| Production đang khỏe ở thời điểm deploy | Không | Không | Không | **Không chắc**: CI/staging khác production |

**Ký hiệu “Có” có điều kiện:** một test chỉ là bằng chứng cho **những cases, phiên bản, assertions và môi trường đã thực sự chạy**. Ngay cả một E2E test xanh trên staging không đảm bảo production sẽ không gặp DNS outage sau đó.

### 5.1. Hai suy luận sai phổ biến

**Sai 1:** “Pact tests đều xanh, vậy không cần integration tests.”

Pact có thể xác nhận request/response compatibility, nhưng không xác minh DNS, TLS, authorization của môi trường deploy, Kafka listeners hoặc transaction thật.

**Sai 2:** “POST qua port thật trả 200, vậy không cần contract tests.”

Một request có thể chưa đủ bảo vệ các consumer phiên bản cũ; test có thể không assert trường optional/required, các error statuses, enum mới, pagination, timezone hoặc schema evolution.

**Đúng hơn:** dùng contract tests để kiểm tra sự tương thích đã thống nhất; dùng focused integration tests để chứng minh đường đi thực và semantics khi các thành phần hợp tác.

## 6. Hợp đồng HTTP mẫu: càng cụ thể càng có giá trị

Giả sử `ReservationConsumer` gọi Inventory:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-order-42

{"orderId":"order-42","sku":"BOOK-1","quantity":2}
```

Provider trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "reservation-73",
  "status": "RESERVED",
  "expiresAt": "2030-04-01T10:15:30Z"
}
```

Một hợp đồng có ích cần xác định:

| Thuộc tính | Ví dụ kỳ vọng | Vì sao quan trọng |
| --- | --- | --- |
| Method/path | `POST /reservations` | Sai route làm consumer không gọi đúng API |
| Headers | `Content-Type`, `Idempotency-Key` | Serialization và chống side effect trùng |
| Request body | `orderId` string, `quantity` positive integer | Provider cần dữ liệu hợp lệ |
| Status | `201` với success | Consumer xử lý đúng trạng thái tạo reservation |
| Response fields | `reservationId`, `status`, `expiresAt` | Consumer không thể xác nhận nếu thiếu ID |
| Format | `expiresAt` ISO 8601 UTC instant | Tránh parser/timezone sai |
| Error responses | 400, 409, 429, 503 theo contract | Retry và mapping phải đúng lỗi |
| Ngữ nghĩa | Một operation key không tạo hai reservation | Cần thêm behavioral test, không chỉ JSON schema |

Trường nào consumer **không sử dụng** có thể không cần assertion quá chặt trong CDC; buộc provider trả đúng từng field ngoài nhu cầu dễ khiến contract brittle. Nhưng các trường **consumer dựa vào** phải được ràng buộc đủ: type, required, enum domain và một vài value examples.

### 6.1. Contract không nên chỉ chứa một “happy path”

Nếu consumer code có `switch(status)` giữa `RESERVED`, `OUT_OF_STOCK` và `RETRYABLE_ERROR`, một contract chỉ xác minh `RESERVED` chưa bảo vệ các nhánh còn lại. Hãy ưu tiên interactions theo **consumer dependency thật**:

- Thành công: reservation ID không rỗng, state hợp lệ.
- Không đủ hàng: response domain đúng, không retry vô hạn.
- Request không hợp lệ: 400 với error code có cấu trúc.
- Throttle/temporary unavailable: 429/503 và metadata retry nếu contract quy định.
- Duplicate idempotency key: kết quả giống lần đầu hoặc 409 theo một policy duy nhất.

Đừng biến contract thành test SLA/latency hoặc test failover cả hệ thống; những thuộc tính đó phù hợp hơn với integration/performance/resilience tests.

## 7. Consumer-driven contract: một ví dụ Pact có chủ đích

Công cụ như **Pact** cho phép định nghĩa interaction từ phía consumer. Ví dụ dưới đây là **mẫu minh họa** với Java/JUnit 5; method và annotation cụ thể phụ thuộc phiên bản Pact JVM đang dùng, nên khi áp dụng phải đồng bộ dependencies và API thực tế của phiên bản dự án.

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryConsumerContractTest {

    @Pact(consumer = "order-service", provider = "inventory-service")
    V4Pact reservationContract(PactDslWithProvider builder) {
        return builder
            .given("SKU BOOK-1 has two units available")
            .uponReceiving("a reservation request")
            .path("/reservations")
            .method("POST")
            .headers("Content-Type", "application/json")
            .body("""
                {"orderId":"order-42","sku":"BOOK-1","quantity":2}
                """)
            .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body("""
                {
                  "reservationId":"reservation-73",
                  "status":"RESERVED",
                  "expiresAt":"2030-04-01T10:15:30Z"
                }
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reservationContract")
    void parsesReservationFromContractMock(MockServer mockServer) {
        InventoryHttpClient client =
            new InventoryHttpClient(mockServer.getUrl());

        Reservation result =
            client.reserve("order-42", "BOOK-1", 2);

        assertThat(result.reservationId()).isNotBlank();
        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

**Ghi chú kỹ thuật:** DSL trên mô tả ý tưởng, không cam kết compile nguyên xi ở mọi Pact version. Với Pact V4 cần dùng API builder và body matcher tương ứng; có thể dùng `PactDslJsonBody` thay vì string body để ràng buộc **kiểu, format và matchers**. Khi tích hợp dự án thật, dùng type/import phù hợp, khai báo provider states và xác nhận generated pact artifact. Không chạy thử JUnit/Gradle trong nhiệm vụ viết nội dung này.

### 7.1. Hai bằng chứng khi consumer test xanh

Nếu test trên xanh, ta có bằng chứng rằng:

1. Consumer HTTP client đang kiểm tra gửi request tương thích với **mock server do contract cấu hình**.
2. Consumer parse và sử dụng được response **mẫu theo contract**.

Không có bằng chứng nào từ test này rằng:

- Inventory provider đang triển khai thật interaction đó.
- DNS `inventory.internal` phân giải được.
- TLS certificate, OAuth/JWT hoặc mTLS hợp lệ.
- Rate-limit, network timeout, eventual commit hoặc Kafka offset hoạt động.

Để chứng minh provider implementation, **provider verification** phải chạy riêng với chính contract đã publish. Để chứng minh đường kết nối/runtime, còn cần integration tests ở topology thích hợp.

### 7.2. Matcher quá chặt hoặc quá lỏng

```text
Quá chặt:
  reservationId bắt buộc bằng "reservation-73"
  -> provider hợp lệ trả ID khác cũng fail.

Quá lỏng:
  toàn bộ response chỉ cần là một JSON object
  -> provider bỏ reservationId mà vẫn pass.

Hợp lý:
  reservationId là string không rỗng;
  status thuộc tập giá trị consumer xử lý;
  expiresAt là timestamp có format thống nhất.
```

Với dynamic IDs, dùng type/regex matcher hoặc matcher có ngữ nghĩa được framework hỗ trợ, không cố định một giá trị test. Với các field bảo đảm nghiệp vụ như `status` hoặc `currency`, chỉ type matcher `string` có thể chưa đủ.

## 8. Provider verification: chứng minh phía cung cấp đáp ứng contract

Consumer và provider thường do các đội khác nhau triển khai, phiên bản release không đồng bộ. Provider verification lấy **những contract của consumers liên quan** và chạy chúng với provider implementation ở trạng thái đã được kiểm soát.

```mermaid
flowchart TD
    C["Order Consumer Test"] --> P["Pact artifact"]
    P --> B["Contract broker / artifact store"]
    B --> V["Inventory Provider Verification"]
    V --> R{"Provider đáp ứng interactions?"}
    R -->|Có| G["Compatibility evidence theo versions"]
    R -->|Không| F["Chặn thay đổi breaking hoặc thương lượng contract"]
```

Một bước verify tốt cần:

- Xác định **contract version và consumer version** đang xác minh.
- Chạy provider code thật cho những endpoints liên quan.
- Thiết lập **provider state** rõ (ví dụ SKU còn hàng hoặc đã hết hàng).
- Kiểm tra response status, headers, body matchers, không chỉ `200 OK`.
- Dọn provider-state fixture và bảo đảm test không phụ thuộc chạy theo thứ tự.
- Công bố verification result kèm provider version/build identifier để quyết định deploy có cơ sở.

### 8.1. Provider state không có nghĩa là ghi thẳng vào production DB

Ví dụ provider state `"SKU BOOK-1 has two units available"` có thể được setup bằng test fixture hoặc state-change endpoint **chỉ tồn tại trong test environment được kiểm soát**. Không đưa một endpoint “đặt tồn kho giả” vào production chỉ để chạy contract tests.

Nếu provider verification sử dụng mock repository bên trong, nó có thể chứng minh HTTP mapping/serialization nhưng không chứng minh persistence thật. Nếu mục tiêu bảo vệ provider semantics phụ thuộc DB constraint, hãy chạy provider verification với database test thật hoặc bổ sung focused DB integration test.

### 8.2. Verification với server thật chưa đủ để gọi là E2E production

Provider có thể được khởi động ở random port rồi verifier thực hiện HTTP qua socket. Lúc ấy có **cả bằng chứng contract và bằng chứng HTTP loopback tới provider test instance**. Nhưng nó vẫn chưa chứng minh DNS/TLS/auth/ingress của production hay sự tồn tại của mọi dependent service. Cần mô tả chính xác môi trường, không phân loại chỉ theo công cụ Pact.

### 8.3. Đừng tự động cộng “provider tests xanh” thành “mọi consumer đều an toàn”

Provider có thể chỉ verify những contract đã publish, có contract mới chưa được consumer phát hành, hoặc có consumer vẫn chạy phiên bản cũ chưa được liệt kê. Cần chọn đúng phạm vi phiên bản consumer đang triển khai và các phiên bản sẽ được triển khai; verification của một interaction không đại diện cho toàn bộ client ecosystem.

## 9. OpenAPI và Spring Cloud Contract: cùng bài toán, bằng chứng khác cách thu thập

Không phải dự án nào cũng dùng Pact. Các hợp đồng HTTP có thể được biểu diễn bằng **OpenAPI**, **Spring Cloud Contract** hoặc một DSL/schema tự quản, miễn là team có quy trình xác minh **implementation** và **consumer compatibility**.

### 9.1. OpenAPI là tài liệu mô tả, không phải kết quả kiểm chứng

Một OpenAPI document mô tả method/path, request/response schemas, status codes và security schemes. Bản thân việc lưu file OpenAPI vào repository **chưa chứng minh** runtime trả đúng mô tả đó.

Một chiến lược kiểm chứng gồm:

1. **Lint/validate spec:** phát hiện lỗi cấu trúc của OpenAPI.
2. **Check compatibility/diff:** đánh giá thay đổi breaking đối với version trước, theo một bộ quy tắc thống nhất.
3. **Implementation conformance test:** gửi request vào provider implementation rồi đối chiếu response với schema/status.
4. **Consumer tests:** chạy consumer code với provider mock được tạo hoặc cấu hình dựa trên spec.
5. **Integration/network test:** gọi một server thật qua HTTP, với dependency cần thiết.

Mỗi lớp là một bằng chứng khác nhau. Một công cụ “generate client từ OpenAPI” giúp giảm sai khớp ở compile time nhưng **không tự chứng minh** TLS, deployment, database transaction hoặc behavior sai ngữ nghĩa.

### 9.2. Spring Cloud Contract phù hợp thế nào?

**Spring Cloud Contract** có thể mô tả một HTTP interaction bằng DSL, sinh provider tests và consumer stubs theo khả năng của phiên bản đang dùng. Một contract mẫu về ý tưởng:

```groovy
Contract.make {
    description "Reserve stock successfully"
    request {
        method POST()
        url "/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "order-42",
            sku: "BOOK-1",
            quantity: 2
        )
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "reservation-73",
            status: "RESERVED"
        )
    }
}
```

Đây là DSL **minh họa**, không phải cấu hình build hoàn chỉnh. Các hàm/matchers, package và Gradle/Maven plugin thay đổi theo phiên bản Spring Cloud Contract. Phải chọn DSL và plugin tương thích với Spring Boot/Spring Cloud version của dự án.

Nếu generated provider test chạy với `MockMvc`, nó có thể chứng minh controller/provider behavior của interaction **mà không mở TCP port**. Nếu generated stub được consumer dùng thay provider thật, nó chứng minh consumer behavior với **stub**. Một bài test Socket/DB/Kafka thực vẫn cần được thiết kế riêng.

### 9.3. Tránh contract test chỉ xác nhận stub tự dựng

Một phản mẫu:

```text
Order consumer test:
  tự viết WireMock response {"status":"RESERVED"}
  assert consumer trả RESERVED

Inventory provider test:
  tự viết một response mẫu khác
  assert code đơn lẻ trả RESERVED
```

Hai test trên có thể cùng xanh nhưng **không chia sẻ artifact hợp đồng** và không kiểm tra cùng interaction/version; đó chưa phải một vòng consumer-driven contract hoàn chỉnh. Muốn có compatibility evidence, cần liên kết kỳ vọng consumer với provider verification hoặc specification conformance có cơ chế kiểm tra sự phù hợp tương ứng.

## 10. Hợp đồng event Kafka: schema hợp lệ chưa đủ cho message delivery

Kafka chỉ vận chuyển records; một sự kiện như `order.created` còn có contract về **topic, key, payload, headers, partitioning và meaning**.

Ví dụ:

```json
{
  "eventId": "evt-8d2a",
  "eventType": "order.created",
  "eventVersion": 2,
  "orderId": "order-42",
  "externalOrderId": "customer-order-42",
  "sku": "BOOK-1",
  "quantity": 2,
  "createdAt": "2030-04-01T10:00:00Z"
}
```

Một contract consumer có thể yêu cầu:

- `eventId` là ID không rỗng, ổn định khi redelivery.
- `orderId` và `externalOrderId` có ý nghĩa và kiểu xác định.
- `quantity` là số nguyên dương.
- `eventType` là `order.created`; `eventVersion` có quy tắc nâng cấp.
- `createdAt` dùng timestamp có timezone/UTC rõ.
- Message key được chọn theo `orderId` nếu cần ordering theo aggregate.
- Consumer hiểu extra fields/unknown enum theo chiến lược compatibility đã thống nhất.

Một JSON schema có thể xác minh required fields và types, nhưng **không biết** outbox publisher đã gửi đúng topic hay consumer group nào đã commit offset.

### 10.1. Backward, forward, full compatibility là gì?

Các thuật ngữ thường dùng:

| Tên quy tắc | Cách hiểu khái quát | Cần kiểm tra |
| --- | --- | --- |
| Backward compatibility | Consumer/schema mới đọc được dữ liệu cũ | Default/optional fields, enum, type changes |
| Forward compatibility | Consumer/schema cũ đọc được dữ liệu mới theo rule của format | Unknown fields, default, reader/writer schema |
| Full compatibility | Thỏa cả hai chiều theo chính sách | Cả old→new và new→old |
| Transitive compatibility | So sánh với nhiều phiên bản lịch sử, không chỉ phiên gần nhất | Những consumers đang chạy phiên bản cũ |

Định nghĩa chính xác còn phụ thuộc serializer, schema registry và mode versioning. Ví dụ, Avro có **writer schema** và **reader schema** cùng các quy tắc default/evolution riêng; Protobuf và JSON Schema lại có quy tắc khác. Không áp dụng một ví dụ JSON tùy ý để suy ra kết quả compatibility của Avro.

### 10.2. Ví dụ evolution an toàn và breaking

Phiên bản v1:

```json
{"orderId":"order-42","sku":"BOOK-1","quantity":2}
```

Phiên bản v2 bổ sung `customerTier`:

```json
{
  "orderId":"order-42",
  "sku":"BOOK-1",
  "quantity":2,
  "customerTier":"STANDARD"
}
```

Nếu consumer cũ bỏ qua unknown JSON properties, v2 **có thể** không phá vỡ consumer cũ; nhưng nếu consumer mapper bật `FAIL_ON_UNKNOWN_PROPERTIES` hoặc ký JSON signature nghiêm ngặt, điều này phải được test. Nếu `customerTier` là required không có default trong schema format yêu cầu default khi evolve, compatibility check có thể từ chối.

Thay `quantity` từ số nguyên sang chuỗi `"2"`, hoặc đổi nghĩa `quantity` từ đơn vị sản phẩm sang **thùng hàng**, có thể breaking dù một số serializers chấp nhận coercion. Schema-only checking không chứng minh **đúng ý nghĩa**.

### 10.3. Ba tầng test event không thay thế nhau

1. **Schema compatibility:** registry hoặc schema tooling duyệt thay đổi event.
2. **Producer/consumer serialization contract:** serialize event thật rồi deserialize bằng consumer DTO/version tương ứng; kiểm tra field semantics.
3. **Kafka integration:** producer gửi vào Kafka Testcontainer, consumer thật subscribe/deserialize/process và tạo trạng thái DB đúng.

Nếu tầng 1 xanh nhưng tầng 3 đỏ, có thể do bootstrap/ACL/topic/offset, serializer configuration hoặc consumer không sẵn sàng — không nhất thiết do schema. Nếu tầng 3 xanh với **một** event mới, không chứng minh mọi version event cũ còn được đọc.

## 11. Chạy matrix phiên bản: hợp đồng là quan hệ, không phải một phiên bản cô lập

Trong microservices, Order consumer v1 có thể cùng tồn tại với v2, còn Inventory provider được deploy tuần tự giữa v3, v4. Một hợp đồng chỉ có giá trị triển khai khi kiểm chứng đúng **cặp phiên bản có khả năng gặp nhau**.

| Consumer thực tế | Provider chuẩn bị deploy | Contract phải kiểm |
| --- | --- | --- |
| Order v1 đang chạy | Inventory v4 mới | Các interactions của Order v1 với Inventory v4 |
| Order v2 chuẩn bị chạy | Inventory v3 đang chạy | Các interactions của Order v2 với Inventory v3 |
| Order v2 chuẩn bị chạy | Inventory v4 sắp phát hành | Các interactions của Order v2 với Inventory v4 |
| Order v1 đã ngừng hoàn toàn | Inventory v5 | Contract v1 có thể được retirement theo policy, không tự suy từ một build xanh |

Nếu chỉ verify `latest consumer against latest provider`, bạn có thể bỏ sót các consumers chưa được nâng cấp ở production.

### 11.1. Publish contract và verification results

Với hệ sinh thái có **Pact Broker** hoặc hệ thống tương đương:

- Consumer CI publish contract artifact kèm consumer version/branch.
- Provider CI fetch đúng interactions của consumers liên quan, chạy verification và publish result gắn với provider version.
- Deployment gate (chẳng hạn cơ chế *can-i-deploy* khi hệ thống hỗ trợ) đánh giá compatibility **theo environment/versions** đã ghi nhận.
- Sau deploy, ghi lại version thực tế của mỗi ứng dụng để matrix không dựa trên giả định.

Đừng cho broker chỉ giữ một contract được đặt tên `latest.json` rồi overwrite: mất lịch sử làm giảm khả năng đánh giá old/new compatibility. Ngược lại, cũng không bắt provider mãi mãi hỗ trợ tất cả consumers đã ngừng: cần chính sách retirement dựa trên deployments thật.

### 11.2. Contract gate không phải network-health gate

Một deployment gate có thể trả “compatible” vì provider version đã verify toàn bộ relevant contracts, nhưng **không kiểm tra** ingress load balancer, DNS propagation, service credentials hoặc firewall lúc deploy. Cần lớp smoke/integration check cho connectivity sau deploy hoặc monitoring/health check phù hợp vận hành.

## 12. Kết nối thật qua HTTP: từ mock interaction sang network boundary

Để chứng minh Order API hoạt động qua HTTP listener, có thể dùng Spring Boot test server trên random port. Ví dụ JUnit 5/Spring:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {

    @LocalServerPort
    int serverPort;

    @Autowired
    TestRestTemplate http;

    @Test
    void givenValidOrder_whenPostingOverHttp_thenReturnsAccepted() {
        String externalId = "it-" + UUID.randomUUID();
        CreateOrderRequest request =
            new CreateOrderRequest(externalId, "BOOK-1", 2);

        ResponseEntity<CreateOrderResponse> response =
            http.postForEntity(
                "/orders",
                request,
                CreateOrderResponse.class
            );

        assertThat(serverPort).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().orderId()).isNotNull();
    }
}
```

Mã này là khung minh họa. Nếu ứng dụng cần PostgreSQL, Kafka hoặc Inventory client ngay khi Spring context load, phải cấu hình những dependency đó **theo scope**. `TestRestTemplate` thường được Spring Boot test hỗ trợ khi dùng random port, nhưng HTTP request sẽ chỉ an toàn nếu test profile không trỏ nhầm production/staging.

**Bằng chứng khi PASS:** client gửi HTTP tới embedded server của Order, server parse request, xử lý qua stack đã load và trả 202 với body phù hợp.

**Chưa được chứng minh nếu chưa assert:** order/outbox đã commit, Kafka consumer xử lý, Inventory provider thật đã nhận request, mọi consumer version đều tương thích, TLS/ingress production hoạt động.

### 12.1. TestRestTemplate là thật, MockMvc không mở TCP

`MockMvc` dùng cơ chế mock servlet request/response, rất hữu ích cho MVC contract và exception mapping. `TestRestTemplate` với `RANDOM_PORT` đi qua HTTP socket vào embedded server và servlet filters thực đang bật.

Điều này quan trọng nếu test cần xác minh **HTTP transport, port binding, thread/transaction boundary và security filters**. Nhưng nếu hợp đồng chỉ yêu cầu `quantity=0` trả 400, `@WebMvcTest` có thể cho phản hồi nhanh và khoanh vùng lỗi tốt hơn. Cả hai cấp test cùng có ích, không bắt buộc chạy tất cả case ở full context.

### 12.2. localhost không đại diện mọi topology

Nếu JUnit và embedded server cùng máy/JVM, `http://localhost:<@LocalServerPort>` là endpoint hợp lý. Nếu Order app chạy trong container khác, `localhost` trong container là chính container đó; phải dùng Docker network alias hoặc mapped host port theo vị trí client.

Test gọi qua loopback trong CI **không thể kết luận** external DNS/TLS của production đang đúng. Muốn kiểm tra mTLS/certificate thật, cần server/client HTTPS với CA và hostname hợp lệ theo môi trường test; không được tắt certificate verification để biến bài test thành xanh giả.

## 13. PostgreSQL: schema contract và transaction thực là hai bằng chứng

Một migration/schema check có thể xác minh cấu trúc bảng: `orders.external_order_id` `NOT NULL`, unique index và foreign key tới outbox. Nhưng chỉ đọc migration script hoặc Hibernate entity annotations **không chứng minh** PostgreSQL đang áp dụng những constraint đó đúng.

Ví dụ Testcontainers:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderDatabaseContractIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired OrderRepository orders;

    @Test
    void givenSameExternalId_whenInsertingTwice_thenUniqueConstraintFails() {
        String key = "it-" + UUID.randomUUID();

        orders.saveAndFlush(OrderFixtures.pendingOrder(key));

        assertThatThrownBy(() ->
            orders.saveAndFlush(OrderFixtures.pendingOrder(key))
        ).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

Code là ví dụ cần entity/repository/fixtures/migration/imports phù hợp. Spring Data JPA exception translation có thể bọc exception từ driver/ORM; nếu muốn kiểm tra **đúng constraint**, assert SQL state/constraint name hoặc root cause có kiểm soát theo dialect, không chỉ loại exception quá rộng.

### 13.1. Chú ý transaction của @DataJpaTest

`@DataJpaTest` thông thường chạy test trong transaction rồi rollback mặc định. `saveAndFlush` buộc SQL thực thi và giúp kiểm tra constraint **nhưng không tự chứng minh commit**. Với test API qua HTTP server thread, transaction của server không nằm trong rollback của JUnit test thread; phải kiểm tra committed state và cleanup dữ liệu riêng.

### 13.2. Outbox atomicity là hành vi, không chỉ schema

Một event contract nói `order.created` có trường `orderId`; schema outbox nói có bảng `outbox_events`. Nhưng chúng **không chứng minh**:

- Order và outbox được commit cùng một transaction.
- Khi insert outbox lỗi, insert order được rollback.
- Publisher không gửi event cho transaction chưa commit.
- Retry publisher không tạo duplicate business effect.

Để chứng minh, viết integration test service/transaction với PostgreSQL thật: gây lỗi outbox có chủ đích, đợi transaction hoàn tất và query lại từ connection độc lập. Test full-flow bổ sung Kafka broker thật để kiểm tra event được publish và consumer xử lý đúng.

## 14. Kafka: một contract event xanh chưa chứng minh producer/consumer kết nối được

Một bài contract test có thể parse JSON/Avro event và assert required fields. Nhưng để kiểm tra Kafka **gửi/nhận thật**, cần broker và clients thực.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant P as Producer thật
    participant K as Kafka Testcontainer
    participant C as Consumer thật
    participant D as PostgreSQL
    T->>P: Gửi event với eventId riêng
    P->>K: Produce(topic,key,payload)
    K->>C: Consumer poll/receive
    C->>D: Xử lý và commit side effect
    T->>D: Query committed business state
    D-->>T: State theo expected contract
```

Ví dụ định tuyến Kafka Testcontainers trong Spring Boot:

```java
@Testcontainers
@SpringBootTest
class OrderMessagingIT {

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @DynamicPropertySource
    static void kafkaSettings(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
    }
}
```

API container/module Kafka thay đổi theo phiên bản Testcontainers; một số phiên bản dùng `ConfluentKafkaContainer`. Đây là khung minh họa; cần thêm đúng dependency, topic, producer/consumer configuration và database/migration nếu consumer ghi DB.

### 14.1. Cái gì phải được assert?

Một test thực có thể kiểm tra theo trình tự:

1. Broker đã ready, topic đã được tạo, consumer đã subscribe/được assign.
2. Producer gửi event có `eventId`, `orderId`, key và schema version rõ.
3. Consumer thật deserialize payload và xử lý business logic.
4. PostgreSQL có trạng thái **đã commit** theo event đó.
5. Nếu cùng event được phát lại, side effect vẫn idempotent.
6. Test không dựa vào message/offset từ lần chạy trước.

Nếu chỉ assert `KafkaTemplate.send(...)` hoàn thành, bạn chưa chứng minh consumer nhận/process. Nếu chỉ assert JSON deserialize, bạn chưa chứng minh producer gửi đúng topic và broker advertised listeners hoạt động.

### 14.2. Những lỗi thuộc connection/runtime, không thuộc schema

- Bootstrap address dùng `localhost` sai namespace khi client chạy trong container khác.
- Broker trả advertised listener hostname không reachable.
- Topic thiếu, ACL không cho publish/subscribe.
- Consumer group dùng offset cũ hoặc chưa được assign.
- Serializers/config được cấu hình khác test contract.
- Consumer retry/DLQ làm event đến trễ hoặc xử lý trùng.
- Broker/container chưa ready, một bài test publish sớm.

Schema registry compatibility xanh **không sửa** các lỗi ấy. Sử dụng Testcontainers/shared network, dynamic properties, readiness và test IDs riêng, thay vì tăng timeout vô hạn.

## 15. HTTP outbound: WireMock có socket thật nhưng không phải Inventory production

Khi Order dùng WebClient/RestClient để gọi Inventory, ta có thể khởi động **WireMock trên port thật** và inject base URL động. Ví dụ khung Testcontainers:

```java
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
static void inventoryUrl(DynamicPropertyRegistry registry) {
    registry.add(
        "inventory.base-url",
        () -> "http://" + INVENTORY.getHost()
            + ":" + INVENTORY.getMappedPort(8080)
    );
}
```

Khung này thuộc một test class có `@Testcontainers` và `@SpringBootTest` hoặc context phù hợp; giả định `inventory.base-url` được application thực sự bind. Nếu `@DynamicPropertySource` cùng class còn đăng ký PostgreSQL/Kafka, nên tổng hợp các dynamic properties tránh trùng key và khó đọc.

**Bằng chứng khi Order HTTP client gọi WireMock thành công:** client xây request đúng path/headers/body, socket/HTTP client hoạt động trên route test, error mapping/timeout/retry có thể kiểm tra bằng controlled responses. **Không có bằng chứng Inventory thật đã triển khai contract đó**, trừ khi stub được liên kết với provider verification hoặc có integration test thực tới provider.

### 15.1. Contract stub và ad-hoc stub khác nhau

| Đặc tính | Stub sinh từ contract đã verify | Stub viết thủ công trong test |
| --- | --- | --- |
| Liên kết với provider expectations | Có, khi quy trình publish/verify đầy đủ | Không tự động |
| Tạo response thành công/lỗi có kiểm soát | Có | Có |
| Chứng minh provider đang triển khai interaction | **Chỉ gián tiếp** nếu provider verification của đúng version PASS | Không |
| Thử fault DNS/TLS/proxy production | Không tự động | Không tự động |
| Dễ tùy biến scenario | Tùy tooling | Thường dễ |
| Nguy cơ giả định sai contract | Giảm nếu verification đúng | Cao nếu mỗi đội tự sửa response mẫu |

Một WireMock stub chạy HTTP thật **không tương đương** provider thật: byte-level HTTP transport có thể đúng nhưng service logic, auth, persistence và deploy topology của provider vẫn chưa được kiểm chứng.

### 15.2. Cách đưa vào CI

Đối với một Order integration suite:

- Dùng contract/stub artifact có version tương ứng nếu muốn bảo đảm compatibility.
- Dùng WireMock responses riêng để tạo 429, 503, malformed JSON, read delay và duplicate response nhằm kiểm tra resilience.
- Dùng real Inventory provider **chỉ khi** cần một lớp interoperability check và đã có môi trường thử nghiệm được phép sử dụng.
- Không dùng credentials/staging URL bí mật của người phát triển như fixture mặc định.

## 16. Lỗi mạng, security và timeout không thể “đọc ra” từ contract

Hợp đồng có thể yêu cầu `Authorization: Bearer ...` hoặc header `Idempotency-Key`, nhưng contract test ở local mock không tự chứng minh identity provider đã cấp token hợp lệ hay gateway đã chấp nhận token đó. Với các lỗi vận hành, cần một mô hình test phù hợp:

| Rủi ro | Test contract chứng minh được gì? | Test runtime cần làm gì? |
| --- | --- | --- |
| DNS sai hostname | Không | Gọi endpoint theo topology, quan sát name resolution |
| TCP connection refused | Không | Kết nối tới server đã dừng/port không lắng nghe, assert transport error |
| TLS CA/SAN không khớp | Không | Chạy HTTPS test với CA/hostname/cert thực, giữ verification bật |
| OAuth/JWT token không hợp lệ | Có thể kiểm tra yêu cầu header/status mẫu | Gửi token test thực qua security filter/provider test |
| mTLS client certificate thiếu | Không | Test TLS handshake và client identity với test cert hợp lệ/không hợp lệ |
| Provider trả HTTP 503 | Có thể mô tả response contract | HTTP stub/provider chạy thật trả 503, client xử lý đúng |
| Proxy timeout/connection reset | Không | Fault injection ở tầng proxy/network hoặc controlled server |
| Kafka ACL/topic/group | Không bằng event schema | Broker thật, credentials/topic/group thực theo test |
| PostgreSQL lock/transaction isolation | Không bằng HTTP schema | Database thật, transaction conflict/commit assertions |
| Gateway route khác localhost | Không | Smoke/integration test trên route môi trường được cho phép |

### 16.1. Một HTTP 503 không giống connection refused

Nếu WireMock **đang chạy** và trả 503, đó là **HTTP response hợp lệ**. Nếu ứng dụng không kết nối được, client thường nhận exception như `WebClientRequestException` hoặc lỗi connect ở HTTP library khác, không có HTTP status 503 để parse.

Test phải nêu rõ fault thuộc tầng nào: DNS, TCP, TLS, HTTP response, serialization, database transaction hay business invariant. Nếu chỉ đổi mock response thành 503 rồi tuyên bố đã test “mất mạng”, bằng chứng đang bị diễn giải quá mức.

### 16.2. Timeout: đo điều gì?

Ba thời hạn khác nhau thường bị trộn:

1. **HTTP connect/read timeout:** client không kết nối/nhận dữ liệu đúng hạn.
2. **Application retry/deadline:** chính sách số lần thử, backoff và fallback.
3. **Business workflow deadline:** một order không hoàn tất trong SLA/eventual consistency window.

Contract có thể mô tả lỗi HTTP và retry header, nhưng việc retry đúng số lần và không tạo duplicate side effect cần **integration/fault-injection test**. Không bắt test contract chờ nhiều phút để mô phỏng network; cũng không dùng virtual time để tuyên bố đã kiểm tra Docker socket/TLS.

## 17. Thiết kế bằng chứng theo rủi ro, không đếm số test

Một chiến lược có ích không phải “thêm nhiều contract tests” hoặc “chạy một E2E khổng lồ”, mà là **chọn kiểm chứng gần nguyên nhân gây lỗi nhất**. Hãy lập bản đồ rủi ro:

| Rủi ro cụ thể | Test phát hiện hiệu quả | Bằng chứng bổ sung nếu cần |
| --- | --- | --- |
| Provider bỏ trường consumer đang dùng | Consumer contract + provider verification | Consumer deserialization test theo version |
| Enum mới làm consumer cũ crash | Serialization/CDC với các consumer versions | Replay event qua Kafka thật |
| OpenAPI không khớp implementation | Provider conformance/contract verification | HTTP integration test một số routes chủ chốt |
| Header auth không được gửi | Consumer contract có assert header | HTTP integration với security filter/token test |
| DNS/TLS/ACL triển khai sai | Network smoke/integration theo topology | Monitoring/health sau deploy |
| Kafka producer gửi sai topic | Kafka integration test | Contract/schema test giữ payload semantics |
| PostgreSQL unique index bị thiếu | Migration/database integration | API test kiểm tra conflict thực |
| Order và outbox không atomic | Service/transaction integration với PostgreSQL | Full-flow test event delivery |
| Inventory timeout gây double reservation | HTTP fault-injection + idempotency test | CDC cho Idempotency-Key/result semantics |
| Consumer group bỏ lỡ event | Kafka integration + readiness/offset test | Contract event không đủ |
| Lỗi chỉ xảy ra giữa hai phiên bản production | Version-matrix contract verification | Staging compatibility probe nếu môi trường cho phép |

Một failure nên được phát hiện **càng gần ranh giới hỏng càng tốt** để dễ chẩn đoán. Contract test thường nhanh và chỉ rõ mismatch. Focused integration test cho thấy protocol/dependency vận hành. Một vài full-flow tests giữ bằng chứng cuối cùng rằng các lớp có thể phối hợp.

### 17.1. Mức độ bằng chứng tăng khi thêm thành phần thật, nhưng chi phí cũng tăng

```mermaid
flowchart TD
    A["Static schema / API diff"] --> B["Consumer + provider contract verification"]
    B --> C["Adapter integration: real HTTP client -> stub socket"]
    C --> D["Database/Kafka focused integration"]
    D --> E["Full-flow: API -> DB -> Kafka -> HTTP -> DB"]
    E --> F["Deployment smoke / runtime observability"]
```

Sơ đồ thể hiện các **lớp bằng chứng bổ sung**, không phải quy tắc “lớp trên tự động mạnh hơn về mọi mặt”. Full-flow chạy một request có thể kém hiệu quả hơn provider contract suite trong việc phát hiện breaking change với hàng chục consumer versions. Ngược lại, contract suite không phát hiện misconfigured network policy tại deploy. Mỗi lớp mang một chiều bằng chứng.

### 17.2. Bộ test cân bằng thường có đặc điểm gì?

- Nhiều tests hẹp và nhanh cho contract/schema/boundary semantics.
- Provider verification theo đúng versions đang chạy hoặc chuẩn bị chạy.
- Focused integration với PostgreSQL/Kafka/HTTP client thật ở những ranh giới nhạy cảm.
- Một số full-flow tests end-to-end theo nghiệp vụ chính và lỗi quan trọng.
- Post-deploy smoke/health/observability để theo dõi sự khác biệt môi trường, không gán một pipeline CI local là bằng chứng production vĩnh viễn.

**Không lấy số lượng test pass làm thước đo duy nhất.** Một test assert JSON type và một test assert dữ liệu đã commit không thể được cộng đơn giản thành “hai điểm coverage” tương đương.

## 18. Cùng một feature, cần ba test khác nhau như thế nào?

Lấy requirement:

> Khi Inventory nhận `POST /reservations` với `Idempotency-Key`, nó trả một `reservationId` không rỗng; Order phải lưu kết quả, và request retry không tạo hai reservation cho cùng operation.

### 18.1. Contract test: dữ liệu và status được thống nhất

Consumer contract định nghĩa:

- Request có method/path/body/header `Idempotency-Key`.
- Response thành công có status và `reservationId` string không rỗng.
- Các nhánh lỗi 409/429/503 có format được consumer xử lý.
- Provider verification với states tương ứng chứng minh implementation có thể đáp ứng từng interaction.

**PASS chứng minh:** API interaction phù hợp tập kỳ vọng được định nghĩa và đã verify với phiên bản provider tương ứng.

**Không chứng minh:** hai HTTP attempts thực sự chỉ tạo một reservation trong DB provider, hoặc DNS/TLS production đang hoạt động.

### 18.2. HTTP client integration test: request qua socket và retry

Chạy WireMock/MockWebServer trên cổng thật, inject `inventory.base-url` rồi để adapter thực gửi request:

```java
@Test
void givenInventory503ThenSuccess_whenRetrying_thenReusesOperationKey() {
    String operationKey = "reserve-" + UUID.randomUUID();
    inventoryStubReturns503ThenCreated(operationKey);

    Reservation reservation =
        inventoryClient.reserve(operationKey, "BOOK-1", 2);

    assertThat(reservation.reservationId()).isNotBlank();
    verifyInventoryRequestsShareIdempotencyKey(operationKey);
}
```

Đây là **khung domain minh họa**: hai helper phải cấu hình WireMock scenario/request journal, client phải dùng retry policy thật và callback/return type phải được xử lý đúng (ví dụ `Mono` cần subscribe bằng `StepVerifier` hoặc `block` ở test thread có timeout). Không xem đoạn code là assertion đầy đủ nếu chưa kiểm tra số attempts, policy backoff và duplicate effects.

**PASS chứng minh:** adapter HTTP thật đi qua socket tới stub và giữ idempotency key trong các attempts, xử lý 503→201 theo policy.

**Không chứng minh:** provider thật triển khai idempotency. Stub chỉ mô phỏng các responses bạn đặt.

### 18.3. Provider/database hoặc staging test: một business effect

Nếu muốn chứng minh Inventory thực sự không tạo hai reservations cho cùng operation:

1. Gửi hai HTTP requests cùng `Idempotency-Key` đến **provider implementation thật** trong môi trường test được kiểm soát.
2. Đọc committed database state hoặc một API/ledger quan sát được **thuộc provider**.
3. Assert chỉ có một reservation nghiệp vụ và response tuân một policy nhất quán.
4. Dọn fixture đúng scope hoặc dùng disposable provider DB.

**PASS chứng minh:** provider implementation và persistence cho kịch bản idempotency đó hoạt động. Nếu test chạy với provider local + Testcontainers DB, nó chưa chứng minh production token/route. Nếu chạy staging qua network đã được phép, nó cung cấp thêm bằng chứng về **đường kết nối staging**, không phải toàn production.

### 18.4. Full-flow: kết quả cuối sau event và retry

Cho Order API, PostgreSQL, outbox publisher, Kafka, consumer và Inventory stub/provider vào một scenario. Tạo order, gây redelivery hoặc 503→success, đợi `CONFIRMED` qua HTTP GET/DB committed query, assert chỉ một business effect. Bằng chứng mới là **các tầng đã phối hợp theo luồng đã chạy**. Không cần dùng full-flow test thay mọi contract case trong hàng chục branches.

## 19. Fixture và dữ liệu thử quyết định giá trị bằng chứng

Một contract hoặc integration test có thể xanh giả nếu fixtures đơn giản, có state ẩn hoặc dùng một request quá dễ.

### 19.1. Provider state phải thể hiện điều kiện nghiệp vụ

Ví dụ:

| Provider state | Request | Kỳ vọng |
| --- | --- | --- |
| SKU có đủ hàng | Reserve quantity=2 | `201 RESERVED` với ID hợp lệ |
| SKU hết hàng | Reserve quantity=2 | Error/status domain rõ, không đặt hàng sai |
| Operation key đã xử lý | Gửi lại cùng key/payload | Same result hoặc conflict theo policy |
| Rate limit đã đạt | Reserve thêm | 429 và retry metadata nếu contract định nghĩa |
| Service dependency lỗi | Reserve | 503/error code có cấu trúc theo policy |

Test provider verification phải thiết lập được những state này **một cách xác định**. Dùng random tồn kho, dữ liệu staging chung hoặc thứ tự test khác làm tiền đề là cách dễ gây flaky. Với test cần transaction thật, state setup phải commit trước khi provider request chạy; nếu state setup nằm trong transaction của JUnit test nhưng provider xử lý ở thread/connection khác, provider có thể không thấy fixture chưa commit.

### 19.2. Isolate cả database, broker và stub state

| Nguồn state | Rủi ro | Cách giảm |
| --- | --- | --- |
| PostgreSQL rows/migration | Duplicate ID, schema được migrate từ lần chạy trước | DB/schema riêng hoặc key riêng/cleanup có kiểm soát |
| Kafka topic/group | Old messages/offset làm test pass hoặc fail bất thường | Group/topic/event ID theo suite; readiness |
| WireMock scenario | Test 503→200 bắt đầu ở trạng thái `recovered` | Reset scenario/request journal, tách server nếu parallel |
| HTTP client cache/connection pool | Dùng base URL cũ hoặc stale connection | Lifecycle client/context nhất quán |
| Retry scheduler/outbox worker | Tác vụ tiếp tục sau teardown | Chờ quiescent hoặc cô lập worker/job |
| Spring context cache | DataSource giữ mapped port container đã stop | Container sống cùng context hoặc context riêng |
| Provider-state fixture | State từ consumer contract A ảnh hưởng B | Setup/teardown theo interaction, không dùng state global |

Một contract mock server được reset cho mỗi interaction thường dễ kiểm soát state hơn provider verification dùng database thật. Khi kết hợp chúng, phải xem **resource nào đang thuộc test nào**.

### 19.3. Mỗi test có correlation ID riêng

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String idempotencyKey = "reserve:" + externalId;
```

Dùng cùng operation key **trong các retries của một operation**, nhưng key khác **giữa các test**. Log HTTP request, Kafka event, DB rows và provider response theo correlation ID để chẩn đoán failure. Không đưa dữ liệu khách hàng thật hoặc secrets vào fixtures/CI logs.

### 19.4. Không giả định @Transactional rollback mọi side effect

`@DataJpaTest` thường rollback test transaction; một HTTP request đi qua `@SpringBootTest(RANDOM_PORT)` xử lý ở server thread và commit độc lập. Kafka listener và provider HTTP cũng có transaction riêng. Rollback của JUnit test method không tự rollback dữ liệu đã commit từ những threads/servers đó.

Khi kiểm tra full-flow, dùng ID riêng, đợi workflow kết thúc, quan sát **committed state**, rồi cleanup đúng scope hoặc hủy disposable environment.

## 20. CI pipeline: kết hợp compatibility gate với connectivity gate

Một pipeline minh bạch phân tách **khi nào phát hiện breaking change** và **khi nào kiểm tra runtime wiring**:

```mermaid
flowchart TD
    A["Thay đổi consumer/provider/event schema"] --> B["Compile + unit + schema diff"]
    B --> C["Consumer contract tests / publish artifacts"]
    C --> D["Provider verification theo relevant versions"]
    D --> E{"Compatibility gate PASS?"}
    E -->|Không| X["Chặn release hoặc thương lượng contract"]
    E -->|Có| F["Focused integration: DB/Kafka/HTTP socket"]
    F --> G{"Runtime gate PASS?"}
    G -->|Không| Y["Sửa wiring, transaction, network, lifecycle"]
    G -->|Có| H["Full-flow critical scenarios"]
    H --> I["Deploy có kiểm soát + smoke/monitoring"]
```

Sơ đồ thể hiện **nhóm gates**, không yêu cầu mọi project triển khai đúng cùng thứ tự tuần tự. Các jobs độc lập có thể chạy song song và cùng đóng góp vào một release gate.

### 20.1. Mỗi gate cần artifact và chứng cứ khác nhau

| Gate | Input | PASS nên tạo ra | FAIL nên gợi ý |
| --- | --- | --- | --- |
| Schema lint/diff | OpenAPI/AsyncAPI/Avro/Protobuf versions | Report compatibility rule/version | Field/type/version breaking |
| Consumer contract | Consumer code + mock/DSL | Contract artifact + test report | Request/parser không theo kỳ vọng |
| Provider verification | Provider build + consumer contracts + provider states | Verification result gắn versions | Provider chưa đáp ứng interaction |
| Focused HTTP IT | Spring context + HTTP stub/provider test | HTTP request/response traces, status, errors | URL, auth, header, protocol, timeout |
| DB integration | PostgreSQL container + migration | SQL/transaction/constraint report | Schema, lock, commit/rollback |
| Kafka integration | Broker + producer/consumer + fixture | Event trace, committed business state | Topic, offset, serializer, listener |
| Full-flow | API + DB + broker + HTTP stub | End-state theo correlation ID | Orchestration, retry, idempotency |
| Post-deploy smoke | Deploy version + allowed endpoint | Reachability/business-smoke result | Route, DNS, TLS, auth, availability |

Không lấy một contract verification report thay thế kết quả smoke, cũng không dùng “staging trả 200” để thay report compatibility của các phiên bản consumer đang chạy.

### 20.2. Những câu hỏi cần trả lời trước khi mở release

- Những consumer versions nào đang deploy và sẽ deploy? Provider build đã verify tất cả relevant contracts chưa?
- Những event schema versions nào vẫn tồn tại trong Kafka hoặc storage/replay?
- Có run nào kiểm tra PostgreSQL migration/constraint trên DB sạch không?
- Có test kết nối HTTP socket tới service/test provider và broker thật không?
- HTTP auth, DNS, TLS, proxy hoặc ACL có được kiểm tra ở tầng phù hợp không?
- Full-flow có assert **trạng thái đã commit** và idempotency thay vì chỉ status 202 không?
- Test failures có đủ trace để phân biệt mismatch hợp đồng với lỗi network/fixture không?

### 20.3. Tối ưu tốc độ không được làm đổi ý nghĩa bài test

Contract tests thường nhanh, nên chạy rộng theo interaction/consumer versions. Focused integration với Testcontainers đắt hơn, có thể nhóm theo dependency và reuse container **trong test JVM** khi isolation dữ liệu cho phép. Full-flow ít hơn nhưng kiểm tra hành trình cốt lõi. Không bật reusable containers xuyên lần chạy trên CI làm mặc định nếu chúng giữ database/topic state cũ.

Nếu tiết kiệm 20 giây bằng cách thay Kafka thật thành mock, phải **đổi tên và phạm vi bằng chứng** của bài test, không âm thầm tuyên bố nó vẫn kiểm tra broker delivery.

## 21. Chẩn đoán sự cố theo cặp kết quả contract/integration

| Contract test | Runtime integration | Cách đọc kết quả |
| --- | --- | --- |
| PASS | PASS | Interactions đã kiểm và route test đang hoạt động; chưa kết luận mọi version/môi trường |
| PASS | FAIL | Hợp đồng đã mô hình hóa phù hợp, nhưng runtime wiring, security, network, schema/transaction hoặc fixture có thể lỗi |
| FAIL | PASS | Runtime sample đã thử hoạt động, nhưng tương thích với một consumer/version/nhánh khác có thể đã phá vỡ |
| FAIL | FAIL | Có thể vừa có contract mismatch vừa có lỗi runtime, hoặc cùng một root cause; cần xem log từng tầng |
| Chưa chạy | PASS | Chỉ có bằng chứng từ những runtime scenarios đã chạy; thiếu compatibility assurance |
| PASS | Chưa chạy | Có bằng chứng contract theo versions đã verify, chưa có bằng chứng kết nối thực |

### Tình huống A: Pact xanh nhưng Inventory URL báo UnknownHostException

Contract mock chạy ở local address nên không dùng `inventory.internal`. Trong runtime, DNS hostname đó không phân giải được từ namespace của Order app. Kiểm tra effective base URL, DNS/search domain, container vs host location và network policy. **Không sửa pact matcher** để chữa DNS.

### Tình huống B: HTTP staging trả 200 nhưng consumer v1 deserialize fail

Integration smoke gọi một endpoint và chỉ assert `200`, bỏ qua body fields của v1. Provider đã bỏ `reservationId` hoặc đổi type; consumer contract/verification của v1 có thể phát hiện. Bổ sung version matrix, không chỉ tăng số smoke calls.

### Tình huống C: Schema registry PASS nhưng Kafka consumer không nhận event

Event schema hợp rule, nhưng producer gửi sai topic hoặc consumer group đang ở offset cũ. Kiểm tra topic, key, headers, serializer config, broker bootstrap/advertised listener, group assignment và consumer readiness. Đó là lỗi delivery/runtime, không phải bằng chứng schema sai.

### Tình huống D: Provider verification PASS nhưng order/outbox không atomic

Provider verification tập trung HTTP response; nó không kiểm tra transaction giữa `orders` và `outbox_events`. Thêm service/DB integration test tạo lỗi outbox, assert cả order và outbox rollback/commit đúng. Nếu consumer downstream xử lý event, thêm Kafka/full-flow integration.

### Tình huống E: Contract verification FAIL, nhưng full-flow test xanh

Full-flow chỉ đi qua một happy path. Một consumer cũ có thể phụ thuộc field `expiresAt` hoặc xử lý error 429 khác. Xem contract version/interaction thất bại, provider state và matcher; đừng bỏ qua failure vì một end-to-end scenario xanh.

### Tình huống F: Contract và runtime đều xanh nhưng production fail sau deploy

CI và staging có thể khác production ở DNS TTL, TLS CA, gateway header rewrite, service mesh, credentials hoặc resource limits. Cần deployment smoke/monitoring và rollback policy phù hợp. Tests chứng minh **những điều kiện đã được thử**, không phải cam kết availability mãi mãi.

### Tình huống G: Consumer test xanh nhờ mock quá dễ

Mock trả `reservationId` luôn không rỗng, còn production có thể trả null cho một error case. Nếu consumer trông cậy vào non-null ở success response, thêm matcher và nhánh lỗi cụ thể; provider verification với provider states cần kiểm chứng response thực. Không tạo một stub cho phép mọi body rồi gọi là bảo đảm contract.

### Tình huống H: Test Kafka đỏ khi chạy cùng suite, nhưng chạy riêng xanh

Có thể broker đang giữ topic/offset/message từ test khác, fixture dùng event ID cố định, hoặc consumer chưa được assign. Cô lập group/topic/key và kiểm soát readiness/cleanup. Không quy kết schema breaking chỉ vì test messaging đỏ.

## 22. Quy trình ra quyết định: cần test loại nào?

Trước khi tạo một bài test, hãy viết một câu **“Tôi muốn chứng minh rằng…”** rồi đi theo sơ đồ:

```mermaid
flowchart TD
    A["Điều cần chứng minh"] --> B{"Là interface / payload compatibility?"}
    B -->|Có| C["Consumer/provider contract hoặc schema checks"]
    B -->|Không| D{"Là kết nối / protocol / dependency thực?"}
    D -->|Có| E["Focused integration với endpoint/dependency thật"]
    D -->|Không| F{"Là transaction / workflow / idempotency?"}
    F -->|Có| G["Service/DB/Kafka/full-flow integration"]
    F -->|Không| H["Unit/slice test phù hợp logic"]
    C --> I{"Cần bảo đảm runtime sau deploy?"}
    E --> I
    G --> I
    H --> I
    I -->|Có| J["Bổ sung smoke/observability theo môi trường"]
    I -->|Không| K["Ghi nhận phạm vi bằng chứng hiện tại"]
```

### 22.1. Cách đặt tên để không hứa quá mức

| Tên chưa rõ/đánh lừa | Tên thể hiện bằng chứng |
| --- | --- |
| `testInventoryIntegration()` khi chỉ dùng Pact mock | `givenReservationContract_whenCallingMockProvider_thenParsesRequiredFields()` |
| `testKafkaWorks()` khi chỉ serialize JSON | `givenOrderEventV1_whenDeserializing_thenPreservesOrderId()` |
| `testProviderHealthy()` khi chỉ `MockMvc` | `givenProviderState_whenVerifyingContract_thenReturnsReservationFields()` |
| `testFullFlow()` khi Kafka bị mock | `givenOrderRequest_whenPostingHttp_thenPersistsOutbox()` |
| `testDatabaseTransaction()` khi dùng mocked repository | `givenOutboxFailure_whenCreatingOrder_thenRollsBackPostgresTransaction()` |
| `testNetwork()` khi stub trả 503 | `givenInventoryHttp503_whenReserving_thenRetriesAccordingToPolicy()` |

Tên test gắn với *Given–When–Then* giúp reviewer nhận ra component nào chạy thật, có assertions nào và điều gì vẫn chưa được chứng minh.

## 23. Bài thực hành: từ một JSON mẫu đến bộ bằng chứng đủ tin cậy

### 23.1. Bài A — Xây consumer contract cho Inventory

Cho contract `POST /reservations` ở mục 6. Hãy:

1. Viết consumer interaction cho `RESERVED` với request gồm `Idempotency-Key`, SKU và quantity.
2. Ràng buộc `reservationId` non-empty, `status` đúng enum consumer xử lý và `expiresAt` có format timestamp.
3. Thêm case `OUT_OF_STOCK` và `503` với error response theo policy.
4. Chạy consumer code thực với mock server được tạo từ contract, không chỉ đọc lại raw mock body.
5. Xuất artifact và ghi rõ consumer version liên quan.

**Bằng chứng mong đợi:** consumer gửi đúng request và xử lý các responses thuộc hợp đồng; **chưa có** provider/network proof.

### 23.2. Bài B — Provider verification với provider states

Thiết kế provider verification cho cùng artifact:

- State A: SKU có hai đơn vị.
- State B: SKU hết hàng.
- State C: operation key đã được xử lý.
- State D: provider đang throttle/temporary unavailable, nếu contract định nghĩa nhánh này.

Tạo fixtures xác định, bảo đảm provider nhận thấy dữ liệu đã commit trước request và không có state từ test khác. Kiểm chứng provider implementation thực và publish verification result với provider build version.

**Bằng chứng mong đợi:** provider build đáp ứng đúng interactions đã publish; **chưa có** cam kết về production route/TLS hay toàn bộ DB transaction nếu test harness đã mock persistence.

### 23.3. Bài C — HTTP transport với WireMock trên port thật

Khởi động WireMock/MockWebServer theo scope mỗi class hoặc test, cấu hình `InventoryHttpClient` của ứng dụng trỏ tới port động và viết ba bài:

| Tình huống | Fault setup | Kỳ vọng |
| --- | --- | --- |
| 201 + response JSON hợp lệ | HTTP stub thành công | Client parse ID/status đúng |
| 503 rồi 201 | Stateful response sequence | Client retry đúng policy, giữ một operation key |
| Read timeout | Stub delay vượt read timeout | Client phân loại timeout, không treo và không tự coi order đã confirmed |

Kiểm tra request journal để biết socket thật đã nhận request. Không gọi đây là provider conformance vì stub chưa phải provider implementation. Đối với network failure như connection refused hoặc TLS certificate mismatch, tạo fault tương ứng thay vì chỉ trả 503.

### 23.4. Bài D — PostgreSQL + Kafka Testcontainers

Viết hai bài:

**Transaction IT:** dùng PostgreSQL Testcontainers và migration thật; gây outbox insert lỗi sau khi order insert, xác minh cùng rollback. Trong trường hợp success, kiểm tra committed state từ một transaction độc lập.

**Messaging IT:** publish một event hợp schema vào Kafka Testcontainer, để consumer thật nhận và xử lý, assert business state trong PostgreSQL. Đợi consumer readiness, dùng topic/group/event ID riêng và thử duplicate event để kiểm tra idempotency.

**Bằng chứng mong đợi:** runtime database/broker tương tác thật; event contract và version compatibility vẫn cần được kiểm tra riêng nếu consumer cũ còn hoạt động.

### 23.5. Bài E — Mô phỏng breaking change có kiểm soát

Provider v1 trả:

```json
{"reservationId":"res-1","status":"RESERVED"}
```

Provider v2 được sửa thành:

```json
{"reservationCode":"res-1","status":"RESERVED"}
```

Với consumer v1 vẫn đọc `reservationId`:

1. Dự đoán consumer contract/provider verification nào fail.
2. Giải thích vì sao HTTP integration test chỉ assert status 201 có thể vẫn PASS.
3. Đề xuất quá trình nâng cấp không breaking: giữ trường cũ trong thời gian hỗ trợ, phát hành consumer mới, đo deployments rồi mới retirement.
4. Chỉ ra rằng network smoke vẫn cần sau deploy, dù version matrix contract verification xanh.

### 23.6. Câu hỏi tự kiểm tra

1. Consumer contract test PASS chứng minh provider đang chạy thật hay chỉ mock interaction đã khai báo?
2. Provider verification có thể kiểm chứng cả HTTP contract mà không mở TCP socket không?
3. Một WireMock server trên port thật có được gọi là Inventory provider thật không? Vì sao?
4. Schema registry backward compatibility có chứng minh Kafka consumer đã commit offset không?
5. Kết nối HTTP staging trả 200 chứng minh mọi consumer cũ vẫn parse được response không?
6. `saveAndFlush()` trong `@DataJpaTest` có chứng minh transaction đã commit chưa?
7. Contract có thể chứng minh sự khác nhau giữa DNS failure và HTTP 503 không?
8. Vì sao phải verify relevant contract versions chứ không chỉ latest/latest?
9. Một request timeout có bảo đảm Inventory chưa giữ hàng không?
10. Vì sao idempotency test cần quan sát committed business effect thay vì chỉ đếm HTTP attempts?
11. Contract test và deployment smoke phát hiện hai loại rủi ro bổ sung nào?
12. Nếu Pact PASS, Kafka IT FAIL và provider staging HTTP PASS, nên bắt đầu điều tra ở đâu?

## 24. Checklist đánh giá “bằng chứng” trước khi merge hoặc release

- [ ] Từng test có tên và mô tả đúng **boundary** đang được kiểm chứng.
- [ ] Phân biệt consumer mock, provider implementation, dependency container thật và provider môi trường ngoài.
- [ ] Không suy từ một test `200 OK` rằng mọi field/consumer versions đều tương thích.
- [ ] Consumer contract chứa đúng fields/status/error cases consumer thực sự sử dụng.
- [ ] Matchers không cố định dynamic IDs quá chặt và không bỏ ngỏ required fields quá lỏng.
- [ ] Provider verification dùng **cùng artifact hợp đồng** và version liên quan, có provider states xác định.
- [ ] OpenAPI/AsyncAPI/schema changes có compatibility check đúng format và chính sách version.
- [ ] Event contracts bao gồm key, headers, topic/semantic meaning khi chúng là dependency của consumer.
- [ ] Schema-only PASS không bị coi là bằng chứng Kafka broker/delivery đã chạy.
- [ ] HTTP connection test dùng client thật đến endpoint trên socket hoặc provider môi trường test được phép.
- [ ] Dynamic host/port được lấy từ Testcontainers hoặc test server; không hardcode port production.
- [ ] DNS, proxy, TLS, auth/ACL được kiểm tra ở đúng tầng khi thuộc scope.
- [ ] HTTP 503 được phân biệt với connection refused/read timeout/TLS failure.
- [ ] PostgreSQL integration sử dụng schema/migration/transaction thật và đọc committed state đúng thời điểm.
- [ ] Kafka integration có readiness, topic/group/event ID riêng và assert consumer side effect.
- [ ] Retry/idempotency được kiểm chứng bằng một business outcome, không chỉ số HTTP responses.
- [ ] Fixture provider states và data cleanup không phụ thuộc thứ tự chạy hoặc shared production/staging state.
- [ ] Spring context cache và Testcontainers lifecycle không giữ endpoint container đã dừng.
- [ ] CI có compatibility gate theo **relevant deployed versions** và runtime/integration gates riêng.
- [ ] Post-deploy smoke/monitoring được xem là lớp bằng chứng bổ sung, không thay contract verification.
- [ ] Báo cáo failure lưu contract version, provider build, correlation ID, endpoint loại bỏ secret, HTTP status và DB/Kafka state cần thiết.
- [ ] Khi đổi mock thành dependency thật hoặc ngược lại, tên/phạm vi test và tài liệu bằng chứng được cập nhật.

## 25. Tổng kết

**Contract test và kiểm thử tích hợp qua kết nối thật giải quyết hai câu hỏi bổ sung.** Consumer contract giúp xác định chính xác những tương tác mà consumer cần; provider verification cho thấy provider build đáp ứng các tương tác đó. OpenAPI, AsyncAPI, Avro, Protobuf và schema compatibility tools hỗ trợ quản lý hình dạng/phiên bản dữ liệu, nhưng không tự chứng minh network route, broker, database hoặc business state đang vận hành.

Ngược lại, một HTTP request qua socket, một truy vấn PostgreSQL Testcontainers hoặc một event đi qua Kafka broker thật mang lại bằng chứng về **một tương tác runtime cụ thể**, nhưng không tự bảo đảm mọi contract phiên bản cũ hay mọi điều kiện production vẫn an toàn. Chiến lược phù hợp cho module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** là kết hợp **contract/schema verification theo phiên bản**, **focused integration tests dùng dependency thật**, **một số full-flow scenarios với transaction và idempotency**, cùng **deployment smoke/observability** theo môi trường. Khi mỗi bài test nói rõ **nó chứng minh điều gì và không chứng minh điều gì**, kết quả xanh mới trở thành bằng chứng hữu ích để ra quyết định thay đổi và phát hành an toàn.
