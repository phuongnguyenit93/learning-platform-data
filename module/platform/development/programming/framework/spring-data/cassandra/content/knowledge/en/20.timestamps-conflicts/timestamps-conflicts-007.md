# `USING TIMESTAMP` and Spring Data Cassandra Write Options

Apache Cassandra allows multiple clients to write to the same primary key through different coordinators. When two mutations touch the same data *cell*, the system needs a rule to decide which value wins when replicas converge. A key part of this rule is the **write timestamp**: each written value carries a timestamp at **microsecond** resolution, and Cassandra normally applies **last-write-wins based on timestamps**, rather than simply relying on the order in which requests reach the server.

In CQL, the `USING TIMESTAMP` clause lets developers **specify an explicit write timestamp**. At the application layer, **Spring Data Cassandra** provides write options (such as `InsertOptions`, `UpdateOptions`, and `WriteOptions` depending on the API/version); the **Java Driver** also provides statement-level timestamp options. You must understand the timestamp sources and precedence across these mechanisms before applying them to state updates, backfills, retries, TTLs, or multi-region writes.

This lesson belongs to the **Timestamps and Conflicts** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is not just to memorize CQL syntax, but to build **predictable write rules** when using entity mapping, repositories, `CassandraTemplate`, CQL queries, partition keys, consistency levels, paging, and distributed cluster operations.

> **Core principle:** a write timestamp is part of **Cassandra's data-version metadata**. It is **distinct** from business columns like `created_at`/`updated_at`, is not a transaction sequence number, and does not automatically resolve concurrent writes according to business logic. Setting timestamps manually in error can cause fresh data to be shadowed by an older value carrying a higher timestamp for a long time.

## 1. Three Time Concepts Very Easy to Confuse

Suppose a row contains a CQL `updated_at timestamp` column. You can encounter three different time values:

| Concept | Where it appears | Meaning |
|---|---|---|
| **Write timestamp** | Cell/mutation metadata in Cassandra | Precedence when writes compete on the same cell; unit is **microseconds** |
| **CQL `timestamp` column** | Value of a column such as `updated_at`, `created_at` | A business point in time; the driver typically maps it to Java `Instant`, accurate to **milliseconds** in standard CQL |
| **Time the client sends/receives a request** | Logs, metrics, application clock | Transaction observation milestone; does not necessarily match the write timestamp |

Example:

```sql
UPDATE orders_by_id
USING TIMESTAMP 1760000000000000
SET state = 'PAID',
    updated_at = '2026-11-25T03:30:00Z'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

`1760000000000000` is the **write timestamp in microseconds since Unix epoch**. The string `'2026-11-25T03:30:00Z'` is the **value** stored in the `updated_at` column; it is not the timestamp Cassandra uses to decide whether this mutation wins or loses. The two values are intentionally different to emphasize that they **do not stay in sync automatically**.

Do not call `Instant.toEpochMilli()` and pass it directly into `USING TIMESTAMP`: a millisecond value has roughly 13 digits in the modern era, whereas microseconds have roughly 16 digits. Confusing units puts data far in the past; multiplying incorrectly can push timestamps far into the future.

## 2. Table Structure for Studying Write Conflicts

Use a single-primary-key lookup table so partition selection does not distract from the lesson:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    total_minor bigint,
    updated_at timestamp
);
```

Properties:

- `order_id` is the partition key; `WHERE order_id = ?` touches one logical partition.
- `state` is the business status, e.g., `NEW`, `PAID`, or `CANCELLED`.
- `total_minor` is the monetary amount in minor units; avoid floating-point numbers when exact precision is required.
- `updated_at` is a business column of CQL type `timestamp`, **not a row-wide writetime**.
- Cells such as `state` and `total_minor` can be written at **different times**.

Cassandra distributes partitions across replicas according to the keyspace replication strategy. A `LOCAL_QUORUM` request does not inherently carry a higher write timestamp than a `LOCAL_ONE` request; **consistency levels and write timestamps solve two different problems**.

For illustration, this lesson uses a fixed test ID. In real applications, IDs must follow idempotency rules and avoid accidentally mutating production data.

## 3. Last-Write-Wins by Timestamp: Not "Last Request Wins"

When mutations touch **the same cell**, Cassandra compares write timestamps to choose which version to keep during reconciliation. Example:

```text
Cell: orders_by_id.state, order_id = O1

Mutation A: state='PAID',      writetime = 1_760_000_000_000_100
Mutation B: state='CANCELLED', writetime = 1_760_000_000_000_090

Result favored by timestamp: 'PAID'
Even if B reached the coordinator after A.
```

Cassandra does not implement "last-arrival-wins" based on request processing order on one coordinator. It can receive writes from different clients/coordinators, at different replicas, and at different network arrival times. **Order is decided by each cell's timestamp metadata** when conflicts arise.

### Conflicts Are Normally Evaluated Per Cell

An update changing only `state` does not force `total_minor` to share `state`'s writetime:

```sql
UPDATE orders_by_id
USING TIMESTAMP 1760000000000100
SET state = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

UPDATE orders_by_id
USING TIMESTAMP 1760000000000200
SET total_minor = 125000
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

After these two statements, `state` carries timestamp `...0100`, while `total_minor` carries `...0200`. Do not assume "the row was updated at time X" applies uniformly to every column.

In addition, saving an entity via a template/repository may affect **multiple columns** depending on how the converter builds the statement and handles nulls. When only one column needs updating, pick an API targeting that field instead of accidentally rewriting old values of other columns with a new timestamp.

## 4. What Happens If Two Writes Have the Same Timestamp?

In practice, two mutations can receive the **same write timestamp**, especially when a client hardcodes a timestamp across multiple writes or multiple producers have uncoordinated clocks or coarse clock resolution. Cassandra uses deterministic rules to reconcile equal-timestamp data; the outcome **must not** be assumed to follow HTTP request arrival order.

At a high level:

- If **different live values** share the same timestamp, Cassandra uses a deterministic tie-breaker based on internal cell representations/values.
- **Tombstones (deletion markers)** have special precedence rules on equal timestamps so deletions are not arbitrarily overwritten by a live value with the same timestamp.
- For collections, TTLs, or other mutation types, reconciliation details depend on data types and Cassandra semantics; do not deduce outcomes from the alphabetical order of two Java `String`s.

**Never design business logic around equal-timestamp tie-breaking.** If `PAID` and `CANCELLED` are mutually exclusive in business terms, do not hope Cassandra picks the "right" one by constant name order. Use conditional state transitions (LWT) or an appropriate single-writer/serialization workflow.

## 5. CQL `USING TIMESTAMP` Syntax

`USING TIMESTAMP` embeds the mutation timestamp into a CQL statement. The value is a 64-bit integer representing **microseconds since Unix epoch**.

### INSERT

```sql
INSERT INTO orders_by_id (
    order_id, customer_id, state, total_minor, updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'NEW',
    125000,
    '2026-11-25T03:30:00Z'
)
USING TIMESTAMP 1760000000000000;
```

### UPDATE

```sql
UPDATE orders_by_id
USING TIMESTAMP 1760000000000100
SET state = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

### DELETE

```sql
DELETE state
FROM orders_by_id
USING TIMESTAMP 1760000000000200
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Deleting a single column creates an appropriate deletion marker for `state`; deleting an entire row or partition has a broader tombstone scope. Regardless of whether the coordinator receives the statement before or after another write, the **mutation timestamp** decides the outcome on conflict.

### TTL Together with Write Timestamp

For mutation types that support TTL:

```sql
INSERT INTO orders_by_id (
    order_id, state, total_minor
) VALUES (
    33333333-3333-3333-3333-333333333333,
    'NEW',
    125000
)
USING TTL 3600 AND TIMESTAMP 1760000000000000;
```

`TTL 3600` means the written data has a lifetime of roughly **3,600 seconds** under Cassandra's TTL semantics. `TIMESTAMP ...` is metadata used for conflict resolution. These two parameters **are not the same time concept**; TTL governs expiration and tombstones, while timestamps govern mutation reconciliation.

Depending on statement type, `TTL`/`TIMESTAMP` ordering, and Cassandra version support, verify against your target environment's CQL parser. Not every mutation type (such as counter updates or certain conditional operations) allows `USING TIMESTAMP` in the usual way.

## 6. Reading Write Timestamps with `WRITETIME`

To inspect a cell's timestamp, use the CQL function `WRITETIME(column)` for supported column types:

```sql
SELECT state,
       WRITETIME(state) AS state_written_us,
       total_minor,
       WRITETIME(total_minor) AS total_written_us,
       updated_at,
       WRITETIME(updated_at) AS updated_at_written_us
FROM orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Illustrative output:

```text
state  | state_written_us  | total_minor | total_written_us
-------+-------------------+-------------+-----------------
PAID   | 1760000000000100  | 125000      | 1760000000000000
```

There is no single `WRITETIME(row)` covering all cells. If a column has no value, the function can return null; rules for collections, UDTs, and special column types must be checked for your Cassandra version.

**Do not call `WRITETIME` on partition/clustering keys as if they were regular data cells**, and do not apply it blindly to counters or complex collections. When you need to audit a complete change history, `WRITETIME` **is insufficient**: it only reflects metadata of the currently readable value, not a log of every mutation that occurred.

### Comparing Against the `updated_at` Column

```sql
SELECT updated_at,
       WRITETIME(updated_at) AS updated_at_write_us
FROM orders_by_id
WHERE order_id = ?;
```

`updated_at` returns the CQL `timestamp` value written by the application, whereas `updated_at_write_us` is the microsecond write timestamp of the **`updated_at` cell**. They can differ completely, and that is not a driver bug.

## 7. Verifying Magnitude and Microsecond Units in Java

Java `Instant` holds seconds and nanoseconds. Cassandra write timestamps are represented in microseconds since epoch, so convert **explicitly**:

```java
import java.time.Instant;

public final class CassandraTimestampUtil {
    private CassandraTimestampUtil() {}

    public static long toEpochMicros(Instant instant) {
        long secondsMicros = Math.multiplyExact(
            instant.getEpochSecond(), 1_000_000L
        );
        long fractionalMicros = instant.getNano() / 1_000L;
        return Math.addExact(secondsMicros, fractionalMicros);
    }

    public static Instant fromEpochMicros(long micros) {
        long seconds = Math.floorDiv(micros, 1_000_000L);
        long microPart = Math.floorMod(micros, 1_000_000L);
        return Instant.ofEpochSecond(seconds, microPart * 1_000L);
    }
}
```

