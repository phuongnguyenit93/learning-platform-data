# Tách kiểm thử contract thành task hoặc test suite trong Gradle

Một dự án Spring Boot có thể chạy unit tests trong vài giây, nhưng Pact consumer tests, Pact provider verification và Spring Cloud Contract generated tests có thể cần khởi tạo Spring context, database test, stub server hoặc gọi Pact Broker. Nếu tất cả đều nằm trong một task test, mỗi lần sửa một service nhỏ cũng phải chờ toàn bộ contract suite; ngược lại, nếu tách task mà không quản lý dependency và CI rõ ràng, có thể xảy ra tình huống unit tests xanh nhưng contract tests không bao giờ chạy.

Gradle cho phép tổ chức kiểm thử hợp đồng theo nhiều mức: dùng JUnit tags/filter trong cùng source set, tạo task Test riêng dùng lại test classes, hoặc tạo source set/test suite riêng để cô lập dependencies, classpath và lifecycle. Chọn mức tách dựa trên chi phí chạy, dependency, môi trường cần thiết và cách CI muốn điều phối.

Bài thuộc chương **CI/CD** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi thực hành là contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract: consumer interaction tests, provider verification, generated tests/stubs, quản lý version hợp đồng và đưa các kiểm tra vào pipeline.

**Mục tiêu:** thiết kế Gradle task/test suite sao cho có thể chạy riêng unit tests, Pact consumer tests, Pact provider tests và SCC provider tests; hiểu task graph, dependencies, reports, test selection và cách CI gọi đúng gate. Tách task không làm thay đổi ý nghĩa hợp đồng: mỗi suite vẫn phải kiểm tra interaction thực sự cần bảo vệ.

## 1. Vì sao nên tách contract tests khỏi unit tests?

Một build thường có nhiều loại kiểm thử với đặc tính khác nhau:

| Loại kiểm thử | Phạm vi | Chi phí điển hình | Môi trường |
|---|---|---|---|
| Unit test | Một class/component, mock dependency | Thấp | JVM |
| Slice test | Một phần Spring như MVC/JPA | Trung bình | Spring test context |
| Pact consumer test | HTTP client production với Pact mock server | Trung bình | JVM, mock server |
| Pact provider verification | Provider application xử lý pact interactions | Trung bình/cao | Spring context, fixtures, DB/test doubles |
| SCC generated provider test | Provider đáp ứng contract source | Trung bình/cao | Spring/HTTP target và test data |
| End-to-end | Nhiều service thực | Cao | Environment tích hợp |

Nếu mọi loại đều chạy trong task test, developer khó chọn nhanh lớp kiểm tra phù hợp. Nếu tách riêng, pipeline có thể:

- Chạy unit tests ở mọi commit để phản hồi nhanh.
- Chạy consumer contract tests khi client adapter hoặc interaction thay đổi.
- Chạy provider verification khi provider, contract hoặc dependency liên quan thay đổi.
- Chạy deployment compatibility gate trước release.
- Lưu report theo từng suite để xác định failure thuộc phía nào.

Tuy nhiên, **tách task không có nghĩa bỏ contract tests khỏi release gate**. Nếu task chỉ chạy khi developer tự nhớ, CI có thể publish artifact chưa được xác minh.

## 2. Ba mức tổ chức trong Gradle

| Mức | Cách tổ chức | Khi phù hợp |
|---|---|---|
| 1. Filter test | Một source set, task chọn JUnit tags hoặc class patterns | Dependencies gần giống nhau, cần tách thời gian chạy |
| 2. Task Test riêng | Một source set, nhiều Gradle Test tasks chạy các nhóm test khác nhau | Muốn lệnh CI/report riêng nhưng vẫn chia sẻ classpath |
| 3. Source set/test suite riêng | Source set có source directory, configurations, compile/runtime classpath riêng | Contract tests cần dependencies, fixtures hoặc lifecycle khác |

Bắt đầu từ mức đơn giản đáp ứng được nhu cầu. Không cần tạo nhiều source sets nếu chỉ cần chạy tag pact-consumer riêng. Ngược lại, nếu provider verification cần database/test runtime dependencies lớn mà unit tests không cần, source set riêng có thể giúp build graph rõ ràng hơn.

## 3. Gradle task và source set khác nhau thế nào?

**Source set** mô tả một nhóm source code và resources cần compile, cùng compile/runtime classpaths của nó. Ví dụ:

- src/main/java: application code.
- src/test/java: unit/integration tests mặc định.
- src/contractTest/java: contract tests trong source set riêng.

**Task** là một hành động trong build graph. Task kiểu Test chạy các compiled test classes trên test runtime classpath, áp dụng framework và xuất reports.

Do đó:

- Một source set có thể được chạy bởi nhiều Test tasks với filters khác nhau.
- Một Test task không bắt buộc phải dùng source set tên test.
- Một source set riêng không tự đảm bảo test sẽ được chạy; phải có task và wiring rõ.
- Một task có thể phụ thuộc compile/test classes tasks của source set đó.

