# Benchmarking Under Node Loss, Node Addition, or Ongoing Backups

## 1. Context: A Cluster That Runs Fast When Healthy May Not Survive Topology Changes

A Java service uses NoSQL to store orders on a three-node cluster. In a healthy state, the measured metrics are:

```text
GET /orders/{id} p99:    80 ms
POST /orders p99:       150 ms
Completed throughput:   4,000 requests/s
HTTP error rate:        0.05%
```

The engineering team concludes "capable of serving 4,000 RPS." Later, however, a node goes down, and the cluster must elect a leader or shift queries to the remaining replicas. Over the next few minutes:

- Some requests time out while the driver has not yet refreshed its topology.
- Remaining nodes have to absorb more traffic.
- Write latency climbs due to replication/quorum or leader election.
- Client retries make database call volume exceed logical request volume.
- When the node returns, replication catch-up adds disk/network load.
- At the same time, a backup reads large volumes of data and contends for I/O with the application.

A measurement run only when all nodes are healthy cannot answer: **does the service still meet its SLO when a node is lost, the cluster is scaling out, or a backup job runs concurrently?**

That is the goal of the lesson **NoSQL Database → Performance and Benchmarking → Benchmarking Under Node Loss, Node Addition, or Ongoing Backups**.

We do not measure only "how many RPS," but also **success rate, p95/p99, data correctness, remaining resource headroom, and recovery time** across the entire incident lifecycle.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Design load tests when a node, leader, replica, availability zone, or network link fails.
2. Distinguish **node loss**, **connection loss**, **slow node**, **node restart**, **node with lost data**, and **network-partitioned node**.
3. Measure throughput, tail latency, errors, and correctness before, during, and after a failure.
4. Distinguish cluster-level availability from the **SLO of a specific Java API**.
5. Measure the impact of adding nodes, bootstrapping, resharding, rebalancing, and cache warming.
6. Identify streaming/replication/repair costs when introducing a new node into a cluster.
7. Distinguish logical backups, physical snapshots, incremental backups, PITR, and restore verification.
8. Design backup scenarios concurrent with production-like reads/writes to evaluate resource contention.
9. Evaluate consistency, durability, retries, unknown commits, and idempotency when topology changes.
10. Use open-loop workloads, watch for coordinated omission, and control the load generator.
11. Analyze specifics of MongoDB, Cassandra, Redis, Elasticsearch/OpenSearch, and managed DynamoDB.
12. Define PASS/FAIL thresholds, fault-injection safety gates, dashboards, runbooks, and N+1 capacity plans.
13. Build a repeatable benchmark suite instead of only capturing the prettiest p99.

## 3. "Resilience Under Load" Must Be Defined by a Service Contract

A cluster can still reply to `PING` while many payment transactions time out. Keeping the database process alive is **not enough** to conclude the system still serves correctly.

Example test contract:

```yaml
service: order-api
offeredLoad: 3000 requests_per_second
readWriteMix:
  read: 80_percent
  write: 20_percent
businessRequirements:
  duplicateOrders: 0
  oversoldReservations: 0
  unauthorizedReads: 0
duringOneNodeLoss:
  httpSuccessRatioMin: 99.5_percent
  p99ReadLatencyMax: 500_ms
  p99WriteLatencyMax: 800_ms
  maxRecoveryDuration: 120_s
  maxUnknownOutcomeAge: 300_s
```

These thresholds are **examples only**. In real projects, they must be determined by SLOs, workloads, replication models, and business risk tolerance.

### 3.1. Outcome Categories That Must Be Measured Separately

| Category | Question |
| --- | --- |
| **Availability** | Do requests receive valid responses? |
| **Latency** | How do p50/p95/p99 and threshold-exceedance rates change? |
| **Throughput** | How many operations complete compared to offered load? |
| **Correctness** | Is there wrong, lost, duplicate, or excessively stale data? |
| **Durability** | Do ACKed writes survive failure per contract? |
| **Recovery** | How long does it take to return to the defined steady state? |
| **Resource headroom** | Do surviving nodes retain spare CPU/IO/network/queue capacity? |
| **Operational cost** | How much bandwidth/IOPS do bootstrap/backup/catch-up consume? |

**A test that PASSES on latency yet FAILS on data loss is still a service FAILURE.**

## 4. Three Distinct Events: Node Loss, Node Addition, Backup

| Event | Primary Change | Secondary Load Typically Appearing |
| --- | --- | --- |
| **Node loss** | Reduced capacity/replica/leader availability | Failover, retries, re-replication, repair |
| **Node addition** | Higher potential capacity, topology shift | Data streaming, partition movement, index rebuilds |
| **Ongoing backup** | Reading/capturing source state and writing to backup destination | Disk reads, CPU, network egress, object storage I/O |

They can also **overlap**: a backup is running when a node drops; a new node bootstraps while the cluster is busy. Before testing combinations, however, understand each event individually to isolate root causes.

### 4.1. Not Every "Node" Plays the Same Role

A cluster may include:

- Data nodes.
- Replicas/followers.
- Primary/leader nodes.
- Coordinators/routers.
- Index/search nodes.
- Config/metadata/control-plane nodes.
- Cache nodes.
- Dedicated backup workers.

Losing a leader differs from losing a follower; losing a coordinator differs from losing a data shard. Test designs must specify **the affected role, zone, shard placement, replica count, and endpoint**.

## 5. Lifecycle of a Topology-Change Experiment

```mermaid
flowchart TD
    A["Prepare dataset, SLOs, instrumentation"] --> B["Healthy and stable baseline"]
    B --> C["Inject fault or start background work"]
    C --> D["Observe transition phase"]
    D --> E["Sustain load while state changes"]
    E --> F["Recover node / finish bootstrap or backup"]
    F --> G["Monitor catch-up, cache warm, rebalance"]
    G --> H["Reconcile correctness, resources, recovery"]
    H --> I["Archive evidence, conclude, roll back"]
```

Do not stop the benchmark the moment the node reports `UP`. Post-incident phases may include **read repair, replay, compaction, index recovery, or cache warming** that make p99 worse than during the outage itself.

### 5.1. Suggested Timeline Markers

```text
T-10m..T0:  Baseline and warmup
T0:        Fault or maintenance begins
T0..T+2m:  Failover / topology transition
T+2..10m:  Sustained reduced-capacity workload
T+10m:     Fault removed / node introduced / backup completed
T+10..25m: Catch-up / rebalance / warmup
T+25m:     Stability & correctness verification
```

Timestamps are illustrative. On large datasets, bootstrap or repair can take far longer; **test duration must reflect real operations**.

## 6. Record Enough Initial State for Reproducibility

A benchmark without metadata is hard to reproduce.

| Item | Examples to Record |
| --- | --- |
| Product/version | Exact MongoDB/Cassandra/Redis/Search version |
| Topology | 3 data nodes, RF/replicas, zones, shards |
| Java runtime/client | JDK, driver/SDK, connection pool |
| Dataset | Document count, average size, large partitions |
| Query mix | Point GET, range, update, insert, aggregate |
| Key distribution | Uniform, skewed, hot keys |
| Consistency | Read/write concern, CL, retry policies |
| Cache | Warm/cold, HIT ratio, TTL |
| Network | Cross-zone/region RTT and bandwidth |
| Backups | Snapshot/logical/PITR, target location |
| Background tasks | Compaction, index, CDC, repair |
| Test traffic | Arrival model, offered/achieved RPS |
| Observability | Histogram buckets, timers, tracing rate |
| Fault | Node role, timing, recovery method |

### 6.1. Use a Sufficiently Large Dataset

A cluster holding 1,000 documents that fit entirely in RAM does not represent production with billions of records, compaction, disk pressure, and replica catch-up.

The dataset needs:

- Realistic size and key distributions.
- Important indexes and query sets.
- Tombstones/TTLs, if the backend uses them.
- Both freshly written data and older aged data.
- Hot tenants/partitions.
- Volume exceeding RAM whenever the test needs to hit disk.

## 7. Distinguish Offered Load, Sent Load, and Achieved Throughput

A test targeting 5,000 RPS does not guarantee the server actually receives 5,000 RPS.

```text
Offered schedule:  5,000 requests/s
Actually sent:     4,600 requests/s
Completed success: 3,700 requests/s
Timed out:           500 requests/s
Rejected:            400 requests/s
Outstanding queue:  growing
```

If you only report `3,700 RPS`, you cannot tell whether that is the server's ceiling or the load generator failing to keep up.

### 7.1. Four Distinct Counters

- **Scheduled arrivals:** per the intended workload model.
- **Sent requests:** actually initiated on the wire.
- **Terminal outcomes:** success, error, timeout, cancelled.
- **Business logical operations:** after deduplication/idempotency.

During failover, DB attempt counts can rise even when logical requests remain constant.

### 7.2. Open-Loop vs. Closed-Loop

- **Open-loop:** dispatches requests on an arrival schedule independent of response latency.
- **Closed-loop:** each virtual user waits for a response before sending the next per rule.

Closed-loop models bounded user concurrency, yet when the server stalls it lowers the send rate during the stall and risks **coordinated omission** if your goal is measuring a steady arrival rate.

Neither model is universally right; pick based on the real workload and state it explicitly in the report.

## 8. p50/p95/p99 Across Incident Phases

A report might look like this:

| Phase | p50 | p95 | p99 | Errors |
| --- | ---: | ---: | ---: | ---: |
| Healthy baseline | 20 ms | 80 ms | 150 ms | 0.1% |
| Leader election | 40 ms | 900 ms | 3,000 ms | 5.0% |
| One node absent | 30 ms | 160 ms | 500 ms | 0.7% |
| Node returns/catches up | 35 ms | 220 ms | 800 ms | 0.5% |
| Stable after recovery | 20 ms | 85 ms | 155 ms | 0.1% |

**Illustrative figures**, not real measurements. The table highlights how p99 is often worst **during the onset or recovery phase**, not necessarily during steady-state operation with one node missing.

### 8.1. Do Not Measure Only Successful Requests' p99

Suppose 15% of requests time out after 10 seconds while 85% succeed in 50 ms. If the histogram records only successes:

```text
p99(success-only) = 50 ms
```

Yet user experience is terrible. Also report:

```text
HTTP duration by outcome
Error / timeout / cancelled ratio
Good-event ratio against SLO
Unknown write outcomes
```

### 8.2. Quantiles Cannot Be Added or Averaged

Do not compute:

```text
average(p99(node A), p99(node B))
```

to estimate cluster-wide p99. Merge compatible histogram bucket counts/sketches or measure end-to-end at the API boundary.

