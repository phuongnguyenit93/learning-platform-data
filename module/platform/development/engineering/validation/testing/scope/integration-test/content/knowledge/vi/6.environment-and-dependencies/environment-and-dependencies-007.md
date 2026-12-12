# Giữ tương thích cấu hình giữa môi trường kiểm thử và triển khai

## 1. Vì sao integration test xanh nhưng hệ thống triển khai vẫn lỗi?

Một bộ integration test có thể chạy ổn định trên máy lập trình viên nhưng thất bại sau khi triển khai, dù mã nguồn và dữ liệu đầu vào giống nhau. Nguyên nhân nhiều khi nằm ở **lệch cấu hình** (*configuration drift*): môi trường test chạy H2 thay cho PostgreSQL, tự động tạo bảng bằng Hibernate trong khi môi trường triển khai dùng Flyway, vô hiệu hóa Spring Security, thay Kafka bằng một mock hoặc cấu hình transaction khác nhau.

Ví dụ: chức năng ghi danh khóa học vượt qua bài test khi repository lưu vào H2. Lúc triển khai trên PostgreSQL, lệnh SQL dùng kiểu dữ liệu không tương thích hoặc thiếu unique constraint khiến hai yêu cầu đồng thời tạo cùng một ghi danh. Từ góc nhìn CI, test đã “xanh”; thực tế, test chưa đi qua ranh giới hạ tầng đủ giống nơi triển khai để phát hiện lỗi ấy.

**Giữ tương thích cấu hình** là bảo đảm những thuộc tính có thể ảnh hưởng đến kết quả nghiệp vụ, hợp đồng API và tương tác giữa thành phần được thể hiện đúng trong môi trường kiểm thử. Điều này **không** có nghĩa phải sao chép nguyên mọi giá trị của production: địa chỉ máy chủ, mật khẩu, tài khoản, topic hoặc dữ liệu người dùng cần riêng biệt và an toàn.

Bài học nằm trong chương **Môi trường và dependency**, thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` về kiểm thử tích hợp giữa API, service, database, messaging và các phụ thuộc ngoài. Chúng ta dùng JUnit, Spring TestContext, Testcontainers, fixture và kiểm soát transaction để thiết kế các test có giá trị trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cùng cấu hình**, **cùng loại công nghệ** và **tương đương hành vi** ở ranh giới tích hợp.
2. Lập hợp đồng cấu hình cho database, migration, service, messaging và outbound HTTP.
3. Sử dụng Spring profiles và nguồn cấu hình theo cách giảm lệch giữa môi trường test và môi trường triển khai.
4. Dùng PostgreSQL Testcontainers cùng Spring TestContext để kiểm tra schema, transaction và ràng buộc thực.
5. Tổ chức kiểm thử Kafka, HTTP dependency, fixture và CI theo mức độ giống triển khai mà từng assertion cần.
6. Phát hiện các anti-pattern như mock sai ranh giới, tắt security và bỏ migration trong môi trường test.

## 2. “Tương thích” khác với “giống hệt”

Môi trường kiểm thử và môi trường triển khai phục vụ mục đích khác nhau:

- **Kiểm thử** cần dữ liệu tách biệt, lỗi tái hiện được, khởi tạo nhanh, điều kiện đầu vào có thể điều khiển và không tác động tới người dùng thật.
- **Triển khai** cần bảo mật, độ sẵn sàng, hiệu năng, giám sát, sao lưu và tương tác với phụ thuộc thật.

Vì thế, mục tiêu khả thi là **tương đương về những đặc tính ảnh hưởng đến hành vi đang kiểm chứng**, không phải đồng nhất mọi chuỗi cấu hình. Một test unique constraint chỉ cần PostgreSQL có schema/constraint tương ứng; nó không cần endpoint hay mật khẩu production. Một test TLS hoặc load balancer lại cần một môi trường khác, có topology tương ứng với hành vi cần chứng minh.

| Loại cấu hình | Mức tương thích cần bảo vệ | Có thể khác giữa test và deploy? |
| --- | --- | --- |
| DBMS, SQL dialect, kiểu dữ liệu | Cùng engine và hành vi SQL cần kiểm chứng | Có thể khác tên database, hostname, credentials |
| Migration và schema | Cùng chuỗi migration, ràng buộc, index | Dữ liệu ban đầu có thể riêng |
| Transaction, isolation, commit/rollback | Cùng semantics tại nghiệp vụ đang kiểm tra | Có thể khác connection pool size nếu test không đo cạnh tranh của pool |
| REST mapping, validation, security policy | Cùng hợp đồng API và quy tắc truy cập | Principal/test token, hostname và cổng có thể khác |
| Message schema, serializer, key, topic policy | Tương thích giao thức, định dạng, retry, ack | Tên topic/prefix, consumer group, broker URL riêng |
| HTTP client, timeout, retry, TLS | Cùng nhánh xử lý và giới hạn quan trọng | URL trỏ tới HTTP stub hoặc sandbox; secret riêng |
| Feature flags ảnh hưởng nghiệp vụ | Giá trị phải được chọn có chủ ý và được kiểm chứng | Có thể khác giữa các kịch bản test, phải ghi rõ |
| Observability, secrets, log | Bảo đảm quan sát được, không lộ bí mật | Giá trị và đích gửi khác; không sao chép secret production |

### Một ví dụ về độ trung thực phù hợp

Để kiểm thử unique constraint của `enrollments(learner_id, course_id)`, dùng **PostgreSQL Testcontainers** với migration của ứng dụng. Để kiểm thử lỗi HTTP `503` của API cấp quyền, dùng **HTTP client thật** cùng WireMock đóng vai đối tác. Để kiểm tra certificate chain của một gateway sản xuất, WireMock HTTP đơn giản không đủ: cần kiểm tra TLS/CA/proxy ở môi trường được cấu hình tương ứng.

Như vậy, mỗi bài test phải ghi rõ **phụ thuộc nào chạy thật, phụ thuộc nào được mô phỏng và giả định nào còn chưa được kiểm tra**.

## 3. Lập bản đồ ranh giới và nguồn cấu hình

Giả sử ứng dụng cung cấp `POST /api/enrollments`. Service kiểm tra điều kiện ghi danh, lưu enrollment và outbox trong cùng transaction; publisher gửi `EnrollmentCreated` tới Kafka, consumer gọi HTTP API cấp quyền tài liệu học tập.

```mermaid
flowchart LR
    A["REST client"] --> B["Security + MVC<br/>Profiles, port, auth, validation"]
    B --> C["Enrollment service<br/>Feature flags, transaction"]
    C --> D["Repository adapter<br/>JPA/JDBC configuration"]
    D --> E[("PostgreSQL<br/>Driver, schema, migration, constraints")]
    C --> F["Outbox writer"]
    F --> E
    E --> G["Outbox publisher<br/>serializer, retry"]
    G --> H[("Kafka<br/>topic, partitions, acks")]
    H --> I["Consumer<br/>group, deserializer, retry"]
    I --> J["HTTP client adapter<br/>URL, auth, timeout"]
    J --> K["Đối tác/sandbox/stub"]
