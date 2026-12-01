# Bounded Reservations and Contention on Shared Resources

When multiple users concurrently reserve a resource with limited capacity, the database must ensure that the total reserved or confirmed amount never exceeds capacity. The resource might be theater seats, meeting rooms, hotel rooms, event tickets, consultation slots, shared equipment, or warehouse stock.

The challenge arises when multiple transactions read the same available state and simultaneously decide to book. If each transaction checks availability with a regular SELECT and then performs an INSERT in a separate step, multiple requests can see the last remaining spot and all succeed. The result is overselling or overbooking.

The design must enforce a **capacity invariant** at the database layer: the total validly held and confirmed resource amount always remains within the limit. Common mechanisms include a conditional update in a single atomic statement, locking a representative row for the resource, using appropriate constraints, or choosing a sufficiently strong isolation level. For workflows that must wait for payment or user input, persist a time-bounded reservation and end the transaction before waiting.

## 1. The Capacity Problem and Invariant

Suppose an event has a capacity of 100 tickets. The system has confirmed 98 tickets, leaving 2 available. Two requests arrive nearly simultaneously, each wanting to buy 2 tickets.

If both requests read Available = 2 before either transaction writes a change, each can independently conclude there is enough capacity:

~~~text
Initial state: Available = 2

Request A                         Request B
---------                         ---------
Read Available = 2
                                  Read Available = 2
Check: enough for 2 tickets
                                  Check: enough for 2 tickets
Write booking for 2 tickets
                                  Write booking for 2 tickets
COMMIT
                                  COMMIT

Incorrect result if both are accepted:
4 additional tickets booked when only 2 remained.
~~~

This is a check-then-act race condition: the check operation and the data mutation operation are not coordinated as a single atomic unit.

Capacity can be modeled using the following quantities:

- Capacity: total capacity of the resource.
- Confirmed: quantity already confirmed.
- Held: quantity temporarily held and not yet expired.
- Available: quantity remaining for allocation.

A common invariant is that the sum of Confirmed and Held does not exceed Capacity. If the database stores Available directly, the corresponding invariant is that Available must remain between 0 and Capacity.

It is critical to clearly define which reservations occupy capacity. For example, non-expired HELD and CONFIRMED statuses both consume capacity; EXPIRED, CANCELLED, and REJECTED do not. If status rules are ambiguous, different transactions may calculate capacity differently.

### 1.1. Aggregate Capacity vs. Per-Unit Capacity

There are two common resource types:

**Quantity-based resources:** an event with 100 interchangeable tickets, a warehouse with 50 items of a product, a service with 8 staff members able to take appointments. The system needs to control the total allocated count.

**Unit-specific resources:** a theater with seats A1 and A2; rooms with time slots; equipment with serial numbers. Each unit can be assigned to at most one active reservation at a time.

The first type fits an atomically updated capacity counter row. The second type typically needs a unique lock or constraint per unit, combined with time-interval rules if units are booked by time range.

## 2. Conditional Update in a Single Statement

For quantity-based resources, the direct approach is usually to let the database check capacity directly inside the UPDATE statement. Do not read Available first and then send an absolute value calculated in the application.

Suppose the ResourceCapacity table has columns ResourceId, Capacity, and Reserved. You can add a constraint:

~~~sql
ALTER TABLE dbo.ResourceCapacity
ADD CONSTRAINT CK_ResourceCapacity_Valid
CHECK
(
    Capacity >= 0
    AND Reserved >= 0
    AND Reserved <= Capacity
);
~~~

When reserving an additional quantity, execute:

~~~sql
UPDATE dbo.ResourceCapacity
SET Reserved = Reserved + @quantity
WHERE ResourceId = @resourceId
  AND @quantity > 0
  AND Reserved <= Capacity - @quantity;
~~~

After the statement, check the affected row count:

- One row updated: the database accepted the reservation.
- Zero rows updated: the resource does not exist, the requested quantity is invalid, or remaining capacity is insufficient.

The check and increment execute in the same statement. When two transactions update the same capacity row concurrently, the database coordinates write access on that row. The second transaction must evaluate the condition against the current state after the competing transaction releases its lock or completes. It cannot independently pass the check using a stale Available value.

