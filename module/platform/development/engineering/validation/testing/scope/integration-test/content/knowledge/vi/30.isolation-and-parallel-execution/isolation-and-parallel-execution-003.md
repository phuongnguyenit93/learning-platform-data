# Phân biệt tăng số worker với tăng khả năng song song thực tế

## 1. Thêm worker không tự động làm integration test chạy nhanh hơn

Một pipeline kiểm thử có 400 integration tests. Đội ngũ tăng số worker từ 2 lên 8 với kỳ vọng thời gian giảm còn một phần tư. Kết quả lại chậm hơn: PostgreSQL connection pool chờ lâu, Docker khởi động nhiều containers cùng lúc, Kafka consumer tranh partition, các test cùng sửa một bảng và bắt đầu fail ngẫu nhiên.

Lý do là **số worker được cấu hình** chỉ là một giới hạn hoặc số lượng executor được tạo. Nó không chứng minh rằng công việc thực sự chạy đồng thời, rằng tài nguyên đủ để phục vụ concurrency, hay rằng test đã được cô lập để chạy song song an toàn.

Trong chương **Cô lập và thực thi song song** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, mục tiêu là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI. Vì thế, tăng throughput phải đi cùng khả năng giữ đúng semantics của hệ thống và tính độc lập của từng test.

Bài này phân biệt ba câu hỏi thường bị gộp:

1. **Có bao nhiêu worker được cấu hình?** (capacity được khai báo)
2. **Có bao nhiêu công việc thực sự overlap hoặc chạy đồng thời?** (concurrency/parallelism thực tế)
3. **Hệ thống hoàn thành được bao nhiêu test trong một đơn vị thời gian mà vẫn ổn định?** (throughput và chất lượng)

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt worker, thread, process, fork, executor, consumer và task.
- Phân biệt concurrency (nhiều việc cùng tiến triển) với parallelism (thực thi đồng thời trên nhiều core).
- Đo worker utilization, effective concurrency, throughput, latency và flaky rate.
- Tìm bottleneck ở CPU, memory/GC, Docker, database pool/locks, broker partitions, HTTP provider và test fixtures.
- Hiểu riêng các tầng song song của Gradle, JUnit Jupiter, Maven Surefire/Failsafe và ứng dụng Spring.
- Cấu hình JUnit/Gradle có giới hạn, tránh nhân số worker qua nhiều tầng ngoài dự kiến.
- Cô lập dữ liệu và tài nguyên để test chạy đồng thời không gây nhiễm chéo.
- Dùng barriers và instrumentation để chứng minh tests thực sự overlap thay vì dựa vào thời gian đoán.
- Thiết kế benchmark trước/sau thay đổi worker count trên CI có kiểm soát.
- Biết khi nào cần tăng worker, tăng pool, tối ưu fixture, giảm contention hoặc giữ test chạy tuần tự.

## 2. Thuật ngữ: worker không phải là parallelism

Trong một pipeline, từ “worker” có thể chỉ nhiều thứ khác nhau:

| Thành phần | Nghĩa | Ví dụ |
|---|---|---|
| Build worker | Đơn vị Gradle dùng để chạy task/action | Worker API, task execution |
| Test fork/process | JVM riêng chạy một phần test suite | Gradle maxParallelForks, Maven forkCount |
| JUnit worker thread | Thread thực thi test method/class trong một JVM | Jupiter parallel execution |
| Application worker | Thread xử lý request/job trong app | Servlet executor, @Async, scheduler |
| Kafka consumer | Một consumer instance/thread xử lý partition assignment | Listener concurrency |
| Database connection | Session để thực hiện query/transaction | HikariCP connection pool |
| Container | Process/service test được cô lập ở Docker | PostgreSQL, Kafka, WireMock |
| Test task | Một đơn vị công việc trong build graph | test, integrationTest, failsafe |

Một cấu hình có thể có 4 Gradle test forks, mỗi fork có JUnit pool 4 threads, mỗi test lại gửi 8 requests qua HTTP, mỗi app instance có pool 20 threads. Số lượng thread/connection/containers có thể lớn hơn nhiều so với con số “4 workers” hiển thị ở một chỗ.

### Ba khái niệm không đồng nghĩa

- **Worker count:** số worker/fork/thread slots được phép hoạt động theo cấu hình.
- **Concurrency:** số operations đang tiến triển trong cùng khoảng thời gian; chúng có thể thay phiên trên một CPU core.
- **Parallelism:** số operations thực sự được thực thi cùng lúc trên nhiều CPU cores hoặc execution units.

Ví dụ một thread gửi HTTP request rồi chờ DB; một thread khác có thể chạy trong thời gian đó. Đây là concurrency hữu ích dù CPU không chạy hai test instructions đồng thời. Với tác vụ CPU-bound, tăng threads vượt số core có thể chỉ tăng context switching.

## 3. Capacity, utilization và effective concurrency

Giả sử cấu hình:

```text
Gradle Test forks                 F = 2 JVMs
JUnit parallel threads per fork  J = 4
Application HTTP worker threads  A = 8 per app instance
Database connections             P = 10 per datasource
Kafka listener concurrency       K = 3
```

Không được kết luận có 2×4×8×10×3 = 1.920 tests chạy song song. Các con số thuộc **những tầng khác nhau** và phần lớn là capacity của resource pool, không phải số test.

### 3.1. Effective concurrency bị giới hạn theo từng boundary

Một cách ước lượng ban đầu:

```text
Effective concurrent tests
  <= min(
       runnable test slots,
       CPU/memory capacity,
       DB capacity for active tests,
       provider/stub capacity,
       broker/partition capacity,
       available isolated fixtures
     )
```

Đây là mô hình tư duy, không phải công thức chính xác cho mọi kiến trúc: một test có thể không dùng Kafka, test khác không gọi provider; mỗi boundary có nhu cầu riêng. Hãy đo từng resource thay vì áp một con số min chung cho toàn suite.

### 3.2. Capacity khác utilization

Nếu JUnit có 8 thread slots nhưng test suite chỉ có một test method, tối đa một method có thể chạy. Nếu 8 methods đều chờ một connection PostgreSQL, số worker cao nhưng DB operations chỉ chạy lần lượt.

| Quan sát | Có thể giải thích |
|---|---|
| Worker slots = 8, active tests = 2 | Ít tests runnable, locks hoặc scheduler |
| Active tests = 8, DB active connections = 2 | Test chỉ dùng DB một phần thời gian hoặc pool giới hạn |
| DB pending connections tăng cao | Connection pool là bottleneck |
| CPU thấp, tests chờ nhiều | I/O, locks, external service hoặc readiness |
| CPU gần 100%, run queue cao | CPU-bound hoặc oversubscription |
| Docker memory gần limit, containers restart | Quá nhiều services đồng thời |
| Kafka consumers nhiều hơn partitions | Một số consumers không có partition |
| Worker idle nhưng test task chưa kết thúc | Một test dài, deadlock hoặc cleanup đang chờ |

## 4. Concurrency không tự tạo throughput

**Throughput** là số test/scenario hoàn thành trong một khoảng thời gian. **Latency** là thời gian một test/scenario hoàn tất. Tăng concurrency có thể tăng throughput tới khi chạm bottleneck; sau đó latency và failure rate tăng, throughput có thể đứng yên hoặc giảm.

```mermaid
flowchart LR
    A["Worker count tăng"] --> B["Concurrency tăng"]
    B --> C{"Còn tài nguyên?"}
    C -->|"Có"| D["Throughput có thể tăng"]
    C -->|"Không"| E["Contention / queue / GC"]
    E --> F["Latency và flaky rate tăng"]
    F --> G["Throughput đứng yên hoặc giảm"]
```

Một bộ test chạy 12 phút với 2 forks, sau khi tăng lên 8 forks có thể chạy 14 phút vì mỗi fork khởi tạo một Spring context, PostgreSQL container, Kafka container và Hikari pool riêng. Tổng công việc tăng nhanh hơn khả năng máy CI.

### Chỉ số cần đo cùng nhau