```

Mỗi đường nối phụ thuộc vào một **hợp đồng cấu hình**. Nếu một hợp đồng chỉ đúng trong môi trường test, test có thể che lỗi khi triển khai. Nếu chỉ dùng kết quả trả về của mock, không thể khẳng định về serialization thực, schema thực hay commit thực.

Hãy bắt đầu bằng một bảng kiểm soát:

| Ranh giới | Cấu hình có thể làm thay đổi hành vi | Test cần bắt lỗi gì? |
| --- | --- | --- |
| HTTP → MVC | `spring.profiles.active`, filter, validation, message converter | JSON sai vẫn qua, HTTP status sai, auth bị bỏ qua |
| Service → database | datasource, dialect, transaction manager, isolation | Không rollback, SQL sai, dữ liệu cạnh tranh bị trùng |
| Migration → database | Flyway/Liquibase enabled, migration path, schema | Bảng/constraint thiếu hoặc schema lệch |
| Publisher → Kafka | bootstrap servers, serializer, acks, topic, key | Không publish, sai payload, không tương thích schema |
| Kafka → consumer | group ID, deserializer, offset, retry, DLQ | Không nhận message, xử lý lặp, poison message làm kẹt |
| Client → HTTP đối tác | base URL, timeout, retry, token, TLS | Gửi sai request, treo vô hạn, diễn giải lỗi sai |

## 4. Quản lý cấu hình Spring Boot để giảm drift

### 4.1. Tách bất biến chung khỏi giá trị phụ thuộc môi trường

Spring Boot có nhiều nguồn cấu hình: tệp `application.yml`, tài liệu theo profile, biến môi trường, system properties và các nguồn cấu hình được nạp thêm. **Thứ tự ưu tiên giữa các nguồn** ảnh hưởng đến giá trị hiệu lực; đừng chỉ đọc một tệp YAML rồi mặc định đó là giá trị mà application context đang dùng.

Một cấu trúc tham khảo:

```text
application.yml           # Hợp đồng chung / mặc định có chủ đích
application-test.yml      # Giá trị riêng cho các bài kiểm thử
application-staging.yml   # Giá trị kết nối staging
application-prod.yml      # Giá trị kết nối production

Environment variables / secret store
                          # Endpoint và credential ở lúc chạy
```

Ví dụ phần cấu hình dùng chung:

```yaml
# application.yml — ví dụ cấu hình ứng dụng, không phải file được tạo bởi bài học
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
    locations: classpath:db/migration

integration:
  access-service:
    base-url: ${ACCESS_API_BASE_URL}
    connect-timeout: 2s
    read-timeout: 5s
```

Hai giá trị `ddl-auto: validate` và `flyway.enabled: true` được giữ chung để cả test lẫn triển khai kiểm tra schema từ migration thay vì tạo schema bằng một cơ chế riêng cho test. Thuộc tính `integration.access-service.*` là **cấu hình ứng dụng tự định nghĩa**, chỉ có tác dụng nếu ứng dụng có `@ConfigurationProperties` hoặc mã đọc tương ứng.

Giá trị chỉ dành cho test nên nằm trong profile test hoặc được cấp từ test harness:

```yaml
# application-test.yml — ví dụ
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true

