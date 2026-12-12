# Đánh giá song song qua cả tốc độ, tài nguyên và độ ổn định

## 1. Vì sao chạy nhiều integration test đồng thời chưa chắc làm CI nhanh hơn?

Một dự án Spring Boot có 600 tests. Khi chạy tuần tự, CI mất 12 phút. Nhóm phát triển bật JUnit 5 parallelism = 8 và Gradle chạy đồng thời nhiều test workers. Thời gian từng lần chạy đôi khi xuống còn 5 phút, nhưng có những lần lại kéo dài 15 phút, PostgreSQL báo hết connection, Kafka consumer xử lý nhầm fixture và một số tests thất bại không ổn định. Nếu chỉ nhìn kết quả tốt nhất, nhóm có thể kết luận “song song nhanh hơn 2,4 lần”. Nếu nhìn toàn bộ pipeline, thực tế số lần retry tăng và thời gian nhận được một kết quả đáng tin lại dài hơn trước.

**Parallel integration testing phải được đánh giá đồng thời trên ba trục: tốc độ, mức tiêu thụ tài nguyên và độ ổn định.** Tối ưu một trục mà bỏ hai trục còn lại thường dẫn đến cấu hình CI không có lợi.

Bài này thuộc chương **Cô lập và thực thi song song**, trong mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mô-đun tập trung thiết kế kiểm thử tích hợp cho các tương tác thật giữa API, service, database, messaging và dịch vụ ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chỉ số đo song song phù hợp: wall-clock, speedup, efficiency, throughput, CPU/memory, I/O, connection usage và flake rate.
2. Phân biệt **JUnit threads**, **test JVM forks**, **CI jobs/shards** và **shared dependency containers**.
3. Xây dựng baseline tuần tự và thử nghiệm parallelism có kiểm soát.
4. Đọc tín hiệu nghẽn từ HikariCP, PostgreSQL, Kafka, Docker và máy CI.
5. Phân biệt race do fixture/shared state với lỗi tài nguyên hoặc readiness.
6. Chọn mức concurrency tối ưu theo **chi phí thời gian đến kết quả test đáng tin**, không theo số threads cao nhất.
7. Thiết kế cách thử tải parallel integration tests có thể lặp lại, chẩn đoán và rollback.
8. Viết JUnit tests, resource locks và fixture isolation sao cho chạy riêng lẻ lẫn chạy cả suite đều đúng.

## 2. “Chạy song song” xảy ra ở những tầng nào?

Trước khi đo hiệu năng, cần phân biệt bốn tầng concurrency:

~~~mermaid
flowchart TD
    CI["CI pipeline"] --> SH1["Shard / CI job A"]
    CI --> SH2["Shard / CI job B"]
    SH1 --> JVM1["Test JVM fork 1"]
    SH1 --> JVM2["Test JVM fork 2"]
    SH2 --> JVM3["Test JVM fork 3"]
    JVM1 --> T1["JUnit worker thread"]
    JVM1 --> T2["JUnit worker thread"]
    JVM2 --> T3["JUnit worker thread"]
    JVM3 --> T4["JUnit worker thread"]
    T1 --> PG[("PostgreSQL")]
    T2 --> PG
    T3 --> K[("Kafka")]
    T4 --> K
~~~

- **JUnit-level concurrency:** nhiều test methods/classes trong cùng JVM chạy trên các worker threads. Chúng chia sẻ static fields, Spring context cache và các in-process resources.
- **Build-tool fork concurrency:** Gradle/Maven khởi động nhiều JVMs. Mỗi JVM có static state và Spring context cache riêng, nhưng các JVM có thể cạnh tranh Docker daemon, CPU, RAM hoặc cơ sở dữ liệu ngoài.
- **CI sharding:** chia tests giữa nhiều agents/jobs. Có thể tăng throughput bằng nhiều máy nhưng tăng tổng chi phí khởi tạo containers, truyền artifacts và upload reports.
- **Application/infrastructure concurrency:** bên trong một test, server threads, Kafka listeners, DB pools và background jobs chạy đồng thời dù JUnit chỉ chạy một method.

Mức concurrency hiệu dụng có thể lớn hơn ta tưởng. Ví dụ hai CI shards, mỗi shard có hai test JVM forks, mỗi fork cấu hình bốn JUnit threads: tối đa **16 test methods** có thể hoạt động cùng thời điểm. Nếu mỗi test tạo Spring context và HikariCP pool tối đa 10 connections, tổng giới hạn phía client có thể lên tới **160 DB connections**, chưa tính backend apps và monitoring. Con số đó chỉ là *potential upper bound*: còn tùy số contexts thực được tạo và các pools có thực sự mở connections tới giới hạn hay không.

### Cảnh báo về “cộng song song”

Tăng JUnit threads và Gradle forks đồng thời không có nghĩa tăng tốc tuyến tính. Nó thường nhân số Spring contexts, Docker containers, DB connection pools và Kafka consumers. Hãy **thay đổi từng tầng một** rồi đo ảnh hưởng của toàn hệ thống.

## 3. Ba trục quyết định: speed, resource và stability

| Trục | Cần đo | Câu hỏi quyết định |
| --- | --- | --- |
| **Tốc độ** | Wall-clock p50/p95, critical path, speedup, throughput | Có thật sự giảm thời gian nhận kết quả CI? |
| **Tài nguyên** | CPU, RAM peak, disk I/O, Docker, network, DB connections, Kafka lag | Có vượt giới hạn máy/cluster hay gây nghẽn hệ thống khác không? |
| **Độ ổn định** | Flake rate, timeout, retry, deadlock, contamination, pass consistency | Kết quả có lặp lại được và đáng tin cậy không? |

Cần thêm một chỉ số tổng hợp: **time to trusted green** — thời gian từ khi commit bắt đầu chạy pipeline đến khi có kết quả pass có thể tin cậy, bao gồm retry/rerun do flake, thời gian khởi tạo môi trường và queue của CI khi chúng có ý nghĩa.

Ví dụ hai cấu hình:

| Chỉ số | Cấu hình A: 2 workers | Cấu hình B: 8 workers |
| --- | ---: | ---: |
| Median suite duration | 7 phút | 4 phút |
| p95 suite duration | 8 phút | 13 phút |
| Failed runs do infrastructure/flake | 0,5% | 12% |
| Peak RAM | 3,5 GB | 8,2 GB |
| CPU saturation | Thấp–vừa | Gần giới hạn |
| DB connection waits | Hiếm | Thường xuyên |

Các số liệu chỉ là ví dụ. B có median tốt hơn nhưng có thể kém hơn về độ ổn định và p95. Nếu máy CI giới hạn 8 GB RAM, B còn có nguy cơ OOM kill; đây không phải một tối ưu có thể kết luận thành công.

## 4. Đo tốc độ đúng cách

### 4.1. Wall-clock không phải tổng thời gian các tests

Giả sử bốn test methods lần lượt mất 20, 20, 10 và 10 giây khi chạy riêng. Tổng thời gian làm việc là 60 giây. Nếu chạy song song hoàn hảo trên hai workers và chia tải đều, wall-clock gần 30 giây; nếu tất cả cùng chờ một PostgreSQL lock, thời gian vẫn có thể gần 60 giây hoặc lâu hơn.

Trong CI, đo các mốc rõ ràng:

~~~text
Pipeline start
  → Checkout/dependency resolution
  → Build/compile
  → Test environment startup (Docker/Testcontainers)
  → Test execution
  → Report collection + artifact upload
  → Pipeline terminal status
~~~

Nên lưu **test execution wall-clock** và **pipeline end-to-end wall-clock** riêng. Một thay đổi giúp execution ngắn hơn 2 phút nhưng làm startup 3 phút lâu hơn không cải thiện tổng pipeline.

### 4.2. Speedup và parallel efficiency

Với cùng một workload và cùng quy tắc đo:

\[
\text{Speedup}(N)=\frac{T_1}{T_N}
\]

Trong đó \(T_1\) là thời gian tuần tự, \(T_N\) là thời gian với \(N\) workers.

**Parallel efficiency**:

\[
\text{Efficiency}(N)=\frac{\text{Speedup}(N)}{N}
\]

Ví dụ suite tuần tự 300 giây, bốn workers mất 150 giây:

- Speedup = \(300/150=2\).
- Efficiency = \(2/4=50\%\).
- Bốn workers không cho speedup 4 vì có phần không song song được, thời gian khởi tạo, contention và scheduling overhead.

Nếu tám workers giảm suite từ 150 xuống 140 giây, hiệu quả biên rất nhỏ; cần cân nhắc thêm RAM/CPU và flake rate.

### 4.3. Amdahl's law giải thích giới hạn

