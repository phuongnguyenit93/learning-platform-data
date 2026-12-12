# Vai trò của ApplicationContext trong kiểm thử tích hợp Spring

## 1. Vấn đề cốt lõi: các lớp Java đúng riêng lẻ nhưng ứng dụng vẫn lỗi

Một unit test có thể khởi tạo `EnrollmentService` bằng `new`, truyền repository giả và kiểm tra hàm `enroll()` thành công. Nhưng khi triển khai, cùng use case ghi danh học viên có thể thất bại vì Spring không tìm thấy bean, inject nhầm implementation, datasource trỏ sai PostgreSQL, transaction interceptor không hoạt động hoặc cấu hình serializer Kafka không khớp. Những lỗi đó nằm ở **cách các thành phần được lắp ghép và vận hành cùng nhau**, không chỉ ở thuật toán của một lớp.

Trong ứng dụng Spring, **`ApplicationContext` là container IoC (Inversion of Control) quản lý bean, dependency injection, cấu hình và vòng đời của các thành phần**. Kiểm thử tích hợp sử dụng Spring TestContext để tạo hoặc tái sử dụng context, kết nối cấu hình test với hạ tầng thật và kích hoạt những đường thực thi mà production cũng dùng.

Bài này thuộc chương **Spring TestContext** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trên CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `ApplicationContext` quản lý bean, cấu hình, dependency injection, AOP proxy và lifecycle như thế nào.
2. Phân biệt **test tạo context**, **test gọi một service bean** và **test thật sự đi qua ranh giới API–database–messaging**.
3. Chọn `@SpringBootTest`, `@WebMvcTest`, `@DataJpaTest` hoặc `@ContextConfiguration` theo bằng chứng cần thu thập.
4. Dùng `@ActiveProfiles`, `@DynamicPropertySource` và Testcontainers để nối Spring context với PostgreSQL thật.
5. Thiết kế fixture, assertion và transaction cho một bài API-to-database không “xanh giả”.
6. Hiểu cơ chế context cache, tác động của bean override, `@DirtiesContext` và vòng đời container tới tính ổn định trong CI.

## 2. ApplicationContext thực hiện những công việc gì?

`ApplicationContext` mở rộng khái niệm `BeanFactory` và cung cấp một môi trường quản lý đối tượng đã được Spring cấu hình. Thay vì test tự dựng thủ công mọi object bằng `new`, Spring tạo và nối các bean dựa trên configuration, component scanning, auto-configuration, profiles và property sources.

### Những trách nhiệm quan trọng đối với integration test

| Trách nhiệm | Ví dụ trong ứng dụng ghi danh | Lỗi mà test có context có thể giúp phát hiện |
| --- | --- | --- |
| **Tạo và quản lý bean** | `EnrollmentController`, `EnrollmentService`, `EnrollmentRepository` | Thiếu bean, bean không khởi tạo được |
| **Dependency injection** | Controller nhận service, service nhận repository và outbox writer | Sai implementation, bean không thỏa dependency |
| **Đọc cấu hình hiệu lực** | Datasource URL, active profile, timeout HTTP client, Kafka bootstrap servers | Test đang dùng H2/endpoint khác mong đợi |
| **Quản lý scope/lifecycle** | Singleton service, bean initialization, cleanup khi đóng context | Bean dùng sai scope, startup không hoàn tất |
| **AOP và transaction proxy** | `@Transactional` bao thao tác ghi enrollment và outbox | Gọi sai đường làm transaction không được áp dụng |
| **Tích hợp web/security** | MVC routing, validation, security filter, exception handler | API map sai status, request bị chặn không mong muốn |
| **Infrastructure integration** | DataSource, `JdbcTemplate`, JPA, Kafka producer/consumer | Lỗi dây nối tới dependency thật |
| **Event và extension framework** | Application events, bean post-processors, converter, listener | Lỗi cấu hình hoặc phối hợp runtime |

**Không phải mọi context đều có tất cả những thành phần trên.** Một context tạo bởi `@WebMvcTest` chủ yếu chứa thành phần web liên quan; `@DataJpaTest` tập trung vào persistence; `@SpringBootTest` cố gắng nạp cấu hình ứng dụng đầy đủ theo những điều kiện và lựa chọn đã chỉ định.

### Đồ thị bean và những ranh giới có thể kiểm chứng

Giả sử luồng ghi danh trong nền tảng học tập:

```mermaid
flowchart LR
    Client["HTTP client"] --> Filter["Security / MVC filters"]
    Filter --> Controller["EnrollmentController bean"]
    Controller --> Service["EnrollmentService bean<br/>@Transactional proxy"]
    Service --> Repo["EnrollmentRepository bean"]
    Service --> Outbox["OutboxWriter bean"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["OutboxPublisher bean"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["AccessConsumer bean"]
    Consumer --> HTTP["PartnerHttpClient bean"]
    HTTP --> Partner["API đối tác"]

    Context["Spring ApplicationContext<br/>bean registration + configuration + wiring"] -.-> Controller
    Context -.-> Service
    Context -.-> Repo
    Context -.-> Publisher
    Context -.-> Consumer
```

Các bean, transaction interceptor và adapter có thể được quản lý bởi Spring, nhưng PostgreSQL, Kafka và API đối tác là **hệ thống bên ngoài context**. Spring chỉ quản lý bean kết nối tới chúng; việc tạo `ApplicationContext` thành công không chứng minh database/broker đã thực hiện nghiệp vụ đúng.

## 3. Spring TestContext làm cầu nối giữa JUnit và ApplicationContext

Spring TestContext Framework cung cấp cơ chế chuẩn bị môi trường cho test: nạp hoặc tái sử dụng `ApplicationContext`, inject dependency vào test instance, xử lý một số callback/lifecycle và hỗ trợ transaction, SQL script, profile, cấu hình test.

