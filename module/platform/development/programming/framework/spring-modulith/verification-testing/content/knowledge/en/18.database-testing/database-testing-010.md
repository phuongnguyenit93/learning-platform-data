# Testing Optimistic Locking and Constraints

Two callers reserve the last unit of stock simultaneously. Both read `available = 1`, both write `available = 0`, and both receive a success confirmation. The database holds no negative numbers, yet the system **confirmed two reservations for a single unit**. A sequential `@ApplicationModuleTest` can pass completely without catching this bug.

**Testing optimistic locking or constraints** means deliberately inducing *contention or invalid data* to prove the system rejects unlawful mutations **at the real transaction/database boundary**, and then asserting the business invariant still holds. It is more than checking that an `@Version` annotation exists or `CREATE UNIQUE INDEX` ran.

This lesson belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: using Spring Modulith to protect module boundaries with `ApplicationModules.verify()` and `@ApplicationModuleTest`, while verifying PostgreSQL, transactions, post-commit events, and CI quality gates. The focus is on **concrete verification scenarios that catch real bugs**, without repeating introductory material on repositories or fixtures.

## 1. Choosing the Right Mechanism for the Invariant

Before writing tests, match the invariant to its enforcement mechanism:

| Invariant | Suitable mechanism | Failure-inducing test to write |
| --- | --- | --- |
| Two callers updating one entity must not overwrite each other | JPA `@Version` / optimistic compare-and-swap | Two transactions read the same version then both update; one must be rejected |
| No two `ACTIVE` holds on one seat/show | PostgreSQL partial `UNIQUE INDEX` | Two transactions insert the same business key; at most one commits |
| `available >= 0` in every row | `CHECK (available >= 0)` | Negative INSERT/UPDATE must be rejected by the database |
| `quantity > 0` | Input validation **and** `CHECK (quantity > 0)` | Bypass service validation via SQL test; database still rejects |
| Every reservation references an existing SKU | Foreign key | Inserting a reservation for a missing SKU must fail |
| Two callers must not both succeed when demand exceeds stock | Atomic conditional UPDATE, optimistic locking, or suited lock policy | Two transactions race for the last unit; accepted count and rows must match |
| Retrying the same `requestId` never reserves twice | Unique key + idempotency logic | Replay request; stock never decrements twice regardless of retry outcome |

There is no rule saying “`@Version` **or** constraints—pick one.” Many systems need both: `@Version` detects stale entity updates, while constraints protect invariants that **every write path**—including native SQL—must obey.

**Critical limitation:** `CHECK (available >= 0)` **does not** prevent *two requests both reporting success while stock ends up at 0*. To prove no overselling, tests must verify **accepted reservation count** and success count, not just final stock.

## 2. Reproducing Lost Updates Before Fixing Them

Read–modify–write anti-pattern:

```java
// Illustrates error-prone logic without @Version or locking.
StockRow row = repository.findById(sku).orElseThrow();
if (row.getAvailable() < quantity) {
    throw new InsufficientStock(sku);
}
row.setAvailable(row.getAvailable() - quantity);
repository.save(row);
```

With two independent transactions:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: SELECT stock (available=1)
    B->>DB: SELECT stock (available=1)
    A->>DB: UPDATE available=0
    A->>DB: COMMIT
    B->>DB: UPDATE available=0
    B->>DB: COMMIT
    Note over A,B: Without lost-update protection, both may return success
```

In practice, actual `UPDATE` ordering also depends on row locks, isolation, and flushing; the diagram depicts one dangerous interleaving. **What needs proving is the outcome**, not trying to conjure a race with `Thread.sleep(100)` hoping two threads overlap reads.

Design two test layers:

1. **Controlled conflict-forcing test:** Both transactions load the exact same version, wait at a barrier, and then update; verifies optimistic locking.
2. **Production use-case test:** Two callers send reservation commands concurrently; asserts never two acceptances or reservations exceeding stock. This exercises the full service/repository/transaction stack, not only JPA.

## 3. JPA Entity with `@Version` and Internal Repository

Inside the `inventory` module, a simple entity:

```java
package com.example.shop.inventory.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_stock")
public class StockRow {

    @Id
    private String sku;

    private int available;

    @Version
    private Long version;

    protected StockRow() {}

    public StockRow(String sku, int available) {
        if (sku == null || sku.isBlank() || available < 0) {
            throw new IllegalArgumentException("Invalid stock");
        }
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStock(sku);
        }
        available -= quantity;
    }

    public int getAvailable() { return available; }
    public Long getVersion() { return version; }
}
```

`InsufficientStock` is a domain exception defined in Inventory (e.g., in the `inventory.reservations` API); add the matching import when applying this code. `@Version` uses `Long` so JPA recognizes new entities cleanly when version is unassigned. Never call `setVersion(...)` in business logic.

The repository resides in Inventory's **internal** package:

```java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface StockJpaRepository extends JpaRepository<StockRow, String> {}
```

Minimal PostgreSQL migration:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_inventory_available CHECK (available >= 0)
);
```

When JPA manages a modified `@Version` entity and flushes, the provider conceptually emits SQL like:

```sql
UPDATE inventory_stock
   SET available = ?, version = ?
 WHERE sku = ?
   AND version = ?;
```

If the `UPDATE` affects **0 rows** because the stored version changed, the provider raises an optimistic locking conflict instead of silently overwriting. This SQL pattern is a **conceptual model**: exact column binding and timing depend on your JPA provider.

### 3.1. `@Version` Only Protects Write Paths That Use It

`@Version` does not automatically inject version checks into handwritten SQL. Review these paths separately:

- `EntityManager` managing a loaded entity updated via dirty checking.
- Spring Data JPA `save(...)`/`saveAndFlush(...)` on a versioned entity.
- JPQL/HQL bulk `UPDATE`/`DELETE` or native SQL mutating tables directly.
- JDBC/jOOQ update queries bypassing JPA versioning.
- Another module mutating the table via SQL strings.

Thus, optimistic locking tests must exercise **the versioned JPA path**; if production runs bulk SQL, write separate tests for **that SQL's concurrency conditions**.

## 4. The Decisive Test: Two Transactions Reading the Same Version

This is the most important test for `@Version`: **force both workers to load state before either worker writes**.

### 4.1. Test Conditions

- Real PostgreSQL (via Testcontainers) with migrations creating the `version` column.
- Two separate transactions with separate connections/persistence contexts.
- No `@Transactional` on the test method or test class.
- Fixture `sku` is **committed** before workers run.
- Both threads target the same SKU **without sharing entity instances**.
- Wait until both finish reading via `CountDownLatch`, then release writes.
- Connection pool has enough connections for two concurrent transactions.

