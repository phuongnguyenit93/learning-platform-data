# Testing Two Concurrent Transactions Updating the Same Entity in JPA

**Optimistic locking** solves a very practical problem in multi-user systems: two transactions read the same entity, modify data, and try to write back to the database. Without conflict detection, the later update can overwrite the earlier update without anyone noticing—a form of **lost update**.

Jakarta Persistence (JPA) supports entity version checking via `@Version`. To understand and use this mechanism properly, you must test **two genuinely independent transactions** operating on a versioned entity, rather than calling `find()` twice within a single `EntityManager`.

This lesson belongs to the **Data Persistence Relational Access ORM JPA** topic, chapter **Optimistic Locking**, focusing on **"Testing Two Transactions Updating the Same Entity"**. It covers the version model, structuring two persistence contexts, a JUnit 5 integration test, where `OptimisticLockException` surfaces, rollback, verifying final state, multi-threaded tests, Spring transactions, and common testing mistakes.

**Outcome to prove:** when T1 and T2 both read version V, and T1 writes and commits first, T2 must not silently overwrite the data using state carrying stale version V.

---

## 1. The Lost Update Scenario

Suppose the database contains an item:

| id | sku | quantity | version |
| ---: | --- | ---: | ---: |
| 101 | SKU-A | 10 | 3 |

Two transactions:

~~~text
Time          Transaction T1              Transaction T2
---------     ------------                ------------
t1            Reads quantity=10,
              version=3

t2                                         Reads quantity=10,
                                           version=3

t3            Changes quantity=15

t4                                         Changes quantity=7

t5            UPDATE succeeds
              COMMIT, version -> 4

t6                                         UPDATE with version=3
                                           No matching row remains
                                           -> optimistic conflict

t7            DB value remains 15
~~~

Without version checking, if the database lets both updates complete, T2 could save `7` after T1 saved `15`. T1's result would be lost.

`@Version` ensures the stale update gets detected, yet **does not decide on behalf of users** whether quantity ought to be 15, 7, or a merged value.

### 1.1. Evidence the Test Must Provide

A proper test should confirm:

1. The entity has a JPA-managed version field.
2. The fixture is written and committed **before** the two competing transactions begin.
3. T1 and T2 have **two separate EntityManagers / persistence contexts**.
4. Both read the same entity ID and **the same initial version**.
5. Both make genuine modifications to their managed entity.
6. T1 flushes/commits successfully.
7. T2 attempts to flush/commit with the old version and is rejected.
8. The test recognizes the optimistic locking error accurately, even when wrapped.
9. Transaction T2 is rolled back and cleaned up.
10. A fresh context reads the database back and sees T1's committed value.
11. The test does not confuse DB lock/connection exceptions with optimistic conflicts.
12. The test does not rely on `Thread.sleep()` or nondeterministic scheduling.

This is an **integration test**, because a mocked `EntityManager` cannot verify SQL `UPDATE` statements, affected-row counts, or a real JPA provider's transaction behavior.

## 2. Declaring an Entity with `@Version`

Example using Java 17+ and `jakarta.persistence.*`:

~~~java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                "quantity cannot be negative"
            );
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Long getVersion() {
        return version;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity < 0) {
            throw new IllegalArgumentException(
                "quantity cannot be negative"
            );
        }
        this.quantity = newQuantity;
    }
}
~~~

Meaning:

- `@Id` manages identity.
- `@Version` tells the provider which field controls optimistic concurrency checking.
- `quantity` is the field both transactions try to change.
- `changeQuantity(...)` mutates the managed Java object; SQL may only be sent at flush.
- `version` **exposes no public setter**, because the application should never bump versions manually to bypass checks.

You can use version types compatible with Jakarta Persistence / your provider. The example uses `Long` for clarity; do not assume every provider/version type initializes or increments identically.

### 2.1. Illustrative Schema

With PostgreSQL:

~~~sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(255) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_quantity_nonnegative
        CHECK (quantity >= 0)
);
~~~

This schema is illustrative only. In real projects, run migrations matched to your database, provider, and ID/version generation strategy.

**Never hardcode initial version as `0` in assertions.** Persist the fixture, commit, and read the actual version value.

## 3. SQL Mechanics When Optimistic Locking Runs

Suppose T1 read:

~~~text
id=101, quantity=10, version=3
~~~

An UPDATE SQL statement a JPA provider might emit on update:

~~~sql
UPDATE inventory_items
SET quantity = ?,
    version = ?
WHERE id = ?
  AND version = ?;
~~~

T1 binds new values with the old version condition:

~~~text
new quantity = 15
new version  = 4
id           = 101
old version  = 3
~~~

After T1 commits, the database holds the new version. T2 still holds the old version, so:

~~~sql
UPDATE inventory_items
SET quantity = 7,
    version = 4
WHERE id = 101
  AND version = 3;
~~~

matches zero rows once the stored version is 4. The provider detects the stale update and reports an optimistic locking error.

**This is illustrative SQL.** Providers may vary aliases, column order, parameter bindings, or version strategies. The core rule is that **an update based on a previously read version must not overwrite an entity updated by another transaction**.

### 3.1. Never Edit `@Version` Manually

Incorrect:

~~~java
item.setVersion(item.getVersion() + 1);
~~~

An application should never expose setters to adjust versions manually to "fix conflicts." The JPA provider owns managing entity version values.

### 3.2. Versioning Operates at Entity Level

