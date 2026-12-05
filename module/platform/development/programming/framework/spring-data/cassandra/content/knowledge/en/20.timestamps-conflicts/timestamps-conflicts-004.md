# Time Units and the Risk of Confusing Milliseconds with Microseconds

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **business point-in-time values stored in a CQL `timestamp` column** from **a mutation's write timestamp** used by Cassandra to resolve conflicts.
- Remember accurately: CQL `timestamp` represents points in time at **millisecond (ms)** resolution; `USING TIMESTAMP` and `WRITETIME(column)` use **microseconds (µs)**; Java's `Instant` has a nanosecond (`ns`) field, though actual precision depends on the source and storage type.
- Read an epoch number and identify whether it is in seconds, milliseconds, microseconds, or nanoseconds; spot errors caused by multiplying or dividing by the wrong `1,000` or `1,000,000` factor.
- Write epoch milliseconds <-> microseconds <-> `Instant` conversions in Java with overflow checks and proper handling for **pre-1970** instants.
- Use `USING TIMESTAMP`, `WRITETIME`, prepared statements, and `CqlSession` with the right semantics, without confusing them with entity `createdAt`/`updatedAt` properties.
- Explain **per-cell last-write-wins (LWW)**, the impact of clock skew, retries, client-supplied timestamps, tombstones, and out-of-order events.
- Know when `IF NOT EXISTS`, `IF ...`, and business versioning/coordination mechanisms are needed instead of trying to build an optimistic locking system out of write timestamps.
- Design tests, metrics, and checklists to avoid writing "1970" dates, far-future times, or mutations whose write timestamps overshadow valid writes.
- Combine timestamp knowledge with **Spring Data Cassandra**, entity mapping, `CassandraTemplate`, repositories, CQL, partition keys, paging, and distributed cluster operations.

This lesson belongs to the **Timestamps and Conflicts** chapter of **SPRING_DATA_CASSANDRA**. The module covers accessing Apache Cassandra with Spring Data Cassandra using entity mapping, repositories, `CassandraTemplate`, and CQL queries, as well as query-driven table design, partition keys, consistency, paging, and performance control. Because Cassandra distributes data across replicas and resolves conflicts per cell, **using the right time units is a data-correctness requirement**, not just a date/time formatting issue.

> **Quick note:** CQL `timestamp`: **milliseconds** since Unix epoch. `USING TIMESTAMP` / `WRITETIME`: **microseconds** since Unix epoch. `Instant.getNano()`: the nanosecond fraction within the second, **not** total nanoseconds since epoch. `System.nanoTime()`: an elapsed-time clock, **never use it as a Unix timestamp**.

## 1. Why Does Cassandra Have Multiple Kinds of "Timestamp"?

Consider an order application with two events:

1. A customer places an order at 10:00:00.123 UTC.
2. The system records the `PAID` status a few seconds later.

A simple table:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    created_at timestamp,
    status text,
    revision bigint
);
~~~

There are at least two time concepts here:

| Concept | Role | Unit / Type |
| --- | --- | --- |
| `created_at` in a row | Business data: when the order was created | CQL `timestamp`, millisecond resolution |
| Write timestamp of cell `status` | Metadata helping Cassandra pick which value wins when mutations compete | 64-bit integer, microseconds |
| Java `Instant` | Represents an instant in the application | Seconds since epoch + nanosecond fraction |
| Time client receives response | Observing latency and SLAs | Application clock/metrics, not cell metadata |
| Business `revision` | Application-defined version number | Integer; Cassandra does not automatically favor larger values |

If the application sends:

~~~sql
INSERT INTO orders_by_id (order_id, created_at, status, revision)
VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25T10:00:00.123Z',
    'CREATED',
    1
);
~~~

then `created_at` is **the time of an event**, not necessarily the write timestamp the server uses for the entire mutation. Cassandra assigns its own write timestamp, typically via the driver/server default timestamp mechanism, or uses an explicit write timestamp from the request.

The question "what is the `created_at` column currently set to?" is different from "what conflict-resolution timestamp was the `status` cell written with?" They can differ in **meaning**, **unit**, and **numeric value**.

### 1.1. The Two-Layer Model

~~~mermaid
flowchart TD
    A["Java Instant - seconds + nanos"] --> B["CQL timestamp: created_at"]
    B --> C["Stored instant value: milliseconds"]
    D["INSERT/UPDATE mutation"] --> E["Write timestamp: microseconds"]
    E --> F["Per-cell last-write-wins"]
    F --> G["Status value observed on read"]
    C --> H["SELECT created_at"]
    G --> I["SELECT status, WRITETIME(status)"]
~~~

Do not use an ambiguous variable named `timestamp` for both layers. Use clearer names:

- `createdAt`: `Instant` / business point in time of the order.
- `createdAtEpochMillis`: milliseconds since epoch.
- `mutationTimestampMicros`: microseconds passed to `USING TIMESTAMP`.
- `statusWriteTimeMicros`: metadata read from `WRITETIME(status)`.
- `businessRevision`: business version independent of clocks.

## 2. Time Unit Conversion Table

A **Unix epoch timestamp** normally counts time since `1970-01-01T00:00:00Z`. The word "timestamp" **does not specify the unit** unless an API contract states it.

| Unit | Symbol | Units per second | Common occurrences |
| --- | --- | ---: | --- |
| Second | s | 1 | `Instant.getEpochSecond()`, epoch seconds in some APIs |
| Millisecond | ms | 1,000 | CQL `timestamp`, `System.currentTimeMillis()` |
| Microsecond | µs/us | 1,000,000 | Cassandra `USING TIMESTAMP`, `WRITETIME` |
| Nanosecond | ns | 1,000,000,000 | Nanosecond part of `Instant`, CQL `time` |

Basic formulas for non-negative instants:

~~~text
epochMillis = epochSeconds * 1_000
epochMicros = epochMillis * 1_000
epochNanos  = epochMicros * 1_000

epochMicros = epochSeconds * 1_000_000
epochNanos  = epochSeconds * 1_000_000_000
~~~

**Warning:** For **pre-epoch** instants, Java's integer division truncates toward zero and can cause off-by-one boundary bugs. When extracting seconds/millis from negative microseconds, use `Math.floorDiv` / `Math.floorMod` or appropriate `Instant` APIs instead of string slicing or naive division of negative numbers.

### 2.1. One Instant, Four Numeric Forms

Pick a fixed instant for easy inspection:

~~~text
2023-11-14T22:13:20.123Z

epoch seconds (whole):        1_700_000_000
epoch milliseconds:           1_700_000_000_123
epoch microseconds:           1_700_000_000_123_000
epoch nanoseconds:            1_700_000_000_123_000_000
~~~

The same instant differs dramatically in **order of magnitude**:

- 10 digits usually suggest recent epoch seconds.
- 13 digits usually suggest milliseconds.
- 16 digits usually suggest microseconds.
- 19 digits usually suggest nanoseconds.

This is only a **debugging heuristic**, not a validation standard: pre-epoch dates, historical data, or distant years change the digit count. The API/schema contract must state the unit explicitly.

### 2.2. Same Numeric Value, Wrong Unit Interpretation

If an API sends `1_700_000_000_123` and you treat it as **milliseconds**, it corresponds to 2023 in the example. If you accidentally pass it directly as **microseconds** to `USING TIMESTAMP`, it represents a time only ~19.7 days after the epoch — in **January 1970**.

Conversely, if you read `1_700_000_000_123_000` microseconds from `WRITETIME` and treat it as milliseconds in `Instant.ofEpochMilli(...)`, you describe a date far in the future, even exceeding the range of many systems.

Two common bugs:

~~~java
// WRONG: milliseconds passed directly to USING TIMESTAMP (expects µs).
long writeTimestampWrong = System.currentTimeMillis();

// WRONG: WRITETIME value (µs) interpreted as milliseconds.
Instant displayedWrong = Instant.ofEpochMilli(writeTimeMicros);
~~~

Consequences can include:

- A mutation unintentionally carries a very old timestamp and **fails to beat** an existing cell.
- A mutation unintentionally carries a far-future timestamp and **overshadows** many subsequent valid updates.
- Data displays in 1970 or at nonsensical dates.
- Mappers or serializers throw exceptions because the time value is out of supported range.
- Retries or replays alter state in the wrong timestamp order, very hard to trace if you only inspect `updated_at`.

## 3. CQL `timestamp`: Point-in-Time Data at Millisecond Resolution

The CQL `timestamp` type stores an **absolute point in time**, in milliseconds since the Unix epoch. It can be represented as an ISO date-time string with timezone or via the driver using `Instant` / compatible Java types.

~~~sql
CREATE TABLE events_by_id (
    event_id uuid PRIMARY KEY,
    occurred_at timestamp,
    recorded_at timestamp,
    description text
);
~~~

Example:

~~~sql
INSERT INTO events_by_id (
    event_id, occurred_at, recorded_at, description
)
VALUES (
    22222222-2222-4222-8222-222222222222,
    '2026-11-25T10:00:00.123Z',
    '2026-11-25T10:00:01.456Z',
    'OrderCreated'
);
~~~

Both `occurred_at` and `recorded_at` are CQL `timestamp` columns. They differ in business semantics: when the event happened versus when the system recorded it.

### 3.1. CQL `timestamp` Does Not Store Timezone Metadata Per Cell

A UTC instant can be formatted in a local time zone:

~~~text
2026-11-25T10:00:00.123Z
2026-11-25T17:00:00.123+07:00
~~~

Both strings describe the **exact same instant**, not two events seven hours apart. Cassandra stores the epoch milliseconds value, not `"Asia/Ho_Chi_Minh"` as an independent part of the `timestamp` type.

Safe practices:

- Inside the application, use `Instant` for absolute points in time.
- In APIs, use ISO-8601/RFC 3339 with `Z` or an explicit offset.
- If business logic needs the original timezone of a scheduled appointment, store the **zone ID** separately (e.g., `Asia/Ho_Chi_Minh`) alongside the instant/local time per your model.
- Do not parse `"2026-11-25 10:00"` into an `Instant` without knowing its timezone.
- Avoid conflating business event time with the time a row was written into Cassandra.

### 3.2. Java `Instant` Has Nanoseconds; CQL `timestamp` Stores Milliseconds

~~~java
import java.time.Instant;

Instant input = Instant.parse("2026-11-25T10:00:00.123456789Z");
long epochMillis = input.toEpochMilli();

System.out.println(epochMillis);
// Corresponding milliseconds value; sub-millisecond micros/nanos are lost.
~~~

When `input` is stored into a CQL `timestamp`, do not expect reading it back to preserve the exact `123456789` nanoseconds. Cassandra's type stores **millisecond** resolution, so sub-millisecond fractions have nowhere to live in a `timestamp` column.

Round-trip example:

~~~text
Java input:    10:00:00.123456789Z
CQL timestamp: 10:00:00.123Z
Java readback: 10:00:00.123Z
~~~

This is type-level precision truncation, not a distributed bug or race condition.

**Note:** `Instant` can represent nanoseconds, yet a machine clock or event source may only be accurate to milliseconds/microseconds. Type resolution does not equal physical source accuracy.

### 3.3. Other Time Types Not to Confuse

| Cassandra / Java type | Represents | Unit or property |
| --- | --- | --- |
| CQL `timestamp` | Absolute instant | Epoch milliseconds |
| CQL `date` | Calendar date | Contains no time of day |
| CQL `time` | Time of day | Nanoseconds since midnight, **not** an epoch timestamp |
| CQL `timeuuid` | Time-based UUID | Contains UUID v1 timestamp and ordering, not `long` milliseconds |
| CQL `duration` | Time span | Months, days, nanoseconds; not an epoch instant |
| Java `Instant` | Absolute instant | Epoch seconds + nanoseconds |
| Java `LocalDateTime` | Date/time **without zone** | Insufficient to determine an epoch instant |
| Java `System.nanoTime()` | Elapsed time measurement | No guaranteed Unix epoch origin |

If the system logs microseconds while the API calls the field `timestampMillis`, another developer will easily misconvert it later. Naming variables with **units and semantics** is the cheapest bug prevention.

## 4. Cassandra Write Timestamps: Microseconds on Mutations

Cassandra uses **write timestamps** to resolve conflicts among regular mutations. A write timestamp is metadata attached to a cell/write at **microsecond** resolution since epoch.

Unlike a `created_at timestamp` column:

~~~text
created_at
  = a business value stored in the cell, ms resolution

write timestamp of created_at
  = mutation time/priority for that cell, µs unit
~~~

Cassandra has a default timestamp mechanism when a statement omits one, and the Java Driver can participate in generating/sending timestamps depending on configuration. When using `USING TIMESTAMP` or an explicit driver timestamp, **the application directly influences conflict resolution**.

### 4.1. `USING TIMESTAMP` Takes Microseconds

Simple example:

~~~sql
CREATE TABLE IF NOT EXISTS timestamp_lab (
    id uuid PRIMARY KEY,
    observed_at timestamp,
    state text,
    revision bigint
);
~~~

Writing with an explicit timestamp:

~~~sql
INSERT INTO timestamp_lab (
    id, observed_at, state, revision
)
VALUES (
    33333333-3333-4333-8333-333333333333,
    '2023-11-14T22:13:20.123Z',
    'CREATED',
    1
)
USING TIMESTAMP 1700000000123000;
~~~

`1700000000123000` is **microseconds**, not milliseconds. `observed_at` remains a CQL `timestamp` storing milliseconds; `USING TIMESTAMP` sets the write timestamp for the cells written by this mutation.

In the example, both values represent the same instant for easy comparison. In production, they **do not have to match**: a device event might occur at T0 and be written at T0+10 minutes, or an old event might be replayed today while intentionally preserving its original write timestamp.

### 4.2. CQL `UPDATE` and `DELETE` Also Have Mutation Timestamps

~~~sql
UPDATE timestamp_lab
USING TIMESTAMP 1700000001123000
SET state = 'PAID', revision = 2
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

The `state` and `revision` columns are updated with the specified write timestamp. If a subsequent statement uses the same primary key with a **smaller** timestamp, invoking it later on the client clock does not ensure the new cell wins.

For `DELETE`, Cassandra needs a tombstone with a timestamp to prevent replicas from resurrecting old data. Tombstone timestamps are central to conflict resolution; do not alter them arbitrarily during cleanup or replay.

### 4.3. You Do Not Control the Write Timestamp via a Column Value

This is a misconception:

~~~sql
-- This only updates the business value of observed_at;
-- it does NOT set the write timestamp of state to that value.
UPDATE timestamp_lab
SET observed_at = '2023-11-14T22:13:20.123Z',
    state = 'PAID'
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

`observed_at` can be very old while Cassandra still assigns a write timestamp from the active mechanism. Reads can return **a 2023 business time with a 2026 write timestamp** — completely normal when ingesting historical data.

Conversely, `USING TIMESTAMP` does not alter the stored `observed_at` content unless that column is part of the mutation.

### 4.4. Write Timestamps Apply Per Cell, Not as a Row Version by Default

~~~text
Mutation A (µs = 1_700_000_000_000_000)
  state = 'CREATED'
  revision = 1

Mutation B (µs = 1_700_000_000_500_000)
  state = 'PAID'

Mutation C (µs = 1_700_000_000_800_000)
  revision = 3
~~~

When read, a row can show `state='PAID'` and `revision=3`, because those two values won by write timestamp in **two different cells**. Cassandra does not check whether the two fields belong to the same business revision or were written in a single whole-row transaction.

This is especially important when two workers perform **partial updates**, or when saving a full entity via a repository accidentally rewrites a stale field.

## 5. `WRITETIME(column)` Returns Microsecond Metadata

CQL lets you inspect a cell's write timestamp with `WRITETIME` (for supported column types/versions):

~~~sql
SELECT
    id,
    observed_at,
    state,
    WRITETIME(state) AS state_write_us,
    WRITETIME(observed_at) AS observed_write_us
FROM timestamp_lab
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

Note the three outputs:

1. `observed_at` returns a CQL `timestamp`, i.e., **the business instant in ms**.
2. `state_write_us` returns the write timestamp of the `state` cell, i.e., **epoch microseconds**.
3. `observed_write_us` returns the write timestamp of the `observed_at` cell; it does not have to equal `state_write_us` if the two cells were written in separate mutations.

### 5.1. Do Not Use `WRITETIME` on Primary Keys Like Regular Columns

`WRITETIME(state)` is valid because `state` is a regular data column. `WRITETIME` has restrictions on primary keys and certain column/collection/counter types depending on version; do not assume every expression exposes a readable write timestamp with the same syntax.

If a row has no value in the selected cell or the cell was deleted, `WRITETIME` may return `null` where applicable. When reading via Java Driver, check `row.isNull("state_write_us")` before calling `getLong`.

### 5.2. Reading Both Kinds of Timestamps in Java Driver

~~~java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

Row row = session.execute(
    "SELECT observed_at, state, " +
    "WRITETIME(state) AS state_write_us " +
    "FROM timestamp_lab " +
    "WHERE id = 33333333-3333-4333-8333-333333333333"
).one();

if (row != null) {
    Instant observed = row.getInstant("observed_at");

    if (!row.isNull("state_write_us")) {
        long writeMicros = row.getLong("state_write_us");
        Instant writeInstant = TimestampUnits.epochMicrosToInstant(writeMicros);

        System.out.println("Business time: " + observed);
        System.out.println("Cell write time: " + writeInstant);
    }
}
~~~

`epochMicrosToInstant` is a custom helper defined in Section 7, not a built-in Java Driver method. Converting µs to `Instant` is only for display/comparison and does not change Cassandra's write metadata.

### 5.3. A Debugging Trap

An engineer might see:

~~~text
observed_at:     2023-11-14T22:13:20.123Z
state_write_us:  1795580000123456
~~~

and conclude "Cassandra wrote the wrong time" because the two values do not match. Yet `observed_at` is **data**, while `state_write_us` is **write metadata**. If a row is replayed years later, the difference is expected.

To compare them, convert `state_write_us` to ISO-8601 using a unit-accurate helper; never feed that 16-digit number into a formatter expecting epoch milliseconds.

## 6. Last-Write-Wins and the Risk of Wrong Units

Cassandra resolves competing regular mutations on the same cell by **write timestamp**. Between two mutations with different timestamps, the higher timestamp wins. This is **last-write-wins by write timestamp**, not "whichever response returned last" or "higher business revision."

### 6.1. Simple Example

~~~text
Cell state, same primary key

T1 = 1_700_000_000_123_000 µs: state = 'PAID'
T2 = 1_700_000_000_124_000 µs: state = 'CANCELLED'

T2 > T1 so mutation T2's value wins.
~~~

If the request producing T2 was sent **before** T1's request yet its response arrived **after**, response order does not alter timestamp comparison.

### 6.2. Bug: Passing Milliseconds into `USING TIMESTAMP`

Suppose the cell currently has write timestamp:

~~~text
state = 'PAID'
writetime(state) = 1_700_000_000_123_000 µs
~~~

The application runs:

~~~sql
-- WRONG UNIT: this value is milliseconds, not microseconds.
UPDATE timestamp_lab
USING TIMESTAMP 1700000000123
SET state = 'CANCELLED'
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

The 13-digit value is a thousand times smaller than the existing 16-digit timestamp. The `CANCELLED` mutation **fails to beat** `PAID`, even though the statement succeeds normally via CQL.

A test that only checks "execute did not throw an exception" misses this bug. You must **read back the data and `WRITETIME`** on a fixture row with a known timestamp to verify it.

### 6.3. Bug: Passing Nanoseconds into Microseconds

Another mistake:

~~~java
Instant now = Instant.now();

// WRONG: this is close to epoch nanoseconds, not epoch microseconds.
// The value can be huge, creating a future write timestamp.
long wrong = now.getEpochSecond() * 1_000_000_000L + now.getNano();
~~~

If `wrong` is passed to `USING TIMESTAMP`, Cassandra treats nanoseconds as microseconds, making the write timestamp roughly 1,000x larger than current time. That mutation can **shadow** normal updates for a very long time.

Therefore, if you discover cells with absurd future write timestamps:

1. Stop the offending writer.
2. Check units at ingress, mappers, prepared statements, and timestamp generator configuration.
3. Read `WRITETIME` to identify affected cells/partitions.
4. Plan a controlled remediation accounting for your Cassandra version, tombstones/TTL, and conflict resolution; do not simply run a current-time `UPDATE` expecting it to beat a future timestamp.
5. Test the remediation procedure on staging and monitor replication/repair/compaction.
6. Prevent recurrence with clear unit contracts, validation, and tests.

### 6.4. Equal Timestamps Do Not Mean "Request Order" Either

When two mutations share the same write timestamp, Cassandra uses deterministic tie-breaking rules covering tombstones and cell values per specific semantics. **Do not rely on equal timestamps to express business ordering.**

If two commands with different values write within the same microsecond, business logic must not assume "the second call wins." Choose proper consensus/CAS or a single-writer-per-key pattern when strict business ordering is required.

## 7. Safe Conversions Between `Instant`, Milliseconds, and Microseconds

### 7.1. `Instant` -> Epoch Milliseconds

~~~java
import java.time.Instant;

Instant instant = Instant.parse("2023-11-14T22:13:20.123Z");
long millis = instant.toEpochMilli();

// millis = 1700000000123L
~~~

`Instant.toEpochMilli()` returns a `long`. If `Instant` has sub-millisecond precision, that fraction is truncated. For extreme dates outside `long` milliseconds range, the API throws an exception; never swallow overflow and use corrupted data.

### 7.2. `Instant` -> Epoch Microseconds Without Going Through Milliseconds

When the source `Instant` has microsecond precision that must be preserved:

~~~java
import java.time.Instant;

public final class TimestampUnits {

    private TimestampUnits() {
    }

    public static long toEpochMicros(Instant instant) {
        long secondsPart = Math.multiplyExact(
            instant.getEpochSecond(), 1_000_000L);

        long microsWithinSecond = instant.getNano() / 1_000L;

        return Math.addExact(secondsPart, microsWithinSecond);
    }
}
~~~

Explanation:

- `getEpochSecond()` is **whole seconds** since epoch.
- `getNano()` is **nanoseconds within the current second**, in `0..999_999_999`.
- Dividing by `1_000` converts nanoseconds into microseconds within the second.
- `Math.multiplyExact` / `Math.addExact` prevent silent `long` overflow.
- Sub-microsecond fractions are dropped, as write timestamps require µs.

**Never write:** `instant.getEpochSecond() * 1_000_000 + instant.getNano()`, because the second term is still nanoseconds, mixing units.

### 7.3. Epoch Microseconds -> `Instant`

Add the following method to `TimestampUnits` from Section 7.2:

~~~java
import java.time.Instant;

public static Instant epochMicrosToInstant(long micros) {
    long seconds = Math.floorDiv(micros, 1_000_000L);
    long microsRemainder = Math.floorMod(micros, 1_000_000L);

    return Instant.ofEpochSecond(
        seconds,
        microsRemainder * 1_000L
    );
}
~~~

Using `floorDiv`/`floorMod` handles pre-epoch times mathematically correctly:

~~~text
micros = -1

seconds = -1
remainderMicros = 999_999

Instant = 1969-12-31T23:59:59.999999Z
~~~

Using `micros / 1_000_000` and `micros % 1_000_000` without negative handling causes boundary bugs.

### 7.4. Milliseconds -> Microseconds

~~~java
long epochMillis = 1_700_000_000_123L;
long epochMicros = Math.multiplyExact(epochMillis, 1_000L);

// 1_700_000_000_123_000 µs
~~~

Note that you **cannot recover** previously lost microseconds if you only started with milliseconds. `millis * 1000` only produces microsecond timestamps **that are multiples of 1,000**.

### 7.5. Microseconds -> Milliseconds Loses Sub-Millisecond Precision

~~~java
long epochMicros = 1_700_000_000_123_456L;
long epochMillis = Math.floorDiv(epochMicros, 1_000L);

// 1_700_000_000_123 ms
~~~

