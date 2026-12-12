# Kiểm tra đầu vào không hợp lệ tại đúng ranh giới

## 1. Đầu vào không hợp lệ: lỗi xảy ra ở đâu?

Một hệ thống nhận dữ liệu từ nhiều nơi: HTTP request, message broker, database, file hoặc API đối tác. Cùng một giá trị có vẻ “sai” nhưng có thể vi phạm các **hợp đồng khác nhau**. Một chuỗi không thể chuyển thành UUID là lỗi định dạng dữ liệu ở adapter; một UUID hợp lệ nhưng trỏ tới khóa học đã đóng ghi danh là lỗi nghiệp vụ; hai request đồng thời tạo cùng một ghi danh có thể dẫn tới vi phạm ràng buộc duy nhất trong database.

Trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu của **kiểm thử tích hợp** là xác minh các thành phần thực sự phối hợp đúng qua API, service, database, messaging và phụ thuộc ngoài. Vì vậy, kiểm tra đầu vào không hợp lệ không dừng ở việc thấy HTTP trả `400`: còn phải xác định **ai có trách nhiệm từ chối dữ liệu, lỗi được ánh xạ thế nào và hệ thống có để lại tác động phụ không**.

Một nguyên tắc thiết kế quan trọng:

> **Đặt phép kiểm tra ở ranh giới sớm nhất có đủ thông tin và thẩm quyền để kết luận dữ liệu không hợp lệ; sau đó kiểm thử hệ quả tại các ranh giới tiếp theo nếu hợp đồng yêu cầu.**

Nguyên tắc này không có nghĩa là chỉ kiểm tra một lần. Một bất biến quan trọng như “không ghi danh trùng” có thể cần kiểm tra thân thiện ở service **và** unique constraint ở PostgreSQL để chống race condition.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại dữ liệu không hợp lệ thành lỗi cú pháp, cấu trúc, ngữ nghĩa nghiệp vụ, ràng buộc lưu trữ và lỗi hợp đồng từ hệ thống bên ngoài.
2. Xác định ranh giới và chủ thể chịu trách nhiệm từ chối từng loại lỗi.
3. Thiết kế test xác minh **phản hồi, lỗi, trạng thái dữ liệu và tác động phụ**.
4. Dùng JUnit, `MockMvc`, Spring TestContext và Testcontainers để kiểm thử các ranh giới thật.
5. Tạo fixture độc lập, kiểm tra rollback, nhánh bất đồng bộ và các tình huống cạnh tranh một cách ổn định trong CI.

## 2. Ví dụ xuyên suốt: API ghi danh khóa học

Giả sử một nền tảng học tập cung cấp endpoint:

```http
POST /api/enrollments
Content-Type: application/json

{
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222"
}
```

Hợp đồng **minh họa** của hệ thống:

- Hai trường `learnerId` và `courseId` bắt buộc, có dạng UUID.
- Người dùng đã xác thực phải có quyền ghi danh cho học viên tương ứng.
- Học viên và khóa học phải tồn tại; khóa học phải còn mở ghi danh.
- Mỗi cặp `(learnerId, courseId)` được ghi danh một lần.
- Với request thành công, API trả `201 Created`, tạo enrollment `ACTIVE` và lưu một event `EnrollmentCreated` trong outbox cùng transaction; publisher phát event sau commit.
- Với request bị từ chối, không được tạo enrollment hoặc outbox event mới.

Đây là hợp đồng được giả định để học cách thiết kế test, không phải quy tắc cố định cho mọi API. Ví dụ, một API idempotent có thể trả `200` hoặc `204` cho yêu cầu lặp, thay vì `409`. Khi triển khai trong sản phẩm, phải dùng hợp đồng thực tế.

Luồng xử lý có thể mô tả như sau:

```mermaid
flowchart TD
    Client["Client HTTP"] --> Auth["Security filter<br/>Xác thực, quyền truy cập"]
    Auth --> Parse["HTTP adapter<br/>JSON parser + request binding"]
    Parse --> Bean["Bean Validation<br/>DTO constraints"]
    Bean --> UseCase["Application/domain<br/>Điều kiện và bất biến nghiệp vụ"]
    UseCase --> Repo["Repository adapter + transaction"]
    Repo --> Pg[("PostgreSQL<br/>FK, UNIQUE, NOT NULL")]
    UseCase --> Outbox["Outbox cùng transaction"]
    Outbox --> Pg
    Pg --> Publisher["Publisher sau commit"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["Message consumer<br/>Schema + business validation"]
    Consumer --> External["HTTP client → API cấp quyền"]
```

