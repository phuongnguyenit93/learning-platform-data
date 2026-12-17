# Availability, Scalability, Recoverability, and Distribution Scope

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish high availability, disaster recovery, and scalability.
2. Explain the roles of replication, failover, backups, and point-in-time recovery.
3. Determine RPO and RTO from business requirements, then use them to compare architectures.
4. Compare scale-up, read replicas, partitioning, sharding, and distributed DBMSs.
5. Identify consistency, latency, availability, and operational trade-offs when systems span multiple machines or regions.
6. Propose how to select a deployment scope suited to workload, growth, budget, and operational capacity.

This lesson belongs to the **Solution Selection** chapter of the DATABASE_FUNDAMENTALS module. When selecting a DBMS or data architecture, you must ask more than just how many records the system holds or how fast queries run. You also need to determine how continuously the service must remain available, how much data loss can be tolerated during an incident, how long recovery may take, and whether distributing data across multiple machines or regions is genuinely necessary.

Examples focus on relational database architectures and PostgreSQL for illustration. Concepts like RPO, RTO, HA, replication, and scale-out apply to other DBMSs as well, though implementation details depend on the product and platform.

## 1. Four Architectural Requirements to Separate

A data system is typically evaluated across four questions:

| Requirement | Question to Answer | Example |
|---|---|---|
| **Availability** | When one component fails, can the application continue serving? | A database server fails, and a standby can be promoted. |
| **Scalability** | When users, data, or traffic grow, can the system keep up? | Add CPU/RAM or add read replicas. |
| **Recoverability** | After data loss or severe corruption, how far back and how fast can we restore? | Restore a backup and replay WAL to a point in time. |
| **Distribution** | Does data and processing need to reside on one machine, multiple machines, or multiple regions? | Shard by customer or deploy a multi-region cluster. |

These requirements are related but not synonymous:

- A database with multiple read replicas can scale read traffic, yet may still lack automatic failover.
- An HA cluster can switch to a standby node quickly, yet can still replicate accidental deletes or bad data.
- A good backup enables data recovery, yet does not guarantee uninterrupted service during restore.
- A distributed system can increase processing capacity, yet usually increases complexity in consistency, routing, transactions, and monitoring.

Do not choose an architecture merely because one attribute sounds impressive. First translate business needs into measurable targets.

## 2. Availability: Does the Service Keep Running?

**High availability (HA)** is an architectural approach to minimize the time a service is unusable when a component fails. The goal is typically to detect faults, switch to a standby component, and restore service within an acceptable timeframe.

An HA database architecture may include:

- A primary database accepting writes.
- One or more standby/replica nodes receiving data changes.
- A mechanism to detect primary failure and decide failover.
- A mechanism ensuring only one node holds write authority (fencing/leader control).
- An endpoint or proxy for applications to connect to the current primary.
- A procedure to reintroduce the old node to the cluster after the incident is resolved.

### 2.1. Primary and Standby Model

```mermaid
flowchart LR
    APP["Application"] --> EP["Database endpoint / proxy"]
    EP --> P["Primary: reads and writes"]
    P -->|"WAL / replication"| S1["Standby A"]
    P -->|"WAL / replication"| S2["Standby B"]
    P -. "Primary fails" .-> F["Fault detection and fencing"]
    F --> S1
    S1 -->|"Promote to primary"| EP
```

The application uses a stable endpoint instead of tracking individual node addresses. During failover, the endpoint/proxy updates its target; connection pools must detect broken old connections and establish new ones.

### 2.2. Failover Is More Than Changing an IP Address

A failover procedure must handle:

1. Detecting that the primary is no longer operating or no longer eligible to lead.
2. Determining which standby is sufficiently up-to-date and eligible for promotion.
3. Preventing the old primary from continuing to accept writes (fencing).
4. Promoting the standby to become the new primary.
5. Switching the endpoint/proxy and allowing applications to reconnect.
6. Verifying writes/reads, replication, and dependent components.
7. Handling the old node before rejoining it as a standby.

