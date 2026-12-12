# Tách bước kiểm tra nhanh với bộ cần hạ tầng đầy đủ

## Mục tiêu học tập

Một pull request thay đổi logic đặt hàng. Pipeline hiện tại chạy một bộ kiểm thử duy nhất: Spring Boot khởi động toàn bộ context, PostgreSQL và Kafka Testcontainers khởi động, migrations chạy, các tests tạo dữ liệu, gửi messages rồi chờ consumer. Bộ này có giá trị vì xác minh tương tác thật, nhưng mất nhiều phút. Khi một assertion đơn giản sai, developer phải đợi cả stack hạ tầng khởi động mới biết. Nhóm cố giảm thời gian bằng cách bỏ Testcontainers và mock mọi repository; pipeline nhanh hơn nhưng một lỗi SQL migration và một lỗi serialization của Kafka lọt tới production.

Cách tổ chức tốt là **chia kiểm tra thành các tầng có mục đích rõ ràng**: phản hồi nhanh cho feedback sớm, integration tests tập trung vào các ranh giới cần xác minh, và full infrastructure suite chạy những luồng có nhiều phụ thuộc thật. Tất cả tầng đều có giá trị; điều quan trọng là biết **mỗi tầng chứng minh điều gì, chạy khi nào, và kết quả được dùng để quyết định gì**.

Bài **Tách bước kiểm tra nhanh với bộ cần hạ tầng đầy đủ** thuộc chương **CI và báo cáo**, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Sau bài này, bạn có thể:

1. Chia suite thành fast checks, integration tests theo dependency và full-stack/system tests mà không làm mất coverage của ranh giới quan trọng.
2. Dùng JUnit 5 tags, Gradle source sets/tasks hoặc Maven profiles để chạy đúng nhóm test.
3. Tổ chức pipeline theo feedback cost, rủi ro thay đổi, dependency readiness và quyền merge/release.
4. Dùng Spring TestContext, PostgreSQL/Kafka Testcontainers, WireMock và fixture/transaction đúng tầng.
5. Cô lập test data, container, consumer group, port, clock và background jobs khi chạy song song.
6. Tối ưu build cache, dependency cache, context reuse và container lifecycle mà không tái sử dụng state gây nhiễm.
7. Xuất JUnit XML, application/container logs và failure evidence có correlation ID, đồng thời bảo vệ secrets/PII.
8. Quản lý flaky tests bằng điều tra nguyên nhân, quarantine có thời hạn và rerun policy minh bạch.
9. Xác định PR gate, merge gate, nightly suite và pre-release gate theo rủi ro thực.
10. Thiết kế CI report cho phép developer biết **test nào fail, tầng nào fail, dependency nào gặp lỗi và bằng chứng ở đâu**.

## 1. Vì sao không nên gom mọi test vào một task duy nhất?

Một test nhỏ xác minh mapper chuyển enum có thể chạy trong vài milliseconds. Một test xác minh API ghi PostgreSQL cần Spring context, datasource và migrations. Một test xác minh outbox → Kafka → consumer projection cần broker thật, producer, listener, DB và chờ message. Nếu tất cả nằm trong một task, mọi thay đổi đều trả chi phí cao nhất.

Ngược lại, nếu mọi thứ đều được mock, suite nhanh nhưng mất khả năng phát hiện lỗi tích hợp. Cần phân chia theo **dependency thật mà test phải xác minh**.

| Nhóm | Mục tiêu | Dependency | Feedback kỳ vọng | Chạy ở đâu |
| --- | --- | --- | --- | --- |
| Fast/unit | Logic thuần, validation, mapping, policy | Không cần hạ tầng | Rất nhanh | Mỗi save/PR |
| Framework slice | MVC, JSON, validation, security wiring ở phạm vi hẹp | Một phần Spring, có thể mock boundary | Nhanh | Mỗi PR |
| Focused integration | API/service ↔ PostgreSQL hoặc HTTP adapter | Một dependency thật | Vừa | Mỗi PR phù hợp |
| Full integration | Nhiều dependency thật phối hợp | PostgreSQL, Kafka, HTTP fake, storage | Chậm hơn | PR critical path/nightly |
| System/E2E | Luồng qua nhiều deployable services | Environment tích hợp | Chậm, tốn tài nguyên | Pre-release/nightly |
| Performance/reliability | Latency, throughput, soak, failover | Environment đo có kiểm soát | Tốn kém | Scheduled/release gate |

**Không có một thời lượng tuyệt đối áp dụng mọi repository.** Hãy đo p50/p95 runtime và chi phí khởi động của từng nhóm trong dự án. Một suite 40 giây có thể là fast lane ở monorepo lớn; một suite 5 phút có thể là integration gate hợp lý nếu nó kiểm rủi ro release trọng yếu.

## 2. Mỗi tầng trả lời một loại câu hỏi

### Fast checks

- Hàm tính phí có đúng boundary?
- Retry policy tạo số attempts và backoff đúng?
- Mapper không làm mất field?
- State machine cấm chuyển từ CANCELLED sang SUCCEEDED?
- Validation báo lỗi đúng mã?

### Focused integration

- Repository chạy đúng SQL trên PostgreSQL?
- Transaction rollback khi service ném exception?
- Spring MVC chuyển request/response đúng với converter/security filter?
- HTTP client gửi header và xử lý response/timeout đúng?

### Full infrastructure

- Outbox relay publish sau DB commit?
- Kafka consumer xử lý event và cập nhật projection?
- Retry/redelivery có idempotency?
- Background worker và scheduler phối hợp với DB/HTTP/storage?
- Một dependency unavailable có làm lộ connection/thread/resource leak?

### System/E2E

- Các service được deploy với config thực có giao tiếp được?
- Auth, routing, secrets, DNS, schema/version compatibility có đúng?
- Một workflow người dùng hoàn chỉnh hoạt động trong environment gần production?

Một tầng không nên tuyên bố kiểm được câu hỏi của tầng khác. Unit test của repository mock không chứng minh SQL chạy trên PostgreSQL. Test PostgreSQL + service không chứng minh Kafka consumer của một deployable khác đã được triển khai đúng. E2E không thay thế hàng trăm unit tests có feedback nhanh.

## 3. Chọn tầng theo rủi ro, không theo tên test class

Một test có chữ `IntegrationTest` trong tên chưa chắc cần hạ tầng đầy đủ. Một test class `OrderServiceTest` có thể đang khởi động Spring và PostgreSQL. Phân loại theo **hành vi cần xác minh và dependency bắt buộc**.

| Thay đổi | Fast checks | Focused integration | Full infrastructure |
| --- | --- | --- | --- |
| Công thức giá | Unit policy tests | — | — |
| SQL query/index/migration | Mapping/validation unit | PostgreSQL repository + migration | Nếu query ảnh hưởng consumer/workflow |
| Transaction boundary | Unit service logic | PostgreSQL rollback/commit | Nếu có outbox/event |
| HTTP controller DTO | MVC slice | RANDOM_PORT nếu transport/filter thật cần kiểm | Nếu gọi downstream thật |
| HTTP client config | Request builder unit | WireMock/MockWebServer | Nếu dependency chain phức tạp |
| Kafka schema/mapper | Serialization unit | Broker Testcontainers | Consumer + DB + outbox |
| Retry/lease logic | Clock/state-machine unit | DB claim/reclaim | Scheduler + workers + broker |
| Auth filter | Policy unit | Spring Security/MVC slice | Deployed identity provider nếu cần |
| CI/build config | Static/build validation | Test task selection smoke | Full workflow pipeline |
| Container image/config | Config/unit checks | Start app + DB | Deployable multi-service smoke |

