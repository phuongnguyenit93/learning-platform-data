# Testing Validation at Actual Flush Time

In JPA, an entity can hold invalid data in memory **before** the application receives a validation error. For instance, a Java object might already be assigned `price = -100`, yet without an explicit Bean Validation call, nothing forces an ordinary setter to throw `ConstraintViolationException` immediately on that line.

The error may surface when the provider runs persistence lifecycle callbacks, when `EntityManager.flush()` synchronizes pending changes to the database, or when the transaction manager performs flush/commit. A JPQL query under the right flush mode can also cause the error to appear **at query execution time**, even though the query is merely a SELECT.

Example:

```java
CatalogItem item = em.find(CatalogItem.class, itemId);

item.setPrice(new BigDecimal("-100")); // Changes Java state only.

em.flush(); // Can trigger Bean Validation at pre-update
            // and throw jakarta.validation.ConstraintViolationException.
```

To verify validation properly in a Java/JPA application, writing only a unit test like:

```java
validator.validate(item);
```

is not enough. You also need an **integration test with a real persistence context, transaction, JPA provider, Bean Validation provider, and real database** to verify that the error fires within the persistence lifecycle when flushing occurs.

The lesson **"Testing Validation at Actual Flush Time"**, belonging to the **Data Validation** chapter of the **Data Persistence Relational Access ORM JPA** topic, guides how to design those tests: from fixture setup, verifying `ValidationMode` configuration, testing create/update/merge/cascade, query-triggered flushes, commit-only failures, distinguishing Bean Validation from database constraints, handling rollbacks, testing Spring Data JPA, and observing SQL.

**Central goal:** pinpoint *which validation runs, on which object, at which point in the transaction, and what evidence proves the database ultimately did not store invalid data*.

Examples use Java 17+, Jakarta Persistence (`jakarta.persistence`), Jakarta Bean Validation (`jakarta.validation`), and JUnit 5. Spring or Hibernate examples are explicitly marked extensions. DDL and connection settings must be adapted to your actual database/provider. Specific assumptions about SQL execution timing must be verified on your exact deployment stack rather than inferred from isolated method names.

---

## 1. Three Kinds of Checks Commonly Lumped Together

Suppose `CatalogItem` has:

```java
@NotBlank
private String name;

@NotNull
@DecimalMin("0.00")
private BigDecimal price;
```

There are at least three independent questions:

1. **Pure Bean Validation:** When calling `validator.validate(item)`, do the constraints report violations?
2. **JPA lifecycle integration:** When a managed entity is persisted or updated and the provider flushes, is validation triggered and does it report an error?
3. **Database integrity:** When bypassing Bean Validation (e.g., via JDBC/native SQL), does the database actually block values violating `NOT NULL`/`CHECK`?

Three distinct tests:

| Test | Has EntityManager? | Has transaction/database? | What it proves |
| --- | --- | --- | --- |
| `validator.validate(item)` | Not needed | Not needed | Constraint metadata and Validator work |
| `em.persist/modify; em.flush()` | Yes | Yes | JPA lifecycle integrates validation on sync |
| Direct JDBC INSERT/UPDATE | No JPA | Yes | Database constraints truly exist |
| `em.getTransaction().commit()` | Yes | Yes | Remaining flush and transaction completion |
| Spring `@Transactional` service | Yes via framework | Yes | Full boundary, including manager flush/commit |

**A passing unit test calling `Validator` does not prove `flush()` invokes `Validator`.** Likewise, an integration test passing at `flush()` does not prove every database constraint was checked if the database uses deferred constraints.

## 2. Four Moments to Distinguish

In an update workflow:

```text
T0: Java setter / domain method
        │
        │  Changes object state only.
        ▼
T1: Validator.validate(entity) — if called by the app
        │
        │  Validates the Java object immediately at the call.
        ▼
T2: EntityManager.flush()
        │
        ├─ Dirty checking / lifecycle event
        ├─ Bean Validation integration if enabled
        ├─ SQL INSERT/UPDATE/DELETE
        └─ Database constraints may fail
        ▼
T3: Transaction commit
        │
        ├─ Flushes remaining pending changes
        ├─ Deferred DB constraints / concurrency checks
        └─ Commit succeeds or rolls back/fails
```

These milestones **do not always occur as four separate steps**. Explicit `Validator` might not be called; INSERT can sometimes happen early for ID generation; a flush can be triggered by a query; and commit may be the first moment the provider synchronizes changes.

Testing implications:

- To test object constraints in isolation, call `Validator` directly.
- To test JPA integration, force the provider through its lifecycle via `flush()`.
- To test transaction completion, let `commit()` run inside `assertThrows`/error handling.
- To test DB constraints, you may need a write path that bypasses entity validation.
- To verify rollback, re-read the DB in a fresh context after the failed transaction.

## 3. From Setter to SQL Is Not an Instantaneous Synchronous Step

JPA manages entities via a persistence context and **dirty checking**. Example:

```java
em.getTransaction().begin();

CatalogItem item = em.find(CatalogItem.class, id);

item.setPrice(new BigDecimal("-10"));

System.out.println(item.getPrice()); // -10 in the Java object.

em.getTransaction().commit();
```

Calling `setPrice` typically only alters the managed entity's in-memory state. Without validation inside the setter/domain method, the exception can arrive later during flush/commit.

**Do not write a test asserting "assigning a negative price must immediately throw `ConstraintViolationException`" if your goal is to prove JPA lifecycle Bean Validation.** That assertion only holds if the setter or domain method validates eagerly itself.

A more appropriate test shape:

```java
item.setPrice(new BigDecimal("-10"));

assertThrows(
    jakarta.validation.ConstraintViolationException.class,
    em::flush
);
```

Even then, this test is meaningful only when the entity is **managed, dirty, inside an active transaction, with a Bean Validation provider present and integration enabled**.

---

## 4. Sample Entity for Testing

Let us use an entity with straightforward properties to verify:

```java
package com.example.validation;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_items")
public class CatalogItem {

    @Id
    private Long id;

    @Version
    private Long version;

    @NotBlank
    @Size(max = 120)
    @Column(nullable = false, length = 120)
    private String name;

    @NotNull
    @DecimalMin("0.00")
    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    protected CatalogItem() {
    }

    public CatalogItem(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

**Design note:** both setters in this sample entity *intentionally perform no validation* so the tests isolate Bean Validation at flush time. In production domain models, invariants should generally be validated early in constructors/domain methods; do not copy permissive setters into sensitive aggregates.

`@Id` uses an assigned ID rather than `@GeneratedValue` so tests can control the INSERT point without `IDENTITY` forcing an immediate INSERT to fetch a key. This is purely a fixture choice and does not imply every application should use assigned IDs.

`@Version` supports tests distinguishing validation failures from optimistic concurrency failures. It does not check `price >= 0`.

## 5. Schema Must Match the Tests

Reference DDL:

```sql
CREATE TABLE catalog_items (
    id BIGINT PRIMARY KEY,
    version BIGINT,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(14,2) NOT NULL,
    CONSTRAINT ck_catalog_item_price
        CHECK (price >= 0)
);
```

This schema adds a database CHECK constraint to test the final safety net. `version` and initial value generation must match the mapping/provider; production schemas should be managed through migrations.

For **pre-SQL Bean Validation tests**, having the CHECK constraint is fine, provided you identify the real exception: receiving `jakarta.validation.ConstraintViolationException` means Bean Validation fired; receiving only a database CHECK violation **does not prove JPA Bean Validation was enabled**.

A clean test strategy separates the two groups:

- **Validation integration tests**: expect Bean Validation violations from the entity lifecycle.
- **Database constraint tests**: execute SQL bypassing entity callbacks/Bean Validation and expect DB rejection.

Without separating them, a test can turn green "because DB CHECK blocked it" even when Bean Validation integration was turned off.

## 6. Runtime Components Required for Integration Tests

To test JPA lifecycle validation, you need a real stack:

```text
JUnit 5
   │
   ├─ Jakarta Persistence API
   ├─ JPA provider (e.g., Hibernate ORM)
   ├─ Jakarta Validation API
   ├─ Bean Validation implementation (e.g., Hibernate Validator)
   ├─ JDBC driver / DataSource
   └─ Database with matching schema
```

**Having `@NotBlank` in source code does not guarantee Bean Validation runtime integration.** If the implementation is missing, validation mode/config is misconfigured, or callbacks are disabled, JPA may skip running constraints as expected.

For example, Maven/Gradle dependencies need:

- JUnit Jupiter.
- Compatible Jakarta Persistence API.
- ORM provider.
- Jakarta Validation API.
- Validation provider.
- Database JDBC driver.
- Test database or Testcontainers.
- Logging/SQL capture integration if observation is needed.

Artifact versions and dependency declarations vary by project. This lesson focuses on JPA behavior and does not require one fixed version to understand timing.

## 7. Configuring the Persistence Unit to Enable Validation

Example `META-INF/persistence.xml` per Jakarta Persistence 3.1:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="validationDemoPU"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.validation.CatalogItem</class>

        <validation-mode>CALLBACK</validation-mode>

        <properties>
            <!-- JDBC/DataSource and provider settings
                 supplied per test environment. -->
        </properties>
    </persistence-unit>
</persistence>
```

Meaning:

- `RESOURCE_LOCAL`: test examples explicitly manage begin/commit/rollback via `EntityTransaction`.
- `validation-mode=CALLBACK`: mandates Bean Validation lifecycle callback integration; requires a suitable Bean Validation implementation.
- `CatalogItem`: entity managed by the provider.
- JDBC settings/schema must actually be configured; copying this XML alone will not provision a database.

