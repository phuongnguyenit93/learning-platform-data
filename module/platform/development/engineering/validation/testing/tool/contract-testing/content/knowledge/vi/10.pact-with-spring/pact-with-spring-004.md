# Phạm vi hỗ trợ WebFlux và WebTestClient theo phiên bản

Trong dự án **Java/Spring** dùng Pact, cụm từ “hỗ trợ WebFlux” dễ dẫn đến một kết luận quá rộng: vì ứng dụng dùng `WebFlux` và viết được test bằng `WebTestClient`, người ta tưởng Pact sẽ tự động xác minh mọi interaction trên WebTestClient. Thực tế, cần phân biệt **mô hình lập trình reactive của Spring**, **công cụ thử HTTP trong Spring**, **Pact consumer test** và **Pact provider verification**. Chúng có thể phối hợp nhưng không phải cùng một API hay cùng một phạm vi bảo đảm.

Ví dụ, `order-service` viết controller trả `Mono<OrderDto>`. Provider verification có thể khởi động **HTTP server thật** của Spring Boot trên cổng động và cho Pact JVM gửi request HTTP vào đó. Không nhất thiết cần một `WebTestClient` đặc biệt ở phía Pact: Pact chỉ cần một HTTP target mà provider đang phục vụ. Ngược lại, `WebTestClient.bindToApplicationContext(...)` có thể kiểm tra controller in-memory rất tốt nhưng **không mặc nhiên tạo ra hoặc chạy Pact provider verification**.

Phạm vi của bài này là xác định con đường kiểm thử phù hợp, nhận biết giới hạn theo **phiên bản Spring Boot/Spring Framework, Pact JVM, Pact Specification và các tích hợp test đang dùng**, đồng thời tổ chức bằng chứng tương thích khi công bố pact lên **Pact Broker** và tích hợp với CI/CD. Không nên tự nhận một bảng hỗ trợ phiên bản là “chính thức” khi chưa đối chiếu release notes và dependency thực tế của dự án.

## 1. Năm thành phần thường bị gọi chung là “WebFlux testing”

| Thành phần | Vai trò thực tế | Không nên hiểu thành |
|---|---|---|
| **Spring WebFlux** | Framework web reactive, gồm annotated controller, functional routes và nền tảng xử lý request/response | Một thư viện contract testing |
| **WebClient** | HTTP client reactive được ứng dụng sử dụng để gọi dịch vụ khác | Pact mock server hoặc công cụ verification |
| **WebTestClient** | Test HTTP client của Spring, có thể gắn với server thật hoặc web handler trong memory | Pact provider verifier tự động |
| **Pact JVM consumer** | Khai báo interaction, chạy consumer với Pact mock server và sinh Pact JSON | Bằng chứng provider thật đã phù hợp |
| **Pact JVM provider** | Đọc pact và xác minh các interaction với provider target | Một WebTestClient assertion hoặc test business logic tổng quát |

Cùng một dịch vụ có thể là **consumer** khi gọi API của service khác bằng `WebClient`, và là **provider** khi phục vụ endpoint bằng WebFlux. Hai vai trò này dẫn đến hai chiến lược Pact khác nhau.

```mermaid
flowchart TB
  subgraph Consumer["Pact consumer test"]
    S["Logic ứng dụng"] --> WC["WebClient thật"]
    WC --> PM["Pact mock server"]
    PM --> PJ["Pact JSON"]
  end
  PJ --> PB["Pact Broker"]
  subgraph Provider["Pact provider verification"]
    PV["Pact JVM verifier"] --> HT["HttpTestTarget"]
    HT --> RS["Spring Boot HTTP server thật"]
    RS --> WF["WebFlux handler / controller"]
  end
  PB --> PV
  WT["WebTestClient"] -->|"Test Spring riêng<br/>in-memory hoặc HTTP"| WF
```

Mũi tên từ `WebTestClient` minh họa **một loại test bổ sung của Spring**, không phải cầu nối bắt buộc từ Pact tới WebFlux. Chỉ khi một tích hợp Pact cụ thể công bố và cung cấp adapter tương ứng theo phiên bản đang dùng, mới có thể xem xét cách chạy khác với HTTP target.

## 2. Thế nào là “hỗ trợ WebFlux” đối với Pact?

Có ít nhất bốn cấp độ cần tách riêng:

1. **Provider WebFlux có thể nhận request HTTP:** khi Spring Boot khởi động server đúng và endpoint thực sự phục vụ HTTP, verifier có thể kiểm tra status, header và body theo hợp đồng HTTP. Cơ chế này tương đối độc lập với việc controller dùng `Mono`, `Flux` hay return type đồng bộ.
2. **Consumer WebClient có thể gọi Pact mock server:** một client reactive thực nhận URL mock server, gửi HTTP và giải tuần tự response. Pact so khớp request, còn test assertion kiểm tra kết quả từ consumer code.
3. **Pact có adapter trực tiếp cho WebTestClient hoặc một test slice WebFlux:** đây là **khả năng tích hợp chuyên biệt**, không được suy ra chỉ vì tên lớp tồn tại trong Spring. Cần xem đúng module/thư viện và tài liệu phiên bản.
4. **Các đặc tính reactive sâu hơn được kiểm chứng:** backpressure, cancellation, race, retry theo scheduler, event stream không kết thúc, WebSocket hoặc Reactor Context không tự được bảo đảm bởi một Pact HTTP interaction thông thường.

