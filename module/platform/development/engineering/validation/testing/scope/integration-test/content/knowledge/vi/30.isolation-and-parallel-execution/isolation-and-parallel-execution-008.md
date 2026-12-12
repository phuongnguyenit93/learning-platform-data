# Cân bằng chi phí khởi tạo với mức độ độc lập

> **Chương:** Cô lập và thực thi song song  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cô lập dữ liệu**, **cô lập trạng thái của Spring ApplicationContext**, **cô lập tiến trình**, **cô lập database/schema**, **cô lập broker/topic** và **cô lập hạ tầng container**.
2. Giải thích vì sao khởi tạo một PostgreSQL container hoặc Spring context riêng cho từng test tăng chi phí nhưng không tự động giải quyết mọi dạng rò trạng thái.
3. Xây dựng **mô hình chi phí** đơn giản cho startup, migration, fixture setup/cleanup, thời gian chạy test và mức song song; không đồng nhất số lượng tests với thời gian CI.
4. Chọn scope chia sẻ hợp lý: **fixture riêng theo test**, container theo class, context được Spring cache, hoặc hạ tầng riêng theo suite/job theo rủi ro của resource.
5. Viết integration test Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers, JUnit Jupiter và `@Execution(CONCURRENT)` với business keys độc lập và cleanup có ownership.
6. Tránh bẫy `@Transactional` trên test thread khi endpoint được gọi ở server thread khác, tránh `TRUNCATE` database dùng chung, và hiểu transaction commit/rollback thực sự.
7. Biết lúc nào `@DirtiesContext` giúp sửa trạng thái context và khi nào việc dùng nó đại trà làm suite chậm hoặc che một thiết kế fixture kém.
8. Cô lập Kafka topics/groups/event IDs, Redis namespaces/TTL, WireMock request journals/scenarios, dynamic ports, scheduler/failpoints và mutable singleton beans.
9. Dùng JUnit `@ResourceLock`/`@Isolated` hoặc tắt parallel **chỉ cho resource chưa thể cô lập**, đồng thời nhận ra các lock này không tự đồng bộ nhiều JVM/CI runners.
10. Thiết kế ma trận kiểm thử và quy trình đánh giá flakiness, runtime/cost, tài nguyên CI, bằng chứng độc lập và giới hạn kết luận.

## 1. Bài toán: nhanh hơn không đồng nghĩa an toàn hơn

Một module kiểm thử tích hợp có thể khởi chạy Spring Boot, PostgreSQL, Kafka, Redis, WireMock, migration và fixtures. Giả sử có 80 tests:

- **Phương án A:** Mỗi test khởi tạo một `@SpringBootTest` context, PostgreSQL container và chạy migration từ đầu. Mỗi test độc lập hơn về hạ tầng nhưng rất tốn startup.
- **Phương án B:** Cả suite chia một database, một topic Kafka, một WireMock server, test nào cũng `DELETE FROM enrollments` hoặc `resetAll()`. Startup nhanh nhưng tests song song có thể xóa dữ liệu/stub của nhau.
- **Phương án C:** Chia sẻ hạ tầng **đắt đỏ và bất biến về cấu hình** ở scope đủ rõ, nhưng tạo `requestId`, `tenantId`, `courseId`, Kafka group/topic hoặc namespace riêng theo test; cleanup đúng ownership; với tests chạm cấu hình toàn cục thì cô lập context/process hoặc khóa truy cập.

Phương án C thường là điểm xuất phát tốt, nhưng **không phải quy tắc tuyệt đối**. Với migration destructive, failover, clock/global static state hoặc broker reset, có thể cần container/process riêng.

> **Nguyên tắc chính:** Chia sẻ **chi phí khởi tạo** ở nơi không làm test ảnh hưởng nhau; cô lập **trạng thái có thể biến đổi** ở nơi quyết định tính đúng của bài test.

### 1.1. Hai khái niệm dễ bị trộn

- **Tái sử dụng (reuse):** cùng instance/container/context được dùng qua nhiều tests để tiết kiệm thời gian.
- **Độc lập (independence):** kết quả của test A không phụ thuộc test B đã chạy trước, cùng lúc, hoặc đã thất bại.

Reuse là quyết định về vòng đời tài nguyên; independence là **tính chất cần chứng minh của test**. Một suite reuse vẫn có thể độc lập nếu dữ liệu/keys/side effects tách đúng. Ngược lại, mỗi test khởi động một context mới vẫn có thể nhiễu nhau nếu tất cả cùng dùng Redis database, Kafka topic hoặc API sandbox account.

### 1.2. Triệu chứng của sai cân bằng

| Triệu chứng | Nguyên nhân có thể | Phương án cần xem xét |
| --- | --- | --- |
| Mỗi test chạy vài giây dù logic chỉ vài trăm ms | Context/container/migration tạo lại quá nhiều | Cache context, container theo class/suite |
| Test pass riêng nhưng fail khi chạy cùng suite | Shared fixture, singleton state, global cleanup | Business key riêng, reset state, giới hạn chia sẻ |
| Test chỉ fail khi JUnit parallel | DELETE/TRUNCATE chéo, WireMock resetAll, static gate | Scope theo test hoặc resource lock |
| Spring test dùng DB container đã dừng | Context cache giữ DataSource trỏ cổng cũ | Quản lý container-context lifecycle |
| Kafka consumer đọc record từ test khác | Group/topic/key không cô lập | Per-run group/topic + filter event ID |
| Hikari pool timeout ngẫu nhiên | Parallelism vượt connection budget | Pool sizing, giảm parallel, phân lớp |
| CI docker chạy 20 PostgreSQL cùng lúc và bị OOM | Mỗi test/class mở container riêng | Hạn mức parallel, chia sẻ theo rủi ro |
| `@DirtiesContext` xuất hiện ở hầu hết tests | Mutable shared beans/fixtures chưa được thiết kế | Cô lập test state thay vì reset cả context |

## 2. “Mức độ độc lập” có nhiều trục

Không thể mô tả isolation chỉ bằng một biến “có container riêng hay không”. Một test có thể độc lập ở database nhưng vẫn phụ thuộc shared static mutable cache, hoặc tách Spring context nhưng cùng Kafka topic.

### 2.1. Sáu trục cần đánh giá

| Trục | Tài nguyên/tình huống | Ranh giới cần bảo vệ |
| --- | --- | --- |
| **Dữ liệu nghiệp vụ** | `enrollment`, `course`, `order`, `requestId` | Không đọc/xóa/ghi đè rows của test khác |
| **Transaction và connection** | PostgreSQL, Hikari, locks | Không giữ lock/connection ngoài kỳ vọng |
| **Spring context/bean state** | `@MockBean`, singleton cache, mutable bean | Không leak cấu hình/probe/mocks giữa tests |
| **External state** | Kafka group/topic, Redis keys, WireMock journal, provider sandbox | Không nhận/xóa event/cache/stub của test khác |
| **Process/OS** | Static fields, ports, system properties, filesystem, clock | Không phụ thuộc scheduling hoặc state JVM khác |
| **Hạ tầng/CI** | Docker CPU/RAM, broker process, DB volume, runners | Không cạnh tranh quá budget hoặc phá tài nguyên shared |

### 2.2. Fixture độc lập khác database riêng

Với hai tests chạy song song:

```text
Test A:
    courseId = A-UUID
    requestId = A-UUID
    INSERT course_capacity(A, 1)
    POST /courses/A/enrollments

Test B:
    courseId = B-UUID
    requestId = B-UUID
    INSERT course_capacity(B, 1)
    POST /courses/B/enrollments

Shared:
    Spring ApplicationContext
    PostgreSQL Testcontainers process
    schema/migrations
    HTTP server instance

Independent:
    business keys, rows, HTTP requests, assertions, cleanup
```

Không có lý do buộc phải tạo hai PostgreSQL containers nếu database hỗ trợ isolation theo row và code/test không phá toàn schema. Nhưng nếu test A chạy `DROP TABLE course_capacity` để kiểm migration, shared schema **không còn an toàn**.

### 2.3. Kiểm thử independence bằng ba câu hỏi

1. Nếu đảo thứ tự A/B, mỗi test có giữ nguyên expected result không?
2. Nếu chạy A và B đồng thời, chúng có bao giờ dùng chung **mutable state** không?
3. Nếu A fail giữa setup và cleanup, B có còn đủ điều kiện chạy đúng không?

Nếu câu trả lời phụ thuộc “A phải chạy trước” hoặc “B không được xóa tất cả rows”, suite chưa đạt độc lập như mong muốn.

## 3. Các cấp cô lập và chi phí

| Cấp | Thiết kế | Startup/cost | Chống nhiễu | Khi phù hợp |
| --- | --- | --- | --- | --- |
| L0 | Mọi tests dùng chung state + cleanup toàn cục | Thấp | Rất yếu | Hầu như không phù hợp với parallel CI |
| L1 | Shared infra, **business keys/fixtures riêng từng test** | Thấp | Tốt với row-level code đúng | CRUD, HTTP/DB integration thông thường |
| L2 | Shared infra, reset/namespace theo **test class** | Trung bình | Tốt khi classes không tranh global state | Stateful adapters cần reset |
| L3 | Database schema/tenant/topic namespace riêng theo test/class | Trung bình–cao | Tốt với schema-scoped state | Migration/schema tests, multi-tenant |
| L4 | Spring ApplicationContext khác hoặc `@DirtiesContext` | Cao | Cô lập bean/context state | Bean mutation, config per test |
| L5 | DB/broker/container riêng theo class/test | Cao–rất cao | Tốt với destructive infra state | Schema drop, broker restart, failover |
| L6 | Process/CI worker/namespace riêng | Cao nhất | Cô lập host/OS và tài nguyên rộng hơn | Stress/chaos/destructive cases |

Các cấp **không hoàn toàn tuyến tính**. Một context riêng vẫn có thể cùng external database; một DB riêng vẫn có thể cùng global Java static state. Chọn nhiều trục độc lập theo tài nguyên thực.

### 3.1. Mức cô lập vừa đủ

