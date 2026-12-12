# Giữ logic hợp đồng không bị thay bằng khẳng định viết tay thiếu liên kết

## 1. Test xanh không đồng nghĩa hợp đồng còn được bảo vệ

Trong ứng dụng Java/Spring, nhóm có thể sở hữu nhiều kiểm thử controller đều xanh nhưng một consumer vẫn hỏng sau khi provider đổi tên field JSON `available` thành `isAvailable`. Khi điều tra, hóa ra test viết tay chỉ kiểm tra `HTTP 200` hoặc gọi trực tiếp phương thức Java mà không kiểm tra dữ liệu qua HTTP/Jackson.

Phản ứng tự nhiên là thêm assertion mới vào test thủ công. Tuy nhiên, nếu các assertion này không có liên kết với hợp đồng đã thống nhất, **test tay dần trở thành một nguồn sự thật khác**: người sửa code cập nhật test theo implementation mới, nhưng consumer vẫn kỳ vọng wire format cũ. Spring Cloud Contract (SCC) giúp ngăn lệch pha bằng cách sinh kiểm thử provider từ hợp đồng HTTP có version và được review.

Trong chương **Sinh kiểm thử provider** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, ta dùng:

- `product-provider`: dịch vụ Spring Boot cung cấp API sản phẩm.
- `checkout-consumer`: dịch vụ Spring Boot gọi API khi tạo đơn hàng.
- Spring Cloud Contract: contract DSL do phía producer quản lý, tạo generated provider tests và stub.
- Pact và Pact Broker: mô hình bổ trợ để consumer công bố nhu cầu, provider xác minh theo các phiên bản và CI/CD kiểm tra tương thích khi deploy.

Bài này giải quyết chính câu hỏi: **làm thế nào giữ liên kết giữa nhu cầu consumer, hợp đồng, assertion được sinh và kết quả chạy trên provider thật**, thay vì thay thế bằng một vài assertion thủ công dễ bị sửa theo code?

Sau bài này, bạn có thể phân biệt generated tests với test tay, viết DSL theo nhu cầu consumer, nhận diện test xanh rỗng, thử nghiệm đỏ→xanh, cô lập fixture, truy vết contract đến build/stub, và xây pipeline không cho bỏ qua provider verification.

## 2. Xác định cam kết tại ranh giới HTTP

Consumer cần gửi:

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

Nó cũng cần xử lý sản phẩm không tồn tại:

```http
GET /products/missing HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
```

| Nhu cầu consumer | Ràng buộc contract | Nguy cơ khi thay đổi |
|---|---|---|
| Tra cứu sản phẩm | Method GET và path `/products/{id}` | Đổi method/path làm request cũ không được xử lý |
| Nhận kết quả thành công | HTTP 200, content type JSON | Chuyển thành 204 làm mất body |
| Đọc ID và tên | `id`, `name` có kiểu phù hợp | Đổi key/kiểu làm DTO mapping lỗi |
| Kiểm tra hàng có thể đặt | `available` là boolean | Đổi `isAvailable` hoặc string gây sai logic |
| Phân biệt không tìm thấy | HTTP 404 và `PRODUCT_NOT_FOUND` | Trả 200 với body lỗi làm consumer xử lý nhầm |

Hợp đồng không phải danh sách mọi field trong entity nội bộ. Nó nên ràng buộc chính xác những gì consumer sử dụng, đồng thời áp dụng matcher hợp lý cho dữ liệu động như thời gian, ID ngẫu nhiên hoặc mô tả có thể thay đổi.

## 3. Bẫy: assertion viết tay quá yếu

Một test MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductControllerTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void getProductIsOk() throws Exception {
        mockMvc.perform(get("/products/sku-42"))
                .andExpect(status().isOk());
    }
}
```

Test xanh khi provider trả JSON đúng. Nó cũng **có thể** xanh với:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "isAvailable": "true"
}
```

Vì status vẫn 200, assertion không phát hiện key `available` đã mất, kiểu boolean bị đổi thành string. Nếu consumer deserialize vào DTO cũ, request có thể thất bại hoặc dữ liệu bị hiểu sai.

Test gọi trực tiếp service cũng chưa bảo vệ wire representation:

```java
ProductResponse p = productService.find("sku-42");
assertTrue(p.available());
```

