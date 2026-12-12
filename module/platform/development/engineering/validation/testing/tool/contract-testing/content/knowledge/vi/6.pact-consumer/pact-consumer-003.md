# Vai trò của @PactConsumerTest, @Pact và @PactTestFor

Một bài kiểm thử hợp đồng phía consumer phải trả lời ba câu hỏi: **đang kiểm thử client nào**, **client kỳ vọng provider trao đổi request/response ra sao**, và **test nào sẽ thực sự gọi mock provider để chứng minh kỳ vọng đó**. Trong Java/Spring với Pact JVM và JUnit 5, những khái niệm này xuất hiện gần các tên `@PactConsumerTest`, `@Pact`, `@PactTestFor` và `PactConsumerTestExt`. Nếu không phân biệt vai trò, nhóm có thể tạo được một tệp Pact nhưng test client không hề gửi request, hoặc chạy test xanh với mock mà lầm tưởng provider thật đã được xác minh.

Bài học thuộc phần **Pact consumer**. Ta sẽ dùng một ví dụ `checkout-service` gọi `catalog-api` để thấy rõ phần thiết lập môi trường test, phần định nghĩa interaction và phần gắn interaction với ca test. Tiếp đó là cách đọc artifact, quản lý các kịch bản, provider state, phát hiện breaking change và nối kết với Pact Broker/CI/CD. Các đoạn mã dùng **Pact JVM JUnit 5** làm mẫu; tên class/package có thể khác theo phiên bản thư viện mà dự án đã ghim.

## 1. Nhìn đúng ba tầng trách nhiệm

Trong một consumer Pact test, ba loại công việc khác nhau phối hợp với nhau:

| Tầng | Công việc | Thành phần thường gặp trong Pact JVM/JUnit 5 |
|---|---|---|
| **Khởi tạo môi trường** | Kích hoạt tích hợp Pact với JUnit, tạo mock server, quản lý vòng đời interaction | `@ExtendWith(PactConsumerTestExt.class)` |
| **Định nghĩa hợp đồng** | Mô tả provider state, HTTP request dự kiến, HTTP response cần thiết | Phương thức mang `@Pact` và Pact DSL |
| **Liên kết và thực thi** | Chọn interaction hoặc phương thức Pact cho bài test, gắn provider với mock server, kiểm tra client thật | `@PactTestFor` và `@Test` |

Tên `@PactConsumerTest` dễ xuất hiện trong cách mô tả chung về consumer contract test hoặc ở một phiên bản/thư viện tích hợp cụ thể. **Không nên tự suy luận rằng mọi dự án có dependency Pact JVM JUnit 5 đều cung cấp annotation đúng tên này.** Cách kích hoạt tích hợp JUnit 5 dùng phổ biến và được minh họa xuyên suốt bài là `@ExtendWith(PactConsumerTestExt.class)`. Nếu dự án đang dùng một annotation `@PactConsumerTest`, cần kiểm tra package, phiên bản và chức năng khai báo của nó trước khi coi nó là tên thay thế cho extension; nếu đó là annotation tổng hợp đăng ký Pact extension, nó chỉ đảm nhiệm tầng **thiết lập**, không thay thế `@Pact` hay `@PactTestFor`.

Như vậy, không thể hiểu ba cái tên trong tiêu đề là ba thao tác hoán đổi cho nhau. Mô hình đúng là **khởi tạo test → định nghĩa contract → chạy client đối chiếu contract**.

```mermaid
flowchart TD
    A["JUnit 5 + PactConsumerTestExt"] --> B["Tìm phương thức @Pact"]
    B --> C["Tạo interaction bằng Pact DSL"]
    C --> D["@PactTestFor chọn interaction và khởi động mock"]
    D --> E["Test dùng HTTP client thật gọi mock server"]
    E --> F{"Request có khớp interaction?"}
    F -->|Không| G["Consumer test thất bại"]
    F -->|Có| H["Mock trả response đã mô tả"]
    H --> I["Kiểm tra client xử lý response"]
    I --> J["Ghi Pact artifact nếu test đạt"]
```

Các bước trong sơ đồ thể hiện quan hệ logic; thời điểm thực tế Pact viết artifact và kiểm tra tương tác còn phụ thuộc vào lifecycle và phiên bản plugin được sử dụng.

## 2. Làm rõ @PactConsumerTest và PactConsumerTestExt