- Wall-clock duration của toàn task.
- Số tests hoàn thành/giây hoặc phút.
- Median/p95 duration của test.
- CPU utilization, memory peak, GC pause, run queue.
- Docker container startup time, CPU/memory và restart count.
- Hikari active/idle/pending connections, acquisition latency.
- DB lock wait, deadlock, slow query.
- Kafka lag, partition assignment, consumer processing time.
- Retry/timeout/failed setup và flaky rate.
- Cleanup duration, leaked resources và test retry count.

**Không tối ưu một metric đơn lẻ.** Build nhanh hơn nhưng flake tăng hoặc DB shared state hỏng không phải cải thiện.

## 5. Định luật Amdahl: phần tuần tự giới hạn speedup

Một phần suite phải chạy tuần tự (ví dụ một migration/global schema test hoặc test khóa tài nguyên dùng chung). Gọi s là tỷ lệ công việc tuần tự, p=1-s là tỷ lệ có thể song song, N là số execution units. Speedup lý tưởng:

```math
S(N) = 1 / (s + p/N)
```

Ví dụ 20% suite tuần tự, 80% song song:

| Worker count | Speedup lý tưởng tối đa |
|---:|---:|
| 1 | 1.00× |
| 2 | 1.67× |
| 4 | 2.50× |
| 8 | 3.33× |
| 16 | 4.00× |
| Vô hạn | 5.00× |

Đây là **giới hạn lý thuyết** khi overhead bằng 0, tài nguyên không tranh chấp và công việc chia đều. Integration tests thực tế có thêm startup, queueing, connection limits, serialization và test duration không đồng đều; speedup thực tế thấp hơn.

### Vì sao có điểm tối ưu?

Khi worker tăng:

- CPU scheduling/context switching tăng.
- Memory/heap và GC tăng.
- Nhiều Spring contexts/containers khởi động cùng lúc.
- DB connection pool và lock contention tăng.
- External provider rate limit bị chạm.
- Test data va chạm.
- Một test dài có thể trở thành critical path.

Vì vậy, không có quy tắc “gấp đôi worker thì build nhanh gấp đôi”.

## 6. Xác định bottleneck trước khi tăng worker

Dùng một vòng đo có giả thuyết:

1. Đo baseline ở cấu hình hiện tại.
2. Phân loại thời gian: setup, test body, wait/poll, cleanup.
3. Chọn một resource nghi ngờ (CPU, DB, Docker, broker, HTTP provider).
4. Tăng worker một bước nhỏ, giữ nguyên code/tests/fixture.
5. Đo lại throughput, p95, utilization và failures.
6. Nếu bottleneck chuyển sang resource khác, dừng tăng và tối ưu boundary đó.
7. Chạy lại đủ lần để phân biệt cải thiện thật với nhiễu CI.

### Ví dụ chẩn đoán

| Dấu hiệu | Bottleneck có khả năng | Thử nghiệm tiếp theo |
|---|---|---|
| CPU 25%, Hikari pending 30 | DB pool/locks | Kiểm tra transaction duration và lock waits |
| CPU 95%, GC pause cao | CPU/heap | Giảm fork/thread hoặc tăng tài nguyên runner |
| Test start chậm, body ngắn | Container/context startup | Reuse context/container an toàn |
| Kafka lag không giảm | Partition/consumer/DB | So consumer count, partitions, processing time |
| HTTP 429 tăng | Provider rate limit | Stub riêng, giới hạn concurrency/backoff |
| Fail chỉ khi parallel | Shared mutable state/data | Tách namespace, lock tài nguyên global |
| Worker idle trong khi một class chạy lâu | Long-tail test | Chia class/scenario, tìm blocking call |
| Cleanup chiếm nhiều phút | Resource teardown contention | Gom lifecycle, cleanup scope nhỏ và bounded |

Đừng tăng pool để chữa một transaction giữ lock quá lâu; điều đó có thể làm nhiều transactions cùng chờ lock và tốn connection hơn.

## 7. Các tầng song song trong Gradle và JUnit

Gradle và JUnit có hai tầng điều phối khác nhau:

- Gradle có thể chạy nhiều test JVM forks.
- Mỗi JVM có JUnit Jupiter scheduler riêng, có thể chạy nhiều test classes/methods đồng thời.

Ví dụ:

```text
Gradle Test task
  ├── Fork JVM 1
  │     ├── JUnit thread 1 -> Test A
  │     ├── JUnit thread 2 -> Test B
  │     └── JUnit thread 3 -> Test C
  └── Fork JVM 2
        ├── JUnit thread 1 -> Test D
        ├── JUnit thread 2 -> Test E
        └── JUnit thread 3 -> Test F
```

Potential runnable test methods tối đa trong ví dụ có thể là 6, nhưng không có nghĩa 6 DB transactions cùng hoạt động hoặc 6 containers được tạo. Còn phụ thuộc class lifecycle, locks, dependencies và scheduler.

### 7.1. JUnit Jupiter parallel configuration

Một cấu hình minh họa trong file src/test/resources/junit-platform.properties:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

Ý nghĩa:

- Bật parallel execution của Jupiter.
- Mặc định test nodes/methods có thể chạy concurrent theo mode.
- Class-level execution cũng có thể concurrent.
- Fixed strategy đặt parallelism mục tiêu là 4.

**Parallelism mục tiêu không phải bảo đảm luôn có 4 tests chạy đồng thời.** Số tests runnable, locks, lifecycle constraints, executor behavior và resources quyết định concurrency thực tế. Các properties cụ thể cần được kiểm tra theo JUnit Jupiter version đang dùng.

### 7.2. Gradle test forks

