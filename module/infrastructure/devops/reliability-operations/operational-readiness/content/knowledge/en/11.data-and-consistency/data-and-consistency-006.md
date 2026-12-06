# Assessing the Impact of Replication and Lag Across Replicas

Many production services maintain multiple copies of data to improve fault tolerance, scale read capacity, or bring data closer to users. Replicas may reside on different nodes, zones, data centers, or separate storage platforms. However, having multiple copies does not mean every copy holds identical state at any given moment. When data is replicated asynchronously, replicas receive and apply changes some time after the primary. That delay is called **replication lag**.

Within **DevOps Reliability Operations – Operational Readiness**, teams must evaluate replication lag and its impact on user journeys, data correctness, SLIs/SLOs, failover capability, and recovery procedures. A replica lagging by a few seconds may be acceptable for aggregate reports, yet cause business errors if a user creates an order and immediately reads status from a replica that has not received the change. During failover, a lagging replica can even lose transactions acknowledged by the primary if the system lacks appropriate guarantees.

## How Does Data Replication Work?

Replication is the process of propagating changes from one node or data source to one or more copies. Depending on the technology, changes may be transmitted as transaction logs, change data logs, events, messages, blocks, or object updates.

A simple primary-replica model:

~~~text
                    Write requests
                         |
                         v
                    +---------+
                    | Primary |
                    +---------+
                         |
             change log / replication stream
                  /              \
                 v                v
           +-----------+    +-----------+
           | Replica A |    | Replica B |
           +-----------+    +-----------+
                 |                |
             Read traffic     Read traffic
~~~

The primary accepts writes and streams changes to replicas. Each replica receives, validates, and applies changes via its own mechanism. While transmission or application is incomplete, replicas may return older data than the primary.

Common models:

- **Primary-replica:** one node accepts writes while replicas serve reads or act as standbys.
- **Synchronous replication:** the primary confirms a commit only after one or more replicas satisfy configured acknowledgment conditions.
- **Asynchronous replication:** the primary confirms writes before replicas finish receiving or applying changes.
- **Semi-synchronous or quorum-based:** requires acknowledgment from a subset of replicas, without requiring every replica to complete.
- **Multi-primary / multi-writer:** multiple nodes accept writes; the system must handle conflicts, ordering, and convergence.
- **Cascading replication:** a replica forwards changes to other replicas, adding latency hops and monitoring points.
- **Event/log replication:** changes are emitted as events or log records for consumers to update target systems.

No single model automatically fits every workload. The choice depends on write latency requirements, consistency, fault tolerance, geographic distance, cost, and how applications read data.

## Distinguishing Synchronous and Asynchronous Replication

### Synchronous Replication

With synchronous replication, write operations must wait for one or more replicas to meet acknowledgment criteria before the primary returns a successful commit. Depending on the system, replicas may acknowledge durable log receipt or full change application; these two levels are not equivalent.

Advantages:

- Reduces risk of losing acknowledged data during failover, provided acknowledgment and promotion strictly follow configuration.
- Can provide stronger consistency for reads from confirmed replicas.
- Valuable for data or transactions with high durability demands.

Trade-offs:

- Write duration depends on network latency and response speed of required replicas.
- Slow replicas or network links increase write latency or block commits.
- If quorum cannot be met, the system may degrade or halt writes to preserve data guarantees.
- Synchronous replication across large geographic distances can significantly impact latency SLOs.

### Asynchronous Replication

With asynchronous replication, the primary confirms writes after committing locally without waiting for replicas to apply changes. Replicas update afterward at transport and processing speed.

Advantages:

- Typically lower write latency since there is no wait for distant replicas.
- The service can continue accepting writes even if a replica is slow or temporarily disconnected, depending on architecture.
- Suitable for read scaling, reporting, data tolerating bounded staleness, and certain geographic disaster recovery scenarios.

Trade-offs:

- Replicas can return stale data.
- When the primary fails, a promoted replica may lack the most recent commits.
- Prolonged lag can skew reports, state, and business decisions.
- Requires monitoring, read routing, and read-after-write handling.

