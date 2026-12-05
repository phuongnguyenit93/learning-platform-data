# Last-Write-Wins and Its Limits When Interpreting Business Order

Apache Cassandra uses the **timestamp of each mutation/cell** to resolve conflicting data versions across replicas. This mechanism is commonly called **last-write-wins (LWW)**, but the word *last* is easy to misunderstand: Cassandra favors the value with the **larger write timestamp**, not necessarily the statement that **reached the server last**, was **sent by the client last**, or represents the event that **occurred latest in business time**.

This lesson belongs to the **Timestamps and Conflicts** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Cassandra via entity mapping, Repositories, `CassandraTemplate`, and CQL, as well as query-driven table design, partition keys, consistency levels, paging, and performance in a distributed data system. Here we distinguish Cassandra's data-version reconciliation mechanism from **business state ordering** such as "reserved -> confirmed -> cancelled."

**After this lesson, you will be able to:**

1. Explain why LWW compares **microsecond write timestamps**, rather than relying on request arrival order.
2. Distinguish **write timestamp**, business time columns, event time, processing time, and commit/acknowledgement time.
3. Inspect `WRITETIME`, and control `USING TIMESTAMP` and `BoundStatement.setQueryTimestamp` when genuinely needed.
4. Recognize the effects of clock skew, equal timestamps, per-column writes, tombstones, and TTL.
5. Understand why raising the consistency level or using prepared statements **does not turn last-write-wins into business-order enforcement**.
6. Design **state machines**, LWT (`IF`), idempotency, and version checks when invariants must be protected.
7. Write tests and conflict-observation procedures on Cassandra tables without corrupting real data.

## 1. What Does "Last" in Last-Write-Wins Mean?

In a single sequential process, it is natural to think: request A runs first, request B runs second, so B wins. Cassandra is a **distributed data store**: replicas receive mutations over the network, requests can arrive unevenly, be retried, and originate from multiple clients whose clocks are not perfectly synchronized.

For regular data cells, Cassandra stores a **write timestamp** alongside the value to reconcile versions:

```text
Cell status on replica R1:
    value = "CONFIRMED"
    write timestamp = 500

Cell status on replica R2:
    value = "CANCELLED"
    write timestamp = 700

When reconciling the same cell:
    700 > 500 -> "CANCELLED" takes precedence
```

The numbers `500` and `700` here are only for illustrating order; real CQL timestamps use **integer microseconds since Unix epoch**. A late-arriving mutation with a lower timestamp can still be shadowed by an earlier-arriving mutation with a higher timestamp.

### What Cassandra Does Not Do During LWW

- Does not read an `updated_at` column and use it to order writes, unless **the application explicitly uses that value as the CQL write timestamp**.
- Does not know whether a "paid" event is valid after a "cancelled" event.
- Does not give `status = 'CONFIRMED'` higher priority than `status = 'PENDING'`.
- Does not guarantee the whole row is selected as one consistent versioned object if writes modify **different columns**.
- Does not use the order in which replicas received packets as the primary win/loss rule during reconciliation.

**Conclusion:** LWW is a **technical rule for picking a data version**, not an engine that understands your application's state-transition rules.

## 2. Preparing a CQL Table for the Example

Suppose a booking management system needs fast lookups of current state by booking ID:

```sql
CREATE TABLE IF NOT EXISTS booking_state_by_id (
    booking_id uuid PRIMARY KEY,
    status text,
    owner_id uuid,
    business_version bigint,
    last_event_id uuid,
    updated_at timestamp
);
```

**Reading the schema:**

| Column | Role | Notes |
| --- | --- | --- |
| `booking_id` | Sole partition key | Locates the replicas for a booking |
| `status` | Displayed status | A cell subject to write-timestamp reconciliation |
| `owner_id` | Related entity | Can be written at a different time than `status` |
| `business_version` | Business-managed version | **Not automatically used by Cassandra for LWW** |
| `last_event_id` | ID of the last applied business event | Supports idempotency/auditing by design |
| `updated_at` | Point in time written by the app as a **data column** | Not `WRITETIME(status)` metadata |

This example intentionally includes both `business_version` and `updated_at` to show that **business fields do not automatically govern conflict resolution**. If a writer changes only `status` and forgets to update `business_version`, Cassandra does not detect an illegal state transition.

### Querying by the Exact Partition Key

```sql
SELECT booking_id, status, owner_id,
       business_version, last_event_id, updated_at
FROM booking_state_by_id
WHERE booking_id = 761714ad-9fe5-4288-a766-f7c18335a83d;
```

Because the full `booking_id` is supplied, the query has a sound read path. However, an efficient query **does not imply** business-ordered updates: the partition key solves **where data is stored/read**, while LWW decides **which data version wins**.

## 3. Write Timestamps Are Stored at the Cell Level

A simple way to visualize this:

```mermaid
flowchart TD
    A["Mutation on booking_id = X"] --> B["status = CONFIRMED, ts = 200"]
    A --> C["owner_id = U1, ts = 200"]
    D["Another mutation"] --> E["status = CANCELLED, ts = 300"]
    F["Replica reconciliation"] --> G["status: ts 300 wins"]
    F --> H["owner_id: ts 200 remains"]
    B --> F
    C --> F
    E --> F
```

Regular columns are stored with their own timestamp metadata. Therefore, when multiple writers update **different sets of columns**, a row can contain data from multiple mutations:

| Cell | Effective value | Illustrative write timestamp |
| --- | --- | ---: |
| `status` | `CANCELLED` | 300 |
| `owner_id` | `U1` | 200 |
| `business_version` | `1` | 200 |
| `updated_at` | Time saved by the application | 200 |

This is one reason **never to treat `updated_at` as definitive proof that every column was written at that time**. It is just an independent cell unless all write paths enforce a controlled synchronization policy.

### Does Cassandra Lack Atomicity Entirely?

Do not invert this into thinking **a single write statement** necessarily exposes half-written state. Cassandra provides atomicity guarantees for mutations within partition scope and supported operations. The point here is that **reconciliation of competing mutations or updates to different column sets occurs per cell**. A successful column-level operation **does not create a conditional read-modify-write transaction across writers**.

### Exceptions and Nested Structures

