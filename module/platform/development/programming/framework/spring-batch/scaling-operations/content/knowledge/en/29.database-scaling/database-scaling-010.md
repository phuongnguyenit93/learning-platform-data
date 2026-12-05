# Database Replicas and Consistency Limits

## 1. Why Adding Replicas Can Still Make a Batch Job Wrong

A Spring Batch system must aggregate **80 million orders** every night. The primary database handles live online transactions; operations adds three read replicas to offload reads and launches 12 parallel workers. Throughput climbs, yet reports occasionally miss orders confirmed seconds before the job started. One partition sees a newly committed record while another misses it; the job still finishes `COMPLETED` because zero exceptions occurred.

This is a **replication consistency** limit: replicas scale **read query capacity**, yet they do not automatically guarantee every worker sees **the same point-in-time dataset** or immediately observes transactions committed on the primary.

This lesson, **"Database Replicas and Consistency Limits,"** belongs to the **Database scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module scales Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed architectures—yet throughput means nothing without controlling thread safety, retries/restarts, and business correctness.

> **Golden rule:** a `SELECT` succeeding on a replica proves only that **the replica answered the query**—it does not prove the replica has received and replayed every commit your business batch needs to see.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish primary, read replica, read scaling, high availability, and consistency.
2. Understand replication lag, WAL `receive/flush/replay`, read-after-write, and multi-worker snapshot limits.
3. Choose between reading the primary, reading a replica gated by an **LSN readiness barrier**, or reading an **immutable snapshot/staging set**.
4. Configure Spring Batch so **readers can target replicas** while `JobRepository` and writers use databases/transaction managers with proper consistency.
5. Design `Partitioner`, `@StepScope`, checkpoints, and frozen sources for safe restarts.
6. Measure replica saturation, standby query conflicts, failovers, and data reconciliation rather than rows/sec alone.

## 2. Primary and Replicas Have Different Roles

| Component | Primary role | Risks to manage |
| --- | --- | --- |
| **Primary** | Serves application reads/writes and generates WAL | CPU, connections, write I/O, OLTP contention |
| **Physical streaming replica / hot standby** | Replays WAL; serves reads when `hot_standby` is enabled | Replay lag, query cancellation from recovery conflicts |
| **Logical replica / subscriber** | Receives change sets via logical publication/subscription | Schema/DDL divergence, partial scope, delay, ordering |
| **Application read router** | Decides whether queries hit primary or replica | Misrouted transactions, stale reads, writing to read-only node |
| **Spring Batch `JobRepository`** | Persists `JobInstance`/`JobExecution`/`StepExecution`/`ExecutionContext` | Metadata must be durable and writable |
| **Business writer / sink** | Writes output records and publishes results | Idempotency, transaction boundaries, retries/restarts |

**A read replica is not sharding.** A physical replica holds a full copy of the same dataset; three replicas do not split data into three shards. If every worker scans **the whole table** from a different replica without range or key ownership, you simply multiply redundant reads and risk duplicating outputs.

**Read scaling is not write scaling.** Replication expands read capacity in many workloads, while writes remain governed by your primary database topology. Adding read replicas also increases WAL sender, replication slot, network, and storage overhead, so gains are nonlinear.

### 2.1. Reference Deployment Topology

```mermaid
flowchart TB
    APP["OLTP Application"] --> P[("Primary PostgreSQL")]
    P -->|"WAL streaming"| R1[("Read replica A")]
    P -->|"WAL streaming"| R2[("Read replica B")]
    P -->|"WAL streaming"| R3[("Read replica C")]
    M["Spring Batch manager"] --> JR[("JobRepository on primary or dedicated primary")]
    M --> MAN["Frozen manifest / snapshot marker"]
    MAN --> W1["Worker partition 1"]
    MAN --> W2["Worker partition 2"]
    MAN --> W3["Worker partition 3"]
    W1 -->|"SELECT after readiness check"| R1
    W2 -->|"SELECT after readiness check"| R2
    W3 -->|"SELECT after readiness check"| R3
    W1 -->|"idempotent write"| OUT[("Business sink primary")]
    W2 -->|"idempotent write"| OUT
    W3 -->|"idempotent write"| OUT
    W1 --> JR
    W2 --> JR
    W3 --> JR
```

This diagram **illustrates** three read replicas and a business sink. In production, `JobRepository` may run on a **dedicated metadata primary** or share the business primary depending on needs. What must never change is that metadata **must never accidentally route to a read-only or lagging replica**.

## 3. Consistency Models You Must Distinguish

| Concept | Question answered | On an asynchronous replica |
| --- | --- | --- |
| **Eventual consistency** | Will the replica converge toward the primary over time? | Yes, while replication stays healthy without unrecovered loss |
| **Read-your-writes** | After committing on primary, does the next read see it? | **Not by default** |
| **Monotonic reads** | After observing version 8, can the next read revert to version 7? | Yes, if routed to a slower replica |
| **Consistent snapshot within one transaction** | Do two queries in the same transaction share a snapshot? | Depends on isolation level and snapshot timing |
| **Consistent snapshot across multiple workers** | Do all workers observe the exact same source state? | **Not automatically**, even with identical queries/cutoffs |
| **Linearizable reads** | Does every read reflect all earlier completed writes in real-time order? | Cannot be assumed from async replicas |
| **Durability / failover** | Does a commit survive primary loss? | Depends on sync mode, failover target, and received/flushed WAL |
| **Batch completeness** | Did every record in the manifest/snapshot produce accurate output? | Requires a source contract plus reconciliation |

Never treat "synchronous replica" as an absolute guarantee that "every read query is as fresh as the primary." You must verify **which synchronous mode**, how many standbys are waited on, which replica receives the query, and whether transactions share consistent semantics.

### 3.1. Read-After-Write Failure Timeline

```text
10:00:00.000  Primary COMMIT order_id=502, version=8.
10:00:00.020  API returns "order created".
10:00:00.100  Spring Batch worker A reads replica A (already replayed).
10:00:00.110  Worker A sees order_id=502.
10:00:00.120  Worker B reads replica B (not yet replayed).
10:00:00.130  Worker B does not see order_id=502.
10:00:05.000  Replica B finally replays the commit.
```

Identical SQL can return different rows. Once worker B finishes its ID slice and marks `COMPLETED`, replica B catching up five seconds later **will not automatically trigger Spring Batch to re-scan** the missed record.

### 3.2. Monotonic Reads Breaking When Load Balancers Switch Backends

```text
Request 1 -> replica A: customer.balanceVersion = 12
Request 2 -> replica B: customer.balanceVersion = 11
```

No write reduced the version; two replicas simply sit at **different replay positions**. For jobs inspecting entity versions, the second read appears to "travel backward in time." Pin workers to a verified replica, apply session/LSN guards, or read the primary when strong freshness is mandatory.

## 4. Replication Lag: Receive, Flush, and Replay Are Different

In PostgreSQL physical streaming replication, the primary writes **WAL**, and the standby receives, flushes, and replays WAL to make changes visible to queries.

```mermaid
flowchart LR
    T["Primary transaction COMMIT"] --> WAL["Primary WAL"]
    WAL --> SEND["Network send"]
    SEND --> REC["Standby RECEIVE"]
    REC --> FLUSH["Standby FLUSH"]
    FLUSH --> APPLY["Standby REPLAY/APPLY"]
    APPLY --> VIS["Queries on standby can observe commit"]
```

