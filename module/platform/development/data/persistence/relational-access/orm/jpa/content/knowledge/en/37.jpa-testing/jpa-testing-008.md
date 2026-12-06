# Testing Commit, Rollback, and Entity State After Failures

A JPA test can **pass even when no data has been committed**. The reason is that JPA maintains a *persistence context* containing managed entities, while the database uses transactions to decide which changes are durably saved and which must be undone.

A misleading example:

```java
EntityManager em = emf.createEntityManager();
em.getTransaction().begin();

Invoice invoice = new Invoice(
    101L, 7L, "INV-101", new BigDecimal("150.00")
);

em.persist(invoice);
em.flush();

assertNotNull(em.find(Invoice.class, 101L));

// Not committed yet.
em.getTransaction().rollback();
em.close();
```

The assertion in the same `EntityManager` can succeed because the `Invoice` is sitting in the first-level cache. Calling `flush()` may have sent an `INSERT` to the database, but the final `rollback()` still discards the change. A test that genuinely verifies commit must **complete the transaction and then read with a new persistence context**; a rollback test must prove that the data is not in the committed state, rather than merely inspecting the Java object.

The lesson **“Testing Commit, Rollback, and Entity State After Failures”**, in the **JPA Testing** chapter of **Data Persistence Relational Access ORM JPA**, explains how to organize integration tests to verify:

- The `persist`, `flush`, `commit`, and `rollback` milestones and database visibility.
- The `new`, `managed`, `removed`, and `detached` states of an entity before and after a transaction.
- What happens to the Java object, ID, version, and persistence context when a transaction fails.
- How to classify `PersistenceException`, constraint violations, `OptimisticLockException`, Bean Validation failures, and rollback-only transactions.
- How to test properly with JUnit 5, Jakarta Persistence, and PostgreSQL/Testcontainers.
- How to apply these practices in Spring Data JPA with `@Transactional`, `@DataJpaTest`, `TestTransaction`, and transaction propagation.
- How to build tests that prevent false positives, prevent data leaks, and remain reproducible in CI.

Examples use Jakarta Persistence 3.x (`jakarta.persistence`) and Java 17+. PostgreSQL-specific details such as SQLState `23505`/`23514` and constraint behaviors are noted separately. For older JPA using `javax.persistence`, adjust the namespace and library versions accordingly. When SQL statements are emitted may vary by JPA provider, ID generation strategy, flush mode, and constraint deferral; **do not assume a SQL statement is always emitted at one fixed Java call**.

---

## 1. Three State Layers to Distinguish

When saying “the entity has been saved,” you must separate three questions:

1. **Java object state:** What values do the fields of `invoice` currently hold?
2. **Persistence context state:** Is `invoice` managed by an `EntityManager`, and is dirty checking tracking it?
3. **Committed database state:** Can another transaction, with the appropriate visibility, see that row and those values?

The three layers do not necessarily match.

```text
Java object                      Persistence context                  Database
    │                                   │                                 │
invoice.amount = 150              managed Invoice #101                 no row yet
    │                                   │                                 │
em.persist(invoice)         register new entity                      INSERT not certain
    │                                   │                                 │
em.flush()                  synchronize pending state                uncommitted INSERT
    │                                   │                                 │
rollback()                  context no longer reliable               INSERT undone
    │                                   │                                 │
invoice.amount still 150    do not assume managed state              no row 101
```

**Database rollback does not rewind field assignments on Java objects.** An object still holding an `id` and `amount` after rollback is not proof that the row was saved.

## 2. How Do `persist()`, `flush()`, and `commit()` Differ?

| Operation | Purpose | What It Does Not Guarantee |
| --- | --- | --- |
| `em.persist(entity)` | Place a new entity into the persistence context | Does not guarantee the transaction has committed |
| `em.flush()` | Synchronize pending changes with the database inside the transaction | Does not commit, and does not guarantee the transaction will commit successfully |
| `em.getTransaction().commit()` | Complete a resource-local transaction, typically flushing pending work | Can throw an error; does not always succeed |
| `em.getTransaction().rollback()` | Undo the database changes of the transaction | Does not restore Java fields to their old values |
| `em.find(Entity.class,id)` | Look up an entity in context/DB according to contract | If the entity is already managed, does not necessarily query the database again |
| `em.clear()` | Detach all managed entities | Does not roll back flushed SQL; can discard unflushed pending changes |
| `em.close()` | Release the EntityManager | Not an API for committing or rolling back a transaction |

The timing of `INSERT` may be pushed earlier if the provider needs a generated identity (`IDENTITY`), or deferred until flush/commit. Therefore, tests **should assert outcomes at the transaction boundary** rather than assuming identical SQL ordering across all providers.

## 3. Transaction Timeline: Success and Failure

Success path:

```text
begin
  │
persist(invoice)
  │
flush()           → SQL INSERT/UPDATE may be sent
  │
commit()          → DB confirms the transaction
  │
close EntityManager
  │
open new EntityManager
  │
find(invoiceId)   → committed row exists
```

Failure path:

```text
begin
  │
persist(invoice)
  │
flush()           → SQL may already have been sent
  │
business failure or DB constraint failure
  │
rollback()        → DB does not commit the transaction
  │
close EntityManager
  │
open new EntityManager
  │
find(invoiceId)   → no row created by the failed transaction
```

For failures at `commit()`, the transaction may already have been marked rollback-only beforehand, or the database may detect a deferred constraint at completion. **Catching exceptions only at `flush()` is not enough to conclude that commit will succeed.**

## 4. Four Important Entity States

A JPA entity can be viewed in terms of lifecycle states:

- **New/transient:** A newly created object that does not yet have a persistent identity managed by a context.
- **Managed/persistent:** Currently managed by a persistence context; changes can be detected and synchronized.
- **Removed:** An entity marked for deletion in the context; a SQL DELETE may be sent on flush.
- **Detached:** Previously had a persistent identity, but is no longer managed by a persistence context.

Common diagram:

```text
new --persist()--> managed --remove()--> removed
                       │                   │
                       │ detach()/clear()  │ rollback/close semantics
                       │ or close          │ depend on transaction
                       ▼                   │
                    detached <─────────────┘

detached --merge()--> new managed COPY or existing managed instance
```

This diagram illustrates the lifecycle intuition; the exact state after rollback and completion is governed by JPA/provider semantics. **Do not reuse a failed persistence context as if every entity returned to a clean state.**

### `merge()` Does Not Turn the Original Detached Object Into a Managed Object

```java
Invoice managedCopy = em.merge(detachedInvoice);

assertNotSame(detachedInvoice, managedCopy);
```

`merge()` copies state into a managed instance (which may be an entity already present in the context) and returns the managed reference. The passed-in `detachedInvoice` object **does not itself become managed**. After a merge failure or rollback, do not keep writing to the old object assuming the ORM will flush it.

---

## 5. Invoice Model for Integration Tests

Use a simple invoice table to observe commit, rollback, and version behavior.

```java
package com.example.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "invoice_no", nullable = false, length = 50)
    private String invoiceNo;

    @Column(name = "total_amount",
            nullable = false, precision = 12, scale = 2)
    private BigDecimal totalAmount;

    @Enumerated(EnumType.STRING)
    @Column(name = "state", nullable = false, length = 20)
    private InvoiceState state;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Invoice() {}

    public Invoice(
            Long id, Long tenantId, String invoiceNo,
            BigDecimal totalAmount) {
        this.id = id;
        this.tenantId = tenantId;
        this.invoiceNo = invoiceNo;
        this.totalAmount = totalAmount;
        this.state = InvoiceState.DRAFT;
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getInvoiceNo() { return invoiceNo; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public InvoiceState getState() { return state; }
    public Long getVersion() { return version; }

    public void changeAmount(BigDecimal newAmount) {
        this.totalAmount = newAmount;
    }

    public void approve() {
        this.state = InvoiceState.APPROVED;
    }
}
```

Enum:

```java
package com.example.jpa;

public enum InvoiceState {
    DRAFT,
    APPROVED
}
```

`@DecimalMin` is omitted here so that the DB `CHECK` test can observe the database error; a real domain model should still validate business rules in the Java layer and keep CHECK as the final guardrail.

### Why Use Application-Assigned IDs?

The examples use `id = 101L` instead of generated IDs to make assertions straightforward. With `GenerationType.IDENTITY`, the INSERT may happen early during `persist()`, and an allocated ID may **not be reclaimed after rollback**. Do not write tests that assume ID sequences have no gaps after transaction failures.

## 6. Test Schema Migration