Giả sử phần tuần tự bắt buộc chiếm tỷ lệ \(s\), còn lại có thể parallelize:

\[
S(N)\leq \frac{1}{s+\frac{1-s}{N}}
\]

Với \(s=0.25\) và \(N=4\), speedup lý thuyết tối đa khoảng **2,29 lần** ngay cả khi phần song song không có overhead. Trong integration test suite, phần khó parallelize có thể gồm shared schema migration, Docker startup, test discovery, serialized resource locks hoặc tests phải chạy theo một setup logic.

Amdahl là mô hình định hướng, không dự đoán chính xác khi mỗi worker làm thay đổi mức contention và resource capacity.

### 4.4. Throughput và tail latency

**Throughput** cho biết bao nhiêu tests/scenarios xử lý được trong một đơn vị thời gian, nhưng không nên coi mỗi test có trọng lượng bằng nhau nếu duration khác xa nhau. Có thể dùng số scenarios per minute với workload cố định, hoặc weighted workload units nếu đã định nghĩa rõ.

**Tail latency** cần được theo dõi: p95/p99 suite duration, số tests vượt timeout, thời gian chờ DB connection, Kafka consumer assignment hoặc HTTP stub. Cấu hình có p50 tốt nhưng p95 xấu thường không phù hợp với CI liên tục.

### 4.5. Đo nhiều lần, không chọn “best run”

Một benchmark tốt thực hiện đủ số runs trên hạ tầng tương đương, có ít nhất một warm-up nếu muốn nghiên cứu trạng thái warm. Cần phân tách:

- Cold run: Docker images chưa tải, Gradle dependencies chưa cache, container startup.
- Warm run: artifacts/images/cache đã sẵn.
- CI thực tế: phân phối hỗn hợp cold/warm, queue và máy chia sẻ.

Ghi median, p95, min/max, số runs và điều kiện benchmark. Chỉ báo “đã nhanh hơn 40%” dựa vào một run là không đủ, nhất là khi CI host tải không ổn định.

## 5. Tài nguyên là giới hạn thật của concurrency

Một bộ integration tests dùng nhiều external dependencies sẽ không chỉ tranh CPU:

| Tài nguyên | Dấu hiệu nghẽn | Hậu quả trong test |
| --- | --- | --- |
| CPU cores | CPU gần 100%, runnable queue dài | JUnit/app threads bị chậm, test timeout |
| RAM | Peak cao, GC pressure, OOM kill | JVM/container chết, startup lâu |
| Disk I/O | Docker volume fsync/read/write cao | PostgreSQL commits chậm, Kafka log chậm |
| Network | Packet delay/port exhaustion | HTTP/Kafka timeout, connect refused |
| HikariCP connections | Threads chờ connection, active=max | Tests treo dù DB CPU thấp |
| PostgreSQL max_connections | Too many clients already | Context/app startup thất bại |
| PostgreSQL locks | Lock wait/deadlock | Tail latency tăng, transaction rollback |
| Kafka partitions | Consumer concurrency vượt partition count | Có threads nhàn rỗi, không tăng throughput |
| Docker daemon | Nhiều containers pull/start cùng lúc | Slow startup, resource limits |
| Local HTTP stubs | Một stub chia sẻ mappings/counters | Assertions bị nhiễm dữ liệu tests khác |
| Filesystem/temp | Trùng filenames hoặc cleanup toàn cục | Dữ liệu lẫn hoặc bị xóa sớm |

### 5.1. Không chỉ nhìn CPU

Một suite có CPU usage 30% vẫn có thể chậm vì threads chờ DB row locks, Hikari pool, network I/O hoặc Docker startup. Ngược lại CPU 95% chưa chắc xấu nếu latency vẫn ổn định, không có timeout và máy được dành riêng cho test workload.

Hãy đo **thời gian chờ** và **số lượt timeout** bên cạnh mức sử dụng tài nguyên. Với PostgreSQL, cần biết active/waiting sessions, lock waits và query latency. Với HikariCP, cần active/idle/pending/acquisition time. Với Kafka, xem consumer lag, rebalance và assignment chứ không chỉ broker CPU.

### 5.2. Tính trước upper bound kết nối DB

Giả sử:

- 3 test JVM forks.
- Mỗi JVM khởi tạo 2 Spring contexts riêng.
- Mỗi context có Hikari pool `maximumPoolSize=8`.
- Tổng có thể lên tới \(3\times2\times8=48\) connections phía ứng dụng test.

Cộng các service containers/CLI/monitoring connections rồi so với PostgreSQL `max_connections`, reserved connections và giới hạn thực tế. Pool size chỉ là giới hạn, không phải số connections luôn được mở, nhưng upper bound giúp phát hiện cấu hình có khả năng gây saturation.

### 5.3. Container chia sẻ không có nghĩa dữ liệu được cô lập

Dùng một PostgreSQL Testcontainer chung có thể tiết kiệm startup và RAM; tuy nhiên mọi tests trong container đó vẫn chia sẻ database engine, tables, locks và connection limits. Isolation có thể cần schema riêng, database riêng, transaction/cleanup phù hợp hoặc namespace theo test.

Dùng container riêng mỗi test tăng isolation nhưng tăng startup, disk và memory. Không có một đáp án tối ưu cho mọi suite; cần benchmark theo workload và mục tiêu correctness.

## 6. Độ ổn định: flakiness là chi phí của parallelism

Flaky test là test cho kết quả pass/fail không nhất quán khi code và input kỳ vọng không thay đổi. Parallelism có thể làm lộ race vốn đã tồn tại, hoặc tạo thêm contention dẫn đến timeout.

### 6.1. Các nguyên nhân điển hình

- Hai tests cùng update một row fixture cố định như `order_id='IT-1'`.
- Một `@AfterEach` chạy `TRUNCATE` khiến test khác mất data.
- Hai tests dùng cùng Kafka consumer group và cạnh tranh partition assignment.
- Shared WireMock stub bị reset trong lúc test khác còn gọi.
- Static mutable cache/counter bị ghi đồng thời.
- Tests dùng cùng port/file path hoặc Redis key.
- Test chỉ chờ broker ACK nhưng assert ngay DB của consumer.
- Global Spring context bị đánh dấu dirty khi test khác đang dùng.
- DB connections/CPU thiếu làm Awaitility deadline bị vượt.
- Random fixture dùng seed không ghi lại, khiến lỗi khó tái hiện.

### 6.2. Flake rate trên toàn suite có thể tăng rất nhanh

Nếu giả sử mỗi test có xác suất flake độc lập là \(p\) và suite có \(n\) tests, xác suất có ít nhất một flake:

\[
P(\text{suite flake})=1-(1-p)^n
\]

Với \(p=0.005\) (0,5%) và \(n=200\), xác suất xấp xỉ **63,3%**. Công thức giả định các sự kiện độc lập và xác suất bằng nhau, điều thường không hoàn toàn đúng; nó minh họa vì sao nhiều lỗi nhỏ có thể làm mất niềm tin vào toàn CI.

### 6.3. Retry có thể che regression

Bật automatic retry có thể giảm tỷ lệ pipeline đỏ, nhưng cần tách:

- First-attempt failure rate.
- Pass-after-retry rate.
- True deterministic regression rate.
- Infra failure rate.
- Rerun cost và time-to-trusted-green.

Không ghi “suite ổn định 99,9%” chỉ dựa vào final pass sau ba lần retry. Một test fail lần đầu 10% rồi được retry luôn tới xanh vẫn là nguồn mất thời gian và có thể che race logic.

### 6.4. Random order và repeat runs

Một suite nên được kiểm tra ở các thứ tự chạy khác nhau, với parallelism khác nhau và trên nhiều CI agents nếu hợp lý. Lỗi chỉ xuất hiện khi test B chạy sau test A thường là state contamination. Lỗi chỉ xuất hiện ở concurrency cao thường liên quan race, shared resource contention hoặc timeout assumptions. Giữ lại seed, suite order và worker IDs khi fail để tái hiện.
## 7. Một quy trình benchmark parallelism có thể tin được

Không bật 16 workers rồi đo một lần. Hãy tổ chức một **thí nghiệm có kiểm soát** với mục tiêu, biến độc lập, các tín hiệu tài nguyên và tiêu chí chấp nhận.

### 7.1. Xác định workload cố định

Một workload đo có thể gồm:

- Nhóm web integration: `@SpringBootTest` + `MockMvc`/`WebTestClient`.
- Nhóm persistence: Spring Data JPA/JDBC + PostgreSQL Testcontainers.
- Nhóm Kafka: producer/consumer thật và event-processing assertions.
- Nhóm HTTP external services: real HTTP client + local HTTP stub.
- Nhóm workflow: API → DB → messaging → projection.

