# Flush, clear và nguy cơ chỉ kiểm tra dữ liệu trong persistence context

> **Chương:** Persistence và ORM  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học kết hợp JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **persistence context (first-level cache)**, Hibernate/JPA **flush**, `clear`, **database transaction** và **commit**.
2. Nhận diện tình huống test gọi `persist/save` rồi `find` và nhận lại **chính đối tượng đang được quản lý**, chưa thật sự chứng minh dữ liệu đã ghi xuống PostgreSQL.
3. Sử dụng `flush()` để buộc ORM đồng bộ SQL, `clear()` để loại managed entities khỏi persistence context, rồi kiểm tra lại mapping, generated column và ràng buộc database.
4. Hiểu vì sao **`flush` không phải `commit`**; ngay cả test đã `flush`, `clear` và đọc lại thành công vẫn có thể bị rollback khi `@DataJpaTest` kết thúc.
5. Chọn đúng bằng chứng: JPA assertions, `JdbcTemplate` trong cùng transaction, truy vấn sau commit từ transaction độc lập hoặc HTTP integration test với `RANDOM_PORT`.
6. Viết ví dụ JUnit/Spring Boot/JPA/PostgreSQL Testcontainers có migration thật, trường database-generated và `CHECK` constraint; kiểm thử kết quả commit qua HTTP.
7. Tránh lỗi liên quan đến `saveAndFlush`, query auto-flush, `@Version`, lazy loading, L2 cache, transaction của test và cleanup trên CI.

## 1. Tình huống: test xanh nhưng dữ liệu chưa từng được lưu bền vững

Giả sử ứng dụng tạo đơn hàng bằng Spring Data JPA:

```java
OrderEntity order = new OrderEntity(
        orderId, requestId, "BOOK-1", 2, 3000L, OrderStatus.CREATED);

entityManager.persist(order);

OrderEntity found = entityManager.find(OrderEntity.class, orderId);
assertThat(found.getTotalMinor()).isEqualTo(3000L);
```

Assertion có thể xanh vì `found` chính là **đối tượng `order` đang nằm trong persistence context**. Với entity được gán UUID trước khi `persist`, Hibernate có thể chưa cần gửi `INSERT` tại thời điểm này.

Vì vậy, test đã chứng minh rằng **bộ nhớ của EntityManager** giữ giá trị `3000`, nhưng chưa chắc chứng minh được:

- Câu `INSERT` đã chạy trên PostgreSQL.
- Column mapping tương thích với schema/migration.
- `CHECK`, `UNIQUE`, foreign key hay trigger của database chấp nhận dữ liệu.
- Giá trị mặc định do database sinh được nạp đúng.
- Giao dịch đã **commit**, chứ không chỉ là dữ liệu chưa commit trong transaction test.
- Một transaction khác hoặc HTTP client khác đọc được đơn hàng.
- Các tác dụng phụ như outbox event hoặc Kafka message đã được thực hiện.

**Nguy cơ cốt lõi:** dùng lại một đối tượng đã có trong first-level cache rồi coi kết quả là bằng chứng persistence thực. Bài test có thể đang kiểm tra **identity map và state trong RAM** thay vì hợp đồng với database.

## 2. Ba lớp trạng thái: bộ nhớ JPA, dữ liệu transaction và dữ liệu đã commit

### 2.1. Persistence context là gì?

Mỗi JPA `EntityManager` quản lý một **persistence context**. Trong Hibernate, nó chứa những entity instance đã được quản lý theo khóa định danh (`entity type` + `primary key`), theo dõi dirty checking, snapshot và thay đổi cần đồng bộ.

Ví dụ trong cùng persistence context:

```java
OrderEntity first = entityManager.find(OrderEntity.class, orderId);
OrderEntity second = entityManager.find(OrderEntity.class, orderId);

assertThat(second).isSameAs(first);
```

Khi `first` đã có trong context, lần `find` thứ hai thường không cần SQL `SELECT`; nó có thể trả về cùng một Java object. Đây là hành vi hữu ích để giữ tính nhất quán trong một unit of work, **nhưng cũng dễ khiến integration test tự xác nhận lại dữ liệu mình vừa gán**.

### 2.2. State của entity không đồng nghĩa state database

Giả sử `OrderEntity` đang managed:

```java
OrderEntity order = entityManager.find(OrderEntity.class, orderId);
order.setQuantity(5); // Dirty checking nhận ra thay đổi.

assertThat(entityManager.find(OrderEntity.class, orderId)
        .getQuantity()).isEqualTo(5);
```

Assertion có thể pass dù PostgreSQL chưa nhận `UPDATE orders SET quantity=5...`. Lý do: lần `find` đọc managed object vốn đã được thay đổi trong RAM.

Khi transaction được flush, ORM mới đồng bộ các thay đổi theo cơ chế và lịch trình của provider. Khi transaction commit, các thay đổi phù hợp mới được làm bền vững và thường trở nên nhìn thấy với các transaction khác theo isolation của database.

### 2.3. Dòng thời gian của một thao tác JPA

```mermaid
sequenceDiagram
    participant Test as JUnit / EntityManager
    participant PC as Persistence context
    participant DB as PostgreSQL
    participant Other as Transaction độc lập
    Test->>PC: persist(order)
    Note over PC: Entity managed; có thể chưa INSERT
    Test->>PC: find(orderId)
    PC-->>Test: Cùng managed object
    Test->>PC: flush()
    PC->>DB: INSERT / UPDATE / DELETE
    DB-->>PC: SQL được thực thi hoặc báo lỗi
    Test->>PC: clear()
    Note over PC: Detach tất cả managed entities
    Test->>PC: find(orderId)
    PC->>DB: Đọc DB nếu không trúng cache khác
    DB-->>Test: Row trong transaction hiện tại
    Note over DB: Chưa chắc đã COMMIT
    Test->>DB: COMMIT transaction
    Other->>DB: SELECT theo isolation phù hợp
    DB-->>Other: Dữ liệu đã commit
```

Sơ đồ biểu diễn đường đi thông thường với PostgreSQL và JPA. Tùy ID strategy, flush mode, query, second-level cache và transaction lifecycle, SQL có thể được gửi **trước** `flush` tường minh; vì vậy không được suy ra “chưa flush = chắc chắn chưa SQL”.

### 2.4. Bảng so sánh các khái niệm