Kotlin DSL minh họa:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Hai JVM test forks tối đa cho task này.
    maxParallelForks = 2
}
```

maxParallelForks điều khiển số JVM processes của Gradle Test task. Nếu mỗi JVM cũng bật JUnit parallelism 4, task có thể có tới khoảng 8 runnable test slots trước khi xét giới hạn khác.

Đừng đặt cả maxParallelForks = 8 và JUnit parallelism 8 mà không hiểu tổng tài nguyên; đó có thể là 64 slots tiềm năng.

### 7.3. org.gradle.workers.max không phải JUnit thread count

Gradle --max-workers/org.gradle.workers.max điều khiển số Gradle workers/task execution capacity. org.gradle.parallel=true cho phép một số project tasks chạy song song. Chúng không thay thế trực tiếp maxParallelForks hoặc JUnit Jupiter parallel config.

Một build có thể chạy nhiều Gradle tasks đồng thời, mỗi task lại khởi tạo test forks. Hãy tính toàn build graph, đặc biệt khi test và integrationTest có thể cùng được schedule.

## 8. Maven Surefire/Failsafe và parallelism

Maven có những tầng khác:

- Reactor -T chạy modules/projects song song.
- Surefire chạy unit tests.
- Failsafe chạy integration tests theo lifecycle integration-test/verify.
- forkCount quyết định số test JVM forks.
- JUnit Jupiter parallel execution được cấu hình trong JUnit Platform/Jupiter, không nên suy từ số Maven reactor threads.

Ví dụ Surefire/Failsafe fork count (đặt ở plugin tương ứng):

```xml
<configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
</configuration>
```

reuseForks=true cho phép tái sử dụng JVM fork theo behavior plugin/version; nó không tự bảo đảm test state sạch. Nếu dùng -T 4 cùng forkCount=2 trên nhiều modules, tổng số JVM có thể tăng đáng kể. Kiểm tra plugin version và test report thực tế.

**Không áp dụng cấu hình Gradle maxParallelForks cho Maven**, và không coi Maven reactor threads là số test methods đang chạy.

## 9. Tránh oversubscription khi có nhiều tầng song song

Ví dụ cấu hình dễ quá tải:

```text
Gradle parallel project tasks: 4
IntegrationTest forks per task: 4
JUnit parallel threads per fork: 4
Potential test execution slots: up to 64
```

Nếu mỗi test tạo một Spring context và dùng 4 connections, số connections tiềm năng có thể lên tới 256 cộng với các pools khác. Con số thực phụ thuộc task graph và mức overlap, nhưng ví dụ cho thấy vì sao một biến workers=4 không đủ mô tả tổng tải.

### Một ngân sách thực tế

Lập bảng capacity theo từng resource:

| Resource | Tổng capacity | Mỗi test cần | Giới hạn thô |
|---|---:|---:|---|
| CPU cores khả dụng | 8 cores | 0.5 core trung bình, peak cao hơn | Không chỉ chia số học |
| Memory runner | 16 GiB | 1 GiB heap + native/container share | 16 slots không an toàn |
| PostgreSQL connections | 80 | 2 connections/test | 40 test cùng DB tối đa lý thuyết |
| Provider stub | 30 concurrent requests | 1–3/test | 10–30 tùy pattern |
| Kafka partitions | 6 | 1 consumer assignment/test group | Consumer trong cùng group tối đa 6 active |
| Docker memory budget | 8 GiB | 1.5 GiB mỗi dependency stack | Khoảng 5 stacks lý thuyết |

Bảng này chỉ minh họa cách lập ngân sách; không lấy capacity / per-test làm cấu hình cuối mà không tính peak, background threads, admin connections, test setup và safety margin.

### Công thức cho database pool

Nếu có F JVM forks, mỗi JVM có datasource pool size P, tổng connections tiềm năng xấp xỉ:

```math
C_{db,max} \approx F \times P + C_{other}
```

C_other gồm migrations, admin, monitoring, broker workers hoặc các ứng dụng khác. Nếu mỗi test context tạo datasource riêng, phải tính mỗi context, không chỉ mỗi JVM. Đừng cấu hình pool tối đa lớn hơn max_connections của PostgreSQL rồi kỳ vọng pool sẽ tự phân phối.

## 10. Spring TestContext cache: nhanh hơn nhưng chia sẻ trạng thái

Spring TestContext có thể cache ApplicationContext giữa test classes có cùng cache key. Điều này giảm startup time, nhưng có nghĩa các tests có thể dùng chung:

- Singleton service/client/registry.
- Connection pool và datasource.
- In-memory caches.
- Mutable configuration/state trong beans.
- Kafka listener containers.
- Scheduled jobs/background executors.
- Circuit breaker registries/metrics.

Một bean singleton có field mutable không thread-safe có thể làm hai tests song song ảnh hưởng lẫn nhau dù database fixture đã tách.

### Cách xử lý

- Ưu tiên beans stateless/immutable.
- Không giữ per-test mutable data trong singleton.
- Inject scenario-specific IDs/context thay vì static fields.
- Nếu cần reset registry/cache, làm qua API thread-safe và scope đúng.
- Dùng @DirtiesContext khi context thật sự bị thay đổi/corrupt, không dùng làm cơ chế isolation mặc định.
- Đặt lifecycle listener/background worker khớp context cache và container lifetime.
- Không mutate System.setProperty, default locale/timezone hoặc static global trong parallel tests nếu chưa có lock/process isolation.

**Context cache là tối ưu startup, không phải cơ chế cô lập test.**

## 11. Database isolation: cùng schema không có nghĩa cùng dữ liệu an toàn

Hai tests có thể dùng cùng PostgreSQL container và cùng schema nhưng vẫn chạy song song an toàn nếu data scope được tách đúng. Ngược lại, hai containers riêng cũng không cứu được test nếu chúng dùng chung file, port hoặc external provider.

### Các chiến lược database

| Chiến lược | Cách ly | Chi phí | Khi phù hợp |
|---|---|---|---|
| Unique IDs/tenant per test | Logical row namespace | Thấp | Schema ổn định, mọi query filter đúng |
| Schema per test/worker | Namespace SQL | Trung bình | Test cần cùng DB instance, schema setup có thể lặp |
| Database per worker | Database isolation | Cao hơn | Test migration/DDL hoặc cleanup mạnh |
| Container per test class | Process + DB isolation | Cao | Nhóm test độc lập, cần version/extension riêng |
| Container shared suite | Shared process, logical isolation | Thấp startup | Schema không bị phá và fixture thread-safe |

### Unique identifiers là tối thiểu

Dùng UUID.randomUUID() cho:

- tenantId, requestId, operationId, orderId.
- idempotencyKey, eventId, testRunId.
- Topic/group suffix, object storage key, temp directory.

Tuy nhiên unique ID không đủ nếu code có query “lấy row mới nhất”, truncate bảng chung, hoặc test phụ thuộc một global count. Query và cleanup phải filter theo identity.

### Transaction rollback không giải quyết mọi parallel state

@Transactional trên JUnit có thể rollback thao tác cùng transaction/thread; HTTP RANDOM_PORT, @Async, Kafka listener và worker dùng transaction riêng. Test parallel phải cleanup theo IDs sau khi async work đạt terminal state, hoặc dùng database/schema disposable.

## 12. Database locks và contention có thể xóa lợi ích của worker

Hai tests dùng cùng hàng fixture:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 'P-100';
```

Nếu cả hai cùng update, PostgreSQL khóa row; một test phải chờ. Nếu test còn giữ transaction mở trong lúc gọi HTTP provider, lock duration càng dài.

### Dấu hiệu cần xem

- pg_stat_activity có sessions active/idle in transaction.
- wait_event_type/wait_event cho lock hoặc I/O.
- Deadlock reports và lock timeout.
- Transaction duration và Hikari pending/acquisition time.
- Số connections idle in transaction.

### Cách giảm contention

- Fixture riêng theo test; tránh mọi tests update một global product.
- Commit seed trước khi gọi server thread.
- Transaction ngắn, không gọi remote service khi giữ row locks.
- Chỉ dùng pessimistic lock khi business semantics yêu cầu.
- Tránh TRUNCATE shared tables giữa các tests.
- Chạy migration/schema tests tuần tự nếu chúng thay đổi cấu trúc chung.
- Giới hạn concurrent tests theo connection budget.

Không tắt constraints/locks chỉ để tăng tốc test; chúng là semantics cần được kiểm chứng.

## 13. Testcontainers: thêm worker có thể nhân đôi cả stack dịch vụ

Nếu mỗi test class có static @Container, mỗi JVM fork có thể tạo container cho class đang chạy trong fork đó. Nếu 8 forks cùng khởi động PostgreSQL, Kafka, Redis và WireMock, runner phải cấp CPU/memory/network cho nhiều stacks cùng lúc.

### Container lifecycle options

| Mô hình | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| Container per test method | Isolation cao | Startup cực tốn, Docker overload |
| Container per test class | Lifecycle rõ | Nhiều classes song song tạo nhiều containers |
| Shared singleton per JVM | Giảm startup | Cần logical isolation, context cache khớp lifecycle |
| Shared container across forks | Có thể giảm tài nguyên | Phức tạp ownership/port/network; không tự an toàn |
| Reusable container local dev | Giảm startup khi lặp | Không nên giả định CI dùng cùng state; nguy cơ stale data |

### Singleton container pattern

Một static container dùng chung trong một JVM có thể phù hợp nếu suite reset data theo test ID và không chạy migration phá schema. Nhưng static singleton không được chia sẻ giữa các forked JVM; mỗi fork có static state riêng.

Không đặt fixed host port cho mọi fork. Dùng mapped dynamic ports và @DynamicPropertySource/service connection theo version Testcontainers/Spring Boot. Đảm bảo Spring context không cache property trỏ tới container đã dừng.

### Startup readiness khác isRunning()

Container isRunning() chưa chứng minh service đã ready, migration xong hay consumer đã assigned. Wait strategy/health probe phải phù hợp. Nếu nhiều workers cùng startup, readiness timeout có thể tăng do tài nguyên chậm; cần chẩn đoán thay vì tùy tiện tăng timeout quá lớn.

## 14. Docker network, CPU và memory là resource chung

Các container riêng vẫn chia sẻ Docker daemon, disk, bridge network, CPU và memory trên runner. Parallelism cao có thể gây:

- Startup chậm do image extraction/disk I/O.
- OOMKill/restart.
- Port allocation/network exhaustion.
- Container logs tăng nhanh.
- Health checks timeout vì CPU starvation.
- Testcontainers Ryuk/resource reaper bị ảnh hưởng nếu runner giới hạn quyền.