### Quick Comparison

| Aspect | Synchronous | Asynchronous |
|---|---|---|
| Write confirmation timing | Waits for replica/quorum acknowledgment conditions | Can confirm before replicas apply changes |
| Write latency | Can be higher, depending on replicas and network | Typically lower |
| Replica freshness | Near-synchronous per chosen acknowledgment level | Can lag; requires measurement and bounds |
| Write availability on replica failure | Can be impacted if that replica is part of required quorum | Generally more resilient, depending on configuration |
| Failover data loss risk | Lower if promotion honors durability guarantees | Can lose unreplicated changes |
| Suitable use cases | Transactions needing high data protection and accepting write latency | Read scaling, reporting, caches, DR, or flows accepting bounded staleness |

Labels like synchronous or asynchronous are insufficient to infer guarantees. Check the specific technology's documentation: does acknowledgment occur on log receipt, log flush, commit, or apply; how many replicas are required; what happens on timeout; and which nodes are eligible for promotion?

## What Is Replication Lag and How Is It Measured?

Replication lag is the delay between when a change is recorded at the source and when that change can be safely observed or used at a replica. A system can exhibit multiple types of lag.

| Lag type | Meaning | Measurement examples |
|---|---|---|
| Transport/receive lag | Changes not yet fully transmitted or received by the replica | Unreceived log position/offset, bytes in flight |
| Apply/replay lag | Replica received changes but has not finished applying them | Received log vs. replayed log; pending transaction count |
| Commit/ack lag | Time spent waiting for replica acknowledgment conditions | Commit time observed at primary |
| Time lag | Estimated time difference of data | Commit time at source vs. readable time at replica |
| Offset/position lag | Difference in log position or sequence | Primary LSN minus replica replay LSN; producer offset minus consumer offset |
| Data freshness lag | Age of the newest readable data at target system | Timestamp age of newest record/event |

Do not rely on a single lag number in multi-layered architectures. A replica may receive logs nearly in sync with the primary yet apply slowly; an event consumer may pull messages quickly yet process and write to the target database slowly. Measure at the exact point data becomes available for queries or business journeys.

### Measuring Lag by Time

If each change carries source and target timestamps, you can estimate:

~~~text
Replication time lag =
  time change becomes readable on replica
  - time change was committed at source
~~~

This measurement depends on clocks across systems. If clock skew or time sync is poor, figures can turn negative or exaggerate lag. Use synchronized clocks, track skew bounds, and prefer timestamps generated by a single trusted source.

### Measuring Lag by Log Position or Offset

For log-based systems, track the gap between the latest position at the source and the position received or applied by the replica. For instance, in databases using a write-ahead log (WAL), distinguish WAL sent, received, flushed, and replayed positions. In streaming systems, consumer lag is typically the offset delta between the latest log offset and the committed or processed offset.

Offset lag does not map directly to seconds. If a producer emits 100 messages/second, a 1,000-offset delta equals roughly 10 seconds at that rate; as producer rate shifts, the conversion shifts. Track offset lag, processing rate, and oldest message age together.

### Measuring Freshness from the User Perspective

A measurement closer to user experience records when a business change is confirmed at the source and when the user can actually read that change via the real read path. Examples:

- A user updates an address—how long until the profile page shows the new address?
- An order is created—how long until the status lookup page sees the order?
- A transaction is recorded—how long until reports and reconciliation reflect it?

This is the freshness/read-after-write latency metric. It is often more informative than internal metrics when replica lag varies across routes, caches, or sync layers.

## Why Replicas Fall Behind

Lag typically builds when change generation outpaces change transport or application. Common causes:

- **Write volume spikes:** transactions or batches generate more logs than transport and apply can handle.
- **Slow network or packet loss:** links between primary and replica face congestion, packet loss, or bandwidth throttling.
- **Replica resource exhaustion:** insufficient CPU, memory, disk I/O, or network bandwidth on the replica to keep up.
- **Long-running transactions:** large or prolonged transactions slow replay or hold resources.
- **Hot partitions/hot keys:** a subset of data receives disproportionate updates, bottlenecking a single worker or shard.
- **Lock contention:** replicas or consumers wait on locks, indexes, or shared resources.
- **DDL or maintenance:** schema changes, vacuuming, index rebuilds, backups, or maintenance degrade apply speed.
- **Competing batch workloads:** reports, exports, backups, or heavy queries contend for I/O with replication.
- **Slow consumer processing:** event handlers call slow dependencies, retry excessively, or write to target databases too slowly.
- **Suboptimal replication settings:** too few workers, parallel apply settings, batch sizes, or bandwidth caps set too low.
- **Replica interruptions:** restarts, network failovers, full disks, or storage errors halting synchronization.

Not every lag spike shares the same cause. Compare log generation rate at the primary, receive rate at the replica, and apply rate. If receive lag climbs, suspect network/transport; if receive keeps up while replay lag climbs, focus on resources and apply capacity.

## Impact of Replication Lag on Data and Users

### Stale Reads and Read-After-Write

A user updates data, yet the next read routes to a replica that has not applied the change. They may see old state and assume the action failed.

For example, a user places an order, the API returns success, yet the order list page reads from a replica lagging by several seconds and omits the new order. If the user clicks submit again, the system may create a duplicate order without idempotency.

Mitigation approaches:

- Read from primary after critical write operations.
- Maintain session affinity or session consistency so post-write reads hit nodes that have seen the change.
- Return a version, commit token, or log position so the client/application waits for the replica to catch up before reading.
- Use bounded staleness: read from replicas only when lag is below a defined threshold.
- Display an "updating" status or explicitly accept delay with users if business rules allow.

### Non-Monotonic Reads

A user may read fresh data on replica A, then have their next request routed to lagging replica B and see older data. This regression is called a non-monotonic read.

Mitigate via session stickiness, token/version-aware read routing, selecting replicas with sufficiently up-to-date log positions, or sending sensitive operations to the primary. Account for load balancers distributing requests across replicas with differing lag.

### Ordering and Cross-Record Relationship Discrepancies

Some flows require multiple changes to become visible in strict order. If target systems apply events out of order or replicas converge unevenly, applications can observe invalid intermediate states.

For example, `OrderCreated` must apply before `PaymentConfirmed`. If consumers process concurrently without ordering by order ID, payment status may arrive before the order record exists. Define the exact scope at which ordering is guaranteed: global, partition, aggregate, or key.

### Reports and Business Decisions Based on Stale Data

Revenue reports, inventory views, limits, or operational dashboards may reflect delayed data. This can be acceptable if users know data freshness, yet unsuitable when reports drive immediate decisions.

For each flow, define a distinct freshness objective—for example, 95% of events appear in the dashboard within 60 seconds. Never apply a single lag threshold to all data merely because they share a pipeline.

### Failover and Data Loss Risk

Under asynchronous replication, the primary may acknowledge a transaction before standby replicas receive or apply it. If the primary fails completely and an unsynchronized replica is promoted, the latest commits may be absent on the new node.

This directly affects Recovery Point Objective (RPO). RPO is the maximum tolerable data loss, typically expressed in time or transaction scope. If replica lag exceeds RPO at failover time, promotion may fail to meet recovery targets.

Failover must also prevent split-brain: two nodes both believing they are primary and accepting independent writes. Require fencing, quorum, leases, or coordination mechanisms ensuring only one valid primary exists. After role transition, prevent the old primary from accepting writes until resynchronized and safely rejoined.

### Impact on Quality Objectives

| Objective | Potential impact |
|---|---|
| Availability | Replica lag or replication failures reduce eligible serving nodes; failovers may take longer |
| Latency | Reading from slow replicas, waiting on consistency tokens, or falling back to primary increases latency |
| Throughput | Applying backlogs, retries, synchronization, or write throttling reduces throughput |
| Correctness | Stale reads, lost updates post-failover, out-of-order events, or multi-writer conflicts |
| Freshness | Dashboards, search indexes, caches, or reporting systems reflect outdated data |
| Durability/RPO | Promoting a lagging replica can lose unreplicated changes |

