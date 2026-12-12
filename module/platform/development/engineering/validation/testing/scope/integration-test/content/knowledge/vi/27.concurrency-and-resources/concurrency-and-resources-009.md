# Giới hạn mục tiêu của integration test so với kiểm thử tải

> **Chương:** Đồng thời và tài nguyên  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. **Phân định rõ mục tiêu:** integration test xác minh tương tác và bất biến nghiệp vụ qua các boundary; load test đo năng lực hệ thống trong một workload xác định.
2. Phân biệt integration, contract, end-to-end, smoke performance, benchmark, load, stress, spike, soak/endurance và capacity test; không dùng chung một tiêu chí pass/fail cho mọi loại.
3. Giải thích vì sao **hai request cạnh tranh một suất** có thể chứng minh atomicity/idempotency nhưng **không** chứng minh hệ thống đáp ứng 500 RPS, p95 latency hoặc vận hành bền vững nhiều giờ.
4. Thiết kế JUnit/Spring Boot/Testcontainers để quan sát **HTTP thật, commit DB thật, transaction thật, Kafka/proxy thật khi cần** và có kết quả deterministic, không ràng buộc vào thời gian chạy theo máy CI.
5. Dùng controlled concurrency để kiểm invariant (không oversell, một effect cho một requestId), không biến mọi integration test thành mini load test.
6. Chọn các chỉ số của load test: throughput, concurrency, latency distribution, error budget, saturation, connection pool, CPU/GC, DB locks và messaging lag.
7. Viết performance acceptance criteria với **workload, môi trường, thời gian, warm-up, baseline, đo đạc, phân loại lỗi và mức tin cậy** rõ ràng.
8. Giải thích các bẫy: p95 từ vài mẫu, `Thread.sleep` thay load generator, phối trộn fault injection với capacity, hardware CI không ổn định, coordinated omission và shared data làm nhiễu.
9. Đề xuất quy trình CI/CD phân tầng: integration test nhanh khi pull request; performance smoke/baseline trong môi trường kiểm soát; load/soak/stress theo lịch hoặc trước release.
10. Trình bày báo cáo trung thực: điều **đã chứng minh**, điều **chưa chứng minh**, hạn chế môi trường và công việc kiểm thử cần chuyển cho đội performance/reliability.

## 1. Câu hỏi “hai request chạy cùng lúc” thuộc loại test nào?

Giả sử một dịch vụ Enrollment API nhận đăng ký vào lớp còn đúng **một suất**. Hai học viên A/B cùng gửi HTTP request:

```text
POST /courses/{courseId}/enrollments

Request A: requestId=KA, learner=A
Request B: requestId=KB, learner=B
KA != KB

Database before:
  course_capacity.remaining = 1
  enrollments for course = 0
```

Một **integration test về đồng thời** muốn chứng minh:

- Cả hai request được xử lý qua Spring HTTP controller/service và PostgreSQL thật.
- Trong hai kết quả, chỉ một `201 Created`, còn lại `409 Conflict` theo hợp đồng.
- Sau transaction commit: `remaining=0` và **đúng một enrollment**.
- Request thua không để lại enrollment/outbox event.
- Nếu retry **cùng requestId** sau khi response bị mất, idempotency policy không tạo enrollment thứ hai.
- Các lỗi DB/collision được map thành response hợp lệ, không phải success giả.

Không cần hàng nghìn requests để chứng minh các bất biến này. Điều quan trọng là **tạo điều kiện cạnh tranh đúng resource** và kiểm dữ liệu sau commit.

Một **load test** đặt câu hỏi khác:

- Ở 100, 500 hoặc 1.000 requests/giây, p50/p95/p99 latency ra sao?
- Tỷ lệ thành công/lỗi thế nào khi phần lớn requests là enrollment hợp lệ, còn một phần cố ghi vào lớp đầy?
- Hikari connection pool, PostgreSQL CPU, row locks, Tomcat worker threads và Kafka outbox backlog có bão hòa không?
- Sau 15–30 phút, throughput có giữ ổn định, heap/GC và queue có tăng liên tục không?
- Khi số lượng học viên/khóa học gấp 10 lần, truy vấn/index có suy giảm?
- Hệ thống chịu được spike rồi phục hồi nhanh đến đâu?

**Một integration test xanh không phải giấy chứng nhận về hiệu năng. Một load test đạt throughput cũng không tự chứng minh không có race hoặc mất business event.** Hai nhóm kiểm thử bổ sung nhau.

## 2. Định nghĩa phạm vi: mục tiêu, đầu vào, oracle, kết luận

| Tiêu chí | Integration test | Load/performance test |
| --- | --- | --- |
| **Mục tiêu chính** | Kiểm chứng các thành phần tương tác đúng | Đánh giá hệ thống trong workload và điều kiện tài nguyên xác định |
| **Phạm vi** | API ↔ service ↔ PostgreSQL ↔ Kafka/provider khi cần | End-to-end/critical path dưới concurrency, request mix và thời gian |
| **Đầu vào** | Fixture nhỏ, kiểm soát chính xác, request IDs riêng | Workload model có distribution, arrival rate, duration, dữ liệu đủ lớn |
| **Concurrency** | Có thể dùng hai hoặc vài requests để ép race | Dùng nhiều virtual users/arrival rate theo mục tiêu |
| **Oracle** | Response, committed state, invariant, event payload, idempotency | Throughput, latency percentile, errors, saturation, stability, recovery |
| **Tính quyết định** | Kỳ vọng deterministic theo contract | Kết quả là phân phối thống kê, cần baseline và mức dao động |
| **Thời gian chạy** | Thường ngắn, ưu tiên mỗi PR | Có warm-up, steady state, spike/soak theo kịch bản |
| **Môi trường** | Testcontainers, dynamic ports, fixture cô lập | Tài nguyên được kiểm soát, topology/replicas gần mục tiêu |
| **Loại lỗi phát hiện** | Rollback sai, API mapping sai, consumer duplicate, event lost | Bottleneck, tail latency, saturation, throughput collapse, memory leak |
| **Giới hạn kết luận** | Không suy ra capacity production | Không suy ra mọi business invariant nếu thiếu semantic assertion |

### 2.1. Ví dụ về câu hỏi đúng loại test

| Câu hỏi | Test nên ưu tiên | Vì sao |
| --- | --- | --- |
| “Một order đã commit có outbox record tương ứng?” | Integration | Atomicity giữa hai SQL writes |
| “Hai requests tranh suất cuối có oversell không?” | Concurrent integration | Bất biến dưới một lịch tương tranh cụ thể |
| “Retry Kafka event có tạo hai invoice không?” | Integration + redelivery test | Inbox/business idempotency |
| “API có giữ p95 dưới 300 ms ở 200 RPS?” | Load test | Cần nhiều observations và workload |
| “Bản build có query chậm bất thường so với baseline?” | Performance regression/smoke | Cần môi trường/baseline ổn định |
| “Hệ thống sống sau spike từ 50 lên 800 RPS?” | Spike/stress | Recovery, queues và autoscaling |
| “Chạy 8 giờ có tăng heap liên tục?” | Soak/endurance | Memory/resource leak theo thời gian |
| “Một hàm JSON serialization nhanh hơn phiên bản cũ?” | Microbenchmark/JMH | Tránh đo cả network/container khi cần riêng CPU code |
| “Hệ thống có xử lý 10 triệu bản ghi migration trong SLA?” | Data-volume performance test | Quy mô dữ liệu và query plan |
| “Ứng dụng phục hồi sau PostgreSQL restart?” | Resilience integration/chaos | Fault boundary và recovery có kiểm soát |

### 2.2. Đừng đánh đồng “concurrent test” với “load test”

Concurrent test chỉ nói rằng **ít nhất hai hoạt động overlap ở một điểm được quan sát**. Load test phải có mô hình tải, ví dụ:

```text
Steady state: 200 arrival requests/second
Duration: 15 minutes + warm-up
Mix:
    80% create enrollment (course has capacity)
    15% list/lookup enrollment
     5% expected conflict on full courses
Traffic distribution:
    courses follow skewed popularity distribution
Environment:
    two application replicas, one PostgreSQL instance,
    same deployed config as baseline
Measurements:
    p50/p95/p99, achieved RPS, error rate by category,
    CPU/GC, Hikari pool, DB locks, Kafka lag
```

Đây là **workload minh họa**, không phải SLO bắt buộc hoặc ngưỡng chung cho mọi sản phẩm.

## 3. Hệ phân loại kiểm thử liên quan

### 3.1. Từ integration đến các dạng performance

