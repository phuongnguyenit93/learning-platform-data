# Quan hệ giữa hành vi nghiệp vụ, adapter và hạ tầng

## 1. Vì sao cần phân biệt ba lớp này khi kiểm thử tích hợp?

Trong một hệ thống thực tế, người dùng không gọi trực tiếp một hàm nghiệp vụ rồi nhận ngay kết quả. Một yêu cầu thường đi qua HTTP, cơ chế xác thực, chuyển đổi dữ liệu, service, transaction, database và đôi khi cả message broker hoặc API của đối tác. Một hàm xử lý đúng khi chạy đơn lẻ vẫn có thể tạo ra kết quả sai nếu các thành phần này phối hợp không đúng.

**Kiểm thử tích hợp (integration testing)** xác minh các ranh giới tương tác thật giữa các thành phần được chọn. Muốn thiết kế bài test có ý nghĩa, trước hết phải tách được:

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Hành vi nghiệp vụ** (business behavior) | Hệ thống phải làm gì, theo quy tắc nào, và kết quả nào quan sát được? | Một học viên chỉ được ghi danh một lần vào cùng khóa học. |
| **Adapter** | Yêu cầu đi vào/đi ra hệ thống qua giao thức, định dạng hoặc API nào? | REST controller nhận JSON; repository adapter ghi dữ liệu; message publisher phát sự kiện. |
| **Hạ tầng** (infrastructure) | Nền tảng kỹ thuật nào thực thi và lưu giữ việc tương tác? | PostgreSQL, Kafka, HTTP client, kết nối mạng, transaction manager. |

Ba khái niệm có quan hệ chặt chẽ, nhưng không đồng nhất. Quy tắc “không ghi danh trùng” là một hành vi nghiệp vụ; việc trả HTTP `409 Conflict` là cách HTTP adapter biểu diễn lỗi đó; unique constraint trong PostgreSQL là một cơ chế bảo vệ tính nhất quán ở tầng lưu trữ. **Test tốt phải xác minh hành vi xuyên qua ranh giới phù hợp**, đồng thời chỉ rõ phần nào đã được kiểm chứng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi của một use case từ điểm vào đến kết quả nghiệp vụ, adapter và hạ tầng.
2. Phân biệt kiểm thử quy tắc nghiệp vụ thuần túy với kiểm thử tương tác tại ranh giới.
3. Xác định những thành phần cần chạy thật và những phụ thuộc có thể được thay thế trong từng loại integration test.
4. Viết một bài kiểm thử Spring Boot với JUnit, Spring TestContext và Testcontainers, kiểm tra cả phản hồi API lẫn trạng thái dữ liệu.
5. Nhận biết các lỗi phát sinh từ transaction, message, fixture và cô lập dữ liệu trong CI.

## 2. Dùng một hành vi nghiệp vụ để đọc kiến trúc

Xét chức năng **ghi danh học viên vào khóa học** với hợp đồng ví dụ:

- Đầu vào: `POST /api/enrollments` có `learnerId` và `courseId`.
- Tiền điều kiện: học viên và khóa học tồn tại, khóa học nhận ghi danh.
- Quy tắc: một cặp `(learnerId, courseId)` không được ghi danh hai lần.
- Kết quả thành công: tạo enrollment ở trạng thái `ACTIVE`, trả `201 Created`, ghi một sự kiện `EnrollmentCreated` vào outbox để công bố sau.
- Kết quả thất bại do ghi danh trùng: không tạo bản ghi/sự kiện mới, trả `409 Conflict`.

Các mã HTTP và tên bảng ở đây là **hợp đồng minh họa** cho bài học, không phải quy định bắt buộc của mọi hệ thống. Khi áp dụng vào dự án, dùng hợp đồng API, schema và tên sự kiện thực tế.