**Quy tắc thực dụng:** chạy test rẻ nhất đủ chứng minh phần thay đổi; đồng thời giữ các integration tests cho những ranh giới dễ hỏng. Khi thay đổi chạm migration, transaction, message contract hoặc client config, tăng tầng kiểm tra tương ứng.

## 4. Test pyramid và test boundaries

~~~mermaid
flowchart TD
    A["Fast checks<br/>Unit, pure policy, mapper"] --> B["Framework slices<br/>MVC, JSON, validation, security"]
    B --> C["Focused integration<br/>PostgreSQL, HTTP adapter"]
    C --> D["Full infrastructure<br/>DB + Kafka + workers + storage"]
    D --> E["System / E2E / Performance<br/>Deployed environment"]
~~~

Hình pyramid mô tả xu hướng số lượng/chi phí, không phải quota bắt buộc. Nhiều integration tests có thể cần thiết ở một domain phức tạp; mục tiêu là không khiến mọi thay đổi phải chạy tất cả dependency chỉ để phát hiện lỗi logic đơn giản.

### Một boundary test tốt

Một repository integration test nên dùng PostgreSQL thật, migration thật và query thật; nhưng không cần Kafka nếu repository không publish event. Một Kafka consumer integration test nên có broker thật và DB thật nếu consumer ghi DB; nhưng không cần dựng toàn bộ HTTP API nếu không kiểm controller. Chọn **smallest realistic boundary** để tăng tính chẩn đoán.

### Khi mock hợp lý?

- Dependency ngoài không phải đối tượng cần test và không có local/container contract phù hợp.
- Muốn ép một nhánh hiếm: timeout, 503, malformed response, duplicate message.
- Unit/slice test cần cô lập policy.
- Provider sandbox quá chậm/không ổn định/không phù hợp CI.

Mock không nên thay database khi mục tiêu là kiểm SQL, locking, transaction semantics hoặc migrations. WireMock không chứng minh HTTP provider production tương thích hoàn toàn; nó chứng minh adapter gửi/nhận đúng contract đã mô phỏng.

## 5. Đặt tên và gắn JUnit 5 tags theo capability

Tags giúp chọn nhóm tests mà không phụ thuộc tên class. Ví dụ:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class RetryPolicyTest {
    @Test
    @Tag("fast")
    void computesBoundedBackoff() {
        // Pure policy; no Spring context or container.
    }
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("integration")
class PostgresOrderRepositoryIT {
    // PostgreSQL Testcontainers + Spring Data/JDBC.
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("full-infra")
class OutboxKafkaWorkflowIT {
    // PostgreSQL + Kafka + application workers.
}
~~~

Có thể kết hợp tags:

- `fast`: logic thuần, không external infrastructure.
- `slice`: Spring MVC/Jackson/security slice.
- `postgres`: cần PostgreSQL.
- `http`: cần HTTP fake/server.
- `messaging`: cần Kafka/RabbitMQ/broker.
- `full-infra`: nhiều dependency thật phối hợp.
- `slow`: tốn thời gian/tài nguyên, cần lịch riêng.
- `quarantined`: tạm thời không nằm trong blocking gate, phải có owner/expiry.

**Không gắn tag chỉ theo mong muốn chạy nhanh.** Nếu test có `@SpringBootTest` và Testcontainers thì không được gắn `fast` chỉ vì test method ngắn. Một test có thể mang cả `integration` và `postgres` để selector có ngữ nghĩa rõ.

### Tag inheritance và composed annotations

JUnit 5 tags có thể gắn ở class/method; method-level tags bổ sung selector cho class. Có thể tạo composed annotation như `@PostgresIntegrationTest` chứa `@Tag("integration")` và `@Tag("postgres")` cùng cấu hình Spring; tránh sao chép nhiều annotation không nhất quán. Kiểm tra đúng JUnit Platform version và convention trong dự án.

## 6. Gradle: tách source set và task cho integration tests

Một cấu hình Gradle Kotlin DSL thường dùng source set riêng `src/integrationTest/java` và task `integrationTest`. Ví dụ dưới đây là **template** cần điều chỉnh theo Gradle/Spring Boot version, dependency catalog và plugin thực tế:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.3.0"
    id("io.spring.dependency-management") version "1.1.6"
}

val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.springframework.boot:spring-boot-starter-test"
    )
    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.testcontainers:junit-jupiter"
    )
    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.testcontainers:postgresql"
    )
}

val integrationTest = tasks.register<Test>("integrationTest") {
    description = "Runs tests requiring real integration infrastructure."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        excludeTags("fast", "slice")
    }

    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTest)
}
~~~

Đây là cấu hình minh họa, có thể cần điều chỉnh để tránh khai báo dependencies lặp, cấu hình annotation processor, test fixtures, JaCoCo, Spring Boot plugin và configuration inheritance theo convention của build. Có thể dùng plugin convention nội bộ thay vì copy block vào từng module.

### Vì sao source set riêng hữu ích?

- Fast test và integration test có thể dùng cấu hình JVM/system properties khác.
- Integration tests có dependency Testcontainers/WireMock riêng.
- Có thể chạy riêng từ IDE/CLI/CI.
- Reports và timeout có thể cấu hình theo task.
- Một developer chạy `test` không vô tình khởi động Docker nếu test task chỉ chứa fast/slice tests.

### Lệnh chạy

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

`test` là task fast/slice theo convention dự án; `integrationTest` là task infrastructure. `check` có thể bao gồm cả hai nếu merge gate yêu cầu. Không mặc định mọi build phải chạy full infra: quyết định ở CI stage và branch protection.

## 7. Gradle chỉ dùng tags khi không muốn tách source set

Một cách nhẹ hơn là giữ tests trong `src/test/java` nhưng selector bằng JUnit tags:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("fast", "slice")
    }
}

tasks.register<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration", "postgres", "http", "messaging")
    }
}
~~~

Lưu ý JUnit tag expression có semantics OR/AND tùy cách cấu hình include/exclude; một test mang cả `integration` và `postgres` có thể được chọn bởi một selector OR. Nếu muốn chạy test vừa có `integration` **và** `postgres`, dùng expression rõ như `includeTags("integration & postgres")` theo API/Gradle version được dùng, hoặc convention riêng.

**Đừng tạo task selector không rõ ràng:** một test full infra có tag `integration` chung với Postgres-only test, task integration vô tình chạy cả Kafka suite. Tags phải phản ánh capability và task expression phải được kiểm bằng một smoke selector test.

### Khi nào chọn source set, khi nào chọn tags?

| Cách | Phù hợp khi | Hạn chế |
| --- | --- | --- |
| Source set riêng | Có dependency/configuration/lifecycle khác biệt | Build setup dài hơn |
| JUnit tags | Cần nhóm linh hoạt trong một source set | Dễ chọn nhầm nếu tag conventions yếu |
| Cả hai | Repo lớn, nhiều nhóm hạ tầng | Cần tài liệu và convention thống nhất |

## 8. Maven: tách Failsafe cho integration-test lifecycle

