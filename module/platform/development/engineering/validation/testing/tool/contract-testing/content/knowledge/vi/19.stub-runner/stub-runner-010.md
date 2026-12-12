# Phân biệt mock WireMock độc lập với toàn bộ quy trình hợp đồng

WireMock là công cụ tạo HTTP mock server/stub: test hoặc ứng dụng gửi request đến endpoint giả lập, WireMock so khớp điều kiện đã cấu hình và trả response được định nghĩa trước. Công cụ này hữu ích khi kiểm thử HTTP client, mô phỏng lỗi mạng, tạo phản hồi ổn định hoặc cô lập dependency bên ngoài.

Tuy nhiên, **một WireMock stub độc lập không tự động trở thành consumer-driven contract và cũng không chứng minh provider thật đáp ứng hợp đồng**. Nếu developer tự viết mapping trả HTTP 201 cùng JSON mẫu, mapping đó chỉ mô tả hành vi của mock server. Nó không tự tạo Pact, không chạy provider verification, không lưu version tương thích trong Pact Broker và không quyết định consumer/provider versions nào an toàn để triển khai.

Trong hệ sinh thái Java/Spring, cần phân biệt ba cách sử dụng:

1. **WireMock độc lập:** test tự viết request matcher và response mapping; thường dùng trong unit/component/integration tests của consumer.
2. **Stub sinh từ hợp đồng:** Spring Cloud Contract (SCC) tạo mappings/artifact từ contract source; Stub Runner tải và khởi chạy stub cho consumer.
3. **Quy trình contract testing hoàn chỉnh:** consumer ghi lại expectations, contract được quản lý theo version, provider implementation được xác minh, kết quả được lưu và CI/CD kiểm tra compatibility trước deployment.

Bài này tập trung vào cách phân biệt ba mức đó, cách dùng WireMock đúng vai trò trong Java/Spring, cách kết hợp với Pact, Pact Broker và Spring Cloud Contract, cũng như những dấu hiệu cho thấy mock đang bị nhầm với bằng chứng tương thích.

## 1. WireMock độc lập là gì?

WireMock cung cấp HTTP server có thể cấu hình bằng code Java hoặc mapping files. Test định nghĩa:

- Request nào được xem là khớp: method, URL/path, query, headers, cookies, body hoặc JSONPath.
- Response nào sẽ được trả: status, headers, body, delay, chunked response hoặc fault.
- Có thể xác minh request nào đã được gửi đến mock server.
- Có thể dùng scenario/state để mô phỏng một chuỗi hành vi.

Ví dụ Order Service là consumer gọi Inventory Service. Trong test, WireMock giả lập Inventory Service:

```java
WireMockServer inventoryMock =
    new WireMockServer(options().dynamicPort());

inventoryMock.start();

inventoryMock.stubFor(
    post(urlEqualTo("/api/reservations"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(
            matchingJsonPath("$.sku", equalTo("SKU-TEST-801"))
        )
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withHeader(
                    "Location",
                    "/api/reservations/res-test-801"
                )
                .withBody("""
                    {
                      "reservationId": "res-test-801",
                      "status": "RESERVED"
                    }
                    """)
        )
);
```

Test cấu hình client trỏ tới mock server, gửi request và xác nhận client đọc được reservation ID. Trong ví dụ này, WireMock đang đóng vai **dependency giả**.

Nó trả response đúng vì test đã yêu cầu nó trả như vậy. Không có Inventory Service thật nào cần chạy để mapping này thành công.

### 1.1. WireMock có thể làm được gì?

| Khả năng | Ý nghĩa trong test |
|---|---|
| Stub request/response | Mô phỏng API mà client gọi |
| Request matching | Chỉ trả response khi method/path/header/body khớp |
| Request verification | Xác nhận client đã gửi request mong đợi |
| Scenario/state | Mô phỏng các bước như pending → completed |
| Fault/delay | Mô phỏng timeout, connection reset hoặc phản hồi chậm |
| Mapping files | Lưu cấu hình stub dưới dạng JSON để tái sử dụng |
| Dynamic port | Chạy server test trên cổng được cấp động |
| Admin API | Đăng ký/xóa mapping và reset request journal |

WireMock có thể giúp test client rất sâu, nhưng các tính năng trên tự chúng không tạo ra lifecycle quản lý contract giữa nhiều consumer và provider.

## 2. Một mock độc lập không phải bằng chứng provider

