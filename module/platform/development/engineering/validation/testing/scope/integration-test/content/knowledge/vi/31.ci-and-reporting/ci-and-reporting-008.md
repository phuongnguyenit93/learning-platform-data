# Giữ cấu hình lệnh chạy có thể tái hiện trên máy cá nhân

## 1. Vì sao một integration test chỉ lỗi trên CI thường khó sửa?

Một bài integration test kiểm tra tình huống học viên đăng ký khóa học: HTTP API ghi enrollment vào PostgreSQL, outbox publisher đẩy `EnrollmentCreated` lên Kafka, consumer tạo projection trong Redis, và hệ thống gọi một HTTP dependency giả lập bằng WireMock. Trên CI, bài test báo thất bại:

```text
EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent
Expected: 1
Actual:   0
CI job:   integration-shard-3
```

Lập trình viên chạy `./gradlew test` trên máy cá nhân và mọi thứ đều xanh. Đó không phải bằng chứng CI sai, vì hai lệnh thực chất có thể **chạy hai tập test khác nhau, với môi trường khác nhau**. CI có thể gọi task `:backend:integrationTest`, chọn một shard bằng filter, bật JUnit parallelism, dùng Java 21, khởi động broker qua Testcontainers, đặt timezone UTC, dùng seed cố định và áp dụng profile `integration-ci`. Trên máy cá nhân, `test` có thể chỉ chạy unit tests, Docker chưa sẵn sàng hoặc Spring context trỏ đến dependency khác.

Muốn gỡ lỗi, câu hỏi đầu tiên không phải “làm thế nào để chạy lại test?” mà là:

> **CI đã thực sự chạy lệnh gì, với phiên bản mã nguồn, cấu hình, tài nguyên và trạng thái ban đầu nào; máy cá nhân phải tái tạo những điều kiện nào để phép so sánh có ý nghĩa?**

Bài này thuộc chương **CI và báo cáo** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

**Giữ cấu hình lệnh chạy có thể tái hiện** nghĩa là lưu một *execution contract* đủ thông tin để người khác chạy lại **đúng tập kiểm thử** trong **môi trường tương đương**, quan sát cùng các ranh giới lỗi và so sánh kết quả. Nó không có nghĩa sao chép nguyên vẹn mọi biến hệ thống hay hứa mọi interleaving thread/network đều giống hệt.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **replay cùng lệnh**, **tái tạo môi trường**, **tái tạo dữ liệu** và **tái hiện lịch đồng thời**.
2. Ghi nhận command, Gradle task, test selectors, tags, flags, shard manifest, JDK/Gradle versions, commit và resource profile dưới dạng execution record.
3. Bảo đảm `-P`, `-D` và environment variables được chuyển đúng tới **test worker JVM**, không chỉ Gradle daemon.
4. Tái chạy một test class hoặc nguyên shard trên Windows PowerShell, Linux/macOS shell mà không vô tình đổi scope.
5. Giữ Testcontainers, PostgreSQL/Kafka/Redis và WireMock có lifecycle, namespace và endpoint đúng trong cả CI lẫn local.
6. Lưu random seed, UTC/locale, Clock, fixture ID và thời điểm cần thiết nhưng không tiết lộ secrets.
7. Dùng JUnit XML, CI logs, container logs và manifest để xác định nguyên nhân CI-only failure.
8. Xác định rõ điều gì tái hiện được và điều gì cần điều khiển bổ sung (scheduler, race, retry, network fault).

## 2. Bốn cấp độ của khả năng tái hiện

| Cấp | Giữ lại gì? | Có thể kết luận gì? | Chưa đủ để kết luận gì? |
| --- | --- | --- | --- |
| **Lệnh** | Executable, arguments, test filters, working directory | Chạy đúng task/selectors nếu build như nhau | Dependency/môi trường đã giống |
| **Mã và môi trường** | Commit, JDK, Gradle wrapper, dependency/container versions, Spring profile | Runtime và dependency gần tương đương | Fixture và timer đã giống |
| **Dữ liệu và điều kiện** | Seed, fixture snapshot/IDs, database schema, broker offsets, feature flags | Có thể tái tạo nhiều preconditions | Thread scheduling sẽ giống |
| **Thứ tự diễn biến** | Controlled barrier, fault timeline, virtual scheduler, request order | Tái hiện một số interleavings cụ thể | Chứng minh mọi lịch thực thi đều an toàn |

Một test dùng `UUID.randomUUID()` mỗi lần có thể chạy cùng command và commit nhưng không cùng data IDs. Một test concurrency dùng hai requests đồng thời có thể fail với interleaving hiếm; chỉ lặp lại lệnh không bắt buộc tái hiện đúng lịch. Đây là **giới hạn cần được báo cáo**, không phải lý do bỏ việc lưu command.

### Reproducibility không phải “copy lệnh rồi pass”

Nếu lệnh local pass, có ít nhất ba cách giải thích:

- Lỗi đã được sửa hoặc mã nguồn khác commit.
- Test chạy thiếu case/khác profile/dependency nên không thử đúng đường thất bại.
- Test có lỗi theo timing, race, load hoặc hạ tầng không được tái hiện trong lần chạy đó.

Do đó một báo cáo tái hiện tốt cần **bằng chứng test thực sự được discover và execute**, không chỉ exit code 0 của Gradle.

## 3. Execution contract: những thông tin tối thiểu phải lưu

Một lần chạy integration test nên lưu các trường sau (đây là **schema gợi ý**, không phải định dạng bắt buộc của một CI provider):

| Nhóm | Thông tin cần lưu | Vì sao |
| --- | --- | --- |
| Source | Repository/revision, commit SHA, trạng thái dirty, submodule version | Tránh chạy nhầm code |
| Build | Gradle wrapper version, build task path, JDK vendor/version, toolchain | Tránh khác compile/runtime |
| Command | Working directory, executable, **argument array**, shell type | Tránh lỗi quote/escaping |
| Selection | Test class/method selectors, tags, shard index, shard manifest hash | Chứng minh test nào phải chạy |
| Test runtime | JUnit parallel config, Gradle forks, seed, timeout, timezone, locale | Tái tạo scheduling và policy |
| Application | Spring profiles, feature flags, business Clock config | Tái tạo đường code |
| Infrastructure | Docker/Testcontainers availability, container image refs, topology, readiness | Tái tạo dependency ngoài |
| Data | Fixture recipe/version, namespace, migration revision, resource ownership | Tránh dữ liệu cũ nhiễu |
| Results | XML files, exit code, failed tests, timestamps, logs/artifacts | Có oracle so sánh |
| Security | **Tên biến secret**, cách cấp secret, không lưu giá trị | Tránh rò credentials |

Không nên lưu một string duy nhất `./gradlew ...` rồi mất thông tin working directory, shell, selectors và environment. Mỗi yếu tố cần có nghĩa rõ ràng, nhất là khi chuyển giữa PowerShell và Bash.

## 4. Ví dụ execution record của một CI failure

Một artifact minh họa:

```yaml
schemaVersion: 1
runId: ci-298-shard-3
source:
  commit: "abc123def456"
  branch: "feature/enrollment"
  workingTree: "clean"
build:
  wrapper: "./gradlew"
  task: ":backend:integrationTest"
  javaRuntime: "Temurin 21"
selection:
  shardIndex: 3
  shardCount: 4
  manifestArtifact: "shard-3-class-list.txt"
  manifestSha256: "<calculated manifest checksum>"
  failedTest: "com.example.it.EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent"
execution:
  arguments:
    - ":backend:integrationTest"
    - "--tests"
    - "com.example.it.EnrollmentWorkflowIT"
    - "-PitProfile=integration-ci"
    - "-PrunSeed=41852"
    - "-PjunitParallel=true"
    - "--stacktrace"
  gradleMaxWorkers: 2
  testMaxParallelForks: 1
  junitParallelEnabled: true
  timezone: "UTC"
  locale: "en-US"
dependencies:
  postgresImage: "<pinned-image-reference>"
  kafkaImage: "<pinned-image-reference>"
  redisImage: "<pinned-image-reference>"
  dockerAvailability: "available"
  springContextProfile: "integration-ci"
fixtures:
  namespace: "it-ci298-s3"
  migrationRevision: "<known revision>"
  seed: 41852
report:
  junitXmlArtifact: "junit-shard-3"
  containerLogArtifact: "containers-shard-3"
  exitCode: 1
secrets:
  suppliedBy: "CI secret store"
  recordedValues: false
```

**Các giá trị trên chỉ là ví dụ.** Không suy ra dự án thực sự có task `:backend:integrationTest`, profile `integration-ci`, những images hoặc trường cấu hình nêu trên. Nơi nào giá trị chưa biết, record phải thể hiện “unknown/unavailable”, không tự bịa.

### Vì sao lưu argument array?

Hai shell có quy tắc quote, escaping và expansion khác nhau. Một giá trị chứa khoảng trắng, wildcard hoặc ký tự đặc biệt nếu bị lưu như một string có thể được shell hiểu sai khi replay. Khi lập báo cáo, có thể trình bày thêm một **lệnh copy được** theo từng hệ điều hành, nhưng bản nguồn nên là executable + danh sách arguments đã biết.

## 5. Lưu đúng commit và trạng thái source code

Một test có thể fail ở commit A và pass ở commit B dù command giống hệt. Khi tái hiện:

1. Checkout đúng commit của CI (và đúng submodule hoặc generated sources nếu có).
2. Xác minh working tree không có sửa đổi ảnh hưởng build.
3. Giữ Gradle wrapper trong repository làm entrypoint thay vì dùng `gradle` cài toàn máy.
4. Nếu CI có build artifact từ bước khác, xác minh artifact và checksum thuộc đúng commit.
5. Nếu code được sinh tại build time, ghi generator version/input và tái chạy bước tương ứng.

Ví dụ command **chỉ để đọc thông tin** trên máy cá nhân:

```bash
git rev-parse HEAD
git status --short
./gradlew --version
```

Trên Windows PowerShell:

```powershell
git rev-parse HEAD
git status --short
.\gradlew.bat --version
```

`git status --short` có thể chỉ ra local modifications; đừng xóa dữ liệu chưa commit chỉ để tái hiện. Lưu lại commit SHA chính xác từ CI rồi **chủ động checkout trong một worktree hoặc bản sao riêng** nếu cần bảo toàn công việc hiện tại.

### Gradle wrapper là điểm neo, không phải tất cả

`./gradlew`/`gradlew.bat` giúp giữ Gradle distribution version theo wrapper properties của repository. Nó **không tự bảo đảm** cùng JDK, plugin resolution, dependency graph, Docker images hay environment variables. Muốn reproducible hơn có thể dùng Java toolchains, dependency locking/verification, immutable artifact repositories và pinned container image digests theo chính sách tổ chức.

## 6. JDK, Gradle, dependency và image versions

Các khác biệt có thể ảnh hưởng integration test:

- Java 17 so với Java 21: thread behavior, TLS/provider, timezone database, module access, GC và thư viện.
- Gradle/plugin versions: test discovery, filtering, reporting và dependency resolution.
- Spring Boot/Spring TestContext, JUnit Jupiter, Testcontainers, Kafka clients: API và lifecycle khác.
- PostgreSQL 15 so với 16: SQL features, planner/transaction behavior, extensions.
- Kafka/RabbitMQ versions: message timing, broker configs, startup readiness.
- Container tag `postgres:16-alpine` có thể được cập nhật trong tương lai; tag không phải immutable digest.

**Khuyến nghị:** nếu kiểm tra cần tái hiện nghiêm ngặt, pin container image theo digest hoặc chính sách image registry nội bộ, lưu digest thực tế mà CI đã pull. Không tự dựng một digest không tồn tại. Tương tự, dùng Gradle dependency locking và verification khi phù hợp, nhưng không sửa dependency versions ở giai đoạn triage mà chưa biết lý do.

### Toolchain JVM và JVM đang chạy tests

Một dự án có thể dùng JDK để chạy Gradle và Java toolchain để compile/test khác nhau. Cần ghi **cả hai** nếu khác. Output `./gradlew --version` chỉ mô tả một phần; kiểm tra Gradle toolchain, Test task launcher và JVM logs để biết tests thực sự chạy trên JDK nào.

## 7. Command chính xác quan trọng hơn tên task quen thuộc

Trong dự án Gradle, `test` và `integrationTest` **không mặc định là cùng tập test**:

- `test` thường là task test của Java/JVM plugin.
- `integrationTest` thường là task được dự án thêm vào thông qua custom source set hoặc JVM Test Suite plugin.
- Có dự án dùng các task khác như `componentTest`, `contractTest` hoặc `:service:test`.
- Tags, JUnit conditions, Gradle filters và build profiles có thể loại bớt tests.

Do đó nếu CI chạy `:backend:integrationTest` thì máy cá nhân phải tái chạy **task đó**. Đừng chỉ chạy `./gradlew test` rồi coi kết quả tương đương.

Ví dụ lệnh **giả định task đã tồn tại** trên Linux/macOS:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PitProfile=integration-ci \
  -PrunSeed=41852 \
  -PjunitParallel=true \
  --stacktrace \
  --info
```

Trên Windows PowerShell, lệnh một dòng tránh khác biệt continuation syntax:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PitProfile=integration-ci -PrunSeed=41852 -PjunitParallel=true --stacktrace --info
```

Đây là command template, không phải lệnh đã được chạy trong repository. Thay `backend`, class, profile và seed bằng **giá trị đã ghi nhận từ CI**. Có thể thêm `--no-daemon` nếu CI sử dụng tương đương hoặc khi cố ý điều tra môi trường daemon; khác biệt về daemon cần được nêu trong report.

## 8. Chọn đúng class, method, tag hoặc shard

Gradle `--tests` lọc test class/method pattern của task `Test`:

```bash
# Một class (kèm các test methods được discover trong class):
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT'

# Một method được đặt tên rõ:
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent'
```

Lưu ý nested, parameterized hoặc dynamic tests có tên/display name phức tạp; Gradle filter behavior tùy Gradle/JUnit version. Khi nghi ngờ test không chạy, kiểm tra **actual executed count và JUnit XML**, không chỉ exit code.

