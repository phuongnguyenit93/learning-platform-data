# Kiểm thử mã client, bộ tuần tự hóa và bộ giải tuần tự thực tế

Khi viết **Pact consumer test**, lỗi phổ biến là khai báo một interaction rất đẹp rồi gửi request bằng đoạn mã thử nghiệm tự dựng, thay vì gọi **HTTP client mà ứng dụng thực sự dùng**. Pact mock server xác nhận request thử nghiệm đó đúng hợp đồng, nhưng mã sản phẩm vẫn có thể gửi sai tên field, bỏ quên header hoặc giải tuần tự JSON sai kiểu. Test xanh trong khi tích hợp thật hỏng.

Với hệ thống **Java/Spring**, một consumer thường đi qua nhiều lớp: service nghiệp vụ → HTTP client → bộ tuần tự hóa request → HTTP transport → bộ giải tuần tự hóa response → DTO → logic xử lý. Mục tiêu của bài này là kiểm tra **chính chuỗi đường đi đó** tại ranh giới consumer, đồng thời dùng Pact để xuất bản kỳ vọng mà provider sẽ xác minh sau này qua Pact Broker.

**Nguyên tắc quan trọng:** *Pact DSL mô tả interaction; mã client thực phải tạo request và xử lý response được dùng trong interaction ấy.* Chỉ kiểm tra JSON mẫu hoặc gọi mock server bằng một client thử nghiệm khác không đủ để bảo vệ tích hợp.

## 1. Vì sao kiểm tra JSON mẫu chưa đủ?

Giả sử `checkout-service` gọi `order-service` để tạo một đơn hàng:

```http
POST /v1/orders
Content-Type: application/json
Accept: application/json

{
  "product_code": "BOOK-01",
  "quantity": 2
}
```

Provider dự kiến trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "order_id": "ORD-42",
  "status": "ACCEPTED"
}
```

Consumer cần gửi tên field `product_code`, nhận `order_id` và chuyển trạng thái `ACCEPTED` thành đối tượng mà logic checkout sử dụng. Lỗi có thể xuất hiện ở từng bước:

- Java DTO đặt field `productCode` nhưng mapper gửi `"productCode"` thay cho `"product_code"`.
- Client tạo đúng body nhưng gọi nhầm `/v1/order` hoặc dùng HTTP `PUT`.
- Header `Content-Type` là `text/plain`, khiến provider không parse body như JSON.
- Mapper phản hồi mong đợi `orderId`, trong khi server trả `order_id`; kết quả đọc được là `null` hoặc lỗi.
- Response `status` có giá trị mà enum Java không nhận biết.
- Client âm thầm đổi `125000` từ số sang chuỗi hoặc làm mất độ chính xác số tiền.
- Ứng dụng production có custom `ObjectMapper`, nhưng test dùng một mapper mới với cấu hình khác.

Nếu test chỉ gọi `mockServer` bằng một `HttpClient` viết riêng trong file test, những lỗi trong `OrderApiClient` sản phẩm không bị quan sát. Vì vậy, phạm vi của một consumer contract test tốt bao gồm **request được tạo bởi client thật** và **response được client thật giải mã, xử lý**.

## 2. Ranh giới Pact consumer test bảo vệ

```mermaid
flowchart LR
    A["Logic consumer"] --> B["OrderApiClient thực"]
    B --> C["Serializer / HTTP request thực"]
    C --> D["Pact mock server"]
    D --> E["Response theo pact"]
    E --> F["Deserializer thực"]
    F --> A
    D -. sinh ra .-> G["Pact JSON"]
    G -. công bố .-> H["Pact Broker"]
    H -. dùng để xác minh .-> I["Provider verification"]
