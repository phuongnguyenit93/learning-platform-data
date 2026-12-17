# Trade-offs Between Durability, Latency, Throughput, and Resource Cost

A tracing system is useful only when traces can be retrieved when needed for investigation. However, every increase in data protection consumes resources or processing time: durable write acknowledgements increase latency, replication increases disk and network usage, large batches raise throughput yet lengthen wait times, and large queues absorb bursts yet demand extra RAM or persistent volumes. Operating Jaeger v2 therefore requires choosing a balance based on trace value, recovery targets, and storage capacity.

In Jaeger v2, applications send spans via OpenTelemetry/OTLP to a Collector pipeline. Processors can batch, filter, or sample; exporters forward data to storage. Jaeger Query reads from the backend to serve searches. Some architectures place Kafka between Collectors to decouple ingestion from storage. Each tier has its own acknowledgements, buffers, and failure modes, so end-to-end durability depends on the entire chain rather than a single backend setting.

## 1. Understanding the Four Dimensions to Balance

**Durability** is the ability to retain data across process, node, network, or entire infrastructure zone failures. Durability is commonly described using RPO (maximum acceptable data loss) and RTO (target time to restore service). A system with replicas but no backups can still lose data to accidental deletions or replicated logic errors.

**Latency** is the elapsed time from when an application creates a span until it is accepted or becomes queryable in Jaeger. These two milestones differ: the Collector may ACK once data enters a queue, whereas storage indexes and makes it discoverable to Query only later. Always specify whether you are measuring OTLP ACK latency, exporter write latency, or time until traces appear in the UI.

**Throughput** is the volume of spans or bytes ingested and written per unit of time. Throughput must be measured at every tier: application, Collector, Kafka if present, storage exporter, and backend. One tier can ingest quickly while pushing backlogs onto the next.

**Resource cost** covers CPU, RAM/heap, disk, network, IOPS, node count, replicas, backup operations, and on-call engineering time. Large buffers reduce burst-related data loss yet consume more memory or disk; replicas improve availability yet raise storage and write costs.

| Target to increase | Benefit | Common cost or trade-off |
|---|---|---|
| Durability | Fewer lost spans during incidents | Extra replicas, persistent queues, fsync, or synchronous acks increase I/O and latency |
| Low latency | Traces appear faster | Small batches, frequent refreshes, and minimal buffering raise per-request overhead |
| High throughput | Processes more spans | Large batches, high concurrency, and large buffers consume RAM, CPU, and disk |
| Low cost | Reduces infrastructure and operations | Fewer replicas, shorter retention, or aggressive sampling lower recoverability/investigability |

No single configuration is optimal for every environment. Audit or critical-transaction traces may warrant higher durability than short-lived debug traces. Targets must be set per data class and retention period.

## 2. Durability Is an End-to-End Pipeline Property

Illustrative data flow:

```mermaid
flowchart LR
    A["Application / SDK"] --> B["OTLP receiver"]
    B --> C["Collector processors"]
    C --> D["Sending queue / Kafka"]
    D --> E["Storage exporter"]
    E --> F["Storage backend"]
    F --> G["Index and Query"]
```

Each stage carries a potential loss window:
- The SDK may hold spans in a batch processor or exporter queue; a process crash before export can lose in-RAM data.
- The Collector may ACK requests upon receipt, yet if data is not written to a persistent queue, crashes can still lose batches.
- Kafka stores messages durably per replication and acknowledgement policies, yet messages still expire by retention or get deleted administratively.
- The storage exporter may hit timeouts after the backend wrote part or all of a batch; retries can cause repeated writes.
- The backend may ACK before data is refreshed for search; immediate queryability is not synonymous with power-loss durability.
- Snapshots/backups protect against certain logic errors and accidental deletions, yet carry their own RPO and RTO.

Consequently, map ACK points at every layer. If upstream treats OTLP request success as safe data, while the Collector buffers only in RAM, actual RPO may exceed your target. Likewise, a Kafka ACK does not prove traces reached Jaeger storage.

## 3. Choosing RPO and RTO Based on Trace Value

RPO answers "how much data can we afford to lose during an incident?". RTO answers "how long can it take to restore ingestion or querying?". Targets can differ between live ingestion and historical querying.

Example policy tiers:

| Telemetry tier | Reference RPO | Reference RTO | Typical design considerations |
|---|---|---|---|
| Short-lived debug traces | Minor loss acceptable | Fast recovery, no long archiving | Sampling, bounded queues, short retention |
| Production traces for incident debugging | Lower, minimize span loss on node restarts | Restore ingestion within a defined window | Persistent queues, Kafka replication, storage replicas |
| Audit or compliance-retained traces | Per data policy and regulations | Tested restore workflow | Replication, off-cluster snapshots, access control, and auditing |

