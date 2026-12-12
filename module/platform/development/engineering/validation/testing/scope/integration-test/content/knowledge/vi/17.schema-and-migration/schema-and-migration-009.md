# Tái lập database sạch cho từng nhóm tình huống cần thiết

## 1. Vì sao phải nói rõ “sạch” trước khi viết integration test?

Một integration test có thể chạy xanh khi thực thi riêng lẻ nhưng thất bại trong cả suite vì dữ liệu của test trước còn tồn tại. Ví dụ:

1. Test A tạo order với `requestId = R`, ghi row `orders` và `outbox`.
2. Test B muốn kiểm tra yêu cầu tạo lại `R` phải trả `409 Conflict`.
3. Test C muốn kiểm tra “đơn đầu tiên của một customer” nhưng lại đọc thấy row A để lại.
4. Khi chạy song song, consumer Kafka còn đang xử lý event từ A có thể ghi projection **sau khi** B vừa dọn database.
5. Pipeline chạy lại ở máy khác không tái hiện được vì migration, sequence, timezone hoặc DB schema không giống lần đầu.

Lúc này, câu hỏi “Có dùng `@Transactional` để rollback không?” là quá hẹp. Ta phải xác định **mức sạch cần thiết**: database instance mới, schema mới, dữ liệu mới, trạng thái giao dịch mới hay môi trường tích hợp bao gồm cả broker/consumer mới.

Trong chương **Schema và migration** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp cho tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**, sử dụng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để có kết quả đáng tin trên CI.

Bài này tập trung vào một kỹ năng vận hành quan trọng: **tái lập database sạch ở đúng cấp độ cho từng nhóm tình huống cần thiết**, không khởi động database mới cho mọi assertion và cũng không để test chia sẻ dữ liệu không kiểm soát.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt *fresh database*, *fresh schema*, *clean data* và *rollback test transaction*.
- Phân nhóm test theo rủi ro phụ thuộc trạng thái, schema, transaction, messaging và concurrency.
- Lựa chọn Testcontainers lifecycle đúng với Spring TestContext cache.
- Áp dụng migration thực bằng Flyway/Liquibase và xác minh trạng thái schema mới.
- Tạo fixture độc lập, dọn dữ liệu an toàn, giữ các điều kiện nghiệp vụ cần thiết.
- Viết JUnit/Spring Boot integration test qua HTTP thật tới PostgreSQL Testcontainers.
- Nhận diện giới hạn của `@Transactional`, `@Sql`, `TRUNCATE` và shared container.
- Bảo vệ suite trong CI khỏi các lỗi false green, test-order dependency, dead container, rò dữ liệu và asynchronous writers.

## 2. Bốn cấp độ “sạch” không đồng nghĩa nhau

Cụm từ “database sạch” thường bị dùng cho nhiều trạng thái khác biệt:

| Cấp độ | Cách tạo | Cái được bảo đảm | Điều chưa chắc được bảo đảm |
|---|---|---|---|
| **Database instance mới** | PostgreSQL Testcontainers mới với data directory mới | Không có schema/row từ lần test trước trên instance đó | Migration có đúng production không; Kafka, cache, API ngoài đã sạch không |
| **Database/schema mới** | Tạo database hoặc schema riêng trong một PostgreSQL instance dùng chung | Namespace objects và dữ liệu có thể được cô lập | Roles/extensions/global objects, kết nối sai `search_path`, tài nguyên broker |
| **Dữ liệu được reset** | `TRUNCATE`, `DELETE`, fixture rebuild trên schema hiện có | Các row được chọn trở về tiền điều kiện mong muốn | DDL, constraint, index, migration history, mọi sequence, cache/consumer |
| **Rollback transaction của JUnit** | Test-managed `@Transactional` rollback khi test kết thúc | Những thay đổi tham gia **chính transaction đó** được rollback | HTTP server thread, Kafka consumer, `REQUIRES_NEW`, DB sequence, external side effect |

**Cấu trúc schema giống nhau không có nghĩa trạng thái giống nhau.** Một schema mới đã migrate đến version V8 khác schema đang ở V7 dù cùng không có row nghiệp vụ. Ngược lại, một database đã truncate sạch dữ liệu nhưng giữ migration history, extension và sequence có thể hoàn toàn đủ cho test CRUD.

### “Sạch” là một hợp đồng đầu vào

Một test có thể tuyên bố precondition:

```text
schemaVersion = V008
customers       = {customerA}
inventory       = {skuA: available=2}
purchase_order  = empty
order_item      = empty
outbox_event    = empty
consumerGroup   = unique for run
cache           = empty for scenario
clock           = fixed or explicitly observed
```

Đó là trạng thái **đủ sạch cho scenario**, không nhất thiết là mọi bảng không có row. Nếu xóa cả reference data mà application cần để khởi động, reset toàn bộ có thể làm test kém đại diện thực tế.

## 3. Đưa ra quyết định bằng ranh giới cần kiểm chứng

Không có một lựa chọn isolation duy nhất tối ưu mọi test. Đặt câu hỏi:

1. **Test kiểm tra schema/migration hay behavior trên schema đã ổn định?**
2. **Có nhiều test cần chạy cùng cấu hình database và migrations không?**
3. **Có write ngoài transaction của JUnit không?** Ví dụ HTTP `RANDOM_PORT` hoặc Kafka listener.
4. **Có DDL, sequence, lock, session variable hoặc advisory lock cần cô lập không?**
5. **Có background writer nào tiếp tục chạy sau assertion không?**
6. **Test chạy song song không?** Nếu có, chúng có chia sẻ namespace, schema, topic hoặc consumer group không?
7. **Kết quả cuối cần quan sát là gì?** Row đã commit, event được xử lý, lỗi constraint, số lượng connection, hay thứ tự transaction?

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Xác định Given/When/Then\nvà trạng thái có thể bị ảnh hưởng"] --> B{"Kiểm tra DDL/migration,\nupgrade hoặc destructive SQL?"}
    B -- "Có" --> C["Database/container chuyên biệt\nseed baseline và migrate"]
    B -- "Không" --> D{"Có async writer,\nconcurrency hoặc external state?"}
    D -- "Có" --> E["Namespace/schema/group cô lập\n+ lifecycle/cleanup có kiểm soát"]
    D -- "Không" --> F{"Chỉ CRUD đồng bộ,\nschema ổn định?"}
    F -- "Có" --> G["Shared migrated DB trong nhóm\n+ reset dữ liệu trước mỗi test"]
    F -- "Không" --> H["Cân nhắc container/schema riêng"]
    C --> I["Xác minh migration, fixture,\ncommit và kết quả độc lập"]
    E --> I
    G --> I
    H --> I
