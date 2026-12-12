# Tạo namespace riêng cho database, cache, broker và filesystem

## 1. Vấn đề: vì sao integration test chạy riêng thì xanh, chạy song song lại đỏ?

Giả sử hai bài kiểm thử cùng chạy trong một nền tảng học tập. Bài A gọi API ghi danh học viên, kiểm tra PostgreSQL có một bản ghi `enrollment`, Kafka có sự kiện `EnrollmentCreated`, Redis có projection và filesystem có file chứng chỉ. Bài B kiểm tra ghi danh vào khóa học đã đóng phải bị từ chối, không tạo bản ghi hay sự kiện.

Khi chạy độc lập, hai bài đều đúng. Khi JUnit, Gradle hoặc CI chạy song song, nhiều lỗi bắt đầu xuất hiện: test B nhận event của A vì dùng chung Kafka topic/group; test A không thấy cache vì B gọi `FLUSHDB`; bảng bị trống vì một test gọi `TRUNCATE`; hai job cùng ghi `build/output/report.csv`; hoặc Spring context cũ giữ DataSource đến một Testcontainers instance đã dừng.

Những triệu chứng này có thể giống race condition của sản phẩm, nhưng nhiều khi nguyên nhân nằm ở **fixture và tài nguyên dùng chung của bộ test**. Muốn xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài mà vẫn giữ CI ổn định, mỗi bài test cần có **namespace riêng và quyền sở hữu rõ ràng**.

Bài thuộc chương **Cô lập và thực thi song song** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn thiết kế kiểm thử tích hợp bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu. Ở đây, namespace không chỉ là đặt tên khác nhau: nó là một cách thiết kế **phạm vi đọc, ghi, quan sát và cleanup** sao cho test này không phá test khác.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt namespace của test với tenant nghiệp vụ, business key và correlation ID.
2. Chọn mức cô lập row, schema, database, container hoặc CI environment cho từng loại test.
3. Tạo tên tài nguyên duy nhất, hợp lệ cho PostgreSQL, Redis, Kafka, RabbitMQ và filesystem.
4. Cấp phát fixture có namespace và kiểm tra kết quả sau commit trong transaction riêng.
5. Cấu hình cache key prefix, Kafka topic/group, RabbitMQ queue/binding và đường dẫn output theo đúng test owner.
6. Tránh các hành động destructive trên resource dùng chung: `TRUNCATE`, `FLUSHDB`, purge queue, xóa topic hoặc cả thư mục gốc.
7. Phối hợp Spring TestContext, Testcontainers, JUnit parallel execution và background workers mà không rò trạng thái.
8. Xác minh một cách chủ động rằng **cleanup của test A không ảnh hưởng test B**.

## 2. Namespace là một hợp đồng sở hữu trạng thái

Trong bài test, *namespace* là tập quy ước giúp xác định những dữ liệu và resource nào thuộc một test owner. Một ví dụ:

```text
CI run:      ci-298
Test token:  f0b23acb...

PostgreSQL:  schema it_f0b23acb...
Redis:       it:f0b23acb...:course:c-17
Kafka:       topic it.enrollments.f0b23acb...
             group it.observer.f0b23acb...
RabbitMQ:    queue it.notifications.f0b23acb...
Filesystem:  <test-temp-root>/f0b23acb.../
Object store:integration/ci-298/f0b23acb.../
```

Mỗi tài nguyên có cùng *token* nhưng dùng quy tắc đặt tên riêng. Không phải hệ thống nào cũng chấp nhận mọi ký tự hoặc độ dài.

Một namespace hữu ích cần trả lời:

- **Ai tạo?** Test method, test class, Spring context, CI worker hay suite?
- **Ai được sửa?** Một test hay một tập tests được điều phối?
- **Ai được quan sát?** Observer phải nhìn đúng resource nào?
- **Ai được cleanup?** Chỉ owner, sau khi mọi job/consumer đã ngừng dùng resource.
- **Sống bao lâu?** Đến hết operation, method, class, context, CI job hay container?
- **Khi crash thì sao?** Có TTL, ephemeral environment hoặc cơ chế dọn theo run ID?

**Lưu ý:** prefix/schema/topic riêng chủ yếu là *cô lập logic để kiểm thử*, không phải security boundary. PostgreSQL schema cần role/ACL thích hợp để cách ly quyền; Redis prefix không ngăn một client có quyền toàn database đọc keys khác; Kafka topic cần ACL nếu dùng để bảo vệ dữ liệu. Namespace không thay thế xác thực, ủy quyền và phân quyền tenant của sản phẩm.

## 3. Namespace khác tenant và business operation ID

Ba lớp định danh thường bị lẫn:

| Định danh | Chức năng | Ví dụ |
| --- | --- | --- |
| **Test namespace** | Cô lập trạng thái giữa các bài test | `it_8e9f...` |
| **Tenant ID** | Phân vùng dữ liệu và bảo mật nghiệp vụ | `tenant-school-42` |
| **Operation/event ID** | Nhận diện một hành động logic qua retry và message | `enroll-op-123` |

Một test có thể kiểm tra **hai tenants A và B trong cùng một namespace** để phát hiện rò dữ liệu cross-tenant. Một test khác có thể tạo **hai requests có cùng business key** trong một namespace để kiểm tra idempotency hoặc race condition. Ngược lại, hai tests khác nhau tuyệt đối không nên vô tình dùng chung fixture/operation ID.

Không lấy `X-Test-Run` hay tên namespace do client gửi để cấp quyền truy cập tenant. Quyền phải xuất phát từ principal và authorization rules thật. Correlation ID chỉ phục vụ quan sát.

## 4. Chọn độ hạt namespace theo phạm vi mutation

| Cấp | Đơn vị sở hữu | Dùng khi | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Operation** | Một request, job hoặc event | Assert retry/idempotency, query theo ID | App context và broker vẫn chung |
| **Test method** | Một `@Test` | Fixture/Redis key/file per-method | Singleton Spring có thể dùng chung |
| **Test class/context** | Một nhóm methods | DataSource/schema/topic/cache manager cấu hình lúc startup | Methods cùng class phải không reset chéo |
| **CI worker/JVM** | Một Gradle test worker | Tách resources giữa processes | Methods trong JVM vẫn cần ID riêng |
| **CI job/run** | Một job/shard | Shared broker/DB trên CI | Nhiều classes vẫn tranh nhau nếu không tách tiếp |
| **Container** | Một DB/broker/Redis instance riêng | Test mutation cấu hình toàn service, network chaos, restart | Tốn CPU, bộ nhớ và startup |

