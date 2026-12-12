# Bàn giao pipeline có báo cáo, log và lệnh tái hiện đầy đủ

## 1. Bối cảnh thực hành: CI xanh có đủ để bàn giao chưa?

Nhóm phát triển một nền tảng học tập có các luồng tích hợp giữa HTTP API, service, PostgreSQL, Kafka/RabbitMQ, Redis và dịch vụ bên ngoài. Bộ test dùng JUnit Jupiter, Spring TestContext, Testcontainers, migration, fixture và các assertion sau commit. Pipeline chạy trên pull request, nhưng khi xảy ra lỗi, người bảo trì chỉ thấy thông báo:

```text
Job integration-test failed
Process completed with exit code 1
```

Không có JUnit XML, không biết test class nào chạy, không có log container, không có bản ghi về Gradle task và Spring profile. Một thành viên chạy `./gradlew test` ở máy cá nhân, kết quả xanh, rồi kết luận “CI không ổn định”. Nhưng `test` có thể không chạy source set `integrationTest`; local còn có thể dùng H2/mock trong khi CI dùng PostgreSQL/Kafka thật.

**Bàn giao một pipeline integration test không chỉ là đưa link đến một job xanh.** Người tiếp nhận cần chứng minh được ba điều:

1. **Coverage có thật:** các integration tests bắt buộc đã được phát hiện, thực thi và không bị bỏ sót.
2. **Kết quả đáng tin:** pass/fail phản ánh business assertion và trạng thái hạ tầng, không che lỗi bằng retry, skip, filter rỗng hoặc báo cáo thiếu.
3. **Điều tra được:** khi fail, có báo cáo, log liên quan, execution metadata và lệnh tái hiện đầy đủ trên máy cá nhân.

Bài thuộc chương **Thực hành tổng hợp** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hướng dẫn thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài. Người học thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo suite ổn định trong CI.

### Kết quả học tập

Sau bài, bạn có thể:

1. Xác định bộ tài liệu/artefact cần bàn giao cho một pipeline integration test.
2. Cấu hình JUnit, Gradle và Testcontainers để chạy đúng suite, giữ báo cáo JUnit XML và HTML.
3. Thiết kế workflow CI có **test, collect evidence và tổng hợp kết quả** kể cả khi một job fail.
4. Đưa correlation ID, tenant/operation ID và container diagnostics vào log mà không lộ dữ liệu nhạy cảm.
5. Bảo đảm các CI shards có manifest bất biến, không chạy thiếu/trùng class.
6. Ghi một **execution record** đủ chính xác để tái chạy đúng task, selector, seed, profile và dependency topology.
7. Viết replay recipe cho Bash và Windows PowerShell, phân biệt chạy một test với chạy cả shard.
8. Phân loại infrastructure failure, test harness failure, product regression và flaky execution.
9. Xây acceptance criteria, checklist, quy trình bàn giao và kế hoạch theo dõi sau bàn giao.

## 2. Sản phẩm bàn giao thực sự gồm những gì?

Một pipeline đủ điều kiện tiếp nhận nên có các thành phần sau:

| Nhóm | Artefact | Điều người nhận có thể kiểm tra |
| --- | --- | --- |
| Phạm vi | Test inventory, tags, task và acceptance scope | Test nào bắt buộc chạy trên PR/main |
| Cấu hình | Gradle/JUnit/Testcontainers và Spring profile | Test chạy bằng dependency thật nào |
| Lịch chạy | CI workflow và shard manifest | Class nào được gán job nào |
| Kết quả | JUnit XML, HTML report hoặc viewer | Test pass/fail/skip, stack trace |
| Chẩn đoán | Sanitized application/worker/container logs | Lỗi xảy ra ở API, DB, broker hay test harness |
| Tái hiện | Commit, command argument list, env allowlist, seed, images | Cách chạy tương đương trên local |
| Reliability | Retry/flake policy, timeout, concurrency limits | Kết quả có đáng tin và ổn định |
| Vận hành | Owner, runbook, artifact retention, escalation | Ai sửa và khi nào cần xử lý |
| Bảo mật | Secret-management và redaction policy | Artefact không rò credentials/dữ liệu người học |

Một pipeline “có test” nhưng không lưu các thông tin trên là **có khả năng chạy**, chưa phải **có khả năng bàn giao và bảo trì**.

### Các tiêu chí không thể thay bằng nhau

- **JUnit XML** xác nhận test case result; không thay thế command hoặc container logs.
- **Job log** cho biết Gradle/runner làm gì; không thay một report có test identity rõ.
- **Screenshot CI màu xanh** không chứng minh test inventory được thực thi đầy đủ.
- **Retry thành công** không xóa thất bại ở attempt trước.
- **Lệnh copy được** không bảo đảm môi trường tương đương nếu profile, JDK hoặc broker khác.
- **Nhiều log** không bằng **log có correlation** và ranh giới dữ liệu rõ.

## 3. Kiến trúc của pipeline bàn giao

```mermaid
flowchart TD
    P["Pull request / commit SHA"] --> D["Discover test inventory"]
    D --> M["Validate manifest / chọn shard"]
    M --> W["CI runner + JDK + Gradle wrapper"]
    W --> T["JUnit integrationTest"]
    T --> S["Spring TestContext"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> K["Kafka/RabbitMQ container"]
    S --> R["Redis / WireMock / storage test"]
    T --> X["JUnit XML + HTML"]
    S --> L["Structured logs + diagnostics"]
    W --> E["Execution record + container metadata"]
    X --> A["Report aggregator"]
    L --> A
    E --> A
    A --> G{"Coverage, test, infrastructure gates"}
    G -->|PASS| OK["Ready to merge / handoff"]
    G -->|FAIL or incomplete| NG["Fail + triage instructions"]
```

Luồng này minh họa ranh giới; một repository không nhất thiết dùng cả Kafka và RabbitMQ. Chỉ khởi động những dependencies **đang tham gia** test contract, không tạo container cho đẹp sơ đồ.

Có ba trục thiết kế phải khớp:

1. **Lifecycle:** Testcontainers start → Flyway/context bootstrap → fixture commit → test operation → async completion → assertion → teardown.
2. **Ownership:** mỗi test/shard biết DB rows/schema, Kafka topic/group, Redis prefix, queue, file root và WireMock journal nào thuộc nó.
3. **Observability:** mọi giao tiếp quan trọng có ID đủ để liên kết HTTP request, DB transaction, message và outbound call.

Nếu không khớp, báo cáo có thể “thất bại đúng” nhưng không chỉ ra nguyên nhân, hoặc test chạm tài nguyên của job khác khiến report không còn đáng tin.

## 4. Scope của lab và giả định công cụ

Trong ví dụ, dự án có Spring Boot, Java 17+ hoặc Java 21, JUnit Jupiter, Spring Data JPA, Flyway, Testcontainers, PostgreSQL, Kafka và WireMock. Ta dùng **Gradle Kotlin DSL** và minh họa **GitHub Actions**. Các phiên bản và package API cần được đối chiếu với repository thực tế; ví dụ là tài liệu học tập, **không phải workflow đã được chạy**.

Giả định tên Gradle task:

```text
:backend:integrationTest
```

Tên này **không tự có** trong mọi dự án. Nó phải được tạo bằng source set/JVM Test Suite hoặc plugin có chức năng tương đương. Nếu repo chỉ có `test` task, phải dùng chính task có test inventory mong muốn; không đổi task để “chạy được” rồi coi là tái hiện CI.

Một cấu trúc dự án minh họa:

```text
backend/
  build.gradle.kts
  src/main/java/com/example/...
  src/main/resources/db/migration/...
  src/integrationTest/java/com/example/it/
    EnrollmentApiIT.java
    EnrollmentOutboxIT.java
    EnrollmentConsumerIT.java
    RejectedEnrollmentIT.java
  src/integrationTest/resources/
    junit-platform.properties
.github/workflows/integration-tests.yml
ci/
  test-manifest.txt
  replay.md
```

