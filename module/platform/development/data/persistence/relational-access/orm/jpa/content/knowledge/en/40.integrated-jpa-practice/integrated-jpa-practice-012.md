# Bulk Updates and Re-Synchronizing the Persistence Context in JPA

In JPA applications, the familiar update pattern is loading an entity via `EntityManager.find()`, mutating fields on the **managed** object, and letting dirty checking issue SQL at `flush()` or commit. However, when changing status across 50,000 orders, loading every entity one by one incurs heavy query, memory, and latency costs. **JPQL bulk `UPDATE`** updates many rows directly in a single statement.

The critical trade-off of a bulk `UPDATE` is: **database rows change, yet managed entity instances sitting in the persistence context do not automatically update alongside them**. An object may still report stale values; calling `find()` again inside the same `EntityManager` may return that exact stale instance from the first-level cache. Continuing without re-synchronizing risks wrong business decisions, overwritten data, or optimistic lock conflicts.

This lesson belongs to the **Integrated Practice** chapter of **Data Persistence Relational Access ORM JPA**. We will follow this workflow:

```text
Seed sample data and open a transaction
             |
             v
Load Order -> managed entity in L1 cache
             |
             v
JPQL bulk UPDATE directly against the database
             |
             v
Database holds new state while managed state stays stale
             |
       +-----+----------------------+
       |                            |
       v                            v
refresh(managed)            flush() -> clear()
keeps object reference       drops stale managed objects
       |                            |
       v                            v
Fresh state on object       find/query builds fresh managed state
       +------------+---------------+
                    |
                    v
       Version/audit/tenant/transaction checks
                    |
                    v
       Commit and read back via fresh context
```

**Goals after this lesson:** understand precisely how bulk SQL differs from managed updates and JDBC batching; know when to use `refresh`, `clear`, and `detach`; flush pending edits properly with `flush`; configure Spring Data JPA `@Modifying`; handle `@Version`, callbacks, auditing, caches, concurrency, and rollbacks; and implement a tested, safe batch job.

---

## 1. Business Scenario

A multi-tenant system follows this order lifecycle:

```text
NEW ----reconciled----> READY ----shipped----> SHIPPED
  \
   \----cancelled---------------------------> CANCELLED
```

A job for tenant 10 needs to transition all **`NEW → READY`** orders. Suppose our fixture contains:

| Order ID | Tenant | Initial Status | Total |
|---|---:|---|---:|
| 101 | 10 | NEW | 100.00 |
| 102 | 10 | NEW | 200.00 |
| 103 | 10 | READY | 300.00 |
| 201 | 20 | NEW | 400.00 |

After the job runs, 101 and 102 must be `READY`; 103 stays `READY`; and 201 belonging to the other tenant stays `NEW`.

For one Order, regular code looks like:

```java
CustomerOrder order =
    em.find(CustomerOrder.class, orderId);

order.markReady(Instant.now());
```

For many Orders, bulk DML looks like:

```java
int count = em.createQuery(
        """
        UPDATE CustomerOrder o
        SET o.status = :ready,
            o.updatedAt = :now
        WHERE o.tenantId = :tenantId
          AND o.status = :expected
        """
    )
    .setParameter("ready", OrderStatus.READY)
    .setParameter("now", Instant.now())
    .setParameter("tenantId", 10L)
    .setParameter("expected", OrderStatus.NEW)
    .executeUpdate();
```

On the isolated fixture, `count` is expected to be 2. In production, concurrency can change the set of eligible rows between checks; never assume an invariant fixed affected count.

---

## 2. Comparing Managed Updates, JDBC Batching, and JPQL Bulk UPDATE

| Update Style | Mechanism | Key Consequences |
|---|---|---|
| Managed entity update | Load then mutate Java object | Dirty checking, callbacks, lifecycle versioning |
| JDBC batching | Batches multiple statements sharing one SQL shape | Applies across multiple managed INSERT/UPDATEs |
| JPQL bulk UPDATE | Single modification query affecting many rows | Bypasses per-managed-entity lifecycle |
| Native SQL UPDATE | Direct dialect SQL | Does not sync persistence context automatically |

**JPQL bulk `UPDATE` is not an implicit loop calling domain setters on each object.** The database updates rows and indexes matching the condition directly without the provider materializing matching entities into the persistence context.

A bulk SQL statement reduces round trips and heap pressure, yet still acquires DB locks, generates WAL/redo logs, maintains indexes, and pays commit cost. Updating millions of rows in one giant statement can block far longer than chunked smaller transactions.

### 2.1. When Should You Use Bulk Updates?

- Updating the same columns across many rows matching a clear predicate.
- Per-entity domain callbacks and cascades are unnecessary.
- Loading the full entity graph is unnecessary to decide eligibility.
- Versioning, auditing, and cache invalidation are explicitly planned.

### 2.2. When Should You Use Managed Updates?

- Transitions require per-entity domain validation.
- Cascades, `orphanRemoval`, or entity lifecycle callbacks are needed.
- Provider-managed optimistic locking (`@Version`) is relied upon.
- Exact per-entity changes and per-entity domain events are needed.
- Entity counts are modest or entities are already loaded in the persistence context.

---

## 3. Persistence Context and Identity Map

Within a single `EntityManager`, one persistent identity maps to a single managed Java instance:

```java
CustomerOrder a =
    em.find(CustomerOrder.class, 101L);

CustomerOrder b =
    em.find(CustomerOrder.class, 101L);

assertSame(a, b);
```

`find()` returns the managed instance from the **first-level cache (L1)** without necessarily issuing a new SQL `SELECT`.

### 3.1. Dirty Checking

When mutating a managed entity, the JPA provider tracks persistent property diffs and emits needed `UPDATE`s on flush.

### 3.2. Bulk Updates Never Notify Already-Loaded Objects

If bulk SQL flips row 101 to `READY`, `a.getStatus()` can still return `NEW`. JPA does not scan every entity in L1 to patch their fields.

### 3.3. L1 Differs from L2 and Query Cache

`EntityManager.clear()` clears only the current persistence context. Second-level and query caches (when enabled) follow separate provider-dependent invalidation contracts.

---

## 4. Sample Lab Entity

```java
package com.example.orders;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "customer_order",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_tenant_request",
        columnNames = {"tenant_id", "request_id"}
    ),
    indexes = @Index(
        name = "ix_order_tenant_status",
        columnList = "tenant_id, status"
    )
)
public class CustomerOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "request_id", nullable = false)
    private String requestId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Column(nullable = false, precision = 16, scale = 2)
    private BigDecimal total;

    @Column(name = "updated_at")
    private Instant updatedAt;

    @Version
    private long version;

    @Transient
    private int preUpdateCalls;

    protected CustomerOrder() {}

    public CustomerOrder(
            Long tenantId,
            String requestId,
            BigDecimal total) {
        this.tenantId = tenantId;
        this.requestId = requestId;
        this.total = total;
        this.status = OrderStatus.NEW;
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getRequestId() { return requestId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotal() { return total; }
    public Instant getUpdatedAt() { return updatedAt; }
    public long getVersion() { return version; }
    public int getPreUpdateCalls() {
        return preUpdateCalls;
    }

    public void markReady(Instant now) {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW order can become READY"
            );
        }
        status = OrderStatus.READY;
        updatedAt = now;
    }

    public void changeTotal(BigDecimal newTotal) {
        if (newTotal == null ||
            newTotal.signum() < 0) {
            throw new IllegalArgumentException(
                "Total must be nonnegative"
            );
        }
        total = newTotal;
    }

    @PreUpdate
    void beforeUpdate() {
        preUpdateCalls++;
    }
}
```

