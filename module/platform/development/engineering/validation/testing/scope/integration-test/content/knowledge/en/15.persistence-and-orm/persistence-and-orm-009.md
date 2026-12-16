# Generated Keys, Auditing, and Database-Generated Values

## 1. Why "Saved" Does Not Prove the Database Generated the Right Values

When creating an order, applications typically supply only `requestId`, SKU, quantity, and unit price. The database may generate the **primary key**, **creation timestamp**, **update timestamp**, **revision count**, or even **line totals computed from other columns**. Tests checking only that `repository.save(order)` threw no error easily miss subtle bugs:

- An entity holds an `id` before transaction commit, yet the row later rolls back.
- Hibernate returns an entity with `createdAt == null` even though PostgreSQL populated `DEFAULT CURRENT_TIMESTAMP`.
- `line_total` is calculated accurately in the DB, yet the DTO response reads an unrefreshed entity and returns `null`.
- A JDBC `UPDATE` bypasses JPA auditing callbacks, leaving `updatedAt` unchanged.
- Sequences allocate IDs that show gaps after rollbacks; tests fail by assuming contiguous IDs.
- Audit actors record CI service accounts instead of real users, or tests use default timezones causing mismatched timestamp checks.

In the **Persistence and ORM** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal is verifying real interactions across **APIs, services, databases, messaging, and external dependencies**, using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**. Here, the focus is ensuring generated values are produced at the right layer, synchronized back to the application, and persist accurately **post-commit**, rather than only appearing inside the persistence context.

**Core principle:** distinguish **application-generated values**, **ORM-generated values**, **database-generated values**, and **committed values**. They are not always produced at the same moment or visible immediately on the same object.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `IDENTITY`, `SEQUENCE`, database UUIDs, and application-generated IDs.
2. Understand `DEFAULT`, `GENERATED ALWAYS AS (...) STORED`, triggers, and SQL `RETURNING` to retrieve new values.
3. Test generated keys without relying on absolute values or contiguous sequential increments.
4. Know when JPA/Hibernate assigns IDs, flushes, refreshes, and commits; avoid equating entity state with DB state.
5. Choose the right auditing owner among Spring Data JPA, Hibernate, and database triggers.
6. Design tests for `created_at`, `updated_at`, `created_by`, `updated_by`, and revision/version fields.
7. Write JUnit + Spring Boot + PostgreSQL Testcontainers tests covering **insert → DB-generated values → update → read-back**.
8. Handle migrations, concurrent updates, transaction rollbacks, and isolated audit data in CI.

## 2. Classifying "Auto-Generated" Values

The table below maps responsibilities. Identical field names like `createdAt` do not imply identical generation mechanisms.

| Value | Possible Source Owner | Generation Timing | Suitable Verification |
|---|---|---|---|
| Integer primary key | PostgreSQL `IDENTITY`/`SEQUENCE` | When DB allocates value; possibly pre-commit | `INSERT ... RETURNING id`, then query DB post-commit |
| UUID primary key | Java `UUID.randomUUID()` or PostgreSQL `gen_random_uuid()` | Pre-INSERT or during INSERT | Verify chosen source, uniqueness, read-back |
| `created_at` | DB `DEFAULT CURRENT_TIMESTAMP`, Hibernate timestamp, JPA auditing | Insert or callback | Query DB, compare within sensible bounds; know owning clock |
| `updated_at` | DB trigger, JPA auditing, application service | Update/flush or SQL trigger | Update via exact tested path and read back |
| `created_by` | Security principal / Spring auditing, DB session context | Insert | Assert real business actor, not just `NOT NULL` |
| `updated_by` | Security/auditing or DB trigger using session actor | Update | Assert actor from the update operation |
| `line_total` | Service calculates pre-INSERT or DB generated column | On write/read | Compare against formula oracle, never expected from same code |
| `revision` | Optimistic locking `@Version` or DB trigger | Per matching update | Assert increment rules and conflict handling |
| `event_id`, `request_id` | Client/service or DB | Per idempotency/event contract | Verify correlation and uniqueness; keep distinct from PK |

**First review question:** "Who is the source of truth for this field?" If the DB generates `created_at`, the service should not silently write `Instant.now()` hoping both match. If actors come from HTTP principals, DB triggers cannot deduce the real user from connection credentials alone.

### Data Flow

```mermaid
flowchart TD
    A["HTTP request\nrequestId, sku, quantity, unitPrice"] --> S["Spring service / ORM"]
    S -->|"INSERT omitting id/audit/total"| D[("PostgreSQL")]
    D --> I["IDENTITY/SEQUENCE: id"]
    D --> T["DEFAULT: created_at"]
    D --> G["GENERATED STORED: line_total"]
    D --> R["RETURNING / JDBC generated keys"]
    R --> S
    S -->|"JPA flush/refresh or fresh query"| Q["Synchronized Entity/DTO"]
    Q --> H["HTTP response + assertions"]
    D -->|"COMMIT"| C["Committed state"]
    C --> V["JDBC test read-back"]
```

Between `R` and `C`, rollback can still occur. Thus, API tests verifying durability must check **committed stored values**, not merely values returned to the ORM while the transaction remained open.

## 3. Generated Keys: `IDENTITY`, `SEQUENCE`, and `UUID`

### 3.1. Database-Assigned `IDENTITY`

PostgreSQL supports SQL-standard identity columns:

```sql
CREATE TABLE sample_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE
);
```

