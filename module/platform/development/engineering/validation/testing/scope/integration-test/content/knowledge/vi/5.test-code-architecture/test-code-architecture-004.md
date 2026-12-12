# Tránh gọi tắt qua nhiều lớp khiến ranh giới cần kiểm tra bị bỏ qua

## 1. Vấn đề: bài test xanh nhưng luồng thực tế vẫn hỏng

Trong một hệ thống Spring Boot, cùng một hành vi nghiệp vụ có thể được kích hoạt theo nhiều cách: gọi thẳng phương thức của service, gọi REST controller qua `MockMvc`, gửi HTTP qua cổng đang mở, viết trực tiếp vào database hoặc phát một message qua Kafka. Các cách đó **không đi qua cùng một tập thành phần**. Vì thế, chúng cung cấp những bằng chứng khác nhau.

Giả sử bài test gọi `enrollmentService.enroll(...)` rồi assert một bản ghi được tạo. Nó có thể chứng minh service hoạt động cùng repository; nhưng test chưa đi qua **HTTP routing, security filter, JSON binding, Bean Validation, exception handler hoặc serializer của response**. Nếu controller trả sai `409` thành `500`, bài test gọi service trực tiếp vẫn xanh.

Ngược lại, test chỉ gọi `controller.create(...)` như một phương thức Java thuần có thể bỏ qua toàn bộ hành vi của Spring MVC. Test đó thậm chí không chắc phát hiện request có Content-Type sai hay field JSON sai kiểu. Việc “đi tắt” qua một lớp là hợp lệ khi lớp đó **nằm ngoài mục tiêu kiểm thử**; nó trở thành lỗi kiến trúc mã test khi chúng ta tuyên bố kiểm chứng một ranh giới mà lời gọi test thực sự không đi qua.

Bài học này thuộc chương **Kiến trúc mã kiểm thử**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` về thiết kế kiểm thử tích hợp giữa API, service, database, messaging và các phụ thuộc bên ngoài. Trọng tâm là dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu sao cho test chứng minh đúng tương tác thực sự diễn ra trong môi trường vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ và kiểm tra **đường đi thực thi** của một integration test so với luồng production.
2. Nhận biết test bị gọi tắt, mock sai vị trí hoặc assert quá hẹp nên bỏ qua ranh giới cần kiểm tra.
3. Chọn entry point thích hợp: HTTP/`MockMvc`, service, repository adapter, Kafka hoặc outbound HTTP client.
4. Thiết kế test dùng Spring TestContext, PostgreSQL Testcontainers và assertions ở nhiều đầu ra để xác minh luồng API-to-database.
5. Phân biệt setup/teardown dữ liệu với **hành động chính** của test; kiểm soát transaction, messaging bất đồng bộ và chạy song song trên CI.

## 2. “Ranh giới cần kiểm tra” nghĩa là gì?

**Ranh giới tích hợp** là nơi hai thành phần phối hợp bằng hợp đồng có thể bị vi phạm: DTO ↔ controller, controller ↔ service, service ↔ persistence adapter, adapter ↔ PostgreSQL, publisher ↔ Kafka, consumer ↔ HTTP API của đối tác.

Ta xét use case **ghi danh học viên** của một nền tảng học tập:

- Client gửi `POST /api/enrollments` với `learnerId` và `courseId`.
- Security và Spring MVC xử lý request; `EnrollmentController` tạo command cho `EnrollmentService`.
- Service kiểm tra học viên/khóa học, ngăn ghi danh trùng và mở transaction theo thiết kế.
- Repository ghi enrollment trạng thái `ACTIVE` vào PostgreSQL; outbox writer ghi `EnrollmentCreated` cùng transaction.
- Sau commit, publisher gửi event tới Kafka; consumer nhận, xử lý idempotency và gọi HTTP API cấp quyền học tập.

```mermaid
flowchart LR
    C["Client"] --> F["Security / filter"]
    F --> W["REST routing + JSON binding"]
    W --> S["Enrollment service"]
    S --> R["Repository adapter"]
    R --> DB[("PostgreSQL")]
    S --> O["Outbox writer"]
    O --> DB
    DB --> P["Outbox publisher"]
    P --> K[("Kafka")]
    K --> H["Consumer"]
    H --> X["External HTTP adapter"]
    X --> E["Đối tác"]
