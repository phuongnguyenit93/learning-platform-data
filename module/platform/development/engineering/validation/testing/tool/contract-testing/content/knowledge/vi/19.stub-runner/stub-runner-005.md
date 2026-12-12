# Cấu hình @AutoConfigureStubRunner

Trong kiểm thử consumer của ứng dụng Java/Spring, nhóm cần xác minh HTTP client thật gửi đúng request và xử lý response đúng cách mà không phải khởi động provider bên ngoài. **Spring Cloud Contract Stub Runner** tải stub mappings được sinh từ contract, khởi chạy stub server và cung cấp địa chỉ/port để test trỏ client tới. Annotation `@AutoConfigureStubRunner` tích hợp vòng đời Stub Runner vào Spring test context.

Ví dụ `checkout-service` gọi `pricing-service`. Provider đã phát hành stub artifact `com.example:pricing-service:2.4.0:stubs`. Khi test checkout khởi động, Stub Runner tải artifact, chạy stub server, rồi test gọi `PricingClient` qua HTTP. Nhờ đó test kiểm tra serialization, headers, path, query, status và response mapping của client adapter với một contract đã version hóa.

Bài thuộc chương **Stub Runner**, trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản và CI/CD.

**Mục tiêu:** hiểu annotation, khai báo stub coordinates, chọn nguồn tải stub, lấy port, cấu hình nhiều provider, kết nối HTTP client, chẩn đoán lỗi và đưa Stub Runner vào CI có thể tái lập.

## 1. @AutoConfigureStubRunner làm gì?

`@AutoConfigureStubRunner` tích hợp Stub Runner vào Spring test context. Khi context được tạo, cấu hình yêu cầu Stub Runner tìm các stub artifacts theo coordinates, khởi chạy stub servers và đăng ký thông tin để test lấy endpoint.

Nó thường đảm nhiệm bốn việc:

1. Resolve stub artifact theo group, artifact, version và classifier.
2. Load các HTTP stub mappings được đóng gói trong artifact.
3. Start stub server trên port được cấu hình hoặc cấp phát.
4. Expose endpoint để test cấu hình HTTP client.

Annotation **không** khởi chạy provider application thật, không thực thi provider generated tests và không xác minh Pact Broker compatibility. Nó mô phỏng response theo stub mappings đã sinh từ contract.

### 1.1. Vị trí trong kiến trúc test

```mermaid
flowchart LR
    A[Checkout Spring test context] --> B[@AutoConfigureStubRunner]
    B --> C[Resolve pricing stubs artifact]
    C --> D[Load WireMock mappings]
    D --> E[Start stub server]
    E --> F[Expose host and port]
    F --> G[PricingClient sends HTTP request]
    G --> E
    E --> H[Stub response]
    H --> G
    G --> I[Assertions on consumer behavior]
```

Client vẫn phải đi qua HTTP boundary. Nếu test thay `PricingClient` bằng Mockito mock, Stub Runner có thể đã khởi động nhưng không còn kiểm tra request/response của client adapter.

## 2. Dependency cần có trong test scope

Maven:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
```

Version nên được quản lý qua Spring Cloud Contract BOM hoặc dependency management tương thích với Spring Boot/Spring Cloud release train của dự án. Không lấy version mới nhất tùy tiện và không để test runtime với SCC plugin sinh stub dùng các phiên bản không tương thích.

Stub Runner là công cụ test; dependency nên nằm trong test scope. Nếu checkout là consumer, khai báo dependency ở checkout. Provider module có trách nhiệm tạo/publish stubs; consumer module resolve và sử dụng chúng.

## 3. Cấu trúc cơ bản của annotation

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {
    // Test consumer HTTP client với pricing stub.
}
```

Các thành phần:

- `ids`: danh sách stub artifacts cần khởi chạy.
- `stubsMode`: nơi Stub Runner tìm artifact.
- `18089`: port ví dụ cho stub server.
- `LOCAL`: lấy artifact từ Maven local repository.

Annotation thường được import từ `org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner`; enum mode thuộc Stub Runner properties. Kiểm tra package/API theo SCC version dự án.

## 4. Hiểu đúng stub coordinates trong ids

Dạng coordinates thường dùng:

```text
groupId:artifactId:version:classifier:port
```

Ví dụ:

```text
com.example:pricing-service:2.4.0:stubs:18089
```

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| groupId | `com.example` | Namespace artifact |
| artifactId | `pricing-service` | Tên artifact |
| version | `2.4.0` | Phiên bản stub |
| classifier | `stubs` | Artifact chứa stub mappings |
| port | `18089` | Port stub server |

Classifier `stubs` là convention phổ biến của Spring Cloud Contract Maven plugin khi đóng gói mappings. Tên classifier thực tế phụ thuộc cấu hình phát hành artifact của provider; phải khớp coordinates đã publish.

### 4.1. Stub artifact khác application JAR

`com.example:pricing-service:2.4.0` và `com.example:pricing-service:2.4.0:stubs` là hai artifact variant:

- Application JAR chứa bytecode/provider implementation.
- Stub artifact chứa mappings để mô phỏng provider HTTP behavior trong consumer tests.

Consumer test thường cần stub artifact, không cần compile dependency vào provider implementation.### 4.2. Một stub hay nhiều stub?

`ids` có thể khai báo nhiều coordinates:

```java
@AutoConfigureStubRunner(
    ids = {
        "com.example:pricing-service:2.4.0:stubs:18089",
        "com.example:inventory-service:1.8.1:stubs:18090"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
```

Khi checkout cần cả pricing và inventory, mỗi artifact có server riêng. Không dùng chung một port cho nhiều stub servers. Nếu có nhiều provider, ghi rõ service nào ứng với port nào và cấu hình từng client riêng.

## 5. Chọn stubsMode: CLASSPATH, LOCAL hay REMOTE

Stub Runner hỗ trợ các mode lấy stubs phổ biến:

| Mode | Nguồn | Khi dùng |
|---|---|---|
| `CLASSPATH` | Stub mappings có sẵn trên test classpath | Test artifact/stubs đã được đưa vào classpath |
| `LOCAL` | Maven local repository hoặc cache local theo resolver | Phát triển local, build module đã install |
| `REMOTE` | Repository artifact từ xa | CI và test dùng artifact được publish |

Tên enum và hành vi chi tiết cần đối chiếu SCC version đã pin. Ý nghĩa vận hành:

- **CLASSPATH** không cần tải stub từ remote repository trong lúc test; mappings phải có sẵn trên classpath theo cấu hình.
- **LOCAL** thuận tiện khi provider build đã cài stub artifact vào local Maven repository.
- **REMOTE** phù hợp khi artifact đã publish vào repository mà consumer build được phép truy cập.

### 5.1. Ví dụ LOCAL

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {
}
```

Trước khi chạy, artifact coordinates phải tồn tại trong local repository mà Maven/Gradle resolver sử dụng. Nếu chưa cài/publish stub, Stub Runner không thể tự sinh contract thay provider.

### 5.2. Ví dụ REMOTE

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://repo.example.test/maven-releases"
)
class CheckoutPricingRemoteStubTest {
}
```

`repositoryRoot` là ví dụ về repository root; endpoint, authentication và repository layout phải khớp artifact repository của tổ chức. Không hardcode token/password trong source. Credentials nên được cấu hình bằng Maven settings, Gradle credentials hoặc secret store của CI.

### 5.3. Version động và release

Version như `+` hoặc `LATEST` có thể thuận tiện khi thử nghiệm, nhưng khiến hai lần chạy cùng commit tải hai nội dung stub khác nhau. Release verification nên pin version bất biến, lưu checksum và provider build/source revision. Version động chỉ nên dùng trong workflow phát triển có chủ đích.

## 6. Lấy port bằng @StubRunnerPort

Nếu không muốn hardcode port trong test logic, dùng `@StubRunnerPort` để nhận port được gán cho artifact:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;
}
```

Trong ví dụ, port `0` yêu cầu cấp port khả dụng theo khả năng của phiên bản/configuration. Test lấy port thực tế qua field được inject. Tên trong `@StubRunnerPort` thường tham chiếu artifactId; nếu artifact coordinates hoặc alias khác, phải dùng đúng identifier Stub Runner nhận diện.

Nếu SCC version đang dùng không hỗ trợ cách cấp port như ví dụ hoặc yêu cầu range/configuration khác, dùng một port được quản lý rõ ràng và tránh chạy song song các test suites có thể tranh chấp.

### 6.1. Dùng port để tạo HTTP client

Ví dụ giả định `PricingHttpClient` là adapter ứng dụng có constructor nhận `RestClient`. Trong dự án thực, dùng constructor/configuration tương ứng của client production:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @Test
    void sendsQuoteRequestAndMapsResponse() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + pricingPort)
            .build();

        PricingHttpClient client = new PricingHttpClient(restClient);

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualByComparingTo("250000");
        assertThat(quote.currency()).isEqualTo("VND");
    }
}
```