If the old primary can still accept writes after a standby is promoted, two nodes may accept independent changes simultaneously. This is **split-brain**, risking two conflicting data histories.

Fencing can rely on infrastructure controls such as powering off or isolating the old machine, revoking storage/network access, leases, or quorum-based leader election. Simply running a health check and promoting another node without controlling the old primary is unsafe.

### 2.3. Availability Must Be Measured

\[
\text{Availability} =
\frac{\text{Service uptime}}
{\text{Total observation period}} \times 100\%
\]

For example, if over a one-month observation window, a service is unavailable for a total of 30 minutes, uptime is approximately 99.93% (assuming a 30-day month).

Availability levels are often expressed as maximum allowed downtime budgets:

| Availability Target | Approximate Downtime Budget in 30 Days |
|---:|---:|
| 99% | 7 hours 12 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19 seconds |

This is a mathematical conversion, not a vendor SLA commitment. Clearly define how it is measured: whether the database endpoint is reachable, whether the application completes business transactions, and whether planned maintenance is included.

HA also does not guarantee every individual request succeeds. Applications still require timeouts, bounded retries, error handling, and idempotency.

## 3. Replication: Where Are Data Copies Kept?

Replication is the process of propagating data changes from one node or source to one or more target nodes. It can support HA, read scaling, data distribution, or system integration.

### 3.1. Synchronous vs. Asynchronous Replication

| Characteristic | Synchronous Replication | Asynchronous Replication |
|---|---|---|
| Commit acknowledgment | Primary waits for standby acknowledgment per configured sync level. | Primary can acknowledge commit without waiting for standby to apply changes. |
| Write latency | Can be higher due to network and standby waits. | Typically lower. |
| Risk of losing committed transactions on failover | Can be greatly reduced with proper sync mechanisms and promotion. | Can lose transactions that had not yet reached the standby. |
| Network/standby fault tolerance | Commits can slow down or block if no standby satisfies the sync condition. | Primary can continue writing when a standby is temporarily slow or disconnected, depending on configuration. |
| Good fit for | Data with very low loss tolerance accepting latency cost. | Workloads prioritizing write latency and accepting a defined replication lag/risk. |

Synchronous does not mean every node in the system holds an identical copy simultaneously. Check how many standbys must acknowledge, the acknowledgment level (write, flush, or replay), and how the system behaves when standbys are unavailable.

Asynchronous also does not mean data is always lost on failover. If a replica received and replayed all WAL up to the last transaction, no data may be lost; risk arises when the primary fails before the newest WAL reaches the standby.

### 3.2. PostgreSQL Streaming Replication

PostgreSQL physical streaming replication transmits changes as WAL from primary to standby. The standby replays WAL to maintain a copy close to the primary.

Several states and acknowledgment levels should be distinguished:

- **write:** the standby has written received WAL data to the OS.
- **flush:** the standby has flushed WAL to durable storage.
- **replay:** the standby has applied WAL into database state ready to serve queries.

With synchronous replication configured, `synchronous_commit` influences what acknowledgment level the primary waits for. For example:

```sql
SHOW synchronous_commit;
SHOW synchronous_standby_names;
```

Values such as **on**, **remote_write**, and **remote_apply** have different semantics and guarantees. With synchronous standbys, **on** waits until WAL is durably flushed on the standby; **remote_write** only waits until the standby writes WAL to the OS, not guaranteeing storage flush; **remote_apply** waits until the standby replays WAL before confirming commit, which can increase latency further. Values **local** and **off** have different waiting behavior and do not require standby acknowledgment. Read the exact PostgreSQL version documentation and measure impact on real networking/hardware.

### 3.3. Observing Replication

On the primary, you can inspect connected standbys:

```sql
SELECT
    application_name,
    state,
    sync_state,
    write_lag,
    flush_lag,
    replay_lag,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn
FROM pg_stat_replication;
```

