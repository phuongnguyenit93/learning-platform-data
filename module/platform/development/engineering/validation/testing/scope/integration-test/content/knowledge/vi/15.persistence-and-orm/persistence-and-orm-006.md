# Constraint, nullability và lỗi toàn vẹn dữ liệu

> **Chương:** Persistence và ORM  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học thực hành JUnit, Spring TestContext, Testcontainers, fixture và transaction nhằm kiểm chứng dữ liệu thực sự được database chấp nhận hoặc từ chối.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt validation ở API/domain/ORM với constraint được thực thi tại database; xác định lớp nào là nguồn bảo đảm cuối cùng cho tính toàn vẹn dữ liệu.
2. Đọc và thiết kế các constraint phổ biến: `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, composite constraint, partial/functional unique index và deferred constraint.
3. Hiểu SQL `NULL` và logic ba giá trị; tránh viết `CHECK` tưởng như chặn null nhưng thực tế vẫn cho phép.
4. Phân biệt `save`, `saveAndFlush`, `EntityManager.flush()` và transaction commit; biết vì sao constraint error có thể xuất hiện ở flush hoặc chỉ tại commit.
5. Dùng PostgreSQL Testcontainers và migration thực tế để kiểm chứng behavior của database thay vì dựa vào H2 hoặc mock repository.
6. Viết integration tests JUnit/Spring TestContext kiểm tra vi phạm constraint, SQLSTATE, tên constraint, transaction rollback và dữ liệu đã commit.
7. Kiểm chứng race condition của unique constraint khi hai transaction cùng insert, không dựa vào pre-check `existsBy...`.
8. Ánh xạ lỗi toàn vẹn dữ liệu thành API error có ý nghĩa, không làm lộ SQL, table/column hoặc thông tin nội bộ.
9. Phân biệt ORM cascade, database `ON DELETE`, bean validation và database constraint; hiểu các giới hạn của test-managed transaction.

## 2. Bài toán: ứng dụng báo hợp lệ nhưng database từ chối ghi

Một Order API nhận request tạo đơn:

~~~json
{
  "customerId": "e8c1dfb4-9d3b-41f6-a9ad-2b66d06b5f18",
  "externalRef": "WEB-2026-073",
  "totalMinorUnits": 125000,
  "items": [
    {"sku": "BOOK-73", "quantity": 2}
  ]
}
~~~

Giả sử ứng dụng có các rule:

- Mỗi order phải có customer tồn tại.
- `externalRef` phải duy nhất trong phạm vi customer.
- Tổng tiền không âm.
- Mỗi dòng hàng có quantity lớn hơn 0.
- Order không thể có trạng thái ngoài tập trạng thái được hỗ trợ.

Một lỗi có thể xuất hiện ở nhiều tầng:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Request validation]
    B -->|Invalid input| X[400 / 422]
    B -->|Valid| C[Domain service]
    C --> D[JPA / Hibernate]
    D --> E[SQL statement]
    E --> F[Database constraints]
    F -->|Accepted| G[Transaction commit]
    F -->|Rejected| H[SQLSTATE / constraint error]
    H --> I[Spring exception translation]
    I --> J[Domain/API error mapping]
    G --> K[201 Created]
~~~

Ví dụ quantity bằng 0 có thể bị request validation từ chối trước khi SQL chạy. Nhưng nếu một batch import, scheduled job, native SQL hoặc service khác bỏ qua API validation, database vẫn phải chặn quantity không hợp lệ. **Validation giúp trả lỗi sớm; database constraint bảo vệ dữ liệu trước mọi đường ghi.**

### 2.1. Câu hỏi trung tâm của integration test

Không chỉ hỏi “repository có ném exception không?”. Hãy xác định:

- SQL thực tế có được gửi đến đúng database không?
- Constraint nào từ chối và SQLSTATE là gì?
- Lỗi xảy ra ở statement, flush hay commit?
- Transaction đã rollback toàn bộ thay đổi chưa?
- Có row nào đã được ghi một phần không?
- API trả status/code nào và response có làm lộ chi tiết database không?
- Khi hai request cạnh tranh, database có giữ invariant không?

## 3. Constraint là hàng rào toàn vẹn ở database

Database constraint được kiểm tra cho mọi transaction ghi vào bảng, bất kể caller là JPA, JDBC, migration, batch job hay ứng dụng khác. Đó là lý do test cần kết nối database thật với schema/migration tương ứng.

| Constraint | Bảo đảm | Ví dụ |
|---|---|---|
| `PRIMARY KEY` | Mỗi row có identity duy nhất và không null | `orders.id` |
| `NOT NULL` | Cột bắt buộc có giá trị | `orders.customer_id` |
| `UNIQUE` | Không có hai giá trị/key trùng theo quy tắc index | `(customer_id, external_ref)` |
| `FOREIGN KEY` | Giá trị tham chiếu phải tồn tại theo match rule | `orders.customer_id -> customers.id` |
| `CHECK` | Biểu thức phải không FALSE | `quantity > 0` |
| `EXCLUSION` | Hai rows không được xung đột theo operator/range | Không đặt hai booking cùng resource/time |
| Unique/partial index | Duy nhất theo expression hoặc một subset | `lower(email)` hoặc active users |

### 3.1. Constraint khác validation annotation

`@NotNull`, `@Size`, `@Positive` từ Jakarta Bean Validation có thể chặn object trước SQL. `@Column(nullable = false)` mô tả mapping/schema metadata và có thể được dùng khi Hibernate sinh DDL. Nhưng nếu production schema được quản lý bằng Flyway/Liquibase, việc đặt annotation **không tự chứng minh** database đã có `NOT NULL`.

Ví dụ native SQL:

~~~sql
insert into orders(id, customer_id, total_minor_units)
values ('00000000-0000-0000-0000-000000000001',
        null, 1000);
~~~

Nếu database không có `NOT NULL`, lệnh này có thể thành công dù entity có annotation `@NotNull`. Tương tự, một ứng dụng khác không chạy bean validation vẫn có thể ghi dữ liệu sai.

### 3.2. Chọn nơi kiểm tra

- Request shape, message format và field-level feedback: API/contract validation.
- Quy tắc domain phụ thuộc nhiều object hoặc trạng thái: domain service/policy.
- Invariant cần bảo vệ trước mọi writer và race condition: database constraint.
- Mapping exception thành business/API error: application boundary.

Các lớp bổ trợ nhau; không nên loại bỏ database constraint chỉ vì controller đã validate.

## 4. SQL NULL và logic ba giá trị

SQL không chỉ có `TRUE` và `FALSE`; biểu thức có thể trả `UNKNOWN` khi một operand là `NULL`. Đây là nguồn lỗi phổ biến khi viết `CHECK`.

### 4.1. CHECK không tự động cấm NULL

Giả sử:

~~~sql
create table products (
    id uuid primary key,
    price_minor_units bigint check (price_minor_units > 0)
);
~~~

Insert `price_minor_units = NULL` có thể được chấp nhận: biểu thức `NULL > 0` là `UNKNOWN`, và PostgreSQL chỉ từ chối khi `CHECK` trả `FALSE`. Muốn bắt buộc giá phải có và lớn hơn 0, khai báo cả hai:

~~~sql
create table products (
    id uuid primary key,
    price_minor_units bigint not null,
    constraint ck_products_price_positive
        check (price_minor_units > 0)
);
~~~

**Quy tắc:** `CHECK (x > 0)` không tương đương `NOT NULL CHECK (x > 0)`.

### 4.2. UNIQUE và NULL

PostgreSQL mặc định cho phép nhiều `NULL` trong unique constraint/index vì các null được xem là distinct trong semantics mặc định. Ví dụ:

~~~sql
create table external_accounts (
    id uuid primary key,
    external_id text unique
);

insert into external_accounts values
 ('00000000-0000-0000-0000-000000000001', null),
 ('00000000-0000-0000-0000-000000000002', null);
~~~

Hai row trên có thể cùng tồn tại. Nếu business yêu cầu external ID bắt buộc, dùng `NOT NULL`. Nếu muốn null cũng được xem như một giá trị duy nhất, PostgreSQL 15+ hỗ trợ `UNIQUE NULLS NOT DISTINCT` (cần kiểm tra version production).

### 4.3. Foreign key và null

Với `MATCH SIMPLE` mặc định, foreign key có một hoặc nhiều component null có thể không yêu cầu row parent tương ứng. Vì vậy cột FK bắt buộc phải có `NOT NULL` nếu quan hệ là mandatory.

~~~sql
customer_id uuid not null
    references customers(id)
~~~

`FOREIGN KEY` chỉ bảo đảm tham chiếu hợp lệ khi key được cung cấp; nó không mặc định bắt buộc key phải được cung cấp.

### 4.4. IS NULL, IS NOT NULL và phép so sánh

Sai:

~~~sql
where deleted_at = null
~~~

Đúng:

~~~sql
where deleted_at is null
~~~

Trong test, đừng dùng `column = null` để tìm row hoặc kiểm tra optional field. SQL equality với NULL không trả TRUE; predicate có thể không match row nào.

## 5. Thiết kế schema minh họa cho Order Service

Migration PostgreSQL dưới đây mô tả các invariant cần kiểm thử:

~~~sql
create table customers (
    id uuid primary key,
    email varchar(320) not null,
    created_at timestamptz not null default now()
);

create unique index uq_customers_email_normalized
    on customers (lower(email));

create table orders (
    id uuid primary key,
    customer_id uuid not null,
    external_ref varchar(100) not null,
    total_minor_units bigint not null,
    status varchar(24) not null,
    created_at timestamptz not null default now(),

    constraint fk_orders_customer
        foreign key (customer_id)
        references customers(id)
        on delete restrict,

    constraint uq_orders_customer_external_ref
        unique (customer_id, external_ref),

    constraint ck_orders_total_nonnegative
        check (total_minor_units >= 0),

    constraint ck_orders_status
        check (status in (
            'PENDING', 'CONFIRMED',
            'CANCELLED', 'REJECTED'
        ))
);

create table order_lines (
    id uuid primary key,
    order_id uuid not null,
    sku varchar(120) not null,
    quantity integer not null,

    constraint fk_order_lines_order
        foreign key (order_id)
        references orders(id)
        on delete cascade,

    constraint ck_order_lines_quantity_positive
        check (quantity > 0)
);
~~~

Migration này tạo email không null và duy nhất theo lowercase; order tham chiếu customer tồn tại; external reference duy nhất trong phạm vi customer; tổng tiền không âm; status thuộc allowlist; order line phải có order và quantity dương; xóa order sẽ cascade các dòng hàng theo database FK rule.

### 5.1. Functional unique index

`uq_customers_email_normalized` dùng `lower(email)`, vì vậy `Alice@example.com` và `alice@example.com` xung đột. Một annotation `@Column(unique = true)` trên field `email` không mô tả đầy đủ functional index này. Migration là nguồn định nghĩa thực tế.

Nếu email được chuẩn hóa ở application trước khi lưu, vẫn nên kiểm chứng index bằng test gửi hai cách viết khác nhau. Application normalization và database uniqueness phải nhất quán về collation/case behavior.

### 5.2. Composite unique constraint

`UNIQUE (customer_id, external_ref)` cho phép hai customer khác nhau dùng cùng external reference, nhưng cấm một customer dùng trùng reference.

Test chỉ gửi hai order khác customer sẽ không kiểm chứng constraint. Scenario cần có **cùng customer ID và cùng externalRef**, sau đó một insert bị từ chối.

### 5.3. Partial unique index cho soft delete

Nếu chỉ các customer active mới cần email duy nhất:

~~~sql
create unique index uq_active_customer_email
    on customers (lower(email))
    where deleted_at is null;
~~~

Phần này giả định migration đã bổ sung cột `deleted_at` (ví dụ `timestamptz null`) vào bảng `customers`; cột này không nằm trong DDL cơ sở ở đầu bài.

Test cần chứng minh:

1. Hai active rows cùng email normalized không thể cùng tồn tại.
2. Một active và một soft-deleted row có thể tồn tại nếu contract cho phép.
3. Restore soft-deleted row phải bị từ chối nếu đã có active row trùng email.

Đây là behavior của partial index; không thể kiểm tra đúng bằng một `@Column(unique = true)` đơn giản.

## 6. ORM mapping không thay thế database schema

Một entity minh họa:

~~~java
import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "orders",
       uniqueConstraints = @UniqueConstraint(
           name = "uq_orders_customer_external_ref",
           columnNames = {"customer_id", "external_ref"}))
class OrderEntity {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;

    @Column(name = "external_ref",
            nullable = false, length = 100)
    private String externalRef;

    @Column(name = "total_minor_units", nullable = false)
    private long totalMinorUnits;

    @Column(name = "status", nullable = false, length = 24)
    private String status;

    protected OrderEntity() {}

    OrderEntity(UUID id, CustomerEntity customer,
                String externalRef, long totalMinorUnits,
                String status) {
        this.id = id;
        this.customer = customer;
        this.externalRef = externalRef;
        this.totalMinorUnits = totalMinorUnits;
        this.status = status;
    }
}
~~~

Mapping thể hiện ý định object model:

- `optional = false` mô tả association bắt buộc.
- `nullable = false` mô tả column mapping.
- `@UniqueConstraint` mô tả composite uniqueness cho schema generation/metadata.
- `long` không thể chứa null trong Java, nhưng database vẫn cần constraint cho writers khác.

### 6.1. Entity mapping và migration phải khớp

Nếu production dùng migration quản lý DDL, đừng dựa vào `ddl-auto=create` trong test để tạo schema thay thế. Hibernate `validate` có thể phát hiện một số mismatch mapping/schema, nhưng nó **không chứng minh mọi check/partial/functional index/trigger** đang tồn tại và có behavior đúng.

Integration test nên khởi động database với migrations thật (cùng phiên bản/đường migration được production sử dụng), rồi insert invalid rows để chứng minh DB thực sự từ chối.

### 6.2. Bean Validation và database exception là hai loại lỗi

Ví dụ:

~~~java
@NotNull
@Positive
@Column(name = "quantity", nullable = false)
private Integer quantity;
~~~

`@NotNull`/`@Positive` có thể được kích hoạt trước khi Hibernate gửi SQL, tùy lifecycle/configuration. Khi đó test đang kiểm tra validation layer, **chưa kiểm tra database NOT NULL/CHECK**. Muốn test DB constraint, có thể dùng JDBC/native SQL hoặc cấu hình test entity bypass bean validation để gửi SQL invalid có kiểm soát.

### 6.3. Phân biệt hai ConstraintViolationException

Tên exception có thể gây nhầm:

- `jakarta.validation.ConstraintViolationException`: vi phạm Bean Validation; thường có property path/message và có thể xảy ra trước SQL.
- `org.hibernate.exception.ConstraintViolationException`: Hibernate wrapper cho constraint violation ở database; thường giữ SQL exception và constraint name.
- `org.springframework.dao.DataIntegrityViolationException`: exception abstraction của Spring khi dịch lỗi integrity.

Test cần xác định **đúng tầng phát sinh**; đừng assert chỉ tên class chung hoặc message có từ “constraint”.

## 7. Dùng PostgreSQL Testcontainers để kiểm chứng schema thật

H2 in-memory hữu ích cho một số test nhanh, nhưng behavior constraint, index, SQL dialect, `NULLS NOT DISTINCT`, partial index, deferred constraint và SQLSTATE có thể khác PostgreSQL. Nếu production chạy PostgreSQL, integration test cần chạy PostgreSQL phù hợp.

### 7.1. Dependency minh họa

Với Gradle Groovy DSL và Spring Boot dependency management:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'

    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Quản lý version qua Spring Boot/Testcontainers BOM phù hợp; không tự chọn các version không tương thích.

### 7.2. PostgreSQL container được Spring quản lý

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Một repository integration test có thể import cấu hình:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc
    .AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class OrderConstraintIT {
    // Repositories, EntityManager, JdbcTemplate...
}
~~~

`@ServiceConnection` cần Spring Boot/Testcontainers version hỗ trợ và dependency `spring-boot-testcontainers`. Với version khác, dùng `@DynamicPropertySource` lấy `getJdbcUrl()`, username và password từ container. `Replace.NONE` bảo đảm test không bị thay datasource thành embedded database.

### 7.3. Chạy migration thật

Khi ứng dụng dùng Flyway/Liquibase, test context phải chạy migrations để tạo schema đúng. Nếu test tự tạo bảng bằng annotation hoặc Hibernate `create-drop`, có thể bỏ qua partial index/check/trigger/constraint đã được định nghĩa trong migration production.

Ghi lại PostgreSQL image/version và migration version khi test fail. Một image tag trôi nổi có thể thay đổi; với replay lâu dài, pin version/digest phù hợp.

## 8. Flush, commit và thời điểm constraint được kiểm tra

JPA có persistence context; gọi `repository.save(entity)` chưa chắc SQL đã được gửi ngay.

~~~java
OrderEntity saved = repository.save(order);
// SQL có thể vẫn chưa được flush tại đây.
entityManager.flush();
// Hibernate gửi SQL xuống database; immediate constraint có thể fail.
~~~

### 8.1. Bốn mốc cần phân biệt

| API/operation | Điều xảy ra | Constraint có thể được phát hiện? |
|---|---|---|
| `repository.save()` | Gắn entity vào persistence context | Có thể chưa gửi SQL |
| `saveAndFlush()` | Save và yêu cầu flush | Thường phát hiện immediate constraints |
| `EntityManager.flush()` | Synchronize persistence context với DB | Immediate constraints được kiểm tra |
| Transaction commit | Commit transaction | Deferred constraints và lỗi commit có thể xuất hiện |

### 8.2. Vì sao test không nên chỉ gọi save

Sai:

~~~java
assertThatThrownBy(() -> repository.save(invalidOrder))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

Nếu SQL chưa flush, không có exception tại dòng đó. Test có thể PASS sai nếu assertion được viết yếu hoặc không quan sát transaction kết thúc.

Đúng cho immediate constraint:

~~~java
assertThatThrownBy(() -> repository.saveAndFlush(invalidOrder))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

Nếu test cần chứng minh transaction commit, hãy gọi service transactional từ test không được bao bởi test-managed transaction và kiểm tra outcome sau transaction boundary.

### 8.3. Constraint error có thể đánh dấu transaction rollback-only

Sau một SQL integrity error, PostgreSQL transaction thường ở trạng thái aborted cho tới rollback. Không tiếp tục query/insert trong cùng transaction và kỳ vọng nó hoạt động. Hãy để transaction rollback, rồi mở transaction/connection mới để kiểm tra dữ liệu.

## 9. Test NOT NULL và CHECK constraint

Dùng một test cho mỗi scenario để một lỗi không làm hỏng transaction và assertions tiếp theo.

### 9.1. NOT NULL bằng JDBC

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@Import(PostgresITConfig.class)
class OrderNotNullIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void databaseRejectsNullCustomerId() {
        assertThatThrownBy(() ->
            jdbc.update("""
                insert into orders(
                    id, customer_id, external_ref,
                    total_minor_units, status
                ) values (?, ?, ?, ?, ?)
                """,
                UUID.randomUUID(),
                null,
                "it-null-" + UUID.randomUUID(),
                1000L,
                "PENDING"))
            .isInstanceOf(DataIntegrityViolationException.class);
    }
}
~~~

Đây là skeleton Spring-managed test: cần schema từ migration và test context có `JdbcTemplate`. Test không có test-managed `@Transactional` nên statement vi phạm được thực thi trong transaction JDBC riêng của nó.

### 9.2. CHECK quantity > 0

~~~java
@Test
void databaseRejectsNonPositiveOrderLineQuantity() {
    UUID orderId = insertValidOrderAndReturnId();

    assertThatThrownBy(() ->
        jdbc.update("""
            insert into order_lines(id, order_id, sku, quantity)
            values (?, ?, ?, ?)
            """,
            UUID.randomUUID(), orderId, "IT-SKU", 0))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

`insertValidOrderAndReturnId()` là fixture helper phải tạo customer và order hợp lệ đã commit trước khi insert invalid line. Nếu order fixture nằm trong test transaction đã rollback, FK error có thể xảy ra trước CHECK và test không còn kiểm tra đúng constraint. Đây là lý do cần fixture setup rõ và đúng thứ tự.

### 9.3. Test cả NULL và giá trị biên

Cho quantity:

- `NULL`: bị `NOT NULL` từ chối.
- `-1`: bị `CHECK (quantity > 0)` từ chối.
- `0`: bị `CHECK` từ chối.
- `1`: hợp lệ.
- Giá trị max theo kiểu/contract: kiểm tra overflow hoặc range nếu có constraint.

Đừng chỉ test một giá trị sai rồi kết luận mọi invalid input đã được bảo vệ.

## 10. Test UNIQUE và composite uniqueness

### 10.1. Duplicate external reference của cùng customer

~~~java
@Test
void rejectsDuplicateExternalReferenceForSameCustomer() {
    UUID customerId = insertCustomer("it-" + UUID.randomUUID());

    insertOrder(customerId, "WEB-73");

    assertThatThrownBy(() ->
        insertOrder(customerId, "WEB-73"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

`insertCustomer` và `insertOrder` là helper JDBC minh họa. Để assertion kiểm tra composite unique, giữ **cùng customer ID** và cùng external ref. Thử với customer khác sẽ hợp lệ theo schema đã nêu và không phải test duplicate.

### 10.2. Functional unique index không phân biệt hoa thường

~~~java
@Test
void rejectsEmailDuplicateAfterLowercaseNormalization() {
    insertCustomerWithEmail("Alice@example.com");

    assertThatThrownBy(() ->
        insertCustomerWithEmail("alice@example.com"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Nếu production database có collation/citext behavior khác, test theo đúng cấu hình đó. Functional index `lower(email)` chỉ minh họa case folding theo semantics PostgreSQL; không giả định mọi locale/collation giống nhau.

### 10.3. Nullable unique và NULLS NOT DISTINCT

Với unique mặc định:

- Nhiều row `external_id = NULL` có thể được chấp nhận.
- Hai row cùng non-null `external_id` bị từ chối.
- Nếu constraint là `UNIQUE NULLS NOT DISTINCT`, lần insert NULL thứ hai cũng bị từ chối.

Test phải gắn với DDL/PG version thật, không lấy behavior của H2 làm chuẩn.

## 11. Test FOREIGN KEY và quan hệ tham chiếu

### 11.1. Insert child với parent không tồn tại

~~~java
@Test
void rejectsOrderForUnknownCustomer() {
    assertThatThrownBy(() ->
        jdbc.update("""
            insert into orders(
                id, customer_id, external_ref,
                total_minor_units, status
            ) values (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            UUID.randomUUID(),
            "it-orphan-" + UUID.randomUUID(),
            500L,
            "PENDING"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Nếu `customer_id` vừa không tồn tại vừa null, PostgreSQL có thể báo `NOT NULL` trước; muốn test FK phải cung cấp UUID **không null nhưng không có parent**. Mỗi test chỉ nên vi phạm constraint mục tiêu để không phụ thuộc thứ tự check khi nhiều điều kiện cùng sai.

### 11.2. Xóa parent khi child còn tồn tại

Với `ON DELETE RESTRICT`, thử xóa customer còn order sẽ bị FK từ chối. Với `ON DELETE CASCADE`, xóa parent sẽ xóa child theo database rule. Với `ON DELETE SET NULL`, child giữ lại nhưng FK column trở thành NULL — vì vậy column không thể đồng thời `NOT NULL` nếu muốn thao tác này thành công.

Đừng suy ra behavior database từ `CascadeType.REMOVE` trong JPA. Đó là hai cơ chế khác nhau.

### 11.3. Composite foreign key

Nếu child tham chiếu cặp `(tenant_id, customer_id)`, phải kiểm tra cả hai cùng thuộc đúng parent. Chỉ tồn tại `customer_id` ở tenant khác không được xem là tham chiếu hợp lệ nếu composite FK yêu cầu cả cặp.

## 12. SQLSTATE và constraint name: assertion ổn định hơn error message

PostgreSQL cung cấp SQLSTATE cho nhóm lỗi:

| SQLSTATE | Ý nghĩa | Constraint thường liên quan |
|---|---|---|
| `23502` | `not_null_violation` | NOT NULL |
| `23503` | `foreign_key_violation` | FOREIGN KEY |
| `23505` | `unique_violation` | UNIQUE/unique index/PK |
| `23514` | `check_violation` | CHECK |
| `23P01` | `exclusion_violation` | EXCLUDE |

### 12.1. Lấy SQLSTATE từ cause chain

~~~java
import java.sql.SQLException;

static String findSqlState(Throwable failure) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (current instanceof SQLException sql) {
            return sql.getSQLState();
        }
    }
    return null;
}
~~~

Với driver có dùng `SQLException.getNextException()`, có thể mở rộng helper để duyệt cả chuỗi exception đó; ví dụ trên minh họa cause chain phổ biến của Spring/Hibernate, không phải bộ phân tích mọi wrapper của mọi driver.

Ví dụ:

~~~java
assertThatThrownBy(() -> insertDuplicateOrder(customerId, ref))
    .satisfies(error -> {
        assertThat(findSqlState(error)).isEqualTo("23505");
    });
~~~

Đừng assert nguyên message như `duplicate key value violates...`; message có thể thay đổi theo driver, locale, schema và phiên bản database.

### 12.2. Constraint name hữu ích cho diagnostics

PostgreSQL error detail thường có tên constraint/index. Hibernate wrapper có thể cung cấp `getConstraintName()`. Có thể ghi tên constraint trong test diagnostics để biết chính xác rule nào bị vi phạm.

Nhưng API response production không nên trả raw table/constraint/index name hoặc SQL. Test nội bộ có thể assert constraint name nếu đó là contract migration cần giữ; phần lớn behavior tests nên ưu tiên SQLSTATE và business outcome.

### 12.3. Không nhầm exception cùng tên

`jakarta.validation.ConstraintViolationException` khác `org.hibernate.exception.ConstraintViolationException`. Nếu test mong SQLSTATE `23505` mà nhận Jakarta validation exception, SQL chưa được gửi; test đang dừng ở tầng validation.

## 13. Deferred constraints: lỗi chỉ xuất hiện tại commit

PostgreSQL hỗ trợ constraint có thể trì hoãn đến cuối transaction:

~~~sql
create table deferred_parents (
    id uuid primary key
);

create table deferred_children (
    id uuid primary key,
    parent_id uuid not null,
    constraint fk_deferred_child_parent
        foreign key (parent_id)
        references deferred_parents(id)
        deferrable initially deferred
);
~~~

Ví dụ dùng bảng riêng để không bị một FK không-deferred khác trên `orders` kiểm tra trước. Với `DEFERRABLE INITIALLY DEFERRED`, thao tác insert child trước parent có thể tạm thời được chấp nhận trong transaction; constraint được kiểm tra khi commit hoặc khi gọi `SET CONSTRAINTS ... IMMEDIATE`.

### 13.1. Vì sao flush không đủ?

`EntityManager.flush()` gửi SQL xuống database, nhưng constraint deferred chưa nhất thiết được kiểm tra. Test chỉ assert `flush()` thành công không chứng minh transaction commit sẽ thành công.

### 13.2. Test commit failure bằng TransactionTemplate

Ví dụ skeleton cần `PlatformTransactionManager`, `JdbcTemplate` và test method **không có test-managed `@Transactional`**:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.transaction.support.TransactionTemplate;

@Test
void deferredForeignKeyFailsAtCommit() {
    assertThatThrownBy(() ->
        transactionTemplate.execute(status -> {
            jdbc.update("""
                insert into deferred_children(id, parent_id)
                values (?, ?)
                """,
                UUID.randomUUID(), UUID.randomUUID());

            // Chưa có parent; deferred FK chưa bị kiểm tra ở đây.
            return null;
        }))
        .satisfies(error -> {
            assertThat(findSqlState(error)).isEqualTo("23503");
        });
}
~~~

`TransactionTemplate.execute` hoàn tất callback rồi commit trước khi trả về; lỗi deferred có thể phát sinh trong giai đoạn commit. Exception wrapper cụ thể tùy Spring transaction manager/driver; test cần tìm SQLSTATE trong cause chain. Nếu test bị bao ngoài bởi test-managed transaction, `TransactionTemplate` có thể join transaction đó và commit chưa xảy ra khi callback kết thúc.

### 13.3. Ép constraint kiểm tra ngay trong transaction

Có thể dùng:

~~~sql
set constraints fk_deferred_child_parent immediate;
~~~

Thao tác này yêu cầu PostgreSQL kiểm tra constraint deferred ngay tại thời điểm gọi. Đây là cách hữu ích khi test muốn quan sát lỗi trong transaction mà không đợi commit; sau khi set immediate, constraint giữ mode đó cho phần còn lại của transaction trừ khi đổi lại.

## 14. Kiểm tra race condition: pre-check không thay unique constraint

Một implementation dễ sai:

~~~java
if (!repository.existsByCustomerIdAndExternalRef(
        customerId, externalRef)) {
    repository.save(order);
}
~~~

Hai requests có thể cùng đọc `exists = false` rồi cùng insert. Pre-check cải thiện thông báo sớm nhưng **không bảo đảm uniqueness**. Database unique constraint là điểm đồng bộ cuối cùng.

### 14.1. Kịch bản hai transaction cạnh tranh

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as PostgreSQL
    A->>DB: SELECT exists(ref) -> false
    B->>DB: SELECT exists(ref) -> false
    A->>DB: INSERT order(ref)
    B->>DB: INSERT order(ref)
    DB-->>A: INSERT accepted
    DB-->>B: waits/conflict
    A->>DB: COMMIT
    DB-->>B: SQLSTATE 23505
~~~

Thứ tự chính xác phụ thuộc scheduling; invariant cuối cùng là chỉ một row tồn tại cho key unique.

### 14.2. Integration test cạnh tranh bằng transaction riêng

~~~java
@Test
void uniqueConstraintProtectsAgainstConcurrentInserts()
        throws Exception {
    String ref = "it-race-" + UUID.randomUUID();
    UUID customerId = insertCommittedCustomer();

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Boolean> insert = () -> {
        try {
            transactionTemplate.executeWithoutResult(status -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError(
                            "start barrier timed out");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(ex);
                }
                insertOrder(customerId, ref);
            });
            return true;
        } catch (DataIntegrityViolationException ex) {
            assertThat(findSqlState(ex)).isEqualTo("23505");
            return false;
        }
    };

    try {
        Future<Boolean> a = pool.submit(insert);
        Future<Boolean> b = pool.submit(insert);

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        List<Boolean> results = List.of(
            a.get(10, TimeUnit.SECONDS),
            b.get(10, TimeUnit.SECONDS));

        assertThat(results.stream().filter(Boolean::booleanValue))
            .hasSize(1);
        assertThat(countOrders(customerId, ref)).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
~~~

Đây là skeleton cần helpers, imports và fixture customer đã commit. Test method không được chạy trong test-managed transaction để hai worker có transaction độc lập và kết quả cuối có thể query sau commit. Khi một transaction insert trùng key đang được transaction khác giữ, PostgreSQL có thể đợi transaction kia commit/rollback rồi mới quyết định kết quả.

### 14.3. Vì sao không assert thread nào thắng?

Không có guarantee thread A luôn thắng. Test chỉ nên assert invariant: **một insert commit, một insert nhận unique violation, một row cuối cùng**. Đừng assert thứ tự thread hoặc timing millisecond nếu business contract không quy định.

## 15. API error mapping: không trả raw database exception cho client

Database có thể báo unique/FK/check/not-null error; API cần chuyển thành lỗi nghiệp vụ phù hợp. Ví dụ:

| Lỗi DB | Business interpretation có thể dùng | API response tùy contract |
|---|---|---|
| Unique `23505` | External reference đã tồn tại | `409 Conflict` |
| FK `23503` | Customer/parent không tồn tại hoặc bị xóa cạnh tranh | `404`, `409` hoặc `422` theo API contract |
| Check `23514` | State/value không hợp lệ | `422 Unprocessable Content` hoặc domain validation error |
| Not null `23502` | Field bắt buộc bị thiếu trong đường ghi nội bộ | `400/422` nếu input; `500` nếu bug mapping/service |
| Deadlock `40P01` | Transaction conflict/transient | Retry policy nội bộ; không nhất thiết là 409 |
| Serialization failure `40001` | Concurrent transaction cần retry | Retry bounded theo policy |

Không map mọi `DataIntegrityViolationException` thành 409 một cách mù quáng. Một not-null violation do application bug khác với duplicate reference hợp lệ về mặt nghiệp vụ. Exception translator nên hiểu constraint/domain mapping và giữ response ổn định.

### 15.1. Tạo domain exception ở service boundary

~~~java
public Order createOrder(CreateOrderCommand command) {
    try {
        return repository.saveAndFlush(map(command));
    } catch (DataIntegrityViolationException ex) {
        if ("23505".equals(findSqlState(ex))) {
            throw new DuplicateExternalReferenceException(
                command.customerId(), command.externalRef(), ex);
        }
        throw ex;
    }
}
~~~

Ví dụ minh họa: trong thực tế SQLSTATE `23505` có thể đến từ nhiều unique constraints; nếu service có nhiều unique key, hãy phân biệt constraint name hoặc query business context an toàn. Không biến mọi duplicate bất kỳ thành duplicate external reference.

### 15.2. Controller advice trả error contract ổn định

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(DuplicateExternalReferenceException.class)
    ResponseEntity<ApiError> duplicate(
            DuplicateExternalReferenceException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "ORDER_REFERENCE_EXISTS",
                "External reference already exists"));
    }
}
~~~

`ApiError` là DTO ứng dụng định nghĩa. Không đưa SQLSTATE, SQL text, table name, constraint name, DB host hay credentials vào response client; chúng thuộc logs/diagnostics nội bộ đã redacted.

### 15.3. Integration test API + DB

Test qua MockMvc/HTTP thật cần chứng minh:

1. Request hợp lệ đầu tiên tạo order và trả 201.
2. Request thứ hai dùng cùng customer/external reference bị từ chối theo contract (ví dụ 409 và code `ORDER_REFERENCE_EXISTS`).
3. Database vẫn có đúng một order cho owner/key.
4. Outbox/event không được tạo trùng hoặc tạo sai khi request bị từ chối.
5. Response không chứa SQL/constraint internals.

Không gắn `@Transactional` lên test nếu mục tiêu là chứng minh hai request có commit/rollback thực sự. Query DB bằng connection độc lập sau mỗi request.

## 16. ORM cascade và database ON DELETE là hai cơ chế

| Cơ chế | Điều khiển bởi | Khi nào chạy | Quan sát trong test |
|---|---|---|---|
| `CascadeType.REMOVE` | JPA provider | Khi xóa entity qua EntityManager | ORM có thể phát DELETE child trước parent |
| `orphanRemoval = true` | JPA provider | Khi remove child khỏi relationship collection | ORM xóa orphan theo persistence lifecycle |
| `ON DELETE CASCADE` | Database FK | Khi bất kỳ SQL writer nào xóa parent | DB xóa child, kể cả native SQL |
| `ON DELETE RESTRICT/NO ACTION` | Database FK | Khi parent bị xóa lúc child còn tham chiếu | Database từ chối delete |
| `ON DELETE SET NULL` | Database FK | Khi parent bị xóa | FK child thành NULL; column phải cho phép |

### 16.1. Test database cascade bằng SQL trực tiếp

Nếu mục tiêu là `ON DELETE CASCADE`, hãy xóa parent bằng JDBC/native SQL và query child table sau commit. Xóa parent qua JPA có thể kích hoạt ORM cascade, khiến test PASS dù DDL database không có `ON DELETE CASCADE`.

Ngược lại, nếu muốn kiểm tra `orphanRemoval`, test cần dùng entity relationship, remove child khỏi collection và flush. Hai tests chứng minh hai contracts khác nhau.

### 16.2. Bulk delete/native SQL bypass ORM lifecycle

JPQL bulk delete và native SQL có thể bypass entity callbacks, cascade processing và persistence context synchronization. Nếu application dùng bulk operation, test cần query lại bằng context/connection mới hoặc clear persistence context; không đọc entity cũ rồi kết luận row còn.

## 17. Composite constraints, exclusion và range invariants

Ngoài các constraint cơ bản, một số domain cần invariant phức tạp hơn.

### 17.1. Composite CHECK

~~~sql
alter table order_lines
    add constraint ck_line_discount_range
    check (
        discount_minor_units >= 0
        and discount_minor_units <= line_total_minor_units
    );
~~~

Nếu hai cột có thể NULL, biểu thức có thể trả UNKNOWN. Nếu cả hai phải có, khai báo `NOT NULL` riêng. Test boundary: discount bằng 0, bằng line total, âm, lớn hơn line total và null theo schema.

### 17.2. Exclusion constraint cho booking không overlap

PostgreSQL có thể dùng range + exclusion constraint; ví dụ minh họa cần extension `btree_gist`:

~~~sql
create extension if not exists btree_gist;

create table room_bookings (
    id uuid primary key,
    room_id uuid not null,
    during tstzrange not null,
    constraint ex_room_booking_overlap
        exclude using gist (
            room_id with =,
            during with &&
        )
);
~~~

Hai booking cùng room có time range overlap sẽ bị từ chối. Test cần tạo hai ranges có giao nhau, hai ranges liền kề theo bound semantics, và hai rooms khác nhau. Range `[)` và `[]` cho kết quả boundary khác nhau; phải nêu contract rõ. PostgreSQL SQLSTATE cho exclusion violation là `23P01`.

### 17.3. Test invariant phải có dữ liệu không gây vi phạm phụ

Nếu test exclusion đồng thời dùng room không tồn tại hoặc range null, test có thể fail vì FK/NOT NULL trước khi kiểm tra overlap. Seed parent/reference hợp lệ và chỉ vi phạm **một invariant mục tiêu** trong mỗi test.

## 18. Transaction boundary và kiểm tra dữ liệu sau lỗi

Một database constraint failure thường làm transaction hiện tại không thể tiếp tục. Với PostgreSQL, sau lỗi statement, transaction đang ở trạng thái aborted cho tới rollback.

~~~text
BEGIN
  INSERT valid customer
  INSERT invalid order -> SQLSTATE 23505
  SELECT ... -> transaction aborted
ROLLBACK
~~~

### 18.1. Không bắt exception rồi tiếp tục query cùng transaction

Sai:

~~~java
@Transactional
void testDuplicate() {
    try {
        repository.saveAndFlush(duplicate);
    } catch (DataIntegrityViolationException ignored) {
        // Transaction có thể đã rollback-only/aborted.
    }
    repository.findAll(); // Không phải cách xác minh dữ liệu sau lỗi.
}
~~~

Hãy để test transaction kết thúc/rollback, rồi mở transaction mới để query. Hoặc dùng test không transaction, gọi service transactional riêng và query sau khi service đã return/throw.

### 18.2. Test setup phải commit nếu application thread cần đọc

Nếu test tạo customer fixture trong một test-managed transaction rồi gọi HTTP server thật trên thread khác, server có thể không nhìn thấy uncommitted customer. Request sau đó fail FK; test tưởng API/service sai nhưng setup chưa commit.

Với API/async integration test, tạo fixture bằng transaction riêng đã commit trước khi gọi boundary; cleanup sau khi assertions hoàn tất.

### 18.3. Savepoint không phải rollback toàn bộ workflow

Một số JDBC flows có thể dùng savepoint để recover một phần transaction, nhưng JPA/Hibernate persistence context và transaction manager có semantics riêng. Đừng nuốt constraint error trong service rồi tiếp tục dùng entity graph ở trạng thái không nhất quán. Khi cần recover một unique conflict, rollback transaction và mở transaction mới theo thiết kế idempotency/retry rõ ràng.

## 19. Constraint tests với JPA repository: flush, clear và assert DB truth

Một ví dụ focused `@DataJpaTest`:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class CustomerRepositoryConstraintIT {

    @Autowired CustomerRepository customers;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void persistsValidCustomerAndReadsDatabaseRowAfterFlushWithinTestTx() {
        CustomerEntity customer =
            new CustomerEntity(UUID.randomUUID(),
                "valid-" + UUID.randomUUID() + "@example.test");

        customers.saveAndFlush(customer);
        entityManager.clear();

        Integer count = jdbc.queryForObject(
            "select count(*) from customers where id = ?",
            Integer.class, customer.getId());

        assertThat(count).isEqualTo(1);
    }
}
~~~

`@DataJpaTest` mặc định bọc test trong transaction và rollback sau test. Ví dụ chứng minh insert/flush được database chấp nhận trong transaction test; nó **không** chứng minh dữ liệu được commit bền vững sau khi test kết thúc. `EntityManager.clear()` tránh first-level cache; JDBC query cùng test transaction vẫn nhìn thấy thay đổi chưa commit của transaction đó.

### 19.1. Khi nào cần test không transactional?

Dùng `@SpringBootTest` hoặc test configuration không gắn `@Transactional` cho test class/method khi muốn chứng minh:

- Service transaction commit/rollback trước khi method trả kết quả.
- API response phản ánh commit thực.
- Một connection khác đọc được row sau commit.
- Deferred constraint phát sinh tại commit.
- Async consumer thread đọc fixture đã commit.
- `REQUIRES_NEW` hoặc transaction propagation có semantics cần kiểm tra.

Không xóa transaction test mặc định của `@DataJpaTest` nếu mục tiêu chỉ là mapping/repository immediate constraint; chọn harness phù hợp với phát biểu muốn chứng minh.

## 20. SQL migration và schema drift

Constraint test chỉ có giá trị khi schema được tạo theo đúng nguồn quản lý. Những điểm cần kiểm tra:

- Flyway/Liquibase migration thực sự chạy trên PostgreSQL container.
- Không có `ddl-auto=create` âm thầm thay thế schema production.
- Tên constraint/index và expression đúng với migration.
- Partial index predicate đúng (ví dụ chỉ `deleted_at is null`).
- Column nullability, precision, collation và FK action đúng.
- Database version production hỗ trợ cú pháp constraint đã dùng.
- Test profile không tắt migration hoặc thay datasource sang H2.

### 20.1. Hibernate schema validation có giới hạn

`spring.jpa.hibernate.ddl-auto=validate` hữu ích để phát hiện một số khác biệt mapping/table/column. Nhưng không nên xem nó là bằng chứng mọi database constraint tồn tại. Một integration test có chủ đích phải thử **invalid insert/update/delete** và quan sát database từ chối đúng invariant.

### 20.2. Migration upgrade path cũng có thể là test

Nếu một migration thêm `NOT NULL` vào cột đã có dữ liệu, migration có thể fail khi production data chứa NULL. Một migration test có thể:

1. Tạo schema ở version trước.
2. Seed legacy rows bao gồm trường hợp biên.
3. Chạy migration upgrade.
4. Kiểm tra backfill/default và constraint mới.
5. Thử invalid write sau migration.

Đây là migration integration test; không thay thế test behavior của repository/service nhưng bảo vệ schema evolution.

## 21. Ma trận test cho constraint và ORM integrity

| ID | Given / When | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| DBI-01 | Insert NULL vào NOT NULL column | Bị từ chối | SQLSTATE `23502` |
| DBI-02 | Insert quantity = 0 | Bị CHECK từ chối | SQLSTATE `23514` |
| DBI-03 | Insert negative total | Bị CHECK từ chối | SQLSTATE `23514` |
| DBI-04 | Duplicate primary key | Bị từ chối | SQLSTATE `23505` |
| DBI-05 | Duplicate external ref cùng customer | Bị từ chối | SQLSTATE `23505` |
| DBI-06 | Cùng external ref khác customer | Được chấp nhận | Hai rows theo customer khác nhau |
| DBI-07 | Email trùng khác case | Bị functional index từ chối | SQLSTATE `23505` |
| DBI-08 | Nhiều NULL trong nullable unique | Theo PostgreSQL default, có thể chấp nhận | Query rows/DDL version |
| DBI-09 | FK trỏ parent không tồn tại | Bị từ chối | SQLSTATE `23503` |
| DBI-10 | Xóa parent khi child còn, RESTRICT | Bị từ chối | SQLSTATE `23503` |
| DBI-11 | Xóa parent với ON DELETE CASCADE | Child bị xóa | SQL query sau commit |
| DBI-12 | CHECK nhận NULL | Có thể chấp nhận nếu không có NOT NULL | Dữ liệu NULL tồn tại |
| DBI-13 | Deferred FK flush nhưng commit | Lỗi ở commit | TransactionTemplate/SQLSTATE |
| DBI-14 | Hai transaction insert cùng unique key | Một commit, một conflict | Một row cuối cùng |
| DBI-15 | Native SQL bỏ qua Bean Validation | DB vẫn từ chối | SQLSTATE từ database |
| DBI-16 | JPA orphanRemoval | ORM xóa orphan | Flush + query context mới |
| DBI-17 | Native DELETE với FK cascade | DB xóa child | JDBC query |
| DBI-18 | API duplicate reference | API trả business conflict | HTTP status/code + một row |
| DBI-19 | API constraint error | Không lộ SQL/constraint name | Response contract |
| DBI-20 | Migration upgrade thêm constraint | Legacy data được xử lý | Migration + invalid write test |
| DBI-21 | Partial unique active rows | Active duplicate fail, deleted row theo policy | Query và SQLSTATE |
| DBI-22 | Exclusion range overlap | Overlap fail | SQLSTATE `23P01` |

Không phải test suite nào cũng cần 22 cases. Chọn các constraint tồn tại trong schema thật, nhưng phải có ít nhất test positive và negative cho mỗi invariant quan trọng. Đừng chỉ test vi phạm; cần xác nhận dữ liệu hợp lệ vẫn được chấp nhận.

## 22. Antipatterns làm constraint test sai mục tiêu

### 22.1. Chỉ test annotation, không test database

`@NotNull` validation fail không chứng minh database có `NOT NULL`. Thêm JDBC/native SQL path để chứng minh DB enforcement.

### 22.2. Chỉ gọi save, không flush/commit

Constraint chưa được gửi xuống DB; test không quan sát được lỗi. Dùng `saveAndFlush` cho immediate constraint hoặc commit thật cho deferred constraint.

### 22.3. Dùng H2 thay cho PostgreSQL production

Dialect, NULL uniqueness, partial index, SQLSTATE, deferrable constraints và function index có thể khác. Dùng PostgreSQL Testcontainers cùng major version/cấu hình tương thích khi đó là target.

### 22.4. Assert nguyên văn exception message

Message thay đổi theo driver/version/locale và có thể chứa schema details. Assert exception family, SQLSTATE, constraint name khi cần và business error code.

### 22.5. Vi phạm nhiều constraints cùng lúc

Một row có cả FK sai, null và CHECK sai có thể fail tại constraint khác với mục tiêu. Mỗi scenario chuẩn bị các field còn lại hợp lệ để kiểm tra một rule.

### 22.6. Pre-check exists được coi là bảo đảm uniqueness

Hai requests có thể cùng thấy không tồn tại. Database unique constraint và test concurrency mới chứng minh invariant dưới race.

### 22.7. Bắt exception rồi query cùng transaction

Transaction PostgreSQL đã aborted hoặc Spring đánh dấu rollback-only. Kết thúc transaction và query bằng connection/transaction mới.

### 22.8. ORM cascade được dùng thay cho DB cascade

JPA xóa child trước parent khiến test PASS dù FK không có `ON DELETE CASCADE`. Dùng JDBC/native SQL khi muốn kiểm chứng database behavior.

### 22.9. Test rollback được coi là kiểm chứng commit

`@DataJpaTest` rollback sau method không chứng minh API service commit. Tách test repository transaction với service/API committed-state test.

### 22.10. DDL test không giống production migration

Hibernate auto-create schema bỏ sót functional/partial index hoặc migration rule. Chạy migration thực và query/insert invalid data để xác minh.

## 23. Bài tập thực hành và tình huống phỏng vấn

### Bài tập A — CHECK và NULL

Schema có `quantity integer check (quantity > 0)` nhưng không có `NOT NULL`. Một insert quantity NULL thành công.

**Hỏi:** database có bug không? Sửa DDL và thiết kế test.

**Hướng giải:** không nhất thiết là bug PostgreSQL; `NULL > 0` là UNKNOWN và CHECK không từ chối UNKNOWN. Thêm `NOT NULL`, sau đó test NULL và 0 bằng hai scenarios riêng, xác nhận SQLSTATE tương ứng.

### Bài tập B — Unique nullable

Cột `external_id` có unique constraint nhưng hai rows NULL vẫn insert được.

**Hỏi:** tại sao? Nếu null phải unique thì làm thế nào?

**Hướng giải:** PostgreSQL mặc định cho phép nhiều NULL trong unique constraint. Dùng `NOT NULL` nếu field bắt buộc, hoặc `UNIQUE NULLS NOT DISTINCT` trên PostgreSQL 15+ nếu null được coi như một giá trị duy nhất.

### Bài tập C — `save()` không ném exception

Một repository test gọi `save(duplicate)` không fail, nhưng application nhận lỗi ở commit.

**Hỏi:** giải thích lifecycle và sửa test.

**Hướng giải:** save có thể chỉ persist vào persistence context; flush gửi SQL và immediate constraint có thể fail; deferred constraint chỉ fail khi commit. Dùng `saveAndFlush` cho immediate constraint; dùng test không test-managed transaction và TransactionTemplate để kiểm tra commit khi cần.

### Bài tập D — Hai requests cùng external reference

Hai requests cùng customer/externalRef đều chạy `existsBy...` và thấy false, rồi cùng insert.

**Hỏi:** điều gì bảo vệ dữ liệu và test nào cần viết?

**Hướng giải:** unique constraint ở database. Viết test hai transaction riêng với barrier, một commit, một SQLSTATE `23505`, cuối cùng đúng một row. Không assert thread nào thắng.

### Bài tập E — FK và transaction setup

Test tạo customer fixture trong `@Transactional` test rồi gọi HTTP server thread. Server trả FK violation.

**Hỏi:** vì sao fixture không thấy được? Cách sửa?

**Hướng giải:** fixture chưa commit và nằm trong transaction test thread; HTTP server dùng connection/transaction riêng. Commit fixture trước khi gọi HTTP; cleanup sau assertions bằng owner key.

### Bài tập F — Phân biệt Bean Validation và DB constraint

`saveAndFlush` ném `jakarta.validation.ConstraintViolationException`, không có SQLSTATE.

**Hỏi:** đã kiểm chứng database NOT NULL chưa?

**Hướng giải:** chưa; Bean Validation có thể fail trước khi SQL được gửi. Dùng JDBC/native SQL hoặc path có kiểm soát để bypass bean validation, sau đó assert SQLSTATE `23502`.

### Bài tập G — ORM cascade hay database cascade?

JPA remove parent thành công và child biến mất. Nhưng migration không có `ON DELETE CASCADE`.

**Hỏi:** test hiện tại chứng minh gì? Viết test DB cascade thật.

**Hướng giải:** test có thể chỉ chứng minh ORM cascade. Tạo parent/child hợp lệ đã commit, xóa parent bằng JDBC/native SQL và query child bằng connection mới; DB cascade mới được chứng minh.

### Bài tập H — Deferred constraint

`flush()` thành công nhưng commit báo FK violation.

**Hỏi:** tại sao? Cách test không bị test-managed transaction che?

**Hướng giải:** FK `DEFERRABLE INITIALLY DEFERRED` được kiểm tra tại commit. Dùng test không gắn `@Transactional` và `TransactionTemplate.execute` để commit thực; assert SQLSTATE trong cause chain.

### Bài tập I — API mapping

Database báo duplicate unique constraint. API trả 500 với stack trace chứa table/constraint name.

**Hỏi:** thiết kế contract tốt hơn.

**Hướng giải:** translate constraint violation sang domain exception phù hợp (ví dụ DuplicateExternalReference), controller advice trả 409 với stable error code/message, không lộ SQL/constraint internals. Test response và query DB chứng minh một row.

### Bài tập J — Migration upgrade

Một migration thêm `NOT NULL` cho cột `tenant_id` nhưng production có legacy rows NULL.

**Hỏi:** thiết kế migration/test an toàn.

**Hướng giải:** xác định backfill/default/business mapping, seed legacy data trên schema phiên bản trước, chạy upgrade, assert mọi row có tenant hợp lệ, sau đó thử invalid insert và xác nhận DB từ chối.

## 24. Checklist trước khi chấp nhận constraint integration test

- [ ] Test dùng đúng database engine/version gần production (ví dụ PostgreSQL Testcontainers), không dựa vào H2 khi behavior phụ thuộc dialect.
- [ ] Schema được tạo từ migration thực, không bị Hibernate `create-drop` thay thế.
- [ ] Constraint có tên ổn định và được định nghĩa đúng invariant.
- [ ] `NOT NULL` được kiểm tra riêng với `CHECK`; không giả định CHECK cấm NULL.
- [ ] Unique semantics với NULL, composite keys, functional/partial indexes được hiểu và test đúng.
- [ ] Foreign key nullability/match/delete action phù hợp domain.
- [ ] Positive case được kiểm tra cùng negative case; không chỉ chứng minh DB từ chối.
- [ ] Mỗi test chỉ vi phạm constraint mục tiêu; các field khác hợp lệ.
- [ ] `save`/`saveAndFlush`/`flush`/commit được phân biệt.
- [ ] Deferred constraint được kiểm tra ở commit hoặc `SET CONSTRAINTS IMMEDIATE`.
- [ ] Test SQLSTATE/constraint name thay vì message brittle khi cần xác định DB violation.
- [ ] Phân biệt Jakarta Bean Validation exception với Hibernate DB constraint exception.
- [ ] SQL native/JDBC path được dùng khi cần chứng minh DB enforcement độc lập ORM.
- [ ] Test concurrency dùng transaction/connection riêng và unique invariant.
- [ ] Không dùng `existsBy...` như cơ chế chống race duy nhất.
- [ ] Test-managed transaction không che commit hoặc làm fixture invisible cho server/consumer thread.
- [ ] Sau SQL error, rollback trước khi query tiếp trong transaction mới.
- [ ] ORM cascade và database `ON DELETE` được kiểm thử bằng oracle đúng tầng.
- [ ] API trả stable status/error code, không lộ SQL/constraint/table/credential.
- [ ] Query assertions theo owner key/ID, fixture cleanup đúng FK order.
- [ ] CI có Docker/Testcontainers phù hợp, image versions và migration version được ghi khi fail.
- [ ] Test failure diagnostics gồm SQLSTATE, constraint, transaction boundary và correlation/owner ID đã redacted.
- [ ] Không đánh dấu test PASS chỉ vì một exception bất kỳ được ném; phải xác nhận đúng constraint và đúng outcome.

## 25. Tổng kết

**Constraint là hàng rào cuối cùng giữ dữ liệu hợp lệ trước mọi writer và mọi race condition.** Bean Validation và domain validation giúp phát hiện lỗi sớm, trả thông điệp thân thiện; database `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK` và các index/constraint chuyên biệt bảo vệ invariant khi nhiều request, batch, native SQL hoặc service khác cùng ghi.

Một integration test có giá trị phải chạy trên database thật với migration thật, tạo fixture hợp lệ, chỉ vi phạm rule mục tiêu, quan sát đúng thời điểm flush/commit và xác minh SQLSTATE/side effect sau transaction boundary. Với JUnit, Spring TestContext, PostgreSQL Testcontainers và JDBC/JPA, có thể chứng minh constraint hoạt động độc lập ORM, transaction rollback đúng, API ánh xạ lỗi ổn định và unique invariant vẫn đúng dưới concurrent inserts. **Đừng nhầm save với commit, annotation với DDL, ORM cascade với database cascade, hoặc pre-check với constraint.**
