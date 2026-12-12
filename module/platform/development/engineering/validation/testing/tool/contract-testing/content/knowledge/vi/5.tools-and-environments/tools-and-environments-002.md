# Tổng quan Spring Cloud Contract Verifier và Stub Runner

Khi một ứng dụng Spring gọi API của ứng dụng khác, lỗi tích hợp có thể xuất hiện dù cả hai bên đều vượt qua unit test: provider đổi tên trường JSON, chuyển mã lỗi `404` thành `200`, hoặc consumer gửi một request mà provider không còn chấp nhận. **Spring Cloud Contract (SCC)** giúp biến các kỳ vọng giao tiếp thành hợp đồng có thể thực thi. Hai thành phần thường đi cùng nhau là **Contract Verifier** và **Stub Runner**, nhưng chúng giải quyết hai nhu cầu khác nhau.

- **Spring Cloud Contract Verifier** đọc hợp đồng, **sinh test để xác minh provider** có thực sự cung cấp hành vi đã cam kết, và hỗ trợ sinh stub từ hợp đồng.
- **Spring Cloud Contract Stub Runner** **tìm, khởi chạy và quản lý các stub đã được đóng gói**, để consumer kiểm tra HTTP client, mapping và xử lý lỗi mà không cần chạy provider thật.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, nội dung thuộc chương **Công cụ và môi trường**, gắn với quy trình thực hành contract testing trong Java/Spring: thiết kế interaction, xác minh provider, sinh stub, cô lập dữ liệu, quản lý phiên bản artifact và đưa kiểm thử vào CI/CD. Bài này giải thích bản chất và luồng sử dụng của từng công cụ, sau đó xây dựng một ví dụ xuyên suốt giữa `checkout-service` và `catalog-service`.

## 1. Bức tranh tổng thể: một hợp đồng, hai phía cần kiểm chứng

Giả sử `checkout-service` gọi `catalog-service` để lấy giá sản phẩm. Consumer kỳ vọng:

```http
GET /api/products/SKU-42
Accept: application/json
```

Provider phải trả response có cấu trúc mà checkout hiểu được:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "price": {
    "amount": 125000,
    "currency": "VND"
  }
}
```

Thay vì mỗi nhóm tự dựng mock JSON riêng và hy vọng hai bản khớp nhau, SCC cho phép lưu một **định nghĩa hợp đồng** mô tả request/response mong đợi. Từ định nghĩa đó:

1. **Bên provider** chạy các test do Verifier sinh ra. Test gọi ứng dụng hoặc HTTP layer thật của provider và so sánh hành vi với hợp đồng.
2. **Bên consumer** tải stub do provider phát hành và dùng Stub Runner để khởi chạy HTTP server giả lập response theo hợp đồng.
3. Nếu provider sửa API làm test xác minh thất bại, nhóm provider có phản hồi sớm. Nếu consumer đổi cách gọi hoặc parse response làm test với stub thất bại, nhóm consumer có phản hồi sớm.
4. Khi cả hai phía dùng cùng phiên bản contract/stub phù hợp, nguy cơ hiểu khác nhau về giao tiếp giảm xuống.

```mermaid
flowchart TD
    C[Contract Groovy hoặc YAML] --> V[Spring Cloud Contract Verifier]
    V --> T[Test xác minh provider được sinh]
    T --> P[Provider Spring Boot thật]
    V --> S[Stub WireMock được sinh]
    S --> J[Artifact stubs JAR]
    J --> R[Spring Cloud Contract Stub Runner]
    R --> W[HTTP stub server]
    U[Consumer Spring Boot] -->|Gọi HTTP qua client thật| W