### 8.3. Annotate Fault Markers

Charts need annotations:

```text
fault_started
node_marked_down
leader_elected
traffic_rerouted
node_healthy
replica_caught_up
backup_started
backup_finished
```

Without them, linking a p99 spike to an exact event is difficult.

## 9. Testing Node Loss: More Than Just `kill -9`

Different fault forms:

| Type | Description | Distinct Risk |
| --- | --- | --- |
| Graceful shutdown | Intentional node stop | Draining/rerouting may be clean |
| Process crash | No cleanup | Loss of in-flight state |
| Machine power loss | Whole host stops | Disk/network/host failure |
| Node drops inbound traffic | Asymmetric partition | Half-open connections |
| Node drops outbound traffic | Network partition | Quorum/heartbeat issues |
| High packet loss | Slow, not dead | Retries and latency tail |
| Disk full | Process alive, writes fail | Backpressure or consistency |
| Disk I/O stall | Partial heartbeats remain | Slow replica, timeouts |
| CPU/GC pause | Slow node | Request backlog/leader suspicion |
| DNS/service discovery failure | App routes incorrectly | Client-side failure |
| Zone unavailable | Multiple nodes impacted together | Correlated failure |
| Restart with stale data | Returning node needs catch-up | Replay, re-replication |
| Unclean restore | Divergent state/versions | Reconciliation required |

### 9.1. Graceful Stop Does Not Represent a Crash

A graceful shutdown can step down leadership beforehand, flush state, and stop accepting new requests. A process crash does none of that.

Test both if the production failure model requires it; **clean graceful maintenance results do not prove safe crash recovery**.

### 9.2. Slow Node Differs from Absent Node

A node responding after 5 seconds can hurt more than a dead node: routers and clients keep waiting before timing out or failing over. Test artificial latency and packet loss, not just process termination.

### 9.3. Never Cause Split-Brain Outside Safe Test Scope

Network partitions can leave multiple sides believing they still hold write authority. Understand engine ownership, quorum, and fencing, and verify invariants and recovery procedures before injecting. Never partition production arbitrarily.

## 10. Availability and Quorum

Suppose a simple replication group has \(N\) replicas and an operation requires \(W\) writes and \(R\) reads from replicas.

A common intuition:

\[
R+W>N
\]

In a fixed, consistent quorum model, this condition can ensure read and write sets overlap. However, **overlap alone does not guarantee linearizability**; it also depends on timestamps/conflict protocols, leadership, versions, and how the engine processes reads/writes.

### 10.1. Replication Factor 3 Example

With three replicas across three failure domains:

```text
N=3
Write requires 2 replicas
One replica is lost
2 healthy replicas remain
```

Writes may still succeed if placement, coordinator, network, and engine contract allow.

But if two replicas fail or are suitably partitioned, write quorum may become unreachable.

### 10.2. Quorum Semantics Differ Across Engines

- MongoDB uses replica-set majority and leader election with its own mechanics.
- Cassandra has consistency levels (`ONE`, `QUORUM`, `LOCAL_QUORUM`, etc.) and distinct behavior.
- Elasticsearch/OpenSearch uses primary/replica shard allocation and its own write acknowledgements.
- Redis replication does not generally equate to a majority transactional commit across configurations.

Do not take one formula and assume every NoSQL system shares identical availability/consistency semantics.

## 11. Designing a Node-Loss Test Matrix

| Event | Load | What to Verify |
| --- | --- | --- |
| Follower loss | Mixed read/write | Reads/routing, replica count, lag |
| Leader/primary loss | Mixed read/write | Election downtime, write errors, retries |
| Data node holding hot shard lost | Skewed reads | Hotspot, relocation, p99 |
| Coordinator/router loss | HTTP queries | Client reconnect/discovery |
| Node alive with high RTT | Mixed load | Long tails and timeouts |
| Node lost right after write ACK | Writes | Durability per policy |
| Node lost during transaction commit | Conditional transactions | Unknown outcomes and idempotency |
| Node lost during backup | Mixed + backup | Backup fail/restart and request impact |
| Node returns with backlog | Mixed load | Catch-up I/O, p99, completion |
| Availability zone loss | Cross-zone load | Correlated failure and headroom |

**Select rows matching your real topology** rather than forcing every node role if your service lacks it.

## 12. The Java Driver Must Adapt to Topology Changes

A Java application is affected not only by servers, but also by its client driver/SDK:

```text
Application thread
  -> Driver pool
  -> Topology discovery
  -> Server selection / routing
  -> Network connect/reuse
  -> Retry and backoff
  -> Response/timeout
```

Factors driving p99 up:

- DNS caches holding stale addresses.
- Sockets slow to detect dead peers.
- Server selection timeouts.
- Connection pools waiting on failed nodes.
- Driver lagging on topology events.
- Leader changed while requests still hit the old primary.
- SDK retries multiplying with application retries.
- Poorly configured read preference / local DC settings.

### 12.1. Client Reuse

In Java web services, driver clients and connection pools are typically **long-lived shared instances**, not recreated per HTTP request. Meanwhile, **sessions/cursors/transactions** have short lifecycles and their own thread-safety rules.

### 12.2. Timeouts Need a Budget

Distinguish:

```text
connect timeout
TLS handshake timeout
connection acquisition timeout
server selection timeout
request/socket timeout
transaction deadline
HTTP end-to-end deadline
```

An API with an 800 ms deadline whose driver waits 10 seconds creates an **in-flight backlog** and misaligned cancellations/timeouts.

### 12.3. Retries Do Not Make a Write Idempotent

A write can commit while its ACK is lost during leader failover. If the application generates a fresh Order ID on retry, it can create duplicate data.

Use **stable operation IDs, conditional writes, transaction semantics, and authoritative outcome lookups** appropriate to the backend.

## 13. Post-Failover Correctness: What to Count

Do not verify only HTTP 200.

An invariant set for an Order API:

| Invariant | How to Verify |
| --- | --- |
| Each idempotency key creates at most one Order | Authoritative lookup by operation ID |
| Quantity / reserved stock is non-negative | Reconcile authoritative source state |
| Order version never regresses | Compare monotonic revisions |
| ACKed writes survive failover per durability contract | Read from authoritative path with suitable consistency |
| No double payment charges | Provider/ledger reconciliation |
| Outbox events are not dropped | Outbox/broker/consumer checkpoints |
| Deletes do not resurrect old data | Tombstone/version guards |
| Tenant A cannot read Tenant B's data | Authorization tests |

### 13.1. Distinguish Timeouts from Definite Failures

```text
Client sends write
Server commits
Server crashes before ACK
Client sees TIMEOUT
```

This is an **unknown outcome**, not proof that "the write failed." Tests need a verification path using a stable operation ID.

### 13.2. Invariants Matter More Than Speed

Lowering consistency for prettier p99 while causing double reservations fails the service goal. When comparing two configurations, hold **the same correctness contract**, or explicitly document any trade-off and obtain business approval.

## 14. N+1 Capacity: The Basis for Node-Loss Testing

If a cluster has \(N\) evenly loaded nodes and one fails, surviving nodes must absorb the lost node's share.

With constant total load and evenly divided capacity, the average load multiplier per surviving node is roughly:

\[
F=\frac{N}{N-1}
\]

For example, with three data nodes:

\[
F=\frac{3}{2}=1.5
\]

Load per node can rise by roughly **50%** when one node goes down.

### 14.1. This Is Only a Simple Estimate

Reality can diverge sharply because:

- A very hot key lived on the lost node.
- Replication traffic and failover coordination add load.
- Index/shard placement is uneven.
- Surviving nodes lack enough disk/memory.
- Quorum shifts alter routing.
- Read-replica traffic redistributes unevenly.
- Client retries spike.
- Backups/compaction run at the same time.

**Never base an SLO purely on the N/(N−1) assumption without measuring.**

### 14.2. Headroom Must Be Verified

If every node already uses 85% write capacity when healthy, losing one node can overload the cluster even when replication allows it to stay available.

Capacity planning must account for **capacity in failure mode**, not just peak healthy throughput.

## 15. Phasing a Single-Node-Loss Load Test

A clear test script:

```text
Phase 1: 10 minutes warm baseline at 2,000 RPS
Phase 2: Stop one selected data node
Phase 3: Hold 2,000 RPS across leader/routing transition
Phase 4: Sustain 2,000 RPS for 10 minutes with node missing
Phase 5: Bring the node back
Phase 6: Hold load through replication catch-up
Phase 7: Verify data correctness and stability
```

### 15.1. Record Topology Milestones

```text
T_fault_requested
T_node_unreachable
T_failure_detected
T_new_leader_elected
T_clients_route_to_healthy_nodes
T_node_rejoins
T_replication_lag_zero_or_acceptable
T_service_SLO_stable
```

Timestamps across multiple hosts may not align linearly due to clock skew, so synchronize clocks and attach event IDs/sequences with clear scope.

### 15.2. Recovery Time Is a Business Metric

`node process started` does not equal `service recovered`. You can define recovery time as:

> Elapsed time from connectivity restoration until good-request ratio, p99, and replication lag remain continuously within agreed thresholds over a defined window.

Do not stop measuring when `PING` succeeds.

## 16. Adding a Node Does Not Immediately Increase Throughput

An operations team adds a fourth data node to a three-node cluster expecting an immediate 33% throughput gain.

Instead, the system may go through:

```text
Node provisioned
  -> Authentication and cluster join
  -> Metadata/topology updated
  -> Data/bootstrap streaming
  -> Shards/partitions moved
  -> Indexes built / replicas initialized
  -> Cache warm
  -> Client routing stabilizes
```

During this window, **usable capacity may not have grown yet**; data movement can even reduce effective throughput.

### 16.1. Distinguish Scale-Out from Rebalance

- **Scale-out:** adding compute/storage resources or nodes.
- **Rebalance:** moving workloads/partitions to utilize the new resources.
- **Bootstrap:** loading initial data/state onto a node.
- **Repair/catch-up:** synchronizing missed writes/snapshots.
- **Cache warm:** bringing the hot working set into RAM/page cache.

A new node appearing in topology does not necessarily hold data or serve traffic as expected yet.

## 17. Three Phases of Adding a Node

| Phase | Phenomenon | What to Measure |
| --- | --- | --- |
| Before addition | Cluster balanced at N nodes | Baseline and headroom |
| During add/bootstrap/rebalance | Data streaming, routing shifts | p99, I/O, network, throttling, movement progress |
| After rebalance | N+1 nodes serving steadily | Throughput at same SLO, hotspots, capacity |

### 17.1. Keep the Same Offered Load Before and During