PostgreSQL example:

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    invoice_no VARCHAR(50) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL,
    state VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL,

    CONSTRAINT uq_invoice_tenant_number
        UNIQUE (tenant_id, invoice_no),

    CONSTRAINT ck_invoice_nonnegative_amount
        CHECK (total_amount >= 0),

    CONSTRAINT ck_invoice_state
        CHECK (state IN ('DRAFT', 'APPROVED'))
);
```

Goals:

- Verify successful `INSERT`/`UPDATE`.
- Trigger a deliberate unique-key failure.
- Trigger a deliberate CHECK failure.
- Verify optimistic version handling.
- Observe that rollback does not make previously committed rows disappear.
- Protect data even when writers use JDBC or native SQL.

The schema should be created via Flyway/Liquibase or a versioned migration fixture, **not by manually copying a weaker DDL version than production**.

## 7. Why Use a Real Database Instead of Only Mocks?

Mockito mocks of `EntityManager` can check that methods were called, but they cannot prove:

- `flush()` sends real SQL.
- DB UNIQUE/CHECK/FK constraints reject changes.
- `commit()` actually persists data.
- `rollback()` undoes SQL.
- Two-transaction isolation/visibility.
- Optimistic version conflicts.
- EntityManager state after a provider failure.
- How the transaction manager handles rollback-only state.

Verifying these requires **a real JPA provider + real database + real transaction**.

An in-memory database may be sufficient for simple mapping tests, but testing PostgreSQL SQLStates, locking, deferred constraints, and concurrency should run on PostgreSQL or the same database engine used in production.

---

## 8. Persistence Unit Configuration for JUnit

File `src/test/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="invoice-test"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.jpa.Invoice</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                name="hibernate.hbm2ddl.auto"
                value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
```

Here `hibernate.hbm2ddl.auto=validate` is Hibernate-specific: the provider checks certain mapping/schema characteristics without creating tables itself. Migrations must run **before** bootstrapping the factory. This validation **does not replace** tests for UNIQUE/CHECK/FK/indexes.

The example uses `RESOURCE_LOCAL` so it can call `em.getTransaction().begin()/commit()/rollback()`. In Spring/JTA, the transaction manager owns transaction completion; do not copy resource-local APIs into managed services.

## 9. JUnit 5 + Testcontainers + Flyway: Sample Fixture

An integration test class:

```java
package com.example.jpa;

import jakarta.persistence.*;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.*;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.util.Map;
import java.util.function.Consumer;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class InvoicePersistenceIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static EntityManagerFactory emf;

    @BeforeAll
    static void init() {
        Flyway.configure()
            .dataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
            .locations("classpath:db/migration")
            .load()
            .migrate();

        Map<String, Object> properties = Map.of(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl(),
            "jakarta.persistence.jdbc.user",
            postgres.getUsername(),
            "jakarta.persistence.jdbc.password",
            postgres.getPassword(),
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver",
            "hibernate.hbm2ddl.auto",
            "validate"
        );

        emf = Persistence.createEntityManagerFactory(
            "invoice-test",
            properties
        );
    }

    @AfterAll
    static void shutdown() {
        if (emf != null) {
            emf.close();
        }
    }

    @BeforeEach
    void clean() {
        withTransaction(em -> {
            em.createQuery("DELETE FROM Invoice i")
                .executeUpdate();
        });
    }

    static Invoice invoice(long id, String number) {
        return new Invoice(
            id,
            7L,
            number,
            new BigDecimal("150.00")
        );
    }

    static void withTransaction(Consumer<EntityManager> work) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            work.accept(em);
            tx.commit();
        } catch (RuntimeException failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }

    static Invoice readCommitted(Long id) {
        EntityManager fresh = emf.createEntityManager();
        try {
            return fresh.find(Invoice.class, id);
        } finally {
            fresh.close();
        }
    }
}
```

The DDL file can be placed at `src/test/resources/db/migration/V1__create_invoices.sql`. If the project already has production migrations, using **the same production migration source** in tests detects drift better than creating a separate DDL file.

Each test uses its own EntityManager/transaction. The static container is shared across the test class, and `@BeforeEach` cleans fixtures before each method; **do not run tests in the same class in parallel if they share cleanup**. Never run such cleanup against a shared or production database.

### Note on `readCommitted()`

This helper returns a freshly loaded entity and then closes the EntityManager. Loaded basic fields can be read for assertions, but uninitialized lazy associations should not be accessed outside the context. If a test needs to inspect lazy state, perform assertions inside an open EntityManager or use a DTO projection.

---

## 10. Commit Test: Must Re-Read After Completion

```java
@Test
void commitPersistsInvoice() {
    withTransaction(em -> {
        Invoice invoice = invoice(101L, "INV-101");
        em.persist(invoice);
        em.flush();
    });

    Invoice committed = readCommitted(101L);

    assertNotNull(committed);
    assertEquals("INV-101", committed.getInvoiceNo());
    assertEquals(InvoiceState.DRAFT, committed.getState());
    assertEquals(
        0,
        committed.getTotalAmount()
            .compareTo(new BigDecimal("150.00"))
    );
}
```

`withTransaction` executes `commit()` before returning. `readCommitted` opens a new context, avoiding returning the same managed object from the write context.

This test proves that after transaction completion, the row can be found in the committed state visible to a new test transaction.

### Why Compare `BigDecimal` Using `compareTo`?

`BigDecimal.equals` compares scale as well—for example, `150.0` and `150.00` are not equal. For business values, `compareTo(...) == 0` is usually more appropriate when scale may be normalized by the DB mapping. If the domain requires preserving scale as a distinct invariant, test the scale explicitly.

## 11. Rollback Test: SQL Flushed, Row Not Saved

Use a test-only exception:

```java
static final class AbortTestTransaction extends RuntimeException {
}
```

Test:

```java
@Test
void rollbackDiscardsInsertedRow() {
    assertThrows(
        AbortTestTransaction.class,
        () -> withTransaction(em -> {
            Invoice invoice = invoice(202L, "INV-202");
            em.persist(invoice);
            em.flush();

            // Simulate a business failure after INSERT has
            // been synchronized within the transaction.
            throw new AbortTestTransaction();
        })
    );

    assertNull(readCommitted(202L));
}
```

**Significance:** the test does not merely observe the helper calling `rollback`; it opens a new context and confirms the row was not committed. This distinguishes a true rollback from a `try/catch` that only adjusts Java state.

Apply the same principle to DELETE/UPDATE tests: after rollback, readback must show the previously committed values.

## 12. Rollback UPDATE Test Preserves Old Value

Seed a committed row, then modify it in a transaction that rolls back:

```java
@Test
void rollbackRestoresDatabaseAmount() {
    withTransaction(em -> em.persist(
        invoice(301L, "INV-301")
    ));

    assertThrows(
        AbortTestTransaction.class,
        () -> withTransaction(em -> {
            Invoice managed = em.find(
                Invoice.class, 301L
            );

            managed.changeAmount(
                new BigDecimal("999.00")
            );

            em.flush();
            throw new AbortTestTransaction();
        })
    );

    Invoice afterRollback = readCommitted(301L);

    assertNotNull(afterRollback);
    assertEquals(
        0,
        afterRollback.getTotalAmount()
            .compareTo(new BigDecimal("150.00"))
    );
}
```

What is verified is that **the database still stores 150.00**, even though the Java object inside the failed transaction had 999.00.

If the test simply ran `assertEquals(999.00, managed.getTotalAmount())` after rollback, it would check the object modified before the error, not rollback semantics.

## 13. Rollback DELETE Test Keeps the Row

```java
@Test
void rollbackOfRemoveKeepsPreviouslyCommittedInvoice() {
    withTransaction(em -> em.persist(
        invoice(401L, "INV-401")
    ));

    assertThrows(
        AbortTestTransaction.class,
        () -> withTransaction(em -> {
            Invoice managed = em.find(
                Invoice.class, 401L
            );

            em.remove(managed);
            em.flush();
            throw new AbortTestTransaction();
        })
    );

    assertNotNull(readCommitted(401L));
}
```

Even though `remove` and `flush` issued a DELETE request within the transaction, rollback preserves the previously committed row.

### Pay Attention to Cascades

If an entity has `CascadeType.REMOVE` or database `ON DELETE CASCADE`, DELETE can affect related data as well. Rollback tests should also seed child rows if the business invariant requires the entire aggregate to be restored. Do not assert only the root entity while ignoring linked rows.

---

## 14. What Happens to a Java Entity After Rollback?

Example:

```java
Invoice invoice = invoice(501L, "INV-501");

EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();
    em.persist(invoice);
    em.flush();
    em.getTransaction().rollback();
} finally {
    em.close();
}

System.out.println(invoice.getId());        // 501
System.out.println(invoice.getInvoiceNo()); // INV-501
```

The object still holds its field values; that does not create a row in the DB.

After rollback:

- Assigned Java values **are not automatically undone**.
- Generated or assigned IDs may remain on the object.
- The provider may have incremented or set the version in memory.
- Previously managed entity instances should not be treated as synchronized with committed DB state.
- Old proxies and collections may become unusable once the context closes.
- The managed/detached/removed state after rollback depends on the JPA contract and provider; do not assume the old EntityManager is still safe to continue using.
- On a persistence failure, roll back (if still active), close the context, and create a new context.

Safe practice: **do not continue business operations on the old object graph after a failed transaction**, unless you have explicitly designed how state is reloaded or reconstructed.

## 15. Java Object State Is Not the Same as Database State

A broken test:

```java
em.getTransaction().begin();

invoice.changeAmount(new BigDecimal("200.00"));
em.getTransaction().rollback();

assertEquals(
    new BigDecimal("200.00"),
    invoice.getTotalAmount()
);
```

This assertion is true about the Java object, but says nothing about the DB. To test rollback, open a new EntityManager and read the committed row.

A good test should have a name that expresses its intent:

- `rollbackDoesNotInsertNewRow()`.
- `rollbackLeavesCommittedPriceUnchanged()`.
- `rollbackOfDeleteKeepsParentAndChildren()`.
- `commitMakesChangesVisibleToNewContext()`.

A name like `saveWorks()` is too vague for readers to tell which boundary was verified.

## 16. `contains(entity)` Only Reflects the Current Context

`em.contains(invoice)` reports whether an entity instance is currently managed by that EntityManager. It **does not verify committed rows**.

```java
em.getTransaction().begin();

Invoice invoice = invoice(601L, "INV-601");
em.persist(invoice);

assertTrue(em.contains(invoice));

em.getTransaction().rollback();
```

At the moment `contains` returns true, the database may not even have received an INSERT yet. After rollback, do not assume `contains` on the old EM behaves identically across providers; portable tests focus on **the absence of the committed row in a new context**.

When testing lifecycle specifically, clearly identify the transaction milestone and expected provider behavior; never use `contains` as a substitute for a DB query.

## 17. Entity State After `close()`

After:

```java
em.close();
```

entities that were managed by that EM are no longer attached to an active context. Loaded basic fields remain as Java values, while unloaded lazy associations can throw `LazyInitializationException` (Hibernate-specific) when dereferenced.

Do not fix this by keeping an EM open across multiple requests or multiple tests. For read-only APIs, convert to a DTO/projection inside the appropriate transaction.

---

## 18. A `flush()` Test Does Not Prove `commit()`

Anti-pattern:

```java
@Test
void insertWorks() {
    em.getTransaction().begin();
    em.persist(invoice);
    assertDoesNotThrow(em::flush);

    em.getTransaction().rollback();
}
```

This test only proves that operations up to flush did not throw an exception. It **does not prove that the transaction can commit**.

Errors that can appear after flush:

- Deferrable database constraints.
- Transaction completion validation/locking.
- Optimistic conflicts at a point when the provider chooses to flush.
- Network/database failures at commit time.
- A transaction already marked rollback-only.
- Triggers or DB rules firing at completion.

When the goal is to verify commit, actually invoke commit and read back in a new context.

## 19. Constraint Deferral: Why Exceptions Can Appear Late

Some databases, such as PostgreSQL, support deferrable foreign key or unique constraints when configured. A deferred constraint might not reject a statement at `flush()`, yet reject the transaction at `commit()`.

Diagram example:

```text
begin
  │
INSERT child with missing parent
  │
flush()  → statement accepted by deferred constraint
  │
commit() → DB checks deferred FK and rejects
  │
rollback/transaction failure
```

**Do not assume every CHECK/UNIQUE/FK is deferred.** Syntax and deferrable constraint types vary by database. In PostgreSQL, CHECK does not have deferrable semantics like FK/UNIQUE; tests must use a schema with the right kind of deferred constraint.

If you want to test failure at commit time, set up the constraint and transaction appropriately. If you want to test failure immediately when SQL is sent, use an immediate constraint and call flush.

## 20. Testing UNIQUE Constraints With a Specific Cause

With the migration `UNIQUE(tenant_id, invoice_no)`:

```java
@Test
void duplicateInvoiceNumberFailsAndDoesNotCommit() {
    withTransaction(em -> em.persist(
        invoice(701L, "DUP-001")
    ));

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> withTransaction(em -> {
            em.persist(invoice(702L, "DUP-001"));
            em.flush();
        })
    );

    assertTrue(
        hasSqlState(failure, "23505"),
        "Expected PostgreSQL UNIQUE violation"
    );

    assertNotNull(readCommitted(701L));
    assertNull(readCommitted(702L));
}
```

Helper walking the cause chain:

```java
static boolean hasSqlState(
        Throwable failure,
        String expected) {

    Throwable current = failure;

    while (current != null) {
        if (current instanceof java.sql.SQLException sql
                && expected.equals(sql.getSQLState())) {
            return true;
        }
        current = current.getCause();
    }

    return false;
}
```

`23505` is PostgreSQL's `unique_violation`. On other databases, the exception type or SQLState may differ. **Do not assert just any `RuntimeException` and treat it as proof that UNIQUE works**; a runtime failure could be due to a DB connection issue, missing table, or wrong mapping.

### Why Assert Database State After Failure?

To prove that the initial row `701L` still exists and the rejected row `702L` was not committed. This verifies atomicity, not just exception classification.

## 21. Testing CHECK Constraints and Rollback

```java
@Test
void negativeAmountCannotBeCommitted() {
    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> withTransaction(em -> {
            Invoice invalid = new Invoice(
                801L,
                7L,
                "NEGATIVE",
                new BigDecimal("-1.00")
            );

            em.persist(invalid);
            em.flush();
        })
    );

    assertTrue(
        hasSqlState(failure, "23514"),
        "Expected PostgreSQL CHECK violation"
    );

    assertNull(readCommitted(801L));
}
```

`23514` is PostgreSQL's `check_violation`. Because the sample entity has no Bean Validation `@DecimalMin`, the test reaches the DB CHECK. If a project enables automatic Bean Validation, validation may block the change **before SQL**; in that case, a dedicated test for the database CHECK can use controlled JDBC/native SQL instead of disabling validation application-wide.

### Do Not Try to Keep Committing After a Constraint Error

When `flush()` fails with a DB constraint failure, the transaction may be marked rollback-only or the database may put the transaction into a failed state. The helper must roll back and close the EntityManager; do not keep persisting a second entity inside a failed transaction.

---

## 22. Distinguishing the Two Types of `ConstraintViolationException`

They share the same class name but belong to different layers:

| Kind | Typical Package | Source |
| --- | --- | --- |
| Bean Validation violation | `jakarta.validation.ConstraintViolationException` | `@NotNull`, `@Size`, `@DecimalMin` in Validator/JPA lifecycle |
| Hibernate SQL constraint violation | `org.hibernate.exception.ConstraintViolationException` | DB UNIQUE/FK/CHECK/NOT NULL failure |
| JPA wrapper | `jakarta.persistence.PersistenceException`, `RollbackException` | Provider or transaction boundary |
| Spring translation | `DataIntegrityViolationException` and other appropriate types | Spring DAO exception translation |

Do not catch `jakarta.validation.ConstraintViolationException` expecting to handle database UNIQUE violations.

An integration test must inspect the **root cause** when its goal is a database constraint, not just the exception class visible at the service boundary.

## 23. When Bean Validation Intercepts Before SQL

Entity:

```java
@NotNull
@DecimalMin("0.00")
private BigDecimal totalAmount;
```

If a Jakarta Validation provider is integrated into the JPA lifecycle with an appropriate validation mode, `flush()` may throw a Bean Validation exception before sending SQL. In that case:

- Entity state may already have been mutated in memory.
- The transaction may no longer be safe to continue.
- The database CHECK was not exercised in this test path.
- Validator behavior tests and DB integrity tests should be separated.

A direct JDBC DB integrity test using a disposable schema can verify CHECK independently of JPA callbacks.

**Do not label a test "DB CHECK works" if it only exercises Java Bean Validation.**

## 24. When Does the Provider Mark a Transaction Rollback-Only?

A severe persistence failure can mark a transaction rollback-only—for example, optimistic locking or entity-not-found inside a transaction according to the JPA contract. Many other `PersistenceException` cases have corresponding rollback rules.

However, **do not lump all exceptions into one absolute rule**: under JPA, cases such as `NoResultException` and `NonUniqueResultException` do not necessarily mark the transaction rollback-only; query/lock timeouts may have statement-level rather than transaction-level semantics.

Therefore:

- Read the contract of the specific exception.
- Once a severe DB/ORM persistence failure occurs, do not continue the old unit of work.
- With RESOURCE_LOCAL, you can check `EntityTransaction.getRollbackOnly()` while the transaction is still active.
- Do not treat `EntityTransaction.isActive() == true` as proof that commit will succeed.
- When a test intentionally induces failure, **roll back and close the context** as the clearest approach.

## 25. `isActive()` Differs From `getRollbackOnly()`

```java
EntityTransaction tx = em.getTransaction();

