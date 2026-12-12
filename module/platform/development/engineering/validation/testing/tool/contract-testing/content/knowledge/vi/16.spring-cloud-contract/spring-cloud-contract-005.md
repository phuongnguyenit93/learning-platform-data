# Cấu hình Spring Cloud Contract Gradle plugin

Trong một dự án Spring Boot, viết contract DSL mới chỉ là một nửa công việc. Nhóm còn cần chuyển các contract đó thành **provider verification tests**, chạy chúng trong đúng Spring test context, tạo **stub artifact** cho consumer và đưa các artifact vào quy trình build/release. Spring Cloud Contract (SCC) Gradle plugin kết nối những bước này với Gradle để nhóm có thể quản lý hợp đồng như một phần của vòng đời build.

Bài thuộc chương **Spring Cloud Contract** trong module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là cấu hình plugin ở phía provider: khai báo plugin và dependency, đặt thư mục contract, chọn JUnit/test mode, cấu hình base test class, sinh test, tạo stub JAR và tích hợp publication. Phần cuối giải thích cách consumer sử dụng stub và những điểm cần kiểm soát trong CI/CD.

Mục tiêu là hiểu rõ **plugin đọc contract nào, sinh test ở đâu, test chạy trên Spring application context nào và stub artifact được publish dưới tọa độ nào**. Khi những mối nối này đúng, thay đổi API có thể được kiểm tra trước khi provider phát hành và consumer có thể chạy test với stub cùng contract.

## 1. Spring Cloud Contract Gradle plugin làm gì?

Spring Cloud Contract hỗ trợ mô tả contract bằng DSL (Groovy hoặc YAML tùy cấu hình/phiên bản), sau đó dùng contract đó để tạo các artifact phục vụ kiểm thử tích hợp.

Ở phía **provider**, Gradle plugin thường điều phối các bước:

1. Đọc contract definitions từ thư mục nguồn.
2. Chuyển contract thành các provider verification tests.
3. Đưa source test được sinh vào Gradle test source set.
4. Chạy tests với Spring Test/MockMvc/WebTestClient hoặc chế độ phù hợp.
5. Tạo stub mappings và đóng gói chúng thành stub JAR.
6. Đưa stub artifact vào publication để consumer hoặc Stub Runner có thể tải.

```mermaid
flowchart TD
    A["Contract DSL trong src/test/resources/contracts"] --> B["Spring Cloud Contract Gradle plugin"]
    B --> C["generateContractTests"]
    C --> D["Generated provider tests"]
    D --> E["JUnit + Spring test context"]
    E --> F["Provider verification PASS/FAIL"]
    B --> G["verifierStubsJar"]
    G --> H["Stub mappings trong stubs JAR"]
    H --> I["Maven/Ivy artifact repository"]
    I --> J["Consumer test dùng Stub Runner"]
```

| Thành phần | Trách nhiệm |
|---|---|
| Contract DSL | Khai báo request/response hoặc message interaction |
| Gradle plugin | Đọc contract, cấu hình generator và tạo tasks |
| Generated tests | Kiểm tra provider implementation đáp ứng contract |
| Base test class | Cung cấp Spring context, target và fixture cho generated tests |
| Stub JAR | Chứa mappings để consumer test gọi service giả lập |
| Artifact repository | Phân phối stub theo group/artifact/version |
| Stub Runner | Tải và chạy stub trong consumer test |

Plugin **không tự viết business logic**, không tự tạo dữ liệu production và không tự bảo đảm database/Kafka test environment đã sẵn sàng. Những việc đó thuộc test base class, fixture, Spring configuration và CI infrastructure.

## 2. Phân biệt vai trò provider và consumer

Một ứng dụng có thể là provider của API này và consumer của API khác. Trong SCC, hai vai trò có cách sử dụng plugin khác nhau.

| Vai trò | Công việc chính | Artifact/test liên quan |
|---|---|---|
| **Provider** | Sở hữu contract, xác minh implementation và cung cấp stubs | Contract DSL, generated provider tests, stub JAR |
| **Consumer** | Dùng stub để kiểm tra client/business flow | Stub Runner, stub dependency, consumer tests |

Ví dụ `catalog-api` cung cấp `GET /products/{sku}`. Nhóm catalog sở hữu contract và dùng Gradle plugin để sinh provider tests. Nhóm `checkout-service` sử dụng stub do catalog publish để kiểm tra client.

Một quy trình phổ biến:

- Catalog thêm hoặc sửa contract.
- Gradle plugin sinh provider tests.
- Catalog chạy tests với Spring Boot context và xác minh endpoint.
- Build tạo stub JAR và publish lên artifact repository.
- Checkout khai báo stub dependency và chạy consumer tests qua Stub Runner.

**Không nhầm SCC stub JAR với Pact JSON/Pact Broker.** SCC thường phân phối stub qua artifact repository theo Maven coordinates; Pact Broker lưu consumer Pact và provider verification records theo participant/version. Hai mô hình có thể bổ sung nhau, nhưng artifact của chúng không tự thay thế nhau.

