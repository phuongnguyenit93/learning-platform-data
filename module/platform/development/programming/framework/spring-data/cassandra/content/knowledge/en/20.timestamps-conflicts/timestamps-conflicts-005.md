# Impact of Clock Skew Across Writers

In **Spring Data Cassandra**, a `repository.save(...)`, `CassandraTemplate.update(...)`, or `UPDATE` via `CqlTemplate` can be executed concurrently by multiple application instances, batch jobs, or services running in different datacenters. When they write to **the same cell**, Apache Cassandra needs a rule to determine which version takes effect. A key part of that rule is the **write timestamp**.

A common point of confusion: Cassandra normally resolves writes using **last-write-wins based on the mutation's timestamp**, rather than simply picking whichever request reached the server last. If clocks drift across writers, a write that arrives **later in real life** can carry a **smaller** timestamp and therefore be shadowed by older data even though the write operation returned success.

This lesson belongs to the **Timestamps and Conflicts** chapter and focuses on the effects of *clock skew* on Cassandra data: how to distinguish a cell's write timestamp from a `timestamp` column, where write timestamps originate, cases where a writer's clock runs fast or slow, effects on `UPDATE`, `DELETE`, and TTL, and how to design Spring Data Cassandra applications to reduce risk in distributed systems.

## 1. First: Two Different "Timestamp" Concepts

In Cassandra, the same word `timestamp` can refer to **two completely different kinds of data**:

| Concept | What does it represent? | Unit / Characteristics | Does it resolve write conflicts? |
| --- | --- | --- | --- |
| CQL `timestamp` column | A business point in time, e.g., `occurred_at`, `updated_at` | Epoch instant at **millisecond** precision; Java typically maps to `Instant` | **Not automatically**, unless the app also uses that time to set the write timestamp |
| **Write timestamp** of a mutation/cell | Cassandra metadata used to reconcile competing writes | Numeric value in **microseconds** since Unix epoch in CQL interfaces | **Yes**, governs which value survives |

For example, an `updated_at timestamp` column may store `2026-11-25T10:00:00Z`, while the cell's `WRITETIME(status_code)` metadata carries a different timestamp supplied by the driver or coordinator.

**Do not treat `ORDER BY updated_at DESC` as Cassandra's conflict resolution mechanism.** It is simply a result-sorting request when permitted by the schema/query. Cassandra reconciles replicas of a cell by write timestamp and tie-breaking rules, regardless of what business column is named `updated_at`.

## 2. Same Key, Multiple Writers: What Happens?

Suppose an application tracks order status by tenant and day:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id    text,
    order_day    date,
    order_id     uuid,
    status_code  text,
    updated_at   timestamp,
    updated_by   text,
    PRIMARY KEY ((tenant_id, order_day), order_id)
);
```

`(tenant_id, order_day)` is the **composite partition key**, and `order_id` is the clustering column. All examples below operate on the same row — the same three key components.

Imagine two application instances:

- **Writer A:** OS clock runs **5 minutes fast**.
- **Writer B:** clock is reasonably accurate.
- A updates `status_code = 'PAID'` at 10:00 real time; because of clock skew, A's mutation carries a timestamp corresponding to 10:05.
- B updates `status_code = 'REFUNDED'` at 10:01 real time; B's mutation carries a timestamp corresponding to 10:01.

```mermaid
sequenceDiagram
    participant A as Writer A (+5 min)
    participant C as Cassandra
    participant B as Writer B (accurate clock)
    Note over A,B: Both writers update the same status_code cell
    A->>C: At 10:00 real time: PAID, write timestamp 10:05
    C-->>A: ACK per consistency level
    B->>C: At 10:01 real time: REFUNDED, write timestamp 10:01
    C-->>B: ACK per consistency level
    Note over C: On timestamp reconciliation: PAID 10:05 > REFUNDED 10:01
    Note over C: Observed status remains PAID