Replication lag must be treated as a service quality signal, not merely an internal database metric.

## Setting Consistency and Freshness Targets per Flow

Not every flow requires immediate strong consistency. Teams should select guarantee levels based on business impact.

| Flow | Typical requirement | Suggested routing/control approach |
|---|---|---|
| Payment confirmation | Must not report wrong state or double-process | Read from source guaranteeing latest state; use transactions/idempotency and reconciliation |
| Place order and view immediately | Read-after-write within same session | Primary read or session consistency token |
| Catalog lookup | Short staleness acceptable | Replica read if lag is below threshold |
| Analytics dashboard | Eventual consistency with freshness objective acceptable | Track event age and display last-updated time |
| Product search | Delayed index updates acceptable, per business | Track indexing lag and reindex mechanisms |
| Cross-region DR sync | Lag must stay within approved RPO | Monitor lag, alert, and enforce promotion procedures |

Common consistency guarantees discussed:

- **Strong consistency:** after a successful write, reads per contract observe the latest value in guaranteed order.
- **Eventual consistency:** when updates cease and propagation continues, copies eventually converge.
- **Read-your-writes:** a client sees changes it wrote itself.
- **Monotonic reads:** a client never sees data regress to an older version after reading a newer one.
- **Bounded staleness:** data may lag, but staleness is capped by time or version count.

Describe these properties at the API/journey level, not just in database documentation. An API may write to primary, read from replicas, and sit behind a cache; effective consistency depends on all three layers.

## Designing Read Routing and Lag Handling

With multiple replicas, applications or proxies must decide which node serves each read request. Strategies include:

### Reading from Primary for Sensitive Operations

Primary reads observe committed changes on the primary within the primary's own consistency scope. This suits operations needing read-after-write or decisions based on latest state. The trade-off is extra read load on the primary, risking bottlenecks.

### Conditional Replica Reads

Select a replica only when its lag is below threshold or it has applied up to a given log position/token. If no replica qualifies, fall back to the primary, wait within a deadline, or return a meaningful error.

### Session Consistency

After a write, the application retains the version, commit sequence, or session token. Subsequent reads route only to replicas having reached at least that version, or fall back to primary if none qualify.

### Bounded Staleness and Degraded Mode

For flows tolerating stale data, set a maximum freshness limit. When lag exceeds threshold, options include:

- Routing reads back to primary if capacity permits.
- Pausing selected reporting or search queries.
- Displaying the last-updated timestamp.
- Returning temporary unavailability rather than serving overly stale data for critical workflows.
- Throttling writes or tuning batches so replicas catch up.

Falling back to primary requires capacity planning. If all replicas lag simultaneously and all read traffic shifts to the primary, the primary can overload right during a replication issue. Set limits, prioritize critical flows, and test this scenario.

## Monitoring Replication Lag in Production

A useful dashboard separates lag across stages and ties it to user impact.

Metrics to track:

- Time-based replication lag per replica and per region.
- Log/LSN/offset positions at primary versus received, flushed, and applied/replayed at replicas.
- Bytes or events pending transmission and pending application.
- Log/event generation rate versus transport rate and apply rate.
- Age of the oldest unapplied transaction/event/message.
- Replica health, connection states, replication slots, and sync errors.
- CPU, memory, disk I/O, network throughput, and queue depth of primary and replicas.
- Read traffic per replica, stale-read rates, and primary fallback counts.
- Freshness latency of critical business journeys.
- Time until replicas qualify for failover and estimated RPO.

Do not alert on a single fixed lag threshold across the board. Five seconds of lag may be normal for reporting pipelines yet unacceptable for payment status. Tailor alerts by flow, SLO, RPO, and required recovery time.

### Distinguishing Transient Spikes from Growing Backlogs