| Mốc hoặc thao tác | Điều có thể chắc chắn | Điều **chưa** được chứng minh |
| --- | --- | --- |
| `persist(entity)` | Entity trở thành managed (khi hợp lệ) | Row đã commit |
| `repository.save(entity)` | Repository trả về entity theo semantics `persist`/`merge` | SQL đã flush hay commit; đối tượng tham số là managed |
| `find` trả cùng Java instance | First-level cache/identity map hoạt động | Có `SELECT` từ DB |
| `flush()` trả thành công | Các thao tác pending được đồng bộ tới database trong phạm vi flush | Transaction đã commit hoặc transaction khác đọc được |
| `clear()` | EntityManager không còn quản lý các entity đang được detach | Database rollback, commit hoặc cache cấp hai đã bị xóa |
| `find` sau `flush + clear` | Có cơ hội kiểm tra trạng thái đã đồng bộ, thường từ DB | Dữ liệu chắc chắn đã commit; mọi lần đều bắt buộc SELECT nếu L2 cache được bật |
| `JdbcTemplate` đọc cùng transaction | Database có row **trong chính transaction đó** | Một transaction khác đã nhìn thấy |
| Commit thành công | Transaction DB đã commit | Kafka consumer/external payment đã hoàn tất |
| HTTP trả 201 sau service transaction commit | Response và commit theo hợp đồng implementation | Mọi event downstream đã tới đích |

**Công thức ghi nhớ:** `flush != commit`; `clear != rollback`; `find != SELECT`; `saveAndFlush != commit`.

## 3. `flush()` làm gì trong JPA/Hibernate?

`EntityManager.flush()` yêu cầu JPA provider **đồng bộ những thay đổi đang pending trong persistence context tới database** trong transaction hiện hành. Hibernate có thể phát sinh `INSERT`, `UPDATE` hoặc `DELETE` khi flush.

Ví dụ:

```java
entityManager.persist(order);
entityManager.flush(); // SQL được gửi và lỗi DB có thể lộ tại đây.
```

### 3.1. Flush không cam kết dữ liệu đã tồn tại sau rollback

```text
BEGIN;
INSERT INTO orders (...);  -- flush đã gửi SQL
SELECT ... FROM orders;    -- transaction hiện tại đọc thấy
ROLLBACK;                  -- test framework rollback cuối test
```

Sau rollback, order không tồn tại với các transaction khác. Nếu chỉ assert sau `flush` trong `@DataJpaTest`, bài test đã chứng minh việc **thực thi SQL trong transaction test**, chưa phải commit.

### 3.2. Không phải SQL chỉ được gửi khi gọi `flush`

Hibernate có thể flush:

- Trước khi transaction commit.
- Trước một số truy vấn khi cần bảo đảm tính nhất quán theo flush mode.
- Khi code gọi `flush()`/`saveAndFlush()`.
- Ở thời điểm khác tùy entity ID generation strategy và JPA provider.

Ví dụ `GenerationType.IDENTITY` thường cần `INSERT` sớm để lấy identity do database sinh. Ngược lại, entity có UUID do ứng dụng gán có thể trì hoãn `INSERT` đến flush. Vì thế một test không nên dựa vào thời điểm chính xác của SQL nếu chưa kiểm soát ID strategy/provider.

### 3.3. Flush mode và query-triggered flush

`FlushModeType.AUTO` là chế độ phổ biến: provider có thể flush trước khi query để kết quả query nhất quán với những thay đổi pending, tùy loại query và provider. `FlushModeType.COMMIT` có semantics khác; tác động của pending changes lên kết quả truy vấn trước commit có thể không được bảo đảm như AUTO.

Ví dụ:

```java
entityManager.persist(newOrder);

// Query có thể làm ORM auto-flush trước khi chạy SQL.
Long count = entityManager.createQuery(
        "select count(o) from OrderEntity o", Long.class)
    .getSingleResult();
```

Nếu thấy count tăng, **không** chứng minh trước đó `persist` đã gửi SQL; chính query có thể kích hoạt flush. Một query bằng JPA cũng không hoàn toàn độc lập với persistence context.

**Để kiểm chứng tác động database:** dùng `flush` rõ ràng, kiểm soát context, và khi cần dùng `JdbcTemplate`/transaction khác để đọc bằng đường độc lập với ORM.

### 3.4. Flush đưa lỗi DB ra sớm hơn

Một constraint violation có thể chỉ lộ khi ORM gửi SQL. Vì thế:

```java
entityManager.persist(invalidOrder);
entityManager.flush(); // DB CHECK/UNIQUE/FK có thể ném exception tại đây.
```

Tuy nhiên các constraint **deferrable** (nếu cấu hình) có thể bị kiểm tra khi commit; trigger/transaction logic cũng có thể làm lỗi xuất hiện muộn hơn. **Flush thành công không chứng minh toàn bộ commit luôn thành công**.

Sau một exception do SQL/constraint trong transaction, transaction thường đã bị đánh dấu rollback-only hoặc connection ở trạng thái lỗi. Đừng tiếp tục query rồi tự cố “chữa” context trong cùng test; hãy để transaction rollback, và tách kịch bản lỗi thành test riêng.

## 4. `clear()` làm gì và vì sao cần trong test?

`EntityManager.clear()` **detach tất cả entity đang managed** khỏi persistence context. Những thay đổi **chưa được flush** có thể bị bỏ qua khi detach.

### 4.1. Flush rồi clear để tránh đọc lại object cũ

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

OrderEntity fromPersistence =
        entityManager.find(OrderEntity.class, order.getId());

assertThat(fromPersistence).isNotSameAs(order);
```

Sau `clear`, entity cũ không còn managed. Lần `find` tạo hoặc lấy instance mới từ tầng persistence. Việc này giúp phát hiện sai lệch giữa entity đang nằm trong RAM và trạng thái database đã được ORM đồng bộ.

**Nhưng cần nhớ:** JPA/Hibernate có thể bật **second-level cache**. `clear` chỉ dọn first-level persistence context, **không tự xóa L2 cache**. Vì vậy `find` sau clear không bảo đảm luôn gửi `SELECT` đến database nếu entity có thể được lấy từ L2 cache. Để chứng minh truy vấn DB thật, có thể tắt L2 cache trong test, quan sát SQL hoặc dùng JDBC trực tiếp.

### 4.2. Clear trước flush có thể làm mất thay đổi pending

```java
entityManager.persist(order);
entityManager.clear(); // Chưa flush: có thể bỏ insert đang pending!
```

Với assigned UUID và một provider trì hoãn `INSERT`, hành vi này có thể khiến order **không xuất hiện ở DB**, mặc dù test đã gọi `persist`. Đó là lý do mẫu kiểm tra persistence thường thực hiện theo thứ tự:

```text
persist / mutate
    -> flush
    -> clear
    -> load again
    -> assert
