# Chạy suite song song với dữ liệu, cache và queue được cô lập

## 1. Bài toán thực hành: tăng tốc integration suite mà không làm test nhiễu lẫn nhau

Một hệ thống thương mại điện tử dùng Spring Boot có Order API, PostgreSQL, Redis, Kafka và một worker xử lý đơn hàng bất đồng bộ. Bộ integration test hiện có 480 trường hợp. Khi chạy tuần tự, suite mất 38 phút và thường xanh. Khi bật parallel execution trên CI, thời gian giảm còn 13 phút nhưng bắt đầu xuất hiện lỗi không ổn định:

- Test A tạo order `ORD-1001`, test B cũng dùng cùng ID nên đọc nhầm trạng thái.
- Test C xóa Redis key sau khi test D vừa ghi cache.
- Hai test cùng dùng Kafka topic và consumer group; test này nhận event của test kia.
- Worker của test E vẫn chạy sau `@AfterEach`, ghi database khi test F bắt đầu.
- Spring context được cache giữa các classes nhưng container PostgreSQL đã dừng.
- Test dùng `@Transactional` rollback ở cuối method trong khi consumer thread cần đọc fixture đã commit.
- CI shard 2 fail vì thiếu memory, nhưng báo cáo chỉ tổng hợp các shard còn lại rồi kết luận suite pass.

Đây không phải vấn đề chỉ cần tăng timeout. Khi chạy song song, các test phải **có quyền sở hữu dữ liệu và tài nguyên riêng**, có synchronization đúng với asynchronous processing và có lifecycle phù hợp giữa JUnit, Spring TestContext và Testcontainers.

Bài thực hành này thuộc chương **Thực hành tổng hợp** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Thiết kế một test run có namespace riêng cho database rows, tenant, cache keys, queues, topics và consumer groups.
2. Chọn mức cô lập phù hợp: per-test, per-class, per-worker, per-shard hoặc per-run.
3. Dùng fixture factory và transaction boundary để dữ liệu của async worker có thể quan sát đúng lúc.
4. Đồng bộ listener readiness, message processing và background worker bằng condition/barrier thay vì `Thread.sleep`.
5. Cấu hình JUnit parallelism, Spring context cache và Testcontainers lifecycle tương thích.
6. Chạy test song song mà vẫn giữ được oracle rõ ràng, cleanup an toàn và bằng chứng có correlation ID.
7. Thiết kế CI sharding, expected shard manifest và aggregate report không che missing results.
8. Phân biệt lỗi ứng dụng, lỗi test isolation, lỗi infrastructure và resource contention.
9. Thực hành một luồng end-to-end gồm HTTP → PostgreSQL → outbox → Kafka → consumer → Redis → read API.
10. Đưa ra checklist và exit criteria để bật parallel execution từng bước.

## 2. Mục tiêu lab và kiến trúc hệ thống

Bài lab mô phỏng luồng:

~~~mermaid
flowchart LR
    T1[Test worker A] --> API[Order API]
    T2[Test worker B] --> API
    API --> DB[(PostgreSQL)]
    DB --> O[Outbox relay]
    O --> K[(Kafka)]
    K --> C[Order consumer]
    C --> DB
    C --> R[(Redis)]
    T1 -. read-only assertions .-> DB
    T2 -. read-only assertions .-> R
    T1 -. isolated topic .-> K
~~~

Mỗi test tạo order qua API thật. API ghi order và outbox event trong cùng transaction. Relay publish event; consumer xử lý và cập nhật trạng thái; projection được ghi vào Redis; test đọc API hoặc repository để kiểm trạng thái cuối.

**Oracle nghiệp vụ** của lab:

- Order chỉ tồn tại trong tenant tạo ra nó.
- Order row và outbox intent được commit atomically.
- Consumer xử lý event đúng order và không nhân business effect khi nhận duplicate.
- Redis projection không bị test khác xóa hoặc ghi đè.
- Read API cuối cùng trả đúng trạng thái/version của order.
- Cleanup của một test không tác động tới dữ liệu của test khác.

### 2.1. Thành phần test infrastructure

| Thành phần | Dùng để kiểm | Resource cần cô lập |
| --- | --- | --- |
| JUnit 5 | Lifecycle và parallel scheduling | Test instance/state |
| Spring TestContext | Wiring ứng dụng thật | Context/config/container lifecycle |
| PostgreSQL Testcontainer | Transaction, constraint, migration | Schema/database/tenant/test rows |
| Kafka Testcontainer | Outbox và consumer | Topic/group/partition offsets |
| Redis Testcontainer | Cache/projection/TTL | Key namespace |
| HTTP stub | External provider behavior | Server port, request journal, scenario |
| Awaitility | Eventual consistency | Deadline và condition |
| CI matrix/shards | Chạy song song trên runner | Run/shard IDs, artifacts |

### 2.2. Phân biệt parallelism ở các tầng

Không có một công tắc duy nhất:

- JUnit có thể chạy nhiều test methods/classes song song trong một JVM.
- Maven Surefire/Failsafe hoặc Gradle có thể tạo nhiều fork/JVMs.
- CI có thể tạo nhiều jobs/shards trên nhiều runners.
- Testcontainers có thể khởi tạo nhiều containers.
- Ứng dụng Spring có thể xử lý nhiều HTTP requests và consumer threads đồng thời.

Một test an toàn trong JUnit thread pool chưa chắc an toàn khi chạy hai JVM hoặc hai CI jobs dùng chung broker. Mọi resource cần có **phạm vi sở hữu rõ** vượt qua các process boundary.

## 3. Quy tắc thiết kế: mọi mutable resource phải có owner và namespace

Một nguyên tắc thực tế:

> Mỗi test execution phải xác định được resource nào nó sở hữu, resource nào nó chỉ đọc, và điều kiện nào cho phép resource được xóa.

Với resource mutable, dùng namespace duy nhất theo run/test. Một dạng ID:

~~~text
testRunId = CI_RUN_ID + "-" + CI_ATTEMPT
shardId   = CI_MATRIX_SHARD
testId    = stableLogicalTestId
workerId  = JUnit worker or invocation ID

namespace = testRunId + shardId + testId + workerId
~~~

Trong code, tạo một `TestScope` chứa các định danh này và truyền qua fixture factory/API requests. Không xây ID từ thời gian local hoặc `System.nanoTime()` rồi kỳ vọng có thể tái hiện test; có thể kết hợp UUID ngẫu nhiên với seed được lưu trong report.

### 3.1. Per-test, per-class, per-shard và per-run

| Phạm vi | Dùng khi | Ví dụ |
| --- | --- | --- |
| Per-test/invocation | Mutable state dễ xung đột | Order ID, Redis key, tenant |
| Per-class | Resource khởi động đắt và test class sở hữu độc quyền | Một HTTP stub server cho class |
| Per-worker/JVM | Connection pool/consumer riêng theo worker | Kafka consumer client |
| Per-shard | Container stack hoặc schema dùng chung trong shard | PostgreSQL schema `it_shard_2` |
| Per-run | Immutable container image/version hoặc broker cluster test riêng | Docker network/run namespace |

Không phải mọi resource đều phải per-test. Container PostgreSQL có thể dùng chung trong một shard nếu từng test có schema/tenant/IDs riêng và cleanup an toàn. Redis key thì thường nên per-test. Chọn phạm vi nhỏ nhất đáp ứng isolation với chi phí hợp lý.

### 3.2. Namespace phải được áp dụng xuyên suốt

Nếu order row có tenant ID riêng nhưng Kafka topic dùng chung và Redis key không có prefix, isolation chưa hoàn chỉnh. Một message có thể làm consumer cập nhật row khác; cache key chung vẫn gây nhiễu.

~~~text
HTTP:
  X-Tenant-ID = tenant_<namespace>

PostgreSQL:
  tenant_id = tenant_<namespace>
  test_run_id = <namespace>

Redis:
  it:<namespace>:order:<orderId>

Kafka:
  topic = it.<namespace>.order-events
  group = it.<namespace>.order-consumers

HTTP stub:
  scenario = <namespace>
  request journal = owned by this test scope
~~~

### 3.3. Tránh dùng global mutable state

Các trường hợp nguy hiểm:

- `static Order currentOrder` được nhiều test methods dùng.
- Một `@BeforeAll` ghi dữ liệu cố định vào bảng rồi mỗi test xóa toàn bảng.
- `FLUSHALL` Redis sau từng test.
- `DELETE FROM orders` không có điều kiện test-owned.
- Một Kafka consumer group dùng chung cho toàn bộ test suite.
- Một HTTP stub scenario tên `default` bị nhiều tests reset đồng thời.

Đổi thành factories và cleanup theo exact ownership token.

## 4. Thiết kế TestScope: nơi tập trung IDs và resource ownership

Ví dụ Java:

~~~java
import java.util.UUID;

public record TestScope(
    String runId,
    String shardId,
    String testId,
    String invocationId,
    String tenantId
) {
    public static TestScope create(
            String runId,
            String shardId,
            String testId) {
        String invocation = UUID.randomUUID().toString();
        String prefix = "it_" + shortToken(
            runId + shardId + testId + invocation);
        return new TestScope(
            runId, shardId, testId, invocation,
            "tenant_" + prefix);
    }

    public String namespace() {
        return shortToken(runId + shardId + testId + invocationId);
    }

    public String redisPrefix() {
        return "it:" + namespace() + ":";
    }

    public String kafkaGroupId() {
        return "it." + namespace() + ".consumer";
    }

    public String topicName() {
        return "it." + namespace() + ".order-events";
    }

    private static String shortToken(String input) {
        return Integer.toUnsignedString(input.hashCode(), 36);
    }
}
~~~

Đây là code minh họa. `String.hashCode()` không thích hợp làm unique/security identifier trong hệ thống lớn; production test harness nên dùng UUID hoặc hash đủ rộng và validate giới hạn ký tự/độ dài của từng backend. Điểm quan trọng là **cùng một scope** sinh mọi namespace, tránh mỗi helper tự tạo một ID khác.

### 4.1. Gắn TestScope vào JUnit lifecycle

Có thể tạo scope ở `BeforeEachCallback`/extension hoặc `@BeforeEach`. Với parallel execution, scope phải thuộc test invocation/thread context, không lưu vào một static mutable singleton.

~~~java
class TestScopeExtension
        implements BeforeEachCallback, AfterEachCallback {

    private final ExtensionContext.Namespace key =
        ExtensionContext.Namespace.create(TestScopeExtension.class);

    @Override
    public void beforeEach(ExtensionContext context) {
        String runId = System.getenv()
            .getOrDefault("CI_RUN_ID", "local");
        String shard = System.getenv()
            .getOrDefault("CI_SHARD_ID", "local-0");
        TestScope scope = TestScope.create(
            runId, shard,
            context.getRequiredTestMethod().getName());
        context.getStore(key).put("scope", scope);
    }

    @Override
    public void afterEach(ExtensionContext context) {
        // Cleanup is delegated to registered, scope-owned resources.
    }
}
~~~

