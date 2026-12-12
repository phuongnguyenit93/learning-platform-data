# Tổ chức consumer và provider trong Gradle multi-project

Một hệ thống microservice thường có nhiều ứng dụng vừa cung cấp API vừa tiêu thụ API của nhau. Khi các ứng dụng nằm trong cùng một repository Gradle multi-project, nhóm có thể chia sẻ cấu hình build, chạy kiểm thử liên quan trong một lệnh và review thay đổi contract cùng nhau. Tuy vậy, cấu trúc repository không được làm mờ ranh giới giữa consumer và provider.

Ví dụ, order-service gọi HTTP API của catalog-service. Order là consumer của contract; catalog là provider. Trong Gradle multi-project, mỗi service nên là một project có source set, dependency graph, test task, version và quy trình phát hành riêng. Consumer test tạo bằng chứng về request/response mà order cần. Provider verification chạy trên implementation của catalog để chứng minh nó đáp ứng những contract đó.

**Mục tiêu của tổ chức multi-project là chia sẻ cơ chế build nhưng vẫn giữ độc lập về hợp đồng, kiểm thử và phát hành.** Consumer không nên compile trực tiếp vào controller, DTO nội bộ hay repository của provider chỉ vì hai project nằm cùng một build. Giao tiếp giữa chúng cần được kiểm chứng qua HTTP/message boundary và contract artifact.

Bài học này trình bày cách tổ chức Gradle settings, module layout, dependency scopes, convention plugins, Pact và Spring Cloud Contract trong cùng build; cách điều phối task và artifact; và cách tránh coupling khiến contract tests xanh giả tạo.

## 1. Mô hình consumer/provider trong một repository

Giả sử nền tảng thương mại có hai service:

- **order-service** nhận yêu cầu tạo đơn hàng và gọi catalog để đọc thông tin sản phẩm.
- **catalog-service** cung cấp API tra cứu sản phẩm và giá.

Hai service có thể cùng nằm trong một Git repository:

```mermaid
flowchart TD
    R["commerce-platform repository"]
    O["order-service project"]
    C["catalog-service project"]
    B["build-logic project"]
    T["contract-checks task"]

    R --> O
    R --> C
    R --> B
    R --> T
    O -->|"HTTP client / Pact consumer test"| C
    T --> O
    T --> C
```

Mũi tên giữa service thể hiện quan hệ giao tiếp runtime, không phải quan hệ compile dependency của Gradle. Order gọi catalog qua HTTP hoặc message broker; khi build, project order không cần import class implementation từ project catalog.

Trong vai trò contract testing:

| Thành phần | Trách nhiệm |
|---|---|
| Consumer application | Tạo request và xử lý response/message |
| Consumer contract test | Gọi client thật trên mock server và mô tả interaction cần dùng |
| Pact artifact | Lưu interaction consumer đã kiểm thử |
| Provider application | Thực thi endpoint hoặc message producer thật |
| Provider verification | Chạy interaction trên provider và so khớp kết quả |
| Pact Broker | Lưu Pact, verification results và metadata version/environment |
| Spring Cloud Contract DSL | Mô tả contract do provider quản lý, sinh provider tests và stubs |
| Gradle multi-project | Tổ chức source, dependencies, task và artifact giữa các project |

Cùng một service có thể là provider của service này và consumer của service khác. Vai trò được xác định theo từng quan hệ contract, không phải một nhãn cố định cho toàn ứng dụng.

## 2. Cấu trúc thư mục gợi ý

Một cấu trúc Gradle multi-project có thể như sau:

```text
commerce-platform/
  settings.gradle.kts
  build.gradle.kts
  gradle/
    libs.versions.toml
  build-logic/
    convention/
      build.gradle.kts
      src/main/kotlin/
        commerce.java-service.gradle.kts
        commerce.consumer-contract.gradle.kts
        commerce.provider-contract.gradle.kts
  order-service/
    build.gradle.kts
    src/main/java/
    src/test/java/
      .../client/
      .../contract/
    src/test/resources/
  catalog-service/
    build.gradle.kts
    src/main/java/
    src/test/java/
      .../contract/
    src/test/resources/
      contracts/
        get-product.groovy
        list-products.groovy
  contract-test-support/
    build.gradle.kts
    src/main/java/
      .../testsupport/
```

Các project có ý nghĩa:

- **order-service** chứa ứng dụng consumer, HTTP client và consumer-side Pact tests.
- **catalog-service** chứa provider implementation, provider states, Pact verification hoặc Spring Cloud Contract contracts.
- **build-logic** chứa convention plugins để chuẩn hóa cấu hình Gradle.
- **contract-test-support** chỉ nên chứa tiện ích test dùng chung thật sự, chẳng hạn fixture builder trung lập hoặc helper khởi tạo test resource.

Không bắt buộc phải có project riêng cho contract support. Nếu helper chỉ dùng trong một service, đặt ngay trong test source set của service đó. Tránh tạo project dùng chung chỉ để chia sẻ DTO nội bộ giữa consumer và provider.

Pact JSON và Spring Cloud Contract stub artifact là dữ liệu kiểm thử được tạo/publish theo version. Chúng không phải lý do để consumer compile vào provider source. Contract artifact nên đi qua Pact Broker hoặc repository/artifact channel có version rõ ràng.

## 3. Khai báo Gradle multi-project trong settings

File settings.gradle.kts xác định các project thuộc build:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "commerce-platform"

include(
    ":order-service",
    ":catalog-service",
    ":contract-test-support"
)
```

Project path được tạo từ tên trong include. Ví dụ :catalog-service là Gradle project path của provider. Path này không quyết định URL runtime, DNS, deployment name hoặc service discovery address.

Convention plugins có thể đặt trong project build-logic dưới dạng included build. Cách này giúp tách logic build khỏi code service và áp dụng nhất quán. Có thể khai báo trong settings:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Chi tiết cấu hình plugin resolution phụ thuộc cách tổ chức build logic. Điểm chính là service project chỉ áp dụng convention plugin theo ID; không sao chép hàng chục dòng cấu hình giống nhau.

## 4. Ranh giới dependency: consumer không compile vào provider

Một dependency trực tiếp như sau thường là dấu hiệu thiết kế sai:

```kotlin
// order-service/build.gradle.kts
dependencies {
    implementation(project(":catalog-service"))
}
```

Nếu order import controller, entity hoặc response class của catalog, consumer không còn được kiểm tra như một ứng dụng độc lập. Thay đổi class nội bộ của provider có thể làm consumer compile fail dù HTTP contract không đổi; ngược lại, hai bên có thể dùng chung DTO nên test vẫn xanh dù wire format thực tế đã lệch.

Dependency nên hướng tới thư viện dùng chung có ranh giới rõ, không hướng từ consumer vào provider application. Ví dụ hợp lý hơn nếu thật sự có một thư viện kỹ thuật độc lập:

```kotlin
dependencies {
    implementation(project(":shared-observability"))
}
```

Nhưng không nên đưa business DTO hoặc JPA entity của provider vào shared module chỉ để giảm vài dòng mapping.

### Shared schema có thể dùng khi nào?

Một schema công khai như JSON Schema hoặc Avro schema có thể được quản lý thành artifact versioned và được hai bên tham chiếu. Tuy nhiên, consumer và provider vẫn cần contract verification trên wire representation. Việc cả hai compile cùng một model không chứng minh provider serialize đúng hoặc consumer gửi đúng request.

Hãy phân biệt:
- Shared technical library: logging, tracing, test utilities.
- Public schema artifact: định nghĩa format được version hóa.
- Provider implementation model: entity, service, repository và DTO nội bộ.
- Consumer model: kiểu dữ liệu mà client dùng để deserialize và ra quyết định.

Ba nhóm cuối không nên bị gộp thành một Java module dùng chung chỉ vì tiện lợi.

## 5. Consumer project: đặt Pact consumer tests cùng ứng dụng tiêu thụ

Trong order-service, consumer contract tests nên nằm gần HTTP client mà chúng bảo vệ. Test phải gọi client thật, trong khi Pact mock server cung cấp response theo interaction.

Ví dụ build file rút gọn:

```kotlin
plugins {
    id("commerce.java-service")
    id("commerce.consumer-contract")
}