Với Maven, pattern phổ biến là Surefire chạy unit/fast tests và Failsafe chạy integration tests trong phase `integration-test`/`verify`. Ví dụ rút gọn:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <junit.version>5.10.2</junit.version>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.2.5</version>
      <configuration>
        <excludedGroups>integration,full-infra</excludedGroups>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.2.5</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
          <configuration>
            <groups>integration</groups>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Tên file mặc định của Failsafe thường theo pattern `IT*`, `*IT` hoặc `*ITCase`; cấu hình includes/excludes theo naming convention. `mvn test` thường chỉ chạy Surefire; `mvn verify` đi qua integration-test và verify phases. Cần kiểm tag expressions, profile activation và plugin version của dự án thực.

**Không chạy đồng thời Surefire/Failsafe trên cùng test class** nếu cả hai đều include. Việc phân chia phải rõ để test không chạy hai lần và report không bị nhân đôi.

## 9. Fast lane nên chứa những gì?

Một fast lane tốt phát hiện lỗi thường gặp trước khi phải dựng hạ tầng:

- Pure Java unit tests cho validation, state transition, mapping, retry/backoff và business rules.
- Serialization tests cho JSON/Avro/Protobuf với schema fixtures.
- Controller/service tests với mocks ở boundaries khi mục tiêu không phải kiểm transport hoặc SQL.
- Spring MVC slice như `@WebMvcTest` cho routing, validation, error mapping, security filter ở scope phù hợp.
- Static checks, compile, formatting/lint, dependency checks theo policy.
- Tests của config/property parsing và application wiring thuần nếu không cần container.

### Fast lane không có nghĩa mock mọi thứ

Nếu code sử dụng Spring validation/security converter, một slice test có Spring context nhỏ sẽ thực tế hơn tự mock mọi framework. Nếu một query SQL quan trọng, giữ PostgreSQL integration test riêng. Fast lane nên **rẻ và có giá trị**, không phải “mọi thứ giả lập”.

### Mục tiêu feedback

- Fail nhanh khi compile/test policy sai.
- Báo rõ class/method và assertion.
- Không phụ thuộc Docker/network external services.
- Không dùng sleeps, remote APIs hoặc data dùng chung.
- Có thể chạy offline trên laptop nếu dependency đã cache (tùy build).

## 10. Focused integration: một ranh giới thật tại một thời điểm

Ví dụ các suites:

| Suite | Stack thật | Không cần dựng |
| --- | --- | --- |
| Repository/migration | Spring JDBC/JPA + PostgreSQL Testcontainers | Kafka, HTTP API |
| REST adapter | RestClient/WebClient + WireMock | PostgreSQL nếu không liên quan |
| MVC/security | Spring MVC/security slice | Kafka broker |
| Kafka serializer | Serializer + schema contract | Full API/database |
| Consumer persistence | Kafka Testcontainers + PostgreSQL | External partner HTTP nếu không liên quan |
| Storage adapter | MinIO/Testcontainers hoặc emulator | Broker nếu không publish event |

Một focused integration test thường cho failure localization tốt: nếu test repository fail, khả năng lỗi nằm ở SQL/migration/mapping; nếu full workflow fail, phải xem nhiều dependency.

### Giữ một số end-to-end integration tests

Tách nhỏ không được làm mất luồng quan trọng. Nên có một số tests kiểm các critical path từ API đến DB/outbox/consumer, nhưng số lượng vừa đủ để xác minh wiring và transaction boundaries. Những tests này thường chạy trong full infra stage.
## 11. Test selection phải có fallback an toàn

Path-based selection hữu ích nhưng có thể bỏ sót tests khi shared DTO, migration, transaction utility hoặc module dependency ảnh hưởng code ở nơi khác. Một file rename/generated hoặc thay đổi build config cũng có thể làm selector không nhận diện đúng suite.

Quy tắc lựa chọn:

1. Thay đổi thuộc boundary rõ: chạy suite liên quan.
2. Thay đổi shared infrastructure: chạy rộng hơn.
3. Không xác định được tác động: chạy full integration suite.
4. Nightly/pre-release vẫn chạy full matrix để kiểm độ chính xác của mapping.
5. Ghi rõ suites nào bị skip và lý do trong CI summary.

**Fail open về coverage:** Khi không chắc, chạy thêm tests. Không để selector lỗi hoặc thiếu metadata vô tình bỏ qua required integration gate.

## 12. Reports: JUnit XML và HTML không thay thế nhau

Một pipeline nên xuất cả machine-readable và human-readable reports:

| Report | Người/consumer | Nội dung |
| --- | --- | --- |
| JUnit XML | CI test publisher, branch checks | Test case, pass/fail, duration, failure/stack |
| Gradle HTML report | Developer/reviewer | Điều hướng suite, class, method, output |
| Coverage report | Reviewer/quality gate | Coverage theo module/branch |
| Structured evidence JSON | Diagnostics automation | IDs, dependency observations, truncated flags |
| Application/container log excerpts | Người điều tra | Context quanh failure |
| Build scan (nếu được phép) | Build engineering | Task graph, cache, duration, environment |

JUnit XML nên được tạo riêng theo task và shard để không overwrite. Gradle mặc định đặt reports dưới `build/test-results/<task>` và `build/reports/tests/<task>`; kiểm actual path sau khi tùy chỉnh build. CI phải publish report ngay cả khi test task fail.

Failure output nên có test class/method, expected/actual, root cause, SQLSTATE/HTTP status, correlationId/operationId/jobId/eventId, dependency/container identity, retry/timeout state, artifact paths và cleanup/quiescence status. Không cần in toàn bộ logs vào terminal; summary ngắn kèm artifact có cấu trúc dễ điều tra hơn.

## 13. Thu application và container logs trong CI

Spring Boot application logs thường ghi ra stdout/stderr của test process. Có thể capture bằng CI runner, dùng `OutputCaptureExtension` cho logging tests, Logback test appender cho structured fields hoặc ghi file test-only nếu logging config hỗ trợ. Đưa correlationId/testRunId vào MDC và structured fields để lọc đúng operation.

PostgreSQL/Kafka/MinIO Testcontainers logs là **Docker container output**, không tự nằm trong application stdout. Thu khi fail qua `getLogs()` hoặc `followOutput()` vào bounded collector. Nếu container dừng trước khi failure collector chạy, log có thể không còn truy xuất được; quản lý lifecycle và capture time phù hợp.

Artifact structure đề xuất:

~~~text
build/
  test-results/
    test/TEST-*.xml
    integrationTest/TEST-*.xml
  reports/tests/
    test/
    integrationTest/
  evidence/
    run-metadata.json
    failures/
      PostgresOrderIT-shouldRollback/
        application.log
        postgres.log
        evidence.json
      OutboxKafkaIT-publishesAfterCommit/
        application.log
        kafka.log
        evidence.json
~~~

Đây là **cấu trúc ví dụ**, không phải worker đang tạo các file này. Tên folder phải sanitize test display name, giới hạn chiều dài và tránh path traversal. Per-test folder không được ghi đè khi chạy parallel/retry.

### Giới hạn và bảo vệ artifacts

- Giữ JUnit XML/summary cho mọi run theo CI policy.
- Giữ container/application log đầy đủ hơn khi fail; khi pass có thể chỉ giữ metadata tối thiểu.
- Đặt bounded tail, max bytes, retention và quyền truy cập rõ.
- Redact token, password, connection strings, PII và payload nhạy cảm trước khi publish.
- Không upload `.env`, private keys, Docker auth config hoặc raw secrets.
- Đánh dấu truncated nếu collector bỏ bớt log; không trình bày excerpt như toàn bộ nguồn.

## 14. CI YAML mẫu: fast lane trước, integration sau