- **Counter columns** have dedicated accumulation semantics; do not apply scalar LWW formulas to counters.
- **Frozen collections/UDTs/tuples** are generally treated as a single composite value on write; be mindful of full-value replacement.
- For **non-frozen** collections, elements can carry individual metadata/tombstones; do not treat the entire collection as a single scalar when analyzing conflicts.

## 4. The Winning Timestamp May Not Be the Last Request to Arrive

Suppose two requests target the same cell:

```text
Wall-clock time observed by the system:

10:00:00  Request A is sent:
          status = CONFIRMED, write timestamp = 2_000_000

10:00:01  Request B is sent later:
          status = CANCELLED, write timestamp = 1_000_000

Reconciliation result:
          CONFIRMED wins because 2_000_000 > 1_000_000
          Even though request B was sent/received later.
```

<text color="secondary">The small microsecond values in this diagram are sample numbers illustrating order, not real 2026 timestamps.</text>

Reasons this happens in practice:

1. **Clock skew** between two clients or two coordinators.
2. Writer B intentionally uses an older timestamp (e.g., historical backfill).
3. A mutation is retried/re-sent with a previously generated timestamp.
4. Operations reach servers in a different order than the application issued them.
5. A writer accidentally uses a **future** timestamp, shadowing valid subsequent mutations.

**Remember:** Cassandra compares **the timestamp attached to the cell**, rather than using "whichever command received the last HTTP result" for reconciliation.

## 5. Distinguishing Five Kinds of Time

In a booking application, the word "timestamp" can refer to several meanings:

| Kind of time | Example | Automatically decides LWW? |
| --- | --- | --- |
| **Cassandra write timestamp** | Microseconds attached to the `status` cell | **Yes**, for version reconciliation of that cell |
| **Event time** | When the customer clicked Confirm Booking | **No** if only a payload/Java field |
| **Processing time** | When the worker began processing the event | No |
| **`updated_at`** | CQL `timestamp` column in the table | No; this is a data value |
| **Acknowledgement time** | When the client received a success response | No |

Suppose the application writes:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED',
    updated_at = '2026-11-25T03:00:00Z'
WHERE booking_id = 761714ad-9fe5-4288-a766-f7c18335a83d;
```

Here `updated_at` is **a point in time stored in a column**, not `USING TIMESTAMP`. If the driver/server assigns a different write timestamp, LWW uses that write timestamp. Do not confuse `updated_at` with `WRITETIME(updated_at)` metadata.

### Why Does This Matter?

An event with `eventTime = 10:03` gets processed before an event with `eventTime = 10:01`. If both mutations receive write timestamps from **processing time**, the later-processed event can win even though it is logically older. Conversely, if you set write timestamps directly from `eventTime`, you must handle **duplicate timestamps, skewed clocks, backfills, and state transitions that do not align with chronological time**.

**Do not choose a timestamp source by intuition.** Explicitly define what ordering serves as the true source of authority for your domain.

## 6. Who Generates the Write Timestamp?

CQL allows specifying an explicit timestamp with `USING TIMESTAMP`; otherwise, the configured driver/server path determines the timestamp.

In **Java Driver 4.x**, a client-side **timestamp generator** is used under default driver configuration. A generator can produce monotonically increasing values **within a process/instance**, yet **does not** coordinate synchronization across all applications, workers, datacenters, or other CQL writers. If the client provides no timestamp, the server assigns one along the corresponding execution path.

| Source | Risk to keep in mind |
| --- | --- |
| Driver timestamp generator | Local monotonicity does not mean monotonicity across clients |
| Server-side timestamp | Depends on coordinator clock, not business sequence |
| `USING TIMESTAMP` | Caller is responsible for units, magnitude, and compatibility |
| Java Driver `setQueryTimestamp(...)` | Per-statement override; can shadow data if misused |
| Historical import job | Easy to write stale versions or future timestamps if conventions mismatch |

### Clocks Must Be Managed

Clock synchronization via NTP/chrony is a critical Cassandra operational requirement. Even so, **accurate clocks do not automatically create business transactions**: even if every clock is reasonably synchronized, two concurrent read-modify-write operations can violate invariants without atomic conditions.

Do not resort to "huge" timestamps to guarantee an update wins. A write with an erroneous future timestamp can **shadow subsequent writes for a long time**, until real timestamps catch up or the data is repaired under controlled procedures.

## 7. Observing Write Timestamps with `WRITETIME`

Cassandra provides the CQL `WRITETIME(column)` function to inspect the write timestamp of a **non-primary-key column** of supported types.

```sql
SELECT booking_id,
       status,
       WRITETIME(status) AS status_write_time,
       updated_at,
       WRITETIME(updated_at) AS updated_at_write_time
FROM booking_state_by_id
WHERE booking_id = 761714ad-9fe5-4288-a766-f7c18335a83d;
```

`WRITETIME(...)` returns **microseconds since Unix epoch** for the visible cell — not an ISO 8601 string and not the time the client received an acknowledgment.

### Why Can Two `WRITETIME` Values Differ?

Suppose the application initially writes `status` and `updated_at`, and later an operation updates only `status`. The two columns can have different write timestamps. That is not a Cassandra bug: **each cell has its own update history**.

**Limitations of `WRITETIME`:**

- Do not use it on primary keys such as `booking_id` to infer "partition creation date."
- Do not treat `WRITETIME` as a full log of every edit; it only reports metadata for the winning/returned version.
- Counters and collections have specific limitations/semantics; verify which column types support the function on your server version.
- Once a column is deleted and no live value remains, do not expect `SELECT WRITETIME(...)` to list all shadowed tombstones.

If you need **status history**, design a dedicated event/audit table; `WRITETIME` is not a history API.

## 8. Experimenting with `USING TIMESTAMP` to Observe LWW

In CQL, `USING TIMESTAMP` lets the application specify a microsecond timestamp for supported mutations. Use **a fresh test booking ID never written before** and avoid mixing it with data carrying larger default timestamps.

**Step 1 — Write with timestamp 2,000,000:**

```sql
INSERT INTO booking_state_by_id (booking_id, status)
VALUES (
    9c064c7b-9d82-4253-ae5c-8ddc67d13de1,
    'CONFIRMED'
) USING TIMESTAMP 2000000;
```

**Step 2 — Send an update executed later, but with a lower timestamp:**

```sql
UPDATE booking_state_by_id USING TIMESTAMP 1000000
SET status = 'CANCELLED'
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