Values in this table are discussion examples, not Jaeger defaults. Base RPO/RTO on business requirements, data volume, backend recovery time, and budget.

Zero RPO across an entire pipeline typically requires synchronous acknowledgement protocols at every boundary, not merely enabling replicas. For telemetry systems, this cost can be steep. Many organizations adopt at-least-once with persistent queues and idempotent sinks to minimize loss while accepting potential replays.

## 4. Batch Size and Wait Time

Batching combines multiple spans into a single send. Larger batches improve network efficiency and cut request counts, boosting throughput. In return, the first span in a batch waits for subsequent spans or flush expiration; large batches also consume more memory and yield heavier payloads.

Smaller batches benefit when:
- You want shorter delays from span creation to sending.
- Traffic is low and you do not want to wait to fill a batch.
- The backend caps request sizes or prioritizes low latency.

Larger batches benefit when:
- Traffic is high and per-request overhead is significant.
- The backend handles bulk writes efficiently.
- Network overhead is high and payloads compress well.

Do not tune only maximum span count per batch. Factor in flush timeouts, byte limits, concurrent batches, and span sizes. Traces with large attributes or events can push batches past limits even at low span counts. If exporters flush only when full, low traffic dramatically inflates wait times.

Illustrative OpenTelemetry Collector batch processor configuration:

```yaml
processors:
  batch:
    timeout: 2s
    send_batch_size: 2048
    send_batch_max_size: 4096
```

Exact fields and semantics must be verified for your Collector version. This is an example of the Collector pipeline's batch processor, not Jaeger storage exporter's internal config. Test under realistic traffic while measuring both throughput and p50/p95 export durations.

## 5. In-RAM Queues vs. Persistent Queues

Queues absorb temporary mismatches between ingestion rate and write rate. In-RAM queues offer low latency and simplicity, yet data can be lost on process restarts, OOMs, or node failures. Persistent queues write to disk to resume after restarts, yet increase I/O, volume needs, and acknowledgement latency.

| Queue type | Strengths | Risks/costs |
|---|---|---|
| RAM queue | Fast, minimal config, low latency | Data lost on process/node stop; competes with pipeline for heap |
| Persistent queue | Can recover after restarts; absorbs longer disruptions | Disk I/O, volumes, capacity limits, corruption management, and replays |
| Kafka buffer | Decouples producers/consumers, partitioned storage, retention, and replication | Cluster operations, extra network hop, lag, replay duplicates, and broker costs |

Queues do not raise sustainable throughput if average write speed stays below average ingestion speed. They merely postpone filling up. If ingestion receives 20,000 spans/second while storage writes only 15,000 spans/second over long periods, backlogs keep growing. You must scale sink capacity, intentionally shed load, or adjust sampling.

Estimate how long a queue absorbs bursts:

```text
Buffer time ≈ available queue capacity / (ingestion rate - write rate)
```

This formula applies only when ingestion exceeds write rate and both use matching units. In practice, account for overhead, variable span sizes, byte limits, post-incident drain rate, and safety headroom.

## 6. Kafka Replication and Write Acknowledgements

When using Kafka as a buffer, durability depends on replication factor, in-sync replicas (ISR), producer acknowledgements, broker settings, and broker placement. Higher replication factors tolerate more broker failures, yet raise disk, network replication, and operational costs.

Example producer properties commonly evaluated:

```properties
acks=all
enable.idempotence=true
compression.type=zstd
```

`acks=all` requires brokers to acknowledge across the ISR per Kafka semantics; pair it with an appropriate replication factor and `min.insync.replicas`. If ISR falls short, producers receive errors rather than writing below the required durability level. Producer idempotence prevents duplicates from certain producer retries, yet does not prevent duplicates from consumer replays or repeated storage writes.

Never pick a replication factor based solely on broker count. Spread brokers across independent nodes and availability zones; if all replicas share a single failure domain, a zone outage can destroy every copy. Also size retention and disk to retain backlogs long enough while storage recovers.

A Kafka ACK confirms only that Kafka accepted the message per configuration—not that the trace was written to Jaeger storage. A consumer can crash after storage writes yet before committing offsets, causing redelivery. Sinks should have safe repeat-write semantics or duplicate detection.

## 7. Replicas, Refresh, and Storage Backend Durability

In OpenSearch/Elasticsearch, primary shards and replica shards distribute data across the cluster. Replicas improve node-failure tolerance and serve read queries, yet double or multiply disk usage and add write cost. Place replicas on different nodes or zones from their primaries so one infrastructure fault does not wipe both copies.

Refresh intervals govern when documents become searchable. Frequent refreshes make traces appear sooner in Jaeger Query, yet generate more segments and I/O work. Infrequent refreshes improve write efficiency while delaying visibility of new traces. Refresh is neither fsync nor snapshotting; never use refresh intervals as the sole indicator of durability.