The trailing `456µs` is lost in milliseconds. For analytics this may be acceptable, but if comparing write timestamps to order mutations within the same millisecond, you **must not** keep only milliseconds.

### 7.6. Invariant Check

For an `Instant` with microsecond precision:

~~~java
Instant original = Instant.parse("2023-11-14T22:13:20.123456Z");

long us = TimestampUnits.toEpochMicros(original);
Instant roundTrip = TimestampUnits.epochMicrosToInstant(us);

if (!roundTrip.equals(original)) {
    throw new IllegalStateException("Time conversion mismatch");
}
~~~

If the source contains nanoseconds not divisible by 1,000, round-tripping through microseconds cannot retain sub-microsecond nanoseconds; tests must compare to **microsecond** resolution rather than expecting exact equality beyond that resolution.

## 8. Using Prepared Statements to Pass Properly Typed Write Timestamps

CQL `USING TIMESTAMP` takes an integer microsecond value; you can bind it with a marker:

~~~java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class ExplicitTimestampWriter {

    private final CqlSession session;
    private final PreparedStatement setState;

    public ExplicitTimestampWriter(CqlSession session) {
        this.session = session;

        this.setState = session.prepare(
            "UPDATE timestamp_lab " +
            "USING TIMESTAMP ? " +
            "SET state = ? " +
            "WHERE id = ?"
        );
    }

    public void update(
            UUID id,
            String state,
            Instant writeInstant) {

        long micros = TimestampUnits.toEpochMicros(writeInstant);

        BoundStatement bound = setState.bind(micros, state, id);
        session.execute(bound);
    }
}
~~~

Here `writeInstant` is a **write-timestamp decision**, not merely display metadata. This method should only be exposed to controlled ingestion/replay paths, never allowing HTTP clients to send arbitrary past/future timestamps to overwrite other state.

If there is no specific need, **do not manually set `USING TIMESTAMP`**. Rely on the driver/server timestamp generator suited to your architecture to reduce the risk of application-induced timestamp bugs.

### 8.1. Do Not Pass an ISO String to `USING TIMESTAMP`

~~~sql
-- Wrong idea: USING TIMESTAMP requires epoch microseconds,
-- not a timezone-aware CQL timestamp literal.
UPDATE timestamp_lab
USING TIMESTAMP '2023-11-14T22:13:20.123Z'
SET state = 'PAID'
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

To specify a write time from ISO-8601, parse it into `Instant` and **convert to epoch microseconds**, or use a clearly configured client-side timestamp mechanism. Never confuse `USING TIMESTAMP` syntax with a CQL `timestamp` column value.

### 8.2. `long` Variables Must Carry Units in Names and Contracts

~~~java
// Poor:
void save(UUID id, String state, long timestamp);

// Better:
void saveWithWriteTimestampMicros(
    UUID id, String state, long writeTimestampMicros);
~~~

Across multiple layers (HTTP -> Service -> Repository -> Driver), unit mistakes slip through interfaces undetected by the compiler because both milliseconds and microseconds are `long`.

A stronger safeguard is wrapper types:

~~~java
public record EpochMicros(long value) {
    public static EpochMicros from(Instant instant) {
        return new EpochMicros(TimestampUnits.toEpochMicros(instant));
    }
}

public record EpochMillis(long value) {
    public static EpochMillis from(Instant instant) {
        return new EpochMillis(instant.toEpochMilli());
    }
}
~~~

The adapter passes `EpochMicros.value()` to `USING TIMESTAMP`, while API DTOs use `EpochMillis` if the API contract truly sends milliseconds. Using wrappers makes "passing micros where millis are expected" catchable by the type system.

## 9. Spring Data Cassandra: Entity Timestamps Are Not Write Timestamps

Spring Data Cassandra maps between Java entities and CQL rows via mapping metadata. Example:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("created_at")
    private Instant createdAt;

    @Column("updated_at")
    private Instant updatedAt;

    @Column("status")
    private String status;

    @Column("revision")
    private Long revision;

    public OrderById() {
    }

    // Constructor, getters, and setters...
}
~~~

CQL:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    created_at timestamp,
    updated_at timestamp,
    status text,
    revision bigint
);
~~~

`createdAt` and `updatedAt` are **business properties** on the Java entity. When written to `timestamp` columns, Cassandra stores them at millisecond resolution. They **do not determine** the write timestamp Cassandra uses for an `INSERT` or `UPDATE`.

### 9.1. `Repository.save` Is Not Time-Based Optimistic Locking

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

Service:

~~~java
OrderById order = repository.findById(orderId).orElseThrow();
order.setUpdatedAt(Instant.now());
order.setStatus("PAID");

repository.save(order);
~~~

This snippet illustrates saving an entity; it does **not** guarantee that:

- Cassandra updates only `updated_at` and `status`.
- `updated_at` equals the write timestamp of the `status` cell.
- No other client updated the row between `findById` and `save`.
- A newer `updatedAt` guarantees the mutation wins in business order.
- The row is locked like a JPA managed entity.

Spring Data Cassandra has no Hibernate-style persistence context or dirty checking. Unconditional CQL mutations normally have **upsert** semantics, and conflicts are decided by per-cell write timestamps. If business logic must accept only higher revisions, implement an actual conditional check.

### 9.2. What Are Auditing Timestamps For?

Spring Data Cassandra supports auditing annotations such as `@CreatedDate` and `@LastModifiedDate` when configured. Conceptual example:

~~~java
import java.time.Instant;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

@CreatedDate
@Column("created_at")
private Instant createdAt;

@LastModifiedDate
@Column("updated_at")
private Instant updatedAt;
~~~

Auditing helps record **entity-level** creation/modification times, but:

1. It must be enabled/configured for your Spring Data version.
2. `timestamp` columns still store milliseconds.
3. Auditing values are not `WRITETIME` metadata.
4. Writes from `cqlsh`, plain Java Driver, or another service bypass Spring Data auditing.
5. Auditing does not replace LWT, versioning, or authorization when multiple writers exist.

Never treat `updated_at` as definitive proof of which mutation won on replicas when multiple write paths exist.

### 9.3. `CassandraTemplate` with a Single-Column `UPDATE`

If you only want to change `status`, an adapter can use explicit CQL instead of constructing a partial entity with ID + status and calling `save`:

~~~java
PreparedStatement prepared = session.prepare(
    "UPDATE orders_by_id SET status = ? WHERE order_id = ?"
);

session.execute(prepared.bind("PAID", orderId));
~~~

Keeping the mutation scope small avoids accidentally rewriting stale `created_at` or `revision` fields. Even so, the statement above is still an **unconditional upsert**. When business rules require transitioning from `CREATED` to `PAID`, use CAS/LWT or coordinate writers appropriately.

### 9.4. Do Not Use `Instant` as a Cluster-Wide Sort Column Without Schema Support

For instance, `orders_by_id` with `order_id` as the partition key does not naturally support:

~~~sql
-- Not an efficient/valid query just because updated_at is a timestamp:
SELECT * FROM orders_by_id
ORDER BY updated_at DESC;
~~~

To display the latest orders per customer, design a query-specific table like `orders_by_customer_month` with partition key `(customer_id, month_bucket)` and time clustering columns. Cassandra does not turn `updated_at` into a global index/sort merely because the Java property is an `Instant`.

## 10. System Clocks, NTP, and Timestamp Generators

### 10.1. Whose "Current Time"?

In a distributed environment, a mutation can be sent by:

- API service A running in pod 1.
- Worker B running on another host.
- A historical event replay job.
- An admin tool executing CQL.
- An application running in another datacenter.

Each client or node can have clock skew, especially if NTP is out of sync, a VM pauses, or a container host experiences time drift.

~~~mermaid
sequenceDiagram
    participant A as Writer A (fast clock)
    participant B as Writer B (slow clock)
    participant C as Cassandra

    A->>C: state=PAID, writeTs=1005000µs
    B->>C: state=SHIPPED, writeTs=1001000µs
    Note over C: PAID has larger timestamp even though SHIPPED was sent later
    C-->>B: Mutation accepted
~~~