```

Không sử dụng `clear()` như một “rollback mini”. Những SQL đã flush vẫn nằm trong transaction; clear không đảo ngược chúng.

### 4.3. `clear` khác `detach` và `refresh`

| API | Tác động | Khi dùng |
| --- | --- | --- |
| `clear()` | Detach **tất cả** managed entities | Buộc test tránh first-level cache của cả context |
| `detach(entity)` | Detach **một** entity cụ thể | Muốn bỏ qua state/cache của một object |
| `refresh(entity)` | Đồng bộ lại state của **managed entity** từ DB theo semantics provider | Kiểm tra giá trị do DB cập nhật/default/trigger, khi entity còn managed |
| `flush()` | Đồng bộ pending SQL | Bộc lộ mapping/constraint/SQL trước commit |
| `close()` | Đóng EntityManager; không phải cleanup transaction | Vòng đời do Spring quản lý, không tự đóng injected EntityManager |
| `EntityManagerFactory.getCache().evict(...)` | Tác động L2 cache theo phạm vi | Chỉ khi cần kiểm tra L2 caching/đảm bảo đường đọc DB độc lập |

`refresh` cũng **không phải commit** và có thể ghi đè các thay đổi chưa flush trên entity. `detach` không tự xóa row. Trong Spring test, không nên gọi `close()` thủ công trên EntityManager do Spring quản lý.

## 5. Nguy cơ false positive trong bài JPA test

### 5.1. Anti-pattern A: chỉ nhìn managed object

```java
@Test
void falsePositiveWhenOnlyCheckingContext() {
    OrderEntity order = sampleOrder();

    entityManager.persist(order);

    // EntityManager có thể trả CHÍNH order đang managed.
    OrderEntity found =
            entityManager.find(OrderEntity.class, order.getId());

    assertThat(found).isSameAs(order);
    assertThat(found.getStatus()).isEqualTo(OrderStatus.CREATED);
}
```

Assertion này có thể hữu ích khi kiểm tra identity map, nhưng không đủ cho integration test JPA↔PostgreSQL. Hệ thống có thể lỗi khi flush vì thiếu cột hoặc CHECK constraint, trong khi test vẫn xanh nếu test transaction rollback mà chưa phát SQL cần thiết.

### 5.2. Anti-pattern B: `saveAndFlush` rồi kiểm tra đối tượng trả về

```java
OrderEntity saved = orderRepository.saveAndFlush(order);
assertThat(saved.getStatus()).isEqualTo(OrderStatus.CREATED);
```

`saveAndFlush` yêu cầu flush, nên có thể phát hiện lỗi SQL sớm hơn `save`. Nhưng `saved` vẫn có thể là **managed entity**; assertion chỉ đọc field của object. Nó không kiểm tra DB-generated column, không bảo đảm committed state, và không phát hiện những giá trị sai nếu entity/SQL đều ghi cùng giá trị sai.

Để kiểm tra mapping, hãy dùng `entityManager.clear()` rồi đọc lại; để kiểm tra commit, cần **một transaction độc lập sau commit**.

### 5.3. Anti-pattern C: `@DataJpaTest` mặc định rollback nhưng khẳng định dữ liệu “đã lưu bền vững”

Spring Boot `@DataJpaTest` mặc định cấu hình transaction test và rollback sau mỗi test method. Ví dụ:

```java
@DataJpaTest
class OrderRepositoryIT {
    @Autowired OrderRepository repository;

    @Test
    void insertOrder() {
        repository.save(sampleOrder());
        assertThat(repository.count()).isEqualTo(1);
    }
}
```

`count()` có thể kích hoạt flush hoặc đọc row trong transaction hiện tại. Test có thể kiểm chứng một phần repository/SQL, nhưng dữ liệu bị rollback khi method kết thúc. Nếu mục tiêu là xác minh một **HTTP transaction đã commit**, bài test này không đủ.

### 5.4. Anti-pattern D: `JdbcTemplate` cùng transaction bị coi là quan sát từ bên ngoài

Trong cùng `@DataJpaTest` transaction, `JdbcTemplate` lấy connection do Spring quản lý thường tham gia **cùng transaction** với JPA. Query JDBC nhìn thấy những row **chưa commit** của chính transaction đó.

Vì vậy:

```java
entityManager.flush();
Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Integer.class, orderId);
assertThat(count).isEqualTo(1);
```

đã nâng chất lượng bằng chứng so với đọc managed entity: database thật đã xử lý câu SQL. Nhưng đó **vẫn chưa phải** bằng chứng committed visibility ở một transaction khác.

## 6. Ví dụ chuẩn bị schema: PostgreSQL migration và entity mapping

Để tránh phụ thuộc bảng có sẵn trên máy developer, integration test phải chạy migration lên PostgreSQL mới. Giả sử Flyway có script:

```sql
-- db/migration/V1__create_orders.sql
CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL,
    total_minor BIGINT NOT NULL,
    status      VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_orders_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_orders_total_nonnegative CHECK (total_minor >= 0)
);
```

Migration này giả định **đúng một bảng orders** để dễ tập trung vào JPA semantics. Với production có items, inventory, audit hoặc outbox, cần schema đầy đủ và test transaction/cleanup tương ứng.

### 6.1. Entity tối giản minh họa

```java
import java.time.OffsetDateTime;
import java.util.UUID;
import jakarta.persistence.*;

enum OrderStatus {
    CREATED, REJECTED
}