```

Nguyên tắc: **mức cô lập nhỏ nhất vẫn chứng minh đúng hợp đồng và loại trừ ảnh hưởng từ test khác**. Cắt giảm thời gian container startup bằng cách chia sẻ trạng thái một cách mù quáng thường đắt hơn thời gian tiết kiệm được vì phải điều tra flaky tests.

## 4. Phân nhóm các tình huống để tái lập đúng độ sạch

Một kế hoạch suite có thể phân chia theo rủi ro:

| Nhóm tình huống | Mục tiêu | Độ sạch khuyến nghị | Lưu ý |
|---|---|---|---|
| **Repository/JPA query** | Mapping, constraint, join, query thật | Schema đã migrate, data reset mỗi test; transaction rollback khi phù hợp | Nếu dùng `@DataJpaTest`, xác nhận thực sự trỏ PostgreSQL |
| **Service + transaction** | Commit/rollback, atomicity qua nhiều repository | DB đã migrate, committed fixture; query sau transaction | Không dùng rollback của test thay cho service |
| **HTTP → DB** | Controller/service/repository/commit qua socket | Container riêng nhóm/class, data reset có kiểm soát | HTTP server chạy transaction ở luồng khác |
| **Idempotency/dedup** | Gửi lại request/event, xử lý unique key | Database sạch + ID riêng mỗi scenario, giữ state **trong** chuỗi của scenario | Không reset giữa hai bước của cùng scenario |
| **Kafka/outbox/projection** | Async publish/consume và eventually consistent DB state | DB + topic/group/consumer scope cô lập | Reset DB khi consumer chưa dừng là chưa sạch |
| **Concurrency/isolation** | Lock, race, lost update, transaction visibility | DB/schema riêng cho nhóm, kết nối/transaction độc lập | Không dùng `@Transactional` quanh toàn test |
| **Migration từ rỗng** | V1…Vn tạo đúng schema mới | PostgreSQL database chưa migrate, migrations thật | Không dùng `ddl-auto=create` che thiếu migration |
| **Migration nâng cấp** | Dữ liệu Vn-1 được giữ/transform sang Vn | Dedicated database ở version trước với fixture legacy | Không thể thay bằng “migrate DB rỗng” |
| **Destructive DDL/cleanup** | `DROP`, `ALTER`, cleanup strategy, quyền hạn | Instance/database riêng, không dùng shared schema | Tránh phá dữ liệu test khác |
| **Multi-tenant** | Tenant isolation, `search_path`, schema-per-tenant | Schema/namespace riêng cho từng tenant + verification cấu hình kết nối | DB-level roles/extensions có thể vẫn dùng chung |

Đây là **phân nhóm chiến lược**, không bắt buộc tạo một container cho mỗi hàng. Nếu hai nhóm dùng cùng schema, cùng migration và không làm rò trạng thái, có thể chia sẻ một DB được reset an toàn. Với test thay đổi DDL, đặt ranh giới riêng sẽ đơn giản hơn nhiều.

### Một nhóm có thể có nhiều phương thức test

Một class `OrderHttpPersistenceIT` có thể dùng **một container PostgreSQL mới cho class**, sau đó reset row trước từng `@Test`. Đây là chiến lược *fresh database theo nhóm + fresh data theo case*.

Phân biệt rõ:

- **Một database mới cho group**: schema và dữ liệu không thừa hưởng từ group khác.
- **Reset dữ liệu trước mỗi method**: xóa các row được kiểm soát, nhưng vẫn giữ schema, migrations và các global state khác.
- **Một database mới cho từng method**: mạnh hơn, nhưng chi phí startup/migrate cao hơn và thường không cần cho CRUD đơn giản.

## 5. Migration là một phần của Given, không phải thao tác trang trí

Nếu integration test chạy trên PostgreSQL thực, schema phải đến từ **cùng cơ chế migration mà sản phẩm sử dụng** khi mục tiêu là kiểm tra sự tương thích thực tế: ví dụ Flyway hoặc Liquibase.

Một quy trình dựng DB mới:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant T as Testcontainers
    participant P as PostgreSQL
    participant F as Flyway/Liquibase
    participant A as Spring Boot
    J->>T: Start fresh PostgreSQL
    T->>P: Start empty database
    P-->>T: Ready for connections
    J->>A: Start ApplicationContext
    A->>F: Run migrations
    F->>P: Apply V1...Vn
    F-->>A: Migration successful
    A-->>J: Context ready
    J->>P: Verify schema/version
    J->>P: Seed committed fixture
    J->>A: Run scenario
    J->>P: Assert outcome/cleanup
```

### 5.1. “PostgreSQL ready” chưa đủ

Testcontainers bảo đảm container/process theo wait strategy, nhưng **không mặc nhiên** bảo đảm Flyway migration đã thành công hoặc dữ liệu fixture đã được seed. Một test cần:

- DB engine và credentials đúng.
- Migration đã chạy hoàn tất trong Spring startup hoặc trong bước explicit setup.
- DDL, constraints, indexes và default cần test tồn tại.
- Fixture của scenario đã được commit khi server/consumer cần đọc.
- Những dependency ngoài DB như Kafka listener đã sẵn sàng nếu nằm trong phạm vi.

### 5.2. Phải dùng migration thật, không dùng DDL mô phỏng khác

Ví dụ dự án có:

```text
db/migration/
    V001__create_inventory.sql
    V002__create_purchase_order.sql
    V003__create_outbox.sql
    V004__add_unique_request_id.sql
```

Danh sách trên là **cấu trúc minh họa**, không ngụ ý đã tạo hay đọc các file ấy trong workspace. Nếu `V004` tạo unique constraint mà test dùng `spring.jpa.hibernate.ddl-auto=create`, schema của test có thể không giống production; test idempotency sẽ cho bằng chứng yếu.

Cấu hình định hướng với Spring Boot/Flyway:

```yaml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
```

Đoạn YAML này là **ví dụ cấu hình trong tài liệu**, không phải field cần thêm vào YAML metadata của bài học. `validate` của Hibernate kiểm tra một phần schema mapping và **không thay** Flyway migration/validation. Nếu schema có trigger/function/partial index, phải kiểm tra những đối tượng đó bằng DB assertion khi chúng thuộc hợp đồng.

### 5.3. Flyway history là bằng chứng phụ trợ

Flyway thường lưu metadata trong `flyway_schema_history`. Sau startup, có thể xác minh version cần thiết đã áp dụng và trạng thái không có migration lỗi. Tuy nhiên, chỉ có row version đúng **chưa chứng minh** trigger, permission hay constraint hoạt động. Test nên xác minh các invariants SQL mà nghiệp vụ thực sự phụ thuộc.

`Flyway.validate()` giúp kiểm tra sự nhất quán của các migrations đã áp dụng so với bộ migration files hiện tại; `migrate()` mới thực hiện migrations chưa áp dụng. Không được coi `validate()` là thao tác tạo schema cho database rỗng.

## 6. Hai kiểu reset dữ liệu và giới hạn của chúng

### 6.1. `DELETE` theo ownership của fixture

Với test tạo row theo `requestId`:

```sql
DELETE FROM outbox_event
WHERE request_id = :requestId;

DELETE FROM purchase_order
WHERE request_id = :requestId;
```

