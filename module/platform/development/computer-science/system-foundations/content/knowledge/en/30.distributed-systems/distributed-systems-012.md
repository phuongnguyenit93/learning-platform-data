# Scope Boundaries: When One Machine or One Database Is Enough

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect how computers execute programs, manage memory, handle storage, and transmit information to explain performance, synchronization, and reliability. The **Distributed Foundations** chapter explains how multiple machines coordinate, yet before adopting such an architecture, a fundamental question must be answered: does the system genuinely need to be distributed, or do one machine and one database already meet the requirements?

A simple system can be easier to develop, test, deploy, and operate than one spanning multiple services, queues, data replicas, and synchronization mechanisms. Distribution can increase scalability or fault tolerance, but also adds network communication, latency, partial failures, duplicated data, and operational toil. The right decision depends on load, resource limits, availability needs, user distribution, growth rate, and team capability.

## 1. Defining What "One Machine" and "One Database" Mean

In this lesson, **one machine** is a primary compute node running the application or a core set of system capabilities. That machine may run multiple processes, containers, or internal services. Running multiple processes on a single machine does not automatically turn a system into a distributed system.

**One database** is a data management system with one primary write point and one consistent transaction domain for the application. That database may hold multiple schemas, tables, or tenants. A database cluster with multiple nodes, replicas, or physical partitions remains one logical database to the application while already introducing distributed concerns at the deployment layer.

Common deployment layouts:

| Deployment Layout | Characteristics | Primary Complexity |
|---|---|---|
| One machine running app and DB | Few components, local or loopback communication | CPU, RAM, and I/O contention between app and DB; single hardware failure domain |
| One app machine, one DB machine | Isolates application and data resources | Requires networking and managing two machines; DB remains a single write point |
| Multiple app machines, one primary DB | Scales request handling at the application tier | Total connections and query load converge on the DB |
| One primary DB and one standby replica | Improves recoverability or read serving depending on config | Needs replication, replica lag monitoring, and failover procedures |
| Multiple partitioned DBs or data services | Splits load or data ownership | Needs routing, sync, cross-service transactions, and higher operational complexity |

A single physical host can run multiple VMs or containers, yet those workloads still share a hardware failure domain. Conversely, two machines can form a distributed system even when running only one application and one database. Distinguish process count, machine count, write points, and failure domains when describing architecture.

## 2. "Enough" Means Meeting Requirements Within Set Boundaries

One machine or one DB is enough when it meets agreed-upon requirements under expected, predictable load. There is no need to maximize requests per second or eliminate every millisecond of latency; the goal is achieving the service level the product actually requires.

Before choosing an architecture, define:

- **Functionality:** which business workflows the system must execute, and which data must be read or written.
- **Load:** user counts, requests per second, background job volume, data size, and growth over time.
- **Latency:** target response time, typically expressed by percentiles like p95 or p99 rather than averages alone. p95 is the threshold within which 95% of requests finish; p99 uses the 99% threshold.
- **Throughput:** amount of work the system must complete per unit of time.
- **Availability:** acceptable outage duration, recovery time, and tolerated data loss; these targets are often stated via SLOs (Service Level Objectives), RTO (Recovery Time Objective), and RPO (maximum tolerated data loss).
- **Consistency:** which data must be read immediately after writing, and which transactions require atomicity.
- **Geographic scope:** whether users and data sources are concentrated in one region or spread across regions.
- **Operational constraints:** budget, on-call staffing, observability, backups, upgrades, and recovery.

An internal system active only during business hours may tolerate restarts during maintenance windows. A public payment service may require minimal downtime and rehearsed recovery procedures. Two systems with similar traffic can still demand different architectures due to differing availability requirements.

## 3. Signs One Machine Can Serve Well

One machine usually fits when load is moderate, most work executes on the same node, and capacity can grow by upgrading the machine. Favorable indicators include:

1. **Load sits within measured capacity:** CPU, RAM, storage, and network still retain headroom at peak hours.
2. **Latency meets targets:** p95/p99 remain stable, queues do not grow continuously, and tasks finish on time.
3. **Data fits on one storage node:** capacity, I/O speed, cache memory, and backup speed keep pace with data growth.
4. **No need to scale parts independently:** app, workers, and DB do not yet have vastly diverging growth trajectories.
5. **Users are geographically concentrated:** a single deployment region satisfies latency and access needs.
6. **Outage time is acceptable:** a host failure can be handled by restoring from backup or replacing the host within target time.
7. **Transactions need single-DB atomicity:** most business operations execute inside one transaction without coordinating multiple data stores.

