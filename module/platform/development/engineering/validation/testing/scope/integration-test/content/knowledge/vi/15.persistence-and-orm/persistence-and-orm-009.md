# Generated key, auditing và giá trị được tạo bởi database

## 1. Vì sao “đã save” chưa chứng minh database đã tạo đúng giá trị?

Khi tạo đơn hàng, ứng dụng thường chỉ cung cấp `requestId`, sản phẩm, số lượng và đơn giá. Database có thể tự tạo **primary key**, **thời điểm tạo**, **thời điểm cập nhật**, **số lần chỉnh sửa**, thậm chí **thành tiền tính từ hai cột khác**. Bài test chỉ kiểm tra `repository.save(order)` không ném lỗi dễ bỏ qua các sai lệch:

- Entity có `id` trước khi transaction commit nhưng row cuối cùng bị rollback.
- Hibernate trả về entity với `createdAt == null` dù PostgreSQL đã điền `DEFAULT CURRENT_TIMESTAMP`.
- Row `line_total` được database tính đúng, nhưng DTO response đọc từ entity chưa refresh nên trả `null`.
- Một lệnh `UPDATE` bằng JDBC bỏ qua auditing callback của JPA; `updatedAt` không đổi.
- Sequence đã cấp một số ID nhưng sau rollback ID bị nhảy; test sai khi giả định ID liên tiếp.
- Audit actor bị ghi là tài khoản kỹ thuật của CI thay vì người dùng thật, hoặc một test dùng default timezone làm thời điểm sai khi so sánh.

Trong chương **Persistence và ORM** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là kiểm chứng tương tác thật giữa **API, service, database, messaging và dependency ngoài**, sử dụng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**. Ở đây, phạm vi trọng tâm là đảm bảo giá trị được tạo ra tại đúng tầng, được đồng bộ về application và tồn tại đúng **sau commit**, chứ không chỉ nhìn thấy trong persistence context.

**Nguyên tắc trung tâm:** phải phân biệt **giá trị do ứng dụng sinh**, **giá trị do ORM sinh**, **giá trị do database sinh**, và **giá trị đã được commit**. Chúng không luôn được tạo ở cùng thời điểm hoặc xuất hiện ngay trên cùng một object.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `IDENTITY`, `SEQUENCE`, database UUID và ID do ứng dụng tạo.
2. Hiểu cơ chế `DEFAULT`, `GENERATED ALWAYS AS (...) STORED`, trigger và cách SQL `RETURNING` lấy giá trị mới.
3. Kiểm tra generated key không dựa vào giá trị tuyệt đối hoặc thứ tự tăng liên tiếp.
4. Biết lúc nào JPA/Hibernate cấp ID, flush, refresh và commit; tránh coi entity state là DB state.
5. Chọn đúng nguồn auditing giữa Spring Data JPA, Hibernate và database trigger.
6. Thiết kế test cho `created_at`, `updated_at`, `created_by`, `updated_by` và revision/version.
7. Viết JUnit + Spring Boot + PostgreSQL Testcontainers test kiểm tra **insert → DB-generated values → update → readback**.
8. Kiểm tra migration, concurrent updates, transaction rollback và dữ liệu/audit trong CI có tính cô lập.

## 2. Phân loại các giá trị được “tự sinh”

Bảng dưới là một bản đồ trách nhiệm. Cùng tên `createdAt` không đồng nghĩa cùng cơ chế tạo.

| Giá trị | Nguồn có thể sở hữu | Thời điểm tạo | Cách xác minh phù hợp |
|---|---|---|---|
| Primary key số nguyên | PostgreSQL `IDENTITY`/`SEQUENCE` | Khi DB cấp giá trị; có thể trước commit | `INSERT ... RETURNING id`, rồi query DB sau commit |
| Primary key UUID | Java `UUID.randomUUID()` hoặc PostgreSQL `gen_random_uuid()` | Trước INSERT hoặc trong INSERT | Kiểm tra nguồn đã chọn, uniqueness, readback |
| `created_at` | DB `DEFAULT CURRENT_TIMESTAMP`, Hibernate timestamp, JPA auditing | Insert hoặc callback | Query DB, so sánh trong khoảng hợp lý; biết clock nào sở hữu |
| `updated_at` | DB trigger, JPA auditing, application service | Update/flush hoặc SQL trigger | Update bằng đúng đường test rồi đọc lại |
| `created_by` | Security principal/Spring auditing, DB session context | Insert | Assert actor nghiệp vụ, không chỉ `NOT NULL` |
| `updated_by` | Security/auditing hoặc DB trigger dùng actor session | Update | Assert actor của lần cập nhật |
| `line_total` | Service tính trước INSERT hoặc DB generated column | Khi ghi/đọc row | So sánh với quy tắc tính, không lấy expected từ cùng implementation |
| `revision` | Optimistic locking `@Version` hoặc DB trigger | Mỗi lần update phù hợp | Assert quy tắc tăng và xử lý xung đột |
| `event_id`, `request_id` | Client/service hoặc DB | Theo hợp đồng idempotency/event | Kiểm tra correlation và tính duy nhất, không trộn với PK |

**Câu hỏi review đầu tiên:** “Ai là nguồn chân lý (*source of truth*) của field này?” Nếu DB đã tự tạo `created_at` thì service không nên âm thầm ghi thêm `Instant.now()` rồi hy vọng hai giá trị trùng nhau. Nếu actor đến từ HTTP principal thì DB trigger không tự biết actor thật chỉ từ connection username.

### Đường đi dữ liệu

```mermaid
flowchart TD
    A["HTTP request\nrequestId, sku, quantity, unitPrice"] --> S["Spring service / ORM"]
    S -->|"INSERT không truyền id/audit/tổng"| D[("PostgreSQL")]
    D --> I["IDENTITY/SEQUENCE: id"]
    D --> T["DEFAULT: created_at"]
    D --> G["GENERATED STORED: line_total"]
    D --> R["RETURNING / JDBC generated keys"]
    R --> S
    S -->|"JPA flush/refresh hoặc query mới"| Q["Entity/DTO đồng bộ"]
    Q --> H["HTTP response + assertions"]
    D -->|"COMMIT"| C["Trạng thái đã commit"]
    C --> V["JDBC test readback"]
```

Giữa `R` và `C` còn có thể xảy ra rollback. Do đó test API cần kiểm tra **giá trị đã lưu** khi hợp đồng yêu cầu durability, không chỉ giá trị ORM đã nhận trong lúc transaction còn mở.

## 3. Generated key: `IDENTITY`, `SEQUENCE` và UUID

### 3.1. `IDENTITY` do database cấp

PostgreSQL hỗ trợ SQL-standard identity column:

```sql
CREATE TABLE sample_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE
);
```

Với `GENERATED ALWAYS AS IDENTITY`, DB quản lý giá trị ID và thường không chấp nhận explicit ID từ lệnh INSERT thông thường (trừ cú pháp override cho trường hợp chuyên biệt). Với `GENERATED BY DEFAULT AS IDENTITY`, explicit ID có thể được cung cấp; điều đó hữu ích cho một số thao tác import/migration nhưng cần quản lý sequence để tránh xung đột.

Ví dụ lấy khóa ngay từ PostgreSQL:

```sql
INSERT INTO sample_order(request_id)
VALUES ('f74cfed0-3221-4db2-9379-d227e58fd950')
RETURNING id, request_id;
```

`RETURNING` trả giá trị row sau xử lý INSERT phù hợp, nhưng **chưa bảo đảm transaction sẽ commit** nếu câu lệnh nằm trong transaction đang mở. Một test commit phải đọc lại từ transaction khác/sau transaction đã hoàn tất.