**Step 3 — Read back:**

```sql
SELECT status, WRITETIME(status)
FROM booking_state_by_id
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

Expected on a completely clean schema/state: `CONFIRMED` with timestamp `2000000` still wins. The `UPDATE` in step 2 **does not win** merely because it executed afterward.

**Step 4 — Write with a higher timestamp:**

```sql
UPDATE booking_state_by_id USING TIMESTAMP 3000000
SET status = 'CANCELLED'
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

Reading back returns `CANCELLED` with timestamp `3000000`, assuming no other competing mutations.

### Why Does the Example Use Small Timestamps?

Small timestamps make relative comparisons easy to read. They correspond to times right near the Unix epoch and **must not be mixed with records written using 2026 timestamps**. If a cell already received a timestamp around 1.7 quadrillion microseconds, a mutation at `3000000` will be completely shadowed. Run experiments only on **fresh keys / test environments**, and never copy these values into production.

## 9. Equal Timestamps: Do Not Assume "Tie Goes to Last Arrival"

If two mutations modify the same cell with **equal write timestamps**, Cassandra applies **deterministic storage-level reconciliation rules**, including value comparison and tombstone precedence where applicable. This is not an arrival-order tie-breaker.

Suppose:

```text
Write A: status = "HELD"      timestamp = T
Write B: status = "CANCELLED" timestamp = T
```

**Never conclude** that B wins because it was sent second. Byte/type-level value comparison produces a deterministic outcome, yet **carries no business-order meaning**.

### Designing to Avoid Relying on Tie-Breakers

- Never intentionally generate duplicate write timestamps "to let Cassandra pick."
- If business versions match while payloads differ, **detect a conflict** rather than treating a lexicographically larger string as valid.
- Do not encode status priority into string names expecting Cassandra's tie-breaker to enforce it.
- When invariants such as "cannot move from CANCELLED back to CONFIRMED" exist, use a state machine/LWT rather than timestamp ties.

**Tombstones** also have specific reconciliation rules at equal timestamps. For design purposes, **never rely on equal timestamps as a trustworthy ordering API**.

## 10. `DELETE` and Tombstones Have Timestamps

Deleting a value in Cassandra does not simply "erase bytes off disk immediately." A delete mutation normally creates a **tombstone**, carrying timestamp metadata so replicas can reconcile against older versions.

Continuing with the **test booking**:

```sql
DELETE status FROM booking_state_by_id
USING TIMESTAMP 4000000
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

With a tombstone carrying a higher timestamp than the prior value, a mutation with an **older** timestamp cannot simply resurrect the value:

```sql
-- This value has a write timestamp lower than status's tombstone.
UPDATE booking_state_by_id USING TIMESTAMP 3500000
SET status = 'CONFIRMED'
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

Under normal reconciliation, the newer tombstone keeps shadowing the older version. Physical removal of tombstones via compaction is another matter, governed by tombstone retention, repairs, and replica state.

### Why Do Tombstones Matter for Conflicts?

If replica A received a delete while replica B missed it, the system needs sufficient tombstone/repair coverage to prevent B from reintroducing old data. When operational requirements for repair and tombstone purging are neglected, **zombie data** can appear in certain scenarios. Thus conflict resolution is inseparable from **anti-entropy repair, compaction, and retention operations**.

**Do not arbitrarily raise or lower `gc_grace_seconds` to "fix" lost updates**; that setting governs tombstone lifecycle and replica repair safety, not application business ordering.

## 11. TTL Also Interacts with LWW

TTL (time-to-live) for a cell sets its logical lifetime before the value expires and is treated as deleted data. It is not a **business version** mechanism.

```sql
INSERT INTO booking_state_by_id (
    booking_id, status
) VALUES (
    27205c6e-ae7e-44b6-93f1-66b3856733da,
    'TEMPORARY'
) USING TTL 3600;
```

For a column with TTL, you can inspect:

```sql
SELECT status,
       TTL(status) AS remaining_seconds,
       WRITETIME(status) AS write_timestamp
FROM booking_state_by_id
WHERE booking_id = 27205c6e-ae7e-44b6-93f1-66b3856733da;
```

Three things to distinguish:

- `TTL(status)`: remaining seconds if the value has a TTL and is still live.
- `WRITETIME(status)`: write timestamp of the winning version.
- `updated_at`: an independent **business column** if written.

### Two Practical Risks

1. An expired TTL value can leave behind a tombstone, affecting values with lower timestamps.
2. Retrying/upserting a cell with a new timestamp and TTL can change its expiration time under CQL/driver semantics; never assume a rewritten request preserves the original expiration.

In a booking system, TTL can fit temporary holds, yet **should not be used alone to guarantee a slot is released in a clean business state** when payments, refunds, or external side effects require reconciliation.

## 12. Java Driver 4.x: Attaching a Timestamp to a Statement