### Tags khác với --tests

JUnit Jupiter tags `@Tag("integration")` được JUnit Platform filtering xử lý. Chúng không tự xuất hiện chỉ vì bạn chạy Gradle task `integrationTest`. Một task có thể cấu hình:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration")
        // Có thể excludeTags(...) theo policy của dự án.
    }
}
```

Nếu CI có tag filters, command local phải chạy qua task/property thực sự áp dụng cùng filters. **Không giả định** `-Ptags=integration` có tác dụng khi build script chưa đọc project property đó.

### Shard manifest

Nếu một CI shard chạy 40 classes, “rerun toàn shard” khác “rerun failed method”:

- **Single-method reproduction:** nhanh, giúp phân biệt lỗi fixture/coupling.
- **Single-class reproduction:** giữ `@BeforeAll`/`@AfterAll` và các test methods liên quan.
- **Full-shard reproduction:** tái hiện xung đột giữa classes, context cache và resource pressure.
- **Full-suite reproduction:** kiểm tra tác động các shards/CI workers khác, có thể cần nhiều JVMs hoặc runners.

Khi lỗi chỉ xảy ra lúc chạy cả shard, không thu nhỏ ngay mà bỏ đi manifest gốc: hãy lưu manifest, rồi thu hẹp có kiểm soát.

## 9. Hiểu đúng -P, -D và environment variables trong Gradle

Đây là nguồn khác biệt rất hay gặp.

| Cơ chế | Ví dụ | Giá trị đi đâu? |
| --- | --- | --- |
| Gradle project property | `-PrunSeed=41852` | Gradle build logic có thể đọc qua `providers.gradleProperty` |
| JVM system property cho Gradle | `-Dexample=...` | JVM chạy Gradle; **không mặc định chuyển sang forked test JVM** |
| OS environment variable | `SPRING_PROFILES_ACTIVE=...` | Môi trường process; Gradle/test worker có thể kế thừa, trừ khi bị override |
| `Test.systemProperty` | `systemProperty("it.run.seed", "...")` | JVM chạy tests |
| `Test.environment` | `environment("APP_MODE", "test")` | Môi trường process test |
| Spring profile | `spring.profiles.active=...` | Spring runtime nếu thực sự được truyền tới test JVM |

Nếu CLI truyền `-PrunSeed=41852` nhưng Gradle task không map giá trị sang `systemProperty("it.run.seed", ...)`, test gọi `System.getProperty("it.run.seed")` sẽ không nhận seed đó. Tương tự, `-Dspring.profiles.active` ở Gradle daemon không nhất thiết là profile của test worker.

### Ví dụ Gradle Kotlin DSL đưa properties vào test JVM

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    val profile = providers.gradleProperty("itProfile")
        .orElse("integration")
    val seed = providers.gradleProperty("runSeed")
    val parallel = providers.gradleProperty("junitParallel")
        .orElse("false")

    systemProperty("spring.profiles.active", profile.get())
    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        parallel.get()
    )

    if (seed.isPresent) {
        systemProperty("it.run.seed", seed.get())
    }

    systemProperty("user.timezone", "UTC")
}
```

Đoạn code minh họa **cách mapping**. Task `integrationTest` và các properties phải được dự án định nghĩa; không tự chạy được trong một repo chưa khai báo. `junitParallel` ở đây chỉ điều khiển property `enabled`; muốn tái hiện mode/classes/strategy/thread count còn phải ghi và áp dụng các JUnit parallel properties tương ứng. Khi bảo mật quan trọng, không log trực tiếp secrets từ project/system properties.

## 10. Tái hiện JUnit parallelism, Gradle forks và worker count

CI có thể bật:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

Và Gradle task:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
    forkEvery = 0
}
```

Trong tình huống này:

- `maxParallelForks=2` có thể tạo hai JVM test workers.
- Mỗi JVM có thể chạy JUnit tests song song theo strategy/mode đã cấu hình.
- Hai CI shards khác nhau lại thêm một lớp concurrency nữa.
- `--max-workers=1` của Gradle ảnh hưởng số worker operations của Gradle, **không phải công tắc tắt JUnit parallelism**.

Nếu failure chỉ xảy ra trong CI khi concurrent, lệnh local chạy `-PjunitParallel=false` có thể loại bỏ điều kiện gây lỗi. Vì thế execution record phải lưu toàn bộ cấu hình này. Có thể chủ động giảm parallelism **để chẩn đoán**, nhưng report phải nói rõ run đó không tương đương CI ban đầu.

## 11. Spring profile, feature flags và config precedence

Application có thể dùng:

- `application.yml` và `application-integration.yml`;
- environment variable `SPRING_PROFILES_ACTIVE`;
- JVM system property `spring.profiles.active`;
- `@TestPropertySource`, `@DynamicPropertySource` và property overrides;
- feature flag hoặc server endpoint config từ test infrastructure.

Chỉ lưu “profile=integration” chưa đủ nếu CI inject thêm 10 biến làm đổi retry, topic, database schema hoặc timeout.

**Làm rõ effective configuration** cho những properties ảnh hưởng test:

| Nhóm | Ví dụ | Có cần giống khi reproduce? |
| --- | --- | --- |
| Spring profiles | `integration-ci` | Thường có |
| Timeout/retry | `catalog.timeout=500ms`, max attempts | Có khi kiểm tra resilience |
| DB migrations/schema | Flyway enabled, schema name | Có |
| Topic/consumer group | Kafka event topic, listener group | Có, nhưng namespace local phải riêng |
| Redis cache config | Prefix, TTL, cache manager | Có |
| Feature flags | Enrollment policy enabled | Có |
| Security policy | JWT validator, test auth mode | Có nhưng không copy secrets |
| HTTP stub mapping | WireMock scenarios/delays | Có |
| Locale/timezone | UTC, tenant zone | Có khi quyết định phụ thuộc thời gian |

Không cần sao chép toàn bộ environment của CI vì nó chứa nhiều biến không liên quan và nhạy cảm. Lưu **whitelist có chủ đích**, ghi tên và nguồn cấp của secrets mà không xuất giá trị.

## 12. Cross-platform: Bash khác Windows PowerShell

Trên Linux/macOS, dùng `./gradlew`; trên Windows PowerShell, dùng `.\gradlew.bat`. Ngoài khác tên executable, còn có:

- **Environment variables:** Bash `export NAME=value`; PowerShell `$env:NAME = "value"`.
- **Continuation:** Bash dùng `\` cuối dòng; PowerShell dùng backtick cho continuation, nhưng một dòng thường an toàn hơn.
- **Quote rules:** Bash single quote ngăn expansion; PowerShell single/double quotes có khác biệt expansion.
- **Path separator:** `/` so với `\`, nhất là khi app nhận root path.
- **Docker networking:** CI Linux và Docker Desktop/WSL2 có hostnames/mapped ports khác.
- **File locking:** Windows có thể không xóa file khi process còn mở handle.
- **Line endings/encoding:** Windows PowerShell 5.1, PowerShell 7 và Bash có default encoding khác nhau.

Ví dụ thiết lập môi trường có kiểm soát:

```bash
export SPRING_PROFILES_ACTIVE=integration-ci
export APP_TEST_RUN_ID=local-repro-001

