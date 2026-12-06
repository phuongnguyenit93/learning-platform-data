# Reproducing Conflicts and Handling Them with Optimistic Locking in JPA

**Integrated Practice — Data Persistence Relational Access ORM JPA**

When two users update the same record concurrently, each may read the exact same initial state and then attempt to write a new state. Without conflict control, the later writer's update can silently overwrite the earlier writer's update. In sales, reservations, document management, or inventory adjustments, this bug can drop valid changes and corrupt data.

**Optimistic locking** in Jakarta Persistence lets us detect such conflicts via a version attribute, typically annotated with `@Version`. The provider checks the previously read version during updates instead of holding a write lock on the row from read time until the user finishes deciding.

This lab builds a versioned `Product` entity, deliberately opens two persistence contexts reading the same row, lets transaction A commit first, and observes transaction B failing due to a stale version. Afterward, we design application/API-level conflict handling, distinguish error reporting from safe retries, and verify via tests that **zero lost updates occur**.

> The goal is not making every write succeed. The goal is preventing a change based on stale data from silently overwriting an already committed change.

---

## 1. Learning Objectives

After completing this lab, you will be able to:

1. Illustrate via a timeline how a **lost update** happens when two sessions edit the same record.
2. Create a JPA entity using `@Version` and explain the version attribute's role.
3. Use two independent `EntityManager` instances to reproduce two stale snapshots.
4. Observe version-predicated SQL updates, affected row counts, and optimistic locking exceptions.
5. Understand that conflict detection can occur at either `flush()` or `commit()`.
6. Roll back, close, and discard a failed persistence context instead of trying to continue with it.
7. Verify committed data using a fresh `EntityManager`.
8. Handle conflicts via either "notify and let the user review" or "retry in a new transaction".
9. Distinguish overlapping concurrent transactions from a stale HTTP form submitted long after loading.
10. State the limits of `@Version` with bulk JPQL, native SQL, unique constraints, and multi-row invariants.

## 2. Business Context

Suppose the system manages a product:

| Attribute | Initial Value |
| --- | --- |
| ID | 100 |
| SKU | `BOOK-JPA` |
| Stock `stock` | 10 |
| Price `price` | 150.000 |
| Version | 0 |

Two staff members open the screen at the same time:

- **A** sees stock=10 and decides to lower it to 8.
- **B** also sees stock=10 and decides to lower it to 9.

If both issue SQL updates predicated solely on `id`, B can overwrite A's result, flipping stock from 8 back to 9 without anyone realizing A's update vanished.

## 3. Lost Update Without Version Control

Timeline:

~~~text
Time             Transaction A          Transaction B
-------------------------------------------------------------
t0               reads stock=10         reads stock=10
t1               computes stock=8       computes stock=9
t2               UPDATE stock=8
t3               COMMIT
t4                                      UPDATE stock=9
t5                                      COMMIT
-------------------------------------------------------------
Final value: 9, A's update was overwritten
~~~

Dangerous SQL without a version predicate:

~~~sql
UPDATE products
SET stock = 8
WHERE id = 100;

UPDATE products
SET stock = 9
WHERE id = 100;
~~~

In many systems, row locks make the second UPDATE wait for the first, yet **waiting does not prove the second value was computed from the latest state**. Database isolation levels and query patterns matter, but never assume an ordinary transaction automatically catches every lost update.

## 4. The Optimistic Locking Idea

Add a `version` column:

~~~text
ID=100, stock=10, version=0

A reads version=0
B reads version=0

A UPDATE ... WHERE id=100 AND version=0
  -> 1 row updated
  -> DB: stock=8, version=1

B UPDATE ... WHERE id=100 AND version=0
  -> 0 rows updated
  -> Provider detects stale version
  -> Optimistic lock conflict
~~~

Illustrative SQL:

~~~sql
UPDATE products
SET stock = ?, version = ?
WHERE id = ? AND version = ?;
~~~

The provider passes the new version in `SET` and the read version in `WHERE`. When zero rows match the old version, the provider detects the conflict.

**Exact SQL syntax, column ordering, and version increments depend on the JPA provider and database dialect.** This SQL is illustrative; you do not hand-write it when using `@Version` properly.

## 5. Optimistic Locking vs. Pessimistic Locking

| Criterion | Optimistic locking | Pessimistic locking |
| --- | --- | --- |
| Core idea | Detect conflicts when syncing/writing | Acquire resource locks prior to modifying |
| JPA | `@Version`, `LockModeType.OPTIMISTIC` | `LockModeType.PESSIMISTIC_WRITE`... |
| At read time | No exclusive row lock held across user think time | May lock/wait depending on mode/DB |
| On conflict | Transaction fails and must be handled | May block on lock, time out, or deadlock |
| Best fit | Read-heavy, infrequent write conflicts | Hot rows needing serialized access |
| Overhead | Version checks, failure/retry handling | Lock contention and waiting |

Even with optimistic locking, SQL UPDATE still takes necessary database-level row locks while executing the statement. "Optimistic" does not mean **zero database locks**; it means the application avoids holding a pessimistic lock across the entire read–think–write cycle.

## 6. Lab Architecture

We will use:

~~~text
EntityManagerFactory
      |
      +----- EntityManager A ----- Persistence context A
      |                             |
      |                             +--> Product version=0
      |
      +----- EntityManager B ----- Persistence context B
                                    |
                                    +--> Product version=0

                           Database
                              |
                       products table
~~~

Both `EntityManager` instances must be **independent**. Looking up the same Product twice in the **same** persistence context returns the identical managed Java instance rather than creating two separate stale snapshots.

## 7. Required Technologies

This lab uses:

- Java 17 or a version compatible with your active stack.
- Jakarta Persistence API (`jakarta.persistence.*`).
- A JPA provider such as Hibernate ORM.
- A relational database such as H2 for quick local labs or PostgreSQL for production-like testing.
- JUnit 5 for integration tests.

Sample Maven dependencies **when the project already manages versions via a BOM/`dependencyManagement`**:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.hibernate.orm</groupId>
        <artifactId>hibernate-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Without a BOM/`dependencyManagement`, declare **project-approved compatible versions** explicitly. The snippet above illustrates the dependency group rather than a standalone complete `pom.xml`.

The JPA provider dependency typically pulls in the matching Jakarta Persistence API; declare the API directly if required by your project structure. Never mix legacy `javax.persistence` with Jakarta's `jakarta.persistence`.

## 8. Sample Directory Layout

~~~text
src/
  main/
    java/com/example/lab/Product.java
    resources/META-INF/persistence.xml
  test/
    java/com/example/lab/OptimisticLockingLabTest.java
~~~

Package names, persistence unit names, and database URLs can match your project. The aim is an isolated runnable lab unit without touching live business services.

## 9. `Product` Entity with `@Version`

~~~java
package com.example.lab;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private int stock;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {
    }

    public Product(
            String sku,
            int stock,
            BigDecimal price) {
        if (sku == null || sku.isBlank()
                || stock < 0 || price == null
                || price.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid Product data");
        }
        this.sku = sku;
        this.stock = stock;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getStock() {
        return stock;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Long getVersion() {
        return version;
    }

    public void changeStock(int newStock) {
        if (newStock < 0) {
            throw new IllegalArgumentException(
                "Stock must not be negative");
        }
        this.stock = newStock;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null
                || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid price");
        }
        this.price = newPrice;
    }

    public void reserve(int units) {
        if (units <= 0 || units > stock) {
            throw new IllegalArgumentException(
                "Insufficient stock");
        }
        stock -= units;
    }
}
~~~

### Key Points

- Let the provider manage `@Version`; **never add a public setter** for version.
- `Long` works well as a general-purpose numeric version counter. JPA also supports other version types per specification/provider.
- Never use `stock` as the version: that is business data, not a concurrency token.
- `reserve()` enforces the domain invariant. Optimistic locking protects concurrent updates, but does not replace checking non-negative stock.
- With `GenerationType.IDENTITY`, inserts may execute early to obtain IDs; that does not change optimistic locking behavior on UPDATEs.

## 10. `persistence.xml` for the Lab

