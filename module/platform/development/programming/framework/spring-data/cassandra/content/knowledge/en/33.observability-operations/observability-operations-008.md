# Impact of Repair, Backup, and Restore on the Application

In **SPRING_DATA_CASSANDRA**, Java applications access Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL queries. Because Cassandra distributes data across multiple replicas, application correctness and stability do not depend solely on calling `save()` or `SELECT`. Operational tasks such as **repair**, **backup**, and **restore** can alter resource utilization, replica synchronization state, data freshness, and request-handling capacity.

This lesson belongs to the **Observability and Operations** chapter and explains the mechanics of these three operations along with what a Spring Data Cassandra application must prepare for: choosing partition keys and consistency levels, measuring latency, controlling retries, keeping operations idempotent, proactively designing RPO/RTO, and testing data recovery. In a distributed data model, "the request succeeded", "the data is backed up", and "the business workflow can recover" are **three distinct guarantees**.

## 1. Introductory Scenario: The Application Keeps Running, Yet Results Change

Consider a booking service with two Cassandra tables:

- `reservation_by_slot`: queried by `(resource_id, slot_start)` to determine which request owns a time slot; this is the source of truth preventing double-booking.
- `reservation_by_user`: displays each user's booking history; this table serves a different query pattern and may be updated later from business events.

Requests go through repositories or `CassandraTemplate`, while contended operations use conditional CQL (`IF NOT EXISTS` or `IF state = ...`). The application also calls an external payment gateway outside Cassandra.

Three situations can occur:

1. During **repair**, replicas exchange data and consume additional CPU, disk I/O, and network bandwidth. The API still returns results, yet p99 latency climbs and some requests time out.
2. During **backup**, snapshots save state across nodes while new transactions keep writing. A backup is not automatically a cluster-wide point-in-time ACID snapshot.
3. After a **restore** from an older backup, booking rows or projection tables may revert to a state prior to a completed payment. If the application only reads Cassandra without reconciling against the payment system, business outcomes can be wrong even though Cassandra starts up cleanly.

Therefore, the application needs a **consistency and recovery contract**, and operations teams need a verifiable runbook. Repair, backup, and restore address different failure modes.

## 2. Distinguishing Repair, Backup, and Restore

| Activity | Primary goal | What changes in Cassandra? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| **Repair** | Reconcile data across available replicas so they converge via anti-entropy. | Compares token ranges, detects differences, and synchronizes needed data; adds validation/streaming load. | Does not create an independent backup against losing all replicas; does not roll back a transaction; does not create a cluster-wide snapshot. |
| **Backup** | Preserve a copy of data usable after incidents, accidental deletion, or data loss. | Snapshots SSTables; may collect incremental backups and commitlogs per policy. | Does not inherently provide point-in-time recovery (PITR), RPO=0, cluster-wide consistency, or guaranteed restore success. |
| **Restore** | Bring saved data back into a suitable Cassandra environment. | Loads saved data, restores schema, and/or replays logs according to version procedures. | Does not automatically synchronize state with payment systems, message brokers, caches, or external side effects executed after the backup timestamp. |

A backup can be **completely intact at the file level** yet **insufficient at the business level** if schema, metadata, event replay workflows, and external reconciliation capabilities are missing. Conversely, a successful repair cannot rescue a scenario where all replicas deleted a record due to the same valid mutation.

```mermaid
flowchart LR
    A["Replica A"] <--> |"Anti-entropy repair"| B["Replica B"]
    A <--> |"Anti-entropy repair"| C["Replica C"]
    A --> D["Snapshot / SSTable"]
    B --> E["Snapshot / SSTable"]
    C --> F["Snapshot / SSTable"]
    D --> G[("Independent backup store")]
    E --> G
    F --> G
    G --> H["Controlled restore"]
    H --> I[("Recovered cluster")]
    I --> J["Business reconciliation with external systems"]
```

## 3. Why Can Replicas Diverge?

Cassandra distributes each partition by token and replication strategy. With replication factor **RF = 3**, three replicas store the same logical slice of data; a write can be acknowledged as successful once enough replicas respond to satisfy the client's consistency level, **without all replicas necessarily holding the identical value at that exact instant**.

Example in one datacenter with RF=3:

| Operation | Example response condition | What the application observes |
| --- | --- | --- |
| Write at `LOCAL_ONE` | One replica in the local datacenter responds. | Other replicas may not yet have received the mutation at response time. |
| Write at `LOCAL_QUORUM` | Two of three local replicas respond. | Increases acknowledging replicas, yet one replica may still lag. |
| Read at `LOCAL_ONE` | One local replica serves the read. | May read stale data if that replica has not converged. |
| Read at `LOCAL_QUORUM` | Two of three local replicas serve the read. | Read/write quorums overlap under matching conditions, increasing likelihood of observing acknowledged writes. |

The common rule `R + W > RF` for overlapping quorums is helpful when replication, topology, operation, and timing assumptions hold. It **does not** turn a sequence of CQL calls into an ACID transaction, does not replace LWT when contention protection is required, and does not make all replicas identical instantaneously.

Replicas disrupted by networking, temporary node outages, or overload can miss mutations. Cassandra uses different mechanisms to help data converge, such as hints, read repair in supported scopes, and **anti-entropy repair**. These play distinct roles: a read occasionally repairing a few discrepancies is not equivalent to a scheduled repair scanning all required token ranges.

