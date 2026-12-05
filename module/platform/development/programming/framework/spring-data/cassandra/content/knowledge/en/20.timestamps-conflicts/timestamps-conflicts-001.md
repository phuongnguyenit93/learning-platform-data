# Write Timestamps and Value Selection Under Concurrent Updates

In a **Spring Data Cassandra** application, two requests can update the same order almost simultaneously. One request changes the status to `PAID`, while the other changes it to `CANCELLED`; both send a valid `UPDATE` statement and may receive a successful response. So what is the final data?

Apache Cassandra does not choose based on "which request reached the coordinator last," nor does it enforce row locking like a traditional SQL transaction. For regular values, Cassandra attaches a **write timestamp** to each mutation/cell and reconciles versions using the **last-write-wins (LWW)** rule: the version with the **larger timestamp** takes precedence. If timestamps are equal, a secondary tie-breaking rule applies. This is a core mechanism to understand when using entity mapping, repositories, `CassandraTemplate`, prepared CQL, consistency levels, and concurrent updates.

**Important warning:** "Last" in "last-write-wins" means the **largest timestamp**, **not necessarily the update that was sent last, completed last, or occurred last in business time**. Clock skew or application-assigned timestamps can cause an older write to "beat" a newer write, even when all requests report success.

This lesson belongs to the **Timestamps and Conflicts** chapter of the **SPRING_DATA_CASSANDRA** module. The examples apply to Apache Cassandra CQL and Java driver 4.x, with Spring Data Cassandra 4.5.x syntax. The content focuses on **mutation timestamps**, not general date/time operations; the end of the lesson compares this with conditional updates and application-level concurrency protection mechanisms.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **write timestamps in microseconds** from CQL **`timestamp` columns storing time in milliseconds**.
2. Explain how Cassandra resolves concurrent updates by **per-cell** timestamps and why a row can combine values from multiple mutations.
3. Predict the winning value when two mutations arrive out of timestamp order; identify the rule when **timestamps are equal**.
4. Understand **tombstones**, deleting with `USING TIMESTAMP`, and the risk of data resurrection when deletion is mismanaged.
5. Use `WRITETIME(column)` and `TTL(column)` in CQL to inspect live data.
6. Set timestamps using CQL `USING TIMESTAMP`, Java driver `Statement.setQueryTimestamp(...)`, or Spring Data `InsertOptions`/`UpdateOptions`.
7. Understand the differences between **client timestamps, server timestamps, clock skew**, and monotonic timestamp generators.
8. Identify scenarios that require **LWT / compare-and-set** instead of relying solely on LWW and timestamps.
9. Design small experiments, analyze results, and avoid production pitfalls.

## 2. Three "Timestamp" Concepts Not to Confuse

All three kinds of time can appear in the same application:

| Concept | Example | Unit / Meaning |
|---|---|---|
| **Write timestamp (mutation timestamp)** | `1700000000000300` | **Microseconds** since Unix epoch; used to reconcile Cassandra data versions |
| **CQL `timestamp` column** | `event_time = '2026-11-25T10:00:00Z'` | Business point-in-time value, internally represented at **millisecond** resolution from epoch |
| **Time the app sends or receives a response** | HTTP log at 10:00:01 | Wall-clock time in logs; may differ from the write timestamp and does not decide LWW |

**A column named `updated_at timestamp` is not Cassandra's write timestamp.** It is simply a data value written into the row by the application. `updated_at` might display 10:00 while the `status` cell has a write timestamp corresponding to 09:59, or vice versa if the two fields are written separately.

### 2.1. Resolution and Format

- A write timestamp is a 64-bit integer in **microseconds** since 1970-01-01T00:00:00Z.
- CQL `USING TIMESTAMP 1700000000000300` passes a write timestamp; do not pass an ISO 8601 string in place of this integer.
- Columns such as `created_at timestamp` and `updated_at timestamp` accept CQL timestamp literals like `'2026-11-25T10:00:00Z'` or Java `Instant`.
- In Java, `Instant.toEpochMilli()` returns **milliseconds**, which **cannot** be passed directly as a write timestamp without unit conversion.
- Microsecond resolution does not mean every client actually has a microsecond-accurate clock. The Java driver can increment a counter to generate sequential timestamps within a session.

For example: the instant `2023-11-14T22:13:20Z` has an epoch millisecond value around `1700000000000` and an epoch microsecond value around `1700000000000000`. That is a **1,000x** difference.

**Practical rule:** name variables clearly with their unit, e.g., `writeTimestampMicros`, rather than using a generic `timestamp` name passed across multiple APIs.

## 3. How Does Last-Write-Wins Work?

### 3.1. A Cell Can Have Multiple Versions

Cassandra writes to a memtable and flushes to immutable SSTables. An `UPDATE` does not necessarily overwrite the old version's bytes in place; different versions can coexist in memtables/SSTables and across replicas before being reconciled during reads/compaction.

Example with the same row and the same `status` column:

| Mutation | `status` value | Write timestamp | Request arrival order |
|---|---|---:|---|
| A | `CREATED` | 100 | 1 |
| B | `PAID` | **300** | 2 |
| C | `CANCELLED` | 200 | **3** |

Although C arrives **after** B, the winning result under LWW is **`PAID` (timestamp 300)**, not `CANCELLED` (timestamp 200).

```mermaid
sequenceDiagram
    participant AppA as Service A
    participant AppB as Service B
    participant DB as Cassandra
    AppA->>DB: status = PAID, write-ts = 300
    DB-->>AppA: Write acknowledged
    AppB->>DB: status = CANCELLED, write-ts = 200
    DB-->>AppB: Write acknowledged
    Note over DB: Reconcile status versions by timestamp
    DB-->>AppA: Value read after reconciliation: PAID
```

Timestamps 100/200/300 in the table are just for illustrating order. Real CQL uses much larger microsecond numbers; the hands-on lab in Section 6 uses correspondingly valid numbers.

**A successful write response does not mean that value will beat versions with a higher timestamp.** The coordinator/replica can accept a mutation with an older timestamp, but during reconciliation it is shadowed by the newer version.

### 3.2. "Last" Is Not Based on the Receiver's Clock

An application might execute:

```text
at Service A: send status='PAID', timestamp=300
at Service B: send status='CANCELLED', timestamp=200
at Service B: receive HTTP 200 / write success
then read back: status='PAID'
```

This **is not necessarily a data loss bug**, and may be the exact expected result under LWW. To determine whether a real bug exists, you must examine the **write timestamps**, when the requests executed, consistency levels, retries, and the application's update rules.

### 3.3. Timestamps Are Compared Per Cell, Not by a Single "Row Version"

Cassandra attaches timestamps to **column values** (and tombstones). If two operations modify **different columns**, both can be preserved in the same row:

| Operation | Column | Value | Write timestamp |
|---|---|---|---:|
| A | `status` | `PAID` | 300 |
| B | `note` | `Customer confirmed` | 250 |
| C | `status` | `SHIPPED` | 350 |

After reconciliation, the row can be:

```text
status = SHIPPED  (write timestamp 350)
note   = Customer confirmed  (write timestamp 250)
```

That is a **composite row assembled from cells written at different times**. Do not infer that all fields share a single "row version." With multi-cell collections or row/range-level tombstones, reconciliation has finer details; the timestamp principle remains central.

### 3.4. What If Two Writes Have the Same Timestamp?

So that replicas converge even when timestamps are equal, Cassandra uses deterministic tie-breaking rules:

1. Compare timestamps; **the larger timestamp wins**.
2. If timestamps are equal, a **tombstone/deletion** takes precedence over a regular live value.
3. If two regular live values of the **same cell** have equal timestamps, the value with **larger bytes in lexicographical byte order** wins.

For example, two ASCII text values `'alpha'` and `'zulu'` with the same write timestamp on a cell: `'zulu'` normally wins by byte order. This is a **tie-breaking mechanism**, **not a business rule** saying "z" is better than "a."

For cells with TTL/expiring data or special data types, the algorithm also considers related metadata; **do not design an application around byte-order tie-breaking**. It is best to avoid generating equal timestamps for competing mutations when a clear ordering is desired.

## 4. Why Can Cassandra Use LWW in a Distributed System?

### 4.1. Replicas May Receive Mutations at Different Times

Suppose a partition has three replicas R1, R2, and R3:

- R1 receives `status=PAID` with timestamp 300.
- R2 temporarily only knows `status=CREATED` with timestamp 100.
- R3 receives `status=CANCELLED` with timestamp 200.

When data is exchanged via read repair/repair and corresponding synchronization mechanisms, Cassandra can reconcile versions by timestamp to converge on `PAID` without needing a "global sequence number" on every regular write request.

```mermaid
flowchart LR
    A["R1: PAID, ts=300"] --> M["Reconciliation"]
    B["R2: CREATED, ts=100"] --> M
    C["R3: CANCELLED, ts=200"] --> M
    M --> D["status=PAID, ts=300"]
```

**Eventual consistency** does not mean every immediate read always returns the same result. Before replicas converge, the data and read consistency level can cause a client to observe a stale result; conflict resolution only explains **the final value when the relevant versions are compared**.

### 4.2. Consistency Levels Do Not Turn LWW into Transactional Locking

For example, `LOCAL_QUORUM`/`QUORUM` changes how many replicas must respond, but **does not change the timestamp comparison rule**. A `QUORUM` write with a lower timestamp can still be shadowed by a write with a higher timestamp.

Do not try to satisfy "no lost updates" requirements merely by raising the consistency level. You may need conditional updates/LWT, versioning, idempotency, and appropriate write design.

### 4.3. Not All Mutations Share the Same Semantics as Regular Cells

- **Counters** are a special data type with their own mutation semantics; they must not be treated as a regular `int` with LWW, and you cannot set arbitrary client timestamps on increments.
- **Collections** such as sets/maps can have multiple individual elements/cells and associated tombstones; replacing an entire collection behaves differently from adding a single element.
- **Row/range/partition deletions** create tombstones at a broader scope than a single cell and can shadow many older values.

When investigating an incident, identify the exact **column type and mutation type**, rather than looking only at a Java field.

## 5. Where Are Timestamps Generated?

### 5.1. Precedence Order Among Timestamp Sources

For Java driver 4.x, the **Query Timestamps** documentation specifies this precedence order:

1. **CQL `USING TIMESTAMP`** if present in the statement.
2. **`Statement.setQueryTimestamp(long)`** when explicitly set on the statement.
3. **Timestamp generator** configured in the Java driver.
4. **Coordinator server timestamp** when the client does not send a timestamp.

Therefore, never assert that "Cassandra always uses the server's clock by default." With **Java driver 4.x defaults**, the driver already generates write timestamps **client-side**.

### 5.2. Java Driver 4.x Default: AtomicTimestampGenerator

Driver 4.x defaults to `AtomicTimestampGenerator` (monotonic within a `CqlSession`):

```hocon
datastax-java-driver {
  advanced.timestamp-generator {
    class = AtomicTimestampGenerator
  }
}
```

The generator relies on system time and adjusts so that consecutively generated timestamps **increase monotonically** across threads of the same session. When the clock has coarser resolution than microseconds or under high write rates, the generator can **increment by small units** ahead of the actual clock to avoid duplicate timestamps.

Consequences:

- Within **one session**, generated timestamp order is more predictable than calling `System.currentTimeMillis()` directly.
- Monotonicity within **one session** **does not guarantee ordering across two JVMs, two services, two datacenters**, or a new session after a restart.
- The generator can emit **clock skew** warnings when timestamps must drift into the future to stay monotonic.
- Do not create a new `CqlSession` per request to "reset timestamps." Doing so loses connection pool/cache benefits and makes cross-session ordering harder to control.

### 5.3. If You Want the Coordinator to Assign Timestamps

The Java driver provides `ServerSideTimestampGenerator`:

```hocon
datastax-java-driver {
  advanced.timestamp-generator {
    class = ServerSideTimestampGenerator
  }
}
```

When the driver does not send a timestamp, the Cassandra coordinator uses the server's clock to assign a timestamp to the mutation. This **does not eliminate clock skew risk**: different coordinators can still have clock drift.

If an application runs multiple instances and wants a uniform timestamp management rule, you need to decide on **one intentional policy** system-wide and ensure clock synchronization. Do not mix business-event-derived timestamps with coordinator-clock timestamps without analyzing conflict ordering.