Ví dụ GitHub Actions trên Linux runner. Project cần có Gradle tasks `test`, `postgresIntegrationTest` và `fullInfraIntegrationTest` được cấu hình theo convention. Nếu build dùng tên task khác, thay bằng task thật của repository.

~~~yaml
name: validation-tests

on:
  pull_request:
  push:
    branches: [ main ]

permissions:
  contents: read

jobs:
  fast:
    name: fast-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: Compile and fast tests
        run: ./gradlew --no-daemon test
      - name: Publish fast reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: fast-test-reports
          path: |
            **/build/test-results/test/**
            **/build/reports/tests/test/**
          if-no-files-found: warn
          retention-days: 7

  postgres-integration:
    name: postgres-integration
    runs-on: ubuntu-latest
    needs: fast
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: PostgreSQL integration tests
        run: ./gradlew --no-daemon postgresIntegrationTest
      - name: Publish PostgreSQL reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: postgres-integration-reports
          path: |
            **/build/test-results/postgresIntegrationTest/**
            **/build/reports/tests/postgresIntegrationTest/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 7

  full-infrastructure:
    name: full-infra-critical
    runs-on: ubuntu-latest
    needs: postgres-integration
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: Full infrastructure tests
        run: ./gradlew --no-daemon fullInfraIntegrationTest
      - name: Publish full infrastructure reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: full-infra-reports
          path: |
            **/build/test-results/fullInfraIntegrationTest/**
            **/build/reports/tests/fullInfraIntegrationTest/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 14
~~~

Lưu ý:

- GitHub-hosted Ubuntu runners thường có Docker phù hợp để Testcontainers kết nối; self-hosted runner cần Docker daemon, permissions và network đúng.
- Testcontainers tự khởi động dependencies nên không cần khai báo `services:` cho PostgreSQL/Kafka, trừ khi test chủ ý dùng service container đã provision.
- `needs` tạo thứ tự fail-fast. Nếu chạy focused suites song song, bỏ dependency giữa các jobs phù hợp nhưng giữ required checks rõ.
- Action/Java versions cần theo policy repository; ví dụ không phải yêu cầu cập nhật project.
- Upload paths phải khớp task/report directories thực tế; nếu task fail trước khi tạo report, dùng `if-no-files-found: warn`.
- Workflow này là **mẫu tham khảo**, không được ghi trực tiếp vào repository trong bài giao hiện tại.

## 15. Docker và Testcontainers trên CI runner

Testcontainers cần Docker-compatible runtime. Trước khi chạy full suite, xác minh Docker daemon đã sẵn sàng, runner có quyền truy cập socket, images có thể pull từ registry/mirror, DNS/network và dynamic port mappings hoạt động, disk space đủ, container memory/CPU phù hợp. Pin image versions hoặc digest; không dùng `latest` khiến test thay đổi ngoài ý muốn.

Dùng Testcontainers wait strategy/service health check; không viết pipeline step `sleep 30` rồi hy vọng broker sẵn sàng. Readiness phải kiểm dịch vụ accept connections/health, không chỉ container process đang chạy.

Nếu PostgreSQL và Kafka cùng khởi động, JVM + Docker daemon + containers cần RAM. Runner nhỏ có thể làm suite chậm hoặc OOM. Tách heavy suites, giới hạn fork/parallelism và quan sát container exit code/memory thay vì tăng test timeout vô hạn. Nếu Ryuk/resource reaper bị disable theo policy, test harness phải cleanup resources rõ ràng.

## 16. Build cache và dependency cache: tăng tốc mà không cache state kiểm thử

Gradle build cache và dependency cache có thể giảm compile/download:

- Cache dependency artifacts và transforms theo action/tooling được tin cậy.
- Build cache cho outputs của tasks **cacheable** và deterministic.
- Không cache `build/test-results`/failure artifacts giữa các runs như thể chúng là kết quả hiện tại.
- Không cache PostgreSQL data directory, Kafka logs/offsets hoặc object storage state giữa CI jobs.
- Cache key bao gồm Gradle wrapper, JDK, dependency lockfiles và cấu hình phù hợp.
- Không chia sẻ writable Gradle user home giữa jobs không an toàn.
- Không lưu secret/token trong cache artifacts.

Integration tests phụ thuộc runtime external services không nên được skip bằng build cache như thể kết quả cũ thay thế lần kiểm mới. Có thể cache compile/test classes, nhưng test phải thực thi theo policy gate. Image cache giúp pull nhanh nhưng không phải container state cache; CI runner ephemeral không được phụ thuộc cache image như prerequisite.




## 17. Full infrastructure suite: khi nào cần dựng nhiều dependency thật?

Một full integration suite xác minh các components tương tác trong một workflow hoàn chỉnh:

- Spring Boot API khởi động với cấu hình integration profile.
- PostgreSQL Testcontainers chạy migrations và transaction thật.
- Kafka/RabbitMQ container nhận messages và consumer thực xử lý.
- HTTP partner được mô phỏng bằng WireMock/MockWebServer để kiểm fault, timeout và contract.
- Object storage như MinIO được dùng khi file upload/download là ranh giới cần kiểm.
- Executor, `@Async` và scheduler được bật/tắt theo test class có chủ đích.
- Assertions kiểm HTTP, DB committed state, outbox/inbox, message, output và resource cleanup.

### Không phải test nào cũng cần toàn bộ stack

Một workflow order có thể cần PostgreSQL + Kafka nhưng không cần MinIO. Một export workflow cần PostgreSQL + object storage nhưng không cần broker. Full infrastructure có nghĩa **tập dependency thật phù hợp với workflow**, không phải khởi động mọi container trong module cho mọi test.

### Khi cần full suite

- Thay đổi outbox transaction/relay hoặc consumer idempotency.
- Thay đổi schema/event contract và tương thích producer-consumer.
- Thay đổi async job lifecycle, lease, cancellation, retry hoặc scheduler wiring.
- Thay đổi nhiều service adapters có thứ tự/side effects phụ thuộc nhau.
- Thay đổi cấu hình profile/bean lifecycle ảnh hưởng nhiều integration boundaries.
- Một incident cho thấy lỗi chỉ xuất hiện khi nhiều dependencies cùng hoạt động.

## 18. Testcontainers: dùng container thật nhưng có lifecycle rõ

Một PostgreSQL integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class PostgresOrderIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject JdbcTemplate/Repository and test migrations.
}
~~~

`@ServiceConnection` có trong Spring Boot 3.1+; ở version khác dùng `@DynamicPropertySource` để đăng ký JDBC URL, username/password. Pin image tag hoặc digest theo dependency policy, tránh dùng `latest` khiến test thay đổi theo ngày. Container image phải được phép pull trong CI và có mirror/cache nếu network bị hạn chế.

### Kafka Testcontainers

Có thể dùng Kafka container/module tương ứng với Testcontainers version; một ví dụ theo API hiện đại:

~~~java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

static final KafkaContainer kafka =
    new KafkaContainer(
        DockerImageName.parse("apache/kafka-native:3.8.0"));
~~~

API/package/image thay đổi theo Testcontainers version và Kafka image được chọn. Một số dự án đang dùng `org.testcontainers.containers.KafkaContainer` hoặc image Confluent; phải theo version đã pin, không copy import một cách máy móc. Quan trọng là broker **thật** và producer/consumer dùng bootstrap server do container cung cấp.

### Container lifecycle và Spring context cache

