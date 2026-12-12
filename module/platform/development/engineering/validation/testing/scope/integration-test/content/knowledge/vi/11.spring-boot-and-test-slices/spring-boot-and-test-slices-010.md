# Nhận diện test pass ở slice nhưng thất bại khi ghép toàn ứng dụng

## 1. Bài toán: từng mảnh đều xanh, luồng nghiệp vụ vẫn hỏng

Trong Spring Boot, một bài `@WebMvcTest` có thể chứng minh controller nhận JSON đúng và trả `201 Created` khi service mock trả kết quả thành công. Một bài `@DataJpaTest` khác có thể chứng minh entity được ánh xạ đúng và repository lưu được bản ghi. Nhưng khi client thực sự gửi `POST /api/enrollments`, ứng dụng vẫn có thể trả `500`: cấu hình service thiếu bean, transaction không ghi outbox cùng enrollment, security chặn request hoặc PostgreSQL thực không chấp nhận SQL.

**Hai bài test slice xanh không suy ra cả hệ thống ghép lại sẽ xanh.** Chúng chỉ chứng minh những hợp đồng có mặt trong từng phần được nạp. Những lỗi nằm trên **đường nối giữa các slice** hoặc trong auto-configuration bị loại khỏi slice có thể chỉ xuất hiện khi khởi động và thực thi toàn bộ ứng dụng.

Ví dụ ghi danh học viên:

- `EnrollmentController` nhận request hợp lệ, chuyển thành command.
- `EnrollmentService` kiểm tra khóa học, transaction và duplicate enrollment.
- `EnrollmentRepository` ghi vào PostgreSQL; `OutboxWriter` ghi `EnrollmentCreated` trong cùng transaction.
- Publisher gửi outbox event sang Kafka; consumer gọi dịch vụ HTTP cấp quyền học tập.

Bài học thuộc chương **Spring Boot và test slice** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học cách kiểm chứng tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để duy trì bộ test ổn định trong CI.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích một test slice nạp những gì và **cố ý loại bỏ** những gì.
2. Phân tích kết quả pass của `@WebMvcTest`, `@DataJpaTest`, `@JsonTest` và full `@SpringBootTest` mà không suy diễn quá mức.
3. Nhận diện các “khoảng trống ghép nối”: security, bean wiring, transaction, mapper, migration, cấu hình và messaging.
4. Thiết kế một bài **API → service → PostgreSQL/outbox** có giá trị bổ sung cho các slice tests.
5. Dùng quy trình đối chiếu giả thuyết để xác định lỗi do **test setup**, **cấu hình context** hay **logic ứng dụng**.
6. Cân bằng tốc độ của slice với độ tin cậy của full-context integration test trên CI.

## 2. Slice test thực sự là gì?

Spring Boot cung cấp các test slice annotation để cấu hình một **phần** của ứng dụng, thường kèm các auto-configuration và bean liên quan đến tầng đang kiểm tra. Mục tiêu là có phản hồi nhanh, tập trung vào một hợp đồng, thay vì dựng toàn bộ graph mỗi lần.

| Kiểu test | Thành phần tập trung | Bằng chứng có thể có | Những thứ thường nằm ngoài phạm vi |
| --- | --- | --- | --- |
| `@WebMvcTest` | MVC controller, JSON binding, conversion, validation, MVC/security liên quan | Route, status, JSON body, handler/advice trong slice | Service nghiệp vụ thật, repository, transaction và DB nếu bị mock/không được nạp |
| `@DataJpaTest` | JPA entities/repositories, persistence configuration | Mapping, query, constraint trên datasource **thực sự dùng** | REST mapping, controller, hầu hết application service, message publisher |
| `@JdbcTest` | JDBC-related auto-configuration | SQL/JDBC adapter, DataSource/transaction trong scope | Controller, toàn bộ graph nghiệp vụ |
| `@JsonTest` | JSON serializer/deserializer và cấu hình JSON liên quan | Shape JSON, trường, enum, date format | MVC filter, HTTP security, service, DB |
| `@RestClientTest` | Một phần cấu hình REST client + mock HTTP server hỗ trợ | Request/response của client được chọn | Toàn bộ inbound API, DB, broker |
| `@SpringBootTest` | ApplicationContext từ cấu hình Spring Boot theo profile và override đang hiệu lực | Bean wiring/auto-configuration rộng hơn; có thể đi xuyên nhiều tầng | **Không tự** kiểm tra network, DB, Kafka nếu test không thực sự kích hoạt chúng |

Những thành phần chính xác trong từng slice phụ thuộc **phiên bản Spring Boot, dependencies, component scanning, import, custom configuration và bean overrides**. Không nên coi bảng là danh sách bean tuyệt đối bất biến.

### Một sơ đồ cho thấy khoảng trống giữa hai slice

```mermaid
flowchart TD
    Client["Request /api/enrollments"] --> MVC["MVC controller + validation"]
    MVC --> Service["EnrollmentService<br/>quy tắc + transaction"]
    Service --> Repo["JPA repository"]
    Service --> Outbox["Outbox writer"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["Outbox publisher"]
    Publisher --> Kafka[("Kafka")]

    W["Web slice<br/>controller + mock use case"] -.-> MVC
    P["JPA slice<br/>repository + DB"] -.-> Repo
    Full["Full-context integration<br/>MVC → service → DB/outbox"] -.-> Service
```

Nếu web slice **mock use case**, đường `Controller → Service` bị cắt. Nếu JPA slice gọi thẳng repository, đường `Service → Repository` chưa được xác minh. Cả hai đều có thể đúng theo phạm vi riêng, nhưng còn thiếu một bài kiểm tra **đường đi ghép nối**.