### 2.1. Đâu là cấu hình JUnit 5 cần có?

Trong ví dụ Pact JVM/JUnit 5 được dùng rộng rãi, class test đăng ký extension của JUnit Jupiter:

```java
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(PactConsumerTestExt.class)
class CheckoutCatalogPactTest {
    // Các phương thức @Pact và @Test đặt ở đây.
}
```

`PactConsumerTestExt` là **JUnit 5 extension**: tích hợp việc chuẩn bị Pact mock server, nhận metadata từ các annotation, cung cấp `MockServer` cho test và kiểm tra rằng các tương tác kỳ vọng đã được sử dụng đúng. `@ExtendWith` là annotation của **JUnit Jupiter**, không phải `@Pact`.

Vì vậy, trong cấu hình trên, thành phần “khởi động consumer Pact test” không nằm ở một phương thức `@Test` đơn lẻ mà ở extension đã đăng ký. Nếu quên `@ExtendWith(PactConsumerTestExt.class)` và không có cơ chế đăng ký tương đương, JUnit sẽ không tự nhiên có Pact mock server/parameter resolver để tiêm `MockServer` vào ca test.

### 2.2. Vậy @PactConsumerTest là gì?

Không nên copy một ví dụ chỉ có:

```java
@PactConsumerTest
class SomeConsumerTest { /* ... */ }
```

rồi giả định mã biên dịch được trên mọi phiên bản `au.com.dius.pact.consumer:junit5`. Tên này phải được đối chiếu với **import và API thực tế** của project. Có hai tình huống cần phân biệt:

1. **`@PactConsumerTest` được cung cấp bởi thư viện hoặc một meta-annotation của dự án.** Khi đó phải xem nó đăng ký extension gì, có cấu hình provider/mock server không, có xung đột với `@ExtendWith` hay không. Vai trò có thể là một cách gói gọn thiết lập test.
2. **`@PactConsumerTest` chỉ là tên người viết tài liệu dùng để nói về loại test, hoặc không có trong dependency đã chọn.** Khi đó dùng `@ExtendWith(PactConsumerTestExt.class)` theo API JUnit 5 thực sự có sẵn, thay vì tự tạo annotation theo suy đoán.

Điểm không đổi giữa các trường hợp là **phần chuẩn bị test không định nghĩa request/response nghiệp vụ**. Request và response phải nằm trong Pact DSL; hành vi client phải được kiểm tra trong test JUnit.

Cách diễn đạt này cũng giúp phân biệt Pact với Spring Cloud Contract: SCC thường sinh provider tests và stub artifact từ DSL; còn ở ví dụ Pact consumer JUnit 5, extension dựng mock server cho các interaction do mã consumer test mô tả.

## 3. @Pact: khai báo tương tác mà consumer thật sự cần

`@Pact` thường gắn trên một **factory method** trả về một đối tượng hợp đồng, chẳng hạn `RequestResponsePact` đối với HTTP interaction. Pact DSL sẽ mô tả:

- **Given:** trạng thái dữ liệu cần tồn tại ở provider khi xác minh sau này.
- **Upon receiving:** mô tả tình huống giao tiếp theo góc nhìn consumer.
- **Request:** HTTP method, path, query, headers và body mà consumer gửi.
- **Response:** status, headers và body mà consumer cần đọc.