```mermaid
flowchart TD
    A[Source set: contractTest] --> B[compileContractTestJava]
    A --> C[processContractTestResources]
    B --> D[contractTestClasses]
    C --> D
    D --> E[Test task: contractTest]
    E --> F[JUnit / Pact / SCC verification]
    F --> G[Test reports]
```

Tên task compile/classes được Gradle Java plugin tạo theo source set. Test task chạy suite thường được nhóm đăng ký riêng bằng tasks.register với kiểu Test.

## 4. Mức 1: dùng JUnit tags để lọc nhóm contract tests

Nếu contract tests đang nằm trong src/test/java và dùng cùng dependencies với unit tests, JUnit 5 tags là cách đơn giản.

Ví dụ consumer test:

```java
@Tag("pact-consumer")
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {
    // Consumer interactions và test gọi HTTP client thật.
}
```

Provider verification:

```java
@Tag("pact-provider")
@Provider("pricing-service")
class PricingProviderPactTest {
    // Provider states, target và verification context.
}
```

SCC generated tests có thể được phân loại riêng nếu cách sinh test/plugin của dự án hỗ trợ gắn tag hoặc chọn class patterns. Không sửa trực tiếp file generated chỉ để thêm tag; thay đổi phải đi qua contract source, base class hoặc plugin configuration được hỗ trợ.

Gradle Kotlin DSL:

```kotlin
tasks.register<Test>("pactConsumerTest") {
    description = "Run Pact consumer contract tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-consumer")
    }

    shouldRunAfter(tasks.named("test"))
}

tasks.register<Test>("pactProviderTest") {
    description = "Run Pact provider verification tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-provider")
    }

    shouldRunAfter(tasks.named("pactConsumerTest"))
}
```

Hai task trên dùng cùng source set mặc định test và cùng test runtime classpath. includeTags giới hạn test được chạy. shouldRunAfter chỉ sắp xếp thứ tự khi cả hai task cùng có mặt trong graph; nó **không tự làm task này phụ thuộc task kia**.

### 4.1. Chạy từng nhóm

```bash
./gradlew test
./gradlew pactConsumerTest
./gradlew pactProviderTest
```

Mỗi lệnh chỉ gọi task tương ứng. Nếu muốn chạy nhiều task cùng lượt:

```bash
./gradlew test pactConsumerTest pactProviderTest
```

Gradle sẽ xây dựng task graph và áp dụng ordering constraints. Nếu provider verification cần consumer publish trước, phải khai báo dependency/orchestration rõ ràng trong CI; chỉ dùng shouldRunAfter không bảo đảm publish pact đã xảy ra.

### 4.2. Khi nào tags là đủ?

Tags phù hợp khi:

- Cùng một phiên bản JUnit và test runtime.
- Dependencies của consumer/provider gần như giống nhau.
- Chỉ cần chọn nhóm test, không cần compile isolation.
- Không cần source/resources riêng.
- CI muốn báo cáo từng nhóm độc lập.

Nếu tất cả tests đều cần khởi động Spring context và tải cùng bộ dependency nặng, tags không giảm đáng kể compile/runtime classpath. Khi đó source set riêng có thể hợp lý hơn.

## 5. Mức 2: đăng ký nhiều Test tasks trên cùng source set

Có thể có task contractTest chạy toàn bộ contract tests và hai task chuyên biệt chạy theo tag. Ví dụ:

```kotlin
val contractTests = tasks.register<Test>("contractTest") {
    description = "Run all contract tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("contract")
    }
}

val pactConsumerTests = tasks.register<Test>("pactConsumerTest") {
    description = "Run Pact consumer tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-consumer")
    }
}

val pactProviderTests = tasks.register<Test>("pactProviderTest") {
    description = "Run Pact provider verification"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-provider")
    }
}
```

Ví dụ giả định test được gắn cả tag contract và tag con phù hợp. Nếu task contractTest chạy toàn bộ contract tests, còn hai task chuyên biệt cũng chạy lại một phần tests, việc gọi cả ba sẽ **thực thi lặp**. Chọn một mô hình điều phối rõ:

- Dùng một task tổng contractTest để chạy tất cả.
- Hoặc chỉ gọi các task chuyên biệt.
- Hoặc tạo aggregate task chỉ phụ thuộc các task chuyên biệt, không đăng ký một Test task khác chạy cùng tests.

### 5.1. Aggregate task không tự chạy test

Một task gom nhóm có thể dùng verification group hoặc group tùy convention. Nếu aggregate task chỉ là lifecycle task, nó cần dependsOn tới các Test tasks:

```kotlin
val contractVerification = tasks.register("contractVerification") {
    group = "verification"
    description = "Run all contract verification suites"

    dependsOn(
        pactConsumerTests,
        pactProviderTests
    )
}
```

