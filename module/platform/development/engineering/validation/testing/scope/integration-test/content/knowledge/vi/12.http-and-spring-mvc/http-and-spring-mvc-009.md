# Đối chiếu tác dụng phụ ở service hoặc repository sau lời gọi HTTP

## 1. Vì sao HTTP trả thành công chưa đủ để kết luận nghiệp vụ thành công?

Một bài test gửi `POST /api/enrollments` và nhận `201 Created` có vẻ đã kiểm tra chức năng ghi danh. Tuy nhiên, response có thể được dựng từ DTO mà không có bản ghi nào được commit, hoặc service lưu enrollment nhưng quên ghi outbox event; trong trường hợp khác, API trả `409 Conflict` nhưng transaction vẫn vô tình cập nhật một bản ghi. Nếu test chỉ assert HTTP status và response JSON, những lỗi đó có thể lọt qua CI.

Với kiểm thử tích hợp, câu hỏi quan trọng không chỉ là **“API trả gì?”**, mà còn là **“sau khi lời gọi HTTP hoàn tất, hệ thống đã thay đổi những trạng thái nào, và có thay đổi ngoài ý muốn không?”**. Ta gọi các thay đổi đó là *tác dụng phụ* (*side effects*), bao gồm:

- Thêm/sửa/xóa bản ghi trong PostgreSQL.
- Ghi outbox event trong cùng transaction.
- Thay đổi trạng thái khóa học, quota, inventory hoặc quyền truy cập.
- Gửi event qua Kafka, cập nhật consumer state.
- Gọi một HTTP API bên ngoài và xử lý phản hồi.
- Ghi cache/idempotency record hoặc tạo tác vụ bất đồng bộ.

Bài học thuộc chương **HTTP và Spring MVC** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi là thiết kế kiểm thử tích hợp cho tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, thực hành **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm tạo bộ test ổn định trong CI.

**Luận điểm trung tâm:** lời gọi HTTP là **kích thích** (*act*); response là một phần **kết quả quan sát**; muốn kết luận hợp đồng tích hợp được giữ vững, phải đối chiếu các tác dụng phụ tại service, repository, database và những adapter nằm trong phạm vi kiểm thử.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kết quả HTTP, sự cộng tác giữa bean và trạng thái nghiệp vụ đã commit.
2. Chọn đúng **oracle** (nguồn bằng chứng) để kiểm tra tác dụng phụ ở service, repository và hạ tầng.
3. Viết `MockMvc` + `@SpringBootTest` + PostgreSQL Testcontainers với assertion độc lập sau request.
4. Kiểm tra không phát sinh side effect đối với `400`, `401/403`, `409` hoặc lỗi rollback.
5. Xử lý tác dụng phụ bất đồng bộ bằng Kafka/outbox/HTTP dependency và cơ chế chờ hữu hạn.
6. Tránh “xanh giả” do mock repository, query sai phạm vi, test transaction hoặc cache context.

## 2. Tác dụng phụ nằm ở đâu trên đường gọi HTTP?

Giả sử một nền tảng học tập có luồng tạo ghi danh:

1. HTTP client gửi `POST /api/enrollments` với `learnerId` và `courseId`.
2. Spring Security/MVC xác thực, binding JSON và validation.
3. `EnrollmentController` gọi `EnrollmentService`.
4. Service kiểm tra course mở, học viên đủ điều kiện, chưa ghi danh.
5. Trong transaction, repository lưu enrollment và outbox writer lưu `EnrollmentCreated`.
6. Sau commit, một publisher có thể gửi outbox event tới Kafka.
7. Consumer có thể gọi API cấp quyền tài liệu học tập.

```mermaid
flowchart TD
    J["JUnit / HTTP test client"] --> MVC["Spring Security + MVC"]
    MVC --> Controller["EnrollmentController"]
    Controller --> Service["EnrollmentService<br/>business rule + @Transactional"]
    Service --> Repo["EnrollmentRepository"]
    Service --> Outbox["OutboxWriter"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["Outbox publisher"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["AccessConsumer"]
    Consumer --> Adapter["External HTTP adapter"]
    Adapter --> Partner["Đối tác / HTTP stub"]
    MVC --> Response["HTTP status + JSON"]
    PG --> Oracle["Independent DB assertions"]
    Kafka --> Probe["Consumer probe / message oracle"]
    Partner --> StubOracle["HTTP request journal / side-effect oracle"]
```

**Không phải bài test nào cũng phải chạy toàn bộ sơ đồ.** Với một bài API-to-database, ta chỉ cần MVC → service → repository → PostgreSQL/outbox chạy thật; publisher và consumer được điều phối ngoài phạm vi nếu không ảnh hưởng oracle. Với một bài messaging integration, phải đi qua Kafka broker thật thay vì chỉ xác minh một phương thức Java được gọi.

### Ba loại chứng cứ thường bị đánh đồng

| Bằng chứng | Chứng minh được gì? | Chưa chứng minh được gì? |
| --- | --- | --- |
| HTTP `201` và JSON `status=ACTIVE` | Controller/response path đã tạo kết quả theo cấu hình test | Dữ liệu đã commit; outbox/event đã tồn tại |
| `verify(repository).save(...)` trên Mockito mock | Một phương thức mock được gọi với tham số | SQL thật, constraint, commit/rollback |
| Repository `findById(...)` trả entity | Repository đọc thấy đối tượng theo transaction/cache đang dùng | Có thể chưa chứng minh dữ liệu bền vững nếu cùng persistence context |
| Query `JdbcTemplate` sau transaction nghiệp vụ | PostgreSQL phản ánh trạng thái được kiểm tra | Event Kafka đã publish hay consumer đã xử lý |
| Consumer probe nhận record từ Kafka | Producer/broker/topic/serializer trong phạm vi đã hoạt động | Đối tác HTTP đã thực hiện nghiệp vụ |
| HTTP stub ghi nhận request | Client adapter đã gửi request với method/path/body/header | Đối tác production thực sự đã xử lý |

Muốn một bài test có giá trị, phải đặt assertion ở **đúng nơi mà bug cần bắt có thể biểu hiện**, đồng thời không dùng chính logic bị kiểm tra làm cơ sở duy nhất để tự xác nhận nó đúng.

## 3. Xây dựng hợp đồng gồm HTTP và tác dụng phụ

Trước khi viết test, hãy mô tả mỗi kịch bản bằng bốn yếu tố: **tiền điều kiện**, **request**, **response** và **trạng thái sau request**. Ví dụ, contract của `POST /api/enrollments` có thể như sau:

| Kịch bản | HTTP mong đợi | Enrollment trong DB | Outbox trong DB | Điều không được xảy ra |
| --- | --- | --- | --- | --- |
| Ghi danh hợp lệ | `201 Created` | Đúng một bản ghi `ACTIVE` cho cặp ID | Đúng một `EnrollmentCreated` | Không có duplicate |
| JSON sai kiểu UUID | `400 Bad Request` | Không tạo enrollment mới | Không tạo event | Service không được ghi dữ liệu |
| Không xác thực | `401 Unauthorized` | Không đổi | Không đổi | Không có side effect vượt qua auth |
| Không đủ quyền | `403 Forbidden` | Không đổi | Không đổi | Không có cập nhật ẩn |
| Đã ghi danh trước đó | `409 Conflict` hoặc kết quả idempotent theo contract | Vẫn đúng một enrollment | Không tạo event thứ hai nếu contract yêu cầu | Không có tác động lặp |
| Lỗi outbox trước commit | Lỗi theo API contract, thường 5xx | Enrollment được rollback | Event được rollback | Không partial commit |
| Nhận xử lý bất đồng bộ | `202 Accepted` theo contract | Có thể chưa hoàn tất ngay | Phụ thuộc thiết kế | Không được suy ra hoàn tất chỉ từ `202` |

Mã `201`, `409` và các side effect là **hợp đồng giả định của ví dụ**, không phải luật áp dụng cho mọi API. Một API idempotent có thể trả `200` cho request lặp; một API asynchronous có thể lưu command nhưng chỉ xử lý sau. Test phải căn cứ vào hợp đồng đã thống nhất thay vì áp đặt một mã HTTP tùy ý.

### Bất biến cần đặt ở cấp nghiệp vụ

Với ghi danh, những bất biến quan trọng gồm:

1. Một cặp `(learnerId, courseId)` không có quá một enrollment hiệu lực theo contract.
2. Mỗi lần tạo enrollment thành công chỉ sinh số event được định nghĩa.
3. Không có event “ghi danh thành công” nếu transaction tạo enrollment thất bại.
4. Request bị từ chối không thay đổi dữ liệu mà nó không có quyền sửa.
5. Khi có retry, side effect không bị nhân đôi trái với chính sách idempotency.

Viết bất biến thành câu rõ ràng trước khi chọn annotation hoặc công cụ. Từ đó, xác định **mỗi invariant cần một oracle nào**.

## 4. Chọn oracle: service, repository hay PostgreSQL?

“Đối chiếu tác dụng phụ ở service hoặc repository” không có nghĩa buộc phải spy từng lời gọi nội bộ. Có nhiều mức quan sát:

### 4.1. Service-level observable behavior

Sau khi gọi HTTP, test có thể dùng một **query service** thực để đọc trạng thái nghiệp vụ:

```java
// Minh họa: command được kích hoạt từ MVC, không gọi trực tiếp.
mvc.perform(post("/api/enrollments")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated());

EnrollmentView view =
    enrollmentQueryService.findByLearnerAndCourse(learnerId, courseId);

assertThat(view.status()).isEqualTo(EnrollmentStatus.ACTIVE);
```

Đây là phép kiểm có ích khi hợp đồng công khai là “học viên nhìn thấy trạng thái ACTIVE”. Tuy nhiên, nếu `EnrollmentQueryService` đọc cùng cache hoặc dùng chung một mapper sai với code tạo response, **hai đường có thể cùng trả giá trị sai một cách nhất quán**. Hãy bổ sung một oracle độc lập ở repository/DB khi cần chứng minh commit.

### 4.2. Repository-level readback

```java
Optional<Enrollment> persisted =
    enrollmentRepository.findByLearnerIdAndCourseId(
        learnerId, courseId);

assertThat(persisted).isPresent();
assertThat(persisted.orElseThrow().getStatus())
    .isEqualTo(EnrollmentStatus.ACTIVE);
```

Repository thật hữu ích khi test muốn kiểm tra adapter và mapping. Nhưng JPA có **persistence context cache (first-level cache)** và các thay đổi có thể chưa flush/commit. Đặc biệt khi test bọc `@Transactional`, việc đọc lại entity trong cùng transaction có thể phản ánh state chưa bền vững. Nếu mục tiêu là commit độc lập, nên không đặt test transaction bao cả request và đọc qua một kết nối/transaction quan sát sau khi request hoàn thành.

### 4.3. Database-level independent oracle

```java
Integer rows = jdbc.queryForObject(
    """
    SELECT COUNT(*) FROM enrollments
    WHERE learner_id = ? AND course_id = ? AND status = 'ACTIVE'
    """,
    Integer.class, learnerId, courseId
);

assertThat(rows).isEqualTo(1);
```

Đây là một query **độc lập về cách truy vấn** so với repository command. Nếu gọi sau request trong điều kiện transaction đã commit, nó giúp xác minh dữ liệu ở PostgreSQL. Nên dùng ID/criteria của chính fixture, không viết `SELECT COUNT(*) FROM enrollments` toàn bảng rồi so sánh một giá trị tuyệt đối có thể bị ảnh hưởng bởi test khác.

**Lựa chọn thường hiệu quả:** assert response HTTP, query SQL vào PostgreSQL theo ID, và query thêm outbox/event theo correlation ID. Service query có thể bổ sung để chứng minh góc nhìn nghiệp vụ nhưng không thay thế bằng chứng lưu trữ khi test muốn chứng minh commit.

## 5. Phân biệt kiểm thử web slice với kiểm thử tích hợp HTTP-to-database

Spring Boot cung cấp những mức khởi tạo context khác nhau:

| Phương án | Đường chạy thật | Thích hợp cho | Cần tránh kết luận |
| --- | --- | --- | --- |
| `@WebMvcTest` + `@MockitoBean` use case | HTTP/MVC → controller → mock | Route, validation, JSON, exception mapping | Database/outbox đã thay đổi thật |
| `@DataJpaTest` + PostgreSQL | Repository → database | SQL, JPA mapping, constraint | Controller/security/service đã ghép đúng |
| `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | MVC → controller → service → DB | API-to-DB, transaction, response và side effect | TCP/TLS/reverse proxy đã được kiểm thử |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | HTTP socket thật → ứng dụng → dependency theo scope | Transport, filter, interceptor, server | Gateway production/TLS ngoài test đã giống hệt |
| Kafka + HTTP integration chuyên biệt | Publisher/consumer hoặc HTTP client thật → broker/stub | Async delivery, retry, serializer, outbound protocol | Mọi bước business end-to-end đều được kiểm thử tự động |

Trong test nhằm chứng minh **service và repository bị tác động sau HTTP**, không mock chính service/repository. Nếu mock `EnrollmentService` ở `@WebMvcTest` rồi `verify(service).enroll(...)`, bạn chỉ biết controller **đã cố gọi** service, không biết transaction thực sự xảy ra.

Mock/stub vẫn phù hợp ở **bên ngoài phạm vi**: ví dụ dùng WireMock ở đầu kia HTTP client, hoặc cố định Clock. Nhưng hãy ghi rõ dependency nào là thật, dependency nào được thay thế và kết luận test giới hạn ở đâu.

## 6. Chọn điểm vào: MockMvc hay HTTP qua cổng thật?

### `MockMvc`: kiểm tra Spring MVC trong tiến trình

`MockMvc` gửi request mô phỏng qua Spring MVC infrastructure, có thể áp dụng filters, controller advice, JSON binding và validation nếu context cấu hình đúng. Nó không mở TCP socket thực. Đây thường là lựa chọn nhanh cho bài kiểm chứng tác dụng phụ từ request qua controller/service đến PostgreSQL.

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiIntegrationTest {
    @Autowired MockMvc mvc;

    // Có thể inject JdbcTemplate để đọc PostgreSQL sau request.
}
```

### Embedded server: dùng khi transport là một phần của hợp đồng

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class EnrollmentHttpTransportIT {
    @Autowired TestRestTemplate client;

    // @Test: gửi request tới server thật trên cổng ngẫu nhiên.
    // Cung cấp token/identity test đúng cấu hình security.
}
```

Khi dùng `RANDOM_PORT`, request thường được server xử lý ở thread khác với thread test; transaction, cleanup và propagation phải xét theo thực tế đó. Nếu đích kiểm tra là HTTP status + DB side effect, cả hai cách có thể phù hợp; **không được dùng kết quả MockMvc để khẳng định TLS, proxy hoặc gateway**.

### Security phải có tiền điều kiện rõ ràng

Nếu endpoint bảo vệ bằng role, JWT hoặc CSRF, hãy chọn principal, quyền và request token test đúng contract. `@WithMockUser` hoặc `SecurityMockMvcRequestPostProcessors.user(...)` tạo security principal phục vụ test, **không chứng minh việc xác thực JWT thật**. Nếu mục tiêu bao gồm JWT decoder, cần kiểm tra đường authentication tương ứng. Nếu test cố kiểm tra validation nhưng bị `401/403` chặn trước, test chưa đạt đường xử lý cần chứng minh.

## 7. Thiết kế fixture độc lập trước khi gửi HTTP

Giả sử database PostgreSQL có bảng:

```sql
-- Schema minh họa; trong ứng dụng thực nên được tạo bằng migration.
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    status TEXT NOT NULL,
    CONSTRAINT uq_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    request_id UUID NOT NULL,
    payload JSONB NOT NULL
);
```

Đây là **hợp đồng schema mẫu** để giải thích assertion. Với dự án thực tế, dùng Flyway/Liquibase để tạo bảng và unique constraint từ cùng migration mà deployment sử dụng; không tạo schema bằng script kiểm thử khác một cách âm thầm. Nếu ứng dụng không có `request_id` trong outbox, hãy dùng một correlation field khác hoặc điều chỉnh oracle nhưng giữ nguyên ý tưởng **gắn side effect với request**.

### Quy tắc fixture

- Tạo `learnerId`, `courseId` và `requestId` bằng UUID mới cho từng kịch bản.
- Chỉ insert dữ liệu **Given**: học viên và khóa học; không insert enrollment mà chính request phải tạo.
- Dữ liệu tiền điều kiện cần được commit trước khi server/service thực hiện request nếu xử lý qua thread/transaction khác.
- Assert theo ID và trường nghiệp vụ cụ thể; không dựa vào bản ghi còn sót hoặc thứ tự chạy.
- Nếu nhiều test cùng dùng PostgreSQL container, tránh cleanup toàn bảng gây ảnh hưởng lẫn nhau; cân nhắc DB/schema riêng, transaction rõ ràng hoặc cleanup theo ID.

```java
record EnrollmentFixture(UUID learnerId, UUID courseId) {}