Với JUnit Jupiter, `SpringExtension` là integration layer phổ biến. Annotation `@SpringBootTest` của Spring Boot đã tích hợp `SpringExtension`, nên không cần khai báo thêm `@ExtendWith(SpringExtension.class)` trên cùng lớp trong trường hợp thông thường.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant E as SpringExtension / TestContextManager
    participant C as ApplicationContext
    participant DB as PostgreSQL Testcontainer
    participant T as Test method

    J->>E: Chuẩn bị test instance/lifecycle
    E->>C: Tải hoặc lấy context từ cache
    C->>C: Áp dụng cấu hình, tạo bean, wiring, proxy
    C->>DB: Datasource + migration khi cấu hình yêu cầu
    E->>J: Inject @Autowired vào test instance
    J->>T: @BeforeEach → @Test
    T->>C: Gọi API/service bean
    C->>DB: SQL/transaction thật
    DB-->>T: Trạng thái có thể kiểm chứng
    J->>E: Hoàn tất callback/lifecycle
```

Đây là trình tự **khái niệm**, không mô tả chính xác từng callback nội bộ. Container được khởi động trước khi datasource cần kết nối, và Spring có thể **lấy lại context đang cache** thay vì dựng mới cho mỗi test. Các test listener có thể thực hiện công việc trước/sau test method như `@Sql` hoặc transaction test.

### Bốn đối tượng không nên đánh đồng

- **JUnit test instance:** object lớp test chứa các field `@Autowired` và method `@Test`; mặc định JUnit Jupiter tạo instance mới cho mỗi test method.
- **`ApplicationContext`:** đồ thị bean Spring, có thể được cache và dùng lại giữa nhiều test method/class có cấu hình tương đương.
- **Database/broker container:** process hạ tầng độc lập, có lifecycle do Testcontainers hoặc cơ chế khác quản lý.
- **Dữ liệu nghiệp vụ:** bản ghi, message và trạng thái mutable; việc tái sử dụng context không tự cô lập dữ liệu này.

Do đó, **test instance mới không đồng nghĩa context mới**, và **context mới không đồng nghĩa database sạch** nếu nhiều test trỏ tới cùng DB/container.

## 4. Chọn đúng loại context theo mục tiêu

Một annotation tải context lớn hơn không tự làm bài test có giá trị hơn. Hãy chọn phần nào cần chạy thật dựa trên contract cần chứng minh:

| Mục tiêu | Cấu hình thường dùng | Thành phần được nạp/kiểm chứng | Giới hạn |
| --- | --- | --- | --- |
| Web mapping, JSON, validation, error handler | `@WebMvcTest` + `MockMvc` + bean cộng tác được kiểm soát | MVC slice, controller, filter tùy cấu hình | Không chứng minh service/database thật nếu đã mock |
| Repository, JPA mapping, constraint | `@DataJpaTest` + DB thật | Persistence slice, entity manager, repository | Không đi qua MVC hay service |
| Service + transaction + DB | `@SpringBootTest` + PostgreSQL container | Service bean, proxy, repository và datasource | Không chứng minh HTTP mapping nếu gọi service trực tiếp |
| API → service → PostgreSQL | `@SpringBootTest` + `@AutoConfigureMockMvc` + DB thật | MVC → service → persistence → DB | `MockMvc` không mở TCP socket thật |
| HTTP thực vào embedded server | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Port/server thực và luồng ứng dụng được kích hoạt | Cần HTTP client/test auth, tốn tài nguyên hơn |
| Spring framework thuần, cấu hình chọn lọc | `@SpringJUnitConfig` hoặc `@ContextConfiguration` + `SpringExtension` | Các bean từ cấu hình được chọn | Không tự kích hoạt mọi auto-configuration của Spring Boot |
| Event qua Kafka broker | Context phù hợp + Kafka Testcontainers | Producer/serializer/broker/listener được chọn | Cần publish record thật, không chỉ gọi handler |
| Outbound HTTP adapter | Context chứa client thật + HTTP stub server | Cấu hình HTTP client, request/response, retry | Không chứng minh đối tác production vận hành đúng |

### 4.1. `@SpringBootTest`: nạp cấu hình ứng dụng

```java
@SpringBootTest
class ApplicationWiringIT {
    @Autowired ApplicationContext context;
    @Autowired EnrollmentService service;

    @Test
    void applicationHasEnrollmentServiceBean() {
        assertThat(context.getBean(EnrollmentService.class)).isNotNull();
        assertThat(service).isNotNull();
    }
}
```

Mã ví dụ giả định `EnrollmentService` tồn tại và ứng dụng Spring Boot có cấu hình phù hợp; các import được lược bớt. Bài test trên chỉ cho thấy context có thể tạo bean service. Nó **chưa chứng minh** request HTTP chạy được, transaction đã commit hoặc SQL đúng.

Theo mặc định `@SpringBootTest` dùng môi trường web dạng `MOCK` khi có web application phù hợp; muốn dùng `MockMvc` thường thêm `@AutoConfigureMockMvc`. Nếu cần kiểm tra network server thật, chọn `RANDOM_PORT` và client tương ứng.

### 4.2. `@WebMvcTest`: context có chủ đích nhỏ hơn

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void invalidUuidIsRejectedBeforeUseCase() throws Exception {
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
}
```

Ví dụ dùng `@MockitoBean` (Spring Framework 6.2+, thường có từ Spring Boot 3.4+); các phiên bản cũ thường có `@MockBean`. Khi bật security, cần tạo principal test hợp lệ hoặc cấu hình để request đến được MVC: nếu filter từ chối `401/403` trước, bài test chưa chứng minh UUID binding. **Mock use case ở đây đúng** vì mục tiêu là web adapter; sẽ sai nếu từ kết quả này kết luận PostgreSQL được kiểm chứng.