Testcontainers JUnit extension quản lý container theo lifecycle annotation. Với static `@Container`, container thường sống ở scope class; với instance field, scope method. Nhưng Spring TestContext có thể cache ApplicationContext và beans giữ datasource/client trỏ tới container. Không được stop container trong khi context cached còn sống và tests khác dùng cùng client.

Các lựa chọn:

- Container/context cùng scope class.
- Container shared theo suite với owner rõ và Spring contexts đóng trước khi container dừng.
- Dùng `@DirtiesContext` có chọn lọc khi class cố tình thay lifecycle.
- Dùng reusable containers ở local developer workflow nếu policy cho phép; CI không mặc định tái sử dụng state giữa jobs.

**Reusable containers không phải cache test data.** Dù container sống lâu hơn, test vẫn phải tạo unique IDs, cleanup và đảm bảo schema/state độc lập.

## 19. Spring TestContext: reuse context để tiết kiệm startup

Spring TestContext caches ApplicationContext dựa vào configuration key. Reuse giúp giảm thời gian khởi động, nhưng cũng tạo một số rủi ro:

- Bean singleton giữ mutable Clock, fault gate, metrics probe hoặc HTTP mock.
- Scheduler/consumer vẫn chạy giữa các methods.
- Test A đóng datasource/executor shared, test B dùng lại context đã bị hỏng.
- `@MockBean`/`@MockitoBean`, profiles và properties làm cache keys khác nhau, gây context startup lặp.
- Test class đổi external server lifecycle nhưng context vẫn trỏ URL cũ.

### Quy tắc tổ chức

1. Reuse context khi beans có lifecycle ổn định và tests cleanup fixture theo ID.
2. Không mutate singleton global config trong test method nếu có thể inject per-test boundary.
3. Reset test-owned state trong `@BeforeEach`/`@AfterEach` và chờ worker quiescence.
4. Chỉ dùng `@DirtiesContext` khi context thực sự bị thay đổi/đóng resource không thể phục hồi.
5. Đóng Spring-managed DataSource/executor theo context lifecycle, không theo từng method.
6. Đo số lần context khởi động và startup duration để hiểu chi phí cache miss.

### Tách context theo nhóm cấu hình

Một class kiểm scheduler thật có thể cần property `app.jobs.scheduler.enabled=true`, còn đa số integration tests cần false. Đừng để property thay đổi runtime trên singleton context. Tạo **context configuration riêng** cho scheduler wiring tests; số context ít và có mục đích.

## 20. Transaction và fixture: không để test tier che commit boundary

Với DB-backed async processing, test fixture phải commit trước khi worker khác đọc. Test method `@Transactional` thường rollback ở cuối test; background worker chạy thread khác không tự tham gia transaction test.

~~~java
// Pattern: seed committed fixture qua JdbcTemplate/repository
// ngoài một test-managed outer transaction.
UUID jobId = UUID.randomUUID();

jdbc.update("""
    INSERT INTO jobs(job_id, status)
    VALUES (?, 'READY')
    """, jobId);

// Gọi API/dispatcher, worker ở transaction riêng.
// Sau đó đọc committed state bằng query khác.
~~~

### Khi nào dùng @Transactional trong integration tests?

- Test repository/transaction behavior đồng bộ trong cùng thread, cần rollback nhanh và không có async.
- Kiểm isolation/rollback cụ thể với transaction do Spring quản lý.
- Fixture được tạo và assertion đều nằm trong transaction mà contract cần kiểm.

### Khi không nên dùng

- `RANDOM_PORT` HTTP server xử lý ở thread khác.
- `@Async`, scheduler, Kafka listener hoặc executor worker cần đọc fixture đã commit.
- Kiểm transaction commit/rollback thực giữa nhiều connections.
- Test outbox relay/consumer hoặc lock contention.
- Test pool metrics cần đo sau khi request/worker release connection.

Dùng unique fixture IDs, transaction setup đã commit và exact cleanup thay cho rollback giả định.

## 21. Cô lập dữ liệu giữa suites và CI workers

Parallel CI giảm thời gian wall-clock nhưng tăng nguy cơ hai test cùng dùng một row/topic/key.

| Tài nguyên | Cách cô lập |
| --- | --- |
| PostgreSQL rows | UUID/testRunId prefix, exact cleanup |
| Schema/database | Per-job schema hoặc database khi cần isolation mạnh |
| Kafka topic | Per-run topic hoặc event IDs/group namespace |
| Consumer group | Group ID riêng cho test, tránh observer tranh partition |
| WireMock | Server instance riêng hoặc reset sau quiescence |
| MinIO/object store | Bucket/prefix riêng theo run ID |
| HTTP port | Dynamic port; không hardcode port dùng chung |
| Redis keys | Prefix test run + TTL cleanup |
| Clock/fault gates | Per-test fixture, không mutable global |
| Spring context | Reuse chỉ khi bean lifecycle/state an toàn |
| Test reports | Output path riêng theo task/shard |
| Container logs | Source/container ID và run ID rõ |

### Unique namespace ví dụ

~~~java
String namespace =
    "it-" + System.getenv().getOrDefault(
        "CI_RUN_ID", UUID.randomUUID().toString());

String topic = "orders-" + namespace;
String group = "projection-" + namespace;
String objectPrefix = namespace + "/";
~~~

Trong production-like integration test, Kafka topic/consumer group names có giới hạn ký tự/độ dài; normalize namespace, không dùng raw branch name có ký tự đặc biệt. Nếu broker/container không hỗ trợ tạo topic tùy ý, provision namespace trước và cleanup theo API phù hợp.

### Parallelism có giới hạn

Không đặt Gradle `maxParallelForks` cao hơn năng lực CPU/RAM/Docker/PostgreSQL của runner. Nhiều Spring contexts và containers cùng start có thể làm suite **chậm hơn** do contention. Đo throughput theo số workers; đặt cap riêng cho integration task. Test dùng global mutable state hoặc shared external resource cần serialize/lock, không chỉ tăng unique IDs.

## 22. CI pipeline: feedback nhanh trước, hạ tầng nặng sau

Một pipeline PR thường có các stages:

~~~mermaid
flowchart TD
    A["Checkout + resolve dependencies"] --> B["Compile + static checks"]
    B --> C["Fast unit tests"]
    C --> D["Framework slice tests"]
    D --> E{"Fast lane passed?"}
    E -->|No| X["Fail PR with fast report"]
    E -->|Yes| F["Focused integration: PostgreSQL / HTTP"]
    F --> G{"Boundary tests passed?"}
    G -->|No| Y["Fail PR with dependency evidence"]
    G -->|Yes| H["Full infrastructure critical workflows"]
    H --> I{"Full suite passed?"}
    I -->|No| Z["Fail PR with app + container artifacts"]
    I -->|Yes| J["Merge eligibility"]
~~~

**Không bắt buộc mọi repo chạy y hệt.** Với service có rủi ro transaction/outbox cao, full integration critical path có thể là required PR gate. Với repository lớn, một số broad suites có thể chạy nightly nếu PR gate vẫn kiểm đầy đủ các boundary bị ảnh hưởng và merge/release policy chấp nhận rủi ro đó.

### Các stage có thể chạy song song?

- Compile và một số static checks độc lập có thể song song.
- Fast unit tests và slice tests có thể song song nếu không share mutable state.
- PostgreSQL repository tests và HTTP adapter tests có thể song song trên runner đủ tài nguyên.
- Full DB+Kafka workflow tests có thể cần worker/namespace riêng.
- Không chạy suite phụ thuộc cùng một shared database/topic/WireMock instance song song nếu chưa có isolation.

