# Nạp script khởi tạo, dữ liệu và cấu hình vào container

## 1. Vì sao phải chủ động chuẩn bị container cho integration test?

Testcontainers cho phép bài kiểm thử khởi động các phụ thuộc có thật, chẳng hạn PostgreSQL hoặc Kafka, trong container tạm thời. Tuy nhiên, **container chạy được chưa có nghĩa môi trường kiểm thử đã sẵn sàng về mặt nghiệp vụ**. Database rỗng chưa có bảng; bảng đã tồn tại nhưng chưa có học viên hoặc khóa học; broker Kafka hoạt động nhưng topic chưa được tạo; HTTP stub chạy nhưng chưa biết phải trả dữ liệu nào.

Một bài kiểm thử tích hợp đáng tin cần chuẩn bị ba nhóm đầu vào khác nhau:

1. **Cấu trúc và trạng thái khởi tạo**: schema, extension, migration, topic, cấu hình nền của dịch vụ.
2. **Dữ liệu thử nghiệm** (*fixture*): bản ghi học viên, khóa học, outbox event, message hoặc response giả lập.
3. **Cấu hình kết nối**: JDBC URL, credentials dành cho test, bootstrap servers, mapped port, timeout, feature flags và các giá trị liên quan.

Sai thứ tự khởi tạo khiến test có thể đỏ trước khi nghiệp vụ chạy, hoặc xanh giả vì sử dụng một schema khác với môi trường triển khai. Trong chương **Testcontainers** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta sẽ nạp script, dữ liệu và cấu hình đúng vòng đời container, kết nối Spring TestContext và JUnit, đồng thời kiểm soát fixture, transaction và dữ liệu chạy song song trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt script chạy ở **entrypoint của image**, script chạy bởi **Testcontainers**, migration của **ứng dụng**, và fixture được nạp bởi **Spring TestContext**.
- Sử dụng `withInitScript`, `withCopyFileToContainer`, `withEnv` và `@DynamicPropertySource` đúng trường hợp.
- Kết hợp PostgreSQL Testcontainers, Flyway/Liquibase, `@Sql`, `JdbcTemplate` và JUnit để thiết lập một bài integration test có dữ liệu thật.
- Chuẩn bị topic/test message cho Kafka và response mapping cho HTTP stub.
- Tránh lỗi thứ tự khởi tạo, script lặp, rò rỉ dữ liệu giữa test, transaction che mất commit và cấu hình trỏ sai container.

## 2. Đọc đúng vòng đời: khi nào có thể nạp loại dữ liệu nào?

Không phải mọi kỹ thuật nạp dữ liệu đều chạy ở cùng thời điểm.

```mermaid
flowchart TD
    A["1. Tạo định nghĩa container<br/>image, env, port, file"] --> B["2. Khởi động container"]
    B --> C["3. Entrypoint của image<br/>script khởi tạo lần đầu, nếu có"]
    C --> D["4. Dịch vụ sẵn sàng<br/>JDBC / broker / HTTP readiness"]
    D --> E["5. Script khởi tạo của Testcontainers<br/>nếu được cấu hình"]
    E --> F["6. Spring ApplicationContext<br/>datasource, Flyway/Liquibase, bean"]
    F --> G["7. Fixture theo bài test<br/>@Sql / JDBC / producer / stub mapping"]
    G --> H["8. Act: gọi API, service hoặc publish"]
    H --> I["9. Assert: response + DB + message + side effect"]
    I --> J["10. Cleanup / container stop"]
```

Sơ đồ mô tả **một trình tự điển hình**. Startup của Spring, Kafka listener, scheduler và các cơ chế initialize khác có thể ảnh hưởng thứ tự thực tế; phải kiểm chứng lifecycle của dự án. Đặc biệt, script `withInitScript` của JDBC container thường được chạy trong quá trình khởi động Testcontainers, trước khi Spring có cơ hội áp dụng migration của ứng dụng.

| Cơ chế | Thời điểm | Thích hợp cho | Lỗi khi dùng sai |
| --- | --- | --- | --- |
| Script trong `/docker-entrypoint-initdb.d/` của PostgreSQL image | Lúc PostgreSQL khởi tạo thư mục dữ liệu mới | Bootstrap rất sớm, role/extension/schema đặc biệt | Bỏ qua nếu data directory đã được khởi tạo; có thể đụng migration |
| `PostgreSQLContainer.withInitScript(...)` | Sau khi DB trong container cho phép chạy script JDBC, trước test dùng container | Schema/seed tự chứa cho test độc lập | Chạy trước Flyway của Spring; bảng do Flyway tạo chưa tồn tại |
| Flyway/Liquibase trong Spring | Khi datasource và application context khởi tạo | Schema/migration giống đường triển khai | Bị trùng DDL nếu script container cũng tạo bảng |
| `@Sql` của Spring TestContext | Trước/sau test method hoặc class theo cấu hình | Fixture/cleanup phụ thuộc schema đã migrate | Chạy sai transaction, duplicate fixture, cleanup ảnh hưởng test khác |
| `JdbcTemplate` hoặc repository trong setup | Khi test đã có Spring context và DB | Fixture động theo UUID, dữ liệu đặc thù kịch bản | Dùng trực tiếp thay cho hành động nghiệp vụ đang kiểm tra |
| Producer/AdminClient Kafka | Sau khi broker sẵn sàng | Topic, test message, kiểm tra consumer | Consumer khởi động trước khi topic có hoặc message gửi quá sớm |
| `withCopyFileToContainer` | Giai đoạn chuẩn bị container trước startup | File cấu hình, mapping HTTP stub, script entrypoint | Copy file không đồng nghĩa dịch vụ sẽ đọc hoặc thực thi nó |

