# Tổ chức integration test trong JUnit Platform

## 1. Vì sao phải tổ chức integration test thành một bộ kiểm thử riêng?

Trong một ứng dụng Spring Boot, test xác minh hàm tính toán thuần có thể chạy trong vài mili giây; test gọi REST API rồi truy vấn PostgreSQL hoặc gửi message qua Kafka có thể cần khởi động application context, container, migration và listener. Nếu trộn tất cả vào một nhóm không có quy ước, nhóm phát triển thường gặp ba vấn đề:

- **Chạy thiếu bằng chứng:** CI chỉ chạy các lớp tên `*Test` rồi bỏ sót những lớp `*IT`; pull request xanh dù migration/database chưa được kiểm tra.
- **Chạy sai phạm vi:** mỗi lần sửa một hàm thuần đều phải chờ PostgreSQL/Kafka khởi động; hoặc test dùng mock được báo cáo là “integration” dù chưa kết nối hạ tầng thật.
- **Khó điều tra và cô lập:** các bài test dùng chung dữ liệu, phụ thuộc thứ tự, khác hành vi giữa IDE, lệnh build và CI; lỗi hạ tầng bị nhầm với lỗi nghiệp vụ.

**JUnit Platform** cung cấp nền tảng tìm kiếm (*discovery*) và thực thi các bài test từ nhiều test engine. **JUnit Jupiter** cung cấp API viết test và mô hình extension. **Build tool** như Gradle hoặc Maven quyết định nhóm nào được chọn, lệnh nào chạy và khi nào thất bại làm pipeline dừng. **Spring TestContext và Testcontainers** kết nối các test đó tới ứng dụng cùng dependency thực.

Trong chương **JUnit và build** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta sẽ tổ chức test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài. Ví dụ sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt JUnit Platform, Jupiter, TestEngine, extension và vai trò của Gradle/Maven.
2. Đặt tên, gắn tag, gom test theo phạm vi và chạy đúng bộ kiểm thử từ IDE hoặc CI.
3. Dùng `@BeforeEach`, `@BeforeAll`, `@TestInstance` và Spring TestContext đúng vòng đời.
4. Viết integration test dùng `MockMvc`, PostgreSQL Testcontainers và assertion lên dữ liệu đã commit.
5. Tách tập unit/integration trong Gradle hoặc Maven mà không bỏ sót hay chạy trùng test.
6. Kiểm soát parallel execution, resource dùng chung, lifecycle container, báo cáo và chẩn đoán lỗi CI.

## 2. JUnit Platform, Jupiter và TestEngine: ba vai trò khác nhau

Trong hệ sinh thái JUnit hiện đại, không nên gọi mọi thứ là “JUnit runner” rồi đánh đồng chúng.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **JUnit Platform** | Chuẩn hóa việc khám phá, lọc, lập kế hoạch và thực thi test thông qua các engine | IDE hoặc Gradle yêu cầu chạy các test có tag `integration` |
| **JUnit Jupiter** | API và engine cho test viết bằng `@Test`, `@ParameterizedTest`, `@Nested`, extension | Một test kiểm tra API tạo enrollment |
| **TestEngine** | Bộ máy giúp Platform phát hiện và chạy một loại test | Jupiter engine; Vintage engine khi cần chạy test JUnit 4 cũ |
| **JUnit Platform Suite** | Khai báo nhóm test theo package/class/tag/engine bằng annotation | `@Suite`, `@SelectPackages`, `@IncludeTags` |
| **Spring TestContext / SpringExtension** | Tạo/cached ApplicationContext, inject bean, quản lý integration với Spring | `@SpringBootTest`, `@ActiveProfiles`, `@Sql` |
| **Testcontainers JUnit Jupiter extension** | Khởi động/dừng container theo lifecycle test khi dùng `@Testcontainers` và `@Container` | PostgreSQL/Kafka chạy trong test |
| **Gradle/Maven** | Tạo classpath, chọn test task/phase, truyền filter, xuất report và trả exit code | `./gradlew integrationTest`; `mvn verify` |

Đường chạy điển hình:

```mermaid
flowchart TB
    Entry["IDE / Gradle / Maven / CI"] --> Launcher["JUnit Platform Launcher"]
    Launcher --> Filters["Discovery + selectors + tag filters"]
    Filters --> Jupiter["Jupiter TestEngine"]
    Filters --> Other["Engine khác nếu được cài"]
    Jupiter --> Lifecycle["JUnit lifecycle<br/>@BeforeEach, @Test, @AfterEach"]
    Lifecycle --> Extensions["SpringExtension + TestcontainersExtension"]
    Extensions --> App["Spring ApplicationContext<br/>Controller → Service → Repository"]
    App --> Pg[("PostgreSQL Testcontainer")]
    Extensions --> Broker[("Kafka / HTTP stub nếu trong scope")]
    Jupiter --> Result["Test result + report"]
    Result --> Entry
```

JUnit Platform **không tự biết** một test có cần Docker hay không. Một lớp được gắn tag `integration` chỉ là metadata; để kiểm thử database thật, mã test vẫn phải khởi động database/adapter và đưa request đi qua ranh giới cần chứng minh.

### Discovery khác execution

**Discovery** quyết định test nào thuộc tập sẽ chạy: class/package, tên, engine, tag, file pattern và bộ lọc của build tool. **Execution** là việc khởi động lifecycle, gọi test method và tổng hợp kết quả. Một test bị loại bởi filter sẽ không tạo kết quả pass/fail vì **nó chưa chạy**.

Đây là lý do khi CI báo “BUILD SUCCESSFUL” nhưng không thấy bất kỳ test database nào, ta cần kiểm tra **số test được phát hiện, tag, tên class và task/phase** trước khi kết luận mã ứng dụng đúng.

