# Kiểm thử hợp đồng hai chiều (bi-directional contract testing)

Trong hệ thống microservices Java/Spring, consumer thường chỉ sử dụng một phần nhỏ của HTTP API do provider công bố. Khi provider triển khai phiên bản mới, câu hỏi quan trọng không phải “OpenAPI có hợp lệ không?” hay “test đơn vị có xanh không?”, mà là **phiên bản provider này có còn đáp ứng các yêu cầu thực tế của từng consumer đang sử dụng nó hay không?**

**Kiểm thử hợp đồng hai chiều** (*bi-directional contract testing*, viết tắt **BDCT**) giải quyết bài toán bằng cách thu thập hai nguồn bằng chứng **độc lập**:

1. **Phía consumer:** hợp đồng mô tả những request/response mà ứng dụng tiêu thụ thực sự phụ thuộc, thường được sinh bằng Pact consumer test.
2. **Phía provider:** đặc tả giao diện mà provider tuyên bố hỗ trợ, thường là OpenAPI, cùng kết quả kiểm tra rằng bản triển khai provider phù hợp với đặc tả đó.

Một hệ thống có khả năng đối chiếu hai nguồn, chẳng hạn **PactFlow với tính năng bi-directional contract testing**, sẽ đánh giá mức tương thích giữa hợp đồng consumer và hợp đồng provider. Khác với kiểm thử Pact truyền thống, provider không bắt buộc chạy lại từng interaction của mọi consumer bằng Pact provider verifier; thay vào đó, provider **xác minh đặc tả của chính mình**, rồi hệ thống đối chiếu đặc tả ấy với các consumer contracts.

Bài thuộc chương **Chiến lược hợp đồng** của module thực hành contract testing Java/Spring. Nội dung phân biệt BDCT với consumer-driven contract testing, trình bày cách tạo Pact và OpenAPI, kiểm tra provider, quản lý phiên bản, phát hiện breaking change, cô lập dữ liệu và đưa kết quả vào CI/CD. Cũng cần phân biệt rõ **PactFlow** và **Pact Broker mã nguồn mở**: không được mặc nhiên coi mọi instance Pact Broker đều cung cấp đầy đủ cơ chế BDCT.

## 1. “Hai chiều” nghĩa là hai phía cung cấp bằng chứng, không phải hai chiều HTTP

Tên *bi-directional* có thể gây hiểu lầm. Nó **không** có nghĩa một HTTP request được gửi theo cả hai chiều, cũng không có nghĩa cả consumer lẫn provider phải cùng chạy một bộ Pact interaction trên môi trường của nhau.

Giả sử:

- `checkout-service` là **consumer**, gọi API để lấy giá sản phẩm.
- `catalog-api` là **provider**, triển khai endpoint `GET /products/{sku}`.
- `checkout-service` dùng `sku`, `price.amount` và `price.currency` trong JSON response.
- `catalog-api` có OpenAPI công bố các endpoint và kiểu dữ liệu mà nó hỗ trợ.

Ta có hai câu hỏi độc lập:

| Phía | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| Consumer | “Mã checkout có thể gửi request và xử lý response mà nó cần không?” | Pact consumer test chạy với mock server; Pact JSON được sinh |
| Provider | “Bản build catalog có tuân thủ đặc tả API mà nó công bố không?” | OpenAPI và kết quả provider conformance/verification test |
| Đối chiếu | “Những gì checkout yêu cầu có nằm trong những gì catalog cam kết cung cấp không?” | Kết quả so khớp Pact consumer contract với OpenAPI provider contract |
| Triển khai | “Bản build này có đủ bằng chứng tương thích với các bản còn hoạt động ở môi trường đích không?” | Bằng chứng theo phiên bản và môi trường, dùng trong release gate |

Lợi ích là provider có thể xác minh **một nguồn hợp đồng do mình quản lý** thay vì tải Pact của mọi consumer rồi khởi tạo riêng provider state cho từng interaction. Đổi lại, chất lượng bằng chứng phụ thuộc đáng kể vào **độ chính xác của OpenAPI** và **độ bao phủ của bài test xác minh OpenAPI**.

## 2. So sánh BDCT với Pact consumer-driven truyền thống

### 2.1. Quy trình Pact truyền thống

Với *consumer-driven contract testing* (CDCT) dùng Pact:

1. Consumer viết `@Pact` để mô tả interaction.
2. Consumer test thực thi client với Pact mock server và tạo Pact JSON.
3. Consumer CI publish Pact lên Pact Broker.
4. Provider CI lấy những Pact liên quan từ Broker.
5. Provider verifier gọi **provider thật** theo request của các interaction, chuẩn bị dữ liệu bằng provider state handler như `@State` khi cần.
6. Provider CI publish kết quả verification gắn với provider version.
7. Công cụ kiểm tra tương thích và dữ liệu triển khai được dùng tại release gate.

Đặc điểm cốt lõi là **provider kiểm chứng trực tiếp những interaction do consumer mô tả**. Nếu nhiều consumer yêu cầu các dữ liệu hoặc state khác nhau, việc duy trì provider state handlers và chọn Pact versions sẽ trở thành một phần đáng kể của quy trình.

### 2.2. Quy trình kiểm thử hợp đồng hai chiều

Trong BDCT theo mô hình PactFlow:

1. Consumer vẫn tạo **consumer contract**, thường từ Pact consumer test.
2. Provider tạo hoặc quản lý **provider contract**, chẳng hạn OpenAPI 3.
3. Provider chạy kiểm thử để chứng minh **bản triển khai** đáp ứng **provider contract**.
4. Consumer publish Pact; provider publish OpenAPI kèm kết quả xác minh của bản provider build.
5. Nền tảng BDCT so sánh consumer contract với provider contract theo từng phiên bản.
6. Pipeline quyết định phát hành dựa trên cả **tính tương thích giữa hai hợp đồng** và **bằng chứng provider tuân thủ hợp đồng**.

Sơ đồ thể hiện sự khác biệt về trách nhiệm:

```mermaid
flowchart TD
    subgraph C["Luồng consumer"]
      C1["checkout-service: Pact consumer test"] --> C2["Pact JSON + consumer version"]
    end
    subgraph P["Luồng provider"]
      P1["catalog-api: OpenAPI contract"] --> P2["Kiểm tra triển khai theo OpenAPI"]
      P2 --> P3["OpenAPI + verification result + provider version"]
    end
    C2 --> X["Nền tảng BDCT: so sánh tương thích"]
    P3 --> X
    X --> D{"Release gate theo phiên bản và môi trường"}
    D -->|Đủ bằng chứng, tương thích| Y["Cho phép triển khai"]
    D -->|Không tương thích hoặc thiếu bằng chứng| N["Chặn, điều tra hoặc bổ sung bằng chứng"]
```

**Điểm khác biệt quyết định:** ở BDCT, một kết quả “provider implementation conforms to OpenAPI” **không phải** kết quả “provider đã replay và pass từng Pact của consumer”. Hai kiểu bằng chứng phục vụ cùng mục tiêu ngăn breaking change, nhưng có mức bảo đảm và cách phát hiện lỗi khác nhau.

### 2.3. Bảng đối chiếu nhanh

| Tiêu chí | Pact CDCT truyền thống | BDCT dùng PactFlow |
|---|---|---|
| Nguồn yêu cầu của consumer | Pact sinh từ consumer test | Pact sinh từ consumer test hoặc định dạng được nền tảng hỗ trợ |
| Hợp đồng phía provider | Không cần một OpenAPI riêng để xác minh từng Pact | Cần provider contract được nền tảng hỗ trợ, thường là OpenAPI |
| Provider chạy gì? | Pact provider verifier chạy từng interaction trên ứng dụng thật | Provider conformance tests đối với đặc tả của chính provider |
| Provider state từ consumer | Thường cần `@State`/cơ chế tương ứng cho từng case | Không tự động dùng `@State` từ Pact; fixture do provider quản lý theo test của mình |
| Tương thích consumer-provider | Bằng chứng tương tác thực tế từ verifier | Đối chiếu hợp đồng consumer với đặc tả provider |
| Sự phụ thuộc của provider CI vào Pact consumer | Có thể cao hơn, cần selectors và dữ liệu cho từng Pact | Thấp hơn đối với từng interaction của consumer |
| Rủi ro nổi bật | Fixture/phụ thuộc provider state khó bảo trì; Pact selection sai | OpenAPI sai hoặc thiếu kiểm chứng; khoảng cách giữa schema và ngữ nghĩa runtime |
| Quản lý deployment | Pact Broker/PactFlow theo khả năng triển khai | PactFlow BDCT và dữ liệu phiên bản/deployment của nền tảng |
| Phù hợp khi | Cần kiểm chứng từng interaction cụ thể trên provider thật | Provider có đặc tả API đáng tin và quy trình chứng minh tính tuân thủ |

Không có phương pháp nào tự bao phủ mọi bug. Chúng khác nhau ở **đường đi của bằng chứng**, không phải bên nào “có contract” còn bên nào “không có contract”.

## 3. Ranh giới công cụ: Pact JVM, Pact Broker, PactFlow, Spring Cloud Contract

Trước khi thiết kế pipeline, cần xác định trách nhiệm từng thành phần.

| Thành phần | Trách nhiệm trong bối cảnh bài học |
|---|---|
| **Pact JVM** | Tạo consumer interaction tests cho Java/JUnit, mock provider và sinh Pact JSON; hỗ trợ provider verification kiểu truyền thống |
| **Pact Broker mã nguồn mở** | Lưu Pact, participant versions, kết quả verification và thông tin môi trường phục vụ quy trình Pact thông thường |
| **PactFlow** | Nền tảng thương mại trong hệ sinh thái Pact có hỗ trợ workflow bi-directional: publish provider contract, chứng cứ provider verification và đối chiếu consumer-provider contracts |
| **OpenAPI** | Mô tả các operation, request, response và schema mà provider công bố; bản đặc tả **không tự là chứng cứ runtime** |
| **Spring Boot/Spring Web** | Ứng dụng provider/consumer thực tế để chạy test và triển khai API |
| **Spring Cloud Contract (SCC)** | Có DSL, cơ chế sinh provider tests và stub; không mặc định biến một stub JAR thành OpenAPI provider contract tương thích với BDCT |

Nếu tổ chức chỉ triển khai **Pact Broker mã nguồn mở**, không được suy ra rằng lệnh publish provider OpenAPI và bộ so sánh BDCT của PactFlow chắc chắn có sẵn. Cần kiểm tra nền tảng đang sử dụng và những tính năng đã bật. Cũng không nên coi việc có file `openapi.yaml` trong repository là đã hoàn tất provider verification.

SCC vẫn hữu ích trong hệ thống Java/Spring, nhưng nếu chọn SCC làm nguồn contract, nhóm cần một quy trình **tạo hoặc đồng bộ provider contract được BDCT chấp nhận**, rồi kiểm tra provider theo contract ấy. Không nên duy trì Groovy DSL và OpenAPI mâu thuẫn nhau mà không có cơ chế kiểm soát.

## 4. Ví dụ xuyên suốt: consumer muốn lấy giá sản phẩm

`checkout-service` gọi `catalog-api` để lấy giá:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Một response mà consumer cần đọc:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

Provider có thể trả thêm `name`, `available` hoặc `imageUrl`, nhưng consumer hiện tại không dùng chúng. Hợp đồng consumer nên mô tả **những yêu cầu thực sự của checkout**, chứ không chép nguyên toàn bộ response schema của catalog.

Trong ví dụ, hai bên thống nhất:

- HTTP method: `GET`.
- Path: `/products/{sku}`, giá trị ví dụ `sku-42`.
- Status cho sản phẩm tồn tại: `200`.
- Media type: `application/json`.
- Các trường bắt buộc mà checkout dùng: `sku` là string, `price` là object, `price.amount` là number, `price.currency` là string.