### 4.3. `@DataJpaTest`: context slice và database

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class EnrollmentRepositoryIT {
    @Autowired EnrollmentRepository repository;

    @Test
    void mappingReadsEnrollment() {
        // Dùng PostgreSQL Testcontainers và fixture theo schema thực.
    }
}
```

`@DataJpaTest` thường áp dụng transaction cho test và rollback sau method; một datasource embedded có thể được auto-configure hoặc thay thế tùy dependency/config. `replace = NONE` giúp tránh cơ chế thay datasource test bằng embedded DB khi ta muốn dùng PostgreSQL container. Chỉ cấu hình annotation **chưa đủ**: vẫn phải cung cấp datasource thực, chạy migration tương ứng và assert dữ liệu.

### 4.4. Spring không dùng Boot

```java
@SpringJUnitConfig(classes = EnrollmentComponentConfig.class)
class EnrollmentComponentIT {
    @Autowired EnrollmentService service;

    @Test
    void contextWiresService() {
        assertThat(service).isNotNull();
    }
}
```

`@SpringJUnitConfig` kết hợp SpringExtension và `@ContextConfiguration`; nó phù hợp khi chỉ cần một configuration class thay vì toàn bộ Spring Boot application. Điều này hữu ích cho contract test của component, nhưng việc bớt cấu hình cũng có thể **bỏ qua** bean wiring hoặc auto-configuration đang được triển khai thật.

## 5. Bằng chứng từ ApplicationContext: ba mức kiểm chứng khác nhau

Cần phân biệt một số phép thử thường được đặt tên giống nhau:

| Mức | Act và assert | Có thể kết luận | Không thể kết luận |
| --- | --- | --- | --- |
| **Context-load smoke** | Context khởi tạo, bean được inject | Cấu hình cơ bản của graph không vỡ trong môi trường test | API nghiệp vụ, DB commit, event đã publish |
| **Component integration** | Gọi service bean thật rồi assert repository/DB | Wiring, AOP/transaction và các adapter nằm trong đường gọi | HTTP mapping/security nếu không đi qua MVC |
| **Boundary integration** | Gửi `MockMvc`/HTTP, đọc PostgreSQL, đợi event khi trong scope | Chuỗi tương tác thật qua các ranh giới được chọn | Những phần còn mock/stub hoặc nằm ngoài scope |

Ví dụ, annotation `@SpringBootTest` có thể tải cả ứng dụng nhưng test chỉ thực hiện `assertThat(service).isNotNull()`. Đó vẫn chủ yếu là **context-load smoke**, không phải một bài API-to-database. Ngược lại, một slice test dùng PostgreSQL thật có thể đem lại bằng chứng có giá trị hơn cho rủi ro SQL, dù context nhỏ hơn.

**Quy tắc đặt tên:** mô tả entry point, hành vi và oracle. `postEnrollmentCommitsStateAndOutbox` nói rõ hơn `contextLoads` khi mục tiêu là kiểm chứng ghi danh.

## 6. Nạp cấu hình vào ApplicationContext: Environment, profile và property sources

`ApplicationContext` dùng một `Environment` để giải quyết thuộc tính từ những nguồn được Spring Boot hỗ trợ, chẳng hạn cấu hình `application.yml`, profile-specific config, biến môi trường, system properties và các test overrides. **Giá trị hiệu lực phụ thuộc thứ tự ưu tiên**, không nhất thiết bằng nội dung một tệp YAML bất kỳ.

### 6.1. `@ActiveProfiles` lựa chọn một nhánh cấu hình

```java
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentProfileIT {
    @Autowired Environment environment;

    @Test
    void testProfileIsActive() {
        assertThat(environment.acceptsProfiles(
            Profiles.of("test"))).isTrue();
    }
}
```

Khi profile `test` được kích hoạt, Spring Boot có thể nạp `application-test.yml` bên cạnh các nguồn cấu hình khác. Test nên **biết vì sao** profile được chọn: để dùng credential sandbox, tắt scheduled job ngoài scope, hoặc chọn base URL của HTTP stub.

Một anti-pattern là profile test tắt toàn bộ security, transaction hoặc publisher rồi tuyên bố đã kiểm chứng chính các chức năng đó. Profile khác production chỉ hợp lý khi khác biệt được **chủ đích giới hạn phạm vi test**, và có bài test khác kiểm tra phần bị bỏ qua.

### 6.2. `@DynamicPropertySource` kết nối tới container có cổng động

Testcontainers thường gán JDBC port trên host một cách động. Vì vậy, không thể giả định PostgreSQL luôn ở `localhost:5432`. `@DynamicPropertySource` đăng ký supplier để Spring dùng địa chỉ do container cung cấp.

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentPostgresContextIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void datasourceReallyUsesPostgreSQL() {
        String productName = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );

        assertThat(productName).isEqualTo("PostgreSQL");
    }
}
```

Ví dụ yêu cầu Spring Boot Test, Testcontainers JUnit Jupiter/PostgreSQL, PostgreSQL JDBC driver và `JdbcTemplate`; cần import tương ứng. `@DynamicPropertySource` đưa thông tin kết nối vào **Spring Environment**, chứ không tạo bảng hoặc seed dữ liệu. Khi datasource đã có giá trị, ứng dụng vẫn cần migration và fixture.

Nếu dự án dùng Spring Boot 3.1+ cùng `spring-boot-testcontainers`, có thể dùng `@ServiceConnection` cho container được hỗ trợ để tự sinh connection details:

```java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

Đây là một **cách cấp connection details thay thế hoặc bổ sung có chủ ý** tùy framework; tránh đăng ký đồng thời các nguồn mâu thuẫn cho cùng datasource. `@ServiceConnection` cần điều kiện dependency/phiên bản hỗ trợ và không tự thực hiện migration.

### 6.3. Kiểm tra cấu hình có hiệu lực bằng hành vi

```java
String url = environment.getProperty("spring.datasource.url");
assertThat(url).contains("jdbc:postgresql:");
```

Assertion đọc property có ích khi chẩn đoán, nhưng chưa chứng minh service thực sự ghi vào database mong đợi. Nên kết hợp với một query JDBC thật hoặc test API-to-database; tránh in cả URL có credential hoặc secret lên log khi lỗi.

## 7. Ví dụ xuyên suốt: Spring context nối REST, service, transaction và PostgreSQL thật

Giả sử hệ thống có hợp đồng minh họa:

- `POST /api/enrollments` nhận hai UUID `learnerId` và `courseId`; ghi danh hợp lệ trả `201 Created` và JSON có `status: ACTIVE`.
- `EnrollmentService` kiểm tra khóa học còn mở, ngăn ghi danh trùng.
- `EnrollmentRepository` lưu enrollment trong PostgreSQL.
- `OutboxWriter` ghi một sự kiện `EnrollmentCreated` trong **cùng transaction**.
- Ghi danh lặp bị từ chối với `409 Conflict`; không tạo thêm enrollment hoặc event.
- Schema có bảng `learners(id,email)`, `courses(id,code,status)`, `enrollments(id,learner_id,course_id,status)`, `outbox_events(aggregate_id,event_type,...)`.

Ví dụ này là **mã học tập dựa trên hợp đồng giả định**, không phải một dự án có thể chạy ngay khi chưa có controller, service, migration, entity và security config.

### 7.1. Bản đồ các thành phần phải chạy thật

```mermaid
flowchart TD
    J["JUnit @Test<br/>MockMvc.perform(POST)"] --> MVC["Spring MVC / Controller"]
    MVC --> S["Service bean<br/>transaction proxy"]
    S --> R["Repository bean"]
    S --> O["OutboxWriter bean"]
    R --> DB[("PostgreSQL Testcontainer")]
    O --> DB
    Q["JdbcTemplate assertion"] --> DB
    C["Spring ApplicationContext"] -.-> MVC
    C -.-> S
    C -.-> R
    C -.-> O
```

Trong bài này, ta kiểm chứng API-to-PostgreSQL và outbox record. **Không bắt buộc** Kafka publisher hoặc external HTTP service chạy trong context này: có thể cấu hình để những background processor ngoài phạm vi không tiêu thụ outbox ngay lập tức. Nhưng không được mock repository hoặc outbox writer rồi kết luận transaction đã được kiểm chứng.

### 7.2. Mẫu JUnit integration test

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
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentApplicationContextIT {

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

        // Arrange: chỉ tạo dữ liệu tiền điều kiện trên PostgreSQL test.
        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN"
        );
    }

    @Test
    void postEnrollmentCommitsStateAndOutbox() throws Exception {
        // Act: đi qua Spring MVC, controller, service và repository thật.
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        // Assert: trạng thái đã commit, không hỏi mock repository.
        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId
        );

        String state = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId
        );

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId
        );

        assertThat(state).isEqualTo("ACTIVE");
        assertThat(events).isEqualTo(1);
    }

    @Test
    void duplicateRequestDoesNotCreateAnotherRowOrEvent()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isConflict());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId
        );

        assertThat(rows).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }

    private String requestJson() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### 7.3. Đọc đúng giá trị của test

1. **`ApplicationContext` khởi tạo graph thật:** controller, service, repository, transaction manager, datasource; nếu bean wiring lỗi, context có thể không khởi tạo.
2. **Testcontainers cấp database thật:** `@DynamicPropertySource` đưa JDBC URL động vào Spring. Migration (Flyway/Liquibase nếu có) phải áp dụng schema trước lúc fixture được tạo.
3. **`MockMvc` kích hoạt MVC:** request qua JSON binding, controller và service trong tiến trình. Không mở TCP socket thật.
4. **Spring AOP/transaction được dùng qua bean proxy:** thao tác của service có thể được bao bởi transaction tùy cách ứng dụng cấu hình.
5. **Oracle JDBC đọc DB:** response `201` chưa đủ; ta xác minh enrollment và outbox hiện diện.
6. **Bài duplicate dùng đường API thật:** assert không thêm hàng/event khi request được gửi lại.

**Chú ý:** cần đảm bảo security cho phép request test với principal phù hợp. Nếu background job có thể publish/xóa outbox trong lúc test đọc DB, phải kiểm soát lifecycle/policy trong phạm vi test hoặc thay đổi oracle. Không vô hiệu hóa **outbox writer** vì chính nó là thành phần đang được kiểm chứng.

### 7.4. Tính độc lập của oracle

Nếu event bị ghi nhầm `aggregate_id`, phép đếm theo enrollment ID có thể không tìm thấy event mong đợi và test thất bại (tốt). Nhưng nếu bug tạo event mồ côi với ID khác sau một request bị từ chối, query chỉ đi theo enrollment hiện hữu có thể **bỏ sót** event đó. Khi nghiệp vụ đòi hỏi “không có event cho command bị từ chối”, nên lưu `requestId`/`commandId` vào outbox và assert độc lập theo ID ấy. Oracle phải được chọn theo lỗi cần bắt.

## 8. AOP và transaction: lý do gọi bean qua context quan trọng

Spring thường thực thi `@Transactional` nhờ proxy hoặc cơ chế AOP được cấu hình. Khi một thành phần khác gọi vào một method của **Spring-managed proxy**, interceptor có cơ hội tạo/join transaction trước khi method chạy.

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final OutboxWriter outboxWriter;

    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter) {
        this.repository = repository;
        this.outboxWriter = outboxWriter;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        UUID enrollmentId = repository.insert(command);
        outboxWriter.insertEvent(enrollmentId, "EnrollmentCreated");
        return enrollmentId;
    }
}
```