Giả sử test có mapping:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            okJson("""
                {
                  "sku": "SKU-TEST-801",
                  "availableQuantity": 5
                }
                """)
        )
);
```

Consumer gọi endpoint và nhận JSON hợp lệ. Test PASS chứng minh:

- Client có thể gửi GET đến endpoint mock.
- Mapping WireMock đã nhận request và trả response.
- Client có thể parse response và tiếp tục logic được kiểm thử.

Test **không chứng minh**:

- Inventory Service thật có endpoint đó.
- Provider thật trả HTTP 200.
- Provider thật đặt Content-Type đúng.
- Provider thật trả field và kiểu dữ liệu như mapping.
- Authentication, authorization, database và serializer của provider hoạt động.
- Provider version sắp triển khai tương thích với consumer.

Bởi vậy, câu báo cáo chính xác là “consumer client test passed against WireMock stub”. Không nên ghi “Inventory Service provider verification passed” nếu test chưa chạy trên provider implementation.

## 3. Ba lớp thường bị nhầm lẫn

| Cách làm | Ai định nghĩa response? | Có chạy provider thật? | Có quản lý version contract? |
|---|---|---:|---:|
| WireMock độc lập | Người viết test/mapping | Không | Không tự có |
| Stub sinh từ SCC contract | Contract source và generator | Không khi consumer chạy stub | Có thể qua source control và artifact repository |
| Pact consumer test | Consumer Pact DSL/test tạo interaction | Không trong consumer test | Pact file có thể publish lên Broker |
| Pact provider verification | Pact đã publish và provider verifier | Có, qua provider boundary | Broker lưu verification result theo version |
| SCC provider verification | SCC Groovy/YAML và generated tests | Có, qua provider boundary | Contract source và CI/artifact workflow quản lý |
| E2E/integration test | Test scenario của hệ thống | Có thể có nhiều service thật | Không tự thay thế contract registry |

Không phải mock server kém giá trị. Nó chỉ trả lời câu hỏi hẹp hơn. Một consumer có thể cần WireMock cho nhiều tình huống khó tái tạo trên provider thật, còn contract workflow dùng để xác nhận ranh giới tương tác được các bên cùng chấp nhận.

## 4. Quy trình contract testing hoàn chỉnh gồm những gì?

Một quy trình consumer-driven contract testing thường có các bước:

1. Consumer xác định interaction mà client thực sự cần.
2. Consumer test chạy code client thật với mock server/contract test harness.
3. Contract artifact được tạo từ interaction và lưu theo consumer application version.
4. Contract được publish lên registry/Broker hoặc quản lý bằng source/artifact workflow.
5. Provider lấy contract cần xác minh.
6. Provider verifier chạy các interaction trên implementation provider thật với provider state phù hợp.
7. Verification result được lưu gắn với provider version và contract version.
8. Deployment pipeline kiểm tra compatibility với các consumer/provider versions đang được hỗ trợ.
9. Sau khi deploy, hệ thống ghi nhận version thực sự đang chạy.

Mock server có thể xuất hiện ở bước 2. Nhưng các bước versioning, provider verification, evidence và deployment compatibility không tự xuất hiện chỉ vì test có WireMock.

```mermaid
flowchart TD
    A[Consumer defines required interaction] --> B[Consumer test uses mock server]
    B --> C[Create contract artifact]
    C --> D[Publish versioned contract]
    D --> E[Provider selects contract]
    E --> F[Verify against real provider boundary]
    F --> G[Publish verification result]
    G --> H[Compatibility gate]
    H --> I[Deploy compatible application version]
    I --> J[Record actual deployment]
```

Quy trình này tạo bằng chứng ở cả phía consumer và provider. Nếu thiếu provider verification, nhóm chỉ biết consumer đã kiểm tra kỳ vọng của mình; chưa biết provider implementation có đáp ứng hay không.

## 5. WireMock độc lập trong Spring Boot consumer test

Giả sử Order Service có HTTP client:

```java
public class InventoryClient {

    private final RestClient restClient;

