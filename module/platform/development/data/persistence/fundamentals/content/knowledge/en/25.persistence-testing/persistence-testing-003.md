# Contract-Based Testing of Create, Read, Update, and Delete

A Java repository exposes `create()`, `findById()`, `update()`, and `delete()`. A test calls each method, gets no exception, and concludes CRUD is correct. Yet what happens when creating a duplicate-key record, when another tenant guesses an ID, when two requests modify the same record, or when querying a list after soft deletion?

**Contract-based CRUD testing** means defining inputs, pre- and post-states, return values, failures, data invariants, and transaction guarantees for each operation; then proving the implementation complies even under errors and concurrent access.

This lesson belongs to the **Persistence Testing** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. It connects Java persistence with data modeling, SQL, indexes, transactions, isolation, concurrency, connection errors, security, and performance. Examples throughout use PostgreSQL, Spring JdbcTemplate, and JUnit.

> **Principle:** CRUD is not just four verbs. An implementation fulfills its contract when data is persisted, read, modified, and deleted with the exact published semantics, without leaking data or breaking invariants across supported execution schedules.

## 1. Learning Objectives

After this lesson, learners can:

- Write Create, Read, Update, and Delete contracts covering success, not found, duplicate, conflict, and infrastructure errors.
- Distinguish domain unit tests, application unit tests with mocks, repository integration tests, API contract tests, and end-to-end tests.
- Build isolated fixtures/cleanup independent of test execution order or production data.
- Verify SQL–Java mapping, PRIMARY KEY, UNIQUE, CHECK, NOT NULL, numerics, timestamps, and schema migrations.
- Verify tenant isolation, access control, soft delete, and identifier reuse policies.
- Verify atomic rollback and commit boundaries.
- Detect lost updates using optimistic locking and coordinated parallel tests.
- Classify validation, duplicate, retryable, connection failure, and ambiguous commit errors.
- Test pagination, sorting, result limits, and N+1 risks.
- Use a coverage matrix and pass/fail criteria for the persistence layer.

## 2. What Is a Data Contract?

A contract is more than a method signature. It encompasses:

1. **Precondition:** what constitutes valid input, which tenant is permitted, what initial state is required?
2. **Effect:** which rows are created, modified, or hidden; are there any other side effects?
3. **Return:** ID/object, Optional, boolean, row count, or result type?
4. **Failure:** how are duplicate, conflict, not found, and timeouts represented?
5. **Atomicity:** which transaction does the method participate in; who commits?
6. **Concurrency:** are two competing requests allowed to succeed together?
7. **Visibility:** what must read-after-write see; is there a replica or stale cache?
8. **Security:** do queries protect tenants and enforce least-privilege access?
9. **Durability:** a successful statement differs from an acknowledged COMMIT.

### 2.1. Sample CRUD matrix

A product belongs to a tenant, has an ID, a unique SKU per tenant, non-negative price, version incremented on changes, and soft deletion:

| Operation | Success | Non-success cases | State to verify |
|---|---|---|---|
| Create | One product, version=0 | Duplicate ID/SKU, violated constraint | No extra rows |
| Read active | Exact active object | Missing, wrong tenant, deleted | Data not modified |
| Update price | One row matching expectedVersion | Wrong version, deleted, missing | New price, version incremented by one |
| Soft delete | Marked deleted, version incremented | Wrong tenant/version or already deleted | Read active hides it; row remains |
| Retry write | Per idempotency contract if any | Commit outcome may be unknown | No duplicate business action on replay |

This is **one specific contract**, not a default for every system. Other apps may hard delete or distinguish Conflict/NotFound. Tests must adhere to the agreed-upon choices rather than guessing from method names.

### 2.2. Do not just verify JDBC calls

~~~java
verify(jdbcTemplate, times(1)).update(anyString(), any());
~~~

This test does not know whether the SQL filtered by tenant, which row was modified, which constraint fired, or whether the transaction rolled back. Mocks are useful for orchestration but do not replace integration tests on PostgreSQL.

## 3. Example Data Model

~~~sql
CREATE TABLE products (
    tenant_id bigint NOT NULL,
    id uuid NOT NULL,
    sku text NOT NULL,
    name text NOT NULL,
    price numeric(12, 2) NOT NULL,
    version bigint NOT NULL DEFAULT 0,
    deleted_at timestamptz NULL,
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT products_sku_tenant_unique UNIQUE (tenant_id, sku),
    CONSTRAINT products_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT products_price_nonnegative CHECK (price >= 0),
    CONSTRAINT products_version_nonnegative CHECK (version >= 0)
);

CREATE INDEX idx_products_active_tenant_sku
    ON products (tenant_id, sku)
    WHERE deleted_at IS NULL;
~~~

Contract characteristics:

- The same UUID can exist in two tenants because the primary key comprises tenant_id and id.
- SKU cannot be duplicated within the same tenant, **even if the old record is soft-deleted**, because UNIQUE has no deleted_at condition.
- Price uses numeric(12,2) and Java BigDecimal; scale/rounding rules must be specified.
- version=0 on creation; successful update/delete increments version.
- Soft delete retains rows for audit; active read paths filter `deleted_at IS NULL`.

### 3.1. Invariants to verify

~~~text
(tenant_id, sku) is unique.
price >= 0, representable as numeric(12,2).
version >= 0.
Rows with non-NULL deleted_at do not appear in findActive.
Update/Delete only alters rows matching tenant, id, and version.
~~~