File `src/main/resources/META-INF/persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">

    <persistence-unit name="optimistic-lock-lab"
                      transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.lab.Product</class>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.h2.Driver"/>
            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:h2:mem:locking_lab;DB_CLOSE_DELAY=-1"/>
            <property
                name="jakarta.persistence.jdbc.user"
                value="sa"/>
            <property
                name="jakarta.persistence.jdbc.password"
                value=""/>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
            <property
                name="hibernate.show_sql"
                value="true"/>
            <property
                name="hibernate.format_sql"
                value="true"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

### Schema Generation Warning

`drop-and-create` **drops and recreates the schema** each time the persistence unit initializes. Use it only in isolated lab databases; **never copy this setting to production** or any database holding persistent data.

Every test suite should manage schemas and fixtures cleanly. When targeting PostgreSQL, update the JDBC driver/URL and use proper migration/test schemas.

## 11. Initializing `EntityManagerFactory`

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "optimistic-lock-lab");

try {
    EntityManager em = emf.createEntityManager();
    try {
        // Perform lab queries and updates here.
    } finally {
        em.close();
    }
} finally {
    emf.close();
}
~~~

**EntityManagerFactory** is relatively expensive to initialize and can be shared for the application lifecycle. **EntityManager** owns one persistence context and must never be shared across threads arbitrarily. This lab opens two separate EntityManagers to simulate two concurrent sessions.

## 12. Seeding Initial Data

~~~java
static Long seedProduct(EntityManagerFactory emf) {
    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Product product = new Product(
            "BOOK-JPA",
            10,
            new BigDecimal("150000.00")
        );

        em.persist(product);
        em.getTransaction().commit();

        return product.getId();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

After commit:

~~~text
Product
  id      = generated by database
  sku     = BOOK-JPA
  stock   = 10
  price   = 150000.00
  version = initial provider-managed value
~~~

In Hibernate with numeric versions, the initial value is typically 0, yet tests should not hard-code that value if aiming for portable JPA. Read and store the **actual initial version**.

## 13. Why Use Two `EntityManager` Instances?

Inside a single context:

~~~java
Product p1 = em.find(Product.class, id);
Product p2 = em.find(Product.class, id);

assert p1 == p2;
~~~

Normally both variables reference **the same** managed instance. Mutating `p1` shows up immediately on `p2` in Java memory.

Across two contexts:

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

Product a = emA.find(Product.class, id);
Product b = emB.find(Product.class, id);

// a and b are two independent Java instances.
~~~

Each EntityManager holds its own snapshot of state and version from load time, mirroring two separate HTTP requests or service instances in production.

## 14. Basic Reproduction Scenario

Steps:

~~~text
1. Seed Product(stock=10, version=v0), commit.
2. EM-A reads Product -> A sees v0.
3. EM-B reads Product -> B sees v0.
4. TX-A begins, A.changeStock(8).
5. TX-A flushes/commits -> DB has stock=8, version=v1.
6. TX-B begins, B.changeStock(9).
7. TX-B flushes/commits -> version v0 no longer matches.
8. B hits optimistic conflict; roll back and discard failed context.
9. Fresh EM-C reads DB -> stock=8, version=v1.
~~~

Here both contexts read the same version before A commits; write transactions run sequentially so the test isolates **stale version checking**. This is already a genuine optimistic conflict without requiring multi-threaded race timing.

## 15. First Experiment: Both A and B Read the Same Version

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    Product a = emA.find(Product.class, productId);
    Product b = emB.find(Product.class, productId);

    System.out.println(a.getStock()); // 10
    System.out.println(b.getStock()); // 10

    System.out.println(a.getVersion());
    System.out.println(b.getVersion());
} finally {
    emA.close();
    emB.close();
}
~~~

Expectation: both objects read stock 10 and identical versions before either updates and commits.

**No conflict exists yet** at this point. Conflicts arise only when both attempt writes based on the stale version.

## 16. Executing Transaction A

Suppose `a` and `b` were loaded via two EntityManagers as above, and **both EntityManagers remain open**.

~~~java
EntityTransaction txA = emA.getTransaction();

txA.begin();
a.changeStock(8);

emA.flush();
txA.commit();
~~~

On supporting providers after a successful commit:

~~~text
DB: stock=8, version=v1
A:  stock=8, version=v1
B:  stock=10, version=v0 (stale)
~~~

### Why Does B Still Hold stock=10?

Persistence context B materialized Product before A updated it. JPA **never automatically updates managed objects inside other EntityManagers** when another transaction commits elsewhere.

There is no automatic "live cross-context synchronization" simply because EntityManagers share an `EntityManagerFactory`.

## 17. Executing Transaction B with the Stale Version

~~~java
EntityTransaction txB = emB.getTransaction();

try {
    txB.begin();
    b.changeStock(9);
    emB.flush();
    txB.commit();

    // With stale data and working @Version,
    // execution must never reach this success path.
} catch (RuntimeException ex) {
    if (txB.isActive()) {
        txB.rollback();
    }
    throw ex;
}
~~~

Here B still carries version `v0` while the DB already holds `v1`. When the provider issues an UPDATE predicated on version, B cannot overwrite the row as if A never happened.

### Where Can the Exception Occur?

JPA may detect the failure at:

- `emB.flush()`;
- `txB.commit()` when flushing is deferred;
- or inside the transaction manager, wrapped in another exception.

Therefore tests should wrap **both flush and commit** and inspect the cause chain if needed.

## 18. Illustrative SQL After Each Write

Assume actual ID is 100 and initial numeric version is 0.

**A:**

~~~sql
UPDATE products
SET stock = 8, version = 1
WHERE id = 100 AND version = 0;
-- 1 row affected
~~~

**B:**

~~~sql
UPDATE products
SET stock = 9, version = 1
WHERE id = 100 AND version = 0;
-- 0 rows affected
~~~

The JPA provider notices the affected row count mismatch and raises an optimistic lock conflict per its implementation.

Some providers include unchanged mapped columns in the SET clause by default; others use dynamic updates. Never assert exact raw SQL column lists/ordering/aliases when your test only verifies concurrency semantics.

## 19. Common Exceptions

In Jakarta Persistence:

~~~java
jakarta.persistence.OptimisticLockException
~~~

With resource-local transactions, you may catch `OptimisticLockException` directly at `flush()` or wrapped inside an exception at `commit()`.

In Spring, exception translation and transaction management may convert or wrap it into types like `ObjectOptimisticLockingFailureException` or `JpaOptimisticLockingFailureException` depending on integration and version.

### Never Assert Exception Messages Alone

Exception messages are not stable API contracts and vary across:

- Provider/dialect.
- Entity name.
- Hibernate version.
- JDBC driver.
- Localization.

Tests should assert **exception type/cause semantics** and resulting database state, never verbatim error messages.

## 20. JUnit 5 Test Harness

Configure tests using the same persistence unit while keeping each test fixture clean.

~~~java
package com.example.lab;

import jakarta.persistence.*;
import org.junit.jupiter.api.*;
import java.math.BigDecimal;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class OptimisticLockingLabTest {

    static EntityManagerFactory emf;
    Long productId;

    @BeforeAll
    static void openFactory() {
        emf = Persistence.createEntityManagerFactory(
            "optimistic-lock-lab");
    }

    @BeforeEach
    void prepare() {
        EntityManager em = emf.createEntityManager();
        try {
            em.getTransaction().begin();
            em.createQuery(
                "DELETE FROM Product p")
              .executeUpdate();
            em.getTransaction().commit();
        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
            throw ex;
        } finally {
            em.close();
        }

        productId = seedProduct(emf);
    }

    @AfterAll
    static void closeFactory() {
        if (emf != null) {
            emf.close();
        }
    }

    // seedProduct and test methods below.
}
~~~

### Notes

- When deleting the full table during setup, **never run these tests in parallel against the same H2 database**.
- This class uses a shared static factory for simplicity; production suites can isolate per-test databases or schemas.
- Delete tables **only in test databases**. Never run table-wipe cleanup against databases containing real data.
- IDENTITY sequences might not reset after DELETE; tests must use the returned `productId` instead of hard-coding ID=100.

## 21. `seedProduct` Helper for JUnit

Add inside the test class:

~~~java
static Long seedProduct(EntityManagerFactory emf) {
    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Product p = new Product(
            "BOOK-JPA-" + UUID.randomUUID(),
            10,
            new BigDecimal("150000.00")
        );
        em.persist(p);

        em.getTransaction().commit();
        return p.getId();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

Using a random SKU per fixture avoids unexpected unique key collisions. The lab makes no assumptions about IDENTITY starting at any fixed number.

## 22. Helper to Detect `OptimisticLockException` in the Cause Chain

~~~java
static boolean hasOptimisticLockCause(Throwable error) {
    Throwable current = error;

    while (current != null) {
        if (current instanceof OptimisticLockException) {
            return true;
        }
        current = current.getCause();
    }
    return false;
}
~~~

Useful in raw JPA resource-local transactions where commit errors may wrap the underlying exception.

In Spring applications, also check Spring-translated concurrency exceptions matching your stack. Never treat every `RuntimeException` thrown on `commit()` as an optimistic conflict.

## 23. Integration Test Reproducing the Conflict

Core test example:

~~~java
@Test
void secondWriterMustNotOverwriteFirstWriter() {
    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    try {
        // Both contexts read before any write.
        Product a = emA.find(
            Product.class, productId);
        Product b = emB.find(
            Product.class, productId);

        assertEquals(10, a.getStock());
        assertEquals(10, b.getStock());

        Long initialVersion = a.getVersion();
        assertEquals(initialVersion, b.getVersion());

        // Writer A commits.
        emA.getTransaction().begin();
        a.changeStock(8);
        emA.flush();
        emA.getTransaction().commit();

        // Writer B still holds the stale version.
        emB.getTransaction().begin();
        b.changeStock(9);

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            () -> {
                emB.flush();
                emB.getTransaction().commit();
            }
        );

        assertTrue(
            hasOptimisticLockCause(failure),
            "Expected optimistic version conflict"
        );

        if (emB.getTransaction().isActive()) {
            emB.getTransaction().rollback();
        }

        // Open a fresh context to verify actual persisted data.
        EntityManager verifier =
            emf.createEntityManager();
        try {
            Product current = verifier.find(
                Product.class, productId);
            assertEquals(8, current.getStock());
            assertNotEquals(
                initialVersion,
                current.getVersion()
            );
        } finally {
            verifier.close();
        }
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
}
~~~

### What Does This Test Prove?

1. Both persistence contexts initially read the same version.
2. A writes and commits successfully.
3. B attempts to write using the stale version and fails.
4. B rolls back if still active.
5. Final database state holds A's update, never overwritten by B.

### Why Wrap Both `flush` and `commit` Inside `assertThrows`?

Because providers may defer SQL execution until commit. A test checking only `emB.flush()` could miss commit-time errors under another flush configuration.

### Caution About Isolation Levels

This test deliberately starts transaction B **after A commits**, while entity B was loaded beforehand. That isolates stale version checking with minimal interference from snapshot/serialization behavior under stricter isolation levels.

## 24. If Your Test Still Shows No Conflict

Things to check:

- Missing `@Version` on the entity or unmapped column.
- The update does not actually change a persistent field.
- Both references came from the same context rather than two independent EntityManagers.
- B accidentally called `refresh()` or reloaded after A committed.
- Code manually set a new version on B.
- The test used bulk DML or native SQL rather than a managed entity update.
- Transaction B never actually began or committed.
- Table schema lacks the version column or metadata mismatches.
- L2 caching or test setup altered the code path.

**Never sprinkle `Thread.sleep()` hoping to provoke a race.** The scenario above triggers conflicts deterministically by controlling load and commit order.

## 25. Verifying SQL via Logging

Hibernate can log SQL via provider properties and loggers:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
~~~

Expect an UPDATE with a version predicate similar to:

~~~sql
UPDATE products
SET stock=?, price=?, sku=?, version=?
WHERE id=? AND version=?;
~~~

This is illustrative; Hibernate may choose different column lists or formatting. With standard JPA, you never hand-write this UPDATE statement.

### Bind Parameters

With bind parameter logging enabled in test environments, you can observe both the old version and new version values. Never log raw SQL parameters containing PII or secrets in production without proper data governance.

## 26. Role of the Affected Row Count

Visualize:

~~~text
First UPDATE:
  WHERE id=100 AND version=0
  affected rows = 1

Second UPDATE:
  WHERE id=100 AND version=0
  affected rows = 0
~~~

Providers rely on expected affected row counts to detect optimistic conflicts. Applications **should not manually read JDBC update counts for managed entity updates**—the JPA provider enforces version semantics per your mapping.

When writing custom bulk/native SQL updates, developers must explicitly write version predicates and check affected row counts to preserve the concurrency contract.

## 27. Flush Is Not Commit

A common misconception:

> "A's `flush()` succeeded, so A's write is permanent and B must fail."

Not quite. `flush()` synchronizes pending SQL to the database **inside the active transaction**, yet A can still roll back.

Example:

~~~text
TX A:
  UPDATE with version check
  flush succeeds
  rollback

TX B:
  behavior depends on transaction isolation/locks
  and A's eventual commit/rollback outcome
~~~

In tests, always **commit A** before executing B's stale update to achieve deterministic verification.

## 28. Always Roll Back and Discard the Failed Context After Conflict

When a version error occurs:

~~~java
try {
    tx.begin();
    // Load + modify + flush/commit
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Never continue like this:

~~~java
catch (OptimisticLockException ex) {
    em.refresh(product);
    em.flush();
    tx.commit();
}
~~~

on a transaction that has already faulted. Per JPA transaction semantics, an optimistic locking failure may mark the transaction rollback-only; the persistence context is not guaranteed to remain healthy for continued writes.

**To retry, open a fresh transaction and persistence context, reload current data, and revalidate business rules.**

## 29. Why Shouldn't You Reuse the Stale Object?

Product B still holds:

~~~text
stock=9
version=v0
~~~

After the DB transitioned to:

~~~text
stock=8
version=v1
~~~

Object B is no longer a valid snapshot to keep modifying as if nothing happened. Unconditionally passing `b` to `merge(b)` in a fresh context can either overwrite newer fields with stale user input or fail again on stale version depending on provider semantics.

### Proper Handling

- Reload current state from the database.
- Determine **which intent** the user wants to keep.
- Re-evaluate invariants and authorization.
- Apply a meaningful domain command onto current state.
- Commit in a fresh transaction guarded by `@Version`.

Never "win" a conflict by stripping the version check.

## 30. Experiment Summary

| Checkpoint | Stock | Version | Notes |
| --- | ---: | --- | --- |
| After seed | 10 | v0 | Initial data |
| A and B both read | 10 | v0 | Two independent contexts |
| A commits | 8 | v1 | A succeeds |
| B attempts commit | 9 (stale object only) | v0 | B conflicts |
| DB verified after B fails | 8 | v1 | Not overwritten by B |

That is the core value of optimistic locking: **detect conflicts, protect committed updates, and let the application decide how to respond**.

## 31. Two Approaches to Handling Conflicts

When B hits a stale version, applications commonly pick one of two paths:

**Approach A — report the conflict to the user**:

~~~text
User B wants to set stock=9
  -> Conflict
  -> Show current data stock=8
  -> User reviews and decides
  -> Submit fresh command with new version
~~~

**Approach B — automatically retry a safely repeatable command**:

~~~text
Command: reserve 1 unit
  -> Load stock=10, version=v0
  -> Concurrent writer commits stock=8, v1
  -> Conflict
  -> Roll back, open new transaction
  -> Reload stock=8, version=v1
  -> Reapply "reserve 1 unit"
  -> stock=7, commit if still sufficient
~~~

These two approaches are not arbitrarily interchangeable. In particular, **"set stock = 9"** and **"reserve 1 unit"** carry completely different business semantics.

## 32. When Must You Return a Conflict Instead of Auto-Retrying?

Prefer letting the user resolve conflicts when:

- Users edit a multi-field form.
- The new value was chosen after visually inspecting the old state.
- Two editors modify overlapping document/contract contents.
- Users need to compare and merge changes.
- Retrying would break the guarantee "save exactly what I reviewed".
- Actions trigger external side effects that cannot safely repeat.

Example:

~~~text
User A: changes price = 140000
User B: edits description on a previously opened form
~~~

If the server retries by blindly copying B's entire stale entity/form onto the latest record, A's price update could be silently overwritten even though B never touched price.

**Never resolve a conflict in a way that reintroduces lost updates.**

## 33. When Can Retries Make Sense?

Retries are generally reasonable for explicit commands that can be recomputed cleanly against fresh state:

- "Decrement stock by 1 unit" if sufficient stock remains.
- "Increment usage counter by 1" when free of unguarded external side effects.
- "Add a tag to a set" with duplicate/idempotency checks.
- "Confirm an action" permitted by domain rules and idempotency keys.

Never retry blindly when:

- The command specifies an **absolute value** computed off old state.
- The newer state invalidates a domain invariant.
- External payments, emails, or messages already fired.
- The prior transaction's commit outcome is uncertain.
- Contention is so severe that retries trigger a retry storm.

**Every retry must reload state and re-evaluate domain rules**, never simply re-run `flush()`.

## 34. Example of a Meaningful Command: `ReserveStock`

Instead of:

~~~java
product.changeStock(9);
~~~

model the business intent explicitly:

~~~java
product.reserve(1);
~~~

Our entity's `reserve()` method already checks:

~~~java
public void reserve(int units) {
    if (units <= 0 || units > stock) {
        throw new IllegalArgumentException(
            "Insufficient stock");
    }
    stock -= units;
}
~~~

On retry, `reserve(1)` executes against the **freshly loaded stock**, never resetting stock blindly to an old screen value.

### Optimistic Locking and Domain Invariants Complement Each Other

Optimistic locking catches stale snapshots; `reserve()` enforces remaining inventory. If A reserved 8 units leaving only 2, B attempting to reserve 5 units must **fail with insufficient stock**—never commit negative inventory.

## 35. The Application Layer Owns Rollback and Retry

A service must never catch a conflict inside the same transaction and keep going:

~~~java
@Transactional
public void reserve(Long productId, int units) {
    try {
        Product product =
            em.find(Product.class, productId);
        product.reserve(units);
        em.flush();
    } catch (OptimisticLockException ex) {
        // Wrong to keep using this same transaction
        // and assume it can recover and commit.
    }
}
~~~

After a failure, the transaction may be marked rollback-only. Moreover, in Spring, the exception often surfaces when the transaction interceptor commits **after the method returns**, completely bypassing a `try/catch` inside the method.

### Proper Boundary

~~~text
Outer retry coordinator (holds no stale transaction)
    |
    +--> Attempt 1: new transaction
    |       load -> reserve -> flush -> commit
    |       conflict -> rollback
    |
    +--> Attempt 2: new transaction
            reload -> reserve -> flush -> commit
~~~

The retry loop sits **outside each attempt's transaction boundary**.

## 36. Spring `TransactionTemplate`: Retrying in Fresh Transactions

Example service using Spring transaction infrastructure and a container-managed `EntityManager`:

~~~java
@Service
public class StockReservationService {

    private final TransactionTemplate transactionTemplate;

    @PersistenceContext
    private EntityManager em;

    public StockReservationService(
            PlatformTransactionManager manager) {
        this.transactionTemplate =
            new TransactionTemplate(manager);
        this.transactionTemplate.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    public int reserveWithRetry(
            Long productId, int units) {
        if (units <= 0) {
            throw new IllegalArgumentException(
                "units must be positive");
        }

        RuntimeException lastConflict = null;
        final int maxAttempts = 3;

        for (int attempt = 1;
                attempt <= maxAttempts;
                attempt++) {
            try {
                Integer remaining =
                    transactionTemplate.execute(status -> {
                        Product product = em.find(
                            Product.class, productId);

                        if (product == null) {
                            throw new ProductNotFound(productId);
                        }

                        product.reserve(units);
                        em.flush();

                        return product.getStock();
                    });

                return Objects.requireNonNull(
                    remaining,
                    "Missing transaction result");

            } catch (RuntimeException ex) {
                if (!isOptimisticConflict(ex)) {
                    throw ex;
                }

                lastConflict = ex;
                // Next iteration starts a brand-new transaction.
            }
        }

        throw new StockConflict(
            "Unable to reserve stock after repeated conflicts",
            lastConflict
        );
    }

    private static boolean isOptimisticConflict(
            Throwable error) {
        for (Throwable current = error;
                current != null;
                current = current.getCause()) {
            if (current instanceof OptimisticLockException
                    || current instanceof
                    ObjectOptimisticLockingFailureException) {
                return true;
            }
        }
        return false;
    }
}
~~~

`ProductNotFound` and `StockConflict` are application-defined exceptions. Add imports for Spring `@Service`, `PlatformTransactionManager`, `TransactionTemplate`, `TransactionDefinition`, `ObjectOptimisticLockingFailureException`, Jakarta `@PersistenceContext`/`EntityManager`/`OptimisticLockException`, and `java.util.Objects`.

### Why This Design Works

- Each attempt runs in a fresh transaction via `REQUIRES_NEW`.
- When an attempt throws, `TransactionTemplate` lets the transaction manager roll back cleanly.
- The retry coordinator catches exceptions **outside** the attempt, including commit-time failures.
- Each attempt reloads `Product` and calls `reserve(units)` against **current state**.
- `em.flush()` surfaces conflicts early within the attempt while `TransactionTemplate` still manages commit.
- Only optimistic conflicts trigger retries; insufficient stock or missing product fails immediately.
- `maxAttempts` caps iterations to prevent infinite loops.

### Environment Constraints

This code assumes a properly configured JPA `PlatformTransactionManager`. If an outer caller already holds an active transaction, `REQUIRES_NEW` suspends it where supported; understand propagation and connection pool implications in your stack. Never abuse this pattern to bypass atomicity across a larger business transaction that must succeed or fail as one unit.

## 37. Retry Does Not Guarantee Success

Suppose initial stock is 10:

~~~text
A reserves 8 -> stock 2, commits
B reserves 5 -> conflict
B reloads stock 2
B reserves 5 -> business failure
~~~

This is the **correct** outcome. Optimistic locking guards the DB write while the domain method rejects exceeding available inventory. Never turn an "insufficient stock" business failure into an infinite retry loop.

When many workers constantly hammer the same row, conflict rates rise and throughput collapses. At that point, evaluate inventory allocation models, atomic conditional SQL, command queueing, or pessimistic locking.

## 38. Backoff and Preventing Retry Storms

In the example above, three attempts execute immediately for clarity. In production, consider:

- Capped exponential backoff.
- Jitter so colliding workers spread out retries.
- Overall use-case deadline.
- Metrics on conflict and retry rates.
- Rate/concurrency caps.
- Idempotency keys when callers may resend over HTTP/network.

Never use `Thread.sleep()` as a "locking mechanism" or to fake reliable concurrency tests. Backoff is load-shedding—not a substitute for version checks.

## 39. REST APIs: Conflicts Don't Only Happen Inside One Transaction

A classic web application bug:

~~~text
09:00 User A GETs Product(id=100, version=5)
09:01 User B edits Product -> version=6, commits
09:20 User A POSTs stale form (price, stock...)
      Server loads latest Product version=6
      Server applies A's form values
      Commits -> version=7, zero automatic conflict detected
~~~

Why couldn't `@Version` catch this automatically?

Because A's POST transaction only starts at 09:20 and **reads the already bumped version 6**. If the service ignores the `version=5` A originally loaded on GET, JPA sees only "POST transaction read version 6 and updated version 6"—no stale managed entity existed inside that transaction.

### Conclusion

To catch **stale HTTP forms across separate requests**, APIs must accept and verify **`expectedVersion` from read time** or enforce conditional HTTP headers such as `ETag`/`If-Match`.

## 40. Returning Version in Response DTOs

Response DTO on GET:

~~~java
public record ProductView(
    Long id,
    String sku,
    int stock,
    BigDecimal price,
    Long version
) {}
~~~

Example JSON:

~~~json
{
  "id": 100,
  "sku": "BOOK-JPA",
  "stock": 10,
  "price": 150000.00,
  "version": 5
}
~~~

When submitting an update command, the client sends back the version it saw:

~~~json
{
  "newPrice": 145000.00,
  "expectedVersion": 5
}
~~~

Version is a **concurrency token**, not an authentication or authorization token. Knowing the version never grants a client permission to edit a Product; the server must still enforce authorization and tenant scope.

## 41. Verifying `expectedVersion` in the Service

~~~java
@Transactional
public ProductView changePrice(
        Long productId,
        BigDecimal newPrice,
        Long expectedVersion) {

    if (expectedVersion == null) {
        throw new MissingVersionPrecondition();
    }

    Product product = em.find(
        Product.class, productId);

    if (product == null) {
        throw new ProductNotFound(productId);
    }

    authorization.requireCanEdit(product);

    if (!Objects.equals(
            product.getVersion(), expectedVersion)) {
        throw new StaleProductEdit(
            "Product has changed since you opened the form");
    }

    product.changePrice(newPrice);
    em.flush();

    return new ProductView(
        product.getId(),
        product.getSku(),
        product.getStock(),
        product.getPrice(),
        product.getVersion()
    );
}
~~~

The exceptions and `authorization` represent application components. Running through a Spring transactional proxy uses the container-bound `EntityManager`; do not manually open or close it.

### Why Keep `@Version` Even After Checking `expectedVersion`?

Because two requests can still pass the precheck simultaneously right before writing:

~~~text
TX A reads version=6, expected=6 -> precheck passes
TX B reads version=6, expected=6 -> precheck passes
TX A commits -> version=7
TX B flushes -> optimistic conflict
~~~

The `expectedVersion` precheck guards **the gap between HTTP GET and PUT/PATCH**; `@Version` guards **concurrent races inside the update transactions**.

## 42. `ETag` and `If-Match`

HTTP can express resource versions via a **strong ETag**:

~~~http
GET /products/100

HTTP/1.1 200 OK
ETag: "product-100-v5"
Content-Type: application/json

{"id":100,"stock":10,"version":5}
~~~

Client update:

~~~http
PATCH /products/100
If-Match: "product-100-v5"
Content-Type: application/json

{"price":145000.00}
~~~

The server verifies the token matches the current representation version per protocol. On mismatch:

~~~http
HTTP/1.1 412 Precondition Failed
~~~

### Avoid Ad-Hoc ETag Formatting

A strong ETag must match HTTP representation semantics—especially if distinct representations (field projections, content negotiation, compression, localization) yield different bytes. Entity version is a solid building block when token generation stays consistent.

### `409`, `412`, and `428`

- **412 Precondition Failed:** HTTP `If-Match` precondition failed.
- **428 Precondition Required:** API requires conditional requests yet client omitted the precondition header, if enforced by server policy.
- **409 Conflict:** application-level business/concurrency conflict, such as optimistic conflict on commands not using `If-Match`.

Nothing mandates mapping every `OptimisticLockException` to the exact same HTTP status code across all APIs.

## 43. What Should Users See on a Conflict?

A helpful UI can show:

~~~text
You edited version 5.
A newer version (6) was already saved.

Current price:   140.000
Your price:      145.000

Options:
  - Review and reapply your change onto current data
  - Discard changes
  - Reload
~~~

Never silently re-submit the entire old form and overwrite every field.

### Can Fields Ever Be Auto-Merged?

Sometimes independent fields can merge per explicit policy, provided you:

- Know exactly which fields the user altered.
- Know both current and prior states.
- Re-evaluate business invariants.
- Keep authorization and version checks enforced.
- Handle conflicts on shared fields or complex associations.

"Last write wins" can be an intentional domain choice for low-stakes data, but make it explicit rather than accidental from omitting optimistic locking.

## 44. PATCH vs. PUT and Full-Entity Merging

Suppose User A wants to change only price. If a controller binds a full `Product` entity from request JSON:

~~~java
@PutMapping("/products/{id}")
public void update(
        @RequestBody Product product) {
    em.merge(product);
}
~~~

beyond over-posting and authorization hazards, a detached entity from the client can carry stale values across every untouched field.

### Better Approach

Use an intent-focused command DTO:

~~~java
public record ChangePriceCommand(
    BigDecimal newPrice,
    Long expectedVersion
) {}
~~~

The service mutates only what the command owns:

~~~java
product.changePrice(command.newPrice());
~~~

while enforcing authorization, version checks, and domain validation.

### PATCH Does Not Eliminate Conflicts by Itself

If two PATCH calls update `price`, `@Version` is still vital. Even when two PATCH calls edit different fields, entity-level versioning deliberately detects a conflict to guard cross-field aggregate invariants.

## 45. Conflicts Are Entity-Level by Default, Not Field-Level

Suppose Product is at version=4:

~~~text
TX A: changePrice(140000)
TX B: changeStock(8)
~~~

Both transactions touch **different fields**, yet if both read version=4 before writing, the second writer will still conflict when using `@Version` on `Product`.

### Why?

The version guards **entity identity**, not per-column versioning. This intentionally protects invariants spanning multiple fields.

### Should You Drop Versioning So Both Writes Succeed?

Not automatically. Ask first:

- Are price and stock truly independent within the business aggregate?
- Should they be split into separate models/entities along clear aggregate boundaries?
- Is application-level merging safe after re-checking fresh state?
- Is an atomic column-specific SQL update with explicit versioning warranted?

Never enable Hibernate's dynamic update assuming it magically turns `@Version` into field-level optimistic locking. Evaluate provider behavior against your concurrency contract.

## 46. When Does `@Version` Increment?

Normally, when a managed entity undergoes persistent state changes requiring a SQL update, the provider increments the version during flush.

~~~java
Product product = em.find(Product.class, id);
Long before = product.getVersion();

product.changePrice(new BigDecimal("199000.00"));

em.flush();
Long after = product.getVersion();
~~~

With a numeric `@Version` and an executed update, `after` normally differs from `before`.

### Assumptions to Avoid

- Calling any setter always bumps version.
- Reading an entity bumps version.
- Every provider starts versions at 0.
- Every association/collection change bumps parent version identically.
- Version updates instantaneously on the Java setter line before flush.

Consult provider documentation for complex mappings and verify version behavior via integration tests whenever it is part of a contract.

## 47. `@Version` vs. `LockModeType.OPTIMISTIC`

Declaring:

~~~java
@Version
private Long version;
~~~

enables optimistic versioning on the entity.

When a transaction reads a managed entity and requires optimistic validation even without modifying it directly, JPA also provides:

~~~java
Product product = em.find(
    Product.class,
    id,
    LockModeType.OPTIMISTIC
);
~~~

or:

~~~java
em.lock(product, LockModeType.OPTIMISTIC);
~~~

### When Is This Useful?

When a transaction reads `Product` to justify updating a **different entity** and wants optimistic proof that `Product` remained unchanged before commit.

### Important Distinctions

`OPTIMISTIC` does not necessarily increment the version; it instructs the provider to verify optimistic consistency per JPA semantics. Exactly when and with what SQL the provider performs the check varies.

Never call `em.lock()` on a detached entity or outside an active transaction when the lock mode requires one. Invalid versions trigger appropriate persistence exceptions.

## 48. `OPTIMISTIC_FORCE_INCREMENT`

In some workflows, an operation semantically mutates an aggregate even without altering any scalar property on the root entity itself.

~~~java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

or:

~~~java
em.lock(
    product,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

### Intent

Instructs the provider to increment the entity's version per lock-mode semantics even if no scalar Product column changed.

### When to Consider It

When an aggregate root's version represents concurrency over child entity mutations that leave root columns untouched—and your concurrency contract demands aggregate-wide conflict detection.

### Cautions

- Requires an active transaction.
- Bumping versions increases conflict rates.
- Increment timing (flush vs. commit) depends on provider.
- Never slap it onto read endpoints "just in case".

## 49. Don't Confuse `OPTIMISTIC` with `PESSIMISTIC_WRITE`

~~~java
Product product = em.find(
    Product.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

On supported databases, providers acquire row locks akin to `SELECT ... FOR UPDATE`.

### Key Difference

Pessimistic write locks make competing transactions **wait** prior to updating. Optimistic locks **detect** conflicts via stale versions when flushing/committing.

### Trade-Offs

- Pessimistic: lock contention, lock timeouts/deadlocks, tied-up connections/transactions.
- Optimistic: elevated conflict/retry rates on ultra-hot rows.

Systems frequently combine strategies per operation; no single lock strategy wins every workload.

## 50. `@Version` Does Not Replace a `UNIQUE` Constraint

Two transactions concurrently insert a brand-new `Product` with the same SKU:

~~~text
TX A: INSERT sku=BOOK-123
TX B: INSERT sku=BOOK-123
~~~

Neither reads a shared existing row version, so `@Version` on newly instantiated entities **cannot prevent duplicate SKUs**.

A database constraint:

~~~sql
UNIQUE (sku)
~~~

remains essential to enforce unique business keys at the data layer.

### In Tests

Issue two concurrent inserts with identical SKUs and verify that the database unique constraint rejects one.

Do not classify every constraint violation as `OptimisticLockException`; they represent distinct concurrency and integrity failures.

## 51. `@Version` Does Not Automatically Guard Multi-Row Invariants

Example:

> "At least one doctor must always remain on call for the shift."

Two transactions:

~~~text
TX A reads: B is on call
TX B reads: A is on call
TX A takes A off call, commits
TX B takes B off call, commits
=> zero doctors on call
~~~

Each transaction updates a **different row**, so per-row `@Version` passes cleanly without conflicting. This is **write skew** under snapshot/non-serializable isolation.

### Remedies to Evaluate

- Model a shared versioned aggregate/shift row updated whenever any member changes.
- Enforce atomic database constraints where expressible.
- Take a pessimistic lock on a shared coordinator row.
- Use `SERIALIZABLE` isolation with serialization-failure retry handling.
- Enforce a domain-appropriate serialization protocol.

Optimistic locking is one tool—never blind proof that multi-row invariants hold.

## 52. Bulk JPQL UPDATEs Can Bypass `@Version`

Example:

~~~java
int affected = em.createQuery(
        "UPDATE Product p " +
        "SET p.stock = p.stock - :units " +
        "WHERE p.id = :id")
    .setParameter("units", 1)
    .setParameter("id", productId)
    .executeUpdate();
~~~

Bulk JPQL DML **bypasses managed entity optimistic version checking and lifecycle callbacks**.

### Risk

If another context holds Product version=5 while bulk SQL decrements stock without bumping version, that context can still flush updates predicated on version=5—silently overwriting the bulk update `@Version` was meant to protect against.

### When to Use Bulk DML?

For large batch workloads, bulk DML fits when you explicitly manage:

- Version predicates and increments.
- Non-negative stock guards.
- Tenant/authorization predicates.
- Affected row count checking.
- Cache/persistence context invalidation.
- Events and auditing.

Never treat bulk JPQL as a semantics-preserving drop-in optimization.

## 53. Bulk UPDATE with Explicit Version Predicates

With numeric versions, an explicit conditional JPQL update looks like:

~~~java
int updated = em.createQuery(
        "UPDATE Product p " +
        "SET p.stock = p.stock - :units, " +
        "    p.version = p.version + 1 " +
        "WHERE p.id = :id " +
        "AND p.version = :expectedVersion " +
        "AND p.stock >= :units")
    .setParameter("units", units)
    .setParameter("id", id)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (updated != 1) {
    throw new StockConflict(
        "Version changed or insufficient stock");
}
~~~

### Understand This Is a Separate Write Path

Here the application manually enforces optimistic checking and version bumping. It skips `Product.reserve()`, bypasses `@PreUpdate` callbacks, and leaves any already loaded managed `Product` instances in the persistence context stale.

### When `affected == 0`

Possible causes include:

- ID does not exist.
- Version changed.
- Insufficient stock.
- Tenant predicate mismatched (when included).

Do not blindly reply "insufficient stock" without distinguishing causes per API policy. A fresh-transaction read can inspect current state (bearing in mind state can continue changing).

### Concurrency

Placing `stock >= :units` inside the **same atomic UPDATE** prevents check-then-act races from driving stock negative under database isolation/locking rules.

## 54. Native SQL Must Also Guard Concurrency Explicitly

Illustrative concept:

~~~sql
UPDATE products
SET stock = stock - :units,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND stock >= :units
  AND version = :expected_version;
~~~

This illustrates SQL for a **tenant-scoped schema** rather than the minimal schema at the start of the lab (which lacked `tenant_id`). In the minimal lab, omit the tenant predicate or add the column/mapping; in production multi-tenant systems, preserve designed tenant/authorization scopes.

### When SQL Affects 0 Rows

No update took effect. Distinguish authorization/not-found, stale version, and stock checks per contract.

### Cache After Native SQL

Native SQL sits outside per-entity dirty checking; refresh, clear, or isolate contexts so you do not read stale managed entities afterward. L2 cache invalidation also varies by integration/provider.

## 55. Do Not Mix Bulk Updates with Stale Managed Entities Carelessly

Example:

~~~java
Product product =
    em.find(Product.class, productId);

em.createQuery(
        "UPDATE Product p SET p.stock = 0 " +
        "WHERE p.id = :id")
    .setParameter("id", productId)
    .executeUpdate();

System.out.println(product.getStock());
~~~

The `product` variable in the persistence context can still show the old stock value. Bulk DML does not automatically refresh already-loaded managed objects.

### How to Handle It

Depending on the use case:

- Avoid loading the managed entity before running bulk updates.
- Isolate bulk DML in a dedicated `EntityManager`/context.
- Call `em.clear()` after flushing intended pending changes.
- Call `em.refresh(product)` while the transaction/context remains active to pull current DB state.

**Never silently call `clear()` while unflushed managed changes remain in the context**, or those edits will be discarded.

## 56. Should Version Be a Timestamp?

JPA supports certain temporal version types. Still, a numeric version counter is usually easier to reason about and test:

~~~java
@Version
private Long version;
~~~

With timestamp versions, watch clock resolution, timestamp generation source, and DB/provider behavior. Never roll your own optimistic locking by comparing an arbitrary `updatedAt` without proving precision and atomic version increments.

### Should Application Code Mutate Version Directly?

No. Applications should **never overwrite the `@Version` field** just to force a write through. Version management belongs to the provider (or an explicit protocol in custom bulk SQL).

## 57. When Should `@Version` Guard a Read Dependency?

Consider:

~~~text
Read Product version=5
Read related data
Create separate Reservation row
~~~

`Product` undergoes no scalar mutation, so inserting a `Reservation` row **does not necessarily bump `Product.version`**.

If business rules require verifying `Product` did not change during that transaction while creating the `Reservation`, consider:

~~~java
em.lock(product, LockModeType.OPTIMISTIC);
~~~

or `OPTIMISTIC_FORCE_INCREMENT` if the reservation semantically modifies the aggregate root, depending on domain concurrency rules.

### Not Every Check Needs Force Increment

Force increment increases conflicts and adds writes. Apply it strictly to the invariants requiring it—never blindly across every read path.

## 58. Isolation Levels and Optimistic Locking

A DBMS offers isolation levels such as:

- READ COMMITTED.
- REPEATABLE READ.
- SERIALIZABLE.

Isolation affects read anomalies, snapshot visibility, locking, and serialization failures. `@Version` provides **application-level stale-write detection** on versioned entities during managed ORM updates.

### In Real Concurrency Tests

When two transactions overlap under stricter isolation levels, transaction B may receive a database serialization error rather than a pure JPA `OptimisticLockException`. Align test assertions with what you are testing:

- **Testing `@Version`:** have B hold a stale entity and start its update transaction after A commits (Section 23).
- **Testing true concurrent overlap:** run two threads/transactions and handle conflicts across both provider and DB isolation semantics.

Never confuse database serialization failures with optimistic version mismatches even though both may trigger retries.

## 59. Lock Timeouts Differ from Optimistic Conflicts

Exceptions to distinguish:

| Type | Typical Meaning |
| --- | --- |
| `OptimisticLockException` | Version/state stale under optimistic check |
| `LockTimeoutException` | Failed to acquire lock within timeout |
| `PessimisticLockException` | Pessimistic lock failure with transaction impact |
| `RollbackException` | Transaction commit failed; check cause chain |
| Constraint violation | Database rejected unique/FK/check constraint |
| Serialization/deadlock error | Database isolation/locking aborted transaction |

Never catch every `PersistenceException` and retry blindly. **Classify errors accurately and verify idempotency** per use case.

## 60. Mental Model for Optimistic Locking

~~~text
Read:    (id, state, version=v)
Compute: newState = businessCommand(state)
Write:   UPDATE where id = id and version = v
Check:   affected rows == 1
Result:  success OR conflict
~~~

For JPA managed entities, the provider handles version predicate mechanics while the application focuses on transaction boundaries, domain commands, and conflict policies.

For bulk/native SQL, the developer implements the equivalent protocol explicitly.

### Low Conflict Counts Don't Prove Correctness

A system omitting version checks reports zero conflicts simply because it **silently overwrites data**. Verify concurrency guarantees and committed outcomes—not merely low exception metrics.

## 61. Advanced Lab: Two Threads, Two Transactions

The sequential test in Section 23 is the **most reliable and deterministic way** to reproduce stale version detection. To simulate truly overlapping execution, coordinate two worker threads with synchronization primitives.

### Why Avoid `Thread.sleep()`?

Code like:

~~~java
Thread.sleep(200);
~~~

never proves both writers read the same version. Under slow CI runners, 200 ms may be too short; on fast runs, it wastes time. Use `CountDownLatch` to synchronize **meaningful checkpoints**.

### Expected Execution Timeline

~~~text
Thread A / Transaction A       Thread B / Transaction B
------------------------       ------------------------
BEGIN                          BEGIN
find Product v0                find Product v0
signal loaded                  signal loaded
wait until both loaded         wait until both loaded
change stock to 8              wait until A commits
flush + COMMIT
signal A committed             change stock to 9
                               flush / COMMIT => conflict
------------------------       ------------------------
Final DB: stock=8, not overwritten by B
~~~

### JUnit Test Skeleton

~~~java
@Test
void overlappingTransactionsRejectStaleWriter()
        throws Exception {

    ExecutorService pool =
        Executors.newFixedThreadPool(2);

    CountDownLatch bothLoaded =
        new CountDownLatch(2);

    CountDownLatch firstFinished =
        new CountDownLatch(1);

    Callable<String> writerA = () -> {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            Product product = em.find(
                Product.class, productId);

            bothLoaded.countDown();
            if (!bothLoaded.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout waiting for both readers");
            }

            product.changeStock(8);
            em.flush();
            tx.commit();

            return "A_COMMITTED";
        } finally {
            if (tx.isActive()) {
                tx.rollback();
            }
            em.close();
            firstFinished.countDown();
        }
    };

    Callable<String> writerB = () -> {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            Product product = em.find(
                Product.class, productId);

            bothLoaded.countDown();
            if (!bothLoaded.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout waiting for both readers");
            }

            if (!firstFinished.await(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout waiting for first writer");
            }

            product.changeStock(9);
            try {
                em.flush();
                tx.commit();
                return "B_UNEXPECTED_SUCCESS";
            } catch (RuntimeException ex) {
                if (hasOptimisticLockCause(ex)) {
                    return "B_CONFLICT";
                }
                throw ex;
            }
        } finally {
            if (tx.isActive()) {
                tx.rollback();
            }
            em.close();
        }
    };

    try {
        Future<String> a = pool.submit(writerA);
        Future<String> b = pool.submit(writerB);

        assertEquals(
            "A_COMMITTED",
            a.get(10, TimeUnit.SECONDS)
        );
        assertEquals(
            "B_CONFLICT",
            b.get(10, TimeUnit.SECONDS)
        );
    } finally {
        pool.shutdownNow();
    }

    EntityManager verifier =
        emf.createEntityManager();
    try {
        assertEquals(
            8,
            verifier.find(
                Product.class, productId).getStock()
        );
    } finally {
        verifier.close();
    }
}
~~~

Required imports include `java.util.concurrent.*`, Jakarta Persistence, and JUnit Assertions. Reuses `hasOptimisticLockCause()` from Section 22 and `seedProduct` from Section 21.

### Important Caveats for Two-Thread Tests

- Assumes H2/default isolation permits both transactions to read before A updates.
- Under other DBMSs or stricter isolation levels, B may receive a serialization failure rather than a plain `OptimisticLockException`.
- Latches remove scheduler guesswork without controlling every internal DB lock detail.
- Bound latches and futures with timeouts so failed runs never hang indefinitely.
- Each thread creates its own `EntityManager`; **never share an EntityManager across threads**.
- Never run this test in parallel against a suite mutating the same fixture.

### Why Keep Both Sequential and Two-Thread Tests?

Sequential tests deterministically verify `@Version` stale checks. Two-thread tests exercise end-to-end behavior under concurrent transaction scheduling. They complement each other rather than replacing one another.

## 62. Testing the Non-Conflict Path

Integration tests must also confirm normal updates succeed cleanly:

~~~text
Seed stock=10, version=v0
TX A loads, changeStock(8), commits -> version=v1
Fresh TX B loads current version=v1
TX B changeStock(7), commits -> version=v2

Expect:
  stock=7
  version advances again
  no OptimisticLockException
~~~

This ensures we did not simulate "conflict detection" by **breaking ordinary writes**.

## 63. Testing Stale HTTP Forms

Scenario:

1. GET returns `ProductView(version=v0)`.
2. Another transaction updates Product and commits, advancing version to `v1`.
3. Client sends `ChangePriceCommand(newPrice, expectedVersion=v0)`.
4. Service opens a fresh transaction and loads Product at version `v1`.
5. Precheck rejects with `StaleProductEdit` (or mapped HTTP conflict).
6. Zero UPDATE executes from the stale request.

### Key Assertion

~~~text
expectedVersion != currentVersion
  -> reject before mutating
  -> committed Product retains newer update
~~~

**This differs from the two-EntityManager test**: transactions do not overlap. It covers the long gap between HTTP GET and POST, where `@Version` inside POST alone fails if `expectedVersion` is ignored.

## 64. Testing Races After Passing the Precheck

Two requests:

~~~text
Request A: expectedVersion=v5, current=v5, precheck OK
Request B: expectedVersion=v5, current=v5, precheck OK

A updates and commits -> v6
B tries update -> OptimisticLockException
~~~

A precheck alone does not eliminate races between check and update. Keep `@Version` active alongside DTO version comparison.

### API Outcome

Return structured conflict metadata prompting the client to refresh/reapply. Never catch and overwrite newer data with stale form values.

## 65. Testing Version Increments After Real Updates

~~~java
@Test
void versionAdvancesAfterManagedUpdate() {
    EntityManager em = emf.createEntityManager();
    try {
        Product p = em.find(
            Product.class, productId);

        Long original = p.getVersion();

        em.getTransaction().begin();
        p.changePrice(
            new BigDecimal("139000.00")
        );
        em.flush();
        em.getTransaction().commit();

        assertNotEquals(
            original,
            p.getVersion()
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
~~~

Verifies numeric versioning under the active provider. Property-based variants can vary prices/stocks without assuming version starts at 0.

### What If Code Assigns the Exact Same Value?

Providers may treat the entity as clean and emit neither an UPDATE nor a version bump. Tests verifying version advancement must perform **an actual persistent state change**.

## 66. Testing Edits to Different Fields Still Conflict

~~~text
TX A reads Product(version=v0), updates price
TX B reads Product(version=v0), updates stock
TX A commits -> version=v1
TX B updates -> version mismatch
~~~

This is intended **entity-level conflict** behavior, not a bug. This test teaches the team aggregate/version granularity and keeps developers from removing `@Version` merely because two users edit separate fields.

If the domain splits Product into separate independent versioned aggregates, add tests covering cross-aggregate invariants.

## 67. Testing Rollback After Conflict

A thorough test does not stop at:

~~~java
assertThrows(OptimisticLockException.class, ...);
~~~

It also:

- Rolls back transaction B when active.
- Closes `EntityManager` B.
- Reads Product via a fresh `EntityManager` C.
- Asserts A's committed values remain intact and un-overwritten by B.
- Asserts any other writes inside transaction B also rolled back.

### Example Multi-Write Transaction B

~~~text
TX B:
  Insert AuditAttempt row
  Update stale Product
  optimistic conflict
  rollback

Expect:
  AuditAttempt INSERT in TX B also rolled back
~~~

If failed audit attempts must persist **outside** the rolled-back transaction, write them via a separate logging/outbox/error transaction with explicit semantics rather than expecting rows inside a faulted transaction to commit.

## 68. Testing `@Version` Behavior Across Associations

Suppose Product has:

~~~java
@OneToMany(mappedBy = "product")
private List<PriceHistory> history;
~~~

Adding a `PriceHistory` entry **may or may not** increment `Product`'s version depending on owning side, mapping, operation, provider, and forced increment usage.

### When Business Rules Demand "Every Price History Addition Must Increment Product Version"

Never guess based solely on `@Version` sitting on `Product`:

- Define aggregate/root ownership clearly.
- Route mutations through the intended aggregate path.
- Apply forced increment if appropriate.
- Or track versioning on explicitly guarded aggregate state.
- Write an integration test verifying exact version behavior.

Never assume every collection mutation behaves identically to updating a scalar field on `Product`.

## 69. Testing Unique Conflicts Separately from Optimistic Conflicts

Two threads simultaneously call `persist(new Product("BOOK-X", ...))` in separate transactions:

- One insert succeeds.
- The other insert is rejected by the database unique constraint.

There were no two versions of **an existing row** here. Classify duplicate SKU errors appropriately instead of returning a misleading "someone else edited this record" message.

### Upserts

If business rules support create-or-update, establish a clear concurrency protocol (unique constraints, atomic SQL upserts, row version checks). Never implement naive "query if exists, else insert" without addressing concurrent insert races.

## 70. Verifying SQL and Provider Behavior

A lab test configuration can enable:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
~~~

Verify:

- UPDATE carries the version predicate.
- One UPDATE succeeds.
- B fails with an optimistic conflict.
- No overwriting UPDATE from B commits.
- After rollback, DB state remains clean.

### Don't Rely on SQL Counts Alone

An UPDATE affecting 0 rows is still an executed SQL statement. Counting statements alone never proves conflicts were handled properly. Always assert **exception semantics and committed DB state**.

### Global Statistics Caveat

Hibernate `Statistics` spans the entire `SessionFactory`; parallel test execution skews counters. In labs, isolated tests and SQL logs beat brittle hard-coded statement-count budgets unaware of provider SQL specifics.

## 71. Spring Data JPA `save()` Does Not Solve All Conflicts Automatically

In Spring Data JPA:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
~~~

a service can write:

~~~java
@Transactional
public void changePrice(Long id, BigDecimal price) {
    Product product = repository.findById(id)
        .orElseThrow();

    product.changePrice(price);
    // Managed entity is dirty-checked at flush/commit.
}
~~~

Calling `repository.save(product)` is unnecessary when `product` is already managed inside the transaction, even if team style sometimes includes it.

### Detached Entities?

Spring Data's `save()` delegates to `persist` or `merge` based on newness detection. `merge()` copies state and honors optimistic version checks—it is not an unconditional "reattach old object" pass.

### Does `saveAndFlush()` Commit?

No. `saveAndFlush()` flushes SQL early within **the active transaction**, while commit still happens at the transaction boundary. Conflicts may fire at flush or commit depending on timing and provider.

### Safety Boundary

Never accept a raw `Product` entity from a controller client and call `repository.save(product)` expecting versioning to replace authorization, stale-form validation, and field allowlisting.

## 72. Never Let Clients Overwrite Version

Given a request DTO carrying version:

~~~json
{
  "newPrice": 145000,
  "expectedVersion": 5
}
~~~

`expectedVersion` is a **write precondition**, never a value to copy into the entity field:

~~~java
product.setVersion(
    request.expectedVersion()); // Never do this
~~~

The provider owns incrementing and checking `@Version` during managed updates.

### Avoid Mass Assignment

Never blindly bind arbitrary JSON fields onto `Product`:

~~~text
id, tenantId, ownerId, version,
internalCost, hiddenFlags, ...
~~~

Use narrow command DTOs carrying only allowed fields and compare `expectedVersion` against the loaded current state before invoking domain methods.

## 73. Rolling Out `@Version` on Existing Populated Tables

On an existing production system, adding:

~~~java
@Version
private Long version;
~~~

takes more than editing one Java line. The database schema requires a populated version column.

### Migration Roadmap

1. Audit every existing writer: JPA, native SQL, batch jobs, ETL pipelines, stored procedures.
2. Add the version column via your DBMS migration strategy.
3. Backfill existing rows with a valid initial version.
4. Ensure new inserts initialize version consistently with the provider.
5. Switch all application writers to version-checked updates.
6. Update bulk/native writers to check and increment version where required by the concurrency contract.
7. Enable monitoring, conflict handling, and phased rollout.

### Illustrative Migration SQL

~~~sql
ALTER TABLE products ADD COLUMN version BIGINT;
UPDATE products SET version = 0 WHERE version IS NULL;
ALTER TABLE products ALTER COLUMN version SET NOT NULL;
~~~

DDL syntax and online-migration mechanics vary across DBMSs; large tables may require chunked backfills, careful locking, and backward-compatible multi-version rollouts.

### Watch Out for Mixed Old/New Writers

An old writer still running:

~~~sql
UPDATE products SET stock = ? WHERE id = ?;
~~~

ignores version checks and omits version bumps, silently undermining protection—a major risk during rolling deployments.

## 74. Multi-Instance Applications Still Benefit from `@Version`

Consider two application instances:

~~~text
App Instance A                App Instance B
  JPA EntityManager A          JPA EntityManager B
          |                            |
          +------------+---------------+
                       |
                    Database
                products.version
~~~

Because `@Version` relies on database-level version predicates and column state, instances do not need to share a Java lock to detect stale writes.

### Consistency Requirements Remain

- All writers enforce compatible version semantics.
- DB constraints are enforced.
- L2 caches invalidate cleanly across nodes if enabled.
- Batch/native jobs never skip version bumps.
- APIs handle conflicts gracefully instead of throwing raw HTTP 500s.

A local `synchronized` block in one JVM never protects concurrent writes from another instance.

## 75. Deletes Also Need Optimistic Consistency

Example:

~~~text
TX A reads Product version=5.
TX B updates Product and commits version=6.
TX A attempts to delete Product.
~~~

For versioned managed entities, the provider applies optimistic version checking on DELETE, preventing accidental deletion of a row modified since A read it.

### Caveat

Bulk JPQL DELETEs bypass per-entity version checks.

When deleting an aggregate, clarify:

- Must the caller confirm the version the user saw?
- What cascade, orphan removal, or FK constraints apply?
- Do retention or soft-delete policies apply?
- Must audit logs or outbox events be emitted?

Never treat DELETE as concurrency-free.

## 76. Conflicts and Idempotency Are Distinct Problems

Optimistic locking protects against **stale state overwrites**.

Idempotency protects against **duplicate execution of the same logical request**:

~~~text
POST /orders
Idempotency-Key: abc123
~~~

If a client disconnects after commit yet before receiving the response, an HTTP retry would create a second order unless guarded by an idempotency protocol.

### Never Use `@Version` as an Idempotency Key

Each retry of a create request targets a brand-new entity with no shared prior version; `@Version` cannot link two repeated creates to one business intent.

### For Stock Reservations

Retrying due to a **pre-commit optimistic conflict** safely reruns in a new transaction. Retrying when **the prior request's commit outcome is unknown** requires idempotency tracking and outcome verification to avoid reserving stock twice.

## 77. External Side Effects and Retries

Anti-pattern:

~~~java
@Transactional
public void reserveAndNotify(
        Long productId, int units) {
    product.reserve(units);
    emailGateway.send(...);
    em.flush();
}
~~~

If the email sends before the UPDATE hits a version conflict and rolls back, the customer receives a confirmation email even though nothing committed in the DB.

### Better Design

~~~text
BEGIN TX
  Load Product
  reserve(units)
  INSERT OutboxEvent(StockReserved)
COMMIT

Background publisher:
  Read Outbox
  Notify/email
  Mark delivered or retry
~~~

An outbox records **publication intent** atomically within the same database transaction. Because publishers may retry after crashes, downstream consumers/handlers should remain idempotent.

### Why This Matters for Optimistic Retries

Failed transaction attempts must leave zero un-rollbackable external side effects. The outbox pattern makes each retry attempt cleanly atomic and prevents duplicate notifications.

## 78. When Conflict Rates Get Too High

Optimistic locking excels when conflicts are relatively rare compared to total throughput. If hundreds of workers pound the same Product stock row:

~~~text
Read version=100
20 workers compute changes
1 commit succeeds
19 conflicts/retries
~~~

retry churn becomes severe.

### Alternative Strategies

- Atomic conditional SQL update on `stock`.
- Partition/shard hot counters where business logic permits.
- Queue/serialize commands per product ID.
- Short-lived pessimistic locking inside tight transactions.
- Append-only inventory reservation ledgers.
- Shrink transaction duration and consolidate writes on the hot aggregate.

Never merely crank `maxAttempts` upward endlessly. Measure conflict rate, retries, p95 latency, DB lock waits, throughput, and business rejection rate.

## 79. Choosing Concurrency Strategies by Contention Level

| Workload | Candidate Strategy | Watch Out For |
| --- | --- | --- |
| Low-conflict profile edits | `@Version` + user conflict UI | Never silently auto-retry stale forms |
| Product price updates | `@Version` + `expectedVersion` | Authorization, intent-focused commands |
| Moderate-frequency stock reservations | `@Version` + bounded retry | Revalidate stock on every attempt |
| Ultra-hot stock reservations | Atomic conditional SQL / queue / lock | Version/callback/cache semantics |
| Multi-row business invariants | Aggregate version / constraints / locks | Write skew and atomicity |
| Unique resource creation | `UNIQUE` constraint + idempotency | `@Version` does not guard insert uniqueness |
| Read-only exports | Avoid forced increments by default | Don't bump versions pointlessly |

Strategy depends not only on requests/sec, but on access skew, concurrent contention per row, transaction length, correctness requirements, and conflict cost.

## 80. Observability for Optimistic Locking

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Optimistic conflicts per operation | Actual conflict rate |
| Retry attempts per successful command | Retry overhead |
| Max retry exceeded | Commands failing permanently after retries |
| 409/412 responses | User-facing stale/conflict frequency |
| Transaction duration | Exposure window for stale reads |
| Rollback count | Cost of aborted attempts |
| SQL update rows affected | Distinguish 1 vs. 0 rows in custom SQL |
| DB lock waits | Database contention |
| Business rejects after retry | e.g., insufficient stock after reload |
| p95/p99 latency | End-user service quality |
| Idempotency hits | Replayed client requests |

### Safe Logging

Useful structured fields:

~~~text
operation=product.reserve
productId=internal-id
attempt=2
reason=optimistic_conflict
durationMs=...
requestId=...
~~~

Never dump raw payment tokens, unnecessary PII, or full entity state into logs just to debug conflicts.

## 81. Troubleshooting Matrix

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Zero conflicts despite two writers editing same row | Missing `@Version`, bulk SQL bypass, single EM | Check mapping/write path; use two EMs |
| Flaky conflict test | Relies on `sleep`/thread scheduling | Preload both contexts, commit A first |
| Both variables point to one Java object | Two `find()` calls in the same persistence context | Use two separate EntityManagers |
| No conflict because B loaded after A committed | B read the newer version | Load B before A commits |
| UPDATE runs without bumping version | Missing `@Version`/column or unversioned custom SQL | Inspect `@Version`/schema and flush path |
| Conflict thrown at commit instead of flush | Deferred flushing | Assert around both flush and commit |
| `RollbackException` instead of raw `OptimisticLockException` | Transaction-level exception wrapping | Walk the cause chain |
| Two-thread test throws serialization error | DB isolation/snapshot rules | Separate `@Version` tests from full concurrency tests |
| Retry in same transaction keeps failing | Transaction marked rollback-only / broken context | Roll back, open fresh context and transaction |
| Stock drops negative on retry | Forgot to recheck domain invariant | Reload and call `reserve()` |
| Old UI form overwrites newer edit despite `@Version` | POST loaded latest version and ignored GET's version | Enforce `expectedVersion` / `If-Match` |
| Edits to unrelated fields still conflict | Entity-level versioning | Review aggregate boundaries or merge rules |
| Bulk update leaves version unchanged | Bulk JPQL bypasses managed lifecycle | Add explicit version protocol or switch write path |
| Stale data visible after bulk DML | Stale L1 cache | Refresh/clear/use fresh context safely |
| Duplicate SKUs inserted despite `@Version` | `@Version` does not guard insert uniqueness | Add `UNIQUE` constraint |
| Multi-row invariant violated | Write skew / check-then-act | Constraints, locks, or shared aggregate version |
| Retries drive p99 latency way up | Hot row, retry storm | Backoff, queues, atomic updates, or locks |
| Confirmation email sent despite rollback | Side effect ran pre-commit | Outbox / post-commit publishing |
| Users see HTTP 500 on conflicts | Unmapped persistence exceptions | Map to `409`/`412` per contract |
| Error surfaces after service method returns | Commit occurs in proxy interceptor | Place retry loop outside transaction boundary |
| SQL log omits version in WHERE | Bypassed managed versioned update | Inspect query path and mapping |
| Unknown post-error DB state | Only asserted thrown exception | Read back via a fresh EntityManager |

### Diagnostic Order

~~~text
No conflict observed?
    |
    v
Entity has @Version and schema column?
    |
    v
Both writers actually hold independent stale state?
    |
    v
Managed entity update or bulk/native DML?
    |
    v
SQL UPDATE carries version predicate?
    |
    v
Affected row count and exception handling?
    |
    v
Transaction commit/rollback outcome?
    |
    v
Fresh EM read-back verifies committed state?
~~~

When every technical layer checks out yet conflicts spike continuously, shift focus to **contention and workload design** rather than debugging logging.

## 82. Recommended Integration Test Suite

These are **scenarios to implement**, not claims that all tests ran in this document:

| Scenario | Assertion Target |
| --- | --- |
| Seed versioned Product | ID and version managed by provider |
| Single-context update | Committed state updates and version advances |
| Two EMs load same version | Two independent Java instances |
| A commits, B tries stale write | B hits conflict |
| B rolls back | Never overwrites A |
| Fresh EM read-back | Sees A's committed state |
| B reloads after A commits | Valid subsequent update succeeds |
| A and B edit separate fields | Entity-level version conflict triggers |
| Stale HTTP `expectedVersion` | Precheck rejects with zero overwrite |
| Two POSTs share same `expectedVersion` | `@Version` catches race |
| Retry reserve with stock remaining | Reloads and commits cleanly |
| Retry reserve when stock depleted | Domain invariant rejects |
| Duplicate SKU collision | DB unique constraint fires |
| Unversioned bulk UPDATE | Does not honor `@Version` by default |
| Bulk UPDATE with version predicate | 1 row = success, 0 rows = conflict |
| Concurrent insert/seat booking | DB protocol blocks invalid state |
| Conflict inside multi-write transaction | Entire transaction rolls back together |
| Repeated create command from client | Idempotency blocks duplicates |
| Outbox and Product in one TX | Commit or roll back atomically |
| True two-thread overlap | Conflict/failure matches DB isolation |

### Prioritization

In smaller projects, start with these five first:

1. Normal updates on a versioned entity.
2. Two EntityManagers reproducing a stale write.
3. Rollback plus fresh-context DB verification.
4. Service `expectedVersion` validation.
5. Bounded retries rechecking domain invariants.

Add outbox, hot-row contention, and bulk/native writer tests alongside those features as the system grows.

## 83. Step-by-Step Lab Procedure

**Step A — Setup.** Create the `Product` entity and a `RESOURCE_LOCAL` persistence unit for the test DB with a valid version column.

**Step B — Seed.** Insert a Product with stock=10. Commit, close the EntityManager, and capture its ID and initial version.

**Step C — Open Two Contexts.** Open separate `emA` and `emB` instances and load Product before any write occurs.

**Step D — Write A.** Start A's transaction, set stock=8, flush, and commit.

**Step E — Write B.** Start B's transaction against its stale managed Product, set stock=9, and attempt flush/commit.

**Step F — Observe.** Confirm B throws an optimistic conflict; roll back and close B.

**Step G — Verify.** Open a fresh EM and confirm DB stock equals 8.

**Step H — Expand.** Implement service `expectedVersion` checks; run the latched two-thread test; test `reserveWithRetry` across fresh transactions.

**Step I — Test Bypass Paths.** Execute bulk JPQL UPDATEs on a fixture to observe differences, then enforce explicit version predicates where appropriate.

**Step J — Evaluate Domain Policy.** Decide per operation between user conflict UI vs. safe auto-retry, and adopt idempotency/outbox where side effects apply.

### Lab Completion Criterion

You can clearly explain why:

~~~text
Version check protects stale writes,
but business rules and transaction policy
still decide whether a retry is safe.
~~~

and have a test reading the database via a fresh context proving A's committed update remained untouched by B.

## 84. Practice Exercises

### Exercise 1 — Identifying Lost Updates

Two transactions both read stock=10. A writes 8, then B writes 9. If B overwrites silently without error, what happened?

**Hint:** Lost update; A's committed write was overwritten.

### Exercise 2 — Role of `@Version`

Why does `@Version` differ from adding an `updatedAt` timestamp without an UPDATE version predicate?

**Hint:** Stale state must be checked atomically inside the write predicate, not merely stored as metadata.

### Exercise 3 — EntityManager Identity

Calling `em.find(Product.class, id)` twice inside one `EntityManager`—does that create two independent snapshots to reproduce conflicts?

**Hint:** No; the L1 identity map returns the same managed instance.

### Exercise 4 — Initial Data Assumptions

Why should tests inspect the actual initial version rather than hard-coding version=0 across all providers?

**Hint:** Version initialization strategy depends on provider and version type mapping.

### Exercise 5 — Update SQL

Write the required `WHERE` condition for an optimistic update on Product id=100, expectedVersion=5.

**Hint:** `WHERE id = 100 AND version = 5`.

### Exercise 6 — After A Commits

A successfully updates stock=8 starting from version=5. B still holds Product at version=5. When B writes stock=9, what affected row count do we expect?

**Hint:** 0 rows because the database version moved to 6.

### Exercise 7 — Flush Timing

Does `em.flush()` returning cleanly mean the transaction has committed?

**Hint:** No. Commit/rollback remains under the transaction owner's control.

### Exercise 8 — Exception Timing

Why must tests wrap both `flush()` and `commit()`?

**Hint:** Providers may defer version checks and SQL execution until commit.

### Exercise 9 — Rollback Discipline

After catching `OptimisticLockException`, should you keep modifying the same Product and call `tx.commit()`?

**Hint:** No; roll back, discard the broken context, and open a fresh transaction for any retry.

### Exercise 10 — Fresh Read-Back

Why open a brand-new `EntityManager` to check DB state after a conflict test?

**Hint:** Prevents L1 caches or mutated in-memory objects from masking persisted state.

### Exercise 11 — Without `@Version`

Remove `@Version` and rerun the A=8, B=9 scenario. What risk appears?

**Hint:** B silently overwrites A unless database isolation or locks abort it.

### Exercise 12 — Two Threads

Why is `CountDownLatch` far more reliable than `Thread.sleep()` in concurrency tests?

**Hint:** Synchronizes exact read and commit milestones independently of OS scheduler speed.

### Exercise 13 — `RESOURCE_LOCAL` Threading

Should worker threads each open their own `EntityManager` or share one?

**Hint:** Separate per thread; `EntityManager` is not thread-safe for concurrent access.

### Exercise 14 — Isolation Levels

If an overlapping two-thread test throws a DB serialization failure instead of `OptimisticLockException`, does that mean JPA `@Version` is broken?

**Hint:** No; database isolation enforced conflict detection through its own protocol first.

### Exercise 15 — Load Order Bug

In a test, B calls `find()` only after A has committed. Why does zero stale-version conflict appear?

**Hint:** B loaded the already-committed fresh version.

### Exercise 16 — Semantic Retries

Contrast retrying `changeStock(9)` vs. `reserve(1)`.

**Hint:** Setting an absolute value can clobber another user's update; relative domain commands recompute safely over current stock.

### Exercise 17 — Domain Invariants on Retry

After A commits, stock is 2; B wants to `reserve(5)`. What must B do on retry?

**Hint:** Reject due to insufficient stock; never bypass business invariants.

### Exercise 18 — Retry Boundary

Why must the retry loop sit **outside** each attempt's transaction?

**Hint:** Faulted transactions become rollback-only, and commit-time errors occur after transactional service methods return.

### Exercise 19 — Retry Limits

When conflicts spike continually on a hot Product, should code retry indefinitely?

**Hint:** No; cap retries with backoff and revisit the contention architecture.

### Exercise 20 — Spring `saveAndFlush`

Does `repository.saveAndFlush(product)` commit the transaction?

**Hint:** No; flush and commit are distinct boundaries.

### Exercise 21 — Stale HTTP Forms

A user GETs Product(version=5), someone else updates it to version=6, and the user PUTs back. If the service loads current version=6 and ignores `expectedVersion=5`, will `@Version` catch the stale form?

**Hint:** No; the POST transaction happily updates version 6 unless `expectedVersion` from GET is verified.

### Exercise 22 — `expectedVersion` + `@Version`

Why check `expectedVersion` prior to mutation while still keeping `@Version`?

**Hint:** They guard two separate windows: GET→POST think time, and precheck→commit race.

### Exercise 23 — HTTP Status Codes

When an `If-Match` header fails to match, which HTTP status code applies?

**Hint:** `412 Precondition Failed` (and `428 Precondition Required` if preconditions are mandatory yet omitted).

### Exercise 24 — Authorization

Does knowing `productId` and `version` authorize a client to edit a Product?

**Hint:** No; servers must still verify actor principal, tenant, and permissions.

### Exercise 25 — PATCH Commands

Why is a `ChangePriceCommand` DTO safer than binding a whole `Product` entity from JSON?

**Hint:** Limits modifiable fields and avoids over-posting and stale full-entity merges.

### Exercise 26 — Entity-Level Locking

A updates price while B updates stock starting from the same Product version. Can B still conflict despite zero overlapping fields?

**Hint:** Yes; `@Version` protects the whole entity.

### Exercise 27 — `OPTIMISTIC` Lock Mode

Does `em.lock(product, LockModeType.OPTIMISTIC)` necessarily increment `Product`'s version?

**Hint:** No; it requests optimistic validation.

### Exercise 28 — `OPTIMISTIC_FORCE_INCREMENT`

When should you consider `OPTIMISTIC_FORCE_INCREMENT`?

**Hint:** When an operation affects aggregate concurrency semantics without mutating scalar columns on the root itself.

### Exercise 29 — Pessimistic Locking

What is the biggest practical difference between optimistic locking and `PESSIMISTIC_WRITE`?

**Hint:** Conflict detection at write time vs. acquiring upfront locks with waiting/timeout risks.

### Exercise 30 — Unique Inserts

Two users insert new Products with identical SKUs. Does `@Version` substitute for a `UNIQUE` constraint?

**Hint:** No; there is no pre-existing shared row version to compare during insert.

### Exercise 31 — Write Skew

Two transactions modify two separate rows, each carrying `@Version`. Is an invariant spanning both rows automatically protected?

**Hint:** Not by default; enforce constraints, shared aggregate locks/versions, or serializable isolation.

### Exercise 32 — Bulk DML

Why doesn't JPQL `UPDATE Product p SET p.stock = 0 WHERE ...` honor automatic `@Version` dirty checking?

**Hint:** Bulk JPQL bypasses the per-entity managed lifecycle.

### Exercise 33 — Atomic Conditional SQL

Write a bulk UPDATE condition deducting 3 units with `expectedVersion=7` without driving stock negative.

**Hint:** Predicate `stock >= 3 AND version = 7`, updating `stock = stock - 3` and `version = version + 1` in one statement.

### Exercise 34 — Bulk Affected Rows

A conditional bulk UPDATE returns 0 affected rows. Can we conclude Product ran out of stock?

**Hint:** Not yet; ID, tenant, or expectedVersion might also have mismatched.

### Exercise 35 — First-Level Cache Staleness

After running a native/bulk UPDATE, an already-managed Product still holds the old stock. Why?

**Hint:** Bulk DML does not sync L1 persistence context objects; refresh, clear, or use a clean context.

### Exercise 36 — Schema Migrations

What must be planned before adding a version column to a table with millions of rows?

**Hint:** Backfilling, NOT NULL timing, legacy unversioned writers during rollout, locking, schema compatibility, and ORM mapping.

### Exercise 37 — Multi-Instance Apps

Do two JVM app instances need a shared distributed Java lock for `@Version` to detect conflicts?

**Hint:** No; database version predicates protect across instances as long as all writers follow the protocol.

### Exercise 38 — Idempotency

A client retries a create-order POST because the response dropped after commit. Does `@Version` stop two orders from being created?

**Hint:** No; repeated creates need an idempotency key/protocol.

### Exercise 39 — Outbox Pattern

Why avoid sending confirmation emails directly inside a transaction before knowing the Product update committed?

**Hint:** Emails cannot roll back. Write an outbox record inside the DB transaction and dispatch asynchronously post-commit.

### Exercise 40 — Integrated Design Challenge

Design a multi-tenant stock-reservation API around `Product(version, stock)` incorporating transactions, retries, HTTP `expectedVersion`, idempotency, and outbox. Cover:

1. Entity and `@Version` column.
2. Non-negative stock domain rule.
3. Tenant/authorization scoping on all queries.
4. Transaction boundaries per retry attempt.
5. Optimistic conflict detection and rollback handling.
6. When to retry vs. return `409`/`412`.
7. Preventing double deductions on client retries.
8. Post-commit outbox event dispatch.
9. Two-EntityManager conflict test.
10. High-concurrency testing and metrics.

**Hint:** Favor intent-based business commands, reload in fresh transactions, cap retries, and verify committed DB state via an independent context.

## 85. Quick Reference Table

| Concept | Key Takeaway |
| --- | --- |
| Lost update | Later writer silently overwrites earlier committed state |
| Optimistic locking | Detects stale state at write/sync time |
| `@Version` | Provider-managed concurrency token |
| Numeric version | Easy to inspect and compare in labs |
| Two EntityManagers | Creates two isolated persistence contexts |
| Same EntityManager `find()` | Normally returns the same managed instance |
| SQL version predicate | `WHERE id=? AND version=?` |
| Affected rows = 0 | Signals stale version in managed updates |
| `flush()` | Syncs SQL to DB; not a commit |
| Commit | Finalizes DB transaction |
| `OptimisticLockException` | Reports stale optimistic state |
| `RollbackException` | May wrap commit-time failures |
| Failed persistence context | Never reuse for retries |
| Retry | Fresh transaction, reload state, revalidate rules |
| Absolute set command | Often requires user conflict resolution |
| Relative business command | Can retry safely after rechecking invariants |
| Non-negative stock | Domain invariant + DB guard |
| `expectedVersion` | Catches stale HTTP forms across GET→POST |
| ETag / `If-Match` | Standard HTTP conditional updates |
| HTTP 412 | `If-Match` precondition failed |
| HTTP 409 | Application/concurrency conflict |
| HTTP 428 | Server requires precondition header |
| `OPTIMISTIC` | Validates read entity stayed unmodified |
| `OPTIMISTIC_FORCE_INCREMENT` | Forces version bump |
| `PESSIMISTIC_WRITE` | Upfront row lock with wait/timeout risks |
| Entity-level version | Edits to unrelated fields still conflict |
| `UNIQUE` constraint | Protects unique business keys on insert |
| Write skew | Per-row `@Version` alone misses multi-row invariants |
| Bulk JPQL DML | Bypasses `@Version` and callbacks |
| Native SQL | Must check and bump version manually |
| Atomic conditional UPDATE | Combines guard checks and write atomically |
| L1 cache | Turns stale after bulk DML |
| Database isolation | Can raise serialization failures |
| Two-thread test | Use latches, timeouts, and separate EMs |
| Spring `TransactionTemplate` | Gives each retry attempt a clean transaction |
| Idempotency | Stops duplicate logical requests |
| Outbox | Keeps event intent atomic with DB state |
| Hot row | Measure conflicts and evaluate contention designs |
| Fresh read-back | Verifies committed outcome after conflicts |

## 86. Conclusion

In this lab, we built a versioned `Product` entity with `@Version`, deliberately loaded the same row version across two `EntityManager` instances, committed transaction A first, and observed transaction B fail when attempting a stale write. Reading back via a fresh persistence context proved **A's committed change was never silently overwritten by B**.

**Optimistic locking is a conflict-detection mechanism—not an automatic conflict-resolution policy.** Upon conflict, the failed transaction must roll back and terminate. Applications either prompt the user to review current data or execute bounded retries in fresh transactions when the business command is cleanly recomputable. Every retry must reload current state and re-verify invariants like non-negative inventory—never push stale absolute values onto newer state.

In web applications, protect the long think window between HTTP GET and POST/PATCH as well. `@Version` alone inside POST fails to detect stale forms if the server loads the newest version and discards what the client saw. Enforce **`expectedVersion` or `ETag`/`If-Match`** while retaining `@Version` to guard races between precheck and commit.

As applications scale, remember `@Version` normally guards individual entities—it never replaces **`UNIQUE` constraints, multi-row invariants, idempotency, or outbox policies**. Because bulk JPQL and native SQL bypass per-entity version checks, keep every write path aligned under one concurrency contract. When hot rows suffer excessive conflicts and retries, evaluate atomic conditional SQL, command queueing, pessimistic locking, or aggregate redesign.

Final takeaway of this lab: **read the same version to reproduce conflicts; guard writes with version checks; roll back stale attempts; read back committed state; and retry only when the business command can safely reapply onto the latest data.**
