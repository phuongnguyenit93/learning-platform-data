# Tách lỗi đồng thời của sản phẩm khỏi lỗi chia sẻ fixture

## 1. Vì sao bài test chạy song song thất bại chưa đủ để kết luận sản phẩm có race condition?

Một nền tảng học tập cho phép hai yêu cầu cùng ghi danh một học viên vào một khóa học. Theo hợp đồng nghiệp vụ, cặp `(tenantId, studentId, courseId)` chỉ được ghi danh **một lần**. Khi hai request đến đồng thời, sản phẩm cần xử lý cạnh tranh ghi một cách nhất quán: có một bản ghi enrollment, một tín hiệu outbox duy nhất cho sự kiện ghi danh, và phản hồi phù hợp với policy về idempotency hoặc conflict.

Trong CI, bài integration test có thể thất bại ở tình huống này vì **hai nguyên nhân rất khác nhau**:

- **Lỗi đồng thời thực của sản phẩm:** hai transaction cùng đọc trạng thái “chưa ghi danh”, đều cố tạo row; thiếu unique constraint, locking hoặc xử lý conflict nên tạo hai row hoặc hai event.
- **Lỗi chia sẻ fixture của bộ test:** test A và test B vô tình dùng cùng `studentId`/`courseId`, cùng idempotency key, cùng Kafka group ID, cùng tệp xuất báo cáo hoặc cùng mock server; phép thử này làm thay đổi điều kiện tiền đề của phép thử kia.

Ngoài ra còn có **lỗi tài nguyên/lifecycle trong test harness**, ví dụ container ngừng khi Spring context còn giữ kết nối, thread pool chưa shutdown, consumer chưa sẵn sàng hoặc một test xóa dữ liệu chung lúc test khác đang dùng.

Ba nhóm lỗi này cần cách sửa khác nhau. Tắt chạy song song có thể khiến suite xanh nhưng không chứng minh logic sản phẩm an toàn; thêm locking vào ứng dụng cũng không sửa được fixture trùng của test. Mục đích bài học là phân biệt chúng bằng chứng cứ.

Bài thuộc chương **Đồng thời và tài nguyên** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn **thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài**, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **race trong ứng dụng**, **xung đột fixture giữa tests** và **lỗi chia sẻ infrastructure/test context**.
2. Thiết kế phép thử một invariant nghiệp vụ với nhiều request đồng thời nhưng cùng một fixture có chủ đích.
3. Thiết kế các test độc lập chạy song song trên fixture **khác nhau**, có namespace và lifecycle rõ ràng.
4. Dùng JUnit 5, Spring Boot, Testcontainers, database transaction, latch/barrier và oracle sau commit để kiểm tra đúng ranh giới.
5. Chứng minh lỗi bằng request ID, SQL row/constraint, transaction timing, outbox event và broker observations.
6. Biết khi nào sử dụng `@ResourceLock`, `@Execution`, `@TempDir`, unique keys và container-per-context; nhận ra giới hạn của từng công cụ.
7. Tạo quy trình triage có đối chứng để tìm đúng nguyên nhân thay vì “chữa” flaky bằng `sleep`, tăng timeout hoặc tắt toàn bộ parallelism.

## 2. Hai trục độc lập: concurrency của sản phẩm và parallelism của suite

Có thể có bốn tổ hợp sau:

| Request trong cùng bài test | Các bài test chạy cùng lúc | Mục tiêu |
| --- | --- | --- |
| Tuần tự | Tuần tự | Kiểm tra hành vi cơ sở |
| **Đồng thời** | Tuần tự | Tái hiện race trong sản phẩm mà không bị test khác can thiệp |
| Tuần tự | **Song song** | Phát hiện fixture/resource bị chia sẻ ngoài ý muốn |
| **Đồng thời** | **Song song** | Kiểm tra cả hai lớp sau khi từng lớp đã ổn định độc lập |

JUnit parallel execution chạy **nhiều test methods/classes** là một chuyện. Test tự tạo hai HTTP requests trong cùng một method bằng executor là chuyện khác. Có thể bật loại này mà tắt loại kia.

Ví dụ test `enrollTwiceConcurrently` tự tạo hai request dùng **cùng** `studentId` và `courseId` là intentional collision để thử invariant sản phẩm. Hai bài test `enrollStudentA` và `enrollStudentB` vô tình dùng cùng `studentId=42` là unintended fixture collision.

**Câu hỏi đầu tiên khi thấy “race”:** hai tác nhân nào đang cạnh tranh, và chúng có được *chủ đích* dùng chung dữ liệu đó theo đề bài hay không?

### Ba lớp sở hữu cần ghi rõ

| Lớp | Ví dụ chủ sở hữu | Phạm vi an toàn |
| --- | --- | --- |
| Business resource | Enrollment theo tenant + student + course | Nhiều request nghiệp vụ có thể cạnh tranh có chủ đích |
| Test fixture | Student, course, tenant, job và event IDs của một test | Không test khác nào được sửa/xóa |
| Infrastructure | DB container, Spring context, Kafka topic, WireMock server, thread pool | Chia sẻ chỉ khi vòng đời và thao tác reset/cleanup được phối hợp |

Đừng đánh đồng “DB container dùng chung” với “fixture dùng chung”. Một PostgreSQLContainer có thể phục vụ nhiều test song song nếu row IDs, schema, transaction và cleanup được thiết kế phù hợp. Ngược lại, ngay cả hai DB container riêng cũng không giải quyết việc một test có hai request cạnh tranh nhau sai ở logic sản phẩm.

## 3. Dấu hiệu ban đầu và các giả thuyết đối nghịch

| Triệu chứng | Nghi ngờ race sản phẩm | Nghi ngờ xung đột fixture/harness |
| --- | --- | --- |
| Hai row ghi danh giống nhau sau hai request đồng thời | Thiếu unique constraint, check-then-insert race | Hai test cùng fixture có thể làm số đếm sai |
| `DuplicateKeyException` chỉ khi chạy suite | Nhiều request nghiệp vụ trùng hợp lệ cần xử lý | `studentId` hoặc cleanup bị dùng chung |
| Lúc chạy riêng xanh, chạy song song đỏ | Race do timing hoặc tải làm lộ lỗi | Fixture/shared state, context cache, stub reset chéo |
| Test kiểm tra tổng `count()` thất bại | Hai request trong một test tạo duplicate | Row của bài test khác làm count tăng |
| API của test A trả 503 bất ngờ | Circuit breaker hoặc service có lỗi đồng thời | Test B đổi stub WireMock/proxy trên endpoint chung |
| Consumer không nhận message | Concurrency/rebalance hoặc backpressure thực | Hai tests dùng cùng Kafka group/queue hoặc consumer chưa ready |
| File export biến mất | Race ghi/xóa file trong sản phẩm | `@AfterEach` của test khác xóa thư mục chung |
| Test timeout trên CI | Deadlock/contention trong code sản phẩm | Container/connection pool/CPU bị nhiều test chia sẻ quá mức |