**Application connection:** Picking `LOCAL_QUORUM` for reads/writes does not allow skipping repair schedules. If a replica misses a write and later returns, operations must ensure it reconciles properly before related tombstones expire.

## 4. What Is Repair and How Does It Affect the System?

### 4.1. What Work Does Anti-Entropy Repair Perform?

Repair coordinates replicas for one or more token ranges, compares data, and synchronizes discrepancies. Depending on Cassandra version and repair mode, steps include validation, building comparison structures (e.g., Merkle trees), streaming data, and marking SSTables as repaired/unrepaired.

General flow:

```mermaid
flowchart TD
    A["Schedule repair for keyspace/ranges"] --> B["Verify participating nodes and replicas"]
    B --> C["Read/compare data and build comparison digests"]
    C --> D{"Do replicas differ?"}
    D -->|Yes| E["Stream or synchronize needed data"]
    D -->|No| F["Complete range"]
    E --> F
    F --> G["Proceed to next range"]
    G --> H["Verify progress, errors, and app latency"]
```

Terminology notes:

- **Full repair** and **incremental repair** differ in how they select datasets and manage repaired state; details, defaults, and limits vary across Cassandra versions.
- Repair can be split by **token range, keyspace, table, or datacenter** to bound resource usage.
- A repair command reporting completion **is not enough** to claim all replicas and tables were processed per schedule; inspect executed ranges, participating nodes, and error reports.
- If every replica of a partition has lost valid data, repair cannot recreate data out of thin air without an independent source such as a backup.

Choose full/incremental modes and parallelism options only after verifying the operational guide for your **deployed Cassandra version**. Never mix repair modes or run overlapping repair campaigns arbitrarily.

### 4.2. Repair Impact on CPU, I/O, and Network

Repair is not merely "a background admin command". Reading SSTables, comparing digests, and streaming compete directly with production requests for resources.

| Resource | Why does load rise? | Observable impact from Spring Data Cassandra |
| --- | --- | --- |
| Disk read I/O | Validation reads data ranges, potentially across many SSTables. | Slower `SELECT` calls, rising tail latency. |
| Disk write I/O | Streaming and compaction may write additional data/SSTables. | Prolonged writes, reduced throughput, growing queues. |
| CPU/heap | Validation, checksum/comparison, serialization, compaction. | Slow coordinator responses; driver timeouts. |
| Network | Replicas stream data to synchronize. | Inter-node/cross-zone bandwidth consumed, affecting distributed reads/writes. |
| Disk space | SSTables and streamed data require temporary headroom. | If disks near full, nodes may become unstable or fail. |
| Repair workers/concurrency | Multiple repairs/ranges run concurrently. | Resource contention, higher p95/p99 despite constant client traffic. |

Not every repair run causes major degradation; impact depends on data size, replica drift, disk type, concurrency, topology, and headroom. **Never set "finish repair as fast as possible" as the sole goal** if doing so pushes APIs past their SLOs.

### 4.3. Repair Schedule and Tombstones: Risk of Deleted Data "Resurrecting"

Cassandra represents many deletions as **tombstones**; TTL expiration also produces deletion state at the data layer. Tombstones must persist long enough so replicas that missed a deletion can learn the old value was deleted.

The table setting `gc_grace_seconds` governs how long a tombstone is protected before it **becomes eligible** for removal during compaction. That does not mean tombstones vanish the instant the clock hits the threshold; compaction schedules, overlapping SSTables, and other safety checks also control purging.

Consider an example:

```text
T0: Replicas A and B hold row X; replica C disconnects.
T1: Client issues DELETE for row X, A/B write a tombstone; C still holds X.
T2: Grace period expires, and tombstones on A/B are actually purged.
T3: Replica C returns with old row X and never saw the tombstone.
T4: Stale data risks propagating and reappearing.
```

This is a form of **zombie data** risk. Application consequences can be severe: canceled reservations reappearing in history, revoked tokens looking valid again, or deleted records returning.

Operational principles:

1. Repair schedules must ensure **relevant ranges are repaired successfully and frequently enough within the grace window**, accounting for incident recovery, delays, and outages; never schedule a job and assume it always succeeds.
2. When a replica stays offline longer than the safe window, follow a **rebuild/replace** evaluation or equivalent procedure rather than bringing it back and blindly trusting stale data.
3. Never arbitrarily lower `gc_grace_seconds` to reduce tombstones or save disk without operational proof ensuring no data resurrection.
4. Repair does not replace sound TTL/compaction design or monitoring tombstones on hot queries.

**In Spring Data Cassandra:** `repository.deleteById(...)` may return success at the chosen consistency level, yet if repair and tombstone lifecycles are mismanaged, deletions may not remain safe long-term. A single request's response cannot replace replica data-lifecycle tracking.

### 4.4. Repair Is Neither a Transaction Nor an "Instant Sync" Button

Repair does not lock the entire cluster to produce a point-in-time snapshot. Applications keep writing while repair runs. Thus, temporary divergence between replicas can still exist; a completed repair run also does not imply concurrent requests executed in a global serial order.

Similarly, running repair after writing `reservation_by_slot` and `reservation_by_user` does not create an atomic commit across both tables. If business consistency across multiple partitions is needed, you still need a source of truth, state modeling, idempotency, and reconciliation mechanisms.

## 5. Backing Up Cassandra Data: Snapshots Are Only One Piece