`Math.floorDiv` and `Math.floorMod` handle pre-epoch instants properly instead of using integer division toward zero on negative numbers. `Math.multiplyExact`/`addExact` surface overflow errors instead of silently producing wrong timestamps.

Example:

```java
Instant instant = Instant.parse("2026-11-25T03:30:00.123456Z");
long writeTimestampMicros =
    CassandraTimestampUtil.toEpochMicros(instant);

Instant roundTrip =
    CassandraTimestampUtil.fromEpochMicros(writeTimestampMicros);

assert roundTrip.equals(instant);
```

The assertion above holds only when `Instant` has exact microsecond precision; if the original instant has nanoseconds not divisible by 1,000, converting to microseconds **truncates the sub-microsecond fraction**. This is a data rule, not a detail to ignore.

A simpler microsecond derivation from milliseconds:

```java
long micros = Math.multiplyExact(
    instant.toEpochMilli(), 1_000L
);
```

This **loses sub-millisecond precision**; use it only if the system intentionally operates at millisecond resolution. Never pass `instant.toEpochMilli()` directly as a mutation timestamp.

## 8. Where Does the Write Timestamp Come From by Default?

If CQL **omits `USING TIMESTAMP`**, Cassandra/the driver still needs a write timestamp for the mutation. In the Java Driver, client-side timestamp generation can be handled by the **timestamp generator** configured on the session; if no explicit query timestamp is sent, the server may assign one depending on configuration and protocol.

Thus the typical precedence order is:

```text
1. Does CQL have explicit USING TIMESTAMP?
       -> CQL decides the mutation's timestamp.

2. Otherwise, does the statement have an explicit query timestamp?
       -> Driver sends the timestamp from the statement API when supported.

3. Without an explicit override, does the driver use a timestamp generator?
       -> Value generated by the configured generator mechanism.

4. If the request carries no client timestamp:
       -> Coordinator/server may assign the timestamp.
```

This is an API selection model; **avoid configuring multiple timestamp sources simultaneously on the same statement** and relying on unverified precedence. Pick one consistent strategy across your team and test it on your actual driver version.

### Why Is Clock Skew Dangerous?

Two applications writing to the same row may run on two servers with different clocks:

```text
Client A: clock is 5 minutes ahead of real time
Client B: clock is accurate

A writes state='PAID'      with a very high timestamp
B writes state='REFUNDED'  after A in business time, yet with a lower timestamp

When reconciled by timestamp:
  'PAID' can keep winning even though B's operation came later.
```

This is one cause of **future timestamp poisoning**: a value accidentally written with a timestamp far in the future can shadow many subsequent valid updates. The fix is not merely raising consistency levels; you must control clocks/NTP, timestamp sources, skew bounds, and concurrent update rules.

### A Timestamp Generator Is Not a Global Sequencer

A monotonic generator inside one `CqlSession` can prevent duplicate or backward timestamps **within that generator's scope**. It does not guarantee global ordering across multiple JVMs, regions, or producers. When business rules say "state A may only transition to B," **LWT or single-writer coordination** is far better suited than a collection of client clocks.

## 9. Java Driver 4.x: Setting Timestamps at the Statement Level

Java Driver 4.x provides an API to configure a statement's **query timestamp**. Prepared/bound example:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public final class StateWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    public StateWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
            "UPDATE orders_by_id " +
            "SET state = ? WHERE order_id = ?"
        );
    }

    public void updateState(
            UUID orderId, String state, long timestampMicros) {

        if (orderId == null || state == null) {
            throw new IllegalArgumentException("Missing input");
        }

        BoundStatement statement = update.bind(state, orderId)
            .setQueryTimestamp(timestampMicros);

        session.execute(statement);
    }
}
```

Here CQL **has no `USING TIMESTAMP`**; the timestamp is set **on the Java Driver statement**. This centralizes timestamp policy in application code without repeating `USING TIMESTAMP ?` in every CQL string.

**Verify against your exact version:** method names, argument types, and interactions with the timestamp generator must be checked against your resolved Java Driver version. Different versions can expose different builder/setter signatures; this snippet illustrates the pattern in Java Driver 4.x.

Java Driver statements follow an immutable-style API: `setQueryTimestamp(...)` returns an updated statement instance; keep the return value. **Never call the setter and discard the result.**

### Alternative: Bind Directly in CQL `USING TIMESTAMP`

```java
PreparedStatement updateWithTimestamp = session.prepare(
    "UPDATE orders_by_id USING TIMESTAMP ? " +
    "SET state = ? WHERE order_id = ?"
);

BoundStatement bound = updateWithTimestamp.bind(
    timestampMicros, state, orderId
);