Hold 2,000 RPS to observe whether adding a node causes a **temporary regression**.

### 17.2. Search for New Capacity After Stabilization

Run a load ladder after rebalance completes, e.g.:

```text
2000 -> 2500 -> 3000 -> 3500 RPS
```

Do not infer a percentage gain purely from node count; measure throughput **at the same error, latency, and correctness SLO**.

### 17.3. Test Under Realistic High Load

Bootstrapping at 10% baseline load looks nothing like bootstrapping during a 75% flash sale. Test at least one case where the cluster is under realistic high load within safe headroom.

## 18. Which Resources Do Rebalancing and Streaming Consume?

Moving data can consume:

- Disk reads on existing nodes.
- Disk writes on the new node.
- Network bandwidth across nodes/zones.
- CPU for compression/decompression/checksums.
- Memory page cache.
- Connection slots and queues.
- Background compaction/index creation.
- Metadata/control-plane updates.

Measure both **application requests** and **background data movement**.

### 18.1. Rebalancing Metrics

```text
bytes_to_move
bytes_moved
movement_bytes_per_second
active_streams
pending_partitions_or_shards
disk_read_iops
disk_write_iops
disk_latency
network_in_out
compaction_backlog
replica_lag
client_error_rate
```

Depending on the backend, many metrics differ in name/semantics or are not exposed directly.

### 18.2. Do Not Watch Progress Percentage Alone

If progress sits at 90% while one huge or corrupted partition remains, remaining time can drag on. Track **remaining bytes/ranges, transfer rate, and blockers** instead of extrapolating linearly.

## 19. Hot Partitions Do Not Disappear When You Add a Node

Suppose one partition key receives 70% of traffic. Adding a fourth node still leaves that partition key served by a specific replica/owner set.

```text
Cluster nodes: A, B, C -> A, B, C, D
Hot key:       P100    -> still P100
```

Cluster-wide capacity may increase, yet **p99 for the hot key does not improve**, because the bottleneck remains on a single logical key/partition.

### 19.1. Investigation Angles

- Can the key be repartitioned/sharded by domain?
- Can read and write loads be separated?
- Does the data fit caching or a materialized read model?
- Can an overly hot atomic counter move to an escrowed/batched model with valid invariants?
- Is latency driven by secondary index or transaction conflicts?

### 19.2. Test Two Data Distributions

1. Uniform keys.
2. Zipf-like / hot-key distributions.

Testing only uniform keys creates an illusion of linear scale-out.

## 20. When Adding a Node Hurts Performance

Common reasons:

- Data streaming saturates the network.
- Compaction/index builds contend for disk.
- Cluster routing shifts make client/OS caches cold.
- Adding a replica increases write replication cost per configuration.
- Connection pools open extra connections and heartbeats.
- The new node starts with a cold page cache, slowing reads.
- Partitions bounce repeatedly due to misconfigured rebalancing.
- Query coordinators route suboptimally or topology metadata lags.

**Benchmarking during node addition** is a distinct problem from **benchmarking after node addition**.

## 21. Backups: A Background Process That Can Impact User Latency

A backup can take several forms:

- **Logical backup/export:** scans records/documents and writes logical data formats.
- **Physical snapshot:** captures storage/volume/file state via supported mechanisms.
- **Incremental backup:** stores only deltas per policy.
- **Point-in-time recovery (PITR):** combines snapshots/logs/change history to restore to valid timestamps.
- **Managed backup:** the provider executes steps service-side, exposing only APIs/status.

Performance impact depends on:

```text
Backup implementation
Source read path
Snapshot consistency
Disk IO behavior
Compression and encryption
Destination bandwidth
Backup target latency
Retention/log pressure
```

You cannot claim "backups have zero performance impact" for every NoSQL product and version.

## 22. A Completed Backup Differs from a Consistent, Restorable Backup

A finished backup file is not guaranteed to restore into a valid state.

Ask:

- Is the snapshot a valid consistency cut?
- Do multi-shard/partition backups align on the same logical point?
- How are in-flight writes represented?
- Are any transactions left half-committed after restore?
- Are enough logs retained for PITR back to the target point?
- Has restore been verified in a separate environment?
- Are encryption keys and recovery credentials still intact?
- Does the backup contain required data, schemas, indexes, configs, and ACLs?

### 22.1. RPO and RTO

**Recovery Point Objective (RPO):** maximum acceptable data loss, typically expressed as the gap between an incident and the latest recoverable point.

**Recovery Time Objective (RTO):** target maximum time allowed to restore service as defined.

For example:

```text
RPO target <= 5 minutes
RTO target <= 30 minutes
```

These are design targets. Running a backup every 15 minutes **does not prove** a 5-minute RPO without appropriate logs/PITR.

### 22.2. Backup Success Does Not Equal Restore Success

A job ending with `SUCCESS` whose restore takes hours, lacks an encryption key, or fails to rebuild indexes still misses RTO.

Measure **both backup under load and restore drills**, running restores in an isolated sandbox rather than overwriting a live cluster.

## 23. Diagram: Load Testing While a Backup Runs

```mermaid
flowchart LR
    L["Load generator"] --> A["Java Order API"]
    A --> C[("NoSQL cluster")]
    C --> B["Snapshot/export/backup worker"]
    B --> T[("Backup repository")]
    C --> O["Cluster metrics"]
    A --> O
    B --> O
    O --> R["Evaluate p99, CPU/IO, RPO/RTO, correctness"]
```

A proper backup test maintains application load and observes concurrently:

- Does the backup finish?
- Are application SLOs impacted?
- How much does replication lag grow?
- Is there compaction/checkpoint backlog after the backup?
- Does the backup contain consistent data?
- Does restore actually work?
- Does p99 return to baseline afterward?

## 24. Backup Mechanisms That Contend for Resources

| Backup Type | Resources Subject to Contention | Notes |
| --- | --- | --- |
| Full-table logical export | Query reads, CPU serialization, network | Can generate heavy scan load |
| Storage snapshot | Metadata I/O and copy-on-write | Impact depends on storage layer |
| Copy snapshot to object storage | Disk reads, network egress, compression | Can drag on under low bandwidth |
| PITR/log archiving | Log throughput, retention/disk space | Lag grows if destination stalls |
| Backup from replica | Replica reads/I/O and replication catch-up | Offloads primary, but not free |
| Index-inclusive backup | Disk/network and index state | Product-dependent |
| Incremental backup | Delta scans, metadata, and logs | "Incremental" is not always cheap |
| Managed online backup | Service-allocated infrastructure | Verify provider limits and metrics |

### 24.1. Pros and Cons of Backing Up from a Replica

Directing backups to a replica avoids direct contention with leader writes. However:

- The replica still has to keep up with writes.
- Heavy backup reads can cause replication lag.
- If that replica also serves user reads, read p99 increases.
- If the replica dies mid-backup, the backup may need to restart.
- Snapshots must match the consistency contract; never pick a stale replica and assume it holds all committed writes.

## 25. Backup Load-Testing Matrix

| Scenario | Workload | Primary Question |
| --- | --- | --- |
| No backup | Mixed reads/writes | Baseline |
| Light backup | Normal traffic | Is there steady overhead? |
| Full backup | Peak traffic | p99 and resource saturation |
| Incremental backup | Normal/peak | How does delta change rate impact load? |
| Replica backup | Mixed load | Replica lag / read latency |
| Backup during write burst | Heavy inserts/updates | WAL/logs, IOPS, and snapshot cost |
| Backup alongside compaction | Mixed load | I/O contention |
| Interrupted backup | Mixed load | Cleanup and retry behavior |
| Slow backup target | Mixed load | Queuing, disk retention, backpressure |
| Backup while a node is down | Reduced-capacity load | Enough capacity to continue? |
| Isolated restore drill | Isolated recovery environment | RPO/RTO and correctness |

### 25.1. Measure Across Long Windows

A full backup on a large dataset can take hours. A few-minute benchmark only captures startup, missing long-tail effects, log retention pressure, or compaction backlog.

### 25.2. Include the Backup Completion Tail

In some engines, finalizing a snapshot, uploading a manifest, or compacting metadata creates a brief spike. Do not stop the test right before the backup finishes.

## 26. Backups Can Raise Tail Latency While Leaving the Mean Nearly Flat

Suppose 95% of requests hit page cache while 5% hit disk. Concurrently, a backup executes large sequential reads:

```text
Cached requests:   ~10 ms
Disk-bound reads:   50 ms -> 700 ms
```

The overall mean may rise only modestly, while p95/p99 jumps sharply.

### 26.1. Measure by Operation and Shard

If a backup scans shard A, only queries hitting A slow down. Cluster-wide p99 can mask a critical tenant sitting on A.

Also report:

```text
Latency by query fingerprint
Latency by shard/region
Read vs write p99
Disk queue / IO latency
Compaction and replication lag
```

### 26.2. Backups Themselves Have a Tail

Do not track only total backup duration; inspect backup throughput over time, retries, and stalls when object storage or networks slow down.

## 27. Metrics Across Three Phases: Before, During, After

| Layer | Core Signals |
| --- | --- |
| HTTP | Offered/sent/completed rate, 2xx/4xx/5xx, timeouts |
| Business | Unique intents, duplicate side effects, unknown outcomes |
| Latency | p50/p95/p99 by operation and outcome, good-event ratio |
| Client | Pool wait, connection errors, discovery, retry attempts |
| Query | Query fingerprints, rows/bytes scanned, slow operations |
| Cluster | Node health, leader, membership, shard allocation |
| Replication | Lag, under-replicated ranges, pending repairs |
| Compute | CPU usage/throttling, GC pauses, thread queues |
| Disk | IOPS, latency, throughput, utilization, free space |
| Network | Bytes/s, RTT, retransmits, egress |
| Movement | Moving shards/partitions, stream progress |
| Backup | Duration, progress, lag, failures, bytes written |
| Recovery | Time to SLO, time to replica convergence |
| Correctness | Stale read ratio, duplicates, missing writes |
| Cost | Network/IO/object storage usage if relevant |

### 27.1. Never Use Raw IDs as Metric Labels

Avoid `orderId`, `userId`, `idempotencyKey`, or raw partition keys in metrics. Use bounded labels for operation, phase, outcome, region, and node role; to find hot keys, use secured diagnostics or sampled traces.

### 27.2. Track "Oldest Pending" Too

If replication/CDC/backup stops completing new items, latency charts of **completed** jobs can still look clean. Track oldest pending age, checkpoint age, backlog, and completion freshness.

## 28. Dashboard Ready Before Injecting Faults

A dashboard should include panels for:

```text
A. API traffic + error/timeout/good events
B. p50/p95/p99 by read/write/query class
C. Driver pool wait + retries + topology changes
D. Cluster node health + leader/primary timeline
E. Replica/shard status + lag + rebalance progress
F. CPU/GC/heap + disk/network saturation
G. Hot partition/shard contribution
H. Backup progress/duration/bytes/target errors
I. Outbox/CDC backlog + consumer lag
J. Correctness monitors + unknown write outcomes
K. Fault/deploy markers
```

Align charts on the same time range. If host clocks drift, correlate using event IDs/sequences alongside time synchronization to prevent false conclusions.

## 29. MongoDB: Primary Loss, Secondary Loss, and Backups

A MongoDB replica set has primary/secondary roles and an election mechanism.

### 29.1. Primary Loss

Scenario:

```text
Writes through primary are ongoing
Primary drops abruptly
Election proceeds per topology
Driver discovers new primary
Writes resume per policy
```

Measure:

- Write-unavailable window.
- Election duration and driver server-selection behavior.
- Error/timeout rates.
- Retryable write outcomes.
- Unknown transaction commit outcomes.
- Replication lag and rollback risk given write concern.
- p99 before, during, and after election.

### 29.2. Secondary Loss

Possible impacts:

- Read preferences targeting secondaries.
- Majority availability if replica configuration becomes marginal.
- Backups running on a secondary.
- Replication catch-up when the node returns.

Secondary reads can be stale under semantics, so include **freshness / read-your-writes checks** if the API requires them.

### 29.3. Sharded MongoDB

Adding a shard or losing a shard data node can involve:

- Chunk/range migration.
- Balancer activity.
- Router metadata refreshes.
- Network streaming.
- Shard-targeting changes.

A query missing the shard key may scatter–gather, tying p99 to the slowest shard.

### 29.4. MongoDB Backups

Distinguish snapshots, dump/restore utilities, and managed backups per environment/version. A `mongodump` scanning lots of data creates read load; snapshots need a consistent cut. For sharded clusters or multi-document transactions, use a backup/restore mechanism providing consistency across the **whole deployment**, rather than stitching independent point-in-time dumps arbitrarily.

## 30. Cassandra: Replica Loss, Bootstrap, and Backups

Cassandra distributes data by token/range and replication factor; CQL drivers configure consistency level and local datacenter.

### 30.1. Losing One Node with RF=3

For example, `LOCAL_QUORUM` requires enough replicas in the local DC based on the configured replication count. When one replica drops, operations may continue if surviving replicas, placement, and network satisfy requirements.

Test:

```text
RF / DC placement
CL of reads/writes
One replica unavailable
One replica slow
Coordinator routing
```

Do not lump `Unavailable` and `Timeout` outcomes together: their causes and retry semantics differ.

### 30.2. Returning Node: Hinted Handoff and Repair

Depending on version/config, the cluster handles hints, anti-entropy repair, and data streaming. Measure:

- Pending hints and replay rate.
- Replica divergence / repair backlog.
- Disk I/O / compaction.
- Tombstones.
- Coordinator timeouts / p99.
- Quorum success rate.
- Latency after node restart.

**A node being `UP` does not prove data has converged.**

### 30.3. Adding a Cassandra Node

Bootstrapping streams token ranges. Ask:

- Which nodes supply streamed data?
- Do network or disk saturate?
- Is token placement genuinely balanced?
- Are clients targeting the right local DC?
- Does a hot partition pinned to one replica set remain a bottleneck?
- As the new node starts serving, how does p99 shift?

### 30.4. Snapshots and Incremental Backups

Cassandra provides snapshots/backup tooling depending on tools and version. Physical snapshot files on individual nodes do not automatically form an application-consistent cluster backup. Restores also require keyspace/schema, token/range placement, manifests, permissions, and handling newer writes.

## 31. Redis: Fast Failover, Potential Loss of Cached Writes

Redis commonly acts as a cache, though some deployments use it as a primary store with specific durability policies.

### 31.1. Standalone Redis

Losing the node makes all keys in that instance unreachable. Load tests must check whether source fallback traffic overwhelms the backing store.

### 31.2. Redis Sentinel or Cluster

When a primary drops:

- A replica may be promoted.
- Clients reconnect and update topology.
- Redis Cluster may reassign slot ownership.
- Commands may receive redirects or transient errors.
- Writes near failover may be missing on the promoted replica if replication was asynchronous.

That is why default Redis replication cannot be treated as a guarantee of **zero data loss** for every business flow.

### 31.3. Adding a Redis Node

Adding a node does not distribute keys automatically. In Cluster mode, evaluate **slot migration/resharding** and client support for `MOVED`/`ASK` per protocol.

### 31.4. Redis Backups

RDB snapshots, AOF/rewrites, and managed backups carry CPU/memory/disk overhead depending on deployment. Snapshotting via a child process involves copy-on-write memory under heavy writes.

During load tests, monitor:

```text
used_memory
memory fragmentation
fork/child activity (if applicable)
copy-on-write memory
AOF rewrite state
disk write latency
blocked clients
evictions
cache hit/miss
```

Do not assume every managed Redis service uses the exact same internal mechanism or exposes every metric above.

## 32. Elasticsearch/OpenSearch: Shard Allocation and Snapshots

Search clusters typically comprise data nodes and primary/replica shards.

### 32.1. Data Node Loss

Can trigger:

- Missing shards.
- Replica promotion.
- Relocation/recovery.
- Yellow or red cluster state depending on placement.
- Partial search failures.
- Bulk/indexing retries.
- Request fan-out waiting on a slow shard.

Inspect both **HTTP status and shard failure details in the response body**, since queries can return partial results depending on API/settings.

### 32.2. Adding a Data Node

This can trigger shard relocation and cold caches on the new node. Monitor:

```text
relocating_shards
initializing_shards
unassigned_shards
recovery bytes/s
search p99
bulk item failures
refresh/merge pressure
heap/GC
```

Do not infer from `cluster health green` that p99 is back to baseline; cache/index warming may still be ongoing.

### 32.3. Snapshots

Snapshot repositories and snapshot mechanics must be configured precisely for the product and version. Snapshot load can contend with search and indexing over disk/network.

Test:

1. Search load baseline.
2. Start snapshot.
3. Maintain search + bulk load.
4. Track shard snapshot progress and partial failures.
5. Finish snapshot.
6. Verify manifest and restore into an isolated cluster.
7. Measure post-snapshot effects.

## 33. DynamoDB and Managed NoSQL Services Without Node Control

Some NoSQL services are fully managed. Users cannot **kill a node** or **add a database node** directly.

With DynamoDB, shift tests from physical nodes to **observable, controllable service-boundary behaviors**:

- SDK network timeouts / connection resets.
- Throttling and hot partitions.
- GSI propagation lag.
- Capacity mode / scaling behavior.
- Regional endpoint unavailability or injected latency in test environments.
- Retry/fallback behavior.
- Cross-region replication semantics per mode.
- Backup/PITR/export APIs and read/write impact per contract.

### 33.1. Do Not Invent Internal Architecture

Never claim "added three DynamoDB nodes" when the customer only adjusted capacity or relied on automatic service partitioning.

### 33.2. Fault Injection at the Client Boundary

Simulate connectivity loss via a fault-injecting proxy in test environments, or use provider-supported/approved fault-injection capabilities. Never attempt to disrupt a cloud provider's shared infrastructure.

### 33.3. DynamoDB Backups

Backups, PITR, and exports carry specific service guarantees and limits. Verify documentation for your point in time, Region, table class, encryption, throughput, and restore semantics. Creating a restored table does not automatically route traffic to it; plan data validation and cutover carefully.

## 34. Do Not Equate Transport Errors with Missing Consistency

A NoSQL call can fail for distinct reasons:

```text
Network timeout
Authentication error
Leader unavailable
Not enough replicas
Read consistency cannot be met
Conditional write rejected
Throttled capacity
Resource not found
```

Different errors call for different actions.

| Error | Suggested Handling |
| --- | --- |
| Connect timeout | Check network/topology, bounded retry |
| Primary selection timeout | Monitor election, client discovery |
| Quorum unavailable | Do not lower CL blindly; evaluate availability contract |
| Conditional conflict | Business conflict, do not retry blindly |
| Throttle | Backoff/jitter and mitigate hot partitions |
| Unknown write commit | Outcome lookup via operation ID |
| Invalid auth | Fix IAM/certs/credentials, do not hot-retry |
| Backup failure | Preserve prior backups, inspect logs/target |
| Index/search partial error | Inspect shard/item-level failures |
| Stale replica read | Pick appropriate read path/consistency |

### 34.1. Clarify Business Status

`HTTP 200` is insufficient if the payload reports `partialFailure=true`. Conversely, `HTTP 504` does not prove the source transaction failed to commit. Test harnesses should assert business invariants alongside HTTP status.

## 35. Designing Controlled Fault Injection

**Escalation order:** simulated environment → integration environment → production-like staging → production only under strict policy and explicit approval.

Principles:

1. Define fault scope.
2. Bound duration and blast radius.
3. Prepare rollback / kill switches.
4. Start monitoring first.
5. Verify valid backup/restore readiness.
6. Avoid real personal data unless strictly required.
7. Inject only on authorized target nodes.
8. Never break quorum without understanding the contract.
9. Keep load parameters within safe capacity budgets.
10. Collect both application and database state.
11. Abort immediately if correctness or security invariants break.
12. Clean up, recover, and reconcile.

### 35.1. Stopping a Service Differs from Killing an Entire Host

In tests, orchestration or lab tooling can stop the targeted container/process. Simulating physical host loss requires dedicated environments and approved procedures.

**Do not provide or run ad-hoc production node-termination commands in this benchmark guide.**

### 35.2. Tag Experiment IDs

Every run should carry:

```text
experimentId
scenarioId
faultType
faultStartAt
faultEndAt
targetNodeRole
testConfigVersion
datasetSeed
buildVersion
```

Include these IDs in annotations, logs, and traces with proper access controls, without turning them into permanent high-cardinality metric labels.

## 36. Workloads Must Include Writes and Consistency Checks

A `GET`-only test easily misses critical bugs:

- Primary elections disrupt writes.
- Quorum rules reject writes when replicas drop.
- Conditional update contention.
- Ambiguous transaction commits.
- Rising CDC/outbox backlogs.
- Backup log retention pressure under heavy write volume.
- Expensive replica catch-up I/O after outages.

### 36.1. Example Workload Mix

```text
60% point lookup by key
15% bounded range query
10% conditional update
10% insert with stable operation ID
 5% small aggregation
```