When fine-grained control is truly needed, Java Driver 4.x lets you set a query timestamp on a statement.

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class TimestampedBookingWriter {
    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public TimestampedBookingWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare("""
            UPDATE booking_state_by_id
            SET status = ?
            WHERE booking_id = ?
            """);
    }

    public void writeStatus(
            UUID bookingId, String status, Instant sourceTime) {

        long micros = Math.addExact(
                Math.multiplyExact(sourceTime.getEpochSecond(), 1_000_000L),
                sourceTime.getNano() / 1_000L);

        BoundStatement statement = updateStatus.bind(status, bookingId)
                .setQueryTimestamp(micros);

        session.execute(statement);
    }
}
```

**Explanation:**

- `sourceTime` is a timestamp source **chosen by the caller**. This snippet does not prove it matches business order.
- `setQueryTimestamp(long)` accepts microseconds since Unix epoch, not milliseconds from `System.currentTimeMillis()`.
- `Math.multiplyExact`/`addExact` guard against `long` overflow for extreme instants. For normal instants, converting nanoseconds to microseconds truncates sub-microsecond fractions.
- `PreparedStatement` is reused; `BoundStatement` holds bound values and options for a single execution.
- `CqlSession` is a shared Spring application bean, not created and closed per request.

### When Should You Avoid `setQueryTimestamp`?

For normal booking flows, **do not manually set write timestamps just to "make sure the latest update wins."** The driver/cluster already applies a configured timestamp policy; arbitrary overrides make conflicts harder to predict.

**Important:** never attach an explicit timestamp like this to a conditional LWT. CQL and the driver enforce separate timestamp rules on conditional/Paxos statements; the example above is for **regular `UPDATE`s without `IF`**.

## 13. Spring Data Cassandra: Entity Mapping Does Not Change LWW Rules

Given the entity:

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("booking_state_by_id")
public class BookingState {
    @PrimaryKey("booking_id")
    private UUID bookingId;

    @Column("status")
    private String status;

    @Column("owner_id")
    private UUID ownerId;

    @Column("business_version")
    private Long businessVersion;

    @Column("last_event_id")
    private UUID lastEventId;

    @Column("updated_at")
    private Instant updatedAt;

    public BookingState() {}

    // Add constructor, getters, and setters per Spring Data conventions.
}
```

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface BookingStateRepository
        extends CassandraRepository<BookingState, UUID> {
}
```

When calling `repository.save(state)`, Spring Data Cassandra maps the entity into a mutation per mapping rules and framework version. **Yet the name `save` does not mean "write only if business version incremented by one,"** nor does it implicitly perform compare-and-set.

A pattern using `CassandraTemplate` for selective updates:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;

Query key = Query.query(
        Criteria.where("booking_id").is(bookingId));

Update mutation = Update.update("status", "CANCELLED");

cassandraTemplate.update(key, mutation, BookingState.class);
```

**Updating a single column** keeps the mutation scope clear, yet **still uses standard LWW** without a CAS condition. If another writer updates `status` concurrently, the final value depends on timestamps and conflict resolution.

### The `updatedAt` Column Does Not Automatically Decide Order

Suppose `BookingState.updatedAt = Instant.now()`. Spring Data serializes that value into the `updated_at` column, but Cassandra **does not automatically use that value as the write timestamp for `status`**. If you need business ordering, implement an explicit **version/state-transition** check.

## 14. Lost Update Scenario from Two Workers

Initial state:

```text
booking_id = X
status = PENDING
business_version = 1
```

Two workers read almost simultaneously:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Cassandra
    A->>C: SELECT status, business_version
    B->>C: SELECT status, business_version
    C-->>A: PENDING, version 1
    C-->>B: PENDING, version 1
    A->>C: UPDATE status = CONFIRMED
    B->>C: UPDATE status = CANCELLED
    C-->>A: Write acknowledged
    C-->>B: Write acknowledged
    Note over C: LWW picks version by write timestamp, not state machine
```

If both `UPDATE` statements are **unconditional**, both writers receive write acknowledgments. Cassandra then reconciles the cell by timestamp; the losing worker may already have sent a "booking confirmed" notification or triggered an irreversible side effect.

**Business problem:** from `PENDING`, the application may allow only one decision: `CONFIRMED` **or** `CANCELLED`. LWW merely chooses the winning stored value; **it does not prevent both workers from believing they completed the transition**.

### Does Raising Regular Consistency Fix This?

Not automatically. `LOCAL_QUORUM` or `QUORUM` raises replica acknowledgment requirements, yet **does not add a condition like "status is still PENDING"** to a regular `UPDATE`. LWW plus read-modify-write still does not become CAS.

## 15. A Business Version Does Not Perform Optimistic Locking on Its Own

A common pattern in domain models is adding `business_version`:

```text
version 1: PENDING
version 2: CONFIRMED
version 3: FULFILLED
```

Yet if a writer executes:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED',
    business_version = 2
WHERE booking_id = ?;
```

this is still an **unconditional upsert**. Another writer can write `business_version = 2` concurrently with a different status, or write an older version with a higher timestamp; Cassandra does not detect a version mismatch automatically.

**To enforce version control, check it inside an atomic write operation**, such as via CQL `IF`/LWT when appropriate.

### Distinguishing Two Meanings of "Version"

- **Business version** is an application-defined logical number, e.g., incremented by 1 on each valid state transition.
- **Write timestamp** is metadata attached to a cell so Cassandra can reconcile replicas.

A larger business version **is not favored by Cassandra** if its cell carries a lower write timestamp. Conversely, writing `business_version = 1` with a high timestamp can shadow `business_version = 2` at a lower timestamp if no CAS protects it.

## 16. When Business Order Matters: Use Conditional Updates / LWT

If the requirement is: "Only transition `PENDING` to `CONFIRMED` **when both status and version are unchanged**," put the condition into a Cassandra mutation:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED',
    business_version = 2,
    updated_at = '2026-11-25T03:00:00Z'
WHERE booking_id = 761714ad-9fe5-4288-a766-f7c18335a83d
IF status = 'PENDING' AND business_version = 1;
```

`UPDATE ... IF` uses **lightweight transactions (LWT)/Paxos** to evaluate the condition within consensus scope, rather than writing unconditionally and reconciling via LWW like a regular `UPDATE`.

### Conditional First-Time Row Creation

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version, updated_at
) VALUES (
    761714ad-9fe5-4288-a766-f7c18335a83d,
    'PENDING', 1, '2026-11-25T02:50:00Z'
) IF NOT EXISTS;
```

`IF NOT EXISTS` prevents two writers from **both believing they newly created the same booking ID** when racing on the same key under the same LWT policy.

**Do not use custom `USING TIMESTAMP` on conditional LWT**: those are separate mechanisms with conflicting rules; Cassandra manages conditional operation timestamps via the consensus protocol.

## 17. Java Driver: Reading `[applied]` Correctly

At the Java Driver 4.x level, an LWT result includes the `[applied]` column. Example:

```java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement transition = session.prepare("""
    UPDATE booking_state_by_id
    SET status = ?, business_version = ?, updated_at = ?
    WHERE booking_id = ?
    IF status = ? AND business_version = ?
    """);

BoundStatement bound = transition.bind(
        "CONFIRMED", 2L, Instant.parse("2026-11-25T03:00:00Z"),
        bookingId, "PENDING", 1L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet outcome = session.execute(bound);
Row response = outcome.one();

if (response == null) {
    throw new IllegalStateException("Missing conditional result");
}
boolean applied = response.getBoolean("[applied]");
```