Điểm quan trọng: “trả 201” tự nó chưa chứng minh ghi danh thành công. Một controller có thể trả `201` nhưng transaction bị rollback, bản ghi sai khóa ngoại, hoặc sự kiện chưa được lưu. Ngược lại, test chỉ kiểm tra hàng trong database có thể bỏ sót việc HTTP adapter trả sai status hoặc không validate request.

## 3. Mối quan hệ giữa use case, port, adapter và hạ tầng

Theo cách tổ chức *ports and adapters* (hexagonal architecture), phần lõi chịu trách nhiệm về chính sách nghiệp vụ; các adapter chuyển dữ liệu và lời gọi qua những biên kỹ thuật. Việc phân lớp logic này hữu ích ngay cả khi dự án không áp dụng hexagonal architecture một cách nghiêm ngặt.

```mermaid
flowchart LR
    Client["Client / ứng dụng học viên"]
    Controller["Inbound adapter: REST controller"]
    UseCase["Application service: EnrollLearner"]
    Domain["Domain: quy tắc ghi danh"]
    RepoPort["Port: EnrollmentRepository"]
    EventPort["Port: EventOutbox"]
    RepoAdapter["Outbound adapter: JDBC / JPA"]
    OutboxAdapter["Outbound adapter: outbox writer"]
    DB[("PostgreSQL")]
    Publisher["Outbox publisher"]
    Broker[("Kafka / message broker")]

    Client -->|HTTP + JSON| Controller
    Controller -->|Command| UseCase
    UseCase --> Domain
    UseCase --> RepoPort
    UseCase --> EventPort
    RepoPort --> RepoAdapter
    EventPort --> OutboxAdapter
    RepoAdapter --> DB
    OutboxAdapter --> DB
    DB -->|outbox đã commit| Publisher
    Publisher --> Broker
```

**Hành vi nghiệp vụ** là tiêu chuẩn đánh giá đúng/sai xuyên qua sơ đồ. **Adapter** quyết định cách hệ thống nhận lệnh, ánh xạ lỗi, chuyển đổi kiểu dữ liệu, truy xuất và phát thông điệp. **Hạ tầng** cung cấp các bảo đảm cụ thể như ràng buộc dữ liệu, commit/rollback, thứ tự ghi, tính sẵn sàng của broker và giao tiếp mạng.

Không nên gán toàn bộ trách nhiệm của một hành vi cho một adapter đơn lẻ. Ví dụ:

- Controller kiểm tra hình dạng JSON và chuyển lỗi nghiệp vụ sang HTTP status; nó không phải nơi duy nhất định nghĩa thế nào là ghi danh hợp lệ.
- Application service điều phối kiểm tra điều kiện và transaction; domain thể hiện các bất biến nghiệp vụ.
- Repository adapter chuyển thao tác lưu thành SQL/JPA; database đảm bảo constraint trong những tình huống cạnh tranh mà kiểm tra ở service không đủ.
- Outbox adapter ghi ý định phát sự kiện trong **cùng transaction** với enrollment; publisher gửi sự kiện ra broker sau commit.

Một *port* là hợp đồng giao tiếp mà phần nghiệp vụ dựa vào; một *adapter* là hiện thực kỹ thuật của hợp đồng ấy. Nếu thay PostgreSQL bằng công nghệ lưu trữ khác, ý nghĩa của “ghi danh một lần” vẫn giữ nguyên dù adapter thay đổi.

### Một hành vi có thể có nhiều adapter đầu vào

Ngoài REST API, một job quản trị hoặc consumer nhận message có thể gọi cùng use case ghi danh. Những con đường này nên áp dụng thống nhất bất biến nghiệp vụ. Vì vậy, bài test domain/application xác minh **quy tắc chung**, còn các bài test adapter xác minh **cách mỗi đường vào/ra thực thi quy tắc**.

Ví dụ, thiếu `courseId` có thể bị REST adapter chặn bởi validation và trả `400`; dữ liệu hợp lệ về hình dạng nhưng khóa học không tồn tại phải được use case xử lý theo quy tắc nghiệp vụ. Hai loại lỗi này cần test ở những ranh giới khác nhau.