### 5.1. SSTable-Based Snapshots

Cassandra stores data on disk in immutable **SSTable** files. Cassandra's snapshot command creates **hard links** to eligible SSTable components at snapshot time on each node. This typically makes snapshot creation fast without immediately duplicating all data bytes.

However:

- Snapshots remain on **the node's local disk** until shipped off-node; losing a node's disk can destroy both live data and snapshots.
- Hard links keep old SSTables pinned even after compaction; actual retained disk usage can climb if retention is unmanaged.
- Snapshots execute **per node** and do not form a globally consistent transaction snapshot across all datacenters.
- SSTable snapshots alone do not capture all metadata needed to stand up a new cluster, such as schema, topology configs, and secrets/credentials managed separately.

An illustrative administrative command for recognition (verify syntax per version and runbook before executing):

```bash
# Illustrative example on a Cassandra node:
nodetool snapshot -t before_upgrade_01 application_ks
nodetool listsnapshots
```

Never equate running the command on one node with "backing up the entire cluster". Procedures must track **which nodes were snapshotted, which keyspaces/tables, tag name, timestamp, file set, and off-node storage location**.

### 5.2. Incremental Backups and Commitlog Archiving

Cassandra can produce **incremental backups** by hard-linking/copying newly flushed SSTables once enabled. This captures flushed SSTable changes since prior checkpoints; it **is not** a CQL event stream of individual mutations.

The **commitlog** records mutations for write durability and node-restart recovery. An appropriate commitlog archiving policy can participate in finer-grained recovery or point-in-time recovery (PITR), though it demands synchronized checkpoints, log storage, replay tooling, and time bounds. **PITR does not materialize automatically just by enabling snapshots and incremental backups.**

| Component | What does it capture? | What to watch when restoring |
| --- | --- | --- |
| Per-node/table full snapshot | SSTable set at snapshot time on that node. | Must collect full scope, component files, schema, and node/topology mapping. |
| Incremental backup | Additional SSTables flushed after enabling; captures flushed changes. | Requires a matching baseline, manifest/timeline, and consistent retention policy. |
| Archived commitlog | Mutation history saved via separately configured archiving. | Requires time-bounded replay and result verification; does not automatically restore cross-service logic. |
| Schema/metadata/configuration | Keyspaces, tables, replication, TTL/compaction options, version, and topology. | Restore exact semantics before loading SSTables; account for schema changes over time. |
| Backup catalog/manifest | Tags, timestamps, checkpoints, checksums, nodes, tables, keyspaces, upload status. | Must identify the exact file set forming a valid restore point. |

Scheduled backups must be evaluated against **RPO** and **RTO**, not merely checking "did files show up?".

### 5.3. RPO, RTO, and What the Application Must Guarantee

- **RPO (Recovery Point Objective):** maximum acceptable loss of recent data, measured between writes committed to the system and a trustworthy recovery point.
- **RTO (Recovery Time Objective):** maximum acceptable outage or degraded period before restoring service to agreed criteria.

Suppose backups only succeed at 00:00 daily with no mechanism retaining post-snapshot mutations. If a restore is needed right before the next backup, unbacked-up data could span **nearly 24 hours**, even though every pre-incident write returned HTTP 200. This is illustrative, not a real RPO promise: practical backups must also finish uploading, validate checksums, cover replica scopes, and obey retention.

RTO is not just file download time. It spans incident detection, decision-making, cluster provisioning, schema/data restoration, routing recovery, service startup, data-quality checks, external system reconciliation, and reopening traffic.

| Product requirement | Backup/restore design implication |
| --- | --- |
| Lose at most a few minutes of recent writes | Daily snapshots alone are insufficient; consider log archiving, replication, or durable event logs. |
| Restore operations within one hour | Benchmark the entire workflow with real data volumes and available transfer/restore speeds. |
| Paid transactions must never lose track | Requires a source of truth and reconciliation tools with the payment gateway, not just SSTable backups. |
| Support deletion requests | Backup retention/restores must honor deletion rules, tombstones, and purge schedules. |
| Restore a single table | Map dependencies among authoritative tables, projections, indexes, and schema changes. |

### 5.4. Backup Consistency While the Application Keeps Writing

A backup running sequentially across nodes may capture data at slightly different timestamps. Moreover, writes with consistency levels below RF might not yet reside on all replicas. A snapshot itself has no knowledge of which payment gateway transactions succeeded or which events were published.

If business rules require a **consistent recovery point across multiple systems**, design a coordinated workflow: define checkpoints, track offsets/event IDs, pause certain mutations at controlled moments, or rely on a source-of-truth store with suitable transaction semantics. Never infer cross-service consistency from independent snapshot files.

## 6. Restore Is a Risk-Laden Recovery Operation, Not a Rollback

### 6.1. Classifying Recovery Scenarios

Different incidents require different procedures:

| Situation | Typically evaluated approach | What to avoid |
| --- | --- | --- |
| One node loses its disk while other replicas hold intact data | Usually consider replace/bootstrap and streaming under proper topology. | Rushing to restore an old snapshot back into the ring without evaluating stale data. |
| Accidental deletion of a table or dataset | Restore from an appropriate backup into an isolated environment, extract/reconcile needed data. | Loading a whole old snapshot onto a live writing cluster without checking timestamps, tombstones, and newer state. |
| Multiple replicas / cluster loses data | Provision cluster and restore from a verified backup set. | Assuming `nodetool repair` alone can recreate data lost across all replicas. |
| Wanting to roll back before a bad mutation | Requires a designed and tested PITR mechanism or controlled selective recovery. | Assuming snapshots + SSTables automatically support rolling back CQL to any millisecond. |
| Projection data is wrong while authoritative table is intact | Rebuild the projection from the authoritative source or durable event log. | Restoring the whole cluster just to fix a derived table. |