Aggregate task chỉ điều phối. Nó không có test classes riêng và không xuất report riêng; reports thuộc về các task con.

### 5.2. Tránh phụ thuộc ngược và task cycle

Không cấu hình:

- pactConsumerTest dependsOn contractVerification.
- contractVerification dependsOn pactConsumerTest.

Quan hệ đó tạo cycle. Chỉ aggregate task phụ thuộc các task con; task con không phụ thuộc aggregate. Gradle cần một DAG (directed acyclic graph) để lập lịch.

## 6. Mức 3: tạo source set riêng cho contract tests

Khi contract suite cần classpath hoặc resources riêng, tạo source set contractTest.

Ví dụ Kotlin DSL trong build.gradle.kts:

```kotlin
plugins {
    java
}

val contractTestSourceSet = sourceSets.create("contractTest") {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[
    contractTestSourceSet.implementationConfigurationName
].extendsFrom(
    configurations.testImplementation.get()
)

configurations[
    contractTestSourceSet.runtimeOnlyConfigurationName
].extendsFrom(
    configurations.testRuntimeOnly.get()
)

dependencies {
    add(
        contractTestSourceSet.implementationConfigurationName,
        "org.junit.jupiter:junit-jupiter"
    )
    add(
        contractTestSourceSet.implementationConfigurationName,
        "au.com.dius.pact.consumer:junit5:<pact-version>"
    )
}

val contractTest = tasks.register<Test>("contractTest") {
    description = "Run isolated contract tests"
    group = "verification"

    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.named("test"))
}
```

Đây là cấu hình nền minh họa cho Gradle Java plugin và Kotlin DSL. Dependency coordinates phải khớp Pact JVM modules/versions mà dự án sử dụng. Nếu suite chỉ chạy consumer tests, chọn consumer dependency; nếu chạy provider verification, chọn provider module tương ứng. Không đưa cả hai module vào chỉ vì tiện nếu không cần.

Source set tạo các configurations như contractTestImplementation, contractTestCompileOnly và contractTestRuntimeOnly, cùng compile/resources tasks. Cấu hình extends từ testImplementation và testRuntimeOnly giúp tái sử dụng dependencies test phổ biến; các dependency đặc thù được thêm riêng.

### 6.1. Source directories

Với source set contractTest, Gradle mặc định tìm:

```text
src/
  main/
    java/
    resources/
  test/
    java/
    resources/
  contractTest/
    java/
    resources/
```

Có thể chia package theo vai trò:

```text
src/contractTest/java/
  com/example/checkout/contract/
    consumer/
      PricingClientPactTest.java
    provider/
      PricingProviderPactTest.java
    scc/
      GeneratedContractSupport.java

src/contractTest/resources/
  contracts/
  fixtures/
```

Không bắt buộc phải dùng đúng cấu trúc này. Điều quan trọng là source set có phạm vi rõ, không đưa generated source vào thư mục source thủ công hoặc commit output build không cần thiết.

### 6.2. Vì sao phải cấu hình classpath?

Nếu custom source set không có application classes hoặc test runtime dependencies, test có thể compile fail hoặc không tìm thấy Spring/Pact/JUnit khi chạy.

- compileClasspath phải chứa application outputs và compile dependencies cần thiết.
- runtimeClasspath phải chứa compiled test output, application output và runtime dependencies.
- Test task phải dùng đúng testClassesDirs và classpath của source set.
- Dependencies dùng chung có thể kế thừa từ test configurations.
- Dependencies chỉ dành cho Pact provider hoặc database fixture nên được thêm vào contract configurations.

Đừng chỉ tạo task tên contractTest rồi trỏ nó vào testClassesDirs của unit test; khi đó bạn mới đổi tên task, chưa cô lập suite.

## 7. Tách Pact consumer và provider thành hai source sets khi cần

Trong module contract testing, consumer và provider có thể cần dependency khác nhau:

| Suite | Vai trò | Dependencies đặc thù |
|---|---|---|
| Pact consumer | Sinh pact từ client interactions | Pact consumer JUnit 5, HTTP client, mock target |
| Pact provider | Verify pact với ứng dụng provider | Pact provider JUnit 5, Spring Boot test, fixture/database |
| SCC provider | Generated tests từ contract DSL | Spring Cloud Contract plugin và generated test support |
| SCC consumer | Dùng stub artifact | Stub Runner và test client |

Nếu một source set chung khiến consumer module kéo theo database/provider dependencies, hãy tạo source sets riêng như pactConsumerTest và pactProviderTest. Mỗi source set cần task tương ứng và dependency rõ ràng.

Mẫu tạo task có thể trừu tượng hóa bằng helper, nhưng đừng xây abstraction phức tạp trước khi có ít nhất hai suite thật sự dùng chung cấu trúc. Gradle build script cũng là code cần dễ đọc và dễ sửa.