**Quy tắc cốt lõi:** schema do migration ứng dụng quản lý thì nên để migration tạo schema; dữ liệu fixture được nạp **sau** khi schema đã tồn tại. Chỉ dùng schema trong script bootstrap độc lập khi bạn thực sự muốn test một thành phần riêng và chấp nhận rằng đường migration production nằm ngoài phạm vi test ấy.

## 3. Chọn đúng công cụ nạp script, file và giá trị cấu hình

### 3.1. Script, file và biến môi trường không thay thế lẫn nhau

- `withInitScript("db/init.sql")`: Testcontainers lấy script SQL từ **classpath** và thực thi qua JDBC. Đây là cách nạp lệnh SQL, không phải cách chép một file bất kỳ vào container.
- `withCopyFileToContainer(MountableFile.forClasspathResource(...), destination)`: chép byte của resource vào filesystem của container. **Dịch vụ phải có cơ chế tự đọc file đó**, hoặc cần bước thực thi riêng.
- `withEnv("KEY", "value")`: cấp biến môi trường cho tiến trình trong container. Biến chỉ có tác dụng nếu image/application đọc nó.
- `withExposedPorts(...)` và `getMappedPort(...)`: mở và lấy cổng được Testcontainers ánh xạ tới host. Không được giả định cổng host luôn là cổng container.
- `@DynamicPropertySource`: đưa thông tin kết nối động vào **Spring application context**, không thay đổi trực tiếp environment bên trong container.
- `@ServiceConnection`: tính năng tích hợp của Spring Boot có khả năng tự cấp connection details cho một số loại container được hỗ trợ.
- `@Sql`: Spring TestContext chạy SQL vào datasource của ứng dụng theo lifecycle test. Nó không copy script vào Docker filesystem.

### 3.2. Bảng chọn nhanh

| Bạn cần | Công cụ ưu tiên | Kiểm chứng sau khi nạp |
| --- | --- | --- |
| Một repository test có schema SQL nhỏ, độc lập với Spring migration | `withInitScript` | Table/constraint/seed thực sự tồn tại |
| Schema của ứng dụng giống deployment | Flyway hoặc Liquibase qua datasource Testcontainers | Migration thành công, schema và constraint đúng |
| Nạp dữ liệu dùng chung, không phụ thuộc thứ tự test | `@Sql`, script idempotent có kiểm soát | Có đúng fixture, không phát sinh bản sao |
| Tạo học viên/khóa học riêng cho từng test | `JdbcTemplate`/fixture builder trong setup | ID riêng, trạng thái và FK đúng |
| Copy JSON mapping cho HTTP stub container | `withCopyFileToContainer` | Stub đã đọc mapping và trả response mong đợi |
| Gán timezone hoặc tùy chọn được image hỗ trợ | `withEnv` hoặc cơ chế cấu hình của image | Truy vấn/đọc lại giá trị hiệu lực của dịch vụ |
| Nối datasource Spring đến port ngẫu nhiên | `@DynamicPropertySource` hoặc `@ServiceConnection` | Spring đang dùng đúng container |
| Tạo topic/message Kafka | Spring KafkaAdmin/`NewTopic` hoặc AdminClient + producer | Topic tồn tại, record được nhận theo contract |

## 4. Cách 1 — `withInitScript`: database tự chứa cho một test độc lập

Đây là lựa chọn thuận tiện khi muốn kiểm tra một repository/JDBC adapter mà chưa dùng migration của ứng dụng.

Giả sử trong **source code của dự án** có resource `src/test/resources/db/standalone/init-enrollment.sql`:

```sql
-- Minh họa nội dung db/standalone/init-enrollment.sql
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

INSERT INTO learners (id, email) VALUES (
  '11111111-1111-4111-8111-111111111111',
  'seed@example.test'
);

INSERT INTO courses (id, code, status) VALUES (
  '22222222-2222-4222-8222-222222222222',
  'JAVA-IT-101',
  'OPEN'
);
```

Khai báo PostgreSQL container và dùng JDBC đọc lại dữ liệu:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class StandalonePostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("enrollment_it")
            .withInitScript("db/standalone/init-enrollment.sql");

    @Test
    void initialScriptHasSeededCourse() {
        JdbcTemplate jdbc = new JdbcTemplate(
            new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
        );

        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM courses WHERE code = ? AND status = ?",
            Integer.class, "JAVA-IT-101", "OPEN"
        );
        assertThat(count).isEqualTo(1);
    }
}
```

Ở đây `@Container` tĩnh có vòng đời theo **test class**; Testcontainers khởi động container trước test method. Khi dùng `withInitScript`, đường dẫn truyền vào là resource từ classpath, thường đặt dưới `src/test/resources`. Nếu resource sai đường dẫn hoặc SQL lỗi, container setup/test sẽ thất bại; đây là tín hiệu cần xử lý, không nên tự động bỏ qua.

**Giới hạn của cách 1:** tạo bảng bằng SQL riêng có thể khác với migration được triển khai thực tế. Vì vậy, ví dụ phù hợp cho kiểm thử adapter nhỏ hoặc học cơ chế; **không** dùng kết quả của nó để kết luận Flyway/Liquibase trong ứng dụng đã chạy đúng.

### Lỗi thứ tự đặc biệt cần tránh

Giả sử `withInitScript("db/seed.sql")` có câu `INSERT INTO enrollments ...`, nhưng bảng `enrollments` chỉ được tạo bởi Flyway khi Spring khởi động. Script có thể thất bại vì **bảng chưa tồn tại**. Giải pháp là chuyển seed sang `@Sql` hoặc setup sau migration; không lặp lại DDL của Flyway vào init script chỉ để làm test xanh.

## 5. Cách 2 — Nạp file vào entrypoint của image

Một số image có cơ chế bootstrap riêng. Ví dụ image PostgreSQL chính thức thực thi script trong `/docker-entrypoint-initdb.d/` khi **khởi tạo một data directory rỗng**.

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.MountableFile;

PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withCopyFileToContainer(
            MountableFile.forClasspathResource("db/bootstrap/010-extensions.sql"),
            "/docker-entrypoint-initdb.d/010-extensions.sql"
        );
```