```

Pact mock server đóng vai provider trong **test của consumer**. Nó kiểm tra request nhận được có khớp interaction đã mô tả không, và gửi response mẫu cùng các matcher đã khai báo. Consumer test phải quan sát xem ứng dụng xử lý response đó ra sao. Bên provider sau này chạy verification với **mã provider thật** để biết interaction có được đáp ứng hay không.

| Thành phần | Trong consumer test cần dùng gì? | Điều cần chứng minh |
|---|---|---|
| Logic gọi API | Method client/adapter ứng dụng thực | Đúng method, path, query, header, body |
| Serializer | Bộ chuyển DTO → JSON sử dụng trong ứng dụng | Tên trường, kiểu, null, enum, ngày/giờ, encoding |
| HTTP transport | Cùng thư viện và cấu hình cần thiết cho request thật | Request thực sự được phát tới mock server |
| Deserializer | Bộ chuyển JSON → DTO sử dụng trong ứng dụng | JSON provider dự kiến trả được đọc đúng |
| Mapping lỗi | Nhánh xử lý 4xx/5xx của client | Client đưa lỗi thành kết quả/exception phù hợp |
| Pact DSL | Kỳ vọng của consumer | Pact được tạo từ một interaction có ý nghĩa |
| Provider verification | Chạy riêng phía provider | Provider đáp ứng pact đã công bố |

Một unit test gọi `ObjectMapper.readValue()` trực tiếp vẫn hữu ích để kiểm tra một quy tắc JSON đặc biệt, nhưng nó không tự chứng minh HTTP client gọi đúng URL, dùng đúng header hay chạy cùng mapper production. Ngược lại, consumer Pact test có thể phát hiện cả sai request lẫn lỗi đọc response **nếu test thật sự đi qua những lớp đó**.

## 3. Thiết kế một ví dụ Java/Spring dùng mã client thật

Ví dụ minh họa dùng Java 17+, Jackson và `java.net.http.HttpClient` để nhìn rõ từng bước. Trong ứng dụng Spring Boot, `ObjectMapper` sẽ được lấy từ cấu hình/bean của ứng dụng. Nếu dự án sử dụng `RestClient`, `WebClient`, OpenFeign hoặc Retrofit, giữ nguyên ý tưởng: test phải gọi **adapter đang dùng thực tế** và sử dụng đúng codec/converter của adapter đó.

### 3.1. DTO mô tả dữ liệu consumer thực sự sử dụng

```java
import com.fasterxml.jackson.annotation.JsonProperty;

record CreateOrderRequest(
    @JsonProperty("product_code") String productCode,
    int quantity
) {}

record CreatedOrder(
    @JsonProperty("order_id") String orderId,
    String status
) {}
```

Hai annotation `@JsonProperty` có ý nghĩa vì tên JSON bên ngoài khác tên property Java. Nếu bỏ annotation khi mapper không có cấu hình đặt tên snake_case phù hợp, body có thể trở thành `"productCode"` và `"orderId"` có thể không được đọc vào trường `orderId`.

Không cần đưa các entity JPA, repository hoặc class nội bộ của `order-service` vào consumer. DTO trên thuộc mã client và phản ánh **những trường consumer phụ thuộc**.

### 3.2. HTTP client thực dùng Jackson ở cả hai chiều

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

final class OrderApiClient {
    private final URI baseUri;
    private final HttpClient http;
    private final ObjectMapper mapper;

    OrderApiClient(URI baseUri, HttpClient http, ObjectMapper mapper) {
        this.baseUri = baseUri;
        this.http = http;
        this.mapper = mapper;
    }

    CreatedOrder createOrder(CreateOrderRequest input)
            throws IOException, InterruptedException {

        // Dùng đúng ObjectMapper được ứng dụng cấu hình.
        String requestJson = mapper.writeValueAsString(input);

        HttpRequest request = HttpRequest.newBuilder(
                    baseUri.resolve("/v1/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                requestJson, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() != 201) {
            throw new IOException(
                "Unexpected order HTTP status: " + response.statusCode());
        }

        // Cùng mapper thực hiện giải tuần tự hóa vào DTO thực.
        return mapper.readValue(response.body(), CreatedOrder.class);
    }
}
```

Ví dụ cố ý giữ nhánh lỗi đơn giản để tập trung vào đường đi thành công. Trong ứng dụng thực, các response `400`, `404`, `409`, `500` và timeout có thể được map thành lỗi có cấu trúc phù hợp với consumer; chúng nên có interaction/test riêng nếu consumer dựa vào hành vi đó.

Điểm cần giữ khi chuyển ví dụ sang dự án là **dependency injection**: `OrderApiClient` nhận `ObjectMapper` đang được cấu hình cho HTTP client production. Trong Spring Boot, bean do framework hoặc cấu hình ứng dụng cung cấp có thể có module cho `java.time`, chiến lược đặt tên field, serializer tùy chỉnh, xử lý null và enum. Test dùng `new ObjectMapper()` riêng mà production không dùng mapper đó sẽ chỉ chứng minh cấu hình của test.

## 4. Viết Pact consumer test gọi trực tiếp client thực