The condition `Reserved <= Capacity - @quantity` also avoids addition that could overflow integer limits before comparison. Ensure `@quantity` is positive and the data type is large enough for the capacity scale.

### 2.1. Writing the Reservation in the Same Transaction

Incrementing Reserved without creating a corresponding reservation makes it hard to know who holds the spot, when it expires, and how much to release. Therefore, modifying capacity and inserting the reservation must occur in the same transaction:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.ResourceCapacity
SET Reserved = Reserved + @quantity
WHERE ResourceId = @resourceId
  AND @quantity > 0
  AND Reserved <= Capacity - @quantity;

IF @@ROWCOUNT = 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Not enough capacity or invalid request.', 1;
END;

INSERT INTO dbo.Reservation
    (ReservationId, ResourceId, Quantity, Status, ExpiresAt)
VALUES
    (@reservationId, @resourceId, @quantity, 'HELD',
     DATEADD(minute, 10, SYSUTCDATETIME()));

COMMIT TRANSACTION;
~~~

If inserting the reservation fails, the transaction rolls back the Reserved increment as well. If the UPDATE finds no matching capacity row, no reservation is created. Thus, the two pieces of data cannot drift out of sync due to half an operation succeeding.

The example uses SQL Server syntax. In PostgreSQL, you can use `UPDATE ... RETURNING` to confirm the capacity row was updated. In MySQL InnoDB, run `UPDATE` inside a transaction and check `ROW_COUNT()` on the same connection. Exact syntax varies, but the principle is conditional update and reservation insert within the same transaction.

### 2.2. PostgreSQL with RETURNING

An illustrative PostgreSQL version:

~~~sql
BEGIN;

UPDATE resource_capacity
SET reserved = reserved + $2
WHERE resource_id = $1
  AND $2 > 0
  AND reserved <= capacity - $2
RETURNING resource_id;

-- Only when UPDATE returns one row:
-- INSERT reservation with status HELD.

COMMIT;
~~~

The application or stored procedure must check the RETURNING result. If no row is returned, do not INSERT the reservation. If the INSERT fails, roll back the transaction so the `reserved` increment is also undone.

### 2.3. Why Is Atomic UPDATE Usually Better Than SELECT Then UPDATE?

Error-prone pattern:

~~~sql
SELECT Capacity - Reserved AS Available
FROM ResourceCapacity
WHERE ResourceId = @resourceId;

-- Application checks Available >= @quantity.

UPDATE ResourceCapacity
SET Reserved = @newReserved
WHERE ResourceId = @resourceId;
~~~

Between SELECT and UPDATE, another transaction can change Reserved. The `@newReserved` value is computed from a stale state.

The conditional UPDATE pattern combines checking and updating:

~~~sql
UPDATE ResourceCapacity
SET Reserved = Reserved + @quantity
WHERE ResourceId = @resourceId
  AND Reserved + @quantity <= Capacity;
~~~

The database evaluates the condition at the same time it acquires the right to update the row. For business logic depending only on a single capacity row, this is usually simpler and more efficient than manually coordinating multiple read/write steps.

## 3. Locking a Representative Row or Guard Row

Another approach is to lock a row representing the resource before reading remaining availability. This row is called a guard row or resource row. All transactions booking the same resource must follow the same protocol.

PostgreSQL example:

~~~sql
BEGIN;

SELECT capacity, reserved
FROM resource_capacity
WHERE resource_id = 42
FOR UPDATE;

-- Check capacity - reserved >= requested.
-- If sufficient, increment reserved and INSERT reservation.

COMMIT;
~~~

`SELECT ... FOR UPDATE` locks the capacity row so other transactions attempting to lock or update the same row must wait. After acquiring the lock, the transaction reads the coordinated state, checks capacity, and writes the reservation.

SQL Server can use `UPDLOCK` on the ResourceCapacity row; InnoDB can use `SELECT ... FOR UPDATE`. Isolation levels and syntax vary, yet the guard row establishes a clear coordination point for operations on the same resource.

### 3.1. Every Writer Must Use the Guard Row

A guard row protects the invariant only if every related write path locks the same row before reading and modifying data.

If the booking API locks ResourceCapacity, but a batch job inserts a reservation directly without updating or locking the capacity row, the invariant can still be broken.

Apply the protocol to:

- The booking API.
- The worker handling expired reservations.
- Confirmation or cancellation flows.
- Admin tools modifying capacity.
- Batch imports or synchronization from external systems.
- Data-repair or ticket-refund jobs.

A guard row is not an automatic barrier across all related tables. It is a protocol that all writers must follow; constraints and database permissions can help block write paths that bypass the protocol.

### 3.2. Lock Scope and Concurrency Level

If each event has its own capacity row, booking requests for the same event must coordinate on that same row. Requests for different events can update different rows and proceed in parallel.

~~~text
ResourceCapacity
  Event 10: one guard row
  Event 11: one guard row
  Room 20: one guard row
  Room 21: one guard row

Requests for Event 10 -> coordinate with each other
Requests for Event 10 and Event 11 -> can run in parallel
~~~

This is why you should lock at the smallest practical business resource granularity: ResourceId, EventId, RoomId, or an equivalent key. Locking a single global aggregate row for the entire system funnels all requests into a single point of contention.

## 4. Using Constraints to Protect Capacity

Constraints provide a database-level guardrail ensuring all write paths obey rules that can be expressed directly in the schema.

### 4.1. CHECK Constraint on a Capacity Row

For a table storing Capacity and Reserved in the same row, CHECK can enforce:

~~~sql
CHECK
(
    Capacity >= 0
    AND Reserved >= 0
    AND Reserved <= Capacity
)
~~~

This constraint prevents any statement from writing an over-capacity state into the capacity row.

However, CHECK on ResourceCapacity does not automatically verify the sum of Quantity across all Reservations if the application stores capacity and reservations in two separate tables. A standard CHECK does not compute SUM over another table. You must maintain a counter in the same transaction, use a properly designed trigger, or use a different data model.

### 4.2. UNIQUE Constraint per Seat or Unit

If each seat may have at most one active reservation, you can model each seat as a row and protect it with a unique key.

Simple example where each seat has at most one allocation record per event:

~~~sql
CREATE TABLE SeatAllocation
(
    EventId bigint NOT NULL,
    SeatNo varchar(20) NOT NULL,
    ReservationId bigint NOT NULL,
    PRIMARY KEY (EventId, SeatNo)
);
~~~

Two transactions inserting seat A10 for the same event concurrently cannot both commit because the primary key forbids duplicates.

If you need to keep history of cancelled reservations, you cannot put a unique key across the entire history in this way while allowing rebooking. In that case, separate the current-seat allocation table from history, or use a filtered/partial unique index on active statuses in DBMSs that support it.

### 4.3. Non-Overlapping Time Intervals

For rooms or resources booked by time intervals, the invariant takes the form: two active reservations for the same resource must not overlap.

A `UNIQUE(ResourceId, StartTime)` constraint is insufficient because two intervals with different `StartTime` values can still overlap. PostgreSQL supports exclusion constraints with range types to express this rule:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking
(
    booking_id bigint PRIMARY KEY,
    room_id integer NOT NULL,
    during tstzrange NOT NULL,
    status text NOT NULL,
    EXCLUDE USING gist
    (
        room_id WITH =,
        during WITH &&
    )
    WHERE (status IN ('HELD', 'CONFIRMED'))
);
~~~

The `&&` operator checks whether two ranges intersect. This constraint illustrates how to protect active bookings in PostgreSQL. In a production schema, define exact interval boundaries—such as start-inclusive and end-exclusive—and how status transitions when a reservation expires.

Other DBMSs may require `SERIALIZABLE`, key-range locks, gap/next-key locks, or a guard row keyed by `ResourceId`. An appropriate constraint is a strong choice because it protects data at the point of write, provided it matches the business model accurately.

## 5. Optimistic Concurrency and Version Checks

For resources with low contention, you can use a version column to detect when a request is updating stale state.

Suppose `ResourceCapacity` has a `Version` column. The application reads:

~~~text
ResourceId = 42
Capacity   = 20
Reserved   = 17
Version    = 8
~~~

When reserving 2 spots, the UPDATE succeeds only if `Version` is still 8 and capacity remains sufficient:

~~~sql
UPDATE ResourceCapacity
SET Reserved = Reserved + @quantity,
    Version = Version + 1
WHERE ResourceId = @resourceId
  AND Version = @versionRead
  AND @quantity > 0
  AND Reserved <= Capacity - @quantity;
~~~