| Loại | Câu hỏi chính | Tín hiệu thành công | Tránh suy luận |
| --- | --- | --- | --- |
| Component/service test | Logic của một service/adapter đúng? | Assertions của module | Không bảo đảm network/DB thật |
| Contract test | Producer và consumer có cùng API/schema expectations? | Schema/examples/compatibility | Không chứng minh provider performance |
| Integration test | Các boundary giao tiếp và commit đúng? | Durable state + contract outcomes | Không suy ra max throughput |
| End-to-end test | Luồng qua nhiều dịch vụ hoàn thành? | Business final state | Không mặc nhiên có load |
| Concurrency integration | Bất biến tồn tại khi requests overlap? | Không race/duplicate/oversell | Không suy ra 1.000 concurrent users |
| Performance smoke | Có regressions quá lớn với workload nhỏ? | Kết quả so baseline, ngưỡng rộng | Không xác định production capacity |
| Load test | Có đáp ứng tải kỳ vọng? | SLO trong steady workload | Không kiểm mọi failure window |
| Stress test | Điểm suy giảm khi vượt thiết kế ở đâu? | Graceful degradation, không corrupt dữ liệu | Không mong mọi request vẫn thành công |
| Spike test | Tải tăng/giảm đột biến xử lý thế nào? | Queue, backpressure, recovery time | Không giống steady RPS |
| Soak/endurance | Chạy lâu có leak/chậm dần không? | Stable memory/throughput/error over time | Không thay peak test |
| Capacity/scalability | Scale replicas/data cải thiện ra sao? | Throughput/latency theo tài nguyên | Không tuyến tính mặc định |
| Chaos/resilience | Dependency gặp sự cố có phục hồi? | Recovery/invariants theo fault | Không giống load test nếu fault dưới tải nhỏ |

### 3.2. Có thể kết hợp nhưng phải tách tiêu chí

Một **load test có semantic checks** có thể đồng thời kiểm error responses, không duplicate payments và invariant DB sau workload. Điều này hữu ích, nhưng phải thiết kế:

- Load generator không dùng một requestId cho mọi virtual users.
- Không quét toàn bộ DB giữa từng request làm biến đổi performance profile.
- Hậu kiểm business invariant thực hiện theo batch/correlation sau khi workload ngừng.
- Đủ thời gian cho eventual consistency/outbox/consumer theo SLA.
- Chỉ tính **unexpected errors** trong error budget; `409` do lớp đã đầy có thể là expected business response, không phải hạ tầng hỏng.
- Nếu workload cố tạo conflict/lock contention, cần phân biệt đó là mục tiêu stress “hot key” hay phân phối thực tế.

Một PR integration test cũng có thể ghi duration metric, nhưng **giá trị duration đó không biến nó thành load test**.

## 4. Những thứ integration test cần chứng minh rất rõ

### 4.1. Boundary thật và input được kiểm soát

Một integration test tốt thường có:

- Spring context thật, MVC/WebFlux stack đúng scope.
- PostgreSQL/MySQL/Redis/Kafka thật qua Testcontainers khi cần đúng engine/protocol.
- Migration/schema/transaction/connection pool thật theo cấu hình test.
- Fixture nhỏ, synthetic, có business key và correlation IDs riêng.
- Dependencies ngoài ứng dụng có thể là WireMock hoặc sandbox khi test HTTP contract/failure.
- Assertions ở hai phía của ranh giới: request/response và durable state.
- Cleanup chỉ dữ liệu test sở hữu, tránh `TRUNCATE` DB shared.
- Awaitility/barrier có timeout thay `Thread.sleep`.
- Không false-green do test mock đúng thứ cần test.

### 4.2. Integration test concurrency: oracle có thể quyết định

Với tài nguyên `course_capacity.remaining=1`, hai transactions cùng gọi một atomic conditional update:

```sql
UPDATE course_capacity
SET remaining = remaining - 1
WHERE course_id = ?
  AND remaining > 0;
```

PostgreSQL bảo vệ row-level update và kiểm điều kiện tương ứng trong `READ COMMITTED` sau khi xử lý concurrent update. Với hai business intents khác nhau, một update có row count 1, còn update kia row count 0 khi capacity đã hết.

Trong **cùng transaction** với update, service cần tạo enrollment và nếu có messaging thì tạo outbox row. Nếu insert fail, decrement phải rollback. Test có thể assert chính xác count và state sau commit mà không cần đo throughput.

### 4.3. Không dùng latency để chứng minh tính đúng

Sai:

```java
long started = System.currentTimeMillis();
var response = http.postForEntity("/enrollments", command, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
assertThat(System.currentTimeMillis() - started)
    .isLessThan(100); // Giả định performance benchmark trên CI.
```

Đoạn test có thể fail vì Docker/container cold start, JVM JIT, GC, CI CPU contention, DNS/container readiness hoặc network stack ảo. Ngược lại, request 30 ms không chứng minh việc DB commit/consumer effect đúng.

Thay bằng:

```java
var response = http.postForEntity(
    "/enrollments", command, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);

// Query DB thật sau server transaction commit.
assertThat(countEnrollmentsForRequest(requestId))
    .isEqualTo(1);
```

Nếu test có asynchronous effect, đợi business state qua polling bounded. `atMost(20s)` của Awaitility chỉ là **deadline cho test**, không phải tuyên bố p95 latency.

### 4.4. Integration test không chứng minh “ít query hơn”

Một test DB có thể capture query count và xác minh không có N+1 ở một fixture xác định, nhưng:

- Count/latency trên 3 rows không suy ra performance của 3 triệu rows.
- Planner/index có thể thay khi dữ liệu lớn, histogram khác.
- Query count = 2 không bảo đảm hai query nhanh.
- Một index phù hợp data distribution production có thể không được lựa chọn với fixture nhỏ.

Nên tách: correctness integration assertions, SQL query-plan/data-volume tests và load test với dataset đại diện.

## 5. Những gì load test bắt buộc định nghĩa

### 5.1. Workload model

Một mô tả load test có nghĩa cần rõ:

1. **Endpoint mix:** GET/POST, read/write, query/search, invalid requests.
2. **Arrival model:** requests per second hay virtual user loops (open vs closed model).
3. **Concurrency:** số in-flight requests thật và worker capacity.
4. **Duration:** warm-up, steady load, ramp/spike, cooldown.
5. **Dataset:** số users, courses, enrollments, hot keys, tenant distribution.
6. **Environment:** replicas, CPU/RAM, DB size, connection pools, broker partitions.
7. **Dependencies:** provider sandbox/fake, caches, rate limiting, external quotas.
8. **State cleanup:** data retention, per-run namespace, quota/capacity reset policy.
9. **Observability:** HTTP metrics, DB, Kafka, JVM, host, network.
10. **Success criteria:** expected response distribution, latency percentiles, throughput and recovery.

Nếu thiếu một số mục trên, biểu đồ p95 có thể đẹp nhưng **không so sánh được giữa hai lần chạy**.

### 5.2. Mô hình tải open và closed

**Closed model:** N virtual users lặp: gửi request, chờ response, rồi gửi tiếp sau think time. Khi server chậm, vòng lặp chậm theo; achieved RPS giảm. Có nguy cơ **coordinated omission**: hệ thống chậm nhưng load generator cũng tự giảm số requests, làm một phần tail latency bị che.

**Open model:** tạo request theo arrival rate mục tiêu, ví dụ 200 req/s, tương đối độc lập việc response trước đã hoàn thành hay chưa. Khi server chậm, số in-flight và queue có thể tăng. Cần generator đủ capacity và kiểm **dropped iterations**/load generator saturation để biết có thực sự phát đủ traffic.

Không có model nào luôn tốt hơn. Chọn theo hành vi client thật và mục tiêu thử tải; báo cáo rõ model để so sánh có ý nghĩa.

### 5.3. Concurrency, throughput và latency liên hệ nhưng không đồng nhất

Với một hệ thống tương đối ổn định, có thể tham khảo Little's Law:

\[
L = \lambda W
\]

trong đó:

- \(L\): số requests trung bình trong hệ thống (in-flight).
- \(\lambda\): throughput trung bình (requests/giây).
- \(W\): thời gian ở trong hệ thống trung bình (giây).

Ví dụ minh họa: 100 requests/giây và response time trung bình 0,2 giây cho khoảng 20 in-flight requests trung bình, trong điều kiện áp dụng của định luật.

Không suy “20 concurrent users = 100 RPS” nếu người dùng có think time, không phải mọi user giữ đúng một request in-flight hoặc hệ thống chưa ở steady state.

## 6. Chỉ số đo lường khác assertion correctness

### 6.1. HTTP metrics