On read, `state` can still be `PAID` because `SHIPPED` had a lower write timestamp. Cassandra does not know that `SHIPPED` comes after `PAID` in the workflow.

### 10.2. Client-Side Timestamp Generation

The Java Driver can generate request timestamps according to configuration, using a timestamp generator to avoid duplicate or backward timestamps within **the same process**. Yet even a monotonic generator on one client does **not** guarantee system-wide monotonicity across multiple writers, restarts, multiple DCs, or clock failures.

With Cassandra, accurate system clock synchronization remains vital. You should:

- Synchronize NTP/chrony across nodes and client hosts per your infrastructure standards.
- Monitor clock offsets, clock steps/adjustments, and time-sync incidents.
- Avoid letting multiple writers assign timestamps using conflicting conventions.
- Define a clock-independent business ordering policy whenever truly required.
- Remember that `System.nanoTime()` measures elapsed time with no epoch origin; **never** pass it to `USING TIMESTAMP`.

### 10.3. LWW Is Not "Newest Event Wins"

An event generated at T0 that arrives at a service two minutes later may be written with write timestamp **T0+2 minutes** if current time is used. If that event is actually stale, it can still beat a newer value in the same cell.

Conversely, replaying with the original timestamp T0 can lose to newer mutations — yet relying solely on origin timestamps is not a general ordering solution when sources have clock skew or multiple devices write concurrently.

A sound model distinguishes:

- `eventTime`: when the device/source recorded the event occurring.
- `ingestTime`: when the service received the event.
- `writeTimestampMicros`: used by Cassandra during reconciliation.
- `revision` or `sequenceNumber`: business ordering generated by an authoritative source.
- `processedAt`: when the worker executed; not necessarily the event time.

With multiple sources, establish **which source owns ordering authority** and how late events are handled.

## 11. TTL, Tombstones, and Future-Timestamp Risks

### 11.1. TTL Uses Seconds, Not Microseconds

Cassandra supports `TTL` for expiring data:

~~~sql
INSERT INTO draft_orders_by_id (
    draft_id, status
)
VALUES (
    44444444-4444-4444-8444-444444444444,
    'DRAFT'
)
USING TTL 3600;
~~~

Assume `draft_orders_by_id` has primary key `draft_id` and `status text`. `3600` is **seconds** (one hour). Do not pass `3_600_000` (milliseconds in an hour); if accepted within version limits, the data will live far longer than intended.

| CQL / API | Unit | Example |
| --- | --- | --- |
| `USING TTL 3600` | Seconds | Expires after a one-hour lifetime |
| `TTL(status)` | Remaining seconds | Not an absolute epoch timestamp |
| `USING TIMESTAMP 1700000000123000` | Epoch microseconds | Write conflict metadata |
| `WRITETIME(status)` | Epoch microseconds | Cell write metadata |
| `created_at timestamp` | Epoch milliseconds | Point-in-time value |

`TTL` and write timestamps can be combined in supported CQL statements, but they are **two separate policies**. TTL expiration depends on Cassandra's storage handling and actual write time; do not assume an old `USING TIMESTAMP` always makes TTL expire retroactively from a past year as you might intuitively guess.

### 11.2. Retries Can Refresh Expiration

Suppose an API writes `USING TTL 3600` at 10:00, the response is lost, and a retry runs at 10:01. If applied, the second write refreshes the expiration time of the written cells. Identical final values **do not** imply identical lifecycles.

If the requirement is "expire exactly one hour after initial creation":

1. Store a business `expiresAt` or initial creation state.
2. Handle retries via an idempotency key.
3. Compute remaining TTL when using Cassandra TTL; remember **seconds** and valid bounds.
4. Read/reconcile state when timeout outcomes are ambiguous.
5. Do not mark a statement idempotent merely because the payload looks identical.

### 11.3. Tombstones Also Carry Write Timestamps

When you delete a cell/row, Cassandra records a tombstone so replicas do not resurrect old data.

~~~sql
DELETE state FROM timestamp_lab
WHERE id = 33333333-3333-4333-8333-333333333333;
~~~

If the tombstone's timestamp beats the old cell, the old data is shadowed. If you later try to write again with a write timestamp **smaller than the tombstone**, the new write may not appear.

If a mutation accidentally used a far-future timestamp, both future updates and deletes can be affected. Cleanup must account for data/tombstone timestamps, `gc_grace_seconds`, repair, compaction, and zombie-data risks; **never** blindly delete and rewrite in production.

### 11.4. Do Not Use Huge Timestamps to Force Writes to Win

A bad workaround when an update fails to take effect:

~~~text
"Just send USING TIMESTAMP 999999999999999999 and it's guaranteed to win!"
~~~

This creates a **future timestamp** that keeps overshadowing valid mutations. It makes data harder to repair, increases conflict risks around deletes/TTL/repairs, and does not provide optimistic locking.

Find the root cause: unit mismatch, clock skew, concurrent writers, failed LWT, old event replay, or mapper type misconversion. Repair timestamps only with a runbook verified for your Cassandra version and affected data scope.

## 12. LWT/CAS: When Business Order Matters More Than Clocks

If a service requires the rule:

~~~text
CREATED -> PAID -> SHIPPED -> COMPLETED
         \-> CANCELLED (when allowed)
~~~

then write timestamps cannot enforce valid state transitions by themselves. Use a conditional mutation:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', revision = 2
WHERE order_id = ?
IF status = 'CREATED' AND revision = 1;
~~~

Cassandra uses a **lightweight transaction (LWT)** to evaluate the condition and apply the mutation within supported bounds.

Driver example:

~~~java
PreparedStatement payIfCreated = session.prepare(
    "UPDATE orders_by_id " +
    "SET status = 'PAID', revision = 2 " +
    "WHERE order_id = ? " +
    "IF status = 'CREATED' AND revision = 1"
);

boolean applied = session.execute(
    payIfCreated.bind(orderId)
).wasApplied();

if (!applied) {
    // Distinguish already PAID, already CANCELLED, missing row,
    // or another request just changed the state.
}
~~~

Notes:

- `[applied] = false` means the condition was not met, not necessarily an infrastructure failure.
- An LWT timeout leaves the outcome **unknown** to the client; verify state before acting.
- LWT incurs higher latency and consensus cost than regular writes.
- Regular consistency and **serial consistency** (`SERIAL`/`LOCAL_SERIAL`) are separate settings.
- A single-row CAS does not provide an end-to-end ACID transaction across emails, message brokers, inventory, or other read-model tables.

**Specifically:** never arbitrarily combine `USING TIMESTAMP` with conditional mutations. Cassandra restricts/disallows custom timestamps on LWT conditional statements in mainstream versions due to consensus protocol correctness requirements. When CAS is needed, use proper LWT semantics and do not try to "force a win" with a client-assigned timestamp.

### 12.1. A `revision` Field Has No Power on Its Own

~~~sql
-- Without IF: a larger revision does not automatically take precedence.
UPDATE orders_by_id
SET status = 'CREATED', revision = 7
WHERE order_id = ?;
~~~

If one writer just saved `revision=8` while a `revision=7` mutation later gets a winning write timestamp, Cassandra can still return revision 7. For CAS, you must **compare `revision` in the condition** or serialize writes through another mechanism.

## 13. Retries, Idempotency, and Write Timestamps

### 13.1. Timeouts Have Unknown Outcomes

~~~mermaid
sequenceDiagram
    participant API
    participant Driver
    participant Cassandra
    API->>Driver: UPDATE state = PAID
    Driver->>Cassandra: Mutation
    Cassandra->>Cassandra: Cell written with write timestamp
    Cassandra--xDriver: Response lost
    Driver-->>API: Timeout
    Note over API,Cassandra: Uncertain whether write was applied
    API->>Driver: Retry?
~~~

A retried command can:

- Receive a different write timestamp than the first mutation.
- Interleave with another writer mutating the same cell meanwhile.
- Refresh TTL if TTL is set.
- Repeat side effects for counters or list appends.
- Return a different condition outcome for LWT than the initial attempt.

Never assume "retrying the same CQL" has zero side effects. Classify mutation types and design idempotency at the business layer.

### 13.2. Driver Idempotency Does Not Create Ordering

