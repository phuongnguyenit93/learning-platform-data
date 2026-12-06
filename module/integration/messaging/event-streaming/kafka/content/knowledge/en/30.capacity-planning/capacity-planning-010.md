# Evaluating Total Cost of Ownership and Cluster Scaling Criteria

Kafka capacity planning does not stop at picking broker counts or partition counts. A cluster must absorb peak throughput, retain data for the required retention window, maintain replication during failures, serve all consumer groups, and include budgets for networking, backups, observability, and operations. Sizing only server compute while overlooking these areas typically leaves initial estimates well below actual total cost.

Capacity planning must answer three questions:

1. How many resources do the current workload and projected growth require?
2. What is the full lifecycle cost of the deployment option?
3. Which measurable thresholds signal when to scale up, scale out, rebalance partitions, or optimize workloads?

This lesson builds calculations from workload inputs to storage, brokers, network, and operational costs, then translates those calculations into trackable scaling criteria.

## 1. Scope of a Capacity Plan

A capacity plan should cover the entire event streaming platform:

| Layer | Components to include |
|---|---|
| Kafka cluster | Brokers, CPU, RAM, disk, network, partitions, replicas |
| Data lifecycle | Retention, compaction, tiered storage if used, backup, and disaster recovery |
| Clients | Producers, consumer groups, Kafka Streams, Kafka Connect |
| Infrastructure | VMs/instances, volumes, load balancers, DNS, racks/AZs, network transfer |
| Operations | Monitoring, logging, alerting, security, upgrades, on-call, and recovery drills |
| Environments | Production, staging, development, performance testing, and DR |

Costs must be evaluated over a consistent time unit, typically monthly or annual. Never compare monthly broker pricing directly with per-GB network charges or annual staffing costs without normalizing units.

### Distinguishing Capacity, Cost, and Efficiency

- **Capacity** is the ability to serve workloads within throughput, latency, storage, availability, and recovery bounds.
- **Cost** is the financial spend to purchase, rent, operate, and maintain that capacity.
- **Efficiency** is the workload/SLO delivered per unit of cost.

The cheapest cluster rarely has the lowest total cost. When a cluster lacks headroom, every peak or broker failure triggers lag, incidents, and extra operational toil. Conversely, heavy over-provisioning wastes compute, disk, and network over long periods.

## 2. Gathering Workload Inputs Before Sizing Resources

Do not start with a desired broker count. First characterize the workload from measured data or validated assumptions:

| Input | What to record |
|---|---|
| Event rate | Average, peak, burst, and peak duration (records/s) |
| Event size | Average, p95/p99, and size distribution |
| Ingress | Bytes/s sent by producers into the cluster |
| Consumer groups | Independent group counts, throughput, and read passes |
| Retention | Data retention duration per topic |
| Cleanup policy | `delete`, `compact`, or `compact,delete` |
| Replication | Replication factor and `min.insync.replicas` |
| Availability | Number of brokers/AZs that can fail while still meeting SLOs |
| Processing | Kafka Streams state, Connect tasks, retries, and DLQs |
| Growth | Monthly/quarterly/annual data and traffic growth |
| Latency | p95/p99 produce, consume, and end-to-end latency |

Classify topics by workload. Transactional event topics may require long retention and high RF; telemetry topics may have high record rates with short retention; compacted topics keep the latest state per key and cannot be sized simply from event rate times retention like delete-only topics.

### Use Sustained Peaks with Duration, Not Instantaneous Spikes Alone

A 2-minute peak and a 6-hour peak have different effects:

- Short peaks can be absorbed by producer buffers, broker headroom, and consumer catch-up.
- Long peaks drive disk growth, network utilization, and consumer lag if downstream systems fall behind.
- Recurring bursts may require permanent baseline capacity or admission control.

Record peak rate alongside duration and frequency. Using only daily averages misses peak hours; treating instantaneous spikes as continuous load over-provisions storage.

## 3. Calculating Ingress and Stored Volume

Let:

- R: records per second.
- S: average uncompressed record size, bytes.
- C: compressed-to-uncompressed size ratio; e.g., 0.45 means 45% remaining.
- T: retention in seconds.
- RF: replication factor.
- F: reserve factor for indexes, segments, metadata, compaction, and workload variance.
- U: target maximum disk utilization ratio, e.g., 0.70.

Uncompressed ingress:

\[
B_{raw} = R \times S
\]