Without a post-read barrier, one worker can read version `1` **after** the first worker already committed; both updates then succeed sequentially and the test never induces a conflict.

### 4.2. Conflict-Forcing Test Code

The following example belongs in an Inventory module test class; imports are complete for easy adaptation:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.internal.persistence.StockJpaRepository;
import jakarta.persistence.OptimisticLockException;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class StockVersionConflictTests {

    enum Outcome { COMMITTED, CONFLICT }

    @Autowired StockJpaRepository stocks;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactions;

    @Test
    void staleEntityIsRejectedRatherThanOverwritten() throws Exception {
        String sku = "IT-" + UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available, version) VALUES (?, 2, 0)",
            sku
        );

        var bothRead = new CountDownLatch(2);
        var releaseWrites = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        Callable<Outcome> update = () -> {
            var tx = new TransactionTemplate(transactions);
            tx.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW
            );

            try {
                tx.executeWithoutResult(status -> {
                    var row = stocks.findById(sku).orElseThrow();
                    bothRead.countDown();
                    try {
                        if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Barrier timeout");
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }
                    row.reserve(1);
                    stocks.saveAndFlush(row);
                });
                return Outcome.COMMITTED;
            } catch (OptimisticLockingFailureException
                     | OptimisticLockException conflict) {
                return Outcome.CONFLICT;
            }
        };

        try {
            var first = pool.submit(update);
            var second = pool.submit(update);
            assertThat(bothRead.await(5, TimeUnit.SECONDS)).isTrue();
            releaseWrites.countDown();

            var results = Stream.of(
                first.get(10, TimeUnit.SECONDS),
                second.get(10, TimeUnit.SECONDS)
            ).toList();

            assertThat(results)
                .containsExactlyInAnyOrder(
                    Outcome.COMMITTED, Outcome.CONFLICT
                );

            Integer available = jdbc.queryForObject(
                "SELECT available FROM inventory_stock WHERE sku = ?",
                Integer.class, sku
            );
            Long version = jdbc.queryForObject(
                "SELECT version FROM inventory_stock WHERE sku = ?",
                Long.class, sku
            );

            assertThat(available).isEqualTo(1);
            assertThat(version).isEqualTo(1L);
        } finally {
            releaseWrites.countDown();
            pool.shutdownNow();
            boolean stopped = pool.awaitTermination(5, TimeUnit.SECONDS);
            if (!stopped) {
                throw new IllegalStateException(
                    "Worker did not stop; preserving test DB for investigation"
                );
            }
            jdbc.update(
                "DELETE FROM inventory_stock WHERE sku = ?", sku
            );
        }
    }
}
```

This is a **runnable test structure**, still requiring the `StockRow` entity/repository from Section 3, startup migrations, and PostgreSQL config. Across JPA/Spring versions, exceptions may be translated/wrapped along repository/transaction paths; if an exception outside those two caught types occurs, let the test **fail and investigate** rather than lumping every DB error into `CONFLICT`.

### 4.3. What Does This Test Actually Prove?

The test seeds `available = 2`, `version = 0`; both workers load version `0` and decrement by one. Once the first transaction commits, the DB version increments. The remaining worker holds a stale entity and **must be rejected**:

| Observation | Expectation |
| --- | --- |
| `COMMITTED` transactions | `1` |
| `CONFLICT` transactions | `1` |
| Final `available` | `1` |
| Final `version` | `1` |
| Both transactions committing | **Forbidden** |

If `@Version` were omitted, or a JPA path bypassed version checks, both workers could commit and this test would catch it. For this test specifically, **rejecting the stale update is the expected result**, not a flake to retry away.

### 4.4. Why Not Test Inside One Enclosing `@Transactional`?

If the test method carries `@Transactional`, fixtures may remain uncommitted and invisible to workers. If both updates ran inside **the same transaction/persistence context**, they would not be two transactions contending on a version—we would be testing something completely unlike production.

Here `TransactionTemplate` runs inside each worker thread to open an independent transaction, while the JDBC seed auto-commits without an enclosing test transaction. The barrier isolates the interleaving for verification, not as a production synchronization technique.

## 5. Testing the Use Case: Do Not Confuse “Version Conflict” with “Out of Stock”

Section 4 only proves *stale-entity detection*. A business use case `InventoryReservations.reserve(...)` also needs clear domain semantics:

```java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

When two callers compete for one unit:

- With `@Version`, one caller may encounter an **optimistic conflict** and must decide whether to reload and retry.
- If stock is exhausted after reloading, the caller must receive the domain **insufficient stock** error—not “reserved.”
- Transient/infrastructure errors need their own retry policy.
- If a request committed yet the client timed out before receiving the response, retries must supply an **idempotency key** so stock is never reserved twice.

### 5.1. Never Catch a Conflict Inside an Aborted Transaction and Retry In-Place

Anti-pattern:

```java
@Transactional
public void reserve() {
    try {
        stocks.saveAndFlush(row);
    } catch (OptimisticLockingFailureException ex) {
        var latest = stocks.findById(sku).orElseThrow();
        latest.reserve(1);
        stocks.save(latest); // No guarantee the old transaction is still usable.
    }
}
```

After an optimistic/JPA exception, the current transaction is often marked rollback-only or its persistence context is tainted. Safe retries need **a fresh transaction reading fresh state**, bounded attempts, and re-checking invariants.

### 5.2. Which Layer Owns Retries?

One clean design places retries in **caller/application orchestration** outside the retried transaction:

```text
Caller
  |
  +-- Attempt 1: Inventory transaction
  |      → load stock version 0
  |      → conflict, roll back
  |
  +-- Attempt 2 (if policy permits):
         → fresh transaction
         → load fresh stock version
         → re-check available stock
         → commit or domain rejection
```

Never retry indefinitely. Conflicts can be legitimate and may not warrant retries; under heavy load, apply backoff/bounded attempts, metrics, and idempotency. Especially never retry operations that **already called a payment API** or triggered external side effects without deduplication.

### 5.3. Service-Level Tests Must Measure Business State

With `available = 1`, two concurrent callers call `reserve(sku, 1, distinctRequestId)`:

1. Seed committed SKU and target the exact same key in both workers.
2. Wait for both transactions to finish.
3. Assert **at most one** call is accepted per contract.
4. Assert stock is non-negative and matches remaining units.
5. Assert **no more than one accepted reservation** exists for that SKU.
6. If `StockReserved` events are emitted, ensure two success events never represent two committed reservations.

