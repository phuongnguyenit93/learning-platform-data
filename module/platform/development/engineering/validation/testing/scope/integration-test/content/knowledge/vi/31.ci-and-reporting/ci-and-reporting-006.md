# Thu thập báo cáo XML, HTML, log và dữ liệu chẩn đoán

## 1. Khi integration test thất bại trong CI, cần giữ lại bằng chứng nào?

Một pipeline kiểm thử nền tảng học tập có 800 integration tests. Trên máy developer, suite chạy xanh. Trong CI, một test ghi danh thỉnh thoảng timeout khi chờ PostgreSQL; một Kafka listener đôi khi không xử lý event; một test khác chỉ fail khi chạy song song.

Nếu pipeline chỉ hiển thị dòng `Tests failed` rồi xóa workspace, nhóm phát triển không biết:

- Test nào fail, test nào skip, test nào chưa chạy?
- Assertion thất bại hay test không khởi động được Spring context?
- PostgreSQL container có khởi động không, migration đã hoàn tất chưa?
- Hikari pool có hết connections hay SQL đang chờ row lock?
- Kafka consumer đã được assign partition chưa, event đã append chưa?
- Test timeout ở bước nào, mất bao lâu, có retry lần nào?
- Lỗi xuất hiện ở một shard, một JVM fork hay trên mọi runner?
- Failure có phải flaky hay là regression ổn định?

Một hệ thống báo cáo tốt giữ được **bằng chứng có thể liên kết với nhau**: XML cho kết quả test có cấu trúc, HTML để con người đọc, logs để thấy chuỗi sự kiện và diagnostics để hiểu trạng thái dependency/runtime. Những artifacts này phải được thu thập cả khi test fail, được gắn với đúng build/shard/fork và được bảo vệ khỏi lộ secrets hoặc dữ liệu cá nhân.

Bài này thuộc chương **CI và báo cáo** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module học thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt test result XML, HTML report, application logs và diagnostic artifacts.
2. Xác định vị trí báo cáo Maven Surefire/Failsafe và Gradle Test.
3. Cấu hình CI lưu artifacts ngay cả khi test hoặc build thất bại.
4. Liên kết test results, logs, Testcontainers output và CI metadata bằng build/run/shard IDs.
5. Thu thập thông tin Spring context, PostgreSQL, HikariCP, Kafka, RabbitMQ và HTTP stubs khi failure.
6. Phân biệt test assertion failure, test error, skipped test và infrastructure/build failure.
7. Bảo vệ logs/artifacts khỏi credentials, tokens, PII và dữ liệu nhạy cảm.
8. Thiết kế retention, naming, size limits và artifact access phù hợp.
9. Chẩn đoán flaky tests bằng evidence, không dựa vào việc rerun cho đến khi xanh.
10. Xây dựng checklist báo cáo tích hợp đáng tin cậy cho CI.

## 2. Bốn loại bằng chứng bổ trợ nhau

| Artifact | Trả lời câu hỏi | Định dạng thường gặp | Người/Tool sử dụng |
| --- | --- | --- | --- |
| **Test result report** | Test nào pass/fail/error/skip và vì sao? | JUnit XML hoặc định dạng XML tương thích | CI test publisher, IDE, dashboard |
| **Human-readable report** | Tổng quan suite, thời gian, stack trace, package/class nào fail? | HTML | Developer, reviewer, QA |
| **Logs** | Hệ thống đã làm gì theo thời gian? | Text hoặc structured JSON | Developer, log search |
| **Diagnostic bundle** | Dependency/process ở trạng thái nào lúc failure? | Text/JSON, container logs, metrics snapshot, config đã lọc | Người điều tra sự cố |

Không loại nào thay thế hoàn toàn loại khác:

- XML có cấu trúc tốt cho CI, nhưng thường không đủ ngữ cảnh để giải thích tại sao DB container không sẵn sàng.
- HTML dễ xem, nhưng không phải mọi CI tool đều parse HTML để thống kê.
- Logs kể diễn biến, nhưng không phải nguồn tin cậy để đếm số tests nếu output bị truncate.
- Diagnostics cho thấy runtime state, nhưng snapshot sau failure có thể khác thời điểm lỗi xảy ra.

### Kết quả test khác kết quả build

Một pipeline có thể thất bại vì:

1. Test assertion thất bại.
2. Test ném exception ngoài assertion (test error).
3. Test bị skipped/aborted theo điều kiện.
4. Compile/package/checkstyle/lint thất bại trước khi test chạy.
5. Test JVM bị kill, runner hết disk/memory hoặc Docker daemon lỗi.
6. CI artifact upload/publish thất bại sau khi test đã hoàn tất.

**Không diễn giải mọi build failure thành test failure.** Báo cáo cần giữ exit code và stage/job đã thất bại, cùng số test thực sự được thực thi.

## 3. JUnit XML: định dạng máy có thể đọc

JUnit XML là tên thường dùng cho một họ định dạng báo cáo XML, không phải một schema duy nhất được mọi runner phát ra giống hệt. Maven Surefire, Gradle, JUnit Platform listeners và CI publishers có thể khác nhau về root elements, attributes, nesting, timestamps và metadata.

### Một ví dụ rút gọn

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite
    name="com.example.EnrollmentServiceIT"
    tests="3"
    failures="1"
    errors="0"
    skipped="1"
    time="2.417">
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="rejectsDuplicateEnrollment"
      time="0.221"/>
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="createsEnrollmentAndOutboxEvent"
      time="0.496"/>
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="waitsForProjection"
      time="1.700">
    <failure
        message="Expected projection row to exist"
        type="org.opentest4j.AssertionFailedError">
      expected row was absent after deadline
    </failure>
  </testcase>
</testsuite>
```

Đây chỉ là minh họa cấu trúc. XML thật có thể gồm nhiều `<testsuite>` trong `<testsuites>`, các node `<properties>`, `<system-out>`, `<system-err>`, `<error>` hoặc `<skipped>`. Không viết parser giả định mọi report có đúng một root/attribute giống ví dụ này.

### Các trường thường có

| Trường | Ý nghĩa |
| --- | --- |
| `tests` | Số test cases được ghi trong suite |
| `failures` | Test cases có assertion failure |
| `errors` | Test cases kết thúc bằng lỗi/exception theo mapping của runner |
| `skipped` | Test cases bị bỏ qua |
| `time` | Thời gian chạy được báo cáo, đơn vị thường là giây |
| `classname` | Lớp hoặc định danh nhóm test |
| `name` | Tên test case |
| `failure` | Nội dung assertion failure/stack trace |
| `error` | Exception/error ngoài assertion theo report provider |
| `system-out` / `system-err` | Output gắn với suite/test tùy runner |
| `properties` | Metadata runner đưa vào report |

Một số test engine/CI tools có thể ánh xạ aborted tests, assumptions, retries hoặc parameterized invocations theo cách khác nhau. Kiểm tra report do **đúng plugin/provider/version** của build tạo ra.

### Vì sao XML quan trọng trong CI?

- CI có thể tổng hợp pass/fail/skip mà không phải đọc console log.
- Có thể hiển thị test name, failure message và stack trace trong giao diện pipeline.
- Có thể so sánh thời gian chạy giữa các builds.
- Có thể phát hiện test mới, test biến mất hoặc số test giảm bất thường.
- Có thể lưu lịch sử flakiness nếu hệ thống report hỗ trợ.

### XML không tự đảm bảo report đầy đủ

Nếu JVM bị kill đột ngột hoặc test process crash trước khi flush report, file XML có thể thiếu hoặc chưa hoàn chỉnh. CI cần ghi nhận trường hợp **không có report** khác với “0 tests failed”. Khi build kết thúc bất thường, dùng console/build logs và runner diagnostics để giải thích report thiếu.

## 4. Maven Surefire và Failsafe

Maven thường dùng:

- **Surefire** để chạy unit tests trong phase `test`.
- **Failsafe** để chạy integration tests theo các goals/phases như `integration-test` và `verify`.

Quy ước đặt tên mặc định thường nhận các class như `*Test` cho Surefire và `*IT` cho Failsafe, nhưng pattern thực tế có thể cấu hình. Đừng giả định mọi class tên `IT` đã chạy chỉ vì Maven build xanh; kiểm tra Failsafe execution và số tests.

### Đường dẫn report mặc định thường gặp

```text
target/
  surefire-reports/
    TEST-com.example.SomeUnitTest.xml
    com.example.SomeUnitTest.txt
  failsafe-reports/
    TEST-com.example.EnrollmentApiIT.xml
    com.example.EnrollmentApiIT.txt