dependencies {
    implementation(libs.spring.boot.starter.web)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.pact.consumer.junit5)
}
```

Convention plugin commerce.consumer-contract có thể cấu hình Pact JVM test task, thư mục Pact output và metadata build. Tên plugin là ví dụ nội bộ của repository; dự án phải triển khai plugin tương ứng trong build logic.

Một test consumer minh họa:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogClientPactTest {

    @Pact(consumer = "order-service")
    RequestResponsePact productLookup(PactDslWithProvider builder) {
        return builder
            .given("product KB-42 exists")
            .uponReceiving("a product lookup")
            .path("/api/products/KB-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "KB-42")
                .stringType("name", "Keyboard"))
            .toPact();
    }

    @Test
    void clientReadsProduct(MockServer mockServer) {
        CatalogClient client = clientFor(mockServer.getUrl());

        Product product = client.findById("KB-42");

        assertEquals("KB-42", product.id());
    }
}
```

Đây là ví dụ khái niệm cho Pact JVM JUnit 5; API và import cần khớp version đã chọn. Điểm cần giữ là test gọi CatalogClient thực tế và cấu hình base URL trỏ tới Pact mock server. Không gọi trực tiếp một helper dựng response trong test rồi tuyên bố consumer contract đã được kiểm tra.

Consumer project có trách nhiệm:
- Chọn interactions mà consumer thực sự cần.
- Xác minh request path, query, headers và body.
- Kiểm tra client deserialize và xử lý response.
- Ghi Pact theo consumer/provider name.
- Gắn Pact với consumer version và branch/build metadata.
- Publish Pact lên Broker hoặc xuất artifact có version.

Consumer không nên chỉnh sửa Pact JSON bằng tay để làm provider verification pass. Hãy sửa consumer test thể hiện đúng nhu cầu.

## 6. Provider project: kiểm tra implementation độc lập

catalog-service chứa endpoint và logic thật. Provider contract tests phải chạy trên ứng dụng provider trong test context hoặc HTTP server được khởi động cho test.

Ví dụ dependency:

```kotlin
plugins {
    id("commerce.java-service")
    id("commerce.provider-contract")
}

dependencies {
    implementation(libs.spring.boot.starter.web)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.pact.provider.junit5)
}
```

Convention plugin provider có thể cấu hình:
- Pact provider verification task.
- Provider state handlers.
- Provider version lấy từ commit/build identity.
- Kết nối Pact Broker và credential từ CI secret.
- Test report và verification result publishing.

Provider verification phải chạy trên implementation thật của catalog. Có thể stub dependency ngoài boundary, chẳng hạn payment sandbox hoặc email service, nhưng không mock chính controller hoặc trả canned response thay cho endpoint đang được xác minh.

### Provider state phải độc lập

Ví dụ state handler tạo product fixture:

```java
@State("product KB-42 exists")
void productExists() {
    productFixture.resetNamespace(currentTestRun());
    productFixture.insert(
        currentTestRun(),
        "KB-42",
        "Keyboard"
    );
}
```

Đây là pseudocode; cách liên kết state và test run phụ thuộc Pact JVM provider API. Fixture phải được cô lập và cleanup theo ownership, nhất là khi provider tests chạy song song.

## 7. Spring Cloud Contract: contract DSL thuộc provider project

Nếu dùng Spring Cloud Contract, contract DSL thường được quản lý trong provider project, ví dụ:

```text
catalog-service/
  src/test/resources/
    contracts/
      product/
        get-product.groovy
      category/
        list-categories.groovy
```

Plugin đọc các contract này và sinh provider verification tests cùng stubs theo cấu hình. Provider project cần plugin và verifier dependency tương thích với Spring Boot, Spring Cloud release train, JDK và Gradle version.

Ví dụ build file minh họa:

```kotlin
plugins {
    id("commerce.java-service")
    id("org.springframework.cloud.contract")
}

dependencies {
    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.spring.cloud.contract.verifier)
}

contracts {
    testFramework = "JUNIT5"
    baseClassForTests =
        "com.example.catalog.contract.ContractVerifierBase"
}
```

Cú pháp extension, plugin version và dependency coordinates phải theo release đang sử dụng. Không coi đoạn trên là cấu hình copy/paste cho mọi Spring Cloud Contract version.

Consumer project có thể dùng Stub Runner để tải stub artifact và kiểm tra HTTP client. Nó không cần dependency vào source của catalog:

```kotlin
dependencies {
    testImplementation(libs.spring.cloud.contract.stub.runner)
}
```

Trong một build monorepo, stub artifact có thể được publish vào local artifact repository hoặc trao đổi qua output task được version hóa. Với CI và môi trường nhiều repository, artifact repository là kênh rõ ràng hơn. Hãy bảo đảm consumer dùng đúng stub version, không tự động lấy một artifact mutable không xác định.