```

Business intuition says `REFUNDED` is the newer action. Yet Cassandra's timestamp reconciliation **has no knowledge of real-world business order**; it compares timestamps. Consequently, A's write from "the future" can dominate for several minutes until another mutation on the same cell arrives with an even larger write timestamp.

**Important:** Cassandra can ACK both writes. An ACK means the mutation satisfied the **consistency level** and write path; it **does not promise** that the mutation will be the post-reconciliation winner if a version with a higher timestamp already exists.

## 3. Last-Write-Wins Actually Means "Largest Timestamp Wins"

Cassandra does not rely on a trusted global clock or total transaction ordering across all nodes to decide which write is "last." For regular cell values, mutations targeting the same key/column are reconciled by **write timestamp**; a mutation with a larger timestamp takes precedence over one with a smaller timestamp.

When timestamps are **equal**, Cassandra also applies deterministic rules (including deletion precedence and internal value comparison), so **two writes with the same timestamp are never preserved sequentially in arrival order**. Nor does an unconditional `UPDATE` provide compare-and-set protection.

### 3.1. CQL Example with Explicit Timestamps to Show the Rule Clearly

In CQL, you can specify a **microsecond** write timestamp with `USING TIMESTAMP` on supported statements. These two statements illustrate the same row:

```sql
-- Writer A: high timestamp, corresponding to a fast clock.
UPDATE orders_by_tenant_day
USING TIMESTAMP 1800000300000000
SET status_code = 'PAID'
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;

-- Writer B executes AFTER A, but carries a lower timestamp.
UPDATE orders_by_tenant_day
USING TIMESTAMP 1800000060000000
SET status_code = 'REFUNDED'
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

With no other mutations, the reconciled `status_code` with the larger timestamp is `PAID`, even though B ran afterward. These numbers are **illustrative timestamps**, not production data; do not copy hardcoded timestamps into a real application.

Inspect the cell:

```sql
SELECT status_code, WRITETIME(status_code) AS status_write_us
FROM orders_by_tenant_day
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

`WRITETIME(status_code)` displays the cell's write timestamp in **microseconds** for supported cell types. Do not call `WRITETIME` on primary keys; collections, counters, and deleted data also have specific visibility and syntax constraints. This function is a **diagnostic** tool, not a way to define business order.

### 3.2. Timestamps Are Per-Cell Metadata, Not Necessarily Per-Row

A Cassandra row can consist of cells written at different times. For example:

```sql
UPDATE orders_by_tenant_day
SET updated_by = 'billing-service'
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

If this mutation has a larger write timestamp, `updated_by` can show the author of the newer write while `status_code` retains `PAID` from writer A. A row can temporarily contain **a combination of attributes that do not align semantically**, even though each cell obeys its own reconciliation rule.

Do not treat an `updated_at` field as a "row-wide version" if attributes can be updated independently. If business logic requires transitioning state together with version information conditionally, design a consistency mechanism at the business layer.

## 4. Who Generates the Write Timestamp?

Several sources can provide the write timestamp depending on the CQL query, Java Driver configuration, and data access layer:

| Timestamp source | Typical case | Where clock skew affects it |
| --- | --- | --- |
| `USING TIMESTAMP <microseconds>` | Application specifies explicit CQL timestamp | Application-side clock or value-generation logic |
| Statement timestamp from Java Driver | `setQueryTimestamp(...)`, driver timestamp generator | Clock of host running driver or generator rules |
| Coordinator-assigned timestamp | Request carries no client timestamp and server generates one | Clock of the coordinator node handling the mutation |
| Sync/CDC/replay pipeline with origin timestamp | Restoring or replaying changes from another source | Origin timestamp may be older/newer than current data |

**Do not assume Cassandra always uses the server node's clock.** Depending on configuration, Java Driver 4 can use a **client-side timestamp generator**. In that case, having well-synced NTP on Cassandra nodes is not enough if application pods/hosts have skewed clocks.

