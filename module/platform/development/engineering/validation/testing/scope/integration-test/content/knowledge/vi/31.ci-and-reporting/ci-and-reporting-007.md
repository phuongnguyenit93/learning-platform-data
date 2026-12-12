# Phân biệt lỗi hạ tầng với lỗi test trong trạng thái pipeline

> **Chương:** CI và báo cáo  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lỗi hạ tầng**, **lỗi test harness**, **lỗi sản phẩm**, **lỗi dữ liệu/fixture**, **lỗi contract dependency** và **lỗi do môi trường thực thi** trong một pipeline integration test.
2. Xác định pipeline đang thất bại ở lifecycle nào: checkout/build, provision runtime, start container, readiness, migration, Spring context, test execution, teardown hay report publishing.
3. Dùng bằng chứng có nguồn và thời điểm: exit code, exception chain, container logs/health, DB readiness, Spring context diagnostics, JUnit XML, HTTP status, SQLSTATE, Kafka state và CI runner metrics.
4. Tránh phân loại một timeout chung thành “infra” hoặc “product bug” khi chưa xác định boundary mà timeout xảy ra.
5. Thiết kế preflight/readiness checks có deadline và message cụ thể cho Docker, PostgreSQL, Kafka, Redis, HTTP providers và Testcontainers.
6. Phân biệt test fail do assertion không đạt với test không chạy được do provisioning, compilation, discovery, process crash hoặc report collection.
7. Dùng retry có kiểm soát để điều tra tính tạm thời, không biến retry thành cách che lỗi deterministic hoặc làm pipeline xanh giả.
8. Thu thập artifacts đúng thời điểm: JUnit XML, test stdout/stderr, container logs, migration logs, request IDs, thread dumps và resource metrics khi có ích.
9. Viết CI report tách test result, environment status, evidence status và triage confidence; nêu rõ điều gì đã kiểm, chưa kiểm và chưa thể kết luận.
10. Tổ chức pipeline phân tầng để integration test ổn định, có thể chẩn đoán và không tiêu tốn tài nguyên quá mức.

## 1. Vì sao “pipeline đỏ” chưa phải một chẩn đoán?

Một pipeline chạy integration tests có nhiều thành phần:

```text
CI scheduler / runner
  -> checkout source
  -> install JDK / build tools
  -> compile / test discovery
  -> Docker daemon / Testcontainers
  -> PostgreSQL, Kafka, Redis containers
  -> wait for readiness
  -> apply Flyway/Liquibase migrations
  -> start Spring ApplicationContext
  -> execute JUnit tests
  -> stop workers / containers
  -> collect JUnit XML and logs
  -> publish report
```

Pipeline đỏ chỉ cho biết **một bước hoặc một điều kiện tổng hợp không đạt**. Nó chưa nói nguyên nhân thuộc application code, test code, dependency, Docker, CI runner hay report publisher.

Ví dụ cùng một dòng cuối:

```text
Execution failed for task ':integrationTest'.
There were failing tests.
```

có thể xuất hiện vì:

- Một assertion mong `201 Created` nhưng thực tế nhận `500` do code mapping lỗi.
- PostgreSQL container không start vì Docker daemon không hoạt động.
- Image registry trả `429 Too Many Requests` trong lúc pull.
- Spring context không tạo được DataSource do URL sai.
- Migration tham chiếu cột chưa tồn tại.
- Test fixture chưa commit nên HTTP server không nhìn thấy.
- Kafka consumer group chưa được assign partition trước khi event được publish.
- JVM bị OOM-kill trước khi JUnit ghi XML.
- Test pass nhưng CI không tìm thấy file report, khiến bước publish thất bại.

Các trường hợp này có hành động sửa khác nhau. **Không nên gán nhãn nguyên nhân chỉ từ task name hoặc dòng cuối của log.**

## 2. Taxonomy: sáu nhóm nguyên nhân thường gặp

### 2.1. Lỗi hạ tầng (infrastructure failure)

Tài nguyên nền không sẵn sàng hoặc không cung cấp được dịch vụ theo cấu hình đã định:

- CI runner mất kết nối, hết disk, thiếu memory hoặc bị terminate.
- Docker daemon không chạy/không truy cập được.
- Registry không kéo được image do outage, quota, DNS hoặc authentication.
- Port allocation thất bại.
- Network/DNS giữa runner và container bị gián đoạn.
- PostgreSQL/Kafka/Redis container không khởi động hoặc bị OOM-kill.
- Shared service bị restart hoặc maintenance.

Dấu hiệu điển hình: **lỗi xảy ra trước khi assertion nghiệp vụ có cơ hội chạy**, nhiều tests không liên quan cùng fail ở một dependency, hoặc logs/health/runner metrics xác nhận service không tồn tại.

Không phải cứ `Connection refused` là hạ tầng: application có thể cấu hình sai port, container có thể chưa ready vì migration/test setup, hoặc test đang dùng stale endpoint.

### 2.2. Lỗi test harness (test infrastructure/code)

Code kiểm thử hoặc cách điều phối tài nguyên tạo ra failure:

- `@DynamicPropertySource` trỏ tới endpoint cũ.
- Testcontainers container lifecycle không tương thích Spring context cache.
- Gate/latch chờ hai arrivals nhưng server thread pool chỉ có một thread.
- Executor không shutdown hoặc future không được đợi.
- Cleanup chạy khi worker vẫn ghi dữ liệu.
- JUnit parallel tests dùng chung static mutable fixture.
- WireMock `resetAll()` xóa stub của test khác.
- Kafka consumer subscribe/assign sai thời điểm.
- Awaitility ignore quá nhiều exceptions và chỉ còn timeout mơ hồ.
- Test đọc dữ liệu chưa commit hoặc query nhầm transaction.

Dấu hiệu: lỗi phụ thuộc thứ tự/chế độ parallel, test pass riêng nhưng fail trong suite, hoặc stack trace chỉ ra test helper/lifecycle sai.

### 2.3. Lỗi sản phẩm (product/application failure)

Application không đáp ứng contract hoặc invariant đã định nghĩa:

- API trả sai status/body/header.
- Service bỏ sót transaction hoặc rollback không đúng.
- Database constraint không được áp dụng hoặc mapping sai.
- Outbox không được ghi cùng business transaction.
- Consumer xử lý event trùng và tạo double effect.
- Authorization cho phép truy cập sai tenant.
- Retry làm nhân đôi external side effect.
- Application không phục hồi theo contract sau dependency restart.

Dấu hiệu: dependency đã sẵn sàng, test đã chạy đến business operation, có actual response/state cụ thể trái expected oracle, và lỗi có thể tái hiện trong môi trường tương đương.

### 2.4. Lỗi fixture/test data

Dữ liệu đầu vào hoặc trạng thái test không đáp ứng điều kiện scenario:

- Fixed UUID/username trùng giữa test methods hoặc CI shards.
- Course/order không tồn tại hoặc capacity đã hết từ run trước.
- Fixture dùng timestamp hết hạn do clock thật.
- Tenant ID, permissions hoặc test account sai.
- Migration seed data không đồng nhất với expected.
- Test cleanup xóa nhầm fixture khác.
- External sandbox quota/account đã bị test khác sử dụng.

Dấu hiệu: test phụ thuộc dữ liệu còn sót, chỉ fail sau test khác, hoặc actual state không khớp fixture/setup. Fixture lỗi có thể là lỗi test harness, nhưng nên ghi rõ subtype để tìm owner.

### 2.5. Lỗi contract/dependency integration

Dependency có phản hồi nhưng không tương thích với giả định của application/test:

- Provider API thay schema/field/status.
- Kafka topic/ACL/schema registry config khác.
- Database engine/version/extension không tương thích.
- WireMock stub không phản ánh response thực tế.
- OAuth/token endpoint thay policy.
- Provider trả 429/503 theo quota/rate limits.
- Test dùng mock behavior khác contract được công bố.

Có thể đây là contract drift của provider, cấu hình môi trường hoặc bug adapter phía application. Cần giữ raw evidence đã redact, phiên bản/schema và endpoint; không mặc định blame bên thứ ba.