Ví dụ resource `src/test/resources/db/bootstrap/010-extensions.sql`:

```sql
-- Chỉ dùng khi ứng dụng thực sự cần extension trong môi trường test.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
```

Những điểm cần hiểu:

1. `withCopyFileToContainer` chỉ chép file; **entrypoint của PostgreSQL image** mới là thành phần thực thi script ở vị trí đặc biệt đó.
2. Cơ chế này chạy khi DB cluster được khởi tạo lần đầu. Nếu dùng persistent volume/reuse container đã có dữ liệu, script có thể **không chạy lại**.
3. Script ở thư mục bootstrap được chạy **trước** Spring application context và Flyway; chỉ nên tạo đối tượng cần có trước migration, không tạo trùng toàn bộ application schema.
4. Quyền tạo extension, thứ tự script và kết quả phụ thuộc cách image hoạt động; test cần kiểm tra extension/schema thực sự có mặt sau startup.
5. Nếu muốn chỉ nạp dữ liệu theo từng test method, không nên sử dụng thư mục bootstrap này.

Nên chọn **một chủ sở hữu cho schema**: hoặc SQL init phục vụ một test hoàn toàn độc lập, hoặc migration của ứng dụng đối với kiểm thử gần production. Trộn cả hai nguồn DDL không có kế hoạch dễ tạo xung đột và khiến schema của CI khác môi trường triển khai.

### Copy file khác script khởi tạo

Nếu nạp một file `/opt/test/response.json` bằng `withCopyFileToContainer`, file đó không tự được xử lý. Với image ứng dụng tùy chỉnh, cần biết tiến trình nào đọc file, đọc **lúc khởi động hay lúc nhận request**, và đường dẫn nào được cấu hình. Không dùng `withCommand` để thay lệnh mặc định của image một cách tùy tiện: việc thay command có thể làm mất entrypoint hoặc tham số quan trọng.

## 6. Cách 3 — Dùng migration thật và `@Sql` nạp fixture sau khi Spring khởi động

Đây thường là phương án phù hợp hơn cho một bài **API-to-PostgreSQL integration test**. PostgreSQL Testcontainers cung cấp engine thật, Flyway/Liquibase chạy migration của ứng dụng, còn Spring TestContext chạy script dữ liệu trước test method.

### 6.1. Cấu hình ứng dụng dùng cùng nguồn migration

Ví dụ về giá trị cấu hình liên quan, với điều kiện ứng dụng dùng Flyway:

```yaml
# Ví dụ: application-test.yml trong source project
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
```

Nhờ đó test không dựa vào Hibernate tự tạo một schema khác. Nếu ứng dụng dùng Spring Data JDBC và không dùng JPA, không cần cấu hình Hibernate; ý chính vẫn là migration phải sở hữu schema.

Resource `src/test/resources/db/testdata/open-course.sql` chỉ nạp **dữ liệu**, không tạo bảng:

```sql
-- Schema learners/courses đã được migration tạo.
INSERT INTO learners (id, email) VALUES (
  '11111111-1111-4111-8111-111111111111',
  'fixture-open-course@example.test'
);

INSERT INTO courses (id, code, status) VALUES (
  '22222222-2222-4222-8222-222222222222',
  'IT-OPEN-COURSE',
  'OPEN'
);
```

### 6.2. JUnit + Spring TestContext + Testcontainers

Ví dụ giả định ứng dụng đã có endpoint `POST /api/enrollments`, DTO nhận hai UUID, response thành công trả `201` và schema bảng như ở ví dụ. Nếu hệ thống dùng security, cần principal hợp lệ; nếu background publisher tự dọn outbox, phải kiểm soát điều đó theo phạm vi test.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentWithSqlFixtureIT {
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

    @Test
    @Sql(
        scripts = "/db/testdata/open-course.sql",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
        config = @SqlConfig(
            transactionMode = SqlConfig.TransactionMode.ISOLATED
        )
    )
    void createdEnrollmentUsesDatabaseFromContainer() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"11111111-1111-4111-8111-111111111111",
                      "courseId":"22222222-2222-4222-8222-222222222222"
                    }
                    """))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id =
                '11111111-1111-4111-8111-111111111111'
              AND course_id =
                '22222222-2222-4222-8222-222222222222'
            """,
            Integer.class
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Giải thích chuỗi tương tác:** container chạy PostgreSQL → `@DynamicPropertySource` cấp datasource cho Spring → Spring tạo context và chạy migration → `@Sql` nạp learner/course trước test method → `MockMvc` thực hiện API thật trong tiến trình → `JdbcTemplate` kiểm tra trạng thái sau request.

`@SqlConfig(transactionMode = ISOLATED)` yêu cầu script fixture chạy trong một transaction riêng được commit khi hoàn tất, nếu có transaction manager phù hợp. Điều đó giúp lệnh API quan sát được dữ liệu tiền điều kiện. Nó **không phải** lựa chọn bắt buộc cho mọi test; cần quyết định theo lifecycle và transaction thực tế.

