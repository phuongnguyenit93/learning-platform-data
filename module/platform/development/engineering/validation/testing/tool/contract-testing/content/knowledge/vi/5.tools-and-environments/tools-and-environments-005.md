# So sánh quy trình Pact với Spring Cloud Contract

Khi một nhóm phát triển Java/Spring muốn ngăn thay đổi API phá vỡ các hệ thống tích hợp, hai lựa chọn thường gặp là **Pact** và **Spring Cloud Contract (SCC)**. Cả hai đều giúp biến kỳ vọng giữa consumer và provider thành kiểm thử tự động, nhưng cách tạo hợp đồng, truyền đạt kỳ vọng và lưu bằng chứng tương thích khác nhau. Chọn công cụ chỉ vì cả hai đều có thể “mock API” sẽ bỏ lỡ điểm quan trọng nhất: **ai xác định hợp đồng, ai thực thi kiểm chứng, và dựa vào đâu để quyết định được phép triển khai?**

Bài học thuộc chương **Công cụ và môi trường** của module thực hành contract testing. Nội dung so sánh một quy trình trọn vẹn cho Java/Spring: consumer viết interaction, provider xác minh hợp đồng, sinh và dùng stub, cô lập dữ liệu, phát hiện breaking change, quản lý phiên bản và kết nối CI/CD. Trọng tâm là hiểu sự khác biệt để tổ chức luồng làm việc đúng, không xem Pact và SCC là hai bộ thư viện hoán đổi tương đương.

## 1. Bài toán chung: consumer cần một phần hành vi của provider

Giả sử hệ thống có hai ứng dụng độc lập:

- `checkout-service`: consumer gọi HTTP API để lấy thông tin giá trước khi chốt đơn hàng.
- `catalog-api`: provider Spring Boot trả dữ liệu sản phẩm và giá bán.

Consumer gọi:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Response đang được kỳ vọng:

```json
{
  "sku": "sku-42",
  "name": "Coffee Grinder",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  },
  "available": true
}
```

Mã checkout thực ra chỉ sử dụng `sku`, `price.amount` và `price.currency`. Nếu provider đổi `price` từ object sang string, consumer có thể bị lỗi; nếu provider chỉ bổ sung `imageUrl` thì consumer có thể vẫn hoạt động. Để phát hiện thay đổi phá vỡ tích hợp mà không dựng cả hệ thống trong mỗi lần build, ta cần hai bằng chứng:

1. **Consumer-side test:** mã consumer có thể tạo request và đọc response đúng với kỳ vọng đã mô tả.
2. **Provider-side verification:** bản build provider thật có thể tạo response đáp ứng kỳ vọng đó trong điều kiện dữ liệu tương ứng.

Pact và Spring Cloud Contract đều đóng góp vào việc tạo hai loại bằng chứng, nhưng khác nhau về đường đi của hợp đồng và cơ chế phân phối artifact.

## 2. Bảng tổng quan: điểm giống và khác

| Khía cạnh | Pact và Pact Broker | Spring Cloud Contract |
|---|---|---|
| Trọng tâm thường gặp | Consumer-driven contract: consumer thể hiện phần API mình thực sự sử dụng | Contract-first hoặc producer-/consumer-driven tùy cách tổ chức; phổ biến là contract DSL dẫn dắt provider verification và sinh stub |
| Nguồn hợp đồng | Test phía consumer tạo tệp Pact mô tả interaction | DSL Groovy/YAML/định dạng được hỗ trợ, thường nằm ở repository provider hoặc repository hợp đồng riêng |
| Kiểm thử phía consumer | Chạy client thật với mock provider do Pact tạo | Chạy client với stub được sinh/phân phối từ contract, thường qua Stub Runner |
| Kiểm chứng provider | Provider verifier chạy interaction từ Pact trên ứng dụng thật và report kết quả | Plugin Verifier sinh test từ contract; generated tests chạy trên ứng dụng provider |
| Trao đổi artifact | Pact file, thường publish vào Pact Broker | Contract definitions và stub JAR/WireMock mappings, thường publish qua Maven repository |
| Quản lý bằng chứng version | Pact Broker lưu contract version, verification result, branch và thông tin môi trường | Thường dựa vào repository, artifact coordinates, Git/CI và quy ước tổ chức; không mặc định có ma trận giống Pact Broker |
| Cổng triển khai | `can-i-deploy` dựa trên các bằng chứng mà Broker biết | Thường tự xây quy tắc CI/CD dựa vào provider tests, stub compatibility và version artifact |
| Mở rộng hệ sinh thái | Có bộ triển khai cho nhiều ngôn ngữ và giao thức | Tích hợp sâu với Spring và công cụ build JVM |
| Cấu hình fixture provider | Provider state handlers như `@State` | Setup fixture trong generated-test base class, hooks và test infrastructure của SCC |
| Vấn đề cần chú ý | Quản lý selectors, version, publish results và deployment record | Quản lý quyền sở hữu contract, sinh test/stub, artifact version và sự đồng bộ giữa consumer/provider |

