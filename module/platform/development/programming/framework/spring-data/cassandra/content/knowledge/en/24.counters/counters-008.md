# Deleting, Recreating, and the Lifecycle of Counter Data

In **Apache Cassandra**, a `counter` column is used to **increment or decrement** a distributed count without requiring the application to read the current total and compute the new value itself. It is useful for views, visit counts, or reconcilable statistics. However, **a counter is not a regular `bigint` column**: you cannot assign an absolute value, cannot apply TTL, and **deleting a counter does not mean a safe reset for reusing the same key**.

Suppose a counter already holds 100. The application sends `DELETE`, then sends `UPDATE total = total + 1` on the same primary key expecting the value to always become 1. That expectation overlooks **counter shards, slow/offline replicas, tombstones, in-flight increments, and retries**. In Cassandra, ending the lifecycle of one counter and starting a new count should be expressed via **distinct generation/epoch keys**, not merely via a delete statement.

This lesson belongs to the **Counters** chapter of the **SPRING_DATA_CASSANDRA** module. We will learn counter table structure, the create-increment-read-retire-delete lifecycle, how to use **Spring Data Cassandra**, `CassandraTemplate`, repositories/`@Query`, the Java Driver, consistency levels, and generation-switching strategies so old counts never mix with new counts.

## 1. Which Goals Are Counters Suitable For?

| Requirement | Is a Counter Suitable? | What to Understand |
| --- | --- | --- |
| Views, visits, recomputable statistics | Potentially | Increments are convenient, though timeouts/retries can double-count |
| Temporary counts per period/day/month | Potentially | Needs time buckets, lifecycle, and separate generations |
| Account balances or inventory needing exact constraints | **Should not be used alone** | Does not guarantee exactly-once or arbitrary compare-and-set |
| Setting a count to an absolute value | No | Counters only update via addition/subtraction |
| Keeping a count for 30 days via `USING TTL` | No | Counters do not support TTL |
| Deleting and reopening the exact same identifier with absolute safety | No | Must isolate old keys from new keys |

**A counter is not a transaction ledger.** If every business event must be counted exactly once, you need an event-identified source of truth and a dedup/reconciliation workflow instead of relying solely on the running total.

## 2. Schema: Regular Columns and Counter Columns Do Not Mix

Design a counter table around the query "count a tenant's metrics in a month and a generation":

~~~sql
CREATE KEYSPACE IF NOT EXISTS metrics_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS metrics_ks.metric_counters_by_month (
    tenant_id     uuid,
    month_bucket  date,
    generation_id uuid,
    metric_name   text,
    total         counter,
    PRIMARY KEY (
        (tenant_id, month_bucket, generation_id),
        metric_name
    )
);
~~~

- `(tenant_id, month_bucket, generation_id)` is the **composite partition key**: selects partition/replicas.
- `metric_name` is the **clustering column**: allows multiple metrics in the partition as long as row/byte counts stay bounded.
- `total counter` is the counter column: updated with `+` or `-`, never via `INSERT`/`SET total = 0`.
- `generation_id` isolates a new measurement period from retired values.

Schema rule: in a table containing counters, **non-primary-key columns must be counters**. Metadata fields such as `updated_at timestamp`, `status text`, and `request_id uuid` must live in **another regular table**.

Datacenter name `dc1` and RF=3 are illustrative; configure them to match your actual topology. In production, manage keyspaces/schemas with approved migrations rather than letting instances create or alter structures dynamically.

## 3. CQL: Only Increment or Decrement

Two basic statements:

~~~sql
-- Add one unit.
UPDATE metrics_ks.metric_counters_by_month
SET total = total + 1
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?
  AND metric_name = ?;

-- Subtract one unit.
UPDATE metrics_ks.metric_counters_by_month
SET total = total - 1
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?
  AND metric_name = ?;
~~~

Deltas can be bound:

~~~sql
UPDATE metrics_ks.metric_counters_by_month
SET total = total + ?
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?
  AND metric_name = ?;
~~~

When subtracting, use a statement with `-` and bind a positive magnitude; validate sign and delta range in the service.

**Do not do the following:**

~~~sql
-- WRONG: there is no operation to set a counter to 0.
UPDATE metrics_ks.metric_counters_by_month
SET total = 0
WHERE tenant_id = ? AND month_bucket = ?
  AND generation_id = ? AND metric_name = ?;