Pact JVM có thể dùng JUnit 5 extension để khởi chạy mock server cho từng interaction. Mẫu sau minh họa cấu trúc cơ bản; import của Pact JVM, cấu hình Spring context và tên API có thể cần điều chỉnh theo phiên bản thư viện trong dự án.

```java
@ExtendWith(PactConsumerTestExt.class)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderApiClientPactTest {

    // Lấy từ context của ứng dụng, cùng cấu hình mapper khi chạy thật.
    @Autowired
    ObjectMapper objectMapper;

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact createOrderInteraction(
            PactDslWithProvider builder) {

        PactDslJsonBody requestBody = new PactDslJsonBody()
            .stringValue("product_code", "BOOK-01")
            .integerType("quantity", 2);

        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringValue("order_id", "ORD-42")
            .stringValue("status", "ACCEPTED");

        return builder
            .uponReceiving("checkout creates an order")
            .path("/v1/orders")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json"))
            .body(requestBody)
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createOrderInteraction")
    void createsOrderThroughRealClient(MockServer mockServer)
            throws Exception {

        OrderApiClient client = new OrderApiClient(
            URI.create(mockServer.getUrl()),
            HttpClient.newHttpClient(),
            objectMapper
        );

        CreatedOrder order = client.createOrder(
            new CreateOrderRequest("BOOK-01", 2)
        );

        assertThat(order.orderId()).isEqualTo("ORD-42");
        assertThat(order.status()).isEqualTo("ACCEPTED");
    }
}
```

Trong đoạn minh họa, `@SpringBootTest` cung cấp `ObjectMapper` từ ứng dụng. Với hệ thống lớn, có thể thay bằng Spring test context gọn chỉ nạp **cùng cấu hình mapper và HTTP client** để tránh khởi tạo những dependency không liên quan. Nếu dự án dùng `RestClient.Builder` đã được custom bằng filter, interceptor hoặc message converter, hãy cấp chính builder/factory đó cho client dưới test. Tạo một HTTP client đơn giản khác chỉ để gửi request cho pact sẽ khiến phần cấu hình production không được kiểm tra.

Thứ tự diễn ra khi test chạy:

1. Pact mở mock server và dùng định nghĩa `createOrderInteraction` làm kỳ vọng.
2. Test dựng `OrderApiClient` thực, chỉ đổi `baseUri` sang URL mock server.
3. `OrderApiClient` gọi `ObjectMapper.writeValueAsString()` trên `CreateOrderRequest`, tạo body và phát HTTP request thực.
4. Pact đối chiếu method, URL, header và body nhận được với contract.
5. Mock server gửi HTTP 201 cùng JSON `order_id`, `status` đã khai báo.
6. `OrderApiClient` gọi `ObjectMapper.readValue()` vào `CreatedOrder`.
7. Assertion kiểm tra kết quả mà consumer thực sự nhận và sử dụng.

Nếu serializer đổi `product_code` thành `productCode`, bước 4 có thể thất bại. Nếu deserializer không map `order_id` thành `orderId`, assertion tại bước 7 thất bại hoặc mapper ném lỗi. Test như vậy mới bao trùm hai chiều giao tiếp của consumer.

**Phạm vi bảo đảm:** bài test xác nhận mã client gửi đúng request và đọc đúng response **được Pact mô phỏng**. Nó chưa chứng minh `order-service` thật trả dữ liệu này. Provider cần chạy verification bằng pact được công bố để có bằng chứng hai phía tương thích.

## 5. Cách viết test dễ “xanh giả”

### 5.1. Tự tạo HTTP request trong test, bỏ qua client ứng dụng

Một kiểu test có vấn đề:

```java
@Test
void onlyTestsHandCraftedRequest(MockServer mockServer) throws Exception {
    // Body này do chính test viết, không phải OrderApiClient serialize.
    String body = """
        {"product_code":"BOOK-01","quantity":2}
        """;

    HttpRequest request = HttpRequest.newBuilder(
            URI.create(mockServer.getUrl() + "/v1/orders"))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(body))
        .build();

    HttpResponse<String> response = HttpClient.newHttpClient().send(
        request, HttpResponse.BodyHandlers.ofString());

    assertThat(response.statusCode()).isEqualTo(201);
}
```

Đoạn mã chứng minh Pact trả HTTP 201 cho một request do **test tự viết**. Nó không kiểm tra serializer của `CreateOrderRequest`, cách `OrderApiClient` dựng URL, header, hoặc deserializer của `CreatedOrder`. Nếu production đổi DTO hay cấu hình Jackson, test này có thể vẫn xanh.