Đây là một **ví dụ một test method với fixture cố định**. Nếu thêm các test khác dùng cùng bản ghi trên cùng database, cần cleanup có kiểm soát hoặc chuyển sang fixture mang ID riêng. Đừng dùng cùng script INSERT cố định cho nhiều test chạy song song rồi phụ thuộc vào thứ tự hoặc tình trạng database.

### 6.3. `@Sql` theo method và class

Spring TestContext hỗ trợ chạy script trước/sau method và, ở các phiên bản hỗ trợ, trước/sau class. Với một test method:

```java
@Sql(
    scripts = "/db/testdata/seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Sql(
    scripts = "/db/testdata/cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
@Test
void scenario() {
    // ... Act và Assert ...
}
```

Cleanup chỉ phù hợp khi database **dành riêng cho test** và không xóa dữ liệu mà test khác đang sử dụng. Các câu như `TRUNCATE ... CASCADE` trên database dùng chung giữa nhiều test song song có thể phá fixture của những test khác. Nếu test dùng transaction ở cấp method, việc script tham gia hay tạo transaction riêng cần được xem xét; một script cleanup chạy sai transaction có thể không thấy hoặc không xóa được dữ liệu đã commit bởi request ở thread khác.

## 7. Fixture động bằng JDBC: khi script tĩnh không đủ

Script tĩnh thích hợp cho mã danh mục hoặc dữ liệu tham chiếu. Với test yêu cầu nhiều bản ghi có quan hệ, UUID riêng và không xung đột trong CI, có thể tạo fixture trực tiếp từ Java sau khi container và migration đã sẵn sàng.

```java
record EnrollmentFixture(UUID learnerId, UUID courseId) {}

static EnrollmentFixture newOpenCourseFixture(JdbcTemplate jdbc) {
    UUID learnerId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId, "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "course-" + courseId, "OPEN"
    );

    return new EnrollmentFixture(learnerId, courseId);
}
```

Trong `@BeforeEach`, tạo dữ liệu bằng helper rồi gửi request chính qua API/service tương ứng:

```java
@BeforeEach
void prepare() {
    fixture = newOpenCourseFixture(jdbc);
}

@Test
void enrollmentCreatesOneRow() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"learnerId":"%s","courseId":"%s"}
                """.formatted(fixture.learnerId(), fixture.courseId())))
        .andExpect(status().isCreated());

    // Assert SELECT theo chính UUID của fixture.
}
```

Đây là hai đoạn trích minh họa đặt trong lớp test có `JdbcTemplate`, `MockMvc` và biến `fixture` được khai báo; các import/boilerplate còn lại phụ thuộc dự án. Dữ liệu học viên và khóa học là **Arrange**, còn thao tác ghi danh là **Act**. Nếu thay `mvc.perform(...)` bằng `INSERT INTO enrollments` rồi vẫn tuyên bố đã kiểm tra API, test đã bỏ qua ranh giới cần kiểm chứng.

### Dữ liệu tĩnh và động nên kết hợp thế nào?

| Loại dữ liệu | Cách chuẩn bị phù hợp | Lý do |
| --- | --- | --- |
| Danh mục ít thay đổi, ví dụ nhóm khóa học | `@Sql` hoặc migration dữ liệu tham chiếu | Đơn giản và dễ đọc |
| Một learner/course riêng cho mỗi scenario | Fixture builder + JDBC/repository | Không xung đột unique key |
| Dữ liệu lớn có nhiều FK | Script fixture riêng có phiên bản rõ | Tái hiện tình huống phức tạp |
| Dữ liệu kiểm thử concurrency | Tạo ID riêng, barrier điều phối các request | Không phụ thuộc thứ tự chạy |
| Dữ liệu cho message bất đồng bộ | Event ID, correlation ID riêng + producer | Dễ lọc kết quả, tránh đọc nhầm event khác |

Tránh tự động tải một dataset lớn cho **mọi** bài test khi hầu hết chỉ cần vài hàng; thời gian setup dài, lỗi khó chẩn đoán và dữ liệu thừa có thể che bất biến.

## 8. Nạp cấu hình kết nối: container và Spring là hai phía khác nhau

### 8.1. Cấu hình container trước startup

```java
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("enrollment_integration")
        .withUsername("integration_user")
        .withPassword("local-test-credential")
        .withEnv("TZ", "UTC");
```

Những giá trị này là cấu hình cho **PostgreSQL container**. Mật khẩu ví dụ chỉ dùng cho container tạm thời, không phải credential production. Biến `TZ` có thể ảnh hưởng timezone của tiến trình, nhưng **không bảo đảm** timezone của mọi session database; nếu thời gian quan trọng, kiểm tra giá trị hiệu lực bằng SQL `SHOW TIME ZONE` và cấu hình JDBC/app tương ứng.

Đối với `GenericContainer`:

```java
GenericContainer<?> service =
    new GenericContainer<>("example/service:1.0")
        .withEnv("FEATURE_MODE", "integration")
        .withExposedPorts(8080);

// Sau khi container đã start:
String baseUrl = "http://" + service.getHost()
    + ":" + service.getMappedPort(8080);
```

`example/service:1.0` ở đây chỉ là **tên image minh họa**, không phải một image được xác nhận tồn tại. Thực tế cần dùng image phù hợp và cơ chế readiness của nó. Cổng trên host thường là ngẫu nhiên; không hardcode `localhost:8080` trừ khi bạn thực sự cấu hình cố định và hiểu rủi ro va chạm.

### 8.2. Đưa thông tin động vào Spring