**Không nên kết luận Pact luôn chỉ do consumer quản lý, hoặc SCC bắt buộc provider sở hữu hợp đồng.** Đó là hai phong cách thường gặp; cả hai công cụ có thể tham gia nhiều cách tổ chức. Điểm phân biệt thực tế là Pact xây quy trình quanh **interaction do consumer thể hiện và việc xác minh theo cặp participant/version**, còn SCC xây quy trình quanh **hợp đồng DSL được chuyển thành provider tests và stub artifacts**.

## 3. Quy trình Pact: consumer tạo kỳ vọng, provider xác minh

### 3.1. Luồng chuẩn

```mermaid
flowchart TD
    A["Checkout CI: viết và chạy consumer Pact test"] --> B["Sinh pact: checkout-service -> catalog-api"]
    B --> C["Publish Pact + consumer version/branch"]
    C --> D["Pact Broker lưu contract"]
    D --> E["Catalog CI chọn pact liên quan"]
    E --> F["Provider state + verification trên catalog-api thật"]
    F --> G["Publish kết quả + provider version"]
    G --> H["can-i-deploy theo môi trường"]
    H --> I["Triển khai, rồi record deployment"]
```

Đọc theo từng bước:

1. Nhóm `checkout-service` viết test mô tả request đến `catalog-api` và response mà mã checkout cần.
2. Pact mock provider phục vụ response mẫu; test dùng **HTTP client thật của checkout** để gọi mock và kiểm tra hành vi của consumer.
3. Khi test thành công, Pact file được tạo trong artifact của consumer build.
4. CI publish Pact kèm danh tính consumer, provider, phiên bản build bất biến và branch vào Pact Broker.
5. Provider CI tải các pact liên quan (không chỉ một pact mới nhất) rồi chạy xác minh trên ứng dụng provider đang được build.
6. Provider chuẩn bị dữ liệu theo từng `given` (provider state) và kiểm tra response thật của chính ứng dụng mình.
7. CI publish kết quả provider verification theo provider version.
8. Trước khi deploy, pipeline hỏi `can-i-deploy` cho participant version và môi trường đích; sau khi deploy thành công, ghi nhận deployment để Broker có dữ liệu cho lần sau.

Kết quả là ma trận tương thích giữa **consumer version** và **provider version** cho từng quan hệ tích hợp. Một provider có nhiều consumer cần đáp ứng các pact của những consumer version còn đang hoạt động ở môi trường được bảo vệ.

### 3.2. Định nghĩa interaction tại consumer bằng Pact JVM