Conversely, if the server generates timestamps, clock skew between coordinators in different regions can cause similar conflicts. Always verify the **actual timestamp source** on a given write path, not just a method name like `save` or `insert`.

### 4.1. A "Monotonic" Timestamp Generator Is Not a Cluster-Wide Clock

The driver can provide a timestamp generator that tries to emit increasing values even when multiple operations occur closely on **one instance**. That reduces duplicate-timestamp collisions within that generator's scope, but **creates no total order across hosts/pods/services**.

Java's `System.nanoTime()` measures elapsed time and is **not a Unix epoch timestamp**, so never pass it directly as a CQL write timestamp. `Instant.now()` / system clocks can produce epoch timestamps, but precision and clock skew must be controlled; multiplying `System.currentTimeMillis()` by 1000 does not create genuine microsecond precision.

## 5. What Kinds of Bugs Does Clock Skew Cause?

### 5.1. Newer Writes Shadowed by an Older Write with a Future Timestamp

This is the main scenario of this lesson. Writer A, skewed +5 minutes, writes a cell with a future timestamp. Five subsequent updates from another writer carry lower timestamps and may **produce no observable change on reads**.

If the application looks only at HTTP responses or Cassandra ACKs, it may assume every update was applied. Therefore, for critical fields, verify **post-write values**, write-timestamp metadata during investigation, and event-stream reconciliation.

### 5.2. Old Pipeline Writes Replayed with Overly Large Timestamps

A replay/backfill job risks not only writing "old data," but also assigning **write timestamps out of sync with business order**. If replay uses a skewed clock or preserves faulty source timestamps, it can overwrite newer data from the primary system.

Conversely, replaying with timestamps older than the current cell can finish without error yet **cause no visible change**. Backfill procedures must explicitly specify timestamp selection and precedence rules between historical and live data.

### 5.3. Concurrent Writes from Two Regions and Two Services

Better NTP synchronization does not completely eliminate logical races: two services can still update the same cell almost simultaneously. Over a distributed network, request arrival order at coordinators need not match business action order. Clock skew simply **makes the risk larger and less predictable**.

For instance, `payment-service` marks an order `PAID` while `refund-service` marks it `REFUNDED`. If refunds are only valid after payment, enforce **conditional state transition rules** instead of relying solely on the largest timestamp.

### 5.4. Mixing Write Timestamps Across Multiple Columns

Even when two columns are updated "around the same time," competing mutations or partial field updates can leave `status_code`, `updated_at`, and `updated_by` from different logical generations. Relying on an `updated_at timestamp` column to assume all cells came from the same write is unsafe.

## 6. `DELETE` and Tombstones: Clock Skew Can Be Even More Dangerous

In Cassandra, `DELETE` does not merely erase bytes immediately. It writes a deletion marker (*tombstone*) so replicas converge and avoid resurrecting deleted data from a replica that missed the delete.

Example deleting an order's status:

```sql
DELETE status_code
FROM orders_by_tenant_day
USING TIMESTAMP 1800000060000000
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

If `status_code` was already written by writer A with timestamp `1800000300000000`, a deletion with a lower timestamp **loses** to that cell during reconciliation. The API may think it deleted the value while reads still return it.

Conversely, a tombstone with a timestamp **far in the future** can keep defeating subsequent valid writes in real time. Thus clock skew not only lets "old updates win," it can also leave **data hidden behind a deletion**.

**Do not blindly fix this by giving every `DELETE` a massive timestamp.** That can create future tombstones, making it difficult to write valid data later and increasing reconciliation risk. Fix the source of clock skew or the data pipeline rather than using fake timestamps to "override everything."

### 6.1. Do Not Confuse Tombstones with `null` / `UNSET`

- Writing `null` to a regular column in CQL normally means **deleting the cell**, creating a tombstone.
- **UNSET** on a statement parameter skips updating that column in the operation without creating a deletion.
- `DELETE` has a timestamp that competes with other writes; if lower than a winning live cell, the value may not vanish.

If a PATCH API does not distinguish "field omitted" from "explicitly clear field," clock skew bugs can compound with unintended tombstones. Design targeted updates and inspect the actual generated statements.

## 7. TTL and Expiration Time

Cassandra supports TTL (time to live) so data expires after a number of seconds. A mutation with TTL also carries a write timestamp for conflict resolution; whether a value is live or expired also depends on TTL metadata and Cassandra's timing rules.

```sql
UPDATE orders_by_tenant_day
USING TTL 86400
SET updated_by = 'retention-job'
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

