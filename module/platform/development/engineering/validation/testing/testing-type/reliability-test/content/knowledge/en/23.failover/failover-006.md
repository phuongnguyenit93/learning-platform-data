# State Synchronization and Replica Lag

Replicas help maintain availability when a node or fault domain fails. However, having multiple copies does not mean every replica holds the exact latest state. A replica may receive data slowly, apply transactions slowly, or fail to durably persist received data. If failover picks a replica still missing data, the service may resume running while losing confirmed transactions, serving stale data, or creating inconsistent state across services.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLI/SLO, long-running soak testing, fault injection, failover, and post-incident recovery. Its goal is understanding replica synchronization stages, measuring replication lag across multiple dimensions, defining business-required consistency levels, verifying replica selection rules during failover, and gathering evidence on recoverable data against RPO.

## 1. Replicas and Replicated State

A **replica** is a copy of data or service state maintained for reads, redundancy, capacity scaling, or recovery. A replica can be a database node, message log copy, rebuilt cache, object storage copy, or service region holding required state.

Replicas are not necessarily synchronized instantaneously with the primary source. Depending on architecture, data may be sent and applied:

- Synchronously before a transaction is acknowledged to the client.
- Asynchronously after a transaction commits on the primary.
- In batches or periodically.
- Via event logs, transaction logs, snapshots, or CDC mechanisms.
- Per partition, shard, stream, or data group.

When evaluating replicas, specify what state the copy protects and its intended purpose. A replica may be fresh enough for near-real-time reporting yet unsafe for promotion to primary without losing transactions.

### 1.1. Common Roles

| Role | Purpose | Reliability question to check |
|---|---|---|
| Primary/leader | Accepts writes or coordinates update ordering | At what milestone is commit acknowledged? |
| Synchronous standby | Receives and confirms data per sync policy | Does acknowledgment guarantee required durability? |
| Asynchronous replica | Receives data after primary commit | What is maximum lag and actual RPO? |
| Read replica | Serves read queries | How stale can returned data be? |
| Quorum member | Participates in confirmations or leader election | Does quorum remain valid under node loss or network partition? |
| Backup/restore copy | Restores data at a point in time | Is it isolated from replicated faults and restorable? |

Read replicas and backups do not replace each other. Read replicas replicate changes near continuously, so accidental deletes or corrupted data also replicate. Point-in-time backups preserve pre-fault states, though they require restore time and integrity checks.

## 2. Replica Synchronization Stages

Synchronization usually has multiple steps. Data is generated at the source, written to a log, transmitted over the network, received at the replica, persisted durably, and applied into readable or usable state.

A generalized flow:

```mermaid
flowchart LR
    A[Transaction at primary] --> B[Commit log / WAL]
    B --> C[Sender reads log]
    C --> D[Network transmission]
    D --> E[Receiver at replica]
    E --> F[Durable log flush]
    F --> G[Apply / replay transaction]
    G --> H[Readable replica state]
```

Key milestones:

1. **Commit/source position:** transaction is recorded at the primary per the system's commit definition.
2. **Send position:** log or event has been extracted by the sender for transmission.
3. **Receive position:** replica has received the data.
4. **Durable/flush position:** received data has been persisted durably at the replica per storage rules.
5. **Apply/replay position:** replica has applied the data into queryable or operational state.

A replica may have received data without applying it yet. In that case, logs sit on disk while read queries still return stale state. Conversely, a system may report apply close to primary without guaranteeing data has been flushed to the required durability level. Therefore, a single lag number is rarely sufficient for evaluation.

### 2.1. Physical vs. Logical Replication

**Physical replication** typically ships log-level or block-level changes in the database engine's internal format. It fits standbys running the same engine and compatible configuration.

**Logical replication** ships changes at the record, event, or logical-structure level. It supports table selection, system integration, or version differences, though it may have constraints around DDL, sequences, transaction ordering, schema evolution, or special data types.