Mỗi triệu chứng chỉ tạo **giả thuyết**, chưa phải kết luận. Cần thu thập xem các tác nhân đã làm gì, đang tranh chấp tài nguyên nào và invariant nào bị vi phạm.

## 4. Vẽ ranh giới cạnh tranh trước khi thử

```mermaid
flowchart TD
    S["Test method A"] --> F1["Fixture A: tenant, student, course, operationId"]
    S2["Test method B"] --> F2["Fixture B: tenant, student, course, operationId"]
    F1 --> R1["Request A1"]
    F1 --> R2["Request A2"]
    F2 --> R3["Request B1"]
    R1 --> API["Ứng dụng thật"]
    R2 --> API
    R3 --> API
    API --> DB[("PostgreSQL")]
    API --> O[("Outbox / broker")]
    A{"Hai requests nào chủ đích trùng key?"} -.-> R1
    A -.-> R2
```

Trong sơ đồ, **A1 và A2** cố ý dùng cùng business key để test idempotency hoặc unique constraint. **B1** mang fixture khác nên tuyệt đối không tham gia cùng bản ghi, không làm thay đổi kết quả đếm của A.

Đường cạnh tranh cần được xác định đầy đủ:

- **Đối tượng:** khóa `(tenant, student, course)` hay phiên bản row?
- **Điểm đọc:** kiểm tra tồn tại, đọc stock/seat quota, đọc trạng thái job?
- **Điểm ghi:** INSERT, UPDATE, outbox INSERT, publish message hay ghi object?
- **Ranh giới transaction:** mỗi HTTP request dùng transaction nào, commit khi nào?
- **Độ trễ:** callback/retry/message có thể chạy sau khi request trả về không?
- **Oracle:** một bản ghi hay hai, phản hồi 201/200/409, version tăng mấy lần, sự kiện mấy lần?

Nếu không viết rõ invariant, test có thể thấy hai response 201 và “thành công” nhưng không biết liệu việc tạo hai bản ghi là được phép hay là lỗi.

## 5. Phân biệt một bài concurrency test với một suite isolation test

**Test concurrency của sản phẩm** có thể sử dụng một fixture chung *bên trong duy nhất test đó*:

```text
testId = T-A
tenantId = tenant-T-A
studentId = student-T-A
courseId = course-T-A

request 1 -> enroll(tenant-T-A, student-T-A, course-T-A)
request 2 -> enroll(tenant-T-A, student-T-A, course-T-A)
```

**Test isolation của suite** cấp fixture riêng cho từng test:

```text
test T-A: tenant-T-A / student-T-A / course-T-A / job-T-A
test T-B: tenant-T-B / student-T-B / course-T-B / job-T-B
```

Nên có một test chỉ chạy concurrency **nội bộ** để chứng minh sản phẩm và một test chạy **nhiều test methods/classes** để kiểm tra cô lập fixture. Kết hợp cả hai ngay từ đầu khiến bằng chứng khó quy trách nhiệm.

### Quy tắc đặt tên dữ liệu

Dùng UUID/ULID hoặc API cấp phát nguyên tử để tạo giá trị riêng. Không dựa duy nhất vào tên class, timestamp độ phân giải giây, số thứ tự hardcode hoặc `Thread.currentThread().getId()`. Thread ID có thể được tái sử dụng, còn một test có thể chạy ở nhiều workers/processes.

```java
import java.util.UUID;

String testId = UUID.randomUUID().toString();
String tenantId = "tenant-" + testId;
String studentId = "student-" + testId;
String courseId = "course-" + testId;
String operationId = "enroll-" + testId;
```

Nếu ID được lưu trong bảng có giới hạn độ dài, hãy chọn format phù hợp schema. Nhiều loại ID duy nhất phải được liên kết với nhau bằng `testId`/correlation ID để dễ điều tra.

## 6. Các nguồn fixture ẩn thường gây xung đột

Fixture không chỉ là row do `@BeforeEach` tạo ra. Một số trạng thái tồn tại lâu hơn test method:

| Nguồn | Vì sao dễ chia sẻ ngoài ý muốn | Cách kiểm soát |
| --- | --- | --- |
| `static` mutable collection/counter | JVM lưu chung qua methods/classes | Tránh global mutable state; scope theo test |
| Spring singleton bean | Context cache tái dùng bean giữa tests | Không chứa test-specific state; reset theo owner khi phù hợp |
| PostgreSQL rows/sequence | Nhiều tests cùng schema/database | Business IDs riêng; query/cleanup theo ID |
| `@Sql` cố định | Insert cùng primary key mỗi test | Dùng fixture builder unique hoặc isolated schema |
| JPA second-level cache | Context/EntityManager giữ state cũ | Query đúng transaction, flush/clear khi cần |
| WireMock stubs/scenarios | `resetAll` ảnh hưởng cả server | Server riêng hoặc khóa test resource |
| Kafka topic/group offsets | Consumer cùng group chia partitions | Group ID/namespace riêng theo suite/test |
| RabbitMQ queue | Competing consumers cùng queue chia message | Queue/binding riêng nếu cần subscriber độc lập |
| Tệp tạm | Filename cố định, cleanup chéo | `@TempDir` hoặc operation directory riêng |
| Object storage | Cùng bucket/prefix/key | Prefix riêng theo test/run |
| Redis/cache | Key không kèm tenant/test namespace | Unique cache key và TTL/cleanup phù hợp |
| Executor/background task | Task trước chưa xong khi test sau bắt đầu | Chờ completion, đóng task theo lifecycle |
| Circuit breaker registry | State OPEN từ test khác | Registry/instance riêng hoặc reset theo ownership |

**Một shared resource có thể hợp lệ.** Vấn đề là liệu test có thực hiện thao tác **mutation, reset, destroy hoặc cleanup** trên phần state mà test khác cũng sở hữu không.

## 7. Kiểm soát JUnit parallel execution: biết đúng cấp đang chạy

JUnit Jupiter có thể thực thi các test ở nhiều thread khi được bật cấu hình. Ví dụ cho phép concurrent execution:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

Cấu hình này thay đổi cách các test được sắp lịch, **không tự động cô lập fixture**. Trong JVM, annotations có thể tinh chỉnh phạm vi:

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@Execution(ExecutionMode.SAME_THREAD)
class SharedFixtureLegacyIT {
    // Chỉ dùng tạm khi chưa thể tách state.
}

@ResourceLock(value = "legacy-broker-admin",
              mode = ResourceAccessMode.READ_WRITE)