Estimated compressed ingress:

\[
B_{compressed} = R \times S \times C
\]

Single-copy retained volume:

\[
D_{leader} = B_{compressed} \times T
\]

Estimated physical volume across replicas:

\[
D_{physical} = D_{leader} \times RF \times F
\]

Provisioned disk capacity required:

\[
D_{provisioned} = \frac{D_{physical}}{U}
\]

This is a preliminary sizing model for topics using delete cleanup policy. In practice, add internal topics, state/changelogs, DLQs, segment/index overhead, and temporary space for reassignment and compaction. Do not apply this formula unchanged to compacted topics or tiered storage.

### Storage Calculation Example

Suppose a topic has:

- 50,000 records/s sustained peak.
- Average record size 2 KiB (2,048 bytes).
- Measured compression ratio 0.45.
- 7-day retention.
- Replication factor 3.
- Reserve factor F=1.2.
- Target disk utilization U=0.70.

For a conservative example, assume the 50,000 records/s peak holds continuously across all 7 days of retention. If peaks last only a few hours, use a time-series ingress profile or time-weighted average instead of multiplying peak rate across the entire retention window.

Uncompressed ingress:

\[
50,000 \times 2,048 = 102,400,000\ bytes/s
\]

Equivalent to about 102.4 MB/s in decimal units.

Compressed ingress:

\[
102.4 \times 0.45 = 46.08\ MB/s
\]

Single-replica storage over 7 days:

\[
46.08 \times 86,400 \times 7 \approx 27.87\ TB
\]

Multiply by replication factor and reserve factor:

\[
27.87 \times 3 \times 1.2 \approx 100.33\ TB
\]

Divide by 70% target utilization:

\[
D_{provisioned} = 100.33 / 0.70 \approx 143.33\ TB
\]

Thus, this topic alone needs roughly 143 TB of provisioned disk under those assumptions. Evenly spread across 6 brokers, that averages nearly 23.9 TB provisioned per broker. This covers storage sizing only; it does not prove 6 brokers have sufficient CPU, network, or throughput.

### Watch Compression Ratios Carefully

Compression ratios depend on data type, codec, batch size, and producer batching behavior. Repetitive JSON fields compress well; already-compressed or encrypted payloads barely shrink further. Use benchmark results from representative data rather than advertised codec ratios.

Kafka compresses by batch. If producers send tiny batches, compression ratios can degrade compared to large-batch benchmarks. Higher compression also consumes CPU; measure both network/disk savings and added CPU cost.

## 4. Retention, Compaction, and Workloads Outside a Single Formula

### Topics Using `cleanup.policy=delete`

With delete-only topics, data is kept by retention time/size and removed per segment. Approximate size equals compressed ingress times retention. However, active segments, deletion cadence, and retention settings create variance from a continuous formula.

### Topics Using `cleanup.policy=compact`

Compaction keeps the latest value per key and preserves tombstones for the delete retention window. Storage depends on:

- Number of unique keys.
- Latest value size per key.
- Key update frequency.
- Tombstones and delete retention.
- Log cleaner speed and backlog awaiting compaction.

Do not multiply full event rate by retention to size compacted topics as if every historical version stays forever. Conversely, do not assume compaction frees space immediately on every update; older segments are only cleaned when the cleaner runs.

### Topics Using `compact,delete`

Topics can combine retaining latest state per key with retention caps. Model key counts, update rates, tombstone retention, and time/size retention separately. Verify whether semantics align with consumers needing state recovery.

### Internal Topics and State Stores

Capacity plans must include:

- Kafka Streams changelog topics.
- Repartition topics.
- Kafka Connect config, offset, and status topics.
- Retry topics and DLQs.
- Transaction state/metadata overhead.
- Schema history topics or connector-specific internal topics.

In Kafka Streams, local state stores on each instance also need local disk; broker-side changelog topics have their own replication factor and retention/compaction settings. Do not treat changelogs as substitutes for local disks or merge both capacities onto one filesystem.

## 5. Sizing Broker Count from Storage, Throughput, and Fault Tolerance

Minimum broker count must satisfy multiple constraints:

\[
N_{brokers} \geq \max(N_{storage}, N_{throughput}, N_{failure})
\]

Where:

- N_storage: brokers needed to hold replicas within disk utilization limits.
- N_throughput: brokers needed to handle benchmarked network/CPU/disk load.
- N_failure: brokers needed to keep meeting SLOs during broker/AZ failures per availability targets.