Mẫu SQL chỉ minh họa; cú pháp bind `:requestId` phụ thuộc API truy vấn như `NamedParameterJdbcTemplate`. Với `JdbcTemplate` thông thường, dùng positional placeholder `?`.

Ưu điểm:

- Chỉ dọn dữ liệu test sở hữu.
- Phù hợp database được chia sẻ một phần nếu keys đã phân vùng và không có side effect ngoài nhóm.
- Không reset sequence một cách bất ngờ.

Nhược điểm:

- Phải biết quan hệ FK và dọn đúng thứ tự.
- Dữ liệu ngoài business keys (audit/log/projection) có thể sót.
- Consumer có thể tái tạo row **sau khi** cleanup.

### 6.2. `TRUNCATE` trên một database test hoàn toàn chuyên biệt

Ví dụ với PostgreSQL:

```sql
TRUNCATE TABLE
    outbox_event,
    purchase_order,
    inventory
RESTART IDENTITY CASCADE;
```

Ưu điểm:

- Thường nhanh cho nhiều row.
- Xóa dữ liệu của các bảng được chọn, reset identity sequences do các bảng ấy sở hữu.
- Phù hợp nhóm test có **database/schema riêng**, không chia sẻ dữ liệu giữa test độc lập.

Cảnh báo quan trọng:

- `CASCADE` có thể truncate **các bảng phụ thuộc qua FK** ngoài danh sách khai báo; chỉ dùng khi chắc chắn database đang dành riêng cho test.
- `TRUNCATE` không chạy row-level `ON DELETE` triggers giống `DELETE`; test cần kiểm tra deletion hooks không nên lấy TRUNCATE làm behavior nghiệp vụ.
- `RESTART IDENTITY` chủ yếu xử lý sequences được sở hữu bởi các bảng; các sequence tùy chỉnh, caches và trạng thái ngoài DB vẫn có thể không sạch.
- PostgreSQL `TRUNCATE` chịu transaction/locking semantics riêng; không đưa nó vào transaction JUnit rồi rollback trước khi test khác nhìn thấy reset.
- Trong test chạy song song trên một DB chung, TRUNCATE có thể xóa dữ liệu của test khác và gây lock; khi đó **isolation bằng schema/container riêng** tốt hơn.

**Không dùng `DROP SCHEMA public CASCADE` hoặc `Flyway.clean()` trên datasource không xác nhận là disposable test database.** Những thao tác phá hủy schema cần guard rõ và quyền hạn hạn chế, không có chỗ trong CI dùng database chia sẻ/production.

### 6.3. Reset row không sửa một schema sai

Nếu migration thiếu constraint `UNIQUE(request_id)`, chạy TRUNCATE không làm constraint xuất hiện. Nếu test từng thực thi `ALTER TABLE` và không khôi phục, dữ liệu có rỗng cũng không giống schema ban đầu. Với test mutation DDL hoặc migration, **tạo schema/database mới và chạy migrations lại**.

## 7. Chọn lifecycle Testcontainers tương ứng Spring TestContext

### 7.1. Container mới theo class/group

JUnit extension của Testcontainers thường dùng:

```java
@Testcontainers
class OrdersIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");
}
```

`@Container` static thường có lifecycle **mỗi test class**. Đây là lựa chọn tốt cho một class đại diện cho một nhóm test, miễn Spring context được tạo sau khi container start và đóng/không reuse với datasource của container đã dừng.

**Bẫy quan trọng:** Spring TestContext có thể cache `ApplicationContext` giữa các class dùng cấu hình tương đương. Nếu cache giữ datasource tới container đã dừng, một class kế tiếp có thể gặp connection refused dù chạy riêng thì xanh.

Hai hướng có chủ đích:

- **Scope class rõ ràng**: dùng container theo class và ép context đóng khi class kết thúc nếu cần (`@DirtiesContext(classMode = AFTER_CLASS)`), chấp nhận chi phí startup.
- **Scope suite rõ ràng**: dùng một container sống suốt nhóm test có cùng context và reset data/schema độc lập; phải thiết kế chính xác vòng đời container và tránh leak giữa classes.

Không áp dụng đồng thời hai cách mà không hiểu lifecycle thực tế.

### 7.2. `@DynamicPropertySource` nối đúng database

```java
@DynamicPropertySource
static void datasource(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Spring sẽ dùng URL/credentials mới từ container trong context test. Không hard-code host port `5432` của Docker cho JDBC client chạy trên host; Testcontainers thường ánh xạ port động.

Với Spring Boot hỗ trợ `@ServiceConnection` và dependency phù hợp, có thể dùng service connection metadata thay cho thủ công properties trong một số trường hợp. Chọn **một cơ chế nhất quán** và đọc cấu hình hiệu lực, không tuyên bố mọi service hay Spring Boot version đều hỗ trợ tự động.

### 7.3. Không dùng reusable containers tùy tiện trên CI

Chế độ Testcontainers reusable container là tối ưu **opt-in** với các ràng buộc về môi trường, không phải mặc định đáng tin cho isolation. Nếu container được reuse giữa nhiều lần build, database có thể chứa schema/row lịch sử, làm sai nghĩa “fresh database”.

Nếu quy trình CI cần DB mới, dùng container/scope mới hoặc chiến lược tạo database/schema disposable rõ ràng. Luôn biết ai chịu trách nhiệm dừng/hủy tài nguyên cuối job.

## 8. Mẫu schema cho một nhóm integration test

Giả sử ứng dụng nhận `POST /api/orders`, kiểm tra inventory, ghi `purchase_order` và một row `outbox_event` trong cùng DB transaction. Đây là schema **minh họa** để giải thích test fixture và reset, không phải DDL đã tồn tại trong module.

```sql
CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(64) NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    request_id UUID NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload TEXT NOT NULL
);