### Theo dõi

- Docker stats: CPU, memory, block I/O, network.
- Container exit code/restart count.
- Image pull time vs container startup time.
- PostgreSQL/Kafka readiness time.
- Disk usage và logs size.
- CI runner CPU/memory limit (khác số core host).

Nếu CPU runner bị quota 2 cores dù host có 16 cores, Runtime.getRuntime().availableProcessors() có thể phản ánh container/JVM constraints tùy runtime; kiểm tra giá trị thực từ JVM và CI limits. Đừng chọn worker count dựa trên cấu hình máy developer.

## 15. Kafka partition giới hạn concurrency của consumer group

Một Kafka consumer group chỉ có thể gán mỗi partition cho một consumer trong group tại một thời điểm. Nếu topic có 4 partitions và group có 10 consumers, tối đa 4 consumers có assignment; 6 consumers còn lại idle.

```text
Topic: orders, partitions = 4
Consumer group: fulfillment
Consumers: C1 C2 C3 C4 C5 C6

Possible assignment:
  partition 0 -> C1
  partition 1 -> C2
  partition 2 -> C3
  partition 3 -> C4
  C5, C6 -> idle
```

### Thêm consumers không tự tăng throughput

- Nếu partition count giữ nguyên, consumer count vượt partition count không tăng active partition processing.
- Nếu partition key skew, một partition nóng vẫn là bottleneck.
- Nếu consumer ghi cùng một DB row/table, DB lock/connection pool có thể giới hạn.
- Nếu xử lý event tuần tự theo aggregate, tăng consumer concurrency không được phá ordering contract.

### Test isolation cho Kafka

- Topic riêng per suite/worker hoặc event ID namespace rõ.
- Consumer group ID riêng per test/worker nếu cần quan sát độc lập.
- Không dùng một group chung cho tests song song nếu chúng cạnh tranh nhận records.
- Không reset offsets/seek group dùng chung giữa tests.
- Chờ partition assignment trước khi publish/await processing.
- Cleanup topic/group sau khi evidence đã được thu thập.
- Dùng eventId để assert business effect; không dựa offset tuyệt đối.

Trong test concurrency của một consumer group, số partitions phải đủ nếu mục tiêu là chứng minh nhiều consumers hoạt động đồng thời. Trong test isolation, group riêng per test có thể khiến mỗi test tạo consumer group mới và tăng tải broker; cân bằng chi phí với yêu cầu evidence.

## 16. HTTP providers, WireMock và rate limits

Nhiều test song song dùng cùng một WireMock server có thể:

- resetAll() xóa stub/request journal của test khác.
- Hai tests cùng match stub rộng như /payments.
- Scenario state của provider fake bị chia sẻ.
- Một test verify zero calls nhưng request từ test khác làm fail.
- Server xử lý concurrent requests không theo thứ tự test submit.

### Cách cô lập

1. Server riêng per test/class khi tài nguyên cho phép.
2. Dynamic port, không hard-code 8080 cho mọi worker.
3. Idempotency/correlation key riêng cho mỗi scenario.
4. Match stub theo body/header/URL cụ thể, không chỉ path chung.
5. Filter journal theo correlation ID/operation ID.
6. Không reset shared server trong lúc tests khác đang chạy.
7. Nếu fake provider có ledger, key ledger theo operation ID và dọn theo namespace.

### Rate limiting và parallel load

Provider sandbox có thể giới hạn 10 requests/s hoặc 5 concurrent requests. Tăng workers làm 429/timeout dù code đúng. Với test resilience, 429 có thể là behavior cần kiểm tra; với happy path integration, dùng provider fake isolated hoặc quota được cấp cho test environment. Không tăng retry vô hạn để che rate limit.

## 17. Isolation phải bao phủ nhiều hơn database

| Resource | Nhiễm chéo thường gặp | Cách cô lập |
|---|---|---|
| Database rows | ID cố định, global count, truncate | UUID/test namespace, schema/DB per worker |
| Transaction | JUnit rollback khác thread | Explicit commit/cleanup theo ID |
| Static state | Mutable singleton/static map | Stateless design, scoped registry |
| System properties | Tests đổi default cùng lúc | Resource lock hoặc forked JVM |
| Timezone/locale | TimeZone.setDefault, Locale.setDefault | Explicit ZoneId/Locale |
| Filesystem | Cùng filename/temp folder | @TempDir, unique path |
| TCP ports | Hard-coded port | Dynamic port/mapped port |
| WireMock | Shared journal/stubs reset | Server scope/correlation filter |
| Kafka | Shared topic/group/offset | Unique topic/group/event IDs |
| Redis | Shared keys/flushdb | Key prefix per test/worker |
| Cache | Shared singleton entries | Namespace/version and eviction scope |
| Scheduler | Jobs chạy sau test | Inject clock, disable/close scheduler |
| Environment | Global env/config mutation | Process isolation |
| External sandbox | Shared accounts/rate limits | Test tenant/provider sandbox partition |
| Testcontainers | Shared container lifecycle | Explicit owner and per-test data scope |

Một test được gọi là “parallel-safe” chỉ khi mọi shared mutable resources liên quan đều được quản lý. Database unique IDs không cứu được một static AtomicReference bị overwrite hoặc một WireMock reset toàn cục.

## 18. JUnit: chạy concurrent nhưng bảo vệ resource dùng chung

JUnit Jupiter có các công cụ điều phối:

- @Execution(ExecutionMode.CONCURRENT) cho node/class/method được chọn.
- @Execution(ExecutionMode.SAME_THREAD) khi cần tuần tự trong một class/hierarchy.
- @ResourceLock("resource-name") để khai báo shared resource lock giữa các tests dùng cùng tên.
- @Isolated để chạy một test class cô lập với các tests khác trong cùng engine execution (kiểm tra version JUnit đang dùng).
- @TestInstance(PER_CLASS) ảnh hưởng instance lifecycle, không tự làm state thread-safe.

### Resource lock minh họa

```java
@ResourceLock(
    value = "shared-schema-migration",
    mode = ResourceAccessMode.READ_WRITE
)
class MigrationIntegrationIT {
    // Tests mutate schema shared by this class.
}
```

Một test khác muốn bảo vệ cùng resource phải khai báo cùng lock name. Lock của JUnit chỉ phối hợp những tests trong phạm vi engine/execution mà JUnit quản lý; nó không khóa một Gradle fork khác, một process Maven khác hoặc ứng dụng production. Nếu nhiều JVM cùng sửa schema, cần isolation ở DB/schema/CI orchestration.

### Không khóa tất cả tests vì một shared resource

Dùng @ResourceLock chính xác cho global state thật sự. Nếu toàn bộ suite đều READ_WRITE cùng một lock, bạn đã vô hiệu hóa parallelism dù cấu hình workers rất cao. Tốt hơn là cô lập tài nguyên thay vì serialize mọi test.

## 19. Ví dụ chứng minh hai tests thật sự overlap

Đừng dùng Thread.sleep(100) rồi đoán rằng hai tests đã chạy song song. Một test nhỏ có thể dùng barrier/latch để chứng minh hai tasks đã vào vùng critical section cùng lúc.

