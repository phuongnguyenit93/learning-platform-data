# Designing Version Conditions When Bulk Updates Require Conflict Control

In a JPA application, an operation such as "bulk-approve 500 purchase orders" is often executed via an `UPDATE` statement instead of loading 500 entities and calling `save` on each one. This reduces read/write round trips and entity-management overhead, while introducing a critical question: **how do we guarantee we only update rows that are still at the exact version the caller viewed or confirmed?**

The answer is designing the operation around the *compare-and-set* (CAS) principle: each row is modified only when its identifier, expected version, and business conditions still match. Upon successful modification, increment the version; before committing, compare the update count against the requested target set.

## 1. Why Isn't `@Version` Alone Enough for Bulk Updates?

For entities managed inside a persistence context, JPA supports optimistic locking via `@Version`:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    // Constructor, getters, and business methods omitted.
}

enum OrderStatus {
    PENDING, APPROVED, CANCELLED
}
~~~

When updating a JPA-managed `PurchaseOrder` and flushing, the provider has a mechanism to check the version, detect concurrent updates, and increment the version appropriately for optimistic locking.

However, a JPQL bulk update such as:

~~~jpql
update PurchaseOrder o
   set o.status = :newStatus
 where o.id in :ids
~~~

executes directly against the database. Under JPA semantics, **bulk updates do not automatically perform optimistic locking checks or increment the version field the way normal managed-entity updates do**. The statement also bypasses per-entity update lifecycles; entities already loaded in the persistence context may retain stale data.

Therefore, simply placing `@Version` on the entity and running the query above **does not prevent lost updates**. You must put the version predicate and version increment directly into the bulk update statement.

## 2. Define the Conflict Contract Before Writing the Query

Suppose a request transitions three orders from `PENDING` to `APPROVED` based on data the user viewed:

| ID | Caller Expected Version | Current DB Version | Current Status |
|---|---:|---:|---|
| 101 | 7 | 7 | PENDING |
| 102 | 7 | 8 | PENDING |
| 103 | 7 | 7 | PENDING |

Order 102 was modified by another transaction since it was read. Filtering only by ID and status could still overwrite order 102. The predicate `version = 7` excludes it from the update set.

For an **all-or-nothing** requirement, agree on four rules:

1. Each ID in the request has exactly one expected version; duplicate IDs are rejected.
2. Update rows only when **ID + expected version + business conditions** match.
3. Every successful update must advance the version, typically `version = version + 1` for numeric versions.
4. If the actual updated row count differs from the expected ID count, treat the request as failed and **roll back the entire transaction**, including rows temporarily modified by the statement.

Distinguish clearly: fewer updated rows than expected proves **one or more preconditions were not met**; the cause could be a stale version, invalid status, or nonexistent ID. You cannot deduce exactly which ID conflicted from a single total count.

## 3. One Bulk Update When All Rows Share the Same Expected Version

For a uniform requirement `expectedVersion = 7`, the JPQL query can be written as:

~~~jpql
update PurchaseOrder o
   set o.status = :newStatus,
       o.version = o.version + 1
 where o.id in :ids
   and o.version = :expectedVersion
   and o.status = :expectedStatus
~~~

Each part serves a specific purpose:

| Component | Meaning |
|---|---|
| `o.id in :ids` | Affects only the exact ID set requested by the caller. |
| `o.version = :expectedVersion` | Optimistic lock: rejects rows whose version changed. |
| `o.status = :expectedStatus` | Protects state-transition rules; a cancelled order cannot accidentally be approved. |
| `o.version = o.version + 1` | Invalidates any concurrent request carrying the old version after a successful edit. |
| Return value of `executeUpdate()` | Number of updated rows, used to check whether the whole request set succeeded. |

Conceptual SQL equivalent:

~~~sql
UPDATE purchase_orders
   SET status = 'APPROVED',
       version = version + 1
 WHERE id IN (101, 102, 103)
   AND version = 7
   AND status = 'PENDING';
~~~

With the data from the previous section, the statement modifies only IDs 101 and 103, returning an affected count of 2. If the request demands all 3 rows, the application must detect `2 != 3` and roll back; it must never silently commit two modified rows.

### Implementation Example with Spring Data JPA

`@Modifying` and `@Query` below are **Spring Data JPA** features, while the `UPDATE` syntax is JPQL:

~~~java
import java.util.Collection;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        update PurchaseOrder o
           set o.status = :toStatus,
               o.version = o.version + 1
         where o.id in :ids
           and o.status = :fromStatus
           and o.version = :expectedVersion
        """)
    int changeStatusAtVersion(
            @Param("ids") Collection<Long> ids,
            @Param("fromStatus") OrderStatus fromStatus,
            @Param("toStatus") OrderStatus toStatus,
            @Param("expectedVersion") long expectedVersion);
}
~~~

The service verifies the updated row count **within the same transaction**:

~~~java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderBatchService {
    private final PurchaseOrderRepository repository;

    public PurchaseOrderBatchService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void approveAllAtVersion(
            Collection<Long> requestedIds, long expectedVersion) {

        if (requestedIds == null || requestedIds.isEmpty()
                || requestedIds.contains(null)) {
            throw new IllegalArgumentException("Invalid ID list");
        }

        Set<Long> ids = new LinkedHashSet<>(requestedIds);
        if (ids.size() != requestedIds.size()) {
            throw new IllegalArgumentException("Duplicate IDs in request");
        }

        int changed = repository.changeStatusAtVersion(
                ids,
                OrderStatus.PENDING,
                OrderStatus.APPROVED,
                expectedVersion);

        if (changed != ids.size()) {
            throw new BatchPreconditionFailedException(
                    "Only updated " + changed + "/" + ids.size()
                    + " rows; request aborted");
        }
    }
}

class BatchPreconditionFailedException extends RuntimeException {
    BatchPreconditionFailedException(String message) {
        super(message);
    }
}
~~~

Because the exception is a `RuntimeException`, Spring's default `@Transactional` configuration marks the transaction for rollback. The `@Transactional` method must be invoked through active proxy/transaction management; if called internally bypassing the proxy, ensure an outer transaction wraps it. If the system catches exceptions inside the transaction without rethrowing, it must explicitly mark rollback to avoid committing partial updates.

**Applicability limit:** a single JPQL query with one `expectedVersion` is valid only when *every ID shares the same expected version*. You cannot pick one "representative" version for a list with mixed versions.

## 4. Multiple Rows, Each with Its Own Expected Version

In practice, requests typically look like:

~~~text
(id=101, expectedVersion=7)
(id=102, expectedVersion=4)
(id=103, expectedVersion=11)
~~~

The condition must preserve the **(ID, version) pair**. The following flawed query fails that requirement:

~~~sql
WHERE id IN (101, 102, 103)
  AND version IN (7, 4, 11)
~~~

Because it allows cross-pairing: ID 101 at version 4 would be accepted, even though the caller expected version 7 for ID 101. Likewise, never use `MAX(expectedVersion)` or an arbitrary shared version.

### Approach A — Conditional Update Per ID Inside One Transaction

A simple and maintainable approach for small or medium batches is running one conditional statement per pair:

~~~java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update PurchaseOrder o
       set o.status = :toStatus,
           o.version = o.version + 1
     where o.id = :id
       and o.version = :expectedVersion
       and o.status = :fromStatus
    """)
int changeOneAtVersion(
        @Param("id") long id,
        @Param("expectedVersion") long expectedVersion,
        @Param("fromStatus") OrderStatus fromStatus,
        @Param("toStatus") OrderStatus toStatus);
~~~

Define the input such as `record ExpectedRow(Long id, long expectedVersion) {}` (Java 17+). After validating the list is non-empty with no nulls or duplicate IDs, the service can run:

~~~java
@Transactional
public void approveAll(List<ExpectedRow> targets) {
    for (ExpectedRow target : targets) {
        int changed = repository.changeOneAtVersion(
                target.id(),
                target.expectedVersion(),
                OrderStatus.PENDING,
                OrderStatus.APPROVED);

        if (changed != 1) {
            throw new BatchPreconditionFailedException(
                    "Precondition no longer met for ID " + target.id());
        }
    }
}
~~~

Here `repository` is the repository declaring `changeOneAtVersion`; the service uses the same transaction for the entire loop. Each row's ID/version pair is preserved. If the third statement fails, the exception rolls back the previous two updates as well.

In return, this approach sends multiple `UPDATE` statements and, in the illustrative configuration, flushes/clears the persistence context after each statement. For large row volumes, consider JDBC batching or a specialized SQL statement instead of relying on a JPQL loop.

### Approach B — Sending a Table of Expected Pairs to the Database

For large batches, you can pass `(id, expected_version)` pairs via a temporary table, a database-supported data structure, or a batch input table, then join on **both columns** in one update statement. The example below uses **PostgreSQL** syntax, not standard JPQL:

~~~sql
WITH expected(id, expected_version) AS (
    VALUES (101, 7), (102, 4), (103, 11)
),
changed AS (
    UPDATE purchase_orders AS o
       SET status = 'APPROVED',
           version = o.version + 1
      FROM expected AS e
     WHERE o.id = e.id
       AND o.version = e.expected_version
       AND o.status = 'PENDING'
    RETURNING o.id
)
SELECT id FROM changed;
~~~

The `RETURNING` list identifies the exact IDs modified. The application compares the **returned ID set** with the **input ID set** and rolls back on mismatch (within the same transaction that ran the statement). In real code, pass values via parameters or temporary tables; never concatenate user input into SQL strings. If the database/driver lacks `RETURNING`, use updated row counts and diagnostic queries compatible with your DBMS.

Another option is `JdbcTemplate.batchUpdate` with `UPDATE ... WHERE id = ? AND version = ?`. JDBC drivers may report `Statement.SUCCESS_NO_INFO` instead of exact per-element row counts; if the contract requires proving every row succeeded, handle that case explicitly rather than treating it as equal to `1`.

