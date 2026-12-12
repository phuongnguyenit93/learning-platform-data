# Chạy quy trình tối thiểu từ hợp đồng đến bộ kiểm thử xanh

## 1. Kết quả cần đạt: hợp đồng là đầu vào, test xanh là bằng chứng

Spring Cloud Contract (SCC) giúp nhóm Java/Spring chuyển một cam kết HTTP thành kiểm thử có thể chạy tự động. Thay vì chỉ viết tài liệu nói rằng `GET /products/{id}` trả về JSON nào, ta viết **contract DSL**, để công cụ sinh **provider verification tests**, thực thi chúng với ứng dụng Spring Boot và chỉ báo xanh khi implementation thật đáp ứng contract.

Bài học này tập trung vào quy trình tối thiểu, đủ để nhìn thấy toàn bộ chuỗi:

```text
Contract Groovy
    ↓
Generate contract tests
    ↓
Run tests against Spring controller
    ↓
GREEN nếu method / path / status / headers / JSON đúng
    ↓
Generate stub mappings / stub JAR
    ↓
Consumer có thể kiểm thử HTTP client độc lập
```

Ta xây dựng một producer (provider) tên `product-provider` và một consumer tên `checkout-consumer`. Provider trả thông tin sản phẩm; consumer dùng response để xác nhận sản phẩm có thể đặt hàng. Đây là ví dụ nhỏ trong module **thực hành contract testing bằng Java/Spring với Pact, Pact Broker và Spring Cloud Contract**. Trong module rộng hơn, Pact thiên về hợp đồng do consumer công bố và Pact Broker quản lý bằng chứng version; ở bài này, SCC minh họa **producer-driven contract testing**: provider sở hữu contract, sinh test và stub từ cùng một nguồn.

Mục tiêu sau khi hoàn thành:

1. Nhìn được nơi đặt contract, provider implementation và base test class.
2. Hiểu Spring Cloud Contract Gradle plugin sinh test thế nào.
3. Biết lệnh chạy **đúng task kiểm thử hợp đồng**, không nhầm test xanh vì chưa có test nào được chạy.
4. Chứng minh được vòng **đỏ → sửa implementation → xanh**.
5. Biết stub được tạo từ contract như thế nào và consumer sử dụng để làm gì.
6. Hiểu ranh giới của bộ test xanh và bước nào cần thêm trước khi triển khai.

**Lưu ý về phạm vi:** các lệnh, log và kết quả trong bài là hướng dẫn/thí dụ dự kiến; không phải kết quả đã chạy trong một repository thực tế. Các version Gradle/Spring bên dưới là một bộ ví dụ, không được xem là version mới nhất. Khi áp dụng, hãy kiểm tra ma trận tương thích của bộ Spring Boot, Spring Cloud và Spring Cloud Contract mà dự án đã chọn.

## 2. Chốt hợp đồng trước khi viết code

Đặt nhu cầu consumer thành một interaction nhỏ, có thể quan sát qua HTTP:

| Thành phần | Cam kết tối thiểu |
|---|---|
| Consumer | `checkout-consumer` cần tìm sản phẩm `sku-42` |
| Provider | `product-provider` cung cấp `GET /products/sku-42` |
| Request | HTTP GET và header `Accept: application/json` |
| Response thành công | 200, `Content-Type: application/json` |
| Body | `id` là string, `name` là string, `available` là boolean |
| Trạng thái dữ liệu | Sản phẩm `sku-42` tồn tại và có thể đặt hàng |
| Trường hợp lỗi | Sản phẩm không có trong dữ liệu trả 404 và mã lỗi ổn định |

Ví dụ giao tiếp thành công:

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

Ví dụ lỗi không tìm thấy:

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

Từ hai ví dụ trên, provider team và consumer team cần thống nhất tên trường, kiểu JSON, status và ý nghĩa của `available`. **Kiểm thử không thể tự bảo vệ một hành vi mà chưa ai mô tả trong contract.**