Đối với `POST /enrollments` + PostgreSQL:

- Business row theo `requestId` riêng.
- Resource row `courseId` riêng.
- Dùng Spring TestContext và PostgreSQL container chung trong phạm vi test class.
- Test không sửa Spring beans, không truncate schema.
- Cleanup chỉ `DELETE` theo key test sở hữu.
- Assert committed state qua HTTP/DB.

Đây thường đủ để kiểm interaction/transaction và chạy parallel.

Đối với migration:

- Một test kiểm Flyway migrate **schema trống → schema mới**.
- Test cố tình sửa schema version/history hoặc rollback migration.
- Chia database schema/container với CRUD tests là sai ranh giới.
- Nên dùng schema/container riêng và cleanup đầy đủ.

Đối với broker restart:

- Test chủ động stop/restart Kafka.
- Các tests khác đang consume chung broker sẽ bị gián đoạn.
- Cần broker/container riêng hoặc job/CI worker riêng; Kafka group ID riêng **không ngăn broker bị stop**.

## 4. Một mô hình chi phí đủ để quyết định

Đặt:

- \(N\): số test methods.
- \(C\): số test classes.
- \(T_c\): thời gian khởi tạo database/broker containers.
- \(T_s\): thời gian Spring context startup.
- \(T_m\): thời gian migration/schema initialization.
- \(T_f\): thời gian setup + cleanup fixture một test.
- \(T_b\): thời gian business/assertion logic một test.
- \(P\): số workers hữu hiệu khi chạy song song.

Không mặc định `T_c + T_s + T_m` luôn cộng tuyến tính theo thực tế — một số bước overlap/cached — nhưng mô hình giúp thấy chỗ đắt.

### 4.1. Khởi tạo mới cho từng test

Một ước tính **chạy tuần tự**:

\[
T_{\text{fresh-per-test}}
\approx N (T_c + T_s + T_m + T_f + T_b)
\]

### 4.2. Chia sẻ container và context

Nếu suite an toàn để share:

\[
T_{\text{shared}}
\approx T_c + T_s + T_m + N(T_f + T_b)
\]

Khi `N` lớn, khác biệt startup có thể đáng kể. Nhưng nếu share khiến test flaky hoặc phải chạy lại nhiều lần, **chi phí kỹ thuật thực** có thể cao hơn khoản tiết kiệm.

### 4.3. Khi chạy song song

Không thể đơn giản lấy thời gian chạy tuần tự chia `P`:

- Hikari connections có giới hạn.
- PostgreSQL row locks tạo contention.
- Docker CPU/RAM và image pulls cùng tranh tài nguyên.
- Spring contexts có thể tạo lại ở nhiều JVM/CI runners.
- Client HTTP/thread pools giới hạn số requests đồng thời.
- Migration/port allocation/container lifecycle có phần tuần tự.

Ước tính tốt hơn:

\[
T_{\text{parallel}}
\gtrsim T_{\text{critical startup}}
+ \frac{\sum (T_f+T_b)}{P_{\text{effective}}}
+ T_{\text{contention/retries}}
\]

với `P_effective` là parallelism thực tế, không chỉ số trong cấu hình.

### 4.4. Ví dụ minh họa

Giả sử **chỉ để tính nhẩm**, không phải benchmark:

| Thành phần | Thời gian minh họa |
| --- | ---: |
| PostgreSQL container cold startup | 4 giây |
| Spring context + migration | 3 giây |
| Fixture setup/cleanup | 0,05 giây/test |
| HTTP + assertions | 0,15 giây/test |
| Số tests | 50 |

Nếu tạo context/container cho mỗi test, thời gian tuần tự gần:

\[
50 \times (4 + 3 + 0.05 + 0.15)
= 360\ \text{giây}
\]

Nếu dùng hạ tầng/context chung và fixture riêng:

\[
4 + 3 + 50 \times (0.05 + 0.15)
= 17\ \text{giây}
\]

Nhưng **17 giây không phải cam kết**: có context cache misses, connection pool, OS scheduler, cleanup, build tool startup và contention. Quyết định nên dựa trên **đo đạc CI thật** theo phạm vi được phép, không lấy ví dụ thành tiêu chuẩn.

### 4.5. Chi phí lỗi gián tiếp

Một test nhanh nhưng flake 10% có thể gây rerun CI, block merge và điều tra thủ công. Một schema/container riêng chạy chậm hơn nhưng phát hiện lỗi chắc chắn đôi khi **rẻ hơn**. Cân bằng không chỉ là thời gian CPU mà còn là:

- Tỷ lệ fail không tái hiện được.
- Thời gian debug failure.
- Docker/CI quota và chi phí cloud.
- Blast radius khi một test phá state.
- Khả năng chạy parallel và mở rộng suite.
- Độ tin cậy của kết luận business/integration.

## 5. Vòng đời thực của các tài nguyên Spring và Testcontainers

### 5.1. Spring TestContext cache

Spring TestContext Framework có thể **cache ApplicationContext** giữa test classes khi cấu hình được coi là tương đương. Điều đó tránh lặp khởi tạo bean graph, servlet server, DataSource và migrations. Tuy nhiên:

- Cache là **trong JVM test process**, không tự chia sẻ giữa Gradle/Maven fork hoặc CI runners.
- Cache key phụ thuộc nhiều yếu tố cấu hình, profiles, test properties, context customizers, mocks và các metadata khác.
- Tests khác properties/profiles/mocks có thể tạo contexts riêng.
- Một context được cache vẫn có thể giữ **mutable singleton state** do tests trước để lại.
- Cache không làm database fixture/Redis/Kafka tự reset.
- Context có thể bị eviction khi cache đầy hoặc bị đánh dấu dirty.

Muốn tận dụng cache, giữ cấu hình không cần thiết ổn định; không cấu hình profile/property riêng cho từng test chỉ để gán một business key — dùng fixture IDs thay vì thay context properties.

### 5.2. `@DirtiesContext`

`@DirtiesContext` báo cho Spring rằng context đã bị test làm “bẩn” và không nên tái sử dụng trong cache:

```java
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class DestructiveContextMutationIT {
    // Tại đây test cố ý sửa context-level state.
}
```

Dùng khi test thật sự làm thay đổi trạng thái context không thể reset an toàn, hoặc cần ràng buộc context lifetime với container của class. Không dùng tự động trên mọi test vì:

- Spring sẽ khởi tạo lại context sau class/test.
- DataSource pools, embedded web server, caches được dựng lại.
- Kafka listeners/schedulers có thể start lại.
- Migrations/initialization có thể chạy lại.
- Tác động tới toàn bộ suite, không chỉ một test method.

Nếu chỉ tạo một `enrollment` row, dùng cleanup theo `requestId` thay vì `@DirtiesContext` để “dọn DB”; annotation đó **không** tự xóa một database ngoài context.

### 5.3. Testcontainers static @Container

```java
@Testcontainers
class EnrollmentIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Vòng đời của static `@Container` do JUnit Testcontainers extension quản lý **theo class** (start một lần cho các test methods của class, stop sau class). Nó không phải singleton của cả suite.

Nếu Spring cache tái sử dụng ApplicationContext với DataSource trỏ tới container vừa stop, class tiếp theo có thể bị `Connection refused`. Cần thiết kế lifecycle của **container và context** tương thích: ví dụ `@DirtiesContext(AFTER_CLASS)` khi class sở hữu container, hoặc quản lý một container dùng chung qua suite với lifecycle không dừng trước context.

**Lưu ý về parallel:** Testcontainers JUnit Jupiter extension có hạn chế hỗ trợ đối với parallel test execution tùy phiên bản và môi trường. Ví dụ JUnit parallel ở mục 8 **không** dùng `@Testcontainers` extension mà dùng container **Spring-managed `@Bean @ServiceConnection`** để vòng đời gắn với context, còn các test methods độc lập qua fixture IDs. Không tự đánh đồng hai cách quản lý lifecycle này.

### 5.4. `@ServiceConnection` và dynamic properties

Spring Boot 3.1+ có `@ServiceConnection` để tạo connection details từ container được hỗ trợ:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

Một cách khác là `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void postgresProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.datasource.url", postgres::getJdbcUrl);
    registry.add(
        "spring.datasource.username", postgres::getUsername);
    registry.add(
        "spring.datasource.password", postgres::getPassword);
}
```

Không cấu hình đồng thời hai cơ chế mà không hiểu precedence. Dynamic ports thay đổi theo container; nếu context cached khi endpoint đổi, Spring bean có thể giữ endpoint cũ. Đặc biệt `@DynamicPropertySource` có thể gây cache cross-class khi base test configuration được tái sử dụng nhưng dynamic values khác; cân nhắc `@DirtiesContext` hoặc isolation rõ giữa các context.

### 5.5. Reusable Testcontainers không phải mặc định CI

Testcontainers có chế độ **reusable containers** opt-in (tùy phiên bản/cấu hình) giúp developer local tránh cold start giữa runs. Tuy nhiên:

- Không tự động phù hợp với CI.
- Rủi ro state còn lại giữa runs.
- Container lifetime không trùng JUnit lifecycle.
- Cần cleanup/quy định ownership và hạn mức disk.
- Có thể làm test pass trên máy dev vì schema cũ nhưng fail trên clean CI.

Dùng container lifecycle do tests sở hữu và CI cleanup rõ trừ khi có chính sách reusable đã kiểm soát. **Không** bật reuse bừa bãi để che startup cost.

## 6. Chọn scope chia sẻ dựa trên **trạng thái có thể biến đổi**

### 6.1. Chia sẻ thường hợp lý

- Image PostgreSQL đã pull hoặc container theo class khi tests dùng rows riêng.
- Spring context với beans/stateless services, không mutate singleton/test mocks.
- HTTP test server port động dùng chung trong class.
- Migration áp dụng một lần trên schema của container được class sở hữu.
- Chỉ số business IDs được sinh ngẫu nhiên theo test, không lưu static global.
- JDBC connection pool được dùng qua transaction đúng và trả connection sau request.

### 6.2. Chỉ share nếu đã có ownership/isolation cụ thể

- Kafka broker: event IDs, topics/groups và offset setup riêng.
- Redis: prefix key và TTL riêng.
- WireMock server: stub mappings/request journal/scenario state không reset lẫn test.
- File storage: temp path/bucket prefix riêng theo run.
- Scheduler/worker: job IDs và lease/failpoint keyed theo job.
- System clock/config: một `Clock` injectable và setup scoped, không thay `TimeZone.setDefault` global tùy tiện.

### 6.3. Nên dùng hạ tầng riêng hoặc serial hóa

- Test `DROP/ALTER` schema mang tính phá hủy.
- Test restart/shutdown database/broker.
- Test thay port/environment/system properties global.
- Test đo performance/soak/stress cần môi trường không bị nhiễu.
- Test failure recovery phá network hoặc consume toàn bộ shared queue.
- Test thao tác cùng external sandbox account mà provider không hỗ trợ namespace.
- Test có đúng một global singleton thật sự không thể cô lập theo key.

**Độc lập theo business key** đủ cho nhiều tests, nhưng không làm an toàn mọi tác vụ phá hạ tầng.

## 7. Bài toán minh họa: đăng ký suất học qua HTTP và PostgreSQL

Một khóa học có `remaining=1`. Lệnh tạo enrollment đi từ API tới service, trừ capacity và INSERT enrollment trong một transaction.

### 7.1. Bất biến nghiệp vụ

Với mỗi `courseId` do test tạo:

- Trước request: `remaining=1`; chưa có enrollments.
- Sau request hợp lệ: HTTP `201 Created`, `remaining=0`, đúng một enrollment.
- Khi request hợp lệ khác tranh cùng khóa đã hết suất: HTTP `409 Conflict`, không tạo row thứ hai.
- Một test khác dùng `courseId` riêng nên không bị ảnh hưởng.
- Khi request thất bại trước commit, transaction rollback.
- `requestId` là logical command key; ví dụ tối giản có unique constraint nhưng **chưa hiện thực idempotent replay** (cần policy riêng nếu dùng cùng key).

### 7.2. PostgreSQL migration

```sql
CREATE TABLE course_capacity (
    course_id UUID PRIMARY KEY,
    remaining INTEGER NOT NULL
              CHECK (remaining >= 0)
);