if (tx.isActive()) {
    boolean doomed = tx.getRollbackOnly();
    // true means the transaction is marked to roll back only.
}
```

A transaction can still be active in lifecycle terms while already in a rollback-only state. Attempting `commit()` may produce a `RollbackException` or another exception depending on the provider/transaction manager.

Do not call `getRollbackOnly()` indiscriminately when a transaction is not active; the API has specific usage preconditions.

In Spring/JTA, do not rely on `em.getTransaction()`; use the appropriate transaction manager/test APIs.

## 26. Testing Rollback-Only With a Specific Cause

An illustrative skeleton using optimistic locking:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    // Create a controlled version conflict situation.
    // When the provider throws OptimisticLockException,
    // the transaction must be treated as failed.

    // Do not continue saving other data in this transaction.
} finally {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    em.close();
}
```

`getRollbackOnly()` is not invoked in this hypothetical snippet because producing a conflict requires two independent transactions. A complete optimistic-lock test is shown in the next section.

**The goal of the test is not just to observe rollback-only**, but also to verify that no invalid changes were committed.

---

## 27. `OptimisticLockException` and Entity Version

With `@Version`:

```java
@Version
private Long version;
```

The provider uses the version to detect overwriting stale state. Example:

```text
T1: reads Invoice #1, version=0
T2: reads Invoice #1, version=0

T1: changes amount=200, commits → version=1
T2: changes amount=300, flushes/commits → version mismatch
                                        → OptimisticLockException/rollback
```

The exact exception may be wrapped in `RollbackException` or a Spring wrapper depending on the boundary. What matters is that T2 must not silently overwrite T1.

### Optimistic Locking Does Not Prevent Every Race

`@Version` protects optimistic concurrency when the ORM performs version-aware updates according to the mapping. Bulk JPQL UPDATE or native SQL typically **does not automatically increment or check version like standard dirty checking**, unless explicitly designed to do so. Concurrent update tests must execute the actual production write path.

## 28. Testing Optimistic Locking With Two EntityManagers

First commit an Invoice:

```java
withTransaction(em -> em.persist(
    invoice(901L, "INV-901")
));
```

Then use two contexts:

```java
@Test
void staleUpdateCannotOverwriteCommittedValue() {
    withTransaction(em -> em.persist(
        invoice(901L, "INV-901")
    ));

    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    try {
        emA.getTransaction().begin();
        emB.getTransaction().begin();

        Invoice a = emA.find(Invoice.class, 901L);
        Invoice b = emB.find(Invoice.class, 901L);

        a.changeAmount(new BigDecimal("200.00"));
        emA.getTransaction().commit();

        b.changeAmount(new BigDecimal("300.00"));

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            () -> {
                emB.flush();
                emB.getTransaction().commit();
            }
        );

        assertTrue(
            hasCause(failure, OptimisticLockException.class),
            "Expected optimistic version conflict"
        );

    } finally {
        if (emA.getTransaction().isActive()) {
            emA.getTransaction().rollback();
        }
        if (emB.getTransaction().isActive()) {
            emB.getTransaction().rollback();
        }
        emA.close();
        emB.close();
    }

    Invoice committed = readCommitted(901L);

    assertEquals(
        0,
        committed.getTotalAmount()
            .compareTo(new BigDecimal("200.00"))
    );
}
```

Helper:

```java
static boolean hasCause(
        Throwable failure,
        Class<? extends Throwable> expectedType) {

    Throwable current = failure;

    while (current != null) {
        if (expectedType.isInstance(current)) {
            return true;
        }
        current = current.getCause();
    }

    return false;
}
```

**Important:** this test keeps two transactions active concurrently. On PostgreSQL under `READ COMMITTED` with two-row versions and no prior read locks, committing A and then updating B typically triggers an optimistic conflict. On other databases or isolation levels, consider possible snapshot isolation errors, lock timeouts, or provider wrapping; do not treat the exact exception class or timing as strictly portable.

Also never share one EntityManager across two threads to simulate concurrency. Use separate EMs and coordinate real transactions.

## 29. Optimistic Locking Tests Should Not Rely on `Thread.sleep()`

If you need two real threads, use `CountDownLatch` or synchronization barriers to control ordering:

```text
Thread A: load version 0 ──────────┐
                                   │ barrier: both have loaded
Thread B: load version 0 ──────────┘
                                   │
Thread A: commit amount 200
                                   │ barrier: A has committed
Thread B: flush/commit amount 300
                                   │
Expected: B conflicts, database keeps 200
```

Do not use `Thread.sleep(500)` and hope the scheduler orders things properly. Sleep-based concurrency tests become flaky in CI.

When the goal is testing optimistic versions, two EntityManagers in the same test thread as in the previous example can suffice to create a stale snapshot. For locking behavior that requires true concurrency, use two threads and a real DB.

---

## 30. Do Not Continue Using an EntityManager After a Persistence Failure

Anti-pattern:

```java
em.getTransaction().begin();

try {
    em.persist(duplicateInvoice);
    em.flush();
} catch (PersistenceException ex) {
    // Ignore, try fixing and continuing.
}

em.persist(otherInvoice);
em.getTransaction().commit();
```

Risks:

- The transaction may be rollback-only.
- The database transaction has already failed.
- The persistence context contains unsynchronized or unrecoverable inserts/updates.
- The provider retains managed state that does not match committed data.
- A second exception masks the root cause.
- Business code might emit events even though no commit occurred.

Proper handling:

1. Catch the exception at the appropriate transaction boundary.
2. Roll back if the transaction is still active.
3. Close the EntityManager and discard the failed unit of work.
4. Safely log the cause and request/aggregate IDs.
5. If the business flow permits retrying, **open a new transaction and context**.
6. Reload the current committed state; do not reuse the old graph.
7. Ensure idempotency before retrying operations with side effects.

**`em.clear()` is not a repair button for a failed transaction.** It detaches entities rather than rolling back the DB, and it does not guarantee context or resource state is properly recovered after an error.

## 31. IDs and Versions After Rollback Are Not Committed State

A provider may assign an ID or version to an entity before transaction completion:

```java
em.persist(invoice);
em.flush();

Long assignedId = invoice.getId();
Long observedVersion = invoice.getVersion();

em.getTransaction().rollback();
```

After rollback, the object may still hold `assignedId` and `observedVersion`. Do not use them to infer that:

- The row exists.
- The version was committed.
- The sequence has no gaps.
- The entity is still managed.
- You can simply call merge again without handling conflicts.

Especially with sequence or identity generation, the database may allocate an ID while the transaction ultimately rolls back. **Gaps in ID sequences are normal in many RDBMSs**, not evidence of a transaction bug.

## 32. A Detached Entity From a Failed Transaction Can Cause Subsequent Errors

Suppose:

```java
Invoice failed = invoice(1101L, "INV-1101");

try {
    withTransaction(em -> {
        em.persist(failed);
        em.flush();
        throw new AbortTestTransaction();
    });
} catch (AbortTestTransaction ignored) {
    // Transaction was rolled back.
}
```

The `failed` object still retains its values and ID. If subsequent code runs:

```java
withTransaction(em -> em.merge(failed));
```

it might recreate the row, update a different row, or throw an error depending on entity identity, version, and provider semantics. This is not “resuming the commit of the old transaction”; it is **a new operation** that must be permitted by business logic.

If the business flow wants to retry creating an Invoice, construct an immutable command/data transfer object, inspect current DB state, and build a new entity/transaction with an idempotency key, instead of casually merging the old object.

---

## 33. `remove()` After Rollback Differs From a Successful Remove

An entity removed inside a transaction:

```java
Invoice managed = em.find(Invoice.class, id);

em.remove(managed);
em.flush();
em.getTransaction().rollback();
```