### 2.6. Lỗi do resource pressure/performance

Test harness hoặc application vượt ngân sách CPU, memory, threads, connections, disk hoặc queue:

- JVM heap/native memory hết.
- Docker container bị OOM-kill.
- Hikari pool pending/acquisition timeout.
- PostgreSQL max connections/lock waits tăng.
- Kafka lag tăng, consumer không theo kịp.
- CI runner bị noisy neighbor hoặc throttling.
- Quá nhiều JUnit workers/Gradle forks chạy cùng lúc.

Đây là nhóm có thể là **hạ tầng**, **test configuration** hoặc **product capacity** tùy phạm vi mục tiêu. Nếu integration suite tự mở 40 containers cùng lúc thì giảm parallelism của suite có thể đúng; nếu sản phẩm không đáp ứng workload SLO trên environment được kiểm soát thì cần điều tra capacity của sản phẩm.

## 3. Phân biệt theo lifecycle pipeline

| Giai đoạn | Dấu hiệu lỗi | Nhóm cần điều tra đầu tiên | Bằng chứng ưu tiên |
| --- | --- | --- | --- |
| Checkout | Không lấy được source/submodule | CI/network/permission | Git exit code, remote status |
| Toolchain | JDK/Gradle không tương thích | Build environment/config | `java -version`, wrapper, build log |
| Compile | Java/Kotlin compile error | Source/build configuration | Compiler diagnostic |
| Test discovery | Không tìm thấy tests/engine | Build/test configuration | JUnit platform, test filters |
| Docker preflight | Không connect daemon | Infrastructure | Docker info/socket/daemon logs |
| Image pull | Registry timeout/429/unauthorized | Registry/network/auth | Pull error, image digest |
| Container startup | Exit non-zero/OOM | Container/config/resource | Container state/logs/exit code |
| Readiness | Port open nhưng service chưa ready | Service startup/config/harness | Health/readiness probe, startup logs |
| Migration | SQL/permission/schema error | Migration/product/environment | Migration version, SQLSTATE, DB logs |
| Spring context | Bean/DataSource/security config fail | Product config/test config | Root cause exception chain |
| JUnit execution | Assertion failure/uncaught exception | Product/test/data/dependency | JUnit XML, stack trace, actual values |
| Teardown | Worker/container không dừng | Test lifecycle/resource leak | Thread dump, container state |
| Report collection | XML missing/corrupt | CI/report config or JVM crash | Filesystem, test task exit, OOM evidence |
| Publish | Artifact upload/permission fail | CI artifact service/config | Upload response, artifact path |

Một lỗi ở giai đoạn sau có thể do nguyên nhân ở giai đoạn trước: Spring context fail vì PostgreSQL chưa ready; migration fail vì application config trỏ sai schema; report missing vì fork JVM crash do OOM.

### 3.1. Dùng “first meaningful failure”, không chỉ “last error”

Log thường kết thúc bằng wrapper exception. Hãy tìm:

1. **Lỗi đầu tiên có nguyên nhân cụ thể** trước các lỗi cascade.
2. Root cause trong exception chain.
3. Thời điểm so với lifecycle (container start, readiness, migration, test method).
4. Những lỗi nào là hệ quả của dependency đầu tiên đã fail.

Ví dụ:

```text
PostgreSQL container exited with code 137
Spring context: Failed to configure DataSource
42 tests: ApplicationContext failure threshold exceeded
JUnit reports: 42 tests skipped/failed during context load
```

Không nên phân loại 42 tests là 42 product bugs. Bằng chứng đầu tiên cho thấy container có thể bị OOM-kill; cần kiểm container/runner memory và resource pressure trước.

## 4. Mô hình chẩn đoán dựa trên bằng chứng

Một triage tốt nên trả lời theo thứ tự:

1. **Test có thực sự bắt đầu không?** Có JUnit test start event/XML testcase?
2. **Dependency cần thiết có sẵn sàng không?** Container running/healthy, readiness query thành công?
3. **Application context có khởi tạo không?** Bean graph, DataSource, migration?
4. **Test có đi tới hành động nghiệp vụ không?** Có requestId/trace/DB query?
5. **Oracle nào fail?** HTTP, committed DB, Kafka, provider hoặc resource metric?
6. **Có lỗi harness/fixture đồng thời không?** Parallel, cleanup, transaction, stale endpoint?
7. **Failure có tái hiện dưới cùng điều kiện không?** Không dùng rerun như bằng chứng duy nhất.
8. **Bằng chứng nào còn thiếu?** Ghi `UNKNOWN`/`NOT_EVALUATED`, không đoán.

### 4.1. Evidence hierarchy theo câu hỏi

| Câu hỏi | Bằng chứng trực tiếp | Bằng chứng chưa đủ |
| --- | --- | --- |
| Docker daemon có sẵn? | Docker client kết nối và lấy server info | Có binary `docker` trên PATH |
| PostgreSQL đã ready? | `pg_isready`/connection query thành công sau startup | Container state là `running` |
| Migration đã xong? | Migration tool báo version applied + schema query | Port 5432 open |
| Spring context load? | Context startup hoàn tất và bean/DataSource usable | Chỉ có log “Starting Application” |
| HTTP request đã tới app? | Server access/trace/test response có correlation | Client future được tạo |
| DB transaction commit? | Query authoritative sau transaction trên connection độc lập | `repository.save()` trả entity |
| Kafka broker nhận event? | Test consumer đọc record đúng event ID/key | `KafkaTemplate.send()` được gọi |
| Consumer apply effect? | Consumer DB inbox + business effect sau commit | Kafka offset tiến |
| Provider fake nhận request? | WireMock request journal | Mockito verify mock method |
| Provider thật tạo side effect? | Provider ledger/status API hoặc contract evidence | HTTP request đã gửi |

## 5. Preflight: xác minh nền trước khi chạy tests

### 5.1. Toolchain

Trước khi test, ghi phiên bản:

```bash
java -version
./gradlew --version
docker version
docker info
```

Các lệnh là ví dụ cho Linux/macOS runner; Windows runner dùng lệnh tương ứng. Không cần chạy tất cả trên mỗi test method; thường CI preflight theo job đủ. Không log credential môi trường hoặc toàn bộ Docker auth config.

### 5.2. Docker daemon

`docker version` có thể in client info dù server daemon không truy cập được. Cần xác nhận phần Server và quyền truy cập socket/pipe. Nếu lỗi trước khi Testcontainers start, ghi:

- Docker client version.
- Server version (nếu truy cập được).
- Runner OS/architecture.
- Container runtime context.
- Error category (permission denied, cannot connect, timeout).
- Không dump environment có registry credentials.

**Có Docker CLI không có nghĩa Testcontainers chạy được.**

### 5.3. Registry/image pull

Nếu image pull fail:

- Ghi image name/tag/digest đã yêu cầu.
- Phân biệt 401/403, 429, DNS, TLS, connection timeout và manifest not found.
- Kiểm tra registry mirror/proxy/credentials policy.
- Nếu image đã cache trên một runner nhưng không có trên runner khác, đừng coi đó là dependency version guarantee.
- Dùng image tags/digests được quản lý; tránh `latest` làm kết quả thay đổi không kiểm soát.

### 5.4. Runner capacity

Thu thập số liệu liên quan:

- Memory available/peak và OOM event nếu runner cung cấp.
- CPU usage/throttling.
- Disk free, inode, Docker volumes.
- Số containers cùng lúc.
- JVM heap/native memory.
- Số test forks/workers.
- PostgreSQL connections/Hikari active/pending.
- Kafka consumer lag và queue depth.

Không tăng timeout một cách máy móc khi runner bị OOM. Nếu container bị kill do memory pressure, thêm 30 giây chờ không giải quyết nguyên nhân.

## 6. Testcontainers: phân biệt start, readiness và test assertion

### 6.1. Ba trạng thái khác nhau

```text
Container created
    != process running
    != service ready
    != application configured
    != test scenario successful
```

- **Created:** runtime tạo container metadata.
- **Running:** container process chưa exit; database có thể đang replay WAL.
- **Ready:** readiness strategy/health probe xác nhận service nhận được thao tác cần thiết.
- **Configured:** Spring DataSource/client đã trỏ đúng host/port/credentials/schema.
- **Scenario success:** business assertion đạt.