Hình trên biểu diễn thứ tự trách nhiệm về mặt logic. Trong thực tế, Spring Security, body binding và controller advice có thể xử lý lỗi ở các điểm khác nhau trong request lifecycle; test phải quan sát đúng hành vi của cấu hình ứng dụng.

## 3. Bản đồ “đầu vào sai → ranh giới đúng”

| Dữ liệu hoặc tình huống | Ranh giới phát hiện phù hợp | Ví dụ phản hồi/xử lý | Vì sao kiểm ở đây? |
| --- | --- | --- | --- |
| JSON hỏng cú pháp, UUID không parse được | JSON parser/HTTP message converter | HTTP `400` | Chưa tạo được request DTO nên service chưa có dữ liệu hợp lệ để xử lý. |
| Thiếu `learnerId` hoặc `courseId` | DTO + Bean Validation (`@NotNull`) | HTTP `400` và thông báo trường lỗi | Kiểm được từ hình dạng request, không cần truy cập database. |
| Body đúng JSON nhưng không đúng media type được hỗ trợ | HTTP content negotiation | HTTP `415` cho Content-Type không hỗ trợ | Đây là vi phạm giao thức, không phải lỗi nghiệp vụ. |
| Không có phiên đăng nhập / không đủ quyền | Security adapter hoặc kiểm tra quyền theo ngữ cảnh | `401` / `403` theo hợp đồng | Không để service thực thi một lệnh chưa được phép. |
| Khóa học tồn tại nhưng đã đóng ghi danh | Application/domain service | Lỗi nghiệp vụ, ví dụ `409` hoặc `422` | Cần trạng thái nghiệp vụ hiện tại để ra quyết định. |
| UUID hợp lệ nhưng khóa học không tồn tại | Use case thông qua repository | `404` hoặc mã theo hợp đồng | DTO không thể suy ra sự tồn tại của thực thể. |
| Hai request tạo cùng một ghi danh | Service **và** unique constraint trong DB | Phản hồi lỗi/idempotent theo hợp đồng, không có bản ghi trùng | Kiểm tra ở service không tự ngăn được race condition. |
| Message thiếu `eventId` hoặc sai version | Consumer ingress + schema validation | Quarantine/DLQ hoặc retry theo phân loại lỗi | Message không đi qua HTTP adapter và cần chính sách ack riêng. |
| Server đối tác trả JSON không đúng schema | Outbound HTTP adapter | Chuyển thành lỗi phụ thuộc, ghi log/metric, thử lại nếu hợp lý | Đó là dữ liệu đối tác vi phạm contract, không phải request của client sai. |

### Phân biệt cú pháp, cấu trúc và ngữ nghĩa

**Cú pháp** là việc dữ liệu có thể đọc/giải mã được hay không: JSON thiếu dấu ngoặc, chuỗi UUID sai định dạng. **Cấu trúc** là các trường, kiểu và ràng buộc cục bộ của DTO: trường bắt buộc, độ dài, pattern, khoảng giá trị. **Ngữ nghĩa** là điều dữ liệu có ý nghĩa gì trong trạng thái nghiệp vụ: khóa học có nhận đăng ký hay không, học viên có đủ điều kiện hay không, ghi danh đã tồn tại hay chưa.

Không nên biến mọi điều kiện thành annotation ở DTO. Ví dụ, `@NotNull` có thể biết request thiếu `courseId`, nhưng không thể kết luận khóa học đó còn chỗ nếu chưa đọc trạng thái nghiệp vụ. Ngược lại, không nên tải cả service/database chỉ để nhận biết JSON sai cú pháp.

## 4. Thiết kế test bằng một “hợp đồng từ chối”

Mỗi negative scenario nên viết bằng dạng **Given–When–Then**, gồm cả tác động phụ:

```text
Given  Một request có learnerId thiếu và courseId đúng định dạng
When   Client POST /api/enrollments
Then   HTTP adapter từ chối theo hợp đồng (ví dụ 400)
And    Body lỗi xác định được trường learnerId
And    Use case không được gọi
And    Không có enrollment hoặc outbox mới
```