CREATE INDEX ix_outbox_request ON outbox_event(request_id);
```

Giả định business contract:

- SKU có tồn kho đủ → HTTP 201, một order và một outbox row được commit.
- SKU có tồn kho ít hơn quantity → HTTP 409, không tạo order/outbox.
- Trùng `requestId` được xử lý theo chính sách idempotency của ứng dụng (ví dụ 409 hoặc trả lại order cũ).
- Relay Kafka được **vô hiệu hóa có chủ đích** trong nhóm test **chỉ kiểm tra HTTP + DB/outbox**, hoặc được điều phối bằng test fixture riêng. Không coi việc tắt relay là bằng chứng Kafka hoạt động.

Nhóm này cần **schema đã migrate** và dữ liệu được dựng lại trước mỗi method; không nhất thiết tạo container mới cho từng method.

## 9. Ví dụ hoàn chỉnh: PostgreSQL mới theo class, reset dữ liệu theo method

Đoạn code sau minh họa Spring Boot 3.x, JUnit Jupiter, Testcontainers PostgreSQL, Spring JDBC và `TestRestTemplate`. Nó giả định application có API `POST /api/orders`, migrations tạo các bảng mục 8 và profile `it-db` dùng để kiểm tra HTTP/DB mà không có một background outbox relay âm thầm tiêu thụ row. Các DTO/endpoint thực phải phù hợp với dự án.

```java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("it-db")
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetDedicatedDatabase() {
        // CHỈ làm trên DB disposable dành riêng cho class này.
        // Migration/schema đã được tạo khi Spring context khởi động.
        jdbc.execute("""
            TRUNCATE TABLE
                outbox_event,
                purchase_order,
                inventory
            RESTART IDENTITY CASCADE
            """);
    }

    @Test
    void sufficientStock_createsOrderAndOutbox() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + requestId;

        // GIVEN: fixture đã commit trước khi server nhận HTTP.
        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, 5
        );

        // WHEN: qua HTTP server thật.
        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders",
                new CreateOrderRequest(requestId, sku, 2),
                OrderResponse.class
            );

        // THEN: phản hồi và persistence đã commit.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        assertThat(countOrders(requestId)).isEqualTo(1L);
        assertThat(countOutbox(requestId)).isEqualTo(1L);
    }

    @Test
    void insufficientStock_doesNotLeavePartialRows() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + requestId;

        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, 1
        );

        ResponseEntity<String> response =
            http.postForEntity(
                "/api/orders",
                new CreateOrderRequest(requestId, sku, 3),
                String.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CONFLICT);
        assertThat(countOrders(requestId)).isZero();
        assertThat(countOutbox(requestId)).isZero();
    }

    private Long countOrders(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE request_id = ?",
            Long.class, requestId
        );
    }

    private Long countOutbox(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_event WHERE request_id = ?",
            Long.class, requestId
        );
    }

    record CreateOrderRequest(
        UUID requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, UUID requestId) {}
}
```

### 9.1. Giải thích đúng phạm vi bằng chứng

- Một `PostgreSQLContainer` static khởi động cho class: **database mới theo nhóm/class**, không phải theo method.
- `@DynamicPropertySource` nối Spring datasource với container đó.
- Migrations chạy trong startup theo cấu hình app. Không dùng Hibernate tự sinh schema thay migration thật.
- `@BeforeEach` reset **dữ liệu** và owned sequences trên database riêng; schema được giữ nguyên.
- JUnit test không gắn `@Transactional`: fixture `jdbc.update` đã commit khi HTTP server ở luồng khác đọc.
- Positive case kiểm tra đúng **HTTP response, order và outbox row**.
- Negative case kiểm tra **không có partial commit** sau lỗi nghiệp vụ.
- `@DirtiesContext(AFTER_CLASS)` giúp tránh giữ Spring context gắn với container của class sau khi class kết thúc.

**Không kết luận** test đã phát Kafka event: profile ví dụ chủ động tách relay khỏi nhóm này. Nhóm messaging sẽ phải có Kafka broker, consumer và assertions riêng.

### 9.2. Import và ràng buộc áp dụng

Đoạn Java trên chỉ là mẫu cấu trúc test; `@Profile` được import nếu có ví dụ cấu hình profile riêng và có thể bỏ import khỏi test class vì không dùng trực tiếp. Profile `it-db` phải thực sự được định nghĩa trong dự án để điều khiển startup/relay; annotation `@ActiveProfiles` **không tự vô hiệu hóa Kafka** nếu ứng dụng chưa cấu hình logic điều kiện.

Nếu dự án chạy các test method của cùng class **song song**, reset dùng `TRUNCATE` có thể xóa dữ liệu của method đang chạy. Phải cấu hình không parallel trong nhóm hoặc dùng schema/container riêng mỗi method; reset dữ liệu chung trước mỗi method chỉ an toàn khi không có execution chồng lấn.

### 9.3. Tại sao không thêm `@AfterEach` TRUNCATE nữa?

Reset trước method tạo precondition ổn định kể cả method trước fail. Container chuyên biệt được hủy khi class kết thúc. Nếu muốn dọn ngay sau mỗi test để bảo vệ thông tin nhạy cảm hoặc tránh ảnh hưởng từ thread ngoài, có thể dọn ở `@AfterEach` sau khi đã **thu evidence**. Nhưng một consumer hoặc job async đang chạy có thể tái tạo dữ liệu sau cleanup; lúc đó phải dừng/đợi writer chứ không đơn giản tăng số lần TRUNCATE.

## 10. `@Sql` để khai báo fixture/reset trong Spring TestContext

Trong nhiều dự án, fixture SQL được lưu thành script test (do nhóm dự án quản lý, không phải file worker cần tạo trong lượt soạn bài này). `@Sql` cho phép khai báo SQL trước/sau method một cách rõ ràng.

```java
@SpringBootTest
@Sql(
    scripts = "/it/reset.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
class RepositoryScenarioIT {
    // @Test ...
}
```

Những script path, imports và beans trong ví dụ cần có thực khi triển khai. `ISOLATED` yêu cầu Spring có transaction manager phù hợp và sẽ thực thi SQL script trong transaction riêng được commit theo semantics hỗ trợ. Hữu ích khi test cần setup mà transaction JUnit không được phép rollback trước khi HTTP server đọc.

### 10.1. `@Sql` không thay thế thiết kế isolation

- Script reset vẫn có thể phá dữ liệu test khác nếu hai class chia sẻ database và chạy song song.
- Không reset Kafka offsets, in-memory caches, background jobs hoặc dữ liệu provider ngoài.
- Nếu test dùng nhiều datasources/transaction managers, phải chỉ định đúng datasource và transaction manager cho scripts.
- `@Sql` chỉ chạy khi Spring TestContext tham gia test lifecycle; nếu test không được JUnit/build discovery, script cũng không bảo đảm đã chạy.

### 10.2. Cẩn trọng khi `@Transactional` kết hợp `@Sql`

Với một test-managed transaction, SQL script ở mode mặc định có thể chạy trong transaction của test. Nếu fixture vẫn chưa commit, HTTP server không nhìn thấy được row. Có thể chọn `ISOLATED` setup, hoặc bỏ test-managed transaction theo mục tiêu thực. Không giả định annotation nào làm JDBC commit ở mọi trường hợp.

### 10.3. Fixture có thể tạo bằng builder thay SQL

Với scenario phức tạp, dùng fixture builder:

```java
class OrderFixture {

    static UUID newRequestId() {
        return UUID.randomUUID();
    }

    static void stock(
        JdbcTemplate jdbc, String sku, int available
    ) {
        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, available
        );
    }
}
```

Builder phải tạo trạng thái **xác định và dễ hiểu**, không gọi code production để tự tính expected rồi lặp lại cùng bug. Khi dùng random seed/Faker, ghi seed và giá trị thực để tái hiện CI fail.

## 11. Rollback của JUnit không phải isolation phổ quát

### 11.1. Khi rollback hoạt động

Với test `@DataJpaTest` hoặc Spring TestContext test có `@Transactional`, những DB writes tham gia **test-managed transaction cùng luồng và transaction manager** có thể rollback sau method:

```java
@DataJpaTest
class OrderRepositoryIT {

