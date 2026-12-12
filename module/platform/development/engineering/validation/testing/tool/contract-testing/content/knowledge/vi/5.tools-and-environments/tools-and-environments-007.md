# Khai báo phụ thuộc kiểm thử bằng Maven hoặc Gradle

Khi bắt đầu contract testing trong Java/Spring, một trong những sai sót dễ gặp nhất là **khai báo thư viện sai phía hoặc sai phạm vi sử dụng**. Consumer cần thư viện tạo tương tác và mock provider; provider cần thư viện xác minh hợp đồng với ứng dụng thật; Spring Cloud Contract có thêm plugin sinh kiểm thử/stub. Nếu đưa tất cả vào `implementation`, trộn các phiên bản không tương thích hoặc chỉ khai báo plugin mà quên test dependency, dự án có thể biên dịch lỗi, không phát hiện bài test, hoặc chạy được stub nhưng không hề xác minh provider.

Bài này thuộc chương **Công cụ và môi trường**, trong mô-đun thực hành kiểm thử hợp đồng bằng **Pact, Pact Broker và Spring Cloud Contract**. Mục tiêu là biết chọn đúng dependency, cấu hình Maven hoặc Gradle, phân biệt consumer/provider, xác định bước tạo và phân phối hợp đồng/stub, và tổ chức chúng trong CI/CD. Các đoạn `pom.xml` và `build.gradle.kts` bên dưới là **mẫu cấu hình có chỗ thay phiên bản**; cần chọn phiên bản tương thích với Java, Spring Boot, Spring Cloud và kho artifact của dự án trước khi sử dụng. Bài không ấn định một số phiên bản “mới nhất” vì chúng thay đổi theo thời gian.

## 1. Xác định vai trò trước khi thêm thư viện

Giả sử hệ thống có hai ứng dụng Spring Boot:

```text
customer-web  (consumer)
      |
      | GET /customers/CUS-42
      v
customer-service (provider)
```

`customer-web` cần biết response có `id` và `displayName`. `customer-service` cần chứng minh ứng dụng thực tế trả được những trường đó. Cách chọn dependency khác nhau ở hai hệ công cụ:

| Trường hợp | Mục đích chính | Thành phần cần dùng |
|---|---|---|
| Pact, phía consumer | Chạy mã client với mock server, sinh Pact file | Pact JVM **consumer JUnit 5** |
| Pact, phía provider | Đọc Pact liên quan, gọi provider thật và kiểm tra response | Pact JVM **provider JUnit 5**; tích hợp Spring nếu cần |
| Pact Broker | Lưu hợp đồng, kết quả verification và quan hệ phiên bản | Broker ở ngoài build; cấu hình kết nối, publish qua công cụ/phương thức phù hợp |
| Spring Cloud Contract, phía provider | Từ DSL sinh test xác minh và stub | **SCC verifier** cùng plugin Maven/Gradle |
| Spring Cloud Contract, phía consumer | Dùng stub do provider phát hành | **SCC Stub Runner** trong test |
| Cả hai hệ | Khởi chạy test | JUnit 5 và test runner Maven/Gradle |

**Không bắt buộc mỗi ứng dụng phải cài đồng thời Pact và Spring Cloud Contract.** Hai bộ công cụ là những chiến lược/luồng triển khai khác nhau, dù một tổ chức có thể sử dụng cả hai ở những ranh giới khác nhau.

## 2. Phạm vi dependency: để test nằm ngoài ứng dụng production

Maven và Gradle có tên scope/configuration khác nhau nhưng cùng cần phân biệt:

| Vai trò | Maven | Gradle Java |
|---|---|---|
| Code cần ở runtime của ứng dụng | Scope mặc định/`compile` hoặc `runtime` khi phù hợp | `implementation` hoặc `runtimeOnly` |
| Code chỉ phục vụ kiểm thử | `<scope>test</scope>` | `testImplementation` |
| Thư viện chỉ cần khi chạy test | `<scope>test</scope>` hoặc khai báo phù hợp với vòng đời | `testRuntimeOnly` |
| Công cụ sinh test/stub tại thời điểm build | Plugin trong `<build><plugins>` | Plugin trong `plugins { ... }` |
| Đồng bộ phiên bản các module cùng hệ | `<dependencyManagement>` / BOM | BOM qua `platform(...)` hoặc plugin quản lý dependency |
| Cấu hình runner và vòng đời test | Maven Surefire/Failsafe | Gradle `Test` task, source set/test suite |

Ví dụ, thư viện `au.com.dius.pact.consumer:junit5` dùng để viết consumer contract test nên nằm trong `test`. Không có lý do đưa Pact consumer test API vào file JAR production nếu code ứng dụng không cần nó. Plugin SCC là công cụ build riêng; nó **không** tương đương một dependency cho source code.