class BrokerAdminMutatingIT {
    // Khóa tài nguyên có tên trong phạm vi JUnit engine tương ứng.
}
```

**Giới hạn của `@ResourceLock`:** đây là cơ chế phối hợp các test trong phạm vi JUnit launcher/engine phù hợp. Nó **không** phải distributed lock giữa hai Gradle test workers, hai JVMs, hai CI jobs hoặc một application deployment khác. Khi có nhiều process, cần tài nguyên riêng, lock liên tiến trình thực sự nếu bắt buộc, hoặc tổ chức job không dùng chung state.

`@Execution(SAME_THREAD)` của một class cũng không đảm bảo class đó không chồng lấp với các classes khác nếu chúng dùng chung dependency. Khóa đúng resource hoặc tránh chia sẻ fixture từ đầu.

### Vì sao không tắt tất cả parallelism?

Chạy tuần tự có ích **để khoanh vùng chẩn đoán**. Nhưng nếu sau đó chỉ giữ `parallel.enabled=false` mà không tìm nguồn dữ liệu chung, nguy cơ còn xuất hiện ở Gradle forks, CI shards, nhiều application instances và production. Tránh dùng việc tắt song song như bằng chứng sản phẩm đã hết race.

## 8. @TestInstance và thứ tự test ảnh hưởng fixture như thế nào?

JUnit Jupiter mặc định thường tạo test instance riêng cho mỗi method. Nếu chọn `@TestInstance(PER_CLASS)`, các methods chia sẻ instance field; với concurrency, mutable field có thể bị ghi đè.

```java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ExampleIT {
    // Nếu giữ field currentStudentId rồi thay giữa tests,
    // test khác có thể đọc nhầm giá trị.
}
```

`@BeforeEach` không nên gán cùng một file path, cùng business ID hoặc thay system properties toàn JVM rồi mong tests không overlap. Thứ tự `@Order` chỉ sắp xếp thứ tự mong muốn; nó không làm các tests trở nên độc lập.

Với mỗi test, ưu tiên fixture dạng biến local, immutable record, factory cấp phát ID riêng và phương thức cleanup nhận chính xác scope của fixture đã tạo.

## 9. Spring TestContext cache và tính tồn tại của bean

Spring TestContext có thể cache `ApplicationContext` giữa classes dùng cùng cấu hình. Cùng context nghĩa là cùng singleton beans, connection pools, async executors, HTTP clients, Kafka listeners và một số registry.

Điểm cần kiểm tra:

1. **Service bean có giữ mutable state theo request/test không?** Nếu có, đó có thể là bug sản phẩm khi service là singleton.
2. **Một test có thay đổi bean/stub dùng chung không?** Nếu có, đó có thể là harness interference.
3. **Static Testcontainers đã stop nhưng cached context vẫn trỏ vào cổng cũ?** Nếu có, đó là lifecycle mismatch.
4. **Container và context cùng sống đủ lâu không?** Một container per-class kèm cached context cho class sau có thể gây connection refused.
5. **`@DirtiesContext` được dùng đúng lúc không?** Annotation giúp bỏ cached context nhưng có chi phí startup và không tự xóa row/topic/bucket bên ngoài.

Khi quyết định giữ một context cho nhiều tests, cấu hình connection/container và listener lifecycle phải nhất quán. Nếu mỗi class sở hữu infrastructure riêng, cần đảm bảo context cũng được quản lý theo lifetime đó.

## 10. Thiết kế integration test race với HTTP và database thật

Phần thực hành xuyên suốt dùng quy tắc: **một học viên không thể có hơn một enrollment cho cùng khóa học trong cùng tenant**.

Hợp đồng API minh họa:

- `POST /enrollments` với body `tenantId, studentId, courseId` và header `Idempotency-Key`.
- Khi hai request dùng cùng idempotency key đồng thời, ứng dụng trả hai phản hồi phù hợp policy replay: ví dụ một `201 Created` và một `200 OK`, hoặc một `409 Conflict` nếu contract quy định xung đột đang xử lý.
- Database cuối cùng có **đúng một** enrollment với business key.
- Outbox có **đúng một** event thành công cho enrollment, bất kể số attempts.
- Nếu ứng dụng chỉ hỗ trợ conflict, test phải chấp nhận status đã công bố nhưng tuyệt đối không chấp nhận tạo hai row.

Cơ chế phòng vệ thường gồm unique constraint ở database:

```sql
CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    student_id VARCHAR(80) NOT NULL,
    course_id VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uk_enrollment_business
        UNIQUE (tenant_id, student_id, course_id)
);
```

**Unique constraint là tuyến phòng vệ cuối.** Nếu hai transactions cùng thấy “không tồn tại”, chỉ pre-check bằng `SELECT` là không đủ. Application cần xử lý exception/duplicate theo hợp đồng API, đồng thời đảm bảo event/outbox không bị nhân đôi.

### Hai kiểu cạnh tranh cần test riêng

| Kiểu | Hai requests | Oracle |
| --- | --- | --- |
| Duplicate request | Cùng business key **và cùng idempotency key** | Một effect, replay/conflict đúng policy |
| Hai yêu cầu độc lập tranh cùng resource | Cùng business key, **khác request/idempotency key** | Một winner hoặc một conflict theo hợp đồng; không tạo duplicate |
| Cùng user đăng ký hai khóa học | Cùng student, khác course | Cả hai thành công; không bị khóa hoặc fixture trùng sai |
| Hai tenants có cùng ID nghiệp vụ nội bộ | Cùng student/course string, khác tenant | Không đụng business key nếu uniqueness có tenant |

Không dùng một test chung để thay thế tất cả. Idempotency của request và uniqueness của business resource là hai chính sách có thể liên quan nhưng không đồng nhất.

## 11. Ví dụ JUnit: cho hai HTTP requests khởi phát gần đồng thời

Ví dụ sau dựa trên Spring Boot 3.x, Java 17+, JUnit Jupiter, `TestRestTemplate` và các kiểu ứng dụng minh họa `EnrollmentRepository`, `OutboxRepository`, `EnrollmentRequest`, `EnrollmentResponse`. Hệ thống của người học cần có endpoint `POST /enrollments` và hai repositories tương ứng. Đây là **khung integration test**, được tích hợp vào application thực tế trước khi chạy.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class EnrollmentConcurrentIT {

    @Autowired TestRestTemplate http;
    @Autowired EnrollmentRepository enrollmentRepository;
    @Autowired OutboxRepository outboxRepository;

    @Test
    void twoDuplicateRequestsCauseExactlyOneBusinessEffect()
            throws Exception {
        String suffix = UUID.randomUUID().toString();
        String tenantId = "tenant-" + suffix;
        String studentId = "student-" + suffix;
        String courseId = "course-" + suffix;
        String idempotencyKey = "request-" + suffix;

        // Fixture tenant/student/course đã được tạo và COMMIT
        // trong setup ứng dụng (không dùng test-managed rollback).
        createCommittedFixture(tenantId, studentId, courseId);

        var body = new EnrollmentRequest(
                tenantId, studentId, courseId);

        var executor = Executors.newFixedThreadPool(2);
        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);

        Callable<ResponseEntity<EnrollmentResponse>> call = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }

            var headers = new HttpHeaders();
            headers.set("Idempotency-Key", idempotencyKey);
            return http.exchange("/enrollments", HttpMethod.POST,
                    new HttpEntity<>(body, headers),
                    EnrollmentResponse.class);
        };

        try {
            Future<ResponseEntity<EnrollmentResponse>> first =
                    executor.submit(call);
            Future<ResponseEntity<EnrollmentResponse>> second =
                    executor.submit(call);

            assertTrue(ready.await(5, TimeUnit.SECONDS),
                    "Both workers must reach the start gate");
            start.countDown();

            var result1 = first.get(10, TimeUnit.SECONDS);
            var result2 = second.get(10, TimeUnit.SECONDS);

            // Ví dụ hợp đồng chấp nhận 200/201 cho replay.
            Set<Integer> accepted = Set.of(200, 201);
            assertTrue(accepted.contains(result1.getStatusCode().value()));
            assertTrue(accepted.contains(result2.getStatusCode().value()));

            // Query qua repository sau khi requests đã hoàn thành.
            assertEquals(1, enrollmentRepository.countByTenantIdAndStudentIdAndCourseId(
                    tenantId, studentId, courseId));
            assertEquals(1, outboxRepository.countEnrollmentCreatedFor(
                    tenantId, studentId, courseId));
        } finally {
            start.countDown(); // tránh worker mắc kẹt nếu precondition fail
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
            cleanupCommittedFixture(tenantId, studentId, courseId);
        }
    }
}
```