Sửa bằng cách **gọi method nghiệp vụ trên client thực**. Pact DSL vẫn chịu trách nhiệm khai báo request/response mong muốn; test code chịu trách nhiệm kích hoạt hành vi từ production code.

### 5.2. Parse response bằng JSON parser riêng trong test

Một anti-pattern khác là:

```java
// Không kiểm tra đường đọc response của ứng dụng:
JsonNode json = new ObjectMapper().readTree(response.body());
assertThat(json.get("order_id").asText()).isEqualTo("ORD-42");
```

Kết quả chỉ chứng minh một `ObjectMapper` vừa tạo đọc được JSON. Nếu client ứng dụng thực dùng `CreatedOrder` với `orderId` sai annotation, lỗi vẫn bị bỏ sót. Thay vào đó hãy assert DTO hoặc kết quả nghiệp vụ được **client thật trả về**.

### 5.3. Mock chính serializer hoặc chính HTTP client

Nếu test mock `OrderApiClient.createOrder()` trả về `CreatedOrder("ORD-42", "ACCEPTED")`, không còn lời gọi HTTP để Pact quan sát. Nếu mock `ObjectMapper.writeValueAsString()` trả về chuỗi JSON viết sẵn, lỗi serialization trong production không còn được kiểm tra.

Chỉ mock những dependency bên ngoài phạm vi cần xác minh. **Pact mock server đã là điểm thay thế provider**, nên consumer HTTP client và codec thường phải chạy thật.

## 6. Kiểm thử request serialization có chủ đích

Một yêu cầu điển hình từ Java/Spring có nhiều chi tiết hơn một JSON mẫu. Hãy chọn những yếu tố consumer thực sự phụ thuộc:

| Rủi ro | Thay đổi có thể xảy ra trong Java | Bằng chứng từ consumer Pact test |
|---|---|---|
| Sai tên field | `product_code` bị serialize thành `productCode` | Pact request body không khớp |
| Thiếu trường bắt buộc | Tùy chọn ignore null làm mất `customerId` | Pact phát hiện nếu interaction đòi trường đó |
| Sai kiểu dữ liệu | `quantity` bị gửi dạng `"2"` | Matcher kiểu số không khớp |
| Sai enum | `PAID` bị đổi thành `paid` | Giá trị/định dạng không khớp nếu hợp đồng ràng buộc |
| Sai định dạng ngày | `LocalDate` thành timestamp thay vì `yyyy-MM-dd` | Matcher/giá trị contract không khớp |
| Sai đơn vị tiền | `amountCents` gửi số tiền dạng đơn vị chính | Cần assertion có ý nghĩa về đơn vị/giá trị, matcher kiểu đơn thuần chưa đủ |
| Sai Content-Type | Gửi `text/plain` thay vì `application/json` | Pact kiểm tra header |
| Sai query/path | URL encoding hoặc tên query param sai | Pact kiểm tra request thực |

Ví dụ, một client gửi ngày giao hàng:

```json
{
  "product_code": "BOOK-01",
  "quantity": 2,
  "delivery_date": "2026-12-25"
}
```

Nếu consumer khai báo trường `deliveryDate` kiểu `LocalDate`, cần dùng cấu hình Jackson có module phù hợp (thường là `jackson-datatype-jsr310`) và thiết lập format nếu API yêu cầu. Pact test nên kích hoạt đường `OrderApiClient` gửi một ngày thật để nhận biết trường bị đổi tên hoặc định dạng. Test cùng JSON hard-code thì không chứng minh module Jackson có hoạt động.

Với số tiền, dùng `BigDecimal` khi cần độ chính xác thập phân và thỏa thuận đơn vị tiền rõ ràng; một matcher chỉ kiểm tra số không đủ để chứng minh `1250` là cent hay đơn vị tiền chính. Các quy tắc quy đổi, làm tròn hoặc tính thuế cần test nghiệp vụ tương ứng ngoài contract.

### Matcher phải phản ánh nhu cầu, không phản ánh mọi giá trị fixture

Nếu `orderId` là chuỗi động mà consumer chỉ hiển thị, `stringType` có thể phù hợp hơn một giá trị chính xác. Nếu `status` quyết định nhánh xử lý, nên kiểm tra những giá trị mà consumer cần hỗ trợ. Nếu API bắt một trường ở mọi request, Pact nên thể hiện điều đó thay vì chỉ cho phép body bất kỳ.