With `GENERATED ALWAYS AS IDENTITY`, the DB owns ID generation and normally rejects explicit IDs in standard `INSERT` statements (barring specialized override clauses). With `GENERATED BY DEFAULT AS IDENTITY`, explicit IDs may be passed; that helps certain imports/migrations while requiring sequence synchronization to prevent collisions.

Retrieving keys directly from PostgreSQL:

```sql
INSERT INTO sample_order(request_id)
VALUES ('f74cfed0-3221-4db2-9379-d227e58fd950')
RETURNING id, request_id;
```

`RETURNING` emits the post-INSERT row values, yet **does not guarantee the transaction will commit** if open inside a transaction. Commit tests must read back from another transaction or after the transaction finishes.

### 3.2. `SEQUENCE` Can Allocate IDs Before INSERT

```sql
CREATE SEQUENCE example_order_seq START WITH 100;
SELECT nextval('example_order_seq');
```

With JPA:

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

The ORM can query the sequence to obtain IDs prior to sending `INSERT`. Optimizations like allocation pools/`allocationSize` alter fetching behavior and must match sequence increments and real Hibernate configuration. Never mix `allocationSize = 1` examples with pooled sequence increments without verifying alignment.

**Crucial point:** PostgreSQL sequences do not roll back with transactions the way rows do. Once a transaction invokes `nextval` and rolls back, the allocated sequence number remains consumed. Therefore:

- Never write `assertThat(id).isEqualTo(1)`.
- Never require two consecutive orders to differ by exactly 1.
- Never treat gaps in ID sequences as persistence bugs.
- Never compute primary keys via `max(id)+1`, which causes races under concurrency.

### 3.3. UUID: Pick an Explicit Generation Owner

Two common patterns:

```java
// Generated in the application prior to INSERT.
UUID id = UUID.randomUUID();
```

```sql
-- PostgreSQL versions supporting gen_random_uuid().
CREATE TABLE sample_uuid_order (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL UNIQUE
);

INSERT INTO sample_uuid_order(request_id)
VALUES ('8496fae6-0d32-4966-b108-ea985e47b8b5')
RETURNING id;
```

Do not label a UUID DB-generated if Java generated it. When the DB generates UUIDs via default, ORM/JDBC must **not pass an explicit `NULL`** overriding the default. For retry/idempotency designs, keep **row ID** distinct from **business `requestId`**: duplicate requests are stopped by a unique `requestId`, not random PKs.

### 3.4. `GenerationType.AUTO` Is Not a Specific Promise

`@GeneratedValue(strategy = AUTO)` lets the provider/dialect pick the strategy; that choice can shift across Hibernate versions or databases. When testing `IDENTITY` or `SEQUENCE`, pick explicit strategies and matching migrations. For API-level integration tests, asserting that the ID is non-null, unique, and queryable is usually better than coupling to internal key strategies.

## 4. An Entity Holding an ID Differs from a Committed Row

Trace a JPA use case:

```text
new Order(id=null)
   |
   | EntityManager.persist()
   v
managed Order
   |
   | IDENTITY: INSERT may run early to receive ID
   | SEQUENCE: ID may be allocated prior to INSERT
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

Hence `assertThat(saved.getId()).isNotNull()` proves only that the entity received a key—not that the DB committed the row. Pick the right assertion:

- **Generator/ORM mapping tests:** verify ID is populated and entity reloads after `flush`/`clear` in appropriate scope.
- **Service persistence/transaction tests:** after the service transaction completes, query from an independent transaction/connection.
- **Rollback tests:** assert the row is absent after exception/rollback even though an ID was assigned.
- **API tests:** returned ID must resolve to a real committed row, never inferred from mocked repositories.

### `IDENTITY` and Batching

In some JPA providers, `IDENTITY` forces early `INSERT`s to obtain keys and can disable JDBC insert batching. `SEQUENCE` enables pre-allocation and cleaner batching. Pick strategies based on system requirements and database/provider behavior, not just test convenience.

## 5. Database-Generated Values Beyond Primary Keys

### 5.1. `DEFAULT` Applies Only When Omitted

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

When an `INSERT` **omits** `created_at`, the DB fills the default. If an ORM explicitly passes `created_at = NULL`, the default **does not replace `NULL`** and the insert can fail `NOT NULL`.

For DB-owned columns in JPA entities, a common pattern is:

```java
@Column(name = "created_at", insertable = false, updatable = false)
private OffsetDateTime createdAt;
```

These attributes stop the ORM from writing the column in generated `INSERT`/`UPDATE` statements, yet **they do not force the ORM to read back the new value** into the active object. You need `refresh`, reload, or version-appropriate generated-value mappings.

### 5.2. Generated/Computed Columns

PostgreSQL can compute `STORED` columns from deterministic expressions over other columns:

```sql
line_total NUMERIC(14,2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
```

Applications **must not explicitly INSERT arbitrary totals** into DB-managed computed columns. Computed columns guarantee consistent invariants across every SQL writer as long as the formula matches the domain. Yet if business pricing adds discounts, taxes, special rounding, or multi-currency rules, `quantity * unit_price` is merely a simplified illustration rather than a replacement for pricing logic.

### 5.3. Update Triggers

`DEFAULT CURRENT_TIMESTAMP` only populates omitted columns on `INSERT`; it **never updates** `updated_at` on subsequent `UPDATE`s. For automatic DB updates, triggers are often used:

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

This illustrative trigger fires only when an `UPDATE` statement targets `sku`, `quantity`, or `unit_price`; it **does not fire for arbitrary updates**. If the domain requires tracking every row change, scope the trigger accordingly. Re-assigning the same column value in an `UPDATE` still triggers this function; "only on actual change" semantics must be specified explicitly if needed.

### 5.4. SQL `RETURNING` to Read Real Values

```sql
INSERT INTO purchase_order (
    request_id, customer_id, sku, quantity, unit_price
)
VALUES (?, ?, ?, ?, ?)
RETURNING
    id, line_total, created_at, updated_at, revision;
```

PostgreSQL `RETURNING` cleanly fetches IDs and DB-generated values within a single SQL statement without a second query. Still, an uncommitted transaction can roll back. With `AFTER UPDATE` triggers causing side effects, understand which row snapshot `RETURNING` sees and verify final state post-commit where durability matters.

## 6. PostgreSQL Migration for the Order Example

To demonstrate full testing, we use one concise table. The migration below is an **illustrative business example** to place inside real migrations (Flyway/Liquibase) when applying to a project.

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

In this schema:

1. `id` is assigned by the PostgreSQL identity generator.
2. `request_id` is supplied by client/service to isolate fixtures and support idempotency per contract.
3. `line_total` is computed by the DB from `quantity` and `unit_price`.
4. `created_at` is populated by the DB on `INSERT`.
5. `updated_at` defaults on `INSERT` and updates via trigger when specified columns are updated.
6. `revision` starts at 0 and increments on matching `UPDATE`s via the trigger.

**Do not** blindly map `revision` as Hibernate `@Version`. Having both a DB trigger and Hibernate increment the same version column causes version mismatches and broken optimistic locking. Pick one owner and compatible mappings for optimistic concurrency.

### PostgreSQL Timestamps: Three Distinct Time Functions

- `CURRENT_TIMESTAMP`/`now()` in PostgreSQL returns transaction start time and stays constant across statements inside one transaction.
- `statement_timestamp()` reflects the start of the current statement.
- `clock_timestamp()` reflects live wall-clock time at invocation, advancing even within a single statement.

Here `created_at` defaults to `CURRENT_TIMESTAMP`, while the update trigger uses `clock_timestamp()`. Never assert the two **must strictly differ**: fast updates, microsecond precision, or clock adjustments make tiny delta comparisons flaky. Use `revision` and business columns to verify updates, checking timestamps for validity and ownership.

## 7. JUnit + Spring Boot + PostgreSQL Testcontainers: Testing DB-Generated Values

This test uses **real PostgreSQL** via Testcontainers and `JdbcTemplate`. It verifies **SQL statement → DB defaults/identity/computed columns/triggers → JDBC read-back**. This is a **database-level integration test**; it does not prove HTTP controllers or JPA entities are mapped properly.

Assumes Spring Boot has the migration from Section 6, Spring JDBC, PostgreSQL driver, JUnit 5, AssertJ, and Testcontainers, plus a working Docker runtime.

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

        // GIVEN/WHEN: omit id, total, and audit fields.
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

        // THEN: read committed row back via JDBC.
        DbOrder committed = loadById(inserted.id());
        assertThat(committed.requestId()).isEqualTo(requestId);
        assertThat(committed.lineTotal())
            .isEqualByComparingTo("25.00");
        assertThat(committed.createdAt())
            .isEqualTo(inserted.createdAt());
        assertThat(committed.revision()).isZero();

        // WHEN: update column participating in generated expression.
        int rows = jdbc.update(
            "UPDATE purchase_order SET quantity = ? WHERE id = ?",
            3, inserted.id()
        );
        assertThat(rows).isEqualTo(1);

        // THEN: generated column recomputes;
        // trigger increments revision while createdAt stays unchanged.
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
        // Do not rely on JUnit transaction rollback.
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

### What Does This Test Prove?

- `id` is generated by the DB identity column when omitted on `INSERT`.
- `line_total` is calculated by the DB via `quantity * unit_price`, independent of any Java helper under test.
- DB defaults populate `created_at` and `updated_at`.
- The trigger increments `revision` and the computed column updates on `UPDATE`.
- Read-backs from PostgreSQL after each statement observe stored rows; because the test method has **no `@Transactional`**, `JdbcTemplate` uses connections/transactions per configuration so each statement completes independently.

### Explicit Limitations

- Does not run HTTP endpoints or JPA entities; it **does not** prove entities receive generated values after `save()`.
- If an app defines custom JDBC transaction management, verify no outer test transaction exists before claiming independent commits.
- Timestamp assertions avoid requiring `updatedAt > createdAt` within microseconds; `revision` and `line_total` give far more stable signals.
- `requestId` isolates fixtures per test; if real projects have FKs or side effects, extend cleanup accordingly.

## 8. JDBC `getGeneratedKeys` vs. PostgreSQL `RETURNING`

Besides `RETURNING`, JDBC offers `PreparedStatement.RETURN_GENERATED_KEYS` and Spring `KeyHolder`.

Example for ID:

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

This assumes `jdbc`/`requestId`/`customerId` from Section 7 and illustrates **one key-retrieval approach**, not a duplicate insert with the same `requestId` in the same test. Column `"id"` is specified explicitly so the JDBC driver does not return a multi-column map breaking `KeyHolder.getKey()`.

### Choosing Between Approaches

| Retrieval Method | Advantages | Limitations |
|---|---|---|
| PostgreSQL `INSERT ... RETURNING ...` | Fetches multiple DB-generated columns, including computed/audit fields, in one SQL statement | PostgreSQL-specific; transaction can still roll back |
| JDBC `getGeneratedKeys` / Spring `KeyHolder` | Portable JDBC mechanism for generated keys | Varies by driver and requested columns; does not prove committed state |
| ORM `persist/save` + `refresh` | Works with entity/relationship mappings | Requires right entity lifecycle, flush, and transaction |
| Post-commit re-query | Confirms durable state past test boundary | Extra round trip; needs exact lookup key and datasource |

**Never assume** `getGeneratedKeys` always returns timestamps, trigger-updated columns, or computed columns across every engine. Decide which fields you need and pick the matching API.

## 9. JPA `@GeneratedValue`, `flush`, and `refresh`

### 9.1. Mapping an Entity with DB-Owned Columns

Concise example:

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

    // JPA-compatible constructor, getters/setters, and domain validation
    // omitted to keep focus on mapping.
}
```

Real entities must provide a JPA-accessible no-arg constructor and complete property accessors. `@Column(insertable=false, updatable=false)` keeps the ORM from writing DB-owned columns. Yet right after `entityManager.persist(order)`, `createdAt` and `lineTotal` remain `null` until the provider fetches generated values back.

### 9.2. `flush` Does Not Commit; `refresh` Reloads

```java
@Autowired EntityManager entityManager;
@Autowired TransactionTemplate transactionTemplate;
@Autowired JdbcTemplate jdbc;

@Test
void jpaMapping_readsDatabaseGeneratedFields() {
    UUID requestId = UUID.randomUUID();

    // TransactionTemplate opens and commits transaction explicitly.
    Long id = transactionTemplate.execute(status -> {
        PurchaseOrderEntity entity = new PurchaseOrderEntity();
        // Assume valid domain setters/constructor:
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

    // Executed AFTER transactionTemplate.execute commits successfully.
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

This is an **illustrative supplementary snippet** assuming setters/getters, imports, and Spring beans exist. In real suites, place cleanup inside `@AfterEach` or `try/finally` so rows are cleaned even on assertion failures. Never leave cleanup unprotected in a standalone test.

### 9.3. Common Misconceptions

- `persist()` registers the entity in the persistence context; SQL timing depends on strategy.
- `flush()` pushes pending SQL to the database, yet the transaction **has not committed**.
- `refresh()` requires the entity to still be managed inside an active transaction after required SQL ran.
- `clear()` detaches entities; reloading via a fresh `EntityManager`/Repository query avoids cached RAM state.
- Never conclude a row committed merely because Hibernate populated the entity's ID field.
- Hibernate-specific auto-retrieval annotations (such as `@Generated` in supporting versions) can reduce manual refreshes, yet verify version semantics and actual SQL. Hibernate `@ColumnDefault` **never replaces real DB migrations**.

### 9.4. Note on `@DataJpaTest`

`@DataJpaTest` opens a test-managed transaction and rolls back after each method. That works well for isolated mapping/query checks, though it does not prove services can **commit** in independent transactions. When testing durable generated fields, avoid relying on JUnit rollback. Also ensure slices do not swap datasources to H2 when PostgreSQL is the target:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PurchaseOrderJpaSliceIT {
    // PostgreSQLContainer + @DynamicPropertySource, repository assertions.
}
```

## 10. Auditing Can Live in Spring Data JPA or in the Database

Two different mechanisms share the name "auditing" while carrying different responsibilities.

### 10.1. Spring Data JPA Auditing

Spring Data provides `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` via `AuditingEntityListener`. It populates values during the JPA persistence lifecycle using time and actor providers configured by the application.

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

    // Remaining fields and mappings omitted.
}
```

Enable auditing in Spring configuration and supply `AuditorAware` when tracking actor fields:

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
        // Test fixture illustration; production must extract
        // the real authenticated principal safely from SecurityContext.
        return () -> Optional.of("integration-test");
    }
}
```