**Cách đọc ví dụ:**

- `createCommittedFixture` và `cleanupCommittedFixture` là helper của dự án minh họa, cần được triển khai bằng transaction ứng dụng phù hợp; không có sẵn trong Spring.
- Hai callable dùng chung `body` và `idempotencyKey` **có chủ đích trong cùng test**; điều này khác với việc hai test methods dùng chung fixture.
- `CountDownLatch` giúp hai client threads bắt đầu gần nhau. Nó **không đảm bảo** hai database transactions cùng đi tới đúng điểm đọc/ghi; muốn tái hiện race theo lịch chắc chắn cần synchronization seam hẹp ở service, ở proxy hoặc trong DB test.
- Future có timeout ngăn CI treo vô hạn và giúp truy vết deadlock; timeout này là timeout **của test harness**, không thay cho client/server timeout.
- `Set.of(200, 201)` chỉ đúng với hợp đồng replay đã chọn. Nếu API công bố `409` cho request trùng, sửa oracle cho đúng contract.
- Method test **không** đặt `@Transactional` vì request xử lý ở server thread/transaction riêng; rollback trên test thread sẽ không tự undo side effect.
- Cleanup phải chờ worker hoàn tất; không dọn tenant/student/course khi request còn đang dùng.

Để dùng code này như test thực tế, cần thêm validation request/response và dữ liệu fixture hợp lệ theo schema/domain. Nên đảm bảo assertion cleanup không che mất lỗi nghiệp vụ gốc khi có nhiều exception, ví dụ dùng extension/lifecycle chuyên trách hoặc ghi nhận các lỗi phụ.

## 12. Làm sao chứng minh có giao thoa tại điểm cần kiểm tra?

Một `start.countDown()` đồng thời chỉ tạo cơ hội race; scheduler có thể thực thi request A xong trước khi B chạm database. Nếu test pass, kết luận đúng là “trong lần chạy này chưa quan sát thấy vi phạm”, không phải “mọi interleaving đều an toàn”.

Các lựa chọn tăng tính xác định:

1. **Test synchronization seam:** hook chỉ kích hoạt dưới test profile, đặt ngay sau bước đọc “enrollment chưa có” và trước bước ghi; hai request cùng đến barrier rồi tiếp tục. Không đổi business decision, chỉ điều khiển lịch thực thi.
2. **Database locking orchestration:** dùng các transaction hoặc latch được điều phối để giữ khóa/commit, phù hợp khi mục tiêu là isolation/locking.
3. **Repeated stress:** chạy nhiều attempts/batches với dữ liệu mới, tìm rare interleavings; tốt cho phát hiện nhưng không thay test xác định.
4. **Model-based/property testing:** tạo sequences cạnh tranh và kiểm tra invariant ở nhiều lịch; cần log để tái hiện seed.

### Lưu ý khi thêm barrier vào code test

Nếu đặt barrier **bên trong một transaction giữ row lock**, request thứ hai có thể bị chặn trước khi đến barrier, dẫn tới deadlock do chính test tạo ra. Hãy đặt seam ở vị trí được chọn dựa trên điểm muốn kiểm tra, có timeout ngắn, và bảo đảm release trong `finally`. Không deploy test hook vào production path nếu nó có thể làm thay đổi security hoặc behavior.

Ví dụ khái niệm:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL
    participant Gate as Test barrier

    A->>DB: SELECT enrollment (chưa có)
    B->>DB: SELECT enrollment (chưa có)
    A->>Gate: Đến injection point
    B->>Gate: Đến injection point
    Gate-->>A: Release
    Gate-->>B: Release
    A->>DB: INSERT / commit
    B->>DB: INSERT / conflict
    Note over DB: Invariant: chỉ 1 enrollment, 1 outbox
```

Một hệ thống dùng constraint/transaction đúng vẫn có thể khiến một request nhận conflict, tùy hợp đồng. Assertion phải xem **cả response và final committed state**.

## 13. Oracle quan trọng nhất: bất biến nghiệp vụ sau commit

Với cuộc đua hai enrollment, test có ít nhất bốn oracle:

1. **Response:** HTTP status/body đúng cho từng caller, không có lỗi 500 không được xử lý.
2. **Database:** có đúng một row cho business key, không có duplicate hoặc dữ liệu bị lost update.
3. **Outbox/messaging:** đúng một logical event cho operation nếu contract đòi hỏi một; duplicate delivery có thể xảy ra nhưng consumer cần idempotent.
4. **Audit/trace:** đủ request IDs để phân biệt hai callers và thứ tự transaction khi failure xảy ra.

Một test chỉ assert `repository.count() == 1` có thể sai vì repository đang chứa dữ liệu của test khác. Luôn lọc `tenantId`, `studentId`, `courseId` hoặc `operationId` riêng.

Ví dụ SQL oracle:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM outbox_events
WHERE tenant_id = :tenant_id
  AND event_type = 'EnrollmentCreated'
  AND aggregate_id = :enrollment_id;
```

Phụ thuộc schema thực tế, `outbox_events` có thể lưu event ID khác với aggregate ID; cần query đúng contract. **Outbox row một lần** không đảm bảo Kafka consumer nhận chính xác một lần: broker có thể giao lại message. Với semantics at-least-once, assert hiệu ứng cuối/idempotency chứ không yêu cầu broker giao duy nhất một physical delivery nếu sản phẩm không cam kết.

## 14. Transaction của test thread không bao phủ request thread