If zero rows are updated, the request must reload state and re-evaluate. Either capacity ran out or another request just incremented the version.

Version checks prevent overwriting stale state. However, when many requests contend for a single capacity row, some requests will fail and must retry. For hot spots with high concurrency, an atomic conditional UPDATE or row locking is often easier to leverage because the database coordinates updates natively.

Optimistic concurrency does not automatically protect invariants spanning multiple rows if requests modify different rows. When a rule involves total reservations, use a counter/guard row, `SERIALIZABLE`, an appropriate constraint, or another mechanism protecting the entire scope.

## 6. Time-Bounded Reservations: Holding Capacity Without Holding a Transaction

In many flows, the user needs time to enter details or complete payment. Do not open a transaction and hold locks throughout that waiting period.

Instead, create a time-bounded reservation with explicit states:

~~~text
AVAILABLE
    |
    | hold succeeded
    v
HELD
    | \
    |  \ payment failed or expired
    |   \
    |    v
    |  EXPIRED / RELEASED
    |
    | payment succeeded
    v
CONFIRMED
    |
    | cancelled per policy
    v
CANCELLED
~~~

A short transaction executes:

1. Check and reserve capacity.
2. Create the reservation in `HELD` status.
3. Record the expiration timestamp.
4. COMMIT.

After COMMIT, the user can pay while the database no longer holds booking locks. If payment succeeds, another transaction transitions `HELD` to `CONFIRMED`. If the user does not complete payment before expiration, a worker releases the reservation.

Example of a 10-minute hold:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.ResourceCapacity
SET Reserved = Reserved + @quantity
WHERE ResourceId = @resourceId
  AND @quantity > 0
  AND Reserved <= Capacity - @quantity;

IF @@ROWCOUNT = 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Resource is full.', 1;
END;

INSERT INTO dbo.Reservation
    (ReservationId, ResourceId, Quantity, Status, ExpiresAt)
VALUES
    (@reservationId, @resourceId, @quantity, 'HELD',
     DATEADD(minute, 10, SYSUTCDATETIME()));

COMMIT TRANSACTION;
~~~

No database lock needs to be held for 10 minutes. The `HELD` status and `ExpiresAt` provide durable state for subsequent transactions to inspect.

### 6.1. Confirming a Reservation via Conditional State Transition

When payment succeeds, confirm the reservation only if it is still `HELD` and not yet expired:

~~~sql
UPDATE dbo.Reservation
SET Status = 'CONFIRMED',
    ConfirmedAt = SYSUTCDATETIME()
WHERE ReservationId = @reservationId
  AND Status = 'HELD'
  AND ExpiresAt > SYSUTCDATETIME();
~~~

The application checks the affected row count:

- One row: reservation transitioned to `CONFIRMED`.
- Zero rows: reservation already expired, was already processed, or does not exist.

The status transition must be in a transaction alongside related updates. If a capacity counter must be updated, ensure counting rules cannot increment or decrement twice.

### 6.2. Releasing Expired Reservations Exactly Once

A worker may find expired `HELD` reservations. However, multiple workers can observe the same reservation concurrently. Therefore, releasing must use a conditional state transition and only adjust capacity if the transaction actually transitioned the status.

Illustrative SQL Server pattern:

~~~sql
BEGIN TRANSACTION;

DECLARE @released TABLE
(
    ResourceId bigint,
    Quantity int
);

UPDATE dbo.Reservation
SET Status = 'EXPIRED'
OUTPUT DELETED.ResourceId, DELETED.Quantity
INTO @released
WHERE ReservationId = @reservationId
  AND Status = 'HELD'
  AND ExpiresAt <= SYSUTCDATETIME();

UPDATE rc
SET rc.Reserved = rc.Reserved - r.Quantity
FROM dbo.ResourceCapacity AS rc
JOIN @released AS r
  ON r.ResourceId = rc.ResourceId;

COMMIT TRANSACTION;
~~~

If the reservation was already `CONFIRMED` or another worker already transitioned it to `EXPIRED`, the first UPDATE returns no rows. Then `@released` is empty and capacity is not decremented a second time.

In production implementations, handle batches releasing multiple reservations, lock rows in a stable order, and ensure `Reserved` never becomes negative. A `CHECK` constraint can be added to catch anomalies.