## 8. Dependency scope trong từng project

Gradle configuration xác định code nào nhìn thấy dependency:

| Configuration | Dùng cho | Ví dụ |
|---|---|---|
| implementation | Code production của service | Spring MVC, HTTP client |
| api | Dependency public cần lộ cho consumer compile | Chỉ dùng khi thư viện thật sự cung cấp public API |
| runtimeOnly | Thư viện chỉ cần lúc chạy ứng dụng | JDBC driver trong một số cấu hình |
| testImplementation | Test source và test runtime | JUnit, Pact, Spring Boot Test |
| testRuntimeOnly | Chỉ cần khi thực thi test | JUnit engine nếu khai báo riêng |
| testFixturesImplementation | Dependency cho test fixtures của module | Fixture library |

Không đặt Pact consumer/provider test library vào production implementation. Chúng chỉ phục vụ test. Cũng không để Contract Verifier lọt vào runtime artifact của service.

### Dùng test fixtures có chọn lọc

Gradle Java Test Fixtures plugin có thể chia sẻ fixture giữa các project. Nó hữu ích cho dữ liệu trung lập, ví dụ builder tạo timestamp hoặc helper khởi động test database. Nhưng nếu shared fixture chứa provider entity hoặc consumer DTO, các project có thể bị coupling.

Chỉ chia sẻ:
- Test container lifecycle helper không gắn với domain.
- Factory cho dữ liệu test trung lập.
- Assertion helper hoặc test resource utility.
- Schema sample đã version hóa nếu đó là public contract artifact.

Không chia sẻ implementation class để consumer tests gọi trực tiếp provider.

## 9. Chuẩn hóa bằng convention plugins và version catalog

Nhiều service thường có cấu hình giống nhau: Java toolchain, JUnit Platform, test logging, compiler options, dependency constraints và quality settings. Đặt tất cả trong mỗi build file dễ gây drift.

Convention plugin giúp chuẩn hóa các quy tắc chung:

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    testLogging {
        events("failed", "skipped")
    }
}
```

Đây là ví dụ convention logic; plugin production cần được đặt trong build-logic và quản lý plugin dependencies đúng cách. Có thể có convention riêng: một cho Java service, một cho consumer contract tests, một cho provider verification.

Version catalog trong gradle/libs.versions.toml giúp tập trung tên/version dependency:

```toml
[versions]
springBoot = "4.x.y"
pact = "4.x.y"
springCloudContract = "4.x.y"

[libraries]
spring-boot-starter-web = { module = "org.springframework.boot:spring-boot-starter-web", version.ref = "springBoot" }
spring-boot-starter-test = { module = "org.springframework.boot:spring-boot-starter-test", version.ref = "springBoot" }
pact-consumer-junit5 = { module = "au.com.dius.pact.consumer:junit5", version.ref = "pact" }
pact-provider-junit5 = { module = "au.com.dius.pact.provider:junit5", version.ref = "pact" }
spring-cloud-contract-verifier = { module = "org.springframework.cloud:spring-cloud-starter-contract-verifier", version.ref = "springCloudContract" }
```

Các version trong ví dụ là placeholder theo dòng version, không phải phiên bản release để đưa nguyên trạng vào build. Trong dự án thật, chọn Spring Boot và Spring Cloud release train tương thích, sau đó giữ Pact JVM và verifier dependencies nhất quán. Plugin version có thể cần quản lý riêng trong plugin management hoặc convention plugin; version catalog libraries không tự động quản lý mọi plugin.

Không nên đặt một version catalog alias chung tên contractTest rồi dùng lẫn Pact consumer, Pact provider và Spring Cloud Contract verifier. Tên alias nên thể hiện rõ vai trò để reviewer biết dependency thuộc phía nào.

## 10. Không biến root project thành nơi chứa logic của mọi service

Root build nên điều phối và đặt quy tắc chung ở mức cần thiết. Nó không nên chứa business source hoặc test fixtures của tất cả service.

Một root build file đơn giản:

```kotlin
plugins {
    base
}