In some versions, tools like `sstableloader` or SSTable import/refresh operations assist specific restore patterns. Exact procedures depend on **Cassandra version, how SSTables were captured, schema, token ownership, node states, and topology**. Never take a `nodetool refresh` command and apply it blindly everywhere: some steps require offline nodes or staged data directories, while others require an empty target cluster or loader tooling.

### 6.2. Rebuilding the Cluster and Schema/Topology Issues

Before loading data, operations teams must verify:

1. **Version and SSTable format:** is the backup compatible with the target Cassandra version? Are version-conversion tools needed?
2. **Schema:** do keyspace, table, column types, partition/clustering keys, replication factor, TTL, compaction, and indexes match the data's era?
3. **Topology:** are datacenters, racks, node/token assignments, replication strategy, and client local datacenter configured accurately?
4. **Data and log order:** are baseline, incrementals, and commitlogs complete enough to reach the desired restore point?
5. **Resources:** do storage and bandwidth suffice to load data, rebuild indexes/materialized views (if any), and handle post-restore compaction?
6. **Operation guards:** the recovering cluster must be isolated so it receives no production writes until data and routing are verified.

Loading a table with missing or mismatched schema can break repository reads or trigger mapping/conversion errors. A table with valid schema placed in the wrong topology can expose users to high latency or unavailable errors.

### 6.3. Tombstones, TTL, and Stale Data After Restore

Restoring reintroduces **data carrying historical timestamps and deletion markers**. Exercise extreme caution with:

- **Values deleted after the backup timestamp:** restoring a pre-deletion snapshot risks bringing old values back.
- **Purged tombstones:** loading old SSTables into a live cluster can conflict with newer writes/deletions. Never do so without anti-resurrection procedures.
- **Expired TTLs:** restored SSTables do not reset row lifetimes. TTL-backed data must be evaluated against real timestamps/expirations rather than treating a backup as fresh `INSERT`s.
- **Writes executed after the restore point:** clients may already have received confirmations that triggered emails, webhooks, payments, or external events.

Consequently, safe restores typically recover **into an isolated environment**, validate the data model, compare against authoritative logs/external systems, and only then switch services or re-ingest missing records under a designed policy.

## 7. Direct Impact on Spring Data Cassandra

### 7.1. While Repair Is Running

`CassandraRepository`, `CassandraTemplate`, and the driver keep issuing requests normally. However, they may observe:

- Slower `save()` or `selectOne()`, especially tail latency.
- Timeouts, unavailable errors, or connection errors when nodes are overloaded or reconfiguring.
- Some reads observing differing data as replicas converge at the operation's consistency level.
- Higher latency when fetching subsequent pages of a paged query.
- Backpressure or growing request queues if concurrency is unbounded.

**Never immediately crank timeouts up high to "hide" repair impact.** Excessive timeouts tie up threads, connections, and queued requests, spreading slowness across the entire application. Measure p95/p99, pick SLO-aligned timeouts, bound concurrency, and coordinate with operations to throttle repair if needed.

### 7.2. While Backup Is Running

Snapshots primarily affect disk metadata/capacity and retain SSTables; uploading backups can consume disk read and network I/O. Applications normally do not stop reads/writes merely for snapshots, yet teams must monitor:

- Free disk before and after snapshots; compaction may not reclaim space pinned by snapshots.
- Read/write latency, pending compactions, disk throughput, and network throughput.
- Upload duration, backup completion status, and overlap risk with repairs.
- Backups running during peak traffic or schema migrations.

If policies require an application-level checkpoint, some writes may be paused intentionally. Clearly document which endpoints switch to restricted mode and how clients detect it, instead of letting requests silently time out.

### 7.3. While Restore or Cluster Replacement Is Underway

The application may encounter:

- Invalid contact points and changed topology requiring the driver to rediscover nodes and metadata.
- Unready keyspaces/tables or schema lacking agreement.
- Queries missing recent data relative to what clients observed pre-incident.
- Query results mismatching caches, materialized projections, message consumer states, or payment system records.
- Writes continuing against an old cluster while the new system is restoring, causing **application-level split-brain** if traffic shifts incorrectly.

Do not open all endpoints simply because `CqlSession` connected successfully. Enforce **gating checks** on schema, data, latency, replay positions, consumer checkpoints, idempotency, and a single authoritative write path.

### 7.4. No JDBC-Style Rollback in Cassandra

Spring's `@Transactional` applies to a transaction manager and the resources it governs. JDBC/JPA transactions do not cover Cassandra mutations, backup/restore, or payment calls. A sequence of two `repository.save()` calls and an HTTP call **does not become an atomic transaction** merely by adding an annotation.

In distributed application design, record multi-step states, accept indeterminate outcomes on timeouts, and build compensation/reconciliation mechanics. This is especially crucial when resuming processing after restoring to an earlier checkpoint.

## 8. Rules for Errors, Retries, and Idempotency