`AUTO` is typically the JPA default in compliant environments, but **validation-timing tests should select a mode intentionally and confirm real provider integration**, avoiding tests that pass accidentally because of a DB CHECK.

## 8. `ValidationMode.AUTO`, `CALLBACK`, and `NONE`

| Mode | Effect | Testing implication |
| --- | --- | --- |
| `AUTO` | Enables integration if a Bean Validation provider is present | Can vary across runtime/classpath setups; verify explicitly |
| `CALLBACK` | Requires lifecycle validation callback integration | Useful for explicit testing; fails bootstrap if provider is missing |
| `NONE` | Disables automatic Bean Validation lifecycle via JPA | Useful control to verify DB constraints and explicit validation are distinct |

Example:

```xml
<validation-mode>NONE</validation-mode>
```

does not disable `validator.validate(item)` **if** the application invokes `Validator` explicitly. It only turns off automatic JPA lifecycle validation integration under that mode.

Nor does `NONE` **disable NOT NULL/CHECK/UNIQUE/FK in the database**.

Therefore a test failing at the DB under `NONE` is likely a database constraint failure, not flush-time Bean Validation.

## 9. Identify the Exact Exception Before Writing Assertions

Two common exceptions share the same short name:

```java
jakarta.validation.ConstraintViolationException
```

and:

```java
org.hibernate.exception.ConstraintViolationException
```

They are not the same.

| Exception | Typical origin | Key details |
| --- | --- | --- |
| `jakarta.validation.ConstraintViolationException` | Bean Validation | `getConstraintViolations()` provides property path, message, invalid value |
| `org.hibernate.exception.ConstraintViolationException` | Hibernate ORM wrapping DB constraint errors | SQLState, constraint name, JDBC cause per provider API |
| `jakarta.persistence.PersistenceException` | JPA provider | May wrap validation or DB exceptions |
| `jakarta.persistence.RollbackException` | Commit/transaction failure | Cause chain may hold validation/constraint/concurrency error |
| Spring `DataIntegrityViolationException` | Spring DAO exception translation | Typically reflects a DB integrity issue; inspect cause |
| Spring `TransactionSystemException` | Transaction manager | Can wrap deeper causes depending on stack |

In tests targeting Bean Validation, never write simply:

```java
assertThrows(RuntimeException.class, em::flush);
```

because an unrelated SQL failure or `NullPointerException` would also make the test pass.

Instead, verify the **exact exception type or cause chain** along with the targeted property path or constraint.

## 10. Helper to Detect Bean Validation in an Exception Chain

Calling explicit `flush()` on Hibernate/Jakarta often yields `jakarta.validation.ConstraintViolationException` directly. However, commit/transaction managers sometimes wrap exceptions. In more portable integration tests, use a helper:

```java
static jakarta.validation.ConstraintViolationException
findBeanValidationViolation(Throwable failure) {

    Throwable current = failure;

    while (current != null) {
        if (current instanceof
                jakarta.validation.ConstraintViolationException violation) {
            return violation;
        }

        current = current.getCause();
    }

    throw new AssertionError(
        "Expected Jakarta Bean Validation violation",
        failure
    );
}
```

This helper avoids parsing `exception.getMessage()` and never confuses Hibernate ORM SQL exceptions with Jakarta Validation.

Example:

```java
RuntimeException failure = assertThrows(
    RuntimeException.class,
    () -> {
        em.flush();
    }
);

var violation = findBeanValidationViolation(failure);

assertFalse(violation.getConstraintViolations().isEmpty());
```

If a provider wraps errors differently, tests should follow that stack contract; avoid making the helper so permissive that arbitrary exceptions qualify as validation failures.

## 11. Helper to Inspect Violated Property Paths

To assert the violation targets `price`:

```java
static Set<String> violatedPaths(
        jakarta.validation.ConstraintViolationException ex) {

    return ex.getConstraintViolations().stream()
        .map(v -> v.getPropertyPath().toString())
        .collect(Collectors.toSet());
}
```

In a test:

```java
assertTrue(
    violatedPaths(violation).contains("price")
);
```

Benefits:

- Confirms the exact constraint target.
- Avoids locale dependency on message templates.
- Avoids hardcoding full English message text.
- Easily distinguishes `name` errors from `price` errors.

With nested `@Valid`, property paths may look like `shippingAddress.city` or contain indexed collection nodes; do not assume every path is a single flat field name.

---

## 12. Setting Up a JUnit Fixture Managing EntityManagerFactory

A resource-local test class:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import jakarta.validation.ConstraintViolationException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;

class CatalogValidationIT {

    private static EntityManagerFactory emf;

    private static final AtomicLong IDS =
        new AtomicLong(10_000L);

    @BeforeAll
    static void startPersistenceUnit() {
        emf = Persistence.createEntityManagerFactory(
            "validationDemoPU"
        );
    }

    @AfterAll
    static void closePersistenceUnit() {
        if (emf != null) {
            emf.close();
        }
    }

    private static Long nextId() {
        return IDS.incrementAndGet();
    }

    // The @Test methods and helpers below illustrate
    // separate scenarios.
}
```

This example assumes the schema exists before tests start. With Testcontainers, start the database container and supply JDBC configuration before bootstrapping `EntityManagerFactory`.

### Why does EntityManagerFactory outlive individual tests?

Creating an `EntityManagerFactory` is relatively expensive; each test creates its **own EntityManager**, while the factory can be shared across the JUnit class lifecycle.

Never share a single `EntityManager` across parallel tests, because `EntityManager` is not thread-safe and L1 managed state can interfere across tests.

## 13. Transaction Helper Without Swallowing Exceptions

A helper:

```java
static <T> T inTransaction(
        EntityManagerFactory emf,
        Function<EntityManager, T> work) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        T result = work.apply(em);

        em.getTransaction().commit();

        return result;
    } catch (RuntimeException failure) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

Import `java.util.function.Function`.

This helper makes clear that the **unit of work includes commit**. When testing commit-time failures, the exception may be thrown after `work.apply(...)` returns.

To test the **exact flush point**, call `em.flush()` explicitly inside the lambda or in a separate block rather than relying solely on helper commit.

**Do not use this resource-local helper on Spring/JTA container-managed EntityManagers**; on those stacks, the transaction manager owns commit/rollback.

## 14. Seed Valid Data and Commit Before Each Scenario

Example:

```java
static Long seedValidItem(EntityManagerFactory emf) {
    Long id = IDS.incrementAndGet();

    inTransaction(emf, em -> {
        CatalogItem item = new CatalogItem(
            id,
            "Keyboard",
            new BigDecimal("150000.00")
        );

        em.persist(item);
        return null;
    });

    return id;
}
```

Once the helper returns, the transaction has committed and the EntityManager has closed, so the test itself loads `CatalogItem` into a **fresh persistence context**.

This matters for update validation tests:

- Keeping the seeded instance in the same context can distort dirty-state/lifecycle behavior.
- If the seed is uncommitted, another connection/query cannot observe the row.
- Wrapping the whole test in a single transaction that always rolls back can mislead you into thinking data persisted durably.

Fixtures should generate unique IDs to avoid collisions under parallel tests or shared databases.

---

## 15. Test 1: Pure Bean Validation Without JPA

Before checking flush behavior, verify that constraints on the Java object actually work:

```java
@Test
void validatorRejectsNegativePrice() {
    CatalogItem item = new CatalogItem(
        1L,
        "Keyboard",
        new BigDecimal("-1.00")
    );

    Set<ConstraintViolation<CatalogItem>> failures =
        validator.validate(item);

    assertTrue(
        failures.stream()
            .anyMatch(v ->
                v.getPropertyPath().toString().equals("price"))
    );
}
```

`validator` is a `jakarta.validation.Validator` obtained from a `ValidatorFactory` in the test fixture.

This test runs completely without a database. What it proves:

> "`@DecimalMin` takes effect when `Validator.validate` is called."

It **does not prove**:

- The JPA provider integrates Bean Validation.
- `@PreUpdate` lifecycle validation is enabled.
- `EntityManager.flush()` actually catches negative prices.
- The database enforces CHECK.
- The transaction rolls back after a violation.

That is why integration tests are required.

## 16. Test 2: Update a Managed Entity and Force a Real Flush

This is the centerpiece test of the lesson.

```java
@Test
void invalidManagedUpdateFailsOnExplicitFlush() {
    Long id = seedValidItem(emf);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        CatalogItem item = em.find(
            CatalogItem.class,
            id
        );

        assertNotNull(item);

        item.setPrice(new BigDecimal("-100.00"));

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            em::flush
        );

        var validation =
            findBeanValidationViolation(failure);

        assertTrue(
            violatedPaths(validation).contains("price")
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }

        em.close();
    }
}
```

What this test proves when executed on a stack with validation integration:

1. The entity is loaded as **managed**.
2. `price` is changed, marking the entity dirty.
3. `flush()` forces the provider to process the pending update.
4. Lifecycle Bean Validation detects `price < 0`.
5. The exception genuinely originates from Jakarta Validation, not merely a DB CHECK violation.
6. The transaction rolls back and the EntityManager closes.

This is a **flush-execution test**, distinct from a `Validator.validate` unit test.

### Why seed in a separate transaction?

To update an already-committed row, avoiding cases where the provider merges insert/update or lacks an existing persisted row.

### Why assert inside try/finally?

So the transaction and EntityManager always clean up even when assertions fail—preventing connection leaks or dangling transactions.

## 17. Test 3: Proving Setters Do Not Trigger JPA Validation by Themselves