Ví dụ tập trung vào cách kết nối port; constructor, DTO và assertions phải khớp application code. Để kiểm tra adapter thật, cấu hình adapter production dùng base URL của stub trong test profile, không tạo một client hoàn toàn khác với logic production.

## 7. Kết nối base URL của client trong Spring test context

Ứng dụng có thể cấu hình endpoint pricing qua property:

```yaml
pricing:
  base-url: http://pricing-service
```

Trong production, `pricing.base-url` trỏ tới service discovery hoặc DNS thật. Trong test, phải trỏ tới host/port do Stub Runner cấp. Có vài cách tổ chức:

1. Dùng `@StubRunnerPort` và khởi tạo adapter test với port.
2. Dùng test configuration tạo bean client với base URL động.
3. Dùng property override nếu port được expose thành property trong SCC version/configuration đang dùng.
4. Dùng `@DynamicPropertySource` nếu có cách lấy port ổn định trước khi Spring tạo bean phụ thuộc property.

Không nên giả định tên property nội bộ của Stub Runner giống nhau giữa mọi version. Kiểm tra API/version cụ thể nếu chọn cách property-based. Khi dùng `@DynamicPropertySource`, phương thức đăng ký phải truy cập được port trước khi bean client được khởi tạo; field injection diễn ra sau đó nên không thể đọc field instance trong static method.

### 7.1. Giữ production adapter, thay endpoint

Một thiết kế tốt là HTTP client nhận base URL qua constructor hoặc configuration properties. Test chỉ thay endpoint:

```java
@ConfigurationProperties(prefix = "pricing")
public record PricingProperties(URI baseUrl) {
}
```

Adapter production sử dụng `PricingProperties` để xây `RestClient`. Test context cung cấp URI trỏ tới Stub Runner. Như vậy cùng serialization, headers, timeout và error mapping được test; chỉ host/port thay đổi.

## 8. Test một interaction thực tế

Giả sử stub mapping được sinh từ SCC contract:

- Request: `POST /v1/quotes`.
- Header: `Content-Type: application/json`.
- Body: `sku=SKU-42` và `quantity=2`.
- Response: `201`, `quoteId`, `amount`, `currency`.

Một test cần xác minh nhiều hơn việc server khởi động:

```java
@Test
void createsQuoteThroughPricingClient() {
    CreateQuoteRequest request =
        new CreateQuoteRequest("SKU-42", 2);

    Quote response = pricingClient.createQuote(request);

    assertThat(response.quoteId()).isNotBlank();
    assertThat(response.amount()).isEqualByComparingTo("250000");
    assertThat(response.currency()).isEqualTo("VND");
}
```

Nếu stub mapping match theo body/header/path, request sai có thể nhận 404 hoặc response mặc định từ stub server. Đây là tín hiệu client không gửi đúng interaction. Hãy kiểm tra logs của stub server và request thực tế để xác định mismatch.

### 8.1. Assert đúng phần consumer phụ thuộc

Không cần assert mọi field nội bộ của response nếu checkout không sử dụng. Nhưng các field ảnh hưởng quyết định nghiệp vụ phải được kiểm tra. Ví dụ checkout tính tổng tiền theo `amount` và hiển thị currency; test cần xác nhận type/value mapping phù hợp.

### 8.2. Kiểm tra error mapping

Consumer có thể cần xử lý 404 `SKU_NOT_FOUND` hoặc 409 `SKU_INACTIVE`. Tạo contract interactions riêng cho response lỗi và test adapter chuyển status/body thành exception hoặc domain result đúng. Một test happy path không chứng minh error handling hoạt động.

## 9. Nhiều provider và cấu hình từng stub