```java
public enum OrderStatus {
    NEW, READY, SHIPPED, CANCELLED
}
```

### 4.1. Purpose of Each Field

`tenantId` defines data isolation scope; `requestId` supports business operation idempotency; `status` drives state transitions; `updatedAt` stores metadata; `@Version` enforces concurrency checks; `preUpdateCalls` is a `@Transient` counter observing callbacks.

### 4.2. `IDENTITY` Does Not Alter the Core Lesson

If your target database uses `SEQUENCE`, adjust the generation strategy and test DDL accordingly. Stale state behavior after bulk DML does not depend on `IDENTITY` vs. `SEQUENCE`.

### 4.3. Domain Methods Are Not Executed by Bulk Queries

A bulk query never calls `markReady()`. If that method checks payment, stock, or ACL rules, enforce equivalent invariants inside your SQL predicates/transaction or stick to managed updates.

---

## 5. Reference Schema

Example for a dialect supporting identity columns:

```sql
CREATE TABLE customer_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_id VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total NUMERIC(16,2) NOT NULL,
    updated_at TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT uk_order_tenant_request
      UNIQUE (tenant_id, request_id),

    CONSTRAINT ck_order_total
      CHECK (total >= 0)
);

CREATE INDEX ix_order_tenant_status
ON customer_order (tenant_id, status);
```

This DDL is illustrative, not universally portable across every DBMS. Keep the `@Version` column aligned with your ORM mapping and schema migrations.

### 5.1. Unique Business Key

Two create requests for different Orders get distinct generated IDs; `UNIQUE(tenant_id, request_id)` protects business idempotency on client retries.

### 5.2. Never Generate Production Schemas with `create-drop`

Production schemas belong in reviewed migrations. Entity annotations never replace verifying actual database constraints.

---

## 6. Transaction Helper for Integration Tests

The tests below use JUnit 5, `EntityManagerFactory`, and a helper for `RESOURCE_LOCAL`:

```java
import jakarta.persistence.*;
import java.util.function.Function;

public final class JpaTestTx {

    private JpaTestTx() {}

    public static <T> T committed(
            EntityManagerFactory emf,
            Function<EntityManager, T> work) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            T value = work.apply(em);

            tx.commit();
            return value;
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
```

With Spring- or JTA-managed `EntityManager`s, the container/framework owns the transaction—do not call `EntityManager.getTransaction()` directly as in `RESOURCE_LOCAL`.

Fixture helper inside the test class:

```java
Long createNewOrder(long tenantId) {
    return JpaTestTx.committed(emf, em -> {
        CustomerOrder order = new CustomerOrder(
            tenantId,
            "test-" + UUID.randomUUID(),
            new BigDecimal("100.00")
        );

        em.persist(order);
        em.flush();

        return order.getId();
    });
}
```

`emf` is created and closed by the test lifecycle. Use unique request keys and an isolated database/schema so affected row counts remain independent across tests.

---

## 7. Step A: Standard Managed Update

```java
@Test
void managedUpdate_changesJavaStateAndDatabase() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder order =
            em.find(CustomerOrder.class, id);

        assertEquals(
            OrderStatus.NEW,
            order.getStatus()
        );

        order.markReady(Instant.now());

        assertEquals(
            OrderStatus.READY,
            order.getStatus()
        );

        em.flush();

        assertTrue(
            order.getPreUpdateCalls() >= 1
        );

        return null;
    });

    OrderStatus stored = JpaTestTx.committed(
        emf,
        em -> em.find(
            CustomerOrder.class, id
        ).getStatus()
    );

    assertEquals(OrderStatus.READY, stored);
}
```

### 7.1. Key Takeaways

The Java getter updates immediately because the domain method mutated the object. After flush/commit, the database updates per entity lifecycle, invoking `@PreUpdate` prior to the `UPDATE`.

### 7.2. Never Treat Getters as Proof of Commit

Asserting status inside the same transaction proves nothing if the transaction rolls back afterward. This test explicitly opens a fresh transaction to verify committed state.

---

## 8. Step B: Scoped JPQL Bulk `UPDATE`

```java
int promoteNewOrders(
        EntityManager em,
        long tenantId,
        Instant now) {

    return em.createQuery(
            """
            UPDATE CustomerOrder o
            SET o.status = :ready,
                o.updatedAt = :now
            WHERE o.tenantId = :tenantId
              AND o.status = :expected
            """
        )
        .setParameter("ready", OrderStatus.READY)
        .setParameter("now", now)
        .setParameter("tenantId", tenantId)
        .setParameter("expected", OrderStatus.NEW)
        .executeUpdate();
}
```

### 8.1. `TransactionRequiredException`

Modification queries require an active transaction. Calling `executeUpdate()` outside a transaction throws `TransactionRequiredException`.

### 8.2. Returns Affected Count

`executeUpdate()` returns the affected entity/row count per JPQL/provider rules—it **never returns a list of modified IDs**.

### 8.3. `WHERE` Enforces Both Eligibility and Security

In shared-table multi-tenancy, enforce the tenant predicate explicitly in the query (or via verified DB Row-Level Security). Never trust client-supplied tenant IDs.

---

## 9. Step C: Reproducing the Stale Managed Entity

```java
@Test
void bulkUpdate_doesNotRefreshManagedEntity() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder managed =
            em.find(CustomerOrder.class, id);

        assertEquals(
            OrderStatus.NEW,
            managed.getStatus()
        );

        int updated = em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                  AND o.tenantId = :tenantId
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .setParameter("tenantId", 10L)
            .executeUpdate();

        assertEquals(1, updated);

        // Bulk statement updated the DB, not the Java object.
        assertEquals(
            OrderStatus.NEW,
            managed.getStatus()
        );

        CustomerOrder again =
            em.find(CustomerOrder.class, id);

        assertSame(managed, again);
        assertEquals(
            OrderStatus.NEW,
            again.getStatus()
        );

        return null;
    });
}
```

### 9.1. The Query Did Work

The database row was updated inside the transaction; only the pre-loaded Java instance remains stale.

### 9.2. Why Does `find()` Still Return Stale Data?

The first-level identity map holds the managed instance, so `find()` for that primary key returns the cached object without reloading from the DB.

### 9.3. Where Does the Risk Strike?

Whenever downstream service logic inside the same transaction reads that stale `status` to decide shipping, billing, cancellation, or secondary updates.

---

## 10. Step D: Verifying Committed Data from a Fresh Context

```java
@Test
void committedBulkUpdate_isVisibleToNewContext() {
    Long id = createNewOrder(10L);

    int changed = JpaTestTx.committed(
        emf,
        em -> em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .executeUpdate()
    );

    assertEquals(1, changed);

    OrderStatus stored = JpaTestTx.committed(
        emf,
        em -> em.find(
            CustomerOrder.class, id
        ).getStatus()
    );

    assertEquals(OrderStatus.READY, stored);
}
```

### 10.1. Never Confuse `flush()` with `commit()`

`flush()` pushes SQL within the transaction without guaranteeing durability. Only after commit succeeds and a fresh context reads back do we have solid proof of database persistence.