### 6.3. Race Between Confirmation and Expiration

The expiration worker and payment callback may arrive nearly simultaneously:

- The worker tries to transition `HELD` to `EXPIRED`.
- The callback tries to transition `HELD` to `CONFIRMED`.

Both must use conditional UPDATEs on the same reservation row. Only one transaction can successfully transition out of `HELD`; after waiting, the other transaction sees the changed status and updates zero rows.

Timing rules must be clearly defined: is the reservation still valid if the callback arrives at the exact moment of `ExpiresAt`? The example above confirms when `ExpiresAt` is strictly greater than current database time and expires when `ExpiresAt` is less than or equal to current time. Using the database clock prevents application instances from making inconsistent decisions due to clock skew.

If the provider already collected payment but the reservation expired before the callback was recorded, a compensating business workflow is required, such as issuing a refund or creating a new reservation if capacity remains. Never flip `EXPIRED` back to `CONFIRMED` without checking current capacity.

## 7. Idempotency When Booking Requests Are Retried

Users may click the button multiple times, browsers may retry after a timeout, or gateways may resend the same request. If each attempt generates a new `ReservationId`, a single booking intent can consume capacity multiple times.

Use a stable idempotency key per booking intent and enforce a unique constraint:

~~~sql
CREATE TABLE dbo.Reservation
(
    ReservationId bigint NOT NULL PRIMARY KEY,
    IdempotencyKey varchar(100) NOT NULL UNIQUE,
    ResourceId bigint NOT NULL,
    Quantity int NOT NULL,
    Status varchar(20) NOT NULL,
    ExpiresAt datetime2 NOT NULL
);
~~~

When receiving a request:

1. Look up the reservation by `IdempotencyKey`.
2. If it already exists, return the current status or result of that reservation.
3. If it does not exist, update capacity and INSERT the reservation within the same transaction.
4. If two concurrent requests share the same key, the unique constraint allows only one record. The losing transaction must roll back its capacity increment and read back the created result.

The key must represent the same business intent across all retries. If the user genuinely wants to make a new separate booking, that request needs a new key.

An idempotency key does not replace capacity checking. It prevents the same intent from executing multiple times; atomic capacity updates are still needed to prevent distinct intents from exceeding capacity together.

## 8. When to Use SERIALIZABLE or Range Locks?

Some invariants cannot be protected solely by a single counter row. For example, a room cannot have two overlapping bookings in time, or a resource pool must always keep at least one member available.

Options depend on the DBMS:

| DBMS | Available Mechanisms |
|---|---|
| SQL Server | SERIALIZABLE with key-range locks; UPDLOCK/HOLDLOCK for check-then-insert; guard row |
| PostgreSQL | SERIALIZABLE with SSI and SQLSTATE 40001 retry; exclusion constraints for certain range rules; guard row |
| MySQL InnoDB | Locking read FOR UPDATE with gap/next-key locks in appropriate scope; guard row; constraints |
| Oracle | SERIALIZABLE or SELECT FOR UPDATE; appropriate constraints and data design |

`SERIALIZABLE` protects multi-row or predicate-based conditions, though it can cause blocking or serialization failures. The application must roll back and retry the entire transaction when requested by the DBMS.

Do not assume `REPEATABLE READ` prevents phantoms identically across all DBMSs. Always verify the exact semantics of the product, isolation level, indexes, and statements.

If you only need to reserve a quantity in a single capacity row, an atomic conditional UPDATE is usually simpler and cheaper than running the entire transaction under `SERIALIZABLE`. Use stronger mechanisms when the invariant genuinely spans multiple rows or ranges of data.

## 9. Contention on Hot Resources

A popular event, a unique room, or a nearly sold-out product can receive thousands of concurrent requests. All requests must coordinate on the same capacity row or guard row. This is a hot resource.

Under high contention:

- Many transactions queue behind the same lock.
- Latency increases even though the UPDATE statement itself is tiny.
- The connection pool can fill up as connections wait on locks.
- Synchronized retries can amplify load.
- Expiration workers and booking requests can contend on the same row.
- A single centralized counter can cap throughput for the entire resource.

### 9.1. Reducing Contention Scope

**Split counters per resource.** Each `EventId` or `ResourceId` has its own capacity row. Independent resources can execute in parallel.

