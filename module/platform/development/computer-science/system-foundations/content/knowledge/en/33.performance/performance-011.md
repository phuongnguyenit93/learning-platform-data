# Vertical Scaling, Horizontal Scaling, and the Limits of Shared Resources

As users, data volumes, or request rates grow, a system can become sluggish, build long queues, or run out of serving capacity. One response is adding resources. You can make a single machine more powerful by upgrading CPU, RAM, or storage capacity; alternatively, you can add more machines to distribute the load. These two approaches are called **vertical scaling** (*scale up*) and **horizontal scaling** (*scale out*).

Adding machines or CPU cores does not guarantee proportional performance gains. A distributed application can still be bottlenecked by a shared database, a global lock, network bandwidth, storage devices, or a single coordination service. When many components contend for a shared resource, waiting and coordination overhead can grow faster than the added capacity.

Choosing the right scaling strategy requires understanding the workload, measuring the true bottleneck, and identifying each resource's limits. The goal is to expand serving capacity while keeping latency, reliability, and cost within acceptable bounds.

## 1. Performance and Capacity Metrics to Measure

Before scaling, clarify what the system needs to improve. Fundamental metrics include:

| Metric | Meaning | Question to Answer |
|---|---|---|
| Throughput | Requests or data volume processed per unit time | How many requests per second does the system complete? |
| Latency | Time from request start until result delivery | How long must a request wait? |
| p95 / p99 latency | Latency thresholds not exceeded by 95% / 99% of requests | Are tail-end slow requests hurting user experience? |
| Utilization | Share of resource time or capacity in use | Are CPU, memory, disk, network, or pools nearing saturation? |
| Error rate | Fraction of requests failing or timing out | Is the system rejecting or failing requests? |
| Cost per request | Resource cost to serve a single request | Is the added capacity worth the cost? |

Throughput and latency relate closely without replacing each other. A system can boost throughput by handling more concurrent requests, yet near saturation, queueing delays cause latency to surge. Average latency can also mask a small cluster of ultra-slow requests, so track percentiles such as p95 and p99.

High peak throughput also fails if recovery from failures takes too long or error rates climb under heavy load. When setting scaling goals, specify throughput, latency, error rate, availability, and cost budgets together.

## 2. Vertical Scaling (Scale Up)

Scaling up increases the capacity of a single host or node using stronger hardware or larger resource allocations. Examples:

- Upgrading CPUs for more cores or higher per-core speed.
- Adding RAM to keep more data in memory and cut slow storage accesses.
- Using storage devices with higher IOPS or bandwidth.
- Upgrading network interface speed or link count.
- Resizing a VM or server instance to a larger tier.

```mermaid
flowchart TB
    A[Initial server] --> B[Upgrade CPU]
    A --> C[Add RAM]
    A --> D[Upgrade SSD / IOPS]
    B --> E[Single node with higher capacity]
    C --> E
    D --> E
```

### Advantages

- Usually preserves the application model and data access patterns; minimal distributed architecture changes needed.
- Avoids much of the network communication, synchronization, and replication overhead across multiple hosts.
- Simpler operations when the application was built for one node or relies heavily on local in-memory state.
- Larger RAM cuts cache misses, while faster storage reduces I/O wait times.

### Limitations

- A single machine faces physical hardware and virtualization platform ceilings. CPU, RAM, and bandwidth cannot scale indefinitely.
- Very large configurations often scale non-linearly in price; one giant host can cost more than commodity hosts totaling equivalent capacity.
- A single host can remain a single point of failure. If hardware, OS, or the primary process stops, the whole service may go down.
- Reconfiguring hardware sometimes requires restarts, workload migration, or maintenance windows.
- Extra cores help little if the application is sequential, lock-bound, or waiting on a shared resource.
- Multi-socket servers introduce NUMA architectures. Remote-node memory accesses, memory bandwidth contention, or suboptimal thread placement can degrade performance below expectations.

Scaling up fits when the bottleneck is an upgradable local resource, the application is hard to distribute, or cross-node coordination overhead outweighs the gains of adding machines. It is also an effective way to defer distributing a small system, provided single-point-of-failure risks are addressed.

## 3. Horizontal Scaling (Scale Out)