For example, an office asset-management app with a few hundred users, moderate transactions, and a recovery target of a few hours can run smoothly on one app host and one DB server. Splitting into multiple services and sharding data up front adds deployment, monitoring, and failure-handling work without commensurate benefits.

## 4. When Is One Database a Good Choice?

A single primary DB usually fits when data is tightly relational, transactions update multiple tables atomically, and read/write load fits within one DB server's capacity.

A centralized database brings clear advantages:

- **Simple transactions:** ACID transactions (atomicity, consistency, isolation, durability) update multiple tables and enforce constraints within one engine.
- **Flexible queries:** joins and aggregations run directly without calling multiple services to stitch results together.
- **Single authoritative data source:** fewer business data copies for the application to reconcile.
- **Centralized backup and recovery:** one backup/restore workflow covers most business data.
- **Simpler operational tracking:** fewer write points, fewer data pipelines, and fewer synchronization mechanisms.

This does not mean a single DB has no limits. CPU, memory, disk space, IOPS, bandwidth, connection counts, locks, and write throughput are all finite. One large table or index can become a bottleneck even before the whole DB exhausts resources. Measure the exact bottleneck before deciding to split data.

## 5. Measure Load Before Adding Machines

Never decide to distribute based solely on registered user counts or a single aggregate request metric. Measure actual load during normal periods, peak traffic, batch windows, and post-release periods.

### At the Application Layer

- Requests per second and concurrent requests.
- p50, p95, and p99 response times per endpoint.
- CPU, memory, garbage collection, or page faults depending on runtime.
- Busy worker counts, queue lengths, and waiting tasks.
- Error rates, timeouts, retries, and rejected requests.
- Processing time by stage, such as authentication, DB queries, external API calls, and response serialization.

### At the Database Layer

- CPU, available RAM, cache hit rate, I/O latency, IOPS, and disk usage.
- Active/idle connections, connection acquisition wait time, and connection hold time.
- Slow queries, lock waits, deadlocks, long transactions, and rollback counts.
- Read/write rates, WAL (write-ahead log) or log generation rate, checkpoints, and backup duration.
- Data size, index size, growth rate, and projected restore time.

### At the Machine and Network Layer

- CPU utilization over time and peak saturation levels.
- Available memory, swap usage, memory pressure, and OOM risk.
- Remaining disk space, read/write latency, and I/O queues.
- Network traffic, transmission errors, inter-component latency, and bandwidth limits.
- File descriptor usage, sockets, and relevant OS limits.

A single point-in-time snapshot can miss brief incidents or periodic spikes. Store time-series metrics, tag by application version, and correlate metrics with logs and traces to pinpoint what slows requests down.

## 6. Estimating Concurrency Needs

Little's Law relates throughput, residence time, and work in progress inside a system:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of tasks being processed or waiting within the measured boundary.
- \(\lambda\) is the completion rate in steady state, e.g., requests per second.
- \(W\) is the average time a task spends within the measured boundary, in seconds.

For example, a service handles 80 requests per second and each request spends an average of 0.15 seconds in the system. The average concurrent requests in flight or waiting is:

\[
L = 80 \times 0.15 = 12
\]

This number does not directly dictate 12 workers or 12 machines. It indicates concurrency scale within the measured scope. If DB wait time jumps from 20 ms to 200 ms, total request duration rises and in-flight concurrency increases even if arrival rate stays constant.

For capacity planning, load-test at expected and burst levels while observing latency and resources. Do not treat 100% CPU as a healthy target: near saturation, a tiny load increase causes queues and latency to spike sharply. Nor should machines be sized by CPU alone; applications may bottleneck on RAM, I/O, DB locks, or networking long before CPU runs high.

## 7. Scaling One Machine Before Distributing

**Vertical scaling** increases a single machine's resources: faster CPUs, more RAM, faster storage, or higher bandwidth. This is often a sensible step while a node can still be upgraded and the current architecture meets requirements.

Before or alongside hardware upgrades, improve efficiency by:

- Optimizing algorithms and data structures to reduce CPU work and memory allocations.
- Adding appropriate indexes, inspecting execution plans, and avoiding queries that scan unnecessary data.
- Paginating results, bounding batch sizes, and avoiding loading entire datasets into RAM.
- Caching read results aligned with consistency policies and freshness bounds.
- Using connection pools, concurrency limits, and shorter transactions.
- Offloading work not required within the synchronous request to bounded background queues or workers.
- Compressing payloads, trimming response sizes, and eliminating redundant external service calls.

Vertical scaling has limits: the largest hardware still has a ceiling, upgrades may require downtime, and one machine remains a single primary failure domain. Yet if one machine meets load and availability goals, adding nodes can create more problems than benefits.

## 8. When Should the Application Be Separated from the DB?

When application and DB run on the same machine, they compete for CPU, RAM, disk, and I/O bandwidth. A spike in one workload can slow down the other. Separating application and DB onto two machines is a component-level horizontal split, even though the DB still has a single write point.

Separation helps when:

- The DB needs predictable RAM or I/O without application workers contending for the same resources.
- The application needs more CPU or independent replicas separate from the DB.
- Separate security, backup, or operational policies are needed for the data tier.
- Application load fluctuates heavily while DB load remains steady, or vice versa.

In return, the application must talk to the DB over the network. Configure timeouts, TLS or private networking, connection limits, connection error handling, and latency monitoring. Splitting onto two machines does not automatically increase DB capacity; it isolates resources and lets each tier be managed independently.

## 9. Signs a Node Is Approaching Its Limits

A node may not have failed yet while nearing operational limits. Key warning signs:

- p95/p99 latency climbs with load even though code and data remain unchanged.
- Queues grow steadily and fail to drain back to normal after peak hours.
- CPU, RAM, I/O, or network stay near saturation for extended windows.
- DB exhibits frequent lock waits, long transactions, or queued connections.
- Backups, restores, migrations, or vacuums fail to finish within allowed windows.
- Every small load bump demands major capacity increases or breaches SLOs.
- Insufficient headroom remains for growth in data, indexes, logs, and backups.

A single high metric alone does not prove distribution is required. High CPU while latency and queues remain well within targets may simply reflect efficient utilization. Conversely, low CPU alongside high DB lock waits still stalls the system. Tie metrics to SLOs and actual workload profiles.

## 10. When Are Multiple Machines or Multiple Databases Needed?

Distribution becomes worth considering when a concrete requirement cannot be met reasonably by optimizing or upgrading a single node. Typical drivers include:

### Throughput Exceeds One Node's Capability

If optimized workloads still exceed one machine's CPU, memory, I/O, or connection capacity, multiple application instances can run in parallel. If the DB becomes the bottleneck, evaluate read replicas, partitioning, or sharding depending on access patterns and data requirements.

### Higher Fault Tolerance Requirements

If a single machine failure causes downtime longer than tolerated, redundancy in another failure domain is required. Options include standby nodes, replication, automatic failover, or multi-zone instances. Redundancy still demands failure detection, role switching, consistency verification, and recovery drills.

### Geographically Distributed Users

If users span multiple regions and latency to one central region fails requirements, edge deployments, regional deployments, or local data copies may be needed. This introduces routing, synchronization, and multi-region write conflict handling.

### Components Needing Independent Scaling

If API serving, image processing, search, and background tasks have vastly different load profiles or resource needs, separating them into distinct services or workers lets each scale on its own terms. In exchange, the system needs network calls, API contracts, retries, timeouts, monitoring, and partial-failure handling.

### Data Size or Write Throughput Exceeds One DB

Once a single DB has been optimized and scaled vertically yet still cannot meet storage size, write throughput, or regional data placement rules, evaluate partitioning or sharding. This carries high cost because applications must track where data lives, cross-partition queries get harder, and multi-partition transactions become complex.

## 11. Intermediate Options Before Sharding

Not every DB bottleneck calls for multiple independent databases. Intermediate steps include:

| Option | Problem Solved | Costs or Limits |
|---|---|---|
| Query and index tuning | Reduces CPU, I/O, and lock duration | Requires workload understanding and index maintenance |
| Scaling DB hardware | Increases single-node capacity | Hardware ceiling and potential downtime |
| Caching | Cuts DB reads for cacheable data | Must manage expiration, invalidation, and stale data |
| Read replicas | Offloads a portion of read queries | Replication lag; unsuitable for reads needing immediate post-write freshness |
| Queues and workers | Decouples background work from sync requests, smooths spikes | Async handling, retries, ordering, and idempotency |
| Single-DB partitioning | Organizes large tables into manageable partitions | Needs partition key selection and skew avoidance |
| Sharding | Splits data and write load across multiple DB nodes | Routing, cross-shard transactions, data migration, operational complexity |