Percentages are illustrative. Match production access patterns rather than guessing a mix and claiming real capacity.

### 36.2. Key Distribution

Test at least two distributions:

- Uniform keys.
- Skewed/hot keys, e.g., top 1% of keys taking 40% of traffic.

Adding nodes helps uniform workloads yet does not cure a hot key; tests should expose that difference.

## 37. Example Benchmark Manifest

An illustrative experiment manifest:

```yaml
experiment:
  id: no-sql-resilience-e01
  database: mongodb
  topology: replica-set-three-nodes
  scenario: primary-crash
  workload:
    targetArrivalRate: 2500_per_second
    model: open-loop
    duration: 25_minutes
    operations:
      pointRead: 60_percent
      rangeRead: 20_percent
      conditionalWrite: 20_percent
    keyDistribution: zipf-like
  phases:
    baseline: 5_minutes
    failoverAndReducedCapacity: 10_minutes
    recovery: 10_minutes
  checks:
    p99ReadLatencyMs: 500
    p99WriteLatencyMs: 800
    maxTimeoutRatio: 0.005
    duplicateBusinessEffects: 0
    maxRecoverySeconds: 120
```

This is a documentation structure, **not a specific tool's native configuration format**. Real runs also specify dataset details, APIs, seeds, tools, credentials, fault actions, and permissions.

## 38. k6: A Load Generator Example Without Inline Fault Injection

This k6 JavaScript example focuses on `GET` requests against a test API. **Faults are orchestrated by a separate test harness** under approved procedures rather than invoking kill commands from the load script.

```javascript
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.TEST_BASE_URL;

if (!BASE) {
  throw new Error("TEST_BASE_URL is required");
}

export const options = {
  scenarios: {
    orders_read: {
      executor: "constant-arrival-rate",
      rate: 300,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 100,
      maxVUs: 300
    }
  },
  thresholds: {
    "http_req_duration{scenario:orders_read}": ["p(99)<500"],
    "http_req_failed{scenario:orders_read}": ["rate<0.005"]
  }
};

export default function () {
  const orderId = `O${(__VU % 10000) + 1}`;
  const response = http.get(
    `${BASE}/test/orders/${orderId}`,
    {
      tags: { route: "read_order" },
      timeout: "2s"
    }
  );

  check(response, {
    "status 200": (r) => r.status === 200
  });
}
```

### 38.1. Limitations of This Example

- `/test/orders/{id}` is a hypothetical test-environment endpoint, not necessarily present in production apps.
- `TEST_BASE_URL` must point to an authorized deployment.
- Key selection in this snippet is **not Zipf-like**.
- `__VU` is not a per-request unique ID; real tests need a proper key/workload generator.
- `http_req_duration` follows k6 tool semantics and excludes all pre-send waiting if the generator saturates.
- Monitor `dropped_iterations`, actual send rate, and generator resource saturation to spot an underpowered load generator.
- Checking HTTP status does not replace business correctness checks; add authoritative/version assertions.

### 38.2. Pairing with Fault Markers

A separate controller can emit `fault_started`/`fault_removed` events to metrics/logs and then execute lab actions. Never embed unguarded destructive commands into load scripts without permission and blast-radius controls.

## 39. Java: Measuring Logical Operation Latency

A Java service can instrument Micrometer at the repository call site:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.Callable;

public final class RepositoryMetering {
    private final MeterRegistry registry;

    public RepositoryMetering(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            String operation,
            Callable<T> work
    ) throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return work.call();
        } catch (Exception ex) {
            outcome = classify(ex);
            throw ex;
        } finally {
            Timer timer = Timer.builder(
                "app.nosql.operation.duration"
            )
                .tag("operation", operation)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }

    private static String classify(Exception ex) {
        // Production code needs a bounded error enum:
        // throttle, unavailable, timeout_unknown,
        // condition_false, unexpected...
        return "error";
    }
}
```

This snippet merely illustrates the wrapper; map exceptions per your SDK so `unknown commit` is not conflated with `definite failed`. Also place an end-to-end HTTP timer at the ingress boundary.

### 39.1. What Does This Timer Measure?

If `work.call()` includes driver retries and backoff, the Timer captures **application-observed duration**, not single-attempt server execution time.

### 39.2. Keep Metric Labels Bounded

`operation` should be `findOrder`, `reserveStock`, `createOrder`—never a raw order ID or query string containing PII.

## 40. Prometheus Histograms Before and During Failure

Suppose the exporter publishes classic histogram series:

```text
app_nosql_operation_duration_seconds_bucket
app_nosql_operation_duration_seconds_count
```

p99 over a five-minute window:

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(app_nosql_operation_duration_seconds_bucket[5m])
  )
)
```

Fraction of operations exceeding 500 ms, given a `le="0.5"` bucket:

```promql
1 -
(
  sum by (operation) (
    rate(app_nosql_operation_duration_seconds_bucket{le="0.5"}[5m])
  )
  /
  sum by (operation) (
    rate(app_nosql_operation_duration_seconds_count[5m])
  )
)
```

**Syntax is illustrative**; verify your metric naming convention, classic vs. native histogram support, and actual bucket boundaries.

### 40.1. State Sample Counts and Windows

A p99 computed over 20 observations per minute fluctuates wildly; report sample counts, timeout counts, and estimation method alongside quantiles.

### 40.2. Never Add Layer p99s

Do not sum API p99, pool p99, and DB p99 to deduce total p99. Use a true end-to-end Timer and distributed traces to examine individual request critical paths.

## 41. Testing Post-Commit Timeouts and Idempotency

A failure can happen at the exact moment a primary drops:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java Order API
    participant D as Database
    C->>A: POST /orders idempotencyKey=R100
    A->>D: Insert Order O1001
    D-->>D: Commit according to write policy
    Note over D,A: Primary crash / ACK lost
    A--xC: Timeout / unknown outcome
    C->>A: Retry same R100
    A->>D: Lookup R100 / conditional retry
    D-->>A: O1001 exists
    A-->>C: Return existing logical outcome
