# Consumer test xanh nhưng client thật không được thực thi

Một consumer contract test chỉ có giá trị khi nó thực sự kiểm tra cách ứng dụng gửi request và xử lý response ở ranh giới tích hợp. Trong Java/Spring, một test có thể báo PASS dù HTTP client thật chưa từng được gọi: test chỉ khai báo Pact interaction, mock luôn client bean, dùng một service fake trả sẵn kết quả, chạy nhầm test source set hoặc tạo reactive pipeline nhưng không subscribe.

Khi đó, CI xanh chỉ chứng minh phần test double và assertion nội bộ hoạt động. Nó chưa chứng minh consumer tạo đúng HTTP request, gửi đúng header/body, gọi đúng endpoint, deserialize response hay chuyển lỗi thành hành vi nghiệp vụ phù hợp. Contract có thể được tạo từ một ví dụ tĩnh mà code production không hề sử dụng.

Bài học này thuộc chương **Chẩn đoán sự cố** của mô-đun thực hành contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là điều tra tình huống **consumer test xanh nhưng client thật không được thực thi**: nhận diện dấu hiệu, truy vết luồng gọi, loại bỏ mock che mất client, kiểm tra test discovery và asynchronous execution, xác minh request tới Pact mock server hoặc Stub Runner, rồi bảo đảm CI lưu đúng bằng chứng.

## 1. “Test xanh” có thể đang chứng minh điều gì?

Một consumer test thường có nhiều lớp:

1. Test framework phát hiện và gọi test method.
2. Contract/mock server được khởi tạo với interaction mong đợi.
3. Ứng dụng tạo request qua HTTP client.
4. Mock server nhận và match request.
5. Mock server trả response.
6. Client deserialize response.
7. Service/controller xử lý kết quả.
8. Assertion kiểm tra hành vi mà consumer cần.
9. Contract artifact được ghi hoặc publish theo workflow.

Nếu test chỉ hoàn tất bước 1, 2 và 8 bằng một mock service, kết quả vẫn có thể PASS. Những bước quan trọng ở giữa chưa từng xảy ra.

| Test thực hiện | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Chỉ khai báo Pact DSL | Interaction được mô tả trong code | HTTP client đã gửi request |
| Mock service trả DTO | Business code xử lý DTO mock | HTTP serialization/deserialization đúng |
| Mock HTTP client bean | Caller dùng mock bean | Client thật được khởi tạo hoặc gọi |
| Gọi client thật đến Pact mock server | Request đi qua HTTP client và được mock server xử lý | Provider thật tương thích |
| Provider verification chạy trên provider | Provider implementation đáp ứng Pact đã chọn | Deployment production chắc chắn đúng |
| Broker lưu verification result | Có evidence gắn version theo workflow | Consumer test đã gọi client nếu consumer test không thực thi |

Điểm cần phân biệt: **consumer test phải gọi client thật của ứng dụng; provider verification phải gọi provider thật**. Đây là hai chiều kiểm tra khác nhau.

## 2. Luồng consumer đúng cần có request đi qua client thật

Ví dụ Order Service gọi Inventory Service để tạo reservation:

```mermaid
sequenceDiagram
    participant T as Consumer test
    participant S as OrderService
    participant C as InventoryHttpClient
    participant P as Pact mock server
    T->>S: Gọi use case reserveStock
    S->>C: reserve(request)
    C->>P: HTTP POST /api/reservations
    P-->>C: HTTP 201 + JSON
    C-->>S: ReservationResponse
    S-->>T: Kết quả nghiệp vụ
    T->>T: Assert kết quả và side effect
```

Test có thể dùng Pact mock server hoặc stub do Spring Cloud Contract Stub Runner khởi chạy. Trong cả hai trường hợp, test phải kích hoạt **đường gọi production client**. Nếu test tự tạo response DTO rồi truyền thẳng vào service, HTTP client bị bỏ qua.

Một consumer test có giá trị nên kiểm tra được ít nhất:

- Client tạo đúng HTTP method và path.
- Query parameters, headers và body phù hợp contract.
- Client thực sự gửi request tới mock/stub endpoint.
- Response được deserialize thành kiểu dữ liệu đúng.
- Status/error được chuyển thành kết quả hoặc exception đúng.
- Kết quả HTTP ảnh hưởng đến hành vi ứng dụng như dự kiến.

## 3. Nguyên nhân thường gặp

| Nguyên nhân | Vì sao test vẫn xanh? | Dấu hiệu điều tra |
|---|---|---|
| Chỉ khai báo Pact interaction | DSL được tạo nhưng client không được gọi | Không có request trong mock server |
| Mock toàn bộ client bean | Service nhận kết quả từ mock | Mock/Mockito expectation được dùng |
| Mock service phía trên client | Đường đi dừng trước HTTP client | Client bean không được inject vào test path |
| Dùng constructor trực tiếp với fake | Test không dùng Spring wiring thật | Test tự tạo service bằng dependency giả |
| Test method không được discovery | Build chạy test khác | Báo cáo thiếu test class/method |
| Test bị disabled/skipped | Runner không thực thi test | Report có skipped/ignored |
| Reactive pipeline không subscribe | Request chỉ được mô tả bằng Publisher | Không có network call |
| Async call không await | Test kết thúc trước khi request chạy | Race condition hoặc request đến muộn |
| Client dùng base URL khác | Request đi nhầm host/port | Mock server không thấy request |
| Cache/fallback trả sẵn kết quả | Network call bị bypass | Kết quả có nhưng request journal rỗng |
| Contract test chỉ assert fixture | Assertion không gắn với HTTP interaction | Test xanh khi client URL sai |
| Build task không chạy contract tests | Unit suite khác vẫn xanh | Không có generated/consumer test report |