If two transactions update the same entity row yet touch **two different fields**, the version check can still raise a conflict. It does not compare only identically named fields touched by both transactions.

If T1 and T2 modify **two different entities**, each has its own version; conflicts do not arise merely from sharing a table or request.

---

## 4. Two EntityManagers Are Genuinely Required

Inside one persistence context:

~~~java
InventoryItem itemA = em.find(InventoryItem.class, id);
InventoryItem itemB = em.find(InventoryItem.class, id);

System.out.println(itemA == itemB); // Usually true.
~~~

Under JPA's identity map, finding the same entity identity twice within one context typically returns the same managed instance.

Modifying `itemA` and then `itemB` is simply mutating the same object before one commit—**not two independent snapshots**.

To test conflicts:

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();
~~~

Each EntityManager owns its own persistence context:

~~~text
          EntityManager em1        EntityManager em2
                  |                        |
                  v                        v
           InventoryItem#101        InventoryItem#101
           quantity=10              quantity=10
           version=3                version=3
                  |                        |
                  +------- DATABASE -------+
~~~

Both instances share the same entity ID yet are **two distinct Java objects**. Each retains the version snapshot from its own transaction's read.

### 4.1. Distinct Transactions Must Also Be Explicit

~~~java
em1.getTransaction().begin();
em2.getTransaction().begin();
~~~

This is the `RESOURCE_LOCAL` model. With JTA/Spring, the container/transaction manager creates transactions; never mix `EntityTransaction` onto a JTA-managed EntityManager.

### 4.2. Two Threads Are Not Needed for the First Test

Two EntityManagers on the **same test thread** with independent transactions can still reproduce lost-update interleaving. What matters is the **order of reads and writes**, not having two Java threads to trigger optimistic conflicts.

Deterministic sequential testing reduces flakiness and separates version conflicts from lock-wait behavior.

## 5. Coordinated Test Scenario

~~~text
Fixture: persist entity quantity=10, commit
                     |
        +------------+-------------+
        |                          |
        v                          v
    em1.begin()                em2.begin()
        |                          |
        v                          v
    find(id)                     find(id)
    version=V                    version=V
        |                          |
        v                          v
  quantity=15                 quantity=7
        |                          |
        v                          |
    em1.flush()                    |
    em1.commit()                   |
    version -> V'                  |
        |                          v
        +--------------------> em2.flush/commit
                                   |
                                   v
                           Optimistic conflict
                                   |
                                   v
                            rollback and close
                                   |
                                   v
                    New EntityManager reads quantity=15
~~~

**Essential ordering:** both read version V **before** T1 commits. If `em2` reads only after T1 commits, `em2` gets version V' and succeeds as a valid sequential update.

---

## 6. Configuring JPA for Integration Testing

A `RESOURCE_LOCAL` persistence unit in `META-INF/persistence.xml` can be configured as:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="optimistic-lock-test"
        transaction-type="RESOURCE_LOCAL">

        <class>
            com.example.inventory.domain.InventoryItem
        </class>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.postgresql.Driver"/>

            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:postgresql://localhost:5432/jpa_test"/>

            <property
                name="jakarta.persistence.jdbc.user"
                value="jpa_test"/>

            <property
                name="jakarta.persistence.jdbc.password"
                value="test-environment-only"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

This configuration illustrates only an **isolated test database**. In real projects, read connection details from test secrets/environment variables and use compatible providers, JDBC drivers, and migrations.

This test requires:

- A database containing the `inventory_items` table.
- Initialized `EntityManagerFactory` and JPA provider.
- Two separate EntityManagers.
- Explicit commit/rollback on both transactions.
- JUnit 5.
- Dedicated fixtures per test to avoid cross-test interference when running in parallel.

### 6.1. Why Not Use Mocks?

Mocks can make:

~~~java
when(entityManager.find(...)).thenReturn(fakeEntity);
~~~

return two objects. Yet mocks do not execute `UPDATE ... WHERE version` SQL, count affected rows, or execute real database transaction commits.

**Mocks test business branches, not ORM/database optimistic locking.**

---

## 7. Fixture Creation and Transaction Cleanup Helpers

Example test class with JUnit 5:

~~~java
package com.example.inventory.test;

import com.example.inventory.domain.InventoryItem;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.OptimisticLockException;
import jakarta.persistence.Persistence;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OptimisticLockIntegrationTest {

    private static EntityManagerFactory emf;

    @BeforeAll
    static void init() {
        emf = Persistence.createEntityManagerFactory(
            "optimistic-lock-test"
        );
    }

    @AfterAll
    static void destroy() {
        if (emf != null && emf.isOpen()) {
            emf.close();
        }
    }

    private Long createFixture(int quantity) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            InventoryItem item = new InventoryItem(
                "SKU-" + java.util.UUID.randomUUID(),
                quantity
            );

            em.persist(item);
            em.flush();

            Long id = item.getId();

            em.getTransaction().commit();
            return id;
        } catch (RuntimeException ex) {
            rollbackIfActive(em);
            throw ex;
        } finally {
            em.close();
        }
    }

    private static void rollbackIfActive(EntityManager em) {
        if (em != null
                && em.isOpen()
                && em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
    }

    private static boolean hasOptimisticLockCause(
            Throwable error) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (current instanceof OptimisticLockException) {
                return true;
            }
        }
        return false;
    }

    // @Test method added below.
}
~~~

Key points:

- The fixture **commits before** the two competing transactions start.
- IDs are not hardcoded; `GenerationType.IDENTITY` may execute INSERT during persist/flush.
- Each test uses a unique SKU.
- Rollback runs whenever a transaction remains active.
- `hasOptimisticLockCause` handles commit-layer wrapping.
- These helpers target **resource-local JPA testing**; never call `em.getTransaction()` on JTA-managed contexts.

## 8. Complete Test: T1 Succeeds, T2 Hits Conflict

Add inside the class above:

~~~java
@Test
void staleSecondTransactionCannotOverwriteFirstCommit() {

    Long id = createFixture(10);

    EntityManager em1 = emf.createEntityManager();
    EntityManager em2 = emf.createEntityManager();

    Long originalVersion;

    try {
        em1.getTransaction().begin();
        em2.getTransaction().begin();

        // Both read before either commits.
        InventoryItem fromT1 =
            em1.find(InventoryItem.class, id);

        InventoryItem fromT2 =
            em2.find(InventoryItem.class, id);

        assertNotNull(fromT1);
        assertNotNull(fromT2);

        assertNotSame(
            fromT1,
            fromT2,
            "Each context must hold an independent instance"
        );

        originalVersion = fromT1.getVersion();

        assertEquals(
            originalVersion,
            fromT2.getVersion(),
            "Both transactions must read version V"
        );

        assertEquals(10, fromT1.getQuantity());
        assertEquals(10, fromT2.getQuantity());

        // Two genuine modifications.
        fromT1.changeQuantity(15);
        fromT2.changeQuantity(7);

        // First transaction wins.
        em1.flush();
        em1.getTransaction().commit();

        // Second transaction still holds stale version V.
        RuntimeException conflict = assertThrows(
            RuntimeException.class,
            () -> {
                em2.flush();
                em2.getTransaction().commit();
            }
        );

        assertTrue(
            hasOptimisticLockCause(conflict),
            "Expected an optimistic lock failure"
        );

    } finally {
        rollbackIfActive(em2);
        rollbackIfActive(em1);

        em2.close();
        em1.close();
    }

    // Use a completely fresh context to inspect database state.
    EntityManager verify = emf.createEntityManager();

    try {
        InventoryItem persisted =
            verify.find(InventoryItem.class, id);

        assertNotNull(persisted);

        assertEquals(
            15,
            persisted.getQuantity(),
            "T2 must not overwrite T1"
        );

        assertNotEquals(
            originalVersion,
            persisted.getVersion(),
            "A committed update must change the version"
        );
    } finally {
        verify.close();
    }
}
~~~

This scenario requires:

- T1 and T2 start independent transactions.
- Both read version V before T1 writes.
- T1 updates quantity to 15 and commits.
- T2 attempts to set quantity to 7 using version V.
- T2 is rejected.
- Final stored data is 15.

**This is an integration test example, not executed output captured in this article.** Running it requires matching persistence unit, database, and dependency configuration.

### 8.1. Why `assertNotSame`?

~~~java
assertNotSame(fromT1, fromT2);
~~~

verifies these are two independent Java objects managed by two separate contexts. If a test accidentally reuses one EntityManager, this assertion exposes the test bug before reaching the optimistic check.

### 8.2. Why `assertEquals(version, version)`?

~~~java
assertEquals(fromT1.getVersion(), fromT2.getVersion());
~~~

confirms both transactions work from **the same version snapshot**. If T2 read the new version after T1 committed, the test would no longer test a stale update.

### 8.3. Why Different Quantities?

~~~java
fromT1.changeQuantity(15);
fromT2.changeQuantity(7);
~~~

Both values differ from the initial value, so the provider marks both entities dirty and emits SQL UPDATEs. If both simply re-assigned `quantity=10`, dirty checking might treat it as a no-op with no optimistic update to test.

### 8.4. Why Reload with a Verification EntityManager?

`fromT2.getQuantity()` may still be 7 after rollback—that is just the mutated Java object state, **not database state**.

A fresh context verifies the truly committed database value. If a second-level cache is enabled, account for cache/invalidation behavior or verify directly against the database when testing physical state strictly.

---

## 9. Errors Can Surface at Flush or Commit

In JPA:

- `changeQuantity(...)` mutates managed state.
- `flush()` synchronizes dirty changes into SQL.
- `commit()` finishes the transaction; providers may flush prior to commit.

An optimistic conflict may be recognized when SQL UPDATE executes during flush, or while completing the transaction, depending on the provider.

| Location | Situation |
| --- | --- |
| `em2.flush()` | Provider emits stale UPDATE and sees zero rows updated |
| `em2.getTransaction().commit()` | Provider flushes/checks at commit, possibly wrapping the exception |
| Intervening JPQL query | AUTO flush may occur before SELECT |
| `em.lock(entity, OPTIMISTIC)` | Version checking may be deferred per locking semantics |

Therefore the test uses:

~~~java
RuntimeException error = assertThrows(
    RuntimeException.class,
    () -> {
        em2.flush();
        em2.getTransaction().commit();
    }
);
~~~

Then **checks the cause chain** so arbitrary RuntimeExceptions are never treated as optimistic conflicts.

### 9.1. `OptimisticLockException` and `RollbackException`

Common types:

~~~java
jakarta.persistence.OptimisticLockException
jakarta.persistence.RollbackException
~~~