Hai cấp độ đầu có thể thiết kế bằng **HTTP boundary thông thường**, miễn bộ thư viện provider/consumer hỗ trợ kiểu Pact interaction đang dùng. Hai cấp độ sau đòi xác minh riêng cho phiên bản hoặc dùng các loại test khác.

**Ý chính:** *WebFlux có thể là implementation của provider được Pact gọi qua HTTP, trong khi WebTestClient chỉ là một công cụ test tùy chọn.* “Pact làm việc với API WebFlux” không đồng nghĩa “Pact có tích hợp native với mọi chế độ WebTestClient”.

## 3. WebTestClient có ba cách bind thường gặp

`WebTestClient` là công cụ Spring hữu ích cho API reactive vì có cú pháp kiểm tra request/response rõ ràng, nhưng **chế độ bind quyết định ranh giới đang được kiểm tra**.

| Chế độ | Cách dùng ý tưởng | Phạm vi và hạn chế |
|---|---|---|
| **Bind vào controller/router** | `WebTestClient.bindToController(controller)` hoặc cách bind route phù hợp | Test web handler/controller trực tiếp, không mở socket HTTP thật |
| **Bind vào ApplicationContext** | `WebTestClient.bindToApplicationContext(context)` | Xử lý qua WebFlux handler trong context, không nhất thiết đi qua server networking thật |
| **Bind vào server đang chạy** | `WebTestClient.bindToServer().baseUrl(url)` | Gửi HTTP qua network stack tới URL chỉ định |

Ví dụ unit/slice test của một WebFlux controller:

```java
WebTestClient client = WebTestClient
    .bindToController(new OrderController(fakeOrderService))
    .build();

client.get()
    .uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("PAID");
```

Đây là kiểm thử Spring WebFlux có giá trị: nó kiểm tra controller khi dùng `fakeOrderService`. Nhưng không có Pact artifact, provider state của Pact hay việc đọc contract từ Broker. Nếu controller này không cùng với những security filter/codec thật đang chạy ở production, phạm vi cũng khác với provider verification trên server thật.

Ví dụ gọi **server thật**:

```java
WebTestClient client = WebTestClient.bindToServer()
    .baseUrl("http://localhost:" + port)
    .build();

client.get().uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk();
```

Đoạn này chỉ gọi một endpoint HTTP. Nó chưa đọc pact, chưa chạy matcher Pact, chưa cập nhật verification result. Nếu muốn cả kiểm thử Spring riêng lẫn Pact provider verification, cần **hai bộ kiểm thử hoặc một tích hợp có chứng cứ hỗ trợ**.

### 3.1. WebTestClient không thay WebClient của ứng dụng

Giả sử production có `OrderApiClient` dùng `WebClient` với custom Jackson codecs và authentication filter. Một test chỉ gọi `WebTestClient.bindToServer()` tới Pact mock server có thể kiểm tra một request thủ công, nhưng chưa chắc kiểm tra:

- Logic dựng URL của `OrderApiClient`.
- Filter thêm header `Authorization`, tenant hoặc tracing.
- JSON serialization của DTO thực.
- Cách xử lý response 4xx/5xx và giải tuần tự vào class thực.
- Reactive chain mà consumer ứng dụng thực sự trả về.

Để tạo **consumer Pact** có giá trị, hãy gọi client ứng dụng dùng `WebClient` thật; Pact mock server chỉ thay provider. `WebTestClient` vẫn thích hợp cho test của API WebFlux **phía server** hoặc test giao thức độc lập.

## 4. Consumer Pact với WebClient: chạy chuỗi reactive thật

Giả sử `checkout-service` dùng `order-service` qua API:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Response mà consumer cần:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

Một client reactive tối giản:

```java
final class OrderApiClient {
    private final WebClient webClient;

    OrderApiClient(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<OrderView> getOrder(String id) {
        return webClient.get()
            .uri("/v1/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }
}
```

`OrderView` là DTO do ứng dụng định nghĩa, ví dụ một Java record có trường `orderId`, `status` và `totalCents`. `Mono<OrderView>` là **publisher lười thực thi**: tạo `Mono` thường chưa gửi HTTP request; cần có subscription để pipeline thực thi.

Một Pact interaction rút gọn bằng Pact JVM DSL:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L);

    return pact
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads a paid order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(body)
        .toPact();
}
```

Để kiểm tra mã client thực, dùng Pact mock server và **cùng cấu hình WebClient thực tế** nếu dự án có custom codec/filter. Chẳng hạn:

```java
@ExtendWith(PactConsumerTestExt.class)
class OrderApiClientPactTest {