Lag can spike during a burst and drain once load normalizes. More dangerous is a continuously growing backlog because apply speed stays below change generation rate. The replica falls steadily further behind and may never catch up without load reduction.

Track all of:

- Current lag values and percentiles over time.
- Backlog rate of change (derivative).
- Apply rate relative to change generation rate.
- Estimated time to catch up at current throughput.
- Age of the oldest pending change.

If processing rate exceeds log generation rate over a sustained period, backlog shrinks. If processing rate trails behind, investigate root causes or shed load.

### Severity-Based Alert Design

Illustrative example:

| Severity | Illustrative condition | Action |
|---|---|---|
| Warning | Read replica lag exceeds freshness objective across consecutive windows | Check trends, load sources, and shift sensitive reads to primary if policy allows |
| Critical | Lag exceeds business limits or replica no longer satisfies RPO | Notify service owner/SRE, assess failover readiness, and restrict risky changes |
| Page/Incident | Replication halted, backlog growing uncontrollably, or primary/replica disconnected in critical flow | Trigger incident runbook and escalate |

Time thresholds must derive from real requirements. Add sustained-duration conditions to prevent alert flapping, without delaying alerts when a replica breaches RPO or loses recoverability.

## Diagnosing Rising Replication Lag

An investigation workflow can follow these steps:

### 1. Identify Scope and Lag Type

- Which replicas are impacted: one node, one region, or all?
- Is lag rising at receive/transport, flush, apply/replay, or application freshness?
- Is lag isolated to a specific partition, shard, table, or event type?
- Did it start after a specific change, batch, release, failover, or load event?

### 2. Compare Generation Rate vs. Apply Rate

Inspect write/log generation rate at primary, receive rate at replica, and apply rate. If primary log generation spiked, locate the write source. If receive rate is low, check network, replication connections, bandwidth, or transfer caps. If receive keeps pace while apply lags, inspect CPU, I/O, locks, long transactions, and parallel apply settings.

### 3. Inspect Resources and Competing Workloads

- Replica CPU, memory, disk latency, IOPS, and network.
- Batches, backups, index rebuilds, vacuums, reporting queries, or maintenance.
- Long-running transactions and lock contention.
- Full disks, inodes, replication slots, or WAL retention.
- Changes to worker, parallelism, compression, or bandwidth settings.

### 4. Check Connection State and Replication Errors

Review replication connections, error logs, authentication, certificates, network routes, and agent/consumer health. Check for restart loops, checkpoint failures, schema mismatches, poison messages, or consumer exceptions.

### 5. Assess Impact and Mitigation

Determine which read paths see stale data, whether lag violates freshness objectives or RPO, and whether healthy replicas remain to serve traffic. Mitigations may include throttling batches, capping write bursts, scaling replica resources, tuning workers, or selectively shifting reads to primary. All changes must be evidence-based and reversible.

Never purge WALs, replication logs, or pending messages merely to drop lag numbers. Doing so can prevent replicas from catching up or cause data loss. If a replica must be rebuilt, assess rebuild duration, storage, primary load, and RPO exposure during rebuild.

## Failover, Promotion, and RPO

When the primary fails, the system may promote a replica to become the new primary. Before promotion, check:

- Which replica holds the latest log position and can safely read/write?
- How many primary-committed transactions are missing on that replica?
- How much data or time does current lag represent?
- What is the approved RPO, and is there risk of breaching it?
- Which fencing/quorum mechanism prevents the old primary from accepting writes?
- How will clients, DNS, proxies, or connection pools switch to the new primary?
- How will the old node be resynchronized before rejoining?

Never choose a replica solely by node name or geographic location. Use log position, replication health, and verified promotion policies. If forced to promote a lagging replica, explicitly document potential data loss and obtain approval from the authorized decision-maker.

After promotion:

1. Confirm only one valid primary exists.
2. Verify database/application health and write capability.
3. Verify the latest data received prior to failover.
4. Reconcile indeterminate transactions or events.
5. Update endpoints/service discovery and verify from clients.
6. Re-establish replication from the new primary.
7. Monitor lag, backlogs, SLOs, and business flows.