### 3.2. `SEQUENCE` có thể cấp ID trước INSERT

```sql
CREATE SEQUENCE example_order_seq START WITH 100;
SELECT nextval('example_order_seq');
```

Với JPA:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_seq"
)
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "example_order_seq",
    allocationSize = 1
)
private Long id;
```

ORM có thể gọi sequence để nhận ID trước khi INSERT được gửi. Các tối ưu như allocation pool/`allocationSize` có thể thay đổi cách lấy số, cần tương thích với sequence increment và cấu hình Hibernate thực tế. Không trộn ví dụ `allocationSize = 1` với cấu hình sequence increment/pooling khác mà không kiểm tra.

**Điểm quan trọng:** PostgreSQL sequence không được rollback theo transaction giống như row. Nếu transaction đã gọi `nextval` rồi rollback, giá trị sequence đã cấp vẫn có thể bị tiêu thụ. Bởi vậy:

- Không viết `assertThat(id).isEqualTo(1)`.
- Không yêu cầu ID của hai order liên tiếp phải chênh đúng 1.
- Không coi khoảng trống số ID là lỗi lưu dữ liệu.
- Không dùng “max(id)+1” tự tính khóa chính, vì concurrency có thể gây trùng.

### 3.3. UUID: chọn nguồn sinh rõ ràng

Hai cách phổ biến:

```java
// Sinh trong ứng dụng trước khi INSERT.
UUID id = UUID.randomUUID();
```

```sql
-- PostgreSQL phiên bản hỗ trợ gen_random_uuid().
CREATE TABLE sample_uuid_order (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL UNIQUE
);

INSERT INTO sample_uuid_order(request_id)
VALUES ('8496fae6-0d32-4966-b108-ea985e47b8b5')
RETURNING id;
```

Đừng gọi UUID là DB-generated nếu service đã sinh bằng Java. Nếu DB sinh UUID bằng default, ORM/JDBC phải **không truyền explicit NULL** thay thế default. Khi thiết kế retry/idempotency, cần phân biệt **row ID** và **business requestId**: một request phát lại có thể được chặn bằng unique requestId, không phải nhờ PK ngẫu nhiên.

### 3.4. `GenerationType.AUTO` không phải lời cam kết cụ thể

`@GeneratedValue(strategy = AUTO)` để provider/dialect quyết định chiến lược; cách chọn có thể khác khi đổi Hibernate version hoặc database. Với test chứng minh IDENTITY/SEQUENCE, dùng strategy cụ thể và migration tương ứng. Với integration test ở mức API, có thể chỉ cần assert ID không null, unique và truy vấn được bằng ID đó, không phụ thuộc chiến lược nội bộ.

## 4. ID tồn tại trên entity khác row đã commit

Hãy theo dõi một JPA use case:

```text
new Order(id=null)
   |
   | EntityManager.persist()
   v
managed Order
   |
   | IDENTITY: INSERT có thể chạy sớm để nhận ID
   | SEQUENCE: ID có thể được cấp trước INSERT
   v
order.getId() != null
   |
   | flush / SQL executed
   v
database transaction still open
   |
   +-- COMMIT --> row visible as committed state
   |
   +-- ROLLBACK --> row absent; sequence may have gap