When testing, know which mechanism is active because sync-position tracking and missing-data detection differ. Do not apply a physical LSN measurement to a logical event stream without a corresponding mapping.

## 3. What Is Replication Lag?

**Replication lag** is the delay between state recorded at the source and state received, persisted, or applied by a replica. Lag can be expressed in time, unprocessed log/event volume, log position, or unconverged transaction count.

Common measurement approaches:

- **Time lag:** time difference between a transaction/event at the source and when it arrives or applies at the replica.
- **Log-position lag:** gap between primary and replica log positions, such as byte offset or LSN.
- **Queue/backlog lag:** count of messages, events, or transactions waiting to transmit/apply.
- **Commit visibility lag:** time from source write acknowledgment until data is accurately readable from the replica.
- **Durability lag:** gap between source committed logs and durably flushed logs at the replica.

These metrics answer different questions. Low queue depth does not prove the latest data has applied; small log-position lag does not directly reveal wait time if log generation rates fluctuate; average time lag can mask a stuck partition.

### 3.1. Lag Types to Distinguish

| Lag type | Meaning | Risk |
|---|---|---|
| Transport lag | Data has not been transmitted or reached the replica | Replica lacks recent transactions |
| Receive/flush lag | Data arrived but is not durably persisted | Replica can lose unflushed data if node or storage fails |
| Apply/replay lag | Logs received but not yet applied | Read replicas serve stale data or are ineligible for promotion |
| Visibility lag | Transactions applied at one layer but not visible via real read path | Read-after-write users may observe stale data |
| Partition lag | A specific shard, partition, or stream falls behind | Specific customer groups or datasets are affected |

Do not monitor aggregate lag alone. A cluster can show low average lag while one critical replica or partition lags far behind. Break down by replica, shard, partition, consumer, and data type where supported.

## 4. Replication Modes and Trade-Offs

### 4.1. Synchronous Replication

In synchronous replication, transactions are acknowledged only after waiting for one or more replicas to receive or persist data to the configured level. This reduces data loss risk on primary failure, yet increases write latency and ties write availability to required replicas or quorum.

Not all modes called synchronous offer identical guarantees. Check exact acknowledgment semantics—whether ACK occurs after the replica receives bytes, flushes logs, commits transactions, or applies transactions. Configurations may require one or multiple replicas; some systems distinguish synchronous commit, remote write, remote flush, and remote apply.

Questions to verify:

- After which milestone does the client receive acknowledgment?
- How many replicas must confirm and which nodes qualify?
- If a replica stops responding, do writes block, degrade to async, or fail?
- If the primary fails immediately after ACK, where is the transaction durably stored?
- Does one lagging or disconnected replica block all writes?

### 4.2. Asynchronous Replication

In asynchronous replication, the primary can acknowledge transactions before replicas finish receiving or applying them. This lowers write latency and lets the primary proceed when replicas are slow, yet leaves a window where client-acknowledged data does not yet exist on the standby replica.

If the primary fails inside that window and a replica is promoted, the latest transactions may be lost. Actual RPO depends on the latest recoverable log position and the ACK semantics given to clients. Low lag at one moment does not prove every recently committed transaction is saved on the replica.

### 4.3. Semi-Synchronous and Quorum-Based Replication

Some architectures wait for at least a subset of replicas to confirm, or require quorum to commit/elect leaders. Guarantees depend on quorum size, write rules, failure domains, and leader election mechanics.

For example, a three-node cluster may require two nodes to confirm. When one node disconnects, the remaining two can continue if quorum and write authority remain unambiguous. When a network partition splits nodes 2 and 1, the quorum group can proceed by design. However, fencing is needed so the minority cannot continue accepting independent writes.

Do not infer consistency purely from node count. Read and test the system's exact semantics: commit acknowledgment, leader election, leases, fencing, read consistency, and partition behavior.

## 5. Consistency Levels and Reading Data from Replicas

Replica sync directly affects the consistency model observed by users:

- **Strong consistency / linearizable behavior:** after a write is acknowledged, subsequent reads per contract must see the latest result within the defined scope.
- **Read-your-writes:** users reading back data they just wrote must see that change.
- **Monotonic reads:** a client never regresses to an older state after observing a newer version.
- **Eventual consistency:** without new updates and while operating, replicas eventually converge.
- **Bounded staleness:** data may lag within a defined time or version bound.

Not every system needs strong consistency everywhere. An analytics page may tolerate seconds of stale data; payment statuses or account balances may require stricter rules. Requirements must be business-defined and exposed to clients.

### 5.1. Read-After-Write and Sticky Routing

One way to handle read-your-writes is routing post-write reads to the primary or a replica that already confirmed that transaction. Another uses session tokens or commit positions so replicas reply only after applying up to that position.

Sticky routing improves experience but cannot replace consistency enforcement. If the primary fails and clients switch to a replica missing transactions, data may regress. Define behavior when primary is unavailable: wait for replica catch-up, return a recovering status, or allow stale reads with clear indicators.

### 5.2. Stale Reads and Non-Monotonic Data

A client might read version 105 from replica A and next read version 102 from replica B. If the business requires monotonic reads, this violates contract even though both replicas are healthy.

To test, embed versions or sequence numbers in data and send read sequences across different endpoints/replicas. Verify observed versions do not regress per contract. For eventual consistency, set convergence deadlines and check that all replicas eventually reach the latest version.

## 6. Measuring Replication Lag with Transaction Markers

A straightforward testing method writes a transaction marker with a unique ID on the primary, records commit time, and observes when the marker appears at replicas.

Procedure:

1. Generate a unique `marker_id` per test transaction.
2. Write the marker and related data in the business transaction under test.
3. Record `committed_at` from a trusted clock source upon receiving ACK.
4. Poll or subscribe at the replica on a set interval to detect the marker.
5. Record `visible_at` when the marker becomes readable via the live query path.
6. Calculate visibility lag and compare against deadlines.
7. On failover, verify ACKed markers survive and transaction relationships remain intact.

Visibility lag can be computed as:

\[
L_{visibility} = t_{visible} - t_{commit\_ack}
\]

To measure durability lag, observe the corresponding flush/persist milestone at the replica; readability alone does not always prove every storage layer satisfies durability commitments. Metric names and definitions must state exactly which milestone is measured.

### 6.1. Avoiding Clock Skew

If primary and replica timestamps come from separate clocks, clock skew can produce negative or distorted lag. A simpler approach routes events from both sides to one collector using a single clock, or compares progress via sequence/log positions.

For distributed timing measurements:

- Sync clocks using the environment's standard mechanism.
- Record timezone and timestamp precision.
- Track clock offset and drift bounds.
- Use monotonic clocks for durations inside a single process.
- Do not conclude negative lag means a replica is ahead without checking clock skew and semantics.

### 6.2. Measuring by Log Position

In systems with log sequence numbers or offsets, compare source and replica positions:

\[
L_{position} = Position_{primary} - Position_{replica}
\]

Units may be bytes, LSNs, offsets, or sequences. Compare two positions only if they belong to the same timeline, stream, partition, and numbering scheme. After promotion or re-seeding, timelines may shift; direct subtraction across incompatible timelines can be meaningless.

Combine log-position lag with log generation rates to estimate time. If log rate is 20 MB/s and lag is 100 MB, simple division yields ~5 seconds under steady rate. Under volatile workloads, this is an estimate, not a substitute for marker-based measurement.

## 7. Causes of Replica Lag

### 7.1. Network Latency or Connectivity Loss

High link latency, packet loss, low bandwidth, or frequent reconnects delay log/event delivery. If replication uses a single long-lived connection, connection resets can leave backlogs requiring retransmission.

### 7.2. Insufficient Replica CPU, Memory, or I/O

A replica may receive logs quickly yet apply slowly due to CPU, disk IOPS, lock contention, or memory pressure. A read replica serving heavy queries competes for resources with apply workers and increases lag.