### Fail-fast hợp lý

Nếu compile/fast tests fail, thường không cần dựng Kafka container. Nếu một focused PostgreSQL migration test fail, vẫn có thể tiếp tục một test độc lập khác để thu thêm evidence, nhưng không nên chạy full suite tốn kém một cách mặc định nếu failure đã làm hỏng common environment.

## 23. PR gate, merge gate, nightly và release gate

| Gate | Trigger | Mục đích | Required? |
| --- | --- | --- | --- |
| Local pre-commit | Developer action | Format/static/fast subset | Theo convention |
| PR fast | Mỗi PR/push | Compile, unit, slice | Thường required |
| PR focused integration | Mỗi PR hoặc khi boundary thay đổi | DB/HTTP/message boundary liên quan | Theo risk |
| PR full critical | PR ảnh hưởng critical path | Outbox/consumer/job lifecycle | Required nếu release risk cao |
| Nightly broad | Theo lịch | Full suite, repeated tests, broader matrix | Theo policy |
| Pre-release | Release candidate | Full infra/system smoke, migration/compatibility | Thường required |
| Performance/soak | Scheduled/release | SLO, saturation, leak accumulation | Riêng gate |

### Tránh “nightly only” với test quan trọng

Nếu một migration có thể làm hỏng mọi deployment, không nên chỉ phát hiện lỗi trong nightly sau khi code đã merge nhiều giờ. Cần ít nhất một PostgreSQL migration/critical repository integration test trong PR gate. Nightly dành cho tổ hợp rộng, stress, failover, longer-running workflows và matrix tốn kém.

### Branch protection và required checks

Tên check nên ổn định, phản ánh stage, ví dụ `fast-tests`, `postgres-integration`, `full-infra-critical`. Nếu mỗi branch tạo tên job động, branch protection khó cấu hình và có thể cho merge khi một check quan trọng không chạy. Khi dùng path filters, required check nên luôn có trạng thái rõ (skipped/neutral policy hoặc aggregator job), tránh “missing check” hoặc bypass ngoài ý muốn.

## 24. Chọn test theo phạm vi thay đổi (test impact analysis)

Có thể giảm thời gian PR bằng cách map code areas đến suite:

| Thay đổi | Suite tối thiểu cần chọn |
| --- | --- |
| `pricing/` | Fast pricing tests; order pricing integration nếu persistence affected |
| `repository/` hoặc SQL migration | PostgreSQL integration |
| `api/` DTO/controller | MVC slice; RANDOM_PORT nếu filters/HTTP transport changed |
| `http-client/` | WireMock adapter integration |
| `messaging/` event schema | Serialization/contract + Kafka integration |
| `consumer/` | Kafka + DB consumer integration |
| `jobs/`, `scheduler/` | Job state/Clock tests + DB/worker wiring |
| `security/` | Policy unit + Spring Security integration |
| `build.gradle.kts`/CI config | Build task selection + workflow smoke |
| Shared domain/transaction layer | Broad integration suite |
| Unknown dependency impact | Run broader suite |

### Dependency graph quan trọng hơn path string

Một thay đổi trong shared transaction utility có thể ảnh hưởng cả repositories, consumers và jobs dù file path chỉ nằm trong `common/`. Test impact analysis cần dependency graph/module ownership hoặc khai báo thủ công có review. Không dùng path filter quá đơn giản để bỏ qua tests quan trọng.

### Full suite vẫn chạy định kỳ

Impact selection là tối ưu feedback, không phải bỏ coverage vĩnh viễn. Chạy broad suite nightly/pre-release để bắt sai mapping trong dependency graph hoặc tác động xuyên module mà selector không dự đoán.
## 25. Chia shard và parallel execution

Với suite lớn, có thể chia test classes thành shards:

- Shard A: PostgreSQL repository/migrations.
- Shard B: HTTP adapter/MVC.
- Shard C: Kafka consumer/outbox.
- Shard D: async job/scheduler/storage.

Mỗi shard cần test selection deterministic, namespace dữ liệu/container/topic riêng nếu share infrastructure, JUnit XML output riêng, log artifact path riêng, resource limit riêng và aggregator hợp nhất summary. Aggregator phải đánh dấu thiếu shard required là failure theo policy.

### Khi nào parallel không có lợi?

Nếu mỗi shard khởi động một Spring context + PostgreSQL + Kafka container riêng, overhead startup và memory có thể cao hơn lợi ích. Đo tổng wall-clock và compute cost, không chỉ nhìn một shard nhanh. Có thể chạy nhiều tests trong cùng container với namespaces riêng nếu isolation tốt và lifecycle rõ.

`maxParallelForks`, `forkEvery` và `org.gradle.parallel` ảnh hưởng khác nhau đến task/test worker processes. Đặt riêng `maxParallelForks` cho integration task, bắt đầu thấp (ví dụ 1–2) rồi benchmark. Không tăng đồng thời số forks, container count và job concurrency mà không đo CPU/RAM/DB connections.

## 26. Flaky tests: phân loại, không chỉ rerun

Một test fail một lần rồi pass khi rerun là **tín hiệu**, không phải bằng chứng có thể bỏ qua.

| Loại | Ví dụ | Hành động |
| --- | --- | --- |
| Timing/race | Sleep ngắn, await thiếu deadline | Dùng event/latch/Awaitility, sửa synchronization |
| Isolation | Dùng chung IDs/topic/clock | Namespace riêng, cleanup exact |
| Lifecycle | Context đóng datasource quá sớm | Sửa owner/lifecycle |
| Environment | Docker disk/RAM/network | Thu runner/container diagnostics |
| External instability | Remote sandbox không ổn định | Dùng controlled fake hoặc sandbox contract stage |
| Test assertion sai | Giả định thứ tự không được contract đảm bảo | Sửa assertion theo semantics |
| Product defect | Race/timeout thực | Sửa ứng dụng, không quarantine |
| Data/migration | Schema state cũ | Migrations và fixture deterministic |

### Rerun policy

- Có thể cho **một lần rerun chẩn đoán** để thu bằng chứng, nhưng rerun pass không tự đổi lần đầu fail thành green.
- Nếu CI có retry mechanism, báo rõ `flaky/retried`, giữ original failure và artifact.
- Không retry vô hạn đến khi pass.
- Test quarantine phải có owner, issue, deadline/expiry và lý do; không để suite critical bị skip vĩnh viễn.
- Nếu test flaky chạm security, transaction integrity, data loss hoặc idempotency, xem là risk cần xử lý sớm.
- Theo dõi flaky rate theo suite và commit, không chỉ tổng pass rate.

**Không dùng rerun để che lỗi thật.** Một deadlock hoặc duplicate event có thể chỉ xảy ra trong một interleaving hiếm; rerun pass không chứng minh race đã biến mất.

## 27. Timeout và diagnostics theo từng tầng

| Timeout | Cấu hình ở đâu | Khi hết hạn cần report |
| --- | --- | --- |
| Test method watchdog | JUnit/Gradle | Test class/method, thread dump |
| Awaitility condition | Test code | Last observed DB/job state |
| Hikari acquisition | DataSource | Pool active/idle/waiting |
| SQL lock/query | PostgreSQL/driver | SQLSTATE, blocking PIDs, transaction |
| HTTP connect/read | HTTP client | Target category, attempt, timeout type |
| Kafka processing | Consumer/retry config | Group, partition, offset, attempt |
| Container readiness | Testcontainers | Container logs/exit code |
| Whole CI job | Workflow runner | Stage, command, artifacts |