## 3. Quy ước thư mục, tên lớp và tag

Có hai cách tổ chức thường dùng; lựa chọn nhất quán quan trọng hơn chọn một khuôn mẫu duy nhất.

### Cách A — chung `src/test/java`, tách bằng JUnit tag

```text
src/
  main/java/com/example/learning/...
  test/java/com/example/learning/
    enrollment/
      EnrollmentServiceTest.java
      EnrollmentControllerWebTest.java
      EnrollmentApiIntegrationTest.java
    messaging/
      EnrollmentPublisherIntegrationTest.java
      AccessConsumerIntegrationTest.java
  test/resources/
    application-test.yml
    db/testdata/...
```

Các lớp unit test và integration test cùng được biên dịch từ `test` source set; khi thực thi, Gradle/JUnit lọc bằng tag. Ví dụ:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
@Tag("database")
class EnrollmentRepositoryIntegrationTest {

    @Test
    void uniqueConstraintRejectsDuplicateEnrollment() {
        // Khởi tạo DB thật và kiểm tra ràng buộc thật ở test hoàn chỉnh.
    }
}
```

Tên `IntegrationTest` kết thúc bằng `Test` nên phù hợp với nhiều bộ lọc class mặc định. Tag `integration` là dấu hiệu chọn bộ test; tag `database` cho phép lọc nhỏ hơn theo dependency. Quy ước nên được tập trung trong project để không xuất hiện lớp tích hợp **quên gắn tag**.

**Ưu điểm:** ít cấu hình build, dễ dùng `MockMvc`/Spring test và chia sẻ dependency test. **Hạn chế:** toàn bộ integration test vẫn được biên dịch khi biên dịch test chung; tách công đoạn **chạy** nhưng không tách classpath hoặc source compilation.

### Cách B — source set hoặc test suite riêng

```text
src/
  main/java/...
  test/java/...              # Unit và web slice tests
  integrationTest/java/...   # API-to-DB, messaging, external HTTP
  integrationTest/resources/
    application-test.yml
    db/testdata/...
```

Gradle có thể cấu hình thêm source set hoặc sử dụng JVM Test Suite plugin; các dự án Maven có thể dùng conventions của Surefire/Failsafe hoặc thêm test source root nếu cần. Cách này giúp phân biệt nguồn code và classpath, nhưng yêu cầu quản lý dependencies, resource và task/phase rõ ràng. **Không** tạo thư mục mới rồi nghĩ build tự phát hiện và chạy nó.

### Nên gắn những tag nào?

| Tag | Ý nghĩa đề xuất | Lưu ý |
| --- | --- | --- |
| `integration` | Bài test đi qua ít nhất một ranh giới giữa các thành phần thực | Không chỉ vì class extends hoặc dùng `@SpringBootTest` |
| `database` | Có SQL/JPA/JDBC với database thật | Không áp dụng cho test mock repository |
| `messaging` | Đi qua broker, serializer/listener hoặc publisher thật | Gọi `consumer.handle` trực tiếp chưa đủ |
| `external-http` | Chạy HTTP client thật với server stub/sandbox | Có thể dùng WireMock |
| `slow` | Nhóm có chi phí lớn, chỉ chạy theo lịch/cổng kiểm tra cụ thể | Tránh dùng thay thế cho mô tả phạm vi |

Không nên gắn hàng chục tag khó duy trì. Một quy tắc thực tế là **tag mục đích cấp cao** (`integration`) cùng **tag dependency rủi ro chính** (`database` hoặc `messaging`) khi cần lọc.

### Gom tag bằng annotation tự định nghĩa

Nếu nhiều lớp cùng khai báo `@Tag("integration")`, có thể tạo annotation của dự án:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.junit.jupiter.api.Tag;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
public @interface IntegrationTestTag {}
```

Sau đó gắn `@IntegrationTestTag` lên test class. JUnit Jupiter hỗ trợ những annotation meta như `@Tag`. Annotation này chỉ đóng gói metadata; nó **không tự khởi động Spring hay Testcontainers**. Tránh đặt tên `@IntegrationTest` nếu trong dự án đã tồn tại annotation cùng tên với hành vi khác.

## 4. Test lifecycle trong Jupiter: thiết lập dữ liệu ở thời điểm phù hợp

JUnit Jupiter cung cấp các hook:

| Hook | Khi nào chạy? | Nên dùng cho |
| --- | --- | --- |
| `@BeforeAll` | Một lần trước các test method của lớp | Chuẩn bị tài nguyên test cấp lớp, kiểm tra điều kiện nền |
| `@BeforeEach` | Trước từng lần thực thi test method | Tạo learner/course fixture với ID riêng |
| `@Test` | Hành động và assertion của kịch bản | Gọi API, truy vấn DB, quan sát event |
| `@AfterEach` | Sau từng test method | Reset stub, cleanup dữ liệu theo ID nếu cần |
| `@AfterAll` | Sau các test method của lớp | Giải phóng tài nguyên tự quản lý |
| `@TestInstance(PER_CLASS)` | Một test instance dùng chung cho toàn lớp | Cho phép `@BeforeAll` không static và chia sẻ state có chủ đích |
| `@Nested` | Nhóm tình huống con bằng lớp lồng nhau | Phân chia các trường hợp thành công và bị từ chối |

Theo mặc định, Jupiter tạo **test instance mới cho mỗi test method** (`PER_METHOD`). Điều này giúp tránh chia sẻ field thay đổi giữa test. Nếu chuyển sang `PER_CLASS`, các trường như `learnerId` hoặc bộ đếm có thể tồn tại từ bài trước sang bài sau; phải chủ động reset và cân nhắc thread safety nếu chạy song song.