When asking "has the replica caught up?", specify **caught up to which stage**:

| Stage | Meaning | Sufficient for query visibility? |
| --- | --- | --- |
| `sent_lsn` | How far primary has shipped WAL | **No** |
| `write_lsn` / `flush_lsn` | How far standby has written/flushed WAL | **Not necessarily** |
| `replay_lsn` | How far standby has replayed WAL | **Potentially** visible if query snapshot opens afterward |
| `pg_last_wal_receive_lsn()` | WAL received by standby | **Insufficient** |
| `pg_last_wal_replay_lsn()` | WAL applied by standby | Essential signal for freshness barriers |
| `pg_last_xact_replay_timestamp()` | Timestamp of latest replayed transaction | Not proof that lag is zero |

**Important:** `now() - pg_last_xact_replay_timestamp()` is not true replication lag. When the primary is **idle with no new writes**, that timestamp stays static and the elapsed difference climbs even though the replica is completely caught up. If no transactions have replayed yet, the function can return `NULL`.

### 4.1. Byte Lag Example

Suppose the primary's current WAL location is `0/50000000` and the replica has replayed to `0/4F000000`. On the same timeline, WAL distance is roughly:

```text
0x50000000 - 0x4F000000 = 0x01000000 = 16 MiB WAL
```

**16 MiB of WAL ≠ 16 MiB of business rows**, nor does it equal **16 seconds**. Replay speed varies with I/O, query conflicts, transaction sizes, and workload. Track **byte lag + time/age + trends + end-to-end freshness**, not a single isolated number.

## 5. PostgreSQL Synchronous Replication Guarantees

In PostgreSQL, `synchronous_commit` works with `synchronous_standby_names` and standby state to define how far the primary waits before acknowledging `COMMIT`.

| Mode | Core guarantee (with a properly configured sync standby) | Guarantees commit is visible to reads on the waited-on standby? |
| --- | --- | --- |
| `local` | Primary flushes WAL locally; does not wait on standby | No |
| `remote_write` | Waits for standby to receive and write WAL to its OS filesystem | No |
| `on` | Waits for standby to flush WAL durably per configuration | **Not necessarily replayed** |
| `remote_apply` | Waits for chosen standby to replay/apply up to commit | **Yes**, on that confirmed standby per settings |
| `off` | Skips normal local WAL flush wait | No; also alters durability trade-offs |

**Two commonly overlooked limits:**

1. If `synchronous_standby_names` is unset, `remote_apply` or `remote_write` does not magically create a synchronous standby. Inspect the full cluster config rather than reading one setting in isolation.
2. `remote_apply` covers **the configured synchronous standby set**, not every other replica behind a load balancer. Cascaded or asynchronous replicas can still lag.

**Trade-off:** stronger consistency/durability raises **COMMIT latency** and couples availability to standby health. Never alter `synchronous_commit` in production just for a nightly batch without DBA review of OLTP latency, availability, and RPO.

## 6. How Much Consistency Does Each Batch Workload Need?

| Workload | Consistency requirement | Recommendation |
| --- | --- | --- |
| Analytics dashboard tolerating 2–5 min lag | Bounded eventual/stale reads | Replica with lag monitoring and corrections |
| Period-end financial reconciliation | **Exact** records/totals up to cutoff | Sealed snapshot/manifest, LSN barrier, or primary |
| Rerunnable deduplicated ingestion | At-least-once with strict contract | Replica + immutable staging + idempotent sink |
| Read-and-update workflow on same entity | Read-your-writes / transaction coherence | Prefer primary or explicit transactions |
| Detecting newest rows via `MAX(id)` | Commit-complete boundary required | Avoid lagging replicas or bare sequence IDs |
| Continuous CDC stream | Offset/commit ordering | CDC log + immutable micro-batches/staging |
| Immutable historical analytics | Historical frozen dataset | Replicas work great if retention aligns |
| Purge/delete based on recent writes | High freshness required | Never decide deletions from a stale replica |

Reading a replica works cleanly **when the input snapshot is sealed and replication catch-up is verified**. Conversely, "read all newest orders at the instant someone clicks Run" without a formal sealing protocol is unreliable even with single-digit millisecond lag.

## 7. Safe Design: Seal the Snapshot Before Partitioning

The cleanest verifiable pattern separates live mutating OLTP from job inputs:

1. OLTP keeps writing to the primary.
2. An ingestion process assigns a `snapshotId` or `businessBatchId` for batch data.
3. Rows are written to a **sealable staging table** on the primary; every row commits before sealing.
4. Commit a **seal marker**/manifest only once staging is complete; block further `INSERT`/`UPDATE`/`DELETE` into that snapshot after sealing.
5. After sealing, capture the **post-COMMIT WAL LSN** on the primary; allow replica reads only on nodes replayed past that marker.
6. `Partitioner` emits fixed ranges of the sealed snapshot.
7. Workers read replicas filtering `snapshot_id + range`, writing via idempotent writers.
8. Once all partitions finish, reconcile outputs and publish.

```mermaid
flowchart TB
    OLTP["Continuous primary ingest"] --> ST["Staging per snapshot"]
    ST --> SEAL["Commit seal marker on primary"]
    SEAL --> LSN["Capture WAL barrier after commit"]
    LSN --> MF[("Frozen manifest: snapshot, ranges, LSN")]
    MF --> GUARD{"Has replica replayed LSN?"}
    GUARD -->|No| WAIT["Bounded wait / safe fallback"]
    WAIT --> GUARD
    GUARD -->|Yes| P["Spring Batch Partitioner"]
    P --> W1["StepExecution range-1"]
    P --> W2["StepExecution range-2"]
    W1 --> R[("Read replica")]
    W2 --> R
    W1 --> SINK[("Primary business sink")]
    W2 --> SINK
    SINK --> REC["Reconcile + publish"]
    OLTP --> NEXT["New data → next snapshot"]
```

**A seal marker must carry real operational enforcement:** all snapshot writers have finished and committed, with zero "straggler" transactions still inserting into that snapshot. Merely flipping `snapshot.status = 'READY'` does not enforce immutability if other writers can still append rows afterward.

### 7.1. Illustrative Schema

```sql
CREATE TABLE invoice_snapshot (
    snapshot_id TEXT NOT NULL,
    invoice_id BIGINT NOT NULL,
    invoice_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, invoice_id)
);

CREATE TABLE snapshot_registry (
    snapshot_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    expected_rows BIGINT,
    expected_total NUMERIC(24, 2),
    sealed_at TIMESTAMPTZ,
    CHECK (status IN ('PREPARING', 'READY', 'ARCHIVED'))
);
```

One producer/ingester **must own** the `PREPARING → READY` transition after all input writes commit; never reuse a `snapshot_id` for continuously mutating rows. The DDL above **does not by itself block updates** to a `READY` snapshot; enforce immutability via permissions, transaction protocols, triggers, or append-only storage.

### 7.2. Crucial Fact About Multi-Worker Snapshots

PostgreSQL `REPEATABLE READ` freezes a snapshot **within one transaction** on one connection—it does **not** synchronize **one shared snapshot** across independent worker connections, especially across replicas at different WAL replay positions:

- Worker A opens its transaction when its replica is at LSN `X`.
- Worker B starts slightly later when its replica is at `X + Y`.
- Both hold locally consistent snapshots, yet **they observe different datasets** if the source mutates.