## 3. Cấu trúc dự án Spring Boot tối thiểu

Ví dụ đặt contract cùng repository của provider:

```text
product-provider/
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   └── java/com/example/product/
    │       ├── ProductApplication.java
    │       └── ProductController.java
    └── test/
        ├── java/com/example/product/
        │   └── ContractVerifierBase.java
        └── resources/contracts/
            └── product/
                ├── get_existing_product.groovy
                └── get_missing_product.groovy
```

Ba nhóm file có vai trò khác nhau:

- `src/main` chứa ứng dụng provider thật, không phải response được mock chỉ để làm test xanh.
- `src/test/resources/contracts` chứa cam kết HTTP độc lập với tên class DTO Java.
- `ContractVerifierBase` là base class để generated tests biết cách khởi động và gửi request tới Spring application.

Các test sinh tự động thường nằm trong thư mục build do plugin quản lý. **Không sửa trực tiếp source test được generate**: thay đổi ở đó có thể bị ghi đè lần build sau và không được phản ánh trong contract.

## 4. Cấu hình Gradle cho Spring Cloud Contract

Ví dụ dưới đây dùng Gradle Groovy DSL, Java 17 và một bộ version minh họa của Spring Boot 3.4 / Spring Cloud 2024.0 / Spring Cloud Contract 4.2.

```groovy
// settings.gradle
rootProject.name = 'product-provider'
```

```groovy
// build.gradle
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.2'
    id 'io.spring.dependency-management' version '1.1.7'
    id 'org.springframework.cloud.contract' version '4.2.0'
}

group = 'com.example'
version = '0.1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencyManagement {
    imports {
        mavenBom 'org.springframework.cloud:spring-cloud-dependencies:2024.0.0'
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Những phần quan trọng:

| Khai báo | Vai trò |
|---|---|
| `org.springframework.cloud.contract` | Gradle plugin sinh contract tests và stub artifacts |
| Spring Cloud BOM | Quản lý dependency versions của các module Spring Cloud |
| `spring-cloud-starter-contract-verifier` | Hỗ trợ DSL, generated provider tests và công cụ verification |
| `baseClassForTests` | Class nền cho generated tests; phải trùng package và tên class thực |
| `useJUnitPlatform()` | Cho phép JUnit 5 tests được thực thi trong các task test tương ứng |

Khi thay bộ version, cần kiểm tra tương thích Spring Boot/Spring Cloud/SCC trước khi áp dụng. Một build bị lỗi resolve plugin hoặc API test không chứng minh hợp đồng sai; đó là lỗi môi trường/cấu hình cần giải quyết trước.

Mặc định, ví dụ sử dụng contract files trong `src/test/resources/contracts`. Nếu dự án đổi thư mục, hãy cập nhật cấu hình DSL directory theo phiên bản plugin; tránh chạy plugin trên một thư mục rỗng rồi báo thành công.

## 5. Viết provider Spring Boot đáp ứng hợp đồng

Tạo entry point:

```java
package com.example.product;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProductApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProductApplication.class, args);
    }
}
```

Tạo controller nhỏ để cả thành công và thất bại có kết quả xác định:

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

    @GetMapping("/{id}")
    public ResponseEntity<?> getProduct(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(new ApiError(
                            "PRODUCT_NOT_FOUND",
                            "Product not found"));
        }

        return ResponseEntity.ok(new ProductResponse(
                "sku-42",
                "Mechanical Keyboard",
                true));
    }

    public record ProductResponse(
            String id, String name, boolean available) {}

    public record ApiError(
            String code, String message) {}
}
```

Trong ứng dụng production, controller thường gọi service/repository. Ở bài tối thiểu, dữ liệu cố định giúp loại bỏ database và service bên ngoài để tập trung vào **hợp đồng HTTP**. Khi mở rộng sang dữ liệu thật, cần tạo fixture riêng và provider state/test setup có thể lặp lại.