In the sample entity, the setter only assigns the field.

```java
@Test
void settingInvalidValueAloneDoesNotFlush() {
    Long id = seedValidItem(emf);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        CatalogItem item = em.find(
            CatalogItem.class,
            id
        );

        assertDoesNotThrow(
            () -> item.setPrice(new BigDecimal("-1"))
        );

        assertEquals(
            new BigDecimal("-1"),
            item.getPrice()
        );

        // Do not flush or commit the change.
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }

        em.close();
    }
}
```

This test **applies specifically to the intentionally unvalidated setter** in the sample entity. If a domain method checks non-negative price eagerly, the setter may throw `IllegalArgumentException` immediately—a completely reasonable production design.

The learning goal is distinguishing:

- Exceptions from domain setters.
- Exceptions from explicit `Validator.validate`.
- Exceptions from JPA lifecycle validation at flush.
- Exceptions from DB constraints when SQL executes.

Not every failure inside a setter is a Bean Validation callback.

## 18. Test 4: After Rollback, the Database Retains the Committed Value

Catching the validation error is only half; you must also prove the transaction did not commit bad data.

```java
@Test
void rollbackKeepsCommittedPriceAfterValidationFailure() {
    Long id = seedValidItem(emf);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        CatalogItem item = em.find(
            CatalogItem.class, id
        );

        item.setPrice(new BigDecimal("-50.00"));

        assertThrows(
            RuntimeException.class,
            () -> {
                try {
                    em.flush();
                } catch (RuntimeException ex) {
                    findBeanValidationViolation(ex);
                    throw ex;
                }
            }
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }

        em.close();
    }

    BigDecimal committed = inTransaction(
        emf,
        fresh -> fresh.find(CatalogItem.class, id)
            .getPrice()
    );

    assertEquals(
        0,
        committed.compareTo(new BigDecimal("150000.00"))
    );
}
```

When verifying prices, use `BigDecimal.compareTo` when you care about **numeric equality**; `equals` also compares scale, which can differ after DB DECIMAL hydration.

**Reading via a fresh EntityManager** is essential. An entity in the rolled-back context can still hold `price = -50` on the Java heap, which does not reflect committed database state.

## 19. Test 5: Persisting an Invalid New Entity

For INSERT, validation may run as part of the persist/insert lifecycle. When the provider actually emits SQL varies by ID generation strategy and implementation.

A test that avoids requiring failure on one exact `flush` line if the provider validates earlier:

```java
@Test
void invalidNewEntityIsRejectedByJpaLifecycle() {
    Long id = IDS.incrementAndGet();

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> inTransaction(emf, em -> {
            CatalogItem invalid = new CatalogItem(
                id,
                " ",
                new BigDecimal("10.00")
            );

            em.persist(invalid);
            em.flush();
            return null;
        })
    );

    var validation =
        findBeanValidationViolation(failure);

    assertTrue(
        violatedPaths(validation).contains("name")
    );
}
```

The test spans `persist`, `flush`, and the helper's `commit`. Even if validation occurs earlier at `persist`, the test still verifies JPA lifecycle integration.

### Want to test exact INSERT timing at flush?

Assert a single `flush` line only when you control ID generation, provider, and exact behavior. For example, with assigned IDs or SEQUENCE, many providers defer INSERT until flush, though that is not an absolute portable guarantee across all providers.

**Do not tie validation correctness to one fixed Java line when the spec permits alternative timing.**

## 20. Test 6: Same Entity, Validation After Modifying Multiple Fields

Suppose:

```java
item.setName(" ");
item.setPrice(new BigDecimal("-10"));
```

Test:

```java
@Test
void flushReportsMultipleObjectViolations() {
    Long id = seedValidItem(emf);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        CatalogItem item = em.find(
            CatalogItem.class, id
        );

        item.setName(" ");
        item.setPrice(new BigDecimal("-10"));

        RuntimeException failure =
            assertThrows(RuntimeException.class, em::flush);

        var validation =
            findBeanValidationViolation(failure);

        Set<String> paths = violatedPaths(validation);

        assertTrue(paths.contains("name"));
        assertTrue(paths.contains("price"));
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

Bean Validation returns a `Set` of violations; **never assert ordering** among `ConstraintViolation` entries because ordering is not part of a guaranteed presentation contract.

If fail-fast group sequences or provider-specific fail-fast settings are active, the number of reported violations can differ. When asserting both fields, ensure test configuration disables fail-fast and validation groups include both constraints.

## 21. Test 7: Clean Entities Do Not Necessarily Trigger Pre-Update Validation

A frequent scenario:

```java
em.getTransaction().begin();

CatalogItem item = em.find(CatalogItem.class, id);

em.flush(); // No persistent state changed.

em.getTransaction().commit();
```

Do not assume `@PreUpdate`/validation runs automatically for every managed entity simply because `flush` was called.

JPA determines which entities need UPDATE via dirty checking. If an entity is not dirty, no SQL UPDATE is needed and there is no default reason to invoke pre-update validation for it.

### Edge test with pre-existing invalid DB data

Suppose a legacy database holds a row with `price=-5` and no CHECK constraint. Loading the entity without modifying it:

```java
CatalogItem item = em.find(CatalogItem.class, id);
em.flush();
```

Do not treat `flush` as a "re-validate every entity read from the DB" sweep. To check legacy records on read, call `validator.validate(item)` explicitly or run a data-quality query/migration.

**Lifecycle validation attaches to persistence operations, not as an automatic scanner over every object in the context.**

## 22. `@PreUpdate` Might Not Run When Only `@Transient` Changes

Example:

```java
@Transient
private boolean selectedInUi;
```

Application modifies it:

```java
item.setSelectedInUi(true);
em.flush();
```

If no persistent field is dirty, the provider normally generates no SQL UPDATE. Consequently, do not expect pre-update validation to run just because transient UI state changed.

If an important validation rule depends on transient fields too, validate the **request DTO** or invoke `Validator` explicitly at the use-case boundary.

Modifying a transient field may be valid in Java yet is not a persistence update operation.

## 23. `@Version` Is Not a Value Constraint

An entity has:

```java
@Version
private Long version;
```

and:

```java
@DecimalMin("0.00")
private BigDecimal price;
```

When a transaction sets a negative price:

- Bean Validation may flag `price` before SQL UPDATE.
- If Bean Validation is off/bypassed, DB CHECK may reject it.
- If another transaction concurrently updated the entity, version checking may throw `OptimisticLockException`.
- Which exception fires first depends on execution layer, provider, flush ordering, and transaction schedule.

Never assert any `RuntimeException` and conclude "negative price validated." Verify **the exact exception type and property path**.

---

## 24. Validation Groups at Flush Time

Jakarta Bean Validation supports constraint groups:

```java
public interface OnCreate {}
public interface OnUpdate {}
```

Entity:

```java
@NotBlank(groups = OnCreate.class)
private String externalCode;

@NotNull(groups = {OnCreate.class, OnUpdate.class})
@DecimalMin(
    value = "0.00",
    groups = {OnCreate.class, OnUpdate.class}
)
private BigDecimal price;
```

When calling:

```java
validator.validate(item, OnCreate.class);
validator.validate(item, OnUpdate.class);
```

you pick groups explicitly. However, **JPA lifecycle validation groups** are configured separately on the persistence unit.

Standard properties:

```properties
jakarta.persistence.validation.group.pre-persist
jakarta.persistence.validation.group.pre-update
jakarta.persistence.validation.group.pre-remove
```

These control which groups run at the respective lifecycle validation events.

### Note on the `Default` group

Constraints without an explicit `groups` attribute belong to `Default`. If JPA validates only `Default` on pre-update, a constraint belonging solely to `OnUpdate` **will not run automatically** unless the pre-update validation groups are configured to include `OnUpdate` (or via suitable group sequence/inheritance).

Tests must target the **actual configured active groups**, not merely inspect annotations.

## 25. Testing Distinct Pre-Persist and Pre-Update Groups

Suppose:

- SKU is required only on create.
- Price is validated on both create and update.

Tests:

```text
Scenario A: create Product without SKU
    → pre-persist groups include OnCreate
    → expect validation failure

Scenario B: update Product changing only price
    → pre-update groups include OnUpdate
    → expect price validation

Scenario C: pre-update does not include OnCreate
    → do not expect OnCreate-only constraints
       to fire automatically at pre-update
```

Control points:

1. Inspect actual runtime config rather than guessing provider defaults.
2. Seed entities compliant with the schema.
3. Use a separate transaction per event.
4. Flush explicitly when forcing pre-update timing inside a test.
5. Assert constraint paths/groups, not just return values.
6. If pre-persist constraints are stricter than pre-update, remember DB schema constraints might still forbid invalid values regardless of group.

Do not design a group test where DB CHECK/NOT NULL fails before you can observe the rule under test.

## 26. Pre-Remove Validation Differs from Pre-Update

JPA supports configuring validation groups for the pre-remove lifecycle, yet **never assume all create/update entity constraints should run on DELETE**.

For instance, a legacy Product might be missing `name`, and a user wants to delete it. Validating every field right before removal would needlessly block cleanup of bad records.

A policy might configure a dedicated pre-remove group when business rules require guarding deletes, such as:

- Disallowing removal of an entity still in an unresolved state.
- Or running zero pre-remove Bean Validation and letting services enforce deletion rules.

Nevertheless, **deletion business rules** (authorization, FK relationships, order state) generally belong in services/DB constraints rather than stuffing everything into a Bean Validation pre-remove group.

### Testing the right event

Seed an entity and run:

```java
CatalogItem item = em.find(CatalogItem.class, id);