Một cấu hình sai hay gặp:

```kotlin
// KHÔNG nên dùng mặc định cho thư viện chỉ phục vụ contract test:
implementation("au.com.dius.pact.consumer:junit5:...")
```

Cách phù hợp hơn:

```kotlin
testImplementation("au.com.dius.pact.consumer:junit5:<PACT_VERSION>")
```

Dấu `<PACT_VERSION>` chỉ là chỗ thay thế khi minh họa, **không phải phiên bản tải được từ Maven Central**. Khi sao chép vào build thực, thay bằng một version đã chọn và không giữ cặp dấu ngoặc góc.

## 3. Chọn phiên bản: Java, Spring Boot, Pact và Spring Cloud

Trước khi thêm dependency, xác định bốn thông tin:

1. **JDK/toolchain:** dự án đang dùng Java nào, và bộ test có chạy cùng Java đó không?
2. **Spring Boot:** phiên bản framework quyết định nhiều thư viện trong dependency graph, JUnit và plugin build.
3. **Spring Cloud release train:** SCC thuộc hệ Spring Cloud, nên dùng release train tương thích với bản Spring Boot của dự án.
4. **Pact JVM:** các artifact `consumer` và `provider` nên dùng **cùng một Pact JVM version** trong cùng build hoặc tập dự án được quản lý thống nhất.

Một cách quản lý:

- Với Spring Boot, tận dụng `spring-boot-starter-parent` hoặc Spring Boot dependency BOM thay vì tự gán lại phiên bản cho mọi thư viện Spring/JUnit.
- Với Spring Cloud Contract, dùng **Spring Cloud BOM** được chọn theo tương thích với Spring Boot, hoặc chỉ định phiên bản SCC phù hợp khi không áp dụng BOM.
- Với Pact JVM, quản lý một biến `pact.version`/`pactVersion` dùng chung cho các module Pact liên quan.
- Giữ version của **plugin** SCC/Pact phù hợp với thư viện mà chúng dùng.
- Với CI, ghi lại phiên bản thực đã resolve; không dựa vào các selector động chưa được kiểm soát.

**Lưu ý:** Nhóm phiên bản của Spring Cloud release train không đồng nghĩa luôn trùng với phiên bản Spring Cloud Contract. Đừng đưa một giá trị bất kỳ vào cả hai biến chỉ vì tên gần giống. Nếu dự án dùng Spring Boot thế hệ mới hơn các ví dụ, cần tham chiếu bảng tương thích của đúng nhánh Spring Boot/Spring Cloud/SCC.

### Quy tắc với placeholder trong các ví dụ

Các giá trị như `REPLACE_WITH_PACT_VERSION`, `REPLACE_WITH_SPRING_BOOT_VERSION`, `REPLACE_WITH_SPRING_CLOUD_TRAIN` và `REPLACE_WITH_SCC_PLUGIN_VERSION` là **placeholder**, phải thay trước khi chạy build. Mục đích của ví dụ là thể hiện nơi khai báo và cách chia vai trò, không khẳng định những version giả là hợp lệ.

## 4. Maven: consumer Pact với JUnit 5

Consumer tạo Pact qua test và chạy HTTP client với mock server. Trong ứng dụng Spring Boot có `pom.xml`, có thể khai báo:

```xml
<properties>
    <java.version>17</java.version>
    <pact.version>REPLACE_WITH_PACT_VERSION</pact.version>
</properties>

<dependencies>
    <!-- Spring Boot parent/BOM quản lý phiên bản test starter -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Consumer contract test với JUnit Jupiter -->
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đây là **trích đoạn** của `pom.xml`: dự án vẫn cần một parent/BOM Spring Boot hợp lệ, các dependency sản phẩm và phiên bản Maven plugin phù hợp. `spring-boot-starter-test` thường mang theo JUnit Jupiter và những thành phần kiểm thử Spring. Nếu dự án không dùng Spring Boot, hãy khai báo test framework và phiên bản JUnit phù hợp một cách tường minh.

Consumer Pact JUnit 5 thường dùng các thành phần như:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "customer-service")
class CustomerContractTest {
    // @Pact tạo tương tác; @Test gọi mã client qua MockServer.
}
```

**Dependency chỉ cho phép biên dịch và chạy test**, chưa tự sinh hợp đồng. Cần có bài test thực sự tạo tương tác và chạy mã consumer. Việc publish Pact lên Broker là một bước riêng trong quy trình.

### Maven Surefire để JUnit 5 được chạy

Maven Surefire chạy unit test và contract test tuân theo quy ước tên lớp/đường dẫn. Với một dự án đã dùng Spring Boot parent, Surefire thường có cấu hình mặc định phù hợp; tuy nhiên cần kiểm tra:

- Bản Surefire hiện tại có hỗ trợ JUnit Platform/Jupiter không?
- Tên lớp `*Test` hoặc quy tắc include của dự án có chọn được contract test không?
- Test có nằm trong `src/test/java` và được biên dịch ở `test` scope không?
- Pipeline có vô tình bật `-DskipTests` hoặc bỏ qua module chứa test không?

Nếu dự án chọn chạy contract test trong giai đoạn `integration-test/verify` qua Maven Failsafe, cần cấu hình Failsafe và cách đặt tên `*IT` tương ứng. Không nên mặc định `mvn test` sẽ chạy test mà nhóm đã cấu hình chỉ cho Failsafe.

## 5. Maven: provider Pact và Spring Boot

Ở provider, thư viện cần hỗ trợ kiểm tra một ứng dụng thực với các tương tác từ Pact. Ví dụ:

```xml
<properties>
    <pact.version>REPLACE_WITH_PACT_VERSION</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Artifact `au.com.dius.pact.provider:junit5spring` dành cho tích hợp JUnit 5 với Spring trong các bản Pact JVM hỗ trợ artifact này; nếu dự án không dùng tích hợp Spring tương ứng, có thể xem artifact `au.com.dius.pact.provider:junit5` phù hợp với kiến trúc test. Chọn artifact dựa trên kiểu test thực, tránh thêm cả hai chỉ vì chúng cùng có “provider” trong tên.

Ví dụ khung provider test:

```java
@Provider("customer-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CustomerProviderContractTest {
    // @BeforeEach thiết lập HttpTestTarget.
    // @State chuẩn bị fixture.
    // @TestTemplate gọi PactVerificationContext.verifyInteraction().
}
```

Để bài test thực sự chạy cần thêm import, target port, state handler, cấu hình Broker và test template, không chỉ chép annotation.

Provider cần kiểm tra:

- Tên `@Provider` khớp đúng provider name trong Pact file.
- Các provider state được khai báo phù hợp với `given(...)` ở consumer.
- Test chạy với application context và URL phù hợp, tránh vô tình gọi một stub.
- Khi có nhiều consumer, provider lấy đúng các Pact liên quan đến phiên bản đang sử dụng.
- Kết quả verification được xuất bản với provider version cụ thể nếu CI dựa vào Broker để quyết định triển khai.

## 6. Gradle Kotlin DSL: consumer Pact

Trong `build.gradle.kts` của consumer, chọn plugin Java hoặc Spring Boot mà dự án sử dụng. Ví dụ dưới chỉ thể hiện phần thiết yếu và giả định `pactVersion` đã được cấu hình qua một property ổn định.

```kotlin
plugins {
    java
    // Bổ sung plugin Spring Boot nếu đây là ứng dụng Spring Boot.
}