@Entity
@Table(name = "orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "request_id", nullable = false)
    private UUID requestId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "total_minor", nullable = false)
    private long totalMinor;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    // DB sinh DEFAULT khi INSERT; ORM không tự gán trường này.
    @Column(name = "created_at", insertable = false, updatable = false)
    private OffsetDateTime createdAt;

    protected OrderEntity() {} // JPA cần no-arg constructor.

    OrderEntity(UUID id, UUID requestId, String sku,
                int quantity, long totalMinor, OrderStatus status) {
        this.id = id;
        this.requestId = requestId;
        this.sku = sku;
        this.quantity = quantity;
        this.totalMinor = totalMinor;
        this.status = status;
    }

    UUID getId() { return id; }
    UUID getRequestId() { return requestId; }
    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    long getTotalMinor() { return totalMinor; }
    OrderStatus getStatus() { return status; }
    OffsetDateTime getCreatedAt() { return createdAt; }

    void changeQuantity(int nextQuantity) {
        this.quantity = nextQuantity;
    }
}
```

Trường `createdAt` được database điền bằng `DEFAULT CURRENT_TIMESTAMP` và có `insertable=false, updatable=false` để JPA không đưa nó vào `INSERT`. Ngay sau `persist`, giá trị Java có thể vẫn `null`; sau khi flush và load lại từ DB, nó phải có giá trị.

**Lưu ý về phiên bản/provider:** Ví dụ dùng Jakarta Persistence (Spring Boot 3.x) và PostgreSQL. Quy tắc về generated column, Hibernate annotation như `@Generated` và cách refresh state có thể khác giữa version; ở đây dùng chiến lược đơn giản là **flush + clear + load again**.

### 6.2. Repository

```java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
}
```

Với **assigned UUID** thay vì `@GeneratedValue` và entity chưa implement `Persistable`, Spring Data JPA `save` có thể xác định “không mới” theo ID và gọi `merge`. Khi đó **object trả về từ save** mới là managed instance; object truyền vào có thể không phải cùng instance.

Để minh họa chắc chắn first-level cache ở phần tiếp theo, test sử dụng `TestEntityManager.persist(...)` trên entity mới. Khi dùng repository `save` trong code thực, đừng giả định `saved == input`; hãy hiểu cơ chế xác định entity mới (ID/version/`Persistable`) của dự án.

## 7. Integration test với `@DataJpaTest`: flush và clear để kiểm tra mapping

### 7.1. Cấu hình test slice với database thật

`@DataJpaTest` tải JPA slice và mặc định **rollback mỗi test**. Spring Boot thường thay datasource bằng embedded database nếu có và cấu hình cho phép; do đó phải chỉ rõ sử dụng PostgreSQL Testcontainers khi mục tiêu kiểm chứng PostgreSQL:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderJpaPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestEntityManager testEntityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void flushAndClearRevealDatabaseGeneratedTimestamp() {
        UUID id = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
                id, requestId, "BOOK-1", 2, 3000L,
                OrderStatus.CREATED);

        testEntityManager.persist(order);

        // A. Trong persistence context: object cũ vẫn được quản lý.
        OrderEntity sameObject = testEntityManager.find(
                OrderEntity.class, id);
        assertThat(sameObject).isSameAs(order);

        // B. Flush đồng bộ SQL sang PostgreSQL trong test transaction.
        testEntityManager.flush();

        // C. Clear bỏ managed objects khỏi first-level cache.
        testEntityManager.clear();

        // D. Load lại giá trị do DB sinh từ schema/migration.
        OrderEntity reloaded = testEntityManager.find(
                OrderEntity.class, id);
        assertThat(reloaded).isNotSameAs(order);
        assertThat(reloaded.getId()).isEqualTo(id);
        assertThat(reloaded.getQuantity()).isEqualTo(2);
        assertThat(reloaded.getTotalMinor()).isEqualTo(3000L);
        assertThat(reloaded.getCreatedAt()).isNotNull();

        // E. Đọc trực tiếp qua JDBC: thực sự có row trong
        // transaction hiện tại, KHÔNG chứng minh commit.
        Long rows = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders
                WHERE id = ? AND request_id = ?
                  AND quantity = 2 AND total_minor = 3000
                """, Long.class, id, requestId);
        assertThat(rows).isEqualTo(1L);
    }

    @Test
    void databaseCheckConstraintIsEnforcedAtFlush() {
        OrderEntity invalid = new OrderEntity(
                UUID.randomUUID(), UUID.randomUUID(),
                "BOOK-2", 0, 0L, OrderStatus.CREATED);

        testEntityManager.persist(invalid);

        // Với CHECK không DEFERRABLE của migration minh họa,
        // PostgreSQL từ chối INSERT khi ORM gửi SQL.
        assertThatThrownBy(testEntityManager::flush)
                .hasRootCauseInstanceOf(
                        org.postgresql.util.PSQLException.class);

        // Không query tiếp trong cùng transaction đã lỗi:
        // Spring test framework sẽ rollback khi method kết thúc.
    }
}
```

**Giả định để chạy được:** Đã có `OrderEntity`/`OrderStatus`, migration Flyway tương ứng, Spring Data JPA và PostgreSQL JDBC driver. Test dùng Spring Boot 3.1+ với `@ServiceConnection`; nếu dự án dùng cơ chế connection khác thì thay bằng `@DynamicPropertySource`. Nếu chỉ muốn kiểm thử SQL và mapping, `@DataJpaTest` thường nhanh hơn khởi động HTTP server.

### 7.2. Vì sao thử nghiệm `createdAt` có ích?

- Ngay khi tạo entity, `createdAt` có thể `null` vì database là nơi sinh giá trị.
- `persist` + đọc managed instance không bắt buộc lấy được database default.
- `flush` gửi `INSERT` (với default column bị bỏ khỏi SQL).
- `clear` loại bỏ bản Java cũ.
- `find` trở lại giúp quan sát representation được persistence layer load từ DB, bao gồm `created_at`.

Đây là một ví dụ **đo lường sự khác nhau giữa object trong RAM và row thực**. Nó không kết luận transaction đã commit, vì `@DataJpaTest` mặc định rollback.

### 7.3. Vì sao test constraint ở method riêng?

Nếu cố `persist` dữ liệu sai rồi `flush` thất bại, transaction/connection có thể không còn dùng được cho query tiếp. Bài test chỉ assert đúng loại lỗi gốc phù hợp PostgreSQL và kết thúc để Spring rollback.

Với driver/provider khác, exception chain có thể khác; test cần kiểm tra SQLState hoặc constraint name phù hợp khi muốn khẳng định **chính xác** `ck_orders_quantity_positive` bị vi phạm. `PSQLException` một mình chưa đủ chỉ rõ constraint nào gây lỗi nếu schema có nhiều ràng buộc.

### 7.4. `clear` không phải bằng chứng chống lại L2 cache

Ví dụ trên giả định project không cấu hình second-level cache cho `OrderEntity`. Nếu L2 cache được bật, `clear` chỉ bỏ first-level cache; `find` mới vẫn có thể dùng L2 cache. Để khẳng định PostgreSQL được truy vấn:
 
- Dùng `JdbcTemplate` hoặc SQL query từ đường đọc phù hợp.
- Tắt L2 cache cho entity/test khi mục tiêu là xác minh DB.
- Quan sát statement SQL khi cần chẩn đoán, nhưng đừng biến log string thành assertion nghiệp vụ chính.

**Mức chứng cứ:** `flush + clear + JPA find` tốt hơn “persist + find cùng instance”; `JDBC query` xác nhận DB thực thi trong test transaction; **commit + query độc lập** mới kiểm chứng durable/committed visibility.

## 8. Dữ liệu đã flush nhưng chưa commit: làm sao kiểm chứng commit thật?

### 8.1. Đọc trong cùng transaction không đủ

Xét:

```text
JUnit @DataJpaTest transaction T1
  persist()
  flush()        -> INSERT trong T1
  clear()
  find()         -> thấy row trong T1
  JdbcTemplate   -> cùng T1 thấy row
  ROLLBACK       -> dữ liệu biến mất
```

Có thể đo đúng mapping, ràng buộc SQL, dirty checking và persistence context. Nhưng không thể từ kết quả đó khẳng định **một HTTP request production đã commit**.

### 8.2. Kiểm chứng qua `@SpringBootTest(RANDOM_PORT)`