Ví dụ Pact JVM/JUnit 5 rút gọn, tập trung vào schema và tên participant:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact priceOfAvailableProduct(
            PactDslWithProvider builder) {
        return builder
            .given("product sku-42 is available with price")
            .uponReceiving("checkout requests a priced product")
                .method("GET")
                .path("/products/sku-42")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "USD")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "priceOfAvailableProduct")
    void checkoutReadsPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductPrice price = client.findPrice("sku-42");

        assertEquals("USD", price.currency());
    }
}
```

Các import, dependency Pact, `CatalogClient` và `ProductPrice` là phần tích hợp của dự án thực. Ý nghĩa:

- `@Pact(consumer = "checkout-service")` xác định ứng dụng sử dụng API.
- `@PactTestFor(providerName = "catalog-api")` xác định provider.
- `uponReceiving(...)` mô tả hành vi mà consumer thực sự cần.
- `given(...)` mô tả tiền điều kiện ở provider, chưa làm nhiệm vụ seed database khi test consumer.
- `stringType` và `decimalType` kiểm tra kiểu dữ liệu; `stringValue` khóa giá trị nghiệp vụ cần thiết.
- Body chỉ mô tả các field mà checkout phụ thuộc: provider có thể trả thêm `name`, `available`, `imageUrl` nếu chúng không vi phạm pact response matching.

Consumer test thất bại nếu client không gửi đúng request đến mock server hoặc không xử lý được response mẫu; **nó không chứng minh bản build catalog-api thật đang đúng**. Đó là trách nhiệm của provider verification.

### 3.3. Provider verification với Spring Boot

Ví dụ khung JUnit 5 ở repository `catalog-api`:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 is available with price")
    void availableProduct() {
        // Chỉ chạy trên database kiểm thử cô lập.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "USD"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đoạn mã là khung minh họa: `productFixture` và kiểu entity/repository phải được định nghĩa trong dự án; cần cấu hình Broker URL, authentication, selectors và publish verification results. Quan trọng nhất là provider state **không phụ thuộc dữ liệu ngẫu nhiên hoặc thứ tự chạy interaction**.

Nếu provider đổi `price.amount` thành string, interaction có matcher số có thể phát hiện không tương thích. Nếu provider thêm `imageUrl`, Pact response matching thông thường không coi key bổ sung là lỗi. Cách test này giúp tránh khóa toàn bộ API schema khi consumer chỉ cần một tập trường.

### 3.4. Pact Broker là nơi giữ bằng chứng, không phải nơi chạy test

Pact Broker lưu contract, phiên bản participant, verification result và dữ liệu deployment/release; **việc chạy test** vẫn diễn ra trong consumer/provider CI hoặc môi trường test. Để `can-i-deploy` ra quyết định hữu ích, cần:

- Publish pact theo **consumer version bất biến**, thường là Git SHA hoặc build ID duy nhất.
- Publish verification theo **provider version bất biến**, không dùng một nhãn `latest` có thể trỏ tới build khác.
- Chọn pact của các consumer version cần được bảo vệ, gồm các bản đang triển khai trong môi trường mục tiêu.
- Ghi nhận deployment thành công; nếu thiếu bản ghi môi trường, Broker không biết các participant version thực tế đang chạy.

Ví dụ CLI về ý định của pipeline:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"

pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đường dẫn pact và tên biến môi trường ở trên chỉ là ví dụ; consumer build phải sinh pact trước khi publish. Kiểm tra `can-i-deploy` không thay thế provider verification hoặc record-deployment; tất cả phải tham gia đúng thứ tự trong quy trình phát hành.

## 4. Quy trình Spring Cloud Contract: contract DSL sinh test và stub

### 4.1. Luồng chuẩn

```mermaid
flowchart TD
    A["Chốt contract DSL Groovy/YAML cho catalog-api"] --> B["Đưa vào repo provider hoặc repo contract riêng"]
    B --> C["SCC Verifier sinh provider tests"]
    C --> D["Chạy generated tests trên Spring Boot provider"]
    D --> E["Sinh WireMock stub mappings / stubs JAR"]
    E --> F["Publish versioned stub artifact"]
    F --> G["Checkout dùng Stub Runner chạy consumer integration test"]
    G --> H["CI kiểm tra kết quả và điều phối release"]
```

Trong cách triển khai SCC phổ biến:

1. Hai nhóm thỏa thuận contract dưới dạng DSL. Hợp đồng có thể được lưu tại provider repository hoặc một repository chung.
2. Provider build dùng **Spring Cloud Contract Verifier** để sinh test từ contract.
3. Generated tests gọi endpoint thật của provider thông qua test target đã cấu hình; test fail nếu provider không đáp ứng contract.
4. Build sinh các **stub mappings**, thường sử dụng WireMock, và đóng gói thành stub artifact.
5. Provider publish stub artifact có version vào Maven/Gradle artifact repository.
6. Consumer lấy stub artifact được ghim version và dùng **Spring Cloud Contract Stub Runner** để chạy client/integration test độc lập với provider runtime.
7. CI/CD kết hợp kết quả provider tests và consumer stub tests cùng chính sách release/versioning để ra quyết định triển khai.

Tùy quy trình, consumer có thể đề xuất hoặc tạo hợp đồng trong repository riêng trước rồi chuyển cho provider. Vì vậy, SCC **không đồng nghĩa chỉ provider được phép viết contract**. Tuy nhiên, đường kiểm chứng nền tảng của SCC là từ một DSL tạo ra test ở provider và stub cho consumer.

### 4.2. Mô tả cùng interaction bằng Groovy DSL

Một contract có thể đặt tại `src/test/resources/contracts/checkout/get-product-price.groovy` trong repository provider:

```groovy
Contract.make {
    description "checkout requests a priced product"

    request {
        method GET()
        urlPath("/products/sku-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            price: [
                amount: 89.90,
                currency: "USD"
            ]
        )
        bodyMatchers {
            jsonPath('$.sku', byType())
            jsonPath('$.price.amount', byType())
        }
    }
}
```

DSL cho biết HTTP method, path, status, body và matcher. Khi SCC sinh provider test, test kiểm tra response theo contract và quy tắc matcher đã mô tả. Khi SCC sinh stub, consumer có thể gọi một mock endpoint tương ứng với request/response thỏa thuận.

Lưu ý: contract DSL này là **đầu vào độc lập** với consumer source code. Nếu client gọi nhầm `/products/sku-43` trong khi stub chỉ mô tả `sku-42`, consumer integration test dùng Stub Runner phải phát hiện được. Nếu consumer test không thực sự gọi stub hoặc mock mapping quá rộng, test xanh không đủ chứng minh đường tích hợp đúng.

### 4.3. Sinh và phân phối stub

Với cấu hình SCC phù hợp, provider build tạo stub artifact thường có classifier `stubs`, ví dụ:

```text
groupId:     com.example
artifactId:  catalog-api
version:     1.4.0
classifier:  stubs
type:        jar