**Nguyên tắc:** chọn cấp rẻ nhất đủ cô lập operation test thực sự sẽ thực hiện. Hai bài CRUD tạo row IDs khác nhau có thể dùng chung PostgreSQLContainer. Nhưng test restart broker, reset toàn Redis hoặc chạy destructive migration không nên ảnh hưởng container của bài test khác.

### Ba trục phải khớp nhau

1. **Dữ liệu**: row, key, topic, queue, file path thuộc owner nào?
2. **Cấu hình**: DataSource, CacheManager, listener và storage root dùng namespace nào?
3. **Vòng đời**: bean, container và background worker còn sống bao lâu?

Nếu chỉ đổi ID trong fixture nhưng bean Spring vẫn ghi vào cùng file path hoặc cùng Kafka topic, bài test chưa được cô lập đầy đủ.

## 5. Tạo bộ sinh namespace an toàn bằng Java

Có thể chuẩn hóa cách đặt tên với UUID được kiểm tra format. Ví dụ Java 17+:

```java
import java.util.UUID;

public record TestNamespace(String token) {

    public TestNamespace {
        if (token == null || !token.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid token");
        }
    }

    public static TestNamespace create() {
        return new TestNamespace(
            UUID.randomUUID().toString().replace("-", ""));
    }

    public String pgSchema() {
        return "it_" + token;
    }

    public String redisPrefix() {
        return "it:" + token + ":";
    }

    public String kafkaTopic(String purpose) {
        return "it." + validPurpose(purpose) + "." + token;
    }

    public String kafkaGroup(String purpose) {
        return "it.group." + validPurpose(purpose) + "." + token;
    }

    public String rabbitQueue(String purpose) {
        return "it." + validPurpose(purpose) + "." + token;
    }

    public String fileSegment() {
        return token;
    }

    private static String validPurpose(String purpose) {
        if (purpose == null ||
                !purpose.matches("[a-z0-9-]{1,24}")) {
            throw new IllegalArgumentException("Invalid purpose");
        }
        return purpose;
    }
}
```

PostgreSQL schema name `it_` + 32 ký tự hex dài 35 bytes ASCII, dưới giới hạn identifier 63 bytes mặc định. Tên topic/group và queue sử dụng purpose ngắn, đã validate. UUID được sinh theo mỗi **owner** giúp tránh trùng giữa nhiều JVM/CI shards trong thực tế; không dùng một chuỗi ngắn hardcode như `test1` cho mọi lần chạy.

### Quy tắc về token

- Một test class/context có thể giữ token cố định cho toàn lifetime.
- Mỗi test method có operation ID riêng trong namespace context đó.
- Retry của **cùng operation** giữ nguyên operation ID/idempotency key; không tạo namespace mới mỗi attempt.
- Nếu resource name có giới hạn độ dài, sử dụng token/hash có đủ entropy và chú ý giới hạn bytes.
- CI run/shard ID rất hữu ích cho chẩn đoán nhưng không đủ để chống trùng nếu hai retry jobs dùng lại ID; thêm UUID.
- Không ghép tên, email, mã tài khoản hoặc dữ liệu nhạy cảm vào resource names/logs.

## 6. Bản đồ namespace theo từng boundary

```mermaid
flowchart LR
    T["JUnit test namespace"] --> API["Enrollment API"]
    API --> DB[("PostgreSQL schema/rows")]
    API --> CACHE[("Redis key prefix")]
    API --> OUT["Outbox publisher"]
    OUT --> K["Kafka topic/group"]
    OUT --> R["RabbitMQ exchange/queue"]
    API --> FS["Export root / object prefix"]
    DB --> A["DB assertions by operation ID"]
    CACHE --> B["Cache oracle by key"]
    K --> C["Observer by topic/event ID"]
    R --> D["Observer by queue/event ID"]
    FS --> E["File oracle by path"]
```

Không phải mọi ứng dụng đều dùng đồng thời Kafka và RabbitMQ; sơ đồ cho thấy cách áp dụng nguyên tắc tương tự cho từng loại messaging. Nếu một bài test có nhiều dependency, mỗi boundary cần có tên tài nguyên, nguồn cấu hình, điều kiện ready và cách cleanup tương ứng.

## 7. PostgreSQL: ba mô hình cô lập

### Mô hình A — Row-level isolation

Mỗi test tạo tenant/student/course/operation ID mới và mọi query/cleanup có filter. Ví dụ:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenantId
  AND student_id = :studentId
  AND course_id = :courseId;

SELECT COUNT(*)
FROM outbox_events
WHERE operation_id = :operationId
  AND event_type = 'EnrollmentCreated';
```

**Ưu điểm:** chạy rất nhanh khi PostgreSQL container được chia sẻ; phù hợp phần lớn API/service integration tests. **Giới hạn:** schema, migrations, sequences, locks, global seed rows và connection pool vẫn dùng chung.

### Mô hình B — Schema-per-class/context

Các tests dùng chung một PostgreSQL server nhưng mỗi Spring context có `it_<token>` schema riêng:

```text
PostgreSQLContainer
  database integration
    schema it_aaa... / enrollments, outbox_events
    schema it_bbb... / enrollments, outbox_events