```

Đây là vị trí mặc định phổ biến, có thể đổi qua plugin configuration hoặc multi-module project. CI phải thu cả `target/surefire-reports` và `target/failsafe-reports` nếu pipeline chạy cả hai.

### Cấu hình Failsafe minh họa

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <reportsDirectory>
          ${project.build.directory}/failsafe-reports
        </reportsDirectory>
        <trimStackTrace>false</trimStackTrace>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Version `3.5.2` chỉ là ví dụ minh họa; dùng version đã được dự án quản lý/pin. `trimStackTrace=false` giữ stack trace chi tiết hơn trong report nhưng có thể làm artifact lớn hơn; vẫn cần redaction trước khi publish nếu output có thông tin nhạy cảm.

### Chạy đúng lifecycle

```bash
mvn -B clean verify
```

`verify` chạy các phases trước đó trong lifecycle, gồm `integration-test` và Failsafe `verify` nếu plugin được bind đúng. Chỉ gọi `mvn integration-test` có thể bỏ qua bước `verify` nơi Failsafe tổng hợp/fail build theo kết quả integration tests. Với multi-module, xác định module/aggregator nào thực sự chạy integration tests.

### Failures vs errors trong Failsafe

Failsafe có cơ chế trì hoãn làm build fail đến phase `verify` để các bước teardown sau `integration-test` có thể chạy. Vì vậy console có thể hiển thị test failures ở integration-test nhưng Maven chỉ trả build failure tại verify. Đây là hành vi có chủ đích, không nên bỏ qua `verify` trong CI.

### Text reports và XML

Text `.txt` hữu ích để đọc nhanh, XML để CI parse. Không chỉ upload XML rồi bỏ text khi cần giữ console diagnostics; cũng không dùng text report làm nguồn đếm test nếu XML đã có cấu trúc.

## 5. Gradle Test reports

Gradle Test task thường tạo:

```text
build/
  test-results/
    test/
      TEST-com.example.EnrollmentApiIT.xml
      binary/
  reports/
    tests/
      test/
        index.html