### 7.1. Một task trên mỗi source set

Ví dụ khái niệm:

```kotlin
fun registerContractTestTask(
    taskName: String,
    sourceSet: SourceSet
) = tasks.register<Test>(taskName) {
    group = "verification"
    testClassesDirs = sourceSet.output.classesDirs
    classpath = sourceSet.runtimeClasspath
    useJUnitPlatform()
}

val pactConsumerTestSource = sourceSets.create("pactConsumerTest")
val pactProviderTestSource = sourceSets.create("pactProviderTest")

val pactConsumerTest = registerContractTestTask(
    "pactConsumerTest",
    pactConsumerTestSource
)

val pactProviderTest = registerContractTestTask(
    "pactProviderTest",
    pactProviderTestSource
)
```

Đây là skeleton minh họa; phải thêm compile classpath, configuration inheritance và dependencies cho từng source set như phần trước. Tên source set và tên Test task có thể trùng chuỗi mà không có nghĩa Gradle tự hiểu chúng là cùng một đối tượng.

### 7.2. Chia source set có chi phí

Mỗi source set thêm compile task, configurations và lifecycle cần duy trì. Nếu chỉ có vài contract tests, việc tạo ba source sets có thể làm build script khó hiểu hơn lợi ích thu được. Bắt đầu bằng tags hoặc một source set riêng; chỉ tách nhỏ khi có nhu cầu classpath, fixture hoặc execution isolation thật.

## 8. Dùng Gradle JVM Test Suite plugin như một lựa chọn

Gradle có JVM Test Suite model để khai báo test suites và target thay vì tự lắp mọi source set/task. Cách này hữu ích khi dự án dùng Gradle version hỗ trợ API phù hợp và muốn quản lý suite qua mô hình testing thống nhất.

Ví dụ định hướng:

```kotlin
testing {
    suites {
        val contractTest by registering(JvmTestSuite::class) {
            useJUnitJupiter()

            dependencies {
                implementation(project())
                implementation("au.com.dius.pact.consumer:junit5:<pact-version>")
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}
```

Đây là ví dụ minh họa API Test Suites; cần kiểm tra Gradle version, imports, plugin Java và cách khai báo dependencies của project. Không trộn lẫn cú pháp Test Suite DSL với custom source set nếu chưa hiểu source/dependency model mà plugin tạo.

### 8.1. Chọn Test Suite hay custom source set?

| Tiêu chí | JVM Test Suite | Custom source set + Test task |
|---|---|---|
| Khai báo suite | DSL có cấu trúc | Tự khai báo source set/configuration/task |
| Tùy biến classpath | Theo model suite/dependencies | Chủ động trực tiếp |
| Nhiều task filter trong một suite | Có thể cần cấu hình thêm | Dễ đăng ký nhiều Test tasks |
| Gradle compatibility | Phụ thuộc Gradle API version | Mô hình Java plugin phổ biến, linh hoạt |
| Độ rõ ràng | Tốt khi dự án dùng sẵn Test Suites | Tốt khi cần kiểm soát chi tiết |

Không có lựa chọn tốt nhất cho mọi repository. Giữ cùng một cách tổ chức trong module để developer không phải học nhiều mô hình song song.

## 9. Phân chia Pact consumer và Pact provider bằng JUnit tags

Ngay cả khi dùng source set riêng, tags vẫn hữu ích để chọn một tập nhỏ trong suite.

Ví dụ:

```java
@Tag("pact-consumer")
class PricingClientPactTest {
    // Sinh Pact từ hành vi consumer.
}

@Tag("pact-provider")
class PricingProviderPactVerificationTest {
    // Verify provider với Pact được lấy từ Broker.
}

@Tag("scc-provider")
class PricingGeneratedContractSupportTest {
    // Test support/helper nếu dự án có test thủ công cho SCC.
}
```

Một task filter:

```kotlin
tasks.register<Test>("pactConsumerTest") {
    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("pact-consumer")
    }
}
```

Có thể tạo task tương tự cho pact-provider. Khi dùng tags, hãy thống nhất naming convention và bảo đảm generated tests được chọn đúng. Nếu SCC plugin sinh test class mà không gắn tag theo ý muốn, dùng source set/task integration được plugin hỗ trợ hoặc test class patterns; không sửa generated source sau mỗi lần generate.

## 10. Tách task không đồng nghĩa tự động publish Pact

Pact consumer test có thể sinh file pact. Publish lên Pact Broker là một bước khác, cần chạy sau khi consumer test thành công và dùng đúng consumer application version/branch.

Task graph minh họa:

```mermaid
flowchart TD
    A[compilePactConsumerTest] --> B[pactConsumerTest]
    B --> C{Consumer tests pass?}
    C -->|No| X[Stop: do not publish]
    C -->|Yes| D[publishPact]
    D --> E[Provider verification]
    E --> F[publishVerificationResult]
    F --> G[can-i-deploy]
```