### 6.2. PostgreSQL readiness

Một container PostgreSQL có thể `running` nhưng chưa accept connections. Dùng Testcontainers readiness/wait strategy và kiểm bằng kết nối thực:

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");

postgres.start();

try (Connection connection =
        DriverManager.getConnection(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword())) {

    assertThat(connection.isValid(2))
        .as("PostgreSQL JDBC readiness at %s",
            postgres.getJdbcUrl())
        .isTrue();
}
```

Đây là ví dụ preflight độc lập; Spring Boot `@ServiceConnection`/Testcontainers lifecycle có thể tự quản lý container trong suite. Không gọi `start()` thủ công thêm khi JUnit/Spring đang quản lý cùng container. Trong report, ghi rõ **readiness probe thất bại** hay **JDBC business assertion thất bại**.

### 6.3. Kafka readiness phức tạp hơn port open

Kafka có thể mở listener nhưng metadata/topic/partition chưa sẵn sàng. Preflight nên:

- Kết nối bootstrap endpoint thực tế từ test process.
- Lấy metadata cluster.
- Tạo/kiểm topic theo setup.
- Xác nhận consumer assignment khi bài test cần đọc event.
- Kiểm schema registry/ACL nếu thuộc scope.
- Ghi broker/container logs khi startup fail.

Port 9092 open không chứng minh producer publish thành công hoặc consumer đã xử lý.

### 6.4. Readiness không thay business assertion

Readiness trả xanh chỉ nói service có thể nhận request cơ bản. Nó không chứng minh migration có đúng constraint, API trả đúng response hay transaction commit. Giữ readiness và test assertions là hai tầng evidence.

## 7. Migration và Spring ApplicationContext

### 7.1. Migration fail: SQL hay môi trường?

Một migration error cần ghi:

- Migration ID/version và description.
- Database engine/version thực tế.
- Schema/database target.
- SQLSTATE và loại lỗi (syntax, missing relation/column, permission, duplicate object, lock timeout).
- Migration nào đã applied trước khi fail.
- Container readiness và JDBC connection có thành công không.

Ví dụ:

```text
phase=migration
database=PostgreSQL 16
migration=V042__add_enrollment_status.sql
expected=all migrations applied
actual=SQLSTATE 42703 (undefined_column)
source=Flyway migration log
classification=candidate schema/migration incompatibility
```

SQLSTATE 42703 thường biểu thị cột không tồn tại; nếu migration dùng sai thứ tự thì khả năng cao là lỗi migration/schema. Nếu database endpoint là sai instance hoặc schema search path sai, nguyên nhân có thể là environment config. Cần kiểm migration history/schema trước khi gán owner.

### 7.2. Spring context failure là wrapper, không phải nguyên nhân cuối

Một context fail có thể do:

- Bean không tồn tại/ambiguous.
- Configuration property sai hoặc thiếu.
- DataSource không kết nối được.
- Migration thất bại trong startup.
- Security filter/secret config thiếu.
- Bean khởi tạo scheduler/HTTP client trước khi dependency ready.
- Context cache giữ endpoint container cũ.

Triage cần đọc **root cause chain**, context customizers/profiles và thời điểm container start/stop. Đừng gán mọi `Failed to load ApplicationContext` thành lỗi Spring hoặc lỗi application.

### 7.3. Kiểm endpoint mà Spring thực sự dùng

Nếu Testcontainers cấp dynamic port:

- In host/port/database name đã redact nếu cần, không in password.
- So endpoint với container mapped port hiện tại.
- Kiểm `@ServiceConnection` hoặc `@DynamicPropertySource` được đăng ký đúng.
- Xác minh context cache không reuse DataSource của container cũ.
- Kiểm nhiều containers có cùng type khiến connection details chọn nhầm bean không.

Một container healthy không có nghĩa Spring đang kết nối tới nó.

### 7.4. Khi context failure làm hàng loạt tests fail

Spring TestContext có thể áp dụng failure threshold và không thử load context lặp lại nhiều lần. Nhiều test reports có thể cùng fail vì một lỗi context ban đầu. Report nên group theo **context configuration key/failure cause** nếu CI tooling hỗ trợ, tránh đếm 30 testcase wrapper thành 30 lỗi sản phẩm độc lập.

## 8. Phân loại JUnit result: failure, error, aborted, skipped, not executed

Không phải mọi testcase không có status PASS đều có cùng ý nghĩa.

| Kết quả | Ý nghĩa thường gặp | Hành động triage |
| --- | --- | --- |
| **Assertion failure** | Test chạy và expected không khớp actual | Kiểm oracle, product behavior, fixture |
| **Unexpected error/exception** | Test hoặc setup ném exception ngoài assertion | Root cause: product, harness, dependency hay infra |
| **Aborted** | Test chủ động abort/assumption không thỏa | Xác định assumption hợp lệ hay che môi trường thiếu |
| **Skipped/disabled** | Test không được chạy theo điều kiện/annotation | Kiểm test selection và policy |
| **Not discovered** | Engine/filter/build config không chọn testcase | Test discovery/build configuration |
| **Process crashed/terminated** | JVM/fork không ghi kết quả đầy đủ | OOM, kill signal, runner/agent |
| **Report missing/corrupt** | Không có XML hợp lệ dù task đã chạy | Report path/cleanup/process termination |
| **Publish failure** | Test result có thể đã có nhưng artifact không upload | CI storage/permission/network |

JUnit XML schema/runner có thể biểu diễn status khác nhau tùy engine/plugin. Đừng diễn giải một field duy nhất mà không đọc report và build tool context.

### 8.1. Assertion failure có actual cụ thể

Ví dụ:

```text
testcase=EnrollmentApiIT.createEnrollment
expectedStatus=201
actualStatus=500
requestId=<synthetic UUID>
source=HTTP response
rootCause=not yet established
```

Đây là **test execution đã đi tới HTTP boundary**. Có thể product mapping bug, DB exception, fixture sai hoặc provider failure. Cần thêm server exception/SQLSTATE để phân loại, không kết luận chỉ từ status 500.

### 8.2. Error trước test method

Ví dụ:

```text
testcase=EnrollmentApiIT.createEnrollment
phase=Spring context initialization
exception=BeanCreationException
rootCause=Connection refused to configured JDBC endpoint
businessRequestStarted=false
```

Không có business request nào đã chạy. Kiểm readiness, endpoint injection và context lifecycle trước business assertions.

### 8.3. Aborted không luôn là “pass”

Một test có assumption:

```java
assumeTrue(dockerAvailable,
    "Docker is required for this integration test");
```

có thể aborted khi Docker không sẵn sàng. CI cần phân biệt “test không chạy vì dependency thiếu” với “test đã PASS”. Nếu integration tests bắt buộc là merge gate, một nhóm lớn aborted có thể phải làm pipeline fail ở **environment gate**, dù JUnit không ghi assertion failure.

Không dùng assumption rộng để tự bỏ qua các tests khi provider chậm; cần policy rõ cho môi trường local và CI.

## 9. JUnit XML và artifacts: bằng chứng phải được giữ lại

### 9.1. JUnit XML trả lời gì?

JUnit XML thường ghi:

- Suite/testcase name, class, duration.
- Failure/error type và message.
- Stack trace hoặc output liên quan.
- Skipped/aborted representation theo plugin.
- Tổng số tests/failures/errors/skipped.

Nó thường **không đủ** để xác định Docker OOM, registry outage, Kafka readiness hoặc CI runner throttling. Cần kết hợp XML với logs và infrastructure metadata.

### 9.2. Đảm bảo test report được tạo kể cả khi tests fail

Với Gradle, cấu hình `Test` task thường mặc định tạo XML reports. Ví dụ tham khảo:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }

    // Không dừng ở test task đầu tiên nếu pipeline
    // có các nhóm độc lập cần chạy và báo cáo riêng.
    // Quyết định này tùy policy build/release.
}
```