CREATE TABLE course_enrollments (
    enrollment_id UUID PRIMARY KEY,
    course_id UUID NOT NULL
              REFERENCES course_capacity(course_id),
    request_id UUID NOT NULL UNIQUE,
    learner_sub VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_course_enrollments_course
    ON course_enrollments(course_id);
```

Đây là một migration thuộc dự án minh họa và phải được chạy trước test qua Flyway/Liquibase. Không viết migration vào một file khác trong bước soạn bài này.

**Chú ý:** Không tạo `UNIQUE(course_id)` nếu business cho phép nhiều enrolments với capacity >1. Constraint và cardinality phải khớp mô hình domain.

### 7.3. Service Spring-managed transaction

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record EnrollInput(String learnerSub) {}
record EnrollResult(
    UUID enrollmentId, UUID courseId, String state) {}

class CourseFull extends RuntimeException {
    CourseFull(UUID courseId) {
        super("Course has no seats: " + courseId);
    }
}

@Service
class EnrollmentService {

    private final JdbcTemplate jdbc;

    EnrollmentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public EnrollResult enroll(
            UUID courseId, UUID requestId,
            String learnerSub) {

        int updated = jdbc.update("""
            UPDATE course_capacity
            SET remaining = remaining - 1
            WHERE course_id = ?
              AND remaining > 0
            """, courseId);

        if (updated != 1) {
            throw new CourseFull(courseId);
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO course_enrollments(
                enrollment_id, course_id,
                request_id, learner_sub)
            VALUES (?, ?, ?, ?)
            """, id, courseId, requestId, learnerSub);

        return new EnrollResult(id, courseId, "ACTIVE");
    }
}
```

Với PostgreSQL `READ COMMITTED`, conditional UPDATE bảo vệ không trừ capacity khi `remaining=0` sau concurrent row update, còn `@Transactional` bao gồm decrement và INSERT. Nếu INSERT lỗi, transaction rollback toàn bộ.

Đối với duplicate `requestId`, unique violation có thể trả DB exception; đây **chưa phải** API idempotency hoàn chỉnh. Không dùng hai requests cùng key để kiểm “hai business intents cạnh tranh” khi muốn assert `{201,409}`.

### 7.4. Controller và HTTP contract

```java
import java.util.UUID;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
class EnrollmentController {

    private final EnrollmentService service;

    EnrollmentController(EnrollmentService service) {
        this.service = service;
    }

    @PostMapping("/{courseId}/enrollments")
    ResponseEntity<EnrollResult> create(
            @PathVariable UUID courseId,
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody EnrollInput input) {

        EnrollResult result =
            service.enroll(
                courseId, requestId, input.learnerSub());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(result);
    }

    @ExceptionHandler(CourseFull.class)
    ResponseEntity<ProblemDetail> full(CourseFull ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "Course full"));
    }
}
```

Production phải có Spring Security, tenant/ownership validation, Bean Validation và idempotency record/replay phù hợp. Demo cho phép `learnerSub` từ body **chỉ cho synthetic test**, không được tin làm authenticated identity trong sản phẩm thực.
## 8. JUnit parallel: chia sẻ container, fixture độc lập

### 8.1. Thiết kế minh họa

Ví dụ chọn **một PostgreSQL container và một Spring ApplicationContext theo test class** nhưng tạo dữ liệu riêng cho từng method:

- `@BeforeEach` sinh `courseId`/`requestId` UUID và commit fixture trước khi gửi HTTP.
- `@AfterEach` xóa chỉ rows thuộc `courseId` của method, child trước parent.
- Mỗi JUnit instance mặc định `PER_METHOD` có instance fields riêng; không đặt fixture ID vào `static`.
- `@Execution(CONCURRENT)` cho phép các methods chạy parallel khi Jupiter parallel đã bật.
- API chạy thật ở `RANDOM_PORT`, service `@Transactional`, PostgreSQL engine thật.
- Container được khai báo thành **Spring bean** trong test configuration; Spring Boot quản lý vòng đời container cùng `ApplicationContext`, tránh context cached trỏ tới container do JUnit extension đã dừng.

Tình huống này kiểm **độc lập fixture giữa methods**; một bài kiểm race phải cố ý dùng nhiều requests cùng resource trong **một** test khác.

### 8.2. Dependency Gradle Kotlin DSL tham khảo

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Tùy phiên bản Flyway, có thể cần module PostgreSQL adapter riêng theo dependency management/BOM. Dự án cần migration mục 7 và cấu hình Spring transaction manager thật; không mock JdbcTemplate/repository.

### 8.3. Test class hoàn chỉnh ở ranh giới HTTP + DB

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;

import org.testcontainers.containers.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(EnrollmentParallelIT.DatabaseContainerConfig.class)
@Execution(ExecutionMode.CONCURRENT)
class EnrollmentParallelIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class DatabaseContainerConfig {
        @Bean
        @ServiceConnection
        PostgreSQLContainer<?> postgresContainer() {
            return new PostgreSQLContainer<>(
                "postgres:16-alpine");
        }
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Jupiter mặc định: lifecycle PER_METHOD.
    // Fields KHÔNG static; mỗi method một fixture.
    private UUID courseId;
    private UUID requestId;

    @BeforeEach
    void seedOwnedFixture() {
        courseId = UUID.randomUUID();
        requestId = UUID.randomUUID();

        // JDBC ngoài @Transactional test -> commit fixture.
        jdbc.update("""
            INSERT INTO course_capacity(course_id, remaining)
            VALUES (?, 1)
            """, courseId);
    }

    private ResponseEntity<String> enroll(
            UUID key, String learnerSub) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", key.toString());

        return http.exchange(
            "/courses/" + courseId + "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new EnrollInput(learnerSub), headers),
            String.class);
    }

    private int remaining() {
        return jdbc.queryForObject("""
            SELECT remaining FROM course_capacity
            WHERE course_id=?
            """, Integer.class, courseId);
    }

    private int enrollmentCount() {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM course_enrollments
            WHERE course_id=?
            """, Integer.class, courseId);
    }

    @Test
    void createOnlyAffectsItsOwnCourse() {
        ResponseEntity<String> result = enroll(
            requestId, "learner-it-unique");

        assertThat(result.getStatusCode())
            .as("courseId=%s requestId=%s", courseId, requestId)
            .isEqualTo(HttpStatus.CREATED);

        assertThat(remaining()).isZero();
        assertThat(enrollmentCount())
            .as("courseId=%s committed rows", courseId)
            .isEqualTo(1);

        UUID storedKey = jdbc.queryForObject("""
            SELECT request_id FROM course_enrollments
            WHERE course_id=?
            """, UUID.class, courseId);

        assertThat(storedKey).isEqualTo(requestId);
    }

    @Test
    void secondIntentIsRejectedWhenThisCourseIsFull() {
        ResponseEntity<String> first = enroll(
            requestId, "learner-it-first");
        ResponseEntity<String> second = enroll(
            UUID.randomUUID(), "learner-it-second");

        assertThat(first.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(second.getStatusCode())
            .isEqualTo(HttpStatus.CONFLICT);
        assertThat(remaining()).isZero();
        assertThat(enrollmentCount()).isEqualTo(1);
    }

    @AfterEach
    void cleanupOnlyOwnedFixture() {
        // Đúng FK order và đúng courseId test sở hữu.
        jdbc.update("""
            DELETE FROM course_enrollments
            WHERE course_id=?
            """, courseId);

        jdbc.update("""
            DELETE FROM course_capacity
            WHERE course_id=?
            """, courseId);
    }
}
```

### 8.4. Đã chứng minh — và chưa chứng minh

**Có bằng chứng:** HTTP thật qua `TestRestTemplate`, transaction/JDBC/PostgreSQL thật, response 201/409 theo contract, committed rows/remaining đúng với fixture; hai test methods không xóa chéo nếu dùng course ID riêng.

**Không có bằng chứng:** hai SQL UPDATE đồng thời tranh cùng một row, nhiều app pods, Kafka delivery, idempotent replay cho **cùng requestId**, auth/tenant isolation, p95 hoặc throughput dưới tải. Test thứ hai gửi hai requests **tuần tự** trong cùng method; không được gọi là concurrent oversell test.

Khi code có thêm outbox/events, thêm assertions theo event ID/transaction boundary và cleanup các child rows theo scope. Nếu API có async worker, phải đợi worker hoàn tất trước khi cleanup.

### 8.5. Vì sao cleanup toàn bảng làm parallel test flaky?

```text
Test A creates enrollment(courseId=A)
Test B creates enrollment(courseId=B)
Test A runs DELETE FROM course_enrollments;
Test B queries COUNT(B) -> 0, although B succeeded
```

Thay bằng `DELETE ... WHERE course_id=?`. Một `TRUNCATE CASCADE` trong shared schema còn có thể xóa dữ liệu ở các bảng khác dù test không có ý định. Nếu mỗi test chạy trên DB riêng thì cleanup toàn schema có thể hợp lệ, **nhưng chỉ trong phạm vi DB mà test thực sự sở hữu**.

### 8.6. Bật Jupiter parallel một cách có kiểm soát

Tham khảo nội dung `junit-platform.properties` (chỉ là tài liệu, không tạo file ngoài cặp được giao):

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=same_thread
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

- Khi bật parallel, `@Execution(CONCURRENT)` trên class opt-in concurrency cho các methods phù hợp.
- Để classes mặc định tuần tự giúp tránh khởi tạo quá nhiều container/context cùng lúc.
- Với class dùng `@TestInstance(PER_CLASS)`, các mutable instance fields có thể **được chia sẻ**, cần tách state hoặc khóa/tránh concurrency.
- Gradle `maxParallelForks` tăng **số JVM processes**, khác với JUnit threads trong một process. Hai tầng parallelism nhân nhau về resource pressure.

## 9. Chọn fixture method, schema class hay database riêng

### 9.1. Fixture riêng theo method

Cách mục 8: mỗi method sinh UUID và cleanup đúng key. Startup thấp vì share context/container; phù hợp API + DB integration thông thường, nếu code không sửa global state/schema.

### 9.2. Schema riêng theo class

Có thể tạo PostgreSQL schema riêng cho từng class, nhưng phải đồng bộ:

- Migration target schema.
- JDBC/Hibernate default schema, connection search path.
- Native queries, sequences, functions, triggers.
- Hikari connection reuse và cleanup.
- Spring ApplicationContext/DataSource endpoint/config.
- Worker threads, background jobs và database connections chưa đóng.

**Bẫy:** `SET search_path` trên pooled JDBC connection nếu không reset có thể khiến request B đọc schema A. Không gọi `CREATE SCHEMA` là đã tự động isolation toàn stack. Schema-per-class đáng cân nhắc khi test migration/index với schema riêng, nhưng cần resource provisioning/cleanup có chủ đích.

### 9.3. Container riêng theo class

Khi test cố tình `DROP TABLE`, đổi Flyway schema history, restart PostgreSQL hoặc chạy migration phá trạng thái, dùng container/database riêng theo class và context lifecycle tương thích. Chi phí startup cao hơn fixture-per-method nhưng bảo vệ destructive side effects.

### 9.4. Container riêng theo method

Có trường hợp bắt buộc mỗi test method có DB trắng. Nhưng:

- `@Container` instance field thuộc lifecycle **per method** của Testcontainers extension.
- Spring context cache **không** tự tạo một DataSource mới cho mỗi per-method container.
- `@DynamicPropertySource` thường là static method gắn lúc context init, không đơn giản dùng per-method container endpoint trong context cached.
- Muốn đúng per-method Spring environment, thiết kế context recreation/dynamic registration và container startup order rõ; hoặc test JDBC adapter trực tiếp khi scope không cần full web context.
- `@DirtiesContext(AFTER_EACH_TEST_METHOD)` là một lựa chọn **có chi phí** chứ không phải giải pháp magic cho mọi per-method container wiring.

### 9.5. Mức cô lập không sắp xếp tuyến tính

Một schema mới vẫn có thể chia Spring singleton cache. Một context mới vẫn có thể dùng Redis keys cũ. Một DB container mới vẫn có thể gọi chung external sandbox account. Xác định **mọi mutable boundary của đường test**, không chỉ database.

## 10. Transaction rollback không tự tạo independence across threads

### 10.1. `@Transactional` ở JUnit thread

Với `@SpringBootTest(RANDOM_PORT)`, HTTP server chạy trên threads và transactions riêng:

- Fixture `INSERT` trong JUnit test-level transaction chưa commit có thể không thấy ở server.
- JUnit rollback không rollback transactions do server đã commit.
- Một JUnit transaction giữ snapshot/locks lâu làm assertions lệch hoặc server chờ.
- Mockito/repository cache có thể làm test tưởng DB đã ghi dù chỉ có persistence context.

Dùng committed fixture và query committed DB state như mục 8. `@Transactional` trên JUnit hữu ích cho một số service/repository tests cùng thread, **không thay explicit cleanup** trong HTTP/broker tests.

### 10.2. `@Sql` có thể hữu ích nhưng phải đúng isolation

`@Sql` scripts tiện seed/cleanup ở TestContext. Tuy nhiên:

- Transaction mode và commit của scripts cần được kiểm soát.
- `DELETE FROM course_enrollments` không có filter nguy hiểm khi parallel.
- `TRUNCATE CASCADE` gây ảnh hưởng cả tables ngoài scope.
- Fixed fixture IDs dùng giữa classes có thể gây unique conflicts.

Với `RANDOM_PORT`, dữ liệu phải commit trước HTTP. Với tests parallel, dùng runtime UUID fixture helpers hoặc schema riêng; đừng tin một script cleanup global sẽ vô hại vì nó chạy “sau test”.

### 10.3. Rollback DB không rollback remote effects

Một POST tới provider, Kafka publish, Redis SET, filesystem write thường không nằm trong cùng PostgreSQL transaction. Nếu test rollback DB nhưng side effect từ test A còn trong external dependency, test B có thể bị ảnh hưởng. Cần namespace/event ID, idempotency key, fake ledger cleanup hoặc dedicated dependency.

### 10.4. Shared lock keys có thể ẩn trong service

Dù A/B dùng `courseId` riêng, service vẫn có thể update một global quota row, write cùng outbox sequence, hoặc lấy advisory lock chung. Test “fixture tách biệt” chỉ thật sự độc lập khi **tất cả resource keys bị mutate** đã được kiểm tra.
## 11. Test isolation và test concurrency trên cùng resource là hai bài khác nhau

### 11.1. Cố ý dùng resource khác nhau khi kiểm isolation

Trong mục 8, test A có `courseId=A` và B có `courseId=B`. Hai operations **không cạnh tranh cùng seat row**; đây là một thiết kế đúng khi mục tiêu là “parallel tests không làm nhau sai”.

Oracle chính:

- Mỗi test chỉ nhìn thấy records theo `courseId` riêng.
- Cleanup test A không xóa dữ liệu B.
- A/B không chia sẻ static mutable test state.
- Test có thể chạy độc lập, đảo thứ tự hoặc trong parallel suite.

### 11.2. Cố ý cùng resource khi kiểm oversell

Khi mục tiêu là “hai requests cùng tranh suất cuối không thể double-book”, cần hai business requests **trong một test riêng** với cùng resource:

```text
Fixture of Test C:
  courseId=C (khác fixture các tests khác)
  remaining(C)=1

Two HTTP participants inside Test C:
  requestId=K1 -> course C
  requestId=K2 -> course C
  K1 != K2

Expected unordered outcomes:
  {HTTP 201, HTTP 409}

Expected after committed transactions:
  remaining(C)=0
  enrollmentCount(C)=1
```

Không dùng hai methods JUnit khác nhau để phối hợp thành hai participants của cùng một scenario; việc đó phụ thuộc scheduler/order và phá test independence. Tạo hai HTTP clients/futures/barrier trong **một** method, với teardown đợi mọi futures.

### 11.3. Barrier đúng điểm

- **Gate trước service transaction**: xác minh hai HTTP handlers đến mốc kiểm soát, nhưng không bảo đảm SQL instruction-level overlap.
- **Gate sau SELECT trước UPDATE**: dùng trong test thuật toán unsafe để tái hiện check-then-act; cần hai JDBC connections và deadline.
- **Gate sau UPDATE đang giữ row lock**: nếu đòi hai transactions cùng qua gate trước commit, rất có thể harness tự deadlock vì transaction thua đợi row lock.
- Mọi gates/futures phải được release/await trong `finally`; không cleanup row khi HTTP request còn đang dùng.
- Assert DB state **sau commit**, không chỉ response code.

**Cô lập với các tests khác** và **tạo cạnh tranh có chủ đích trong một test** là hai yêu cầu không mâu thuẫn; chúng hoạt động ở hai mức ownership khác nhau.

## 12. Khóa JUnit resource và tách class khi chưa thể cô lập trạng thái

### 12.1. Mỗi công cụ giải quyết vấn đề gì?

| Công cụ | Bảo vệ | Không bảo vệ |
| --- | --- | --- |
| `@Execution(SAME_THREAD)` | Tắt chạy song song ở scope Jupiter tương ứng | External shared state giữa processes |
| `@ResourceLock("X")` | Đối tượng dùng tên lock X **trong cùng Jupiter engine** | Gradle forks/CI runners khác |
| `@Isolated` | Test class không đồng thời với các test classes khác trong cùng Jupiter engine | Docker brokers/cloud sandbox shared |
| `@DirtiesContext` | Không reuse Spring context khi state/cấu hình bị test làm bẩn | Không cleanup DB/Kafka/Redis bên ngoài |
| Schema/container riêng | Cô lập external DB/broker trong phạm vi chọn | Java static globals ở cùng JVM |
| Process/CI job riêng | Cô lập process/JVM, có thể resource/namespace riêng | Một external provider account shared nếu vẫn cùng account |

### 12.2. JUnit `@ResourceLock` cho legacy system property

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class LegacySystemPropertyIT {

    @Test
    @ResourceLock(
        value = "legacy.systemProperties",
        mode = ResourceAccessMode.READ_WRITE)
    void temporarilyChangesGlobalFlag() {
        String old = System.getProperty("legacy.flag");
        try {
            System.setProperty("legacy.flag", "enabled");
            // Gọi code legacy phụ thuộc system property.
        } finally {
            if (old == null) {
                System.clearProperty("legacy.flag");
            } else {
                System.setProperty("legacy.flag", old);
            }
        }
    }
}
```

Các tests khác cũng đọc/ghi cùng property phải dùng **cùng tên lock** và mode phù hợp để scheduler tôn trọng. Nếu test khác không khai báo lock, annotation này không thể bảo vệ khỏi nó. Trong JVM khác, lock này cũng không có hiệu lực.

### 12.3. `@Isolated`

```java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class LegacyClockMutationIT {
    // Cô lập ở mức JUnit engine/class.
}
```

Dùng khi có global static/timezone/Clock mutation chưa refactor được; vẫn phải reset state trong `finally`. Có thể ưu tiên inject `Clock` qua Spring bean hoặc fake clock có context riêng, tránh mutate `TimeZone.setDefault` của toàn JVM.

### 12.4. `@DirtiesContext` không là “dọn dữ liệu”

Nếu test tạo một enrollment và để lại row trong PostgreSQL, `@DirtiesContext` chỉ buộc Spring context đóng/tạo lại, **không tự xóa row** khỏi PostgreSQL container ngoài context.

Ngược lại, một mutable singleton bean bị test đổi field có thể vẫn ảnh hưởng method sau dù bạn đã xóa DB rows. Chọn cleanup tương ứng đúng state; không trộn hai loại độc lập.

### 12.5. Tắt parallel có thể là quyết định đúng

Nếu một legacy feature dùng global mutable state không thể namespace hoặc reset an toàn, chạy riêng tuần tự với `@Isolated`/một CI job là phù hợp hơn ép parallel rồi thêm `Thread.sleep`. Nhưng nên ghi **lý do, owner và kế hoạch giảm shared state**, không đánh dấu mọi test serial vĩnh viễn.

## 13. Kafka: chi phí broker và cô lập message state

### 13.1. Chia sẻ broker khác chia sẻ topic/group

Một Kafka container khởi tạo có chi phí cao. Các tests producer/consumer có thể share broker nếu:

- Topics, consumer groups hoặc namespaces được cấp theo test/class.
- Mỗi event có `eventId` và `aggregateId` synthetic riêng.
- Test filter đúng key/eventId, không chỉ “topic có ít nhất một record”.
- Consumer đã subscribe/assigned trước khi trigger event cần quan sát hoặc offset policy đúng.
- Tests không đồng thời thay topic configs/retention/ACL dùng chung.
- Không có test khác stop broker hoặc xóa topics đang dùng.

Có thể tách topic theo class/test, hoặc dùng topic shared + event ID và group riêng khi throughput/overhead tạo topics là vấn đề. **Chọn theo contract và cost**: topic-per-method mạnh về namespace nhưng topic creation/metadata cleanup cũng là resource.

### 13.2. Consumer group riêng chưa đủ

Hai tests có group IDs riêng nhưng cùng topic vẫn có thể đọc **event của test kia** nếu `auto.offset.reset=earliest`. Vì vậy:

```text
Test A:
  topic=integration.events.test-run-1
  group=consumer-A-UUID
  eventId=A-UUID
  aggregateId=A-UUID

Test B:
  topic=integration.events.test-run-1
  group=consumer-B-UUID
  eventId=B-UUID
  aggregateId=B-UUID

Each consumer:
  poll records
  filter by own eventId/aggregateId
  assert payload, key, schema, correlation
```

Khi dùng topic shared phải **lọc semantics**. Khi tự tạo topic per test, cần namespace, readiness và cleanup; không delete topic chung từ một test.

### 13.3. Offsets và readiness

- `auto.offset.reset=latest` bắt đầu từ latest khi group chưa có committed offset; nếu publish **trước khi assignment**, consumer có thể bỏ qua event cần assert.
- `auto.offset.reset=earliest` tránh mất record vì assignment muộn, nhưng có thể đọc nhiều records cũ trong shared topic.
- Một Kafka record được đọc chưa chứng minh consumer nghiệp vụ đã commit DB effect.
- Consumer offset được commit chưa tự chứng minh inbox/business transaction đúng.
- Với redelivery, contract có thể yêu cầu một **logical effect**, không yêu cầu chỉ một physical Kafka record.

Chọn offset policy, assignment readiness và business oracle cụ thể; không dùng `Thread.sleep` để đoán consumer đã sẵn sàng.

### 13.4. Khi cần Kafka broker riêng

- Test broker restart, network partition hoặc failover.
- Test destructive admin operations, topic deletion/partition mutation.
- Test performance/soak/consumer lag tại workload cố định.
- Test yêu cầu clean log và chính sách retention khác.
- Test đặc tính cluster replication/partition leadership mà single broker không thể mô phỏng.

Đừng để các tests khác cùng dùng broker của một chaos test. Nếu cần broker riêng, tăng giới hạn Docker/CI resource rõ ràng và tách job.

## 14. Redis: namespace và TTL thay vì FLUSHALL

### 14.1. Cùng Redis container, key prefix riêng

Giả sử cùng Redis service dùng nhiều tests:

```text
test A prefix: it:run-7:case-A:
  it:run-7:case-A:quota:course-A
  it:run-7:case-A:lock:course-A

test B prefix: it:run-7:case-B:
  it:run-7:case-B:quota:course-B
  it:run-7:case-B:lock:course-B
```

Test có thể dọn **đúng keys sở hữu**, nhưng lưu ý Redis `KEYS it:*` với lượng dữ liệu lớn có thể block server; trong môi trường test nhỏ và own prefix, dùng tracked keys hoặc scan/cleanup phù hợp. Nếu cache key builder trong production không có namespace, chỉ thêm prefix ở test mà ứng dụng không dùng **không tạo isolation thật**.

### 14.2. TTL tests phải kiểm clock/expiration boundary

Nếu hai tests dùng chung key `session:test`, test A thiết lập TTL 100ms trong khi B kỳ vọng 30s sẽ gây flaky. Namespace riêng bảo vệ phần lớn tương tác, nhưng:

- Redis clock và event loop vẫn shared.
- Expiration thường được xử lý theo lazy/active expiration; đọc state tại đúng millisecond cutoff dễ flaky.
- TTL chờ bằng Awaitility với deadline; tránh `Thread.sleep` chính xác 100ms rồi assert missing.
- Nếu test cần thay Redis server config/clock hoặc restart, container riêng phù hợp hơn.

### 14.3. Không `FLUSHDB`/`FLUSHALL` trên Redis shared

`FLUSHALL` xóa dữ liệu tất cả DBs của Redis instance, ảnh hưởng mọi tests. `FLUSHDB` cũng xóa toàn DB đang dùng. Chỉ dùng khi Redis instance thật sự **riêng của test** và không còn worker khác chạm vào. Khi share, xóa keys theo ownership.

## 15. WireMock: stub journal là shared mutable state

### 15.1. Những thứ có thể rò giữa tests

WireMock server có:

- Stub mappings.
- Request journal.
- Scenario state (`STARTED`/lần gọi thứ hai).
- Global/default response behavior.
- Port/address và extension configuration.

Một `wireMock.resetAll()` ở `@BeforeEach` của test A có thể xóa stub mà test B vừa dựng khi chạy song song. Vì vậy resetAll trên một server shared **không an toàn mặc định**.

### 15.2. Chọn scope thích hợp

| Trường hợp | Lựa chọn | Đánh đổi |
| --- | --- | --- |
| Tests tuần tự trong cùng class | WireMock server theo class + resetAll trước mỗi test | Startup ít, không parallel cùng server |
| Tests parallel, requests phân biệt được | Stub theo test-specific path/header/key; journal query/filter | Phải thiết kế matching tránh đè mappings |
| Tests cần stateful scenarios độc quyền | WireMock server riêng từng test/class hoặc lock | Tốn port/startup |
| Test reset toàn server | Scope độc quyền hoặc `@ResourceLock` mọi users trong JVM | Không bảo vệ cross-process shared server |
| Cần provider sandbox contract thật | Sandbox account/namespace riêng | Rate limits, quota, cleanup ngoài JVM |

### 15.3. Mẫu stub phân biệt bằng request ID

```java
UUID requestId = UUID.randomUUID();

provider.stubFor(post(urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(requestId.toString()))
    .willReturn(
        aResponse().withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"holdId":"HOLD-IT","state":"HELD"}
                """)));