Ngoài nhánh thành công, hệ thống thực có thể cần `404` khi SKU không tồn tại, `400` khi input sai hoặc `503` khi dịch vụ tạm không khả dụng. Mỗi nhánh mà consumer thực sự xử lý phải được mô tả và test riêng.

## 5. Luồng consumer: dùng Pact JVM/JUnit 5 để tạo consumer contract

Pact consumer test kiểm tra **HTTP client thật của consumer** khi provider được mô phỏng. Ví dụ Java sau dùng Pact JVM/JUnit 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 is available")
            .uponReceiving("checkout requests a product price")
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
                        .stringType("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void checkoutCanReadProductPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductPrice price = client.getPrice("sku-42");

        assertNotNull(price);
        assertTrue(price.amount().compareTo(BigDecimal.ZERO) > 0);
        assertFalse(price.currency().isBlank());
    }
}
```

Đây là **mã minh họa**: cần dependency Pact JVM/JUnit Jupiter, import và implementation `CatalogClient`, `ProductPrice` theo ứng dụng. Các điểm mấu chốt:

1. `@ExtendWith(PactConsumerTestExt.class)` khởi tạo tích hợp Pact cho JUnit 5.
2. `@Pact(consumer = "checkout-service")` đặt participant name của consumer.
3. `@PactTestFor(providerName = "catalog-api")` xác định provider logic.
4. `given(...)` mô tả điều kiện ở provider; **không seed database trong consumer test**.
5. `uponReceiving(...)` xác định interaction mang ý nghĩa nghiệp vụ.
6. `stringType`/`decimalType` biểu đạt kiểu dữ liệu; `VND` và `89.90` là giá trị mẫu cho matcher.
7. `@Test` tạo client trỏ tới `mockServer.getUrl()` và thật sự đọc response.

Nếu client không gửi đúng request, không gọi mock server hoặc không xử lý được response, consumer test phải thất bại. Khi chạy thành công và cấu hình output phù hợp, Pact JVM tạo Pact JSON theo cặp participant, chẳng hạn `checkout-service-catalog-api.json`.

Trong BDCT, Pact JSON này là **hợp đồng consumer để đối chiếu với OpenAPI**. Nó chưa phải bằng chứng provider thật tuân thủ API.

### 5.1. Những gì Pact consumer test không chứng minh

- Nó không chứng minh `catalog-api` đã triển khai endpoint.
- Nó không chứng minh bản build provider hiện tại trả JSON phù hợp.
- Nó không chứng minh mọi SKU hoặc mọi giá trị nghiệp vụ đều đúng.
- Nó không chứng minh tất cả consumer đang triển khai sẽ tương thích.
- Nó không xác nhận `openapi.yaml` của provider phản ánh hành vi runtime.

Vì thế BDCT cần luồng provider **độc lập** và phép đối chiếu **theo đúng version**.

## 6. Luồng provider: công bố OpenAPI contract có thể kiểm chứng

Một provider contract phù hợp cho ví dụ là tài liệu OpenAPI. Đoạn YAML sau là một **trích đoạn tự chứa** của OpenAPI 3.0.3:

```yaml
openapi: 3.0.3
info:
  title: Catalog API
  version: 1.0.0
paths:
  /products/{sku}:
    get:
      operationId: getProductBySku
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product found
          content:
            application/json:
              schema:
                type: object
                required: [sku, price]
                properties:
                  sku:
                    type: string
                  price:
                    type: object
                    required: [amount, currency]
                    properties:
                      amount:
                        type: number
                      currency:
                        type: string
        '404':
          description: Product not found
          content:
            application/json:
              schema:
                type: object
                required: [code]
                properties:
                  code:
                    type: string
```

Ở đây:

- `paths./products/{sku}.get` cam kết provider có operation GET cho product.
- `sku` là path parameter bắt buộc.
- Response `200` có `application/json` và object chứa `sku`, `price`.
- `price.amount` có kiểu JSON number; `price.currency` có kiểu string.
- Các mảng `required` cho biết những field được provider **cam kết luôn cung cấp** trong response tương ứng.
- Response `404` diễn tả tình huống SKU không tìm thấy.

`info.version` trong OpenAPI mô tả **phiên bản tài liệu/API**, không tự động là **Git SHA của provider build**. Với BDCT, vẫn phải liên kết provider contract và kết quả xác minh với **provider application version bất biến**, ví dụ build ID hoặc commit SHA.

### 6.1. Vì sao required và kiểu JSON quan trọng?

Giả sử Pact consumer yêu cầu `price.amount` là number và luôn đọc nó. Nếu OpenAPI chỉ nói:

```yaml
price:
  type: object
  properties:
    amount:
      type: string
```

thì đặc tả provider đã mâu thuẫn với kỳ vọng consumer. Nếu OpenAPI cho phép `price` hoặc `amount` **vắng mặt**, provider có thể trả một response hợp lệ theo đặc tả nhưng thiếu field mà consumer cần. Đó là một tín hiệu cần phân tích khi đối chiếu tương thích.

Mặt khác, nếu provider chỉ **thêm** trường `imageUrl` mà vẫn giữ những field đã cam kết, consumer cũ thường không bị ảnh hưởng ở mức Pact response matching; tuy nhiên DTO/JSON decoder của client có chấp nhận trường lạ hay không vẫn cần được test theo cấu hình ứng dụng.

**Không được coi việc có cùng tên key là đủ tương thích.** Còn phải xem đường dẫn object lồng nhau, kiểu dữ liệu, mức bắt buộc, HTTP status, media type và các ràng buộc mà consumer thực sự sử dụng.

## 7. Xác minh provider thật tuân thủ OpenAPI: bằng chứng thứ hai

Một OpenAPI file có thể được viết tay, sinh từ annotation của controller, hoặc tạo từ pipeline build. Dù theo cách nào, file có thể **lệch so với runtime**. Vì thế provider phải chạy kiểm thử *conformance* của chính mình.

Một chiến lược Java/Spring có thể gồm:

1. Xác định OpenAPI được duy trì như **nguồn hợp đồng có kiểm soát**.
2. Chạy ứng dụng Spring Boot provider trên môi trường test cô lập.
3. Kiểm tra request/response thực tế với các operation, status và JSON schema trong OpenAPI bằng một công cụ/API validator tương thích.
4. Kiểm tra thêm các trường hợp nghiệp vụ/boundary mà schema đơn thuần không thể chứng minh.
5. Xuất bản **kết quả verification có thể truy vết** gắn với đúng build provider.
6. Publish chính provider contract đã được kiểm tra, không phải một bản file khác.

### 7.1. Một test Spring Boot minh họa

Đoạn code sau thể hiện việc kiểm tra một nhánh trên ứng dụng thật:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CatalogApiConformanceSmokeTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void setUp() {
        // Database kiểm thử chuyên biệt, không bao giờ là production.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "VND"));
    }

    @Test
    void getProductReturnsExpectedShape() throws Exception {
        mvc.perform(get("/products/sku-42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.sku").value("sku-42"))
            .andExpect(jsonPath("$.price.amount").isNumber())
            .andExpect(jsonPath("$.price.currency").isString());
    }
}
```

