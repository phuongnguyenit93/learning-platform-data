# Mô phỏng thay đổi phá vỡ tương thích và đọc kết quả

## 1. Mục tiêu của bài thực hành

Trong dự án này, bạn sẽ dựng một tình huống gần với quy trình phát triển microservice: consumer phụ thuộc vào một HTTP response, provider thay đổi cách biểu diễn JSON, rồi nhóm phải đọc bằng chứng kiểm thử để xác định thay đổi có phá vỡ tích hợp hay không.

Ta dùng hai ứng dụng Java/Spring:

- `checkout-service` là consumer, gọi API sản phẩm để quyết định có thể tạo đơn.
- `product-provider` là provider, cung cấp `GET /products/{id}`.

Consumer cần field `available` kiểu boolean. Provider ban đầu trả đúng field này. Sau đó ta cố ý đổi tên field thành `isAvailable` và đổi kiểu thành string. Provider unit test vẫn có thể xanh, nhưng consumer contract verification phải phát hiện mismatch.

Luồng thực hành:

```text
Baseline API
   |
   v
Consumer test tạo Pact
   |
   v
Publish Pact lên Pact Broker
   |
   v
Provider verify Pact -> PASS
   |
   v
Mô phỏng provider breaking change
   |
   v
Provider verify Pact -> FAIL
   |
   v
Đọc diff / verification / version matrix
   |
   v
Sửa provider tương thích hoặc lập migration
   |
   v
Verify lại -> PASS -> can-i-deploy
```

Bài tập sử dụng Pact và Pact Broker làm luồng chính. Một phần mở rộng dùng Spring Cloud Contract (SCC) để sinh provider tests/stubs từ DSL, qua đó so sánh hai cách quản lý contract. Mục tiêu là hiểu bằng chứng và cách đọc kết quả; các lệnh và code dưới đây là mẫu thực hành cần điều chỉnh theo version plugin/dependency mà dự án chọn. Không có lệnh nào được thực thi trong khi soạn bài.

Sau khi hoàn thành, bạn có thể:

1. Tạo một consumer contract từ HTTP client interaction thật.
2. Publish Pact với version consumer bất biến.
3. Chạy provider verification và đọc kết quả PASS/FAIL.
4. Tạo breaking change có chủ đích và xác định assertion thất bại.
5. Phân biệt lỗi implementation, lỗi contract, lỗi setup và thiếu verification.
6. Đọc version/matrix trong Pact Broker và chạy can-i-deploy đúng candidate.
7. Khôi phục tương thích hoặc thực hiện thay đổi theo Expand–Migrate–Contract.
8. Hiểu SCC DSL, generated provider tests và stub có thể bổ sung cho bài thực hành.

## 2. Phạm vi và giả định

Ví dụ dùng:

| Thành phần | Vai trò |
|---|---|
| Java 17+ | Runtime cho hai ứng dụng |
| Spring Boot | Web API và HTTP client |
| Pact JVM | Consumer test, Pact file và provider verification |
| Pact Broker | Lưu Pact, verification result, branch và deployment metadata |
| Spring Cloud Contract | Phần mở rộng provider DSL, generated tests và stubs |
| Git commit SHA | Version bất biến của mỗi application build |

Các version cụ thể của Spring Boot, Pact JVM, SCC, Gradle và plugin phải được pin theo ma trận tương thích mà dự án lựa chọn. Không sao chép version rời rạc từ ví dụ này vào một dự án đang dùng Spring/Gradle khác mà chưa kiểm tra compatibility.

Tổ chức thư mục minh họa:

```text
contract-lab/
├── checkout-service/
│   ├── build.gradle
│   └── src/
│       ├── main/java/example/checkout/
│       │   ├── ProductClient.java
│       │   └── ProductDto.java
│       └── test/java/example/checkout/
│           └── ProductClientPactTest.java
└── product-provider/
    ├── build.gradle
    └── src/
        ├── main/java/example/product/
        │   ├── ProductApplication.java
        │   └── ProductController.java
        └── test/java/example/product/
            └── ProductProviderPactTest.java
```