```

Sơ đồ thể hiện pipeline phổ biến nơi **provider giữ hợp đồng và phát hành stubs**. Nhóm consumer vẫn phải tham gia xác định nhu cầu: hợp đồng chỉ hữu ích khi mô tả những request và response consumer thực sự dùng. Có thể tổ chức kho hợp đồng dùng chung hoặc nguồn hợp đồng riêng nếu quy trình nhóm cần, nhưng phải thống nhất ai sửa, ai duyệt, ai xác minh và artifact nào là nguồn tin cậy.

## 2. Contract Verifier là gì?

**Spring Cloud Contract Verifier** là phần công cụ tích hợp với quá trình build/test của provider. Nó đọc các contract, chuyển chúng thành test mã Java (hoặc test theo cấu hình framework tương ứng) và chạy chúng để kiểm tra provider có đáp ứng hợp đồng hay không.

Với HTTP, một hợp đồng thường chứa:

| Thành phần | Ví dụ | Tác dụng |
|---|---|---|
| Mô tả interaction | “Tìm SKU-42 đã có giá VND” | Cho biết kịch bản đang xác minh |
| Request | `GET /api/products/SKU-42` | Gọi endpoint nào |
| Header/body đầu vào | `Accept: application/json`, JSON nếu có | Xác định những gì provider cần nhận |
| Response status | `200` hoặc `404` | Kiểm tra mã trạng thái |
| Header/body đầu ra | `Content-Type` và JSON giá | Kiểm tra giao diện trả về |
| Matcher | Chuỗi, số, regex, ngày giờ | Cho phép giá trị động khi cần |
| Setup test | Bản ghi SKU-42 ở test database | Tạo điều kiện để interaction chạy ổn định |

### 2.1. Verifier sinh ra cái gì?

Với cấu hình build phù hợp, plugin SCC tạo các artifact phục vụ hai mục đích:

- **Generated tests:** kiểm tra ứng dụng provider. Chúng có thể chạy qua MockMvc, RestAssuredMockMvc, WebTestClient hoặc cơ chế thích hợp với cấu hình và phiên bản dự án.
- **HTTP stubs:** thường ở định dạng mapping/response của WireMock, được đóng gói thành artifact dùng cho consumer.

Verifier **không tự chứng minh mọi logic nội bộ của provider**. Nó kiểm tra những request/response được mô tả trong contract. Không có contract cho tình huống `404` thì test sinh ra từ contract `200` không tự kiểm tra nhánh lỗi `404`.

### 2.2. Base class cho generated tests

Test được sinh thường kế thừa một **base class** do nhóm provider cấu hình. Base class là nơi đặt cấu hình chạy ứng dụng, khởi tạo HTTP test context hoặc dữ liệu cố định. Ví dụ:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractVerifierBase {

    @Autowired
    private WebApplicationContext context;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Đây là **khung minh họa** cho provider sử dụng Spring MVC và RestAssuredMockMvc. Thư viện, import, framework test và phương thức setup phải phù hợp với phiên bản Spring Cloud Contract, Spring Boot và kiểu generated test đang dùng. Với WebFlux hoặc test trên cổng HTTP thật, cấu hình base test sẽ khác.

Không nên đặt logic tạo dữ liệu dùng chung mà khiến interaction này phụ thuộc interaction khác. Tình huống có nhiều dữ liệu cần dùng nên có fixture hoặc setup độc lập, có khả năng dọn dẹp sau khi test.

## 3. Stub Runner là gì?

**Spring Cloud Contract Stub Runner** tiêu thụ các stub được tạo ra từ contract và triển khai chúng dưới dạng HTTP endpoint có thể gọi trong test. Thành phần này đặc biệt hữu ích cho consumer vì:

- Consumer có thể gọi đúng **HTTP adapter production** của mình.
- Provider không cần khởi động trong môi trường test của consumer.
- Response, header và status được trả theo một artifact hợp đồng có phiên bản.
- Có thể khởi động nhiều stub service nếu consumer phụ thuộc vào nhiều provider.
- Stub Runner hỗ trợ lựa chọn chế độ lấy stub từ classpath, local repository hoặc remote artifact repository, tùy cấu hình.

Một HTTP stub thường được thực thi bằng **WireMock**: request từ consumer được so khớp với mapping, rồi stub trả response đã mô tả. Các quy tắc so khớp cần đủ cụ thể; nếu mapping quá rộng, một request sai path/query/body có thể vô tình vẫn nhận response đúng.

### 3.1. Stub Runner không thay thế Verifier

Chỉ chạy test consumer trước stub không chứng minh provider thật còn đáp ứng hợp đồng. Stub Runner có thể trả JSON hoàn toàn hợp lệ từ artifact cũ trong khi provider ở nhánh mới đã thay đổi API. Vì thế cần **provider verification trước khi phát hành stub mới**; consumer test và provider test nên cùng dựa vào contract đã được xác minh theo phiên bản.

### 3.2. Stub Runner không phải Pact Broker

Pact Broker chủ yếu quản lý **pact**, phiên bản consumer/provider, kết quả verification và thông tin triển khai, có thể hỗ trợ quyết định `can-i-deploy`. Stub Runner thuộc workflow của **Spring Cloud Contract** và thường lấy artifact `stubs` từ Maven repository hoặc classpath. Việc tải được stub không tự cung cấp ma trận tương thích triển khai như Pact Broker. Nếu kết hợp nhiều công cụ, phải xác định rõ nguồn hợp đồng, cách publish version và kiểm tra tương thích, tránh nghĩ chúng có cùng semantics.

## 4. Định nghĩa một hợp đồng HTTP với Spring Cloud Contract

Giả sử `catalog-service` là provider. Một file Groovy contract thường đặt dưới thư mục contract của dự án, ví dụ:

```text
catalog-service/
  src/
    test/
      resources/
        contracts/
          shouldReturnProduct.groovy