// Gọi HTTP client thật qua dynamic WireMock base URL.
service.reserveWithProvider(requestId, courseId);

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(requestId.toString()))));
```

Đây là snippet minh họa cần `WireMockServer provider`, mapping dynamic URL/RestClient và các imports trong test. Nếu nhiều stubs trùng path nhưng khác header, matching phải đủ đặc hiệu; cleanup stub/journal phải tránh xóa requests của B. Nếu không thể làm an toàn, dùng server riêng hoặc serialize.

### 15.4. Dynamic port và context cache

Nếu mỗi test tạo WireMock server mới ở port động nhưng Spring RestClient bean trong cached context vẫn trỏ port cũ, request có thể bị `Connection refused` hoặc gửi nhầm instance. Thiết kế endpoint injection/context lifecycle nhất quán:

- Một WireMock server theo context/class và lifecycle cùng context.
- Hoặc context mới khi endpoint đổi (có chi phí).
- Hoặc client/provider adapter hỗ trợ endpoint scoped đúng cách (nếu hệ thống có contract này).

Đừng đổi `system property` toàn cục để cập nhật base URL cho một test song song rồi mong các beans đã khởi tạo tự đổi endpoint.

## 16. Scheduler, failpoints, singleton beans, filesystem và clock

### 16.1. Scheduler + background worker

Một test `POST 202` có thể khởi động worker async. Nếu `@AfterEach` xóa job row ngay sau HTTP 202, worker đang chạy có thể ghi lỗi vào row đã bị xóa.

Cần:

1. Tạo `jobId` unique.
2. Chờ terminal state hoặc dừng worker theo test contract.
3. Bảo đảm worker/futures đã hoàn tất hoặc được cancel an toàn.
4. Cleanup job, artifacts, outbox/consumer state theo FK.
5. Tránh reset global scheduler trong khi test khác cần nó.

Nếu test chủ động sửa scheduler/executor queue policy, hãy dùng context riêng hoặc test hook scoped.

### 16.2. Static mutable failpoint là hiểm họa với parallel

Sai:

```java
static volatile boolean failNextPayment = false;