Hai ứng dụng có build và version độc lập. Trong monorepo, không dùng một biến version duy nhất cho cả hai participant nếu chúng có thể được build/release riêng.

## 3. Chốt contract baseline trước khi viết test

Consumer cần gọi:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Consumer dùng response như sau:

- `id` để gắn sản phẩm vào đơn.
- `name` để hiển thị.
- `available` để quyết định có tiếp tục checkout.

Contract baseline cần bảo vệ:

| Thành phần | Cam kết |
|---|---|
| Consumer | checkout-service |
| Provider | product-provider |
| Method/path | GET `/products/sku-42` |
| Request header | `Accept: application/json` |
| Response status | 200 |
| Response content type | application/json |
| JSON field | `id` string, `name` string, `available` boolean |

Đây là consumer-driven contract: checkout-service chỉ mô tả interaction mà nó thực sự cần. Nếu provider có hàng chục field nội bộ không được consumer dùng, không cần biến tất cả thành expectation chỉ vì chúng có trong DTO.

## 4. Dựng provider Spring Boot ở trạng thái baseline

Tạo entry point:

```java
package example.product;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProductApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProductApplication.class, args);
    }
}
```

Controller baseline:

```java
package example.product;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    public record ProductResponse(
            String id,
            String name,
            boolean available) {}

    @GetMapping("/{id}")
    public ResponseEntity<ProductResponse> get(
            @PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok(new ProductResponse(
                "sku-42",
                "Mechanical Keyboard",
                true));
    }
}
```

Dữ liệu cố định giúp tập trung vào wire contract. Trong dự án thực tế, controller gọi service/repository và provider verification cần fixture để tạo trạng thái sản phẩm xác định. Không dùng database production.

### Vì sao cần kiểm tra JSON qua HTTP?

Một unit test gọi trực tiếp `get` hoặc service chỉ nhìn thấy object Java. Pact provider verification gửi HTTP request tới provider test target và so response mà consumer thực sự nhận. Vì thế nó có thể phát hiện khác biệt do Jackson, annotation, content type, controller mapping và status.

## 5. Dựng HTTP client ở consumer

DTO mà consumer kỳ vọng:

```java
package example.checkout;

public record ProductDto(
        String id,
        String name,
        boolean available) {}
```

Client dùng Spring RestClient:

```java
package example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class ProductClient {
    private final RestClient restClient;

    public ProductClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ProductDto find(String id) {
        return restClient.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Trong consumer test, cấu hình base URL trỏ tới Pact mock server thay vì provider production. Điều quan trọng là test gọi chính `ProductClient` để request method/path/header và JSON deserialization được thực thi.

## 6. Viết consumer Pact test

Ví dụ dưới đây dùng Pact JVM consumer DSL theo phong cách JUnit 5. API builder cụ thể có thể khác theo Pact JVM version; pin dependency và dùng đúng DSL của version đó.

```java
@PactConsumerTest
@ExtendWith(PactConsumerTestExt.class)
class ProductClientPactTest {