./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PrunSeed=41852
```

PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "integration-ci"
$env:APP_TEST_RUN_ID = "local-repro-001"

.\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PrunSeed=41852
```

**Cả hai chỉ là template.** Ở PowerShell, các biến `$env:...` tồn tại cho session/process con và cần được khôi phục nếu không muốn ảnh hưởng lệnh sau. Dùng một terminal session/worktree riêng cho việc tái hiện. Với trường hợp timezone, nên cấu hình `user.timezone` cho **test JVM** và dùng `java.time.Clock` rõ ràng thay vì tin rằng `TZ=UTC` có hiệu lực giống nhau trên mọi OS/JVM.

## 13. Docker/Testcontainers: đừng copy địa chỉ network từ CI vào local

Testcontainers thường chọn mapped ports động. Trong CI:

```text
Kafka bootstrap in container network: kafka:9092
PostgreSQL service alias: postgres
Testcontainers mapped host port: 32789
```

Trên Docker Desktop, endpoint có thể khác hoàn toàn. Cố gắng copy nguyên `jdbc:postgresql://postgres:5432/test` từ CI sang local có thể thất bại dù container local khỏe.

Nên giữ **cách dựng dependency** giống nhau:

1. Local Docker engine sẵn sàng.
2. Testcontainers chọn container images/version giống CI.
3. App lấy host/port bằng APIs của container hoặc `@DynamicPropertySource`/`@ServiceConnection` phù hợp.
4. Chờ readiness, migrations và listener assignment.
5. Không hardcode mapped port, hostname của CI runner hoặc IP tạm.
6. Log **resource identity và image version**, không log credentials.

### Ví dụ @DynamicPropertySource

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

class DatabaseIntegrationSetup {

    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        postgres.start();
    }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Đây là khung minh họa để giải thích cấu hình endpoint. Nếu đưa vào một class `@SpringBootTest` thực tế, phải quản lý **container lifecycle và Spring context cache**. Container static per-class bị stop trong khi cached context còn giữ DataSource có thể gây lỗi ở class sau. Cấu hình phải phù hợp extension/Testcontainers version và owner.

### Reuse và stale state

Container reuse giữa các runs có thể giữ lại rows, Kafka topics, Redis keys và migration status. Nếu CI dùng ephemeral containers nhưng local bật reuse, hai run không tương đương. Ghi rõ reuse policy; muốn tái hiện clean state thì dùng resource namespace mới hoặc disposable environment, không xóa bừa dữ liệu của người khác.

## 14. Tái tạo fixture và transaction, không chỉ dependency version

Một HTTP integration test có thể fail vì dữ liệu:

- Course ở trạng thái CLOSED trên CI nhưng OPEN local.
- Test A và test B cùng dùng `studentId=student-1`, gây duplicate key dưới parallelism.
- Fixture được tạo trong `@Transactional` test method chưa commit; HTTP request ở server thread không thấy.
- Kafka consumer đang dùng offset/group cũ hoặc topic có records từ run trước.
- Redis còn stale key hoặc đã hết TTL trước assertion.
- Worker/outbox retry của test trước đang tiếp tục chạy.

**Execution record nên lưu fixture recipe/version và namespace strategy**, không mặc định export DB chứa dữ liệu thật. Khi cần snapshot, dùng dữ liệu test synthetic, redact nếu có người dùng thật và quản lý artifact an toàn.

### Transaction boundary là một phần của reproduction

`@Transactional` trên JUnit test thread thường rollback cuối test, **không rollback** committed side effects của HTTP server thread hoặc Kafka consumer. Local replay phải tái hiện:

1. Fixture tạo qua transaction **được commit** trước request.
2. API thật hoặc event được trigger với operation ID riêng.
3. Chờ async completion/barrier đúng contract.
4. Query DB bằng connection/transaction độc lập.
5. Cleanup đúng fixture owner sau khi workers dừng.

Nếu local dùng H2 còn CI dùng PostgreSQL Testcontainers, kết quả locking, SQL semantics, migrations và transaction isolation có thể khác đáng kể. Để debug database integration, **giữ loại database giống CI** khi có thể.

## 15. Reproduce shard failure: lưu manifest, không chỉ failed class

Khi một test chỉ thất bại trong shard 3, có thể có interference từ class khác. Record cần chứa:

```text
runId=ci-298
shardIndex=3
shardCount=4
planVersion=planner-5
classes:
  com.example.it.EnrollmentWorkflowIT
  com.example.it.KafkaConsumerIT
  com.example.it.CacheProjectionIT
  com.example.it.BrokerRecoveryIT
executionOrder:
  unspecified/concurrent
```

**Đừng ghi executionOrder là thứ tự cố định nếu JUnit/Gradle chạy parallel.** Danh sách class trong manifest không bảo đảm scheduler thực thi theo thứ tự đó.

Ba cấp rerun:

| Cấp | Cái gì được giữ? | Khi dùng |
| --- | --- | --- |
| Failed method | One class + method selector | Khoanh vùng logic |
| Failed class | Toàn class + lifecycle hooks | Kiểm tra fixture giữa methods |
| Full shard | Cùng manifest, task, parallel settings, resources | Phát hiện interference và pressure |

Nếu full shard fail mà failed class chạy riêng pass, đây là bằng chứng cần điều tra shared state/resource pressure, **không tự kết luận** sản phẩm đúng. Có thể tiếp tục giảm tập classes bằng binary search (*test bisect*), giữ seed và scheduler parameters trong report.

## 16. Giữ seed đúng chỗ và hiểu giới hạn của random replay

Một test có dữ liệu random cần seed được truyền rõ:

```java
import java.util.Random;

String rawSeed = System.getProperty("it.run.seed");
long seed = rawSeed == null
        ? 41852L
        : Long.parseLong(rawSeed);

Random random = new Random(seed);
int enrollmentCount = random.nextInt(1, 20);
```

Đây là ví dụ deterministic data generation, không phải cách mặc định nên dùng production code. Nếu cùng thuật toán, seed, thứ tự gọi random và data fixture giống nhau, output sẽ giống nhau. Nhưng nếu tests chia sẻ một `Random` toàn JVM và chạy song song, thứ tự gọi có thể khác → seed chung không đủ. Hãy dùng **random generator per test owner** với seed được derive/tính một cách xác định từ run seed + stable test ID.

### Randomized test frameworks

- Property-based testing tools có seed/replay configuration riêng; lưu seed thật được framework báo và cách chạy lại.
- JUnit test order có thể randomize theo framework/test orderer; lưu order seed nếu được hỗ trợ.
- Testcontainers mapped ports, UUID random và broker scheduling **không** bị điều khiển bởi Java `Random` này.
- Không dùng seed để tạo cố định một business ID gây collision giữa hai CI shards; thêm namespace theo job/test trong nơi cần uniqueness.

Ghi seed là cần thiết nhưng **không chứng minh concurrency timing đã được tái hiện**.

## 17. Clock, timezone, retry và network time là hai lớp thời gian

Có ít nhất hai “đồng hồ”:

- **Business time** trong application: `Clock` do Spring inject để tính `expiresAt`, token TTL, hạn khóa học.
- **Time thật của dependency:** PostgreSQL `now()`, Kafka retention, Redis TTL, RabbitMQ TTL, HTTP socket timeout, Testcontainers health checks, Docker startup và JUnit worker scheduling.

Tăng `MutableClock` trong test không làm broker hoặc socket chạy nhanh hơn. Một test dùng Reactor `VirtualTimeScheduler` có thể tua timer của stream nhưng vẫn cần chờ I/O thực.

Khi replay CI test deadline:

1. Ghi Spring Clock config, timezone, locale và fixed-time fixture nếu có.
2. Ghi timeout/retry/backoff của HTTP client, DB, broker và test harness.
3. Không thay timeout tùy ý trên local nếu đang cố tái hiện failure.
4. Nếu test dựa vào `Thread.sleep` gần sát ngưỡng, điều đó có thể là nguồn flaky chứ không phải khác command.
5. Với async event, chờ trạng thái/offset/marker có ranh giới rõ thay vì đợi cứng theo milliseconds.

### Thời gian trong PostgreSQL

`now()`/`CURRENT_TIMESTAMP` của PostgreSQL gắn với thời điểm bắt đầu transaction; `clock_timestamp()` khác ở việc lấy thời gian hiện tại khi gọi. Nếu CI test kéo dài transaction và mong `now()` tăng, tái hiện có thể khó hiểu. Ghi transaction scope và SQL thực tế, không chỉ fake Clock của ứng dụng.

## 18. Không đưa secrets vào một “lệnh replay” có thể copy

Một vấn đề bảo mật thực tế: command và environment logs thường xuất hiện trong CI artifacts, chat, terminal history hoặc bug tracker. Những dữ liệu **không nên được ghi nguyên văn**:

- Database username/password thật, API tokens, OAuth/JWT.
- Private certificate/key, signed S3 URLs.
- Real customer email, phone, account ID hoặc private fixture dump.
- CI provider secrets, cloud access keys, Docker registry password.
- Environment variables nguyên bộ không có allowlist.

Ví dụ ghi **tên biến secret**, không ghi giá trị:

```yaml
requiredSecretNames:
  - TEST_DB_PASSWORD
  - TEST_PROVIDER_API_KEY
secretValuesRecorded: false
secretSource: "local secret manager or CI vault"
```

Trên local, dùng secret manager/environment injection an toàn. Nếu test phải gọi dependency ngoài thật, cần sandbox account và dữ liệu giả; ưu tiên Testcontainers/WireMock khi mục tiêu là integration boundary có thể cô lập.

Cũng không nên thêm `--debug` hoặc in tất cả env vars để điều tra mà không xét nguy cơ lộ secrets. Build scans có thể upload metadata/log lên dịch vụ ngoài; dùng theo chính sách quyền riêng tư của tổ chức.

## 19. Viết replay recipe có điều kiện tiên quyết rõ ràng

Bên cạnh execution record máy đọc được, report CI cần một hướng dẫn ngắn:

```text
Failure: EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent
Commit: abc123def456
CI job: integration-shard-3
Runner: Linux x86_64, JDK 21, Docker available
Gradle task: :backend:integrationTest

1. Checkout đúng commit trong worktree sạch.
2. Khởi động Docker và xác nhận Testcontainers hoạt động.
3. Dùng Gradle wrapper của repository.
4. Áp dụng profile integration-ci, seed 41852,
   JUnit parallel config và Gradle forks giống CI.
5. Chạy failed class theo command đã lưu.
6. Nếu class pass, chạy toàn manifest của shard 3.
7. So sánh JUnit XML, container logs, broker offsets,
   fixture IDs và dependency metrics.
8. Ghi lại các yếu tố chưa thể tái tạo tại local.
```

**Không phải mọi thông số đều có thể copy nguyên xi.** CI có thể dùng Linux runner, máy cá nhân dùng Windows; địa chỉ host/cổng động do Testcontainers chọn khác, nhưng **loại dependency, image version, cấu hình kết nối và preconditions** phải tương đương. Không yêu cầu thay system clock hoặc xóa global Docker data trên máy cá nhân để “giống CI”.

| Thành phần | Kiểm tra | Nếu khác CI |
| --- | --- | --- |
| Commit | `git rev-parse HEAD` | Không kết luận dựa trên build khác |
| Gradle | `./gradlew --version` | Dùng wrapper |
| JDK | `java -version` và test toolchain | So compiler/test runtime |
| Docker | `docker info` hoặc daemon check | Testcontainers có thể không chạy |
| Spring | Effective profiles/flags | Có thể đi code path khác |
| DB/broker | Image refs và readiness | Không hardcode CI hostname |
| Test selection | JUnit executed count/XML | 0 test không có giá trị |
| Fixture | Namespace, migration, committed data | Tránh dữ liệu cũ |
| Parallelism | JUnit strategy, forks, jobs | Race có thể biến mất |
| Clock/retry | UTC, TTL, retry policy | Boundary thời gian khác |

## 20. Replay trên Windows PowerShell

Ví dụ dưới đây giả định repository có task `:backend:integrationTest`. Đường dẫn chứa khoảng trắng nên dùng dấu nháy; người học thay bằng **working directory thực tế trong execution record**.

```powershell
Set-Location "D:\Learning Platform\learning-platform-data"

git rev-parse HEAD
git status --short
.\gradlew.bat --version
docker info

$oldProfile = $env:SPRING_PROFILES_ACTIVE
$oldRunId = $env:APP_TEST_RUN_ID

try {
    $env:SPRING_PROFILES_ACTIVE = "integration-ci"
    $env:APP_TEST_RUN_ID = "local-replay-001"

    .\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PitProfile=integration-ci -PrunSeed=41852 -PjunitParallel=true --stacktrace --info
}
finally {
    if ($null -eq $oldProfile) {
        Remove-Item Env:\SPRING_PROFILES_ACTIVE -ErrorAction SilentlyContinue
    } else {
        $env:SPRING_PROFILES_ACTIVE = $oldProfile
    }
    if ($null -eq $oldRunId) {
        Remove-Item Env:\APP_TEST_RUN_ID -ErrorAction SilentlyContinue
    } else {
        $env:APP_TEST_RUN_ID = $oldRunId
    }
}
```

Đoạn này chỉ là recipe minh họa, **không phải lệnh đã được thực thi trên repository**. Không tự giả định đường dẫn gốc, task và class thực sự tồn tại; lấy từ artifact CI. Phần khôi phục environment sau test giúp không làm nhiễm các commands sau trong cùng terminal.

`-PitProfile`/`-PrunSeed` chỉ có tác dụng đến test JVM khi build script mapping chúng bằng `Test.systemProperty`/`Test.environment` hoặc cơ chế dự án xác định. Kiểm tra effective config thay vì coi việc CLI có flag là đủ.

### Tái hiện trên Linux/macOS Bash

```bash
git rev-parse HEAD
git status --short
./gradlew --version
docker info

SPRING_PROFILES_ACTIVE=integration-ci \
APP_TEST_RUN_ID=local-replay-001 \
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PitProfile=integration-ci \
  -PrunSeed=41852 \
  -PjunitParallel=true \
  --stacktrace --info
```