session.execute(bound);
```

Both approaches express the same intent, yet **should not be used simultaneously** on the same statement to avoid precedence ambiguity. When a service calls `CqlSession` directly, standardize on one way to supply timestamps and write `WRITETIME` tests confirming the actual stored microseconds.

In Spring Boot, inject a lifecycle-managed `CqlSession` rather than creating a new session per request. Avoid creating multiple sessions with differing timestamp generators or clock policies without good reason.

## 10. Spring Data: Repository, `CassandraOperations`, and `WriteOptions`

Spring Data Cassandra provides multiple API layers:

| API | Purpose | Timestamp control capability |
|---|---|---|
| `CassandraRepository` | CRUD and query methods | Typically relies on infrastructure write options/defaults; check exact API version |
| `CassandraOperations` / `CassandraTemplate` | Entity mapping, insert/update/delete, queries | Provides overloads accepting write options such as `InsertOptions` and `UpdateOptions` in supported releases |
| `CqlOperations` / `CqlTemplate` | Direct CQL with bind parameters and row mapping | Can use `USING TIMESTAMP ?` like raw CQL |
| `CqlSession` | Driver API, prepared/bound statements | Can set query timestamp on statements or directly in CQL |
| Driver execution profile | Default policy per workload | Relates to timestamp generator/config; does not replace business logic |

**Key point:** just because `CassandraRepository.save(entity)` is called after another request does not guarantee its mutation carries a larger write timestamp across all clients. The repository constructs the mutation from the entity, while timestamp rules remain governed by Spring/driver/Cassandra configuration.

Common Spring Data classes:

```java
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.InsertOptions;
import org.springframework.data.cassandra.core.UpdateOptions;
```

In modern Spring Data Cassandra releases, `InsertOptions` and `UpdateOptions` use builders for TTL, write timestamps, consistency, and supported write attributes. **Always check the Javadoc of your resolved version**: packages, overloads, builder method names, and options can vary across releases. Do not ship unverified version code to production merely because type names look familiar.

### A Standard Entity Write Operation

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;

UUID orderId = UUID.randomUUID();

OrderById order = new OrderById(
    orderId,
    UUID.randomUUID(),
    "NEW",
    125000L,
    Instant.now()
);

operations.insert(order);
```

`operations` is a Spring-configured `CassandraOperations` bean; `OrderById` is the fully mapped entity in Section 11. In this call without custom write options, the timestamp is determined by **stack defaults**. `updatedAt = Instant.now()` is solely a **business column value**, not an instruction setting the write timestamp for every column.

### Intent Behind Configuring `InsertOptions` / `UpdateOptions`

In versions supporting the corresponding builder methods, usage looks like:

```java
// Illustrative code: verify InsertOptions/UpdateOptions APIs
// for your exact Spring Data Cassandra version before compiling.

long writeTimestampMicros = 1760000000001000L;

InsertOptions insertOptions = InsertOptions.builder()
    .timestamp(writeTimestampMicros)
    .build();

operations.insert(order, insertOptions);

// When updating an entire entity (mind null-field warnings).
UpdateOptions updateOptions = UpdateOptions.builder()
    .timestamp(writeTimestampMicros + 100L)
    .build();

operations.update(order, updateOptions);
```

The snippet above illustrates **where write timestamps are specified at the Spring Data layer**, not a guarantee that identical overloads or builders exist in every version. Read your project dependency's Javadoc and run integration tests verifying `WRITETIME` after insert/update.

**Avoid casually calling `update(order, options)` to change a single field.** The mapper can emit mutations for many entity properties; null/unset/TTL have specific semantics. When updating a critical state, updating the specific column via `CqlSession` or a selective, conditional update API is usually easier to reason about.

## 11. Entity Mapping: `updatedAt` Is a Field, Not Cassandra's Version

Entity example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("state")
    private String state;

    @Column("total_minor")
    private Long totalMinor;

    @Column("updated_at")
    private Instant updatedAt;

    public OrderById() {}

    public OrderById(UUID orderId, UUID customerId, String state,
                     Long totalMinor, Instant updatedAt) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.state = state;
        this.totalMinor = totalMinor;
        this.updatedAt = updatedAt;
    }

    // Add getters/setters per project JavaBeans/mapping conventions.
}
```

`@Column("updated_at")` merely connects Java `updatedAt` to the CQL `timestamp` column. It **does not alter mutation timestamp metadata**, nor is it a versioning field capable of preventing lost updates.

If the application wants to update both `state` and `updated_at` with the same write timestamp:

```sql
UPDATE orders_by_id
USING TIMESTAMP ?
SET state = ?,
    updated_at = ?
WHERE order_id = ?;
```

Here the first parameter is the **microsecond write timestamp**, whereas the third parameter is the **CQL `timestamp`** value of `updated_at` (mapped by the driver from `Instant`). Just because both values relate to time does not mean you pass the same Java type or integer to both positions.

### Why Not Use `updatedAt` Alone to Arbitrate Writes?

Suppose clients A and B both read state `NEW`. Each sets `updatedAt = Instant.now()` and calls `repository.save`. The outcome still depends on mutation timestamps, clock skew, which columns were written, and request timing; **there is no conditional check enforcing that the row is still `NEW`**. `updatedAt` is data — it does not automatically enable compare-and-set.

To preserve state-transition invariants, use a conditional Cassandra operation such as `IF state = 'NEW'`, or serialize writers / design the domain accordingly.

## 12. When Should You Manually Specify `USING TIMESTAMP`?

Several scenarios justify explicit control over write timestamps:

### 12.1. Backfills/Migrations with Ordered Source Data

For example, migrating a historical dataset whose **source timestamps are trusted and consistently ordered**. The application may want to write historical values with timestamps lower than current mutations so old data never accidentally overwrites newer data.

```text
Current cell:
  state = 'PAID', writetime = 2000

