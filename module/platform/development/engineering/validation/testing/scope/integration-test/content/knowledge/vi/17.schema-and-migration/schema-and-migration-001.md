# Khởi tạo database bằng migration thay vì giả định schema có sẵn

> **Chương:** Schema và migration  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài thực hành liên hệ Spring TestContext, JUnit, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm xây dựng bộ test đáng tin cậy trên CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **schema là một phần của hợp đồng tích hợp** giữa ứng dụng và database, không phải điều kiện ngầm định của máy lập trình viên.
2. Phân biệt **migration tạo cấu trúc** với **fixture tạo dữ liệu kiểm thử**, cũng như migration với cơ chế tự tạo bảng của ORM.
3. Dùng Flyway hoặc Liquibase chạy migration trên **PostgreSQL mới khởi tạo bằng Testcontainers** trước khi kiểm tra API/repository.
4. Xác minh migration đã được áp dụng, schema/constraint thực tế đúng và transaction có hành vi mong đợi.
5. Nhận diện schema drift, migration thiếu, migration sai thứ tự, checksum mismatch, dữ liệu cũ không tương thích và lỗi CI do môi trường dùng chung.
6. Thiết kế một bài kiểm thử tích hợp tái lập được: **database sạch → migration → fixture → hành động qua API → assertion → cleanup**.

## 1. Vấn đề: “máy tôi có sẵn bảng rồi”

Giả sử `Order API` thực hiện chuỗi sau:

```text
POST /orders
    -> OrderController
    -> OrderService
    -> OrderRepository
    -> PostgreSQL: orders, outbox_events
```

Ứng dụng trên máy A chạy tốt vì developer từng tạo bảng `orders` bằng tay. Nhưng trên CI với PostgreSQL container mới, bài test có thể thất bại:

```text
org.postgresql.util.PSQLException:
ERROR: relation "orders" does not exist
```

Hoặc ngược lại, test **vẫn xanh trên máy A** nhờ một cột/constraint được thêm thủ công nhưng không có trong migration; khi triển khai sang môi trường khác, ứng dụng lỗi dù cùng một commit source code.

Đây là **schema drift**: cấu trúc thực tế của database không khớp cấu trúc mà repository và migration trong source code định nghĩa. Nó xuất hiện khi:

- Database được tái sử dụng qua nhiều vòng test mà không kiểm tra trạng thái ban đầu.
- Developer tự chạy SQL sửa bảng nhưng không đưa thay đổi vào migration.
- Hibernate tạo/sửa bảng tự động trên máy local, che lỗi thiếu migration.
- CI cấp một database đã có schema của build trước.
- Hai version ứng dụng và database chạy lệch nhau trong quá trình rollout.
- Một migration chạy thành công trên database trống nhưng thất bại khi upgrade từ dữ liệu cũ.

**Nguyên tắc cốt lõi:** Trong integration test, database phải được đưa về trạng thái cấu trúc đã định nghĩa bằng **migration có quản lý phiên bản**. Test không nên yêu cầu người chạy phải chuẩn bị schema thủ công.

## 2. Phân biệt ba lớp trách nhiệm

| Thành phần | Chức năng | Ví dụ | Nên thuộc về ai? |
| --- | --- | --- | --- |
| **Migration** | Tạo/thay đổi schema và dữ liệu tham chiếu cần thiết theo phiên bản | `CREATE TABLE`, `ALTER TABLE`, `CREATE INDEX`, backfill dữ liệu | Versioned migration của ứng dụng |
| **Fixture/seed test** | Tạo dữ liệu đầu vào cho một kịch bản cụ thể | SKU có tồn 3, customer test, order đã có | JUnit setup, `@Sql` test, factory/fixture helper |
| **Assertion/cleanup** | Xác minh kết quả và dọn dữ liệu riêng của test | Đếm orders, kiểm tra unique constraint, xóa theo `requestId` | Integration test |

Không dùng fixture để âm thầm tạo mọi bảng nếu mục tiêu là kiểm tra **migration của ứng dụng**. Nếu test setup chạy `CREATE TABLE orders (...)` trực tiếp, bài test có thể pass dù migration thật bị thiếu hoặc sai.

Ngược lại, migration không nên chứa các giá trị ngẫu nhiên riêng cho từng test như `test-order-123` hoặc trạng thái Kafka consumer của một test case. Chúng thuộc fixture và cần được cô lập.

### DDL, DML và lịch sử thay đổi