@Test
void failureCase() {
    failNextPayment = true;
    // Nếu test khác cũng gọi payment cùng lúc,
    // không chắc ai sẽ nhận failure.
}
```

Một design tốt hơn gắn failpoint theo `requestId` hoặc `testRunId`:

```java
final ConcurrentMap<UUID, Boolean> injectedFailures =
    new ConcurrentHashMap<>();

void failNextFor(UUID requestId) {
    injectedFailures.put(requestId, true);
}

boolean shouldFail(UUID requestId) {
    return injectedFailures.remove(requestId) != null;
}
```

Ví dụ này chỉ minh họa ownership; cần cleanup map và TTL/deadline nếu request không bao giờ tới failpoint. Với side effects quan trọng, không để test hook static có thể ảnh hưởng application traffic ngoài test environment.

### 16.3. `Clock` thay vì đổi `TimeZone.setDefault`

Test expiration/scheduling nên dùng `Clock` được inject, điều khiển theo context/test fixture thay vì thay global OS/JVM time. Nếu singleton `Clock` mutable được chia sẻ giữa parallel tests, lại tạo xung đột: chọn context riêng, clock per-request hoặc serial tests theo policy.

Không sửa system default timezone trong nhiều parallel methods. Nếu bắt buộc kiểm legacy global behavior, restore trong `finally` và dùng lock/isolated execution trong JVM; cross-process vẫn cần kiểm shared external state.

### 16.4. File system và temporary resources

JUnit `@TempDir` có thể cung cấp thư mục tạm riêng theo test (theo cách cấu hình/lifecycle). Sử dụng đúng path fixture, không viết chung `/tmp/report.csv` hoặc output path cố định.

Nếu test gửi file lên S3-compatible storage, dùng bucket prefix/object key synthetic theo run, cleanup đúng prefix; không xóa toàn bucket nếu shared. Test file locks/disk quota/destructive operations có thể cần process/container riêng.
## 17. CI parallelism: nhiều lớp song song làm tăng áp lực tổng

### 17.1. Các tầng concurrency khác nhau

Trong một pipeline, concurrency không chỉ đến từ `@Execution(CONCURRENT)`:

```mermaid
flowchart TD
    A["CI pipeline"] --> B["Parallel CI jobs / shards"]
    B --> C["Gradle/Maven test forks (JVMs)"]
    C --> D["JUnit Jupiter parallel worker threads"]
    D --> E["HTTP clients / async workers per test"]
    E --> F["Spring server threads"]
    F --> G["Hikari JDBC connections"]
    G --> H[("PostgreSQL / Kafka / Redis")]