Một bẫy phổ biến:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class BadConcurrentIT {
    @Test
    void test() {
        // Fixture INSERT trong test-managed transaction chưa commit.
        // HTTP request chạy transaction ở server thread khác.
        // Server có thể không thấy fixture.
    }
}
```

Khi test class dùng `@Transactional`, transaction của method test thuộc thread đang thực thi test. HTTP requests đi qua web server thread và transaction riêng; chúng không “kế thừa” transaction test. Vì vậy:

- Fixture cần thiết cho server phải **được commit trước khi gửi request**.
- Query sau HTTP cần dùng transaction/connection nhìn thấy commit.
- Rollback tự động của test không thu hồi side effect đã commit ở server threads.
- Cleanup phải theo ID fixture và transaction phù hợp, hoặc dùng database/schema riêng cho test.
- Nếu dùng executor gọi service trực tiếp, mỗi task cũng cần transaction đúng qua Spring proxy; đừng truyền `EntityManager`/JDBC connection không thread-safe giữa các tasks.

Test có thể fail bằng `EntityNotFound` vì fixture chưa commit, dù sản phẩm không hề có race. Đây là minh họa rõ của **lỗi test harness**.

## 15. Isolation level, lock và unique constraint: test đúng lớp

Không phải mọi race trong database đều giống nhau:

| Hiện tượng | Ví dụ | Cơ chế thường dùng |
| --- | --- | --- |
| Duplicate insert | Hai request cùng tạo enrollment | Unique constraint + xử lý conflict |
| Lost update | Hai request cùng sửa progress, update sau ghi đè update trước | Optimistic locking/version hoặc atomic update |
| Write skew | Hai transactions đọc điều kiện chung rồi ghi hai rows khác nhau, phá invariant | Serializable isolation hoặc explicit constraint/lock |
| Deadlock | Hai transaction lấy khóa theo thứ tự ngược | Thứ tự lock thống nhất, retry transaction theo policy |
| Double consumption | Hai workers lấy cùng job `PENDING` | Atomic claim/lease, `FOR UPDATE SKIP LOCKED` khi phù hợp |
| Overselling quota | Hai request cùng giảm số ghế còn lại | Atomic conditional update hoặc locking/constraint |

### Ví dụ atomic update cho quota

```sql
UPDATE course_capacity
SET seats_available = seats_available - 1
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
  AND seats_available > 0;
```

Nếu result affected row count bằng 1, đã giữ được một ghế; bằng 0, không còn ghế hoặc không có row. Hai callers không nên cùng “thành công” khi chỉ còn một ghế, nếu backend và transaction đúng. Test phải chuẩn bị row `seats_available=1`, chạy hai API calls, đợi commit, assert **một** success và số ghế cuối cùng bằng 0.

Không quy toàn bộ vấn đề cho isolation level. Một uniqueness invariant thường được bảo vệ hiệu quả nhất bởi unique constraint. Tăng isolation lên SERIALIZABLE có chi phí và có thể phát sinh serialization failures cần policy retry; test phải xác minh exception và transaction rollback phù hợp.

## 16. Tách race của sản phẩm khỏi lỗi fixture bằng ma trận có đối chứng

Một quy trình chẩn đoán có thể dùng bốn bài chạy:

| Thí nghiệm | Request concurrency trong method | Suite parallelism | Fixture | Tác dụng |
| --- | --- | --- | --- | --- |
| **A: baseline** | Không | Không | Fresh/unique | Xác nhận đường nghiệp vụ cơ bản khỏe |
| **B: product-race** | Có | Không | Một fixture chung có chủ đích trong test | Kiểm chứng invariant sản phẩm độc lập với các tests khác |
| **C: suite-isolation** | Không | Có | Fixture riêng cho mỗi test | Phát hiện shared fixture/harness state |
| **D: combined** | Có | Có | Mỗi test sở hữu fixture riêng; bên trong test có requests tranh key | Kiểm chứng điều kiện CI thực |

Cách diễn giải:

- **B fail, C pass:** nghi race sản phẩm hoặc test concurrency instrumentation; kiểm tra DB lock, request timeline.
- **B pass, C fail:** ưu tiên tìm shared fixture, WireMock stub reset, static state, context/container lifecycle.
- **B và C đều fail:** có thể hai lỗi độc lập; cô lập từng ranh giới trước.
- **A fail:** setup/fixture hoặc application basic behavior chưa ổn, chưa nên kết luận về concurrency.
- **Chỉ D fail:** có thể là giới hạn tài nguyên dưới tải, coupling giữa tests, lịch thực thi hiếm; kiểm tra pool và logs theo run ID.

Bảng này giúp **thu hẹp giả thuyết**, không phải công thức chứng minh nhân quả tuyệt đối. Một race hiếm có thể không tái hiện ở B nếu chạy ít lần. Cần lưu seed, cấu hình worker count, CPU contention, SQL logs và fault timeline.

## 17. Dấu hiệu xung đột fixture trong Spring/JUnit

Ví dụ fixture builder sai:

```java
@BeforeEach
void setup() {
    studentRepository.save(new Student("student-001"));
    courseRepository.save(new Course("course-001"));
}

@AfterEach
void tearDown() {
    studentRepository.deleteAll(); // Nguy hiểm nếu DB dùng chung!
}
```

Nếu hai tests chạy đồng thời, cả hai tạo cùng ID. Khi một test kết thúc, `deleteAll()` xóa cả dữ liệu test kia. Failure có thể xuất hiện ở test thứ hai như `404` hoặc foreign-key violation, khó nhìn ra đây là lỗi teardown.

Mẫu an toàn hơn:

```java
record EnrollmentFixture(String tenantId,
                         String studentId,
                         String courseId) {}

EnrollmentFixture createFixture() {
    String suffix = UUID.randomUUID().toString();

    // Fixture service ghi và commit các rows theo suffix.
    return fixtureService.createCommittedEnrollmentPrerequisites(
            "tenant-" + suffix,
            "student-" + suffix,
            "course-" + suffix);
}

void cleanup(EnrollmentFixture fixture) {
    // Xóa chỉ rows liên quan fixture này theo thứ tự phụ thuộc FK,
    // sau khi worker/consumer đã kết thúc.
    fixtureService.deleteCommittedFixture(fixture);
}
```

Hai helper `fixtureService` ở đây là **mã ứng dụng/test-support do dự án tự xây**, không phải API có sẵn của Spring. Điều quan trọng là owner fixture được trả về, đi cùng test và được cleanup theo key của chính nó. Khi teardown thất bại, hãy ghi nhận operation ID và lỗi cleanup thay vì âm thầm xóa toàn bộ bảng.

## 18. Sử dụng @TempDir để tránh race tệp trên các lần chạy

Một test xuất chứng chỉ PDF hay CSV có thể gây lỗi “file bị thay nội dung” vì hai tasks ghi vào `build/output/report.csv`. Đây có thể là bug sản phẩm nếu mọi request production dùng cùng path; hoặc chỉ là bug fixture nếu test tự dùng một path chung thay vì inject storage root riêng.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportIsolationTest {

    @Test
    void eachOperationOwnsASeparateDirectory(@TempDir Path root)
            throws Exception {
        Path jobA = Files.createTempDirectory(root, "job-");
        Path jobB = Files.createTempDirectory(root, "job-");

        Path resultA = jobA.resolve("report.csv");
        Path resultB = jobB.resolve("report.csv");

        Files.writeString(resultA, "student-A");
        Files.writeString(resultB, "student-B");

        assertNotEquals(resultA, resultB);
        assertEquals("student-A", Files.readString(resultA));
        assertEquals("student-B", Files.readString(resultB));
    }
}
```