**Critical limitation:** JPA auditing fires on entity lifecycle callbacks; `jdbc.update(...)`, native bulk updates, or non-JPA writers **bypass** auditing callbacks. If contracts require *every* DB writer to update timestamps, DB triggers/defaults fit better.

### 10.2. Hibernate Timestamps

Hibernate offers `@CreationTimestamp` and `@UpdateTimestamp`, pulling timestamps per configuration/provider (with newer versions letting you select DB vs. VM clocks). Never assume those annotations behave identically to PostgreSQL triggers or fire on native SQL.

When the DB owns `created_at`/`updated_at`, avoid simultaneously writing the same columns via Hibernate/JPA auditing without clear precedence rules. Two writers cause overrides, clock drift, and post-commit mismatches between entities and DB rows.

### 10.3. Database Auditing

The DB can enforce rules across every SQL writer via `DEFAULT` and triggers. However, the database **cannot know the HTTP user** from a shared pool connection username. To audit actors inside the DB, the application must pass the actor safely via transaction/session context (e.g. a per-transaction session setting) for triggers to read—requiring strict guards against actor leakage across pooled connections and dedicated session-cleanup tests.

### Choosing an Auditing Source

| Question | Spring Data Auditing | PostgreSQL Default / Trigger |
|---|---|---|
| Who knows the current app user? | Conveniently via `AuditorAware` | Only if app passes context safely |
| Fires on JDBC/native SQL updates? | Not by default | Yes, where triggers apply |
| Controllable via injected test `Clock`? | Yes, via `DateTimeProvider`/`Clock` | Not directly via Java `Clock` |
| Applies to external importers/services sharing DB? | Only if using matching lifecycle auditing | Yes, for SQL writers subject to triggers |
| Needs refresh for ORM to see new values? | Usually populated during JPA lifecycle | Often yes, especially triggers/computed fields |
| Risks | Wrong principal/clock, callbacks bypassed | Wrong trigger scope, unsafe session actor, DB coupling |