    // Giả định bean này được nạp từ cấu hình HTTP client của ứng dụng.
    @Autowired
    WebClient configuredWebClient;

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void usesRealReactiveClient(MockServer mockServer) {
        WebClient testClient = configuredWebClient.mutate()
            .baseUrl(mockServer.getUrl())
            .build();

        OrderApiClient client = new OrderApiClient(testClient);

        StepVerifier.create(client.getOrder("ORD-42"))
            .assertNext(order -> {
                assertThat(order.orderId()).isEqualTo("ORD-42");
                assertThat(order.status()).isEqualTo("PAID");
                assertThat(order.totalCents()).isEqualTo(125000L);
            })
            .verifyComplete();
    }
}
```

**Chú thích:** hai đoạn code là mẫu cấu trúc, không ghép thành một file biên dịch độc lập. Test thật cần có method `paidOrder` trong cùng test class hoặc một fixture Pact tương ứng, test context/bean WebClient phù hợp, import từ Pact JVM và Reactor Test, cùng DTO `OrderView`. Các annotation và tên API của Pact phụ thuộc phiên bản đã khóa. Không nên autowire một bean `WebClient` nếu dự án không định nghĩa bean đó.

`StepVerifier` thực hiện subscription nên HTTP request đi tới Pact mock server và response được giải mã qua chính codec của `WebClient`. Có thể dùng `.block(Duration.ofSeconds(5))` trong **test thread** cho một ví dụ đơn giản, nhưng không dùng `.block()` trong Netty event-loop của production. Khi cần kiểm thử thời gian, timeout và retry policy, hãy bổ sung resilience test riêng thay vì coi deadline của một Pact interaction là bằng chứng SLA.

### Điều dễ khiến consumer test “xanh giả”

Nếu Pact test tự tạo:

```java
WebTestClient.bindToServer()
    .baseUrl(mockServer.getUrl())
    .build()
    .get().uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk();