Timeout test method không tự cancel task hoặc rollback transaction trong worker thread. Teardown phải chặn submissions mới, release gates, await quiescence và chỉ cleanup fixture sau khi workers không còn ghi. Nếu cleanup timeout, report failure và diagnostics, không xóa state bừa bãi để tạo pass giả.

### Failure summary có ích

~~~text
Suite: full-infra-critical
Test: OutboxKafkaIT.publishesAfterCommit
Result: FAILED
Failure stage: consumer projection
Correlation: <sanitized-correlation-id>
Operation: <test-operation-id>
PostgreSQL: committed outbox row = 1
Kafka: producer ACK observed; consumer attempt = 2
Projection: not visible before deadline
Hikari: active=0, waiting=0 after teardown
Artifacts: application.log, postgres.log, kafka.log, evidence.json
~~~

Các giá trị là ví dụ. Report phải phân biệt **observed**, **not observed** và **unknown**; producer ACK không chứng minh consumer đã commit projection. Không đưa credentials hoặc payload nhạy cảm vào summary.

## 28. Test report phải chỉ rõ tầng và dependency

Một dashboard tổng chỉ ghi “Integration tests: 1 failed” không đủ. Nên nhóm theo stage:

- Fast checks: compile, unit, framework slices.
- Focused integration: PostgreSQL, HTTP, security, storage.
- Full infrastructure: DB + broker + worker + downstream.
- System/performance: environment, deployment, load profile.

Mỗi nhóm có tổng tests, passed/failed/skipped, duration, flaky/retried, task name và link artifact. Giữ **skip reason** rõ ràng; skipped do path filter khác skipped do quarantine hoặc missing dependency.

Aggregator job cần chờ tất cả required shards, fail nếu shard required không chạy hoặc report thiếu, tổng hợp số tests mà tránh double-count retry, liên kết mỗi failure với artifact đúng job/shard và giữ trạng thái required check ổn định cho branch protection.

## 29. Bảo mật CI: logs, artifacts và dependency credentials

Full infrastructure suite có thể dùng credentials test-only để kết nối containers hoặc sandbox. Quản lý:

- Dùng credentials giả, scoped và ngắn hạn.
- Không log environment variables, JDBC URLs có password, HTTP Authorization headers hoặc broker SASL secrets.
- Không expose CI secrets cho forked pull requests nếu platform không cho phép.
- Cẩn trọng với untrusted PR code chạy trong job có quyền publish/deploy hoặc đọc secrets.
- Artifact access/retention theo repository sensitivity; không public logs mặc định.
- Redact request/response bodies và database values.
- Pin actions/plugins/dependencies theo supply-chain policy.
- Dùng permissions tối thiểu cho CI token; chỉ cấp write khi stage thật sự cần.
- Không lưu secret trong Gradle cache, Docker layer hoặc Testcontainers image labels.

**Failure evidence là dữ liệu có kiểm soát**, không phải bản dump không giới hạn của môi trường chạy.

## 30. Local parity: developer có thể chạy cùng task với CI

Một developer nên chạy được cùng selectors:

~~~bash
./gradlew test
./gradlew postgresIntegrationTest
./gradlew fullInfraIntegrationTest
~~~

Tài liệu repository nên chỉ rõ JDK/Gradle version và wrapper, Docker requirement, task nào không cần Docker, task nào khởi động PostgreSQL/Kafka/MinIO, cách chọn một test class/method, profile/test properties, scheduler default, report paths và cách bật diagnostics có kiểm soát.

### Chạy một test class

~~~bash
./gradlew postgresIntegrationTest --tests "*PostgresOrderIT"
~~~

Với task/source set riêng, Gradle `--tests` filter theo tên test class/method trong task đó. Nếu không match, Gradle có thể báo không có tests được chọn hoặc task chạy không có kết quả tùy cấu hình; xác minh report thay vì cho rằng lệnh đã kiểm đúng suite.

Parity không có nghĩa mọi máy phải có performance như nhau. Local Docker có thể nhanh hơn hoặc chậm hơn CI. Mục tiêu là cùng test code, selectors, images/config/fixtures và semantics; không phải cùng millisecond runtime.

## 31. Ví dụ cấu hình Gradle cho task riêng theo suite

Một build có thể đăng ký tasks chuyên biệt:

~~~kotlin
tasks.register<Test>("postgresIntegrationTest") {
    description = "Runs PostgreSQL-backed integration tests."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("integration & postgres")
    }

    maxParallelForks = 1
    shouldRunAfter(tasks.test)
}

tasks.register<Test>("fullInfraIntegrationTest") {
    description = "Runs workflows requiring multiple real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("full-infra")
    }

    maxParallelForks = 1
    shouldRunAfter(tasks.named("postgresIntegrationTest"))
}
~~~

Đây là **phần nối tiếp template source set ở mục 6**, không phải cấu hình thay thế đầy đủ. Gradle/JUnit Platform version cần hỗ trợ tag expression; các tasks cùng đọc output classes nhưng chạy selector khác nhau. Nếu `full-infra` test cũng có tag `integration`, expression/task policy phải chọn đúng nhóm. Cần bảo đảm task `check` phụ thuộc các task required theo merge policy, không vô tình chỉ chạy `test`.

### Kiểm task selector bằng một smoke run

1. Chạy `./gradlew tasks --all` để xác nhận task được đăng ký.
2. Chạy một test class đại diện ở từng tầng.
3. Kiểm JUnit XML có số test hợp lý.
4. Kiểm fast task không khởi động Docker.
5. Kiểm integration task thật sự khởi động dependency mong muốn.
6. Kiểm full infra task không chạy trùng toàn bộ fast suite ngoài chủ đích.

## 32. Những sai lầm CI thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi test chạy trong một `test` task | Feedback chậm, khó phân loại | Source sets/tags/tasks riêng |
| Mock mọi repository | Không phát hiện SQL/migration/transaction lỗi | PostgreSQL integration tests |
| Mọi PR chạy full environment vô điều kiện | Chi phí cao, queue dài | Fast lane + focused + critical full |
| Chỉ chạy full suite nightly | Lỗi critical phát hiện muộn | Critical boundary gates trong PR |
| Path filter thiếu dependency graph | Bỏ qua test quan trọng | Fallback run rộng hơn |
| Dùng `sleep` đợi container | Flaky và lãng phí | Readiness/health checks |
| Cache test result/state | Kết quả cũ thay lần kiểm mới | Cache dependencies/compile only |
| Quá nhiều parallel forks | Docker/DB/CPU contention | Đo và cap concurrency |
| Shared DB/topic/clock | Test nhiễm nhau | Namespace và cleanup |
| Rerun đến khi pass | Che race/product defects | Giữ original failure, quarantine có hạn |
| Không upload report khi fail | Khó chẩn đoán | Upload artifact với always |
| Upload toàn bộ logs/raw env | Lộ secrets/PII | Redact, bound, retention |
| Branch protection thiếu required check | Có thể merge khi suite không chạy | Stable aggregator/required status |
| Test timeout nhưng worker còn chạy | Late writes, resource leak | Await quiescence trước cleanup |
| Quarantine không có owner | Coverage bị mất lâu dài | Owner + issue + expiry |

## 33. Ma trận quyết định suite cho module integration testing