Trong Bash, đặt environment variables trước invocation thường chỉ áp dụng cho command đó. Nếu vừa đặt `SPRING_PROFILES_ACTIVE` vừa dùng project property/profile, phải bảo đảm chúng không mâu thuẫn. Java timezone nên được cấu hình ở **test JVM** bằng Clock/ZoneId hoặc `user.timezone` phù hợp; không coi `TZ=UTC` là một công tắc có semantics giống nhau trên mọi OS/JVM.

### Flags dùng cho triage khác baseline

- `--info` và `--stacktrace` giúp quan sát failure.
- `--rerun-tasks` có thể làm Gradle thực thi lại các tasks, hữu ích khi nghi cached/up-to-date results nhưng **thay đổi điều kiện chạy**.
- `--no-build-cache` tắt build cache, không tắt mọi up-to-date checks.
- `--no-daemon` thay lifecycle Gradle daemon; cần ghi lại nếu khác CI.
- `--max-workers=1` thay concurrency cấp Gradle, **không** mặc định tắt JUnit method parallelism.
- `--debug` có thể tiết lộ dữ liệu nhạy cảm và tác động timing, không bật thường xuyên.

Thay một biến mỗi lần khi chẩn đoán để không mất khả năng quy nguyên nhân.

## 21. Ghi invocation từ CI trước khi test chạy

Một recipe được viết **sau** failure dễ sai nếu các flags đã thay đổi. Nên cho CI xuất một execution artifact ngay trước test phase:

```text
Run ID: ci-298
Workdir: repository root
Task: :backend:integrationTest
Test selectors: immutable shard-3 manifest
Java test runtime: JDK 21
Profile: integration-ci
Seed: 41852
JUnit: concurrent / fixed=4
Gradle forks: 1
Container image refs: recorded
Secret values: never recorded
```

Ví dụ GitHub Actions mang tính minh họa; repository phải có task, CI provider credentials và đường dẫn báo cáo thích hợp:

```yaml
- name: Integration shard
  env:
    RUN_SEED: "41852"
    TEST_CLASS: "com.example.it.EnrollmentWorkflowIT"
    SPRING_PROFILES_ACTIVE: "integration-ci"
  run: |
    echo "task=:backend:integrationTest"
    echo "selector=$TEST_CLASS"
    echo "seed=$RUN_SEED"
    echo "profile=$SPRING_PROFILES_ACTIVE"

    ./gradlew :backend:integrationTest \
      --tests "$TEST_CLASS" \
      -PitProfile=integration-ci \
      "-PrunSeed=$RUN_SEED" \
      -PjunitParallel=true \
      --stacktrace

- name: Upload integration test results
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: integration-results
    path: backend/build/test-results/integrationTest/*.xml
```

Ở quy mô lớn, không hardcode selectors; CI planner tạo manifest chứa classes của shard ở cùng commit, mọi CI jobs lấy **cùng artifact bất biến**. Report cần gắn checksum/version của manifest để rerun sau này không vô tình sử dụng danh sách đã thay đổi.

Một command line có password/token trong argument có thể lộ qua logs hoặc process introspection. **Không in hoặc lưu secret values** trong execution artifact, kể cả khi CI system có masking.

## 22. Artifact cần thu đủ để tái hiện có bằng chứng

- JUnit XML cùng failed testcase IDs, stack traces và thời lượng.
- Invocation record: executable, args, workdir, shell, exit code.
- Commit SHA, Gradle wrapper, test JVM toolchain, profiles và flags.
- Shard manifest, planned/discovered/executed tests và count.
- Container image refs, startup/readiness/stop logs có phạm vi.
- Spring TestContext profile, context reuse và relevant property values đã redact.
- Database migration/schema revision và fixture namespace.
- Kafka topic/group/partition/offset/eventId hoặc RabbitMQ queue/binding khi liên quan.
- RequestId, traceId, operationId và timestamps để nối các ranh giới.
- CI runner CPU/RAM, Docker metrics, DB connection pool và broker lag nếu có.

JUnit XML thường không chứa toàn bộ Spring config, container versions hay seed; vì vậy execution record và logs là **bổ sung**, không thay XML.

**Không upload** database dumps chứa dữ liệu học viên, tokens, signed storage URLs hoặc Kafka payloads có dữ liệu nhạy cảm. Dùng synthetic fixtures và masking theo chính sách nội bộ.

### Report completeness

CI aggregator cần kiểm tra shards nào đã planned, started, finished, failed, timed out hoặc cancelled. Nếu chỉ tổng hợp những XML đã tồn tại, một shard bị cancel có thể bị bỏ qua và pipeline báo xanh sai. Test run tái hiện được phải giữ cả **số lượng test bắt buộc** và thông tin failed/missing artifact.

## 23. Ma trận khác biệt CI và local

Khi local vẫn pass, lập bảng đối chiếu thay vì kết luận CI flaky:

| Đặc tính | CI failure | Local replay | Hệ quả |
| --- | --- | --- | --- |
| Commit | `abc123` | `abc123` | Cùng code |
| Task | `:backend:integrationTest` | `:backend:test` | **Không cùng suite** |
| Test JDK | 21 | 17 | Khác runtime |
| Spring profile | `integration-ci` | `test` | Khác bean/timeout |
| Database | PostgreSQL 16 container | H2 | Khác SQL/locking |
| Kafka | Testcontainers broker | Mock producer | Không xác minh broker thật |
| Parallel mode | Fixed 4 | Disabled | Race có thể biến mất |
| Seed | 41852 | Random | Không cùng dữ liệu |
| Fixture | Committed, unique namespace | Demo IDs dùng chung | Khác preconditions |
| Kafka group | Unique group | Group cũ | Offset visibility khác |
| Gradle forks | 2 | 1 | Khác concurrency |
| Docker resources | 4 vCPU, 8 GiB | 12 vCPU, 32 GiB | Khác pressure |

Đây là bảng **minh họa**, không phải cấu hình được xác minh của dự án. Ưu tiên giải quyết khác biệt làm đổi code path/invariant (task, profile, database, broker, seed) trước khi kiểm tra khác biệt tốc độ/tải.

## 24. Positive control: chứng minh reproduction đi qua đúng dependency

Một local replay có thể “pass” chỉ vì test không gọi dependency thật. Hãy đặt **positive control** phù hợp ở mỗi ranh giới:

- **PostgreSQL:** fixture đã commit trước khi HTTP server thread đọc; query bằng transaction độc lập thấy đúng row/schema.
- **Kafka:** producer thực sự gửi một marker/event, observer assigned đủ partitions và thấy đúng `eventId`.
- **RabbitMQ:** exchange/queue/binding đúng, message hợp lệ đi tới consumer được test quản lý.
- **Redis:** service/cache adapter thật đọc/ghi key namespace mong đợi, không chỉ test tự gọi RedisTemplate.
- **WireMock:** gateway ứng dụng gửi request tới đúng WireMockServer, request journal có entry.
- **Filesystem/object store:** worker ghi đúng storage root/object prefix của test, không trỏ tới một thư mục đã có file từ run trước.