    @Autowired OrderRepository repository;

    @Test
    void saveAndFindInsideOneTestTransaction() {
        // @DataJpaTest thường có test-managed transaction.
        // Test phù hợp để kiểm chứng JPA mapping/query.
    }
}
```

Điều này hữu ích khi mục tiêu chỉ là repository behavior trong transaction đó.

### 11.2. Khi rollback của JUnit không đủ

- `@SpringBootTest(RANDOM_PORT)`: server xử lý HTTP ở **luồng khác** và transaction của server không tự rollback cùng JUnit.
- Kafka/RabbitMQ listener: có thread/transaction riêng.
- `@Transactional(propagation = REQUIRES_NEW)`: transaction độc lập có thể commit trước khi outer rollback.
- PostgreSQL sequence: `nextval` không được rollback như row.
- External HTTP call: DB rollback không thu hồi side effect đã được service ngoài ghi nhận.
- Async `@Async`, scheduler hoặc outbox relay: có thể tiếp tục ghi **sau** khi test kết thúc.
- Spring cache/second-level ORM cache: vẫn có thể giữ object dù row DB bị dọn.

**Quy tắc:** nếu test phải chứng minh trạng thái **sau commit**, hãy để transaction của use case kết thúc thật rồi query DB. Không dùng rollback của test để thay bằng chứng rằng sản phẩm rollback đúng.

## 12. Tái lập database sạch cho nhóm idempotency

Nhóm idempotency có một đặc điểm: phải giữ dữ liệu **giữa hai hành động trong cùng một scenario**.

Ví dụ:

```text
Given:
  database không có order với requestId=R
  inventory[SKU] available=5

When:
  POST /orders {requestId:R, quantity:2}
  POST /orders {requestId:R, quantity:2}  (retry)

Then:
  chỉ một business order được commit
  trạng thái inventory đúng hợp đồng (không trừ hai lần)
  outbox/event business không bị phát trùng ngoài chính sách
  response retry tuân theo contract idempotency
```

Nếu reset database **giữa** hai POST, test sẽ không còn kiểm tra retry/idempotency. Phân cấp:

- Reset trước `@Test`.
- Seed Given.
- Thực hiện toàn bộ chuỗi Act trong cùng method/scenario.
- Assert after-state.
- Reset trước test tiếp theo hoặc hủy container.

Để kiểm tra race condition với hai request cùng `requestId` gửi đồng thời, cần concurrent client, transaction độc lập và cơ chế đồng bộ xác định, không dùng `Thread.sleep` để hy vọng race xuất hiện. Với test này, ưu tiên database/schema riêng để tránh concurrent workers và random IDs làm nhiễu.

## 13. Messaging và consumer: database rỗng chưa chắc scenario sạch

Nếu nhóm dùng Kafka:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant D as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    J->>D: TRUNCATE projection/outbox
    Note over K,C: Consumer vẫn hoạt động với event cũ
    K->>C: Deliver old OrderCreated
    C->>D: INSERT projection từ test trước
    J->>D: Assert DB is empty
    D-->>J: Row unexpectedly exists
```

Đây không phải “TRUNCATE đôi lúc không hoạt động”. Nó là **writer bất đồng bộ tái tạo state sau reset**.

### Chiến lược cho messaging group

1. Tạo topic/group ID riêng cho nhóm chạy hoặc cô lập Kafka broker container.
2. Thiết lập offset policy rõ, không dựa vào consumer group cũ.
3. Chờ listener readiness và partition assignment khi cần; broker listening port chưa chứng minh listener đã sẵn sàng.
4. Seed fixture DB **đã commit** trước khi producer/consumer cần đọc.
5. Publish event có `eventId`/`requestId` duy nhất.
6. Dùng Awaitility/StepVerifier chờ projection đúng theo event ID.
7. Khi cleanup, dừng hoặc điều phối writer, xử lý event còn tồn đọng, rồi reset DB/broker state theo policy.

### Đừng lấy rollback của DB để chứng minh Kafka đã rollback

DB local transaction không tự xóa message đã được broker nhận. Nếu kiến trúc dùng transactional outbox, một rollback đúng phải làm **business row và outbox row** biến mất khỏi DB; test khác chứng minh relay publish sau commit và consumer idempotency.

Với một nhóm chỉ kiểm tra persistence, có thể disable relay một cách có chủ đích trong test profile. Với nhóm end-to-end messaging, phải **bật và test relay thật**. Hai nhóm không được dùng chung kết luận.

## 14. Test migration từ rỗng và test nâng cấp cần database khác nhau

### 14.1. Test fresh-install migration

Mục tiêu:

- Khởi động một database trống **chưa có migration history**.
- Chạy toàn bộ V1…Vn của sản phẩm.
- Kiểm tra schema, constraints, indexes, functions/triggers cần thiết.
- Kiểm tra một vài thao tác insert/update nghiệp vụ đúng schema vừa tạo.

Tạo container/database mới cho nhóm. Không dùng schema được Hibernate tự tạo nếu muốn kiểm tra chất lượng migrations.

### 14.2. Test upgrade migration

Đây là trường hợp khác hẳn:

1. Tạo database riêng.
2. Đưa schema lên **version trước** đúng cách.
3. Seed dữ liệu lịch sử đại diện, bao gồm nullable fields, duplicates hợp lệ ở version cũ, old enum values nếu tương ứng.
4. Chạy migrations mới đến target version.
5. Assert dữ liệu còn nguyên hoặc được transform đúng.
6. Assert constraints/backfill/indexes và ứng dụng phiên bản mới đọc được dữ liệu.
7. Hủy database test.

Không thể dùng database hoàn toàn rỗng rồi chạy V1…Vn để chứng minh backfill từ Vn-1 hoạt động. Một migration có thể pass trên DB rỗng nhưng fail khi thêm `NOT NULL` vào cột chứa null lịch sử.

### 14.3. Negative migration tests cũng cần cô lập tuyệt đối

Ví dụ migration cố tạo `UNIQUE(email)` nhưng dữ liệu legacy có duplicate. Nếu muốn kiểm chứng migration **fail có lý do** hoặc repair strategy, dùng database riêng vì thử nghiệm làm schema dở dang/transaction migration failure có thể ảnh hưởng lần chạy tiếp theo.

Đừng sửa checksum của migration đã áp dụng trên môi trường khác chỉ để test xanh. Các chiến lược baseline/repair của Flyway cần được dùng có chủ đích theo quy trình phát hành.

## 15. Multi-tenant và schema-per-test: sức mạnh và giới hạn

Khi muốn giảm số PostgreSQL containers, có thể dùng một instance rồi tạo schema riêng cho mỗi nhóm/test:

```sql
CREATE SCHEMA it_orders_42;
-- Áp dụng migrations vào schema đó.
-- Dùng connection có currentSchema/search_path đúng.
```