Với lỗi xác định được tại web adapter, `verifyNoInteractions(useCase)` là một assertion hữu ích: nó chứng minh request dừng tại ranh giới phù hợp. Tuy nhiên, khi service là mock, test đó **không chứng minh trạng thái database**. Nếu muốn chứng minh “không có bản ghi”, cần bài tích hợp API-to-database riêng với repository thật.

Thiết kế một ma trận trước khi viết code:

| Nhóm | Given (fixture) | When (đầu vào sai) | Then (quan sát) | Không được xảy ra |
| --- | --- | --- | --- | --- |
| Parsing | Endpoint nhận JSON | JSON thiếu dấu `}` | `400` (nếu hợp đồng quy định) | Không gọi use case |
| Binding | `courseId` đúng | `learnerId: "abc"` | `400`, lỗi parse | Không ghi DB |
| DTO validation | Body JSON hợp lệ | Bỏ `courseId` | `400`, lỗi trường | Không gọi use case |
| Authentication | Chưa đăng nhập | POST body hợp lệ | `401` theo security config | Không tiết lộ dữ liệu nội bộ |
| Authorization | Tài khoản không được phép ghi danh hộ | POST body hợp lệ | `403` theo policy | Không phát sinh ghi danh |
| Domain rule | Khóa học đã đóng | UUID hợp lệ | Mã lỗi nghiệp vụ theo contract | Không có enrollment/outbox |
| Uniqueness | Đã tồn tại ghi danh | POST cặp ID cũ | Lỗi/idempotent theo contract | Không có hàng/sự kiện trùng |
| Concurrency | Chưa ghi danh | Hai request đồng thời cùng cặp | Tối đa một enrollment | Không phá vỡ invariant |
| Message schema | Consumer đang chạy | Event thiếu field bắt buộc | Phân loại message invalid, xử lý theo policy | Không gọi API cấp quyền |
| External response | HTTP stub trả payload sai | Client gọi API đối tác | Lỗi hợp đồng phụ thuộc | Không đánh dấu cấp quyền thành công giả |

Một phép thử tốt xác minh đúng **thứ tự tác động**: dữ liệu lỗi nên bị chặn trước ranh giới không cần thiết, còn dữ liệu qua được ranh giới trước phải bị chặn ở ranh giới có đủ ngữ cảnh.

## 5. Ranh giới HTTP: kiểm tra parser, binding và Bean Validation

### 5.1. DTO có ràng buộc phù hợp

Ví dụ với Spring MVC và Jakarta Bean Validation:

```java
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public record CreateEnrollmentRequest(
    @NotNull UUID learnerId,
    @NotNull UUID courseId
) {}

@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentUseCase useCase;

    EnrollmentController(EnrollmentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @Valid @RequestBody CreateEnrollmentRequest request) {
        EnrollmentResult result = useCase.enroll(
            request.learnerId(), request.courseId());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new EnrollmentResponse(result.id(), "ACTIVE"));
    }
}
```

Đoạn code mang tính minh họa: `EnrollmentUseCase`, `EnrollmentResult` và `EnrollmentResponse` là các kiểu do ứng dụng định nghĩa; cần các import Spring MVC và response type tương ứng. `@NotNull` kiểm tra sự có mặt sau khi binding, còn `UUID` khiến Jackson từ chối chuỗi không chuyển đổi được theo cấu hình mặc định. Cần dependency `spring-boot-starter-validation` để kích hoạt Bean Validation trong Spring Boot.

Tránh nhầm: `@NotBlank` dành cho chuỗi ký tự (ví dụ `String code`), **không phù hợp cho `UUID`**. Nếu field là `int` nguyên thủy, JSON thiếu trường có thể trở thành `0`, vì vậy khi cần phân biệt “thiếu” với giá trị số `0`, nên dùng wrapper như `Integer` và `@NotNull` kết hợp `@Min` khi thích hợp.

### 5.2. Unit phạm vi web với `@WebMvcTest` và `MockMvc`

Test này tập trung vào ranh giới nhận HTTP, không khởi động repository hoặc broker:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(EnrollmentController.class)
class EnrollmentWebValidationTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void missingCourseIdIsRejectedBeforeUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"11111111-1111-4111-8111-111111111111"}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }

    @Test
    void malformedUuidIsRejectedDuringHttpBinding() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"not-a-uuid",
                      "courseId":"22222222-2222-4222-8222-222222222222"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }

    @Test
    void brokenJsonIsRejectedByHttpMessageConverter() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"learnerId\":"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