```

### 41.1. Correctness Assertion

After the experiment:

```text
countOrdersByOperationId("R100") == 1
```

Also verify order state, inventory/payment side effects, and outbox event IDs according to the business workflow.

### 41.2. Do Not Deduplicate Using Trace IDs

Trace IDs can change across HTTP retries. Always use a stable business operation ID or idempotency key per contract.

### 41.3. Ambiguous Commits Vary by Engine

Some SDKs/drivers provide protocol-level retries for ambiguous transaction commits; do not write unbounded custom retry loops without checking transaction and consistency semantics.

## 42. Measuring Replication Lag After a Node Returns

When a replica is down for 10 minutes, the primary keeps accepting writes. Once back, the node must converge.

Metrics you may need:

```text
replication_lag_seconds
source_revision_minus_replica_revision
pending_hints
pending_log_bytes
streaming_backlog
catchup_bytes_remaining
read_repair_requests
under_replicated_ranges
```

Not every backend exposes the same metrics or a single global `revision`. Pick an **offset, sequence, or version with the right scope**.

### 42.1. Does Zero Lag Always Mean Safe?

A zero lag gauge might cover only a subset of partitions or a replica-local checkpoint. Verify scope, recent updates, and real business reads.

### 42.2. Monotonic Reads

If a user saw Order v9 and is routed to a replica at v7 after failover, state appears to move backward. If business logic requires monotonic reads, tests should verify session minimum versions or appropriate authoritative read routing.

### 42.3. Repair Can Compete with Reads

When the node rejoins, p99 can spike from catch-up I/O. Never declare the service "recovered" merely because an election finished.

## 43. State-Model Verification

To verify correctness during load tests, record an expected ledger of **logical operations**:

```json
{
  "operationId": "RESERVE-T01-R100",
  "orderId": "O1001",
  "requestedQty": 2,
  "expectedTerminalStates": [
    "CONFIRMED",
    "REJECTED_INSUFFICIENT_STOCK"
  ]
}
```

A test harness can:

1. Generate stable operation IDs.
2. Send requests and log attempts/outcomes.
3. On timeout, never assume the operation failed.
4. After the test, read from the authoritative source at appropriate consistency.
5. Compare Order/reservation counts and states.
6. Check for duplicate effects, negative inventory, and version regressions.
7. List any remaining `UNKNOWN` operations for investigation.

### 43.1. Do Not Treat Every Timeout as a Lost Write

If a timeout happens post-commit and a retry with the same ID confirms success, the expected logical state is one success, not two.

### 43.2. Never Replay Writes on Production to "Verify"

Reconciliation and test harnesses must use IDs, audits/projections, and safe read checks—never trigger real financial side effects.

## 44. Testing RPO/RTO via Restore Drills

Yesterday's backup may restore fast yet fail RPO; a minute-old backup may take hours to restore and fail RTO.

An independent drill:

```text
1. Record T0 and seed verification records.
2. Continue write workload.
3. Execute backup/PITR per policy.
4. Pick target restore timestamp T_restore.
5. Restore into an isolated cluster.
6. Verify schemas/indexes/ACLs and data checksums.
7. Confirm pre-T_restore records exist.
8. Verify post-T_restore records per semantics.
9. Run smoke/consistency tests on restored copy.
10. Measure end-to-end restore-to-service-ready duration.
```

### 44.1. Key Milestones

- Timestamp when data committed at source.
- Latest actually available recovery point.
- Time backup artifact finished.
- Time to transfer/copy into the restore environment.
- Time to build indexes or warm caches.
- Cutover/readiness time if required by the plan.

### 44.2. Schemas, Users, and External Systems

Restoring the database is only part of recovery: you may also need secrets, service discovery, tenant permissions, event consumers, caches, and search projections reconfigured. A "database UP" restore does not automatically mean the application is READY.

## 45. Backups Concurrent with Streaming/Rebalance

A complex scenario:

```text
Cluster is moving data ranges to a new node.
Backup simultaneously scans/snapshots ranges.
Application keeps writing continuously.
```

Risks:

- Intense network and disk contention.
- Cluster-wide snapshot lacks a consistent cut if assembled carelessly.
- Backup tries to read a range currently relocating.
- Large log retention / delta buildup.
- Slow recovery after restart.
- Backup job aborts or restarts repeatedly.

### 45.1. Test in Order

1. Benchmark backup independently.
2. Benchmark bootstrap/rebalance independently.
3. If supported and policy permits, run a bounded combined test.
4. Compare against baseline, headroom, and backup validity.
5. Abort immediately if quorum or data safety is at risk.

### 45.2. Should Backups Run During Rebalance?

There is no single answer. It depends on engine, version, vendor guidance, data criticality, and resource budgets. Some engines recommend avoiding overlapping maintenance windows; managed services may isolate impact better. Confirm your exact contract.

## 46. Testing Interrupted Backups

Scenarios:

- Backup worker crashes.
- Storage destination times out.
- Destination runs out of space.
- Authentication key expires.
- Network egress gets throttled.
- Source node loses connectivity.
- Snapshot metadata is missing or corrupted.
- PITR log archiving falls behind retention budget.

### 46.1. Assertions

- Application correctness remains intact.
- Backup job records a clear outcome (`success`/`failure`/`partial`), never a false success.
- Invalid artifacts are never selected as default restore targets.
- Cleanup/retries do not fill up source disks.
- Retry policy and backup schedule do not amplify load unboundedly.
- Alerts fire when fresh recovery points go missing.
- Once the error is fixed, subsequent backups finish and restore cleanly.

### 46.2. Restore Validation Matters

Never conclude a backup is safe merely because upload reached `100%`. Verify manifests/checksums per service protocol and run a restore rehearsal.

## 47. Evaluating Backup Impact on Disk/Network Budgets

Suppose storage delivers 500 MB/s total effective read bandwidth, the app uses 300 MB/s at peak, and the backup tries to read an extra 250 MB/s.

```text
Application peak demand: 300 MB/s
Backup desired demand:   250 MB/s
Total demand:            550 MB/s
Illustrative capacity:   500 MB/s
```

In this simple model, total demand exceeds capacity. Queuing and tail latency can surge sharply.

### 47.1. Bandwidth Is Not the Whole Story

Random disk IOPS, read/write mix, write amplification, compression CPU, network congestion, and storage throttling can all become bottlenecks. Adding MB/s figures is only an early warning check.

### 47.2. Rate-Limiting Backups

Consider:

- Capping concurrent backup workers.
- Throttling snapshot copy bandwidth via supported tooling/service options.
- Scheduling in appropriate off-peak windows.
- Dedicated backup replicas when architecture allows.
- Prioritizing foreground writes and latency SLOs over background tasks.
- Tracking backup completion deadlines so excessive throttling never breaks RPO.

### 47.3. Never Break Backup Schedules Just to Pretty Up p99

If lowering backup frequency pushes RPO past requirements, that optimization is invalid. Revisit capacity, architecture, or scheduling with explicit risk assessment.

## 48. Distinguishing Three Types of "Recovery"

| Recovery Type | When Is It Done? |
| --- | --- |
| **Service response recovery** | API returns to SLO with healthy success rate |
| **Data/replication recovery** | Replicas/shards converge per contract |
| **Backup/recoverability recovery** | Valid restore points meet RPO/RTO |

A cluster may pass HTTP p99 while still missing a redundant replica. Conversely, replication may have caught up while API p99 stays high due to a cold page cache.

### 48.1. Define "Recovered" Explicitly in Reports

Example:

```text
API good-event ratio >= 99.5%
AND p99 read < 500ms
AND p99 write < 800ms
for 5 consecutive minutes
AND no under-replicated critical ranges
AND latest backup point within RPO
```

These are illustrative criteria; ensure metrics are continuous and properly scoped.

## 49. Load Testing Graceful Degradation

A system does not have to maintain 100% speed after losing a third of its data nodes. Yet it must:

- Protect business-critical operations.
- Limit overload via admission control.
- Classify retryable errors cleanly.
- Prevent retry storms.
- Preserve correctness and authorization.
- Return valid responses, `PENDING`, or `UNAVAILABLE` per contract.
- Recover after failures within targets.

### 49.1. Graceful Degradation

Example:

```text
Required: Order lookups and reservation correctness
Optional: Personalized recommendations
```

When a node is lost, shedding recommendation query load can preserve capacity for the Order API.

Never sacrifice inventory, payment, or auth correctness just to keep p99 low.

### 49.2. Failing Fast Can Be Appropriate

Rejecting an unservable request early is often far better than holding a connection for 30 seconds before timing out. However, success/error SLOs must still count those rejections per contract rather than excluding them to flatter metrics.

## 50. Coordinating Retries to Prevent Failover Disasters

A logical request can cross multiple layers:

```text
Browser retry: 2
Gateway retry: 2
Service retry: 3
Driver retry: 2
```

If implemented naively, potential attempts multiply:

\[
2\times2\times3\times2=24
\]

Not every stack hits 24 attempts, but multiplication explains why **cross-layer retry budgets** are critical.

### 50.1. Principles

- One layer owns retries for each error class.
- Preserve operation IDs across attempts.
- Use exponential backoff + jitter.
- Enforce a bounded total deadline.
- Respect throttling signals.
- Never retry validation or conditional conflicts like transient network glitches.
- Place circuit breakers/bulkheads where bottlenecks form.
- Monitor `attempts / logical operation`.
- Never retry non-idempotent reads/writes without an explicit safety policy.

### 50.2. Testing for Retry Storms

Slow a node down instead of killing it, maintain the arrival rate, and watch:

```text
offered RPS
driver attempts/s
server requests/s
retry budget exhausted
pool wait
tail latency
logical successes
```

If driver attempts/s jump 5x while logical successes stay flat, retries are causing load amplification.

## 51. Benchmarks Broken Down by Operation Type

Never blend every operation into one "DB p99" number.

| Operation | On Node Loss | On Node Addition | During Backup |
| --- | --- | --- | --- |
| Point read | Read routing/replica lag | Cold cache/partition moves | Disk contention |
| Range scan | Shard fan-out | Rebalancing ranges | Scan I/O contention |
| Write | Leader/quorum/retries | Replication topology | WAL/checkpoint overhead |
| Conditional update | Conflicts/unknown outcomes | Ownership transfer | Storage contention |
| Transaction | Commit ambiguity/election | Metadata/routing | Snapshot/IO pressure |
| Search query | Shard loss/partial results | Relocation/cold cache | Snapshot I/O |
| Cache GET | Primary failover | Slot migration | Fork/CoW or background work |
| CDC event | Source failover/offsets | Repartition/consumer routing | Log retention/lag |
| Backup | Node unavailable | Moving data | Target behavior and completion |

One change may speed up `GET` while degrading transaction p99. Compare operations against actual business SLOs.

## 52. Consolidated Test Matrix

| ID | Condition | Fault Phase | Expected Policy |
| --- | --- | --- | --- |
| F01 | Healthy baseline | No fault | Standard SLO |
| F02 | One secondary down | Reads/writes ongoing | Quorum/routing per contract |
| F03 | Primary down | Election | No double writes, recovery |
| F04 | One node slow | High RTT | Bounded timeouts |
| F05 | One availability zone down | Correlated failure | Invariants before latency |
| F06 | Node returns | Replica catch-up | Eventual convergence, p99 |
| N01 | Add one data node | Provision/join | No premature speedup claim |
| N02 | Rebalance during peak | Data streaming | Resource headroom preserved |
| N03 | New node with cold cache | Reads | No prolonged p99 regression |
| N04 | Hot partition unchanged | Scale-out | Hotspot clearly identified |
| B01 | Full backup | Healthy mixed load | Valid backup, SLO per policy |
| B02 | Backup from replica | Read-heavy load | Replica lag and query impact |
| B03 | Backup target throttled | Writes | Retries/backpressure |
| B04 | Backup interrupted | Mid-copy | No false success |
| B05 | Backup with node down | Reduced capacity | Per maintenance policy |
| B06 | Restore drill | Isolated cluster | RPO/RTO and data consistency |
| C01 | Backup + rebalance | Concurrent | Only if allowed and safe |

You do not have to run every cell at once. Prioritize faults matching your failure model and business risks.

## 53. Practical Scenario A: Losing a Primary at 3,000 RPS

### 53.1. Assumptions

```text
MongoDB replica set: 3 members across 3 zones
Java Order API: 3,000 offered RPS
Read:Write = 80:20
Point reads + bounded range queries
Stable operation IDs
Business-appropriate write concern
```

### 53.2. Execution

1. Run a 10-minute baseline on a sufficiently large dataset.
2. Identify the primary in the lab.
3. Log `fault_started` and make the primary unavailable via an approved fault method.
4. Hold offered load through the transition.
5. Record election, routing, and SDK attempts.
6. Sustain load while the cluster runs on remaining members.
7. Restore the node.
8. Wait for replication catch-up and API stabilization.
9. Reconcile Orders by operation IDs.
10. Save a phase-by-phase report.

### 53.3. Assertions

- Zero duplicate Orders from retries.
- Zero inventory oversells.
- Latency and timeouts remain within approved budgets.
- Zero ACKed writes lost in violation of the durability contract.
- Pending/unknown outcomes are reconciled.
- Service returns to SLO within the defined recovery window.

### 53.4. Analytical Question

Did peak p99 occur when the primary dropped, during election, during replica catch-up, or while caches warmed? Each answer points toward a different optimization.

## 54. Practical Scenario B: Adding a Data Node

### 54.1. Assumptions

```text
3-data-node cluster.
Dataset exceeds RAM per node.
Steady read/write mix.
Contains a group of hot partitions.
```

### 54.2. Steps

1. Record baseline at 2,000 RPS.
2. Add a node via the authorized admin mechanism.
3. Hold 2,000 RPS during bootstrap/resharding.
4. Track bytes moved, network/disk, and p99/errors.
5. Wait for balancing to complete per contract.
6. Run a load ladder to find new capacity at the same SLO.
7. Compare uniform vs. hot-key workloads.
8. Verify data placement, replica counts, and correctness.
9. Observe recovery if the new node restarts mid-bootstrap in the lab.
10. Document total migration cost.

### 54.3. Right Expectation

A valid finding might be: "adding a node increased steady-state throughput by 18%, though during the 12-minute rebalance p99 rose 50%." Never force linear scaling assumptions from node counts.

### 54.4. Wrong Expectation

"We added 33% more nodes so speed must jump 33% right away." That ignores partitioning, replication, disk/network costs, and cache warming.

## 55. Practical Scenario C: Backing Up During High Load

### 55.1. Assumptions

```text
Cluster serving 2,500 RPS.
20% write volume with varied document sizes.
Full snapshot/export backup to external storage.
```

### 55.2. Steps

1. 10-minute baseline.
2. Start backup and mark timestamp.
3. Maintain controlled reads/writes until backup finishes.
4. Monitor p99 and disk/network/compaction.
5. Check backup status and manifest/checksums per protocol.
6. Monitor 10 minutes post-backup to observe lingering backlog.
7. Restore into an isolated cluster.
8. Verify data, schemas, indexes, and log recovery point.
9. Measure restore-to-ready duration.
10. Conclude against SLO/RPO/RTO.

### 55.3. Assertions

- No data corruption.
- Backup is valid and restorable.
- API SLO stays within maintenance budget.
- Replication lag stays below risk thresholds.
- Backup does not exhaust disk or log retention.
- Post-backup, the cluster returns to normal steady state.

### 55.4. If the Backup Fails to Complete

Record `FAILED` or `PARTIAL`; never treat partially copied bytes as a reliable recovery point until protocol-level validation passes.

## 56. Practical Scenario D: Node Loss During an Active Backup

This is a composite scenario best tested **after** individual scenarios are well understood.

### 56.1. Possibilities

- The node being read for backup fails.
- The backup worker crashes while the database stays healthy.
- The backup target loses network connectivity.
- A backup replica drops while the primary continues accepting writes.
- A leader fails and application failover runs concurrently.

### 56.2. Criteria

- Does the backup resume/retry via a supported mechanism or report failure cleanly?
- Does the application preserve correctness and resilience budgets?
- Are any ACKed writes lost beyond the durability contract?
- Could an inconsistent snapshot accidentally be marked `SUCCESS`?
- Can the backup be restarted without harming production traffic?
- After recovery, does the system still meet RPO/RTO targets?

### 56.3. When to Abort the Experiment

- Quorum or durability reaches unsafe levels per policy.
- Disk/CPU/network exceed safe thresholds.
- Error rate breaches the kill-switch threshold.
- Signs of out-of-scope data corruption/overwrites appear.
- Backup/restore begins impacting systems outside the test environment.

## 57. Anti-Patterns: Measurement Habits That Lead to Wrong Conclusions

| Anti-Pattern | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Measuring only healthy clusters | Misses failover and catch-up | Test before, during, and after |
| `PING` succeeds = available | API may still be failing | User-visible SLO |
| Node UP = recovered | Lag or cold caches remain | Multi-criteria recovery gate |
| Only testing graceful stops | Misses crash ambiguity | Controlled crash, slow, and network faults |
| Testing 1-second node loss | Fails to test sustained reduced capacity | Hold reduced capacity long enough |
| Measuring only successful p99 | Excludes timeouts | Duration by outcome + error rate |
| Averaging per-node p99s | Quantiles are not linear | Merge histograms/sketches |
| Offered RPS = achieved RPS | Generator may be bottlenecked | Track scheduled/sent/completed |
| Closed-loop always fits bursts | Coordinated omission | Pick the right arrival model |
| Timeout means uncommitted write | ACK may have been lost | Stable operation IDs/lookups |
| Raising retries to fix availability | Amplifies load on weak clusters | Bounded retries and admission control |
| Lowering consistency to lower p99 | Can break business correctness | Hold invariants constant |
| N+1 nodes guarantee N+1 capacity | Hot partitions/replication exist | Benchmark after rebalance |
| Adding node boosts RPS instantly | Bootstrap competes for I/O | Measure during and after |
| Adding nodes fixes a hot key | Key stays hot | Fix data model / access pattern |
| Ignoring data movement metrics | Hides rebalance cost | Track bytes/IO/stream backlog |
| Only checking cluster-wide avg CPU | Hides disk/hot-shard saturation | Per-node max and distribution |
| Backup completed = recoverable | Restore may fail | Run restore drills |
| Replica backups are free | Causes lag and read impact | Measure full impact |
| Incremental backups are always light | Deltas/logs can be huge | Inspect implementation |
| Off-peak backups need no testing | Maintenance/failover can collide | Budget resources |
| Skipping post-backup measurement | Compaction/backlog lingers | Measure recovery window |
| `GREEN` cluster = normal p99 | Cache/shard warmup continues | User metrics + cluster state |
| Raw IDs in metric labels | High cardinality / PII | Bounded tags |
| Tiny few-KB test datasets | No disk/compaction pressure | Production-like dataset |
| One benchmark run proves enough | Noise and background tasks vary | Repeated runs |
| Testing restore over production | Risk of overwriting live data | Isolated restore environment |
| Fault injection without kill switches | Uncontrolled blast radius | Safety gates |
| Stopping test once node boots | Misses repair/catch-up | Track convergence |
| Treating SLA as p99 alone | Correctness/availability matter too | Multi-dimensional SLOs |
| Using Search as source oracle | Projection may lag | Verify authoritative source |

## 58. Runbook: Node Loss Causes Sudden p99 Spike

1. Identify fault type and node role.
2. Check whether surviving nodes still maintain quorum/replicas.
3. Inspect topology and leader election timelines.
4. Measure HTTP error/timeout rates and good-event ratios.
5. Check driver retries, server selection, and pool waits.
6. Inspect per-node CPU, disk, network, and queues.
7. Check workload mix and hot partitions.
8. Check read/write concern or consistency levels.
9. Triage unknown writes and preserve stable operation IDs.
10. Shed background or non-critical load if necessary.
11. Restore the node per engine/vendor runbook.
12. Track streaming, repair, and replication catch-up.
13. Verify business invariants and outstanding operations.
14. Declare recovery only after both user SLOs and redundancy criteria pass.

## 59. Runbook: Node Added Yet Throughput Does Not Improve

1. Has the new node finished joining or is it still bootstrapping?
2. Is data movement/relocation backlog still draining?
3. Are shards/tokens/slots balanced yet?
4. Does the new node have proper disk, network, CPU, and permissions?
5. Have client topology/discovery tables updated?
6. Have page caches and indexes warmed on the new node?
7. Do hot partitions still map to the same owners?
8. Is the load generator actually reaching target arrival rate?
9. Did error/timeout rates increase after adding the node?
10. Did replication factor or write amplification change?
11. Are untargeted scan/sort queries causing scatter–gather?
12. Re-benchmark after stabilization with the same correctness and dataset.
13. Report throughput at the **same SLO**, not merely peak QPS.

## 60. Runbook: Backup Drives Up p99 or Replication Lag

1. Identify backup type, source node, and target repository.
2. Pinpoint `backup_started`, `backup_finished`, or error timestamps.
3. Compare p95/p99 across read, write, and query classes.
4. Check disk IOPS/latency and network egress.
5. Check compression/encryption CPU, memory, and GC.
6. Check replication lag, compaction, and snapshot/log pressure.
7. Check backup transfer rate, backlog, retries, and target throttling.
8. Lower backup concurrency/rate if policy allows.
9. Do not arbitrarily delete or interrupt recovery artifacts.
10. Evaluate RPO impact before delaying backups.
11. Complete the backup and monitor post-backup recovery.
12. Validate backup manifest/consistency and run a restore drill.
13. Adjust schedules, capacity, or architecture, and record findings.

## 61. Preparation Workflow for a Resilience Game Day

### Step 1 — Pick the Objective

For example: "survive one replica loss while keeping read API p99 under 400 ms and write success above 99.5%."

### Step 2 — Define the Correctness Contract

Order uniqueness, stock invariants, read consistency, ACKed-write durability, and event delivery.

### Step 3 — Map the Topology

Data nodes, shards/replicas, zones, leader candidates, client routes, and backup source/target.

### Step 4 — Lock Workload and Dataset

Offered RPS, operation mix, hot keys, document sizes, cache state, and JDK/driver versions.

### Step 5 — Set Up Instrumentation

End-to-end HTTP timers, driver metrics, per-node DB metrics, backup/movement metrics, logs, and traces.

### Step 6 — Establish Safety Gates

Isolated environment, blast-radius cap, kill switches, backup/restore readiness, and named experiment owner.

### Step 7 — Run Baseline

Confirm cluster stability, sufficient generator capacity, and flowing metrics.

### Step 8 — Inject Fault or Start Maintenance

Record exact conditions and timestamps; avoid varying multiple parameters simultaneously unless testing combinations intentionally.

### Step 9 — Maintain Load Through Transition

Do not stop right after failure; observe reduced-capacity steady state and catch-up phases.

### Step 10 — Recover

Restore the node and let bootstrap, replication, or backup complete per runbook.

### Step 11 — Reconcile

Compare IDs, revisions, ACKed writes, event logs, restore proofs, and security invariants.

### Step 12 — Compute Phase SLOs

Good-event ratios, latency quantiles, errors, throughput, recovery duration, and remaining headroom.

### Step 13 — Repeat

Repeat the scenario multiple times or across load levels; record variance and background factors.

### Step 14 — Decide Next Actions

Upgrade capacity, adjust partitioning, throttle background work, refine routing/retries, or improve backup strategy—never blindly "add nodes" without root-cause evidence.

## 62. Results Report Template

```markdown
# NoSQL resilience benchmark report