Ví dụ checkout gọi cả pricing và inventory:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example:pricing-service:2.4.0:stubs:0",
        "com.example:inventory-service:1.8.1:stubs:0"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutMultiProviderTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @StubRunnerPort("inventory-service")
    int inventoryPort;
}
```

Nếu dùng port động, mỗi stub cần được nhận diện riêng. Test configuration tạo hai base URLs khác nhau. Không trỏ cả hai client tới một port rồi kỳ vọng Stub Runner phân biệt provider theo artifact coordinates; routing phụ thuộc HTTP request và mappings được nạp vào server tương ứng.

### 9.1. Tránh một test suite tải mọi stub

Chỉ khai báo stubs mà suite thực sự cần. Tải quá nhiều artifacts làm test context chậm, tăng khả năng version conflict và khiến lỗi khó khoanh vùng. Nếu hai nhóm test cần provider sets khác nhau, có thể dùng test classes/configuration riêng để giới hạn scope.## 10. Tìm stub bằng classpath, local hoặc remote repository

Ba mode giải quyết ba cách phân phối artifact khác nhau. Chọn theo lifecycle:

```mermaid
flowchart TD
    A[Consumer test starts] --> B{Stub source mode}
    B -->|CLASSPATH| C[Resolve mappings on test classpath]
    B -->|LOCAL| D[Resolve from local artifact repository]
    B -->|REMOTE| E[Resolve from configured remote repository]
    C --> F[Load stub mappings]
    D --> F
    E --> F
    F --> G[Start stub server]
    G --> H[Expose port to test]
```

### 10.1. CLASSPATH

Phù hợp khi stubs đã được đưa vào test classpath hoặc đóng gói trong resources theo cấu hình hỗ trợ. Cách này tiện cho test module tự chứa, nhưng cần hiểu artifact nào cung cấp mappings và tránh trộn nhiều versions cùng artifact.

### 10.2. LOCAL

Phù hợp khi đang phát triển provider và consumer trong cùng workspace, hoặc provider build đã cài stub artifact vào local repository. Nếu build module provider và consumer liên tiếp, bảo đảm stub artifact đã được generate/package/install đúng phase trước khi consumer resolve.

### 10.3. REMOTE

Phù hợp CI hoặc team dùng artifact repository chung. Pin version, cấu hình credentials ngoài source và xác minh artifact checksum. Nếu repository không truy cập được, lỗi tải stub không được diễn giải thành provider contract mismatch.

## 11. Kết nối Maven multi-module hoặc Gradle build

Với Maven reactor, có thể build provider trước để generate/package/install stubs, sau đó consumer test resolve artifact theo coordinates. Cần xác định lifecycle goal nào tạo stub và khi nào classifier artifact sẵn sàng; không giả định chỉ chạy `mvn test` là đã có stub JAR.

Ví dụ định hướng:

```bash
# Provider: generate/package/install stub artifact theo plugin lifecycle đã cấu hình
mvn -pl pricing-service -am install

# Consumer: chạy test suite sử dụng stub đã pin
mvn -pl checkout-service test
```

Đây là lệnh minh họa; project có thể cần `verify`, profile hoặc plugin goal cụ thể. Không đưa dependency compile vào provider executable JAR chỉ để ép reactor order.

Với Gradle, producer cần task/package stub artifact phù hợp, consumer cần dependency vào stub artifact và Test task có Stub Runner. Tên task cụ thể phụ thuộc plugin/version. Cả hai build tool đều cần bảo đảm artifact coordinates và classifier khớp nhau.

## 12. Pin version và kiểm soát provenance

Một test report có giá trị khi biết stub nào đã được dùng:

```text
Consumer: checkout-service
Consumer build: C-109
Provider stub: com.example:pricing-service:2.4.0:stubs
Stub source revision: commit chứa contract DSL
Stub checksum: SHA-256 của artifact
Stub Runner mode: LOCAL hoặc REMOTE
Test suite: checkout-pricing-contract
Result: PASS
```

Không chỉ lưu `2.4.0` nếu artifact repository cho phép ghi đè release artifact. Nên dùng immutable release versions và checksum. Với SNAPSHOT local, ghi rõ commit/build để tránh hiểu nhầm kết quả giữa hai lần build.

### 12.1. Stub version không phải provider deployment version

Stub artifact thường được phát hành cùng provider version hoặc version policy liên quan, nhưng điều đó không tự chứng minh provider version đó đang deployed. Consumer test với stub P-204 không chứng minh production provider là P-204. Nếu release cần xác minh cặp deployed versions, dùng Pact Broker deployment-aware gate hoặc registry/pipeline metadata tương đương.

## 13. Cấu hình test profile và tránh ảnh hưởng production

Đưa base URL của stub vào test context/profile. Ví dụ:

```yaml
pricing:
  base-url: http://localhost