Backends can ACK bulk requests while documents remain unsearchable until refresh. Furthermore, bulk responses can succeed at the HTTP level while individual items fail. Exporters and consumers must inspect per-item statuses or storage client error semantics before marking batches complete.

To protect data:
- Size replicas per availability goals and distribute across failure domains.
- Monitor cluster health, unassigned shards, disk watermarks, and indexing rejections.
- Configure off-cluster snapshot repositories to guard against accidental deletions or logic errors.
- Test restores and confirm Jaeger Query can read recovered traces.
- Set proper retention to avoid full disks forcing backends into read-only mode.

Replicas protect against certain node failures; snapshots protect against certain data or operator errors. The two complement each other and cannot replace one another.

## 8. Sampling Is a Trade-Off Between Cost and Observability

Lowering sampling rates cuts spans transmitted, processed, and stored. That reduces CPU, network, disk, and backend costs, while lowering the odds of finding a specific request. SDK sampling (head sampling) drops traces at inception. Collector tail sampling can retain traces based on status or latency, yet requires buffering and waiting for complete data before deciding.

With tail sampling, memory and latency scale with traces awaiting decision, wait duration, and span size. If the Collector lacks RAM or policies hold traces too long, processors can refuse or drop data. If spans of one trace split across multiple tail samplers, decisions rely on incomplete data.

Never slash sampling solely to relieve an overloaded backend without weighing diagnostic value. You can prioritize error traces, slow traces, or critical services using tailored policies, though the remaining dataset becomes biased. Never use sampled trace counts directly as denominators for request or error rates without adjustment.

## 9. Backpressure and Full-Queue Behavior

Backpressure signals upstream layers that the system cannot accept more data at current speed. If every layer ACKs fast and pushes backlogs into the next queue, incidents stay hidden until RAM or disk runs out.

When queues near full, define intentional behavior:
- Pause or throttle Kafka reads.
- Return errors so upstream retries with backoff.
- Reduce concurrency or batch rate.
- Route unprocessable items to a DLQ if failures are permanent on the main path.
- Drop per explicit policy when preserving system stability outweighs keeping all telemetry.

Never allow silent queue overflows. Monitor queue utilization, oldest item age, retry counts, dropped spans, and drain time. Once storage recovers, drain rate must exceed current ingestion to shrink the backlog; otherwise queues never return to normal.

## 10. Resource Costs and Sizing Estimates

Costs extend beyond raw trace storage. A high-durability setup spans multiple components:

| Component | Resources scaling with load | Primary impact |
|---|---|---|
| Collector batch/queue | Pending spans, payload size, concurrency | RAM or disk, encode/decode CPU |
| Kafka | Ingestion rate, retention, replication factor, partition count | Disk, network, broker CPU, and heap |
| OpenSearch/Elasticsearch | Spans/day, mappings, shards, replicas, retention | Disk, heap, CPU, IOPS, and snapshots |
| Persistent volumes | Queue backlog and outage survival target | Capacity, IOPS, storage class cost |
| Backups/snapshots | Protected data volume and retained copies | Archive storage, network, and restore time |

Rough trace storage capacity estimate:

```text
Primary data/day = spans/day × average indexed size
Primary retention = primary data/day × retention days
Physical storage ≈ primary retention × (1 + replica count) + overhead + reserve
```

This is a starting estimate. Measure real sizes from indices including mappings, segments, compression, and metadata. Reserve disk headroom for merges, shard relocations, recovery, and bursts. Snapshots may use different compression and storage tiers, so size them separately.

For queues, estimate in bytes rather than span counts alone because spans vary widely in attribute/event size. Persistent queues need disk capacity for backlogs spanning storage outages plus safety margin. Never provision volumes strictly equal to estimated averages.

## 11. Designing Tiered Policies

A balanced design partitions responsibility cleanly:

1. **SDK:** use batch processors and sensible exporter timeouts; do not hold batches in RAM too long.
2. **Collector gateway:** use bounded queues, retries with backoff, and metrics for accepted/refused/exported spans.
3. **Kafka (if used):** configure replication, ISR, retention, and producer ACKs per RPO; monitor consumer lag.
4. **Storage exporter:** inspect partial bulk failures, retries, and queue semantics; avoid infinitely retrying mapping or permission errors.
5. **Backend:** size replicas, indices/shards, refresh intervals, and retention to workload.
6. **Backups:** schedule periodic snapshots stored outside the failure domain and test restores.
7. **Query:** track time from export to searchability separately from receiver ACK latency.

Not every Jaeger v2 distribution packages identical extensions/exporters. Component names and config fields depend on the build. Verify schemas for your deployed version; never copy Collector or Kafka exporter snippets verbatim from other examples assuming support.