```

Nội dung mẫu:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Catalog returns the price for SKU-42"

    request {
        method GET()
        url "/api/products/SKU-42"
        headers {
            header 'Accept': 'application/json'
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            price: [
                amount: 125000,
                currency: "VND"
            ]
        )
    }
}
```

Mỗi phần có vai trò cụ thể:

- `request` xác định phương thức HTTP, path và các header/body mà consumer gửi.
- `response` định nghĩa status, header và JSON mà consumer mong nhận.
- `description` giúp đọc generated test hoặc lỗi verification.
- Giá trị `SKU-42` và `VND` thể hiện một kịch bản cụ thể. Nếu chúng là dữ liệu bắt buộc cho kịch bản này, có thể so khớp chính xác.
- `amount` được ghi là ví dụ cụ thể; nếu giá thực có thể thay đổi hợp lệ, cần thiết kế matcher phù hợp thay vì ràng buộc mãi `125000`.

Cú pháp Groovy minh họa hướng tiếp cận phổ biến trong SCC; dự án có thể chọn YAML DSL. **Không cần định nghĩa song song Groovy và YAML cho cùng interaction** nếu chúng tạo ra hai bản hợp đồng trùng lặp. Hãy chọn định dạng và quy tắc quản lý mà cả nhóm thống nhất.

### 4.1. Hợp đồng không phải ví dụ response chung chung

Một hợp đồng nên bắt nguồn từ hành vi consumer: checkout thực sự gọi path nào, đọc những trường nào và xử lý những status nào? Nếu checkout không dùng `category` hoặc `stock`, đừng sao chép toàn bộ response thực tế vào contract chỉ vì chúng có trong OpenAPI.

Cũng không nên dùng matcher `string` cho mọi trường. Nếu checkout chỉ hỗ trợ `currency="VND"`, một provider trả `USD` với kiểu string vẫn có thể phá vỡ nghiệp vụ. Matcher phải bảo vệ **giá trị hoặc kiểu dữ liệu consumer thực sự phụ thuộc**, không chỉ làm test dễ xanh.

## 5. Provider: triển khai endpoint và xác minh tự động

Giả sử controller của `catalog-service` trả dữ liệu sản phẩm. Một phiên bản giản lược:

```java
record ProductPrice(BigDecimal amount, String currency) {}

record ProductResponse(
    String sku,
    ProductPrice price
) {}

@RestController
@RequestMapping("/api/products")
class ProductController {

    private final ProductCatalog catalog;

    ProductController(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{sku}")
    ResponseEntity<ProductResponse> find(@PathVariable String sku) {
        return catalog.find(sku)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Ví dụ giả định `ProductCatalog.find` trả `Optional<ProductResponse>`. Các import, dependency và cách triển khai repository được lược bỏ. Để test contract thành công, phải có dữ liệu `SKU-42` trong môi trường test, có giá đúng theo contract.

### 5.1. Dữ liệu provider state trong SCC

Không phải lúc nào SCC cũng có một annotation provider-state giống Pact. Trong workflow thường gặp của Spring Cloud Contract, nhóm provider chuẩn bị dữ liệu thông qua **test base class, fixture, test profile, setup method hoặc hook tùy chỉnh**. Cần tránh phụ thuộc vào database dùng chung hoặc dữ liệu còn sót từ test trước.

Ví dụ ý tưởng về setup test:

```java
@BeforeEach
void prepareCatalog() {
    testCatalog.reset();
    testCatalog.put(
        "SKU-42",
        new ProductResponse(
            "SKU-42",
            new ProductPrice(
                new BigDecimal("125000"),
                "VND"
            )
        )
    );
}
```

`testCatalog` là một fake repository hoặc fixture được inject vào application context **chỉ cho môi trường kiểm thử**. Trong dự án thật, có thể dùng database test, Testcontainers hoặc data fixture phù hợp. Việc chuẩn bị data phục vụ test phải được ràng buộc với dữ liệu mà controller thật sử dụng.

### 5.2. Từ contract đến generated test

Quy trình build phổ biến của provider:

1. Contract được đọc từ thư mục đã cấu hình.
2. SCC plugin sinh test trong thư mục generated test sources.
3. Generated test gọi endpoint và so khớp response.
4. Test được chạy trong lifecycle build cùng các test cần thiết khác.
5. Khi verification qua, plugin có thể sinh các WireMock mappings và đóng gói `stubs` artifact cho consumer.

Không nên sửa trực tiếp file test đã sinh vì build tiếp theo có thể ghi đè. Sửa **contract gốc**, dữ liệu test hoặc code provider, sau đó để plugin tạo lại test.

Nếu verification thất bại, hãy phân biệt: request không map đúng endpoint; fixture chưa tạo dữ liệu; response bị sai status; header/body không khớp; hay cấu hình test framework sai. Không tự ý đổi contract chỉ để test xanh nếu nhu cầu consumer chưa đổi.

## 6. Cấu hình dự án provider: dependency, plugin và version

Spring Cloud Contract tích hợp với Maven và Gradle; ví dụ dưới đây minh họa **Maven**. Dự án cần quản lý phiên bản Spring Boot và Spring Cloud phù hợp thông qua BOM hoặc dependency management. Không tùy tiện phối một phiên bản plugin SCC với một dòng Spring Boot không tương thích.

Dependency test của provider:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Plugin Maven:

```xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <extensions>true</extensions>
  <configuration>
    <baseClassForTests>com.example.catalog.ContractVerifierBase</baseClassForTests>
    <testFramework>JUNIT5</testFramework>
  </configuration>