### 7.3. Long Transactions or Prolonged Locks

Large transactions, DDL, locks, or vacuum/compaction operations can block apply or create log bursts. Long transactions can force replicas to hold snapshots or delay making changes visible.

### 7.4. Write Bursts and Backlogs

Sudden write spikes can exceed transport or apply capacity. Lag rises during bursts and drops afterward if replicas have catch-up headroom. If apply throughput stays below log generation rate, backlogs grow continuously.

### 7.5. Incompatible Schemas or Versions

Logical replication, CDC, or event consumers can stall on schema changes, malformed events, or incompatible consumer versions. Track apply errors, dead-letter queues, and stalled partitions; aggregate lag metrics can hide a stuck stream.

### 7.6. Replica Overloaded by Queries

Read replicas serving analytics or heavy queries consume CPU/I/O and slow down apply. Workload isolation, query limits, or dedicated provisioning can ease contention. Test read load and replication concurrently, not separately.

## 8. Evaluating Lag and RPO

RPO is the maximum acceptable data loss after an incident, set by business requirements. Replication lag is a vital signal yet does not directly equal RPO.

For example, 5 seconds of time lag covers few transactions during quiet periods but massive transactions at 20,000 TPS. Conversely, large byte lag may consist of compressed logs or changes unrelated to critical business data. To evaluate RPO, reconcile confirmed source transactions against actually recoverable post-failover data.

### 8.1. Transaction Markers for RPO

Write markers with increasing sequences or unique IDs plus ACK state. When simulating primary failure and replica promotion, locate the last marker confirmed before the incident and the last surviving marker on the promoted replica.

With contiguous sequences and no valid gaps, missing markers can be counted directly. If the business cares about time windows, measure the interval from the last surviving confirmed transaction to incident start. Account for in-flight transactions, un-ACKed commits, and ACKed-but-unreplicated ops.

Do not deduce RPO from a point-in-time lag dashboard without running failover/restore and reconciling data. Dashboards are operational signals; recovery proof comes from post-event data state.

### 8.2. Data RPO vs. Business RPO

A database row may survive while the business transaction remains incomplete because a related message never published. Conversely, a message may replicate while the state record is missing at the target service. Specify whether the RPO unit is a transaction, event, file, object, or full business workflow.

For example, in ordering, do not inspect only the order row. Reconcile payment references, inventory reservations, outbox events, and ledger entries by correlation ID. An existing order missing payment or inventory state may constitute an unrecoverable broken transaction.

## 9. Selecting a Replica for Promotion

When the primary fails, the chosen replica must meet safety rules and hold the freshest verifiable data. The healthiest node by CPU or network is not automatically the best candidate.

Criteria to consider:

- Up to what log position has the replica received and durably persisted data?
- How far has the apply position caught up?
- Are there primary-ACKed transactions absent from this replica?
- Does the replica belong to a valid timeline/epoch without divergence?
- Has quorum or leader election confirmed promotion eligibility?
- Has the old primary been fenced or stripped of write authority?
- Are required dependencies like KMS, storage, DNS, and identity available?
- Post-promotion, do application reads/writes preserve consistency and idempotency?

If replicas sit at different log positions, the controller must choose per policy. Prevent two nodes from being promoted simultaneously or clients continuing to write to the old primary.

### 9.1. Promoting a Lagging Replica

If forced to promote a behind replica, the system may accept bounded data loss within RPO or invoke reconciliation procedures. Document:

- The latest recovered data point.
- Which ACKed transactions may be lost.
- How missing transactions are detected.
- How reconciliation with external systems or event sources runs.
- How retries are handled to avoid duplicate side effects.
- Conditions for reopening writes and notifying users.

Never silently treat missing transactions as succeeded. If completeness cannot be proven, retain unresolved status and reconcile per procedure.

### 9.2. Fencing and Anti-Split-Brain