Bài integration test sau dùng HTTP client thật để gửi request đến server Spring Boot. Ứng dụng giả định có:

- Endpoint `POST /orders` nhận JSON `requestId`, `sku`, `quantity`.
- Service lưu entity và commit PostgreSQL transaction trước khi trả `201 Created`.
- Response có `requestId`/`status` theo hợp đồng.
- Schema giống migration `V1__create_orders.sql`; ứng dụng gán `total_minor` theo giá nghiệp vụ được kiểm soát.
- Nếu có bảng liên quan/outbox, phải bổ sung cleanup phù hợp.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderCommittedPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createdOrderIsVisibleAfterHttpTransactionCommits() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-IT-" + UUID.randomUUID();

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId.toString(),
                           "sku", sku,
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getBody()).isNotNull();
            assertThat(response.getBody().get("requestId"))
                    .isEqualTo(requestId.toString());
            assertThat(response.getBody().get("status"))
                    .isEqualTo("CREATED");

            // JUnit method KHÔNG chạy trong @Transactional.
            // JDBC đọc từ transaction/connection độc lập sau HTTP.
            Map<String, Object> stored = jdbc.queryForMap("""
                    SELECT id, quantity, total_minor, status, created_at
                    FROM orders
                    WHERE request_id = ? AND sku = ?
                    """, requestId, sku);

            assertThat(((Number) stored.get("quantity")).intValue())
                    .isEqualTo(2);
            assertThat(stored.get("status")).isEqualTo("CREATED");
            assertThat(stored.get("created_at")).isNotNull();

            // Nếu contract định nghĩa giá 1500 minor units/đơn vị,
            // kiểm tra thêm total_minor = 3000 từ oracle fixture.
        } finally {
            jdbc.update(
                    "DELETE FROM orders WHERE request_id = ?",
                    requestId);
        }
    }
}
```

**Điểm khác biệt then chốt:**

- `RANDOM_PORT` chạy HTTP server thật. TestRestTemplate gửi request qua HTTP thay vì gọi service trực tiếp.
- Request phía server được xử lý trong server thread và transaction ứng dụng riêng.
- Test method không có `@Transactional`; câu `SELECT` của `JdbcTemplate` thực hiện **sau response** trên connection/transaction độc lập với transaction server.
- Với **hợp đồng đồng bộ** “201 chỉ được trả sau commit”, việc đọc thấy row là bằng chứng mạnh hơn về committed visibility.
- Nếu endpoint trả `202 Accepted` hoặc side effect ghi database ở background worker, không dùng assertion đồng bộ ngay lập tức; cần polling theo business key với deadline, và ghi rõ rằng đã kiểm tra **eventual completion**, không phải commit đồng bộ.

### 8.3. Vì sao không gắn `@Transactional` lên test HTTP?

Với `RANDOM_PORT`, transaction do test thread quản lý **không bao trùm** transaction mà HTTP server thread sử dụng. Gắn `@Transactional` lên JUnit method rồi tin rằng dữ liệu server sẽ rollback khi method kết thúc là sai.

Thậm chí nếu test seed fixture trong transaction **chưa commit**, HTTP request ở thread khác có thể không nhìn thấy chúng theo isolation mặc định, dẫn đến 404/409 sai kỳ vọng hoặc deadlock nếu lock bị giữ.

Nên:

1. Seed fixture và **commit trước khi gọi HTTP**.
2. Dùng business ID (`requestId`/SKU) khác nhau theo invocation.
3. Gọi API thực; xác minh status/body theo contract.
4. Kiểm tra database bằng đường đọc độc lập sau commit.
5. Cleanup chính dữ liệu test tạo, theo thứ tự khóa ngoại.

### 8.4. Test chuyên sâu muốn commit ngay trong `@DataJpaTest`

Spring TestContext cung cấp `TestTransaction` để kết thúc transaction do test quản lý và có thể đánh dấu commit hoặc rollback theo chủ đích. Khi cần kiểm tra việc commit ngay trong repository test, có thể nghiên cứu `TestTransaction.flagForCommit()` và `TestTransaction.end()`, rồi mở một transaction khác để đọc lại.

Đây là công cụ **nâng cao** cần cleanup rõ ràng và tránh ảnh hưởng test khác; không nên tùy tiện thay `@Rollback(false)` trên mọi test. Với một luồng nghiệp vụ đi qua API thật, `RANDOM_PORT` và SQL read sau response thường dễ diễn giải ranh giới hơn.

## 9. `save`, `saveAndFlush`, `persist` và `merge` không đồng nghĩa

### 9.1. `save` không tự bảo đảm flush/commit

Spring Data JPA `save` có thể gọi `EntityManager.persist` hoặc `merge`, tùy cách xác định entity mới. Nó thường hoạt động trong transaction do repository/service quản lý, nhưng không bảo đảm SQL đã được gửi tại thời điểm trả về nếu transaction còn mở.

Khi kiểm tra service đã có transaction:

```java
OrderEntity saved = orderRepository.save(order);
// Chưa được phép khẳng định DB commit chỉ vì có saved.
```

### 9.2. `saveAndFlush` vẫn không commit

```java
OrderEntity saved = orderRepository.saveAndFlush(order);
// ORM đã được yêu cầu flush; transaction vẫn có thể rollback.
```

Nếu `saveAndFlush` được gọi **trong một transaction lớn hơn**, các thao tác vẫn thuộc transaction ấy. Nếu repository method tự mở transaction và không có transaction bao ngoài, commit có thể xảy ra khi interceptor kết thúc; nhưng test không nên coi cái tên `saveAndFlush` là một lệnh commit độc lập hay tách khỏi boundary thực tế.

### 9.3. `merge` và object identity

`EntityManager.merge(detached)` trả về **managed copy** của state; object `detached` đưa vào không tự trở thành managed. Ví dụ:

```java
OrderEntity detached = ...; // Đã detach hoặc đến từ request mapper.
OrderEntity managed = entityManager.merge(detached);

assertThat(entityManager.contains(managed)).isTrue();
// Không mặc định entityManager.contains(detached) == true.
```

Nếu test chỉ assert field của `detached` sau `save`/`merge`, nó có thể bỏ lỡ generated values hoặc side effects ở managed copy. Điều này đặc biệt quan trọng khi test mapping DTO ↔ entity và optimistic locking.

## 10. Dirty checking và lỗi mapping dễ bị cache che khuất

### 10.1. Đổi một field nhưng SQL không cập nhật đúng

Giả sử mapping sai:

```java
@Column(name = "quantity", updatable = false)
private int quantity;
```

Trong transaction:

```java
OrderEntity order = entityManager.find(OrderEntity.class, id);
order.changeQuantity(5);