Backfill from legacy source:
  state = 'NEW',  timestamp = 1000

Result:
  'PAID' continues to win by timestamp.
```

This is **safe only if current and historical timestamps follow the same convention**, without old records carrying future timestamps or multi-source migrations with clock skew. Every backfill must validate schema, TTL, deletions, and convergence in a representative environment.

### 12.2. Retrying the Same Mutation on Uncertain Outcomes

When a write times out, you cannot know whether some replicas received the mutation. If retries must be **idempotent**, keeping the same ID and the same timestamp/value can reduce the chance of altering record order across retries. However, this is not sufficient by itself: counters, LWT, TTL, and external business side effects still require separate handling.

### 12.3. Coordinating Producers with Managed Clocks/Ordering

Some event-driven systems derive timestamps from a single authoritative source or a controlled logical-version mapping. Do this only after defining clear rules for ordering, resolution, numeric bounds, and late events. **Do not use physical timestamps to pretend a global business order exists across independent writers.**

### When Not to Do It

- Adding an arbitrary offset just to make an "update feel newer."
- Trying to force an old mutation to win with a far-future timestamp.
- Bypassing LWT design or business conflict control.
- Replacing `updated_at` or TTL with write timestamps.
- Trying to fix a missing partition key or slow query by changing timestamps.

## 13. Deletes, Tombstones, and Timestamps: The Risk of Data "Resurrection"

Deletions in Cassandra are normally represented by **tombstones**, not always immediate physical removal. Tombstones carry timestamp metadata to prevent older values from reappearing when replicas converge.

Example:

```sql
-- Write data.
UPDATE orders_by_id
USING TIMESTAMP 1760000000000100
SET state = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

-- Delete cell at a higher timestamp.
DELETE state
FROM orders_by_id
USING TIMESTAMP 1760000000000200
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