```java
@Test
void twoTasksCanOverlapOnTheConfiguredExecutor()
        throws Exception {

    int participants = 2;
    ExecutorService executor =
        Executors.newFixedThreadPool(participants);

    CountDownLatch ready =
        new CountDownLatch(participants);
    CountDownLatch release =
        new CountDownLatch(1);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maximum = new AtomicInteger();

    try {
        List<Future<?>> futures = new ArrayList<>();

        for (int i = 0; i < participants; i++) {
            futures.add(executor.submit(() -> {
                int now = active.incrementAndGet();
                maximum.accumulateAndGet(now, Math::max);
                ready.countDown();

                try {
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError("barrier timeout");
                    }
                } finally {
                    active.decrementAndGet();
                }
                return null;
            }));
        }

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        assertThat(maximum.get()).isEqualTo(2);
        release.countDown();

        for (Future<?> future : futures) {
            future.get(5, TimeUnit.SECONDS);
        }
    } finally {
        release.countDown();
        executor.shutdownNow();
        assertThat(executor.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

Test này chứng minh hai tasks overlap trong executor. Nó **không chứng minh** JUnit engine đang chạy hai test methods đồng thời, cũng không chứng minh hai CPU instructions chạy song song trên hai cores. Nó kiểm tra concurrency của executor cụ thể; để đo test suite, cần instrument test start/end và scheduler/runner metrics.

### Tránh deadlock do pool nhỏ hơn barrier

Nếu có 4 participants nhưng executor chỉ có 2 threads, hai tasks đầu chờ barrier, hai tasks còn lại chưa được schedule: deadlock/timeout. Số threads phải đủ với số participants đang chờ, hoặc thiết kế barrier/latch phù hợp. Luôn release latch trong finally.

## 20. Đo effective concurrency của suite

Có thể instrument mỗi test bằng extension/listener hoặc base fixture để ghi:

- testStartedAt, testFinishedAt (wall-clock cho timeline).
- System.nanoTime() duration trong cùng process.
- Số tests active tại thời điểm start/end.
- Fork/process ID và thread name.
- Resource wait durations (DB acquisition, readiness, HTTP).
- Test status/retry attempt.

### Active test counter minh họa

```java
final class TestConcurrencyMeter {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    void started() {
        int current = active.incrementAndGet();
        peak.accumulateAndGet(current, Math::max);
    }

    void finished() {
        active.decrementAndGet();
    }

    int peakConcurrency() {
        return peak.get();
    }
}
```

Trong một JVM, meter singleton có thể đo active tests của engine nếu callback được gọi đúng lifecycle. Với nhiều forks, mỗi JVM có meter riêng; muốn số tổng phải aggregate qua logs/metrics có run ID và process ID. Không dùng một static counter rồi tưởng nó được chia sẻ giữa JVMs.

### Đo throughput

```text
throughput = completed_test_cases / wall_clock_seconds
speedup    = baseline_duration / candidate_duration
efficiency = speedup / worker_count
```

Chỉ so candidate với baseline nếu cùng commit, runner class/CPU quota, Docker resources, dependency versions, test set và warm/cold cache condition. Một lần chạy không đủ; dùng nhiều repetitions và báo median/p95 hoặc confidence range.

## 21. Long-tail tests làm worker khác idle

Giả sử 20 tests mất 1 giây, một test mất 90 giây vì chờ timeout. Khi 4 workers chạy, ba worker có thể idle lâu sau khi phần lớn tests hoàn tất; tổng thời gian bị quyết định bởi test dài nhất/critical path.

### Cách xử lý

- Tìm test duration p95/p99, không chỉ average.
- Tách test có external timeout dài thành suite riêng nếu hợp lý.
- Giảm timeout bằng fault injection xác định thay vì đợi network timeout production dài.
- Tách setup/teardown tốn thời gian khỏi từng method nếu lifecycle cho phép chia sẻ an toàn.
- Chia class quá lớn thành scenario độc lập để scheduler phân phối tốt hơn.
- Không cắt một transaction workflow thành tests rời nếu làm mất invariant cần kiểm chứng.
- Dùng test reports để cân bằng nhóm, không hard-code phân chia dễ lỗi khi suite đổi.

Một test 90 giây có thể là bug (deadlock/retry storm), không phải chỉ là “long tail cần thêm worker”.

## 22. Fixture setup và cleanup có thể trở thành bottleneck

Trong integration tests, thời gian không chỉ nằm ở test body:

```text
Total duration
  = container/context startup
  + fixture/migration setup
  + test execution
  + async wait
  + evidence capture
  + cleanup