Java Driver 4.x provides `setIdempotent(true/false)` on statements, controlling whether a statement is eligible for policy-based retries or speculative execution. Marking `true` **does not** make Cassandra compare revisions or fix clocks.

~~~java
BoundStatement read = preparedSelect
    .bind(orderId)
    .setIdempotent(true);

// A pure SELECT creates no mutation,
// so it is usually safe to retry per policy.
~~~

Counter increments and list appends are generally **not idempotent**. Upserting the same scalar value may yield the same final result without concurrent writers, yet you must still evaluate write timestamps and TTL before declaring it safe.

### 13.3. Replaying Historical Events

Two strategies must be kept distinct:

**Replay with current write timestamps:** simpler operationally, but old events can beat newer cell state without CAS/ordering.

**Replay with original write timestamps:** can preserve source-time priority, but faces clock skew, unsynchronized sources, and events whose business order differs from timestamps. Tombstones and TTL must also be accounted for.

No single strategy fits every domain. If events carry an authoritative `sequenceNumber` or `revision`, a single-writer-per-key or CAS can decide which events are accepted. `eventTime` is just one signal, not a global distributed order.

## 14. Consistency Levels Do Not Fix Unit Mistakes

Cassandra supports consistency levels such as `LOCAL_ONE` and `LOCAL_QUORUM`. With RF=3 in one datacenter, local quorum typically requires 2 replicas to respond. That **does not** alter how cell write timestamps are compared.

Example:

~~~text
Replica holds state='PAID' with writeTs=1_700_000_000_123_000 µs
Client sends state='SHIPPED' with writeTs=1_700_000_000_123 µs

The new write's timestamp is far too old due to an ms/µs mistake.
Raising consistency will not make SHIPPED beat PAID.
~~~

Consistency determines replica participation and acknowledgment; LWW determines the winning value when mutations compete. To prevent duplicate or invalid state writes, fix **correctness at the data/business layer**, not merely by raising CL.

Moreover, if an order is stored in both `orders_by_id` and `orders_by_customer_month`, those are **two application read models**. `LOCAL_QUORUM` does not keep them synchronized; you need proper write paths, projectors, revisions, and reconciliation by design.

## 15. Designing Time-Based Tables and Paging Properly

A related pitfall is using `timestamp` as a clustering key without accounting for **millisecond resolution**.

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
~~~

Why add `order_id` after `created_at`?

- Multiple orders can be created **within the same millisecond**.
- If only `created_at` is used as the clustering key, two events at the same millisecond collide on the key and upsert into the same logical row.
- `order_id` acts as a tie-breaker so every order has a distinct primary key.
- Keyset pagination cursors need `(lastCreatedAt, lastOrderId)`, not just `createdAt`.
- Across multiple partitions/buckets, the application must manage cursors explicitly; Cassandra has no arbitrary global `ORDER BY`/`OFFSET`.

### 15.1. Wrong Units Can Create Wrong Partitions/Buckets

If `month_bucket` is computed by misreading microseconds as milliseconds, the application may:

- Throw errors for out-of-range years;
- Compute the wrong month/year;
- Write rows into the wrong partition;
- Fail to find rows when querying the correct month;
- Struggle to clean up because schema keys map to different locations.

When computing buckets, derive them from a verified `Instant`:

~~~java
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;

Instant createdAt = Instant.parse("2026-11-25T10:00:00.123Z");

String monthBucket = YearMonth.from(
    createdAt.atZone(ZoneOffset.UTC)
).toString();

// "2026-11"
~~~

Whether buckets use UTC or a business timezone must be specified in the contract and **kept consistent between writes and reads**. Never change the timezone arbitrarily expecting old partitions to migrate themselves.

### 15.2. `timeuuid` Is Not an Automatic Cure-All for Precision

`timeuuid` embeds a time component with UUID version 1 resolution/format. It helps certain event-ordering models, but it does not imply:

- All writers' clocks are perfectly synchronized.
- A UUID always reflects true business ordering.
- You can swap `Instant` or `timestamp` without updating mappings and schema.
- Unique IDs can be safely derived from `System.currentTimeMillis()` alone without collision handling.
- Queries spanning multiple partitions sort globally.

If using `timeuuid`, verify Java Driver/Spring Data mapping and ID generation. For CQL `time` columns, nanoseconds are **nanoseconds since midnight**, not epoch nanoseconds; never store write timestamps in `time` columns.

## 16. Testing Unit Conversions in Java

Below is an illustrative JUnit 5 test suite. `TimestampUnits.toEpochMicros` and `TimestampUnits.epochMicrosToInstant` are the helpers defined in Section 7.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class TimestampUnitsTest {

    @Test
    void epochMillisAndMicrosDifferByOneThousand() {
        Instant instant = Instant.parse(
            "2023-11-14T22:13:20.123Z");

        long millis = instant.toEpochMilli();
        long micros = TimestampUnits.toEpochMicros(instant);

        assertEquals(1_700_000_000_123L, millis);
        assertEquals(1_700_000_000_123_000L, micros);
        assertEquals(millis * 1_000L, micros);
    }

    @Test
    void retainsMicrosecondsButNotSubMicroNanos() {
        Instant value = Instant.parse(
            "2023-11-14T22:13:20.123456789Z");

        long micros = TimestampUnits.toEpochMicros(value);

        assertEquals(1_700_000_000_123_456L, micros);
        assertEquals(
            Instant.parse("2023-11-14T22:13:20.123456Z"),
            TimestampUnits.epochMicrosToInstant(micros)
        );
    }

    @Test
    void handlesOneMicrosecondBeforeEpoch() {
        Instant value =
            TimestampUnits.epochMicrosToInstant(-1L);

        assertEquals(
            Instant.parse("1969-12-31T23:59:59.999999Z"),
            value
        );
    }

    @Test
    void detectsLongOverflowForFarFuture() {
        Instant tooFar = Instant.ofEpochSecond(
            Long.MAX_VALUE / 1_000_000L + 1L
        );

        assertThrows(
            ArithmeticException.class,
            () -> TimestampUnits.toEpochMicros(tooFar)
        );
    }
}
~~~

**Check point:** `toEpochMicros` intentionally uses `Math.multiplyExact`; the overflow test catches failures instead of letting `long` silently wrap negative and create an ultra-old write timestamp.

### 16.1. Testing the Difference Between CQL `timestamp` and Write Timestamp

An integration test against staging Cassandra or Testcontainers (where test infrastructure exists) can:

1. Create `timestamp_lab` in a test keyspace.
2. Insert a new row with `observed_at` set to a fixed ISO time and `USING TIMESTAMP` set to the corresponding microseconds.
3. Query `observed_at` and `WRITETIME(state)`.
4. Assert `observed_at` reads back as `Instant` accurate to milliseconds.
5. Assert `WRITETIME(state)` equals the assigned microseconds.
6. Write to the same cell with a **lower** write timestamp and verify it does not win.
7. Write to the same cell with a **higher** write timestamp and verify the winning value.
8. Verify other rows/IDs remain unaffected.
9. Clean up test fixtures; never test on production rows.

Use **fresh IDs and controlled timestamps** in tests so stale data or high-timestamp tombstones do not skew results. Avoid calling `Instant.now()` for fixed assertions, as tests can flake due to clock skew or execution timing.

### 16.2. Testing Boundaries and API Contracts

Add test cases for:

| Input | What to verify |
| --- | --- |
| 10-digit epoch seconds | Not mistakenly treated as milliseconds |
| 13-digit epoch millis | CQL `timestamp` column receives the exact instant |
| 16-digit epoch micros | `USING TIMESTAMP` and `WRITETIME` match |
| 19-digit epoch nanos | Not passed directly as microseconds |
| `Instant` with sub-micro nanos | Sub-micro/milli fractions truncated per target |
| `Instant` before 1970 | `floorDiv/floorMod` and instant do not drift |
| Timestamp near `Long.MAX_VALUE` | Overflow detected explicitly |
| DTO timezone `+07:00` | Normalized to the same UTC instant |
| Two events in the same millisecond | Clustering tie-breaker distinguishes rows |
| Client retry after timeout | Does not corrupt state/TTL/counters |
| Multiple writers with skewed clocks | Does not rely on LWW to protect business versions |