## 4. Đọc một luồng nghiệp vụ qua các ranh giới

### Luồng thành công

```mermaid
sequenceDiagram
    participant U as API client
    participant H as HTTP adapter
    participant S as Enrollment service
    participant P as PostgreSQL
    participant W as Outbox publisher
    participant K as Message broker

    U->>H: POST /api/enrollments
    H->>S: enroll(learnerId, courseId)
    S->>P: BEGIN + kiểm tra dữ liệu
    S->>P: INSERT enrollment
    S->>P: INSERT outbox event
    S->>P: COMMIT
    S-->>H: Enrollment(ACTIVE)
    H-->>U: 201 Created
    Note over P,W: Publisher xử lý sau commit
    W->>P: Đọc sự kiện chưa phát
    W->>K: Publish EnrollmentCreated
    K-->>W: Acknowledge
```

Luồng trên có **hai thời điểm quan sát khác nhau**:

1. Khi HTTP trả `201`, test đồng bộ có thể đòi hỏi enrollment và outbox đã commit trong PostgreSQL.
2. Sau đó, test tích hợp với messaging có thể đợi broker nhận đúng sự kiện và xác minh quá trình xử lý lại nếu cần.

Không nên viết assertion “Kafka đã nhận ngay khi HTTP vừa trả” nếu hệ thống sử dụng publisher bất đồng bộ. Test đó sẽ phụ thuộc tốc độ thực thi và dễ thất thường (*flaky*).

### Luồng ghi danh trùng

Hai request cùng cặp khóa học/học viên có thể tới gần như đồng thời. Kiểm tra `existsByLearnerIdAndCourseId` trong application service có ích để phản hồi dễ hiểu, nhưng riêng nó không loại bỏ race condition: cả hai request đều có thể thấy “chưa tồn tại”. Unique constraint ở database là lớp phòng vệ cần thiết, ví dụ:

```sql
ALTER TABLE enrollments
  ADD CONSTRAINT uq_enrollment_learner_course
  UNIQUE (learner_id, course_id);
```

Adapter/service cần ánh xạ lỗi unique constraint thành kết quả nghiệp vụ phù hợp. Một integration test có thể xác minh ghi danh lặp tuần tự; một test cạnh tranh riêng có thể kiểm tra hai lệnh đồng thời chỉ tạo **một** bản ghi. Test cạnh tranh phải dùng cơ chế đồng bộ có kiểm soát và kiểm tra trạng thái cuối cùng, không dựa vào `Thread.sleep`.

## 5. Chọn đúng phạm vi cho mỗi integration test

“Integration test” không đồng nghĩa luôn khởi động toàn bộ hệ thống. Phạm vi test được xác định bởi **ranh giới tương tác cần chứng minh**.

| Cấp kiểm thử | Thành phần chạy thật | Ví dụ câu hỏi cần trả lời |
| --- | --- | --- |
| Unit test nghiệp vụ | Domain/service thuần, cộng tác viên được thay thế có kiểm soát | Ghi danh trùng bị từ chối theo quy tắc nào? |
| Web adapter test | Controller, validation, JSON mapping; use case thường là mock | Request sai trả `400` hay `500`? DTO có chuyển đúng không? |
| Persistence integration test | Repository adapter, migration, PostgreSQL thật trong container | Mapping entity, SQL, unique constraint và transaction có đúng không? |
| API-to-database integration test | Spring context, HTTP adapter (MockMvc), service, repository, PostgreSQL | Gọi API có thực sự commit đúng dữ liệu và outbox không? |
| Messaging integration test | Publisher/consumer, serializer, broker test, các adapter liên quan | Sự kiện serialize đúng, publish/consume được, xử lý trùng an toàn không? |
| External HTTP adapter test | HTTP client thật cùng HTTP stub/server kiểm soát được | Timeout, mã lỗi và JSON đối tác được diễn giải đúng không? |
| End-to-end test | Nhiều service triển khai cùng môi trường | Một kịch bản người dùng đi qua các service có hoạt động không? |