Các ví dụ sử dụng API `@MockitoBean` của Spring Framework 6.2+ (thường có trong Spring Boot 3.4+); trên phiên bản Spring Boot cũ hơn có thể gặp `@MockBean`. `@WebMvcTest` với Spring Security đang bật cần cung cấp identity hợp lệ hoặc cấu hình security test sao cho request đi được đến controller; nếu nhận `401/403` ngay ở filter thì bài test chưa kiểm tra validation của DTO.

Để xác minh **response body** đúng contract (mã lỗi ổn định, field path, thông báo có thể dùng bởi client), bổ sung `jsonPath` theo định dạng lỗi thực sự của ứng dụng. Không phụ thuộc nguyên văn thông điệp mặc định của framework nếu yêu cầu đa ngôn ngữ hoặc framework version có thể làm đổi câu chữ. Nếu dùng RFC 9457 Problem Details, ưu tiên assert `status`, `type`, `title` và mã lỗi riêng đã ổn định; extension chứa field errors là quy ước của ứng dụng.

### 5.3. Kiểm tra ưu tiên lỗi và content type

Một request thiếu authentication **và** sai JSON có thể bị chặn ở Spring Security trước khi parser chạy. Không đặt kỳ vọng `400` nếu hợp đồng an ninh yêu cầu `401`. Khi kiểm tra validation, tạo request có principal hợp lệ. Khi kiểm tra security, dùng request đủ hợp lệ về hình dạng để xác minh lỗi đúng tầng.

Với `Content-Type: text/plain` gửi tới endpoint chỉ nhận JSON, kết quả thường là `415 Unsupported Media Type`; đừng gom hết vào `400`. Tương tự, method không hỗ trợ có thể cho `405`. Cần quyết định phản hồi theo giao thức và hợp đồng public API, rồi viết assertions tương ứng.

## 6. Ranh giới nghiệp vụ: DTO hợp lệ nhưng lệnh phải bị từ chối

Khi UUID đã parse được và request có đủ trường, việc ghi danh có hợp lệ hay không còn phụ thuộc trạng thái hiện tại của learner, course, quyền truy cập và enrollment đã có.

Ví dụ phân loại:

- `courseId` là UUID hợp lệ nhưng không tìm thấy khóa học: một kết quả nghiệp vụ “not found”, có thể ánh xạ `404` theo contract.
- Khóa học có trạng thái `CLOSED`: quy tắc không cho ghi danh; có thể ánh xạ `409` hoặc `422` tùy thiết kế API.
- Ghi danh đã tồn tại: có thể từ chối với `409`, hoặc coi request lặp là idempotent theo thiết kế.
- Người dùng không được ghi danh hộ học viên: phải tôn trọng quyết định authorization và tránh lộ thông tin về tài nguyên không được phép truy cập.

### Đặt điều kiện đúng lớp

```mermaid
sequenceDiagram
    participant C as Client
    participant W as Web adapter
    participant S as Enrollment service
    participant R as Repository adapter
    participant D as PostgreSQL

    C->>W: POST có UUID đúng định dạng
    W->>S: enroll(learnerId, courseId)
    S->>R: findCourse(courseId)
    R->>D: SELECT course
    D-->>R: course.status=CLOSED
    R-->>S: Course(CLOSED)
    S-->>W: EnrollmentClosedException
    W-->>C: Mã lỗi nghiệp vụ theo contract
    Note over S,D: Không INSERT enrollment / outbox
```

Trong test ứng dụng, hãy kiểm tra **kết quả nghiệp vụ** và tương tác với repository ở phạm vi phù hợp. Trong test tích hợp API-to-database, cần dùng database thật và xác minh không có enrollment/outbox được commit. Nếu chỉ mock repository, bạn mới chứng minh nhánh logic của service với dữ liệu giả định.

**Đừng dùng Bean Validation để quyết định quy tắc cần database.** Một validator tùy biến tự query database từ DTO có thể làm tăng coupling, khó kiểm soát transaction, và che mất race condition. Những quy tắc cần dữ liệu nghiệp vụ thay đổi theo thời gian thường thích hợp hơn ở application/domain service, với bảo đảm cần thiết bổ sung ở database.