Lag fields can be NULL, especially when no new WAL is generated during the measurement interval. Therefore, never conclude a replica is broken from a single metric alone. Combine connection state, LSN, WAL throughput, alerts, and historical trends.

Replication slots retain WAL not yet consumed by replicas or logical consumers, yet an abandoned slot or prolonged consumer lag can accumulate WAL and fill primary storage. Monitor slot status, retained WAL volume, and maintain policies for cleaning up unused slots.

On the standby, you can inspect the gap between received WAL and replayed WAL:

```sql
SELECT
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn,
    pg_wal_lsn_diff(
        pg_last_wal_receive_lsn(),
        pg_last_wal_replay_lsn()
    ) AS bytes_waiting_for_replay;
```

This query measures WAL received but not yet replayed at check time. It does not show total lag from the primary if the standby has not received all WAL yet; compare against the primary's current LSN for a complete assessment.

### 3.4. Replication Does Not Replace Backups

If a user accidentally runs `DELETE` or the application writes corrupted data, that change can replicate to standbys. A replica is a copy of source state, not an independent history for reverting to a good state.

Therefore, combine:

- Replication to maintain a near-real-time copy.
- Backups to recover when data is lost or corrupted.
- WAL archiving/PITR to recover to a point in time before an incident.
- Restore testing to verify backups actually work.

## 4. RPO and RTO: Quantifying Recoverability

Two key targets in HA and disaster recovery design:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as a time span of data.
- **RTO (Recovery Time Objective):** the maximum target time to restore the service after an incident.

Examples:

| Scenario | Target RPO | Target RTO |
|---|---|---|
| Low-criticality internal service | 24 hours | 8 hours |
| Core business application | 5 minutes | 30 minutes |
| Very demanding transactional system | Near 0 per verified design | A few minutes per tested failover capability |

The numbers above are examples to show how requirements are expressed, not universal recommendations.

### 4.1. Reading RPO and RTO Example

Suppose a database fails at 14:00:

- The latest backup was taken at 02:00.
- WAL was archived continuously and can be replayed up to 13:58.
- The service completes recovery at 14:25.

If restore and replay succeed, the recovery point is near 13:58, representing roughly 2 minutes of lost data relative to failure time. Recovery duration is 25 minutes. Actual RPO and actual RTO must be measured from business events and when the service resumes serving, not inferred solely from backup schedules.

### 4.2. RPO/RTO Affect Cost

Lower RPO typically demands:

- Frequent or synchronous replication.
- Continuous and durable WAL shipping and storage.
- Standby infrastructure capable of fast ingestion.
- Highly reliable fault detection and switching mechanisms.

Lower RTO typically demands:

- Warm standbys or pre-provisioned recovery environments.
- Automated failover/restore.
- Fast-switching endpoints.
- Runbooks, on-call staff, and regular drills.

Very aggressive targets can increase infrastructure, network, operational, and complexity costs. Choose according to the business impact of downtime and data loss.

## 5. Backups, PITR, and Disaster Recovery

Disaster recovery (DR) is the plan to restore service after major incidents such as losing an entire infrastructure region, severe storage failure, security incidents, or operational mistakes affecting multiple nodes.

### 5.1. Common Backup Types

- **Logical backup:** exports schemas and data as logical objects, e.g., via `pg_dump`. Useful for migrations, selective objects, or partial restores; restore times can be long for large databases.
- **Physical/base backup:** copies database storage structures at the physical level, fitting full-cluster recovery and WAL replay.
- **WAL archive:** saves WAL segments to replay changes after a base backup.
- **Storage/volume snapshot:** captures storage state using supported consistency mechanisms; requires understanding quiesce requirements, crash consistency, and WAL integration.

Not every file system snapshot is a valid database backup. Use procedures supported by the DBMS and platform, and test restores.

### 5.2. Point-in-Time Recovery (PITR)

PITR enables recovering a database to a target point in time by:

1. Selecting a valid base backup created before the target recovery time.
2. Restoring the base backup into the recovery environment.
3. Providing a continuous sequence of WAL from the backup point to the target point.
4. Replaying WAL up to the selected time or transaction.
5. Opening the database in recovery state and verifying data.
6. Switching applications to the recovered environment after verification.

Conceptual configuration example in PostgreSQL:

```text
restore_command = 'cp /archive/%f %p'
recovery_target_time = '2026-12-15 10:30:00+00'
recovery_target_action = 'pause'
```

This is an illustrative example; paths, WAL retrieval, permissions, and recovery parameters depend on the environment and PostgreSQL version. Do not use a plain copy command if the archive requires authentication, decryption, or downloading from object storage.

### 5.3. The 3-2-1 Backup Rule

A common principle to reduce the risk of losing backup copies:

- Keep at least 3 copies of data (including the primary copy).
- Store on at least 2 different media types or independent failure domains.
- Keep at least 1 copy in an off-site geographic location or outside the primary failure domain.

You can add immutable/offline backups to reduce the risk of deletion or encryption alongside production. What matters is verifying permissions, encryption, lifecycle, and restore capability—not merely counting copies.

### 5.4. Restore Testing

An untested backup is merely an assumption about recoverability.

Periodically:

- Restore into an isolated environment.
- Verify integrity and connectivity.
- Reconcile critical business totals.
- Measure restore duration and compare against RTO.
- Determine the recovered data point and compare against RPO.
- Verify encryption keys, credentials, and runbooks.
- Record errors and resolution times.

Backups must be monitored for both creation and restoration. A backup job marked successful that is missing WAL or decryption keys still fails requirements.

## 6. Scale-Up: Vertical Scaling

Scale-up (vertical scaling) means increasing resources on a single database machine or node:

- Faster CPUs or more cores.
- Larger RAM to increase cache and processing capacity.
- Storage with higher IOPS/throughput.
- Faster networking.

Advantages:

- Simple architecture with fewer distributed components.
- No need to split data or route across shards.
- Transactions and joins within one database remain easy to manage.
- Can be a sensible optimization step while the workload fits within one node's limits.

Limitations:

- Hardware limits and higher costs at upper tiers.
- A large single node can still be a single point of failure requiring a standby.
- Upgrades may require downtime or switchovers.
- Does not solve every issue such as bad queries, lock contention, or poor schema design.

Before scaling up, measure CPU, RAM, cache hits, I/O, lock waits, connection counts, and query plans. If the bottleneck is a query scanning too many rows, adding RAM/CPU may only mask the problem temporarily.

## 7. Scale-Out: Horizontal Scaling

Scale-out (horizontal scaling) adds nodes to distribute traffic or data. There are multiple approaches, each addressing a different limit.

### 7.1. Read Replicas

One primary accepts writes and one or more replicas serve read queries:

```mermaid
flowchart TD
    APP["Application"] --> ROUTER["Read/write routing"]
    ROUTER -->|"INSERT / UPDATE / DELETE"| P["Primary"]
    ROUTER -->|"SELECT tolerating stale reads"| R1["Read replica A"]
    ROUTER -->|"SELECT tolerating stale reads"| R2["Read replica B"]
    P -->|"Replication"| R1
    P -->|"Replication"| R2
```

Read replicas fit when a workload is read-heavy and tolerates some replication lag. They do not automatically scale write capacity because most writes still go through the primary.

Issues to address:

- Replica lag causes reads to return older data than the primary.
- Queries reading right after a write may miss newly written data (read-after-write).
- Long reports can compete for resources with other read queries on replicas.
- Applications must route queries appropriately and handle temporary replica unavailability.

For business flows needing to read just-written data, read from the primary or wait for a replica to replay up to a target LSN/confirmation token. Do not offload every `SELECT` to replicas without checking consistency requirements.

### 7.2. Partitioning Is Not Sharding

Partitioning splits a logical table into physical partitions by range, list, or hash. In a typical PostgreSQL cluster, partitions still belong to the same database cluster and share server resources.

