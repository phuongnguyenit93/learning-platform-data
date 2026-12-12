# Chờ trạng thái bằng polling có giới hạn và thông báo lỗi rõ

## 1. Vì sao integration test cần chờ mà vẫn phải xác định?

Hãy xét một yêu cầu tạo đơn hàng:

~~~text
POST /orders
  → Order API validate và ghi PostgreSQL
  → transaction COMMIT (order PENDING + outbox)
  → outbox relay gửi Kafka record OrderCreated
  → consumer đọc, cập nhật inventory/payment
  → order chuyển CONFIRMED
  → projection/read API được cập nhật
~~~

Một integration test có thể nhận `202 Accepted` khi order mới ở `PENDING`. Dòng kiểm thử ngay sau đó:

~~~java
assertThat(orderRepository.findStatus(orderId))
    .isEqualTo("CONFIRMED");
~~~

có thể thất bại mặc dù hệ thống đúng, vì listener ở một thread/process khác chưa commit. Nếu thay bằng:

~~~java
Thread.sleep(5000);
assertThat(orderRepository.findStatus(orderId))
    .isEqualTo("CONFIRMED");
~~~

test lại thành câu đố về tốc độ CI: 5 giây có thể thừa trên máy cá nhân nhưng thiếu trên runner tải cao. Khi fail, thông báo “expected CONFIRMED but was PENDING” cũng chưa đủ để biết broker chưa nhận record, consumer chưa ready, database rollback hay projection chậm.

Giải pháp là **polling có giới hạn** (*bounded polling*): đọc trạng thái tại một ranh giới quan sát có ý nghĩa, lặp lại trong một **deadline hữu hạn**, ngừng ngay khi predicate đạt, và khi hết hạn cung cấp **bằng chứng cuối cùng + ngữ cảnh truy vết** thay vì chỉ báo “timed out”.

Bài này thuộc chương **Thời gian và tính xác định**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt polling, sleeping, callback/event synchronization, retry command và timeout tổng.
2. Chọn **predicate nghiệp vụ** thay vì đợi một method invocation hoặc một số mili-giây cố định.
3. Xác định deadline, interval và retry/fail-fast theo ý nghĩa lỗi.
4. Viết bài kiểm thử Awaitility/JUnit/Spring Boot có kiểm soát cho PostgreSQL, API, Kafka và read projection.
5. Tổ chức diagnostics để khi chờ hết hạn biết **đang ở trạng thái nào**, **lần đọc cuối ra sao**, **bước nào chưa hoàn tất**.
6. Viết negative assertion cần quan sát trong cả một khoảng, không nhầm “chưa thấy” với “không thể xảy ra”.
7. Tránh poll làm thay đổi hệ thống: tiêu thụ message, gây side effects, giữ transaction cũ hoặc đè concurrency.
8. Kiểm soát clock, scheduling, job lifecycle, cancellation và cleanup khi test timeout.
9. Chọn mức đầu tư/time budget phù hợp CI và phân biệt test flaky với bug liveness thực.

## 2. Định nghĩa chính xác một vòng chờ có giới hạn

Một vòng chờ đúng cần có tối thiểu sáu thành phần:

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| **Trigger** | Hành động nào bắt đầu workflow? Có chắc đã commit/ACK chưa? |
| **Observation** | Đọc nguồn nào? API, PostgreSQL, Redis, job table hay provider stub? |
| **Predicate** | Điều kiện nào chứng minh trạng thái mong muốn thực sự đã đạt? |
| **Deadline** | Chờ tối đa bao lâu theo monotonic elapsed time? |
| **Sampling policy** | Poll từ khi nào, khoảng cách bao nhiêu, có backoff không? |
| **Failure evidence** | Khi hết hạn, in ra IDs, last state, exception, attempts và các mốc đã thấy như thế nào? |

Giả mã:

~~~text
trigger()
deadline = now_monotonic() + max_wait
last_observation = none

repeat:
    observation = read_business_state()
    if observation satisfies expected_predicate:
        return PASS

    if observation is terminal_impossible_state:
        fail immediately with business diagnostics

    if monotonic_now() >= deadline:
        fail with context + last_observation

    wait at most min(poll_interval, remaining_deadline)
~~~

Không cần dùng đúng một thread độc lập để làm vòng chờ. Thư viện Awaitility, một helper custom, hoặc query-status API client đều có thể hiện thực; điều quyết định là **semantics**.

### 2.1. Bounded polling khác gì retry một thao tác ghi?

Polling nên đọc trạng thái mà **không tạo thêm business effects**. Lặp:

~~~java
await().untilAsserted(() -> {
    orderService.createOrder(command); // Sai: mỗi poll là một lệnh mới.
    assertThat(queryOrderStatus()).isEqualTo("CONFIRMED");
});
~~~

có thể tạo nhiều orders/events. Đúng hơn là **trigger một lần**, lưu `orderId`/`eventId` rồi chỉ đọc trong vòng chờ:

~~~java
UUID orderId = submitOrderOnce();

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readStatus(orderId)).isEqualTo("CONFIRMED"));
~~~

Retry command có thể hợp lệ với idempotency key và retry policy riêng, nhưng đó là một *test case khác*. Không để sự lặp của assertion vô tình quyết định số business invocations.

### 2.2. Bounded polling khác gì timeout của từng lời gọi?

Ví dụ:

- Tổng deadline integration assertion = 12 giây.
- Mỗi HTTP/DB read timeout tối đa = 1 giây.
- Poll interval khoảng = 150–300 ms.
- Service under test có retry riêng, không do test tự tăng.

Nếu một DB call có timeout **30 giây** trong khi Awaitility atMost **12 giây**, một vòng polling có thể bị kẹt và đường thất bại trở nên khó đoán. Cần cấu hình timeout tầng kết nối/query/client thích hợp với **remaining budget**; Awaitility không thay thế socket, JDBC statement hoặc transaction timeouts.

### 2.3. Đồng hồ nào dùng để đo deadline?

Đo elapsed time bằng **monotonic clock** như `System.nanoTime()` (hoặc timer monotonic được thư viện quản lý), không tự so sánh `LocalDateTime.now()` trong vòng chờ. Đồng hồ hệ thống có thể bị điều chỉnh NTP/VM; `LocalDateTime` còn chịu ảnh hưởng timezone/DST. `Clock` có thể inject để quyết định *business event time*; deadline của test cần một nguồn elapsed time không bị clock business test giả mạo làm đứng yên.

## 3. Chọn điều kiện chờ từ contract, không từ cơ chế

### 3.1. Điều kiện yếu và điều kiện mạnh

| Điều kiện đang chờ | Điều chứng minh được | Khoảng trống |
| --- | --- | --- |
| `Thread.sleep(2000)` hoàn tất | Test đã đợi 2 giây | Không có kết quả nghiệp vụ |
| `kafkaTemplate.send().get()` thành công | Broker đã ACK theo acks config | Consumer chưa chắc xử lý |
| Consumer listener được gọi | Method execution bắt đầu | DB có thể rollback |
| Kafka committed offset tăng | Consumer tiến bộ tại broker | External side effect có thể sai |
| DB row order = CONFIRMED | Trạng thái order đã persist | Payment/inventory có thể sai |
| Projection = CONFIRMED | Read model đã hội tụ tại thời điểm đọc | Có thể bị event cũ ghi lùi |
| Order + reservation + payment ledger cùng thỏa invariant | Nhiều nguồn thỏa điều kiện mong muốn | Chưa chứng minh mọi interleaving |
| Job = SUCCEEDED và artifact readable | Business result đã sẵn sàng theo scope | Download auth/tenant vẫn cần test |

**Hãy chọn ranh giới authoritative của bất biến đang bảo vệ.** Nếu bài test là “consumer cập nhật order”, query committed PostgreSQL row. Nếu là “API đọc cuối cùng hội tụ”, poll HTTP GET qua security/filter/cache. Nếu là “payment không double-charge”, kiểm remote provider simulator ledger sau khi các attempts kết thúc; Kafka offset hoặc Java mock count không đủ.

### 3.2. Predicate phải nói được tên đơn và tenant

Tránh poll một global counter:

~~~java
await().until(() -> jobRepository.countCompleted() > 0);
~~~

Một job từ test khác có thể làm predicate true. Thay bằng:

~~~java
await().untilAsserted(() ->
    assertThat(jobRepository.findStatus(tenantId, jobId))
        .isEqualTo(JobStatus.SUCCEEDED));
~~~

Fixture IDs nên tự sinh theo scenario: `tenantId`, `orderId`, `eventId`, `requestId`, `jobId` và Kafka topic/group. Không dùng một ID mutable cố định cho toàn suite song song.

### 3.3. Khi nào kiểm trạng thái cuối, khi nào kiểm toàn invariant?

Giả sử order `CONFIRMED` khi đã có inventory reservation và payment authorization. Predicate mạnh hơn:

~~~text
order(O).status == CONFIRMED
AND inventory.reservation(O).state == ACTIVE
AND payment.intent(O).state == SUCCEEDED
AND payment.successfulChargeCount(O) == 1
~~~

Nếu mỗi hệ thống được cập nhật bất đồng bộ, có thể **đợi convergence** của các facts hợp lệ, nhưng đừng để việc “chờ tới khi tất cả cuối cùng đúng” che một safety violation đã xảy ra trước đó (ví dụ double-charge rồi refund). Cần ledger hoặc DB constraints/test fault injection để phát hiện những vi phạm có thể biến mất trước lần đọc cuối.

## 4. Đơn vị thời gian: deadline, interval và số lượt thăm dò

Giả sử:

- `T_max` = 10 giây.
- `pollDelay` = 0 (poll ngay hoặc khi scheduler sẵn sàng).
- `pollInterval` = 200 ms.
- Mỗi read mất khoảng 20 ms.

Vòng chờ sẽ thử nhiều lần, dừng ngay khi thành công. Đừng đưa ra con số tuyệt đối “chắc chắn có 50 lần”: thư viện có overhead, callback có thể mất thời gian, OS scheduling và container có thể chậm. Số lượt thực được đo/ghi trong diagnostics.

### 4.1. Tính deadline từ budget của CI