**Why are there two consistency levels?** `LOCAL_QUORUM` is the regular consistency of the operation; `LOCAL_SERIAL` scopes the Paxos phase to the local DC. With multiple datacenters and writers competing on the same key, `LOCAL_SERIAL` must be evaluated carefully against invariants, topology, and ownership policies. You may need `SERIAL` or writer routing into a single safe scope.

### Three Outcomes You Must Distinguish

| Outcome | Meaning | What to do |
| --- | --- | --- |
| `[applied] = true` | Condition met and mutation committed | Proceed with downstream side effects per idempotency rules |
| `[applied] = false` | Condition not met | Read current state; return conflict or treat as already done if same event |
| Timeout / unknown outcome | Client **does not know** whether the mutation applied | Reconcile by ID/version; never retry blindly |

**Do not catch an exception and treat it as `[applied] = false`.** A request may have committed even though the client missed the response. This is critical when the next step charges money, sends email, or grants access.

## 18. State Machines: Business Order Is More Than an Incrementing Number

Suppose the domain specifies:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Confirmation succeeded
    PENDING --> CANCELLED: User cancelled
    CONFIRMED --> FULFILLED: Fulfilled
    CONFIRMED --> CANCELLED: Cancelled per policy
    FULFILLED --> [*]
    CANCELLED --> [*]
```

These are **business rules** defined by the application:

- `FULFILLED` normally cannot revert to `PENDING`.
- `CANCELLED` may be terminal even if a stale `CONFIRMED` event arrives later.
- Allowed transitions can depend on deadlines, payment state, actor, and version.

LWW knows none of these rules. If a `CONFIRMED` event is processed late with a higher technical timestamp than `CANCELLED`, it can shadow the cancelled state even though it is **a logically older business event**.

**Better design:** define **permitted transitions** and evaluate condition checks on the right key. For complex workflows, combine state machines, versions, event IDs, and reconciliation rather than relying solely on status names or timestamps.

## 19. Event Time and Late-Arriving Events

In event-driven systems, events do not always arrive in the order they were generated:

```text
Event E1: booking CREATED    eventTime 10:00
Event E2: booking CONFIRMED  eventTime 10:01
Event E3: booking CANCELLED  eventTime 10:03

Order received by worker:
E1 -> E3 -> E2
```

If the worker writes `status` using **processing time**, E2 arriving last can win and revert the status to `CONFIRMED`. Setting write timestamp = eventTime lets E3 win chronologically, yet only works when **event time truly represents a guaranteed business partial/total order**, and still requires handling duplicate timestamps, corrections to past data, clock skew, and conditional domain logic.

### When Event Time Is Not Enough

- Two event producers have unsynchronized clocks.
- An event carries an older timestamp but is authorized to **compensate/correct** later state.
- Multiple events share the same millisecond while Cassandra compares microseconds.
- State transition rules do not correspond strictly to wall-clock time.
- A late payment event must still trigger dedicated side effects rather than only updating display status.

**Recommendation:** when verifiable processing order is required, use **event sequences/versions or a state row guarded by LWT**, rather than treating event time as a universal conflict-resolution cure-all.

## 20. Designing an Immutable Event Log Instead of Overwriting History

A common useful pattern separates **current state** from **event history**:

```text
booking_state_by_id
    partition key: booking_id
    -> current status, business_version, last_event_id

booking_events_by_id
    partition key: booking_id
    clustering: event_sequence / event_id
    -> append-oriented event history
```

Example history table:

```sql
CREATE TABLE IF NOT EXISTS booking_events_by_id (
    booking_id uuid,
    event_sequence bigint,
    event_id uuid,
    event_type text,
    occurred_at timestamp,
    payload text,
    PRIMARY KEY (booking_id, event_sequence)
);
```

**Note:** in this schema `event_sequence` is a clustering key, and `event_id` is stored for reconciliation and deduplication. Cassandra does not assign `event_sequence` globally automatically. **The application must ensure valid sequence generation** when multiple writers exist, such as through an authoritative coordinator or conditional workflow.

Benefits:

- Preserves history instead of losing it when mutations overwrite a single `status` cell.
- Detects duplicate events, late arrivals, and supports controlled replays.
- The state table serves fast lookups by ID; the event table supports auditing/reconciliation.

Trade-offs:

- Writing state and events across **two tables** is not an atomic multi-table ACID transaction.
- Requires outbox/event delivery, idempotent consumers, retries, and reconciliation for partial failures.
- A booking's history partition can grow large; apply retention or bucketing if the workload requires it.

## 21. Idempotency: Resending the Same Request Is Not a "New Event"

A request may retry after a network timeout even though the previous mutation applied. If each retry generates a brand-new `event_id`, the system cannot distinguish a duplicate attempt from a new business action.

One strategy:

1. Generate a **stable event/request ID** at the business boundary.
2. Store `last_event_id` or use an idempotency table if multiple IDs must be retained.
3. When executing LWT, check state/version and verify whether that exact event was already applied.
4. If the same event already completed, return an **idempotent** response instead of incrementing the version again.
5. External side effects such as notifications or charges must enforce their own idempotency on target systems.

`Last-write-wins` only picks one cell version. It **does not deduplicate requests**, prevent double charges, or promise identical responses for the same request ID.

### Example Verification Read After Timeout

```sql
SELECT status, business_version, last_event_id
FROM booking_state_by_id
WHERE booking_id = ?;
```

If `last_event_id` matches the retried ID and version/state align, the application can determine the request already completed; otherwise, apply business state-machine/reconciliation rules. Verification reads must also pick an appropriate consistency level and account for replicas not yet converged at read time.

## 22. Consistency Levels, LWW, and Data Visibility

Choosing `ONE`, `LOCAL_QUORUM`, `QUORUM`, or another level sets how many replicas must respond, **without changing how versions are selected when timestamps conflict**.

| Mechanism | Problem it solves | Does not solve on its own |
| --- | --- | --- |
| Regular consistency | Replica acknowledgment rules for reads/writes | Business event ordering, CAS |
| LWW | Picks cell version by write timestamp | State transition validation |
| `USING TIMESTAMP` | Explicitly sets timestamp metadata for regular writes | Transactions / concurrency control |
| LWT/Paxos `IF` | Evaluates condition and performs consensus update per key/scope | Multi-table ACID, side effects outside Cassandra |
| Event sequence | Represents domain-defined ordering | Not atomic unless writers guard sequence allocation |
| Idempotency | Prevents duplicate execution of the same intent | Does not replace partition keys and query design |

### Read-Your-Writes Is Not "Business Order"

Whether a client immediately reads back what it wrote also depends on **replication, regular CL, replica availability, and read paths**. Even when a client reads the latest version by timestamp, an **invalid** business transition may still have been written and become the winning version.

In multi-DC deployments, if users in two regions concurrently write a booking's status, clock skew, WAN links, replication lag, and writer ownership become critical. **Raising consistency does not turn a `status` column into a state machine.**

## 23. Multi-Datacenter and Clock Skew

Suppose two services run in two datacenters:

```text
DC A: clock is 5 minutes ahead of real time
DC B: accurate clock