## 7. Ranh giới database: bất biến không được phụ thuộc kiểm tra trước khi ghi

### 7.1. Vì sao kiểm tra `exists` chưa đủ?

Giả sử hai request cùng lúc gọi `existsByLearnerIdAndCourseId`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as PostgreSQL
    A->>D: SELECT có ghi danh chưa?
    D-->>A: Chưa
    B->>D: SELECT có ghi danh chưa?
    D-->>B: Chưa
    A->>D: INSERT learnerId, courseId
    D-->>A: Commit thành công
    B->>D: INSERT cùng cặp ID
    D-->>B: Vi phạm UNIQUE
```

Nếu database thiếu ràng buộc duy nhất, cả hai request có thể tạo dữ liệu trùng. Vì thế, schema cần một unique constraint hoặc cơ chế đồng bộ phù hợp với invariant:

```sql
ALTER TABLE enrollments
ADD CONSTRAINT uq_enrollments_learner_course
UNIQUE (learner_id, course_id);
```

Ứng dụng cần ánh xạ vi phạm constraint thành kết quả nghiệp vụ theo contract, có cân nhắc transaction rollback. Không nên trả chi tiết SQL hoặc tên bảng ra client. Bài test cạnh tranh nên xác minh **trạng thái cuối cùng**, không ràng buộc request nào thắng.

### 7.2. Ví dụ integration test với PostgreSQL Testcontainers

Test sau giả định project đã có controller, service, migration, outbox và hai bảng fixture `learners(id, email)`, `courses(id, code, status)`. Đây là ví dụ định hướng để áp dụng vào ứng dụng có schema tương ứng:

```java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class EnrollmentInvalidInputIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    UUID learnerId;
    UUID courseId;

    @BeforeEach
    void fixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "CLOSED");
    }

    @Test
    void closedCourseIsRejectedWithoutPersistenceSideEffects()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"%s","courseId":"%s"}
                    """.formatted(learnerId, courseId)))
            .andExpect(status().isConflict());

        Integer enrollments = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
            )
            """,
            Integer.class, learnerId, courseId);

        assertThat(enrollments).isZero();
        assertThat(events).isZero();
    }
}
```

**Giải thích phạm vi:** `MockMvc` gọi chuỗi Spring MVC trong cùng process, không mở HTTP socket thật. `@SpringBootTest` dựng application context, còn `PostgreSQLContainer` dùng engine database thật. Nếu project có bảo mật, phải tạo principal test đúng quyền để request không bị chặn trước service. Nếu ứng dụng cần Kafka để khởi động context, có thể cung cấp broker test hoặc cấu hình riêng để cô lập publisher, nhưng **outbox writer và database phải chạy thật** trong bài này.

**Giới hạn của assertion outbox ở trên:** truy vấn theo `aggregate_id` chỉ phát hiện event gắn với enrollment đã tồn tại. Nếu bug ghi ra outbox event mồ côi trước khi thất bại, truy vấn đó không tìm thấy. Trong dự án, nên thiết kế outbox có `commandId`/`correlationId` hoặc dữ liệu payload truy vết đủ tốt; rồi assert trực tiếp không có event ứng với request bị từ chối, kể cả khi không có enrollment. Điều này minh họa lý do **chọn oracle độc lập với lỗi muốn bắt**.

### 7.3. Kiểm tra rollback và độc lập transaction

Nếu dịch vụ ghi enrollment thành công nhưng thất bại khi ghi outbox, transaction đúng phải rollback cả hai. Một bài kiểm thử tích hợp có thể tạo lỗi có kiểm soát ở điểm ghi outbox (ví dụ schema constraint hoặc dependency trong test), sau đó kiểm tra enrollment không tồn tại sau request.

Không đặt `@Transactional` lên toàn bộ API integration test chỉ để rollback dữ liệu nếu mục tiêu là chứng minh commit. Với `MockMvc` cùng thread, transaction của test có thể bọc transaction nghiệp vụ làm test “xanh giả”. Với HTTP server thật chạy ở thread khác, rollback của test lại không nhất thiết rollback request. Dùng database dành riêng cho test, fixture ID riêng và cleanup có kiểm soát theo các bảng liên quan.

## 8. Ranh giới messaging: message không hợp lệ khác request HTTP sai

Message consumer có **hợp đồng đầu vào riêng**, thường gồm topic, headers, key, schema/version, `eventId`, `aggregateId`, thời gian và payload. Consumer có thể nhận dữ liệu bị lặp, sai phiên bản, thiếu trường hoặc tham chiếu tới một thực thể chưa tồn tại do thứ tự xử lý bất đồng bộ.

Đừng mặc định tất cả message không hợp lệ đều cần retry:

| Trường hợp | Phân loại | Hướng xử lý có thể áp dụng |
| --- | --- | --- |
| JSON không giải mã được, thiếu trường bắt buộc | Lỗi không khôi phục được nếu payload không đổi | Ghi log/metric không chứa dữ liệu nhạy cảm, đưa vào DLQ/quarantine theo policy. |
| Schema version không được hỗ trợ | Lỗi tương thích hợp đồng | Từ chối hoặc chuyển tuyến tới bộ xử lý tương thích. |
| DB tạm mất kết nối | Lỗi hạ tầng có thể khôi phục | Retry có backoff, giới hạn và giám sát. |
| Event đã xử lý trước đó | Tình huống lặp bình thường | Idempotency theo `eventId`, không tạo tác động lặp. |
| Thực thể phụ thuộc chưa xuất hiện | Có thể là race/eventual consistency | Xử lý theo chính sách order/retry; không đoán nguyên nhân chỉ từ một lần đọc. |

### Mô hình kiểm thử consumer

```mermaid
flowchart LR
    Fixture["JUnit gửi event thử nghiệm"] --> Kafka[("Kafka Testcontainer")]
    Kafka --> Consumer["Consumer + schema validation"]
    Consumer -->|Hợp lệ| Effect["Ghi trạng thái hoặc gọi adapter"]
    Consumer -->|Không thể xử lý| DLQ["DLQ / quarantine theo policy"]
    Consumer -->|Lỗi tạm thời| Retry["Retry giới hạn"]