</plugin>
```

Đây là các đoạn cấu hình **minh họa đặt vào `pom.xml` phù hợp**, chưa bao gồm phần quản lý version, plugin build/test còn lại hoặc repository. Vị trí, option hỗ trợ và generated test framework cần kiểm tra theo **version SCC mà dự án chọn**. Lớp `com.example.catalog.ContractVerifierBase` phải có thật và khởi tạo được HTTP test context đúng theo generated tests.

Ở Gradle, plugin Spring Cloud Contract đóng vai trò tương tự: cấu hình nơi đọc contract, base class, nhiệm vụ sinh test và sinh stub. Tên task cụ thể và cấu hình có thể khác giữa các phiên bản, nhưng nguyên tắc không đổi: **contract → generated test → provider verification → stub artifact**.

### 6.1. Vì sao nên giữ version nhất quán?

Giả sử `catalog-service` phát hành `1.3.0`. Artifact ứng dụng và artifact stub phải gắn được với phiên bản đó, ví dụ:

```text
com.example:catalog-service:1.3.0
com.example:catalog-service:1.3.0:stubs
```

Ở Maven, `stubs` thường là **classifier** của một JAR, ví dụ:

```text
catalog-service-1.3.0-stubs.jar
```

Việc tách classifier giúp consumer tải **chỉ HTTP stub/mappings** mà không phải chạy ứng dụng provider. Consumer cần biết phiên bản stub nào phản ánh hợp đồng mà nó phải hỗ trợ. Nếu CI tự động chọn “bản mới nhất” không kiểm soát, một build consumer có thể đột ngột hỏng khi provider phát hành phiên bản mới.

## 7. Artifact stub: nơi chia sẻ hợp đồng có thể thực thi

Một stub JAR thường chứa nội dung đủ để WireMock dựng response theo những request được mô tả trong contract. Trong quy trình Maven, artifact được cài vào local repository hoặc publish lên artifact repository của tổ chức.

Các nguồn Stub Runner có thể sử dụng:

| Chế độ | Nguồn stub | Thường dùng khi |
|---|---|---|
| `CLASSPATH` | Stub nằm sẵn trên test classpath | Test tự chứa, không cần tải từ repository |
| `LOCAL` | Artifact từ local Maven repository | Phát triển trên máy cá nhân hoặc pipeline đã chuẩn bị artifact |
| `REMOTE` | Artifact repository cấu hình | Nhiều nhóm dùng một repository chung trong CI |

Chế độ là cơ chế **resolve và nạp artifact**, không phải mức độ tin cậy của hợp đồng. Dù lấy stub từ đâu, cần có quy ước **phiên bản, nguồn phát hành và quyền truy cập**.

### 7.1. Không nhầm stub JAR với provider đang chạy

Stub JAR không chứa một bản provider có đầy đủ database, cache, scheduler, logic phức tạp và hệ thống phụ thuộc. Stub Runner khởi động **stub HTTP server** theo mappings. Điều này làm test nhanh và ít phụ thuộc hạ tầng, nhưng cũng có giới hạn: stub chỉ đáp ứng những request và response đã được mô tả. Một request không có mapping có thể trả lỗi mặc định, không nhất thiết là hành vi mà provider thật sẽ trả trong production.

### 7.2. Quy trình publish nên kiểm soát chất lượng

Thứ tự hợp lý là: **sinh test → xác minh provider → sinh/đóng gói stub → publish**. Nếu publish stub từ một contract chưa được provider xác minh, consumer có thể dùng một kỳ vọng mà provider thật chưa từng đáp ứng.

Trong CI, artifact repository credentials nên được lấy từ secret store hoặc biến môi trường. Không ghi token, password hoặc URL chứa thông tin xác thực vào contract hay stub được commit.

## 8. Consumer: dùng Stub Runner trong kiểm thử Spring Boot

Với `checkout-service`, cần test HTTP client đang gọi `catalog-service`. Dependency test thường dùng:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
  <scope>test</scope>
</dependency>
```