Nó kiểm tra object Java, không chứng minh controller phát đúng tên field, content type và status qua Spring converter. Một `@JsonProperty` hoặc naming strategy khác có thể thay đổi JSON mà test vẫn xanh.

Viết tay nhiều assertion hơn giúp tăng kiểm tra:

```java
mockMvc.perform(get("/products/sku-42"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.id").value("sku-42"))
    .andExpect(jsonPath("$.available").isBoolean());
```

Nhưng nếu một bản contract DSL khác cũng tồn tại, nhóm đang duy trì **hai bộ lời hứa**. Khi developer sửa code, họ có thể sửa assertion tay cho xanh mà không thay đổi contract đã thống nhất với consumer. Vì thế, kiểm thử contract nên được sinh từ DSL; test tay dùng để bổ sung chiều sâu nghiệp vụ hoặc kỹ thuật, không tự ý thay thế.

## 4. Thiết kế nguồn sự thật và đường truy vết

Quy trình producer-driven dùng SCC:

1. Consumer cung cấp request/response và hành vi lỗi thật sự cần.
2. Provider và consumer review contract DSL.
3. Contract được lưu có version trong repository của provider.
4. SCC plugin sinh test cho provider và stub mappings.
5. Generated tests chạy với ứng dụng Spring thực qua HTTP boundary phù hợp.
6. Consumer test HTTP client thật với stub sinh từ cùng contract.
7. Khi yêu cầu đổi, cập nhật DSL có review; không chỉ sửa assertion tay.

```mermaid
flowchart TD
    A[Consumer requirement] --> B[Reviewed HTTP Contract DSL]
    B --> C[SCC generates provider tests]
    B --> D[SCC generates stubs]
    C --> E[Spring MVC + real Jackson]
    E --> F{Response matches contract?}
    F -->|Yes| G[Provider verification PASS]
    F -->|No| H[Provider verification FAIL]
    D --> I[Consumer HTTP client tests]
    G --> J[Versioned build evidence]
    I --> J
```

| Mắt xích | Bằng chứng | Người chịu trách nhiệm |
|---|---|---|
| Nhu cầu consumer | HTTP examples, acceptance criteria | Consumer và provider cùng review |
| Cam kết giao tiếp | Groovy/YAML DSL | Provider sở hữu SCC contract |
| Assertion tương ứng | Generated test source | SCC plugin sinh; không sửa tay |
| Implementation | Controller, converter, error handler | Provider |
| Kết quả verification | Test report gắn với build | Provider CI |
| Consumer expectation | HTTP client test với versioned stub | Consumer CI |

Giữ đường truy vết giúp phân biệt "có một test xanh" với "hợp đồng đã review đang được provider đáp ứng".

## 5. Viết hai contract Groovy thay vì sao chép assertion

Đặt interaction thành công tại:

```text
src/test/resources/contracts/product/get_existing_product.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_existing_product"
    description "Checkout reads product id, name and availability"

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

Nếu `name` chỉ cần là string, có thể dùng matcher theo kiểu:

```groovy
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
    bodyMatchers {
        jsonPath('$.name', byType())
    }
}
```

Matcher chỉ nên nới các giá trị consumer không cần exact-match. Không biến toàn bộ body thành "bất kỳ JSON nào" chỉ để xóa lỗi.

Tạo contract cho nhánh lỗi:

```text
src/test/resources/contracts/product/get_missing_product.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Checkout handles missing product by stable error code"

    request {
        method GET()
        urlPath("/products/missing")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product not found"
        )
    }
}
```

Hai contract bảo vệ 200 và 404. Nếu handler đổi status hoặc mã `PRODUCT_NOT_FOUND`, generated provider test có cơ hội phát hiện mismatch. Không chỉ viết case 200 nếu consumer có logic phụ thuộc 404.

## 6. Provider phải được kiểm tra qua HTTP representation

Controller mẫu:

```java
package com.example.product;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {
    public record ProductResponse(
            String id, String name, boolean available) {}
    public record ErrorResponse(
            String code, String message) {}

    @GetMapping("/{id}")
    public ResponseEntity<?> get(@PathVariable String id) {
        if ("sku-42".equals(id)) {
            return ResponseEntity.ok(new ProductResponse(
                    "sku-42", "Mechanical Keyboard", true));
        }
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorResponse(
                        "PRODUCT_NOT_FOUND", "Product not found"));
    }
}
```

Trong dự án production, controller thường gọi service/repository; ví dụ cố định để cô lập bài học khỏi database. Khi chạy generated test bằng MockMvc, request đi qua routing và HTTP message converter Spring, nên có thể phát hiện thay đổi JSON do Jackson.

Các lỗi có thể lọt qua status-only test:

- Đổi `available` boolean thành `isAvailable` string.
- Đổi `@JsonProperty` hoặc naming strategy làm tên field khác.
- Trả 200 cho tài nguyên missing thay vì 404.
- Trả HTML error thay vì JSON error body.
- Bỏ field do `@JsonInclude` hoặc custom serialization.

Generated test vẫn chỉ phát hiện những gì contract ràng buộc và test target thực thi. Việc viết DSL tốt và chọn target phù hợp quan trọng ngang nhau.

## 7. Base test class dựng môi trường, không viết lại hợp đồng

SCC có thể sinh JUnit provider tests kế thừa một base class do provider định nghĩa. Class này chuẩn bị target và fixture; không nên chứa bản sao của mọi HTTP assertion trong DSL.

```java
package com.example.product;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractVerifierBase {
    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void setUpHttpTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        // Seed/reset fixture nếu endpoint cần dữ liệu test.
    }
}
```

Với Gradle plugin, trỏ generated tests tới base class này:

```groovy
contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}
```

Đây là ví dụ dùng Spring MVC, JUnit 5 và RestAssuredMockMvc; cấu hình thực tế phải tương thích với phiên bản Spring Cloud Contract và test mode đang sử dụng. Nếu dự án dùng WebFlux hay HTTP server cổng thật, cần test target khác.

### Base class được phép làm gì?

- Khởi động Spring context và inject MockMvc/HTTP target.
- Tạo sản phẩm `sku-42`, bảo đảm ID `missing` không tồn tại.
- Reset database, clock, cache và external-service stubs giữa test.
- Chuẩn bị test principal/token phù hợp nếu controller có Spring Security.
- Cấu hình dependency cách ly mà không thay thế controller cần xác minh.

### Base class không nên làm gì?

- Mock toàn bộ `ProductController` để luôn trả JSON mẫu, rồi gọi đó là verification.
- Tự viết các assertion status/body trùng với contract như nguồn yêu cầu thứ hai.
- Ghi đè generated assertion hoặc bỏ qua một interaction lỗi.
- Dùng dữ liệu production hoặc tài khoản/token thật để kiểm thử.

Nếu mock cả response ở lớp HTTP, generated test có thể chỉ chứng minh mock trả điều mock được yêu cầu. Hãy giữ routing, converter và error handler thật trong phạm vi kiểm tra; phụ thuộc sâu hơn có thể được cô lập theo mục tiêu của test.

## 8. Sinh test, chạy test và xác định chính xác điều đã chạy

Ví dụ cấu trúc source:

```text
product-provider/
├── build.gradle
└── src/
    ├── main/java/com/example/product/
    │   └── ProductController.java
    └── test/
        ├── java/com/example/product/
        │   └── ContractVerifierBase.java
        └── resources/contracts/product/
            ├── get_existing_product.groovy
            └── get_missing_product.groovy
```

Sau khi Gradle plugin và test dependencies đã được cấu hình, ví dụ lệnh thực hành là:

```bash
./gradlew clean generateContractTests
./gradlew contractTest
```

Trên Windows PowerShell:

```powershell
.\gradlew.bat clean generateContractTests
.\gradlew.bat contractTest
```

Các lệnh chỉ để học viên thực hiện khi thực hành; chúng **không được chạy trong quá trình soạn bài**. Tên task/output directory có thể thay đổi theo SCC Gradle plugin version và build customization.

Điều phải xác minh trong build:

1. Cả hai file contract được plugin phát hiện và parse.
2. Generated Java test source thực sự xuất hiện trong build directory.
3. Generated tests kế thừa đúng `ContractVerifierBase`.
4. `contractTest` chạy interaction 200 và interaction 404.
5. Báo cáo JUnit có test executed, không phải `0 tests` hoặc `SKIPPED`.
6. Một thay đổi JSON/status sai làm test FAIL.

Chỉ thấy `BUILD SUCCESSFUL` không chứng minh contract đã được chạy. Task có thể thành công vì không phát hiện file DSL, generated class không được chọn hoặc test đã bị exclude. Khi debug, đọc generated source và test report để biết chính xác assertion nào đang được thực thi.

**Không sửa test Java sinh tự động.** Các file này có thể bị ghi đè ở lần `generateContractTests` tiếp theo. Sửa DSL nếu cần thay đổi hợp đồng, sửa provider nếu implementation sai, sửa base class nếu fixture hoặc target sai.

## 9. Kiểm tra đỏ → xanh: thử phá vỡ tương thích có kiểm soát

Một test suite đáng tin phải có khả năng chuyển đỏ khi sai khác mà contract bảo vệ xuất hiện.

### Bước 1 — baseline xanh

Provider trả đúng:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Generated test cho `get_existing_product` được kỳ vọng PASS; tương tác `get_missing_product` cũng PASS nếu trả 404 và body lỗi đúng.

### Bước 2 — cố tình làm sai key và kiểu

Trong ví dụ, thử đổi DTO:

```java
public record ProductResponse(
        String id, String name, String isAvailable) {}