If a backfill later writes `state = 'NEW'` with timestamp `1760000000000150` (lower than the tombstone's timestamp), the old value **will not beat the deletion marker** when reconciled under proper semantics. A new mutation wishing to recreate `state` must carry an appropriate timestamp and be permitted by business rules.

**Zombie data risk:** if a tombstone is purged before a replica receives the delete and repairs are not run within the grace window, the old value on that replica can reappear. Therefore `gc_grace_seconds`, TTL, repairs, backups, and maximum replica downtime must be designed together.

Never put a far-future timestamp on `DELETE` just to "delete for sure." A tombstone far in the future can block legitimate recreations of data later on.

## 14. TTL + Timestamp: Two Clocks and Common Misconceptions

TTL and write timestamps often travel on the same mutation yet serve different purposes:

| Component | Unit | Used for |
|---|---|---|
| `USING TIMESTAMP` | Microseconds since epoch | Write conflict reconciliation |
| `USING TTL` | Seconds | Defining cell lifetime under Cassandra semantics |
| `expires_at timestamp` column | Application-written point in time | Display/business decisions; does not auto-delete the column |
| `WRITETIME(column)` | Microseconds | Inspecting cell write timestamp |
| `TTL(column)` | Remaining seconds | Inspecting remaining cell TTL when applicable |

Example:

```sql
UPDATE orders_by_id
USING TTL 120 AND TIMESTAMP 1760000000000100
SET state = 'PENDING'
WHERE order_id = 33333333-3333-3333-3333-333333333333;

SELECT state,
       WRITETIME(state) AS state_write_us,
       TTL(state) AS state_ttl_seconds
FROM orders_by_id
WHERE order_id = 33333333-3333-3333-3333-333333333333;
```

`TTL(state)` counts down over time, whereas `WRITETIME(state)` reflects the timestamp of the mutation that created the currently read cell. When TTL expires, the cell becomes expired/tombstoned under Cassandra's rules; it does not simply "roll back to the previous value" like a history stack.

**Combining very old timestamps with TTL** should be tested carefully: timestamps arbitrate against competing versions, while TTL governs storage expiration. Never assume an old timestamp shifts expiration backward into the past or vice versa without testing on your actual Cassandra version.

## 15. CQL Counters and Exceptions

Cassandra counters have different semantics from regular columns:

```sql
CREATE TABLE page_view_counters (
    page_id uuid PRIMARY KEY,
    views counter
);
```

Counters are updated via addition/subtraction rather than setting a plain value:

```sql
UPDATE page_view_counters
SET views = views + 1
WHERE page_id = 11111111-1111-1111-1111-111111111111;
```

**Do not treat counter updates like regular mutations that can take `USING TIMESTAMP` and be retried idempotently like `state = 'PAID'`.** Cassandra forbids certain timestamp/TTL options on counters and handles conflicts with dedicated semantics. Retrying an increment after a timeout can increment **twice**; design at-least-once policies, deduplication, or appropriate counting tools.

Similarly, conditional (`IF`) operations have timestamp restrictions because consensus phases follow a different mechanism. Check statement type and APIs before applying uniform write options across all tables.

## 16. Consistency Levels Do Not Decide Which Mutation Wins

Suppose RF=3 in one datacenter:

| CL | Required responding replicas (RF=3) | Decides timestamp conflicts? |
|---|---:|---|
| `ONE` / `LOCAL_ONE` | 1 | **No** |
| `QUORUM` / `LOCAL_QUORUM` | 2 | **No** |
| `ALL` | 3 | **No** |

Example:

```text
Write A: state='PAID', writetime=2000, CL=ONE
Write B: state='CANCELLED', writetime=1900, CL=ALL

When values are reconciled on the same cell:
  A has a higher timestamp than B, so A can win.
```

A higher CL does not generate a higher write timestamp; it requires more acknowledgments. Conversely, a write with a higher timestamp using a lower CL might not be visible across every replica immediately.

**`QUORUM` read + `QUORUM` write** at the same RF establishes quorum intersection, yet does not eliminate timestamp clock skew, concurrent updates, or business logic bugs. A client can observe an unexpected state even when both mutations use `LOCAL_QUORUM` if the higher timestamp came from an older operation on a fast clock.

Across two datacenters, `LOCAL_QUORUM` in `dc1` does not guarantee data has converged in `dc2`. Multi-DC coordination and timestamp sources must be designed separately.

## 17. LWT: When Conditional State Transitions Are Needed

An order typically has an invariant: only transition `NEW` to `PAID` if the state is still `NEW`. Simply using a higher timestamp is insufficient, because two clients can still act on the same stale read.

CQL supports **lightweight transactions (LWT)**:

```sql
UPDATE orders_by_id
SET state = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF state = 'NEW';
```

If the condition fails, the mutation is not applied under conditional update semantics; the client must read and handle `[applied]` or the equivalent API. LWT incurs higher consensus overhead and latency than regular writes.

**Special note:** never arbitrarily mix `USING TIMESTAMP` with LWT/conditional mutations; these statements have dedicated CQL constraints and consensus-managed timestamps. If business event auditing is needed, store versions/events separately instead of forcing a physical timestamp onto a conditional operation assuming it linearizes properly.

In the Java Driver, LWT also uses **serial consistency** (`SERIAL` or `LOCAL_SERIAL`) suited to your topology alongside regular request consistency. Serial CL is not a way to set write timestamps.

### The Condition Result Is Part of the Business API

A repository method calling `save(order)` or `update(order)` **does not generate `IF state='NEW'`**. If business logic requires rejecting overwrites once state has moved on, use a conditional statement and check the result, or use a verified persistence pattern.

## 18. Explicit Timestamps via `CqlOperations`/`CqlTemplate`

If Spring Data entity-level APIs do not provide the overload you need, use **explicit CQL** via `CqlOperations`/`CqlTemplate` or `CqlSession`. Query intent:

```sql
UPDATE orders_by_id
USING TIMESTAMP ?
SET state = ?,
    updated_at = ?
WHERE order_id = ?;
```

A Spring Data CQL DAO snippet using bind parameters:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public final class OrderCqlWriter {
    private final CqlOperations cql;

    public OrderCqlWriter(CqlOperations cql) {
        this.cql = cql;
    }

    public void updateState(
            UUID orderId, String state,
            Instant updatedAt, long timestampMicros) {

        if (orderId == null || state == null || updatedAt == null) {
            throw new IllegalArgumentException("Missing write value");
        }

        cql.execute(
            "UPDATE orders_by_id USING TIMESTAMP ? " +
            "SET state = ?, updated_at = ? WHERE order_id = ?",
            timestampMicros, state, updatedAt, orderId
        );
    }
}
```

In Spring Data Cassandra releases supporting `execute(String, Object... args)`, `CqlTemplate` can prepare/bind values. **Verify exact method signatures**, keyspace, and session configuration during implementation.

The benefit of explicit CQL is **restricting which columns are touched**, making `USING TIMESTAMP`, TTL, and conditions easy to inspect in CQL. The trade-off is managing DTOs/schema, codecs, query errors, and nulls manually compared to mapped entity APIs.

**Never concatenate timestamp values, UUIDs, or request strings directly into CQL** when bind markers are available. If table/column names are selectable, use an allowlist of query constants; bind markers are only for **values**, never identifiers.

## 19. Idempotency, Timeouts, and Concurrent Writes

In Cassandra, timeouts can occur **after some replicas already received the mutation**. This creates the "did the request succeed or not?" problem:

```text
Client sends UPDATE state='PAID' at timestamp=2000
  -> Replica R1 receives it
  -> Replica R2 is slow
  -> Client times out

Client retries:
  A. Same ID, same value, same timestamp
  B. Same ID, different value or different timestamp
  C. Generates a new ID
```

- **A** is typically easier to reason about as idempotent for simple value-setting mutations, though TTL, LWT, external side effects, and multi-table projections still require checks.
- **B** can change competition ordering or logically overwrite another mutation.
- **C** risks creating duplicate business records if the first request actually applied.

**Do not conclude "same timestamp means retry is always safe."** On multi-cell rows, differences in null/unset or TTL can still cause side effects. For counters, retrying an increment is not idempotent like setting a scalar value. For LWT, inspect apply results and uphold business preconditions.

A multi-writer system should have:

1. A stable ID per business request.
2. Documented timestamp source rules and clock-skew checks.
3. Idempotency/deduplication on retries.
4. State machines or LWT when states are mutually exclusive.
5. Audit/event logs for change history whenever business order must be proven.
6. Monitoring for timeouts/retries and clock/data-skew anomalies.

## 20. How to Investigate "Wrote New Data, Still Reading Old Data"

A layered troubleshooting table:

| Symptom | What to verify | Problem layer |
|---|---|---|
| High `updated_at` yet stale `state` | Do `WRITETIME(state)` and `WRITETIME(updated_at)` differ? | Cell-level timestamps |
| One client writes, another does not see it yet | RF/CL, replica lag, DC locality | Consistency/replication |
| Retries still fail to change `state` | Does the new mutation have a **lower** timestamp than the old cell/tombstone? | Last-write-wins |
| State reverts after backfill | Did backfill use overly high timestamps or a mismatched convention? | Migration |
| Column disappears after a few minutes | Did the cell's TTL expire? | TTL/tombstone |
| Column disappears then reappears | Repairs, tombstone/grace window, stale replica | Distributed deletion |
| Counter exceeds successful request count | Retried increments after timeouts | Non-idempotent operation |
| Slow reads despite small LIMIT | Tombstones, wide partitions, compaction | Query/data model |
| Wrong tenant/table data | Wrong CQL, partition key, or keyspace | Access pattern / authorization |
| Out-of-order updates even with QUORUM | Clock skew, concurrent writes, manual timestamps | Conflict policy |

Steps to run in a **safe environment**:

```sql
SELECT state,
       WRITETIME(state) AS state_written_us,
       updated_at,
       WRITETIME(updated_at) AS updated_written_us
FROM orders_by_id
WHERE order_id = ?;
```

Then cross-check application logs (request ID, timestamp source), driver statement options, schema/keyspace, node status, CL, and replica info. Only if CQL returns the expected writetime while the Java entity is wrong should you focus on `@Column`, converters, null handling, and row mapping.

Do not enable cluster-wide tracing or log full customer payloads on every production request just to investigate. Record minimal context, redact sensitive data, and trace selectively.

## 21. Lab: Verifying Write Timestamps Win Regardless of Request Order

Run this lab only in a **dedicated test keyspace**; never run test deletes, backfills, or high timestamps on production tables.

### 21.1. Create Keyspace and Table

```sql
CREATE KEYSPACE IF NOT EXISTS timestamp_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS timestamp_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    state text,
    total_minor bigint,
    updated_at timestamp
);
```

RF=1 suffices to demonstrate **timestamp ordering on a cell**, but **does not** prove multi-replica consistency or failover. Distributed consistency testing requires a multi-node lab with an appropriate RF.

### 21.2. Execute Two Writes in Reverse Timestamp Order

```sql
-- Write A: larger timestamp.
UPDATE timestamp_lab.orders_by_id
USING TIMESTAMP 1760000000000200
SET state = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