    @Pact(consumer = "checkout-service",
          provider = "product-provider")
    V4Pact productExists(PactDslWithProvider builder) {
        return builder
                .given("product sku-42 exists")
                .uponReceiving("checkout reads an available product")
                .path("/products/sku-42")
                .method("GET")
                .headers("Accept", "application/json")
                .willRespondWith()
                .status(200)
                .headers(Map.of(
                        "Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("id", "sku-42")
                        .stringType("name", "Mechanical Keyboard")
                        .booleanType("available", true))
                .toPact(V4Pact.class);
    }

    @Test
    @PactTestFor(pactMethod = "productExists")
    void clientReadsAvailableProduct(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
                .baseUrl(mockServer.getUrl())
                .build();
        ProductClient client = new ProductClient(restClient);

        ProductDto product = client.find("sku-42");

        assertThat(product.id()).isEqualTo("sku-42");
        assertThat(product.name()).isEqualTo("Mechanical Keyboard");
        assertThat(product.available()).isTrue();
    }
}
```

Đoạn code là mẫu minh họa interaction, không phải cam kết rằng mọi import/annotation builder giống nhau giữa các Pact JVM releases. Điều cần giữ:

1. Consumer và provider có tên participant ổn định.
2. Pact mô tả request mà client gửi.
3. Response expectation ràng buộc field consumer sử dụng.
4. Test gọi client thật qua mock server.
5. Test kiểm tra logic/deserialization của consumer, không chỉ sinh Pact file.

### Giá trị cố định và matcher

`id` có thể exact-match vì đây là fixture đã biết. `name` có thể chỉ cần kiểu string nếu consumer không phụ thuộc chính xác tên. `available` cần kiểu boolean và có semantics quan trọng đối với checkout. Matcher phải đủ chặt để phát hiện thay đổi phá vỡ, nhưng không ràng buộc dữ liệu động không cần thiết.

Sau khi chạy consumer Pact test, Pact file được tạo trong output directory theo cấu hình plugin. Không chỉnh Pact JSON bằng tay; thay đổi interaction trong test consumer rồi sinh lại Pact.

## 7. Đọc Pact file trước khi publish

Pact file là tài liệu trao đổi giữa consumer và provider. Trước khi publish, kiểm tra:

- Consumer name là `checkout-service`.
- Provider name là `product-provider`.
- Interaction có method GET và path đúng.
- Request header Accept đúng.
- Response status 200.
- Response content type JSON.
- Response có `id`, `name` và `available` theo matcher/kiểu đã định.

Một consumer test xanh nhưng Pact không chứa interaction dự kiến có thể do test không được chạy, Pact annotation không được nhận diện hoặc output file được lấy từ build cũ. Hãy gắn Pact artifact với đúng test build.

### Consumer version phải bất biến

Ví dụ:

```text
Consumer participant: checkout-service
Consumer version:    c-2a6e190
Git commit:          2a6e190...
Branch:              main
```

Version nên nhận diện đúng build đã tạo Pact. Không tái sử dụng cùng version cho Pact content khác; nếu consumer code hoặc interaction thay đổi, tạo version mới theo policy dự án.

## 8. Publish Pact lên Pact Broker

Sau khi consumer test thành công, publish Pact với participant version và branch metadata phù hợp. Ví dụ CLI:

```bash
pact-broker publish ./checkout-service/build/pacts \
  --consumer-app-version c-2a6e190 \
  --branch main \
  --broker-base-url https://broker.example.test
```

Đây là lệnh minh họa; URL và credentials cần lấy từ cấu hình môi trường an toàn. Không đưa token vào source hoặc log.

Sau publish, mở Pact Broker và xác nhận:

1. Consumer participant `checkout-service` xuất hiện.
2. Version `c-2a6e190` tồn tại.
3. Pact liên kết tới provider `product-provider`.
4. Interaction baseline được lưu đúng.
5. Branch metadata gắn với version đúng.

Nếu Broker không có Pact, đừng chuyển sang provider verification và kỳ vọng kết quả xuất hiện. Kiểm tra publish task, URL, authentication, file path và exit code.

## 9. Cấu hình provider verification

Provider verification tải Pact đã publish, gửi request đến provider test target và so sánh response thực tế với expectation trong Pact. Trong dự án Spring Boot, provider cần được khởi động ở test mode và có state setup phù hợp.

Controller baseline dùng dữ liệu cố định nên ví dụ này không cần database. Nếu dùng repository thật, state handler phải tạo product sku-42 trước interaction.

Ví dụ cấu hình provider verification bằng Pact JVM JUnit 5 có dạng:

```java
@Provider("product-provider")
@PactBroker(url = "https://broker.example.test")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ProductProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeAll
    void configureTarget() {
        System.setProperty("pact.provider.url",
                "http://localhost:" + port);
    }