Fencing blocks the old primary from continuing writes after a new node is promoted. Use leases, quorum, epochs, fencing tokens, or write revocation depending on architecture. Every write path must enforce current authority; changing routing without blocking old-node writes risks two divergent histories.

Post-promotion, tag transactions with the proper epoch/timeline. When the old node returns, do not rejoin it as a normal replica before determining its data state, rewinding/reseeding, or resyncing safely.

## 10. Resynchronizing Replicas After Recovery

When a replica disconnects or leaves the cluster, it can fall far behind the primary. Upon return, the system can:

- Resume from retained logs if the gap remains inside log retention.
- Fetch a snapshot/base backup and apply subsequent logs.
- Re-seed the full replica if log history is gone or timelines are incompatible.
- Rebuild indexes/caches or resync derived state.

Procedures must block the replica from serving reads or taking traffic before meeting eligibility. Readiness must check the right role and required catch-up level. Read replicas may allow bounded lag; promotion-eligible standbys typically have stricter criteria.

### 10.1. Measuring Catch-Up Time

Record:

- When the replica disconnected.
- Last log position prior to disruption.
- When connectivity resumed.
- When catch-up transfer began.
- Receive and apply rates during catch-up.
- When lag dropped below acceptable threshold.
- When the replica was marked ready for its intended role.

A replica may receive fast yet apply slowly. Track both speeds to spot bottlenecks. If the primary continues generating logs faster than apply speed, the replica will never catch up under current load.

### 10.2. Verifying Integrity After Catch-Up

Do not rely solely on zero lag or `in sync` status. Reconcile markers, scoped row counts, checksums, transaction sequences, and business invariants. With logical replication, check sequences, schemas, and full data sync. For large datasets, run partitioned or ranged checksums to spot drift without scanning everything at once.

## 11. Designing Synchronization and Lag Tests

Every test needs a hypothesis, workload, marker data, measurement points, and acceptance criteria. Test both steady load and fluctuating load.

### 11.1. Replication Baseline

Run representative write load under normal conditions. Record receive/flush/apply lag, log throughput, commit latency, read-after-write visibility, and primary/replica resources.

Establish baseline lag and periodic fluctuations. If normal lag already exceeds business deadlines, do not treat it as a passing baseline.

### 11.2. Write Bursts and Soak Tests

Step up write rates, sustain load long enough, and check whether lag rises then recovers or grows unbounded. Run soak tests to uncover accumulating backlogs, long transactions, disk saturation, or stuck consumers.

Measure how long replicas take to catch up once load returns to baseline. A system may survive one brief burst yet lack headroom for consecutive bursts.

### 11.3. Network Impairment

Simulate latency, packet loss, throttled bandwidth, or disconnects between primary and replica within test scope. Observe replication reconnects, log retention, backlogs, commit behavior, and alerts. Once network heals, measure catch-up and confirm zero skipped or double-applied transactions.

### 11.4. Replica Resource Pressure

Generate heavy read queries on read replicas or cap CPU/I/O in the test environment to observe apply lag and user-facing read latency. Test resource isolation, query caps, alerts, and behavior when lag crosses thresholds.

### 11.5. Primary Failure and Promotion

While continuously writing transaction markers, stop or disconnect the primary per scenario. Record replica log positions, identify the promoted node, measure time to reopen writes, and reconcile all ACKed markers. Confirm old-primary fencing and zero concurrent writers.

### 11.6. Replica Restart and Re-Seed

Restart a replica after both a brief outage and an outage exceeding log retention. Verify incremental catch-up versus snapshot/re-seed behavior. Measure duration, resources, and post-sync data integrity.

## 12. Scenario and Evidence Matrix