```

Nếu CI có hai Gradle forks, mỗi fork có bốn JUnit workers, mỗi test lại gửi hai HTTP requests gần đồng thời, ứng dụng có thể thấy **nhiều hơn tám** in-flight operations. Nhưng không thể suy một phép nhân duy nhất cho mọi pipeline: thread/client pools, queueing, JUnit scheduler, resource locks và blocking quyết định concurrency thực.

### 17.2. Gradle maxParallelForks và Jupiter workers

Ví dụ tham khảo:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
```

Và trong cấu hình Jupiter:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

Đây là **hai knobs độc lập**:

- `maxParallelForks=2` cho Gradle phép chạy tối đa hai test JVM forks.
- `fixed.parallelism=4` cấu hình parallelism của Jupiter trong từng JVM khi parallel enabled; nó không ấn định chính xác số HTTP/DB requests.
- Spring context cache thuộc một JVM, nên không được chia sẻ qua hai forks.
- Bean-managed PostgreSQL container trong mỗi context/fork cũng không tự thành một container toàn CI.
- Docker/host CPU/RAM và số DB connections có thể tăng mạnh khi thêm forks.

Nếu suite từ 3 phút rút xuống 2 phút nhưng fail lẻ vì connection starvation, chiến lược chưa tối ưu.

### 17.3. Đặt ngân sách cho shared resources

Một bảng ngân sách minh họa:

| Tài nguyên | Budget cần xem | Triệu chứng vượt ngưỡng |
| --- | --- | --- |
| Docker/CI host | Số containers cùng lúc, CPU, RAM, disk I/O | OOM, port/startup timeout |
| Spring contexts | Số context instances/cache misses | Startup kéo dài, nhiều pools |
| Hikari | Active/pending, connectionTimeout | Requests không lấy được connection |
| PostgreSQL | max connections, CPU, locks, WAL | Deadlock/timeout/slowness do test |
| Kafka | Topics/partitions/consumer groups, backlog | Metadata/rebalance lag |
| Redis | Memory/eviction/command latency | TTL tests bị nhiễu |
| WireMock | Stub count, journal entries, server threads | Matched requests sai, resource usage |
| Test executor | Workers, queue depth, scheduled tasks | Barrier starvation |
| CI artifact storage | Logs/traces/screenshots, retention | Quota/chi phí cao |

Đừng tăng Hikari maxPoolSize vô hạn để “chữa” mọi timeout: PostgreSQL còn giới hạn connections và mỗi connection tiêu tốn tài nguyên. Có thể hiệu quả hơn nếu giảm song song của classes nặng hoặc nhóm resource lifecycle hợp lý.

### 17.4. CI shards khác JUnit resource locks

Hai CI jobs chạy trên hai workers có thể:

- Có PostgreSQL containers độc lập, khi đó không tranh DB state.
- Cùng dùng một cloud/sandbox provider, khi đó tranh shared account/quota.
- Cùng dùng một Kafka/Redis staging cluster, khi đó cần namespace per job.
- Tạo UUID khác nhau nhưng cùng test username/email cố định ở external provider.

`@ResourceLock` hoặc `@Isolated` chỉ có hiệu lực trong Jupiter engine/JVM phù hợp, **không** khóa external provider account giữa CI jobs. Nếu dependency không hỗ trợ namespace, dùng provider account riêng/job hoặc điều phối cross-process có ownership rõ ràng.

### 17.5. Đừng nhầm tăng parallelism với giảm tổng công việc

Nếu mỗi test class khởi tạo PostgreSQL riêng, 10 classes chạy đồng thời không làm biến mất 10 lần migration/container startup; nó chỉ chồng công việc lên host. Dùng context/cache/fixtures phù hợp mới giảm **tổng** công việc, còn concurrency chỉ giảm wall-clock trong giới hạn tài nguyên.

## 18. Đo runtime và isolation bằng bằng chứng, không bằng cảm giác

### 18.1. Ba chỉ số chất lượng của suite

1. **Wall-clock duration:** pipeline thực chạy bao lâu, không chỉ tổng thời gian của methods.
2. **Resource cost:** CPU/RAM, container count, peak connections, Kafka/Redis resource use.
3. **Test reliability:** flaky failure rate, setup timeout, cross-test contamination, failure diagnosability.

Một bộ test 30 giây với rerun thường xuyên có thể kém hơn bộ 45 giây có failure đáng tin.

### 18.2. Cách đo một thay đổi

Thay đổi ví dụ: từ mỗi class một PostgreSQL container sang bean-managed container sống theo Spring context.

Để so A/B:

- Giữ số tests, fixture data, JDK, Docker/runtime, CI runner loại máy tương đương.
- Ghi số Spring context initializations, Testcontainers starts, migrations.
- Đo wall-clock **nhiều lần** nếu có thể, vì cold image pull/cache gây biến động.
- Ghi CPU/RAM peak, Hikari pending/acquisition metrics.
- Chạy lại với JUnit parallel bật và tắt để phát hiện shared-state bugs.
- Không chỉ đo p95 của API từ 1-2 integration tests; đây là tối ưu **test suite runtime**, không phải production benchmark.
- Kiểm test nào fail riêng nhưng pass khi chạy với class khác (hoặc ngược lại).

### 18.3. Phép thử “đảo thứ tự”

Nếu A/B độc lập, chạy:

```text
Sequence 1: A -> B
Sequence 2: B -> A
Sequence 3: A and B parallel
Sequence 4: A fails before cleanup; B still runs
```

Tùy test harness, case A fails trước cleanup có thể cần fault injection hoặc setup teardown simulation. Mục tiêu là phát hiện state ownership không rõ, **không** làm mọi CI PR phải chạy đủ mọi permutations. Với test suite đã nghi ngờ contamination, đây là một chiến lược điều tra hữu ích.

### 18.4. Ngưỡng tối ưu mang tính domain

Không có tỷ lệ “80% dùng chung container” áp dụng cho mọi module. Hãy phân loại:

- CRUD/HTTP transactional tests: ưu tiên fixture isolation + shared infra.
- Cross-service messaging: ưu tiên event namespace + consumer group/topic isolation.
- Destructive migration/failover: ưu tiên dedicated schema/container.
- Global mutable JVM behavior: ưu tiên refactor; tạm serial/isolated.
- Performance/soak: dedicated stable environment, không chạy cạnh các tests gây nhiễu.

Chỉ nâng scope cô lập khi evidence cho thấy lower scope không đủ hoặc rủi ro của hành động quá lớn.

## 19. Bảng quyết định theo loại bài kiểm