## 11. Testing `created_by` and `updated_by` Against the Right Actor Source

Two separate bug categories:

1. **Audit time:** are timestamps valid and generated by the declared source of truth?
2. **Audit actor:** who actually created/updated the row, and across which boundary was that actor propagated?

An HTTP security audit test uses synthetic test users/roles (never real tokens) and asserts persistence outcomes:

```text
GIVEN: test token representing actor "user-42"
WHEN: POST /api/orders
THEN: DB.created_by = "user-42"

GIVEN: actor "user-73" authorized to edit order
WHEN: PATCH /api/orders/{id}
THEN: DB.updated_by = "user-73"
AND: DB.created_by remains = "user-42"
```

`@WithMockUser` works for in-JVM MockMvc security tests, yet **it does not send authentication credentials** across real sockets under `RANDOM_PORT`. Real HTTP tests need real test auth headers/tokens accepted by the server's security config. Never log bearer tokens.

**Key invariant:** editing an order must never alter its original creator or creation timestamp. Tests must assert `created_at`/`created_by` remain immutable on update while `updated_at`/`updated_by` reflect the update per contract.

### Using a Test `Clock` When the Application Owns Time

Under Spring Data auditing, configure `DateTimeProvider` backed by an injected `Clock`:

```java
@Bean
DateTimeProvider auditDateTimeProvider(Clock clock) {
    return () -> Optional.of(Instant.now(clock));
}

// On auditing configuration:
@EnableJpaAuditing(
    auditorAwareRef = "auditorProvider",
    dateTimeProviderRef = "auditDateTimeProvider"
)
```

Illustrative snippet assuming imports (`Clock`, `Instant`, `Optional`, `DateTimeProvider`) and valid `@EnableJpaAuditing` placement. With a fixed clock, tests assert exact timestamps without `Thread.sleep`. With **DB-owned clocks**, injecting a Java `Clock` will never alter PostgreSQL `CURRENT_TIMESTAMP`.

## 12. Testing DB-Generated Timestamps Without Flakiness

### 12.1. Do Not Rely on Tiny Time Deltas

Anti-example:

```java
Instant created = readCreatedAt();
updateOrder();
Instant updated = readUpdatedAt();

assertThat(updated).isAfter(created); // can flake if timing is tight
```

When two operations run back-to-back, timestamp precision or clock adjustments may make `updated` equal `created`. More reliable assertions for the lesson's trigger example:

- `created_at` is non-null after insert.
- `updated_at` is non-null after insert/update.
- `created_at` does not change after update.
- `revision` increments from 0 to 1 (unambiguous signal the trigger ran).
- `line_total` updates cleanly from `25.00` to `37.50`.
- If the contract mandates `updated > created`, test invariants matching explicit precision and clock policy rather than arbitrary millisecond sleeps.

### 12.2. PostgreSQL Timestamp Precision and Timezones

Java `Instant` supports nanoseconds while PostgreSQL `TIMESTAMPTZ` typically stores microseconds. Assert at contract precision; read `OffsetDateTime` via JDBC and convert via `toInstant()` to avoid depending on the DB session's display timezone.

`TIMESTAMPTZ` stores an instant, **not the original IANA timezone name**. If auditing the user's zone ID is required, store it in a separate column per contract. Never compare raw formatted SQL strings with `+07:00` offsets when the requirement is UTC instant equality.

### 12.3. Transaction Time Differs from Wall-Clock Time

Inside a long transaction, multiple `INSERT`s using `DEFAULT CURRENT_TIMESTAMP` receive the identical transaction-start timestamp. That is expected behavior, not a bug. If business needs per-statement or per-event precision, pick the matching SQL clock function and document the contract.

**Diagnosis:** when audit timestamps match unexpectedly, inspect the SQL clock function and transaction boundaries before adding `sleep` to tests.

## 13. Generated Values in UPDATE, UPSERT, and Triggers

Not every write is a plain `INSERT`.

### 13.1. Standard Update

```sql
UPDATE purchase_order
SET quantity = 3
WHERE request_id = ?
RETURNING id, quantity, line_total, updated_at, revision;
```

In Section 6's schema, the computed column recalculates for the new quantity and the trigger increments `revision`. This cleanly tests that **DB-generated values after update** synchronize back.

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

On conflict, `DO UPDATE` fires the update trigger and increments `revision`, even if the new quantity equals the old value unless the trigger checks for actual changes. Clarify this business decision: should idempotent retries bump audit revision?

**Never use** `getGeneratedKeys`/`RETURNING` returning an ID to infer a brand-new row was created. With `ON CONFLICT DO UPDATE`, it may return an existing updated row; with `DO NOTHING`, it may return no row at all. Idempotency tests must distinguish **insert, update, and no-op**, not just non-null IDs.

### 13.3. Triggers Can Be Bypassed by Paths Outside the ORM Lifecycle

Bulk updates via JPQL or native SQL bypass JPA entity callbacks, yet DB triggers still fire whenever SQL updates covered columns and triggers are enabled. Conversely, application listeners may fire only through specific repository APIs.

Test **both write paths** whenever an app mixes JPA and JDBC:

- Writing via JPA repository → verify JPA callbacks and/or DB triggers per design.
- Writing via JDBC/native update → verify DB triggers still run, without mistakenly assuming JPA callbacks fired.

## 14. Transaction Rollbacks, Sequence Gaps, and Audit Side Effects

### 14.1. After Rollback, the Row Is Absent Even Though an ID Was Allocated