static EnrollmentFixture createOpenCourseFixture(JdbcTemplate jdbc) {
    UUID learnerId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId,
        "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "COURSE-" + courseId, "OPEN"
    );
    return new EnrollmentFixture(learnerId, courseId);
}
```

Builder chỉ chuẩn bị fixture. Nó **không được thay thế hành động HTTP** bằng lệnh `INSERT INTO enrollments` rồi nhận rằng integration test đã kiểm tra API.

## 8. Ví dụ đầy đủ: JUnit + Spring TestContext + PostgreSQL Testcontainers

### 8.1. Hợp đồng và điều kiện của ví dụ

Ví dụ dưới giả định ứng dụng đã định nghĩa:

- `POST /api/enrollments` nhận JSON gồm `learnerId` và `courseId`.
- Request hợp lệ trả `201`, body có `id` và `status: "ACTIVE"`.
- Request thứ hai cho cùng cặp ID trả `409` (không phải kết quả idempotent).
- `EnrollmentService` ghi enrollment và một outbox event `EnrollmentCreated` trong **cùng transaction**.
- Outbox lưu `aggregate_id`, `request_id`, `event_type`; publisher chạy nền **không xóa** event trước khi test kiểm tra.
- Spring Boot profile test chạy migration từ nguồn thật, dùng PostgreSQL container.
- Security policy trong ví dụ cho phép người dùng role `STUDENT` gọi endpoint với `learnerId` của fixture; nếu hệ thống ràng buộc principal với learner ID, phải điều chỉnh setup auth tương ứng.

Các lớp controller/service/migration là phần **đã có của ứng dụng giả định**. Mã test tập trung vào cách đối chiếu side effect; cần điều chỉnh schema, security, event fields và build dependencies khi áp dụng.

### 8.2. Test code

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentHttpSideEffectsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void arrangeIndependentFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId,
            "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "COURSE-" + courseId, "OPEN");
    }

    @Test
    void successfulPostCreatesEnrollmentAndOneOutboxEvent()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        // ACT: HTTP -> MVC -> service thật -> repository thật -> DB thật.
        MvcResult response = mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", requestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$.status").value("ACTIVE"))
            .andReturn();

        // Oracle thứ nhất: ID trong response nhận diện enrollment.
        String responseBody = response.getResponse().getContentAsString();
        UUID enrollmentId = UUID.fromString(
            mapper.readTree(responseBody).path("id").asText()
        );

        // Oracle thứ hai: DB state, không dùng Mockito verify.
        Map<String, Object> stored = jdbc.queryForMap(
            """
            SELECT learner_id, course_id, status
            FROM enrollments WHERE id = ?
            """,
            enrollmentId
        );
        assertThat(stored.get("learner_id")).isEqualTo(learnerId);
        assertThat(stored.get("course_id")).isEqualTo(courseId);
        assertThat(stored.get("status")).isEqualTo("ACTIVE");

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        // Oracle thứ ba: event đúng aggregate và đúng request.
        Integer outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId, requestId
        );
        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void duplicatePostDoesNotWriteSecondEnrollmentOrEvent()
            throws Exception {
        UUID firstRequestId = UUID.randomUUID();
        UUID duplicateRequestId = UUID.randomUUID();

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", firstRequestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", duplicateRequestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isConflict());

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        Integer newEvents = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, duplicateRequestId
        );
        assertThat(newEvents).isZero();

        Integer originalEvents = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, firstRequestId
        );
        assertThat(originalEvents).isEqualTo(1);
    }

    @Test
    void malformedRequestDoesNotCreateEnrollment() throws Exception {
        UUID requestId = UUID.randomUUID();

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", requestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"not-a-uuid","courseId":"also-invalid"}
                    """))
            .andExpect(status().isBadRequest());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(rows).isZero();

        Integer eventCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_id = ?",
            Integer.class, requestId
        );
        assertThat(eventCount).isZero();
    }

    private String requestJson() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### 8.3. Dependencies và các điều chỉnh phải làm ở dự án thực

Ví dụ cần các thành phần tương ứng:

- JUnit Jupiter và `spring-boot-starter-test`; test security dùng `spring-security-test`.
- `spring-boot-starter-jdbc` hoặc JPA/JDBC layer phù hợp.
- PostgreSQL JDBC driver; Testcontainers PostgreSQL và JUnit Jupiter integration.
- Docker/runtime tương thích cho CI; migrations và schema được tạo bằng Spring Boot context.
- API và DTO, outbox event schema, security principal theo contract của ứng dụng.

Với phiên bản Spring Boot/Testcontainers khác nhau, cách cấu hình datasource có thể dùng `@ServiceConnection` thay cho `@DynamicPropertySource` khi được hỗ trợ. Không cần đồng thời dùng cả hai nếu dẫn đến nguồn thông tin kết nối mâu thuẫn.

**Quan trọng:** code trên dùng `X-Request-Id` để gắn sự kiện vào request; nếu sản phẩm chưa có cơ chế lưu header vào outbox, cần bổ sung hoặc dùng một correlation key đã tồn tại. Không được viết assertion “outbox theo request ID” khi ứng dụng không truyền ID đó. Tương tự, chỉ dùng `.with(user(...))` khi cấu hình security/test yêu cầu một `Authentication` tương thích; API thật dùng JWT hoặc ràng buộc learner với principal phải có setup xác thực phù hợp.

### 8.4. Vì sao ba lớp assertion đáng tin hơn một dòng `andExpect(201)`?

1. `201` xác nhận HTTP contract của trường hợp thành công.
2. Query theo `enrollmentId` và cặp UUID xác minh thực thể đã được tạo đúng learner/course.
3. `COUNT(*) = 1` phát hiện duplicate.
4. Query outbox theo **aggregate + request** phát hiện thiếu hoặc gắn nhầm event.
5. Trường hợp `409` xác minh không có tác dụng phụ mới cho **request bị từ chối**.
6. Trường hợp `400` xác minh binding lỗi không tạo enrollment hoặc outbox.

Không nên chỉ assert tổng số hàng trong bảng nếu nhiều test dùng chung container: một bản ghi còn từ test cũ có thể làm assertion sai hoặc xanh giả. Query phải gắn với fixture/request đang được kiểm tra.

## 9. Đối chiếu side effect ở service: nên inject, spy hay gọi query API?

Đôi khi đề bài yêu cầu kiểm tra **tác dụng ở service**, không chỉ bản ghi repository. Ví dụ: sau khi HTTP cập nhật khóa học, service đánh dấu enrollment `WAITLISTED` hoặc trừ quota.

### Cách 1 — Đọc trạng thái nghiệp vụ qua query service thật

```java
// Sau mvc.perform(...) và khi use case đã hoàn tất:
EnrollmentView view = enrollmentQueryService.getEnrollment(enrollmentId);
assertThat(view.status()).isEqualTo(EnrollmentStatus.ACTIVE);
assertThat(view.courseId()).isEqualTo(courseId);
```

Cách này xác minh **hành vi có thể quan sát từ ứng dụng**. Nhưng nếu query service dùng cache cùng nguồn bug với command service, cần thêm DB assertion độc lập khi mục tiêu là kiểm chứng persistence.

### Cách 2 — Đọc qua repository thật

```java
Enrollment saved = enrollmentRepository.findById(enrollmentId)
    .orElseThrow();
assertThat(saved.getStatus()).isEqualTo(EnrollmentStatus.ACTIVE);
```

Thích hợp khi repository là một phần của ranh giới thực. Cần chú ý transaction và persistence context; đọc lại entity trong cùng transaction test không tương đương xác nhận dữ liệu đã commit.

### Cách 3 — Spy ghi nhận tương tác nhưng không thay oracle trạng thái

Với một số yêu cầu kỹ thuật, bạn có thể spy bean service để xác minh điều phối:

```java
// Minh họa với phiên bản hỗ trợ @MockitoSpyBean:
@MockitoSpyBean
EnrollmentNotificationCoordinator coordinator;