### 8.1. Timeouts Do Not Prove Data Was Not Written

Suppose a client writes to `reservation_by_slot` and times out while repair consumes heavy resources. Two critical possibilities exist: the mutation did not apply enough to confirm, or it applied yet the response never returned in time. Retrying with a **new request ID** can accidentally trigger duplicate business execution.

A reliable way to model outcomes:

```text
try:
    conditional write using a stable request_id
    if [applied] = true:
        status = APPLIED
    if [applied] = false:
        read current record and inspect owner/request_id
        if record belongs to this request_id: ALREADY_APPLIED
        if it belongs to another request: CONFLICT
catch timeout / unavailable:
    status = UNKNOWN
    record for reconciliation; bounded retry with the same request_id
```

This is an **algorithmic pattern**, not copy-paste Java code. In real systems, the reconciliation read must use an appropriate consistency level and preconditions to avoid jumping to conclusions from a stale replica. For non-idempotent mutations, define operation semantics and Java driver retry policies explicitly.

When a payment gateway already accepted a charge while Cassandra was restored from an older snapshot, the application must also **preserve idempotency keys on the payment side** and maintain a reconciliation source to avoid double-charging.

### 8.2. Classifying API Responses

| Observed situation | Appropriate response to evaluate | Why |
| --- | --- | --- |
| Cassandra temporarily unavailable before starting business mutation | Controlled rejection per API contract, e.g., HTTP 503 with retry guidance. | Prevents unbounded request holding and cascading overload. |
| Write may have succeeded yet client timed out | Return indeterminate status or instruct checking result by operation ID. | Never promise "definitely failed" and avoid triggering duplicate side effects. |
| LWT returns `[applied] = false` with a different owner | Report conflict, e.g., HTTP 409, per product contract. | This is business contention, not a repair failure. |
| Projection reads may lag post-restore | Display pending sync/reconciliation status or read authoritative data. | Avoids turning unrecovered projections into wrong ownership/payment conclusions. |
| Entire cluster recovering and not yet meeting safety criteria | Block unguaranteed mutations; expose only eligible APIs. | Prevents creating new state atop unverified data. |

HTTP codes and response payloads are illustrative. The core requirement is **deliberate, consistent, and recoverable result semantics**.

## 9. Cross-System Example: A Payment After the Backup Point

Suppose a snapshot completed while booking `B42` was still in `HELD` status.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring App
    participant C as Cassandra
    participant P as Payment Gateway
    participant O as Operations Team

    O->>C: Snapshot at T0
    U->>A: Confirm booking B42
    A->>P: Capture payment with request_id B42
    P-->>A: Success at T1
    A->>C: Update B42 to CONFIRMED
    C-->>A: Write acknowledged at T2
    Note over C,O: T3: Incident, restore to T0 snapshot
    O->>C: Restore older data
    A->>C: Read booking B42
    C-->>A: HELD (data from T0)
    A->>P: Query status by request_id B42
    P-->>A: Paid
    A->>C: Reconcile / restore CONFIRMED state