```

**Ưu điểm:** bảng/sequence/view tách mạnh hơn. **Giới hạn:** server config, roles, extensions, CPU/connection pool vẫn chung. Flyway/Liquibase cần chạy đúng schema, và JDBC clients phải dùng đúng `currentSchema`/`search_path`.

### Mô hình C — Database/container riêng

Dùng khi test cần `DROP DATABASE`, restart PostgreSQL, thử migration phá cấu trúc, thay role/permission hoặc network fault cấp DB. Chi phí cao hơn nhưng blast radius hẹp nhất.

| Mục tiêu test | Mức cô lập phù hợp |
| --- | --- |
| Tạo/sửa enrollment qua HTTP | Row IDs riêng |
| Integration với nhiều bảng có seed riêng | Row-level hoặc schema |
| So sánh migration/schema version | Schema/container riêng |
| Test PostgreSQL outage/restart | Container riêng |
| Thử access control giữa schemas | Role/ACL thật, thường schema/DB riêng |
| Chạy test ở nhiều CI jobs dùng chung server | Namespace token khác theo job/test |

## 8. PostgreSQL: cấu hình schema đúng trên Spring DataSource

Đối với schema-per-context, cần **tạo schema trước khi migration/bean khởi động** và gắn schema vào đúng DataSource. Ví dụ khung JUnit/Spring TestContext + Testcontainers:

```java
import java.sql.DriverManager;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class SchemaIsolatedIT {

    static final TestNamespace NS = TestNamespace.create();

    static final PostgreSQLContainer<?> PG =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration");

    static {
        PG.start();

        try (var conn = DriverManager.getConnection(
                    PG.getJdbcUrl(), PG.getUsername(), PG.getPassword());
             var stmt = conn.createStatement()) {

            // Tên được tạo và validate nội bộ, không nhận input bên ngoài.
            stmt.execute("CREATE SCHEMA " + NS.pgSchema());

        } catch (Exception ex) {
            PG.stop();
            throw new ExceptionInInitializerError(ex);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", () -> {
            String url = PG.getJdbcUrl();
            return url + (url.contains("?") ? "&" : "?")
                    + "currentSchema=" + NS.pgSchema();
        });
        r.add("spring.datasource.username", PG::getUsername);
        r.add("spring.datasource.password", PG::getPassword);

        // Chỉ khi dự án dùng Flyway.
        r.add("spring.flyway.schemas", NS::pgSchema);
        r.add("spring.flyway.default-schema", NS::pgSchema);
    }

    @AfterAll
    static void stopOwnedPg() {
        PG.stop();
    }
}
```

**Lưu ý áp dụng:**

- Đây là cấu trúc minh họa. Dự án phải có migrations/schemas thật, các dependencies tương thích và cấu hình security/fixtures phù hợp.
- Mỗi class trong ví dụ có container riêng. Nếu cần chia sẻ container theo suite, tạo owner cấp suite và không stop trong một class.
- `@DirtiesContext` hạn chế Spring context bị cache sang class khác với client trỏ container đã dừng. Tuy nhiên phải dừng các background tasks trước khi container stop.
- `currentSchema` trong JDBC URL áp dụng khi connections được tạo. Không thay `SET search_path` trên một connection từ pool rồi trả connection đó vào pool nếu không đảm bảo reset.
- Với identifier SQL, không nối chuỗi từ dữ liệu người dùng; ở đây `pgSchema()` chỉ tạo từ token hex đã validate.
- Test cần chứng minh DataSource dùng đúng schema, không chỉ thấy property đã được đăng ký.

Ví dụ query kiểm tra:

```sql
SELECT current_schema();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'enrollments'
  AND table_schema = :expected_schema;
```

Nếu SQL của application viết cứng `public.enrollments`, một schema test mới không cô lập dữ liệu dù URL có `currentSchema`.

## 9. Database transaction, fixture đã commit và teardown

Một vấn đề thường bị nhầm thành lỗi isolation là fixture **chưa commit**. Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP server xử lý request trên thread/transaction khác. `@Transactional` ở test method không làm server thấy dữ liệu chưa commit của thread test; rollback cuối test cũng không hoàn tác bản ghi do server hoặc consumer đã commit.

Quy trình integration test với DB thật:

1. Cấp tenant, student, course, request IDs riêng.
2. Tạo fixture bằng transaction đã commit.
3. Gọi API thật hoặc publish event thật.
4. Chờ terminal state của job/outbox/consumer nếu bất đồng bộ.
5. Query DB bằng transaction/connection độc lập và filter theo ID.
6. Dừng các tasks liên quan rồi cleanup đúng fixture IDs và khóa ngoại.
7. Chỉ sau đó đóng schema/container thuộc owner.

**Tránh** `TRUNCATE enrollments CASCADE` hoặc `repository.deleteAll()` trên một schema/DB dùng chung. Test khác có thể đang xử lý row của nó. Nếu migration, extension hay DDL cần thay đổi cấu trúc toàn DB, nâng cấp mức isolation lên schema/container riêng.

### Thêm cả namespace cho outbox/projection

Không chỉ `enrollments` mà `outbox_events`, bảng deduplication, notification projection, audit rows cũng phải có business ID/namespace đủ để phân biệt. Outbox publisher có thể đổi/xóa row sau publish; negative assertion “outbox count=0” cần audit/broker boundary nếu schema không giữ lịch sử.

## 10. Redis: key prefix theo namespace

Redis key cần mang cả chiều nghiệp vụ lẫn chiều test. Ví dụ:

```text
it:<testToken>:tenant:<tenantId>:course:<courseId>
it:<testToken>:tenant:<tenantId>:student:<studentId>
it:<testToken>:job:<jobId>
it:<testToken>:lock:<operationId>
```

Ví dụ với Spring Data Redis:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.junit.jupiter.api.Assertions.*;

void checkOwnedCache(
        StringRedisTemplate redis, TestNamespace namespace) {

    String key = namespace.redisPrefix() + "course:c-42";

    redis.opsForValue().set(key, "OPEN", Duration.ofMinutes(5));

    assertEquals("OPEN", redis.opsForValue().get(key));

    redis.delete(key);
    assertNull(redis.opsForValue().get(key));
}
```

Đoạn này minh họa quản lý key. Trong **integration test của service** cần gọi service thật và xác nhận nó thực sự sử dụng prefix này, không chỉ test trực tiếp RedisTemplate.

### Các sai lầm

- Test thêm prefix khi tự query Redis nhưng application `@Cacheable` dùng CacheManager ghi key `courseDetails::42`, nên hai tests vẫn đụng nhau.
- Test B gọi `FLUSHDB`/`FLUSHALL` để cleanup, xóa keys của A.
- Một số tests dùng cùng `RedisCacheManager` với `@CacheEvict(allEntries=true)`, xóa cả cache region.
- Client pool dùng DB index sai; Redis Cluster có hạn chế đối với `SELECT` logical database.
- TTL quá ngắn làm key hết hạn tự nhiên trước assertion, bị hiểu là test khác xóa.

### Cleanup Redis

Ưu tiên lưu chính xác danh sách keys mà test đã tạo, rồi gọi `DEL` chỉ những keys đó. Nếu dùng prefix + `SCAN`, đảm bảo prefix chỉ thuộc một owner, dừng writer trước khi scan, và nhớ `SCAN` không là snapshot nhất quán khi có concurrent writes. TTL là **cơ chế dọn dự phòng sau CI crash**, không thay cleanup khi cần tính xác định.

Redis Cluster có hash slots: multi-key operations cần các keys cùng slot. Nếu dùng hash tag `{...}`, chọn tag theo namespace/nhóm dữ liệu liên quan; không đặt một tag global dùng chung toàn bộ test suite.

## 11. Spring Cache cần namespace trong cấu hình CacheManager