## 3. Ba mức kết luận phải tách bạch

| Kết quả quan sát | Kết luận hợp lệ | Kết luận **không** hợp lệ |
| --- | --- | --- |
| Web slice trả `201` khi use case mock trả thành công | MVC ánh xạ request/response theo cấu hình của slice | Service thật tạo enrollment và commit DB |
| Data JPA slice lưu, rồi đọc lại entity | Repository/JPA tương tác với datasource của slice | Cả API, service transaction và outbox được lắp ghép đúng |
| `@SpringBootTest` khởi tạo thành công | Context có thể dựng các bean được chọn trong profile test | Mọi endpoint chạy đúng và Kafka đã nhận event |
| `MockMvc` trong full context trả `201` | Đường request qua MVC trong tiến trình đã thành công | HTTP socket/TLS/gateway thật đã được kiểm chứng |
| Query thấy một dòng outbox | Sự kiện đã được lưu ở DB theo oracle | Broker Kafka đã nhận và consumer đã xử lý |
| Kafka probe đọc đúng event | Record đã đến broker/topic và được đọc | HTTP partner đã cấp quyền, nếu chưa quan sát phần ấy |

**Không có test nào “mạnh” chỉ nhờ annotation.** Độ bao phủ được quyết định bởi *điểm vào*, *các bean/adapter chạy thật*, *phụ thuộc hạ tầng* và *oracle độc lập*.

## 4. Các nguyên nhân khiến slice xanh nhưng full application đỏ

### 4.1. Mock cắt mất đường xử lý nghiệp vụ

Ví dụ web slice cấu hình `@MockitoBean EnrollmentUseCase` và trả sẵn kết quả. Controller có thể serialize đúng JSON, nhưng implementation thật của `EnrollmentUseCase` chưa chạy. Một lỗi mapping DTO → command, business validation hay transaction chỉ lộ khi dùng service thật.

**Dấu hiệu:** test chỉ có `when(useCase.enroll(...)).thenReturn(...)` hoặc `verify(useCase).enroll(...)` nhưng tên lại là `createsEnrollmentInDatabase`.

**Khắc phục:** giữ web slice để xác minh hợp đồng MVC, đồng thời thêm test `@SpringBootTest` không mock use case, dùng PostgreSQL thật và assert DB/outbox sau request.

### 4.2. Bean wiring và conditional configuration khác nhau

Trong web slice, nhiều bean không được nạp; mock thỏa dependency của controller. Full application có thể yêu cầu nhiều implementation cho cùng interface hoặc thiếu một bean được kiểm soát bởi `@ConditionalOnProperty` hoặc active profile.

Ví dụ một service có hai adapter:

```java
@Service
class EnrollmentService {
    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter,
                      AccessPolicy accessPolicy) {
        // ...
    }
}
```

Web slice inject mock `EnrollmentUseCase` sẽ không biết `OutboxWriter` chưa được đăng ký trong full context. Khi full app khởi động, `NoSuchBeanDefinitionException` hoặc `NoUniqueBeanDefinitionException` có thể làm context fail **trước khi test method chạy**.

**Khắc phục:** đọc `Caused by` gốc, kiểm tra component scan, `@Configuration`, `@Qualifier`/`@Primary`, profile và điều kiện tạo bean. Đừng thêm một mock vào full test để làm context xanh nếu chính bean thật là thành phần cần kiểm chứng.

### 4.3. AOP, transaction và self-invocation

Một repository slice có thể mở test transaction và tự rollback, nhưng không chứng minh application service có transaction phù hợp. Khi production service ghi enrollment rồi outbox, một lỗi làm hai thao tác nằm ở **hai transaction khác nhau** có thể để lại dữ liệu dở dang.

Một lỗi khác:

```java
@Service
class EnrollmentService {
    public void process(EnrollCommand command) {
        saveAndPublish(command);  // Self-invocation
    }

    @Transactional
    public void saveAndPublish(EnrollCommand command) {
        // INSERT enrollment và outbox, ví dụ minh họa.
    }
}
```

Trong cấu hình Spring AOP dùng proxy thông thường, lời gọi từ method này tới method khác trên **cùng instance** không đi qua proxy; annotation `@Transactional` ở method được gọi nội bộ có thể không tạo transaction như kỳ vọng. Web slice mock service và JPA slice chỉ gọi repository đều **không** bắt được rủi ro trên.

**Khắc phục:** kiểm tra service **được inject từ Spring context** và kích hoạt đúng entry point; tạo một tình huống outbox lỗi có kiểm soát để xác minh enrollment và outbox cùng rollback. Không dựa vào annotation trên test để chứng minh transaction production.

### 4.4. Datasource và migration không tương đương

`@DataJpaTest` có thể sử dụng một embedded datasource nếu có và cấu hình cho phép thay thế; full context lại dùng PostgreSQL và Flyway/Liquibase. SQL dialect, kiểu `UUID`/`JSONB`, unique constraint, enum, transaction và migration có thể khác.

**Dấu hiệu:** JPA slice chạy H2 và dùng `ddl-auto=create-drop`; ứng dụng triển khai dùng PostgreSQL với migration thật. Kết quả slice pass không phải bằng chứng constraint của PostgreSQL đã tồn tại.

**Khắc phục:** dùng PostgreSQL Testcontainers, datasource được cung cấp tường minh và migration giống đường deploy; kiểm tra metadata DB và ràng buộc thực. Nếu dùng `@DataJpaTest`, cân nhắc `@AutoConfigureTestDatabase(replace = NONE)` để tránh thay datasource ngoài ý muốn.