Partitioning can help:

- Restrict queries to relevant partitions (partition pruning).
- Manage retention by detaching/dropping partitions.
- Organize data by time or value groups.
- Reduce maintenance scope for certain workloads.

However, partitioning alone does not distribute data across multiple machines. It does not automatically create extra CPU, RAM, or independent write capacity.

### 7.3. Sharding

Sharding splits data into pieces residing on multiple database nodes. Each shard manages a portion of keys or data ranges.

Example:

| Shard | Customer Key Range |
|---|---|
| Shard A | `customer_id` from 1 to 1,000,000 |
| Shard B | `customer_id` from 1,000,001 to 2,000,000 |
| Shard C | `customer_id` from 2,000,001 to 3,000,000 |

This is only a range-splitting example; in practice, hash or consistent hashing can be used to reduce load skew.

Advantages:

- Can distribute data and write load across multiple nodes.
- Increases total capacity and processing power when well partitioned.
- Can place data closer to corresponding regions or user groups.

Costs and risks:

- Requires a stable shard key that distributes evenly and matches queries.
- Queries lacking the shard key may have to fan out to multiple shards.
- Cross-shard joins and transactions become more complex.
- Global uniqueness, foreign keys, and sequences may require custom design.
- Rebalancing and moving shards carry operational risk.
- One hot shard can become a bottleneck even when total cluster resources remain free.

Do not shard merely because a database is large. First examine partitioning, indexing, query design, connection pooling, read replicas, scale-up, and actual platform limits.

## 8. Distribution Scope: Single-Region, Multi-Region, and Global

Deployment scope impacts latency, fault tolerance, network cost, and data requirements.

| Scope | Description | Key Trade-Offs |
|---|---|---|
| Single node | One database machine, with separate backups. | Simple and low internal latency, but downtime if the node fails. |
| Single region, multi-node | Primary/standby or cluster within one region/availability zone. | Better node fault tolerance; still exposed to region-wide outages. |
| Multi-region | Replicas or DR site in another geographic region. | Improves regional recoverability, but adds network latency and data transfer costs. |
| Multi-region active | Multiple regions serving reads/writes or processing data near users. | Requires resolving consistency, write conflicts, routing, and data ownership. |

### 8.1. Cross-Region Replication

Placing a standby in another region protects against certain full-region outages. However, geographic distance increases latency; cross-region synchronous replication can slow commits significantly.

Some systems choose:

- Synchronous within a nearby region/zone to minimize data loss on node failure.
- Asynchronous to a DR region to keep write latency low.
- Independent backups in another location to recover if replication also carries corrupted data.

The choice depends on acceptable RPO/RTO and cost.

### 8.2. Active-Active and Data Conflicts

In an active-active architecture, multiple nodes or regions can accept writes. If two sites update the same entity concurrently, the system needs conflict resolution rules:

- Write ownership by region or data owner.
- Versions/vector clocks or version metadata.
- Business priority rules.
- Data merging if operations are commutative/mergeable.
- Conflict resolution queues or manual intervention workflows.

Last-write-wins strategies can drop valid updates if timestamps or ordering do not accurately reflect business intent. Active-active should be chosen only when availability/geographic benefits justify conflict-handling complexity.

## 9. CAP and Consistency in Distributed Systems

CAP describes a fundamental trade-off when a distributed system experiences a **network partition** (some nodes cannot communicate with others):

- **Consistency (C):** read/write operations obey a defined consistency model; in CAP interpretations this usually refers to linearizability.
- **Availability (A):** every request to a non-failing node receives a response, even if not the latest data.
- **Partition tolerance (P):** the system continues exhibiting defined behavior when the network splits.

In real distributed environments, you cannot assume the network works perfectly at all times. When a partition occurs, a system must decide whether to reject/block certain operations to protect consistency, or keep serving with the risk of stale data or conflicts.