```

Và trả:

```java
return ResponseEntity.ok(new ProductResponse(
        "sku-42", "Mechanical Keyboard", "true"));
```

Status vẫn 200. Test tay chỉ kiểm status có thể vẫn PASS; generated test theo contract phải phát hiện `available` bị mất và response không còn đáp ứng ràng buộc. Không được thay DSL thành `isAvailable` chỉ để test xanh nếu consumer cũ vẫn phụ thuộc `available`.

### Bước 3 — cố tình đổi status của nhánh lỗi

Provider đổi từ:

```java
return ResponseEntity.status(HttpStatus.NOT_FOUND)
        .body(new ErrorResponse(
                "PRODUCT_NOT_FOUND", "Product not found"));
```

sang:

```java
return ResponseEntity.ok(new ErrorResponse(
        "PRODUCT_NOT_FOUND", "Product not found"));
```

Body JSON có thể không đổi, nhưng status từ 404 thành 200. Generated test cho `get_missing_product` phải FAIL. Nếu không, hãy xác định có phải file contract không được generate hoặc task không chạy hay không.

### Bước 4 — khôi phục implementation

Sửa provider trả lại đúng key/type/status theo contract, chạy lại và kỳ vọng PASS. Giữ artifact/test report theo đúng build version.

| Thử nghiệm | Test tay chỉ assert 200 | Generated test tương ứng |
|---|---|---|
| Response đúng `available` boolean | PASS | PASS |
| Đổi key thành `isAvailable` | Có thể PASS | FAIL nếu DSL ràng buộc key |
| Đổi boolean thành string | Có thể PASS | FAIL nếu DSL ràng buộc kiểu |
| GET missing trả 200 | Có thể bị bỏ sót | FAIL ở contract 404 |
| Plugin không chạy generated tests | Test tay vẫn có thể PASS | Không có bằng chứng; CI phải chặn |

Kết quả trong bảng là kỳ vọng khi chạy đúng test. Đây không phải kết quả đã được thực thi trong lúc soạn nội dung.

## 10. Anti-pattern: assertion tay thay thế đường dây hợp đồng

Vòng lặp sai thường gặp:

```text
Developer refactors provider response
  -> a handwritten test fails
  -> developer edits assertion to the new response
  -> test becomes green
  -> old consumer still expects the previous response
  -> production integration breaks
```

Vòng lặp đúng:

```text
Consumer proposes changed interaction
  -> provider/consumer review contract
  -> DSL is updated with compatibility plan
  -> SCC generates tests from DSL
  -> provider implementation is adapted
  -> verification and consumer HTTP tests pass
  -> versions are recorded for release