Ví dụ rút gọn: implementation thực tế cần chọn đúng `ExtensionContext.Store` namespace/parent lifecycle và expose scope qua parameter resolver hoặc store lookup. Nếu dùng `ThreadLocal`, luôn clear trong `finally`; parallel/reused threads có thể giữ value từ test trước nếu quên cleanup.

### 4.2. Tái hiện lỗi bằng seed và namespace

UUID giúp tránh collision nhưng không tự tái hiện lỗi. Lưu `testRunId`, `testId`, `invocationId`, random seed, shard và dependency versions trong failure report. Có thể cho phép local replay với `TEST_SEED` được pin để fixture factory tạo cùng data pattern; IDs vẫn cần namespace để không va chạm resource của run khác.

### 4.3. Không dùng tenant ID do client tùy ý quyết định trong production

Test harness có thể tạo tenant ID qua fixture/admin API test-only hoặc DB setup. Trong ứng dụng, authorization phải xác thực principal và tenant membership; không tin header `X-Tenant-ID` do user gửi nếu hệ thống không có cơ chế security tương ứng.

## 5. PostgreSQL: cô lập dữ liệu theo schema, tenant hoặc test-owned rows

Có ba lựa chọn phổ biến:

| Chiến lược | Isolation | Chi phí | Phù hợp |
| --- | --- | --- | --- |
| Database/container riêng mỗi test | Rất cao | Startup/resource cao | Migration/DB configuration đặc biệt |
| Schema riêng mỗi test/shard | Cao nếu search path rõ | Vừa | Nhiều tests cùng PostgreSQL |
| Tenant/test-run ID trong rows | Phụ thuộc mọi query/filter | Thấp | Multi-tenant app có tenant boundary |
| Shared tables + unique IDs | Phụ thuộc cleanup/query correctness | Thấp nhất | Tests nhỏ, repository isolation tốt |

Một test không được xóa dữ liệu chung. Ví dụ nguy hiểm:

~~~sql
DELETE FROM orders;
DELETE FROM outbox_events;
~~~

Đúng hơn, cleanup chỉ theo namespace:

~~~sql
DELETE FROM outbox_events
WHERE test_run_id = :testRunId
  AND tenant_id = :tenantId;

DELETE FROM orders
WHERE test_run_id = :testRunId
  AND tenant_id = :tenantId;
~~~

Nếu foreign keys yêu cầu thứ tự xóa, dùng thứ tự child → parent hoặc cascade đã được review. Cần đảm bảo background workers đã dừng/settle trước cleanup.

### 5.1. Tenant isolation cần kiểm cả query path

Việc tạo tenant ID riêng không đủ nếu một repository query quên filter tenant. Một integration test nên tạo hai tenants A/B, mỗi tenant có order riêng, rồi gọi API dưới principal của A để cố đọc/sửa order B; assert deny và **không có DB side effect**. Parallelism làm lỗi cross-tenant khó thấy hơn nếu fixture IDs vô tình dùng chung.

### 5.2. Schema-per-shard

Một database PostgreSQL Testcontainer dùng chung có thể tạo schema `it_<run>_<shard>`. Datasource/schema/search path cần được thiết lập cho đúng connection pool. Một connection lấy từ pool với search path cũ có thể đọc nhầm schema nếu đổi `SET search_path` theo connection nhưng không reset khi trả pool.

### 5.3. Khi nào dùng database-per-test?

Migration test cần chạy từ nhiều baseline schema khác nhau hoặc thay đổi global database settings có thể cần database/container riêng. Đừng khởi động PostgreSQL mới cho mọi method một cách mặc định nếu migration/test design có thể chạy trong per-class container/schema. Đo startup và isolation tradeoff.

### 5.4. Không dựa vào test-managed rollback cho mọi side effects

Rollback transaction của JUnit không rollback:
- Kafka message đã publish.
- HTTP request đã gửi tới provider.
- Redis write từ thread khác.
- Background job đã commit transaction riêng.
- Email/webhook hoặc side effect ngoài database.

Với asynchronous flow, hãy dùng test-owned IDs và explicit cleanup; không giả định `@Transactional` rollback sẽ dọn toàn hệ thống.

## 6. Redis: key namespace, TTL và cleanup an toàn

Redis thường được chia sẻ trong một container cho nhiều test. Một test gọi `DEL order:123` hoặc `FLUSHALL` có thể phá cache của test khác.

### 6.1. Prefix key theo TestScope

~~~java
String cacheKey(TestScope scope, String orderId) {
    return scope.redisPrefix() + "order:" + orderId;
}
~~~

Ví dụ:

~~~text
it:run42-shard2-order-event-abc:order:ORD-1001
it:run42-shard3-payment-retry-def:order:ORD-1001
~~~

Dù business order ID trùng trong hai fixtures, key vẫn khác namespace. Tốt hơn nữa, fixture factory tạo unique order ID trong mỗi scope để DB và cache cùng phân biệt được.

### 6.2. Cleanup theo prefix, không xóa Redis database dùng chung

Tránh:

~~~text
FLUSHALL
FLUSHDB
DEL order:*
~~~

Dùng prefix có owner và pattern scan an toàn:

~~~text
SCAN <cursor> MATCH it:<namespace>:* COUNT 200
UNLINK <owned-key-1> <owned-key-2> ...
~~~

`SCAN` có thể trả về duplicate keys và không phải snapshot transaction. Cleanup phải lặp đến cursor kết thúc, deduplicate key nếu cần và chỉ xóa prefix do test sở hữu. Nếu nhiều workers cùng ghi prefix, phải đợi worker settle trước cleanup. Không dùng `KEYS *` trên Redis lớn vì có thể block server.

### 6.3. TTL và eventual consistency

TTL test cần kiểm đồng hồ và deadline:

- Với Redis TTL, phân biệt key absent (`TTL=-2`) với key không expire (`TTL=-1`).
- Không chờ TTL thật 10 phút nếu có thể cấu hình TTL ngắn trong test profile.
- Khi test expiry, dùng clock được inject cho business time; Redis server TTL vẫn dựa vào clock/server elapsed time, cần hiểu khác biệt.
- Assert cache projection version, không chỉ key tồn tại.
- Không giả định Redis key hết hạn ngay đúng millisecond; kiểm trong bounded interval.

### 6.4. Cache stampede và concurrent writers

Khi hai test cùng cache key, một test có thể thấy giá trị từ test kia. Với bài test lock/stampede, dùng key namespace riêng cho từng scenario và assert số lần loader theo exact key. Nếu mục tiêu là concurrency giữa hai users của **cùng một order**, cả hai requests phải chia sẻ cùng key có chủ đích trong một test scope; không tạo hai namespaces cho hai actor vì như vậy không kiểm được race thực.

### 6.5. Test Redis projection phải có nguồn authoritative

Ví dụ order đã commit version 4, Redis projection đang version 3. Một test nên poll tới version 4 trong deadline và assert payload. Nếu cache đang version 5 vì một event khác, đừng so sánh chỉ bằng equality nếu contract cho phép monotonic version; cần assert `>= 4` và nội dung nhất quán theo version. Mọi assertion cần gắn order ID + tenant + namespace.

## 7. Kafka: topic, consumer group, partition và offset isolation

Kafka isolation có nhiều lớp. Chỉ tạo topic riêng mà dùng chung consumer group vẫn có thể gây rebalance/cạnh tranh giữa test instances.

### 7.1. Một namespace cho topic và consumer group

~~~java
String topic = scope.topicName();
String group = scope.kafkaGroupId();
~~~

Một test invocation có thể tạo topic riêng qua AdminClient, chờ topic metadata/partitions sẵn sàng rồi mới trigger API. Nếu broker startup/topic creation tốn thời gian, có thể dùng per-shard topics và unique keys/consumer groups, miễn message selection và cleanup vẫn an toàn.

### 7.2. Tạo topic có lifecycle rõ

~~~java
try (Admin admin = Admin.create(adminProperties)) {
    NewTopic topic = new NewTopic(scope.topicName(), 1, (short) 1);
    admin.createTopics(List.of(topic)).all().get(10, TimeUnit.SECONDS);
}
~~~

Đây là snippet minh họa; cần cấu hình broker phù hợp Testcontainers, replication factor không vượt số brokers và xử lý `TopicExistsException` theo ownership. Với shared topic, không được xóa topic khi một test khác còn dùng.

### 7.3. Consumer group per-test hay per-shard?

| Chiến lược | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| Per-test group/topic | Isolation cao, offset rõ | Nhiều topics/groups, metadata overhead |
| Per-shard topic, per-test group | Topic reuse, consumer độc lập | Cần filter message/test ID |
| Shared group toàn suite | Ít resource | Test cạnh tranh partition/offset, khó xác định owner |

Một test xác minh rebalance trong một group nên tạo **group chung có chủ đích bên trong test**, nhưng group ID đó vẫn riêng cho test invocation để không ảnh hưởng tests khác.

### 7.4. Không dùng consumer group observer để “nhìn” message

Một observer dùng cùng group có thể nhận partition và làm application consumer mất assignment. Dùng AdminClient để quan sát metadata/offsets, hoặc test-owned consumer group riêng với `read_committed`/`read_uncommitted` phù hợp mục tiêu. Nếu cần kiểm business effect, đọc processed-event ledger/DB thay vì tiêu thụ message của app.

### 7.5. Chờ consumer readiness trước khi publish

Producer ACK chỉ xác nhận broker đã nhận message theo cấu hình; không chứng minh consumer đã subscribe hoặc commit business effect. Với `auto.offset.reset=latest`, nếu record được gửi trước khi group có offset/assignment, consumer có thể bắt đầu sau record đó và không đọc nó.

Cần một readiness barrier đúng application contract: listener container báo partitions assigned, consumer group có assignment/position phù hợp, rồi mới gửi event. Không chỉ đợi TCP port 9092 mở.

### 7.6. Idempotency và duplicate delivery

Kafka có thể giao lại event. Test nên chủ động publish cùng event ID hai lần hoặc restart consumer sau khi side effect đã commit nhưng offset chưa commit, rồi kiểm business effect chỉ một lần. Dùng event ID unique trong test scope; kiểm `processed_events`/business ledger. Đừng assert broker chỉ deliver một record nếu contract thực tế là at-least-once.

### 7.7. Cleanup topic và consumer

Sau test:

1. Stop consumer listener và await thread/containers terminated.
2. Xác nhận worker không còn xử lý message của test.
3. Xóa topic/group theo exact namespace nếu broker support.
4. Nếu dùng shared topic, chỉ cleanup records theo test ID bằng retention/compaction hoặc test harness riêng; không purge toàn topic.
5. Ghi cleanup failure riêng, không để xóa resource trước khi evidence được thu.