Ví dụ:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact pricedProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-42 is available with a price")
        .uponReceiving("checkout requests a priced product")
            .method("GET")
            .path("/products/sku-42")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("sku", "sku-42")
                .object("price")
                    .decimalType("amount", 89.90)
                    .stringValue("currency", "USD")
                .closeObject())
        .toPact();
}
```

Giải thích:

1. `@Pact(consumer = "checkout-service")` ghi danh tính consumer logic. Đây không phải version build hay tên JUnit test class.
2. `pricedProduct` là tên phương thức Java tạo contract; `@PactTestFor` có thể tham chiếu chính xác tới tên này.
3. `given("product sku-42 is available with a price")` đặt tên **provider state**. Nó **không tự seed database** trong consumer test.
4. `uponReceiving(...)` giúp người đọc kết quả kiểm thử biết interaction đang bảo vệ hành vi nào.
5. `method`, `path` và `headers` mô tả request mà client phải phát ra.
6. `willRespondWith` định nghĩa phản hồi của mock provider; provider thật sẽ phải đáp ứng mô tả này ở bước verification.
7. `stringType` và `decimalType` cho phép dùng kiểu dữ liệu làm điều kiện khớp; `stringValue("currency", "USD")` khóa giá trị nghiệp vụ khi consumer cần USD.

`@Pact` **không chạy HTTP request**. Nó chỉ tạo một định nghĩa interaction để extension/mock server sử dụng. Nếu chỉ viết một phương thức `@Pact` rồi không có consumer test gọi client thực, chưa có bằng chứng rằng consumer gửi đúng request hay xử lý response đúng.

### 3.1. Matcher không nên chặt hoặc lỏng quá mức

Giả sử provider trả thêm `name` và `imageUrl`. Nếu checkout chỉ dùng `sku` và `price`, contract không cần bắt buộc mọi trường đó. Pact response matching thông thường chấp nhận key bổ sung trong object khi các trường được mô tả vẫn khớp.

Ngược lại, nếu checkout phải rẽ nhánh theo `currency = "USD"`, matcher chỉ yêu cầu `currency` là một chuỗi bất kỳ có thể quá lỏng. Cần phân biệt:

| Consumer thật sự cần | Ví dụ kỳ vọng | Cách thiết kế |
|---|---|---|
| SKU có kiểu chuỗi | `sku: "sku-42"` | Matcher kiểu string |
| Giá có kiểu số JSON | `price.amount: 89.90` | Matcher numeric/decimal phù hợp |
| Đơn vị tiền phải là USD | `price.currency: "USD"` | Matcher giá trị chính xác |
| Tên sản phẩm chỉ dùng để hiển thị | `name: "Coffee Grinder"` | Matcher kiểu string nếu consumer cần trường |
| Trường ảnh không được consumer sử dụng | `imageUrl` | Không buộc vào pact chỉ vì provider có trả |

Mục đích của `@Pact` là mã hóa **nhu cầu tích hợp của consumer**, không chụp lại toàn bộ JSON của provider.

### 3.2. Một @Pact có thể có nhiều interaction?

Pact DSL có thể mô tả nhiều tương tác theo API được thư viện hỗ trợ, còn một cặp consumer-provider có thể có nhiều phương thức `@Pact` được test riêng rồi hợp nhất vào artifact hợp đồng của cặp. Trong thực hành JUnit 5, việc tổ chức **một phương thức `@Pact` cho một tình huống nghiệp vụ rõ ràng** thường giúp liên kết test và debug dễ hơn.

Ví dụ `pricedProduct` cho `200` và `missingProduct` cho `404`. Đừng đặt cả hai cùng tên method hoặc dùng chung mô tả mơ hồ `GET product` khi kỳ vọng khác nhau.

## 4. @PactTestFor: gắn provider, phương thức hợp đồng và test

`@PactTestFor` là annotation của tích hợp Pact JUnit 5, dùng để **cấu hình test gắn với provider/interaction**. Nó có thể được đặt ở class hoặc phương thức test tùy nhu cầu và phiên bản.

Ví dụ cấp class:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {
    // ...
}
```

`providerName = "catalog-api"` cho biết danh tính provider mà test làm việc cùng. Khi viết nhiều tương tác cho cùng provider, định danh cấp class giúp tránh lặp.

Ví dụ cấp method:

```java
@Test
@PactTestFor(pactMethod = "pricedProduct")
void checkoutCanReadPrice(MockServer mockServer) {
    // Dùng URL của mockServer để gọi client thật.
}
```

Ở đây, `pactMethod` trỏ đến **tên phương thức Java** `pricedProduct` có `@Pact`; không trỏ đến chuỗi `uponReceiving`, provider state, tên endpoint hoặc tên file Pact. Extension dùng thông tin này để tìm interaction cần phục vụ cho test.

### 4.1. Vì sao phải đúng tên pactMethod?

Giả sử factory method được đổi thành `productPriceAvailable` nhưng test vẫn viết:

```java
@PactTestFor(pactMethod = "pricedProduct")
```

Khi đó, tích hợp Pact không tìm thấy phương thức hợp đồng đã khai báo, hoặc không liên kết được test với Pact mong muốn. Đây là lỗi cấu hình test, không phải bằng chứng provider phá vỡ contract. Khi refactor tên phương thức `@Pact`, phải cập nhật tham chiếu `pactMethod` tương ứng.