    public InventoryClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ReservationResponse reserve(
            ReservationRequest request) {

        return restClient.post()
            .uri("/api/reservations")
            .body(request)
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Có thể tạo WireMock server trong test và cấu hình base URL của RestClient trỏ tới cổng động. Ví dụ dưới đây minh họa ý tưởng; cách inject property phụ thuộc cấu hình Spring Boot và phiên bản WireMock:

```java
@SpringBootTest
class InventoryClientTest {

    static WireMockServer inventory;

    @BeforeAll
    static void startMock() {
        inventory = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        inventory.start();
    }

    @AfterAll
    static void stopMock() {
        inventory.stop();
    }

    @Test
    void mapsReservationResponse() {
        inventory.stubFor(
            post(urlEqualTo("/api/reservations"))
                .willReturn(
                    aResponse()
                        .withStatus(201)
                        .withHeader(
                            "Content-Type",
                            "application/json"
                        )
                        .withBody("""
                            {
                              "reservationId": "res-test-801",
                              "status": "RESERVED"
                            }
                            """)
                )
        );

        // Cấu hình InventoryClient dùng inventory.baseUrl()
        // rồi gọi client và assert kết quả domain.
    }
}
```

Điểm quan trọng là test gọi InventoryClient thật, không gọi trực tiếp mapping. WireMock kiểm soát dependency bên ngoài; client vẫn thực hiện serialization/deserialization và mapping của chính ứng dụng.

### 5.1. Xác minh request gửi đến WireMock

Có thể kiểm tra client gửi đúng method/path/header/body:

```java
inventory.verify(
    postRequestedFor(urlEqualTo("/api/reservations"))
        .withHeader(
            "Content-Type",
            containing("application/json")
        )
        .withRequestBody(
            matchingJsonPath(
                "$.quantity",
                equalTo("2")
            )
        )
);
```

Đây là request verification trên mock server. Nó cho biết request đã tới WireMock và khớp matcher. Nó không phải provider verification vì request không được gửi đến Inventory Service thật.

## 6. Mapping độc lập có thể trôi khỏi API thực tế

Một nhóm viết WireMock mapping thủ công trong test:

```json
{
  "request": {
    "method": "POST",
    "url": "/api/reservations"
  },
  "response": {
    "status": 201,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "reservationId": "res-test-801",
      "status": "RESERVED"
    }
  }
}
```

Sau đó provider đổi API thật sang trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "res-test-801",
  "state": "RESERVED"
}
```

WireMock mapping không tự cập nhật. Consumer tests vẫn xanh vì chúng tiếp tục nhận response cũ từ mapping. Đây là **contract drift**: mock và provider không còn mô tả cùng một interaction.

Drift dễ xảy ra khi consumer và provider ở repository khác nhau, mapping được copy/paste, không có owner cập nhật, provider release không chạy consumer contracts hoặc stub artifact không có version/provenance.

Để giảm drift, hãy tạo stub từ một nguồn contract có ownership/version, và chạy provider verification trước khi công bố artifact cho consumer.

## 7. Khi nào nên dùng WireMock độc lập?

WireMock độc lập phù hợp khi mục tiêu là cô lập một dependency hoặc kiểm tra client behavior mà không cần quy trình chia sẻ contract.

Ví dụ:

- Kiểm tra client retry khi nhận 503.
- Kiểm tra timeout hoặc connection reset.
- Mô phỏng rate limit 429 và Retry-After.
- Kiểm tra pagination qua nhiều trang.
- Mô phỏng response malformed để xác minh error handling.
- Kiểm tra client gửi header correlation hoặc idempotency key.
- Kiểm tra fallback khi dependency không khả dụng.
- Tạo test deterministic cho một nhánh hiếm gặp.

Những tình huống này thường cần mock được điều khiển chi tiết theo test. Không nhất thiết mọi mapping phải publish lên Pact Broker hoặc artifact repository.

### 7.1. Mô phỏng lỗi và độ trễ

Ví dụ trả 503:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            aResponse()
                .withStatus(503)
                .withHeader("Retry-After", "3")
                .withBody("""
                    {"code":"INVENTORY_UNAVAILABLE"}
                    """)
        )
);
```

Hoặc mô phỏng độ trễ:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1500)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-TEST-801","availableQuantity":5}
                    """)
        )
);
```

Đây là cách kiểm tra timeout/retry behavior của consumer. Không nên đưa mọi fault-injection mapping vào contract public nếu consumer/provider không cam kết những tình huống đó như interaction chính thức.

## 8. Khi nào WireMock không đủ?

WireMock độc lập không đủ khi câu hỏi cần trả lời là:

- Provider version sắp release có đáp ứng expectation của consumer không?
- Consumer version đang deployed có còn tương thích với provider mới không?
- Những consumer nào đang phụ thuộc vào field/header/status sắp bị xóa?
- Verification result nào ứng với provider commit và contract revision nào?
- Deployment có thể tiến hành an toàn trong môi trường cụ thể không?
- Một stub artifact có được sinh từ contract đã verify không?

Các câu hỏi đó cần contract lifecycle, versioning, provider verification và compatibility policy. WireMock có thể tham gia làm test server, nhưng không tự cung cấp toàn bộ quy trình.

## 9. Pact consumer test: mock server tạo Pact chứ không chỉ mapping thủ công

Trong Pact, consumer test định nghĩa interaction qua Pact DSL. Pact JVM cung cấp mock server cho test; consumer code gửi request đến server này. Nếu interaction được thực hiện và assertions thành công, Pact file JSON được tạo theo contract.

Ví dụ minh họa Pact JVM:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact reserveStock(
        PactDslWithProvider builder) {

    return builder
        .given("stock is available")
        .uponReceiving("a reservation request")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ord-test-801")
            .stringValue("sku", "SKU-TEST-801")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringType("reservationId", "res-test-801")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

Đây là ví dụ minh họa DSL; imports, annotation và test runner cần khớp Pact JVM version. Trong test thực, phải gọi HTTP client của Order Service tới Pact mock server và xác minh kết quả client. Chỉ khai báo method Pact mà không thực thi consumer code thì chưa đủ bằng chứng consumer integration.

Pact mock server không phải WireMock mapping thủ công. Nó được dựng từ interaction DSL, đồng thời tạo Pact artifact có thể publish lên Broker.

## 10. Pact Broker bổ sung lifecycle và version evidence

Pact Broker lưu trữ Pact và metadata của các application versions. Một workflow điển hình:

1. Consumer CI chạy Pact consumer tests.
2. Pact JSON được publish theo consumer application version.
3. Provider CI lấy các Pact cần xác minh theo selector/chính sách.
4. Provider verifier chạy interaction trên provider thật.
5. Provider CI publish verification result.
6. Deployment pipeline kiểm tra compatibility bằng can-i-deploy theo environment.
7. Sau deploy, ghi nhận application version thực sự đang chạy.

Ví dụ version metadata:

```text
Consumer pacticipant: OrderService
Consumer version: 4f2c301a
Provider pacticipant: InventoryService
Provider version: 82d9b17c
Target environment: production
```

Pact Broker không chỉ là nơi upload file. Nó kết nối contract content, consumer/provider versions, verification results và deployment/release metadata.

Một mapping WireMock tự viết không tự có những metadata này. Muốn dùng mapping trong một quy trình versioned, nhóm cần tự định nghĩa nơi lưu trữ, owner, version, provenance và cách kiểm tra provider.

## 11. Provider verification của Pact không phải test trên mock server

Provider verification cần chạy verifier trên provider implementation. Verifier đọc Pact đã publish và gửi interactions đến provider endpoint/test harness.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant V as Provider verifier
    participant P as Provider implementation
    C->>B: Publish Pact with consumer version
    V->>B: Select Pact versions
    B-->>V: Pact content
    V->>P: Send interaction request
    P-->>V: Actual response
    V->>V: Compare with Pact expectations
    V->>B: Publish verification result
```

Nếu verifier gửi request vào WireMock mapping được dựng từ chính Pact, test chỉ chứng minh mock server khớp Pact. Nó không xác minh Inventory Service thật.

Provider state phải tạo preconditions trên provider test environment: ví dụ stock có sẵn cho SKU test. Không dùng test double để giả lập chính response boundary đang được xác minh.

## 12. Spring Cloud Contract: một contract source, hai đầu ra

Spring Cloud Contract dùng Groovy/YAML DSL làm contract source. Từ nguồn đó, SCC có thể:

- Sinh provider-side tests để gọi provider implementation và assert response.
- Sinh stub mappings để consumer dùng.
- Đóng gói stub mappings thành JAR.
- Hỗ trợ consumer lấy và chạy stub qua Stub Runner.

Ví dụ contract:

```groovy
Contract.make {
    description 'Create a stock reservation'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
            header(
                'Location',
                '/api/reservations/res-test-801'
            )
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

Từ cùng contract, hai nhánh được tạo:

```mermaid
flowchart TD
    A[SCC Groovy/YAML contract] --> B[Generated provider test]
    A --> C[Generated WireMock mapping]
    B --> D[Run against real Spring provider]
    D --> E[Provider verification result]
    C --> F[Package stub JAR]
    F --> G[Stub Runner]
    G --> H[Consumer client test]
```

Generated WireMock mapping trong nhánh stub có thể được thực thi bởi WireMock runtime, nhưng mapping này có nguồn gốc từ SCC contract. Điều đó khác với việc developer tự viết mapping thủ công và không có provider verification.

**Stub Runner không phải provider verifier.** Nó khởi chạy stub để consumer test gọi; provider verification là một nhánh khác cần chạy trên provider implementation.

## 13. Spring Cloud Contract Stub Runner làm gì?

Stub Runner giúp consumer project tải và chạy stubs theo tọa độ artifact, thường là từ local hoặc remote Maven repository. Một consumer test có thể cấu hình:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {
    // Inventory client gọi endpoint do Stub Runner khởi chạy.
}
```

Tọa độ chỉ là ví dụ. Consumer cần cấu hình repository, dependency, port hoặc service discovery phù hợp để HTTP client trỏ tới stub server.

Stub Runner thường khởi chạy stub mappings cho service được khai báo; trong các cấu hình HTTP phổ biến, runtime stub dựa trên WireMock. Nhưng **Stub Runner thêm cơ chế resolve artifact, chọn version và quản lý lifecycle stub**. Nó không chỉ là một WireMock server được tạo tùy ý trong một test.

### 13.1. Lợi ích so với mapping riêng lẻ

| Mapping WireMock tự viết | SCC Stub Runner |
|---|---|
| Mapping nằm trong test hoặc test resources | Stub đến từ artifact có coordinates/version |
| Team tự duy trì và đồng bộ mapping | Mapping được sinh từ contract source |
| Không tự có provider verification | Có thể kết hợp với generated provider tests riêng |
| Không tự có repository provenance | Artifact repository có thể lưu version/digest/provenance |
| Test tự khởi tạo/định cấu hình server | Runner quản lý stub server theo cấu hình |
| Không tự có compatibility gate | Có thể nối với provider test/release pipeline |

WireMock standalone vẫn có ưu điểm linh hoạt; Stub Runner phù hợp khi nhiều consumer cần dùng cùng một stub artifact được quản lý.

## 14. So sánh ba cách viết stub

### 14.1. WireMock Java API

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            okJson("""
                {"sku":"SKU-TEST-801","availableQuantity":5}
                """)
        )
);
```

Người viết test tự định nghĩa response. Phù hợp cho test cục bộ, fault injection và hành vi client cụ thể.

### 14.2. WireMock mapping JSON

```json
{
  "request": {
    "method": "GET",
    "url": "/api/stock/SKU-TEST-801"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "sku": "SKU-TEST-801",
      "availableQuantity": 5
    }
  }
}
```

Mapping có thể lưu trong resources và tái sử dụng. Nhưng file JSON vẫn không tự xác minh provider hay tạo version compatibility evidence.

### 14.3. Spring Cloud Contract DSL

```groovy
Contract.make {
    request {
        method GET()
        url '/api/stock/SKU-TEST-801'
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-TEST-801',
            availableQuantity: 5
        )
    }
}
```

Contract source được SCC dùng để sinh provider tests và stub mappings. Khi chạy provider tests trên implementation, nhóm có bằng chứng provider-side cho interaction đã mô tả.

Điểm khác biệt không nằm ở việc cả ba đều có thể trả JSON. Điểm khác nằm ở **nguồn sự thật, ownership, cách sinh artifact và quy trình xác minh**.

## 15. WireMock scenario không đồng nghĩa với provider state

WireMock hỗ trợ scenario để thay đổi response theo chuỗi request. Ví dụ mock có thể trả PENDING lần đầu và COMPLETED lần sau.

```java
stubFor(
    get(urlEqualTo("/api/operations/op-test-801"))
        .inScenario("operation lifecycle")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
            {"operationId":"op-test-801","status":"PENDING"}
            """))
        .willSetStateTo("completed")
);