assertThat(order.getQuantity()).isEqualTo(5); // Xanh trong RAM.
```

Nhưng `updatable=false` ngăn ORM đưa field vào SQL `UPDATE` do ORM quản lý. Nếu test chỉ xem `order.getQuantity()`, nó có thể pass trong khi database vẫn giữ giá trị cũ.

Cần:

```java
entityManager.flush();
entityManager.clear();

OrderEntity reloaded = entityManager.find(OrderEntity.class, id);
assertThat(reloaded.getQuantity()).isEqualTo(5); // Có thể FAIL.
```

Nếu L2 cache hoạt động, dùng JDBC đọc trực tiếp để tránh nhầm. Đây là một ví dụ điển hình khiến `flush + clear` có giá trị **không chỉ về mặt kỹ thuật mà còn về chất lượng assertion**.

### 10.2. Những field ORM dễ sai

- `@Column(name=...)` trỏ sai tên cột.
- `insertable=false`/`updatable=false` sai mục đích.
- `@Enumerated(EnumType.ORDINAL)` lưu enum ordinal dễ làm sai dữ liệu khi đổi thứ tự hằng; `STRING` thường dễ audit hơn nhưng vẫn cần migration khi đổi tên.
- `@Convert`/attribute converter làm sai đơn vị tiền, timezone hoặc code trạng thái.
- `@Version` optimistic locking không được cấu hình hoặc không được exercise trong kịch bản concurrent.
- Quan hệ `@ManyToOne`, `@OneToMany` có cascade hoặc `orphanRemoval` không đúng.
- Giá trị default/trigger tại database khác object đang managed.
- `@DynamicInsert`/custom SQL/JPQL update làm first-level cache và row DB không đồng bộ.

### 10.3. Bulk JPQL update và stale persistence context

Một tình huống đặc biệt nguy hiểm:

```java
OrderEntity managed = entityManager.find(OrderEntity.class, id);

entityManager.createQuery("""
        UPDATE OrderEntity o
        SET o.status = :newStatus
        WHERE o.id = :id
        """)
    .setParameter("newStatus", OrderStatus.REJECTED)
    .setParameter("id", id)
    .executeUpdate();

// JPQL bulk update có thể bypass state của managed entity.
assertThat(managed.getStatus()).isEqualTo(OrderStatus.CREATED);
```

Với bulk update, database có thể đã có `REJECTED` nhưng managed entity vẫn mang `CREATED`. Tùy hướng kiểm tra, cache có thể tạo cả **false positive lẫn false negative**.

Khi cần quan sát kết quả thực:

```java
entityManager.clear();
OrderEntity fromDatabase =
        entityManager.find(OrderEntity.class, id);
assertThat(fromDatabase.getStatus())
        .isEqualTo(OrderStatus.REJECTED);
```

Spring Data JPA `@Modifying(clearAutomatically = true, flushAutomatically = true)` có thể hữu ích ở method bulk update khi được dùng có chủ đích; nhưng auto-clear có thể làm mất pending changes chưa flush nếu không kiểm soát transaction. Đừng thêm nó một cách máy móc cho mọi repository method.

## 11. Lazy loading và transaction boundary

`clear` detach entity. Nếu một field quan hệ được cấu hình lazy và chưa được fetch, sau khi detach bạn có thể gặp `LazyInitializationException` khi cố truy cập:

```java
entityManager.clear();
OrderEntity detachedOrder = ...; // Entity không còn gắn session.
detachedOrder.getLines().size(); // Có thể lỗi nếu collection chưa load.
```

Đó không phải lý do để bật `FetchType.EAGER` cho mọi quan hệ. Hãy xác định rõ contract của repository/service:

- Nếu cần lines, dùng `JOIN FETCH`, `@EntityGraph` hoặc query DTO/projection.
- Trong test, load đúng graph rồi `flush/clear` theo thứ tự phù hợp.
- Nếu kiểm tra API, assert JSON response của service/controller và DB rows, không vô tình phụ thuộc một session mở trong JUnit.
- Không để `Open Session in View` của web app che vấn đề N+1 hoặc lazy loading vượt ngoài transaction mà service lẽ ra phải kiểm soát.

Một repository test sử dụng persistence context mở suốt method có thể truy cập quan hệ lazy thành công, trong khi production truy cập detached entity tại ranh giới khác sẽ thất bại. Đây là một lý do phải bổ sung test ở **service/API boundary thật**.

## 12. Dirty checking, constraint và transaction: nên test ở đâu?

| Rủi ro | Bài test thích hợp | Assertion đủ mạnh |
| --- | --- | --- |
| Field được thay đổi trong Java nhưng không ghi SQL | `@DataJpaTest` + flush/clear/JDBC | Giá trị DB đúng sau flush |
| Sai tên cột, enum converter, created_at DB default | JPA slice + PostgreSQL Testcontainers | Reload/DB read đúng mapping |
| `CHECK`, `UNIQUE`, FK không được DB thực thi | PostgreSQL test + flush/constraint test | DB từ chối dữ liệu theo constraint mong đợi |
| Service lưu hai bảng nhưng chỉ một được commit | `@SpringBootTest`/service transaction test | Test lỗi/rollback và trạng thái hai bảng |
| HTTP 201 nhưng order chưa commit | Live HTTP `RANDOM_PORT` + query độc lập | Row nhìn thấy sau response theo contract |
| Order + outbox trong cùng transaction | Integration test DB thực | Hai row cùng tồn tại hoặc cùng rollback |
| Kafka event từ outbox được consumer đọc | Broker/consumer integration riêng | Event và downstream state hội tụ |
| N+1, excessive SQL | JPA query/performance test với thống kê SQL | Statement count/range theo policy |
| Race cập nhật version hoặc tồn kho | Concurrent integration test | Không lost update/oversell, @Version hoặc locking đúng |
| Schema migration không tương thích | Fresh/upgrade database test | Flyway/Liquibase thực thi thành công |
| Transaction test chỉ thấy data uncommitted | Commit test hoặc HTTP integration test | Quan sát từ transaction độc lập sau commit |

Từng bài test nên tuyên bố rõ **điều đã kiểm chứng**. Không nhất thiết mở HTTP server cho một lỗi `@Column` đơn giản; cũng không được lấy một test repository mặc định rollback để thay thế bằng chứng commit của toàn bộ API workflow.

## 13. Spring TestContext, transaction và Testcontainers trên CI

### 13.1. Build dependencies minh họa

Với Spring Boot 3.x và Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")
    // Tùy version Flyway, PostgreSQL cần module riêng:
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

Đây là **dependency minh họa**; với HTTP test, ứng dụng cần Spring MVC/web starter và endpoint hiện thực. Version phải thống nhất qua Spring Boot BOM/dependency management phù hợp. Không tự suy ra schema đã được migration chỉ vì container khởi động.

### 13.2. Cấu hình để migration là nguồn sự thật

Ví dụ profile integration:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
    locations: classpath:db/migration
```