Nếu một observer không thấy cả positive control, negative assertion “không có event” chưa chứng minh điều gì. Test phải fail setup hoặc ghi rõ không đủ bằng chứng, không báo PASS.

### Chờ ranh giới xử lý bất đồng bộ

```mermaid
sequenceDiagram
    participant J as JUnit
    participant API as Enrollment API
    participant DB as PostgreSQL + outbox
    participant K as Kafka
    participant C as Consumer

    J->>API: POST enroll (operationId)
    API->>DB: Commit enrollment + outbox
    API-->>J: HTTP 201
    DB->>K: Publisher gửi EnrollmentCreated
    K->>C: Consumer nhận record
    C->>DB: Commit projection
    J->>DB: Await terminal state / observable barrier
    DB-->>J: Projection committed
    J->>DB: Assert final business invariant
```

HTTP 201 có thể đến trước publish và consumer commit. Bởi vậy chờ response không đủ, còn `Thread.sleep(500)` dễ phụ thuộc tốc độ runner. Dùng Awaitility với deadline thực, job terminal state hoặc producer/consumer watermark theo contract.

## 25. Tái hiện race condition đòi hỏi điều khiển interleaving

Lưu command và seed không bảo đảm CPU scheduler cho hai threads chạy đúng thứ tự đã xảy ra trên CI. Ví dụ:

```text
CI failure:
  request A: SELECT enrollment -> chưa có
  request B: SELECT enrollment -> chưa có
  request A: INSERT + COMMIT
  request B: INSERT -> duplicate/conflict

Local pass:
  request A: SELECT, INSERT, COMMIT
  request B: SELECT -> đã có, trả kết quả idempotent
```

Cùng fixture/seed nhưng interleaving khác nhau. Muốn tái hiện đáng tin:

1. Dùng `CountDownLatch` hoặc `CyclicBarrier` để khởi phát requests gần đồng thời.
2. Với lỗi check-then-insert, thêm synchronization seam **tại read/write boundary** trong test profile nếu an toàn.
3. Kiểm soát transaction isolation, lock order và SQL boundary khi kiểm tra lost update/deadlock.
4. Với network race, dùng Toxiproxy/proxy riêng cho test để tiêm latency/fault đúng operation.
5. Lưu thread names, timestamps, request/operation IDs, SQLSTATE, constraint name và outbox event IDs.
6. Chạy stress với **fixture mới cho mỗi iteration**, lưu failing seed/schedule/evidence.
7. Chờ futures bằng timeout hữu hạn và release barrier trong `finally` để tránh test tự gây deadlock.

Start latch chỉ tăng khả năng overlap; **không chứng minh** hai DB transactions đã tới đúng statement cùng lúc. Một lần local pass không phủ định race đã được chứng minh ở CI.

## 26. Phân loại lỗi theo bốn lớp trước khi sửa

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Mã nguồn/task** | Có chạy đúng commit, task, method/tags/shard? | Git SHA, Gradle command, JUnit executed count |
| **Môi trường/config** | JDK, Spring profile, container versions, properties giống? | Toolchain, effective config, image refs |
| **Dữ liệu/dependency** | Fixture committed, DB/schema, broker offset/group, Redis keys đúng? | SQL, eventId, topic/group, cache journal |
| **Thời điểm/tài nguyên** | Retry, thread overlap, CPU/DB pool/broker load khác? | Timeline, Awaitility, pool metrics, barrier |

Nếu test chỉ fail do `@Transactional` test thread chưa commit fixture cho HTTP server thread, đó là lỗi test setup/transaction boundary, không phải lý do sửa service nghiệp vụ. Nếu producer đã phát hai logical events hoặc DB có hai row cho một unique business key dưới interleaving được xác minh, đó có thể là bug của sản phẩm.

**Không sửa production code chỉ để đáp ứng một lệnh local khác task hoặc khác database** so với CI.

### Khi không thể tái hiện đầy đủ ở local

Một máy cá nhân có thể thiếu quyền chạy Docker, số CPU hoặc sandbox provider. Khi đó báo cáo:

```text
REPRO_STATUS=PARTIAL
MATCHED=commit, Gradle task, test class, JDK, seed
NOT_MATCHED=Kafka broker topology, CI worker concurrency
LOCAL_OUTCOME=PASS (class-only)
CI_OUTCOME=FAIL (full shard)
CONCLUSION=Not sufficient to dismiss original failure
NEXT_DIAGNOSTIC=Run full shard on comparable runner;
               compare consumer assignment and DB pool
```

Đây là kết luận kỹ thuật hợp lệ. “Chưa tái hiện” không đồng nghĩa “không có lỗi”.

## 27. Anti-pattern thường gặp

| Anti-pattern | Vì sao làm mất khả năng tái hiện | Thay bằng |
| --- | --- | --- |
| Log “run tests” không có command | Không biết task/filter/flags | Lưu executable + arguments + workdir |
| Dùng global `gradle` | Khác Gradle wrapper version | `./gradlew`/`gradlew.bat` |
| Thay `integrationTest` bằng `test` | Có thể chạy sai suite | Giữ task path chính xác |
| `-Pseed` nhưng test không nhận | Gradle project property không truyền tự động tới test JVM | `Test.systemProperty`/`Test.environment` |
| Chỉ lưu “parallel=true” | Thiếu JUnit mode/threads, Gradle forks, CI jobs | Execution topology đầy đủ |
| Chỉ lưu failed method | Bỏ mất interference của shard | Lưu full manifest |
| Không kiểm tra số tests thực sự chạy | 0 tests có thể trông như thành công | Validate discovery/XML/executed count |
| Copy JDBC/Kafka host CI | Docker network/mapped port khác local | Testcontainers dynamic properties |
| Local dùng H2 còn CI PostgreSQL | Khác SQL/transaction/locking | Cùng DB engine/major version |
| Dùng Kafka/Redis state cũ | Offsets, cache, retry từ run trước | Namespace/fixture cleanup đúng owner |
| Đổi seed mà không ghi | Input khác | Save seed và test owner ID |
| In toàn bộ environment | Rò secrets | Whitelist non-secret + secret names |
| Đổi timezone toàn máy | Ảnh hưởng process khác | Clock, ZoneId và test JVM config |
| Tăng timeout để test xanh | Che resource/race issue | Completion evidence, metrics, đúng deadlines |
| Bật `--debug` vô điều kiện | Dễ rò dữ liệu và đổi timing | Targeted logs, redact |
| Không upload khi fail | Mất bằng chứng quan trọng | Artifact upload `always` |
| Local pass coi như CI sai | Có thể chạy sai scope/môi trường | Ma trận khác biệt + controls |

## 28. Bài thực hành: tái hiện lỗi EnrollmentCreated trên máy cá nhân

### Bối cảnh

CI chạy `EnrollmentWorkflowIT` ở shard 3/4. HTTP API trả 201, PostgreSQL có row enrollment và outbox, nhưng Awaitility timeout sau 10 giây vì consumer không cập nhật projection. CI dùng JDK 21, Testcontainers Kafka/PostgreSQL, seed 41852, Spring profile `integration-ci` và JUnit parallelism fixed=4.

Lập trình viên chạy `.\gradlew.bat test` ở Windows và báo PASS. Nhiệm vụ là thiết kế **replay recipe và báo cáo bằng chứng**.