**`86400` seconds is 24 hours**, not "until the end of the day in the user's time zone." Do not confuse TTL with an event `timestamp` or a `duration` with calendar month/day semantics.

Clock skew can affect how nodes compute/observe expiration times and how TTL mutations compete with other mutations. Because details depend on Cassandra version and write paths, **do not naively assume a future write timestamp extends TTL by that exact number of minutes**. Inspect `TTL(column)`, `WRITETIME(column)`, write source timestamps, and your Cassandra version when investigating.

```sql
SELECT updated_by,
       TTL(updated_by) AS remaining_ttl_seconds,
       WRITETIME(updated_by) AS updated_by_write_us
FROM orders_by_tenant_day
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
```

`TTL(column)` returns remaining TTL seconds for a matching cell when a TTL exists, while `WRITETIME` shows timestamp metadata. For expired/deleted data or cells without TTL, the result may be `null` or the row/value may no longer be visible. Do not use these functions in regular business APIs unless genuinely needed.

## 8. Does Read/Write Consistency Solve Clock Skew?

No. Consistency levels such as `LOCAL_ONE` and `LOCAL_QUORUM` determine how many replicas must respond to a read/write according to Cassandra's topology. They **do not compare state in business order** or fix a mutation carrying the wrong timestamp.

Suppose a single DC has RF=3:

| Write CL | Read CL | Theoretical replica intersection | Fixes clock skew? |
| --- | --- | --- | --- |
| `LOCAL_ONE` | `LOCAL_ONE` | No guaranteed overlap | **No** |
| `LOCAL_QUORUM` | `LOCAL_QUORUM` | With RF=3: `2+2>3`, overlaps | **No** |
| `LOCAL_ONE` | `LOCAL_QUORUM` | `1+2=3`, no guaranteed overlap | **No** |

With `LOCAL_QUORUM` writes and `LOCAL_QUORUM` reads, the application has stronger guarantees of observing **the winning value under Cassandra's rules** after a successful write in the same DC. Yet if a cell with a future timestamp is winning, the consistently read value can **still be business-incorrect**.

Distinguish clearly between:

1. **Replica consistency:** enough replicas participate in the operation and reconcile according to Cassandra's rules.
2. **Business ordering:** a `REFUNDED` transition must follow `PAID` regardless of which machine's clock is faster.

You can achieve the first while **failing** the second. Never adjust CL up or down to cure a state-transition modeling flaw.

### Cross-Datacenter Does Not "Pick the Right Clock"

Suppose writer A in `dc_east` and writer B in `dc_west` update the same partition. Replicas may receive mutations in different orders, and during reconciliation they still evaluate write timestamps and conflict rules. `LOCAL_QUORUM` in one DC does not create a global order across two DCs, nor does it turn a writer's skewed timestamp into an accurate one.

## 9. CQL and Java Driver 4: Intentional Control of Write Timestamps

In Java Driver 4, certain statements can accept a **query timestamp** in microseconds via the statement API. This is a low-level control to use very carefully.

Example when the application has a timestamp from a **controlled, trusted source**:

```java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderStatusWriter {
    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public OrderStatusWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare(
                "UPDATE orders_by_tenant_day " +
                "SET status_code = ? " +
                "WHERE tenant_id = ? AND order_day = ? AND order_id = ?");
    }

    public void setStatus(
            String statusCode, String tenantId, LocalDate orderDay,
            UUID orderId, long controlledWriteMicros) {

        if (statusCode == null || statusCode.isBlank()
                || tenantId == null || tenantId.isBlank()
                || orderDay == null || orderId == null) {
            throw new IllegalArgumentException("Missing data or key");
        }

        BoundStatement bound = updateStatus.bind(
                statusCode, tenantId, orderDay, orderId)
                .setQueryTimestamp(controlledWriteMicros);

        session.execute(bound);
    }
}
```