## 8. RabbitMQ và queue isolation

Nếu hệ thống dùng RabbitMQ thay Kafka, nguyên tắc tương tự nhưng queue/exchange/binding có lifecycle riêng:

~~~text
exchange = it.<namespace>.order-events
queue    = it.<namespace>.order-consumer
routing  = it.<namespace>.order.created
consumer = consumer-<namespace>
~~~

### 8.1. Queue per-test

Queue riêng dễ cô lập, nhưng cần đảm bảo consumer thực sự bind và sẵn sàng trước khi publish. Nếu queue auto-delete/exclusive, lifecycle phụ thuộc connection owner; test có thể mất queue khi connection đóng sớm.

### 8.2. Không basicGet để quan sát queue ứng dụng

`basicGet` lấy message khỏi queue (trừ chế độ requeue) và có thể phá consumer thật. Kiểm business effect qua DB ledger hoặc tạo queue tap/alternate test exchange có thiết kế rõ. Một observer không được tiêu thụ resource mà test đang đo.

### 8.3. Acknowledge, requeue và poison messages

Integration tests cần phân biệt:

- Message được delivered nhưng chưa ACK.
- ACK sau business transaction commit.
- NACK/requeue khi transient failure.
- Dead-letter khi permanent failure hoặc max delivery count.
- Duplicate delivery sau connection loss.

Test queue isolation cần exact queue, consumer tag, delivery tag và message ID theo scope. Khi test redelivery, đừng để một test khác consume poison message trước.

## 9. HTTP stubs và external dependencies cũng phải cô lập

WireMock/MockWebServer và các provider simulators thường có shared request journal/scenarios. Hai tests cùng reset server có thể xóa request evidence của nhau.

### 9.1. Cách ly scenario và request correlation

Gửi correlation/test ID trong request header hoặc provider idempotency key:

~~~http
POST /charges
Idempotency-Key: it-run42-shard1-payment-abc
X-Test-Run-ID: run42-shard1
Content-Type: application/json
~~~

Stub nên lưu journal theo request ID/tenant/intent và test chỉ đọc đúng entries thuộc scope. Nếu server có API reset toàn bộ journal, chỉ dùng khi server là per-test hoặc không có request nào khác chạy.

### 9.2. Fixed ports không an toàn khi parallel

Không bind tất cả test classes vào `localhost:8089`. Dùng dynamic port do OS/server cấp và inject qua Spring properties. Với Testcontainers, dùng mapped port sau khi container start; không hard-code port host.

### 9.3. Stateful provider simulator

Một fake payment service tốt lưu:

- Requests/attempts.
- Idempotency keys.
- Successful business charges.
- Configured fault response (timeout/connection reset/5xx).
- Request correlation/test scope.

Test timeout-after-success phải mô phỏng provider đã commit charge rồi connection bị ngắt trước khi client nhận response. Khi retry, assert một successful charge theo intent, không chỉ một HTTP call.

### 9.4. Không gọi external provider thật

Integration suite phải dùng sandbox/local stub theo policy; không phát sinh payment thật, email khách hàng hoặc webhook production. Nếu test cần external sandbox, credential/network/tenant scope phải được quản trị riêng và không chạy trong PR untrusted.

## 10. Queue worker, scheduler và background task lifecycle

Một test có thể hoàn thành HTTP assertion trong khi background task vẫn đang chạy. `@AfterEach` xóa fixture quá sớm sẽ làm worker ghi dữ liệu sau cleanup, gây pollution cho test tiếp theo.

### 10.1. Mỗi job có ID và trạng thái quan sát được

Ví dụ job table:

~~~text
job_id
test_run_id
tenant_id
status: QUEUED / RUNNING / SUCCEEDED / FAILED / CANCELLED
attempt
lease_until
started_at
finished_at
last_error_code
~~~

Test trigger job rồi poll đúng job ID đến terminal state. Không poll “có job nào SUCCEEDED” vì job khác có thể đáp ứng điều kiện.

### 10.2. Dừng worker có chủ đích

- Dùng test profile để giảm worker concurrency hoặc expose controlled start/stop hook.
- Chỉ pause worker nếu test đang kiểm scheduling; nếu test kiểm end-to-end thì worker phải chạy thật.
- Khi test xong, await job terminal, stop test-owned worker hoặc revoke lease; không chỉ cancel future rồi assume thread đã dừng.
- Nếu worker không stop trong bounded timeout, ghi cleanup failure và fail test/environment; không xóa rows trong lúc worker vẫn hoạt động.

### 10.3. Scheduler không nên dựa vào wall-clock sleep

Với scheduled task, dùng injected `Clock`, test trigger hook hoặc scheduler abstraction để kích job có kiểm soát. Nếu mục tiêu là cron integration, kiểm timezone/zone ID và next execution time; không `Thread.sleep` nhiều phút để đợi scheduler.

### 10.4. Late writes là tín hiệu ownership violation

Nếu test A đã cleanup nhưng worker A ghi DB row sau đó, đó là lỗi lifecycle/isolation. Thêm `test_run_id` vào job context/log, giữ cleanup barrier và kiểm residual rows sau worker termination. Không chỉ thêm delay trước test B.

## 11. Fixture factory: tạo dữ liệu độc lập, dễ đọc và dễ dọn

Fixture nên là **factory theo TestScope**, không phải bộ dữ liệu cố định dùng chung.

~~~java
public final class OrderFixture {
    private final TestScope scope;
    private final OrderRepository orders;

    public OrderFixture(TestScope scope, OrderRepository orders) {
        this.scope = scope;
        this.orders = orders;
    }

    public Order createPendingOrder(String sku, int quantity) {
        String orderId = "ord-" + scope.namespace() + "-" + UUID.randomUUID();
        Order order = Order.pending(
            orderId, scope.tenantId(), sku, quantity);
        return orders.saveAndFlush(order);
    }
}
~~~

### 11.1. Fixture phải phản ánh invariant, không chỉ lấp cột

Không tạo một object `Order` với 30 fields mặc định mà không hiểu business rules. Dùng named methods: `createPendingOrder`, `createPaidOrder`, `createOrderWithOutboxEvent`. Các fixture nên chỉ rõ trạng thái ban đầu và side effects đã có.

### 11.2. Tránh fixture singleton mutable

Một `static final Order SHARED_ORDER` có thể bị sửa bởi test khác. Dùng immutable test data template rồi clone với unique ID; mỗi invocation tạo instance riêng.

### 11.3. Seed qua API hay repository?

| Cách seed | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| API thật | Kiểm full business path | Setup chậm hơn nhưng realistic |
| Repository/SQL | Chuẩn bị trạng thái phức tạp nhanh | Phải tôn trọng schema/constraints |
| Test builder/factory | Tạo domain state có ý nghĩa | Tránh hidden defaults |
| Migration fixture | Upgrade compatibility | Dùng baseline versioned, không copy DB mutable |

Seed qua repository không thay thế assertion API/transaction nếu mục tiêu test chính là API path. Hãy chọn fixture setup đơn giản nhưng vẫn giữ oracle đúng boundary.

### 11.4. Seed data phải được commit khi async worker cần đọc

Nếu test method được annotate `@Transactional`, seed row có thể chưa commit trước khi Kafka consumer thread truy vấn. Dùng transaction setup riêng commit rõ ràng:

~~~java
transactionTemplate.execute(status -> {
    orderRepository.save(order);
    return null;
}); // transaction committed before publishing the event
~~~

Cần xác minh propagation/isolation thật của app; không dựa vào `flush()` để nghĩ rằng transaction đã commit.

## 12. Business concurrency test: giữ race có chủ đích bên trong test

Isolation không có nghĩa tất cả requests phải tuần tự. Có hai loại song song:

- **Suite parallelism:** nhiều test cases chạy đồng thời nhưng không can thiệp dữ liệu của nhau.
- **Scenario concurrency:** nhiều actors trong cùng test cùng tác động một business resource để kiểm race condition.

Ví dụ kiểm tồn kho có 5 units, hai checkout cùng yêu cầu 4 units. Test phải gửi hai requests đồng thời trong **một TestScope**:

~~~java
var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

Future<Response> a = pool.submit(() -> {
    start.await();
    return checkout(tenantId, sku, 4);
});
Future<Response> b = pool.submit(() -> {
    start.await();
    return checkout(tenantId, sku, 4);
});

start.countDown();

Response ra = a.get(10, TimeUnit.SECONDS);
Response rb = b.get(10, TimeUnit.SECONDS);
~~~

Sau đó assert tổng reservation không vượt 5, chỉ một checkout có thể thành công theo business contract và không có negative stock. Ví dụ cần `try/finally` để shutdown executor, bounded waits và giữ scope riêng; không để thread còn sống sau test.

### 12.1. Đừng cô lập hai actors khỏi nhau

Nếu test tạo hai tenant hoặc database schemas riêng cho hai requests trong bài oversell, nó không còn kiểm cùng inventory. Cả hai phải truy cập **cùng SKU/warehouse/stock row** theo domain, nhưng test invocation vẫn có namespace riêng với tests khác.

### 12.2. Barrier tốt hơn khởi chạy futures nối tiếp

`CountDownLatch`/barrier giúp đồng bộ điểm bắt đầu; nó không đảm bảo hai HTTP requests thực sự tới transaction cùng lúc. Nếu cần kiểm race cụ thể, thêm instrumentation/test hook tại boundary thích hợp và dùng nhiều rounds có kiểm soát. Đừng giả định một lần `submit` tạo concurrency chính xác.

### 12.3. Assert invariant, không assert winner

Không nên khẳng định request A luôn thắng; scheduler/DB lock có thể quyết định khác nhau. Assert các invariants: reserved quantity ≤ stock, không có hai confirmed reservations vượt capacity, loser nhận conflict/insufficient stock theo contract.

### 12.4. Kiểm isolation giữa hai scenario chạy đồng thời

Chạy test oversell hai lần song song với hai `TestScope` khác nhau. Mỗi scenario có SKU/warehouse/tenant riêng để không nhiễu; bên trong mỗi scenario, hai actors cùng đua trên một inventory. Đây là mô hình vừa cô lập suite vừa kiểm concurrency thật.

## 13. Cleanup: chỉ xóa resource sau khi không còn consumer/worker sở hữu nó

Cleanup là một phần của correctness. Nếu xóa Redis key hoặc DB rows trước khi background work kết thúc, test có thể tạo race mới trong teardown.

### 13.1. Trình tự cleanup đề xuất