For deterministic results across workers and restarts, rely on **materialized immutable datasets** rather than hoping higher isolation on individual connections unifies them.

## 8. WAL Replay Barrier: Waiting for the Exact Point on the Replica

With PostgreSQL physical streaming replicas, enforce **read-after-seal visibility** using a **WAL LSN barrier**.

### 8.1. Capturing LSN After the Seal Transaction Commits

```sql
-- Execute on PRIMARY in a new statement/transaction
-- AFTER the transaction writing the snapshot + seal marker has COMMITted.
SELECT pg_current_wal_lsn() AS required_replay_lsn;
```

Capturing LSN **post-commit** yields a WAL position **no earlier than** the seal commit record (possibly slightly later if concurrent writes occurred). Never capture `pg_current_wal_lsn()` **before** committing the seal transaction and assume it covers the commit.

**Do not confuse with `MAX(invoice_id)`:** sequence allocations and commit order can diverge, so `MAX(id)` cannot prove a replica has replayed all transactions in a range.

### 8.2. Checking the Exact Replica the Worker Will Read

```sql
-- On the selected READ REPLICA, in the appropriate context:
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn,
    pg_last_wal_replay_lsn() >= CAST(:requiredLsn AS pg_lsn)
        AS replay_ready;
```

Operational requirements:

- **Require `is_standby = true`** if this path is strictly intended for standbys; if promoted, re-evaluate routing.
- `replayed_lsn` can be `NULL` before any replay; treat `NULL` as **not ready**, never as zero.
- Compare LSNs only within **the same PostgreSQL cluster lineage/timeline**. After a failover/promotion, re-verify topology rather than comparing raw LSNs across unrelated timelines.
- Check **the exact target replica**. Checking A while a load balancer routes the reader pool to lagging B invalidates the barrier.
- Once replay passes the barrier, open a **fresh transaction/snapshot** for reading; a `REPEATABLE READ` transaction opened before readiness retains its stale pre-barrier snapshot.
- This is a **point-in-time freshness gate**, **not** a global freeze if rows keep changing after sealing.

### 8.3. Bounded Wait with Explicit Timeout and Fallback

```text
input:
  requiredLSN = LSN captured after snapshot seal COMMIT
  replicaId   = worker's specific replica
  timeout     = 30 seconds (illustrative only)
  pollPeriod  = 250 ms (illustrative only)

while time remaining:
    check replica identity, timeline, and replay LSN
    if replica is in recovery AND replayLSN >= requiredLSN:
        allow reader to start from fresh snapshot
        return READY
    if replica failed/promoted/timeline mismatched:
        break and re-evaluate
    sleep with small backoff

on timeout:
    fail explicitly / pick another verified replica / read primary per policy
```

**Never poll forever**, as a disconnected replica or one stalled by recovery conflicts will miss SLAs indefinitely. **Falling back to the primary** preserves freshness at the cost of OLTP load: apply concurrency caps/admission control and operational alerts rather than dumping a hundred workers onto the primary at once.

### 8.4. Newer PostgreSQL Features

Newer PostgreSQL documentation (e.g., PostgreSQL 19) introduces explicit WAL/LSN waiting commands such as `WAIT` for `standby_replay`. Do not assume availability on PostgreSQL 15/16/17/18; across mixed fleets, polling `pg_last_wal_replay_lsn()` after verifying target identity and timeout remains portable and straightforward. Verify privileges, exact semantics, and engine version before adopting any wait command.

## 9. LSN Readiness Does Not Mean Exactly-Once or a Global Snapshot

Things an **LSN barrier does not solve**:

| Issue | Why it persists |
| --- | --- |
| Rows inserted **after** the seal marker | Replicas can replay them before/during reads; require immutable `snapshotId` |
| Two queries reading at different times | On mutable tables, each query sees a different state |
| Replica load balancer shifts nodes | Guarding A does not protect B |
| Failover creates a new timeline | LSN comparisons across timelines break |
| Worker restart | Must preserve the exact snapshot and partition mapping, not just an LSN |
| Output committed then worker crashes | Source LSN does not replace an idempotent writer |
| Filtered logical replication | Physical WAL barriers do not apply identically to logical subscribers |
| Business cutoff by `event_time` | WAL LSN tracks log replay position, not event-time watermarks |

### 9.1. A Subtle Bug: `READY` Status Published Before All Rows Committed

```text
T1: ingest worker pending, already assigned invoice_id=100.
T2: commits READY status, writes seal marker.
Manager captures requiredLSN after T2.
Replica replays up to requiredLSN, reads begin.
T1: finally COMMITs invoice_id=100.

=> Barrier passed, yet invoice 100 is still missing at read time.
```

The bug lies in the **sealing protocol**, not the replica barrier. A snapshot is truly sealed only after every snapshot writer has either committed or aborted, and `READY` is published **strictly afterward** under proper ownership and transaction controls.

## 10. Safe `DataSource` Routing for Spring Batch

A Spring Batch application typically has at least **three distinct DB access roles**:

1. **`JobRepository` metadata:** must read and write strongly consistent state for lifecycle and restarts.
2. **Input reader:** may read from a replica **when the consistency contract allows**.
3. **Business writer:** writes to the primary/sink with proper transactions and idempotency.

**Never route to a replica merely because SQL starts with `SELECT`.** `JobExplorer`, `JobRepository`, uniqueness checks, read–modify–write flows, and publish gates read metadata needing **high freshness**. A naive `AbstractRoutingDataSource` sending all `readOnly = true` transactions to replicas risks **stale `JobRepository`/`JobExplorer` reads** and broken state transitions.

### 10.1. Simplest and Safest Pattern: Explicit `DataSource`s

```java
// Dedicated DataSources configured with least-privilege permissions:
// primaryBatchDataSource: PRIMARY database hosting JobRepository
// replicaDataSource: replica permitted to SELECT snapshots
// businessWriteDataSource: PRIMARY database receiving output

@Bean("replicaInvoiceReader")
@StepScope
JdbcPagingItemReader<InvoiceRow> replicaInvoiceReader(
        @Qualifier("replicaDataSource") DataSource replicaDataSource,
        @Value("#{stepExecutionContext['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<InvoiceRow>()
            .name("replicaInvoiceReader")
            .dataSource(replicaDataSource)
            .selectClause(
                    "SELECT invoice_id, invoice_version, amount")
            .fromClause("FROM invoice_snapshot")
            .whereClause(
                    "WHERE snapshot_id = :snapshotId " +
                    "AND invoice_id >= :fromId " +
                    "AND invoice_id < :toId")
            .parameterValues(Map.of(
                    "snapshotId", snapshotId,
                    "fromId", fromId,
                    "toId", toId))
            .sortKeys(Map.of("invoice_id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new InvoiceRow(
                    rs.getLong("invoice_id"),
                    rs.getLong("invoice_version"),
                    rs.getBigDecimal("amount")))
            .pageSize(250)
            .saveState(true)
            .build();
}
```

`InvoiceRow` is an application domain record:

```java
record InvoiceRow(
        long invoiceId,
        long invoiceVersion,
        BigDecimal amount) {}
```

This targets **Spring Batch 5.x**; imports, `DataSource`/pool beans, `JobRepository` config, PostgreSQL driver versions, and routing/failover wiring are omitted. For Spring Batch 6.x, check exact builder APIs.

### 10.2. The Guard Must Run Before the Reader Opens Its Snapshot