## 3. Thêm plugin vào Gradle build

Với Gradle project dùng Groovy DSL, khai báo plugin trong `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<spring-cloud-contract-version>'
}
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Cần chọn Spring Boot, Spring Cloud Contract, Java và Gradle versions tương thích theo release train mà dự án sử dụng. Không sao chép một tổ hợp version từ dự án khác mà không kiểm tra baseline của ứng dụng.

Với Gradle Kotlin DSL, hình thức tương đương:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<spring-boot-version>"
    id("io.spring.dependency-management") version "<dependency-management-version>"
    id("org.springframework.cloud.contract") version "<spring-cloud-contract-version>"
}
```

Plugin id `org.springframework.cloud.contract` là điểm nhận diện chính của Gradle plugin. Plugin version được khai báo trong build plugin block; các dependency runtime/test của Spring Cloud Contract cần được quản lý nhất quán với cùng dòng phiên bản.

### 3.1. Quản lý dependency qua Spring Cloud BOM

Một ví dụ Groovy DSL:

```groovy
ext {
    set('springCloudVersion', '<compatible-spring-cloud-release-train>')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}
```

BOM giúp quản lý phiên bản các thư viện Spring Cloud theo release train. Tuy nhiên, **Gradle plugin version và dependency BOM version là hai cấu hình có liên quan nhưng không phải cùng một trường**. Cần đối chiếu hướng dẫn phiên bản SCC đã chọn để tránh plugin sinh test dựa trên API khác với dependency verifier đang chạy.

### 3.2. Những dependency nào cần có?

| Dependency | Khi nào cần |
|---|---|
| `spring-boot-starter-test` | JUnit/Spring Test và các tiện ích test của Boot |
| `spring-cloud-starter-contract-verifier` | Provider verification support do SCC cung cấp |
| `spring-boot-starter-web` | Provider dùng Spring MVC/Servlet |
| `spring-boot-starter-webflux` | Provider dùng reactive WebFlux |
| `spring-cloud-starter-contract-stub-runner` | Consumer test cần chạy/download stubs bằng Stub Runner |
| Database/Testcontainers dependencies | Contract test cần persistence hoặc service phụ thuộc |
| Messaging test dependencies | Contract mô tả message và test cần adapter tương ứng |

Không thêm Stub Runner vào provider chỉ vì provider dùng SCC plugin; Stub Runner thường quan trọng ở **consumer test**. Cũng không thêm tất cả dependency MVC và WebFlux nếu ứng dụng chỉ sử dụng một web stack.

## 4. Cấu hình khối contracts

Plugin cung cấp khối cấu hình `contracts` trong Gradle build. Một cấu hình minh họa:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `testFramework` | Framework test được sinh ra | Ví dụ `JUNIT5`; chọn theo test stack |
| `testMode` | Cách generated tests gọi ứng dụng | Ví dụ `MOCKMVC` hoặc `WEBTESTCLIENT` |
| `baseClassForTests` | Fully qualified class name của base class | Base class phải tồn tại và nằm trong test source set |
| `contractsDslDir` | Thư mục chứa contract definitions | Cần khớp vị trí file thực tế |
| `generatedTestSourcesDir` | Thư mục source tests được sinh, nếu cần tùy chỉnh | Giữ trong build output |
| `packageWithBaseClasses` | Package chứa base classes khi dùng mapping | Giúp plugin ánh xạ theo contract package |
| `baseClassMappings` | Quy tắc ánh xạ nhóm contract tới base class khác nhau | Hữu ích khi nhiều API/message group cần setup riêng |

Tên property, giá trị enum và DSL chi tiết có thể khác giữa các major version SCC. Hãy dùng reference documentation của đúng plugin version đã ghim. Đặc biệt, không giả định mọi property trong ví dụ đều được hỗ trợ ở mọi bản; giữ cấu hình tối thiểu trước, sau đó bổ sung mapping khi có nhu cầu thực.

### 4.1. Chọn test framework

`testFramework = 'JUNIT5'` phù hợp với dự án dùng JUnit Jupiter. Khi chọn JUnit 5:

- Gradle test task cần dùng JUnit Platform.
- Base class và extension/assertion phải tương thích Jupiter.
- Không trộn generated JUnit 4 runner với JUnit 5 annotations trong cùng source set.
- Surefire/Gradle Test phải thực sự discover các generated tests.

Ví dụ:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Nếu dự án còn dùng JUnit 4 cho một số suite cũ, có thể cần tách task/source set hoặc có kế hoạch chuyển đổi. Điều quan trọng là test được sinh bởi SCC phải chạy trong đúng engine.

### 4.2. Chọn test mode theo web stack

Các chế độ thường gặp trong SCC:

| Test mode | Mô hình | Khi phù hợp |
|---|---|---|
| `MOCKMVC` | Spring MVC MockMvc | Provider dùng Spring MVC và muốn test qua MockMvc |
| `WEBTESTCLIENT` | Spring WebFlux/WebTestClient | Provider reactive hoặc test setup dùng WebTestClient |
| `EXPLICIT` | Test base class tự điều khiển cách gọi/assert | Dự án có cách test đặc biệt cần kiểm soát rõ |