Read replicas do not automatically speed up every query. When applications write heavily or require strict post-write freshness, replication lag can disqualify replicas. Caching does not fit every dataset either; financial balances or inventory counts require explicit consistency policies.

## 12. The Cost of Distribution

Moving from one node to multiple nodes puts the network directly on the execution path. Networks can be slow, drop packets, partition, or make one component unreachable while others keep running. Systems must handle intermediate states and uncertain outcomes.

Recurring challenges include:

- **Communication latency:** calling another service adds latency that compounds across hops.
- **Partial failures:** an API may stay up while a DB, queue, or peer node goes down.
- **Data consistency:** copies may update at different times; reading a replica can return stale data.
- **Cross-service transactions:** workflows spanning multiple DBs are no longer protected by one local transaction.
- **Message duplication and ordering:** messages can arrive late, repeat, or arrive out of order; consumers need idempotency and tracking.
- **Operations:** requires service discovery, configuration, secrets, logging, tracing, metrics, alerting, deployments, and rollbacks across components.
- **Testing:** network faults, failovers, replica lag, and recovery states are harder to reproduce than single-machine tests.

A well-designed distributed system has clear justification for every boundary. Splitting services solely to organize source directories when components must always call each other synchronously and mutate the same data creates network and coordination costs outweighing the benefits.

## 13. Availability Differs from Scalability

These two goals are frequently confused:

- **Scalability:** the system handles more work when adding resources or nodes.
- **Availability:** the system continues delivering service over the required timeframe despite expected failures.

Adding application servers increases throughput without eliminating a single point of failure if all servers depend on one unprotected DB. Conversely, adding a standby DB improves recoverability without necessarily increasing write throughput.

Backups, replication, and high availability are also distinct concepts:

- **Backup** is a copy used to restore data after loss or corruption. Backups do not automatically serve traffic when the primary host fails.
- **Replication** is propagating changes from a source node to target nodes. Replicas may serve reads or act as standbys depending on configuration.
- **Failover** is shifting service to a backup node when the primary can no longer serve. Split-brain—two nodes both believing they are the primary writer—must be prevented.
- **High availability** is the holistic design combining redundancy, failure detection, failover, monitoring, and drills to meet outage targets.

Even a single-DB system needs backups and restore tests. If recovery targets allow hours, backups and restore procedures may suffice. If switching over within seconds or minutes is required, evaluate standbys and failover, which introduces distributed components to the architecture.

## 14. Architecture Selection Decision Framework

Walk through this sequence before adding nodes or splitting DBs:

```mermaid
flowchart TD
    A[Define load, SLOs, and data requirements] --> B[Measure current system]
    B --> C{Breaching SLOs?}
    C -->|No| D[Keep current architecture and continue monitoring]
    C -->|Yes| E[Find specific bottleneck]
    E --> F{Can optimize or scale a single node?}
    F -->|Yes| G[Tune queries, code, cache, or upgrade machine]
    G --> B
    F -->|No| H{Which requirement must be solved?}
    H --> I[Throughput: scale app, read replicas, or partition]
    H --> J[Availability: standby, failover, multiple fault domains]
    H --> K[Geography: regional deployment or data near users]
    H --> L[Load isolation: separate workers or services]
    I --> M[Evaluate consistency, partial failures, and operations]
    J --> M
    K --> M
    L --> M
    M --> N[Load test and rehearse failures]
    N --> O[Weigh benefits against costs]
```

A decision can be captured in a brief table:

| Question | If Answer Is "Yes" | Direction to Consider |
|---|---|---|
| Does one node meet SLOs at peak load and projected growth? | Yes | Keep architecture simple; track resource headroom |
| Can the bottleneck be solved via optimization or upgrades? | Yes | Optimize or scale vertically first |
| Are app and DB contending for resources? | Yes | Separate application and data tiers |
| Is read load alone exceeding capacity? | Yes | Caching or read replicas after checking freshness requirements |
| Does one node failure cause downtime exceeding target? | Yes | Redundancy, replication, and failover |
| Do data size or write rates exceed one optimized DB? | Yes | Evaluate partitioning or sharding |
| Do users across regions need low latency? | Yes | Evaluate regional deployment and data strategy |
| Is the team unready to operate more components? | Yes | Reduce scope, automate, and build capability before expanding architecture |