```

Giá trị host/port cuối cùng phải được nối với port Stub Runner đã cấp. Không commit một port test cố định vào production application configuration. Không kích hoạt Stub Runner trong production profile hoặc runtime packaging.

Các credentials repository và tokens không nên đặt trong annotation/source. Remote repository auth cần lấy từ Maven settings, Gradle credentials hoặc secret store. Không in secrets vào log.

## 14. Stub Runner lifecycle và Spring context

Annotation được gắn vào test class, nên stub servers được quản lý cùng lifecycle của Spring test context. Nếu nhiều test classes dùng cùng cấu hình context, Spring Test Context cache có thể tái sử dụng context tùy cấu hình. Đừng giả định server luôn restart cho từng method.

Điều cần lưu ý:

- Không tự đóng port do Stub Runner quản lý trong từng test method.
- Không đổi mapping files sau khi server đã nạp nếu không có cơ chế reload được hỗ trợ.
- Không chia sẻ mutable state giữa tests nếu cùng stub server/context.
- Nếu test suite cần mapping/configuration khác nhau, tách context hoặc cấu hình riêng.
- Kiểm tra logs khi context startup fail trước khi test method được chạy.

### 14.1. Port cố định và port động

Port cố định dễ debug và có thể phù hợp CI worker cô lập. Nhưng local developer chạy nhiều module song song có thể gặp bind exception. Port động giảm collision; test phải lấy port được gán thay vì hardcode.

Không cấu hình port 0 hoặc port range nếu SCC version/plugin đang dùng không hỗ trợ theo đúng cách bạn dự định. Xác nhận semantics của release hiện tại và test startup thực tế trong project sau khi thay đổi.

## 15. Kiểm tra stub mappings và matching behavior

Stub server chỉ trả response khi request match mapping. Các điều kiện thường gồm:

- HTTP method.
- URL path.
- Query parameters.
- Request headers.
- Request body và JSON path matchers.
- Priority/order nếu nhiều mappings cùng match.

Ví dụ consumer gửi `quantity` dạng string thay vì number, hoặc dùng sai header content type, mapping có thể không match. Đừng sửa stub để chấp nhận mọi request chỉ nhằm làm test xanh; xác định request contract mong đợi và sửa client hoặc contract source đúng thỏa thuận.

### 15.1. Matcher của stub không phải toàn bộ provider semantics

Stub mappings mô phỏng interaction, không chạy business logic provider. Một response `amount=250000` có thể được trả dù database thật không có SKU. Provider generated tests là bằng chứng khác, cần chạy riêng ở provider pipeline.

### 15.2. Nhiều mapping cùng path

Nếu cùng path/method có nhiều scenarios, mapping có thể dùng request body/header để phân biệt. Test phải gửi đủ điều kiện lựa chọn. Tránh tạo các mappings mơ hồ mà thứ tự ưu tiên quyết định response ngoài ý muốn.

## 16. Kiểm thử request body, headers và query

Một client contract test tốt kiểm tra adapter tạo request đúng. Nếu dùng `RestClient`, có thể cấu hình request headers, JSON body và query parameters theo production code. Ví dụ khái niệm:

```java
public Quote createQuote(CreateQuoteRequest request) {
    return restClient.post()
        .uri("/v1/quotes")
        .contentType(MediaType.APPLICATION_JSON)
        .body(request)
        .retrieve()
        .body(Quote.class);
}
```

Nếu contract yêu cầu header tenant/correlation ID, test nên xác nhận mapping được match khi client gửi header đúng. Nếu query param có thể lặp, encode Unicode hoặc chứa ký tự đặc biệt, test cần các cases phù hợp. Không chỉ gọi stub bằng một raw HTTP request tự viết trong test nếu mục tiêu là xác minh production client adapter.

## 17. Chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy stub artifact | Sai group/artifact/version/classifier hoặc artifact chưa publish | Kiểm tra coordinates và repository |
| LOCAL không resolve | Chưa install stub vào local repository | Chạy đúng producer lifecycle/package/install |
| REMOTE download fail | Repository URL/auth/network | Kiểm tra repository root và secret configuration |
| Port bind exception | Port cố định đang được dùng | Dùng port khác hoặc dynamic port được hỗ trợ |
| `@StubRunnerPort` không nhận port | Identifier không khớp artifact hoặc stub chưa khởi động | Kiểm tra artifactId/runner startup log |
| Request nhận 404 | Method/path/query/header/body không match mapping | So sánh request thật với mapping |
| Test gọi nhầm provider thật | Base URL chưa được override | Kiểm tra client configuration và test profile |
| Test pass nhưng adapter chưa được gọi | Test dùng raw client riêng hoặc mock adapter | Gọi production adapter với endpoint stub |
| Spring context fail | Dependency/version mismatch hoặc stub resolution fail | Đọc lỗi startup và kiểm tra SCC version alignment |
| CI pass local fail | Local artifact khác remote artifact, version động hoặc port collision | Pin immutable artifact, checksum và port strategy |
| Stub response đúng nhưng provider production sai | Stub không chạy provider implementation | Chạy provider generated verification riêng |

### 17.1. Phân biệt lỗi resolve với mismatch

Không tìm thấy artifact là lỗi dependency/repository. Artifact được resolve nhưng request không match là lỗi interaction/client/mapping. Stub trả đúng nhưng provider thật trả sai là vấn đề provider verification. Ba loại này cần hướng xử lý khác nhau; không gộp thành “contract test fail” mà thiếu nguyên nhân.

## 18. Một test class hoàn chỉnh hơn

Ví dụ minh họa ghép annotation, port injection và client adapter:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingContractTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @Test
    void mapsPricingResponseThroughClientAdapter() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + pricingPort)
            .build();

        // Trong ứng dụng thực, tạo hoặc inject cùng PricingHttpClient
        // được dùng production với base URL test đã override.
        PricingHttpClient client = new PricingHttpClient(restClient);

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualByComparingTo("250000");
        assertThat(quote.currency()).isEqualTo("VND");
    }
}
```

