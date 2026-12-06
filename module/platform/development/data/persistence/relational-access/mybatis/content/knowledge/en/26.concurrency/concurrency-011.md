# Protecting Invariants Spanning Multiple Rows or Tables

A data invariant is a condition that must always hold after valid transactions. When a condition applies to a single row, you can use conditional updates, versions, or constraints on that row. When a condition depends on aggregating across multiple rows or tables, updating individual rows correctly is not enough to protect the overall rule.

For example, "total reserved seats never exceed capacity" cannot be protected solely by a version on each reservation row. Two transactions can insert two distinct reservations without directly conflicting on the same row, yet the final total still breaches the limit. A shared coordination mechanism must be established for transactions affecting the same invariant.

## 1. Identifying the scope of an invariant

| Invariant | Scope |
|---|---|
| Inventory of a single item is non-negative | Single row |
| Each tenant has a unique SKU | Multiple rows, expressible with a unique constraint |
| Reservation must reference an existing event | Cross-table relationship, expressible with a foreign key |
| Total active reservations do not exceed capacity | Multiple detail rows and a capacity configuration |
| Used quota equals sum of allocations | Multiple rows/tables must be updated consistently |
| Transfer between two accounts preserves total balance | Multiple rows and possibly an accompanying ledger table |

First look for DB constraints that can directly express the rule: `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, or specialized mechanisms supported by the DB.

However, an ordinary single-row `CHECK` is not a general tool for checking the `SUM` across all other rows. Do not write a multi-table aggregation inside a constraint assuming every DB supports it and coordinates concurrency as desired.

## 2. Atomic transactions alone do not prevent write skew

Suppose an event has one seat remaining and no reservations yet:

```text
A: reads total reserved = 0
B: reads total reserved = 0
A: sees 0 < 1, inserts reservation R1
B: sees 0 < 1, inserts reservation R2
A: commits
B: commits
```

Each transaction can be atomic: neither reservation is written partially. Yet the final state contains two reserved seats for a capacity of one.

```mermaid
flowchart TD
    A[Transaction A reads same condition] --> A1[Writes row R1]
    B[Transaction B reads same condition] --> B1[Writes row R2]
    A1 --> C[Does not necessarily conflict on the same row]
    B1 --> C
    C --> D[Aggregate invariant can be violated]
```

This is why simply adding `@Transactional` or adding a version to each newly inserted reservation is insufficient. Transactions must be coordinated on a shared resource, or use an isolation/constraint mechanism capable of enforcing that rule.

## 3. Create a coordinating row per invariant scope

A common design is maintaining the allocated count directly on the capacity row. Every create or cancel operation must update this row alongside the reservation table within one transaction.

PostgreSQL example:

```sql
CREATE TABLE event_capacity (
    event_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL,
    allocated INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_capacity_non_negative CHECK (capacity >= 0),
    CONSTRAINT ck_allocated_range
        CHECK (allocated >= 0 AND allocated <= capacity)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    event_id BIGINT NOT NULL REFERENCES event_capacity(event_id),
    quantity INTEGER NOT NULL,
    state VARCHAR(20) NOT NULL,
    CONSTRAINT ck_reservation_quantity CHECK (quantity > 0),
    CONSTRAINT ck_reservation_state CHECK (state IN ('ACTIVE', 'CANCELLED'))
);
```

There are two conditions to protect:

```text
0 <= event_capacity.allocated <= event_capacity.capacity

event_capacity.allocated
  = SUM(quantity of ACTIVE reservations for the event)