stubFor(
    get(urlEqualTo("/api/operations/op-test-801"))
        .inScenario("operation lifecycle")
        .whenScenarioStateIs("completed")
        .willReturn(okJson("""
            {"operationId":"op-test-801","status":"COMPLETED"}
            """))
);
```

Đây là state của **mock server**. Nó thay đổi mapping behavior dựa trên request history.

Provider state trong Pact/SCC có mục đích khác: chuẩn bị trạng thái của provider implementation để interaction có thể được xác minh. Ví dụ provider database cần có operation op-test-801 ở trạng thái PENDING. Mock scenario không tự tạo record hoặc state trong provider database.

| Khái niệm | Nơi state tồn tại | Mục đích |
|---|---|---|
| WireMock scenario | Mock server | Chuyển đổi response mô phỏng |
| Pact provider state | Provider test environment | Chuẩn bị precondition cho provider verification |
| SCC test setup/state | Provider test environment/base class | Chuẩn bị dữ liệu cho generated test |
| Business workflow state | Hệ thống thực | Trạng thái nghiệp vụ runtime |

Không dùng tên “provider state” cho scenario state của WireMock nếu điều đó làm người đọc tưởng provider thật đã được chuẩn bị.

## 16. Request verification trên WireMock có giới hạn gì?

WireMock có thể xác nhận request đã được gửi:

```java
verify(
    1,
    postRequestedFor(urlPathEqualTo("/api/reservations"))
        .withHeader("Accept", containing("application/json"))
        .withRequestBody(
            matchingJsonPath("$.quantity", equalTo("2"))
        )
);
```

Điều này chứng minh consumer code đã phát request phù hợp tới mock server trong test. Nó không chứng minh provider nhận request, vì provider không chạy trong đường đi này.

Để tránh nhầm lẫn, report nên nói:

- “OrderService client gửi POST đúng path/body đến WireMock.”
- Không nói “InventoryService nhận POST đúng” nếu request không đến provider thật.
- Không nói “provider contract verification PASS” nếu chưa chạy verifier trên provider.

## 17. Dùng WireMock cùng Pact hoặc SCC mà không tạo hai nguồn sự thật

Có thể sử dụng WireMock độc lập và contract workflow trong cùng dự án:

- WireMock thủ công cho timeout, network faults và edge cases.
- Pact consumer tests cho interactions mà consumer muốn chia sẻ với provider.
- Pact provider verification để kiểm tra provider implementation.
- SCC contracts/stub artifacts nếu provider team muốn contract source do provider sở hữu.
- Stub Runner để consumer tests dùng stub versioned.

Nhưng cần tránh cùng một interaction được định nghĩa riêng rẽ ở nhiều nơi. Ví dụ Pact DSL trả 201 với field reservationId, WireMock JSON mapping trả 200 với field id, còn SCC Groovy contract lại trả 201 với reservationId. Nếu không có quy tắc đồng bộ, mỗi test suite có thể xanh theo một contract khác nhau.

Một nguyên tắc tốt: **mỗi interaction chia sẻ giữa consumer và provider phải có một nguồn contract authoritative được chỉ định**. WireMock độc lập có thể tạo scenario test bổ sung; nếu mapping đang mô tả cùng interaction chính thức, hãy sinh hoặc kiểm tra nó từ nguồn authoritative thay vì copy thủ công.

## 18. Kiểm soát drift giữa WireMock và provider

Các cách giảm drift:

- Dùng Pact/SCC cho những interactions được chia sẻ giữa team.
- Đưa contract source vào version control với owner/review.
- Chạy provider verification trong provider CI.
- Publish stub artifact chỉ từ contract revision đã được kiểm chứng theo policy.
- Gắn artifact coordinates với provider version và contract revision.
- Consumer pin stub version thay vì dùng latest.
- Có quy trình deprecation khi field/status/header bị thay đổi.
- Theo dõi deployed consumer versions trước breaking change.
- Giữ WireMock-only mappings cho test-specific behavior hoặc ghi rõ owner/lý do.
- Định kỳ tìm mapping cũ không còn tương ứng với client code.

Không phải mapping WireMock nào cũng cần chuyển thành Pact. Một mapping dùng để mô phỏng timeout 10 giây có thể chỉ là test fixture. Chuyển mọi fault injection thành public contract có thể làm hợp đồng quá rộng và khó duy trì.

## 19. CI/CD cho WireMock độc lập và contract workflow

Pipeline chỉ có WireMock tests có thể như sau:

```text
Consumer CI
  → compile
  → run unit tests
  → start WireMock
  → run HTTP client tests
  → verify request journal
  → stop WireMock