CAP does not mean simply picking any two of three properties. Partition tolerance is a failure condition that must be accounted for; the real trade-off is what level of consistency and availability is prioritized during a partition, for which operations, and at what scope.

Examples:

- Account balances must prevent two regions from confirming charges exceeding the balance. The system may reject or wait when consistent state cannot be confirmed.
- News feeds or view counters can accept lagged data and merge later.
- User profiles can permit reading the nearest replica, yet need clear rules for concurrent updates.

Beyond CAP, distinguish:

- **Strong consistency:** reads observe update ordering under the committed strong model.
- **Eventual consistency:** if new updates cease and sync completes, replicas eventually converge.
- **Read-your-writes:** users read changes they themselves just wrote.
- **Monotonic reads:** readers never step backward to an older version after seeing a newer version.

Applications must describe consistency requirements in business terms, rather than using the word "consistent" vaguely.

## 10. Quorums and Multi-Replica Acknowledgments

Some distributed systems use quorums to decide reads/writes across a sufficiently large set of nodes.

With $N$ replicas, a system may require:

- Write quorum $W$: number of replicas required to acknowledge a write.
- Read quorum $R$: number of replicas participating in a read.

In a simple quorum model, $R + W > N$ ensures the read node set and write node set overlap. This helps read at least one replica with a newer update, though final guarantees still depend on the algorithm, versioning, concurrent write handling, membership, and failure model.

Do not treat a standalone quorum formula as sufficient proof for every database. Inspect the consistency model and documentation of the specific system.

## 11. Cross-Node Transactions and Distributed Complexity

Within a single database, a transaction can update multiple tables inside one ACID boundary. When data is split across nodes, a business operation may need to update multiple shards or services.

Common options:

- **Distributed transaction / two-phase commit (2PC):** coordinates multiple participants to commit or abort via protocol. Increases complexity and can hold resources when the coordinator or network fails.
- **Saga:** splits the workflow into local steps; each step has a compensating action if a subsequent step fails. Sagas fit when full physical rollback is unnecessary and intermediate states are acceptable to the business.
- **Outbox pattern:** writes business changes and outbound events in the same local transaction, then a worker publishes events to other systems. Consumers must handle events idempotently because events may be redelivered.

For example, a money transfer across two services must ensure money is neither created nor lost. You cannot simply execute two independent `UPDATE` statements on two databases and hope both succeed. You need a protocol or business workflow that handles failures and reconciliation.

If most transactions frequently require cross-shard joins and synchronous updates, it may signal that the shard key or service boundaries are poorly chosen.

## 12. Choosing an Architecture by Workload

Before selecting a solution, create a workload profile:

| Criterion | Questions |
|---|---|
| Data model | Relational, document, key-value, time-series, or hybrid? |
| Read/write ratio | Read-heavy, write-heavy, or balanced? |
| Query patterns | Joins, multi-table transactions, time-based queries, or full-text search? |
| Consistency | Are read-after-write or cross-entity ACID transactions needed? |
| Scale | Current data size and expected growth rate? |
| Latency | Target response times at which percentile and from which regions? |
| Availability | How much service downtime is permitted? |
| RPO/RTO | How much data can be lost and how fast must recovery be? |
| Geography | Must data reside in one region or multiple regions? |
| Operations | Does the team have capability to manage replication, failover, backups, shards, and on-call? |
| Cost | Budget for compute, storage, network, licenses, and staffing? |
| Compliance | Are there requirements for data residency, access, encryption, or retention? |

### 12.1. Reference Architecture Patterns