val pactVersion: String by project

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation(
        "au.com.dius.pact.consumer:junit5:$pactVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

Khai báo `pactVersion` trong `gradle.properties` hoặc cơ chế version catalog mà dự án đang dùng, ví dụ ý tưởng:

```properties
pactVersion=REPLACE_WITH_PACT_VERSION
```

Nếu dùng Spring Boot plugin/BOM, JUnit Jupiter có thể lấy version từ BOM đó. Trong một dự án Gradle Java thuần **không có BOM**, cần thêm phiên bản JUnit Jupiter hợp lệ và nếu cần thì JUnit Platform launcher/runtime phù hợp. Trích đoạn này vì thế **chưa phải build tự chứa cho mọi dự án Java**.

### Một phiên bản tự chứa hơn với JUnit BOM

Khi không có Spring Boot BOM, có thể khai báo JUnit BOM do dự án chọn:

```kotlin
val junitVersion: String by project
val pactVersion: String by project

dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
    testImplementation("au.com.dius.pact.consumer:junit5:$pactVersion")
}

tasks.test {
    useJUnitPlatform()
}
```

BOM giúp các module JUnit tương thích với nhau. Cả `junitVersion` và `pactVersion` cần được gán giá trị cụ thể đã kiểm tra.

## 7. Gradle Kotlin DSL: provider Pact

Nếu provider là Spring Boot và test dùng tích hợp Spring của Pact JVM, dependency thường có dạng:

```kotlin
val pactVersion: String by project

dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:$pactVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

Mẫu này giả định dự án đã có các plugin/repository/BOM của Spring Boot. Nếu dùng JUnit 5 `@TestTemplate`, test task phải chạy qua JUnit Platform; nếu không, lớp provider verification có thể không được phát hiện.

### Bài test đặt ở đâu?

Đơn giản nhất, đặt trong `src/test/java`. Với dự án lớn, có thể tạo source set hoặc Gradle JVM test suite riêng cho contract tests. Khi tách source set, **`testImplementation` của test suite mặc định không tự động bảo đảm dependency đã có ở source set mới**; cần khai báo inheritance hoặc dependency trong cấu hình riêng và thêm task đó vào vòng đời `check`.

Nếu CI chỉ chạy `./gradlew test` nhưng contract tests nằm trong task `contractTest`, pipeline cần gọi đúng task hoặc cấu hình `check` phụ thuộc vào `contractTest`. Việc tách task chỉ có ích nếu hệ thống build thật sự chạy chúng.

## 8. Maven: Spring Cloud Contract Verifier trên provider

Với Spring Cloud Contract, provider thường lưu các file contract trong nguồn test theo quy ước được plugin hỗ trợ. Build có hai phần riêng:

1. **Verifier dependency** cho việc sinh và chạy test.
2. **Maven plugin** để xử lý các file contract, sinh test/stub và đưa chúng vào vòng đời build.

Ví dụ rút gọn về cấu hình Maven:

```xml
<properties>
    <spring-cloud.version>REPLACE_WITH_SPRING_CLOUD_TRAIN</spring-cloud.version>
    <spring-cloud-contract.version>REPLACE_WITH_SCC_VERSION</spring-cloud-contract.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
                <baseClassForTests>
                    com.example.contract.ContractVerifierBase
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Mẫu trên giả định project đã có parent/BOM Spring Boot phù hợp. `spring-cloud-dependencies` quản lý phiên bản của starter Contract trong nhóm Spring Cloud đã chọn; `spring-cloud-contract-maven-plugin` cần được cấu hình phiên bản tương thích riêng nếu BOM không quản lý plugin. Cần **chọn bộ version tương thích**, thay vì đặt `spring-cloud.version` bằng `spring-cloud-contract.version` cho tiện.

`ContractVerifierBase` là lớp do đội provider tự tạo, thường cấu hình Spring test, MockMvc/RestAssured hoặc HTTP target và dữ liệu kiểm thử. Nó phải tồn tại trong nguồn test với tên đúng như khai báo. Nếu plugin sinh test nhưng base class thiếu hoặc package sai, giai đoạn biên dịch test sẽ lỗi.

### Vòng đời Maven với SCC

Thông thường:

- Plugin phát hiện các file contract và sinh test.
- Test đã sinh được biên dịch/chạy cùng test framework phù hợp.
- Provider phải trả response đáp ứng contract.
- Build có thể tạo và đóng gói stub để consumer sử dụng.

Cần xem thực tế plugin đã gắn các goal vào phase nào; điều đó có thể phụ thuộc phiên bản, `extensions` và cấu hình dự án. **Chạy thành công `mvn package` không có nghĩa mọi hợp đồng đã được xác minh** nếu giai đoạn test bị bỏ qua hoặc plugin sinh test chưa được kích hoạt.

## 9. Gradle Kotlin DSL: Spring Cloud Contract Verifier

Ở provider dùng Gradle Kotlin DSL, SCC cần **plugin build** và **test dependency**. Mẫu khái niệm:

```kotlin
plugins {
    java
    id("org.springframework.cloud.contract") version "REPLACE_WITH_SCC_PLUGIN_VERSION"
}

repositories {
    mavenCentral()
}

val sccVersion: String by project

dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-verifier:$sccVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

Trong ứng dụng Spring Boot thực, còn cần plugin Boot, dependency ứng dụng, JUnit và bộ version Spring Cloud phù hợp. Nếu dự án dùng `io.spring.dependency-management` hoặc BOM qua `platform`, có thể để version của starter được quản lý bởi BOM. Không khai báo đồng thời các cơ chế quản lý version mâu thuẫn.

Plugin SCC tạo task và cấu hình cho các bài test được sinh. Tên task, cú pháp cấu hình `contracts { ... }`, test framework và mode có thể khác theo phiên bản plugin. Trước khi mở rộng cấu hình, hãy thống nhất:

- Thư mục lưu contract (theo convention của plugin hoặc `contractsDslDir` được cấu hình).
- Base class cho generated tests.
- Test mode: MockMvc hay HTTP target khác tùy kiến trúc.
- Phiên bản plugin và starter verifier tương thích.
- Task sinh test, chạy test và tạo stub được đưa vào `check`/pipeline như thế nào.

**Khai báo `testImplementation` đơn lẻ không thay thế việc áp dụng SCC Gradle plugin** nếu mục tiêu là tự động sinh test và stub từ contract DSL.

## 10. Consumer dùng Spring Cloud Contract Stub Runner

Khi provider đã tạo và xuất bản stub, consumer có thể dùng **Stub Runner** trong test để chạy server mô phỏng theo hợp đồng của provider. Maven:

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

Hai mẫu trên giả định **Spring Cloud BOM** hoặc cơ chế tương đương đang quản lý version cho artifact. Nếu không, cần khai báo version SCC tương thích.

Consumer có thể cấu hình `@AutoConfigureStubRunner` hoặc property tương ứng để lấy stub từ repository nội bộ/theo phiên bản, rồi hướng mã HTTP client tới port stub khi chạy test.

Điểm cần phân biệt:

- Stub Runner chạy **bản mô phỏng** được đóng gói từ contract, giúp consumer phát triển và kiểm tra cách gửi request/đọc response.
- Test consumer với stub **không kiểm tra provider thật**.
- Provider phải chạy các test sinh từ contract trên ứng dụng thực.
- Consumer phải lấy đúng **stub version** theo thỏa thuận; dùng stub mới nhất động một cách thiếu kiểm soát dễ khiến test không lặp lại.

Ví dụ artifact stub trong một hệ thống sử dụng Maven repository có thể có `classifier = stubs`. Cách đặt version, group/artifact, classifier và repository URL phải thống nhất giữa provider, consumer và cơ chế publish artifact của tổ chức.

## 11. Tách plugin khỏi library và tránh trùng trách nhiệm

Một số nhóm thấy cả “`pact` plugin”, “`pact` JUnit dependency” hoặc “`spring-cloud-contract` plugin” nên nghĩ phải thêm tất cả vào mọi module. Cần phân biệt:

| Thành phần | Nó làm gì | Có cần ở mọi module? |
|---|---|---|
| Pact consumer JUnit 5 library | Định nghĩa/run consumer contract tests | Chỉ module consumer viết Pact tests |
| Pact provider JUnit 5/Spring library | Verify provider với Pact | Chỉ module provider verify |
| Pact Gradle/Maven/CLI publishing capability | Publish, verify hoặc hỗ trợ vận hành hợp đồng tùy công cụ | Tùy cách tổ chức pipeline |
| Pact Broker server | Lưu và liên kết hợp đồng/verification giữa phiên bản | Dịch vụ dùng chung, không phải dependency của ứng dụng |
| SCC verifier starter | Hỗ trợ sinh/chạy provider contract tests | Provider chạy SCC verification |
| SCC Maven/Gradle plugin | Đọc contract DSL, sinh test/stub | Provider cần generator |
| SCC Stub Runner | Chạy stub trong consumer tests | Consumer dùng SCC stubs |

Không có “dependency duy nhất” tự động lo toàn bộ contract testing, publish Broker, chọn hợp đồng theo môi trường và bảo đảm triển khai an toàn. Đó là một **quy trình liên kết nhiều bước**, trong đó cấu hình build là điều kiện đầu tiên.

## 12. Quản lý version bằng BOM và version catalog

### Maven BOM

BOM nhập trong `dependencyManagement` có thể quản lý version các artifact thuộc hệ sinh thái đó. Ví dụ Spring Boot BOM quản lý nhiều thư viện dùng trong Spring, Spring Cloud BOM quản lý một số artifact Spring Cloud.

Nhưng BOM không nhất thiết quản lý **phiên bản mọi Maven plugin** hoặc các dependency bên ngoài như Pact. Với plugin cần có version, hãy khai báo trong `<build><plugins>` hoặc cơ chế quản lý plugin tương ứng.

### Gradle version catalog

Với Gradle, một version catalog (thường là `gradle/libs.versions.toml`) giúp tập trung tọa độ và version. Ví dụ chỉ mang tính minh họa, không phải file cần tạo thêm trong bài này:

```toml
[versions]
pact = "REPLACE_WITH_PACT_VERSION"
scc = "REPLACE_WITH_SCC_VERSION"

[libraries]
pact-consumer-junit5 = {
  module = "au.com.dius.pact.consumer:junit5",
  version.ref = "pact"
}
pact-provider-junit5spring = {
  module = "au.com.dius.pact.provider:junit5spring",
  version.ref = "pact"
}
scc-verifier = {
  module = "org.springframework.cloud:spring-cloud-starter-contract-verifier",
  version.ref = "scc"
}

[plugins]
spring-cloud-contract = {
  id = "org.springframework.cloud.contract",
  version.ref = "scc"
}
```

Khi dùng catalog trong `build.gradle.kts`:

```kotlin
dependencies {
    testImplementation(libs.pact.consumer.junit5)
}
```

Tên accessor được Gradle tạo từ alias trong catalog; dự án dùng dấu nối/nhóm khác có thể nhận accessor khác. Version catalog tập trung việc khai báo **phiên bản mong muốn**, nhưng vẫn cần xem graph dependencies thực tế và tương thích framework.

### Dynamic version và snapshot

`1.+`, `latest.release` hoặc các snapshot thay đổi liên tục có thể gây build không lặp lại: hôm nay test pass, ngày mai cùng commit resolve bản khác. Trong CI phục vụ quyết định triển khai, ưu tiên:

- Version đã chốt hoặc version catalog được review.
- Khóa dependency/verification metadata khi quy trình đòi tính tái lập.
- Nâng version theo pull request có kiểm thử, không “tự động trôi” trong build sản xuất.
- Nếu buộc dùng snapshot ở nhánh phát triển, không nhầm kết quả đó với bằng chứng release chính thức.

## 13. Cấu hình repository và bảo vệ thông tin truy cập

Thư viện công khai thường được tải từ Maven Central. Tuy nhiên, dự án có thể sử dụng **repository/proxy nội bộ** hoặc kho artifact riêng cho stub. Trong Maven, cấu hình `settings.xml`, mirror và credentials thường được tổ chức ở môi trường build. Trong Gradle, repository có thể khai báo trong `repositories` hoặc cấu hình tập trung.

Ví dụ Gradle Kotlin DSL cho repository có credential từ môi trường (chỉ minh họa):

```kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/maven")
        credentials {
            username = providers.environmentVariable("REPO_USER").orNull
            password = providers.environmentVariable("REPO_TOKEN").orNull
        }
    }
}
```

Không đặt token vào `build.gradle.kts`, `pom.xml` hay tệp contract được commit. Dùng secret store của CI hoặc cơ chế quản lý credential hiện có. Cấu hình repository để lấy dependency **khác** với cấu hình Pact Broker để publish/verifier kết quả hợp đồng.

| Nguồn kết nối | Chứa gì | Điểm bảo mật |
|---|---|---|
| Maven Central/proxy | JAR, POM, plugin | Kiểm soát repository và nguồn artifact |
| Artifact repository nội bộ | SCC stubs và các artifact nội bộ | Credentials đọc/ghi riêng |
| Pact Broker | Pact file, pacticipant version, kết quả verification | Broker URL, token, quyền publish/verify |
| CI secrets | Token và khóa triển khai | Không đưa secrets vào code, log hoặc artifact |

## 14. Chạy test trong Maven/Gradle: hiểu đúng từng phase

Các lệnh minh họa cho **người học chạy trong dự án có cấu hình hoàn chỉnh**, không phải quy trình được thực thi khi biên soạn bài này:

```bash
# Maven: chạy unit test và contract tests được Surefire chọn
./mvnw test