`@Cacheable`, `@CachePut` và `@CacheEvict` có thể tạo key thông qua `CacheManager`/KeyGenerator riêng. Để cô lập đúng:

- Cấu hình cache name/prefix trong `RedisCacheConfiguration` hoặc KeyGenerator đã được dùng bởi application.
- Bảo đảm prefix ổn định theo lifetime Spring context.
- Nếu ứng dụng giữ local Caffeine cache, context/singleton cache đó cũng cần vòng đời phù hợp.
- Nếu một test xóa toàn region, cấp region riêng hoặc cấm chạy song song với tests cùng region.
- Kiểm tra cache key đã bao gồm tenant/user dimensions nếu dữ liệu tùy quyền.

Namespace của test không sửa được bug business cache key thiếu tenant. Cần test cross-tenant riêng để bảo đảm cached response không rò giữa users.

## 12. Kafka: tách topic, consumer group và event identity

Kafka có nhiều lớp trạng thái. Cần hiểu đúng sự khác biệt:

| Thành phần | Bản chất | Dùng để cô lập |
| --- | --- | --- |
| Topic | Append-only record log theo partitions | Tách records theo test/suite |
| Consumer group | Offset và phân phối partition giữa consumers | Tách observer/listener state |
| Event ID | Logical business event trong payload/header | Phân biệt effect/retry |
| Transactional ID | Identity cho transactional producer | Tránh fencing giữa producer instances |
| Retry/DLT topic | Luồng retry/failure | Cần namespace cùng topic chính |

**Group ID riêng không đồng nghĩa dữ liệu riêng.** Hai consumer groups khác nhau đọc cùng topic đều có thể thấy records của nhau. **Group ID chung** khiến consumers chia partitions, nên một test có thể không nhận message mà nó mong chờ.

Chiến lược:

- **Topic-per-class:** dễ quan sát đúng records, phù hợp bài test consumer, negative assertions và rollback/publish.
- **Topic-per-CI-job:** giảm số topic nhưng các methods vẫn cần event IDs riêng.
- **Topic chung + event ID + observer độc lập:** rẻ nhưng cần biết partitions/offsets và không reset topic giữa tests.
- **Container riêng:** khi test thay broker config, stop broker hoặc làm network chaos.

### Topic creation theo namespace

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;

void createTopic(String bootstrapServers, TestNamespace ns)
        throws Exception {

    String topicName = ns.kafkaTopic("enrollment");

    try (Admin admin = Admin.create(Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers))) {

        admin.createTopics(List.of(
            new NewTopic(topicName, 1, (short) 1)))
            .all()
            .get(10, TimeUnit.SECONDS);
    }
}
```

Sau khi tạo topic, ứng dụng/observer phải chờ metadata, leader và listener assignment phù hợp. Spring `@KafkaListener` thường nhận topic qua cấu hình khi context khởi động; đổi tên topic ở một biến test sau startup không tự đăng ký listener sang topic mới.

Khi dùng Spring Kafka retry topics/DLT, hãy kiểm tra tất cả topic sinh kèm theo cũng nằm trong namespace, tránh event lỗi của test A bị chuyển vào DLT chung của test B.

## 13. Kafka: observer readiness và negative assertions

Một `consumer.poll(Duration.ofMillis(100))` trả empty không chứng minh chưa publish:

- Consumer có thể chưa assigned partition.
- Consumer start offset nằm sau record đã gửi.
- Consumer của test khác trong cùng group đã nhận record.
- Consumer đang đọc sai topic.
- Producer/worker có thể publish sau thời điểm poll.
- Record nằm ở partition mà observer chưa quan sát.

Luồng đáng tin:

```mermaid
sequenceDiagram
    participant T as JUnit
    participant K as Kafka topic thuộc namespace
    participant O as Test observer group
    participant APP as Application
    participant DB as PostgreSQL/outbox

    T->>K: Create topic
    T->>O: Subscribe and await assignment
    O-->>T: Ready at known offset
    T->>APP: Trigger operationId
    APP->>DB: Commit enrollment/outbox
    APP->>K: Publish eventId
    K-->>O: Record observed
    T->>O: Await expected event or boundary
    T->>DB: Check durable final state
    T->>K: Cleanup after publisher/consumers stop
```

Nếu kiểm tra “không phát event”, phải có **mốc hoàn tất** của request, outbox publisher/retry và coverage của observer. Marker cùng partition có thể xác nhận observer đã đọc qua records được append trước marker **ở partition đó**, nhưng không bảo đảm partition khác hoặc một producer phát event muộn hơn.

Kafka at-least-once có thể giao lại message; test business idempotency phải assert **một logical effect**, không mặc định một physical delivery.

## 14. RabbitMQ: vhost, exchange, queue và routing key

RabbitMQ khác Kafka ở semantics routing/ack. Mỗi test owner có thể dùng:

```text
vhost     /it-ci-298         (nếu có quyền tạo vhost)
exchange  it.enrollment.<token>
queue     it.enrollment.<token>
routing   it.enrollment.<token>
dlq       it.enrollment.<token>.dlq
```

Các cấp:

- **Vhost:** phân vùng logical metadata/ACL; tạo vhost thường cần admin permissions.
- **Exchange:** nơi publisher gửi message.
- **Binding/routing key:** đường message đi đến queue.
- **Queue:** nơi consumer lấy message; hai consumers chung queue là competing consumers.
- **DLX/DLQ:** đường dead-letter, cũng cần namespace nếu test thao tác failure/retry.

Nếu hai tests bind **hai queue khác nhau** vào cùng exchange bằng routing phù hợp, mỗi queue có thể nhận bản sao của cùng message. Nếu chúng dùng **cùng queue**, mỗi message thường được một trong các competing consumers nhận, không gửi bản sao cho mọi consumer.

### Cách kiểm tra routing thật

1. Declare exchange/queue/binding thuộc namespace.
2. Cấu hình application publisher/listener dùng đúng names.
3. Đợi consumer thực sự ready.
4. Gửi positive control có event ID.
5. Quan sát message và side effect.
6. Với negative case, không lấy queue depth bằng 0 làm bằng chứng duy nhất vì message có thể đã ack, expire hoặc route sai.
7. Dừng consumers trước khi xóa queue/binding/exchange do test sở hữu.

Không gọi `purgeQueue` hoặc `deleteExchange` trên shared resource trong `@AfterEach`.

## 15. Filesystem: dùng @TempDir thay vì output path cố định

JUnit Jupiter `@TempDir` tạo root riêng cho test hoặc lifecycle theo cách inject. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportNamespaceTest {

    @Test
    void storesReportUnderOwnedRoot(@TempDir Path tempRoot)
            throws Exception {

        TestNamespace ns = TestNamespace.create();
        Path ownedRoot = Files.createDirectory(
            tempRoot.resolve(ns.fileSegment()));

        Path report = ownedRoot.resolve("report.csv");

        Files.writeString(report, "student,course\ns1,c1\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW);

        assertTrue(Files.exists(report));
        assertEquals(2, Files.readAllLines(report).size());
        assertTrue(report.toAbsolutePath().normalize()
            .startsWith(ownedRoot.toAbsolutePath().normalize()));
    }
}
```