Quan trọng: trả về object qua Spring HTTP message converter để JSON thật được tạo bởi cấu hình Jackson đang dùng. Nếu test chỉ gọi thẳng method `getProduct` và so sánh object Java, nó có thể bỏ qua thay đổi serialization.

## 6. Contract DSL thứ nhất: lấy sản phẩm thành công

Tạo `src/test/resources/contracts/product/get_existing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_existing_product"
    description "Get an existing product for checkout"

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

Đọc interaction theo thứ tự:

1. **request.method**: chỉ chấp nhận GET.
2. **request.urlPath**: đường dẫn phải là `/products/sku-42`.
3. **request.headers**: consumer chấp nhận JSON.
4. **response.status**: server phải trả HTTP 200.
5. **response.headers**: content type là JSON.
6. **response.body**: tên key và kiểu/giá trị mẫu của response được kiểm tra theo DSL.

Giá trị `sku-42` và tên sản phẩm cố định cho phép nhìn được thay đổi ở bài tối thiểu. Với dữ liệu động, có thể dùng matcher DSL cho kiểu/regex/format để tránh ràng buộc quá chặt vào một giá trị không có ý nghĩa đối với consumer.

**Không lấy DTO Java làm contract:** ngay cả khi `ProductResponse` đổi field `available` sang tên Java khác và compiler không báo lỗi, generated tests vẫn phải kiểm tra JSON gửi qua HTTP theo cam kết hiện hành.

## 7. Contract DSL thứ hai: xử lý sản phẩm không tồn tại

Tạo `src/test/resources/contracts/product/get_missing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Return a documented error when product is absent"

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

Contract lỗi bảo vệ hành vi mà consumer có thể phụ thuộc: 404 không được biến thành 200 với body lỗi, và `code` không biến mất trong lần refactor exception handler.

Một lỗi thường gặp là chỉ viết contract 200, khiến bộ test xanh dù consumer vỡ luồng xử lý 404. Bài tối thiểu dùng **hai interaction** để minh họa cả success và error. Với API thực tế, thêm 400/401/403/409 hay timeout/retry theo những tình huống consumer thực sự sử dụng.

## 8. Base class kết nối generated tests với Spring

SCC sinh test Java, nhưng test cần biết cách gửi request vào provider. Base class sau khởi động Spring context, inject MockMvc thật và cấu hình RestAssuredMockMvc làm target:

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
    private MockMvc mockMvc;

    @BeforeEach
    public void setUpContractTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Base class phải:

- Nằm đúng package `com.example.product` như đã khai báo trong `build.gradle`.
- Là class có thể được generated tests kế thừa.
- Cấu hình HTTP test target tương ứng với test mode của plugin.
- Dùng Spring context và converter của provider, không tự dựng JSON response giả.

Nếu plugin được cấu hình test mode khác (ví dụ HTTP port thật), base class cũng phải đổi sang cách thiết lập target tương ứng. Không pha RestAssured HTTP client và RestAssuredMockMvc sai chế độ. Ví dụ trên theo **MockMvc** và JUnit 5; khi dùng phiên bản plugin khác cần giữ test framework/test mode nhất quán với generated source.

Ở bài tối thiểu, controller tạo dữ liệu xác định nên chưa cần database fixture. Nếu provider dùng PostgreSQL hoặc JPA, base class có thể khởi tạo database test và reset dữ liệu trước interaction. Không để generated tests phụ thuộc database production.

## 9. Từ contract tới generated tests: chạy đúng Gradle task

Với Gradle Wrapper sẵn có trong dự án, một đường chạy minh họa là:

```bash
./gradlew clean generateContractTests
./gradlew contractTest
```

Trên Windows PowerShell, dùng wrapper phù hợp:

```powershell
.\gradlew.bat clean generateContractTests
.\gradlew.bat contractTest
```

Ý nghĩa:

- `generateContractTests` đọc DSL và tạo Java test source.
- `contractTest` biên dịch và thực thi generated provider contract tests; task này phải có test thực sự được phát hiện.
- `clean` xóa output cũ để tránh nhầm generated tests từ lần build trước.

Với một số cấu hình, `contractTest` tự phụ thuộc vào task sinh test; viết hai bước tách biệt trong bài giúp bạn quan sát rõ kết quả của từng giai đoạn. Tên task và output directory có thể khác khi dự án dùng plugin version/build customization khác.

**Không chỉ nhìn dòng BUILD SUCCESSFUL.** Hãy xác nhận:

1. Hai file contract đã được plugin đọc.
2. Generated test sources thực sự xuất hiện trong build directory.
3. Task `contractTest` **không** bị `SKIPPED` vì không có test.
4. Báo cáo test cho thấy interaction thành công và interaction 404 đã chạy.
5. Không có assertion bị disable hoặc bị ignore trong cấu hình CI.

Nếu chạy `./gradlew test` mà build xanh, đừng mặc định generated SCC tests cũng đã chạy. Nhiều cấu hình có task `contractTest` riêng; phải xem task graph và test report thực tế của dự án.

### Kiểm tra source được sinh để hiểu cơ chế

Generated test sẽ thực hiện về mặt ý nghĩa:

```text
GET /products/sku-42, Accept application/json
  → expect status 200
  → expect Content-Type application/json
  → expect JSON id/name/available như contract

GET /products/missing, Accept application/json
  → expect status 404
  → expect JSON code/message như contract
```

Tên class/method và vị trí source sinh có thể khác nhau theo tên contract, cấu hình plugin và phiên bản. Hãy đọc generated source để hiểu DSL được chuyển thành assertion nào, nhưng sửa DSL hoặc provider code nếu muốn thay đổi hành vi; đừng sửa generated test.

## 10. Tự chứng minh đỏ → xanh, không chỉ chấp nhận xanh sẵn

Bước này giúp phát hiện trường hợp test suite không chạy hoặc matcher quá lỏng.

**Bước A — trạng thái xanh dự kiến:** provider trả đúng `available: true` và đúng response body. Hai contract tương ứng đều được verify thành công.

**Bước B — cố tình làm sai implementation:** trong controller, trả tên field khác hoặc đổi status của request thành công, ví dụ:

```java
// Ví dụ cố ý làm sai response để thấy generated test FAIL.
return ResponseEntity.ok(
        Map.of(
            "id", "sku-42",
            "name", "Mechanical Keyboard",
            "isAvailable", true));
```

Contract đòi key `available` nhưng implementation phát `isAvailable`. Chạy lại `contractTest` và quan sát assertion không khớp JSON. Nếu build vẫn xanh, cần kiểm tra test có thật sự được sinh, được chạy và có ràng buộc field đó hay không.

**Bước C — sửa implementation:** khôi phục đúng key/type `available: true`, rồi chạy lại generated provider tests. Khi test xanh, bạn có bằng chứng rằng bộ test phát hiện được chính thay đổi đã cố tình đưa vào.

| Tình huống | Kỳ vọng |
|---|---|
| Provider trả 200 và đúng JSON | PASS |
| Provider trả 200 nhưng thiếu `available` | FAIL nếu contract ràng buộc field |
| Provider trả `"available": "true"` (string) thay vì boolean | FAIL nếu contract kiểm tra kiểu boolean |
| Provider trả 200 cho ID `missing` | FAIL với contract 404 |
| Plugin không tìm thấy contract file | Có thể không có generated tests; phải phát hiện đây là cấu hình sai |

**GREEN có ý nghĩa khi test đã chạy và có khả năng đỏ đối với sai khác mà contract phải bảo vệ.** Màu xanh của một task trống không phải bằng chứng tương thích.

## 11. Từ cùng contract sinh stub: hai phía kiểm tra một cam kết