Không benchmark trên subset dễ nhất rồi áp kết luận cho toàn suite. Nhóm persistence và messaging có tính chất chờ tài nguyên khác nhóm pure controller. Ghi rõ commit SHA, JDK version, Gradle/Maven version, Testcontainers version, Docker daemon, CPU/memory quota và số tests.

### 7.2. Thay đổi một tham số mỗi lần

Thiết lập các cấu hình thử nghiệm:

| Run profile | JUnit threads mỗi fork | Test JVM forks | CI shards | Mục tiêu |
| --- | ---: | ---: | ---: | --- |
| P0 | 1 | 1 | 1 | Baseline tuần tự |
| P1 | 2 | 1 | 1 | Kiểm tra same-JVM concurrency |
| P2 | 4 | 1 | 1 | Kiểm tra thread contention |
| P3 | 4 | 2 | 1 | Kiểm tra thêm JVM startup và DB pools |
| P4 | 4 | 2 | 2 | Kiểm tra phân tải giữa agents/jobs |

Bảng là ví dụ. Có thể thử parallelism 8 hoặc 16 nếu hạ tầng đủ lớn, nhưng cần đo. Giữ workload, code, image, database schema và test selection không đổi. Nếu bật nhiều shards, đo cả tổng pipeline và chi phí máy CI; thời gian critical path của một shard không phản ánh tất cả chi phí.

### 7.3. Thu thập cùng một bộ metrics cho từng profile

Mỗi run nên ghi:

~~~yaml
profile: P2
commitSha: 1234567
junitThreads: 4
forks: 1
shards: 1
testCount: 600
durationSeconds: 310
pipelineSeconds: 385
failedTests: 0
retriedTests: 0
peakMemoryMiB: 3584
cpuLimitCores: 4
dbMaxConnections: 80
dbConnectionWaitCount: 0
kafkaRebalanceCount: 1
infrastructureErrors: 0
~~~

Đây là cấu trúc metric minh họa, không phải output mặc định của JUnit hoặc Gradle. Cần tự tích hợp reporters/metrics exporter/CI observability cho số liệu thực. Không lưu secrets, raw customer data hoặc access tokens.

### 7.4. Phân tích phân phối thay vì một kết quả đơn

Với mỗi profile, chạy nhiều iterations, giữ kết quả từng run. Tính:

- Median và p95 wall-clock.
- Speedup theo median so với baseline.
- Parallel efficiency và lợi ích biên khi tăng workers.
- Peak/median resource utilization.
- Number of aborted runs, timeout, OOM, container startup errors.
- First-attempt pass rate và pass-after-retry rate.
- Time-to-trusted-green, bao gồm retries khi có.

Cùng một lần chạy có thể có cold cache, Docker image pull hoặc agent đang bị tranh tài nguyên. Đánh dấu warm/cold và loại trừ dữ liệu chỉ theo một policy đã nêu trước, không loại bỏ runs chậm chỉ vì chúng xấu.

### 7.5. Tiêu chí chấp nhận nên được quyết định trước

Ví dụ: chỉ tăng concurrency nếu median wall-clock giảm tối thiểu 15%, p95 không tăng quá 10%, peak RAM dưới 75% giới hạn agent, không xuất hiện OOM và first-attempt pass rate không giảm có ý nghĩa. Đây là **ngưỡng ví dụ**, không phải chuẩn bắt buộc. Với pipeline có độ ưu tiên độ tin cậy cao, có thể đặt tiêu chí nghiêm hơn; với nightly stress test, ưu tiên tìm điểm gãy hơn tối ưu pipeline latency.

## 8. Cấu hình JUnit Jupiter parallel execution có chủ đích

JUnit Jupiter có cấu hình parallel execution qua file `junit-platform.properties` ở test resources hoặc các system properties tương ứng.

### 8.1. Ví dụ cấu hình cố định bốn workers

~~~properties
# src/test/resources/junit-platform.properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

Ý nghĩa:

- `parallel.enabled` cho phép JUnit Jupiter dùng thực thi song song.
- `mode.default` áp dụng mặc định cho test methods/nodes thuộc phạm vi có thể chạy concurrent.
- `mode.classes.default` cho phép top-level test classes cùng chạy.
- `strategy=fixed` và `fixed.parallelism=4` đặt mức parallelism mục tiêu.

Đây không phải cam kết **chính xác bốn threads luôn hoạt động** hoặc tối đa bốn tasks đang có side effects tại mọi thời điểm. JUnit scheduling, nested tests, blocking tasks, dynamic/parameterized tests và version engine có thể ảnh hưởng behavior. Đo concurrency thực tế bằng logs/metrics nếu cần kết luận.

### 8.2. Khóa resource không an toàn

Với một test phải mutate shared resource không thể cô lập:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class LegacyGlobalConfigIT {

    @Test
    @ResourceLock(
        value = "legacy-global-config",
        mode = ResourceAccessMode.READ_WRITE
    )
    void modifiesGlobalConfiguration() {
        // Thay đổi global state rồi restore.
    }
}
~~~

`@ResourceLock` giúp đồng bộ các tests thuộc JUnit execution engine **trong cùng JVM** và sử dụng cùng resource key. Nó **không phải distributed lock**, không bảo vệ tests ở JVM fork khác, CI shard khác hoặc một pipeline khác. Nếu tài nguyên chung là external database, hãy cô lập dữ liệu hoặc sử dụng phối hợp ở cấp infrastructure thay vì cho rằng annotation đủ.

### 8.3. Tắt concurrent cho test đặc biệt

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.SAME_THREAD)
class LegacySequentialIntegrationIT {

    @Test
    void modifiesSingletonWithoutParallelSafeContract() {
        // Giữ sequential bên trong scope phù hợp.
    }
}
~~~

Không nên biến mọi test thành `SAME_THREAD` chỉ để suite xanh. Đó là cách tạm chặn lỗi. Mục tiêu dài hạn là thiết kế fixture và side effects cô lập để phần lớn tests an toàn khi chạy song song. Với class phải không chạy cùng bất kỳ JUnit class nào khác trong cùng JVM, xem `@Isolated` (theo version JUnit hỗ trợ), nhưng nó cũng không đồng bộ giữa nhiều JVMs/shards.

### 8.4. Test instance lifecycle và static state

Khi dùng `@TestInstance(PER_CLASS)`, methods có thể dùng chung fields của cùng instance; nếu cho chạy đồng thời, mọi mutable fields phải thread-safe hoặc state được tách biệt. `@BeforeEach` cũng không làm một static map thành riêng cho từng method. Các static singleton fixtures, global mocks và in-memory caches là nơi phát sinh flake phổ biến.

**Quy tắc:** các test method cùng JVM không được mặc định sở hữu độc quyền static mutable fields, System properties, JVM timezone, temporary directories hoặc shared in-memory mock state.

## 9. Gradle/Maven forks và JUnit threads: kiểm soát tích số concurrency

Nếu dùng Gradle, test forks được cấu hình ở task `Test`. Ví dụ Groovy DSL:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    maxParallelForks = 2

    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        "true"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.config.strategy",
        "fixed"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.config.fixed.parallelism",
        "4"
    )
}
~~~

Hai forks × bốn JUnit threads tạo một cấu hình có **tối đa khoảng tám test worker slots** trước các giới hạn khác. Gradle có thể chỉ cấp ít forks hơn vì test distribution, worker limits hoặc số classes. Mỗi fork có JVM heap, GC, Spring contexts và pools riêng.

Trong Maven Surefire/Failsafe, các tham số như `forkCount` và `reuseForks` cũng điều khiển JVM forks. Cấu hình JUnit Jupiter parallelism được truyền qua JUnit platform properties/system properties. Không trộn khái niệm Maven provider legacy parallel scheduling với JUnit Jupiter configuration mà chưa xác minh version plugin đang dùng.

### 9.1. Tại sao forks làm RAM tăng nhanh?

Một JVM integration test có thể tải:

- Spring application context và bean graph.
- JPA metadata/Hibernate, caches.
- Kafka client, HTTP client pools.
- HikariCP pools.
- Test framework, fixtures và generated classes.

Nhân số forks thường nhân nhiều phần memory overhead. JVM heap limit không phải tổng memory của process: còn metaspace, thread stacks, native memory và Docker containers. Đo RSS/container memory thật để tránh OOM trên CI agent.

### 9.2. Khi nào tăng forks thay vì threads?

Forks có ích khi cần cách ly static/JVM state hoặc tránh cản trở CPU trong một JVM, nhưng chúng không tự cách ly DB/Kafka/Redis dùng chung. Threads giảm chi phí startup của JVM và có thể reuse Spring TestContext, nhưng dễ gặp thread-safety/contamination hơn khi tests có static state.