**Keep transactions short.** Perform only necessary checks and updates inside the transaction. Never call a payment gateway or wait for user input while holding locks.

**Index properly.** Indexes on `ResourceId`, `ReservationId`, `Status`, and `ExpiresAt` help reservation lookups run faster. Indexes do not remove conflicts on the same capacity row, yet they shorten how long a transaction holds locks on auxiliary steps.

**Queue hot spots.** For resources with extreme traffic, requests can be placed into a queue and processed by a single consumer or a partition group keyed by `ResourceId`. A queue controls rate and ordering, though the database must still perform the final capacity check because messages can be duplicated, delayed, or reprocessed.

**Apply admission control.** Limit concurrent requests per resource key, return a waiting status, or reject early when overloaded. This reduces the number of sessions contending for the same lock simultaneously.

**Avoid infinite immediate retries.** Use retry caps, backoff, and jitter for deadlocks or serialization failures. If a resource is persistently hot, redesign or throttle traffic.

### 9.2. Can Counters Be Sharded?

Capacity can be split into buckets or shards to reduce contention, provided total allocations never exceed total capacity.

For example, split 100 tickets into 10 buckets, each with capacity 10. A request picks a bucket and updates that bucket's counter. Because each bucket has its own cap, the maximum combined capacity remains 100.

The trade-off is that one bucket may run out while another still has spots. You can try another bucket, though allocation and retry logic become more complex. If capacity does not divide evenly or distribution must be balanced, define a clear bucket selection strategy and aggregation rules.

Never simply replicate counters into multiple rows and let every request increment an arbitrary row without controlling the global sum. Doing so trades a contention point for an oversell vulnerability.

## 10. Never Hold Locks While Waiting for Payment or External Services

A booking flow may require payment before confirmation. Never keep a transaction open from the time capacity is locked until the payment provider responds.

A better design:

~~~text
Transaction A — create reservation
  BEGIN
    Conditional capacity update
    INSERT Reservation(status=HELD, expires_at=...)
    INSERT Outbox(PaymentRequested) if using a worker
  COMMIT

Outside transaction
  Call payment provider with idempotency key
  Wait for response or handle callback

Transaction B — finalize
  BEGIN
    Verify Reservation is still HELD and not expired
    Record PaymentAttempt result
    Transition Reservation to CONFIRMED
  COMMIT

If failed or expired
  Transaction C releases reservation exactly once
~~~

If using an Outbox, a worker reads the event and calls the provider after Transaction A commits. Consumers or callbacks must be idempotent because events may be redelivered.

A timeout from a payment provider does not prove payment failed. The provider may have charged the customer while the response was lost. Query the transaction by idempotency key before retrying or releasing the reservation. If payment succeeded but the reservation is no longer valid, the workflow must run a compensating action such as a refund.

## 11. Common Failures and Remedies

| Situation | Possible Cause | Remedy |
|---|---|---|
| Two requests claim the last spot | Non-atomic check-then-act | Atomic conditional UPDATE, guard row lock, or constraint |
| Negative capacity or Reserved > Capacity | A write path bypassed protocol or updated incorrectly | CHECK constraint, same-transaction updates, and audit all writers |
| Expired reservation did not return capacity | Worker failed or status and counter updates were not in same transaction | Release status and capacity in same transaction; idempotent retries |
| Capacity credited back twice | Multiple workers released the same reservation | Conditional status transition; restore only when a row actually transitions |
| Payment succeeded after reservation expired | Late callback or ambiguous timeout | Query provider, check capacity, and either confirm or compensate |
| Retried request creates multiple reservations | No stable idempotency key | Unique idempotency key and return stored result |
| Many requests waiting on one row | Hot resource and high contention | Queue/admission control, short transactions, partition by resource key |
| Deadlock between confirm and expire | Two flows lock multiple rows in different orders | Standardize lock ordering, keep transactions short, retry full transaction |

## 12. Monitoring Capacity and Contention

To verify that the system protects invariants properly and handles load well, monitor both business data and database health.

Business metrics:

- Capacity, Confirmed, Held, and Available by ResourceId.
- Count of active HELD reservations and age of oldest reservation.
- Count of expired reservations not yet released.
- Rates of succeeded, out-of-capacity, and rejected requests.
- Number of duplicate requests handled via idempotency keys.
- Number of successful payments where the reservation could not be confirmed.
- Drift between counters and sum of active reservations.