Đây là ví dụ **cấu trúc kiến thức**, không phải chỉ dẫn Worker tạo các tệp đó. Khi áp dụng thực tế, chọn một test execution strategy rõ: class-level selectors, JUnit tags hoặc manifest-generated filters; tránh những filters độc lập bị chồng chéo và bỏ sót.

## 5. Xác định contract kiểm thử trước khi viết workflow

Ví dụ luồng **ghi danh học viên**:

- `POST /enrollments` trả response theo contract API.
- PostgreSQL ghi một enrollment trong tenant tương ứng.
- Outbox event `EnrollmentCreated` được commit cùng transaction.
- Publisher chuyển event qua Kafka.
- Consumer cập nhật projection hoặc gửi notification tới HTTP dependency được stub bằng WireMock.
- Một request idempotent không tạo hai **logical business effects**.
- Trường hợp khóa học đóng bị từ chối và không phát message/bản ghi ngoài dự kiến.

### Ma trận ranh giới kiểm chứng

| Boundary | Positive scenario | Negative scenario | Evidence |
| --- | --- | --- | --- |
| API | Request hợp lệ trả 201/200 đúng contract | Invalid/closed course trả 4xx | HTTP status/body, requestId |
| Database | Enrollment/outbox đã commit | Không có committed enrollment mới | SQL query theo tenant/operationId |
| Messaging | Event đúng `eventId` được observer nhận | Không có forbidden event sau completion | Topic/group/offset, event ID, watermark |
| Consumer | Projection cập nhật một lần logic | Duplicate delivery không tạo double effect | DB projection/dedup row |
| HTTP ngoài | Notification đi qua app gateway tới stub | Không có outbound call ngoài contract | WireMock journal |
| Cache/file nếu có | Key/object thuộc namespace được tạo | Không xóa tài nguyên test khác | Redis key/file root |

**Không dùng HTTP 201 làm bằng chứng consumer đã hoàn tất.** Một workflow có thể trả response trước khi outbox publisher chạy. Với async side effects, cần terminal state, consumer attempt probe, offset/watermark hoặc oracle sau commit, tùy contract.

## 6. Xây inventory và chính sách test suite

Trước khi chạy song song, cần biết **bài nào phải chạy**. Một inventory có thể ghi:

```text
com.example.it.EnrollmentApiIT
com.example.it.EnrollmentOutboxIT
com.example.it.EnrollmentConsumerIT
com.example.it.RejectedEnrollmentIT
```

Inventory có thể được khám phá từ test discovery hoặc quản lý trong manifest được kiểm soát. Điều quan trọng là pipeline có thể đối chiếu **discovered → planned → executed**.

### Cách chọn test

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Cùng một Gradle `integrationTest` task | Dễ chạy local/CI | Phải cấu hình đúng source set |
| `@Tag("integration")` | Phân biệt suite theo mục đích | Tags bị quên/áp sai sẽ bỏ sót |
| `--tests FQN` | Replay nhanh một class/method | Filter có thể match 0 tests |
| Static per-shard manifest | Trực quan, dễ tái chạy | Cần cập nhật khi thêm/đổi tên class |
| Planner tự chia theo duration/resource | Cân tải tốt hơn | Cần validation, version và fallback |

**Điều kiện bàn giao:** một test mới phải được tự động discover/assign hoặc CI phải fail vì thiếu phân công. Không được để lỗi quản lý inventory biến thành “green by omission”.

## 7. Gradle: đăng ký integrationTest task rõ ràng

Ví dụ một cấu hình Kotlin DSL cho dự án đã áp dụng `java` plugin, phù hợp kiểu source set truyền thống:

```kotlin
import org.gradle.api.tasks.testing.Test

val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests with real dependencies"
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)

    maxParallelForks = 1
    forkEvery = 0

    reports.junitXml.required.set(true)
    reports.html.required.set(true)

    testLogging {
        events("failed", "skipped")
        showStandardStreams = false
        exceptionFormat = org.gradle.api.tasks.testing.logging
            .TestExceptionFormat.FULL
    }
}
```

**Giới hạn và kiểm tra:**

- Cần có `java` plugin và các configurations từ `test` source set; với Spring Boot/Gradle JVM Test Suite plugin có thể có cách tạo test suite khác.
- `integrationTestImplementation` cần kế thừa dependencies phù hợp; với một dự án cụ thể còn phải kiểm tra test runtime classpath, annotation processing và test fixtures.
- `maxParallelForks=1` chỉ giới hạn Gradle forked test JVMs trong task, **không tắt** JUnit method/class parallelism bên trong JVM.
- `reports.junitXml.required=true` yêu cầu phát report nhưng không đảm bảo test classes thực sự được discover.
- `shouldRunAfter` là ràng buộc thứ tự **nếu cả hai tasks có mặt**, không bắt task `test` phải chạy.
- Với project đa module, task path có thể là `:backend:integrationTest`; nếu chỉ một module, là `integrationTest`.
- JUnit test filters/tags phải được định nghĩa một cách nhất quán với inventory.

Tùy Gradle version, DSL/SourceSet chi tiết có thể cần điều chỉnh; hãy chạy cấu hình ở môi trường thực sau khi dự án đã áp dụng đầy đủ plugins.

## 8. Khóa cấu hình JUnit để CI và local không chạy hai chế độ khác nhau

File mẫu `src/integrationTest/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled=false
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=same_thread
junit.jupiter.testinstance.lifecycle.default=per_method
```

Bắt đầu tuần tự để kiểm chứng fixture và migration, rồi **bật parallelism có chủ đích** sau khi mỗi test có namespace và cleanup an toàn. Ví dụ cấu hình chạy classes đồng thời:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
```

Không đồng thời ghi hai bộ properties trong cùng file. Một execution record phải nêu bộ nào đang áp dụng.

### ResourceLock là khóa ở phạm vi nào?

`@ResourceLock` của JUnit hỗ trợ điều phối những tests được engine/launcher quản lý trong một JVM; nó **không** là distributed lock giữa hai Gradle fork JVMs hoặc các CI shards. Nếu migration làm thay đổi shared PostgreSQL schema hoặc fault test restart Kafka broker chung, cần resource/container riêng hoặc điều phối cấp job.

### Ranh giới sống của Spring context

Spring TestContext có thể cache `ApplicationContext` giữa classes. Testcontainers static `@Container` có thể dừng theo class trong khi context vẫn giữ Hikari DataSource hoặc Kafka listener đến container cũ. Bàn giao pipeline phải ghi **container/context ownership** và cách tránh stale clients; `@DirtiesContext` chỉ nên dùng khi thật cần và phải chấp nhận overhead.

## 9. Testcontainers: phụ thuộc thật và tên tài nguyên riêng

Dùng Testcontainers giúp CI không cần một PostgreSQL/Kafka cố định trên port 5432/9092. Đối với database, ví dụ Spring Boot 3.x/Testcontainers 1.x:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class DatabaseBoundaryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

Đây là **khung cấu hình**, không phải `@SpringBootTest` hoàn chỉnh. Khi đưa vào test thật cần Spring context, repository/fixtures, migration và lifecycle phù hợp. Kafka/RabbitMQ/Redis cũng phải dùng dynamic endpoints/connection factories phù hợp phiên bản đang sử dụng.

### Không hardcode endpoint CI vào recipe local

- `POSTGRES.getJdbcUrl()` trả mapped host/port của Docker environment.
- Kafka bootstrap servers cần được Testcontainers cung cấp đúng topology/listener.
- WireMock thường chạy trên dynamicPort; gateway bean phải lấy đúng base URL.
- Filesystem/object storage root được cấp theo test context hoặc `@TempDir`.

CI có thể dùng Linux runner, local có thể là Docker Desktop trên Windows; **mapped ports không buộc giống**, nhưng test phải gọi đúng loại dependency, image/major version và contract.

## 10. Migration và committed fixture là điều kiện của report đáng tin

Một test chỉ pass khi Hibernate tạo database tạm, nhưng CI sản phẩm dùng Flyway migration, không xác nhận được đường DDL thật. Với repository/API integration:

- Bật Flyway/Liquibase tương đương ứng dụng.
- Đặt Hibernate `ddl-auto=validate` nếu migration là nguồn schema.
- Kiểm tra `flyway_schema_history` hoặc migration metadata sau startup.
- Tránh “chữa” lỗi schema bằng `ddl-auto=create`/`update`.
- Tạo tenant/course/student fixture với IDs riêng, commit trước khi HTTP server/worker thread truy cập.
- Query final state bằng connection/transaction phù hợp; `flush()` không phải `commit()`.

### Mẫu transaction fixture có commit

```java
import org.springframework.transaction.support.TransactionTemplate;