Gradle task có thể gọi CLI/plugin task publish, nhưng cách tích hợp phụ thuộc Pact Broker CLI, plugin và quy ước CI. Nếu publish thực hiện ở pipeline stage riêng, cần cấu hình stage dependency rõ. Không dùng finalizedBy để publish pact bất kể test pass/fail nếu task publish không tự kiểm tra kết quả upstream.

### 10.1. Version phải lấy từ build artifact

Consumer version nên gắn với commit/build/artifact theo policy của đội. Không dùng tên branch mutable như main làm application version. Khi retry publish cùng artifact, có thể dùng lại version; khi rebuild tạo artifact mới, phải theo version policy và giữ provenance.

### 10.2. Branch metadata là thông tin riêng

Branch giúp Broker/selectors chọn pact phù hợp, nhưng không thay immutable application version. Gradle có thể nhận branch/commit từ CI environment; tránh hardcode branch vào build script vì cùng script chạy ở nhiều branch.

## 11. Provider verification task phải chạy đúng provider build

Pact provider verification cần khởi động hoặc target đúng provider application, chuẩn bị provider states, chọn pact và publish verification result với provider version. Tách task giúp CI gọi riêng suite provider:

```kotlin
tasks.register<Test>("pactProviderTest") {
    description = "Verify provider against consumer pacts"
    group = "verification"

    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("pact-provider")
    }

    systemProperty(
        "pact.provider.version",
        providers.gradleProperty("providerVersion")
            .orElse("local")
            .get()
    )
}
```

Ví dụ chỉ minh họa truyền property; tên property và cách Pact JVM đọc version cần khớp module/version đang dùng. Giá trị local chỉ phù hợp local exploratory run; CI phải cung cấp immutable provider version thực. Đừng publish verification dưới version mặc định nếu nó không map tới artifact.

### 11.1. Provider states cần fixture ổn định

Provider test có thể cần database, test container hoặc fake downstream. Những fixture này nên được khởi tạo từ test lifecycle/provider state support, không phụ thuộc thứ tự test chạy. Tách task không làm state tự cô lập; cần reset data và tránh hai suite cùng ghi vào một database dùng chung.

### 11.2. Không lấy unit test xanh thay provider verification

Nếu test pass nhưng pactProviderTest không chạy, build không có provider contract evidence mới. CI release gate phải yêu cầu task provider verification phù hợp, hoặc dùng bằng chứng tương thích hợp lệ đã được Broker quản lý theo version/content policy.

## 12. Spring Cloud Contract generated tests trong Gradle

SCC plugin có thể sinh provider tests từ Groovy/YAML contract source và tạo stub mappings. Tùy plugin version/configuration, generated tests có thể được tích hợp vào source set/test lifecycle mặc định hoặc một cấu hình chuyên biệt.

Khi muốn tách SCC provider tests:

1. Xác định plugin SCC đang đưa generated sources vào source set nào theo version/config hiện tại.
2. Chọn cơ chế plugin hỗ trợ để đặt generated output/test source.
3. Đảm bảo compile task chạy sau generation task.
4. Tạo Test task chạy đúng generated classes với provider test runtime.
5. Chạy task đó trong CI trước khi publish stub artifact/provider release.

**Không đoán tên task generation hoặc thư mục output theo một phiên bản plugin khác.** Task names và defaults có thể thay đổi giữa Spring Cloud Contract releases. Dùng task/configuration được tài liệu của version dự án hỗ trợ; không sửa generated files bằng tay.

### 12.1. Generated tests và test source set

Nếu plugin tích hợp generated tests vào test, có hai cách vận hành:

- Giữ chúng trong test nhưng dùng tag/class filter nếu plugin cho phép.
- Cấu hình plugin/source set để output được compile/run bởi contract test task riêng, nếu version hỗ trợ.

Nếu không có cách tách được hỗ trợ, có thể giữ SCC generated tests trong test task mặc định và tạo CI stage rõ ràng cho provider build. **Tên task riêng không phải mục tiêu tự thân**; mục tiêu là suite được chạy, có report và được dùng làm gate.

### 12.2. Publish stubs sau khi provider tests pass

Stub artifact phải được sinh từ contract source và version hóa nhất quán. Không publish release stub artifact như bằng chứng provider đã hỗ trợ nếu generated provider tests fail. Preview artifact có thể tồn tại cho phát triển sớm, nhưng cần channel/version naming và policy để consumer không nhầm với artifact release đã được xác minh.

## 13. Test reports và kết quả riêng từng suite

Mỗi Test task nên có report và logging dễ tìm. Gradle Test tasks tạo XML/HTML reports theo task name mặc định; cấu hình CI cần thu thập reports từ tất cả suite, không chỉ test.