### Container và fixture có vòng đời khác nhau

Với JUnit Jupiter extension của Testcontainers:

```java
@Testcontainers
class ExampleDatabaseIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @BeforeEach
    void createFixture() {
        // Mỗi test tạo dữ liệu riêng sau khi container đã khởi động.
    }
}
```

Container `static` thường được quản lý ở cấp **test class**; container không static ở cấp **test method** trong cơ chế extension tương ứng. Với bài test nhiều method, dùng một container cấp lớp và fixture riêng theo method thường giúp cân bằng tốc độ với tính độc lập. Không nên phụ thuộc thứ tự chạy method để chuẩn bị dữ liệu.

Khi kết hợp với **Spring TestContext cache**, chú ý một vấn đề: Spring có thể tái sử dụng application context giữa các test class trong khi `@Container` tĩnh ở class trước đã dừng. Context được cache có thể giữ datasource trỏ đến container cũ. Cần thiết kế lifecycle container và cache context nhất quán, chẳng hạn chọn context riêng cho những class có container riêng hoặc quản lý container dùng chung với vòng đời phù hợp; không nên vội thêm `@DirtiesContext` cho mọi test vì làm CI chậm.

### Tránh kiểm thử theo thứ tự

```java
// Anti-pattern nếu hai test dựa vào nhau:
@Test void firstCreatesEnrollment() { /* ... */ }
@Test void secondReadsEnrollmentCreatedByFirst() { /* ... */ }
```

JUnit không nên được dùng như một workflow engine mà mỗi test để lại state cho test tiếp theo. Nếu cần kiểm tra quy trình “tạo rồi truy vấn”, hãy đặt toàn bộ kịch bản vào **một test method** hoặc tạo fixture tại `@BeforeEach`. `@TestMethodOrder` có trường hợp sử dụng chính đáng cho một bài kiểm tra quy trình rất đặc biệt, nhưng không nên là cách sửa lỗi fixture phụ thuộc nhau.

## 5. Ví dụ end-to-end theo phạm vi API-to-PostgreSQL

Ví dụ sau giả định ứng dụng Spring Boot có:

- REST endpoint `POST /api/enrollments` nhận `learnerId` và `courseId`;
- service tạo enrollment trạng thái `ACTIVE`; request thành công trả `201`;
- yêu cầu ghi danh lặp theo cùng cặp ID bị từ chối với `409`;
- PostgreSQL có bảng `learners(id, email)`, `courses(id, code, status)`, `enrollments(id, learner_id, course_id, status)`;
- migration đã tạo bảng và unique constraint `(learner_id, course_id)`.

Các endpoint, schema và mã trạng thái được dùng để **minh họa cách tổ chức test**, không áp đặt cho ứng dụng thực tế. Cần điều chỉnh fixture, authorization và dependency theo dự án.