`@StepScope` isolates the reader per `StepExecution`, yet it **does not guarantee** the LSN guard runs before the reader borrows a JDBC connection and begins reading. Run either a **manager preflight prior to dispatch** (when all workers read one pinned replica) or a worker startup guard prior to `ItemStream.open`.

**Worker startup contract:**

```text
partition context -> snapshotId/range/requiredLsn
             |
             v
select exact replica and verify topology
             |
             v
wait until that replica replayed requiredLsn
             |
             v
create/open reader transaction or connection
             |
             v
read immutable snapshot rows
             |
             v
write sink with idempotency; checkpoint
```

If `replicaDataSource` points to a load-balanced endpoint, verify **both the guard and the reader hit the exact same target node/policy**. Never check readiness on node A and read from node B unknowingly.

### 10.3. Worker Step Using the Writer's Transaction Manager

```java
@Bean("replicaReadWorkerStep")
Step replicaReadWorkerStep(
        JobRepository repository,
        @Qualifier("businessWriteTransactionManager")
            PlatformTransactionManager writerTransactionManager,
        @Qualifier("replicaInvoiceReader")
            ItemStreamReader<InvoiceRow> reader,
        @Qualifier("idempotentInvoiceWriter")
            ItemWriter<InvoiceRow> writer) {

    return new StepBuilder("replicaReadWorkerStep", repository)
            .<InvoiceRow, InvoiceRow>chunk(250, writerTransactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

**Critical transaction facts:**

- The reader borrows connections from **`replicaDataSource`**, while the writer uses **`businessWriteDataSource`** (primary). A local `DataSourceTransactionManager` on the primary **does not enlist** replica connections into one transaction.
- When `JobRepository` sits on a separate DB from the business sink, writer commits and metadata commits are **not atomic**. A crash between them can replay a chunk on restart.
- Even when metadata and writer share the primary, HTTP calls, broker messages, and file writes do not automatically roll back with DB transactions.
- Therefore, **source snapshots must be immutable and writers must be idempotent**; never claim "`chunk(...)` guarantees exactly-once."
- `readOnly = true` on a transaction is not a security boundary preventing accidental writes—enforce separate DB roles/permissions and explicit `DataSource` topology.

### 10.4. Never Route `JobRepository` to a Read Replica

A dangerous failure sequence:

```text
manager creates JobExecution -> PRIMARY
worker reads StepExecution metadata -> lagging REPLICA
worker sees missing metadata / stale status
worker retries wrongly or fails with "execution not found"
```

In distributed partitioning, manager and workers must share consistent metadata visibility; `JobRepository` needs a durable, writable, strongly consistent database. **Never point `JobRepository` at a read replica just to offload `SELECT`s.**

To scale metadata capacity, profile `JobRepository` workload, tune its pool, adjust `StepExecution` granularity, and scale metadata DB resources directly—never sacrifice correctness for stale routing.

## 11. `Partitioner`: Splitting Logical Ranges Independently of Replica Count

Having **three replicas** does not mean you should create exactly **three partitions**. Partition count controls execution/restart granularity; replica count is an I/O capacity dimension.

Example frozen manifest:

```json
{
  "businessBatchId": "billing-2026-11",
  "manifestId": "billing-snap-v1",
  "snapshotId": "snapshot-2026-11-v1",
  "requiredReplayLsn": "0/50000000",
  "ranges": [
    {"name": "range-000", "fromId": 0, "toId": 1000000},
    {"name": "range-001", "fromId": 1000000, "toId": 2000000},
    {"name": "range-002", "fromId": 2000000, "toId": 3000000}
  ]
}
```

**Illustrative data:** ranges must be computed from the real snapshot, verified disjoint, and confirmed to cover all eligible business records. `requiredReplayLsn` must be recorded post-commit from the seal transaction on the active cluster timeline.

### 11.1. Sample Java `Partitioner`

```java
record InvoiceSlice(String name, long fromId, long toId) {}

final class SealedInvoicePartitioner implements Partitioner {
    private final String snapshotId;
    private final String requiredReplayLsn;
    private final List<InvoiceSlice> slices;

    SealedInvoicePartitioner(
            String snapshotId,
            String requiredReplayLsn,
            List<InvoiceSlice> frozenSlices) {
        this.snapshotId = snapshotId;
        this.requiredReplayLsn = requiredReplayLsn;
        this.slices = List.copyOf(frozenSlices);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();
        for (InvoiceSlice slice : slices) {
            if (slice.fromId() >= slice.toId()) {
                throw new IllegalArgumentException("Invalid ID range");
            }
            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putString("requiredReplayLsn", requiredReplayLsn);
            context.putLong("fromId", slice.fromId());
            context.putLong("toId", slice.toId());
            if (contexts.putIfAbsent(slice.name(), context) != null) {
                throw new IllegalArgumentException(
                        "Duplicate partition name: " + slice.name());
            }
        }
        return contexts;
    }
}
```

This snippet omits manifest persistence and full gap/overlap validation. Production setups need a preflight verifying slice coverage, snapshot completeness, replication lineage, and staging presence.

**Key takeaways:**

- `gridSize` is a **hint** to `Partitioner`, not an obligation to emit exactly `gridSize` entries.
- Partition names, ranges, and `snapshotId` stay fixed across every restart of **the same `JobInstance`**.
- You may switch **which replica serves** a partition after an outage **only if** the replacement replica holds the exact snapshot/lineage and passes the LSN barrier—never change partition contents.
- Never store credentials, raw SQL, or JDBC `Connection` objects inside `ExecutionContext`.

### 11.2. Executor Pool Is Not a Cluster-Wide Replica Traffic Controller

```java
@Bean("replicaPartitionExecutor")
ThreadPoolTaskExecutor replicaPartitionExecutor() {
    ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
    pool.setThreadNamePrefix("replica-batch-");
    pool.setCorePoolSize(4);
    pool.setMaxPoolSize(4);
    pool.setQueueCapacity(12);
    return pool;
}