| Scenario | Objective | Evidence |
|---|---|---|
| Continuous marker writes | Measure visibility lag and completeness | Commit time, visible time, marker ID, sequence |
| Write-rate ramp | Find unbounded lag inflection point | Receive/apply throughput, log backlog, CPU/I/O |
| Bandwidth throttling | Measure transport lag and catch-up | Network metrics, send/receive positions, reconnect logs |
| Slow down apply | Separate receive lag from apply lag | Flush/apply positions, worker queues, query visibility |
| Heavy replica read load | Test resource contention | Read latency, CPU/I/O, apply lag, and query load |
| Sudden primary stop | Verify promotion and RPO | ACKed markers, replica positions, missing transactions, fencing |
| Replicas with unequal lag | Verify promotion candidate selection | Log positions, quorum, timeline, decision logs |
| Prolonged replica disconnect | Test retention and re-seed | Log gap, snapshot, catch-up duration, checksums |
| Old node returns | Prevent split-brain and divergent data | Epoch, fencing tokens, rewind/reseed, write authority |
| Read-after-write across replicas | Verify consistency contract | Versions, read paths, stale reads, convergence deadline |

## 13. Metrics to Observe

| Group | Metric | Meaning |
|---|---|---|
| Replication transport | Send/receive bytes, queues, reconnects, network RTT | Is data flowing steadily to replicas? |
| Durability | Flush position, durable commits, log fsync latency | At what stage is data durably stored? |
| Apply | Replay/apply position, apply rate, apply errors | How far has the replica applied changes? |
| Lag | Time lag, byte/LSN lag, event lag, partition lag | How far behind the source is the replica? |
| Database | Commit latency, lock waits, transaction age, I/O | Is primary or replica bottlenecked? |
| Consistency | Read-after-write success, stale reads, version regression | Do users see contract-compliant state? |
| Failover | Candidate position, promotion time, quorum, fencing | Is the promoted replica safe? |
| Recovery | Catch-up duration, re-seed time, checksums, missing markers | Is the recovered replica complete and ready? |
| Business data | Missing/duplicate transactions, ledger/order mismatches | Is business state preserved? |

Track current values, trends, peaks, and age of the oldest unapplied transaction/event. Base alerts on business thresholds and lag growth rate rather than one static byte limit. Small lag breaching read-your-writes deadlines can be more severe than larger lag on reporting streams tolerating older data.

## 14. Example: Replica Testing for an Ordering Service

Suppose an ordering service uses one primary database and two asynchronous replicas across separate zones. One replica serves reporting queries; the other is configured as a promotable standby. Business requirements state confirmed orders cannot be lost beyond approved RPO, and user read-after-write queries must reflect orders within a defined deadline.

The team prepares:

- Monotonically increasing markers per test order, with operation ID and idempotency key.
- Independent manifest recording client-acknowledged markers.
- Dashboards distinguishing receive, flush, and apply lag per replica.
- Workload mixing order creation, status updates, and read-after-write queries.
- CPU, I/O, network, queue, and commit latency metrics per node.

**Test A — baseline:** run steady load, recording commit times and marker visibility times at each replica. Determine baseline lag by time and log position. Verify whether read-after-write routes to primary or waits for replicas per contract.

**Test B — write burst:** ramp write load for a set interval. Observe standby and read-replica lag. If receive lag stays low while apply lag rises, the bottleneck sits in replay/apply; if both rise together, inspect network or log generation rates.

**Test C — primary failure:** keep writing markers then disconnect primary. The system selects the standby with eligible data position, fences the old primary, and opens writes on the new node. Post-promotion, compare ACKed markers against surviving markers. Record missing transactions and calculate actual RPO by business definition.

**Test D — returning replica:** reconnect the old primary. Do not re-add it to the pool immediately. Inspect timelines, resync or re-seed, check checksums, and verify write authority. Allow it into its intended role only once readiness criteria pass.

If order creation continues returning success while the newest markers disappear post-failover, the test fails data requirements even if service recovery time looks good. If a read replica reports low lag yet users read stale versions past deadline, inspect read paths, caches, and consistency semantics.

## 15. Sync and Lag Evaluation Procedure