`ddl-auto=validate` giúp Hibernate kiểm tra một số mapping/entity tương thích với schema có sẵn, nhưng **không tạo migration và không kiểm tra mọi constraint/index**. Tránh dùng `create`/`update` để che migration sai khi mục tiêu là kiểm thử persistence thực tế của ứng dụng.

### 13.3. Vòng đời container và Spring context cache

Testcontainers `static @Container` thường được JUnit extension quản lý theo class. Spring TestContext có thể cache application context giữa các test class. Nếu class trước kết thúc và container dừng, context cũ có `DataSource` trỏ vào port đã chết; class sau có thể fail `Connection refused`.

Có thể dùng `@DirtiesContext(AFTER_CLASS)` như ví dụ để bỏ context khỏi cache cuối class, hoặc xây dựng một chiến lược container dùng chung theo suite với ownership và cleanup rõ ràng. Chiến lược nào cũng cần kiểm soát dependency readiness, migration và data isolation.

### 13.4. Đừng chia sẻ fixture một cách mơ hồ

- Tạo `requestId`/`sku` riêng theo method.
- Không dùng `TRUNCATE` toàn bảng nếu database dùng chung với worker khác.
- Với bài HTTP server thật, cleanup theo business key trong `finally` hoặc `@AfterEach`, mở rộng theo foreign key/outbox.
- Với `@DataJpaTest` mặc định rollback, rollback hữu ích nhưng không được hiểu thành một bài test commit.
- Nếu suite chạy song song, không dùng chung mutable static entity/ID hoặc một database row cố định.
- Nếu transaction lỗi do constraint, để test framework rollback thay vì tiếp tục sử dụng connection bị lỗi.

### 13.5. Logs và chẩn đoán

Có thể bật SQL log/statement statistics trong test khi cần điều tra việc `find` có thật sự tạo `SELECT`, flush phát bao nhiêu `UPDATE`, hoặc Hibernate bị N+1. Nhưng log SQL thường chứa query parameter hoặc dữ liệu nhạy cảm; phải tránh lộ credential, token hoặc PII trong CI artifact.

Không coi việc “đã thấy INSERT trong log” là bằng chứng commit. **Transaction có thể rollback sau khi log INSERT**.

## 14. Sai lầm thường gặp và cách phát hiện

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| `persist` xong `find` rồi assert cùng field | Identity map trả chính object trong RAM | Flush, clear, reload/SQL assertion |
| `clear` trước flush và mất pending changes | Entity bị detach, thao tác chưa được đồng bộ | Đúng thứ tự `flush → clear` khi mục tiêu là reload |
| Cho rằng `flush` là commit | SQL chưa chắc bền vững hay thấy được bởi transaction khác | Commit rồi đọc từ connection/transaction độc lập |
| Cho rằng `saveAndFlush` luôn ghi bền vững | Vẫn có outer transaction rollback | Kiểm tra transaction boundary thực |
| Dùng `@DataJpaTest` rollback nhưng viết “committed successfully” | Test có thể chỉ thấy uncommitted data | Nói đúng mức bằng chứng hoặc thêm commit test |
| `JdbcTemplate` đọc trong transaction test = đọc từ ngoài | Connection thường tham gia cùng transaction | Đọc sau commit qua transaction độc lập |
| Dùng `repository.findById` như truy vấn DB độc lập | L1 cache/auto-flush có thể ảnh hưởng | Clear/JDBC và kiểm soát L2 cache |
| `clear` là xóa toàn bộ cache | Chỉ xóa first-level context | Tính đến L2 cache hoặc tắt ở test |
| Assert chính object đầu vào sau `merge` | Merge trả managed copy khác | Assert object trả về và DB state |
| Test constraint nhưng không flush | Lỗi DB có thể chưa lộ | Flush có chủ đích hoặc commit trong test riêng |
| Tiếp tục query sau constraint violation | Transaction/connection có thể đã fail | Tách method, rollback |
| Dùng `@Transactional` JUnit để rollback HTTP request `RANDOM_PORT` | Server thread tự commit riêng | Cleanup explicit/DB riêng |
| Truy cập lazy relation ngoài session sau clear | Có thể `LazyInitializationException` | Fetch graph/DTO đúng boundary |
| Bulk update rồi đọc managed entity cũ | State trong context stale | Clear/reload hoặc JDBC |
| Không tính constraint deferrable | Một số lỗi chỉ lộ lúc commit | Kiểm tra cả transaction commit khi phù hợp |
| Cho rằng row order = Kafka published | Outbox/relay/consumer là ranh giới khác | Broker/consumer test riêng |
| Chạy với H2 trong khi production PostgreSQL | Dialect/constraint/generator có thể khác | Testcontainers PostgreSQL cho mapping/SQL quan trọng |

## 15. Bài tập thực hành: Enrollment và cột do database sinh

**Bối cảnh:** API `POST /enrollments` lưu đăng ký khóa học vào PostgreSQL, kiểm tra không đăng ký trùng cùng `(learner_id, course_id)`. Bảng `enrollments` có:

```sql
CREATE TABLE enrollments (
    id          UUID PRIMARY KEY,
    learner_id  UUID NOT NULL,
    course_id   UUID NOT NULL,
    state       VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);
```

Entity JPA ánh xạ `created_at` với `insertable=false, updatable=false`. API trả 201 và body có `enrollmentId`; một event outbox `EnrollmentCreated` được ghi cùng transaction nếu nghiệp vụ yêu cầu.

### 15.1. Yêu cầu

1. Viết `@DataJpaTest` với PostgreSQL Testcontainers, không để database embedded thay datasource.
2. Tạo enrollment với UUID tự cấp, `persist` và assert identity map trả đúng instance.
3. `flush`, `clear` rồi reload; assert `createdAt` có giá trị do database tạo.
4. Tạo một test độc lập cố insert duplicate `(learnerId, courseId)` và assert database từ chối **ở flush hoặc commit tương ứng**.
5. Viết thêm live HTTP `@SpringBootTest(RANDOM_PORT)`: POST thành công, sau response đọc enrollment từ JDBC/transaction độc lập; cleanup theo business key.
6. Với duplicate enrollment, xác minh **không** sinh enrollment/outbox row thứ hai; không chỉ kiểm tra HTTP status 409.
7. Giải thích vì sao test `flush+clear` trong `@DataJpaTest` vẫn chưa chứng minh server API đã commit.

### 15.2. Phác thảo lời giải JPA