### 10.2. When Second-Level Caching Is Enabled

Tests validating physical DB writes directly may need cache bypass/eviction or raw JDBC checks to distinguish cached reads from authoritative DB state.

---

## 11. Approach 1: Refresh a Managed Entity

```java
@Test
void refresh_loadsLatestPersistentState() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder managed =
            em.find(CustomerOrder.class, id);

        CustomerOrder reference = managed;

        em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .executeUpdate();

        assertEquals(
            OrderStatus.NEW,
            managed.getStatus()
        );

        em.refresh(managed);

        assertSame(reference, managed);
        assertTrue(em.contains(managed));
        assertEquals(
            OrderStatus.READY,
            managed.getStatus()
        );

        return null;
    });
}
```

### 11.1. `refresh` Preserves Object Identity

`refresh(entity)` reloads persistent state directly into the same managed Java object reference.

### 11.2. Never Call on Detached Entities

```java
em.detach(managed);
// em.refresh(managed); // Invalid: no longer managed.
```

### 11.3. Risk of Overwriting Unflushed Changes

If you mutated `total` in memory without flushing first, `refresh` overwrites that local edit with the database value. Never refresh blindly while holding unsaved business mutations.

### 11.4. When Does `refresh` Fit?

When keeping a handful of live Java object references after bulk DML. Refreshing tens of thousands of entities defeats the performance goal of bulk updates.

---

## 12. Approach 2: Clear and Re-Find

```java
@Test
void clear_thenFindGetsFreshManagedInstance() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder old =
            em.find(CustomerOrder.class, id);

        em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .executeUpdate();

        em.clear();

        assertFalse(em.contains(old));

        CustomerOrder reloaded =
            em.find(CustomerOrder.class, id);

        assertNotSame(old, reloaded);
        assertTrue(em.contains(reloaded));
        assertEquals(
            OrderStatus.READY,
            reloaded.getStatus()
        );

        return null;
    });
}
```

### 12.1. `clear` Affects the Whole Persistence Context

`EntityManager.clear()` detaches every managed instance in the persistence context—not just rows touched by the bulk query.

### 12.2. Old References Don't Vanish Automatically

`old` stays alive in Java heap with its stale `NEW` status, now detached. Modifying `old` afterward triggers zero dirty checking.

### 12.3. `clear` Is Not Rollback

Previously flushed SQL stays active inside the transaction; `clear` neither rolls back nor commits.

---

## 13. Refresh, Clear, Detach, and Fresh Context: Comparison

| Technique | Keeps Object Reference? | Scope | Impact on Pending Changes |
|---|---|---|---|
| `em.refresh(entity)` | Yes | Refreshed entity/graph | Can overwrite local unflushed edits |
| `em.detach(entity)` | Reference stays, detached | Single entity per cascade rules | Unflushed edits on target may be lost |
| `em.clear()` | Old refs become detached | Whole persistence context | Unflushed edits across context may be lost |
| Close EM, open new EM | Old refs detached | Fresh context | Pending changes must be handled prior to close |
| Commit + fresh read | Reuses zero prior L1 | Fresh transaction | Clear durability boundary |

### 13.1. Never Use `merge` to Reload

`merge(detached)` copies state from the detached argument *into* the managed instance. Passing stale detached state can overwrite fresh DB values or trigger optimistic conflicts—it is the opposite of `refresh`.

### 13.2. Targeted `detach` Can Miss Entities

When a bulk predicate touches a dynamic set of rows, detaching one known entity leaves other matching L1 entities stale. Clearing is far less error-prone in dedicated batch jobs.

---

## 14. Dangerous Trap: Clearing Drops Unflushed Edits

```java
CustomerOrder managed =
    em.find(CustomerOrder.class, orderId);

managed.changeTotal(
    new BigDecimal("700.00")
);

// Forgot to flush the total change.
em.clear();

// Old object is detached; the new total is never written.
```

Test:

```java
@Test
void clear_withoutFlush_dropsPendingChange() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder order =
            em.find(CustomerOrder.class, id);

        order.changeTotal(
            new BigDecimal("700.00")
        );

        em.clear();

        return null;
    });

    BigDecimal stored = JpaTestTx.committed(
        emf,
        em -> em.find(
            CustomerOrder.class, id
        ).getTotal()
    );

    assertEquals(
        new BigDecimal("100.00"),
        stored
    );
}
```

### 14.1. Why Write This Test?

It demonstrates a critical side effect of `clear`: besides dropping stale snapshots, it silently discards **valid unflushed mutations**.

### 14.2. Don't Use `clear` as a Blanket Cleanup Tool

If a service holds uncommitted mutations across multiple entities, clearing mid-flow silently drops work. Isolate bulk DML inside dedicated service/transaction boundaries.

---

## 15. Standard Pattern: Flush → Bulk `UPDATE` → Clear

```java
@Transactional
public int promoteTenantOrders(long tenantId) {
    Instant now = Instant.now();

    entityManager.flush();

    int affected = entityManager.createQuery(
            """
            UPDATE CustomerOrder o
            SET o.status = :ready,
                o.updatedAt = :now
            WHERE o.tenantId = :tenantId
              AND o.status = :expected
            """
        )
        .setParameter("ready", OrderStatus.READY)
        .setParameter("now", now)
        .setParameter("tenantId", tenantId)
        .setParameter("expected", OrderStatus.NEW)
        .executeUpdate();

    entityManager.clear();

    return affected;
}
```

### 15.1. Why Flush Beforehand?

To push intended managed mutations into the DB transaction before the bulk query evaluates predicates. Remember flushing stays within the uncommitted transaction.

### 15.2. Why Clear Afterward?

So subsequent queries never read stale L1 managed snapshots.

### 15.3. Caution: `flush()` Flushes the Whole Context

`em.flush()` flushes every pending change in the persistence context—not just one Order. If earlier edits aren't ready to flush, move the bulk operation into an isolated transaction rather than flushing indiscriminately.

### 15.4. This Pattern Doesn't Solve Everything

It does not automatically bump `@Version`, fire entity callbacks, emit outbox events, enforce tenancy, or evict secondary caches.

---

## 16. Testing Preserving Pending Edits via Flush Before Bulk

```java
@Test
void flushBeforeBulk_keepsOtherFieldChange() {
    Long id = createNewOrder(10L);

    JpaTestTx.committed(emf, em -> {
        CustomerOrder order =
            em.find(CustomerOrder.class, id);

        order.changeTotal(
            new BigDecimal("800.00")
        );

        em.flush();

        em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .executeUpdate();

        em.clear();

        CustomerOrder fresh =
            em.find(CustomerOrder.class, id);

        assertEquals(
            new BigDecimal("800.00"),
            fresh.getTotal()
        );
        assertEquals(
            OrderStatus.READY,
            fresh.getStatus()
        );

        return null;
    });
}
```

### 16.1. What Was Verified?

The total update flushed before `clear()`, the status transitioned via bulk `UPDATE`, and reloading produced state combining both changes.

### 16.2. Versioning Still Needs Its Own Policy

The bulk statement in this snippet did not bump `version`. This test verifies flush ordering, not optimistic concurrency safety.

---

## 17. `FlushModeType.AUTO` and `COMMIT`

JPA defines flush modes:

```java
em.setFlushMode(FlushModeType.AUTO);
```