### 5.4. ThreadLocalTimestampGenerator and Custom Generators

The driver also provides `ThreadLocalTimestampGenerator`, which guarantees monotonicity **per thread**, not necessarily across threads. You can write a custom generator, but that is a high-risk decision because timestamps affect reconciliation outcomes.

Typically:

- Start with the **default generator** and solid clock synchronization.
- Change the generator only after understanding your concurrency characteristics and write design.
- Do not use a timestamp generator as a cluster-wide distributed business ordering mechanism.
- Monitor `clock skew detected` logs, retry rates, and values shadowed by higher timestamps.

## 6. CQL Hands-On Lab: Late-Arriving Write with an Older Timestamp Is Ignored

This lab creates a separate keyspace and table. **Run it only on a lab cluster** and use fresh UUIDs if you have run it before.

### 6.1. Create a Minimal Schema

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_timestamp_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_timestamp_lab.order_state_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    note text,
    business_updated_at timestamp
);
```

`SimpleStrategy` with RF=1 is only for a single-node lab; do not use it by default in multi-datacenter production.

- `order_id` is the **partition key**, which has no separate write timestamp to query via `WRITETIME(order_id)`.
- `status` and `note` are regular columns that have write timestamps.
- `business_updated_at` is a **CQL `timestamp` data column**, written by the application itself; it does not replace the write timestamps of other columns.

### 6.2. Seed with a Fixed Timestamp

We intentionally choose historical write timestamps around `1700000000000000` (year 2023), **not the current time**, to avoid creating future timestamps that could shadow subsequent writes. Change the UUID if you have previously run similar statements on the same row.

```sql
INSERT INTO sdc_timestamp_lab.order_state_by_id
(order_id, status, note, business_updated_at)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'CREATED',
    'Order received',
    '2026-11-25T09:00:00Z'
)
USING TIMESTAMP 1700000000000100;
```

Even though `business_updated_at` holds a time in 2026, the **write timestamp** attached to the cells is around 2023. This is intentional to distinguish the two concepts.

Verify:

```sql
SELECT order_id, status, note, business_updated_at,
       WRITETIME(status) AS status_write_ts,
       WRITETIME(note) AS note_write_ts,
       WRITETIME(business_updated_at) AS business_time_write_ts
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expected: `WRITETIME(...)` returns **1700000000000100** for all three regular columns if there are no competing mutations.

### 6.3. Write with a Newer Timestamp

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000300
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

After this statement, `status` is `PAID` with write timestamp **1700000000000300**.

### 6.4. Attempt to Write Status with a Smaller Timestamp

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000200
SET status = 'CANCELLED'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

The `UPDATE` statement completes normally, but `CANCELLED` has timestamp **200** (by the last three digits), which is smaller than `PAID`'s timestamp **300**, so it **does not win**.

Check:

```sql
SELECT status, WRITETIME(status) AS status_write_ts
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

**Expected:** `status = 'PAID'`; `status_write_ts = 1700000000000300`.

### 6.5. Another Column Still Updates Independently

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000250
SET note = 'Customer confirmed'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

`note` initially only had timestamp `100`, so the new value with timestamp `250` is accepted even though `status` already has timestamp `300`.

```sql
SELECT status, note,
       WRITETIME(status) AS status_write_ts,
       WRITETIME(note) AS note_write_ts
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expected:

| Column | Value | Write timestamp |
|---|---|---:|
| `status` | `PAID` | `1700000000000300` |
| `note` | `Customer confirmed` | `1700000000000250` |

This is direct evidence that Cassandra does not store a single shared write timestamp for the entire row.

### 6.6. Test Tie-Breaking When Timestamps Are Equal

Use **another row** so previous timestamps do not interfere:

```sql
INSERT INTO sdc_timestamp_lab.order_state_by_id
(order_id, status)
VALUES (
    22222222-2222-2222-2222-222222222222,
    'alpha'
)
USING TIMESTAMP 1700000000000400;

UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000400
SET status = 'zulu'
WHERE order_id = 22222222-2222-2222-2222-222222222222;

SELECT status, WRITETIME(status)
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 22222222-2222-2222-2222-222222222222;
```

When two **live text values** share the same cell and timestamp, `zulu` has larger ASCII bytes than `alpha` and therefore normally wins. Do not use this rule to decide "which status takes priority" in an order workflow.

If you rerun with the same UUID after a higher-timestamp write was already recorded, the outcome may differ; use a fresh UUID and an isolated lab keyspace.

## 7. Tombstones: Deletion Is a Mutation with a Timestamp

### 7.1. Cassandra Does Not "Physically Remove" Data Immediately

When a value is deleted, Cassandra writes a **tombstone** (deletion marker) with a timestamp. During reads/reconciliation, the tombstone **shadows** older values whose timestamps are less than or equal according to the corresponding rules. Old SSTables are not necessarily removed physically right away; compaction/repair and `gc_grace_seconds` govern the tombstone lifecycle.

This is necessary for replicated data: if a deletion simply erased bytes immediately on one node while an offline replica still held the old data, subsequent synchronization could cause the old data to **reappear**.

### 7.2. Test Deleting a Cell and Updating with an Older Timestamp

Use a new row:

```sql
INSERT INTO sdc_timestamp_lab.order_state_by_id
(order_id, status, note)
VALUES (
    33333333-3333-3333-3333-333333333333,
    'CREATED',
    'Temporary note'
)
USING TIMESTAMP 1700000000000600;

DELETE note
FROM sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000600
WHERE order_id = 33333333-3333-3333-3333-333333333333;
```

Because `DELETE note` has the **same timestamp** as the live value `Temporary note`, the tombstone wins the tie-break, so after reconciliation `note` is no longer returned.

Try writing back to the **same column** with a lower timestamp:

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000599
SET note = 'Older value'
WHERE order_id = 33333333-3333-3333-3333-333333333333;
```

`Older value` with timestamp `599` **does not overcome** tombstone `600`.

To create a new value after deletion, you need a mutation with a timestamp **higher than the tombstone**, for example:

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000601
SET note = 'New approved note'
WHERE order_id = 33333333-3333-3333-3333-333333333333;
```