### 4.2. Cấu hình port, host và target

`@PactTestFor` còn có các tùy chọn liên quan tới mock provider như cổng hoặc hostname (tùy phiên bản Pact JVM). Trong ví dụ thông thường, **không cần khóa cứng port**: Pact có thể khởi tạo mock server ở cổng phù hợp và cung cấp URL qua tham số `MockServer`.

Nên viết client sử dụng URL được tiêm vào test thay vì hardcode `http://localhost:8080`. Cổng cố định dễ gây xung đột khi chạy song song CI và có nguy cơ test gọi nhầm server thật.

Một số test phức tạp có nhiều provider hoặc kiểu target khác; khi đó phải cấu hình cụ thể theo API Pact version của dự án. Không nên sao chép các tham số annotation từ bản tutorial khác mà chưa kiểm tra chúng có được hỗ trợ trong dependency đang dùng.

## 5. Ví dụ hoàn chỉnh: ghép extension, @Pact và @PactTestFor

Sau đây là ví dụ nhất quán cho client Spring `RestClient`. Các import được lược bỏ để tập trung vào vòng đời Pact; ví dụ yêu cầu JUnit Jupiter, Pact JVM consumer JUnit 5 và Spring phiên bản có `RestClient`.

**Mã client cần kiểm thử:**

```java
record PriceDto(BigDecimal amount, String currency) {}

record ProductDto(String sku, PriceDto price) {}

final class CatalogClient {
    private final RestClient restClient;

    CatalogClient(RestClient restClient) {
        this.restClient = restClient;
    }

    ProductDto findProduct(String sku) {
        return restClient.get()
            .uri("/products/{sku}", sku)
            .header("Accept", "application/json")
            .retrieve()
            .body(ProductDto.class);
    }
}
```

**Consumer contract test:**

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 is available with a price")
            .uponReceiving("checkout requests a priced product")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "USD")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void checkoutCanReadPrice(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        CatalogClient client = new CatalogClient(restClient);
        ProductDto product = client.findProduct("sku-42");

        assertNotNull(product);
        assertEquals("sku-42", product.sku());
        assertNotNull(product.price());
        assertEquals("USD", product.price().currency());
        assertTrue(product.price().amount().compareTo(BigDecimal.ZERO) > 0);
    }
}
```

Cách đọc:

1. **`@ExtendWith(PactConsumerTestExt.class)`** đăng ký extension để test được Pact phục vụ.
2. **`@PactTestFor(providerName = "catalog-api")`** đặt danh tính provider được mock.
3. **`@Pact(consumer = "checkout-service")`** gắn danh tính consumer vào định nghĩa pact.
4. **`pricedProduct`** mô tả request/response mà provider mock cần chấp nhận và trả lại.
5. **`@Test`** là annotation để JUnit chạy ca kiểm thử.
6. **`@PactTestFor(pactMethod = "pricedProduct")`** chọn đúng factory method tạo tương tác cho ca test.
7. **`MockServer`** chứa URL mock được Pact tạo, chuyển vào `RestClient` mà ứng dụng sử dụng.
8. **Các assertion** xác minh mã client giải mã và sử dụng response như mong đợi.

Trong một dự án thật, client cần xử lý lỗi và DTO nullability tương ứng nghiệp vụ. Code trên cố tình chỉ tập trung vào nhánh thành công. Thao tác với API Pact có thể thay đổi nhẹ giữa các phiên bản; nên ghim phiên bản dependency nhất quán trong toàn bộ pipeline thay vì dùng bản mới nhất không xác định.

### 5.1. Điều gì thực sự làm test thất bại?

Consumer test có thể thất bại nếu:

- Client gọi `/product/sku-42` thay vì `/products/sku-42`.
- Client dùng HTTP `POST` thay vì `GET`.
- Client bỏ header bắt buộc mà pact đã mô tả.
- Client dùng URL provider thật, không phải `mockServer.getUrl()`, nên Pact không nhận được request kỳ vọng.
- Client không giải mã đúng `price` là object hoặc gặp lỗi khi chuyển JSON number thành `BigDecimal`.
- Assertion nhận giá trị khác kỳ vọng, ví dụ `currency` không phải `USD`.
- Test không gọi bất kỳ request nào trong khi Pact mong đợi một interaction.

Các lỗi đó chủ yếu là bằng chứng **consumer không thực hiện đúng hợp đồng đã viết**, không phải bằng chứng trực tiếp về chất lượng provider thật. Provider verification diễn ra trong pipeline khác.

## 6. Đọc vòng đời từ chạy test đến sinh tệp Pact

Trong một chạy consumer test tiêu biểu:

```text
JUnit Jupiter
  |
  +-- PactConsumerTestExt: khởi tạo cấu hình mock
  |
  +-- @Pact: xây dựng interaction kỳ vọng
  |
  +-- @PactTestFor: liên kết provider và pactMethod
  |
  +-- @Test: gọi client thật tới mockServer.getUrl()
  |
  +-- Mock: đối chiếu request, trả response theo pact
  |
  +-- JUnit assertions: kiểm tra behavior của client
  |
  +-- Pact integration: xác nhận interaction và ghi pact artifact