| Workload | Options Often Worth Evaluating First | When to Go Further |
|---|---|---|
| Small app, relational data, moderate load | One primary, tested backups, good monitoring. | When single-node downtime exceeds targets, add standby/HA. |
| Read-heavy OLTP | Primary + read replicas, suitable caching, indexing, and query tuning. | When write load or capacity exceeds node capability, evaluate sharding/distributed SQL. |
| Write-heavy OLTP on one domain | Optimize transactions, schema, indexes, scale-up, and partitioning. | When the primary hits measured limits, consider write partitioning. |
| Time-ordered event data | Partitioning, retention, archiving, and read replicas for reporting. | When ingestion or analytical queries require multiple nodes, consider distributed systems or a warehouse. |
| Multi-region app | Cross-region primary/replica, regional routing, and DR. | Active-active when business truly requires writes in multiple regions. |
| Complex relational queries | RDBMS with appropriate transactions and joins. | Offload analytical workloads or cache when queries impact OLTP. |

These are starting points for evaluation, not formulas for every organization. Measure with representative workloads and test limits before deciding.

## 13. Decision Example: Sales Application

Suppose the application has:

- Heavy reads on product catalog and order history.
- Writes for orders, payments, and inventory updates requiring consistency.
- Users primarily in one region.
- Business requirement to recover within 30 minutes and lose no more than 5 minutes of data.

An initial design direction might be:

1. Use an RDBMS as the transactional source to support transactions and constraints.
2. One primary accepting writes; a standby in the same region supporting failover.
3. WAL archiving and independent backups for PITR/DR.
4. Read replicas serving historical queries or lag-tolerant reports.
5. Requests needing read-after-write routed to the primary.
6. Monitor replication lag, backup age, restore tests, failover time, and connection errors.
7. Consider sharding only after measurements show the primary cannot handle write load/capacity after optimizing queries, indexes, transactions, and resources.

The 5-minute RPO and 30-minute RTO targets must be verified by testing. If an asynchronous replica can lag by more than 5 minutes during failures, the architecture does not yet meet RPO even if WAL is written every second. If actual restore takes 2 hours, current backups do not yet meet the 30-minute RTO.

## 14. Testing Failover and DR

Do not wait for a real outage to learn how failover behaves. Conduct controlled drills in staging or during approved production windows.

### 14.1. HA Testing

- Simulate primary node disconnection or controlled service stop.
- Verify fault detection does not falsely promote during transient network glitches.
- Verify fencing prevents the old primary from accepting writes.
- Measure promotion time and application reconnection time.
- Check the last committed transaction and data loss level.
- Verify remaining replicas and rejoining the old node.

### 14.2. DR Testing

- Restore backups into an isolated environment.
- Fetch WAL from the archive and perform PITR.
- Verify data at the target timestamp.
- Measure time until the application can serve traffic.
- Verify endpoints, secrets, DNS, permissions, background jobs, and external integrations.
- Document manual steps, wait times, and errors in runbooks.

### 14.3. Failback

Failback is returning service from the standby/DR environment back to the primary environment once the incident is resolved. Determine:

- Which node is currently the authoritative data source.
- How to sync data created during DR back to primary.
- Whether the old node must be rebuilt from the new primary.
- When to switch endpoints and how to prevent two primaries writing simultaneously.
- How to verify data before and after switchover.

Do not turn the old node back on as primary simply because the machine booted up. It may contain stale or conflicting data history.

## 15. Metrics to Monitor

| Group | Metrics or Signals | Meaning |
|---|---|---|
| Availability | Database request success rate, failover time, reconnection time | Measures real service experience. |
| Replication | Replica lag, WAL receive/replay, standby status, replication slots | Detects RPO risk and WAL accumulation. |
| Backup/DR | Last successful backup timestamp, WAL archive gaps, last restore test, restore duration | Verifies actual recoverability. |
| Performance | Query latency, throughput, CPU, memory, I/O, lock waits | Identifies bottlenecks and scaling needs. |
| Capacity | Table/index sizes, storage growth, connection counts | Forecasts when limits will be hit. |
| Distributed workload | Shard utilization, hot keys, cross-shard queries, network latency | Detects uneven load distribution. |

Set alerts based on business targets. For instance, replication lag alerts should tie to RPO; backup alerts should account for schedule and restore duration; capacity alerts should fire early enough to take action.

## 16. Common Mistakes