~~~mermaid
flowchart TD
    A[Test assertion completed or failed] --> B[Capture bounded failure evidence]
    B --> C[Stop new triggers for this scope]
    C --> D[Await in-flight jobs and consumers]
    D --> E{All owned workers terminal?}
    E -->|No| F[Record cleanup timeout and keep diagnostic state]
    E -->|Yes| G[Delete test-owned Redis keys]
    G --> H[Delete owned Kafka/Rabbit resources]
    H --> I[Delete test-owned DB rows/schema]
    I --> J[Close HTTP stubs and executors]
    J --> K[Verify no residual owned resources]
~~~

Thứ tự cụ thể phụ thuộc app. Ví dụ nếu consumer cần đọc DB để hoàn tất, không xóa DB trước consumer. Nếu test đang kiểm consumer shutdown, phải chụp evidence và xác nhận termination đúng contract.

### 13.2. Cleanup idempotent

Cleanup có thể được gọi ở `@AfterEach`, JUnit extension close hoặc fallback hook. Viết theo kiểu idempotent: resource đã absent thì thành công; resource không thuộc scope thì không xóa; lỗi một resource không làm bỏ qua cleanup còn lại. Lưu danh sách lỗi teardown và không che assertion failure đầu tiên.

### 13.3. Đăng ký resource ngay khi tạo

Một `TestResourceRegistry` có thể lưu cleanup callbacks theo scope:

~~~java
try (TestResourceRegistry resources =
         TestResourceRegistry.forScope(scope)) {
    String topic = resources.createKafkaTopic();
    String schema = resources.createDatabaseSchema();
    String keyPrefix = resources.registerRedisPrefix();

    // Execute test and assertions.
}
~~~

Đây là interface minh họa. Cleanup registry nên đóng theo reverse creation order nếu dependencies yêu cầu, có timeout, giữ primary test exception và gắn suppressed cleanup errors. Không dùng static registry shared giữa parallel test invocations.

### 13.4. Cleanup timeout là failure cần chẩn đoán

Nếu consumer không stop sau 10 giây, ghi thread name, group ID, assignment, in-flight event ID và resource namespace. Không kill thread bằng deprecated unsafe mechanisms; stop listener/executor theo API, interrupt nếu contract hỗ trợ và chờ bounded termination. Nếu không dừng, fail cleanup/environment và bảo vệ run tiếp theo khỏi resource pollution.

### 13.5. Residual resource sweeper

Một CI job có thể dọn resource mang label `testRunId` sau khi toàn run kết thúc hoặc khi run stale vượt TTL. Sweeper phải:

- Chỉ xóa resource có label/namespace được cấp bởi harness.
- Không xóa container/topic/schema dùng chung không xác định owner.
- Có dry-run/report số resource trước xóa khi cần.
- Ghi resource còn sót và lý do cleanup fail.
- Không thay cleanup per-test bằng sweeper cuối ngày.

## 14. Isolation và locking trong database

Không phải mọi race cần namespace; có race cần database synchronization thật.

### 14.1. Pessimistic lock

Nếu application dùng `SELECT ... FOR UPDATE`, test cần tạo contention bằng hai transactions/threads và kiểm một transaction chờ/nhận trạng thái đúng. Dùng separate connections; một transaction không thể kiểm concurrency nếu cả hai operations chạy trong cùng persistence context/connection.

### 14.2. Optimistic locking

Với `@Version`, tạo hai transactions đọc cùng version rồi cập nhật. Kỳ vọng một update thành công, update còn lại nhận optimistic locking failure/retry theo contract. Đảm bảo transactions thật sự overlap; chỉ gọi hai repository methods tuần tự không kiểm race.

### 14.3. Unique constraints và idempotency

Một constraint unique trên `(tenant_id, idempotency_key)` cần được kiểm qua hai concurrent inserts. Assert một record committed và request còn lại nhận kết quả conflict/idempotent response phù hợp. Không chỉ kiểm Java-level `synchronized` vì nhiều app instances/processes không chia sẻ monitor.

### 14.4. Isolation level và visibility

Test cần biết transaction isolation (`READ COMMITTED`, `REPEATABLE READ`, ... ) và khi nào snapshot được tạo. Một test đọc trong transaction cũ có thể không thấy row mới dù row đã commit; mở transaction mới/clear persistence context trước assertion. `flush()` đẩy SQL nhưng không commit.

### 14.5. Advisory locks và test ownership

Nếu app dùng PostgreSQL advisory lock, test lock key phải theo business resource có chủ đích. Test isolation không nên vô tình dùng cùng advisory key giữa unrelated tests; ngược lại, concurrency test phải chia sẻ key trong cùng scenario để kiểm mutual exclusion.

## 15. Spring transactions và asynchronous boundaries

### 15.1. Transaction test rollback chỉ bảo vệ transaction test-managed

Nếu `@SpringBootTest` method có `@Transactional`, transaction có thể rollback sau method, nhưng:

- `REQUIRES_NEW` transaction trong service có thể commit độc lập.
- Kafka listener thread dùng transaction khác.
- HTTP stub đã ghi request journal.
- Redis đã cập nhật projection.
- Scheduler/job đã commit trạng thái.

Do đó test cần cleanup ngoài DB transaction cho những resources này.

### 15.2. Test outbox atomicity

Tạo failure ở giữa transaction và assert cả order row/outbox row cùng commit hoặc cùng rollback. Nếu publisher chạy sau commit, không assert broker message cùng transaction với DB; contract đúng là outbox durable trước, relay publish sau. Với test crash window, dừng/restart relay ở checkpoint có kiểm soát.

### 15.3. Test after-commit listeners

Một Spring `@TransactionalEventListener(AFTER_COMMIT)` không chạy nếu transaction chưa commit. Test phải trigger qua API/service trong transaction thực và đợi listener effect; không gọi listener method trực tiếp vì sẽ bỏ qua transactional event phase.

### 15.4. Không để rollback xóa dữ liệu trước khi observer đọc

Nếu test seed trong transaction chưa commit, worker thread không thấy. Nếu test assertion chạy trong persistence context cũ, nó có thể thấy stale entity. Phân tách setup/trigger/observe transaction boundaries, dùng repository mới hoặc clear entity manager theo đúng contract.

## 16. Test fixture versioning và data reset

Một suite song song cần fixture predictable nhưng không dùng một snapshot mutable chung.

### 16.1. Fixture theo builder và scenario

~~~java
OrderScenario scenario = OrderScenario.builder(scope)
    .tenant(scope.tenantId())
    .sku("SKU-BOOK")
    .stock(5)
    .paymentMode(PaymentMode.AUTHORIZED)
    .build();

scenario.seed();
~~~

Scenario builder nên mô tả business state, còn seed implementation ghi DB/Redis/topic theo scope. Không tự động publish event khi `seed()` nếu test cần kiểm outbox/relay; chia rõ `seedDatabaseState`, `publishInputEvent` và `awaitProjection`.

### 16.2. Migration baseline fixtures

Migration tests cần baseline versioned (ví dụ schema v12) và dữ liệu mẫu nhỏ. Không dùng một PostgreSQL volume đã chạy qua nhiều migrations từ lần trước. Tạo DB/schema fresh hoặc restore baseline fixture có checksum, chạy migration thật, assert data/schema.

### 16.3. Reset strategy

| Reset method | Phù hợp | Cẩn trọng |
| --- | --- | --- |
| Delete test-owned rows | Shared DB tables | FK/order, async worker |
| Drop test-owned schema | Schema-per-test/shard | Connection search_path |
| Truncate entire tables | Exclusive DB/container | Không chạy parallel shared DB |
| Restart container | Per-class/per-test isolation | Startup cost/context cache |
| Redis prefix delete | Shared Redis | Scan/late writes |
| Topic per test | Kafka | Metadata cleanup |
| Queue per test | RabbitMQ | Consumer/connection lifecycle |

### 16.4. Dữ liệu deterministic và random seed

Dùng seed cố định để tái hiện data generator, nhưng namespace vẫn cần unique. Ví dụ cùng seed tạo SKU/quantity pattern giống nhau nhưng order ID/testRunId khác nhau. Lưu seed trong failure artifact để replay.

### 16.5. Tránh thời gian và ID giả định

Không dựa vào `MAX(id)+1`, timestamp millisecond hoặc thứ tự test execution để tạo IDs. Dùng UUID/sequence/DB generated IDs và lưu association trong TestScope. Không assert rằng test A luôn chạy trước B khi JUnit/CI chạy concurrent.

## 17. Diagnosing failures khi chạy song song

Khi suite fail, phân loại trước:

| Nhóm | Triệu chứng | Evidence |
| --- | --- | --- |
| Data collision | Test đọc row của test khác | tenant/testRunId/row ownership |
| Cache contamination | Payload/version không đúng | Redis key prefix + writer IDs |
| Queue cross-consumption | Event ID thiếu hoặc thuộc test khác | topic/group/partition/offset |
| Late worker write | Row xuất hiện sau cleanup | job ID, thread, timestamps |
| Context/container stale | Connection refused tới port cũ | context ID + container lifecycle |
| Transaction visibility | Consumer không thấy fixture | commit timestamps/transaction IDs |
| Resource exhaustion | Timeout hàng loạt khi parallel | CPU/RAM/DB pool/container logs |
| Real business race | Invariant vi phạm với actors cùng resource | transaction timeline/ledger |
| Missing shard/report | Suite pass dù shard không có XML | expected/actual shard manifest |

### 17.1. Mỗi test phải phát correlation IDs

Tối thiểu log `testRunId`, `shardId`, `logicalTestId`, `invocationId`, `tenantId`, `orderId`, `eventId`, `consumerGroupId`. Nếu log không thể liên kết test với DB/broker/cache, chẩn đoán race gần như đoán.

### 17.2. Capture evidence trước cleanup

Khi assertion fail, thu snapshot read-only có giới hạn trước khi xóa resource: order/outbox rows, processed event, Redis version, Kafka offsets, HTTP stub journal, worker status. Không consume message hoặc reset server để “xem thử”.

### 17.3. Giữ first failure và attempt history

Nếu test fail lần đầu rồi pass khi rerun, ghi `FLAKY_RERUN_PASS`, không overwrite failure. Cùng SHA/config/resource versions càng tốt để so sánh. Rerun trên environment khác không đủ chứng minh flaky.

### 17.4. Phân biệt lỗi do parallelism và bug production

Chạy isolated, cùng test scope, rồi full parallel suite có thể giúp khoanh vùng:

- Fail cả isolated và parallel → có thể deterministic regression/test defect.
- Pass isolated, fail parallel với cùng scope → shared state/resource contention hoặc production race.
- Fail chỉ khi DB/broker load cao → resource capacity/liveness hoặc bug nhạy timing.
- Fail khi shard khác chạy → resource namespace cross-process chưa đủ.

Những patterns chỉ là tín hiệu điều tra, không kết luận tự động.

## 18. End-to-end lab: tạo order đồng thời và kiểm projection