```

Từng mũi tên có thể là một điểm phát sinh lỗi riêng: validation không chạy, kiểu dữ liệu đổi sai, transaction không bao trùm outbox, event sai schema hoặc HTTP client thiếu timeout.

### Phạm vi test là tập những nút và cạnh thực sự được kích hoạt

Nếu một test chỉ chạy `S → R → PostgreSQL`, nó **không** kiểm tra cạnh `Client → Security → REST`. Nếu producer được mock, test cũng không kiểm tra việc message có đến broker. Do đó cần đặt tên và mô tả test theo **những gì thực sự chạy**, không theo chức năng mà người viết mong muốn.

| Khẳng định cần chứng minh | Điểm vào bắt buộc | Những phần cần chạy thật | Lời gọi tắt làm mất bằng chứng |
| --- | --- | --- | --- |
| API nhận JSON và ánh xạ lỗi đúng | `MockMvc` hoặc HTTP client | MVC routing, binding, validation, advice; security nếu trong scope | Gọi thẳng phương thức controller hoặc service |
| Use case điều phối và ghi dữ liệu đúng | Service hoặc API | Service, repository adapter, DB thật | Mock repository rồi kết luận “đã commit” |
| API tạo ghi danh đã commit | `MockMvc` hoặc HTTP socket | MVC, service, transaction, persistence, DB thật | Chèn thẳng hàng vào DB và xem đó là thao tác API |
| Schema/migration và unique constraint đúng | Repository/SQL driver trong test | PostgreSQL thật cùng migration | Thay PostgreSQL bằng repository mock |
| Publisher thực sự gửi event | Trigger publisher/outbox | Serializer, broker và đường publish thật | `verify(mockPublisher).send(...)` |
| Consumer thực sự nhận/giải mã message | Publish message vào broker | Broker, deserializer, listener, handler | Gọi trực tiếp `consumer.handle(event)` rồi nhận là test Kafka |
| HTTP adapter diễn giải lỗi đối tác | Gọi HTTP client adapter | HTTP client thật và server stub có socket | Mock chính HTTP client rồi assert giá trị giả |

Lưu ý: gọi service trực tiếp **không sai** khi tên và mục tiêu của test là `service-to-database integration`; vấn đề là dùng kết quả đó để kết luận một đường API hoặc messaging chưa được kích hoạt đã đúng.

## 3. Bốn kiểu “đi tắt” phổ biến

### 3.1. Bỏ qua HTTP adapter

Ví dụ một test được đặt tên `createEnrollmentApiReturns201` nhưng chỉ thực hiện:

```java
// Sai phạm vi nếu mục tiêu là kiểm tra API:
EnrollmentResult result = enrollmentService.enroll(learnerId, courseId);
assertThat(result.status()).isEqualTo(ACTIVE);
```

Lời gọi này bỏ qua route mapping, content negotiation, authentication/authorization ở HTTP, deserialization, Bean Validation, `@ControllerAdvice` và body JSON trả về. Một API có thể trả `500` vì exception mapping sai dù service trả kết quả đúng.

Nếu mục tiêu là hợp đồng REST, cần kích hoạt ranh giới web:

```java
// Ví dụ thao tác chính; giả định có MockMvc và request fixture hợp lệ.
mvc.perform(post("/api/enrollments")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.status").value("ACTIVE"));
```

`MockMvc` chạy các thành phần Spring MVC **trong tiến trình**, không dùng HTTP socket thật. Để kiểm tra network port, embedded server, cấu hình servlet container hoặc HTTP client thực, hãy dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` với HTTP client thích hợp. Chọn cách nào phụ thuộc chính xác ranh giới cần chứng minh.

### 3.2. Bỏ qua application service bằng cách gọi repository

```java
// Sai phạm vi nếu mục tiêu là kiểm tra nghiệp vụ ghi danh qua API:
enrollmentRepository.save(new Enrollment(learnerId, courseId, ACTIVE));
assertThat(enrollmentRepository.count()).isEqualTo(1);
```

Đoạn trên có thể kiểm tra mapping/persistence, nhưng chưa xác minh các quy tắc của service: khóa học còn mở không, đã tồn tại enrollment chưa, transaction có ghi outbox cùng lúc không, lỗi duplicate chuyển thành `409` như thế nào.

**Cần phân biệt hai vai trò của truy cập database trong test:**

- `Arrange`: dùng JDBC/SQL để chuẩn bị học viên, khóa học và fixture là hợp lệ; đây không phải hành động nghiệp vụ đang được kiểm tra.
- `Assert`: dùng một câu truy vấn riêng để đọc trạng thái cuối cũng hợp lệ; đây là oracle độc lập để phát hiện sai sót.
- `Act`: nếu claim là “API ghi danh”, phải gửi request qua API; không được dùng `INSERT`/`save()` thay cho thao tác ghi danh rồi khẳng định API đúng.

### 3.3. Mock mất ranh giới hạ tầng

```java
// Test này chỉ chứng minh service yêu cầu lưu; chưa chứng minh persistence.
when(repository.save(any())).thenReturn(savedEnrollment);
EnrollmentResult result = service.enroll(learnerId, courseId);
verify(repository).save(any());
```

Mockito có ích khi muốn kiểm tra thuật toán và điều phối mà không kéo theo hạ tầng. Nhưng khi mục tiêu là JPA mapping, SQL, unique constraint, khóa ngoại hoặc commit/rollback, repository cần kết nối đến **engine DB thật**. Với ứng dụng dùng PostgreSQL, Testcontainers PostgreSQL thường thích hợp hơn thay thế ngầm bằng H2.

### 3.4. Bỏ qua message broker hoặc HTTP transport

```java
// Không chứng minh producer đã serialize và publish thành công:
verify(eventPublisher).publish(any(EnrollmentCreated.class));

// Không chứng minh listener Kafka có thể deserialize message từ topic:
accessConsumer.handle(knownGoodEvent);

// Không chứng minh HTTP request/outbound headers có đúng:
when(partnerClient.grantAccess(any())).thenReturn(success);
```

Để chứng minh Kafka, phải có producer/consumer thật cùng broker thử nghiệm và kích hoạt từ ranh giới cần đo: publish message vào topic để kiểm tra ingress, hoặc ghi outbox và chạy publisher để kiểm tra egress. Để chứng minh HTTP client, dùng adapter thật gọi tới WireMock/MockWebServer để quan sát URL, headers, payload, timeout và cách diễn giải response.

## 4. Quy trình xác định điểm vào trước khi viết test

Trước khi viết code, mô tả test bằng một câu:

> “Khi **[kích thích tại ranh giới X]**, hệ thống phải thực hiện **[chuỗi thành phần cần chạy thật]** và tạo **[quan sát Y]**.”

Sau đó trả lời bốn câu hỏi:

1. **Ai thực sự kích hoạt hành vi trong production?** Browser, HTTP API client, Kafka broker, scheduled job hay một service khác?
2. **Lỗi nào bài test phải bắt được?** DTO binding, business rule, database constraint, transaction, serializer, network timeout?
3. **Những cạnh nào phải đi qua để bắt lỗi ấy?** Vẽ đường đi; không đặt mock ở cạnh đang cần chứng minh.
4. **Oracle đặt ở đâu?** HTTP response, database đã commit, Kafka record, hành vi consumer, request đến server đối tác?

Ví dụ với chức năng ghi danh:

| Tên test thể hiện phạm vi | Entry point | Các tích hợp thật | Assertion chính |
| --- | --- | --- | --- |
| `EnrollmentControllerWebTest` | `MockMvc` | MVC + validation + controller; service mock | Request sai trả `400`, request bị từ chối không gọi service |
| `EnrollmentRepositoryIT` | Repository adapter | JPA/JDBC + PostgreSQL | Mapping đúng, unique constraint thực thi |
| `EnrollmentServicePersistenceIT` | Service | Service + transaction + repository + PostgreSQL | Bất biến nghiệp vụ và rollback đúng |
| `EnrollmentApiDatabaseIT` | `MockMvc` | MVC + service + PostgreSQL + outbox | `201`, enrollment và event đã ghi; duplicate không nhân đôi |
| `OutboxPublisherKafkaIT` | Outbox record/trigger | Publisher + serializer + Kafka | Event đúng topic/key/payload và policy retry |
| `AccessConsumerKafkaIT` | Message gửi vào topic | Kafka + deserializer + listener + service | Thông điệp hợp lệ được xử lý, message trùng không tạo side effect kép |
| `PartnerHttpClientIT` | Outbound HTTP adapter | Client thật + local HTTP stub | Header, body, timeout và ánh xạ lỗi chính xác |

Nhãn `IT` chỉ là quy ước tên file/class; **không tự động biến lời gọi thành integration test**. Điều quan trọng là component graph thực sự được kích hoạt bởi test.

## 5. Kiến trúc mã test: lớp điều phối, fixture và oracle

Để tránh gọi tắt trong khi vẫn giữ code dễ đọc, tổ chức bài test thành ba phần:

```mermaid
flowchart TD
    Setup["Fixture / Arrange<br/>Tạo learner, course, auth context"] --> Action["Actor / Act<br/>Gửi request hoặc event qua ranh giới đang test"]
    Action --> Observe["Oracle / Assert<br/>Response + trạng thái bền vững + side effect"]
    DB[("Testcontainers PostgreSQL")] --> Setup
    Action --> SUT["Các thành phần cần tích hợp thật"]
    SUT --> DB
    SUT --> Broker[("Broker / HTTP stub nếu trong scope")]
    Observe --> DB
    Observe --> Broker
```

Fixture có thể dùng helper, builder hoặc câu SQL tường minh nhưng không nên ẩn thao tác nghiệp vụ cần kiểm tra. Ví dụ:

```java
// Arrange: được phép tạo dữ liệu phụ trợ trực tiếp.
UUID learnerId = fixture.createLearner();
UUID courseId = fixture.createOpenCourse();

// Act: phải sử dụng entry point mà test tuyên bố xác minh.
MvcResult response = enrollmentApi.create(learnerId, courseId);

// Assert: dùng quan sát độc lập sau thao tác.
assertThat(response.getResponse().getStatus()).isEqualTo(201);
assertThat(enrollmentQueries.find(learnerId, courseId)).isPresent();
```

Trong ví dụ, `enrollmentApi.create(...)` phải là một helper **gửi request qua MockMvc/HTTP client**, không được hiện thực bằng cách gọi service trực tiếp. Các helper đặt tên ngắn đẹp nhưng lén chuyển entry point là nguyên nhân phổ biến khiến code review bỏ sót ranh giới bị bỏ qua.

### Tách trách nhiệm rõ ràng cho test helper

| Helper | Việc nên làm | Điều không nên làm |
| --- | --- | --- |
| `EnrollmentFixture` | Tạo learner/course, dữ liệu tiền điều kiện, UUID riêng | Tự tạo enrollment thành công thay cho request đang kiểm tra |
| `EnrollmentApiClient` | Gửi JSON qua `MockMvc` hoặc HTTP client thật | Gọi `EnrollmentService.enroll` bên trong |
| `EnrollmentQueries` | Đọc bảng enrollment/outbox, trả dữ liệu quan sát được | Tự “sửa” kết quả DB trước khi assertion |
| `EventProbe` | Thu event từ broker, lọc theo correlation ID | Tự gọi consumer handler rồi gán là đã nhận Kafka |
| `PartnerStub` | Mô phỏng server đối tác, kiểm tra request thật | Trả kết quả giả bằng cách mock outbound adapter đang test |

Không cần dựng nhiều tầng helper nếu bài test nhỏ. Helper chỉ đáng dùng nếu giữ nguyên nghĩa của entry point, giúp fixture độc lập và khiến nguồn assertion rõ ràng hơn.

## 6. Ví dụ đầy đủ: đi qua API rồi xác minh PostgreSQL và outbox

Giả sử ứng dụng Spring Boot đã có các thành phần:

- `POST /api/enrollments` với body JSON `learnerId`, `courseId`; thành công trả `201` và JSON có `status: ACTIVE`.
- Service tạo enrollment và outbox event `EnrollmentCreated` trong cùng transaction.
- PostgreSQL có bảng `learners(id, email)`, `courses(id, code, status)`, `enrollments(id, learner_id, course_id, status)` và `outbox_events(aggregate_id, event_type, ...)`. Migration tạo bảng và unique constraint trên `(learner_id, course_id)`.
- Trong bài test này, publisher outbox không xóa record trước khi assertion; việc phát Kafka sẽ được kiểm tra ở test khác.

Đây là **hợp đồng minh họa**: các lớp ứng dụng, schema và cấu hình auth phải tồn tại/được điều chỉnh theo dự án. Đoạn test sau cung cấp skeleton có ý nghĩa về đường thực thi.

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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class EnrollmentApiDatabaseIT {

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

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void givenOpenCourseAndLearner() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        // Arrange: tạo điều kiện nền bằng SQL trên database test.
        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");
    }

    @Test
    void postEnrollmentCommitsStateAndOutbox() throws Exception {
        // Act: đi qua HTTP adapter của Spring MVC.
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        // Assert: kiểm tra dữ liệu đã lưu bằng JDBC, không hỏi mock.
        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId);

        String storedStatus = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId);

        Integer outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId);

        assertThat(storedStatus).isEqualTo("ACTIVE");
        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void duplicateRequestDoesNotCreateNewEnrollmentOrEvent()
            throws Exception {
        // Act: cả hai lần đều đi qua cùng endpoint.
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isConflict());

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                  SELECT id FROM enrollments
                  WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId);

        assertThat(enrollmentCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

Để dùng ví dụ, dự án cần JUnit Jupiter, Spring Boot Test, Spring MVC Test, JDBC, PostgreSQL driver và Testcontainers (bao gồm `junit-jupiter`, `postgresql`). Nếu ứng dụng sử dụng Spring Security, request phải có **principal/authorization phù hợp** với luật thật; có thể thêm cấu hình Spring Security Test dành cho test thay vì tắt security rồi tuyên bố đường security đã được kiểm chứng.

### Vì sao test này đi qua đúng ranh giới?

1. **Kích thích tại API:** `mvc.perform(post(...))` chạy routing, binding, controller, filter thích hợp và lời gọi service.
2. **Service và repository chạy thật:** không thay chúng bằng Mockito; transaction và mapping được thực thi theo cấu hình Spring.
3. **PostgreSQL thật:** Testcontainers cung cấp engine phù hợp để kiểm tra kiểu dữ liệu, SQL và constraint (nếu migration thật chạy).
4. **Oracle độc lập:** `JdbcTemplate` đọc dữ liệu sau request. HTTP `201` chỉ là một nửa bằng chứng; enrollment và outbox được lưu là nửa còn lại.
5. **Tình huống lỗi:** request trùng đi qua cùng đường API; assert không có enrollment và event mới.

Tuy nhiên, ví dụ **chưa** chứng minh HTTP socket thật, Kafka đã nhận event hay consumer đã cấp quyền. Đó là các ranh giới khác, cần bài test riêng hoặc một số ít bài end-to-end.

### Một giới hạn quan trọng của assertion outbox

Đếm event theo `aggregate_id` của enrollment giúp phát hiện event trùng gắn với bản ghi đó; nhưng không phát hiện event mồ côi bị ghi sai `aggregate_id`. Nếu hợp đồng yêu cầu “không có bất kỳ event nào cho request bị từ chối”, nên bổ sung `correlationId` hoặc `commandId` từ request vào outbox và kiểm tra trực tiếp các event theo ID đó. Oracle phải đủ độc lập để phát hiện đúng loại bug đang quan tâm.

## 7. Kiểm thử tầng web: khi nào mock service là phù hợp?

Nếu mục tiêu là chỉ kiểm tra JSON binding, Bean Validation và exception mapping, `@WebMvcTest` với service được thay thế là lựa chọn hợp lý:

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    // Spring Framework 6.2+; phiên bản cũ có thể dùng @MockBean.
    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void malformedCourseIdIsRejectedBeforeCallingService() throws Exception {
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

Ví dụ giả định controller nhận UUID và cấu hình JSON mặc định từ chối chuỗi không hợp lệ. Những import JUnit/Spring/Mockito được lược bớt cho dễ đọc, và request cần vượt qua lớp authentication nếu security đang bật. Test này **cố ý không** chứng minh database hoặc transaction; việc mock service là quyết định rõ ràng theo mục tiêu.

Ngược lại, nếu muốn chắc chắn một request hợp lệ tạo dữ liệu thật, phải chạy thêm `@SpringBootTest` với repository/database thật như mục 6.

### Một API test có thể bỏ qua phần nào mà vẫn đúng tên?

`MockMvc` có thể chứng minh integration qua Spring MVC và service/database, nhưng không mở HTTP port. Test client qua `RANDOM_PORT` có thể kiểm tra embedded server và đường HTTP thực hơn, với chi phí cao hơn. Tên test nên chỉ rõ độ phủ:

- `EnrollmentApiDatabaseIT`: API adapter trong tiến trình + database thật.
- `EnrollmentHttpServerIT`: HTTP client → embedded server thật → service/database.
- `EnrollmentEndToEndIT`: nhiều service/broker/hệ thống phụ thuộc theo môi trường test đã xác định.

Không cần dùng test nặng nhất cho mọi assertion; cần trung thực về ranh giới đã kiểm tra.

## 8. Messaging: gửi vào broker, không gọi thẳng handler

Giả sử `AccessGrantConsumer` lắng nghe topic `enrollments.created` và khi nhận event sẽ cấp quyền học tập. Nếu test chỉ chạy:

```java
accessGrantConsumer.handle(enrollmentCreated);
assertThat(accessRepository.count()).isEqualTo(1);
```

thì những lỗi sau có thể bị bỏ sót: sai tên topic, cấu hình group, serializer/deserializer, consumer listener không đăng ký, header thiếu, key sai, ack/retry/DLQ không đúng. Lời gọi trực tiếp vẫn hữu ích để kiểm tra logic handler, nhưng chưa phải **Kafka integration test**.

### Bài test đúng điểm vào Kafka

Một test message ingress có cấu trúc:

```text
Given
  - Kafka Testcontainer chạy broker thật.
  - Consumer listener và cấu hình serialization đang hoạt động.
  - Dữ liệu learner/course trong PostgreSQL test.
  - Mỗi test dùng eventId/correlationId và consumer group riêng.

When
  - Producer thử nghiệm gửi message JSON/Avro đúng schema vào topic
    enrollments.created với key bằng enrollmentId.

Then
  - Listener nhận và deserialize event.
  - Consumer xử lý nghiệp vụ và ghi kết quả vào database test.
  - Bài test đợi điều kiện xử lý thành công với timeout có giới hạn.
  - Gửi lại cùng eventId không tạo hiệu ứng nghiệp vụ thứ hai.
```

Có thể sử dụng Kafka Testcontainers cùng producer/consumer thật và Awaitility:

```java
// Pseudocode có chủ đích: topic, serializer và DB fixture tùy ứng dụng.
producer.send(new ProducerRecord<>(
    "enrollments.created", enrollmentId.toString(), eventJson));

await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
    assertThat(accessQueries.countGranted(enrollmentId)).isEqualTo(1)
);
```

Đây là code mô tả **điểm kích thích** và **oracle**; để chạy cần producer serializer tương ứng, listener của ứng dụng, cấu hình topic và fixture. Không sử dụng `Thread.sleep` như bằng chứng message đã xử lý. Khi cần xác minh **không** có side effect cho message sai, đợi một tín hiệu xử lý kết thúc đáng tin (ví dụ chuyển DLQ hoặc trạng thái xử lý) rồi mới assert số bản ghi.

### Producer, broker và consumer là ba ranh giới khác nhau

Test publisher có thể bắt đầu từ outbox đã commit, kích hoạt publisher và dùng consumer thử nghiệm đọc record từ broker. Test consumer có thể phát message trực tiếp vào broker để cô lập ingress. Bài test xuyên suốt từ API → outbox → publisher → broker → consumer chứng minh cả chuỗi nhưng đòi hỏi môi trường lớn hơn. Mỗi loại nên được đặt tên phù hợp để tránh kết luận quá mức.

## 9. Outbound HTTP: giữ client thật, chỉ stub hệ thống đối tác

Nếu muốn kiểm tra `PartnerAccessClient` gửi đúng URL, headers, JSON và diễn giải lỗi HTTP, đừng mock chính `PartnerAccessClient`. Thay vào đó, sử dụng HTTP client thật trỏ đến một server stub (WireMock hoặc MockWebServer):

```text
Application service → PartnerAccessClient thật
                    → HTTP socket
                    → WireMock server (đóng vai đối tác)
                    → trả 200 / 429 / 503 / malformed JSON / timeout
```

Bài test nên assert cả request mà server stub nhận và trạng thái/kết quả adapter trả về. Các tình huống quan trọng:

| Đầu vào của server stub | Lỗi có thể phát hiện khi client thật chạy | Assertion |
| --- | --- | --- |
| `200` + JSON hợp lệ | Sai URL, headers, serialization hoặc mapping response | Request và result khớp contract |
| `200` + JSON thiếu trường bắt buộc | Adapter coi response không hợp lệ là thành công | Không đánh dấu cấp quyền thành công giả |
| `429` / `503` | Thiếu giới hạn retry, mất backoff | Số lần thử và kết quả phù hợp policy |
| Connection reset/timeout | Thiếu connect/read timeout | Kết thúc trong giới hạn và phân loại lỗi |
| `401` / `403` từ đối tác | Ánh xạ mọi lỗi thành một mã chung sai | Lỗi được phân loại theo hợp đồng outbound |

Server stub chứng minh **client adapter** xử lý tương tác HTTP thật với các phản hồi đã định; nó không chứng minh đối tác thực sự tuân thủ contract trong production. Vì vậy vẫn cần contract test hoặc smoke test có kiểm soát khi kết nối dịch vụ ngoài.

## 10. Transaction: test helper có thể âm thầm thay đổi hành vi đang kiểm tra

Một nguồn “xanh giả” thường gặp là thêm `@Transactional` lên toàn bộ test class với mục đích tự rollback fixture. Khi dùng `MockMvc` chạy đồng bộ cùng thread, transaction của test có thể bao lấy các repository call của ứng dụng; test nhìn thấy dữ liệu trong transaction mà production chưa thực sự commit.

```java
// Cẩn trọng: transaction ở cấp test có thể che khuất commit thật.
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentApiIT {
    // ...
}
```

Trong test dùng HTTP server thật, request thường chạy ở thread khác nên transaction của test lại **không** tự động rollback những gì server đã commit. Hai trường hợp có semantics khác nhau. Để chứng minh commit và rollback của application service:

1. Không đặt transaction ở cấp test nếu điều đó làm che ranh giới cần kiểm chứng.
2. Tạo fixture bằng JDBC/repository riêng trước request; hiểu rõ lúc nào dữ liệu được commit.
3. Gọi điểm vào thật (API/service theo mục tiêu).
4. Đọc trạng thái sau request trên kết nối phù hợp, xác minh cả enrollment và outbox.
5. Với nhánh lỗi, gây thất bại có kiểm soát **bên trong transaction nghiệp vụ**, kiểm tra không còn phần dữ liệu được ghi dở sau rollback.

### Cẩn trọng với ngoại lệ ở điểm ghi outbox

Nếu service tạo enrollment rồi thất bại ở outbox, không được commit enrollment một mình nếu nghiệp vụ yêu cầu atomicity. Một test chỉ gọi repository và assert nó lưu được dữ liệu không chứng minh transaction của service bao trùm cả hai thao tác. Cần kích hoạt **service hoặc API** và gây lỗi sau lệnh ghi enrollment, trước commit, rồi kiểm tra database sau transaction.

Khi giả lập sự cố ở repository/outbox để kiểm tra rollback, hãy nêu rõ điểm nào được fake hoặc fault-inject. Test có thể chứng minh transaction service rollback đúng, nhưng không mặc nhiên chứng minh mọi SQL/outbox adapter đã hoạt động nếu những adapter đó bị mock.

## 11. Fixture và dữ liệu độc lập: không lấy đường tắt để “chạy xanh”

Fixture nên tạo đúng điều kiện trước test, **không sửa kết quả cuối cho phù hợp assertion**. Những cách làm sau khiến test không còn kiểm chứng đường đi thật:

- Trước request đã `INSERT` enrollment, rồi test nhìn thấy bản ghi và cho rằng endpoint tạo thành công.
- Mock service trả kết quả `ACTIVE` mà không chạy transaction, sau đó tuyên bố tích hợp database đã đúng.
- Sử dụng cùng `learnerId/courseId` cho mọi test và phụ thuộc kết quả test chạy trước.
- Lấy bản ghi bất kỳ bằng `findFirst()`, không lọc theo ID của request, nên có thể đọc nhầm dữ liệu cũ.
- Chờ Kafka bằng `Thread.sleep(1000)` rồi assert bừa vào bảng chung, khiến test thay đổi theo tải CI.
- Dọn sạch cả database dùng chung giữa test song song, làm những test khác thất bại.

**Các nguyên tắc cô lập:**

| Khía cạnh | Thiết kế đáng tin |
| --- | --- |
| ID và fixture | UUID hoặc namespace riêng cho từng test; tạo đủ FK và trạng thái tiền điều kiện |
| PostgreSQL | Testcontainers với engine/version phù hợp; chạy migration thực; cleanup theo ID hoặc dùng schema/database riêng |
| Transaction | Không dùng rollback ở test để thay thế phép kiểm tra commit của service |
| Kafka | Correlation/event ID và consumer group riêng; dùng topic hoặc namespace phù hợp khi test chạy song song |
| HTTP stub | Reset mappings và recorded requests giữa test; không để phản hồi test này ảnh hưởng test kia |
| Async | Awaitility/condition-based wait có timeout; quan sát event hoặc trạng thái đã xử lý |
| Spring context | Bảo đảm vòng đời Testcontainers tương thích context cache; tránh context còn sống nhưng container đã dừng |
| CI | Runner có Docker, tài nguyên và timeout hữu hạn; thu log container/DB/broker khi thất bại |

Fixture riêng giúp tăng tính lặp lại; nhưng nếu một assertion chỉ đọc một hàng bất kỳ mà không gắn với request, isolation cũng không cứu được độ tin cậy của oracle.

## 12. Review mã test: kiểm tra đường đi thay vì chỉ nhìn assertion

Khi review một integration test, làm theo trình tự:

1. **Đọc tên và tuyên bố phạm vi.** Ví dụ `createEnrollmentApiCommitsOutbox` hứa chứng minh cả API và database.
2. **Tìm lệnh Act thực sự.** Nó gọi `mvc.perform(...)`, `service.enroll(...)` hay `jdbc.update(...)`? Đường thực thi có khớp tên không?
3. **Tìm mock/stub.** Có mock ngay thành phần cần tích hợp thật không? Mock có thay đúng phụ thuộc nằm ngoài scope không?
4. **Tìm oracle độc lập.** Assert có kiểm tra response, trạng thái đã commit và tác động phụ liên quan không? Hay chỉ `verify(mock)`?
5. **Đánh giá transaction và thời điểm quan sát.** Dữ liệu được đọc sau commit hay bên trong transaction test? Async đã có điều kiện hoàn tất?
6. **Kiểm tra dữ liệu và độ tái hiện.** Fixture có riêng biệt; cleanup có an toàn; bài test có chạy độc lập trên CI?
7. **Ghi rõ những gì chưa được chứng minh.** `MockMvc` không kiểm tra network socket; outbox record chưa chứng minh Kafka publish; test consumer handler không kiểm tra broker.

### Bảng nhận diện nhanh

| Nhìn thấy trong test | Cần hỏi ngay | Cách cải thiện nếu không khớp mục tiêu |
| --- | --- | --- |
| `service.enroll(...)` trong test tên “API” | HTTP adapter có chạy không? | Dùng `MockMvc` hoặc HTTP client |
| `controller.create(dto)` gọi trực tiếp | JSON binding, filter và advice có chạy không? | Dùng Spring MVC test |
| `repository.save(...)` trong phần Act | Có bỏ qua business rule không? | Gọi service/API nếu claim về nghiệp vụ |
| `verify(repository).save(...)` | Có DB và commit thật không? | Testcontainers + truy vấn trạng thái |
| `verify(publisher).send(...)` | Broker có nhận message không? | Publisher + Kafka container + consumer probe |
| `consumer.handle(event)` | Listener/deserializer có hoạt động không? | Gửi event qua Kafka |
| `when(httpClient.call(...))` | Đã kiểm tra HTTP adapter chưa? | HTTP client thật + WireMock |
| `@Transactional` trên API integration test | Commit thật có bị che không? | Tách fixture, kiểm tra sau request |
| `Thread.sleep(...)` | Có thể chứng minh async hoàn tất không? | Chờ điều kiện có timeout |

## 13. Bài thực hành: tìm ranh giới bị bỏ qua

Xét ba bài test dưới đây:

```java
// Test A
@Test
void createsEnrollment() {
    EnrollmentResult result = service.enroll(learnerId, courseId);
    assertThat(result.status()).isEqualTo(ACTIVE);
}

// Test B
@Test
void publishesEvent() {
    service.enroll(learnerId, courseId);
    verify(publisher).publish(any());
}

// Test C
@Test
void handlesMessage() {
    consumer.handle(event);
    assertThat(grantRepository.count()).isEqualTo(1);
}
```

**Yêu cầu:** Với mỗi bài, xác định nó chứng minh điều gì, điều gì chưa được chứng minh, và cách sửa nếu mục tiêu lần lượt là API-to-database, outbox-to-Kafka và Kafka-to-consumer.

**Gợi ý đáp án:**

| Test | Có thể chứng minh (tùy dependency thật hay mock) | Không chứng minh | Phép thử bổ sung phù hợp |
| --- | --- | --- | --- |
| A | Lời gọi service cho kết quả theo fixture | HTTP adapter, auth, JSON, response/status | Gửi `POST` qua `MockMvc`; đọc enrollment/outbox từ PostgreSQL |
| B | Service gọi publisher theo lời gọi mock | Serialize, topic, broker, delivery/ack | Ghi outbox; chạy publisher thật với Kafka Testcontainers; nhận event bằng consumer probe |
| C | Logic handler với đối tượng event đã giải mã | Topic, listener, deserializer, offset/retry | Produce record vào Kafka; chờ consumer xử lý, kiểm tra trạng thái và idempotency |

### Tự đánh giá

1. Nếu test dùng `@SpringBootTest` nhưng mọi repository đều là mock, nó đã kiểm chứng persistence thật chưa? Vì sao?
2. Khi nào gọi repository trực tiếp là đúng? Khi nào nó bỏ qua ranh giới cần kiểm tra?
3. Một bài test dùng `MockMvc` có chứng minh được server đang lắng nghe TCP port không?
4. Vì sao test có thể tạo fixture bằng SQL nhưng không nên dùng SQL để thay cho chính hành động nghiệp vụ cần test?
5. Làm thế nào xác minh event đã được publish tới Kafka thay vì chỉ xác minh một phương thức `publish` được gọi?
6. Khi test API có `@Transactional`, đâu là nguy cơ khiến assertion về dữ liệu sau commit sai lệch?
7. Trong bài test consumer, cần kích hoạt ranh giới nào để bắt lỗi schema/serializer và cấu hình listener?

## 14. Kết luận

Một integration test chỉ đáng tin khi **hành động trong test đi qua chính ranh giới mà test tuyên bố kiểm tra**. Gọi tắt service, repository, handler hoặc HTTP client không tự nó sai; lỗi nằm ở việc bỏ qua một đoạn tương tác nhưng vẫn khẳng định đoạn đó hoạt động. Hãy xác định entry point, những adapter và hạ tầng phải chạy thật, vị trí mock/stub có chủ đích, rồi chọn oracle độc lập ở response, PostgreSQL, outbox, Kafka hoặc HTTP server stub. Với JUnit, Spring TestContext, Testcontainers, fixture độc lập và transaction được kiểm soát, bộ test sẽ phát hiện được lỗi tích hợp thực tế và giữ ổn định trong CI.