**This is a technical illustration, not a recommendation to set custom timestamps on every operation.** If `controlledWriteMicros` comes from a skewed clock or an unverified out-of-order old event, you are simply injecting the clock-skew problem into CQL even more explicitly.

Prefer managing a shared `CqlSession` and reusing `PreparedStatement`s for fixed query shapes. If the application uses `CassandraRepository` or `CassandraTemplate`, inspect which write path generates timestamps; never assume a single entity annotation controls all write timestamps.

### 9.1. Specifying CQL `USING TIMESTAMP`

A CQL-level option:

```sql
UPDATE orders_by_tenant_day
USING TIMESTAMP ?
SET status_code = ?
WHERE tenant_id = ? AND order_day = ? AND order_id = ?;
```

The first parameter must be a valid **microsecond** number, followed by the value and the **full primary key**. Never pass epoch milliseconds in the microsecond slot: wrong units push the timestamp far into the past, causing current writes to be overridden by newer cells.

**Do not assign timestamps from untrusted UI/client clocks.** When end users or multiple external systems emit events, event-time metadata can differ from write-time; if business order matters, model it explicitly.

### 9.2. Spring Data Cassandra and Auto-Generated Write Paths

A call such as:

```java
// record is an OrderRecord entity with complete keys and valid data.
repository.save(record);
```

... provides no contract that `record.getUpdatedAt()` is automatically used as the **Cassandra write timestamp**. Actual behavior depends on the repository/template, Java Driver, and configured options. `@Column("updated_at")` only maps a **data column**, not a cell-wide write timestamp synchronization mechanism.

When investigating, read `WRITETIME(status_code)` rather than inspecting `updated_at` alone; from there identify the producer, application version, and execution path generating timestamps.

## 10. When Business Order Matters: Do Not Rely Solely on Clocks

For log/telemetry-only events, architectures can accept **eventual consistency** and allow multiple writers. For critical state — payments, leases, permissions, inventory — the question is not just "which cell has the bigger timestamp?" but "which state transitions are permitted and who decides?"

### 10.1. Versioned State Records Controlled with LWT

One approach is using **lightweight transactions (LWT)** with version checks on a properly designed partition/row:

```sql
CREATE TABLE order_state_by_id (
    order_id      uuid PRIMARY KEY,
    status_code   text,
    version       bigint
);
```

Example updating only when the current version is 7:

```sql
UPDATE order_state_by_id
SET status_code = 'REFUNDED',
    version = 8
WHERE order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 7;
```

Cassandra returns a conditional result including the `[applied]` flag so the application knows whether the update succeeded. If another writer already changed the version, the statement does not apply and the service handles the conflict per business rules.

**LWT is not free.** It adds higher round-trip and consensus overhead than regular writes, so use it selectively where business invariants demand it. An `UPDATE IF version = ...` also does not check "only allow `REFUNDED` after `PAID`" on its own; the service must still validate the state machine and current data safely.

Specifically, **never mix custom `USING TIMESTAMP` with conditional updates/LWT** assuming that controls write order. Conditional statements have their own timestamp rules and restrictions; rely on conditional checks rather than crafting high timestamps to win.

### 10.2. Single Writer, Event Logs, and Idempotency

Other options may fit better depending on load:

- **Single writer per business key:** the same `order_id` is processed sequentially by one owning processor/partition, avoiding direct multi-producer races on `status_code`.
- **Ordered event log:** preserve event IDs, sequences/versions, or publisher-guaranteed order; use consumers with a clear replay policy to update Cassandra read models.
- **Idempotent updates:** an event or request carries a stable ID; retries must not create new business steps once already applied.
- **Reconciliation:** replay valid events and rebuild state per business rules if a read model conflicts or drifts out of sync.
- **Distinguish event-time and processing-time:** an event's `occurred_at` can arrive late; `processed_at` is processing time, and neither should serve as absolute order if clock sources are untrusted.

No single strategy replaces all business safeguards; choose based on SLA, writer count, contention rate, and operational cost.

## 11. Query-Driven Table Design Still Matters

Clock skew is a **write conflict resolution** problem; it does not eliminate the requirement that Cassandra tables be modeled **around queries**.

The `orders_by_tenant_day` table above supports reading by:

```sql
SELECT order_id, status_code, updated_at
FROM orders_by_tenant_day
WHERE tenant_id = ?
  AND order_day = ?
LIMIT 50;
```

This CQL query supplies the full partition key and reads rows within a day. However, if a service needs to find an order by `order_id` without knowing tenant/day, a dedicated lookup table or access pattern may be needed. `WRITETIME`, `LOCAL_QUORUM`, and timestamp generators **cannot create a search path for missing keys**.

For data bucketed by UTC day, writers and readers must share the same `order_day` rule; if a client host has a skewed date around midnight, it can even **write to the wrong day partition**, not just produce a wrong write timestamp. Compute day buckets from a clearly defined time source and validate at system boundaries.

### Two Independent Effects of Clock Skew

| Using the clock to... | Failure when skewed | Mitigation |
| --- | --- | --- |
| Generate Cassandra write timestamps | Older mutation beats later mutation | Align timestamp sources, avoid uncoordinated concurrent writers, use LWT/versions when needed |
| Compute `order_day` / day buckets | Writes/reads hit the wrong partition | Explicit UTC rule, reliable event-time source, validation |
| Store `updated_at` for display | UI shows nonsensical or inverted times | Track timestamp source, separate event-time and processing-time |
| Compute TTL / expiration | Expiration differs from expectations | Test with clock drift, monitor TTLs and historical data |
| Assign time-based sequences/IDs | ID order does not match business order | Use sequences/IDs with explicit domain guarantees |

## 12. Observing and Handling Clock Skew in Production

An effective troubleshooting process separates **clock errors** from **replication lag** and **business contention**.

### 12.1. Signals to Monitor

1. **Clock offset** of every host emitting mutations: app nodes, workers, CDC/backfill producers, and Cassandra nodes acting as coordinators.
2. NTP/chrony status or equivalent time-sync health; alert when offsets exceed operational thresholds.
3. `WRITETIME` of suspect cells compared against request times, system time, and writer traces.
4. Rate of successful ACKs where **post-write reads return unexpected values** on reconcilable flows.
5. Mutations to the same key from multiple producers, abnormal retries/replays, and state transitions violating the state machine.
6. Read/write timeouts, unavailable errors, p95/p99 latency, replica health, repair backlog, and tombstone volume.

Do not dump full sensitive payloads into logs. Log request IDs, authorized keys, producer IDs, source timestamps, write timestamps (when relevant), versions, and apply outcomes per security policy.

### 12.2. Steps to Investigate a Problematic Row

1. Confirm the **full primary key** of the suspect row and the exact keyspace/table.
2. Read `status_code`, `updated_at`, and `WRITETIME(status_code)`; align against producer timelines.
3. Determine whether timestamps are generated by the **driver** or **coordinator**, and whether `USING TIMESTAMP` or a replay pipeline is active.
4. Check clock offsets on the **exact host** that emitted the mutation. Healthy Cassandra nodes are not enough if an app producer has a skewed clock.
5. Check related `DELETE`/TTL operations and mutations with future timestamps.
6. If a business conflict occurred, determine the valid state from the source of truth / event log rather than blindly keeping the highest timestamp.
7. Apply a controlled remediation, test on representative data, and monitor writes/reads afterward.