Read back:

```sql
SELECT status, note, WRITETIME(note)
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 33333333-3333-3333-3333-333333333333;
```

Expected: `note = 'New approved note'`, timestamp `601` (by the last three digits).

### 7.3. WRITETIME Does Not Show Tombstone History

When a cell is deleted, `WRITETIME(note)` **does not provide a complete history log** of every version and tombstone. It reflects metadata of the currently read value, if a matching live value exists. Do not use `SELECT WRITETIME(note)` as an audit tool for "who deleted what and when."

Need business-level auditing? Design an **event log** or history table with appropriate keys/time, retention, security, and a reliable time source.

### 7.4. gc_grace_seconds and Zombie Data Risk

Tombstones have a grace period so replicas still holding old data have time to learn about the deletion. If a tombstone is purged before an offline replica is repaired/synced, the old data can reappear — known as **zombie data**.

Do not arbitrarily lower `gc_grace_seconds` or disable repair just to make queries faster. This decision requires an operational plan, repair schedule, maximum offline replica duration, and an understanding of the table's TTL/delete patterns.

## 8. TTL Also Interacts with Timestamps

### 8.1. TTL Applies to the Written Value

CQL supports `USING TTL` on `INSERT`/`UPDATE`:

```sql
INSERT INTO sdc_timestamp_lab.order_state_by_id
(order_id, status, note)
VALUES (
    44444444-4444-4444-4444-444444444444,
    'CREATED',
    'Expires soon'
)
USING TTL 120 AND TIMESTAMP 1700000000000700;
```

This example intentionally demonstrates **combining TTL with an explicit write timestamp**. Note: **TTL calculates expiration using Cassandra's TTL mechanism at write time**, not by "taking the year 2023 from the write timestamp and adding 120 seconds" intuitively. When practicing, run `SELECT TTL(note)` immediately after writing to observe the remaining seconds under your server's behavior.

```sql
SELECT status, note,
       WRITETIME(note) AS note_write_ts,
       TTL(note) AS note_ttl_seconds
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 44444444-4444-4444-4444-444444444444;
```

`TTL(note)` returns remaining seconds if the value has a TTL; when there is no TTL, it is typically null. TTL is not a microsecond timestamp.

### 8.2. Rewriting a Column Can Change Its TTL

If the same column is `UPDATE`d by a mutation that wins by timestamp, the new value can have a different TTL or no TTL at all depending on `USING TTL` and `default_time_to_live`. Do not treat an older write's TTL as a "permanent property" of the column.

Once TTL expires, the value is marked deleted/tombstoned in storage; do not expect a mutation **with an older timestamp** to "resurrect" an expired value.

### 8.3. Why Accurate Clocks Still Matter for TTL

TTL typically has **second** resolution and relies on the executing system's clock. In a cluster with clock skew, expiration timing and convergence can yield unpredictable results. NTP/chrony and drift monitoring matter for **both LWW and TTL**, not just logs.

**Note:** `counter` columns do not support TTL the way regular columns do; avoid applying TTL/regular-cell mutation examples to counters.

## 9. Java Driver: Setting a Timestamp on a Statement

When you want to explicitly assign a write timestamp in Java without embedding a literal into the CQL string, Java driver 4.x supports `Statement.setQueryTimestamp(long)`.

### 9.1. PreparedStatement + BoundStatement

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class OrderStatusWriter {

    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public OrderStatusWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare("""
            UPDATE sdc_timestamp_lab.order_state_by_id
            SET status = ?
            WHERE order_id = ?
            """);
    }

    public void update(
        UUID orderId, String status, long writeTimestampMicros
    ) {
        BoundStatement statement =
            updateStatus.bind(status, orderId)
                .setQueryTimestamp(writeTimestampMicros);

        session.execute(statement);
    }
}
```

Key points:

- `writeTimestampMicros` is **microseconds since epoch**, not `System.currentTimeMillis()` passed directly.
- `BoundStatement` in driver 4.x is immutable; `setQueryTimestamp(...)` returns a new statement, so you must **assign or chain the return value**.
- The statement's timestamp applies to the mutation according to CQL/server rules; it does **not** represent "business event order" unless your application is specifically designed that way.
- Sending a timestamp smaller than the current version can still return write success while **not changing the read value**.

### 9.2. Using CQL USING TIMESTAMP with a Bind Marker

You can pass the timestamp as a bound parameter in the CQL query:

```java
PreparedStatement withTimestamp = session.prepare("""
    UPDATE sdc_timestamp_lab.order_state_by_id
    USING TIMESTAMP ?
    SET status = ?
    WHERE order_id = ?
    """);

session.execute(
    withTimestamp.bind(
        1700000000000800L,
        "PAID",
        UUID.fromString("55555555-5555-5555-5555-555555555555")
    )
);
```

This sets the timestamp explicitly via `USING TIMESTAMP` in CQL. Do not simultaneously call `setQueryTimestamp(...)` on the same statement without a clear reason; **CQL `USING TIMESTAMP` takes higher precedence** according to the driver documentation.

### 9.3. Which Approach Should You Choose?

| Approach | Pros | Caveats |
|---|---|---|
| Do not set timestamp; use default generator | Simple, monotonic within a session | Does not guarantee system-wide ordering across multiple JVMs |
| `setQueryTimestamp(micros)` | Separates timestamp from CQL, easy to bind/configure | Requires careful management of units and timestamp source |
| CQL `USING TIMESTAMP ?` | Explicit directly in the query, convenient for debugging | Cannot be freely combined with LWT and certain special statements |
| ServerSideTimestampGenerator | Coordinator decides timestamp | Clock skew between coordinators remains a risk |
| Custom TimestampGenerator | Controls ordering by custom rules | Easy to produce future/stale timestamps causing lost updates |

**Do not resolve business conflicts by always setting a huge timestamp.** A future timestamp will shadow normal mutations for a long time, making the application appear as if "new data cannot be saved" even though writes succeed.

## 10. Spring Data Cassandra: WriteOptions and Entity Mapping

### 10.1. Declaring the Entity

Example `OrderState.java` matching the `order_state_by_id` table:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_state_by_id")
public class OrderState {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("note")
    private String note;

    @Column("business_updated_at")
    private Instant businessUpdatedAt;

    public OrderState() {
    }

    public OrderState(
        UUID orderId, String status,
        String note, Instant businessUpdatedAt
    ) {
        this.orderId = orderId;
        this.status = status;
        this.note = note;
        this.businessUpdatedAt = businessUpdatedAt;
    }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public String getNote() { return note; }
    public void setNote(String value) { note = value; }

    public Instant getBusinessUpdatedAt() { return businessUpdatedAt; }
    public void setBusinessUpdatedAt(Instant value) {
        businessUpdatedAt = value;
    }
}
```