and:

```java
em.setFlushMode(FlushModeType.COMMIT);
```

### 17.1. `AUTO`

The provider preserves query visibility over pending state by flushing prior to queries when needed—though exact timing varies across providers.

### 17.2. `COMMIT`

Pending changes might not flush automatically before intermediate queries prior to commit. Whenever bulk `WHERE` predicates depend on in-memory mutations, an explicit `flush()` makes ordering unambiguous.

### 17.3. Don't Abuse FlushMode Instead of Transaction Design

Switching to `AUTO` does not fix `clear`/`refresh` bugs. Design explicit transaction boundaries and synchronization steps.

---

## 18. Why `@Version` Needs Special Attention

A versioned entity declares:

```java
@Version
private long version;
```

Managed updates emit logical SQL like:

```sql
UPDATE customer_order
SET status = ?, version = ?
WHERE id = ? AND version = ?;
```

JPQL bulk updates:

```java
UPDATE CustomerOrder o
SET o.status = :ready
WHERE o.status = :expected
```

do not automatically apply per-entity version bumps or optimistic checks like managed dirty checking.

### 18.1. Lost-Update Scenario

```text
Tx A loads Order 101: status NEW, version 5
Tx B bulk updates status READY, leaves version at 5
Tx B commits
Tx A edits total and flushes with version 5
```

Tx A fails to notice the bulk update modified the row and may overwrite status or act on stale `NEW` assumptions.

### 18.2. Not Every Bulk Update Needs a Version Bump

If a field/operation carries an explicit contract independent of entity version, omitting a bump may be intentional—document and test it rather than skipping by accident.

---

## 19. Version-Aware Bulk `UPDATE`

```java
int changed = em.createQuery(
        """
        UPDATE CustomerOrder o
        SET o.status = :ready,
            o.updatedAt = :now,
            o.version = o.version + 1
        WHERE o.tenantId = :tenantId
          AND o.status = :expected
        """
    )
    .setParameter("ready", OrderStatus.READY)
    .setParameter("now", Instant.now())
    .setParameter("tenantId", 10L)
    .setParameter("expected", OrderStatus.NEW)
    .executeUpdate();
```

### 19.1. Incrementing Version Per Row

With numeric `@Version`, incrementing by 1 applies cleanly across affected rows. Verify database/provider support if using custom version types or temporal versions.

### 19.2. Managed Instances Still Stay Stale

Already-loaded entities in L1 keep both old `status` and old `version`. Bumping version in SQL never replaces `refresh/clear`.

### 19.3. Intentional Conflict

A managed writer working off a stale snapshot now hits an optimistic lock failure on flush/commit, forcing a reload instead of silently overwriting.

---

## 20. Conditional Update as Compare-and-Set

```java
int promoteOne(
        EntityManager em,
        long orderId,
        long tenantId) {

    return em.createQuery(
            """
            UPDATE CustomerOrder o
            SET o.status = :ready,
                o.version = o.version + 1
            WHERE o.id = :id
              AND o.tenantId = :tenantId
              AND o.status = :expected
            """
        )
        .setParameter("ready", OrderStatus.READY)
        .setParameter("id", orderId)
        .setParameter("tenantId", tenantId)
        .setParameter("expected", OrderStatus.NEW)
        .executeUpdate();
}
```

### 20.1. Interpreting Count

- `1`: order transitioned properly.
- `0`: missing ID, wrong tenant, or no longer `NEW`.
- Returning more than `1` on a primary-key predicate warrants immediate investigation.

### 20.2. CAS Cuts Race Windows

Two workers both reading `NEW` and issuing an unguarded `UPDATE` would double-process; moving `status = NEW` into the write predicate lets only one win.

### 20.3. Never Infer `affected == 0` Means "Earlier Attempt Succeeded"

A retry returning `0` could mean zero matching rows ever existed or a prior request won. Track explicit operation keys and reconcile if exact outcome reporting is required.

---

## 21. Spring Data JPA `@Modifying`

Repository:

```java
public interface CustomerOrderRepository
        extends JpaRepository<CustomerOrder, Long> {

    @Modifying
    @Query(
        """
        UPDATE CustomerOrder o
        SET o.status = :ready,
            o.updatedAt = :now
        WHERE o.tenantId = :tenantId
          AND o.status = :expected
        """
    )
    int bulkPromote(
        @Param("tenantId") long tenantId,
        @Param("expected") OrderStatus expected,
        @Param("ready") OrderStatus ready,
        @Param("now") Instant now
    );
}
```

### 21.1. What Does `@Modifying` Do?

Marks a Spring Data `@Query` as a DML query so the proxy calls `executeUpdate` and returns affected counts.

### 21.2. Does Not Commit by Itself

Bulk DML still requires an active transaction. Put `@Transactional` on the orchestrating service method.

### 21.3. `saveAll` Is Not Bulk JPQL

`saveAll` loops over entities via `persist`/`merge` with completely different lifecycle and performance characteristics than a single bulk JPQL `UPDATE`.

---

## 22. Spring Data `flushAutomatically` and `clearAutomatically`

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query(
    """
    UPDATE CustomerOrder o
    SET o.status = :ready,
        o.updatedAt = :now,
        o.version = o.version + 1
    WHERE o.tenantId = :tenantId
      AND o.status = :expected
    """
)
int bulkPromoteAndClear(
    @Param("tenantId") long tenantId,
    @Param("expected") OrderStatus expected,
    @Param("ready") OrderStatus ready,
    @Param("now") Instant now
);
```

### 22.1. Two Flags for Two Phases

- `flushAutomatically = true`: flushes persistence context **before** the modifying query.
- `clearAutomatically = true`: clears persistence context **after** the modifying query.

### 22.2. Side Effect of `clearAutomatically`

Any entity managed prior to calling the repository method becomes detached immediately afterward. Never keep mutating old entity references expecting dirty checking to save them.

### 22.3. Why Isn't Clearing Enabled by Default?

Because clearing discards unflushed changes; requiring explicit flags prevents silent data loss.

### 22.4. Does Not Evict Second-Level Caches

These flags manage only the L1 persistence context—not L2, query, or application caches.

---

## 23. Complete Spring Service

```java
@Service
public class OrderBatchService {

    private final CustomerOrderRepository repository;

    public OrderBatchService(
            CustomerOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int promote(long tenantId) {
        // tenantId must come from / be verified against a trusted scope.
        return repository.bulkPromoteAndClear(
            tenantId,
            OrderStatus.NEW,
            OrderStatus.READY,
            Instant.now()
        );
    }
}
```

### 23.1. Transaction Proxy

Self-invoking a `@Transactional` method inside the same class via `this.promote(...)` skips Spring AOP transaction interception. Verify service boundaries with integration tests.

### 23.2. Never Treat Request `tenantId` as Authorization

Resolve and authorize tenant/actor/roles server-side—request parameter binding is never authorization.

### 23.3. Mixing Managed Edits and Bulk DML in One Service

When a transaction already carries pending managed edits, `flushAutomatically`/`clearAutomatically` affect the whole persistence context. Separate bulk jobs into focused transaction boundaries.

---

## 24. Spring Data `@DataJpaTest`: Don't Confuse Rollback Tests with Commit Tests

```java
@DataJpaTest
class CustomerOrderBulkTest {

    @Autowired
    TestEntityManager tem;