Replication does not replace backups. Accidental deletes or bad writes replicate to every copy. Maintain independent backups, point-in-time recovery, and restore tests.

## Example: Order Processing Service with Read Replicas

Suppose an order processing service uses one primary database for writes and two read replicas serving the order list page and reporting. The order list requires read-after-write within the user session; reports tolerate up to 2 minutes of staleness. The system uses asynchronous replication.

The team defines these requirements:

| Flow | Freshness target | Behavior when lag breaches threshold |
|---|---|---|
| Place order and view immediately | See newly created order in same session | Read primary or wait for replica to reach session token within deadline |
| Look up older orders | Data no older than 10 seconds | Choose sufficiently fresh replica; bounded fallback to primary |
| Revenue reports | Data at most 2 minutes old | Show last-updated timestamp; alert on breach |
| Cross-region DR replica | Lag must stay within approved RPO | Critical alert and block auto-promotion until state verified |

During peak load, the primary generates WAL faster than replicas replay it. Receive lag stays low, while replay lag climbs to 45 seconds. The order list routes to primary via session consistency; reports continue on replicas showing the last-updated timestamp. Dashboards alert on rising apply backlog and high I/O latency on replicas.

The team discovers a heavy reporting batch running concurrently with replication apply. They throttle reporting queries, add I/O capacity to replicas, and reschedule the batch. Replay rate subsequently exceeds log generation rate, backlog drains, and freshness returns within target. ORR stores test results from running batches during peak hours, alert thresholds, fallback rules, and failover procedure owners.

This example demonstrates that not all read paths need the same consistency policy. Each flow needs its own freshness objective, threshold-breach behavior, and test evidence.

## Testing Replication Impact Before Production

Testing must verify data integrity, latency, routing behavior, and recovery across representative scenarios:

| Scenario | What to verify |
|---|---|
| Normal write load | Replicas keep pace and freshness meets targets |
| Write bursts or large batches | Lag rises within bounds, then backlog drains |
| Cross-region network latency/loss | Replication recovers once network stabilizes; no corrupt data |
| Replica CPU or I/O throttling | Alerts fire before freshness/RPO violations |
| Long transactions or lock contention | Lag is detected and mitigation paths exist |
| Replica restart | Node resynchronizes cleanly and does not serve reads until fresh enough |
| Primary failover | Promotion picks right replica, RPO verified, split-brain avoided |
| Read immediately after write | Read-your-writes holds per policy |
| Replica returns stale data | Application falls back or displays appropriate status |
| Replica rebuild | Rebuild load does not degrade primary past limits |
| Consumer event failures | Retries/DLQs preserve ordering and avoid duplicates |

Inject network delay, severed replication links, I/O caps, or paused consumers in test environments. Use identifiable test datasets to reconcile record counts, ordering, versions, and checksums where appropriate. Tests must define stop criteria and data safeguards; never induce production outages merely to prove fault tolerance without an approved plan.

## Runbook When Replication Lag Exceeds Thresholds

### Step 1: Confirm the Alert

- Identify affected source, replica, region, partition, or consumer.
- Check lag metrics, oldest event age, receive/apply rates, and onset time.
- Identify impacted business flows and SLOs/freshness objectives.
- Check recent changes in workload, schema, network, storage, or replication config.

### Step 2: Assess Impact

- Identify read requests currently routed to lagging replicas.
- Check whether stale reads, read-after-write, or reports are impacted.
- Compare lag against RPO if the replica serves DR.
- Assess whether primary has capacity headroom to absorb partial read traffic.

### Step 3: Isolate Root Cause

- Compare log generation against receive/apply rates.
- Check network, replication connections, and transport errors.
- Check CPU, memory, IOPS, disk latency, locks, and long transactions.
- Check batches, backups, heavy queries, schema migrations, or consumer retries.
- Check WAL/replication slot retention, disk space, and queue backlog.

### Step 4: Mitigate Impact