Asserting `CHECK available >= 0` alone is insufficient. If one transaction retries and succeeds per policy, the **final accepted request count** is the real measure, not raw `OptimisticLockingFailureException` counts.

## 6. Without `@Version`: Atomic Conditional `UPDATE`

A use case that only needs to **decrement stock if enough remains** can use an atomic SQL update instead of JPA read–modify–write:

```sql
UPDATE inventory_stock
   SET available = available - :quantity,
       version = version + 1
 WHERE sku = :sku
   AND available >= :quantity;
```

The repository runs the statement and returns affected row count:

```java
@Modifying
@Query(value = """
    UPDATE inventory_stock
       SET available = available - :qty,
           version = version + 1
     WHERE sku = :sku
       AND available >= :qty
    """, nativeQuery = true)
int decrementIfEnough(
    @Param("sku") String sku,
    @Param("qty") int qty
);
```

Keep this method in Inventory's internal repository and invoke it **inside the service transaction**. In PostgreSQL, competing conditional `UPDATE`s on the same row coordinate via row locking and re-evaluating the predicate; when one unit remains, two requests subtracting one resolve so only one `UPDATE` modifies a row. Still verify on your production engine and isolation level.

### 6.1. Do Not Confuse Atomic Updates with Optimistic Version Checks

In the SQL above, the deciding predicate is `available >= :qty`, not `WHERE version = :expectedVersion`. That is an **atomic conditional update**. Incrementing `version` lets JPA readers holding stale versions detect the change on subsequent writes.

For explicit optimistic compare-and-swap:

```sql
UPDATE inventory_stock
   SET available = :newAvailable,
       version = version + 1
 WHERE sku = :sku
   AND version = :expectedVersion;
```

When affected rows equal `0`, treat it as a conflict/missing row and handle explicitly—never return success. The distinction lies in **which precondition the DB enforces**, so tests must reflect the use case's actual precondition.

### 6.2. Bulk Updates Bypass JPA Dirty Checking / Versioning by Default

JPQL bulk updates and native SQL skip per-entity `@Version` checks described in Section 3. If code executes:

```sql
UPDATE inventory_stock SET available = 0 WHERE sku = :sku;
```

`@Version` on the entity **does not automatically append** a version condition to that SQL. If a persistence context already loaded the entity, in-memory state turns stale; flush/clear/refresh appropriately when mixing JPA entities and bulk SQL.

**Essential tests** whenever production uses bulk updates:

- Modifies the exact rows matching the predicate.
- Never modifies unrelated rows/tenants.
- Never violates non-negative or domain invariants.
- Under concurrent JPA updates, never silently overwrites stale state undetected.
- Increments `version` intentionally when JPA readers depend on it.

Never pick `@Version` versus atomic SQL by personal preference: pick based on **the unit of consistency** to enforce and verify.

## 7. Constraints Protecting Invariants Directly at the Database

For ticket seat holds, relying solely on `@Version` across separate entities may not prevent **two `INSERT`s for the same seat**. They carry different IDs and therefore do not contend on a single JPA row/version. The rule “at most one active hold per seat” needs a **business key** enforced centrally.

PostgreSQL example:

```sql
CREATE TABLE seat_hold (
    hold_id UUID PRIMARY KEY,
    show_id UUID NOT NULL,
    seat_code VARCHAR(20) NOT NULL,
    status VARCHAR(16) NOT NULL,
    expires_at TIMESTAMPTZ,
    CONSTRAINT ck_seat_hold_status
        CHECK (status IN ('ACTIVE', 'RELEASED')),
    CONSTRAINT ck_seat_hold_active_expiry
        CHECK (status <> 'ACTIVE' OR expires_at IS NOT NULL)
);

CREATE UNIQUE INDEX ux_active_seat_per_show
    ON seat_hold(show_id, seat_code)
    WHERE status = 'ACTIVE';
```

What this schema enforces:

1. `hold_id` is unique.
2. `status` stays within valid values.
3. Every `ACTIVE` row carries `expires_at`.
4. Within one show, each `seat_code` has **at most one `ACTIVE` row**.
5. Multiple `RELEASED` rows for the same seat/show are permitted for history.

**Read carefully:** A partial unique index does not mean “once expiry passes, the row stops counting as active automatically.” If the app leaves `status='ACTIVE'` after `expires_at` passes, the index **still blocks** a new `ACTIVE` hold. A service/job must transition expired rows to `RELEASED`/`EXPIRED` (or handle expiration explicitly) before granting a new hold.

Do not attempt index predicates like `WHERE expires_at > now()` to make the index “know current time”: PostgreSQL index predicates require immutable expressions, and time-varying conditions do not express a durable storage invariant. Use **explicitly transitioned status** and test state transitions.

### 7.1. When Is `UNIQUE` Better Than `@Version`?

| Scenario | `@Version` | Unique constraint / index |
| --- | --- | --- |
| Two transactions update **the same loaded entity** | Detects stale updates | Does not protect directly without a suited business key |
| Two transactions **INSERT two rows with different IDs** for the same seat | Insufficient unless sharing a parent aggregate/version | Directly protects the business key |
| Another module writes duplicate seats via native SQL | Can bypass JPA versioning | Database still enforces the index |
| Reading and updating multiple rows of one aggregate | Helpful with consistent root/version design | Constraints guard DB-expressible conditions |
| “Only one ACTIVE” per `(show, seat)` pair | Unnatural when each hold is its own row | Partial unique index fits PostgreSQL cleanly |

One invariant often benefits from multiple layers: API validation gives clear errors, JPA versioning prevents overwrites, and DB unique/check constraints act as the **last line of defense** against non-service writes.

## 8. Testing `UNIQUE` Directly: The Error Must Come from the Database

This test deliberately bypasses validation/services to prove **the real database** enforces the business key. Use an isolated test schema and `JdbcTemplate` (no test-managed transaction wrapping the method):