```java
@Test
void reloadEnrollmentAfterFlushAndClear() {
    EnrollmentEntity enrollment = new EnrollmentEntity(
            UUID.randomUUID(), UUID.randomUUID(),
            UUID.randomUUID(), EnrollmentState.ENROLLED);

    entityManager.persist(enrollment);

    assertThat(entityManager.find(
            EnrollmentEntity.class, enrollment.getId()))
            .isSameAs(enrollment);

    entityManager.flush();
    entityManager.clear();

    EnrollmentEntity fromDatabase =
            entityManager.find(
                    EnrollmentEntity.class, enrollment.getId());

    assertThat(fromDatabase).isNotSameAs(enrollment);
    assertThat(fromDatabase.getState())
            .isEqualTo(EnrollmentState.ENROLLED);
    assertThat(fromDatabase.getCreatedAt()).isNotNull();
}
```

Đây là **mẫu method**: `EnrollmentEntity`/`EnrollmentState` và injected EntityManager cần có trong project. Test cần chạy với migration và mapping đã nêu; nó mặc định rollback dưới `@DataJpaTest`. Với L2 cache bật, dùng thêm JDBC để bảo đảm đọc đúng row DB.

### 15.3. Bảng phân tích

| Test/quan sát | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| `persist + find` | Managed state đúng | SQL insert/constraint/commit |
| `flush` thành công | SQL phù hợp đã được đồng bộ | Commit và visibility từ transaction khác |
| `flush + clear + reload` | Mapping/reload không chỉ dựa L1 cache | L2 cache/commit; transaction khác có đọc được chưa |
| JDBC query trong cùng test transaction | Database có row trong transaction đó | Bền vững sau rollback |
| HTTP 201 + SQL query sau response từ test không transactional | Bằng chứng committed persistence theo contract đồng bộ | Event consumer/Kafka đã xử lý |
| HTTP 409 + không có row/outbox mới | Hợp đồng lỗi + không có side effect DB | External provider không bị gọi, nếu chưa kiểm tra |
| Event Kafka được consumer nhận | Một phần messaging integration | Mọi downstream đã hội tụ nếu chưa assert |

### Câu hỏi tự đánh giá

1. **`find` trả cùng object sau `persist` có phải một lần SELECT thật không?** Không nhất thiết; identity map có thể trả object từ persistence context.
2. **`flush` thành công có nghĩa transaction đã commit không?** Không.
3. **Vì sao cần `clear` sau `flush`?** Để tránh đọc lại managed object cũ khi muốn kiểm tra mapping/load từ persistence layer.
4. **`clear` có xóa L2 cache không?** Không, nó chỉ dọn first-level context.
5. **Vì sao `JdbcTemplate` cùng `@DataJpaTest` có thể thấy row chưa commit?** Vì nó thường tham gia cùng transaction test.
6. **`saveAndFlush` có tự commit dù service đang có outer transaction không?** Không.
7. **Tại sao một lỗi unique constraint cần được assert tại flush/commit?** Vì DB có thể chỉ kiểm tra khi SQL được gửi hoặc lúc commit đối với constraint được hoãn.
8. **Vì sao `@Transactional` trên JUnit không rollback HTTP request server?** Vì request chạy trong transaction/thread riêng.
9. **Khi nào cần test Kafka ngoài test JPA?** Khi muốn chứng minh relay/publish/consumer, không chỉ outbox DB.
10. **Làm thế nào tránh false positive của generated column?** Flush, clear, reload/SQL query và assert giá trị database tạo.

## 16. Checklist trước khi hoàn tất persistence integration test

- [ ] Tôi biết test đang xác minh **managed entity**, SQL đã flush hay dữ liệu đã commit.
- [ ] Tôi không coi `persist/save` là bằng chứng INSERT và không coi `find` là SELECT độc lập.
- [ ] Tôi biết entity identity strategy và `save` có thể dùng `persist` hoặc `merge`.
- [ ] Khi cần mapping/constraint, tôi chủ động `flush` và kiểm tra lỗi SQL tại ranh giới phù hợp.
- [ ] Khi cần reload, tôi `flush → clear → find`; không clear trước flush một cách vô tình.
- [ ] Tôi hiểu `clear` không xóa second-level cache và không rollback transaction.
- [ ] Tôi kiểm tra DB-generated values như `created_at` bằng reload/query thật, không chỉ object trong RAM.
- [ ] Tôi dùng PostgreSQL Testcontainers và migration thực khi cần chứng minh PostgreSQL/JPA mapping.
- [ ] Tôi không dùng H2/schema tự dựng để thay thế migration production mà không nêu giới hạn.
- [ ] Tôi biết `@DataJpaTest` mặc định rollback và `JdbcTemplate` trong cùng transaction có thể thấy uncommitted row.
- [ ] Khi mục tiêu là commit, tôi kiểm tra từ transaction độc lập sau commit hoặc qua HTTP integration test đúng ranh giới.
- [ ] Tôi không dựa vào `@Transactional` JUnit để rollback dữ liệu server đã commit qua `RANDOM_PORT`.
- [ ] Test có fixture ID riêng, cleanup theo quyền sở hữu và kiểm soát FK/outbox/background worker.
- [ ] Constraint test tách riêng và không cố dùng lại transaction sau khi flush bị lỗi.
- [ ] Tôi kiểm tra dirty checking, bulk update, lazy loading và optimistic locking khi chúng thuộc rủi ro nghiệp vụ.
- [ ] Tôi không suy từ database order/outbox row rằng Kafka consumer đã xử lý.
- [ ] Spring context cache và vòng đời Testcontainers không làm tái sử dụng datasource trỏ vào container đã dừng.
- [ ] CI báo cáo mức bằng chứng rõ ràng: in-memory, flushed, committed, hay downstream completed.
- [ ] Không lộ secret, access token, thông tin cá nhân hoặc SQL bind params nhạy cảm trong log.

## Ghi nhớ

Trong JPA/Hibernate, **persistence context giữ managed entities và dirty state**, nên một test `persist → find` có thể chỉ kiểm tra **bộ nhớ của EntityManager**. `flush()` đồng bộ SQL sang database nhưng **không commit**; `clear()` detach các managed entities để tránh bị first-level cache đánh lừa nhưng **không rollback hay xóa L2 cache**. Bởi vậy, `flush → clear → reload` là kỹ thuật quan trọng để kiểm tra mapping và database-generated values, song chưa chứng minh dữ liệu được một transaction khác nhìn thấy sau commit. Hãy kết hợp `@DataJpaTest`, PostgreSQL Testcontainers, migration và các assertion database thật; khi cần kiểm chứng trạng thái đã commit sau API, dùng transaction độc lập hoặc live HTTP integration test cùng fixture/cleanup rõ ràng. Đó là nền tảng để tránh false positive và giữ kiểm thử persistence ổn định trên CI.