-- WRONG: INSERT counter is not how counts are created.
INSERT INTO metrics_ks.metric_counters_by_month (
    tenant_id, month_bucket, generation_id, metric_name, total
) VALUES (?, ?, ?, ?, 0);

-- WRONG: counter updates do not support TTL.
UPDATE metrics_ks.metric_counters_by_month
USING TTL 3600
SET total = total + 1
WHERE tenant_id = ? AND month_bucket = ?
  AND generation_id = ? AND metric_name = ?;
~~~

Likewise, **`USING TIMESTAMP` cannot be used on counter updates** like on regular scalar columns. Counters are managed by a dedicated distributed state mechanism; there is no arbitrary scalar write-timestamp assignment.

## 4. Reading Counters and Distinguishing "No Row" from 0

Querying one metric:

~~~sql
SELECT total
FROM metrics_ks.metric_counters_by_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?
  AND metric_name = ?;
~~~

Reading a small group of metrics in the same partition:

~~~sql
SELECT metric_name, total
FROM metrics_ks.metric_counters_by_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?;
~~~

A new generation may **never have received an increment yet**, so the query may return no row. An API can adopt a convention where "no counter row" displays **0** to users; that is a **business-domain decision**, not proof that `total = 0` was stored.

In a distributed cluster, observed values also depend on replication, consistency level, replica sync, and in-flight increments/decrements.

## 5. DELETE on a Counter Is Not `SET counter = 0`

Deleting **rows or partitions** with valid key predicates:

~~~sql
-- Delete a specific counter row by full key.
DELETE FROM metrics_ks.metric_counters_by_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?
  AND metric_name = ?;

-- Delete an entire partition for one generation in a month.
DELETE FROM metrics_ks.metric_counters_by_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?;
~~~

These examples intentionally delete **rows/partitions**, not demonstrating deletion of an individual counter column. Scope-specific counter deletion restrictions must be verified against your Cassandra version.

Deletion writes deletion markers in a distributed system; **physical data does not disappear immediately**. Offline replicas may still hold old data, and pre-delete writers may still have in-flight requests. **Continuing to increment the exact same key right after DELETE** does not have the clean semantics of creating a brand-new unused counter.

**Lifecycle principle:** once a counter is marked **retired**, treat its key as historical and **never reuse it to start a new count**.

## 6. Risky Delete-and-Recreate Scenario

Suppose counter `K=(tenant A, Nov, G1, page_view)` has value 100:

~~~text
T0: Replicas hold state for counter K.
T1: One replica is slow/offline or missed recent mutations.
T2: Application runs DELETE K and assumes the count reset.
T3: An old writer sends UPDATE K SET total = total + 1.
T4: Old replica returns and deletion/counter data is reconciled.

Never assume SELECT K will always yield 1.
~~~

Cassandra manages counter state via **counter shards** and metadata specific to its algorithm and version. Deletion is not an atomic "zero out and lock all prior increments" operation. Slow replicas, repair, and retries can make the lifecycle unpredictable.

**Do not try to solve this by sleeping a few seconds and incrementing the same key again.** You need a new generation, a policy for stale writers, and reconciliation if counts matter.

## 7. Resetting by Subtracting the Read Value Also Races

An incorrect approach:

~~~text
T0: SELECT total -> 100.
T1: Another writer sends UPDATE total = total + 10.
T2: Reset job sends UPDATE total = total - 100.
T3: Counter may become 10, not 0.
~~~

If T2 times out and the reset job retries `-100`, the total can be subtracted twice. Subtraction **adds another delta**, not a compare-and-set. There is no atomic read-and-subtract protecting against concurrent writers.

To "count from scratch starting at reset point R", **switching generations** expresses the intent far better than trying to force a counter to 0.

## 8. Generation/Epoch: Creating a New Count with a New Key

We place a generation identifier inside the partition key. When starting a new period, metadata points to a new UUID:

~~~text
Tenant A, Nov 2026
    Generation G1 -> old total (may be awaiting cleanup)

Reset at time R:
    Metadata active_generation = G2
    Generation G2 -> no row yet, API displays 0
    New increments -> target G2 only

G1 is never reused for another reset.
~~~

Benefits:

- **Counter shards of G1 cannot merge into G2's row**, because the primary keys differ.
- Readers query G2 for the **current value**, while G1 remains available for reconciliation if needed.
- A retention job can clean up G1 after cutover/drain completes.
- Resets gain a traceable **version marker**.

Trade-off: the application must maintain **active generation metadata**, handle late writers, and coordinate dual writes if strict accuracy is needed.