em.remove(item);
em.flush();
```

and verify the exact configured pre-remove group rather than assuming pre-update rules automatically govern DELETE.

## 27. Integrating Lifecycle Callbacks with Validation

An entity might define:

```java
@PrePersist
void normalizeBeforeInsert() {
    if (name != null) {
        name = name.trim();
    }
}
```

alongside:

```java
@NotBlank
private String name;
```

Example input:

```text
name = "   "
```

After trimming:

```text
name = ""
```

and Bean Validation can flag `@NotBlank` during lifecycle validation.

Key points:

- `@PrePersist` is a JPA lifecycle callback.
- `@NotBlank` is a Bean Validation constraint.
- Triggering and ordering follow lifecycle specification/integration rules.
- Applications should still validate input early when fast feedback is needed.
- Callbacks are not a portable place to query the DB or call external services.

### Do not confuse a callback check with Validator tests

If `@PrePersist` throws manually:

```java
throw new IllegalStateException("invalid");
```

then flush fails, yet that **does not prove Jakarta Bean Validation ran**. Verify exact exception/violation metadata.

## 28. Cascaded `@Valid` Can Trigger Multiple Violations

A DTO:

```java
public record ShippingAddress(
    @NotBlank String city,
    @NotBlank String street
) {}

public record OrderRequest(
    @NotNull Long customerId,
    @Valid @NotNull ShippingAddress address
) {}
```

Calling:

```java
validator.validate(orderRequest);
```

can report `address.city`.

With entity associations/embeddables, `@Valid` can also request cascaded Bean Validation per spec. However, **Bean Validation cascade differs from JPA cascade**:

- `@Valid`: validates nested objects.
- `CascadeType.PERSIST`: persists related entities.
- `CascadeType.MERGE`: merges related entities.
- `orphanRemoval`: removes orphaned children.
- `@EntityListeners`: lifecycle hooks.

When testing a nested field failure at flush, verify the nested object **is actually part of the validated graph**, constraints are enabled, and JPA triggers the matching persistence operation.

Do not assume every entity in an association graph is validated automatically merely because the relationship specifies `cascade = PERSIST`.

## 29. Persisting Object Graphs and Error Ordering

Suppose `Order` cascades persist to two `OrderLine` instances, and one line has a negative quantity.

```java
em.persist(order);
em.flush();
```

Validation may run on the child entity or cascaded `@Valid` graph depending on mapping/config. The provider must also order FK/INSERT operations.

Therefore:

- Do not assert exact **ordering** among violations in the set.
- Do not rely on a fixed SQL INSERT count when batching/ID strategies vary.
- Do not treat an exception during parent `persist` as proof the invalid field sits on the parent itself.
- Do not rely solely on callback counts or SQL logs to prove object-graph correctness.
- Check parent/child property paths and final committed rows appropriately.

A good test verifies **the unit of work cannot commit an invalid graph**, and inspects exact bean property paths when testing Bean Validation.

## 30. Merging Detached Entities: Validation Runs on the Managed Target

A detached entity:

```java
CatalogItem detached = loadThenCloseContext(id);

detached.setPrice(new BigDecimal("-100.00"));
```

When merging:

```java
em.getTransaction().begin();

CatalogItem managedCopy = em.merge(detached);

em.flush();
```

`merge` does not make `detached` managed; it returns a managed representation carrying copied state per merge semantics.

Bean Validation failures can surface when the provider needs to insert/update the managed entity at flush/commit, or earlier depending on provider/merge implementation.

### Sample test

```java
@Test
void invalidDetachedMergeIsRejected() {
    Long id = seedValidItem(emf);

    CatalogItem detached = inTransaction(
        emf,
        em -> em.find(CatalogItem.class, id)
    ); // EntityManager closes → detached.

    detached.setPrice(new BigDecimal("-10.00"));

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> inTransaction(emf, em -> {
            em.merge(detached);
            em.flush();
            return null;
        })
    );

    var validation =
        findBeanValidationViolation(failure);

    assertTrue(
        violatedPaths(validation).contains("price")
    );
}
```

Note: if the detached version became stale due to another committed transaction, you may encounter `OptimisticLockException` before Bean Validation. Isolate concurrency in pure validation tests so rows are untouched between load and merge.

## 31. `persist()` and ID Generation Can Affect Timing

ID strategies:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
@GeneratedValue(strategy = GenerationType.SEQUENCE)
@GeneratedValue(strategy = GenerationType.TABLE)
```

may trigger different SQL before flush:

- `IDENTITY` normally requires an INSERT so the database generates the key, meaning SQL/lifecycle validation can fire early.
- `SEQUENCE` may fetch the next sequence value prior to INSERT while deferring INSERT until flush.
- `TABLE` may require table updates to allocate keys.
- UUID/assigned IDs require no key-allocation SQL.
- Providers/dialects may optimize differently.

Hence a test like:

```java
em.persist(invalidEntity);
assertThrows(ConstraintViolationException.class, em::flush);
```

can be **inappropriate if the provider already threw inside `persist()`**.

For a portable test verifying *invalid entities are rejected*, wrap `persist/flush/commit` together in `assertThrows`. To test timing **specifically at flush** on a given stack, control the mapping/ID strategy and assert that milestone deliberately.

## 32. Queries Can Trigger Auto-Flush Before SELECT

A validation failure pattern that often surprises developers:

```java
em.getTransaction().begin();

CatalogItem item = em.find(CatalogItem.class, id);

item.setPrice(new BigDecimal("-1"));

List<CatalogItem> results = em.createQuery(
    "SELECT i FROM CatalogItem i WHERE i.price > :min",
    CatalogItem.class
).setParameter("min", BigDecimal.ZERO)
 .getResultList();
```

Under `FlushModeType.AUTO`, the provider must ensure pending changes affecting query results are visible. A common strategy is **flushing before SELECT**.

The stack trace can point to:

```java
getResultList();
```

even though the invalid mutation was:

```java
item.setPrice(new BigDecimal("-1"));
```

which invalidated the managed entity, and the query merely triggered synchronization.

### Timeline

```text
find CatalogItem → managed price=100
setPrice(-1)     → dirty Java state, no error yet
JPQL SELECT      → provider auto-flushes pending update
                → pre-update Bean Validation
                → ConstraintViolationException
SELECT SQL       → may never even be sent to the DB
```

**Not every SELECT is forced to auto-flush all dirty entities**, and flush decisions depend on query semantics and provider. To specifically test query-triggered validation, control the flush mode and query an entity space related to the dirty data.

## 33. Testing Query-Triggered AUTO Flush

A provider-specific test:

```java
@Test
void autoFlushMayExposeViolationAtQuery() {
    Long id = seedValidItem(emf);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();
        em.setFlushMode(FlushModeType.AUTO);

        CatalogItem item = em.find(CatalogItem.class, id);
        item.setPrice(new BigDecimal("-1"));

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            () -> em.createQuery(
                    "SELECT i FROM CatalogItem i " +
                    "WHERE i.price > :min",
                    CatalogItem.class
                )
                .setParameter("min", BigDecimal.ZERO)
                .getResultList()
        );

        var validation =
            findBeanValidationViolation(failure);

        assertTrue(
            violatedPaths(validation).contains("price")
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

This is a **provider/dialect/config-specific timing test**, not a mandatory assertion across every implementation. If a provider does not auto-flush on a particular query, it may catch the invalid update at explicit flush or commit. The portable goal is ensuring invalid updates cannot commit, not forcing SELECT to always throw.

## 34. `FlushModeType.AUTO` and `COMMIT`

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

Comparison:

| Scenario | AUTO | COMMIT |
| --- | --- | --- |
| Query consistency with pending updates per JPA semantics | Guarantees consistency; may auto-flush | No equivalent guarantee that queries see pending changes before commit |
| Query can surface validation errors | Yes | Possible depending on provider/explicit operations; do not treat as absolute |
| Explicit `em.flush()` | Synchronizes | Synchronizes |
| Commit | Flushes/checks | Flushes/checks |
| Setter throws JPA lifecycle Bean Validation eagerly | Not by default | Not by default |

`COMMIT` does **not** forbid the provider from emitting any SQL before commit. In particular, explicit `em.flush()` still requests synchronization, and ID generation or specific operations can emit SQL early.

Tests may compare AUTO vs COMMIT to observe a particular stack, yet never conclude COMMIT mode "disables validation."

## 35. Care Needed with `getSingleResult()` and `getResultStream()` Too

When a query triggers auto-flush, exceptions can appear at:

- `getResultList()`.
- `getSingleResult()`.
- `getResultStream()`.
- Stream consumption / terminal operation, depending on provider/lazy execution.
- `executeUpdate()` on a query if a prior flush is triggered.

Example:

```java
try (Stream<CatalogItem> stream = em.createQuery(
        "SELECT i FROM CatalogItem i",
        CatalogItem.class
    ).getResultStream()) {

    stream.forEach(this::processItem);
}
```

Do not assert that every provider always executes SQL on `getResultStream()` rather than on the terminal operation. Java Stream API and JDBC streaming depend on implementation.

If the goal is catching **validation errors at a deterministic checkpoint**, call `em.flush()` before starting streaming; still handle transaction/commit errors at the outer boundary.

## 36. Flush Can Synchronize Many Entities at Once

Suppose:

```java
CatalogItem itemA = em.find(CatalogItem.class, idA);
CatalogItem itemB = em.find(CatalogItem.class, idB);
CatalogItem itemC = em.find(CatalogItem.class, idC);