```

Without a reconciliation step in code, the system could:

- Let someone else claim the same slot even though the booking was already paid.
- Trigger a second capture when the user clicks "retry".
- Send an erroneous cancellation email or display the booking as "unpaid".
- Re-emit business events already processed downstream.

Therefore, alongside Cassandra backups, you need an **external event/transaction reconciliation source**, stable request keys, and a **state machine** distinguishing `HELD`, `PAYMENT_PENDING`, `CONFIRMED`, `RECONCILING`, and `RELEASED`.

Specifically, `reservation_by_slot` can serve as the source of truth for slot ownership **while the cluster operates normally**, yet upon restoring to T0, payment info at T1 remains authoritative at the payment gateway. Recovery policies must define exactly how to combine both sources. If product rules forbid losing any confirmed transaction, state persistence may require a transactional store or durable event log beyond periodic Cassandra snapshots.

## 10. Incident Observability: Connecting App Metrics and Cluster Metrics

Seeing `nodetool repair` finish or backup uploads succeed is not enough. Place Cassandra metrics alongside Spring Boot / Java Driver metrics aligned to operational task timelines.

| Scope | Signals to monitor | How to interpret during repair/backup/restore |
| --- | --- | --- |
| Application API | Request rate, success/error rate, p50/p95/p99, queues, circuit breakers, saturation. | Spot customer impact even before the cluster reports critical errors. |
| Java driver | CQL request latency, timeouts, unavailable, retries, in-flight requests, pool health, coordinator/host errors. | Identify slow query paths; check whether timeouts trigger retry storms. |
| Cassandra node | CPU, memory/GC, disk latency/IOPS, free disk, network saturation. | Separate resource contention from repair/streaming/backup vs. app traffic. |
| Repair | Job/range progress, failures, duration, validation/streaming, last successful repair timestamp. | Verify safe tombstone windows; decide whether to throttle or split schedules. |
| Backup | Snapshot age, upload completion, checksum/manifest, off-node storage, retention, last successful restore drill. | Measure **recoverability**, not mere file counts. |
| Restore | Data loaded/validated, schema agreement, replica health, replay position, projection lag, reconciliation backlog. | Gate when production reads/writes may reopen. |
| Business data | Bookings in unknown state, payment mismatches, duplicate operation IDs, projection lag. | Catch cases where technical recovery succeeded yet business state is wrong. |

Exact metric names depend on Java Driver, Cassandra, Micrometer/Actuator, JMX, and your monitoring stack. When building dashboards, prioritize metrics that are **explainable and actionable**; never hardcode a metric name solely from another version's example.

### 10.1. Signals in Logs and Traces

To investigate slow requests, correlate:

- API `request_id` or `operation_id` with CQL operation/query shape.
- Keyspace/table and query kind; whether LWT or paging was used.
- Consistency level and execution timeout.
- Start/end times of repairs or snapshot uploads.
- Involved node/coordinator when driver telemetry exposes it.
- Final operation outcome, including `UNKNOWN` and subsequent reconciliation.

Never log raw tokens, partition keys, or full bind values if they contain personal data or sensitive identifiers. Use controlled hashing, sampling, or partition-group buckets to detect hotspots while protecting user privacy.

### 10.2. Which Alerts Are Truly Useful?

| Condition | Priority action |
| --- | --- |
| Repair failed or a range has not repaired successfully near the tombstone safety limit | Investigate failing nodes/ranges, adjust schedule/throttling, assess long-offline replicas. |
| API p99 spikes alongside validation/streaming | Lower repair concurrency, inspect disk/network headroom and request retries. |
| Free disk falls steadily across repeated snapshots | Check retention, snapshot hard links, and compaction schedule; protect cluster write capacity. |
| Backup "succeeded" yet checksum/upload or manifest is missing nodes | Flag restore point untrustworthy; fix backup pipeline. |
| Restore finished yet reconciliation backlog climbs | Keep sensitive mutations restricted and prioritize business reconciliation. |
| Data queries disagree with payment/event logs | Investigate restore point, projection lag, replay, and potential duplicate replays. |

Alerts should express **policy deadlines**, not just CPU thresholds. For instance, "partition group X has missed successful repair within the required window" carries far higher data-safety value than a brief 80% CPU alert.

## 11. Runbook: Before, During, and After Repair

### 11.1. Before Running

1. Check Cassandra version, replication strategy, RF, datacenter count, and node/rack health.
2. Identify target keyspaces/tables/ranges and timestamp of the last successful repair.
3. Evaluate `gc_grace_seconds`, replica offline durations, and plans for nodes past safe windows.
4. Inspect disk/network/CPU headroom; avoid stacking heavy tasks like manual compaction, bootstrap, snapshot uploads, or schema migrations.
5. Choose execution windows, concurrency, and load-shedding plans if p99/API errors breach thresholds.
6. Record baseline metrics and notify application teams of expected variance.

### 11.2. While Running

- Track repair range completion and errors, not just whether the command process is alive.
- Compare p95/p99, error rates, retries, request queues, and node saturation against baseline.
- If a retry storm appears, curb retries/concurrency at the application; never arbitrarily weaken data guarantees to work around it.
- Throttle repair speed or pause per runbook if SLOs are impacted.
- Log incomplete nodes/ranges so catch-up runs can finish them.

### 11.3. After Running

- Verify **full intended scope** and required replicas completed repair successfully.
- Confirm free disk, compaction/streaming backlogs, and API latency returned to baseline.
- Record the new successful repair timestamp in tracking systems; never substitute job start time for completion time.
- Reassess schedule and headroom if repair approached or exceeded the safe window.

**There is no single universal `nodetool repair` command for every version and topology.** Procedures must specify full/incremental mode, datacenter scope, parallelism, and cluster-compatible schedules.

## 12. Backup and Restore Runbook

### 12.1. Before and During Backup

| Step | Verification requirement |
| --- | --- |
| Select restore point | RPO and keyspace/table scope defined; snapshot/log starting point unambiguous. |
| Check capacity | Nodes have disk headroom for snapshots and compaction; off-node storage has sufficient room. |
| Create backup per runbook | Record tag, timestamp, node, keyspace, schema version, and collection status. |
| Ship copy off-node | Copy/upload verified via checksums and access controls, not left solely as local hard links. |
| Verify catalog | Complete manifest and file set exist for the restore point; clearly identify valid backup sets. |
| Enforce retention | Scheduled expiration of old backups and storage policies meeting legal/business rules. |

If a backup pipeline reports success right after creating hard links without uploading/validating, applications and operations will **misjudge RPO**. Separate `SNAPSHOT_CREATED`, `UPLOADED`, `VERIFIED`, and `RESTORABLE` statuses in dashboards or catalogs.

### 12.2. Practicing Recovery in an Isolated Environment

A credible restore drill should run as follows:

1. **Pick scenario and restore point:** e.g., cluster loss or accidental table drop; choose a backup with a complete manifest.
2. **Provision isolated target:** verified matching Cassandra version/topology; never point production Spring Boot at the test cluster.
3. **Restore schema and data:** follow version tooling/procedures in strict order: baseline, incrementals, and logs if designed.
4. **Verify consistency:** check node health, schema agreement, partition-key queries, and critical data samples.
5. **Reconcile business state:** compare authoritative bookings with payment/event logs; address tombstones/TTLs, projections, and duplicate IDs.
6. **Measure real RTO:** from incident detection until APIs meet criteria to reopen traffic; document manual steps and wait times.
7. **Confirm real RPO:** determine latest recoverable transactions, missing data gaps, and external recovery sources.
8. **Rehearse traffic cutover:** ensure only one authoritative write path exists; verify rollback/cutback plans if the recovered cluster fails.

A backup is considered verified only after a **successful restore drill** using representative data and critical product conditions. Listing files in object storage is not enough.

### 12.3. Criteria to Reopen the Application After Restore

| Gate | Suggested minimum criteria |
| --- | --- |
| Cassandra infrastructure | Cluster stable, required nodes/replicas ready, sufficient disk/CPU/network for traffic. |
| Schema and mapping | Repositories/`CassandraTemplate` query required tables cleanly; schema matches deployed app. |
| Authoritative data | Source-of-truth tables verified with real data samples; key invariants intact. |
| Replay and projections | Event replay checkpointed, consumers idempotent, projection lag within acceptable bounds. |
| External systems | Payment/identity/message brokers reconciled to the agreed checkpoint. |
| Application | p95/p99, error rate, timeouts/retries, and capacity meet traffic-opening thresholds; sensitive endpoints gated as needed. |
| Runbook | Restore point, known gaps, compensating actions, and incident-closure owner documented. |

## 13. Designing Applications to Withstand Maintenance and Recovery

### 13.1. Separating Sources of Truth from Read Tables

Cassandra commonly maintains multiple tables for one entity to optimize query patterns:

```sql
-- Authoritative table for slot ownership
CREATE TABLE reservation_by_slot (
    resource_id uuid,
    slot_start  timestamp,
    request_id  uuid,
    state       text,
    PRIMARY KEY ((resource_id), slot_start)
);