Đây là một test của filesystem fixture, chưa phải integration test của `ExportService`. Để kiểm tra service thật, phải cấu hình storage bean/adapter của ứng dụng dùng `ownedRoot` rồi gọi API/job export.

### Chú ý lifetime

- Nếu `ExportStorage` là singleton đọc `app.export.root` lúc Spring context tạo, cấp root per-context/class, không đổi global property giữa các methods.
- Nếu worker export bất đồng bộ, chờ Future/job status và đóng stream trước khi JUnit dọn `@TempDir`.
- Trên Windows, file handle chưa đóng có thể làm cleanup thất bại.
- `Files.createTempDirectory`/`CREATE_NEW` an toàn hơn logic check `exists` rồi tạo file, vốn có race.
- Với nhiều JVMs dùng shared workspace, tên file `build/export.pdf` vẫn trùng. Dùng temp root riêng theo worker/test token.

### Chống path traversal

```java
Path resolveWithin(Path root, String suppliedName) {
    Path base = root.toAbsolutePath().normalize();
    Path path = base.resolve(suppliedName).normalize();
    if (!path.startsWith(base)) {
        throw new IllegalArgumentException("Path escapes test root");
    }
    return path;
}
```

`normalize()+startsWith()` bảo vệ traversal dạng `..` theo cấu trúc, **không đủ** chống symlink hay TOCTOU nếu kẻ khác có thể tạo symlink trong root. Với input không tin cậy cần thêm kiểm soát symlink/quyền filesystem hoặc secure directory operations phù hợp.

**Không xóa cả thư mục cha** như `build/`, `temp/` hay root được CI chia sẻ. Chỉ cleanup root được test owner cấp.

## 16. Object storage: prefix-per-test hoặc bucket-per-test

Với MinIO/S3-compatible storage, có thể chọn:

```text
bucket: integration-test
prefix: ci/<run-id>/it/<token>/
    exports/<job-id>.csv
    certificates/<certificate-id>.pdf
```

- **Prefix-per-test:** nhẹ và đủ cho put/get/list/delete theo key, nếu adapter tôn trọng prefix.
- **Bucket-per-test:** phù hợp kiểm tra bucket ACL/lifecycle/policy nhưng nhiều overhead và quota.
- **Container-per-test:** cần khi thử outage hoặc config destructive toàn storage.

Kiểm tra object key chính xác, MIME/metadata/checksum nếu contract cần, và trạng thái sau worker commit. Với upload bị từ chối, assert **không có object trong prefix đúng** sau completion, không chỉ assert API trả 4xx.

Không gọi “empty bucket” trên bucket dùng chung. Multipart upload chưa hoàn tất có thể cần cleanup riêng; lifecycle và eventual behavior tùy storage backend. Đồng hồ của storage quyết định object TTL/presigned expiry, không chạy theo fake `Clock` của Spring.

## 17. HTTP stubs cũng phải có namespace/owner

Dù user yêu cầu database, cache, broker và filesystem, test vẫn có thể flaky vì HTTP mock:

```java
@BeforeEach
void reset() {
    sharedWireMock.resetAll();
}
```

Nếu test A đang gọi stub thì test B resetAll, A nhận 404 không rõ lý do. Các phương án:

- WireMockServer-per-class với `dynamicPort()`, cấu hình client qua `@DynamicPropertySource`.
- Nếu phải dùng chung server, match URL/header/body theo operation ID hoặc namespace và **không resetAll** khi test khác đang dùng.
- Với Toxiproxy, tạo proxy/toxic riêng cho client hoặc class; latency/cắt mạng trên proxy chung ảnh hưởng toàn bộ connections đi qua.
- Positive control cần đi qua cùng gateway thật của application, không chỉ test client gọi thẳng WireMock.

Một phép verify 0 HTTP request không đủ nếu application đang trỏ tới endpoint khác. Namespace phải được kiểm chứng trên **đường kết nối thực tế**.

## 18. Spring TestContext cache và cấu hình động

Spring TestContext có thể cache `ApplicationContext` giữa test classes có cấu hình tương tự. Context thường giữ:

- `DataSource`/Hikari pool và JDBC URL/schema.
- `RedisCacheManager`/RedisConnectionFactory và key prefix.
- Kafka factories/listeners, topic và consumer group.
- Rabbit listeners, exchange/queue bindings.
- Storage root singleton, executor và background tasks.

`@DynamicPropertySource` đăng ký giá trị khi tạo context, **không phải** cách đổi tên topic, root path hoặc connection của một bean đã tồn tại sau startup. Nếu test class A khởi tạo context đến container A, rồi container A stop, một class B reuse context với client trỏ stale endpoint có thể thất bại.

### Thiết kế phù hợp

1. **Namespace-per-context:** topic, Redis prefix, DB schema, export root cố định trong suốt lifetime context; các methods dùng business IDs riêng.
2. **Container-per-context:** container cùng sống với context; khi resource dừng, không cache lại context (`@DirtiesContext` khi cần).
3. **Container-per-suite:** giữ container sống đủ lâu cho mọi contexts dùng nó; mỗi context/test có namespace riêng.
4. **Operation-level namespace:** chỉ phù hợp nếu application được thiết kế để lấy ID từ request/job một cách thread-safe, không cần thay global DataSource hoặc listener config.

Không ghi đè một static field `currentTestNamespace` trong khi các Spring tests song song dùng cùng context.

## 19. Testcontainers: dùng chung container nhưng cô lập trạng thái

Testcontainers cung cấp PostgreSQL, Kafka, Redis, RabbitMQ và nhiều service thật. Chia sẻ container có lợi nhưng không thay thế namespace.