# Datasource URL, username, password sẽ được Testcontainers cấp
# qua @DynamicPropertySource; không hardcode cổng container.
```

Staging và production dùng biến môi trường hoặc secret manager để cấp thông tin kết nối, ví dụ các thuộc tính Spring Boot chuẩn:

```text
SPRING_DATASOURCE_URL
SPRING_DATASOURCE_USERNAME
SPRING_DATASOURCE_PASSWORD
ACCESS_API_BASE_URL
```

Các biến môi trường chỉ là cách cung cấp giá trị. Chính sách doanh nghiệp có thể dùng Kubernetes Secret, Vault hoặc giải pháp khác. **Không đặt credential production vào source code, repository, fixture hoặc log CI**.

### 4.2. Kiểm tra giá trị hiệu lực, không chỉ nhìn file

Ví dụ sau chứng minh profile test nạp đúng cấu hình Hibernate/Flyway:

```java
@SpringBootTest
@ActiveProfiles("test")
class PersistenceConfigurationIT {
    @Autowired Environment environment;

    @Test
    void usesMigrationManagedSchema() {
        assertThat(environment.getProperty(
            "spring.jpa.hibernate.ddl-auto")).isEqualTo("validate");
        assertThat(environment.getProperty(
            "spring.flyway.enabled", Boolean.class)).isTrue();
    }
}
```

Đây là **assertion cấu hình**, không chứng minh migration đã chạy hoặc constraint thực sự tồn tại. Vì vậy, nó cần đi cùng một bài test dùng database thật. Đồng thời, đừng đưa tất cả cài đặt về cùng giá trị mà không xét nghĩa của chúng: mục tiêu là bảo vệ những thuộc tính có thể thay đổi kết quả nghiệp vụ.

### 4.3. Feature flag phải được kiểm tra có chủ đích

Một flag như `enrollment.allow-waitlist` có thể thay đổi từ “từ chối khóa học đầy” thành “thêm vào hàng chờ”. Nếu test luôn để flag `false` nhưng deployment bật `true`, một nhóm nhánh nghiệp vụ chưa được kiểm chứng.

Nên có test cho những cấu hình được phép và có ý nghĩa với production:

| Trạng thái flag | Hành vi cần chứng minh |
| --- | --- |
| `allow-waitlist=false` | Khóa học hết chỗ trả lỗi theo contract và không tạo enrollment |
| `allow-waitlist=true` | Khóa học hết chỗ ghi danh vào trạng thái chờ theo contract |

Không cần chạy tổ hợp của mọi flag nếu số lượng rất lớn. Ưu tiên các flag làm thay đổi đường đi giữa API, service, database và messaging, đặc biệt các tổ hợp thực sự được triển khai.

## 5. Database: cùng engine và cùng đường migration

### 5.1. Tại sao H2 có thể tạo ra test “xanh giả”?

H2 hữu ích cho một số kiểm thử nhanh, nhưng nó không phải PostgreSQL. Những khác biệt có thể ảnh hưởng tới integration test gồm:

- Dialect SQL, kiểu `UUID`, `JSONB`, enum, array, câu `INSERT ... ON CONFLICT`.
- Constraint, index, collation, so sánh chuỗi, xử lý `NULL` và các trường hợp khóa duy nhất.
- Cách engine thực thi isolation, lock, race condition và deadlock.
- Migration SQL/DDL dùng tính năng PostgreSQL.
- Timestamp/time zone và cách driver ánh xạ kiểu dữ liệu.

Ví dụ cần bảo vệ bất biến không ghi danh trùng:

```sql
ALTER TABLE enrollments
  ADD CONSTRAINT uq_enrollment_learner_course
  UNIQUE (learner_id, course_id);