tasks.register("contractChecks") {
    group = "verification"
    description = "Runs consumer and provider contract checks."
    dependsOn(
        ":order-service:test",
        ":catalog-service:contractTest"
    )
}
```

Tên task contractTest là ví dụ; task thực tế phụ thuộc plugin được cấu hình trong provider project. Task aggregate chỉ giúp gọi các kiểm tra trong một lệnh. Nó không làm cho consumer và provider trở thành một application.

Nếu có task publish Pact riêng, hãy đưa task đó vào graph và thiết lập thứ tự phù hợp trước provider verification khi provider cần đọc Pact vừa tạo. Chỉ khai báo hai task là dependency của root aggregate không tự đảm bảo thứ tự giữa chúng; Gradle có thể thực thi song song nếu không có quan hệ phụ thuộc hoặc ordering constraint.

## 11. Điều phối consumer publish và provider verification

Có hai mô hình phổ biến.

### Mô hình A — Pact Broker là kênh trao đổi

Pipeline có các bước:
1. Chạy consumer tests trong order-service.
2. Publish Pact với consumer version/branch metadata.
3. Chạy provider verification trong catalog-service, chọn Pact theo branch/version/environment policy.
4. Publish provider verification result.
5. Chạy compatibility gate như can-i-deploy trước deploy.

Nếu hai bước chạy trong cùng Gradle build, provider verification phải đợi consumer publish hoàn tất khi nó cần Pact vừa publish. Có thể gắn task dependency vào provider verification task hoặc điều phối thành CI stages tuần tự. Nếu hai service build độc lập, CI pipeline dùng dependency giữa stages/jobs thay cho project task path.

### Mô hình B — Artifact file trong cùng build

Consumer test tạo Pact JSON vào output directory có version/run ID. Provider verification nhận artifact đó như input. Cần:
- Output path là task output rõ ràng.
- Provider task khai báo input dependency tương ứng.
- Consumer task hoàn tất trước provider task.
- Không dùng một file path mutable chung giữa nhiều build.
- Ghi nhận version và nguồn artifact.

Mô hình file hữu ích cho local feedback hoặc test nhanh trong monorepo. Pact Broker phù hợp hơn để quản lý lịch sử versions, branches, verification results và deployment records giữa các service.

### Đừng phụ thuộc vào latest một cách mơ hồ

Nếu provider verification luôn lấy Pact mới nhất không xét branch, consumer branch khác có thể thay đổi đầu vào của build hiện tại. Hãy chọn Pact bằng branch, consumer version, tag hoặc deployment/release selector theo policy của tổ chức. Kết quả cần tái lập được từ metadata của build.

## 12. Gradle task graph và ranh giới phát hành

Gradle multi-project build cho phép chạy task theo project path. Ví dụ:

```text
:order-service:test
:catalog-service:contractTest
:contract-test-support:test
:contractChecks
```

Task graph chỉ là cơ chế build. Nó không quyết định:
- Service nào được deploy.
- Hai service có cùng version hay không.
- Một thay đổi consumer có bắt buộc release provider hay không.
- Một Pact đã được verify có nghĩa provider đã được deploy hay chưa.
- Service nào sở hữu contract.

Một build có thể chạy test của cả hai project nhưng vẫn tạo hai artifact độc lập:
- order-service:1.8.0.
- catalog-service:3.4.2.

Không cần tăng version catalog service khi chỉ sửa logic consumer nếu provider contract vẫn tương thích. Tương tự, thay đổi provider không nhất thiết yêu cầu release consumer nếu provider vẫn đáp ứng các contract đang dùng.

### Tránh coupling version

Không dùng root version duy nhất cho mọi service nếu chúng phát hành độc lập. Có thể quản lý version theo project hoặc lấy version từ release metadata riêng. Pacticipant version phải ánh xạ tới build cụ thể của từng service, không phải một con số chung không phân biệt artifact.

## 13. CI/CD cho monorepo: build đúng project nhưng kiểm tra đủ contract

Một pipeline có thể tối ưu theo changed paths, nhưng contract verification cần xét dependency impact. Ví dụ:

- Thay code order client: chạy order unit tests và consumer Pact tests.
- Thay catalog controller: chạy catalog unit tests và provider verification.
- Thay contract test support: chạy các consumer/provider tests sử dụng support đó.
- Thay build logic/version catalog: chạy validation/build tests cho các project bị ảnh hưởng.
- Thay contract DSL: sinh và chạy provider tests, publish stub artifact theo policy.

Sơ đồ pipeline:

```mermaid
flowchart TD
    A["Detect changed projects"]
    B["Order consumer tests"]
    C["Publish consumer Pact"]
    D["Catalog provider verification"]
    E["Publish verification result"]
    F["Compatibility gate"]
    G["Build service artifacts"]
    H["Deploy selected service"]

    A --> B --> C --> D --> E --> F --> G --> H