`@WebMvcTest` đặc biệt phù hợp cho phép thử ranh giới MVC, nhưng nếu mock service thì không chứng minh thao tác database. `@DataJpaTest` thích hợp cho persistence, nhưng không chứng minh HTTP contract. `@SpringBootTest` với database Testcontainers kiểm tra được nhiều điểm nối hơn, đổi lại chạy nặng hơn và cần fixture rõ ràng.

Một cách thiết kế hiệu quả là viết câu khẳng định trước: “Khi API nhận hai lệnh ghi danh trùng, hệ thống phải trả `409` cho lệnh thứ hai và vẫn chỉ có một enrollment và một outbox event”. Sau đó mới chọn phạm vi test đủ để chứng minh câu đó.

## 6. Thực hành: JUnit + Spring TestContext + Testcontainers

Ví dụ sau dùng **JUnit 5**, `@SpringBootTest`, `@AutoConfigureMockMvc` và **PostgreSQL Testcontainers**. Giả định dự án có API `POST /api/enrollments`, schema gồm `learners`, `courses`, `enrollments`, `outbox_events`, và migration đã được Spring Boot áp dụng khi tạo context. Nếu dự án sử dụng tên trường/bảng khác, đổi các câu SQL và assertion theo hợp đồng thực tế.

Những dependency test thường cần có: `spring-boot-starter-test`, `spring-boot-testcontainers` (nếu dùng tích hợp của Spring Boot), `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql` và PostgreSQL JDBC driver. Ví dụ dưới dùng `@DynamicPropertySource` nên không bắt buộc phải dùng `@ServiceConnection`.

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
class EnrollmentFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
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
        // Mỗi test có dữ liệu riêng, không phụ thuộc thứ tự thực thi.
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses (id, code) VALUES (?, ?)",
            courseId, "course-" + courseId
        );
    }

    @Test
    void apiCreatesEnrollmentAndOutboxEvent() throws Exception {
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
            UUID.class, learnerId, courseId
        );
        assertThat(enrollmentId).isNotNull();

        String persistedStatus = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId
        );
        assertThat(persistedStatus).isEqualTo("ACTIVE");

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId
        );
        assertThat(eventCount).isEqualTo(1);
    }

    @Test
    void duplicateEnrollmentReturnsConflictWithoutNewData() throws Exception {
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
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
            )
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(eventCount).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### Điều gì thực sự được kiểm tra?

- `MockMvc` đưa request qua chuỗi xử lý Spring MVC (routing, binding, validation, controller) mà không phải mở HTTP socket. Đây là kiểm thử adapter HTTP **trong tiến trình**, không phải kiểm thử mạng thật.
- `@SpringBootTest` dựng application context, inject các bean thật và áp dụng cấu hình Spring TestContext.
- `PostgreSQLContainer` cung cấp engine PostgreSQL thật; `@DynamicPropertySource` nối datasource của ứng dụng đến container.
- `JdbcTemplate` kiểm tra trạng thái đã lưu qua một kết nối đọc độc lập với lệnh HTTP; assertion buộc test quan sát kết quả hạ tầng, thay vì chỉ tin vào response.
- Fixture sử dụng UUID khác nhau cho từng test, tránh xung đột unique key và làm test ít phụ thuộc vào thứ tự chạy.

**Giới hạn của ví dụ:** đây là mẫu để điều chỉnh theo ứng dụng; nó giả định endpoint, response và schema nêu trên đã tồn tại. Chưa chứng minh rằng outbox event đã được chuyển đến Kafka, và chưa kiểm tra mọi thuộc tính của payload. Việc ghi đúng một dòng outbox chỉ chứng minh ý định phát sự kiện đã được lưu.

### Nên bổ sung các assertion nào?