```

The `CHECK` on the capacity table guards the first condition. The second requires a consistent update protocol across both tables; it is not enforced automatically just because the schema has a foreign key.

## 4. Conditional update to claim quota atomically

Capacity mapper:

```java
public interface EventCapacityMapper {
    int tryAllocate(
        @org.apache.ibatis.annotations.Param("eventId") long eventId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

XML:

```xml
<mapper namespace="com.example.booking.EventCapacityMapper">
    <update id="tryAllocate">
        UPDATE event_capacity
        SET allocated = allocated + #{quantity}
        WHERE event_id = #{eventId}
          AND #{quantity} &gt; 0
          AND allocated &lt;= capacity - #{quantity}
    </update>
</mapper>
```

Instead of reading `SUM` and deciding in Java, the allocation check sits inside the `UPDATE` on the shared row. Competing transactions for the same event must interact with that same row per DB mechanics; if contention causes a transaction abort under the isolation level, the application must handle that error appropriately.

Affected row count under a standard executing executor:

- `1`: quota claimed in the current transaction.
- `0`: condition was not met or the event row does not exist.

This does not mean "committed successfully" yet. Inserting the reservation and completing the transaction still follow.

Do not apply this row-count logic verbatim to a `BATCH` executor, where the mapper may return sentinel values before JDBC execution.

## 5. Insert the reservation in the same transaction

Reservation mapper:

```java
public interface ReservationMapper {
    int insert(
        @org.apache.ibatis.annotations.Param("id") long id,
        @org.apache.ibatis.annotations.Param("eventId") long eventId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

```xml
<mapper namespace="com.example.booking.ReservationMapper">
    <insert id="insert">
        INSERT INTO reservation (id, event_id, quantity, state)
        VALUES (#{id}, #{eventId}, #{quantity}, 'ACTIVE')
    </insert>
</mapper>
```

Service:

```java
@org.springframework.stereotype.Service
public class BookingService {
    private final EventCapacityMapper capacities;
    private final ReservationMapper reservations;

    public BookingService(EventCapacityMapper capacities,
                          ReservationMapper reservations) {
        this.capacities = capacities;
        this.reservations = reservations;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "bookingTransactionManager"
    )
    public void book(long reservationId, long eventId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        int allocated = capacities.tryAllocate(eventId, quantity);
        if (allocated != 1) {
            throw new IllegalStateException(
                "Unable to allocate enough seats for the request"
            );
        }

        int inserted = reservations.insert(reservationId, eventId, quantity);
        if (inserted != 1) {
            throw new IllegalStateException("Failed to record reservation");
        }
    }
}
```

Both mappers must bind to a factory/template using the transaction manager's exact datasource. The reservation ID in this example is supplied by the caller; projects can choose an appropriate identifier mechanism.

If the reservation insert fails, the propagating runtime exception causes Spring to roll back the `allocated` increment as well per default rules. Thus, no quota is held without a matching reservation.

Do not catch a duplicate reservation error and return normally while letting the transaction commit the `allocated` increment. If idempotency is desired, design request recognition and rollback/re-read scopes explicitly.

## 6. Why does a shared counter differ from SUM before INSERT?

With `SUM` before insert, two transactions can read the same result and insert two different rows. No shared row forces their decisions to interact.

With the `event_capacity` row, both must conditionally update the same `allocated` value. For capacity one:

```text
A: tryAllocate(1) -> succeeds inside transaction A
B: tryAllocate(1) -> contends on the same row
A: inserts reservation and commits
B: cannot increment allocated beyond capacity
```

Whether the DB waits or reports a conflict depends on isolation and DBMS, yet the constraint and update condition prevent `allocated` from exceeding capacity.

However, the sum of reservations matches `allocated` only if every write path touching reservations obeys the protocol. A script inserting reservations directly without incrementing the counter can still break the second condition.

A coordinating row is a shared safeguard, not an automatic multi-table synchronization feature.

## 7. Cancelling a reservation must update both sides exactly once

When cancelling an ACTIVE reservation, transition its state and return the exact held quota. Do not take the refund quantity from the request if stored data is the source of truth.

A consistent sequence can be:

```text
Start transaction
  1. Lock event_capacity row for eventId
  2. Read/lock reservation belonging to that eventId
  3. If already CANCELLED: do not refund quota again
  4. If ACTIVE: change state to CANCELLED
  5. Decrement allocated by stored quantity
Commit
```

All create/cancel paths should follow a consistent resource ordering, such as event row first then reservation row. If cancellation locks the reservation first while creation holds the event lock and waits on reservations, the system can form a wait cycle.

The decrement statement needs protective predicates and row-count verification:

```sql
UPDATE event_capacity
SET allocated = allocated - #{storedQuantity}
WHERE event_id = #{eventId}
  AND allocated >= #{storedQuantity};
```

If the update does not behave as expected, roll back and diagnose the inconsistency. Do not force `allocated` to 0 to hide the error, as that can erase quota tracking for remaining active reservations.

## 8. Changing capacity and quantities must follow the same protocol

Reducing capacity must check that it does not drop below what is already allocated:

```sql
UPDATE event_capacity
SET capacity = #{newCapacity}
WHERE event_id = #{eventId}
  AND #{newCapacity} >= allocated;
```

The schema's `CHECK` constraint still guards against invalid updates.

Modifying a reservation's quantity requires computing the delta from current data and updating both the reservation and the quota in the same transaction. Increasing by three seats must claim three additional quota units; decreasing must return the exact difference.

Transferring a reservation from event A to B touches two capacity rows. Lock and update them in a globally consistent order, such as by event ID, and ensure failure on B rolls back changes on A.

Do not optimize only the creation path while neglecting cancellations, edits, transfers, imports, or administrative jobs. An invariant is only as strong as the least-controlled write path.

## 9. When to lock the coordinating row instead of maintaining a counter?

Another strategy is locking an always-existing parent row, then reading detail rows and checking the sum. This can fit when decisions are complex and hard to express via a single counter update.

Conceptual flow:

```text
Lock event row
    -> read relevant reservations
    -> verify invariant
    -> write changes
    -> commit
```

However, there are crucial requirements:

- Every transaction affecting the invariant must acquire the same lock per protocol.
- The coordinating row must exist; locking a non-existent row lacks portable semantics across DBs.
- The aggregate query after acquiring the lock must observe data consistent with the protocol.
- Local and second-level caches must not replace a locking read that must hit the DB.

In particular, acquiring a lock does not automatically refresh every snapshot already active in the transaction. A plain `SUM` query may observe data according to the transaction's isolation level. Choose the right read mode and isolation level rather than assuming waiting for a lock makes every subsequent SELECT see the latest commit.

Maintaining an atomically updated counter can reduce recomputing sums on write paths, at the cost of ensuring every business flow updates that counter properly.

## 10. Place versions on the shared resource if using optimistic locking

Separate versions on individual reservations do not detect two transactions creating two different reservations. To coordinate optimistically, use a version on the shared quota row:

```sql
UPDATE event_capacity
SET allocated = allocated + #{quantity},
    version = version + 1
WHERE event_id = #{eventId}
  AND version = #{expectedVersion}
  AND allocated <= capacity - #{quantity};
```

A version detects that a decision was computed from a stale state of that shared resource. If an update fails due to a recoverable conflict, end the transaction, re-read, and re-evaluate the entire unit of work in a new attempt.

Do not merely swap the input version and repeat the UPDATE while keeping decisions derived from stale data.

In the simple counter example, the quota condition directly in the UPDATE may already meet the goal without reading a version beforehand. Pick a version when it guards a decision that genuinely depends on it, not just to have a concurrency column.

## 11. SERIALIZABLE is a conditional option

An appropriately serializable isolation level can prevent execution schedules permitted by weaker isolation levels, including conflicts beyond two UPDATEs on the same row. However, the application must be prepared to receive serialization failures and retry entire transactions.

Verify:

- What semantics does the DB provide for that isolation level?
- Which statements participate in the transaction?
- Do any write paths run outside the transaction or on other resources?
- Are the conflict rate and retry cost acceptable?
- Can external side effects outside JDBC be safely replayed?

Do not treat changing an isolation enum as a substitute for defining invariants and testing concurrency. Nor does it turn a local transaction into one spanning multiple independent databases.

## 12. Caches are not quota arbitrators

A cached reservation total can be useful for display, but must not serve as the final decision-maker for a strict limit if it can lag.

Write paths must rely on the authoritative data source's coordination mechanism, such as conditional UPDATEs on the quota row. Locking queries must genuinely reach the DB; with MyBatis, configure local and second-level caches accordingly.

Two processes with separate default second-level caches do not synchronize quotas merely by sharing the same mapper XML. A Java lock inside one JVM also does not protect other instances.

If a cache displays used quota, establish an invalidation/staleness policy for the UI. Never take a UI display of remaining seats as proof that a new transaction is guaranteed to claim quota.

## 13. Invariants spanning multiple databases

A local JDBC transaction manager does not automatically ensure atomic commit/rollback across two independent datasources. If quota resides in database A and reservations in database B, the single-datasource transaction example above does not apply as-is.

Architectural options can include:

- Consolidating the invariant decision and minimal required data into one shared authoritative source.
- Partitioning quota into controlled budget slices per scope.
- Using an appropriate distributed transaction mechanism if supported and required by the system.
- Choosing an eventual-consistency workflow with compensation if the business tolerates intermediate states.

Later compensation does not mean a strict invariant holds at every instant. State clearly which conditions may be temporarily relaxed and which must never be violated.

## 14. Concurrency testing against final invariants

A good test checks more than individual mappers returning expected row counts. It runs competing independent transactions and inspects the final state.

Example:

```text
Capacity = 1, allocated = 0
Two transactions both request 1 seat
Wait for both to finish
Verify:
  allocated is within [0, capacity]
  sum of ACTIVE reservation quantities equals allocated
  no orphan reservations or partial updates
```

Cases to verify:

| Scenario | Invariant to verify |
|---|---|
| Two competing bookings | Does not exceed capacity |
| Failure after quota increment, before insert | Counter rolls back with the transaction |
| Duplicate reservation insert | Does not leak quota if transaction fails |
| Two cancellations of the same reservation | Does not refund quota twice |
| Concurrent cancel and book | Counter and reservation sum remain consistent |
| Reducing capacity with existing bookings | Cannot drop below allocated |
| Transfer between two events | No quota leak on one side if the other side fails |
| Retry after conflict | No duplicate reservations or side effects outside contract |

Use latches/barriers for test coordination with finite timeouts, giving each thread its own transaction/session. Run against the target DB to verify real isolation, constraint, and lock semantics.

## 15. Reconciliation catches drift; it does not replace write-path protection

You can run a reconciliation job:

```sql
SELECT event_id, SUM(quantity) AS actual_allocated
FROM reservation
WHERE state = 'ACTIVE'
GROUP BY event_id;
```

Results are compared against `event_capacity.allocated` at an appropriate point or transaction. This helps uncover bugs from legacy write paths, scripts, or deployment incidents.

However, nightly reconciliation does not satisfy a strict invariant during live traffic. It supplements observability and recovery rather than replacing an atomic update protocol.

When introducing a counter into a system with existing data, audit existing rows, initialize accurate counts, and control the cutover of write paths to the new protocol. A wrongly initialized counter causes subsequent decisions to fail even when every new UPDATE is correct.

Protecting multi-row/multi-table invariants requires an explicit coordination point and a protocol followed by every write path. Constraints guard what the DB can express, transactions bind related changes into one unit, and locks or conditional updates coordinate competing decisions over the same invariant.