Không nên bắt đầu bằng việc nới matcher hoặc sửa contract. Trước hết xác định **request có rời khỏi ứng dụng và đến đúng mock server hay không**.

## 4. Chỉ khai báo Pact không có nghĩa consumer code đã chạy

Một method Pact DSL có thể định nghĩa request/response:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact reserveStock(
        PactDslWithProvider builder) {

    return builder
        .uponReceiving("a request to reserve stock")
        .path("/api/reservations")
        .method("POST")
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

Method này mô tả một interaction. Nó không tự gọi `InventoryHttpClient`. Nếu test chỉ tạo object Pact hoặc chỉ xác nhận method không ném exception, client production có thể chưa được thực thi lần nào.

Một consumer test cần gắn interaction vào Pact test runner và gọi code ứng dụng trong test method. Ví dụ minh họa theo Pact JVM JUnit 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "InventoryService")
class InventoryHttpClientPactTest {

    @Pact(consumer = "OrderService")
    RequestResponsePact reserveStock(
            PactDslWithProvider builder) {
        return builder
            .uponReceiving("reserve available stock")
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

    @Test
    @PactTestFor(pactMethod = "reserveStock")
    void sendsRequestAndMapsResponse(MockServer mockServer) {
        InventoryHttpClient client =
            new InventoryHttpClient(
                RestClient.builder()
                    .baseUrl(mockServer.getUrl())
                    .build()
            );

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
        assertThat(response.status())
            .isEqualTo("RESERVED");
    }
}
```

Đây là ví dụ theo phong cách Pact JVM JUnit 5; imports, annotation composition, API của `MockServer` và phiên bản Pact cần khớp dependency thực tế. Ý nghĩa cốt lõi: test gọi `client.reserve(...)`, client gửi HTTP đến mock server do Pact quản lý, rồi assertion kiểm tra response được client xử lý.

Nếu chỉ có method `reserveStock` mà không có test method gọi client, chưa có bằng chứng consumer HTTP client đã thực thi.

## 5. Mock toàn bộ client bean là nguyên nhân phổ biến nhất

Xét service:

```java
@Service
class ReservationService {

    private final InventoryHttpClient inventoryClient;

    ReservationService(InventoryHttpClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    ReservationResult reserve(ReservationRequest request) {
        ReservationResponse response =
            inventoryClient.reserve(request);

        return ReservationResult.from(response);
    }
}
```

Một test dùng Mockito:

```java
@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    @Mock
    InventoryHttpClient inventoryClient;

    @InjectMocks
    ReservationService service;