```

Với test tích hợp messaging:

1. **Given:** Kafka container, topic test, consumer group riêng và fixture `eventId` duy nhất.
2. **When:** publish event thiếu `eventId` hoặc sai schema.
3. **Then:** message được phân loại đúng, không tạo side effect nghiệp vụ; kiểm tra DLQ/quarantine hoặc trạng thái theo policy.
4. **And:** event hợp lệ đến sau vẫn có thể xử lý; không bị một poison message làm kẹt vô hạn.

Vì consumer chạy bất đồng bộ, dùng Awaitility hoặc cơ chế quan sát với timeout hữu hạn để đợi **điều kiện cụ thể**. Không dùng `Thread.sleep` cứng và không coi “không thấy event ngay” là bằng chứng từ chối thành công. Khi xác minh *không có side effect*, cần một tín hiệu kết thúc xử lý đáng tin như record đã chuyển DLQ hoặc offset/processing status đã được commit, rồi mới assert trạng thái cuối.

## 9. Ranh giới HTTP đối tác: dữ liệu đối tác sai không phải lỗi của client

Một hệ thống có thể gửi lệnh ghi danh hợp lệ rồi gọi HTTP API bên ngoài để cấp quyền học tài liệu. Nếu đối tác trả `200` nhưng JSON thiếu trường `accessId`, lỗi nằm ở **hợp đồng phản hồi của đối tác** và outbound adapter phải xử lý được.

Các test nên dùng HTTP client adapter thật cùng WireMock hoặc HTTP stub server để mô phỏng:

| Stub response từ đối tác | Assertion cần kiểm tra |
| --- | --- |
| `200` và JSON đúng schema | DTO/adapter chuyển đổi đúng, cập nhật trạng thái cấp quyền theo contract. |
| `200` nhưng JSON thiếu trường bắt buộc | Không ghi nhận cấp quyền thành công; tạo lỗi giải mã/validation có thể chẩn đoán. |
| `400` do client nội bộ gửi request sai | Xem lại mapping outbound request; không vô điều kiện retry lỗi cố định. |
| `429` hoặc `503` | Retry/backoff hữu hạn và fallback theo policy, không tạo vòng lặp vô tận. |
| Timeout hoặc ngắt kết nối | Áp dụng connect/read timeout; duy trì trạng thái có thể phục hồi hoặc báo lỗi đúng contract. |

Khi API đối tác trả dữ liệu không hợp lệ, không nên tự động trả `400 Bad Request` cho client ban đầu vì request của client có thể hoàn toàn đúng. Tùy kiến trúc đồng bộ/bất đồng bộ, hệ thống có thể trả lỗi gateway/dependency phù hợp, hoặc giữ trạng thái pending và retry theo policy. Điều quan trọng là **không báo thành công giả** và phải phân loại được nguyên nhân.

Test với stub xác minh outbound adapter gửi URL, headers, authentication và body chính xác, cũng như diễn giải response đúng. Nó không chứng minh server đối tác ngoài đời tuân thủ contract: cần contract test hoặc smoke test có kiểm soát khi tích hợp thật.

## 10. Các cặp tình huống dễ nhầm và cách viết assertion

### Cặp 1: “Trường ID sai định dạng” so với “ID không tồn tại”

- **Sai định dạng:** `"courseId":"XYZ"` không thể chuyển thành UUID; ranh giới HTTP binding cần từ chối và service không được gọi.
- **Đúng định dạng nhưng không tồn tại:** UUID hợp lệ, request đi vào service; repository trả không tìm thấy, service chuyển thành lỗi nghiệp vụ theo contract.

Không nên viết chung một negative test rồi gắn tên “invalid ID”. Hai trường hợp phát hiện ở những ranh giới khác nhau và cần các assertions khác nhau.

### Cặp 2: “Ghi danh trùng” so với “Hai request đồng thời”

- **Trùng tuần tự:** tạo enrollment trước, gửi lại request cùng cặp ID và kiểm tra hành vi idempotent/`409` đã thỏa thuận; số bản ghi và event không tăng.
- **Đồng thời:** hai lệnh khởi động qua barrier hoặc synchronization có kiểm soát; kiểm tra **tối đa một** enrollment cho cùng cặp và trạng thái phản hồi phù hợp. Không khẳng định request cụ thể nào thắng và không dùng sleep để điều phối.

### Cặp 3: “Không có side effect” so với “rollback đúng”

- **Bị từ chối trước khi ghi:** không có thay đổi vì lệnh chưa vào service hoặc đã bị chặn trước persistence.
- **Rollback đúng:** lệnh có thể đã gọi INSERT nhưng transaction thất bại trước commit; kiểm tra database sau khi transaction kết thúc để bảo đảm **không còn** dữ liệu.

Hai kết quả nhìn giống nhau ở database, nhưng xác minh rollback cần fault injection đúng vị trí và transaction thật.

### Cặp 4: “Message không hợp lệ” so với “phụ thuộc tạm hỏng”

- Schema không giải mã được: retry cùng payload thường không sửa được lỗi; cần phân loại non-retryable.
- Database/HTTP service tạm không sẵn sàng: có thể retry với giới hạn, bảo đảm idempotency và không tạo tác động kép.

Trong test, quan sát số lần thử, chính sách chuyển DLQ, tiến độ của các message sau và trạng thái cuối.

## 11. Thiết kế fixture và test ổn định trong CI

Đầu vào sai thường đi kèm nhiều nhánh xử lý. Để bộ test đáng tin cậy:

1. **Mỗi kịch bản có fixture tự chứa.** Khóa học `CLOSED` phải được tạo tường minh, không phụ thuộc một test trước đó từng đổi trạng thái.
2. **Phân biệt dữ liệu hợp lệ ở các tầng trước.** Muốn kiểm tra domain, hãy gửi JSON đúng cú pháp, đúng kiểu và có principal đủ quyền. Muốn kiểm tra DB constraint, hãy qua được validation của API/service.
3. **Tạo ID riêng cho từng test.** Dùng UUID hoặc namespace độc lập; với Kafka, dùng `eventId`, consumer group và correlation ID riêng.
4. **Xác minh trạng thái cuối ở nguồn dữ liệu thật.** Khi hợp đồng yêu cầu không ghi DB, kiểm tra enrollment, outbox và những bảng liên quan sau request bằng JDBC/repository, thay vì chỉ nhìn status code.
5. **Tránh test phụ thuộc đồng hồ và thứ tự chạy.** Với business rule có ngày hết hạn, sử dụng `Clock` có thể điều khiển; với xử lý bất đồng bộ, đợi điều kiện có timeout.
6. **Không giữ transaction kiểm thử che transaction sản phẩm.** Đặc biệt với API-to-DB integration test, phân biệt rõ fixture setup, commit của use case và cleanup.
7. **Quản lý context/container lifecycle.** Spring TestContext có thể cache application context; hãy bảo đảm datasource không trỏ đến container đã dừng. Chạy PostgreSQL/Kafka qua Testcontainers trên runner có Docker và đủ tài nguyên.
8. **Giữ thông tin lỗi an toàn.** Assert mã lỗi và `field path` ổn định; không xuất stack trace, SQL, secret hoặc thông tin về tài nguyên không được phép truy cập cho client.

### Checklist khi review một negative integration test

| Câu hỏi | Dấu hiệu bài test đạt yêu cầu |
| --- | --- |
| Dữ liệu sai vi phạm hợp đồng nào? | Tên test và Given/When thể hiện đúng lớp cú pháp, cấu trúc, nghiệp vụ hay hạ tầng. |
| Ranh giới nào cần phát hiện? | Test chạy thật thành phần cần kiểm chứng; mock/stub nằm ngoài ranh giới ấy. |
| Vì sao request bị từ chối? | Assert lỗi/mã trạng thái đúng contract, không chỉ “khác `2xx`”. |
| Có làm thay đổi hệ thống không? | Kiểm tra enrollment, outbox, tác động consumer hoặc HTTP call khi cần. |
| Có xử lý được concurrency và retry không? | Trạng thái cuối đúng, event idempotent, retry hữu hạn. |
| Có tái hiện trong CI không? | Fixture độc lập, container xác định, timeout có giới hạn, log rõ nguyên nhân. |

## 12. Bài thực hành thiết kế tình huống

Hãy thiết kế bộ negative test cho hệ thống giả định ở mục 2. Yêu cầu: với mỗi trường hợp, ghi rõ **ranh giới, fixture, công cụ và oracle**:

| Trường hợp | Ranh giới ưu tiên | Công cụ gợi ý | Assertion tối thiểu |
| --- | --- | --- | --- |
| Thiếu `courseId` | HTTP Bean Validation | `@WebMvcTest`, `MockMvc` | `400`, service không được gọi |
| `courseId` sai định dạng | HTTP binding | `MockMvc` | `400`, không đi vào use case |
| Khóa học `CLOSED` | Service ↔ PostgreSQL | `@SpringBootTest`, Testcontainers | Mã lỗi nghiệp vụ, không enrollment/outbox |
| Ghi danh trùng | Service + DB unique constraint | PostgreSQL Testcontainers | Không tạo bản ghi/sự kiện trùng |
| Ghi outbox thất bại giữa transaction | Transaction boundary | Spring TestContext + fault injection | Cả enrollment/outbox rollback |
| Message thiếu `eventId` | Kafka consumer ingress | Kafka Testcontainers | DLQ/handling theo policy, không side effect |
| API đối tác trả JSON thiếu `accessId` | Outbound HTTP adapter | WireMock/HTTP stub | Không báo cấp quyền thành công |

**Thử mở rộng:** với cùng một `courseId` hợp lệ nhưng không tồn tại trong DB, vì sao không thể dùng riêng `@NotNull` hoặc `@Pattern` để kết luận? Hãy viết một test `@WebMvcTest` cho sai định dạng UUID và một test API-to-DB cho UUID hợp lệ nhưng không tồn tại; so sánh hành vi quan sát được tại hai ranh giới.

## 13. Tổng kết

Kiểm tra đầu vào không hợp lệ ở đúng ranh giới giúp tránh gọi những thành phần không cần thiết, định vị lỗi rõ hơn và bảo vệ tính nhất quán dữ liệu. HTTP parser và Bean Validation bảo vệ hợp đồng nhận request; application/domain bảo vệ quy tắc nghiệp vụ; database bảo vệ invariant dưới concurrent requests; consumer và outbound adapter bảo vệ hợp đồng với messaging và hệ thống ngoài. **Integration test đáng tin phải chứng minh ranh giới thực sự hoạt động, lỗi được ánh xạ đúng, và không xuất hiện tác động phụ trái hợp đồng.** Dùng JUnit, Spring TestContext, Testcontainers, fixture riêng và kiểm soát transaction để các bằng chứng đó lặp lại ổn định trong CI.