Để biến skeleton thành test project chạy được, cần thêm dependencies của JUnit, AssertJ, Spring Boot test và Stub Runner; DTO/client class thực tế; contract/stub artifact có mapping đúng request; cấu hình serializer/HTTP client; version/repository; và assertions cho error cases. Không copy nguyên class mẫu mà không điều chỉnh package, constructor và dependencies.

## 19. So sánh Stub Runner với Pact mock server

| Khía cạnh | SCC Stub Runner | Pact consumer mock server |
|---|---|---|
| Nguồn interaction | Stub mappings sinh từ SCC contracts | Pact interactions do consumer test định nghĩa |
| Cách khởi động | Resolve stub artifact rồi chạy stub server | Pact test framework khởi động mock server |
| Version | Maven artifact coordinates/classifier | Pact content và consumer application version |
| Dùng trong Spring test | `@AutoConfigureStubRunner` | Pact JVM consumer test annotations/extensions |
| Provider evidence | SCC generated provider tests chạy riêng | Provider verifier chạy riêng |
| Registry | Artifact repository | Pact Broker khi được dùng |
| Deployment matrix | Cần registry/gate bổ sung nếu muốn | Broker có deployment/release records và compatibility query |

Không dùng Stub Runner như thể nó là Pact Broker. Stub Runner giúp consumer test với SCC stub artifacts; Pact Broker quản lý pact contents, verification results và quan hệ version/environment theo workflow Pact.

## 20. Đưa Stub Runner vào CI/CD

Một consumer CI job có thể:

1. Resolve immutable stub version.
2. Khởi động Spring test context với `@AutoConfigureStubRunner`.
3. Chạy consumer HTTP client tests.
4. Thu test reports và stub artifact coordinates/checksum.
5. Chặn merge/release nếu interaction tests fail.

Provider CI job riêng phải chạy generated provider tests với implementation thật và publish stubs sau gate phù hợp. Consumer PASS với stub không thay provider verification.

Ví dụ lệnh Maven minh họa:

```bash
mvn -B -ntp -pl checkout-service test
```

Lệnh chỉ chạy đúng suite nếu Surefire/test profile đã được cấu hình và dependency artifact resolve được. Với remote stubs, CI phải có credentials; với local stubs, job phải đảm bảo artifact đã được tạo/cài trong cùng workspace hoặc cache hợp lệ.

### 20.1. Giữ artifact bất biến