Assume Spring Boot's `CqlSession` is connected to the default keyspace `sdc_timestamp_lab`. The name `order_state_by_id` only maps the table name and does not auto-create the keyspace or run migrations.

### 10.2. InsertOptions.timestamp(long)

In Spring Data Cassandra 4.5, `InsertOptions.builder()` provides `timestamp(long)`, inherited from `WriteOptions.WriteOptionsBuilder`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.InsertOptions;

public class OrderStateInsertService {

    private final CassandraTemplate template;

    public OrderStateInsertService(CassandraTemplate template) {
        this.template = template;
    }

    public boolean saveWithWriteTimestamp(
        UUID orderId, String status, long writeTimestampMicros
    ) {
        OrderState entity = new OrderState(
            orderId, status, "example", Instant.now()
        );

        InsertOptions options = InsertOptions.builder()
            .timestamp(writeTimestampMicros)
            .build();

        EntityWriteResult<OrderState> result =
            template.insert(entity, options);

        return result.wasApplied();
    }
}
```

**Do not interpret `result.wasApplied() == true` as "the `status` value just won LWW."** For a mutation **without `IF`**, the driver's `wasApplied()` is normally `true` by unconditional statement semantics. It **does not check** whether the row existed beforehand or whether this write timestamp is the highest across all versions of the cell.

To know the currently readable value, run a `SELECT` with an appropriate consistency level and inspect `WRITETIME(status)` when diagnosing. Even after `SELECT`, another concurrent write can still arrive.

### 10.3. UpdateOptions.timestamp and DeleteOptions.timestamp

The corresponding builders offer the same capability:

```java
import org.springframework.data.cassandra.core.UpdateOptions;
import org.springframework.data.cassandra.core.DeleteOptions;

UpdateOptions updateOptions = UpdateOptions.builder()
    .timestamp(1700000000000900L)
    .build();

DeleteOptions deleteOptions = DeleteOptions.builder()
    .timestamp(1700000000001000L)
    .build();
```

These can be passed to overloads such as `template.update(entity, updateOptions)` or `template.delete(entity, deleteOptions)`. However:

- An entity update can generate mutations across **multiple fields** depending on mapping and null handling; the same timestamp may be applied to all affected cells.
- Do not load a partial projection into an entity and then run a full entity update if that could write or delete unintended fields.
- If you only need to update **one column**, prepared CQL as in Section 9 lets you control exactly which field is mutated.
- Setting timestamps manually must be consistent across every write path; if `repository.save` still uses the default generator, hard-to-control conflicts can arise.

`WriteOptions.timestamp(Instant)` is also provided in Spring Data 4.5; this API accepts an instant and converts it to a write timestamp by convention. When you need units to be explicit in contention-sensitive code, `timestamp(long)` paired with a `Micros` variable suffix helps avoid mistakes.

### 10.4. CassandraRepository.save Has No Built-In "Latest Version" Concept

`CassandraRepository.save(entity)` writes the entity using default mapping. It **does not automatically block** writes when the in-memory entity was loaded from a stale version, unless you configure an appropriate optimistic locking or conditional mutation mechanism.

Example with two services:

1. Both read `status = CREATED`.
2. Service A saves `PAID`.
3. Service B (still holding the old object) saves `CANCELLED`.
4. Cassandra uses the timestamps of the respective mutations to decide the winning value.

If business rules forbid B from overwriting a paid order, **LWW is not sufficient protection**. You need a version comparison or state condition at update time.

## 11. LWT: When Must You Check Conditions Instead of Just Looking at Timestamps?

### 11.1. Lost Update Example from Unconditional Read-Then-Write

A `SELECT` followed by an unconditional `UPDATE` without `IF` is not a transaction:

```text
A reads status = CREATED
B reads status = CREATED
A UPDATEs status = PAID (ts = 300)
B UPDATEs status = CANCELLED (ts = 400)
LWW result: CANCELLED
```

If business rules prohibit cancelling after payment, this outcome is **business-incorrect** even though it follows LWW rules.

### 11.2. Conditional Update with IF status = ...

Use CQL LWT:

```sql
UPDATE sdc_timestamp_lab.order_state_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF status = 'CREATED';
```

On an actual table, if `status` is no longer `CREATED`, the statement returns `[applied] = false`, and the conditional mutation **is not applied**.

A version-based CAS statement can be even clearer:

```sql
-- Requires a version int column in the schema to apply this example.
ALTER TABLE sdc_timestamp_lab.order_state_by_id
ADD version int;

UPDATE sdc_timestamp_lab.order_state_by_id
SET status = 'PAID', version = 2
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

**Practical note:** If you add `version` to a table that already has rows, existing version values are typically **null**. To run `IF version = 1`, you must initialize valid versions and standardize all write paths; do not run `ALTER`/backfills blindly in production.

LWT evaluates the condition near write time and returns an applied flag. It incurs higher coordination overhead (Paxos/serial consistency) than regular writes; use it for **invariants that must be protected**, not for every mutation regardless of need.

### 11.3. Do Not Use Custom USING TIMESTAMP with LWT

Cassandra **does not allow custom timestamps** in conditional mutations. The following example is **invalid**:

```sql
-- Invalid: USING TIMESTAMP is not allowed on conditional updates.
UPDATE sdc_timestamp_lab.order_state_by_id
USING TIMESTAMP 1700000000000999
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF status = 'CREATED';
```

With the Java driver, when a conditional statement uses LWT, client-generated timestamps are **ignored** and the server assigns a timestamp appropriate for the protocol. Never combine LWT with `setQueryTimestamp(...)` assuming your custom value will determine the outcome.

This is a major distinction between:

- **Regular writes:** use LWW by write timestamp; accept concurrent updates according to reconciliation rules.
- **Conditional writes:** evaluate `IF` under the LWT protocol; require handling `wasApplied()` and a different retry policy.

### 11.4. Read/Write Consistency Differs from Serial Consistency

LWT involves both the **regular consistency level** and **serial consistency** (`SERIAL`/`LOCAL_SERIAL`) depending on driver configuration and replication. Do not raise `LOCAL_QUORUM` and assume LWT is enabled. Only CQL statements with `IF` (or Spring Data APIs that generate `IF`) perform conditional updates.

## 12. Clock Skew: A Subtle Cause of "Lost Updates"

### 12.1. A Client Assigns a Future Timestamp

Suppose Service A's clock runs **10 minutes fast** and writes:

```text
status = PAID, write timestamp corresponding to 10:10
```

Service B has an accurate clock and writes 30 seconds later:

```text
status = SHIPPED, write timestamp corresponding to 10:00:30
```

Under LWW, `PAID` still wins because A's timestamp is **larger**, even though B actually sent its write later. Normal writes from B may continue to be shadowed for some time until real wall-clock time catches up.

**Consequence:** the application may receive acknowledgments for new writes while subsequent reads still show old values. This is a sign to inspect clocks, timestamp sources, and `WRITETIME`.

### 12.2. Monotonicity Within One Session Is Not Enough Cluster-Wide

`AtomicTimestampGenerator` guarantees increasing timestamps within one session, but:

- Service A's session and Service B's session **do not share the same counter**.
- The OS clock can jump after an NTP correction, VM pause, snapshot, or time-sync failure.
- An instance restart can reset the internal counter.
- ETL/import jobs that set `USING TIMESTAMP` from historical event times can be shadowed by newer values.

Therefore, you need **NTP/chrony**, drift alerting, uniform clock configuration, and a consistent timestamp policy across services.

### 12.3. Future Timestamps in Imports/Backfills

An import job can accidentally misconvert milliseconds/microseconds or pick an extremely large future timestamp. A single faulty write can **mask normal writes** for a very long time.

Example:

```text
import uses 2_000_000_000_000_000 microseconds (future)
normal app uses ~1_7xx_... microseconds
=> import can keep beating updates on the same cell
```

Remediation requires identifying affected columns/keys, planning a **controlled fix using a valid mutation with a timestamp higher than the winning version**, and fixing the timestamp generator/source. Do not endlessly issue ever-larger timestamps as an automatic "patch"; avoid creating an escalating future-timestamp loop.

## 13. Retries, Timeouts, Idempotence, and Batches

### 13.1. A Timeout Does Not Tell You Whether the Mutation Was Applied

In Cassandra, a write can reach the coordinator/replicas while the client times out before receiving the response. On retry:

- If you resend the **same value with the same write timestamp**, the mutation is generally idempotent for regular cells.
- If the driver assigns a **new timestamp** on each retry, LWW ordering can change, especially if another write occurred in between.
- With conditional writes/LWT, a retry can observe `[applied] = false` even though the first attempt actually succeeded — requiring an idempotency key/operation ID and reconciliation.
- Counter increments are not idempotent in this way; do not apply regular-cell write rules to counters.

Do not call `wasApplied()` on an **unconditional write** to conclude "the row changed state as intended." Read/reconcile when the business logic requires it and avoid unbounded retries.

### 13.2. Batches Are Not Sequential Logic Execution Order

In a `BEGIN BATCH ... APPLY BATCH` without per-statement timestamps, multiple mutations can receive the **same write timestamp**. If statements compete on the same cell, tie-breaking rules can produce a result **different from the statement order written in the batch**.

Illustrative example requiring caution:

```sql
BEGIN BATCH
    UPDATE sdc_timestamp_lab.order_state_by_id
    SET status = 'alpha'
    WHERE order_id = 22222222-2222-2222-2222-222222222222;

    UPDATE sdc_timestamp_lab.order_state_by_id
    SET status = 'zulu'
    WHERE order_id = 22222222-2222-2222-2222-222222222222;
APPLY BATCH;
```

Do not treat batches as a tool to "execute the first UPDATE then the second UPDATE in business order." If ordering/conditions are needed, design explicit timestamps or an appropriate CAS mechanism, and remember that batches **are not multi-table/multi-partition SQL transactions**.

### 13.3. Idempotency and Event Ordering

An event pipeline might receive:

```text
event#102: status = PAID
event#101: status = CREATED  (arrives later due to retry)
```

If you only use the wall-clock timestamp when the consumer processes the message, `event#101` arriving later can win even though `event#102` is logically newer. To preserve **business event order**, you need a trusted version/sequence or CAS, not simply the time the consumer received the message.

A common approach is:

1. Store a reliable `version`/`event_sequence` per aggregate.
2. Accept updates only when the **expected version** matches.
3. Write the new state and the new version in the **same conditional mutation**.
4. Handle retries/idempotency by event ID and reconcile failed states.

## 14. Observing Write Timestamps via CQL, Driver, and Logs

### 14.1. WRITETIME on Live Columns