| Use case | Fast | Focused integration | Full infrastructure |
| --- | --- | --- | --- |
| JUnit state machine/mapper | Có | — | — |
| Spring MVC validation/error mapping | Có thể slice | Khi cần real HTTP filters | — |
| PostgreSQL repository/migration | Không đủ | PostgreSQL Testcontainers | Nếu ảnh hưởng outbox/workflow |
| Spring transaction rollback | Unit không đủ | DB transaction integration | Nếu có messaging side effect |
| HTTP adapter timeout/retry | Policy unit | WireMock/MockWebServer | Nếu chain nhiều services |
| Testcontainers lifecycle | — | Container smoke | Multi-container workflow |
| Kafka serializer/schema | Serialization unit | Broker contract | Producer → consumer → DB |
| Outbox/consumer idempotency | State logic unit | PostgreSQL + Kafka | Critical end-to-end |
| Background job lease/reclaim | Clock/state unit | DB claim/reclaim | Scheduler + workers + external effects |
| Storage upload/download | Mapping/policy unit | MinIO adapter | Job + DB + broker + storage |
| Connection/stream cleanup | Helper/unit | Real pool/client | Repeated failures across workflow |
| CI selectors/build config | Static/fast | Task smoke | Full pipeline workflow |
| Performance/soak | — | Không thay benchmark | Controlled load environment |

## 34. Bài thực hành: thiết kế CI cho Order & Notification Service

**Bối cảnh:** Service dùng Spring Boot, PostgreSQL, outbox, Kafka consumer, HTTP Inventory adapter và async notification worker. Suite hiện có 600 tests; mọi test đều chạy chung một task và PR mất 18 phút.

Thực hiện:

1. Phân loại 600 tests theo dependency thực: pure unit, Spring slice, PostgreSQL, HTTP, Kafka+DB, full workflow, performance.
2. Gắn JUnit tags nhất quán; tạo convention để class cần Testcontainers không thể bị chọn vào fast lane.
3. Tạo Gradle `integrationTest` source set hoặc tags/tasks riêng; thêm `postgresIntegrationTest` và `fullInfraIntegrationTest`.
4. Chạy `./gradlew test` trên máy không Docker và xác minh fast lane không khởi động container.
5. Dựng PostgreSQL Testcontainers và chạy migrations thật ở focused stage.
6. Dựng Kafka + PostgreSQL ở full infrastructure stage; kiểm outbox publish, consumer projection và idempotency.
7. Dùng WireMock cho Inventory HTTP fault; không gọi external partner thật trong PR job.
8. Cấu hình Spring scheduler disabled mặc định; một class riêng bật scheduler thật để kiểm wiring.
9. Seed committed fixture bằng unique IDs; cleanup sau worker quiescence.
10. Tách CI jobs fast → focused DB/HTTP → full critical; upload JUnit XML và bounded evidence khi fail.
11. Pin JDK/Gradle/container images, cache dependencies/compile outputs nhưng không cache DB/Kafka/test results.
12. Đặt Docker/Gradle parallelism theo tài nguyên runner; benchmark 1, 2 và 4 workers.
13. Thêm path impact mapping cho migrations, messaging, HTTP adapters và shared transaction code; fallback full suite khi không rõ.
14. Chạy broad nightly suite, repeated-failure và performance/soak riêng.
15. Thiết lập required checks/branch protection, aggregator và policy cho skipped/quarantined tests.
16. Tạo failure report có test tier, correlationId/operationId, SQLSTATE, HTTP status, consumer offset, app/container logs và cleanup status.
17. Thử một failure có chủ đích ở từng tier; xác minh report đủ evidence nhưng không lộ secret.
18. So sánh PR feedback time, compute cost, flaky rate và defect detection trước/sau; không tối ưu runtime bằng cách xóa boundary coverage.

**Tiêu chí hoàn thành:** Developer nhận feedback nhanh từ fast lane; những boundary quan trọng vẫn chạy với dependency thật; full critical workflows có gate phù hợp; report chỉ ra tầng và nguyên nhân; test chạy song song/lặp lại không nhiễm state; required checks không thể vô tình bỏ qua.

## 35. Checklist trước khi review CI design

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Fast, focused integration, full infra có mục tiêu riêng? | Suite map/documentation |
| Mỗi test được phân tầng theo dependency thực? | JUnit tags/source sets |
| Fast lane chạy không cần Docker? | Local/CI smoke evidence |
| PostgreSQL tests dùng DB thật khi kiểm SQL/transaction? | Testcontainers + migrations |
| Kafka tests dùng broker thật khi kiểm consumer semantics? | Broker integration |
| HTTP fault dùng controlled fake/server? | WireMock/MockWebServer |
| Full suite chỉ dựng dependency cần thiết? | Dependency matrix |
| Gradle/Maven task selectors rõ và không overlap? | Test XML per task |
| `check`/merge gate phụ thuộc đúng required tasks? | Build task graph |
| PR critical boundaries được kiểm sớm? | Required checks |
| Nightly/pre-release vẫn chạy broad matrix? | Scheduled/release workflow |
| Test impact selector có fallback? | Shared dependency policy |
| Container readiness dùng health/wait strategy? | No arbitrary sleep |
| Spring context/container lifecycle có owner? | Lifecycle tests |
| Async fixture được commit trước worker? | Transaction boundary |
| Parallel tests có unique namespaces? | IDs/topics/groups/buckets |
| Docker/DB/CPU concurrency được cap? | Runner resource measurements |
| Build cache không tái dùng test state? | Cache policy |
| JUnit XML/HTML reports publish khi fail? | CI artifacts |
| Container/application logs bounded và sanitized? | Failure evidence |
| Secrets/PII không nằm trong artifacts/cache? | Redaction/access policy |
| Flaky rerun giữ original failure? | Retry metadata |
| Quarantine có owner và expiry? | Issue/expiry tracking |
| Timeout từng tầng có diagnostics? | SQL/HTTP/pool/container evidence |
| Test timeout không để worker chạy muộn? | Quiescence cleanup |
| Shards không overwrite reports? | Unique artifact paths |
| Aggregator fail khi required shard missing? | Branch status |
| Local tasks giống selectors CI? | Developer instructions |
| Performance SLO chạy trong environment phù hợp? | Load test/percentile report |
| Suite rerun không có orphan data/resources? | Repeated-run evidence |

## 36. Tổng kết

Một CI tốt không chọn giữa **nhanh** và **thực tế**. Nó phân tầng để mỗi thay đổi nhận feedback sớm từ unit/slice tests, kiểm đúng ranh giới cần thiết bằng focused integration tests và xác minh các luồng quan trọng bằng full infrastructure tests. Những suites tốn kém hơn vẫn cần thiết khi kiểm transaction, messaging, worker, scheduler và external effects; chúng chỉ nên được chạy ở nơi có mục đích và policy rõ.

Hãy tổ chức JUnit tags/source sets và Gradle/Maven tasks theo dependency thực; dùng PostgreSQL/Kafka Testcontainers và HTTP fakes ở đúng boundary; cô lập fixture, context và container; giới hạn parallelism theo năng lực runner; xuất JUnit reports và failure evidence đã sanitize. **Không cache kết quả test phụ thuộc runtime, không rerun đến khi pass, không dùng path filter để bỏ qua critical coverage.**

**Ghi nhớ:** Fast lane rút ngắn thời gian tìm lỗi; full infrastructure suite chứng minh các thành phần thật phối hợp đúng. Pipeline đáng tin phải làm được cả hai, đồng thời cho biết **đã chạy tầng nào, đã bỏ qua điều gì, bằng chứng ở đâu và điều kiện nào cho phép merge/release**.