```

Nếu 80% thời gian là start Kafka container, tăng JUnit method threads không giảm phần này. Nếu mỗi test method chạy Flyway migration trên cùng DB, lock/DDL contention có thể làm suite chậm hơn.

### Tối ưu đúng boundary

- Container dùng chung trong class/suite nếu data isolation đủ tốt.
- Spring context cache khi property/lifecycle giống nhau.
- Seed fixtures bằng batch/SQL phù hợp, tránh N+1 setup.
- Schema migration một lần theo database/worker khi contract cho phép.
- Cleanup theo operation IDs, tránh truncate shared table.
- Await condition cụ thể thay vì polling mọi bảng nhiều lần.
- Dừng background workers đúng lifecycle, tránh chờ shutdown quá dài.

**Đừng bỏ setup cần thiết để benchmark đẹp.** Nếu production test cần PostgreSQL migration thật, thay bằng in-memory map làm test nhanh hơn nhưng không còn cùng bằng chứng.

## 23. Worker count và connection pool: ví dụ tính ngân sách

Giả sử CI có 2 Gradle forks, mỗi fork tạo một Spring context, Hikari pool size 12. Tổng connection cap:

```math
2 \times 12 = 24
```

Nếu mỗi test request mở 1 connection và một consumer listener giữ 2 connections mỗi fork, peak có thể cao hơn dự kiến. Cộng thêm migration/admin connections, PostgreSQL max_connections có thể chạm giới hạn.

### Cần đo thay vì đoán

- HikariPoolMXBean.getActiveConnections()
- getIdleConnections()
- getThreadsAwaitingConnection()
- Connection acquisition time/timeout.
- PostgreSQL pg_stat_activity và lock waits.
- Pool size theo mỗi ApplicationContext/fork.

Nếu Hikari pending cao nhưng PostgreSQL active thấp, có thể connection bị giữ bởi transaction dài hoặc pool/context configuration. Nếu PostgreSQL active cao và lock wait tăng, tăng Hikari pool có thể làm contention tệ hơn.

### Tăng pool có điều kiện

Chỉ tăng pool khi:
- PostgreSQL có connection headroom;
- active work có khả năng chạy độc lập;
- không có lock hotspot/transaction leak;
- CPU/memory DB đủ;
- measured throughput cải thiện.

Nếu mỗi test giữ connection qua HTTP/network wait, ưu tiên rút ngắn transaction trước.

## 24. Isolation per worker: namespace nhất quán xuyên boundary

Một pattern tiện là tạo workerId và testId:

```text
runId   = ci-5271
worker  = fork-2
testId  = OrderIT_duplicateKey
scope   = ci-5271-fork-2-OrderIT_duplicateKey
```

Từ scope này tạo:

- DB schema/tenant prefix hoặc UUIDs.
- Kafka topic/group suffix nếu cần.
- Redis key prefix.
- WireMock operation key/correlation ID.
- Temp directory/object storage prefix.
- Metrics tag (không cardinality vô hạn ở production metrics).
- Cleanup selector.

Không dùng một tên topic dài có thể vượt limit; hash scope nếu cần, nhưng giữ mapping trong test metadata. Đảm bảo namespace không bị truncate gây collision.

### Worker ID không phải business identity

Không đưa worker-2 vào logic domain để quyết định kết quả. Nó chỉ là test namespace/diagnostic label. Khi rerun cùng test ở worker khác, business behavior phải giống nhau.

## 25. Test isolation cho dữ liệu và schema

### Phương án A: database/schema riêng per worker

Ưu điểm: DDL/truncate/migration tests ít va chạm. Nhược điểm: khởi tạo database/schema lặp, tăng memory/disk và setup time.

### Phương án B: shared schema + unique test IDs

Ưu điểm: nhẹ, dễ scale trên một PostgreSQL container. Nhược điểm: mọi query, constraint và cleanup phải scope đúng; global unique constraint có thể va chạm nếu key cố định.

### Phương án C: tenant namespace

Phù hợp hệ thống multi-tenant, nhưng phải test tenant isolation đúng authorization path. Không chỉ gắn cột tenantId rồi bỏ qua security.

### Phương án D: container per worker

Mỗi fork/worker có DB riêng. Isolation tốt, startup/resource cost cao. Hợp với test destructive schema hoặc cần extension/config khác nhau.

Không có lựa chọn duy nhất cho mọi suite. Chọn theo loại test: repository behavior, API business flow, migration, concurrency race, schema compatibility và failure recovery có nhu cầu isolation khác nhau.

## 26. Parallel test safety: checklist các anti-pattern

| Anti-pattern | Vì sao fail khi parallel | Cách sửa |
|---|---|---|
| Static mutable test data | Tests ghi đè nhau | Instance fixture hoặc immutable data |
| Fixed order ID/key | Unique collision và replay nhầm | Random IDs per scenario |
| TRUNCATE chung | Xóa dữ liệu test khác | Cleanup theo namespace |
| Query latest row | Nhận row của test khác | Filter operation ID |
| Shared WireMock resetAll | Xóa journal/stubs đang dùng | Scope server/correlation |
| Same Kafka group | Tests cạnh tranh nhận records | Group/topic riêng hoặc orchestrated scenario |
| Fixed host port | Bind conflict | Dynamic port |
| Shared Redis FLUSHDB | Xóa keys của tests khác | Prefix per test |
| System.setProperty global | Data race giữa JVM threads | Forked JVM/ResourceLock |
| TimeZone.setDefault | Global mutable state | Explicit zone or fork |
| Mutable singleton bean | Test state leak | Stateless/scoped bean |
| Shared scheduler | Background job chạy sau test | Inject clock, disable/close scheduler |
| @DirtiesContext everywhere | Startup cost và lifecycle races | Context cache + state reset scoped |
| Sleeps for readiness | Timing race | Awaitility/readiness barrier |
| Reuse DB transaction across threads | Transaction semantics sai | Commit fixtures, independent transaction |
| Catch all exception and continue | False green | Fail fast, preserve cause |

## 27. Parallel execution và deterministic concurrency test là hai mục tiêu khác

Có hai loại bài test khác nhau:

1. **Parallel suite execution:** chạy nhiều tests độc lập cùng lúc để giảm thời gian suite và tìm shared-state leaks.
2. **Concurrency behavior test:** gửi nhiều requests cùng một logical operation hoặc tranh cùng resource để kiểm tra race/locking/idempotency.

Một suite có thể chạy song song nhưng mỗi test case bên trong lại gửi một request tuần tự. Nó **không** chứng minh application concurrency correctness. Ngược lại, một concurrency test dùng barrier trong một JVM có thể kiểm tra race logic nhưng suite vẫn chạy tuần tự.

### Ví dụ idempotency race

- Test tạo cùng key K và payload P.
- Barrier cho nhiều HTTP requests bắt đầu cùng lúc.
- PostgreSQL unique constraint là arbitration point.
- Assert một business row, cùng order ID cho retries theo contract.
- Kiểm tra provider ledger/outbox để đảm bảo một logical effect.
- Dùng timeout và release latch trong finally.

Không dùng Thread.sleep(20) để tạo race; nó chỉ làm timing khó đoán.

### Cần đủ tài nguyên để tạo race

Nếu HTTP server chỉ có một worker thread, requests có thể xếp hàng trước khi chạm service; test không thực sự ép được overlap ở critical section. Đặt concurrency của client, server threads, DB pool và barrier có chủ đích, đồng thời instrument claim point nếu cần deterministic reproduction.

## 28. Tách tests cần tuần tự khỏi tests parallel-safe

Một số tests cần độc quyền:

- Migration thay đổi schema shared.
- Test thay global JVM properties/timezone.
- Test thay singleton registry hoặc system clock.
- Test dùng fixed shared account/provider state.
- Test kiểm tra database-wide constraints bằng truncate/drop.
- Test kiểm tra scheduler toàn ứng dụng.
- Test thay đổi global Kafka consumer offsets.

### Cách tổ chức

- Gắn tag serial hoặc suite riêng cho tests cần exclusive resource.
- Dùng @ResourceLock/@Isolated trong đúng phạm vi JUnit engine.
- Tách task integrationTest và serialIntegrationTest nếu build phù hợp.
- Dùng DB/schema/container riêng để chuyển test từ serial sang parallel-safe.
- Chạy parallel-safe suite trước, serial suite sau nếu cần.
- Báo rõ phần tuần tự trong pipeline và đo thời gian riêng.

Không dùng một lock global cho toàn module chỉ vì một test migration không an toàn; nó triệt tiêu phần parallel có thể tận dụng.

## 29. CI runner: worker tối ưu trên laptop chưa chắc tối ưu trên pipeline

CI runner có thể có:
- CPU quota thấp hơn số core host.
- Memory cgroup limit.
- Docker daemon remote hoặc nested virtualization.
- Disk IOPS thấp.
- Network egress/rate limit.
- Cold image cache.
- Job-level concurrency quotas.
- Nhiều jobs cùng chia sẻ một host.

### Benchmark công bằng

Chạy baseline/candidate với:
- Cùng runner type/size và quota.
- Cùng commit và test selection.
- Cùng dependency/container image versions.
- Cùng cache condition (warm vs cold).
- Cùng retry policy.
- Cùng thời gian tải nền nếu có thể.
- Nhiều lần lặp và ghi run IDs.
- Không thay đồng thời worker count, DB pool, test fixture và Docker limits.

Nếu thay nhiều biến cùng lúc, không biết thay đổi nào tạo improvement hoặc regression.

### Ma trận thí nghiệm ví dụ

| Candidate | Gradle forks | JUnit parallelism | DB pool | Quan sát |
|---|---:|---:|---:|---|
| Baseline | 1 | 1 | 10 | Duration, p95, flake |
| A | 1 | 2 | 10 | Tác động JUnit threads |
| B | 1 | 4 | 10 | Điểm bão hòa DB? |
| C | 2 | 2 | 10 | Tác động thêm JVM |
| D | 2 | 4 | 10 | Oversubscription? |
| E | 2 | 4 | 16 | Chỉ tăng pool sau khi có evidence |

Đây là ví dụ ma trận, không phải khuyến nghị cấu hình. Mỗi candidate nên chạy đủ repetitions, so cả throughput và quality.

## 30. Flaky rate là một phần của hiệu suất

Một cấu hình làm test suite nhanh hơn 20% nhưng flaky rate tăng từ 0.1% lên 3% có thể làm tổng thời gian developer/CI lớn hơn vì reruns và debugging.

Đo:

```text
flaky_rate =
  tests that fail then pass on retry
  / tests executed

effective_pipeline_time =
  first_attempt_time
  + rerun_time
  + diagnosis/queue overhead
```

Định nghĩa flaky cẩn thận: một failure có thể là nondeterministic test, nhưng cũng có thể là intermittent production bug được phát hiện bởi test. Không tự động gọi mọi test pass on retry là flaky infrastructure; giữ failure evidence của attempt đầu.

### Những nguồn flakiness phổ biến

- Shared mutable state/fixture.
- Sleep thay cho readiness.
- Pool/queue contention.
- Fixed port/clock/default locale.
- Async completion không có terminal condition.
- Test cleanup chạy khi background worker còn active.
- Retry policy che intermittent product bug.
- CI resource throttling.

Tăng worker có thể làm các race này dễ xuất hiện hơn; đó là **tín hiệu hữu ích** để tìm isolation defects, không chỉ là vấn đề scheduler.

## 31. Đo lường trước và sau: ví dụ báo cáo

Một báo cáo benchmark tối thiểu:

```text
Commit: abc123
Runner: 8 vCPU quota / 16 GiB memory
Test set: 320 integration tests
Dependencies: PostgreSQL 16, Kafka image pinned
Attempts: 5 per configuration

Config A:
  forks=1, junitParallelism=1
  median=14m20s, p95 test=18s
  DB pending peak=0, CPU peak=72%
  flaky=0/1600

Config B:
  forks=2, junitParallelism=2
  median=8m50s, p95 test=29s
  DB pending peak=12, CPU peak=95%
  flaky=3/1600

Decision:
  Throughput improved, but contention/flakiness increased.
  Investigate DB transaction duration and fixture overlap before scaling further.