Đây là phép thử minh họa cơ chế fixture, chưa phải integration test của export service. Phép thử tích hợp cần cấu hình storage root cho bean Spring **trước khi khởi tạo context** (`@DynamicPropertySource` hoặc bean test override) hoặc truyền operation directory qua API nếu hợp đồng hỗ trợ, rồi assert tệp thực sự được service tạo đúng root.

`Files.createTempDirectory` tạo thư mục duy nhất bằng API nguyên tử. Đặt timestamp hoặc UUID trong chuỗi path rồi kiểm tra `Files.exists()` trước khi ghi có thể gặp race check-then-act; khi cần không ghi đè, dùng `CREATE_NEW` hoặc protocol phù hợp.

**JUnit cleanup** của `@TempDir` chạy theo lifecycle test; nếu worker còn ghi file sau khi test method trả về, test có thể xóa root quá sớm. Chờ Future/job status trước teardown.

## 19. Testcontainers: dùng chung broker/database nhưng không đụng namespace

Một container dùng chung trong một test suite có thể tiết kiệm thời gian startup, nhưng **container liveness** và **resource ownership** phải rõ.

### PostgreSQL

- Một DB/schema chung với rows có IDs riêng là khả thi khi tests không dùng global truncate/reset.
- Nếu có migration/DDL hoặc lock toàn bảng, dùng schema/container riêng hoặc chạy tuần tự theo đúng resource.
- Transaction rollback ở test thread không undo server-side requests.
- Connection pool có giới hạn. Nếu suite parallel dùng quá nhiều connections, timeout có thể là resource contention của harness, không phải race của business code.

### Kafka

- Topic/group ID dùng chung giữa hai test có thể khiến consumers cùng group chia partition; một test có thể không nhận event của mình.
- Group mới với `auto.offset.reset=earliest` không xóa old committed offsets của group cũ; topic còn historical records.
- Có thể dùng topic per suite và event ID + group ID riêng, hoặc topic per test khi cần isolation mạnh. Cleanup phải theo owner.
- Chờ listener assignment trước publish nếu test contract cần subscriber ready.
- Outbox/event payload có `testId`/`eventId` riêng để lọc, không assert tổng topic count.

### RabbitMQ

- Hai consumers cùng queue là competing consumers; không đảm bảo mỗi test đều nhận copy.
- Tách queue/binding theo test khi cần quan sát độc lập.
- Đừng delete exchange/queue chung trong `@AfterEach` của một test.

### Spring context và container lifecycle

Nếu Testcontainers extension dừng static container sau class, nhưng cached Spring context còn giữ client connection tới container đó, class sau có thể fail. Chọn context/container lifetime tương thích hoặc `@DirtiesContext` tại ranh giới. Không tạo container per method rồi reuse cached context với endpoint thay đổi mà không đảm bảo context được cập nhật.

## 20. WireMock, Redis và circuit breaker: tài nguyên giả lập cũng có race

Một ví dụ phổ biến:

```java
@BeforeEach
void setup() {
    sharedWireMock.resetAll();
    sharedWireMock.stubFor(get(urlEqualTo("/catalog/c-42"))
            .willReturn(aResponse().withStatus(200)));
}
```

Nếu test A đang gọi stub mà test B chạy `resetAll()`, A nhận 404 từ WireMock. Có thể bị hiểu nhầm là race của HTTP client. Tương tự:

- Test B đưa circuit breaker của Catalog vào `OPEN`, khiến test A bị fail fast.
- Test B `flushAll()` Redis trong lúc test A cần cache key.
- Test B đổi system properties như `user.timezone` hoặc `spring.profiles.active` của JVM chung.
- Test B đổi `Clock` singleton hoặc feature-flag bean cho test khác.
- Test B bật Toxiproxy toxic trên connection dùng chung.

Cách khắc phục:

1. Cấp server/registry/cache namespace riêng, hoặc dùng chính xác `@ResourceLock` trong **một JVM** khi shared state không thể tách.
2. Không reset toàn bộ resource khi test khác vẫn sử dụng.
3. Match stub bằng đường dẫn/headers/operation ID riêng.
4. Trước test, xác nhận dependency baseline khỏe; sau test, xác nhận không còn toxic/stub owned.
5. Nếu test có background calls, chờ hoàn tất rồi mới reset stubs.

Một lỗi 404 từ WireMock không đủ để kết luận Catalog service trả 404; phải đối chiếu request journal và mapping đang active tại thời điểm đó.

## 21. Xung đột cleanup thường bị nhầm thành deadlock sản phẩm

Giả sử hai tests cùng dùng `tenant-A`. Test A tạo enrollment và chờ outbox consumer xử lý. Test B kết thúc, gọi `deleteAll()` rồi test A đợi DB projection mãi. Triệu chứng là timeout hoặc deadlock giả.

Cần điều tra:

- Test A có log “consumer nhận event” không?
- DB row có tồn tại ngay trước khi test B cleanup không?
- Correlation IDs thuộc hai tests có giống nhau không?
- Test B có gọi delete/reset resources toàn cục không?
- Worker/background task của A còn chạy khi B cleanup không?
- Test A dùng `Awaitility` với predicate gắn đúng `eventId` hay đang đợi tổng count?

**Teardown là một phần của test lifecycle và có thể gây concurrency bug.** Mọi test method phải biết chính xác những gì nó có quyền xóa, và phải đảm bảo không xóa dữ liệu của task chưa kết thúc hoặc test khác.

### Tránh cleanup tranh cùng phụ thuộc

Nếu nhiều rows có foreign keys:

1. Đợi async workers/consumers đã xử lý hoặc ngừng an toàn.
2. Xóa outbox/projection thuộc riêng test nếu policy cho phép.
3. Xóa enrollments theo tenant/student/course fixture.
4. Xóa course/student/tenant do test sở hữu theo thứ tự phụ thuộc.
5. Chỉ đóng container hoặc context khi không còn test được owner cho phép dùng nó.

Không mặc định `@AfterEach` chạy thành công khi JVM bị kill cứng; CI cần namespace, TTL hoặc ephemeral environment để không ảnh hưởng run sau.

## 22. Vấn đề tài nguyên dưới tải khác với race trên dữ liệu

Một suite chạy 40 tests song song có thể làm cạn:

- JDBC connection pool.
- HTTP connection pool.
- Executor threads và queue.
- Kafka consumer slots/partition assignment.
- File descriptors và cổng động.
- Docker CPU/memory hoặc startup slots.
- Thread pool của WireMock hoặc test server.