In the DB, the row that existed before the transaction still remains. However, the Java reference `managed` has transitioned through the removed state. Do not assume that after rollback it automatically reverts to a clean managed object with all relationships restored.

Re-read using a new context. If you need to continue updating the Invoice, load a fresh instance and then apply business rules.

## 34. Cascade and Orphan Removal When a Transaction Rolls Back

Example:

```java
@OneToMany(
    mappedBy = "invoice",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<InvoiceLine> lines;
```

If a line is removed from the collection and flushed, the ORM may issue a DELETE. Rollback undoes the database changes in the transaction, but the Java collection may still be missing that line. Reusing the old object graph **does not guarantee it reflects the DB**.

Tests for aggregates should:

- Seed Invoice + Lines in a committed transaction.
- Perform the modification/removal and flush.
- Roll back.
- Open a new context.
- Query both Invoice and Lines.
- Assert all rows and amounts are intact.
- Do not rely solely on `invoice.getLines().size()` on the mutated Java object.

The L1 object graph and the committed aggregate state must be verified separately.

## 35. L1 Cache Can Make Commit Tests Pass Falsely

```java
em.getTransaction().begin();
Invoice i = em.find(Invoice.class, 101L);

i.changeAmount(new BigDecimal("999.00"));

Invoice again = em.find(Invoice.class, 101L);

assertSame(i, again);
assertEquals(
    0,
    again.getTotalAmount()
        .compareTo(new BigDecimal("999.00"))
);
```

Even without calling flush or commit, the assertion can pass because it returns the same managed instance. To verify the DB, complete the transaction and perform a fresh context or JDBC readback.

With an L2 cache, a new context might still fetch the entity via the shared cache; if the goal is to prove the committed DB state directly, you can call `emf.getCache().evict(...)` in an isolated test or perform a JDBC lookup with appropriate transaction visibility. Do not clear the global cache indiscriminately in parallel tests.

## 36. Can Another Transaction See an Uncommitted Flush?

Under common isolation levels such as READ COMMITTED, transaction B **does not see uncommitted changes** from transaction A.

```text
T1                          T2
--------------------------------------------
begin
persist Invoice #1
flush INSERT
                            SELECT id=1
                            → does not see row #1
commit
                            SELECT id=1 again
                            → may see it depending on isolation
```

However, re-read behavior depends on the database and isolation level:

- READ COMMITTED: each statement typically sees the latest committed state.
- REPEATABLE READ/SNAPSHOT: transaction B may retain an older snapshot.
- READ UNCOMMITTED: support semantics vary by DB.
- SERIALIZABLE: serialization failures may occur.
- EntityManager B's L1 cache may mask results if already managed.
- Read replicas experience replication lag.

Therefore, isolation tests must specify the engine and isolation level and use **two independent EntityManagers/connections**; do not write a single absolute assertion claiming to cover all RDBMSs.

## 37. Testing Visibility Before and After Commit

A skeleton with two EMs:

```java
EntityManager writer = emf.createEntityManager();
EntityManager reader = emf.createEntityManager();

try {
    writer.getTransaction().begin();

    writer.persist(
        invoice(1201L, "INV-1201")
    );
    writer.flush();

    // Under PostgreSQL READ COMMITTED with reader querying
    // the DB directly in its own transaction/autocommit,
    // the uncommitted row must not be visible.
    assertNull(reader.find(Invoice.class, 1201L));

    writer.getTransaction().commit();

    // With a fresh EntityManager to eliminate L1/cache effects:
    reader.close();
    reader = emf.createEntityManager();

    assertNotNull(reader.find(Invoice.class, 1201L));

} finally {
    if (writer.getTransaction().isActive()) {
        writer.getTransaction().rollback();
    }
    writer.close();
    if (reader.isOpen()) {
        reader.close();
    }
}
```

This test is designed for **PostgreSQL READ COMMITTED** with independent connection/transaction contexts and no cache masking DB reads. Do not treat the outcome as a universal contract across all isolation levels.

**Specifically:** if the reader already queried an ID before commit and cache/provider-specific behavior is involved, creating a fresh reader context after commit makes the results clearer.

---

## 38. Spring `@Transactional` Changes Transaction Ownership

In Spring Data JPA:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long create(Invoice invoice) {
        repository.save(invoice);
        return invoice.getId();
    }
}
```

The transaction is usually opened and committed around the service method by the Spring proxy/transaction manager. When invoked through the proxy, **commit occurs after the method body returns**. Therefore, an exception at commit time may not be caught inside the method by a `try/catch` around `save()`.

Service tests must invoke the actual Spring-managed bean/proxy and wrap the entire call in assertions; do not merely test internal private methods.

### Self-Invocation Trap

With proxy-based transaction management, calling `this.someTransactionalMethod()` within the same class normally bypasses the proxy, so `@Transactional` on the target method may not start a new transaction as expected. Transaction boundary tests must mirror the production call path.

## 39. `@DataJpaTest` Rolls Back by Default

A Spring Boot slice test:

```java
@DataJpaTest
class InvoiceRepositoryTest {

    @Autowired InvoiceRepository repository;

    @Test
    void storesInvoiceInTestTransaction() {
        repository.save(
            new Invoice(
                1L, 7L, "T-001",
                new BigDecimal("150.00")
            )
        );

        assertTrue(
            repository.findById(1L).isPresent()
        );
    }
}
```

This test can pass because Spring Test manages a test transaction that is **rolled back after the method**. Consequently:

- It does not prove the row committed.
- It may not trigger DB constraints if there is no flush.
- If the test uses embedded DB replacement, it does not prove PostgreSQL behavior.
- The `findById` query may use the same persistence context.
- If the service starts `REQUIRES_NEW` and commits, outer rollback will not clean up that commit.

`@DataJpaTest` is very useful for repository/mapping tests, but **commit/rollback integration tests must explicitly manage transaction boundaries**.

## 40. Testing Real Commits With `TestTransaction`

Spring Test provides `TestTransaction` when a test-managed transaction is active:

```java
@Test
@Transactional
void commitIsVisibleAfterTestTransactionEnds() {
    repository.save(
        new Invoice(
            1401L, 7L, "INV-1401",
            new BigDecimal("150.00")
        )
    );

    entityManager.flush();

    TestTransaction.flagForCommit();
    TestTransaction.end();

    // The test-managed transaction has ended with a commit.
    // Do not assume the old EntityManager is still the same context
    // used to prove the data was committed.
    assertTrue(repository.findById(1401L).isPresent());
}
```

This pattern depends on Spring Test setup and imports; when you need to **reliably read committed state from a fresh transaction/context**, you can call `TestTransaction.start()` to open a new test-managed transaction and then run the query, or use `TransactionTemplate`/an appropriate new service boundary. If you start a new test transaction, remember to clean up or roll back at the end of the test.

Do not call `TestTransaction.flagForCommit()` outside an active test-managed transaction.

## 41. `TransactionTemplate` for Independent Commit Tests

Another approach:

```java
@Autowired
TransactionTemplate transactionTemplate;

@Test
void serviceCommitCanBeReadLater() {
    transactionTemplate.executeWithoutResult(status -> {
        repository.save(
            new Invoice(
                1501L, 7L, "INV-1501",
                new BigDecimal("150.00")
            )
        );
    });

    Invoice committed = transactionTemplate.execute(
        status -> repository.findById(1501L)
            .orElseThrow()
    );

    assertEquals("INV-1501", committed.getInvoiceNo());
}
```

For this test to genuinely commit independently, **do not put an outer test `@Transactional` around the method**, because `TransactionTemplate` with `REQUIRED` propagation can join an existing transaction. Choose the transaction manager and propagation explicitly.

Note that an entity returned from a transaction callback may be detached afterward; assert only loaded basic fields or convert to a DTO while still inside the transaction.

## 42. `REQUIRES_NEW` Is Not Rolled Back by an Outer Test Transaction

Suppose a service has:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAudit(...) {
    auditRepository.save(...);
}
```

If the test method already has an outer transaction:

```java
@Test
@Transactional
void testSomething() {
    service.writeAudit(...);
    // Outer test rolls back after the method.
}
```

The audit row may have committed in the new transaction and **will not disappear when the outer test rolls back**. This is a very common source of cross-test contamination.

Tests should:

- Explicitly own transaction boundaries.
- Clean up committed side effects.
- Not rely on outer rollback when code uses new transactions.
- Verify idempotency or transactional outbox semantics where appropriate.
- Confirm the service method is invoked via the Spring proxy.

## 43. `UnexpectedRollbackException` and Swallowed Exceptions