@Test
void requestSchedulesNotification() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(validBody))
        .andExpect(status().isCreated());

    verify(coordinator).scheduleFor(any());
    // Vẫn phải assert side effect thật nếu hợp đồng yêu cầu.
}
```

`@MockitoSpyBean` có trong Spring Framework 6.2+ và yêu cầu dependency Mockito phù hợp; phiên bản Spring Boot cũ thường có `@SpyBean`. Code là **mẫu minh họa**; request phải có authentication/CSRF nếu cần. Spy có thể cho biết phương thức được gọi nhưng **không chứng minh job thực sự đã được lưu hoặc gửi**. Ngoài ra, spy có thể thay đổi cách bean/proxy được bao, làm context cache khác giữa các lớp, nên không phải phương án mặc định cho mọi integration test.

### Khi nào chọn cách nào?

| Muốn kiểm tra | Oracle ưu tiên | Oracle bổ sung |
| --- | --- | --- |
| User thấy đúng trạng thái sau thao tác | Query service hoặc GET API độc lập | DB theo ID |
| Entity/constraint đã được commit | JdbcTemplate hoặc repository trong transaction quan sát phù hợp | Response HTTP |
| Service điều phối đúng adapter | Spy/invocation trên boundary nếu thực sự cần | Side effect thực của adapter |
| Event outbox được lưu | Query outbox theo request/aggregate | HTTP status |
| Kafka nhận event | Consumer probe qua Kafka thật | Outbox DB |
| External HTTP client gửi request | WireMock request journal | Service result/DB state |

## 10. Không có tác dụng phụ cũng là một hợp đồng cần kiểm tra

Với các request bị từ chối, assertion chỉ trên status code là chưa đủ. Ví dụ một lỗi xử lý thứ tự có thể **ghi enrollment rồi mới kiểm tra quyền**, cuối cùng trả `403` nhưng dữ liệu đã thay đổi.

Để kiểm tra tính bất biến khi thất bại:

1. Chuẩn bị một bản ghi đã biết trạng thái `BEFORE` và những bản ghi mục tiêu chưa tồn tại.
2. Gửi HTTP request bị từ chối theo một nguyên nhân rõ ràng: `400`, `403`, `409` hoặc lỗi nghiệp vụ.
3. Assert đúng response contract và error body nếu hợp đồng yêu cầu.
4. Query **AFTER** bằng cùng business key/correlation ID.
5. So sánh các field không được thay đổi, số event mới và những bảng liên quan.

Ví dụ với update:

```java
String statusBefore = jdbc.queryForObject(
    "SELECT status FROM courses WHERE id = ?",
    String.class, courseId
);