```

### Những cách che giấu lỗi cần tránh

- Xóa file DSL khiến task không sinh interaction thất bại.
- Exclude generated class/method trong Gradle để CI xanh.
- Thêm `allowFailure`, `ignoreFailures` hoặc tương đương cho task contract.
- Sửa trực tiếp generated Java test source.
- Nới matcher cho toàn bộ body chỉ để tránh sửa provider.
- Mock cả controller hoặc HTTP response target rồi coi test PASS là bằng chứng production.
- Chỉ chạy `test` chung mà bỏ `contractTest` nếu chúng là hai task khác nhau.

Nếu contract thật sự không còn cần thiết, phải có bằng chứng consumer đã migrate hoặc retire theo chính sách; không xóa để né lỗi trong build.

## 11. Test viết tay vẫn cần, nhưng mỗi loại phải có mục đích

Generated provider verification tập trung vào những HTTP interaction đã mô tả. Nó không thay thế tất cả bài kiểm tra nghiệp vụ, database hay bảo mật.

| Trường hợp | Contract-generated tests | Test viết tay phù hợp |
|---|---|---|
| Method/path/status/header JSON | Sinh test từ DSL | Có thể thêm regression test khác nếu có lý do |
| Field và kiểu consumer cần | Ràng buộc trong DSL và matcher | Kiểm tra mapping đặc biệt khi cần |
| Tồn kho và quy tắc bán hàng | Quan sát response trong state tiêu biểu | Unit tests với nhiều boundary cases |
| Giao dịch và rollback DB | Không mô tả cơ chế nội bộ | Persistence/integration tests |
| Concurrency/race condition | Không tự bao phủ | Concurrent/component tests |
| JWT issuer/audience/scope | Có thể mô tả 401/403 ở HTTP | Security integration tests |
| Retry/backoff/timeout consumer | Contract phản ánh response liên quan | Client resilience tests |
| Performance/SLO | Không phải mục tiêu mặc định | Load/performance tests |

Ví dụ unit test quy tắc tồn kho:

```java
@Test
void notAvailableWhenNoSellableUnitsRemain() {
    Product product = new Product("sku-42", 0);
    assertFalse(availabilityService.isAvailable(product));
}
```

Test này bảo vệ logic domain, trong khi provider contract test bảo vệ field `"available": false` được xuất bản qua HTTP trong state thích hợp. Hai test bổ trợ nhau, không thay thế nhau.

## 12. Cô lập fixture để generated tests thực sự có giá trị

Nếu GET 200, DELETE và POST dùng chung bản ghi `sku-42` trong database test, kết quả có thể phụ thuộc thứ tự. Nếu GET 404 chạy sau một test tạo ID `missing`, suite có thể flake.

Gợi ý fixture:

```text
Before "get_existing_product":
  ensure product sku-42 exists, available=true

Before "get_missing_product":
  ensure product missing does not exist

After each interaction:
  reset database/transaction/test schema as appropriate
```

Các nguyên tắc:

1. Không dùng database hoặc token production.
2. Dựng trạng thái xác định trước mỗi interaction.
3. Không phụ thuộc thứ tự test.
4. Khi test song song, không tranh chấp cùng bản ghi.
5. Dùng clock/UUID/token fixture thay vì chờ giá trị thời gian động.
6. Giữ routing và converter thật, chỉ cô lập dependency bên ngoài theo nhu cầu.

Trong Pact, provider-state callback thường thể hiện điều kiện test. Trong SCC, fixture có thể được chuẩn bị ở base test class hoặc test setup phù hợp với plugin. Không coi annotation `@State` của Pact là cú pháp tự động được SCC hỗ trợ giống hệt.

## 13. Traceability: biết assertion nào đến từ contract nào

Khi nhiều người cùng sửa provider, chỉ ghi "contract tests passed" không đủ để điều tra một breaking change. Cần lần được từ nhu cầu consumer tới contract và bản build đã kiểm tra.

| Đầu mối | Giá trị minh họa |
|---|---|
| Nhu cầu checkout | `id`, `name`, `available` và HTTP 404 với mã lỗi |
| Contract thành công | `get_existing_product.groovy` |
| Contract lỗi | `get_missing_product.groovy` |
| Generated test | Class/method do SCC plugin sinh theo tên hợp đồng |
| Provider version | `product-provider@p-4b10d2` |
| Verification evidence | Báo cáo JUnit của build `p-4b10d2` |
| Stub artifact | `com.example:product-provider:1.5.0:stubs` |
| Consumer version | `checkout-consumer@c-7f21a9` |

Những định danh trên chỉ là ví dụ. Trong CI thực tế, application version phải bất biến và gắn được với commit/artifact đã deploy, không dùng `main` hay `latest` thay version.

### Quy ước giúp truy vết

- Đặt tên contract theo hành vi: `get_existing_product`, `get_missing_product`.
- Ghi description nói rõ consumer nào sử dụng interaction và vì sao.
- Bảo quản contract cùng lịch sử Git của provider hoặc repository riêng có version.
- Giữ test report với commit/build ID và danh sách interaction đã chạy.
- Sinh lại generated tests mỗi build thay vì cam kết sửa code sinh tay.
- Đóng gói stub đúng version gắn với contract/provider build.
- Trong pull request, liệt kê contract nào thay đổi và những consumer versions có thể bị ảnh hưởng.

**Traceability không bắt buộc phải là một spreadsheet riêng.** Nó có thể hình thành qua tên file, Git commit, build metadata, artifact version và báo cáo test. Quan trọng là người review kiểm tra được nguồn xuất phát của một assertion.

### Đọc generated source đúng mục đích

Khi một provider test đỏ, đọc generated source để hiểu:

1. Request method/path/header nào đang được gửi.
2. Status/header/body nào được assert.
3. Matcher nào bắt giá trị không phù hợp.
4. Generated method tương ứng với contract DSL nào.

Sau đó sửa contract, provider code hoặc test setup tại **nguồn** thích hợp. Không đưa thay đổi trực tiếp vào source test được sinh vì lần generate kế tiếp sẽ mất và không có consumer review.

## 14. Cập nhật hợp đồng hợp lệ: không đóng băng API

Hợp đồng có thể tiến hóa. Consumer mới cần `stockState` thay vì chỉ `available`; tuy nhiên phiên bản consumer cũ còn phụ thuộc field cũ.

Một response trong giai đoạn **Expand**:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "stockState": "IN_STOCK"
}
```

