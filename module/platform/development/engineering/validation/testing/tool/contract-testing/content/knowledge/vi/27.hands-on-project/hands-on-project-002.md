# Viết Pact consumer test từ mã client thật

Một consumer test có giá trị khi nó chạy **mã HTTP client mà ứng dụng thực sự sử dụng**. Nếu test chỉ mock InventoryClient, tự dựng một response object hoặc gọi thẳng Pact mock server bằng request viết riêng trong test, nó không kiểm tra được adapter production có tạo đúng method, path, query, header, body và cách đọc response hay không.

Pact consumer test giải quyết vấn đề này bằng cách tạo một mock provider theo interaction đã khai báo, sau đó để mã client thật gửi request qua HTTP tới mock server đó. Pact ghi lại request/response thành một hợp đồng có thể được provider xác minh ở bước sau.

Bài thuộc chương **Thực hành tổng hợp**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập sử dụng một InventoryClient thật của ứng dụng order-service, kiểm tra cách client gọi inventory-service, xử lý response và tạo Pact artifact để chia sẻ qua Pact Broker.

## 1. Mục tiêu của bài thực hành

Sau bài này, bạn có thể:

- Xác định boundary giữa consumer và provider trong mã ứng dụng.
- Tách HTTP adapter thật khỏi cấu hình base URL để có thể trỏ tới Pact mock server.
- Khai báo một Pact interaction mô tả đúng request consumer cần và response consumer dựa vào.
- Chạy mã client thật với Pact JUnit 5 extension.
- Dùng matchers để mô tả kiểu/định dạng của dữ liệu biến động.
- Kiểm tra request và response qua HTTP, không mock chính adapter cần kiểm chứng.
- Phân biệt consumer test với provider verification.
- Tạo, version hóa và publish Pact từ CI lên Pact Broker.

Ví dụ xuyên suốt là order-service cần đọc tồn kho từ inventory-service trước khi quyết định có thể tiếp tục xử lý đơn hàng.

## 2. Sơ đồ luồng kiểm thử

```mermaid
flowchart LR
    A[Real consumer client] -->|HTTP request| B[Pact mock server]
    B -->|Contract response| A
    A --> C[Consumer assertions]
    B --> D[Record interaction]
    D --> E[Pact file]
    E --> F[Pact Broker]
    F --> G[Provider verification]
```

Trong test:

1. Pact JUnit extension đọc interaction do consumer khai báo.
2. Extension khởi động mock server trên port được cấp cho test.
3. Test tạo HTTP client thật, đặt base URL tới mock server.
4. Client chạy đúng code production để gửi request.
5. Mock server kiểm tra request có khớp interaction không.
6. Mock server trả response đã định nghĩa trong Pact.
7. Test kiểm tra kết quả mà consumer nhận được.
8. Pact file được tạo để provider có thể xác minh sau.

Mock server là provider giả lập trong consumer test. Nó không khởi động provider production và không chứng minh implementation của provider tuân thủ contract.

## 3. Chọn đúng boundary cần kiểm thử

Giả sử order-service có các lớp:

```text
order-service
  OrderController
      |
  OrderApplicationService
      |
  InventoryClient
      |
  HTTP client
      |
  inventory-service
```

Nếu mục tiêu là kiểm tra giao tiếp HTTP với inventory, boundary cần chạy là InventoryClient và HTTP client mà nó sử dụng.

Có thể kiểm tra thêm OrderApplicationService để xác nhận nghiệp vụ consumer xử lý kết quả tồn kho. Tuy nhiên, không nên mock InventoryClient trong chính bài test đang muốn kiểm tra request HTTP của nó.

| Thành phần | Trong Pact consumer test này |
|---|---|
| InventoryClient | Chạy code thật |
| HTTP serialization/deserialization | Chạy thật |
| Pact mock server | Server giả lập theo contract |
| OrderApplicationService | Có thể đưa vào nếu muốn kiểm tra nghiệp vụ consumer |
| inventory-service production | Không khởi động trong consumer test |
| Database của provider | Không cần cho consumer test |

Một test có thể tập trung vào adapter HTTP trước, sau đó có test khác gọi service nghiệp vụ của consumer thông qua adapter đó.

## 4. Xác định interaction consumer thực sự cần