# Maven: gồm các phase đến verify, có thể có Failsafe
./mvnw verify

# Gradle: chạy task test
./gradlew test

# Gradle: chạy kiểm tra thuộc vòng đời check
./gradlew check
```

Cần đặt đúng câu hỏi sau khi chạy:

- Lệnh có exit code `0` vì **test đã pass**, hay vì không tìm thấy test nào?
- Có bao nhiêu consumer interaction được ghi thành Pact file?
- Provider verification đã thực sự chạy với provider thật chưa?
- SCC đã sinh test từ DSL và các test sinh ra có được thực thi chưa?
- Có bước publish Pact, verification hoặc stub chưa? Bước publish có thể nằm ngoài `test`/`check`.
- CI có đang chạy đúng profile, task và các module của monorepo không?

Bằng chứng đáng tin hơn một log “BUILD SUCCESS” là kết quả thực thi có số test, tên test, phiên bản ứng dụng, hợp đồng liên quan và trạng thái publish khi được yêu cầu.

## 15. Ví dụ nhỏ: cùng một consumer, hai kiểu công cụ

Tình huống `customer-web` gọi `customer-service`:

```http
GET /customers/CUS-42 HTTP/1.1
Accept: application/json
```

Response:

```json
{
  "id": "CUS-42",
  "displayName": "An Nguyen"
}
```

### Nếu dùng Pact

- `customer-web` khai báo Pact consumer test, mock server và matching rules.
- Build consumer cần `au.com.dius.pact.consumer:junit5` ở test scope/configuration.
- Test chạy và tạo Pact file; pipeline publish lên Pact Broker cùng consumer version.
- `customer-service` cần `au.com.dius.pact.provider:junit5spring` (nếu chạy Spring JUnit 5) để verify ứng dụng thật.
- Provider state chuẩn bị `CUS-42`, pipeline publish verification theo provider version.
- Các bên kiểm tra khả năng triển khai của tổ hợp version qua quy trình Broker.

### Nếu dùng Spring Cloud Contract

- Hai bên thống nhất contract DSL (có thể đặt trong repository provider).
- `customer-service` dùng SCC verifier và plugin để sinh test và stub.
- Provider chạy generated tests trên ứng dụng Spring thật rồi đóng gói/phát hành stub.
- `customer-web` dùng SCC Stub Runner test dependency để lấy phiên bản stub phù hợp và chạy client test.
- Pipeline phải xác định rõ version contract/stub và bằng chứng provider test, vì việc tiêu thụ stub không tự chứng minh triển khai provider đã đúng.

Cả hai hướng đều cần cô lập dữ liệu và xác minh tính tương thích. Việc chọn dependency đúng **chỉ mở đường cho kiểm thử**, còn code test, state và pipeline mới tạo ra kết quả.

## 16. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Không nhận ra annotation `@Pact` | Thiếu Pact consumer JUnit 5 dependency hoặc sai scope | Kiểm tra dependency và import test |
| Không nhận ra `@Provider`/`@PactBroker` | Thiếu Pact provider dependency | Dùng artifact provider phù hợp JUnit 5/Spring |
| JUnit test không chạy | Test runner chưa dùng JUnit Platform, sai tên test/task | Kiểm tra Surefire/Gradle `useJUnitPlatform()` |
| Build pass nhưng không sinh Pact file | Không có test Pact thực sự chạy, cấu hình/đường dẫn output sai | Xem báo cáo test và artifact Pact đầu ra |
| Provider verification gọi nhầm stub | Target URL/port sai | Kiểm tra `HttpTestTarget` và môi trường chạy |
| Provider state không được gọi | Tên `given` và `@State` không khớp, hoặc state handler không được đăng ký | Đối chiếu interaction/state |
| Không kết nối được Pact Broker | Sai URL, token hoặc quyền | Kiểm tra CI secret và cấu hình Broker |
| Pact/verification publish không thấy trong Broker | Chỉ thêm test library nhưng không cấu hình publish | Thêm bước publish có version rõ ràng |
| SCC DSL có mà không sinh test | Plugin chưa áp dụng/không chạy, thư mục contract sai | Kiểm tra plugin, task và input |
| Generated SCC test lỗi thiếu base class | `baseClassForTests` sai tên/package | Tạo đúng test base, cấu hình phù hợp |
| Consumer không tải được SCC stub | Sai artifact coordinates, classifier, repository hoặc version | Kiểm tra thông tin phát hành và Stub Runner |
| `NoSuchMethodError`/`ClassNotFoundException` | Xung đột phiên bản JUnit, Spring, Pact hoặc thư viện transitive | Kiểm tra dependency graph, BOM và dependency constraints |
| Build CI dùng bản khác local | Dynamic version/cache/repository khác nhau | Khóa version và chuẩn hóa môi trường build |
| Contract test chạy ở task riêng nhưng CI không gọi | Task `contractTest` chưa gắn vào `check`/pipeline | Kết nối lifecycle hoặc thêm bước CI riêng |

### Vì sao không nên “sửa” bằng cách xóa ngẫu nhiên các dependency?

Khi có xung đột, có thể temptation dùng `exclude` với nhiều transitive dependency cho build xanh. Cách đó dễ gây lỗi runtime trong test. Nên xác định **đường dẫn dependency thực sự gây xung đột**, chọn phiên bản phù hợp với BOM/plugin và chỉ exclude có lý do đã kiểm chứng.

Trong Maven, dependency tree giúp kiểm tra version đã được chọn. Trong Gradle, dependency insight và dependency report giúp nhìn dependency graph. Chỉ dùng các công cụ đó trong dự án đang làm việc với quyền phù hợp; bản thân file bài học này không cần chạy build.

## 17. Mô hình CI/CD mẫu với các bước rõ trách nhiệm

```mermaid
flowchart TD
    A["Commit consumer"] --> B["Build + consumer contract test"]
    B --> C["Publish Pact + consumer version"]
    C --> D["Pact Broker"]
    E["Commit provider"] --> F["Build + provider verification"]
    D --> F
    F --> G["Publish verification + provider version"]
    G --> D
    D --> H["Kiểm tra khả năng deploy"]
    H --> I{"Tổ hợp version tương thích?"}
    I -->|Có| J["Tiếp tục quy trình release"]
    I -->|Không hoặc thiếu bằng chứng| K["Sửa và xác minh lại"]