DC A writes status = CONFIRMED, writeTs = 10:05
DC B writes status = CANCELLED, writeTs = 10:01

DC B wrote later in real time.
Yet if both are regular writes to the same cell, timestamp 10:05 can still win.
```

Once a "future" timestamp is written to a cell, mutations with lower timestamps can be shadowed on subsequent writes. That is why **time synchronization and clock monitoring** matter operationally for Cassandra.

**Recommended safeguards:**

- Monitor clock skew across all application and Cassandra nodes.
- Avoid assigning timestamps from untrusted end-user devices.
- Do not let multiple regions mutate the same stateful invariant without ownership or consensus rules.
- For critical multi-DC CAS, evaluate `SERIAL`/`LOCAL_SERIAL` policies and writer routing carefully.
- Factor inter-DC latency, retries, and failover into your design before launch.

**Do not treat `LOCAL_QUORUM` in each DC as a global business sequence.** It is a regular consistency acknowledgment scope; global competitive invariants require dedicated protection strategies.

## 24. Backfills and Migrations: Do Not Accidentally Shadow Fresh Data

A migration job may need to load historical states into a table already receiving live traffic. If the job uses **default timestamps at backfill runtime**, historical values can receive **newer** write timestamps and overwrite live status.

Example:

```text
Current state:   CONFIRMED (writeTs = 1000)
Historical data: PENDING   (earlier eventTime)

Backfill job runs now and writes PENDING with writeTs = 2000
-> PENDING wins under LWW, even though it is old data.
```

### Options to Evaluate

1. **Do not overwrite live state**: load historical data into a dedicated event/audit table.
2. If using explicit timestamps to preserve source order, **verify a trusted timestamp source**, microsecond units, tie rules, and all active writers.
3. If valid state transitions matter, use **conditional logic/version checks** instead of timestamp comparisons alone.
4. Perform dry-runs, take appropriate snapshots/backups, compare sample counts, and prepare a rollback/reconciliation plan.
5. Measure tombstones, compaction, and partition sizes during bulk updates.

**Never use a huge timestamp to "force a migration to win"** in production; doing so can shadow legitimate future updates.

## 25. When Can You Intentionally Use Write Timestamps?

Manual timestamp control is not always wrong. Valid cases exist, such as:

- Ingesting data from a source with **trusted, normalized versions/timestamps**.
- Backfilling a specific column with clear rules on source data and active/past writers.
- Integrating with an ingestion pipeline that standardizes timestamp metadata and precedence.

Before choosing it, answer:

| Question | Why must you answer it? |
| --- | --- |
| Is the timestamp in **microseconds**? | Avoid millisecond/second unit mistakes |
| Does it come from a **controlled-clock source**? | Prevent clients from injecting future timestamps |
| Can two distinct events share the same timestamp? | Cassandra's tie-breaker is not business order |
| Do all writers follow the same policy? | Avoid mixing server/client/manual timestamps unexpectedly |
| Could newer deletes/TTL/tombstones exist? | Older writes may be shadowed |
| Do you need **history** or just **current state**? | LWW does not retain full event history |
| Are there state-transition invariants? | Timestamps do not replace CAS/state machines |
| Have you tested multi-DC/repair/failover? | Avoid divergence under load and failures |

**Principle:** write timestamps are **reconciliation metadata**. Do not turn them into a "universal business clock" unless proven to satisfy all data requirements.

## 26. Performance: Correctness Must Also Have Reasonable Cost

Mechanisms preventing bad writes (LWT, event logs, reconciliation) carry costs:

| Approach | Cost / Trade-off to measure |
| --- | --- |
| Regular UPDATE + LWW | Faster and simpler in many cases, but lacks CAS |
| LWT `IF` | Paxos coordination, contention, and higher latency |
| Immutable event log | Extra table/writes and storage; requires bucketing/retention design |
| Reconciliation job | CPU, I/O, read consistency, state recovery lag |
| Single-writer ownership | Coordination bottleneck / availability and failover complexity |
| Business sequence | Managing sequence/version allocation and idempotency |

**Measure:**

- p50/p95/p99 latency of state updates.
- Business conflict rate and LWT `[applied] = false` rate.
- Timeouts and requests with unknown outcomes.
- QPS/hot partitions, CPU/heap, retries, and cross-DC network traffic.
- Tombstones scanned, compaction backlog, and bytes per partition.
- Volume of events needing reconciliation and convergence time between state and event tables.

Do not compromise business correctness solely based on **write throughput** benchmarks comparing regular `UPDATE` against LWT: the two approaches have **different semantics**.

### Partition-Key Queries Remain Fundamental

In our examples, every state read/update uses `WHERE booking_id = ?`. If you want to find all bookings with `status = 'CANCELLED'`, neither consistency levels nor LWW help — you need a **query-driven table/index**. Especially avoid relying on `ALLOW FILTERING` as a default search pattern on large tables.

## 27. Common Bugs and How to Diagnose Them

| Symptom | Possible cause | How to verify / fix |
| --- | --- | --- |
| UPDATE reports success yet status stays unchanged | Mutation had lower write timestamp than existing cell | Read `WRITETIME(status)`; check timestamp generator/manual overrides |
| Old backfill data overwrites fresh state | Backfill used high current runtime timestamp | Separate historical imports or use CAS/version checks |
| `updated_at` looks newer while status looks older | Two columns have different write timestamps and write paths | Compare `WRITETIME` per cell and audit write paths |
| Both workers report update succeeded | Regular unconditional `UPDATE`s | Use LWT/state machine for invariants |
| Some updates "never win" | Client wrote a future timestamp or has clock skew | Monitor clocks, inspect metadata, and repair data carefully |
| Deleted data reappears | Incorrect tombstone/repair/retention or newer write with higher TS | Inspect write timestamps, repair, `gc_grace_seconds`, compaction |
| LWT returns `[applied] = false` | Condition is no longer satisfied | Read current version/state; return appropriate conflict |
| LWT times out and business state is unknown | Outcome uncertain, not guaranteed failure | Read/reconcile by event ID and idempotency |
| Row shows version 1 after previously being version 2 | Unconditional write, timestamp/order issue, or concurrent writers | Enforce version checks with CAS |
| Row mixes columns from "different versions" | Updates touched different cell subsets | Redesign mutation/state model; test concurrency |
| Timeline sorts wrong after backfill | Event time differs from write timestamp; query sorts by clustering | Design clustering key for timeline, never infer from `WRITETIME` |
| CPU/timeouts spike when using CAS | Contention, extra Paxos rounds, hot partitions | Measure conflicts and concurrency; consider ownership/batching |

**Layered diagnostic process:**

1. Identify the exact **partition key, CQL, and columns** being updated.
2. Read current values together with `WRITETIME` on the relevant columns.
3. Determine the timestamp source: driver generator, server, or explicit timestamp.
4. Compare wall-clock time, event time, business version, and operation IDs; **never collapse them into one**.
5. Check whether any writer uses unconditional updates, TTL, deletes, or backfills.
6. If CAS is involved, distinguish applied, not applied, timeout, and regular/serial consistency.
7. Reproduce in a test environment with controlled timestamps, data, and concurrency.
8. Redesign write paths/invariants if the root cause is business ordering, rather than merely increasing query timeouts.

## 28. Hands-On Lab: Verifying Last-Write-Wins

**Goal:** directly observe "written later, lower timestamp" and understand why state requires CAS.

### Step 1 — Create the Test Table

```sql
CREATE TABLE IF NOT EXISTS booking_state_by_id (
    booking_id uuid PRIMARY KEY,
    status text,
    owner_id uuid,
    business_version bigint,
    last_event_id uuid,
    updated_at timestamp
);
```

Run only in an authorized practice keyspace; never touch production data.

### Step 2 — Write Controlled Timestamps

Use a **fresh booking ID** `9c064c7b-9d82-4253-ae5c-8ddc67d13de1` as in Section 8. Execute:

```sql
INSERT INTO booking_state_by_id (booking_id, status)
VALUES (
    9c064c7b-9d82-4253-ae5c-8ddc67d13de1,
    'CONFIRMED'
) USING TIMESTAMP 2000000;