**Do not fix incidents by issuing `USING TIMESTAMP 9999999999999999` wholesale.** An overly large or invalid timestamp makes future normal writes fail to apply; out-of-range values may even be rejected. Follow a repair/reconciliation runbook that evaluates timestamps and tombstones.

### 12.3. Preventing Risk Before It Happens

- Configure and monitor time sync on **both applications and Cassandra**; set alert thresholds and procedures to isolate severely skewed producers.
- Use a configured, verified timestamp generator; avoid ad-hoc timestamp generation across services.
- Never trust end-user/mobile client clocks for Cassandra write timestamps.
- Isolate backfill pipelines from hot traffic, rate-limit them, checkpoint progress, and enforce an approved overwrite policy.
- For sensitive status fields, use versioning/LWT or a single writer to protect invariants instead of relying solely on LWW.
- Test **±5-minute clock skew, disconnects, retries, replays, and UTC day rollovers** before deploying critical workflows.

## 13. Scenario Exercises

**Scenario A — Fast writer.** A writes `status_code='PAID'` at 10:00 real time with a clock running 5 minutes fast; B writes `'REFUNDED'` at 10:01 with an accurate clock. Both are ACKed. Which value can be observed after replicas converge?

**Suggested answer:** `PAID` can win because A's mutation carries write timestamp 10:05, higher than B's 10:01. An ACK does not mean B won in business order.

**Scenario B — Can Quorum save it?** Both A and B write at `LOCAL_QUORUM`, and a service reads at `LOCAL_QUORUM` in the same DC with RF=3. Can you conclude `REFUNDED` won?

**Suggested answer:** No. Quorum intersection lets reads observe the value reconciled by Cassandra's rules, **not business order**. A's future timestamp can still win.

**Scenario C — Ineffective delete.** A cell has write timestamp 2000 (units here are just comparable values). A newer `DELETE` in real time is written with timestamp 1900. Will the cell definitely disappear?

**Suggested answer:** No. A tombstone with a lower timestamp does not beat a live cell with a higher timestamp. Find what caused the skewed timestamp before deciding how to fix it.

**Scenario D — Reading `updated_at`.** The API displays `updated_at='10:01'`, while `WRITETIME(status_code)` corresponds to 10:05. Is Cassandra contradicting itself?

**Suggested answer:** Not necessarily. `updated_at` is business data of CQL type `timestamp` (milliseconds), while `WRITETIME` is write metadata for the `status_code` cell alone (microseconds). They can come from different sources or different mutations.

**Scenario E — Critical state transition.** Two services update order status; if `REFUNDED` must only occur after `PAID`, how should you design it?

**Suggested answer:** Use a state machine and appropriate concurrency protection, such as LWT with version/expected state or a single writer per `order_id`. Raising timestamps or CL alone is insufficient to protect invariants.

**Scenario F — Wrong bucket.** A worker uses `LocalDate.now()` in the host's timezone to set `order_day`; a reader computes the UTC date from `Instant`. What can happen near midnight?

**Suggested answer:** Writer and reader compute different partition keys, so data is written to a different day than the reader queries. Define a contract using UTC or a clearly specified business timezone rather than host defaults.

## Conclusion

In Apache Cassandra, **clock skew across writers** can give an older mutation a **larger write timestamp** and let it beat a later mutation, producing "write succeeded but update didn't show up," ineffective `DELETE`s, data hidden behind tombstones, or rows whose columns reflect different writes. **Microsecond write timestamps** are conflict-resolution metadata, distinct from CQL `timestamp` columns representing business instants in milliseconds.

With Spring Data Cassandra, **identify who generates timestamps -> synchronize and monitor clocks across all writers/coordinators -> separate business time from write order -> avoid uncontrolled concurrent writes to the same cell -> use versioning/LWT or a single writer for business invariants -> test retries, backfills, TTL, and consistency**. `LOCAL_QUORUM`, repositories, and templates do not fix clock skew on their own: correctness depends on data modeling, time sources, and update rules across the distributed system.