Chọn mô hình dựa trên nguyên nhân bottleneck và isolation requirements; không dùng forks như “cách sửa mọi flake”.

## 10. Spring TestContext cache và chi phí khởi tạo context

Một `@SpringBootTest` có thể mất thời gian đáng kể để load context, khởi tạo DataSource, Flyway migrations, Kafka listeners, HTTP clients và các background schedulers. Spring TestContext cache có thể giảm chi phí này bằng cách reuse contexts có cấu hình tương đương **trong cùng JVM**.

### 10.1. Khi cache có lợi

Nếu nhiều tests dùng cùng application configuration và dependencies có lifecycle nhất quán, reuse context giúp giảm startup. Khi tăng số distinct context configurations, cache reuse giảm, memory tăng và suite startup dài hơn.

Các yếu tố có thể khiến contexts khác nhau:

- `@ActiveProfiles` không đồng nhất.
- Khác `@TestPropertySource` hoặc dynamic properties.
- Khác mocks/spies và context customizers.
- Khác nested test configurations.
- Khác môi trường HTTP/Kafka client wiring.

Không nên tạo một `@SpringBootTest(properties=...)` khác cho từng method chỉ vì thuận tiện. Nếu mỗi test tạo context mới, tăng parallelism dễ trở thành cuộc đua khởi động Spring contexts.

### 10.2. Rủi ro lifecycle với Testcontainers

Kịch bản lỗi:

1. Test class A tạo static `@Container` PostgreSQL, Spring context được cache.
2. Sau class A, JUnit Testcontainers extension dừng container.
3. Class B có cấu hình Spring context cache key tương đương, tái sử dụng context.
4. Hikari pool trong context vẫn trỏ tới port đã dừng.
5. Tests B gặp `connection refused` dù code nghiệp vụ đúng.

Giải pháp tùy thiết kế: dùng container lifecycle đủ dài cho context cache (suite/singleton lifecycle được quản lý), hoặc đánh dấu `@DirtiesContext` để tránh reuse context đã mất dependency, hoặc tách context configuration theo container lifecycle. Đừng dùng `@DirtiesContext` tràn lan vì cache eviction có thể làm suite chậm rõ rệt.

### 10.3. Không tự ý khởi động/dừng context khi tests khác đang dùng

Với concurrent classes trong cùng JVM, một class gọi `@DirtiesContext` có thể tạo va chạm với class khác nếu cùng cached context đang được sử dụng. Tùy lifecycle/version, tests có thể bị đóng beans, pools hoặc listeners giữa chừng. Phân nhóm tests có context lifecycle đặc biệt, hoặc chạy chúng serial/isolation scope riêng.

### 10.4. Profile chuẩn cho integration tests

Nên có một số ít profiles có mục tiêu rõ như:

- `integration-db`: PostgreSQL thật, không khởi động messaging components không cần.
- `integration-messaging`: Kafka + DB, listener thật.
- `integration-web`: HTTP boundary + database theo mục tiêu.
- `integration-full`: workflow qua nhiều dependencies.

Mỗi profile nên bật chính xác ranh giới cần test; không load full application topology cho mọi repository test. Tuy nhiên, tránh thay bean thật bằng mock tới mức mất chính behavior cần xác minh.

## 11. Testcontainers: chọn phạm vi chia sẻ và đo chi phí

### 11.1. Container per method, per class hay per suite?

| Phạm vi | Ưu điểm | Đổi lại |
| --- | --- | --- |
| Per method | Isolation cao, dễ reasoning | Startup rất lớn nếu hàng trăm tests |
| Per class | Cân bằng isolation và chi phí | Context cache/container lifecycle phải khớp |
| Per suite/JVM | Reuse tốt, ít startup | Cần namespace/cleanup và kiểm soát contention |
| Shared external test infrastructure | Startup thấp, có thể scale riêng | Drift, noisy neighbors, ownership và cleanup khó |
| CI shard-local containers | Isolation giữa shards | Nhiều Docker resources và startup trùng |

Docker Testcontainers reuse có thể có behavior cấu hình khác giữa local dev và CI; đừng giả định container reuse mặc định phù hợp với môi trường CI. Testcontainers static `@Container` thường có lifecycle theo test class trong JUnit extension; hãy kiểm tra đúng version/annotation và cách Spring context cache tương tác.

### 11.2. Ví dụ một PostgreSQL Testcontainer phục vụ nhiều tests trong class

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrdersPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void createsOrderUsingRealPostgres() {
        // Gọi repository/service thật và kiểm tra DB.
    }
}
~~~

Đây là khung minh họa cần application beans/migrations tương ứng. Nó không tự chứng minh tests an toàn song song: các methods cùng class vẫn phải dùng dữ liệu riêng và cleanup đúng. Nếu context được reuse bởi class khác sau khi container dừng, cần xử lý lifecycle/cache như phần 10.

### 11.3. Docker startup và image pulls là phần của benchmark

Đo riêng:

- Số containers được tạo/khởi động.
- Thời gian từ start tới ready.
- Peak CPU/RAM/volume disk usage.
- Số Docker image pulls (cold start).
- Startup failures/port conflicts.
- Thời gian cleanup và resource leaks.
- Tỷ lệ tests bị ảnh hưởng khi broker/DB bootstrap chậm.

Một suite có execution nhanh nhưng khởi tạo 30 PostgreSQL containers có thể vừa tốn tài nguyên vừa tăng p95 CI latency. Tối ưu cần xem tổng critical path.

## 12. Thiết kế isolation để song song mà không nhiễm trạng thái

### 12.1. Database fixture isolation

Dùng business key riêng cho mỗi test:

~~~java
String orderId = "it-" + UUID.randomUUID();

jdbc.update(
    "INSERT INTO orders(order_id, state) VALUES (?, ?)",
    orderId, "CREATED"
);

// Assert chỉ dữ liệu thuộc orderId này.
var state = jdbc.queryForObject(
    "SELECT state FROM orders WHERE order_id = ?",
    String.class, orderId
);

// Cleanup đúng owner.
jdbc.update(
    "DELETE FROM orders WHERE order_id = ?",
    orderId
);
~~~

Cần đảm bảo cleanup chạy trong `finally` hoặc `@AfterEach` và thực hiện theo thứ tự foreign keys. Nếu có background consumer còn xử lý event liên quan, phải chờ completion/quiescence hoặc dùng disposable DB để tránh consumer ghi lại sau cleanup.

Tránh `TRUNCATE orders`, `DELETE FROM orders` không có WHERE hoặc reset sequences toàn cục khi những tests khác vẫn chạy.

### 12.2. Kafka fixture isolation

- Test broker/consumer group dùng topic/group ID duy nhất theo scope.
- Event có event ID và aggregate ID riêng.
- Nếu test một application listener với group cố định, cần namespace topic/context hoặc tách Kafka container theo suite; consumer group mới của test probe không tự cô lập application listener.
- Không assert “topic có đúng một record” trên topic chia sẻ mà nhiều tests cùng publish.
- Chờ consumer assignment khi test phụ thuộc readiness; không dùng sleep đoán startup.
- Với retry/DLT, đợi business completion markers chứ không chỉ broker ACK.

### 12.3. Redis/cache và HTTP stub

Dùng Redis key prefix theo run/test hoặc database riêng khi có thể. Không gọi `FLUSHALL` trên Redis dùng chung. Với WireMock/mock HTTP server, nên tạo instance/port/stub mappings riêng cho concurrent tests hoặc dùng request matching theo correlation IDs và tránh reset mappings toàn cục giữa lúc tests khác đang gọi.

### 12.4. Files, ports, System properties và đồng hồ

Dùng `@TempDir` hoặc temp directory riêng, random bound ports và clock abstraction để mỗi test có dữ liệu/timing độc lập. Tránh `System.setProperty`, `TimeZone.setDefault` và static mutable globals khi methods chạy concurrent, hoặc dùng isolation/locking phù hợp. Resource locks chỉ bảo vệ cùng JUnit JVM, không bảo vệ CI shards khác.

### 12.5. Cleanup không thay thế isolation

Ngay cả khi mọi tests cleanup, hai tests cùng dùng order ID cố định vẫn có thể xung đột **trước** cleanup. Đầu tiên phải tạo ownership riêng, sau đó cleanup theo owner. Với workflow bất đồng bộ, ownership tồn tại tới khi tất cả side effects đã hoàn tất hoặc resource bị hủy an toàn.
## 13. Một bài JUnit kiểm tra fixture isolation khi nhiều methods chạy đồng thời