```

thì test đã kích hoạt một client **khác với `OrderApiClient` sản phẩm**. Nó không chứng minh production code tạo URI, header và parse body đúng. Khi mục tiêu là consumer-driven contract, hãy kích hoạt **method được ứng dụng thực sự dùng**, rồi assert DTO/nhánh xử lý ở cuối chuỗi reactive.

## 5. Provider Pact: xác minh WebFlux bằng HTTP server thật

Với provider WebFlux, cách tích hợp tương đối độc lập với công nghệ reactive là cho Spring Boot khởi động server thực trên cổng động và đặt Pact `HttpTestTarget` trỏ vào cổng đó.

Ví dụ provider có controller:

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderDto>> getOrder(@PathVariable String id) {
        return service.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

`OrderQueryService.findById` ở đây là API ứng dụng minh họa, trả `Mono<OrderDto>`. Response vẫn là HTTP `200` hoặc `404`, JSON và header mà Pact có thể quan sát qua HTTP.

Một lớp provider verification mang cấu trúc:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        fixture.ensurePaidOrderVisible("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ở đây **Pact gửi HTTP request đến Spring Boot provider**, và Spring WebFlux tự điều phối `Mono`/reactive pipeline để trả response. Verifier đối chiếu HTTP status, header và body sau khi response hoàn thành. Nó không cần hiểu từng toán tử `map`, `flatMap` hay scheduler bên trong controller.

`OrderStateFixture` là helper test do provider định nghĩa, không phải class Pact. Import `@LocalServerPort`, API Pact JUnit 5 và tính năng chạy target HTTP phải được lựa chọn theo các dependency cụ thể của dự án.

### 5.1. Vai trò của cổng động

`@SpringBootTest(webEnvironment = RANDOM_PORT)` yêu cầu Spring Boot mở embedded HTTP server bằng cổng được cấp động. `@LocalServerPort` cho biết cổng thực tế sau khi server khởi động. Pact verifier được cấu hình:

```java
context.setTarget(new HttpTestTarget("localhost", port));
```

Điều này có ích khi chạy nhiều job CI hoặc test context song song, tránh trùng cổng `8080`. Cấu hình test không nên giả định rằng `server.port=0` nghĩa là gửi request tới port `0`: đó là yêu cầu chọn cổng **khi bind socket**, không phải địa chỉ đích.

Nếu verifier và provider ở **hai container khác nhau**, `localhost` ở container verifier có thể không phải địa chỉ provider. Khi đó cần host/service name và port mapping của môi trường; cổng động chỉ giải quyết việc lắng nghe socket, không tự cấu hình network routing.

### 5.2. Bảo đảm ứng dụng thực sự chạy WebFlux

Khi ứng dụng có cả dependency Spring MVC và WebFlux, cách Spring Boot lựa chọn web application type có thể khác ý định “ứng dụng reactive” của nhóm. Nếu Pact verification được thiết kế để chạy endpoint WebFlux trong môi trường reactive, cần kiểm tra:

- ApplicationContext thực sự khởi tạo web stack dự kiến.
- Controller hoặc functional route được đăng ký đúng.
- Codec, serializer và validation có cấu hình tương ứng.
- Spring Security WebFlux hoặc filter có được kích hoạt nếu thuộc phạm vi contract.
- Request của verifier đi qua đúng base path và scheme của API công khai.

Không nên tự thêm một cấu hình test làm server chạy bằng stack khác production mà không biết tác động đến phạm vi. Việc dùng HTTP `RANDOM_PORT` có thể xác minh hành vi API, nhưng nếu muốn bảo đảm đặc tính Reactor Netty hay cấu hình event-loop cụ thể, cần test môi trường tương ứng.

## 6. Provider state trong ứng dụng reactive: subscription và transaction

Một khó khăn riêng của reactive là thao tác chuẩn bị dữ liệu cũng có thể trả `Mono<Void>` hoặc `Flux<...>`. Nếu handler viết:

```java
@State("order ORD-42 is paid")
void prepareOrder() {
    fixture.upsertPaidOrder("ORD-42"); // Trả Mono<Void>
}
```

mà không có ai **subscribe** vào publisher, thao tác có thể chưa chạy. Pact gửi request sau đó và nhận `404` dù tác giả nghĩ rằng fixture đã được seed.

Một cách thiết kế minh họa cho handler đồng bộ của test:

```java
@State("order ORD-42 is paid")
void prepareOrder() {
    fixture.upsertPaidOrder("ORD-42")
        .block(Duration.ofSeconds(5));
}
```

**Điều kiện:** `block` trong ví dụ dành cho **test setup thread**, không chạy trên Reactor event-loop; và fixture cần bảo đảm giao dịch ghi dữ liệu đã hoàn tất trước khi handler trả về. Thư viện Pact/provider integration có thể cung cấp cách thiết lập async khác theo phiên bản, nhưng không nên đoán rằng nó chờ một `Mono` do handler trả về nếu hợp đồng API callback đang dùng không nói vậy.

Các vấn đề cần quản lý:

- Reactive transaction/R2DBC cần commit trước khi HTTP request đọc dữ liệu.
- Việc test handler và server xử lý request trên các thread/context khác nhau khiến transaction chưa commit không được chia sẻ mặc định.
- Cổng HTTP động không cô lập database, Redis, cache hay message broker.
- Nếu dùng `@Transactional` cho test mà dữ liệu setup chỉ tồn tại trong một transaction chưa commit, server có thể không nhìn thấy nó.
- Một fixture cần được chạy lại độc lập, có cleanup hoặc namespace rõ ràng khi CI chạy song song.

Provider state nên diễn tả điều kiện như `order ORD-42 is paid`, **không phải** “Mono completed” hoặc “WebFlux returns 200”. Consumer không cần biết provider dùng JPA hay R2DBC để chuẩn bị state.

## 7. Test WebTestClient và Pact verification bổ sung cho nhau ra sao?

Giả sử `OrderController` có endpoint trả `Mono<OrderDto>`. Nhóm muốn bảo đảm những việc sau:

| Điều muốn chứng minh | Lựa chọn kiểm thử phù hợp |
|---|---|
| Mapping `GET /v1/orders/{id}` và status/body theo một state | Pact provider verification qua HTTP target |
| WebFlux handler xử lý validation và exception mapping đúng | WebTestClient với slice/full context tùy mục tiêu |
| Consumer `OrderApiClient` dùng WebClient thật gửi đúng request và đọc response | Pact consumer test gọi mã client vào Pact mock server |
| Các bộ codec/deserializer Spring trong provider trả JSON đúng | Pact HTTP target; thêm test WebTestClient khi cần chi tiết |
| Logic operator `retryWhen`, `timeout` và fallback | Reactor Test/StepVerifier với virtual time hoặc test phụ trợ phù hợp |
| Cancellation/backpressure của `Flux` | Test chuyên biệt cho publisher, subscriber và streaming |
| Response dưới tải, Netty event-loop không bị block | Performance/load test hoặc kiểm tra runtime phù hợp |
| SSE/WebSocket hoặc stream không kết thúc | Test protocol/stream chuyên biệt; kiểm tra khả năng Pact/plugin trước khi khẳng định hỗ trợ |
| Provider version P đáp ứng pact của consumer version C | Provider verification + công bố kết quả và quản lý phiên bản trên Pact Broker |

Không nên coi một kết quả WebTestClient xanh là bằng chứng **contract compatibility**, trừ khi test thực sự được nối với contract nguồn và matching semantics thích hợp. Ngược lại, pact xanh không tự chứng minh tính reactive non-blocking hay khả năng chịu tải.

### Trường hợp `WebTestClient.bindToApplicationContext`

Chế độ in-memory có thể kiểm tra nhiều thành phần WebFlux mà không mở HTTP server. Nhưng nếu bạn chọn nó, **Pact provider HTTP target thông thường không tự dùng context in-memory ấy**. Đừng cấu hình `HttpTestTarget("localhost", 8080)` rồi hy vọng nó đi vào context Mock hoặc WebTestClient. Nếu muốn dùng một adapter in-memory được tài liệu Pact JVM của phiên bản nhất định xác nhận, hãy xác minh rõ cách hoạt động của adapter; nếu không, lựa chọn an toàn về ranh giới là chạy server thật trên cổng động.

## 8. Versioning: vì sao không có một câu “Pact hỗ trợ WebTestClient từ bản X” cho mọi dự án?

Một dự án Java/Spring thường kết hợp nhiều phiên bản độc lập:

1. **Spring Framework / Spring Boot:** quyết định WebFlux, `WebClient`, `WebTestClient`, test slices, annotations và cấu hình embedded server.
2. **Pact JVM:** quyết định DSL consumer, provider JUnit integration, target adapter và cách đọc/verify pact.
3. **Pact Specification:** quy tắc định dạng interaction, matching rules và các khả năng có thể được sử dụng trong artifact.
4. **Reactor / reactor-test:** ảnh hưởng cách chạy `Mono`/`Flux`, `StepVerifier` và virtual time.
5. **Java/JUnit/build dependencies:** quyết định package/API có load được không và môi trường test có tương thích không.
6. **Pact Broker / plugin nếu có:** hỗ trợ phân phối pact, lưu verification và những tính năng mở rộng đặc thù.

**Một số phiên bản có cùng số major không có nghĩa chúng tương đương.** Ví dụ, “Pact JVM 4” không mặc nhiên đồng nghĩa “Pact Specification V4”; việc có `WebTestClient` trong Spring Framework không chứng minh một adapter Pact mang cùng tên tồn tại.

### 8.1. Ma trận câu hỏi theo thế hệ Spring

| Nhóm phiên bản Spring đang dùng | Những thứ cần xác nhận | Không nên suy ra |
|---|---|---|
| **Spring Boot 2.x / Spring Framework 5.x** | WebFlux và WebTestClient theo API thế hệ đó; package của `@LocalServerPort`, Java/JUnit/Pact JVM tương thích | Code import từ Boot 3 luôn dùng nguyên xi được |
| **Spring Boot 3.x / Spring Framework 6.x** | Java runtime tương thích, chuyển dịch `javax` → `jakarta` ở các API liên quan, package test annotation, dependency Pact provider thích hợp | Nâng Boot đồng nghĩa Pact JVM tự có adapter WebTestClient |
| **Các thế hệ Spring mới hơn** | Release notes và compatibility matrix hiện hành của Spring + Pact JVM, vị trí annotation/plugin/codec đã thay đổi | Một ví dụ từ Spring/Pact thế hệ cũ luôn chạy được |

Bảng chỉ nêu **điểm phải tra cứu và xác minh**, không phải danh sách tương thích đã được chứng nhận. Ví dụ, với nhiều dự án Boot 3.x, `@LocalServerPort` thuộc `org.springframework.boot.test.web.server.LocalServerPort`, trong khi các ví dụ Boot 2.x có thể import từ `org.springframework.boot.web.server.LocalServerPort`. Khi dùng thế hệ mới hơn, hãy tra tài liệu theo **version đang khóa**, không suy từ một import cụ thể trong bài này.

### 8.2. Ma trận tính năng thực tế nên ghi nhận

Một bảng quyết định tại nhóm có thể như sau; trạng thái “chưa xác minh” là trung thực hơn việc tự điền “hỗ trợ”:

| Tính năng cần dùng | Spring version | Pact JVM consumer | Pact JVM provider | Kết luận |
|---|---|---|---|---|
| `WebClient` gọi Pact mock server bằng HTTP | Đang dùng | Chưa xác minh bằng interaction | Không áp dụng | Kiểm tra request thật + codec |
| WebFlux provider được verify qua `HttpTestTarget` | Đang dùng | Không áp dụng | Chưa xác minh trong build | Khởi động server và xác minh response thật |
| `WebTestClient.bindToController` kiểm tra WebFlux | Đang dùng | Không phải Pact consumer mặc định | Không phải Pact verifier mặc định | Dùng làm Spring test riêng |
| Adapter Pact-native cho WebTestClient/in-memory | Đang dùng | Chưa xác minh | Chưa xác minh | Chỉ sử dụng khi có API/tài liệu đúng phiên bản |
| SSE, WebSocket hoặc streaming nâng cao | Đang dùng | Phụ thuộc interaction/plugin | Phụ thuộc target/transport | Đánh giá riêng, không suy từ HTTP JSON |
| Sinh/công bố Pact Specification mong muốn | Không áp dụng | Kiểm tra artifact đã sinh | Kiểm tra parser/matcher | Hai bên phải hiểu cùng semantic |

Cách điền bảng là xác định **artifact version thực** của consumer và provider, cấu hình dependency và test representative interaction; sau đó ghi rõ phạm vi pass/fail. Đừng dùng nhãn chung “WebFlux supported” cho mọi chức năng reactive.

### 8.3. Ví dụ dependency mang tính cấu trúc

Không nên copy một tọa độ dependency từ bài học rồi mặc định khớp mọi dự án. Với Gradle, ý tưởng phân loại là:

```kotlin
dependencies {
    // Consumer module:
    // implementation("org.springframework:spring-webflux:<spring-version>")
    // testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")

    // Provider module:
    // implementation("org.springframework.boot:spring-boot-starter-webflux")
    // testImplementation("au.com.dius.pact.provider:junit5:<pact-version>")

    // Nếu dùng StepVerifier:
    // testImplementation("io.projectreactor:reactor-test:<reactor-version>")
}
```

Đây là **sơ đồ phụ thuộc** với placeholder, không phải đoạn build chạy nguyên xi. Trong ứng dụng Boot, dependency management/BOM thường quản lý nhiều phiên bản Spring/Reactor, còn Pact JVM cần được chọn theo tài liệu và runtime phù hợp. Không nên ép các thư viện này về cùng một số version hoặc vô tình đưa thư viện test vào runtime ứng dụng.

Các phụ thuộc bổ sung cho Pact provider JUnit integration, cấu hình Broker hoặc Spring test adapter có thể cần được khai báo tùy kiểu integration đã chọn. Nếu báo `ClassNotFoundException` trước khi một interaction chạy, đó có thể là lỗi dependency/test runtime, không phải WebFlux không hỗ trợ Pact.

## 9. Phương pháp xác minh giới hạn theo phiên bản mà không đoán

Trước khi dùng cách tích hợp mới, thực hiện **một thử nghiệm tương thích nhỏ có kiểm soát** theo các bước thiết kế sau:

1. **Chốt version:** ghi Spring Boot/Framework, Pact JVM consumer/provider, Java, JUnit, Reactor, Pact Specification trong artifact và Broker/plugin khi có.
2. **Chọn interaction đơn giản:** `GET /v1/orders/ORD-42`, response `200`, field `status = PAID`, `totalCents` là integer.
3. **Consumer test với WebClient thật:** đổi base URL sang Pact mock server; subscribe publisher; assert DTO đã decode.
4. **Sinh và xem pact artifact:** kiểm tra interaction và matcher có được ghi đúng ý định.
5. **Provider test với RANDOM_PORT:** khởi động WebFlux provider thật; `@LocalServerPort` cung cấp cổng cho `HttpTestTarget`.
6. **Chuẩn bị provider state:** dữ liệu được commit trước HTTP request và không phụ thuộc test khác.
7. **Chạy cả ca dương và ca âm:** thay đổi có chủ đích `status = PENDING` hoặc `totalCents` thành string trong môi trường kiểm thử để biết verifier thật sự bắt sai.
8. **Ghi rõ kết quả và giới hạn:** HTTP JSON được xác minh; streaming/backpressure hoặc adapter in-memory không được tự đánh dấu hỗ trợ nếu chưa kiểm chứng.
9. **Công bố đúng version:** nếu dùng Broker, kết quả phải gắn với provider build được thử; thông tin deployment cần đầy đủ để áp dụng cổng tương thích.

Với một adapter WebTestClient-specific, nếu tài liệu phiên bản không chỉ ra rõ target adapter và cách nối Pact matching engine, **không nên tự gọi một WebTestClient test là Pact provider verification**. Dùng HTTP target trên server thật là lựa chọn khác, có phạm vi đã được mô tả rõ.

### Dấu hiệu một kiểm thử “xanh giả”

- Provider test tự gọi `WebTestClient` với JSON mẫu do test viết, nhưng **không hề đọc pact của consumer**.
- Provider Pact test chạy nhưng không có interaction nào được chọn từ Broker.
- Consumer Pact test tạo request thủ công bằng WebTestClient, bỏ qua WebClient production và các codec ứng dụng.
- Fixture reactive trả `Mono` mà test setup không subscribe/chờ hoàn thành.
- Verifier gọi nhầm `localhost:8080` của service cũ, thay vì instance WebFlux vừa khởi động.
- Test dùng `@WebFluxTest` slice rồi tuyên bố đã kiểm tra cả HTTP transport và security production.
- CI xác minh một pact nhưng gắn kết quả với **provider version khác**.

Các lỗi trên liên quan đến ranh giới kiểm thử và quản lý phiên bản, không thể giải quyết bằng cách đổi `Mono` thành `Flux` hoặc thêm một annotation bất kỳ.

## 10. WebFlux response streaming: giới hạn của một HTTP contract thông thường

Các endpoint reactive không phải lúc nào cũng trả một JSON response hữu hạn.

### 10.1. Response JSON hữu hạn

Ví dụ:

```java
@GetMapping("/v1/orders/{id}")
Mono<OrderDto> getOrder(@PathVariable String id) {
    return service.findById(id);
}
```

Sau khi publisher hoàn thành và server trả HTTP response, Pact có thể đối chiếu status/header/body theo matcher của interaction HTTP. Điều này kiểm tra **kết quả quan sát được**, không kiểm tra publisher phát bao nhiêu tín hiệu `onNext` nội bộ, đã chạy trên scheduler nào hoặc có blocking call ẩn hay không.

### 10.2. Mảng JSON trả từ Flux hữu hạn

Một `Flux<OrderDto>` được framework encode thành JSON array hữu hạn có thể là một response body HTTP bình thường. Pact có thể kiểm tra cấu trúc array theo những matcher mà **Pact JVM/specification hiện dùng** hỗ trợ. Các câu hỏi cần đặt ra:

- Response hoàn thành khi nào, hay stream không bao giờ kết thúc?
- Matcher cho từng phần tử và số lượng phần tử có được cả hai phía hỗ trợ không?
- Consumer có chấp nhận danh sách rỗng không?
- Serializer có tạo nội dung và media type đúng pact không?

Đừng coi `Flux` là bất khả thi với Pact; cũng đừng mặc định mọi đặc tính reactive được Pact bảo vệ chỉ vì nội dung cuối cùng là JSON.

### 10.3. SSE, NDJSON, WebSocket và stream dài hạn

Endpoint `text/event-stream` có thể giữ kết nối mở và phát nhiều sự kiện. Một HTTP verifier thiết kế để nhận response hữu hạn trước khi so body có thể không phù hợp để kiểm tra một stream không kết thúc. Tương tự, WebSocket có handshake và các frame hai chiều; một Pact HTTP interaction bình thường không đủ để chứng minh toàn bộ giao thức.

Với những trường hợp này:

- Kiểm tra **khả năng interaction/transport/plugin** ở Pact Specification và thư viện đang dùng trước khi khẳng định có hỗ trợ.
- Dùng `WebTestClient` hoặc client protocol chuyên biệt để kiểm tra một chuỗi sự kiện, headers, hủy subscription và lỗi stream.
- Dùng `StepVerifier` cho operator và publisher semantics tại cấp unit/integration.
- Dùng test lỗi mạng/hiệu năng cho backpressure, connection close, reconnect hoặc tải cao.

Nếu có một giải pháp Pact plugin cho transport cụ thể, cần khóa cả version plugin và xác minh consumer/provider cùng dùng được. Không nên biến một SSE test thành response JSON tĩnh mà vẫn gọi đó là bằng chứng stream được xác minh toàn diện.

## 11. Reactive context, codec và xử lý lỗi HTTP

Một consumer WebClient thường cần header auth, correlation ID và codec đặc biệt. Một provider WebFlux có thể áp dụng `WebFilter`, Spring Security, exception handler và content negotiation. Hợp đồng có thể quan sát một phần hành vi đó qua request/response.

| Thay đổi | Pact consumer với WebClient thật | Pact provider HTTP target | Test bổ sung |
|---|---|---|---|
| `WebClient` bỏ header `Accept` | Có thể fail nếu pact yêu cầu | Không áp dụng phía consumer | Unit test builder/filter nếu cần |
| Response `orderId` từ string thành number | DTO có thể decode lỗi | Mismatch type matcher | Codec/serialization test |
| WebFlux handler trả `404` thay `200` | Mock response không đại diện provider thật | Mismatch status | WebTestClient cho nhánh error |
| `WebFilter` làm mất header | Client test có thể ghi nhận request khác | Response HTTP target có thể lộ hậu quả | Security/filter integration |
| Reactive timeout/retry bị cấu hình sai | Một interaction đơn không kiểm chứng toàn bộ policy | Thường ngoài phạm vi pact | StepVerifier virtual time / fault injection |
| Reactor Context mất trace ID giữa các async boundaries | Chỉ nhận biết nếu header/body contract phụ thuộc | Chỉ nhận biết nếu hậu quả HTTP có thể thấy | Reactor context propagation test |
| Blocking operation trên event loop | Contract có thể vẫn xanh | Contract có thể vẫn xanh | BlockHound/test tải/profiling nếu phù hợp |
| SSE stream ngừng sớm | Không đủ với pact HTTP thường | Không đủ để kiểm tra toàn chuỗi | Streaming protocol test |

Cần đánh giá đúng cái gì là **cam kết giao diện** và cái gì là **tính chất triển khai/reactive**. Pact Broker lưu kết quả tương thích của các interaction được verify, không lưu bằng chứng rằng app hoàn toàn non-blocking.

## 12. Xử lý sự cố: lỗi do version hay lỗi do cách test?

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| `@LocalServerPort` import lỗi | Import thuộc thế hệ Spring Boot khác | Xem package đúng phiên bản Boot đang dùng |
| `WebTestClient` không có trong test classpath | Thiếu module Spring WebFlux/test hoặc dependency management sai | Kiểm tra Spring test dependencies, không đổ cho Pact |
| `@WebFluxTest` chạy nhưng Pact `HttpTestTarget` báo connection refused | In-memory web slice không mở HTTP socket | Dùng `RANDOM_PORT` cho HTTP target hoặc adapter được hỗ trợ thực sự |
| Consumer test không gửi request đến mock server | Publisher `Mono` chưa subscribe | Dùng `StepVerifier` hoặc subscribe/chờ trong test |
| Provider test trả `404` dù fixture gọi save | Reactive fixture chưa được thực thi/commit, hoặc DB khác | Hoàn tất setup, cô lập state và kiểm tra DB target |
| Provider test trả `401` | Security filter yêu cầu header/token | Xem pact request và cấu hình test security |
| Provider verifier chưa hiểu interaction | Pact Specification/matching rule/plugin chưa tương thích | Kiểm tra artifact metadata và provider verifier version |
| Chạy máy dev pass, CI fail | Java/Spring/Pact/plugin/version/network khác | Khóa dependency và so sánh cấu hình CI |
| Response `Flux` không kết thúc và test treo | Stream dài hạn không phù hợp cách verify body hữu hạn | Chọn test streaming chuyên biệt |
| Stub test pass nhưng provider chưa được verify | Chỉ chạy consumer stub, thiếu provider verification | Bổ sung job xác minh provider |
| Broker có pact nhưng không có verification phù hợp | Sai selector, chưa chạy/publish hoặc sai version | Kiểm tra nguồn pact, số interaction và phiên bản kết quả |

Các lỗi cần được phân loại: **dependency/runtime**, **cách bind WebTestClient**, **HTTP target**, **reactive subscription**, **provider state**, **matching rule** hay **CI versioning**. Tránh “sửa” bằng cách nới matcher hoặc bỏ authentication nếu chúng đang bảo vệ hành vi tích hợp thật.

## 13. Liên hệ với Spring Cloud Contract

Trong cùng hệ sinh thái Java/Spring, **Spring Cloud Contract** có thể dùng contract DSL, sinh kiểm thử provider và stub để consumer dùng. Nó không tự sử dụng Pact JSON, `@PactBroker` hay `HttpTestTarget`. Nếu dự án dùng WebFlux, cần xem **test mode và phiên bản SCC** có hỗ trợ cách xác minh provider dự kiến hay không.

Một luồng điển hình:

```text
SCC contract DSL (có version)
    -> generated provider tests
    -> build provider đã được kiểm chứng
    -> sinh và phát hành stub artifact
    -> consumer chạy client thật với stub