Artifact minh họa:
com.example:catalog-api:1.4.0:stubs
```

Consumer có thể dùng Stub Runner và cấu hình một stub ID tương ứng, ví dụ `com.example:catalog-api:1.4.0:stubs:8085`, trong đó vị trí và cách đọc các thành phần phụ thuộc cú pháp Stub Runner và cấu hình dự án. Stub artifact có thể nằm ở local Maven repository hoặc remote repository mà CI cho phép truy cập.

Điểm quan trọng là **consumer dùng đúng stub của phiên bản hợp đồng cần kiểm tra**, thay vì tự động tải một bản mới nhất không truy vết được. Tên file/đường dẫn contract không thay thế artifact version. Nếu provider thay đổi contract mà quên publish artifact mới, consumer có thể tiếp tục test với stub cũ và không nhìn thấy thay đổi.

Stub Runner kiểm tra sự tương tác giữa consumer client và stub đã công bố; **nó không chứng minh provider thật đang đúng** nếu provider generated tests chưa chạy đạt với chính tập hợp contract đó.

## 5. So sánh luồng thực thi chi tiết theo từng giai đoạn

| Giai đoạn | Pact | Spring Cloud Contract | Câu hỏi nhóm cần trả lời |
|---|---|---|---|
| 1. Nêu yêu cầu | Consumer viết interaction và test client | Nhóm tạo contract DSL, consumer/provider có thể cùng review | Ai xác định cái gì là “phần API consumer dùng”? |
| 2. Phát hiện lỗi phía consumer | Test client với Pact mock server | Test client với stub từ artifact | Client có gửi request thật và xử lý response như kỳ vọng không? |
| 3. Xuất bản kỳ vọng | Publish pact theo participant/version lên Broker | Commit/publish DSL và version hóa stub artifact | Hợp đồng nào thuộc bản build nào? |
| 4. Xác minh provider | Pact verifier thực thi interactions trên provider thật | Generated verifier tests từ DSL trên provider thật | Fixture độc lập và target có đúng provider build không? |
| 5. Lưu bằng chứng | Publish verification result về Broker | Lưu kết quả test CI cùng artifact/version | Có truy vết được điều gì đã được verify? |
| 6. Đánh giá breaking change | Ma trận compatibility; `can-i-deploy` khi đủ dữ liệu | Provider tests + consumer stub tests + chính sách release | Consumer cũ còn hoạt động được bảo vệ thế nào? |
| 7. Phát hành | Ghi nhận deployment/release trong Broker | Publish/deploy artifact và theo dõi version ở CI/CD | Làm sao biết môi trường đang chạy những version nào? |

### 5.1. Contract xuất phát từ đâu?

**Pact:** Nếu checkout thêm một lời gọi mới, nhóm checkout thường viết consumer test trước. Pact được publish để nhóm catalog biết API nào cần hỗ trợ. Provider verification cho thấy API có đáp ứng yêu cầu mới hay không. Mô hình này giảm nguy cơ provider thiết kế một schema rộng rồi vô tình buộc mọi consumer chấp nhận tất cả field.

**SCC:** Các nhóm có thể cùng review một định nghĩa DSL trước khi provider implement. Sau đó provider test và stub đều được tạo từ nguồn đó. Cách này phù hợp với nhóm muốn dùng repository contract như một tài liệu có thể thực thi và quản lý chung với provider. Consumer vẫn cần integration test dùng stub để phát hiện client gọi sai.

Cả hai có thể hỗ trợ cách tiếp cận “contract-first”. Điều quan trọng là **thứ tự thay đổi và trách nhiệm review**, không chỉ file được tạo bởi công cụ nào.

### 5.2. Hợp đồng thay đổi khi API thêm trường

Giả sử catalog thêm `imageUrl` vào response:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  },
  "imageUrl": "https://cdn.example.invalid/products/sku-42.png"
}
```

Với Pact, nếu contract checkout chỉ yêu cầu `sku` và `price`, provider verification thường tiếp tục đạt vì Pact response matching cho phép key bổ sung. Nhưng checkout serializer vẫn cần chịu được trường lạ; nên kiểm tra riêng nếu cần.