Ví dụ 20 requests cùng tranh 10 JDBC connections có thể phát sinh pool acquisition timeout, mặc dù code ghi enrollment có unique constraint đúng. Ngược lại, thiếu unique constraint vẫn có thể tạo duplicate khi pool chỉ có hai connections.

### Cách phân biệt

| Dấu hiệu | Cạnh tranh tài nguyên | Race logic sản phẩm |
| --- | --- | --- |
| `CannotGetJdbcConnectionException` khi nhiều tests | Pool saturation hoặc DB không ready | Không phải bằng chứng duplicate |
| Hai bản ghi trùng business key | Không giải thích bởi pool đơn thuần | Invariant ghi sai/thiếu constraint |
| Timeout tăng theo số workers | Có thể cạn CPU/pool | Cũng có thể kích hoạt rare interleaving |
| Sau tăng pool test hết lỗi | Có thể alleviated saturation | Không chứng minh invariants luôn đúng |
| SQL unique violation với cùng fixture ID từ hai tests | Fixture collision | Hoặc product conflict nếu requests intentionally shared |
| Deadlock transaction | Có thể do lock order code | Hoặc test tạo lock chung qua fixture/setup |

Điều tra connection metrics, thread dumps, request timeline, SQLSTATE, lock waits và resource configuration. Đừng tăng timeout vô hạn để làm suite xanh; việc đó chỉ kéo dài thời gian phát hiện lỗi.

## 23. Chạy stress và lặp lại mà vẫn chẩn đoán được

Race thường phụ thuộc thứ tự thực thi. Chạy một lần không gặp lỗi chưa đủ; nhưng chạy 10.000 lần rồi chỉ báo “flaky” cũng không giúp tìm nguyên nhân.

Ghi thông tin cho mỗi batch:

- `testRunId`, `batchId`, worker/JVM ID, JUnit test name.
- Concurrency level và số lần lặp.
- Business fixture IDs và operation IDs.
- Timestamps trước/sau HTTP, DB commit, outbox publish, consumer commit.
- Response status, root exception, SQLSTATE/constraint name.
- Server/container/client endpoint identifiers, pool usage và thread name.
- Seed hoặc barrier phase nếu test có scheduler kiểm soát được.

Mỗi iteration tạo fixture riêng; không reuse `studentId` sau khi iteration trước thất bại mà chưa cleanup. Nếu test có một lần thất bại, giữ lại report có đủ dữ liệu tái hiện, không xóa bằng chứng khi retry test tự động chạy lại. Hạn chế lưu dữ liệu nhạy cảm trong log/artifacts.

### Quy trình cô lập nguyên nhân bằng stress

1. Chạy baseline tuần tự với fresh fixture.
2. Chạy concurrency nội bộ một test, suite tuần tự.
3. Tăng số requests trong một test trong phạm vi pool/DB có thể kiểm soát.
4. Chạy nhiều test độc lập song song với fixture riêng.
5. So sánh lỗi, timeline và resource metrics.
6. Khi cần, đặt barrier ở read/write boundary để tái hiện interleaving xác định.
7. Sau khi fix, chạy lại đúng lịch/fixture gây lỗi và kiểm tra invariants cuối cùng.

**Không** lấy số lượt test thành công làm bằng chứng hình thức rằng mọi lịch chạy đều đúng. Test concurrency cung cấp bằng chứng thực nghiệm với các lịch đã quan sát; DB constraint/thuật toán đảm bảo mới là phần lý giải tính đúng đắn.

## 24. Sự khác biệt giữa lỗi lớp sản phẩm và lỗi lớp test bằng evidence chain

Một báo cáo chẩn đoán nên trình bày:

```text
Test method: EnrollmentConcurrentIT.twoDuplicateRequests...
Run ID: 5fd8...
Request IDs: req-A, req-B
Fixture: tenant=..., student=..., course=...
HTTP: A=201, B=201
SQL: SELECT before insert (both read no row)
DB commit: two distinct enrollment rows
Constraint: missing unique business key
Outbox: two distinct EnrollmentCreated events
Control: a separate nonconflicting enrollment succeeds
Cleanup: only fixture of this test removed
Conclusion: product race under two concurrent requests
```

Một báo cáo xung đột fixture sẽ có dạng khác:

```text
Test A: ExportIT.exportCourse...
Test B: EnrollmentIT.enrollStudent...
Both use tenant=demo, course=c-42 (fixture fixed globally)
Test B teardown called deleteAll() while A awaited projection
DB row disappeared before A completed
Run A alone: pass; run B alone: pass
After unique fixtures and scoped cleanup: parallel suite pass
Conclusion: test harness fixture interference
```

Không đưa ra kết luận chỉ vì tên exception chứa “Concurrent”, “Optimistic” hoặc “Timeout”. Cần xác định **ai chia sẻ cái gì, chia sẻ có chủ đích không và ranh giới nào sai**.

## 25. Ma trận Given–When–Then cho một module integration test

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Happy path | Enrollment chưa tồn tại, fixture unique | Một POST | Một row/outbox, 201 |
| Duplicate idempotent | Một fixture thuộc test, cùng idempotency key | Hai POST cùng lúc | Một business effect, status đúng policy |
| Concurrent conflict | Một fixture, hai request IDs khác nhau | Hai POST cùng business key | Một winner/constraint xử lý, không có duplicate |
| Seat capacity | Chỉ còn một ghế | Hai students cùng đăng ký | Một thành công, quota không âm |
| Lost update | Row version ban đầu 1 | Hai updates tranh chấp | Version/giá trị cuối đúng policy |
| Suite isolation | Hai test có fixture khác nhau | Chạy song song | Kết quả A/B độc lập |
| Fixture collision control | Một test thử teardown shared | Test khác chưa hoàn tất | Harness phát hiện/cấm deleteAll |
| Async cleanup | Consumer chưa ack | Test chuẩn bị teardown | Chờ xử lý hoặc cancel đúng; không xóa sớm |
| Kafka isolation | Hai topics/groups riêng | Publish interleaved events | Mỗi test chỉ quan sát event của mình |
| WireMock isolation | Hai stubs theo run ID | Gọi đồng thời | Reset của test A không ảnh hưởng B |
| Spring context lifetime | Container vẫn sống trong context | Chạy nhiều classes | Không trỏ stale endpoint |
| Resource pressure | Pool nhỏ, nhiều requests | Chạy concurrent | Failure được phân loại pool timeout, không báo nhầm race |
| CI shard isolation | Hai JVMs trên cùng runner | Chạy integration tests | Không chia sẻ file/queue/DB fixture trái phép |

## 26. Bài thực hành: giải mã một “flaky duplicate enrollment”

### Bối cảnh

Nhóm phát triển nhận báo cáo: `EnrollmentConcurrentIT` pass 100% khi chạy riêng, nhưng fail ngẫu nhiên khi suite chạy đồng thời trên CI. Thỉnh thoảng API trả 409, thỉnh thoảng số bản ghi bằng 2, có lần consumer không thấy event.