itemA.setName("Keyboard A");
itemB.setPrice(new BigDecimal("-1"));
itemC.setName("Keyboard C");

em.flush();
```

`flush()` can validate multiple dirty entities, then order/batch SQL statements. If B violates a constraint, the exception fires at `flush()` yet **does not necessarily implicate the last setter in source order**.

Tests can:

- Set up clear distinct IDs.
- Inspect root bean / property path on the violation.
- Verify committed DB state after rollback.
- Avoid asserting inter-entity validation order unless guaranteed by contract.
- Never infer from an SQL UPDATE seen in logs that the row committed.

Even if the provider sends SQL for A before detecting B's error, rolling back the transaction must undo uncommitted changes.

---

## 37. Database Constraints: SQL Errors Differ from Bean Validation

Suppose an entity lacks Bean Validation constraints on a field, yet the DB enforces:

```sql
CONSTRAINT ck_catalog_item_price CHECK (price >= 0)
```

If code writes a negative price, the provider may send UPDATE and the DB rejects it. The exception chain may be:

```text
jakarta.persistence.PersistenceException
  └─ org.hibernate.exception.ConstraintViolationException
      └─ java.sql.SQLException
```

This is a **database constraint failure**, not a `jakarta.validation.ConstraintViolationException` carrying `getConstraintViolations()`.

The two failure modes carry distinct meanings in tests:

- Bean Validation tests verify annotations are honored in the Java lifecycle.
- DB constraint tests verify the database enforces constraints on committed data.
- Application service tests verify public error mapping.

Some databases support deferrable constraints, so SQL statements/flush might not raise errors until commit. Do not write every integrity test assuming every constraint fails at `flush()`.

## 38. How to Test Database CHECK Without Entity Validation

To prove the real DB enforces CHECK:

```java
@Test
void databaseRejectsNegativePriceFromJdbc() {
    assertThrows(SQLException.class, () -> {
        try (Connection connection =
                 dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "INSERT INTO catalog_items " +
                     "(id, version, name, price) " +
                     "VALUES (?, ?, ?, ?)"
                 )) {

            statement.setLong(1, nextTestId());
            statement.setLong(2, 0L);
            statement.setString(3, "Invalid");
            statement.setBigDecimal(
                4,
                new BigDecimal("-1")
            );

            statement.executeUpdate();
        }
    });
}
```

`dataSource` and `nextTestId` are fixture helpers connected to the migrated database. Transaction/autocommit/isolation must be configured so fixtures do not pollute the DB across tests.

This test deliberately **bypasses the JPA provider and Bean Validation** to verify the CHECK constraint directly. If the DB ignores CHECK in that dialect/version or the schema omits the constraint, this test catches a gap that `Validator.validate` tests would miss.

For FK/UNIQUE constraints, use a similar JDBC path. Where deferrable constraints exist, assert through commit.

## 39. Testing `ValidationMode.NONE` as a Control

A test in a separate persistence unit configured with:

```xml
<validation-mode>NONE</validation-mode>
```

can use the same entity still annotated with:

```java
@DecimalMin("0.00")
private BigDecimal price;
```

Calling:

```java
em.persist(invalidItem);
em.flush();
```

does not request automatic JPA Bean Validation under NONE mode. **However, DB CHECK can still reject it.**

To verify `NONE` genuinely disabled Bean Validation integration:

- Distinguish DB vs Jakarta Validation exception type/cause.
- Or test a constraint present only in Java with no matching DB constraint inside a controlled fixture.
- Use a separate `EntityManagerFactory` initialized with `NONE`.
- Do not swap properties on an existing `EntityManagerFactory` expecting lifecycle listener registration to change dynamically.

NONE mode does not allow invalid data to commit if DB constraints still protect it.

## 40. Pre-Update Validators Do Not Sanitize Data for the App

Example:

```java
@NotBlank
private String name;
```

Default Bean Validation **only inspects**—it does not trim `name`:

```java
item.setName("   ");
em.flush();
```

This raises a violation when active rather than normalizing the value into a valid name.

If normalization is desired:

- Domain/value-object constructors.
- Request mappers.
- Suitable custom converters.
- Simple portable JPA lifecycle callbacks.
- Database canonical columns/rules if multiple writers exist.

Never write a test expecting `@NotBlank` to turn `"  Keyboard  "` into `"Keyboard"`. Validation is not a transformation pipeline.

## 41. Catching Errors in the Wrong Place in Spring Data JPA

A service:

```java
@Service
public class CatalogService {

    private final CatalogRepository repository;

    public CatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void changePrice(Long id, BigDecimal price) {
        CatalogItem item = repository.findById(id)
            .orElseThrow();

        item.setPrice(price);
    }
}
```

Even without explicit `save` or `flush`, the managed entity gets dirty-checked and updated when the Spring transaction interceptor commits.

Calling:

```java
catalogService.changePrice(id, new BigDecimal("-1"));
```

can throw **after the method body exits**, during transaction completion inside the Spring proxy.

Hence a `try/catch` inside the service body:

```java
@Transactional
public void changePrice(...) {
    try {
        item.setPrice(price);
    } catch (ConstraintViolationException ex) {
        // Might miss errors thrown at commit.
    }
}
```

can miss the failure. Place commit-failure logging/translation at caller/controller-advice boundaries or a transaction wrapper.

## 42. `save()` and `saveAndFlush()` Differ

Spring Data JPA provides:

```java
repository.save(entity);
repository.saveAndFlush(entity);
repository.flush();
```

Meaning:

- `save` runs persist/merge per repository semantics; it does not guarantee SQL/validation has executed yet.
- `saveAndFlush` triggers flush during the repository call, surfacing lifecycle validation/DB errors earlier.
- `flush` on the repository/JPA context forces synchronization of pending state.
- None of these methods equals **transaction committed** while an outer caller still owns the transaction.

Example:

```java
@Transactional
public void create(CatalogItem item) {
    repository.saveAndFlush(item);

    // Validation/SQL checks may have passed here.
    // Yet the transaction can still roll back afterward.
}
```

Do not send a "saved successfully" email merely because `saveAndFlush` returned normally. Commit can still fail.

## 43. Testing with Spring `@DataJpaTest`

Spring Boot offers `@DataJpaTest` to configure the JPA slice. Example:

```java
@DataJpaTest
class CatalogRepositoryValidationTest {

    @Autowired
    private TestEntityManager testEntityManager;

    @Test
    void invalidUpdateFailsOnFlush() {
        CatalogItem item = new CatalogItem(
            9001L,
            "Keyboard",
            new BigDecimal("100.00")
        );

        testEntityManager.persistAndFlush(item);

        item.setPrice(new BigDecimal("-1"));

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            testEntityManager::flush
        );

        assertNotNull(
            findBeanValidationViolation(failure)
        );
    }
}
```

The example requires Spring Boot Test imports/annotations and a collision-free assigned ID. With `TestEntityManager`, exact method signatures depend on Spring Boot version; if using plain `EntityManager`, call `em.persist` and `em.flush` correspondingly.

### Pitfall of `@DataJpaTest`

Many `@DataJpaTest` configurations run **inside a test transaction that rolls back after each test**. While convenient for isolation, this causes misconceptions:

- The test does not by itself prove commit succeeds.
- Deferred constraints failing only at commit can be missed when tests only roll back.
- Entities persisted inside the test transaction remain invisible to separate connections.
- Mocks or services using different transaction propagation may diverge from production behavior.

To test real commit, complete a real transaction per your test framework or use an integration test not auto-wrapped in a rolled-back transaction.

## 44. Spring Tests: Using `TestTransaction` When Real Commit Is Needed

Spring Test offers `TestTransaction` for framework-managed test transactions when applicable:

```java
@Test
@Transactional
void transactionCompletionCanBeObserved() {
    CatalogItem item = new CatalogItem(
        nextId(),
        "Keyboard",
        new BigDecimal("100")
    );

    repository.save(item);

    TestTransaction.flagForCommit();
    TestTransaction.end();

    // Here the test transaction has completed.
    // Inspect committed DB state via a fresh context/transaction.
}
```

This illustrates a happy path. For invalid data, `TestTransaction.end()` can throw at commit; catch and assert the exact cause accordingly.

**Use `TestTransaction` only when the test genuinely runs inside a Spring test-managed transaction.** If another transaction manager owns the work or a service opens `REQUIRES_NEW`, verify propagation/ownership first.

Do not sprinkle `@Commit` carelessly across an entire suite, which can leak fixture state between tests.

## 45. Spring Tests: Using `TransactionTemplate` to Enclose Commit

A clear way to verify transaction boundaries in Spring:

```java
@Autowired
private PlatformTransactionManager transactionManager;

@Test
void validationIsRejectedWithinTransactionCompletion() {
    TransactionTemplate template =
        new TransactionTemplate(transactionManager);

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> template.execute(status -> {
            CatalogItem item = em.find(
                CatalogItem.class,
                existingId
            );

            item.setPrice(new BigDecimal("-1"));

            // No explicit flush.
            // Commit may be where the failure surfaces.
            return null;
        })
    );

    assertNotNull(
        findBeanValidationViolation(failure)
    );
}
```

Because `TransactionTemplate.execute` wraps both the callback and template-managed commit, the test does not stop at the callback body.

Notes:

- The test **must not already sit inside an outer rollback transaction** if you want the template to start an independent transaction that truly commits under default propagation.
- `existingId` must be a committed fixture.
- `em` must bind to the active transaction.
- Framework exception translation may wrap/change exception types; inspect the cause chain.
- Never catch arbitrary `RuntimeException` and treat it as validation passing/failing; verify Bean Validation violations explicitly.

## 46. Do Not Try to Commit After `assertThrows(flush)` in the Same Failed Transaction

Anti-pattern:

```java
try {
    assertThrows(
        ConstraintViolationException.class,
        em::flush
    );

    item.setPrice(BigDecimal.TEN);
    em.getTransaction().commit(); // Trying to salvage transaction.
} finally {
    em.close();
}
```

After a validation/persistence failure, the transaction may be marked rollback-only, and database/provider state may no longer be valid to continue.

Better:

```java
try {
    em.getTransaction().begin();
    // Arrange invalid state.
    assertThrows(RuntimeException.class, em::flush);
} finally {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    em.close();
}
```

When verifying a valid value afterward, open a **fresh EntityManager/transaction**.

## 47. Checking Transaction Status After Failure

Sometimes:

```java
boolean active =
    em.getTransaction().isActive();