```java
package com.example.tickets.seating;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.OffsetDateTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class SeatHoldUniqueIndexTests {

    @Autowired JdbcTemplate jdbc;

    @Test
    void twoActiveHoldsForSameSeatCannotExist() {
        UUID showId = UUID.randomUUID();
        String seat = "A-01";
        var expiry = OffsetDateTime.parse("2027-01-01T10:00:00Z");

        try {
            insertActive(UUID.randomUUID(), showId, seat, expiry);

            assertThatThrownBy(() ->
                insertActive(UUID.randomUUID(), showId, seat, expiry)
            ).isInstanceOf(DuplicateKeyException.class);

            Integer activeCount = jdbc.queryForObject("""
                SELECT count(*) FROM seat_hold
                 WHERE show_id = ?
                   AND seat_code = ?
                   AND status = 'ACTIVE'
                """, Integer.class, showId, seat);

            assertThat(activeCount).isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM seat_hold WHERE show_id = ?", showId
            );
        }
    }

    private void insertActive(
        UUID holdId,
        UUID showId,
        String seat,
        OffsetDateTime expiry
    ) {
        jdbc.update("""
            INSERT INTO seat_hold
              (hold_id, show_id, seat_code, status, expires_at)
            VALUES (?, ?, ?, 'ACTIVE', ?)
            """, holdId, showId, seat, expiry);
    }
}
```

Requirements: migrations created `ux_active_seat_per_show`, a real PostgreSQL datasource is active, and no test-managed transaction wraps the class. Spring JDBC typically translates PostgreSQL unique violations (`SQLSTATE 23505`) to `DuplicateKeyException`; with other drivers/translators, assert the exact translated type rather than catching generic exceptions.

**Cleanup note:** `finally` deletes only rows matching this test's `showId`. If child tables/FKs or consumers reference the hold, delete in FK order after workers stop. Never run whole-table `DELETE FROM seat_hold` when suites may run in parallel.

### 8.1. Test Valid Cases Alongside Rejected Cases

A poorly written index can reject too much. Add:

| Given | When | Then |
| --- | --- | --- |
| `ACTIVE (show A, seat 01)` | `INSERT ACTIVE (show A, seat 01)` | Rejected |
| `ACTIVE (show A, seat 01)` | `INSERT ACTIVE (show A, seat 02)` | Succeeds |
| `ACTIVE (show A, seat 01)` | `INSERT ACTIVE (show B, seat 01)` | Succeeds |
| `RELEASED (show A, seat 01)` | `INSERT ACTIVE (show A, seat 01)` | Succeeds |
| `ACTIVE (show A, seat 01)` | Transition old row to `RELEASED` then `INSERT` new `ACTIVE` | Succeeds per transaction/policy |

These cases catch accidental `UNIQUE(seat_code)` across all shows, or an unpredicated index lacking `WHERE status = 'ACTIVE'` that blocks historical holds.

## 9. Testing `CHECK` and `FOREIGN KEY`: Rejecting Bad Data Even When Bypassing Services

For `inventory_stock`:

```java
@Test
void databaseRejectsNegativeAvailable() {
    String sku = "IT-" + UUID.randomUUID();
    jdbc.update(
        "INSERT INTO inventory_stock(sku, available, version) VALUES (?, 2, 0)",
        sku
    );

    try {
        assertThatThrownBy(() -> jdbc.update(
            "UPDATE inventory_stock SET available = -1 WHERE sku = ?",
            sku
        )).isInstanceOf(DataIntegrityViolationException.class);

        Integer stillAvailable = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
        assertThat(stillAvailable).isEqualTo(2);
    } finally {
        jdbc.update(
            "DELETE FROM inventory_stock WHERE sku = ?", sku
        );
    }
}
```

This assumes the AssertJ/JUnit/JDBC imports from Section 8 plus `org.springframework.dao.DataIntegrityViolationException`. The failing `UPDATE` runs under auto-commit without a test-managed transaction; inside an active transaction, PostgreSQL enters an **aborted** state requiring rollback before executing the follow-up `SELECT`.

**`CHECK` does not replace optimistic locking:** it blocks `-1`, yet cannot block two transactions writing `0` from snapshot `1` while both report success. Thus `CHECK` tests and contention tests verify distinct properties.

### 9.1. Testing Foreign Keys

Suppose the reservation schema includes:

```sql
CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (sku) REFERENCES inventory_stock(sku)
);
```

Direct test:

```java
String missingSku = "IT-NOT-EXIST-" + UUID.randomUUID();

assertThatThrownBy(() -> jdbc.update("""
    INSERT INTO stock_reservation(reservation_id, sku, quantity)
    VALUES (?, ?, 1)
    """, UUID.randomUUID(), missingSku))
    .isInstanceOf(DataIntegrityViolationException.class);
```

The goal is ensuring **the database rejects dangling references**, not testing friendly API error messages. A separate service-layer test should verify database errors translate properly when reachable from user commands.

### 9.2. Positive Cases Are Also Necessary

An overly strict constraint can break all writes while “bad data fails” tests stay green. Pair every constraint with **positive cases**: `available=0` is accepted, `quantity=1` is valid, reservations referencing existing SKUs succeed, and active holds on different seats succeed.

## 10. Testing `UNIQUE` When Two Transactions `INSERT` Concurrently

Section 8 inserts two records **sequentially**. That proves the index was declared, not that the service handles **a race between two callers**.

A contention test needs:

1. A `showId` scoped exclusively to this scenario.
2. Two independent worker transactions with no test-level `@Transactional`.
3. Both receiving the exact same `showId` and `seatCode`, with different `holdId/requestId`.
4. A barrier letting both workers reach `INSERT` together (without forcing identical commit timing).
5. Waiting for both **transactions to conclude** via `Future.get(...)`.
6. Asserting **one commits** and **one hits a unique conflict** or translates to `SeatAlreadyHeld` per contract.
7. Asserting the database holds **exactly one `ACTIVE` row**, never two success receipts.
8. Cleaning up scenario data after all workers stop.

```mermaid
sequenceDiagram
    participant A as Worker A / Tx A
    participant DB as PostgreSQL seat_hold
    participant B as Worker B / Tx B
    A->>DB: INSERT ACTIVE(show=S, seat=A-01, hold=H1)
    B->>DB: INSERT ACTIVE(show=S, seat=A-01, hold=H2)
    Note over DB: Partial UNIQUE locks the business key
    DB-->>A: One transaction commits
    DB-->>B: Other transaction hits unique conflict
    Note over A,B: Winner A/B may swap; invariant must never invert
```

In PostgreSQL, a transaction inserting a key conflicting with an uncommitted row **blocks waiting** for the first transaction to commit or roll back. Never write a test expecting one worker to fail **before** letting the other commit, as that deadlocks the test itself. Use bounded timeouts waiting for transactions to conclude—never fixed `Thread.sleep`.

### 10.1. Separating Database Errors from Domain Errors