Một matcher quá lỏng có thể làm test xanh khi provider trả một trường không còn ý nghĩa với consumer; matcher quá chặt khiến thêm một trường không dùng vào response cũng làm test thất bại. Cần lựa chọn theo hành vi thực tế.

## 7. Kiểm thử response deserialization và các trường hợp khó

Một pact có response hợp lệ về cú pháp nhưng Java client vẫn có thể đọc sai. Đó chính là lỗi mà **consumer test chạy client thật** nên bắt.

### 7.1. Tên field và cấu trúc lồng nhau

Provider trả:

```json
{
  "order_id": "ORD-42",
  "payment": {
    "state": "PAID",
    "amount_cents": 125000
  }
}
```

Nếu consumer dùng `record PaymentInfo(String state, long amountCents)` nhưng không có `@JsonProperty("amount_cents")` hoặc chiến lược đặt tên phù hợp, có thể nhận `0` thay vì tiền thật (tùy cách map primitive và cấu hình), hoặc deserialization thất bại.

Nên assert **giá trị được đọc qua client**, chẳng hạn `order.payment().amountCents() == 125000`. Nếu chỉ assert HTTP 200, lỗi ở nested DTO không bị bắt.

### 7.2. Trường vắng mặt, null và giá trị mặc định

Ba response sau không tương đương với mọi ứng dụng:

```json
{}
```

```json
{"payment_id": null}
```

```json
{"payment_id": ""}
```

Nếu consumer gọi `paymentId.isBlank()`, trường vắng mặt có thể thành `null` và gây `NullPointerException`. Nếu logic có fallback hợp lệ, test nên chọn những trường hợp cần hỗ trợ và xác minh fallback. Sử dụng `String`/wrapper cho field có thể vắng, khai báo validation hoặc constructor invariant phù hợp; đừng để kiểu primitive che giấu dữ liệu thiếu bằng giá trị mặc định.

### 7.3. Enum mới chưa được consumer hỗ trợ

Giả sử client có enum:

```java
enum OrderStatus {
    PENDING, ACCEPTED, REJECTED
}
```

Provider phát `"MANUAL_REVIEW"` có thể khiến Jackson ném exception nếu client không hỗ trợ giá trị mới, tùy cấu hình deserialization. Một pact chỉ kiểm tra “status là chuỗi” không tự bảo đảm enum Java giải mã được mọi giá trị. Consumer cần quyết định chiến lược:

- Chỉ hỗ trợ các trạng thái đã thỏa thuận và xem enum mới là thay đổi cần phối hợp.
- Dùng giá trị fallback như `UNKNOWN`, nếu hành vi nghiệp vụ an toàn khi gặp giá trị chưa biết.
- Khai báo interaction tương ứng cho trạng thái đặc biệt nếu consumer bắt buộc phải xử lý nó.

Pact test có thể cấp một response giá trị `MANUAL_REVIEW` qua interaction riêng để xem **client thực** làm gì. Test cần dựa trên chính sách nghiệp vụ, không chỉ sửa mapper để mọi enum lạ đều âm thầm thành null.

### 7.4. Thời gian, múi giờ và precision

Một API có thể trả `"created_at": "2026-12-12T10:30:00Z"`. Client dùng `Instant`, `OffsetDateTime`, `LocalDateTime` hoặc `Date` sẽ có quy tắc parse khác nhau. Nếu UI hiển thị theo múi giờ hoặc hệ thống tính timeout dựa vào timestamp, lỗi parser có thể quan trọng dù JSON có field dạng string đúng tên.

Nên kiểm tra client thực đọc được timestamp có offset/UTC và giữ đúng ngữ nghĩa. Matcher ở mức “string” là chưa đủ nếu định dạng là yêu cầu tích hợp. Tuy nhiên, đừng khóa timestamp vào đúng một giá trị cố định khi provider phát thời gian động; kiểm tra định dạng có ý nghĩa và assert giá trị ví dụ từ mock server bằng parser thật.

### 7.5. Trường mới của provider

Provider thêm `internal_tracking_id` nhưng consumer không sử dụng. Về mặt tương thích, thêm field thường không làm hỏng consumer **nếu** deserializer có chính sách bỏ qua field lạ. Nếu client bật `FAIL_ON_UNKNOWN_PROPERTIES` và DTO không nhận field mới, nó có thể thất bại.