    @State("product sku-42 exists")
    void productExists() {
        // Tạo fixture sku-42 nếu provider dùng database.
    }
}
```

Đây là khung minh họa; annotation, target configuration, broker selectors và cách publish verification phụ thuộc Pact JVM version/plugin. Trong dự án thật, dùng cấu hình provider test chính thức của version đã pin và không dựa vào system property toàn cục nếu test chạy song song.

### Chọn Pact nào để verify?

Có thể cấu hình provider verification lấy Pact:

- Theo consumer version cụ thể trong bài lab.
- Theo branch đang được phát triển.
- Theo consumer versions đang deployed/released.
- Theo selectors của release policy.

Trong bài thực hành ban đầu, verify Pact consumer version c-2a6e190 để kết quả dễ đọc. Khi chuyển sang release gate, phải xác minh selector bao phủ các consumer versions còn hoạt động ở environment đích.

### Provider version cũng phải bất biến

Ví dụ:

```text
Provider participant: product-provider
Provider version:    p-91a77d0
Git commit:          91a77d0...
Image tag:           p-91a77d0
```

Provider verification phải chạy trên code/build được định danh bởi version này. Kết quả publish phải dùng cùng version. Không verify code ở workspace hiện tại nhưng publish kết quả dưới tag của một image khác.

## 10. Chạy provider verification ở baseline

Trước khi cố ý phá code, chạy provider verification với baseline controller. Kết quả kỳ vọng:

```text
Interaction: checkout reads an available product
Request:     GET /products/sku-42
Expected:    HTTP 200, application/json
Body:        id, name, available
Actual:      HTTP 200, application/json
Result:      PASS
```

Đọc report và xác nhận:

1. Provider participant là product-provider.
2. Pact consumer là checkout-service.
3. Pact version là c-2a6e190.
4. Provider version là candidate build hiện tại, ví dụ p-91a77d0.
5. Interaction được thực thi, không bị pending/ignored.
6. Response status, headers và body được so sánh.
7. Verification result được publish lên đúng Pact Broker.

### PASS chứng minh điều gì?

PASS chứng minh provider version được ghi trong verification đáp ứng interaction Pact content đã được verify trong điều kiện test target/state của lần chạy đó. PASS không chứng minh:

- Tất cả endpoint của provider đều tương thích.
- Tất cả consumer versions đều đã được verify.
- Artifact deploy sau đó chắc chắn giống build đã verify.
- Broker deployment records đang phản ánh đúng production.
- Hạ tầng production không có lỗi network, auth, timeout hoặc dữ liệu.

Kết quả phải luôn được đọc cùng participant, Pact content, provider version và môi trường test.

## 11. Mô phỏng breaking change có chủ đích

Bây giờ thay đổi provider DTO:

```java
public record ProductResponse(
        String id,
        String name,
        String isAvailable) {}
```

Đổi controller để trả:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42",
        "Mechanical Keyboard",
        "true"));
```