Rules protected by DB CHECK/UNIQUE must be verified against a real DB; rules without constraints (like tenant_id > 0 if invariant) must be enforced in the application or backed by a matching CHECK. DDL/migrations used in tests should match production, rather than building a different schema and treating tests as proof of production.

### 3.2. Fixtures should include

- Tenants 101 and 202; the same product UUID in both tenants with different prices.
- Valid SKU and duplicate SKU within the same tenant.
- Prices 0, 19.90, and an invalid price.
- Unicode names and whitespace-only names.
- Active products and soft-deleted products.
- Versions 0, 1, and a stale version to trigger conflicts.
- Concurrent update or transaction rollback scenarios.

Do not let tests depend on execution order or leftover records from previous runs.

## 4. Contract-Compliant Port and Adapter

~~~java
import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;

public record CreateProduct(
    long tenantId, UUID id, String sku, String name, BigDecimal price
) {}

public record ProductView(
    long tenantId, UUID id, String sku, String name,
    BigDecimal price, long version
) {}

public interface ProductRepository {
    void create(CreateProduct product);

    Optional<ProductView> findActive(long tenantId, UUID productId);

    boolean updatePriceIfVersionMatches(
        long tenantId, UUID productId,
        long expectedVersion, BigDecimal newPrice
    );

    boolean softDeleteIfVersionMatches(
        long tenantId, UUID productId, long expectedVersion
    );
}
~~~

Interface contract:

- create() completes normally after INSERT succeeds within the participating transaction; if an outer transaction exists, it does not yet prove COMMIT.
- findActive() returns Optional.empty() if missing, wrong tenant, or deleted. It may intentionally avoid distinguishing these cases to prevent leaking another tenant's records.
- Update/Delete returns true when one row matching tenant/id/version is modified; false if no row matches. A boolean does not distinguish not found, deleted, and stale version.
- Caller/application service chooses HTTP status and domain errors.
- Replaying an update with the old expectedVersion after a successful update returns false; that does not imply the first attempt failed.

## 5. JDBC Adapter for Testing

A minimal implementation using JdbcTemplate and WHERE clauses on tenant, ID, and version:

~~~java
import java.sql.ResultSet;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcProductRepository implements ProductRepository {
    private final JdbcTemplate jdbc;

    public JdbcProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static final RowMapper<ProductView> PRODUCT_MAPPER =
        (ResultSet rs, int row) -> new ProductView(
            rs.getLong("tenant_id"),
            rs.getObject("id", UUID.class),
            rs.getString("sku"),
            rs.getString("name"),
            rs.getBigDecimal("price"),
            rs.getLong("version")
        );

    @Override
    public void create(CreateProduct p) {
        int rows = jdbc.update(
            """
            INSERT INTO products
                (tenant_id, id, sku, name, price, version)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            p.tenantId(), p.id(), p.sku(), p.name(), p.price()
        );
        if (rows != 1) {
            throw new IllegalStateException("Unexpected insert count");
        }
    }

    @Override
    public Optional<ProductView> findActive(
            long tenantId, UUID productId) {
        List<ProductView> rows = jdbc.query(
            """
            SELECT tenant_id, id, sku, name, price, version
            FROM products
            WHERE tenant_id = ? AND id = ?
              AND deleted_at IS NULL
            """,
            PRODUCT_MAPPER, tenantId, productId
        );
        return rows.stream().findFirst();
    }

    @Override
    public boolean updatePriceIfVersionMatches(
            long tenantId, UUID productId,
            long expectedVersion, BigDecimal newPrice) {
        return jdbc.update(
            """
            UPDATE products
            SET price = ?, version = version + 1
            WHERE tenant_id = ? AND id = ?
              AND deleted_at IS NULL AND version = ?
            """,
            newPrice, tenantId, productId, expectedVersion
        ) == 1;
    }

    @Override
    public boolean softDeleteIfVersionMatches(
            long tenantId, UUID productId, long expectedVersion) {
        return jdbc.update(
            """
            UPDATE products
            SET deleted_at = now(), version = version + 1
            WHERE tenant_id = ? AND id = ?
              AND deleted_at IS NULL AND version = ?
            """,
            tenantId, productId, expectedVersion
        ) == 1;
    }
}
~~~

This is an illustrative adapter without validation, authorization, or idempotency at the application boundary. JdbcTemplate binds parameters rather than concatenating input into SQL; within a Spring transaction, operations sharing the DataSource can participate in the current transaction. A successful SQL update **does not automatically prove** the outer transaction committed.

## 6. Testing at the Right Boundaries

| Test Type | Can Prove | Does Not Prove |
|---|---|---|
| Domain unit test | Pure Java validation/rules | SQL, locking, constraints |
| Service test with fake/mock | Orchestration, error mapping | DB isolation, schema |
| Repository integration on PostgreSQL | Mapping, SQL, CHECK/UNIQUE, CAS, rollback | Full system HTTP/auth |
| API contract test | Status, body, errors, ETag, endpoint auth | Failover if infra is mocked |
| End-to-end/fault injection | Multi-service interaction and recovery | Does not replace small tests with clear invariants |

For PostgreSQL-specific SQLSTATEs, UUIDs, numerics, transaction isolation, or locking, an H2/SQLite test can yield different results. Use real PostgreSQL for guarantees that must hold in production.

## 7. PostgreSQL Testcontainers and Fixture Setup

One option using JUnit 5 + Spring Boot + Testcontainers, assuming real migrations create the `products` table:

~~~java
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class ProductRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", postgres::getJdbcUrl);
        p.add("spring.datasource.username", postgres::getUsername);
        p.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired ProductRepository repository;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void clean() {
        // Use only when the test owns a dedicated database, not run in parallel.
        jdbc.execute("TRUNCATE TABLE products");
    }

    private static CreateProduct sample(
            long tenant, UUID id, String sku, String name, String price) {
        return new CreateProduct(
            tenant, id, sku, name, new BigDecimal(price)
        );
    }

    // Subsequent tests are methods in this class.
}
~~~

Dependencies required include Spring Test, JUnit Jupiter, Testcontainers PostgreSQL/JUnit, PostgreSQL driver, and Flyway/Liquibase or a production-equivalent schema mechanism. When the app has multiple DataSources, explicitly configure which bean points to the container. In CI environments, Docker/a container runtime or a managed test DB solution is required.

### 7.1. Isolating tests properly

- Each test prepares its own data; no dependencies on other tests.
- TRUNCATE is only used in an isolated container/schema, never on production or shared staging.
- When schemas have FKs, cleanup strategies must account for dependent tables instead of abusing CASCADE.
- `@Transactional` on test methods with post-test rollback is useful in some cases, yet **masks real commits**; it does not prove deferrable constraints or cross-connection visibility.
- In concurrency tests, other threads normally do not join the test thread's transaction; fixtures must be committed before those threads read them.
- Large-data tests should use controlled seeds rather than inserting millions of rows in every unit test.

## 8. Create: Values, Constraints, and Boundary Data

### 8.1. Create and read back all fields

~~~java
@Test
void createPersistsFieldsAndInitialVersion() {
    UUID id = UUID.randomUUID();
    repository.create(sample(
        101L, id, "SKU-1", "Cà phê rang", "19.90"
    ));

    ProductView actual = repository.findActive(101L, id).orElseThrow();

    assertEquals(101L, actual.tenantId());
    assertEquals(id, actual.id());
    assertEquals("SKU-1", actual.sku());
    assertEquals("Cà phê rang", actual.name());
    assertEquals(0, actual.price().compareTo(new BigDecimal("19.90")));
    assertEquals(0L, actual.version());
}
~~~

With BigDecimal, compareTo compares numerical value; equals also checks scale. If the contract mandates exact scale 2, add `assertEquals(2, actual.price().scale())`. With an auto-committing adapter and no outer transaction, a fresh query verifies committed data; when testing inside an outer transaction, the commit point must be considered.

### 8.2. Duplicate primary key

~~~java
@Test
void duplicateIdIsRejectedWithoutOverwritingOriginal() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "A", "Bút", "9.90"));

    assertThrows(DuplicateKeyException.class, () ->
        repository.create(
            sample(101L, id, "B", "Bút mới", "11.00")
        )
    );

    ProductView persisted = repository.findActive(101L, id).orElseThrow();
    assertEquals("A", persisted.sku());
    assertEquals(0, persisted.price().compareTo(new BigDecimal("9.90")));
}
~~~

The exception class follows typical JdbcTemplate and Spring exception translation. If the adapter defines its own domain exceptions, tests should assert the adapter's contract. More important than the exception name is that the original record **was not overwritten**.

### 8.3. Duplicate SKU within a tenant vs. across tenants

~~~java
@Test
void duplicateSkuWithinTenantIsRejected() {
    UUID one = UUID.randomUUID();
    UUID two = UUID.randomUUID();
    repository.create(sample(101L, one, "S-1", "Tập", "12.00"));

    assertThrows(DuplicateKeyException.class, () ->
        repository.create(sample(101L, two, "S-1", "Khác", "13.00"))
    );
    assertTrue(repository.findActive(101L, two).isEmpty());
}

@Test
void sameSkuCanExistInAnotherTenant() {
    repository.create(sample(
        101L, UUID.randomUUID(), "S-1", "Tập A", "12.00"
    ));
    repository.create(sample(
        202L, UUID.randomUUID(), "S-1", "Tập B", "21.00"
    ));
}
~~~

### 8.4. Price and name constraints

~~~java
@Test
void negativePriceFailsAndDoesNotCreateProduct() {
    UUID id = UUID.randomUUID();
    assertThrows(DataIntegrityViolationException.class, () ->
        repository.create(sample(
            101L, id, "NEG", "Sai giá", "-1.00"
        ))
    );
    assertTrue(repository.findActive(101L, id).isEmpty());
}

@Test
void blankNameFails() {
    assertThrows(DataIntegrityViolationException.class, () ->
        repository.create(sample(
            101L, UUID.randomUUID(), "BLANK", "   ", "10.00"
        ))
    );
}
~~~

The sample schema has no `CHECK btrim(sku) <> ''`, so if business rules forbid blank SKUs, that is a **contract gap to add** in validation or schema. A test should not claim an invariant is DB-enforced if the DDL does not express it.

### 8.5. Numeric and precision boundaries

Test BigDecimal 0, large values within limits, and values with too many decimal places. PostgreSQL `numeric(12,2)` can round values with greater scale inserted into the column. If business rules **forbid silent rounding**, Java must validate using e.g. `setScale(2, RoundingMode.UNNECESSARY)` and test that non-representable inputs are rejected **before** INSERT.

## 9. Read: Verifying Absence, Tenant Scope, and Deleted Data

### 9.1. Not found must differ from infrastructure errors

~~~java
@Test
void findMissingProductReturnsEmpty() {
    assertTrue(repository.findActive(
        101L, UUID.randomUUID()
    ).isEmpty());
}
~~~

Do not catch timeouts or SQLExceptions and convert all of them to `Optional.empty()`. That can trick the application into treating a network failure as “does not exist”, creating duplicate records or returning false 404s.

### 9.2. Other tenants must not read data

~~~java
@Test
void findIsScopedByTenantEvenForSameId() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "A", "Tên A", "10.00"));
    repository.create(sample(202L, id, "B", "Tên B", "20.00"));

    ProductView a = repository.findActive(101L, id).orElseThrow();
    ProductView b = repository.findActive(202L, id).orElseThrow();

    assertEquals("Tên A", a.name());
    assertEquals("Tên B", b.name());
    assertEquals(101L, a.tenantId());
    assertEquals(202L, b.tenantId());
    assertTrue(repository.findActive(303L, id).isEmpty());
}
~~~

The same UUID in two tenants is valid under key `(tenant_id,id)`, so this test catches SQL WHERE clauses that filter only by `id` and omit `tenant`. However, **SQL tenant-scoping does not replace API authorization**: `tenantId` must come from a trusted security context, not merely client-supplied JSON.

### 9.3. Read-after-write and replicas

If `create()` writes to primary yet `findActive()` reads from an asynchronous replica, a GET immediately after POST can return not found because the replica has not replayed yet. Tests must state the contract:

- Is read-your-writes promised?
- Does the read path target primary or replica?
- If replica, should it wait for version/LSN or may it return stale data?
- Can a cache return stale data even after DB commit?
- Does reading inside a `REPEATABLE READ` transaction preserve an older snapshot?

Do not use a couple of sleeps and retries that happen to succeed by luck as proof of consistency guarantees.

### 9.4. Field mapping and connection lifecycle

Verify UUID, BigDecimal, timestamps, nullables, enums, and Unicode encoding per contract. When ResultSet holds NULL, do not turn it into 0 or empty string unless defined. When queries fail, return meaningful infrastructure errors and release JDBC resources. Do not leak raw ResultSet/lazy Streams out to controllers to be consumed after the transaction closes.

## 10. Update: Changing Exact Fields, Incrementing Version, and Detecting Conflicts

### 10.1. Happy path

~~~java
@Test
void updateChangesPriceAndVersionButPreservesOtherFields() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "U-1", "Bút", "11.00"));

    assertTrue(repository.updatePriceIfVersionMatches(
        101L, id, 0L, new BigDecimal("15.50")
    ));

    ProductView actual = repository.findActive(101L, id).orElseThrow();
    assertEquals(0, actual.price().compareTo(new BigDecimal("15.50")));
    assertEquals(1L, actual.version());
    assertEquals("U-1", actual.sku());
    assertEquals("Bút", actual.name());
}
~~~

Do not only check the new price; a buggy SQL UPDATE might accidentally overwrite name/sku or reset version. Contracts must specify which fields **are allowed to change**.

### 10.2. Stale version must not overwrite newer data

~~~java
@Test
void staleVersionIsRejectedWithoutLostUpdate() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "U-2", "Sổ", "20.00"));

    assertTrue(repository.updatePriceIfVersionMatches(
        101L, id, 0L, new BigDecimal("25.00")
    ));

    assertFalse(repository.updatePriceIfVersionMatches(
        101L, id, 0L, new BigDecimal("30.00")
    ));

    ProductView actual = repository.findActive(101L, id).orElseThrow();
    assertEquals(0, actual.price().compareTo(new BigDecimal("25.00")));
    assertEquals(1L, actual.version());
}
~~~

False can mean missing, deleted, or stale version; if the API needs to distinguish them, it must re-read from an authoritative source under the appropriate authorization policy. Do not return “updated” simply because the client sent a valid PATCH.

### 10.3. Wrong tenant must not mutate another's row

~~~java
@Test
void updateOfOtherTenantDoesNotMutateProduct() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "U-3", "Sách", "10.00"));

    assertFalse(repository.updatePriceIfVersionMatches(
        202L, id, 0L, new BigDecimal("1.00")
    ));

    ProductView actual = repository.findActive(101L, id).orElseThrow();
    assertEquals(0, actual.price().compareTo(new BigDecimal("10.00")));
    assertEquals(0L, actual.version());
}
~~~

### 10.4. Constraint failure must not apply the update

~~~java
@Test
void invalidUpdateLeavesExistingStateIntact() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "U-4", "Giấy", "15.00"));

    assertThrows(DataIntegrityViolationException.class, () ->
        repository.updatePriceIfVersionMatches(
            101L, id, 0L, new BigDecimal("-10.00")
        )
    );

    ProductView actual = repository.findActive(101L, id).orElseThrow();
    assertEquals(0, actual.price().compareTo(new BigDecimal("15.00")));
    assertEquals(0L, actual.version());
}
~~~

Under autocommit, PostgreSQL rejects statements violating CHECK and applies no change. Inside a multi-statement transaction, after an SQL error you must handle the DBMS's aborted transaction state and roll back at the owning scope rather than assuming the transaction can continue normally.

## 11. Delete: Choosing Clearly Between Soft Delete and Hard Delete

In the example, Delete means setting `deleted_at` and incrementing `version`, rather than physically deleting.

### 11.1. Product disappears from active reads while the row remains

~~~java
@Test
void softDeleteHidesActiveRecordButRetainsRow() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "D-1", "Tài liệu", "8.00"));

    assertTrue(repository.softDeleteIfVersionMatches(101L, id, 0L));
    assertTrue(repository.findActive(101L, id).isEmpty());

    Map<String, Object> stored = jdbc.queryForMap(
        """
        SELECT version, deleted_at
        FROM products WHERE tenant_id = ? AND id = ?
        """,
        101L, id
    );
    assertEquals(1L, ((Number) stored.get("version")).longValue());
    assertNotNull(stored.get("deleted_at"));
}
~~~

A test checking only `Optional.empty()` could miss an implementation unintentionally issuing a physical DELETE. Hence we directly query to confirm **the row still exists** with the expected version/timestamp.

### 11.2. Deleting again and updating a deleted row

~~~java
@Test
void deletedProductCannotBeModifiedOrDeletedAgain() {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "D-2", "Vở", "10.00"));
    assertTrue(repository.softDeleteIfVersionMatches(101L, id, 0L));

    assertFalse(repository.softDeleteIfVersionMatches(101L, id, 1L));
    assertFalse(repository.updatePriceIfVersionMatches(
        101L, id, 1L, new BigDecimal("20.00")
    ));
}
~~~

At the repository layer, the second delete returns false. At the HTTP API, DELETE may be designed to be idempotent regarding **final effect** and return 204 even when the resource is already deleted; HTTP idempotency does not require identical response codes on every call. The API layer must publish this clearly.

### 11.3. Soft delete still occupies the UNIQUE key

The example schema uses `UNIQUE(tenant_id, sku)` across deleted rows too. If business rules want SKU reuse after soft delete, schema/contract must change—e.g. using a partial unique index for active rows—and tests must verify two concurrent INSERTs with the same SKU. Do not unilaterally alter uniqueness just to make a test pass.

### 11.4. Hard delete requires dedicated tests

If business rules use physical DELETE, verify that the row actually disappears from the table, FK/ON DELETE policies behave properly, and related audit/retention/side effects are handled. A DELETE command does not automatically purge copies in WAL, replicas, backups, caches, or search indexes. Do not abuse CASCADE for test cleanup as it easily masks data-protection bugs.

## 12. Transactions: Proving Atomicity and Rollback

A use case may create a product and write an audit/outbox row together. Testing each INSERT individually does not prove both changes commit atomically.

### 12.1. Testing rollback after a step has already written

With `TransactionTemplate tx` injected in the integration test using the same DataSource's transaction manager:

~~~java
@Test
void failedTransactionDoesNotPersistProduct() {
    UUID id = UUID.randomUUID();

    assertThrows(IllegalStateException.class, () ->
        tx.executeWithoutResult(status -> {
            repository.create(
                sample(101L, id, "TX-1", "Thử nghiệm", "5.00")
            );
            throw new IllegalStateException("Later operation failed");
        })
    );

    assertTrue(repository.findActive(101L, id).isEmpty());
}
~~~

Do not wrap the test in an outer `@Transactional` test rollback if the goal is to prove real commit/rollback. For multi-table use cases, induce the failure at the audit/outbox step and assert **all** tables rolled back.

### 12.2. Reading across two connections and isolation

~~~text
Connection A: BEGIN
Connection A: INSERT P1 (uncommitted)
Connection B: SELECT P1 at READ COMMITTED -> not visible
Connection A: COMMIT
Connection B: SELECT P1 with a new statement/snapshot -> visible
~~~

If B holds an earlier `REPEATABLE READ` snapshot, the result can still be old even after A commits. Tests must specify isolation level, read source (primary or replica), and snapshot timing.

### 12.3. Side effects outside the DB

PostgreSQL rollback does not unsend an email or undo a payment API call already confirmed by another system. For workflows spanning beyond one DB, test application services and outbox/idempotency integration separately. Do not assume local `@Transactional` guarantees atomicity across HTTP/brokers.

## 13. Concurrency: Two Writers Using the Same expectedVersion

### 13.1. Testing two competing updates

Example using `java.util.concurrent.*` and the `sample` helper of `ProductRepositoryIT`:

~~~java
@Test
void sameVersionCannotBeUpdatedTwice() throws Exception {
    UUID id = UUID.randomUUID();
    repository.create(sample(101L, id, "RACE", "Giấy", "10.00"));

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<Boolean> one = pool.submit(() -> {
            start.await();
            return repository.updatePriceIfVersionMatches(
                101L, id, 0L, new BigDecimal("11.00")
            );
        });
        Future<Boolean> two = pool.submit(() -> {
            start.await();
            return repository.updatePriceIfVersionMatches(
                101L, id, 0L, new BigDecimal("12.00")
            );
        });

        start.countDown();
        boolean a = one.get(10, TimeUnit.SECONDS);
        boolean b = two.get(10, TimeUnit.SECONDS);

        assertTrue(a ^ b, "Exactly one writer should succeed");
        ProductView actual = repository.findActive(101L, id).orElseThrow();
        assertEquals(1L, actual.version());

        BigDecimal expected = a
            ? new BigDecimal("11.00")
            : new BigDecimal("12.00");
        assertEquals(0, actual.price().compareTo(expected));
    } finally {
        pool.shutdownNow();
    }
}
~~~

The fixture must commit before threads use separate connections. The pool must have capacity for both tasks. The latch lets them start close together without guaranteeing exact lock ordering; the key property remains that both **cannot win** on the same version.

### 13.2. Update racing against soft delete

One thread UPDATEs price with version=0, the other soft DELETEs with version=0. Only one mutation may succeed. If UPDATE wins, the row is active with version=1; if DELETE wins, the row is hidden and version=1. Tests must verify final state, not just boolean returns.

### 13.3. Multi-row invariants and deadlocks

Optimistic versioning per product does not prevent write skew on multi-row invariants. Guard rows, constraints, or PostgreSQL `SERIALIZABLE` may be needed. Upon confirmed SQLSTATE `40001` or `40P01`, retry **the entire transaction** with a budget/backoff; do not retry a single UPDATE on a stale snapshot.

## 14. Classifying Errors According to Contract

| Signal | Common Meaning | What the Test Must Prove |
|---|---|---|
| 23505 unique_violation | Duplicate ID/SKU | Original record not overwritten |
| 23514 check_violation | Price/name violates CHECK | Invalid value not persisted |
| 23502 not_null_violation | Missing required field | No partial row |
| UPDATE count=0 | No row matched condition | False or conflict per contract |
| 40001 serialization_failure | Transaction aborted | Retry full transaction when safe |
| 40P01 deadlock_detected | DB aborted one transaction | Bounded retry |
| 08xxx connection error | Connection failed | Outcome may be unknown at COMMIT |
| Query timeout/cancel | No timely response | Do not assume all effects did not happen |
| HTTP 504 after write | No upstream response | Do not assume upstream rolled back |

Spring can translate `SQLException` into `DataAccessException`; test against the repository/service's public abstraction. Do not catch all errors and return `Optional.empty()`, because DB unavailability does not mean a record does not exist.

### 14.1. Timeout during COMMIT: unknown outcome

~~~text
Client sends CREATE with requestKey R
Database INSERTs then COMMITs successfully
ACK is lost
Client receives socket timeout
~~~

Never assume for certain the transaction did not write. If retried with a new ID, a business duplicate can be created. When an API needs safe replay, store `requestKey` durably with the mutation in one DB transaction with UNIQUE, check payload, reconcile against the authoritative source, and retry with bounds.

### 14.2. Testing idempotency when promised by the contract

~~~sql
CREATE TABLE create_product_requests (
    tenant_id bigint NOT NULL,
    request_key uuid NOT NULL,
    request_hash text NOT NULL,
    product_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, request_key)
);
~~~

Additional tests needed:

- Two requests with the same key/payload commit only one effect.
- Two concurrent requests with the same key remain protected by UNIQUE.
- Same key with a different payload is rejected.
- Lost ACK after COMMIT followed by replay with the same key returns the prior result.
- When a lagging replica lacks the key, do not assume the first attempt rolled back.

The sample repository has no idempotency key so it **does not promise** that repeating a POST with a new ID is safe. That is an extended requirement needing its own contract.

## 15. HTTP Contract Differs from Repository Contract

| HTTP Operation | Typical Success | Other Cases |
|---|---|---|
| POST /products | 201, Location, product ID | 400 validation, 409 duplicate, idempotency |
| GET /products/{id} | 200, DTO | 404/403 per tenant policy |
| PUT/PATCH price | 200/204 | 404, 409, or 412 when version/If-Match mismatches |
| DELETE /products/{id} | 204 or defined outcome | Already deleted, missing, wrong tenant/version |

The repository returns Optional, boolean, or throws exceptions; the application/controller decides HTTP status, JSON, authorization, and ETag. If using ETag/If-Match, tests read ETag version 1 then attempt an update when the DB is at version 2; the stale request must be rejected without overwriting.

### 15.1. Testing real authorization at the API

SQL with `WHERE tenant_id` can still be abused if clients choose `tenantId`. API tests must use two principals from security context:

- Tenant A creates a product; Tenant B cannot GET/PUT/DELETE A's record.
- Tenant A's database row remains unchanged after unauthorized requests.
- Error bodies do not disclose unauthorized info.
- Logs do not leak parameters holding another tenant's sensitive data.

### 15.2. HTTP idempotency does not require identical status codes

DELETE can be idempotent in resource effect while returning different statuses on the first and subsequent calls. If an API advertises returning 204 for both, test that exact policy. For POST with an idempotency key, replay can return the previous outcome or an in-progress state per contract; repeating the request does not inherently mean a new business action.

## 16. Testing Lists: Sorting, Pagination, and Performance

Read is not only `findById()`. List APIs typically involve tenant filtering, pagination, sorting, and JOIN queries. The contract must guarantee **no out-of-scope data returned, no dropped/duplicated rows under defined conditions**, and no unbounded fetches.

### 16.1. A sample list query

~~~sql
SELECT id, sku, name, price, version
FROM products
WHERE tenant_id = :tenant_id
  AND deleted_at IS NULL
  AND (:after_sku IS NULL OR sku > :after_sku)
ORDER BY sku ASC
LIMIT :page_size;
~~~

The sample schema has `UNIQUE(tenant_id,sku)`, so `sku` is a unique sort key per tenant. For schemas with non-unique sort keys, add a stable tie-breaker like `id` so keyset pagination does not drop/duplicate rows.

Cases to test:

- Tenant A does not receive Tenant B's products.
- Soft-deleted products do not appear in active lists.
- Ascending/descending sorting matches contract.
- `pageSize` = 1, max limit, start/end of list.
- Accurate cursor at the boundary between two pages.
- NULL or special sort keys handled per policy.
- Clients cannot inject arbitrary ORDER BY or SQL fragments.
- When data changes between pages, does the contract require a stable snapshot or accept a changing list?

### 16.2. Pagination under concurrent writes

OFFSET can drop/duplicate records when rows on earlier pages are inserted/deleted between reads. Keyset reduces some issues yet **does not create a stable snapshot across multiple HTTP requests**. If business rules require exporting the exact set of records at a point in time, a snapshot/cursor/job with a stronger strategy is needed.

A good pagination test seeds data with known SKU order, inserts a record during page transitions, and verifies the published behavior. Do not claim “never misses rows” if the API implements eventual listing without a shared snapshot.

### 16.3. Measuring queries and detecting N+1

An endpoint reading 100 products and then querying categories per product can emit 101 SQL statements. Unit tests mocking repositories cannot catch this. Observe query counts via datasource proxies/metrics/tracing in integration tests and assert against appropriate thresholds.

For critical queries, run `EXPLAIN (ANALYZE, BUFFERS)` on a test environment with representative data:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, sku, price
FROM products
WHERE tenant_id = 101 AND deleted_at IS NULL
ORDER BY sku
LIMIT 50;
~~~

Do not pin every line of an execution plan as brittle assertions: the planner can vary with data, statistics, and PostgreSQL versions. Use measurable thresholds and targets while verifying proper indexes. `EXPLAIN ANALYZE` executes the query, so use caution if running it on DML in non-isolated environments.

## 17. Testing Migrations and Schema Compatibility

Applications rarely keep the same schema forever. An older version may still be running while a newer version has added columns, altered constraints, or moved data to another representation.

### 17.1. Expand → migrate → contract

~~~mermaid
flowchart LR
    A["Old schema"] --> B["Expand: add compatible columns/indexes"]
    B --> C["Compatible writer"]
    C --> D["Backfill data"]
    D --> E["Reconcile and switch readers"]
    E --> F["Observe"]
    F --> G["Contract: drop old fields"]
~~~

Tests:

- Old code still runs after the expand step.
- New code handles both un-backfilled and backfilled records within the contract bounds.
- Active writers do not cause the two representations to drift.
- Backfill is retryable/idempotent; does not miss new records created past the cursor.
- SQL CHECK, UNIQUE, and FK are validated once data is compatible.
- New readers read accurately from primary; do not use a lagging replica as proof of cutover.
- Rolling back a feature flag to the old reader is only valid if the old representation is still kept updated.
- Do not DROP old columns before all writers/readers have switched and rollback safety is verified.

### 17.2. Testing migrations with legacy data

Do not test only records created by new code. Include fixtures with:

- Rows in the old schema missing new fields.
- NULLs/anomalous values from historical data entry.
- Timestamps in different timezones/precisions.
- Numerics at boundary scales and limits.
- Soft-deleted records and orphans under legacy rules if any.
- Concurrent writes during backfill.

The goal is verifying conversion rules can **explain every existing value**; do not assign arbitrary defaults just to stop migration errors.

## 18. Fault Injection: Testing Real Failures Instead of Mocking Everything

Some failures appear only at rare moments, especially around COMMIT, connection pools, replication, and failover. A test environment authorized to induce faults is needed—never arbitrarily break connections or stop production databases.

### 18.1. Failure and evidence matrix

| Scenario | Controlled Testing Method | Expectation |
|---|---|---|
| Pool acquisition timeout | Bound test connection pool, keep connections busy | Error classified properly, not turned into not found |
| Query timeout/cancel | SQL waiting on lock with a deadline | Transaction ends/rolls back properly |
| Duplicate write | Two concurrent requests with same ID/SKU | UNIQUE protects single record |
| Disconnect before statement | Cut channel at specific test phase | No phantom outcomes, resources released |
| Lost ACK after COMMIT | Proxy blocks response after confirming real commit | Client sees unknown, replay safe if idempotent |
| Failure between two DB steps | Throw exception after INSERT before COMMIT | Both operations in same transaction roll back |
| Primary/replica lag | Pause replay in staging per runbook | GET from replica may be stale; read-your-writes not compromised |
| Failover | Switch leader in test cluster | App reroutes properly and does not assume RPO=0 without guarantees |
| Stale Redis/cache | Keep old price after primary update | Business decision paths do not use cache as source of truth |
| Restart during backfill | Kill after batch commit before checkpoint | Idempotent resume and accurate reconciliation |

### 18.2. Distinguishing timeout tests from truly unknown COMMIT tests

Randomly cutting a socket and getting an SQLException **does not prove** you hit the exact window where “DB committed yet ACK was lost”. To test this contract, you need fault injection capable of intercepting the response **after** the DB acknowledged the commit, followed by verification via a new authoritative connection. Then retry with the same request key to ensure effects do not duplicate.

Without instrumentation controlling exact timing, the test report can only claim “tested connection interruption”, not “simulated lost ACK after commit”.

### 18.3. Checking for resource leaks

After inducing many consecutive exceptions, measure:

- Do active/pending pool connections return to normal?
- Are transactions holding locks too long or idle in transaction?
- Are PreparedStatements/ResultSets closed by proper management?
- Do timeouts trigger retry storms hammering primary?
- Do executors used in tests shut down so the suite does not hang?

Do not take “the suite kept running” as evidence that resources do not leak; use metrics or pool limits small enough to expose leaks.

## 19. Case Study Exercises

### Case A — Create succeeds yet GET finds nothing

POST /products returns 201 after COMMIT on primary. An immediate GET reads a replica and returns 404.

**Question:** Is this an uncommitted INSERT bug? How should tests change?

**Hint:** The replica may lag; a read-your-writes contract needs to read primary or wait for the replica watermark. Tests must record read source and snapshot rather than treating replica 404 as proof of rollback.

### Case B — Duplicate SKU and two tenants

The same SKU appears in Tenant A and Tenant B, yet cannot repeat twice within Tenant A.

**Question:** Which DDL and tests prove this?

**Hint:** `UNIQUE(tenant_id, sku)`; creating the same SKU in two tenants must succeed, creating two in one tenant must be rejected with the first record unchanged.

### Case C — Two updates with the same version

T1 and T2 both read product version 0. Both want to set different prices.

**Question:** If both updates succeed, is the contract violated? What protects it?

**Hint:** Yes. UPDATE needs `WHERE version=0` and increments version; one update affects 1 row, the other affects 0 rows or hits a transaction conflict. Test with two connections and assert final state.

### Case D — Soft deleted yet SKU remains occupied

Product SKU=A is soft deleted; creating a new product with the same tenant/SKU hits a UNIQUE violation.

**Question:** Is this a bug or the contract?

**Hint:** Under the sample schema, this is the contract because UNIQUE has no `deleted_at` filter. To allow SKU reuse, schema, logic, and tests must change together.

### Case E — Rollback masked by test transaction

A test has `@Transactional`, calls the service to create a product, verifies `findActive` inside the same transaction, and the framework rolls back afterward.

**Question:** Does this prove data was committed and visible from another connection?

**Hint:** No. Need tests where the transaction actually ends and a new connection/snapshot reads it; on use-case rollback, inspect all involved tables.

### Case F — Swallowed error source

A DAO catches all `DataAccessException`s and returns `Optional.empty()`.

**Question:** What can happen during a database timeout?

**Hint:** The API reports 404 even though the record exists. Must distinguish not found (query succeeded with 0 rows) from infrastructure errors (query failed/no deterministic result).

### Case G — Business duplicate after timeout

COMMIT occurred yet ACK was lost. The client generates a new UUID and resends Create.

**Question:** Why does a plain CRUD contract fail to prevent this? What extra tests are needed?

**Hint:** The new UUID does not violate the old UNIQUE constraint. Need a stable idempotency key persisted alongside the DB effect, testing lost ACK and replay with the same key/payload.

### Case H — Hard delete and copies

The app DELETEs a row, test SELECT returns nothing, and concludes all data is permanently gone.

**Question:** Is the conclusion accurate?

**Hint:** No. WAL, backups, replicas, exports, caches, and retention are separate scopes. DB tests only prove the row is gone from the observed table/snapshot; surrounding systems must be tested per the data deletion contract.

### Case I — Query plan differs between test and production

An H2 test query returns the exact 50 records, yet production PostgreSQL is slow due to a large JOIN and missing index.

**Question:** What is missing from testing?

**Hint:** Integration/performance tests on PostgreSQL with representative data, measuring query counts, EXPLAIN, and latency; do not assert fixed execution-plan strings.

## 20. Checklist for Implementing Contract-Based CRUD Tests

### Contract and data

- [ ] Each method defines clear preconditions, effects, returns, failures, and transaction boundaries.
- [ ] Success and failure tests exist for Create, Read, Update, and Delete.
- [ ] Mapping tests cover UUID, numeric/BigDecimal, timestamps, nullables, Unicode, and defaults.
- [ ] PRIMARY KEY, UNIQUE, CHECK, NOT NULL, and FK are verified on a real DB.
- [ ] Do not infer durable COMMIT merely because a method throws no exception.
- [ ] Soft delete vs. hard delete and key-reuse policies are clearly decided.

### Consistency and safety

- [ ] Queries are tenant-scoped and the API uses trusted identity.
- [ ] Verified that another tenant's data is neither leaked nor modified.
- [ ] Update/Delete verify version and prevent lost updates.
- [ ] Controlled concurrency tests exist with two competing connections.
- [ ] Multi-table transactions roll back/commit atomically.
- [ ] Infrastructure errors are not disguised as not found.
- [ ] Timeouts at COMMIT are treated as potentially unknown outcomes; idempotency tested if in contract.
- [ ] Read-after-write has clear source routing and freshness contracts.
- [ ] Do not assume DB rollback reverses email, broker, or payment side effects.

### Test infrastructure and operations

- [ ] Test schema is built from migrations matching production.
- [ ] PostgreSQL integration tests have isolated fixtures and safe cleanup.
- [ ] Tests run independently, without reliance on execution order or shared accounts/DBs.
- [ ] Commit tests are not masked by an outer test transaction.
- [ ] Tests cover pagination, stable sorting, limits, and N+1.
- [ ] Rollback/compatibility testing plans exist for schema evolution.
- [ ] Fault injection runs only in authorized environments; exact failure points are known.
- [ ] Resource leaks, pool saturation, retry budgets, and query latency are observed.
- [ ] No secrets/PII logged and no sensitive test fixtures committed to Git.

## 21. Conclusion

Contract-based CRUD testing does more than prove four methods run. It proves a record is **created with proper identity and constraints, read within the right scope and state, updated without losing concurrent changes, and deleted under the chosen semantics**, while protecting transactions and reporting errors accurately under adverse conditions.

For Java persistence, a reliable approach combines domain unit tests, application service tests, integration tests on the same database family as production, and targeted concurrency/fault-injection tests. **Method names, mock call counts, or green migration statuses cannot substitute for evidence that data in the database obeys the business contract.**