**Mistake 1 — "Having a replica means having a backup."**  
No. Replicas can receive accidental deletes or corrupted data; independent backups and PITR capability are required.

**Mistake 2 — "Synchronous replication means zero data loss ever."**  
No. Guarantees depend on acknowledgment settings, standby counts, failover procedures, storage faults, and the failure model.

**Mistake 3 — "Failover just means promoting a standby."**  
No. You need fencing of the old primary, endpoint switching, reconnection, and data state verification to avoid split-brain.

**Mistake 4 — "Read replicas speed up writes."**  
No. They primarily distribute read load; the primary still handles writes in typical primary/replica setups.

**Mistake 5 — "Partitioning is sharding."**  
No. Partitioning organizes a table into parts; sharding distributes data across multiple nodes.

**Mistake 6 — "CAP means always picking two of three."**  
No. When a network partition happens, the system must define consistency and availability behaviors per operation type.

**Mistake 7 — "Multi-region is always better than single-region."**  
No. It improves geographic fault tolerance, yet increases latency, network cost, and synchronization complexity.

**Mistake 8 — "Sharding is the first step for large databases."**  
No. Measure bottlenecks and evaluate scale-up, query tuning, indexing, partitioning, and read replicas first.

**Mistake 9 — "A successful backup means it can be restored."**  
No. You must test restores, verify WAL and decryption keys, and measure RPO/RTO.

**Mistake 10 — "Active-active needs no conflict rules."**  
No. Concurrent writes in multiple locations create conflicting updates; data ownership or merge strategies are mandatory.

## 17. Self-Check Exercises

**Question 1.** What is the main difference in goals between HA and DR?

*Suggested answer:* HA minimizes downtime when components fail; DR recovers after major incidents affecting an entire system or deployment region.

**Question 2.** What do RPO and RTO measure respectively?

*Suggested answer:* RPO is acceptable data loss; RTO is the target duration to restore the service.

**Question 3.** Why can asynchronous replication lose some transactions already acknowledged by the primary during failover?

*Suggested answer:* The primary may acknowledge commit before the transaction's WAL arrives or is durably stored on the standby.

**Question 4.** Why can synchronous replication increase write latency?

*Suggested answer:* The primary must wait for standby acknowledgment over the network per the configured sync level.

**Question 5.** Why does a replica not replace backups?

*Suggested answer:* Logic errors and accidental deletes are replicated; backups/PITR provide an independent recovery path.

**Question 6.** What workloads suit read replicas, and what are their limits?

*Suggested answer:* Suitable for read-heavy workloads; can return stale data due to replication lag and do not increase primary write capacity.

**Question 7.** How does partitioning differ from sharding?

*Suggested answer:* Partitioning splits tables into parts within the same database cluster; sharding distributes data across multiple nodes.

**Question 8.** What is split-brain and why is fencing important?

*Suggested answer:* Two nodes both act as primary and accept writes; fencing prevents the old node from continuing to write after failover.

**Question 9.** Why is CAP not simply picking two of three properties?

*Suggested answer:* When a partition occurs, the system must decide whether to prioritize consistency or availability for specific operations; partition tolerance is a failure condition to account for.

**Question 10.** What must be tested to know if backups meet RPO/RTO?

*Suggested answer:* Actually restore and replay WAL, verify the recovered data point, measure recovery time, and compare against targets.

## Summary

Database architecture must begin with requirements for availability, scalability, recoverability, and distribution scope. HA uses replicas and failover to reduce downtime; backups with WAL/PITR protect recoverability; RPO and RTO turn business expectations into measurable goals. Scale-up is usually simpler, read replicas distribute read load, partitioning aids data management, and sharding spreads load across nodes at higher operational cost.

When deploying across multiple nodes or regions, define consistency models, handle network partitions, prevent split-brain, route queries, and manage cross-node transactions. There is no universally strongest architecture for every workload. The right solution meets measured business targets, can be operated by the existing team, and is verified through failover, restore, and representative load tests.