| Hạ tầng | Có thể dùng chung khi | Nên có container riêng khi |
| --- | --- | --- |
| PostgreSQL | Schema/rows tách, migration an toàn, không restart | DDL phá cấu trúc, DB outage |
| Redis | Prefix/TTL riêng, không FLUSHALL | Thử global eviction, restart/config |
| Kafka | Topics/groups/event IDs riêng, không đổi broker config | Broker down/rebalance destructive |
| RabbitMQ | Queues/vhosts/bindings riêng, không purge resource chung | Broker outage/global policies |
| MinIO | Bucket/prefix/ACL đúng scope | Thử outage hoặc bucket policy phá cấu hình |

Khi static `@Container` được extension dừng sau một class nhưng Spring context vẫn cache producer/connection factory, class sau có thể nhận `Connection refused`. Chọn container lifetime theo suite/context hoặc dùng `@DirtiesContext` để context không bị reuse sai.

Container reuse giữa CI runs có thể giữ dữ liệu cũ. Cần cleanup theo token, TTL hoặc ephemeral environment; không mặc định database/topic trống chỉ vì test mới bắt đầu.

## 20. JUnit parallel execution và giới hạn của ResourceLock

JUnit Jupiter có thể được cấu hình:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

`@Execution(SAME_THREAD)`/`@Execution(CONCURRENT)` điều khiển scheduling trong phạm vi JUnit. `@ResourceLock` có thể phối hợp các tests cùng dùng một resource trong launcher:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "legacy-global-redis-admin",
    mode = ResourceAccessMode.READ_WRITE)
class LegacyRedisAdminIT {
    // Chưa thể chia namespace; phối hợp trong JUnit process.
}
```

**Quan trọng:** `@ResourceLock` không phải distributed lock giữa hai Gradle fork JVMs, hai CI shards hoặc service process khác. Nếu nhiều JVMs truy cập cùng Redis/DB/file root, phải dùng namespace khác nhau, khóa liên tiến trình thực sự khi cần hoặc tách jobs.

Tắt toàn bộ parallelism giúp chẩn đoán nhưng không nên dùng thay việc sửa shared fixture. Sản phẩm thực tế vẫn chạy concurrent requests; bộ test cần chứng minh invariant ở điều kiện đó.

## 21. CI worker, shard, process và collision giữa các lần chạy

Giả sử pipeline có hai Gradle workers chạy cùng một class:

```text
ci-run-298
  worker-A / JVM-A -> EnrollmentIT
  worker-B / JVM-B -> EnrollmentIT
```

Nếu token chỉ là tên class hoặc timestamp theo giây, chúng có thể tạo cùng schema/topic/file path. UUID sinh cho từng owner tránh điều này thực tế. Có thể giữ thêm CI_RUN_ID, shard và JVM ID trong log, nhưng không nên xem chúng là nguồn uniqueness duy nhất.

Không sử dụng PID như ID duy nhất lâu dài; PID có thể tái dùng. Không dùng account name hoặc nội dung mật khẩu để tạo tên resource. Đảm bảo database schema <= 63 bytes và các resource name khác đúng giới hạn của provider.

## 22. Dọn tài nguyên chỉ sau khi các công việc liên quan hoàn tất

Một request API trả `202 Accepted` không chứng minh worker đã xử lý xong. Một Kafka producer ack không chứng minh consumer đã commit DB; một Redis key bị xóa có thể được worker retry tạo lại.

Lifecycle đúng:

```mermaid
flowchart TD
    N["Cấp namespace token"] --> S["Provision schema/topic/queue/root"]
    S --> R["Đợi DB, listeners và observers ready"]
    R --> F["Tạo fixture và COMMIT"]
    F --> A["Gọi API / phát event"]
    A --> W["Chờ job terminal / watermark"]
    W --> V["Assert DB + cache + broker + file"]
    V --> Q["Dừng owned worker/consumer"]
    Q --> C["Cleanup đúng namespace"]
    C --> E["Ghi nhận kết quả và cleanup"]
```

Đối với negative assertions “không tạo message”, cần completion evidence của producer/outbox và observer đã ready, không phải một Kafka poll rỗng ngay sau request. Khi test có retry sau vài giây, cleanup trước retry sẽ tạo dữ liệu mồ côi.

### Cleanup theo owner

| Resource | An toàn | Không an toàn khi shared |
| --- | --- | --- |
| PostgreSQL | DELETE rows theo tenant/operation ID | `TRUNCATE CASCADE` toàn schema chung |
| Schema | DROP chỉ schema thuộc owner, sau khi clients dừng | DROP `public` hoặc schema test khác |
| Redis | DEL keys đã ghi nhận, prefix scan sau quiescence | `FLUSHDB`/`FLUSHALL` |
| Kafka | Stop owned consumer rồi xóa owned topic/group | Delete topic/group chung |
| RabbitMQ | Delete owned queue/binding/exchange | Purge/delete queue của test khác |
| File | Xóa owned `@TempDir` root sau đóng stream | Xóa thư mục cha dùng chung |
| Object store | Xóa owned prefix/bucket | Empty shared bucket |
| WireMock | Stop owned server hoặc remove owned stubs | Reset toàn server đang shared |

Một cleanup thất bại nên được ghi lại mà không che assertion gốc. `finally`/`@AfterEach` không chạy nếu CI process bị kill cứng, do đó cần thêm TTL/ephemeral infrastructure hoặc janitor theo danh sách resources đã được owner đăng ký.

## 23. Test chủ động xác nhận cleanup của A không phá B

Đây là phép thử cô lập mạnh hơn việc chỉ đếm dữ liệu trước cleanup:

1. Tạo hai namespaces A và B.
2. Cấp PostgreSQL rows, Redis keys, broker routing/topic và file roots ở cả A/B.
3. Thực hiện positive operations và xác nhận observers đúng.
4. Chờ các tasks của A kết thúc.
5. Cleanup **chỉ A**.
6. Query/đọc các resources của B; chúng phải còn nguyên.
7. Gửi thêm một request/event hợp lệ vào B **sau khi A cleanup**; B phải tiếp tục hoạt động.
8. Cuối cùng cleanup B.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Namespace A
    participant B as Namespace B

    T->>A: Create fixtures
    T->>B: Create fixtures
    T->>A: Exercise + verify A
    T->>B: Exercise + verify B
    T->>A: Cleanup A
    T->>B: Verify B still intact
    T->>B: Send another operation
    B-->>T: Success
    T->>B: Cleanup B
```

Nếu Redis của B mất dữ liệu, tìm `FLUSHDB`/all-entries eviction. Nếu Kafka message B không được nhận, kiểm tra chung group/topic. Nếu B thiếu DB row, xem SQL cleanup của A có filter hay không. Nếu file B bị xóa, kiểm tra đường dẫn cha trong teardown.