Scaling out adds more machines or instances to share the workload. Instead of upgrading one 8-core machine to 32 cores, the system runs four 8-core instances and distributes requests across them.

```mermaid
flowchart TD
    C[Clients] --> LB[Load balancer]
    LB --> A[Application node 1]
    LB --> B[Application node 2]
    LB --> D[Application node 3]
    A --> DB[(Shared database)]
    B --> DB
    D --> DB
```

### Advantages

- Capacity scales incrementally by adding instances as load climbs.
- Workload spreads across machines or fault domains, improving resilience to single-node failures.
- Uses commodity machines and enables elastic autoscaling in cloud or cluster environments.
- Data or tasks can be partitioned for parallel execution across nodes.

### Costs and Challenges

- Requires load balancers, service discovery, health checks, and request routing.
- Data or state must be shared, replicated, or externalized, adding network and synchronization overhead.
- Nodes may briefly observe divergent state; applications must define required consistency guarantees.
- Uneven load distribution overloads some nodes while others sit idle.
- A shared component—database, cache, message broker, or metadata service—can become the new bottleneck.
- Observability, deployment, configuration, security, and debugging grow more complex across many instances and network hops.

Scaling out works best when work divides into relatively independent units, data partitions or replicates cleanly, and coordination overhead stays small relative to the actual work.

## 4. Comparing Both Scaling Approaches

| Criterion | Scale Up | Scale Out |
|---|---|---|
| How capacity grows | Upgrade resources on one node | Add multiple nodes or instances |
| Application changes | Usually fewer | Often requires distributed design |
| Inter-node communication | Little or none for core workload | Increases with distribution |
| Main limits | Hardware ceilings and single-host parallelism | Partitioning, coordination, networking, shared resources |
| Node fault tolerance | Large host can be a single point of failure | Can continue if surviving nodes have capacity and safe data |
| Elasticity | Usually stepped by instance tiers | Can add/remove instances flexibly |
| Operations | Typically simpler | Needs orchestration, observability, distributed state management |
| Good fit | Databases or hard-to-split apps; host-level bottlenecks | Stateless web/APIs, independent workers, partitionable workloads |

Both strategies are not mutually exclusive. A system can upgrade individual nodes and also add nodes as needed—for instance, sizing each worker from 4 to 8 cores while scaling worker count from 3 to 6. What matters is identifying which bottleneck each step resolves.

## 5. Parallelism Limits: Amdahl's Law

Adding cores or machines accelerates only the parallelizable fraction of work. If part of a program must run sequentially, that portion caps overall speedup.

Amdahl's Law models ideal speedup when fraction `P` of a workload is parallelizable and fraction `1 - P` must execute sequentially:

\[
S(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

Where:

- `P` is the parallelizable share of work, between 0 and 1.
- `N` is the number of parallel processors or workers.
- `S(N)` is the speedup relative to a single processor under the ideal model.

For example, if 90% of work parallelizes (`P = 0.9`) across 8 workers:

\[
S(8) = \frac{1}{0.1 + \frac{0.9}{8}} \approx 4.71
\]

Eight workers achieve roughly a 4.71x speedup in this model. As workers approach infinity, maximum theoretical speedup is:

\[
S_{max} = \frac{1}{1-P}
\]

With `P = 0.9`, the ideal ceiling is 10x. The 10% sequential fraction prevents unbounded speedup simply by adding workers.

In practice, actual gains are often lower due to task-creation overhead, synchronization, locks, data transfer, context switching, and resource contention. Amdahl's Law reveals structural limits rather than offering exact predictions for every workload.

## 6. Shared Resources and Contention

When multiple workers run concurrently, they often depend on shared resources. Those shared resources can cap system-wide throughput even as CPUs or instances keep scaling.

| Shared Resource | Limiting Mechanism | Overload Symptoms |
|---|---|---|
| Locks or critical sections | Only one or a few workers enter the protected region at a time | Workers block on locks, context switches climb, throughput fails to scale with cores |
| Shared database | Limits on CPU, IOPS, connections, transactions, or sequential writes | Slow queries, exhausted connection pools, rising lock waits and queues |
| Memory and cache coherence | Cores contend for RAM bandwidth or cache lines | Cache misses, false sharing, rising memory access times |
| Network and NIC | Nodes share bandwidth, packet processing, and queues | Rising RTT, packet drops, retransmissions, falling throughput |
| Storage devices | Requests contend for IOPS, bandwidth, or device queues | Rising I/O wait and tail latency |
| Message brokers | Partitions, consumer groups, or brokers have finite capacity | Consumer lag, accumulating backlogs |
| Leader or metadata service | Many nodes query the same coordinator | Congestion at the leader, rising coordination latency |
| Global cache or counters | Concentrated writes and invalidation synchronization | Hot keys, lock contention, heavy network chatter |

### Example: Global Lock

Suppose 16 workers process requests, and each request acquires a single global lock to update a counter. If work inside the lock dominates execution time, workers queue behind one another. Scaling from 16 to 32 workers merely lengthens the lock wait queue while throughput stays flat.

```mermaid
flowchart TD
    W1[Worker 1] --> L[Global lock]
    W2[Worker 2] --> L
    W3[Worker 3] --> L
    WN[Worker N] --> L
    L --> C[Shared counter]
```

Ways to ease contention include batching updates, keeping per-worker local counters merged periodically, sharding locks by key, shrinking lock hold times, or using immutable structures to reduce shared writes. Each carries trade-offs in real-time precision, memory, latency, and complexity.

## 7. Data-Sharing Architectures When Scaling Out

Scaling out applications raises the question: how do nodes share or own data? Common architectural patterns include:

### Shared-Everything

Multiple workers access shared memory or shared storage. This simplifies viewing unified state, yet invites lock contention, cache coherence traffic, bandwidth bottlenecks, and storage congestion.

### Shared-Disk

Multiple nodes maintain separate compute while accessing a common storage system. This aids moving workloads between nodes, yet requires locking, write coordination, and cache coherence to prevent unsafe concurrent updates.

### Shared-Nothing

Each node owns dedicated CPU, memory, and its own slice of data partitioned across shards. This minimizes local resource contention, yet demands proper routing, cross-shard query handling, replication, and node-failure recovery.

| Pattern | Data Ownership | Strengths | Notable Limits |
|---|---|---|---|
| Shared-everything | Memory/storage shared across workers | Easy shared state | Contention and synchronization on shared resources |
| Shared-disk | Separate compute nodes, shared storage | Decouples compute from storage | Shared storage and locking can bottleneck |
| Shared-nothing | Each node owns distinct partitions | Scales capacity with partition count | Partitioning, rebalancing, and cross-partition transactions add complexity |

No single pattern wins everywhere. Systems often combine them: stateless scaled-out application nodes, distributed caches, sharded databases, and leader-follower replication within each shard.

## 8. Data Partitioning, Replication, and Skewed Load

**Sharding** splits data across partitions so different nodes handle separate slices. When data and traffic distribute evenly, nodes execute work in parallel.

For example, a user-profile system may route via `hash(user_id) mod N`, storing a subset of users per shard. When shard count changes, naive modular hashing forces massive key movement; consistent hashing or virtual-node partitioning cuts data migration, though rebalancing procedures are still required.

Uneven partitioning (*data skew*) creates **hot shards**. For example, a celebrity account attracts a huge share of requests, or one large tenant holds far more data than peers. Even as total nodes grow, that hot shard caps throughput. Monitor load per partition, not just cluster-wide average CPU.

**Replication** maintains multiple copies of data to boost read capacity, durability, or availability. Replication can scale reads when replicas are used properly, while writes still require leader-follower coordination or consensus protocols. Replication also consumes network, CPU, and I/O; replication lag can cause replica reads to return stale data.

| Technique | Primary Goal | Costs to Factor In |
|---|---|---|
| Sharding | Split load and storage capacity | Routing, rebalancing, cross-shard queries/transactions |
| Replication | Redundancy, read scaling, durability | Network, storage, synchronization, consistency lag |
| Caching | Reduce origin resource hits | Cache invalidation, stale data, memory footprint |
| Queue partitioning | Split work across consumers | Per-partition ordering, hot keys, consumer rebalancing |

## 9. Queues, Saturation, and Little's Law

When request arrival rates near or exceed processing capacity, requests pile up in queues. Unbounded queues can exhaust memory and drive latency out of control.

Little's Law relates average work in the system, arrival/completion rate, and residence time:

\[
L = \lambda W
\]

Where:

- `L` is the average number of requests inside the system (waiting or processing).
- `λ` is average throughput in steady state.
- `W` is average time a request stays in the system.

For example, if a system processes an average of 200 requests/second and each takes an average of 0.25 seconds inside the system:

\[
L = 200 \times 0.25 = 50
\]

Roughly 50 requests are waiting or processing on average. If waiting pushes residence time to 1 second while throughput holds at 200 requests/s, items in the system swell to roughly 200.

In an idealized M/M/1 queue, time in system is:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

`μ` is average service rate and `λ` is average arrival rate. As `λ` nears `μ`, wait times surge. This simplified model assumes exponential arrivals/services, one server, and a stable queue; real multi-worker systems with varied distributions follow different formulas. Still, it illustrates why running continuously near 100% utilization drives tail latency sharply upward.

Common protective measures include:

- **Backpressure:** slow down or reject upstream senders when queues or consumers overload.
- **Bounded queues:** cap queue size to prevent unbounded memory consumption.
- **Load shedding:** drop low-priority or expired work to safeguard core paths.
- **Admission control:** accept requests only while capacity and resource budgets permit.
- **Bulkheads:** isolate pools or queues by workload group so one cannot exhaust resources for another.

Adding workers helps only if new workers can pull work and downstream resources still have capacity. If queues are stalling behind a saturated database, adding application workers drives up concurrent connections and queries, making the database slower.

## 10. Capacity Modeling and Bottleneck Calculation Example

A simple way to estimate peak throughput examines each tier's capacity and per-request resource consumption. When every request passes through the application, database, and network, throughput is capped by the tier with the lowest effective capacity.

Suppose:

- One application instance handles up to 1,000 requests/second.
- The database handles up to 1,500 query operations/second.
- Each request requires 2 database queries on average.
- Other limits are ignored for illustration.

Database capacity converted to requests/second is:

\[
C_{DB} = \frac{1500\ queries/s}{2\ queries/request} = 750\ requests/s
\]

With one application instance, the overall limit is:

\[
C = \min(1000, 750) = 750\ requests/s
\]

Adding two more application instances raises theoretical application capacity to 3,000 requests/second, yet the database still sustains only 750 requests/second. Scaling out the application tier cannot lift total throughput while the database stays the bottleneck.

Upgrading the database to 3,000 queries/second lifts database capacity to 1,500 requests/second. The new limit becomes:

\[
C = \min(3000, 1500) = 1500\ requests/s
\]

System throughput doubles from 750 to 1,500 requests/second in this model. If caching subsequently cuts queries per request or sharding boosts write throughput, the bottleneck may shift to application CPU, networking, or another resource.

More generally:

\[
C_{system} \leq \min_i \left(\frac{C_i}{d_i}\right)
\]

Where `C_i` is the serving capacity of resource `i` in its native units, and `d_i` is the demand one request places on that resource. This is a simplified bound; real systems involve mixed workloads, cache hits, request fan-out, contention, and per-partition limits.

## 11. Selecting a Scaling Strategy

A practical process follows this order:

1. **Define objectives.** Set thresholds for throughput, p95/p99 latency, error rate, recovery time, and cost.
2. **Measure baseline.** Use a representative workload with live-like data and config. Record CPU, RAM, GC, I/O, network, queues, pools, and database metrics.
3. **Locate the bottleneck.** Identify which resource saturates or where waits accumulate. Never conclude from average CPU alone.
4. **Try scaling up for local bottlenecks.** For example, add RAM when working sets spill, boost IOPS when storage limits, or scale CPU for genuinely compute-bound loads.
5. **Try scaling out for partitionable workloads.** Check statelessness, data partitioning, load balancing, and synchronization costs.
6. **Inspect shared resources.** Re-measure databases, caches, brokers, networks, leaders, locks, and connection pools after adding nodes.
7. **Test failures and tail loads.** Simulate node loss, hot shards, slow replicas, network delays, and full queues.
8. **Compare costs.** Weigh cost per successful request, redundancy overhead, and operational complexity before finalizing.

Signals guiding direction:

| Observed Signal | Possible Issue to Check | Experiment to Try |
|---|---|---|
| High CPU, well-parallelized load, DB has headroom | Application compute capacity | Scale CPU or add app instances |
| Low RAM, heavy paging or cache misses | Working set exceeds memory | Add RAM, improve locality or caching |
| Low CPU, high latency, DB pool full | Database or lock waits | Analyze queries, connection pools, lock waits |
| One hot shard, peer nodes idle | Skewed data distribution | Rebalance, split hot keys, or isolate tenants |
| Network throughput near limit, high retransmissions | Link bandwidth or path | Shrink payloads, compress sensibly, or add network capacity |
| Queues keep growing despite added workers | Downstream tier saturated | Backpressure, admission control, or scale downstream capacity |

## 12. Testing Scalability Without False Conclusions

Good scalability tests vary one factor deliberately and compare across identical workloads. Distinguish:

- **Load tests:** measure behavior under expected load.
- **Stress tests:** push load past thresholds to find saturation points and degradation modes.
- **Soak tests:** sustain load long-term to catch memory leaks, queue drift, or gradual slowdown.
- **Scale tests:** step worker or node counts up to observe how throughput and latency respond.
- **Failure tests:** inject node or link failures under control to evaluate resilience and recovery.

When scaling nodes from 1 to 2, 4, and 8, record throughput, p50/p95/p99 latency, per-node CPU, shared-resource utilization, pending requests, replication lag, and cost. If throughput flattens while database or network utilization climbs, the bottleneck has shifted to a shared layer.

Avoid common mistakes:

- Using tiny datasets that fit completely in cache when production hits disk.
- Measuring only mean throughput while ignoring p99 latency and error rates.
- Using an underpowered load generator so results measure generator limits instead of the target system.
- Changing worker counts, cache sizes, and database configs simultaneously, obscuring root causes.
- Failing to wait for steady state after changing node counts or warming caches.
- Leaving synchronization, replication, storage, and operational costs out of scale-out evaluations.

## 13. Self-Check

**Scenario 1:** A single-node application shows 95% CPU, primarily independent compute tasks, and ample free RAM. Which scaling direction should be tested first?

Try scaling CPU vertically or adding instances horizontally if requests are independent and distributable. Measure sequential fractions and overhead before predicting speedup.

**Scenario 2:** After scaling application instances from 2 to 8, throughput barely moves and database CPU hits 100%. Why?

The database is likely the shared resource capping the whole system. Adding app instances just adds clients contending for the database. Optimize queries, reduce round trips, add caching, partition data, or scale the database.

**Scenario 3:** A program is 80% parallelizable. By Amdahl's Law, what is the ideal speedup limit as workers approach infinity?

With `P = 0.8`, the limit is `1 / (1 - 0.8) = 5`x. The 20% sequential fraction caps overall speed.

**Scenario 4:** A 5-node system uses majority quorums. A network partition splits it into a 3-node group and a 2-node group. Which group can keep committing under the quorum protocol?

The 3-node group achieves a majority quorum; the 2-node group lacks quorum to commit. This prevents conflicting write histories.

**Scenario 5:** A scaled-out cluster has low CPU yet high p99 latency and growing database queues. Should you immediately add more app workers?

Do not decide from app CPU alone. Check database metrics, lock waits, connection pools, and wait times. Adding workers can worsen database contention and degrade latency.

**Scenario 6:** One shard receives 70% of traffic while other shards sit nearly idle. Will increasing total shard count definitely speed up the system?

No. If a hot key or large tenant stays on one shard, that shard remains the bottleneck. Analyze skew, redistribute data, or isolate hot workloads while preserving access semantics.

## Conclusion

Vertical scaling expands a single node's capacity and usually keeps architecture simple; horizontal scaling adds nodes to share load and scale elastically, yet demands data partitioning, coordination, and distributed operations. Both hit limits imposed by sequential code and shared resources such as databases, locks, networks, storage, or leaders. Amdahl's Law bounds parallel speedup; Little's Law and queueing models explain queue buildup near saturation. Throughput, latency percentiles, utilization, and costs must be measured together to pinpoint the real bottleneck before picking a scaling path.