```

Vì vậy `assertThat(saved.getId()).isNotNull()` chỉ chứng minh entity có khóa, không chứng minh DB đã commit row. Cần chọn đúng assertion:

- **Test generator/ORM mapping:** xác minh ID được cấp, entity load lại được sau `flush`/`clear` trong phạm vi phù hợp.
- **Test service persistence/transaction:** sau khi service call kết thúc transaction thành công, query bằng transaction/connection độc lập.
- **Test rollback:** assert row không tồn tại sau exception/rollback, dù ID đã được cấp.
- **Test API:** response ID phải map đúng row đã commit; không lấy ID từ mock repository rồi suy ra database hoạt động.

### IDENTITY và batching

Với một số JPA providers, `IDENTITY` buộc INSERT sớm để nhận key và có thể ảnh hưởng tối ưu JDBC batching. `SEQUENCE` có thể cho phép phân bổ ID và batching thuận lợi hơn. Chọn chiến lược dựa trên yêu cầu hệ thống và khả năng của database/provider, không chọn chỉ vì test dễ pass.

## 5. Các giá trị do database sinh ngoài khóa chính

### 5.1. `DEFAULT` hoạt động khi cột được bỏ qua

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

Nếu câu INSERT **không chỉ định** `created_at`, DB dùng default. Nếu ORM gửi `created_at = NULL` một cách tường minh, default **không tự thay NULL** và có thể vi phạm `NOT NULL`.

Với JPA entity có cột DB-owned, một cách phổ biến là:

```java
@Column(name = "created_at", insertable = false, updatable = false)
private OffsetDateTime createdAt;
```

Annotation này hướng dẫn ORM **không ghi cột** trong INSERT/UPDATE do nó tạo, nhưng **không tự ép ORM đọc lại giá trị mới** vào field hiện tại. Cần `refresh`, reload hoặc cơ chế generated-value mapping của Hibernate version phù hợp.

### 5.2. Generated/computed column

PostgreSQL có thể tạo cột STORED từ biểu thức bất biến trên các cột khác:

```sql
line_total NUMERIC(14,2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
```

Ứng dụng **không được chủ động INSERT một tổng tùy ý** vào cột được DB quản lý. Cột tính toán giúp một invariant nhất quán ở mọi writer đi qua database, miễn công thức đúng domain. Nhưng nếu business tính giảm giá, thuế, rounding đặc biệt hoặc nhiều currency, biểu thức `quantity * unit_price` chỉ là ví dụ đơn giản; không dùng nó thay toàn bộ chính sách pricing.

### 5.3. Trigger trên UPDATE

`DEFAULT CURRENT_TIMESTAMP` chỉ điền giá trị khi INSERT được thực thi mà bỏ cột. Nó **không tự cập nhật** `updated_at` ở những UPDATE sau. Muốn DB tự cập nhật, có thể dùng trigger:

```sql
CREATE OR REPLACE FUNCTION set_order_audit_fields()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = clock_timestamp();
    NEW.revision = OLD.revision + 1;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_touch_before_update
BEFORE UPDATE OF sku, quantity, unit_price
ON purchase_order
FOR EACH ROW
EXECUTE FUNCTION set_order_audit_fields();
```

Trigger minh họa chỉ chạy khi câu `UPDATE` có các cột `sku`, `quantity` hoặc `unit_price` trong danh sách cập nhật; nó **không chạy cho mọi kiểu UPDATE**. Nếu domain yêu cầu theo dõi mọi lần thay đổi row, thiết kế trigger scope phù hợp. Một UPDATE đặt lại cùng giá trị vẫn có thể kích hoạt trigger; điều kiện “có thay đổi thực” cần được đặc tả nếu quan trọng.

### 5.4. SQL `RETURNING` đọc giá trị thực

```sql
INSERT INTO purchase_order (
    request_id, customer_id, sku, quantity, unit_price
)
VALUES (?, ?, ?, ?, ?)
RETURNING
    id, line_total, created_at, updated_at, revision;
```

PostgreSQL `RETURNING` rất hữu ích để lấy ID và DB-generated values sau statement mà không query lại ngay. Nhưng transaction chưa commit vẫn có thể rollback. Với trigger AFTER UPDATE có các side effect khác, cần biết `RETURNING` phản ánh row nào và dùng một readback sau commit nếu cần chứng minh trạng thái cuối.

## 6. Migration PostgreSQL cho ví dụ đơn hàng

Để minh họa kiểm thử đầy đủ, ta dùng một bảng đơn giản. Migration dưới đây là **mẫu nghiệp vụ**, cần đặt vào cơ chế migration thật (Flyway/Liquibase) trong dự án khi áp dụng.

```sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    customer_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(14,2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revision BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX ix_purchase_order_customer
    ON purchase_order(customer_id);

CREATE OR REPLACE FUNCTION touch_purchase_order()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = clock_timestamp();
    NEW.revision = OLD.revision + 1;
    RETURN NEW;
END;
$$;

CREATE TRIGGER purchase_order_touch
BEFORE UPDATE OF sku, quantity, unit_price
ON purchase_order
FOR EACH ROW
EXECUTE FUNCTION touch_purchase_order();
```

Trong schema này:

1. `id` do PostgreSQL identity generator cấp.
2. `request_id` do client/service cung cấp để cô lập fixture và hỗ trợ idempotency khi business yêu cầu.
3. `line_total` do DB tính từ `quantity` và `unit_price`.
4. `created_at` do DB tạo khi INSERT.
5. `updated_at` có default khi INSERT và được trigger cập nhật khi sửa những cột được chỉ định.
6. `revision` bắt đầu từ 0 và tăng trên mỗi UPDATE phù hợp với trigger.

**Không** tự mặc định `revision` là một `@Version` của Hibernate. Nếu cả DB trigger lẫn Hibernate cùng tăng một cột version, điều đó có thể gây lệch giá trị/optimistic locking. Phải chọn một owner và mapping tương thích khi thực hiện optimistic concurrency.

### PostgreSQL timestamp: ba nguồn thời gian khác nhau

- `CURRENT_TIMESTAMP`/`now()` trong PostgreSQL biểu diễn thời điểm bắt đầu transaction và thường ổn định trong transaction.
- `statement_timestamp()` phản ánh thời điểm bắt đầu statement.
- `clock_timestamp()` phản ánh đồng hồ thực tại thời điểm gọi, có thể thay đổi ngay trong một statement.

Trong ví dụ, default `created_at` dùng `CURRENT_TIMESTAMP`; trigger `updated_at` dùng `clock_timestamp()`. Không test rằng hai giá trị bắt buộc **khác nhau**: cập nhật nhanh, precision microseconds hoặc điều chỉnh clock có thể khiến so sánh dựa trên khoảng thời gian rất nhỏ không ổn định. Dùng revision và dữ liệu nghiệp vụ để chứng minh UPDATE, còn timestamp kiểm tra tính hợp lệ/nguồn sở hữu.

## 7. JUnit + Spring Boot + PostgreSQL Testcontainers: test DB-generated values

Test sau sử dụng **PostgreSQL thật** qua Testcontainers và `JdbcTemplate`. Mục tiêu là chứng minh ranh giới **SQL statement → database defaults/identity/generated column/trigger → JDBC readback**. Đây là bài kiểm tra **database-level integration**, không tự chứng minh HTTP controller hay JPA entity được mapping đúng.

Giả định ứng dụng Spring Boot có migration ở mục 6, Spring JDBC, driver PostgreSQL, JUnit 5, AssertJ và Testcontainers. Khi kết hợp trong dự án cụ thể, cần cấu hình các dependency phù hợp và Docker có thể khởi động container.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class PurchaseOrderDatabaseValuesIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("purchase_order_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    private UUID requestId;

    private static final RowMapper<DbOrder> ORDER_MAPPER =
        (rs, rowNumber) -> new DbOrder(
            rs.getLong("id"),
            rs.getObject("request_id", UUID.class),
            rs.getString("sku"),
            rs.getInt("quantity"),
            rs.getBigDecimal("unit_price"),
            rs.getBigDecimal("line_total"),
            rs.getObject("created_at", OffsetDateTime.class)
                .toInstant(),
            rs.getObject("updated_at", OffsetDateTime.class)
                .toInstant(),
            rs.getLong("revision")
        );

    @Test
    void insertAndUpdate_getDatabaseGeneratedValues() {
        requestId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        // GIVEN/WHEN: không truyền id, total hoặc audit fields.
        DbOrder inserted = jdbc.queryForObject(
            """
            INSERT INTO purchase_order(
                request_id, customer_id, sku, quantity, unit_price
            )
            VALUES (?, ?, ?, ?, ?)
            RETURNING
                id, request_id, sku, quantity, unit_price,
                line_total, created_at, updated_at, revision
            """,
            ORDER_MAPPER,
            requestId, customerId, "SKU-42", 2,
            new BigDecimal("12.50")
        );

        assertThat(inserted).isNotNull();
        assertThat(inserted.id()).isPositive();
        assertThat(inserted.requestId()).isEqualTo(requestId);
        assertThat(inserted.lineTotal())
            .isEqualByComparingTo("25.00");
        assertThat(inserted.createdAt()).isNotNull();
        assertThat(inserted.updatedAt()).isNotNull();
        assertThat(inserted.revision()).isZero();

        // THEN: đọc row đã commit bằng JDBC lần nữa.
        DbOrder committed = loadById(inserted.id());
        assertThat(committed.requestId()).isEqualTo(requestId);
        assertThat(committed.lineTotal())
            .isEqualByComparingTo("25.00");
        assertThat(committed.createdAt())
            .isEqualTo(inserted.createdAt());
        assertThat(committed.revision()).isZero();

        // WHEN: thay đổi cột tham gia generated expression.
        int rows = jdbc.update(
            "UPDATE purchase_order SET quantity = ? WHERE id = ?",
            3, inserted.id()
        );
        assertThat(rows).isEqualTo(1);

        // THEN: generated column được tính lại;
        // trigger làm tăng revision, createdAt không thay.
        DbOrder updated = loadById(inserted.id());

        assertThat(updated.quantity()).isEqualTo(3);
        assertThat(updated.lineTotal())
            .isEqualByComparingTo("37.50");
        assertThat(updated.revision()).isEqualTo(1L);
        assertThat(updated.createdAt())
            .isEqualTo(committed.createdAt());
        assertThat(updated.updatedAt()).isNotNull();
    }

    private DbOrder loadById(long id) {
        return jdbc.queryForObject(
            """
            SELECT
                id, request_id, sku, quantity, unit_price,
                line_total, created_at, updated_at, revision
            FROM purchase_order
            WHERE id = ?
            """,
            ORDER_MAPPER, id
        );
    }

    @AfterEach
    void cleanup() {
        // Không dựa vào rollback từ transaction của JUnit.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM purchase_order WHERE request_id = ?",
                requestId
            );
        }
    }

    record DbOrder(
        long id, UUID requestId, String sku, int quantity,
        BigDecimal unitPrice, BigDecimal lineTotal,
        Instant createdAt, Instant updatedAt, long revision
    ) {}
}
```

### Test chứng minh điều gì?

- `id` được DB cấp từ identity khi INSERT bỏ qua cột.
- `line_total` do DB tính bằng `quantity * unit_price`, không lấy kết quả từ helper Java cần test.
- DB default điền `created_at` và `updated_at`.
- Trigger tăng `revision` và cột tính toán được cập nhật sau UPDATE.
- Readback từ PostgreSQL sau mỗi statement phản ánh row đã được lưu; test method **không có `@Transactional`** nên `JdbcTemplate` mặc định dùng connection/transaction theo cấu hình với mỗi statement hoàn tất độc lập.

### Giới hạn cần nói rõ

- Test không chạy HTTP endpoint hay JPA entity; nó **chưa** chứng minh entity nhận generated values sau `save()`.
- Nếu ứng dụng có transaction manager hoặc configuration custom cho JDBC, cần xác minh không có transaction test bao ngoài trước khi khẳng định các statement đã commit độc lập.
- Các phép so sánh timestamp tránh yêu cầu `updatedAt > createdAt` trong vài microseconds; test revision/total cung cấp tín hiệu ổn định hơn.
- `requestId` là fixture độc lập, không có dữ liệu từ test khác. Nếu bảng có FK/side effects khác trong dự án thật, cleanup cần mở rộng.

## 8. JDBC `getGeneratedKeys` và PostgreSQL `RETURNING`

Ngoài `RETURNING`, JDBC cung cấp cơ chế lấy generated keys qua `PreparedStatement.RETURN_GENERATED_KEYS` và Spring `KeyHolder`.

Ví dụ cho ID:

```java
import java.sql.PreparedStatement;
import java.sql.Statement;

import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;

KeyHolder keyHolder = new GeneratedKeyHolder();

int rows = jdbc.update(connection -> {
    PreparedStatement statement = connection.prepareStatement(
        """
        INSERT INTO purchase_order(
            request_id, customer_id, sku, quantity, unit_price
        ) VALUES (?, ?, ?, ?, ?)
        """,
        new String[] {"id"}
    );
    statement.setObject(1, requestId);
    statement.setObject(2, customerId);
    statement.setString(3, "SKU-42");
    statement.setInt(4, 2);
    statement.setBigDecimal(5, new BigDecimal("12.50"));
    return statement;
}, keyHolder);

assertThat(rows).isEqualTo(1);
Number id = keyHolder.getKey();
assertThat(id).isNotNull();
assertThat(id.longValue()).isPositive();
```

Đoạn code giả định có `jdbc`/`requestId`/`customerId` như test ở mục 7, và chỉ minh họa **một cách lấy key**, không được thực hiện thêm một lần INSERT vào cùng test nếu requestId đã dùng trước đó. Cột `id` được chỉ định rõ để tránh JDBC driver trả một map nhiều cột khiến `KeyHolder.getKey()` không còn phù hợp.

### Khi chọn cách nào?

| Cách đọc | Ưu điểm | Giới hạn |
|---|---|---|
| PostgreSQL `INSERT ... RETURNING ...` | Lấy nhiều trường do DB sinh, kể cả computed/audit, trong một SQL statement | Mang tính PostgreSQL-specific; transaction vẫn có thể rollback |
| JDBC `getGeneratedKeys`/Spring `KeyHolder` | Cơ chế JDBC thông dụng cho generated key | Khác nhau theo driver/cột được yêu cầu; không tự chứng minh committed state |
| ORM `persist/save` + `refresh` | Làm việc trên entity/relationship mapping | Cần đúng entity lifecycle, flush và transaction |
| Query lại sau commit | Xác nhận trạng thái lưu bền theo ranh giới test | Thêm round trip; cần khóa tìm chính xác và datasource đúng |

**Không giả định** `getGeneratedKeys` luôn chứa timestamp, trigger-updated fields hoặc generated column của mọi engine. Hãy quyết định trường nào cần lấy và chọn API tương ứng.

## 9. JPA `@GeneratedValue`, `flush` và `refresh`

### 9.1. Mapping một entity có cột DB-owned

Ví dụ rút gọn:

```java
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
class PurchaseOrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "request_id", nullable = false, unique = true)
    private UUID requestId;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    private String sku;
    private Integer quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    @Column(name = "line_total", insertable = false, updatable = false)
    private BigDecimal lineTotal;

    @Column(name = "created_at", insertable = false, updatable = false)
    private OffsetDateTime createdAt;

    @Column(name = "updated_at", insertable = false, updatable = false)
    private OffsetDateTime updatedAt;

    @Column(name = "revision", insertable = false, updatable = false)
    private Long revision;

    // Constructor phù hợp JPA, getters/setters và domain validation
    // được lược bỏ khỏi ví dụ để tập trung vào mapping.
}
```

Entity mẫu phải có constructor không đối số với visibility phù hợp JPA và phương thức/field access đầy đủ trong dự án thực. Các `@Column(insertable=false, updatable=false)` ngăn ORM tự ghi các cột DB-owned. Nhưng sau `entityManager.persist(order)`, field `createdAt` hoặc `lineTotal` có thể vẫn là `null` cho đến khi provider đọc lại generated values.

### 9.2. `flush` không đồng nghĩa commit; `refresh` đọc lại

```java
@Autowired EntityManager entityManager;
@Autowired TransactionTemplate transactionTemplate;
@Autowired JdbcTemplate jdbc;

@Test
void jpaMapping_readsDatabaseGeneratedFields() {
    UUID requestId = UUID.randomUUID();

    // TransactionTemplate mở và kết thúc transaction chủ động.
    Long id = transactionTemplate.execute(status -> {
        PurchaseOrderEntity entity = new PurchaseOrderEntity();
        // Giả định setter/constructor hợp lệ của domain:
        entity.setRequestId(requestId);
        entity.setCustomerId(UUID.randomUUID());
        entity.setSku("SKU-42");
        entity.setQuantity(2);
        entity.setUnitPrice(new BigDecimal("12.50"));

        entityManager.persist(entity);
        entityManager.flush();
        entityManager.refresh(entity);

        assertThat(entity.getId()).isNotNull();
        assertThat(entity.getCreatedAt()).isNotNull();
        assertThat(entity.getLineTotal())
            .isEqualByComparingTo("25.00");

        return entity.getId();
    });

    // Lệnh này được gọi SAU transactionTemplate.execute thành công.
    BigDecimal total = jdbc.queryForObject(
        "SELECT line_total FROM purchase_order WHERE id = ?",
        BigDecimal.class, id
    );
    assertThat(total).isEqualByComparingTo("25.00");

    jdbc.update(
        "DELETE FROM purchase_order WHERE request_id = ?", requestId
    );
}
```

Đây là **đoạn mẫu bổ sung**, giả định các setters/getters đã được tạo trong entity, imports và bean trong Spring context phù hợp. Khi dùng trong suite thật, đặt cleanup trong `@AfterEach`/`try/finally` để dữ liệu vẫn được dọn khi assertion fail. Đừng dùng nguyên đoạn mẫu như một test độc lập thiếu fixture cleanup an toàn.

### 9.3. Những điểm dễ ngộ nhận

- `persist()` đưa entity vào persistence context; tùy strategy, SQL có thể chạy tại một thời điểm khác.
- `flush()` gửi SQL còn chờ xuống database, nhưng transaction **chưa được commit**.
- `refresh()` yêu cầu entity vẫn managed và được gọi trong ngữ cảnh transaction thích hợp, sau SQL cần thiết.
- `clear()` làm entity detached; việc load lại qua EntityManager/Repository mới giúp tránh dùng cached state.
- Không dùng entity field đã được Hibernate gán ID để kết luận row đã commit.
- Cơ chế Hibernate-specific để tự lấy generated values (ví dụ `@Generated` theo API/version hỗ trợ) có thể giảm nhu cầu refresh thủ công, nhưng phải kiểm tra phiên bản và SQL thực. `@ColumnDefault` của Hibernate cũng **không thay thế migration đang chạy trong DB**.

### 9.4. Lưu ý với `@DataJpaTest`

`@DataJpaTest` thường mở test-managed transaction và rollback sau method. Đó là cách tốt để test mapping/query cô lập, nhưng không chứng minh service có thể **commit** ở transaction độc lập. Muốn kiểm tra durable generated fields, test không nên vô tình dựa vào rollback của JUnit. Trong slice JPA cũng phải tránh datasource bị thay thành H2 nếu mục tiêu là PostgreSQL:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PurchaseOrderJpaSliceIT {
    // PostgreSQLContainer + @DynamicPropertySource, repository assertions.
}
```

## 10. Auditing có thể nằm trong Spring Data JPA hoặc database

Có hai cơ chế thường cùng được gọi là “auditing”, nhưng chúng có trách nhiệm khác nhau.

### 10.1. Spring Data JPA auditing

Spring Data cung cấp `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy` cùng `AuditingEntityListener`. Nó ghi giá trị trong quá trình persistence lifecycle mà JPA quản lý, dựa trên nguồn time/actor do ứng dụng cung cấp.

```java
import java.time.Instant;

import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.Id;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@EntityListeners(AuditingEntityListener.class)
class AuditedOrder {

    @Id
    private Long id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    // Những field còn lại và mapping thực được lược bỏ.
}
```

Phải bật auditing trong Spring configuration phù hợp và cung cấp `AuditorAware` nếu dùng actor fields:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(auditorAwareRef = "auditorProvider")
class JpaAuditConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        // Minh họa dành cho fixture; production phải lấy
        // principal thật từ security context một cách an toàn.
        return () -> Optional.of("integration-test");
    }
}
```

**Điểm giới hạn quan trọng:** JPA auditing được kích hoạt qua entity lifecycle; một `jdbc.update(...)`, native bulk update hoặc service ngoài JPA có thể **không chạy** các auditing callback. Nếu contract yêu cầu bất kỳ writer nào vào DB đều phải cập nhật timestamp, DB trigger/default có thể phù hợp hơn.

### 10.2. Hibernate timestamps

Hibernate có các cơ chế như `@CreationTimestamp` và `@UpdateTimestamp`, hỗ trợ lấy timestamp theo cấu hình/provider. Một số phiên bản hỗ trợ chọn source DB hoặc VM qua API chuyên biệt. Không giả định annotations đó luôn tương đương PostgreSQL trigger hoặc luôn chạy cho native SQL.

Nếu DB sở hữu `created_at`/`updated_at`, cần tránh bật thêm Hibernate/JPA auditing ghi cùng cột mà không có quy tắc ưu tiên rõ. Hai nguồn cùng viết tạo nguy cơ field bị override, time drift và entity state không trùng row sau commit.

### 10.3. Database auditing

DB có thể dùng `DEFAULT` và triggers để bảo đảm mọi SQL writer tuân thủ quy tắc. Nhưng database **không tự biết HTTP user** chỉ từ account kết nối. Nếu muốn audit actor ở tầng DB, ứng dụng phải truyền actor vào transaction/session context an toàn (ví dụ session variable được set theo request trong transaction), rồi trigger sử dụng nó. Điều này yêu cầu thiết kế chống rò actor giữa pooled connections và test đặc biệt cho transaction/session cleanup.

### Chọn nguồn auditing

| Câu hỏi | Spring Data auditing | PostgreSQL default/trigger |
|---|---|---|
| Ai biết current application user? | Thường thuận tiện qua `AuditorAware` | Chỉ khi app truyền context an toàn |
| Có chạy với JDBC/native SQL update không? | Không mặc định | Có khi trigger áp dụng |
| Có kiểm soát thời gian bằng injected test clock không? | Có, khi cấu hình DateTimeProvider/Clock | Không trực tiếp bằng Java Clock |
| Có áp dụng với importer/service khác ghi cùng DB không? | Chỉ nếu dùng lifecycle auditing tương ứng | Có với các SQL writer chịu trigger |
| Có cần refresh để ORM thấy value mới không? | Thường field được điền trong JPA lifecycle | Có thể cần, nhất là trigger/computed field |
| Rủi ro | Principal/default clock sai, callback bị bypass | Trigger sai phạm vi, session actor không an toàn, DB-specific logic |

## 11. Kiểm thử `created_by` và `updated_by` đúng nguồn actor

Hai nhóm lỗi khác nhau:

1. **Audit time:** timestamp có hợp lệ và đúng source of truth không?
2. **Audit actor:** ai thực sự tạo/sửa dữ liệu và actor đó được truyền qua boundary nào?

Một audit test với HTTP security cần setup user/role thử nghiệm (không dùng token thật) và assert cả kết quả persistence:

```text
GIVEN: token test đại diện actor "user-42"
WHEN: POST /api/orders
THEN: DB.created_by = "user-42"

GIVEN: actor "user-73" có quyền sửa order
WHEN: PATCH /api/orders/{id}
THEN: DB.updated_by = "user-73"
AND: DB.created_by vẫn = "user-42"
```

`@WithMockUser` phù hợp cho một số test bảo mật dùng MockMvc trong JVM, nhưng **không tự gửi thông tin xác thực** vào HTTP request đi qua socket thật với `RANDOM_PORT`. Nếu test HTTP thật, cần tạo request auth fixture phù hợp, hoặc dùng header/token test được server xử lý theo đúng security config. Tránh log bearer token.

**Một invariant quan trọng:** sửa order không được làm thay đổi người tạo và thời điểm tạo. Test phải kiểm tra `created_at`/`created_by` bất biến sau update, trong khi `updated_at`/`updated_by` phản ánh lần sửa theo hợp đồng.

### Sử dụng Clock test khi app sở hữu thời gian

Nếu sử dụng Spring Data auditing, có thể cấu hình `DateTimeProvider` lấy từ một `Clock` được inject:

```java
@Bean
DateTimeProvider auditDateTimeProvider(Clock clock) {
    return () -> Optional.of(Instant.now(clock));
}

// Trong configuration bật auditing:
@EnableJpaAuditing(
    auditorAwareRef = "auditorProvider",
    dateTimeProviderRef = "auditDateTimeProvider"
)
```

Ví dụ minh họa, giả định các imports `Clock`, `Instant`, `Optional` và `DateTimeProvider` được cung cấp, và `@EnableJpaAuditing` được đặt trên class configuration hợp lệ. Với fixed clock, test có thể assert timestamp chính xác mà không dùng `Thread.sleep`. Với **DB-owned clock**, không thể kỳ vọng inject Java Clock sẽ thay đổi `CURRENT_TIMESTAMP` của PostgreSQL.

## 12. Kiểm thử thời gian do DB tạo mà không gây flaky test

### 12.1. Không dựa vào độ chênh cực nhỏ

Phản ví dụ:

```java
Instant created = readCreatedAt();
updateOrder();
Instant updated = readUpdatedAt();

assertThat(updated).isAfter(created); // có thể flaky nếu timing quá sát
```

Nếu hai thao tác diễn ra gần nhau, timestamp precision có thể không đủ để phân biệt; hệ thống cũng có thể điều chỉnh đồng hồ. Một điều kiện ổn định hơn cho ví dụ trigger của bài:

- `created_at` không null sau insert.
- `updated_at` không null sau insert/update.
- `created_at` không đổi sau update.
- `revision` tăng từ 0 lên 1 (đây là signal rõ ràng trigger đã chạy).
- `line_total` đổi đúng từ 25.00 sang 37.50.
- Nếu hợp đồng yêu cầu timestamp sau update, kiểm tra **bất biến với độ phân giải và chính sách clock cụ thể**, không tự đặt một chênh lệch milliseconds tùy ý.

### 12.2. PostgreSQL timestamp precision và timezone

Java `Instant` hỗ trợ nanosecond nhưng PostgreSQL `TIMESTAMPTZ` thường có precision microsecond. Hãy assert theo contract precision; đọc `OffsetDateTime` từ JDBC rồi `toInstant()` để không phụ thuộc timezone hiển thị của DB session.

`TIMESTAMPTZ` lưu instant, **không lưu tên IANA timezone ban đầu**. Nếu cần audit cả zone ID của người dùng, cần field riêng và contract tương ứng. Không so sánh SQL text output với timestamp chứa `+07:00` nếu yêu cầu thực là cùng instant UTC.

### 12.3. Transaction time khác wall-clock time

Trong một transaction dài, nhiều câu INSERT có `DEFAULT CURRENT_TIMESTAMP` có thể mang cùng timestamp đầu transaction. Đây không nhất thiết là bug. Nếu nghiệp vụ cần thời điểm chính xác từng statement/event, phải chọn hàm thời gian tương ứng và ghi rõ contract.

**Chẩn đoán:** khi audit timestamps giống nhau, kiểm tra source function và transaction boundary trước khi thêm `sleep` vào test.

## 13. Generated values trong UPDATE, UPSERT và trigger

Không phải mọi câu ghi đều là INSERT thuần.

### 13.1. Update thường

```sql
UPDATE purchase_order
SET quantity = 3
WHERE request_id = ?
RETURNING id, quantity, line_total, updated_at, revision;
```

Ở schema mục 6, computed column phản ánh quantity mới; trigger tăng revision. Đây là cách tốt để test rằng **giá trị DB-generated sau update** đã được đồng bộ.

### 13.2. UPSERT

```sql
INSERT INTO purchase_order (
    request_id, customer_id, sku, quantity, unit_price
)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT (request_id)
DO UPDATE SET quantity = EXCLUDED.quantity
RETURNING id, quantity, line_total, revision;
```

Trường hợp conflict kích hoạt UPDATE có thể làm tăng revision, kể cả khi quantity thực tế giống cũ nếu trigger không kiểm tra thay đổi. Đây là quyết định nghiệp vụ cần ghi rõ: upsert retry idempotent có được phép tạo một audit update mới không?

**Không dùng** `getGeneratedKeys`/`RETURNING` trả ID để suy rằng row vừa được tạo mới. Với `ON CONFLICT DO UPDATE`, có thể là một row cũ được sửa; với `DO NOTHING` có thể không có row nào được trả. Test idempotency phải phân biệt **insert mới, update và no-op**, không chỉ nhìn thấy ID hợp lệ.

### 13.3. Trigger có thể bị bypass bởi cơ chế ngoài lifecycle ORM

Một bulk update dùng JPQL/native SQL thường không kích hoạt JPA entity callbacks, nhưng DB trigger vẫn xử lý nếu câu SQL cập nhật đúng cột và trigger enabled. Ngược lại, một event listener trong ứng dụng có thể chỉ chạy khi đi qua repository API nhất định.

Hãy thêm test **hai đường ghi** nếu ứng dụng dùng cả JPA và JDBC:

- Ghi qua JPA repository → auditing callbacks/DB trigger theo thiết kế.
- Ghi qua JDBC/native update → xác nhận DB trigger vẫn áp dụng, còn JPA callback không bị ngộ nhận là đã chạy.

## 14. Transaction rollback, sequence gaps và audit side effects

### 14.1. Sau rollback, row không tồn tại dù ID đã cấp

```text
BEGIN
  INSERT purchase_order (...) RETURNING id = 801
  INSERT downstream_table (...) -> ERROR
ROLLBACK

SELECT * FROM purchase_order WHERE id = 801 -> không có row

INSERT purchase_order (...) RETURNING id = 802 hoặc số khác
```

ID 801 có thể bị tiêu thụ vì sequence không rollback; bản ghi thì đã rollback. Điều test cần bảo vệ:

1. Khi transaction thất bại, **row nghiệp vụ không được commit**.
2. DB defaults/trigger trong cùng transaction cũng không để lại row thay đổi đã rollback.
3. ID sequence có thể nhảy: đây không phải partial commit.
4. Nếu có audit ghi bằng `REQUIRES_NEW` hoặc một external service, side effect đã commit ở resource khác không tự biến mất.

Không viết `assertThat(nextId).isEqualTo(failedId)`. Một rollback test đúng nên query theo requestId/business key và assert trạng thái persistence cuối.

### 14.2. Audit history bằng transaction riêng

Một `AuditService` chạy `REQUIRES_NEW` có thể ghi bản ghi “attempted” ngay cả khi transaction business rollback. Đây có thể là yêu cầu hệ thống, nhưng không phải rollback của toàn bộ database. Test phải nêu rõ:

- `purchase_order` row không tồn tại sau lỗi.
- `audit_attempt` có hoặc không, tùy hợp đồng.
- Audit ghi “attempted”, không giả làm “order committed”.

### 14.3. Outbox không tự đồng nghĩa event đã publish

Nếu ứng dụng ghi outbox row trong cùng transaction với order, DB-generated event ID/timestamp phải được kiểm tra như dữ liệu persistence riêng. Sau commit, relay publish Kafka; nếu rollback, outbox row cùng transaction phải mất. Nhưng Kafka event đã phát ra trước rollback không bị PostgreSQL tự thu hồi.

Với integration test HTTP → PostgreSQL → messaging, phân biệt:

- Generated key/audit field của **row order**.
- Generated value/id của **row outbox**.
- Message key/event ID trên Kafka.
- Consumer projection state sau processing.

Chỉ assert order ID không null chưa đủ chứng minh sự kiện có đúng correlation hoặc audit metadata.

## 15. Optimistic locking và trường `revision`

Một số hệ thống dùng `revision`/`version` để phát hiện concurrent updates. Trong JPA:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

Khi JPA/Hibernate quản lý version, nó thường đưa version vào điều kiện UPDATE để phát hiện lost update. Nếu database cũng có trigger **tự tăng chính cột version**, ORM và DB có thể xung đột về giá trị mong đợi.

### Quy tắc thiết kế

- **ORM-owned version:** Hibernate là nguồn tăng version; DB cột/version mapping phù hợp, không có trigger tăng riêng cùng trường.
- **DB-owned revision:** trigger tăng revision và ứng dụng đọc lại; muốn dùng làm optimistic lock phải thiết kế câu UPDATE dạng compare-and-swap hay mapping provider-specific chuẩn xác.
- **Audit revision không phải luôn là optimistic lock:** việc trigger tăng số 1 không tự chứng minh hai người dùng cập nhật đồng thời sẽ được phát hiện.

### Test lost update cần có hai transaction thật

Không đủ để gọi `repository.save` hai lần trong một persistence context. Cần:

1. Hai transaction đọc cùng version ban đầu.
2. Transaction thứ nhất commit update.
3. Transaction thứ hai cố update với version cũ.
4. Assert transaction thứ hai bị từ chối hoặc retry theo contract.
5. Query row cuối: dữ liệu hợp lệ và version tăng đúng.

Đó là test concurrency riêng, khác với test `id/generated values` trong mục 7. Không tạo race condition bằng `Thread.sleep`, dùng barrier/latch/transaction coordination có giới hạn khi cần tính tái lập.

## 16. Những lỗi phổ biến khi kiểm thử generated values và auditing

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra tiếp |
|---|---|---|
| `id` có trên entity nhưng DB không có row | Transaction rollback sau khi ID được cấp | Transaction boundary, exception, query sau rollback. |
| Hai ID không liên tiếp | Sequence caching, rollback, concurrency, pool allocation | Không assert ID liên tiếp; xác minh uniqueness/business key. |
| `createdAt == null` ngay sau `save()` | DB default chạy nhưng ORM chưa reload | Mapping `insertable=false`, flush, refresh, generated-value strategy. |
| DB `created_at` bị NULL | ORM truyền NULL explicit hoặc default/migration thiếu | SQL INSERT thực, schema default, nullability. |
| `updated_at` không đổi khi JDBC update | Auditing chỉ chạy JPA callback, không có trigger | SQL path, listener/trigger, audit ownership. |
| `updated_at` giống `created_at` | PostgreSQL transaction timestamp và precision | Time function, transaction boundary, đừng chỉ dựa vào `isAfter`. |
| `line_total` trên entity null, DB lại đúng | Generated column không được ORM refresh | `insertable=false/updatable=false`, reload. |
| INSERT vào `line_total` lỗi | PostgreSQL `GENERATED ALWAYS` không cho ghi tùy ý | Kiểm tra ORM insert columns, migration. |
| Update xong `revision` nhảy hai lần | ORM `@Version` và trigger cùng tăng hoặc update chạy hai lần | SQL logs, owner của revision, retry. |
| Audit actor luôn là `system` | `AuditorAware` fallback sai, security principal không truyền | Auth context, actor injection, mocked vs live HTTP. |
| Chạy riêng pass, suite fail | Shared fixture/key, Spring context cache, container lifecycle | RequestId, schema, context/DB URL, cleanup. |
| Test qua H2 pass, PostgreSQL fail | Engine default/identity/trigger/SQL dialect khác | Testcontainers PostgreSQL, migration thật. |
| HTTP trả generated field cũ | DTO map entity trước khi reload/commit | Transaction order, refresh/RETURNING, response mapping. |
| Kafka event có timestamp khác DB | Publisher dùng `Instant.now()` riêng, schema mapping sai | Source of truth, outbox snapshot, event payload. |

**Đọc đúng log:** nếu Testcontainers không start được, chưa có bằng chứng generated-value logic sai. Nếu migration thiếu trigger, lỗi nằm ở schema/deployment. Nếu migration đúng nhưng ORM đưa NULL vào cột DEFAULT, lỗi nằm ở mapping/SQL generation. Nếu DB đúng nhưng response sai, lỗi nằm ở bước đồng bộ entity/DTO hoặc serialization.

## 17. Quản lý fixture và CI để test không “xanh giả”

### 17.1. Fixture được định danh và cleanup rõ ràng

- Mỗi test có `requestId`/`customerId` riêng, không hard-code một PK sinh tự động.
- Query theo business key hoặc ID **được trả về thực tế**.
- Không giả định bảng test luôn rỗng, ID bắt đầu từ 1 hay sequence reset khi cleanup.
- Dọn theo đúng khóa test, không `TRUNCATE` bảng dùng chung khi chạy song song.
- Nếu có FK/outbox/consumer, cleanup phải bao phủ side effect và thứ tự FK hoặc dùng schema/container riêng.

### 17.2. Giữ migration trong bài test

Không tự dùng một `CREATE TABLE` khác schema production rồi tuyên bố ORM production hoạt động đúng. Với Testcontainers, cho Spring Boot/Flyway/Liquibase chạy migration thật; verify cột identity, default, generated expression, trigger và constraint đúng. Nếu dự án hỗ trợ nhiều database engines, tạo test tương ứng với mỗi engine được hỗ trợ thay vì áp dụng syntax PostgreSQL cho H2 rồi giả định tương thích.

### 17.3. Đừng để `@Transactional` của JUnit che commit

`@DataJpaTest` có rollback test mặc định; phù hợp test mapping, nhưng nếu mục tiêu là **generated values còn tồn tại sau commit**, phải có transaction boundary thật và readback sau commit. Với `@SpringBootTest(RANDOM_PORT)`, HTTP server xử lý ở luồng khác và test-managed transaction của JUnit không tự rollback dữ liệu server.

### 17.4. Kiểm soát thời gian và timezone

- Chọn `Instant`/`OffsetDateTime` tương ứng với `TIMESTAMPTZ`.
- Giữ nguồn thời gian rõ: Java `Clock` hay DB timestamp function.
- Tránh test `updatedAt > createdAt` với một sleep tùy ý.
- Với Spring auditing, inject Clock/DateTimeProvider thử nghiệm nếu cần timestamp chính xác.
- Với DB auditing, test theo invariant/precision đã đặc tả và dùng DB clock thực.

### 17.5. Cổng chất lượng trên CI

- Job phải thực sự chạy task/plugin integration test, không chỉ compile hoặc unit test.
- Báo cáo JUnit XML không được có required test bị skip vì Docker thiếu.
- PostgreSQL image/tag được chọn có chủ đích và migration chạy thành công.
- Khi fail, giữ requestId, image/version, migration identifiers, SQLState, exception root cause, generated values đã trả về và kết quả readback.
- Redact credentials, token và PII khỏi artifacts.
- Không gọi `BUILD SUCCESSFUL` là bằng chứng rằng `PurchaseOrderDatabaseValuesIT` đã thực thi nếu class không được discovery.

## 18. Thực hành: tìm lỗi trong ba cơ chế sinh dữ liệu

**Bối cảnh:** ứng dụng Spring Boot có `POST /api/orders`. Controller gọi `OrderService`, service lưu JPA entity vào PostgreSQL Testcontainers, sau đó trả response chứa `id`, `lineTotal` và `createdAt`. Một background job khác sửa quantity bằng JDBC.

### Tình huống A — Response `lineTotal == null`

**Given:** client gửi quantity = 2, unitPrice = 12.50.

**When:** PostgreSQL tính `line_total` bằng generated column, ORM persist entity và controller trả DTO ngay.

**Observed:** DB lưu 25.00 nhưng response chứa `lineTotal: null`.

**Yêu cầu:** giải thích vì sao database đúng còn entity chưa có giá trị, đề xuất `flush` + `refresh` hoặc mapping generated-values thích hợp, và tạo hai assertions: HTTP response == 25.00; PostgreSQL `line_total == 25.00`.

**Gợi ý:** xem `@Column(insertable=false, updatable=false)`, SQL INSERT/RETURNING, Hibernate version. Không giải quyết bằng cách xóa generated column rồi tính lại `lineTotal` trong test để mong expected trùng.

### Tình huống B — `updatedAt` không đổi sau JDBC update

**Given:** JPA auditing có `@LastModifiedDate` trên entity. Background job gọi `jdbc.update("UPDATE purchase_order SET quantity=? ...")`.

**Observed:** quantity thay đổi nhưng `updated_at` không đổi.

**Yêu cầu:** phân biệt JPA callback với DB trigger. Nếu mọi SQL writer phải cập nhật timestamp, hãy chọn trigger phù hợp; nếu chỉ JPA writes cần audit, làm rõ giới hạn. Thêm test JDBC update qua PostgreSQL để xác minh behavior thay vì chỉ mock repository.

### Tình huống C — ID nhảy sau rollback

**Given:** một lần INSERT lấy `id=500` nhưng transaction thất bại sau đó, nên row không commit. Lần INSERT tiếp theo được `id=501` hoặc số khác.

**Observed:** test assert ID phải liên tiếp với row đã commit trước đó và fail.

**Yêu cầu:** giải thích vì sao sequence có gap là bình thường; sửa assertions theo business key, unique ID và trạng thái row sau commit/rollback. Không reset sequence toàn suite chỉ để test có ID cố định.

### Bài nâng cao: audit actor và optimistic locking

Thêm yêu cầu hai người dùng sửa cùng order:

- Actor A tạo order: `created_by=A`.
- Actor B sửa quantity: `updated_by=B`, `created_by` phải giữ A.
- Hai transaction cùng đọc version cũ: chỉ một update được commit theo optimistic locking contract.

Phải chọn rõ owner của `version`: ORM hay DB; không để cả trigger và `@Version` cùng tăng cùng cột thiếu kiểm soát. Dùng fixture auth/transaction thật, không cần token thực.

### Phiếu thiết kế assertions

| Boundary | Input hoặc trigger | Kỳ vọng |
|---|---|---|
| HTTP request | `requestId`, quantity, unitPrice | Hợp lệ, không truyền generated ID/audit |
| PostgreSQL INSERT | Bỏ `id`, `line_total`, audit fields | ID positive, total đúng, timestamps non-null |
| JPA lifecycle | Persist → flush → refresh | Entity nhận DB-generated values theo mapping |
| Transaction commit | Kết thúc transactional service | Query độc lập thấy row đúng |
| PostgreSQL UPDATE | quantity từ 2 thành 3 | total 37.50, revision +1, created_at không đổi |
| Auditing actor | Auth principal khác nhau | created_by giữ actor đầu, updated_by theo lần sửa |
| Transaction rollback | Lỗi sau INSERT | Row không tồn tại; sequence gap được phép |
| Kafka/outbox (nếu có) | Publish sau commit | Event ID/correlation/audit metadata theo contract |

**Tiêu chí hoàn thành:** test có ít nhất một assertion trên **PostgreSQL thật** và không nhầm field của entity đang managed với row đã commit; phạm vi JPA, JDBC, HTTP và broker được phát biểu chính xác.

## 19. Checklist review trước khi merge

- [ ] Đã chỉ rõ mỗi generated field thuộc owner nào: application, ORM hay database?
- [ ] Primary key dùng IDENTITY, SEQUENCE hoặc UUID theo migration và mapping đồng nhất?
- [ ] Không assert ID bắt đầu từ 1, liên tiếp hoặc không có gap sau rollback?
- [ ] Nếu DB tạo default, ORM có bỏ cột khỏi INSERT thay vì truyền NULL?
- [ ] Generated column có `insertable=false/updatable=false` hoặc mapping phù hợp?
- [ ] Có kiểm tra SQL `RETURNING`/JDBC generated keys và cách sync entity với DB?
- [ ] Test phân biệt `persist`, `flush`, `refresh` và `commit`?
- [ ] Sau commit, có query DB theo khóa chính/business key để xác minh trạng thái thật?
- [ ] `created_at` được tạo đúng lúc và không đổi khi update?
- [ ] `updated_at` được cập nhật qua mọi write path cần audit (JPA/JDBC/native)?
- [ ] Đã xác định PostgreSQL time function, precision và timezone contract?
- [ ] `created_by`/`updated_by` lấy actor thật của scenario, không mặc định tài khoản hệ thống sai?
- [ ] Không dùng đồng thời JPA auditing và DB trigger ghi cùng field thiếu chiến lược?
- [ ] Nếu dùng `@Version`, không có trigger cùng tăng version trái mapping?
- [ ] Có test rollback sau khi ID đã cấp, không coi sequence gap là lỗi?
- [ ] Nếu có outbox/Kafka, đã phân biệt DB-generated fields và published message?
- [ ] Fixture có ID riêng, cleanup đúng bảng/FK và không đụng dữ liệu test khác?
- [ ] PostgreSQL Testcontainers chạy migration thật, không vô tình chuyển sang H2?
- [ ] Test không “xanh giả” vì JUnit rollback, mock repository hoặc bị build skip?
- [ ] Log CI đủ đọc root cause mà không tiết lộ secret hoặc dữ liệu nhạy cảm?

## 20. Câu hỏi tự kiểm tra

**1. Entity có `id` sau `persist()` có chứng minh row đã commit không?** Không. ID có thể được cấp trước commit; transaction vẫn có thể rollback và row không tồn tại.

**2. Tại sao ID theo sequence có thể bị nhảy sau rollback?** Vì PostgreSQL sequence allocation không rollback như các row của transaction và có thể có caching/concurrency.

**3. Khác biệt chính giữa `IDENTITY` và `SEQUENCE` đối với ORM?** IDENTITY thường liên quan việc INSERT để DB trả ID, còn SEQUENCE có thể cấp ID trước INSERT; chi tiết phụ thuộc provider/dialect.

**4. `DEFAULT CURRENT_TIMESTAMP` có tự cập nhật `updated_at` mỗi lần UPDATE không?** Không. Default chủ yếu áp dụng khi INSERT bỏ cột; UPDATE cần cơ chế riêng như trigger hoặc application auditing.

**5. Nếu INSERT đặt explicit `NULL` vào cột có DEFAULT, DB có tự dùng default không?** Không theo hành vi thông thường; default chỉ dùng khi cột được bỏ qua hoặc dùng từ khóa DEFAULT.

**6. Generated column có cho phép ORM tự ghi giá trị khác biểu thức không?** Không với `GENERATED ALWAYS` theo schema; mapping cần không INSERT/UPDATE cột đó.

**7. Vì sao cần `refresh` sau `flush` khi database tạo cột?** Flush gửi SQL nhưng entity chưa chắc có giá trị DB mới; refresh/reload lấy trạng thái thực từ database.

**8. `refresh` có đồng nghĩa transaction đã commit không?** Không. Nó đọc lại trong persistence context/transaction hiện tại; phải kiểm tra sau commit nếu muốn bằng chứng durability.

**9. JPA `@LastModifiedDate` có chạy khi một job dùng `JdbcTemplate.update(...)` không?** Không mặc định, vì JDBC không đi qua JPA lifecycle callbacks.

**10. DB trigger có tự biết người dùng đăng nhập HTTP không?** Không. Phải truyền actor context vào DB transaction/session một cách an toàn hoặc để ứng dụng quản lý actor audit.

**11. Có nên assert `updated_at > created_at` sau hai lệnh liên tiếp cực nhanh?** Không nên như tiêu chí duy nhất; precision và clock có thể gây flaky. Dùng invariant nghiệp vụ/revision và policy thời gian rõ.

**12. `CURRENT_TIMESTAMP` trong PostgreSQL có phải clock thời gian thực thay đổi mỗi lần gọi không?** Không; nó phản ánh timestamp của transaction. `clock_timestamp()` là lựa chọn khác khi cần wall-clock time.

**13. Vì sao không để DB trigger và Hibernate `@Version` cùng tăng cùng cột version?** Hai owner có thể làm version lệch và optimistic locking sai; cần một chiến lược sở hữu nhất quán.

**14. Nếu DB row đúng nhưng HTTP response thiếu `lineTotal`, lỗi thường ở đâu?** Ở đồng bộ giá trị DB-generated về ORM/DTO hoặc thời điểm mapping response, không nhất thiết ở computed column.

**15. Trong một bài kiểm thử tích hợp, dấu hiệu mạnh nhất chứng minh giá trị đã được lưu là gì?** Query đúng PostgreSQL datasource **sau transaction đã commit** và assert giá trị theo hợp đồng, không chỉ dựa vào object còn managed.

**Kết luận:** Generated key, auditing và giá trị database-generated là một hợp đồng giữa **application, ORM, transaction manager và PostgreSQL**. Muốn kiểm thử đáng tin, phải xác định chủ thể tạo từng field, không nhầm cấp ID/flush với commit, đồng bộ entity với giá trị do DB sinh, kiểm tra auditing đúng đường ghi và chấp nhận sequence gap sau rollback. Kết hợp JUnit/Spring TestContext, Testcontainers, fixture và readback sau commit sẽ biến những giả định về `@GeneratedValue`, `DEFAULT` hay trigger thành bằng chứng persistence thực sự có thể lặp lại trong CI.