```

Một tệp Pact điển hình có tên dựa trên cặp participant, ví dụ:

```text
target/pacts/checkout-service-catalog-api.json
```

Thư mục thực tế phụ thuộc build tool và cấu hình output directory. Với Gradle, dự án có thể cấu hình output khác; đừng suy ra đường dẫn luôn là `target/pacts`. Nội dung JSON Pact lưu consumer, provider, interactions và metadata định dạng/phiên bản Pact specification.

Tệp Pact là **artifact hợp đồng**, không phải file Java source và không phải stub được sinh từ SCC. Consumer CI cần publish artifact này cùng version consumer nếu muốn provider CI và Pact Broker dùng nó.

### 6.1. Test đạt nhưng không thấy file Pact

Các nguyên nhân thường gặp:

- Chưa bật extension hoặc cấu hình Pact không đúng.
- Chưa có test nào thực sự dùng phương thức `@Pact`.
- Test fail trước khi hoàn thành tương tác với mock.
- Artifact nằm ở thư mục output khác với chỗ đang tìm.
- CI chỉ upload junit report, không thu thập thư mục Pact output.
- Quyền ghi file hoặc cấu hình chạy song song gây lỗi.

Cần xem test log và cấu hình output Pact theo phiên bản thư viện; không nên tự tạo một file JSON mẫu rồi coi đó là artifact đã được sinh từ consumer test thành công.

## 7. Nhiều tương tác: @Pact và @PactTestFor phải ánh xạ chính xác

Một client không chỉ gặp trường hợp thành công. Với `GET /products/{sku}`, có thể có:

| Tình huống | Factory method có `@Pact` | Test method dùng `@PactTestFor` | Kết quả kỳ vọng |
|---|---|---|---|
| Sản phẩm có giá | `pricedProduct` | `pactMethod = "pricedProduct"` | `200` + giá/currency |
| Không tìm thấy SKU | `missingProduct` | `pactMethod = "missingProduct"` | `404` + mã lỗi |
| Hệ thống tạm quá tải | `serviceUnavailable` | `pactMethod = "serviceUnavailable"` | `503` hoặc hợp đồng lỗi đã chốt |

Ví dụ phương thức thứ hai:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-missing does not exist")
        .uponReceiving("checkout requests a missing product")
            .method("GET")
            .path("/products/sku-missing")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "PRODUCT_NOT_FOUND"))
        .toPact();
}

@Test
@PactTestFor(pactMethod = "missingProduct")
void checkoutHandlesMissingProduct(MockServer mockServer) {
    CatalogClient client = new CatalogClient(
        RestClient.builder().baseUrl(mockServer.getUrl()).build()
    );

    assertThrows(HttpClientErrorException.NotFound.class,
                 () -> client.findProduct("sku-missing"));
}
```

Với `RestClient` mặc định, `retrieve()` ném exception cho HTTP 4xx/5xx; test phía consumer có thể assert exception như ở đây. Nếu client của ứng dụng chuyển lỗi thành một kiểu domain riêng, cần kiểm tra kiểu domain đó thay vì ném exception mặc định.

Quan trọng là không dùng một phương thức `@Pact` duy nhất cho nhiều ca test mà vô tình làm Pact báo thiếu request hoặc kết quả không xác định. Mỗi test nên liên kết đúng tình huống. Pact thường gộp các interactions đã sử dụng cho cùng cặp participant vào artifact, nhưng quy tắc ghi/merge cần được xem theo phiên bản để tránh test song song ghi đè artifact.