```

returns `true`, yet `isActive() == true` **does not mean the transaction can still commit**. It may be flagged rollback-only.

In resource-local JPA:

```java
boolean rollbackOnly =
    em.getTransaction().getRollbackOnly();
```

can reveal status while a transaction is active. However, do not assume every exception marks rollback-only uniformly across providers, and never call `getRollbackOnly()` when no active transaction exists.

When tests intentionally induce validation failures, roll back cleanly in `finally` instead of expecting recovery inside the same transaction.

## 48. Logging When Exceptions Surface at Query Time

Suppose a stack trace shows:

```text
CatalogService.listItems(...)
  → TypedQuery.getResultList()
  → provider auto-flush
  → Bean Validation pre-update
  → ConstraintViolationException: price
```

Logging only "listItems SELECT failed" sends investigations in the wrong direction.

Log selectively:

- Transaction correlation ID.
- Entity type and ID (if non-sensitive).
- Current operation.
- Violated property paths.
- Flush mode and query boundary during debugging.
- SQL statements emitted prior to failure.
- Exact cause chain.
- Tenant/request context if permitted.

Never dump entire invalid beans or raw request bodies containing sensitive data. `ConstraintViolation.getInvalidValue()` can also hold PII.

Observing SQL shows whether validation blocked before UPDATE, yet **SQL counts alone never prove Bean Validation ran**. You need exception/cause paths.

## 49. Testing Callbacks vs Validation Integration

An entity with:

```java
@PreUpdate
void normalizeName() {
    if (name != null) {
        name = name.trim();
    }
}
```

and:

```java
@NotBlank
private String name;
```

Calling:

```java
item.setName("   ");
em.flush();
```

lets the callback trim the name to an empty string, after which validation sees `@NotBlank` fail per lifecycle integration ordering.

When writing tests:

- Verify both callback effects and validation violations when both mechanisms interact.
- Do not treat callbacks as `Validator`.
- Do not query `EntityManager` inside callbacks to enforce database uniqueness.
- Do not depend on ordering across distinct entities' callbacks in a graph unless guaranteed by the specification.
- Do not assume all callbacks wait until `flush` if operations run early under an ID strategy.

If a pre-callback manually throws `IllegalStateException`, the test fails before Bean Validation; assert the expected exception source to avoid false conclusions.

## 50. Lifecycle Validation Does Not Guard Bulk JPQL UPDATE

Example:

```java
int affected = em.createQuery(
    "UPDATE CatalogItem i " +
    "SET i.price = :price " +
    "WHERE i.id = :id"
).setParameter("price", new BigDecimal("-1"))
 .setParameter("id", id)
 .executeUpdate();
```

Bulk JPQL DML does not pass individual entities through dirty checking and pre-update Bean Validation like managed updates.

Consequences:

- `@DecimalMin` on the entity does not run per row.
- `@PreUpdate` callbacks do not run per entity.
- Managed L1 instances can become stale.
- DB CHECK is the direct barrier if the query attempts to store a negative price.
- `@Version` per-entity checks do not automatically apply to bulk DML.

Thus both a **managed `flush` integration test** and a **bulk DML test** are needed if the app uses both write paths.

## 51. Native SQL and JDBC Also Bypass Bean Validation

Example:

```java
em.createNativeQuery(
    "UPDATE catalog_items SET price = ? WHERE id = ?"
).setParameter(1, new BigDecimal("-1"))
 .setParameter(2, id)
 .executeUpdate();
```

This is direct SQL. JPA entity-level validation does not apply per row.

If the database defines:

```sql
CHECK (price >= 0)
```

the SQL must fail under DB constraint semantics. Do not expect an exception carrying `getConstraintViolations()` from Jakarta Bean Validation.

Clarify **which write path each test verifies**:

| Write path | Entity lifecycle Bean Validation? | DB constraint? |
| --- | --- | --- |
| Managed entity update + flush | Yes when enabled and matching event | Yes if SQL executes |
| Persist entity + flush | Yes when enabled | Yes if SQL executes |
| Merge detached entity + flush | Yes on managed target for matching event | Yes |
| JPQL bulk UPDATE | Not per-entity lifecycle | Yes |
| CriteriaUpdate | Not per-entity lifecycle | Yes |
| Native SQL UPDATE | No | Yes |
| Direct JDBC UPDATE | No | Yes |
| DB trigger update | Not via JPA callbacks | DB constraints/trigger logic per engine |

A suite testing only `EntityManager.persist` never proves JDBC jobs cannot corrupt data.

## 52. Testing Validation Alongside Database NOT NULL

Entity:

```java
@NotNull
@Column(nullable = false)
private BigDecimal price;
```

Database:

```sql
price DECIMAL(14,2) NOT NULL
```

Both layers forbid null, at different times and places.

Bean Validation test:

```java
item.setPrice(null);
assertThrows(RuntimeException.class, em::flush);
```

then confirm the cause is `jakarta.validation.ConstraintViolationException`.

Database test:

```sql
UPDATE catalog_items
SET price = NULL
WHERE id = ?;
```

via JDBC/native, expecting a DB NOT NULL violation.

Testing only the first **fails to verify NOT NULL in the schema**. Testing only the second **fails to verify JPA Bean Validation integration is active**.

## 53. Testing UNIQUE Differs from Testing `@NotBlank`

Suppose:

```java
@NotBlank
private String sku;
```

and DB:

```sql
UNIQUE (shop_id, sku)
```

A Bean Validation test verifies `sku = " "` fails. Duplicate SKU, however, is **cross-row uniqueness**, not solved by `@NotBlank`.

Even a custom validator calling `existsBySku` has a race between SELECT and INSERT. Integration tests for uniqueness must use real DB constraints and, where needed, two competing transactions.

Clear classification:

- Blank SKU → field validation.
- Duplicate SKU in DB → UNIQUE conflict.
- User lacks permission to create Product in that shop → authorization/business rule.
- Stale Product version → optimistic concurrency conflict.

Do not hide all of them behind one catch-all `ValidationException`.

## 54. HTTP Boundary `@Valid` Tests and JPA Flush Tests Do Not Overlap

A Spring MVC controller:

```java
@PostMapping("/items")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateItemRequest request) {

    service.create(request);
    return ResponseEntity.status(201).build();
}
```

A request DTO can be rejected before the service or transaction begins.

Meanwhile a scheduled job or event handler can construct `CatalogItem` directly:

```java
em.persist(new CatalogItem(id, " ", price));
```

Skipping the controller skips `@Valid` on the HTTP handler; JPA lifecycle validation (if enabled) and DB constraints are the next layers.

Test separately:

1. Web tests for HTTP field errors.
2. JPA integration tests for pre-persist/pre-update validation.
3. DB integration tests for constraints when bypassing ORM.
4. Service tests for cross-object rules and permissions.

**Never treat an HTTP 400 request test as proof of flush-time validation.**

## 55. Integration Tests Do Not Automatically Equal Production Correctness

Tests running against an in-memory database can diverge from production:

- Different CHECK/deferrable constraint support.
- Different type mappings, collations, Unicode length rules.
- Different transaction isolation.
- Different ID generation.
- Different SQL dialects.
- Different JDBC batching.
- Different flush scheduling or Hibernate settings.
- Different unique-constraint locking under concurrency.

For sensitive timing and database integrity checks, run **Testcontainers or a database matching the production engine/version** for trustworthy results.

Testcontainers does not configure JPA integration by itself; it provides a real database during tests. JPA provider, Bean Validation provider, and transaction manager must still be wired properly.

## 56. Testing with Testcontainers: Conceptual Layout

Illustrative PostgreSQL setup:

```java
@Testcontainers
class CatalogValidationIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    // Bootstrap EntityManagerFactory using:
    // postgres.getJdbcUrl()
    // postgres.getUsername()
    // postgres.getPassword()

    // Run migrations and then execute tests.
}
```

Exact Testcontainers imports/classes and JDBC wiring depend on library versions. Do not assume this sketch automatically configures `persistence.xml` without passing properties or wiring a `DataSource`.

You do not need a fresh container per test method; containers can be shared per class/suite with a clean data isolation strategy. What matters is executing **real migrations** and **real runtime validation integration**.

## 57. Avoiding `@Transactional` Test Fixtures Masking Commit

Many Spring integration tests annotate classes with:

```java
@Transactional
class CatalogServiceTest {
    // ...
}
```

so the framework automatically rolls back after each test.

This isolates data nicely, yet creates blind spots when testing validation **at commit**:

- The test transaction never commits.
- Deferred database constraints are not exercised as in production.
- Transactional proxy paths may behave differently inside an outer test transaction.
- A `@Transactional(REQUIRED)` service method joins the test transaction instead of committing when returning.

To test real commit timing, define explicit transaction boundaries and complete the transaction intentionally so auto-rollback never produces misleading results.

## 58. Avoiding L1 Cache Effects When Verifying DB State

After a flush failure:

```java
CatalogItem item = em.find(CatalogItem.class, id);
```

inside the same context can return the managed object still carrying the negative price.

That does not prove the database stored a negative price.

How to verify:

```java
em.getTransaction().rollback();
em.close();

