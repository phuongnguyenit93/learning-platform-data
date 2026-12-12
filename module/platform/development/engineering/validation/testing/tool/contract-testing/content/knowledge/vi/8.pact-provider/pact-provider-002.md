# Cấu hình Pact JVM provider với JUnit Jupiter

Kiểm thử hợp đồng phía provider trả lời một câu hỏi cụ thể: **phiên bản hiện tại của dịch vụ cung cấp API có thực sự đáp ứng các tương tác mà consumer đã công bố hay không?** Trong hệ sinh thái Java/Spring, Pact JVM hỗ trợ chạy phép xác minh này bằng JUnit Jupiter (JUnit 5). Provider verification đọc hợp đồng Pact, tạo request theo từng tương tác, gọi provider thật trong môi trường kiểm thử và đối chiếu response với kỳ vọng của consumer.

Giả sử `order-service` gọi HTTP đến `catalog-service` để lấy giá sản phẩm. Unit test của catalog có thể xanh, nhưng việc đổi tên field `priceMinor`, sửa mã HTTP hoặc thay đường dẫn endpoint vẫn có thể phá vỡ order. Khi có Pact từ order, test phía catalog cần tự động phát hiện các thay đổi ấy **trước khi triển khai**.

Bài học tập trung vào cấu hình Pact JVM provider với **JUnit Jupiter** trong Spring Boot: dependency, annotation, nguồn Pact, HTTP target, provider state, cô lập dữ liệu, chạy verification và xuất kết quả sang Pact Broker. Các ví dụ dùng HTTP request–response; message contract cần target và cơ chế phát message khác.

## 1. Provider verification nằm ở đâu trong luồng Pact?

Một vòng contract testing thường gồm ba chặng:

1. **Consumer test:** `order-service` chạy client HTTP của mình trước mock server Pact, xác minh request mà client gửi và response mà nó sử dụng. Test tạo ra Pact file.
2. **Provider verification:** `catalog-service` đọc Pact tương ứng rồi **gọi API thật** của catalog trong môi trường test. Mỗi tương tác phải đáp ứng các matching rules đã công bố.
3. **Release gate:** Pact Broker lưu các phiên bản Pact, kết quả verification và thông tin triển khai; pipeline dùng chúng để kiểm tra tính tương thích trước khi phát hành.

```mermaid
sequenceDiagram
    participant CT as order-service consumer test
    participant BR as Pact file / Pact Broker
    participant PT as catalog-service JUnit Jupiter
    participant API as catalog-service HTTP API
    CT->>BR: Publish Pact theo consumer version
    PT->>BR: Tải những Pact cần xác minh
    PT->>PT: Chuẩn bị provider state
    PT->>API: Phát lại HTTP request theo Pact
    API-->>PT: Response thực
    PT->>PT: So khớp status / headers / body
    PT->>BR: Publish verification result theo provider version
```

Provider verification **không phải** việc provider tự viết lại kỳ vọng bằng một bộ mock độc lập. Kỳ vọng phải được lấy từ hợp đồng do consumer tạo ra hoặc từ một nguồn Pact đã thống nhất. Nếu provider tự chỉnh nội dung Pact để phù hợp implementation mới mà không cập nhật nhu cầu consumer, ý nghĩa bảo vệ tương thích sẽ bị suy giảm.

### Thành phần chính

| Thành phần | Vai trò |
|---|---|
| `@Provider` | Khai báo tên provider đúng như tên trong Pact |
| `@PactFolder` | Tải file Pact từ thư mục cục bộ |
| `@PactBroker` | Tải Pact từ Pact Broker |
| `@ExtendWith(PactVerificationInvocationContextProvider.class)` | Cho JUnit Jupiter tạo invocation cho các tương tác Pact |
| `@TestTemplate` | Định nghĩa phương thức kiểm thử được chạy cho từng invocation |
| `PactVerificationContext` | Chứa ngữ cảnh tương tác và thực hiện `verifyInteraction()` |
| `HttpTestTarget` | Trỏ verification đến HTTP server đang chạy |
| `@State` | Chuẩn bị dữ liệu/điều kiện mà từng interaction yêu cầu |

Trong nhiều dự án, những annotation này xuất hiện cạnh `@SpringBootTest`. Spring khởi động provider; JUnit Jupiter và Pact phối hợp tạo các lượt verification; provider state bảo đảm dữ liệu đầu vào ổn định.

## 2. Ví dụ hợp đồng giữa order-service và catalog-service