## 5. What Happens When Two Transactions Modify the Same Row

Suppose ID 101 starts at version 7:

| Time | Transaction A | Transaction B |
|---|---|---|
| T1 | Receives request expecting version 7 | Receives request expecting version 7 |
| T2 | `UPDATE ... WHERE version = 7` succeeds; version becomes 8 | Has not written yet |
| T3 | Commits | Executes `UPDATE ... WHERE version = 7` once allowed to proceed |
| T4 | Done | Condition no longer matches, update count is 0; reports conflict |

The database uses write synchronization/row locking to determine the validity of concurrent updates; waiting and error details depend on isolation level, DBMS, and transaction timing. Placing the version predicate directly in the **write statement** is the safety latch. Reading the version first and then running an `UPDATE` without a version condition leaves a gap between read and write.

When encountering a conflict, the API layer can return `409 Conflict` or `412 Precondition Failed` if using conditional protocols such as `If-Match`. Return enough information for the caller to reload data and decide on a new action; avoid automatically reading the new version and overwriting against it without re-evaluating business intent.

## 6. Persistence Context, Transactions, and Consistency Scope

**Data already loaded in `EntityManager` can become stale.** Bulk JPQL does not re-synchronize the state of managed entities in the persistence context. If a `PurchaseOrder` was loaded before the statement, re-reading the same entity from the persistence context may still see the pre-update version/status.

In Spring Data JPA, `@Modifying(flushAutomatically = true, clearAutomatically = true)` triggers a flush before and clears the persistence context after the statement. This prevents keeping stale state, yet `clear` detaches **every** managed entity, and `flush` may push other pending edits to the database. Therefore, pay close attention to transaction boundaries and other entities currently in flight. In plain JPA, consider calling `flush()`, `clear()`, or `refresh()` at the right time when using `EntityManager.createQuery(...).executeUpdate()`.

**All-or-nothing requires a single transaction wrapping the entire job.** Observing a shortfall in updated rows and still committing produces partial updates. Conversely, if business rules allow "update whatever succeeds and report errors for the rest", design an explicit *partial success* contract, track each ID, and define clear transaction boundaries per item or chunk.

**Row-level versioning does not protect all cross-row invariants.** For example, a rule like "total approved amount per day must not exceed a limit" can be violated even when two transactions update two distinct rows, each passing its own CAS check. For invariants of that kind, add database constraints, appropriate locking, conditional updates on an aggregate summary row, or stronger isolation depending on the problem.

## 7. Common Design Mistakes

| Design | Risk | Resolution |
|---|---|---|
| Has `@Version` but bulk update filters only by ID | Bulk update bypasses automatic version checks | Put version in `WHERE`, increment version in `SET` |
| Filtering `id IN (...)` and `version IN (...)` separately | Cross-pairs ID and version wrongly | Constrain per pair or join a table of pairs |
| Increments version without filtering old version | Can still overwrite using stale data | Use both `WHERE version = expected` and `SET version = version + 1` |
| Filters version without incrementing version | Old requests can keep matching after update | Increment version in the same `UPDATE` statement |
| Accepts `changed < requested` and commits | Batch partially updated unintentionally | Compare count/ID set and roll back in the same transaction |
| Accepts duplicate IDs or empty requests while checking counts | Count check may be skewed or `IN ()` non-portable | Validate inputs, reject or normalize IDs before writing |
| Reads entity right after bulk update without syncing context | Reads stale in-memory state | Deliberately clear/refresh or use an appropriate transaction |
| Automatically retries with the new version | Can overwrite another user's decision | Return conflict, reload, and re-evaluate the request |

## 8. Expected Outcomes and Solution Selection

Consider a request for three IDs—101, 102, 103:

- **All three match ID/version/status:** updates all three rows, increments each version by one; commits successfully.
- **One row's version changed:** only two rows match; in all-or-nothing mode, compare results and roll back all three.
- **An ID does not exist or status is ineligible:** also a precondition failure; never assume every count mismatch is solely a version conflict.
- **Two concurrent requests for the same ID/version:** at most one request is accepted under the old version condition in committed update history; the other hits a mismatch or corresponding concurrency error and must be handled.
- **Retrying a request after it already succeeded:** the old version will no longer match. If the API needs idempotent retries after lost responses, design an idempotency key/operation log rather than removing version checks.

Implementation choice depends on data shape: use **one JPQL bulk update** when all rows share the same expected version and transition conditions; use **per-pair conditional updates in one transaction** for moderate batches; for large batches with distinct versions, consider **JDBC batching with per-row result verification** or **SQL joining an expected-pairs table and returning updated IDs**.

The decisive guard always lives at write time: `WHERE id = ... AND version = expectedVersion` (plus business conditions), and the version must increment inside the same operation. The update result then determines whether to commit or roll back under the batch contract.