-- Write B: runs AFTER A, yet with a LOWER timestamp.
UPDATE timestamp_lab.orders_by_id
USING TIMESTAMP 1760000000000100
SET state = 'CANCELLED'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

SELECT state, WRITETIME(state)
FROM timestamp_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

**Expected:** `state` remains `PAID`; `WRITETIME(state)` reflects the higher timestamp `1760000000000200`. This is the core lesson: **executing B after A does not decide the winning value**.

### 21.3. Write Another Column and Inspect Both Writetimes

```sql
UPDATE timestamp_lab.orders_by_id
USING TIMESTAMP 1760000000000300
SET total_minor = 125000
WHERE order_id = 11111111-1111-1111-1111-111111111111;

SELECT state, WRITETIME(state),
       total_minor, WRITETIME(total_minor)
FROM timestamp_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expect `state` and `total_minor` to show **two different write timestamps**, because they were written by separate mutations.

### 21.4. Test a Tombstone Beating an Older Mutation

```sql
DELETE state
FROM timestamp_lab.orders_by_id
USING TIMESTAMP 1760000000000400
WHERE order_id = 11111111-1111-1111-1111-111111111111;

UPDATE timestamp_lab.orders_by_id
USING TIMESTAMP 1760000000000350
SET state = 'NEW'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

SELECT state, WRITETIME(state)
FROM timestamp_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

**Expected:** `state` does not return to `NEW`, because a mutation older than the tombstone cannot beat the delete. This experiment does not replace testing repairs and `gc_grace_seconds` on a long-lived cluster.

### 21.5. Try via Java Driver / Spring Data

1. Create a `PreparedStatement` with `USING TIMESTAMP ?` and bind a properly typed microsecond value.
2. Call mutations for the same ID with intentionally increasing and decreasing timestamps.
3. Use `WRITETIME(state)` to read raw metadata.
4. Create a Spring Data entity with `updated_at` and verify that the column's `Instant` does not automatically control the writetime.
5. If your Spring Data version supports `InsertOptions`/`UpdateOptions` timestamps, run a dedicated test and compare the actual stored microseconds.
6. Ensure you never accidentally set both `USING TIMESTAMP` in CQL and `setQueryTimestamp` on the statement at once.
7. With RF=3, test reading/writing at `ONE` and `QUORUM` to separate replica freshness from timestamp ordering.

**Never compare latency benchmarks from an RF=1 lab to multi-DC production**, because networking, replicas, compaction, and consistency substantially change costs.