Giữ contract cũ bảo vệ `available` và bổ sung contract mới cho `stockState`. Provider implementation phải đáp ứng những cam kết còn cần thiết.

Ở giai đoạn **Migrate**, consumer versions được cập nhật từng bước; SCC stub versions/Pact contracts hỗ trợ kiểm tra client theo nhu cầu mới. Ở giai đoạn **Contract**, chỉ xóa field và contract cũ khi không còn consumer được hỗ trợ phụ thuộc vào nó.

Đây là ví dụ tại sao test tay không thể tự quyết định tương thích: sửa assertion từ `available` sang `stockState` không chứng minh tất cả ứng dụng đang triển khai đã chuyển đổi.

### Khi nào sửa DSL?

Sửa DSL khi nhu cầu giao tiếp đã được hai phía chấp nhận và có phương án tương thích/versioning. Không sửa DSL đơn giản vì:

- Provider chưa hoàn thành implementation nên generated test đỏ.
- Test setup thiếu dữ liệu.
- Jackson config phát field sai.
- Một generated assertion phát hiện breaking change chưa được review.

Nếu một giá trị vốn là động nhưng contract exact-match làm test không ổn định, hãy xét matcher theo nhu cầu consumer. Việc nới matcher phải có lý do và không đánh mất ràng buộc quan trọng.

## 15. CI/CD: không cho màu xanh của task trống đánh tráo sự thật

Một pipeline provider nên có chuỗi:

```text
Commit / pull request
  → Build and unit/component tests
  → Discover contract DSL
  → Generate provider test sources
  → Compile and execute generated tests
  → Confirm expected interactions executed
  → Package versioned stub artifact
  → Publish test evidence and artifact
  → Perform release compatibility checks
```

| Gate | Điều cần chứng minh |
|---|---|
| Contract discovery | File DSL tồn tại và được plugin phát hiện |
| Generation | Source test được sinh cho interaction đã thống nhất |
| Compilation | Generated tests kế thừa được base class và dùng đúng framework |
| Execution | `contractTest` không bị skip và test count có ý nghĩa |
| Assertion | DSL có ràng buộc key/type/status/header consumer cần |
| Isolation | Fixture lặp lại được, không phụ thuộc thứ tự |
| No bypass | Không exclude generated tests hoặc bỏ qua exit code |
| Stub integrity | Stub được sinh từ contract trong cùng build |
| Version identity | Evidence gắn với provider commit/artifact bất biến |
| Consumer check | Consumer HTTP client được kiểm tra với stub/Pact tương ứng |

Ví dụ luồng lệnh CI ở dạng minh họa:

```bash
set -euo pipefail

./gradlew clean generateContractTests
./gradlew contractTest
./gradlew verifierStubsJar

# Chỉ publish stub khi contract verification đã thành công.
```