```text
BEGIN
  INSERT purchase_order (...) RETURNING id = 801
  INSERT downstream_table (...) -> ERROR
ROLLBACK

SELECT * FROM purchase_order WHERE id = 801 -> 0 rows

INSERT purchase_order (...) RETURNING id = 802 or another number
```

ID `801` stays consumed because sequences do not roll back; the row itself rolled back. Tests should guard:

1. When a transaction fails, **no business row commits**.
2. DB defaults/triggers inside that transaction leave no rolled-back mutations.
3. Sequence IDs may skip numbers—this is not a partial commit.
4. Any audit written via `REQUIRES_NEW` or an external service does not vanish with the main rollback.

Never write `assertThat(nextId).isEqualTo(failedId)`. Proper rollback tests query by `requestId`/business key and assert final persistence state.

### 14.2. Audit History in a Separate Transaction

An `AuditService` annotated with `REQUIRES_NEW` can commit an "attempted" audit record even when the business transaction rolls back. That may be intentional, yet it means the database did not roll back everything. Tests must assert explicitly:

- The `purchase_order` row does not exist after failure.
- `audit_attempt` exists or not per contract.
- The audit says "attempted", never falsely claiming "order committed".

### 14.3. Outbox Does Not Mean Event Published

If the app writes an outbox row inside the order transaction, test DB-generated outbox event IDs/timestamps as separate persistence state. Post-commit relays publish to Kafka; on rollback, the outbox row disappears with the order. Yet any Kafka message emitted *prior* to rollback is never retracted by PostgreSQL.

In HTTP → PostgreSQL → messaging tests, distinguish:

- Generated keys/audit fields on the **order row**.
- Generated values/IDs on the **outbox row**.
- Message key/event ID on Kafka.
- Consumer projection state after processing.

Asserting `order.id != null` does not prove downstream events carry accurate correlation or audit metadata.

## 15. Optimistic Locking and the `revision` Field

Many systems use `revision`/`version` to detect concurrent updates. In JPA:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

When JPA/Hibernate owns `@Version`, it injects version predicates into `UPDATE` statements to detect lost updates. If a database trigger **also increments the same version column**, ORM and DB fight over expected version numbers.

### Design Rules

- **ORM-owned version:** Hibernate increments `@Version`; DB column mapping aligns with no competing DB trigger incrementing that column.
- **DB-owned revision:** trigger increments revision and the app reloads it; optimistic locking requires explicit compare-and-swap SQL or compatible provider mappings.
- **Audit revisions are not automatically optimistic locks:** a trigger incrementing a counter does not guarantee concurrent writers fail on conflict.

### Testing Lost Updates Requires Two Real Transactions

Calling `repository.save` twice inside one persistence context is insufficient. You need:

1. Two transactions reading the same initial version.
2. Transaction 1 commits an update.
3. Transaction 2 attempts to update against the stale version.
4. Assert Transaction 2 is rejected or retried per contract.
5. Query final row: data is consistent and version incremented properly.

This is a dedicated concurrency test, distinct from the `id/generated values` test in Section 7. Never build races with `Thread.sleep`; use bounded barriers/latches/transaction coordination for reproducibility.

## 16. Common Pitfalls Testing Generated Values and Auditing

| Symptom | Likely Cause | Next Check |
|---|---|---|
| Entity has `id` yet DB has no row | Transaction rolled back after ID allocation | Transaction boundaries, exceptions, post-rollback query |
| Two IDs are non-contiguous | Sequence caching, rollbacks, concurrency, pool allocation | Never assert contiguous IDs; verify uniqueness/business key |
| `createdAt == null` right after `save()` | DB default ran yet ORM hasn't reloaded | `insertable=false` mapping, flush, refresh, generated-value strategy |
| DB `created_at` is `NULL` | ORM sent explicit `NULL` or schema default/migration missing | Real SQL `INSERT`, schema default, nullability |
| `updated_at` unchanged on JDBC update | Auditing only on JPA callbacks, no DB trigger | SQL path, listener/trigger, audit ownership |
| `updated_at` equals `created_at` | PostgreSQL transaction timestamp and precision | Time function, transaction boundary; do not rely solely on `isAfter` |
| `line_total` null on entity yet right in DB | Computed column not refreshed by ORM | `insertable=false/updatable=false`, reload |
| `INSERT` into `line_total` fails | PostgreSQL `GENERATED ALWAYS` forbids explicit writes | Check ORM insert columns and migrations |
| `revision` jumps by 2 per update | Both ORM `@Version` and trigger incrementing, or double update | SQL logs, revision owner, retries |
| Audit actor always `system` | Wrong `AuditorAware` fallback, security principal not propagated | Auth context, actor injection, mocked vs. live HTTP |
| Passes alone, fails in suite | Shared fixture/key, Spring context cache, container lifecycle | `requestId`, schema, context/DB URL, cleanup |
| Passes on H2, fails on PostgreSQL | Different engine defaults/identities/triggers/SQL dialects | PostgreSQL Testcontainers, real migrations |
| HTTP returns stale generated field | DTO mapped entity prior to reload/commit | Transaction order, refresh/`RETURNING`, response mapping |
| Kafka event timestamp differs from DB | Publisher called `Instant.now()` separately or wrong mapping | Source of truth, outbox snapshot, event payload |

**Read logs accurately:** if Testcontainers fails to start, generated-value logic isn't proven broken. If migrations omit a trigger, the bug is in schema/deployment. If migrations match yet the ORM sends `NULL` to a defaulted column, the bug is in mapping/SQL generation. If the DB row is right while the HTTP response is wrong, look at entity/DTO synchronization or serialization.

## 17. Fixture and CI Practices Preventing False Greens