### 5.1. Lớp integration test hoàn chỉnh theo mẫu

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
class EnrollmentApiIntegrationTest {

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
    void createIndependentFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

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
    void postCreatesActiveEnrollmentInPostgres() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        String storedStatus = jdbc.queryForObject(
            """
            SELECT status FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            String.class, learnerId, courseId
        );
        assertThat(storedStatus).isEqualTo("ACTIVE");
    }

    @Test
    void duplicateIsRejectedWithoutCreatingSecondRow() throws Exception {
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
            Integer.class, learnerId, courseId
        );
        assertThat(rows).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

Test này sử dụng Spring TestContext, `MockMvc`, PostgreSQL Testcontainers và dữ liệu được kiểm tra qua JDBC thật. Khi build dùng `includeTags("integration")`, JUnit Platform sẽ chọn test class. Khi build dùng `excludeTags("integration")`, class này bị loại khỏi lần chạy test nhanh.

**Giới hạn của mẫu:** nó không tự dựng endpoint/service/migration, và `MockMvc` không mở HTTP socket. Nếu Spring Security bảo vệ API, cần xác thực test đúng cách để request đi qua filter. Nếu cần chứng minh outbox và event, bổ sung assertion dữ liệu outbox và test Kafka thật ở phạm vi riêng; không kết luận “Kafka nhận event” chỉ vì database có một dòng outbox.

### 5.2. Vị trí fixture và transaction trong vòng đời

- Fixture `@BeforeEach` tạo ID riêng để test có thể chạy không phụ thuộc thứ tự.
- Hành động `mvc.perform(...)` đi qua REST adapter trong tiến trình, service, repository và PostgreSQL.
- Assertion đọc trạng thái database sau request, không dựa vào việc `verify(mock)` được gọi.
- Test class **không** đặt `@Transactional` chỉ để rollback mọi thay đổi: với `MockMvc` chạy cùng thread, transaction của test có thể bao luôn request và khiến assertion về commit trở thành “xanh giả”.

Nếu test dùng HTTP server thật với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request thường chạy thread khác và transaction của test không tự rollback được dữ liệu do server đã commit. Dùng DB test riêng, ID riêng và cleanup có kiểm soát.

### 5.3. Phân biệt phạm vi từ tên test và annotation

`@SpringBootTest` chỉ nói rằng Spring application context được tạo, **không đủ chứng minh tích hợp database**. Nếu repository bị mock, test không chạy SQL thật. Ngược lại, `@DataJpaTest` với PostgreSQL thật có thể xác minh JPA mapping/constraint, nhưng không chứng minh HTTP request mapping.

Hãy viết tên test phản ánh cả **kích thích** lẫn **bằng chứng**: ví dụ `postCreatesActiveEnrollmentInPostgres`, `duplicateIsRejectedWithoutCreatingSecondRow`. Những tên kiểu `testIntegrationWorks` rất khó đọc và không giúp điều tra lỗi.

## 6. Dùng `@ParameterizedTest` và `@Nested` mà vẫn giữ test độc lập

Integration test thường có nhiều dữ liệu không hợp lệ nhưng cùng một dạng assertion. JUnit Jupiter hỗ trợ parameterized test để diễn đạt chúng rõ ràng.

```java
@ParameterizedTest(name = "[{index}] invalid body: {0}")
@ValueSource(strings = {
    "{",
    "{\"learnerId\":\"not-a-uuid\",\"courseId\":\"22222222-2222-4222-8222-222222222222\"}",
    "{\"learnerId\":null,\"courseId\":null}"
})
void invalidRequestDoesNotCreateEnrollment(String body) throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());
}
```

Mẫu này giả định DTO có validation cho null và security cho phép request đến MVC; nếu không, assertion `400` phải điều chỉnh theo contract. Test cần bổ sung kiểm tra **không có side effect** khi phạm vi yêu cầu, chẳng hạn query theo ID/correlation ID cụ thể. Mỗi bộ dữ liệu của `@ParameterizedTest` là một lần chạy riêng, nên fixture phải được thiết kế tương ứng.

`@Nested` có thể nhóm các trường hợp cùng ngữ cảnh:

```java
@Nested
class WhenCourseIsClosed {
    @Test
    void rejectsEnrollment() {
        // Tạo fixture CLOSED riêng rồi kiểm tra kết quả.
    }
}
```

Tránh dùng shared mutable state giữa nested test hoặc dựa vào việc test này chạy trước test khác. Một nhóm test rõ chủ đề giúp đọc report và xác định phần nào của contract bị hỏng.

## 7. Gradle: hai task, chung nguồn test, lọc bằng tag

Với Java Gradle project dùng `src/test/java`, có thể định nghĩa task `test` cho bộ kiểm thử nhanh và task `integrationTest` cho test có tag `integration`. Ví dụ dưới dùng **Gradle Kotlin DSL** (`build.gradle.kts`):

```kotlin
plugins {
    java
}

dependencies {
    // Ví dụ dùng dependency versions được Spring Boot/BOM quản lý.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

val integrationTest by tasks.registering(Test::class) {
    description = "Runs JUnit Platform tests tagged integration"
    group = "verification"

    // Dùng chung test source set: chỉ thay đổi nhóm được thực thi.
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
    }

    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTest)
}
```

Các tọa độ dependency không kèm version chỉ đúng khi project đã import BOM/dependency management phù hợp; một project Gradle thuần phải khai báo version hoặc platform. Spring Boot/JUnit/Testcontainers phải được quản lý cùng một ma trận phiên bản tương thích. Nếu dùng Gradle cũ hoặc cấu trúc plugin khác, cần điều chỉnh DSL.

### Lệnh thực thi và ý nghĩa

```bash
./gradlew test
./gradlew integrationTest
./gradlew check

# Chạy riêng lớp được build task chọn (theo quy tắc lọc đang áp dụng):
./gradlew integrationTest --tests "*EnrollmentApiIntegrationTest"
```

| Lệnh | Bộ test chạy theo cấu hình ví dụ | Ý nghĩa |
| --- | --- | --- |
| `./gradlew test` | Test không có tag `integration` | Phản hồi nhanh |
| `./gradlew integrationTest` | Test có tag `integration` | API-to-DB, messaging, HTTP integration |
| `./gradlew check` | Các verification task, gồm `test` và `integrationTest` khi được nối dependency | Cổng kiểm tra đầy đủ trước merge |
| `./gradlew integrationTest --tests "...` | Một phần của integration test được phép bởi cả tên và tag | Điều tra test cụ thể |

**Hai chi tiết dễ nhầm:**

1. `shouldRunAfter` chỉ ảnh hưởng **thứ tự khi hai task đều được lên lịch**; nó không tự đưa `integrationTest` vào `check`. Dòng `dependsOn` làm điều đó.
2. Tag filtering và tên lớp đều tham gia lựa chọn: nếu một integration test quên `@Tag("integration")`, nó có thể chạy nhầm dưới `test`; nếu test nằm ngoài source set hoặc bị filter class loại bỏ, không task nào chạy nó.

Trong một dự án chỉ muốn chạy integration test ban đêm, có thể **không nối** task này vào `check` và cấu hình CI riêng. Nhưng khi đó phải có một job/required check rõ ràng để test không bị bỏ sót trước phát hành.

### Khi nào cần source set riêng?

Nếu integration test dùng thư viện nặng hoặc resource riêng, dùng `src/integrationTest/java` và `src/integrationTest/resources`, cấu hình source set/JVM Test Suite để Gradle tạo compile/runtime classpath tương ứng. Lúc này test không chỉ tách lúc chạy mà còn tách nơi đặt source và dependency.

Một cấu trúc chuẩn cần bảo đảm:

- Integration test có quyền sử dụng code của `main`, JUnit Jupiter, Spring Test và Testcontainers.
- Test task trỏ tới **đúng** `testClassesDirs` và `classpath`.
- Resource như `application-test.yml`, script `@Sql`, JSON mapping có trên runtime classpath.
- `check` hoặc pipeline CI thực sự gọi task integration.

Không tạo source set rồi tiếp tục trỏ test task tới `sourceSets.test` nếu mục tiêu là chạy code từ `sourceSets.integrationTest`. Nếu dùng Gradle JVM Test Suite, tuân theo DSL và plugin/version của dự án; không cấu hình song song cả hai cơ chế rồi chạy trùng lớp.

## 8. Maven: dùng Surefire và Failsafe theo đúng pha build

Với Maven, cách phổ biến là đặt unit test tên `*Test.java` và integration test tên `*IT.java` trong `src/test/java`. Hai plugin có vai trò khác nhau:

- **Maven Surefire** chạy test tại pha `test`.
- **Maven Failsafe** chạy integration test ở pha `integration-test` và xác minh kết quả ở pha `verify`.

Ví dụ cấu hình các pattern cơ bản:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <excludes>
          <exclude>**/*IT.java</exclude>
        </excludes>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <includes>
          <include>**/*IT.java</include>
        </includes>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Plugin versions phải được pin hoặc quản lý trong parent/pluginManagement tương thích JUnit Platform; đoạn XML trên nhấn mạnh **cách phân loại**. Dự án có cấu hình chọn tag thay vì suffix cũng hợp lệ, nhưng không nên phối hợp các filter mâu thuẫn khiến test bị loại hoặc chạy trùng.

```bash
mvn test
mvn verify
```

Ở cấu hình này:

- `mvn test` chạy bộ Surefire, thường là unit test và test nhẹ theo pattern.
- `mvn verify` chạy các pha trước đó, bao gồm `test`, `integration-test` và bước `verify` của Failsafe.
- Failsafe thường trì hoãn việc kết luận build thất bại của integration test tới goal `verify`, cho phép các bước hậu xử lý theo lifecycle chạy. Để nhận verdict đầy đủ, dùng `mvn verify`.

**Lưu ý về tên:** mẫu Gradle ở mục trước dùng `EnrollmentApiIntegrationTest` với tag; nếu áp dụng Maven Failsafe theo suffix, có thể đặt tên class `EnrollmentApiIT` hoặc sửa includes cho phù hợp. Không tự suy luận rằng một test có tag `integration` sẽ được Failsafe chạy nếu plugin đang chỉ chọn `**/*IT.java`.

### Chọn một chính sách dễ kiểm chứng

| Dự án | Chính sách chính | Dấu hiệu có thể xác minh |
| --- | --- | --- |
| Gradle, chung source set | `@Tag("integration")` + task filter | Báo cáo `integrationTest` chứa đúng số test tagged |
| Gradle, source set riêng | `src/integrationTest` + task/suite riêng | Compile và execute đúng test output |
| Maven convention | `*IT.java` + Failsafe | `mvn verify` chạy integration test; Surefire không chạy trùng |
| Nhiều nhánh test | Tag bổ sung `database`/`messaging` + pipeline rõ ràng | Mỗi job báo đúng test count và dependency được dùng |

## 9. JUnit Platform Suite: khi nào cần và khi nào không?

Nếu muốn đóng gói một bộ test theo package/tag thành một entry point có tên riêng, có thể dùng JUnit Platform Suite API:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.learning.integration")
@IncludeTags("integration")
public class IntegrationTestSuite {
}
```

Để chạy suite bằng JUnit Platform cần các dependency suite tương ứng (ví dụ `org.junit.platform:junit-platform-suite` với version cùng dòng JUnit được quản lý). Suite lựa chọn test nằm trong package/tag được khai báo; nó không làm những test đó tự kết nối database.

**Cẩn trọng chạy trùng:** nếu build đã khám phá trực tiếp các test class và đồng thời chạy cả suite class cũng chọn chúng, một bài test có thể được thực thi hai lần. Khi dùng suite làm entry point, cần cấu hình build/IDE để **chọn suite hoặc chọn các lớp thành viên** có chủ ý. Với Gradle filtering đơn giản bằng tag, đa số dự án **không cần** viết suite class.

JUnit Platform cũng hỗ trợ selectors/class/package và filters ở Launcher API. Chúng phù hợp cho tooling đặc biệt; với ứng dụng thông thường, cấu hình task build/tag là điểm khởi đầu dễ bảo trì hơn.

## 10. Tổ chức test theo ranh giới tích hợp và thời gian chạy

Không nên gộp toàn bộ bộ test có container vào một lớp khổng lồ. Hãy chia theo câu hỏi mà một thất bại cần trả lời:

| Nhóm | Điểm vào và phần chạy thật | Oracle (bằng chứng) | Phụ thuộc |
| --- | --- | --- | --- |
| Web slice | `MockMvc` → controller; service mock có chủ đích | HTTP status, JSON, validation, gọi/không gọi service | Spring MVC |
| Persistence IT | Repository/JDBC → PostgreSQL | Mapping, constraint, migration | PostgreSQL Testcontainers |
| API-to-DB IT | `MockMvc` → service → repository → DB | Response và dữ liệu sau commit | Spring context + PostgreSQL |
| Publisher IT | Outbox → publisher → Kafka | Event topic/key/schema, retry | PostgreSQL + Kafka |
| Consumer IT | Test producer → Kafka → listener → service | DB effect, idempotency, DLQ | Kafka + DB/HTTP stub theo scope |
| Outbound HTTP IT | Client adapter → HTTP stub server | URL, headers, request/response, timeout | WireMock/MockWebServer |
| Smoke end-to-end | HTTP client → service triển khai và phụ thuộc | Hành trình nghiệp vụ quan trọng | Staging/sandbox |

Ví dụ tên và tag:

```java
@Tag("integration")
@Tag("messaging")
class EnrollmentPublisherIntegrationTest {
    // Ghi outbox fixture, chạy publisher thật, nhận record qua Kafka.
}
```

**Ranh giới nào đang được kiểm tra sẽ quyết định mock đặt ở đâu.** Nếu test nhằm chứng minh Kafka nhận message, không mock producer/broker. Nếu test chỉ nhằm chứng minh ánh xạ HTTP error, có thể mock service và không cần Docker.

### Kịch bản bất đồng bộ

Với publisher/consumer, không nên lấy `Thread.sleep(2000)` làm oracle. Có thể dùng Awaitility trong test integration:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(enrollmentQueries.countProcessed(eventId))
            .isEqualTo(1)
    );
```

Đoạn code là mẫu assertion, cần dependency Awaitility, `Duration` và query method phù hợp. Mục tiêu là đợi **điều kiện có thể quan sát được** rồi fail với timeout rõ, không phụ thuộc tốc độ máy CI. Nếu kiểm tra **không** có side effect, phải có tín hiệu xử lý hoàn tất (ack/DLQ/status) trước khi kết luận sự vắng mặt là đúng.

## 11. Parallel execution: tăng tốc nhưng không làm mất isolation

JUnit Jupiter có cơ chế chạy song song, thường phải bật theo cấu hình; không nên mặc định mọi test trong dự án luôn chạy tuần tự hoặc luôn được parallelize. Với integration test, race condition giữa các test thường đến từ **tài nguyên chung**, không phải thuật toán nghiệp vụ.

Ví dụ file `src/test/resources/junit-platform.properties`:

```properties
# Một điểm bắt đầu an toàn cho test có DB, topic và container dùng chung.
junit.jupiter.execution.parallel.enabled=false
```

Khi đã cô lập fixture và hạ tầng, có thể đánh giá tăng parallelism. Với những resource có danh tính cố định trong cùng JVM, JUnit Jupiter có `@ResourceLock`:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(value = "shared-enrollment-topic",
              mode = ResourceAccessMode.READ_WRITE)
class EnrollmentMessagingIntegrationTest {
    // Các test bên trong JVM tôn trọng cùng resource lock.
}
```

**Giới hạn:** `@ResourceLock` giúp điều phối test do Jupiter quản lý trong cùng quá trình thực thi phù hợp, **không khóa tài nguyên giữa hai JVM fork, hai Gradle worker hay hai máy CI**. Nếu hai pipeline cùng dùng một DB/topic bên ngoài, phải cô lập bằng database/schema, topic/consumer group hoặc namespace riêng.

### Những tài nguyên cần tách theo test

- **PostgreSQL:** UUID riêng, schema/database/container riêng khi cần; tránh `TRUNCATE` bảng chung giữa các test song song.
- **Kafka:** event ID, correlation ID, topic hoặc consumer group ID phù hợp; tránh một consumer thử nghiệm nhận nhầm record của test khác.
- **HTTP stub:** reset mappings và recorded requests cho từng test; không phụ thuộc thứ tự test.
- **Clock và feature flag:** kiểm soát theo kịch bản; không để một test sửa global state rồi quên hoàn nguyên.
- **Spring context:** tái sử dụng khi cấu hình tương thích; tránh mutable singleton/shared bean mang dữ liệu từ test trước.

Một test nên chạy đúng khi **chạy một mình, chạy trong cả suite và chạy lại**. Nếu kết quả thay đổi theo thứ tự, hãy sửa fixture hoặc resource ownership trước khi dùng `@TestMethodOrder` hay tăng timeout.

## 12. Spring TestContext, container và transaction trong báo cáo lỗi

### Context cache

Spring TestContext thường cache ApplicationContext để tăng tốc. Hai test class có cấu hình context tương đương có thể tái sử dụng bean và datasource. Tuy nhiên, nếu một class dùng PostgreSQL container với lifecycle kết thúc sớm và một class khác dùng lại context, kết nối có thể hỏng.

**Cách xử lý:** định nghĩa rõ container sở hữu theo class, theo nhóm class hay theo toàn bộ JVM; thiết kế cache context tương ứng. Chỉ dùng `@DirtiesContext` khi thực sự cần tái tạo context do trạng thái/cấu hình đã bị thay đổi, không dùng như biện pháp thay thế quản lý fixture.

### Transaction của test và application

`@Transactional` trên test có thể khiến repository slice test tự rollback dữ liệu sau mỗi method, điều này phù hợp nếu mục tiêu là kiểm tra SQL/JPA mapping trong một transaction. Nhưng nếu mục tiêu là **API đã commit enrollment và outbox**, transaction bao ngoài test có thể làm mờ ranh giới commit.

Với `MockMvc` đồng bộ, transaction của test có thể ảnh hưởng transaction của service. Với HTTP server chạy thread khác, rollback test không nhất thiết xóa dữ liệu server đã commit. Vì vậy:

1. Fixture phải có transaction/commit rõ ràng.
2. Test nên kích hoạt entry point cần kiểm chứng.
3. Assertion về dữ liệu bền vững thực hiện sau khi request/transaction nghiệp vụ hoàn tất, qua kết nối quan sát phù hợp.
4. Nhánh lỗi ghi outbox cần kiểm tra rollback **cả** enrollment và event.

### Lỗi khi CI thiếu Docker

Testcontainers cần Docker hoặc runtime tương thích. Nếu container không khởi động, đó là lỗi môi trường thực thi test, khác với việc nghiệp vụ đã thất bại assertion. Báo cáo cần giữ exception gốc và log container; không bỏ qua hàng loạt integration test rồi coi pipeline xanh là bằng chứng tích hợp thành công.

## 13. Báo cáo, bộ lọc và bằng chứng test thật sự đã chạy

Khi cấu hình đúng, JUnit Platform trả về kết quả cho build tool. Gradle và Maven có thể sinh báo cáo XML/HTML để CI hiển thị. Các đường dẫn thường gặp:

```text
Gradle:
  build/test-results/test/
  build/reports/tests/test/
  build/test-results/integrationTest/
  build/reports/tests/integrationTest/

Maven:
  target/surefire-reports/
  target/failsafe-reports/
```

Đây là các **đường dẫn thông dụng**, có thể thay đổi theo cấu hình build; cần kiểm tra artifact thực tế của project. Trong pipeline, nên lưu test XML cùng log quan trọng khi thất bại để người review biết test nào đã được chạy.

Một báo cáo đáng tin cần trả lời:

- Có bao nhiêu test được **phát hiện** và bao nhiêu test được **thực thi** trong task/phase integration?
- Test bị **skipped**, **disabled** hay **filtered out**? Nguyên nhân là gì?
- Bài test integration có kết nối đúng PostgreSQL/Kafka/HTTP stub hay vô tình dùng mock/in-memory DB?
- Fail xảy ra khi **container startup**, **Spring context initialization**, **fixture setup**, **hành động nghiệp vụ** hay **assertion**?
- Test có pass khi chạy độc lập và lặp lại hay chỉ pass khi chạy theo thứ tự hiện tại?

### Không làm mất tín hiệu lỗi

Tránh cấu hình `ignoreFailures = true` trong task kiểm tra bắt buộc hoặc `-Dmaven.test.failure.ignore=true` trên pipeline được dùng làm cổng chất lượng. Có thể dùng trong job khảo sát riêng nếu được ghi rõ, nhưng required check phải phản ánh thất bại của integration test.

Một cách giảm lỗi khó chẩn đoán là đưa vào assertion tên entity/event ID cụ thể và thu container logs/stack trace từ setup khi fail. Không đưa password, token, secret hoặc dữ liệu người dùng thật vào log.

## 14. Một kế hoạch CI minh họa

```mermaid
flowchart TD
    Change["Push / Pull Request"] --> Compile["Compile + static checks"]
    Compile --> Unit["JUnit task: test<br/>exclude integration"]
    Unit --> Integration["JUnit task: integrationTest<br/>include integration"]
    Integration --> Db["PostgreSQL + migration"]
    Integration --> Msg["Kafka Testcontainers"]
    Integration --> Http["HTTP stub"]
    Db --> Reports["Reports + logs + test counts"]
    Msg --> Reports
    Http --> Reports
    Reports --> Gate{"Required checks pass?"}
    Gate -->|Có| Ready["Sẵn sàng review / merge theo quy trình"]
    Gate -->|Không| Fix["Điều tra test và môi trường"]
```

**Đề xuất thực tế:** unit test nhanh chạy trên mọi commit; integration test thuộc ranh giới quan trọng chạy trên PR và trước merge; smoke end-to-end chạy ở staging sau khi triển khai. Nếu số lượng integration test lớn, chia task/job theo tag `database`, `messaging` và `external-http`, nhưng luôn có cổng tổng hợp bảo đảm không bỏ sót nhóm bắt buộc.

Khi tách job theo tag, đừng mặc định nhiều tag trong cùng bộ lọc có nghĩa logic AND. Hãy kiểm tra cú pháp biểu thức tag và semantics của build tool. Chẳng hạn JUnit Platform có biểu thức tag để chọn `integration` kết hợp `database`; đơn thuần truyền nhiều tag vào một bộ lọc có thể mang ý nghĩa **chấp nhận một trong các tag**, tùy API cấu hình.

## 15. Các lỗi cấu hình và tổ chức thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Task `integrationTest` báo success nhưng chạy 0 test | Tag không khớp, task trỏ sai source set, test không được discover | Kiểm tra test count, filter và `testClassesDirs` |
| Integration test chạy trong `test` nhanh | Quên `@Tag("integration")` hoặc cấu hình exclude sai | Chuẩn hóa tag/annotation, thêm kiểm tra lớp |
| Một bài test chạy hai lần | Suite class và direct discovery cùng được chạy; task overlap | Chọn một cơ chế selection, tránh suite bị khám phá trùng |
| IDE xanh, CI không chạy lớp `*IT` | Khác convention Surefire/Failsafe hoặc class pattern | Đối chiếu pattern và lệnh `mvn verify` |
| Chạy Gradle `check` nhưng không thấy integration | Chỉ dùng `shouldRunAfter`, chưa `dependsOn` | Kết nối verification task hoặc CI job rõ ràng |
| Spring context lỗi khi sang class khác | Cache context trỏ vào container đã dừng | Thống nhất lifecycle container và cache |
| DB test xanh khi dùng H2 nhưng deploy lỗi | Test không dùng cùng loại database/schema | PostgreSQL Testcontainers + migration thật |
| Integration test xanh nhưng Kafka không có event | Mock publisher, không có broker thật | Chạy publisher/consumer qua Kafka container |
| Kết quả thay đổi khi chạy song song | Trùng fixture/topic/group, shared mutable state | UUID riêng, resource isolation, lock phù hợp |
| Test pass chỉ khi chạy sau lớp khác | Fixture phụ thuộc thứ tự hoặc dữ liệu cũ | Tạo Given độc lập ở mỗi test |
| CI treo khi chờ event | Sleep hoặc retry không timeout | Đợi điều kiện với timeout và log |
| Báo cáo không có nguyên nhân startup | Chỉ lưu assertion log, bỏ log container | Thu log Docker/Testcontainers và Spring |

## 16. Bài thực hành: thiết kế bộ JUnit Platform cho nền tảng học tập

Một nhóm đang có các lớp:

```text
EnrollmentDomainTest
EnrollmentControllerWebTest
EnrollmentRepositoryIntegrationTest
EnrollmentApiIntegrationTest
OutboxPublisherIntegrationTest
AccessConsumerIntegrationTest
PartnerAccessHttpIntegrationTest
```

CI đang chạy duy nhất `./gradlew test`. Nhóm phát hiện PostgreSQL migration sai nhưng không có test đỏ; sau đó thêm task integration nhưng test Kafka bị chạy hai lần và các bài test dùng chung topic gây lỗi ngẫu nhiên.

### Yêu cầu

Hãy xác định **tag, entry point, dependency thực, task/build command và oracle** cho các test.

| Test | Tag phù hợp | Ranh giới và oracle | Task |
| --- | --- | --- | --- |
| `EnrollmentDomainTest` | Không cần `integration` | Quy tắc domain thuần, không cần container | `test` |
| `EnrollmentControllerWebTest` | Có thể để trong bộ nhanh nếu service mock | JSON/validation/error mapping của MVC | `test` |
| `EnrollmentRepositoryIntegrationTest` | `integration`, `database` | Repository → PostgreSQL, constraint/migration | `integrationTest` |
| `EnrollmentApiIntegrationTest` | `integration`, `database` | API → service → PostgreSQL; response + DB state | `integrationTest` |
| `OutboxPublisherIntegrationTest` | `integration`, `messaging` | Outbox → Kafka; topic/key/schema | `integrationTest` |
| `AccessConsumerIntegrationTest` | `integration`, `messaging` | Kafka → listener → service; DB effect/idempotency | `integrationTest` |
| `PartnerAccessHttpIntegrationTest` | `integration`, `external-http` | HTTP client thật → stub; headers/error/timeout | `integrationTest` |

**Phương án triển khai:**

1. Chuẩn hóa lớp và tag, chọn chung source set hoặc source set riêng theo nhu cầu dự án.
2. Tạo task `integrationTest` với `useJUnitPlatform` và `includeTags("integration")`; loại cùng tag khỏi task `test`.
3. Gắn task vào required CI check hoặc dùng một job tích hợp bắt buộc; kiểm tra báo cáo số lượng test đã chạy.
4. Dùng PostgreSQL/Kafka Testcontainers và HTTP stub cho đúng ranh giới; không kết luận từ mock.
5. Tạo fixture ID riêng, topic/consumer group riêng khi chạy song song; kiểm soát Spring context/container lifecycle.
6. Chạy thử từng class độc lập, toàn bộ `integrationTest` và chạy lại để phát hiện lỗi phụ thuộc thứ tự.
7. Nếu chọn `@Suite` cho một tập test, tránh đồng thời discovery trực tiếp các lớp đó trong cùng lượt chạy.

### Câu hỏi tự đánh giá

1. JUnit Platform khác JUnit Jupiter ở điểm nào?
2. Vì sao gắn `@Tag("integration")` không tự chứng minh có database thật?
3. Một class có tên `*IT` sẽ được Gradle task dùng tag chọn chạy trong điều kiện nào?
4. `shouldRunAfter` và `dependsOn` khác nhau ra sao?
5. Vì sao với Maven nên dùng `mvn verify` để có kết luận đầy đủ từ Failsafe?
6. Vì sao `@Container static` và Spring TestContext cache cần được phối hợp lifecycle?
7. `@Transactional` trên API integration test có thể khiến assertion về commit sai thế nào?
8. Khi test Kafka bị chạy hai lần, cần kiểm tra suite, tag/filter và resource isolation ra sao?
9. `@ResourceLock` có bảo vệ topic giữa hai CI runner khác nhau không?
10. Những bằng chứng tối thiểu nào cần có để biết integration test thực sự đã chạy trong CI?

## 17. Checklist khi review một bộ integration test

- [ ] Tên class và tag phản ánh đúng ranh giới thực sự được kiểm tra.
- [ ] Build task/phase phát hiện đúng các class và không chạy trùng với suite khác.
- [ ] Có lệnh chạy bộ test nhanh và lệnh chạy bộ test tích hợp rõ ràng.
- [ ] Integration task/phase là cổng kiểm tra bắt buộc ở thời điểm thích hợp.
- [ ] Test có entry point đúng: HTTP/`MockMvc`, service, repository, Kafka hoặc HTTP client theo phạm vi.
- [ ] Những dependency cần chứng minh chạy thật; mock/stub được đặt ngoài ranh giới.
- [ ] Fixture được tạo độc lập theo test method, không phụ thuộc thứ tự.
- [ ] Spring context cache và Testcontainers lifecycle tương thích.
- [ ] Transaction của test không che commit/rollback của ứng dụng.
- [ ] Kafka và các tác vụ bất đồng bộ được đợi bằng điều kiện, có timeout.
- [ ] Cấu hình parallelism và tài nguyên dùng chung có chiến lược cô lập.
- [ ] Báo cáo test count, skips, failures và log setup được lưu trong CI.
- [ ] Bài test có thể chạy độc lập, theo cả suite và chạy lại với kết quả nhất quán.

## 18. Tổng kết

Tổ chức integration test trong JUnit Platform là thiết kế **đường khám phá, lựa chọn, thực thi và báo cáo** phù hợp với những ranh giới cần kiểm chứng. JUnit Jupiter cung cấp test/lifecycle/extension, Spring TestContext dựng ứng dụng và quản lý context, Testcontainers cấp database hoặc broker thật, còn Gradle/Maven đưa chúng vào các task và giai đoạn CI rõ ràng. Chỉ khi test được chọn đúng, dùng fixture độc lập, kiểm tra các tác động đã commit và không chạy trùng hay bỏ sót, kết quả “xanh” mới là bằng chứng có ích rằng API, service, database, messaging và phụ thuộc ngoài đang phối hợp theo hợp đồng.