Concurrency metrics:

- Lock wait duration and count of blocked sessions.
- Deadlocks and serialization failures.
- Open transaction duration.
- Retry counts and retry success rate.
- Throughput per ResourceId.
- Connection pool active, waiting, and max used counts.
- Queue processing latency and backlog depth.

An aggregate query can reconcile counters against reservations:

~~~sql
SELECT
    rc.ResourceId,
    rc.Capacity,
    rc.Reserved,
    COALESCE(SUM(
        CASE
            WHEN r.Status IN ('HELD', 'CONFIRMED')
             AND (r.Status = 'CONFIRMED' OR r.ExpiresAt > SYSUTCDATETIME())
            THEN r.Quantity
            ELSE 0
        END
    ), 0) AS CalculatedReserved
FROM dbo.ResourceCapacity AS rc
LEFT JOIN dbo.Reservation AS r
    ON r.ResourceId = rc.ResourceId
GROUP BY
    rc.ResourceId,
    rc.Capacity,
    rc.Reserved;
~~~

This is a SQL Server example for checking drift; adjust it to your application's reservation policy and statuses. If `CONFIRMED` has no `ExpiresAt` or the schema stores timestamps differently, adapt the expression accordingly. Reconciliation queries should run as monitoring or audit tools, not as a replacement for atomic updates during booking.

## 13. Step-by-Step Design Process for a Booking Operation

When building a bounded reservation feature, establish the following in order:

1. **Define the invariant.** Specify which statuses occupy capacity, what unit of measure applies, and which resource the limit belongs to.
2. **Choose the data model.** Use a capacity counter for interchangeable quantities; use per-unit slots/seats with a unique constraint for specific units; use range constraints or interval locking for time-based bookings.
3. **Choose the concurrency mechanism.** Prefer atomic conditional UPDATE when the invariant lives on one row; use guard rows, SERIALIZABLE, or constraints when protecting multiple rows or predicates.
4. **Create the reservation in the same transaction.** Never update the counter and create the reservation in separate transactions.
5. **Enforce an idempotency key.** One booking intent creates at most one reservation, even when requests are retried.
6. **COMMIT before waiting.** Use a HELD status and expiration timestamp instead of holding a transaction open during payment.
7. **Use conditional state transitions.** Confirm, expire, cancel, and release must succeed only when the current status permits it.
8. **Guarantee single-time release.** Update the reservation and capacity in the same transaction.
9. **Handle errors and retries.** Distinguish out-of-capacity, duplicate requests, deadlocks, serialization failures, timeouts, and ambiguous payment outcomes.
10. **Reconcile and observe.** Track capacity counters, active reservations, lock waits, and retries to spot drift.

## 14. Key Principles to Remember

- Bounded reservations must preserve the invariant that total held and confirmed allocations never exceed capacity.
- Checking availability with SELECT followed by a separate INSERT can cause race conditions and overbooking.
- Atomic conditional UPDATE combines checking and incrementing in one statement; inspect the affected row count to know whether capacity was reserved.
- Capacity updates and reservation creation must live in the same transaction.
- Guard rows help requests for the same resource coordinate; every write path must follow the same protocol.
- CHECK, UNIQUE, and exclusion constraints enforce rules expressible directly in the schema.
- Version checks detect stale reads but do not automatically protect invariants spanning multiple rows.
- Time-bounded HELD reservations allow the application to wait for payment without keeping a database transaction open.
- Confirm and expire must be conditional state transitions; only one execution flow may release capacity.
- An idempotency key prevents a retried request from creating multiple reservations; it does not replace capacity checks.
- Hot resources can cause blocking and hurt throughput; use short transactions, queues, admission control, or sharding by resource key where appropriate.
- When payment outcome is ambiguous, query the provider by idempotency key before retrying or releasing the reservation.
- Monitor counters against actual reservations to detect drift, while always relying on database concurrency mechanisms as the primary defense.

A reliable booking system decides reservation acceptance at the moment the database updates state under concurrency control. Each request must receive a clear outcome: reserved, sold out, already processed, or retry needed. When capacity, reservations, and business statuses update in the same transaction, the system can serve high concurrency while keeping total allocations within bounds.