### Nhiệm vụ

1. Xác định invariant `UNIQUE (tenantId, studentId, courseId)` và hợp đồng HTTP cho duplicate/idempotent request.
2. Ghi cấu hình JUnit parallel classes/methods và số Gradle workers/CI shards.
3. Tạo fixture builder cấp tenant/student/course/event ID duy nhất cho mỗi test.
4. Viết một bài test HTTP chủ động gửi hai requests cùng business key (dùng `CountDownLatch`, deadline hữu hạn).
5. Query PostgreSQL qua transaction độc lập, kiểm tra row/outbox và response codes.
6. Tạo một test khác chỉ phát một request với fixture khác; chạy hai tests song song và assert không ảnh hưởng nhau.
7. Đọc teardown và tìm `deleteAll`, `TRUNCATE`, static mutable state, shared WireMock reset, shared Redis flush hoặc Kafka group ID trùng.
8. Test lại với `@Transactional` ở test method và bỏ annotation; giải thích khác biệt visibility của fixture chưa commit. Không giữ mô hình test sai chỉ để tái hiện.
9. Cho worker xử lý một event lỗi và một event tốt xen kẽ; xác minh retry/offset/ack và side effects theo event ID.
10. Thử nhiều calls tới cùng enrollment với hai idempotency keys khác nhau; kiểm tra DB uniqueness và conflict semantics.
11. Nếu test chỉ fail dưới tải, đo connection pool, thread count và container CPU/memory để phân biệt exhaustion.
12. Viết diagnostic report phân loại: lỗi ứng dụng, fixture collision, context lifecycle hoặc resource pressure; đưa bằng chứng cụ thể.
13. Sau khi sửa đúng nguyên nhân, chạy lại baseline, product-race, suite-isolation và combined.

### Câu hỏi tự đánh giá

1. Một bài test có hai request cùng `studentId` là lỗi fixture hay mục đích của concurrency test? Cần biết thêm gì?
2. Vì sao bật `junit.jupiter.execution.parallel.enabled=true` không tự chứng minh sản phẩm xử lý concurrent HTTP requests đúng?
3. `@ResourceLock` có khóa được hai CI jobs ở hai JVM khác nhau không?
4. Vì sao một `@Transactional` ở test method không đảm bảo fixture nhìn thấy từ HTTP server thread?
5. Tại sao `repository.count() == 2` không đủ để kết luận sản phẩm tạo duplicate?
6. Unique constraint giải quyết loại invariant nào; có thay được mọi optimistic locking không?
7. Hai Kafka consumers cùng group nhưng trong hai tests sẽ phân phối events thế nào?
8. Vì sao `@AfterEach deleteAll()` có thể khiến test khác timeout thay vì báo lỗi fixture?
9. Một `start.countDown()` đảm bảo hai transaction chạy đến cùng điểm đọc DB chưa?
10. Khi test chỉ fail ở CI workers đông, thông tin nào giúp phân biệt race với connection pool exhaustion?
11. Khi server HTTP đã trả 202 nhưng consumer còn chạy, cleanup phải chờ mốc nào?
12. Tại sao không dùng span ID hay thời gian hiện tại làm idempotency key?
13. `@DirtiesContext` có xóa dữ liệu PostgreSQL hoặc Kafka offsets không?
14. Khi test pass sau khi tắt parallelism, kết luận nào là hợp lý và kết luận nào chưa được chứng minh?
15. Đâu là ranh giới giữa hai request cạnh tranh có chủ đích trong một test và hai test vô tình dùng chung dữ liệu?

## 27. Checklist trước khi đưa bài test concurrency vào CI

- [ ] Phân biệt rõ concurrency của requests và parallelism của JUnit/Gradle/CI.
- [ ] Ghi invariant nghiệp vụ và status/error contract trước khi viết test.
- [ ] Business key dùng chung trong một concurrency test là có chủ đích.
- [ ] Các test methods/classes có tenant/student/course/job/event IDs riêng.
- [ ] Fixture setup đã commit trước khi server/worker threads cần đọc.
- [ ] Cleanup chỉ xóa rows/files/objects/broker resources thuộc test, sau khi async tasks kết thúc.
- [ ] Không dùng `deleteAll`, `TRUNCATE` hoặc `resetAll` trên resource đang được test khác sử dụng.
- [ ] Spring beans/contexts không giữ mutable test state trái phép.
- [ ] Container lifetime tương thích Spring TestContext cache và client connections.
- [ ] Đã xác nhận JUnit `@ResourceLock` chỉ bảo vệ scope nó thực sự quản lý.
- [ ] Concurrent requests có start coordination và Future/Awaitility timeout hữu hạn.
- [ ] Không dùng `Thread.sleep` để suy đoán hai transactions đã overlap.
- [ ] Nếu cần tái hiện deterministic, barrier được đặt tại đúng boundary và có timeout.
- [ ] Assert HTTP outcomes, database commits, unique constraints và outbox effects.
- [ ] DB assertions luôn lọc theo test fixture/business key cụ thể.
- [ ] Broker consumers đủ sẵn sàng; topic/group/queue được cô lập phù hợp.
- [ ] Tệp tạm và object storage có root/prefix/operation ID riêng.
- [ ] Đã đo pool/thread/container khi lỗi chỉ xảy ra dưới tải.
- [ ] Chạy đủ baseline, product-race, suite-isolation và combined scenarios.
- [ ] Log lưu requestId/testRunId/SQLSTATE/eventId để triage, không lộ dữ liệu nhạy cảm.
- [ ] Không dùng việc tăng timeout hoặc tắt toàn bộ parallelism làm cách sửa chính thức khi chưa xác định nguyên nhân.

## 28. Tổng kết

Một integration test đồng thời có thể thất bại vì **sản phẩm không giữ được invariant**, vì **các test dùng chung fixture ngoài ý muốn** hoặc vì **infrastructure/test harness không được quản lý đúng vòng đời**. Những nguyên nhân này có biểu hiện giống nhau: duplicate key, timeout, dữ liệu biến mất, message không đến hoặc response sai. Muốn tách chúng, phải chỉ ra chính xác **requests nào chủ đích tranh cùng business resource**, **tests nào bắt buộc độc lập** và **oracle nào quan sát trạng thái sau commit**.

Trong module kiểm thử tích hợp, JUnit, Spring TestContext, Testcontainers, PostgreSQL, messaging và fixture có ID riêng tạo nền tảng để chứng minh điều đó. Hãy bắt đầu bằng baseline, chủ động gây concurrency trong một test có fixture riêng, chạy các test độc lập song song và cuối cùng phối hợp cả hai. Việc giữ request/event IDs, logs, timeline, unique constraints và cleanup theo owner giúp xác định lỗi nằm ở sản phẩm hay ở bộ test, đồng thời giữ CI ổn định mà không cần che đi những race thực.