-- Projection table for reading a user's history
CREATE TABLE reservation_by_user (
    user_id     uuid,
    created_at  timestamp,
    request_id  uuid,
    state       text,
    PRIMARY KEY ((user_id), created_at, request_id)
) WITH CLUSTERING ORDER BY (created_at DESC);
```

The first and second tables use different partition keys; no automatic ACID transaction spans two `repository.save()` calls. After a restore, a projection may lag or miss records; you need a way to **rebuild** it from the source of truth or durable event log.

Additional note: if `reservation_by_slot` partitioned by `resource_id` can grow unboundedly, consider day/period bucketing while still keeping contending requests for the same slot on **the same decision key**. Poor partition design makes repair/backup/restore heavier due to skew/hotspots, not merely slowing `SELECT`.

### 13.2. Choosing Consistency Level by Data Contract

In one datacenter, `LOCAL_QUORUM` is often chosen for operations needing stronger replica acknowledgment than `LOCAL_ONE`, though it depends on more available replicas and can raise latency. Evaluate RF, topology, latency, SLOs, and operation type. Quorum **does not automatically provide isolation** for concurrent competing requests: use conditional writes/LWT when invariants demand it.

During restore, raising consistency level will not "pull" newer data from outside if the whole cluster was restored to an older state. When no newer replica exists, rely on backups, logs, events, payment sources, and reconciliation workflows.

### 13.3. Bounding Retries and Maintaining Cross-System Idempotency

The driver may retry certain errors by policy; the service may retry at the business layer, and clients may resend HTTP requests. Stacked retries create **retry amplification** right when repair/restore weakens the cluster.

Design guidelines:

- Attach a stable `operation_id`/`request_id` to each business action and preserve it across retries.
- Separate safe-to-repeat operations from those with side effects; never enable unconditional retries for non-idempotent mutations.
- Use exponential backoff, jitter, deadlines, and total attempt caps across layers.
- Provide reconciliation endpoints/workers for `UNKNOWN` or `PENDING` outcomes.
- Use dedicated idempotency keys at payment gateways and broker consumers; never assume Cassandra provides cross-system transactions.
- Monitor retry rates, backlogs, and operations with unresolved outcomes.

### 13.4. Planning Paging and Stability While Data Changes

During repair/restore, partitioned paged queries may experience latency variance; when data is reloaded or updated concurrently, lists may shift between pages. Paging state is not an immutable ACID cluster snapshot.

For history-displaying applications:

1. Design clustering keys and cursors/paging state using supported APIs.
2. Set sensible page sizes and deadlines; never call `all()` for unbounded loads.
3. Define behavior when a cursor expires or the underlying data source was just restored/rebuilt.
4. If the UI requires a versioned logical snapshot, design a dedicated data contract; Cassandra paging state does not provide that by itself.

## 14. Simulating Operational Scenarios in Testing

A repository unit test cannot prove a system recovers from backup. Build tests using a **real Cassandra cluster in an isolated environment**; combine Testcontainers for small integration tests with multi-replica clusters for realistic failure/quorum/repair scenarios.

| Scenario | Simulated action | What to verify |
| --- | --- | --- |
| Repair creates I/O load | Run repair on a test cluster containing representative data. | p95/p99, timeouts, request queues, and job progress stay within chosen bounds. |
| One replica offline for part of grace window | Safely take a node down, write/delete data, restore the node properly. | Repair/rebuild handles stale data; zombie data cannot violate invariants. |
| Backup while app writes continuously | Take snapshots/backups under write load and save manifests. | Restore point and unprotected data windows are identified accurately. |
| Restore from point prior to incident | Restore into an isolated cluster; run authoritative/projection queries. | Measured RPO; post-backup data gaps are clearly documented. |
| Payment succeeded after snapshot | Restore old booking while preserving test payment externally. | Reconciliation neither double-captures nor grants duplicate slot ownership. |
| Projection missing data | Restore only authoritative table, then rebuild projection. | End users see accurate data once backlog clears. |
| Failover/topology shift | Switch to a prepared standby cluster. | Driver reconnects, keyspace/schema match, only one write path active. |
| Tombstones and TTL | Create TTL/deleted data, wait, and restore under long-horizon tests. | System never accidentally turns deleted records back into valid business data. |

Tests affecting nodes, deleting data, or restoring **must run in isolated test environments**. Never turn an experimental drill into a destructive production operation just to "prove it runs".

### A Minimal Meaningful Drill

Suppose a product goal is "restore one day's booking list without losing track of completed payments". You can design a drill as follows:

1. Write 100 test bookings with unique `request_id` values; confirm several via the payment sandbox.
2. Take a snapshot and copy it to test backup storage; record manifest and completion timestamp.
3. Write additional bookings and process extra payments after the snapshot.
4. Restore data into another cluster; query via repositories or `CassandraTemplate` by partition key.
5. Compare the recovered Cassandra list against the payment sandbox ledger, spotting missing or reverted bookings.
6. Run the reconciliation worker using idempotency keys; confirm no duplicate charges occur.
7. Verify user projections and paging; measure time until the API is eligible to serve.
8. Record **actual RPO, actual RTO, compensating operations count, error rate, and manual steps**.

A drill is only meaningful when the team measures outcomes and updates runbooks from failure points. "Restoring a few rows" does not prove business recovery succeeded.

## 15. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Repair is a backup because it copies data between replicas." | Repair reconciles existing replicas; it does not create an independent backup against widespread data loss. |
| "Once repair finishes, all requests see identical data at the same instant." | Repair does not produce a global ACID snapshot and can overlap with new writes. |
| "A successful snapshot means you can restore the whole cluster immediately." | Requires off-node copies, schema/metadata, manifests, restore tests, and data reconciliation. |
| "Snapshots take zero disk because they only use hard links." | Creation is fast, yet pinned old SSTables consume space after compaction. |
| "Having incremental backups means automatic PITR." | Requires designed and tested timestamped storage/replay, likely with commitlog archives and checkpoints. |
| "Restore rolls back data and every side effect." | External systems like payments, email, and Kafka retain their own changes; Cassandra restore does not undo them. |
| "Timeout during repair means the write definitely failed." | Outcomes may be indeterminate; retries must be safe and reconciled. |
| "Lowering `gc_grace_seconds` solves all tombstones." | Risks failing to propagate deletions to older replicas; requires proven safe repair schedules. |
| "`@Transactional` recovers a repository + payment chain." | The annotation does not create an ACID transaction across Cassandra and external systems. |
| "`LOCAL_QUORUM` recovers lost data after an old restore." | CL governs replica agreement on existing data; it cannot recreate data lost from the entire cluster. |

## 16. Decision Framework for Operations and Development

When asked to "repair/back up/restore Cassandra with zero app impact", instead of promising zero impact, ask measurable questions:

1. **Data guarantees:** Which tables are authoritative, which query patterns are critical, which operations need uniqueness/LWT, and what is the max acceptable data loss?
2. **Replication and repair:** What are RF, datacenters, consistency levels, and `gc_grace_seconds`? When did all required ranges last complete repair successfully?
3. **Load headroom:** How much disk I/O, network, and CPU do repair and backups consume? Which SLO breaches require throttling or pausing maintenance?
4. **Usable backups:** Have restore points finished shipping off-node with manifests/checksums? How are schema and topology stored?
5. **Real restores:** Have you actually restored into an isolated cluster? What are the **measured** RPO and RTO with near-production data?
6. **Application semantics:** On timeouts, stale reads, or older restored data, how do APIs and workers distinguish `APPLIED`, `CONFLICT`, and `UNKNOWN`?
7. **External integration:** Post-restore, how are payments, message offsets, event logs, and projections reconciled without duplicate side effects?
8. **Traffic reopening gates:** Which quantitative criteria allow reopening each endpoint group and guarantee only one cluster accepts writes?

### Self-Check Questions

1. Why cannot repair substitute for backup if all replicas have lost part of the data?
2. How does repair SSTable reading/streaming affect repository query p99, and which metrics prove the cause?
3. What is the role of `gc_grace_seconds` for tombstones? Why can a long-offline node create zombie data risk?
4. Is a hard-linked snapshot on a node enough to declare a safe backup exists?
5. What distinguishes snapshots, incremental backups, and commitlog archiving? Why does PITR need its own workflow?
6. When Cassandra restores to T0 while a payment completed at T1, how must the app handle reconciliation and idempotency?
7. Why do `LOCAL_QUORUM` or `@Transactional` not automatically solve post-restore data discrepancies?
8. Why can a backup restore CQL tables cleanly yet still miss product RTO due to surrounding steps?
9. If an API hits timeouts during repair, when is a retry safe and when must the outcome be marked `UNKNOWN`?
10. What data should a restore drill use to measure RPO/RTO and business invariants?

**Key takeaway:** Repair helps Cassandra replicas converge, backup creates a recovery data source, and restore brings data back into a serviceable environment. All three carry **boundaries on freshness, resource cost, and business side effects**. A Spring Data Cassandra application operates reliably when partition keys and consistency levels are well designed, retries/idempotency are controlled, SLOs are monitored, and teams regularly **practice restore drills coupled with real business-data reconciliation**.