Phần này ghép các quy tắc isolation vào một kịch bản trong project Spring Boot mẫu. Các tên class/repository là giả định; điều chỉnh theo API/domain của dự án.

### 18.1. Contract của scenario

Input:
- Hai test invocations chạy song song, mỗi invocation có `TestScope` riêng.
- Mỗi invocation tạo một order qua HTTP API.
- Mỗi order có outbox event, consumer cập nhật trạng thái và Redis projection.
- Trong mỗi invocation, một duplicate event có thể được gửi lại để kiểm idempotency.

Expected:
- Hai orders có IDs/tenant namespaces khác nhau.
- Mỗi order chỉ có một processed business effect.
- Outbox row và order row có quan hệ transaction đúng.
- Redis keys không đè nhau.
- Mỗi read API trả đúng tenant/order.
- Cleanup của invocation A không ảnh hưởng invocation B.

### 18.2. Arrange: khởi tạo TestScope và fixture

~~~java
TestScope scope = TestScope.create(
    ciRunId, ciShardId, "order-e2e-it");

String orderId = orderFixture.createPendingOrderId(scope);
String eventId = "evt-" + scope.namespace();

testResourceRegistry.register(scope);
~~~

Test harness nên tạo IDs qua factory và ghi ownership record. Không tự gán cùng orderId cho tất cả tests. Nếu test kiểm duplicate event, duplicate dùng cùng eventId trong một scope, không dùng chung event ID giữa invocations.

### 18.3. Act: gọi API thật

~~~java
OrderResponse created = orderClient.createOrder(
    scope.tenantId(),
    new CreateOrderRequest(orderId, "SKU-BOOK", 1),
    Map.of("X-Test-Run-ID", scope.runId()));

assertThat(created.orderId()).isEqualTo(orderId);
assertThat(created.status()).isEqualTo("PENDING");
~~~

Nếu API tự sinh order ID, lấy ID từ response rồi gắn vào scope evidence; không đoán ID. Nếu authentication có tenant claim, tạo principal/credentials test-only tương ứng thay vì chỉ đặt header tenant không được xác thực.

### 18.4. Wait: consumer readiness và committed effect

Trước khi publish trực tiếp duplicate event, chờ test-owned consumer ready. Với event do outbox relay phát, chờ processed-event ledger chứa event ID và order state đã commit. Không assert ngay sau HTTP 202.

~~~java
await("consumer commits event")
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertThat(processedEvents.exists(scope.tenantId(), eventId))
            .isTrue();
        assertThat(orderRepository.findStatus(orderId, scope.tenantId()))
            .contains(OrderStatus.CONFIRMED);
    });
~~~

### 18.5. Assert: kiểm nguồn authoritative và projection

~~~java
assertThat(paymentLedger.successfulCharges(scope.tenantId(), orderId))
    .isEqualTo(1);

await("redis projection catches up")
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        OrderView view = orderReadApi.get(scope.tenantId(), orderId);
        assertThat(view.status()).isEqualTo("CONFIRMED");
        assertThat(view.version()).isGreaterThanOrEqualTo(2);
    });
~~~

Nếu cache eventual consistency có SLA khác, lấy deadline từ contract. Không assert Redis payload trước khi event processor hoàn tất; cũng không đọc projection của một test scope khác.

### 18.6. Duplicate event: kiểm business effect exactly once

Gửi lại cùng event ID trong cùng test scope, chờ consumer xử lý duplicate/replay và assert processed ledger/charge count không tăng. Nếu hệ thống dùng at-least-once delivery, số lần delivery có thể lớn hơn một; invariant cần kiểm là **business side effect** không bị nhân đôi.

### 18.7. Teardown: stop, capture, cleanup

Trong finally/extension:
1. Stop new event triggers cho scope.
2. Await in-flight consumer/job đến terminal hoặc timeout có chẩn đoán.
3. Capture evidence nếu test fail.
4. Xóa Redis prefix, topic/group và DB rows đúng scope.
5. Close HTTP stub scenario và executors.
6. Verify không còn owned resources.

Không dùng `FLUSHDB`, truncate bảng chung hoặc delete toàn topic.

## 19. CI workflow: shard isolation và aggregate completeness

Một job matrix có thể chia test lanes theo boundary:

~~~yaml
name: integration-parallel