```

Các con số chỉ minh họa. Điểm quan trọng là benchmark không báo “B nhanh hơn” mà không nói quality/resource cost.

## 32. JUnit parallel configuration nên có guardrails

Một chiến lược an toàn:

1. Bật parallel execution ở một scope nhỏ trước (class hoặc package).
2. Chọn fixed parallelism ban đầu thấp.
3. Gắn resource locks cho global resources chưa thể isolate.
4. Chạy tests lặp lại và đảo thứ tự nếu cần phát hiện order dependency.
5. Tăng một bước, đo resource metrics.
6. Kiểm tra @BeforeEach/@AfterEach và shared @TestInstance(PER_CLASS) fields.
7. Khi tests parallel-safe, bỏ lock hẹp và đo lại.
8. Chỉ tăng Gradle forks khi JUnit thread pool trong mỗi JVM đã được hiểu.

### PER_CLASS không thread-safe

Với:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class SharedFixtureIT {
    private String currentOrderId;

    @Test
    void createOrder() {
        currentOrderId = "A";
    }

    @Test
    void cancelOrder() {
        currentOrderId = "B";
    }
}
```

Hai methods có thể cùng ghi field currentOrderId; kết quả phụ thuộc interleaving. Dùng immutable per-test locals, PER_METHOD khi phù hợp, hoặc synchronization/resource lock nếu shared state là chủ ý. PER_METHOD không bảo vệ static fields hoặc external resources.

## 33. Spring application pools và thread counts cũng cần ngân sách

Một test JVM có thể tạo embedded web server với Tomcat/Jetty threads, Hikari pool, Kafka listener threads, scheduler, async executor và HTTP client pools. Nếu mỗi fork tạo context riêng, các pools được nhân lên.

### Ví dụ tính tổng

```text
2 Gradle forks
  × 1 Spring context per fork
    × 20 Tomcat max threads
    × 10 Hikari max pool
    × 3 Kafka listener concurrency
    × 4 async executor threads
```

Không nhân tất cả các con số này để suy ra 1.480 active threads/connections; chúng là pool capacities ở các subsystem khác nhau. Nhưng tổng potential threads và connections trên runner có thể tăng nhanh. Đo actual active/queued counts và thread dumps khi test chậm.

### Tránh tạo nhiều ApplicationContexts không cần thiết

Khác nhau một property động/port/profile có thể tạo cache key khác và làm Spring khởi tạo thêm context. Cân nhắc gom cấu hình test khi resource lifecycle tương thích; nếu context cần endpoint riêng per class, quản lý context/container lifecycle đúng thay vì ép reuse sai.

## 34. Bài thực hành: đo worker count và parallelism thực tế

**Bối cảnh:** một module có REST API, PostgreSQL, Kafka và Payment HTTP stub. Bộ test có 120 classes, mỗi class 1–8 methods. Mục tiêu là rút ngắn CI mà không tạo cross-test contamination.

### Bài A — Baseline

Chạy suite ở một fork, JUnit sequential. Ghi wall time, CPU, memory, DB pool, container startup, flaky rate, p95 test. Không thay test code.

### Bài B — Chỉ tăng JUnit parallelism

Giữ một JVM fork, thay JUnit fixed parallelism từ 1 lên 2, rồi 4. Kiểm tra:
- Active test count peak có tăng không?
- DB connection pending/lock wait thay đổi thế nào?
- Tests nào fail khi parallel?
- Có shared WireMock/Kafka/static fixture không?

### Bài C — Chỉ tăng Gradle forks

Giữ JUnit parallelism 1, tăng maxParallelForks từ 1 lên 2. Đo:
- Spring context/container startup có bị nhân đôi?
- Hikari total connections có vượt budget?
- Static singleton containers có bị khởi tạo lại trong từng JVM?
- Test report/artifact có giữ đúng fork failures không?

### Bài D — Chứng minh overlap

Dùng barrier/latch trong test harness để chứng minh ít nhất hai test actions overlap. Phân biệt:
- Hai JUnit methods cùng active.
- Hai HTTP requests cùng active trong app.
- Hai DB transactions cùng chạy.
- Hai Kafka partitions được consumers xử lý đồng thời.

Đây là bốn assertions khác nhau.

### Bài E — Cô lập và chạy song song

Tạo testRunId/testId, unique tenant/order/event IDs, topic/group namespace phù hợp, dynamic ports và cleanup scoped. Chạy suite nhiều lần và đảo thứ tự test để tìm hidden dependencies.

### Bài F — Tìm điểm bão hòa

Tăng một bước nhỏ cho tới khi throughput không tăng hoặc p95/flaky rate/DB wait tăng mạnh. Chọn cấu hình có tổng chi phí thấp nhất, không phải số worker cao nhất.

### Bài G — CI rollout

Bật parallel cho package parallel-safe trước. Giữ nhóm serial riêng. Upload test reports/metrics cho từng run; so baseline trên cùng runner type trước khi áp dụng toàn module.

### Phiếu kết quả

| Metric | Baseline | Candidate | Ý nghĩa |
|---|---:|---:|---|
| Total wall time | Ghi số | Ghi số | Thời gian hoàn thành |
| Throughput | Tests/min | Tests/min | Tốc độ hoàn tất |
| Median/p95 test duration | Ghi số | Ghi số | Tail latency |
| Peak active tests | Ghi số | Ghi số | Concurrency thực |
| CPU/memory peak | Ghi số | Ghi số | Runner saturation |
| Hikari pending/lock wait | Ghi số | Ghi số | DB bottleneck |
| Container startup/restarts | Ghi số | Ghi số | Docker bottleneck |
| Kafka active consumers/lag | Ghi số | Ghi số | Broker/partition limit |
| Flaky/retry rate | Ghi số | Ghi số | Độ ổn định |
| Cleanup/leak failures | Ghi số | Ghi số | Isolation/lifecycle |

**Tiêu chí đạt:** chứng minh được cấu hình mới tăng effective concurrency/throughput trên cùng môi trường; không tăng cross-test contamination, flaky rate hoặc resource leaks ngoài ngưỡng được chấp nhận. Nếu worker count tăng mà active tests/throughput không tăng, phải xác định bottleneck trước khi đề xuất thêm worker.

## 35. Các lỗi thường gặp và cách sửa

### Sai lầm 1 — Worker count được coi là số tests đang chạy

**Sửa:** đo active test nodes, process/thread IDs và completion throughput.

### Sai lầm 2 — Chỉ bật JUnit parallelism mà quên Gradle forks

Có thể chỉ có một JVM và một pool; hoặc ngược lại forks đã nhân tài nguyên. **Sửa:** lập cấu hình toàn tầng.

### Sai lầm 3 — Bật Gradle --parallel rồi mong methods chạy đồng thời

Nó điều phối Gradle tasks/projects, không thay JUnit engine. **Sửa:** cấu hình maxParallelForks và JUnit riêng.

### Sai lầm 4 — Nhân fork × JUnit threads mà không có resource budget

Có thể tạo quá nhiều DB connections/containers. **Sửa:** tính pool tổng và đo actual use.

### Sai lầm 5 — Tăng Hikari pool để chữa mọi test chậm

Nếu bottleneck là row lock hoặc transaction dài, pool lớn làm nhiều sessions chờ hơn. **Sửa:** đo active/pending/lock duration.

### Sai lầm 6 — Nhiều Kafka consumers được cho là tăng throughput dù partition ít

Consumer idle không nhận partition. **Sửa:** so consumer group assignment và partition count/key skew.

### Sai lầm 7 — Dùng cùng WireMock resetAll trong tests song song

Một test xóa stub/journal của test khác. **Sửa:** server scope riêng hoặc filter theo correlation.

### Sai lầm 8 — Unique IDs được coi là đủ isolation

Global truncate/static state/shared topic vẫn nhiễm chéo. **Sửa:** inventory mọi shared mutable resource.

### Sai lầm 9 — Dùng @DirtiesContext trên mọi class

Context startup bị lặp, tăng thời gian. **Sửa:** giữ context stateless và reset state theo scope; chỉ dirty khi context thực sự bị biến đổi.

### Sai lầm 10 — Dùng sleep để tạo overlap hoặc chờ readiness

Timing phụ thuộc tải CI. **Sửa:** barriers, latches, readiness probes và Awaitility có deadline.