```sql
SELECT status, note,
       WRITETIME(status) AS status_write_ts,
       WRITETIME(note) AS note_write_ts,
       TTL(status) AS status_ttl
FROM sdc_timestamp_lab.order_state_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Distinguish clearly:

- `WRITETIME(status)`: the write time of the **currently read value** of the `status` column, in microseconds.
- `TTL(status)`: remaining seconds until the column expires if it has a TTL.
- `business_updated_at`: business data inside the column, not metadata of `status`.

`WRITETIME` cannot be used on **primary key columns** such as `order_id`, and does not support all special types/selectors in the same way. For multi-cell collections/UDTs, Cassandra versions may offer `WRITETIME`/`MAXWRITETIME` per element; this lesson illustrates regular scalar columns to avoid confusion.

### 14.2. Do Not Use WRITETIME as an Audit Log

`WRITETIME` reports metadata for the current live value. It **does not** record:

- Mutations that were discarded by LWW.
- Which user or service sent the mutation.
- The actual response/timeout order.
- History of tombstones that have been compacted.
- Whether business rules were satisfied.

For auditing, design a dedicated event log/history table with sufficiently informative keys, business timestamps, and a trusted origin source.

### 14.3. Checklist When an UPDATE "Succeeded but Data Didn't Change"

1. Confirm the exact **partition key** and updated row using `SELECT ... WHERE order_id = ...`.
2. Check whether the CQL query uses `USING TIMESTAMP` or whether the driver/Spring Data sets a timestamp manually.
3. Read `WRITETIME(column)` of the currently winning value.
4. Check microsecond/millisecond units, clock synchronization, and timestamp generator configuration.
5. Check whether a **tombstone** with a higher timestamp is shadowing the value; remember `WRITETIME` does not reveal deleted tombstones.
6. Check whether updates from another service or a backfill job are competing on the same cell.
7. Review consistency levels, replica lag, timeouts/retries; do not assume all reads converge instantaneously.
8. For critical invariants, evaluate whether LWT/version checks are needed instead of timestamps assigned independently by multiple services.

Do not enable cluster-wide tracing or log raw customer payloads just to investigate timestamps. Use appropriately masked keys/operation IDs, latency metrics, and a dedicated set of test UUIDs in an isolated environment.

## 15. Common Misconceptions

| Claim | Reality |
|---|---|
| "Last-write-wins means the request that reaches the server last." | The **largest timestamp** wins, not necessarily the last request to arrive. |
| "Write timestamp is the same as an `updated_at timestamp` column." | Two different concepts; write timestamp is cell metadata, while `updated_at` is a business value. |
| "`USING TIMESTAMP` takes milliseconds." | No: it takes **microseconds** since Unix epoch. |
| "Java driver 4.x always lets the server assign timestamps." | By default, the driver uses client-side `AtomicTimestampGenerator`; server-side can be configured. |
| "A monotonic timestamp generator guarantees ordering across all microservices." | It guarantees ordering within the generator/session scope; it is not a global clock/sequence. |
| "A row has exactly one timestamp." | Different columns can have different timestamps. |
| "Writing with a lower timestamp is still a newer update because the response succeeded." | A mutation can be acknowledged yet **fail to beat the current version**. |
| "Equal timestamps favor the statement executed later." | Deterministic tie-breaking applies, not request execution order. |
| "DELETE immediately removes bytes permanently." | DELETE writes a **tombstone**; compaction/repair manages the storage lifecycle. |
| "`WRITETIME` gives the history of every UPDATE." | It returns metadata for the currently live value, not an audit log. |
| "Raising the consistency level prevents lost updates." | Consistency levels do not provide CAS or business version checks. |
| "Setting a manual timestamp on LWT is valid." | Conditional mutations **do not allow custom timestamps**. |
| "A CAS retry returning false means the first request failed." | The first request may have succeeded before timing out. |
| "The latest `updated_at` guarantees every field is the latest." | Fields may be written separately with different timestamps. |
| "Larger future timestamps are safer." | They can shadow all subsequent normal writes for a long time. |

## 16. Practice Exercises

### Exercise 1 — Predict the Winning Value

Same `status` column, two mutations:

```text
A: 'PAID', write timestamp = 1700000000000500
B: 'CANCELLED', write timestamp = 1700000000000400
```

B reaches the coordinator after A, and both are acknowledged.

**Question:** What status is read after reconciliation?

**Answer:** `PAID`, because `...0500` is greater than `...0400`. Arrival order is not the selection rule.

### Exercise 2 — Distinguish Write Timestamp and Business Timestamp

A row has:

```text
business_updated_at = 2026-11-25T10:00:00Z
WRITETIME(status)    = 1700000000000100
```

**Question:** Why is there no contradiction?

**Answer:** The business column holds an application-supplied business point in time; `WRITETIME` holds mutation timestamp metadata in microseconds. The two fields are independent.

### Exercise 3 — Two Cells, Two Timestamps

```text
status='PAID', timestamp=300
note='Confirmed', timestamp=250
status='SHIPPED', timestamp=350
```

**Question:** What values does the final row contain?

**Answer:** `status='SHIPPED'` and `note='Confirmed'`. The two cells are reconciled independently.

### Exercise 4 — Tie-Break

Two mutations write to the same `status` cell with the same timestamp, one with `'alpha'` and one with `'zulu'`.

**Question:** Given two regular live ASCII text values, which value takes precedence? Should this rule be used to prioritize business statuses?

**Answer:** `'zulu'` normally has larger bytes and therefore wins. Never use this tie-breaker to represent business workflows.

### Exercise 5 — Tombstones

A `note` is written with timestamp `500`. Then `DELETE note` runs with timestamp `600`, and `UPDATE note='old'` runs with timestamp `550`.

**Question:** Will `old` appear?

**Answer:** No, the tombstone at timestamp `600` shadows the value at timestamp `550`. To write new data, you need a mutation with a timestamp higher than the tombstone (and valid per business rules).

### Exercise 6 — Spot the Unit Bug

Code:

```java
long writeTimestamp = System.currentTimeMillis();

BoundStatement statement =
    prepared.bind(status, orderId)
        .setQueryTimestamp(writeTimestamp);