Response JSON mới:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "isAvailable": "true"
}
```

Đây là hai thay đổi cùng lúc:

1. Field available bị xóa và thay bằng isAvailable.
2. Kiểu boolean đổi thành string.

Consumer DTO vẫn chờ available boolean. Consumer có thể deserialize thành false mặc định hoặc tạo ra trạng thái sai tùy Jackson configuration; trong trường hợp này, client assertion product.available() == true phải phát hiện sai behavior. Provider Pact verification phải báo mismatch vì response không đáp ứng contract.

### Chạy lại provider verification

Chạy cùng Pact consumer version và publish verification với provider version mới, ví dụ p-91a77d0 nếu đây là build chứa breaking change. Không tái sử dụng provider version của baseline nếu nội dung artifact đã thay đổi.

Kết quả kỳ vọng:

```text
Interaction: checkout reads an available product
Expected body field: available (boolean)
Actual body field:   isAvailable (string)
Result:              FAIL
```

Tùy Pact matcher và JSON diff version, report có thể trình bày mismatch theo dạng thiếu field, field không mong đợi hoặc sai kiểu. Hãy đọc chi tiết expected/actual thay vì chỉ lấy dòng tổng kết.

### Vì sao test unit của provider có thể vẫn xanh?

Một unit test như:

```java
assertThat(productService.find("sku-42")).isNotNull();
```

chỉ chứng minh service trả object. Nó không biết consumer đã thỏa thuận key available hay kiểu JSON boolean. Contract verification kiểm tra ở boundary mà consumer nhìn thấy.

## 12. Đọc verification failure có hệ thống

Khi provider verification FAIL, phân loại mismatch:

| Nhóm mismatch | Ví dụ | Câu hỏi điều tra |
|---|---|---|
| Request mismatch | Method/path/header không như Pact | Consumer Pact có đúng interaction không? Provider route/security có đổi? |
| Status mismatch | Mong 200, nhận 404/500 | Fixture có được tạo? Controller/error handler có đúng? |
| Header mismatch | Mong JSON, nhận HTML hoặc thiếu header | Message converter/gateway có thay đổi? |
| Missing field | Mong available, response không có | DTO/Jackson có đổi tên hoặc bỏ null field? |
| Type mismatch | Mong boolean, nhận string | Provider model/schema có đổi type? |
| Value mismatch | Mong true, nhận false | State fixture/business rule có đúng? |
| Provider state failure | Không tạo được product fixture | State handler/test setup có lỗi? |
| Connection failure | Không kết nối provider test target | Server có khởi động, port/URL đúng? |

### Trình tự điều tra

1. Mở interaction và xác nhận request Pact đang gửi.
2. Đọc expected response trong Pact.
3. Đọc actual response từ provider verification report.
4. So status và headers trước, sau đó body.
5. Xác định mismatch do contract, implementation hay fixture.
6. Kiểm tra đúng provider version và Pact content.
7. Sửa ở nguồn thích hợp rồi chạy lại verification.

Không tự động sửa Pact để khớp actual response. Pact phản ánh nhu cầu consumer đã publish; chỉ thay đổi contract khi consumer thực sự chấp nhận hành vi mới và migration đã được thống nhất.

### Lỗi test setup khác lỗi contract

Nếu provider không khởi động hoặc state setup thất bại, không kết luận response contract không tương thích. Nhưng pipeline vẫn phải fail: chưa có bằng chứng verification thành công. Phân loại nguyên nhân để sửa đúng tầng, sau đó chạy lại.

## 13. Khôi phục tương thích

Với breaking change trong bài lab, cách sửa trực tiếp là khôi phục wire representation:

```java
public record ProductResponse(
        String id,
        String name,
        boolean available) {}
```

Controller trả lại:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42",
        "Mechanical Keyboard",
        true));
```

Chạy provider verification lại với provider version mới sau khi sửa. Kết quả kỳ vọng PASS.

Không dùng cùng provider version đã publish cho artifact chứa breaking change. Tạo build/version mới, ví dụ p-b72d4f1, để bằng chứng phản ánh chính xác source và artifact mới.

### Nếu thay đổi là yêu cầu nghiệp vụ thật

Không phải lúc nào cũng khôi phục field cũ. Nếu consumer cần field mới availabilityStatus, có thể dùng Expand–Migrate–Contract:

**Expand:** provider trả cả hai field:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "availabilityStatus": "IN_STOCK"
}
```

**Migrate:** consumer mới chuyển sang field mới; consumer cũ tiếp tục dùng available. Publish Pact mới cho consumer version mới và verify provider với cả Pact cũ lẫn mới còn được hỗ trợ.

**Contract:** chỉ bỏ available khi không còn consumer deployed/released nào cần nó theo policy. Xóa field cũ ngay trong một release có thể làm consumer cũ hỏng dù consumer mới đã xanh.

## 14. Đọc Pact Broker matrix và can-i-deploy

Sau khi provider verification được publish, mở Broker và kiểm tra:

- Consumer participant checkout-service.
- Consumer version c-2a6e190.
- Provider participant product-provider.
- Provider version tương ứng build đang kiểm tra.
- Pact content/version được verify.
- Verification result PASS hoặc FAIL.
- Branch metadata và deployment records nếu release gate sử dụng chúng.

Ví dụ matrix minh họa:

| Consumer version | Provider version | Verification |
|---|---|---|
| c-2a6e190 | p-8f31c2a | PASS |
| c-2a6e190 | p-91a77d0 | FAIL |
| c-2a6e190 | p-b72d4f1 | PASS |

Diễn giải:

- Baseline provider p-8f31c2a đáp ứng Pact.
- Provider p-91a77d0 có breaking change và không đáp ứng Pact.
- Provider p-b72d4f1 đã được sửa và verification thành công.

Matrix không nói rằng mọi version provider đều tương thích với mọi consumer. Nó chỉ hiển thị bằng chứng theo các Pact/version được Broker lưu và selectors áp dụng.

### Chạy can-i-deploy cho đúng candidate

Ví dụ kiểm tra provider version mới:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --to-environment production
```