Tên và hỗ trợ từng mode phải kiểm tra với phiên bản plugin. Không chọn `MOCKMVC` cho một ứng dụng WebFlux chỉ vì tutorial dùng nó; cũng không chọn `WEBTESTCLIENT` nếu test context không cung cấp WebTestClient đúng cách.

## 5. Đặt contract DSL trong source tree

Một cấu trúc provider project thường gặp:

```text
catalog-api/
├── build.gradle
└── src/
    └── test/
        ├── java/
        │   └── com/example/catalog/contract/
        │       └── BaseContractTest.java
        └── resources/
            └── contracts/
                └── products/
                    └── shouldReturnProduct.groovy
```

`contractsDslDir` trỏ tới `src/test/resources/contracts`. Mỗi file contract mô tả một hoặc nhiều tương tác theo cú pháp SCC hỗ trợ. Folder có thể được dùng để nhóm domain hoặc để áp dụng base class mapping.

Ví dụ Groovy contract đơn giản:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "should return a product by sku"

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
            sku: "sku-42",
            price: [
                amount: 89.90,
                currency: "VND"
            ]
        )
    }
}
```

Đây là ví dụ mô tả một HTTP interaction có response JSON. Khi contract được xử lý, plugin tạo provider test để gọi endpoint tương ứng và kiểm tra status, headers, body theo DSL.

### 5.1. Contract là expectation, không phải implementation

Contract không nên gọi trực tiếp repository hoặc phụ thuộc vào cấu trúc class nội bộ. Nó mô tả giao diện quan sát được từ bên ngoài:

- Method và path.
- Query parameters hoặc request headers/body.
- Response status, headers và body.
- Matcher cho dữ liệu động.
- Provider state để chuẩn bị dữ liệu test.

Nếu controller đổi từ một service class sang một service class khác nhưng HTTP behavior không đổi, contract thường không cần thay đổi. Nếu field response đổi tên hoặc JSON type đổi, contract cần thể hiện thay đổi vì consumer có thể bị ảnh hưởng.

### 5.2. Matchers cho dữ liệu biến thiên

Một response có ID được sinh động có thể dùng matcher thay vì khóa equality. Ví dụ minh họa Groovy DSL:

```groovy
Contract.make {
    request {
        method GET()
        urlPath("/products/sku-42")
    }

    response {
        status OK()
        body(
            sku: $(consumer(regex('[A-Z0-9-]+')), producer('SKU-42')),
            price: [
                amount: 89.90,
                currency: 'VND'
            ]
        )
    }
}
```

Cú pháp consumer/producer và matcher cần đối chiếu đúng DSL version. Ý nghĩa là test consumer có thể nhận một giá trị thỏa matcher, trong khi provider test dùng giá trị mẫu/giá trị sinh theo contract. Không dùng regex quá rộng để chấp nhận giá trị sai định dạng; không khóa UUID/timestamp ngẫu nhiên bằng equality nếu consumer không phụ thuộc giá trị cụ thể.

## 6. Viết base test class cho Spring MVC

Với `testMode = 'MOCKMVC'`, generated tests cần một base class cung cấp Spring MVC test infrastructure và provider state setup.

Ví dụ:

```java
package com.example.catalog.contract;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void prepareTestData() {
        // Seed fixture vào database test cô lập.
        // Không truy cập database production.
    }
}
```

Generated test class có thể kế thừa base class theo cấu hình `baseClassForTests`. Annotation và injection phải phù hợp với Spring Boot/Test version của dự án. Với các generated tests cần dùng MockMvc target, base class phải được cấu hình để endpoint/controller và security/filters cần kiểm tra thực sự được tải.

### 6.1. Vì sao base class quan trọng?

Base class là nơi cung cấp các dependency mà contract test cần nhưng contract DSL không nên biết:

- Spring application context.
- MockMvc/WebTestClient.
- Database test hoặc repository fixture.
- Provider state data.
- Clock/UUID generator được cố định khi cần.
- Stub cho service ngoài phạm vi contract.
- Authentication principal hoặc test security context nếu contract yêu cầu.

Nếu base class chỉ mock toàn bộ service/repository, test có thể chỉ xác minh controller slice mà không bảo vệ logic cần thiết. Ngược lại, dùng full database và nhiều external services có thể khiến contract suite chậm và flaky. Phạm vi mock/real dependency cần phản ánh mục tiêu của provider verification.

### 6.2. Provider state và fixture

Một contract có thể yêu cầu `given("product sku-42 exists")`. Base class hoặc generated test setup cần chuẩn bị trạng thái đó. Cơ chế state callback/fixture cụ thể tùy SCC version và cách tổ chức base test. Điều quan trọng:

1. Fixture xác định và lặp lại được.
2. Mỗi contract có thể chạy độc lập.
3. Dữ liệu được cô lập khỏi môi trường thật.
4. Cleanup không làm ảnh hưởng tests song song.
5. Trạng thái chuẩn bị phải thực sự được endpoint sử dụng.

Không viết contract test dựa trên dữ liệu ngẫu nhiên có sẵn ở developer laptop; CI sạch có thể trả 404 và thất bại.

## 7. Cấu hình cho Spring WebFlux

Nếu provider dùng WebFlux, chọn test mode và base class tương ứng. Một base class minh họa:

```java
package com.example.catalog.contract;