One implementation may throw `OptimisticLockException` directly; another may throw `RollbackException` at commit wrapping an optimistic cause.

A test **should not assert strictly one top-level class** if portability across providers/versions is desired. At the same time, it **must never accept arbitrary errors** like SQL syntax, connection timeout, missing column, or constraint violations.

### 9.2. Checking the Cause-Chain Helper

~~~java
private static boolean hasOptimisticLockCause(
        Throwable error) {
    for (Throwable t = error; t != null; t = t.getCause()) {
        if (t instanceof OptimisticLockException) {
            return true;
        }
    }
    return false;
}
~~~

This checks at the **direct JPA layer**. In Spring, the framework may translate exceptions to classes such as `ObjectOptimisticLockingFailureException`; service-layer tests should assert against that layer's contract.

## 10. Why Not Flush T2 Before T1 Commits?

A tricky interleaving:

~~~text
T1 reads V
T2 reads V
T1.flush()  -> UPDATE, holds row lock
T2.flush()  -> UPDATE same row while T1 is uncommitted
~~~

T2 may **block on the row lock**, or hit a lock timeout, deadlock, or serialization error. That is not necessarily the `@Version` stale check the test aims to prove.

To test stale optimistic versions deterministically:

1. T1 and T2 both read V.
2. T1 flushes and **commits successfully**.
3. Only afterward does T2 attempt to flush/commit.

Once T1 commits, T2 evaluates the stale version against current committed state without hanging on T1's row lock.

### 10.1. Database Isolation Can Affect Errors

Under stricter isolation levels such as `REPEATABLE READ` or `SERIALIZABLE`, some databases raise concurrent-update or serialization errors rather than following `READ COMMITTED`'s version-predicate update path.

Never claim every database returns the exact same exception class or SQLState. For tests focused on `@Version`, choose a defined provider, database, and isolation level, observe generated SQL, and assert meaningful errors.

---

## 11. Three Control Scenarios

To fully understand optimistic locking, test both conflicting and non-conflicting cases.

### 11.1. Scenario A — T1 Wins, T2 Stale

~~~text
T1 reads V
T2 reads V
T1 updates/commits -> V'
T2 updates -> conflict
Final DB = T1
~~~

This is the **primary test**.

### 11.2. Scenario B — T2 Wins, T1 Stale

~~~text
T1 reads V
T2 reads V
T2 updates/commits -> V'
T1 updates -> conflict
Final DB = T2
~~~

Optimistic locking does not favor a transaction named T1 or T2; **whichever writes successfully first** against the matching version wins.

### 11.3. Scenario C — Two Valid Sequential Updates

~~~text
T1 reads V
T1 updates/commits -> V'
T2 reads V'
T2 updates/commits -> V''
~~~

No stale version occurs. Both transactions succeed.

Takeaway: **two transactions editing the same ID is not enough to trigger a conflict**. *Both must read the same old version.*

## 12. No-Op Changes May Skip Generating an Update

If the application calls:

~~~java
item.changeQuantity(item.getQuantity());
~~~

the value has not changed. The provider may omit SQL UPDATE because the entity is not dirty, yielding no stale UPDATE error.

In tests, choose two distinct new values different from the fixture:

~~~java
int original = 10;
int t1Value = 15;
int t2Value = 7;
~~~

If you need version checking even when fields do not change, look at `OPTIMISTIC` / `OPTIMISTIC_FORCE_INCREMENT` lock modes under JPA semantics—a separate use case from dirty-update conflicts.

## 13. Always Roll Back After the Exception

Never do:

~~~java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    // Ignore, proceed to commit.
}

em.getTransaction().commit();
~~~

After an optimistic failure, the transaction may be rollback-only or unfit for commit. Persistence context data may be stale, and mutated Java fields remain on the in-memory object.

Correct handling:

~~~java
try {
    em.flush();
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
~~~

When retrying, **never reuse the failed transaction or context**. Open a fresh unit of work, reload fresh state, and re-evaluate business rules from scratch.

### 13.1. Rollback Does Not Revert Java Objects

After rollback:

~~~java
fromT2.getQuantity(); // May still be 7.
~~~

Meanwhile the DB holds 15. Never infer database state from objects that participated in a failed transaction.

## 14. Spring `@Transactional`: Transaction Scope Caveats

In Spring, service methods typically use:

~~~java
@Transactional
public void changeQuantity(Long id, int quantity) {
    InventoryItem item = em.find(
        InventoryItem.class,
        id
    );
    item.changeQuantity(quantity);
}
~~~

Calling this twice within **the same transaction** does not create two competing transactions. Moreover, annotating a test method itself with `@Transactional` can wrap setup, act, and assert inside one single context, invalidating the test.

Control transactions explicitly via:

- Two calls across service proxies with genuinely distinct boundaries.
- `TransactionTemplate` or `REQUIRES_NEW` propagation.
- Two independent `RESOURCE_LOCAL` EntityManagers as in the primary test.
- Multi-threaded integration tests where each thread obtains its own transaction manager scope.

### 14.1. Spring Exception Translation

When optimistic exceptions pass through Spring JPA/repository/transaction infrastructure, you may observe:

~~~java
org.springframework.orm.ObjectOptimisticLockingFailureException
~~~

or related subtypes/wrappers depending on versions and providers. Service-layer tests should assert against the framework's exception contract; direct JPA tests inspect JPA optimistic causes.

### 14.2. Self-Invocation Disables `REQUIRES_NEW`

~~~java
@Service
class InventoryService {

    @Transactional
    public void outer() {
        inner(); // May bypass the Spring proxy.
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void inner() {
    }
}
~~~

With Spring proxy-based AOP, internal `this.inner()` calls usually bypass transactional advice and **do not start a new transaction**.

To test accurately, use two separate beans, invoke through proxies, or use `TransactionTemplate`.

## 15. Spring `TransactionTemplate`: Interleaving on the Same Test Thread

You can create an outer transaction T1 and an inner transaction T2 using `REQUIRES_NEW`:

~~~java
TransactionTemplate outer =
    new TransactionTemplate(transactionManager);

outer.setPropagationBehavior(
    TransactionDefinition.PROPAGATION_REQUIRED
);

TransactionTemplate inner =
    new TransactionTemplate(transactionManager);

inner.setPropagationBehavior(
    TransactionDefinition.PROPAGATION_REQUIRES_NEW
);
~~~

Test structure example:

~~~java
RuntimeException conflict = assertThrows(
    RuntimeException.class,
    () -> outer.executeWithoutResult(outerStatus -> {

        // T1 begins, reads version V.
        InventoryItem first =
            em.find(InventoryItem.class, id);

        first.changeQuantity(15);

        // Suspend T1 and run T2 in its own context.
        inner.executeWithoutResult(innerStatus -> {
            InventoryItem second =
                em.find(InventoryItem.class, id);

            second.changeQuantity(7);

            // Inner commits before returning to T1.
        });

        // T1 still holds version V, now stale.
        em.flush();
    })
);
~~~

Here T2 **wins** and T1 goes stale. This pattern works only when `em` is a Spring-managed transaction-scoped proxy and `JpaTransactionManager` and persistence contexts are properly configured. `REQUIRES_NEW` typically demands an independent connection/transaction; too small a connection pool can block or starve.

Inspect the thrown exception's Spring/JPA cause chain after `assertThrows`, and verify database state in a separate fresh transaction to confirm T2's committed update.

**Never reuse `RESOURCE_LOCAL` `em.getTransaction()` helpers in Spring-managed transaction code.**

## 16. When Should You Test with Two Real Threads?

A multi-threaded test adds value when proving:

- Two requests genuinely acquire two JDBC connections.
- The transaction manager binds contexts per thread correctly.
- Connection pool sizing and timeouts handle real concurrency.
- Request metrics/responses behave properly under concurrent calls.
- Database blocking behavior under real load.

However, multi-threading **is not mandatory** just to verify `@Version` stale-write detection.

### 16.1. Never Use `Thread.sleep` as a Synchronization Point

Incorrect:

~~~java
Thread.sleep(200);
~~~

hoping T1 committed before T2. CPU load, CI noise, driver behavior, and database latency make timing unstable.

Use synchronization primitives:

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch firstCommitted = new CountDownLatch(1);
~~~

Control flow:

~~~text
Thread T1                      Thread T2
---------                      ---------
Begin tx                       Begin tx
Find item/version V            Find item/version V
bothRead.countDown             bothRead.countDown
await bothRead                 await bothRead
quantity = 15                  await firstCommitted
flush/commit
firstCommitted.countDown  ---> quantity = 7
                               flush/commit -> conflict
~~~

These steps are **pseudocode** showing schedule coordination, omitting complete exception handling. A real test needs:

- `await(timeout, TimeUnit.SECONDS)` to avoid hangs.
- `Future.get(timeout)` to propagate worker-thread errors.
- Each thread creating and closing its **own EntityManager**.
- `try/finally` guaranteeing rollback and context close.
- Counting down latches in `finally` if one branch fails so the peer thread never deadlocks forever.
- `ExecutorService.shutdownNow()` / `awaitTermination` in cleanup.
- Never sharing an EntityManager across threads.

### 16.2. Do Not Confuse Race Scheduling with JPA Bugs

If a concurrent test passes intermittently, check first:

- Did both read before either committed?
- Is an EntityManager shared accidentally?
- Are caches or fixtures causing mismatched versions?
- Did an unexpected flush happen before the barrier?
- Did T2 actually wait for T1 to commit, or only wait for T1 to flush?

Concurrency tests must **coordinate state explicitly**, rather than spawning threads to see what happens by chance.

---

## 17. `@Version` and `LockModeType.OPTIMISTIC`

JPA supports lock modes such as:

~~~java
LockModeType.OPTIMISTIC
LockModeType.OPTIMISTIC_FORCE_INCREMENT
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
~~~

Example:

~~~java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.OPTIMISTIC
);
~~~

`OPTIMISTIC` requests version verification per JPA semantics. `OPTIMISTIC_FORCE_INCREMENT` additionally requests incrementing the version appropriately, useful when an aggregate root needs a version bump even when scalar root fields did not become dirty normally.

Still, the core test **does not require** explicit lock modes: an entity with `@Version`, mutated managed state in both contexts, and flushing suffice to verify normal optimistic updates.

### 17.1. Never Use `PESSIMISTIC_WRITE` in an Optimistic Test

If T1 reads with `PESSIMISTIC_WRITE`, the database can hold a row lock blocking T2 from reading or writing. That tests **pessimistic locking / lock timeouts**, not pure stale-version detection.

Keep both topics separate so test results stay unambiguous.

## 18. Detached Entities and `merge()` Can Also Trigger Conflicts

One request reads an entity at `version=3` and detaches it. Another updates the entity to `version=4`. The first request sends back the edited detached entity and calls:

~~~java
em.merge(detachedItem);
~~~

The provider can detect the stale optimistic version at merge, flush, or commit depending on implementation and state.

Write dedicated tests whenever an app genuinely uses detached merging:

- Does the request DTO or detached entity retain the old version?
- Does mapping accidentally overwrite or drop the version?
- Could merge overwrite unintended fields?
- Does the transaction roll back on conflict?
- How is the exception translated to an API response?

**`merge` does not automatically "merge two users' intents."** It merely synchronizes detached entity state and requires an explicit concurrency and business strategy.

## 19. HTTP APIs and `expectedVersion`

An item update API might accept:

~~~json
{
  "itemId": 101,
  "newQuantity": 7,
  "expectedVersion": 3
}
~~~

The service can:

1. Authenticate the caller and authorization to edit the item.
2. Load the managed entity.
3. Compare client `expectedVersion` against the current version.
4. Apply the modification.
5. Flush/commit so JPA guards against races up until write time.
6. Return the new version or conflict response.

Initial check example:

~~~java
if (!request.expectedVersion().equals(
        item.getVersion())) {
    throw new ConcurrentUpdateException();
}

item.changeQuantity(request.newQuantity());
~~~

**Java version comparison alone is not enough.** Another transaction may commit right after the comparison; `@Version` remains the guard at database write time.

In REST, `409 Conflict` fits state conflicts well. For APIs using ETag and `If-Match`, `412 Precondition Failed` matches HTTP contracts. Never map every database `RuntimeException` blindly to `409`.

## 20. Retries: Only When Business Intent Allows

After conflict:

~~~text
T2: rollback
    |
    v
Open fresh context + transaction
    |
    v
Read current quantity/version
    |
    v
Recompute business command
    |
    v
Attempt update/commit
~~~

Yet **never retry blindly**.

Suppose T2 originally read `quantity=10` intending to decrease by 3:

- If the request meant "**set quantity = 7**", blindly writing 7 after T1 raised it to 15 discards T1's intent.
- If the request meant "**decrease by 3 if enough stock**", retrying can reload 15 and adjust down to 12 if the invariant still holds.

Therefore retries need:

- A new transaction and persistence context per attempt.
- Bounded attempt limits.
- Distinguishing optimistic conflicts from other errors.
- Re-checking business rules against fresh state.
- Idempotency or side-effect safeguards.
- Conflict/retry metrics.

Never retry inside a rollback-only transaction.

---

## 21. When Two Transactions Modify Child Entities

Suppose `PurchaseOrder` has `@Version`, while two transactions edit two different `OrderLine` instances.

`@Version` on the order root **does not automatically guarantee** the root version advances when only child rows change. Behavior depends on ownership, mapping, provider, and operation type.

If an invariant spans the aggregate root, choose a clear strategy:

- Version each child individually if child updates are independent.
- Require root optimistic locking / version bumps for operations that must serialize per aggregate.
- Use `OPTIMISTIC_FORCE_INCREMENT` when appropriate.
- Enforce database constraints or atomic DML for critical invariants.
- Write dedicated integration tests covering multi-child concurrent edits.

**This lesson's test proves two transactions updating the same versioned entity; it does not imply every mutation in an object graph causes a root conflict.**

## 22. Bulk JPQL/Native UPDATE Can Bypass Automatic Version Checks

Bulk JPQL example:

~~~java
em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = :quantity
    WHERE i.id = :id
    """
)
.setParameter("quantity", 7)
.setParameter("id", id)
.executeUpdate();
~~~

Bulk DML is not equivalent to loading a managed entity and dirty-checking `@Version`. It neither adds version predicates nor increments versions automatically like managed updates do.

If the same table accepts bulk or native writes, testing optimistic locking with two managed entities **does not automatically protect** those other write paths.

For numeric versions, an explicit compare-and-set JPQL update can be written:

~~~jpql
UPDATE InventoryItem i
SET i.quantity = :quantity,
    i.version = i.version + 1
WHERE i.id = :id
  AND i.version = :expectedVersion
~~~

After `executeUpdate()`, zero affected rows signals no row matched; the service must distinguish missing entities, missing permissions, and version conflicts according to business rules. Test this per provider/dialect, noting it does not update already-loaded managed entities automatically.

### 22.1. Never Drop the Version Predicate in SQL

If a provider generates:

~~~sql
WHERE id = ? AND version = ?
~~~

never try to "optimize performance" by writing an UPDATE omitting the version check on the same workflow while expecting optimistic locking to keep working.

## 23. Reading SQL Logs to Verify Behavior

In Hibernate 6 development/test environments:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Hibernate 5 commonly uses a different bind logger namespace:

~~~properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
~~~

Illustrative log:

~~~text
T1:
  SELECT ... FROM inventory_items WHERE id = ?
  UPDATE inventory_items
     SET quantity = ?, version = ?
   WHERE id = ? AND version = ?
  affected rows = 1

T2:
  SELECT ... FROM inventory_items WHERE id = ?
  UPDATE inventory_items
     SET quantity = ?, version = ?
   WHERE id = ? AND version = ?
  affected rows = 0
  OptimisticLockException
~~~

This is **not actual captured test output**; it merely illustrates the evidence to inspect. Exact SQL formatting, bindings, and aliases vary by provider and database.

Combine SQL inspection with assertions checking:

- Both reads observed the same initial version.
- The UPDATE used a version predicate.
- T1 committed and T2 hit conflict.
- The database retains T1's committed change.

Never enable raw bind logging containing personal or sensitive data in uncontrolled production environments.

## 24. Do Not Lumping All Concurrency Errors Together

| Symptom | Possible Cause | How to Distinguish |
| --- | --- | --- |
| JPA throws `OptimisticLockException` | Stale version / entity update | Check version, update count, cause |
| Lock timeout | Row lock held too long | Check flush/commit ordering and DB locks |
| Deadlock | Two transactions acquired locks in opposite order | Inspect DB deadlock report |
| Serialization failure | Isolation/snapshot disallows commit history | Check SQLState, isolation, driver |
| Unique constraint violation | Two transactions inserted/updated duplicate keys | Do not treat as optimistic locking |
| Connection timeout | Exhausted pool, slow DB, or lost connection | Check pool and transport |
| `UnexpectedRollbackException` | Transaction was marked rollback-only | Inspect root cause |
| No exception, no UPDATE | Entity wasn't dirty or operation was no-op | Inspect entity state and flushed SQL |

Tests writing:

~~~java
assertThrows(RuntimeException.class, operation);
~~~

without verifying exception type/cause easily produce **false positives**. Declare success only when the true conflict mechanism is proven.

---

## 25. Test on Your Target Database, Not Just H2

H2 is convenient for basic JPA checks, yet never fully substitutes for PostgreSQL, MySQL, Oracle, or SQL Server on:

- Isolation levels.
- Row locking and wait behavior.
- JDBC driver error codes.
- Schema generation.
- Version column types.
- SQL rendering and dialects.
- Connection and transaction semantics.

If production runs PostgreSQL, run critical optimistic locking tests at least once against a supported PostgreSQL version, such as in CI integration tests or Testcontainers.

Never assume a green H2 run guarantees identical SQLStates or exception behavior on production databases.

## 26. Controlling Caches and Fixtures

The first-level cache stores managed entities inside an `EntityManager`. If a test creates a fixture and continues using the **same context**, it reads from memory instead of the database, defeating having two independent snapshots.

Reliable sequence:

1. Create the fixture in its own transaction.
2. Commit the fixture.
3. Close the fixture EntityManager.
4. Open fresh **em1** and **em2**.
5. Have both read the same ID and version.
6. Let T1 commit first, then let T2 attempt its stale update.
7. Clean up both contexts.
8. Re-read using a fresh **verify EntityManager**.

If a second-level cache is active, verify post-commit invalidation semantics. When testing physical database state strictly, query via a new connection or explicitly manage cache scope.

## 27. Common Testing Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Two `find` calls on one `EntityManager` | Returns one shared managed instance | Use two EntityManagers |
| T2 reads after T1 commits | T2 is not stale | Both read before either commits |
| T2 flushes while T1 still holds a row lock | Lock blocking/timeout instead of version conflict | Commit T1 before flushing T2 |
| Asserting only `RuntimeException` | False positives | Verify optimistic cause chain |
| Asserting `fromT2.getQuantity()` directly | Reads rolled-back in-memory object | Reload via a fresh verify context |
| Forgetting to commit the fixture | Competing transactions cannot read consistent fixture | Commit fixture first |
| Reusing the same SKU across tests | Unique constraint / cross-test pollution | Generate unique fixtures |
| Assigning the exact old value | No dirty UPDATE generated | Assign two distinct new values |
| Missing `@Version` mapping | No version protection | Fix entity mapping / schema |
| Hardcoding `version == 0` check | Fragile across providers/init | Compare dynamically read initial version |
| Putting `@Transactional` on the Spring test method | Runs everything in one transaction | Coordinate transactions explicitly |
| Self-invocation bypassing `REQUIRES_NEW` | No second transaction T2 starts | Use separate bean/proxy or `TransactionTemplate` |
| Using `sleep` to force races | Flaky tests | Use latches/barriers with timeouts |
| Sharing an `EntityManager` across two threads | Unsafe concurrency, corrupted context | Dedicated EM per thread |
| Reusing failed T2 context after exception | Stale state / rollback-only transaction | Roll back, close, open fresh |
| Testing bulk UPDATE like managed UPDATE | Bypasses automatic `@Version` | Test explicit CAS SQL/version handling separately |
| T1/T2 edit different children | Does not automatically conflict at root | Design aggregate locking explicitly |
| Testing on a different DB than production | Divergent exceptions and isolation | Run integration tests on target DBMS |

## 28. Practice Exercises with Solutions

### Exercise 1. Is This Two Transactions?

~~~java
InventoryItem a = em.find(InventoryItem.class, id);
InventoryItem b = em.find(InventoryItem.class, id);
~~~

**Answer:** No. Both variables belong to the same persistence context and usually reference the exact same managed instance. Testing conflicts requires independent contexts and transactions.

### Exercise 2. T2 Reads After T1 Commits

**Answer:** T2 sees the new version and writes validly. A stale-update test must ensure T2 reads V before T1 commits.

### Exercise 3. `UPDATE WHERE` Version Mismatch

Database holds version 4; T2 updates with `version = 3`.

**Answer:** The UPDATE affects 0 rows, and the provider raises an optimistic conflict.

### Exercise 4. Exception at Flush

**Answer:** Expected. Flush emits SQL and runs version checks. Never assume exceptions occur only at commit.

### Exercise 5. Commit Throws `RollbackException`

**Answer:** Inspect the cause chain for `OptimisticLockException` or framework translation. Never treat wrapper exceptions as disproving an optimistic conflict.

### Exercise 6. Lock Timeout Instead of `OptimisticLockException`

**Answer:** T2 likely flushed while T1 remained uncommitted holding a row lock. Separate DB lock contention from stale version checks.

### Exercise 7. T2's Java Object Still Holds `quantity=7`

**Answer:** The Java object keeps values assigned prior to rollback. Query DB via a fresh context for true persisted state.

### Exercise 8. T1 Edits `name`, T2 Edits `quantity` on the Same Entity

**Answer:** On one versioned row, if both produce managed UPDATEs, stale T2 still conflicts even though they changed different fields.

### Exercise 9. Setter Assigns Unchanged Value

**Answer:** The provider may skip UPDATE because the entity is not dirty. Conflict tests require real state changes.

### Exercise 10. Spring Self-Invocation

**Answer:** `this.innerRequiresNew()` may bypass the transaction proxy. Use another bean/proxy or `TransactionTemplate`.

### Exercise 11. Multi-Threading and `Thread.sleep`

**Answer:** Unreliable. Use `CountDownLatch`/`CyclicBarrier` with timeouts and error propagation.

### Exercise 12. Retrying Inside the Failed Transaction

**Answer:** Unsafe. Roll back, open a fresh context and transaction, reload current version, and reapply the command if valid.

### Exercise 13. Retrying a "Set Quantity" Command

**Answer:** Never blindly overwrite another user's update. Client confirmation may be required.

### Exercise 14. Retrying a "Decrease Quantity" Command

**Answer:** Can recompute against fresh state if stock suffices, with bounded retries and idempotent side effects.

### Exercise 15. Bulk JPQL UPDATE

**Answer:** Not equivalent to dirty-checked `@Version` updates. Use explicit version predicates/increments or managed entity writes when concurrency control is needed.

### Exercise 16. Two Different Child Entities

**Answer:** Root version does not necessarily increment when only child rows are updated. Choose an explicit root/aggregate locking strategy.

### Exercise 17. Green on H2, Red on PostgreSQL

**Answer:** DBMS isolation, drivers, and dialects differ. Test against target PostgreSQL to confirm real behavior.

### Exercise 18. Test Asserts Only That an Exception Was Thrown

**Answer:** Insufficient. Assert matching initial versions, an optimistic exception cause, and intact committed DB state from the winner.

## 29. Two-Transaction Testing Checklist

Before marking the test complete:

1. Is the entity's `@Version` validly mapped?
2. Is the version column present in the schema?
3. Did the fixture commit before competing transactions started?
4. Do T1 and T2 use genuinely separate EntityManagers?
5. Do T1 and T2 use separate transactions?
6. Did both read the same ID and initial version V?
7. Did `assertNotSame` confirm two Java instances?
8. Did both create dirty state?
9. Did T1 commit before T2 flushed?
10. Are exceptions asserted against optimistic cause/wrappers?
11. Does the test avoid falsely accepting lock timeouts or SQL syntax errors?
12. Is T2 rolled back and its context closed?
13. Are failed transactions never reused?
14. Does verification run inside a fresh context?
15. Does final DB state preserve T1's change?
16. Did the post-T1 version differ from V?
17. Does the test avoid `sleep`/timing races?
18. In Spring, does propagation actually open two contexts?
19. Are pool size and isolation suitable for the test?
20. Does the test run cleanly on a production-compatible DBMS?
21. Are caches/fixtures prevented from hiding SQL?
22. Are bulk/native write paths evaluated separately?
23. Does the API define a clear conflict/retry policy?
24. Do Java setters refrain from manually altering version?
25. Do parallel tests isolate their own data without fixture contention?

## 30. Summary

Testing optimistic locking in JPA is not "modify an entity twice and check for an exception." It is a **coordinated, ordered multi-transaction scenario**.

~~~text
Fixture quantity=10, version=V (committed)
                    |
            +-------+-------+
            |               |
            v               v
          T1.begin        T2.begin
          find(id) V      find(id) V
            |               |
            v               v
          quantity=15    quantity=7
            |               |
            v               |
          flush             |
          commit            |
          version -> V'     |
            |               v
            +----------> T2 flush/commit
                            |
                            v
                    Optimistic conflict
                            |
                            v
                     rollback/close
                            |
                            v
                  New EntityManager.find(id)
                            |
                            v
                quantity=15, version=V'
~~~

Most important rules:

- **`@Version` detects stale writes**; it does not lock rows at read time.
- Two `find` calls in one persistence context **are not two competing transactions**.
- Both T1 and T2 must read **the same version before T1 commits**.
- Commit T1 first, then flush/commit T2 to avoid confusing version conflicts with DB row locks.
- Optimistic exceptions may surface at `flush` or `commit` and may be wrapped.
- After conflict, always roll back and discard the failed context.
- Verify **database state from a fresh EntityManager**, not fields left on a rolled-back Java object.
- Retries need a new unit of work and must respect **business intent**, avoiding blind overwrites.
- Bulk SQL, child updates, and pessimistic locks require dedicated tests.

**A sound optimistic locking test proves three things: two transactions read the same version, the stale transaction is rejected, and the winning transaction's committed change remains intact in the database.**