Do not rely on "digit-count sniffing" as your sole rule. A solid contract knows the **canonical unit** and parses/validates per request type rather than guessing from a bare `long`.

## 17. Controlling Time Data at HTTP/API Boundaries

### 17.1. Safe Representations

Prefer RFC 3339 / ISO-8601 with offset:

~~~json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "createdAt": "2026-11-25T10:00:00.123Z",
  "status": "CREATED"
}
~~~

If the protocol requires an epoch number, include the unit in the field name:

~~~json
{
  "createdAtEpochMillis": 1795600800123
}
~~~

Example values should match the actual ISO instant in tests; the contract itself is **milliseconds**, not a generic field named `timestamp`.

### 17.2. An Explicit Contract

API documentation should state:

~~~text
createdAt:
  ISO-8601 UTC/offset, parsed into Instant.

createdAtEpochMillis:
  long epoch milliseconds, used only if clients cannot send ISO.

writeTimestampMicros:
  internal metadata, never accepted from public clients.

businessRevision:
  business version number, not derived from Unix timestamps.

expiresAt:
  business expiration time; not identical to TTL seconds.
~~~

If accepting timestamps from IoT devices or external integrations, **do not** use them directly as mutation timestamps unless the system intentionally delegates conflict resolution to device clocks. Untrusted clients can send future timestamps and corrupt state.

### 17.3. Domain-Based Time Validation

For "normal" order `createdAt` values, you can validate that the value falls within a reasonable window around server time as defined by business rules. However:

- Do not enforce a narrow multi-minute window on historical/backfill ingestion.
- Do not silently replace an invalid timestamp with `Instant.now()` if the source requires auditing.
- Record the source, input unit, transformation, and trace ID for investigation.
- Version event schemas whenever transitioning between milliseconds and microseconds.
- Account for users across timezones and Daylight Saving Time (DST) transitions in affected regions.

## 18. Diagnosing Production Issues

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| UI dates fall back to January 1970 | Milliseconds treated as microseconds, or epoch seconds as ms | Check units in API/mapper/driver |
| Dates jump far into the future | Micros/nanos treated as milliseconds or microseconds | Check digit counts and `Instant` conversions |
| UPDATE succeeds yet state does not change | New write timestamp is lower than existing cell | Query `WRITETIME(state)`; check unit/clock bugs |
| Old state overwrites new state | Retry/replay with larger timestamp, writer clock skew | Trace request ID, revision, source timestamp |
| Deleted data appears to come back | Tombstone/timestamp/repair or stale writer | Investigate timestamps and lifecycle; avoid ad-hoc fixes |
| `updated_at` is newer than `WRITETIME` | Different semantics and units; possibly set manually | Compare after converting to matching units |
| Slow queries related to time/clocks | Not necessarily timestamps; possibly bad partition/bucket | Inspect schema, clustering, and paging |
| TTL lasts too long or expires too fast | TTL confused ms with seconds, or retries refreshed it | Check `USING TTL` and `TTL(column)` |
| Two events at same time overwrite each other | Clustering key uses only millisecond timestamp | Add event ID/tie-breaker |
| Quorum still returns stale business data | LWW/clock skew or lagging read model | Separate replica CL from CAS/projection |
| Read-back `Instant` loses nanoseconds | CQL `timestamp` stores only milliseconds | Confirm schema/type and test expectations |
| Timestamp parsed with wrong timezone | String missing offset or `LocalDateTime` parsed in wrong zone | Use offset-aware ISO-8601 and parse to `Instant` |

### 18.1. Runbook for Investigating an Un-Updating Cell

1. Identify the exact **primary key** and affected column.
2. Read the current value together with `WRITETIME(column)` in one query with the exact partition key.
3. Inspect the sent mutation: `USING TIMESTAMP`, driver request timestamp, data source, and units.
4. Compare current microseconds against the request's intended write timestamp.
5. Check client clocks, NTP offsets, and timestamp generators.
6. Inspect retries/timeouts, competing writers on the same key, and any LWT/CAS usage.
7. Check whether the column has TTL, tombstones, or concurrent mutations.
8. When multiple tables are involved, isolate whether the issue is in **the same cell**, **replicas**, or **another read model**.
9. Disable the faulty timestamp source before repairing data.
10. Execute recovery in a controlled manner and measure afterward.

### 18.2. Metrics Worth Tracking

- Clock sync health and NTP/chrony offsets across nodes and hosts.
- Driver request timeouts, write timeouts, unavailable errors, retries, and speculative executions.
- Read/write latency p95/p99, CPU, disk I/O, compaction, and pending tasks.
- CAS `[applied]=false` rate for state transitions.
- Count of mutations detected with write timestamps too far in the past/future relative to policy.
- Lag between `eventTime`, `ingestTime`, and `processedAt` in streams.
- Projection lag across denormalized tables.
- Tombstone/TTL metrics and anomalies in partitions or time buckets.

Do not dump every write timestamp/cursor or sensitive payload into public logs. When debugging, log request IDs, keys anonymized per policy, unit types, and meaningful deltas.

## 19. Case Study: Order System with Two Event Sources

### 19.1. Problem Statement

An application receives order status updates from:

- Payment service: emits `PAID`.
- Shipping service: emits `SHIPPED`.
- Retry queue: may replay old events after timeouts.

A table stores `orders_by_id(order_id, created_at timestamp, status text, revision bigint)`. Requirements:

1. Never allow status to regress from `SHIPPED` back to `PAID`.
2. Never confuse `created_at` epoch millis with mutation write timestamp micros.
3. Support event replay and history queries for auditing.
4. Avoid creating an unbounded partition by logging solely under one ID.
5. Return consistent API timestamps across client timezones.

### 19.2. Analysis of Wrong Approaches

~~~java
// WRONG: eventTimeMillis (ms) passed directly to USING TIMESTAMP (µs).
long mutationTimestamp = event.getEventTimeMillis();

session.execute(prepared.bind(
    mutationTimestamp,
    event.getState(),
    event.getOrderId()
));
~~~

This bug makes new mutations lose to any cell written with proper microseconds. Another mistake:

~~~java
// DANGEROUS: using current processing time to force a win
// without checking revision; a replayed old event can overwrite newer state.
long mutationTimestamp = TimestampUnits.toEpochMicros(Instant.now());
~~~

The unit is now correct, yet business semantics **can still break**. Right units are necessary, not sufficient, for event ordering.

### 19.3. Recommended Design

1. Store `eventTime` in a CQL `timestamp` column to represent business time.
2. Use `revision` or an authoritative sequence to govern transitions.
3. Use LWT `IF revision = ? AND status = ?` or a single-writer-per-`order_id` coordinator when strong invariants are needed.
4. Do not set `USING TIMESTAMP` manually except on replay paths with a designed and verified protocol.
5. For event logs, store each event with its own `event_id` in `events_by_order_bucket`, partitioned by order/bucket and clustered by time/event ID.
6. Deduplicate using `event_id` or an idempotency key rather than assuming "two requests in the same millisecond must be the same event."
7. Define a reconciliation workflow when Cassandra writes succeed but downstream event publishing fails.
8. Expose ISO-8601/UTC and let the UI convert to user timezones.

### 19.4. Test Matrix

| Scenario | Expected behavior |
| --- | --- |
| PAID revision 2 arrives before SHIPPED revision 3 | Both processed in proper order |
| SHIPPED revision 3 arrives before PAID revision 2 | Stale PAID does not regress status |
| PAID revision 2 is retried | No duplicate/new side effects |
| Client sends milliseconds for write micros | Validation/tests catch the error |
| Worker clock runs one minute fast | Does not rely solely on LWW to guard business revision |
| Event carries nanosecond timestamp | Converted cleanly to µs when needed; raw ns never sent |
| Two events in the same millisecond | `event_id`/tie-breaker prevents row collision |
| Timeout after LWT | Re-read state and distinguish applied vs not applied |
| Multiple replicas under LOCAL_QUORUM | Quorum does not replace revision-based CAS |
| Saving Instant with .123456789 | CQL timestamp reads back .123Z as expected |
| Negative pre-epoch timestamp | Converted using `floorDiv`/`floorMod` |
| Historical event replay | Clear policy separating eventTime, mutationTs, and business order |