@Bean("replicaPartitionManager")
Step replicaPartitionManager(
        JobRepository repository,
        @Qualifier("replicaReadWorkerStep") Step worker,
        @Qualifier("sealedInvoicePartitioner") Partitioner partitioner,
        @Qualifier("replicaPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("replicaPartitionManager", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This configures a **local partitioned step** in Spring Batch 5.x. With remote partitioning, manager and workers run in separate processes with messaging transport and reply correlation; each worker node still enforces its replica readiness guard.

Setting `core = max = 4` bounds **only that pool's tasks**. Across four pods with independent pools, up to 16 tasks run concurrently. Enforce **replica admission quotas** to cap heavy readers per DB instance; `gridSize` is not a cluster-wide limit.

## 12. Read-Only Replicas Can Cancel Long-Running Queries

A PostgreSQL read replica must continuously replay WAL to stay caught up with the primary. Long-running queries on a hot standby can hold snapshots or conflict with cleanup/DDL WAL replay, triggering **recovery conflicts**.

Common symptoms:

- Batch queries canceled with recovery-conflict errors.
- Rising `pg_stat_database_conflicts`.
- Climbing `replay_lag` / WAL bytes behind as apply stalls.
- Slower queries due to I/O contention against WAL replay.
- One replica falling behind peers due to CPU, disk, network, or ad-hoc analytics load.

### 12.1. Two Configuration Groups and Their Trade-Offs

| PostgreSQL setting | What it helps with | Cost / risk |
| --- | --- | --- |
| `max_standby_streaming_delay` | Lets standby wait briefly before canceling conflicting queries | Long waits build replication lag; **not** a per-query timeout |
| `max_standby_archive_delay` | Same for archive-mode WAL replay | Depends on replay/archive state |
| `hot_standby_feedback` | Reduces cleanup conflicts by reporting standby snapshot needs | Primary retains dead tuples longer, causing **table bloat** |
| Query `statement_timeout` | Bounds overly long queries | Too low triggers failures/retry storms |
| Shorter chunk/query transactions | Releases resources and snapshots sooner | Slightly higher commit/paging overhead |
| Dedicated analytic replica | Isolates heavy read workloads | Still carries lag, maintenance, and infra cost |

Never blindly set `max_standby_streaming_delay = -1` just to "avoid cancellations": the standby can **fall drastically behind on replay**. For jobs needing freshness, "the query finished" with hours-stale data is still a business failure. Coordinate trade-offs with DBAs.

### 12.2. Layered Timeouts and Retries

- A query canceled due to standby recovery conflict is a **replica query error**, not necessarily corrupt input.
- Never infinitely retry the exact same 30-minute query immediately against a lagging replica; you risk worsening replay stalls.
- Use bounded retries, backoff, and guarded replica fallback (or primary fallback under admission limits).
- When switching replicas, preserve compatible `snapshotId`, partition range, and checkpoints.
- If the source is mutable, retrying on another replica may observe shifted data—**never call that a safe restart**.

## 13. Replication Lag and Throughput Are Not the Same Problem

Adding more workers reading a replica can:

- Raise replica CPU and read I/O, **slowing WAL replay**.
- Increase disk/cache contention between readers and the WAL apply process.
- Increase client network traffic without increasing primary write capacity.
- Exhaust connection slots.
- Increase `JobRepository` metadata writes from overly tiny `StepExecution`s.
- Cause Replica B to lag behind Replica A, creating uneven data views.

### 13.1. Scaling Illustration (Hypothetical Numbers)

Suppose we read a 400 GB sealed snapshot:

| Concurrent readers | Job runtime | Replica replay lag P95 | Notes |
| ---: | ---: | ---: | --- |
| 1 | 220 min | 0.3 sec | Baseline |
| 2 | 130 min | 0.5 sec | Strong speedup |
| 4 | 78 min | 1 sec | Headroom remains |
| 8 | 65 min | 6 sec | Storage nears saturation |
| 16 | 72 min | 25 sec | Query contention and lag rise |
| 32 | 90 min | 90 sec | Risks breaching freshness SLA |

**All figures are purely illustrative**, not an official PostgreSQL benchmark. Never declare a replica "handles 16 threads easily" simply because CPU sits at 60%; storage IOPS, WAL replay, query conflicts, and cache pressure bottleneck first.

### 13.2. Unequal Capacity Across Replicas

Do not split 12 workers evenly "4 + 4 + 4" if:

- Replica A sits in the same availability zone as workers while B/C sit cross-zone.
- One replica has weaker disk/CPU, ongoing maintenance, or analytics traffic.
- Replica C is catching up on WAL after a network blip.
- Query/data skew piles large partitions onto one node.

A scheduler can weigh **replica readiness + available capacity** at dispatch time while preserving **stable source identity and error handling**. Under backpressure, throttle admission or pause dispatch—never alter snapshots or ranges mid-restart to "rebalance" a failed `JobInstance`.

## 14. PostgreSQL Replication Monitoring Queries

### 14.1. On PRIMARY: Inspect Each Streaming Standby

```sql
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    pg_wal_lsn_diff(
        pg_current_wal_lsn(),
        replay_lsn
    ) AS replay_bytes_behind,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

- `pg_stat_replication` is a **primary** view listing active WAL sender connections.
- `replay_bytes_behind` compares **current primary LSN against standby-reported `replay_lsn`** and may be `NULL`. It is a lag indicator, not a global consistency guarantee.
- `write_lag`, `flush_lag`, and `replay_lag` reflect WAL sync/response intervals per PostgreSQL docs; **`NULL` does not mean zero lag**.
- Full statistics visibility requires appropriate roles/privileges.
- Across failovers/timelines, never compare old-cluster LSNs against nodes on a different lineage.

### 14.2. On REPLICA: Verify Receive and Replay

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS receive_lsn,
    pg_last_wal_replay_lsn() AS replay_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_xact_time;
```

```sql
SELECT
    status,
    receive_start_lsn,
    written_lsn,
    flushed_lsn,
    latest_end_lsn
FROM pg_stat_wal_receiver;
```

**Version note:** `pg_stat_wal_receiver` columns vary across PostgreSQL major versions; check the second query against your engine before deploying. Functions like `pg_last_wal_receive_lsn` and `pg_last_wal_replay_lsn` are far more portable for platform monitoring.

### 14.3. Standby Recovery Conflicts

```sql
SELECT
    datname,
    confl_tablespace,
    confl_lock,
    confl_snapshot,
    confl_bufferpin,
    confl_deadlock
FROM pg_stat_database_conflicts
ORDER BY datname;
```

These are cumulative per-database counters; track **deltas over time** rather than raw totals. If `confl_snapshot` spikes during batch hours, inspect long-running reader queries, WAL replay, and vacuum cleanup conflicts.

### 14.4. Never Treat "Last Replay" Age as a Standalone SLA

```sql
SELECT now() - pg_last_xact_replay_timestamp()
    AS time_since_last_replayed_transaction;
```

When primary traffic is quiet, this value grows even though the replica applied all available WAL. Use it only as a secondary signal of the latest replayed transaction's age—**not true replication delay**—paired with LSN lag and producer activity.

## 15. Optimizing Connections and Query Routing

### 15.1. Budgeting Connections

Suppose a system has:

- Three replica nodes, each allowing **at most 50 batch connections** after reserving headroom for other apps/maintenance.
- 12 worker pods, each with a Hikari pool `maximumPoolSize = 20`.
- Uncoordinated, theoretical max capacity across 12 pools hits **240**, far exceeding the 150-connection budget across all three replicas.

While all 240 connections may not be active simultaneously, **oversubscription risk** is real. Enforce per-replica quotas/routing limits alongside budgets for the primary sink and `JobRepository`.

### 15.2. Separate Read Pools from Write/Metadata Pools

| Pool | DB endpoint | Policy |
| --- | --- | --- |
| Input reader pool | Pinned replica or readiness-guarded router | Read-only permissions, latency/lag caps |
| Business writer pool | Primary / sink | Transactions, idempotency, commit timeouts |
| `JobRepository` pool | Primary metadata DB | Read/write-consistent, never stale-routed |
| Admin / monitoring pool | Primary + replicas | Least privilege, low-frequency queries |

Never lump all `DataSource`s under one `@Primary` bean and assume reader/writer qualifiers survive refactors intact. Assert `pg_is_in_recovery()` per pool in startup/integration tests to verify endpoints in every environment.

### 15.3. Read-Only Queries Do Not Guarantee Consistency

`Connection.setReadOnly(true)` or `@Transactional(readOnly = true)` are transaction hints/configurations; they **do not check** whether a replica has replayed up to a required marker. In `readOnly`-based routing setups, `JobRepository` metadata reads can accidentally hit stale replicas. **Routing and freshness guards are two separate layers.**

## 16. Restarts, Replays, and Correctness Under Replica Lag

### 16.1. Failure When Partitioning Live Mutable Data

```text
JobInstance A:
    partition-000: id [0, 1000000)
    partition-001: id [1000000, 2000000)

Worker partition-001 reads replica B at 01:01:
    replica has not yet replayed record id=1500001 (committed on primary).
    worker finishes scanning its ID range and reports COMPLETED.

01:02 replica B catches up.
01:10 job fails in partition-000, restarts JobInstance A.

Spring Batch typically skips already-COMPLETED partition-001.
=> Record id=1500001 may be permanently missing from A's output.
```

This is a **completeness failure**, not a `JobRepository` bug. The framework sees only that the worker finished its query; it cannot know the replica lacked committed records.

### 16.2. Two Mandatory Rules

1. **Frozen snapshot/manifest:** never mutate source data or reassign partition names/ranges across restarts.
2. **Per-replica readiness:** before any worker scans, confirm that exact replica applied the seal marker, or route to a verified primary/replica.

When snapshots cannot be frozen, consider CDC/offsets + micro-batches, overlap/reconciliation windows, or consistent exports rather than assuming concurrent live-replica reads yield a complete set.

### 16.3. Re-Apply the LSN Guard After Reconnects

A replica connection can drop mid-run. If the pool silently reconnects to a different node, the worker **must not assume the new node already passed the barrier**. Re-verify target identity, replay position, timeline, and reader snapshot/offset before resuming. If source identity and checkpoint alignment cannot be restored, **fail safely** for operator intervention.

### 16.4. Illustrative Idempotent Writer

```sql
CREATE TABLE invoice_projection (
    business_batch_id TEXT NOT NULL,
    invoice_id BIGINT NOT NULL,
    invoice_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (business_batch_id, invoice_id)
);

INSERT INTO invoice_projection (
    business_batch_id, invoice_id, invoice_version, amount
)
VALUES (
    :batchId, :invoiceId, :invoiceVersion, :amount
)
ON CONFLICT (business_batch_id, invoice_id)
DO UPDATE SET
    invoice_version = EXCLUDED.invoice_version,
    amount = EXCLUDED.amount
WHERE invoice_projection.invoice_version < EXCLUDED.invoice_version;
```

**Identical or older** replays will not downgrade versions; however, receiving the same `invoice_version` with a differing amount violates source invariants and warrants failing/reconciling. This SQL does not guard emails, HTTP payments, or broker messages—external side effects still need dedicated deduplication or outboxes.

### 16.5. `JobRepository` and Business Sink Use Separate Transactions

If the writer commits to the primary sink before metadata checkpoints persist, a chunk can replay on restart. Replica lag complicates recovery further; **idempotent writers** and reconciliation remain mandatory.

**Never** edit `BATCH_*` tables to force completion, fake remote replies, or bump identifying `run.id` and call it a restart—a fresh `JobInstance` re-runs from scratch per job flow.

## 17. Failover: A Replica Can Be Promoted to Primary

Failovers invalidate several assumptions at once:

- A former read replica may become the **new primary**.
- The old primary may be demoted or fenced off.
- Rebuilt replicas may catch up from a new source/timeline.
- LSN values cannot be compared across **unrelated WAL histories/timelines**.
- Connection pools may hold stale connections failing as roles flip.
- `synchronous_commit` and sync standby lists may shift post-failover.
- Under async replication, promoting before all WAL arrives means **RPO may be non-zero**, depending on failover timing.

### 17.1. Mid-Job Failover Runbook

1. Pause automatic dispatch and fallback while topology settles.
2. Confirm the new primary via HA control plane and role queries.
3. Verify `JobRepository` metadata consistency and `JobInstance` history.
4. Confirm sealed snapshots/manifests replicated cleanly onto the new topology; if WAL loss occurred, **never treat it as the identical snapshot** merely because IDs match.
5. Drain/fence old workers to prevent dual-generation writes.
6. Re-establish replay barriers for the active cluster/timeline; never compare old LSNs blindly.
7. Restart **the same `JobInstance`** only if sources, checkpoints, and metadata align; otherwise run a formal correction/rerun plan.
8. Reconcile unique outputs and publish markers, not merely job status.

### 17.2. Read Replica Failover ≠ Distributed Atomic Transaction

Source replica, sink primary, `JobRepository`, and messaging middleware rarely share **one XA distributed transaction**. Failures across boundaries cause replays, reply timeouts, or redeliveries. Handle them with bounded retries, clear transaction boundaries, idempotency, and runbooks—never promise end-to-end exactly-once from replication alone.

## 18. Deliberately Testing Consistency and Lag

Benchmarking only when replicas are healthy proves nothing. Induce lag to prove batches **never silently complete with missing data**.

| Test | How to stage it | Outcome to prove |
| --- | --- | --- |
| **A. Commit before replay** | Commit new invoice on primary; hold replica before apply | Worker waits at barrier/fallback; never scans short and marks `COMPLETED` |
| **B. Two replicas with unequal lag** | A applies first; B lags | Worker targeting B enforces its own guard rather than reusing A's check |
| **C. Load balancer shifts node** | Route reader to a lagging replica | Revalidates or fails cleanly instead of reading stale data silently |
| **D. Snapshot marked `READY` early** | One writer commits after seal | Preflight catches contract violation or coverage check fails |
| **E. Long query on standby** | Trigger cleanup/replay conflict in test env | Bounded retry/timeout, conflict metrics recorded, zero data loss |
| **F. Load-induced replay lag** | Scale workers alongside OLTP WAL writes | Admission control throttles load instead of opening unbounded workers |
| **G. Worker crash mid-chunk** | Kill pre-commit then restart | Clean checkpoints/transactions; unique output |
| **H. Sink commits, metadata fails** | Block `JobRepository` post-sink commit | Idempotent replay; clean reconciliation |
| **I. Primary failover** | Promote standby in test topology | Topology/LSN guard rejects stale timeline comparisons |
| **J. Replica promoted mid-query** | Flip role/endpoint mid-worker | Connection/transaction handled cleanly without skips |
| **K. Snapshot mutated post-seal** | `UPDATE`/`DELETE` a row after seal | Blocked or flagged by fingerprint mismatch |
| **L. Late arrival backfill** | Commit older event-time row after batch | Routed to correction/next batch per contract |
| **M. Concurrent OLTP + batch** | Heavy read queries alongside primary load | Primary SLA, replica lag, and throughput stay within budget |

### 18.1. Inducing Controlled Lag in Test Environments

In staging PostgreSQL with admin privileges, **pausing WAL replay** or throttling replication/network induces lag cleanly to test barrier timeouts and recovery. PostgreSQL provides replay control functions, though **never run them in production for testing**. Keep pauses brief while monitoring WAL retention, replication slots, and disk space.

Never rely on `Thread.sleep(100)` "hoping the replica still lags"—that breeds flaky tests. Coordinate tests with latches, chaos proxies, replication telemetry, and deterministic timeouts.

### 18.2. Mandatory Assertions

- **Single `JobInstance`** with stable identifying `manifestId` across restarts.
- `requiredReplayLsn` confirmed on **the exact target replica** before opening the reader transaction.
- Zero partitions scan required slices while a node isn't ready.
- Final `JobExecution` becomes `COMPLETED` only after business reconciliation passes.
- Every source record produces exactly one output per business key/version; zero missing rows or duplicate side effects.
- Zero role-misrouted primary/replica connections, even post-failover.
- Long-running standby reads never push `replay_lag` past policy unalerted.
- Retries/reader reopens never skip rows due to checkpoints spanning mismatched snapshots.
- On guard timeouts, behavior is explicit—fail, bounded wait, or controlled fallback—never silent false success.

## 19. System Observability and Alerting

### 19.1. Minimum Metrics

| Suggested metric | Purpose |
| --- | --- |
| `replica_replay_bytes_behind` | WAL apply distance from primary |
| `replica_replay_lag_seconds` (per provider semantics) | Approximate lag and trend |
| `replica_readiness_wait_seconds` | Time workers spend waiting for seal marker |
| `replica_readiness_timeouts_total` | Guard timeouts exceeding SLA |
| `replica_identity_mismatch_total` | Wrong node/role/timeline or load-balancer shift |
| `replica_conflict_cancellations_total` | Queries canceled by recovery conflicts |
| `replica_read_connections_active` | Pool pressure per replica |
| `replica_query_duration_seconds` | P95/P99 query latency |
| `primary_wal_generation_bytes_per_second` | WAL emission rate from OLTP/staging |
| `batch_partition_duration_seconds` | Partition skew and tail latency |
| `batch_unique_output_rows` | Deduplicated business outputs |
| `batch_reconciliation_mismatch_total` | Source/target discrepancies |
| `batch_primary_fallback_total` | Workers falling back to primary |
| `batch_job_restart_total` | Tracks RTO and recovery load |

These metric names are **illustrative suggestions**, not all built into Spring Batch or Prometheus out of the box. Avoid high-cardinality labels like `invoiceId` or `JobExecutionId` on metrics; use structured logs and traces for per-item/per-execution forensics.

### 19.2. Alert Beyond Raw Replay Lag

- `replay_lag` rising alongside `oldest_batch_wait_age` and readiness timeouts.
- Low average lag while **one specific replica** lags badly and still receives dispatches.
- `pg_stat_database_conflicts` climbing during long batch queries.
- High replica connections/CPU/IOPS paired with falling apply rate.
- Source snapshot is `READY`, yet one replica never reaches `requiredLsn`.
- Sudden spike in primary fallbacks degrading OLTP latency.
- Workers marked `COMPLETED` yet sink reconciliation fails.
- Post-failover reader connections pointing at the wrong role/timeline.
- Growing replication slot/WAL retention threatening disk exhaustion.

`replay_lag` returning `NULL` does not necessarily mean "0"—idle primaries can leave no recent measurement. Handle **`UNKNOWN`** explicitly in alerts and readiness gates.

## 20. Runbook: Choosing Read Targets by Consistency Requirement

### Step 1 — Lock the Business Consistency Contract

How much staleness is permitted? Must every transaction up to a cutoff be included? Are corrections/backfills allowed? Is source data mutable?

### Step 2 — Map Real Topology

Which node is primary, which are replicas, physical vs. logical replication, async vs. sync? Which replicas are actively receiving/replaying WAL, and did any recent failover occur?

### Step 3 — Seal Snapshot and Manifest

For critical batches, create a sealed snapshot/manifest, capture post-COMMIT WAL LSN, and freeze partition range ownership.

### Step 4 — Select Replicas by Readiness and Headroom

For each target, verify role/timeline, `replay_lsn >= barrier`, and DB connection/CPU/IOPS headroom before dispatching. Prevent load balancers from silently switching targets without revalidation.

### Step 5 — Enforce Transaction Boundaries

Bind `JobRepository` to a consistent primary metadata DB, writers to the primary sink, and readers to verified pinned replicas; document non-atomic commit boundaries and idempotency.

### Step 6 — Monitor During Execution

Watch per-replica lag, query conflicts, partition progress, pool waits, primary fallbacks, `JobRepository` health, and business reconciliation.

### Step 7 — Recover the Exact `JobInstance`

On worker failure, confirm the source snapshot is intact, reconnected replicas pass the barrier, and partition IDs/ranges/checkpoints match. Never increment `run.id` to spawn a brand-new `JobInstance` as a disguised "retry."

### Step 8 — Publish Only After Reconciliation

Once required partitions finish per policy, verify expected record counts, unique keys, and monetary totals before publishing. On mismatches, trigger failure/correction workflows—never declare success merely because zero exceptions fired.

## 21. Case Study: Multi-Replica Revenue Reporting

An e-commerce platform processes **120 million orders/day**. The primary ingests orders 24/7 while three read replicas serve analytics. A nightly Spring Batch job launches at 00:05, splitting 24 hourly partitions by `created_at` for the prior day.

**Initial design:**

1. Each worker queries any replica behind a read load balancer.
2. Manager captures `MAX(order_id)` on the primary at 00:05.
3. Workers filter `created_at` and `order_id <= highWatermark`.
4. A partition hits a replica lagging 20 seconds, missing orders committed right before 00:05.
5. Worker reports `COMPLETED`; the job finishes with understated revenue totals.
6. The next day the replica has caught up, yet the completed `JobInstance` never automatically re-reads the missed rows.

**Improved design:**

1. Upstream builds a per-business-day **staging/snapshot** with explicit late-arrival and correction rules.
2. Wait for all snapshot ingest transactions to commit, seal the manifest, and record expected counts/totals.
3. Capture post-seal-COMMIT WAL LSN on the primary.
4. Manager emits 24 deterministic logical partitions from fixed snapshot ranges.
5. Each worker selects a replica with capacity and waits for **that specific replica** to reach `replay_lsn >= requiredLsn`.
6. `@StepScope` readers query `snapshot_id + range` on the replica; writers `UPSERT` into the primary sink using business keys/versions.
7. Monitor `pg_stat_replication`, conflict cancellations, query durations, pool saturation, and per-replica work skew.
8. If a node lags, bound waits and switch to another verified replica or fall back to primary under admission caps—never silently skip.
9. On worker crash, restart **the same `JobInstance`/manifest** with idempotent writer replay.
10. Reconcile total orders, total revenue, and unique order IDs before publishing dashboards.
11. Late arrivals for a closed day enter a separate **correction/backfill** batch rather than mutating the sealed manifest.

**Metrics to evaluate:** runtime, P95 replay wait, fallback counts, primary latency, replica I/O/CPU, recovery conflicts, unique output counts, and total revenue. Higher throughput with wrong revenue is **not successful scaling**.

## 22. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "Replicas are read-only, so data is always consistent." | They can lag the primary; read-only ≠ fresh. |
| "Three replicas equal three shards." | Replicas duplicate data; sharding partitions data. |
| "Once primary commits, every replica sees it immediately." | Async replicas have receive and replay lag. |
| "`synchronous_commit=on` guarantees standby apply." | With a sync standby, `on` waits for WAL flush—not necessarily replay. |
| "`remote_apply` keeps every cluster replica in sync." | Applies only to chosen sync standbys; other nodes can still lag. |
| "`pg_last_wal_receive_lsn` suffices for reading new data." | Received WAL is not yet replayed. |
| "`now() - pg_last_xact_replay_timestamp()` always equals true lag." | Idle primaries inflate this even when standbys are caught up. |
| "`replay_lag = NULL` means zero lag." | `NULL` may mean no recent measurement exists. |
| "`MAX(id)` reflects commit order." | Sequence allocation and commit order can diverge. |
| "Passing an LSN barrier gives a global snapshot." | It guarantees a minimum replay point, not future write freeze. |
| "`REPEATABLE READ` per worker gives a shared snapshot." | Independent connections/replicas take separate snapshots. |
| "`JobRepository` read-only queries can hit replicas." | Risks stale metadata reads breaking lifecycle and restarts. |
| "`@Transactional(readOnly=true)` guarantees consistent reads." | It configures read-only mode, not replica freshness checks. |
| "More workers always run faster." | Replica IOPS, WAL replay, and query conflicts can saturate. |
| "Switching replicas post-failover needs no validation." | Must verify role, timeline/lineage, barrier, and data intactness. |
| "`gridSize(4)` means four replicas or four partitions." | It is a partition hint, distinct from replica count and concurrency. |
| "A `COMPLETED` partition re-runs automatically once replica catches up." | Spring Batch cannot tell a stale read skipped rows. |
| "DB UPSERT makes HTTP/APIs exactly-once." | APIs, brokers, and emails need independent idempotency. |
| "Disabling `hot_standby_feedback` has zero trade-offs." | Trades primary bloat against standby query cancellations. |
| "Replica failover is just swapping a JDBC URL." | Metadata, snapshots, WAL lineage, and RPO can all shift. |

## 23. Self-Check

**Q1.** A transaction commits on the primary; the replica's `receive_lsn` passes the commit LSN while `replay_lsn` remains behind. Should a worker start reading data needing that transaction?

*Hint:* No. Receiving WAL does not make changes applied or query-visible; wait for a replay barrier or read primary/appropriate snapshot.

**Q2.** Why is `synchronous_commit=on` with a synchronous standby still different from `remote_apply`?

*Hint:* `on` waits for standby WAL flush; `remote_apply` waits for the selected standby to replay the commit for query visibility.

**Q3.** A job captures `MAX(id)=1000` while transaction `id=999` is uncommitted during reads. Later `id=999` commits, and the next batch queries `id > 1000`. What happens?

*Hint:* Record 999 is permanently skipped; use sealed snapshots, commit-aware watermarks, or CDC instead of raw sequence IDs.

**Q4.** Worker A checks Replica A replayed LSN X, then the reader's JDBC pool routes to lagging Replica B. Is the guard still valid?

*Hint:* No. Readiness must bind to the exact node/lineage being read, or re-verify before reading.

**Q5.** A replica query cancels due to standby WAL cleanup conflicts. What should you do before setting `max_standby_streaming_delay` to unlimited?

*Hint:* Measure recovery conflicts, latency, and lag; tune queries/chunks, apply bounded retries, and evaluate primary bloat vs. `hot_standby_feedback` with DBAs.

**Q6.** `JobRepository` lives on primary, yet an `AbstractRoutingDataSource` routes every `readOnly` transaction to a replica. What is the risk?

*Hint:* Metadata reads can go stale, corrupting `StepExecution` state; dedicate an explicit primary metadata pool.

**Q7.** After a job fails and restarts, can you route workers to a different replica?

*Hint:* Only when input snapshot and partition identities remain fixed, the new node holds valid data/lineage and passes the LSN barrier, and checkpoints stay compatible.

## 24. Production Checklist

- [ ] Defined consistency contracts per batch workload rather than assuming stale reads are always fine.
- [ ] Separated primary, physical replica, logical subscriber, sharding, and read routing concepts.
- [ ] Verified actual async/sync replication mode and synchronous standby policies.
- [ ] Never conflated `receive/flush` with `replay`, or one node's `remote_apply` with all replicas.
- [ ] Enforced immutable snapshots/manifests/partition ranges for completeness-critical jobs.
- [ ] Executed seal **strictly after all snapshot writes committed**; blocked post-seal mutations.
- [ ] Captured `requiredReplayLsn` **post-seal COMMIT** from the authoritative cluster primary.
- [ ] Enforced worker readiness guard on the exact target replica/timeline before opening reader snapshots.
- [ ] Guard implements timeouts, bounded fallback/admission control, and role/promotion detection.
- [ ] `@StepScope` readers use unique deterministic sort keys over immutable datasets.
- [ ] `JobRepository` uses a read/write-consistent primary metadata pool, never stale replicas.
- [ ] Business writers target the primary sink with explicit transactions and idempotency.
- [ ] Recognized multiple `DataSource`s have separate transaction boundaries; never assumed free exactly-once.
- [ ] Partition IDs, reader state, and identifying `JobParameters` stay fixed across restarts.
- [ ] Never treated `gridSize` as a cluster-wide concurrency cap or replica count.
- [ ] Monitored per-replica WAL replay lag (bytes/time), CPU/IOPS, connections, and conflict cancellations.
- [ ] Tested hot standby query cancellations, replay slowdowns, and backpressure.
- [ ] Tested deliberate replica lag, load-balancer node switches, and fallback semantics.
- [ ] Tested primary failovers, timeline/LSN validation, and snapshot recovery.
- [ ] Tested worker crashes post-sink commit pre-metadata/reply with idempotent writer replay.
- [ ] Aligned RPO/RTO, snapshot retention, and metadata/replica privileges with DBA/SRE.
- [ ] Alerting handles `UNKNOWN` `replay_lag` and readiness SLA breaches.
- [ ] Outputs publish only after reconciling source coverage, unique business rows, and totals.
- [ ] Backfill/correction path handles late arrivals outside sealed snapshots.
- [ ] Benchmarked worker and replica counts under realistic peak OLTP and WAL generation.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, multi-threaded/remote steps, and worker metadata.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Java partitioned steps, `Partitioner`, and `TaskExecutor`.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence, transactions, and restartability.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): `JdbcPagingItemReader` and unique sort keys.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `ExecutionContext`, and `JobParameters`.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream` checkpoints and restarts.
- [PostgreSQL — Log-Shipping Standby Servers](https://www.postgresql.org/docs/current/warm-standby.html): streaming replication, synchronous standbys, and `remote_apply`.
- [PostgreSQL — Replication Configuration](https://www.postgresql.org/docs/current/runtime-config-replication.html): hot standby, delays, recovery conflicts, and feedback.
- [PostgreSQL — WAL Configuration](https://www.postgresql.org/docs/current/runtime-config-wal.html): `synchronous_commit` and durability/apply semantics.
- [PostgreSQL — Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_replication`, `pg_stat_wal_receiver`, and lag fields.
- [PostgreSQL — System Administration Functions](https://www.postgresql.org/docs/current/functions-admin.html): `pg_current_wal_lsn`, `pg_last_wal_replay_lsn`, `pg_is_in_recovery`.
- [PostgreSQL — Hot Standby](https://www.postgresql.org/docs/current/hot-standby.html): standby queries, recovery conflicts, and `hot_standby_feedback`.
- [PostgreSQL 19 — WAIT](https://www.postgresql.org/docs/current/sql-wait.html): version-specific WAL visibility wait syntax; do not use on unsupported releases.

**Remember:** database replicas **scale read capacity**, yet they **do not automatically give a Spring Batch job a globally consistent snapshot**. To be both fast and right, freeze immutable inputs, enforce a **WAL replay barrier on the exact target replica**, keep `JobRepository` and writers on strongly consistent databases, cap concurrency against lag and IOPS, test failovers/restarts, and **reconcile business outputs**. A job reporting `COMPLETED` after reading stale data can still be a **data-missing** job.