### 4.5. Security filter và principal thực khác mock/test

Web slice có thể chạy với `@WithMockUser`, hoặc security trong slice được cấu hình khác so với full context. Full app có JWT resource server, CSRF, method security hoặc policy phân quyền không được web slice chạm tới.

**Dấu hiệu:** web slice trả `400` cho JSON sai; full context trả `401` hoặc `403` trước cả khi validation chạy.

**Khắc phục:** xác định mục tiêu. Test validation cần principal đủ quyền để đi tới controller; test auth phải kích hoạt security chain phù hợp và assert quyền. `@WithMockUser` mô phỏng authentication của Spring Security Test; nó không tự chứng minh JWT decoder, signature hoặc gateway đang hoạt động.

### 4.6. Serializer, object mapper hoặc converter ở full app

`@JsonTest` có thể serialize một DTO đúng trong cấu hình của nó, nhưng full context chứa các module/customizer thêm vào, thay định dạng ngày giờ, enum hoặc polymorphic serialization.

**Dấu hiệu:** `@JsonTest` pass khi serialize `EnrollmentCreated` nhưng API thực có field thiếu, `Content-Type` khác hoặc Kafka serializer gửi một schema khác.

**Khắc phục:** test contract ở ranh giới thực: `MockMvc` kiểm tra body HTTP; Kafka publisher/consumer integration test kiểm tra topic/key/payload và serializer; dùng cùng cấu hình mapper khi test contract yêu cầu.

### 4.7. Background jobs và event chỉ chạy ở full context

Full application có scheduler, Kafka listener hoặc publisher không nằm trong slice. Chúng có thể xử lý event quá sớm, dùng một topic chưa tạo hoặc gọi HTTP đối tác khi context mới start.

**Dấu hiệu:** slice pass nhưng full test fail khi context startup; hoặc test đôi khi thấy outbox biến mất vì background publisher đã xử lý.

**Khắc phục:** chỉ vô hiệu hóa bean/worker **ngoài phạm vi** bằng cấu hình test có chủ đích. Nếu mục tiêu là broker integration, giữ producer/listener thật, chạy Kafka Testcontainers và dùng oracle bất đồng bộ. Không tắt chính publisher rồi kết luận Kafka hoạt động.

### 4.8. Cache singleton và state dùng chung

Slice có context nhỏ và cache mới, còn full test có `CacheManager` hoặc service singleton dùng chung context, giữ trạng thái từ một test khác. Một bài chạy riêng pass nhưng chạy theo suite đỏ vì dữ liệu cũ.

**Khắc phục:** ưu tiên service stateless, fixture ID riêng, eviction đúng nghiệp vụ, reset test stub ở setup và quản lý context/container lifecycle. Không lạm dụng `@DirtiesContext` như một cách che bug cache invalidation.

## 5. Một test web slice đúng phạm vi trông như thế nào?

Giả sử controller nhận `CreateEnrollmentRequest(UUID learnerId, UUID courseId)`, Bean Validation không cho giá trị null và delegate sang `EnrollmentUseCase`. Chúng ta muốn chứng minh một request sai kiểu UUID bị từ chối tại MVC, trước service.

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
class EnrollmentControllerWebTest {

    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void invalidCourseIdIsRejectedBeforeUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"11111111-1111-4111-8111-111111111111",
                      "courseId":"not-a-uuid"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

Ví dụ áp dụng khi dùng Spring Framework 6.2+ (thường Spring Boot 3.4+) với `@MockitoBean`; dự án cũ có thể sử dụng `@MockBean` với package/cách cấu hình khác. Tùy Spring Security/CSRF, cần dùng Spring Security Test với principal/CSRF hợp lệ hoặc security config phù hợp để request tới được MVC. Những loại nghiệp vụ `EnrollmentController` và `EnrollmentUseCase` là lớp của ứng dụng giả định.

**Bằng chứng có thật:** MVC routing, JSON binding và error response theo cấu hình web slice; service không bị gọi.

**Chưa chứng minh:** service thật có bean không, repository có dùng PostgreSQL không, transaction và outbox có atomic không, Kafka có nhận event không.

### Web slice có thể pass nhưng full app trả khác

Nếu controller gọi `useCase.enroll`, web slice có thể stub nó để trả `ACTIVE` và assert body `201`. Khi full app gọi use case thật, domain rule có thể từ chối khóa học đã đóng, exception handler có thể map lỗi thành `500`, hoặc security có thể chặn trước controller. Vì thế, tên test nên phản ánh **contract của MVC**, không được tuyên bố “toàn bộ ghi danh được commit”.

## 6. Persistence slice: pass chỉ trong database thực sự được dùng

Một bài `@DataJpaTest` thường tự động bật transaction và rollback cho từng method. Điều đó thuận tiện để kiểm tra entity mapping hoặc repository. Nhưng cần nhận biết hai khác biệt:

1. **Engine/schema:** datasource có thể là embedded database nếu cấu hình cho phép; chỉ một bài test dùng PostgreSQL thật mới cung cấp bằng chứng về constraint/dialect của PostgreSQL.
2. **Transaction boundary:** transaction do Spring TestContext quản lý trong test có thể làm cho một lệnh `save()` thành công mà vẫn chưa bị flush/commit. Một unique constraint chỉ lộ sau `flush()` hoặc commit, tùy cách ORM trì hoãn SQL.

Ví dụ skeleton persistence slice với PostgreSQL Testcontainers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class EnrollmentRepositoryPostgresTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void reallyUsesPostgreSql() {
        String engine = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );
        assertThat(engine).isEqualTo("PostgreSQL");
    }

    // Các test khác có thể assert entity mapping, unique constraint,
    // SQL dialect và schema của migration.
}
```

Đoạn code yêu cầu application entity/repository, driver PostgreSQL, Spring Boot Test, Testcontainers và JPA phù hợp. `@DataJpaTest` có thể tự cấu hình JPA, DataSource, migration tùy ứng dụng/phiên bản; hãy xác minh migration thực sự chạy bằng kiểm tra schema hoặc metadata, không chỉ giả định. Nếu không có JPA, chọn `@JdbcTest` hoặc `@SpringBootTest` theo phạm vi.

**Giới hạn:** ngay cả khi repository slice dùng đúng PostgreSQL và unique constraint, nó vẫn chưa kiểm tra controller gọi đúng service, service thực hiện quy tắc nghiệp vụ trước khi ghi, hay outbox thuộc cùng transaction.

## 7. Bài kiểm thử ghép nối: API → service → PostgreSQL → outbox

Đây là một **mẫu tham khảo** cho test bổ sung mà các slice không thay thế được.

### Hợp đồng nghiệp vụ giả định

Ứng dụng Spring Boot có:

- `POST /api/enrollments` nhận hai UUID `learnerId` và `courseId`, trả `201` với `status=ACTIVE` khi thành công.
- `EnrollmentService` gọi repository và outbox writer trong cùng transaction.
- PostgreSQL có bảng `learners(id,email)`, `courses(id,code,status)`, `enrollments(id,learner_id,course_id,status)` và `outbox_events(aggregate_id,event_type,...)`.
- Migration thực tạo bảng, khóa ngoại và unique constraint `(learner_id, course_id)`.
- Request trùng bị từ chối `409 Conflict`; không tạo thêm enrollment hoặc outbox event.

Một dự án thực tế phải cung cấp các thành phần trên; đoạn mã dưới là skeleton học thuật có ý nghĩa về **đường đi của test**, không phải ứng dụng chạy độc lập ngay lập tức. Nếu API có security, cung cấp principal và CSRF/JWT test theo contract. Publisher outbox cần được điều phối để không xóa các event trước assertion của test này.

### 7.1. Context và hạ tầng

```mermaid
flowchart LR
    Test["JUnit / MockMvc"] --> Filter["Security + MVC (test scope)"]
    Filter --> Controller["EnrollmentController thật"]
    Controller --> Service["EnrollmentService thật"]
    Service --> Repo["Repository thật"]
    Service --> Outbox["OutboxWriter thật"]
    Repo --> PG[("PostgreSQL Testcontainer")]
    Outbox --> PG
    Verify["JdbcTemplate oracle"] --> PG