- **DDL** (*Data Definition Language*): `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `CREATE INDEX`.
- **DML** (*Data Manipulation Language*): `INSERT`, `UPDATE`, `DELETE`. Migration có thể chứa DML để chuyển đổi dữ liệu production hợp lệ, nhưng DML fixture phục vụ test là trách nhiệm khác.
- **Migration history**: thông tin version, trạng thái chạy, checksum hoặc metadata cho phép xác định script nào đã được áp dụng.

Schema cần được kiểm soát bằng version để cùng một commit code có thể tạo **cùng cấu trúc logic** trên các database độc lập; khác biệt kỹ thuật của nền tảng vẫn phải được công bố.

## 3. Vì sao cần engine database thật?

Một bài test tích hợp liên quan đến SQL không chỉ kiểm tra repository có gọi hàm `save` hay không. Nó còn kiểm tra:

- Tên bảng/cột mà ORM/JDBC thực sự truy vấn.
- Kiểu dữ liệu như PostgreSQL `uuid`, `jsonb`, `timestamptz`.
- Unique constraint, foreign key, check constraint và index.
- Giao dịch commit/rollback, isolation, khóa và xung đột đồng thời.
- SQL migration có được engine mục tiêu chấp nhận hay không.

Vì vậy, nếu production dùng PostgreSQL, **PostgreSQL Testcontainers** thường cho bằng chứng tốt hơn việc thay bằng database in-memory có dialect khác. Database in-memory vẫn hữu ích cho bài test khác, nhưng nó có thể chấp nhận kiểu dữ liệu hoặc câu lệnh mà PostgreSQL không chấp nhận, và ngược lại.

Testcontainers **khởi động database mới**, còn Flyway/Liquibase **tạo schema**. Đây là hai trách nhiệm bổ sung cho nhau, không phải công cụ thay thế nhau.

```mermaid
flowchart TD
    JUnit["JUnit Jupiter test"] --> TC["Testcontainers khởi tạo<br/>PostgreSQL sạch"]
    TC --> CONN["Spring TestContext nhận<br/>JDBC URL / credentials"]
    CONN --> MIG["Flyway/Liquibase áp dụng<br/>versioned migrations"]
    MIG --> APP["ApplicationContext sẵn sàng<br/>DataSource / JPA / service"]
    APP --> FIX["Test tạo fixture riêng<br/>và commit"]
    FIX --> HTTP["Gọi HTTP/service thật"]
    HTTP --> ASSERT["Đọc PostgreSQL thật<br/>kiểm chứng trạng thái"]
    ASSERT --> CLEAN["Cleanup fixture<br/>trong phạm vi test"]
```

**Điều kiện quan trọng:** migration cần hoàn tất thành công **trước khi test coi context và schema là sẵn sàng**. Nếu ứng dụng không cấu hình Flyway/Liquibase hoặc tự trì hoãn migration, quy trình trên không tự xảy ra chỉ vì có container.

## 4. Hai công cụ thường dùng: Flyway và Liquibase

| Tiêu chí | Flyway | Liquibase |
| --- | --- | --- |
| Mô hình phổ biến | Script versioned, thường là SQL | Changelog XML/YAML/JSON/SQL, changeSet |
| Theo dõi lịch sử | `flyway_schema_history` theo schema/cấu hình mặc định | `DATABASECHANGELOG` và khóa bằng `DATABASECHANGELOGLOCK` |
| Phát hiện sửa thay đổi đã chạy | Validate checksum và trạng thái lịch sử | Kiểm tra checksum/changeSet và metadata |
| Thích hợp khi | Team ưu tiên SQL rõ ràng, theo phiên bản | Team cần changeSet và nhiều định dạng |
| Chạy với Spring Boot | Có Spring Boot auto-configuration khi dependency/cấu hình phù hợp | Có Spring Boot auto-configuration khi dependency/cấu hình phù hợp |

Không cần áp dụng cả hai cho cùng một schema. Nếu dự án có cả hai vì lý do lịch sử, phải phân chia quyền sở hữu và thứ tự cập nhật rõ ràng để tránh hai bộ migration cùng sửa một bảng.

**Trong bài học này sử dụng Flyway với PostgreSQL để minh họa.** Các nguyên tắc — nguồn thay đổi duy nhất, versioning, validate, database sạch và kiểm chứng qua ứng dụng — cũng áp dụng cho Liquibase.

## 5. Thiết kế migration versioned cho Order API

Giả sử service phải lưu đồng thời:

1. Một đơn hàng trong bảng `orders`.
2. Một bản ghi `OrderCreated` trong bảng `outbox_events`, cùng database transaction.

Với Flyway và cấu hình mặc định, các script versioned thường nằm ở:

```text
src/main/resources/db/migration/
  V1__create_orders_and_outbox.sql
  V2__enforce_positive_quantity.sql