```

Với task khác như `integrationTest`, thư mục thường mang tên task:

```text
build/test-results/integrationTest/
build/reports/tests/integrationTest/
```

Đường dẫn cụ thể phụ thuộc task name, Gradle version, project layout và report configuration.

### Tạo integrationTest task minh họa

```kotlin
val integrationTest by tasks.registering(Test::class) {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = sourceSets["integrationTest"].output.classesDirs
    classpath = sourceSets["integrationTest"].runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTest)
}
```

Đây là một pattern Gradle Kotlin DSL, giả định source set `integrationTest` đã được khai báo và dependencies đã được gắn. Một số dự án dùng plugin/convention riêng để tạo source set và task. Đảm bảo CI chạy `check` hoặc gọi trực tiếp task tích hợp, không chỉ `test`.

### Cấu hình report

```kotlin
tasks.withType<Test>().configureEach {
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

Tên property có thể khác theo Gradle API/version; ví dụ trên minh họa cấu hình bật XML/HTML cho các `Test` tasks. Kiểm tra Gradle version được pin và output sau một lần chạy thật.

### Gradle test logging

```kotlin
tasks.withType<Test>().configureEach {
    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging
            .TestExceptionFormat.FULL
        showStandardStreams = false
    }
}
```

`showStandardStreams=false` tránh đẩy toàn bộ test stdout/stderr vào console; vẫn có thể lưu file logs riêng. Nếu bật streams để debug, nhớ redaction và kiểm soát log volume.

### Multi-project builds

Mỗi subproject có thể tạo reports trong `subproject/build/...`. CI artifact glob cần bao phủ mọi module nhưng tránh gom nhầm output cũ từ cache/workspace reuse. `clean` trước build hoặc output directory riêng theo build giúp loại stale reports.

## 6. Chọn report publisher phù hợp với CI

CI thường có bước “publish test results” đọc JUnit XML và một bước “upload artifacts” lưu HTML/logs/diagnostics.

| CI platform | Test result ingestion thường dùng | Artifact storage |
| --- | --- | --- |
| GitHub Actions | Action/step parse JUnit XML hoặc test reporter | `upload-artifact` |
| GitLab CI | `artifacts:reports:junit` | `artifacts:paths` |
| Jenkins | `junit` pipeline step/plugin | `archiveArtifacts` |
| Azure Pipelines | `PublishTestResults` | `PublishBuildArtifacts`/Pipeline Artifacts |
| Buildkite | Test analytics/plugin hoặc JUnit upload | Job artifacts |

Tên action/plugin và cú pháp phụ thuộc phiên bản CI. Không giả định upload XML như file thường sẽ tự hiển thị tab test results; cần cấu hình **test result publisher** riêng.

### Hai bước khác nhau

1. **Publish test results:** CI đọc XML để tổng hợp kết quả test.
2. **Upload artifacts:** lưu XML/HTML/logs/diagnostics để tải xuống hoặc tra cứu.

Một số CI publisher cũng giữ bản report đã parse; vẫn nên giữ file gốc khi cần forensic/debugging, theo retention policy.

## 7. GitHub Actions: publish XML và upload artifacts kể cả khi test fail

Một workflow thường có các bước:

1. Checkout source.
2. Cài Java/build tool và cache dependencies.
3. Chạy unit/integration tests.
4. Publish JUnit XML.
5. Upload HTML/XML/logs/diagnostics.

### Ví dụ workflow Maven

```yaml
name: integration-tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  integration:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run verification
        run: mvn -B clean verify

      - name: Publish Surefire and Failsafe XML
        if: always()
        uses: dorny/test-reporter@v1
        with:
          name: Maven test results
          path: |
            **/target/surefire-reports/TEST-*.xml
            **/target/failsafe-reports/TEST-*.xml
          reporter: java-junit

      - name: Upload test reports and diagnostics
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-reports-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
            **/target/diagnostics/**
            **/target/test-logs/**
          if-no-files-found: warn
          retention-days: 14
```

Đây là workflow minh họa, cần điều chỉnh version actions theo policy/security của tổ chức. `if: always()` giúp bước publish/upload chạy sau khi test step fail thông thường; khi workflow bị hủy cưỡng bức hoặc runner mất hoàn toàn, không thể bảo đảm artifacts sẽ được tạo/upload. Nếu dùng `always()` cho bước có thể chờ lâu, cân nhắc điều kiện tránh chạy khi job bị cancel theo yêu cầu pipeline.

### Vì sao đặt publisher sau test?

Publisher phải chạy sau khi report XML được ghi. Nếu đặt trước, CI sẽ báo không có file. `if: always()` không tạo report cho test process đã crash; nó chỉ cho phép bước sau chạy dù step trước có exit code khác 0.

### Không dùng một artifact name cho nhiều matrix jobs

Nếu workflow có matrix Java/DB/shard, mỗi job cần artifact name riêng (ví dụ thêm matrix labels) hoặc upload theo cơ chế merge có chủ đích. Nếu mọi jobs ghi cùng artifact name, có thể collision hoặc kết quả bị trộn không truy ra nguồn.

## 8. GitLab CI: test report và artifact paths

GitLab tách `artifacts:reports:junit` để hiển thị test results với `artifacts:paths` để tải các file khác.

### Ví dụ

```yaml
integration-tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn -B clean verify
  artifacts:
    when: always
    expire_in: 14 days
    reports:
      junit:
        - "**/target/surefire-reports/TEST-*.xml"
        - "**/target/failsafe-reports/TEST-*.xml"
    paths:
      - "**/target/surefire-reports/"
      - "**/target/failsafe-reports/"
      - "**/target/diagnostics/"
      - "**/target/test-logs/"
```

Cú pháp chính xác của glob/artifact reports tùy GitLab version và runner. Kiểm tra pipeline để xác nhận nested multi-module paths được thu thập. `when: always` giúp giữ artifacts khi script thất bại, trong giới hạn runner vẫn còn hoạt động.

### Gradle project

Đổi image/command sang Gradle và thêm:

```yaml
script:
  - ./gradlew clean check
artifacts:
  when: always
  reports:
    junit:
      - "**/build/test-results/**/*.xml"
  paths:
    - "**/build/reports/tests/"
    - "**/build/test-results/"
    - "**/build/diagnostics/"
```

Nếu unit tests và integration tests dùng các Gradle tasks riêng, report folders có thể khác nhau. Glob cần bao phủ cả hai, nhưng không nên gom report cũ trong workspace reuse.

## 9. Jenkins: JUnit publisher và archive artifacts

Trong Jenkins Pipeline:

```groovy
pipeline {
    agent any
    stages {
        stage('Verify') {
            steps {
                sh 'mvn -B clean verify'
            }
        }
    }
    post {
        always {
            junit(
                testResults: '**/target/surefire-reports/TEST-*.xml,**/target/failsafe-reports/TEST-*.xml',
                allowEmptyResults: false
            )
            archiveArtifacts(
                artifacts: '**/target/diagnostics/**,**/target/test-logs/**,**/target/failsafe-reports/**',
                allowEmptyArchive: true
            )
        }
    }
}
```

Ví dụ phụ thuộc Jenkins Pipeline/JUnit plugin và agent shell phù hợp. `allowEmptyResults: false` khiến thiếu XML được coi là một vấn đề rõ ràng thay vì silently báo suite không lỗi. Với pipeline có stage có chủ đích không chạy test, cấu hình publisher riêng cho stage đó thay vì bỏ qua missing reports cho mọi trường hợp.

`post { always { ... } }` chạy khi pipeline đi đến post condition, nhưng không thể thu thập artifacts nếu agent/container đã bị hủy hoặc workspace bị mất trước đó.

## 10. Quy tắc thiết kế artifact path và tên file

Artifact phải trả lời được **nó đến từ build nào, task nào và test execution nào**.

### Cấu trúc gợi ý

```text
artifacts/
  <run-id>/
    <commit-sha>/
      <module>/
        <task>/
          <shard>/
            junit/
            html/
            logs/
            diagnostics/
```

Không nhất thiết phải tự di chuyển output của Maven/Gradle sang cấu trúc này. Có thể giữ output nguyên bản trong workspace rồi đặt artifact name/metadata theo các thành phần tương tự.

### Metadata nên gắn kèm

| Metadata | Ví dụ | Mục đích |
| --- | --- | --- |
| Build/run ID | `ci-94821` | Liên kết job và artifact |
| Commit SHA | `a1b2c3d` | Xác định source |
| Branch/PR | `feature/enrollment` | Tìm ngữ cảnh thay đổi |
| Module | `integration-test` | Xác định project |
| Task/phase | `failsafe` / `integrationTest` | Phân biệt suite |
| Shard/fork | `shard-2`, `fork-1` | Tìm concurrency scope |
| Runner image | `ubuntu-24.04`, JDK 21 | Môi trường chạy |
| Database/broker image | PostgreSQL/Kafka tag | Tái lập dependency |
| Test tags/profile | `integration`, `postgres` | Hiểu subset được chạy |
| Start/end timestamps | UTC ISO-8601 | Tính thời lượng/timeline |

Metadata nên được đặt ở CI environment, test report properties hoặc file manifest nhỏ. Không ghi environment secrets hoặc toàn bộ environment variables vào manifest.

### Tránh ghi đè report

Hai JVM forks có thể chạy cùng một class/test method. Nếu custom extension ghi file `diagnostics/EnrollmentApiIT.txt` cố định, một fork có thể ghi đè file của fork kia. Dùng unique name có run ID/fork ID/test invocation ID hoặc để mỗi process có output directory riêng. Không dùng timestamp độ phân giải thấp làm unique key duy nhất.

### Tránh stale reports

Nếu workspace được tái sử dụng và test run mới không tạo report vì task không chạy, glob có thể upload XML cũ từ lần trước. Dùng `clean`, output directory theo build hoặc xóa đúng report output trước run. CI cần phân biệt report hiện tại với report từ cache/artifact restore.

## 11. Logs: kể lại diễn biến theo thời gian

Logs nên giúp trả lời:

- Request/test nào bắt đầu và kết thúc?
- Service gọi dependency nào?
- Container/listener/connection pool có ready không?
- Timeout xảy ra ở bước nào?
- Exception được throw, translate, retry hoặc swallow ở đâu?
- Test cleanup có hoàn tất không?

### Structured logging

Một event log dạng JSON minh họa:

```json
{
  "timestamp": "2026-12-12T08:14:22.483Z",
  "level": "ERROR",
  "service": "enrollment-api",
  "event": "projection_wait_timeout",
  "testRunId": "ci-94821",
  "testId": "EnrollmentProjectionIT.waitsForProjection",
  "correlationId": "it-7f3d",
  "eventId": "event-3a91",
  "dependency": "postgres",
  "durationMs": 5000,
  "exception": "ConditionTimeoutException"
}
```

Đây là ví dụ schema log, không phải format bắt buộc. Các field quan trọng:

- Timestamp có timezone (thường UTC) để ghép timeline giữa services.
- Level/event name để lọc.
- Test/build/run identity để tìm đúng execution.
- Correlation/event ID để nối HTTP → service → DB/outbox → broker → consumer.
- Dependency và duration để khoanh vùng.
- Exception type/message đã lọc dữ liệu nhạy cảm.

### MDC và correlation IDs

SLF4J MDC có thể gắn `testRunId`, `testId`, `correlationId` vào mọi log trong thread hiện tại. Với async executors, MDC không tự luôn được truyền sang worker; cần TaskDecorator/context propagation phù hợp và phải cleanup sau task để tránh log của test khác mang nhầm ID.

Đừng đưa toàn bộ test input hoặc token vào MDC. IDs nên là identifiers không nhạy cảm và có cardinality phù hợp cho logs/traces (không nhất thiết phù hợp làm metric labels).

### Log levels

| Level | Dùng cho |
| --- | --- |
| ERROR | Failure không thể xử lý, test/runtime error |
| WARN | Retry, timeout sắp chạm ngưỡng, degraded dependency |
| INFO | Lifecycle quan trọng: container ready, migration complete, test workflow milestones |
| DEBUG | SQL category, request/response metadata đã lọc, detailed test flow |
| TRACE | Chẩn đoán sâu, chỉ bật có chọn lọc vì rất nhiều dữ liệu |

Trong CI, DEBUG/TRACE có thể làm logs quá lớn và lộ payload. Bật theo module/test khi điều tra, không mặc định toàn bộ suite.

### Console logs và file logs

Console phù hợp cho stage-level progress và failure summary. File logs giúp lưu chi tiết theo module/test, nhưng cần đảm bảo file được flush/close và upload sau failure. Nếu logs chỉ tồn tại trong container filesystem, copy chúng ra workspace trước khi container bị xóa.

### Không chỉ dựa vào test stdout

Test process có thể capture stdout/stderr theo suite và ghi vào XML/HTML. Application logs thường đi qua logging framework riêng. Định cấu hình cả hai nguồn nếu cần; tránh ghi trùng mọi output ở nhiều nơi làm artifact tăng gấp nhiều lần.

## 12. Diagnostic bundle: ghi lại trạng thái dependency và runtime

Khi một integration test timeout, chỉ có stack trace thường chưa đủ. Một bundle chẩn đoán tốt lưu **một ảnh chụp có chọn lọc** của các dependency ngay quanh failure.

### Thành phần nên cân nhắc

| Thành phần | Dữ liệu hữu ích | Tránh thu thập |
| --- | --- | --- |
| Test JVM | Java version, heap usage, thread dump khi cần | Heap dump mặc định cho mọi failure |
| Spring TestContext | Context ID, active profiles, startup exception/cause | Toàn bộ environment/property sources có secrets |
| PostgreSQL | `pg_stat_activity`, `pg_locks`, version, container logs | Full production-like table dumps |
| HikariCP | Active/idle/total/waiting, pool name, config đã lọc | JDBC URL có credentials |
| Kafka | Topic partitions, group assignment/lag, broker logs | Payload chứa dữ liệu cá nhân |
| RabbitMQ | Queue ready/unacked, consumer count, broker logs | Message body không cần thiết |
| Redis | Ping/info đã lọc, key namespace của test | `DUMP` mọi key hoặc toàn bộ cache |
| WireMock | Request journal đã lọc, stub/scenario IDs | Authorization headers/body secrets |
| HTTP client | Acquire/connect/response timeout, pool metrics | Raw auth tokens và full request headers |
| CI runner | OS/image, CPU/memory/disk, exit code, shard/fork | Host credentials hoặc environment secrets |

Không cần thu mọi thứ trong mọi run. Thu diagnostics nhẹ ở mọi failure; chỉ lấy thread dump, broker admin snapshots hoặc query chi tiết khi có tín hiệu liên quan.

### Manifest của một lần chạy

```json
{
  "schemaVersion": 1,
  "runId": "ci-94821",
  "commit": "a1b2c3d",
  "module": "integration-test",
  "task": "failsafe",
  "shard": "2-of-4",
  "fork": "1",
  "javaVersion": "21",
  "runner": "ubuntu-24.04",
  "database": "postgres:16-alpine",
  "startedAt": "2026-12-12T08:00:00Z",
  "finishedAt": "2026-12-12T08:06:12Z",
  "result": "failed",
  "failedTests": 1,
  "diagnostics": [
    "postgres/pg-stat-activity.txt",
    "hikari/pool-metrics.json",
    "containers/postgres.log"
  ]
}
```

Manifest là file nhỏ giúp liên kết các artifacts. Dùng timestamps UTC và schema version để format có thể tiến hóa. Tránh nhúng mọi config/runtime environment vào manifest; lưu tên image/tag, profile và các IDs cần thiết là đủ cho nhiều trường hợp.

## 13. PostgreSQL và HikariCP: dữ liệu chẩn đoán khi timeout

Khi repository call timeout, cần phân biệt:

- Không mượn được connection từ Hikari pool.
- Đã có connection nhưng đang chờ row/table lock.
- Query chạy lâu do plan/dữ liệu.
- PostgreSQL container không ready hoặc mất kết nối.
- Transaction đã bị rollback/connection bị đóng.

### Hikari pool metrics

Có thể lấy snapshot qua MXBean:

```java
HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

Map<String, Object> snapshot = Map.of(
    "poolName", dataSource.getPoolName(),
    "active", pool.getActiveConnections(),
    "idle", pool.getIdleConnections(),
    "total", pool.getTotalConnections(),
    "awaiting", pool.getThreadsAwaitingConnection()
);
```

Snapshot này chỉ có ý nghĩa nếu datasource thực sự là Hikari và pool đang được khởi tạo. Các counters có thể đổi ngay sau khi đọc; ghi thêm timestamp và không coi snapshot là một transactionally consistent view.

### PostgreSQL active sessions và locks

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    left(query, 500) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
```

Query này minh họa cách xem session state trong môi trường test. `pg_stat_activity` visibility phụ thuộc role/permissions; `query` có thể chứa literal hoặc thông tin nhạy cảm, vì vậy chỉ lưu excerpt đã lọc hoặc bỏ query text nếu không cần.

Có thể kiểm tra lock wait với `pg_locks` kết hợp `pg_stat_activity`, nhưng không mặc định mọi lock row đều là blocker. Dùng PostgreSQL diagnostics phù hợp version và role.

### Khi container còn sống

Testcontainers container có thể cung cấp logs qua API container trong lúc resource còn tồn tại. Thu log trước khi container stop/remove, hoặc gắn container log consumer để ghi ra file liên tục. Sau khi extension dừng container, việc gọi `getLogs()` có thể không còn khả thi.

### Một bundle PostgreSQL tối thiểu

```text
diagnostics/
  postgres/
    version.txt
    pg-stat-activity.txt
    pg-locks.txt
    container.log
  hikari/
    pool-metrics.json
```

Không cần export toàn database. Nếu test cần giữ schema/data để tái lập, chỉ tạo dump **test-only**, giới hạn dung lượng, kiểm tra PII/secrets và đặt retention ngắn.

## 14. Kafka và RabbitMQ diagnostics

### Kafka

Khi consumer không thấy event, các câu hỏi hữu ích:

1. Producer send có thành công/ack không?
2. Event được ghi vào topic/partition/offset nào?
3. Topic có bao nhiêu partitions và retention/config ra sao?
4. Consumer group đã join chưa, member nào được assign partition?
5. Offset committed/current lag là bao nhiêu?
6. Consumer bị pause, poll timeout, deserialization error hay handler exception?

Diagnostics có thể lưu:

```text
kafka/
  topic-description.json
  consumer-group-description.json
  consumer-lag.json
  broker.log
  test-probe-events.json
```

Chỉ lưu event IDs/keys/partition/offset và payload đã mask khi đủ để điều tra. Consumer group metadata có thể không có ngay sau khi consumer rời group; snapshot cần được lấy lúc container/client còn hoạt động.

### RabbitMQ

Với RabbitMQ, phân biệt:

- Ready messages trong queue.
- Unacknowledged/in-flight messages.
- Consumer count và prefetch.
- Publish confirms/nacks.
- Redelivery/dead-letter routing.
- Channel/connection closures và broker alarms.

```text
rabbitmq/
  queue-stats.json
  consumer-stats.json
  broker.log
  topology.json
```

Queue depth bằng 0 không chứng minh consumer đã xử lý xong nếu messages đang unacked. Ghi cả ready/unacked/consumer state và business DB oracle.

### Khi nào nên lấy broker logs?

Lấy logs khi broker startup, topology declaration, auth/connection, resource alarms hoặc protocol errors có liên quan. Không cần dump toàn broker log trong mọi success run; khi failure, giới hạn file theo dung lượng/thời gian để tránh artifact quá lớn.

## 15. Testcontainers: thu logs và metadata trước khi resource biến mất

Testcontainers giúp kiểm tra dependency thật trong CI, nhưng lifecycle của container thường kết thúc khi test/class/suite đóng. Nếu chỉ thu diagnostics sau khi toàn suite xong, container có thể đã bị xóa.

### Lưu log container có chọn lọc

Một helper minh họa:

```java
static void writeContainerDiagnostics(
        GenericContainer<?> container,
        Path output
) throws IOException {
    Files.createDirectories(output.getParent());
    Files.writeString(
        output,
        "containerId=" + container.getContainerId() + System.lineSeparator()
            + "image=" + container.getDockerImageName()
            + System.lineSeparator()
            + container.getLogs()
    );
}
```

Helper cần được gọi khi container đã start và trước khi container bị stop. `getLogs()` có thể trả log dài; nên giới hạn thời gian/bytes hoặc stream ra file nếu log lớn. Không ghi env vars/container inspect đầy đủ nếu có passwords/tokens.

### Thu thập khi test fail

Có thể tích hợp helper với JUnit `TestWatcher`, extension callback hoặc `@AfterEach` theo lifecycle phù hợp. Nhưng phải kiểm tra thứ tự callback với Testcontainers extension và scope của container:

- Method-scoped container có thể đã dừng trước callback khác tùy extension ordering.
- Static class-scoped container thường sống đến hết class, nhưng không phải suite.
- Singleton container có lifecycle riêng, owner không được để test bất kỳ tự stop.

Nếu cần đảm bảo log capture trước stop, chủ động quản lý resource lifecycle/extension ordering hoặc attach log consumer từ khi container khởi động.

### Diagnostics không được làm thay đổi test outcome

Nếu `getLogs()`/ghi file diagnostics thất bại, giữ exception đó như **secondary diagnostic failure** và bảo toàn failure gốc của test. Không để lỗi upload/logging che mất assertion ban đầu. Ghi rõ diagnostic collector failed và path/file không tạo được.

## 16. JUnit extension: thu thập thông tin khi test thất bại

JUnit Jupiter cung cấp `TestWatcher` để nhận kết quả test. Một extension có thể gọi diagnostic collector khi test fail.

```java
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.TestWatcher;

class FailureDiagnosticsExtension implements TestWatcher {

    private final DiagnosticCollector collector;

    FailureDiagnosticsExtension(DiagnosticCollector collector) {
        this.collector = collector;
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause
    ) {
        try {
            collector.capture(
                context.getUniqueId(),
                context.getDisplayName(),
                cause
            );
        } catch (Exception diagnosticFailure) {
            // Không thay thế failure gốc bằng lỗi thu diagnostics.
            System.err.println(
                "Could not capture test diagnostics: "
                    + diagnosticFailure.getClass().getSimpleName()
            );
        }
    }
}
```

`DiagnosticCollector` là application/test helper do dự án định nghĩa. Ví dụ không giả định mọi diagnostics có thể lấy trong callback: dependency có thể đã đóng hoặc context có thể đã bị hủy. Với thông tin cần lấy trước teardown, dùng extension callbacks/lifecycle owner phù hợp hoặc log consumer chạy liên tục.

### Đăng ký extension

Khi extension cần một `DiagnosticCollector` được cấu hình theo CI run, có thể đăng ký instance bằng `@RegisterExtension` như ví dụ ở mục 17. Nếu muốn dùng `@ExtendWith`, extension cần constructor mà JUnit có thể khởi tạo hoặc cần parameter resolver/extension store phù hợp. Không giả định JUnit tự inject một constructor tùy ý.

Không khởi tạo Spring context thứ hai bên trong watcher chỉ để đọc metrics; điều đó có thể gây thêm lỗi và làm diagnostics sai lệch.

### TestWatcher không thay thế test result XML

`TestWatcher` có thể thu thêm context, nhưng JUnit engine/build plugin vẫn chịu trách nhiệm tạo result report. Không tự viết một XML report riêng thiếu chuẩn rồi yêu cầu CI coi đó là JUnit XML chính thức. Hãy thêm file diagnostics bên cạnh report chuẩn.

## 17. Ghi diagnostics vào file theo từng test invocation

Nếu nhiều tests/forks cùng ghi một file, dữ liệu có thể bị ghi đè hoặc trộn. Tên file nên dựa trên run ID, shard/fork và test unique ID đã được sanitize.

### Quy tắc tạo tên

```text
diagnostics/
  run-ci-94821/
    shard-2/
      fork-1/
        EnrollmentProjectionIT-waitsForProjection-<id>.json
        EnrollmentProjectionIT-waitsForProjection-<id>.log
```

Không đưa toàn bộ JUnit unique ID vào path mà không sanitize: nó có thể chứa ký tự phân cách, display names dài hoặc tham số dữ liệu. Có thể dùng hash ngắn của unique ID làm suffix, còn tên class/method đã lọc để dễ đọc.

### Collector có cấu trúc

```java
record TestFailureDiagnostic(
    String runId,
    String testUniqueId,
    String displayName,
    String exceptionType,
    String message,
    Instant capturedAt
) {}

final class DiagnosticCollector {
    private final Path root;
    private final String runId;

    DiagnosticCollector(Path root, String runId) {
        this.root = root;
        this.runId = runId;
    }

    void capture(
            String uniqueId,
            String displayName,
            Throwable failure
    ) throws IOException {
        String safeName = sanitize(displayName);
        String suffix = shortHash(uniqueId);
        String shard = System.getenv().getOrDefault("CI_SHARD", "local");
        String fork = System.getenv().getOrDefault("CI_FORK", "0");
        Path target = root.resolve(runId)
            .resolve(sanitize(shard))
            .resolve(sanitize(fork))
            .resolve(safeName + "-" + suffix + ".json");

        Files.createDirectories(target.getParent());
        TestFailureDiagnostic diagnostic =
            new TestFailureDiagnostic(
                runId,
                uniqueId,
                displayName,
                failure.getClass().getName(),
                redact(failure.getMessage()),
                Instant.now()
            );
        writeJsonAtomically(target, diagnostic);
    }
}
```

`sanitize`, `shortHash`, `redact` và `writeJsonAtomically` là helper minh họa cần triển khai bằng thư viện JSON/IO của dự án. Ghi file atomically (temporary file rồi move) giúp tránh artifact nửa chừng nếu process dừng trong lúc ghi. Không serialize nguyên Throwable hoặc mọi stack frame nếu chúng có thể chứa tokens/URLs nhạy cảm; stack trace đã lọc có thể được giữ trong report chuẩn.

### Đăng ký instance đúng cách

```java
class EnrollmentProjectionIT {
    @RegisterExtension
    final FailureDiagnosticsExtension diagnostics =
        new FailureDiagnosticsExtension(
            new DiagnosticCollector(
                Path.of("target", "diagnostics"),
                System.getenv().getOrDefault("CI_RUN_ID", "local")
            )
        );
}
```

Ví dụ minh họa cần import `@RegisterExtension` và có extension constructor tương ứng. Khi nhiều test instances cùng class được tạo, chọn static/instance extension lifecycle phù hợp và bảo đảm collector thread-safe nếu callback có thể chạy song song. Output directory phải tách theo fork/shard để không va chạm cross-process.

## 18. Tổng hợp reports từ nhiều module, forks và shards

Một build phân tán có thể tạo nhiều XML reports:

```text
Shard 1:
  module-api/target/failsafe-reports/*.xml
  module-persistence/target/failsafe-reports/*.xml

Shard 2:
  module-api/target/failsafe-reports/*.xml
  module-messaging/target/failsafe-reports/*.xml
```

Không chỉ copy tất cả file về một folder rồi tin rằng tên luôn duy nhất. Hai forks có thể tạo cùng `TEST-com.example.SomeIT.xml`; một thao tác copy phẳng sẽ ghi đè file.

### Giữ namespace trước khi merge

```text
merged-input/
  shard-1/
    module-api/
      TEST-com.example.SomeIT.xml
  shard-2/
    module-api/
      TEST-com.example.SomeIT.xml
```

Giữ nguyên đường dẫn nguồn trong artifact hoặc đặt prefix shard/module trước khi merge. Nếu publisher có hỗ trợ nhiều globs/paths, cấu hình nó đọc từ mọi namespace. Nếu cần merge thành một report duy nhất, dùng tool hỗ trợ định dạng report thực tế và kiểm tra không trùng test identifiers.

### Duplicate test names

JUnit XML có thể dùng `classname` + `name` hoặc định danh provider-specific. Parameterized tests, repeated tests và test retries có thể có tên giống hoặc được encode khác nhau. Khi hợp nhất:

- Giữ shard/fork metadata để truy nguồn.
- Không deduplicate chỉ dựa trên display name.
- Phân biệt một test chạy hai lần do retry với hai invocations hợp lệ.
- Ghi rõ report aggregate là union của shards hay chỉ là lần thử cuối.

### Tổng hợp phải bảo toàn failure

Nếu một shard fail và ba shard pass, aggregate report phải giữ failure đó. Không merge theo kiểu “last writer wins” hoặc chọn report xanh nhất. Nếu shard bị mất report, biểu diễn shard incomplete/unknown thay vì tính nó như pass.

## 19. Test timing và flaky-test reporting

Thời gian test hữu ích để phát hiện regression và test chậm, nhưng không nên nhầm một lần chạy lâu với một lỗi logic.

### Những số liệu nên theo dõi

| Metric | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Suite duration | Tổng thời gian job/task | Theo dõi CI throughput |
| Test duration | Thời gian từng invocation | Tìm tests chậm bất thường |
| Queue/wait duration | Chờ executor, DB pool hoặc broker | Tách wait time khỏi execution |
| Container startup duration | Thời gian dependency sẵn sàng | Phân biệt Docker startup với test logic |
| Retry count | Số lần rerun do failure | Phát hiện flaky candidates |
| Failure rate | Tỷ lệ fail theo lịch sử | Ưu tiên điều tra |
| Missing report rate | Số jobs không tạo XML | Phát hiện process/infra crash |

### Flaky test không đồng nghĩa test có thể bỏ qua

Một test pass sau retry vẫn cần được ghi nhận là **flaky/retried**, không biến thành một pass sạch không dấu vết. Rerun có thể giúp xác định failure không ổn định, nhưng cũng có thể che:

- Race condition.
- Shared fixture contamination.
- Dependency startup/readiness race.
- Clock/timing assumptions.
- Resource leak tích lũy.
- Data race chỉ xuất hiện dưới parallel load.

### Quy trình retry có kiểm soát

1. Lưu kết quả lần chạy đầu và failure details.
2. Nếu policy cho phép, rerun đúng test/shard trong một lần retry giới hạn.
3. Gắn kết quả retry với cùng run ID và attempt number.
4. Nếu retry pass, đánh dấu flaky candidate và mở hướng điều tra.
5. Nếu retry fail, giữ failure thứ hai cùng artifacts.
6. Không rerun vô hạn cho đến khi pipeline xanh.

Một pipeline có thể cho phép merge theo policy khi flaky test đã được quarantined/issue tracking rõ, nhưng không được xóa bằng chứng failure ban đầu.

### Phân tích thời gian

So sánh test duration giữa các builds cùng runner class/JDK/dependency image. Đừng so một runner cold start với runner warm cache rồi kết luận test regression. Lưu p50/p95 qua nhiều runs thay vì chỉ dùng một sample.

### Không dùng timing tuyệt đối làm correctness oracle

Một integration test thường nên assert timeout/deadline theo contract và điều kiện state, không assert “phải hoàn thành dưới 100 ms” trên CI runner chia sẻ. Performance budgets cần benchmark/load test trong môi trường được kiểm soát.

## 20. Bảo vệ secrets và dữ liệu cá nhân trong artifacts

JUnit XML, stack traces, application logs và container logs có thể chứa dữ liệu nhạy cảm:

- JDBC URL/user/password hoặc Redis/Kafka credentials.
- Authorization header, bearer token, cookies, session IDs.
- Request/response payload có email, tên, điểm số hoặc dữ liệu học viên.
- SQL bind values, exception messages có thông tin người dùng.
- Environment variables, Docker inspect output hoặc command line có secrets.

**Artifact được lưu lâu và có thể được nhiều người tải xuống.** Xem nó như dữ liệu cần kiểm soát truy cập, không phải file tạm vô hại.

### Quy tắc redaction

1. Không log credentials/tokens ngay từ đầu nếu không cần.
2. Mask header như `Authorization`, `Cookie`, `Set-Cookie` trước khi ghi request/response.
3. Dùng synthetic data trong integration tests; không sao chép dữ liệu học viên production vào CI.
4. Mask email/phone/IDs nếu chúng có thể nhận diện người thật.
5. Lọc JDBC URLs, env vars và Docker inspect output.
6. Giữ stack trace hữu ích nhưng kiểm tra exception messages và SQL parameters.
7. Quét artifact bằng secret scanner nếu pipeline có công cụ phù hợp.

### Ví dụ log request đã lọc

```text
POST /api/enrollments
Authorization: [REDACTED]
Cookie: [REDACTED]
X-Correlation-Id: it-7f3d
Content-Type: application/json

{"userId":"test-user-42","courseId":"test-course-9"}
```

Payload trên dùng synthetic IDs. Nếu test dùng payload có dữ liệu nhạy cảm, không ghi body hoặc chuyển thành summary chỉ chứa field cần chẩn đoán.

### Không coi CI masking là đủ

CI có thể mask secret values trong console, nhưng không nhất thiết nhận diện secrets đã encode, split hoặc serialize vào XML/HTML/container logs. Redaction phải xảy ra **trước khi artifact được ghi/upload**; access controls và retention là lớp bảo vệ bổ sung.

### Không upload heap dump mặc định

Heap dump có thể chứa credentials, tokens, request bodies và object graph nhạy cảm. Chỉ thu khi có nhu cầu chẩn đoán cụ thể, hạn chế quyền truy cập, mã hóa nếu nền tảng hỗ trợ và đặt retention ngắn. Không đưa heap dump vào artifact chung của mọi PR.

## 21. Artifact retention, dung lượng và quyền truy cập

Giữ artifacts mãi mãi làm tăng chi phí, bề mặt rò rỉ dữ liệu và khó tìm thông tin quan trọng. Xóa quá sớm lại làm mất bằng chứng của flaky failures.

### Retention theo loại

| Artifact | Retention gợi ý | Lý do |
| --- | --- | --- |
| JUnit XML | Theo policy CI, đủ dài để tra cứu regression | Nhỏ, cần lịch sử test |
| HTML report | Cùng thời hạn với XML hoặc ngắn hơn | Dễ tái tạo từ XML/build |
| Application logs | Ngắn/trung bình theo mức độ nhạy cảm và chi phí | Có thể lớn |
| Container logs | Giữ cho failed/retried runs; success logs có thể ngắn hơn | Hữu ích khi dependency lỗi |
| Thread dumps | Chỉ khi failure/timeout cần điều tra | Có thể chứa sensitive state |
| DB snapshots/dumps | Ngắn nhất, access hạn chế | Có thể chứa nhiều dữ liệu |
| Heap dumps | Chỉ khi được phê duyệt cho điều tra | Rất lớn và nhạy cảm |

Các số ngày cụ thể phụ thuộc tổ chức, compliance, chi phí và CI platform; không có một thời hạn chung cho mọi hệ thống.

### Giới hạn kích thước

- Giới hạn số MB log cho mỗi test/run.
- Thu container log trong khoảng thời gian gần failure thay vì toàn bộ lịch sử.
- Lưu stack trace/report chuẩn; không lặp lại cùng stack trace ở nhiều files.
- Chỉ bật DEBUG/TRACE trong một suite/test được chọn.
- Nén text/JSON/HTML khi nền tảng artifact hỗ trợ.
- Tạo summary file để developer biết diagnostics nào bị truncate.

### Artifact access

Giới hạn tải artifacts cho nhóm có quyền xem source/test data. Pull request từ forks không đáng tin không nên được cấp secrets chỉ để upload logs. Không chạy script được nhúng trong artifact hoặc test payload chưa tin cậy trong privileged CI job.

### Manifest phải nói rõ dữ liệu thiếu

Nếu giới hạn size khiến container logs bị cắt, manifest nên ghi:

```json
{
  "path": "containers/postgres.log",
  "captured": true,
  "truncated": true,
  "maxBytes": 1048576
}
```

Thiếu diagnostics do permission/disk failure cũng phải ghi rõ; đừng tạo file rỗng giả làm bằng chứng đã capture.

## 22. Chẩn đoán theo loại failure

### Assertion failure

Dấu hiệu: XML có `<failure>` và assertion message. Điều tra expected/actual, fixture, SQL/broker oracle và contract. HTML report giúp nhảy đến stack trace; logs/diagnostics cung cấp state tại thời điểm đó.

### Test error/exception

Dấu hiệu: XML có `<error>` hoặc provider ánh xạ exception khác. Điều tra exception chain, Spring context startup, dependency client, setup/teardown và suppressed exceptions.

### Skipped/aborted

Dấu hiệu: `<skipped>` hoặc test engine ghi assumption/abort. Kiểm tra condition/tags/profile/platform assumption; xác minh test quan trọng không bị skip vô tình trong CI.

### Infrastructure failure

Dấu hiệu:

- Không có XML hoặc report không hoàn chỉnh.
- Container không start/health check timeout.
- Docker daemon/resource limits lỗi.
- Runner OOM/disk full/killed process.
- Artifact upload hoặc test publisher thất bại.

Điều tra CI job logs, runner metadata, container startup logs và exit code. Không sửa assertion/test logic nếu test chưa hề được chạy.

### Test timeout

Tìm bước cuối cùng có progress marker/correlation ID:

```text
08:14:17.100 test started
08:14:17.220 request accepted
08:14:17.310 transaction began
08:14:17.350 outbox row committed
08:14:17.410 Kafka send acknowledged
08:14:17.520 consumer assigned partition 1
08:14:22.520 projection wait timed out
```

Timeline này giúp khoanh vùng giữa producer, broker và consumer. Nếu không có progress markers, thêm event log ở các boundary quan trọng thay vì bật TRACE toàn hệ thống.

### Report không có file

Không kết luận “suite không có failure”. Kiểm tra:

1. Test task có thực sự được gọi không?
2. Test discovery có tìm được classes không?
3. JVM có crash/kill trước khi flush không?
4. Output directory có đổi theo task/module không?
5. Workspace có clean nhầm trước bước upload không?
6. Artifact glob có đúng path/case không?
7. Publisher chạy sau test hay trước test?

## 23. Quy trình triage một failure trong CI

```mermaid
flowchart TD
    A["CI job failed"] --> B{"JUnit XML exists?"}
    B -->|No| C["Inspect build/runner/container startup logs"]
    B -->|Yes| D["Read suite + testcase failure/error/skip"]
    D --> E["Open HTML report and stack trace"]
    E --> F["Find testRunId / correlationId in logs"]
    F --> G["Read diagnostics: DB, pool, broker, containers"]
    G --> H{"Infrastructure, product, or test isolation?"}
    H -->|Infrastructure| I["Fix runner/dependency readiness; retain evidence"]
    H -->|Product| J["Reproduce with exact test and committed state"]
    H -->|Test isolation/flaky| K["Inspect shared fixtures, timing, parallelism"]
    I --> L["Run targeted verification"]
    J --> L
    K --> L
    L --> M["Keep original and retry reports linked"]
```

### Trình tự đọc artifacts

1. Mở job summary và exit code để biết stage nào fail.
2. Xem test publisher summary: failed/error/skipped và missing suites.
3. Mở XML gốc để xác định testcase, failure message, stack trace và thời lượng.
4. Mở HTML report để xem class/suite context và test execution.
5. Tìm test ID/correlation ID trong logs.
6. Xem diagnostics liên quan đúng dependency, không đọc toàn bộ bundle vô mục đích.
7. So sánh với build xanh gần nhất, runner/JDK/container image và shard.
8. Nếu retry, liên kết attempt mới với failure đầu tiên.

### Không sửa lỗi dựa vào một artifact đơn lẻ

Ví dụ Hikari `active=max` ở snapshot có thể là triệu chứng chứ không phải root cause. Cần timeline cho biết connection bị giữ bởi transaction nào, có row lock hay remote call hay không. Một Kafka lag snapshot bằng 0 không chứng minh event đã được xử lý nếu group vừa rời hoặc offset metadata đã thay đổi.

## 24. Build logs và test diagnostics cần có correlation chung

Một convention hữu ích:

```text
CI_RUN_ID       = ci-94821
CI_JOB_ID       = integration-2
CI_SHARD        = 2-of-4
TEST_RUN_ID     = ci-94821-integration-2
TEST_UNIQUE_ID  = [engine unique id, stored in report/log]
CORRELATION_ID  = it-7f3d
EVENT_ID        = event-3a91
```

Các IDs này có vai trò khác nhau:

- `CI_RUN_ID`: build/pipeline tổng.
- `CI_JOB_ID`: job hoặc task cụ thể.
- `CI_SHARD`: phần suite được chia.
- `TEST_RUN_ID`: lần chạy test cụ thể.
- `TEST_UNIQUE_ID`: invocation trong JUnit.
- `CORRELATION_ID`: nối request/service logs.
- `EVENT_ID`: nối producer/outbox/broker/consumer side effects.

Không dùng một ID cho tất cả nếu nó làm mất khả năng phân biệt invocation. Không dùng correlation IDs làm metric labels nếu cardinality không giới hạn.

### File manifest và report properties

Nếu build plugin cho phép thêm report properties, thêm metadata ổn định như build ID, Java version, module, shard. Một manifest riêng cũng phù hợp. Dù dùng cách nào, tránh lưu secret environment. Giữ nguyên JUnit XML gốc và không tự sửa XML sau khi plugin tạo để nhét metadata nếu việc đó làm hỏng schema/CI parser.

## 25. HTML report: cách đọc cho con người

HTML report giúp người điều tra nhìn toàn suite và đi từ summary tới testcase cụ thể. Gradle Test task thường tạo report HTML mặc định. Với Maven, có thể dùng Surefire/Failsafe report plugin hoặc một CI test publisher để tạo giao diện tương ứng; cấu hình plugin và lifecycle riêng cho dự án.

### Một HTML report tốt nên cho thấy

- Tổng tests, failures, errors, skipped/aborted.
- Package/class/test method hoặc invocation cụ thể.
- Thời gian từng test và tổng thời gian suite.
- Failure message và stack trace.
- Output liên quan nếu runner hỗ trợ.
- Links về module/task/source context khi CI tích hợp.

### HTML không thay thế XML

HTML phù hợp để xem và điều hướng, XML phù hợp cho máy parse và CI aggregation. Nếu chỉ upload HTML, CI có thể không cập nhật test summary. Nếu chỉ giữ XML, developer vẫn có thể đọc nhưng trải nghiệm điều tra suite lớn sẽ kém hơn.

### Maven HTML report

Maven Surefire Report Plugin có thể dựng HTML từ XML report đã được tạo trước đó. Ví dụ một project có thể chạy goal report-only sau tests hoặc tích hợp với site lifecycle. Đảm bảo report plugin đọc đúng cả Surefire và Failsafe directories; không nhầm một HTML report chỉ có unit tests là toàn bộ integration test suite.

### Gradle HTML report

Với Gradle, mỗi `Test` task thường có HTML report riêng. Một task `test` và một task `integrationTest` có thể sinh hai report ở hai thư mục. Upload cả hai và đặt artifact name/summary thể hiện task nào.

## 26. Kiểm tra tính đầy đủ của reports

Một pipeline cần biết report có được tạo và phản ánh đúng suite hay không. Chỉ cấu hình glob upload là chưa đủ.

### Kiểm tra tối thiểu

1. Có XML files sau khi task test chạy?
2. XML có parse được và chứa suite/testcase?
3. Số test thực thi có nằm trong khoảng kỳ vọng của suite/tag/module?
4. Có suite nào biến mất khỏi report so với build trước?
5. Có report cũ do workspace/cache được upload nhầm?
6. Publisher có hiển thị đúng failure/skip/error counts?
7. HTML report có đúng task/module?
8. Nếu shard fail trước khi tạo XML, CI có ghi rõ report missing?

### Không ép một con số test cố định thiếu ngữ cảnh

Số tests có thể thay đổi khi parameterized inputs hoặc test tags đổi. Nếu cần guard chống test discovery rỗng, kiểm tra **ngưỡng tối thiểu theo suite/module/tag** và review khi số lượng đổi có chủ đích. Không hardcode tổng count toàn repository rồi làm mọi PR fail khi thêm/xóa một test hợp lệ.

### Empty report vs missing report

Một file XML hợp lệ với zero test cases có thể cho thấy test discovery không tìm thấy tests. Không có XML có thể do task không chạy, process crash, report path sai hoặc publisher chạy quá sớm. Phân biệt các trường hợp này trong CI summary.

### Không parse XML bằng regex

XML có nested elements, escaping, CDATA, multiple suites và format khác nhau giữa providers. Dùng XML parser/report publisher phù hợp, xử lý file không hợp lệ và không thực thi external entities. Nếu tự viết aggregator, tắt XXE/external entity resolution và test với XML lớn/không hoàn chỉnh.

## 27. Logs khi test process crash hoặc timeout

Khi test process crash, `@AfterEach`, `TestWatcher` hoặc shutdown hooks có thể không chạy. Nếu diagnostics chỉ được thu ở cuối test, evidence quan trọng sẽ mất.

### Ghi progress markers tại boundary

Trong test flow phức tạp, ghi event ngắn:

```text
test.started
container.postgres.ready
spring.context.ready
fixture.committed
http.request.sent
outbox.row.visible
kafka.publish.acknowledged
consumer.partition.assigned
projection.committed
test.completed
```

Các marker này có thể là structured logs, span events hoặc test-specific diagnostics. Không log mọi SQL/request body; mỗi marker nên có run/test/correlation ID và timestamp.

### Thread dump cho timeout

Thread dump hữu ích khi:

- JUnit thread chờ Future/latch.
- Executor threads đều bị block.
- Hikari connection acquisition chờ lâu.
- Spring context startup deadlock.
- Reactor event loop bị block.

Chụp thread dump một cách giới hạn và bảo vệ file vì stack frames/local state có thể tiết lộ thông tin. Có thể lấy nhiều snapshots cách nhau một khoảng ngắn để phân biệt thread đang tiến triển hay đứng yên; không dùng sleep làm logic test, đây là công cụ diagnostics ngoài assertion.

### Runner/OS diagnostics

Nếu process bị OOMKilled hoặc runner hết disk, test XML có thể chưa flush. Thu:

- Exit code/signal và CI cancellation reason nếu có.
- Memory/disk usage summary.
- Docker daemon/container exit state.
- JVM crash file/hs_err nếu có.
- Build daemon/test worker logs.

Không mặc định upload toàn bộ filesystem hoặc host logs; chỉ lấy phần cần thiết và được phép.

## 28. Phân biệt test logs, application logs và dependency logs

| Nguồn | Ví dụ | Chủ sở hữu | Thu thập |
| --- | --- | --- | --- |
| JUnit/build logs | Test started, assertion failed | Test runner/build tool | XML, HTML, console, worker logs |
| Application logs | Controller/service/consumer | Spring Boot application | Logback/Log4j2 output |
| Database logs | SQL errors, startup, locks | PostgreSQL container | Container logs + selected SQL diagnostics |
| Broker logs | Kafka/Rabbit protocol, startup | Broker container | Container logs/admin metadata |
| Mock server logs | WireMock request matching | Test fixture | Request journal/stub IDs |
| CI runner logs | Job lifecycle, cancellation | CI platform | Job logs/runner metadata |

Khi một lỗi xảy ra, một nguồn logs có thể im lặng trong khi nguồn khác đã có bằng chứng. Ví dụ app log cho thấy producer đã gọi send; Kafka broker metadata mới cho thấy record được append vào partition nào; consumer DB state mới chứng minh business side effect đã commit.

### Timestamp đồng bộ

Ưu tiên UTC ISO-8601 có milliseconds/microseconds phù hợp. Nếu containers và runner dùng clock khác nhau, ghi timestamp từ cùng host/clock khi có thể hoặc dựa vào sequence/correlation metadata. Đừng suy causal order từ wall-clock timestamps giữa các máy khi clock skew có thể xảy ra.

## 29. CI summary: biến artifacts thành hành động rõ ràng

Một CI job tốt không chỉ đính kèm hàng chục files. Nó hiển thị summary ngắn đủ để developer biết nên mở file nào.

### Một summary minh họa

```text
Integration test results
-----------------------
Run:       ci-94821 / attempt 2
Commit:    a1b2c3d
Shard:     2 of 4
Task:      Maven Failsafe

Tests:     418
Passed:    414
Failed:      2
Errors:      1
Skipped:     1
Duration:  06m 12s

Failed:
  EnrollmentApiIT.rejectsDuplicateEnrollment
  KafkaProjectionIT.appliesEventAfterCommit

Error:
  SpringContextIT.startsPostgresBackedContext

Artifacts:
  junit/       XML source reports
  html/        human-readable report
  logs/        test + application logs
  diagnostics/ postgres, hikari, kafka, containers
```

Các con số phải được tính từ report của đúng run/shards, không lấy từ một log line tự viết có thể thiếu khi process crash. Nếu publisher không hỗ trợ error/skip categories riêng, ghi mapping của provider và không cộng nhầm.

### Summary nên phân loại failure

Nhóm theo nguyên nhân sơ bộ khi evidence đủ:

- Assertion failure.
- Test exception/error.
- Test discovery/skip.
- Spring context/dependency startup.
- Container/runner/infrastructure.
- Report/artifact publishing.

Không tự động phân loại mọi `TimeoutException` là infrastructure failure; timeout có thể do deadlock, resource starvation hoặc business code không đáp ứng deadline.

### Links tới đúng artifacts

Từ mỗi failed test, CI summary nên dẫn đến XML/HTML testcase và log bundle có cùng run/test IDs. Nếu logs nằm ở artifact khác, thêm manifest/link index để không bắt developer tìm thủ công giữa nhiều file zip.

## 30. Mẫu file index cho diagnostics

Một index file nhỏ có thể liệt kê artifacts và trạng thái capture:

```json
{
  "runId": "ci-94821",
  "attempt": 2,
  "shard": "2-of-4",
  "testUniqueId": "[engine:junit-jupiter]/[class:...]/[method:...]",
  "result": "failed",
  "artifacts": [
    {
      "path": "junit/TEST-EnrollmentApiIT.xml",
      "kind": "junit-xml",
      "captured": true
    },
    {
      "path": "html/index.html",
      "kind": "html-report",
      "captured": true
    },
    {
      "path": "diagnostics/postgres/pg-stat-activity.txt",
      "kind": "database-snapshot",
      "captured": false,
      "reason": "container-stopped-before-capture"
    }
  ]
}
```

Index giúp nhận biết file nào có/thiếu và lý do. Nó không thay thế file report; nó chỉ là bản đồ artifact. Không chứa absolute host paths, credentials hoặc raw environment values.

### Path phải tương đối với artifact root

Relative paths giúp artifact di chuyển được giữa runner và CI storage. Tránh lưu đường dẫn local kiểu `D:\agent\_work\...` hoặc `/home/runner/...` như một link duy nhất; giữ metadata runner path riêng nếu cần điều tra filesystem.

## 31. Kiểm thử chính hệ thống báo cáo

Report pipeline cũng là một phần của hệ thống kiểm thử và cần được kiểm chứng. Nếu XML glob sai, test có thể fail nhưng CI summary vẫn xanh hoặc trống.

### Các kiểm tra smoke hữu ích

1. Chạy một test pass và xác nhận XML/HTML được tạo.
2. Chạy một test cố ý fail trong job thử nghiệm riêng và xác nhận publisher hiển thị failure.
3. Chạy một test skip/aborted và xác nhận trạng thái không bị tính là pass.
4. Mô phỏng task không tìm thấy tests và xác nhận CI cảnh báo discovery/report empty.
5. Mô phỏng test process exit non-zero và xác nhận artifact upload vẫn chạy.
6. Kiểm tra multi-module paths và Gradle task folders.
7. Kiểm tra hai shards tạo cùng suite filename không ghi đè.
8. Quét artifact sample để xác nhận secrets đã được mask.
9. Kiểm tra report hiện tại không chứa XML cũ từ workspace reuse.
10. Xác minh retention/access permissions của artifact.

Không đặt test cố ý fail trong pipeline PR bình thường. Có thể chạy report-publisher smoke tests ở workflow riêng hoặc dùng fixture pipeline không ảnh hưởng trạng thái build chính.

### Contract của report pipeline

Một contract ngắn có thể là:

```text
If test task ran:
  at least one current-run JUnit XML report exists
  report is parseable
  publisher receives all module/shard reports
  HTML is archived

If test task failed:
  result report and available diagnostics are still uploaded
  original non-zero exit status remains visible

If task did not run:
  pipeline explains why no report is expected
```

Contract cần phân biệt task không chạy có chủ đích với task bị bỏ sót do cấu hình.

## 32. Bài thực hành: báo cáo cho Enrollment API và Kafka projection

### Bối cảnh

Một module Spring Boot có:

- Maven Surefire cho unit tests.
- Maven Failsafe cho integration tests.
- PostgreSQL Testcontainer và Kafka Testcontainer.
- Spring Boot application logs.
- JUnit 5 parallel execution.
- CI chia integration suite thành bốn shards.

Một test fail không ổn định ở bước chờ projection row; đôi khi PostgreSQL container dừng trước khi log được copy.

### Nhiệm vụ

1. Chạy `mvn -B clean verify` và xác định cả Surefire/Failsafe output paths.
2. Cấu hình CI publish cả XML directories và upload HTML/text/diagnostics khi failure.
3. Tạo run ID, shard ID và test correlation ID.
4. Gắn correlation ID vào HTTP request và event headers.
5. Thu Hikari active/idle/total/waiting khi projection timeout.
6. Thu PostgreSQL `pg_stat_activity`/`pg_locks` đã lọc và container logs trước khi stop.
7. Thu Kafka topic/partition/offset/group assignment và broker logs cần thiết.
8. Tạo diagnostics manifest liệt kê file capture thành công/thất bại.
9. Giữ report riêng theo shard để tránh ghi đè cùng XML filename.
10. Bật artifact upload `always` theo cú pháp CI tương ứng.
11. Chạy một lần report-publisher smoke test để xác minh CI tab test results.
12. Kiểm tra artifact không chứa tokens, credentials hoặc dữ liệu người học thật.
13. Chạy retry có giới hạn và lưu attempt đầu cùng attempt sau.
14. Viết CI summary phân biệt test failure với infrastructure/report failure.

### Given–When–Then

| Test/Job | Given | When | Then |
| --- | --- | --- | --- |
| `publishesJUnitXmlForIntegrationTests` | Failsafe chạy integration suite | Build kết thúc | XML xuất hiện đúng report directory |
| `uploadsArtifactsAfterTestFailure` | Một test thất bại | Job đi đến post/always step | XML/HTML/logs khả dụng nếu runner còn sống |
| `keepsShardReportsSeparate` | Hai shards có cùng test class | Cả hai upload XML | Không file nào bị ghi đè |
| `capturesDatabaseDiagnostics` | Projection wait timeout | Diagnostic hook chạy trước container stop | Hikari/DB snapshot và container log được index |
| `linksLogsByCorrelationId` | HTTP request phát event | Consumer xử lý | Có thể tìm cùng correlation/event ID qua các nguồn logs |
| `doesNotPublishSecrets` | Logs có authorization header test | Redaction chạy | Artifact chứa placeholder, không chứa token |
| `reportsMissingXmlAsIncomplete` | Test process crash trước report flush | CI publish stage chạy | Job ghi rõ report thiếu, không báo 0 failures |
| `preservesFirstFailureOnRetry` | Attempt 1 fail, attempt 2 pass | Retry policy chạy | Flaky candidate vẫn giữ failure đầu |

### Kịch bản lỗi cố ý

Trong một branch thử nghiệm riêng, lần lượt:

- Đổi report glob sai folder.
- Chạy chỉ `integration-test` nhưng bỏ `verify`.
- Tắt test discovery bằng filter sai.
- Cho một test ném assertion failure.
- Cho một test throw exception ở setup.
- Làm PostgreSQL container không start.
- Giới hạn artifact path để một diagnostics file bị thiếu.
- Cho hai shards ghi cùng tên file ở một thư mục merge.
- Ghi một token giả vào request header rồi xác nhận redaction.

Mỗi scenario cần cho kết quả báo cáo phân biệt được. Khôi phục test/config sau khi hoàn tất thực hành.

## 33. Câu hỏi tự đánh giá

1. JUnit XML, HTML report, application logs và diagnostic bundle khác nhau thế nào?
2. Vì sao JUnit XML được gọi là một họ định dạng thay vì một schema thống nhất?
3. Các trường `tests`, `failures`, `errors`, `skipped` và `time` biểu thị điều gì?
4. Vì sao không có XML không đồng nghĩa với zero test failures?
5. Surefire và Failsafe có vai trò khác nhau ra sao trong Maven lifecycle?
6. Vì sao CI nên gọi `mvn verify` khi dùng Failsafe?
7. Report paths mặc định của Gradle Test thường nằm ở đâu?
8. Vì sao upload artifact không tự động tương đương publish test results?
9. `if: always()`/`when: always` giúp gì và không thể bảo đảm điều gì?
10. Vì sao mỗi shard/fork cần namespace artifact riêng?
11. Làm thế nào tránh upload stale XML từ workspace reuse?
12. Những metadata nào giúp nối report với đúng commit, task và runner?
13. Correlation ID nối những boundary nào trong một integration workflow?
14. Vì sao MDC không tự động luôn truyền qua async executor?
15. Những Hikari metrics nào hữu ích khi repository timeout?
16. `pg_stat_activity` và `pg_locks` giúp phân biệt failure nào?
17. Vì sao container logs phải được thu trước khi Testcontainer stop?
18. Kafka diagnostics cần partition, offset, group assignment và lag để trả lời điều gì?
19. RabbitMQ ready messages khác unacknowledged messages ra sao?
20. Vì sao `TestWatcher` không thay thế JUnit XML publisher?
21. Khi nào cần thu thread dump?
22. Vì sao diagnostic collector failure không được che failure gốc?
23. Vì sao không nên serialize toàn bộ Throwable hoặc environment variables?
24. Những thông tin nào có thể làm lộ secrets trong artifacts?
25. Vì sao CI log masking không đủ để bảo vệ XML/container logs?
26. Vì sao heap dumps cần quyền truy cập và retention chặt hơn?
27. Artifact retention cần cân bằng các yếu tố nào?
28. Làm thế nào phân biệt assertion failure, test error, skipped test và infrastructure failure?
29. Một retry pass có làm failure đầu tiên biến mất không?
30. Làm sao bảo đảm XML report được tạo và parse được?
31. Vì sao không nên parse XML bằng regex?
32. Làm thế nào tránh deduplicate nhầm parameterized tests hoặc retries khi merge shards?
33. Vì sao HTML report không thay thế XML?
34. Khi nào nên ghi progress markers và lấy diagnostics định kỳ?
35. Một CI summary tốt cần hiển thị thông tin nào để developer bắt đầu điều tra?

## 34. Checklist review CI reports và diagnostics

- [ ] Mọi test task cần report đều tạo JUnit XML.
- [ ] XML được parse bởi test publisher tương ứng của CI.
- [ ] XML gốc được giữ trong artifacts theo policy.
- [ ] HTML report được tạo/lưu cho các suites cần điều tra.
- [ ] Surefire và Failsafe directories đều được thu nếu Maven chạy cả unit và integration tests.
- [ ] Gradle task riêng có report path tương ứng, không chỉ thu `test`.
- [ ] CI publish test results và upload artifacts ở hai bước rõ ràng.
- [ ] Publish/upload chạy sau test và có điều kiện chạy khi test fail.
- [ ] Pipeline phân biệt missing report, empty report và report parse failure.
- [ ] Exit code/stage failure không bị ghi đè thành success sau upload.
- [ ] Artifact paths bao phủ multi-module output mà không gom stale reports.
- [ ] Shard/fork/module/task có namespace hoặc metadata để truy nguồn.
- [ ] Không merge XML bằng thao tác copy phẳng có thể ghi đè filenames.
- [ ] Aggregate report giữ nguyên mọi failures/errors/skips từ shards.
- [ ] Parameterized/repeated/retried invocations không bị deduplicate nhầm.
- [ ] Manifest liên kết run ID, commit, module, task, shard, fork và environment versions.
- [ ] Logs có timestamp, level, test/run ID và correlation/event ID cần thiết.
- [ ] Async MDC/context được propagate và cleanup đúng nếu dùng.
- [ ] Test logs, application logs, database/broker logs được phân biệt.
- [ ] Hikari active/idle/total/waiting được thu khi pool starvation liên quan.
- [ ] PostgreSQL sessions/locks được thu có chọn lọc và đúng permissions.
- [ ] Kafka topic/partition/offset/group assignment/lag có thể quan sát khi consumer failure.
- [ ] RabbitMQ ready/unacked/consumer/prefetch state được phân biệt.
- [ ] Testcontainers logs được capture trước khi container bị stop.
- [ ] Diagnostics collector không làm mất failure gốc nếu capture thất bại.
- [ ] TestWatcher/extension lifecycle phù hợp với Testcontainers/Spring teardown.
- [ ] Diagnostic filenames duy nhất giữa test invocations/forks.
- [ ] Thread dumps chỉ thu khi có nhu cầu và được bảo vệ.
- [ ] Secrets, tokens, cookies, JDBC URLs và PII được redaction trước upload.
- [ ] Không upload heap dump/full DB dump mặc định.
- [ ] Artifact retention, size limits và access permissions được định nghĩa.
- [ ] File manifest ghi rõ diagnostics capture thiếu/truncated.
- [ ] Retry có giới hạn và giữ kết quả lần chạy đầu.
- [ ] Flaky tests được ghi nhận để điều tra, không âm thầm biến thành pass sạch.
- [ ] CI summary phân loại test failure, infrastructure failure và report failure.
- [ ] Có smoke test xác minh report publisher/artifact paths.
- [ ] XML parsing dùng parser an toàn, không dùng regex/XXE-enabled parser.
- [ ] Không phụ thuộc thời gian tuyệt đối của runner chia sẻ làm correctness oracle.

## 35. Tổng kết

**Báo cáo CI có giá trị khi nó biến một lần chạy test thành bằng chứng có thể truy vết và tái lập.** JUnit XML giúp máy và CI publisher hiểu pass/fail/error/skip; HTML giúp con người điều hướng suite và stack traces; logs kể diễn biến qua API/service/database/broker; diagnostic bundles cho thấy trạng thái runtime, connection pools, container và runner.

Trong Maven, cần thu cả Surefire và Failsafe reports và chạy đúng lifecycle `verify`. Trong Gradle, mỗi `Test` task có thể tạo XML/HTML ở thư mục riêng. CI phải publish test results và upload artifacts kể cả khi test fail; mỗi shard/fork cần namespace riêng để tránh ghi đè. Với Testcontainers, thu logs và dependency metadata trước khi resource bị stop. Dùng run/test/correlation/event IDs để liên kết report, logs và side effects.

Artifacts cũng là dữ liệu cần bảo vệ. Redact credentials, tokens và PII trước khi ghi/upload; giới hạn dung lượng, retention và quyền truy cập; ghi rõ diagnostics nào thiếu hoặc bị cắt. Khi failure xảy ra, phân biệt test assertion, exception, skipped test, infrastructure crash và lỗi report publishing. Retry có thể giúp nhận diện flaky behavior nhưng không được xóa bằng chứng của lần fail đầu.

Một pipeline tốt không chỉ trả lời **“test có pass không?”** mà còn trả lời **“test nào đã chạy, fail ở đâu, dependency ở trạng thái nào, bằng chứng nào còn lại và ai có thể truy cập chúng?”**. Khi những câu hỏi đó có câu trả lời rõ, đội ngũ có thể điều tra nhanh hơn, giảm flaky tests và cải thiện độ tin cậy của integration suite trong CI.