`productFixture(...)` là helper giả định của dự án; import/test database setup không được trình bày đầy đủ. **Quan trọng:** test này chỉ kiểm tra một nhánh với một fixture, **chưa phải một OpenAPI conformance suite toàn diện**. Muốn dùng nó làm bằng chứng provider tuân thủ toàn bộ đặc tả cần bổ sung công cụ validator có khả năng áp dụng schema OpenAPI cho các operation liên quan, cùng test các nhánh lỗi, headers, body và boundary cases.

Một kết quả `PASS` chỉ đáng tin khi:

- Test chạy trên **build provider** tương ứng với version sẽ publish.
- Dữ liệu fixture được cô lập, reset được và không có rò rỉ từ test khác.
- Test thực sự kiểm tra response đối với **OpenAPI được publish**, chứ không chỉ so sánh với một JSON hardcode không liên quan.
- Kết quả verification có danh tính build, thời điểm và công cụ tạo, không phải file “PASS” thủ công không kiểm soát.
- Không có operation quan trọng bị bỏ qua ngoài phạm vi mà pipeline tuyên bố đã verify.

### 7.2. Xác minh schema và xác minh nghiệp vụ là hai lớp khác nhau

Ví dụ provider trả:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": -10,
    "currency": "VND"
  }
}
```

Response này có thể vẫn thỏa OpenAPI nếu schema chỉ yêu cầu `amount` là number, nhưng là dữ liệu giá không hợp lệ với nghiệp vụ. Nếu API muốn cam kết giá không âm, có thể diễn đạt `minimum: 0` trong schema và cần test/validator phù hợp. Những ràng buộc liên quan tồn kho, quyền truy cập, discount hoặc tính chính xác số tiền có thể cần test nghiệp vụ riêng.

Điều này là giới hạn chung của schema contract testing: **tương thích giao diện không đồng nghĩa tính đúng đắn toàn bộ nghiệp vụ**.

## 8. Công cụ BDCT đối chiếu hai hợp đồng như thế nào?

Khi consumer contract và provider contract cùng được đăng ký dưới đúng participant/version, nền tảng BDCT kiểm tra sự tương thích theo những khía cạnh mà implementation của công cụ hỗ trợ. Có thể hình dung:

- **Request:** mỗi request consumer sẽ phát ra phải nằm trong tập request mà provider chấp nhận.
- **Response:** provider phải cam kết response mà consumer có thể xử lý, với những trường và kiểu dữ liệu consumer dựa vào.
- **Đường dẫn và method:** GET `/products/sku-42` của consumer phải được provider contract mô tả bởi operation phù hợp.
- **Status và media type:** HTTP status/`Content-Type` được consumer dùng phải phù hợp với đặc tả provider.
- **Schema/body:** thuộc tính bắt buộc, kiểu JSON, object lồng nhau và ràng buộc có ý nghĩa phải tương thích.

Một mô hình khái niệm, **không phải công thức triển khai chính xác của PactFlow**, là:

```text
Những request consumer thực sự gửi
    ⊆ những request provider chấp nhận.

Những response provider có thể trả trong kịch bản được xét
    phải nằm trong tập response consumer xử lý được.