A repository test may assert `DuplicateKeyException`. A **public module API**, however, should define domain errors:

```java
// seating.holds module API; do not leak SQLState/ConstraintViolationException.
public class SeatAlreadyHeld extends RuntimeException {
    public SeatAlreadyHeld(String seat) {
        super("Seat already held: " + seat);
    }
}
```

An implementation may use `INSERT ... ON CONFLICT ... DO NOTHING` checking affected rows to branch cleanly, or translate constraint violations at the **appropriate transaction boundary**. Not every `DataIntegrityViolationException` means `SeatAlreadyHeld`: FK, status, other unique keys, and schema errors are distinct bugs that must not be misclassified.

If the exception surfaces **at commit after the service method returns**, an in-method `try/catch` will not catch it. Design flush placement, transaction boundaries, and error mapping accordingly.

## 11. Failure Timing: `save()`, `flush()`, or `commit()`?

The same invariant can fail at different stages:

| Action | What is observed | What is not proven |
| --- | --- | --- |
| `entityManager.persist(...)`/`repository.save(...)` | JPA accepted the entity; SQL may or may not have fired | Data committed |
| `flush()`/`saveAndFlush(...)` | Pending SQL sent to DB; some constraints/version conflicts detected | Transaction committed |
| `commit` | Transaction completes durably or fails | Async consumers finished |
| DB read after proxied service returns cleanly | State committed under normal service transaction semantics | External non-DB side effects succeeded |

### 11.1. Why Testing `save` and Asserting the Entity Is Insufficient

```java
StockRow row = stocks.findById(sku).orElseThrow();
row.reserve(1);
stocks.save(row);
assertThat(row.getAvailable()).isEqualTo(1);
```

This asserts only the in-memory object after `reserve`, which passes even if the transaction later fails with an optimistic conflict and rolls back. Let the transaction finish, read **from the DB in a fresh scope**, and verify outcomes across both transactions.

### 11.2. Deferrable Constraints and Commit-Time Errors

Some database-supported constraints can be declared `DEFERRABLE`, deferring evaluation until commit. In that case `flush()` **is not enough** to prove data validity.

PostgreSQL specifics:

- Standard **UNIQUE constraints** can support `DEFERRABLE` syntax.
- The partial unique index `WHERE status='ACTIVE'` in Section 7 **is not** a deferrable unique constraint in the same way.
- `CHECK` constraints in PostgreSQL **cannot** be declared deferrable like foreign keys or unique constraints.
- Once a violation aborts a transaction, do not issue further queries on that aborted transaction.

To test commit-time failures, invoke a **real Spring transactional service** from a test **without an enclosing test transaction**, or catch exceptions outside `TransactionTemplate.execute(...)`, then verify unchanged DB state in a fresh transaction.

### 11.3. Translate Errors Where They Surface

If an API should return `409 Conflict` on optimistic conflicts, check where its transaction boundary sits (HTTP layer, service proxy, or orchestration). A `try/catch` around `repository.save(...)` inside the method misses errors thrown **after the method returns** when the transaction interceptor commits.

Therefore, integration tests should exercise **the service caller** to verify error mapping, not just a repository test catching exceptions on `saveAndFlush`.

## 12. Isolation Levels and Locking Policies Affect Tests

`@Version` and constraints depend on the concrete DB engine and isolation level; never swap PostgreSQL for H2 assuming interleavings behave identically.

### 12.1. Key Differences to Watch

- **READ COMMITTED:** each statement gets a fresh snapshot; PostgreSQL `UPDATE` waits on row locks and re-evaluates conditions after the concurrent transaction commits.
- **REPEATABLE READ/SERIALIZABLE:** contention can terminate with serialization failures or different error types; retry policies must match real exceptions.
- **Pessimistic locking** (`SELECT ... FOR UPDATE`, `LockModeType.PESSIMISTIC_WRITE`) holds row locks to serialize operations at the cost of higher wait/deadlock risk.
- **Optimistic locking** avoids blocking readers; conflicts surface on stale updates.
- **Unique indexes** force concurrent `INSERT`s with matching business keys to contend at the DB even without prior reads.

### 12.2. Minimum Verification Scenarios

| Test | Initial data | Contention | Postcondition |
| --- | --- | --- | --- |
| Optimistic stale update | Stock version `0`, available `2` | 2 tx read `0`, both subtract `1` | 1 commit, 1 conflict, version `1` |
| Atomic update | Available `1` | 2 tx execute `WHERE available>=1` | 1 affected row, 1 zero, stock `0` |
| Unique seat hold | No `ACTIVE` for show/seat | 2 `INSERT ACTIVE` | 1 `ACTIVE` row |
| Check constraint | Available `2` | `UPDATE` to `-1` | Rejected, still `2` |
| Foreign key | Missing SKU | `INSERT` reservation for SKU | Rejected |
| Idempotent retry | Request `R` accepted once | Replay `R` | Never decrements stock twice |

Do not hardcode one single exception class across engine/isolation changes. Separate **the invariant that must hold** from **the permitted technical failure modes** under the contract.

### 12.3. Repeated Runs Still Do Not Constitute Formal Proof

Running contention tests repeatedly raises race-detection odds without covering every possible schedule. Invest in **DB constraints, atomic SQL predicates, sound transaction semantics, and barrier-controlled tests** rather than adding thousands of `Thread.sleep` iterations.

## 13. Configuring `@ApplicationModuleTest` with Real PostgreSQL

Examples above require a database matching production's **engine and real DDL**. One setup with Spring Boot `@ServiceConnection` support:

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresConstraintTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Autowired JdbcTemplate, repositories, and @Test methods
    // like the optimistic/constraint tests shown earlier.
}
```

This is a **configuration skeleton**, not a full test without assertions. It needs Spring Modulith test, Spring Boot test/testcontainers integration (Spring Boot 3.1+), Testcontainers JUnit/PostgreSQL, JDBC driver, JPA/JDBC, and a container runtime. Match PostgreSQL major version and extensions to production rather than assuming the sample image matches your deployment.

Example test properties with Flyway:

```properties
spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration
spring.jpa.hibernate.ddl-auto=validate
spring.datasource.hikari.maximum-pool-size=8
```

Pool size `8` is illustrative: tests with two live concurrent transactions need enough simultaneous connections plus room for auxiliary queries. A pool of size `1` causes tests to **time out before the barrier**, which is not an optimistic locking conflict.

### 13.1. Give Each Test an Independent Fixture

Avoid:

```sql
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available, version)
VALUES ('SKU-SHARED', 2, 0);
```

on a database/schema running multiple parallel tests. For contention tests, generate `String sku = "IT-" + UUID.randomUUID()`, insert one committed row, let both workers of **that same test** contend on that SKU, and delete only that SKU once workers stop.

Omit `@Transactional` on the test class when verifying **two separate committing/rolling-back transactions**. For sequential unique-violation checks, auto-commit `JdbcTemplate` with an exclusive fixture keeps postcondition inspection straightforward.

### 13.2. Two Kinds of Isolation—Never Mix Them Up

```text
Between test scenarios:
  Test A (SKU-A)       Test B (SKU-B)
  → distinct data      → distinct data