Spring Cloud Contract không chỉ sinh provider tests. Từ contract DSL, plugin còn có thể sinh **stub mappings** dùng để trả response mẫu cho consumer.

Các task thường dùng trong quy trình Gradle SCC:

```bash
./gradlew generateClientStubs
./gradlew verifierStubsJar
```

Sau khi cấu hình đóng gói và publication, stub mappings được đóng vào một artifact classifier `stubs`, ví dụ `product-provider-0.1.0-stubs.jar`. Đường dẫn output và cách publish phụ thuộc Gradle plugin/build configuration; tạo stub JAR trong build không tự đồng nghĩa đã xuất bản artifact vào Maven repository.

Luồng:

```mermaid
flowchart TD
    A[Groovy Contract DSL] --> B[Spring Cloud Contract Gradle plugin]
    B --> C[Generated provider verification tests]
    B --> D[Generated stub mappings]
    C --> E[Spring MVC controller và Jackson thật]
    E --> F{Response khớp contract?}
    F -->|Có| G[Provider contract tests xanh]
    F -->|Không| H[FAIL: sửa provider hoặc thỏa thuận lại contract]
    D --> I[Stub JAR versioned]
    I --> J[Consumer test với Stub Runner]
    J --> K[HTTP client và DTO consumer được kiểm tra]
```

Phân biệt:

- **Provider generated tests xanh**: provider build được kiểm thử trả response theo DSL.
- **Consumer stub tests xanh**: HTTP client consumer tương tác đúng với stub mô tả DSL.
- **Cả hai xanh**: có bằng chứng hai phía tôn trọng cùng contract đã chọn, nhưng không chứng minh mọi điều kiện production đúng.

Tại bước này, consumer nên dùng `RestClient`, `WebClient` hoặc gateway HTTP thật, chỉ đổi base URL sang stub server. Không mock trực tiếp service trả DTO Java vì cách đó bỏ qua request method, path, headers và deserialize JSON.

## 12. Consumer dùng stub mà không phải chạy provider thật

Giả sử `checkout-consumer` là một dự án Spring Boot riêng. Nó có client:

```java
public record ProductDto(
        String id, String name, boolean available) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto find(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Consumer có thể sử dụng Spring Cloud Contract Stub Runner với stub artifact đã được publish vào Maven local hoặc repository thử nghiệm. Một annotation minh họa:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:0.1.0:stubs",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Cấu hình ProductGateway trỏ tới cổng Stub Runner được cấp.
    // Gọi find("sku-42") và assert id/name/available từ DTO thật.
}
```

Đây là khung định hướng, không phải test hoàn chỉnh: consumer project cần starter Stub Runner tương ứng, artifact `stubs` phải đã được publish vào Maven local và test cần lấy port mà Stub Runner phân bổ. Cố định cổng 8080/8081 chỉ để minh họa có thể gây đụng port khi CI chạy song song.

Trong CI, pin stub version bất biến; không mặc định lấy bản mới nhất. Consumer version và provider/stub version có thể thay đổi độc lập. Điều cần bảo vệ là **hành vi trên mạng**, không phải dùng chung class `ProductDto` giữa hai dự án.

## 13. Dữ liệu test và mức cô lập tối thiểu

Ví dụ controller dùng dữ liệu cố định nên không có database hay authentication. Khi mở rộng thành API thật, generated tests thường cần:

- Một sản phẩm `sku-42` tồn tại với tên và trạng thái đã thống nhất.
- Một ID `missing` không có trong database test.
- Các quy tắc tenant, authorization hoặc availability được dựng bằng fixture.
- Dữ liệu reset được giữa các lần chạy hoặc giữa những test song song.

Với Spring Cloud Contract, bước chuẩn bị fixture thường nằm trong base test class, `@BeforeEach`, test service hoặc cơ chế test setup được gọi từ DSL/test hooks theo phiên bản công cụ.