Với SCC, việc thêm field có làm generated provider test fail hay không phụ thuộc cách viết DSL matcher và assertion được sinh. Không thể mặc định SCC luôn chấp nhận key bổ sung giống Pact. Nếu team muốn response mở rộng được, cần thiết kế matcher/test theo mục tiêu đó, tránh khóa cứng toàn bộ JSON vô tình.

### 5.3. Hợp đồng thay đổi khi API bỏ hoặc đổi kiểu trường

Provider đổi `price.amount` từ số sang chuỗi hoặc bỏ `price.currency`. Đây là thay đổi tiềm ẩn breaking cho checkout.

- **Pact:** Pact chứa kỳ vọng kiểu/giá trị liên quan; provider verifier có thể fail đối với version checkout còn sử dụng trường đó. Broker lưu kết quả theo cặp phiên bản.
- **SCC:** Generated provider test dựa trên DSL hiện còn mô tả kiểu/đường dẫn cũ sẽ fail. Nhưng nếu provider và contract được thay đổi đồng thời cho “khớp mã mới”, consumer dùng stub/contract cũ cần được kiểm tra độc lập để không bỏ sót breaking change.

Trong cả hai cách, nếu contract không mô tả hành vi mà consumer thực sự phụ thuộc, công cụ không thể tự phát hiện đúng mọi thay đổi.

## 6. Phiên bản và bằng chứng tương thích: khác biệt kiến trúc quan trọng

### 6.1. Pact Broker theo cặp participant/version

Giả sử `catalog-api` có hai consumer:

| Consumer version | Provider version | Verification |
|---|---|---|
| `checkout-service@c10` | `catalog-api@p20` | Pass |
| `inventory-dashboard@i12` | `catalog-api@p20` | Pass |
| `checkout-service@c10` | `catalog-api@p21` | Pass |
| `inventory-dashboard@i12` | `catalog-api@p21` | Fail |

Bản provider `p21` chưa đáp ứng cả hai consumer. Pact Broker cho phép biểu diễn bằng chứng theo từng cặp và kết hợp trạng thái deployment của môi trường đích, thay vì kết luận “provider build pass” chỉ từ pact của một consumer.

`can-i-deploy` hỏi liệu một participant version có tương thích với các phiên bản còn liên quan trong môi trường đích hay không. Kết quả chính xác phụ thuộc vào việc publish đủ pact, verification và deployment record. Nếu thiếu dữ liệu, không nên tự diễn giải “không thấy lỗi” là an toàn.

### 6.2. SCC theo contract/stub artifact version

SCC thường ghi dấu một hợp đồng qua Git commit và stub artifact coordinates. Ví dụ checkout test với `catalog-api:1.4.0:stubs`. Nếu provider chuẩn bị `1.5.0`, nhóm cần biết:

- `1.5.0` có pass generated provider tests đối với hợp đồng mới không?
- Consumer hiện tại đang dùng stub/contract phiên bản nào?
- Có consumer nào vẫn yêu cầu hợp đồng cũ nhưng provider sắp bỏ hỗ trợ không?
- Stub artifact có được publish đúng và ghim version khi test không?
- CI/CD kiểm tra sự tương thích giữa **tất cả consumer đang triển khai** với provider build mới bằng cách nào?

SCC không mặc định cung cấp một Broker tương tự Pact Broker cùng `can-i-deploy` theo ma trận participant/deployment. Nếu đó là nhu cầu, cần **thiết kế chính sách CI/CD và quản lý metadata**, hoặc bổ sung công cụ phù hợp. Không nên gán khả năng ma trận đó cho SCC chỉ vì bản thân nó sinh được stub.

### 6.3. Quy tắc chung

Bất kể công cụ, cần tách rõ:

| Khái niệm | Ví dụ | Không nên nhầm với |
|---|---|---|
| Consumer participant | `checkout-service` | Tên test class hoặc branch |
| Provider participant | `catalog-api` | URL hoặc cổng test |
| Consumer version | `c10` | `latest` không bất biến |
| Provider version | `p21` | Môi trường staging |
| Contract/stub version | Git SHA, Maven version | Thời điểm tạo file |
| Deployment environment | `production` | Một suffix gắn vào tên participant |
| Verification result | Pass/Fail cho hợp đồng trên provider build | Consumer mock/stub test pass |

Một build có thể đạt một bài contract test nhưng vẫn thiếu bằng chứng cho các consumer khác. Chiến lược version và selector quyết định CI/CD có “nhìn thấy” các phụ thuộc đang chạy hay không.

## 7. Cô lập dữ liệu: cả hai đều cần provider thật ở phía xác minh

Dù dùng Pact hay SCC, kết quả provider verification chỉ đáng tin khi dữ liệu chuẩn bị trước interaction là xác định và có thể tái lập.

### 7.1. Với Pact: provider state handlers