Trước khi viết Pact, đọc code consumer và xác định request/response mà nó phụ thuộc.

Ví dụ, khi kiểm tra tồn kho, consumer chỉ cần:

- Gọi GET /api/stock/{sku}.
- Gửi Accept: application/json.
- Đọc sku và availableQuantity.
- Biết response 404 có nghĩa SKU không tồn tại.

Consumer không nhất thiết cần mô tả mọi field mà provider trả. Nếu provider có thêm warehouseName, lastUpdatedAt hoặc metadata nội bộ mà consumer không dùng, không nên bắt consumer contract phải khóa chặt các field đó.

Một contract tốt thể hiện **nhu cầu của consumer tại boundary**, đủ chặt để bảo vệ request/response mà consumer dựa vào nhưng không ràng buộc những chi tiết không cần thiết.

## 5. Chuẩn bị dependency Pact JUnit 5

Với Gradle, dependency consumer test thường gồm Pact JUnit 5 extension và DSL phù hợp với cách viết contract đang chọn. Ví dụ:

```kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:4.6.17")
    testImplementation("au.com.dius.pact.consumer:java8:4.6.17")
}
```

Dùng cùng một version Pact JVM cho các module Pact liên quan. Nếu dự án dùng dependency management/BOM hoặc version khác đã được chuẩn hóa, hãy giữ các artifact tương thích với nhau.

Với Maven, có thể khai báo các dependency test tương ứng:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>java8</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
```

Các ví dụ dùng Pact JVM 4.6.x và JUnit 5. Khi nâng version, đối chiếu API annotation, DSL và test engine theo phiên bản thực tế. Dự án Spring Boot cũng cần có dependency HTTP client/JSON mapper mà mã production sử dụng.

## 6. Viết HTTP client thật của consumer

Giả sử consumer sử dụng Spring Framework RestClient (có trong Spring Framework 6.1 trở lên). DTO response:

```java
public record Stock(
    String sku,
    int availableQuantity
) {}
```

HTTP adapter:

```java
public final class InventoryClient {

    private final RestClient http;

    public InventoryClient(RestClient http) {
        this.http = http;
    }

    public Stock getStock(String sku) {
        return http.get()
            .uri("/api/stock/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(Stock.class);
    }
}
```

Đây là code production mà consumer test cần thực thi. Nó quyết định method là GET, path được tạo từ SKU, header Accept được gửi và response body được deserialize thành Stock.

Nếu adapter tạo sai path, quên header hoặc deserialize sai kiểu, Pact consumer test có thể phát hiện vấn đề.

Trong Spring Boot, cấu hình production có thể tạo adapter từ RestClient.Builder và property base URL:

```java
@Configuration
public class InventoryClientConfiguration {