UPDATE booking_state_by_id USING TIMESTAMP 1000000
SET status = 'CANCELLED'
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;

SELECT status, WRITETIME(status)
FROM booking_state_by_id
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

**Expected:** `CONFIRMED` still wins because `2000000 > 1000000`.

### Step 3 — Write a Larger Timestamp

```sql
UPDATE booking_state_by_id USING TIMESTAMP 3000000
SET status = 'CANCELLED'
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;

SELECT status, WRITETIME(status)
FROM booking_state_by_id
WHERE booking_id = 9c064c7b-9d82-4253-ae5c-8ddc67d13de1;
```

**Expected:** `CANCELLED` with `WRITETIME(status) = 3000000`.

### Step 4 — Prove Metadata and `updated_at` Differ

Use **another fresh test key** to avoid mixing timestamps:

```sql
INSERT INTO booking_state_by_id (booking_id, status, updated_at)
VALUES (
    31d30bec-6d32-42d7-b5bb-8f32d091315b,
    'PENDING',
    '2026-11-25T02:00:00Z'
) USING TIMESTAMP 4000000;

UPDATE booking_state_by_id USING TIMESTAMP 5000000
SET status = 'CONFIRMED'
WHERE booking_id = 31d30bec-6d32-42d7-b5bb-8f32d091315b;

SELECT status, WRITETIME(status),
       updated_at, WRITETIME(updated_at)
FROM booking_state_by_id
WHERE booking_id = 31d30bec-6d32-42d7-b5bb-8f32d091315b;
```

**Expected:** `WRITETIME(status)` = 5000000 while `WRITETIME(updated_at)` = 4000000. The `updated_at` column still holds the business timestamp `2026-11-25T02:00:00Z`.

### Step 5 — Practice Tombstones

On a **dedicated test key for deletion**, run `DELETE status ... USING TIMESTAMP 6000000`, then try `UPDATE status ... USING TIMESTAMP 5500000`. Observe the visible state. Do not reuse a test key previously written with current default timestamps, as real timestamps will already be vastly larger.

### Step 6 — Try Two Workers Performing Unconditional Writes

Create two Java tasks concurrently executing `UPDATE status = ... WHERE booking_id = ?` and observe:

- Both calls can be acknowledged as successful writes.
- The final value is decided by timestamps/conflict resolution.
- You cannot deduce state-transition legality solely from who received a response first.

### Step 7 — Switch to LWT