```

Ở đây các bean **nằm trong đường nghiệp vụ cần chứng minh** đều không bị mock. Nếu muốn kiểm tra Kafka, cần thêm publisher/broker/consumer theo test scope khác hoặc mở rộng bài test một cách có chủ đích.

### 7.2. Ví dụ JUnit + Spring TestContext + Testcontainers

```java
import java.util.UUID;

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
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiToDatabaseIT {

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

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void createFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");
    }

    @Test
    void successfulPostPersistsEnrollmentAndOutbox() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId);

        String savedState = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId);

        assertThat(savedState).isEqualTo("ACTIVE");
        assertThat(eventCount).isEqualTo(1);
    }

    @Test
    void duplicatePostKeepsExactlyOneEnrollmentAndEvent()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isConflict());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId);

        assertThat(rows).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

**Phần test thật cần điều chỉnh:** nếu security dùng CSRF, auth hoặc bearer JWT, thêm bộ dựng request hợp lệ tương ứng; nếu schema có cột bắt buộc khác, điền chúng vào fixture; nếu outbox consumer/publisher chạy nền, cố định trạng thái quan sát để tránh race. Các dependency cần có: JUnit Jupiter, Spring Boot Test, JDBC hoặc JPA, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL và Docker/runtime tương thích.

### 7.3. Vì sao test ghép nối phát hiện lỗi mà slice không bắt?

1. `@SpringBootTest` tạo context chứa controller, service, repository, transaction manager và outbox writer theo cấu hình test.
2. `@DynamicPropertySource` đưa JDBC URL của container PostgreSQL vào datasource, thay vì H2 vô tình được chọn.
3. `MockMvc` gửi request qua MVC, kích hoạt service thật và giao dịch nghiệp vụ.
4. `JdbcTemplate` kiểm tra trạng thái database sau request; một response `201` đơn lẻ chưa đủ chứng minh commit.
5. Tình huống duplicate đi qua cùng đường API và assert bất biến được bảo toàn.

**Giới hạn:** `MockMvc` là tương tác trong tiến trình, không chứng minh TCP port, TLS hay gateway. Một dòng outbox là bằng chứng lưu event, **không phải** bằng chứng event đã được Kafka publish. Để kiểm tra message delivery, hãy kích hoạt producer thật tới Kafka Testcontainers và dùng consumer probe/DB side effect làm oracle.

### 7.4. Đừng để oracle bỏ sót lỗi side effect

Query outbox theo `aggregate_id` của bản ghi hiện hữu có thể bỏ sót một **event mồ côi** nếu bug ghi event dưới aggregate ID khác. Nếu contract yêu cầu “request thất bại không phát ra bất kỳ event nào”, hãy thêm `requestId` hoặc `commandId` vào outbox và kiểm tra trực tiếp theo ID đó. Oracle phải độc lập với chính phép join có thể đang sai.

## 8. Sai lầm phổ biến với transaction trong full test