Không có lệnh nào được chạy khi soạn bài này. Đoạn lệnh minh họa điều kiện dừng theo exit code; pipeline vẫn cần cơ chế phù hợp với Gradle/JUnit version để phát hiện **không có test được thực thi**. Không coi `0 tests` là bằng chứng provider đáp ứng contract.

### Dùng Pact Broker cùng SCC phải phân biệt bằng chứng

Nếu tổ chức đồng thời dùng Pact:

- Consumer Pact test sinh Pact dựa trên interaction consumer thực sự gọi.
- Provider Pact verification kiểm tra các Pact được chọn, gồm consumer versions đang deployed/released theo policy.
- Kết quả được publish lên Pact Broker với provider version.
- `can-i-deploy` kiểm tra matrix theo version và environment trước khi triển khai.

**SCC `contractTest` PASS không tự động trở thành Pact Broker verification result.** Hai workflow có thể bổ trợ nhau nhưng không được gán một kết quả của SCC thành bằng chứng Pact khi chưa có bước kiểm tra và publish tương ứng.

## 16. Code review: tìm dấu hiệu test không còn gắn với hợp đồng

Khi review một pull request thay đổi endpoint hoặc DTO, hãy hỏi:

1. Method, path, status, content type hay JSON field có thay đổi không?
2. Contract DSL nào đang bảo vệ tương tác này?
3. Consumer nào và version nào dùng field/hành vi bị sửa?
4. Generated test được sinh từ DSL nào; source có thực sự chạy không?
5. Có test tay bị sửa theo response mới trong khi contract không đổi không?
6. Có generated test nào bị disable/exclude hoặc matcher bị nới vô cớ không?
7. Test target có giữ controller/converter/error handler thật không?
8. Fixture có lặp lại được khi chạy nhiều lần, song song và đổi thứ tự không?
9. Stub artifact và báo cáo test có cùng provider build/version không?
10. Nếu breaking change, có kế hoạch Expand–Migrate–Contract và release gate không?

### Chọn đúng nơi sửa

| Vấn đề | Nơi cần sửa | Sửa generated source? |
|---|---|---|
| Controller trả sai status | Provider controller/error handler | Không |
| Contract mô tả sai nhu cầu consumer | DSL sau khi review | Không |
| Test không tạo đúng dữ liệu | Base class/fixture | Không |
| Test target sai mode | Build config/base class | Không |
| Exact-match dữ liệu động quá chặt | Matcher trong DSL, có lý do | Không |
| Business rule nội bộ sai | Service/domain và unit tests | Không |
| Consumer cũ vẫn dùng field sắp xóa | Kế hoạch tương thích/migration | Không |

Reviewer cần cảnh giác khi một PR thay đổi response JSON nhưng không có bất kỳ đánh giá nào về contract. Không phải mọi refactor đều buộc sửa DSL, nhưng không nên mặc định build xanh chứng minh an toàn cho tất cả consumer đang hoạt động.

## 17. Triệu chứng, nguyên nhân và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Build xanh nhưng không có generated tests | Sai thư mục DSL, plugin không chạy hoặc test bị exclude | Kiểm tra discovery, generated source, report và test count |
| Test tay xanh nhưng consumer lỗi JSON | Chỉ assert status hoặc object Java | So raw HTTP payload với DSL và DTO consumer |
| Generated test không compile | Base class sai, JUnit/test mode không khớp | Xem generated source và Gradle configuration |
| Test FAIL vì timestamp/UUID đổi | Exact-match dữ liệu động không cần thiết | Review semantics và matcher |
| Verification PASS nhưng API thật khác | Mock target quá cao hoặc deploy artifact khác | Kiểm tra target, HTTP converter và artifact digest |
| 404 contract không được kiểm | File DSL lỗi hoặc test bị bỏ qua | Xem contract discovery và report |
| Test thỉnh thoảng FAIL | Fixture dùng chung hoặc database không reset | Reset state và cô lập mỗi test |
| Consumer stub test PASS nhưng provider sai | Thiếu generated provider verification | Chạy provider contract tests thật |
| CI che lỗi contract | Ignore failures hoặc exit-code override | Giữ fail-closed policy |
| Provider mới hỏng mobile cũ | Chỉ xét consumer build mới nhất | Kiểm tra các consumer versions còn deployed/released |

Khi thất bại, đừng "sửa cho xanh" bằng cách xóa expectation. Trước tiên xác định sai khác đến từ contract không đúng, implementation sai, matcher quá chặt, test target sai hay fixture không ổn định.