### 17.1. Identified Fixtures and Explicit Cleanup

- Every test generates its own `requestId`/`customerId`; never hardcode auto-generated PKs.
- Query by business key or the **actual returned ID**.
- Never assume test tables start empty, IDs start at 1, or sequences reset on cleanup.
- Delete only test-owned keys; never `TRUNCATE` shared tables under parallel execution.
- When FKs, outbox rows, or consumers are involved, clean up across all related tables/side effects or isolate schemas/containers.

### 17.2. Keep Real Migrations in Tests

Never write a custom `CREATE TABLE` diverging from production and claim production ORM works. With Testcontainers, let Spring Boot/Flyway/Liquibase run real migrations and verify identity columns, defaults, computed expressions, triggers, and constraints. If supporting multiple DB engines, run engine-specific suites rather than testing PostgreSQL syntax on H2.

### 17.3. Never Let JUnit `@Transactional` Mask Commits

`@DataJpaTest` auto-rolls back by default—great for mapping tests, insufficient for proving **generated values survive commit**, which needs real transaction boundaries and post-commit read-backs. Under `@SpringBootTest(RANDOM_PORT)`, HTTP server requests run on separate threads and JUnit's test-managed transaction never rolls back server commits.

### 17.4. Controlling Time and Timezones

- Pair `Instant`/`OffsetDateTime` with `TIMESTAMPTZ`.
- Keep time ownership clear: Java `Clock` or DB timestamp functions.
- Avoid `updatedAt > createdAt` tests relying on arbitrary sleeps.
- With Spring auditing, inject a test `Clock`/`DateTimeProvider` for exact timestamp assertions.
- With DB auditing, test documented invariants/precision against the real DB clock.

### 17.5. CI Quality Gates

- Jobs must actually execute integration test tasks/plugins, not merely compile or run unit tests.
- JUnit XML reports must contain zero skipped required tests due to missing Docker.
- PostgreSQL image/tag is deliberately chosen and migrations execute cleanly.
- Failures preserve `requestId`, image/version, migration IDs, SQLSTATE, root cause exception, returned generated values, and read-back results.
- Redact credentials, tokens, and PII from CI artifacts.
- Never equate `BUILD SUCCESSFUL` with proof `PurchaseOrderDatabaseValuesIT` ran if discovery skipped the class.

## 18. Practice: Debugging Three Data-Generation Mechanisms

**Context:** A Spring Boot app exposes `POST /api/orders`. The controller calls `OrderService`, which persists a JPA entity into PostgreSQL Testcontainers and returns a response with `id`, `lineTotal`, and `createdAt`. Another background job updates quantity via JDBC.

### Scenario A — Response `lineTotal == null`

**Given:** client sends `quantity = 2`, `unitPrice = 12.50`.

**When:** PostgreSQL computes `line_total` via a generated column, the ORM persists the entity, and the controller immediately maps the DTO.

**Observed:** DB stores `25.00`, yet HTTP response returns `lineTotal: null`.

**Task:** Explain why the DB is right while the entity lacks the value, propose `flush` + `refresh` or appropriate generated-value mappings, and add two assertions: HTTP response == `25.00` and PostgreSQL `line_total == 25.00`.

**Hint:** Inspect `@Column(insertable=false, updatable=false)`, SQL `INSERT`/`RETURNING`, and Hibernate version. Never "fix" this by deleting the generated column or recalculating `lineTotal` inside the test to match the expected value.

### Scenario B — `updatedAt` Unchanged After JDBC Update

**Given:** JPA auditing uses `@LastModifiedDate` on the entity. A background job calls `jdbc.update("UPDATE purchase_order SET quantity=? ...")`.

**Observed:** `quantity` updates while `updated_at` remains unchanged.

**Task:** Contrast JPA callbacks with DB triggers. If every SQL writer must update the timestamp, choose an appropriate trigger; if only JPA writes should audit, document that boundary. Add a PostgreSQL JDBC update test verifying actual behavior rather than mocking repositories.

### Scenario C — ID Skips After Rollback

**Given:** An `INSERT` gets `id=500`, then the transaction fails and rolls back. The next `INSERT` receives `id=501` or another number.

**Observed:** A test asserting contiguous IDs relative to the last committed row fails.

**Task:** Explain why sequence gaps are normal; rewrite assertions around business keys, unique IDs, and post-commit/post-rollback row state. Never reset sequences across a suite just to hardcode IDs.

### Advanced Exercise: Audit Actors and Optimistic Locking

Add two-user concurrent edits on the same order:

- Actor A creates the order: `created_by=A`.
- Actor B edits quantity: `updated_by=B`, while `created_by` stays `A`.
- Two transactions read the same old version: only one update commits per optimistic locking contract.

Pick a single owner for `version` (ORM or DB) so triggers and `@Version` never compete over the same column. Use real auth/transaction test fixtures without real tokens.

### Assertion Design Sheet

| Boundary | Input or Trigger | Expectation |
|---|---|---|
| HTTP request | `requestId`, `quantity`, `unitPrice` | Valid input; omits generated ID/audit fields |
| PostgreSQL `INSERT` | Omit `id`, `line_total`, audit fields | Positive ID, right total, non-null timestamps |
| JPA lifecycle | Persist → flush → refresh | Entity reflects DB-generated values per mapping |
| Transaction commit | Service transaction completes | Independent query sees accurate row |
| PostgreSQL `UPDATE` | `quantity` from 2 to 3 | Total `37.50`, `revision +1`, `created_at` unchanged |
| Auditing actor | Distinct auth principals | `created_by` keeps original actor; `updated_by` tracks editor |
| Transaction rollback | Error after `INSERT` | Row absent; sequence gaps permitted |
| Kafka/outbox (if present) | Post-commit publish | Event ID, correlation, and audit metadata match contract |