```

Test chạy H2 và tự tạo schema qua `hibernate.hbm2ddl.auto=create-drop` có thể không chạy migration PostgreSQL, dù assertion về repository vẫn xanh. Khi triển khai, migration thiếu constraint có thể gây dữ liệu trùng khi hai request chạy đồng thời.

**Giải pháp:** cho các bài persistence integration test chạy bằng PostgreSQL Testcontainers và áp dụng cùng nguồn migration mà deployment sử dụng. Có thể kiểm tra migration sạch từ database rỗng; với hệ thống nâng cấp, cần thêm test đường nâng cấp từ schema phiên bản trước.

### 5.2. Những thuộc tính cấu hình database cần cân nhắc

| Thuộc tính | Rủi ro khi test khác deployment | Gợi ý xác minh |
| --- | --- | --- |
| DB engine/version | Khác syntax hoặc kế hoạch thực thi | Pin PostgreSQL container tương thích phiên bản triển khai |
| Migration location/version | Bỏ sót constraint hoặc column mới | Chạy Flyway/Liquibase thực, xác minh schema |
| Hibernate DDL mode | Test tạo schema tự động, deploy không làm vậy | Dùng `validate` và migration trong bài test cần parity |
| Transaction manager | Commit/rollback khác đường production | Kích hoạt service thật, kiểm tra trạng thái sau request |
| Isolation/locking | Test không bắt race condition | Test cạnh tranh với DB thật, kiểm tra bất biến cuối |
| Time zone/collation | So sánh/nhóm dữ liệu khác nhau | Test dữ liệu có múi giờ, dấu tiếng Việt khi nghiệp vụ nhạy cảm |
| Driver/pool | Sai kết nối, timeout, giới hạn pool | Dùng cùng loại JDBC driver; thêm test khi pool/timeout nằm trong scope |
| Quyền DB user | Migration hoặc query chạy được ở test nhưng không có quyền khi deploy | Môi trường staging kiểm tra role/quyền tương ứng; không cấp quyền quá rộng cho app |

Không nhất thiết dựng một pool có kích thước y hệt production trong mọi bài test. Nhưng nếu mục tiêu là phát hiện deadlock, connection exhaustion hoặc timeout, kích thước pool và mức cạnh tranh trở thành cấu hình **thuộc phạm vi kiểm chứng**.

## 6. Thực hành JUnit + Spring TestContext + PostgreSQL Testcontainers

Giả sử ứng dụng dùng Spring Boot, Flyway và PostgreSQL, với các bảng `learners`, `courses`, `enrollments`. Migration ứng dụng đã định nghĩa khóa ngoại và unique constraint `(learner_id, course_id)`. Bài test bên dưới xác minh **engine DB thật, chính sách migration và bất biến lưu trữ**.

Dependencies thường cần có: `spring-boot-starter-test`, `spring-boot-starter-jdbc` hoặc JPA starter, PostgreSQL JDBC driver, Flyway cùng module PostgreSQL tương ứng với phiên bản, `org.testcontainers:junit-jupiter` và `org.testcontainers:postgresql`. Ví dụ dùng `@DynamicPropertySource` nên không bắt buộc `@ServiceConnection`.

```java
import java.sql.Connection;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentDatabaseParityIT {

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
    void actuallyUsesPostgreSQL() {
        String databaseProduct = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );
        assertThat(databaseProduct).isEqualTo("PostgreSQL");
    }

    @Test
    void migrationEnforcesUniqueEnrollmentConstraint() {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        // Fixture đúng schema test, không phụ thuộc bản ghi cũ.
        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");

        jdbc.update(
            """
            INSERT INTO enrollments (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            UUID.randomUUID(), learnerId, courseId);

        assertThatThrownBy(() -> jdbc.update(
            """
            INSERT INTO enrollments (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            UUID.randomUUID(), learnerId, courseId))
            .isInstanceOf(DuplicateKeyException.class);

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);
        assertThat(count).isEqualTo(1);
    }
}
```

**Phạm vi và giả định:** đây là mã mẫu áp dụng khi dự án có schema, migration và dependency tương ứng. Nếu table có các cột bắt buộc khác, fixture phải điền đầy đủ; nếu Spring Security hoặc consumer được khởi động trong application context thì cần cấu hình test phù hợp. Test không khẳng định mọi ràng buộc schema đều đúng: nó chứng minh riêng database engine và unique constraint đã chọn. Để khẳng định Flyway đã áp dụng đúng phiên bản, có thể kiểm tra migration history và schema cụ thể theo hợp đồng.

### Vì sao kết quả test có ý nghĩa?

- `@SpringBootTest` dựng bean thật và dùng Spring TestContext; profile `test` chọn cấu hình được kiểm chứng.
- `PostgreSQLContainer` khởi động PostgreSQL thực; `@DynamicPropertySource` đưa URL, user và password động của container vào datasource.
- Test hỏi `DatabaseMetaData` để xác minh datasource thực sự kết nối PostgreSQL, tránh bị cấu hình khác âm thầm ghi đè.
- Test chèn dữ liệu bằng JDBC thật; insertion thứ hai vi phạm constraint mà migration tạo ra.
- Assertion cuối cùng đọc số bản ghi thực tế, tránh nhầm “đã có exception” với “dữ liệu vẫn nhất quán”.

**Cẩn trọng với transaction:** ví dụ không đặt `@Transactional` lên lớp test, vì mục tiêu là quan sát kết quả lưu trữ thực. Trong test dùng `@DataJpaTest`, transaction test có thể bao trùm một phần hành vi; với JPA cần biết thời điểm flush để lỗi constraint lộ ra. Nếu kiểm thử rollback của application service, hãy gọi **service hoặc API** và quan sát DB sau khi transaction nghiệp vụ kết thúc, thay vì dùng rollback của test để thay thế.

**Cẩn trọng với cache context:** Spring TestContext có thể cache application context xuyên các test class. Nếu container dạng `@Container` dừng sau một lớp nhưng context vẫn được tái sử dụng bởi lớp khác, datasource có thể trỏ đến DB đã dừng. Hãy thiết kế lifecycle container và context nhất quán: dùng context/container theo lớp, hoặc singleton container có lifecycle đủ dài với chiến lược cache phù hợp. Không thêm `@DirtiesContext` hàng loạt nếu chưa cần, vì sẽ làm CI chậm.

## 7. Cấu hình HTTP và security: test qua đúng đường cần chứng minh

`MockMvc` rất hữu ích để kiểm tra route, binding, validation và controller trong tiến trình. Tuy nhiên, nó không mở TCP socket, nên không chứng minh hành vi network, load balancer, reverse proxy hoặc TLS termination. Nếu bài test cần xác minh kết nối HTTP thực từ client tới embedded server, dùng:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class EnrollmentHttpTransportIT {
    @Autowired TestRestTemplate client;

    // @Test: gửi HTTP thật tới ứng dụng chạy trên cổng ngẫu nhiên;
    // cung cấp auth/token test nếu endpoint cần xác thực.
}
```