Giả sử consumer muốn tương tác:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Khi sản phẩm tồn tại, provider cần trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Nếu sản phẩm không tồn tại, một interaction khác có thể yêu cầu `404 Not Found`. Hợp đồng không nhất thiết cần khóa mọi field nội bộ; nó thường chỉ ràng buộc các dữ liệu mà order-service thực sự sử dụng.

Trong test consumer Pact, hai interaction có thể có provider state lần lượt là:

- `product KB-42 exists`
- `product KB-99 does not exist`

Tên state là một **chuỗi nhận diện điều kiện kiểm thử**, không phải dữ liệu trong HTTP request. Provider phải cung cấp logic chuẩn bị state tương ứng khi verifier gọi vào tương tác.

Một consumer contract DSL rút gọn có thể trông như sau:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact existingProduct(
        PactDslWithProvider builder) {

    return builder
        .given("product KB-42 exists")
        .uponReceiving("order-service requests KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .stringType("name", "Mechanical keyboard")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Đây là định nghĩa interaction để thấy nguồn dữ liệu cho provider verification, không phải một consumer test hoàn chỉnh. Consumer test thực tế còn cần Pact JUnit extension, mock server và một lời gọi bằng client HTTP thật của consumer. Tên provider trong `@Pact` phải khớp tên ở `@Provider` của provider test.

## 3. Thêm dependency Pact JVM cho JUnit Jupiter

### Gradle với Spring Boot

Một cấu hình Gradle Groovy DSL minh họa:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

def pactJvmVersion = providers.gradleProperty('pactJvmVersion').get()

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation "au.com.dius.pact.provider:junit5:$pactJvmVersion"
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`<spring-boot-version>`, `<dependency-management-version>` và Gradle property `pactJvmVersion` là chỗ điền **phiên bản thực sự tương thích với dự án**; không phải các phiên bản có thể resolve trực tiếp. Nếu dự án đã có Spring Boot plugin, chỉ cần bổ sung phần dependency và bảo đảm task test dùng JUnit Platform.

Điểm cần nhớ:

- Pact provider JUnit 5 sử dụng artifact `au.com.dius.pact.provider:junit5` trong các dòng Pact JVM 4.x phổ biến. Chọn phiên bản phù hợp Java, Spring và các dependency khác của dự án.
- `spring-boot-starter-test` cung cấp thành phần kiểm thử Spring và JUnit Jupiter theo cách quản lý phiên bản của Spring Boot.
- `useJUnitPlatform()` yêu cầu Gradle chạy JUnit Jupiter test. Nếu thiếu, test sử dụng `@TestTemplate` có thể không được phát hiện/chạy như kỳ vọng.
- Nếu dùng Maven, cần cấu hình Maven Surefire/JUnit Platform phù hợp thay cho `useJUnitPlatform()`; nguyên lý Pact verification không đổi.
- Không cần thêm consumer Pact dependency vào module provider chỉ để chạy provider verification.

Không nhất thiết phải dùng một Pact version mới nhất bất kể dự án. Cần kiểm tra tính tương thích của phiên bản đang dùng, đặc biệt khi nâng cấp JDK, Spring Boot hoặc Pact specification.

### Bố trí file test và Pact

Ví dụ cấu trúc logic:

```text
catalog-service/
├── src/main/java/com/example/catalog/...
├── src/test/java/com/example/catalog/
│   └── CatalogProviderPactTest.java
├── src/test/resources/
│   └── pacts/
│       └── order-service-catalog-service.json
└── build.gradle
```

File `order-service-catalog-service.json` phải là Pact do consumer tạo hoặc do quy trình publish/download được kiểm soát tạo ra. Không sửa Pact trong thư mục provider để né verification mismatch.

## 4. Cấu hình provider test JUnit Jupiter chạy trên HTTP thực

Đây là cấu hình nền tảng cho Spring Boot provider có thể khởi động server ở random port.

```java
package com.example.catalog;

import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductStore productStore;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        productStore.clear();
        productStore.save(
            new ProductDto("KB-42", "Mechanical keyboard", 129000L, "VND"));
    }

    @State("product KB-99 does not exist")
    void productMissing() {
        productStore.clear();
    }
}
```

Mã minh họa giả định ứng dụng có các kiểu `ProductStore` và `ProductDto` cùng phương thức `clear()`/`save()` phục vụ fixture. Bạn có thể thay chúng bằng repository và test fixture của hệ thống. Import `LocalServerPort` ở ví dụ tương ứng Spring Boot 3.x; các phiên bản framework khác có thể dùng package hoặc cách khởi động test server khác.

### Ý nghĩa của từng khối

**`@Provider("catalog-service")`** gắn tên provider của test với tên provider trong Pact file. Nếu Pact ghi `catalog-api` nhưng annotation ghi `catalog-service`, việc chọn Pact và verify có thể không khớp. Tên này là định danh giao tiếp, không phải tên lớp Spring hay tên repository.

**`@PactFolder(...)`** khai báo nguồn Pact cục bộ. Phương thức `verifyPact` không phải test HTTP thông thường do bạn tự viết request; Pact tạo invocation từ những interaction được đọc và chính nó phát request để so sánh response.

**`@SpringBootTest(RANDOM_PORT)`** khởi chạy server HTTP của ứng dụng trong test context. Vì port được chọn lúc chạy, `@LocalServerPort` cung cấp số port thực để truyền vào target. Không giả định server luôn chạy ở 8080.

**`configureTarget(...)`** kết nối Pact verifier với HTTP endpoint đã khởi chạy. Nếu target trỏ nhầm server hoặc sai base path, verification sẽ gọi sai nơi và thất bại dù implementation có thể đúng.

**`@TestTemplate` + `@ExtendWith(...)`** cho JUnit Jupiter thực hiện các tương tác dưới dạng những invocation riêng. Trong phần thân, `context.verifyInteraction()` kích hoạt việc xác minh tương tác đang được thực thi. Nếu bạn quên lời gọi này, phương thức test không còn thực hiện verification như dự định.

**`@State`** cho Pact biết cách thiết lập dữ liệu cho điều kiện đã nêu trong contract. Chúng không phải endpoint production và không nên bị gọi bởi consumer trong luồng nghiệp vụ.

### Vì sao cần gọi HTTP thật?

Nếu test chỉ gọi trực tiếp phương thức Java của service, nó có thể bỏ qua:

- Spring MVC mapping và path/HTTP method;
- bộ chuyển đổi JSON và Jackson annotation;
- HTTP status và response headers;
- validation, filters và security configuration.

Provider verification được thiết kế để kiểm tra tương tác theo giao diện mà consumer nhìn thấy. Với REST provider, cấu hình target tới server Spring Boot giúp kiểm tra giao tiếp ở ranh giới HTTP. Các integration/service test bổ sung vẫn cần thiết cho nghiệp vụ và hạ tầng.

## 5. Đảm bảo provider state đáng tin cậy

### Provider state là điều kiện tiền đề

Với state `product KB-42 exists`, Pact cần provider ở tình trạng có sản phẩm `KB-42` **trước** khi gửi `GET /api/products/KB-42`. Provider state callback là nơi chuẩn bị điều kiện đó, chẳng hạn tạo bản ghi test.

Với state `product KB-99 does not exist`, hãy bảo đảm sản phẩm `KB-99` không tồn tại. Nếu test dữ liệu được chia sẻ, chỉ gọi `deleteById("KB-99")` có thể chưa đủ khi các quan hệ hoặc cache còn tồn tại; nên có chiến lược cô lập dữ liệu rõ ràng.

Một implementation ở production có thể dùng JPA repository thay cho `ProductStore`:

```java
@State("product KB-42 exists")
void productExists() {
    productRepository.deleteAll();

    productRepository.save(
        new ProductEntity(
            "KB-42",
            "Mechanical keyboard",
            129000L,
            "VND"
        )
    );
}
```

Ví dụ này giả định entity và repository hỗ trợ các thao tác trên; trong dự án thật, nên thay thao tác xóa toàn bộ dữ liệu bằng **test database/schema riêng** hoặc fixture có phạm vi an toàn. Không được chạy các thao tác xóa dữ liệu này trên database production hay trên môi trường chia sẻ có dữ liệu thật.

### Điều cần tránh khi setup state

- Phụ thuộc vào bản ghi đã tồn tại từ lần chạy test trước.
- Dùng ID ngẫu nhiên trong setup nhưng Pact request cố định ID khác.
- Giả định các interaction luôn được chạy theo một thứ tự nhất định.
- Dùng chung mutable in-memory store trong những test chạy song song mà không khóa hoặc reset an toàn.
- Đặt setup trong transaction của test rồi để transaction rollback trước khi request HTTP thực được xử lý ở thread khác. Kết quả có thể là provider không nhìn thấy dữ liệu đã chuẩn bị.
- Gắn `@State` sai tên so với chuỗi `given(...)` của Pact.
- Chuẩn bị state bằng cách mock toàn bộ HTTP controller rồi tuyên bố đã xác minh API thực tế.

Khi kiểm thử Spring qua một server chạy ở random port, các request thường chạy ở thread HTTP khác thread JUnit. Vì vậy, cách setup dữ liệu và transaction boundary phải bảo đảm request HTTP có thể đọc được fixture. Dùng dữ liệu test có thể đọc từ transaction của request và dọn dẹp sau interaction hoặc bằng reset rõ ràng là lựa chọn dễ kiểm soát hơn.

### State có tham số

Một số hợp đồng có provider state mang tham số, ví dụ `product exists` với `sku=KB-42`. Pact JVM hỗ trợ các cách biểu diễn và binding tham số theo phiên bản. Khi sử dụng, hãy kiểm tra quy ước map/parameter của phiên bản thư viện thay vì hard-code nhiều state gần giống nhau.

Đối với bài học nền tảng, state tường minh cho từng nhánh giúp thấy rõ kết nối từ consumer interaction đến dữ liệu provider.

## 6. Chạy verification với Pact file cục bộ

Bắt đầu từ một Pact file đã được consumer test tạo ra, ví dụ `order-service-catalog-service.json`. Đặt file vào thư mục được `@PactFolder` trỏ tới.

Bước diễn ra khi chạy JUnit test:

1. JUnit Jupiter nhận diện `CatalogProviderPactTest`.
2. Pact extension đọc các tương tác từ thư mục Pact.
3. Với interaction có provider state, Pact gọi callback `@State` tương ứng.
4. Pact gửi request thực đến `HttpTestTarget`.
5. Pact so khớp HTTP status, headers và body theo matching rules.
6. Từng interaction được báo thành công hoặc thất bại trong kết quả kiểm thử.

Một ví dụ câu lệnh Gradle chạy riêng class test:

```bash
./gradlew test --tests "com.example.catalog.CatalogProviderPactTest" -PpactJvmVersion=YOUR_COMPATIBLE_VERSION
```

`YOUR_COMPATIBLE_VERSION` phải thay bằng Pact JVM version phù hợp; đây là ví dụ cách chạy cho dự án dùng Gradle wrapper, không phải một lệnh được thực thi trong bài học.

Nếu provider hiện trả:

```json
{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "price": 129000,
  "currency": "VND"
}
```

trong khi Pact yêu cầu `priceMinor`, interaction có thể thất bại ở bước so khớp body. Lỗi này thường đi kèm thông tin field/property bị thiếu hoặc không đúng kiểu. Bước xử lý đúng là xác nhận kỳ vọng của consumer và sửa API hoặc phối hợp nâng cấp contract, thay vì tự sửa file Pact để bỏ qua field.

### Tránh “test xanh nhưng không có Pact nào được verify”

Một pipeline có thể trông xanh khi test bị bỏ qua, class không được chọn, thư mục Pact trống hoặc selector Broker không trả về interaction cần kiểm tra. Do đó, ngoài exit code, cần quan sát số interaction thực sự được chạy và xác nhận nguồn Pact đúng.

Cách xác minh mang tính vận hành:

- JUnit report có các invocation của provider verification.
- Nguồn Pact chứa đúng provider và đúng phiên bản consumer cần kiểm tra.
- Không có interaction bị âm thầm bỏ qua do tên provider/state sai.
- Pipeline có quy tắc phát hiện thiếu hợp đồng cần thiết, tùy chiến lược phát hành.

**Không có verification failure không đồng nghĩa đã có bằng chứng verification**, nếu thực tế chưa chạy tương tác nào.

## 7. Chuyển từ local Pact sang Pact Broker

### Vì sao dùng Broker?

Sao chép Pact file vào repository provider phù hợp với ví dụ nhỏ hoặc giai đoạn thử nghiệm. Khi nhiều consumer cùng dùng một provider và deploy độc lập, Broker giúp tránh xác minh nhầm file cũ:

- Consumer publish Pact với phiên bản/branch của mình.
- Provider tìm những Pact đang cần hỗ trợ.
- Provider publish verification result cùng phiên bản build/commit.
- Pipeline đánh giá tương thích trước deploy (chẳng hạn `can-i-deploy`).
- Sau deploy, pipeline ghi nhận phiên bản đã triển khai để các lần kiểm tra tiếp theo có dữ liệu đúng.

### Thay annotation nguồn Pact

Ở class test, giữ `@Provider("catalog-service")` và phần JUnit/HTTP target, nhưng thay nguồn file cục bộ:

```java
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {
    // Cấu hình HttpTestTarget, @TestTemplate và @State như ví dụ trước.
}
```

Đây là phần minh họa điểm thay thế annotation; nó **không phải class chạy độc lập** nếu bỏ các phần còn lại. Mỗi class test nên dùng nguồn Pact phù hợp với mục đích: `@PactFolder` khi làm việc với file cục bộ, `@PactBroker` khi cần đọc từ Broker. Tránh dùng cả hai nguồn mà không chủ ý vì có thể xác minh dư hoặc nhầm Pact.

Kết nối Broker thường dùng URL, thông tin xác thực và các thuộc tính verifier được cấp bởi môi trường CI. Tên cấu hình được Pact JVM hỗ trợ có thể khác nhau theo phiên bản; các thuộc tính thường gặp trong các dòng Pact JVM 4.x bao gồm:

| Cấu hình thường gặp | Mục đích |
|---|---|
| `pactbroker.url` | Địa chỉ Broker |
| `pactbroker.auth.token` | Token truy cập Broker |
| `pact.provider.version` | Phiên bản provider được verify |
| `pact.verifier.publishResults` | Bật publish verification result |
| Consumer selectors | Chọn Pact từ những consumer/branch/version cần hỗ trợ |

Các thuộc tính này được truyền cho **JVM chạy test**. Đặt `-D...` cho tiến trình Gradle launcher chưa chắc chuyển thẳng sang JVM của tác vụ `Test` nếu build không forward. Trong Gradle, nên cấu hình explicit qua `systemProperty`:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    if (System.getenv('PACT_BROKER_URL')) {
        systemProperty 'pactbroker.url', System.getenv('PACT_BROKER_URL')
    }
    if (System.getenv('PACT_BROKER_TOKEN')) {
        systemProperty 'pactbroker.auth.token', System.getenv('PACT_BROKER_TOKEN')
    }
    if (System.getenv('GIT_COMMIT_SHA')) {
        systemProperty 'pact.provider.version', System.getenv('GIT_COMMIT_SHA')
    }

    systemProperty 'pact.verifier.publishResults',
        (System.getenv('CI') != null).toString()
}
```

Đây là cấu hình minh họa cho dự án dùng những tên property phổ biến đã nêu. Hãy đối chiếu với version Pact JVM đã chọn, cách annotation `@PactBroker` nhận cấu hình và chính sách bảo mật của CI. Token chỉ nên được cung cấp qua secret manager/CI environment, không commit vào repository hoặc ghi log.

Một rủi ro quan trọng là **chọn sai tập hợp Pact**. Nếu verifier chỉ tải Pact của nhánh mới nhất, một consumer cũ đang chạy trên production có thể không được xác minh. Ngược lại, tải tất cả Pact từ mọi nhánh thử nghiệm có thể tạo lỗi không liên quan. Chọn consumer version selectors theo chiến lược triển khai, ví dụ những phiên bản đang chạy trong môi trường đích cùng các nhánh được phép phát hành, với cú pháp phù hợp bản Pact đang dùng.

### Publish result khác với can-i-deploy

`@PactBroker` chỉ xác định nguồn Pact; test provider phải thực sự chạy interaction và **publish** verification result với provider version thích hợp. Lệnh `can-i-deploy` sau đó dùng thông tin đã lưu để quyết định một tổ hợp version có tương thích không. Đây là hai giai đoạn riêng:

```mermaid
flowchart LR
    C["Consumer pact published"]
    P["Provider verification"]
    R["Verification result by version"]
    G{"can-i-deploy?"}
    D["Deploy"]
    X["Sửa lỗi tương thích"]
    C --> P --> R --> G
    G -->|"Compatible"| D
    G -->|"Incompatible or unknown"| X
```

Nếu consumer publish Pact mới mà provider chưa verify, Broker có thể thiếu bằng chứng để cho phép deploy. Nếu verification bị fail, provider cần sửa behavior hoặc phối hợp thay đổi hợp đồng một cách có kiểm soát.

## 8. Kiểm thử các nhánh response, không chỉ happy path

Một provider HTTP cần xác minh từng tương tác mà consumer thực sự sử dụng. Ví dụ:

| Provider state | Request | Response contract | Ý nghĩa |
|---|---|---|---|
| `product KB-42 exists` | `GET /api/products/KB-42` | `200` với `sku`, `name`, `priceMinor`, `currency` | Consumer đọc sản phẩm thành công |
| `product KB-99 does not exist` | `GET /api/products/KB-99` | `404` với cấu trúc lỗi đã thống nhất | Consumer xử lý không tìm thấy |
| `product KB-42 is unavailable` | `GET /api/products/KB-42` | `200` với `available=false` nếu contract có field này | Consumer không cho đặt hàng |
| `request is unauthorized` | `GET /api/products/KB-42` không có token | `401` nếu consumer phụ thuộc vào nhánh này | Consumer xử lý xác thực |

Các interaction tương ứng cần được consumer công bố. Provider test không thể tự tạo ra bằng chứng cho tình huống chưa nằm trong Pact mà nó nhận. Vì vậy, contract coverage phản ánh **nhu cầu consumer**, không tự động bằng coverage của mọi chức năng provider.

### Matching rules không phải snapshot toàn bộ DTO

Một interaction yêu cầu `priceMinor` kiểu số có thể chấp nhận giá trị thay đổi nếu Pact đã khai báo type matcher. Một field response bổ sung mà consumer không dùng cũng thường được Pact cho phép, giúp API tiến hóa không phá vỡ consumer.

Nhưng cần cẩn thận với hai điều:

- Type matcher cho số không tự chứng minh số tiền không âm hoặc đúng đơn vị tiền tệ; quy tắc nghiệp vụ phải có test phù hợp.
- Bỏ field khỏi Pact response kỳ vọng thường không yêu cầu provider **phải bỏ field đó**. Nếu “field không được xuất hiện” là quy tắc bảo mật/API, cần một provider-side test bổ sung kiểm tra JSON thực.

## 9. Xử lý authentication, header và base path

Một provider thực tế hiếm khi chỉ có endpoint công khai. Pact request có thể chứa auth token, tenant ID hoặc header nghiệp vụ. Provider verification phải gửi request phù hợp với contract và thiết lập điều kiện test có thể xác minh được.

Các lựa chọn phổ biến:

1. Dùng test token hợp lệ và security configuration đại diện môi trường chạy thật.
2. Thiết lập user/tenant qua provider state hoặc một test fixture an toàn.
3. Khi cần, cấu hình target request filter/hook của Pact để đưa credential dành riêng cho môi trường test mà không ghi secret cố định vào Pact file.

Mục tiêu là xác minh hành vi provider ở ranh giới HTTP; nếu vô hiệu hóa hoàn toàn security filter để test xanh, cần hiểu rằng những ràng buộc authentication/authorization trong production chưa được kiểm tra bởi phép verification đó.

Với API có `context-path` hoặc gateway base path, `HttpTestTarget` phải trỏ đúng địa chỉ mà request trong Pact mô tả. Nếu Pact path đã là `/api/products/KB-42` thì không tùy tiện thêm tiền tố `/api` một lần nữa; tránh lỗi `404` do nhân đôi path hoặc trỏ sai service.

Nếu trong production có gateway sửa header hoặc path, hãy xác định contract áp dụng cho **điểm giao tiếp nào**: trực tiếp giữa các service hay từ consumer qua gateway. Test target phải phản ánh đúng ranh giới được bảo vệ.

## 10. Những lỗi cấu hình thường gặp và cách đọc tín hiệu

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Test không chạy | Thiếu JUnit Platform, class không được phát hiện, không có `@TestTemplate`/extension | Gradle `useJUnitPlatform()`, annotation, test report |
| Không có interaction | Pact folder trống, tên provider không khớp, Broker selector không trả Pact | Nguồn Pact, `@Provider`, version selector |
| `Connection refused` | HTTP target sai host/port hoặc Spring server chưa khởi động | `@SpringBootTest`, `@LocalServerPort`, `HttpTestTarget` |
| `404` ở mọi interaction | Sai path, context path, route hoặc target nhầm ứng dụng | Spring mapping và base path thực |
| “No state change handler” hoặc lỗi state | Chuỗi `given` không trùng `@State`, callback không được tìm thấy | Tên state, vị trí method, package/annotation |
| Response sai body | Jackson serialization, field name/type/status không khớp Pact | JSON HTTP thực và matching rules |
| `401/403` ngoài dự kiến | Auth/header không được thiết lập theo contract hoặc security chặn | Credential test, filter, policy |
| Thỉnh thoảng pass/fail | Dữ liệu test không cô lập, race condition, transaction hoặc cache | Provider state, dọn dẹp fixture, mức song song |
| Broker publish thất bại | Thiếu token/quyền, sai URL, thiếu provider version | Cấu hình CI và kết nối Broker |
| Pipeline xanh nhưng không có kết quả Broker | Chưa publish, thiếu build/version metadata hoặc test không chạy interaction | Test report và Broker verification result |

### Ví dụ phân tích một lỗi

Consumer Pact yêu cầu:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Provider đổi serializer và trả:

```json
{
  "sku": "KB-42",
  "price": {
    "amount": 129000,
    "currency": "VND"
  }
}
```

Nếu Pact verification báo thiếu `priceMinor`, đây có thể là **breaking change** với order-service dù provider unit test vẫn xanh. Cách giải quyết thường là giữ response tương thích với consumer hiện tại trong giai đoạn chuyển đổi hoặc nâng cấp consumer theo một kế hoạch version hóa được xác minh. Không nên đổi Pact chỉ để trùng với response mới nếu consumer chưa dùng được response đó.

### Khi kiểm thử provider state bằng DB thật

Giả sử `productExists()` ghi dữ liệu vào H2/PostgreSQL test, nhưng HTTP handler chạy trong transaction khác. Nếu dữ liệu vừa tạo chưa commit, request có thể trả `404`. Khi đó lỗi là thiết kế fixture, không nhất thiết là API contract. Cần bảo đảm setup state hoàn tất và visible trước verification request.

Nếu test chạy song song cùng DB/schema, mỗi state cần phạm vi dữ liệu riêng và cơ chế cleanup phù hợp. Dùng cùng một SKU cố định cho nhiều test song song có thể gây race condition. Tùy chiến lược, có thể chạy tuần tự, dùng transaction đã commit, namespace dữ liệu test hoặc isolated container database.

## 11. Hướng phát triển cho nhiều consumer và nhiều phiên bản

Một provider `catalog-service` có thể phục vụ:

- `order-service` cần giá và đơn vị tiền;
- `recommendation-service` cần danh mục và trạng thái sản phẩm;
- `search-service` cần SKU và tiêu đề.

Mỗi consumer nên mô tả phần API nó thật sự sử dụng. Provider verification tải các Pact liên quan và kiểm chứng các yêu cầu đó, tránh khóa toàn bộ response thành một snapshot chung quá cứng.

Những rủi ro khi phát hành độc lập:

- Provider bỏ field cũ khi consumer cũ vẫn đang chạy.
- Provider verification chỉ chọn Pact từ main branch, bỏ qua những consumer version triển khai ở môi trường khác.
- Một consumer chưa publish pact hoặc chưa được đưa vào selectors nên không có bằng chứng tương thích.
- Pact Broker có kết quả xanh cho provider version trước nhưng build sắp deploy là phiên bản mới chưa verify.

Mô hình release đáng tin cậy đòi hỏi:

1. Consumer contract tests tạo/publish Pact theo consumer version.
2. Provider verification chạy trên mã build tương ứng và publish kết quả theo provider version.
3. Pipeline chọn Pact hợp lý theo consumer version/environment.
4. Trước deploy, chạy compatibility gate cho tổ hợp phiên bản cần triển khai.
5. Sau deploy, ghi nhận phiên bản đã triển khai để các quyết định về sau chính xác.

Provider test JUnit Jupiter là **khâu xác minh behavior** trong quy trình này; Pact Broker đóng vai trò **nguồn chứng cứ phiên bản**, còn chính sách CI/CD quyết định **khi nào được triển khai**.

## 12. Phân biệt Pact provider test với Spring Cloud Contract

Cả Pact và Spring Cloud Contract có thể được dùng trong hệ sinh thái Java/Spring nhưng tổ chức nguồn hợp đồng khác nhau.

| Đặc điểm | Pact provider + JUnit Jupiter | Spring Cloud Contract |
|---|---|---|
| Nguồn kỳ vọng | Pact do consumer tạo, lưu local hoặc Broker | Hợp đồng thường được lưu và duy trì trong repository của provider |
| Phép kiểm tra provider | JUnit Jupiter Pact verifier phát lại tương tác theo Pact | Build plugin thường sinh test provider từ contract DSL |
| Môi trường hỗ trợ consumer | Pact mock server trong consumer test | Stub artifact sinh từ contract, có thể dùng với Stub Runner |
| Theo dõi khả năng tương thích | Pact Broker cùng verification results và version records | Phụ thuộc version hóa contract/stub và CI policy của dự án |
| Cách mở rộng | Thêm Pact từ nhiều consumer và state tương ứng | Thêm contract và test/stub được sinh theo nguồn provider quản lý |

Hai công cụ cùng nhằm giảm lỗi tích hợp nhưng một bài test JUnit Jupiter Pact provider **không tự động sinh stub Spring Cloud Contract**, và việc sinh stub Spring Cloud Contract **không tự động publish Pact verification result**. Chọn quy trình phù hợp quyền sở hữu API, release cadence và stack của nhóm; tránh duy trì hai nguồn hợp đồng không đồng bộ cho cùng một tương tác.

## 13. Checklist cấu hình trước khi tích hợp CI/CD

- [ ] Module provider có dependency `au.com.dius.pact.provider:junit5` tương thích với Java, Spring Boot và JUnit Jupiter.
- [ ] Gradle task `test` bật `useJUnitPlatform()` hoặc Maven dùng cấu hình JUnit Platform phù hợp.
- [ ] Test class có `@Provider` đúng tên trong Pact.
- [ ] Chọn đúng `@PactFolder` hoặc `@PactBroker` và xác minh nguồn thực sự có Pact được dùng.
- [ ] Có `@TestTemplate`, `@ExtendWith(PactVerificationInvocationContextProvider.class)` và gọi `context.verifyInteraction()`.
- [ ] `PactVerificationContext` được trỏ đến `HttpTestTarget` đúng host, port và base path.
- [ ] Mỗi provider state trong Pact có handler `@State` hoặc cơ chế state tương ứng được cấu hình.
- [ ] Fixture có dữ liệu xác định, được cô lập và nhìn thấy bởi request HTTP thực.
- [ ] Những response quan trọng (`200`, `404`, auth/error...) có interaction nếu consumer phụ thuộc vào chúng.
- [ ] Test report cho thấy các interaction Pact thực sự được verify, không chỉ có exit code xanh.
- [ ] Khi dùng Broker: token/URL được cấp an toàn, selector chọn đúng consumer versions, verification result gắn đúng provider version.
- [ ] CI/CD kiểm tra khả năng tương thích trước deploy và ghi nhận phiên bản triển khai sau deploy.

## 14. Bài tập suy luận

**Tình huống A.** Consumer Pact có state `product KB-42 exists`. Provider test đã thiết lập `HttpTestTarget` đúng port nhưng báo “provider state handler not found”.

**Phân tích:** Port không giải quyết yêu cầu state. Cần khai báo `@State("product KB-42 exists")` theo đúng tên và đảm bảo verifier nhìn thấy handler. Nếu logic setup nằm ở lớp hỗ trợ khác, phải đăng ký đúng cơ chế state handler của phiên bản Pact JVM.

**Tình huống B.** Test local xanh với Pact file một tuần trước; consumer đã đổi contract trong Broker và producer chưa verify Pact mới.

**Phân tích:** Kết quả local chỉ chứng minh khả năng tương thích với Pact cũ. Provider pipeline cần lấy Pact mới liên quan đến consumer version đích, chạy verification và publish kết quả gắn với build sắp triển khai.

**Tình huống C.** Provider state tạo bản ghi bằng repository nhưng test HTTP ngẫu nhiên trả `404`, chỉ lỗi trên CI.

**Phân tích:** Kiểm tra transaction/commit, thứ tự setup, cache, DB dùng chung và tính song song. Provider state phải chuẩn bị dữ liệu mà server HTTP thấy được; không dùng transaction rollback chưa commit rồi mong thread HTTP khác đọc được bản ghi.

**Tình huống D.** JUnit hiển thị 0 interaction nhưng pipeline vẫn báo thành công.

**Phân tích:** Đây là lỗ hổng trong quy trình kiểm thử. Xem lại `@PactFolder`/Broker selector, tên provider, nguồn Pact, JUnit test discovery và yêu cầu pipeline xác nhận các tương tác cần thiết thực sự được chạy.

**Tình huống E.** Provider thêm field `promotionCode` vào response. Pact không yêu cầu field này; verification vẫn xanh.

**Phân tích:** Điều này thường phù hợp nguyên lý Pact kiểm tra những gì consumer dựa vào. Extra response fields thường được chấp nhận, nhưng nếu field mới ảnh hưởng consumer deserialize nghiêm ngặt hoặc mang ý nghĩa nghiệp vụ bất thường, cần có những test bổ sung phù hợp.

## Kết luận

Cấu hình Pact JVM provider với JUnit Jupiter xoay quanh một chuỗi rõ ràng: **tải Pact của consumer → chuẩn bị provider state → trỏ HTTP target tới Spring Boot provider → gọi `verifyInteraction()` → ghi nhận kết quả theo phiên bản**. Các annotation `@Provider`, `@PactFolder` hoặc `@PactBroker`, `@TestTemplate`, `@ExtendWith` và `@State` đảm nhiệm từng phần của chuỗi đó.

Một provider verification có giá trị khi nó thực sự chạy trên implementation ở ranh giới HTTP, với dữ liệu được cô lập và đúng Pact của consumer cần hỗ trợ. Khi tích hợp Pact Broker và CI/CD, kết quả đó trở thành bằng chứng để phát hiện breaking change trước khi hai phiên bản dịch vụ không tương thích được triển khai cùng nhau.