on:
  pull_request:
  merge_group:
    types: [checks_requested]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    strategy:
      fail-fast: false
      matrix:
        shard: [db, api, messaging, cache]
    runs-on: ubuntu-latest
    env:
      CI_RUN_ID: ${{ github.run_id }}
      CI_ATTEMPT: ${{ github.run_attempt }}
      CI_SHARD_ID: ${{ matrix.shard }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Run shard suite
        run: ./mvnw -B -ntp verify -Pci-${{ matrix.shard }}
      - name: Upload reports and ownership manifest
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: it-${{ github.run_id }}-${{ matrix.shard }}
          path: |
            **/target/failsafe-reports/**
            **/target/it-manifest/**
          if-no-files-found: warn

  aggregate:
    if: ${{ always() }}
    needs: [integration]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          pattern: it-*
          path: evidence
          merge-multiple: true
      - name: Validate expected shards and test IDs
        env:
          MATRIX_RESULT: ${{ needs.integration.result }}
          CANDIDATE_SHA: ${{ github.sha }}
        run: ./ci/aggregate-integration-results.sh
~~~

Ví dụ này minh họa cấu trúc, không phải workflow production hoàn chỉnh. Maven profiles và aggregator scripts cần được cấu hình. Aggregate step phải biết **expected shard set** độc lập; download-artifact chỉ lấy những artifacts tồn tại, không tự chứng minh tất cả matrix jobs hoàn tất.

### 19.1. Tại sao fail-fast false?

Với integration suite, nếu shard DB fail, vẫn có thể muốn shard messaging/cache chạy để thu evidence và giảm vòng debug. Nhưng aggregate gate vẫn fail khi một required shard fail. fail-fast false không biến suite thành nonblocking.

### 19.2. Mỗi shard có namespace khác nhau

`CI_SHARD_ID` phải được đưa vào TestScope. Nếu shards cùng dùng một PostgreSQL container host hoặc remote broker, schema/topic/group/cache prefixes vẫn phải khác. CI run ID đơn lẻ không đủ nếu tất cả shards dùng chung run ID.

### 19.3. Candidate SHA phải giống nhau

Tất cả shards phải checkout/test cùng candidate ref/SHA. Không để job checkout main mới nhất riêng lẻ; merge group phải dùng merge candidate SHA. Aggregator block nếu bất kỳ envelope nào lệch SHA.

### 19.4. Report upload warning không đủ để PASS

if-no-files-found: warn chỉ giúp workflow không fail ngay ở upload step. Aggregate policy vẫn phải block khi report required missing, XML invalid hoặc executed count bằng 0. Một artifact thiếu không được diễn giải thành “0 failures”.

### 19.5. Matrix không phải sharding theo class tự động

Bảng matrix trên chia boundary lanes. Nếu cần chia class lists, selector phải tạo deterministic manifest và kiểm:
- Union các shards bằng selected test IDs.
- Không bỏ test IDs.
- Không có duplicate execution ngoài policy.
- Expected shard count khớp actual job results.
- Logical IDs required xuất hiện trong report.

## 20. Điều chỉnh parallelism bằng số liệu

Tăng threads có thể làm suite chậm hơn nếu database pool, broker partitions hoặc Docker host đã bão hòa.

### 20.1. Metrics nên thu

| Metric | Ý nghĩa |
| --- | --- |
| Test queue wait | JUnit/Gradle worker chờ thread |
| Container startup p50/p95 | DB/Kafka/Redis readiness |
| PostgreSQL active connections | Connection pool saturation |
| Kafka consumer assignment time | Group startup/rebalance |
| Redis command latency | Cache contention |
| CPU/memory/disk I/O | Runner/container pressure |
| Test duration p50/p95 | Regression về runtime |
| Timeout/flaky rate | Nhiễu do scheduling/resource |
| Cleanup duration/failure | Worker/resource leaks |
| Residual resources | Isolation/teardown debt |

### 20.2. Tăng concurrency theo nấc

Một rollout có thể là:
1. Chạy tuần tự, bật namespace và cleanup trước.
2. Parallel methods trong một class không có global state.
3. Parallel classes cùng JVM.
4. Nhiều JVM forks.
5. CI shards với namespace cross-process.
6. Tăng matrix/parallelism sau khi capacity đo được.

Sau mỗi nấc, so sánh functional outcomes, first-failure rate, p95 runtime và residual resources. Nếu lỗi tăng, dừng tăng và phân loại; không bật max parallel ngay từ đầu.

### 20.3. Không dùng một thread count cho mọi lane

DB migration tests có thể cần serial execution trong schema riêng; API tests có thể scale ngang; Kafka consumer tests bị giới hạn bởi partitions; cache tests bị giới hạn bởi shared Redis CPU. Tách lane parallelism theo dependency bottleneck.

### 20.4. Context reuse và container reuse là hai quyết định khác nhau

Có thể reuse Spring context nhưng dùng namespace test-owned rows; cũng có thể dùng container shared nhưng context riêng. Đừng gắn mọi lifecycle thành “reuse all” hoặc “restart all”. Xác định từng resource: ai start, ai reference, ai stop, và khi nào safe to delete.

### 20.5. Khi CI runner quá tải

Giảm shard count hoặc giới hạn concurrent containers; không tăng Awaitility deadline vô hạn. Nếu test thực sự phải chạy dưới load, kiểm capacity với resource budget đã định; nếu chỉ cần correctness, không để runner contention làm kết quả không deterministic.

## 21. Tiêu chí chấp nhận một suite parallel-ready

Một suite chỉ nên được đánh dấu parallel-ready khi:

- Mỗi test có stable ID, scope và ownership.
- Mutable DB/cache/queue resources được namespace hoặc serialize có lý do.
- No global cleanup có thể phá test khác.
- Async fixtures commit đúng boundary.
- Consumer/job readiness và completion có observable signal.
- Spring context/container lifecycle tương thích.
- JUnit, Maven/Gradle và CI concurrency được tính tổng.
- Failures có correlation IDs và first-failure evidence.
- Cleanup đợi workers, idempotent và bounded.
- Expected shards/reports/logical IDs được aggregate đầy đủ.
- Test isolated và parallel full suite đều đạt.
- Không có residual rows/keys/topics/workers sau run.
- Performance/flake metrics không suy giảm ngoài ngưỡng policy.

### 21.1. Chạy test lặp để tìm nhiễu, nhưng đừng chỉ đếm pass

Một test có thể pass 100 lần khi chạy một mình nhưng fail khi chạy cùng suite. Cần stress/repeat trong điều kiện parallel thực, với seed được lưu, namespace unique và evidence first failure. Repeat là công cụ khám phá, không thay causal fix.

### 21.2. Đảm bảo suite không cần thứ tự ngầm

Có thể chạy classes theo nhiều thứ tự ngẫu nhiên (nếu framework hỗ trợ) để phát hiện order dependency. Không viết test B phụ thuộc test A đã seed data; mỗi test setup độc lập hoặc scenario group có ownership/lifecycle tường minh.

### 21.3. Kiểm shutdown sau test failure

Chạy một scenario cố ý fail trong branch thử, rồi xác minh consumer/executor/container cleanup và shard tiếp theo không thấy dữ liệu cũ. Test teardown chỉ được coi ổn nếu failure path cũng được kiểm, không chỉ happy path.

## 22. Spring TestContext: cache context nhưng không làm stale dependencies

Spring TestContext có thể cache ApplicationContext để giảm thời gian khởi tạo. Điều này hữu ích nhưng tạo ra một ràng buộc lifecycle: context được cache có thể tiếp tục giữ DataSource/Kafka/Redis connection tới containers đã dừng.

### 22.1. Context cache key và dynamic properties

Hai test classes có cùng cấu hình có thể reuse context. Nếu dynamic property thay đổi container host/port nhưng Spring cache key không phản ánh khác biệt đúng cách, context có thể trỏ endpoint cũ. Tránh thay container instance sau khi context đã khởi tạo nếu chưa quản lý cache lifecycle tương ứng.

### 22.2. Một pattern per-suite container

~~~java
@Testcontainers
@SpringBootTest
class OrderEventIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }
}
~~~

Snippet minh họa, cần xác nhận image/module Testcontainers Kafka và version phù hợp dự án. `@Container static` thường có lifecycle theo class; với Spring context cache dùng qua classes, container có thể dừng sau class đầu trong khi context vẫn còn cache. Một suite dùng chung có thể cần container singleton quản lý bên ngoài lifecycle class, hoặc context cache được đóng đúng lúc. Không trộn hai lifecycle tùy tiện.

### 22.3. Singleton container pattern cần có shutdown rõ

Một cách là tạo test infrastructure singleton với JVM lifecycle, khởi động containers trước Spring context và dừng sau khi suite kết thúc. Điều kiện:

- Không để test khác tự dừng container dùng chung.
- Dynamic properties được bind sau khi container start.
- Mọi test classes dùng cùng immutable endpoints.
- Khi suite kết thúc, Spring contexts được đóng trước hoặc đồng thời theo lifecycle có kiểm soát.
- CI job process termination luôn dọn container; không dựa vào `@AfterAll` nếu runner bị kill.

### 22.4. Khi nào dùng @DirtiesContext?

`@DirtiesContext` đóng/loại context khỏi cache, hữu ích khi test cố ý làm thay đổi singleton bean/global context state. Dùng quá nhiều làm startup chậm. Nó **không** tự xóa DB/Kafka/Redis data và không giải quyết shared resource contamination. Ưu tiên test-owned data và reset bean state rõ ràng.

### 22.5. Parallel tests và mutable Spring beans

Singleton beans thường được chia sẻ giữa request threads. Production service phải thread-safe; test cũng không nên thay `@MockBean`/configuration mutable giữa parallel classes trong cùng context. Nếu cần một fake mutable bean, nó phải key state theo test scope hoặc dùng context riêng.

## 23. Testcontainers: chọn lifecycle theo phạm vi resource

| Pattern | Container lifecycle | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| Per-method | Mỗi test invocation | Isolation rất cao, suite nhỏ | Startup quá đắt |
| Per-class static | Một class | Class dùng riêng, context không stale | Cross-class reuse nguy hiểm |
| Per-shard | Một stack cho worker/shard | CI parallel với schema/namespace riêng | Shared state trong shard |
| Per-suite singleton | Cả JVM | Local/CI suite có context thống nhất | Phải quản shutdown/context |
| Remote shared test service | Nhiều jobs | Resource nặng, service managed | Namespace/permissions/network |

### 23.1. Container readiness phải đúng service contract

Port open không có nghĩa database migrations hoàn tất hoặc Kafka listener đã assigned. Dùng wait strategy/health checks cho service, sau đó ứng dụng phải expose readiness signal thích hợp. Một container `isRunning()` chỉ nói process/container đang chạy.

### 23.2. Network và dynamic ports

Không giả định container port host cố định. Lấy mapped port sau startup và bind qua Spring properties. Nếu tests cùng host ports, để Testcontainers/OS cấp dynamic ports. Container network aliases có thể giúp app container giao tiếp, nhưng mỗi network/resource phải thuộc run/shard scope.

### 23.3. Reuse containers và mutable state

Container reuse trong local dev có thể tăng tốc, nhưng DB/Redis/Kafka state có thể sót giữa runs. CI shared runner không nên bật reuse tùy tiện. Nếu dùng reusable container, cleanup/test namespace và schema migrations phải deterministic; không cache mutable database volume rồi gọi đó là fresh integration environment.

### 23.4. Chọn image version có thể tái lập

Pin image version/digest theo policy. Không dùng `latest` khiến hai shards của cùng commit vô tình chạy broker khác nhau khi registry cập nhật. Ghi container image, JDK, database version và Testcontainers version vào failure metadata.

### 23.5. Resource limits và cleanup

Một shard có thể start PostgreSQL, Kafka, Redis và app context. Đặt memory/CPU budget, log size và timeout. Sau khi test fail, thu logs bounded trước khi stop; dọn container/network/volume test-owned. CI runner bị terminate cần cơ chế cleanup ngoài process, tránh orphan containers ăn disk của job sau.

## 24. JUnit 5 parallel execution: bật theo tầng và hiểu shared state

JUnit Jupiter parallel execution có thể cấu hình bằng `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
junit.jupiter.execution.parallel.config.fixed.max-pool-size = 4
~~~

Đây là điểm khởi đầu, không phải cấu hình tối ưu mọi dự án. Parallelism thực tế còn chịu ảnh hưởng của Surefire/Failsafe forks, Gradle max workers và CI shards. Nếu có 4 forks × 4 JUnit threads × 4 shards, có thể có tới 64 test invocations đồng thời (chưa tính worker threads ứng dụng).

### 24.1. Resource locks cho test thực sự dùng chung

JUnit `@ResourceLock` có thể serialize những tests truy cập resource global:

~~~java
@ResourceLock(
    value = "shared-test-broker-admin",
    mode = ResourceAccessMode.READ_WRITE
)
class BrokerAdminConfigurationIT {
    // Tests that modify broker-wide configuration.
}
~~~

Lock chỉ có hiệu lực trong phạm vi JUnit engine/plan mà nó điều phối; không khóa giữa JVMs hoặc CI jobs. Không dùng resource lock như cách thay namespace cho dữ liệu. Một test ghi Redis key riêng không cần lock toàn Redis.

### 24.2. @Execution(SAME_THREAD) không giải quyết cross-process

`@Execution(SAME_THREAD)` có thể giữ thứ tự execution trong một context JUnit cụ thể, nhưng CI shard khác vẫn chạy song song. Nếu test dùng shared database table, cần isolation resource hoặc database lock có phạm vi phù hợp; đừng nghĩ annotation khóa toàn pipeline.

### 24.3. Test instance lifecycle

`PER_METHOD` tạo instance mới cho mỗi test method, giảm shared instance fields. `PER_CLASS` cho phép dùng instance chung và `@BeforeAll` non-static, nhưng fields mutable cần thread-safe nếu methods concurrent. Đừng lưu `currentOrderId` vào field dùng chung trong PER_CLASS class chạy concurrent.

### 24.4. Parallelism có thể làm lộ production race thật

Nếu hai requests cùng reserve stock nhưng hệ thống oversell, parallel test là cách tốt để phát hiện bug. Không serialize mọi test concurrency chỉ để pipeline xanh. Phân biệt **test contamination** (hai tests dùng chung fixture ngoài ý muốn) với **business concurrency scenario** (hai actors cùng tác động một resource theo yêu cầu). Cái thứ hai phải giữ concurrency bên trong test.

### 24.5. Giới hạn concurrency theo dependency capacity

Một test có thể mở 10 JDBC connections và 3 Kafka consumers. Tăng JUnit pool 4 → 16 có thể vượt DB pool/container memory. Chọn parallelism dựa trên connection pools, broker partitions, CPU/RAM/disk và p95 startup, không chỉ số cores.

## 25. Maven/Gradle và CI: tránh nhân parallelism không kiểm soát

Parallelism có thể nhân ở nhiều tầng:

~~~text
CI matrix:  4 shards
Maven forkCount: 2 per shard
JUnit pool: 4 per fork
Potential test invocations: 4 × 2 × 4 = 32
~~~

Nếu mỗi invocation mở 2 consumers, có thể có 64 consumers. Cần tính capacity và resource ownership.

### 25.1. Maven Failsafe/Surefire

Các tham số fork/thread phải được cấu hình có chủ đích. Tránh đồng thời tăng `forkCount`, `parallel` của plugin và JUnit thread pool mà không đo. `reuseForks` ảnh hưởng static state/container reuse; một fork mới không tự có database namespace mới nếu test scope dựa global env.

### 25.2. Gradle workers

Gradle `maxParallelForks` có thể tạo nhiều test JVMs. Test data isolation phải hoạt động qua processes; static maps/locks trong một JVM không chia sẻ với JVM khác. CI env cần inject `CI_SHARD_ID` và process/worker identity để namespace không trùng.

### 25.3. CI sharding

Partition tests theo duration hoặc stable hash, nhưng manifest phải chứng minh union của shards bằng selected tests và không mất shard. Mỗi shard có DB schema/topic/Redis namespace riêng hoặc test-owned IDs; không dùng cùng consumer group giữa jobs.

### 25.4. Expected shard manifest

~~~json
{
  "runId": "ci-485",
  "candidateSha": "abc123",
  "expectedShards": ["db-0", "api-1", "messaging-2", "cache-3"],
  "requiredLogicalTests": [
    "order-commit-it",
    "consumer-replay-it",
    "projection-convergence-it"
  ]
}
~~~

Aggregator phải block nếu missing `messaging-2`, XML malformed, wrong SHA hoặc required logical ID không xuất hiện. Không chỉ tổng hợp những reports được upload thành công.

### 25.5. Report path riêng

Đặt artifact names chứa run/shard/lane/module, ví dụ `it-ci485-messaging-2`. Không để hai jobs ghi cùng workspace/network volume hoặc upload artifact trùng tên làm overwrite. Aggregate report giữ link tới raw reports và attempt history.

## 26. Deterministic synchronization: readiness, barriers và bounded polling

Một test asynchronous không nên đoán thời gian xử lý bằng sleep. Cần xác định mốc causal:

~~~mermaid
sequenceDiagram
    participant T as Test
    participant API as Order API
    participant DB as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    participant R as Redis
    T->>API: POST /orders (unique scope)
    API->>DB: INSERT order + outbox
    DB-->>API: COMMIT
    API-->>T: 202 + orderId
    Note over T,K: Wait for test-owned consumer readiness
    DB->>K: Outbox relay publishes event
    K->>C: Deliver event
    C->>DB: Commit processed-event + order state
    C->>R: Update projection version
    T->>DB: Poll committed order state
    T->>R: Poll projection version
    T->>T: Assert invariant before deadline
~~~

### 26.1. Phân biệt readiness và completion

- Container running: container process sống.
- Service ready: health/readiness contract đáp ứng.
- Kafka listener assigned: consumer đã được cấp partitions.
- Producer acknowledged: broker đã nhận record.
- Consumer committed: business transaction/processed ledger đã commit.
- Projection converged: Redis/read API phản ánh version cần thiết.

Test phải đợi đúng mốc cần assert. Không thay `consumer committed` bằng `producer acknowledged`.

### 26.2. Awaitility với timeout hữu hạn

~~~java
await("order becomes CONFIRMED")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderRepository.findStatus(orderId, tenantId))
            .contains(OrderStatus.CONFIRMED));
~~~

Deadline cần dựa latency p95/p99 CI và business SLA, không tăng vô hạn để che liveness regression. Khi timeout, ghi last observed state, attempt count và correlation IDs.

### 26.3. Barrier trước publish

Với Kafka, chờ listener assignment/position phù hợp trước publish nếu test cần đảm bảo consumer đã sẵn sàng. Với HTTP stub, chờ server bind port và scenario được register. Với scheduled worker, chờ job lease/worker ready. Barrier phải phản ánh application state, không phải một fixed sleep.

### 26.4. Monotonic time cho elapsed deadlines

Dùng Awaitility/monotonic elapsed clock cho timeout, UTC `Instant` cho audit timestamps. Wall clock có thể đổi do NTP/DST; không tính elapsed duration bằng `LocalDateTime.now()` trừ nhau. Khi cần business time, inject `Clock` rõ ràng.

### 26.5. Negative assertions cần biết processing đã hoàn tất

Assert “không có payment charge” ngay sau request có thể pass vì worker chưa xử lý. Đợi terminal/rejected marker hoặc processing window có contract, rồi kiểm provider ledger và DB side effects. Không dùng “không thấy trong 100ms” làm bằng chứng không xảy ra.

## 27. Failure drills: cố ý tạo nhiễu để chứng minh isolation

Một suite chỉ được coi là parallel-ready khi đã thử failure paths, không chỉ chạy happy path.

### Drill A — Redis key collision

Tạo hai TestScopes khác nhau nhưng cùng business order ID. Ghi payload khác nhau vào hai cache keys, chạy đồng thời, rồi cleanup scope A và xác minh key B còn nguyên.

**Expected:** prefix khác nhau; cleanup A không xóa B.

### Drill B — Kafka cross-consumption

Trong sandbox, cho hai consumers dùng chung topic/group, gửi events gắn test IDs và quan sát partition assignment/consumption. Sau đó chuyển sang topic/group namespace riêng và chạy lại.

**Expected:** contamination có thể tái hiện; isolation loại bỏ cross-consumption. Không dùng production broker hoặc dữ liệu thật.

### Drill C — Worker ghi sau cleanup

Tạo worker xử lý chậm có latch. Trigger job, cố ý cleanup sớm để chứng minh late write; sửa bằng terminal-state barrier và kiểm residual rows.

**Expected:** cleanup chỉ bắt đầu sau khi owned worker terminal; timeout có diagnostic.

### Drill D — Spring context trỏ container đã dừng

Tạo cached Spring context nhưng Testcontainer lifecycle theo class. Chạy class A rồi class B để quan sát stale connection. Chọn per-suite container hoặc context lifecycle phù hợp.

**Expected:** không reuse context giữ connection tới container đã stop.

### Drill E — JUnit parallel làm lộ global field

Dùng PER_CLASS class có mutable order ID field và chạy methods concurrent. Sau khi tái hiện, chuyển state sang TestScope per invocation/parameter injection.

**Expected:** không shared mutable test data; business concurrency bên trong một test vẫn được giữ.

### Drill F — Missing shard

Cố ý hủy một matrix job trước report upload. Aggregator chỉ nhận ba trên bốn reports.

**Expected:** MISSING_SHARD, aggregate gate fail; không tính suite theo reports đã có.

### Drill G — Duplicate event

Gửi cùng event ID hai lần tới test-owned topic. Kiểm processed ledger và payment provider ledger.

**Expected:** transport delivery có thể hai lần nhưng business effect đúng một lần theo idempotency contract.

### Drill H — Async fixture chưa commit

Seed row trong test-managed transaction, publish event trước commit, xác minh consumer không đọc được. Sửa setup để commit fixture trước trigger.

**Expected:** worker chỉ được xử lý sau khi fixture visible từ transaction độc lập.

### Drill I — Resource contention

Tăng JUnit threads từ 2 lên 8; đo DB pool wait, Kafka assignment, container startup p95 và timeout rate. Giảm concurrency theo dependency capacity.

**Expected:** chọn mức song song theo dữ liệu, không theo con số cao nhất.

### Drill J — Failure path cleanup

Cho assertion fail giữa test, xác minh evidence được capture trước cleanup, workers stop, registry đóng và test kế tiếp không thấy dữ liệu cũ.

**Expected:** teardown hoạt động cả khi assertion ném exception.

## 28. Bài tập thực hành tổng hợp

Mỗi bài yêu cầu nộp **TestScope design, isolation boundary, synchronization, oracle, cleanup plan và expected CI evidence**.

### Bài 1 — Hai tests cùng tạo ORD-1001

Hai classes chạy đồng thời và cùng tạo order ID cố định.

**Yêu cầu:** thiết kế unique IDs/tenant scope.

**Gợi ý:** TestScope per invocation, ID factory, ownership metadata.

### Bài 2 — Redis cleanup phá test khác

Test A gọi FLUSHDB; test B đang assert cache projection.

**Yêu cầu:** sửa cleanup và chứng minh isolation.

**Gợi ý:** per-test prefix, SCAN/UNLINK owned keys, đợi worker settle.

### Bài 3 — Kafka event bị test khác consume

Hai tests dùng chung topic/group, một test nhận message sai.

**Yêu cầu:** thiết kế topic/group isolation và readiness.

**Gợi ý:** per-test hoặc per-shard topic, per-test group, listener assignment barrier.

### Bài 4 — Producer ACK nhưng consumer chưa ready

Producer send thành công nhưng consumer dùng auto.offset.reset=latest chưa assigned.

**Yêu cầu:** tạo deterministic synchronization.

**Gợi ý:** readiness signal của listener/group; không chỉ chờ port open.

### Bài 5 — @Transactional fixture không visible

Test seed order trong transaction rồi publish event trước commit.

**Yêu cầu:** sửa transaction boundary.

**Gợi ý:** commit fixture qua TransactionTemplate/API trước publish; assert bằng transaction mới.

### Bài 6 — Test worker ghi sau @AfterEach

Scheduled job chạy nền ghi DB sau cleanup.

**Yêu cầu:** thiết kế worker lifecycle và teardown.

**Gợi ý:** job ID, terminal state, bounded await, stop/revoke lease trước xóa rows.

### Bài 7 — Spring context stale datasource

Testcontainers per-class stop container nhưng Spring context được cache.

**Yêu cầu:** chọn lifecycle.

**Gợi ý:** suite singleton container hoặc context eviction; không mix per-class container với cross-class cached context.

### Bài 8 — PER_CLASS shared field

Test class dùng field currentOrderId trong methods concurrent.

**Yêu cầu:** thiết kế scope-safe state.

**Gợi ý:** PER_METHOD hoặc parameter/ExtensionContext store per invocation; không static mutable.

### Bài 9 — Oversell scenario

Stock có 5 units, hai requests cùng checkout 4 units.

**Yêu cầu:** giữ concurrency trong scenario nhưng cô lập test suite.

**Gợi ý:** cùng SKU trong một TestScope; TestScope khác cho scenario khác; assert reserved ≤ stock.

### Bài 10 — Optimistic locking

Hai transactions đọc cùng version rồi update.

**Yêu cầu:** tạo overlap và kiểm outcome.

**Gợi ý:** hai connections/transactions, barrier, assert một success và conflict/retry đúng contract.

### Bài 11 — Test outbox atomicity

Lỗi phát sinh sau khi order insert nhưng trước outbox insert.

**Yêu cầu:** chứng minh both-or-neither.

**Gợi ý:** transaction rollback, PostgreSQL read từ connection độc lập; phân biệt relay publish sau commit.

### Bài 12 — Duplicate Kafka delivery

Consumer nhận event cùng ID hai lần sau restart.

**Yêu cầu:** kiểm exactly-once business effect.

**Gợi ý:** processed-event ledger/provider ledger, không assert broker chỉ deliver một lần.

### Bài 13 — HTTP stub journal bị reset

Hai tests dùng chung MockWebServer/WireMock; một test reset requests.

**Yêu cầu:** cô lập scenario và request journal.

**Gợi ý:** per-test server hoặc correlation IDs/namespace; reset chỉ resource test sở hữu.

### Bài 14 — Fixed port collision

Nhiều tests cùng bind localhost:8089.

**Yêu cầu:** thiết kế dynamic port binding.

**Gợi ý:** port 0/server assigned port, inject dynamic Spring properties sau startup.

### Bài 15 — Shard bị thiếu report

CI plan có db/api/messaging/cache, artifact messaging không upload.

**Yêu cầu:** aggregate decision.

**Gợi ý:** expected shard manifest, candidate SHA, missing report = fail.

### Bài 16 — 64 test invocations cùng lúc

4 shards × 2 Maven forks × 8 JUnit threads.

**Yêu cầu:** đánh giá resource impact và điều chỉnh.

**Gợi ý:** tính tổng concurrency, DB connections, consumers, Docker RAM/CPU, đo p95.

### Bài 17 — Cleanup fail sau assertion fail

Test assertion fail; consumer không stop và Redis key còn tồn tại.

**Yêu cầu:** giữ primary failure, thu evidence, ghi suppressed cleanup failure.

**Gợi ý:** idempotent cleanup, bounded stop, first failure preserved, residual sweeper theo labels.

### Bài 18 — Cache version monotonic

DB version 4, Redis version 5 vì event replay hợp lệ; test chỉ assert bằng 4.

**Yêu cầu:** sửa oracle theo contract.

**Gợi ý:** version ≥ 4 và payload nhất quán, không yêu cầu equality nếu projection đã tiến lên.

### Bài 19 — RabbitMQ queue bị observer consume

Test dùng basicGet để kiểm message, consumer application không nhận được.

**Yêu cầu:** thiết kế observer không destructive.

**Gợi ý:** DB effect/ledger, management API metadata hoặc queue tap độc lập; không lấy message khỏi queue chính.

### Bài 20 — CI shards cùng schema

Hai jobs dùng chung PostgreSQL schema và cleanup truncate toàn bảng.

**Yêu cầu:** chọn schema-per-shard hoặc row-level ownership.

**Gợi ý:** unique schema/search_path hoặc test_run_id filters; pool connection phải reset schema state.

### Bài 21 — Test pass isolated, fail parallel

**Yêu cầu:** xây kế hoạch chẩn đoán.

**Gợi ý:** kiểm shared static fields, DB rows, cache keys, group/topic, late workers, context lifecycle, resource capacity.

### Bài 22 — Fixed sleep che race

Test gọi Thread.sleep(5000) rồi assert order CONFIRMED.

**Yêu cầu:** chuyển sang readiness/polling.

**Gợi ý:** consumer assignment barrier, Awaitility bounded, committed state oracle, timeout diagnostics.

### Bài 23 — Container reuse giữ state cũ

Local test pass vì Redis/Postgres có dữ liệu từ run trước; CI fresh container fail.

**Yêu cầu:** tạo deterministic fixture/reset.

**Gợi ý:** test-owned namespaces, fresh schema/migration baseline, không dựa mutable volume cache.

### Bài 24 — Test dùng chung tenant

Hai tests chạy cùng tenant và query findFirstByStatus(PENDING).

**Yêu cầu:** loại bỏ query mơ hồ.

**Gợi ý:** unique tenant/order IDs và repository query theo exact IDs.

### Bài 25 — Test scope ID hash collision

Harness dùng String.hashCode rút gọn namespace.

**Yêu cầu:** nâng tính duy nhất và replay.

**Gợi ý:** UUID/random token + recorded seed; validate length/chars của Redis/Kafka/DB identifiers.

### Bài 26 — Testcontainers readiness chỉ check isRunning

PostgreSQL container chạy nhưng migration chưa hoàn tất.

**Yêu cầu:** bổ sung readiness.

**Gợi ý:** JDBC health/readiness, migration completion, Spring context ready; không suy từ container state.

### Bài 27 — JUnit resource lock không khóa CI jobs

Hai CI shards cùng sửa broker config; @ResourceLock vẫn không ngăn nhau.

**Yêu cầu:** chọn isolation xuyên process.

**Gợi ý:** broker/topic/config per-shard hoặc distributed lock có owner/lease; annotation chỉ trong JUnit engine.

### Bài 28 — Eventual consistency assertion sai

Test kiểm Redis ngay sau HTTP 202.

**Yêu cầu:** xác định mốc causal và deadline.

**Gợi ý:** outbox commit → broker publish → consumer commit → projection version; poll bounded.

### Bài 29 — Worker vẫn xử lý khi test cancel

CI job canceled, background worker trên shared service tiếp tục chạy.

**Yêu cầu:** thiết kế run lease và sweeper.

**Gợi ý:** testRunId propagation, cancellation hook, lease expiry, resource labels, no cleanup khi owner còn active.

### Bài 30 — Chọn chiến lược isolation cho 4 resources

PostgreSQL shared, Redis shared, Kafka shared, HTTP stub per-class.

**Yêu cầu:** lập bảng ownership/lifecycle/cleanup.

**Gợi ý:** schema/tenant rows per shard/test; Redis prefix per invocation; topic/group per test/shard; stub scenario per test, dynamic port per class.

## 29. Checklist trước khi bật suite song song trong CI

### 29.1. Scope và IDs

- [ ] Mỗi test invocation có TestScope riêng.
- [ ] Có run ID, shard ID, logical test ID và invocation ID.
- [ ] Tenant/order/event/job IDs không hard-code dùng chung.
- [ ] Test seed và namespace được ghi trong failure evidence.
- [ ] Mutable state không nằm trong static/shared fields.
- [ ] Scope được truyền xuyên HTTP, DB, broker, cache và background job.
- [ ] Business concurrency actors chia sẻ resource đúng trong cùng scenario.
- [ ] Test suite khác nhau không vô tình chia sẻ business IDs.

### 29.2. PostgreSQL và transaction

- [ ] Chọn rõ database/schema/tenant/row isolation.
- [ ] Không cleanup toàn bảng khi DB dùng chung.
- [ ] Schema/search_path được bind/reset an toàn theo connection pool.
- [ ] Query assertions dùng exact tenant/order/test IDs.
- [ ] Fixture được commit trước async worker cần đọc.
- [ ] Hiểu test-managed rollback không dọn Kafka/Redis/HTTP side effects.
- [ ] Pessimistic/optimistic locking tests dùng separate transactions/connections.
- [ ] Migration fixtures có baseline/version rõ.
- [ ] Flush không bị nhầm với commit.
- [ ] Cleanup theo ownership và foreign-key order.

### 29.3. Redis, Kafka và RabbitMQ

- [ ] Redis keys có per-test/per-scope prefix.
- [ ] Không FLUSHALL/FLUSHDB trên shared instance.
- [ ] Cleanup SCAN/UNLINK chỉ keys owned, chờ workers settle.
- [ ] TTL tests có bounded wait và hiểu server/business clocks.
- [ ] Kafka topics/groups/partition offsets có namespace phù hợp.
- [ ] Consumer assignment/readiness trước khi publish khi cần.
- [ ] Producer ACK không bị nhầm với consumer business commit.
- [ ] Observer không consume partition/queue của application consumer.
- [ ] Duplicate delivery test kiểm business effect idempotency.
- [ ] Rabbit queues/exchanges/bindings có owner/lifecycle rõ.
- [ ] Poison/requeue tests dùng queue/consumer scope riêng.
- [ ] Topic/queue cleanup không xóa resource của test khác.

### 29.4. HTTP stubs, worker và fixtures

- [ ] Stub request journal/scenarios có correlation IDs.
- [ ] Không reset global stub state khi tests khác đang chạy.
- [ ] Server dùng dynamic ports khi parallel.
- [ ] Provider simulator lưu attempts riêng với successful business effects.
- [ ] External production endpoints/credentials không được gọi.
- [ ] Fixture factory theo TestScope, không shared mutable singleton.
- [ ] Named fixtures thể hiện business initial state.
- [ ] Async setup/trigger/observe transaction boundaries rõ.
- [ ] Background job có job ID và terminal state.
- [ ] Worker stop/await trước cleanup.
- [ ] Scheduler tests dùng Clock/hook thay fixed sleep.

### 29.5. JUnit, Spring và Testcontainers

- [ ] JUnit parallelism bật theo nấc, đã đo.
- [ ] PER_CLASS fields mutable được kiểm thread safety.
- [ ] ResourceLock không bị hiểu là lock cross-process.
- [ ] Surefire/Failsafe forks × JUnit threads × CI shards được tính tổng.
- [ ] Spring context cache/lifecycle tương thích container lifecycle.
- [ ] DirtiesContext chỉ dùng khi cần, không thay data cleanup.
- [ ] Singleton beans không chứa test-scoped mutable state.
- [ ] Testcontainers image versions/digests được pin.
- [ ] Readiness kiểm service/migration/listener, không chỉ isRunning.
- [ ] Container network/ports dynamic và per-run scope.
- [ ] Container reuse không giữ mutable data cũ giữa CI runs.
- [ ] Resource limits/cleanup/orphan sweeper có policy.

### 29.6. CI, evidence và reporting

- [ ] CI run/attempt/shard IDs được inject.
- [ ] Shard partition manifest có union bằng selected tests.
- [ ] Expected shard set độc lập với reports thực nhận.
- [ ] Candidate SHA giống nhau trên mọi shards.
- [ ] Artifact names riêng run/shard/lane/module.
- [ ] Missing shard/report/XML invalid/0 tests làm gate fail.
- [ ] JUnit XML và raw failure evidence được giữ.
- [ ] First failure không bị overwrite bởi rerun pass.
- [ ] Correlation IDs liên kết test với DB/Kafka/Redis/HTTP stub.
- [ ] Failure snapshot read-only, bounded, sanitized.
- [ ] Cleanup failure được ghi riêng và không che assertion failure.
- [ ] Aggregate report có attempt history và missing IDs.

### 29.7. Rollout và vận hành

- [ ] Chạy sequential baseline trước parallel.
- [ ] Bật parallel methods/classes trong một JVM trước.
- [ ] Mở rộng forks/shards sau khi namespace xuyên process sẵn sàng.
- [ ] Chạy failure drills và cố ý cancel/missing-shard scenarios.
- [ ] Stress test cùng full parallel suite, không chỉ isolated repeats.
- [ ] Đo p50/p95 duration, container startup, DB pool, memory và flake rate.
- [ ] Có rollback về bounded parallelism khi instability tăng.
- [ ] Không tăng timeout vô hạn để che race/readiness.
- [ ] Test isolation không làm mất business concurrency coverage.
- [ ] Không có residual DB rows, cache keys, topics, queues hoặc workers sau run.

## 30. Tổng kết

**Chạy suite song song an toàn bắt đầu từ quyền sở hữu resource, không bắt đầu từ việc tăng số threads.** Mỗi test cần một scope riêng cho dữ liệu và các tài nguyên mutable; database rows, tenant, Redis keys, Kafka topics/groups, RabbitMQ queues, HTTP stub journals và background jobs phải có namespace/lifecycle/cleanup tương ứng.

Trong cùng một test, vẫn phải giữ concurrency khi nghiệp vụ yêu cầu hai actors tranh cùng inventory, idempotency key hoặc database row. Isolation giữa các test không được làm mất race condition mà hệ thống cần xử lý. Fixture cần commit trước async worker, consumer readiness phải được xác nhận trước trigger, và test chỉ assert sau mốc business effect đã commit. Producer ACK, container running và HTTP 202 là các checkpoints khác nhau, không thay thế nhau.

Spring TestContext cache, Testcontainers lifecycle, JUnit thread pools, Maven/Gradle forks và CI shards phải được tính như một hệ thống. Namespace phải vượt qua process boundaries; cleanup phải chờ workers, chỉ xóa tài nguyên sở hữu và giữ first-failure evidence. Aggregate CI phải biết expected shards/test IDs để không biến missing reports thành pass.

Bật parallel execution từng nấc, đo resource capacity và flakiness, chạy cả isolated lẫn full parallel suite, rồi chỉ tăng concurrency khi evidence cho thấy suite vẫn deterministic. Mục tiêu không chỉ là giảm runtime từ 38 xuống 13 phút; mục tiêu là **mỗi test có thể chạy đồng thời, quan sát đúng business state của mình, không phá state của test khác và để lại đủ bằng chứng khi có lỗi**.