Không nên tắt Spring Security trong test rồi tuyên bố đã kiểm tra đường authentication/authorization. Với các test có mục tiêu DB thuần, giả lập principal hoặc cô lập security là được nếu phạm vi nói rõ. Với test hợp đồng API bảo mật, chạy security filter thật, tạo identity test hợp lệ và kiểm tra cả `401`, `403` và trường hợp được phép.

Các điểm drift HTTP thường gặp:

| Cấu hình | Lỗi khi khác môi trường triển khai | Cách kiểm tra |
| --- | --- | --- |
| Context path, route, HTTP method | Client production gặp `404`/`405` | Test từ URL đúng theo contract |
| JSON serialization/date format | Request/response đổi trường hoặc timestamp | Test body JSON, content type và schema |
| Bean Validation | Request thiếu field không bị chặn | Test `400` và lỗi field theo contract |
| Security filter/role mapping | Test mở hoàn toàn, deploy từ chối hoặc lộ dữ liệu | Test quyền thật ở boundary MVC/HTTP |
| CORS, forwarded headers, proxy | Browser hoặc gateway không hoạt động như dự kiến | Smoke test qua gateway ở staging khi là rủi ro |
| Compression/TLS/HTTP version | Client không tương thích với hạ tầng biên | Integration/smoke test tại tầng networking phù hợp |

Không bắt buộc chạy gateway hay TLS trong mọi pull request. Nhưng một test dùng `MockMvc` không thể là bằng chứng cho những đặc tính vận hành nằm ngoài Spring MVC.

## 8. Messaging: tương thích broker, serializer và chính sách xử lý

Một test chỉ chạy `verify(publisher).send(...)` chứng minh việc gọi phương thức, không chứng minh message đã được serialize đúng, broker nhận đúng topic hay consumer giải mã được. Để kiểm tra ranh giới messaging, cần Kafka broker thử nghiệm, producer/consumer thật và hợp đồng schema tương ứng.

| Tham số/hợp đồng | Rủi ro drift | Assertion phù hợp |
| --- | --- | --- |
| Topic name/prefix | Publisher gửi sai topic | Consumer probe nhận message từ topic dự kiến |
| Key và partitioning | Message cùng aggregate bị đảo thứ tự | Kiểm tra key, logic ordering trong phạm vi partition |
| Serializer/deserializer | JSON/Avro/Protobuf không tương thích | Round-trip schema và version compatibility |
| `acks`, retry, timeout | Mất event hoặc gửi lặp | Kiểm tra xử lý lỗi và khả năng phát lại |
| Consumer group, offset policy | Consumer bỏ qua hoặc đọc lại message | Test ingress và tiến độ xử lý có kiểm soát |
| DLQ và backoff | Poison message chặn luồng vô hạn | Message lỗi chuyển đúng policy; luồng sau vẫn tiếp tục |
| Idempotency theo `eventId` | Retry tạo nhiều cấp quyền | Hai lần nhận cùng event chỉ có một tác động nghiệp vụ |

### Ví dụ kiểm thử publisher/consumer bằng broker thật

```mermaid
flowchart LR
    F["Fixture: outbox event đã commit"] --> P["Publisher thật"]
    P --> K[("Kafka Testcontainer")]
    K --> Probe["Consumer probe dùng trong test"]
    Probe --> Assert["Assert topic, key, eventId, payload"]
```

Thiết kế một test như sau:

1. Tạo outbox record với `eventId` và `aggregateId` riêng.
2. Chạy publisher thật hướng đến bootstrap server của Kafka Testcontainers.
3. Đợi consumer probe nhận event đúng topic/key/schema với timeout hữu hạn.
4. Gây lỗi broker tạm thời (ở test riêng) để kiểm tra cơ chế retry và trạng thái outbox.
5. Với consumer nghiệp vụ, gửi lại cùng `eventId` và xác minh idempotency.

Vì xử lý bất đồng bộ, dùng Awaitility hoặc cơ chế polling theo điều kiện có timeout; **không** dùng `Thread.sleep` cố định làm tiêu chí thành công. Khi cần xác minh “không phát sinh side effect”, phải có tín hiệu message đã được xử lý, ví dụ offset/ack, DLQ record hoặc bảng trạng thái, trước khi kết luận.