Vì vậy, contract test chỉ có response gồm các field đang dùng chưa tự chứng minh client chịu được field mới. Khi khả năng mở rộng response là yêu cầu, test riêng một response có extra field và gọi deserializer/client thật, hoặc kiểm tra chính sách mapper đang sử dụng. Việc bỏ qua unknown property là quyết định có chủ đích; không nên tự tắt mọi kiểm tra và bỏ qua dữ liệu bắt buộc.

### 7.6. Response lỗi và error mapper

Consumer thường đọc response lỗi theo cấu trúc khác response thành công:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "ORDER_ALREADY_EXISTS",
  "message": "Order already exists",
  "request_id": "trace-42"
}
```

Nếu `OrderApiClient` chuyển `409` thành `DuplicateOrderException`, contract test nên kích hoạt chính nhánh đó và assert exception/kết quả mà caller nhận được. Đừng chỉ mô tả response `409` trong Pact rồi không chạy đường xử lý lỗi của client. Trường `code` có thể cần so sánh chính xác nếu logic phân nhánh theo nó; `message` và `request_id` thường không cần khóa từng ký tự nếu chỉ phục vụ hiển thị/log.

## 8. Khi nào cần nhiều interaction?

Một consumer có thể dùng nhiều hành vi của cùng provider. Nên chọn các interaction phản ánh những trường hợp consumer xử lý khác nhau, thay vì tạo một pact cực lớn với mọi field và mọi dữ liệu có thể xảy ra.

Ví dụ cho `OrderApiClient`:

| Interaction | Provider state | Response cần kiểm tra | Consumer assertion |
|---|---|---|---|
| Tạo đơn thành công | Sản phẩm có thể đặt | HTTP 201, `order_id`, `status` | Client parse DTO, caller nhận ID và trạng thái |
| Dữ liệu không hợp lệ | Không bắt buộc có state riêng | HTTP 400, mã lỗi phù hợp | Client map lỗi validation |
| Đơn đã tồn tại | Order đã tồn tại theo quy tắc API | HTTP 409, `code` | Client map conflict |
| Tra cứu đơn không có | Order ID không tồn tại | HTTP 404 | Client trả lỗi not-found |
| Đơn có thời gian tạo | Order tồn tại, có timestamp | HTTP 200, timestamp đúng format | Client parse `Instant`/loại thời gian thực dùng |

`Provider state` là khái niệm được Pact dùng để đưa provider vào điều kiện phù hợp khi **provider verification**. Consumer test chỉ khai báo tên và ý nghĩa cần thiết; cách tạo dữ liệu trong database/provider thuộc về provider. Không nên cho consumer test truy cập repository nội bộ của provider để tạo fixture.

Nếu một nhánh chỉ liên quan đến logic client, chẳng hạn fallback khi parse field optional, có thể kiểm tra thêm bằng unit test hoặc consumer test với response đại diện. Mục tiêu vẫn là bảo vệ các kỳ vọng **consumer sử dụng thật**.

## 9. Kiểm tra đúng đối tượng được serialize: tránh lệch cấu hình test và production

Lỗi khó phát hiện là test gọi client thật nhưng cung cấp **dependency khác production**. Ví dụ sản phẩm dùng Spring Boot `ObjectMapper` đã cấu hình `PropertyNamingStrategies.SNAKE_CASE`, `JavaTimeModule`, custom enum serializer hoặc timezone; test lại dựng `new ObjectMapper()`. Hai đường đi dùng cùng mã `OrderApiClient` nhưng biểu diễn JSON vẫn khác nhau.

Có thể áp dụng các nguyên tắc sau:

1. **Inject mapper thay vì tạo bên trong client.** Việc này cho phép sản phẩm và test cùng dùng cấu hình đã định nghĩa một nơi.
2. **Dùng cùng HTTP adapter.** Nếu sản phẩm dùng Spring `RestClient`, test nên khởi tạo client đó bằng cùng cấu hình builder, thay base URL sang mock server; nếu dùng `WebClient`, giữ codec/filter cần thiết.
3. **Kiểm tra interceptor/header thực.** Nếu token, tenant ID hoặc API version được thêm bởi interceptor, cần kích hoạt interceptor trong test để Pact quan sát request sau khi đã được xử lý.
4. **Không mock phần cần kiểm tra.** Serializer, deserializer và code URL building là đối tượng kiểm thử; mock chúng sẽ che giấu lỗi.
5. **Cô lập phần ngoài phạm vi.** Pact thay provider; test không cần mạng thật, database provider hoặc quá trình deploy provider.
6. **Giữ cùng chế độ chạy.** Đừng để test kích hoạt profile thay đổi cấu trúc JSON khác với production trừ khi chính khác biệt đó là điều đang được kiểm tra.

Đối với các thư viện có tính năng retry, connection pool, load balancing hoặc service discovery, nên tách test mức contract khỏi test độ bền và hạ tầng. Contract test cần kiểm tra request/response ở ranh giới; số lần retry, timeout, backoff và circuit breaker nên được kiểm tra bổ sung bằng test có kiểm soát lỗi và thời gian.

## 10. Test consumer chứng minh gì khi request/response thay đổi?

Xét các thay đổi sau trong ứng dụng:

| Thay đổi | Consumer Pact test gọi mã thực | Test chỉ gửi JSON hard-code |
|---|---|---|
| DTO rename `productCode`, mất `@JsonProperty` | Có thể fail vì request body sai | Vẫn có thể xanh |
| HTTP client gọi sai đường dẫn | Pact không match request | Vẫn có thể xanh |
| Client không gửi `Accept` theo hợp đồng | Pact không match header nếu khai báo | Vẫn có thể xanh |
| DTO response bỏ `@JsonProperty("order_id")` | Parse/assert có thể fail | Vẫn có thể xanh |
| Client không xử lý `409` | Test nhánh lỗi có thể fail | Test chỉ so status vẫn xanh |
| Provider thật đổi response nhưng pact chưa được verify | Consumer test chưa tự phát hiện | Cũng không phát hiện |
| Provider thêm field mà client không đọc | Tùy chính sách deserializer và interaction | Test hard-code không cho bằng chứng |
| Gateway làm rớt kết nối ở production | Không đủ bảo đảm | Không đủ bảo đảm |

Cần nhấn mạnh điều kiện: consumer Pact test chỉ bắt lỗi khi interaction tương ứng được mô tả và test kích hoạt mã thực liên quan. Test một đường tạo đơn thành công không bảo đảm mọi nhánh lỗi, mọi kiểu dữ liệu hoặc mọi phiên bản provider đều được bao phủ.

## 11. Gắn Pact test với provider verification và Pact Broker

Tại thời điểm test consumer chạy thành công, Pact có thể ghi artifact JSON mô tả những interaction được kiểm tra. Một luồng CI/CD điển hình:

```mermaid
flowchart TD
    A["Build checkout-service"] --> B["Run consumer Pact tests<br/>client + codecs thực"]
    B --> C["Sinh Pact JSON"]
    C --> D["Publish lên Pact Broker<br/>consumer version"]
    D --> E["order-service lấy pact phù hợp"]
    E --> F["Provider verification<br/>provider state cô lập"]
    F --> G["Publish kết quả<br/>provider version"]
    G --> H["can-i-deploy theo môi trường"]