## 9. Active Generation Metadata in a Regular Table

Do not place a regular `active_generation` UUID column inside the counter table. Instead, use a **non-counter** table:

~~~sql
CREATE TABLE IF NOT EXISTS metrics_ks.active_counter_generations (
    tenant_id          uuid,
    month_bucket       date,
    active_generation  uuid,
    changed_at         timestamp,
    PRIMARY KEY ((tenant_id, month_bucket))
);
~~~

Initialize the generation for a month/tenant:

~~~sql
INSERT INTO metrics_ks.active_counter_generations (
    tenant_id, month_bucket, active_generation, changed_at
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

Because this is a regular table, it can use a **lightweight transaction (LWT)** with `IF NOT EXISTS`. Check `[applied]`:

- If `applied=true`, the generation was initialized by this request.
- If `applied=false`, another writer may have created the metadata. Re-read `active_generation` and use the current generation.
- If the client times out, the outcome is uncertain; never assume the prior insert did not happen.

Never use `INSERT IF NOT EXISTS` to initialize a **counter value**: counters have no absolute value assignment syntax.

Reading metadata:

~~~sql
SELECT active_generation
FROM metrics_ks.active_counter_generations
WHERE tenant_id = ?
  AND month_bucket = ?;
~~~

## 10. Switching Generations with Conditional Updates

Generate a new UUID G2 and switch metadata only if G1 is still the active generation:

~~~sql
UPDATE metrics_ks.active_counter_generations
SET active_generation = ?, changed_at = ?
WHERE tenant_id = ?
  AND month_bucket = ?
IF active_generation = ?;
~~~

The trailing condition binds the **expected G1**. LWT prevents competing reset jobs from blindly overwriting metadata.

**However, metadata LWT does not lock counter updates** in the other table:

~~~text
Writer A reads active_generation = G1.
Reset job switches metadata from G1 to G2.
Writer A sends increment to counter G1.
New reader reads only G2.
~~~

Writer A can still write to **G1** because the counter update is not part of the same conditional transaction. Switching generations **isolates the new total**, rather than automatically guaranteeing every event landed in one exact generation.

### Controlled Cutover Protocol

1. Determine the reset boundary and announce closing commands for generation G1.
2. Pause/throttle writers or enter a transition state in the coordinator.
3. Wait for in-flight requests to finish or record them for replay/reconciliation.
4. Use LWT to switch active metadata from G1 to G2.
5. Allow new writers to target G2; handle old events per policy rather than blindly redirecting them to G2.
6. Only clean up G1 after reconciliation and retention expiration.

If the business requires **zero lost events across the reset boundary**, use an event log/ledger or a true fencing protocol. Simply checking generation before each update still leaves a race between check and write.

## 11. Fencing Tokens and Writers Holding Old Generations

A command should carry a stable identifier:

~~~json
{
  "requestId": "9c53e4bc-9cbe-4f34-8a2e-ff1e64d117ae",
  "tenantId": "550e8400-e29b-41d4-a716-446655440000",
  "month": "2026-11-01",
  "generation": "68f81234-8a2e-4f34-8a2e-ff1e64d117ae",
  "metricName": "page_view",
  "delta": 1
}
~~~

The generation inside the command clarifies **which generation the command belongs to**; after cutover, the service can reject/quarantine commands still targeting G1. Understand clearly:

- Cassandra **does not automatically verify `active_generation` metadata** when receiving a counter UPDATE.
- If a writer checks metadata G1 and G2 activates immediately after, the writer can still update G1.
- Queue coordination, writer leases, draining, or identified events for reconciliation are needed.
- A restarted service may hold a stale `active_generation` cache; caches must have refresh/invalidation policies.

**Never advertise "LWT metadata + UPDATE counter = one atomic transaction."** These are two separate operations with a failure window.

## 12. Java Driver 4.x: Adding, Subtracting, and Reading Counters

Assume Spring Boot manages a `CqlSession` bean. The DAO below prepares CQL templates once:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CounterDao {
    private final CqlSession session;
    private final PreparedStatement plus;
    private final PreparedStatement minus;
    private final PreparedStatement select;

    public CounterDao(CqlSession session) {
        this.session = session;
        this.plus = session.prepare("""
            UPDATE metrics_ks.metric_counters_by_month
            SET total = total + ?
            WHERE tenant_id = ? AND month_bucket = ?
              AND generation_id = ? AND metric_name = ?
            """);
        this.minus = session.prepare("""
            UPDATE metrics_ks.metric_counters_by_month
            SET total = total - ?
            WHERE tenant_id = ? AND month_bucket = ?
              AND generation_id = ? AND metric_name = ?
            """);
        this.select = session.prepare("""
            SELECT total FROM metrics_ks.metric_counters_by_month
            WHERE tenant_id = ? AND month_bucket = ?
              AND generation_id = ? AND metric_name = ?
            """);
    }

    public void add(UUID tenant, LocalDate month, UUID generation,
                    String metric, long delta) {
        if (delta <= 0) throw new IllegalArgumentException("delta");
        BoundStatement statement = plus.bind(
            delta, tenant, month, generation, metric
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setIdempotent(false);
        session.execute(statement);
    }

    public void subtract(UUID tenant, LocalDate month, UUID generation,
                         String metric, long delta) {
        if (delta <= 0) throw new IllegalArgumentException("delta");
        BoundStatement statement = minus.bind(
            delta, tenant, month, generation, metric
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setIdempotent(false);
        session.execute(statement);
    }

    public long readOrZero(UUID tenant, LocalDate month,
                           UUID generation, String metric) {
        ResultSet result = session.execute(
            select.bind(tenant, month, generation, metric)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        );
        Row row = result.one();
        return row == null || row.isNull("total")
            ? 0L : row.getLong("total");
    }
}
~~~

Explanation:

- `PreparedStatement` reuses CQL templates; each request creates its own `BoundStatement`.
- `setIdempotent(false)` is right for increments/decrements: executing a delta twice **does not yield the same result**.
- `LOCAL_QUORUM` is only an illustrative CL for an appropriate local RF; it does not turn increments into exactly-once.
- `readOrZero` returns 0 when no row exists **per application policy**, without creating a 0-valued counter in the database.
- The code omits tenant authorization, metric name validation, generation metadata lookup, deadlines/retries, and reconciliation: add these in the service layer.

## 13. Spring Data Cassandra: Using `@Query` to Update Deltas

Spring Data Cassandra supports writing explicit CQL in repositories. For **counter updates**, ensure the generated statement uses `SET total = total + ?` or `SET total = total - ?`, **never assigning an absolute value**.

~~~java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface MetricCounterRepository
        extends CassandraRepository<MetricCounterRow, MetricCounterKey> {

    @Modifying
    @Query("""
        UPDATE metric_counters_by_month
        SET total = total + ?0
        WHERE tenant_id = ?1 AND month_bucket = ?2
          AND generation_id = ?3 AND metric_name = ?4
        """)
    void increment(long delta, UUID tenantId,
                   LocalDate month, UUID generation,
                   String metricName);

    @Modifying
    @Query("""
        UPDATE metric_counters_by_month
        SET total = total - ?0
        WHERE tenant_id = ?1 AND month_bucket = ?2
          AND generation_id = ?3 AND metric_name = ?4
        """)
    void decrement(long delta, UUID tenantId,
                   LocalDate month, UUID generation,
                   String metricName);
}
~~~

The example uses Java text blocks (Java 15+) and assumes `metrics_ks` is the default keyspace. Verify Spring Data Cassandra APIs/overloads against your version, especially `@Modifying` and parameter binding.

Service responsibilities when calling these methods:

1. Validate `delta > 0` and cap delta size to prevent overflow/absurd values.
2. Read/resolve the **right generation** and attach it to the command.
3. Never apply blind retries; timeout outcomes are **unknown**, not definitely unapplied.
4. Never treat the repository as a counter with transaction isolation or exactly-once.
5. Log/emit metrics with an appropriate request ID while avoiding sensitive data.

## 14. Entity Mapping and Why `save()` Is Not a Reset

An entity for reading/mapping can be declared as:

~~~java
@PrimaryKeyClass
public class MetricCounterKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate monthBucket;

    @PrimaryKeyColumn(name = "generation_id", ordinal = 2,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID generationId;

    @PrimaryKeyColumn(name = "metric_name", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private String metricName;

    // Constructor/getters/setters/equals/hashCode.
}

@Table("metric_counters_by_month")
public class MetricCounterRow {
    @PrimaryKey
    private MetricCounterKey key;

    @Column("total")
    private Long total;

    // Constructor/getters/setters.
}
~~~

The example omits imports for `Serializable`, `UUID`, `LocalDate`, mapping annotations, and boilerplate; both public classes belong in separate Java files. `@PrimaryKeyClass` requires metadata and equality matching the schema.

**Never use `repository.save(counterEntity)` or `CassandraTemplate.insert(counterEntity)` to "create a counter at 0".** Standard mapped entity operations can emit `INSERT` or scalar assignment, which is invalid counter syntax.

`CassandraTemplate` is great for entity mapping and regular Cassandra queries, yet **does not alter CQL counter rules**. For deltas, use `@Query`/`@Modifying`, `CqlTemplate` with explicit CQL, or `CqlSession`/prepared statements directly.

### Rules Across Template APIs

| Task | Approach |
| --- | --- |
| Read `MetricCounterRow` entity | Repository/template mapping if supported by version |
| Increment counter +5 | CQL `UPDATE total = total + 5` via repository annotation/driver |
| Decrement counter -2 | CQL `UPDATE total = total - 2` via repository annotation/driver |
| Switch active generation | LWT on **non-counter metadata table** |
| Reset counter to 0 | **Switch generation**; never `save(entity)` with total=0 |
| Clean up old data | Row/partition DELETE per retention, never reusing the key |

## 15. Counters Do Not Support TTL, TIMESTAMP, and LWT Like Scalars

Constraints to remember:

| Feature | Counter |
| --- | --- |
| `UPDATE total = total + delta` | Yes |
| `UPDATE total = total - delta` | Yes |
| `SET total = 0` | No |
| Direct `INSERT` with counter value | No |
| `USING TTL` on counter updates | No |
| `USING TIMESTAMP` on counter updates | No |
| Table with `default_time_to_live > 0` to expire counters | Unsuitable/unsupported |
| Adding regular columns beside counters outside primary key | No |
| Using counter in `IF total = ...` inside LWT | No |
| Indexing counter column like regular scalars | No |
| Valid row/partition DELETE | Yes, but not a reset for key reuse |

Never try using `TTL(total)` or `WRITETIME(total)` by extrapolating from scalar columns to build retention policies. Counters have different storage and update mechanics; there is no per-cell expiration via `USING TTL`.

**Design implication:** how long a counter is retained is governed by **bucket keys, reader policies, and retention jobs**, not automatic second-based expiration like TTL-enabled event rows.

## 16. Bucket-Based Retention: Replacing TTL with an Explicit Lifecycle

Suppose we only need stats for the last 12 months:

~~~text
Writer -> derive month_bucket from event time/ingest time
       -> fetch tenant/month active_generation
       -> send delta to counter with that generation key

Reader -> bound range to 12 months, never scan entire table
       -> fetch active_generation per month
       -> SELECT counters for matching partitions

Retention job -> close old period
              -> drain/reconcile in-flight requests
              -> archive totals/ledger if needed
              -> DELETE retired generation partitions
              -> monitor tombstones, repair, compaction
~~~

**Time buckets do not delete data automatically.** They route and bound read scopes, while the retention job decides when deletion occurs.

Before deleting:

- Confirm "12 months" is defined in **UTC or business timezone** identically across writers and readers.
- Confirm no valid writers or queue consumers are still sending deltas to the period/generation being deleted.
- Retain an aggregate or source data capable of rebuilding if audits require it.
- Verify the impact of DELETE on tombstones, replica health, and compaction.
- Snapshots, backups, exports, and compliance targets have separate lifecycles.

If "keep counter for 7 days then auto-expire" is a strict invariant, consider **regular TTL-enabled event/aggregate tables** instead of forcing counters to do what they do not support.

## 17. Tombstones, `gc_grace_seconds`, and Repair After Deletion

`DELETE` marks data as no longer live; Cassandra must keep deletion markers long enough so offline replicas do not resurrect stale state. Purging deletion markers interacts with `gc_grace_seconds`, compaction, repair, and topology.

~~~text
Replicas A, B: received DELETE for generation G1 counter.
Replica C: offline, still holding old G1 state.

If tombstones are purged too early and replica C returns
with data that missed the delete, deleted state risks
reappearing when data is reconciled.
~~~

With counters, **counter shards** and non-idempotent deltas make reusing old keys even more unpredictable. Never take an immediate empty SELECT after DELETE as proof that data is gone from **every replica and every copy**.

**Never arbitrarily set `gc_grace_seconds = 0` for faster deletion.** Consider Cassandra version, repair/anti-entropy strategy, offline replica duration, replication, and operational runbooks before changing it. Backups/snapshots can also retain physical data after live queries stop returning it.

### Throttling Cleanup Operations

A job deleting millions of old counters at high speed creates tombstone, I/O, and compaction pressure. Follow these practices:

1. Select expired partitions/generations from metadata.
2. Cap partitions deleted per batch and cap concurrency.
3. Pause or throttle when p95/p99 and pending compactions rise.
4. Monitor repair/replica state and recovery readiness.
5. Never reuse `generation_id` values of deleted data.

## 18. Retries: +1 Is Non-Idempotent

A timeout scenario:

~~~text
T0: Observed total = 10.
T1: Client sends UPDATE total = total + 1.
T2: Some replicas apply delta; response is lost.
T3: Client times out and retries +1.
T4: Total may become 12 instead of 11.
~~~

**Same CQL, same primary key, same delta** still does not make addition idempotent: executing twice yields a different effect from executing once.

In the Java Driver, set:

~~~java
BoundStatement update = preparedCounterUpdate.bind(
    1L, tenantId, month, generationId, metricName
).setIdempotent(false);

session.execute(update);
~~~

The `setIdempotent(false)` flag informs the driver for certain retry/speculative execution decisions. **It does not stop other layers from retrying**: HTTP clients, gateways, Spring services, or queue consumers can still re-issue the mutation.

When a counter update times out, **re-reading the total cannot identify which delta applied**, because multiple writers can update the total concurrently. If counts must be accurate, use an event log/dedup/reconciliation.

## 19. Why Doesn't a Separate Dedup Table Automatically Yield Exactly-Once?

A seemingly perfect design:

~~~text
1. INSERT request_id into ledger table IF NOT EXISTS.
2. If applied=true, UPDATE counter total = total + 1.
~~~

Yet the two tables share no ACID transaction:

- Step 1 succeeds, process crashes **before step 2**: ledger recorded the request, yet counter never incremented.
- Step 2 succeeds, process crashes before recording completion: system does not know whether the counter incremented.
- Retries can either be blocked by dedup or repeat the delta depending on state machine, undercounting or overcounting.

**LWT on the ledger table does not wrap a counter mutation in another table.**

When exact counts are required:

1. Persist **events with unique IDs** as the source of truth.
2. Build a checkpointed, idempotent aggregation pipeline from the event log/ledger.
3. Treat counters as a **materialized metric** that can be reconciled, corrected, or rebuilt.
4. Maintain a state machine for received, aggregating, completed, and replay-needed events.

For money, hard quotas, or legal figures requiring absolute accuracy, do not rely on Cassandra counters alone.

## 20. COUNTER BATCH Does Not Create Resets or Exactly-Once

Cassandra provides dedicated batch syntax for counters:

~~~sql
BEGIN COUNTER BATCH
    UPDATE metrics_ks.metric_counters_by_month
    SET total = total + 1
    WHERE tenant_id = ? AND month_bucket = ?
      AND generation_id = ? AND metric_name = ?;

    UPDATE metrics_ks.metric_counters_by_month
    SET total = total + 2
    WHERE tenant_id = ? AND month_bucket = ?
      AND generation_id = ? AND metric_name = ?;
APPLY BATCH;
~~~

Never mix counter mutations and regular scalar mutations in one batch. Counter batches **do not make increments idempotent**, nor do they provide a reset to 0.

Java Driver 4.x:

~~~java
BatchStatement batch =
    BatchStatement.builder(DefaultBatchType.COUNTER)
        .addStatement(firstCounterUpdate)
        .addStatement(secondCounterUpdate)
        .setIdempotent(false)
        .build();

session.execute(batch);
~~~

This snippet assumes `firstCounterUpdate`/`secondCounterUpdate` are bound statements of valid **counter UPDATEs**; import `BatchStatement`/`DefaultBatchType` and cap the number of statements. Never use large counter batches just to boost bulk throughput or assume multi-partition isolation like an SQL transaction.

## 21. Consistency Level Does Not Fix Counter Semantic Limits

With RF=3 in one DC, `LOCAL_QUORUM` requires a local replica majority to respond for that request. However:

- `LOCAL_QUORUM` does not prevent an increment from being sent **twice**.
- `ALL` cannot create a `SET total = 0` operation.
- Higher CL does not block an old writer from targeting generation G1 after active switched to G2.
- Success under CL does not mean all backups/snapshots or remote replicas share the exact same state.
- An observed total does not identify the IDs of individual counted events.

Choose CL for latency and availability requirements, while implementing **generation protocols, idempotency/reconciliation, and proper partitioning** separately.

### Very Hot Counters and Sharding

A metric receiving tens of thousands of updates/sec can cause hot partitions and contention. If benchmarks show a bottleneck, split into multiple **shards**:

~~~sql
CREATE TABLE metrics_ks.sharded_metric_counters (
    tenant_id     uuid,
    month_bucket  date,
    generation_id uuid,
    metric_name   text,
    shard_id      int,
    total         counter,
    PRIMARY KEY (
        (tenant_id, month_bucket, generation_id, metric_name, shard_id)
    )
);
~~~

Each event routes to one shard via a deterministic/controlled rule. Readers compute:

~~~text
logicalTotal = total(shard0) + total(shard1) + ... + total(shardN)
~~~

Reading multiple shards adds fan-out and merge overhead; handle shards with no rows yet, apply the same generation, and bound shard count. **Sharding distributes load; it does not solve retry double-counting.** On reset, switch the generation **for the entire shard set** rather than subtracting each shard back to 0.

## 22. Operational Workflow for Old Generations

An auditable lifecycle:

~~~text
ACTIVE (G1)
  |
  v
QUIESCING (stop/drain old writers)
  |
  v
CUTOVER (metadata G1 -> G2)
  |
  v
DRAINED (process in-flight G1 commands)
  |
  v
ARCHIVED (save summary/ledger if needed)
  |
  v
RETIRED (no longer serves current API)
  |
  v
DELETED (delete G1 per retention)
  |
  v
COMPACTED (reclaim physically when conditions are safe)
~~~

This is a **service/operations state machine**, not states generated automatically by Cassandra. To store `QUIESCING`, `DRAINED`, and `ARCHIVED` states, use a **regular metadata table**, never adding scalar columns to the counter table.

Between cutover and cleanup, you can keep G1 in **reconciliation-read mode**, while clearly scoping which readers may access it. Never let the "current counter" API accidentally sum G1 + G2 if reset means **starting again from 0**.

## 23. When Should You Choose a Non-Counter Design?

| Need | Alternative |
| --- | --- |
| Metrics tolerating minor drift and recomputable | Counter + generation + reconciliation |
| Counting exact unique events | Event table with stable event IDs; deduplicated aggregation |
| Data auto-expiring via TTL | Regular table storing events/aggregates with policy TTL |
| `SET count = 100` | Regular `bigint` column with suitable concurrency control |
| CAS "only increment if total < 100" | Regular table with LWT / suitable quota design |
| Atomic reset at an exact point in time | Generation/fencing protocol or ordered ledger |
| Extremely high throughput on one metric | Evaluate sharding/stream aggregation and read costs |

Calling a field "count" **is not enough to pick the `counter` type**. Define requirements for *accuracy, ordering, retention, rebuildability, and fault tolerance* first.

## 24. Testing Lifecycle and Failure Scenarios

Run on a test cluster with compatible Cassandra/driver versions. Never take down production nodes intentionally to test tombstones.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| New generation | Create G1 metadata, SELECT before first increment | Row may be absent; API shows 0 per policy |
| Increment and decrement | Send +3 then -1 | Logical total reflects deltas with no races |
| Retry +1 | Send the same increment twice | Total increases twice; non-idempotent |
| Invalid CQL | `SET total=0`, `INSERT`, `USING TTL` | Cassandra rejects unsupported operations |
| Delete old generation | Write G1, switch active to G2, delete G1 | Current readers query G2 only |
| Writer holding G1 | Cutover while requests are in flight | Never mix G1 into G2; late-event policy applies |
| Concurrent resets | Two tasks run `IF active_generation=G1` | Only one cutover succeeds |
| Timeout | Drop response after UPDATE +1 | Do not assume timeout means unapplied; reconcile |
| Offline replica | Test delete/repair in test environment | Observe tombstones and sync behavior |
| Sharded counter | Write across shards, read total | Sum only shards of the right generation |

Verification query:

~~~sql
SELECT metric_name, total
FROM metrics_ks.metric_counters_by_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND generation_id = ?;
~~~

Monitor **counter update latency p95/p99, timeouts/unavailable, retry rate, generation-mismatch commands, reset conflicts, partition sizes, repair health, tombstones, and compaction**. Avoid logging sensitive payloads or full customer IDs in production unnecessarily.

## 25. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| `SET total=0` to reset | CQL counters reject scalar assignment | Use a new generation |
| DELETE then +1 on the same key | Stale replicas/old writers make lifecycle unsafe | Never reuse retired keys |
| Read then subtract the read value | Races and subtraction retries | Never use read-modify-write to reset |
| Using TTL/TIMESTAMP like regular columns | Unsupported on counters | Buckets, retention jobs, and metadata |
| `repository.save(entity)` to create counter | Can emit invalid INSERT/absolute set | `@Query`/driver delta UPDATE |
| Enabling `+1` retries everywhere | Double-counting on lost responses | Cap retries, reconcile, `idempotent=false` |
| Assuming metadata LWT locks counter updates | Non-atomic cross-table | Drain/fencing/ledger |
| Cutting over G1 then summing G1+G2 | Defeats reset semantics | Readers query only active generation |
| Arbitrarily lowering `gc_grace_seconds` | Risk of resurrecting deleted data | Appropriate repair/compaction policy |
| Using counters for payment balances | No exactly-once guarantee | Appropriate ledger/transactions |
| Sharding and assuming retries are safe | Deltas remain non-idempotent | Sharding only addresses contention |

## 26. Pre-Production Checklist

- [ ] Chose `counter` for **increment/decrement** needs and accept its accuracy limits.
- [ ] Counter table contains only primary-key columns and counter columns.
- [ ] Never using INSERT, absolute SET, TTL, or USING TIMESTAMP on counters.
- [ ] Using `UPDATE total=total +/- delta` with bound parameters and validation.
- [ ] Included `generation_id`/epoch if resets or counter recreation are needed.
- [ ] Active generation metadata lives in a regular table; LWT handles concurrent resets.
- [ ] Team understands metadata LWT is **non-atomic** with counter updates.
- [ ] Quiesce/drain procedure handles in-flight commands during cutover.
- [ ] Never reusing deleted/retired keys.
- [ ] Retention/archive/repair/snapshot policies defined for old data.
- [ ] Driver and HTTP/queue/service layers agree on retry semantics.
- [ ] Never treating a single total read as proof every event counted once.
- [ ] Ledger/reconciliation in place when accuracy is mandatory.
- [ ] Measured contention, throughput, latency, sharding, and read cost.
- [ ] Tested timeouts, concurrent resets, and replica lag on a test cluster.

## 27. Self-Check Questions

**Question 1.** Why can't `UPDATE ... SET total = 0` be used to reset a counter?

**Answer:** Counters only support addition/subtraction, not absolute value assignments like regular `bigint`.

**Question 2.** Does deleting a counter and immediately reusing the same primary key equate to creating a fresh counter?

**Answer:** No. Replicas, counter shards, tombstones, and stale writers can interfere; use a **new generation with a new key**.

**Question 3.** Why isn't subtracting the read total an atomic reset?

**Answer:** Races occur between read and write, and retrying the subtraction can subtract twice.

**Question 4.** How do you create a new count that initially displays as 0?

**Answer:** Switch `generation_id` without creating a counter row yet; the API adopts the convention that no row means a displayed total of 0.

**Question 5.** Does `IF active_generation=G1` lock counter updates on G1?

**Answer:** No. It only conditions the mutation on the metadata table; counter updates are separate operations.

**Question 6.** Why can retrying `+1` after a timeout double-count?

**Answer:** The first attempt may have applied while its response was lost. Adding a second time increments the count again.

**Question 7.** Can `USING TTL 2592000` be used on a counter to auto-expire after 30 days?

**Answer:** No. Use time buckets, metadata/retention jobs, or a regular TTL-enabled table model.

**Question 8.** Does `setIdempotent(false)` guarantee an HTTP client won't resend a command?

**Answer:** No. This flag informs the driver; application and queue layers can still retry.

**Question 9.** Do sharded counters solve exactly-once?

**Answer:** No. Shards distribute load; each delta remains non-idempotent, requiring a ledger/reconciliation.

**Question 10.** Why must you care about repair and `gc_grace_seconds` when deleting old generations?

**Answer:** Offline replicas may still hold old data; purging tombstones too early risks resurrecting deleted data.

---

**Remember:** Cassandra `counter` is a **distributed addition/subtraction operation**, not a scalar that accepts arbitrary `INSERT`, `SET 0`, or `TTL`. **DELETE is not a safe reset for reusing the same key.** When starting a new counting cycle, create a **new generation/epoch in the partition key**, update active metadata in a controlled manner, coordinate stale writers, and only delete retired generations after reconciliation. With Spring Data Cassandra, use `@Query` or the Java Driver for `UPDATE total = total +/- delta`, never retry counters blindly, and never use counters as the sole source of truth for **exactly-once** business requirements.