Tuy nhiên, schema-per-test đòi hỏi nhiều hơn tên schema mới:

- Flyway `schemas`/default schema và metadata history phải chỉ tới namespace đúng.
- JDBC URL `currentSchema` hoặc `search_path` phải đúng trong toàn bộ connection pool.
- Hibernate `default_schema` hoặc SQL unqualified names phải thống nhất.
- R2DBC, background jobs và direct JDBC test probes phải dùng cùng tenant/schema mong đợi.
- Extensions, roles, databases và một số object global không được cô lập chỉ bằng schema.
- Connection pool có thể tái sử dụng session state; phải reset `search_path`/session variables an toàn.
- Cleanup `DROP SCHEMA ... CASCADE` chỉ được thực hiện với schema disposable do test sở hữu.

### Một ví dụ lỗi

App ghi vào `tenant_a.purchase_order`, nhưng JDBC probe mặc định đang đọc `public.purchase_order`. Test có thể thấy 0 row và kết luận “rollback thành công”, trong khi row thực nằm trong schema khác.

Trước mọi assertion quan trọng, hãy xác nhận **connection target, database/schema và search_path** của cả application lẫn probe. Dùng khóa business riêng và query đúng schema khi test multi-tenant.

### Khi nào nên chọn container riêng?

Nếu test kiểm tra roles/permissions, database-level settings, extension install, DDL phá hủy hoặc migration có thao tác global, một schema mới có thể chưa đủ. Container/database riêng thường an toàn và dễ giải thích hơn.

## 16. Parallel execution: lúc nào reset sẽ thành race condition?

Giả sử hai test method cùng dùng một PostgreSQL database và `@BeforeEach TRUNCATE`:

```text
Test A: TRUNCATE -> seed A -> call HTTP A
Test B:          TRUNCATE -> seed B -> call HTTP B
Test A: HTTP A reads missing fixture -> 404
```

Đây là lỗi test isolation, không phải sản phẩm tự nhiên trả sai.

### Ba lựa chọn rõ ràng

**A. Chạy nối tiếp trong một database/group.** Phù hợp khi dùng TRUNCATE trước mỗi method. Có thể cấu hình JUnit execution same-thread cho class/nhóm hoặc dùng CI task không parallel.

**B. Mỗi test có schema/database riêng.** Phù hợp khi muốn parallel và cần dữ liệu sạch/DDL isolation. Phải config datasource/migrations per test chính xác.

**C. Dùng key/tenant namespace riêng, không TRUNCATE toàn DB.** Phù hợp khi các test chỉ thao tác các row độc lập và không có global state; cleanup theo key. Phải vẫn kiểm soát uniqueness, sequences, background consumers và cross-test queries.

JUnit resource locks có thể giúp serial hóa những test dùng chung resource trong cùng một JUnit process, nhưng **không thể** ngăn job CI khác/producer ngoài process can thiệp. Khi có nhiều process/runner, cần isolation ở cấp database/schema/namespace thực.

### Không dùng `Thread.sleep` để làm sạch race

Sleep không tạo synchronization guarantee. Nếu cần chờ async writer dừng, dùng lifecycle APIs và quan sát trạng thái thực; nếu cần kiểm tra concurrency, dùng barrier/latch/transaction coordination trong timeout xác định.

## 17. Bài test về “sạch” phải kiểm tra cả trạng thái trước Act

Một cách làm giúp phát hiện reset không hoàn chỉnh: assert precondition trước khi gửi request.

```java
@BeforeEach
void resetAndVerify() {
    jdbc.execute("""
        TRUNCATE TABLE
            outbox_event, purchase_order, inventory
        RESTART IDENTITY CASCADE
        """);

    Long orders = jdbc.queryForObject(
        "SELECT COUNT(*) FROM purchase_order", Long.class
    );
    Long events = jdbc.queryForObject(
        "SELECT COUNT(*) FROM outbox_event", Long.class
    );

    assertThat(orders).isZero();
    assertThat(events).isZero();
}
```

Đoạn này giả định database chuyên biệt và không có background writer; nếu consumer có thể insert ngay sau query, sự thật “rỗng tại thời điểm kiểm tra” **không** bảo đảm sẽ rỗng đến khi Act. Vì vậy precondition assertion phải kết hợp **không có writer ngoài kiểm soát**.

### Phân biệt hai loại failure

- **Setup/fixture failure:** migration không hoàn tất, reset không chạy, seed không commit hoặc connection trỏ sai database.
- **Product integration failure:** preconditions đã sẵn sàng, nhưng request/service không đáp ứng hợp đồng.

Nhận diện đúng giai đoạn giúp team không sửa business logic khi lỗi thực ra do môi trường test bẩn.

## 18. Checklist thiết kế một reproduction bundle khi CI fail

Khi một test fail, cần lưu đủ thông tin tái lập (đã làm sạch dữ liệu nhạy cảm):

| Nhóm | Nội dung cần ghi |
|---|---|
| Test identity | Class/method, build ID, commit SHA, test profile |
| Isolation plan | Fresh container/schema hay row reset, nhóm scenario nào |
| DB environment | PostgreSQL image/tag (và digest nếu có), database name logic, migration version |
| Migration state | Target version, migrations đã áp dụng, schema constraints liên quan |
| Fixture trước Act | Row/keys/quan hệ chính, số lượng, seed/clock có ảnh hưởng |
| Trigger/action | HTTP request hoặc Kafka event, thứ tự, retry/concurrency |
| Transaction boundary | Fixture đã commit chưa, service/server/listener transaction nào |
| Expected/actual | HTTP status, row count/state, outbox/projection/event outcome |
| Async state | Broker topic/group/offset policy, listener readiness, pending work |
| Failure stage | Startup/migration/fixture/Act/assertion/cleanup |
| Cleanup result | Đã dọn an toàn hay resource cần hủy |

Không lưu JDBC password, bearer token, PII hoặc database dump không kiểm soát. Một reproduction recipe ngắn với schema version và fixture cụ thể hữu ích hơn một log dump lớn thiếu precondition.

## 19. Chiến lược tối ưu thời gian CI mà không hy sinh isolation

Một số chi phí được đo riêng:

- Thời gian khởi động PostgreSQL container.
- Thời gian ứng dụng load Spring context.
- Thời gian chạy migrations.
- Thời gian seed/reset fixture.
- Thời gian thực thi HTTP/service/DB assertion.
- Thời gian chờ consumer/async outcome.

Có thể tối ưu theo thứ tự:

1. **Đo** chi phí các bước, không đoán nguyên nhân chậm.
2. Nhóm các test có cùng schema/migration/beans vào một context/container khi reset an toàn.
3. Dùng snapshot fixture builder hoặc SQL seed rõ, tránh tạo hàng nghìn row không liên quan.
4. Dùng repository slice cho query/mapping thuần, full context cho ranh giới API/transaction/broker cần thiết.
5. Cho các nhóm độc lập chạy song song nếu **mỗi nhóm có DB/schema/topic riêng**.
6. Đối với migration nâng cấp hoặc destructive DDL, giữ dedicated container dù chậm hơn.
7. Giữ JUnit XML test count/required cases để chắc chắn nhóm IT thực sự được chạy.