Định nghĩa một adapter đơn giản dùng `RestClient` (Spring Framework 6.1+/Spring Boot 3.2+):

```java
record PriceDto(BigDecimal amount, String currency) {}

record ProductDto(String sku, PriceDto price) {}

final class CatalogClient {
    private final RestClient http;

    CatalogClient(String baseUrl) {
        this.http = RestClient.create(baseUrl);
    }

    ProductDto getProduct(String sku) {
        return http.get()
            .uri("/api/products/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(ProductDto.class);
    }
}
```

Đoạn mã này đại diện cho **adapter production**. Test nên gọi chính lớp đó để bảo vệ cách dựng URL, gửi header và deserialize JSON.

### 8.1. Một ví dụ dùng Stub Runner với local Maven repository

Giả sử trước đó provider đã cài artifact `com.example:catalog-service:1.3.0:stubs` vào Maven local repository.

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:1.3.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CatalogClientStubTest {

    @Autowired
    private StubFinder stubFinder;

    @Test
    void checkoutReadsCatalogPrice() {
        var url = stubFinder.findStubUrl(
            "com.example",
            "catalog-service"
        );

        CatalogClient client =
            new CatalogClient(url.toString());

        ProductDto product =
            client.getProduct("SKU-42");

        assertNotNull(product);
        assertEquals("SKU-42", product.sku());
        assertEquals(
            0,
            new BigDecimal("125000")
                .compareTo(product.price().amount())
        );
        assertEquals("VND", product.price().currency());
    }
}
```

Đây là ví dụ JUnit 5; cần import, cấu hình Spring Boot test, repository và phiên bản dependency tương ứng. `StubFinder` tra cứu địa chỉ stub HTTP đang chạy. Stub Runner có thể cấp cổng động, tránh tranh chấp cổng giữa các test job. Tùy phiên bản API, nhóm có thể dùng cách inject cổng như `@StubRunnerPort` hoặc cấu hình địa chỉ stub trực tiếp qua test property.

Điểm cần kiểm tra là **request do `CatalogClient` thực sự gửi có khớp stub mapping không**, và response từ stub có được adapter parse thành kiểu Java mà checkout sử dụng hay không.

### 8.2. Nếu ứng dụng consumer dùng bean có base URL từ cấu hình

Trong ứng dụng thực, `CatalogClient` thường là Spring bean dùng property `catalog.base-url`. Test nên cấu hình property đó trỏ tới stub URL. Có thể dùng cơ chế dynamic property hoặc test configuration phù hợp với lifecycle Stub Runner đang áp dụng. Tránh cho test gọi một URL cố định tới môi trường shared dev, bởi lúc đó test không còn cô lập khỏi provider.

Một nguyên tắc quan trọng: **không dùng stub để “mock toàn bộ business service consumer”**. Stub chỉ thay thế boundary HTTP phía provider; mapping, validation và quyết định nghiệp vụ ở consumer vẫn phải được thực thi.

## 9. Kiểm thử tình huống lỗi bằng contract và stub

Nếu checkout còn xử lý sản phẩm không tồn tại, cần contract khác cho `404`. Ví dụ:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Unknown SKU returns 404"

    request {
        method GET()
        url "/api/products/UNKNOWN"
        headers {
            header 'Accept': 'application/json'
        }
    }

    response {
        status NOT_FOUND()
    }
}
```

Ở provider, generated test xác minh `GET /api/products/UNKNOWN` trả `404`. Ở consumer, Stub Runner phục vụ chính tình huống đó, và test nên gọi adapter thật để kiểm tra exception hoặc giá trị fallback mà checkout mong đợi.

```java
@Test
void missingProductIsMappedToDomainError() {
    var stubUrl = stubFinder.findStubUrl(
        "com.example",
        "catalog-service"
    );

    CatalogClient client =
        new CatalogClient(stubUrl.toString());

    assertThrows(
        ProductNotFoundException.class,
        () -> checkoutPricingService.withCatalogClient(client)
            .priceFor("UNKNOWN")
    );
}
```

Đây là **ví dụ định hướng thiết kế**: `checkoutPricingService.withCatalogClient(...)` đại diện cho cách kết nối adapter thực vào nghiệp vụ, cần thay bằng API có thật trong dự án. Nếu adapter `CatalogClient` hiện tại chỉ dùng `retrieve().body(...)` và chưa map `404` sang `ProductNotFoundException`, test này **sẽ không qua** cho đến khi bổ sung xử lý lỗi tương ứng. Điều đó cho thấy contract test có tác dụng khi kiểm tra hành vi thật, chứ không chỉ JSON giả.