## 22. Common Mistakes When Applying Timestamps and Write Options

| Mistake / Misconception | Consequence | Fix |
|---|---|---|
| Passing `toEpochMilli()` to `USING TIMESTAMP` | Timestamp is ~1,000x too far in the past | Convert to microseconds |
| Using an enormous future timestamp | Shadows subsequent valid mutations | Control clocks; bound/validate timestamp sources |
| Treating `updated_at` as writetime | Misidentifies which mutation won | Query `WRITETIME(column)` |
| Assuming the last-arriving request wins | Misunderstands LWW metadata | Inspect timestamps, concurrency, and LWT |
| Two producers with unsynchronized clocks | Older write can beat newer write | Sync clocks or use single-writer/conditional updates |
| Trying to enforce uniqueness with timestamps | Does not prevent primary-key races | Design primary keys / LWT as needed |
| Retrying `counter + 1` after timeout | Can double-count | Never treat counters as idempotent |
| Combining LWT and `USING TIMESTAMP` arbitrarily | Rejected by CQL or breaks semantics | Follow LWT API and serial CL properly |
| Writing full entity to update one cell | Can overwrite other fields and timestamps | Use column-selective updates |
| Confusing `NULL` vs `UNSET` | Unexpected tombstones or skipped columns | Verify mapper/driver write semantics |
| Treating TTL as write timestamp | Data expires unexpectedly | Separate expiration from conflict resolution |
| Deleting data with a future timestamp | Hard to recreate the cell later | Avoid arbitrary timestamps; manage tombstones |
| Raising CL alone to fix conflicts | Does not fix clock skew, LWW, or concurrent writers | Design proper business rules |
| Assuming Spring behaves identically across versions | APIs/behavior change on upgrade | Pin dependencies and test writetime |
| Skipping keyspace/partition-key checks | Reads wrong data and misdiagnoses bugs | Verify CQL and query-driven table |

## 23. Checklist for Deploying Write Timestamps to Production

1. **Is there a valid business reason?** Otherwise prefer default timestamps configured consistently by the driver/cluster.
2. **Are units kept distinct?** Write timestamps are microseconds; CQL `timestamp` columns hold business time values.
3. **Is there one standard timestamp source?** Do not let uncoordinated generators write to the same key without understanding order.
4. **Is clock skew checked?** Are NTP/monitoring and bounds against abnormal future timestamps active?
5. **Which columns does the update touch?** Avoid accidentally saving the whole entity and changing writetimes on unrelated fields.
6. **Are null/unset semantics clear?** Test tombstones and converter behavior across versions.
7. **Is TTL used?** Test interactions with timestamps, expiration, repairs, and older data.
8. **Can deletes beat backfills?** Check tombstones and cleanup/repair policies.
9. **Are retries idempotent?** Keep primary keys/values/timestamps stable when appropriate; never blindly retry counters/LWT.
10. **Are there business races?** Use LWT/conditional updates or a dedicated state manager when required.
11. **Are CQL and Java Driver consistent?** Avoid mixing `USING TIMESTAMP` with statement query timestamp options.
12. **Is the Spring Data version verified?** Check `InsertOptions`, `UpdateOptions`, and actual overloads.
13. **Are consistency/RF appropriate?** CL picks replica thresholds, not timestamp conflict winners.
14. **Does the partition key match the access pattern?** Never use timestamps to patch a query missing a partition key.
15. **Is observability in place?** Monitor latency, tombstones, retries, clock skew, and write conflicts.
16. **Are there integration tests?** Verify `WRITETIME` after mutations, not just Java entity comparisons.
17. **Is sensitive data protected?** Debugging/tracing must not log full payloads or secrets.
18. **Are rollbacks/migrations planned?** Never push future timestamps onto production data just to force overwrites.

**Conclusion:** `USING TIMESTAMP` is a powerful CQL tool for specifying a **mutation's write timestamp**, helping control cell reconciliation order during conflicts, especially in backfills and certain idempotency workflows. Spring Data Cassandra exposes write APIs via **repositories, `CassandraTemplate`/`CassandraOperations`**, and version-appropriate write options, while the Java Driver lets you set timestamps at the statement level. However, **a write timestamp is not the `updated_at` column, does not change the partition key, does not raise the consistency level, and does not guarantee business ordering among concurrent writers**. Prefer explicit write rules, verify with `WRITETIME`, and use LWT or domain coordination whenever correctness demands conditional state transitions.

## References

- [Apache Cassandra — CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT`, `UPDATE`, `DELETE`, `USING TIMESTAMP`, TTL, and conditional statements.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys, clustering columns, denormalization, and query paths.
- [Apache Cassandra Java Driver — Request Options](https://apache.github.io/cassandra-java-driver/4.18.1/core/statements/): statement-level options, timestamps, consistency, and paging.
- [Apache Cassandra Java Driver — Timestamp Generator](https://apache.github.io/cassandra-java-driver/4.18.1/core/query_timestamps/): client-side timestamps, generators, and clock limitations.
- [Spring Data Cassandra — Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `CassandraTemplate`, insert/update, and options.
- [Spring Data Cassandra — WriteOptions API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/WriteOptions.html): write options supported in current releases.
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlTemplate`/`CqlOperations` and CQL binding.