    @Autowired
    CustomerOrderRepository repository;

    @Test
    void bulkClear_detachesOldInstance() {
        CustomerOrder order = new CustomerOrder(
            10L,
            "spring-" + UUID.randomUUID(),
            new BigDecimal("50.00")
        );

        tem.persistAndFlush(order);
        tem.clear();

        CustomerOrder old = tem.find(
            CustomerOrder.class,
            order.getId()
        );

        assertTrue(
            tem.getEntityManager().contains(old)
        );

        repository.bulkPromoteAndClear(
            10L,
            OrderStatus.NEW,
            OrderStatus.READY,
            Instant.now()
        );

        assertFalse(
            tem.getEntityManager().contains(old)
        );

        CustomerOrder fresh = tem.find(
            CustomerOrder.class,
            order.getId()
        );

        assertNotSame(old, fresh);
        assertEquals(
            OrderStatus.READY,
            fresh.getStatus()
        );
    }
}
```

`@DataJpaTest` normally rolls back its test-managed transaction when the test ends. This verifies L1 behavior and SQL inside that transaction—**not durability across commits**.

### 24.1. Fixture Isolation

If other uncommitted tests seeded `NEW` orders under tenant 10, affected counts can exceed 1. Isolate by unique tenant IDs or schema resets.

### 24.2. Separate Commit Tests

To verify post-commit visibility, use `TransactionTemplate`/`TestTransaction` or non-rollback tests.

---

## 25. `TransactionTemplate`: Verifying Committed State in Spring

```java
@DataJpaTest
@Transactional(
    propagation = Propagation.NOT_SUPPORTED
)
class CommittedOrderBulkTest {

    @Autowired
    EntityManager em;

    @Autowired
    PlatformTransactionManager manager;