Ví dụ giả định các interface/class nghiệp vụ tồn tại. Khi controller inject `EnrollmentService` từ context và gọi `enroll`, Spring có thể áp dụng transaction interceptor. Nhưng nếu test tự làm `new EnrollmentService(repository, outboxWriter)`, nó bỏ qua proxy và transaction infrastructure của Spring.

### Tự gọi method trong cùng đối tượng (*self-invocation*)

```java
public void process(EnrollCommand command) {
    enroll(command); // gọi bên trong cùng instance
}

@Transactional
public UUID enroll(EnrollCommand command) {
    // ...
}
```

Trong chế độ Spring AOP dùng proxy thông thường, lời gọi `this.enroll(...)` **không đi qua proxy**, nên annotation trên method được gọi nội bộ có thể không tạo transaction như kỳ vọng. Một unit test tạo object thủ công cũng không kiểm chứng cơ chế đó. Integration test kích hoạt đúng entry point giúp lộ ra lỗi transaction khi bạn cố ý thử nhánh rollback.

Không nên hiểu rằng mọi method được gắn `@Transactional` luôn được proxy; các chi tiết như proxy mode, lời gọi internal, visibility và transaction manager đều quan trọng.

### Kiểm chứng rollback thực chất

Giả sử service đã INSERT enrollment nhưng ghi outbox thất bại trong cùng transaction. Theo hợp đồng, **cả hai thay đổi phải rollback**.

```text
Given: learner và course hợp lệ trên PostgreSQL
When:
  - API gọi service bean thật
  - repository ghi enrollment
  - outbox writer phát sinh lỗi có kiểm soát trước commit
Then:
  - response thể hiện lỗi theo API contract
  - không có enrollment được commit
  - không có outbox event được commit
```

Hãy gây lỗi ở đúng điểm trong luồng nghiệp vụ; test sẽ có mức bằng chứng khác nhau tùy bạn dùng **adapter thật với constraint lỗi** hay **fault injection ở outbox adapter**. Nếu mock toàn bộ persistence, test có thể kiểm tra xử lý exception nhưng chưa chứng minh rollback PostgreSQL.

## 9. Transaction của test không phải transaction của use case

Spring TestContext hỗ trợ `@Transactional` trên test method/class. Trong những bài repository slice test, nó có thể mở transaction trước test và tự rollback sau test; đây là cách cô lập dữ liệu thuận tiện khi chỉ cần kiểm tra mapping, query, flush hoặc constraint.