Inside Test A:
  Worker A1 ------+
                  +----> SAME SKU-A, separate transactions
  Worker A2 ------+
```

Giving each worker in a contention test **a different SKU or database** defeats the entire point of testing contention. Conversely, letting outside test classes mutate `SKU-A` creates noise that cannot be attributed cleanly.

### 13.3. Watch Testcontainers Lifecycles and Spring Context Caching

`static @Container` typically follows test-class lifecycle. Spring Test caches `ApplicationContext` across matching configurations. Ensure cached contexts **never point to a stopped container**, or use a long-lived suite singleton container paired with strict data namespacing.

`@DirtiesContext` affects the Spring context cache; it does not delete committed rows from the database. Sharing a container trims startup latency without automatically isolating schemas per test.

### 13.4. Testing Seating Alongside Inventory

Place `@ApplicationModuleTest` in the package of the module under test. For SeatAllocation/Seating, write a dedicated test **inside that module** ensuring migrations create `ux_active_seat_per_show`, rather than loading everything into Inventory just to test Seating's SQL.

When testing Booking → Seating workflows, use `BootstrapMode.DIRECT_DEPENDENCIES` or a deliberate multi-module integration test. Neither automatically splits databases, seeds fixtures, or proves locking correctness.

## 14. Module Boundaries: Only the Data Owner Defines Invariants

If `ordering` can inject `inventory`'s repository and subtract stock itself, Inventory's optimistic locking tests **cannot protect** against an Ordering path that bypasses versioning.

Structure example:

```text
com.example.shop/
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   └── ReserveStock.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockRow.java
│           └── StockJpaRepository.java
└── ordering/
    ├── package-info.java
    └── internal/PlaceOrderService.java
```

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

Ordering only calls `InventoryReservations.reserve(...)`; `StockJpaRepository`, `@Version`, locking policy, and atomic SQL belong strictly to Inventory.

### 14.1. Architecture Tests Catch Faults Database Tests Miss

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesKeepPublishedBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` catches dependency cycles, imports of closed-module internals, and disallowed dependencies beyond `allowedDependencies`. Yet it **does not**:

- Execute two concurrent transactions.
- Verify versions actually increment.
- Verify partial unique indexes migrated.
- Catch raw SQL strings mutating another module's tables via `JdbcTemplate`.
- Verify events fire only after accepted transactions.

Thus you need **architecture tests + database constraint tests + service-level concurrency tests**. Passing one layer never substitutes for the other two.

### 14.2. Cross-Module SQL Review

Anti-pattern:

```java
// ordering/internal/PlaceOrderService.java
jdbc.update("""
    UPDATE inventory_stock
       SET available = available - 1
     WHERE sku = ?
    """, sku);
```

This creates **zero Java type dependencies** on Inventory classes because it references only `JdbcTemplate` and a table name inside a string. `ApplicationModules.verify()` will not necessarily catch it. Code reviews, SQL ownership checks, and database privileges where feasible must block that write path.

## 15. Post-Transaction Events: Conflicted Versions Must Never “Emit Success”

Suppose Inventory records `StockReserved` on the aggregate after `repository.save(...)`, or a service publishes application events inside a transaction. A request **failing due to optimistic locking or a unique constraint** must never cause Fulfillment to act as if a reservation committed.

A common trap:

```text
Transaction A:
  read version 0
  prepare reservation + register StockReserved
  repository.save(...) may publish event inside transaction
  flush/commit detects optimistic conflict
  ROLLBACK
```

`PublishedEvents` can observe an event published **before** the transaction rolls back. It does not prove the event represents a committed outcome.

### 15.1. Three Distinct Assertions

| Claim to verify | How to verify |
| --- | --- |
| Domain event was published | `PublishedEvents` matching request/reservation ID |
| Reservation/stock committed | Read database after service transaction ends |
| Consumer produced post-commit side effect | Observe `AFTER_COMMIT`/`@ApplicationModuleListener` and consumer data |

### 15.2. Conflict + Event Scenario