    @Bean
    InventoryClient inventoryClient(
        RestClient.Builder builder,
        InventoryProperties properties
    ) {
        RestClient http = builder
            .baseUrl(properties.baseUrl())
            .build();

        return new InventoryClient(http);
    }
}
```

InventoryProperties là cấu hình do dự án định nghĩa. Production profile trỏ tới địa chỉ inventory thực tế; test sẽ tạo cùng InventoryClient nhưng truyền base URL của Pact mock server.

Nếu dự án dùng Spring Boot cũ hơn Spring Framework 6.1, có thể giữ cùng cấu trúc adapter nhưng dùng RestTemplate hoặc WebClient. Mục tiêu không phụ thuộc vào một HTTP library cụ thể: test phải gọi đúng implementation client được ứng dụng dùng.

## 7. Khai báo Pact interaction

Pact interaction có ba phần chính:

1. Provider state mô tả điều kiện phía provider cần chuẩn bị khi xác minh.
2. Request mô tả consumer sẽ gửi.
3. Response mô tả consumer mong nhận.

Ví dụ interaction:

```text
Consumer: order-service
Provider: inventory-service

Given: SKU-42 exists with available quantity
Upon receiving: a request for stock of SKU-42
Request:
  GET /api/stock/SKU-42
  Accept: application/json
Response:
  200 OK
  Content-Type: application/json
  {
    "sku": "SKU-42",
    "availableQuantity": 5
  }
```

Trong consumer test, Pact mock server dùng phần request/response để kiểm tra client. Provider state được lưu cùng interaction để provider verifier biết trạng thái nào phải chuẩn bị khi chạy trên provider thật.

## 8. Viết Pact bằng Java DSL

Ví dụ JUnit 5 consumer test:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.Pact;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "order-service",
        provider = "inventory-service"
    )
    RequestResponsePact stockIsAvailable(
        PactDslWithProvider builder
    ) {
        return builder
            .given("SKU-42 exists with available stock")
            .uponReceiving("a request for stock of SKU-42")
            .path("/api/stock/SKU-42")
            .method("GET")
            .headers(Map.of(
                "Accept", "application/json"
            ))
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .integerType("availableQuantity", 5)
            )
            .toPact();
    }

    @Test
    @PactTestFor(
        providerName = "inventory-service",
        pactMethod = "stockIsAvailable"
    )
    void getStock_usesTheRealHttpClient(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        InventoryClient client = new InventoryClient(http);

        Stock stock = client.getStock("SKU-42");

        assertThat(stock.sku()).isEqualTo("SKU-42");
        assertThat(stock.availableQuantity()).isEqualTo(5);
    }
}
```

Các import, annotation và DSL minh họa cho Pact JVM JUnit 5. Điều chỉnh theo phiên bản Pact JVM đã pin nếu API package hoặc overload có thay đổi.

Điểm quan trọng trong ví dụ:

- @ExtendWith(PactConsumerTestExt.class) kích hoạt extension cho consumer test.
- @Pact định nghĩa interaction và tên consumer/provider.
- @PactTestFor chọn interaction dùng cho test method.
- MockServer là mock server mà extension khởi chạy.
- RestClient được cấu hình bằng URL do mock server cung cấp.
- InventoryClient là adapter production, không phải mock.
- Assertions kiểm tra dữ liệu mà client thực sự nhận được.

## 9. Vì sao test phải dùng mã client thật?

Giả sử thay vì gọi InventoryClient, test viết:

```java
Stock stock = new Stock("SKU-42", 5);
```

Assertion trên object này luôn có thể PASS mà không có request HTTP nào được gửi. Nó không kiểm tra method, path, headers, serialization hay response mapping.

Một biến thể khác là mock adapter:

```java
when(inventoryClient.getStock("SKU-42"))
    .thenReturn(new Stock("SKU-42", 5));
```

Đây có thể là unit test hợp lệ cho service nghiệp vụ, nhưng không phải Pact consumer test của HTTP client.

Trong Pact consumer test:

- Không mock InventoryClient.
- Không mock RestClient hoặc HTTP transport ở tầng cần kiểm chứng.
- Không tạo response object thay cho response HTTP.
- Không gọi provider production.
- Để Pact mock server là HTTP boundary giả lập, rồi gọi adapter thật qua network loopback.

Pact mock server là một test double có contract matching. Việc dùng mock server là mục tiêu của Pact; điều cần tránh là mock chính code consumer đang muốn kiểm tra.

## 10. Matcher giúp contract đủ linh hoạt

Trong ví dụ, response dùng:

```java
new PactDslJsonBody()
    .stringType("sku", "SKU-42")
    .integerType("availableQuantity", 5)
```

stringType biểu thị field phải là string; integerType biểu thị field phải là số nguyên. Các giá trị đi kèm là ví dụ được mock server trả về.

Nếu dùng giá trị literal không có matcher, Pact có thể yêu cầu equality chính xác. Điều đó phù hợp với field cố định, nhưng quá chặt với UUID, timestamp, số lượng biến động hoặc dữ liệu sinh tự động.

| Dữ liệu | Contract nên kiểm tra |
|---|---|
| sku | Có thể kiểm tra string hoặc pattern SKU |
| availableQuantity | Integer, không nhất thiết luôn bằng 5 nếu consumer chỉ cần kiểu số |
| requestId | UUID format nếu consumer phụ thuộc định dạng |
| createdAt | Date-time format nếu consumer parse timestamp |
| status | Giá trị enum mà consumer thực sự xử lý |

Không nới mọi field thành bất kỳ giá trị nào. Matcher phải phản ánh điều consumer cần. Nếu business logic phụ thuộc quantity không âm, cần có constraint/matcher phù hợp hoặc test nghiệp vụ bổ sung.

## 11. Khớp request method, path và query

Pact kiểm tra request mà client thật gửi có khớp interaction hay không.

Với request:

```text
GET /api/stock/SKU-42?warehouse=HN
Accept: application/json
```

Contract có thể mô tả path và query rõ ràng. Nếu client vô tình gửi /api/stocks/SKU-42, sai số nhiều ít của path sẽ khiến interaction không khớp.

Khi path có giá trị động, có thể dùng path matcher thay vì khóa một ID cụ thể, nếu DSL/version hỗ trợ và consumer thật sự gọi nhiều giá trị. Ví dụ về ý tưởng:

```text
Path pattern: /api/stock/[A-Z0-9-]+
Example path: /api/stock/SKU-42
```

Không mở rộng matcher path hơn nhu cầu. Một pattern quá rộng có thể khiến client gọi nhầm endpoint vẫn được chấp nhận.

Query parameter cũng cần mô tả đúng tên, giá trị và semantics. Nếu consumer cần truyền warehouse, hãy để client production tạo query parameter đó và Pact xác nhận nó được gửi. Đừng tự dựng request trong test chỉ để thỏa interaction.

## 12. Kiểm tra request body bằng Pact

Với POST reservation, mã client thật có thể là:

```java
public Reservation reserve(String sku, int quantity) {
    ReservationRequest request =
        new ReservationRequest(sku, quantity);

    return http.post()
        .uri("/api/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .body(request)
        .retrieve()
        .body(Reservation.class);
}
```

Pact interaction mô tả:

```java
.body(new PactDslJsonBody()
    .stringType("sku", "SKU-42")
    .integerType("quantity", 2)
)
```

Pact kiểm tra request body mà HTTP client serialize. Nếu serializer đổi quantity thành string hoặc client gửi nhầm property name, request sẽ không khớp contract.

Cần chú ý property name, kiểu số/string/boolean, field optional, null, Content-Type và định dạng ngày giờ. Contract chỉ nên khóa các chi tiết consumer phụ thuộc. Nếu provider chấp nhận nhiều biểu diễn hợp lệ và consumer không cần phân biệt, dùng matcher thích hợp.

## 13. Kiểm tra headers và authentication

Header là một phần của HTTP contract. Consumer có thể cần gửi Accept, Content-Type, Authorization, X-Tenant-Id, X-Correlation-Id hoặc Idempotency-Key.

Ví dụ Pact có thể yêu cầu Accept: application/json. Nếu adapter quên accept header, interaction có thể mismatch.

Với header động như correlation ID, không nên khóa một literal nếu consumer tạo giá trị mới mỗi request. Dùng matcher theo format hoặc chỉ yêu cầu header xuất hiện, tùy DSL và nhu cầu consumer.

Không ghi access token thật vào Pact file. Nếu authentication là một phần của interaction, dùng token test giả hoặc matcher thích hợp; secret thật không được lưu trong source contract hoặc Broker.

Một consumer test có thể kiểm tra việc adapter gửi authorization header, nhưng không nhất thiết phải xác minh JWT signature. Việc xác minh identity provider và security policy thuộc phạm vi test riêng hoặc provider verification phù hợp.

## 14. Kiểm tra response deserialization

Pact mock server trả response body theo contract. Client thật phải deserialize response vào DTO mà consumer sử dụng.

Ví dụ response:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

DTO:

```java
public record Stock(
    String sku,
    int availableQuantity
) {}
```

Nếu response field đổi tên, kiểu dữ liệu không tương thích hoặc content type không được hỗ trợ, RestClient/JSON converter có thể ném exception hoặc tạo kết quả sai.

Đây là một lý do quan trọng để chạy HTTP client và serializer thật. Nếu test chỉ parse JSON thủ công hoặc tạo DTO trực tiếp, nó bỏ qua integration boundary mà consumer đang dùng.

### Không đưa field provider không dùng vào contract

Nếu provider response có thêm internalWarehouseCode nhưng consumer không đọc field đó, không cần bắt consumer contract phải yêu cầu field này. Giữ contract tập trung vào những gì consumer thực sự cần giúp provider có thể mở rộng response mà không phá consumer không cần thiết.

## 15. Thêm interaction cho response lỗi

Consumer thường cần xử lý lỗi 404 hoặc 409. Có thể khai báo một Pact khác cho cùng provider.

Ví dụ adapter map 404 thành exception domain:

```java
public Stock getStock(String sku) {
    try {
        return http.get()
            .uri("/api/stock/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(Stock.class);
    } catch (HttpClientErrorException.NotFound ex) {
        throw new UnknownSkuException(sku);
    }
}
```

Pact interaction tương ứng có thể trả:

```java
.willRespondWith()
.status(404)
.headers(Map.of("Content-Type", "application/json"))
.body(Map.of(
    "code", "SKU_NOT_FOUND",
    "message", "SKU was not found"
))
```

Test gọi client.getStock("SKU-404") và assert UnknownSkuException. Khi dùng RestClient.retrieve(), response 4xx mặc định được chuyển thành exception client error; adapter có thể map exception đó sang kiểu lỗi mà consumer domain hiểu.

Không khai báo interaction 404 nếu consumer không có hành vi xử lý 404 cần kiểm tra. Nhưng nếu code production có nhánh xử lý lỗi, nên có test riêng để tránh chỉ kiểm tra happy path.

## 16. Provider state trong Pact consumer test có ý nghĩa gì?

Trong Pact DSL:

```java
.given("SKU-42 exists with available stock")
```

Provider state là mô tả trạng thái cần có ở phía provider khi provider verification chạy. Consumer mock server không khởi động database inventory và cũng không gọi callback để tạo SKU-42.

Khi provider tải Pact từ Broker, provider verification sẽ đọc state description và gọi state handler phù hợp để chuẩn bị dữ liệu trước khi chạy interaction. Ví dụ handler có thể seed SKU-42 vào database test.

Vì vậy:

- Consumer test dùng interaction để mô phỏng response.
- Provider verification dùng provider state để chuẩn bị provider implementation thật.
- Không coi given là fixture setup của consumer test.
- Tên state phải rõ và có thể được provider team triển khai.

Nếu state description thay đổi, consumer và provider team cần phối hợp để provider verifier vẫn chuẩn bị đúng trạng thái.

## 17. Kiểm tra interaction có thực sự được sử dụng

Một Pact test nên gửi đúng request đã khai báo. Nếu test không gọi client hoặc code rẽ sang nhánh không thực hiện request, Pact extension có thể báo interaction chưa được thực thi hoặc test không xác minh được contract như dự kiến.

Các lỗi dễ gặp:

- Test chỉ tạo client nhưng không gọi method.
- Client gọi endpoint khác.
- Request bị chặn trước khi tới mock server.
- Test gọi nhầm base URL.
- Client gửi hai request trong khi Pact chỉ mô tả một request.
- Test chạy với mock server khác interaction đang chọn.

Khi test fail, đọc Pact mismatch diagnostics để biết request nào được gửi, request nào được mong đợi và interaction nào chưa được thực thi. Đừng sửa contract cho khớp một request sai trước khi xác định đó có phải behavior consumer chủ ý hay không.

## 18. Cô lập test và tránh dùng chung mock server

Pact JUnit 5 extension quản lý mock server theo test lifecycle. Nên để extension cấp server và truyền MockServer vào test method.

Không tự chọn một port cố định cho mọi test. Không chia sẻ một Pact mock server giữa nhiều test class nếu chúng có interaction khác nhau và cùng thay đổi state.

Mỗi test nên dùng mock server do extension quản lý, tạo client với URL mock server hiện tại, không lưu base URL hoặc port vào static field, không tái sử dụng client từ test context khác, không chạy nhiều test đồng thời trên global HTTP config mutable và dùng fixture/value test độc lập.

Nếu test có nhiều provider, khai báo từng provider interaction/target theo cấu trúc Pact phù hợp và giữ rõ client nào gọi mock server nào.

## 19. Tích hợp client thật trong Spring context

Ví dụ trước tạo InventoryClient trực tiếp để làm rõ HTTP boundary. Trong ứng dụng Spring Boot, có thể đưa cùng bean vào test context.

Một cách là dùng test configuration tạo InventoryClient với RestClient trỏ tới mock server:

```java
@TestConfiguration
class PactClientTestConfiguration {

    @Bean
    InventoryClient inventoryClient(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        return new InventoryClient(http);
    }
}
```

Đây là ý tưởng cấu hình; MockServer do Pact JUnit extension quản lý không tự động là Spring bean trong mọi phiên bản/integration. Có thể cần đăng ký URL bằng property/dynamic property hoặc tạo adapter trong test method tùy lifecycle mà dự án sử dụng.

Điều cần giữ là cùng class InventoryClient production được chạy, còn base URL được thay bằng mock server. Không copy logic HTTP vào một class test-only khác vì hai implementation có thể dần khác nhau.

## 20. Kiểm tra service nghiệp vụ của consumer qua client thật

Nếu muốn kiểm tra không chỉ adapter mà cả logic consumer, service có thể phụ thuộc vào InventoryClient:

```java
public class OrderFulfillmentService {

    private final InventoryClient inventoryClient;

    public OrderFulfillmentService(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public boolean canFulfill(String sku, int requestedQuantity) {
        Stock stock = inventoryClient.getStock(sku);
        return stock.availableQuantity() >= requestedQuantity;
    }
}
```

Trong Pact test, tạo service với InventoryClient đã trỏ tới Pact mock server:

```java
OrderFulfillmentService service =
    new OrderFulfillmentService(client);

boolean canFulfill = service.canFulfill("SKU-42", 3);

assertThat(canFulfill).isTrue();
```

Như vậy, test kiểm tra service consumer và adapter HTTP cùng lúc. Nếu chỉ muốn kiểm tra serialization/path/header, test trực tiếp client sẽ nhỏ và dễ chẩn đoán hơn. Có thể duy trì hai tầng test với mục tiêu khác nhau.

## 21. Đừng để contract quá chặt hoặc quá lỏng

Contract quá chặt khiến thay đổi provider không ảnh hưởng consumer bị đánh dấu breaking. Contract quá lỏng không bảo vệ được những gì consumer cần.

| Field | Contract không phù hợp | Contract phù hợp hơn |
|---|---|---|
| availableQuantity | Giá trị luôn đúng bằng 5 nếu consumer chỉ cần integer | Integer matcher, ví dụ 5 |
| sku | Bất kỳ JSON value | String hoặc SKU pattern |
| status | Bất kỳ string nếu consumer chỉ hỗ trợ PAID/CANCELLED | Enum/allowed values consumer thực sự xử lý |
| requestId | Một UUID literal cố định | UUID format matcher |
| internalNote không dùng | Bắt buộc phải có | Bỏ khỏi consumer interaction nếu không dùng |

Đừng thêm tất cả field từ provider DTO vào Pact chỉ vì chúng tồn tại trong response. Consumer-driven contract thể hiện nhu cầu của consumer, không phải bản sao đầy đủ model nội bộ provider.

## 22. Pact file được tạo từ consumer test

Khi consumer test chạy và Pact extension xử lý interaction, Pact document được ghi vào thư mục output do cấu hình Pact/build quyết định. Tên participant trong Pact là:

- Consumer: order-service.
- Provider: inventory-service.

Pact file chứa metadata, interaction, request/response và matching rules. Không nên sửa Pact JSON được sinh bằng tay để làm test pass. Nếu interaction sai, sửa DSL/test hoặc mã client rồi chạy lại.

Pact file là artifact của consumer build. Nên lưu cùng build output và gắn với source commit. Nếu test fail, không publish Pact đó như một bản consumer contract đã được kiểm tra thành công.

## 23. Consumer version phải truy nguyên được

Khi publish Pact lên Broker, consumer version nên là định danh bất biến của source/build, thường là commit SHA hoặc version build đã quy định.

Ví dụ metadata pipeline:

```text
consumer=order-service
consumerVersion=c71d2e8f4a...
consumerBranch=feature/order-stock-check
buildUrl=https://ci.example.test/order-service/run-901
pactFile=order-service-inventory-service.json
```

Không dùng một version cố định như latest cho mọi build. Nếu hai commit khác nhau publish cùng consumer version, Broker có thể không phân biệt được contract revision nào tương ứng với code nào.

Branch metadata giúp provider selectors chọn Pact phù hợp cho branch đang phát triển. Tên branch cần nhất quán giữa CI và Broker; không suy ra compatibility chỉ từ tên branch.

## 24. Publish Pact lên Pact Broker

Sau khi consumer tests PASS, CI có thể publish Pact file lên Pact Broker. Cách thực hiện phụ thuộc Pact Gradle/Maven plugin, CLI hoặc pipeline integration của tổ chức.

Luồng tổng quát:

1. Chạy consumer Pact tests.
2. Xác nhận tất cả interaction cần thiết đã được thực thi.
3. Xác định consumer version bất biến.
4. Gắn branch metadata.
5. Publish Pact cùng participant/version.
6. Lưu Broker URL, build URL và kết quả publish.
7. Kích hoạt hoặc chờ provider verification.

Pact Broker là nơi quản lý Pact documents, verification results, branch/version metadata và compatibility Matrix. Nó không thay thế artifact repository Maven dùng để phân phối một stubs JAR của Spring Cloud Contract.

Credential Broker phải được cấp qua CI secret store. Không commit token hoặc password vào Gradle/Maven file, Pact metadata hay test source.

## 25. Provider verification diễn ra sau consumer test

Consumer test chỉ xác nhận client gửi request đúng theo Pact và xử lý response mô phỏng được định nghĩa. Sau khi Pact được publish, provider team cần xác minh Pact đó trên provider implementation thật.

Luồng provider:

1. Provider CI lấy Pact phù hợp từ Broker.
2. Chọn consumer versions/branches theo selectors.
3. Chuẩn bị provider state tương ứng.
4. Gửi interaction request tới provider đang chạy.
5. So sánh response thật với Pact expectations.
6. Publish verification result gắn với provider version.
7. Broker cập nhật compatibility Matrix.

Nếu provider response khác status, header hoặc body matcher, verification thất bại. Consumer test PASS không thể thay thế bước này.

## 26. Consumer test với Pact khác test với Spring Cloud Contract Stub Runner

Hai workflow có thể đều sử dụng stub server, nhưng nguồn và mục tiêu artifact khác nhau.

| Khía cạnh | Pact consumer test | Spring Cloud Contract Stub Runner |
|---|---|---|
| Nguồn contract | Consumer test tạo Pact | Contract DSL/nguồn contract của SCC |
| Mock server | Pact mock server theo interaction trong test | Stub server từ mappings trong stubs JAR |
| Consumer test | Chạy mã client thật với Pact mock server | Chạy mã client thật với Stub Runner server |
| Provider verification | Provider verifier tải Pact và xác minh | SCC generated provider tests chạy trên provider |
| Chia sẻ artifact | Pact file qua Pact Broker | Stubs JAR qua Maven-compatible repository |

Không cần dùng cả hai cho cùng một interaction nếu không có lý do. Nếu tổ chức dùng cả hai, hãy xác định nguồn sự thật và loại bằng chứng tương ứng, tránh để Pact và SCC contract trôi lệch.

## 27. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Pact mock server trả lỗi/mismatch | Method, path, query hoặc header sai | Đọc mismatch diagnostic và log request |
| Test không thực thi interaction | Client không được gọi hoặc gọi nhầm URL | Theo dõi code path và mock server URL |
| Response body deserialize lỗi | DTO hoặc JSON converter không tương thích | Kiểm tra body, content type và DTO |
| Test pass khi mock client nhưng Pact fail | Mock đã bỏ qua HTTP adapter thật | Gọi production client qua mock server |
| Pact file không xuất hiện | Extension/build output configuration sai | Kiểm tra JUnit extension và Pact output config |
| Provider không thấy Pact mới | Publish lỗi, version/branch metadata sai | Kiểm tra Broker và consumer version |
| Pact publish trùng version | Version không bất biến | Dùng commit/build identity |
| Pact test fail ngẫu nhiên | Shared global config hoặc port/state | Cô lập mock server/client và test lifecycle |
| Provider verification fail | Provider behavior khác Pact | Đọc verification diff và provider state |
| Consumer test xanh nhưng production lỗi | Chưa có provider verification hoặc runtime issue | Xác minh provider version và deployment evidence |

Không sửa Pact để khớp request sai trước khi xác nhận mã client có đang thực hiện đúng ý định thiết kế hay không. Nếu adapter tạo path sai, sửa adapter; nếu contract ghi sai nhu cầu consumer, sửa contract có review.

## 28. Debug theo thứ tự

Khi test thất bại, điều tra theo trình tự:

1. **Pact interaction:** provider/consumer name và pactMethod có đúng không?
2. **Mock server:** test có nhận đúng MockServer do extension tạo không?
3. **Base URL:** InventoryClient có dùng mockServer.getUrl() không?
4. **HTTP request:** method/path/query/header/body thực tế là gì?
5. **Matching:** matcher có phản ánh đúng dữ liệu consumer cần không?
6. **Response:** mock server trả status/header/body nào?
7. **Deserialization:** HTTP client có đọc body vào DTO đúng không?
8. **Assertion:** test kiểm tra hành vi consumer cần hay chỉ kiểm tra response mẫu?
9. **Pact output:** Pact file có được tạo theo cấu hình build không?
10. **Broker publish:** version/branch/credential có đúng không?

Phân biệt lỗi kết nối tới mock server với mismatch request. Nếu connection refused, kiểm tra server lifecycle/base URL/port. Nếu mock server nhận request nhưng không match, kiểm tra interaction. Nếu response trả về nhưng client lỗi, kiểm tra deserialization/error mapping.

## 29. Nguyên tắc bảo vệ chất lượng Pact consumer test

- Dùng mã HTTP client production.
- Dùng Pact mock server do extension quản lý.
- Mỗi interaction có tên mô tả rõ nhu cầu consumer.
- Chỉ mô tả field/header mà consumer thực sự phụ thuộc.
- Dùng matcher cho dữ liệu biến động, nhưng giữ constraint có ý nghĩa.
- Không chứa secret hoặc dữ liệu production trong Pact.
- Không gọi provider production từ consumer contract test.
- Không mock chính adapter đang kiểm chứng.
- Ghi consumer version và branch metadata rõ ràng.
- Chỉ publish Pact sau khi test thành công.
- Provider verification phải chạy riêng trên implementation thật.
- Giữ Pact file và report truy nguyên về commit/build.

## 30. Checklist hoàn thành bài thực hành

| Câu hỏi | Điều kiện đạt |
|---|---|
| Consumer/provider participant có định danh rõ? | Tên ổn định trong Pact |
| Đã xác định đúng HTTP adapter? | Test gọi code production |
| Base URL có trỏ tới Pact mock server? | Dùng URL runtime do extension cung cấp |
| Interaction mô tả request chính xác? | Method, path, query, headers/body cần thiết |
| Response có status/header/body phù hợp? | Có schema/example rõ |
| Matcher có đúng độ linh hoạt? | Không khóa dữ liệu động vô ích |
| Test có thực sự gửi request? | Interaction được thực thi |
| Response có qua deserializer thật? | DTO/HTTP mapping production chạy |
| Assertion kiểm tra consumer behavior? | Không chỉ tạo object giả |
| Provider state được hiểu đúng? | Dành cho provider verification |
| Pact artifact được tạo? | Có output theo build configuration |
| Version có bất biến? | Commit/build identity |
| Broker publish có điều kiện? | Chỉ publish khi consumer tests PASS |
| Provider verification có được theo dõi? | Có result gắn provider version |

## 31. Ghi nhớ

Viết Pact consumer test từ mã client thật nghĩa là **để HTTP adapter production gửi request qua Pact mock server và nhận response theo interaction đã khai báo**. Nhờ đó, test kiểm tra được method, path, query, headers, serialization, deserialization và cách consumer sử dụng dữ liệu trả về.

Trong Java/Spring, có thể dùng Pact JUnit 5 extension, @Pact để định nghĩa interaction, @PactTestFor để chọn interaction và MockServer để lấy URL runtime. Tạo RestClient trỏ tới mock server rồi truyền nó vào cùng InventoryClient mà ứng dụng production sử dụng. Dùng matcher cho field động và giữ contract tập trung vào nhu cầu thực tế của consumer.

Khi consumer test PASS, Pact file được version hóa và publish lên Pact Broker. Provider verification sau đó phải chạy trên implementation thật và publish kết quả riêng. **Consumer test xác minh cách consumer giao tiếp; provider verification xác minh provider đáp ứng interaction.** Chỉ khi có cả hai loại bằng chứng theo đúng version thì nhóm mới có cơ sở đánh giá compatibility giữa hai service.