`@DataJpaTest` thường chạy mỗi method trong test transaction và rollback. Vì vậy, một repository slice có thể luôn “sạch” sau test. Nhưng full-context test dùng `MockMvc` có hành vi khác tùy cách test định nghĩa transaction.

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional  // Cẩn trọng khi muốn chứng minh commit thật.
class EnrollmentApiIT {
    // ...
}
```

Với `MockMvc` đồng bộ cùng thread, test transaction có thể bao quanh service/repository call. Assertion từ JDBC trong cùng transaction nhìn thấy dữ liệu **chưa commit**, sau đó tất cả bị rollback khi method kết thúc. Kết quả pass ấy không chứng minh service production sẽ tự commit khi request thật đến.

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request HTTP thường chạy trên thread khác; transaction của test **không tự lan sang** thread server. Rollback của test có thể không thu hồi dữ liệu server đã commit, vì vậy fixture cần cleanup riêng.

### Phép thử rollback đúng ranh giới

Giả sử service ghi enrollment rồi outbox writer phát sinh lỗi:

```text
Given: Learner và khóa học OPEN đã commit trong PostgreSQL test
When:
  - Gửi POST /api/enrollments tới controller/service thật
  - Sau khi ghi enrollment, outbox writer lỗi trước commit
Then:
  - API trả lỗi đã định theo contract
  - Không có enrollment commit
  - Không có outbox event commit
```

Mục tiêu là xác minh **transaction nghiệp vụ**, không phải test transaction. Cách gây lỗi phải rõ ràng: constraint DB thật, fault injection có chủ đích ở adapter hoặc một sự kiện lỗi cụ thể. Nếu mock toàn bộ repository, test chỉ chứng minh xử lý exception, không chứng minh rollback PostgreSQL.

## 9. Spring TestContext cache và Testcontainers lifecycle làm lỗi trở nên ngẫu nhiên

Spring TestContext cache `ApplicationContext` theo cấu hình. Những lớp test có cache key tương đương có thể dùng chung singleton, datasource và các bean. Còn `@Container static` của Testcontainers thường được quản lý theo **test class**, không mặc định sống đủ lâu để cùng một Spring context được reuse ở các class khác.

Một lỗi thực tế:

1. Class A chạy PostgreSQL container A, context được tạo với datasource A.
2. Sau A, container A dừng nhưng context vẫn nằm trong Spring cache.
3. Class B có cấu hình/cached-context tương đương nhưng khai báo container B.
4. B vô tình dùng context giữ datasource A, gặp `connection refused` hoặc query sai.

Đây là lỗi **test infrastructure lifecycle**, không phải bằng chứng controller hoặc service có bug nghiệp vụ.

### Thiết kế đúng

- Đối với nhóm test chia sẻ context, dùng container có lifecycle tương thích hoặc context riêng phù hợp với mỗi container.
- Fixture dùng UUID riêng; không phụ thuộc thứ tự class và dữ liệu còn sót.
- Chỉ dùng `@DirtiesContext` khi context thực sự không thể reuse an toàn; annotation này **không tự xóa database/Kafka topic**.
- Không bọc mọi test trong global cache reset hoặc SQL `TRUNCATE` khi chạy song song.
- Không dùng `Thread.sleep` để chữa readiness hoặc consumer processing không xác định; đợi điều kiện quan sát được với timeout.

## 10. Security mismatch: test web slice pass, full context trả 401/403

Một kịch bản thường gặp:

```text
Web slice:
  Given @WithMockUser(roles = "STUDENT")
  When POST /api/enrollments với JSON sai
  Then 400 (Bean Validation)

Full application:
  Given request không có bearer token hợp lệ
  When POST /api/enrollments
  Then 401 (authentication) hoặc 403 (authorization/CSRF)
```

Hai kết quả không tự mâu thuẫn: **tiền điều kiện bảo mật khác nhau**.

Để so sánh đúng:

1. Chọn cùng một danh tính và quyền phù hợp với cả hai bài.
2. Bảo đảm request có CSRF token nếu filter policy yêu cầu; xác định sự khác biệt giữa browser-form và stateless bearer API.
3. Giữ full security filter chain khi mục tiêu là kiểm tra auth và HTTP contract.
4. Nếu dùng `@WithMockUser` để tập trung vào validation, ghi rõ rằng JWT decoding/token verification nằm ngoài phạm vi.
5. Thêm bài integration riêng qua embedded server hoặc security adapter cho trường hợp bearer token khi cần chứng minh end-to-end security.

**Không sửa bằng cách tắt toàn bộ security trong full test rồi tuyên bố auth hoạt động.** Điều đó chỉ thay đổi điều kiện test để né lỗi.

## 11. External dependencies và message chỉ được chứng minh khi có ranh giới thật

Full application có thể thất bại vì Kafka broker hoặc external HTTP client dù web/JPA slice đều pass. Không nhất thiết kéo tất cả dependency vào một test, nhưng phải có bằng chứng cho các ranh giới quan trọng.

| Ranh giới | Slice thường bỏ qua | Integration test cần làm | Oracle |
| --- | --- | --- | --- |
| Service → outbox | Web slice mock service; JPA slice không gọi service | Gọi API/service thật, ghi PostgreSQL transaction | Enrollment và outbox sau commit |
| Outbox publisher → Kafka | Repository slice chỉ kiểm tra outbox row | Chạy publisher thật tới Kafka Testcontainers | Consumer probe đọc topic/key/payload đúng |
| Kafka → listener/consumer | Test handler trực tiếp không đi qua broker | Produce message vào topic thật, listener xử lý | DB side effect, retry/DLQ và idempotency |
| Service → HTTP đối tác | Web slice mock use case; client slice có thể khác config | HTTP adapter thật gửi tới WireMock/HTTP stub | URL, headers, JSON, timeout, mapping lỗi |
| Cross-service contract | Test dùng payload tự chế khác schema thật | Dùng schema version/contract phù hợp | Consumer và producer cùng giải mã được |

### Kafka: chú ý tình huống async

Một bài Kafka test nên dùng Testcontainers hoặc broker tương đương môi trường triển khai. Test producer có thể gửi record với `eventId`/`correlationId` riêng, chờ consumer xử lý bằng Awaitility:

```java
// Mẫu assertion: dữ liệu/producer/consumer được dựng riêng trong test.
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(eventId)).isEqualTo(1)
    );