Với một hệ thống đang vận hành, nên kiểm tra thêm `status = 'ACTIVE'`, khóa ngoại, timestamp theo yêu cầu hợp đồng, nội dung payload sự kiện (event ID, enrollment ID, version), và **không** có sự kiện bổ sung sau thao tác bị từ chối. Nếu bảo đảm không mất event là yêu cầu cốt lõi, cần có test mô phỏng exception sau thao tác ghi enrollment nhưng trước commit để xác minh rollback cả enrollment lẫn outbox.

Tránh đặt `@Transactional` lên toàn bộ class API integration test chỉ để tự động rollback fixture. Khi test và request xử lý đồng bộ trong cùng luồng, transaction của test có thể ảnh hưởng đến transaction ứng dụng và tạo kết quả “xanh giả”. Với request chạy ở luồng khác hoặc qua server thật, transaction của test cũng không nhất thiết rollback được dữ liệu ứng dụng. Dùng database/container dành riêng cho test, fixture định danh duy nhất, thao tác cleanup có kiểm soát hoặc cô lập theo schema.

## 7. Tích hợp database, messaging và phụ thuộc ngoài: mỗi ranh giới một bằng chứng

### 7.1. Database: kiểm tra những bảo đảm thực sự của engine

Các lỗi chỉ lộ ra khi chạy database thật gồm kiểu dữ liệu không tương thích, SQL đặc thù PostgreSQL, migration thiếu index/constraint, deadlock, thứ tự flush và thời điểm commit. Thay PostgreSQL bằng H2 có thể làm mất bằng chứng về những khác biệt đó. Với persistence test, chạy cùng loại database với production là lựa chọn đáng tin cậy hơn.

Ba kịch bản đáng ưu tiên:

1. **Commit thành công:** có enrollment đúng dữ liệu và một outbox record.
2. **Vi phạm unique constraint:** thao tác bị từ chối theo hợp đồng, không phát sinh dòng trùng.
3. **Rollback:** khi ghi outbox thất bại trong cùng transaction, enrollment không được commit một mình.

Để kiểm tra tính nhất quán trong trường hợp đồng thời, chạy hai request độc lập với một điểm bắt đầu được điều phối và xác minh số dòng sau cùng. Không cố định trước request nào sẽ thắng; điều quan trọng là bất biến dữ liệu vẫn được giữ.

### 7.2. Messaging: xác minh đường truyền và ngữ nghĩa xử lý

Trong mô hình outbox, kiểm thử message publisher là bài khác với kiểm thử API-to-database. Bài publisher có thể khởi động PostgreSQL cùng broker Kafka bằng Testcontainers, chạy publisher thật và dùng consumer dành cho test nhận message.

```mermaid
flowchart LR
    O[("Outbox đã commit")] --> P["Publisher adapter"]
    P --> K[("Kafka Testcontainer")]
    K --> C["Consumer thử nghiệm"]
    C --> A["Assertion: key, schema, payload, số lần xử lý"]
```

Một kịch bản điển hình:

- **Given:** outbox chứa `EnrollmentCreated` có `eventId` cố định.
- **When:** publisher quét outbox và gửi qua broker.
- **Then:** consumer nhận đúng topic/key/payload; trạng thái outbox chuyển theo chính sách sau acknowledgement.

Vì publisher chạy bất đồng bộ, sử dụng cơ chế chờ có giới hạn như Awaitility (đợi điều kiện trở thành đúng), với timeout cụ thể và thông báo lỗi hữu ích. Không sử dụng `Thread.sleep(2000)` làm tiêu chuẩn thành công.

**Chú ý tính nhất quán:** transaction database và publish lên Kafka thường không nằm trong một atomic transaction chung. Outbox giúp tránh mất ý định phát sự kiện, nhưng quá trình thử lại có thể tạo **giao hàng lặp**. Consumer nên có cơ chế idempotency theo event ID; test cần chứng minh hiệu quả xử lý đúng một lần về mặt nghiệp vụ khi cùng sự kiện được nhận hai lần, thay vì mặc định broker luôn gửi chính xác một lần.