Để đánh giá parallel execution, cần có một nhóm tests được **thiết kế rõ là an toàn khi chạy cùng lúc**. Ví dụ sau dùng PostgreSQL thật qua Spring Boot/Testcontainers và chạy nhiều lần một test đơn giản; mỗi lần tạo `orderId` riêng rồi xóa đúng row sở hữu.

### 13.1. Schema riêng cho bài test

Có thể đưa bảng sau vào test migration của module, chạy **một lần trước khi các tests bắt đầu**, không tạo/xóa schema giữa các tests đang song song:

~~~sql
CREATE TABLE order_test_probe (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

### 13.2. Stress test có dữ liệu riêng

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@Tag("integration")
@SpringBootTest
@Execution(ExecutionMode.CONCURRENT)
class ParallelFixtureIsolationIT {

    @Autowired JdbcTemplate jdbc;

    @RepeatedTest(40)
    void eachExecutionOwnsOnlyItsRows() {
        String id = "it-order-" + UUID.randomUUID();

        try {
            assertThat(jdbc.update(
                """
                INSERT INTO order_test_probe(order_id, state)
                VALUES (?, 'CREATED')
                """,
                id
            )).isEqualTo(1);

            String state = jdbc.queryForObject(
                """
                SELECT state FROM order_test_probe
                WHERE order_id = ?
                """,
                String.class, id
            );
            assertThat(state).isEqualTo("CREATED");

            assertThat(jdbc.update(
                """
                UPDATE order_test_probe SET state = 'PAID'
                WHERE order_id = ?
                """,
                id
            )).isEqualTo(1);

            String updated = jdbc.queryForObject(
                """
                SELECT state FROM order_test_probe
                WHERE order_id = ?
                """,
                String.class, id
            );
            assertThat(updated).isEqualTo("PAID");
        } finally {
            jdbc.update(
                "DELETE FROM order_test_probe WHERE order_id = ?",
                id
            );
        }
    }
}
~~~

Giả định Spring context đã dùng PostgreSQL Testcontainers hoặc database test được cấu hình và migration đã chạy. `@RepeatedTest` không phải benchmark throughput chuẩn (những operations rất ngắn dễ bị overhead framework chi phối), nhưng là bài kiểm tra nhanh để phát hiện contamination khi nhiều test invocations cùng thao tác bảng.

**Giới hạn:** test này chỉ kiểm tra ownership theo `orderId`, chưa xác minh API, Kafka consumer hoặc DB isolation anomaly. Muốn kiểm tra business workflow, phải gọi controller/service thật và assert side effects tương ứng.

### 13.3. Phải đo cả chạy riêng và chạy cùng suite

Một test pass 40 lần trong chính class không chứng minh rằng nó không bị một class khác `TRUNCATE` bảng. Hãy chạy cùng các tests sử dụng chung DataSource, theo nhiều thứ tự và nhiều concurrency levels. Nếu flake chỉ xuất hiện khi ghép với class khác, tìm shared cleanup, static mutable state hoặc background job.

Không dùng thêm `Thread.sleep` để tăng xác suất đụng nhau rồi gọi đó là test deterministic. Có thể dùng barriers/latches trong một stress scenario chuyên biệt để ép một race cụ thể, còn kiểm thử isolation thông thường nên dựa trên resource ownership.

## 14. Đo concurrency thực tế trong một JVM

Giá trị `parallelism=8` không có nghĩa tám tests chạy đồng thời mọi lúc. JUnit có thể chờ locks, các classes có thể serial, hoặc workers đang chờ startup/broker. Nên instrument số tests đang hoạt động.

### 14.1. JUnit Jupiter extension minh họa

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.extension.AfterEachCallback;
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;

public final class ParallelTestProbe
        implements BeforeEachCallback, AfterEachCallback {

    private static final AtomicInteger ACTIVE =
        new AtomicInteger();

    private static final AtomicInteger PEAK =
        new AtomicInteger();

    private static final ConcurrentHashMap<String, Long> START =
        new ConcurrentHashMap<>();

    @Override
    public void beforeEach(ExtensionContext context) {
        START.put(context.getUniqueId(), System.nanoTime());

        int now = ACTIVE.incrementAndGet();
        PEAK.accumulateAndGet(now, Math::max);
    }

    @Override
    public void afterEach(ExtensionContext context) {
        Long started = START.remove(context.getUniqueId());
        int remaining = ACTIVE.decrementAndGet();

        if (started != null) {
            long elapsedMs =
                (System.nanoTime() - started) / 1_000_000;

            System.out.printf(
                "TEST_PROBE id=%s durationMs=%d " +
                "activeAfter=%d peakActive=%d%n",
                context.getUniqueId(),
                elapsedMs,
                remaining,
                PEAK.get()
            );
        }
    }
}
~~~

Áp dụng cho test class:

~~~java
@ExtendWith(ParallelTestProbe.class)
class ParallelDatabaseIT {
    // Test methods...
}
~~~

Đây là **một probe tối giản**:

- Đếm hoạt động trong **cùng JVM**; forks và CI shards khác không chia sẻ static counters.
- Phạm vi đo từ JUnit `BeforeEachCallback` tới `AfterEachCallback`, không bao gồm discovery, Docker startup hoặc toàn pipeline.
- Nếu exception hoặc extension ordering làm callback không đi qua bình thường, cần robust listener/reporter để tránh metric lệch.
- Logging đồng thời có thể lớn và làm thay đổi performance; bật riêng trong benchmark và ghi structured summary thay vì mọi method khi suite rất lớn.
- Không log test data nhạy cảm hoặc credentials.

Nếu cần metric chính xác ở cả JVM/forks, dùng JUnit Platform `TestExecutionListener`/CI reporter, kết hợp PID/process metrics và timestamps đã đồng bộ đủ cho mục tiêu đo.

### 14.2. Thu thập tài nguyên song song với test timestamps

Có thể lấy:

- JVM CPU time, thread count, heap/GC, process RSS, JVM thread dumps khi stalled.
- Docker container CPU, memory peak và block I/O.
- HikariCP active/pending/acquisition latency.
- PostgreSQL sessions/locks/query durations.
- Kafka consumer lag/rebalance/assignment.
- CI agent CPU quota, RAM limit và disk pressure.

Trong dashboard benchmark, căn theo timeline của suite để nhận ra thời điểm p95 tăng tương ứng connection pool exhaustion hoặc container startup storm. Một biểu đồ CPU trung bình của toàn job dễ che peak và deadlock.

## 15. Kiểm tra độ ổn định bằng repeat runs và negative assertions

Một lần pass chưa đủ để kết luận cấu hình parallelism an toàn. Nên đo cả **first-attempt pass rate** qua nhiều runs và kiểu lỗi cụ thể.

### 15.1. Ma trận thử nghiệm

| Tình huống | Cách thực hiện | Assertion |
| --- | --- | --- |
| Method isolation | Nhiều invocations cùng class | Không trùng fixture ID, mỗi row đúng owner |
| Class isolation | Nhiều `@SpringBootTest` classes cùng JVM | Không bị xóa dữ liệu/context sớm |
| Fork isolation | Nhiều JVM forks | Không trùng file path/port/topic hoặc dùng DB global |
| CI shard isolation | Nhiều jobs song song | Không reset tài nguyên shard khác |
| Order dependence | Shuffle/randomize execution order | Mỗi test độc lập với test trước |
| Kafka consumer readiness | Listener startup chậm | Test chờ assignment/processed marker |
| External HTTP stub | Concurrent requests với mappings riêng | Không dùng nhầm response của test khác |
| DB pool saturation | Nhiều requests hơn pool size | Timeout có kiểm soát, không treo vô hạn |
| Restart/rebalance | Consumer chuyển partition owner | Business effect idempotent |
| Container slow startup | Tăng độ trễ readiness | Test chờ đúng readiness signal |
| Failure cleanup | Một test fail giữa transaction | Test khác vẫn không mất fixture |
| Cancellation | CI cancel giữa test | Teardown/containers không để lại resource dài hạn |

### 15.2. “Không có lỗi” cần được đo rõ

Các assertions quan trọng không chỉ là HTTP 200 hay rows đúng. Còn cần kiểm tra:

- Không có duplicate rows trong business table khi event được gửi lại.
- Không có Kafka records bị test khác vô tình consume.
- Không có background consumer ghi dữ liệu sau khi fixture bị cleanup.
- Không có stale static state còn tồn tại sau test trước.
- Không có Hikari connection leak khiến active connections tích lũy qua iterations.
- Không có orphan Testcontainers resources sau job.
- Không có quá trình retry kéo dài mà test vẫn báo xanh.

Các negative assertions phải chọn completion barrier thích hợp. Nếu gửi message async rồi query ngay “không có duplicate”, test có thể kết thúc trước khi duplicate được xử lý. Cần chờ đủ events hoặc consumer checkpoint/barrier rồi mới kiểm tra việc **không xảy ra**.

### 15.3. Phân biệt functional failure và resource failure

| Triệu chứng | Nhóm nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| Sai số lượng business rows | Fixture contamination hoặc thiếu idempotency | IDs, cleanup scope, event IDs |
| HTTP 404 chỉ khi chạy song song | Dữ liệu bị xóa bởi test khác | Trace lifecycle/cleanup |
| Hikari connection timeout | Pool/DB connection saturation | Active/pending, query/lock wait |
| Kafka RebalanceInProgress | Group conflicts hoặc consumer instability | Group/topic/partition ownership |
| Port already in use | Fixed port hoặc stale process | Use random ports, process info |
| OOM kill hoặc exit 137 | Memory quota exceeded | JVM+Docker RSS peak |
| Assertion timeout bất thường | Slow dependency hoặc missing async barrier | Provider health/lag, await predicate |
| Deadlock detected | Transaction lock order/race | PostgreSQL lock graph, SQL ordering |
| Mockito verification mismatch | Shared mock instance/counter | Test scope, Spring context |
| Chỉ lỗi khi run suite, không khi run riêng | Cross-test state/shared resources | Pairwise isolation test, fixtures |

Không “sửa” một functional race bằng cách tăng mọi timeouts. Timeout tăng chỉ hợp lý khi business assertion đúng nhưng latency budget thiếu và có dữ liệu chứng minh.

## 16. Tối ưu critical path thay vì chỉ tăng threads

Khi bộ tests có nhiều độ dài khác nhau, tổng wall-clock thường bị giới hạn bởi **test chậm nhất và những test phải tuần tự**.

Giả sử có 12 tests: hai tests mất 90 giây, mười tests mất 8 giây. Bốn workers không thể xuống dưới 90 giây nếu hai tests dài không được tách hoặc tối ưu, dù thêm workers. Những bài rất ngắn có thể được xếp ở worker khác, nhưng hai long-running tests vẫn giữ critical path.

### 16.1. Các hướng tối ưu theo bottleneck

| Bottleneck | Điều chỉnh phù hợp hơn |
| --- | --- |
| Container startup lặp quá nhiều | Reuse lifecycle đúng phạm vi + context cache |
| Một số tests cực chậm | Split scenario hoặc thay setup nặng, profiling |
| DB lock contention | Cô lập fixture key, giảm global transaction |
| Kafka partition bottleneck | Chọn partition topology cho test, không giả định consumer threads giúp |
| Connection pool exhaustion | Giảm concurrency hoặc tune pool/DB có cơ sở |
| JVM memory pressure | Giảm forks, heap/GC tuning, chia shards khác agents |
| Slow external stub | Per-test stub instance hoặc optimize matcher |
| Too many `@DirtiesContext` | Giảm unique contexts, kiểm soát lifecycle |
| Test order coupling | Loại bỏ shared state thay vì tăng retries |
| CI queue dài | Tối ưu phân phối jobs/agents, không chỉ execution time |

### 16.2. Parallelization không cải thiện mọi bước

Nếu total pipeline = 2 phút build + 1 phút startup + 4 phút test + 1 phút reporting, dù giảm phần test xuống 2 phút, tổng chỉ từ 8 phút xuống 6 phút — speedup pipeline \(8/6\approx1.33\), không phải 2. Phân biệt rõ “test execution speedup” với “developer feedback speedup”.

### 16.3. Đổi kiến trúc test trước khi tăng tài nguyên

Nếu một nhóm tests dùng full `@SpringBootTest` chỉ để kiểm tra query repository, có thể tách một test slice phù hợp vẫn giữ DB thật. Nếu một test cần Kafka, hãy giữ broker thật; đừng mock Kafka khi bài đang kiểm tra delivery/rebalance. Giảm scope là một lựa chọn kiến trúc test, không có nghĩa hạ độ trung thực của ranh giới đang cần xác minh.

## 17. CI sharding và scheduling: nhanh hơn có thể tốn nhiều hơn

Sharding là chia suite thành nhiều nhóm độc lập và chạy trên các agents/jobs khác nhau. Nó có thể giảm critical path nhưng làm tăng số môi trường khởi tạo.

### 17.1. Sharding đều số lượng tests là chưa đủ

Ví dụ:

- Shard A có 100 tests web, mỗi test 0,1 giây.
- Shard B có 10 tests Kafka, mỗi test 25 giây.
- Dù B ít tests hơn, B chiếm critical path.

Có thể cân bằng shards theo **historical duration** và phụ thuộc setup, không chỉ test count. Cần lưu ý duration thay đổi theo hạ tầng, context cache và ordering; phân phối test classes có thể tốt hơn phân phối test methods vì giữ lại context reuse.

### 17.2. Tài nguyên tính theo số agents

Nếu bốn CI agents mỗi agent tạo PostgreSQL và Kafka container riêng, tổng số containers và storage I/O tăng so với một agent. Đo cả:

- Critical path và thời gian developer nhận kết quả.
- Agent-minutes, CPU-minutes, Docker startup.
- Tổng băng thông artifact/cache.
- Xác suất một shard flake và làm pipeline đỏ.
- Thời gian rerun shard thất bại.
- Hậu quả khi một agent bị noisy neighbor.

Không kết luận “sharding giảm 50% thời gian nên chi phí cũng giảm 50%”. Có thể ngược lại.

### 17.3. Ranh giới ownership giữa shards

Mỗi shard phải có namespace khác nhau nếu dùng chung infrastructure. Dùng run/shard ID để tạo tenant, schema, topic, consumer group, Redis prefix và temporary path. Test reports/coverage phải được merge mà không ghi đè. Không dùng một cleanup job xóa cả cluster test chung khi các shards khác đang chạy.

## 18. Điều chỉnh HikariCP, PostgreSQL và Kafka theo dữ liệu thực

### 18.1. Pool size không được chọn chỉ bằng số JUnit threads

Một test có bốn JUnit threads không có nghĩa `maximumPoolSize=4` luôn đủ: application web threads, Kafka listeners, async tasks và migrations cũng dùng connections. Ngược lại tăng pool lên 50 khi DB chỉ cho 60 connections và có nhiều contexts là nguy cơ saturation.

Nên theo dõi:

- Hikari `active`, `idle`, `pending`, `acquisition latency`.
- PostgreSQL active sessions, max connections, lock waits, deadlocks.
- Transaction duration và query p95.
- Số contexts/forks thực dùng mỗi pool.
- Số connections cần dự phòng cho migrations/monitoring.

### 18.2. Kafka concurrency không vượt giới hạn partition một cách hữu ích

Một listener container group có `concurrency=8` nhưng topic chỉ có hai partitions thì chỉ hai consumers có partitions để xử lý trong group; consumers còn lại không nhận phần việc thực sự. Tăng concurrency lên 16 không nhân throughput broker processing đối với topic đó. Nếu tạo topic mới nhiều partitions cho test, cần kiểm tra contract key/ordering; đừng thay production topology chỉ để benchmark.

### 18.3. Để ý contention giữa consumer background và tests

Một test có thể dùng Kafka thật, nhưng trong khi JUnit tăng parallelism, nhiều listeners cùng đọc/write DB và tạo thêm thread pools. CPU/memory đo ở process test JVM chưa đủ khi app chạy như service container riêng; phải cộng tài nguyên Docker dependencies và service processes.

### 18.4. Tuning phải có giới hạn để rollback

Lưu profile cấu hình trước thay đổi, metrics baseline và một ngưỡng roll back. Nếu tăng pool/parallelism làm deadlocks, connection waits hoặc CI failures tăng, quay về profile cũ thay vì bù bằng tăng mọi timeout. Các tests reliability nên có khả năng chạy bằng profile tuần tự để điều tra.
## 19. Ma trận đánh giá: một cấu hình chỉ “đạt” khi cả ba trục chấp nhận được

Khi ra quyết định bật parallel integration tests, hãy dùng ma trận với **điều kiện bắt buộc**, thay vì chỉ chọn cấu hình có thời gian chạy thấp nhất.

| Nhóm | Metric | Cách lấy số liệu | Tiêu chí gợi ý |
| --- | --- | --- | --- |
| Tốc độ | Suite execution median | Timestamps của test task | Giảm đáng kể so với baseline |
| Tốc độ | Suite execution p95 | Phân phối nhiều runs | Không tăng tail latency quá mức |
| Tốc độ | End-to-end pipeline time | CI workflow start → finish | Có lợi ở critical path |
| Tốc độ | Speedup/efficiency | Baseline và parallel durations | Lợi ích biên còn hợp lý |
| Tài nguyên | Peak process + container RAM | JVM/host/Docker metrics | Có headroom so với hard limit |
| Tài nguyên | CPU saturation | Host/quota metrics | Không gây starvation kéo dài |
| Tài nguyên | DB active/pending connections | HikariCP + PostgreSQL | Không thường xuyên pool exhaustion |
| Tài nguyên | DB lock wait/deadlock | PostgreSQL metrics | Không tăng anomaly do shared fixtures |
| Tài nguyên | Kafka consumer lag/rebalance | Broker/client metrics | Không có churn bất thường |
| Tài nguyên | Container startup count/time | Testcontainers/Docker logs | Không nhân startup quá mức |
| Độ ổn định | First-attempt pass rate | Raw test results | Không giảm so với baseline |
| Độ ổn định | Flake incidents per N runs | Rerun classification | Không phát sinh shared state race |
| Độ ổn định | Infra errors/timeouts | Logs, exit codes | Không vượt operational budget |
| Độ ổn định | Reproducibility | Rerun cùng seed/commit | Có bằng chứng và tái hiện được |
| Độ ổn định | Test independence | Run riêng, shuffle, full suite | Không phụ thuộc thứ tự |

Các ngưỡng cần xuất phát từ SLA CI, capacity và mức rủi ro của dự án. Ví dụ “p95 không tăng trên 10%” chỉ có ý nghĩa nếu baseline có đủ số lần đo và quy trình thống kê được định nghĩa.

### 19.1. Không dùng trung bình đơn thuần cho phân phối có đuôi dài

Suite durations thường bị ảnh hưởng bởi cold Docker starts, GC, Kafka rebalance và noisy neighbors. Trung bình có thể bị kéo mạnh bởi một lần outage. Median giúp mô tả run điển hình, còn p95 giúp đo trải nghiệm run chậm và độ tin cậy. Nên báo cả hai cùng min/max, sample count và những incident được phân loại.

### 19.2. Không trộn lỗi infrastructure và lỗi nghiệp vụ

Một run đỏ vì DB không sẵn sàng khác một run đỏ vì order projection ghi sai. Cả hai làm giảm CI usefulness, nhưng biện pháp xử lý khác nhau:

- Infra: Docker host, resource quotas, database readiness, network.
- Fixture: shared rows, static mocks, cleanup races, topic/group collisions.
- Application: transactional bug, data race, idempotency failure.
- Test design: assertion quá sớm, timeout không dựa trên completion signal.

Nên giữ raw results và phân loại root cause; không âm thầm loại mọi failure khỏi mẫu benchmark.

## 20. Case study: chọn bốn workers thay vì tám dù tám có median nhanh hơn

Giả sử một đội đo cùng 500 integration tests trên cùng loại CI agent (4 vCPU, giới hạn 8 GiB RAM), chạy nhiều iterations, pin Docker images và ghi tất cả failures. Số liệu dưới đây **hoàn toàn minh họa**, không phải benchmark chung của JUnit/Testcontainers.

| JUnit workers | Median suite | p95 suite | Peak RAM | Flake/infra failed runs |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 720 s | 760 s | 2,1 GiB | 0,2% |
| 2 | 430 s | 470 s | 3,0 GiB | 0,3% |
| 4 | 285 s | 320 s | 4,5 GiB | 0,5% |
| 8 | 240 s | 610 s | 7,9 GiB | 5,0% |
| 12 | 270 s | 850 s | Hơn 8 GiB | 11,0% |

### 20.1. Tính speedup và efficiency

Dùng baseline tuần tự 720 giây:

| Workers | Speedup theo median | Efficiency |
| ---: | ---: | ---: |
| 1 | 1,00 | 100% |
| 2 | 1,67 | 83,7% |
| 4 | 2,53 | 63,2% |
| 8 | 3,00 | 37,5% |
| 12 | 2,67 | 22,2% |

Với tám workers, median 240 giây nhanh hơn bốn workers khoảng 45 giây. Nhưng peak RAM gần chạm hard limit, p95 tệ hơn nhiều và tỷ lệ run thất bại do flake/infra cao hơn khoảng mười lần. Vì vậy, **bốn workers là lựa chọn hợp lý hơn trong ví dụ này**, nếu ưu tiên độ ổn định và tail latency.

Không thể suy ra “bốn workers luôn tối ưu cho Spring Boot”. Trên agent 16 vCPU/32 GiB, topology khác hoặc suite có tests độc lập, điểm tốt nhất có thể khác hoàn toàn.

### 20.2. Phân tích nguyên nhân trước khi mua thêm tài nguyên

Các quan sát giả định:

- Ở tám workers, Hikari pending connections tăng vào lúc peak.
- PostgreSQL có nhiều queries chờ cùng một fixture row.
- Kafka listener tests cạnh tranh một topic/group trong cùng context.
- Docker container startup p95 tăng do CPU/RAM pressure.

Biện pháp nên thử theo thứ tự:

1. Cô lập fixture rows, topic/group và loại bỏ global cleanup.
2. Giảm duplicate Spring contexts và kiểm soát container lifecycle.
3. Đo lại với bốn workers trên cùng workload.
4. Sau khi tests ổn định, mới thử tăng DB pool/agent resources nếu bottleneck vẫn là capacity.
5. Đo lại median, p95 và failures; không kết luận theo một run.

Tăng `maximumPoolSize` ngay khi mọi tests đang update cùng một order ID chỉ làm nhiều requests tới DB lock hơn, không giải quyết contamination.

### 20.3. Ước lượng thời gian đến một run xanh đáng tin

Nếu mỗi lần chạy cả pipeline độc lập có xác suất fail vì flake là \(q\), và phải rerun toàn pipeline tới khi pass, số lần chạy kỳ vọng trong mô hình đơn giản là:

\[
E[\text{runs}]=\frac{1}{1-q}
\]

Với \(q=0.05\), trung bình khoảng 1,053 runs; với \(q=0.005\), khoảng 1,005 runs. Đó mới chỉ là thời gian chạy lại: chưa kể queue, triage và mất niềm tin vào CI. Công thức giả định xác suất fail giống nhau giữa reruns và bỏ qua correlation của failures; không dùng nó để dự đoán chính xác hệ thống có lỗi hạ tầng kéo dài.

Quan trọng hơn, một flaky failure có thể che một regression thật, khiến engineer rerun đến khi xanh mà không tìm root cause. Vì vậy quality metric không thể bị thay thế bằng một expected-time model.

## 21. Chẩn đoán suite song song chậm hoặc flaky bằng một quy trình cố định

Khi một cấu hình parallelism mới gây sự cố, điều tra theo thứ tự để tách **capacity bottleneck** và **test isolation bug**.

~~~mermaid
flowchart TD
    START["Parallel run chậm/flaky"] --> Q1{"Có resource saturation?"}
    Q1 -->|"Có"| CAP["Đo CPU/RAM/DB connections/locks"]
    CAP --> ACT1["Giảm concurrency hoặc sửa bottleneck"]
    Q1 -->|"Không rõ"| Q2{"Lỗi biến mất khi chạy serial?"}
    Q2 -->|"Có"| ISO["So shared fixtures, static state, topics, mocks"]
    ISO --> ACT2["Cô lập ownership hoặc resource lock"]
    Q2 -->|"Không"| Q3{"Lỗi là async readiness?"}
    Q3 -->|"Có"| WAIT["Dùng assignment/completion barrier"]
    Q3 -->|"Không"| TRACE["Trace application invariant và DB state"]
    ACT1 --> RERUN["Rerun cùng workload và đo lại"]
    ACT2 --> RERUN
    WAIT --> RERUN
    TRACE --> RERUN
~~~

### 21.1. Bước 1: giữ nguyên evidence

Lưu:

- Commit SHA, test class/method và test order/seed.
- JUnit workers, JVM forks, CI shards và agent resource quotas.
- Docker/Testcontainers image versions và startup duration.
- Full exception/root cause, Hikari pending, PostgreSQL locks.
- Kafka topic/partition/group/offset nếu có messaging.
- Fixture IDs và correlation IDs không nhạy cảm.
- Suite duration p50/p95 và failed-attempt count.

Không xóa logs của run fail rồi yêu cầu engineer “chạy lại xem sao”; rất có thể lần sau race không xuất hiện.

### 21.2. Bước 2: chọn phép thử phân biệt nguyên nhân

| Giả thuyết | Phép thử có thể phân biệt |
| --- | --- |
| Shared fixture row | Tạo unique IDs + cleanup theo owner, rerun parallel |
| Global mock reset | Tách HTTP stub instance/mappings, rerun |
| DB pool exhaustion | Giảm workers giữ workload; quan sát pending connections |
| DB lock contention | Query lock waits, dùng per-test rows, rerun |
| Kafka group collision | Namespace group/topic theo suite, chờ assignment |
| Stale Spring context | Đồng bộ container lifetime và context cache |
| Test assert quá sớm | Chờ processed marker/watermark thay sleep |
| Memory pressure | Giảm forks, đo RSS/GC/container memory |
| Docker startup storm | Pin images, điều phối startup/reuse có kiểm soát |
| Actual application race | Dùng latches và transactions để tạo interleaving có chủ đích |

### 21.3. Bước 3: đo lại trên profile cũ và mới

Thay đổi một điều kiện, rerun nhiều lần. Báo kết quả cả run tốt và xấu, kèm flake rate. Nếu không thể tái hiện ổn định, giữ theo dõi bằng reliability suite/nightly và chưa tăng parallelism tiếp. Một thay đổi “đã giảm timeout” không đủ nếu cùng lúc làm resource pressure tệ hơn.

## 22. Bài tập thực hành: lập kế hoạch parallel integration tests cho một hệ thống order

Bạn đang sở hữu một module kiểm thử tích hợp có:

- 120 API tests dùng `@SpringBootTest` và WebTestClient.
- 80 repository/service tests dùng PostgreSQL Testcontainers.
- 40 Kafka consumer tests dùng Kafka + PostgreSQL.
- 20 external HTTP tests dùng WireMock.
- 10 end-to-end workflow tests đi qua API → DB → Kafka → projection.

Máy CI có 4 vCPU, RAM 8 GiB. Một lần chạy tuần tự mất 14 phút. PostgreSQL `max_connections=100`. Một số tests đang dùng cùng order ID `IT-ORDER-1`, có `@AfterEach` xóa toàn bộ bảng và vài Kafka tests dùng cùng consumer group.

### 22.1. Nhiệm vụ

1. Vẽ các tầng concurrency: JUnit threads, JVM forks, CI shards, app workers và DB/Kafka resources.
2. Đề xuất một baseline tuần tự có metrics và log metadata đầy đủ.
3. Chỉ rõ ba nguyên nhân không an toàn khi bật parallel ngay lập tức.
4. Thiết kế unique fixture IDs và cleanup theo owner.
5. Tách Kafka topic/group namespace cho test-probe và application listener.
6. Chọn một Testcontainers lifecycle strategy và giải thích trade-off với Spring context cache.
7. Thiết lập JUnit profile 1, 2, 4 và 8 workers; giữ các biến khác cố định.
8. Ước lượng upper bound DB connections từ forks × contexts × Hikari pool size.
9. Thiết kế benchmark gồm median, p95, CPU/RAM, DB pending connections và first-attempt fail rate.
10. Viết test JUnit kiểm tra 40 lần insert/update/delete với IDs riêng trong concurrent mode.
11. Tạo một negative assertion cho consumer duplicate sau khi chờ completion marker.
12. Tạo bảng quyết định khi 8 workers nhanh hơn ở median nhưng tăng p95/flake.
13. Đề xuất tiêu chí rollback khi resource peak vượt budget.
14. Tách test suite chạy mỗi PR với suite soak/repeat nightly.

### 22.2. Gợi ý lời giải

| Vấn đề | Cách giải phù hợp |
| --- | --- |
| Fixed order ID | Thay bằng `UUID`/run-scoped ID |
| Global TRUNCATE | Cleanup theo owner; DB disposable khi cần |
| Kafka group trùng | Group/topic per test scope, hoặc cluster riêng |
| Speedup | So median `T1/TN` và efficiency `S/N` |
| RAM peak | Cộng JVM + containers + service processes |
| DB connections | Bound từ contexts/pools/forks; đo pending thực |
| Flaky async | Chờ listener assignment và processed state |
| Long-lived Spring contexts | Pin container lifetime hoặc invalidate context đúng |
| Slow Kafka workflow | Đo broker/DB bottleneck, không chỉ tăng threads |
| Resource locks | Giải pháp tạm cho shared JVM state; không cross-fork |
| Sharding | Balance theo duration/dependency startup |
| Kết luận | Chọn profile có độ ổn định và tail latency chấp nhận được |

### 22.3. Câu hỏi suy luận

**A.** Bật tám JUnit threads mà suite gần như không nhanh hơn; CPU chỉ 40%. Có nên tăng lên 16?

Chưa. CPU thấp có thể vì tests chờ DB connections, locks, network hoặc Kafka partitions. Trước hết đo thời gian chờ và topology. Tăng 16 có thể chỉ tăng contention.

**B.** Một class fail khi parallel, pass khi serial. Đặt `@ResourceLock` thì suite xanh. Đã sửa được bug chưa?

Chưa chắc. Resource lock chỉ serialize một phạm vi thực thi trong JVM. Shared fixture, global cleanup hoặc application race vẫn tồn tại; lock không bảo vệ JVM forks hay CI shards khác. Xác định root cause trước khi coi bug đã được sửa.

**C.** Tám workers giúp median từ 7 xuống 4 phút nhưng làm first-attempt fail rate tăng từ 0,5% lên 10%. Có phải tối ưu thành công?

Không đủ. Cần tính p95, reruns, chi phí triage và tính đáng tin của kết quả. Có thể chọn ít workers hơn hoặc sửa isolation/resource bottleneck trước khi tăng.

## 23. Checklist review trước khi tăng concurrency trên CI

- [ ] Xác định workload cố định và baseline tuần tự.
- [ ] Phân biệt JUnit workers, JVM forks, CI shards và application background concurrency.
- [ ] Đo suite execution time lẫn end-to-end pipeline time.
- [ ] Báo median, p95, số runs và cold/warm conditions.
- [ ] Tính speedup và parallel efficiency theo workload giống nhau.
- [ ] Không đánh giá chỉ từ run nhanh nhất.
- [ ] Theo dõi peak JVM/container RSS và CPU quota.
- [ ] Theo dõi Docker startup, disk I/O và network contention.
- [ ] Ước lượng DB connection upper bound từ forks × contexts × pool sizes.
- [ ] Theo dõi Hikari pending/acquisition và PostgreSQL locks/deadlocks.
- [ ] Xác minh Kafka partitions/concurrency và group ownership.
- [ ] Mỗi test có fixture ID riêng, cleanup theo owner.
- [ ] Không dùng global TRUNCATE/reset mocks/topics trong tests concurrent.
- [ ] Topic, group, Redis prefix, port, temp path có scope rõ.
- [ ] Testcontainers lifecycle khớp Spring TestContext cache.
- [ ] `@DirtiesContext` được dùng có chủ đích, không làm đóng dependency còn cần dùng.
- [ ] `@ResourceLock` không bị nhầm là distributed lock.
- [ ] Async assertions dùng completion/watermark và deadline, không sleep cố định.
- [ ] First-attempt pass rate được báo riêng pass-after-retry.
- [ ] Có repeat runs, random order và failure classification.
- [ ] Có kiểm tra test chạy độc lập lẫn khi ghép toàn suite.
- [ ] Không để CI shard này cleanup dữ liệu shard khác.
- [ ] CI budget xét agent-minutes, p95 latency và rerun cost.
- [ ] Chọn concurrency theo lợi ích biên và headroom, không theo số cores đơn thuần.
- [ ] Có profile tuần tự để debug và rollback plan nếu parallelism gây lỗi.
- [ ] Test reports/metrics có metadata để tái hiện mà không log secrets.

## 24. Kết luận: chọn mức song song theo “nhanh, vừa đủ tài nguyên, đáng tin”

Parallel integration tests đem lại giá trị khi giảm **thời gian nhận kết quả đáng tin**, không chỉ giảm tổng thời gian CPU trên giấy. Tốc độ cần được đo bằng wall-clock, p95, speedup và critical path. Tài nguyên cần được đo bằng CPU/RAM, container startup, database connections/locks, Kafka partitions và network I/O. Độ ổn định cần được đo bằng first-attempt pass rate, flake rate, timeouts, isolation bugs và chi phí rerun.

Chiến lược thực tế là **cô lập dữ liệu trước, đo baseline, tăng concurrency từng bước, quan sát cả ba trục và rollback khi vượt budget**. JUnit/Spring TestContext/Testcontainers cung cấp cơ chế tổ chức song song, nhưng chúng không tự loại bỏ shared state races hoặc biến một nguồn DB/Kafka chung thành tài nguyên vô hạn. Một suite integration test tốt phải **chạy đúng khi đứng riêng, đúng khi chạy cùng toàn suite, có thể tái hiện khi fail và ổn định khi CI bị giới hạn tài nguyên**.