Pact dùng `given("product sku-42 is available with price")` ở consumer và handler `@State("product sku-42 is available with price")` ở provider. Handler có thể tạo sản phẩm và giá trong database test trước khi verifier gọi endpoint. Nếu thiếu state handler hoặc dữ liệu sai, test có thể thất bại do fixture thay vì do API.

### 7.2. Với SCC: setup trong test base class và test infrastructure

Generated SCC test gọi HTTP endpoint hoặc test target do dự án cấu hình. Nhóm cần thiết lập dữ liệu trong test base class, fixture setup hoặc các hooks phù hợp với plugin và test framework. Vì SCC không dựa vào `@State` của Pact, không được chuyển nguyên tên state từ Pact sang SCC rồi giả định generated tests tự seed dữ liệu.

Trong cả hai cách:

- Sử dụng database test cô lập, tuyệt đối không xóa dữ liệu production hoặc dùng chung dữ liệu thật.
- Tạo bản ghi với ID, trạng thái và thời gian xác định; reset state trước mỗi kịch bản cần thiết.
- Tránh phụ thuộc thứ tự chạy tests hoặc dữ liệu do một interaction khác tạo.
- Dùng test double cho phụ thuộc ngoài khi mục đích là kiểm chứng giao diện của provider đang xét.
- Giữ client requests và response của provider gần production đủ để phát hiện khác biệt serialization, status và headers.
- Đối với message contracts, xác định rõ producer/consumer của thông điệp và cách tạo message từ state.

**Stub/mock là mô hình của provider, không phải bản provider thật.** Cần provider verification để ràng buộc mô hình đó với hành vi thực của provider build.

## 8. CI/CD: hai pipeline mẫu theo cùng một thay đổi

### 8.1. Pact: consumer có nhu cầu mới

Ví dụ checkout bắt đầu cần `price.currency`:

```text
checkout-service PR
  -> viết test Pact, assert client đọc currency
  -> chạy consumer test và sinh pact
  -> publish pact + consumer SHA + branch
  -> kích hoạt provider verification

catalog-api CI
  -> chọn pact của branch liên quan và consumer version đang hoạt động
  -> seed state và verify trên provider build
  -> publish verification result + provider SHA
  -> báo tương thích hoặc mismatch

deploy pipeline
  -> can-i-deploy cho participant SHA + môi trường đích
  -> nếu hợp lệ theo chính sách: deploy
  -> ghi nhận deployment vào Broker
```

Ở bước phát triển, có thể có khoảng thời gian checkout publish Pact mới nhưng provider chưa đáp ứng. Trạng thái này giúp hai nhóm phối hợp trước khi deploy; không nhất thiết phải cấm mọi commit. Quy tắc chặn phải đặt đúng ở branch/khâu release của tổ chức.

### 8.2. SCC: provider và consumer thống nhất contract mới

```text
contract change / provider PR
  -> review Groovy/YAML DSL
  -> sinh generated verifier tests
  -> provider tests chạy trên catalog-api thực
  -> tạo versioned stubs artifact
  -> publish artifact đến repository

checkout-service CI
  -> lấy stubs JAR của version đã chọn
  -> khởi động Stub Runner
  -> chạy client integration tests
  -> báo lỗi nếu request/response client không khớp stub

release pipeline
  -> dựa vào provider tests, consumer tests,
     artifact versions và chính sách tương thích
  -> deploy có điều kiện
```

Với SCC, **thời điểm publish stub** cần được xác định rõ: chỉ từ build đã đạt provider tests; nếu stub xuất bản dù provider thật không khớp contract, mọi consumer có thể test xanh với một hành vi mà provider không thực hiện được.

Trong kiến trúc microservices nhiều team, nên đặt cổng release sao cho provider không được xóa trường mà consumer đang triển khai còn sử dụng, ngay cả khi hợp đồng hiện tại trong provider repo đã được cập nhật. Điều đó đòi hỏi nhóm biết contract/stub version nào còn liên quan.

## 9. Chọn Pact hay Spring Cloud Contract?

Không có lựa chọn đúng cho mọi hệ thống. Có thể xem xét các tình huống:

| Bối cảnh | Hướng ưu tiên có cơ sở | Vì sao |
|---|---|---|
| Nhiều consumer triển khai độc lập, khác ngôn ngữ | Pact cùng Pact Broker thường thuận lợi | Theo dõi kỳ vọng và verification theo từng cặp/version |
| Nhiều provider/consumer Spring Boot, build bằng Maven/Gradle | SCC thường thuận lợi | DSL, generated verifier tests và stub artifacts tích hợp JVM |
| Cần cổng `can-i-deploy` dựa trên triển khai thật | Pact Broker là lựa chọn trực tiếp hơn | Có mô hình ma trận kết quả verify và environment records |
| Nhóm muốn contract được review tập trung với code provider | SCC là một lựa chọn rõ ràng | Contract DSL và generated provider tests nằm trong cùng workflow |
| Consumer muốn diễn đạt phần API mình dùng ngay trong test mã client | Pact thuận tiện | Interaction xuất phát từ consumer test và mock server |
| Cần consumer test khi provider chưa hoàn thiện | Cả hai có thể đáp ứng | Pact mock dựa trên interaction; SCC stub dựa trên contract đã thống nhất |
| Rủi ro chính là thay đổi phá vỡ consumer cũ đã deploy | Cần quản lý phiên bản và bằng chứng tương thích, không chỉ sinh stub | Pact Broker hỗ trợ trực tiếp; SCC cần bổ sung chính sách kiểm tra |
| Hệ thống có HTTP, message và nhiều giao thức | Kiểm tra năng lực công cụ theo phiên bản/giao thức | Không giả định mọi chế độ hoạt động giống HTTP |

Một lựa chọn thực tế: nếu tổ chức có nhiều consumer tự quản lý nhịp phát hành và cần biết **provider version X tương thích với consumer version Y chưa**, Pact Broker có lợi thế về mô hình bằng chứng. Nếu tổ chức tập trung nhiều trên Spring và cần **contract DSL sinh provider tests và stub JAR** tích hợp vào build, SCC có lợi thế về quy trình phát sinh artifact.

### 9.1. Không bắt buộc chọn một công cụ cho cả tổ chức

Có thể dùng Pact ở một số ranh giới cross-team và SCC ở một số ranh giới nội bộ Spring. Tuy nhiên, khi dùng cả hai, **không nên duy trì hai nguồn hợp đồng độc lập cho cùng một interaction mà không có quy trình đồng bộ**: hai bộ kỳ vọng có thể trôi lệch, khiến CI báo kết quả mâu thuẫn.

Nếu muốn thử nghiệm cách làm hỗn hợp, chọn một hệ thống nhỏ, chỉ định rõ “nguồn chân lý” cho mỗi ranh giới, xác định test nào là cổng release, và ghi lại cách xử lý khi hai hợp đồng khác nhau.

## 10. Các hiểu lầm dễ làm mất giá trị contract testing

**“Consumer mock test đã pass, vậy provider an toàn.”** Sai: Pact mock và SCC stub chỉ phản ánh hợp đồng đã mô tả. Provider thật vẫn phải được xác minh trên bản build cụ thể.

**“Generated provider test pass thì mọi consumer đều tương thích.”** Chỉ đúng trong phạm vi những hợp đồng đã được bao phủ. Nếu repository contract đã bỏ yêu cầu của một consumer vẫn chạy ở production, test có thể đạt mà tích hợp thực vẫn hỏng.

**“Pact và SCC chỉ khác cú pháp.”** Sai: chúng còn khác đường đi của contract, artifact, version và mức hỗ trợ bằng chứng trước triển khai.

**“Cứ tải stub mới nhất là an toàn.”** Không: bản mới nhất có thể chứa behavior chưa triển khai hoặc không tương thích với consumer hiện tại. Cần ghim version và kiểm soát publication.

**“Pact Broker tự chạy kiểm thử.”** Không: Broker lưu pact và kết quả; test chạy trong CI hoặc môi trường verifier của đội phát triển.

**“SCC tự có can-i-deploy như Pact Broker.”** Không theo mặc định; việc kiểm soát phát hành phải được thiết kế từ CI, contract tests, artifacts và metadata thích hợp.

**“Một consumer dùng API thì phải chép toàn bộ schema vào pact.”** Không: contract theo consumer nên mô tả đúng request/response mà consumer phụ thuộc. Việc khóa dữ liệu không liên quan tạo false positives khi provider mở rộng API.

**“Có contract test rồi không cần integration/E2E test.”** Contract test chỉ kiểm tra giao diện giữa hai thành phần trong điều kiện mô tả. Tính nhất quán dữ liệu đa dịch vụ, nghiệp vụ xuyên luồng, bảo mật, hiệu năng và các tương tác thời gian thực vẫn có thể cần test khác.

## 11. Bài thực hành: mô phỏng một breaking change theo hai quy trình

Giả sử phiên bản mới của `catalog-api` trả về:

```json
{
  "sku": "sku-42",
  "price": "89.90 USD"
}
```

Thay vì object `price.amount` và `price.currency`, giá trở thành chuỗi. `checkout-service` còn sử dụng object cũ.

### Với Pact