### Các bước

1. Ghi commit SHA, branch và working tree state của CI.
2. Lưu task path, test selector, tags, shard index/count và class manifest.
3. Đối chiếu Gradle wrapper, test JVM toolchain, Spring dependency versions.
4. Lưu JUnit parallel mode/strategy, fixed thread count và Gradle forks.
5. Ghi seed, timezone, effective Spring profile, retry/timeout config.
6. Ghi Testcontainers images, Docker availability, PostgreSQL schema, Kafka topic/group.
7. Tạo execution record với argument array và environment whitelist, **không có secrets**.
8. Trên local, chạy đúng class bằng `integrationTest`; kiểm tra JUnit XML xác nhận có tests executed.
9. Xác minh Kafka observer assigned và positive marker được nhận.
10. Kiểm tra DB fixture đã commit trước HTTP request, query sau worker transaction.
11. Nếu class chạy riêng pass, replay toàn shard manifest với concurrency giống CI.
12. So sánh consumer assignment, Kafka lag, Hikari pool và Docker CPU/RAM nếu chỉ lỗi dưới tải.
13. Dùng cùng seed và operation IDs, tạo fresh fixture cho mỗi stress iteration.
14. Nếu cần, thêm barrier để tái hiện interleaving đã gây lỗi.
15. Viết kết luận nêu **mức độ tái hiện được**, khác biệt còn lại và bằng chứng cụ thể.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| CI failure có exact command | Run class local | Class được discover/execute thật |
| Local chỉ gọi `test` | Đối chiếu CI `integrationTest` | Phát hiện sai scope |
| `-PrunSeed` chưa map vào test JVM | Test đọc seed | Phát hiện dùng default |
| JDK local khác CI | Đối chiếu toolchains | Ghi mismatch |
| Docker mapped port khác | Testcontainers start | App dùng endpoint động |
| Kafka observer chưa ready | Trigger operation | Test fail setup, không xanh giả |
| Class pass nhưng shard fail | Run full manifest | Điều tra inter-test interference |
| Cùng seed nhưng race hiếm | Test với barrier/stress | Có timeline/SQL evidence |
| Image tag thay đổi | Đối chiếu digest | Phát hiện dependency drift |
| XML không có test yêu cầu | Validate execution | Fail incomplete run |
| Secrets chỉ được cấp qua vault | Tạo recipe | Không lưu giá trị |
| Shard bị cancel | Aggregate reports | CI không báo pass sai |

### Câu hỏi tự đánh giá

1. Vì sao `./gradlew test` không chứng minh `integrationTest` đã chạy?
2. Ngoài command string, cần lưu gì để replay trên PowerShell?
3. `-PrunSeed=123` có tự thành `System.getProperty("it.run.seed")` ở test worker không?
4. `--max-workers=1` có tự tắt JUnit method parallelism không?
5. Spring profile có thể đổi Kafka/DB/HTTP client behavior như thế nào?
6. Local Docker mapped port có cần bằng CI không? Cần giống điều gì?
7. Vì sao container tag không phải immutable binary artifact?
8. Khi nào cần giữ full shard manifest thay vì chỉ failed method?
9. Seed có kiểm soát thread scheduling hoàn toàn không?
10. Vì sao negative Kafka test phải có positive observer control?
11. Phân biệt fixture chưa commit với consumer chưa sẵn sàng như thế nào?
12. Nếu executed tests=0, exit code 0 có ý nghĩa gì?
13. Dữ liệu nào không được lưu trong replay artifact?
14. Khi bật `--rerun-tasks`, report phải nói rõ điều gì?
15. Vì sao JUnit XML phải upload dù test fail?
16. Local pass với JDK và profile khác CI có phủ định failure không?
17. Khi nào cần concurrency barrier thay vì chỉ retry nhiều lần?
18. Cần bằng chứng nào để phân biệt duplicate sản phẩm và fixture collision?
19. Manifest của shard nên gắn với commit/plan version bằng cách nào?
20. Nếu local thiếu Docker, báo mức độ reproduction thế nào?

## 29. Checklist xây một CI run có thể replay

- [ ] Có executable, arguments, workdir, shell type và exit code của test invocation.
- [ ] Commit SHA, dirty state và source/build artifacts được ghi nhận.
- [ ] Sử dụng Gradle wrapper, đúng task path, class/method/tag filters.
- [ ] Có shard index/count, immutable manifest, plan version và checksum.
- [ ] Planned/discovered/executed tests được so sánh; fail nếu 0 hoặc thiếu tests ngoài ý muốn.
- [ ] Mapping Gradle `-P`/`-D`/environment sang test JVM được xác minh.
- [ ] JUnit parallel mode/strategy/threads, Gradle forks, CI concurrency được lưu.
- [ ] Test JDK/toolchain, Gradle/plugin/dependency versions được biết.
- [ ] Spring active profiles, feature flags, timeouts/retries có effective values.
- [ ] Testcontainers image refs/digests, startup/readiness và reuse policy được ghi.
- [ ] Không hardcode CI hostnames/mapped ports khi replay local.
- [ ] PostgreSQL/Kafka/Redis có schema/topic/group/cache prefix/namespace riêng.
- [ ] Fixture đã commit, transaction boundary và cleanup ownership rõ ràng.
- [ ] Random seed, Clock, timezone/locale và scheduling limits được lưu theo phạm vi.
- [ ] Producer/consumer completion và positive controls có evidence.
- [ ] Có lệnh replay đúng cho Bash và PowerShell, quote/env phù hợp.
- [ ] Secrets không xuất hiện trong lệnh, logs, manifest, JUnit XML hoặc artifacts.
- [ ] JUnit XML, container logs, failure traces được thu ngay cả khi shard fail/cancel.
- [ ] Local/CI differences được ghi trung thực, không gọi PARTIAL là FULL reproduction.
- [ ] Có thể chạy failed method, class, full shard và full suite theo thứ tự tăng scope.
- [ ] Kết luận phân biệt bug sản phẩm, harness, resource contention và timing race.

## 30. Tổng kết

**Giữ cấu hình lệnh chạy có thể tái hiện trên máy cá nhân là giữ một hợp đồng thực thi, không chỉ lưu một câu lệnh Gradle.** Hợp đồng ấy gắn đúng commit, Gradle task/filter, JUnit parallel configuration, Java toolchain, Spring profile, Docker/Testcontainers, fixture, random seed, transaction boundary và artifacts chẩn đoán. Thiếu một yếu tố quan trọng, local pass có thể chỉ là chạy sai tập test hoặc môi trường khác.

Với integration test giữa API, service, PostgreSQL, messaging và phụ thuộc ngoài, hãy lưu execution record máy đọc được, cung cấp recipe theo PowerShell/Bash, kiểm chứng test đã được execute, giữ shard manifest và tích hợp positive controls. Khi kết hợp JUnit XML, container logs, resource metrics và evidence sau commit, một lỗi “chỉ xảy ra trên CI” trở thành giả thuyết có điều kiện và quy trình kiểm chứng rõ ràng, giúp suite ổn định hơn mà không che đi race condition hoặc bug tích hợp thực sự.