    @Test
    void bulkUpdate_commitsAcrossTransactions() {
        TransactionTemplate tx =
            new TransactionTemplate(manager);

        Long id = tx.execute(status -> {
            CustomerOrder order = new CustomerOrder(
                10L,
                "tx-" + UUID.randomUUID(),
                new BigDecimal("90.00")
            );
            em.persist(order);
            em.flush();
            return order.getId();
        });

        Integer affected = tx.execute(status ->
            em.createQuery(
                    """
                    UPDATE CustomerOrder o
                    SET o.status = :ready
                    WHERE o.id = :id
                    """
                )
                .setParameter("ready", OrderStatus.READY)
                .setParameter("id", id)
                .executeUpdate()
        );

        assertEquals(1, affected);

        OrderStatus stored = tx.execute(status -> {
            em.clear();
            return em.find(
                CustomerOrder.class,
                id
            ).getStatus();
        });

        assertEquals(OrderStatus.READY, stored);
    }
}
```

### 25.1. Why `NOT_SUPPORTED`?

Disables `@DataJpaTest`'s ambient test transaction so each `TransactionTemplate.execute` block gets a true commit boundary.

### 25.2. Clean Up Committed Data

Use disposable test DBs/schemas or explicit cleanup—never expect the framework to roll back committed rows automatically.

---

## 26. Bulk Updates and Lifecycle Callbacks

Our entity defines:

```java
@PreUpdate
void beforeUpdate() {
    preUpdateCalls++;
}
```

Managed updates fire entity callbacks; JPQL bulk `UPDATE`s **skip per-entity `@PreUpdate` and `@PostUpdate`**.

### 26.1. Implications

If callbacks populate:
- `updatedAt`,
- `updatedBy`,
- Audit columns, or
- Normalized fields,

the bulk query must set them explicitly or rely on a separate audit mechanism.

### 26.2. Same Applies to `@Version`

Bulk updates never bump version automatically—increment explicitly in DML whenever needed.

### 26.3. Domain Methods Are Skipped

Checks for status, balance, stock, or permissions in domain methods do not run. Audit all business invariants before converting managed loops into bulk DML.

---

## 27. Audit Fields in Bulk Queries

If extending the entity with:

```java
@Column(name = "updated_by")
private Long updatedBy;
```

write:

```java
em.createQuery(
    """
    UPDATE CustomerOrder o
    SET o.status = :ready,
        o.updatedAt = :now,
        o.updatedBy = :actorId,
        o.version = o.version + 1
    WHERE o.tenantId = :tenantId
      AND o.status = :expected
    """
)
.setParameter("ready", OrderStatus.READY)
.setParameter("now", now)
.setParameter("actorId", actorId)
.setParameter("tenantId", tenantId)
.setParameter("expected", OrderStatus.NEW)
.executeUpdate();
```

Assumes persistent `updatedBy` is mapped on the entity.

### 27.1. Actor Identity Must Be Trusted

Resolve `actorId` from the authenticated principal or service identity—never from raw client input.

### 27.2. Per-Row Audit Trails Are Harder

JPQL bulk DML returns neither affected IDs nor prior values. If per-row diffs are legally required, use chunked entity updates, DB `RETURNING` + outbox, or triggers rather than guessing from affected counts.

---

## 28. Tenant Scope and Authorization Predicates

Wrong:

```java
UPDATE CustomerOrder o
SET o.status = :ready
WHERE o.status = :expected
```

Running this for a tenant 10 user also mutates tenant 20 orders.

Right:

```java
UPDATE CustomerOrder o
SET o.status = :ready
WHERE o.tenantId = :tenantId
  AND o.status = :expected
```

### 28.1. Tenant Alone Is Not Always Enough

When authorization restricts edits to owners or project editors, enforce write permissions explicitly rather than relying on tenancy alone.

### 28.2. Provider Filters Don't Always Guard Bulk DML

Hibernate `@Filter` and native SQL behave differently across versions—never assume bulk DML inherits Hibernate session filters automatically. Write explicit predicates or enforce DB Row-Level Security.

### 28.3. Crucial Negative Test

Seed one `NEW` order for tenant 10 and one `NEW` order for tenant 20, run tenant 10's bulk update, commit, and verify tenant 20 stays untouched.

---

## 29. Tenant Isolation Test

```java
@Test
void bulkUpdate_cannotTouchOtherTenant() {
    Long id10 = createNewOrder(10L);
    Long id20 = createNewOrder(20L);

    JpaTestTx.committed(emf, em -> {
        em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.tenantId = :tenantId
                  AND o.status = :expected
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("tenantId", 10L)
            .setParameter("expected", OrderStatus.NEW)
            .executeUpdate();

        return null;
    });

    JpaTestTx.committed(emf, em -> {
        assertEquals(
            OrderStatus.READY,
            em.find(CustomerOrder.class, id10)
                .getStatus()
        );
        assertEquals(
            OrderStatus.NEW,
            em.find(CustomerOrder.class, id20)
                .getStatus()
        );
        return null;
    });
}
```

Use unique tenant IDs per test or reset schemas between tests so residual `NEW` rows never skew test results.

---

## 30. Native SQL Has the Exact Same Synchronization Issue

```java
int affected = em.createNativeQuery(
        """
        UPDATE customer_order
        SET status = :ready,
            updated_at = :now
        WHERE tenant_id = :tenantId
          AND status = :oldStatus
        """
    )
    .setParameter("ready", "READY")
    .setParameter("now", now)
    .setParameter("tenantId", tenantId)
    .setParameter("oldStatus", "NEW")
    .executeUpdate();

em.clear();
```

### 30.1. JPQL Enum vs. Physical SQL Value

JPQL binds `OrderStatus.READY` via the entity mapping. Native SQL writes raw column values directly—so `'READY'` breaks if the schema stores `ORDINAL` integers or custom converter values.

### 30.2. Vendor-Specific Cache Synchronization

Provider cache hints do not replace refreshing or clearing stale L1 managed instances.

### 30.3. Native SQL Must Scope Explicitly

Parameter binding prevents SQL injection—not missing tenant or ACL predicates.

---

## 31. JPQL `UPDATE` Is Not Arbitrary Vendor SQL

JPQL bulk DML supports `UPDATE entity SET ... WHERE ...`. Vendor-specific multi-table `UPDATE ... JOIN ...` syntax is not portable JPQL.

Non-portable vendor SQL example:

```sql
UPDATE customer_order o
JOIN payment p ON p.order_id = o.id
SET o.status = 'READY'
WHERE p.authorized = true;
```

Portable JPQL uses a correlated subquery when mappings support it:

```java
em.createQuery(
    """
    UPDATE CustomerOrder o
    SET o.status = :ready
    WHERE o.tenantId = :tenantId
      AND o.status = :newStatus
      AND EXISTS (
          SELECT p.id FROM Payment p
          WHERE p.order = o
            AND p.authorized = true
      )
    """
).executeUpdate();
```

Assumes a `Payment` entity with `order` and `authorized` attributes and bound parameters. Always verify generated SQL on your target provider and DB.

### 31.1. When You Need DB-Specific `RETURNING`

If you need exact affected IDs, use native SQL `UPDATE ... RETURNING` (or DBMS equivalent) where supported—JPQL `executeUpdate()` never returns row data.

---

## 32. L2 Cache and Query Cache

Stale state after bulk updates can lurk in multiple layers:

1. Stale L1 managed instances inside `EntityManager`.
2. L2 entity cache entries.
3. Query cache results.
4. Application / HTTP caches.
5. Read replica replication lag.

### 32.1. JPA Cache API

```java
Cache cache = emf.getCache();

cache.evict(CustomerOrder.class, orderId);
```

or:

```java
cache.evict(CustomerOrder.class);
```

`evict` targets L2 per provider behavior; it **never refreshes L1 managed instances**.

### 32.2. Bulk Invalidation Varies Across Providers

Some ORMs invalidate query spaces for JPQL bulk DML yet fail to track native SQL, stored procedures, or out-of-band DB writers. Test and define explicit cache policies.

### 32.3. Multi-Tenant Caching

Include tenant scope in cache keys whenever separate tenants could collide on numeric IDs.

---

## 33. Transaction Isolation and Visibility

```text
Transaction A:
  BEGIN
  Bulk update Order 101 -> READY
  [Not yet COMMITted]

Transaction B:
  SELECT Order 101

Transaction A:
  COMMIT
```

Depending on DBMS and isolation, B observes the prior committed state or waits on locks until A commits. Afterward, fresh transactions reading the primary DB see the new state.

### 33.1. `clear()` Does Not Alter Isolation Level

`em.clear()` does not reset transaction snapshots or row locks. Under `REPEATABLE READ`, subsequent `SELECT`s inside the same transaction still obey snapshot semantics.

### 33.2. Read Replicas Lag Behind

Successful primary commits do not guarantee immediate replica visibility. Route immediate read-after-write verification to the primary or apply lag-aware consistency.

### 33.3. Never Treat `refresh()` as Commit Proof

Refreshing inside the updating transaction sees its own uncommitted writes—which may still roll back.

---

## 34. Rollback After Bulk `UPDATE`

```java
@Test
void bulkUpdate_thenRollback_keepsOldState() {
    Long id = createNewOrder(10L);

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        em.createQuery(
                """
                UPDATE CustomerOrder o
                SET o.status = :ready
                WHERE o.id = :id
                """
            )
            .setParameter("ready", OrderStatus.READY)
            .setParameter("id", id)
            .executeUpdate();

        em.clear();

        tx.rollback();

    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    OrderStatus stored = JpaTestTx.committed(
        emf,
        check -> check.find(
            CustomerOrder.class, id
        ).getStatus()
    );

    assertEquals(OrderStatus.NEW, stored);
}
```

### 34.1. Pre-Rollback Counts Are Not Committed Counts

A query reporting 200 affected rows rolls back cleanly to 0 effective changes if the transaction fails before commit. Never announce "200 orders completed" until commit confirms.

### 34.2. Always Use a Fresh Context After Failure

A persistence context after a SQL or transaction failure cannot be trusted for further business logic.

---

## 35. Concurrency When Two Writers Process `NEW` Orders

```text
Worker A                         Worker B
------------------------------   ------------------------------
Reads Order 101 NEW              Reads Order 101 NEW
Conditional UPDATE NEW->READY    Conditional UPDATE NEW->READY
Affected=1                       Affected=0 (if A wins)
COMMIT                           Publishes no duplicate event
```

Outcome depends on execution timing, row locks, and isolation level.

### 35.1. Conditional `UPDATE` Acts as a Guard

`WHERE status = NEW` ensures only one writer transitions an order from `NEW` to `READY`.

### 35.2. Never Trigger Side Effects Based Solely on a Prior `SELECT`

Seeing Order 101 in a pre-read never entitles both workers to charge or notify—only the transaction that actually claims the row via update may record the outbox/side effect.

### 35.3. `@Version` and State Predicates Complement Each Other

The status predicate protects the transition; incrementing version alerts concurrent managed writers that the row mutated.

---

## 36. Idempotent Retries and Unknown Commit Outcomes

Re-running a `NEW→READY` batch updates `N` rows the first time and `0` rows on retry if no new `NEW` orders arrived.

### 36.1. Status Idempotency Alone Doesn't Protect External Workflows

External events, emails, and payments require unique operation/event IDs and consumer deduplication.

### 36.2. Lost Commit Acknowledgments

Dropping the DB connection right at `COMMIT` leaves the caller unsure whether changes committed or rolled back. Never assume `exception == rollback` or `affected > 0 == committed`.

### 36.3. Durable Operation Receipts

To report exact results reliably across retries, record a `batch_operation` row with a unique operation key and counters inside the same transaction, then reconcile on a new connection.

---

## 37. Auditing and Transactional Outbox

A job transitioning Orders to `READY` and publishing `OrderReady` events must ensure events align with committed rows.

### 37.1. JPQL Bulk Queries Return Counts, Not IDs

Pre-selecting eligible IDs before running a broad bulk update can diverge from actual updated rows under concurrent writes.

### 37.2. Practical Patterns

- Claim chunks of IDs explicitly and insert outbox records in the same transaction.
- Use DB `RETURNING`/`OUTPUT` where supported to capture exact updated IDs.
- Use DB audit triggers/stored procedures with explicit contracts.
- Emit batch-level events where domain semantics allow.

### 37.3. Never Publish Before Commit

Publishing to a broker before commit leaves phantom events if the DB rolls back. Use transactional outbox or verified post-commit dispatch.

### 37.4. At-Least-Once Delivery Still Needs Consumer Dedup

Outbox relays may redeliver after crashes; keep consumers idempotent.

---

## 38. Very Large Bulk Updates: Chunking

Updating millions of rows in one statement holds locks excessively, swells WAL/redo logs, increases replica lag, and makes rollbacks painful.

Chunked strategy:

1. Select a bounded batch of eligible IDs with deterministic ordering.
2. Execute conditional bulk `UPDATE ... WHERE id IN :ids AND tenantId=:tenantId AND status=NEW`.
3. Commit the chunk.
4. Persist checkpoint and metrics.
5. Repeat for the next batch with bounded retries.

### 38.1. Never Use `OFFSET` Over a Shrinking Eligible Set

As `NEW` orders turn into `READY`, the `NEW` set shrinks; advancing `OFFSET` skips surviving `NEW` rows. Repeatedly read the top batch or iterate via keyset/high-water mark.

### 38.2. Empty `IN :ids` Lists

Never assume every provider/dialect handles empty `IN ()` identically. Return `0` early whenever the ID list is empty.

### 38.3. Measure Batch Sizes

Tune batch sizes using DB lock waits, p95/p99 transaction latency, WAL rate, pool usage, and replica lag rather than guessing one magic number.

---

## 39. Bulk `DELETE` and Soft Deletes Also Leave Stale Contexts

JPQL bulk `DELETE` removes rows directly, bypassing `em.remove(managed)` cascades and callbacks:

```java
int removed = em.createQuery(
        """
        DELETE FROM CustomerOrder o
        WHERE o.tenantId = :tenantId
          AND o.status = :cancelled
        """
    )
    .setParameter("tenantId", tenantId)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();

em.clear();
```

### 39.1. Don't Hard-Delete Orders Carelessly

`OrderLine` rows, audit logs, legal retention, and FKs often forbid hard deletes or cause constraint failures.

### 39.2. Soft Delete Is Still a Bulk `UPDATE`

If the entity maps `deletedAt`:

```java
UPDATE CustomerOrder o
SET o.deletedAt = :now,
    o.version = o.version + 1
WHERE o.tenantId = :tenantId
  AND o.id IN :ids
  AND o.deletedAt IS NULL
```

Ensure all read queries and authorization filters exclude soft-deleted rows properly.

### 39.3. Refreshing a Deleted Entity

Calling `refresh` on an entity whose row was bulk-deleted throws `EntityNotFoundException`. Clearing the context and handling not-found on reload is cleaner.

---

## 40. Bulk Updates Changing FKs/Associations Create Stale Object Graphs

When bulk/native SQL reassigns `projectId`, `ownerId`, or foreign keys:
- Managed child entities retain old association pointers.
- Initialized parent collections retain stale child membership.
- Bidirectional helper methods do not run.
- `cascade` and `orphanRemoval` do not execute.
- Tenant integrity can break without proper predicates and DB constraints.

### 40.1. Targeted Refresh Might Not Suffice

Refreshing a child entity does not necessarily sync an initialized inverse collection on its parent. Refresh the graph or clear the persistence context.

### 40.2. Treat Ownership/Tenant Transfers as Explicit Commands

Bulk-updating tenant or owner IDs directly skips permission checks, audits, and referential invariants. Enforce action-specific authorization and DB constraints.

---

## 41. Performance: Measure True Costs

| Metric | Purpose |
|---|---|
| Rows/s | Throughput |
| Transaction latency p50/p95/p99 | Tail latency |
| DB CPU / I/O / WAL | Physical write cost |
| Row lock waits / deadlocks | Contention pressure |
| JDBC round trips | Client/server overhead |
| L1 heap / GC | Managed hydration overhead |
| SQL executions / batches | Compare bulk vs. managed paths |
| Index maintenance | Write amplification |
| Replica lag | Downstream read freshness |
| Rollback rate | Operational stability |
| Affected-count distribution | Eligibility accuracy |

### 41.1. Compare Fairly

If managed updates enforce callbacks/versioning/auditing while bulk skips them, they aren't executing the same business work. Compare under equivalent invariants.

### 41.2. Measure Full Transactions

Timing only `executeUpdate()` while ignoring commit or lock waits hides real bottlenecks.

### 41.3. `flush()` and `clear()` Carry Costs Too

`flush()` syncs all pending entities; `clear()` forces downstream code to re-query everything it subsequently needs.

---

## 42. Testing on a Production-Like Database

On PostgreSQL with Testcontainers:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PostgresBulkIntegrationTest {

    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void config(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            db::getUsername
        );
        registry.add(
            "spring.datasource.password",
            db::getPassword
        );
    }
}
```

Align imports, dependencies, and migrations with your stack. H2 works for smoke tests yet misses real DB locks, native SQL, and type mappings.

---

## 43. Essential Test Matrix

| Scenario | What to Verify |
|---|---|
| Managed mutation | Getter updates, callbacks fire, DB commits |
| Bulk update | DB rows update; L1 stays stale |
| `find()` in same EM | Returns same stale managed instance |
| `refresh()` | Keeps same reference, loads fresh state |
| `clear()` | Old detached; fresh `find()` loads new state |
| `clear()` before flush | Unflushed edits are discarded |
| Flush–bulk–clear | Pending edits survive alongside bulk change |
| Version-aware bulk | Version increments accurately |
| Two-EM concurrency | Optimistic conflict triggers; final DB clean |
| Tenant scope | Other tenants remain untouched |
| `@PreUpdate` | Bulk skips per-entity callbacks |
| `updatedAt`/`updatedBy` | Explicit audit fields persist |
| Native SQL | Identical L1 staleness risks |
| L2 / query cache | Invalidation follows configured policy |
| Rollback | Zero bulk changes survive |
| Spring `@Modifying` | `flushAutomatically` / `clearAutomatically` work |
| Spring committed test | Fresh transaction reads committed state |
| Chunking | Zero eligible rows skipped |
| Retry / outbox | Zero duplicate business side effects |

---

## 44. Troubleshooting

| Symptom | Likely Cause | Diagnostic Direction |
|---|---|---|
| Bulk count > 0, getter still `NEW` | Stale L1 managed entity | `refresh` or `clear` + reload |
| `find()` in same EM still `NEW` | L1 identity map | Read in fresh context / after `clear` |
| Pending `total` edit vanished after `clear` | Forgot `flush` before `clear` | Flush prior to clear |
| Old reference after `clear` doesn't save | Reference is detached | Reload managed reference |
| Bulk didn't bump `@Version` | No automatic optimistic versioning | Increment version explicitly |
| Optimistic conflict after bulk | Concurrent reader held stale snapshot | Roll back, reload, retry |
| `updatedAt` unchanged | Lifecycle callbacks skipped | Set fields explicitly in DML |
| Other tenant modified | Missing tenant predicate | Add security regression test |
| `TransactionRequiredException` | No active transaction | Add `@Transactional` on service |
| Lower affected count than expected | Concurrent writers / changed eligibility | Conditional DML, telemetry |
| Query cache stale | Missing invalidation | Fix cache invalidation policy |
| Native SQL enum mismatch | Wrong DB column value/ordinal | Map physical enum values properly |
| Bulk holds locks too long | Oversized transaction | Chunk and throttle |
| Batch job skips rows | `OFFSET` on shrinking result set | Use keyset or repeat top batch |
| Duplicate events emitted | Retries lack idempotency | Transactional outbox + dedup |
| FK error on bulk delete | Cascades don't run | Manage child deletion / constraints |
| Spring test passes yet prod fails | Rollback test hid commit / dialect issues | Commit tests against target DB |

---

## 45. Practice Exercises

### Exercise 1. Does `executeUpdate()` update getters on loaded entities?

**Answer:** No guarantee. Bulk DML never automatically refreshes L1 managed instances.

### Exercise 2. Why does `find()` for the same ID still show old values after bulk DML?

**Answer:** The first-level cache returns the already-loaded managed instance.

### Exercise 3. When do you use `refresh`?

**Answer:** When you must preserve an existing Java object reference and reload its DB state.

### Exercise 4. When do you use `clear`?

**Answer:** When discarding all potentially stale L1 state across the context before re-querying.

### Exercise 5. Does `clear` commit?

**Answer:** No. `clear` only detaches managed entities.

### Exercise 6. What happens if you call `clear` with unflushed changes?

**Answer:** Unflushed mutations are discarded.

### Exercise 7. What is the standard safe pattern?

**Answer:** Flush pending changes you want to keep, run the bulk `UPDATE`, then `clear` (or `refresh`) as needed.

### Exercise 8. Does `flush` apply to only one entity?

**Answer:** No; `flush` synchronizes all pending changes in the persistence context.

### Exercise 9. What does `@Modifying` do in Spring Data?

**Answer:** Marks a modifying `@Query` (`UPDATE`/`DELETE`) for update execution.

### Exercise 10. What does `flushAutomatically` do?

**Answer:** Flushes the persistence context prior to running the modifying query.

### Exercise 11. What does `clearAutomatically` do?

**Answer:** Clears the persistence context right after the modifying query.

### Exercise 12. Does `@Modifying` create/commit a transaction automatically?

**Answer:** No—an active transaction is still required.

### Exercise 13. Does bulk `UPDATE` trigger `@PreUpdate` per row?

**Answer:** No; it bypasses per-entity lifecycle callbacks.

### Exercise 14. Does bulk `UPDATE` bump `@Version` automatically?

**Answer:** Not like managed dirty checking; increment `version` explicitly if needed.

### Exercise 15. Why include `o.version = o.version + 1`?

**Answer:** So concurrent managed writers holding old snapshots fail optimistically instead of silently overwriting.

### Exercise 16. What does affected count = 0 mean?

**Answer:** Row missing, out of tenant scope, or predicate no longer matched—interpret carefully per contract.

### Exercise 17. Where does `tenantId` in `WHERE` come from?

**Answer:** From a trusted authenticated server context to enforce tenant isolation.

### Exercise 18. Is JDBC batching identical to JPQL bulk DML?

**Answer:** No. Batching groups many individual SQL executions; bulk DML updates many rows in one SQL statement.

### Exercise 19. Does native SQL auto-sync L1?

**Answer:** No.

### Exercise 20. Can you call `merge()` on a stale detached object to reload new DB state?

**Answer:** Wrong. `merge` copies stale detached state into the managed entity; use fresh `find` or `refresh`.

### Exercise 21. What if bulk needs per-row events?

**Answer:** Capture exact updated IDs (chunks or DB `RETURNING`) and write outbox records inside the same transaction.

### Exercise 22. Retrying `NEW→READY`?

**Answer:** Status predicates make transitions idempotent, yet external side effects still require deduplication.

### Exercise 23. Why is `OFFSET` dangerous when transitioning `NEW→READY`?

**Answer:** The eligible `NEW` set shrinks after each batch, causing `OFFSET` to skip rows.

### Exercise 24. Does evicting L2 refresh L1 managed entities?

**Answer:** No.

### Exercise 25. Stale reads on a read replica right after commit?

**Answer:** Caused by replication lag; clearing L1 does not fix replica lag.

### Exercise 26. Does bulk `DELETE` call `@PreRemove` per entity?

**Answer:** No; it bypasses per-entity lifecycle callbacks.

### Exercise 27. Does `@DataJpaTest` commit by default?

**Answer:** No—it rolls back the test transaction at the end of each test.

### Exercise 28. How do you test real commits in Spring?

**Answer:** Disable the outer test transaction (`NOT_SUPPORTED`) and use `TransactionTemplate` or `TestTransaction`.

### Exercise 29. What breaks when bulk updates alter foreign keys?

**Answer:** Managed associations and initialized collections turn stale, and helpers/cascades don't fire.

### Exercise 30. Updating millions of rows safely?

**Answer:** Chunk IDs cleanly, monitor locks/WAL/lag, record checkpoints, and retry boundedly.

---

## 46. Implementation Checklist

1. Justified why bulk DML fits better than managed updates?
2. Clear active transaction boundary?
3. Tenant, owner, and ACL predicates enforced?
4. Expected-state predicates included?
5. DB constraints and business invariants protected?
6. Accounted for skipped entity callbacks?
7. Explicit `updatedAt` / `updatedBy` set if needed?
8. Version increment policy defined?
9. Flushed pending managed changes before bulk where needed?
10. Cleared or refreshed L1 after bulk?
11. Prevented downstream writes via old detached references?
12. Avoided `merge()` over stale state when reloading?
13. Accounted for L2, query, and application caches?
14. Handled stale association graphs if FKs changed?
15. Defined affected-count contract?
16. Guarded against empty `IN` lists?
17. Built idempotency for retries?
18. Paired external side effects with transactional outbox?
19. Added chunking and query/transaction timeouts?
20. Avoided `OFFSET` over shrinking eligible sets?
21. Tested rollback after bulk DML?
22. Verified post-commit state via fresh context read-back?
23. Tested concurrency across two EntityManagers?
24. Added negative cross-tenant isolation tests?
25. Tested native SQL/dialect behavior if used?
26. Verified Spring `@Modifying` flags?
27. Remembered `@DataJpaTest` defaults to rollback?
28. Cleaned up committed test fixtures?
29. Instrumented SQL counts, rows/s, p95/p99, lock waits, and WAL?
30. Written a runbook for uncertain commit outcomes?

---

## 47. Conclusion

**Bulk `UPDATE`s in JPA change database state without updating Java's managed persistence context the way setter loops and dirty checking do.** Applications must actively reconcile any divergence between persistence contexts and the database.

Key principles:

1. JPQL and native bulk `UPDATE`s never automatically sync L1 managed entities.
2. `find()` for the same ID in the same context returns the stale cached instance.
3. `refresh(managed)` reloads DB state into the same reference; `clear()` detaches the entire context.
4. `clear()` discards unflushed mutations, making **flush before bulk, clear after bulk** the standard pattern when preserving prior edits and dropping stale snapshots.
5. Spring Data JPA provides `@Modifying(flushAutomatically=true, clearAutomatically=true)`—still requiring proper transaction boundaries.
6. Bulk DML skips callbacks, domain methods, and automatic `@Version` increments; design auditing and versioning explicitly.
7. Conditional `WHERE` clauses, tenant/ACL predicates, and DB constraints preserve security and invariants.
8. Affected counts never list updated IDs; outbox, auditing, and retries require transaction-aware workflows.
9. For large datasets, chunk updates, record checkpoints, and monitor DB locks and WAL impact.
10. Final tests must **commit and read back from an independent persistence context**, alongside negative cross-tenant and optimistic concurrency checks.

A concise rule of thumb: **flush pending edits you want to keep before bulk DML, clear or refresh stale managed state afterward, and verify committed DB state in a fresh transaction.** Combined with explicit versioning, authorization, auditing, and idempotency, bulk `UPDATE`s accelerate writes without sacrificing data integrity.