Decisions should rest on testable hypotheses, such as: "A read replica will lower reporting query p95 because read load drives most of the primary DB's I/O." After deploying, re-measure the same workload to verify the hypothesis. Avoid vague justifications like "the architecture needs to be modern" as reasons to distribute.

## 15. Example: Store Order-Management Application

A store runs an application managing products, orders, and inventory. Each order updates order status and decrements inventory within a single transaction. Users are mostly in one location, peak load is steady, and the current DB meets latency targets.

At this stage, one application and one relational DB can be an appropriate choice. Transactions update orders and inventory atomically; queries join products, orders, and customers; backups run centrally. The team has few components to deploy and monitor.

Later, the store opens an online channel and read traffic surges. First, measure whether reads dominate DB load, optimize queries, and cache catalog data. If heavy reporting reads hurt write transactions, move reporting to a read replica or separate analytics store once acceptable sync lag is agreed upon.

If user growth makes the API tier a bottleneck while the DB still has spare capacity, run multiple application replicas behind a load balancer while keeping one primary DB. Only if write traffic saturates the DB after tuning should partitioning or sharding be evaluated based on partition keys, query patterns, and transaction requirements. Each scaling step addresses a measured limit.

If the store requires uninterrupted operation if the DB host fails, add a standby or HA setup and rehearse failover. That is an availability need, distinct from throughput scaling. Backups remain essential to recover from logic bugs or accidental deletions.

## 16. Mistakes When Deciding to Distribute

- **Splitting services prematurely:** adding deployable units before load, business boundaries, and data ownership are clear.
- **Using user count as the sole metric:** user count reveals nothing about concurrent requests, query patterns, or background load.
- **Equating low CPU with a healthy system:** the app might be waiting on DB locks, I/O, networks, or connection pools.
- **Adding machines without finding the bottleneck:** adding app replicas does not help if every request waits on the same saturated DB.
- **Adding read replicas without accounting for replication lag:** reports or post-write screens may display stale data.
- **Sharding merely to split a big table:** if queries frequently join across shards, coordination overhead can become severe.
- **Treating backups as HA:** backups restore data, but do not automatically take over live requests.
- **Ignoring operational cost:** every new node and service requires monitoring, patching, security, backups, or recovery workflows.
- **Never testing recovery:** un-rehearsed redundancy setups often fail during real incidents.

## 17. Self-Check

**Scenario 1:** An internal app has 200 users, p95 below target, spare CPU and I/O at peak hours, and slow data growth. Should it move immediately to microservices and sharding?

**Hint:** There is no evidence of a limit needing resolution. One app host and one DB can serve well; continuing to monitor load and growth is reasonable.

**Scenario 2:** Multiple app replicas were added yet p99 keeps rising. DB metrics show surging lock waits and slow queries. Why did scaling the app tier fail to fix it?

**Hint:** All replicas share the same DB. Adding replicas can increase concurrent queries and put heavier pressure on the DB. Tune queries, transactions, and concurrency limits before considering data partitioning.

**Scenario 3:** A system has low write throughput yet requires switching to a backup host within one minute if the primary fails. What kind of problem is this?

**Hint:** Primarily an availability and recovery-time requirement, not throughput scaling. Evaluate standby, replication, failover, split-brain prevention, and recovery drills.

**Scenario 4:** An application has users across multiple countries requiring very fast responses in each region. Why can multi-region deployment complicate the problem?

**Hint:** Requires routing to the right region, replicating data, handling sync lag, write conflicts, and cross-region outages. Latency gains must be weighed against consistency and operational costs.

**Scenario 5:** Before adding a read replica, what must be known?

**Hint:** Determine read/write ratio, which queries can be offloaded, read-after-write requirements, tolerated replication lag, primary DB capacity, and how the application selects read targets.

By defining SLOs, measuring load, and pinpointing bottlenecks, learners can choose to stay on one machine, upgrade a node, separate tiers, add replicas, or partition data based on real needs. Distributed systems design begins with recognizing when distribution is unnecessary and accepting new complexity only for measurable gain.