## 24. Phân biệt namespace isolation với test race có chủ đích

Có một trường hợp **hai requests phải tranh cùng dữ liệu** để test sản phẩm:

```text
Test owner N:
    request A: enroll(tenant T, student S, course C)
    request B: enroll(tenant T, student S, course C)
    Both started concurrently
    Expected: exactly one committed enrollment
```

Đây không phải fixture collision giữa hai tests. Business key được **chủ đích chia sẻ trong một method**, còn namespace N cách ly method đó với mọi test khác.

Với race test, có thể dùng `CountDownLatch`/barrier để khởi phát requests gần nhau, unique constraint và oracle DB/outbox sau commit. Không kết luận sản phẩm có race chỉ vì hai test methods khác nhau vô tình dùng cùng ID. Và cũng không tách business key giữa hai concurrent requests trong cùng test đến mức không còn tranh chấp — điều đó làm test mất mục tiêu.

## 25. Ví dụ bài integration test xuyên nhiều boundary

### Mục tiêu

`EnrollmentService` nhận POST, ghi DB và outbox, publisher phát `EnrollmentCreated` lên Kafka, consumer cập nhật Redis projection, export worker tạo CSV. Test cần bảo đảm A và B chạy song song không ảnh hưởng.

### Tạo namespace một lần cho context

```java
final class EnrollmentNamespaceFixture {
    final TestNamespace ns = TestNamespace.create();

    String studentId() {
        return "student-" + ns.token();
    }

    String courseId() {
        return "course-" + ns.token();
    }

    String operationId() {
        return "enroll-" + ns.token();
    }

    String cacheKey() {
        return ns.redisPrefix() + "enrollment:" + operationId();
    }

    String topic() {
        return ns.kafkaTopic("enrollment");
    }
}
```

Đây là helper, chưa phải test hoàn chỉnh. Nếu tạo một instance per method, nó cấp IDs theo method. Nếu broker topic và Spring listener config được tạo per context, cần **namespace context riêng cho topic**, còn mỗi method sinh operation ID riêng. Không dùng helper per-method để đổi topic trên bean Kafka đã được khởi tạo.

### Assertion matrix

| Boundary | Test A | Test B | Kết luận |
| --- | --- | --- | --- |
| DB | Row có business ID A | Row có business ID B | Không thấy row B trong phạm vi A và ngược lại |
| Redis | Key prefix A | Key prefix B | Evict/cleanup A không xóa B |
| Kafka | Topic/group/event A | Topic/group/event B | Observer nhận đúng owner |
| RabbitMQ nếu dùng | Queue/binding A | Queue/binding B | Không competing consumption ngoài dự kiến |
| Filesystem | Root A/report.csv | Root B/report.csv | Cùng basename nhưng không ghi đè |
| Cleanup | Delete A | B vẫn dùng được | Ownership được chứng minh |

Khi chạy thực, Spring Boot test phải kết nối qua `@DynamicPropertySource` hoặc `@ServiceConnection` phù hợp module/version, fixture phải commit trước HTTP, worker phải hoàn tất trước assertion/cleanup.

## 26. Ma trận lỗi thường gặp

| Triệu chứng | Nghi ngờ | Bằng chứng cần xem |
| --- | --- | --- |
| Duplicate key chỉ khi suite chạy parallel | Fixture IDs trùng hoặc race thật | Business keys, test IDs, SQL constraint |
| Dữ liệu A mất khi B kết thúc | `deleteAll`/`TRUNCATE` từ B | SQL teardown logs |
| Redis key A biến mất | `FLUSHDB`/cache eviction cùng region | Actual keys và Redis commands |
| Kafka observer không nhận event | Topic/group/offset/assignment sai | Topic name, partitions, group IDs |
| Kafka producer fenced | Transactional ID dùng chung | Producer config/transactional IDs |
| RabbitMQ consumer lấy message khác | Cùng queue/binding quá rộng | Queue/exchange/routing topology |
| WireMock 404 không có lý do | `resetAll` hoặc wrong dynamic URL | Request journal và stub mappings |
| File ghi đè | Output root/name cố định | Absolute path + run token |
| S3 object của test khác bị xóa | Xóa cả bucket/prefix cha | Exact object keys và cleanup |
| JDBC query đi vào `public` | `currentSchema`/migration chưa đúng | `current_schema()` và SQL |
| Spring context trỏ DB container cũ | Cached context/short-lived container | Context ID, container address |
| Chỉ fail khi nhiều CI workers | Collision giữa JVMs hoặc resource pressure | Worker IDs, pool size, container CPU |
| Test treo sau API 202 | Job chưa terminal, observer chưa ready | Job state, listener readiness, lag |

### Quy trình triage

1. Ghi JUnit test name, namespace token, run/shard ID, Spring context và resource endpoint.
2. Xác định hành vi sai ở DB, cache, broker, file hay proxy.
3. Kiểm tra **client thực sự đang dùng** tên schema/topic/prefix nào.
4. Đối chiếu test owner và operation IDs.
5. Xem teardown/reset/delete có chạy trong lúc test khác hoạt động không.
6. Tách phép thử: chạy riêng, rồi song song cùng JVM, rồi nhiều JVM/CI shards.
7. Nếu đã tách namespace mà vẫn lỗi, đo connection pool, CPU/memory, thread/consumer readiness.
8. Sau fix, chạy “cleanup A không ảnh hưởng B” để chặn tái phát.

## 27. Bài thực hành tổng hợp

### Bối cảnh

Một suite gồm các bài ghi danh, gửi notification và export báo cáo hiện dùng: `studentId=student-1`, PostgreSQL `public`, Redis key `course:42`, Kafka topic `enrollments-test`, group `test-group`, RabbitMQ queue `notifications` và file `build/result.csv`. Sau mỗi test, teardown gọi `deleteAll`, `FLUSHDB` và purge queue. CI được bật chạy song song.

### Nhiệm vụ