### Sizing by Storage

If total provisioned capacity needed is D_provisioned and usable provisioned disk per broker is D_broker:

\[
N_{storage} =
\left\lceil
\frac{D_{provisioned}}{D_{broker}}
\right\rceil
\]

For example, needing 143.3 TB with 24 TB provisioned disk per broker:

\[
N_{storage} = \lceil 143.3 / 24 \rceil = 6
\]

Six brokers is the minimum by capacity division. To survive one broker failure while keeping utilization below threshold, recalculate using surviving broker capacity:

\[
D_{available,N-1} = (N-1)\times D_{broker}
\]

To still hold full calculated capacity after losing one broker, minimum brokers required are at least:

\[
N_{storage,N-1} =
\left\lceil \frac{D_{provisioned}}{D_{broker}} \right\rceil + 1
\]

In the 143.3 TB and 24 TB/broker example, 7 brokers are needed so losing one leaves 6 brokers totaling 144 TB provisioned. The initial 6 brokers only satisfy storage when every broker is healthy. This remains aggregate division; check replica placement, AZs/racks, disk headroom, and post-failure rebuild volume.

### Sizing by Throughput

Benchmark one broker under production-like conditions to find sustainable throughput at latency SLOs. Let:

- B_cluster: total bytes/s brokers must serve, covering writes, fetches, and replication per the measurement model.
- B_broker: sustainable throughput of one broker under matching configuration.
- H: headroom for peaks, skew, and recovery.

Estimate:

\[
N_{throughput} =
\left\lceil
\frac{B_{cluster}\times H}{B_{broker}}
\right\rceil
\]

Avoid double-counting traffic. If the benchmarked B_broker already includes replication and consumer fetches at the target replication factor, do not multiply replication into B_cluster a second time. State clearly whether throughput measures ingress, egress, total NIC, or disk throughput.

### Checking Fault Tolerance

If the cluster must survive losing one broker, enough brokers and replicas must remain to:

- Maintain leaders for all partitions.
- Satisfy `min.insync.replicas` for critical topics.
- Serve producers/consumers within chosen SLOs.
- Re-synchronize replicas when the broker returns or is replaced.

Replication factor 3 does not automatically tolerate all faults. If all three replicas of a partition sit in one AZ or failure domain, an AZ outage can take partitions offline. Use rack awareness and distribute replicas across designed failure domains.

## 6. Network Capacity and Data Transfer Costs

Network demand is often underestimated when looking only at producer ingress. A cluster also transmits:

- Producers to partition leaders.
- Leaders to followers for replication.
- Brokers to consumer groups.
- Brokers to Kafka Streams/Connect clients.
- Cross-AZ traffic when leaders, followers, consumers, or storage span zones.
- Reassignment, recovery, and restore traffic.

General model:

\[
B_{network} =
B_{produce} + B_{replication} + B_{consume} + B_{recovery}
\]

This represents total directional traffic to budget for NICs/links; avoid double-counting the same byte as both ingress and egress when sizing a single interface or cluster aggregate.

With RF=3, every record written to a leader is fetched by followers to maintain two additional replicas, generating substantial internal replication traffic. When multiple independent consumer groups read the same topic, data is fetched multiple times; adding groups increases broker egress even while ingress stays flat.

### Cross-AZ Transfers

When replicas sit in a different AZ from the leader, replication traffic can incur cloud inter-zone transfer fees. Consumers reading from brokers in another AZ can also trigger cross-AZ transfer charges. Costs depend on network topology, routing, rack-aware assignment, follower fetching, and cloud provider billing.

To reduce transfer costs:

- Place producers/consumers near brokers or in the same region where appropriate.
- Enable rack awareness and design AZ replica distribution deliberately.
- Evaluate follower fetching if supported by your Kafka version and workload.
- Eliminate redundant consumer groups reading full topics unnecessarily.
- Use compression and batching to reduce transmitted bytes.
- Track network egress/cross-zone bytes by topic, broker, and consumer group.

Never sacrifice durability or availability solely to cut cross-AZ traffic. Placing all replicas in one AZ may be cheaper, at the cost of losing availability or data during an AZ failure.

## 7. CPU, RAM, and Disk I/O

### CPU

Broker CPU is spent on:

- Network request handling.
- TLS/SASL authentication and encryption.
- Compression/decompression.
- Replication and request scheduling.
- Log cleaning, compaction, and index maintenance.

Client CPU is spent on serialization, compression, deserialization, validation, and business logic. Kafka Streams/Connect require extra CPU for processor tasks, connector tasks, and data transformations.

### RAM

RAM is allocated to:

- JVM heap and object/request buffers.
- OS page cache.
- Network buffers.
- Producer accumulators and consumer fetch buffers.
- Kafka Streams caches and RocksDB block caches.
- Kafka Connect converters, SMTs, and connector buffers.

Never allocate nearly all physical RAM to JVM heap. Kafka brokers rely heavily on OS page cache to serve log segments. Oversized JVM heaps starve page cache and lengthen GC pauses.

### Disk I/O

Disks must handle:

- Leader log appends.
- Follower fetch/replication writes.
- Consumer reads.
- Index/segment rolling and retention cleanup.
- Log compaction.
- Reassignment and recovery.

SSD/NVMe storage boosts IOPS/latency at higher cost. Large HDDs may handle sequential throughput workloads, yet require benchmarking for random reads, compaction, and p99 latency. Do not choose storage based solely on advertised sequential MB/s.

## 8. Calculating Total Cost of Ownership (TCO)

Kafka TCO should cover both infrastructure and operations:

\[
TCO =
C_{compute} + C_{disk} + C_{network} + C_{managed}
+ C_{observability} + C_{backup/DR} + C_{operations}
\]

Where:

| Line item | Cost components |
|---|---|
| Compute | Broker VMs/instances, controllers, Connect workers, Streams apps |
| Disk | Data volumes, IOPS/throughput tiers, snapshots, and reserve space |
| Network | Ingress/egress, cross-AZ, cross-region, NAT, private connectivity |
| Managed service | Managed Kafka service fees, storage/throughput tiers, and support plans |
| Observability | Metrics, logs, traces, telemetry retention, and alerting |
| Backup/DR | Backups, object storage, cross-region replication, standby clusters, and drills |
| Operations | On-call staffing, upgrades, patching, capacity reviews, security, and incident response |
| Non-production | Dev, staging, performance test, integration test, and upgrade test environments |

Open-source Apache Kafka does not mean zero operational cost. Self-managed deployments reduce software licensing yet place provisioning, patching, monitoring, scaling, backups, security, and incident response on your team. Managed Kafka shifts some operational work to a provider, while still requiring budgets for service fees, networking, storage, clients, DR, and platform limits.

### Monthly Cost Worksheet

Build a table per environment and resource type:

| Item | Quantity | Unit price/month | Monthly total |
|---|---|---:|---:|
| Broker compute | N brokers | Price/instance | N × price |
| Controller/metadata nodes | N controllers | Price/instance | N × price |
| Broker data disk | TB provisioned | Price/TB | TB × price |
| IOPS/throughput add-on | Per volume | Tier price | Per quote |
| Cross-AZ/network egress | GB/month | Price/GB | GB × price |
| Connect/Streams compute | Instance/task capacity | Price/instance | Per config |
| Metrics/log retention | GB/month | Price/GB | Per ingest and retention |
| Backup/DR | Storage + transfer | Corresponding price | Per policy |
| Operations | Person-hours/month | Internal rate | Per allocation |

Total monthly cost:

\[
C_{monthly} = \sum_i Quantity_i \times UnitCost_i
\]

Annual cost:

\[
C_{annual} = 12 \times C_{monthly} + C_{one\_time}
\]

`C_one_time` covers migrations, setup, load testing, training, automation build-out, and data cutovers. Exclude one-time expenses from monthly run-rate before multiplying by 12 for accurate TCO comparisons.

### Measuring Cost Efficiency

Absolute TCO sets budgets, while unit workload metrics compare options of differing scale:

\[
CostPerMillionEvents =
\frac{C_{monthly}}{Events_{monthly}/1,000,000}
\]

Or:

\[
CostPerGBMonth =
\frac{C_{monthly}}{AverageStoredGB}
\]

Only compare these unit metrics when retention, replication, SLOs, availability, and cost scope match. A cluster with lower cost/GB-month that misses RPO/RTO is not an equivalent option.

### Self-Managed vs. Managed Kafka