Initialize a new booking with `INSERT ... IF NOT EXISTS`, then have two workers race:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED', business_version = 2
WHERE booking_id = ?
IF status = 'PENDING' AND business_version = 1;
```

Another worker attempts to transition to `CANCELLED` with the same old version. When both requests execute under the same Paxos policy, only one transition from version 1 applies; the other worker receives not-applied and must handle the conflict.

### Step 8 — Write a Java Driver Test

Use `PreparedStatement`, `BoundStatement.setQueryTimestamp(...)` for **regular `UPDATE`s**, and `setSerialConsistencyLevel(...)` for **LWT**; do not mix explicit timestamps into conditional queries. Read `[applied]` and distinguish timeout errors.

### Step 9 — Record Conclusions

Build a table tracking **execution order**, **write timestamp**, **business version**, **final value**, and **LWT applied**. Explain why **"written last" in real time** differs from **"winning" by write timestamp**, and why **valid state transitions** require additional business mechanisms.

## 29. Self-Check Questions

**Q1.** Why can an `UPDATE` sent at 10:05 fail to beat an `UPDATE` sent at 10:04?

<details>
<summary>Suggested answer</summary>

Because Cassandra reconciles cells by **write timestamp**, not by request send/arrival time. If the 10:05 update carries a lower write timestamp, it can be shadowed.
</details>

**Q2.** Must `updated_at = '2026-11-25T03:00:00Z'` equal `WRITETIME(status)`?

<details>
<summary>Suggested answer</summary>

No. `updated_at` is a **column timestamp value**; `WRITETIME(status)` is the microsecond metadata of the `status` cell. They represent different concepts and can differ.
</details>

**Q3.** Why can Cassandra return a row whose `status` and `owner_id` came from two different mutations?

<details>
<summary>Suggested answer</summary>

Because regular columns carry individual reconciliation metadata. When multiple mutations touch different subsets of cells, each cell's winning version does not necessarily come from the same write.
</details>

**Q4.** If two write timestamps are equal, does Cassandra use arrival order to choose the final business state?

<details>
<summary>Suggested answer</summary>

Do not expect that. Storage-level tie-breaking rules handle equal timestamps; they are not a business sequence. Avoid relying on tie-breakers to guard state transitions.
</details>

**Q5.** Do `repository.save(entity)` and `cassandraTemplate.update(...)` automatically enforce optimistic locking on `business_version`?

<details>
<summary>Suggested answer</summary>

Not automatically just because an entity has a version field. Use a supported and properly configured optimistic locking mechanism or CQL `UPDATE ... IF business_version = ?`, and inspect the conditional result.
</details>

**Q6.** When LWT returns `[applied] = false`, does that mean a write timeout?

<details>
<summary>Suggested answer</summary>

No. `false` means the condition was not met. A timeout leaves an unknown outcome requiring reconciliation/idempotency.
</details>

**Q7.** Does raising regular consistency to `ALL` make Cassandra reject an invalid `CANCELLED -> PENDING` transition?

<details>
<summary>Suggested answer</summary>

No. Consistency level governs replica response requirements, not state-machine validation. Use conditional writes/LWT or an appropriate business mechanism.
</details>

**Q8.** Why can a backfill job running with current timestamps be dangerous?

<details>
<summary>Suggested answer</summary>

Because historical data written later with higher write timestamps can shadow logically newer live online data. Use a clear import/ordering/versioning strategy.
</details>

**Q9.** Can `USING TIMESTAMP` replace an event history table?

<details>
<summary>Suggested answer</summary>

No. LWW retains only the winning cell value per storage rules; it does not retain all events or side effects. For auditing/history, design a dedicated event table/log.
</details>

**Q10.** What problem does a write with a future timestamp cause?

<details>
<summary>Suggested answer</summary>

It can keep beating valid subsequent writes whose real-time timestamps are lower. Monitor clock skew and use controlled remediation rather than endlessly bumping timestamps higher.
</details>

## 30. Checklist for Reviewing Booking Update Paths

Before shipping a write path to production:

1. Does the **partition key** accurately represent the object whose invariant needs protection?
2. Are the **business state machine** and valid transitions defined?
3. Does any writer use `save` or unconditional `UPDATE` bypassing version checks?
4. Do timestamps come from the driver/server, or from `USING TIMESTAMP`/`setQueryTimestamp`?
5. Do all clients and nodes synchronize clocks and monitor clock skew?
6. Are **seconds, milliseconds, and microseconds** ever mixed anywhere?
7. Is behavior defined for **equal write timestamps** or backward clock jumps?
8. Is `WRITETIME` used to diagnose **the exact cell** instead of confusing it with `updated_at`?
9. Do TTLs, deletes, tombstones, or backfills affect state?
10. When CAS is needed, is **`IF`/LWT** applied and `[applied]` checked?
11. Are **not applied**, **unknown timeout**, and **transport/schema error** handled distinctly?
12. Do business events carry stable **event IDs/idempotency keys** for retries and reconciliation?
13. Do multi-DC write paths align on **serial consistency/writer ownership**?
14. Are multi-worker contention, retries, and out-of-order events tested?
15. Are p95/p99 latency, conflicts, hot partitions, tombstones, and inter-DC latency monitored?
16. If history is needed, is there a separate event/audit table and sync mechanism?

## 31. Key Takeaways

- **Last-write-wins in Cassandra favors a cell's largest write timestamp**, not the last request to arrive in business clock time.
- **Write timestamps use microseconds since Unix epoch**; `WRITETIME(column)` inspects visible metadata. `updated_at` is an independent data column, not automatically a write timestamp.
- **Each cell can hold a different version/timestamp**; mutations touching different column subsets can produce rows combining values from multiple writes.
- **Equal timestamps must never drive business order**; tie-breakers and tombstone precedence are storage rules, not a state machine.
- **Clock skew and future timestamps** can shadow logically newer data for extended periods.
- **`DELETE`/TTL interact with tombstones**; repair, compaction, and retention affect how old versions are purged.
- **`Repository`, `CassandraTemplate`, and `CqlSession` all obey LWW** when executing regular unconditional mutations.
- **Raising consistency level does not turn `UPDATE` into CAS**. For invariants and state transitions, use `IF`/LWT, version checks, idempotency, and `[applied]` handling.
- **Do not mix conditional and unconditional writes** on the same invariant; backfills, admin jobs, and failovers must follow the same rules.
- **Timestamps do not replace event logs, business sequences, or reconciliation** when verifiable history and business ordering are required.

### References

- [Apache Cassandra – Storage engine](https://cassandra.apache.org/doc/stable/cassandra/architecture/storage-engine.html)
- [Apache Cassandra – CQL data manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – CQL query functions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/functions.html)
- [Apache Cassandra – Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra Java Driver – Query timestamps](https://apache.github.io/cassandra-java-driver/4.18.0/core/query_timestamps/)
- [Apache Cassandra Java Driver – Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/)
- [Spring Data for Apache Cassandra – Object mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