1. Viết `TestNamespace` tạo token UUID an toàn cho từng owner.
2. Chọn DB row isolation hay schema-per-class và giải thích khi nào cần container riêng.
3. Tạo committed fixture với tenant/student/course/operation IDs không trùng.
4. Cấu hình CacheManager/Redis adapter thật sử dụng key prefix.
5. Cấu hình Kafka topic/group/event ID và các retry/DLT topics cùng namespace.
6. Cấu hình RabbitMQ exchange, queue, binding, routing key, DLQ riêng.
7. Cấp `@TempDir` hoặc storage root per context, không dùng output path cố định.
8. Dùng Spring TestContext và Testcontainers kết nối đúng endpoints, chờ readiness.
9. Assert DB rows, Redis keys, events và files theo exact owner ID sau commit.
10. Viết test thứ hai tạo namespace B, chạy cùng A trong JUnit parallel mode.
11. Cho A cleanup, rồi xác minh B vẫn còn dữ liệu và xử lý được request mới.
12. Tạo intentional concurrency test bên trong một namespace để kiểm tra unique enrollment business key.
13. Chạy thêm dưới hai Gradle forks/CI shards để kiểm chứng cross-process uniqueness.
14. Mô phỏng một lỗi cleanup bằng cách sửa tạm thành `FLUSHDB` trong môi trường test độc lập và xác minh bài đối chứng phát hiện; sau đó sửa lại.
15. Ghi lại mapping namespace → resources và policy teardown/crash recovery.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| DB schema/IDs A và B riêng | Hai POST đồng thời | Không trộn enrollment/outbox |
| Redis prefixes A/B riêng | Evict cache A | Key B vẫn tồn tại |
| Kafka topics/groups A/B | Publish A/B | Mỗi observer chỉ thấy event đúng scope |
| Rabbit queues A/B | Publish xen kẽ | Không nhận nhầm message |
| Hai file roots A/B | Export cùng filename | Cả hai file đúng content |
| Background job A còn chạy | Teardown A chuẩn bị | Chờ terminal trước khi xóa |
| A đã cleanup | B gọi API lần nữa | B vẫn thành công |
| Context của A đã stop container | Class B chạy | Không reuse client stale |
| Hai JVMs chạy cùng test class | Cấp token | Namespace A/B khác nhau |
| Hai requests trong một test tranh business key | Concurrent POST | Một committed business effect |

### Câu hỏi tự đánh giá

1. Vì sao tenant ID không thay thế test namespace?
2. Khi nào row-level isolation đủ, và khi nào cần schema/container riêng?
3. Tại sao `@Transactional` ở test method không rollback HTTP server thread?
4. Vì sao không nên đổi `SET search_path` tùy ý trên pooled connection?
5. Redis prefix riêng nhưng CacheManager vẫn dùng key chung sẽ gây ra lỗi gì?
6. Vì sao `FLUSHDB` nguy hiểm khi nhiều tests dùng chung Redis server?
7. Hai Kafka groups riêng trên cùng topic có thể thấy cùng events không?
8. Hai consumers trong cùng Kafka group có mỗi người nhận đủ mọi event không?
9. Test negative Kafka cần observer sẵn sàng từ khi nào?
10. RabbitMQ queue-per-test khác exchange-per-test ở điểm nào?
11. Vì sao `@TempDir` không tự bảo đảm async writer đã dừng?
12. Một filename có chứa `..` hoặc symlink có thể phá namespace như thế nào?
13. `@DirtiesContext` giải quyết vấn đề lifecycle nào và không dọn external resources nào?
14. `@ResourceLock` có khóa được hai JVMs không?
15. Vì sao cần thử teardown A và gọi thêm request vào B?
16. Khi nào việc dùng chung business key là mục tiêu test race chứ không phải fixture collision?
17. Nếu CI vẫn flaky dù IDs riêng, cần kiểm tra pool, CPU và listener readiness ra sao?
18. Vì sao cleanup sau CI hard kill cần giải pháp khác `@AfterEach`?

## 28. Checklist trước khi chạy CI

- [ ] Có test namespace ID duy nhất cho từng class/method/context theo ownership.
- [ ] Tên hợp lệ cho PostgreSQL, Redis, Kafka, RabbitMQ và filesystem.
- [ ] Namespace khác nhau giữa các CI forks/shards/processes.
- [ ] Tenant security và business operation ID được tách khỏi test namespace.
- [ ] DB rows/schema được cô lập, migrations và connection dùng đúng schema.
- [ ] Fixture được commit trước khi HTTP/worker thread truy cập.
- [ ] Không dùng `TRUNCATE`, `deleteAll` toàn DB shared hoặc reset sequence chung.
- [ ] Redis key prefix áp dụng cho application CacheManager thật.
- [ ] Không dùng `FLUSHDB`, `FLUSHALL` trong test dùng chung server.
- [ ] Kafka topic, group, transactional ID, retry/DLT topics có ownership.
- [ ] Kafka observer sẵn sàng trước khi trigger và filter đúng event ID.
- [ ] RabbitMQ queue/binding/exchange/DLQ được cấp riêng hoặc chia sẻ có điều phối.
- [ ] Filesystem `@TempDir`/storage root chỉ thuộc test owner.
- [ ] Đã xử lý path traversal/symlink ở mức phù hợp với threat model.
- [ ] Object storage có prefix/bucket riêng; không xóa cả shared bucket.
- [ ] Spring TestContext lifetime và container lifetime tương thích.
- [ ] Không reset WireMock/proxy của test khác khi chúng đang chạy.
- [ ] JUnit `@ResourceLock` không bị nhầm là cross-JVM distributed lock.
- [ ] Đã chờ job/consumer/retry hoàn tất trước negative assertions và teardown.
- [ ] Cleanup chỉ xóa state của owner và có chiến lược sau hard kill/CI crash.
- [ ] Có positive control chứng minh application thực sự dùng endpoint/namespace đã cấp.
- [ ] Có test “cleanup A rồi B vẫn hoạt động”.
- [ ] Log thất bại có namespace token, operation ID, resource mapping mà không lộ secret.

## 29. Tổng kết

**Namespace riêng cho database, cache, broker và filesystem là nền tảng để bộ integration test chạy song song mà không lẫn trạng thái.** PostgreSQL có thể tách bằng business IDs, schema hoặc container; Redis cần key/cache prefix và cleanup theo owner; Kafka cần topic, consumer group, offsets và event identity; RabbitMQ cần exchange, queue, binding và dead-letter path; filesystem/object storage cần một root/prefix riêng.

Không nên chỉ đặt tên khác rồi kết luận đã cô lập. Phải chứng minh Spring beans và dependency clients thật sự dùng những tên ấy, các workers và consumers đã hoàn tất trước cleanup, và teardown của test A không xóa trạng thái của B. Kết hợp JUnit, Spring TestContext, Testcontainers, committed fixtures, positive controls, assertion theo business IDs và lifecycle ownership giúp CI ổn định mà vẫn giữ khả năng phát hiện race condition thực sự trong sản phẩm.