In Spring, if an inner transactional operation marks the transaction rollback-only but the outer method catches the exception and returns normally, the outer commit can throw `UnexpectedRollbackException`.

Conceptual illustration:

```text
Outer @Transactional begins
   └─ Inner repository/service operation fails
           └─ transaction marked rollback-only
   └─ Outer catches failure and continues
   └─ Outer method returns
   └─ Spring tries commit → UnexpectedRollbackException
```

Do not “fix” this by catching `UnexpectedRollbackException` and returning success. Address the root cause and design the transaction/recovery boundary properly.

Tests should assert all of the following:

- The underlying exception / rollback failure.
- No partial committed state.
- No success event/outbox record when the transaction failed.
- No reuse of the old context for reading.

---

## 44. Testing Service Rollback Caused by a Business Exception

Service example:

```java
@Transactional
public void approveAndFail(Long id) {
    Invoice invoice = repository.findById(id)
        .orElseThrow();

    invoice.approve();

    throw new BusinessRuleException(
        "Simulated failure after state change"
    );
}
```

By Spring default, unchecked `RuntimeException`s usually trigger rollback. However, **checked exceptions** do not follow the same rollback rule by default unless `rollbackFor` or another policy is configured. Custom annotations or transaction managers can change this behavior.

Integration tests should:

1. Seed an Invoice and commit.
2. Invoke the service through the proxy.
3. Assert the exception.
4. Open a new transaction/context.
5. Assert the Invoice is still `DRAFT`.
6. Clean up committed fixtures.

Do not merely assert that the Java entity inside the service was modified before the exception was thrown.

## 45. Checked Exceptions and Rollback Rules

An easily overlooked pitfall:

```java
@Transactional
public void updateThenThrowChecked() throws IOException {
    Invoice invoice = repository.findById(id)
        .orElseThrow();

    invoice.approve();

    throw new IOException("External step failed");
}
```

In Spring transaction management under default rollback rules, a checked `IOException` **does not automatically trigger rollback** like an unchecked `RuntimeException`, unless configured otherwise. The result may be that the transaction commits even though the method threw a checked exception.

If business rules require rollback:

```java
@Transactional(rollbackFor = IOException.class)
public void updateThenThrowChecked() throws IOException {
    // ...
}
```

This is **Spring-specific**, not part of the resource-local `EntityTransaction` contract. Tests must verify the committed outcome rather than guessing from the exception type.

## 46. `@Transactional(readOnly = true)` Is Not a Rollback Guarantee

Spring's `readOnly=true` is a transaction hint/setting that can affect the flush mode or JDBC read-only flag depending on the stack. It does not replace checking whether an operation commits or rolls back.

Do not write tests assuming “a readOnly method rolls back all modifications.” If code writes inside a read-only transaction, behavior depends on the provider, DB, and transaction manager; design the service clearly and test the actual business contract.

---

## 47. Error Recovery: Retrying in a New Transaction

If an operation fails due to an optimistic conflict:

```text
Attempt 1
  new EntityManager/transaction
  load Invoice version 0
  update
  OptimisticLockException
  rollback + close

Decide retry is allowed
          │
          ▼
Attempt 2
  new EntityManager/transaction
  reload current version
  recompute business rule
  try commit
```

Important points:

- Retry only when the error is classified as transient/conflict and business rules allow it.
- Each attempt gets a **new transaction and persistence context**.
- Reload values because state may have changed.
- Recompute amounts/invariants; do not blindly replay setters.
- Limit retry attempts and apply backoff.
- Protect idempotency if events, emails, or payment calls are involved.
- Do not dispatch external side effects before commit if rollback is possible.

**A unique-key failure caused by an already existing `invoiceNo` will not magically vanish on retry.** If the business rule treats it as a conflict, return an error or change the input rather than retrying indefinitely.

## 48. Should `refresh()` Be Called on an Old Entity After Rollback?

`em.refresh(entity)` is intended for a managed entity under the JPA contract. After rollback or failure, the entity may no longer be managed and the context is unreliable; `refresh` may throw `IllegalArgumentException`/a persistence exception, or load different state.

Safe practice:

```java
EntityManager fresh = emf.createEntityManager();

try {
    Invoice current = fresh.find(Invoice.class, id);
    // Use current for new operations if it exists.
} finally {
    fresh.close();
}
```

Do not use `refresh` as a way to “undo all Java setters” after a rollback. It does not replace rebuilding the unit of work.

## 49. `clear()` and `detach()` Do Not Replace Rollback

`em.clear()` detaches all managed entities. `em.detach(entity)` detaches one entity. They do not roll back SQL already flushed to the database in the transaction.

Conversely, calling `clear` before flushing can discard pending changes as entities become detached, producing a falsely passing test because no `UPDATE` was sent.

If a test wants to verify an update:

1. Seed committed data.
2. Mutate the managed entity.
3. Explicitly flush/commit.
4. Close the context.
5. Read back in a new context.

If a test wants to verify rollback, actually roll back rather than using `clear` as a “fake rollback.”

## 50. `FlushMode` and SQL Emission Timing

JPA defines `FlushModeType.AUTO` and `COMMIT`.

- `AUTO`: the provider must ensure the effects of pending changes are reflected in queries according to semantics before querying; it may flush before certain SELECTs.
- `COMMIT`: the effect of pending changes on queries prior to commit has different semantics and is not guaranteed in the same way.
- Providers may add their own modes (`MANUAL`, `ALWAYS`, etc.).

If a test wants to pin the timing for checking a DB constraint, calling `em.flush()` inside the transaction clearly expresses that intent, yet you **must still assert commit** if the requirement covers transaction completion.

Do not write tests that rely on a JPQL SELECT accidentally triggering an auto-flush without explaining it.

---

## 51. Uncommitted Transaction Changes and JPQL Queries

Within the same persistence context:

```java
em.getTransaction().begin();
Invoice invoice = invoice(1601L, "INV-1601");

em.persist(invoice);

Long count = em.createQuery(
    "SELECT COUNT(i) FROM Invoice i WHERE i.id = :id",
    Long.class
).setParameter("id", 1601L)
 .getSingleResult();
```

With AUTO flush and matching provider/query semantics, the query may cause the INSERT to be flushed before counting. However, a count within the same transaction still does not prove commit; SQL can observe uncommitted writes from its own transaction.

Therefore, testing “`count == 1` before commit” is no substitute for testing “a new context sees the row after commit.”

## 52. An API Returning Success Before Commit Can Misreport the Outcome

In Spring:

```java
@Transactional
public Long createInvoice(Command command) {
    Invoice invoice = ...;
    repository.save(invoice);
    return invoice.getId();
}
```

The method body returns the ID, and only afterward does the transaction interceptor commit. If commit fails, the caller will normally receive an exception from the proxy rather than a success return. However, if the code already sent an email or published an external event inside the method body, that side effect occurred **before the DB commit**.

Integration tests may need to assert:

- A failed transaction creates no committed Invoice.
- No outbox row is committed.
- No irreversible success event is emitted before commit.
- Transactional outbox or an after-commit hook is used properly when required by business logic.

Do not rely on rollback as a way to undo outbound HTTP requests or emails.

## 53. Transactional Outbox When Testing Commit/Rollback

A pattern:

```text
Transaction:
  INSERT invoice
  INSERT outbox_event
          │
          ├─ COMMIT   → both invoice and event rows exist
          └─ ROLLBACK → neither row exists
```

An ideal test makes two assertions:

- Commit: both Invoice and event are committed.
- Rollback: neither is committed.

A publisher processes the outbox after commit in a separate pipeline. If messages are published directly inside the transaction before commit, a DB rollback will not make the message disappear.

This illustrates why JPA commit/rollback tests should not inspect only the root entity when a use case involves related writes.

---

## 54. Cleaning Up Test Resources When an Assertion Fails

A test can fail mid-execution:

```java
em.getTransaction().begin();
em.persist(invoice);
assertEquals(...); // AssertionError if not satisfied
```

`AssertionError` extends `Error`, not `RuntimeException`. The `withTransaction(Consumer)` helper in earlier examples only caught `RuntimeException`; when an assertion fails inside the callback, the `finally` block still closes the EntityManager without explicitly calling rollback. For a **test harness** to handle assertion failures as well, the helper can be extended to catch `RuntimeException | Error` and roll back.