## Scope
- Service / endpoint:
- Database product/version:
- Topology & replication:
- Scenario:
- Dataset:
- Workload and cache state:
- Consistency/durability policy:

## Timeline
- Baseline:
- Fault introduced:
- Leader / topology change:
- Node returned:
- Replica/rebalance complete:
- SLO stable:

## Offered vs achieved
- Scheduled requests:
- Actually sent:
- Completed successes:
- Timeouts / errors:
- Dropped generator iterations:

## Performance by phase
| Phase | RPS | p50 | p95 | p99 | Error rate |
| --- | --- | --- | --- | --- | --- |

## Correctness
- Duplicate operations:
- Missing acknowledged writes:
- Stale reads:
- Version regression:
- Unknown outcome backlog:

## Cluster resources
- Max node CPU:
- Disk IOPS / latency:
- Network bandwidth:
- Replication lag:
- Rebalance/stream bytes:

## Backup (if applicable)
- Type / consistency model:
- Start/end:
- Result:
- Restore verification:
- RPO/RTO observed:

## Conclusion
- SLO PASS/FAIL:
- Failure mode:
- Root-cause evidence:
- Mitigation:
- Follow-up experiment:
```

Reports must cite **actual measured figures and telemetry sources**, rather than vague remarks like "pretty fast" or "minimal impact."

## 63. Pre-Publication Checklist

- [ ] Measured at the API boundary, not just the database server.
- [ ] Offered, sent, and completed traffic separated cleanly.
- [ ] Workload arrival model matches test intent.
- [ ] Timeouts and failed requests included in reports.
- [ ] p50/p95/p99 and SLO threshold exceedance reported.
- [ ] Histogram buckets and sample counts documented clearly.
- [ ] Dataset is large with realistic key distribution.
- [ ] Reads, writes, conditional writes, and queries tracked separately.
- [ ] Consistency and durability policies held constant.
- [ ] Hot-key / large-partition scenarios included.
- [ ] Healthy baseline, fault, degraded steady-state, and recovery covered.
- [ ] Both node-down and slow-node tested as needed.
- [ ] Leader election and topology markers annotated.
- [ ] Per-node/shard CPU, I/O, network, and queue metrics collected.
- [ ] Driver pool, retry, timeout, and discovery metrics captured.
- [ ] Unknown write outcomes classified and reconciled.
- [ ] No duplicate side effects or data version regressions.
- [ ] When adding nodes, both bootstrap and post-rebalance measured.
- [ ] When adding nodes, verified hotspots do not vanish magically.
- [ ] Backup type and consistency cut clearly defined.
- [ ] Backup success paired with restore verification.
- [ ] RPO/RTO and backup failure behavior documented.
- [ ] Post-restore/catch-up observed, not just `PING`.
- [ ] Fault-injection abort and rollback controls verified.
- [ ] No unapproved destructive faults run in production.
- [ ] No raw keys or PII placed in metric labels.
- [ ] Phase variations and repetitions reported.
- [ ] Root-cause conclusions backed by telemetry, not guesswork.

## 64. Practice Exercises

### Exercise 1 — N+1 Capacity

A 3-node cluster splits load evenly. One node goes down while total traffic stays constant.

**Question:** What is the average load multiplier on each surviving node under the simple model?

**Hint:** \(3/2=1.5\), roughly a 50% increase; in reality, replication overhead and imbalance also apply.

### Exercise 2 — Leader Failover

A `POST` times out right as the primary changes, though the server may have committed.

**Question:** Should you retry with a brand-new Order ID?

**Hint:** No; preserve the operation ID and verify outcome.

### Exercise 3 — Success-Only p99

90% of requests return in 20 ms, while 10% time out after 5 seconds.

**Question:** Is success-only p99 trustworthy for user experience?

**Hint:** No; failures were excluded from the sample population.

### Exercise 4 — Graceful Stop vs. Crash

Graceful primary maintenance takes 1 second while power loss disrupts service for 20 seconds.

**Question:** Is this a contradiction?

**Hint:** No; failure detection, cleanup, and election paths differ.

### Exercise 5 — Slow Node

A node replies after 3 seconds instead of dying cleanly.

**Question:** Why can p99 be worse than when the node stops completely?

**Hint:** Routing continues waiting on the slow node before timeouts/failover trigger.

### Exercise 6 — Quorum

RF=3 and one replica is unavailable.

**Question:** Are all operations guaranteed to keep succeeding?

**Hint:** Depends on consistency level, network, placement, coordinator, and engine contract.

### Exercise 7 — MongoDB Replica

Read preference targets a secondary; primary has update v10 while the secondary is at v9.

**Question:** Is low p99 enough if the API requires read-your-writes?

**Hint:** No; freshness/consistency checks are needed.

### Exercise 8 — Cassandra `LOCAL_QUORUM`

One node in the local DC goes down while surviving nodes still satisfy replicas for certain keys.

**Question:** What should be measured?

**Hint:** Quorum success rate, `Unavailable` vs. `Timeout`, coordinator metrics, hints/catch-up.

### Exercise 9 — Redis Async Replication

A cache primary ACKs `SET` and then crashes before the replica receives it.

**Question:** Can the promoted replica lack that value?

**Hint:** Yes, depending on replication/durability contract; refill the cache from the source of truth if it is a projection.

### Exercise 10 — Search Shard Recovery

A Search data node drops and the cluster relocates shards.

**Question:** Can HTTP 200 return alongside partial shard failures?

**Hint:** Yes, depending on API/config; inspect response body and shard status.

### Exercise 11 — Managed DynamoDB

A team wants to kill an AWS "DynamoDB node" for benchmarking.

**Question:** Does that match customer-manageable controls?

**Hint:** No; inject faults at the API/network boundary, test throttling, and use service-supported scenarios.

### Exercise 12 — Adding a Node

Scaling from 3 to 4 nodes makes p99 climb during the first 15 minutes.

**Question:** Possible causes?

**Hint:** Data streaming, cold cache, compaction, routing updates.

### Exercise 13 — Hot Key

One partition key handles 70% of writes; adding a node yields no improvement.

**Question:** Why?

**Hint:** The logical key/owner bottleneck was never split.

### Exercise 14 — Throughput

Offered 5,000 RPS, sent 3,000, completed 2,800.

**Question:** Does this prove the system handles 5,000 RPS?

**Hint:** No; the load generator failed to offer full load.

### Exercise 15 — Coordinated Omission

The load client waits for a response before sending the next; the server pauses for 4 seconds.

**Question:** What is missing from the results?

**Hint:** Scheduled arrivals that should have occurred during the stall.

### Exercise 16 — Post-Recovery

The node is `UP`, yet p99 stays elevated due to catch-up.

**Question:** Has the recovery SLO been met?

**Hint:** No, if the SLO requires stable user-facing latency.

### Exercise 17 — Backup vs. RPO

Full backup every 24 hours, 5-minute RPO target, no PITR/logs.

**Question:** Is that sufficient?

**Hint:** No; nearly 24 hours of data since the last backup could be lost.

### Exercise 18 — Backup vs. RTO

Backup is valid yet restore takes 5 hours against a 30-minute RTO target.

**Question:** Does the system meet RTO?

**Hint:** No.

### Exercise 19 — Logical Export

`export all documents` runs alongside peak traffic.

**Question:** Which resources should be monitored?

**Hint:** Source scans/IOPS/CPU/network, p99, and replica lag.

### Exercise 20 — Secondary Backup

Backup avoids the primary yet secondary lag climbs.

**Question:** Is it true the backup has "zero system impact"?

**Hint:** No; secondary reads and convergence are impacted.

### Exercise 21 — Backup Bytes

Backup reports 100% uploaded, without any restore check.

**Question:** Can we declare it a valid recovery point?

**Hint:** Need manifest/consistency verification and a restore check.

### Exercise 22 — Multi-Shard Snapshot

Shards are snapshotted at different instants while a transaction updates multiple shards.

**Question:** What is the risk?

**Hint:** No cluster-wide consistent cut if the snapshot mechanism is uncoordinated.

### Exercise 23 — Backup Target Unavailable

Object storage times out; the backup job retries endlessly and fills local disk.

**Question:** What safeguards are needed?

**Hint:** Bounded retries, disk thresholds, alerts, and retention/cleanup policies.

### Exercise 24 — Restoring Into Production

A developer suggests testing restore by overwriting the production DB.

**Question:** What is the safer way?

**Hint:** Restore into an isolated environment, verify thoroughly, and reserve production changes for approved DR plans.

### Exercise 25 — Summing Layer p99s

API p99 is 300 ms, DB p99 is 100 ms, network p99 is 50 ms.

**Question:** Can they be added up to 450 ms?

**Hint:** No; quantiles do not add linearly.

### Exercise 26 — Retry Storm

HTTP intents stay at 2,000 RPS while driver attempts jump from 2,100 to 10,000/s after failover.

**Question:** What should you investigate?

**Hint:** Retry amplification, connection timeouts, and admission/backoff policies.

### Exercise 27 — Headroom

All three nodes run at 85% CPU at peak; one node fails.

**Question:** What is the capacity risk?

**Hint:** The two surviving nodes can overload; measure failure-mode headroom.

### Exercise 28 — Backup During Rebalance

A new node is bootstrapping while backup copies large datasets.

**Question:** What can happen?

**Hint:** I/O and network contention, plus snapshot consistency challenges.

### Exercise 29 — Experiment PASS?

p99 stays under 500 ms, yet several ACKed writes vanish after failover.

**Question:** PASS or FAIL?

**Hint:** FAIL whenever durability or invariants are violated.

### Exercise 30 — Complete Design

A Java API uses a MongoDB sharded cluster as source of truth, Redis cache, OpenSearch read model, and outbox/CDC. Peak is 4,000 RPS with nightly backups. You need to:

- Measure p50/p95/p99 on primary loss.
- Test adding a shard/data node and rebalancing.
- Test backup overlapping a write burst.
- Verify zero duplicate/lost Orders and no stale reads beyond contract.
- Protect source and backends from retry storms.
- Verify restores meet RPO/RTO.

**Hint:** Build a manifest and phased timeline, stable operation IDs, API/driver/cluster/CDC metrics, offered vs. achieved tracking, fault-injection safety gates, snapshot+restore drills, authoritative verification, and a PASS/FAIL report spanning latency, availability, and correctness.

## 65. References and Further Reading

When implementing, always consult official documentation for your **exact product, version, and deployment mode**:

- MongoDB replication: https://www.mongodb.com/docs/manual/replication/
- MongoDB backup methods: https://www.mongodb.com/docs/manual/core/backups/
- Apache Cassandra operations: https://cassandra.apache.org/doc/latest/
- Redis Cluster specification: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
- Redis persistence: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Elasticsearch shard recovery: https://www.elastic.co/docs/
- OpenSearch documentation: https://docs.opensearch.org/
- DynamoDB backup and restore: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html
- DynamoDB monitoring: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/monitoring-cloudwatch.html
- Prometheus histogram practices: https://prometheus.io/docs/practices/histograms/
- Micrometer: https://docs.micrometer.io/micrometer/reference/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- k6 load testing: https://grafana.com/docs/k6/latest/
- Chaos engineering principles: https://principlesofchaos.org/

These links point to upstream references; syntax, metrics, and backup/failover guarantees vary across versions and managed offerings. Test examples, code, and thresholds here do not replace capacity planning, change approvals, or testing in production-like environments.

## 66. Conclusion

**NoSQL load resilience is not demonstrated solely when every node is healthy.** A cluster can run fast in steady state yet slow down or break correctness when a primary drops, a replica catches up, a new node bootstraps, sharding rebalances, or backups consume disk and network. All three events—**node loss, node addition, and ongoing backups**—shift system resources and coordination dynamics in distinct ways.

A trustworthy methodology splits experiments into **baseline, transition, sustained load, and recovery**, holding offered load, operation mix, consistency contracts, and datasets explicit. Measure **p50/p95/p99 alongside error/timeout rates, actual throughput, retry amplification, per-node resource saturation, replication/rebalance progress, and business correctness**. Keep observing catch-up, cache warming, and backup validity after the fault ends; never declare recovery simply because a node reports `UP` or a backup reports `SUCCESS`.

Ultimately, **never trade data correctness for a flattering p99**. A sound benchmark proves the system preserves committed invariants, handles unknown writes and idempotency properly, holds failure-mode headroom, gains verified capacity after rebalancing, and genuinely restores from backups within RPO/RTO. That is the evidence needed to decide node counts, cluster settings, maintenance windows, and safe production load limits.