Không thêm `ignoreFailures=true` một cách vô điều kiện chỉ để build task xanh; nếu dùng để cho các nhóm test khác chạy tiếp, pipeline vẫn phải tổng hợp failure và kết luận overall fail đúng policy.

### 9.3. Artifact cần thu thập

| Artifact | Khi hữu ích | Nội dung nên giữ |
| --- | --- | --- |
| JUnit XML | Mọi test task | Testcase, duration, failure/error |
| HTML test report | Điều tra tương tác | Test tree, stack trace |
| Build log | Compile/test task | Task lifecycle, command exit |
| Test stdout/stderr | Test fail/timeout | IDs, safe diagnostics |
| Container logs | Startup/readiness/exit fail | DB/broker logs đã redact |
| Docker state | Container exit/OOM | Exit code, health, restart |
| Migration logs | Schema fail | Version, SQLSTATE, failed statement category |
| Thread dump | Hang/deadlock | Threads, waits, stack traces |
| Resource metrics | OOM/starvation | CPU/memory/disk/connections |
| CI metadata | Runner-level issue | OS/image/version/region/job ID |

**Thu thập khi còn khả năng quan sát.** Nếu container bị stop và remove ngay khi JUnit task kết thúc, log có thể mất. Có thể cấu hình Testcontainers log consumers hoặc CI post-failure capture trước teardown; không cần lưu toàn bộ logs cho mọi successful tests nếu chi phí không đáng.

### 9.4. Không lưu secrets trong artifacts

Trước khi upload:

- Redact `Authorization`, cookies, access/refresh tokens, passwords, API keys.
- Không đính kèm production database dumps hoặc PII.
- Giới hạn retention và quyền đọc artifacts.
- Giới hạn dung lượng/number of files.
- Giữ correlation IDs synthetic để liên kết log.
- Kiểm cả exception messages do provider/DB tạo ra, vì chúng có thể echo request parameters.

## 10. Retry: dùng để điều tra, không dùng để xóa dấu vết

### 10.1. Ba loại retry khác nhau

1. **Infrastructure retry:** retry pull image hoặc kết nối registry khi gặp lỗi transient đã phân loại.
2. **Test retry/rerun:** chạy lại testcase để đánh giá flakiness và tái hiện.
3. **Application retry:** retry HTTP/database/Kafka operation theo business policy.

Ba retry này không được nhập làm một. Test retry không sửa product retry semantics; application retry không nên tự retry mọi lỗi; image pull retry không biến registry outage thành product success.

### 10.2. Khi nào retry có ích?

- Registry trả 429/503 hoặc network reset có evidence.
- CI runner gặp transient provisioning issue.
- Test fail một lần và cần phân biệt deterministic vs flaky.
- Dependency test environment có documented transient readiness behavior.

Retry nên bounded, có backoff/jitter nếu phù hợp, ghi attempts và **giữ nguyên kết quả lần đầu** trong report.

### 10.3. Khi nào không retry mù quáng?

- Assertion business deterministic sai.
- SQL syntax/constraint/migration failure.
- HTTP 401/403 do credential/config sai.
- Duplicate side effect do retry cùng request không idempotent.
- Test harness deadlock do gate/lock design.
- OOM vì resource budget quá thấp; retry có thể lặp lại cùng failure.
- Test fail do fixed fixture ID collision; rerun có thể xanh tình cờ và che contamination.

### 10.4. Rerun pass không chứng minh lỗi là hạ tầng

Một test fail lần đầu, pass lần hai có thể là:

- Infrastructure transient.
- Race condition trong application.
- Race trong test fixture/cleanup.
- Non-deterministic test oracle.
- External provider fluctuation.
- Resource pressure thay đổi.

Kết luận đúng là **flaky/không tái hiện trong rerun** cho đến khi có thêm bằng chứng. Đừng tự động đổi classification thành infrastructure.

### 10.5. Report lần đầu và lần retry

```text
firstAttempt:
  result=FAIL
  category=UNCLASSIFIED
  evidence=HTTP 500, SQLSTATE 23505

retryAttempt:
  result=PASS
  evidence=HTTP 201

overall:
  result=FLAKY
  firstFailurePreserved=true
  retryPassDoesNotEraseFailure=true
  triage=investigate fixture collision or idempotency
```

Ví dụ này hướng đến một khả năng fixture collision/duplicate key, không phải kết luận nguyên nhân. Giữ evidence của cả hai lần chạy.

## 11. Quy trình triage theo decision tree

```mermaid
flowchart TD
    A["Pipeline step failed"] --> B{"Did JUnit test method start?"}
    B -->|No| C{"Which lifecycle phase?"}
    C --> D["Checkout / toolchain / compile / discovery"]
    C --> E["Docker / image / container / readiness"]
    C --> F["Migration / Spring context"]
    C --> G["JVM crash / report / publish"]
    B -->|Yes| H{"Was dependency ready at call time?"}
    H -->|No| I["Infrastructure, readiness or harness config"]
    H -->|Yes| J{"Did actual violate business oracle?"}
    J -->|Yes| K["Product, fixture or contract mismatch"]
    J -->|No / unknown| L["Collect boundary evidence and test harness state"]
    L --> M["Classify with confidence; preserve unknowns"]
    K --> N["Fix owner + regression test"]
    I --> O["Fix provisioning/config/resource lifecycle"]
    M --> P["Rerun under controlled conditions"]
```

Decision tree chỉ giúp sắp xếp điều tra; một failure có thể gồm **nhiều nguyên nhân đồng thời**. Ví dụ product code mở quá nhiều connections, test suite parallel quá cao và CI runner memory thấp. Báo cáo có thể ghi primary cause và contributing factors thay vì ép một label duy nhất.

### 11.1. Primary cause và contributing factors

Ví dụ:

```text
primaryCause=TEST_HARNESS_SHARED_FIXTURE
evidence=two test methods use same fixed requestId; unique constraint collision
contributingFactor=JUNIT_PARALLEL
evidence=failure appears only with concurrent execution
productDefect=NOT_ESTABLISHED
confidence=HIGH
```

Hoặc:

```text
primaryCause=INFRASTRUCTURE_DOCKER_UNAVAILABLE
evidence=daemon socket permission denied before Testcontainers startup
businessTestsStarted=false
productDefect=NOT_EVALUATED
confidence=HIGH
```

Tách cause với factor giúp fix đúng chỗ: có thể hạ parallelism giảm triệu chứng, nhưng nếu fixture keys vẫn dùng chung thì lỗi tiềm ẩn chưa được giải quyết.

## 12. Ma trận phân loại theo bằng chứng và độ tin cậy

### 12.1. Dùng mức confidence thay cho nhãn chắc chắn quá sớm

| Confidence | Khi nào dùng | Cách báo |
| --- | --- | --- |
| **High** | Có bằng chứng trực tiếp tại boundary và root cause rõ | Ghi primary cause + evidence |
| **Medium** | Có nhiều dấu hiệu nhất quán nhưng thiếu một bằng chứng quyết định | Ghi candidate cause + missing evidence |
| **Low** | Chỉ có symptom chung như timeout/500 | Ghi UNCLASSIFIED, không quy owner |
| **Unknown** | Process crash/report mất hoặc không còn logs | Ghi evidence unavailable, cần instrument lại |

Ví dụ `HTTP 500` chỉ là **actual symptom**. Nếu stack trace ghi `PSQLException SQLSTATE 23505` do fixture request ID trùng, confidence có thể cao cho fixture collision. Nếu chỉ có 500 mà không có server log, classification nên thấp hoặc unknown.

### 12.2. Primary cause và contributing factor

Một failure có thể có nhiều lớp:

```text
primaryCause=TEST_HARNESS_SHARED_FIXTURE
evidence=duplicate requestId across two parallel test classes
contributingFactor=JUNIT_PARALLEL_ENABLED
evidence=collision only observed when classes overlap
productDefect=NOT_ESTABLISHED
confidence=HIGH
```

Không dùng `JUNIT_PARALLEL_ENABLED` làm primary cause nếu fixture identity vẫn sai; parallelism chỉ làm lỗi lộ ra. Sửa fixture isolation là fix gốc, còn hạ parallelism có thể là biện pháp tạm thời.