```

Tập response “provider có thể trả” không dễ suy ra hoàn toàn từ OpenAPI: schema chỉ là mô tả, việc kiểm chứng có giới hạn bao phủ, còn quyền truy cập và ngữ nghĩa thời gian có thể nằm ngoài schema. Vì thế một kết quả so sánh “compatible” là **bằng chứng tương thích ở phạm vi hợp đồng/công cụ đã xác minh**, không phải chứng minh toán học rằng mọi tương tác runtime đều thành công.

### 8.1. Những trường hợp tương thích

| Consumer yêu cầu | Provider contract cam kết | Kết luận định hướng |
|---|---|---|
| `GET /products/{sku}` trả `200` JSON | Có operation tương ứng, `200 application/json` | Hợp ở mức endpoint/status/media type |
| `price.amount` là number | `price.amount` là number và được bảo đảm hiện diện | Tương thích ở đường dẫn/kiểu |
| `price.currency` là string | `price.currency` là string và được bảo đảm hiện diện | Tương thích ở đường dẫn/kiểu |
| Consumer không dùng `imageUrl` | Provider bổ sung `imageUrl` | Thường không phá vỡ consumer |
| Consumer cần status `404` và `code` string | Provider contract mô tả đúng nhánh lỗi | Có cơ sở so khớp trường hợp lỗi |

### 8.2. Những trường hợp cần phát hiện hoặc cảnh báo

| Thay đổi ở provider contract | Tác động với Pact consumer hiện hữu |
|---|---|
| Xóa operation `GET /products/{sku}` | Không còn endpoint consumer cần |
| Chỉ mô tả `201` thay vì `200` | Lệch status consumer kỳ vọng |
| Đổi `application/json` thành chỉ `text/plain` | Lệch media type/giải mã |
| Đổi `price.amount` từ number thành string | Lệch kiểu dữ liệu |
| Đưa `price.amount` sang `pricing.value` | Lệch đường dẫn JSON |
| Đổi `price.currency` từ required sang optional | Có thể không đảm bảo trường consumer cần luôn có |
| Siết quy tắc request khiến giá trị consumer gửi không còn hợp lệ | Rủi ro breaking ở chiều request |
| Đổi ngữ nghĩa trường `price.amount` mà giữ nguyên kiểu number | Contract schema có thể không phát hiện, cần test nghiệp vụ |

Các kết luận cuối cùng phải được kiểm tra trên **bộ so sánh thực tế của nền tảng và phiên bản đang dùng**. Không giả định mọi đặc điểm của OpenAPI, đặc biệt các biến thể phức tạp như `oneOf`/`anyOf`, điều kiện trong schema hoặc behavior phụ thuộc state, đều được hỗ trợ tương đương.

## 9. Một breaking change qua hai quy trình

Giả sử team catalog muốn sửa API từ:

```json
{
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

thành:

```json
{
  "price": "89.90 VND"
}
```

### 9.1. Với Pact provider verification truyền thống

Consumer giữ Pact cũ với `price.amount` kiểu number. Khi provider verifier gọi phiên bản catalog mới trong provider state tương ứng, Pact so khớp response thực với interaction và báo lỗi vì `price` không còn là object đúng cấu trúc. Kết quả gắn với cặp version cụ thể.

### 9.2. Với bidirectional contract testing

Quy trình gồm những bằng chứng độc lập:

1. Consumer Pact của checkout version đang hoạt động vẫn yêu cầu `price.amount` và `price.currency`.
2. Provider cập nhật OpenAPI version mới để khai báo `price` là string.
3. Provider chạy conformance tests và chứng minh code mới phù hợp với OpenAPI mới.
4. Provider publish OpenAPI mới cùng verification result của build mới.
5. Nền tảng BDCT so sánh Pact của checkout với provider contract mới và phát hiện khác biệt cấu trúc.
6. Release gate không nên cho phép provider mới thay thế bản đang chạy khi checkout cũ vẫn cần object giá.

**Điểm đáng nhớ:** provider conformance test có thể **PASS**, bởi implementation và OpenAPI mới đều dùng `price` string; nhưng phép đối chiếu consumer-provider vẫn có thể **FAIL** do checkout cũ chưa nâng cấp. Chính hai nguồn bằng chứng độc lập giúp tránh đánh đồng “provider đúng với tài liệu của mình” với “provider tương thích consumer”.

### 9.3. Lộ trình chuyển đổi an toàn

Một hướng là mở rộng trước, thu hẹp sau:

1. Giữ endpoint/field cũ cho checkout version đang chạy.
2. Công bố định dạng mới ở field hoặc endpoint khác, nếu phù hợp với thiết kế API.
3. Consumer nâng cấp logic và publish Pact mới với version mới.
4. Provider cập nhật OpenAPI, kiểm tra conformance và publish kết quả mới.
5. Kiểm tra tương thích cho các consumer version hiện còn triển khai.
6. Chỉ ngừng hỗ trợ định dạng cũ khi dữ liệu deployment cho thấy không còn consumer cần nó.

Nếu hai định dạng không thể cùng tồn tại do ngữ nghĩa xung đột, cần API versioning hoặc kế hoạch phát hành có điều phối thay vì cố giữ một schema mô tả mơ hồ cho cả hai.

## 10. Dữ liệu, trạng thái và tính cô lập trong BDCT

Một khác biệt thực tế giữa hai chiến lược là **ai chịu trách nhiệm thiết lập dữ liệu provider**.

Trong Pact CDCT, consumer có thể khai báo `given("product sku-42 is available")` và provider tạo `@State(...)` handler để set up trạng thái cho từng interaction.

Trong BDCT, provider không nhất thiết nhận `given` đó rồi tự động seed fixture. Team provider sở hữu **bộ test conformance riêng** và phải tự xác định cách tạo những dữ liệu cần thiết để kiểm tra các operation của OpenAPI. Nếu provider không kiểm tra SKU tồn tại, không tồn tại, giá thiếu hoặc lỗi validation, đặc tả có thể được publish cùng một bằng chứng quá hẹp.

Một chiến lược fixture đáng tin cho Spring:

- Dùng database test riêng, container hoặc schema cô lập khỏi môi trường khác.
- Tạo `sku-42` có giá hợp lệ và `sku-missing` không tồn tại.
- Kiểm tra cả `200` và `404` theo OpenAPI nếu consumer có xử lý hai nhánh.
- Dùng ID/timestamp cố định; tránh dữ liệu ngẫu nhiên làm test không tái lập.
- Reset trạng thái trước mỗi test hoặc giữ transaction isolation phù hợp.
- Kiểm soát phụ thuộc ngoài như pricing engine, inventory service để không biến test contract thành E2E không ổn định.
- Không dùng tài khoản, token hoặc dữ liệu khách hàng thật trong fixture và artifact.

BDCT **giảm nhu cầu provider duy trì provider state handler riêng theo từng Pact**, nhưng **không loại bỏ nhu cầu cô lập dữ liệu**. Trách nhiệm thiết kế dữ liệu dịch chuyển từ consumer-specific interaction setup sang provider-owned conformance suite.

## 11. Phiên bản: phải ghép đúng consumer contract, provider contract và kết quả test

Một lỗi nghiêm trọng là publish OpenAPI “mới nhất” nhưng kết quả conformance thuộc về build hôm trước. Khi đó hai nguồn bằng chứng không cùng đại diện một ứng dụng.

Các đơn vị version cần được tách rõ:

| Đơn vị | Ví dụ | Vai trò |
|---|---|---|
| Consumer participant | `checkout-service` | Danh tính ứng dụng tiêu thụ API |
| Consumer application version | `c84f2a1` | Bản build tạo Pact |
| Provider participant | `catalog-api` | Danh tính ứng dụng cung cấp API |
| Provider application version | `p18b7d3` | Bản build được kiểm chứng với OpenAPI |
| OpenAPI `info.version` | `1.0.0` | Nhãn version của API/document, không thay thế application version |
| Consumer contract | Pact JSON của `c84f2a1` | Yêu cầu tích hợp từ consumer |
| Provider contract | OpenAPI đã verify của `p18b7d3` | Cam kết về giao diện |
| Verification result | PASS/FAIL + metadata của `p18b7d3` | Bằng chứng runtime tuân thủ đặc tả |
| Environment | `staging` / `production` | Vị trí version đã hoặc sẽ triển khai |

Khi publish một provider contract, cần đảm bảo:

1. File OpenAPI đúng bản build đang kiểm thử.
2. Verification report chứng minh phạm vi conformance phù hợp và được tạo từ cùng build.
3. Provider name không đổi giữa các lần publish/verify.
4. Application version là bất biến; không dùng `latest` làm danh tính build.
5. Branch và environment được lưu theo cơ chế riêng, không nhúng vào participant name.
6. Deployment records được cập nhật đúng để cổng triển khai biết những consumer versions còn tồn tại.

Một “compatible” kết hợp từ consumer Pact mới và provider OpenAPI cũ không trả lời đúng câu hỏi về production nếu version đang chạy khác với version được kiểm tra.

## 12. Quy trình CI/CD mẫu cho PactFlow BDCT

Dưới đây là trình tự **kiến trúc** có thể áp dụng cho pipeline. Tên job và cơ chế publish cụ thể cần được ánh xạ vào CLI/API của phiên bản PactFlow mà tổ chức sử dụng.

```text
Consumer CI: checkout-service
  1. Build mã consumer.
  2. Chạy Pact consumer tests với HTTP client thật + mock.
  3. Kiểm tra pact file được sinh đủ interaction, đúng identity.
  4. Publish consumer pact với consumer SHA và branch.
  5. Lưu Pact artifact phục vụ truy vết.

Provider CI: catalog-api
  6. Build provider từ commit cụ thể.
  7. Tạo hoặc đóng băng OpenAPI của chính build đó.
  8. Chạy OpenAPI conformance tests trên provider thật.
  9. Lưu verification report; fail nếu verification không đạt.
 10. Publish provider contract + verification result
     với provider SHA và branch.

Compatibility/release CI
 11. Nền tảng BDCT đối chiếu consumer/provider contracts.
 12. Kiểm tra tương thích cho phiên bản sẽ deploy
     với những participant versions đang có ở môi trường đích.
 13. Chỉ triển khai khi đủ bằng chứng và chính sách cho phép.
 14. Ghi nhận deployment sau khi thực sự triển khai thành công.
```

### 12.1. Hai luồng có thể chạy độc lập

Consumer và provider không cần build cùng lúc. Consumer có thể publish Pact ở thời điểm checkout PR được tạo; provider có thể publish OpenAPI/report khi catalog thay đổi. Nền tảng đối chiếu các phiên bản phù hợp khi có đủ dữ liệu.

Tuy nhiên, “độc lập” **không** có nghĩa cho phép mọi version deploy mà không xét tương thích. Khi một hợp đồng mới chưa có provider contract hoặc verification result tương ứng, cần xác định cách pipeline xử lý **missing evidence**. Không được tự coi “không thấy FAIL” là “đã PASS”.

### 12.2. Hai cổng kiểm tra khác nhau

Một pipeline tốt phân biệt:

- **Provider conformance gate:** bản `catalog-api@p18b7d3` có đúng với OpenAPI được publish cho chính nó không?
- **Consumer-provider compatibility gate:** OpenAPI của `catalog-api@p18b7d3` có đáp ứng Pact của `checkout-service@c84f2a1` và các consumer đang hoạt động khác không?

Chỉ khi **cả hai** đủ bằng chứng mới có cơ sở quyết định triển khai. Các cổng này không thay thế test bảo mật, hiệu năng hoặc test nghiệp vụ xuyên dịch vụ.

### 12.3. Phân biệt tác vụ CLI theo nền tảng

Trong workflow Pact CDCT, nhiều team quen với lệnh `pact-broker publish` và `pact-broker can-i-deploy`. Với BDCT, việc publish **provider contract và provider verification result** đòi hỏi endpoint/công cụ phù hợp của PactFlow; không thể đơn giản đổi tên một Pact JSON thành `openapi.yaml` rồi gửi vào lệnh publish Pact consumer thông thường.

Một sơ đồ thao tác mang tính khái niệm:

```text
publish-consumer-contract(
  consumer = "checkout-service",
  version = "c84f2a1",
  contract = "checkout-service-catalog-api.json"
)

publish-provider-contract(
  provider = "catalog-api",
  version = "p18b7d3",
  contract = "openapi.yaml",
  verificationResults = "provider-conformance-report"
)

check-deployability(
  participant = "catalog-api",
  version = "p18b7d3",
  environment = "production"
)
```

Đây là **pseudo-API để mô tả dữ liệu pipeline**, không phải cú pháp CLI có thể chạy trực tiếp. Khi triển khai thực tế, cần dùng đúng lệnh, options, content type và định dạng verification report được **phiên bản PactFlow** của tổ chức chấp nhận. Mục đích không phải học thuộc flag, mà là không nhầm consumer pact với provider contract hay nhầm verification result của build khác.

## 13. BDCT và Spring Cloud Contract trong dự án Java/Spring

Spring Cloud Contract có hai khả năng hữu ích:

- Sinh provider verification tests từ Groovy/YAML contract DSL.
- Sinh stub artifact để consumer test client với mock HTTP độc lập với provider.

Một workflow SCC điển hình:

```text
Contract DSL
    |
    +--> Generated provider tests --> provider build PASS/FAIL
    |
    +--> Stub mappings / stubs JAR --> consumer Stub Runner tests
```

Trong khi đó, BDCT kiểu PactFlow:

```text
Consumer Pact ---------------------------+
                                          +--> Compatibility comparison
Provider OpenAPI + conformance results --+
```

**SCC stub JAR không tự động là một provider OpenAPI contract.** Generated SCC provider tests pass cũng không tự chứng minh rằng mọi operation trong một OpenAPI riêng đã được xác minh. Nếu muốn sử dụng SCC trong quy trình BDCT, phải xác định rõ:

1. **Nguồn chân lý:** contract nào là nguồn chuẩn — OpenAPI, SCC DSL hay source code được dùng để sinh đặc tả?
2. **Cách chuyển đổi:** nếu OpenAPI được tạo từ code hoặc DSL, làm sao đảm bảo không bị trôi lệch?
3. **Phạm vi conformance:** generated SCC tests chứng minh những phần nào của OpenAPI; cần test/validator bổ sung ở đâu?
4. **Artifact/version:** provider contract publish vào BDCT và verification report thực sự thuộc provider build nào?
5. **Consumer evidence:** consumer dùng Pact, SCC stub tests hay cả hai? Không nên giả định stub tests tự sinh consumer Pact.

Có thể dùng Pact ở ranh giới cross-team cần compatibility matrix, còn SCC cho contract/stub bên trong một nhóm Spring. Khi dùng song song, nên tránh hai nguồn kỳ vọng độc lập trên cùng một endpoint mà không có quy trình đồng bộ.

## 14. Lợi ích, hạn chế và các rủi ro cần quản lý

### 14.1. Lợi ích

**Tách chu kỳ phát triển.** Provider không cần sửa lại state handler mỗi khi consumer khác thêm một interaction nằm trong API đã công bố.

**Tận dụng OpenAPI sẵn có.** Nhiều Spring Boot provider đã có OpenAPI được duy trì và kiểm tra; BDCT có thể đưa nó vào quy trình đánh giá compatibility.

**Hỗ trợ hệ thống nhiều consumer.** Một provider contract có thể được đối chiếu với nhiều consumer contracts theo phiên bản mà không yêu cầu replay riêng từng Pact ở provider CI.

**Giảm coupling ở quy trình provider verification.** Nhóm provider chủ động conformance suite, môi trường và fixture của mình.

**Tách nguyên nhân thất bại.** “Provider implementation không tuân thủ OpenAPI” khác với “OpenAPI của provider không tương thích consumer Pact”.

### 14.2. Hạn chế

**Schema không nắm hết ngữ nghĩa.** Quy tắc nghiệp vụ, phân quyền, side effects, độ chính xác tính toán và hành vi thời gian thực không phải lúc nào cũng được OpenAPI biểu đạt đủ.

**Đặc tả có thể trôi lệch runtime.** Nếu OpenAPI được sinh từ annotation nhưng conformance tests không kiểm tra request/response thực tế, một build vẫn có thể lỗi ở production.

**Mức hỗ trợ của công cụ có giới hạn.** Những cấu trúc OpenAPI phức tạp, matcher đặc biệt, bất đồng bộ/message contracts hoặc content types không được hỗ trợ có thể cần phương pháp khác. Phải kiểm tra tính năng thực tế của nền tảng và phiên bản triển khai.

**Provider tests có thể thiếu bao phủ.** Chỉ verify nhánh `200` trong khi consumer phụ thuộc `404` thì evidence provider còn thiếu.

**Tương thích tĩnh không thay thế kiểm chứng tương tác sống.** Một Pact provider verifier truyền thống có thể phát hiện mismatch runtime ở đúng interaction; BDCT dựa trên sự chính xác của cả provider contract và verification suite.

**Vận hành phiên bản phức tạp.** Việc gắn sai SHA, branch, môi trường hoặc publish contract/report không cùng build tạo ra kết luận không đáng tin.

### 14.3. Bảng lựa chọn chiến lược

| Bối cảnh | Hướng phù hợp để xem xét |
|---|---|
| Consumer thay đổi nhanh; provider dễ chạy Pact verifier và thiết lập state | Pact CDCT truyền thống thường trực tiếp, dễ hiểu |
| Provider có OpenAPI được duy trì tốt và test tuân thủ độc lập | BDCT trên nền tảng hỗ trợ có thể giảm gánh nặng kiểm chứng từng Pact |
| Một provider phục vụ nhiều consumer độc lập, khác nhịp release | BDCT/PactFlow hữu ích nếu cần đối chiếu contract theo version |
| OpenAPI chỉ là tài liệu viết tay, hiếm khi được test | Chưa nên coi BDCT là bảo đảm mạnh; phải xây provider conformance suite trước |
| Nhiều logic phụ thuộc state, side effect và sequencing | Cần bổ sung integration/behavior tests; có thể ưu tiên replay interaction cho phần rủi ro cao |
| Tổ chức chỉ có Pact Broker OSS | Sử dụng Pact verification truyền thống hoặc đánh giá bổ sung nền tảng BDCT, không giả định tính năng có sẵn |
| Spring Boot/SCC đã quản lý test và stub | Có thể tiếp tục SCC; nếu đưa vào BDCT phải làm rõ OpenAPI và verification provenance |

Thực tế có thể **kết hợp**: dùng BDCT để bảo vệ tương thích schema trên nhiều consumer, còn một số tương tác quan trọng về thanh toán, cấp quyền hoặc quy tắc nghiệp vụ vẫn có integration tests hay Pact provider verification truyền thống. Đừng duy trì test trùng lặp vô nghĩa; mỗi lớp test cần có mục tiêu riêng.

## 15. Bài tập: xác định nguồn sai khi pipeline báo không tương thích

Giả sử build provider mới `catalog-api@p22` có kết quả:

```text
Provider OpenAPI conformance: PASS
Consumer Pact checkout-service@c17: compatible
Consumer Pact mobile-bff@m9: incompatible
Deployment target: production
```

Trong Pact của `mobile-bff@m9`, consumer đọc `product.price.amount` kiểu number. OpenAPI của `p22` khai báo `price.amount` là string.

Cách đọc kết quả:

1. **Provider conformance PASS** cho biết test của provider cho thấy implementation phù hợp đặc tả mới trong phạm vi được kiểm tra; nó không phủ nhận kết quả không tương thích với consumer.
2. **Checkout compatible** không có nghĩa mọi consumer compatible; checkout có thể không dùng field mà mobile cần.
3. **Mobile incompatible** chỉ ra một quan hệ tích hợp có nguy cơ breaking ở production.
4. Release gate cần biết `mobile-bff@m9` có đang chạy ở production không; nếu có, provider `p22` không nên deploy theo chính sách yêu cầu tương thích.
5. Đội phát triển có thể giữ field number cũ hoặc nâng cấp mobile và triển khai theo thứ tự an toàn.
6. Sau khi thay đổi, cần tạo **version mới**, publish Pact/OpenAPI/report mới và đánh giá lại, không sửa artifact cũ dưới cùng version bất biến.

Một tình huống khác cần suy nghĩ: provider OpenAPI vẫn khai báo `price.amount` là number, nhưng code mới thực tế trả string và conformance job chỉ kiểm tra `200`. Khi ấy so sánh hợp đồng có thể báo compatible, **nhưng bằng chứng provider tuân thủ OpenAPI là không đủ**. Cách khắc phục là sửa conformance suite để kiểm tra schema response thật, chứ không cố sửa Pact của consumer cho trùng hành vi lỗi.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Hai chiều” nghĩa là HTTP gọi qua lại hai hướng | Hai bên cung cấp hai loại hợp đồng/bằng chứng độc lập |
| “BDCT phải chạy Pact provider verifier” | BDCT theo mô hình PactFlow dùng provider contract + kết quả conformance và phép so sánh, không bắt buộc replay từng Pact |
| “Có OpenAPI là đủ” | Phải có kiểm tra provider thật tuân thủ đặc tả và publish kết quả phù hợp |
| “Pact Broker OSS mặc định có BDCT như PactFlow” | Cần phân biệt nền tảng và kiểm tra tính năng được hỗ trợ |
| “Provider tests pass nên consumer an toàn” | Còn phải so sánh với consumer contracts của các version đang hoạt động |
| “Comparison pass thì mọi nghiệp vụ đều đúng” | Contract/schema không bao phủ toàn bộ behavior, bảo mật, hiệu năng hoặc tích hợp đa dịch vụ |
| “OpenAPI info.version chính là build SHA” | API document version và application build version là hai khái niệm khác nhau |
| “SCC stub artifact là provider OpenAPI” | SCC và OpenAPI có định dạng/quy trình riêng; cần tích hợp có chủ đích |
| “Thiếu bằng chứng có nghĩa không có lỗi” | Thiếu pact, provider report hoặc deployment metadata là khoảng trống cần xử lý |
| “Chỉ cần provider đổi contract mới cho khớp code mới” | Vẫn phải giữ tương thích với consumer contract còn hoạt động |

## 17. Checklist triển khai BDCT trong Java/Spring

- [ ] Xác định rõ có sử dụng nền tảng hỗ trợ BDCT như PactFlow hay chỉ Pact Broker thông thường.
- [ ] Liệt kê consumer/provider participants, owners, repository và chu kỳ triển khai độc lập.
- [ ] Consumer tests thực sự chạy HTTP client với Pact mock server và sinh Pact JSON.
- [ ] Pact mô tả những request/response, status và schema mà consumer **thật sự phụ thuộc**.
- [ ] Provider có OpenAPI contract được quản lý có version, đúng với build sẽ triển khai.
- [ ] Provider conformance suite chạy trên Spring Boot runtime/test target thật, không chỉ validate cú pháp YAML.
- [ ] Phạm vi provider tests bao phủ các operation, status, error responses và dữ liệu quan trọng đã công bố.
- [ ] Provider fixture và dependencies được cô lập; không dùng database production hoặc dữ liệu nhạy cảm.
- [ ] Consumer Pact được publish đúng consumer name, immutable version và branch.
- [ ] Provider contract cùng verification result được publish đúng provider name, immutable version và branch.
- [ ] Hệ thống đối chiếu schema/matcher và xử lý đầy đủ trường hợp mismatch hoặc unsupported features.
- [ ] Cổng triển khai xem xét **mọi consumer version cần bảo vệ** trong môi trường đích.
- [ ] Missing evidence không bị coi thành compatibility PASS.
- [ ] Deployment record được cập nhật sau triển khai thành công.
- [ ] Các thay đổi loại bỏ/đổi kiểu field hoặc endpoint được chuyển đổi theo lộ trình.
- [ ] Nếu dùng SCC, đã phân biệt provider tests/stub artifact với OpenAPI và biết cách tránh nguồn contract bị lệch.
- [ ] Test nghiệp vụ, bảo mật, hiệu năng và integration vẫn được duy trì cho hành vi nằm ngoài hợp đồng schema.

## Kết luận

**Bi-directional contract testing** là chiến lược tách bằng chứng thành **consumer contract** và **provider contract được kiểm chứng**, rồi đối chiếu chúng theo từng phiên bản ứng dụng. Với Pact JVM, consumer thể hiện những gì mình thực sự dùng. Với OpenAPI và conformance tests, provider chứng minh những gì bản triển khai cam kết cung cấp. Nền tảng hỗ trợ BDCT như PactFlow kết nối hai loại bằng chứng để phát hiện thay đổi phá vỡ tích hợp trước khi triển khai.

Giá trị của BDCT không nằm ở việc chỉ cần “hai file hợp đồng”, mà ở **chuỗi truy vết hoàn chỉnh: consumer test → Pact version → OpenAPI của provider build → kết quả kiểm chứng provider → compatibility comparison → quyết định triển khai theo môi trường**. Khi version, fixture và tính đúng đắn của đặc tả được quản lý chặt chẽ, nhóm Java/Spring có thể giảm phụ thuộc lẫn nhau giữa CI pipelines mà vẫn duy trì kiểm soát tương thích ở ranh giới dịch vụ.