| Criterion | Self-managed | Managed Kafka |
|---|---|---|
| Compute/storage | Self-selected and managed | Provider tiers, instances, or throughput units |
| Patching/upgrades | Operations team responsible | Provider assists or manages partially |
| Scaling | Self-planned with reassignments | May offer scaling tools; still verify limits |
| Network | Direct cloud/network charges | Egress, cross-zone, or private link may bill separately |
| Observability | Self-deployed or third-party | Built-in dashboards; telemetry may bill extra |
| Recovery | Self-designed and rehearsed | SLA/DR depends on service tier and configuration |
| Flexibility | Deep configuration control | Constrained by managed service guardrails |
| Operations | Heavy internal ownership | Offloads part of cluster administration |

Compare using identical workloads, SLOs, retention, RF/availability, and DR targets. Do not compare a small managed cluster's list price against a self-managed cluster bundled with DR, monitoring, and on-call engineering.

## 9. Cost of Headroom and Fault Tolerance

Headroom is unconsumed capacity reserved to absorb peaks, growth, and incidents. Too little headroom pushes the cluster onto thresholds; too much inflates idle spend.

Budget distinct headroom for:

- Disk headroom so retention never fills volumes and compaction has temporary workspace.
- Network headroom so replication, recovery, and consumer fetches never saturate NICs.
- CPU headroom for compression, TLS, log cleaners, and request bursts.
- Broker headroom so surviving brokers meet SLOs when one broker fails.
- Consumer headroom for peaks or catching up after downstream outages.

Do not apply one headroom percentage to all resources. 70% disk utilization may be a sensible target in one environment, while CPU or network requires different thresholds grounded in benchmarks and burst profiles.

### N+1 Capacity

If the cluster must keep serving after losing one broker, sizing must prove the remaining N-1 brokers sustain required load. If capacity only suffices when all N brokers are healthy, the system has no failure headroom.

A quick check:

\[
LoadPerBroker_{N-1} =
\frac{ClusterLoad}{N-1}
\]

This is an ideal average. Actual checks must account for leader/replica assignments, racks, key skew, and which partitions the failed broker hosted. Test real failures in a production-equivalent environment.

## 10. Cluster Scaling Criteria

Do not scale solely because one metric spikes for a few seconds. Use early warning thresholds, action thresholds, and sustained durations to avoid overreacting to brief bursts.

| Signal | Early warning | Evaluate scaling when |
|---|---|---|
| Disk utilization | Rising steadily, shrinking headroom | Projected to hit limit before next capacity review, or compaction/recovery lacks space |
| Broker CPU | Sustained elevation | Request queues/latency climb and CPU is confirmed bottleneck |
| Network | Periodic NIC saturation | Produce/fetch/replication latency rises due to network |
| Request latency | Degrading p95/p99 | Breaching SLO consistently despite tuned clients/batches |
| Under-replicated partitions | Unusual spikes | Replicas fail to catch up and durability margin erodes |
| Consumer lag | Continuous growth | Consumer throughput trails ingress for extended periods |
| Partition skew | A few hot partitions | Hot partitions breach lag/latency SLOs while others sit idle |
| Recovery time | Prolonged restores/reassignments | Target RTO missed or recovery contends with production load |
| Growth forecast | Growth outpaces projection | Capacity exhaustion projected sooner than procurement/provisioning lead time |

### Forecasting Time to Disk Limit

If current disk usage is D_now, average daily growth is G bytes/day, and the operational cap is D_limit:

\[
DaysToLimit =
\frac{D_{limit} - D_{now}}{G}
\]

For example, currently using 18 TB with an operational cap of 24 TB and growing 0.2 TB/day:

\[
DaysToLimit = (24-18)/0.2 = 30\ days
\]

If disk procurement/provisioning lead time is 21 days, do not wait until day 29 to scale. Trigger scaling from forecasts with buffers for peaks, maintenance, and reassignments.

### Defining Actionable Thresholds

A good alert answers:

- Which metric crossed threshold?
- Is scope cluster, broker, topic, partition, or consumer group?
- For how long has it breached?
- Which SLO or durability guarantee is threatened?
- What must the on-call engineer check before scaling?
- Which dimension should scale, and are there ordering/reassignment side effects?

A standalone "CPU > 80%" alert is insufficient to add brokers. Correlate request latency, queues, disk, network, and throughput to pinpoint the true bottleneck.

## 11. Choosing Scale Up vs. Scale Out

### Scale Up