```

Đây là thứ tự khái niệm khi provider verification sử dụng Pact mới do consumer vừa publish. Trong hệ thống thực tế, provider có thể verify Pact đã tồn tại từ Broker trước khi consumer publish nếu mục tiêu là kiểm tra deployed/released consumers. Pipeline cần phân biệt hai mục tiêu:

- **Verify new consumer change:** kiểm tra Pact vừa tạo để biết provider có đáp ứng consumer candidate không.
- **Verify provider release:** kiểm tra provider candidate với toàn bộ consumer versions cần hỗ trợ.

Không dùng một lệnh build chung mà không rõ nó đang bảo vệ trường hợp nào.

## 14. Gradle configuration cache, task isolation và build performance

Gradle multi-project có thể chứa nhiều service; cấu hình build không tốt làm mỗi thay đổi nhỏ khởi tạo toàn bộ plugin/task nặng.

Một số nguyên tắc:
- Dùng convention plugins để giảm cấu hình lặp.
- Khai báo task inputs/outputs để Gradle up-to-date/build cache hoạt động đúng.
- Không đọc environment hoặc mutate project state tùy tiện trong task action.
- Tách task generate contract tests khỏi task execute tests.
- Chỉ bật parallel project execution khi plugin/task không có shared mutable state.
- Tránh hai task ghi cùng output directory.
- Không tải Pact Broker hoặc container trong configuration phase.
- Đưa network call vào task execution với input/output rõ ràng.

Contract verification có thể cần mạng, database hoặc broker; không nên đánh dấu task cacheable nếu kết quả phụ thuộc vào trạng thái external mutable không được khai báo thành input. Nếu cache sai, build có thể bỏ qua verification dù Pact Broker đã có Pact mới hoặc provider environment đã thay đổi.

### Parallel project execution khác parallel test execution

Gradle có thể cấu hình chạy project tasks song song; JUnit cũng có thể chạy methods song song. Đây là hai tầng concurrency khác nhau. Một service project có thể chạy test methods song song, trong khi project khác cũng đang chạy verifier. Port, database, broker topic và Pact output phải được cô lập ở cả hai tầng.

## 15. Khi nào nên tách project, khi nào nên tách repository?

Gradle multi-project phù hợp khi:
- Các service cùng được phát triển trong một monorepo.
- Nhóm muốn chia sẻ build logic và version catalog.
- Có nhu cầu chạy compatibility checks liên service trong cùng CI.
- Các team vẫn có ownership và release cadence riêng.
- Artifact có thể được build/publish độc lập.

Tách repository có thể phù hợp khi:
- Ownership và quyền truy cập source khác nhau.
- Service có lifecycle/release cadence hoàn toàn riêng.
- Build monorepo trở nên quá lớn hoặc không cần dependency graph chung.
- Các team không muốn dùng chung CI/workspace.
- Chính sách bảo mật yêu cầu tách source.

Dù cùng hay khác repository, contract boundary không đổi: consumer mô tả nhu cầu; provider chứng minh implementation đáp ứng; Broker hoặc artifact repository lưu bằng chứng theo version.

## 16. Các anti-pattern trong multi-project contract testing

| Anti-pattern | Vì sao nguy hiểm | Cách tổ chức tốt hơn |
|---|---|---|
| Consumer compile vào provider project | Coupling implementation, test không còn qua boundary | Gọi HTTP/message client và verify contract |
| Dùng chung DTO/entity provider trong consumer | Thay đổi model nội bộ làm sai lệch test | Model riêng ở mỗi service, contract wire độc lập |
| Đặt mọi contract trong root project | Mất ownership provider/consumer | Đặt Pact test cạnh consumer, SCC DSL cạnh provider |
| Một task root publish mọi Pact dưới một version | Version không phản ánh service build | Version riêng cho từng pacticipant |
| Provider verify chỉ Pact của main branch | Bỏ sót consumer đang deployed | Chọn theo branch/released/deployed policy |
| Root build ép release đồng bộ | Một thay đổi nhỏ kéo theo deploy mọi service | Artifact/version/deploy độc lập |
| Chia sẻ database test toàn suite | State rò và race condition | Namespace/schema/container riêng |
| Dùng latest stub không pin version | Build không tái lập | Pin stub version hoặc metadata rõ |
| Bỏ qua generated test count | Build xanh dù không có contract test | Guardrail kiểm tra test được sinh và thực thi |
| Convention plugin che giấu dependency | Reviewer không biết module nào dùng gì | Tên convention rõ vai trò, document plugin contract |

## 17. Ví dụ project dependency đúng và sai

Giả sử có một module tiện ích test trung lập:

```kotlin
// order-service/build.gradle.kts
dependencies {
    testImplementation(project(":contract-test-support"))
}
```

Nếu catalog cũng dùng helper đó:

```kotlin
// catalog-service/build.gradle.kts
dependencies {
    testImplementation(project(":contract-test-support"))
}
```

Đây là dependency test-only; nó không khiến order compile vào catalog hoặc ngược lại.

Ngược lại, không nên khai báo:

```kotlin
// Consumer phụ thuộc provider implementation: tránh cách này.
dependencies {
    implementation(project(":catalog-service"))
}
```

Nếu mục tiêu là chia sẻ contract schema, hãy publish schema thành artifact riêng có version hoặc dùng contract file làm đầu vào kiểm thử. Đừng biến provider application project thành thư viện model chung.

## 18. Quản lý secrets, credentials và môi trường test

Consumer Pact test thường không cần credential production để chạy mock server. Provider verification có thể cần credential đọc Pact Broker hoặc kết nối dependency test. Hãy cấp quyền theo vai trò:

- Consumer test: tạo Pact local; publisher có quyền publish Pact.
- Provider verifier: đọc Pact và publish verification result.
- Release gate: đọc compatibility/deployment metadata.
- Deployment job: quyền deploy và record deployment theo environment.

Không đặt token Broker trong version control hoặc version catalog. Dùng CI secret store và truyền vào task execution environment. Không để task configuration ghi secret vào build scan, command line log hoặc generated file.

Local developer có thể chạy test với Pact file hoặc Broker sandbox. CI dùng service identity riêng và quyền tối thiểu. Các service không nên chia sẻ một token admin rộng chỉ vì cùng repository.

## 19. Đọc kết quả contract test theo đúng project

Khi root task thất bại, cần biết project nào và loại bằng chứng nào fail.

| Kết quả | Cách hiểu |
|---|---|
| :order-service:test fail | Unit/integration/consumer tests của order có lỗi |
| Consumer Pact generation fail | Consumer interaction hoặc Pact setup có lỗi |
| Pact publish fail | Broker credentials, version metadata hoặc network |
| :catalog-service:contractTest fail | Provider verifier hoặc Spring Cloud Contract test fail |
| Provider verification không tìm thấy Pact | Selector/branch/version hoặc publish ordering sai |
| Provider verification pass nhưng gate fail | Có thể còn consumer version khác chưa tương thích |
| Root aggregate pass nhưng không có contract tests | Task graph chưa bao gồm đúng verification task |

CI report nên ghi:
- Project path.
- Task path.
- Consumer/provider names.
- Consumer/provider version.
- Branch/environment selector.
- Contract source hoặc Broker reference.
- Test count và result.
- Artifact/stub version được tạo.

Không kết luận contract checks pass chỉ từ root task exit code nếu task aggregate không bao gồm consumer/provider verification thật.

## 20. Checklist review Gradle multi-project

Trước khi merge thay đổi cấu trúc build:

- [ ] Mỗi service có Gradle project path và build file riêng.
- [ ] Consumer tests nằm trong project consumer.
- [ ] Provider verification nằm trong project provider.
- [ ] Spring Cloud Contract DSL thuộc provider project sở hữu contract.
- [ ] Consumer không compile vào provider implementation.
- [ ] Pact consumer/provider dependencies ở test scope.
- [ ] Stub Runner chỉ được khai báo ở consumer tests cần nó.
- [ ] Contract test support chỉ chứa helper trung lập.
- [ ] Plugin/version được quản lý tập trung nhưng vai trò dependency vẫn rõ.
- [ ] Version của từng service/pacticipant được quản lý độc lập.
- [ ] Pact artifact có version/branch metadata bất biến.
- [ ] Provider verification chọn Pact theo policy, không lấy latest mơ hồ.
- [ ] Task dependency/order bảo đảm consumer publish trước provider verify khi cần.
- [ ] Root aggregate gọi đúng task và không bỏ qua test do plugin sinh.
- [ ] Task output directories không bị nhiều project ghi chung.
- [ ] Gradle parallel execution không tạo shared mutable resource race.
- [ ] CI changed-project logic vẫn chạy contract checks liên quan.
- [ ] Broker credentials và deployment permissions được tách theo job.
- [ ] Service artifact/deploy có thể phát hành độc lập.
- [ ] Build xanh có test report và verification evidence tương ứng.

## 21. Bài tập tình huống

### Tình huống A — Consumer compile trực tiếp vào provider

Developer thêm project dependency từ order sang catalog để dùng ProductResponse. Build pass và unit tests xanh.

**Phân tích:** Consumer đang phụ thuộc model nội bộ provider. Thay đổi class có thể làm compile fail dù HTTP contract vẫn tương thích, hoặc shared class làm test không phát hiện sai wire format. Tạo model consumer riêng và kiểm tra HTTP interaction qua Pact.

### Tình huống B — Root aggregate chạy hai task song song

Root task phụ thuộc cả consumer Pact publish và provider verification. Provider verification đôi lúc không thấy Pact vừa tạo.

**Phân tích:** Hai dependency của aggregate có thể chạy song song nếu không có ordering edge. Thiết lập dependency/order rõ ràng giữa publish task và provider verification hoặc tách thành CI stages tuần tự.

### Tình huống C — Hai service cùng dùng một version

Order và catalog cùng lấy root version 1.4.0. Chỉ sửa order nhưng Pact metadata cho thấy provider version cũng đổi.

**Phân tích:** Version chung làm mờ danh tính artifact. Quản lý version theo service/pacticipant hoặc build identity riêng để Broker biết chính xác implementation nào đã được kiểm tra.

### Tình huống D — Spring Cloud Contract DSL đặt trong consumer project

Nhóm đặt contract Groovy trong order project vì consumer đang gọi endpoint catalog. Plugin sinh stub từ project đó.

**Phân tích:** Có thể làm mờ ownership và khiến provider source không sở hữu contract DSL. Nếu dùng Spring Cloud Contract provider-managed model, đặt DSL và verifier trong catalog provider project. Nếu dùng Pact consumer-driven model, consumer test tạo Pact và publish cho provider verify.

### Tình huống E — Shared DTO module làm test luôn pass

Hai project import cùng một class ProductResponse từ module shared-api. Provider đổi JSON property naming nhưng test chỉ deserialize cùng class nên không phát hiện.

**Phân tích:** Shared Java type không chứng minh wire contract. Assert request/response thực tế trên HTTP boundary và giữ model nội bộ độc lập; nếu có public schema, version hóa schema riêng.

### Tình huống F — Provider verification chỉ đọc Pact mới nhất

Một Pact từ branch feature được publish sau Pact main. Provider CI tự lấy latest và fail không ổn định.

**Phân tích:** Selector không xác định làm đầu vào build thay đổi theo thời gian. Chọn branch/version/tag/environment rõ ràng và ghi selector vào report.

### Tình huống G — Root build pass nhưng provider verifier không chạy

Plugin đổi task name sau nâng version. Root aggregate vẫn phụ thuộc task cũ hoặc một task placeholder không còn được nối vào generation.

**Phân tích:** Xác nhận task graph và test report, không chỉ nhìn exit code. Convention plugin cần contract rõ với task names/outputs và có guardrail phát hiện zero generated tests.

## Kết luận

Gradle multi-project giúp tổ chức consumer và provider trong cùng repository, chia sẻ build logic và điều phối contract checks. Nhưng mỗi service vẫn cần project boundary, dependency graph, Pacticipant version, test source và release lifecycle riêng.

Đặt Pact consumer tests cạnh client trong consumer project; đặt Pact provider verification hoặc Spring Cloud Contract Verifier cạnh implementation provider; trao đổi contract qua Pact Broker hoặc artifact có version. Dùng convention plugins và version catalog để chuẩn hóa build, nhưng tránh dependency compile từ consumer vào provider. Khi task graph, artifact selector và CI ordering được khai báo rõ, monorepo có thể kiểm tra compatibility liên service mà vẫn giữ khả năng phát hành độc lập.