```

Không dùng `Thread.sleep` cố định làm bằng chứng message đã được xử lý. Với kết luận **không có side effect**, cần tín hiệu xử lý hoàn tất (ví dụ trạng thái, ack/DLQ) trước khi khẳng định vắng mặt.

### HTTP stub: không mock chính client cần kiểm tra

Nếu `PartnerAccessClient` được mock trong web slice, đó là lựa chọn hợp lệ cho controller contract. Để kiểm tra client adapter, giữ HTTP client thật, trỏ base URL tới WireMock hoặc MockWebServer và assert cả request lẫn kết quả. Test stub không chứng minh đối tác production đang online; đó là việc của contract/smoke test ở môi trường kiểm soát khác.

## 12. Quy trình triage: khi slice xanh nhưng full test đỏ

### Bước 1 — Xác định thất bại xảy ra trước hay sau test method

- **Context không khởi động:** ưu tiên đọc `Failed to load ApplicationContext` và chuỗi `Caused by`: thiếu bean, circular dependency, condition/profile, datasource, migration, Kafka listener, client configuration.
- **Test method chạy và assertion đỏ:** so sánh request/fixture, bean thật vs mock, transaction và dữ liệu quan sát.
- **Chỉ fail trên CI:** xem Docker/runtime, image version, resources, timeout, context cache và state song song.

### Bước 2 — Ghi lại đường đi của slice và full test

```text
Web slice pass:
  MockMvc → Controller → [mock EnrollmentUseCase] → response 201

Repository slice pass:
  Repository → [DataSource được slice chọn] → entity saved

Full test fail:
  MockMvc → Security → Controller → Service → Repository
                                          → OutboxWriter
                                          → PostgreSQL