Nhưng với bài test API-to-database, việc đặt `@Transactional` trên test có thể tạo **bằng chứng sai về commit**:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional // Cẩn trọng khi muốn chứng minh commit thật.
class EnrollmentApiIT {
    // ...
}
```

- `MockMvc` thường xử lý request đồng bộ trên cùng thread với bài test. Transaction của test có thể bao lấy lời gọi ứng dụng; JDBC assertion vẫn đọc được những thay đổi **chưa commit**, rồi toàn bộ bị rollback sau test.
- Với embedded HTTP server chạy trên thread khác (`RANDOM_PORT`), transaction của test **không tự truyền** sang request server, nên rollback phía test không nhất thiết xóa dữ liệu server đã commit.
- Nếu service thực thi bất đồng bộ hoặc listener Kafka chạy thread khác, transaction context cũng không tự lan sang thread đó.

**Thiết kế đáng tin:** tạo fixture có transaction/commit rõ ràng; không bọc toàn bộ API test bằng test transaction nếu mục tiêu là kết quả bền vững; gọi API hoặc service qua Spring bean; quan sát dữ liệu sau khi transaction nghiệp vụ hoàn tất, bằng một nguồn đọc độc lập.

### `@Sql` trong Spring TestContext

`@Sql` có thể thực thi script trước hoặc sau test theo lifecycle do Spring quản lý:

```java
@Test
@Sql(
    scripts = "/db/testdata/open-course.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
void createsEnrollmentWithPreparedFixture() {
    // API call và assertions...
}
```

Script `ISOLATED` sử dụng transaction riêng, được commit theo cấu hình transaction manager phù hợp, giúp request nhìn thấy fixture. Chỉ nạp dữ liệu **sau khi migration tạo schema**; nếu chạy SQL fixture ở `PostgreSQLContainer.withInitScript` trước Flyway, có thể lỗi vì bảng chưa có.

Đừng lạm dụng `DELETE ALL` hoặc `TRUNCATE CASCADE` trong cleanup nếu các test song song chia sẻ DB; ưu tiên UUID và namespace riêng hoặc DB/schema riêng theo nhóm test.

## 10. Context cache: lợi ích về hiệu năng và rủi ro về trạng thái

Khởi tạo Spring `ApplicationContext` có thể tốn thời gian vì component scanning, auto-configuration, connection pools và migrations. Spring TestContext có **cache context** trong quá trình chạy test để những test có cấu hình tương đương không phải dựng lại mọi bean.

### Những yếu tố làm xuất hiện context khác nhau

| Yếu tố | Hệ quả với cache hoặc hành vi test |
| --- | --- |
| Configuration classes/locations và context loader | Có thể tạo cache key khác |
| Active profiles `@ActiveProfiles` | Profile khác dẫn tới context cấu hình khác |
| Test property sources, properties | Giá trị/cấu hình test có thể dẫn tới context khác |
| Context customizers, bean overrides | `@MockitoBean` và cấu hình test có thể làm phân mảnh cache |
| `@DynamicPropertySource` method | Tham gia customizer/cache-key; giá trị động đòi hỏi chú ý lifecycle |
| Parent/child context hierarchy | Tăng độ phức tạp khi cache và dirties context |
| `@DirtiesContext` | Đánh dấu context cần đóng/loại khỏi cache thay vì dùng lại |

**Điểm dễ bỏ sót:** việc reset dữ liệu nghiệp vụ không đồng nghĩa phải loại bỏ `ApplicationContext`. Một context có thể được dùng lại an toàn nếu các bean có cấu hình tương thích và fixture độc lập. Ngược lại, hai class có trông giống cấu hình nhưng dùng **container khác đã dừng** có thể tái sử dụng datasource stale nếu chiến lược vòng đời không khớp.

### Container lifecycle và context cache phải ăn khớp

Ví dụ rủi ro:

1. Class A có `@Container static` PostgreSQL, chạy xong container A dừng.
2. Spring TestContext vẫn cache một context có datasource trỏ tới port của A.
3. Class B có cache key phù hợp và vô tình lấy lại context ấy, nhưng dự định dùng container B.
4. Truy vấn của B gặp connection refused hoặc kết nối nhầm nơi.

Các hướng xử lý được cân nhắc theo quy mô suite:

- **Container dùng chung có lifecycle đủ dài** cho nhiều lớp và config ổn định; đồng thời fixture phải cách ly giữa lớp/test.
- **Context riêng cho từng cấu hình/container** nếu các giá trị động thật sự khác nhau; có thể dùng `@DirtiesContext` tại điểm cần thiết.
- **Không vô điều kiện cache context** khi test thay đổi bean definition/property theo lớp hoặc dùng inheritance của `@DynamicPropertySource` nhưng supplier trả giá trị khác.

Không dùng `@DirtiesContext` như một cách dọn dữ liệu nghiệp vụ trong mọi test: nó tốn thời gian, có thể khiến cả context và connection pool bị tạo lại nhưng vẫn không xóa database bên ngoài.

### Context cache không phải bộ nhớ toàn CI

Cache hoạt động theo JVM/quá trình thực thi và cấu hình framework, không tự chia sẻ giữa nhiều Gradle fork hoặc CI runner. Không dựa vào cache để đồng bộ tài nguyên ngoài. Ngược lại, không nên giả định hai task riêng sẽ luôn sử dụng cùng bean instance chỉ vì có annotation giống nhau.

## 11. Mock và test bean: kiểm soát phạm vi mà không làm mất bằng chứng

Một trong những khả năng mạnh của Spring TestContext là thay thế hoặc bổ sung bean trong context test. Đây vừa là công cụ cô lập dependency, vừa là nguồn tạo bài test “xanh giả”.

### Ba lựa chọn

| Lựa chọn | Khi phù hợp | Khi không phù hợp |
| --- | --- | --- |
| **Mock/spy bean** (`@MockitoBean`, `@MockitoSpyBean` khi được hỗ trợ) | Test controller mapping hoặc kiểm tra cách service xử lý lỗi từ một dependency ngoài scope | Test SQL, transaction, broker, HTTP client mà chính bean cần kiểm chứng bị mock |
| **`@TestConfiguration`** | Định nghĩa Clock cố định, HTTP stub base URL/config hoặc bean phụ trợ test | Âm thầm thay service/persistence thật khi muốn kiểm tra wiring production |
| **Bean production thật** | Test tích hợp ranh giới thật; Spring inject cùng cấu trúc triển khai | Một số phụ thuộc không an toàn hoặc không sẵn sàng cần stub có chủ đích |

Ví dụ, để test HTTP client adapter, hãy giữ bean client thật và trỏ URL đến WireMock. Nếu thay chính HTTP client bằng mock, test không kiểm chứng request serialization, header, timeout hoặc response mapping.

### Hậu quả với cache

Các test class dùng các tổ hợp mock bean khác nhau có thể có cấu hình context khác nhau và giảm khả năng tái sử dụng cache. Khi mục tiêu chỉ là kiểm tra một HTTP controller, `@WebMvcTest` thường rẻ và rõ ràng hơn tải toàn bộ ứng dụng rồi mock nhiều bean ngẫu nhiên.

**Quy tắc:** trước khi thêm `@MockitoBean`, hỏi “bean này có nằm **trong ranh giới** mà test đang tuyên bố chứng minh không?”. Nếu có, mock có thể phá giá trị của test.

## 12. ApplicationContext và các phụ thuộc bất đồng bộ

Spring context có thể quản lý `KafkaTemplate`, listener container, scheduler hoặc application event listener. Việc các bean ấy có mặt **không chứng minh** message đi qua broker thành công.

### Kafka: context khởi tạo ≠ broker đã xử lý event

Một bài consumer integration test cần:

```text
Given:
  Kafka container chạy thật, topic được tạo
  Spring context có listener + deserializer đúng schema
  Fixture PostgreSQL và eventId/correlationId riêng
When:
  Test producer gửi event qua broker vào đúng topic
Then:
  Listener nhận và xử lý; kết quả ghi DB đúng contract
  Event lặp không tạo tác động nghiệp vụ thứ hai
```

Nếu chỉ gọi `consumer.handle(event)` qua Spring bean, có thể kiểm tra logic handler nhưng **không** kiểm chứng listener registration, topic, group, serialization hoặc offset/ack. Khi cần xác nhận producer, nên gửi từ publisher thật tới Kafka Testcontainers rồi dùng consumer probe kiểm tra record.

Chờ bất đồng bộ bằng điều kiện quan sát được và timeout hữu hạn, ví dụ:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(eventId)).isEqualTo(1)
    );
```

Đây là mẫu sử dụng Awaitility; `accessQueries`/`eventId` giả định thuộc fixture dự án. Tránh dùng `Thread.sleep` cố định. Với assertion **không có side effect**, cần tín hiệu message đã xử lý/kết thúc (offset/ack, DLQ hoặc trạng thái) trước khi kết luận.

### Outbound HTTP: context cấu hình client ≠ đối tác production

Trong test, Spring context có thể inject `PartnerHttpClient` thật, còn property base URL trỏ tới HTTP stub server. Test gửi request qua adapter và kiểm tra URL, header, JSON, timeout/retry. Nó kiểm chứng **client integration với server mô phỏng**, không chứng minh API đối tác thật đang hoạt động; điều đó cần contract hoặc smoke test có kiểm soát.

## 13. Những lỗi khi nạp ApplicationContext và cách chẩn đoán

Thông báo `Failed to load ApplicationContext` là **triệu chứng tổng quát**, không phải một nguyên nhân duy nhất. Cần đọc exception gốc và phân loại theo giai đoạn.

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Bean không được scan, bị profile/conditional vô hiệu, thiếu cấu hình | Kiểm tra package, active profile và bean definition |
| `NoUniqueBeanDefinitionException` | Có nhiều implementation cùng type, injection không rõ | Kiểm tra `@Qualifier`/`@Primary` và bean graph |
| `BeanCreationException` | Constructor/init callback hoặc dependency thất bại | Đọc chuỗi `Caused by` đến lỗi gốc |
| DB `Connection refused` khi context mở | Datasource trỏ sai port/host; container chưa ready | Kiểm tra `@DynamicPropertySource` và container lifecycle |
| Flyway migration lỗi trước test | Schema/migration sai hoặc DB chưa sạch | Đọc lỗi SQL/migration history, không bỏ qua startup error |
| Test `@WebMvcTest` thiếu service bean | Slice không nạp service như full context | Mock/import bean phù hợp khi ngoài web scope |
| `MockMvc` trả `401/403` thay vì `400` | Security filter chặn trước validation | Thiết lập principal test đúng mục tiêu |
| Test dùng H2 dù nghĩ là PostgreSQL | Datasource bị embedded replacement hoặc property khác ghi đè | Hỏi metadata `DatabaseProductName`, kiểm tra datasource |
| SQL chỉ lỗi trên CI | Engine/version/schema/locale khác môi trường dev | Pin image, dùng migration thật, thu container log |
| Lớp sau fail sau khi lớp trước pass | Cached context trỏ container đã dừng hoặc state dùng chung | Sửa context/container lifecycle, fixture isolation |
| Mỗi lớp tạo context lại dù config tương tự | Profiles/mock beans/dynamic overrides khác nhau | Đối chiếu context customizers và config |
| Test pass dù nghiệp vụ không commit | `@Transactional` của test che trạng thái | Gọi API/service ngoài transaction test và xác minh commit |

### Quy trình khoanh vùng

1. **Lỗi trước khi test method chạy?** Kiểm tra startup container, context initialization, bean wiring, migration và profile.
2. **Context chạy được nhưng API không đến service?** Kiểm tra security, request mapping, validation và controller advice.
3. **Service chạy nhưng DB không đúng?** Kiểm tra transaction proxy, datasource thực, schema, query/constraint và fixture.
4. **DB đúng nhưng Kafka/HTTP sai?** Xác minh broker, topic, serializer, listener, HTTP stub/URL và chính sách retry.
5. **Chỉ CI thất bại?** So sánh image version, resources, clock/locale, cache lifecycle, parallelism và logs, không tự động tăng sleep.

Một context-load test xanh giúp loại bỏ **một lớp lỗi**, nhưng không thay thế những bài test đi qua từng ranh giới nghiệp vụ.

## 14. Giữ test có ApplicationContext ổn định và hợp lý về chi phí trong CI

### Cô lập fixture thay vì tái tạo context liên tục

- Tạo UUID riêng cho mỗi test, chuẩn bị learner/course rõ ràng, không dựa dữ liệu của test chạy trước.
- Đọc DB theo chính các ID đã tạo; tránh `findFirst()` và các query không có điều kiện.
- Không xóa toàn bộ bảng dùng chung khi test chạy song song; cleanup có chọn lọc hoặc dùng schema/database riêng.
- Giữ test instance, Spring context, DB container và dữ liệu nghiệp vụ là **bốn phạm vi vòng đời khác nhau**.

### Quản lý startup và giới hạn độ phủ

- Ưu tiên `@WebMvcTest` cho lỗi JSON/HTTP và `@DataJpaTest` cho JPA mapping; dùng `@SpringBootTest` khi cần kiểm tra **đường nối thật** qua nhiều bean.
- Dùng PostgreSQL Testcontainers cho các test cần SQL/constraint/transaction giống production.
- Dùng Kafka Testcontainers hoặc HTTP stub khi broker/client thực sự nằm trong scope; không kéo tất cả dependency vào một test đơn giản.
- Dùng profile test có chủ đích; không vô hiệu hóa chính các chức năng đang kiểm chứng.
- Đợi readiness của container và điều kiện hoàn tất bất đồng bộ; có timeout hữu hạn và log khi lỗi.
- Tránh thay đổi static state, system properties hoặc global feature flags rồi để rò rỉ sang test khác.

### Gradle/JUnit Platform và nhóm test

Ví dụ phân nhóm integration test bằng JUnit Jupiter:

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentApplicationContextIT {
    // ...
}
```

Gradle có thể cấu hình `useJUnitPlatform { includeTags("integration") }` cho task `integrationTest` và `excludeTags("integration")` cho task nhanh. Với Maven, Surefire/Failsafe có thể dùng pattern `*Test`/`*IT` hoặc filter tương ứng.

**Điều kiện tiên quyết:** test thực sự được build task phát hiện và thực thi. Tên lớp `*IT`, `@Tag` hoặc annotation Spring không tự biến nó thành required CI check. Hãy kiểm tra report có số test chạy và fail khi test integration bị lỗi; đừng chỉ đọc dòng “BUILD SUCCESSFUL”.

## 15. Bài thực hành: chọn context phù hợp và tìm “xanh giả”

Nhóm phát triển có các bài test sau:

```java
// A. Chỉ chứng minh context có bean
@SpringBootTest
class EnrollmentContextSmokeTest {
    @Autowired EnrollmentService service;
    @Test void contextLoads() {
        assertThat(service).isNotNull();
    }
}

// B. Chạy riêng controller qua web slice
@WebMvcTest(EnrollmentController.class)
class EnrollmentWebTest {
    @MockitoBean EnrollmentUseCase useCase;
    // @Test: MockMvc kiểm tra HTTP 400/409
}

// C. Gọi service tự khởi tạo, không qua context
class EnrollmentServiceTest {
    @Test void enrolls() {
        EnrollmentService service =
            new EnrollmentService(fakeRepository, fakeOutbox);
        // assert kết quả nghiệp vụ
    }
}
```

**Câu hỏi:** Nếu production đang lỗi vì PostgreSQL unique constraint thiếu và `@Transactional` không được áp dụng đúng, bài nào trong A/B/C đủ chứng minh hệ thống xử lý ghi danh trùng an toàn? Vì sao?

**Gợi ý:** Không bài nào ở trên đủ. Cần thêm một bài **service-to-PostgreSQL** hoặc **API-to-PostgreSQL**, trong đó service và repository được inject từ `ApplicationContext`, database/migration là PostgreSQL thật, fixture độc lập và kiểm tra trạng thái sau commit. Nếu muốn chứng minh HTTP trả `409`, entry point phải đi qua MVC thay vì gọi service trực tiếp. Để bắt race condition, cần test concurrent requests với unique constraint trên database thật.

### Thiết kế phương án bổ sung

| Cần chứng minh | Context và điểm vào | Assertion |
| --- | --- | --- |
| Controller nhận request và map lỗi | `@WebMvcTest` + `MockMvc` | HTTP status/JSON, service chỉ được gọi khi input hợp lệ |
| Service có transaction proxy thật | `@SpringBootTest`, gọi bean qua context | Gây lỗi outbox, kiểm tra rollback PostgreSQL |
| Schema unique constraint đúng | `@DataJpaTest` hoặc `@SpringBootTest` + PostgreSQL Testcontainers | INSERT trùng không thành công; số bản ghi cuối đúng |
| API tạo enrollment và outbox | `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | `201`, enrollment `ACTIVE` và một outbox event đã commit |
| Kafka nhận sự kiện | Context publisher thật + Kafka Testcontainers | Consumer probe nhận đúng topic/key/payload |
| HTTP client gọi đối tác đúng | Context với HTTP client thật + WireMock | URL/header/body, timeout và ánh xạ lỗi |

### Câu hỏi tự đánh giá

1. Vì sao `ApplicationContext` là phần trung tâm để kiểm thử bean wiring và AOP, nhưng tự nó chưa chứng minh mọi tương tác hạ tầng đúng?
2. `SpringExtension` và `Spring TestContext` làm nhiệm vụ gì trong lifecycle JUnit Jupiter?
3. Khi nào `@WebMvcTest` phù hợp hơn `@SpringBootTest`?
4. Một test `@SpringBootTest` có mọi repository là mock đã chứng minh PostgreSQL thật chưa?
5. Sự khác nhau giữa `@ActiveProfiles` và `@DynamicPropertySource` là gì?
6. Vì sao container tĩnh theo test class vẫn có thể xung đột với Spring context cache?
7. Tại sao gọi `new EnrollmentService(...)` có thể bỏ qua transaction interceptor?
8. Với `MockMvc` và `@Transactional` trên test method, điều gì khiến assertion về commit có thể sai?
9. Dùng `@DirtiesContext` có tự làm sạch bản ghi PostgreSQL và Kafka topic không?
10. Để nói “Spring integration test đã kiểm tra Kafka”, hành động và bằng chứng nào phải có?

## 16. Checklist review một bài Spring integration test

- [ ] Có tuyên bố rõ **ranh giới và hành vi cần kiểm chứng**; không dùng mỗi `contextLoads` thay cho test nghiệp vụ.
- [ ] Chọn đúng annotation: web slice, persistence slice, full context hay server thực.
- [ ] Những bean nằm **trong scope** chạy thật; các mock/test beans chỉ thay phụ thuộc ngoài scope.
- [ ] Active profile, configuration và datasource được chọn có chủ đích.
- [ ] Container được cấp kết nối động; không hardcode cổng host.
- [ ] Schema do migration/khởi tạo phù hợp với đường triển khai.
- [ ] Test kích hoạt đúng entry point: `MockMvc`/HTTP, service bean, repository, Kafka hoặc outbound client.
- [ ] Assertion quan sát response, DB đã commit, outbox/message hoặc HTTP call theo hợp đồng.
- [ ] Test không dùng transaction của test để che commit/rollback của service.
- [ ] Fixture dùng ID riêng, không phụ thuộc thứ tự chạy, tránh cleanup toàn cục trên tài nguyên dùng chung.
- [ ] Context cache và lifecycle Testcontainers nhất quán giữa các lớp.
- [ ] Test bất đồng bộ có điều kiện kết thúc và timeout hữu hạn; không chỉ dùng sleep.
- [ ] CI thực sự chạy lớp test, giữ báo cáo và log startup khi context/container lỗi.

## 17. Tổng kết

**`ApplicationContext` là nơi Spring lắp ghép các thành phần ứng dụng theo cấu hình hiệu lực**, còn **Spring TestContext** đưa môi trường ấy vào vòng đời JUnit để kiểm tra bean wiring, proxy, transaction và tương tác giữa các adapter. Giá trị của integration test không nằm ở việc annotation `@SpringBootTest` xuất hiện, mà nằm ở **đường đi thật đã được kích hoạt và bằng chứng được quan sát**. Hãy chọn context vừa đủ, kết nối PostgreSQL/Kafka/HTTP stub khi các dependency đó thuộc phạm vi, chuẩn bị fixture độc lập, kiểm tra sau commit và phối hợp context cache với Testcontainers lifecycle. Như vậy, các bài test Spring mới phát hiện được lỗi tích hợp thực sự và chạy ổn định trong CI.