## 12. Example Configurations Across Three Requirement Tiers

| Usage tier | Reference design | What to accept |
|---|---|---|
| Development | High or no sampling in short tests; small RAM queues; single-node storage | Traces may be lost on restart; never cite as production proof |
| Standard production | Bounded Collector queues; retries with backoff; Kafka or persistent queues if needed; storage replicas; snapshots | Possible replays/duplicates; monitor lag and retention |
| High-retention traces | Persistent buffering; strict Kafka replication/ACKs; idempotent sinks; multi-zone storage replicas; off-cluster snapshots and restore tests | Higher disk/network costs, ACK latency, and operational complexity |

These are architectural patterns, not rigid configurations. If ultra-low ingest latency is paramount, separate ingestion from querying: ACK after writing to a durable buffer while indexing and search run asynchronously. When doing so, communicate UI appearance delays clearly and back buffers with adequate capacity, retention, and alerting.

## 13. Validating Trade-Offs with Load and Fault Tests

Never pick batch sizes, queue sizes, or replicas by guesswork. Build a representative workload with span/second rates, attribute sizes, trace fan-out, and duration distributions matching production. Measure baselines, then vary one factor at a time.

Useful experiments:
- Ramp ingestion rates to locate sustainable throughput and where queues start growing.
- Shut down or isolate one storage node to verify replicas and recovery time.
- Disconnect the backend for a fixed window to verify queues, retries, and RPO.
- Restart the Collector while queues hold data to verify RAM vs. persistent retention.
- Restart the Kafka consumer after backend writes yet before offset commits to test duplicates.
- Lengthen refresh intervals to measure impact on Query visibility timing.
- Test snapshot restores in an isolated environment to measure RTO.

Capture metrics within the same time window:

| Measurement group | Metrics | Question to answer |
|---|---|---|
| Ingestion | OTLP accepted/refused, span rate | Is data lost at the front door? |
| Queue | Utilization, oldest item age, drain rate | How long can buffers endure disruptions? |
| Export | Retries, timeouts, bulk failures | Is the sink keeping up? |
| Storage | Indexing latency, rejections, heap, disk, shard health | Which resource limits the backend? |
| Query | Trace availability delay, search latency | How fast does data surface? |
| Durability | Test traces surviving failures/restarts/restores | What is the actual achieved RPO? |

Tag test trace IDs before running. After faults, look up trace IDs to see which spans survived, went missing, or duplicated. Reconcile layer-by-layer counts to locate loss windows; never rely solely on UI trace totals because sampling and query caps skew results.

## 14. Operations and Alerting

Dashboards should separate ingestion, buffering, exporting, backend, and Query. A single "collector healthy" indicator cannot reveal storage backlogs or unindexed traces.

Essential alerts typically include:
- High or continuously rising queue utilization.
- Oldest message/span age exceeding RPO/RTO targets.
- Sudden spikes in retries, refused spans, or dropped spans.
- Kafka consumer lag failing to drop after backend recovery.
- Bulk rejections, indexing pressure, or disk watermarks crossing thresholds.
- Unassigned replica shards or failed snapshots.
- Elevated delay from OTLP ACK to trace searchability.

Alerts require runbooks: identify the failing layer, check backlogs, throttle ingestion or concurrency, verify remaining capacity, restore the backend, and monitor draining. Never enlarge queues without confirming the sink can drain backlogs within reasonable time.

## 15. Configuration Decision Checklist

- Classify which data tier traces belong to and their investigative value.
- Define explicit RPO, RTO, and retention periods.
- Document ACK points across SDK, Collector, Kafka, and storage.
- Choose batch size, timeout, and concurrency from measured latency and throughput.
- Use persistent queues or Kafka when restart/outage survival is required; size capacity in bytes.
- Set replication and ACKs per failure domains and RPO.
- Distinguish replicas, refreshes, and snapshots; never treat them as interchangeable.
- Define clear backpressure and full-queue behaviors.
- Tune sampling to balance cost with observability.
- Monitor retries, lag, drops, bulk rejections, disk, heap, and Query availability delay.
- Test node failures, restarts, disconnections, and restores before production.
- Verify duplicates and replay behavior across crash windows.

Durability, latency, throughput, and resource cost interact directly across every layer of Jaeger v2. Batching and queues boost efficiency yet require bounding wait times and backlogs; Kafka replication and storage replicas reduce data loss risk yet add disk and network overhead; fast refreshes surface traces sooner yet raise I/O; snapshots add recoverability yet cost space and restore time. By defining RPO/RTO, measuring real loads, and testing failure modes, operations teams can select configurations aligned with trace value rather than optimizing any single metric in isolation.