import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@AutoConfigureWebTestClient
public abstract class BaseReactiveContractTest {

    @Autowired
    protected WebTestClient webTestClient;
}
```

Trong Gradle:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'WEBTESTCLIENT'
    baseClassForTests = 'com.example.catalog.contract.BaseReactiveContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Ví dụ chỉ phù hợp khi phiên bản SCC hỗ trợ mode tương ứng và Spring test context cấu hình WebTestClient như mong muốn. Nếu provider cần kiểm chứng qua HTTP server thật thay vì bind vào context, cân nhắc cách integration được phiên bản SCC hỗ trợ và bổ sung integration tests riêng. Đừng mặc định WebTestClient trong mock context chứng minh mọi behavior của network/runtime production.

## 8. Chạy các task Gradle do plugin cung cấp

Plugin tạo các task phục vụ sinh tests và stub artifacts. Những task thường gặp trong workflow SCC gồm:

| Task | Mục đích |
|---|---|
| `generateContractTests` | Sinh provider verification tests từ contract DSL |
| `verifierStubsJar` | Đóng gói stub mappings thành JAR |
| `test` | Chạy generated tests cùng các tests thuộc source set được cấu hình |
| `build` | Chạy build lifecycle, thường bao gồm tests theo Gradle task graph |
| `publishToMavenLocal` | Publish publications đã cấu hình tới Maven Local |
| `publish` | Publish publications theo cấu hình repository/publishing |

Task availability và dependency graph có thể thay đổi theo plugin version và build setup. Kiểm tra task thực tế của dự án trước khi đưa vào CI; không giả định `build` luôn tạo stub JAR hoặc publish artifact nếu task graph chưa nối đúng.

Ví dụ trình tự thao tác ở developer workstation:

```bash
./gradlew generateContractTests
./gradlew test
./gradlew verifierStubsJar
```

Khi xác nhận cấu hình đã ổn, có thể tổ chức thành một invocation phù hợp với build:

```bash
./gradlew clean test verifierStubsJar
```

Đây là ví dụ lệnh cho người đọc áp dụng, không phải lệnh được chạy trong quá trình soạn bài. Nếu project có task riêng `contractTest`, phải bảo đảm generated source được gắn với task đó và test result được CI thu thập.

### 8.1. Quan sát output thay vì đoán

Sau khi chạy generation, cần biết:

- Generated test source được đặt trong thư mục nào.
- Package/class name của generated tests.
- Base class nào được kế thừa.
- Contract nào tạo ra test nào.
- Stub mappings được tạo ở đâu.
- `verifierStubsJar` chứa những mapping nào.
- Build có thực sự chạy generated tests hay chỉ compile các test source.

Generated source là **build output**, không nên sửa trực tiếp để khắc phục lỗi. Sửa contract DSL hoặc base class rồi sinh lại. Nếu commit generated source theo policy riêng, vẫn phải giữ DSL/base class là nguồn có thể tái tạo.

## 9. Tạo và phát hành stub JAR

Consumer thường cần stub để test client mà không khởi động provider thật. SCC plugin có thể tạo stub artifact từ contract definitions, thường qua task `verifierStubsJar`.

Một stub JAR chứa mappings mô tả request/response (hoặc nội dung messaging theo integration hỗ trợ). Consumer test dùng Stub Runner để tải artifact và khởi chạy stub server.

Luồng:

```mermaid
sequenceDiagram
    participant P as Provider Gradle build
    participant R as Artifact repository
    participant C as Consumer Gradle test
    participant S as Stub Runner

    P->>P: Contract DSL -> generated tests
    P->>P: Verify provider
    P->>P: verifierStubsJar
    P->>R: Publish stubs artifact
    C->>S: Request stub coordinates
    S->>R: Download stub JAR
    R-->>S: Stub mappings
    S-->>C: Local stub endpoint
    C->>S: HTTP request
    S-->>C: Contract response