1. Seed stock/seat and prepare two distinct requests.
2. Race both requests so **exactly one** reservation commits.
3. Assert **accepted record count is one** and stock/seat state matches.
4. If the consumer is a post-commit listener, await completion and assert **one business side effect** tied to the accepted reservation.
5. Assert zero side effects for the rejected request/hold.
6. When events can retry, assert consumer idempotency (e.g., unique `reservation_id` in Fulfillment's table).

Never use raw `PublishedEvents` count alone to verify **successful reservation count** when events publish pre-commit. Also, under `@ApplicationModuleTest(STANDALONE)`, consumers in other modules are not bootstrapped—use an appropriately scoped integration test.

### 15.3. `@ApplicationModuleListener` and the Publication Registry

When Spring Modulith uses `@ApplicationModuleListener` and the Event Publication Registry, test each path separately: producer commit, consumer failure, incomplete publications, retries/resubmission, and duplicate delivery. Registry persistence/schema config depends on framework version and module setup; never assume every application event is durably stored simply from adding the annotation.

**After producer commit, consumer failure cannot automatically roll back the producer's completed transaction.** If workflows require end-to-end confirmation, design states, compensation, and idempotency around business needs.

## 16. Adding `@Version` or `UNIQUE` to Schemas Already Containing Data

Tests on an empty DB can pass while production migrations fail on historical rows.

### 16.1. Adding a Version Column to an Existing Table

Suppose `inventory_stock` previously lacked `version`:

```sql
ALTER TABLE inventory_stock
    ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

On legacy rows, verify every row gets a valid version and new ORM mappings read/write cleanly. When multiple app versions coexist, older code can execute `UPDATE`s without incrementing `version`, **defeating optimistic locking against legacy writers**. That is a rollout compatibility issue not solved by `DEFAULT 0` alone.

**Upgrade test:** Build the old schema, seed historical rows, run the new migration, assert version backfills, and run contention tests **with new code**. If older app instances coexist during rollout, test compatibility or retire old writers before relying on version protection.

### 16.2. Adding `UNIQUE` When Duplicates Already Exist

Suppose legacy `seat_hold` holds two `ACTIVE` rows for one `(show_id, seat_code)`:

```sql
SELECT show_id, seat_code, count(*)
FROM seat_hold
WHERE status = 'ACTIVE'
GROUP BY show_id, seat_code
HAVING count(*) > 1;
```

`CREATE UNIQUE INDEX ... WHERE status='ACTIVE'` **fails** if existing rows violate it. Never delete an arbitrary hold just to push the migration through: establish a business policy deciding which hold wins, how related payments/bookings are handled, and audit trails.

**Upgrade test:** Initialize the legacy schema with legacy-valid data, including a duplicate case if previously permitted. Execute deliberate data normalization, then create the unique index; assert data is preserved/transitioned per policy and new duplicates are rejected.

### 16.3. Schema Versions and Rolling Deployments

During rolling updates:

- New code may depend on new columns/indexes **only after compatible migrations apply**.
- Old code must not keep writing in ways that ignore versions or violate new constraints.
- For backward-incompatible changes, use expand–contract rollouts or controlled writer cutovers.
- Run both **fresh migration tests** and **upgrade tests with legacy data**, never relying solely on `hibernate.ddl-auto=create-drop`.

Constraints protect data integrity, yet turning them on while incompatible old apps still run causes user-facing errors. Quality gates must inspect **both invariants and rollout readiness**.

## 17. False-Green Tests to Actively Eliminate

| Deceptive test | Why it is insufficient | How to fix |
| --- | --- | --- |
| Has `@Version`, asserts `version != null` | Does not prove two stale updates conflict | Two transactions read same version then both update |
| Calls `reserve()` twice **sequentially** and asserts non-negative | Never reproduces two snapshots with identical version | Post-read barrier or real contention test |
| `assertThat(entity.getAvailable()).isEqualTo(0)` | Inspects only the in-memory persistence context object | Query DB after commit/rollback |
| Test has `@Transactional` and rolls back at end | Service may not have committed; test opened the tx | Production-style test with no enclosing tx |
| Runs H2 with `@Version` and treats it as PostgreSQL | Dialect, locks, exceptions, isolation differ | Testcontainers with production-type engine |
| Asserts only PostgreSQL `CHECK available >= 0` | Two success receipts can both write `0` | Assert accepted count and reservation count |
| Tests unique `INSERT` only sequentially | Does not verify contention or service mapping | Two transactions concurrently `INSERT` same key |
| Catches all `DataIntegrityViolationException` as `SeatAlreadyHeld` | Masks FK, CHECK, or schema errors | Classify constraints/`SQLState` cleanly |
| Tests `repository.save(...)` does not throw | Conflicts can surface at flush/commit | End transaction and catch at boundary |
| Bulk SQL `UPDATE` expected to honor `@Version` | Bulk/native queries bypass version checks | Explicit CAS/conditional update + dedicated test |
| Asserts only that event published | Event can publish before rollback | Verify DB commit and `AFTER_COMMIT` listeners |
| `verify()` passes | Proves module rules only, not DB constraints | Architecture + DB/integration tests |
| Unique index succeeds on empty DB | Does not prove migration on historical data | Upgrade tests with risky legacy rows |
| Retries conflict inside same transaction | Persistence context may be rollback-only | Retry in fresh transaction, bounded and idempotent |

### 17.1. A Litmus Question for Test Quality

Try **deliberately disabling the protection** in a test environment:

- Remove `@Version` or run an update skipping the version check.
- Drop the unique index (on a freshly provisioned test DB) and run duplicate tests.
- Replace `WHERE available >= :quantity` with an unconditional update.

A strong test must **fail right where expected** or expose the broken invariant. If it stays completely green, it may be asserting something unrelated. Run such mutation checks strictly in isolated test environments—**never** drop constraints on shared/production databases or alter deployed migrations to make tests pass.

## 18. CI Quality Gate Matrix for Optimistic Locking and Constraints

Recommended layering:

```text
Pull request
   |
   +-- Domain/unit tests
   |      → reserve() rejects invalid quantities
   |
   +-- Architecture
   |      → ApplicationModules.verify()
   |      → Ordering never imports Inventory repositories
   |
   +-- PostgreSQL module tests
   |      → JPA @Version: 2 transactions, 1 conflict
   |      → Atomic SQL: accurate affected rows and available
   |      → CHECK/UNIQUE/FK: directly reject bad writes
   |
   +-- Use-case integration
   |      → Two callers, zero oversell / duplicate holds
   |      → Proper retry transactions and idempotency
   |
   +-- Event/transaction tests
   |      → Loser rolls back, zero bogus AFTER_COMMIT side effects
   |
   +-- Migration/compatibility tests
   |      → Fresh schemas and legacy data upgrades
   |
   +-- All required gates pass → eligible for merge review
```

### 18.1. Evidence Must Be Measured at Three Layers

| Layer | Evidence | If failing |
| --- | --- | --- |
| **ORM/SQL** | Stale updates rejected; atomic updates return exact affected rows | Check queries, versions, transactions |
| **Database** | `UNIQUE`/`CHECK`/FK enforce invariants; final rows valid | Check DDL, migrations, engine |
| **Business/module** | API accepts only valid count, returns domain errors, emits accurate events | Fix orchestration, error mapping, idempotency |

Include the architecture gate because if another module can bypass repositories/constraint logic, testing only the owning service does not protect the whole application.

### 18.2. Conditions for Reliable CI Execution

- PostgreSQL/Testcontainers must genuinely run; missing container runtimes **fail the job loudly** instead of silently falling back to H2.
- Flyway/Liquibase migrations build tables/indexes; never hide missing DDL behind Hibernate `create-drop`.
- Contention tests use **two transactions**, committed fixtures, ample connection pools, and finite timeouts.
- Omit `@Transactional` on test methods when testing independent service commits.
- Per-test data/`requestId`s use isolated namespaces; avoid whole-table `DELETE`s on shared parallel schemas.
- Wait for both `COMMITTED` and `CONFLICT` transactions to finish before reading postconditions.
- Never swallow arbitrary exceptions; connection errors, unexpected deadlocks, or timeouts must surface clearly.
- Async/event tests await conditions with timeouts and clean up after consumers finish.
- Test discovery works under JUnit/Maven/Gradle; architecture, DB, and integration jobs are **mandatory gates**.

A test written on disk yet skipped by tags or profiles is not a real quality gate.

## 19. Hands-On Exercise: Two Callers Holding the Last Seat

A ticketing app has three modules:

```text
booking → seatallocation::holds
payment → booking::events

seatallocation:
  tables: show_seat, seat_hold
  invariant: only one ACTIVE hold / (showId, seatCode)

booking:
  contract: place booking after seat hold is accepted

payment:
  contract: one payment request / bookingId
```

### 19.1. Technical Tasks

1. Design schemas `show_seat(show_id, seat_code, version, state)` and `seat_hold(hold_id, show_id, seat_code, status, expires_at)`.
2. Decide explicitly **which invariant** is protected by `show_seat`'s `@Version` and **which invariant** by `seat_hold`'s partial unique index.
3. Implement `SeatHolds.hold(showId, seatCode, requestId)` via the published `@NamedInterface("holds")` API.
4. Write a repository test: two transactions load `show_seat.version = 0`, pause at a post-read barrier, update; assert one optimistic conflict.
5. Write a constraint test: two active holds with different `holdId`s for the same show/seat; assert duplicate is rejected.
6. Write an **API-level** contention test: two distinct requests try holding one seat; only one succeeds and exactly one `ACTIVE` hold exists.
7. Write positive tests: a different seat in the same show, or the same seat code in a different show, succeeds.
8. Transition an old hold `ACTIVE → RELEASED`; then create a new hold and assert the partial index does not block it wrongly.
9. Simulate a Booking transaction rolling back after creating a hold. State clearly: if Booking and SeatAllocation share a transaction manager, what rollback is mandatory; if separate resources, what compensation is needed.
10. Test `BookingPlaced` and Payment's listener: a failed hold never produces a post-commit payment request.
11. Run `ApplicationModules.verify()` blocking `booking` from importing `seatallocation.internal.SeatHoldRepository`.
12. Outline a migration plan when the legacy DB already contains **two `ACTIVE` holds** on the same seat.

### 19.2. Reference Solution Matrix

| Decision | Approach to consider | Test evidence |
| --- | --- | --- |
| Updating one `show_seat` row | `@Version` or atomic CAS | Two transactions read same version; stale update blocked |
| No duplicate `ACTIVE` hold | `UNIQUE INDEX ... WHERE status='ACTIVE'` | Duplicate `INSERT` rejected on PostgreSQL |
| “Seat busy” API error | Domain exception/result defined by SeatAllocation | Caller receives clean error, never raw `SQLState` |
| Booking barred from writing `seat_hold` | Named interface + `allowedDependencies` | `ApplicationModules.verify()` |
| Producer rollback | Zero bogus committed holds/bookings | Post-transaction DB read |
| Payment events | `AFTER_COMMIT`, idempotency by booking ID | Zero payments for rolled-back bookings; retries create no duplicates |
| Schema upgrade | Backfill/deduplicate before creating index | Migration test on `V1` data containing duplicates |

### 19.3. A Question Distinguishing the Two Mechanisms

Suppose only `@Version` sits on each `SeatHoldRow`, while each request inserts a **row with a different ID**. Are two requests guaranteed to collide on version? **No**. Each new row has its own version, so both can insert. When the invariant is **at most one `ACTIVE` per show/seat pair**, you need a unique business key or another verified shared locking/aggregate strategy. In PostgreSQL, a partial unique index pairs cleanly with `status='ACTIVE'`.

## 20. Acceptance Checklist

- [ ] Identify the concrete invariant before choosing `@Version`, atomic updates, or DB constraints.
- [ ] Optimistic locking tests use **two independent transactions/persistence contexts**.
- [ ] A barrier guarantees both workers read the same version before updating.
- [ ] Fixtures commit before workers run; tests are not accidentally wrapped in an outer transaction.
- [ ] Tests assert **one commit, one conflict**, final version, and final DB values after completion.
- [ ] Never lump every exception into optimistic conflict; timeouts and connection errors still fail loudly.
- [ ] When services retry, retries open a fresh transaction, reload state, and are bounded.
- [ ] Duplicate requests supply idempotency keys; never reserve/decrement twice after timeouts.
- [ ] Bulk JPQL/native SQL is reviewed because it can bypass `@Version`.
- [ ] When using atomic updates, assert affected rows and invariants across two real callers.
- [ ] `CHECK` constraints are tested via SQL bypassing service validation.
- [ ] `UNIQUE`/partial unique indexes are tested for both violating and valid cases.
- [ ] Foreign keys are tested with existing and nonexistent references.
- [ ] Never confuse `saveAndFlush` with commit; read data after the transaction genuinely finishes.
- [ ] For deferred constraints, catch commit-time errors rather than asserting only at `save()`.
- [ ] Never use `available >= 0` alone as proof against overselling.
- [ ] Never use fixed `Thread.sleep` to simulate contention.
- [ ] Test on PostgreSQL/production-type engines with real migrations, never silently falling back to H2.
- [ ] Wait for concurrent workers to stop before cleaning up fixtures.
- [ ] With `AFTER_COMMIT` events, losing requests produce zero success side effects.
- [ ] Event publication/retries are tested separately when using registries or async consumers.
- [ ] `@ApplicationModuleTest` verifies behavior inside the repository-owning module.
- [ ] `ApplicationModules.verify()` blocks internal imports, cycles, and disallowed dependencies.
- [ ] Review cross-module SQL strings because not every data coupling creates a Java dependency.
- [ ] Migrations adding versions/constraints are tested on both empty DBs and legacy data.
- [ ] CI enforces architecture, DB contention, service/event, and migration gates.

## 21. Conclusion

**Optimistic locking asks “am I modifying the exact version I read?”; constraints ask “is this database state allowed to exist at all?”.** Both protect against different failure modes and reinforce each other. `@Version` catches stale updates on managed entities; `UNIQUE`/`CHECK`/foreign keys guard data even against non-Java write paths; atomic conditional `UPDATE`s directly enforce available-stock predicates.

Tests strong enough to catch regressions must **genuinely induce conflicts**, complete real transactions, and assert **business outcomes alongside committed rows**. Keep these tests in the data-owning module, verify post-commit events/consumers where relevant, and enforce `ApplicationModules.verify()` with PostgreSQL/Testcontainers in CI quality gates. That way “green tests” mean not merely that annotations or indexes exist, but that competing requests **cannot break the invariants your module promises to protect**.