## 8. Provider state: tên trong @Pact sẽ được dùng ở bước khác

`given("product sku-42 is available with a price")` **không yêu cầu consumer test có database sản phẩm thật**. Nó ghi một điều kiện mà provider cần chuẩn bị khi verify sau này.

Ở phía provider Spring Boot, tương ứng có thể có:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogProviderPactTest {

    @Autowired
    ProductRepository products;

    @State("product sku-42 is available with a price")
    void productWithPrice() {
        // Chỉ dùng database kiểm thử đã cô lập.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "USD"));
    }

    // @TestTemplate + PactVerificationInvocationContextProvider
    // và HttpTestTarget phải được cấu hình để gọi provider thật.
}
```

`productFixture(...)` là hàm fixture minh họa của dự án. Đây là **provider-side verification**, không phải consumer test sử dụng `@PactTestFor` như ở phần trước.

Phân biệt:

- `@Pact` phía consumer: ghi tên provider state và interaction vào Pact.
- `@State` phía provider: đáp ứng tên đó bằng cách thiết lập dữ liệu/điều kiện trước khi verifier gọi ứng dụng thật.
- `@Provider` và `@PactBroker`: chỉ định provider identity và nguồn Pact cho bài kiểm chứng provider.
- `@TestTemplate` cùng `PactVerificationInvocationContextProvider`: cho phép JUnit chạy các interaction được tải về.

Nếu consumer yêu cầu `given("product sku-42 is available with a price")` mà provider không có handler tương ứng, verifier không có điều kiện cần thiết để xác minh đúng. Cần giữ chuỗi state nhất quán hoặc dùng state parameters theo API được hỗ trợ để tránh tạo vô số tên state chỉ khác ID.

Provider state phải tự chạy độc lập, reset dữ liệu và không chạm vào production. Một database chia sẻ giữa nhiều verification hoặc phụ thuộc clock thực có thể làm kết quả bất định.

## 9. Cách tên consumer/provider ảnh hưởng Pact Broker

Pact Broker nhận diện participant theo tên logic:

```text
consumer: checkout-service
provider: catalog-api
```

Vì thế, nếu `@Pact` khai báo consumer `checkout-service` nhưng pipeline publish bằng version của một ứng dụng khác, ma trận tương thích bị hiểu sai. Nếu `@PactTestFor(providerName = "catalog-api")` nhưng provider verification sử dụng `@Provider("catalog-service")`, chúng có thể bị coi là hai participant khác nhau.

Tên phải giữ nhất quán giữa:

1. `@Pact(consumer = "...")` trong consumer test.
2. `@PactTestFor(providerName = "...")` hoặc provider metadata được dùng để tạo pact.
3. `@Provider("...")` trong provider verification.
4. Tên participant được truyền vào CLI/API Pact Broker.
5. Version và môi trường được gắn vào đúng ứng dụng trong pipeline.

Không thêm `-staging`, `-v2` hoặc port vào tên participant chỉ vì thay đổi môi trường hoặc phát hành version mới. Theo dõi environment, branch, version tách biệt với identity.

### 9.1. Từ artifact đến can-i-deploy

Quy trình điển hình:

```mermaid
sequenceDiagram
    participant CC as Consumer CI
    participant BR as Pact Broker
    participant PC as Provider CI
    participant DP as Deploy CI
    CC->>CC: Chạy @Pact + @PactTestFor
    CC->>BR: Publish pact + consumer SHA
    PC->>BR: Tải pact còn hiệu lực
    PC->>PC: Chuẩn bị @State và verify provider
    PC->>BR: Publish verification + provider SHA
    DP->>BR: can-i-deploy theo participant, version, environment
    BR-->>DP: Bằng chứng tương thích