EntityManager fresh = emf.createEntityManager();

try {
    CatalogItem committed = fresh.find(
        CatalogItem.class, id
    );
    // Assert the previously committed price.
} finally {
    fresh.close();
}
```

If L2 cache is enabled, consider cache consistency or query directly via JDBC/fresh queries when direct DB proof is needed. Never treat rolled-back entity state as evidence of persisted DB state.

## 59. Validation + Optimistic Locking: Isolating Overlapping Failures

Suppose an entity has:

```java
@Version
private Long version;
```

Two transactions edit the same `CatalogItem`. One assigns a negative price; the other has already bumped version.

Possible outcomes:

- Bean Validation rejects the negative price before SQL UPDATE.
- Version mismatch triggers `OptimisticLockException` at flush/commit.
- DB CHECK fails if Bean Validation did not run.
- Database deadlock/serialization failure under certain isolation levels.

When testing Bean Validation, **avoid introducing stale versions**. When testing optimistic locking, use valid entity data so validation does not interfere.

A test asserting merely "some exception was thrown" can pass for the wrong reason.

## 60. Flush with JDBC Batching: Error Timing Can Shift

With multiple pending entities and JDBC batching:

```text
item A changed
item B invalid
item C changed
       │
       ▼
em.flush()
       │
       ├─ Bean Validation lifecycle checks
       ├─ SQL batching/ordering (provider-specific)
       └─ Exception
```

If Bean Validation flags B early, some SQL may never be sent. If a database constraint fails inside a JDBC batch, the exception can fire during batch execution wrapped in multiple layers.

Do not assert:

```java
assertEquals(1, sqlUpdateCount);
```

across arbitrary providers unless the test specifically targets one provider's SQL behavior.

Focus assertions on:

- Exact error type/field path.
- Transaction rollback.
- Unchanged committed DB state.
- Zero external success side effects.
- Zero leaked connections or persistence contexts.

## 61. Production Service Error Handling

A resource-local method might do:

```java
public void changePrice(
        EntityManagerFactory emf,
        Long id,
        BigDecimal newPrice) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        CatalogItem item = em.find(CatalogItem.class, id);

        if (item == null) {
            throw new IllegalArgumentException("Item not found");
        }

        item.setPrice(newPrice);

        em.getTransaction().commit();
    } catch (RuntimeException failure) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

This illustrates transaction management, **not a recommendation to skip price validation in domain setters**. Applications should validate requests/domain invariants eagerly where practical; Bean Validation and DB constraints serve as additional layers.

Classify exceptions at the boundary:

- Bean Validation violations → appropriate field errors.
- Domain rule violations → business error codes.
- DB integrity failures → map known constraints.
- Optimistic conflicts → signal concurrent modification.
- Infrastructure failures → availability/retry handling per operations policy.

Never catch `RuntimeException` and blindly respond "negative price"—the cause could be a dropped connection or concurrency conflict.

## 62. Never Emit Side Effects After Merely Flushing

Dangerous example:

```java
em.flush();

emailSender.send("Updated successfully");

em.getTransaction().commit();
```

A successful `flush()` does not guarantee `commit()` will succeed. Commit can still fail due to deferred constraints, optimistic conflicts, or transaction errors.

Similarly, `@PostUpdate` fires after SQL UPDATE yet is **not an after-commit event**.

To publish messages reliably after commit, consider:

- Transactional outbox storing event rows in the same transaction.
- Worker publishing only committed outbox rows.
- Idempotent consumers and retries.
- Or after-commit transaction synchronization for lightweight needs, understanding delivery limits if the process crashes.

Flush/validation tests should verify **no irreversible external success notifications fire** unless the transaction actually commits.

## 63. Test Boundary: When Should `flush()` Be Called Explicitly?

Valid reasons to invoke `flush()` intentionally in business code or tests:

1. Detecting Bean Validation lifecycle failures prior to a subsequent step.
2. Detecting DB CHECK/FK/UNIQUE errors before another operation in the same transaction.
3. Inspecting SQL emitted at a deterministic checkpoint.
4. Integration testing that the provider detects a dirty entity.
5. Handling a constraint expected to fail per known semantics.
6. Avoiding surprise validation failures during a later JPQL query auto-flush.

Keep in mind:

- Flush incurs I/O cost.
- Flush does not commit.
- Deferred DB constraints can still fail at commit.
- One flush synchronizes the **entire persistence context**, not just the last modified entity.
- Never flush reflexively after every setter.
- Never swallow validation exceptions and keep using a broken transaction.

In tests, explicit flush creates a clear **observation boundary**; in production, balance it carefully with performance and transaction design.

## 64. Common Misconceptions

### Misconception 1: Adding `@NotNull` makes the setter throw immediately

No. Setters throw only if domain code checks or another interceptor/validator runs right there.

### Misconception 2: Calling `validator.validate` tests JPA flush

No. That tests pure Bean Validation without a persistence context.

### Misconception 3: `persist` returning normally means the INSERT is valid

No. INSERT, validation, and DB checks may happen later at flush or commit.

### Misconception 4: A passing `flush()` means the transaction committed

No. Rollbacks or deferred constraints can still fail the transaction.

### Misconception 5: `@Column(nullable=false)` equals `@NotNull`

No. Mapping/DDL metadata is distinct from Jakarta Bean Validation constraints.

### Misconception 6: Failing on DB CHECK proves Bean Validation integration is active

No. DB constraints and Java Bean Validation are two independent mechanisms.

### Misconception 7: Hibernate ORM `ConstraintViolationException` is the Jakarta Validation exception

No. Different packages and usually different error sources.

### Misconception 8: Every `em.flush()` re-validates every entity in the context

No. Pre-update validation applies to update lifecycle operations, not as a full-context scanner.

### Misconception 9: `FlushModeType.COMMIT` disables validation

No. It governs query/flush synchronization timing, without turning off Bean Validation.

### Misconception 10: SELECT queries are completely isolated from validation

No. Queries can trigger auto-flush of dirty entities.

### Misconception 11: Every JPQL SELECT is forced to throw on dirty invalid entities

No. Auto-flush depends on query, provider, and flush mode.

### Misconception 12: New entities are always validated strictly at `flush()`

Not portable. ID generation/provider behavior can trigger INSERT/validation earlier.

### Misconception 13: `saveAndFlush` equals commit

No. It flushes within the active transaction.

### Misconception 14: `@DataJpaTest` automatically verifies real commits

Not always; many tests roll back automatically.

### Misconception 15: Asserting `RuntimeException` is enough

Insufficient. Verify Bean Validation exception type/cause and property paths.

### Misconception 16: `ValidationMode.NONE` allows invalid data past DB constraints

No. DB constraints still apply.

### Misconception 17: Bean Validation automatically guards native/bulk UPDATEs

Not via per-entity lifecycle.

### Misconception 18: After a validation failure you can fix the field and flush the same transaction

Bad practice. The transaction may be rollback-only; roll back and open a fresh context.

### Misconception 19: Managed entities after rollback reflect database state

No. Java objects may still retain the rejected in-memory state.

### Misconception 20: Incrementing `@Version` replaces price validation

No. Optimistic locking protects concurrency, not field validity.

### Misconception 21: Invalid-data tests must assert an SQL UPDATE ran

No. Java validation can block before SQL is ever emitted.

### Misconception 22: Unit tests passing setters prove the JPA provider works

No. Unit tests lack providers and transactions.

### Misconception 23: JDBC constraint tests can skip migrations

No. Tests must run against real production-equivalent schemas.

### Misconception 24: An exception thrown on a query is a bug in the SELECT itself

Not necessarily; it can be auto-flush surfacing a pending invalid update beforehand.

### Misconception 25: `try/catch` inside a `@Transactional` service always catches commit errors

No. Spring interceptors can commit after the method body finishes.

---

## 65. Practice Exercises

### Exercise 1: Pure Bean Validation

Create `CatalogItem` with `price = -10` and call `validator.validate`.

**Question:** Has flush behavior been tested?

**Answer:** No. Only constraints on the in-memory Java object were checked.

### Exercise 2: Managed update

Seed a valid `CatalogItem` and commit, open a new EntityManager, set a negative price, and call `flush`.

**Question:** What does the test prove if it throws Jakarta `ConstraintViolationException` with path `price`?

**Answer:** JPA lifecycle validation was activated during flush of the entity update.

### Exercise 3: SQL CHECK

Use JDBC directly to UPDATE `price` to a negative number.

**Question:** What exception should be checked?

**Answer:** A DB/JDBC constraint failure, not Jakarta Bean Validation. The real schema must have the CHECK constraint.

### Exercise 4: Unvalidated setter

A setter simply assigns the field.

**Question:** Can a negative price exist temporarily on the Java object before flush?

**Answer:** Yes. In-memory Java state can temporarily hold invalid values until validation fires, unless a domain method rejects it eagerly.

### Exercise 5: `persist` and `IDENTITY`

The JPA provider must INSERT early to get the ID.

**Question:** Must `flush()` be the first line to throw a validation failure?

**Answer:** No. It can fail at `persist`; portable tests wrap the entire unit of work.

### Exercise 6: `@PreUpdate`

An entity is loaded, only getters are called, and then `flush` is called.