void seedCommitted(TransactionTemplate transactions,
                   Runnable writeFixtures) {
    transactions.executeWithoutResult(status -> writeFixtures.run());
    // Callback hoàn tất và transaction commit trước khi trả về.
}
```

Đây là helper minh họa; transaction manager phải trỏ đúng DataSource và callback không được tự chuyển công việc sang background thread chưa hoàn tất. Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP server xử lý ở thread/transaction khác, nên rollback ở JUnit test thread **không rollback** server transaction hoặc Kafka consumer transaction.

**Bàn giao:** ghi rõ nơi tạo fixture, ai sở hữu state, cách chờ async completion và cách cleanup committed rows nếu test fail.

## 11. Namespace cho các CI shards và test cases

Trong CI parallel execution, không dùng:

```text
tenant-1
enrollments-test   (shared Kafka topic)
test-group         (shared consumer group)
course:42          (shared Redis key)
build/report.csv   (shared file path)
```

Thay bằng ID theo test owner:

```text
run:    ci-<run-id>-<attempt>
shard:  shard-<index>
test:   <random UUID token>

PostgreSQL: tenant_id = UUID unique per test
Kafka:      topic it.enrollment.<token>
            consumer group it.consumer.<token>
RabbitMQ:   queue it.notifications.<token>
Redis:      key prefix it:<token>:
Files:      owned @TempDir/<token>/
WireMock:   server/journal owned by test/context
```

CI `run_id` và shard index hữu ích để chẩn đoán, nhưng nếu runner retry hoặc hai methods chạy cùng lúc, vẫn cần ID test riêng. Topic name/identifier phải tuân thủ giới hạn ký tự/độ dài của provider; PostgreSQL schema names có giới hạn identifier bytes.

### Điều kiện cleanup

1. Chờ operation/worker terminal và observer completion.
2. Đóng consumers, streams và kết nối liên quan.
3. Chỉ xóa rows/keys/topics/files thuộc test owner.
4. Không gọi `TRUNCATE CASCADE`, `FLUSHDB`, purge queue hoặc WireMock `resetAll()` trên resource dùng chung.
5. Có TTL/ephemeral environment hoặc janitor cho resource mồ côi sau CI process bị kill; `@AfterEach` không chạy sau hard kill.

Namespace không tự làm test “exactly-once”; assertions vẫn phải phân biệt physical delivery/retry với logical business effect.

## 12. Định nghĩa oracle và bằng chứng hoàn tất

Trong integration tests, một assertion mạnh thường cần ba phần:

- **Positive control:** chứng minh observer/endpoint thật sự kết nối đúng resource.
- **Business oracle:** dữ liệu/sự kiện/lời gọi được kỳ vọng hoặc bị cấm, lọc theo `tenantId`/`operationId`/`eventId`.
- **Completion boundary:** chứng minh workflow đã hoàn tất hoặc đã đi qua mốc quan sát, không chỉ poll quá sớm.

Ví dụ khi kiểm tra “không publish event”:

```java
// Minh họa logic, không phải code runnable độc lập.
triggerRejectedEnrollment(operationId);

// Đợi API/worker/outbox quyết định cuối cùng. Nếu pipeline
// có retry bất đồng bộ, phải chứng minh retry không còn pending.
awaitTerminalDecision(operationId);