Các tình huống `400`, `401`, `409`, `429` hoặc `503` chỉ nên thêm khi consumer có nhánh xử lý cần bảo vệ. Tránh tạo hàng chục stub không liên quan chỉ vì provider có thể trả nhiều status.

## 10. Matching rule, dữ liệu động và độ chặt của test

Contract chứa các giá trị thay đổi giữa các lần gọi cần được thiết kế bằng **matcher**. Ví dụ một provider sinh UUID mới mỗi khi tạo đơn:

```json
{
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING"
}
```

Nếu hợp đồng khóa `orderId` bằng một giá trị ví dụ cố định thì provider test sẽ thất bại ở những lần tạo ID hợp lệ khác. Nếu chỉ yêu cầu `orderId` là chuỗi bất kỳ thì test có thể bỏ lọt ID sai định dạng.

Spring Cloud Contract hỗ trợ khái niệm **giá trị mẫu cho stub** và **matcher dùng trong test phía provider**. Mẫu Groovy khái niệm:

```groovy
response {
    status CREATED()
    body([
        orderId: $(consumer(regex(
            '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-' +
            '[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}'
        )), producer('550e8400-e29b-41d4-a716-446655440000')),
        status: 'PENDING'
    ])
}
```

Ở **response DSL**, matcher phía `consumer(...)` được dùng trong kiểm tra response thực tế ở provider; giá trị `producer(...)` là ví dụ cụ thể có thể đưa vào stub. Cú pháp hỗ trợ và cách sinh test tùy dòng phiên bản SCC, vì vậy cần đối chiếu khi triển khai.

Không có một matcher duy nhất cho mọi dữ liệu động. UUID, ngày giờ, số tiền, enum và quan hệ giữa các trường cần ràng buộc khác nhau. Ví dụ, `expiresAt > createdAt` là một **bất biến nghiệp vụ**, không thể chứng minh chỉ bằng cách matcher mỗi field đều giống timestamp.

## 11. Dữ liệu cô lập và tính xác định

Contract test không cần phụ thuộc vào toàn bộ dữ liệu production. Ngược lại, **dữ liệu kiểm thử phải xác định và tái lập được**.

### 11.1. Provider test

- Tạo riêng SKU đã thỏa thuận, ví dụ `SKU-42`, trong database test hoặc fake repository.
- Với contract `404`, bảo đảm `UNKNOWN` thực sự không tồn tại trong cùng môi trường.
- Reset test data trước mỗi kịch bản hoặc dùng isolation strategy phù hợp.
- Không phụ thuộc thứ tự contract test; pipeline có thể chạy test song song.
- Dùng Clock được inject nếu API có timestamp và rule phụ thuộc “hiện tại”.
- Với database, cache hoặc message broker, chọn môi trường test riêng/Testcontainers/mock dependency phù hợp với cấp độ verification cần bảo vệ.

### 11.2. Consumer test

- Stub Runner nên dùng artifact có version rõ ràng.
- Không gọi trực tiếp provider đang chạy trong môi trường chia sẻ.
- Đặt lại trạng thái application test và request context giữa các test.
- Tách các trường hợp thành công, không tìm thấy và lỗi có ý nghĩa; tránh request mập mờ trùng nhiều mapping.
- Tránh assert các trường động theo đúng giá trị ví dụ nếu consumer chỉ cần type/format và parse được.

### 11.3. Giới hạn cần nhớ

Stub Runner không mô phỏng đầy đủ tính đồng thời, race condition, transaction, cache, network timeout hay circuit breaker của provider thật. Contract test cũng không thay thế end-to-end test cho toàn bộ luồng nghiệp vụ. Dùng unit test cho logic nội bộ, provider integration test cho hành vi phức tạp và E2E test chọn lọc cho các rủi ro trải qua nhiều service.