**Question:** Must pre-update validation run?

**Answer:** No, if there is no dirty persistent update.

### Exercise 7: AUTO flush query

Set a negative price, then execute a JPQL SELECT involving `CatalogItem`.

**Question:** Why can the error surface at `getResultList()`?

**Answer:** Query-triggered auto-flush executes pre-update validation prior to SELECT.

### Exercise 8: COMMIT flush mode query

Set flush mode `COMMIT` and run SELECT.

**Question:** Is SELECT guaranteed to throw Bean Validation?

**Answer:** No. Pending updates may synchronize later at explicit flush or commit.

### Exercise 9: Nested `@Valid`

`OrderRequest` has an empty `AddressRequest.city`.

**Question:** What is needed for the validator to descend into Address?

**Answer:** Cascaded `@Valid` on the nested property plus appropriate constraints on Address.

### Exercise 10: Validation groups

`price` carries only group `OnUpdate`; JPA pre-update does not include `OnUpdate`.

**Question:** Will the constraint definitely run on flush?

**Answer:** No. Configure the active groups explicitly; `Default` does not automatically include custom groups.

### Exercise 11: Validation mode NONE

The entity still has `@DecimalMin`; the DB has CHECK.

**Question:** Can `flush` still fail?

**Answer:** Yes, due to DB CHECK. Do not label it a Bean Validation failure unless the cause is Jakarta Validation.

### Exercise 12: Merging detached entities

A detached entity has a negative price and is merged into a fresh EntityManager.

**Question:** Which instance should be verified?

**Answer:** The managed representation returned by `merge` and the transaction boundary. The detached instance itself never becomes managed.

### Exercise 13: Bulk UPDATE

A JPQL bulk UPDATE sets a negative price.

**Question:** Is per-entity `@DecimalMin` invoked automatically?

**Answer:** No, not via entity update lifecycle. DB CHECK must guard it.

### Exercise 14: Spring `save`

`repository.save` returns normally.

**Question:** Is the entity guaranteed to have passed validation and DB constraints?

**Answer:** Not yet; flush or commit can still fail.

### Exercise 15: Spring `saveAndFlush`

`saveAndFlush` succeeds, then another step or deferred constraint makes commit fail.

**Question:** Should a success email have been sent right after `saveAndFlush`?

**Answer:** No; flush is not durable commit.

### Exercise 16: `@DataJpaTest`

A test rolls back automatically after the method.

**Question:** Does it exercise deferred constraints at real commit?

**Answer:** Not necessarily. Test transaction completion explicitly when needed.

### Exercise 17: Rolled-back state

Flush fails; the heap entity still carries a negative price.

**Question:** Did the DB store the negative price?

**Answer:** You cannot tell from the in-memory object. Roll back and re-read in a fresh context.

### Exercise 18: Counting SQL statements

Validation fails before SQL UPDATE is sent.

**Question:** Is a test asserting 1 mandatory UPDATE statement flawed?

**Answer:** Yes. Java validation can reject changes before SQL is emitted.

### Exercise 19: Two exceptions with the same simple name

`jakarta.validation.ConstraintViolationException` vs `org.hibernate.exception.ConstraintViolationException`.

**Question:** How do they differ?

**Answer:** One comes from Bean Validation; the other wraps database constraint failures via ORM. Always distinguish package and cause.

### Exercise 20: Optimistic locking

Another transaction bumps the row version; the current transaction is both stale and assigns a negative price.

**Question:** Could the test intermittently throw an optimistic lock exception instead of validation?

**Answer:** Yes, depending on check order, provider, and scheduling. Bean Validation tests should isolate concurrency.

### Exercise 21: JPA lifecycle callback

`@PreUpdate` throws `IllegalStateException`.

**Question:** Does that prove Bean Validation is working?

**Answer:** No. That is just a lifecycle callback throwing directly.

### Exercise 22: Database constraint gap

Entity has `@NotNull`, yet production schema allows NULL.

**Question:** Is a green validator unit test sufficient?

**Answer:** No. External JDBC writers can store NULL; add DB NOT NULL and schema tests.

### Exercise 23: Transaction status

Flush throws, yet `getTransaction().isActive()` remains true.

**Question:** Can you reliably commit afterward?

**Answer:** No. The transaction may be rollback-only; roll back instead of continuing.

### Exercise 24: Query streaming

`getResultStream()` uses lazy execution depending on provider.

**Question:** When can validation surface?

**Answer:** At query execution, auto-flush, terminal traversal, or transaction completion depending on provider; use explicit flush to isolate timing when needed.

### Exercise 25: Designing a full test suite

**Task:** Prove `CatalogItem` cannot store a negative price across managed JPA, bulk JPQL, and JDBC.

**Hint:** Write three separate tests: managed update catches Jakarta Bean Validation at flush; bulk JPQL/native UPDATE is rejected by DB CHECK; direct JDBC UPDATE is rejected by DB CHECK. After each failure, roll back and query the DB via a fresh context; never confuse error sources.

---

## 66. Checklist Before Concluding Flush-Time Validation Is Tested

1. Do entity constraints use the proper Jakarta Validation package?
2. Is a compatible Bean Validation implementation on the runtime classpath?
3. Is JPA validation mode `AUTO`, `CALLBACK`, or `NONE`?
4. Have actual active pre-persist/pre-update validation groups been verified?
5. Is the entity part of the persistence unit with proper mappings?
6. Is there an active transaction and joined persistence context?
7. Is the entity managed or detached?
8. For update tests, was the entity seeded and committed beforehand?
9. Is a persistent field genuinely dirty?
10. Does any setter or domain method throw before flush?
11. Does any lifecycle callback throw and obscure the test?
12. Does the `@Id` strategy force INSERT prior to flush?
13. Does the test invoke explicit `em.flush()` at a clear observation boundary?
14. If not flushing explicitly, does the test enclose commit too?
15. Can a query trigger auto-flush and shift the error milestone?
16. Is the flush mode explicitly `AUTO` or `COMMIT` matching the scenario?
17. Does the test distinguish Jakarta Bean Validation from ORM SQL exceptions?
18. Are specific property paths asserted rather than just `RuntimeException`?
19. Have optimistic locking and concurrent-writer interference been isolated?
20. Are DB CHECK/UNIQUE/FK/NOT NULL tested separately?
21. Are real schema migrations and a production-like database used?
22. Are native/bulk paths bypassing entity validation tested too?
23. Is sharing one `EntityManager` across tests avoided?
24. Do tests roll back and close contexts after exceptions?
25. Is committed DB state read from a fresh context or JDBC connection?
26. Are `BigDecimal.equals` pitfalls avoided where scale differs?
27. Are assertions avoiding unsupported ordering of `ConstraintViolation` sets?
28. Are group-specific violations tested under exact configuration?
29. Is pre-remove tested if the app uses validation groups on removal?
30. Is cascaded `@Valid` tested when object graphs require validation?
31. Does the suite watch out for `@DataJpaTest` auto-rollback hiding commit behavior?
32. Are commit failures checked at boundaries outside `@Transactional` service methods?
33. Is `saveAndFlush` distinguished from commit?
34. Is SQL observed to see whether Bean Validation blocked pre-DB or the DB rejected it?
35. Are external side effects withheld on mere flush success?
36. Are production-like provider/cache/ID settings tested when timing matters?
37. Do scenarios run in isolated repeatable transactions/fixtures?
38. Are tests free from `Thread.sleep` or time-sensitive scheduling guesses?
39. Are validation, domain rule, DB integrity, and infrastructure errors kept distinct?
40. Are provider-specific timing assertions documented explicitly?

This checklist is not meant to make every test heavyweight. Its goal is ensuring that when we say **"validation was tested at flush,"** we genuinely observed the JPA lifecycle inside a transaction rather than merely invoking `Validator` or catching an unrelated exception.

## Conclusion

**Testing validation at actual flush time** tests the coordination among Java entity state, the JPA persistence context, Bean Validation integration, transactions, and database constraints.

Key takeaways:

- **`Validator.validate(...)`** proves constraints work on Java objects when called explicitly. It does not prove JPA invokes the validator during flush.
- **`EntityManager.flush()`** is a valuable checkpoint for managed updates or pending inserts because it triggers state synchronization and pre-persist/pre-update Bean Validation. However, INSERT/validation can fire earlier depending on provider/ID generation.
- **`commit()`** still requires dedicated testing because flush can be deferred until commit and certain database constraints check at commit. Flush succeeding does not guarantee transaction success.
- **JPQL/Criteria queries under `AUTO`** can trigger auto-flush, causing validation failures to surface in `getResultList()` or other query calls rather than on setters.
- **Bean Validation failures** and **database constraint failures** are distinct error sources. Verify exception package/cause, property paths, and actual schema instead of asserting generic `RuntimeException`.
- **Bulk JPQL, CriteriaUpdate, and native SQL** do not invoke per-entity Bean Validation automatically, making database constraints essential.
- **Rollback does not revert in-memory Java object state**; re-read via a fresh context/connection to verify committed data.
- In Spring, **`saveAndFlush` does not equal commit**, and `@Transactional` tests often auto-roll back; when verifying transaction completion, control the transaction boundary explicitly.

A reliable test must answer five questions: **"Is the entity managed and dirty? Which constraints/groups fired? Did the error appear at flush, query, or commit? Is it Bean Validation or a database integrity error? And after rollback, what value does the database hold?"**

Answering all five ensures validation testing verifies not just annotation metadata, but the **exact moment JPA actually synchronizes data**, yielding repeatable results aligned with real application transaction behavior.