    @Test
    void reservesStock() {
        when(inventoryClient.reserve(any()))
            .thenReturn(
                new ReservationResponse(
                    "res-test-801",
                    "RESERVED"
                )
            );

        ReservationResult result =
            service.reserve(testRequest());

        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

Test này hợp lệ nếu mục tiêu là kiểm tra logic mapping của `ReservationService`. Nhưng nó **không phải consumer HTTP contract test**: `InventoryHttpClient.reserve` đã bị mock, nên không có request HTTP nào được gửi.

Nếu test này được đặt tên `InventoryContractTest` và report là consumer contract PASS, tên và kết luận đã vượt quá bằng chứng thực tế.

Cách sửa không phải bỏ mọi unit test. Giữ unit test riêng cho service; thêm một consumer contract test ở boundary client, dùng `InventoryHttpClient` thật và Pact mock server/Stub Runner.

## 6. Cẩn thận với @MockBean, @MockitoBean và test slices

Trong Spring test context, một bean có thể bị thay bằng mock qua các cơ chế như `@MockBean` ở Spring Boot cũ hoặc `@MockitoBean` trong các phiên bản Spring Framework mới hơn.

Ví dụ:

```java
@SpringBootTest
class InventoryContractTest {

    @MockitoBean
    InventoryHttpClient inventoryClient;

    @Test
    void reservesStock() {
        when(inventoryClient.reserve(any()))
            .thenReturn(fakeResponse());

        // Test chạy xanh mà HTTP client thật không được gọi.
    }
}
```

Nếu mục tiêu là kiểm tra HTTP client, không thay `InventoryHttpClient` bằng mock trong test đó.

Cũng cần để ý:

- `@WebMvcTest` thường chỉ dựng web slice, không tự dựng mọi outbound client.
- `@DataJpaTest` tập trung vào persistence, không phải HTTP client.
- `@MockBean`/`@MockitoBean` có thể thay bean mà test muốn xác minh.
- `@Import(TestConfiguration.class)` có thể đăng ký fake client.
- `@Primary` test bean có thể được inject thay cho implementation thật.
- `@Profile("test")` có thể vô tình chọn adapter không gọi HTTP.
- `@ConditionalOnProperty` có thể làm client bean thật không được tạo.

Đọc test configuration và bean wiring của chính test class. Đừng suy ra bean thật đang được dùng chỉ vì application context khởi động thành công.

## 7. Phân biệt mock client, mock dependency và mock server

Ba loại mock thường bị gọi chung là “mock API”:

| Thành phần bị thay thế | Ví dụ | Client thật có chạy? |
|---|---|---:|
| HTTP client bean | Mock `InventoryHttpClient` | Không |
| Service phụ thuộc vào client | Mock `ReservationService` | Có thể không đi đến client |
| HTTP server bên ngoài | Pact mock server/WireMock/SCC stub | Có, nếu client thật được gọi |

Trong consumer contract test, thông thường muốn **giữ client thật và thay provider HTTP endpoint bằng mock server**. Khi đó, serialization, headers, URL construction, HTTP status handling và deserialization của client được thực thi.

Nếu test thay chính client bằng mock, nó chỉ kiểm tra caller phản ứng với giá trị giả.

## 8. Xác minh mock server có nhận request hay không

Một tín hiệu trực tiếp là request journal hoặc interaction verification.

Với WireMock:

```java
verify(
    1,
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

Nếu assertion nghiệp vụ PASS nhưng WireMock báo không có request, cần điều tra vì test có thể đã dùng fake, cache hoặc sai base URL.

Với Pact, test runner quản lý mock server và interactions. Hãy kiểm tra Pact test report/log và xác nhận interaction được thực thi theo lifecycle của extension. Đừng chỉ nhìn thấy file Pact được tạo rồi kết luận request đã đi qua client; việc tạo artifact cần được gắn với test execution thực tế.

Một test nên assert cả kết quả nghiệp vụ **và** những dấu hiệu cho thấy response HTTP được tiêu thụ. Không phải lúc nào cũng cần assert request journal riêng nếu Pact runner đã xác minh interaction, nhưng cần biết runner đang kiểm tra điều gì và test method có thực thi client.

## 9. Client gọi sai host/port: mock server chờ nhưng không có request

Một nguyên nhân thường gặp là Pact/WireMock khởi động ở cổng động, nhưng ứng dụng vẫn dùng URL cấu hình mặc định như `http://inventory-service:8080`.

Ví dụ sai:

```java
InventoryHttpClient client =
    new InventoryHttpClient(
        RestClient.builder()
            .baseUrl("http://localhost:8080")
            .build()
    );

// Pact mock server lại đang chạy ở một cổng khác.
```

Client có thể gọi nhầm service local, fail connection hoặc nhận response từ một server khác. Mock server Pact không thấy request.

Trong test, phải inject URL do mock server cung cấp:

```java
String providerBaseUrl = mockServer.getUrl();

RestClient restClient = RestClient.builder()
    .baseUrl(providerBaseUrl)
    .build();

InventoryHttpClient client =
    new InventoryHttpClient(restClient);
```

Không hardcode port Pact/WireMock. Dùng URL/cổng do test server runtime cấp và đảm bảo HTTP client đang dùng đúng giá trị đó.

### 9.1. Kiểm tra cấu hình URL ở đúng thời điểm

Nếu Spring tạo singleton client bean lúc application context khởi động, thay property sau khi context đã được tạo có thể không cập nhật base URL trong bean. Cần đảm bảo property có sẵn trước khi bean được khởi tạo, hoặc dùng test configuration/factory tạo client sau khi mock server sẵn sàng.

Log base URL có thể hữu ích nhưng cần redaction nếu URL chứa userinfo/query token. Thông thường base URL chỉ nên chứa scheme/host/port/path, không chứa credentials.

## 10. Test chỉ kiểm tra DTO mà không kiểm tra HTTP client

Ví dụ:

```java
@Test
void mapsReservation() {
    ReservationResponse response =
        new ReservationResponse(
            "res-test-801",
            "RESERVED"
        );

    assertThat(response.status()).isEqualTo("RESERVED");
}
```

Đây chỉ là test cho object/DTO. Nó không gọi client, không serialize request và không parse response.

Một dạng khác:

```java
@Test
void parsesResponse() throws Exception {
    ReservationResponse response =
        objectMapper.readValue(
            """
            {
              "reservationId": "res-test-801",
              "status": "RESERVED"
            }
            """,
            ReservationResponse.class
        );

    assertThat(response.reservationId())
        .isEqualTo("res-test-801");
}
```

Test này kiểm tra Jackson mapping độc lập. Có giá trị riêng, nhưng không chứng minh HTTP client gọi endpoint hoặc cấu hình message converter đúng.

Để có consumer HTTP evidence, response phải đi qua HTTP client thật từ mock server.

## 11. Reactive client: Mono/Flux chưa subscribe thì chưa có request

Với Spring WebFlux/WebClient, nhiều API trả về `Mono` hoặc `Flux`. Reactive stream thường lazy: tạo publisher không có nghĩa request đã được gửi.

Ví dụ dễ gây hiểu nhầm:

```java
@Test
void fetchesReservation() {
    Mono<ReservationResponse> result =
        inventoryClient.getReservation("res-test-801");

    assertThat(result).isNotNull();
}
```

Test PASS vì publisher object được tạo, nhưng không có subscription nên HTTP request có thể chưa chạy.

Cần subscribe và chờ kết quả theo cách phù hợp với test:

```java
@Test
void fetchesReservationFromProviderMock() {
    ReservationResponse result =
        inventoryClient.getReservation("res-test-801")
            .block(Duration.ofSeconds(3));

    assertThat(result).isNotNull();
    assertThat(result.reservationId())
        .isEqualTo("res-test-801");
}
```

Trong production reactive code, không nên tùy tiện gọi `block()`; ví dụ trên là test đồng bộ hóa có timeout để chờ publisher hoàn thành. Có thể dùng Reactor Test `StepVerifier`:

```java
StepVerifier.create(
        inventoryClient.getReservation("res-test-801")
    )
    .assertNext(response ->
        assertThat(response.reservationId())
            .isEqualTo("res-test-801")
    )
    .verifyComplete();
```

`StepVerifier` subscribe vào publisher và chờ terminal signal. Đây là khác biệt quan trọng so với chỉ assert publisher không null.

### 11.1. Không dùng sleep để chờ reactive request

`Thread.sleep` không chứng minh request đã hoàn tất; nó chỉ trì hoãn test và có thể tạo race condition. Dùng `block(Duration)` trong test đồng bộ hoặc `StepVerifier` để kiểm soát subscription, completion và timeout.

## 12. Async execution: test kết thúc trước khi client hoàn tất

Một số client trả `CompletableFuture`, dùng `@Async` hoặc gửi request qua executor. Test có thể gọi method nhưng không chờ future:

```java
@Test
void createsReservationAsync() {
    CompletableFuture<ReservationResponse> future =
        inventoryClient.reserveAsync(testRequest());

    assertThat(future).isNotNull();
}
```

Future có thể chưa hoàn tất; test kết thúc và Pact extension dọn mock server trước khi request tới nơi.

Nên chờ kết quả:

```java
@Test
void createsReservationAsync() throws Exception {
    ReservationResponse response =
        inventoryClient.reserveAsync(testRequest())
            .get(3, TimeUnit.SECONDS);

    assertThat(response.status()).isEqualTo("RESERVED");
}
```

Nếu test dùng callback/listener, cần đồng bộ với callback completion bằng latch/future hoặc test utility phù hợp. Không dùng một sleep cố định làm bằng chứng request đã chạy.

Với Spring event listener hoặc message-driven consumer, cũng cần đợi asynchronous processing hoàn tất trước khi assert side effect.

## 13. Fallback, cache và circuit breaker có thể che mất HTTP call

Consumer có thể dùng resilience mechanisms:

- Cache trả kết quả trước đó.
- Circuit breaker mở và gọi fallback.
- Retry template quyết định không gửi request.
- Local adapter trả stale value.
- Feature flag chọn implementation khác.
- Service discovery route đến một endpoint khác.
- Offline mode dùng local fixture.

Một test có thể PASS vì nhận được response từ fallback/cached result. Nếu mục tiêu là xác minh HTTP client, hãy thiết kế fixture để chắc chắn network path được sử dụng:

1. Dùng ID mới chưa có trong cache.
2. Disable cache trong test hoặc kiểm tra cache miss.
3. Đặt circuit breaker ở trạng thái cho phép call.
4. Tắt fallback chỉ trong scenario cần kiểm tra outbound call, hoặc assert fallback path riêng.
5. Kiểm tra request journal/mock interaction.
6. Assert response có giá trị duy nhất chỉ mock server cung cấp.

Không vô hiệu hóa resilience toàn bộ trong mọi test. Hãy tách test cho outbound call bình thường và test cho fallback/circuit breaker.

## 14. Response không được sử dụng dù request đã gửi

Có trường hợp client đã gửi request, nhưng ứng dụng bỏ qua response:

- Method gọi client rồi bỏ return value.
- Exception bị catch và nuốt.
- Reactive chain không map response vào kết quả.
- Retry/fallback thay thế kết quả gốc.
- Test chỉ assert HTTP request count mà không assert kết quả nghiệp vụ.

Ví dụ:

```java
void reserve(ReservationRequest request) {
    inventoryClient.reserve(request);
    // Response bị bỏ qua.
}
```

Nếu consumer phụ thuộc reservation ID hoặc status, test cần xác minh những field đó đi đến kết quả nghiệp vụ:

```java
ReservationResult result =
    reservationService.reserve(testRequest());

assertThat(result.reservationId())
    .isEqualTo("res-test-801");
assertThat(result.status())
    .isEqualTo("RESERVED");
```

Một request đúng nhưng response bị bỏ qua có thể vẫn là bug. Contract test nên bảo vệ hành vi client thực sự cần, không chỉ chứng minh có network traffic.

## 15. Spring Cloud Contract Stub Runner: stub chạy nhưng consumer client chưa chắc đã gọi

Stub Runner tải artifact và khởi chạy stubs cho consumer tests. Việc Runner khởi động thành công chỉ chứng minh artifact được resolve và server được tạo. Nó không tự gọi HTTP client.

Ví dụ:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void loadsReservation() {
        ReservationResponse response =
            inventoryClient.getReservation("res-test-801");

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
    }
}
```

Ví dụ giả định test context cấu hình base URL của client đến port do Stub Runner cấp. Chỉ thêm annotation `@AutoConfigureStubRunner` mà không inject port/service discovery vào client có thể khiến client gọi host mặc định.

Cần kiểm tra:

- Artifact coordinates/version đã resolve.
- Stub Runner báo port/service mapping nào.
- HTTP client dùng đúng host/port.
- Test gọi client bean thật.
- Response từ stub ảnh hưởng kết quả assertion.
- Không mock chính bean client trong cùng test.

### 15.1. Stub Runner không phải provider verification

Stub Runner phục vụ consumer tests. Provider verification là một test flow riêng chạy trên provider implementation. Consumer test xanh với Stub Runner không chứng minh provider đang chạy đáp ứng contract.

## 16. Pact mock server không tự gọi ứng dụng

Pact mock server chờ request. Pact DSL mô tả interaction; JUnit extension quản lý server; nhưng **test vẫn phải gọi code consumer**.

Một dấu hiệu sai:

```java
@Test
@PactTestFor(pactMethod = "reserveStock")
void contractExists() {
    assertThat(true).isTrue();
}
```

Nếu test method không có HTTP client call, không có request nào được gửi. Tùy extension và version, verification của interaction có thể khiến test fail khi interaction không được thực hiện; dù vậy, không nên dựa vào đó thay cho việc đọc test report và xác minh test path. Một method Pact được khai báo trong class không phải bằng chứng consumer client đã chạy.

Hãy gọi service/use case thực sự mà production sử dụng, rồi kiểm tra kết quả response được ứng dụng tiêu thụ.

## 17. Đảm bảo test dùng đúng bean được production wiring

Một test có thể tự khởi tạo client thủ công và pass, nhưng Spring application wiring production lại dùng bean khác. Điều này đặc biệt quan trọng nếu có:

- Nhiều HTTP clients cho nhiều provider.
- Qualifier khác nhau.
- RestClient/WebClient builders có interceptor riêng.
- OAuth token relay.
- Correlation ID propagation.
- Custom timeout/retry configuration.
- Jackson/ObjectMapper custom modules.
- Base URL được inject theo profile.

Có hai mức kiểm tra:

**Client boundary test:** tạo đúng client class với base URL mock server, kiểm tra serialization và HTTP interaction.

**Spring wiring integration test:** khởi động application context, lấy bean production được inject vào service và cấu hình endpoint mock trước khi bean được tạo.

Nếu chỉ test constructor với RestClient tự tạo, bạn đã kiểm tra class client nhưng chưa chắc kiểm tra cấu hình bean mà ứng dụng thực sự sử dụng. Ghi rõ phạm vi trong tên test/report.

## 18. Ví dụ Spring Boot test với WireMock và client thật

Với WireMock, có thể khởi động server và cấu hình URL cho application context. Ví dụ dưới đây minh họa cách làm với WireMock JUnit Jupiter; API cụ thể phụ thuộc phiên bản extension:

```java
@SpringBootTest
@AutoConfigureWireMock(port = 0)
class InventoryClientWiringTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void callsConfiguredInventoryEndpoint() {
        stubFor(
            get(urlEqualTo("/api/reservations/res-test-801"))
                .willReturn(
                    okJson("""
                        {
                          "reservationId": "res-test-801",
                          "status": "RESERVED"
                        }
                        """)
                )
        );