### 7.3. Phụ thuộc HTTP bên ngoài: giữ adapter thật, mô phỏng phía đối tác

Ví dụ sau ghi danh, hệ thống gọi một API ngoài để cấp quyền học tài liệu. Có thể chạy HTTP client adapter thật, nhưng thay server đối tác bằng WireMock hoặc HTTP mock server để kiểm soát trả lời:

| Phản hồi đối tác | Bài test adapter cần quan sát |
| --- | --- |
| `200` với JSON hợp lệ | Chuyển đổi response đúng thành đối tượng nội bộ. |
| `404` hoặc `409` | Phân loại lỗi theo hợp đồng; không biến tất cả thành `500`. |
| `429` hoặc `503` | Retry/backoff theo chính sách, có giới hạn lần thử. |
| Timeout hoặc kết nối bị ngắt | Không treo vô hạn; áp dụng timeout và nhánh xử lý lỗi phù hợp. |
| JSON sai schema | Báo lỗi giải mã và ghi nhận tín hiệu chẩn đoán hữu ích. |

Stub HTTP giúp kiểm tra request URL, headers, authentication, body và xử lý lỗi qua mạng loopback mà không phụ thuộc tình trạng dịch vụ bên ngoài. Nó **không chứng minh** hệ thống đối tác thực tế tuân thủ contract; cần contract test hoặc một ít bài smoke test tại môi trường tích hợp để kiểm tra giả định đó.

## 8. Thiết kế test từ kết quả quan sát được

Trước khi viết code, lập bảng liên kết hành vi với các ranh giới và oracle (tiêu chí kết luận đúng):

| Kịch bản | Hành vi cần bảo đảm | Ranh giới chính | Assertion quan trọng |
| --- | --- | --- | --- |
| Ghi danh hợp lệ | Tạo đúng một ghi danh | REST → service → PostgreSQL | `201`, hàng `ACTIVE`, một outbox event |
| Ghi danh trùng | Không tạo bản sao | Domain/service → constraint DB → REST | `409`, vẫn một hàng, không có event mới |
| Khóa học không tồn tại | Không nhận ghi danh không hợp lệ | Service ↔ DB ↔ HTTP adapter | Mã lỗi theo contract, không có hàng mới |
| Ghi outbox lỗi | Không commit một nửa nghiệp vụ | Transaction manager ↔ PostgreSQL | Cả enrollment và outbox rollback |
| Broker tạm thời không sẵn sàng | Sự kiện không bị mất | Publisher ↔ broker ↔ outbox | Event vẫn có thể thử lại sau khi broker hồi phục |
| Consumer nhận lại event | Không áp dụng hiệu ứng hai lần | Consumer ↔ database | Chỉ có một hiệu ứng nghiệp vụ |
| API đối tác timeout | Hệ thống phản ứng theo chính sách | HTTP client ↔ server stub | Timeout, retry/fallback và trạng thái cuối chính xác |

Một assertion chỉ kiểm tra HTTP status cho thấy **adapter phản hồi thế nào**, nhưng chưa chứng minh dữ liệu và tác động nghiệp vụ đúng. Ngược lại, chỉ kiểm tra database không chứng minh client nhận được mã HTTP, payload hay schema đúng. Đặt assertion theo các kết quả mà hệ thống thực sự cam kết, không chỉ theo số lần một mock được gọi.

## 9. Fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI

Với integration test, tính ổn định đến từ ranh giới và dữ liệu được kiểm soát:

1. **Fixture tối thiểu, rõ mục đích.** Chỉ tạo learner, course và trạng thái cần cho kịch bản. Ưu tiên factory/builder hoặc câu SQL tường minh; tránh phụ thuộc dữ liệu ngầm đã có trong database.
2. **Dữ liệu riêng theo test.** Dùng ID ngẫu nhiên hoặc namespace duy nhất; mọi query xác minh nên lọc theo ID vừa tạo. Nếu cleanup, xóa theo quan hệ khóa ngoại và chỉ trên database dành riêng cho test.
3. **Transaction khớp sản phẩm.** Kiểm tra sau commit ở một kết nối riêng khi cần chứng minh dữ liệu bền vững; không để transaction của bộ test che mất hành vi commit/rollback thật.
4. **Phụ thuộc ngoài có giới hạn.** Container dùng image version cố định phù hợp production; timeout và retry phải đoán trước được. Stub các dịch vụ nằm ngoài ranh giới đang xét.
5. **Bất đồng bộ bằng điều kiện.** Dùng Awaitility, latch hoặc cơ chế quan sát sự kiện với timeout; không dựa vào delay cố định hay thứ tự thời gian may rủi.
6. **Song song có chủ đích.** Tránh dùng cùng một bộ dữ liệu và cùng consumer group nếu test chạy parallel; dùng topic, group ID, schema hoặc container tách biệt tùy mục tiêu.
7. **Dễ chẩn đoán khi thất bại.** Ghi rõ request ID, entity ID, exception gốc, log container và các bản ghi liên quan (không làm lộ secret). Đưa ra assertion thông báo trạng thái mong đợi và thực tế.

Với Spring TestContext, application context có thể được cache và tái sử dụng giữa các test class. Cần đảm bảo lifecycle của container và cấu hình datasource phù hợp với việc tái sử dụng đó; tránh cache context trỏ đến container đã dừng. Với môi trường CI, Docker phải khả dụng và đủ tài nguyên; bài test dùng Testcontainers không thể coi là đã được xác minh nếu pipeline không khởi động được container.

### Những dấu hiệu test đang kiểm tra sai tầng

- Mock `EnrollmentRepository` trong bài test được đặt tên “API-to-DB integration”: test không đi qua database thật.
- Assert `verify(eventPublisher).publish(...)` rồi kết luận Kafka nhận thành công: lệnh gọi mock không xác minh serialization, broker hay consumer.
- Thấy `201` rồi kết luận có commit: response một mình không chứng minh trạng thái lưu trữ.
- Dùng `Thread.sleep` để đợi event: độ trễ CI khiến test chập chờn.
- Cho nhiều test cùng sửa một bộ fixture mặc định: thứ tự hoặc parallelism làm thay đổi kết quả.
- Dùng `@Transactional` để rollback mọi API test mà không xét khác biệt giữa transaction của test và ứng dụng.

## 10. Quy trình áp dụng vào một chức năng khác

Khi chuyển từ use case ghi danh sang thanh toán, tạo đơn hàng hoặc cập nhật tiến độ học tập, có thể dùng cùng cách phân tích:

1. **Viết kết quả nghiệp vụ trước:** tiền điều kiện, bất biến, trạng thái cuối, lỗi có ý nghĩa với người dùng.
2. **Vẽ các điểm nối:** inbound adapter, application/domain, outbound adapter, database, broker và hệ thống ngoài.
3. **Chọn ranh giới cần bằng chứng:** những thành phần nào phải chạy thật để phát hiện lỗi mong muốn?
4. **Chuẩn bị fixture và oracle:** tạo dữ liệu đầu vào độc lập; xác minh cả response và tác động đã commit khi thích hợp.
5. **Thử nhánh lỗi và đồng thời:** rollback, duplicate, timeout, retry, idempotency, thay vì chỉ chạy happy path.
6. **Chạy cùng điều kiện CI:** container version, isolation, timeout và thông tin chẩn đoán có thể tái hiện.

Điểm cốt lõi của thiết kế integration test là giữ **hành vi nghiệp vụ làm tiêu chuẩn thành công**, xem **adapter là đường thực thi và ánh xạ**, và kiểm chứng **bảo đảm thực tế của hạ tầng** tại đúng ranh giới. Khi ba phần được nối bằng assertion quan sát được, bài test mới có khả năng bắt lỗi tích hợp mà unit test hoặc test chỉ mock các cộng tác viên khó phát hiện.