**Tương thích với production:** phiên bản broker và client libraries nên được pin/đối chiếu với hệ thống triển khai, kể cả schema registry nếu sử dụng. Giá trị bootstrap server, tên topic namespace và credentials phải riêng ở test; chính sách giao thức, serialization và các nhánh retry có ý nghĩa phải được kiểm chứng.

## 9. API bên ngoài: mô phỏng phản hồi nhưng giữ adapter thật

Không nên gọi dịch vụ đối tác production trong CI để tạo fixture hoặc thử lỗi. Với outbound HTTP, thường phù hợp hơn khi chạy HTTP client adapter thật và một stub server như WireMock/MockWebServer:

```mermaid
flowchart LR
    S["Service"] --> C["HTTP client adapter thật<br/>timeout/retry/auth/header"]
    C --> W["HTTP stub server<br/>200 / 429 / 503 / malformed JSON"]
    W --> A["Assertion request + response + state"]
```

Các cấu hình cần giữ tương thích bao gồm:

- **Base URL và path:** test đặt URL tới stub, nhưng đường path, method, header và body được xác minh theo contract.
- **Authentication:** dùng test token hoặc stub kiểm tra format header; không lưu secret production.
- **Timeout:** cấu hình connect/read timeout đúng về mặt hành vi, có test trường hợp kết nối treo/ngắt.
- **Retry/backoff:** kiểm tra số lần thử hữu hạn, mã lỗi nào được retry, mã nào không.
- **Serialization:** kiểm tra ngày giờ, số thập phân, enum, field null và trường bắt buộc ở request/response.
- **TLS/CA/proxy:** khi đây là nguy cơ triển khai, cần môi trường staging/smoke test riêng với đường kết nối phù hợp.

Ví dụ: nếu đối tác trả `200` nhưng thiếu `accessId` bắt buộc, adapter không được đánh dấu cấp quyền thành công. Nếu đối tác trả `429`, client cần thực thi policy retry có giới hạn. Test HTTP stub có thể chứng minh đường client xử lý các tình huống này, nhưng **không thể chứng minh đối tác thật tuân thủ contract**: cần contract test hoặc smoke test ở môi trường tích hợp.

## 10. Fixture, transaction và cô lập dữ liệu cũng là một phần của parity

Hai môi trường có cùng PostgreSQL nhưng test vẫn có thể sai khi dữ liệu và transaction được thiết lập khác production.

### Fixture phải giống về điều kiện nghiệp vụ

Ví dụ để test ghi danh trùng:

```text
Given:
  learner tồn tại
  course tồn tại và OPEN
  enrollment (learnerId, courseId) đã tồn tại trong PostgreSQL test

When:
  POST /api/enrollments với cùng cặp ID, qua web adapter thật

Then:
  trả lỗi/idempotent theo hợp đồng
  tổng số enrollment cho cặp ID vẫn bằng 1
  không tạo event outbox thứ hai
```

Không dùng bản ghi có sẵn không rõ nguồn gốc. Mỗi test nên tạo UUID/namespace riêng, tự thiết lập tiền điều kiện, và đọc trạng thái theo chính ID đó. Nếu cần cleanup, dọn trong database dành riêng cho test, theo quan hệ khóa ngoại và tránh xóa dữ liệu của test song song.

### Transaction của test có thể che mất hành vi thật

Nếu đặt `@Transactional` lên API test dùng `MockMvc` trong cùng thread, transaction của test có thể bao quanh transaction ứng dụng. Test đọc được dữ liệu chưa commit và kết luận sai rằng request đã commit. Nếu dùng HTTP server thật ở thread khác, rollback của test thường không rollback được dữ liệu server đã commit.

Do đó, muốn chứng minh **transaction nghiệp vụ**:

1. Gọi entry point thật của service hoặc API theo phạm vi.
2. Không bọc toàn bộ hành vi trong transaction của test nếu điều đó làm sai semantics commit.
3. Quan sát dữ liệu sau khi request hoàn tất qua một kết nối phù hợp.
4. Với lỗi ghi outbox, gây thất bại ở đúng điểm rồi xác minh enrollment và outbox cùng rollback.
5. Với hai request đồng thời, kiểm tra invariant cuối ở PostgreSQL thay vì chỉ kiểm tra hai lần `exists()`.

### Thời gian, locale và quyền truy cập

Nếu nghiệp vụ phụ thuộc hạn ghi danh, nên inject `Clock` có thể điều khiển để kiểm tra ranh giới thời gian. Cần xem xét time zone của JVM, ứng dụng, database và cách lưu timestamp (ví dụ UTC). Nếu ứng dụng xử lý tên khóa học tiếng Việt, test collation/sorting trên PostgreSQL cần phản ánh kỳ vọng thực tế. Test privilege bằng tài khoản DB có quyền quá rộng có thể che lỗi triển khai khi app user thiếu quyền; kiểm tra role ở staging theo chính sách vận hành.

## 11. Chiến lược parity theo tầng của pipeline CI

Không có nghĩa mọi test đều phải dựng toàn bộ production stack. CI có thể chia thành những lớp bằng chứng theo rủi ro:

| Tầng kiểm chứng | Phụ thuộc | Mục tiêu | Tần suất gợi ý |
| --- | --- | --- | --- |
| Unit + cấu hình tĩnh | Không cần broker/DB thật | Kiểm tra logic và giá trị config bất biến | Mọi PR |
| Web adapter | Spring MVC, security theo scope, service thay thế | Validation, JSON, HTTP error mapping | Mọi PR |
| Persistence IT | PostgreSQL Testcontainers + migration thật | SQL, constraint, transaction, schema | Mọi PR liên quan; ưu tiên trong CI chính |
| API-to-DB IT | MVC + service + PostgreSQL/outbox | Commit/rollback và hành vi API thật | CI tích hợp |
| Messaging IT | Kafka Testcontainers + producer/consumer | Schema, topic, ack, retry, idempotency | CI tích hợp |
| Outbound HTTP IT | Client thật + HTTP stub | Timeout, retry, serialization | CI tích hợp |
| Smoke/staging | Thành phần triển khai, gateway/TLS và dependency sandbox | Phát hiện cấu hình khác CI, secret/quyền/network | Trước/sau triển khai hoặc theo lịch |

### Các bước vận hành có thể tái hiện

1. **Pin version** của PostgreSQL/Kafka container theo ma trận tương thích, quản lý nâng cấp có chủ đích; dùng digest nếu cần độ tái lập cao.
2. **Chạy migration cùng artifact** với deployment; không xây schema test bằng SQL khác một cách âm thầm.
3. **Nạp cấu hình từ nguồn xác định**: profile rõ ràng, test override được ghi nhận, không hardcode hostname/cổng ngẫu nhiên.
4. **Cô lập dữ liệu và phụ thuộc** giữa worker CI: UUID riêng, topic/group/correlation ID riêng, reset HTTP stub có kiểm soát.
5. **Đặt timeout hữu hạn** cho kết nối, khởi động container và chờ sự kiện; thu log khi thất bại.
6. **Ghi nhận provenance**: Git commit, image/version được pin, profile đang hoạt động và tên thuộc tính liên quan. Tuyệt đối không log password/token/secret.
7. **Duy trì smoke test nhỏ ở staging** cho những khác biệt cố ý giữa CI và deployment (TLS, proxy, quyền DB, secrets manager).

CI sử dụng Testcontainers cần Docker hoặc runtime tương thích và đủ tài nguyên. Khi container không khởi động được, đó là lỗi môi trường test cần báo rõ, **không** phải bằng chứng cho thấy code nghiệp vụ đã sai.

### Kiểm tra ma trận phiên bản và thay đổi cấu hình

Khi chuẩn bị nâng cấp PostgreSQL, Kafka client, Spring Boot hoặc driver, nên chạy test trọng yếu với **phiên bản hiện tại và phiên bản dự kiến**, thay vì mặc định mọi phiên bản đều tương thích. Chỉ cần mở rộng ma trận ở những tầng có nguy cơ tương thích thật: SQL/migration, schema serialization, transaction, MVC/security. Những khác biệt công khai ở runtime phải được ghi thành quyết định và có kiểm chứng.

## 12. Những anti-pattern cần loại bỏ

| Cách làm dễ gây “xanh giả” | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Test H2, deploy PostgreSQL mà không có PostgreSQL IT | Bỏ sót SQL dialect và constraint | Thêm PostgreSQL Testcontainers với migration thật |
| Test dùng `ddl-auto=create-drop`, deploy dùng Flyway | Schema test có thể không giống deployment | Chạy cùng migration, Hibernate `validate` |
| Tắt hoàn toàn security trong “API integration test” | Không chứng minh auth/filter/role mapping | Dùng principal test và kiểm tra security path |
| Mock repository trong test tuyên bố đã kiểm chứng database | Không có SQL, transaction hay commit thật | Giữ repository + database thật |
| Mock publisher rồi tuyên bố event đến Kafka | Bỏ qua serialization, topic, broker | Publisher/consumer thật với Kafka Testcontainers |
| Mock HTTP client thay vì stub HTTP server | Bỏ qua URL/header/body/timeout của adapter | Giữ client thật, dùng HTTP stub |
| Profile test đổi business flag mà không test nhánh deploy | Nhánh production không có coverage | Test các giá trị flag được phép triển khai |
| Sao chép credential production vào test | Rủi ro bảo mật và tác động nhầm môi trường | Test credentials, sandbox hoặc container riêng |
| Dùng `@Transactional` bao mọi API test | Không chứng minh commit/rollback ứng dụng | Tách fixture khỏi transaction nghiệp vụ |
| Dùng `Thread.sleep` đợi message | Test phụ thuộc tốc độ runner | Đợi điều kiện quan sát được với timeout |
| Xác minh chỉ “config property = X” | Không chứng minh hiệu lực runtime | Kiểm tra thêm hành vi ở ranh giới thật |
| Dùng cấu hình mới nhưng quên deploy manifest | CI xanh, production vẫn chạy cấu hình cũ | Kiểm tra artifact/manifest và smoke test staging |

## 13. Bài thực hành: tìm sai lệch cấu hình trước khi triển khai

Một nhóm phát triển báo cáo:

> “API ghi danh và repository đều xanh trên CI; sau khi deploy, yêu cầu ghi danh trùng đôi khi tạo hai dòng, và consumer không cấp quyền học tập.”

Thông tin bổ sung:

- CI dùng H2 và `ddl-auto=create-drop`; staging dùng PostgreSQL và Flyway.
- CI mock Kafka publisher; staging dùng Kafka thật.
- Test luôn chạy `enrollment.publish-events=false`; staging bật flag này.
- Staging consumer yêu cầu schema version `2`; publisher vẫn gửi version `1`.

### Phân tích từng giả thuyết

| Hiện tượng | Giả thuyết cần kiểm tra | Bài test bổ sung |
| --- | --- | --- |
| Ghi danh trùng khi đồng thời | Schema thiếu unique constraint hoặc service chỉ kiểm tra `exists` trước khi ghi | PostgreSQL Testcontainers + migration + hai request đồng thời |
| Publisher không tạo event | Flag khác nhau, luồng outbox chưa chạy trong CI | API-to-DB IT khi flag bật, assert outbox; publisher IT |
| Consumer không xử lý | Producer/consumer không tương thích schema version | Kafka IT với serializer và consumer thật, assertion payload/version |
| Deploy thiếu migration | Pipeline chạy migration sai version hoặc thiếu quyền | Kiểm tra schema history, migration upgrade ở staging |

### Một phương án sửa chiến lược kiểm thử

1. Chuyển bài persistence IT sang PostgreSQL Testcontainers; chạy Flyway trên database rỗng và test unique constraint.
2. Thêm bài API-to-DB kiểm tra enrollment và outbox được commit cùng transaction với flag giống nhánh triển khai.
3. Thêm bài Kafka publisher/consumer kiểm tra schema version, topic, key và idempotency thực.
4. Đưa cấu hình flag, database version, migration version và schema version vào danh sách kiểm tra trước deploy.
5. Chạy smoke test nhỏ ở staging để xác minh quyền truy cập broker, URL, secret và topology hạ tầng.

### Câu hỏi tự đánh giá

1. Vì sao “cùng tên thuộc tính cấu hình” không bảo đảm cùng hành vi giữa test và production?
2. Thuộc tính nào phải tương thích khi kiểm tra unique constraint: hostname, password hay DB engine/schema?
3. Test với `@WebMvcTest` có chứng minh được HTTPS qua load balancer chưa? Vì sao?
4. Khi H2 test xanh nhưng PostgreSQL production lỗi, bạn sẽ thêm bài test ở ranh giới nào?
5. Làm thế nào kiểm tra response sai từ API đối tác mà không gọi production?
6. Vì sao flag bật ở staging nhưng tắt ở CI có thể làm mất giá trị của test messaging?
7. Khi test sử dụng `@Transactional`, điều gì có thể khiến kiểm tra “đã commit” cho kết luận sai?
8. Các thông tin cấu hình nào nên ghi vào log CI và những loại giá trị nào phải được che giấu?

## 14. Checklist review trước khi công nhận một integration test

- [ ] Tên bài test mô tả đúng entry point và ranh giới thực sự đã chạy.
- [ ] Engine database và schema/migration phù hợp những lỗi mà bài test cần phát hiện.
- [ ] Test không tự tạo một schema khác với migration của deployment.
- [ ] Spring profile/feature flag ảnh hưởng nghiệp vụ được nạp và xác minh có chủ đích.
- [ ] Security, validation và transaction không bị tắt hoặc mock tại ranh giới đang kiểm tra.
- [ ] Khi kiểm tra Kafka, producer/consumer và serializer thật đi qua broker thử nghiệm.
- [ ] Khi kiểm tra HTTP dependency, client adapter thật đi tới HTTP stub có thể điều khiển.
- [ ] Fixture, topic/consumer group và correlation ID không va chạm giữa các bài test.
- [ ] Async assertion có điều kiện hoàn tất và timeout hữu hạn.
- [ ] Oracle kiểm tra cả kết quả API và dữ liệu/event đã commit khi hợp đồng yêu cầu.
- [ ] Những khác biệt cố ý so với deployment được ghi rõ cùng test bù đắp phù hợp.
- [ ] Không dùng secret production hoặc dữ liệu thật của người dùng để chạy integration test.

## 15. Kết luận

Giữ tương thích cấu hình không phải sao chép toàn bộ production vào test. Đó là **đảm bảo những điều kiện ảnh hưởng tới hành vi nghiệp vụ và hợp đồng tích hợp được kiểm chứng ở môi trường đủ tương đương**, đồng thời chủ động tách endpoint, credential và dữ liệu thử nghiệm. Hãy dùng cấu hình Spring nhất quán, PostgreSQL và Kafka Testcontainers ở các ranh giới cần hạ tầng thật, HTTP stub ở phụ thuộc ngoài, cùng fixture và transaction rõ ràng. Kết hợp các bằng chứng đó với smoke test staging cho mạng, quyền và secret sẽ giúp bộ kiểm thử tích hợp phát hiện lệch cấu hình sớm, chạy đáng tin trong CI và giảm sự cố sau triển khai.