Với Spring TestContext:

```java
@DynamicPropertySource
static void registerContainerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Đây là cơ chế **đọc thông tin của container và cấp cho application context**, không phải cơ chế khởi tạo schema. Điều kiện là container phải được khởi động trước khi Spring cần kết nối; mẫu `@Testcontainers` + `@Container` tĩnh như ở mục 6 là một cách phổ biến.

Trong dự án có Spring Boot 3.1+ và dependency `spring-boot-testcontainers`, có thể dùng `@ServiceConnection` khi loại container được hỗ trợ:

```java
@Testcontainers
@SpringBootTest
class ApplicationDatabaseIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Spring Boot có thể tự tạo connection details từ container, giúp giảm boilerplate đăng ký JDBC URL. `@ServiceConnection` và `@DynamicPropertySource` là **hai cách cấu hình kết nối**, không phải hai script khởi tạo bổ sung cho nhau. Chọn theo phiên bản Spring Boot và nhu cầu tùy biến; tránh thiết lập nhiều nguồn giá trị mâu thuẫn cho cùng datasource.

### 8.3. Cần chờ dịch vụ sẵn sàng

Với các `GenericContainer`, Testcontainers cung cấp cơ chế chờ (*wait strategy*). Ví dụ HTTP stub:

```java
GenericContainer<?> stub = new GenericContainer<>("wiremock/wiremock:3.9.1")
    .withExposedPorts(8080)
    .waitingFor(
        Wait.forHttp("/__admin/mappings")
            .forPort(8080)
            .forStatusCode(200)
    );
```

Điều kiện “cổng mở” không luôn đồng nghĩa dịch vụ **đã đọc xong schema, mapping hoặc topic**. Chọn health endpoint/readiness condition đúng chức năng. Với `PostgreSQLContainer`, Testcontainers đã có logic khởi động/kết nối dành riêng cho JDBC container; thông thường không cần tự đặt `Thread.sleep`.

## 9. Nạp cấu hình và dữ liệu cho HTTP stub container

Ví dụ một bài test kiểm tra outbound HTTP adapter gọi dịch vụ cấp quyền học tập. Ta có thể nạp JSON mapping vào một container WireMock, thay vì mock chính HTTP client trong ứng dụng.

Resource giả định `src/test/resources/wiremock/mappings/grant-access.json`:

```json
{
  "request": {
    "method": "POST",
    "urlPath": "/access/grants"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "accessId": "grant-fixture-001",
      "status": "ACTIVE"
    }
  }
}
```

Nạp file mapping vào nơi WireMock image đọc khi startup:

```java
static final GenericContainer<?> wiremock =
    new GenericContainer<>("wiremock/wiremock:3.9.1")
        .withExposedPorts(8080)
        .withCopyFileToContainer(
            MountableFile.forClasspathResource(
                "wiremock/mappings/grant-access.json"
            ),
            "/home/wiremock/mappings/grant-access.json"
        )
        .waitingFor(
            Wait.forHttp("/__admin/mappings")
                .forPort(8080)
                .forStatusCode(200)
        );
```

Sau khi container được khởi động với vòng đời test phù hợp, trỏ URL của **client adapter thật** vào cổng động:

```java
@DynamicPropertySource
static void externalApiProperties(DynamicPropertyRegistry registry) {
    registry.add("integration.access-service.base-url", () ->
        "http://" + wiremock.getHost()
            + ":" + wiremock.getMappedPort(8080)
    );
}
```

`integration.access-service.base-url` là property tự định nghĩa; ứng dụng phải thực sự đọc nó. Test cần xác minh request mà WireMock nhận (method, path, header, body), response adapter trả về và trạng thái nghiệp vụ sau lời gọi.

**Quan trọng:** vì mapping ví dụ luôn trả `200` cho đường dẫn này, nó chỉ kiểm tra nhánh thành công. Để kiểm tra `429`, `503`, timeout hoặc JSON sai schema, chuẩn bị mapping/kịch bản khác hoặc reset cấu hình stub giữa test. Đừng để mapping và request log của bài trước ảnh hưởng bài sau khi dùng chung container.

## 10. Kafka không có “script SQL”: chuẩn bị topic, producer và message đúng ranh giới

Với Kafka, dữ liệu cần chuẩn bị thường là **topic, cấu hình producer/consumer và record thử nghiệm**, thay vì script SQL. Container chỉ cung cấp broker; ứng dụng cần biết bootstrap server và topic thực sự tồn tại.

### 10.1. Đăng ký địa chỉ broker

Ví dụ định hướng với Kafka container tương thích phiên bản Testcontainers đang dùng:

```java
@Container
static final KafkaContainer kafka =
    new KafkaContainer(DockerImageName.parse("apache/kafka:3.9.1"));

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
}
```

Lớp/package `KafkaContainer` và image được hỗ trợ cần đối chiếu với **phiên bản dependency đang dùng** (các phiên bản Testcontainers có API Kafka khác nhau). Container được khởi động theo lifecycle test; phương thức `getBootstrapServers()` trả địa chỉ broker mà test/Spring có thể kết nối, thường gồm cổng được ánh xạ động.

### 10.2. Tạo topic bằng cơ chế được kiểm soát

Với Spring Kafka, có thể khai báo `NewTopic` để `KafkaAdmin` tạo topic khi context khởi tạo:

```java
@TestConfiguration(proxyBeanMethods = false)
class KafkaTestTopicConfiguration {
    @Bean
    NewTopic enrollmentCreatedTopic() {
        return TopicBuilder
            .name("enrollments.created.it")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

Đưa cấu hình này vào test context bằng `@Import(KafkaTestTopicConfiguration.class)` hoặc cơ chế tương ứng; cần có Spring Kafka/KafkaAdmin cấu hình đúng. Nếu dùng Kafka `AdminClient` thay thế, phải **đợi tạo topic hoàn tất** trước khi publish hoặc trước lúc listener yêu cầu topic tồn tại. Không dựa vào giả định broker tự động tạo topic nếu production tắt auto-creation.

### 10.3. Dữ liệu Kafka nên được nạp bằng producer thử nghiệm

Để test consumer ingress:

```text
Given:
  - Kafka container và topic thử nghiệm đã sẵn sàng
  - Dữ liệu liên quan trong PostgreSQL đã commit
  - eventId, aggregateId, correlationId riêng cho bài test

When:
  - Test producer gửi record vào topic với key và payload đúng schema

Then:
  - Listener/consumer thật giải mã record
  - Trạng thái nghiệp vụ thay đổi theo contract
  - Gửi lại cùng eventId không gây tác động kép
```

Thực thi assertion bất đồng bộ bằng Awaitility hoặc polling có điều kiện với timeout hữu hạn. Nếu chỉ gọi `consumer.handle(event)` trực tiếp, bạn chưa kiểm tra Kafka topic, deserializer, listener, offset và cơ chế retry. Nếu kiểm tra publisher, bắt đầu từ outbox đã commit rồi chạy publisher thật, dùng consumer probe đọc lại record từ broker.

## 11. Đừng nhầm cơ chế nạp với ranh giới nghiệp vụ đang kiểm tra

Trong integration test, có thể dùng nhiều phương thức nạp dữ liệu để chuẩn bị **Given**, nhưng phần **When** phải đi qua ranh giới muốn chứng minh.

```mermaid
flowchart LR
    Fixture["Fixture / @Sql / JdbcTemplate"] --> DB[("PostgreSQL")]
    Test["JUnit test"] -->|Act: HTTP / MockMvc| API["REST controller"]
    API --> Service["Enrollment service"]
    Service --> DB
    Service --> Outbox["Outbox trong DB"]
    DB --> Query["Assert bằng JDBC sau request"]