```

Đây là **stub workflow**, không phải provider verification. Provider verification kiểm tra ứng dụng thật; consumer test với stub kiểm tra client và logic consumer. Cả hai cùng dùng contract làm nền nhưng trả lời câu hỏi khác nhau.

### 9.1. Artifact coordinates

Một stub artifact thường được định danh bởi Maven coordinates:

```text
groupId    = com.example
artifactId = catalog-api
version    = 1.4.0
classifier = stubs
```

Tọa độ thực tế phụ thuộc Gradle publication và convention của tổ chức. Version stub phải gắn với version contract/provider release tương ứng; không dùng `latest` hoặc ghi đè artifact version đã phát hành với nội dung khác.

### 9.2. Cấu hình publication

Dự án cần cấu hình artifact repository (Nexus, Artifactory hoặc Maven-compatible repository) và publication để đưa stub JAR được tạo vào đúng coordinates. SCC plugin/task tạo stub artifact; Gradle `maven-publish` hoặc cơ chế publication mà dự án sử dụng quyết định cách artifact được gửi tới repository.

Không giả định việc chạy `verifierStubsJar` đồng nghĩa đã upload stub lên repository. Đó là hai bước riêng:

1. **Generate/package:** tạo JAR ở local build.
2. **Publish:** upload JAR cùng POM/metadata theo repository policy.

Trước khi viết publication cụ thể, cần kiểm tra artifact classifier/task output mà phiên bản plugin thực tế tạo ra; không gắn nhầm main application JAR thay cho stub JAR.

### 9.3. Không publish stub từ test thất bại

Nếu generated provider tests fail, stub artifact có thể vẫn được tạo về mặt kỹ thuật tùy task graph. Release policy nên buộc **provider verification PASS trước publication**. Không publish stub mới như một contract đã được provider đáp ứng nếu test chưa chạy hoặc chưa đạt.

## 10. Consumer sử dụng stub bằng Stub Runner

Consumer project thường thêm dependency:

```groovy
dependencies {
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-stub-runner'
}
```

Consumer test có thể dùng annotation để khởi chạy stub:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-api:+:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutCatalogClientTest {

    @Test
    void readsProductFromCatalogStub() {
        // Gọi CatalogClient tới stub server được Stub Runner khởi chạy.
    }
}
```

Đoạn minh họa giả định stub coordinates và port phù hợp cấu hình project. `+` trong version selector có thể chọn version theo quy tắc Stub Runner hỗ trợ; ở CI release nên pin version cụ thể hoặc dùng chiến lược version có kiểm soát để tránh kết quả không tái lập nếu repository có version mới.

Các chế độ stub source thường được chọn theo môi trường:

- **LOCAL:** dùng artifact có sẵn trong local Maven repository/cache.
- **REMOTE:** tải từ artifact repository đã cấu hình.
- **CLASSPATH:** đọc stub mappings có sẵn trong classpath (nếu phù hợp cách đóng gói).

Tên enum/option và cấu hình credentials cần kiểm tra theo SCC version. Không để test production gọi provider thật ngoài ý muốn chỉ vì Stub Runner không tải được artifact.

## 11. Tách contract generation khỏi application build

Một repository provider có thể có nhiều contract groups hoặc test suites. Cấu hình plugin nên hỗ trợ:

- **Contract DSL directory** rõ ràng và có version control.
- **Generated source output** nằm trong build directory.
- **Base class** theo loại API hoặc nhóm contract.
- **Provider state** và test fixtures cô lập.
- **Stub artifact** có coordinates nhất quán.
- **Publication** chỉ chạy sau verification đạt.
- **Test reports** được CI lưu giữ.

Một cấu trúc dự án có thể:

```text
src/test/resources/contracts/
  catalog/
    getProduct.groovy
    getAvailability.groovy
  pricing/
    calculatePrice.groovy

src/test/java/
  com/example/catalog/contract/
    CatalogBaseContractTest.java
  com/example/pricing/contract/
    PricingBaseContractTest.java

build/
  generated-test-sources/contracts/
  stubs/
  libs/
```

Nếu contract groups cần setup khác nhau, dùng base class mapping theo khả năng của plugin. Ví dụ các contract trong thư mục `pricing` cần clock/price fixture riêng, còn `catalog` cần repository fixture. Mỗi base class vẫn nên chỉ cung cấp test infrastructure; không để logic business quan trọng nằm trong test setup thay thế provider implementation.

## 12. Base class mapping cho nhiều loại contract

Khi một provider có HTTP endpoints và messaging contracts, một base class duy nhất có thể không đủ. Có thể tổ chức mapping theo contract package/path nếu plugin version hỗ trợ.

Ví dụ khái niệm:

```groovy
contracts {
    testFramework = 'JUNIT5'
    baseClassForTests = 'com.example.contract.BaseHttpContractTest'

    baseClassMappings {
        baseClassMapping(
            '.*messaging.*',
            'com.example.contract.BaseMessagingContractTest'
        )
    }
}
```

Đoạn DSL mapping cần xác nhận theo phiên bản plugin. Ý tưởng:

- HTTP contracts dùng MockMvc/WebTestClient và HTTP fixture.
- Messaging contracts dùng message verifier/producer factory và fixture tương ứng.
- Nhóm security contracts có thể dùng base class thiết lập principal/token test.
- Không dùng một base class WebMvc cho message test chỉ vì tất cả đều nằm trong cùng module.

Base class mapping sai có thể khiến generated test compile nhưng chạy sai target hoặc không chuẩn bị được state. Khi debug, hãy xem generated class **extends base class nào** trước khi sửa contract DSL.

## 13. Cấu hình Gradle plugin trong multi-module project

Một dự án có thể có:

```text
platform/
  catalog-api/
  checkout-service/
  pricing-api/
  contract-test-support/
```