1. **Define data requirements:** select business flows, consistency model, read-your-writes, convergence deadline, and RPO.
2. **Describe replication architecture:** primary/replicas, sync mode, quorum, log/event transport, apply, and read paths.
3. **Define measurement milestones:** commit ACK, send, receive, flush, apply, and visible.
4. **Prepare markers and oracle:** unique IDs/sequences and an independent manifest of confirmed transactions.
5. **Measure baseline:** collect multi-dimensional lag, throughput, resources, read-after-write, and initial data state.
6. **Run workloads:** test steady load, bursts, soaks, and concurrent read queries.
7. **Inject faults:** impair networks, cap resources, stop replicas, or fail primary within controlled scope.
8. **Measure catch-up and failover:** log positions, transfer/apply rates, promotion candidate, and write authority.
9. **Reconcile:** verify markers, ACKed transactions, missing/duplicate records, checksums, and business invariants.
10. **Report:** compare against SLO/RPO, document gaps, discrepancies, and remediation actions.

General flow:

```mermaid
flowchart TD
    A[Finalize consistency and RPO] --> B[Describe replication path]
    B --> C[Set up markers and oracle]
    C --> D[Measure receive/flush/apply baseline]
    D --> E[Run workload and fault injection]
    E --> F[Measure lag, catch-up, and promotion]
    F --> G[Reconcile markers and business data]
    G --> H{RPO and consistency met?}
    H -->|Yes| I[Retain evidence]
    H -->|No| J[Analyze gaps and remediate]
```

## 16. Common Mistakes

- **Assuming all replicas are in sync:** each replica can have different receive, flush, and apply positions.
- **Checking a single lag metric:** time, byte, event, and visibility lag measure distinct dimensions.
- **Equating low lag with meeting RPO:** only post-failover/restore data reconciliation proves recoverability.
- **Assuming synchronous always means identical guarantees:** read exact ACK conditions and durability semantics.
- **Treating read replicas as backups:** logic bugs and accidental deletes replicate automatically.
- **Monitoring only average lag:** a critical partition or replica may be stalled.
- **Failing to separate receive from apply lag:** logs may arrive while queries still miss recent data.
- **Ignoring clock skew:** cross-node timestamps can yield negative or wrong lag values.
- **Promoting a replica without checking timeline/quorum:** risks choosing a stale node or split-brain.
- **Letting an old node write upon network recovery:** can create dual primaries or divergent data.
- **Skipping read-after-write checks:** services may be up yet return contract-violating stale data.
- **Skipping business transaction reconciliation:** rows may exist while linked payments, inventory, or events are missing.

## 17. Completion Criteria and Reporting

A verifiable replica synchronization test report must record:

1. Each replica's role, placement, and failure domain.
2. Replication mode, ACK conditions, quorum, and durability semantics.
3. Consistency contract, read-your-writes, bounded staleness, and convergence deadline.
4. Definitions and units for receive, flush, apply, and visibility lag.
5. Workload, dataset, markers/sequences, manifest, and independent oracle source.
6. Baseline, per-replica/partition lag, throughput, resource saturation, and backlog trends.
7. Outcomes from network impairment, bursts, soaks, primary failures, promotions, and catch-up.
8. Missing ACKed transactions, duplicates, checksum mismatches, and business reconciliation results.
9. Actual RTO/RPO, telemetry limitations, clock skew, and unverified assumptions.
10. Remediation actions, owners, and re-test criteria.

Never conclude "replicas are synchronized" merely because cluster status shows healthy or aggregate lag reads 0 at one instant. State the synced data watermark, lag types measured, replica/partition scope, and transaction marker evidence. Without executing promotion or restore, a report can only speak to observed lag signals, not prove actual RPO.

State synchronization and replica lag determine whether a replica can serve fresh data, safely take over, or recover post-incident transactions. By separating receive, flush, apply, and visibility; measuring lag across multiple dimensions; verifying consistency contracts; and reconciling ACKed markers after failover, the team can pinpoint exact data-loss gaps and produce reliable evidence for RPO objectives.