assertEquals(0L, outboxQueries.committedForbiddenEvents(operationId));
assertEquals(0L, brokerObserver.forbiddenEventsObserved(operationId));
```

`await().untilAsserted(() -> assertEquals(0, count))` ngay sau request có thể pass tức thì trước khi producer làm việc. Không dùng một `consumer.poll(100ms)` rỗng để chứng minh Kafka chưa publish: consumer có thể chưa assigned partition hoặc đọc sai offset/group.

Với at-least-once messaging, số physical message deliveries có thể lớn hơn một. Nếu contract là **một logical enrollment/notification**, assert database/idempotency outcome sau completion, đồng thời ghi số attempts riêng cho chẩn đoán.

## 13. Thiết kế log theo ranh giới tích hợp

Một log hữu ích phải trả lời **request nào, test nào, transaction/event nào, tại boundary nào**.

Các fields gợi ý:

| Field | Ví dụ synthetic | Ý nghĩa |
| --- | --- | --- |
| `runId` | `ci-298-1` | CI run/attempt |
| `shardId` | `shard-2` | Job/partition của suite |
| `testId` | `EnrollmentApiIT.rejectsClosedCourse` | Test owner |
| `tenantId` | UUID test | Phân biệt dữ liệu |
| `operationId` | `op-c4f...` | Một hành động logic |
| `eventId` | `evt-a9e...` | Kafka/RabbitMQ logical event |
| `traceId` | Correlation trace | Nối API → worker |
| `component` | `outbox-publisher` | Nơi log được phát |
| `phase` | `db-commit` / `consumer-ack` | Mốc xử lý |
| `attempt` | `2` | Retry/delivery attempt |
| `elapsedMs` | `312` | Thời lượng một phase |

Một log mẫu đã giảm dữ liệu:

```json
{"level":"INFO","component":"enrollment-api","runId":"ci-298-1","shardId":"shard-2","operationId":"op-1","phase":"http-accepted","status":201}
{"level":"INFO","component":"outbox","runId":"ci-298-1","operationId":"op-1","eventId":"evt-1","phase":"db-committed"}
{"level":"INFO","component":"kafka-consumer","runId":"ci-298-1","operationId":"op-1","eventId":"evt-1","attempt":1,"phase":"projection-committed"}
```

Đây là schema ví dụ, không phải format mặc định của Spring. Log application thật có thể dùng SLF4J MDC, OpenTelemetry/span attributes hoặc structured logging facilities tương ứng.

### Correlation qua async boundary

ThreadLocal/MDC của HTTP request **không tự lan** sang Kafka listener hoặc executor thread. Khi cần truy vết, truyền correlation ID qua message headers/payload có validation, rồi set/clear MDC theo lifecycle worker. Không được xem `X-Test-Run` hoặc `tenantId` do client cung cấp là nguồn quyền authorization; quyền tenant phải kiểm tra theo authenticated principal.

## 14. Log level, dữ liệu nhạy cảm và tín hiệu vừa đủ

Không bật DEBUG/TRACE cho mọi package trong toàn bộ CI vì:

- Log khổng lồ làm artifact upload chậm.
- Hibernate bind-parameter logs có thể chứa PII.
- Token, JDBC URL credentials, HTTP authorization headers có thể lộ.
- Thêm I/O/logging có thể thay timing của race test.
- Stack traces nhiễu che lỗi đầu tiên.

Chính sách đề xuất:

- Mặc định INFO/WARN cho lifecycle và domain phases quan trọng.
- ERROR với failure reason, correlation ID và exception chain.
- DEBUG có điều kiện cho class/namespace đang điều tra.
- Không ghi raw JWT, password, API key, refresh token, signed object URLs, email/phone thật.
- Redact HTTP bodies/headers và Testcontainers logs nếu chứa secrets.
- Giới hạn artifact retention và quyền truy cập theo chính sách công ty.

Lưu **tên** secret cần cấp, không lưu giá trị secret. Một replay recipe không được chứa `-Ppassword=...` hoặc `Authorization: Bearer ...` trong lệnh copy.

## 15. Báo cáo JUnit XML và HTML: tối thiểu phải có

Gradle Test task thường xuất JUnit XML và HTML ở đường dẫn theo task, ví dụ:

```text
backend/build/test-results/integrationTest/*.xml
backend/build/reports/tests/integrationTest/index.html
```

Đây là paths minh họa của một Gradle multi-module build; CI phải dùng đường dẫn **đúng thực tế**, không sao chép `build/test-results/test` cho task khác.

Một JUnit-style XML mẫu:

```xml
<testsuite name="com.example.it.EnrollmentApiIT"
           tests="2" failures="1" skipped="0" time="13.27">
  <testcase classname="com.example.it.EnrollmentApiIT"
            name="createsEnrollment" time="5.31"/>
  <testcase classname="com.example.it.EnrollmentApiIT"
            name="rejectsClosedCourse" time="7.96">
    <failure message="Expected no forbidden events">
      AssertionError: found unexpected eventId=evt-1
    </failure>
  </testcase>
</testsuite>
```

Các thông tin cần thu:

- Test identity: package/class/method hoặc invocation tương ứng.
- Result: passed, failed/error, skipped/aborted.
- Thời lượng và timestamp/run identity khi khả dụng.
- Failure message và stack trace, đã kiểm soát dữ liệu nhạy cảm.
- Artifact nguồn: shard nào, commit SHA nào, Gradle task nào.
- Retry attempts: attempt gốc và rerun được phân biệt.

**Không cộng `testsuite.time` và toàn bộ `testcase.time` nếu chúng đo cùng executions.** Khi JUnit/Gradle chạy song song, tổng thời lượng testcase cũng không đồng nghĩa job wall time. Báo cáo nên tách hai loại số đo.

## 16. Bàn giao báo cáo phải chứng minh test được chạy thật

Có ba tập khác nhau:

- `D` — tất cả integration test classes được discovery ở commit.
- `A_s` — classes được planner gán cho shard `s`.
- `E_s` — classes/invocations JUnit thực sự chạy trong shard `s`.

Khi mặc định mỗi class chạy ở một shard:

\[
\bigcup_s A_s = D,\qquad A_i \cap A_j = \varnothing\;(i \ne j).
\]

Sau khi chạy, phải so `E_s` với `A_s` theo chính sách disabled/skipped tests. Một manifest hợp lệ không chứng minh JUnit/Gradle đã chạy đầy đủ.

**Các cách pipeline báo xanh giả:**

- Test class mới được thêm nhưng không có trong shard manifests.
- `--tests` pattern không match và test task chạy 0 tests.
- Một shard fail trước khi tạo XML; aggregator chỉ tính 0 failures từ các XML còn lại.
- Test bị `@Disabled`/condition skip mà không ai biết.
- Một CI job bị cancel hoặc time out, report upload không thực hiện.
- Rerun pass được ghi đè lên attempt fail.
- Gradle task `NO-SOURCE` hoặc `UP-TO-DATE` trong khi pipeline kỳ vọng thực thi lại.

**Fail closed:** thiếu manifest, thiếu required JUnit XML, missing test, incomplete shard hoặc failure phải làm stage **FAIL/INCOMPLETE**, không được xem là PASS.

## 17. Shard manifest và test inventory

Một manifest minh họa:

```text
# ci/shards/shard-0.txt
com.example.it.EnrollmentApiIT
com.example.it.RejectedEnrollmentIT

# ci/shards/shard-1.txt
com.example.it.EnrollmentOutboxIT
com.example.it.EnrollmentConsumerIT
```

Đây là cách trình bày **hai file riêng** trong một code block; mỗi file thực tế chỉ chứa các class names thuộc chính nó. Khi suite lớn, planner có thể phân phối classes theo p50/p90 thời lượng và footprint PostgreSQL/Kafka, nhưng một plan phải gắn version/commit và có thể tái chạy sau này.

### Kiểm tra trước khi chạy

1. `shardIndex` hợp lệ và file manifest thuộc index đó tồn tại/không rỗng.
2. Mỗi class ID là fully-qualified, được test discovery nhận biết.
3. Không trùng class giữa shards nếu không có intentional duplication.
4. Union của manifest khớp danh sách discovered tests.
5. Tất cả jobs dùng cùng commit/plan version.
6. Mỗi test có ownership rõ cho fixture, topic/group/cache key/file root.

Khi mỗi shard dùng shared broker/DB, cần namespace và giới hạn concurrency; có shard riêng không đồng nghĩa broker/resource riêng.

## 18. Gradle -P, -D và test worker JVM

| Nguồn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Project property | `-PitSeed=41852` | Build script có thể đọc bằng `providers.gradleProperty` |
| Gradle JVM property | `-Dkey=value` | Không mặc định forward vào forked test JVM |
| Environment | `IT_RUN_ID=ci-298` | Test process thường kế thừa, trừ khi override |
| `Test.systemProperty` | `systemProperty("it.run.seed", "41852")` | Giá trị đến test JVM |
| `Test.environment` | `environment("IT_RUN_ID", "...")` | Giá trị đến process test |

Bổ sung vào task `integrationTest` để truyền seed và JUnit parallel flag:

```kotlin
tasks.named<Test>("integrationTest") {
    val seed = providers.gradleProperty("itSeed")
        .orElse("41852")
    val parallel = providers.gradleProperty("itParallel")
        .orElse("false")

    systemProperty("it.run.seed", seed.get())
    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        parallel.get()
    )
    systemProperty("user.timezone", "UTC")
}
```

`itParallel` chỉ điều khiển **enabled**; mode/classes/strategy/threads còn phải ghi và áp dụng riêng. Với Spring profile có thể dùng `SPRING_PROFILES_ACTIVE` hoặc test JVM system property; tránh hai nguồn mâu thuẫn.

**Không truyền password/token qua command arguments** kiểu `-Ppassword=...`: chúng có thể lộ qua process listing, CI logs, terminal history hoặc build scans. Dùng secret store/env injection thích hợp và chỉ ghi tên secret, không ghi giá trị.

## 19. Workflow GitHub Actions minh họa: chạy hai shards và giữ artifacts

Mẫu dưới giả định repository **đã có** task `:backend:integrationTest` và có hai manifest ở `ci/shards/shard-0.txt`, `shard-1.txt`. Không coi đây là pipeline đã chạy; tên task, Java version, đường dẫn báo cáo và workflow action versions phải được kiểm chứng trong dự án thật.

```yaml
name: Integration verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    strategy:
      fail-fast: false
      matrix:
        shard: [0, 1]

    env:
      IT_RUN_ID: "gh-${{ github.run_id }}-${{ github.run_attempt }}"
      IT_SHARD: "${{ matrix.shard }}"
      IT_SEED: "41852"
      SPRING_PROFILES_ACTIVE: integration

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Capture non-secret execution metadata
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p ci-evidence
          manifest="ci/shards/shard-$IT_SHARD.txt"
          test -s "$manifest"
          cp "$manifest" ci-evidence/shard-classes.txt

          {
            printf 'commit=%s\n' "$GITHUB_SHA"
            printf 'runId=%s\n' "$IT_RUN_ID"
            printf 'shard=%s\n' "$IT_SHARD"
            printf 'task=%s\n' ':backend:integrationTest'
            printf 'seed=%s\n' "$IT_SEED"
            printf 'profile=%s\n' "$SPRING_PROFILES_ACTIVE"
            printf 'shell=bash\n'
            java -version 2>&1
          } > ci-evidence/invocation.txt

          sha256sum "$manifest" > ci-evidence/manifest.sha256

      - name: Run selected classes
        shell: bash
        run: |
          set -uo pipefail
          mkdir -p ci-evidence
          args=()

          while IFS= read -r testClass || [[ -n "$testClass" ]]; do
            [[ -z "$testClass" || "$testClass" == \#* ]] && continue
            args+=(--tests "$testClass")
          done < ci-evidence/shard-classes.txt

          if [[ ${#args[@]} -eq 0 ]]; then
            echo "Empty shard manifest" >&2
            exit 2
          fi

          ./gradlew :backend:integrationTest \
            "${args[@]}" \
            "-PitSeed=$IT_SEED" -PitParallel=false \
            --no-daemon --stacktrace \
            2>&1 | tee ci-evidence/gradle.log

          rc=${PIPESTATUS[0]}
          printf '%s\n' "$rc" > ci-evidence/test-exit-code.txt
          exit "$rc"

      - name: Upload evidence even after failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-shard-${{ matrix.shard }}
          if-no-files-found: warn
          path: |
            ci-evidence/
            backend/build/test-results/integrationTest/
            backend/build/reports/tests/integrationTest/
          retention-days: 14
```

Mẫu này sử dụng array arguments trong Bash để tránh lỗi quote của các `--tests` selectors. `tee` lưu stdout/stderr của Gradle vào `ci-evidence/gradle.log`; `PIPESTATUS[0]` lấy status của Gradle để job thực sự fail khi test fail.

`fail-fast: false` giúp các shard khác tiếp tục để thu đủ evidence khi một shard thất bại. Nó **không** bỏ qua failure. `if: always()` giúp upload artifacts ngay cả khi test step fail; trong các trường hợp runner bị kill cứng, job bị hủy hoặc disk full, artifact vẫn có thể thiếu và phải được aggregator phát hiện.

### Những phần workflow cần hoàn thiện khi bàn giao

- Validator đối chiếu discovered inventory với union/disjoint manifests trước khi thực thi.
- Coverage validator kiểm tra JUnit XML match những classes được giao.
- Aggregator xác định mọi shard complete/fail/cancelled.
- Container logs và Spring structured logs có redaction.
- Thông tin image digests, Spring profile, JUnit mode, fixture namespace và resource budget.
- Đường dẫn artifacts chính xác cho multi-module project và retention theo policy.

Không tuyên bố “đã cấu hình đầy đủ” chỉ vì copy workflow này. Test workflow bằng cả một **run PASS và một run cố ý FAIL**, xác nhận report/gate thật.

## 20. Đừng để tee che exit code

Có hai cách đúng khi dùng Bash:

**Cách A — pipefail để pipeline fail:**

```bash
set -euo pipefail
./gradlew :backend:integrationTest \
  --stacktrace 2>&1 | tee ci-evidence/gradle.log
```

**Cách B — lấy exit code của Gradle, ghi vào evidence rồi trả lại:**

```bash
set -uo pipefail
./gradlew :backend:integrationTest \
  --stacktrace 2>&1 | tee ci-evidence/gradle.log
gradle_status=${PIPESTATUS[0]}
printf '%s\n' "$gradle_status" > ci-evidence/test-exit-code.txt
exit "$gradle_status"
```

Với cách B, không bật `set -e` ở đoạn bao quanh lệnh Gradle vì cần chạy tiếp để ghi failure exit status. Ngược lại, steps chuẩn bị environment/manifest nên dùng `set -euo pipefail` để dừng khi gặp lỗi.

Không dùng `continue-on-error: true` mà quên một final gate; như vậy test thất bại có thể không làm pipeline đỏ.

## 21. Validate manifests trước và sau execution

Một validator có thể thực hiện logic:

```text
input:
  discoveredClasses: inventory ở commit hiện hành
  assignedManifests: shard-0.txt, shard-1.txt

preflight:
  manifest files tồn tại và có selectors hợp lệ
  all selected class IDs thuộc discoveredClasses
  union(manifests) == discoveredClasses
  intersection(manifests) == empty
  same source commit + plan version

post-execution:
  mọi expected shard có invocation + JUnit XML
  mọi required class có actual testcase outcome
  fail nếu class bị missing/disabled trái policy
  fail nếu job incomplete, timed out, cancelled hoặc test failed
```

Một class trong manifest nhưng không có testcase trong XML cần được điều tra: condition skip, tag filter, no source, discovery error, before-all failure hoặc incomplete job. **Không dùng tên file manifest làm bằng chứng test thực sự được chạy.**

## 22. Thu container và application logs theo owner

Ngoài JUnit XML cần logs có phạm vi:

- PostgreSQL startup, migration/SQLSTATE, connection-pool errors.
- Kafka/RabbitMQ startup, assignment, offset, route, ack/retry và DLQ.
- Redis cache namespace, TTL/eviction nếu liên quan.
- WireMock request journal đã redact/filtered theo operationId.
- Spring logs từ API/service/background worker kèm traceId/eventId.
- Docker resource metrics, Hikari pool wait và Kafka lag nếu nghi contention.

Với Testcontainers (ví dụ tương thích Testcontainers 1.x):

```java
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.output.Slf4jLogConsumer;

class ContainerDiagnostics {

    static void capture(PostgreSQLContainer<?> postgres) {
        var logger = LoggerFactory.getLogger("it.postgres");
        postgres.followOutput(
            new Slf4jLogConsumer(logger).withPrefix("postgres-it"));
    }
}
```

Gọi khi container còn sống và kiểm tra log đến file/console đã upload. Không assume mọi log tự xuất hiện trong artifact chỉ vì đã gọi `followOutput`. Khi một container bị dừng và xóa trước khi thu dữ liệu, `getLogs()` có thể không còn khả dụng; nên capture theo lifecycle.

**Bảo mật:** JPA bind parameters, HTTP headers và Kafka payload có thể chứa secret hoặc dữ liệu học viên. Chỉ dùng synthetic fixtures, masking và quyền truy cập/retention thích hợp.

## 23. Tổng hợp kết quả fail closed, kể cả khi shard thất bại

Một aggregator cần:

1. Biết số shard và manifest artifacts dự kiến.
2. Đọc status của từng job: success/failure/cancelled/timed-out.
3. Xác minh có invocation record và `test-exit-code` của từng shard.
4. Xác minh JUnit XML tồn tại, parse được và chứa expected tests.
5. Kiểm tra missing/duplicate classes và skipped/aborted theo policy.
6. Tổng hợp failures/errors/retries và elapsed wall-time đúng.
7. Hiển thị links tới logs và replay instructions.
8. Fail stage nếu bất kỳ required shard không complete hoặc không PASS.

Ví dụ job phía sau matrix (đặt cùng `jobs` của workflow ở phần 19):

```yaml
  summarize:
    runs-on: ubuntu-latest
    if: always()
    needs: [integration]

    steps:
      - uses: actions/download-artifact@v4
        with:
          pattern: integration-shard-*
          path: downloaded
          merge-multiple: false

      - name: Verify mandatory artifacts
        shell: bash
        run: |
          set -euo pipefail
          for shard in 0 1; do
            root="downloaded/integration-shard-$shard"
            test -s "$root/ci-evidence/invocation.txt"
            test -s "$root/ci-evidence/shard-classes.txt"
            test -s "$root/ci-evidence/test-exit-code.txt"
            test "$(cat "$root/ci-evidence/test-exit-code.txt")" = 0

            find "$root/backend/build/test-results/integrationTest" \
              -name '*.xml' -type f | grep -q .
          done
```

Đây là **kiểm tra cơ sở**, chưa thay thế analyzer parse XML và so manifest/executed inventory. Đường dẫn sau `download-artifact` cần xác minh theo cơ chế zip/path preservation thực tế của workflow. Nếu artifact thiếu do job không hoàn tất, bước này phải fail.

Tổng job status từ CI provider là một bằng chứng **bổ sung** cho XML: test cases có thể pass nhưng post-test teardown hoặc security scan fail. Trong GitHub Actions, `needs.integration.result` phản ánh trạng thái dependency job; có thể hiển thị và kiểm tra cùng artifact completeness.

## 24. Đọc JUnit XML như dữ liệu có cấu trúc

Một analyzer không nên chỉ tìm chuỗi `<failure>` bằng grep. JUnit XML có thể có `<testsuite>` hoặc `<testsuites>` root, nested/parameterized tests, `<failure>`, `<error>`, `<skipped>`, và durations ở nhiều cấp.

### Thuật toán tổng hợp

```text
expectedShards = all shards in frozen plan
finalStatus = PASS

for shard in expectedShards:
    verify immutable manifest and invocation are present
    verify job status and test exit code are known
    if missing/incomplete/cancelled/failed:
        mark shard INCOMPLETE or FAIL
        finalStatus = FAIL
        continue collecting available evidence

    xmlFiles = list required JUnit XML reports
    if empty or malformed:
        mark shard INCOMPLETE
        finalStatus = FAIL

    cases = parse XML using a proper XML parser
    count passed, failed, errors, skipped/aborted
    collect classname, name, outcome, attempt, duration
    compare executed identities with assigned manifest
    if missing mandatory tests, forbidden skips or failures:
        finalStatus = FAIL

write summary by shard and test identity
write links to invocation, container logs, full JUnit reports
return nonzero if finalStatus != PASS
```

**Lưu ý:**

- Nested tests có thể thay đổi biểu diễn `classname`; normalization phải đúng theo runner.
- Parameterized/dynamic tests có thể sinh nhiều invocations từ một class.
- Retry plugin có thể tạo nhiều XML entries cho một test, phải lưu attempt number.
- `testsuite.time` có thể bao gồm `testcase.time`; không cộng cả hai làm elapsed stage.
- Một failure trong `@BeforeAll` có thể được xuất ở mức container/suite.
- Missing report là incomplete execution, không phải zero failures.

Nếu XML parser fail hoặc report bị cắt, aggregator phải fail closed.

## 25. Metrics cho báo cáo vận hành

Một bảng minh họa (không phải dữ liệu đo thật):

| Shard | Assigned classes | Executed cases | Failures | Skipped | Job time | Outcome |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 0 | 2 | 9 | 0 | 0 | 3m20s | PASS |
| 1 | 2 | 11 | 1 | 0 | 5m18s | FAIL |
| **Total** | **4** | **20** | **1** | **0** | **5m18s critical path** | **FAIL** |

Shards chạy song song nên elapsed stage thường do **shard chậm nhất** quyết định, cộng queue/aggregation. Tổng runner-minutes là chỉ số chi phí khác.

Theo dõi thêm:

- Stage elapsed p50/p95, critical shard và imbalance ratio.
- Duration p50/p90 theo class; startup container/context overhead.
- Planned/discovered/executed counts và number of skipped/aborted.
- Rerun count, attempts failed trước khi pass.
- Docker startup errors, DB pool wait, Kafka consumer lag.
- Artifact bytes/retention và log volume.

Nếu stage chậm, phải tách queue, Gradle build, Spring context, Testcontainers startup, test execution và upload. Chuyển test class giữa shards không chữa được Docker host thiếu RAM hoặc broker shared bị saturate.

## 26. Execution record: giữ điều kiện cho lệnh tái hiện

Một record máy đọc được (chỉ minh họa, phải thay giá trị bằng metadata thật):

```yaml
schemaVersion: 1
run:
  id: "ci-298"
  shardIndex: 1
  shardCount: 2
  attempt: 1
source:
  commitSha: "<actual-commit>"
  workingTree: clean
execution:
  shell: bash
  workingDirectory: "repository root"
  executable: "./gradlew"
  arguments:
    - ":backend:integrationTest"
    - "--tests"
    - "com.example.it.EnrollmentConsumerIT"
    - "-PitSeed=41852"
    - "-PitParallel=false"
    - "--no-daemon"
    - "--stacktrace"
  manifest: "ci/shards/shard-1.txt"
  manifestSha256: "<actual-checksum>"
  jdk: "Temurin 21"
  springProfiles: [integration]
  timezone: UTC
  junitParallelEnabled: false
  gradleForks: 1
  seed: 41852
dependencies:
  postgresImage: "<actual-image-ref-or-digest>"
  kafkaImage: "<actual-image-ref-or-digest>"
  mappedPorts: "dynamic; not reused on local"
fixtures:
  namespace: "generated per test owner"
  migrationVersion: "<actual-version>"
  committedBeforeHttp: true
artifacts:
  junitXml: "junit/integration-shard-1"
  gradleLog: "logs/integration-shard-1"
  containerLog: "containers/integration-shard-1"
result:
  exitCode: 1
  completed: true
secrets:
  requiredNames: ["TEST_PROVIDER_API_KEY"]
  valuesRecorded: false
```

Với shard có nhiều classes, record nên trỏ đến **manifest bất biến** và ghi checksum thay vì danh sách selector rời rạc dễ sai. Record cần chứng minh:

- **What:** commit, test inventory/task, selector/tags, shard ID.
- **How:** executable, argument array, working directory, shell, JDK, profiles, JUnit/Gradle concurrency.
- **With what:** dependency image refs, migration/schema, seed, fixture namespace và feature flags.
- **What happened:** exit code, expected/observed cases, logs, report status.
- **Security:** tên biến secret cần cung cấp, không có giá trị.

Một command string là cách hiển thị thuận tiện nhưng argument array giữ semantic của flags/quotes tốt hơn khi chuyển giữa Bash và PowerShell.

## 27. Replay một test class trên Linux/macOS

Lệnh mẫu khi CI thất bại ở `com.example.it.EnrollmentConsumerIT`, profile `integration`, seed 41852, task `:backend:integrationTest`:

```bash
git rev-parse HEAD
git status --short
./gradlew --version
docker info

SPRING_PROFILES_ACTIVE=integration \
IT_RUN_ID=local-repro-001 \
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentConsumerIT' \
  -PitSeed=41852 \
  -PitParallel=false \
  --no-daemon --stacktrace --info
```

Chỉ chạy từ đúng working directory/commit của CI. `-PitSeed` và `-PitParallel` có tác dụng đến test JVM **nếu build script map đúng** như phần 18. Nếu CI dùng full shard manifest và JUnit parallelism khác, single-class command này chỉ là bước khoanh vùng, **không tương đương toàn bộ CI run**.

### Phép kiểm chứng sau khi chạy local

- Task đúng và có tests được discover/execute; không xem exit 0 với 0 tests là pass.
- JUnit XML có class/method cần kiểm tra.
- Spring profile, database engine/migration và Kafka topic/group đúng.
- Positive controls của dependency observers hoạt động.
- Kết quả phân loại `SAME_FAILURE`, `DIFFERENT_FAILURE`, `PASS` hoặc `INFRA_FAILURE`.
- Ghi các khác biệt về JDK, OS, Docker topology, worker count, seed và resource load.

Không copy CI Docker mapped port/hostname sang local; Testcontainers phải cung cấp endpoint mới.

## 28. Replay trên Windows PowerShell

PowerShell có cách quote, biến môi trường và continuation khác Bash. Để tránh sai cú pháp, dùng lệnh một dòng:

```powershell
git rev-parse HEAD
git status --short
.\gradlew.bat --version
docker info

$oldProfile = $env:SPRING_PROFILES_ACTIVE
$oldRunId = $env:IT_RUN_ID

try {
    $env:SPRING_PROFILES_ACTIVE = "integration"
    $env:IT_RUN_ID = "local-repro-001"

    & .\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentConsumerIT" -PitSeed=41852 -PitParallel=false --no-daemon --stacktrace --info

    if ($LASTEXITCODE -ne 0) {
        Write-Output "Gradle exit code: $LASTEXITCODE"
    }
}
finally {
    if ($null -eq $oldProfile) {
        Remove-Item Env:\SPRING_PROFILES_ACTIVE -ErrorAction SilentlyContinue
    } else {
        $env:SPRING_PROFILES_ACTIVE = $oldProfile
    }
    if ($null -eq $oldRunId) {
        Remove-Item Env:\IT_RUN_ID -ErrorAction SilentlyContinue
    } else {
        $env:IT_RUN_ID = $oldRunId
    }
}
```

Đây là template, không phải command đã được chạy trên repository. Nếu đường dẫn chứa khoảng trắng, `Set-Location "D:\...\repository"` với **đường dẫn thực tế** trước khi chạy. Không ghi credentials vào command/history/logs. PowerShell snippet hiển thị exit code; trong automation, cần propagate nonzero status lên pipeline thay vì chỉ in.

## 29. Replay full shard khi lỗi do interaction giữa tests

Bash dùng manifest đúng commit/plan version:

```bash
manifest='ci/shards/shard-1.txt'
test -s "$manifest"

args=()
while IFS= read -r testClass || [[ -n "$testClass" ]]; do
  [[ -z "$testClass" || "$testClass" == \#* ]] && continue
  args+=(--tests "$testClass")
done < "$manifest"

if [[ ${#args[@]} -eq 0 ]]; then
  echo "Empty manifest" >&2
  exit 2
fi

SPRING_PROFILES_ACTIVE=integration \
IT_RUN_ID=local-full-shard \
./gradlew :backend:integrationTest \
  "${args[@]}" \
  -PitSeed=41852 -PitParallel=false \
  --no-daemon --stacktrace
```

PowerShell với argument array:

```powershell
$classes = @(Get-Content -LiteralPath ".\ci\shards\shard-1.txt" |
    Where-Object { $_.Trim() -ne "" -and
                   -not $_.Trim().StartsWith("#") })

if ($classes.Count -eq 0) {
    throw "No classes in manifest"
}

$gradleArgs = @(":backend:integrationTest")
foreach ($testClass in $classes) {
    $gradleArgs += @("--tests", $testClass.Trim())
}
$gradleArgs += @("-PitSeed=41852", "-PitParallel=false",
                 "--no-daemon", "--stacktrace")

& .\gradlew.bat @gradleArgs
if ($LASTEXITCODE -ne 0) {
    throw "Shard failed: $LASTEXITCODE"
}
```

Trong local replay, lấy manifest đã **được lưu trong CI failure artifacts**. Nếu planner đã cân lại classes ở commit sau, không dùng manifest mới.

Nếu class riêng pass nhưng full shard fail, kiểm tra shared fixtures, cached context, Redis prefix, Kafka group/offset, WireMock reset và pool/CPU pressure. Đừng quy kết sản phẩm đúng chỉ vì lỗi biến mất khi giảm tải.

## 30. Runbook phân loại failure signature

| Dấu hiệu | Ưu tiên kiểm tra | Tránh làm |
| --- | --- | --- |
| Docker startup fail | Daemon, image pull, CPU/RAM/disk | Sửa service nghiệp vụ |
| Flyway migration fail | History, SQLSTATE, schema | Tắt migration, bật `ddl-auto=create` |
| PostgreSQL connection timeout | Pool, DB connections, shard count | Tăng timeout vô hạn |
| Kafka observer rỗng | Topic/group/assignment/offset | Kết luận không publish quá sớm |
| Duplicate notification | Event ID, attempts, dedup row, HTTP journal | Đếm physical deliveries là logical effects |
| WireMock 404 | Gateway URL và request journal | Reset shared server vô điều kiện |
| Redis key biến mất | Key prefix/eviction/cleanup của test khác | Tắt parallelism vĩnh viễn |
| File export bị ghi đè | Owned temp root, open handles | Xóa cả workspace |
| CI-only flaky | Manifest, fixture ownership, pool metrics | Bỏ qua vì “máy local xanh” |
| Artifact thiếu | Upload condition, job cancellation, paths | Gán “0 failures = pass” |
| Gradle exit 0, không có tests | Test filter, source set, discovery | Báo green gate |

Khi local không tái hiện, báo:

```text
REPRO_STATUS=PARTIAL
CI_OUTCOME=FAILED
LOCAL_OUTCOME=PASSED
MATCHED=commit, task, test class, JDK, seed
NOT_MATCHED=CI parallel workload, Kafka shared capacity
EVIDENCE=JUnit XML, invocation, container logs
NEXT_ACTION=rerun full shard on comparable runner
            and inspect consumer assignment/DB pool
```

Một local PASS với điều kiện khác không bác bỏ CI failure.

## 31. Thử nghiệm đường FAIL trước khi nghiệm thu workflow

Một pipeline chỉ được xác nhận bởi một green run chưa đủ an toàn. Thử các tình huống thất bại có chủ đích trong **môi trường test disposable**, rồi khôi phục code/config:

1. **Assertion cố ý sai:** JUnit XML chứa failure, Gradle exit nonzero, pipeline FAIL và logs được upload.
2. **Docker unavailable hoặc image pull fail:** job báo setup/infrastructure failure, không báo business tests PASS.
3. **Flyway migration bị mismatch:** context fail rõ; Hibernate không tự tạo schema để che lỗi.
4. **Manifest không tồn tại:** preflight fail trước khi test chạy.
5. **Manifest rỗng:** không cho phép task chạy 0 tests rồi pass.
6. **Class selector sai:** discovery/filter hoặc post-execution coverage validator fail.
7. **Thiếu required JUnit XML:** aggregator đánh dấu INCOMPLETE.
8. **Một shard bị cancelled/timeout:** tổng hợp không lấy kết quả của những shards còn lại để báo xanh.
9. **Kafka observer nhìn sai topic/group:** positive control phải fail, không được pass negative assertion giả.
10. **Thử redaction bằng token synthetic:** pipeline không phân phối raw token trong artifact khi policy yêu cầu mask.
11. **Hai shards dùng chung Redis fixture:** isolation control phát hiện collision rồi thay bằng prefix riêng.
12. **Attempt đầu fail, rerun pass:** report vẫn giữ failed attempt và reliability metric.
13. **Teardown lỗi sau các tests pass:** exit/status không che infrastructure cleanup failure quan trọng.

### Ma trận Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Business assertion sai | Run integrationTest | Job FAIL, XML/log có failure |
| Docker không khả dụng | Testcontainers khởi động | Setup error, không fake PASS |
| Không có manifest | CI preflight | Job FAIL với lý do rõ |
| Selector không match | Gradle run | Coverage validator FAIL |
| Missing XML | Summary step | Stage INCOMPLETE/FAIL |
| Một shard cancelled | Aggregator | Không báo pass chỉ từ shard còn lại |
| Worker chưa terminal | Negative oracle | Không pass sớm khi chưa có evidence |
| Cache prefix collision | Parallel CI | Isolation test phát hiện |
| Synthetic secret marker trong output | Artifact scan/redaction | Không lộ marker ngoài phạm vi cho phép |
| Retry PASS sau FAILED | Tổng hợp attempts | Failed attempt vẫn được tính |

**Đừng dùng credentials thật hoặc thay đổi database đang phục vụ người dùng** để thử fail-path. Sau thử nghiệm, khôi phục các faults/test selectors/migration theo đúng policy trước khi bàn giao chính thức.

## 32. Bộ hồ sơ bàn giao và trách nhiệm người nhận

Gói bàn giao nên có một bảng metadata ngắn:

| Mục | Giá trị phải xác nhận |
| --- | --- |
| Repository/commit | Đường dẫn repo và commit được review |
| Workflow | CI provider, workflow/job name và triggers |
| Test task | `:backend:integrationTest` hoặc task thực tế |
| Test inventory | Discovery source, tags và shard plan version |
| Dependencies | Testcontainers versions/images và shared services |
| Fixtures | Namespace policy, transaction/cleanup ownership |
| Runtime | JDK, Gradle wrapper, CI runner/Docker profile |
| Reports | JUnit XML/HTML, aggregator và links |
| Logs | App/container logs đã redacted, correlation conventions |
| Replay | Invocation record, Bash/PowerShell, class/full-shard |
| Stability | Timeout, retry/flake policy, resource limits |
| Security | Secret injection, artifact access và retention |
| Ownership | Team phụ trách pipeline, product/infra/escalation |

### Bên bàn giao phải chứng minh

- Có ít nhất một successful run và một intentional failed run với đầy đủ artifacts.
- Test discovery không bỏ sót class mới và aggregator nhận diện missing/cancelled shards.
- Người xem report có thể đi từ test failure đến `operationId`/`eventId`/`traceId` trong logs.
- Một command replay được xuất từ invocation record, không phụ thuộc trí nhớ người viết.
- Resource cleanup không ảnh hưởng test khác; có giới hạn concurrency phù hợp DB/broker/runner.
- Secret values không xuất hiện trong log, XML, HTML hoặc command.
- Có runbook rõ: khi nào giao cho product engineer, test infrastructure owner hoặc security team.

### Bên tiếp nhận phải làm được

1. Mở đúng run/commit và đọc JUnit XML/HTML của một shard.
2. Tìm invocation record và class-to-shard manifest của failure đó.
3. Tái chạy ít nhất một class bằng task/selector/profile tương ứng.
4. Biết khi nào cần chuyển từ single-class sang full-shard replay.
5. Đọc được ranh giới thất bại: API response, DB commit, broker event, consumer projection hoặc external call.
6. Phân biệt `FAILED`, `INCOMPLETE`, `SKIPPED` và `PASS`.
7. Biết ai xử lý khi một test mới chưa được planner assign hoặc Docker runner không đáp ứng.

**Bàn giao hoàn tất khi người tiếp nhận tự đi được từ CI failure đến bằng chứng và lệnh tái hiện**, không phải chỉ khi người triển khai nói “đã xanh”.

## 33. Câu hỏi tự đánh giá

1. Tại sao một CI job xanh vẫn có thể không kiểm chứng đủ integration tests?
2. Báo cáo JUnit XML, Gradle log và execution record khác nhau ở điểm nào?
3. Một test mới không được assign shard phải làm pipeline phản ứng thế nào?
4. Vì sao `--tests` filter match 0 tests là một rủi ro gate?
5. `maxParallelForks=1` có đảm bảo JUnit không chạy concurrent methods không?
6. `@ResourceLock` có khóa resource giữa hai CI runner processes không?
7. Testcontainers cung cấp điều gì mà mock repository không cung cấp?
8. Vì sao migration thực cần được kiểm tra trước Hibernate validation?
9. Tại sao HTTP 201 không chứng minh consumer đã hoàn tất?
10. Vì sao một empty Kafka poll không chứng minh không publish?
11. Khi dùng `tee`, vì sao cần `pipefail` hoặc `PIPESTATUS[0]`?
12. `if: always()` ở upload step đảm bảo điều gì, và khi nào artifact vẫn có thể mất?
13. Vì sao aggregator phải biết số expected shards?
14. JUnit XML có thể thiếu những thông tin nào của môi trường?
15. Vì sao không thể lấy tổng test durations làm stage elapsed?
16. Cần lưu gì để replay đúng commit/Gradle task/JUnit mode?
17. `-PitSeed=41852` có tự thành `System.getProperty("it.run.seed")` ở test JVM không?
18. Tại sao local `./gradlew test` có thể không tương đương CI `integrationTest`?
19. PowerShell/Bash khác nhau ra sao khi truyền argument list và env?
20. Tại sao không copy Docker mapped port từ CI sang local?
21. Một failed class pass riêng nhưng fail full shard gợi ý điều gì?
22. Vì sao cần `runId`/`operationId`/`eventId` trong structured logs?
23. Khi nào DEBUG/TRACE logs có thể gây hại hơn lợi?
24. Vì sao cần cố ý thử thiếu JUnit XML/cancelled shard?
25. Một rerun PASS có xóa được FAILED attempt trước đó không?
26. Vì sao `@Transactional` ở test thread không rollback Kafka listener transaction?
27. Làm thế nào phát hiện một test chỉ nhìn sai Kafka topic nên báo no event giả?
28. Khi nào cần container riêng thay vì chỉ namespace per-test?
29. Những thông tin nào không nên đưa vào command/log artifacts vì bảo mật?
30. Điều gì chứng minh người nhận đã thực sự sẵn sàng bảo trì pipeline?

## 34. Checklist nghiệm thu bàn giao

- [ ] Business scope và expected integration boundaries được mô tả.
- [ ] Test inventory/discovery, tags và Gradle task nhất quán.
- [ ] Shard manifests có commit/version/checksum và không thiếu/trùng test classes.
- [ ] Gradle/JUnit thực sự thực thi tests; no-tests không là PASS.
- [ ] PostgreSQL/messaging/Redis/HTTP stub dùng đúng Testcontainers/endpoint.
- [ ] Migration, Spring profiles, fixture commit và transaction boundaries đã được xác minh.
- [ ] Namespace/ownership riêng cho DB rows, broker topic/group, cache key, file root khi cần.
- [ ] Positive controls và async completion evidence có trong assertions.
- [ ] JUnit XML/HTML báo cáo đúng task và có test identity rõ.
- [ ] Application/container logs có correlation IDs, đủ để xác định phase lỗi.
- [ ] Log và report không có password, JWT, token hoặc dữ liệu thật của học viên.
- [ ] Gradle exit code không bị `tee` hoặc CI script che.
- [ ] Upload artifacts được yêu cầu cả khi test step fail.
- [ ] Aggregator fail khi XML thiếu, malformed, shard bị cancel/timeout.
- [ ] Skipped/aborted/retried cases được tính theo policy, không bị che.
- [ ] Stage elapsed, per-shard duration và total runner-minutes được phân biệt.
- [ ] Execution record có args, executable, workdir, shell, JDK, profile, seed.
- [ ] Dependency image refs, fixture namespace, migration version và manifest hash được lưu.
- [ ] Có lệnh replay single class và full shard cho Bash/PowerShell.
- [ ] Local replay kiểm tra số executed tests và đúng dependency thật.
- [ ] Đã thử assertion fail, missing manifest/XML và cancellation path.
- [ ] Retention/access controls của artifacts được phê duyệt.
- [ ] Owner, escalation và runbook triage đã được chỉ định.
- [ ] Người tiếp nhận có thể tự đọc report và tái chạy failure.
- [ ] Các giới hạn chưa kiểm chứng (production load, multi-region broker, upgrade dữ liệu cũ) được ghi rõ.

## 35. Tổng kết

**Bàn giao pipeline kiểm thử tích hợp là bàn giao bằng chứng và khả năng tái hiện, không chỉ một workflow chạy xanh.** Gradle/JUnit phải thực thi đúng inventory; Spring TestContext, Testcontainers, database migrations, fixtures/transactions và messaging boundaries phải có ownership và lifecycle rõ ràng. JUnit XML mô tả kết quả từng test, logs có correlation giúp nối API–DB–broker–HTTP, còn shard manifest và execution record trả lời **đã chạy gì, bằng lệnh nào, trong môi trường nào**.

Pipeline đáng tin **fail closed** khi thiếu test, thiếu report hoặc shard chưa hoàn tất; không che lỗi bằng rerun im lặng hay selector rỗng. Khi có Bash/PowerShell replay recipe, log an toàn, runbook theo failure signature và người tiếp nhận tự kiểm chứng được một failure, nhóm có thể duy trì bộ integration test nhanh, ổn định và đáng tin trong CI mà vẫn phát hiện những lỗi tích hợp thực sự.