```

- Consumer publish pact theo commit/build version của chính mã đã chạy test.
- Provider chọn pact của consumer phù hợp, chạy verification trên provider build đang kiểm tra và công bố kết quả.
- Pact Broker hỗ trợ xem bằng chứng tương thích giữa các phiên bản đã ghi nhận; với thông tin triển khai phù hợp, pipeline có thể dùng `can-i-deploy` làm cổng phát hành.
- Nếu consumer đổi cách gửi request hoặc nhu cầu response, pact được tạo lại từ consumer code; provider cần verify kỳ vọng mới.
- Nếu provider đổi response và phá vỡ pact cũ, provider verification phải báo không tương thích trước khi triển khai.

Không nên kết luận chỉ vì file Pact được sinh là provider đã tương thích. Và nếu provider verification pass nhưng consumer test chạy bằng client thử nghiệm không phải client sản phẩm, bằng chứng phía consumer vẫn thiếu giá trị.

### Đối chiếu với Spring Cloud Contract

Với Spring Cloud Contract, hợp đồng có thể được viết bằng DSL, sinh provider test và stub. Consumer có thể dùng **Stub Runner** để khởi động stub, nhưng vẫn cần gọi **mã HTTP client thật** và để serializer/deserializer production chạy với stub. Nếu test chỉ hỏi stub trả JSON gì bằng một HTTP client riêng, nó cũng mắc đúng lỗi kiểm thử giả như Pact.

Sự khác nhau nằm ở cách tạo, lưu và chia sẻ contract: Pact thường sinh từ consumer test rồi publish Broker; Spring Cloud Contract thường quản lý DSL và sinh stub/provider test. Nguyên tắc kiểm tra đường đi thực của consumer vẫn giống nhau.

## 12. Bài thực hành: chủ động tạo lỗi để hiểu giá trị test

Trên một dự án Java/Spring mẫu có `OrderApiClient`, thiết lập các điều kiện sau:

1. Có một consumer Pact test cho `POST /v1/orders`, dùng đúng DTO, mapper và HTTP client production.
2. Pact mô tả request `product_code` (chuỗi), `quantity` (số nguyên), response 201 gồm `order_id` và `status = ACCEPTED`.
3. Test gọi `OrderApiClient.createOrder()`, assert DTO trả về.
4. Provider state (cho provider verification) mô tả điều kiện provider chấp nhận sản phẩm mẫu.

Sau đó lần lượt suy nghĩ về các thay đổi giả định:

**Trường hợp A — đổi tên request field:** bỏ `@JsonProperty("product_code")` nhưng giữ nguyên Pact. Pact phải phát hiện body request không khớp nếu mapper không tự áp dụng snake_case.

**Trường hợp B — đổi tên response field:** bỏ mapping `order_id` trong DTO và bảo đảm test assert `orderId`. Đường đọc response thực phải báo lỗi hoặc assertion thất bại khi trường bị bỏ qua.

**Trường hợp C — chỉ đổi dữ liệu động:** mock trả `order_id = ORD-99` thay vì `ORD-42`. Nếu client chỉ cần một chuỗi ID, có thể dùng matcher kiểu dữ liệu và assertion giá trị theo fixture tương ứng, không nên ràng buộc ID production luôn là ORD-42.

**Trường hợp D — status mới:** provider trả một trạng thái consumer chưa xử lý. Hãy xác định consumer sẽ parse thành công, dùng fallback hay từ chối; rồi chọn interaction để bảo vệ chính sách ấy.

**Trường hợp E — thêm field response:** provider thêm `internal_note`. Xác định `ObjectMapper` có bỏ qua field không biết theo chính sách ứng dụng hay không và điều này có phù hợp với yêu cầu tương thích tiến hóa API không.

Đây là các cách tự suy luận để thiết kế phạm vi kiểm thử; bài học này không yêu cầu thay đổi code của dự án thực hoặc chạy công cụ. Điều quan trọng là giải thích được **test nào sẽ fail, do thành phần nào và điều đó liên quan gì đến tích hợp**.

## 13. Checklist để đánh giá consumer Pact test

Trước khi công bố pact hoặc dựa vào kết quả test để chặn thay đổi phá vỡ tích hợp, hãy kiểm tra:

- Test gọi **method client/adapter của ứng dụng**, không tự tạo một HTTP request độc lập bằng dữ liệu hard-code.
- Request được sinh từ **DTO và serializer thực** dùng trong runtime.
- Cấu hình mapper, message converter, codec, annotation JSON và interceptor liên quan giống production.
- Base URL là dependency có thể thay sang Pact mock server mà không thay logic dựng path/query/header/body.
- Test kiểm tra **DTO/kết quả nghiệp vụ sau deserialization**, không chỉ so HTTP status hoặc đọc raw JSON bằng parser khác.
- Pact mô tả các trường và giá trị consumer thật sự cần, không khóa vô ích dữ liệu động.
- Có interaction cho những response lỗi, null/optional hoặc enum mà consumer buộc phải xử lý.
- Consumer test không truy cập implementation, database hay fixture nội bộ của provider.
- Provider verification chạy riêng trên provider thật và dùng provider state độc lập, có thể tái tạo.
- Pact, verification result và phiên bản dịch vụ được công bố nhất quán nếu dùng Pact Broker trong CI/CD.

**Kết luận:** Pact consumer test có ý nghĩa khi nó kiểm tra đúng đoạn code sẽ chạy trong sản phẩm: từ DTO gửi đi, serializer, HTTP client, đến deserializer và cách consumer sử dụng dữ liệu nhận về. Pact mock server giúp cô lập provider; Pact Broker và provider verification nối bằng chứng đó với phía cung cấp dịch vụ. Làm đúng ranh giới này giúp phát hiện sai lệch tích hợp sớm mà không phụ thuộc môi trường dùng chung, đồng thời tạo cơ sở tin cậy để các dịch vụ Java/Spring triển khai độc lập.