### 12.3. Phân biệt lỗi test với lỗi sản phẩm

| Bằng chứng | Hướng phân loại | Câu hỏi tiếp theo |
| --- | --- | --- |
| Test expected 201, actual 500; dependency ready | Product/fixture/dependency candidate | Root exception/SQLSTATE là gì? |
| Test setup throws before HTTP request | Harness/infra/config candidate | Context/container đã ready chưa? |
| Cùng testcase fail riêng lẻ và lặp lại với cùng actual | Deterministic product/test candidate | Oracle/fixture có đúng không? |
| Chỉ fail khi parallel | Shared-state/harness/resource candidate | Key/lock/cleanup nào bị chia sẻ? |
| Docker daemon inaccessible | Infrastructure | Runner policy/socket/daemon? |
| Container running nhưng JDBC connect fail | Readiness/config/DB startup | Logs, mapped port, credentials, readiness? |
| JUnit XML không tồn tại và JVM exit 137 | Resource/process candidate | OOM evidence, fork/runner memory? |
| Test report XML hợp lệ, publish step 403 | CI artifact permission | Token/retention/path policy? |
| Retry pass, first attempt fail | Flaky/unclassified | Preserve first failure; correlate evidence |
| Provider trả 429 với quota header | External dependency/environment | Sandbox quota/rate policy? |

### 12.4. Đừng dùng một metric để quyết định owner

Ví dụ CPU cao có thể do:

- Product code tạo vòng lặp hoặc query quá nhiều.
- Test chạy nhiều workers hơn runner budget.
- Container đang replay WAL/compact data.
- JVM JIT/GC trong cold startup.
- Một test stress/load cố ý tạo tải.

CPU cao là evidence của resource pressure, không phải nguyên nhân tự đủ. Kết hợp timestamp, process/container identity, workload và test phase.

## 13. Playbook cho các lỗi CI phổ biến

### 13.1. Docker daemon không truy cập được

**Dấu hiệu:** Testcontainers báo không tìm thấy valid Docker environment trước khi container được tạo.

Kiểm tra:

1. Runner có Docker service/runtime được cấp không?
2. Docker client có kết nối được Server không?
3. User/process có quyền truy cập socket/pipe không?
4. CI job có chạy trong container mà không mount Docker socket/remote context không?
5. Docker context có trỏ đúng host không?

Báo cáo:

```text
phase=Testcontainers discovery
dockerClient=available
dockerServer=unreachable
rootError=permission denied on daemon socket
testMethodsStarted=0
classification=INFRASTRUCTURE_OR_RUNNER_CONFIGURATION
confidence=HIGH
```

Nếu CI policy cố ý không cấp Docker, đây là **job configuration/capability mismatch**; không phải application bug.

### 13.2. PostgreSQL container chạy nhưng DataSource fail

Kiểm tra theo thứ tự:

- Container state/exit code/log.
- Readiness query từ runner.
- Host/mapped port mà Testcontainers trả về.
- Database/user/password (không log secret).
- Spring bean connection details.
- Migration startup logs.
- Context cache lifecycle.

Báo cáo tách:

```text
container=RUNNING
jdbcReadiness=PASS
springDatasourceConnection=FAIL
configuredHostPort=<redacted-safe endpoint>
businessTestsStarted=false
candidate=SPRING_DATASOURCE_CONFIGURATION_OR_STALE_CONTEXT
```

Khi JDBC preflight PASS mà Spring DataSource FAIL, khả năng cao cấu hình/context/credentials/schema của app test. Đừng đánh dấu toàn bộ thành “PostgreSQL down”.

### 13.3. Migration fail

- Nếu syntax/column/order sai với DB engine đúng: migration/product schema defect.
- Nếu thiếu permission do CI role: environment/database provisioning.
- Nếu dùng extension không được cài: image/database provisioning hoặc migration assumption.
- Nếu chạy migration hai lần trong schema shared: test isolation/lifecycle.
- Nếu lock timeout do tests chạy cùng schema: concurrency/resource design.

Lưu version migration và SQLSTATE; tránh chỉ chụp dòng `Migration failed`.

### 13.4. Kafka timeout

Phân biệt:

- Broker container chưa ready.
- Bootstrap server sai advertised listener.
- Topic chưa tạo/ACL deny.
- Consumer group chưa assign partition.
- Offset reset khiến event bị bỏ lỡ.
- Outbox relay chưa chạy hoặc pending.
- Producer gửi record sai key/schema.
- Consumer nhận event nhưng business transaction fail.
- Test filter sai eventId.

Một thông báo `Kafka poll timed out` thiếu topic, group, eventId và readiness evidence thì chưa đủ để quy broker outage.

### 13.5. WireMock không nhận request

Kiểm:

- Client base URL trong Spring context có đúng dynamic port?
- Context có cache endpoint của WireMock instance cũ?
- Stub match path/header/body đúng không?
- Request journal có unmatched request?
- Test khác có gọi `resetAll` trong lúc này?
- HTTP client có gọi provider adapter khác vì profile/property?

Nếu Mockito mock verify pass nhưng WireMock journal rỗng, điều đó chỉ nói mock method được gọi ở một test path khác; không chứng minh HTTP socket request tới stub server.

### 13.6. Hikari acquisition timeout

Phân biệt:

- Pool quá nhỏ so với concurrency test.
- Test giữ transaction/connection khi chờ latch.
- Connection leak ở application code.
- PostgreSQL max_connections thấp.
- Nhiều Spring contexts/pools chạy song song.
- Container/DB thực sự không phản hồi.

Ghi Hikari active/idle/pending, acquisition timeout, pool size, test thread states và DB connections. Không tăng pool size vô hạn; kiểm PostgreSQL capacity và runner resources.

### 13.7. JUnit timeout nhưng CPU thấp

Có thể là deadlock hoặc wait:

- Barrier chờ đủ arrivals nhưng một handler chưa được schedule.
- Future không complete do executor queue.
- Thread chờ row lock.
- Kafka consumer poll chờ assignment.
- Awaitility poll interval/exception policy sai.
- HTTP client timeout dài hơn test deadline.

Thu thập thread dump **trước khi process bị terminate** nếu runner hỗ trợ. Xác định thread đang chờ resource nào; không suy “infra chậm” từ CPU thấp.

### 13.8. JUnit XML thiếu

Nguyên nhân có thể:

- Gradle/Maven test process bị kill/crash trước flush.
- Test task chưa chạy do compile/discovery fail.
- Report path được cấu hình khác nơi artifact collector tìm.
- XML cleanup bị chạy trước upload.
- Fork JVM chết vì OOM/native crash.
- CI glob không khớp subproject/report directory.

Kiểm test task exit code, JVM crash logs, process exit signal và filesystem **trước publish**. Không tạo XML rỗng thủ công để pipeline trông như có report.

## 14. Thiết kế CI pipeline để failure có thể được phân loại

### 14.1. Tách stages

Một pipeline integration test nên có các stage rõ:

```mermaid
flowchart TD
    A["Checkout + toolchain"] --> B["Compile + test discovery"]
    B --> C["Environment preflight"]
    C --> D["Provision Testcontainers / dependencies"]
    D --> E["Readiness + migrations"]
    E --> F["Integration tests"]
    F --> G["Capture reports + diagnostics"]
    G --> H["Publish artifacts"]
    H --> I["Aggregate status / triage"]
```

Mỗi stage cần exit status và artifacts riêng. Nếu preflight fail, report nói **tests not executed due environment gate** thay vì test suite failed.

### 14.2. Preflight không nên kiểm tra quá nhiều lần

- Kiểm Docker daemon một lần/job.
- Start dependencies theo lifecycle được chọn.
- Readiness check trước khi Spring context/test methods dùng.
- Không ping DB hàng trăm lần từ mọi test method nếu startup đã được xác nhận.
- Có timeout tổng hợp, tránh nhiều layers mỗi layer chờ 2 phút làm CI treo rất lâu.

### 14.3. Luôn thu report sau test failure

Pipeline nên chạy report/artifact step theo cơ chế **always/finally/post-job** của CI provider:

- Thu JUnit XML và HTML nếu có.
- Thu build logs.
- Thu container logs/state khi container vẫn còn.
- Thu runner metrics hoặc crash evidence nếu available.
- Upload với retention/access policy.
- Tổng hợp status mà không che exit code test task.

Nếu publish step fail, giữ cả **test task result** và **artifact publish result** tách riêng.

### 14.4. Ví dụ pipeline provider-neutral

```yaml
stages:
  - name: build
    run:
      - java -version
      - ./gradlew --version
      - ./gradlew compileJava compileTestJava

  - name: environment_preflight
    run:
      - docker version
      - docker info

  - name: integration_test
    run:
      - ./gradlew integrationTest
    always:
      - collect: build/reports/tests/integrationTest/
      - collect: build/test-results/integrationTest/
      - collect: test-diagnostics/
    preserve_exit_code: true

  - name: publish
    run:
      - upload junit and diagnostic artifacts
    always: true
```

Đây là **pseudoconfiguration**, không phải cú pháp có thể chạy trực tiếp trên GitHub Actions/GitLab/Jenkins. Chuyển các ý tưởng `always`, artifact path, environment gate và exit code sang cú pháp provider đang dùng. Không hardcode secrets trong YAML; dùng secret store/identity của CI.

### 14.5. Gradle task separation

Ví dụ cấu hình hai nhóm tests:

```kotlin
tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    useJUnitPlatform {
        includeTags("integration")
    }

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }

    shouldRunAfter(tasks.test)
}
```

Snippet cần source set/tags đúng với build hiện tại. Không thêm task duplicate nếu dự án đã có plugin/sourceSet `integrationTest`. Giữ exit code fail đúng; nếu cần chạy nhiều suites sau khi một suite fail, dùng orchestration tổng hợp kết quả nhưng overall pipeline vẫn phản ánh failures.

### 14.6. Fail-fast và collect-all là hai chính sách

- **Fail-fast:** dừng sớm khi prerequisite quan trọng như Docker không sẵn sàng, tránh chạy hàng chục tests chắc chắn fail.
- **Collect-all:** chạy các nhóm độc lập khác để thu nhiều bằng chứng hơn; hữu ích khi một unit test group fail nhưng integration group vẫn có giá trị.

Không dùng collect-all để chạy tests trên một dependency chắc chắn unavailable. Không dùng fail-fast để bỏ qua tất cả artifacts/diagnostics của failure đã xảy ra.

## 15. Báo cáo nên tách kết quả kiểm thử khỏi trạng thái môi trường

### 15.1. Không dùng một boolean duy nhất

Một report có thể biểu diễn bốn trục:

| Trục | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `testResult` | PASS / FAIL / ABORTED / NOT_EXECUTED | Kết quả JUnit/build task |
| `environmentStatus` | READY / DEGRADED / UNAVAILABLE / UNKNOWN | Trạng thái Docker/DB/Kafka/runner |
| `evidenceStatus` | COMPLETE / PARTIAL / MISSING | Có đủ XML/logs/metrics để điều tra không |
| `triage` | PRODUCT / TEST_HARNESS / FIXTURE / INFRA / DEPENDENCY / UNCLASSIFIED | Phân loại nguyên nhân với confidence |

Ví dụ test chưa chạy vì Docker daemon unavailable:

```yaml
testResult: NOT_EXECUTED
environmentStatus: UNAVAILABLE
evidenceStatus: COMPLETE
triage:
  primaryCause: INFRASTRUCTURE
  confidence: HIGH
  evidence:
    - Docker server endpoint unreachable
    - Testcontainers discovery failed before container creation
businessAssertions: NOT_EVALUATED
```

Ví dụ test đã chạy và nhận sai response:

```yaml
testResult: FAIL
environmentStatus: READY
evidenceStatus: COMPLETE
triage:
  primaryCause: UNCLASSIFIED
  confidence: LOW
  evidence:
    - HTTP expected 201, actual 500
    - server root cause not captured
businessAssertions: FAILED
```

Trường hợp thứ hai chưa đủ để gán product bug. Cần server exception/DB evidence.

### 15.2. Phân biệt NOT_EXECUTED, NOT_EVALUATED và NOT_IN_SCOPE

- **NOT_EXECUTED:** testcase không bắt đầu vì build/discovery/environment gate.
- **NOT_EVALUATED:** testcase bắt đầu nhưng dừng trước assertion cụ thể; ví dụ timeout trước khi query artifact.
- **NOT_IN_SCOPE:** boundary không thuộc mục tiêu bài test; ví dụ HTTP + PostgreSQL test không kiểm consumer projection.
- **UNKNOWN:** có dấu hiệu nhưng evidence thiếu để xác định actual/cause.
- **ABORTED:** test framework ghi nhận testcase dừng có chủ đích/assumption; không tự coi là PASS.

Không thay tất cả bằng null hoặc “skipped” nếu report cần phân tích trạng thái.

### 15.3. Tách primary cause khỏi symptom

Ví dụ:

```yaml
failure:
  symptom: "HTTP 500 from POST /enrollments"
  primaryCause: "FIXTURE_COLLISION"
  confidence: HIGH
  evidence:
    - "SQLSTATE 23505"
    - "same requestId found in two parallel test classes"
  contributingFactors:
    - "JUnit parallel enabled"
  productDefect: NOT_ESTABLISHED
  firstFailurePreserved: true
```

Symptom là HTTP 500; nguyên nhân được xác định bằng unique violation và duplicate request ID. Nếu chỉ thấy status 500, không được điền nguyên nhân này.

### 15.4. Confidence là chất lượng bằng chứng, không phải xác suất tùy tiện

- HIGH: bằng chứng trực tiếp và liên kết rõ với failure.
- MEDIUM: nhiều dấu hiệu hỗ trợ nhưng thiếu xác minh ở một boundary.
- LOW: mới có symptom/timeout, root cause chưa rõ.
- UNKNOWN: artifacts quan trọng không tồn tại hoặc process chết trước khi ghi.

Không biến confidence thành số phần trăm giả định như 87%. Nêu cụ thể missing evidence để tăng confidence.

## 16. Ví dụ một báo cáo CI đầy đủ

### 16.1. Summary ở cấp pipeline

```yaml
pipeline:
  runId: "ci-<synthetic-run-id>"
  commit: "<short-sha>"
  suite: "integrationTest"
  runner:
    os: "linux"
    architecture: "amd64"
    java: "21"
    dockerServer: "available"
  result: FAIL

stages:
  compile:
    result: PASS
  environmentPreflight:
    result: PASS
  postgres:
    container: RUNNING
    readiness: PASS
  migrations:
    result: PASS
  springContext:
    result: PASS
  junit:
    discovered: 126
    started: 126
    passed: 124
    failed: 2
    aborted: 0
  artifacts:
    junitXml: PRESENT
    containerLogs: PRESENT
    runnerMetrics: PARTIAL
  publish:
    result: PASS
```

Đây là ví dụ dữ liệu giả lập để minh họa report structure. Không suy rằng mọi JUnit provider đếm skipped/aborted giống nhau; chuẩn hóa từ output cụ thể của runner/plugin.

### 16.2. Một failure testcase

```yaml
test:
  class: "EnrollmentConcurrencyIT"
  method: "twoRequestsCannotOversell"
  result: FAIL
  durationMs: 1820
  identity:
    courseId: "<synthetic-course-id>"
    requestIds:
      - "<synthetic-request-a>"
      - "<synthetic-request-b>"
  expected:
    httpStatuses: ["201", "409"]
    committedRemaining: 0
    committedEnrollmentCount: 1
  actual:
    httpStatuses: ["201", "201"]
    committedRemaining: 0
    committedEnrollmentCount: 2
  evidence:
    httpResponses: PRESENT
    postgresQueriesAfterCommit: PRESENT
    containerReadiness: PASS
  triage:
    primaryCause: PRODUCT_CONCURRENCY_INVARIANT
    confidence: HIGH
    note: "Two business rows committed for capacity=1"
```

Đây là bằng chứng đủ mạnh cho một business invariant failure trong scenario này, nếu fixture và query ownership được xác minh. Nó không phải performance test; không kết luận throughput/p95.