| Kịch bản | Có thể chia sẻ | Phải cô lập | Lý do |
| --- | --- | --- | --- |
| HTTP POST → PostgreSQL INSERT | Spring context, DB engine | course/request IDs, cleanup | Chỉ thay row-scoped state |
| Hai requests tranh suất cuối | Context, DB engine | Fixture course ID của test so với tests khác | Contention **bên trong** test là chủ đích |
| Flyway migration từ schema trống | Docker image/cache | Schema/database hoặc container | DDL thay shared schema |
| Migration rollback/destructive | Ít | DB/container riêng | Không ảnh hưởng CRUD tests |
| JPA cache/dirty bean test | DB nếu keys riêng | Context/bean state | DB cleanup không reset singleton |
| Kafka event producer contract | Broker nếu ổn định | Event IDs; group/topic namespace | Tránh đọc event của test khác |
| Kafka broker restart | Docker host có budget | Broker/container riêng | Restart phá tất cả consumers chung |
| Redis TTL | Redis process | Key prefix, TTL fixtures | Tránh key collisions |
| Redis FLUSHALL test | Không dùng shared instance | Redis riêng | Flush xóa toàn server |
| WireMock stateless endpoint | Server theo class | Request-specific stubs/headers | Không reset journal lẫn test |
| WireMock scenario resetAll | Không nên share parallel | Server riêng hoặc serial lock | Scenario/global state |
| OAuth provider sandbox | Network client | Account/tenant/credential test scoped | Không rate-limit/refresh-token overwrite |
| Scheduler claim row | DB engine | jobId, owner, lease state | Parallel workers chỉ tranh trong case cần |
| Static default timezone | Test JVM nếu serial | Test lock/process hoặc inject Clock | Global JVM state |
| File export | Filesystem root | TempDir/object prefix | Không ghi đè output |
| Hikari exhaustion test | App/DB chỉ khi scope kiểm soát | Pool config/context riêng hoặc serial | Có thể làm tests khác timeout |
| Performance/load test | Không dùng PR shared test env | Dedicated environment/workload | Không bị noisy neighbors |
| Multi-pod race | Shared DB **có chủ đích** | Separate app instances, unique business fixture | Kiểm cross-instance locking |

### 19.1. Decision tree

```mermaid
flowchart TD
    A["Test sẽ làm thay đổi resource gì?"] --> B{"Chỉ business rows/keys?"}
    B -->|Có| C["Unique IDs/namespace per test + scoped cleanup"]
    B -->|Không| D{"Thay đổi global config/schema/broker?"}
    D -->|Có| E["Dedicated context/schema/container/process"]
    D -->|Không| F["Map mutable Kafka/Redis/WireMock/job state"]
    F --> G{"Có namespace và cleanup đáng tin?"}
    G -->|Có| C
    G -->|Không| E
    C --> H{"Chạy song song có giữ invariant?"}
    H -->|Có| I["Share startup, run parallel within budget"]
    H -->|Không| J["Tìm shared key/lock; tăng isolation hoặc serial tạm thời"]
    E --> K["Chỉ trả startup cost cho nhóm test rủi ro"]
```

Cây quyết định là một **heuristic**, không thay phân tích contract. Ví dụ multi-pod race cố ý share database và contention row trong một scenario; tài nguyên đó không thể bị tách bằng một database mỗi participant nếu muốn kiểm DB coordination thật.

## 20. Debug một suite fail ngẫu nhiên khi parallel

| Triệu chứng | Khả năng cao | Kiểm tra / cải tiến |
| --- | --- | --- |
| Pass riêng, fail khi chạy cùng suite | Shared fixture/static state | Log synthetic IDs, kiểm global cleanup |
| DB row thiếu ngẫu nhiên | Test khác DELETE/TRUNCATE | Scope DELETE theo owner; không dùng TRUNCATE |
| Duplicate key violation | Fixed IDs/email/username | UUID per test; tenant namespace |
| HTTP 503/timeout ở setup | Nhiều contexts/containers/CPU thiếu | Giảm forks, container budget/readiness |
| `Connection refused` ở class sau | Context cache dùng DataSource trỏ stopped container | Align context/container lifecycle |
| Tất cả tests chậm sau thêm @DirtiesContext | Context cache misses | Chỉ dirty khi context bị mutate |
| Có event không phải của test | Shared Kafka topic và filter yếu | Filter eventId/aggregate, group/topic |
| Kafka poll timeout theo lịch | Consumer assignment/offset race | Poll readiness, correct offset |
| WireMock verification thấy 0/3 thay vì 1 | resetAll chéo hoặc client trỏ port cũ | Isolate server/journal, dynamic config lifecycle |
| Redis TTL test fail ở runner đông | Key collision/expiration timing | Key prefix, bounded polling |
| Job cleanup fail FK | Worker vẫn chạy hoặc xóa sai thứ tự | Wait terminal, child before parent |
| Deadlock chỉ khi bật parallel | Shared DB locks/global quota | Lock ordering, per-resource fixtures |
| Hikari pool exhaustion | Tests giữ tx/connection quá lâu | Không gate trong tx; budget pool/parallel |
| `@ResourceLock` không ngăn CI job khác | Lock chỉ trong Jupiter engine | Cross-process namespace/account |
| Same test fails on rerun | Cleanup thiếu/ reusable container state | Clean DB state, own IDs, lifecycle |
| Port conflicts | Hardcoded port giữa forks | Random port/dynamic endpoints |
| Test mock behavior rò qua methods | Shared mutable mocks/bean state | Reset đúng test hoặc context riêng |
| CI flaky nhưng local ổn | Noisy neighbor, OS scheduling, image cold start | Deadline hợp lý + root-cause evidence |

### 20.1. Log chẩn đoán có ích

```text
test=EnrollmentParallelIT.createOnlyAffectsItsOwnCourse
testRunId=<synthetic UUID>
courseId=<synthetic UUID>
requestId=<synthetic UUID>
springContextId=<safe context identifier>
postgresContainer=<test-owned container ID/redacted>
junitExecution=CONCURRENT
httpStatus=201
committedRemaining=0
committedEnrollmentRows=1
cleanupRows=1
result=PASS
```

Khi fail, ghi safe error category, SQLSTATE và last observed state. Không in database password, JWT, learner email thật hoặc provider bearer token. UUID synthetic nên dùng cho traces/logs theo policy, không thành metric label high-cardinality.

## 21. Bài tập thực hành: giảm startup nhưng giữ độc lập

### 21.1. Bối cảnh

Một team có 60 integration tests về Enrollment API:

- Mỗi test tạo PostgreSQL container + Spring context.
- Một số tests dùng `@Sql` xóa toàn bảng.
- 10 tests producer/consumer dùng chung Kafka topic.
- Nhiều tests gọi cùng WireMock server và resetAll trước mỗi test.
- CI chạy 2 forks × 4 JUnit workers.
- Gần đây tests hay fail vì mất dữ liệu hoặc không thấy Kafka event.

Yêu cầu: **giảm thời gian khởi tạo nhưng không làm giảm độ tin cậy của business assertions**.

### 21.2. Thiết kế lại theo ba nhóm

**Nhóm A — HTTP/PostgreSQL CRUD (ví dụ 40 tests):**

- Spring context/cache ổn định, container bean-managed theo context/class.
- Mỗi test có `courseId`, `requestId` riêng.
- Fixture committed trước HTTP, cleanup by IDs sau response.
- Không dùng `@Transactional` trên test để giả rollback server transactions.
- Không `TRUNCATE` các bảng dùng chung.
- Cho parallel methods nếu mọi mutable state trên đường test tách đúng.

**Nhóm B — Kafka/WireMock integration (ví dụ 15 tests):**

- Broker/server có thể shared theo class/suite nếu ownership rõ.
- Topic/group/event IDs theo namespace; xác minh consumer readiness.
- WireMock request-specific stubs hoặc server riêng cho stateful scenarios.
- Không resetAll giữa các tests chạy parallel trên cùng server.
- Đợi async effects/consumer commits trước cleanup.

**Nhóm C — Destructive migrations/failover (ví dụ 5 tests):**

- PostgreSQL/Kafka container hoặc schema riêng theo class/test.
- Spring context không reuse endpoint của container đã stop.
- Chạy serial hoặc CI job riêng theo budget.
- Cleanup/drop chỉ đúng tài nguyên nhóm C sở hữu.

### 21.3. Viết một phép đo chi phí

Giả sử mỗi PostgreSQL startup 4s, Spring context+migration 3s, mỗi test logic+fixture 0.2s (chỉ để minh họa). So sánh:

```text
Per-method fresh across 40 CRUD tests:
  40 × (4 + 3 + 0.2) = 288 seconds (sequential estimate)

Shared context/container for those 40 tests:
  4 + 3 + 40 × 0.2 = 15 seconds (sequential estimate)

Remaining 20 integration tests:
  isolation level chosen by risk, not forced shared
```

Sau khi thiết kế, đo **wall-clock CI thực**, context initializations, container starts, resource peaks và flaky rate. Không báo pipeline sẽ chạy đúng 15s vì mô hình không bao gồm Gradle startup/parallel scheduling/I/O.

### 21.4. Bài thực hành chi tiết

1. Liệt kê mọi mutable resource: DB tables/index/sequence, Kafka topic/group, Redis keys, WireMock stubs/journals, scheduler, static state, ports, filesystem.
2. Với từng test, đánh dấu resource **do test sở hữu**, resource share read-only và resource share mutable.
3. Thay fixed fixture IDs bằng UUID test-scoped; query theo ID, không `COUNT(*)` toàn table khi parallel.
4. Sửa `@Sql` cleanup để không xóa data của test khác hoặc tách schema cho script cần truncate.
5. Chuyển test CRUD sang bean-managed PostgreSQL Testcontainers + stable context khi phù hợp.
6. Tách tests phá schema/broker khỏi nhóm CRUD.
7. Cho JUnit parallel chỉ nhóm đã được audit; giữ classes destructive serial.
8. Với Kafka, cấp eventId và consumer group/topic namespace; kiểm broker event và DB consumer effect theo đúng scope.
9. Với WireMock, tách scenario state hoặc dùng request-specific stubs; không resetAll server shared giữa concurrent tests.
10. Với async, đợi terminal state trước khi dọn resource.
11. Chạy từng test riêng, đảo thứ tự và parallel để tìm contaminations.
12. Đo startup costs và failure rate; giữ hoặc điều chỉnh grouping dựa trên bằng chứng.