Một cách cấu hình cơ bản:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }
}
```

Nếu có task dùng framework khác hoặc cần cấu hình JUnit khác, không áp dụng cấu hình toàn cục một cách mù quáng; đặt cấu hình theo task hoặc suite phù hợp.

Khi pipeline fail, report cần giúp phân biệt:

- Pact consumer mismatch với mock server.
- Pact provider verification mismatch.
- SCC generated provider test failure.
- Fixture/database startup failure.
- Broker authentication/network/publish failure.
- Task không được đưa vào graph hoặc bị skip.

**Task SUCCESS không đồng nghĩa tất cả contract interactions đã được verify** nếu filter bỏ qua test, task bị skip hoặc publish result không thành công.

## 14. Wiring task vào check và build

Gradle Java plugin có lifecycle tasks như check và build. Có thể quyết định contract suite nào thuộc verification mặc định.

Ví dụ đưa contract suite vào check:

```kotlin
tasks.named("check") {
    dependsOn(contractTest)
}
```

Khi đó check sẽ chạy contract test; build thường phụ thuộc lifecycle check theo Java plugin convention. Điều này hữu ích nếu mọi developer/CI đều cần chạy suite trước khi coi build hoàn tất.

Nếu contract tests cần Docker, DB container hoặc Broker access, gắn toàn bộ vào check có thể làm vòng feedback local quá chậm hoặc phụ thuộc môi trường. Có thể để task riêng và bắt buộc trong CI release stage:

```yaml
stages:
  - compile
  - unit-test
  - contract-consumer
  - contract-provider
  - compatibility-gate
  - deploy
```

Đây là cấu trúc pipeline khái niệm; cú pháp YAML phải được chuyển theo hệ CI thực tế. Không để release/deploy stage bỏ qua task contract chỉ vì task không nằm trong check.

### 14.1. dependsOn và shouldRunAfter

| Cơ chế | Ý nghĩa |
|---|---|
| dependsOn(task) | Task phụ thuộc task kia; dependency được đưa vào graph |
| shouldRunAfter(task) | Nếu cả hai đã có trong graph, đề nghị chạy sau |
| mustRunAfter(task) | Ràng buộc thứ tự mạnh hơn khi cả hai cùng có trong graph |
| finalizedBy(task) | Chạy finalizer sau task; không tự khẳng định task trước pass |

Ví dụ pactProviderTest.shouldRunAfter(pactConsumerTest) không đảm bảo consumer test chạy. Nếu provider verification cần pact đã publish, pipeline phải có task dependency hoặc stage dependency thực sự.

## 15. Chọn suite theo phạm vi thay đổi

Không phải mọi thay đổi đều cần chạy mọi suite trong vòng lặp local. CI có thể dùng change detection để tối ưu, nhưng release gate phải giữ đủ evidence.

| Thay đổi | Suite tối thiểu nên cân nhắc |
|---|---|
| Sửa business logic nội bộ không đổi interaction | Unit/integration; provider contract nếu response behavior có thể đổi |
| Sửa HTTP client adapter | Pact consumer tests |
| Sửa request/response DTO | Consumer contract và provider verification liên quan |
| Sửa controller/serialization | Provider verification/SCC generated tests |
| Sửa Pact matcher/interaction | Consumer pact generation và provider verification |
| Sửa SCC contract source | SCC generation, provider tests, consumer Stub Runner |
| Nâng Spring/Jackson/Pact/SCC dependency | Các suite contract bị ảnh hưởng, vì serialization/tool behavior có thể đổi |
| Thay provider state/fixture | Provider contract tests |
| Chuẩn bị deploy | Compatibility gate theo version/environment |

Gradle task separation cho phép CI chọn suite phù hợp mà không cần viết lại test code. Tuy nhiên, change-based skipping cần minh bạch: task nào được skip, vì sao và gate release nào vẫn bắt buộc.

## 16. Cache, parallel execution và test isolation

Gradle có thể chạy task/test song song hoặc tái sử dụng outputs. Contract suites thường có side effects hoặc phụ thuộc môi trường, nên cần cấu hình cẩn thận.

### 16.1. Parallel tests

Nếu provider tests dùng cùng database/schema hoặc cùng fixed port, chạy song song có thể gây xung đột. Cần:

- Test data riêng theo test/worker.
- Random port thay vì hardcode.
- Transaction/reset strategy.
- Broker/test environment isolation.
- Giới hạn parallel forks khi fixture không thread-safe.

Không tắt parallel toàn bộ build nếu chỉ một suite có shared resource; giới hạn ở task hoặc test cụ thể nếu phù hợp.

### 16.2. Build cache và test up-to-date

Gradle có thể đánh dấu task up-to-date khi inputs/outputs không đổi. Điều này hữu ích với test thuần deterministic, nhưng provider verification phụ thuộc Broker state, deployed pacts, credentials hoặc environment có thể thay đổi ngoài file inputs. Không khai báo task có thể cache/up-to-date nếu kết quả cần được chạy lại theo trạng thái bên ngoài mà Gradle không theo dõi.

Ngược lại, đừng ép mọi test luôn chạy bằng cách tắt caching toàn dự án. Xác định input nào thực sự ảnh hưởng kết quả và cấu hình task phù hợp.

### 16.3. Secrets và môi trường

Pact Broker token, database credentials và endpoint không nên commit trong build.gradle.kts. Truyền từ CI secret store hoặc environment providers; tránh in giá trị ra log. Không đưa secret vào task input/output cache key nếu điều đó làm lộ thông tin.

## 17. Một ví dụ task graph cho consumer/provider tách biệt

Giả sử project dùng một source set contract riêng, tags phân biệt test. Có thể tổ chức task như sau:

```mermaid
flowchart TD
    A[compileContractTest] --> B[contractTestClasses]
    B --> C[pactConsumerTest]
    B --> D[pactProviderTest]
    B --> E[sccProviderTest]
    C --> F[contractVerification]
    D --> F
    E --> F
    F --> G[release compatibility stage]