```

Pipeline này xác minh consumer code với mock behavior. Nó không có provider verification.

Một pipeline SCC provider có thể là:

```text
Provider CI
  → checkout provider + contract revision
  → generate provider tests
  → compile generated tests
  → run tests on real Spring provider boundary
  → package stub mappings/JAR
  → scan artifact and record provenance
  → publish immutable stub version
```

Một pipeline Pact có thể là:

```text
Consumer CI
  → run Pact consumer test
  → publish Pact with consumer version

Provider CI
  → select Pact from Broker
  → verify against provider implementation
  → publish verification result

Deployment CI
  → can-i-deploy for target environment
  → deploy approved application version
  → record actual deployment
```

Ba pipeline có thể cùng tồn tại. Chúng tạo các loại evidence khác nhau và nên được đặt tên chính xác trong build reports.

## 20. Ví dụ quyết định: nên dùng cách nào?

| Nhu cầu | WireMock độc lập | Pact | SCC + Stub Runner |
|---|---:|---:|---:|
| Mô phỏng timeout/connection reset | Rất phù hợp | Không phải mục đích chính | Không phải mục đích chính |
| Test client mapping với response cụ thể | Phù hợp | Rất phù hợp khi là shared interaction | Phù hợp |
| Tạo consumer-driven contract artifact | Không tự có | Có | Không theo mô hình consumer-generated Pact |
| Provider verification | Không tự có | Có verifier | Generated provider tests |
| Stub artifact versioned cho nhiều consumer | Tự xây thêm | Pact workflow tùy kiến trúc | Stub JAR/Stub Runner |
| Pact Broker compatibility/deployment gate | Không tự có | Có | Không tự động từ SCC stub JAR |
| Test edge cases hiếm | Rất phù hợp | Chỉ khi là interaction cần chia sẻ | Có thể nhưng không phải lúc nào cũng cần |
| Source contract do provider sở hữu | Không tự có | Không phải ownership mặc định | SCC hỗ trợ |
| Request journal verification | Có | Mock server có interaction verification riêng | Stub Runner có server behavior riêng |

Chọn công cụ theo câu hỏi cần trả lời, không chỉ theo việc test có cần HTTP response giả hay không.

## 21. Các lỗi thường gặp khi nhầm mock với contract

### 21.1. “WireMock trả đúng JSON nên provider đã đúng”

Sai vì mock server đang trả JSON do test cấu hình. Provider chưa chạy.

### 21.2. “Mapping có trong Git nên đó là contract chính thức”

Sai nếu không có consumer/provider ownership, versioning, verification và lifecycle. File có thể chỉ là test fixture.

### 21.3. “Stub Runner chạy WireMock nên giống hệt WireMock độc lập”

Không hoàn toàn. Stub Runner thêm artifact resolution, coordinates, version selection và lifecycle quản lý stubs được sinh từ contract. WireMock là runtime engine/implementation detail trong nhiều HTTP stub configurations.

### 21.4. “Pact mock server là provider verifier”

Sai. Pact mock server thường phục vụ consumer test; provider verifier chạy các interactions trên provider implementation.

### 21.5. “Pact Broker chỉ là nơi upload JSON”

Thiếu. Broker lưu version/verification/deployment metadata và hỗ trợ compatibility selection/gates khi workflow được cấu hình đầy đủ.

### 21.6. “SCC generated stub đã verify provider”

Sai nếu generated provider tests chưa chạy hoặc bị skip. Stub generation và provider verification là hai nhánh khác nhau.

### 21.7. “Một mock cho mọi consumer là đủ”

Không nếu consumer khác nhau có expectations khác nhau. Contract workflow cần quản lý interactions và version của từng consumer.

### 21.8. “Mock nên chứa toàn bộ API response”

Không cần. Chỉ mô tả phần client thực sự dùng cho test tương ứng; mapping quá rộng tạo coupling và làm fixture khó duy trì.

## 22. Cách chuyển từ WireMock-only sang contract workflow

Không cần xóa toàn bộ WireMock tests để áp dụng Pact hoặc SCC. Có thể chuyển dần:

**Bước 1 — Inventory mappings.** Xác định mapping nào chỉ dùng cho fault injection, mapping nào mô tả interaction chính mà nhiều consumer/provider cùng phụ thuộc.

**Bước 2 — Chọn shared interactions.** Ưu tiên endpoint quan trọng, nhiều consumer, có breaking changes hoặc incident lịch sử.

**Bước 3 — Xác định owner.** Consumer team sở hữu Pact expectation; provider team có thể sở hữu SCC contracts; thống nhất nguồn authoritative.

**Bước 4 — Tạo contract source.** Viết Pact DSL hoặc SCC Groovy/YAML với synthetic examples và matching rules đúng mức.

**Bước 5 — Giữ test client thực.** Consumer test vẫn gọi HTTP client thực; thay mock mapping thủ công bằng Pact mock server hoặc SCC Stub Runner cho interactions đã chuyển.

**Bước 6 — Thêm provider verification.** Chạy Pact verifier hoặc SCC generated tests trên provider implementation/test environment.

**Bước 7 — Quản lý version.** Publish Pact lên Broker hoặc SCC stub JAR vào artifact repository; gắn với commit/version cụ thể.

**Bước 8 — Đặt compatibility gate.** Kiểm tra evidence trước deploy, cân nhắc consumer versions đang deployed.

**Bước 9 — Duy trì WireMock cho test-specific cases.** Giữ timeout, malformed payload, network fault và scenario riêng nếu chúng không phải cam kết API chia sẻ.

**Bước 10 — Dọn mapping trùng lặp.** Chỉ xóa mapping thủ công khi consumer tests đã chuyển và không còn test nào phụ thuộc.

## 23. Quản lý version và provenance cho stub

Một WireMock mapping nằm trong test resources có thể được version theo Git commit của consumer project, nhưng nó không tự có provider version hoặc verification evidence.

Với SCC stub artifact, tọa độ ví dụ:

```text
com.example:inventory-service:4.2.0:stubs
```

Artifact nên truy vết được:

- Provider application version/commit.
- Contract source revision.
- SCC plugin version.
- Build ID.
- Generated tests executed/failed/skipped.
- Provider verification result.
- Artifact digest.
- Publisher identity.
- Thời điểm publish.

Không overwrite cùng version bằng nội dung mapping khác. Consumer nên pin exact version để build có thể tái lập.

Với Pact, Broker quản lý Pact content theo consumer versions và verification results. Không dùng một WireMock mapping thủ công để giả định Broker đã biết consumer expectation.

## 24. Bảo vệ dữ liệu và secrets trong mock mappings

Mock responses thường được lưu trong repository, CI artifact hoặc test reports. Không đưa vào mappings:

- API keys, OAuth access/refresh tokens.
- Password, private key, session cookie.
- PII thật hoặc dữ liệu giao dịch khách hàng.
- Authorization header production.
- Response body copy trực tiếp từ production nếu chưa làm sạch.

Dùng synthetic identifiers như ord-test-801, res-test-801 và token placeholder vô hiệu. Nếu cần kiểm tra Authorization header, dùng value giả có định dạng phù hợp hoặc matcher presence/shape, không dùng credential thật.

Mock server thường không thực thi authentication/authorization giống provider. Nếu client gửi header đúng đến WireMock, điều đó không chứng minh provider xác minh chữ ký, scope hoặc quyền truy cập. Security tests riêng cần chạy trên auth boundary phù hợp.

## 25. WireMock trong kiểm thử messaging và asynchronous flows

WireMock chủ yếu mô phỏng HTTP. Nếu hệ thống trao đổi Kafka/AMQP message, một HTTP mock không chứng minh producer/consumer message contract.

Có thể dùng WireMock cho callback HTTP hoặc webhook receiver trong test, nhưng cần kiểm tra message contract riêng bằng Pact message, SCC messaging contracts hoặc schema registry/validator phù hợp.

Ví dụ:

- Payment provider gửi webhook HTTP đến Order Service: WireMock có thể giả lập webhook sender, nhưng contract request/response và signature validation cần test rõ.
- Inventory producer phát Kafka event: WireMock không thay thế Kafka broker test hoặc message payload verification.
- Consumer gọi polling endpoint: WireMock có thể mô phỏng 202 rồi 200, nhưng không chứng minh asynchronous worker thật hoàn tất đúng.

Chọn test harness theo giao thức ở boundary.

## 26. Checklist chọn WireMock hay contract workflow

- [ ] Mục tiêu chỉ là cô lập HTTP dependency trong một test?
- [ ] Response mapping có owner và được cập nhật cùng client/provider không?
- [ ] Interaction có được nhiều consumer/provider teams chia sẻ?
- [ ] Cần biết provider implementation có đáp ứng expectation không?
- [ ] Cần lưu contract theo application version?
- [ ] Cần theo dõi consumer/provider versions đang deployed?
- [ ] Cần compatibility gate trước deploy?
- [ ] Stub cần được phân phối qua artifact repository?
- [ ] Có cần test timeout, malformed body, network faults riêng?
- [ ] Có test nào đang gọi mock server thay vì provider thật nhưng report lại ghi provider verified?
- [ ] Có mapping thủ công trùng với Pact/SCC contract không?
- [ ] Có version/provenance/digest cho stub artifact?
- [ ] Có synthetic data và secret scanning cho mapping/artifact?
- [ ] Có provider verification thực sự chạy, không bị skip?
- [ ] Có phân biệt WireMock scenario với provider state?
- [ ] Consumer pin version stub cụ thể thay vì dùng latest?

Nếu câu hỏi chỉ là “client xử lý response này như thế nào?”, WireMock độc lập thường đủ. Nếu câu hỏi là “consumer và provider có cùng hiểu một interaction không, và phiên bản nào tương thích?”, cần contract lifecycle và provider verification.

## 27. Bài thực hành: cùng một response, hai mức kiểm thử

Giả sử Order Service gọi Inventory Service để tạo reservation.

### Phần A — WireMock độc lập

1. Khởi động WireMock trên dynamic port.
2. Tạo mapping POST /api/reservations.
3. Khi request có SKU tổng hợp và quantity hợp lệ, trả 201, Content-Type JSON, Location và reservation ID.
4. Cấu hình InventoryClient dùng mock base URL.
5. Gọi reserve() và xác nhận client nhận reservationId.
6. Dùng WireMock verify() để xác nhận request method/path/body.

Kết quả được phép báo: “consumer client test passed against WireMock”.

### Phần B — Contract workflow

1. Chuyển interaction shared sang Pact consumer DSL hoặc SCC Groovy/YAML.
2. Consumer test chạy client thật với Pact mock server hoặc SCC stub.
3. Publish contract/Pact hoặc stub artifact theo version.
4. Provider CI chạy Pact verifier hoặc SCC generated provider tests trên Inventory Service thật.
5. Chuẩn bị provider state: SKU còn hàng.
6. Xác minh status 201, Location và body.
7. Lưu verification evidence gắn provider version/contract revision.
8. Dùng Broker compatibility gate hoặc release policy phù hợp trước deploy.
9. Nếu dùng SCC, chỉ công bố stub artifact sau gate verify theo policy.

Kết quả được phép báo: “consumer contract test passed” và “provider verification passed” nếu hai pipeline tương ứng thực sự chạy thành công.

### Phần C — So sánh

| Câu hỏi | Phần A | Phần B |
|---|---|---|
| Client đã gửi request đúng chưa? | Có, tới mock | Có, tới contract mock/stub |
| Provider thật có đáp ứng không? | Không biết | Có bằng chứng nếu verifier chạy thật |
| Contract có version/owner? | Tùy team tự xây | Có cơ chế theo Pact/SCC workflow |
| Consumer compatibility được theo dõi? | Không tự có | Có thể qua Broker/policy |
| Có test timeout/fault dễ dàng? | Rất phù hợp | Có thể bổ sung riêng |

## 28. Kết luận

WireMock độc lập là công cụ mạnh để mô phỏng HTTP dependency và kiểm tra consumer client: request có đúng không, client parse response ra sao, retry thế nào khi timeout hoặc server lỗi. Nhưng một mapping thủ công chỉ chứng minh test đã tương tác với **mock server do chính test cấu hình**.

Quy trình contract testing rộng hơn: consumer ghi lại expectations thành contract có version, provider chạy verification trên implementation thật, kết quả được lưu theo application versions và deployment pipeline kiểm tra compatibility. Với Spring Cloud Contract, cùng một contract source có thể sinh provider tests và stub mappings; Stub Runner giúp consumer tải và chạy stub artifact có version. Với Pact, consumer test tạo Pact, Pact Broker lưu contract/verification/deployment evidence và provider verifier xác minh provider.

**Hãy dùng WireMock cho mock behavior cần điều khiển trong test; dùng Pact hoặc Spring Cloud Contract khi cần chia sẻ, version hóa và xác minh cam kết giữa consumer/provider.** Hai cách bổ sung cho nhau, nhưng không được đổi tên một test trên mock thành provider verification.