| Chỉ số | Câu hỏi | Ghi chú |
| --- | --- | --- |
| Offered/requested RPS | Load generator **muốn** gửi bao nhiêu? | Khác achieved rate nếu generator nghẽn |
| Achieved throughput | Server hoàn tất bao nhiêu req/s? | Đo cùng workload |
| p50 | Request điển hình ra sao? | Không đại diện tail |
| p95/p99 | 5%/1% request chậm nhất bắt đầu từ đâu? | Cần nhiều samples và phương pháp tính rõ |
| Error rate | Lỗi ngoài contract chiếm bao nhiêu? | Tách expected 409/validation |
| Timeout rate | Bao nhiêu requests vượt deadline? | Timeout là outcome ambiguous cho POST |
| In-flight requests | Có bao nhiêu công việc song song? | Xem cùng pool/queue |
| Queue wait time | Chậm ở đâu trước xử lý? | Có thể cao khi pool bão hòa |
| Recovery time | Sau spike/outage bao lâu trở về baseline? | Đo theo định nghĩa |

### 6.2. Saturation và dependency metrics

| Dependency | Quan sát quan trọng | Cảnh báo |
| --- | --- | --- |
| Spring MVC | Active threads, request queue, 5xx | Worker starvation |
| WebFlux/Netty | Event-loop blocking, pending tasks | Chặn event-loop |
| Hikari | Active/idle/pending connections, acquisition time | Pool exhaustion/leaks |
| PostgreSQL | CPU, locks, slow queries, deadlocks, transactions, WAL | Lock contention / I/O |
| JVM | Heap, allocation, GC pause, CPU, threads | Memory/GC bottleneck |
| Redis | Hit rate, latency, evictions, command errors | Cache avalanche/misses |
| Kafka producer | Send latency, retries, errors, buffer availability | Broker/backpressure |
| Kafka consumer | Lag, processing duration, rebalance, DLT | Downstream không bắt kịp |
| Outbox relay | Pending count, oldest age, publish attempts | Eventual-consistency backlog |
| HTTP provider | Latency, 429/503, timeout, quotas | External rate limit |

### 6.3. Percentiles không phải deadline của một JUnit test

Một phép kiểm:

```java
assertThat(System.nanoTime() - started)
    .isLessThan(Duration.ofMillis(200).toNanos());
```

chỉ đo **một observation** trong một môi trường có nhiễu. Nó không cung cấp p95/p99 và thường rất flaky trong shared CI.

Muốn p95 < 300 ms ở workload X cần đủ responses, định nghĩa cách tính/aggregation, warm-up, steady state và môi trường ổn định. Nếu chỉ có 5 requests, p95 thực tế là một order statistic rất yếu, không có ý nghĩa cam kết tail latency.

### 6.4. Phân loại expected conflicts

Một load test enrollment có thể cố ý gửi 5% requests tới khóa đã hết chỗ. `409` ở đây có thể là **expected business rejection**, không phải service availability error.

Báo cáo cần:

```text
valid business successes
expected domain rejections
unexpected 4xx
unexpected 5xx
network errors
timeouts
generator dropped/late requests
```

Nếu gộp mọi non-2xx thành “error rate”, load test có thể đánh giá sai sản phẩm. Tuy nhiên nếu một SLO quy định phần trăm successful enrollments trên toàn traffic, phải theo đúng định nghĩa SLO đó, không tự bỏ các mẫu gây xấu.

## 7. Ranh giới CI: deadline đúng chỗ

### 7.1. Deadline để chờ eventual state không phải performance SLO

Một integration test Kafka có thể:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(
            projectionRepository.findByEnrollmentId(enrollmentId))
            .isPresent();
    });