### 21.5. Oracle hoàn thành

| Điều kiện | Expected |
| --- | --- |
| A/B CRUD chạy cùng lúc | Cùng PASS, không thấy/xóa dữ liệu nhau |
| A trước B, B trước A | Outcome từng test không đổi |
| Một test lỗi trước assertions | Test khác không bị xóa fixture; cleanup/lifecycle rõ |
| Kafka producer test | Chỉ assert event theo eventId của nó |
| WireMock test | Journal/stub không bị reset bởi test khác |
| Migration destructive | Không ảnh hưởng DB của CRUD tests |
| Container/context lifecycle | Không DataSource trỏ port đã stop |
| Parallel load trong CI | Không OOM/connection starvation tự tạo |
| Runtime suite | Có số liệu so baseline |
| Flaky rate | Không tăng khi giảm startup |

### 21.6. Câu hỏi tự đánh giá

1. Vì sao container riêng không tự bảo đảm test độc lập?
2. Khác biệt giữa chia sẻ container và chia sẻ mutable fixture?
3. Khi nào unique `courseId` đủ, khi nào phải dùng database/schema riêng?
4. Vì sao `@DirtiesContext` không thay `DELETE` rows?
5. Spring TestContext cache hoạt động ở scope JVM hay toàn CI?
6. Static `@Container` của Jupiter extension có vòng đời gì?
7. Vì sao context cached có thể trỏ tới container đã stop?
8. Khi nào dùng Spring-managed `@Bean @ServiceConnection`?
9. Testcontainers Jupiter extension và JUnit parallel có những lưu ý gì?
10. Vì sao `@Container` non-static không tự cập nhật cached DataSource?
11. Vì sao `@Transactional` của JUnit không rollback HTTP server transaction?
12. Khi nào `@Sql TRUNCATE` nguy hiểm?
13. Tại sao per-test UUID không tự bảo vệ global quota row?
14. Kafka group riêng có ngăn nhìn thấy event của test khác không?
15. Khi nào topic per test đáng chi phí tạo/cleanup?
16. Vì sao `auto.offset.reset=latest` có thể bỏ lỡ event?
17. Redis `FLUSHALL` gây điều gì trên shared instance?
18. Vì sao WireMock `resetAll` không an toàn trên server dùng đồng thời?
19. `@ResourceLock` có hoạt động giữa hai Gradle forks không?
20. Khi nào nên đánh dấu `@Isolated` thay vì cấu hình parallel toàn suite?
21. Vì sao test scheduler phải đợi worker terminal trước cleanup?
22. Sự khác biệt giữa một concurrency integration test và load test?
23. Tăng `maxParallelForks` có luôn rút ngắn wall-clock không?
24. Những metrics nào xác nhận startup optimization có hiệu quả?
25. Khi test chạy parallel, vì sao report cần fixture ID và error category?
## 22. Checklist trước khi tối ưu khởi tạo và chạy parallel

### 22.1. Xác định mục tiêu và ranh giới

- [ ] Tôi phân biệt **giảm startup cost** với **chứng minh independence**.
- [ ] Test có mục tiêu business/integration rõ (HTTP, DB, messaging, external client).
- [ ] Tôi biết mỗi test thay đổi những state nào, không chỉ resource entity chính.
- [ ] Có owner cho từng state: row, topic, group, key, stub, file, context, port.
- [ ] Tôi nêu rõ scope resource theo test method, class, Spring context, JVM, CI job hay suite.
- [ ] Không tự giả định container riêng nghĩa là mọi external provider cũng riêng.
- [ ] Tests độc lập không dựa vào thứ tự `@Order` hoặc dữ liệu của class khác.

### 22.2. Spring TestContext và Testcontainers

- [ ] Context cache được dùng khi các tests có cấu hình tương đương và không mutate singleton state nguy hiểm.
- [ ] Tôi biết sự khác nhau giữa JUnit static `@Container` per-class và Spring-managed `@Bean @ServiceConnection` per-context.
- [ ] Container không bị stop trước khi cached ApplicationContext/DataSource còn được reuse.
- [ ] `@DirtiesContext` được dùng có lý do, không phủ toàn suite để xóa dữ liệu.
- [ ] Các dynamic endpoints/ports được inject đúng lifecycle.
- [ ] Testcontainers có readiness/migration trước HTTP requests.
- [ ] Nếu dùng Testcontainers Jupiter extension, tôi kiểm giới hạn parallel execution theo phiên bản đang dùng.
- [ ] Không bật reusable Testcontainers trong CI mà không có ownership/cleanup policy.
- [ ] Nếu cần per-method container, context/DataSource được tạo lại hoặc đổi đúng cơ chế; không chỉ đổi instance container.
- [ ] JVM forks/CI jobs khác nhau không bị giả định có chung Spring context cache.

### 22.3. Database, transaction, fixture

- [ ] Mỗi test dùng synthetic UUID/tenant/course/requestId riêng.
- [ ] `@BeforeEach` setup fixture đã commit khi HTTP server cần đọc nó.
- [ ] `@AfterEach` cleanup theo owner, child-before-parent; không `DELETE` toàn bảng.
- [ ] Không `TRUNCATE CASCADE` trên shared schema.
- [ ] `@Sql` scripts có transaction mode, ID ownership và isolation phù hợp.
- [ ] `@Transactional` trên JUnit method không bị dùng như cơ chế rollback server thread/worker.
- [ ] Query assertions đọc committed state, không chỉ JPA first-level cache.
- [ ] Atomicity/unique constraints/version guard đúng với business invariant.
- [ ] Các shared row lock/global quota/sequences được xác định.
- [ ] Migration destructive chạy trong schema/container mà test sở hữu riêng.
- [ ] Test không xóa fixture khi async worker/HTTP futures chưa kết thúc.
- [ ] Rollback DB không được suy là đã rollback Kafka/Redis/provider side effects.

### 22.4. Kafka, Redis, WireMock, scheduler

- [ ] Topic/group/eventId/aggregateId của Kafka được namespace và filter đủ.
- [ ] Consumer assignment/offset policy bảo đảm quan sát đúng event.
- [ ] Không dừng/xóa broker/topic dùng chung trong test khác.
- [ ] Consumer idempotency và outbox được assert theo logical effect, không chỉ một method call.
- [ ] Redis keys có prefix per test/run và TTL hợp lý; không `FLUSHALL` shared instance.
- [ ] WireMock server/journal/scenarios không bị `resetAll` bởi concurrent test khác.
- [ ] Outbound HTTP client trỏ đúng dynamic endpoint thuộc current context.
- [ ] External sandbox account/credential có namespace/quota/cleanup riêng nếu dùng.
- [ ] Scheduler/failpoint keyed theo job/requestId, không static global boolean dùng chung.
- [ ] Async tasks được kết thúc trước khi cleanup hoặc context teardown.
- [ ] Temp files/bucket objects có path/prefix riêng, không overwrite shared output.
- [ ] Clock/timezone được inject/cô lập, không thay global JVM state khi parallel.

### 22.5. JUnit parallel và CI budget

- [ ] Parallel Jupiter execution đã được bật trước khi dựa vào `@Execution(CONCURRENT)`.
- [ ] JUnit instance lifecycle `PER_METHOD`/`PER_CLASS` được hiểu rõ với mutable fields.
- [ ] `@ResourceLock`/`@Isolated` chỉ được dùng ở phạm vi Jupiter/JVM mà chúng bảo vệ.
- [ ] Các CI forks/runners có independent naming/ownership đối với external resources shared.
- [ ] Tôi đo cả context/container startup, wall-clock và resource peaks.
- [ ] Parallelism không làm Hikari/PostgreSQL/Kafka/Docker starvation.
- [ ] Các tests destructive/chaos/stress được tách khỏi CRUD shared-DB tests.
- [ ] Không tăng timeout vô hạn để che shared-state contamination.
- [ ] Chạy thử test riêng, đảo thứ tự, rồi parallel để phát hiện hidden dependency.
- [ ] Khi test fail, CI report có synthetic IDs, source, expected/actual và safe error category.
- [ ] Không lộ bearer token, password, API key, session cookie hoặc PII trong diagnostics.
- [ ] Tôi so runtime **và** flaky rate trước/sau tối ưu.
- [ ] Tôi có thể nói rõ boundaries nào đã được cô lập và boundaries nào vẫn shared.

## 23. Ghi nhớ

**Cân bằng chi phí khởi tạo với mức độ độc lập** không có nghĩa chọn giữa “mỗi test một container” và “mọi test chung một database” theo cảm tính. Hãy tách **vòng đời hạ tầng tốn kém** khỏi **dữ liệu và trạng thái có thể biến đổi**: tận dụng Spring TestContext cache và container Spring-managed khi phù hợp, nhưng sinh business IDs/fixtures riêng, query theo owner và cleanup đúng scope; dùng context, schema, container hoặc process riêng cho các thao tác phá trạng thái không thể cô lập.

Chạy `@Execution(CONCURRENT)` có thể giảm wall-clock, song song nhiều JUnit methods **không** tự chứng minh một race cụ thể hay throughput production. Cần hiểu giới hạn Spring context/container lifecycle, JUnit forks, Hikari connections, Kafka offsets, Redis keys và WireMock scenarios. Khi thêm parallelism, hãy đo **chi phí và độ tin cậy cùng lúc**: startup giảm nhưng flakiness tăng thì chưa phải tối ưu tốt. Một bộ integration tests đúng đắn là bộ có thể chạy **riêng lẻ, đảo thứ tự hoặc song song trong mức được công bố**, vẫn đưa ra cùng kết luận nghiệp vụ và để lại đủ bằng chứng chẩn đoán trong CI.