## 20. Common Mistakes to Avoid

| Misconception | Reality |
| --- | --- |
| "CQL `timestamp` and `USING TIMESTAMP` use the same unit." | `timestamp` columns use **ms**; write timestamps use **µs** |
| "`WRITETIME` returns milliseconds because it's named time." | `WRITETIME` returns **microseconds** |
| "`Instant` has nanos so Cassandra keeps nanos." | CQL `timestamp` stores **millisecond** resolution |
| "`Instant.getNano()` is epoch nanoseconds." | It is only the nanosecond fraction **within the second** |
| "`System.nanoTime()` works for `USING TIMESTAMP`." | Relative monotonic clock, not an epoch timestamp |
| "Any 13-digit `long` fits `USING TIMESTAMP`." | If it is epoch millis, it gets misread as microseconds |
| "Any 16-digit `long` fits `Instant.ofEpochMilli`." | If it is epoch micros, convert units first |
| "A larger timestamp always means a newer event." | Clock skew/replays can separate timestamps from business order |
| "`updated_at` resolves cell conflicts." | It is data; only the write timestamp drives LWW |
| "`Repository.save` always protects higher revisions." | Upserts do not run CAS/optimistic version checks |
| "`LOCAL_QUORUM` fixes wrong-unit writes." | CL only controls replica confirmations |
| "TTL uses milliseconds like `timestamp` columns." | TTL uses **seconds** |
| "Resending an `INSERT` with TTL is completely idempotent." | It can extend the cell's lifetime |
| "Two records in the same ms are fine with timestamp-only clustering." | Primary keys can collide; add a tie-breaker |
| "With equal timestamps, the second write always wins." | Cassandra applies tie-breakers, not request order |
| "Fix a future timestamp by writing an even larger one." | Makes the data even harder to recover |
| "`WRITETIME` can be read on every column." | Restricted on primary keys / certain types / versions |
| "Time representation is only a UI concern." | Wrong units break conflict resolution, TTL, and integrity |

## 21. Self-Check Questions

**Q1.** What units do a CQL `timestamp` column and `USING TIMESTAMP` use?

*Answer:* CQL `timestamp` represents milliseconds; `USING TIMESTAMP` uses microseconds.

**Q2.** `1700000000123` is in milliseconds; how must it be converted for a write timestamp?

*Answer:* Multiply by 1,000 with overflow checks -> `1700000000123000` microseconds.

**Q3.** Why can't `Instant.getNano()` be added directly to `getEpochSecond() * 1_000_000`?

*Hint:* One term is microseconds while the other is nanoseconds.

**Q4.** Does `WRITETIME(status)` equal the `updated_at timestamp` value?

*Hint:* Not necessarily. One is cell write metadata (µs), and the other is business data (ms).

**Q5.** Why can two events in the same millisecond overwrite each other if only the timestamp is used as the clustering key?

*Hint:* Same logical primary key; an event ID/tie-breaker is needed.

**Q6.** For `micros = -1`, what is the exact ISO-8601 instant?

*Answer:* `1969-12-31T23:59:59.999999Z`.

**Q7.** If retrying a revision-7 event after a revision-8 event, is using the current write timestamp safe?

*Answer:* No. The older event could win; use CAS/ordering by revision.

**Q8.** What does `USING TTL 3600` mean?

*Answer:* 3,600 **seconds** (one hour), not milliseconds.

**Q9.** Can `System.nanoTime()` be used as epoch microseconds after dividing by 1,000?

*Answer:* No, because it has no Unix epoch origin.

**Q10.** What impact can a buggy far-future write timestamp cause?

*Hint:* Subsequent on-time mutations have smaller timestamps and fail to win.

**Q11.** Why doesn't `LOCAL_QUORUM` fix clock skew between writers?

*Hint:* CL does not replace LWW conflict resolution or business CAS.

**Q12.** Why should you separate `eventTime`, `ingestTime`, and `writeTimestampMicros`?

*Hint:* They represent distinct milestones with different origins and meanings.

**Q13.** If Java `Instant.parse("2026-11-25T10:00:00.123456789Z")` is saved to a CQL `timestamp` and read back, what remains?

*Answer:* Millisecond precision at most, i.e., `...00.123Z`.

**Q14.** Why shouldn't you use an enormous timestamp to fix an update that didn't take effect?

*Hint:* A future timestamp can cause all subsequent valid mutations to lose.

## 22. Pre-Production Checklist

- **Units:** Name variables/APIs explicitly as `EpochMillis`, `EpochMicros`, and `Instant`; avoid ambiguous `long timestamp`.
- **CQL values:** `timestamp` stores milliseconds; write metadata `USING TIMESTAMP`/`WRITETIME` uses microseconds.
- **TTL:** `USING TTL`/`TTL(column)` uses seconds, distinct from both units above.
- **Conversions:** Use `Math.multiplyExact`, `Math.addExact`, `floorDiv`/`floorMod`, and test pre-epoch instants.
- **Precision:** Do not expect CQL `timestamp` to retain nanoseconds; document precision in contracts.
- **Timezones:** APIs use ISO-8601 with `Z` or offset; compute buckets in a fixed, agreed timezone.
- **Source of truth:** Separate event time, ingest time, mutation timestamp, and business revision.
- **Clock sync:** Monitor NTP/chrony, clock offsets, and multi-writer DCs.
- **LWW:** Understand conflicts resolve per cell/write timestamp, not by response order.
- **CAS:** Use LWT/revision conditions or serialized writers whenever business invariants require them.
- **Retries:** Never blindly retry counters, list appends, TTLs, or competing state transitions.
- **Tombstones:** Deletes/TTLs carry metadata; avoid huge custom timestamps or unverified repairs.
- **Spring Data:** Auditing fields are data and do not control write timestamps.
- **Query design:** Match partition keys, clustering tie-breakers, buckets, and paging to access patterns.
- **Validation:** Bound timestamps from untrusted sources; never let clients control write metadata arbitrarily.
- **Observability:** Track abnormal write timestamps, CAS failures, lag, timeouts, and controlled per-cell diagnostics.
- **Testing:** Unit tests for conversions + integration tests for CQL/`WRITETIME` + concurrency/replay cases.
- **Rollback:** Before repairing bad timestamps in production, prepare a version-verified runbook and replica checks.

## References

- [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html): `timestamp`, `date`, `time`, `timeuuid`, and related data types.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): `USING TIMESTAMP`, `WRITETIME`, `TTL`, and conditional updates.
- [Apache Cassandra — Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/): replication, timestamp conflict resolution, compaction, tombstones, and consistency.
- [Apache Cassandra Java Driver 4.x](https://apache.github.io/cassandra-java-driver/): bind values, timestamp generators, prepared statements, row mapping, and request configuration.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): entity mapping, `CassandraTemplate`, repositories, auditing, and CQL operations.
- [Java SE — Instant API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html): `getEpochSecond`, `getNano`, `toEpochMilli`, and instant representation.

## Conclusion

In Apache Cassandra, the word "timestamp" has **at least two critical meanings**: a CQL `timestamp` column stores a point in time in **milliseconds**, while the write timestamp used in `USING TIMESTAMP` and `WRITETIME` is in **microseconds** for arbitrating mutations. Java `Instant`, meanwhile, represents time using seconds and a nanosecond fraction. Confusing these three units can send dates back to 1970, produce future timestamps, or cause an `UPDATE` to succeed at the request level without changing observed data.

With **SPRING_DATA_CASSANDRA**, define explicit time contracts, convert using overflow-safe helpers, align `Instant` usage with CQL precision, and **never treat auditing fields or consistency levels as conflict-resolution mechanisms**. When business rules require ordered state transitions, use revisions/CAS or writer coordination; when handling replays and retries, separate event time, write timestamps, TTL, and tombstones. Only by combining solid unit handling, partition keys, paging, replication awareness, and operational observability will a Spring Data Cassandra application remain correct in a distributed system.