Không dựa vào một database dùng chung đã tồn tại bản ghi `sku-42` từ lần test trước. Không gọi production database hay identity provider thật để làm test xanh. Nếu fixture biến đổi theo ngày giờ, UUID, token hoặc thứ tự test, generated test có thể mất ổn định.

Những trường hợp như token ngắn hạn, timestamp động hay giá sản phẩm thay đổi theo thị trường nên sử dụng matcher phù hợp và test data có thể tái lập; đừng đóng đinh một token production hoặc timestamp đã hết hạn trong contract.

## 14. Đưa quy trình tối thiểu vào CI/CD

Một pipeline provider nhỏ có thể được tổ chức:

```text
checkout commit
  -> resolve Gradle dependencies
  -> compile / run unit tests
  -> generateContractTests
  -> contractTest
  -> generateClientStubs / verifierStubsJar
  -> publish versioned stub artifact
  -> package immutable provider artifact
  -> deploy khi các điều kiện release khác cũng đạt
```

Với các dự án đa dịch vụ, giai đoạn consumer thêm:

```text
resolve pinned stub version
  -> start Stub Runner
  -> call actual consumer HTTP client
  -> verify DTO / error handling
  -> publish consumer application artifact
```

Nếu dùng Pact bên cạnh SCC:

- Pact consumer tests tạo file Pact từ interaction mà consumer thực sự cần.
- Pact provider verification và Pact Broker quản lý bằng chứng tương thích theo các version.
- `can-i-deploy` được chạy trước triển khai nếu nhóm sử dụng workflow Pact Broker.
- **Spring Cloud Contract generated tests/stub artifacts không tự động trở thành Pact verification results trong Broker.** Muốn dùng Pact Broker để quyết định release phải thiết kế luồng Pact tương ứng, không coi stub test PASS như một verification result đã publish.

Một release policy khả thi: build/test provider xanh, stub versioned và consumer đã kiểm tra, sau đó dùng smoke tests, migration checks, bảo mật và kiểm tra tương thích theo các phiên bản đang hoạt động. Không đưa một producer build vào production chỉ vì test với phiên bản consumer mới nhất đã xanh nếu vẫn còn consumer cũ.

## 15. Khi gặp lỗi, xác định đúng tầng

| Hiện tượng | Tầng cần xem trước | Hướng xử lý |
|---|---|---|
| Gradle không tìm thấy SCC plugin | Plugin resolution / repositories / version | Kiểm tra plugin DSL và bộ version được hỗ trợ |
| Dependency SCC/JUnit không resolve | BOM/dependency management | Chọn bộ Spring Boot/Cloud/SCC tương thích |
| `generateContractTests` không sinh test | Contract directory và DSL discovery | Kiểm tra file `.groovy` nằm đúng đường dẫn và contract DSL hợp lệ |
| Generated test không compile | Base class hoặc API test framework | So khớp `baseClassForTests`, JUnit 5 và MockMvc target |
| Không inject được MockMvc | Spring test context | Bổ sung `@SpringBootTest`, `@AutoConfigureMockMvc` và dependency test |
| 200 contract FAIL vì trả 404 | Data fixture hoặc route | Chuẩn bị ID đúng và kiểm tra `@GetMapping` |
| JSON khác tên field | Jackson naming/annotation | Xem JSON raw qua HTTP; sửa wire representation hoặc thỏa thuận contract |
| Test 404 fail dù endpoint trả lỗi | Error handling/status/body | Kiểm tra exception handler và status thật |
| `contractTest` báo UP-TO-DATE nhưng không rõ test nào chạy | Task cache/report | Xem test report, generated files; chạy clean khi cần kiểm tra lại |
| Stub JAR có nhưng consumer không tải được | Chưa publish hoặc sai GAV/classifier | Cấu hình publication và pin đúng tọa độ artifact |
| Consumer stub test xanh, production lỗi | Stub không thay thế provider/runtime verification | Chạy provider tests thật và test môi trường/đường truyền phù hợp |