```

Phần chỉ có trong đường full hoặc phần có cấu hình khác là **khu vực nghi vấn đầu tiên**.

### Bước 3 — So sánh cấu hình hiệu lực, không chỉ tệp YAML

Kiểm tra:

- `@ActiveProfiles`, `application-test.yml` và giá trị property runtime.
- Datasource thực tế (metadata PostgreSQL hay H2), migration history/schema, transaction manager.
- Bean chính được inject là instance thật hay Mockito/test double.
- Security filter, authentication principal và CSRF.
- Feature flags/conditional beans, scheduler/publisher/listener.
- Kafka bootstrap/topic/schema, HTTP client base URL, timeout và stub mappings.
- Cache/singleton state, context reuse và Testcontainers lifecycle.

### Bước 4 — Dùng phép thử tối thiểu để cô lập nguyên nhân

| Triệu chứng full test | Kiểm tra đầu tiên | Hướng sửa thường gặp |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Bean graph, component scan, conditional property | Sửa cấu hình/bean production, không mock bừa |
| `401` hoặc `403` thay vì `400`/`201` | Security principal, token, CSRF và filter chain | Đưa request/test auth về cùng tiền điều kiện |
| `500` vì database table/column không tồn tại | Flyway/Liquibase và datasource thực | Chạy migration cùng schema, sửa SQL |
| `409` trong full test nhưng web slice dự kiến `201` | Dữ liệu fixture, business duplicate, DB unique constraint | Sửa tiền điều kiện hoặc logic; đừng bypass rule |
| `201` nhưng không có outbox | Service/outbox writer/transaction bean | Assert cả hai write, kiểm tra rollback |
| DataJpa slice pass, full test có transaction lỗi | Proxy/AOP/self-invocation, test transaction | Test service qua Spring bean và fault injection |
| Kafka listener gây startup lỗi | Broker/topic/serializer/conditional bean | Cấp broker thật hoặc tắt ngoài scope có chủ đích |
| Test chỉ fail khi chạy cả suite | Cache, singleton, fixture dùng chung, container stop | Cô lập state/context/container lifecycle |
| Test chỉ fail trên CI | Image/Docker/timeout/tài nguyên | Pin version, chờ readiness, lưu log |

### Bước 5 — Phân loại nguyên nhân trước khi sửa

Ba nhóm cần phân biệt:

1. **Bug ứng dụng:** thiếu bean thật, transaction sai, JSON schema sai, business rule hỏng.
2. **Bug test:** mock vượt phạm vi, fixture sai, transaction test che commit, query assert sai, test order dependency.
3. **Bug môi trường:** Docker thiếu, container chưa ready, migration không chạy, profile/secret/URL khác.

Đừng “chữa” tất cả bằng cách tăng timeout, thêm mock vào full test hoặc tắt filter. Phải sửa đúng nhóm nguyên nhân.

## 13. Dùng ma trận kiểm thử để lấp khoảng trống giữa các slice

Mỗi lỗi nên có bài test tại **ranh giới thấp nhất có thể phát hiện chính xác**, đồng thời giữ một số đường ghép nối quan trọng ở full-context.

| Tình huống | Web slice | JPA slice | Full app/ghép nối | Kafka/HTTP chuyên biệt |
| --- | --- | --- | --- | --- |
| DTO sai kiểu UUID → `400` | **Chính** | Không | Có thể smoke cho mapping đầy đủ | Không |
| Controller map exception → `409` | **Chính**, với service mock | Không | **Cần** nếu exception/transaction thật khác | Không |
| Unique constraint thật | Không | **Chính**, PostgreSQL thật | Có thể thêm race/duplicate API | Không |
| Enrollment và outbox atomic | Không | Chưa đủ | **Chính** | Không |
| Security chain và role map | Có thể một phần | Không | **Cần** theo cấu hình thật | Có thể test token/network riêng |
| Kafka serializer/topic/ack | Không | Không | Không đủ nếu chỉ assert outbox | **Chính** |
| HTTP client timeout/retry | Không | Không | Không đủ nếu mock client | **Chính** |
| Bean wiring đầy đủ | Không đủ | Không đủ | **Chính** (context load + execution) | Tùy dependency |
| Context cache và state song song | Một phần | Một phần | **Cần** suite/lifecycle tests | Có nếu tài nguyên dùng chung |

**Chiến lược hợp lý:** nhiều test slice nhanh để khoanh vùng lỗi tốt; ít hơn nhưng có chủ đích các bài full-context để xác minh **hợp đồng nối các tầng**; thêm broker/HTTP adapter tests theo rủi ro, không dồn mọi thứ vào một end-to-end test khổng lồ.

## 14. Các dấu hiệu “xanh giả” trong code review

| Trong code test | Câu hỏi reviewer cần hỏi |
| --- | --- |
| `@WebMvcTest` + `@MockitoBean` use case | Đây chỉ là controller contract hay đang tuyên bố database đã được commit? |
| `@DataJpaTest` không chỉ rõ datasource | Test đang dùng PostgreSQL hay embedded database? Migration nào đã chạy? |
| `@SpringBootTest` + `assertThat(context).isNotNull()` | Có test nghiệp vụ nào kích hoạt service/repository thật không? |
| `@Transactional` trên API integration test | Assertion có đọc dữ liệu chưa commit do test transaction không? |
| `verify(mockPublisher).publish(...)` | Broker thực có nhận event nào không? |
| `consumer.handle(event)` | Có kiểm tra listener registration, deserializer và topic không? |
| `when(httpClient.call(...))` | Adapter HTTP thật đã gửi URL/header/body chưa? |
| `@DirtiesContext` khắp nơi | Có state singleton/fixture bị rò rỉ đang bị che bằng reset context không? |
| `Thread.sleep(...)` cho Kafka | Có điều kiện kết thúc nào quan sát được với timeout không? |
| Query `SELECT COUNT(*) FROM enrollments` không có ID | Có khả năng đếm bản ghi của test khác không? |
| Tag `integration` trên test chỉ dùng mock | Tên/tag có phản ánh ranh giới thực sự không? |

## 15. CI: thiết kế chạy nhanh nhưng vẫn có bằng chứng tích hợp

Spring Boot Test và Testcontainers có chi phí startup, nhưng không nên vì tối ưu thời gian mà loại bỏ mọi test ghép nối.

### Đề xuất phân tầng

1. **Unit + slice tests** chạy nhanh trên mọi pull request: business rule thuần, controller validation, serializer, JPA query nhỏ.
2. **API-to-PostgreSQL full-context** chạy trên CI tích hợp: ít kịch bản nhưng đại diện cho đường ghi dữ liệu, duplicate, rollback và outbox.
3. **Kafka/HTTP adapter integration** chạy khi producer/consumer/client thay đổi hoặc trong required integration suite: topic/schema/retry, timeout/error mapping.
4. **Smoke/staging** kiểm tra những phần slice/full test cục bộ không mô phỏng: port, gateway, TLS, role DB và dependency sandbox.

### Quản lý hạ tầng và dữ liệu

- Sử dụng PostgreSQL Testcontainers với image/version cố định, migration thật và fixture UUID riêng.
- Khi dùng Spring TestContext cache, bảo đảm container lifecycle không ngắn hơn datasource/context đang được reuse.
- Tách `@ActiveProfiles("test")` và properties có chủ đích; không chạy test bằng secret production.
- Với Kafka, dùng event/correlation ID riêng, topic/group rõ; đợi xử lý bất đồng bộ bằng điều kiện.
- Với HTTP stub, reset mapping/request journal giữa test khi cùng instance.
- Nếu chạy song song, tránh `TRUNCATE` toàn bảng hoặc clear cache global làm test khác bị ảnh hưởng.
- Lưu báo cáo số test **thực thi**, failures, skipped, logs startup/migration/container; không dựa vào dòng “BUILD SUCCESSFUL” nếu integration suite không chạy.

### Cách chọn test bằng JUnit Platform

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentApiToDatabaseIT {
    // ...
}
```

Trong Gradle có thể dùng `useJUnitPlatform { includeTags("integration") }` ở task integration và `excludeTags("integration")` ở task nhanh; Maven thường dùng Surefire/Failsafe hoặc filter tag/pattern. **Tag chỉ điều khiển discovery**, không làm một test tự động kết nối hạ tầng thật. Build phải được cấu hình để task integration **thực sự chạy và thất bại khi có lỗi**.

## 16. Bài thực hành: truy dấu khoảng trống giữa các slice

Một nhóm đưa ra báo cáo:

> “Web slice trả `201`; JPA slice lưu enrollment được. Nhưng sau khi ghép ứng dụng, `POST /api/enrollments` trả `500`, bảng enrollment có dòng nhưng bảng outbox không có event.”

Thông tin bổ sung:

- Web slice mock `EnrollmentUseCase`.
- JPA slice dùng PostgreSQL và tự rollback cuối test.
- Service production có method public `createEnrollment()` gọi nội bộ `saveWithOutbox()` được gắn `@Transactional`.
- Outbox writer có thể throw exception khi payload thiếu một field.
- Full integration test trước đây chỉ assert HTTP `201`, không kiểm tra DB.

### Yêu cầu

1. Chỉ ra vì sao cả hai slice vẫn pass.
2. Xác định ranh giới còn thiếu bằng sơ đồ đường đi.
3. Đề xuất một test **thành công** và một test **rollback thất bại**.
4. Phân biệt lỗi self-invocation, lỗi outbox payload và lỗi cấu hình bean.
5. Xác định assertion nào phải thực hiện trên PostgreSQL thật.

### Hướng giải tham khảo

| Bước | Hành động | Bằng chứng |
| --- | --- | --- |
| 1 | Giữ web slice kiểm tra JSON, validation và mapping status với service mock | Controller contract không đổi |
| 2 | Giữ JPA slice kiểm tra entity/constraint trên PostgreSQL thật | Persistence contract không đổi |
| 3 | Viết `@SpringBootTest` + `@AutoConfigureMockMvc` + Testcontainers, không mock service/repository/outbox | Đường bean wiring và lời gọi thật được kích hoạt |
| 4 | Gửi request hợp lệ, assert `201`, enrollment `ACTIVE` và đúng một outbox event | Chứng minh chuỗi API → DB theo contract |
| 5 | Gây lỗi outbox trước commit, gửi request qua service/controller thật | Kiểm tra transaction rollback của use case |
| 6 | Assert **không** còn enrollment/event theo request ID sau failure | Phát hiện partial commit |
| 7 | Rà self-invocation và transaction proxy; sửa thiết kế service transaction boundary khi cần | Xác định nguyên nhân thay vì né bằng mock |

**Kết luận học thuật:** việc self-invocation có làm mất transaction hay không còn phụ thuộc cách Spring AOP/transaction được cấu hình. Test phải tái hiện đúng đường call thực tế và quan sát trạng thái sau lỗi. Không đoán chỉ từ annotation.

### Câu hỏi tự đánh giá

1. Tại sao `@WebMvcTest` trả `201` không chứng minh PostgreSQL đã được ghi?
2. Khi nào một `@DataJpaTest` không dùng PostgreSQL thực?
3. Ba loại lỗi nào có thể phát sinh tại đường nối controller → service → repository mà hai slice không phát hiện?
4. Vì sao `@Transactional` trên test class có thể tạo “xanh giả” về commit?
5. `@SpringBootTest` thành công khởi tạo context đã đủ chứng minh Kafka nhận message chưa?
6. Khi full test trả `401` nhưng web slice trả `400`, cần so sánh những tiền điều kiện nào?
7. Tại sao một query outbox join theo enrollment ID có thể bỏ sót event mồ côi?
8. Làm sao phân biệt bug bean wiring với lỗi Docker/PostgreSQL chưa ready?
9. Một test dùng Mockito bean trong full context vẫn có thể là integration test không? Phải mô tả giới hạn gì?
10. Làm sao tổ chức required CI suite vừa giữ phản hồi nhanh vừa không bỏ qua test ghép nối?

## 17. Checklist khi review một test “slice xanh, full đỏ”

- [ ] Đã xác định chính xác **entry point** và phần bean/hạ tầng mỗi test thực sự chạy.
- [ ] Có bản đồ đường đi so sánh slice với full, chỉ ra adapter/bean bị mock hoặc bị loại.
- [ ] Đã kiểm tra exception gốc khi full context không khởi tạo.
- [ ] Datasource, engine PostgreSQL, migration và transaction manager dùng đúng cấu hình dự kiến.
- [ ] Principal, security filter, CSRF và JSON converter có cùng tiền điều kiện so sánh.
- [ ] Service, repository và outbox writer là bean thật nếu transaction/DB nằm trong scope.
- [ ] Test không dùng transaction rollback của test làm bằng chứng ứng dụng đã commit.
- [ ] Assertion có oracle độc lập: response và dữ liệu bền vững/event theo ID của request.
- [ ] Nếu kiểm tra Kafka, test thật sự phát/nhận qua broker; nếu kiểm tra HTTP, adapter thật gọi stub.
- [ ] Fixture có UUID riêng; cleanup không xóa dữ liệu của test khác.
- [ ] Context cache, singleton mutable và vòng đời Testcontainers không khiến suite order-dependent.
- [ ] Async có điều kiện kết thúc và timeout, không suy luận từ `Thread.sleep`.
- [ ] CI thực sự discover và chạy integration test bắt buộc, báo số test và lưu logs.

## 18. Tổng kết

**Slice test xanh là bằng chứng có giá trị về phần mà slice thực sự nạp và kích hoạt, không phải giấy chứng nhận toàn bộ ứng dụng đã tích hợp đúng.** Lỗi thường nằm ở chỗ mock cắt đường service, bean wiring khác, AOP/transaction không đi qua proxy, database/migration không tương đương, security/serializer khác cấu hình hoặc background messaging chỉ chạy trong full context. Hãy giữ các slice test nhỏ để khoanh vùng lỗi, bổ sung những full-context integration test đi qua **đúng ranh giới nghiệp vụ quan trọng**, dùng PostgreSQL/Kafka Testcontainers, fixture độc lập và oracle sau commit, rồi so sánh cấu hình hiệu lực khi có khác biệt. Khi hiểu chính xác mỗi màu xanh đại diện cho bằng chứng nào, bộ kiểm thử Spring Boot sẽ vừa nhanh vừa đủ tin cậy trên CI.