Lệnh này hỏi liệu đúng version p-b72d4f1 có tương thích với các consumer versions liên quan trong production theo Broker records không. Nếu thiếu verification, kết quả có thể là Unknown/không đủ dữ liệu. Không diễn giải Unknown thành PASS.

### Đọc kết quả can-i-deploy

| Kết quả | Cách hiểu | Hành động |
|---|---|---|
| YES | Broker có đủ evidence và không thấy incompatibility theo selectors | Có thể tiếp tục release gates khác |
| NO | Có verification thất bại hoặc incompatibility được xác định | Không deploy; điều tra mismatch |
| Unknown/không đủ dữ liệu | Thiếu Pact, verification, version hoặc deployment metadata | Bổ sung evidence; chưa được coi là tương thích |
| CLI/Broker error | Lỗi kết nối, auth hoặc cấu hình | Sửa hạ tầng; không suy ra compatibility |

Tên trạng thái hiển thị và chi tiết output phụ thuộc Pact Broker/CLI version. Luôn đọc phần giải thích của kết quả, không chỉ dùng màu xanh/đỏ.

## 15. Deployment records và version đang chạy

can-i-deploy cần biết các participant versions đang được ghi nhận ở environment. Sau khi deploy thành công, pipeline ghi deployment record:

```bash
pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --environment production
```

Lệnh chỉ được chạy sau khi rollout thành công. Không record candidate trước khi deploy; nếu deployment thất bại hoặc rollback, Broker phải phản ánh version thực tế còn chạy.

Nếu consumer checkout-service version c-2a6e190 cũng đang chạy production, cần record consumer deployment theo quy trình tương ứng. Không chỉ record provider rồi cho rằng Broker biết toàn bộ trạng thái hệ thống.

### Vì sao deployment record quan trọng?

Giả sử production vẫn chạy provider p-8f31c2a và consumer c-2a6e190. Candidate p-91a77d0 có verification FAIL với consumer Pact đó. Nếu deployment record của consumer bị thiếu, selector có thể không xét đúng consumer đang hoạt động. Kết quả can-i-deploy khi ấy không phản ánh thực tế production.

Checklist:

1. Environment name nhất quán, ví dụ production.
2. Participant name giống nhau trong publish, verify, can-i-deploy và record.
3. Version ghi nhận đúng artifact đang chạy.
4. Record chỉ sau rollout thành công.
5. Rollback cập nhật record theo version quay lại.
6. Không dùng branch name làm application version.

## 16. Phần mở rộng: mô tả cùng interaction bằng Spring Cloud Contract

Pact trong bài lab lấy nhu cầu từ consumer. Spring Cloud Contract có thể được dùng trong workflow producer-driven để provider quản lý DSL, sinh provider verification tests và stub mappings. Hai công cụ có thể bổ sung nhau nhưng không dùng chung một loại verification evidence tự động.