### 16.3. Một lỗi môi trường khiến tests không chạy

```yaml
pipeline:
  result: FAIL
  failedStage: environmentPreflight
  testExecution: NOT_EXECUTED
  environment:
    dockerClient: PRESENT
    dockerServer: UNAVAILABLE
    rootError: "permission denied on Docker socket"
  evidence:
    junitXml: NOT_CREATED
    dockerInfo: FAILED
    buildLog: PRESENT
  triage:
    primaryCause: INFRASTRUCTURE_OR_RUNNER_CONFIGURATION
    confidence: HIGH
    businessAssertions: NOT_EVALUATED
```

Không mở issue product bug từ report này. Owner cần kiểm runner permission/daemon service và chạy lại sau khi environment được cấp.

### 16.4. Một lỗi publish không làm thay đổi test result

```yaml
pipeline:
  testTask:
    exitCode: 1
    result: FAIL
    junitXml: PRESENT
  artifactUpload:
    result: FAIL
    statusCode: 403
  overall:
    result: FAIL
  triage:
    primaryCause: CI_ARTIFACT_PERMISSION
    testFailuresRemain: true
```

Không nói “chỉ là upload issue” nếu test task cũng fail. Cả hai kết quả cần được giữ riêng; publish error không xóa test failure.

## 17. Ví dụ CI và Gradle: bảo toàn exit code lẫn artifacts

### 17.1. Quy tắc orchestration

Một job tốt cần:

- Test task trả exit code thật.
- Bước collect artifacts chạy kể cả test task fail.
- Publish failure được ghi riêng.
- Overall pipeline fail nếu test task fail theo policy.
- Missing report được ghi là missing, không tạo report giả.
- Container diagnostics được lấy trước khi resource bị teardown nếu có thể.
- Cleanup vẫn phải chạy, kể cả khi test fail, nhưng cleanup không được che root failure.

### 17.2. Pseudocode shell cho Linux runner

```bash
set +e

./gradlew integrationTest
TEST_EXIT=$?

mkdir -p test-diagnostics

if [ -d build/test-results/integrationTest ]; then
  cp -R build/test-results/integrationTest test-diagnostics/junit-xml
fi

if [ -d build/reports/tests/integrationTest ]; then
  cp -R build/reports/tests/integrationTest test-diagnostics/html
fi

# Collect only safe, explicitly selected diagnostics.
# Do not copy env dumps, credentials or Docker auth config.
if [ -f build/logs/integration-test.log ]; then
  cp build/logs/integration-test.log test-diagnostics/
fi

# The artifact upload command belongs to the CI provider.
# Preserve TEST_EXIT when deciding the final job result.
exit "$TEST_EXIT"
```

Đây là pseudocode cho shell runner, không phải file pipeline provider-specific. Nếu dùng Windows PowerShell, cú pháp và cách giữ `$LASTEXITCODE` khác; không copy nguyên lệnh bash sang Windows. Việc copy logs chỉ áp dụng nếu build đã cấu hình chúng; không tạo file giả khi không tồn tại.

### 17.3. Gradle test logging và reports

Có thể cấu hình:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
        showCauses = true
        showStackTraces = true
    }

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

FULL stack traces hữu ích cho test-only synthetic data, nhưng kiểm tra logging policy trước khi bật cho suites có request/response payload nhạy cảm. Redact ở nơi phù hợp; đừng kỳ vọng một formatter tự che mọi secrets.

### 17.4. Không nuốt lỗi để tiếp tục upload

Nếu dùng:

```kotlin
ignoreFailures = true
```

thì task có thể không fail theo cách thông thường. Chỉ dùng khi một orchestration layer khác **đọc được test result và chủ động quyết định overall status**. Nếu không có aggregation chính xác, pipeline có thể xanh dù JUnit tests fail.

### 17.5. Giữ riêng lỗi test và lỗi cleanup

Ví dụ testcase assertion fail rồi container stop cũng fail:

```text
testFailure=HTTP expected 201, actual 500
cleanupFailure=container stop timed out
overall=FAIL
primaryEvidence=test assertion + server exception
secondaryEvidence=container teardown timeout
```

Không để exception cleanup ghi đè failure gốc; giữ cả hai. Nếu cleanup fail làm rò containers giữa CI jobs, đó cũng là vấn đề resource lifecycle cần xử lý.

## 18. Phân loại lỗi theo retry policy và release gate

### 18.1. Gợi ý policy

| Nhóm | Có retry? | Merge/release decision |
| --- | --- | --- |
| Deterministic product assertion failure | Không retry để “lấy xanh”; có thể rerun chẩn đoán | Fail gate |
| Compile/config deterministic failure | Không retry | Fail gate |
| Docker/registry transient với evidence | Retry provisioning có giới hạn | Chỉ tiếp tục khi preflight pass |
| CI runner interruption | Rerun job theo policy | Ghi nhận run bị gián đoạn |
| Flaky/unclassified test | Rerun chẩn đoán nhưng giữ first failure | Không tự coi pass là fix |
| Test harness shared-state bug | Không retry như giải pháp | Fix isolation/lifecycle |
| External provider 429/503 | Theo contract/quota; có thể retry có giới hạn | Đánh giá dependency/SLO |
| Missing artifacts/report | Retry publish nếu upload transient; không tạo report giả | Pipeline vẫn phản ánh test result |
| Product capacity failure | Không retry cho đến khi xanh | Fail performance/release criterion |

### 18.2. Flaky test cần owner và hạn xử lý

Một test flake không nên bị bỏ qua vô thời hạn:

- Giữ first failure và retry evidence.
- Gắn owner theo module/test boundary.
- Ghi tần suất fail, conditions (parallel, runner, container).
- Đặt deadline sửa/disable có chủ đích.
- Nếu tạm quarantined, vẫn hiển thị trạng thái và không tính PASS.
- Đảm bảo test quan trọng không bị loại khỏi release gate mà không có risk acceptance.

### 18.3. Test quarantine

Quarantine là biện pháp quản lý rủi ro, không phải chữa bug:

- Ghi lý do, issue/owner và thời điểm hết hạn.
- Chạy riêng nếu có thể để giữ evidence.
- Không lặng lẽ bỏ tag/filter.
- Không cho test quarantine xuất hiện như PASS.
- Giữ coverage/business invariant ở suite khác nếu có.
- Thường xuyên xem lại để đưa test về merge gate.

### 18.4. Không retry side effect ngoài ý muốn

Khi rerun integration test sau timeout, test có thể đã commit transaction hoặc provider side effect. Cần:
- Synthetic IDs/run namespace riêng mỗi attempt nếu test scenario mới.
- Stable idempotency key chỉ khi đang cố ý kiểm replay.
- Cleanup/query theo IDs cũ trước khi rerun khi an toàn.
- Không dùng lại provider account/global resource có state chưa reconcile.
- Không tự động chạy lại destructive tests trên shared environment.

## 19. Bài tập thực hành: triage một pipeline đỏ

### 19.1. Tình huống A — Docker

```text
Gradle task: integrationTest
First error: Could not find a valid Docker environment
Docker CLI: installed
Docker server: permission denied
JUnit tests started: 0
```

Câu hỏi:
1. Test method đã chạy chưa?
2. Đây có phải product failure không?
3. Cần collect evidence nào?
4. Retry business tests có ích không?
5. Pipeline report nên ghi testResult/environmentStatus ra sao?

**Hướng giải:** test methods chưa chạy; root cause ở Docker runtime permission/runner config. Test result là NOT_EXECUTED, environment UNAVAILABLE, business assertions NOT_EVALUATED. Không gán product defect. Sửa runner permission/service rồi chạy lại.

### 19.2. Tình huống B — HTTP 500 và unique constraint

```text
PostgreSQL readiness: PASS
Spring context: PASS
HTTP request reached application: YES
HTTP expected: 201
HTTP actual: 500
Server root: SQLSTATE 23505 unique violation
Parallel run only: YES
Fixture requestId: fixed literal shared by two test classes
```