## 12. Cách gỡ lỗi khi test với Verifier hoặc Stub Runner thất bại

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Plugin không sinh test | Sai thư mục contract, chưa áp dụng plugin hoặc cấu hình sai lifecycle | Kiểm tra contract location, build plugin và output generated tests |
| Generated test không chạy | Base class sai tên, thiếu setup MockMvc/WebTestClient hoặc dependency test | Kiểm tra classpath, framework và cấu hình base test |
| Provider verification trả `404` khi mong `200` | Path sai hoặc fixture không có SKU | Đối chiếu request và tạo dữ liệu test |
| Provider verification sai body | DTO/serialization khác contract, matcher quá chặt hoặc sai kiểu | So sánh response thực với yêu cầu consumer |
| Stub Runner không tìm thấy artifact | Sai `groupId/artifactId/version/classifier`, chưa install/publish, sai repository | Kiểm tra coordinates và nguồn resolve |
| Consumer nhận connection refused | Stub chưa được khởi chạy hoặc port/base URL sai | Lấy URL từ Stub Runner thay vì tự đoán cổng |
| WireMock trả `404` không mong đợi | Request không khớp mapping (path/query/header/body) | Kiểm tra request journal/log mapping của stub |
| Consumer deserialize lỗi | Stub có JSON khác DTO hoặc cấu hình Jackson không tương thích | Sửa contract/adapter theo thỏa thuận |
| Test chỉ lỗi trong CI | Không có artifact local, sai version, race port, khác timezone | Dùng repository CI rõ ràng, pin version, cổng động, thời gian tường minh |

Một ví dụ: contract định nghĩa `GET /api/products/SKU-42` nhưng consumer thực gửi `GET /api/products/SKU-42?includePrice=true`. Tùy kiểu matching của stub, request có thể không khớp hoặc được chấp nhận quá rộng. Người viết test cần biết các thành phần query có quan trọng với consumer/provider không và chọn matcher đủ chặt để phát hiện thay đổi phá vỡ.

Khi gỡ lỗi, hãy ưu tiên đối chiếu **request thực** (method, path, query, header, body), **mapping stub**, **response thực của provider** và **phiên bản stub artifact**. Không sửa dữ liệu mock bằng tay để che một hợp đồng không đồng bộ giữa hai nhóm.

## 13. Spring Cloud Contract so với Pact trong cùng bài toán

Cả hai hệ sinh thái có thể giúp kiểm tra ranh giới API, nhưng nhấn mạnh những workflow khác nhau.

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Nguồn hợp đồng phổ biến | Contract Groovy/YAML thường do provider quản lý hoặc chia sẻ | Pact interaction do consumer test sinh |
| Provider verification | Verifier sinh test từ contract | Pact provider verification kiểm tra pact |
| Consumer test | Stub Runner tải/chạy stub; consumer gọi client thật | Mock server của Pact chạy trong consumer test |
| Artifact trao đổi | Stub JAR/mapping, thường qua Maven repository | Pact file và kết quả verification, thường qua Pact Broker |
| Quản lý triển khai | Do pipeline và quy trình versioning của nhóm tổ chức | Pact Broker hỗ trợ matrix và `can-i-deploy` khi cấu hình đầy đủ |
| Điểm mạnh | Tự động sinh provider test và stub trong hệ sinh thái Spring | Consumer mô tả trực tiếp tương tác mình cần dùng |

Không có công cụ nào tự quyết định hợp đồng nào phù hợp nghiệp vụ. Dù contract do consumer viết hay provider quản lý, hai bên vẫn cần thống nhất hành vi được hỗ trợ, xử lý breaking change và thời điểm chấm dứt hỗ trợ phiên bản cũ.

Khi thay đổi API, không nên chỉ chạy generated provider test với contract mới. Cần xác nhận consumer còn triển khai thực tế đã cập nhật hoặc vẫn có hợp đồng/stub được hỗ trợ. Nếu dùng Maven artifact version cố định, việc phát hành stub mới không tự sửa các consumer vẫn phụ thuộc vào phiên bản cũ.

## 14. Đưa Verifier và Stub Runner vào CI/CD

Một pipeline thực tế có thể chia theo trách nhiệm nhóm:

### Pipeline provider (`catalog-service`)

1. Checkout mã nguồn và contract phiên bản hiện tại.
2. Build ứng dụng và chuẩn bị database/dependency test độc lập.
3. Sinh generated tests từ SCC contract.
4. Chạy provider verification; nếu fail thì dừng phát hành.
5. Tạo và đóng gói WireMock stub mappings vào `stubs` artifact.
6. Publish artifact tương ứng với phiên bản provider lên repository đã cấu hình.
7. Ghi lại version/commit của provider cùng artifact để truy vết.

### Pipeline consumer (`checkout-service`)

1. Checkout consumer, build và chạy unit test.
2. Resolve một phiên bản stub được chỉ định từ local/remote repository.
3. Dùng Stub Runner khởi chạy HTTP stub server.
4. Cấu hình HTTP client production của consumer gọi stub URL.
5. Chạy các test thành công/lỗi, parse response và logic sử dụng dữ liệu.
6. Nếu pass, tiếp tục các kiểm tra và bước deploy được nhóm yêu cầu.