Per policy, shift freshness-sensitive flows to primary with limits, throttle batches or write bursts, scale replica resources, or tune workers. For flows accepting stale data, display freshness timestamps and avoid using over-threshold data for critical decisions.

Never promote a replica simply to silence a lag alert. Promotion carries data-loss risk and must follow failover procedures, checking log positions, fencing, and RPO.

### Step 5: Verify Catch-Up

- Receive and apply positions close the gap with primary at a steady rate.
- Backlogs and oldest pending change age decrease.
- User journey freshness returns to target.
- No data divergence, duplicates, or out-of-order events occurred.
- Replica is healthy enough to rejoin read or DR pools.

### Step 6: Document and Prevent

Record root cause, duration of breach, peak lag, impacted flows, mitigations, and reconciliation results. Update capacity plans, batch schedules, alerts, consistency policies, or runbooks as needed.

## Evidence Required in Operational Readiness Review

Reviewers should verify:

- Replication topology diagrams showing primary/replicas, regions, log/event streams, and dependencies.
- Synchronous/asynchronous/quorum model along with exact acknowledgment levels.
- Lag metric definitions: receive, flush, apply, offset, time lag, or freshness.
- Freshness objectives and consistency requirements for each business journey.
- Read routing, read-after-write, session consistency, and bounded staleness rules.
- Dashboards tracking lag, backlogs, generation/apply rates, resources, and replica health.
- Alerts tied to SLO/RPO with owners, escalation, and corresponding runbooks.
- RPO, promotion policy, fencing, and evidence preventing split-brain.
- Independent backups, point-in-time recovery, and restore test results.
- Results from load tests, network fault injection, replica restarts, and failover exercises.
- Reconciliation mechanisms for timeouts, failovers, or indeterminate transaction states.
- Residual risks, owners, deadlines, and authorized risk acceptance.

If the team does not know how far replicas have applied, lacks freshness metrics for critical flows, or cannot quantify data loss exposure on promotion, the service lacks sufficient evidence of data fault tolerance. ORR must log gaps, impacts, and pre-launch closure criteria.

## Common Pitfalls

- **Treating every replica as identical to primary:** ignores transmission and apply delays.
- **Measuring only one type of lag:** fails to separate receive lag, replay lag, and user freshness.
- **Treating offset lag as seconds:** ignores producer rates and message age.
- **Routing all reads to replicas:** causes stale reads right after critical writes.
- **Failing over all traffic to primary:** can overload primary when all replicas lag together.
- **Treating synchronous as an absolute guarantee:** overlooks ACK levels, quorum, durability, and promotion policy.
- **Promoting replicas without checking log position:** can lose primary-committed changes.
- **Lacking fencing:** risks split-brain and divergent writes.
- **Failing to test batches during peak hours:** misses CPU/I/O contention causing replicas to fall behind.
- **Confusing replication with backup:** accidental deletes or bad writes replicate to every copy.
- **Lacking freshness objectives:** leaves teams unsure what lag is acceptable to users.
- **Skipping post-failover reconciliation:** misses missing, duplicate, or indeterminate transactions.

## Sustaining Control After Deployment

Service owners must maintain consistency policies and freshness objectives per flow. Database/platform teams manage topology, replication configuration, capacity, and promotion; development teams ensure idempotency, session consistency, and read routing; SRE/operations monitor lag, alerts, runbooks, and drills; product/business owners confirm staleness tolerance.

Re-review when write volume grows, replicas or regions are added, database engines change, batches shift, read traffic reroutes, SLOs/RPOs change, or new event consumers are added. After peak events and incidents, compare projected lag against actuals, pinpoint bottlenecks, and update capacity. After failover, reconcile data and resolve commits or events with indeterminate states.

Assessing replication impact and cross-replica lag helps teams understand which data can be stale, for how long, which flows require fresh reads, and what happens when switching primaries. When topology, consistency policies, freshness objectives, RPO, alerts, and runbooks are verified, replication becomes an operable, reviewable resilience mechanism for ORR.