**Hướng giải:** product status là symptom, evidence chỉ ra fixture collision do test harness/fixture identity. Sửa requestId unique per test/run; vẫn kiểm API có mapping conflict hợp đồng đúng khi duplicate intent thực sự xảy ra. Không chỉ tắt parallel.

### 19.3. Tình huống C — Kafka timeout

```text
PostgreSQL outbox row: PRESENT
Kafka container: RUNNING
Kafka bootstrap metadata: PASS
Topic: PRESENT
Consumer assignment: NOT_CONFIRMED
Event read: NONE
```

**Hướng giải:** chưa đủ bằng chứng broker outage. Cần kiểm consumer assignment/offset, relay publish attempts, broker logs, eventId filter và outbox state. Kết luận tạm là UNCLASSIFIED hoặc test harness/consumer readiness candidate; không gán chắc product producer bug.

### 19.4. Tình huống D — JUnit XML missing, exit 137

```text
Gradle fork exit: 137
JUnit XML: MISSING
Docker containers: several exited
Runner memory: exhausted
Last test log: incomplete
```

**Hướng giải:** process/resource termination là candidate chính. Không có JUnit XML không có nghĩa zero tests hoặc zero failures. Giảm forks/containers, tăng resource nếu phù hợp, thu OOM evidence và rerun có kiểm soát; giữ trạng thái first run là interrupted/unknown.

### 19.5. Tình huống E — JUnit XML fail, artifact upload 403

```text
integrationTest exit: 1
JUnit XML: PRESENT, one assertion failure
artifact upload: HTTP 403
```

**Hướng giải:** có hai failures riêng. Test assertion vẫn fail; publish failure do permission. Sửa cả test/product issue theo evidence và CI artifact permission. Không phân loại overall thành “chỉ do upload”.

### 19.6. Tự tạo report cho một failure thật

Chọn một trong các tình huống và viết:

```yaml
testResult: FAIL
environmentStatus: READY
evidenceStatus: COMPLETE
triage:
  primaryCause: <classified-or-unclassified>
  confidence: <HIGH|MEDIUM|LOW|UNKNOWN>
  contributingFactors: []
  evidence:
    - <source + actual observation>
  missingEvidence: []
businessAssertions: <FAILED|NOT_EVALUATED|NOT_IN_SCOPE>
firstFailurePreserved: true
recommendedNextAction: <one concrete action>
```

Chỉ điền những gì quan sát được. Nếu chưa biết root cause, dùng UNCLASSIFIED và nêu missing evidence.
## 20. Checklist vận hành và báo cáo integration test

### 20.1. Trước khi chạy

- [ ] Toolchain JDK/build tool có version được ghi lại.
- [ ] CI runner có đủ CPU/RAM/disk và quyền cần thiết.
- [ ] Docker client **và server** truy cập được khi suite dùng Testcontainers.
- [ ] Registry/image/version được pin và pull được.
- [ ] Parallelism phù hợp Docker/DB/broker connection budgets.
- [ ] Testcontainers readiness được xác minh theo service, không chỉ container state.
- [ ] PostgreSQL/Kafka/Redis endpoint dynamic được Spring context nhận đúng.
- [ ] Migration chạy trên đúng database/schema/version.
- [ ] Fixture IDs, tenant, topic/group và external sandbox resources có namespace.
- [ ] Test discovery tìm đúng integration tests; suite không bị bỏ qua im lặng.

### 20.2. Khi test thực thi

- [ ] JUnit XML/HTML được bật và report path đã biết.
- [ ] Test output giữ actual HTTP/status/error code và synthetic request IDs.
- [ ] Assertion kiểm boundary đúng: HTTP, committed DB, Kafka record, consumer effect.
- [ ] Không dùng `@Transactional` ở JUnit để giả rollback server thread/worker.
- [ ] Awaitility/latches/futures có deadline và diagnostics.
- [ ] Test không ignore mọi exceptions hoặc swallow root cause.
- [ ] Retry chỉ áp dụng cho failure class được định nghĩa.
- [ ] Lần fail đầu được giữ kể cả rerun pass.
- [ ] Test cleanup theo resource ownership và đợi async workers/futures.
- [ ] Tests destructive/chaos/performance không chạy cạnh suite shared không phù hợp.

### 20.3. Khi pipeline fail

- [ ] Xác định test method đã bắt đầu chưa.
- [ ] Xác định lifecycle stage đầu tiên thất bại.
- [ ] Tìm first meaningful failure/root cause trước wrapper/cascade errors.
- [ ] Kiểm container state/log/exit code và readiness.
- [ ] Kiểm migration/Spring context root cause.
- [ ] Đọc JUnit XML thay vì chỉ dòng cuối Gradle task.
- [ ] Kiểm runner OOM, CPU, disk, fork/thread/connection pressure.
- [ ] Ghi primary cause, contributing factors và confidence.
- [ ] Phân biệt FAIL, ABORTED, NOT_EXECUTED, NOT_EVALUATED và NOT_IN_SCOPE.
- [ ] Nếu evidence thiếu, ghi UNKNOWN/UNCLASSIFIED thay vì đoán.
- [ ] Không gọi product bug chỉ từ HTTP 500/timeout nếu root cause chưa rõ.
- [ ] Không gọi infrastructure failure chỉ vì retry lần hai pass.

### 20.4. Artifacts và bảo mật

- [ ] JUnit XML/HTML, build log và test stdout/stderr được collect sau failure.
- [ ] Container logs/state được lấy trước teardown nếu cần.
- [ ] Migration SQLSTATE/version, Kafka topic/group/event ID và WireMock journal được lưu khi liên quan.
- [ ] Thread dump/resource metrics được lấy cho hangs/OOM nếu runner hỗ trợ.
- [ ] Publish step chạy dù test task fail nhưng không che test exit code.
- [ ] Missing/corrupt report được ghi chính xác, không tạo report giả.
- [ ] Secrets, Authorization headers, cookies, tokens, credentials và PII đã được redact.
- [ ] Artifact retention/access phù hợp, dung lượng được giới hạn.
- [ ] Report có synthetic run/test/resource IDs và source của từng observation.
- [ ] Overall pipeline result phản ánh cả test gate và policy của artifact/environment stages.

### 20.5. Sau khi triage

- [ ] Có owner cho primary cause.
- [ ] Fix gốc được xác định; biện pháp tạm thời được đánh dấu rõ.
- [ ] Có regression test hoặc preflight check để ngăn tái diễn.
- [ ] Nếu quarantine, có lý do, owner, expiry và coverage thay thế.
- [ ] Rerun dùng điều kiện có kiểm soát và giữ first-failure evidence.
- [ ] Pipeline duration/resource cost/flaky rate được theo dõi sau thay đổi.
- [ ] Không dùng việc giảm parallelism hoặc tăng timeout để che contamination chưa sửa.

## 21. Ghi nhớ

Một pipeline đỏ là **triệu chứng ở một lifecycle stage**, không tự động là product bug hay infrastructure outage. Hãy xác định test đã bắt đầu chưa, dependency có ready không, application context/migration đã hoàn tất chưa, business operation đã đi qua boundary nào và oracle nào thực sự fail. **Lỗi hạ tầng** thường xuất hiện ở provisioning/readiness/runner; **lỗi test harness** thường liên quan lifecycle, fixture, transaction, parallelism hoặc cleanup; **lỗi sản phẩm** cần bằng chứng actual behavior trái business contract; **lỗi dependency/contract** cần evidence từ provider/broker/schema; **resource pressure** phải được đặt vào đúng budget của suite hay sản phẩm.

JUnit XML cho biết testcase; container logs/health cho biết dependency; PostgreSQL query sau commit, Kafka record, WireMock journal và consumer state cho biết những boundary khác nhau. Giữ first failure khi retry, tách test result khỏi environment/report publishing, dùng confidence phù hợp và ghi rõ NOT_EVALUATED/NOT_IN_SCOPE khi chưa có bằng chứng. Một CI report tốt không cố đoán nguyên nhân từ một timeout: nó chỉ ra **điều gì đã xảy ra, quan sát ở đâu, điều gì chưa biết và bước điều tra tiếp theo** để integration tests trở thành tín hiệu tin cậy trong CI.