```

Đối với reactive consumer, **WebClient production** vẫn nên được kiểm tra với stub hoặc Pact mock server, thay vì chỉ hỏi stub trả gì bằng một HTTP client khác. Đối với reactive provider, generated tests phải chạy theo chế độ phù hợp với WebFlux và phiên bản SCC đã chọn. Không nên suy ra một tính năng `WebTestClient` của Spring làm cho tất cả test mode của SCC hay Pact tương đương nhau.

Phân biệt nguồn hợp đồng:

- **Pact:** pact được sinh từ consumer test, công bố Broker, provider verification đọc pact.
- **Spring Cloud Contract:** DSL là nguồn hợp đồng theo quy trình đã chọn; công cụ sinh provider tests và stub.
- **WebTestClient:** công cụ thực hiện assertion trong test Spring; bản thân nó không quyết định contract nào là nguồn sự thật.

## 14. Bài tập phân loại theo tình huống

Một nhóm phát triển `inventory-service` bằng WebFlux và muốn kết nối với `checkout-service` dùng WebClient. Họ có bốn yêu cầu:

1. Consumer phải gọi `GET /v1/inventory/SKU-9` và đọc `availableQuantity` là integer.
2. Provider phải trả `404` cho SKU không tồn tại.
3. Reactive stream cảnh báo thay đổi tồn kho phải phát theo thứ tự và có thể hủy subscription.
4. Khi CI chạy đồng thời, không được đụng cổng hoặc ảnh hưởng cùng dữ liệu fixture.

Thiết kế đề xuất:

**Yêu cầu 1:** Viết Pact consumer test gọi **`InventoryClient` thật** trên Pact mock server. Dùng DTO/codec production, subscribe bằng StepVerifier và kiểm tra giá trị trả về. Pact chỉ mô tả những request/response consumer sử dụng.

**Yêu cầu 2:** Viết Pact provider verification khởi động **WebFlux HTTP server** với `RANDOM_PORT`, lấy `@LocalServerPort` và cấu hình Pact `HttpTestTarget`. Dùng provider state “SKU-404 does not exist” để dữ liệu vắng mặt thật sự. Provider verifier đối chiếu response `404` cùng cấu trúc lỗi đã thỏa thuận.

**Yêu cầu 3:** Dùng WebTestClient/protocol test hoặc Reactor Test riêng để kiểm tra trình tự sự kiện, completion/cancellation và backpressure theo phạm vi. Nếu định dùng Pact plugin cho streaming, trước tiên phải chứng minh khả năng hỗ trợ của phiên bản và transport. Không kết luận từ Pact HTTP JSON test của yêu cầu 1–2.

**Yêu cầu 4:** Cổng động giúp mỗi server có cổng riêng; fixture test vẫn phải cô lập database/cache/message broker, có transaction hoàn chỉnh và cleanup an toàn.

Hãy tự kiểm tra khả năng trả lời: `WebTestClient.bindToController(...)` có thể thay bài Pact provider HTTP target trong yêu cầu 2 không? Nếu không có adapter được hỗ trợ và không chạy Pact matching, câu trả lời là **không**, dù nó vẫn hữu ích cho các assertion Spring WebFlux khác.

## 15. Checklist chọn cách chạy theo phiên bản

Trước khi ghi “Pact hỗ trợ WebFlux/WebTestClient” trong tài liệu kỹ thuật của dự án, hãy xác minh:

- [ ] Xác định rõ đang nói **Pact consumer**, **Pact provider**, hay **Spring WebTestClient test**.
- [ ] Ghi phiên bản Java, Spring Boot/Framework, Pact JVM consumer/provider, Reactor/JUnit và Pact Specification của artifact.
- [ ] Nếu dùng Pact consumer, gọi **WebClient hoặc adapter HTTP production thật**, không tự viết request độc lập trong test.
- [ ] Reactive publisher trong consumer test được subscribe và kết quả deserialization được assert.
- [ ] Nếu dùng Pact provider, HTTP target phải trỏ đến đúng WebFlux server đang chạy trong test.
- [ ] Với `RANDOM_PORT`, sử dụng cổng thực của `@LocalServerPort`; không hard-code `8080`.
- [ ] Phân biệt `WebTestClient.bindToController`, `bindToApplicationContext` và `bindToServer` theo ranh giới test.
- [ ] Không tuyên bố adapter Pact-native cho WebTestClient nếu chưa xác minh API cụ thể của thư viện đang khóa.
- [ ] Kiểm tra application type, WebFlux routes, codec và security/filter thực sự dùng trong server test.
- [ ] Provider state reactive hoàn tất subscription/transaction trước khi Pact gửi request HTTP.
- [ ] Không dùng kết quả contract HTTP JSON để khẳng định backpressure, cancellation hoặc SSE/WebSocket đã được kiểm thử.
- [ ] Kiểm tra một interaction âm tính để bảo đảm matcher/provider verifier thực sự bắt sai lệch.
- [ ] Tách Pact JSON, Spring Cloud Contract DSL và stub artifact; không đồng nhất test mode của hai công cụ.
- [ ] Pact và verification result được công bố kèm **đúng version**; CI xét các phiên bản liên quan trước deploy.

**Kết luận:** WebFlux là cách xây dựng API/reactive client; WebTestClient là công cụ kiểm thử của Spring; Pact là cơ chế mô tả và xác minh kỳ vọng tích hợp. Với provider WebFlux, Pact JVM có thể được tổ chức để xác minh **HTTP server thật** thông qua `HttpTestTarget` và cổng động. Với consumer reactive, Pact có thể kiểm tra **WebClient ứng dụng thật** khi client gọi mock server và publisher được thực thi. Những tích hợp in-memory/WebTestClient-specific, streaming và hành vi Reactor nâng cao **phải được đối chiếu theo phiên bản thư viện và phạm vi test** chứ không được suy ra từ chữ “WebFlux supported”. Khi các ranh giới này rõ ràng, Pact Broker và CI/CD mới có thể dùng kết quả verification như bằng chứng tương thích đáng tin giữa các phiên bản dịch vụ.