```

Điều này giúp test không treo vô hạn và giảm flakiness. Nếu 99% các runs hoàn tất sau 2s, một run cần 12s vẫn có thể PASS, theo mục tiêu **correctness/eventual consistency within a generous test deadline**.

Không diễn giải PASS thành **p99 <= 20s** hoặc tiêu chí performance “Kafka consumer đáp ứng SLA 20 giây”. Để đo downstream lag cần timestamp/correlation, đủ samples và workload.

### 7.2. Mất response sau commit là bài resilience, không chỉ latency

Nếu REST POST timeout:

- DB có thể đã commit.
- Request retry cùng `Idempotency-Key` cần trả đúng logical result hoặc reconcile.
- Không tạo enrollment duplicate.
- Load test cần đếm timeout rates và hậu điều kiện.
- Integration test cần inject đúng failure window để chứng minh recovery.

Một timeout đơn lẻ giữa các requests concurrent **không** đủ để suy throughput hoặc availability.

### 7.3. Shared CI runners làm latency biến động

CI runners có thể thay đổi:

- CPU scheduling/quotas, noisy neighbor, JVM JIT/warmup.
- Docker image cold start, registry pulls, container I/O.
- GC, OS page cache, disk latency và PostgreSQL VACUUM.
- Network virtualization, DNS và port allocation.
- Hikari pool/cache warm state.

Vì vậy integration test thường nên assert **bất biến nghiệp vụ** và chờ trong deadline có lý do, không hardcode “toàn bài phải chạy dưới 50ms” để đánh giá hệ thống.

## 8. Kiểm thử concurrent integration trên một tài nguyên thật

### 8.1. Thiết kế Oracle trước

Given: course `C` có `remaining=1`; không enrollment nào của C.

When: hai HTTP requests với **requestId khác nhau**, cùng course ID, được giải phóng từ gate **trước khi bắt đầu DB transaction**.

Then:

1. Response statuses là tập không thứ tự `{201,409}`.
2. Sau hoàn tất: remaining = 0.
3. Có đúng một enrollment đã commit, thuộc một trong hai request IDs.
4. Với outbox, chỉ một `EnrollmentCreated` logical event cho request thắng.
5. Không có dữ liệu của request thua.
6. Tất cả futures/executors được kết thúc trước khi xóa fixture.

### 8.2. PostgreSQL schema minh họa

```sql
CREATE TABLE course_capacity (
    course_id UUID PRIMARY KEY,
    remaining INTEGER NOT NULL CHECK (remaining >= 0)
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    course_id UUID NOT NULL
        REFERENCES course_capacity(course_id),
    request_id UUID NOT NULL UNIQUE,
    learner_sub VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_enrollments_course
    ON enrollments(course_id);
```

Nếu domain cho phép N enrollment trên mỗi course, không tạo `UNIQUE(course_id)`; constraint như vậy sẽ làm sai mô hình. Nếu course seat là slot độc quyền, business key/index có thể khác.

### 8.3. Atomic service dùng @Transactional

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class CourseFull extends RuntimeException {
    CourseFull() { super("Course has no seats"); }
}

@Service
class EnrollmentCapacityService {

    private final JdbcTemplate jdbc;

    EnrollmentCapacityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID enroll(
            UUID courseId, UUID requestId, String learnerSub) {

        int changed = jdbc.update("""
            UPDATE course_capacity
            SET remaining = remaining - 1
            WHERE course_id = ?
              AND remaining > 0
            """, courseId);

        if (changed != 1) {
            throw new CourseFull();
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO enrollments(
                enrollment_id, course_id, request_id, learner_sub)
            VALUES (?, ?, ?, ?)
            """, id, courseId, requestId, learnerSub);
        return id;
    }
}
```

Cả update capacity và insert enrollment chạy trong một transaction. Nếu INSERT thất bại, decrement rollback. **Service minh họa bảo vệ hai intents khác keys**, chưa cung cấp idempotency replay cho **cùng requestId**; muốn hỗ trợ phải có durable key claim/result và policy riêng.

### 8.4. Gate nằm trước service transaction

```java
interface RequestGate {
    void beforeService();
}

@Component
class NoopRequestGate implements RequestGate {
    @Override
    public void beforeService() {}
}

final class TwoArrivalGate implements RequestGate {

    private final CountDownLatch arrived =
        new CountDownLatch(2);
    private final CountDownLatch proceed =
        new CountDownLatch(1);

    @Override
    public void beforeService() {
        arrived.countDown();
        try {
            if (!proceed.await(8, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Two-arrival gate timed out");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    boolean awaitBoth() throws InterruptedException {
        return arrived.await(6, TimeUnit.SECONDS);
    }

    void release() {
        proceed.countDown();
    }
}
```

Gate có deadline; test tạo **một gate riêng cho class/context**. Trong Spring MVC/Tomcat, cần ít nhất hai server request threads; nếu dùng WebFlux/Netty, **không block event-loop** bằng latch. Trường hợp đó cần non-blocking barrier hoặc một boundary thích hợp trên worker scheduler. Gate trước transaction cho phép hai requests tới cùng thời điểm nhưng **không chứng minh SQL UPDATE instruction-level overlap**.

### 8.5. Controller mỏng và mapping 409

```java
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

record EnrollRequest(String learnerSub) {}
record EnrollResult(UUID enrollmentId) {}

@RestController
@RequestMapping("/courses")
class EnrollmentCapacityController {
    private final RequestGate gate;
    private final EnrollmentCapacityService service;

    EnrollmentCapacityController(
            RequestGate gate, EnrollmentCapacityService service) {
        this.gate = gate;
        this.service = service;
    }

    @PostMapping("/{courseId}/enrollments")
    ResponseEntity<EnrollResult> enroll(
            @PathVariable UUID courseId,
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody EnrollRequest input) {

        gate.beforeService();

        UUID id = service.enroll(
            courseId, requestId, input.learnerSub());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new EnrollResult(id));
    }

    @ExceptionHandler(CourseFull.class)
    ResponseEntity<ProblemDetail> full(CourseFull ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "Course full"));
    }
}
```

Demo tập trung transaction/concurrency. Trong production, không tin `learnerSub` từ body làm authenticated identity; cần Spring Security/authorization, Bean Validation, tenant scoping, duplicate request handling và rate limiting.

### 8.6. Một integration test ở request layer và database layer

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "server.tomcat.threads.max=8")
@Import(EnrollmentConcurrencyIT.GateConfig.class)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentConcurrencyIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    static class GateConfig {
        @Bean @Primary
        TwoArrivalGate twoArrivalGate() {
            return new TwoArrivalGate();
        }
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired TwoArrivalGate gate;

    ResponseEntity<String> send(
            UUID courseId, UUID requestId, String learner) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        return http.exchange(
            "/courses/" + courseId + "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new EnrollRequest(learner), headers),
            String.class);
    }

    @Test
    void lastSeatIsNotOversold() throws Exception {
        UUID courseId = UUID.randomUUID();
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();

        // JdbcTemplate trong test thread commit fixture trước HTTP.
        jdbc.update("""
            INSERT INTO course_capacity(course_id, remaining)
            VALUES (?, 1)
            """, courseId);

        ExecutorService clients =
            Executors.newFixedThreadPool(2);

        try {
            Future<ResponseEntity<String>> a = clients.submit(
                () -> send(courseId, requestA, "learner-it-A"));
            Future<ResponseEntity<String>> b = clients.submit(
                () -> send(courseId, requestB, "learner-it-B"));

            // Chứng minh cả hai server handlers tới cùng gate.
            assertThat(gate.awaitBoth()).isTrue();
            gate.release();

            var resultA = a.get(12, TimeUnit.SECONDS);
            var resultB = b.get(12, TimeUnit.SECONDS);

            assertThat(List.of(
                resultA.getStatusCode(),
                resultB.getStatusCode()))
                .containsExactlyInAnyOrder(
                    HttpStatus.CREATED,
                    HttpStatus.CONFLICT);

            Integer remaining = jdbc.queryForObject("""
                SELECT remaining FROM course_capacity
                WHERE course_id = ?
                """, Integer.class, courseId);

            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM enrollments
                WHERE course_id = ?
                """, Integer.class, courseId);

            UUID winner = jdbc.queryForObject("""
                SELECT request_id FROM enrollments
                WHERE course_id = ?
                """, UUID.class, courseId);

            assertThat(remaining).isZero();
            assertThat(count).isEqualTo(1);
            assertThat(winner).isIn(requestA, requestB);
        } finally {
            gate.release();
            clients.shutdown();
            if (!clients.awaitTermination(
                    12, TimeUnit.SECONDS)) {
                clients.shutdownNow();
            }

            jdbc.update(
                "DELETE FROM enrollments WHERE course_id = ?",
                courseId);
            jdbc.update(
                "DELETE FROM course_capacity WHERE course_id = ?",
                courseId);
        }
    }
}
```

Bài test minh họa Java 17+, Spring Boot 3.1+, JUnit Jupiter, AssertJ, Spring JDBC, PostgreSQL Testcontainers và một migration tạo bảng trước khi test. `@ServiceConnection` dùng DataSource động; Testcontainers cần runtime Docker. Với Flyway phiên bản yêu cầu PostgreSQL extension, thêm dependency phù hợp với BOM.

**Điều test chứng minh:** hai HTTP requests thật trên một application instance, service transaction + SQL engine thật, không oversell và response mapping đúng khi còn một suất.

**Điều test không chứng minh:** max RPS, tail latency, load balancer multi-instance, cache hot key, Kafka consumer lag, provider rate limits, performance khi bảng có hàng triệu rows hoặc JVM chạy trong cấu hình production. Đó là **giới hạn cố ý**, không phải bài test chưa hoàn thành.

## 9. Vì sao không nâng concurrency từ 2 lên 1.000 trong JUnit?

Có thể viết:

```java
IntStream.range(0, 1000)
    .parallel()
    .forEach(i -> http.postForEntity(
        "/enrollments", request(i), String.class));
```

Nhưng test này không tự trở thành load test đáng tin vì:

- `parallel()` dùng Java common fork-join pool, không bảo đảm arrival rate hay connection behavior.
- Máy CI có số cores/threads khác nhau làm concurrency thực thay đổi.
- HTTP client connection pool có thể giới hạn thấp; requests serialize trước server.
- Database Testcontainers có tài nguyên Docker shared/virtualized.
- Dataset một course duy nhất tạo hot-row lock khác đáng kể workload nhiều courses.
- Không có warm-up, steady state, measurement window, percentiles, generator saturation.
- Assertions từng request có thể bị race với eventual side effect nếu thiếu oracle.
- Một lần chạy ngắn khó thấy memory leak/GC/capacity regression.
- Test có thể gây noisy-neighbor interference cho các JUnit tests khác trong cùng runner.

Nếu mục tiêu là **bắt một race correctness**, nên dùng vài requests và đặt hooks/barriers **đúng thời điểm**. Nếu mục tiêu là throughput/latency, dùng công cụ load testing với workload và môi trường được kiểm soát.

## 10. Các bẫy dễ khiến integration test bị hiểu nhầm

### 10.1. `@Transactional` trên JUnit test

Khi gửi HTTP `RANDOM_PORT`, test thread và server threads có transactions riêng. Fixture `INSERT` chưa commit trong test-level `@Transactional` có thể không nhìn thấy ở server; rollback của test **không rollback** các server transactions đã commit.

Dùng fixture đã commit trước request; cleanup theo courseId/requestId sau khi futures hoàn thành. Không dùng `TRUNCATE CASCADE` trên DB shared giữa CI runners.

### 10.2. Barrier trong transaction làm cạn connection pool

Nếu test gate nằm trong transactional method và hai requests cần cùng lúc đến gate, Hikari pool size=1 có thể khiến request đầu giữ connection trong khi request sau không bao giờ tới gate. Đây là **harness deadlock**, không chứng minh database bị race.

Đặt gate **trước transaction** để kiểm HTTP overlap; chỉ đặt sau `SELECT` nếu bạn cần test read-then-write race, có pool đủ connections và timeout đúng. Không đặt gate yêu cầu cả hai requests đã UPDATE cùng row xong trước commit: transaction thứ hai có thể đang đợi row lock.

### 10.3. Timeout trong CI không đồng nghĩa performance fail

JUnit future `get(12, SECONDS)` chỉ là deadline ngăn treo. Khi timeout, cần phân tích:

- Spring server handler có tới gate không?
- Client thread pool có đủ workers không?
- Hikari có bị cạn connection không?
- PostgreSQL đang chờ row lock hay deadlock?
- Docker/container đã ready chưa?
- Application logic có thực sự bị stuck không?

Không dùng một integration-test timeout do starvation của test harness làm bằng chứng “production p95 vượt SLA”.

### 10.4. Không có event ngay sau HTTP không chứng minh không bao giờ có event

Nếu relay Kafka chạy async, kiểm consumer projection ngay sau HTTP response có thể thấy chưa cập nhật. Dùng polling có deadline cho correctness eventual state; đo end-to-end lag trong performance test riêng. Đừng dùng `Thread.sleep` cố định để suy semantics.

### 10.5. Một request rất nhanh không chứng minh scalability

Một query với fixture 3 rows có thể nhanh vì mọi page nằm trong cache. Khi tăng dataset và request skew, DB planner, index selectivity, row lock contention, WAL/IO và GC có thể làm tail latency tăng. Integration test tốt không cần che giấu giới hạn này.

## 11. Tiêu chí của load test phải gắn với một workload xác định

### 11.1. Ví dụ acceptance criteria minh họa, không phải chuẩn chung

Giả sử team muốn xác minh Enrollment API trong một môi trường performance chuyên dụng:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Môi trường | 2 app replicas, PostgreSQL riêng, Kafka riêng, CPU/RAM cố định |
| Dataset | 100.000 course records, 2 triệu enrollment rows, index/migration như production |
| Workload | 100 requests/giây offered rate; 70% POST enrollment, 25% GET lookup, 5% expected conflict |
| Warm-up | 2 phút riêng, không trộn vào metric acceptance |
| Steady measurement | 15 phút |
| Desired achieved rate | Ít nhất 95% offered traffic hoàn tất theo định nghĩa |
| Success latency | p95 dưới 400 ms, p99 dưới 900 ms |
| Unexpected failure | Dưới 0,5% cho workload được đo |
| Backpressure | Không vượt connection/executor budgets đã thiết kế |
| Outbox/consumer | Oldest pending age/consumer lag hội tụ trong SLO riêng |
| Recovery | Sau cooldown, backlog không tiếp tục tăng và latency trở về baseline |

Tất cả các giá trị trên **chỉ để minh họa cách viết bài kiểm tải**. Ngưỡng thật phải xuất phát từ SLO của sản phẩm, số liệu khách hàng, capacity planning và benchmark hiện có. Không tự biến 400 ms hoặc 100 RPS thành giới hạn chính thức.

### 11.2. Một threshold không có workload là thông tin thiếu

Câu “p95 < 300 ms” thiếu:

- Đo endpoint nào, response loại nào?
- Bao nhiêu requests/s và bao nhiêu replicas?
- GET từ cache hay POST luôn ghi DB?
- Provider thật hay stub? Redis warmed hay cold?
- Dataset kích thước và skew phân phối ra sao?
- Có bao nhiêu đồng thời truy cập **cùng** hot course row?
- Có Kafka backlog hay chỉ đo synchronous HTTP response?
- Độ dài measurement và cách loại warm-up?
- Định nghĩa timeout/network errors và expected business conflicts?
- Đo p95 per service hay toàn API gateway?

Nếu thay đổi các giả định đó, không thể so p95 của hai lần chạy như apples-to-apples.

### 11.3. Đừng “tối ưu” bài test bằng cách bỏ mất công việc

Một load test trả HTTP 202 khi background job mới enqueue không thể báo rằng workflow end-to-end đã hoàn tất. Nếu business SLO bao gồm tạo enrollment, outbox publish và cập nhật entitlement, phải đo các mốc khác nhau:

```text
HTTP accepted (202)
   -> Kafka queued
   -> worker started
   -> DB business COMMIT
   -> outbox published
   -> consumer projection COMMIT
```

Đo latency của HTTP ack, job completion và eventual projection riêng theo business key. Một API có p95 HTTP 10 ms nhưng Kafka consumer lag 30 phút có thể **không đạt** SLO nghiệp vụ.

## 12. Một load generator phù hợp hơn 1.000 JUnit threads

### 12.1. Script k6 minh họa

Đây là một script **minh họa thiết kế** cho workload đo Enrollment API, không thay bài integration test về race. Script giả định:

- Các course IDs synthetic đã được seed và có capacity đủ lớn; không dùng một course duy nhất rồi đếm hàng loạt expected 409 như throughput business success.
- `API_BASE` trỏ môi trường test được cấp phép.
- `COURSE_IDS` là danh sách UUID phân cách bằng dấu phẩy.
- `RUN_UUID` là UUID riêng cho lần chạy; test harness sinh trước khi chạy.
- Endpoint `POST /courses/{courseId}/enrollments` nhận `Idempotency-Key` dạng UUID.
- Nếu API có authentication, load runner được cấp credential/sandbox token an toàn; ví dụ không bypass bảo mật.
- Khâu warm-up chạy riêng trước measurement để tránh trộn số liệu cold start.

```javascript
import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const successDuration =
    new Trend('successful_enroll_duration', true);
const unexpectedResponse =
    new Rate('unexpected_enroll_response');
const businessConflict =
    new Rate('expected_course_conflict');

const BASE = __ENV.API_BASE;
const COURSE_IDS = (__ENV.COURSE_IDS || '')
    .split(',')
    .map(x => x.trim())
    .filter(Boolean);

const RUN = (__ENV.RUN_UUID || '')
    .replaceAll('-', '')
    .toLowerCase();

// Dùng iterationInTest + UUID riêng cho một run để tạo
// idempotency key tổng hợp dạng UUID hợp lệ.
// Không dùng làm security token, không tái dùng giữa runs.
function requestUuid(iteration) {
    const prefix = (iteration >>> 0)
        .toString(16).padStart(8, '0');
    return [
        prefix,
        RUN.slice(8, 12),
        '4' + RUN.slice(13, 16),
        '8' + RUN.slice(17, 20),
        RUN.slice(20, 32),
    ].join('-');
}

export const options = {
    scenarios: {
        enrollment_steady: {
            executor: 'constant-arrival-rate',
            rate: 100,
            timeUnit: '1s',
            duration: '15m',
            preAllocatedVUs: 150,
            maxVUs: 300,
            gracefulStop: '15s',
        },
    },
    thresholds: {
        successful_enroll_duration: [
            'p(95)<400',
            'p(99)<900',
        ],
        unexpected_enroll_response: ['rate<0.005'],
        dropped_iterations: ['count==0'],
    },
};

export default function () {
    if (!BASE || COURSE_IDS.length === 0 ||
            RUN.length !== 32) {
        throw new Error('Invalid load test configuration');
    }

    const iteration = exec.scenario.iterationInTest;
    const courseId =
        COURSE_IDS[iteration % COURSE_IDS.length];
    const requestId = requestUuid(iteration);

    const params = {
        headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': requestId,
            'X-Correlation-Id': 'load-' + requestId,
        },
        tags: {
            operation: 'enroll',
            // Không tag courseId hay requestId.
        },
    };

    const body = JSON.stringify({
        learnerSub: 'synthetic-' + requestId,
    });

    const result = http.post(
        BASE + '/courses/' + courseId + '/enrollments',
        body,
        params
    );

    const expected =
        result.status === 201 || result.status === 409;

    unexpectedResponse.add(!expected);
    businessConflict.add(result.status === 409);

    if (result.status === 201) {
        successDuration.add(result.timings.duration);
    }

    check(result, {
        'business status is expected': () => expected,
    });
}
```

**Lưu ý để dùng thật:**

- Script đo POST enrollment; tỉ lệ 70/25/5 của bảng mục 11 **chưa được triển khai**. Để mô phỏng mix đầy đủ, bổ sung GET scenario và nhóm expected conflicts có phân phối độc lập, sau đó điều chỉnh tổng offered rate.
- `iteration >>> 0` giới hạn phần high bits vào 32-bit; ví dụ chỉ phù hợp trong giới hạn iterations được nêu, không làm ID generator chung. Nếu chạy nhiều scenarios/segmented generators, cần namespace và UUID allocator tránh trùng giữa segments.
- Giá trị `RUN_UUID` phải được validate là UUID v4/valid hex trước khi cấp cho script; `RUN.length===32` chưa phải phép kiểm định dạng đầy đủ.
- Nếu app chỉ nhận learner identity từ authenticated principal, phải dùng test auth users/token pool được cấp phép và không tin trường `learnerSub`.
- K6 `http_req_failed` có thể coi một số 4xx là unexpected nếu không cấu hình expected statuses. Ví dụ dùng **custom** `unexpected_enroll_response` để thể hiện contract; khi đọc báo cáo, luôn phân biệt metric tự định nghĩa và default HTTP failure.
- `successful_enroll_duration` chỉ đo `201`; nếu nhiều `409` vì hết chỗ, mẫu success trở nên quá ít và ngưỡng p99 không đáng tin. Cần assert success sample count và expected conflict distribution theo workload.
- `dropped_iterations=0` giúp phát hiện generator không tạo đủ workload mong muốn, nhưng cần quan sát thêm achieved throughput, CPU của generator và dropped requests khi downstream quá tải.
- Một app thật có thể có rate limit chống spam; không sửa security/rate limiting production để một script trông đẹp hơn.

### 12.2. Script chỉ là phương tiện, không phải bằng chứng

Ngay cả khi công cụ in “thresholds passed”, cần đối chiếu:

1. Offered rate và achieved rate.
2. Khối lượng requests thực đi vào server.
3. Mức phân phối status code và error categories.
4. Resource utilization, connection pool/DB locks và retry rate.
5. Kafka/outbox/consumer lag nếu workflow async.
6. Generator saturation và metric sampling.
7. Baseline runs cùng environment/dataset.
8. Số business effects đã commit so với các requests được chấp nhận theo idempotency rule.

Nếu generator được cấp quá ít VUs và không thể giữ offered rate, một p95 đẹp khi server chỉ nhận 20% traffic không chứng minh SLO ở mục tiêu RPS.

## 13. Tránh phép đo sai: sample, warm-up và môi trường

### 13.1. JVM và database cần warm-up theo mục tiêu

- JVM JIT/hot methods có thể tăng tốc sau nhiều invocations.
- Spring application và Hikari pool có thời gian khởi động/kết nối.
- PostgreSQL shared buffers/OS page cache khác cold dataset.
- Index statistics, query plans và autovacuum ảnh hưởng latency.
- Kafka producer metadata, topic assignment và consumer group rebalance tạo độ trễ ban đầu.
- TLS, HTTP keep-alive và pool reuse đổi phân phối request times.

Một benchmark muốn so steady state nên warm-up riêng, nhưng nếu SLO khách hàng đo cold-start/autoscaling thì **phải đo cold path** trong test khác. Không xóa số liệu bất lợi mà không nói rõ.

### 13.2. p95/p99 cần đủ mẫu và đúng aggregation

Một percentile ước tính từ dữ liệu quan sát. Khi mẫu ít:

- p95 gần giá trị cao nhất, dao động lớn.
- p99 của 100 requests chứa quá ít observations để đánh giá tail ổn định.
- Thay một request timeout có thể làm kết luận đảo chiều.
- Trộn endpoints GET cache và POST DB thành một p95 có thể che đường chậm.
- Trung bình của nhiều `p95` per pod không bằng p95 của **toàn bộ requests**.

Khi dashboard gom histogram, cần phương pháp tổng hợp phù hợp (ví dụ histogram buckets), không cộng/trung bình percentiles một cách máy móc. Báo cáo per-endpoint/status/cỡ mẫu nếu SLO có yêu cầu.

### 13.3. So sánh phải giữ một baseline có kiểm soát

Khi so phiên bản A/B:

- Giữ cùng request mix và dataset size/skew.
- Cùng CPU/RAM/replicas/pool sizes và network topology.
- Giữ JVM settings, broker config, schema/index hoặc nêu thay đổi như yếu tố thử.
- Nói rõ run order và warm cache; nếu cần, chạy nhiều lần/đổi thứ tự.
- Xác định mức dao động chấp nhận được bằng baseline runs.
- Quan sát cả latency **và** throughput; giảm throughput để có p95 đẹp không phải improvement.
- Không lấy kết quả từ workstation laptop làm tuyên bố “production capacity” nếu topology khác đáng kể.

### 13.4. Coordinated omission

Nếu load generator closed-loop gửi request mới **chỉ sau khi response cũ hoàn thành**, lúc server bị pause 3 giây, generator cũng ngừng đưa requests mới tương ứng. Một phần delay mà người dùng thật dưới arrival rate không kiểm soát có thể không được phản ánh.

Để giảm sai lệch:

- Chọn open-arrival model khi phù hợp traffic.
- Theo dõi offered vs achieved RPS và dropped iterations.
- Đo queueing delay và in-flight requests.
- Định nghĩa cách tính latency bao gồm/bỏ qua client-side waiting.
- Nếu dùng closed VUs để mô phỏng user sessions, báo cáo think-time và load model đúng.

### 13.5. Không gộp resilience và capacity thành một kết luận mơ hồ

Một test “Kafka down trong 30 giây dưới 500 RPS” có thể đồng thời thử failure recovery và backpressure. Hữu ích, nhưng cần hai bộ oracle:

- **Correctness:** không mất order đã commit, outbox pending và publish lại đúng event ID, consumer dedup.
- **Performance:** p95/throughput khi degraded, backlog growth, recovery time và saturation.

Nếu code giữ business transaction mở chờ Kafka, rất có thể DB pool bão hòa. Load metrics mô tả hậu quả, còn integration/failure-window test giải thích cơ chế sai. Hai kết quả nên được liên hệ thay vì thay thế nhau.

## 14. Giới hạn Testcontainers đối với đánh giá performance

### 14.1. Testcontainers giỏi cho tính đúng của protocol và engine

Ví dụ PostgreSQL Testcontainers dùng **PostgreSQL thật** để kiểm:

- Transaction rollback/commit.
- Atomic conditional UPDATE.
- Unique/check/foreign-key constraints.
- SQL syntax, migration và query behavior.
- Concurrent row lock/serialization failure.
- Spring DataSource wiring/transaction manager.
- Cleanup/recovery với local resource được quản lý.

Kafka Testcontainers có thể kiểm producer serialization, topic/key/header, consumer offset/replay và message delivery. Redis Testcontainers có thể kiểm TTL/commands/lock semantics.

### 14.2. Testcontainers không tự đại diện production topology

- Container thường dùng single node, không phải cluster với failover/replication.
- Docker Desktop/CI CPU quota/IO/network có thể khác production.
- Test dataset nhỏ; production có hàng triệu rows và lịch sử bloat/index khác.
- Kafka một broker với ít partitions không phản ánh cross-AZ network, replication hay consumer scale.
- External provider stub không có latency/rate limit/error distribution thực.
- Container cold start không cùng đường với steady load production.
- CI nodes có noisy neighbors và variable contention.

Vì vậy không nên tuyên bố “PostgreSQL Testcontainers đạt 500 RPS → production đạt 500 RPS”. Có thể chạy benchmark với containers nếu **mục đích đã định nghĩa** là so sánh local baseline trong môi trường cố định, nhưng vẫn phải ghi rõ giới hạn extrapolation.

### 14.3. Dữ liệu mẫu là một giới hạn lớn

Một SQL query trên bảng 10 rows có thể đi bằng sequential scan và vẫn nhanh; trên 10 triệu rows cần index/partitioning, query plan khác. Một khóa học chỉ có 1 row hot tạo contention nhân tạo. Với load test cần:

- Số records/relationships/cột giống phân bố thật ở mức cần thiết.
- Tỷ lệ hot courses vs long-tail courses.
- Các index/migrations tương ứng production.
- Các trường hợp tenant lớn/nhỏ, pagination và query filter phức tạp.
- Dữ liệu synthetic không chứa PII.
- Capacity/quotas đủ để workload không biến toàn bộ thành 409.
- Cleanup/retention phù hợp để đo test sau không bị ảnh hưởng.

## 15. Đặt đúng chỗ cho lỗi concurrent và cạn tài nguyên

### 15.1. Oversell là correctness failure

Hai requests tranh một suất mà nhận `201,201`, hoặc DB có hai enrollment rows và capacity 0, là **lỗi bất biến nghiệp vụ**. Một load test có thể phát hiện nếu hậu kiểm semantic đủ mạnh, nhưng nên có **integration test riêng nhỏ, xác định** để tái hiện và chẩn đoán.

### 15.2. Hikari pool exhaustion có thể là correctness hoặc capacity tùy mục tiêu

**Integration/resource test:** Cố định pool size 2, giữ hai transactions qua barrier, request thứ ba phải fail/queue trong deadline và connections được release sau đó. Bài test chứng minh error handling/backpressure và không leak permits; không đo RPS production.

**Load test:** Tăng offered RPS và đo Hikari active/pending, acquisition times, DB CPU, throughput collapse, p95, queue depth. Bài test chứng minh saturation behavior trong workload.

Hai bài khác nhau về **mục tiêu, scale, dữ liệu và cách pass/fail**.

### 15.3. Deadlock và retry

**Integration:** Hai transactions lấy locks A→B và B→A có kiểm soát, PostgreSQL phát hiện deadlock, một transaction abort; retry toàn transaction có idempotency key ổn định. Oracle là committed invariant và số attempts bounded.

**Load:** Trong distribution thực tế, đo deadlock rate, lock wait percentiles và throughput. Nếu thêm index/đổi lock ordering, so metric giữa A/B runs trong môi trường tương đương.

### 15.4. Memory leak và resource leak

**Integration:** Kiểm một request hoàn tất/cancel trả connection/semaphore, không để dangling thread theo thời hạn hợp lý.

**Soak:** Chạy vài giờ, quan sát heap/GC, connections, file descriptors, threads, consumer lag, long-running queue, throughput drift. Một integration test 500 ms không thể bác bỏ memory leak xuất hiện sau 5 giờ.

## 16. CI/CD: phân tầng để giữ chất lượng và chi phí hợp lý

### 16.1. Một cách chia tầng

```mermaid
flowchart TD
    PR["Pull request"] --> IT["JUnit integration tests<br/>API-DB-Kafka contracts, transaction, concurrency invariants"]
    IT --> M["Merge gate"]
    M --> SM["Performance smoke<br/>dedicated baseline environment"]
    SM --> NIGHT["Nightly / pre-release load test<br/>measured workload and SLO"]
    NIGHT --> STRESS["Scheduled stress/spike/soak<br/>capacity and recovery"]
    STRESS --> RELEASE["Release decision<br/>multiple evidence sources"]
```

Tùy risk/cost, team có thể chạy performance smoke ở PR với môi trường dedicated ổn định hoặc on-demand. Sơ đồ là một thiết kế gợi ý, không phải mọi tổ chức phải dùng cùng cadence.

### 16.2. PR checks

Trong mỗi PR nên ưu tiên:

- API, DB, Kafka/provider integration tests xác minh correct contract.
- Một số concurrency cases deterministic như capacity=1 với hai request IDs.
- Rollback/commit/outbox/idempotency.
- Schema migrations và fake external dependencies.
- Deadline bounded, không cố đo tail percentile từ vài requests.
- Fixtures riêng, container lifecycle ổn định, failure diagnostics.

Kết quả PR check trả lời: **“Thay đổi này có phá logic tích hợp quan trọng không?”**

### 16.3. Performance smoke

Để phát hiện regression rất lớn:

- Dùng môi trường tương đối ổn định/cô lập.
- Chạy workload nhỏ, đủ để kiểm connections, cơ chế đo và đường dữ liệu.
- So với baseline cùng environment.
- Threshold rộng tránh false alerts do nhiễu nhỏ.
- Alert các thay đổi bất thường ở p95/throughput/DB lock waits.
- Không dùng smoke ngắn để cam kết peak load production.

Kết quả smoke: **“Có dấu hiệu performance regression đáng điều tra không?”**

### 16.4. Full load test và release readiness

Một pre-release hoặc scheduled run nên có:

- Workload model chính thức, representative dataset.
- Tài nguyên, topology/replicas, versions ghi đầy đủ.
- Warm-up và steady window tách biệt.
- Nhiều runs khi có thể; baseline và variance.
- Thống kê successes/expected conflicts/unexpected errors.
- HTTP + DB/JVM/Kafka/Redis/provider metrics đồng thời.
- Semantic hậu kiểm chọn mẫu hoặc toàn bộ theo business safety policy.
- Chính sách pass/fail, stop conditions, cleanup và report.

Kết quả này gần với câu hỏi: **“Build này đáp ứng workload và SLO đã công bố trong môi trường mục tiêu không?”**

### 16.5. Không nên chạy stress test phá hạ tầng shared trong PR

Stress/chaos có thể làm cạn DB connections, ghi hàng triệu records, tăng Kafka topic retention và gây ảnh hưởng những jobs khác. Cần resource ownership/cost budget, rate limits, teardown, quota và môi trường được cấp phép. Không ngẫu nhiên chạy trên production hoặc dừng shared PostgreSQL chỉ vì một bài test.

## 17. Test matrix: mỗi câu hỏi một bằng chứng

| ID | Câu hỏi | Test chính | Fixture/workload | Expected evidence |
| --- | --- | --- | --- | --- |
| I01 | API insert enrollment và DB commit đúng? | Integration | 1 valid request | 201 + row committed |
| I02 | Hai requests tranh một suất có oversell? | Concurrent integration | Capacity 1, 2 HTTP calls, gate | {201,409}, remaining 0, row count 1 |
| I03 | Same-key retry có double reservation? | Integration | 2 overlapping requests same key | Một logical enrollment |
| I04 | Insert outbox và business state atomic? | Integration | Fault before COMMIT | Cả hai rollback |
| I05 | Kafka redelivery có double entitlement? | Integration | Duplicate event ID | Inbox/projection effect một lần |
| I06 | Provider timeout-after-effect xử lý an toàn? | Resilience integration | Stateful fake commit rồi drop response | UNKNOWN/reconcile, same key |
| I07 | Unique constraint trong PostgreSQL đúng? | DB integration | Concurrent duplicate keys | DB uniqueness, error mapping |
| I08 | SQL migration chạy trên engine thật? | Integration | Empty PostgreSQL container | Schema/migration validity |
| P01 | p95 đạt mục tiêu ở expected 100 RPS? | Load | Representative mix, 15 phút | p95, achieved RPS, errors |
| P02 | DB pool bão hòa ở tải nào? | Capacity/load | Ramp RPS | Hikari pending/acquire and throughput |
| P03 | Hot course gây row lock bao nhiêu? | Targeted load | Skew to few course IDs | Lock waits, conflict/latency |
| P04 | Peak spike có phục hồi? | Spike | Baseline→high→baseline | Recovery time, backlog |
| P05 | Memory leak sau thời gian dài? | Soak | Stable workload hours | Heap/GC/threads trend |
| P06 | Scale app 2→4 replicas có lợi không? | Scalability | Same DB and load, changed replicas | Throughput vs saturation |
| P07 | Kafka consumer theo kịp event rate? | Messaging load | Expected event throughput | Lag, outbox age, processing rate |
| P08 | Postgres query plan ở 10M rows? | Data-volume performance | Seed representative rows | EXPLAIN metrics, p95 |
| R01 | Kafka down rồi hồi có mất event? | Resilience integration | Outbox + controlled broker failure | Pending→published, same event ID |
| R02 | Provider 503 dưới tải có retry storm? | Stress/resilience | Controlled 503 ratio and offered load | Request amplification, breaker/backoff |
| R03 | DB restart trong traffic có phục hồi? | Chaos/recovery | Dedicated test environment | Recovery, no data corruption |

Mỗi case chỉ được đánh dấu hoàn thành khi có **oracle tương ứng**. Không ghi `I02=PASS` rồi suy `P01=PASS`. Cũng không ghi `P01=PASS` rồi suy `I05=PASS` nếu load script chỉ đếm HTTP responses.

## 18. Thực hành đọc một báo cáo cho đúng

Giả sử team có ba kết quả:

<escape>**Kết quả A:**</escape> JUnit dùng PostgreSQL Testcontainers, 2 HTTP requests đồng thời, capacity=1. Một response 201, một 409; remaining=0; một enrollment được commit.

<escape>**Kết quả B:**</escape> K6 gửi target 150 RPS trong 10 phút, achieved 148 RPS; p95=220 ms; 0,2% unexpected failures, Hikari max usage 80%.

<escape>**Kết quả C:**</escape> Test dưới 300 RPS có 0% unexpected 5xx, nhưng Kafka consumer lag tăng đều và outbox oldest pending age đạt 8 phút.

### 18.1. Kết luận hợp lệ

- A chứng minh **một scenario concurrency correctness** ở one-instance/DB boundary với fixture này. Nó không xác minh 150 RPS.
- B cung cấp bằng chứng performance ở **workload và environment đã định nghĩa**, không chứng minh DB không oversell nếu thiếu semantic hậu kiểm.
- C có thể **không đạt end-to-end business SLO** dù HTTP error rate tốt; cần xem throughput của consumer, outbox relay và tài nguyên broker/DB.

### 18.2. Những câu kết luận sai

- “Tất cả integration tests đều xanh nên capacity 300 RPS chắc chắn an toàn.”
- “Load test không có HTTP 500 nên không thể có lost event.”
- “p95=220 ms ở một máy laptop nghĩa là production p95=220 ms.”
- “Kafka consumer lag 8 phút không quan trọng vì POST đã trả 201.”
- “Hai HTTP requests xuất phát cùng lúc thì đã kiểm thử peak concurrency.”
- “Một test mất 5 giây trong CI là hệ thống production chậm 5 giây.”

### 18.3. Báo cáo chuẩn nên có

```text
Test identity: P01 enrollment steady load
Code/build version: <commit>
Environment: <dedicated env + replica/CPU/RAM details>
DB snapshot/dataset: <size + index version>
Workload: <arrival model, mix, offered rate>
Warm-up: <duration, excluded/included>
Measurement window: <duration and timezone>
Responses: <by HTTP/business category>
Generator: <achieved, dropped iterations, saturation>
HTTP: <p50/p95/p99, timeouts, throughput>
Dependencies: <DB/Hikari/JVM/Kafka/provider metrics>
Correctness spot checks: <request IDs, DB/outbox invariants>
Baseline and variance: <previous comparable runs>
Pass/fail: <SLO clauses with evidence>
Limitations: <mocked provider, single-region, dataset skew>
Next action: <fix/retest/accept with owner>
```

Không ghi raw credentials, production access tokens hoặc user PII trong report. Request IDs/correlation IDs synthetic dùng trong traces/logs, không trở thành metric labels cardinality cao.

## 19. Bài tập thực hành: tách hai loại test cho Enrollment

### 19.1. Yêu cầu hệ thống

Enrollment API xử lý ghi danh khóa học; mỗi khóa có capacity, idempotency key, PostgreSQL transaction và outbox `EnrollmentCreated`. Progress consumer tạo projection asynchronously.

Bạn nhận yêu cầu:

> “Bảo đảm không overbook và đáp ứng 200 RPS với p95 dưới 500 ms.”

Đây là **hai mục tiêu kiểm thử** có oracle khác nhau.

### 19.2. Nhóm A — Integration correctness

Thiết kế các cases:

1. `capacity=1`, hai requests khác IDs tới gate: **{201,409}**, remaining 0, một enrollment.
2. `capacity=0`, hai requests: **{409,409}**, không ghi mới.
3. `capacity=2`, hai requests: **{201,201}**, remaining 0, hai enrollments.
4. Hai requests **cùng** idempotency key/body: replay cùng logical result; một enrollment.
5. Cùng key nhưng body khác: conflict, không tạo thêm effect.
6. Failpoint sau capacity decrement trước enrollment INSERT: transaction rollback; remaining không mất.
7. Failpoint sau INSERT enrollment/outbox nhưng trước COMMIT: cả hai rollback.
8. Kafka broker unavailable sau DB commit: outbox pending và eventual publish khi broker phục hồi.
9. Broker ACK rồi relay crash: duplicate logical event có thể xảy ra, consumer inbox ngăn double apply.
10. HTTP request trả về trước consumer projection: test polling bounded và nêu rõ eventual consistency.

Dùng JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, WireMock khi có provider, UUID fixtures riêng và transaction assertions.

### 19.3. Nhóm B — Load/capacity

Định nghĩa workload (đây là mục tiêu **minh họa** để người học viết test):

- Offered rate: 200 requests/giây, trong đó 60% POST enrollment, 30% GET, 10% expected conflicts.
- Warm-up riêng và steady measurement 15 phút.
- Dataset: ít nhất hàng chục nghìn courses, phân phối hot/cold được nêu.
- 2 application replicas, PostgreSQL/Kafka topology được mô tả.
- Acceptance latency: p95 POST success dưới 500 ms, p99 và error budget được đồng thuận trước khi chạy.
- Monitoring: Hikari, PostgreSQL locks, JVM GC, Kafka outbox/consumer lag.
- Không dùng seed một course có capacity 1 cho toàn bộ load; làm vậy biến phần lớn requests thành 409.
- Dùng k6/Gatling/JMeter hoặc công cụ tương đương, đo offered/achieved rate.
- Kiểm một tập enrollment IDs sau test để phát hiện semantic corruption.
- Môi trường dedicated, dataset synthetic và teardown rõ.

### 19.4. Bảng tự đánh giá

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Kết quả A có đáp ứng yêu cầu 200 RPS chưa? | Chưa; A chỉ chứng minh correctness ở scenario |
| Kết quả B p95 tốt có chứng minh không oversell? | Chưa nếu không kiểm business invariant |
| Một request success latency 40 ms có phải p95? | Không |
| Testcontainers với 3 course rows có đại diện production dataset không? | Không |
| Tại sao cần đếm generated vs achieved requests? | Để biết load generator có tạo đủ tải |
| Vì sao phân loại 409 là expected ở một số workloads? | Đó là kết quả nghiệp vụ đúng, không phải failure infrastructure |
| Nếu Kafka consumer lag tăng mãi thì sao? | Hệ thống có thể fail business end-to-end SLO |
| Nếu CI integration thất bại do latch deadlock? | Sửa test harness/threads/pool, không kết luận throughput production |
| Vì sao dùng request IDs riêng? | Tránh idempotency collision và hỗ trợ hậu kiểm |
| Khi nào nên dùng soak test? | Khi nghi resource leak hoặc degradation theo thời gian |
| Vì sao benchmark phải có warm-up/baseline? | Tránh nhầm cold start và noise thành regression |
| Vì sao status 201 không luôn bằng commit success? | Cần xác minh transaction/outbox state theo contract |
| Khi nào cần multi-instance test? | Khi behavior phụ thuộc state local/lease/coordination giữa replicas |
| Một p95 tổng hợp GET và POST có thể che gì? | Đường POST chậm bị tỷ lệ GET nhanh che đi |

### 19.5. Tiêu chí nộp bài

Nộp hai kết quả tách biệt:

1. **Integration test plan/code:** chỉ rõ boundaries, fixtures, concurrent gate, committed-state SQL assertions, failpoints và điều không được khẳng định từ test.
2. **Load test specification/script:** workload, environment, arrival rate, warm-up, measurement, percentiles, throughput, resource metrics, error classification, cleanup, limitations.

Hai tài liệu có thể tham chiếu cùng business invariant, nhưng không dùng việc một bên PASS để tự động đánh dấu bên kia PASS.

## 20. Checklist phân biệt integration và load trước khi đưa vào CI

### 20.1. Mục tiêu và phạm vi

- [ ] Tôi viết rõ test đang xác minh **tính đúng của tương tác** hay **năng lực chịu tải**.
- [ ] Tôi không dùng tên “performance test” cho một JUnit assertion với 2 requests và 1 latency sample.
- [ ] Tôi không gọi 1.000 parallel JUnit requests là load test đạt chuẩn nếu chưa có workload/model/metrics.
- [ ] Bất biến nghiệp vụ được định nghĩa bằng oracle độc lập (capacity, balance, event, idempotency).
- [ ] Khi cần cả correctness và performance, tiêu chí pass/fail được tách riêng.
- [ ] Test kết luận rõ resource/dependency boundaries đã đi qua thật.

### 20.2. Integration correctness

- [ ] PostgreSQL/Testcontainers, migration, transaction và constraints thật khi mục tiêu là DB integration.
- [ ] HTTP path thật `RANDOM_PORT` khi cần xác minh controller/exception mapping.
- [ ] Không mock đúng dependency đang cần thử.
- [ ] Fixture nhỏ, deterministic, synthetic IDs riêng.
- [ ] Hai concurrent requests thực sự tranh **cùng resource** khi kiểm oversell.
- [ ] Gate/latch có timeout, đặt ở boundary phù hợp; không tự deadlock test harness.
- [ ] Không giả định request A luôn thắng.
- [ ] Assert HTTP status và DB state **sau commit**.
- [ ] Idempotency same-key được kiểm riêng với distinct-key contention.
- [ ] Failure/rollback tests kiểm không có business/outbox side effects sai.
- [ ] Nếu Kafka eventual, dùng polling bounded và query projection/processed-events.
- [ ] `@Transactional` trên JUnit không được dùng để giả rollback server transaction.
- [ ] Cleanup chỉ fixtures của test sau khi futures/workers hoàn tất.
- [ ] Test không có latency threshold quá ngặt theo shared CI hardware.
- [ ] Test deadline không bị trình bày như production SLO.

### 20.3. Load/performance

- [ ] Workload ghi rõ endpoint mix, arrival/closed model, concurrency và think time.
- [ ] Offered vs achieved throughput đều được báo cáo.
- [ ] Dataset đủ lớn và có phân phối hot/cold keys phù hợp.
- [ ] Environment/topology/replicas/pool sizes/DB/Kafka config được ghi.
- [ ] Warm-up và measurement windows được tách hoặc lý giải.
- [ ] p50/p95/p99 có sample count/aggregation rõ, không tính trung bình các p95 tùy tiện.
- [ ] Error budget phân biệt expected business conflicts và unexpected failures.
- [ ] Generator không bão hòa/dropped iterations bị giấu.
- [ ] Đo JVM, Hikari, PostgreSQL, Redis/Kafka/outbox và provider khi liên quan.
- [ ] Đo cả downstream lag nếu workflow success gồm xử lý bất đồng bộ.
- [ ] Baseline được so trong cùng điều kiện hoặc nêu rõ yếu tố thay đổi.
- [ ] Threshold dựa trên SLO/capacity goal, không lấy một con số ví dụ làm chuẩn.
- [ ] Test chạy trên môi trường dedicated/được cấp phép với quota và safety limits.
- [ ] Result không ngoại suy sang production khi topology/dataset khác đáng kể.

### 20.4. Pipeline và độ tin cậy

- [ ] PR gate ưu tiên correctness integration test đủ nhanh và deterministic.
- [ ] Performance smoke/full load/soak có lịch và môi trường phù hợp với rủi ro.
- [ ] Không dùng shared CI runner để ép stress làm gián đoạn người khác.
- [ ] Runtime Docker/Testcontainers và Spring context cache được quản lý.
- [ ] Không dùng `Thread.sleep` để chờ race, cron hay eventual consistency.
- [ ] Không log secret, bearer token, API keys hoặc PII thật.
- [ ] RequestId và correlationId synthetic dùng cho log/trace, không làm metric tag cardinality cao.
- [ ] Kết luận ghi **đã chứng minh** và **chưa chứng minh** thay vì tuyên bố hệ thống “chịu tải tốt” từ integration test.
- [ ] Có owner/action rõ khi performance regression hoặc business invariant failure xuất hiện.

## 21. Ghi nhớ

**Integration test** trả lời câu hỏi *“Các thành phần có phối hợp đúng theo business contract và transaction boundary hay không?”*; **load test** trả lời *“Với một workload, dataset, thời gian và môi trường đã xác định, hệ thống vận hành nhanh, ổn định và chịu tải đến đâu?”*. Hai request cùng tranh một suất là đủ để thử **một concurrency invariant** khi có barrier và PostgreSQL thật; nó không đo p95 ở 200 RPS. Ngược lại, p95 đẹp dưới load không bảo đảm không có double booking, lost event hoặc idempotency bug. Hãy dùng **JUnit, Spring TestContext, Testcontainers, fixture và commit assertions** cho correctness; dùng **load generator, realistic workload, percentiles, resource metrics và baseline** cho performance. Gắn từng kết luận với bằng chứng đúng phạm vi để CI vừa ổn định vừa có giá trị kỹ thuật.