```

Đây là task graph khái niệm. Trong build thực, compileContractTest và contractTestClasses là các task source set; pactConsumerTest, pactProviderTest và sccProviderTest là Test tasks lọc class/tag; contractVerification là lifecycle task gom nhóm.

Nếu sccProviderTest dùng generated output khác source set, cần thêm dependency từ compile task tới plugin generation task theo API/plugin configuration chính thức. Không tự tạo dependency dựa trên tên task đoán được.

## 18. Những lỗi Gradle thường gặp khi tách suite

**Tạo task nhưng không có test classes.** testClassesDirs trỏ sai source set hoặc generation chưa chạy. Xác nhận task dùng đúng output.

**Classpath thiếu main output.** Test không tìm thấy application classes. Thêm main output và runtime dependencies phù hợp.

**Dependencies chỉ có ở testImplementation.** Custom source set không tự động nhận mọi test dependencies. Kế thừa configurations có chủ đích hoặc khai báo riêng.

**Task không dùng JUnit Platform.** JUnit 5 tests bị bỏ qua hoặc không được discover. Cấu hình useJUnitPlatform.

**Filter tag sai.** Task chạy thành công nhưng không thực thi test nào. CI nên lưu test count/report và coi suite rỗng là cấu hình đáng điều tra.

**shouldRunAfter bị dùng như dependency.** Consumer publish task không chạy nhưng provider verification vẫn bắt đầu. Dùng task dependency hoặc pipeline stage dependency thực sự.

**Aggregate task chạy lặp test.** Task tổng chạy toàn bộ suite, đồng thời phụ thuộc các task filter cũng chạy lại cùng tests. Chọn một mô hình điều phối.

**Generated source bị chỉnh tay.** Lần SCC generate kế tiếp ghi đè. Sửa contract/base class/plugin configuration.

**Provider verification chạy với version giả.** Broker ghi result sai application version. CI phải truyền immutable provider version của artifact đang test.

**Publish Pact dù consumer tests fail.** Publish task phải chỉ chạy sau kết quả test thành công và dùng pact artifact của build hiện tại.

**Contract suite không nằm trong release pipeline.** Local task tồn tại nhưng deployment bỏ qua. Đưa task hoặc compatibility gate vào release workflow bắt buộc.

**Chia quá nhiều source sets.** Build script khó hiểu và tăng configuration overhead. Chỉ tách khi cần classpath/source isolation thật.

## 19. Bài tập: thiết kế Gradle cho checkout và pricing

Một repository checkout-service có:

- 250 unit tests chạy khoảng vài giây.
- 8 Pact consumer tests dùng HTTP client RestClient.
- Provider verification không nằm trong checkout vì checkout là consumer.
- SCC Stub Runner tests tải stub pricing-service.
- CI cần chạy unit tests cho mọi commit, contract consumer tests ở integration stage và release gate trước deploy.

Một repository pricing-service có:

- Unit tests và repository tests.
- Pact provider verification với pacts từ Broker.
- SCC generated provider tests từ contract source.
- Stub artifact chỉ được publish khi provider tests bắt buộc pass.

### 19.1. Yêu cầu thiết kế

1. Nên dùng tags, task riêng hay source set riêng cho checkout?
2. Nên tách Pact consumer và SCC Stub Runner tests thành hai task không?
3. Pricing provider có cần source set riêng cho Pact và SCC không?
4. check có nên phụ thuộc contract suites?
5. Task publish stub phải phụ thuộc những task nào?
6. Làm sao tránh publish Pact khi consumer tests fail?
7. Làm sao đảm bảo provider verification chạy với đúng provider version?
8. Nếu provider tests dùng Testcontainers, có nên chạy ở mỗi vòng unit test local không?
9. Nếu contract task report 0 tests nhưng exit code 0, cần phát hiện ra sao?
10. Khi SCC plugin generate test source, cần đảm bảo compile/test task chạy sau bước nào?

### 19.2. Hướng giải

| Repository | Đề xuất |
|---|---|
| Checkout | Một source set contract riêng nếu cần dependencies/fixtures tách; tags đủ nếu chỉ cần lọc tests |
| Pact consumer | Task pactConsumerTest; chạy adapter production với Pact mock server |
| SCC Stub Runner | Task sccStubTest hoặc tag riêng; pin stub version |
| Pricing provider | Tách provider suite nếu dependencies/DB/fixtures khác unit tests |
| check | Có thể chỉ chạy unit/slice tests để giữ vòng feedback nhanh; CI release vẫn phải gọi contract gates |
| Publish stubs | Chỉ sau generated provider tests và các gate release cần thiết |
| Publish Pact | Chỉ sau consumer Pact tests pass; publish đúng consumer version |
| Provider version | Lấy immutable build/artifact version từ CI |
| Testcontainers | Chạy ở contract/integration stage nếu chi phí cao; giữ một suite nhẹ cho local |
| Zero tests | Kiểm tra test report/count và cấu hình filter; không coi task xanh là đủ |
| SCC generation | Compile generated tests phải phụ thuộc generation task do plugin/version cấu hình |

Một task graph ví dụ cho checkout:

```text
test
  -> unit/slice tests