Chỉ module **provider sở hữu contract DSL và sinh provider tests/stubs** cần áp dụng SCC Gradle plugin theo workflow đó. Consumer modules có thể dùng Stub Runner dependency. Module dùng chung base classes có thể là test support library.

### 13.1. Plugin ở root hay subproject?

Hai cách thường gặp:

- Khai báo plugin version ở root với `apply false` rồi áp dụng cho provider modules.
- Khai báo trực tiếp trong module provider nếu chỉ có một module dùng SCC.

Ví dụ root Groovy DSL:

```groovy
plugins {
    id 'org.springframework.cloud.contract' version '<scc-version>' apply false
}
```

Module provider:

```groovy
plugins {
    id 'java'
    id 'org.springframework.cloud.contract'
}
```

Không áp dụng plugin cho mọi module chỉ vì chúng nằm trong cùng repo; có thể tạo tasks/dependencies không cần thiết hoặc gây nhầm artifact publication. Version plugin phải được quản lý nhất quán giữa các provider modules.

### 13.2. Chia sẻ convention plugin

Nếu nhiều provider modules dùng cùng cách test, có thể tạo convention plugin nội bộ để cấu hình:

- Test framework.
- Test mode.
- Contracts DSL directory convention.
- Generated test source directory.
- Common base class.
- Verifier/stub task conventions.
- Publication policy.

Convention plugin chỉ nên chuẩn hóa phần chung. Module có WebFlux hoặc message contract vẫn cần override rõ ràng. Đừng ẩn những lựa chọn ảnh hưởng đến phạm vi kiểm thử sâu trong một convention mà người bảo trì không nhìn thấy.

## 14. Cấu hình từ xa và contract dependencies

Trong một số tổ chức, contract DSL không nằm trực tiếp trong provider repository mà được phân phối dưới dạng dependency/artifact. SCC có cơ chế lấy contracts từ dependency/repository theo cấu hình phiên bản hỗ trợ.

Trước khi chọn remote contracts, cần trả lời:

1. Ai sở hữu nguồn contract?
2. Provider build cần verify **version nào** của contract?
3. Artifact repository có retention và authentication ra sao?
4. Contract dependency có immutable version hay dùng dynamic selector?
5. Build có tái lập được khi chạy lại sau vài tuần không?

Dù contracts được đọc từ local source tree hay dependency, generated provider tests vẫn cần chạy trên provider implementation thực. Không nên dùng dependency version động trong release pipeline nếu nó có thể thay đổi nội dung mà không đổi provider build identity.

Nếu project dùng Pact Broker làm nguồn consumer contracts, không tự suy rằng Gradle plugin SCC có thể đọc trực tiếp Pact JSON và biến thành SCC DSL. **Pact contract và SCC contract là hai định dạng khác nhau**; cần adapter/migration workflow có chủ đích nếu muốn chuyển đổi.

## 15. Tích hợp vào CI/CD

Một provider pipeline SCC Gradle có thể gồm:

```mermaid
flowchart TD
    A["Checkout provider commit"] --> B["Resolve Gradle + SCC plugin versions"]
    B --> C["Compile application/test sources"]
    C --> D["Generate contract tests"]
    D --> E["Run JUnit provider verification"]
    E --> F{"All generated tests PASS?"}
    F -->|No| X["Fail build; inspect contract/base class/provider"]
    F -->|Yes| G["Create verifier stub JAR"]
    G --> H["Publish stub artifact with immutable version"]
    H --> I["Consumer CI resolves pinned stub"]
    I --> J["Run consumer tests"]
    J --> K["Release gate and deployment policy"]
```

Các gate quan trọng:

- **Generation gate:** plugin đọc được toàn bộ contract và tạo generated source.
- **Compile gate:** base classes, imports và test framework tương thích.
- **Verification gate:** generated tests chạy và đạt trên provider candidate.
- **Artifact gate:** stub JAR được tạo từ đúng contract/build.
- **Publication gate:** artifact được publish đúng coordinates/version.
- **Consumer gate:** consumer dùng stub version đã chọn và test client.
- **Deployment gate:** release policy đánh giá những phụ thuộc đang hoạt động; SCC stub publication không tự thay thế Pact Broker `can-i-deploy`.

### 15.1. Không publish khi generated tests bị skip

Một pipeline có thể trả exit code 0 vì task test bị skip hoặc source set không được nối đúng. Vì vậy cần kiểm tra:

- Generated tests count có lớn hơn 0 theo kỳ vọng.
- JUnit report có các test từ SCC generated source.
- Task generation chạy trước task test.
- Provider test target thực sự được gọi.
- Stub JAR chứa mappings tương ứng với contract definitions.
- Publication step chỉ chạy khi verification gate đạt.

Một build xanh với **0 generated tests** không chứng minh provider đã thực hiện contract.

### 15.2. Version artifact

Stub artifact nên gắn với provider/contract release version cụ thể. Ví dụ:

```text
com.example:catalog-api:1.4.0:stubs
com.example:catalog-api:1.4.1:stubs
```