Ví dụ SCC contract cho response baseline:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_available_product"
    description "Checkout receives an available product"

    request {
        method GET()
        urlPath("/products/sku-42")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "sku-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

Provider có thể cấu hình base class và Gradle plugin để sinh test:

```groovy
contracts {
    baseClassForTests = 'example.product.ContractVerifierBase'
}
```

Các task thường gặp trong Gradle SCC:

```bash
./gradlew generateContractTests
./gradlew contractTest
./gradlew verifierStubsJar
```

Tên task và cách đóng gói tùy plugin version/configuration. Hãy xác nhận generated test thực sự chạy và stub được tạo từ contract đúng. Không sửa generated source bằng tay.

### Thử breaking change với SCC

1. Giữ DSL có field available kiểu boolean.
2. Đổi DTO provider thành isAvailable kiểu string.
3. Generate và chạy provider contract tests.
4. Quan sát assertion response body thất bại.
5. Khôi phục implementation hoặc cập nhật contract sau khi consumer đồng ý migration.
6. Generate lại test và stub từ DSL đã review.

SCC generated provider test là bằng chứng provider đáp ứng DSL ở build được kiểm tra. Nó không tự tạo Pact Broker verification result. Nếu release policy dùng Pact Broker, vẫn phải publish Pact và provider verification theo workflow Pact tương ứng.

## 17. Đưa bài thực hành vào CI/CD

Một pipeline consumer:

```text
checkout commit
  -> run ProductClient Pact test
  -> generate Pact file
  -> publish Pact with consumer version and branch
```

Một pipeline provider:

```text
checkout provider commit
  -> build immutable artifact
  -> run provider verification against selected Pact versions
  -> publish verification with provider version
  -> package/publish provider artifact
```

Release pipeline:

```text
resolve exact candidate version and artifact digest
  -> pact-broker can-i-deploy
  -> deploy exact tested artifact
  -> record-deployment after successful rollout
```

Ví dụ logic release gate:

```bash
set -euo pipefail

pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-b72d4f1 \
  --to-environment production

# Chỉ triển khai artifact đã build và verify với version trên.
# Ghi deployment sau khi rollout thành công.
```

Đây là minh họa luồng, không phải script đã chạy. Trong CI thực tế, version phải được resolve từ cùng build metadata, không gõ cứng. Pipeline phải dừng nếu verification fail, Broker thiếu dữ liệu, hoặc can-i-deploy không thể xác định compatibility theo policy.

### Các bằng chứng cần lưu

| Bằng chứng | Định danh |
|---|---|
| Consumer Pact | checkout-service + consumer version |
| Provider verification | product-provider + provider version |
| Git source | Commit SHA của từng ứng dụng |
| Artifact | Image tag và digest |
| Environment | staging/production |
| Release decision | Output can-i-deploy và thời điểm chạy |
| Deployment | Participant/version/environment sau rollout |

Không dùng một biến APP_VERSION cho hai ứng dụng build độc lập. Không dùng tag mutable hoặc latest làm bằng chứng duy nhất cho artifact đã test.

## 18. Troubleshooting: đọc kết quả trước khi sửa code

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Consumer test PASS nhưng không có Pact file mới | Test không chạy hoặc output path sai | Kiểm tra test discovery và Pact output |
| Pact Broker không thấy consumer version | Publish lỗi, sai URL hoặc credentials | Kiểm tra publish log và Broker endpoint |
| Provider verification không tìm thấy Pact | Consumer chưa publish hoặc selector sai | Xác nhận Pact content/version và selector |
| Provider test không kết nối được | Server không khởi động hoặc target URL/port sai | Kiểm tra provider test target |
| Verification FAIL do thiếu field | DTO/Jackson đổi wire key | So expected/actual JSON |
| Verification FAIL do status | Controller/error handler đổi status | Kiểm tra route và state fixture |
| Verification có nhưng can-i-deploy báo thiếu | Sai provider version hoặc Pact content khác | So participant/version/content |
| can-i-deploy hỏi nhầm artifact | Pipeline truyền version cũ | Đồng bộ version từ build đến deploy |
| can-i-deploy Unknown | Thiếu verification/deployment metadata | Bổ sung evidence, không coi Unknown là PASS |
| can-i-deploy NO | Có incompatibility đã được xác định | Giữ release, đọc mismatch và migration |
| Broker auth/network error | Credentials/URL không đúng | Sửa kết nối; không diễn giải thành compatibility |
| Broker matrix không có consumer cũ | Deployment record/selector thiếu | Đồng bộ environment records và policy |
| SCC contractTest xanh nhưng không test nào chạy | DSL discovery hoặc task wiring sai | Kiểm tra generated source và report |

### Quy tắc phân loại nhanh

- **Mismatch:** có expected/actual response khác nhau. Điều tra contract, implementation và fixture.
- **Missing evidence:** không có Pact/verification/version phù hợp. Bổ sung dữ liệu hoặc chạy lại verification.
- **Wrong identity:** participant/version không chỉ tới build cần deploy. Sửa pipeline mapping.
- **Infrastructure error:** Broker/provider target không truy cập được. Sửa môi trường; chưa có quyết định compatibility.
- **Compatibility decision NO:** có bằng chứng không tương thích. Giữ release và xử lý thay đổi.

Không sửa contract để làm biến mất lỗi trước khi xác định consumer có chấp nhận hành vi mới hay chưa.

## 19. Bài tập thực hành và ma trận kết quả

Thực hiện theo thứ tự:

1. Chạy consumer Pact test với provider baseline và tạo Pact.
2. Publish Pact dưới consumer version bất biến.
3. Chạy provider verification với controller baseline và publish result.
4. Xác nhận Broker hiển thị PASS cho đúng consumer/provider versions.
5. Cố ý đổi available boolean thành isAvailable string.
6. Build provider version mới và chạy lại verification.
7. Đọc expected/actual mismatch, xác định đây là breaking change.
8. Khôi phục field cũ hoặc thêm field mới theo Expand–Migrate–Contract.
9. Build provider version mới khác version chứa breaking change.
10. Verify lại và xác nhận PASS.
11. Chạy can-i-deploy cho đúng provider version và environment.
12. Chỉ sau release gate mới deploy artifact; record deployment sau rollout thành công.

### Ma trận kết quả cần ghi

| Lượt | Consumer version | Provider version | Thay đổi | Verification | Release decision |
|---|---|---|---|---|---|
| Baseline | c-2a6e190 | p-8f31c2a | available boolean | PASS | Đủ điều kiện theo policy |
| Breaking | c-2a6e190 | p-91a77d0 | isAvailable string | FAIL | Không deploy |
| Fixed | c-2a6e190 | p-b72d4f1 | Khôi phục available boolean | PASS | Chạy can-i-deploy |
| Expanded (nếu thử) | c-2a6e190 và consumer mới | p-c83f102 | Có cả field cũ và mới | Verify từng Pact còn hỗ trợ | Migrate trước khi xóa field cũ |

Đây là kết quả kỳ vọng để đối chiếu. Khi thực hành, ghi version thật và output thực tế; không đánh dấu PASS nếu test không chạy hoặc verification không được publish.

### Câu hỏi đọc report

1. Pact nào được verify? Consumer version nào đã publish Pact?
2. Provider verification chạy trên provider version nào?
3. Expected response yêu cầu key/type gì?
4. Actual response chứa key/type gì?
5. Mismatch là status, header, body, provider state hay connection?
6. Verification result đã được publish lên Broker chưa?
7. can-i-deploy đang hỏi đúng candidate artifact và environment không?
8. Environment matrix có đủ consumer/provider versions đang deployed không?

## 20. Checklist hoàn thành

- [ ] Consumer test gọi HTTP client thật qua Pact mock server.
- [ ] Pact file có đúng consumer/provider và interaction.
- [ ] Pact được publish với consumer version bất biến.
- [ ] Provider verification chạy với provider build xác định.
- [ ] Verification result được publish với đúng provider version.
- [ ] Baseline verification PASS.
- [ ] Breaking change tạo mismatch rõ ràng.
- [ ] Đọc được expected/actual và phân loại nguyên nhân.
- [ ] Không sửa Pact để khớp implementation nếu consumer chưa đồng ý.
- [ ] Provider version mới sau khi sửa được verify lại.
- [ ] Broker matrix hiển thị đúng participant/version/result.
- [ ] can-i-deploy dùng đúng version và environment.
- [ ] Deployment record chỉ cập nhật sau rollout thành công.
- [ ] Hiểu SCC generated tests/stubs bổ sung cho Pact ở đâu.

**Điểm cốt lõi:** một thay đổi phá vỡ tương thích phải tạo ra bằng chứng có thể đọc được: consumer đã công bố interaction nào, provider version nào đã được verify, expected/actual khác nhau ở đâu và Broker đang đánh giá version nào cho environment nào. Khi giữ đúng danh tính Pacticipant, version và artifact xuyên suốt từ test đến deploy, nhóm có thể phát hiện breaking change trước release thay vì để consumer phát hiện trong production.