```

Trong quy trình SCC, đường đi thường là:

```text
Provider DSL contract
        |
        v
SCC plugin sinh provider tests + stubs
        |
        +--> Provider tests chạy trên ứng dụng thật
        |
        +--> Publish versioned stub artifact
                    |
                    v
            Consumer Stub Runner test
```

Một số nguyên tắc:

- Không đánh dấu deploy an toàn khi **chưa có verification** cho phiên bản cần triển khai.
- Không dùng consumer test với mock/stub để thay thế provider verification.
- Không đưa token Broker hoặc repository vào commit.
- Không giả định vì đã thêm dependency nên publish tự xảy ra.
- Không tin vào một version động thay cho commit/version đã kiểm chứng.
- Nếu chia pipeline thành nhiều job, giữ được định danh build và artifact giữa các job.

## 18. Bài tập thực hành: chọn dependency đúng

Dự án có ba module:

- `web-client` gọi API khách hàng và muốn dùng Pact.
- `customer-service` là provider Spring Boot, sẽ verify các Pact của `web-client`.
- `payment-service` là provider Spring Boot khác, dùng Spring Cloud Contract và phát hành stubs cho `checkout-service`.

Hãy chọn thành phần nên được khai báo cho từng module trước khi xem đáp án.

| Module | Dependency/plugin gợi ý | Lý do |
|---|---|---|
| `web-client` | `au.com.dius.pact.consumer:junit5` ở test scope | Sinh interaction và chạy consumer Pact tests |
| `customer-service` | `au.com.dius.pact.provider:junit5spring` ở test scope | Provider verification trong Spring/JUnit 5 |
| `payment-service` | SCC verifier test dependency + SCC build plugin | Sinh/chạy provider tests và đóng gói stub |
| `checkout-service` | SCC Stub Runner ở test scope | Chạy kiểm thử với stub `payment-service` |
| Pipeline Pact | Tool publish Pact và verification + Broker config | Liên kết bằng chứng với version |
| Pipeline SCC | Build/publish stub artifact và version thống nhất | Consumer có thể lấy đúng stub |

Câu hỏi mở rộng:

1. Nếu `web-client` thêm Pact JUnit 5 library nhưng quên `useJUnitPlatform()` ở Gradle, rủi ro gì? **Bài test có thể không được phát hiện/chạy**, tùy cấu hình runner.
2. Nếu `payment-service` có SCC verifier nhưng không áp dụng plugin generator, điều gì có thể thiếu? **Generated tests/stubs** từ DSL có thể không được tạo.
3. Nếu consumer luôn tải stub version mới nhất, test có tái lập tốt không? **Không chắc**, vì artifact có thể thay đổi giữa hai lần build.
4. Nếu Pact provider verification pass nhưng kết quả không được publish kèm provider version, Broker có đánh giá đầy đủ tổ hợp version không? **Không**; thiếu mối liên hệ verification với phiên bản cụ thể.
5. Khi đổi một field JSON mà không đổi `pom.xml`, contract testing có tự phát hiện không? **Chỉ khi test và matching rules có bao phủ field đó và được thực thi**. Dependency đúng không thay thế việc thiết kế hợp đồng đúng.

## 19. Checklist trước khi mở PR cấu hình Maven/Gradle

- [ ] Đã xác định rõ module đóng vai **consumer**, **provider** hoặc cả hai ở từng tương tác.
- [ ] Chọn Pact hoặc SCC theo quy trình dự án; chỉ thêm những module cần dùng.
- [ ] Các thư viện contract test nằm trong `test` scope/`testImplementation` thay vì production runtime nếu không có nhu cầu runtime.
- [ ] SCC build plugin được khai báo riêng với SCC verifier starter.
- [ ] Nếu dùng Spring, phiên bản JDK, Spring Boot, Spring Cloud và SCC phù hợp.
- [ ] Các module Pact JVM liên quan dùng version được quản lý nhất quán.
- [ ] JUnit Platform/Surefire/Failsafe/Gradle test tasks thực sự phát hiện và chạy hợp đồng.
- [ ] Base class, provider state và target URL/port của test provider được cấu hình đúng.
- [ ] Có kế hoạch publish Pact + verification hoặc SCC stubs theo **version xác định**.
- [ ] Repository và Pact Broker credentials lấy từ nguồn bảo mật của môi trường.
- [ ] Pipeline kiểm tra số test và bằng chứng verification thay vì chỉ dựa vào “BUILD SUCCESS”.
- [ ] Các quyết định release dựa trên tổ hợp version được kiểm chứng; tránh cấu hình dynamic version không có kiểm soát.

**Ghi nhớ:** Trong contract testing Java/Spring, **Maven/Gradle quyết định thư viện và bước sinh/chạy kiểm thử**, không tự quyết định ý nghĩa hay tính đúng đắn của hợp đồng. Pact consumer dependency giúp tạo tương tác, Pact provider dependency giúp xác minh triển khai, Pact Broker liên kết hợp đồng và kết quả với phiên bản. Spring Cloud Contract cần sự phối hợp giữa verifier, plugin sinh test/stub và Stub Runner. Khi khai báo đúng scope, quản lý phiên bản nhất quán và nối các test vào CI/CD, nhóm mới có nền tảng đáng tin để phát hiện thay đổi phá vỡ tích hợp.