```

Đây là **đường dẫn ví dụ trong dự án**, không phải các file được tạo ở bước viết tài liệu này.

### 5.1. Migration `V1`: tạo cấu trúc ban đầu

```sql
-- V1__create_orders_and_outbox.sql
CREATE TABLE orders (
    id          BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL,
    status      VARCHAR(40) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    event_type  VARCHAR(120) NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_outbox_orders
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

**Những điều cấu trúc này đảm bảo ở mức database:**

- `request_id` có kiểu `UUID` và ràng buộc `UNIQUE`, giúp chặn hai row cùng request ID nếu service gặp retry/race.
- `outbox_events.order_id` phải tham chiếu một order tồn tại, tránh outbox row mồ côi theo quan hệ khóa ngoại.
- `payload` dùng kiểu `JSONB` thực của PostgreSQL, không phải loại text chung chung.
- Các timestamp có giá trị mặc định từ database.

Tuy nhiên, foreign key **không tự chứng minh** rằng một order thành công luôn có outbox event: cần service ghi cả hai trong một transaction và integration test xác minh quan hệ đó.

### 5.2. Migration `V2`: bổ sung bất biến nghiệp vụ

```sql
-- V2__enforce_positive_quantity.sql
ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);

CREATE INDEX ix_outbox_events_order_id
    ON outbox_events(order_id);
```

Một database sạch chạy lần lượt `V1`, sau đó `V2`. Nhờ vậy bộ test được đặt trên một cấu trúc nhất quán với source code.

**Lưu ý khi nâng cấp môi trường có dữ liệu:** nếu bảng `orders` đã có row với `quantity <= 0`, `ALTER TABLE ... ADD CONSTRAINT` có thể thất bại. Migration mới phải cân nhắc dữ liệu đang tồn tại, phương án xử lý/backfill và thời điểm thực thi. “Chạy tốt trên database rỗng” không có nghĩa “nâng cấp mọi database thật sẽ thành công”.

### 5.3. Không sửa lịch sử đã phát hành

Sau khi `V1` đã được áp dụng ở môi trường dùng chung hoặc production:

- **Không** lặng lẽ sửa nội dung `V1` để thêm cột/constraint mới. Hệ thống migration có thể báo mismatch checksum hoặc tạo các schema khác nhau giữa database cũ và mới.
- **Nên** thêm `V3__...sql` cho thay đổi mới.
- Nếu một migration đã sai/triển khai dở, cần có kế hoạch sửa và khôi phục cụ thể; không dùng lệnh `repair` như cách che lỗi checksum mặc định.

Tính bất biến của migration history là một phần của khả năng tái lập và audit.

## 6. Cấu hình Spring Boot để migration là nguồn sự thật

Với Spring Boot, Flyway có thể được auto-configure nếu dependency và datasource phù hợp. Cấu hình test nên tránh để Hibernate tự tạo/sửa schema thay cho migration.

Ví dụ `src/test/resources/application-integration.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: integration
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
  sql:
    init:
      mode: never
```

**Giải thích:**

- `spring.flyway.enabled=true`: yêu cầu Spring Boot chạy Flyway khi tính năng đã có dependency phù hợp.
- `locations`: chỉ đường dẫn migration. Với layout mặc định của Flyway, có thể bỏ thuộc tính này.
- `spring.jpa.hibernate.ddl-auto=validate`: nếu ứng dụng dùng Hibernate/JPA, ORM kiểm tra các mapping của entity có tương thích với schema thực thay vì tạo bảng cho test. Đây là kiểm tra bổ sung, **không thay cho migration** và không xác thực mọi index/constraint.
- `spring.sql.init.mode=never`: tránh để cơ chế `schema.sql`/`data.sql` cơ bản của Spring Boot vô tình thay đổi schema trong ví dụ; nếu dự án sử dụng script initialization có chủ đích, cần quyết định một nguồn sở hữu rõ ràng.

Nếu ứng dụng chỉ dùng `JdbcTemplate` và không có JPA, thuộc tính `ddl-auto` không mang ý nghĩa vận hành. Cấu hình mẫu có thể đơn giản hơn.

### 6.1. Dependency quan trọng

Trong dự án Spring Boot quản lý dependency tương thích, có thể dùng Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.flywaydb:flyway-core")
    // Các phiên bản Flyway mới có thể yêu cầu module DB riêng:
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Đây là danh sách **dependency minh họa**, không bao gồm starter web/JDBC/JPA của ứng dụng và không thay thế BOM/version management. Kiểm tra phiên bản Spring Boot, Flyway và Testcontainers thực tế trước khi áp dụng; cách chia module database của Flyway phụ thuộc phiên bản.

### 6.2. Vì sao không dùng `ddl-auto=create` trong integration test migration?

Nếu Hibernate tự tạo `orders`, test có thể pass ngay cả khi:

- `V1` bị quên hoặc viết sai.
- Ràng buộc unique/check/index trong migration không giống entity mapping.
- Flyway chưa được kích hoạt.
- SQL chỉ hoạt động trên database đã được sửa tay.

`ddl-auto=create` hoặc `create-drop` có thể hữu ích trong test khác có chủ đích, nhưng nó **che mất bằng chứng** mà một integration test migration cần kiểm chứng. `ddl-auto=update` cũng có nguy cơ thay đổi schema ngoài lịch sử migration và tạo khác biệt khó tái lập.

## 7. Kết nối Flyway với PostgreSQL Testcontainers

Trong Spring Boot **3.1+**, `@ServiceConnection` thường là cách ngắn gọn để lấy thông tin kết nối từ PostgreSQL Testcontainers:

```java
@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderMigrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Spring Boot cấp datasource connection details.
    // Flyway chạy migration khi ApplicationContext khởi tạo.
}
```

Khi có Flyway dependency, datasource và auto-configuration thích hợp, Flyway chạy migration trong quá trình ứng dụng khởi động; các repository/service sau đó truy vấn schema đã tạo.

Nếu không dùng `@ServiceConnection` hoặc dùng Spring TestContext ngoài cơ chế Spring Boot mới, có thể đăng ký:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Hai ví dụ là **lựa chọn thay thế** để cấp datasource cho cùng bài test; không cần áp dụng cả hai nếu không có yêu cầu cụ thể. Cả hai chỉ cung cấp endpoint/credential. Việc migration có thực sự chạy và dùng đúng schema phụ thuộc cấu hình ứng dụng.

### Thứ tự cần xác minh

```mermaid
sequenceDiagram
    participant J as JUnit
    participant T as PostgreSQL Testcontainers
    participant S as Spring TestContext
    participant F as Flyway
    participant A as Order API
    J->>T: Start PostgreSQL (database mới)
    T-->>S: JDBC URL, username, password
    S->>F: Tạo Flyway và gọi migrate()
    F->>T: V1__...sql, V2__...sql
    T-->>F: Commit DDL và migration history
    F-->>S: Migration thành công
    S-->>J: ApplicationContext sẵn sàng
    J->>A: POST /orders (HTTP thật)
    A->>T: Transaction: orders + outbox_events
    A-->>J: 201 Created
    J->>T: Truy vấn bảng và business rows
    T-->>J: Trạng thái đã commit
```

Đây là trình tự mong đợi với cấu hình minh họa. Nếu migration thất bại trong lúc khởi tạo context, test không nên cố gửi request rồi bỏ qua lỗi; lỗi startup là **thất bại của môi trường/schema integration**.

## 8. Ví dụ JUnit: xác minh migration và hành vi API trên database mới

### 8.1. Hợp đồng của ví dụ

Giả sử ứng dụng có:

- `POST /orders` nhận JSON `requestId` (UUID), `sku`, `quantity`.
- Với quantity hợp lệ, ứng dụng ghi một row `orders` ở trạng thái `CREATED` và một row `outbox_events` kiểu `OrderCreated` trong **cùng transaction**, sau đó trả `201 Created`.
- Migration `V1` và `V2` đúng như phần 5; PostgreSQL container khởi đầu từ database chưa có bảng ứng dụng.
- Không bắt buộc broker Kafka trong bài này vì mục tiêu là kiểm tra **outbox được ghi**, chưa kiểm tra relay đã publish.

Mẫu sau minh họa cấu trúc test với Spring Boot 3.1+, JUnit Jupiter, Flyway, Testcontainers và `JdbcTemplate`. Endpoint, DTO, schema và logic transaction là **giả định cần được hiện thực trong ứng dụng**.

```java
import java.util.Map;
import java.util.UUID;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMigrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    Flyway flyway;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    @Test
    void migrationsBuildSchemaBeforeHandlingOrders() {
        // Xác minh migration đã chạy và không lệch checksum.
        flyway.validate();
        Integer appliedVersions = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM flyway_schema_history
                WHERE version IN ('1', '2') AND success = TRUE
                """, Integer.class);
        assertThat(appliedVersions).isEqualTo(2);

        // Không chỉ dựa vào migration history: kiểm tra schema thực.
        Integer orderTableCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'orders'
                """, Integer.class);
        assertThat(orderTableCount).isEqualTo(1);

        UUID requestId = UUID.randomUUID();
        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId.toString(),
                           "sku", "BOOK-1",
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            Integer orderCount = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM orders
                    WHERE request_id = ?
                      AND sku = 'BOOK-1'
                      AND quantity = 2
                      AND status = 'CREATED'
                    """, Integer.class, requestId);
            assertThat(orderCount).isEqualTo(1);

            Integer outboxCount = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM outbox_events e
                    JOIN orders o ON o.id = e.order_id
                    WHERE o.request_id = ?
                      AND e.event_type = 'OrderCreated'
                    """, Integer.class, requestId);
            assertThat(outboxCount).isEqualTo(1);
        } finally {
            // Cleanup đúng fixture; FK buộc xóa outbox trước order.
            jdbc.update("""
                    DELETE FROM outbox_events
                    WHERE order_id IN (
                        SELECT id FROM orders WHERE request_id = ?
                    )
                    """, requestId);
            jdbc.update(
                    "DELETE FROM orders WHERE request_id = ?", requestId);
        }
    }
}
```

### 8.2. Đọc kết quả cho đúng

Một lần test xanh cho các bằng chứng sau:

1. Spring Boot khởi động được với PostgreSQL mới và Flyway đã áp dụng các version `V1`/`V2` trong schema đang dùng.
2. Script tạo bảng và khóa ngoại đã được PostgreSQL chấp nhận; migration history có các version đã áp dụng thành công.
3. Request HTTP qua server Spring Boot đã kích hoạt business logic và dữ liệu `orders`/`outbox_events` thực sự được lưu.
4. Trạng thái quan hệ giữa các bảng có thể được truy vấn sau khi request hoàn tất.

**Nó chưa chứng minh:** relay outbox đã gửi event đến Kafka, consumer đã xử lý, provider ngoài đã được gọi thật, hay mọi upgrade path trên database có dữ liệu cũ đều thành công.

**Về `Flyway.validate()`:** kiểm tra trạng thái migration đã áp dụng so với cấu hình/script có sẵn (ví dụ checksum/version). Nó không thay thế việc kiểm tra toàn bộ schema/constraint hoặc khả năng rollback của business transaction.

**Về schema name:** truy vấn trên dùng `public` là **giả định của ví dụ**. Nếu ứng dụng chạy ở schema khác qua `currentSchema`, `search_path` hoặc cấu hình Flyway schemas, test phải lấy schema thực của datasource, không cố định `public`.

### 8.3. Test phải nhìn thấy constraint do migration tạo

Nếu mục tiêu trực tiếp là xác minh `V2`, một test SQL nhỏ có thể kiểm chứng ràng buộc:

```java
import org.springframework.dao.DataIntegrityViolationException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void databaseRejectsNonPositiveQuantity() {
    UUID requestId = UUID.randomUUID();

    assertThatThrownBy(() -> jdbc.update("""
            INSERT INTO orders (request_id, sku, quantity, status)
            VALUES (?, 'BOOK-1', 0, 'CREATED')
            """, requestId))
        .isInstanceOf(DataIntegrityViolationException.class);

    Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Integer.class, requestId);
    assertThat(rows).isZero();
}
```

Đoạn này là **method bổ sung trong lớp đã có `jdbc`**, không phải một test class độc lập. Nó chứng minh PostgreSQL **thật** thực thi check constraint, ngay cả khi validation tầng HTTP có thể từ chối input trước khi đến DB.

Để kiểm tra đúng **ràng buộc cụ thể** chứ không chỉ mọi `DataIntegrityViolationException`, có thể kiểm tra tên constraint qua thông tin exception phù hợp hoặc truy vấn catalog `pg_constraint` trước khi đưa dữ liệu âm. Các lỗi constraint khác cũng có thể ném exception cùng nhóm; tránh coi mọi exception đó đều là bằng chứng về `ck_orders_quantity_positive`.

## 9. Vì sao transaction và migration có liên quan?

Migration tạo **quy tắc dữ liệu**, còn transaction quyết định nhóm thay đổi nghiệp vụ nào được commit cùng nhau.

Trong ví dụ:

```text
BEGIN;
  INSERT INTO orders (...);
  INSERT INTO outbox_events (...);
COMMIT;
```

Nếu insert outbox thất bại vì foreign key, constraint hoặc lỗi runtime, ứng dụng phải xử lý transaction theo hợp đồng để tránh order `CREATED` thiếu event. Migration có thể tạo khóa ngoại và unique/check constraint, nhưng **không tự biến hai lời gọi repository riêng biệt thành một transaction**.

### 9.1. Phân biệt transaction migration và transaction nghiệp vụ

- **Transaction migration:** một số database/DDL hỗ trợ chạy migration trong transaction và rollback khi lỗi; mức hỗ trợ phụ thuộc engine và loại thao tác DDL.
- **Transaction nghiệp vụ:** ứng dụng bao `orders` và `outbox_events` trong một transaction JDBC/JPA khi cần bảo đảm atomicity.
- **Transaction của test method:** khi `@SpringBootTest(RANDOM_PORT)` gửi HTTP qua server, test thread **không sở hữu** transaction mà server đã commit.

Không suy ra “Flyway chạy trong transaction” nghĩa là bất cứ thao tác service nào cũng atomic.

### 9.2. Fixture phải được commit trước request HTTP

Giả sử test cần một `customer` hoặc `inventory` có sẵn. Nếu tạo fixture trong transaction JUnit **chưa commit** rồi gọi HTTP server ở thread khác, server có thể không nhìn thấy dữ liệu theo isolation mặc định. Hãy tạo fixture và commit rõ ràng trước request; sau response, đọc lại dữ liệu và cleanup theo khóa riêng.

Với test in-process dùng MockMvc đồng bộ, `@Transactional` có thể bao trùm các lệnh cùng thread trong cùng transaction test, dẫn đến hành vi khác live HTTP. Khi mục tiêu là sự kiện sau commit hoặc transaction boundary, hãy chọn cách chạy phù hợp và mô tả rõ giới hạn.

## 10. Kiểm tra migration trên database sạch và trên database đã có dữ liệu

Hai bài kiểm thử này bổ sung cho nhau:

| Kịch bản | Trạng thái đầu | Điều cần chứng minh |
| --- | --- | --- |
| **Fresh install** | PostgreSQL mới, chưa có app schema | Toàn bộ migration từ version đầu tạo schema hợp lệ và ứng dụng khởi động được |
| **Upgrade** | Schema ở version cũ và có dữ liệu đại diện | Chạy các migration mới lên được version hiện tại mà không mất/méo dữ liệu |
| **Compatibility rollout** | Một số instance ứng dụng còn phiên bản cũ | Schema mới không phá vỡ các truy vấn cũ trong giai đoạn rollout theo kế hoạch |
| **Failure recovery** | Migration đang lỗi hoặc chỉ hoàn tất một phần | Hệ thống phát hiện trạng thái sai, dừng an toàn và có quy trình khôi phục |

### 10.1. Fresh install nên là đường mặc định của PR

Với database container mới, bài test kiểm tra:

1. Dependency được cấp phát mới, không dựa trên volume/schema có sẵn.
2. Flyway/Liquibase chạy các migration của commit hiện tại.
3. Ứng dụng chỉ được coi là ready nếu schema khởi tạo thành công.
4. Test tạo dữ liệu bằng fixture, gửi request và assert trạng thái.

Nếu migration `V2` thất bại, build phải **fail sớm**, không bỏ qua schema rồi chạy các assertion khác.

### 10.2. Upgrade phải có fixture “cũ” được kiểm soát

Một database sạch sẽ không bộc lộ lỗi chuyển đổi dữ liệu có sẵn. Ví dụ migration `V2` thêm `CHECK(quantity > 0)`; trên môi trường cũ có dòng quantity 0, upgrade có thể thất bại.

Một bài upgrade test có thể:

1. Tạo database riêng với **đúng schema/version cũ** bằng quy trình migration cũ được kiểm soát.
2. Chèn dữ liệu đại diện cho trạng thái thực tế ở version đó.
3. Chạy migration phiên bản mới bằng runner tương thích.
4. Xác minh dữ liệu được giữ/chuyển đổi theo hợp đồng, constraint mới có hiệu lực và ứng dụng phiên bản mới khởi động được.
5. Dọn database test riêng; tuyệt đối không chạy thử migration phá dữ liệu trên database dùng chung ngoài phạm vi được cấp.

Bước này có thể do pipeline upgrade chuyên biệt thực hiện; không bắt buộc mọi JUnit method đều tự dựng một database phiên bản cũ.

### 10.3. Expand–migrate–contract

Với môi trường triển khai rolling, thay đổi schema có thể cần chia giai đoạn:

```text
EXPAND:  Thêm cột/bảng mới tương thích với app cũ.
MIGRATE: Backfill và chuyển dần luồng đọc/ghi.
CONTRACT: Bỏ cột/kiểu cũ sau khi chắc chắn không còn consumer.
```

Đây là **chiến lược triển khai** chứ không phải ba câu lệnh SQL mặc định. Bài integration test/upgrade test nên kiểm tra các trạng thái chuyển tiếp theo yêu cầu rollout. Không nên đổi tên/xóa cột mà app đang dùng trong cùng một bước nếu deployment có thời gian chạy song song nhiều phiên bản.

## 11. Cô lập, cleanup và CI khi chạy migration

### 11.1. Migration chạy lúc nào?

Nếu mỗi JUnit class tạo PostgreSQL container riêng, context của class đó sẽ chạy migration lên datasource mới. Nếu nhiều class cùng dùng một container/database và Spring context, migration thường đã chạy một lần theo trạng thái history; các lần migrate tiếp theo kiểm tra/áp dụng script chưa chạy chứ không tự tạo lại bảng từ đầu.

**Không dùng `Flyway.clean()` như cleanup của từng test trên database dùng chung.** `clean()` có thể xóa schema/tables ngoài phạm vi fixture, và trong nhiều cấu hình hiện đại thao tác này bị vô hiệu hóa theo mặc định vì rủi ro phá dữ liệu. Nếu cần reset hoàn toàn, cấp database/schema test riêng rồi hủy **đúng** tài nguyên thuộc test.

### 11.2. Chọn ranh giới cô lập

| Phương án | Ưu điểm | Lưu ý |
| --- | --- | --- |
| Container PostgreSQL mới theo class | Schema sạch; startup/migration rõ ràng | Tốn chi phí khởi tạo; Spring context cache phải khớp container lifecycle |
| Container dùng chung suite nhưng database/schema riêng theo nhóm | Giảm startup, vẫn phân vùng | Migration history/schema name cần cấu hình đúng; quản lý cleanup |
| Một database dùng chung, fixture key riêng | Nhanh nhưng ít cô lập | Không kiểm tra “khởi tạo từ trống”; dễ test order-dependent |
| Staging database có sẵn | Kiểm tra quy trình/permission thực hơn | Phải có tài khoản/test schema được cấp riêng, chính sách migration rõ |

Một Spring context cached có thể giữ `DataSource` trỏ vào container đã dừng khi lớp test kết thúc. Nếu dùng `static @Container` theo class, có thể đặt `@DirtiesContext(AFTER_CLASS)` như ví dụ; hoặc quản lý container sống suốt suite với cơ chế ownership rõ ràng. Đừng giả định một container `static` sẽ sống qua mọi test class.

### 11.3. Báo cáo lỗi môi trường và lỗi nghiệp vụ

| Triệu chứng | Nghi vấn đầu tiên | Cách chẩn đoán |
| --- | --- | --- |
| `relation "orders" does not exist` | Migration không chạy, sai schema/search path | Kiểm tra Flyway history, datasource và `current_schema()` |
| Flyway báo checksum mismatch | Script đã chạy bị sửa | Kiểm tra lịch sử version; bổ sung migration mới thay vì tự động `repair` |
| Migration `V2` lỗi trên staging nhưng không lỗi fresh DB | Dữ liệu cũ vi phạm constraint hoặc phiên bản cũ khác | Dựng upgrade fixture đại diện, xử lý/backfill dữ liệu |
| Hibernate tự tạo bảng, test pass dù thiếu migration | `ddl-auto=create/update` hoặc init script khác | Để migration làm nguồn sự thật, dùng `validate` khi thích hợp |
| Unique constraint không hoạt động | Thiếu index/constraint, migration chưa áp dụng, schema khác | Kiểm tra `pg_constraint` và thử insert trùng có kiểm soát |
| Test này pass, test sau `Connection refused` | Context cached dùng lại container đã dừng | Căn chỉnh vòng đời context/container |
| Test fail khi chạy song song | Fixture/cleanup trùng hoặc cùng database/schema | Business key riêng, DB/schema riêng, tránh truncate dùng chung |
| Kafka consumer không nhận event dù có outbox row | Relay chưa publish, broker/topic sai | Tách test messaging, đợi kết quả downstream với deadline |

**Không sửa bằng cách tăng timeout mù quáng.** Nếu lỗi do migration missing hoặc checksum, tăng timeout không giải quyết nguyên nhân. Nếu ứng dụng đợi Kafka chưa sẵn sàng, cần kiểm tra readiness đúng thay vì chờ một khoảng cố định.

## 12. Những sai lầm cần tránh

### 12.1. “Test xanh vì có `schema.sql`”

Nếu `schema.sql` của môi trường test tự tạo bảng khác migration production, test chứng minh một schema **thứ hai**, không chứng minh migration thật. Chỉ dùng cách này khi chủ đích kiểm tra một schema đặc biệt và nêu rõ giới hạn; với bài migration integration, cần chạy migration trong source.

### 12.2. “Hibernate `create-drop` nên không cần Flyway”

Hibernate có thể tạo các bảng phù hợp entity nhưng bỏ sót index, check constraint, trigger, view, stored procedure, extension hoặc custom SQL mà ứng dụng phụ thuộc. Test migration đòi hỏi đúng engine và script thật.

### 12.3. “Chỉ cần kiểm tra có bảng”

Một bảng `orders` có thể tồn tại nhưng thiếu `UNIQUE(request_id)`, kiểu cột khác hoặc FK bị thiếu. Nên xác minh **migration history + schema thực + hành vi ứng dụng + constraint quan trọng**, tùy phạm vi.

### 12.4. “Sửa V1 vì DB test chưa ai dùng”

Chỉ hợp lý nếu migration chưa được áp dụng ở **bất kỳ môi trường dùng chung/đã phát hành nào** theo quy trình dự án. Sau khi đã được triển khai, cách an toàn và có thể audit là tạo migration version mới; không làm các database cũ và mới đi hai hướng khác nhau.

### 12.5. “Dùng chung database test mà cleanup toàn bộ”

Lệnh `TRUNCATE orders CASCADE` có thể xóa row của runner khác, làm mất bằng chứng và tạo flakiness. Hãy cấp database/schema riêng hoặc xóa theo `requestId`/namespace với ownership rõ ràng.

### 12.6. “Migration thành công thì HTTP/API chắc chắn đúng”

Migration chỉ cung cấp cấu trúc. Service vẫn có thể mapping sai cột, commit thiếu outbox, gửi message trùng hoặc trả HTTP 201 khi dữ liệu chưa được lưu. Vì vậy bài integration test cần hành động qua API/service và assertion sau commit, không chỉ `contextLoads()`.

### 12.7. “Outbox row chứng minh Kafka đã nhận”

Đây là hai ranh giới khác nhau. Schema migration tạo bảng outbox, transaction ghi outbox; một **relay** khác có nhiệm vụ publish message đến Kafka, consumer lại có trách nhiệm cập nhật downstream. Muốn chứng minh các bước sau, cần broker/consumer thực hoặc test riêng với evidence phù hợp.

## 13. Bài tập thực hành: migration cho Enrollment Service

**Bối cảnh:** `Enrollment API` lưu enrollment và outbox trong PostgreSQL. Hệ thống quy định:

- Một learner không được đăng ký trùng cùng một course.
- `seats_reserved` của course không âm.
- Khi enroll thành công, một enrollment và một outbox record `EnrollmentCreated` phải được commit cùng nhau.
- Migration đang chạy trên database Testcontainers mới của CI.

### Yêu cầu

1. Phác thảo ít nhất hai migration, ví dụ tạo `courses`, `enrollments`, `outbox_events` và bổ sung unique constraint `(learner_id, course_id)`.
2. Tắt schema auto-create của ORM; dùng Flyway hoặc Liquibase làm nguồn cấu trúc.
3. Viết integration test tạo course fixture, gọi `POST /enrollments` thật và assert enrollment/outbox sau commit.
4. Viết test xác minh unique constraint ở mức PostgreSQL.
5. Nêu thêm một upgrade test cho database cũ đã có enrollment trùng learner/course.

### Hướng giải mẫu

Migration phiên bản đầu tạo bảng và FK theo nhu cầu ứng dụng. Một migration tiếp theo có thể thêm:

```sql
-- Ví dụ migration mới, sau khi đã xử lý duplicate cũ nếu có:
ALTER TABLE enrollments
    ADD CONSTRAINT uk_enrollments_learner_course
    UNIQUE (learner_id, course_id);

ALTER TABLE courses
    ADD CONSTRAINT ck_courses_reserved_nonnegative
    CHECK (seats_reserved >= 0);
```

Các invariant cần kiểm chứng:

| Case | Hành động | Điều phải đúng sau commit |
| --- | --- | --- |
| Enrollment hợp lệ | POST một lần | Một row enrollment, một outbox row, cập nhật ghế đúng |
| Gửi lại cùng yêu cầu | POST lại theo idempotency contract | Không tạo enrollment/outbox trùng |
| Learner enroll trùng course | Gửi yêu cầu mới trùng cặp learner/course | DB ngăn duplicate; API map lỗi theo hợp đồng |
| Database lỗi khi ghi outbox | Tiêm lỗi tại bước ghi outbox | Transaction rollback enrollment theo thiết kế |
| Upgrade từ schema cũ có duplicate | Chạy migration thêm unique | Migration phải có cách xử lý dữ liệu cũ hợp lệ hoặc fail an toàn, không “tự qua” trên DB trống |

**Câu hỏi tự đánh giá:**

1. **Vì sao test với H2 có thể không đủ khi production dùng PostgreSQL?** Vì dialect, kiểu `UUID/JSONB`, constraint/transaction và câu SQL migration có thể khác.
2. **Vì sao một row trong `flyway_schema_history` chưa đủ chứng minh migration đúng?** Vì cần đối chiếu schema/constraint thực và đường xử lý API.
3. **Vì sao `ddl-auto=validate` không thay thế migration?** Vì nó kiểm tra một phần mapping Hibernate với schema đang có, không phải công cụ tạo/quản lý toàn bộ lịch sử DDL.
4. **Vì sao fresh install pass nhưng upgrade fail?** Database cũ có dữ liệu, constraint và lịch sử thay đổi mà database trống không có.
5. **Vì sao test HTTP không thể dựa vào `@Transactional` của JUnit để rollback fixture do server tạo?** Vì server xử lý request trong transaction/thread khác.
6. **Vì sao không được chạy `Flyway.clean()` trên database integration dùng chung?** Vì nó có thể xóa schema/dữ liệu của các test hoặc dịch vụ khác.

## 14. Checklist trước khi đưa migration integration test vào CI

- [ ] Test sử dụng database engine/dialect tương ứng production ở các điểm có ý nghĩa, ví dụ PostgreSQL thật qua Testcontainers.
- [ ] Database thử nghiệm có trạng thái ban đầu rõ; bài fresh-install không dựa vào bảng do người chạy tạo trước.
- [ ] Migration versioned nằm trong source được quản lý và có thứ tự, tên, checksum/history rõ.
- [ ] Spring Boot thực sự chạy Flyway/Liquibase trước khi bài test bắt đầu sử dụng repository.
- [ ] Không có `ddl-auto=create/update/create-drop` hoặc `schema.sql` che lỗi migration trong bài học này.
- [ ] Đã kiểm tra migration history, schema thực, constraint quan trọng và ít nhất một hành động nghiệp vụ qua API/service.
- [ ] Fixture được tạo riêng cho mỗi test và commit trước khi server thread đọc dữ liệu qua HTTP.
- [ ] Assertion sau commit xác minh cả dữ liệu chính và quan hệ outbox/foreign key khi thuộc phạm vi.
- [ ] Cleanup chỉ tác động business key/schema/container do test sở hữu; không truncate database dùng chung.
- [ ] Vòng đời Spring context và PostgreSQL container tương thích với context caching.
- [ ] Có kế hoạch upgrade test khi migration thay đổi dữ liệu/constraint trên database cũ.
- [ ] Không sửa migration đã phát hành hoặc dùng `repair`/`clean` để che lỗi mặc định.
- [ ] Test messaging kiểm chứng Kafka/consumer riêng, không suy diễn từ outbox row.
- [ ] CI phân biệt lỗi khởi tạo/migration với lỗi business assertion và cung cấp log không lộ credential.

## Ghi nhớ

Một integration test đáng tin cậy phải chứng minh ứng dụng làm việc với **schema do chính migration của commit hiện tại tạo ra**, không phải database được chuẩn bị bằng tay hoặc ORM tự sửa theo lịch sử máy lập trình viên. Kết hợp PostgreSQL Testcontainers, Flyway/Liquibase, Spring TestContext và JUnit để thực hiện chuỗi **database sạch → migration → fixture → request/service → kiểm chứng dữ liệu đã commit → cleanup**. Khi thêm kiểm tra constraint, lịch sử version và khả năng nâng cấp từ dữ liệu cũ, bộ test không chỉ xác minh API mà còn bảo vệ hợp đồng giữa code, schema và quy trình triển khai trong CI.