1. Consumer giữ Pact có matcher cho `price.amount` kiểu number và `price.currency` là `USD`.
2. Provider verification chạy trên `catalog-api` build mới, trả response string ở `price`.
3. Interaction thất bại vì cấu trúc không còn khớp.
4. Publish verification result theo provider version mới vào Broker.
5. Trước deployment, `can-i-deploy` đánh giá bằng chứng tương thích với checkout version đang hoạt động.
6. Provider phải giữ format cũ trong giai đoạn chuyển tiếp hoặc phối hợp chuyển consumer sang hợp đồng mới trước khi deploy breaking change.

### Với Spring Cloud Contract

1. Nếu DSL cũ vẫn mô tả `price` object, generated provider test sẽ phát hiện build mới không còn đáp ứng contract.
2. Nếu developer sửa DSL sang `price` string cùng lúc sửa provider, generated provider test có thể pass nhưng chưa chứng minh checkout cũ tương thích.
3. Consumer cần chạy integration test với stub version mới; đồng thời pipeline phải nhận diện những consumer version còn dùng contract/stub cũ để tránh deploy provider không tương thích.
4. Phương án an toàn có thể là hỗ trợ cả format cũ và mới thông qua endpoint versioning hoặc định dạng tương thích có lộ trình, chờ các consumer chuyển đổi.

Bài học không nằm ở việc công cụ nào “pass nhanh hơn”, mà ở **bằng chứng nào sẽ thất bại khi consumer còn phụ thuộc vào một hành vi cũ**. Một hợp đồng không được giữ lại, không được verify hoặc không được liên kết với consumer đang hoạt động sẽ không bảo vệ tích hợp, dù DSL rất chính xác.

## 12. Checklist thiết lập quy trình trong dự án Java/Spring

### Trước khi triển khai

- [ ] Lập danh sách cặp consumer-provider và xác định ứng dụng nào triển khai độc lập.
- [ ] Chọn nguồn hợp đồng: consumer interaction test (Pact), DSL hợp đồng (SCC) hoặc quy trình đã phân công rõ.
- [ ] Dùng tên participant ổn định, không gắn branch, port hoặc môi trường vào tên.
- [ ] Định nghĩa request, response, lỗi, trạng thái dữ liệu và matchers theo hành vi consumer thật.
- [ ] Chuẩn bị database/fixture provider cô lập, test chạy độc lập và tái lập được.
- [ ] Không coi mock/stub test là thay thế cho provider verification.

### Với Pact

- [ ] Consumer test chạy với client thật và mock server.
- [ ] Publish Pact với consumer version bất biến và branch chính xác.
- [ ] Provider CI chọn đúng pact liên quan, gồm consumer version đang triển khai ở môi trường cần bảo vệ.
- [ ] Provider verification chạy trên build thật và publish result với provider version bất biến.
- [ ] `can-i-deploy` được gọi theo participant/version/môi trường đích khi dữ liệu Broker đã đầy đủ.
- [ ] Pipeline ghi nhận deployment/release để ma trận không bị lỗi thời.

### Với Spring Cloud Contract

- [ ] Contract DSL được review và version hóa rõ ràng.
- [ ] Plugin Verifier sinh test và generated tests chạy thành công trên provider.
- [ ] Stub mappings/artifact được sinh từ chính contract đã được verify.
- [ ] Stub artifact được publish với version rõ ràng đến repository đáng tin cậy.
- [ ] Consumer tích hợp với Stub Runner và ghim version stub phù hợp.
- [ ] Quy trình CI/CD biết consumer nào còn phụ thuộc vào hợp đồng cũ trước khi xóa hành vi.
- [ ] Các tình huống nhiều request cùng path được phân biệt bằng matcher và fixture hợp lý, tránh stub “xanh giả”.

## Kết luận

**Pact** và **Spring Cloud Contract** cùng giải quyết một vấn đề: biến kỳ vọng giao tiếp thành những bằng chứng tự động giữa consumer và provider. Với Pact, kỳ vọng thường bắt đầu từ consumer test, provider xác minh Pact và Pact Broker tổ chức kết quả theo từng cặp participant/version để hỗ trợ quyết định triển khai. Với Spring Cloud Contract, định nghĩa DSL được chuyển thành provider tests và stub artifacts, thích hợp với quy trình build/test của hệ sinh thái Spring.

Lựa chọn đúng phải dựa trên **điểm khởi phát hợp đồng, cách phân phối artifact, trách nhiệm xác minh, tính độc lập của consumer và nhu cầu quản lý phiên bản triển khai**. Dù chọn công cụ nào, nền tảng đáng tin cậy vẫn là fixture được cô lập, hợp đồng mô tả đúng điều consumer cần, kiểm chứng provider trên ứng dụng thật và CI/CD chỉ triển khai khi có bằng chứng tương thích phù hợp.