## 18. Bài thực hành: biến test yếu thành một chuỗi bằng chứng

Thực hiện với `product-provider` và `checkout-consumer`:

1. Tạo GET `/products/sku-42` trả `id/name/available` và GET `/products/missing` trả 404 có mã lỗi.
2. Viết MockMvc test chỉ kiểm `status().isOk()`.
3. Đổi JSON key `available` thành `isAvailable`; giải thích vì sao test này vẫn có thể xanh.
4. Viết hai contract Groovy `get_existing_product` và `get_missing_product`.
5. Cấu hình SCC plugin và `ContractVerifierBase`; xác nhận generated tests xuất hiện.
6. Chạy generated tests với provider Spring; ghi nhận mismatch khiến test đỏ.
7. Khôi phục implementation đúng contract và ghi nhận test xanh.
8. Dùng matcher cho `name` nếu consumer chỉ cần string; giữ ràng buộc `code` lỗi.
9. Sinh stub versioned từ cùng DSL và chạy consumer test qua HTTP client thật.
10. Thêm yêu cầu mới `stockState` từ consumer; review và cập nhật DSL thay vì sửa generated source.
11. Kiểm tra pipeline phát hiện task `contractTest` không chạy test.
12. Ghi nhận version của contract, provider, stub artifact và consumer.

### Ma trận kết quả thực hành

| Thay đổi | Status-only test | Generated provider test | Bằng chứng |
|---|---|---|---|
| Response đúng | PASS dự kiến | PASS dự kiến | Baseline |
| Đổi `available` → `isAvailable` | Có thể PASS | FAIL dự kiến | Bắt sai wire key |
| Đổi boolean → string | Có thể PASS | FAIL nếu kiểu được ràng buộc | Bắt sai kiểu |
| Đổi 404 → 200 | Có thể không được test | FAIL ở contract 404 | Bắt sai status |
| Không chạy generated task | Có thể PASS | Không có verification | Pipeline phải chặn |
| Sửa implementation đúng | PASS dự kiến | PASS dự kiến | Khôi phục tương thích |

Các kết quả trong bảng là dự kiến. Chỉ điền kết quả thực tế sau khi học viên chạy bài tập; không gọi một test PASS khi chỉ có generated source nhưng chưa thực thi.

## 19. Tiêu chí hoàn thành và câu hỏi tự đánh giá

Bạn hoàn thành bài khi có thể:

- Chỉ ra contract DSL mô tả đúng interaction consumer cần.
- Chứng minh generated test source được tạo từ DSL, không phải assertion tự viết giả làm test sinh.
- Giải thích vì sao base class phải chuẩn bị target/fixture thay vì mock response ở ngay HTTP boundary.
- Xác nhận test interaction thực sự được chạy, không chỉ thấy task thành công.
- Tạo thay đổi phá vỡ key/type/status để generated test đỏ, sửa implementation để xanh.
- Cho biết test tay bổ sung những phần nghiệp vụ/DB/security nào còn nằm ngoài contract.
- Truy vết contract đến provider build, stub version và consumer version.
- Giải thích vì sao không xóa contract hay nới matcher chỉ để phù hợp một refactor chưa được consumer chấp nhận.

Câu hỏi tự kiểm tra:

1. Vì sao một test chỉ assert `status().isOk()` không bảo vệ JSON contract?
2. Khi generated test FAIL, khi nào sửa provider và khi nào sửa DSL?
3. Tại sao chỉnh source test do SCC generate là không bền vững?
4. Base test class nên chứa fixture hay bản sao của các HTTP assertion?
5. Làm sao nhận biết `contractTest` xanh nhưng không thực thi test?
6. Những test viết tay nào vẫn hữu ích dù contract verification đã PASS?
7. Vì sao phải gắn version của contract, provider, consumer và stub với bằng chứng?

**Điểm cốt lõi:** giữ hợp đồng làm nguồn sinh ràng buộc giao tiếp có thể chạy được, thay vì thay nó bằng assertion tay chỉ thuận theo code hiện tại. Chuỗi **nhu cầu consumer → DSL đã review → generated provider tests → Spring HTTP implementation thật → verification → stub và versioned release** giúp nhóm Java/Spring phát hiện breaking changes trước khi triển khai và giữ cho pipeline xanh có ý nghĩa tương thích thực sự.