Không dùng version mutable cho release gate. Lưu consumer build/version và Git commit; stub groupId/artifactId/version/classifier; checksum; Stub Runner mode/repository; test report và số tests chạy; provider contract revision tạo stub. Thông tin này giúp truy vết chính xác consumer build đã test với stub nào.

## 21. Bài tập thực hành: checkout dùng pricing stub

Một nhóm có `checkout-service` và `pricing-service`. Provider đã publish stub artifact version `2.4.0`. Checkout có `PricingHttpClient` nhận base URL qua configuration properties.

### 21.1. Yêu cầu

1. Thêm Stub Runner dependency vào test scope.
2. Dùng `@AutoConfigureStubRunner` để resolve `com.example:pricing-service:2.4.0:stubs`.
3. Chọn LOCAL cho local development, REMOTE cho CI nếu repository được cấu hình.
4. Lấy port bằng `@StubRunnerPort` hoặc cơ chế được version SCC hỗ trợ.
5. Override `pricing.base-url` trong test context.
6. Gọi production `PricingHttpClient`.
7. Assert status/body mapping qua interaction phù hợp.
8. Thêm test 404 và 409.
9. Pin version, ghi artifact checksum.
10. Xác nhận test không gọi provider thật hoặc dùng Mockito thay client adapter.

### 21.2. Ma trận kết quả mong đợi

| Scenario | Request | Stub response | Consumer expectation |
|---|---|---|---|
| Quote created | SKU-42, quantity 2 | 201, amount 250000 VND | Quote được deserialize |
| SKU missing | SKU-404 | 404, SKU_NOT_FOUND | Client chuyển lỗi đúng |
| SKU inactive | SKU-ARCHIVED | 409, SKU_INACTIVE | Checkout không retry như lỗi tạm thời |
| Invalid quantity | quantity 0 | 400, INVALID_QUANTITY | Validation/error mapping đúng |

Stub response phải xuất phát từ contract/stub artifact tương ứng. Nếu test viết mapping riêng ngoài contract, nhận diện đó là test double khác và không coi nó là bằng chứng SCC contract.

## 22. Checklist trước khi dùng @AutoConfigureStubRunner

- [ ] Đã thêm Stub Runner dependency trong test scope.
- [ ] Dependency version tương thích Spring Boot/Spring Cloud Contract.
- [ ] Provider đã sinh và publish stub artifact.
- [ ] GroupId, artifactId, version và classifier khớp artifact thực.
- [ ] Port không xung đột hoặc được cấp động theo SCC version.
- [ ] `@StubRunnerPort` tham chiếu đúng artifactId/identifier.
- [ ] `stubsMode` phù hợp nguồn CLASSPATH, LOCAL hoặc REMOTE.
- [ ] Remote repository root và credentials được cấu hình an toàn.
- [ ] Release tests dùng immutable stub version, không dùng latest/mutable snapshot.
- [ ] Spring client base URL được override để trỏ tới stub server.
- [ ] Test gọi production client adapter, không mock adapter cần kiểm tra.
- [ ] Request method/path/query/headers/body match contract mapping.
- [ ] Response status/body/header và error mapping được assert đúng.
- [ ] Nhiều provider có coordinates và ports riêng.
- [ ] Test context/lifecycle không đóng stub server quá sớm hoặc chia sẻ state sai.
- [ ] Không dùng Stub Runner để kết luận provider implementation đã PASS.
- [ ] Provider generated tests được chạy ở pipeline provider.
- [ ] CI lưu consumer version, stub coordinates, checksum và test report.
- [ ] Lỗi artifact resolution được phân biệt với request mismatch.
- [ ] Stub Runner chỉ hoạt động trong test context, không đi vào production runtime.

**Kết luận:** `@AutoConfigureStubRunner` giúp Spring test context tự resolve stub artifacts, nạp mappings và khởi chạy stub servers để consumer kiểm tra HTTP client qua ranh giới giao tiếp. Cấu hình đúng bắt đầu từ coordinates và classifier chính xác, chọn đúng nguồn CLASSPATH/LOCAL/REMOTE, lấy port đáng tin cậy và trỏ production adapter tới endpoint stub. Khi version được pin và test reports lưu provenance, kết quả consumer-side trở nên tái lập. Tuy nhiên, Stub Runner chỉ mô phỏng provider theo mappings; provider implementation vẫn phải được xác minh riêng bằng generated provider tests của SCC hoặc Pact provider verification.