        ReservationResponse response =
            inventoryClient.getReservation("res-test-801");

        assertThat(response.status()).isEqualTo("RESERVED");

        verify(
            getRequestedFor(
                urlEqualTo("/api/reservations/res-test-801")
            )
        );
    }
}
```

Trong cấu hình này, cần bảo đảm property URL mà `InventoryHttpClient` dùng được gắn với cổng WireMock động. Một số extension có property injection tự động; nếu không, dùng dynamic property registration hoặc test configuration phù hợp.

Đừng giả định annotation tự thay tất cả outbound URL trong ứng dụng. Kiểm tra đúng property key và bean construction.

## 19. Test slice có thể loại bỏ outbound client

`@WebMvcTest` thường dựng controller và MVC components được chọn. Nếu controller gọi service mà service gọi Inventory client, test slice có thể mock service/client để tập trung vào controller.

Điều đó hợp lý cho MVC test nhưng không thể được tính là consumer HTTP client test.

Ví dụ phân tầng:

| Test type | Dùng mock gì? | Có cần HTTP client thật? |
|---|---|---:|
| Controller MVC slice | Service mock | Không |
| Service unit test | Inventory client mock | Không |
| Inventory client contract test | Provider HTTP mock server | Có |
| Full service integration test | Provider stub hoặc test environment | Có, nếu mục tiêu outbound |
| Provider verification | Không mock provider boundary | Chạy provider thật |

Không cố ép một test slice làm tất cả. Tách test theo trách nhiệm giúp report không gây hiểu lầm.

## 20. Contract artifact được tạo nhưng không chứng minh client call

Trong Pact workflow, một file Pact JSON có thể tồn tại từ lần chạy trước hoặc được giữ trong build output. Việc thấy file đó không chứng minh test hiện tại đã gửi request.

Kiểm tra:

- File được tạo trong test run hiện tại hay lấy từ cache?
- Consumer version có khớp commit đang build?
- Test report ghi đúng Pact test method đã chạy?
- Mock server có nhận interaction?
- Test method có gọi client/service thật?
- Artifact publish có chạy dù test bị skip không?

Không publish Pact mới chỉ vì file JSON cũ còn nằm trong workspace. Build nên tạo output ở thư mục sạch/được quản lý và gắn metadata với commit.

Với SCC, stub JAR cũng có thể được package từ contract source dù consumer test không chạy. Stub artifact tồn tại không phải evidence client test đã thực thi.

## 21. CI xanh nhưng test không chạy: kiểm tra discovery và filters

Một số tình huống build xanh giả:

- Test class không khớp naming convention của Surefire/Gradle test discovery.
- Test nằm nhầm source set hoặc thư mục.
- JUnit 4/JUnit 5 engine dependency không phù hợp.
- Test bị `@Disabled` hoặc condition không thỏa.
- Profile CI loại test tag cần chạy.
- Maven Surefire/Failsafe exclude package/class.
- Gradle task chỉ chạy unit tests, không chạy contract test task.
- Release job dùng skip-tests flag.
- Pipeline không fail khi expected test count bằng 0.

Báo cáo cần xác nhận test method thực sự được execute, không chỉ compile. Nếu test bị skip, phải phân biệt skip có chủ đích với skip ngoài ý muốn.

### 21.1. Kiểm tra test report, không chỉ exit code

Exit code 0 có thể có nghĩa “không có test nào được chọn”. Kiểm tra report:

- Test suite/class có xuất hiện không?
- Số tests discovered/executed có đúng không?
- Test method contract có trạng thái PASS hay SKIPPED?
- Có lỗi assumption/condition khiến test bỏ qua?
- Có report cũ bị đọc nhầm từ build trước không?
- CI artifact/report thuộc đúng commit không?

Đừng dùng một con số tổng unit tests để kết luận consumer contract tests đã chạy.

## 22. Test có thể gọi nhầm endpoint hoặc client

Một service có thể có nhiều client:

```java
class ReservationService {
    private final InventoryHttpClient inventoryClient;
    private final WarehouseAdminClient adminClient;
}
```

Test có thể mock `inventoryClient` nhưng vô tình gọi `adminClient`; hoặc cấu hình base URL cho client khác. Tên class/field không đủ chứng minh đường đi.

Cách truy vết:

1. Xác định use case test đang gọi.
2. Theo dõi dependency được inject vào use case.
3. Kiểm tra bean qualifier/profile/condition.
4. Tìm base URL property của đúng client.
5. Xác nhận request xuất hiện trên mock server tương ứng.
6. Assert response field duy nhất của interaction đó được dùng.

Nếu nhiều provider mock server chạy song song, dùng cổng động và endpoint riêng; tránh shared static URL khiến test gọi nhầm server.

## 23. Request được gửi nhưng matcher không đúng

Khi client thật chạy, test có thể fail vì request không match Pact/WireMock interaction:

- Sai HTTP method.
- Path có prefix/version khác.
- Query parameter thiếu hoặc encode khác.
- Header Content-Type/Accept khác.
- Body field là string thay vì number.
- Null field bị bỏ khỏi JSON.
- Header correlation được thêm.
- Trailing slash hoặc URL encoding khác.

Đây là tín hiệu tốt: client đã thực thi và mock server quan sát được request, nhưng request chưa đáp ứng contract. Đừng sửa matcher thành quá rộng ngay lập tức. Xác định khác biệt có phải behavior được chấp nhận hay breaking change.

Ví dụ `quantity`:

```json
{"quantity": 2}
```

khác:

```json
{"quantity": "2"}
```

Consumer client có thể serialize DTO sai kiểu; contract nên bắt lỗi nếu provider yêu cầu number.

## 24. Response đã về nhưng deserialize/mapping sai

Một request có thể match, server trả response, nhưng client vẫn không xử lý đúng:

- DTO field name không khớp JSON.
- Jackson naming strategy khác.
- Enum không biết giá trị mới.
- Response body empty nhưng code luôn parse JSON.
- Status 204 đi qua decoder yêu cầu body.
- Error response bị parse như success DTO.
- Content-Type sai khiến converter không chọn được.
- Numeric/date/time format không đúng.
- Exception bị catch và thay bằng default response.

Consumer contract test cần assert kết quả mà client thực sự trả về, hoặc exception/domain error tương ứng. Chỉ assert request count chưa đủ.

## 25. Không dùng fallback để làm test “xanh” một cách vô thức

Ví dụ client có fallback:

```java
public ReservationResponse reserve(ReservationRequest request) {
    try {
        return httpClient.reserve(request);
    } catch (RuntimeException ex) {
        return ReservationResponse.pending();
    }
}
```

Nếu mock server không nhận request hoặc HTTP client fail, fallback vẫn trả object hợp lệ và test có thể PASS nếu assertion quá lỏng. Để phát hiện:

- Assert trạng thái/ID mà chỉ response contract có.
- Assert không xảy ra fallback trong scenario happy path.
- Xác minh mock server đã nhận request.
- Có test riêng cho fallback khi provider unavailable.
- Log/metric fallback được kiểm tra trong test nếu là behavior quan trọng.

Không xóa fallback khỏi production chỉ để làm contract test pass. Hãy phân biệt scenario bình thường và scenario resilience.

## 26. Cache có thể khiến request không được gửi

Nếu client có cache, lần đầu test chạy có thể gọi mock server, lần sau trả cached value mà không phát request. Khi đó, một test request verification có thể fail hoặc bị che nếu không assert network interaction.

Dùng identifier mới cho mỗi test hoặc reset cache. Nếu cache behavior là mục tiêu, viết test riêng:

- Cache miss → request được gửi.
- Cache hit → request không được gửi.
- Cache expiration → request được gửi lại.
- Error response có/không được cache theo policy.

Consumer contract test cho outbound API nên chủ động đảm bảo cache miss khi muốn xác minh HTTP interaction.

## 27. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cao | Bước kiểm tra đầu tiên |
|---|---|---|
| Test PASS, Pact mock server không có interaction | Client chưa gọi hoặc test path bị mock | Tìm mock/bean replacement và đọc test method |
| Test PASS, WireMock request journal rỗng | Sai host/port hoặc fallback/cache | Kiểm tra base URL runtime |
| Pact file tồn tại nhưng test method không chạy | Artifact cũ hoặc test chỉ khai báo DSL | Đối chiếu timestamp/build report/commit |
| Test chỉ PASS khi dùng Mockito | Client bị thay bằng mock | Tách unit test và contract test |
| WebClient test kết thúc tức thì | Publisher chưa subscribe | Dùng StepVerifier hoặc await completion |
| Future chưa hoàn tất | Không chờ async request | Await future/callback |
| Request đến sai port | Dynamic port chưa inject | Kiểm tra property trước bean initialization |
| Request match nhưng assertion kết quả sai | Response mapping/fallback | Kiểm tra DTO, converter, exception handling |
| Test xanh với provider URL thật nhưng không có mock request | Test gọi nhầm endpoint | Kiểm tra service discovery/base URL |
| CI xanh nhưng local chạy test khác | Filter/source set/engine khác | So sánh test reports và task config |
| Consumer test PASS nhưng provider fail | Consumer expectation chưa được provider đáp ứng | Chạy provider verification và phân loại mismatch |
| Stub Runner start PASS nhưng test không gọi | Runner chỉ khởi động server | Gọi client và xác minh response |
| Test flaky theo thứ tự | Shared cache/async cleanup | Cô lập state và chờ request hoàn tất |

## 28. Quy trình điều tra có thứ tự

Khi nhận bug report “consumer test xanh nhưng client thật không được thực thi”, hãy làm theo trình tự:

### Bước 1 — Xác nhận test có chạy

Đọc test report của đúng build/commit. Xác định class và method đã execute, không phải skipped/ignored.

### Bước 2 — Xác nhận test có dùng contract harness

Kiểm tra Pact extension/mock server hoặc Stub Runner/WireMock đã được khởi tạo đúng và interaction được chọn.

### Bước 3 — Tìm bean bị mock

Tìm `@Mock`, `@MockBean`, `@MockitoBean`, `@Primary` test configuration và constructor fake. Xác định client bean nào thực sự được inject.

### Bước 4 — Theo dõi call graph

Từ test method, đi qua use case/service đến HTTP client method. Đảm bảo không có stubbed service hoặc branch khiến đường gọi bị bỏ qua.

### Bước 5 — Xác minh endpoint

Đọc base URL runtime, dynamic port, service discovery và profile. Đảm bảo client gọi đúng mock server.

### Bước 6 — Chờ asynchronous execution

Nếu client trả Mono/Flux/Future hoặc dùng @Async, xác nhận test subscribe/await completion trước khi mock server dừng.

### Bước 7 — Xác minh request thực

Dùng Pact interaction result hoặc WireMock request journal. Kiểm tra method/path/headers/body.

### Bước 8 — Xác minh response được sử dụng

Assert domain result/error có nguồn từ response contract. Kiểm tra fallback/cache không che đường gọi.

### Bước 9 — Xác minh artifact và CI

Đối chiếu Pact/stub artifact với test run hiện tại, version và commit. Không dùng artifact cũ làm bằng chứng mới.

### Bước 10 — Báo cáo đúng phạm vi

Tách consumer test, provider verification và broker/deployment compatibility. Không gộp chúng thành một nhãn PASS chung.

## 29. Thiết kế test suite để tránh lặp lại lỗi

Tách test theo ranh giới:

| Test | Dependency | Mục tiêu | Điều không nên kết luận |
|---|---|---|---|
| ReservationService unit test | InventoryHttpClient mock | Logic mapping/fallback | HTTP client hoạt động |
| InventoryHttpClient contract test | Pact mock server | Request/response qua client thật | Provider thật tương thích |
| Spring wiring test | Pact/WireMock server | Bean production được cấu hình đúng | Provider thật hoặc broker thật |
| Provider verification | Provider implementation | Provider đáp ứng contract | Consumer deployed tương thích mọi môi trường |
| Broker integration test | Kafka/RabbitMQ thật | Messaging transport semantics | Tất cả consumer HTTP contracts đã đạt |
| Deployment compatibility check | Broker/version metadata | Version được phép triển khai theo policy | Runtime chắc chắn không có lỗi |

Một tên test nên thể hiện boundary, ví dụ `InventoryHttpClientPactTest` thay vì `InventoryContractTest` nếu class chỉ kiểm tra client. Report cũng nên dùng đúng thuật ngữ.

## 30. Ví dụ consumer test hoàn chỉnh ở ranh giới HTTP client

Ví dụ sau kết hợp client thật, Pact mock server và assertion kết quả:

```java
public record ReservationRequest(
    String orderId,
    String sku,
    int quantity
) {}

public record ReservationResponse(
    String reservationId,
    String status
) {}

public class InventoryHttpClient {