```

| Test muốn chứng minh | Fixture được phép chuẩn bị trực tiếp | Hành động chính bắt buộc |
| --- | --- | --- |
| Web adapter nhận/validate request | Có thể mock service | Gửi request qua `MockMvc`/HTTP |
| Service ↔ PostgreSQL | Tạo learner/course bằng JDBC | Gọi service thật |
| API → service → DB | Nạp schema/learner/course bằng script | Gọi HTTP/`MockMvc`, đọc DB sau request |
| Kafka consumer ingress | Seed DB, tạo topic trước | Produce record qua broker |
| Kafka publisher egress | Ghi outbox fixture | Chạy publisher thật, quan sát broker |
| Outbound HTTP adapter | Nạp mapping vào WireMock | Gọi HTTP client adapter thật |

Một test chỉ tạo hàng enrollment bằng script rồi assert hàng đó tồn tại đang kiểm tra **script và DB**, không chứng minh API ghi danh hoạt động. Tương tự, `withCopyFileToContainer` nạp mapping đúng không có nghĩa HTTP client của ứng dụng đã gửi request đúng.

## 12. Idempotency, transaction và cleanup của script

### 12.1. Script có được chạy lặp không?

Script chạy một lần khi container khởi tạo khác với script `@Sql` chạy trước **mỗi test**. Nếu dùng UUID cố định và `INSERT` lặp, bạn sẽ nhận lỗi unique constraint dù hành vi được test không đổi. Có ba cách xử lý, tùy mục tiêu:

- Dùng **container/schema độc lập** cho mỗi nhóm test và seed tĩnh đúng một lần.
- Dùng script **idempotent có chủ đích** cho dữ liệu tham chiếu, chẳng hạn `INSERT ... ON CONFLICT ...`; vẫn phải phát hiện khi dữ liệu hiện hữu sai giá trị.
- Tạo fixture có UUID riêng theo method và cleanup theo đúng ID để tránh phụ thuộc thứ tự.

Ví dụ seed tham chiếu PostgreSQL:

```sql
INSERT INTO course_categories (code, label)
VALUES ('BACKEND', 'Backend Engineering')
ON CONFLICT (code) DO UPDATE
SET label = EXCLUDED.label;
```

Đoạn trên giả định bảng/danh mục do migration tạo. `ON CONFLICT` giúp phép seed chạy lại nhưng **có thể che việc dữ liệu bị sửa ngoài ý muốn**. Chỉ áp dụng với danh mục cần đồng bộ cố định; đối với kịch bản kiểm tra duplicate, không tự động dùng `ON CONFLICT DO NOTHING` để nuốt lỗi cần phát hiện.

### 12.2. Transaction của setup và transaction của ứng dụng

Ba việc thường bị nhầm:

1. Transaction nạp fixture bằng `@Sql` hay JDBC.
2. Transaction nghiệp vụ mở khi API/service ghi enrollment và outbox.
3. Transaction của bản thân test, nếu thêm `@Transactional` vào test class.

Nếu test dùng `MockMvc` cùng thread với test transaction, có thể nhìn thấy dữ liệu chưa commit. Điều này làm sai mục tiêu kiểm chứng commit/rollback thật. Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request thường chạy thread khác nên rollback ở test không tự thu hồi dữ liệu đã commit bởi server.

Khi muốn chứng minh **outbox và enrollment atomic**, cần:

1. Nạp learner/course vào DB test và bảo đảm fixture đã commit.
2. Gọi API/service thật, không thêm transaction test bao lấy toàn bộ luồng.
3. Kiểm tra enrollment cùng outbox sau khi request hoàn tất.
4. Gây lỗi có kiểm soát giữa hai thao tác ghi, rồi xác minh **cả hai** không được commit.

### 12.3. Cleanup không được phá dữ liệu của test khác

Không chạy `DELETE FROM ...` hoặc `TRUNCATE ... CASCADE` một cách vô điều kiện trên database dùng chung giữa các test song song. Ưu tiên:

- Container/schema/database riêng khi cần cô lập mạnh.
- ID/namespace riêng và cleanup theo correlation ID.
- Transaction test cho **repository slice test** khi việc rollback không che mục tiêu đang kiểm chứng.
- Kiểm soát topic/consumer group của Kafka và reset HTTP stub mappings giữa các test.

Việc dùng container tạm thời giúp cô lập môi trường bên ngoài, nhưng **không bảo đảm** các test method chung một container không ảnh hưởng lẫn nhau.

## 13. Những lỗi thực tế khi nạp script và cấu hình

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
| --- | --- | --- |
| `relation does not exist` khi chạy `withInitScript` | Script chạy trước Flyway, chưa có bảng | Chuyển fixture sang `@Sql` sau migration |
| `duplicate key` ở setup khi test thứ hai chạy | Fixture có ID cố định, script chạy lại | ID riêng/cleanup/seed idempotent có chủ đích |
| File đã copy nhưng ứng dụng không đọc | Sai destination hoặc image không tự xử lý file | Kiểm tra đường dẫn và cơ chế startup của image |
| `connection refused` mặc dù container “started” | Dịch vụ chưa ready hoặc dùng cổng host sai | Dùng wait strategy và `getMappedPort`/JDBC URL |
| Spring vẫn kết nối database local | Property nguồn khác ghi đè cấu hình | Kiểm tra datasource thực tế, `@DynamicPropertySource`/`@ServiceConnection` |
| Container cũ có data, initdb không chạy lại | Reuse volume/PGDATA đã khởi tạo | Dùng container sạch trong CI; không coi initdb là script mỗi test |
| Migration thất bại vì bảng đã tồn tại | Bootstrap script và Flyway cùng tạo DDL | Chỉ định một chủ sở hữu schema |
| API test không thấy fixture | Fixture ở transaction chưa commit | Xem `@SqlConfig` và transaction/setup của request |
| Topic Kafka chưa tồn tại | Topic tạo sau khi listener/producer hoạt động | Tạo topic trước, đợi AdminClient hoàn tất |
| `@DynamicPropertySource` trỏ tới port cũ | Context cache tái sử dụng sau khi container dừng | Điều chỉnh container lifecycle và Spring context cache |
| Test chạy local nhưng lỗi trên CI | Docker thiếu tài nguyên, image/port/env khác | Pin image, kiểm tra Docker, log container và timeout |
| Test ngẫu nhiên đọc nhầm bản ghi | Query không lọc theo ID của fixture | Dùng UUID/correlation ID riêng và assert theo ID đó |
| Test Kafka lúc xanh lúc đỏ | Dùng sleep, group/topic chung hoặc chưa có readiness | Awaitility với điều kiện, group ID riêng, readiness rõ |
| Cấu hình timezone đã đặt nhưng giờ vẫn sai | `TZ` không đổi timezone session DB/app | Đọc lại `SHOW TIME ZONE`, thống nhất cách lưu và chuyển thời gian |

### Một quy trình chẩn đoán ngắn

Khi khởi tạo thất bại, trước hết tìm **giai đoạn lỗi xảy ra**: container chưa chạy, dịch vụ chưa ready, script init lỗi, migration lỗi, fixture lỗi hay hành động nghiệp vụ lỗi. Đọc exception gốc, log container và kết quả migration/schema; đừng “sửa” bằng cách tăng `Thread.sleep` hoặc bỏ qua exception. Các lỗi này có nguyên nhân khác nhau và cần khắc phục ở điểm tương ứng.

## 14. Tổ chức test ổn định trên CI

Một pipeline tích hợp có thể chia các bài test theo những gì cần nạp:

| Nhóm test | Cần khởi tạo gì? | Chi phí chính | Mục tiêu |
| --- | --- | --- | --- |
| JDBC/repository IT | PostgreSQL + migration/SQL + fixture tối thiểu | Startup DB, migration | Mapping, query, constraint |
| API-to-DB IT | PostgreSQL + Spring context + fixture | Context + DB + transaction | API, service và dữ liệu commit |
| Kafka publisher/consumer IT | Kafka + topic + event fixture | Broker + async wait | Serializer, topic, retry, idempotency |
| Outbound HTTP IT | HTTP stub + response mappings | Stub/network local | URL, headers, timeout, error mapping |
| Luồng kết hợp | PostgreSQL + Kafka + HTTP stub | Nhiều container và trạng thái liên kết | Hành vi tích hợp qua nhiều ranh giới |

Các thực hành nên áp dụng:

1. **Pin image version** phù hợp với môi trường triển khai; nâng cấp có kiểm soát thay vì dùng `latest` không xác định.
2. **Chạy migration thật** ở những test cần chứng minh tính tương thích với schema deployment.
3. **Tách dữ liệu theo test**; không dựa vào thứ tự hoặc snapshot database mơ hồ.
4. **Đặt wait condition rõ ràng** và timeout hữu hạn; log container/ứng dụng khi lỗi.
5. **Cấu hình Spring bằng connection details động**, không hardcode `localhost:5432` hay `localhost:9092`.
6. **Không đưa secret production vào test**; chỉ dùng tài khoản/container và token thử nghiệm.
7. **Kiểm tra context cache và container lifecycle** nếu nhiều class chia sẻ Spring context.
8. **Không bật container reuse bừa bãi trong CI** vì dữ liệu và script bootstrap có thể không còn sạch giữa lần chạy.
9. **Không chạy cùng lúc các cleanup nguy hiểm** trên DB/topic dùng chung.
10. **Giữ oracle độc lập**: assert HTTP response, database, outbox và message theo hợp đồng, không chỉ việc script đã chạy.

## 15. Bài thực hành: chọn thời điểm nạp script cho đúng

Một nhóm phát triển cần kiểm tra luồng ghi danh:

- Production dùng **PostgreSQL + Flyway**; migration tạo bảng `learners`, `courses`, `enrollments` và `outbox_events`.
- Test gọi `POST /api/enrollments` rồi assert có enrollment cùng outbox event.
- Consumer Kafka cần topic `enrollments.created.it`.
- Sau khi consumer nhận event, ứng dụng gọi API cấp quyền bên ngoài; CI cần phản hồi giả lập ổn định.

Nhóm đang thử nạp `INSERT INTO courses` bằng `withInitScript`, nhưng nhận lỗi `relation "courses" does not exist`. Họ cũng hardcode Kafka bootstrap server là `localhost:9092` và một số test chia sẻ `learnerId` cố định.

### Yêu cầu

Hãy chọn công cụ và thứ tự cho từng đầu vào, chỉ rõ điều gì được kiểm chứng.

| Thành phần | Phương án phù hợp | Lý do |
| --- | --- | --- |
| Schema PostgreSQL | Flyway chạy khi Spring context khởi tạo | Trùng đường migration của deployment |
| Course/learner fixture | `@Sql` sau migration hoặc fixture builder trong setup | Bảng đã tồn tại; dễ tạo ID riêng |
| JDBC URL/credentials | `@DynamicPropertySource` hoặc `@ServiceConnection` | Container dùng hostname/cổng động |
| Kafka topic | `NewTopic`/KafkaAdmin hoặc AdminClient hoàn tất trước publish | Không phụ thuộc auto-create ngầm |
| Consumer test message | Test producer gửi record vào Kafka thật | Kiểm tra listener/deserializer thực |
| HTTP response của đối tác | Mapping file nạp vào WireMock container | Giữ outbound HTTP client thật |
| Kết quả ghi danh | `MockMvc`/HTTP gọi API, JDBC truy vấn sau commit | Xác minh API → service → PostgreSQL/outbox |
| Kết quả event | Consumer probe/DB trạng thái sau xử lý, chờ có giới hạn | Không nhầm outbox record với Kafka đã nhận |

### Gợi ý triển khai tuần tự

1. Khởi động PostgreSQL/Kafka và HTTP stub bằng Testcontainers; nạp mapping/config vào image trước startup.
2. Kết nối datasource Spring với PostgreSQL container; để Flyway chạy migration.
3. Tạo topic Kafka trước khi producer/consumer phụ thuộc vào nó.
4. Nạp fixture learner/course sau khi migration hoàn tất, với UUID riêng.
5. Gửi request qua API; kiểm tra enrollment và outbox đã commit.
6. Trong test messaging riêng, kích hoạt publisher thật; đợi record tới Kafka và xác minh consumer xử lý.
7. Trong test outbound riêng, kiểm tra adapter gọi HTTP stub đúng contract, kể cả nhánh lỗi.
8. Cleanup theo ID/namespace và thu log khi thất bại; xác minh test chạy lại độc lập.

### Câu hỏi tự đánh giá

1. Vì sao `withInitScript` có thể thất bại khi nó `INSERT` vào bảng chỉ được Flyway tạo?
2. `withCopyFileToContainer` có tự động thực thi file SQL ở mọi image không?
3. Sự khác nhau giữa `@DynamicPropertySource` và `withEnv` là gì?
4. Khi nào nên dùng `@Sql`, khi nào nên tạo fixture động bằng JDBC?
5. Vì sao pin `localhost:5432` có thể sai với Testcontainers?
6. Cơ chế nào đảm bảo topic Kafka tồn tại trước khi message được gửi?
7. Nếu test dùng `@Transactional` bọc request, assertion “đã commit” có thể sai thế nào?
8. Làm sao chứng minh message đã qua Kafka thay vì chỉ gọi trực tiếp consumer handler?
9. Vì sao script bootstrap trong `/docker-entrypoint-initdb.d/` có thể không chạy khi container dùng lại dữ liệu?
10. Những điều kiện nào phải được kiểm soát để test lặp lại ổn định trên CI?

## 16. Tổng kết

Nạp script, dữ liệu và cấu hình vào Testcontainers là công việc **theo đúng thời điểm và đúng chủ sở hữu**. Script entrypoint chuẩn bị hạ tầng rất sớm; `withInitScript` dựng một database tự chứa trước khi test sử dụng; Flyway/Liquibase quản lý schema của ứng dụng; `@Sql` và fixture builder chuẩn bị dữ liệu theo kịch bản; `@DynamicPropertySource` hoặc `@ServiceConnection` nối Spring với container bằng địa chỉ động. Với Kafka, chuẩn bị topic/message; với HTTP stub, nạp mapping nhưng vẫn cho client adapter chạy thật. Khi giữ rõ ranh giới, transaction, lifecycle và dữ liệu độc lập, bộ integration test có thể phát hiện lỗi tương tác thực giữa API, service, database, messaging và phụ thuộc ngoài, đồng thời chạy ổn định trong CI.