```java
static void inTestTransaction(
        EntityManagerFactory emf,
        Consumer<EntityManager> work) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        work.accept(em);
        tx.commit();
    } catch (RuntimeException | Error failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

This is a helper intended for test environments; production code may have different exception/transaction policies. **Do not swallow the original assertion failure** if rollback also errors.

With a resource-local EntityManager and an active transaction, closing the EM should not be used in place of an explicit rollback in the test harness.

## 55. Checking Rollback When `commit()` Throws an Exception

A helper should include `tx.commit()` inside the same `try` block, because errors may surface only at completion:

```java
try {
    tx.begin();
    work.accept(em);
    tx.commit();
} catch (RuntimeException | Error failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
} finally {
    em.close();
}
```

After a failed commit attempt, the transaction manager/provider may already have completed rollback or may still need cleanup; check `isActive()` before calling rollback. Tests must not assume every failed commit leaves the transaction active.

If rollback also fails, preserve the original exception and record the rollback failure as suppressed, rather than letting the cleanup error mask the primary cause.

## 56. When Commit Outcome Is Uncertain Due to Lost Connection

A harder production scenario:

```text
Client sends COMMIT
Database commits successfully
Connection drops before client receives ACK
Application observes an exception/timeout
```

Here, **an exception at commit does not always mean there is definitely no row** if the connection broke at the acknowledgement boundary. That is an *unknown transaction outcome*, different from a clear UNIQUE/CHECK rejection.

Proper recovery requires:

- Opening a new connection/context.
- Querying by a stable business key or idempotency key.
- Not blindly inserting again if duplicates are possible.
- Handling retries idempotently.
- Recording the indeterminate state for operators/clients when necessary.
- Not using the old Java object as proof of the outcome.

In normal integration tests with a healthy DB and deterministic constraint failures, rollback semantics are clear. However, fault-injection or network-partition tests may need to simulate unknown outcomes separately; do not assume every commit exception guarantees a rollback without evidence.

---

## 57. Testing With Real Isolation and Snapshots

If transaction B starts before A commits, B may not see A's changes after A commits when using snapshot isolation.

A portable test should not do:

```java
// Transaction B already holds an older snapshot.
assertNotNull(emB.find(Invoice.class, newlyCommittedId));
```

and then conclude that A's commit failed if `emB` still does not see the row.

Instead, use a new EntityManager/transaction with the expected isolation visibility policy, and account for replication lag if a read replica is involved.

**Reading committed state** needs clear definition: which DB, which isolation, which snapshot, and which cache.

## 58. JPA Provider Exception Translation in Spring

A DB unique violation may surface as:

- Hibernate `org.hibernate.exception.ConstraintViolationException`.
- JPA `PersistenceException` or `RollbackException`.
- Spring `DataIntegrityViolationException`.
- Driver `SQLException` with an SQLState.
- A multi-layer cause chain.

In Spring tests, assert at the appropriate layer:

- Repository/service API contract: the right Spring exception or domain exception.
- Database integrity: SQLState / constraint name / root cause.
- Transaction semantics: row committed/rolled back as expected.
- External API: HTTP 409/422 or business-defined error mapping.

Do not catch every `DataAccessException` and label it “invoice already exists,” because a DB connection failure is also a data access failure, not a unique conflict.

---

## 59. Anti-Pattern 1: Asserting Only the Entity ID After `save()`

```java
Invoice saved = repository.save(invoice);
assertNotNull(saved.getId());
```

An ID may be assigned before commit. This test does not prove the row committed.

**Fix:** verify transaction completion and read with a new context.

## 60. Anti-Pattern 2: Treating `flush()` as `commit()`

```java
em.flush();
assertNotNull(em.find(Invoice.class, id));
```

This can pass even if the transaction rolls back afterward.

**Fix:** explicit commit/rollback and a fresh readback.

## 61. Anti-Pattern 3: Rolling Back and Asserting Java Fields Reverted

Rollback does not undo Java object setters.

**Fix:** re-read committed DB state through a new context.

## 62. Anti-Pattern 4: Catching an Exception and Continuing to Commit

The persistence context/transaction may be rollback-only or inconsistent.

**Fix:** roll back, close, and use a new context/transaction if recovery is valid.

## 63. Anti-Pattern 5: Asserting Any `RuntimeException`

Unique/CHECK/optimistic tests can pass for completely unrelated reasons.

**Fix:** inspect causes, SQLState, provider exceptions, and DB state.

## 64. Anti-Pattern 6: Sharing a Testcontainers DB Without Cleaning Fixtures

Tests become order-dependent, IDs collide, and cross-test contamination occurs.

**Fix:** per-test rollback/cleanup/appropriate schema isolation, and avoid running tests that share cleanup in parallel.

## 65. Anti-Pattern 7: `@DataJpaTest` Rolls Back by Default Yet Commit Is Concluded

The Spring test transaction may roll back after the test method.

**Fix:** explicit transaction completion or a service integration test without an outer test transaction.

## 66. Anti-Pattern 8: Reading Back in the Same Persistence Context

L1 returns the managed object and hides the DB state.

**Fix:** close/clear appropriately and open a new context/transaction, while controlling L2 cache effects.

## 67. Anti-Pattern 9: Retrying a Failed Entity Graph Immediately With `merge()`

A detached/stale/rolled-back object is not guaranteed to represent current DB state.

**Fix:** use a command/idempotency key, reload state, and create a new transaction.

## 68. Anti-Pattern 10: Ignoring Optimistic Conflicts

Two writers can modify the same entity and commit in an unintended order without a version/locking policy.

**Fix:** test two-context stale-write behavior with `@Version`.

## 69. Anti-Pattern 11: Dispatching Events Before Commit

DB rollback does not undo already emitted messages.

**Fix:** transactional outbox or after-commit orchestration, plus integration tests for the failure path.

## 70. Anti-Pattern 12: Using H2 to Assert PostgreSQL Constraint Deferral

Different database engines have different behaviors.

**Fix:** production-like database integration tests.

## 71. Anti-Pattern 13: Testing Query AUTO Flush Instead of Explicit Flush

SQL emission timing depends on provider/query semantics.

**Fix:** explicit flush when the goal is checking a SQL constraint at that point.

## 72. Anti-Pattern 14: Assuming Outer Test Rollback Cleans Up `REQUIRES_NEW`

The new transaction commits independently.

**Fix:** scope-appropriate cleanup of committed side effects.

## 73. Anti-Pattern 15: Assuming `isActive() == true` Means Committable

The transaction may be rollback-only.

**Fix:** read exception contracts, check rollback-only when needed, and roll back the failed unit of work.

---

## 74. Exercise 1: Flush Then Rollback

```java
em.persist(invoice);
em.flush();
em.getTransaction().rollback();
```

**Question:** Does the presence of an ID on the Java object prove the row committed?

**Answer:** No. Open a new context and call `find`; a rolled-back transaction does not save the row.

## 75. Exercise 2: Testing a Real Commit

A test only calls `persist` and then `assertNotNull(entity.getId())`.

**Answer:** Insufficient. Commit and fresh-context readback are required.

## 76. Exercise 3: Update Rollback

An Invoice is committed with `amount=100`; inside a transaction it is changed to `200` and rolled back.

**Answer:** The DB still has `100`; the Java object may still have `200`. Assert the DB in a new context.

## 77. Exercise 4: Remove Rollback

`remove`/`flush` deletes an Invoice and then rolls back.

**Answer:** The previously committed row remains. Read with a new EntityManager.

## 78. Exercise 5: Unique Constraint

Two Invoices with the same `tenant` + `invoiceNo` are rejected by the DB.

**Answer:** Assert PostgreSQL SQLState `23505`/constraint name and verify the second row was not committed.

## 79. Exercise 6: CHECK Constraint

An Invoice has amount `-1`, and the DB has `CHECK(total_amount>=0)`.

**Answer:** Assert SQLState `23514` if the test reaches the DB; do not confuse it with a Bean Validation exception.

## 80. Exercise 7: Entity State After Rollback

`invoice.getTotalAmount()` still returns the new value.

**Answer:** Java objects are not automatically rolled back. Do not reuse the old graph as synchronized state.

## 81. Exercise 8: Detached Merge

`Invoice copied = em.merge(detached)`.

**Answer:** `copied` is the returned managed reference; the `detached` object does not become managed because of the merge call.

## 82. Exercise 9: First-Level Cache

Calling `em.find` twice with the same ID returns the same instance.

**Answer:** Valid identity map behavior, but it proves neither a second DB query nor the latest committed state.

## 83. Exercise 10: Deferred FK

`flush()` succeeds; `commit()` fails because the FK is deferred.

**Answer:** The test must encompass the commit boundary, not only flush.

## 84. Exercise 11: Rollback-Only

A transaction remains active after a persistence failure.

**Answer:** Active does not guarantee committable; it may be rollback-only. Roll back and close the failed unit of work.

## 85. Exercise 12: Optimistic Locking

Two EMs load `version=0`; A commits `amount=200`, and B attempts to commit `amount=300`.

**Answer:** B should conflict/roll back under a version-aware ORM update; the DB retains `200`. Test with two independent contexts.

## 86. Exercise 13: Cross-Test Contamination

Test A commits Invoice #1; test B assumes Invoice #1 already exists.

**Answer:** Fixture order dependency. Each test must seed/clean up independently or use schema isolation.

## 87. Exercise 14: Checked Exception in Spring

A `@Transactional` method modifies an Invoice and throws `IOException`.

**Answer:** Default Spring rollback rules do not roll back checked exceptions unless `rollbackFor` is configured. Test committed state rather than guessing from the exception.

## 88. Exercise 15: `@DataJpaTest`

`saveAndFlush` passes inside a rollback-managed test.

**Answer:** Proves the flush path, not commit.

## 89. Exercise 16: `REQUIRES_NEW`

An inner audit transaction commits while the outer test rolls back.

**Answer:** The audit row can remain; explicit cleanup is required.

## 90. Exercise 17: `clear()`

A developer calls `em.clear()` to “roll back.”

**Answer:** Wrong. `clear` detaches entities; it does not undo SQL already flushed to the database.

## 91. Exercise 18: External Event Outside the DB

A service sends an email before commit, and then the DB fails a unique constraint.

**Answer:** The email will not roll back automatically. Use an outbox/after-commit policy.

## 92. Exercise 19: Unknown Commit Outcome

The DB finishes committing, but the connection drops before the ACK arrives.

**Answer:** You cannot know the outcome from the exception alone. Re-query using an idempotency key and a new context before retrying.

## 93. Exercise 20: Wrong SQLState

A CHECK test asserts `23505`.

**Answer:** Wrong category. In PostgreSQL, `23505` is a unique violation, whereas `23514` is a CHECK violation.

## 94. Exercise 21: Fresh Readback and Replicas

Immediately after committing on the primary, reading from a read replica does not show the row yet.

**Answer:** Likely replication lag. Use an appropriate consistency route when testing committed state.

## 95. Exercise 22: Sharing EntityManager Across Threads

Two threads share one EntityManager to test a race condition.

**Answer:** Unsafe—EM is not thread-safe. Use a separate EM per thread.

## 96. Exercise 23: FlushMode COMMIT

A test relies on `SELECT COUNT` before commit to force a flush.

**Answer:** Not reliably portable. Use explicit `flush` when you want clear SQL timing.

## 97. Exercise 24: Constraint Error With Swallowed Exception

A service catches `DataIntegrityViolationException` and returns success.

**Answer:** The transaction may be rollback-only; propagate/translate errors properly and assert nothing was committed.

## 98. Exercise 25: Complete Test Suite

**Requirement:** Design a JPA integration test suite for creating/updating/deleting Invoices, rollback after errors, UNIQUE, CHECK, and optimistic locking.

**Solution Outline:**

1. PostgreSQL Testcontainers + Flyway migrations.
2. Dedicated JPA `RESOURCE_LOCAL` unit for tests.
3. Each test method has its own fixtures and controlled cleanup.
4. Test persist + commit + fresh readback.
5. Test flush + rollback + readback showing no row.
6. Test UPDATE rollback preserving committed amount.
7. Test DELETE rollback preserving committed Invoice.
8. Test UNIQUE/CHECK failures via cause/SQLState.
9. Test that a failed transaction does not continue committing other operations.
10. Test two competing EntityManagers with `@Version`.
11. Test service-level Spring transaction boundaries if production uses Spring.
12. Test that outbox/related writes roll back together if the business operation has side effects.
13. Ensure tests do not depend on execution order/parallel runs and never wipe a shared DB.

---

## 99. Checklist for Testing Commit/Rollback and Entity State

When finalizing a JPA test:

1. Is the test checking a Java object or committed database state?
2. Is there a real transaction and an appropriate EntityManager?
3. Does `EntityManagerFactory`/the persistence unit point to the right test DB/schema?
4. Are real migrations and constraints present?
5. Are `persist`, `flush`, and `commit` clearly distinguished?
6. Does a commit test actually complete the transaction?
7. Is there a readback using a new context after commit?
8. Did you avoid using an L1-cached entity as proof of DB state?
9. Does a rollback test re-read committed state after rollback?
10. Did you verify INSERT rollback creates no row?
11. Did you verify UPDATE rollback keeps the old value?
12. Did you verify DELETE rollback keeps the old row?
13. Did you check child/cascade state if required by business rules?
14. Are you aware that Java fields/ID/version do not auto-reset after rollback?
15. Did you avoid reusing a failed persistence context?
16. Is the EntityManager closed in `finally`?
17. Is rollback actively performed when a runtime failure occurs?
18. Does the test harness clean up when `AssertionError` occurs?
19. Is the original exception preserved if rollback also fails?
20. Did you verify `isActive` is distinct from rollback-only?
21. Did you distinguish Bean Validation from SQL constraint failures?
22. Did you assert the right SQLState/constraint when testing DB integrity?
23. Did you assert committed DB state after a constraint failure?
24. Did you include `commit()` inside the error-testing scope for deferred constraints?
25. Is optimistic versioning used if lost updates must be prevented?
26. Are two independent EntityManagers/transactions used when testing concurrency?
27. Did you avoid sharing an EntityManager across threads?
28. Is synchronization used instead of sleep if testing with threads?
29. Were isolation level and snapshot visibility checked?
30. Did you avoid letting read replica lag cause false negatives?
31. Is L2 cache controlled if the goal is DB readback?
32. Are you aware `merge` returns a managed copy rather than managing the original object?
33. Did you avoid using `clear()` instead of rollback?
34. Did you avoid relying on AUTO query-triggered flush?
35. If using Spring, are you aware the proxy owns the transaction boundary?
36. Are you testing real commits rather than only `@DataJpaTest` rollback?
37. Are you aware of Spring's checked-exception rollback rules?
38. Are `REQUIRES_NEW` side effects tested independently?
39. Is the root cause of `UnexpectedRollbackException` investigated?
40. Are valid retries run in a new transaction/context?
41. Is there an idempotency key if commit outcomes can be uncertain?
42. Are external side effects protected via outbox/after-commit?
43. Are full aggregate invariants tested on rollback?
44. Are fixtures deterministic and cleanup thorough?
45. Did you avoid destructive cleanup on shared/production DBs?
46. Is it ensured parallel tests do not corrupt each other's fixtures?
47. Is a production-like DB used for locking/SQLState/deferred constraints?
48. Is provider-specific timing distinguished from the JPA contract?
49. Do CI logs provide enough debugging detail without leaking credentials/PII?
50. Can the test suite be re-run from a clean schema with identical results?

This checklist is meant for designing reliable test scenarios, not to imply every test method must repeat every step. A good test verifies **one clear invariant**, while the fixture setup lets you observe the true transaction outcome.

## Conclusion

**Testing commit, rollback, and entity state after failures** is a lesson about the boundary between Java memory, the JPA persistence context, and database transactions.

Key takeaways:

- `persist()` makes an entity managed; it does not mean the row has committed.
- `flush()` synchronizes pending changes into the transaction; it does not replace `commit()`.
- `commit()` is what attempts to complete the transaction; failures can occur at flush or right at commit.
- `rollback()` undoes database changes, but **does not undo Java setters or guarantee the old object returns to a clean managed state**.
- To verify committed state, complete the transaction and use a fresh EntityManager/transaction with the appropriate isolation/cache policy.
- After a persistence failure, do not keep using the broken context; roll back and start a new unit of work if needed.
- UNIQUE/CHECK/FK/optimistic failures must be classified by their true cause, not by asserting just any `RuntimeException`.
- `@Version` and two-transaction integration tests help detect stale writes.
- In Spring, `@DataJpaTest` usually rolls back by default, whereas a `@Transactional` service commits at the transaction proxy boundary; tests must inspect where the transaction actually ends.
- Side effects outside the database do not roll back automatically; transactional outbox and idempotency are essential for many real use cases.
- A commit exception caused by a dropped connection can create an **unknown outcome**; never retry blindly without checking fresh state first.

A quality test should answer four questions: **“Have changes been sent to the database? Did the transaction actually commit or roll back? From which persistence context is the entity being viewed? And after a failure, what is the final committed state?”**. Separating those four questions prevents falsely passing integration tests and lets you rely on JPA behavior when real failures occur.