    private final RestClient restClient;

    public InventoryHttpClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ReservationResponse reserve(
            ReservationRequest request) {
        return restClient.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Test sử dụng Pact mock server:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "InventoryService")
class InventoryHttpClientPactTest {

    @Pact(consumer = "OrderService")
    RequestResponsePact createReservation(
            PactDslWithProvider builder) {
        return builder
            .uponReceiving("a valid reservation request")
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

    @Test
    @PactTestFor(pactMethod = "createReservation")
    void sendsHttpRequestAndUsesResponse(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
        assertThat(response.status())
            .isEqualTo("RESERVED");
    }
}
```

Ví dụ cần điều chỉnh imports/API theo Pact JVM và Spring Framework version. Trong dự án thực, có thể inject chính bean client từ Spring context thay vì tạo client thủ công; khi đó phải bảo đảm base URL của bean được cấu hình bằng Pact mock server trước khi context tạo bean.

Tiêu chí quan trọng:

- Test method gọi `client.reserve`.
- Client là implementation thật, không phải Mockito mock.
- Base URL trỏ đến Pact mock server.
- Pact interaction được gắn với test method.
- Request có body/header theo contract.
- Response được deserialize.
- Assertion xác nhận response đã được sử dụng.

## 31. Consumer test với SCC Stub Runner

Nếu provider phát hành stub JAR qua Spring Cloud Contract, consumer có thể dùng Stub Runner. Ví dụ:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientStubRunnerTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void usesInventoryClientAgainstVersionedStub() {
        ReservationResponse response =
            inventoryClient.reserve(
                new ReservationRequest(
                    "ord-test-801",
                    "SKU-TEST-801",
                    2
                )
            );

        assertThat(response.status()).isEqualTo("RESERVED");
    }
}
```

Test này chỉ đúng khi cấu hình base URL của `InventoryHttpClient` trỏ đến port do Stub Runner cung cấp. Annotation tự resolve/start stub không đảm bảo client bean biết endpoint đó.

Nếu test mock `InventoryHttpClient` bằng `@MockitoBean`, Stub Runner có thể vẫn khởi động và test vẫn xanh, nhưng HTTP client không được gọi. Kiểm tra wiring trước khi kết luận.

## 32. Kiểm tra async và cleanup của mock server

Một số lỗi chỉ xuất hiện khi test kết thúc:

- Client chạy trong executor sau khi test method return.
- Pact extension dừng server trước khi request được gửi.
- WireMock bị reset trước khi request hoàn tất.
- Test dùng event listener nhưng không chờ handler.
- Future exception bị bỏ qua.
- Reactor chain được tạo nhưng không subscribe.

Cần đồng bộ vòng đời:

1. Khởi động mock server.
2. Tạo/inject client dùng endpoint server.
3. Gọi use case/client.
4. Chờ response/completion có timeout.
5. Assert kết quả và interaction.
6. Để test framework cleanup server sau khi mọi request hoàn tất.

Không dùng static server chung giữa test classes nếu không có reset/serialization phù hợp; request journal hoặc scenario state có thể rò giữa các tests.

## 33. Những điều không nên làm khi sửa test xanh giả

- Không xóa assertion request vì nó đang fail.
- Không thay HTTP client thật bằng mock để tránh network mismatch.
- Không đổi Pact matcher thành regex quá rộng chỉ để interaction match.
- Không dùng provider production endpoint để “làm cho test có request”.
- Không thêm sleep cố định thay cho await/subscription.
- Không publish Pact/stub artifact cũ như thể vừa được test.
- Không tắt test discovery/filters hoặc đánh dấu test ignored.
- Không gọi test binder/stub runner là broker integration test.
- Không báo provider verification PASS khi consumer chỉ gọi mock server.
- Không sửa contract để phản ánh một fake response không phải API đã được consumer/provider thống nhất.

Mục tiêu là khôi phục đường thực thi thật của consumer, sau đó phân loại mismatch đúng nơi phát sinh.

## 34. Bài thực hành: tìm nguyên nhân consumer test xanh nhưng client không chạy

Giả sử Order Service có test:

```java
@SpringBootTest
class ReservationContractTest {

    @MockitoBean
    InventoryHttpClient inventoryClient;

    @Test
    void createsReservation() {
        when(inventoryClient.reserve(any()))
            .thenReturn(
                new ReservationResponse(
                    "res-test-801",
                    "RESERVED"
                )
            );

        ReservationResult result =
            reservationService().reserve(testRequest());

        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

Test PASS nhưng Pact mock server không nhận request.

Điều tra:

1. Test report xác nhận `createsReservation` thực sự chạy.
2. `@MockitoBean` thay client bean thật bằng mock.
3. `ReservationService` nhận response từ Mockito.
4. Không có HTTP request nào được tạo.
5. Pact interaction chưa được thực thi.
6. Tách test này thành unit test service, giữ mock.
7. Tạo test mới cho `InventoryHttpClient`, bỏ mock client và cấu hình Pact mock server URL.
8. Gọi client thật với request tổng hợp.
9. Assert response fields và Pact interaction.
10. Nếu cần xác minh Spring wiring, thêm test context riêng với client bean thật và dynamic mock URL.

### 34.1. Các biến thể để tự kiểm tra

**Biến thể A — WebClient:** method trả Mono nhưng test chỉ assert publisher khác null. Sửa bằng StepVerifier và verify interaction.

**Biến thể B — Sai port:** Pact server dùng dynamic port nhưng client vẫn trỏ localhost:8080. Sửa property/base URL trước khi bean khởi tạo.

**Biến thể C — Fallback:** circuit breaker mở và trả pending result. Tạo test happy path bảo đảm request đến mock server, đồng thời giữ test riêng cho fallback.

**Biến thể D — Stub Runner:** runner start thành công nhưng client bị mock. Bỏ mock ở client contract test và xác minh request tới stub.

**Biến thể E — Test discovery:** class không được runner phát hiện. Sửa source set/filter/engine và kiểm tra report.

### 34.2. Tiêu chí đạt

- Xác định được test method thực sự chạy.
- Chỉ ra bean nào bị mock/fake.
- Chứng minh client thật được gọi.
- Chứng minh request đến đúng mock server.
- Response được deserialize và dùng trong kết quả nghiệp vụ.
- Phân biệt consumer evidence với provider verification.
- CI report chỉ ghi PASS cho đúng test đã thực thi.

## 35. Checklist trước khi kết luận consumer contract test PASS

- [ ] Test class/method được test runner phát hiện và thực thi.
- [ ] Test không bị disabled/skipped/excluded ngoài chủ đích.
- [ ] Pact interaction được gắn với test method đang chạy.
- [ ] Test method gọi use case/client thật cần bảo vệ.
- [ ] HTTP client bean không bị thay bằng Mockito mock.
- [ ] Không có fake service phía trên làm bỏ qua outbound client.
- [ ] Spring profile/test configuration không chọn adapter ngoài ý muốn.
- [ ] Base URL dùng đúng dynamic host/port của Pact mock server hoặc Stub Runner.
- [ ] Client bean được khởi tạo sau khi mock endpoint đã sẵn sàng.
- [ ] Reactive publisher đã subscribe và hoàn tất.
- [ ] Future/callback/async operation được await với timeout.
- [ ] Cache/fallback/circuit breaker không che happy-path request.
- [ ] Mock server nhận đúng method/path/query/headers/body.
- [ ] Response được deserialize qua client thực.
- [ ] Assertion kiểm tra field/status/error mà consumer sử dụng.
- [ ] Mock server cleanup diễn ra sau khi request hoàn tất.
- [ ] Test report thuộc đúng commit và run hiện tại.
- [ ] Pact/stub artifact không lấy nhầm từ build cũ.
- [ ] Consumer test được báo cáo riêng với provider verification.
- [ ] Không suy ra broker/deployment compatibility từ mock server PASS.

## 36. Kết luận

Consumer test xanh nhưng client thật không được thực thi thường xuất phát từ việc test chỉ kiểm tra DSL/fixture, mock nhầm HTTP client, dùng sai Spring test context, gọi nhầm endpoint hoặc không chờ asynchronous request. Kết quả xanh trong những trường hợp đó chỉ chứng minh test double và assertion nội bộ hoạt động; nó không chứng minh consumer tạo request HTTP đúng.

Cách khắc phục là truy vết từ test method đến use case và HTTP client, giữ implementation client thật, cấu hình đúng Pact mock server/Stub Runner endpoint, chờ reactive/async execution, xác minh request đã tới mock server và kiểm tra response được sử dụng trong nghiệp vụ. Unit test có mock vẫn hữu ích, nhưng cần được đặt đúng tên và không dùng làm consumer contract evidence.

**Consumer contract test PASS** khi code consumer thực sự gửi interaction đến contract mock/stub và xử lý response theo expectation. **Provider verification PASS** chỉ khi provider implementation được chạy và đáp ứng contract. **Broker/deployment compatibility PASS** là một quyết định khác dựa trên version và evidence tương ứng. Giữ ba kết luận riêng biệt giúp CI xanh có ý nghĩa và ngăn một test giả lập che mất lỗi tích hợp thật.