// Act: request update bị từ chối vì thiếu quyền.
mvc.perform(patch("/api/courses/{id}", courseId)
        .with(user("unprivileged").roles("STUDENT"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"status\":\"CLOSED\"}"))
    .andExpect(status().isForbidden());

String statusAfter = jdbc.queryForObject(
    "SELECT status FROM courses WHERE id = ?",
    String.class, courseId
);

assertThat(statusAfter).isEqualTo(statusBefore);
```

Đây là ví dụ giả định endpoint cần role khác `STUDENT` và trả `403`. Nếu security policy, token hoặc CSRF khác, phải tạo request đúng tiền điều kiện để không nhầm `403` do CSRF với `403` do authorization. Trạng thái ở DB phải được đọc sau request và thuộc đúng khóa học của fixture.

### “Không có event” cần kiểm tra gì?

Nếu app dùng outbox, query `COUNT(*) WHERE request_id=?` rất hữu ích để kiểm tra request thất bại không tạo event. Nếu event đã được publish rồi xóa khỏi outbox, một query trả 0 **không chứng minh** broker chưa nhận event; cần oracle ở Kafka hoặc một event history bất biến. Lựa chọn oracle phải theo lifecycle thực của dữ liệu.

## 11. Transaction: ngộ nhận thường làm test xanh giả

### 11.1. `@Transactional` trên test có thể che commit

Giả sử test được đánh dấu:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentHttpIT {
    // Gọi MockMvc rồi đọc repository trong cùng test transaction.
}
```

Với `MockMvc` xử lý đồng bộ trên cùng thread, request có thể tham gia transaction đang do test mở, phụ thuộc cấu hình transaction của service. Khi đó query/repository trong test có thể thấy hàng **chưa commit**. Cuối method, Spring TestContext rollback transaction của test và state không bền vững. Assertion “row exists” lúc này **không chứng minh commit thực tế của request trong production**.

Để kiểm tra commit/rollback nghiệp vụ:

- Không đặt `@Transactional` ở lớp test API-to-database nếu nó làm thay đổi semantics cần đo.
- Tạo fixture có commit rõ ràng trước request; với `@Sql` có thể cân nhắc `TransactionMode.ISOLATED` tùy cấu hình.
- Gọi request qua MVC/service thật.
- Sau khi xử lý hoàn tất, đọc DB trong một transaction/kết nối quan sát phù hợp.
- Gây lỗi trong transaction service rồi assert không có partial commit.

### 11.2. Full HTTP server chạy ở thread khác

`@SpringBootTest(webEnvironment = RANDOM_PORT)` mở server và xử lý request HTTP trên thread của server. Transaction test không tự lan sang thread ấy, nên rollback test thường **không** xóa dữ liệu đã commit bởi server. Bạn phải quản lý cleanup riêng hoặc dùng database/schema được tách theo suite.

### 11.3. JPA flush và persistence context

Một test repository có thể gọi `save()` mà chưa phát lệnh SQL tới DB cho đến `flush()`. Unique constraint hoặc lỗi SQL chỉ có thể xuất hiện khi flush/commit tùy thiết kế ORM. Khi kiểm tra mapping/constraint bằng `@DataJpaTest`, flush ở thời điểm thích hợp và quan sát exception. Khi kiểm tra API-to-DB, ưu tiên đọc DB sau transaction nghiệp vụ thay vì chỉ dựa vào entity được giữ trong persistence context.

### 11.4. Atomic enrollment + outbox

Một invariant thường gặp là **cả enrollment và outbox cùng commit hoặc cùng rollback**. Kiểm tra happy path như mục 8 mới chứng minh cả hai đã hiện diện khi thành công; muốn chứng minh atomicity cần test lỗi:

```text
Given:
  - Learner và course OPEN tồn tại
  - Request ID là R
  - Outbox writer sẽ thất bại trước commit

When:
  - POST /api/enrollments qua controller và service thật

Then:
  - HTTP trả lỗi đã định theo contract
  - Không có enrollment mới cho learner/course
  - Không có outbox event cho request R
```

Lỗi có thể được tạo bằng constraint PostgreSQL, dependency test fault injection hoặc một hành vi lỗi nội bộ rõ ràng. Nếu mock toàn bộ repository, bạn chỉ kiểm tra đường exception Java, không chứng minh transaction PostgreSQL rollback. Hãy xác định rõ cái gì chạy thật trong test lỗi.

## 12. Side effect bất đồng bộ: không đọc quá sớm hoặc đo sai thứ cần đo

Một số API không hoàn tất tất cả tác dụng phụ trước khi trả response:

- `202 Accepted`: hệ thống chỉ nhận một lệnh và xử lý sau.
- `201 Created`: enrollment đã commit nhưng publisher/consumer Kafka chạy sau.
- HTTP request khởi tạo job, gửi event hoặc cập nhật read model theo eventual consistency.

Vì vậy, phải chia side effect thành **đồng bộ** và **bất đồng bộ**:

| Tác dụng phụ | Quan sát ngay sau HTTP? | Oracle thích hợp |
| --- | --- | --- |
| Enrollment commit trong request transaction | Thường có sau response thành công, nếu API đồng bộ đúng contract | PostgreSQL query sau request |
| Outbox insert trong cùng transaction | Có thể quan sát sau commit | Query outbox theo request/aggregate |
| Kafka publish bởi background worker | Không bảo đảm hoàn tất ngay | Consumer probe tại Kafka, đợi có timeout |
| Consumer cập nhật quyền truy cập | Phụ thuộc thời gian xử lý | Query DB/read model sau tín hiệu xử lý |
| External HTTP API được gọi bất đồng bộ | Không bảo đảm khi response trả về | Stub request journal + điều kiện hoàn tất |
| Cache invalidation theo event | Có thể cần thời gian | Đọc lại sau signal/eventual condition |

### Đợi điều kiện thay vì ngủ cố định

Với Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Integer grants = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM access_grants
            WHERE enrollment_id = ?
            """,
            Integer.class, enrollmentId
        );
        assertThat(grants).isEqualTo(1);
    });
```

Ví dụ giả định consumer ghi một bản ghi `access_grants` và test đã kích hoạt producer/consumer thật; cần dependency Awaitility và import `Duration`. Điều kiện chờ phải quan sát trạng thái nghiệp vụ, không dùng `Thread.sleep(2000)` rồi hy vọng worker đã xong.

**Đối với assertion “không có side effect”:** việc đọc `COUNT(*)=0` ngay sau gửi event không đủ. Cần tín hiệu chứng minh message **đã được xử lý hoặc đã chuyển sang DLQ/ack theo hợp đồng**, sau đó mới kết luận một bản ghi không xuất hiện. Nếu không, test có thể xanh vì listener chưa chạy.

## 13. Outbox khác với Kafka: hai ranh giới cần bằng chứng riêng

Một outbox row chỉ chứng minh service đã **ghi ý định phát event** vào DB. Nó chưa chứng minh producer đã serialize và gửi thành công đến Kafka. Thiết kế có thể tách thành hai bài integration test:

```mermaid
flowchart LR
    A["Test A: MockMvc POST"] --> B["EnrollmentService"]
    B --> DB[("PostgreSQL")]
    DB --> Q["Assert enrollment + outbox"]
    DB --> P["Test B: outbox publisher thật"]
    P --> K[("Kafka Testcontainer")]
    K --> Probe["Consumer probe"]
    Probe --> Z["Assert key/schema/eventId"]
```

**Test A** kiểm tra transaction và side effect trong database. **Test B** kiểm tra publisher → Kafka. Một test luồng kết hợp có thể bổ sung khi rủi ro integration tổng thể cao, nhưng không nhất thiết lặp mọi kịch bản ở cả hai mức.

Nếu hệ thống có cơ chế xóa outbox sau publish, đọc DB ngay có thể bắt gặp trạng thái không ổn định. Khi test A chỉ muốn kiểm tra ghi outbox, điều phối publisher ngoài scope một cách có chủ đích; khi test B cần publish thật, bật publisher và dùng Kafka probe làm oracle.

### Với consumer

Gửi record vào broker, đợi listener xử lý, assert side effect thực của consumer trong PostgreSQL hoặc HTTP stub. Gọi trực tiếp `consumer.handle(event)` có thể kiểm tra handler/service nhưng bỏ qua deserializer, topic, group và listener container, nên không đủ cho bài “Kafka consumer integration”.

## 14. External HTTP adapter: xác minh request thật tới stub

Một nghiệp vụ ghi danh có thể cần gọi API đối tác để cấp quyền tài liệu học. Không nên gọi production trong CI chỉ để tạo fixture hoặc thử lỗi.

Thay vào đó:

1. Giữ HTTP client adapter thật trong Spring context.
2. Cấu hình `base-url` qua `@DynamicPropertySource` hoặc property test trỏ đến WireMock/MockWebServer.
3. Stub server trả `200`, `429`, `503`, timeout hoặc JSON sai theo kịch bản.
4. Sau HTTP inbound hoặc consumer action, xác minh **request journal** của stub: method, URL, header, body, số lần retry.
5. Query DB hoặc service state để kiểm tra kết quả nghiệp vụ của lỗi/thành công đó.

```text
HTTP inbound → Controller → Service → PartnerHttpClient thật
                                            |
                                            v
                                   HTTP stub server
                                            |
                          Assert request method/path/body/header
                          Assert DB effect / error mapping
```

Nếu mock chính `PartnerHttpClient` và `verify(client).grantAccess(...)`, bạn chưa kiểm tra URL, HTTP serialization, header auth hoặc retry. Đây có thể là unit/component test đúng phạm vi, nhưng chưa phải kiểm thử giao thức outbound HTTP.

## 15. Những lỗi oracle và fixture khiến test vẫn xanh giả

| Anti-pattern | Vì sao không đáng tin? | Cách sửa |
| --- | --- | --- |
| Chỉ `andExpect(status().isCreated())` | Response không chứng minh DB commit | Query entity và outbox sau request |
| `verify(mockRepository).save(...)` | Không có SQL hay transaction thật | Dùng repository/DB thật; assert durable state |
| Test tự insert enrollment rồi query tìm thấy | Đang chứng minh fixture của test, không phải HTTP | Chỉ seed learner/course; enrollment phải do API tạo |
| `COUNT(*)` toàn bảng | Dính dữ liệu còn sót hoặc test song song | Query theo learner/course/request/aggregate ID |
| Dùng service query có cùng cache lỗi với command | Hai đường có thể đồng thuận sai | Bổ sung JDBC/DB oracle độc lập |
| `@Transactional` bọc API test | Có thể đọc thay đổi chưa commit | Tách transaction test khỏi request |
| JPA `save()` nhưng không flush/commit khi đo constraint | Lỗi constraint có thể chưa lộ | Flush khi cần; kiểm tra DB/transaction đúng |
| Assert outbox count = 0 khi publisher đã xóa event | Không phân biệt “chưa sinh” và “đã publish rồi xóa” | Dùng request ID + event history/Kafka probe |
| Read Kafka consumer side effect ngay sau produce | Listener có thể chưa chạy | Awaitility hoặc tín hiệu hoàn tất |
| Negative assertion ngay sau request `202` | Job chưa xử lý, nên số 0 không có ý nghĩa | Đợi job terminal state rồi kiểm tra |
| Sử dụng chung learner/course ID cố định | Test bị phụ thuộc thứ tự, unique conflict | Tạo UUID riêng và cleanup đúng phạm vi |
| Mock service trong bài tự nhận API-to-DB | Bỏ qua boundary Controller → Service → DB | Dùng Spring bean thật cho thành phần cần kiểm tra |
| Tắt security để test `403` | Không kiểm tra quyền thật | Chạy filter/policy, thiết lập principal có chủ đích |
| Gọi HTTP server nhưng không theo dõi async worker | Background job có thể sửa DB sau cleanup | Chờ tác vụ xong, cố định lifecycle |

## 16. Tổ chức test ổn định trong Spring TestContext và CI

### 16.1. Context cache và Testcontainers lifecycle

Spring TestContext có thể cache `ApplicationContext` giữa các test class có cấu hình tương đương. Nếu class A dùng PostgreSQL container A rồi container dừng nhưng context vẫn được cache, class B có thể nhận datasource trỏ container đã dừng.

Giải pháp không phải xóa database trong mọi `@AfterEach`. Cần **đồng bộ lifecycle** giữa container và context: dùng context riêng khi container khác nhau, hoặc container sống đủ lâu cho các class chia sẻ context. `@DirtiesContext` chỉ dùng ở điểm thực sự cần, vì nó làm khởi tạo lại context và không tự dọn Kafka/DB bên ngoài.

### 16.2. Fixture và cleanup

- Mỗi test tạo UUID riêng, không dựa vào bản ghi của test trước.
- Nếu cần dọn DB, xóa theo ID fixture với thứ tự phù hợp khóa ngoại; hoặc dùng database/schema riêng.
- Không `TRUNCATE ... CASCADE` toàn bảng khi nhiều test chạy song song trên cùng DB.
- Không dùng `@Sql` seed có ID cố định cho mọi method trên cùng database mà không quản lý duplicate/cleanup.
- Khi dùng external HTTP stub hoặc Kafka consumer probe, reset/đóng đúng tài nguyên mà test sở hữu.

### 16.3. Tag và pipeline

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentHttpSideEffectsIT {
    // Test HTTP -> DB thật.
}
```

Gradle có thể dùng `useJUnitPlatform { includeTags("integration") }` cho task `integrationTest`; Maven có thể dùng Failsafe và convention `*IT`. **Tag và suffix không tự làm test chạy:** phải cấu hình build/CI sao cho lớp được discover, thực thi và fail pipeline khi assertion sai.

Kiểm tra báo cáo có số test đã chạy, skipped, failures. Khi lỗi, lưu Spring context stack trace, database migration logs, Testcontainers logs và correlation ID của fixture; không log password, token hoặc dữ liệu người dùng thật.

### 16.4. Test nhanh và test rộng

| Nhóm | Đường được kiểm tra | Mục tiêu |
| --- | --- | --- |
| Unit / web slice | Controller với service mock; business rule thuần | Phản hồi nhanh, lỗi được khoanh vùng |
| Persistence slice | Repository → PostgreSQL | Mapping, SQL, constraint |
| API-to-DB integration | HTTP/MVC → service → PostgreSQL/outbox | Tác dụng phụ và commit/rollback |
| Messaging integration | Publisher/consumer → Kafka | Topic, payload, retry, idempotency |
| HTTP adapter integration | Client thật → WireMock | Request, response, timeout |
| Staging smoke | App triển khai → dependencies sandbox | Network, TLS, credentials, topology |

Không nhất thiết chạy một “siêu test” đi qua mọi dependency cho mọi kịch bản. Chọn một số hành trình đại diện cho full integration, còn các lỗi cụ thể giữ ở đúng tầng thấp nhất có thể phát hiện chính xác.

## 17. Chẩn đoán khi HTTP đúng mà side effect sai

Hãy khoanh vùng theo trình tự:

```mermaid
flowchart TD
    A["HTTP status/body đúng<br/>nhưng DB/event sai"] --> B{"Request đã đi qua service thật?"}
    B -->|Không| C["Kiểm tra mock / web slice / bean override"]
    B -->|Có| D{"Transaction và DB thực?"}
    D -->|Không chắc| E["Kiểm tra @Transactional test,<br/>datasource, migration, proxy"]
    D -->|Có| F{"Tác dụng phụ đồng bộ hay async?"}
    F -->|Đồng bộ| G["So sánh enrollment + outbox theo ID"]
    F -->|Async| H["Đợi event/job terminal signal,<br/>query DB/Kafka/HTTP stub"]
    C --> I["Sửa đúng ranh giới, chạy lại"]
    E --> I
    G --> I
    H --> I
```

| Triệu chứng | Khả năng cao | Kiểm tra đầu tiên |
| --- | --- | --- |
| `201` nhưng không có enrollment | Mock service, repository không commit, datasource sai | Bean thật và query JDBC cùng DB |
| Enrollment có nhưng outbox rỗng | Outbox writer không chạy, transaction khác, publisher đã xóa | Bean graph, request ID, lifecycle publisher |
| `409` nhưng hai enrollment còn tồn tại | Race hoặc thiếu unique constraint | PostgreSQL migration/constraint, concurrent test |
| `400` nhưng row tăng | Service bị gọi trước validation hoặc event xử lý sai | Binding/filter, oracle theo ID |
| `403` nhưng dữ liệu đổi | Security check sau mutation hoặc transaction lỗi | Security filter/method policy và DB before/after |
| Test pass trong IDE, fail CI | Fixture dùng chung, Docker/ports, timing | IDs, context cache, container logs |
| Query JPA thấy entity nhưng query SQL độc lập không thấy | Chưa commit/flush, cùng persistence context | Transaction boundaries và thời điểm flush |
| `202` nhưng test đọc trạng thái cũ | Xử lý bất đồng bộ chưa xong | Poll trạng thái có timeout và xử lý terminal |
| Outbox có event nhưng Kafka không nhận | Publisher, serializer, topic hoặc broker lỗi | Kafka Testcontainers, producer logs, consumer probe |
| HTTP stub không thấy request | Adapter bị mock hoặc base URL sai | Cấu hình client/HTTP stub request journal |

Khi có lỗi, trước tiên phân biệt **bug ứng dụng**, **bug test/oracle** hay **bug hạ tầng**. Một test có thể thất bại do fixture thiếu khóa ngoại, nhưng đó không phải bằng chứng nghiệp vụ ghi danh sai; ngược lại, một test xanh với mock repository không phải bằng chứng PostgreSQL đúng.

## 18. Bài thực hành: thiết kế assertion cho năm kịch bản

Một nhóm phát triển có API:

```text
POST /api/enrollments
Request: learnerId, courseId
Response: 201 + id/status, 400, 403, hoặc 409
Side effects:
  - INSERT enrollments
  - INSERT outbox_events (EnrollmentCreated)
  - Publisher bất đồng bộ gửi Kafka
```

Nhóm hiện chỉ có:

```java
@Test
void enroll() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(validRequest))
        .andExpect(status().isCreated());
}
```

### Yêu cầu

Thiết kế assertion cho năm tình huống:

1. Ghi danh thành công.
2. Gửi lại request cùng learner/course nhưng request ID mới, theo contract `409`.
3. JSON invalid.
4. Learner không đủ quyền ghi danh.
5. Outbox insert thất bại trước commit; service phải rollback.

### Gợi ý đáp án

| Tình huống | Assertion response | Assertion side effect |
| --- | --- | --- |
| Thành công | `201`, ID và `ACTIVE` | Một enrollment đúng cặp ID; đúng một outbox event theo request/aggregate |
| Trùng | `409` | Vẫn một enrollment cũ; không có event theo request ID thứ hai |
| JSON sai | `400` | Không có enrollment cho fixture; không có event của request |
| Không đủ quyền | `403` | Bản ghi trước/sau không đổi; không có event mới |
| Outbox lỗi | Error code theo contract | Không có enrollment đã commit và không có event của request |

Ở tình huống thành công, nếu yêu cầu phải cấp quyền qua Kafka, bổ sung **test messaging** có broker thật và consumer probe; đừng suy luận message delivery chỉ từ outbox row. Nếu API sử dụng kết quả idempotent thay cho `409`, phải cập nhật expected HTTP và bất biến side effect tương ứng.

### Phát hiện assertion chưa đủ

Hãy xét:

```sql
SELECT COUNT(*) FROM enrollments
WHERE learner_id = :learnerId AND course_id = :courseId;
```

Nếu query trả 1 sau request bị từ chối, điều đó **không chứng minh request không tạo side effect**, bởi bản ghi có thể đã tồn tại trước request. Cần so sánh giá trị `BEFORE` và `AFTER`, kiểm tra event theo `requestId` và những trường khác không được thay đổi. Đây là lý do assertion **không có thay đổi** thường cần một oracle được thiết kế cẩn thận hơn happy path.

### Câu hỏi tự đánh giá

1. Vì sao `201 Created` chưa đủ chứng minh enrollment đã commit?
2. `verify(mockRepository).save(...)` có kiểm tra transaction PostgreSQL không?
3. Khi nào nên đọc side effect qua query service, repository và `JdbcTemplate`?
4. Vì sao query `COUNT(*)` toàn bảng làm test dễ phụ thuộc dữ liệu ngoài?
5. `@Transactional` trên một `MockMvc` integration test có thể tạo “xanh giả” như thế nào?
6. Cần chuẩn bị fixture gì để test duplicate theo business key mà không tự tạo enrollment của happy path?
7. Một dòng outbox có chứng minh Kafka consumer nhận message không?
8. Vì sao kiểm tra “không có event” ngay sau `202 Accepted` có thể vô nghĩa?
9. Test lỗi rollback phải kiểm tra những bảng/trạng thái nào?
10. Làm sao biết HTTP stub đã nhận request thật mà không mock chính HTTP client?

## 19. Checklist review một bài HTTP integration test

- [ ] Test mô tả **HTTP entry point** và side effects cần chứng minh.
- [ ] Response status, header và body được so với API contract.
- [ ] Controller, service, repository và transaction manager trong scope là bean thật.
- [ ] PostgreSQL Testcontainers đang được dùng thực; không vô tình trỏ H2/DB local.
- [ ] Schema/constraint từ migration phù hợp với môi trường triển khai.
- [ ] Fixture tạo ID riêng và không insert chính dữ liệu mà request phải tạo.
- [ ] Dùng correlation/request ID nếu cần đối chiếu event hoặc các tác động bất đồng bộ.
- [ ] Query kiểm tra DB theo business key/aggregate ID của kịch bản, không đếm toàn bảng.
- [ ] Assertion tích cực: dữ liệu đúng nội dung, đúng số lượng và trạng thái.
- [ ] Assertion tiêu cực: request bị từ chối không gây side effect mới hoặc thay đổi ngoài ý muốn.
- [ ] Không dùng transaction của test để thay bằng chứng commit/rollback của service.
- [ ] Nếu dùng JPA, đã cân nhắc flush và persistence context khi đọc kết quả.
- [ ] Nếu tác dụng phụ async, test chờ điều kiện hoàn tất có timeout thay vì sleep.
- [ ] Outbox, Kafka và external HTTP được kiểm chứng ở **những ranh giới khác nhau**.
- [ ] Context cache và lifecycle container không khiến test phụ thuộc thứ tự.
- [ ] CI thực sự chạy nhóm integration và giữ báo cáo, log khi lỗi.

## 20. Tổng kết

**Đối chiếu tác dụng phụ sau lời gọi HTTP** giúp biến một bài kiểm tra status code thành bằng chứng tích hợp có giá trị: request đi qua Spring MVC và service thật, repository ghi trạng thái đúng, transaction commit hoặc rollback theo hợp đồng, và outbox/event không bị tạo thiếu hay nhân đôi. Hãy chọn oracle độc lập ở service/repository/PostgreSQL theo mục tiêu, dùng UUID và request ID riêng cho fixture, phân biệt side effect đồng bộ với bất đồng bộ, không mock chính ranh giới cần chứng minh và không để test transaction che commit. Kết hợp JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers và assertion có phạm vi rõ ràng sẽ tạo một bộ kiểm thử API–service–database–messaging đáng tin cậy, ổn định trong CI.