**Không nên dùng “latest” vô điều kiện** trong build yêu cầu tái lập. Pin version giúp cùng commit consumer luôn kiểm tra với cùng artifact; khi muốn nâng compatibility baseline thì cập nhật version có chủ đích.

### Khi hai nhóm thay đổi không đồng bộ

Một thay đổi response như `price.amount` từ JSON number thành string có thể khiến generated provider test thất bại nếu contract vẫn yêu cầu number. Nếu provider cập nhật contract để nhận string và publish stub mới, consumer đang dùng `BigDecimal` từ number cũng có thể fail khi chạy với stub mới. Cần quy trình chuyển đổi: phối hợp thay đổi ở consumer, duy trì tương thích nếu cần, xác minh với các phiên bản còn chạy, rồi mới loại bỏ hành vi cũ.

Lưu ý: việc provider test pass với contract của **phiên bản mới** không tự chứng minh nó còn tương thích với **mọi consumer đang triển khai**. Việc kiểm tra phiên bản và chính sách deploy phải được tổ chức thêm trong pipeline.

## 15. Bài tập tự đánh giá luồng công cụ

Giả sử provider định nghĩa hai contract:

- `GET /api/products/SKU-42` trả `200` với `price.amount` là số và `price.currency="VND"`.
- `GET /api/products/UNKNOWN` trả `404`.

Sau build, provider phát hành `catalog-service-1.3.0-stubs.jar`. Consumer dùng `CatalogClient` để lấy giá và xử lý sản phẩm không tồn tại.

Hãy trả lời:

1. Contract Verifier chạy ở **bên nào**, kiểm tra thứ gì?
2. Stub Runner chạy ở **bên nào**, lấy artifact nào và mở HTTP server làm gì?
3. Nếu Stub Runner trả đúng JSON nhưng provider thật đã đổi `amount` thành chuỗi, bài test nào phải phát hiện?
4. Nếu consumer gửi nhầm `/api/product/SKU-42` (thiếu chữ `s`), bài test nào có thể phát hiện?
5. Nếu provider đã đổi logic giá nhưng contract vẫn khóa số `125000`, test fail có luôn nghĩa là provider sai không?
6. Khi consumer lên phiên bản mới hỗ trợ cả `USD`, cần cập nhật contract và adapter theo trình tự nào để không làm hỏng bản đang chạy?
7. Vì sao consumer test với stub không đủ chứng minh thao tác end-to-end có thể hoàn tất trên production?

**Gợi ý:** Verifier ở pipeline provider sinh và chạy test xác minh response thật; Stub Runner ở pipeline consumer chạy mappings đã phát hành. Provider verification cần bắt lỗi đổi kiểu dữ liệu nếu contract yêu cầu number; consumer test gọi adapter thật có thể bắt sai path. Giá trị ví dụ quá chặt có thể gây lỗi giả: cần kiểm tra consumer thực sự phụ thuộc gì. Với thay đổi tiền tệ, hai nhóm phải xác định version còn hỗ trợ trước khi bỏ quy tắc cũ.

## 16. Checklist trước khi đưa vào dự án

- [ ] Đã xác định đúng consumer, provider và interaction nghiệp vụ.
- [ ] Contract mô tả method, path, request header/body, response status/header/body thực sự được sử dụng.
- [ ] Đã lựa chọn Groovy DSL hoặc YAML DSL nhất quán.
- [ ] Provider cấu hình Spring Cloud Contract Verifier plugin và dependency tương thích.
- [ ] Base class của generated tests khởi động đúng ứng dụng/HTTP test context.
- [ ] Dữ liệu provider test độc lập, có thể reset và tái lập.
- [ ] Generated tests được chạy trước bước publish.
- [ ] Stub artifact có `groupId:artifactId:version:stubs` rõ ràng.
- [ ] Stub Runner resolve artifact từ đúng classpath/local/remote repository.
- [ ] Consumer test gọi HTTP adapter production thay vì dựng một request riêng không liên quan.
- [ ] Test bao phủ các status/error mà consumer có xử lý quan trọng.
- [ ] Matcher cho giá trị động không quá chặt và không quá thoáng.
- [ ] CI dùng version có thể truy vết, kiểm soát credential repository và kiểm tra breaking change.
- [ ] Hiểu giới hạn của stub và duy trì integration/E2E test ở nơi cần thiết.

**Contract Verifier bảo vệ lời hứa từ phía provider; Stub Runner giúp consumer kiểm tra cách mình sử dụng lời hứa đó.** Khi cùng dựa vào contract có nguồn gốc và phiên bản rõ ràng, hai nhóm Spring có thể phát triển độc lập, phát hiện lỗi giao tiếp sớm và giảm chi phí dựng môi trường tích hợp lớn cho mỗi lần chạy test.