Một suite “nhanh” vì tất cả class `*IT` bị Gradle/Maven skip không có giá trị. Tách task integration test rõ và có cổng fail khi required suite không có execution.

## 20. Sai lầm phổ biến và cách khắc phục

### Sai lầm 1 — “Có `@Transactional` là DB sạch”

Sai với HTTP server thread, Kafka consumer, `REQUIRES_NEW`, sequence và external state. **Khắc phục:** kiểm soát transaction boundary, fixture commit và cleanup theo ranh giới thực.

### Sai lầm 2 — “`TRUNCATE` trước test nghĩa là schema mới”

TRUNCATE chỉ reset row/owned identity theo phạm vi lệnh, không chạy migrations lại. **Khắc phục:** fresh schema/container cho DDL/migration tests.

### Sai lầm 3 — “Container started nghĩa là migrations sẵn sàng”

Container listening chưa có nghĩa Flyway chạy xong hoặc seed đã commit. **Khắc phục:** đợi application context/migration success, xác nhận schema và fixture.

### Sai lầm 4 — “Mọi method có thể parallel vì có UUID riêng”

UUID tránh business key conflict nhưng không tránh TRUNCATE, global locks, shared sequences/consumer state và background jobs. **Khắc phục:** đồng bộ execution hoặc cô lập DB/schema.

### Sai lầm 5 — “Test migration chạy từ rỗng bảo đảm upgrade an toàn”

Không kiểm tra dữ liệu lịch sử/các constraint mới trên records cũ. **Khắc phục:** có nhóm upgrade test tạo old schema + legacy rows trước migrate.

### Sai lầm 6 — “`@Sql` tự commit mọi fixture”

Mode mặc định có thể tham gia test-managed transaction; HTTP server không thấy dữ liệu chưa commit. **Khắc phục:** chọn setup transaction phù hợp, kiểm tra đúng datasource.

### Sai lầm 7 — “Chỉ dọn purchase_order là đủ”

Outbox, projection, audit, cache và message queue có thể còn state; FK hoặc consumer xử lý muộn làm test nhiễu. **Khắc phục:** inventory đầy đủ stateful dependencies và ownership cleanup.

### Sai lầm 8 — “Đổi sang H2 cho nhanh vẫn kiểm tra migration PostgreSQL”

Không chắc tương thích SQL dialect, constraints, index, trigger và transaction semantics. **Khắc phục:** PostgreSQL Testcontainers cho tests cần PostgreSQL behavior.

### Sai lầm 9 — “Tạo schema theo tenant là cách ly tuyệt đối”

Connection pool, global objects và search_path vẫn có thể rò. **Khắc phục:** xác nhận app/probe dùng đúng schema và dùng DB/container riêng khi cần.

### Sai lầm 10 — “Test sau fail nên tự sửa sạch database production”

Cực kỳ nguy hiểm nếu datasource sai. **Khắc phục:** test runner dùng credentials/database chỉ dành cho test, kiểm tra URL, hạn chế quyền và không chạy destructive SQL trên môi trường ngoài phạm vi.

### Sai lầm 11 — “Chạy pass riêng chứng minh test deterministic”

Flakiness có thể chỉ xuất hiện khi thứ tự/parallelism khác. **Khắc phục:** chạy suite nhiều thứ tự trên DB disposable, quan sát pending async work, transaction và context cache.

### Sai lầm 12 — “Reset xong có thể quên identity sequences”

Một số test assert ID bắt đầu từ 1 hoặc liên tiếp; sequence có thể đã tiêu thụ giá trị do rollback/concurrency. **Khắc phục:** không assert ID tuyệt đối trừ khi chính hợp đồng yêu cầu; dùng requestId và uniqueness.

## 21. Bài thực hành: chia suite theo ba cấp isolation

**Bối cảnh:** một dịch vụ Spring Boot quản lý order, PostgreSQL, outbox và Kafka consumer. Có các scenario:

- A: repository tìm order theo customer và phân trang.
- B: HTTP tạo order và lưu DB.
- C: HTTP từ chối order vượt tồn kho mà không lưu row.
- D: hai request cùng idempotency key không tạo hai order.
- E: Kafka consumer cập nhật projection từ `OrderCreated`.
- F: migration thêm `NOT NULL` cho cột `status` khi DB có legacy null.
- G: hai transaction đồng thời cập nhật cùng inventory row.

### Nhiệm vụ 1 — Chọn độ sạch

| Nhóm | Chọn lựa tham khảo | Tại sao |
|---|---|---|
| A | Repository slice + PostgreSQL đã migrate, data reset/rollback có kiểm soát | Chủ yếu kiểm tra query/mapping, không cần web server |
| B, C | Một container theo class/group + reset data trước method | Cùng schema/beans; HTTP server transaction thật |
| D | DB sạch trước scenario, **không reset giữa các request** | Cần giữ trạng thái retry/idempotency trong cả chuỗi |
| E | DB + Kafka topic/group riêng hoặc container pair | Consumer async có thể tái tạo data sau reset |
| F | DB riêng seed migration version cũ + legacy rows | Fresh-install migration không chứng minh backfill |
| G | DB/schema riêng, các transaction kết nối độc lập và synchronization có kiểm soát | Cần race/isolation thật, tránh writer khác |

### Nhiệm vụ 2 — Viết hai assertion precondition/postcondition

Với nhóm B/C:

```text
BEFORE EACH:
  SELECT COUNT(*) purchase_order = 0
  SELECT COUNT(*) outbox_event   = 0
  INSERT inventory(SKU, available_qty=1 or 5)
  fixture COMMITTED

SCENARIO C:
  POST quantity=3 when available=1
  EXPECT HTTP 409
  EXPECT purchase_order COUNT(requestId)=0
  EXPECT outbox_event COUNT(requestId)=0
```

Giải thích tại sao không dùng một `@Transactional` ở JUnit để vừa seed vừa tự rollback nếu HTTP request xử lý ở server thread khác.

### Nhiệm vụ 3 — Chẩn đoán migration test

Một test từ DB rỗng chạy đến V8 pass. Khi triển khai V8 lên database có dữ liệu V7, lệnh thêm `NOT NULL status` thất bại vì vẫn có row `status IS NULL`.

Hãy thiết kế nhóm migration-upgrade test với fixture V7 có null, thứ tự backfill → constraint → verify, cùng rollback/repair policy được phép. Không sửa migration history bằng tay trên database có dữ liệu thật.

### Nhiệm vụ 4 — Chẩn đoán flaky Kafka test

Sau khi `TRUNCATE projection`, một listener xử lý message cũ và ghi lại row. Tên test có `requestId` mới nhưng projection query vẫn thấy row cũ.