Không overwrite `1.4.0` bằng stub mappings khác sau khi consumer đã dùng artifact đó. Consumer cần biết stub version nó đang test; dùng `+` có thể tiện trong development nhưng dễ làm CI không tái lập nếu repository có version mới.

## 16. Gradle plugin và Spring Cloud Contract Maven plugin

SCC có cả Maven và Gradle integrations. Việc chọn Gradle plugin thường hợp lý khi provider repository đã dùng Gradle và muốn task graph tích hợp với build hiện có.

| Tiêu chí | Gradle plugin | Maven plugin |
|---|---|---|
| Build definition | `build.gradle`/`build.gradle.kts` | `pom.xml` |
| Plugin id/config | `org.springframework.cloud.contract` và `contracts {}` | Maven plugin coordinates/configuration |
| Task/goal execution | Gradle tasks như generate tests/stubs | Maven goals theo lifecycle |
| Version management | Plugin DSL + dependency management/BOM | Plugin version + dependency management/BOM |
| Multi-module | Root/subproject/convention plugin | Parent POM/module plugin management |
| Stub publication | Gradle publication/artifact repository | Maven deploy/publication lifecycle |
| Consumer Stub Runner | Dependency + test configuration | Dependency + test configuration |

Không cần chuyển build tool chỉ để dùng SCC. Chọn plugin tương ứng build hiện tại, ghim version và giữ contract artifact/versioning nhất quán.

## 17. Phân biệt Spring Cloud Contract Gradle plugin với Pact JVM

Cả hai đều có thể tạo test và stub, nhưng workflow khác nhau:

| Khía cạnh | SCC Gradle plugin | Pact JVM |
|---|---|---|
| Nguồn hợp đồng thường gặp | Contract DSL Groovy/YAML do provider/team sở hữu | Consumer tests sinh Pact interactions |
| Provider verification | Generated tests từ SCC contracts | Pact verifier chạy interactions từ Pact |
| Stub | Stub mappings/JAR từ SCC contracts | Pact mock server trong consumer test; provider/consumer workflow khác |
| Phân phối | Artifact repository/Maven coordinates | Pact Broker cho Pact/version/verification |
| Consumer testing | Stub Runner dùng stub artifact | Consumer Pact test gọi mock server và publish Pact |
| Release evidence | Build/test/artifact workflow phải được tổ chức | Broker verification records và deployment metadata hỗ trợ `can-i-deploy` |

Nếu nhóm sử dụng cả hai, cần xác định **API nào do SCC quản lý, API nào dùng Pact**. Không publish SCC stub JAR rồi kỳ vọng nó xuất hiện trong Pact Broker như một consumer Pact. Không coi generated SCC provider tests PASS là Pact provider verification result.

## 18. Những lỗi cấu hình Gradle plugin thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Plugin id không resolve | Plugin portal/repository hoặc version sai | Kiểm tra pluginManagement/repository và version |
| `contracts {}` không nhận property | DSL property không tồn tại ở plugin version | Đối chiếu reference của đúng version |
| Generated tests không xuất hiện | Sai contractsDslDir hoặc file contract không được nhận diện | Kiểm tra folder/contract format |
| Generated tests compile fail | Base class/package/framework không khớp | Kiểm tra baseClassForTests và test dependencies |
| Test chạy nhưng không gọi provider | Test mode/target setup sai hoặc generated tests bị skip | Xem report và generated source |
| MockMvc bean không có | Chọn MOCKMVC nhưng thiếu AutoConfigureMockMvc/test context | Sửa base class và Spring test config |
| WebTestClient không được inject | Test mode/context reactive không phù hợp | Cấu hình WebFlux test target đúng |
| Provider state thiếu dữ liệu | Fixture không seed hoặc không commit | Cô lập và chuẩn bị state deterministically |
| Contract test fail 404 | Route/base path/state sai | Đối chiếu request và provider state |
| JSON matcher quá chặt | Khóa dữ liệu động bằng equality | Chọn matcher theo nhu cầu consumer |
| JSON matcher quá lỏng | Dùng type matcher cho enum/business value | Giữ exact value cho điều kiện nghiệp vụ |
| Stub JAR rỗng/thiếu mapping | Task generate stubs không đọc đúng contract source | Kiểm tra task output và artifact contents |
| Consumer không tải được stub | Coordinates/classifier/version/repository sai | Kiểm tra artifact đã publish |
| Consumer lấy stub version không ổn định | Dùng dynamic version không pin | Pin version hoặc kiểm soát selector |
| Build xanh dù 0 tests | Test task không nối generated source hoặc bị skip | Kiểm tra task graph/JUnit report |
| Publish artifact trước khi verify | Publication task không phụ thuộc verification gate | Điều chỉnh CI/task dependencies |
| Dependency conflict | SCC plugin/starter/Boot versions không tương thích | Căn chỉnh release train và plugin |
| CI chạy local được nhưng remote fail | Khác Java/Gradle/JDK hoặc repository credentials | Chuẩn hóa toolchain và secret config |

### 18.1. Cách điều tra theo thứ tự