Thất bại cần được phân loại: lỗi Gradle/compilation không phải mismatch contract; mismatch JSON/status không phải do Maven repository; thiếu test không phải thành công. Việc phân loại đúng giúp không "sửa" contract cho rộng ra chỉ để xóa màu đỏ.

## 16. Tự kiểm tra: bằng chứng nào khiến ta được gọi là xanh?

Điền bảng sau bằng kết quả khi **bạn** chạy thực hành trong dự án mẫu:

| Bước | Bằng chứng cần nhìn thấy | Kết quả ghi nhận |
|---|---|---|
| Đặt hai contract DSL | Hai file `.groovy` hợp lệ ở thư mục contracts | PASS/FAIL |
| Generate | Generated test source thật cho các interaction | PASS/FAIL |
| Compile | Generated tests kế thừa được base class | PASS/FAIL |
| Provider run | Success 200 và not-found 404 đều được chạy | PASS/FAIL |
| Red check | Cố ý đổi key/status làm một test fail | PASS/FAIL |
| Green check | Khôi phục implementation làm contract tests pass | PASS/FAIL |
| Generate stubs | Mapping/stub JAR được sinh với version rõ ràng | PASS/FAIL |
| Consumer stub test | Client HTTP thật đọc được response stub | PASS/FAIL |
| CI trace | Biết đúng commit/build nào đã chạy test | PASS/FAIL |

Nếu `contractTest` không thực hiện test nào, không đánh dấu PASS cho provider run. Nếu consumer stub test chỉ mock `ProductGateway`, chưa chứng minh client thực sự gửi HTTP. Nếu provider và consumer có cấu hình Jackson khác nhau, phải kiểm tra ranh giới serialization/deserialization chứ không chỉ so sánh object Java.

### Bài tập mở rộng nhỏ

1. Thêm field `unitPrice` (JSON number) mà `checkout-consumer` mới cần; hai nhóm thống nhất optionality và giá trị mẫu.
2. Thêm contract mới cho consumer cần giá, giữ contract cũ cho client chưa nâng cấp.
3. Chạy generated tests để xác nhận provider vẫn đáp ứng cả hai.
4. Thử đổi `unitPrice` thành string để xem test nào đỏ.
5. Chỉ loại bỏ field/hành vi cũ khi những consumer versions còn hoạt động không còn sử dụng nó.

## 17. Checklist trước khi kết thúc bài

- [ ] Có provider Spring Boot và endpoint HTTP thực.
- [ ] Contract DSL nằm trong đúng thư mục plugin theo dõi.
- [ ] Request, response status, header và JSON body được mô tả rõ.
- [ ] Có base class cho generated tests và HTTP test target phù hợp.
- [ ] Đã nhìn thấy generated source, không chỉnh sửa generated source bằng tay.
- [ ] Task `contractTest` chạy kiểm thử thật, không chỉ tạo task xanh rỗng.
- [ ] Có ít nhất một lần tạo lỗi có chủ đích để chứng minh assertion phát hiện mismatch.
- [ ] Đã sửa lỗi và có bộ provider contract tests xanh.
- [ ] Hiểu cách tạo stub và điều kiện để consumer tải được artifact versioned.
- [ ] Không nhầm SCC stub test xanh với Pact Broker `can-i-deploy` hoặc kiểm chứng production.

**Điểm cốt lõi:** quy trình tối thiểu đáng tin không phải là "có file Groovy rồi build xanh". Nó là **contract được thỏa thuận → generated tests xuất hiện → provider Spring thật được kiểm tra → sai khác làm test đỏ → sửa đúng làm test xanh → stub được sinh từ cùng cam kết để consumer kiểm tra**. Khi hiểu chuỗi bằng chứng này, bạn có thể mở rộng sang dữ liệu cô lập, quản lý version, nhiều consumer và CI/CD mà không đánh đồng một task thành công với một tích hợp đã được kiểm chứng.