### Sai lầm 11 — Một concurrency test được coi là bằng chứng suite parallel-safe

Một test gửi nhiều requests không chứng minh các test classes độc lập. **Sửa:** kiểm tra cả suite-level parallel execution và application concurrency.

### Sai lầm 12 — Benchmark chỉ đo thời gian một lần

Cold cache/runner noise làm kết quả sai lệch. **Sửa:** lặp nhiều lần cùng runner/commit, báo median/p95 và flaky rate.

### Sai lầm 13 — Bỏ qua setup/cleanup

Test body ngắn nhưng containers và Spring contexts start/stop liên tục. **Sửa:** profile từng phase và tối ưu lifecycle an toàn.

### Sai lầm 14 — Parallel failures được rerun tới khi xanh

Rerun che shared-state/race bug. **Sửa:** giữ artifacts attempt đầu, phân loại flake/product defect.

### Sai lầm 15 — Shared schema bị truncate giữa suite

Test khác mất dữ liệu. **Sửa:** namespace/schema per worker hoặc serialize test phá schema.

## 36. Checklist review trước khi merge

- [ ] Đã định nghĩa “worker” trong cấu hình đang nói tới là Gradle worker, fork, JUnit thread hay app worker?
- [ ] Đã phân biệt concurrency với parallelism và throughput?
- [ ] Đã đo active tests thực tế, không chỉ đọc config?
- [ ] Có baseline/candidate chạy cùng runner, commit, dependency versions và cache condition?
- [ ] Đã đo wall time, throughput, p95, CPU, memory, GC và flaky rate?
- [ ] Đã tính tổng test forks × JUnit parallelism across all tasks?
- [ ] Đã phân biệt --max-workers, org.gradle.parallel, maxParallelForks và JUnit settings?
- [ ] Với Maven, đã phân biệt reactor -T, Surefire/Failsafe forks và Jupiter parallelism?
- [ ] DB pool tổng không vượt budget PostgreSQL max_connections?
- [ ] Đã đo Hikari active/idle/pending và DB lock waits?
- [ ] Transactions ngắn, fixture đã commit trước HTTP server/worker read?
- [ ] Không gọi remote provider trong transaction dài khi không cần?
- [ ] Test data có run/test/tenant/operation IDs riêng?
- [ ] Không query global count/latest row hoặc truncate shared tables?
- [ ] Static state, singleton beans, system properties, locale/timezone đã được bảo vệ?
- [ ] Spring context cache khớp container/property lifecycle?
- [ ] @DirtiesContext chỉ dùng khi cần, không làm isolation thay thế?
- [ ] Testcontainers dùng dynamic ports và owner lifecycle rõ?
- [ ] Docker CPU/memory/disk budget đủ cho số containers đồng thời?
- [ ] Kafka partitions đủ cho consumer parallelism cần kiểm chứng?
- [ ] Topic/group/offset được cô lập hoặc phối hợp rõ giữa tests?
- [ ] WireMock journal/stubs không bị reset bởi tests khác?
- [ ] Redis/cache/files/temp directories có namespace per test?
- [ ] JUnit @ResourceLock/@Isolated chỉ khóa đúng global resources?
- [ ] Không dựa @Transactional test rollback cho HTTP/Kafka worker transactions?
- [ ] Barriers/latches được release trong finally, executor được shutdown bounded?
- [ ] Có phân biệt suite parallelism với application concurrency scenario?
- [ ] Async tests chờ terminal condition thay vì sleep cố định?
- [ ] Flaky rate và attempt đầu được lưu, không che bằng retry?
- [ ] Serial-only tests được phân loại riêng thay vì khóa toàn suite?
- [ ] CI chạy lại benchmark đủ số lần và upload metrics/reports?

## 37. Câu hỏi tự kiểm tra

**1. Tăng worker count có chắc tăng số tests chạy đồng thời không?** Không. Số tests runnable, scheduler, locks và resource limits quyết định concurrency thực.

**2. Concurrency và parallelism khác nhau thế nào?** Concurrency là nhiều việc cùng tiến triển/overlap; parallelism là thực thi thật sự đồng thời trên nhiều execution units.

**3. Gradle --max-workers có thay JUnit parallelism không?** Không. Nó điều khiển Gradle task worker capacity; JUnit Jupiter có scheduler riêng.

**4. maxParallelForks=2 và JUnit parallelism=4 có nghĩa gì?** Tối đa khoảng 8 test slots tiềm năng trong task đó, trước khi xét scheduler/resource constraints.

**5. Vì sao tăng forks có thể làm test chậm hơn?** Mỗi JVM có thể tạo thêm Spring context, container, heap, DB pool và startup/cleanup work.

**6. Vì sao tăng Hikari pool không phải luôn tốt?** DB connections có thể tranh lock/CPU; pool lớn không sửa transaction dài hoặc hotspot.

**7. Consumer count lớn hơn partition count có tăng active Kafka processing không?** Không trong cùng consumer group; consumers dư có thể idle.

**8. @DirtiesContext có phải cơ chế isolation mặc định không?** Không. Nó loại context khỏi cache và gây startup cost; data/external resource vẫn cần cô lập.

**9. Unique UUID cho mỗi test có đủ để parallel-safe không?** Không nếu tests còn dùng static state, shared topic, reset WireMock hoặc truncate chung.

**10. Vì sao @Transactional JUnit không rollback request qua RANDOM_PORT?** Server xử lý trên thread/transaction khác với test-managed transaction.

**11. @ResourceLock có khóa resource giữa hai Gradle fork JVM không?** Không. JUnit lock chỉ phối hợp trong engine execution của nó; cross-process cần isolation/coordination khác.

**12. Barrier test chứng minh điều gì?** Nó có thể chứng minh các tasks overlap ở điểm instrumented; không tự chứng minh CPU parallelism hoặc toàn suite chạy song song.

**13. Vì sao Thread.sleep() không phải cách tốt để ép race?** Scheduler/CI timing không được bảo đảm; dùng barrier/latch tại boundary cụ thể.

**14. Amdahl’s law nói gì về worker scaling?** Phần tuần tự giới hạn speedup tối đa, ngay cả khi số worker tiến tới vô hạn.

**15. Khi CPU thấp nhưng Hikari pending cao, nên làm gì?** Kiểm tra connection acquisition, transaction duration, DB locks và pool/context topology trước khi tăng workers.

**16. Testcontainers static container có được chia sẻ giữa các JVM forks không?** Không; static state thuộc từng process, mỗi fork có thể khởi tạo container riêng.

**17. Vì sao dynamic port quan trọng?** Tránh bind conflict khi nhiều tests/containers khởi động cùng lúc.

**18. Làm sao đo throughput đúng?** Đếm test cases hoàn tất trên wall-clock interval, đo nhiều lần cùng môi trường và đối chiếu p95/flaky/resource metrics.

**19. Khi nào nên giữ test tuần tự?** Khi test thay đổi global state/schema/shared account không thể cô lập an toàn, hoặc contract đòi thứ tự; nên giới hạn phạm vi tuần tự.

**20. Câu hỏi quan trọng nhất trước khi tăng worker là gì?** **Tầng nào đang giới hạn effective concurrency, tài nguyên nào sẽ bị nhân lên, và có bằng chứng rằng các tests độc lập khi chạy đồng thời không?**

**Kết luận:** Số worker là capacity được cấu hình, không phải bằng chứng về khả năng song song thực tế. Concurrency phụ thuộc vào test nodes runnable, scheduler và các điểm chờ; parallelism còn phụ thuộc CPU/execution resources; throughput chỉ tăng khi bottleneck cho phép và test vẫn cô lập an toàn. Với JUnit, Gradle/Maven, Spring TestContext, Testcontainers, PostgreSQL, Kafka và HTTP stubs, cần nhìn toàn bộ tầng process/thread/pool/partition, đo active work và resource contention, rồi tăng từng bước trên một benchmark có thể lặp lại. Khi worker count tăng nhưng throughput không tăng, hãy tìm bottleneck hoặc shared-state defect trước khi thêm worker.