Một cách chọn:

~~~text
End-to-end expected local p99 = 2.5s
Observed busy-CI p99      = 5s
Reasonable IT deadline   = 10–15s
Read timeout             = <= 1s
Poll interval            = 100–300ms
~~~

Các số là **ví dụ thiết kế**, không phải cấu hình bắt buộc. Nếu test trên Kafka Testcontainers khởi động broker trong vòng chờ business outcome, phải tách **infrastructure startup** khỏi **processing deadline** để biết timeout do môi trường hay nghiệp vụ.

### 4.2. Deadline không phải thời gian ngủ tối thiểu

`atMost(10s)` nghĩa là **không chờ lâu hơn giới hạn theo semantics thư viện**, không phải luôn đợi đủ 10s. Điều kiện đạt sau 200 ms thì test nên đi tiếp. Đặt `Thread.sleep(10000)` là phạt tất cả happy paths.

### 4.3. Poll quá dày có tác dụng ngược

Poll mỗi 1 ms trên PostgreSQL table lớn có thể:

- Gây contention, saturate connection pool.
- Làm CPU/IO tăng khiến consumer chậm hơn.
- Biến một lỗi performance thành timeout ngẫu nhiên.
- Tạo logs quá nhiều nếu mỗi poll ghi stack trace.
- Gây rate limit nếu poll external HTTP API.

Tăng interval phù hợp với thời gian xử lý expected, giới hạn query scope/index, đọc projection read-only và tránh N+1 queries trong mỗi vòng.

### 4.4. Poll quá thưa làm test khó chẩn đoán

Nếu deadline 5 giây và interval 4 giây, test có thể chỉ quan sát hai trạng thái. Với workflow có nhiều transitions nhanh, số observations quá ít sẽ bỏ mất mốc hữu ích. Muốn chứng minh **state transition history**, hãy dùng event/attempt ledger thay vì cố poll thật nhanh để bắt mọi trạng thái.

## 5. Mô hình chờ có state machine: thành công, tiếp tục, sai ngay

Không phải mọi trạng thái khác expected đều nên được retry cho tới timeout.

~~~mermaid
flowchart TD
    A[Trigger once] --> B[Read observation]
    B --> C{Read successful?}
    C -->|No, transient error| D[Record diagnostic]
    C -->|No, fatal error| F[Fail fast]
    C -->|Yes| E{Business state?}
    E -->|Desired| P[Pass]
    E -->|Retryable intermediate| D
    E -->|Terminal impossible| F
    D --> G{Deadline passed?}
    G -->|No| H[Bounded wait]
    H --> B
    G -->|Yes| T[Timeout with evidence]
~~~

Ví dụ export job:

- `QUEUED`: tiếp tục chờ.
- `RUNNING`: tiếp tục chờ.
- `RETRY_WAIT`: tiếp tục chờ nếu retry policy cho phép và deadline test đủ.
- `SUCCEEDED`: thành công **chỉ sau khi artifact thực sự đọc được** nếu đó là contract.
- `FAILED` hoặc `CANCELLED` khi mong SUCCEEDED: **fail fast**, kèm error code/attempts.
- PostgreSQL “table not found”: lỗi migration, **fail fast** thay vì retry mù.
- HTTP 503 ngắn hạn ở read endpoint: có thể retry trong deadline.
- HTTP 403 với test actor được kỳ vọng có quyền: **fail fast**; không giả định quyền sẽ tự xuất hiện sau vài giây.
- HTTP 404 của resource mới được tạo: có thể tạm thời do eventual visibility **chỉ khi contract cho phép**; nếu resource authoritative đã commit mà API không tồn tại, cần phân biệt từng boundary.

### 5.1. Terminal failure không được đổi thành timeout chung

Phản mẫu:

~~~java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readJobStatus(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

Nếu job đã `FAILED` từ giây thứ nhất, test vẫn có thể poll đến giây thứ mười rồi báo expected SUCCEEDED but FAILED. Cần một helper phân loại terminal state và ném exception được cấu hình fail-fast ngay, hoặc mã hóa condition để dừng bằng logic thích hợp của thư viện.

### 5.2. “Lỗi đọc tạm thời” phải có danh sách cụ thể

Đừng `catch (Exception ignored)` trong predicate. Nó có thể che:

- SQL sai column.
- Credentials sai.
- JSON deserialization sai schema.
- NullPointerException trong mapper.
- ClassCastException do code test lỗi.
- Authentication/authorization failure.

Chỉ ignore/retry các exception thực sự expected **tại boundary đang poll**; ngoài ra fail ngay để tránh một timeout dài vô ích.

## 6. Mẫu Awaitility chuẩn cho JUnit 5 + Spring Boot

Awaitility diễn đạt condition-based waiting:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void eventuallyTransitionsToConfirmed() {
    UUID orderId = submitOrderAndCommitOnce();

    await("order transitions to CONFIRMED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderRow row = queryOrder(orderId);
            assertThat(row.status()).isEqualTo("CONFIRMED");
        });
}
~~~

`submitOrderAndCommitOnce()` và `queryOrder()` là helpers của test project, không phải API có sẵn. Một đoạn dùng `untilAsserted` sẽ retry assertion failures theo Awaitility contract cho đến khi pass hoặc timeout. Những lỗi lập trình/DB mapping không nên được âm thầm coi như eventual state; xem phân loại exception ở các mục sau.

### 6.1. Có thể dùng alias để đọc kết quả CI

~~~java
await("payment intent " + intentId + " reaches SUCCEEDED")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(readPaymentStatus(intentId))
            .isEqualTo(PaymentStatus.SUCCEEDED));
~~~

Tên condition sẽ xuất hiện trong failure diagnostics của Awaitility. Dùng synthetic IDs (không PII/tokens).

### 6.2. Không lạm dụng await default toàn cục

Nếu tùy ý đặt defaults 60 giây cho toàn test suite, mỗi lỗi có thể tốn 60 giây, làm build chậm. Ưu tiên defaults theo nhóm test/boundary có tên; đặt per-test deadline cho scenarios đặc biệt. Nếu project cần global defaults, ghi rõ trong convention và cho phép override theo test.

### 6.3. Dùng Duration thay số không rõ đơn vị

Ưu tiên:

~~~java
.atMost(Duration.ofSeconds(10))
.pollInterval(Duration.ofMillis(150))
~~~

hơn là helper `waitFor(10000, 150)` không biết số đầu là milliseconds hay seconds. Tránh truyền epoch timestamps làm deadline khi thư viện mong duration.

### 6.4. Đừng kết hợp hai timeout chồng chéo vô thức

Ví dụ JUnit `@Timeout(5)` bao một Awaitility `atMost(15s)`. JUnit có thể ngắt test trước khi Awaitility tạo diagnostic hữu ích và trước khi cleanup. Xác định **thứ tự budget**: infrastructure startup, assertion deadline, JUnit method timeout, build runner timeout. JUnit timeout nên đủ dư để chạy assertion, diagnostics và cleanup nhưng vẫn hữu hạn.

## 7. Spring TestContext + PostgreSQL Testcontainers: test commit thật

Với Spring Boot 3.x/JUnit Jupiter, một lớp kiểm thử có thể dùng PostgreSQL Testcontainers:

~~~java
@SpringBootTest
@Testcontainers
class OrderStatePollingIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderCommandService command;

    @Test
    void eventuallySeesCommittedOrderOutcome() {
        UUID tenantId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        UUID orderId = command.submit(tenantId, requestId);

        await("committed state for order " + orderId)
            .atMost(Duration.ofSeconds(10))
            .pollInterval(Duration.ofMillis(150))
            .untilAsserted(() -> {
                String state = jdbc.queryForObject("""
                    SELECT status
                    FROM orders
                    WHERE id = ? AND tenant_id = ?
                    """, String.class, orderId, tenantId);

                assertThat(state).isEqualTo("CONFIRMED");
            });
    }
}
~~~

Đây là **fragment kiến trúc**, không phải một project độc lập có thể chạy nguyên khối: cần migrations, business worker, cấu hình transaction/fixture, Spring beans, imports và dependencies phù hợp. Nếu order chưa có row ở lần poll đầu, `queryForObject` có thể ném `EmptyResultDataAccessException`. Nếu visibility của row là eventual theo contract, dùng `COUNT(*)`/`query(...).stream().findFirst()` để biểu diễn trạng thái chưa tồn tại rõ ràng, không ignore mọi data-access exceptions.

### 7.1. Điều gì thực sự được kiểm?

Ví dụ này bảo vệ **order status trong PostgreSQL đã commit và nhìn thấy từ polling transaction**. Nó chưa tự chứng minh:

- Kafka record đã đi qua broker nếu business worker dùng cơ chế khác.
- Inventory/payment không double-effect.
- Redis/read API đã đồng bộ.
- Một event cũ sẽ không ghi lùi state sau khi assertion pass.

Test khác cần có nếu những bất biến đó thuộc phạm vi bảo vệ.

### 7.2. Test không nên bọc cả method trong transaction rollback

Một JUnit method gắn `@Transactional` có thể giữ fixture insert chưa commit. Background consumer thread dùng connection khác sẽ không thấy row đó theo isolation thông thường. Poll từ test thread cũng có thể đọc state trong transaction cũ, làm chệch oracle.

Nếu cần seed dữ liệu, dùng `TransactionTemplate` để commit một fixture trước khi trigger hoặc không annotate method với `@Transactional`; cleanup theo IDs thay vì tin test rollback sẽ xóa mọi side effects Kafka/HTTP.

### 7.3. Poller cần lấy snapshot mới

Mỗi lần poll nên mở query/transaction read-only mới phù hợp với datasource. Nếu JPA persistence context giữ cùng entity managed qua các polls, `findById()` có thể trả object cache cũ. Dùng `JdbcTemplate` hoặc repository + clear/new transaction rõ; không giả định lặp gọi repository trên cùng persistence context sẽ đọc DB mới.

## 8. Bounded polling trên HTTP read API

Một workflow trả `202 Accepted` và `Location` đến status endpoint:

~~~http
POST /api/orders
Idempotency-Key: 8c5d6e3a