```

Khi provider chuẩn bị deploy, một lệnh điển hình là:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Sau triển khai thành công, pipeline cần ghi nhận deployment vào Broker. Nếu chỉ chạy consumer test mà không publish Pact, hoặc provider không publish verification result và deployment, Broker không có đủ bằng chứng cho cổng tương thích.

`@Pact` và `@PactTestFor` vì thế là **đầu pipeline**, không phải toàn bộ contract-testing lifecycle.

## 10. So với Spring Cloud Contract: tránh nhầm mục đích

Một dự án Spring có thể dùng **Spring Cloud Contract** thay vì Pact hoặc kết hợp có kiểm soát ở các ranh giới khác nhau. Vai trò của chúng khác nhau:

| Đối tượng | Pact consumer JUnit 5 | Spring Cloud Contract |
|---|---|---|
| Khai báo kỳ vọng | `@Pact` + Pact DSL trong consumer test | Groovy/YAML contract DSL theo nguồn hợp đồng đã chọn |
| Tích hợp với test runner | `PactConsumerTestExt` + JUnit Jupiter | Plugin Verifier sinh provider tests, test framework tương ứng |
| Nơi consumer gọi mock/stub | Pact mock server chạy theo interaction | Stub Runner dùng stub mappings/artifacts đã được sinh |
| Chọn hợp đồng cho bài test | `@PactTestFor(pactMethod = "...")` | Cấu hình stub artifact và client integration test |
| Kiểm chứng provider | Pact provider verifier + state handlers | Generated provider tests từ SCC DSL |
| Quản lý bằng chứng version | Pact Broker có compatibility matrix | Chủ yếu qua Git, CI và versioned stub artifacts; không mặc định có ma trận giống Broker |

Đừng tìm một annotation `@PactTestFor` tương đương trong SCC chỉ vì cả hai đều dùng Spring và mock HTTP. Việc consumer gọi stub, provider sinh test và dữ liệu được xác minh được cấu hình theo cơ chế riêng của mỗi công cụ.

## 11. Những lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `MockServer` không được inject | Thiếu Pact JUnit 5 extension, sai phiên bản hoặc annotation test chưa kích hoạt | Đăng ký `@ExtendWith(PactConsumerTestExt.class)` và kiểm tra dependency |
| Compiler không tìm thấy `@PactConsumerTest` | Tutorial dùng tên khác hoặc API không có trong dependency | Đối chiếu package/version; dùng PactConsumerTestExt với JUnit 5 khi phù hợp |
| Pact báo không tìm thấy method | `pactMethod` không khớp tên factory method `@Pact` | Đổi tham chiếu hoặc tên method cho nhất quán |
| Provider mock báo request không khớp | Sai method/path/query/headers/body | So sánh HTTP request thực tế với contract DSL |
| Consumer test xanh nhưng không có request | Test đang gọi mock khác hoặc không kích hoạt tương tác bắt buộc | Đưa client thật gọi `MockServer.getUrl()` và kiểm tra log Pact |
| Test pass nhưng provider production lỗi | Mới kiểm thử consumer với mock, chưa verify provider thật | Chạy provider verification và publish kết quả |
| Provider verification báo state không tìm thấy | Tên `given(...)` không khớp `@State(...)` | Thống nhất tên state; cô lập fixture |
| Test CI fail do port bận | Khóa cứng port mock | Dùng port được Pact cung cấp nếu có thể |
| Không xuất hiện Pact file | Output directory khác, test không hoàn tất hoặc pipeline không thu artifact | Kiểm tra cấu hình Pact output và kết quả chạy test |
| Broker thiếu bằng chứng | Pact/result/deployment không được publish đúng participant/version | Kiểm tra CI metadata, selectors và release records |
| Test quá dễ pass | Matcher lỏng, không kiểm tra hành vi consumer thật | Bổ sung assertion và matcher cho đúng field quan trọng |
| Test giòn khi provider thêm field | Contract khóa response không cần thiết hoặc DTO từ chối trường lạ | Chỉ mô tả phần consumer sử dụng; test JSON deserialization riêng |

### 11.1. Không đánh đồng “tạo Pact” với “đã xác minh hợp đồng”

Một số quy trình sinh được `checkout-service-catalog-api.json` nhưng không hề kiểm tra phía provider. Đây chỉ là **yêu cầu do consumer công bố**. Một số quy trình khác xác minh được provider với Pact nhưng không theo dõi consumer version đang chạy ở production. Đây là **bằng chứng chưa đủ ngữ cảnh triển khai**. Chỉ khi test, version và deployment được kết nối đúng, nhóm mới có căn cứ để đánh giá thay đổi phá vỡ tích hợp trước khi phát hành.

## 12. Bài tập: xác định annotation nào đang sai chỗ

Xem đoạn code minh họa có lỗi:

```java
@PactTestFor(providerName = "catalog-api")
class BrokenTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        // Tạo contract cho GET /products/sku-42.
        return /* Pact DSL */;
    }

    @Test
    @PactTestFor(pactMethod = "findProduct")
    void verify(MockServer server) {
        // Giả sử code lại gọi http://localhost:8080.
    }
}
```

Có ba vấn đề độc lập:

1. **Thiếu cơ chế đăng ký extension:** không có `@ExtendWith(PactConsumerTestExt.class)` hay cấu hình tương đương thì Pact JUnit 5 không tự được kích hoạt.
2. **`pactMethod` sai tên:** `findProduct` không phải factory method `pricedProduct`.
3. **Không dùng mock server của Pact:** HTTP client gọi `localhost:8080` thay vì `server.getUrl()` nên mock không nhận request và test có thể gọi nhầm ứng dụng khác.

Cách sửa:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CorrectlyWiredTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        // Trả về Pact DSL đầy đủ như ví dụ phía trên.
        return /* Pact DSL */;
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void verify(MockServer server) {
        // Tạo client thật với baseUrl = server.getUrl().
        // Gọi client.findProduct("sku-42") và kiểm tra response.
    }
}
```