```text
Plugin có resolve?
  |
  +-- Không -> kiểm tra plugin id/version/repository
  |
  +-- Có -> contractsDslDir có contract?
              |
              +-- Không -> sửa source directory/format
              |
              +-- Có -> generateContractTests tạo source?
                           |
                           +-- Không -> kiểm tra DSL/parser/task
                           |
                           +-- Có -> generated tests compile?
                                        |
                                        +-- Không -> base class/dependencies
                                        |
                                        +-- Có -> provider verification PASS?
                                                     |
                                                     +-- Không -> fixture/target/API behavior
                                                     |
                                                     +-- Có -> verifierStubsJar đúng?
                                                                  |
                                                                  +-- Không -> stub generation
                                                                  |
                                                                  +-- Có -> publication/consumer resolution
```

Không sửa contract DSL để chữa lỗi plugin repository resolution. Không nới matcher để chữa lỗi test task không được chạy. Tách generation, compilation, verification, stub packaging và publication giúp tìm đúng nguyên nhân.

## 19. Ví dụ cấu hình tối thiểu cho provider MVC

Ví dụ dưới đây kết hợp plugin, dependency, contract directory và base class. Các version là placeholder để dự án chọn theo compatibility matrix:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

ext {
    set('springCloudVersion', '<spring-cloud-release-train>')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Base class:

```java
package com.example.catalog.contract;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void setUpContractState() {
        // Chuẩn bị fixture test cô lập cho provider state.
    }
}
```

Contract file `src/test/resources/contracts/products/shouldReturnProduct.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "should return a product by sku"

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
                currency: "VND"
            ]
        )
    }
}
```

Đây là ví dụ khởi đầu cho provider HTTP MVC. Dự án thật cần hoàn thiện provider state fixture, repository setup, base URL/context path nếu có, và test assertions. Không coi việc thêm ba đoạn code này là đủ cho một API có auth, database migration, message events hoặc external dependencies phức tạp.

## 20. Checklist cấu hình plugin trước khi đưa vào CI

- [ ] Plugin id `org.springframework.cloud.contract` và version đã được ghim.
- [ ] Spring Boot, Spring Cloud Contract, Java và Gradle versions nằm trong tổ hợp tương thích.
- [ ] Dependency verifier được quản lý theo cùng dòng SCC đã chọn.
- [ ] Đã xác định provider module nào thực sự cần plugin.
- [ ] `contractsDslDir` trỏ tới đúng thư mục contract definitions.
- [ ] Contract DSL được version control và không phụ thuộc dữ liệu production.
- [ ] `testFramework` khớp JUnit engine thực tế.
- [ ] `testMode` khớp Spring MVC/WebFlux hoặc explicit test setup.
- [ ] `baseClassForTests` trỏ tới class tồn tại trong test source set.
- [ ] Base class khởi tạo đúng application context và target.
- [ ] Provider states/fixtures cô lập, deterministic và chạy độc lập.
- [ ] Generated tests được tạo trong build output và được Gradle test task chạy.
- [ ] CI kiểm tra generated test count, không chấp nhận 0 tests như PASS.
- [ ] Provider verification đạt trước khi tạo/publish stub theo release policy.
- [ ] `verifierStubsJar` tạo đúng stub artifact/mappings.
- [ ] Publication gắn đúng group/artifact/version/classifier.
- [ ] Stub artifact version không bị overwrite sau khi consumer sử dụng.
- [ ] Consumer dùng Stub Runner hoặc cơ chế stub phù hợp với coordinates đã publish.
- [ ] Credentials của artifact repository nằm trong CI secret store.
- [ ] Multi-module/convention plugin chỉ áp dụng cho module cần thiết.
- [ ] Không nhầm SCC stub artifact với Pact JSON/Pact Broker verification records.
- [ ] Generated source không bị sửa tay để thay đổi behavior.
- [ ] Test reports và artifact được lưu để truy vết build.
- [ ] Các kiểm tra database, messaging, security, migration và deployment vẫn có phạm vi test riêng.

## Kết luận

Cấu hình Spring Cloud Contract Gradle plugin là việc nối **contract DSL → generated provider tests → Spring test context → stub JAR → artifact publication** thành một vòng đời build có thể tái lập. Plugin id và version phải phù hợp với Spring Boot/Gradle; khối `contracts` cần trỏ đúng contract directory, chọn JUnit/test mode và base class đúng với web stack; provider verification phải chạy thật; stub JAR phải được publish dưới coordinates/version ổn định để consumer sử dụng.

Khi tách rõ generation, verification, stub packaging và publication, nhóm có thể xác định chính xác một build xanh chứng minh điều gì. Provider test PASS chứng minh implementation đáp ứng những contract được chạy; stub JAR giúp consumer kiểm tra client độc lập; artifact repository phân phối stub theo version. SCC Gradle plugin không tự thay thế Pact Broker hoặc các kiểm tra vận hành, nhưng là nền tảng hữu ích để quản lý contract và provider verification ngay trong quy trình Gradle của ứng dụng Java/Spring.