**Completion criteria:** tests include at least one assertion against **real PostgreSQL**, never confuse managed entity fields with committed rows, and state JPA, JDBC, HTTP, and broker scopes accurately.

## 19. Pre-Merge Review Checklist

- [ ] Identified the exact owner of every generated field: application, ORM, or database?
- [ ] Primary key uses `IDENTITY`, `SEQUENCE`, or `UUID` consistently across migrations and mappings?
- [ ] Never asserts IDs start at 1, are contiguous, or have no gaps after rollbacks?
- [ ] For DB-defaulted columns, does the ORM omit them on `INSERT` instead of passing `NULL`?
- [ ] Do generated columns specify `insertable=false/updatable=false` or compatible mappings?
- [ ] Verified SQL `RETURNING` / JDBC generated keys and entity synchronization?
- [ ] Do tests distinguish `persist`, `flush`, `refresh`, and `commit`?
- [ ] Post-commit, do tests query the DB by PK/business key to verify real state?
- [ ] Is `created_at` populated properly and immutable across updates?
- [ ] Does `updated_at` update across every write path requiring auditing (JPA/JDBC/native)?
- [ ] Are PostgreSQL time functions, precision, and timezone contracts defined?
- [ ] Do `created_by`/`updated_by` capture the scenario's real actor rather than a wrong system fallback?
- [ ] Avoids having both JPA auditing and DB triggers write the same field without clear rules?
- [ ] When using `@Version`, are competing version-incrementing triggers absent?
- [ ] Do rollback tests verify row absence after ID allocation without treating sequence gaps as failures?
- [ ] If outbox/Kafka exist, are DB-generated fields distinguished from published message fields?
- [ ] Do fixtures use unique IDs, clean up properly per table/FK, and isolate from other tests?
- [ ] Does PostgreSQL Testcontainers run real migrations without accidentally falling back to H2?
- [ ] Are tests free of false greens from JUnit rollbacks, mocked repositories, or skipped discovery?
- [ ] Do CI logs reveal root causes without exposing secrets or sensitive data?

## 20. Self-Check Questions

**1. Does an entity having a non-null `id` after `persist()` prove the row committed?** No. IDs can be assigned pre-commit; the transaction may still roll back leaving no row.

**2. Why can sequence-based IDs skip numbers after a rollback?** Because PostgreSQL sequence allocations do not roll back with transactions and may also cache or serve concurrent callers.

**3. Key difference between `IDENTITY` and `SEQUENCE` for an ORM?** `IDENTITY` generally ties key retrieval to `INSERT`, whereas `SEQUENCE` can pre-allocate IDs before `INSERT`; details vary by provider/dialect.

**4. Does `DEFAULT CURRENT_TIMESTAMP` automatically update `updated_at` on every `UPDATE`?** No. Defaults normally apply when `INSERT` omits the column; `UPDATE`s require triggers or application auditing.

**5. If `INSERT` passes an explicit `NULL` to a defaulted column, does the DB substitute the default?** Not under standard SQL; defaults apply only when the column is omitted or the `DEFAULT` keyword is used.

**6. Can an ORM write arbitrary values to a `GENERATED ALWAYS` computed column?** No per schema rules; mappings should exclude the column from `INSERT`/`UPDATE`.

**7. Why call `refresh` after `flush` when the database populates columns?** `flush` emits SQL without automatically updating all entity fields with DB-computed defaults/expressions; `refresh`/reload pulls real DB state back.

**8. Does `refresh` mean the transaction committed?** No. It reads within the active persistence context/transaction; verify post-commit separately when durability is required.

**9. Does JPA `@LastModifiedDate` fire when a job calls `JdbcTemplate.update(...)`?** Not by default, because JDBC bypasses JPA lifecycle callbacks.

**10. Do DB triggers automatically know the authenticated HTTP user?** No. Actor context must be passed safely into the DB transaction/session, or the application must manage actor auditing.

**11. Should you assert `updated_at > created_at` after two rapid back-to-back commands?** Not as the sole signal; precision and clock granularity make it flaky. Rely on business invariants/`revision` and explicit time policies.

**12. Is `CURRENT_TIMESTAMP` in PostgreSQL a wall clock that advances on every call?** No; it reflects transaction start time. Use `clock_timestamp()` when per-call wall-clock time is required.

**13. Why avoid letting both DB triggers and Hibernate `@Version` increment the same version column?** Competing owners desynchronize expected versions and break optimistic locking.

**14. If the DB row is right while the HTTP response lacks `lineTotal`, where is the bug?** Usually in synchronizing DB-generated values into the ORM/DTO or response-mapping timing, not in the computed column itself.

**15. In an integration test, what is the strongest proof values were persisted?** Querying the right PostgreSQL datasource **after the transaction commits** and asserting contract values, rather than inspecting managed objects alone.

**Conclusion:** Generated keys, auditing, and database-generated values form a contract across **application, ORM, transaction manager, and PostgreSQL**. Reliable testing requires identifying each field's owner, never confusing ID assignment or flush with commit, synchronizing entities with DB-computed fields, testing auditing across every active write path, and accepting sequence gaps after rollbacks. Combining JUnit/Spring TestContext, Testcontainers, isolated fixtures, and post-commit read-backs turns assumptions about `@GeneratedValue`, `DEFAULT`, and triggers into repeatable persistence proof in CI.