Hai block cuối là **mã khung phục vụ phân tích**, không phải ví dụ có thể compile trực tiếp vì phần return được lược bỏ. Ví dụ có tương tác và HTTP client cụ thể đã được cung cấp ở mục 5.

## 13. Checklist viết Pact consumer test

- [ ] Dự án dùng đúng dependency Pact JVM JUnit 5 và JUnit Jupiter.
- [ ] Đã đăng ký `PactConsumerTestExt` bằng `@ExtendWith` hoặc cơ chế thực tế tương đương đã xác định.
- [ ] Không giả định `@PactConsumerTest` là annotation được mọi phiên bản cung cấp; kiểm tra import nếu dự án sử dụng tên này.
- [ ] `@Pact` nằm trên phương thức tạo Pact DSL hợp lệ và gắn consumer identity chính xác.
- [ ] `@PactTestFor` khai báo đúng provider identity và `pactMethod` của ca test.
- [ ] JUnit `@Test` thực sự chạy HTTP client ứng dụng với URL do `MockServer` cung cấp.
- [ ] Request matcher kiểm tra method, path, query, headers và body thực sự cần thiết.
- [ ] Response matcher kiểm tra các field/kiểu/giá trị mà consumer phụ thuộc; tránh ràng buộc field không sử dụng.
- [ ] Các trạng thái thành công và lỗi được biểu diễn bằng interaction rõ ràng, có test riêng nếu hành vi khác nhau.
- [ ] Tên provider state trong `given(...)` được provider-side `@State(...)` nhận diện khi verification.
- [ ] Provider fixture độc lập, dữ liệu có thể tái tạo và không ảnh hưởng production.
- [ ] Consumer CI thu và publish tệp Pact với version bất biến.
- [ ] Provider CI verify Pact trên build thật và publish result với provider version bất biến.
- [ ] Pact Broker có thông tin deployment/release để `can-i-deploy` đánh giá đúng môi trường.
- [ ] Không xem consumer mock test pass là bằng chứng provider thật tương thích nếu chưa chạy verification.

## Kết luận

Trong Pact JVM/JUnit 5, **`@Pact` mô tả điều consumer cần**, **`@PactTestFor` nối ca kiểm thử với provider và phương thức tạo hợp đồng**, còn **`PactConsumerTestExt` được đăng ký qua `@ExtendWith` để kích hoạt môi trường consumer contract test**. Với tên `@PactConsumerTest`, cần xác định chính xác nó thuộc package và phiên bản nào, có phải annotation tổng hợp của dự án hay không, thay vì mặc nhiên xem nó là thành phần bắt buộc trong mọi cấu hình JUnit 5.

Khi ba tầng trách nhiệm được thiết lập rõ, consumer test không chỉ tạo một tệp JSON Pact: nó dùng **client thật** gửi request vào mock provider và kiểm tra cách xử lý response. Provider verification sau đó chạy cùng hợp đồng trên ứng dụng thật, còn Pact Broker kết nối các bằng chứng với version và môi trường. Đây mới là nền tảng để tự động hóa contract testing Java/Spring trong CI/CD và phát hiện breaking change trước khi triển khai.