```

**Question:** What is the bug?

**Answer:** `System.currentTimeMillis()` returns milliseconds, whereas `setQueryTimestamp(long)` expects microseconds. You need an appropriate timestamp source or intentional unit conversion; in most cases, let the driver's default generator handle it rather than generating manually.

### Exercise 7 — Hands-On CQL

Create the `order_state_by_id` table and run the commands in Section 6 in exact order. After each `UPDATE`, record `status`, `note`, and `WRITETIME(...)`. Explain why the `CANCELLED` statement with a smaller timestamp does not beat `PAID`.

### Exercise 8 — Two Services with Clock Skew

Service A is 5 minutes fast; Service B uses accurate time. B writes 10 seconds after A, but B's timestamp is smaller.

**Task:** Propose three preventive measures.

**Hint:** Synchronize NTP/chrony and monitor drift; do not arbitrarily mix client/server timestamp policies; use CAS/versioning for critical invariants instead of relying solely on LWW.

### Exercise 9 — Compare Consistency and LWT

Two requests both read status `CREATED` and try to transition to two different statuses. Should you just raise write consistency from `ONE` to `QUORUM` to prevent lost updates?

**Answer:** No. Write consistency does not check the current version. If one request must be rejected after the other changes the status, use `IF status = 'CREATED'` or `IF version = expectedVersion` (LWT) and check `[applied]`.

### Exercise 10 — Batches and Equal Timestamps

A batch contains two `UPDATE`s on the same column without per-statement timestamps.

**Question:** Can you rely on statement order inside the batch to predict the final value?

**Answer:** It is unsafe. The mutations can share the same timestamp and be resolved by tie-breaking rather than statement order. Design explicit ordering/CAS if business logic requires it.

### Exercise 11 — Incident Review

An import job used a future timestamp; subsequent UPDATEs all return success, yet the value never changes.

**Task:** Create an investigation plan:

1. Pick a sample primary key and compare `WRITETIME`.
2. Inspect the timestamp generator and any `USING TIMESTAMP` code.
3. Check clock skew, the import job, and retries.
4. Propose a controlled migration/fix without setting endlessly larger timestamps.
5. Write a regression test to guard against microsecond/millisecond unit mistakes.

## 17. Self-Check Questions

1. **What factor does LWW select by?** The largest write timestamp on the same cell/relevant mutation.
2. **What is the unit of `USING TIMESTAMP`?** Microseconds since Unix epoch.
3. **What is the common internal unit of a CQL `timestamp` column?** Milliseconds since epoch.
4. **Is the write timestamp the time the last HTTP request arrived?** No.
5. **Can a single row contain cells with different timestamps?** Yes.
6. **What happens if two writes have equal timestamps on the same cell and one is a tombstone?** The tombstone takes precedence over a regular live value.
7. **Does `WRITETIME(status)` return the history of all writes?** No, only the metadata of the currently read value.
8. **Can you call `WRITETIME(order_id)` if `order_id` is the primary key?** No.
9. **Where does driver 4.x get timestamps by default?** Client-side `AtomicTimestampGenerator`, unless configured otherwise.
10. **Does a monotonic timestamp generator guarantee cluster-wide ordering?** No; its scope is the generator/session, not every JVM/cluster.
11. **Why can a write succeed without changing the read value?** Its timestamp is lower than the currently winning cell or tombstone.
12. **Do consistency levels change the LWW rule?** No.
13. **Does LWT with `IF` use a custom `USING TIMESTAMP`?** No.
14. **Why must clocks be synchronized?** Clock skew can give an older write a higher timestamp and shadow a newer write.
15. **Which function inspects a live column's remaining TTL?** `TTL(column)`, in seconds.
16. **When should you use CAS/versioning?** When you need to protect business invariants and prevent stale writes/lost updates.
17. **Are future timestamps dangerous?** Yes, they can shadow subsequent normal mutations for a long time.
18. **Do counter increments behave like regular-cell LWW?** No; counters have their own semantics.
19. **Should `CassandraRepository.save` be treated as a default CAS?** No, not without appropriate optimistic locking/conditional updates.
20. **What should you check first when an UPDATE succeeds but the value does not change?** The primary key, write timestamp source, `WRITETIME`, and concurrent writes/clock skew.

## 18. Summary

- **Write timestamp** is **microsecond**-resolution metadata attached to a mutation/cell, distinct from a CQL `timestamp` column holding a business point-in-time value.
- For regular cells, Cassandra uses **last-write-wins by the largest timestamp**, not by the last request sent or completed; columns in the same row can have different timestamps.
- **Equal timestamps** follow deterministic tie-breaking: tombstones take precedence over live values, and regular live values compare bytes so replicas converge.
- `DELETE` writes a **tombstone**; TTL also transitions values into an expired/deleted storage state. `WRITETIME` is useful for inspecting live values but is not an audit log.
- Timestamps can come from **CQL `USING TIMESTAMP`**, **Statement.setQueryTimestamp**, the **driver generator**, or the **coordinator**. Driver 4.x defaults to a per-session monotonic generator, which does not guarantee ordering across all microservices.
- Spring Data Cassandra's `InsertOptions`, `UpdateOptions`, and `DeleteOptions` support write timestamps; `wasApplied()` on an unconditional mutation **does not prove the value won**.
- **Clock synchronization**, a consistent timestamp policy, idempotency, and proper retry handling are critical operational requirements.
- When business logic requires **preventing overwrites of changed state**, use **LWT/conditional writes with version/state checks**; custom timestamps are not allowed on conditional mutations.
- Measure and verify using CQL with specific primary keys, `WRITETIME`, clock-drift logs, metrics, and integration tests, avoiding arbitrary future timestamps to patch incidents.

## References

1. [Apache Cassandra — Dynamo Architecture / Data Versioning](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html): mutation timestamps, per-cell LWW, clocks, and replica convergence.
2. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `USING TIMESTAMP`, `USING TTL`, `DELETE`, `BATCH`, `WRITETIME`, and `TTL`.
3. [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html): `timestamp` column representation and millisecond/microsecond differences.
4. [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html): tombstones, `gc_grace_seconds`, and zombie data.
5. [Apache Cassandra — Compaction Overview](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html): multiple cell versions in SSTables and reconciliation.
6. [Apache Cassandra Java Driver 4.19 — Query Timestamps](https://apache.github.io/cassandra-java-driver/4.19.0/core/query_timestamps/): timestamp source precedence, `AtomicTimestampGenerator`, `setQueryTimestamp`, server-side generator, and prohibition of custom timestamps on LWT.
7. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): prepared CQL and bound parameters.
8. [Spring Data Cassandra 4.5 — InsertOptions Builder API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/InsertOptions.InsertOptionsBuilder.html): `timestamp(long)` and `timestamp(Instant)`.
9. [Spring Data Cassandra 4.5 — UpdateOptions Builder API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/UpdateOptions.UpdateOptionsBuilder.html): timestamp and `ifCondition`.
10. [Spring Data Cassandra 4.5 — DeleteOptions Builder API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/DeleteOptions.DeleteOptionsBuilder.html): timestamp on delete operations.
11. [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): entity write operations and write options.
12. [DataStax — Query timestamps in Cassandra drivers](https://docs.datastax.com/en/dse/6.9/drivers/timestamps.html): timestamp/tombstone resolution rules and value tie-breaking.