Increase CPU, RAM, disk IOPS, or network on existing brokers.

Best when:

- Brokers lack CPU while partition distribution is reasonably balanced.
- Disk throughput/IOPS is the bottleneck and volumes can be upgraded.
- Network interfaces or instance bandwidth caps are too low.
- Capacity is needed without increasing broker count or reassigning replicas.

Limitations:

- May require broker restarts.
- A larger broker remains a single failure domain.
- Does not solve a single hot key if one partition leader remains the bottleneck.
- Larger instance tiers can scale nonlinearly in price.

### Scale Out

Add brokers to expand total compute, disk, and network capacity.

Best when:

- Multiple brokers hit resource limits concurrently.
- Storage needs outgrow reasonable single-broker disk sizes.
- Replicas/leaders must spread across more failure domains.
- Enough partitions exist to utilize new brokers.

Note: adding brokers does not automatically move existing partition replicas onto the new brokers. Run partition reassignments or balancing tools; moving data adds network and disk I/O.

### Increasing Partitions

Adding partitions creates more parallel units for consumer groups and certain workloads. However, increasing partition count does not redistribute historical records. For keyed records, new partition mappings can diverge from old mappings and break per-key ordering.

Before increasing partitions:

- Confirm consumers/tasks actually lack parallelism.
- Inspect key skew and ordering requirements.
- Evaluate added replicas, segments, metadata, and recovery overhead.
- Plan a migration if entity-level ordering must be preserved.

Do not add partitions as a substitute for adding brokers when the real bottleneck is disk or network on existing brokers.

## 12. Growth Forecasting and Lead Time

Capacity plans must look beyond today. Track:

- Event rate growth from business forecasts.
- Record size growth from evolving schemas/payloads.
- Projected new consumer groups.
- New retention rules from compliance or product requirements.
- Changes to RF, min ISR, or DR topologies.
- New connectors, Streams apps, and state stores.
- Lead times for provisioning instances, volumes, IPs, cloud quotas, and approvals.

If data volume grows 8% monthly, do not add 8% linearly for the year. Compound growth:

\[
D_n = D_0 \times (1+g)^n
\]

Where g is per-period growth rate and n is periods. At 8%/month over 12 months:

\[
(1.08)^{12} \approx 2.52
\]

Volume grows roughly 2.5x if sustained. That is why regular forecasting and reviews beat waiting until disks approach full.

## 13. Optimizing Costs Without Degrading SLOs

Levers to evaluate:

1. **Compression and batching**: cut network/disk bytes; monitor accompanying CPU and latency.
2. **Right-sized retention**: avoid applying identical long retention to all topics.
3. **Semantics-aligned cleanup policy**: `delete` for event history, `compact` for latest state, or hybrid where appropriate.
4. **Eliminate redundant consumer groups**: each independent group adds broker egress.
5. **Optimize payloads**: drop unused fields, use compact schemas, avoid redundant payloads.
6. **Isolate workloads**: separate topics/clusters for workloads with vastly different SLOs or retention when cost-effective.
7. **Leverage tiered storage**: where supported by Kafka version/service and workload, offload older segments to object storage.
8. **Minimize cross-AZ transfers**: colocate clients/replicas reasonably while preserving failure-domain requirements.
9. **Shut down idle environments**: scale down dev/test clusters outside working hours where policy allows.
10. **Automate reassignments and capacity reviews**: reduce repetitive operational effort.

Tiered storage does not make object storage free. Account for object storage, API requests, retrieval fees, local cache tiers, network traffic, and feature constraints. On managed Kafka, tiering capabilities and pricing depend on the specific offering.

Never reduce RF, retention, or min ISR solely to hit cost targets without evaluating durability, compliance, and RPO/RTO.

## 14. Sample Capacity Plan Scenario

Suppose a system has:

- Peak 50,000 events/s, average 20,000 events/s.
- Average record size 2 KiB.
- Measured compression ratio 0.45.
- 7-day retention on the primary topic.
- RF=3, `min.insync.replicas=2`.
- 4 consumer groups reading the primary topic.
- Requirement to tolerate losing one broker while maintaining produce/consume within SLO.

Workflow:

1. Calculate average and peak ingress before and after compression.
2. Calculate single-replica capacity for 7-day retention.
3. Multiply by RF and reserve factor; divide by target utilization for provisioned disk.
4. Add internal topics, retry/DLQ, Streams changelogs, and Connect topics.
5. Benchmark broker throughput with RF=3, `acks=all`, compression, and matching consumer patterns.
6. Size broker count for storage and throughput; verify N-1 capacity.
7. Pick partition count from per-partition throughput benchmarks, consumer parallelism, and ordering requirements.
8. Spread replicas across AZs/racks per failure-domain policy.
9. Calculate network ingress, replication, consumer egress, and cross-AZ transfers.
10. Estimate monthly/annual compute, disk, network, observability, DR, and operations costs.
11. Set alerts for disk forecast, p99 latency, under-replicated partitions, lag, and broker saturation.
12. Run performance tests and failure drills before locking in configuration.

Document all assumptions explicitly in the capacity plan. Whenever compression ratio, retention, or consumer group counts change, recalculate storage/network/cost rather than adding brokers by guesswork.

## 15. Capacity Review Table Template

| Category | Baseline | Current | 3-month forecast | Action threshold | Owner |
|---|---:|---:|---:|---|---|
| Peak ingress (MB/s) |  |  |  |  |  |
| Average ingress (MB/s) |  |  |  |  |  |
| Disk used (TB) |  |  |  |  |  |
| Disk growth (TB/day) |  |  |  |  |  |
| Broker CPU p95 |  |  |  |  |  |
| Network utilization p95 |  |  |  |  |  |
| Under-replicated partitions |  |  |  |  |  |
| Consumer lag p95/max |  |  |  |  |  |
| Produce latency p99 |  |  |  |  |  |
| Cross-AZ transfer (GB) |  |  |  |  |  |
| Monthly TCO |  |  |  |  |  |

Review monthly or alongside major releases. For volatile workloads, inspect daily/weekly dashboards and update forecasts ahead of campaigns, peak seasons, or schema changes.

## 16. Common Planning Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sizing only one replica | Disk exhaustion from omitting RF | Multiply by RF and include headroom |
| Using uncompressed record size without compression ratio | Wrong storage/network estimates | Measure compression ratio with real payloads |
| Using averages instead of sustained peaks | Cluster overloads during bursts | Model peak rates and durations |
| Omitting consumer groups | Insufficient network egress and fetch capacity | Count groups and read throughput |
| Ignoring cross-AZ transfers | Artificially low cloud TCO | Include inter-zone replication and fetches |
| Sizing brokers while forgetting Connect/Streams | Shortfall in compute and state disks | Include client workloads and internal topics |
| Omitting N-1 checks | Cluster breaches SLO during broker loss | Benchmark and capacity-test single-broker failure |
| Adding brokers without reassignment | New brokers stay idle, old brokers stay hot | Plan replica rebalancing |
| Increasing partitions without checking keys | Entity ordering disrupted | Controlled migration and partition strategy |
| Scaling on a single CPU threshold | Scales the wrong bottleneck | Correlate latency, queues, disk, network, and lag |
| Ignoring lead times | Scaling finishes too late | Use `DaysToLimit` and forecasts |

## 17. Self-Check Questions

1. Why must a capacity plan cover both producer ingress and consumer egress?
2. How does replication factor impact storage and networking?
3. Why cannot compacted topics be sized solely by `ingress × retention`?
4. Distinguish logical replica size, physical size, and provisioned disk capacity.
5. Why is N-1 capacity calculation necessary?
6. Which traffic flows generate cross-AZ charges?
7. In which cost categories does self-managed Kafka differ from managed Kafka?
8. When is scaling up preferable to scaling out?
9. Why does adding brokers not automatically rebalance existing partitions?
10. How do `DaysToLimit` and lead time inform scaling triggers?

## Conclusion

Evaluating Kafka TCO and cluster scaling criteria must start from real workload data: event rates, record sizes, compression, retention, consumer groups, replication, and fault-tolerance requirements. From those inputs, calculate storage, broker throughput, network, and CPU/RAM, then sum compute, disk, transfer, observability, DR, and operational costs into monthly and annual TCO.

Scale when metrics indicate a constraint will breach SLOs before the next review/provisioning cycle. Use disk growth forecasts, p99 latency, consumer lag, broker saturation, ISR, and recovery times to decide whether to scale up, scale out, reassign partitions, or optimize workloads. A solid capacity plan documents assumptions, headroom, failure scenarios, lead times, and benchmark results so it can be updated whenever traffic or architecture evolves.