Hãy đề xuất cách cô lập topic/group, chờ listener, lọc assertion theo event ID và ngừng/điều phối async work trước reset. Phân biệt lỗi fixture với lỗi idempotency của consumer.

### Tiêu chí hoàn thành

- Mỗi nhóm nói rõ **database instance/schema/data reset** nào được dùng.
- Migrations đến từ nguồn sản phẩm và được áp dụng theo đúng trường hợp fresh/upgrade.
- Fixture và HTTP/Kafka state đúng transaction boundary.
- Không có cleanup/destructive SQL đi vào DB chia sẻ/production.
- Assertions kiểm chứng đúng resource thật và không bị rò từ test trước.
- Test có thể chạy đơn lẻ, theo nhóm và trên CI với báo cáo execution rõ ràng.

## 22. Checklist review trước khi merge

- [ ] Đã định nghĩa “sạch” là fresh container, fresh database/schema, data reset hay transaction rollback?
- [ ] Các nhóm scenario được phân theo rủi ro schema, HTTP, transaction, messaging, concurrency và migration?
- [ ] Test cần PostgreSQL behavior dùng PostgreSQL Testcontainers, không bị chuyển ngầm sang H2?
- [ ] Migrations thật được chạy trước fixture và được kiểm tra qua schema/constraints quan trọng?
- [ ] Test fresh-install và test upgrade từ schema cũ là hai nhóm riêng khi cần?
- [ ] Không bật Hibernate schema auto-create để che migration chưa được kiểm thử?
- [ ] Nếu dùng TRUNCATE/CASCADE/RESTART IDENTITY, datasource là DB disposable đúng scope?
- [ ] Không reset toàn DB giữa những bước của cùng idempotency/retry scenario?
- [ ] Test chạy parallel không chia sẻ TRUNCATE/schema global ngoài kiểm soát?
- [ ] `@DynamicPropertySource`/`@ServiceConnection` trỏ đúng container và datasource?
- [ ] Spring TestContext cache không tái dùng connection URL của container đã dừng?
- [ ] JUnit test-managed `@Transactional` không làm fixture vô hình với HTTP/server/consumer?
- [ ] `@Sql` setup dùng transaction mode và datasource đúng?
- [ ] Background consumer/relay/scheduler được dừng, chờ hoặc cô lập trước reset?
- [ ] Kafka topic, group, key và offset policy có được xem là một phần state?
- [ ] Fixture có ID riêng, dữ liệu trước Act được commit và có thể tái hiện?
- [ ] Row/outbox/projection được assert theo business key hoặc event ID, không dựa vào thứ tự test?
- [ ] Cleanup xóa đúng bảng/quan hệ và không làm hỏng evidence của lần fail?
- [ ] Required integration tests thực sự được build tool discovery và chạy, không bị skip?
- [ ] CI report đủ phân biệt migration/setup failure với product integration assertion failure?
- [ ] Tất cả destructive actions có guard và chỉ thực thi trên tài nguyên test được phép?

## 23. Câu hỏi tự kiểm tra

**1. Một PostgreSQL container mới và một schema mới trong shared container có giống nhau không?** Không. Schema mới vẫn chia sẻ instance-level objects, roles, extensions và một số settings với các schema khác.

**2. `TRUNCATE` có khôi phục schema về version ban đầu không?** Không. Nó dọn row theo bảng chỉ định, không hủy các DDL đã áp dụng và không chạy migration lại.

**3. `@Transactional` trên JUnit có bảo đảm row HTTP server vừa commit bị rollback không?** Không. Server thường xử lý request trong thread/transaction khác.

**4. Vì sao nên reset trước từng scenario thay vì giữa các bước của một scenario idempotency?** Vì retry cần quan sát dữ liệu sau request đầu; reset giữa hai request phá chính tiền điều kiện của idempotency test.

**5. `TRUNCATE ... CASCADE` có an toàn với database dùng chung không?** Không mặc định. Nó có thể xóa các bảng phụ thuộc ngoài phạm vi dự kiến và gây xung đột với test khác.

**6. Vì sao fresh-install migration test chưa đủ bảo vệ upgrade migration?** Vì dữ liệu cũ có thể vi phạm constraint/backfill mà database rỗng không phơi bày.

**7. `@Sql` có tự bảo đảm fixture commit trước HTTP request không?** Không. Hành vi phụ thuộc transaction mode, test transaction và datasource; cần thiết kế setup đã commit.

**8. Container đã ready có đồng nghĩa app đã migration xong không?** Không. Container readiness và application schema readiness là hai bước khác nhau.

**9. Khi consumer có thể ghi projection sau cleanup, DB có được xem là sạch không?** Chưa. Phải kiểm soát trạng thái writer/event/offset, không chỉ xóa row hiện tại.

**10. Tại sao class A pass đơn lẻ nhưng fail sau class B?** Có thể do shared state, context cache giữ URL container đã dừng, fixture leak, Kafka event cũ hoặc khác biệt execution order.

**11. Test chạy song song dùng requestId UUID riêng đã đủ cô lập chưa?** Chưa nếu cả hai cùng TRUNCATE table, dùng session/global state hoặc async consumer chung.

**12. Vì sao không nên assert generated ID phải bắt đầu từ 1 sau mỗi test?** ID sequence có thể được tiêu thụ bởi rollback hoặc concurrent transactions; contract thường chỉ yêu cầu uniqueness và row đúng.

**13. Dùng `@DirtiesContext(AFTER_CLASS)` lúc nào có ích?** Khi muốn tránh Spring context được cache rồi tái dùng datasource của per-class container đã dừng, nhưng phải chấp nhận chi phí khởi tạo context mới.

**14. Khi nào cần database/container riêng cho một nhóm?** Khi nhóm thay đổi schema, test migration nâng cấp/destructive DDL, kiểm tra concurrency có global state hoặc async dependencies không thể reset an toàn bằng row cleanup.

**15. Mục tiêu cuối cùng của tái lập database sạch là gì?** Bảo đảm một lần chạy bắt đầu từ **tiền điều kiện đã khai báo**, không phụ thuộc bài test khác, và assertions phản ánh đúng behavior tích hợp của hệ thống.

**Kết luận:** Tái lập database sạch cho từng nhóm tình huống là một quyết định về **ranh giới trạng thái và độ tin cậy của bằng chứng**. Với CRUD/repository trên schema ổn định, có thể dùng PostgreSQL đã migrate và reset dữ liệu có kiểm soát. Với HTTP, transaction, concurrency và messaging, phải tính đến các luồng/transaction/consumer ngoài JUnit. Với migration nâng cấp hoặc destructive DDL, cần database disposable riêng và dữ liệu lịch sử phù hợp. Khi kết hợp Testcontainers, Spring TestContext, migration thật, fixture có ownership và CI verification, bộ integration test sẽ phát hiện đúng lỗi sản phẩm mà không bị điều khiển bởi trạng thái sót lại từ lần chạy trước.