HTTP/1.1 202 Accepted
Location: /api/orders/0fe74a9b/status

{"orderId":"0fe74a9b","status":"PENDING"}
~~~

Client/test cần poll status endpoint để kiểm contract end-to-end. Với MockMvc:

~~~java
@Test
void orderStatusApiEventuallyConfirms() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID orderId = submitOrderOnce(tenantId);

    await("order status API: " + orderId)
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            mvc.perform(get(
                    "/api/tenants/{tenant}/orders/{id}/status",
                    tenantId, orderId)
                .with(testUserForTenant(tenantId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderId")
                    .value(orderId.toString()))
                .andExpect(jsonPath("$.status")
                    .value("CONFIRMED"));
        });
}
~~~

Các helpers/security request postprocessors là project-specific. Nếu API thật chạy qua HTTP server và filter stack network, dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` cùng `TestRestTemplate`/`WebTestClient` theo loại ứng dụng. MockMvc thực thi Spring MVC chain trong process nhưng không thay kiểm transport/network khi đó là yêu cầu.

### 8.1. API có thể 404 trước khi projection xuất hiện

Nếu status API đọc projection eventual, 404 có thể là trạng thái tạm nếu contract cho phép “resource not projected yet”. Đừng vô tình cho 404 bằng cách ignore mọi assertion cho đến timeout mà không log. Ghi last HTTP status/body và xử lý:

~~~text
200 + PENDING  → continue
200 + CONFIRMED → success
200 + FAILED   → fail fast
404 newly accepted, projected-later → continue if documented
401/403        → fail fast
500            → diagnostic; retry only if transient policy
~~~

### 8.2. Status API và source-of-truth khác nhau

Một test query PostgreSQL và thấy CONFIRMED không chứng minh API đọc đúng tenant/cache. Ngược lại API trả CONFIRMED có thể được mock/stale. Chọn oracle theo mục tiêu: nếu kiểm projection → API, đọc API và đối chiếu nguồn DB khi cần; nếu kiểm consumer transaction → DB, tập trung DB.

### 8.3. Đừng poll endpoint gây side effect

Một GET status endpoint nên safe/read-only. Nếu API GET vô tình chạy `ensureProcessed()`/enqueue lại job ở mỗi lần đọc, polling làm workload tăng và khiến test không còn quan sát thụ động. Test có thể phát hiện bằng command/dispatch ledger: số business effects không tăng theo số polls.

## 9. Kafka: producer ACK không phải business completion

Một test gửi event:

~~~java
kafkaTemplate.send(topic, orderId.toString(), payload)
    .get(10, TimeUnit.SECONDS);
~~~

Lệnh này đợi Kafka producer future theo policy ACK, không bảo đảm:

- Listener đã được assigned partition.
- Consumer đã poll record.
- Deserializer thành công.
- Consumer handler đã commit DB.
- Offset được commit.
- Downstream API/cache đã hội tụ.

Thiết kế đúng là tách mốc:

~~~text
1. Test tạo committed fixture/order.
2. Chờ Kafka topic + listener readiness nếu cần.
3. Produce event E một lần và đợi broker ACK.
4. Poll authoritative DB row theo orderId/eventId.
5. Nếu scope yêu cầu, poll read API/projection.
6. Assert no duplicate side effects.
7. Stop owned background tasks rồi cleanup.
~~~

### 9.1. Không dùng consumer observer cùng group

Một test consumer dùng **cùng Kafka group** với application listener có thể tranh assignment, làm handler không nhận record. Nếu cần kiểm record tại broker, observer dùng group riêng/assigned partitions và offsets phù hợp, hoặc tận dụng broker metadata. Polling **consumer business state** ở database thường an toàn và có ý nghĩa hơn.

### 9.2. Với RabbitMQ, không basicGet trên service queue để thăm dò

Một `basicGet` có thể nhận và lấy mất delivery mà service listener cần xử lý; ngay cả với requeue, bạn đã thay đổi timing/ordering của test. Dùng DB state, application completion probe hoặc management metrics read-only. Đừng coi `queue ready=0` là business completion: message có thể unacked, dead-lettered hoặc không route.

### 9.3. Chờ listener assignment trước khi send

Với Kafka `auto.offset.reset=latest`, listener tạo initial position sau khi record đã được append có thể bỏ lỡ event. Dùng per-test topic + `earliest` và rõ ownership, hoặc chờ assignment/position barrier trước produce. Polling DB state 30 giây không sửa được một event đã bị bỏ qua vì setup sai.

## 10. PostgreSQL: transaction visibility và stale snapshot

Nếu consumer cập nhật PostgreSQL nhưng test chưa thấy, trước tiên xác định **ai đang giữ transaction** và **query đọc snapshot nào**.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as Command service
    participant DB as PostgreSQL
    participant W as Background worker
    T->>C: Create order
    C->>DB: INSERT order in uncommitted transaction
    C->>W: Trigger async work too early
    W->>DB: SELECT order by ID
    DB-->>W: Not visible / not found
    C->>DB: COMMIT
    T->>DB: Poll order status
    DB-->>T: PENDING
~~~

Khi worker được kích hoạt **trước** DB commit, nó có thể truy vấn order chưa tồn tại đối với transaction của mình. Bài test có thể chờ rất lâu nhưng không sửa được kiến trúc. Dùng trigger sau commit hoặc transactional outbox khi task cần durable:

~~~java
@Transactional
public UUID createOrder(CreateOrder command) {
    UUID orderId = orderRepository.insert(command);
    applicationEventPublisher.publishEvent(
        new OrderCreatedEvent(orderId));
    return orderId;
}

@Async("orderExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void whenCommitted(OrderCreatedEvent event) {
    processor.process(event.orderId());
}
~~~

Ví dụ minh họa; listener phải ở Spring-managed bean, event/wiring hợp lệ. `@TransactionalEventListener(AFTER_COMMIT)` **không** thay thế outbox khi workflow phải chống mất event nếu JVM crash giữa DB commit và in-memory dispatch.

### 10.1. Test-managed transaction có thể giấu fixture

~~~java
@SpringBootTest
@Transactional
class MisleadingIT {
    @Test
    void createAndAwait() {
        orderRepository.save(new Order(...));
        sendKafkaEvent();
        await().untilAsserted(() -> assertThat(
            readConsumerOutcome()).isEqualTo("DONE"));
    }
}
~~~

Transaction của test method có thể chưa commit khi consumer chạy ở thread riêng. Consumer không thấy fixture, hoặc test thấy entity cache trong chính transaction của mình. Seed bằng `TransactionTemplate.execute` rồi commit trước trigger; query bằng transaction mới/JdbcTemplate. Cleanup bằng IDs, không tin rollback test method sẽ xóa Kafka/HTTP side effects.

### 10.2. Isolation có thể giữ cùng snapshot qua mọi poll

Trong PostgreSQL `REPEATABLE READ`, các SELECT trong cùng transaction thường đọc snapshot cũ. Nếu vòng poll giữ transaction đó 10 giây, vẫn có thể không thấy update dù worker COMMIT.

- Query mỗi lần poll trong transaction mới phù hợp với oracle.
- Không giữ một JPA managed entity qua nhiều polls nếu muốn thấy state mới.
- Với JPA, dùng `EntityManager.refresh()`/`clear()` hoặc tách persistence context rõ.
- Với replica, xác định replication lag và source-of-truth.
- Không thay isolation production chỉ để làm test xanh.

### 10.3. Context cache và late background writes

Spring TestContext cache tái sử dụng ApplicationContext, trong khi workers có thể chạy qua nhiều test methods. Poll theo exact `tenantId/orderId`; dừng/đợi in-flight work trước cleanup. Mỗi test có fixture riêng nhưng cùng background scheduler vẫn có thể ghi trễ sau khi test trước hoàn tất.

## 11. Redis và read projection: chờ hội tụ đúng phiên bản

Sau order COMMIT:

~~~text
Authoritative DB: order O CONFIRMED version=3
Redis cache:      order O RESERVED version=2
Read API:         order O RESERVED version=2
~~~

Điều này có thể hợp lệ tạm thời theo eventual consistency. Poll:

~~~java
await("order projection version 3")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        OrderView view = api.getOrder(tenantId, orderId);
        assertThat(view.version()).isGreaterThanOrEqualTo(3L);
        assertThat(view.status()).isEqualTo("CONFIRMED");
    });
~~~

Nhưng một lần thấy version 3 chưa chứng minh event version 2 đến muộn không ghi lùi state. Nếu invariant yêu cầu monotonicity, inject event cũ **sau** event mới, xác minh consumer đã xử lý/skip và kiểm version guard.

### 11.1. Oracle độc lập với read API

Nếu test GET API hai lần rồi so sánh hai kết quả, đó không chứng minh projection đúng với authoritative DB. Để test convergence:

~~~text
expected = query authoritative PostgreSQL order O
wait until read API / projection(O) matches expected
and version >= committed expected version
~~~

Chờ authoritative state đạt terminal trước khi chụp expected nếu state vẫn đang thay đổi.

### 11.2. GET status phải read-only

Nếu mỗi GET vô tình enqueue refresh job, số business effects có thể tăng theo poll count. Test kiểm endpoint status không làm thay đổi outbox/job count trái contract; polling phải là observer.

### 11.3. Poll storm gây thêm flakiness

Nhiều tests cùng poll Redis miss mỗi vài mili-giây có thể saturate DB/connection pool, làm consumer chậm hơn. Dùng indexed query, poll interval vừa đủ, fixture IDs riêng và không fan-out hàng trăm GET trên mỗi vòng.

## 12. Thông báo timeout rõ: last observation và checkpoints

Một lỗi yếu:

~~~text
ConditionTimeoutException: Condition not fulfilled within 10 seconds.
~~~

Một lỗi giúp tìm nguyên nhân:

~~~text
IT_TIMEOUT condition=order-confirmation
tenantId=T orderId=O eventId=E
budget=12s interval=200ms observations=44
expected=CONFIRMED
lastOrderStatus=RESERVED lastOrderVersion=2
lastProjectionStatus=PENDING lastProjectionVersion=1
outboxDispatched=true (not consumer completion)
consumerLastError=PAYMENT_503 attempts=2
paymentIntentStatus=RETRY_WAIT
lastReadAt=2026-12-12T04:00:00Z
hint=inspect payment provider stub journal and retry policy
~~~

**Poll một nguồn cần thiết**; chỉ khi fail thu thêm snapshots read-only từ outbox/consumer/provider/cache. Nếu một diagnostic query unavailable, in `unavailable` thay vì thay exception gốc. Không log credentials, JWT, signed URLs hoặc PII thật.

### 12.1. Các trường nên có

| Trường | Công dụng |
| --- | --- |
| Condition alias, expected | Biết chính xác chờ gì |
| Tenant/job/order/event IDs | Khoanh phạm vi đúng fixture |
| Deadline, interval, attempt count | Phân biệt chậm với stuck poll |
| Last observed state/version | Phân biệt pending, absent, terminal failure |
| Last exception class/code | SQL mapping bug hay HTTP transient |
| Last successful checkpoint | API accepted, DB committed, Kafka ACK, consumer done |
| Next diagnostic hint | Chỉ boundary cần kiểm tra |

Không có bằng chứng thì ghi `unknown`; đừng suy ra consumer đã xử lý chỉ vì outbox dispatched.

### 12.2. Lưu snapshot an toàn bằng AtomicReference

Awaitility condition có thể chạy trên thread khác tùy cấu hình. Dùng immutable DTO + `AtomicReference` và `AtomicInteger`:

~~~java
AtomicReference<JobSnapshot> last = new AtomicReference<>();
AtomicInteger observations = new AtomicInteger();

try {
    await("report job " + jobId + " becomes SUCCEEDED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .until(() -> {
            JobSnapshot current = jobDao.read(tenantId, jobId);
            observations.incrementAndGet();
            last.set(current);

            if (current != null && (
                current.status() == JobStatus.FAILED ||
                current.status() == JobStatus.CANCELLED)) {
                throw new JobTerminalFailureException(
                    "Terminal state " + current.status() +
                    " errorCode=" + current.errorCode());
            }

            return current != null
                && current.status() == JobStatus.SUCCEEDED
                && storage.exists(current.resultKey());
        });
} catch (ConditionTimeoutException ex) {
    throw new AssertionError(
        "Job timeout tenant=" + tenantId +
        " job=" + jobId +
        " expected=SUCCEEDED+artifact-readable" +
        " observations=" + observations.get() +
        " last=" + safeDescribe(last.get()),
        ex);
}
~~~

`JobSnapshot`, `JobTerminalFailureException`, `jobDao`, `storage` và `safeDescribe` là abstractions project-specific; `storage.exists` cần per-call timeout và error classification. Terminal failure exception phải không bị cấu hình ignoreExceptions nuốt.

Ví dụ immutable snapshot:

~~~java
public record JobSnapshot(
    UUID id,
    JobStatus status,
    int attemptCount,
    String errorCode,
    String resultKey,
    Instant updatedAt
) {}
~~~

Đừng giữ một JPA managed entity mutable qua threads; tránh đưa secrets vào `toString()`. Khi condition timeout, bổ sung safe read-only snapshot của DB outbox, Kafka handler/assignment, provider stub journal, projection/Redis nếu cần.

### 12.3. Diagnostics cũng có timeout riêng

Một failure handler đừng làm CI treo trong lúc gọi debug endpoint unavailable. Giữ budget cho diagnostic collection; nếu không lấy được, in `diagnosticsUnavailable=connection-timeout` và giữ exception Awaitility gốc làm cause. Không gửi thêm Kafka events để “thử xem consumer có chạy” trong timeout handler, vì nó thay đổi state cần điều tra.

## 13. Fail-fast, retryable và unknown errors

Một vòng polling cần phân loại kết quả:

| Hiện tượng | Xử lý gợi ý | Điều kiện |
| --- | --- | --- |
| Job QUEUED / RUNNING | Continue | Chưa terminal |
| Job RETRY_WAIT | Continue | Recovery expected và budget còn |
| Job FAILED hoặc CANCELLED ngoài ý muốn | Fail fast | Không có recovery tự động hợp lệ |
| State transition trái policy | Fail fast | Đã có bằng chứng |
| HTTP 404 trên eventual read projection | Có thể continue | Contract cho phép materialize chậm |
| HTTP 401/403 với principal hợp lệ | Fail fast | Authorization là precondition |
| HTTP 429/503 read endpoint | Có thể retry | Theo quota/retry policy hữu hạn |
| Connection reset thoáng qua | Có thể retry | Infrastructure thực sự transient |
| SQL syntax/unknown column | Fail fast | Query/migration bug |
| JSON/schema deserialization sai | Fail fast | Contract bug |
| NullPointerException trong predicate | Fail fast | Test/code bug |
| DB query timeout | Retry hoặc fail | Per-call timeout, error classification rõ |
| Kafka producer ACK failed | Trigger failure | Không chuyển sang poll event chưa được gửi |

### 13.1. Không ignore tất cả exceptions

Phản mẫu:

~~~java
await().ignoreExceptions()
    .atMost(Duration.ofSeconds(30))
    .until(() -> repository.findStatus(id)
        .equals("SUCCEEDED"));
~~~

NPE hoặc query mapping bug có thể thành timeout 30 giây. Nếu phải ignore, giới hạn đúng exception:

~~~java
await("eventual projection")
    .ignoreExceptionsMatching(ex ->
        ex instanceof TransientDataAccessResourceException)
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readProjection(id).status())
            .isEqualTo("SUCCEEDED"));
~~~

Ví dụ này phụ thuộc Awaitility/Spring versions và classifier phù hợp với app. Không phải mọi `TransientDataAccessResourceException` đều an toàn để retry; đọc null phải biểu diễn absent rõ thay vì NPE.

### 13.2. Đừng ném AssertionError để “fail fast” trong untilAsserted

`untilAsserted` thường được thiết kế retry AssertionError cho đến khi hết deadline. Với terminal job FAILED, dùng unchecked exception riêng (không bị ignore) hoặc failFast facility của Awaitility theo phiên bản đã dùng:

~~~java
if (snapshot.status() == JobStatus.FAILED) {
    throw new JobTerminalFailureException(
        "jobId=" + snapshot.id() +
        " terminalCode=" + snapshot.errorCode());
}
~~~

Lỗi terminal cần giữ stack trace/IDs thay vì bị biến thành “not yet succeeded”.

### 13.3. Last transient error vẫn cần được giữ

Nếu read endpoint liên tục 503, timeout phải nói `lastHttpStatus=503` và tổng attempts, không chỉ `lastValue=null`. Lưu loại exception/code (đã redacted) của lần đọc cuối. Ghi logs theo rate limit, không spam toàn bộ stack trace mỗi poll.

## 14. Helper polling tự viết: monotonic deadline

Nếu project không dùng Awaitility, có thể viết helper đọc trạng thái và ngừng sau deadline:

~~~java
public final class Polling {
    public static <T> T until(
            String description,
            Duration maxWait,
            Duration interval,
            Supplier<T> read,
            Predicate<T> done)
            throws InterruptedException {

        if (maxWait.isNegative() || maxWait.isZero()
                || interval.isNegative() || interval.isZero()) {
            throw new IllegalArgumentException(
                "Positive durations required");
        }

        long started = System.nanoTime();
        long maxNanos = maxWait.toNanos();
        int attempts = 0;
        T last;

        for (;;) {
            attempts++;
            last = read.get();
            long elapsed = System.nanoTime() - started;

            if (done.test(last) && elapsed <= maxNanos) {
                return last;
            }

            long remaining = maxNanos - elapsed;
            if (remaining <= 0) {
                throw new AssertionError(
                    "Timeout condition=" + description
                    + " budget=" + maxWait
                    + " attempts=" + attempts
                    + " last=" + last);
            }

            TimeUnit.NANOSECONDS.sleep(
                Math.min(remaining, interval.toNanos()));
        }
    }
}
~~~

Cách dùng:

~~~java
JobSnapshot result = Polling.until(
    "export job " + jobId,
    Duration.ofSeconds(10),
    Duration.ofMillis(200),
    () -> jobDao.read(tenantId, jobId),
    s -> s != null && s.status() == JobStatus.SUCCEEDED);
~~~

Đây là **skeleton học tập**, chưa phải thư viện polling production. Cần bổ sung per-call timeout, transient classifier, fail-fast for terminal states, safe snapshot formatting, handling của `Duration.toNanos()` khi quá lớn, attempts/metrics và interruption. Một `read.get()` block vô hạn vẫn có thể làm helper không tuân deadline.

### 14.1. Kiểm deadline sau mỗi read

Nếu một poll bắt đầu ở giây 9 nhưng DB read mất 5 giây rồi trả success ở giây 14, helper chỉ kiểm deadline trước query sẽ pass sai. Code trên kiểm elapsed sau read, nhưng vẫn chưa **ngắt được JDBC call đang treo**. Cần per-call query timeout/socket timeout hợp lý, thường nhỏ hơn remaining budget.

### 14.2. Không nuốt Thread.interrupt

Sai:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException ignored) {
}
~~~

Đúng hơn: propagate `InterruptedException` hoặc restore `Thread.currentThread().interrupt()` nếu API không cho throws, rồi dừng và cleanup. Helper dùng sleep ngắn giữa các polls là hợp lệ; test `Thread.sleep(5000)` cố định rồi assert một lần là mẫu lỗi khác vì không kiểm condition.

### 14.3. Monotonic elapsed và business Clock là hai tầng

`System.nanoTime()` đo elapsed; `Clock` injected dùng cho business time như `job.availableAt <= clock.instant()`. Nếu business Clock fixed, job không tự trở nên due chỉ vì test poll 60 giây. Advance Clock/test scheduler một cách có kiểm soát.

## 15. Positive, negative và continuous assertions

**Positive:** “Trước deadline, job đạt SUCCEEDED.”

~~~java
await("job " + jobId + " succeeded")
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(readStatus(jobId))
            .isEqualTo(JobStatus.SUCCEEDED));
~~~

**Negative:** “Không có unauthorized charge trong một khoảng sau khi event bị reject.”

Đọc ledger một lần ngay sau send và thấy zero có thể pass dù charge xuất hiện 100 ms sau. Với Awaitility 4.x:

~~~java
await("no unauthorized charge in observation window")
    .during(Duration.ofSeconds(2))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(providerJournal.successfulCharges(intentId))
            .isZero());
~~~

`during` yêu cầu condition giữ đúng qua một khoảng lấy mẫu; nó **không** chứng minh không bao giờ có effect sau cửa sổ hoặc giữa hai samples. Kiểm phiên bản Awaitility thực tế.

### 15.1. Negative test phải có processing completion marker

Nếu gửi unauthorized Kafka event rồi thấy DB rows=0 trong 2 giây, test có thể pass chỉ vì consumer chưa nhận record. Cần:

1. Trigger E một lần, đợi producer ACK.
2. Đợi listener đã nhận và kết thúc reject/skip E, bằng audit/DLT hoặc test-owned completion probe.
3. Assert không có forbidden business effect ở authoritative ledger.
4. Nếu retries còn pending, đợi settle hoặc xác minh within observation window được xác định.
5. Cleanup theo eventId/tenantId.

**“Chưa thấy” khác “đã xử lý nhưng không tạo”**. Negative assertion không có completion evidence thường xanh giả.

### 15.2. Dùng fake Clock để kiểm không gửi sớm

~~~text
Clock = scheduledAt - 1 millisecond
Invoke trigger once → job count = 0
Clock = scheduledAt
Invoke trigger once → job count = 1
Invoke trigger again for same occurrence → count remains 1
~~~

Test này bảo vệ boundary của scheduler tốt hơn sleep đợi cron, nhưng kiểm trigger registration/cron annotation cần smoke test riêng.

### 15.3. Một cửa sổ không thay safety invariant

Nếu policy cấm `FAILED → CONFIRMED`, dùng DB/state machine guard, integration tests cho transition cấm và event replay. Một observation window dài không chứng minh mọi eventual deliveries trong tương lai sẽ bị chặn.

## 16. Stable condition và trạng thái dao động

Một condition có thể đúng thoáng qua rồi sai:

~~~text
t0: PENDING
t1: CONFIRMED
t2: RESERVED (stale event arrives)
t3: CONFIRMED (repair)
~~~

Positive await pass ở t1 không phát hiện downgrade t2. Phân biệt:

- **Eventually true:** từng thấy condition đúng trước deadline.
- **Eventually stable:** condition giữ đúng trong một cửa sổ ổn định.
- **Monotonic:** version/state không ghi lùi.
- **Never bad:** không có transition cấm được commit theo policy.

### 16.1. Kiểm state sau một event cũ đến muộn

~~~java
await("reaches CONFIRMED")
    .atMost(Duration.ofSeconds(10))
    .until(() -> readState(orderId).status() == CONFIRMED);

publishStaleEventAndAwaitHandling(orderId);

await("stays CONFIRMED after old event")
    .during(Duration.ofSeconds(1))
    .atMost(Duration.ofSeconds(2))
    .untilAsserted(() -> {
        OrderState state = readState(orderId);
        assertThat(state.status()).isEqualTo(CONFIRMED);
        assertThat(state.version()).isGreaterThanOrEqualTo(3L);
    });
~~~

`publishStaleEventAndAwaitHandling` cần chứng minh consumer đã xử lý/skip event cũ, không chỉ Kafka producer ACK. Một observation window hữu hạn không thể chứng minh mọi interleaving; version fence/audit ledger bổ sung evidence.

### 16.2. Poll không bắt được mọi transition ngắn

Nếu cần assert sequence `PENDING → RESERVED → CONFIRMED`, polling mỗi 100 ms có thể bỏ qua RESERVED chỉ tồn tại vài ms. Dùng transition audit/event ledger durable rồi kiểm ordering; tăng poll rate đến 1 ms không bảo đảm bắt được mọi state.

### 16.3. Read replicas có thể gây apparent regression

Hai GET liên tiếp trên read replicas khác nhau có replication lag khác nhau; test có thể thấy version 3 rồi version 2 dù primary chỉ tiến. Nếu contract yêu cầu monotonic client reads, test qua đúng routing topology. Nếu test worker commit, dùng primary DB làm oracle.

## 17. Causal ordering: chờ đúng hậu quả của trigger thuộc test

Một scenario có correlation/ownership IDs:

~~~text
tenantId = T
requestId = K
orderId = O
eventId = E
expectedVersion = V
~~~

Poll theo `(tenantId, orderId, expectedVersion)` hoặc `eventId`. Không poll global “ít nhất một order CONFIRMED” vì test khác có thể làm nó true.

### 17.1. Readiness race có thể khiến chờ mãi

~~~text
JUnit tạo Kafka topic T.
Producer gửi event E rồi nhận ACK.
Consumer group dùng auto.offset.reset=latest,
  nhưng chưa được assigned và chưa xác lập position.
Consumer khởi động sau khi E được append.
E không được xử lý.
JUnit poll DB 30 giây rồi timeout.
~~~

Timeout không sửa được record đã bị miss do setup. Nên đo riêng broker readiness, topic metadata, listener assignment/initial position, producer ACK, handler processing và DB commit. Dùng topic test-owned + earliest khi phù hợp hoặc đợi assignment trước produce.

### 17.2. Không để shared fixtures làm xanh giả

Một poll `countCompletedJobs() > 0` có thể thành công do job B của test khác. Mọi assertions/diagnostics phải filter theo IDs đúng scope. Với parallel tests, không dùng static mutable lastStatus và Kafka topic/group chung ngoài chủ đích.

### 17.3. Outbox dispatched khác consumer completed

`dispatched_at NOT NULL` chỉ chứng minh relay đánh dấu dispatch theo implementation; không chứng minh consumer đã commit. Nếu chờ business effect, poll DB/provider state; nếu chờ projection, poll read API. Tách checkpoints giúp timeout chỉ tới boundary chưa tiến triển.

## 18. Nhiều sources: đợi hội tụ mà không đòi snapshot bất khả thi

Một business outcome có thể yêu cầu:

~~~text
order.status == CONFIRMED
inventory.reservation == ACTIVE
payment.intent == SUCCEEDED
readProjection.version >= authoritative.version
~~~

Không có một distributed snapshot atomic mặc định cho PostgreSQL, HTTP provider, Kafka và Redis. Nếu đọc order version 3 rồi projection version 2, đó có thể là eventual lag hợp lệ. Nếu trong lúc poll order lên version 4, expected value thay đổi theo mỗi lần đọc khiến condition không bao giờ đạt.

### 18.1. Đợi checkpoint có nghĩa

1. Trigger command với requestId K.
2. Đợi authoritative order đạt terminal outcome ở version V.
3. Kiểm inventory/payment authoritative ledgers theo invariant.
4. Đợi read projection `version >= V` và status đúng, không đặt expected version thay đổi liên tục.
5. Nếu workflow có thể tiến tiếp, query lại source và kiểm state-machine policy.
6. Để kiểm lịch sử, đọc audit/event ledger thay vì cố bắt mọi transition bằng polling.

### 18.2. Await nhiều conditions khi thật sự cần

~~~java
await("order settled across DB and projection")
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        OrderState authoritative = readOrder(orderId);
        OrderView projection = readView(orderId);

        assertThat(authoritative.status())
            .isEqualTo(CONFIRMED);
        assertThat(projection.status())
            .isEqualTo(CONFIRMED);
        assertThat(projection.version())
            .isGreaterThanOrEqualTo(authoritative.version());
    });
~~~

Ví dụ này chỉ thích hợp khi authoritative state cuối ổn định. Nếu version còn tăng, chụp một checkpoint V sau terminal state rồi poll projection tới V.

### 18.3. Safety violation là fail-fast, không chờ “tự khỏi”

Nếu đã quan sát inventory reservedUnits vượt capacity, đó là trạng thái cấm, không phải “eventually consistent intermediate state”. Poller nên fail fast, giữ SQL/ledger evidence. Bounded polling dùng cho intermediate states hợp lệ, không dùng để che oversell hoặc double-charge.

## 19. Interval, backoff và jitter của chính vòng poll

Với tests ngắn, fixed interval 100–250 ms thường dễ hiểu. Nếu API có rate limit, dùng capped backoff:

~~~text
Attempt 1: immediate
Attempt 2: +100ms
Attempt 3: +200ms
Attempt 4: +400ms
Attempt 5: +800ms
Later: capped at 1s
Stop: at overall deadline
~~~

**Test polling backoff** khác **retry của service**: một bên đọc trạng thái, một bên có thể tạo business effect. Không dùng retries của điều kiện chờ để gửi command lần nữa.

### 19.1. Trade-offs

| Policy | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Fixed 100 ms | Phát hiện nhanh | DB/API query volume cao |
| Fixed 1 s | Giảm tải | Chậm phát hiện condition true |
| Exponential capped | Ít tải với workflow dài | Có thể miss transient state |
| State-aware polling | RETRY_WAIT thì đọc thưa | Thêm complexity |
| Completion signal | Hầu như không cần polling | Coupling và race observer |

Muốn bắt mọi transition ngắn, dùng event history thay vì poll dày. Interval là sampling policy, không phải chứng minh mỗi state đã xảy ra.

### 19.2. Jitter tránh thundering herd

Nhiều tests parallel với cùng interval 100 ms có thể đồng loạt đánh DB. Jitter nhỏ giúp giãn tải; nếu test backoff algorithm, inject seeded random hoặc kiểm bounds, không assert một thời lượng random chính xác.

### 19.3. Đếm actual observations

Một DB query có thể kéo dài 500 ms khi interval là 200 ms; số lần poll thực tế không bằng `deadline/interval`. Instrument attempts qua AtomicInteger hoặc condition listener. Nếu quá tải, giới hạn max attempts/rate và tối ưu read-only query.

## 20. Timeout nhiều tầng: đặt budget theo chuỗi phụ thuộc

Một integration test có thể có các phases:

~~~text
PostgreSQL/Kafka Testcontainers startup  45s
Spring context/migrations readiness     25s
Kafka listener assignment              10s
Business processing await              15s
Per JDBC/HTTP read                      1s
JUnit method timeout                   55s
CI job timeout                          5 min
~~~

Các con số chỉ minh họa; phases có thể nằm ngoài test method hoặc chạy overlap. Cần biết **mỗi timeout bao đoạn nào**. Hạ tầng phải ready trước khi trigger business request; đừng bắt business await ôm cả broker startup rồi báo “order chưa confirmed”.

### 20.1. Timeout hierarchy

- Socket/JDBC query timeout nhỏ hơn remaining business budget khi khả thi.
- Business await có deadline hữu hạn theo workload.
- JUnit `@Timeout` cần headroom cho assertion, diagnostics và cleanup.
- CI hard timeout là hàng rào cuối, không thay condition-based waiting.
- Một method `@Timeout(5s)` không nên bao `await().atMost(15s)` trừ khi chủ động muốn JUnit cắt trước và chấp nhận mất diagnostics.

### 20.2. Không có hard real-time guarantee

Synchronous DB/HTTP call có thể không phản hồi interruption tức thì; OS scheduling/container load có sai số. Một Java polling loop không chứng minh strict deadline tới mili-giây. Cấu hình per-call timeouts, test-level deadlines và CI hard limit; báo rõ nguyên nhân nếu per-call read bị block.

### 20.3. Kiểm chính polling helper

Một helper dùng chung nên có tests:

- Condition true ngay → không ngủ.
- False rồi true → pass sớm.
- Always false → timeout với last value/attempts.
- Terminal failure → fail fast, giữ stack trace.
- Transient error → retry có deadline.
- Thread interrupt → dừng/restore đúng semantics.
- Slow query → per-call timeout có tác dụng.
- Interval > remaining → không chờ vượt deadline.
- Diagnostic formatter null/secret → không làm lộ dữ liệu.

## 21. Virtual time, scheduler và monotonic wait

Một ứng dụng dùng `@Scheduled`/`available_at` có thể inject business `Clock`:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-01-02T10:00:00Z"),
    ZoneOffset.UTC);

boolean due = !job.availableAt().isAfter(fixed.instant());
~~~

Nếu Clock fixed, job không tự đến hạn dù JUnit poll 60 giây. Test:

~~~text
Clock = T0; job availableAt = T0+60s.
Invoke due-job scan → job not eligible.
Advance controllable Clock to T0+60s.
Invoke scan → job eligible.
Await worker result with real monotonic elapsed deadline.
~~~

Đây là hai clock khác nhau: virtual business time quyết định eligibility, monotonic elapsed test chờ execution. Không sleep thời gian cron/backoff production trong CI.

### 21.1. Clock bean không điều khiển tất cả schedulers

`@Scheduled`/TaskScheduler hoặc Quartz có thể dùng internal clock riêng, không tự nhận `Clock` mà business service inject. Tách due scan thành service có thể gọi trực tiếp, dùng controllable scheduler hoặc supported test hooks. Một smoke test registration có thể kiểm cron/wiring mà không đợi đến giờ thật.

### 21.2. Zone và DST

Cron theo local time có thể gặp giờ không tồn tại hoặc trùng khi DST. Định nghĩa schedule occurrence và test với `ZoneId`/`ZonedDateTime`; elapsed Awaitility vẫn monotonic và không phụ thuộc DST/NTP.

### 21.3. Reactor virtual time chỉ có hiệu lực trong boundary tương ứng

`StepVerifier.withVirtualTime` có thể điều khiển Reactor schedulers đúng setup, nhưng không tự tăng thời gian PostgreSQL, Redis TTL, Kafka broker, network hoặc scheduler hardcoded. Khi có Testcontainers thật, ghi rõ boundary nào virtual và boundary nào vẫn wall time.

## 22. Concurrency: polling không được tranh consumer hoặc cleanup quá sớm

Các tests chạy song song có thể chia chung static counter, Kafka group, RabbitMQ queue, Redis key, job table row hoặc một scheduler quét mọi jobs. Nếu test A poll `countCompletedJobs()>0`, một job của B có thể làm A pass. Poll theo IDs đúng scope và resource ownership.

### 22.1. Latch tạo race, polling xác minh outcome

~~~text
Worker A nhận event E → pause tại checkpoint.
JUnit biết A đã đến checkpoint qua CountDownLatch.
Worker B/transaction thực hiện thay đổi cạnh tranh.
JUnit release A.
Await bounded business state.
Assert invariant + audit attempts.
~~~

Latch/barrier điều khiển thứ tự deterministic, polling chờ kết quả sau khi workflow được thả. `Thread.sleep` để “hy vọng race” không đáng tin.

### 22.2. Không poll bằng competing consumer

Kafka observer với cùng group ID có thể tranh assignment với service listener. RabbitMQ `basicGet` trên service queue có thể lấy delivery mà handler cần nhận. Dùng DB read-only probe, test-owned completion signal hoặc Kafka observer group riêng với offsets có chủ đích.

### 22.3. Timeout không có nghĩa background worker đã dừng

Sau await timeout, listener có thể tiếp tục xử lý E và ghi DB. Dừng owned worker/producer/scheduler rồi chờ completion/cancel có deadline trước khi cleanup fixture. Không stop global context dùng chung bởi parallel tests ngoài ownership.

## 23. Phân loại CI flakes theo last checkpoint

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng nên lấy |
| --- | --- | --- |
| Không có row từ đầu | Trigger chưa COMMIT/rejected | HTTP status, transaction/outbox |
| Row PENDING mãi | Relay/consumer chưa chạy | Outbox, broker ACK, assignment |
| Row RESERVED mãi | Payment retry/compensation stuck | Provider ledger, retry state |
| DB CONFIRMED, API vẫn PENDING | Projection/cache lag | Version, Redis key |
| API 404 mãi | Wrong tenant/ID/routing | Auth, URL, authoritative row |
| API 403 ở mọi poll | Test identity sai | Principal/authorization |
| Kafka ACK nhưng DB không đổi | Listener chưa assigned/wrong topic | Group/topic/offset logs |
| Rabbit ready=0, DB chưa commit | Unacked/DLT/unroutable | Queue state, listener logs |
| Query mãi cùng value | REPEATABLE READ/JPA stale entity | Transaction/persistence context |
| Mỗi poll rất lâu | Pool starvation/query timeout | Latency, connection metrics |
| Chỉ fail khi chạy full suite | Shared fixture/late listener | IDs, context cache, cleanup |
| CI bận mới timeout | Resource contention | CPU/Docker/readiness |
| Exception thành timeout | ignoreExceptions quá rộng | Last exception class/stack |
| State vừa đúng rồi sai | Stale event/replica | Version history |
| CI treo sau test fail | Latch/executor chưa release | Thread dump/shutdown state |

### 23.1. Timeout khi nào là bug thật?

Trigger đã commit, dependencies khỏe và business deadline đã cam kết, nhưng order không đạt terminal outcome → có thể là liveness failure. Nếu observed oversell/double-charge, đó là safety violation phải fail fast; tăng deadline không giải quyết.

### 23.2. Khi nào setup của test sai?

Nếu gửi Kafka record trước listener assignment với latest, event có thể bị miss. Nếu fixture trong transaction chưa commit, consumer không nhìn thấy. Nếu polling giữ JPA entity managed cũ, observer không thấy update. Sửa readiness/transaction/read path trước khi tăng timeout.

### 23.3. Rerun không thay root-cause analysis

Chạy lại một flaky test có thể xanh vì timing khác. Giữ first-failure evidence và tỷ lệ rerun; không coi rerun pass là proof of deterministic correctness.

## 24. Example: HTTP 202 → job execution → artifact

Luồng report export:

~~~text
POST /reports → 202 + jobId=J
PostgreSQL J QUEUED (durable)
Worker claims J RUNNING
Storage uploads artifact
PostgreSQL J SUCCEEDED + result reference
GET /reports/J returns downloadable artifact
~~~

Test tách acceptance (job row commit), progress (worker claim), completion (job SUCCEEDED **và** artifact readable), terminal failure (FAILED/CANCELLED fail fast) và recovery (restart không nhân business effects).

### 24.1. Chờ file thực sự đọc được

~~~java
await("report " + jobId + " downloadable")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        JobRow job = readJob(jobId, tenantId);
        assertThat(job.status()).isEqualTo(SUCCEEDED);
        assertThat(job.resultReference()).isNotBlank();

        StoredObject object = storage.get(job.resultReference());
        assertThat(object.contentType()).isEqualTo("text/csv");
        assertThat(object.size()).isPositive();
    });
~~~

`readJob`, `storage` và `StoredObject` là helpers/types của ứng dụng. Query status một mình không đủ nếu worker mark SUCCEEDED trước upload và crash. Khi FAILED terminal, ném exception riêng với jobId/code thay vì chờ hết 15 giây.

### 24.2. Poll GET không được kích lại job

Một GET status có thể vô tình enqueue refresh, làm attempts tăng theo số polls. Kiểm số business effects/dispatch không tăng do observer. Nếu API contract chủ động refresh, cần test riêng tính idempotency của refresh.

## 25. Chọn deadline từ thực nghiệm CI chứ không từ cảm tính

Đo các segments:

- Testcontainers startup, Spring context/migration.
- Listener readiness.
- Producer ACK → consumer business DB commit.
- DB commit → projection/Redis/API convergence.
- Per-call query/read latency.
- Shutdown và cleanup latency.

Đo trên runner tải cao; không lấy một lần chạy laptop làm policy chung.

### 25.1. Ví dụ thiết lập có headroom

~~~text
Observed busy CI p99 business latency = 3.4s
Integration assertion deadline         = 8s
Poll interval                         = 150–250ms
JDBC/HTTP read timeout                = 0.5–1s
JUnit timeout                         = stages + diagnostics + cleanup
~~~

Số chỉ minh họa. Nếu p99 tăng liên tục, tìm contention/bug thay vì tăng deadline vô hạn.

### 25.2. CI deadline khác production SLO

Test với payment stub trong 8 giây không chứng minh production payment hoàn tất 8 giây. Production SLA phụ thuộc vendor, network, traffic, multi-region và backpressure. Integration test bảo vệ correctness/convergence trong controlled environment.

### 25.3. Deadline dài không luôn làm happy path chậm

Awaitility trả ngay khi condition đạt, nên tăng `atMost` hợp lý không tự làm happy path chậm. Nhưng khi lỗi thật, timeout quá dài làm CI tốn thời gian. Fail-fast và diagnostics giảm chi phí đó đáng kể.

## 26. Mẫu thông báo lỗi có cấu trúc cho CI

Một bài kiểm tra đáng tin không chỉ pass ổn định; khi fail, người khác cần **định vị boundary sai** mà không tái chạy nhiều lần.

### 26.1. Phân biệt ba loại failure

**Trigger failure** — command chưa được chấp nhận:

~~~text
IT_TRIGGER_FAILED
scenario=OrderCreatedIT.reachesConfirmed
tenant=T request=K
POST /orders → HTTP 503
businessPollStarted=false
reason=API failed before durable acceptance
~~~

**Business timeout** — command được chấp nhận nhưng kết quả không xuất hiện:

~~~text
IT_BUSINESS_TIMEOUT
scenario=OrderCreatedIT.reachesConfirmed
tenant=T order=O event=E
HTTP POST=202 orderCommitted=true
Kafka send ACK=true topic=it.orders.T partition=0 offset=24
expected=order CONFIRMED
lastObserved=RESERVED version=2
outbox=DISPATCHED
consumer=RUNNING attempt=3 lastError=PAYMENT_TIMEOUT
budget=12s attempts=48
~~~

**Terminal failure** — đã có kết quả trái mong đợi, không cần chờ thêm:

~~~text
IT_TERMINAL_FAILURE
scenario=ReportExportIT.downloadable
tenant=T job=J
expected=SUCCEEDED+artifactReadable
actual=FAILED errorCode=INVALID_REPORT_SCHEMA
attempt=1
elapsed=430ms
~~~

Không thể gộp ba lỗi thành một `ConditionTimeoutException` rồi vẫn gọi đó là thông báo rõ.

### 26.2. Diagnostics theo thứ tự nhân quả

Nếu POST thành công và last DB state vẫn PENDING, thứ tự điều tra:

1. Business transaction đã COMMIT chưa? Row/outbox có ở PostgreSQL không?
2. Outbox relay đã claim/dispatch chưa, có exception không?
3. Producer gửi tới topic/queue đúng chưa, broker ACK có không?
4. Listener đã subscribe/assigned và deserialize được chưa?
5. Handler đã bắt đầu không, có retry/DLT không?
6. Handler DB transaction COMMIT hay ROLLBACK?
7. Read projection/cache đã nhận event/version chưa?
8. API filter/tenant context có trả đúng record không?

Không chạy tất cả expensive probes trong mỗi poll. Chỉ lấy relevant checkpoints khi timeout; nếu fetch logs metadata có chi phí lớn, tận dụng pre-existing tracing/metrics và rate-limit diagnostics.

### 26.3. Cause chain được giữ nguyên

Nếu bọc Awaitility timeout trong AssertionError tùy chỉnh, truyền `cause=originalException`. Nếu một diagnostic query thất bại, ghi nó thành suppressed note hoặc safe text, không thay thế root cause của business await. Đối với terminal exception, giữ errorCode/attempts/IDs trong message và stack trace.

### 26.4. Không log dữ liệu bí mật

Những trường không nên đưa vào test failure logs:

- Authorization header/JWT, API key, database password.
- Payment card/billing details, customer PII.
- Signed URL/raw access token.
- Full broker payload nếu chứa dữ liệu thật.
- Tenant data ngoài synthetic fixture của test.

Chỉ ghi synthetic test IDs, status, version, safe error codes, elapsed và tên boundary.

## 27. Bảo đảm test không ô nhiễm suite khi timeout

Awaitility chỉ xác minh test predicate; nó không sở hữu worker. Nếu await timeout, application vẫn có thể đang gửi Kafka record hoặc cập nhật Redis. Teardown phải có thứ tự.

~~~text
[1] Stop creating new test-owned commands/events.
[2] Stop test-owned outbox relay/scheduler/producers.
[3] Wait/cancel owned in-flight listeners/jobs with deadline.
[4] Record relevant last state and logs.
[5] Cleanup owned PostgreSQL/Redis rows/keys.
[6] Delete owned Kafka/Rabbit destinations if shared broker,
    or stop disposable containers.
[7] Close application context according to container lifetime.
~~~

Không được dừng global listener bean nếu cùng context đang phục vụ parallel tests khác; khi không có per-test ownership, nên chạy phần suite cần fault injection tuần tự hoặc dùng context/container riêng.

### 27.1. Bất đồng bộ ngoài phạm vi test-managed rollback

Nếu JUnit test method đánh dấu `@Transactional` và rollback khi kết thúc, Kafka/HTTP events đã gửi **không** rollback cùng. Một task có thể còn chạy và ghi vào DB sau rollback. Dùng fixture IDs, transaction commit khi cần, và cleanup phụ thuộc completion state thực.

### 27.2. Context cache phải cùng vòng đời container

Một static `@Container` có thể stop sau test class nhưng Spring TestContext cache vẫn reuse ApplicationContext/client datasource tới port cũ. Test class tiếp theo poll rồi timeout connection refused. Đồng bộ container lifetime với cached context, hoặc cố tình tách/dirty context khi resource đã stop; đừng chỉ tăng poll timeout.

### 27.3. Nếu cleanup cũng fail

Một `finally` cleanup exception có thể che assertion timeout gốc. Trong test framework, thu thập cleanup failure như suppressed exception hoặc error report riêng, vẫn giữ original failure. Không âm thầm bỏ qua cleanup exception khiến suite sau bị dữ liệu bẩn.

## 28. Fault injection: test cả hành vi timeout

Muốn kiểm helper polling và workflow chính xác, đừng chỉ chạy happy path. Một số scenarios:

| Scenario | Setup | Kết quả cần xác minh |
| --- | --- | --- |
| State đúng ngay | DB đã CONFIRMED | Pass sớm, không đợi maxWait |
| State đúng sau 3 polls | Controlled worker release | Pass trước deadline |
| State không bao giờ đổi | Worker paused | Timeout có lastStatus/IDs |
| Terminal FAILED sớm | Stub trả permanent error | Fail fast và error code |
| Transient HTTP 503 rồi 200 | Stub sequential response | Retry hẹp, pass |
| SQL syntax sai | Migration/query lỗi | Fail ngay, không biến thành timeout |
| Read endpoint block | Socket stall | Per-call timeout, no hanging thread |
| Consumer chưa assigned | Send quá sớm/later | Readiness diagnostic đúng |
| Event cũ đến muộn | Version 2 rồi version 1 | Không downgrade, completion marker |
| Duplicate message | Kafka re-delivery | Business effect đúng một |
| Provider accepted, response lost | Stateful stub | No double-charge |
| Redis lag | Delay projection | Read API eventually catches up |
| Test thread interrupted | JUnit cancel | Poll stops, worker cleanup |
| Fixture cleanup quá sớm | In-flight listener | Test phát hiện late write |
| Parallel tests cùng ID | Deliberate collision trong isolated run | Test cho thấy contamination |

### 28.1. Latch và failpoint có thể tạo timing có thể lặp lại

~~~text
Worker reaches "before DB commit" checkpoint.
Worker signals latch STARTED.
JUnit reads DB: still PENDING.
JUnit releases worker.
Worker commits CONFIRMED.
Await bounded DB state.
~~~

Không dùng `Thread.sleep(300)` để đoán worker đã tới checkpoint; OS scheduler/CI load thay đổi. Nếu test cần xảy ra race thật, dùng test hook/barrier có phạm vi và timeout, không thêm global latch vào production path không kiểm soát.

### 28.2. Kiểm timeout helper bằng fake observer

Để test `Polling.until`, có thể dùng `AtomicInteger` trả một chuỗi snapshots deterministic:

~~~java
AtomicInteger calls = new AtomicInteger();

String result = Polling.until(
    "three-step",
    Duration.ofSeconds(1),
    Duration.ofMillis(10),
    () -> switch (calls.incrementAndGet()) {
        case 1 -> "QUEUED";
        case 2 -> "RUNNING";
        default -> "SUCCEEDED";
    },
    "SUCCEEDED"::equals);

assertThat(result).isEqualTo("SUCCEEDED");
assertThat(calls.get()).isEqualTo(3);
~~~

Đây là **unit test của helper**, không phải integration test xuyên DB/broker. Nó chứng minh chính thuật toán polling; bài test integration khác phải dùng real observation sources. Với fail-fast/backoff và terminal exception, thêm tests tương ứng.

### 28.3. Không biến “negative case” thành test chỉ ngủ

Nếu muốn chứng minh forbidden payment không xảy ra khi event đã bị reject, phải biết event được xử lý/reject trước khi quan sát. Dùng audit/attempt marker và then inspect ledger. Một cửa sổ chờ dài không thay thế **causal completion evidence**.

## 29. Những phản mẫu cần loại bỏ

| Phản mẫu | Vì sao nguy hiểm | Cách thay |
| --- | --- | --- |
| `Thread.sleep(5000)` rồi assert | Slow CI flaky, fast CI lãng phí | Bounded condition polling |
| Đợi fixed wait trước khi poll | Trễ vô ích | Poll ngay hoặc readiness gate |
| `await().atMost(60s)` cho mọi bài | Lỗi terminal bị che 60 giây | Deadline theo boundary + fail-fast |
| `ignoreExceptions()` không giới hạn | Nuốt SQL/schema/auth bugs | Exception classifier hẹp |
| Poll command POST/charge mỗi lần | Tạo duplicate business effects | Trigger một lần, poll GET/read-only |
| Poll global completed count | Test khác làm pass giả | Filter IDs/tenant |
| Chỉ check Kafka ACK | Consumer chưa chắc COMMIT | Poll business DB/ledger |
| Poll Rabbit queue bằng basicGet | Cướp delivery khỏi service | Read-only DB/probe |
| Poll cùng Kafka consumer group | Tranh assignment | Observer group riêng/DB |
| Test-managed transaction bao async flow | Consumer không thấy fixture | Seed committed |
| Giữ cùng JPA entity qua polls | Persistence context stale | New transaction/refresh |
| Poll source và so sánh với chính nó | Oracle vòng tròn | Độc lập authoritative source |
| Assert projection tức thì sau POST 202 | Hệ thống eventual | Poll projection tới checkpoint |
| Wait state SUCCEEDED mà không check artifact | Mark complete có thể sai | Verify durable result |
| Poll only final value, bỏ qua duplicate history | Safety violation có thể biến mất | Ledger/constraints/fault tests |
| Negative assert ngay sau send | Consumer có thể chưa nhận | Await rejection completion + no effect |
| Poll quá dày trên DB | Gây tải và flakiness | Interval/backoff hợp lý |
| Timeout trước when condition settled | Missing readiness | Separate broker/consumer readiness |
| Không có last observation | Khó debug CI | Structured diagnostics |
| JUnit timeout ngắn hơn await | Mất cause/cleanup | Consistent timeout hierarchy |
| Xóa fixture khi worker còn chạy | Late side effects | Stop/await owned work |
| Tăng deadline vô hạn | Che stuck worker/liveness bug | Diagnose checkpoint/cause |
| Test rerun xanh rồi bỏ qua | Flaky vẫn tồn tại | Preserve first failure |

## 30. Bài tập thực hành

### Bài 1 — Một giấc ngủ dài

Test gọi POST và ngủ 7 giây rồi assert `CONFIRMED`. Local pass trong 200 ms, CI thỉnh thoảng fail.

**Yêu cầu:** viết bounded Awaitility assertion và giải thích vì sao happy path nhanh hơn.

**Gợi ý:** poll theo order ID, atMost có hạn và interval 150–250 ms.

### Bài 2 — Lỗi terminal bị báo thành timeout

Job chuyển `FAILED` ở giây thứ nhất, nhưng test chờ `SUCCEEDED` tới giây 30.

**Yêu cầu:** tách intermediate và terminal states để fail fast.

**Gợi ý:** unchecked terminal exception/hook, error code và attempt count.

### Bài 3 — Kafka ACK nhưng business outcome vắng mặt

Producer future complete, consumer chưa assigned partition khi event đến.

**Yêu cầu:** điều kiện readiness nào thiếu?

**Gợi ý:** group/topic assignment, auto.offset.reset và topic test-owned.

### Bài 4 — JPA stale entity

Consumer đã update row, nhưng test vẫn đọc entity `PENDING` từ persistence context.

**Yêu cầu:** chẩn đoán và sửa observer.

**Gợi ý:** transaction/snapshot mới, JdbcTemplate, refresh/clear.

### Bài 5 — SQL bug được ignore

Predicate ném `BadSqlGrammarException` nhưng test cấu hình ignore mọi exceptions.

**Yêu cầu:** sửa fail-fast và timeout diagnostics.

**Gợi ý:** không ignore migration/query bug.

### Bài 6 — Negative test xanh vì consumer chưa chạy

Test gửi unauthorized event, query ledger 0 rồi pass.

**Yêu cầu:** bổ sung completion marker.

**Gợi ý:** audit rejection/DLT/consumer attempt + no forbidden effect.

### Bài 7 — Read model tụt version

Projection đạt v3 rồi nhận stale event v2.

**Yêu cầu:** so sánh positive vs stable assertion.

**Gợi ý:** đợi event v2 handling, assert version không lùi, dùng version guard.

### Bài 8 — Multi-source equality thất bại vô hạn

Authoritative version liên tục tăng, projection luôn chậm một version.

**Yêu cầu:** đổi predicate theo checkpoint.

**Gợi ý:** đợi terminal V rồi projection >= V.

### Bài 9 — Per-read socket timeout quá lớn

Await `atMost(10s)` nhưng GET timeout 45s.

**Yêu cầu:** thiết kế timeout hierarchy hợp lý.

**Gợi ý:** per-call timeout, deadline còn lại, JUnit headroom.

### Bài 10 — Virtual Clock cố định

Job `availableAt` ở tương lai, test đợi Awaitility 30 giây nhưng không due.

**Yêu cầu:** sửa cách điều khiển time.

**Gợi ý:** advance Clock + trigger scan, Awaitility chờ worker outcome.

### Bài 11 — Async worker còn chạy sau timeout

Test fail, cleanup xóa order; consumer tạo lại side effect sau đó.

**Yêu cầu:** sửa lifecycle teardown.

**Gợi ý:** stop owned producers/listeners/async tasks, bounded drain và exact IDs.

### Bài 12 — Timeout không có last state

CI chỉ in `ConditionTimeoutException`. Không biết HTTP, Kafka hay DB lỗi.

**Yêu cầu:** thiết kế payload diagnostics tối thiểu.

**Gợi ý:** condition, expected, last observed, ID, attempts, elapsed, last error và checkpoints.

### Bài 13 — Polling gây tải lớn

200 tests poll Redis/DB mỗi 5 ms khiến CI CPU tăng, consumer chậm.

**Yêu cầu:** chọn sampling strategy và cơ chế thay thế.

**Gợi ý:** interval/backoff/jitter, indexed read-only query, completion signal.

### Bài 14 — Read-after-write qua replicas

GET thấy v3, lần sau thấy v2 do hai replicas khác lag.

**Yêu cầu:** xác định oracle khi kiểm worker commit so với monotonic client reads.

**Gợi ý:** primary DB vs production read routing, contract khác nhau.

### Bài 15 — Tự viết Polling.until

Helper đọc DB status và có deadline monotonic.

**Yêu cầu:** viết tests cho immediate true, never true, terminal state, interruption và slow read.

**Gợi ý:** fake observer, per-call timeout và safe message formatting.

## 31. Checklist trước khi đánh dấu integration test ổn định

- [ ] Đã tách trigger/commit/ACK khỏi background processing completion.
- [ ] Điều kiện chờ là business predicate có ý nghĩa, không chỉ method invocation.
- [ ] Observation source là authoritative hoặc read API đúng mục tiêu test.
- [ ] Test trigger command đúng một lần, poll chỉ read-only.
- [ ] Predicate filter theo tenantId/orderId/jobId/eventId của test.
- [ ] Infrastructure readiness và consumer assignment được kiểm trước trigger khi cần.
- [ ] Fixture đã COMMIT khi background consumer cần đọc.
- [ ] Poll đọc transaction/snapshot mới, không giữ JPA entity stale.
- [ ] Deadline hữu hạn, interval hợp lý, không dùng fixed sleep ở test body.
- [ ] Per-call query/socket timeout không lớn vô lý so với overall deadline.
- [ ] JUnit method timeout có headroom cho Awaitility, diagnostics và cleanup.
- [ ] Monotonic elapsed clock khác với injected business Clock.
- [ ] Nếu dùng virtual time, đã xác định scheduler/broker nào thực sự được điều khiển.
- [ ] Thời gian cron/timezone/DST có test riêng nếu liên quan.
- [ ] Intermediate states, terminal success và terminal failure được phân loại.
- [ ] Terminal failure có fail-fast với error code/last state.
- [ ] Chỉ ignore transient exceptions có danh sách cụ thể.
- [ ] SQL/schema/authentication bugs không được convert thành timeout dài.
- [ ] Positive await kiểm đúng mốc và không giả định đã test mọi side effects.
- [ ] Negative assertion đợi processing completion trước khi kết luận không có effect.
- [ ] Observation window có giới hạn; không tuyên bố “never” tuyệt đối từ vài samples.
- [ ] Nếu cần monotonicity, test stale event và version guard.
- [ ] Nếu cần state history, dùng audit/event ledger thay vì ultra-fast polling.
- [ ] Multi-source convergence dựa trên checkpoint version ổn định.
- [ ] Safety violation quan sát được fail fast, không chờ compensation che mất.
- [ ] Polling không cạnh tranh Kafka group/RabbitMQ queue của service.
- [ ] Poll interval/backoff không gây DB/HTTP rate overload.
- [ ] Diagnostics có expected, last observed, IDs, deadline, attempts và last error.
- [ ] Extra diagnostics chỉ đọc, có timeout và redaction.
- [ ] Timeout giữ exception/cause chain, không bị cleanup failure che.
- [ ] Worker/background tasks được stop/drain trước khi xóa fixture.
- [ ] Test containers, Spring TestContext cache và clients có lifecycle nhất quán.
- [ ] Parallel tests không dùng shared mutable probes, IDs hoặc global cleanup.
- [ ] CI biết phân biệt startup timeout và business processing timeout.
- [ ] JUnit/Failsafe/Gradle thực sự discover các integration tests, không có 0-test green.
- [ ] Không chữa flakiness chỉ bằng tăng timeout hoặc rerun; giữ first failure evidence.

## 32. Kết luận

**Polling có giới hạn không phải là một cách ngủ linh hoạt, mà là một giao thức quan sát có deadline.** Người viết test phải biết điều kiện nghiệp vụ nào cần đạt, nguồn nào xác nhận nó, điều kiện nào còn có thể tiến triển, tình huống nào đã thất bại không thể khôi phục và phải ghi gì khi thời gian chờ kết thúc.

Một bài integration test tốt **trigger một lần → xác minh readiness/commit → poll trạng thái read-only theo correlation ID → ngừng ngay khi đạt hoặc fail-fast nếu trạng thái terminal sai → xuất last observation/checkpoints nếu timeout → cleanup worker và fixtures theo ownership**. Với API, PostgreSQL, Kafka, Redis hoặc background jobs, các mốc ACK, DB commit, consumer completion và read-model convergence phải được phân biệt.

Dùng JUnit, Spring TestContext, Testcontainers, Awaitility, virtual business Clock và latch/barrier có kiểm soát giúp test bớt phụ thuộc vào tốc độ máy. **Thông báo lỗi có ngữ cảnh là một phần của tính xác định**: nó giúp CI không chỉ nói “đã hết 10 giây” mà còn nói chính xác *đang chờ điều gì, đã quan sát được gì và cần điều tra ranh giới nào*.