pactConsumerTest
  -> compileContractTest
  -> run Pact consumer interactions

sccStubTest
  -> compileContractTest
  -> Stub Runner tests

publishPact
  -> depends on pactConsumerTest PASS
  -> publish Pact for immutable consumer version
```

Một task graph cho pricing:

```text
test
  -> unit/repository tests

pactProviderTest
  -> provider application + fixtures
  -> verify selected Broker pacts
  -> publish result for immutable provider version

sccProviderTest
  -> generate SCC tests
  -> compile generated tests
  -> run against provider application

publishStubs
  -> depends on required SCC generation/provider verification gates
  -> publish immutable stub artifact
```

Tên task chỉ là convention của project. Plugin có thể cung cấp task names/lifecycle riêng; phải cấu hình theo đúng SCC version đang dùng.

## 20. Checklist trước khi đưa Gradle contract suites vào CI/CD

- [ ] Đã xác định test nào là unit, Pact consumer, Pact provider, SCC provider hoặc Stub Runner.
- [ ] Chọn tags khi chỉ cần filter, source set riêng khi cần classpath/isolation riêng.
- [ ] Mỗi Test task dùng đúng test classes directories và runtime classpath.
- [ ] Custom source set có application outputs và dependencies cần thiết.
- [ ] JUnit Platform được bật cho suite JUnit 5.
- [ ] Tags/class filters thực sự discover test; report có test count mong đợi.
- [ ] Task riêng có description/group rõ để developer tìm bằng Gradle tasks.
- [ ] Aggregate task chỉ điều phối, không tạo dependency cycle hoặc chạy lặp ngoài ý muốn.
- [ ] Phân biệt dependsOn, shouldRunAfter, mustRunAfter và finalizedBy.
- [ ] Pact publish chỉ chạy sau consumer tests thành công.
- [ ] Provider verification dùng đúng provider artifact/version và publish result.
- [ ] Pact Broker token/secrets được lấy từ CI secret store.
- [ ] SCC generated tests được generate trước compile/test theo plugin API chính thức.
- [ ] Không sửa generated source thủ công.
- [ ] Stub artifact được pin/version hóa và publish sau các gate phù hợp.
- [ ] CI lưu reports riêng của từng Test task.
- [ ] Contract tasks bắt buộc trong release path, kể cả khi không gắn vào check.
- [ ] Testcontainers, database và shared fixtures được cô lập.
- [ ] Parallel execution không gây port/data collisions.
- [ ] Không cache/up-to-date verification dựa trên external Broker state mà Gradle không theo dõi.
- [ ] Có change-based optimization nhưng không bỏ qua release compatibility gate.
- [ ] Build local có lệnh rõ ràng để chạy riêng từng suite.
- [ ] CI có lệnh rõ ràng để chạy toàn bộ contract verification cần thiết.

**Tách contract tests thành Gradle task hoặc test suite giúp kiểm soát phạm vi chạy, dependencies, reports và release gates.** Dùng JUnit tags khi chỉ cần chọn nhóm tests; dùng nhiều Test tasks khi cần lệnh/report riêng; tạo source set hoặc JVM Test Suite khi cần classpath và lifecycle tách biệt. Quan trọng nhất là task graph phải bảo đảm consumer Pact tests, provider verification và SCC generated tests thực sự chạy ở đúng giai đoạn, với đúng application/stub versions. Một task xanh nhưng không chạy test, không publish evidence hoặc bị bỏ khỏi release pipeline không tạo ra bảo đảm contract compatibility.
