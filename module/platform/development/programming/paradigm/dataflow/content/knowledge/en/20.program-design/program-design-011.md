# Assessing Resources and Operational Conditions Before Deployment

## 1. Why Assess Before Deployment?

In **DATAFLOW_PROGRAMMING**, a program is typically structured as a graph of sources, operators, data flows, and sinks. Each operator can consume CPU, memory, network, storage, and state differently. A pipeline that runs smoothly with a few thousand events in development may not run reliably under millions of events per hour, large payloads, bursty traffic, or slow downstream services.

Pre-deployment assessment answers key questions:

- How much data must the pipeline handle during normal load, peak hours, and bursts?
- What are the targets for latency, throughput, availability, and recovery time?
- Which operators consume the most CPU, memory, network, or state storage?
- What initial worker counts, parallelism, queue capacities, and concurrency limits should be configured?
- If sources, workers, networks, or sinks fail, how is data retained and reprocessed?
- Who monitors the system, responds to alerts, mitigates incidents, and decides rollbacks?

No single CPU or RAM number fits every pipeline. Decisions must be grounded in actual workloads, data semantics, dependency limits, and operational goals.

```mermaid
flowchart TD
    R["Business requirements and SLOs"] --> W["Workload characterization"]
    W --> C["Capacity and resource modeling"]
    C --> D["Topology, state, and recovery design"]
    D --> T["Load / stress / fault testing"]
    T --> G{"Go/no-go criteria met?"}
    G -->|Yes| P["Controlled rollout"]
    G -->|No| C
    P --> O["Observability and operations"]
```

This lesson belongs to the **Program Design** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow programming model—where dependencies are represented as graphs—along with pipeline design, stream joining, scheduling, backpressure, distributed execution, and implementations using CompletableFuture or Reactive Streams. This lesson focuses on turning requirements into a verifiable resource and operational plan before shipping a pipeline to production.

After this lesson, you will be able to:

- Define workloads, SLOs, and data bounds before selecting resources.
- Estimate worker capacity, parallelism, memory, network, state, and checkpoints.
- Identify bottlenecks, data skew, and limits from external services.
- Choose deployment topologies, scaling strategies, and recovery plans.
- Define metrics, alerts, runbooks, access controls, and rollback plans.
- Design load, stress, and fault-injection tests with explicit go/no-go criteria.

## 2. Starting from Business Requirements and SLOs

Before selecting workers or frameworks, establish the business outcomes the pipeline must guarantee. For example, a transaction-processing pipeline might need to update reports within 10 seconds, lose zero confirmed transactions, and recover from failures within 5 minutes.

Targets must be specified with clear measurements and scopes:

| Target | Question to Answer | Example |
|---|---|---|
| Throughput | How many records per second/hour? | 8,000 events/second at peak |
| Latency | Measured from which start point to which end point? | p95 under 3 seconds from ingest to sink |
| Availability | Over what window and measured by what criteria? | 99.9% monthly |
| Data correctness | Are losses, duplicates, or late updates allowed? | Zero lost committed transactions; duplicates eliminated |
| Recovery time | How long to resume processing after failure? | 5-minute RTO |
| Recovery point | Maximum confirmed data that can be lost? | Zero RPO for protocol-committed data |
| Freshness | How stale may output data be? | Dashboard lag at most 15 seconds |
| Retention | How long are events, state, and logs kept? | Events 30 days, audit logs 1 year |

### 2.1. Distinguishing Latency, Freshness, and Processing Time

Latency typically measures how long a record takes to traverse the pipeline. Freshness measures how current outputs or displayed data are. Processing time is when an operator runs; event time is when the event occurred per source. A pipeline with low processing latency can still have poor freshness if the source lags by several minutes.

Explicitly define start and end points of measurements. For example:

\[
L_{end-to-end}=t_{sink\_commit}-t_{source\_ingest}
\]

If business rules require measuring from when the event actually happened, use reliable event times and address clock skew/late events via explicit policies.

### 2.2. Use Percentiles Rather Than Averages Alone

Average latency can hide a subset of severely slow records. Track p50, p95, p99, and contextual maxima. SLOs should specify percentiles, measurement windows, and acceptable violation ratios.

For example, "p99 under 5 seconds per 5-minute window" is far more concrete than "the pipeline must be fast." Stating only "average under 1 second" allows some records to stall for minutes while the average still looks green.

## 3. Characterizing Workloads Before Sizing

Workloads are more than average record counts. Describe sizes, distributions, arrival patterns, skew, and state characteristics.

| Property | What to Measure or Estimate | Why It Matters |
|---|---|---|
| Arrival rate | Average, peak, bursts, seasonality | Governs ingest capacity |
| Payload size | Average, p95, maximum | Affects network, memory, and serialization |
| Record complexity | Field counts, nesting, schema evolution | Affects parsing/validation |
| Key distribution | Cardinality, hot keys, skew | Governs partitioning and parallelism |
| Event-time disorder | Lateness, out-of-order arrivals, clock skew | Affects watermarks and window state |
| State growth | Key count, windows, TTL, state size | Governs RAM and storage |
| Fan-out | Outputs or join matches per input | Can amplify downstream load |
| External calls | QPS, latency, quotas, timeouts | Bounds concurrency and throughput |
| Retention/replay | Storage duration and replay capability | Affects storage, recovery, and dedup |

### 3.1. Average Load vs. Peak Load

If a source emits 2,000 events/second most of the time but spikes to 12,000 events/second for 3 minutes every hour, sizing for 2,000 will build large backlogs during peaks.

Retain sufficiently long time series to spot per-second/minute/hour peaks, short bursts, daily cycles, post-outage batch replays, reconnect storms, and irregular events like campaigns or end-of-day cutoffs.

If peaks cannot be absorbed instantaneously, determine how long queues can buffer them and how long draining the backlog afterward will take.

### 3.2. Payloads and Fan-Out

A 2 KB event and a 200 KB event carry completely different costs at the exact same record rate. Joining one event with 50 rows produces 50 outputs; a one-to-one map does not create comparable amplification.

Estimate byte rate:

\[
InputBytesPerSecond=\lambda\times S_{avg}
\]

Where \(\lambda\) is records/second and \(S_{avg}\) is average record size in bytes. When sizing networks and memory, also account for p95/p99 payloads and serialization overhead.

### 3.3. Cardinality and Hot Keys

High cardinality increases state entries, indexes, and metadata. Hot keys overload specific partitions compared to others. An average of 1,000 events/second across 100 partitions does not mean every partition receives exactly 10 events/second.

Measure per-key distributions and top-N keys, not only aggregate throughput. If one key carries most of the load, adding parallelism may not help because every event for that key routes to the same owner.

## 4. Capacity Modeling and Worker Counts

First, benchmark the sustainable capacity of a single worker on a representative workload with the intended code version, serialization format, state backend, and machine profile.

Let:

- \(\lambda\): required input rate (records/second);
- \(\mu\): sustainable capacity of one equivalent worker;
- \(u\): target utilization, less than 1 to preserve headroom;
- \(n\): required number of equivalent workers.

Initial estimate:

\[
n\ge\left\lceil\frac{\lambda}{u\mu}\right\rceil
\]

For example, peak is 8,000 records/second, each worker sustains 2,500 records/second, and target utilization is 70%:

\[
n\ge\left\lceil\frac{8.000}{0,7\times2.500}\right\rceil=5
\]

The simple model suggests at least 5 equivalent workers. This is not yet final: add requirements for HA, state restores, sink capacity, network overhead, data skew, and worker failures.

### 4.1. Calculating Capacity by Graph Bottleneck

For sequential stages, maximum pipeline throughput is bounded by the lowest-capacity stage after accounting for parallelism:

\[
C_{pipeline}\le\min(C_1,C_2,\ldots,C_k)
\]

For instance, the source reads 20,000 records/second, parse handles 18,000, enrich handles 7,000, and the sink writes 6,000. Scaling the source or parser will not push final throughput past the sink's capacity unless downstream stages also scale.

With fan-out, one input yields multiple outputs; with filters, only a fraction passes through. Measure input/output rates at every operator and size capacity against actual per-stage record rates.

### 4.2. Headroom and Fault Tolerance

Never design workers to run continuously near 100%. Reserve headroom for bursts, GC, checkpoints, rebalances, retries, and losing a worker.

If throughput must hold while losing one worker, verify:

\[
(n-1)\times u\mu\ge\lambda_{required}
\]

This simple model assumes uniform workers. If state partitions cannot migrate instantly or a hot key sits on the failed worker, recovery time also depends on checkpoints and reassignment.

## 5. Sizing CPU and Parallelism

CPU usage depends on per-record computation, serialization, compression, hashing, encryption, garbage collection, and callback scheduling.

A practical process:

1. Measure CPU per record at each operator.
2. Identify CPU-bound operators via busy time and profiling.
3. Pick parallelism sufficient to spread load without exceeding useful partitions/key groups.
4. Test at peak load and observe throughput as parallelism scales.
5. Stop increasing when throughput plateaus or coordination overhead outweighs gains.

### 5.1. Parallelism Does Not Mechanically Equal CPU Count

CPU-bound operators typically align near available cores, while I/O-bound operators may need more concurrent tasks to overlap wait times. Conversely, too many tasks raise context switching, queuing, memory, and checkpoint metadata overhead.

Parallelism is also bounded by source partition counts, key groups/shards, state splitability, external service concurrency limits, allowed database connections, and runtime topology.

### 5.2. Never Scale Sources in Isolation

If source parallelism increases without scaling downstream capacity, backlogs simply shift to the next queue. Inspect the full graph to see where backpressure originates, then scale bottleneck operators and their associated dependencies together.

## 6. Sizing Memory and State

Memory holds far more than just in-flight objects. Pipelines consume RAM for operator and keyed state, window/timer/join buffers, network buffers and bounded queues, in-flight async requests, caches/indexes, serialization buffers, runtime metadata, and thread stacks.

A general estimate:

\[
M_{required}\approx
M_{state}+M_{buffers}+M_{inflight}+M_{cache}+M_{runtime}+M_{headroom}
\]

This decomposition structures budgeting; each component needs measurement or benchmarking. Avoid double-counting overlapping metrics—for instance, off-heap state backends and heap caches may report in separate memory pools.

### 6.1. Estimating State

With \(N\) keys, average state size \(S_k\), and overhead/index \(O\):

\[
M_{state}\approx N\times(S_k+O)
\]

For example, 2 million customer keys averaging 400 bytes of state and 250 bytes of overhead/index:

\[
M_{state}\approx2.000.000\times650=1,3\text{ GB}
\]

This excludes replicas, checkpoint buffers, caches, and fragmentation. Measure actual sizes in the target state backend rather than relying solely on theoretical Java object sizes.

### 6.2. Windows and Allowed Lateness

Longer windows, larger allowed lateness, or more keys hold state longer. Window state estimates must account for concurrently open windows, active keys per window, retained accumulators/records, post-watermark retention time, and potentially extending session windows.

TTLs are safe only when aligned with business semantics. Expiring state too early breaks late-event updates or joins.

### 6.3. Buffers and In-Flight Requests

If an async operator permits up to \(I\) concurrent requests averaging \(S_i\) bytes of state/payload each, memory usage approximates:

\[
M_{inflight}\approx I\times S_i
\]

Beyond payloads, there are callbacks, futures, timers, and connection metadata. Bounding in-flight requests is part of resource planning, not merely a performance knob.

## 7. Sizing Network, Storage, and Checkpoints

### 7.1. Network

Networks carry inputs, outputs, shuffles, broadcasts, replication, and state migration. Baseline estimate:

\[
B_{network}\ge B_{input}+B_{shuffle}+B_{output}+B_{replication}
\]

Add protocol, compression, encryption, and burst overhead. With shuffles, one record can traverse the network multiple times across stages. Measure bytes/second per link or worker and check real NIC/network throughput.

### 7.2. Storage and Retention

Storage holds source logs, checkpoints, savepoints, state backends, DLQs, audit trails, and output staging. Size capacity using write rates (bytes/second), retention periods, replication factors, checkpoint intervals and snapshot sizes, retained snapshot counts, compaction/cleanup speeds, and surges during replays/backfills.

A system with ample disk capacity but low IOPS or throughput can still suffer slow checkpoints.

### 7.3. Checkpoint Bandwidth

If a checkpoint has size \(S_c\) and must complete within time \(T_c\), minimum average write bandwidth is:

\[
B_{checkpoint}\ge\frac{S_c}{T_c}
\]

For example, a 30 GB snapshot finishing in 60 seconds needs at least roughly 500 MB/second effective write bandwidth, excluding overhead and contention from other workloads.

Checkpoint intervals, state size, and storage bandwidth must be designed together. Overly frequent checkpoints add overhead; overly sparse checkpoints increase how much data must replay after failures.

## 8. Queues, Backpressure, and Backlog Catch-Up

Bounded queues can absorb brief bursts. If producers persistently outpace consumers, backlogs still grow:

\[
\frac{dQ}{dt}=\lambda-\mu
\]

When \(\lambda>\mu\), time until an initially empty queue of capacity \(K\) fills is:

\[
t_{full}\approx\frac{K}{\lambda-\mu}
\]

For example, producer emits 9,000 records/second, consumer processes 7,000 records/second, and queue capacity is 40,000 records. The queue fills in about 20 seconds if rates stay constant.

### 8.1. Backlog Drain Time

After a burst, if input drops back to \(\lambda_{normal}\) and consumer capacity is \(C\), approximate time to drain backlog \(B\) is:

\[
t_{drain}\approx\frac{B}{C-\lambda_{normal}}
\]

This requires \(C>\lambda_{normal}\). If capacity merely equals normal input, the backlog never shrinks.

### 8.2. Choosing Full-Queue Policies

- Propagate backpressure back to sources;
- Pause/resume partitions if connectors support it;
- Lower concurrency or ingest rate;
- Batch/combine to cut message counts;
- Spill to storage if semantics allow;
- Reject or route to DLQ per contract;
- Scale consumers if bottlenecks are parallelizable.

Never use unbounded queues to hide insufficient capacity. Bound by both item count and bytes, and alert before queues reach critical levels.

## 9. External Dependencies and Limits

A pipeline can have plenty of CPU yet miss throughput targets due to external dependency limits.

| Dependency | Limits to Identify |
|---|---|
| Database | QPS, connection limits, transaction latency, lock contention, IOPS |
| HTTP API | Rate limits, per-tenant quotas, timeouts, concurrency, and `Retry-After` |
| Message broker | Partition counts, consumer groups, retention, throughput, max message size |
| Object storage | Request rates, throughput, consistency, and request costs |
| Schema registry | Lookup latency, caching, and compatibility policies |
| Secrets/config service | Availability, rotation, and rate limits |
| Analytics sink | Batch sizes, commit latency, dedup/upsert semantics |

### 9.1. Limiting Concurrency

If an external API permits at most 500 concurrent requests or 2,000 requests/second, adding workers can push the entire system past quota. Enforce shared semaphores/bulkheads or concurrency limits per dependency, tenant, or API key.

### 9.2. Timeouts and Retries

Timeouts must be shorter than business deadlines and aligned with dependency latency. Retries need exponential backoff, jitter, retry budgets, and idempotency keys for side effects. Otherwise, a slow dependency can be overwhelmed further by a retry storm.

### 9.3. Bulkheads and Circuit Breakers

Bulkheads isolate pools/queues so one slow dependency does not starve the entire pipeline. Circuit breakers temporarily halt calls when failure rates breach thresholds. These mechanisms complement backpressure and retries; they do not replace bounding total load.

## 10. Designing Deployment Topologies

Topologies must reflect failure domains and data paths: worker counts and placement, zone/rack/host distribution, source partitions and consumer ownership, operator parallelism and chaining, network shuffles and locality, state backends and storage placement, checkpoint coordinators and metadata stores, and sink transaction/commit boundaries.

### 10.1. High Availability

When node or zone fault tolerance is required, never place all replicas, checkpoints, or critical dependencies in the same failure domain. Test recovery when losing a worker, rack, or zone matching the designed redundancy level.

### 10.2. Placement and Locality

Placing operators near data or state backends reduces network latency. However, locality must not undermine failover capability. Balance data locality, load distribution, failure domains, and cross-zone costs.

### 10.3. Sources and Sinks

Check whether source partition counts support target parallelism, whether sources support replay, whether sinks offer upsert/idempotency or transactions, and how the system behaves during temporary sink outages. Coordinate source offsets and sink commits with checkpoints if loss-free/duplicate-free guarantees are required.

## 11. State, Checkpoints, and Recovery Plans

Before deployment, determine which state is keyed, operator, or broadcast state; where state lives and its expected size; checkpoint intervals, timeouts, and retention; how source offsets/splits are snapshotted; whether timers, watermarks, windows, and dedup state recover; whether sinks use transactions or idempotent writes; how long checkpoint restores take; and how long replaying post-restore backlogs takes to catch up.

### 11.1. Recovery Time

Approximate recovery time:

\[
T_{recovery}=T_{detect}+T_{restart}+T_{restore}+T_{replay}+T_{warmup}
\]

Measure each term via fault injection. Measuring only process restart time misses state restoration and backlog replay, which often dominate recovery duration.

### 11.2. RPO and Checkpoints

The latest checkpoint sets the recoverable baseline, while actual RPO also depends on source retention, checkpoint completion, sink commit protocols, and external side-effect semantics. Never claim "zero data loss" simply because checkpointing is enabled.

### 11.3. Periodic Restore Drills

An untested checkpoint is insufficient proof of recoverability. Run restore drills in production-like environments, verifying serializer compatibility, state completeness, source offsets, and output consistency.

## 12. Security and Data Governance

Deployment readiness also covers access control and data protection:

- Authenticate and authorize sources, brokers, state backends, and sinks;
- Use secret managers rather than putting credentials in source or public configs;
- Encrypt data in transit and at rest where required;
- Apply least-privilege permissions;
- Manage credential and certificate rotation;
- Classify sensitive data and apply masking policies;
- Define retention, deletion, and audit rules;
- Control access to dashboards, logs, and checkpoints containing payloads.

Checkpoints can contain complete business records. Treat them like production data: enforce read permissions, retention, encryption, and deletion policies.

## 13. Observability and Operability

A production-ready pipeline exposes enough signals for operators to detect and localize issues.

| Category | Required Metrics / Logs |
|---|---|
| Throughput | Input/output records and bytes per second |
| Latency | p50/p95/p99 end-to-end and per operator |
| Queues | Depth, capacity, oldest item age, buffer occupancy |
| Backpressure | Busy/idle/backpressured time |
| Resources | CPU, heap, off-heap, GC, disk, network |
| State | State bytes, key count, state growth, hot-key skew |
| Checkpoints | Duration, size, alignment, failures, restore time |
| Reliability | Restart count, retry count, failed records, DLQ depth |
| Dependencies | Error rates, latency, quotas, connection pools |
| Correctness | Duplicates, late events, schema rejections, reconciliation mismatches |

### 13.1. Alerts Must Be Actionable

Useful alerts state conditions, impact, owners, and runbooks. Examples:

- Consumer lag rises continuously for 10 minutes: inspect bottleneck operator throughput and dependencies;
- Repeated checkpoint failures: check storage, alignment, and state size;
- Oldest DLQ item age breaches SLA: pause auto-replay and investigate error classes;
- Sink error rate spikes: inspect quotas, connection pools, and idempotency;
- State growth exceeds projections: check TTLs, key cardinality, and window retention.

Avoid alerting solely on high CPU unless tied to SLOs or concrete actions.

### 13.2. Runbooks

Runbooks should document:

1. Symptoms and dashboards to open.
2. How to isolate the failing operator/source/sink.
3. Safe mitigations such as pausing sources, lowering concurrency, or rolling back.
4. How to inspect checkpoints and offsets before replaying.
5. Escalation criteria to dependency owners.
6. How to verify data correctness after recovery.

Operations that risk dropping or replaying data must specify clear preconditions and authorized roles.

## 14. Pre-Go-Live Testing

Do not test only the happy path. Test suites should simulate production-like workloads and operational conditions.

| Test Type | Objective |
|---|---|
| Functional | Business outputs and schemas are accurate |
| Load | Meets throughput/SLOs at target load |
| Stress | Identifies breaking points and overload behavior |
| Burst | Evaluates queues and backpressure under sudden spikes |
| Soak | Detects memory leaks, state growth, and degradation over time |
| Skew/hot keys | Tests unbalanced partitions |
| Dependency degradation | Timeouts, rate limits, slow sinks, and connection drops |
| Failure injection | Worker/node/network crashes and restarts |
| Checkpoint/restore | Measures restore duration and verifies state/offsets |
| Replay/reconciliation | Ensures duplicates introduce no discrepancies |
| Security | Verifies permissions, secrets, encryption, and audits |

### 14.1. Testing Above Expected Load

If peak target is 8,000 records/second, also test above target per capacity policy—e.g. 10,000 or 12,000 records/second. The goal is seeing how the pipeline degrades, how queues grow, and when backpressure or admission control kicks in.

### 14.2. Soak Testing

A pipeline may run cleanly for 10 minutes yet leak state or memory steadily over 24 hours. Soak tests catch uncleaned state, accumulating queues, connection leaks, growing checkpoints, worsening GC pauses, filling log/audit storage, and timers or dedup state retained longer than expected.

### 14.3. Fault Injection

Stop workers, slow down sinks, sever networks, force checkpoint timeouts, or make dependencies return 429/503. Verify the pipeline recovers within RTO without losing committed data or creating unauthorized duplicate side effects.

## 15. Deployment and Rollback Plans

A controlled rollout typically follows:

1. Verify artifacts, configs, schemas, and secrets match the target environment.
2. Verify quotas, network routes, storage, broker partitions, and permissions.
3. Take a checkpoint/savepoint or confirm state bootstrap procedure.
4. Roll out a canary on a fraction of traffic or partitions where architecture permits.
5. Compare outputs, latency, lag, error rates, and resources against baseline.
6. Ramp traffic incrementally as criteria pass.
7. Retain prior versions and checkpoints during the verification window.
8. Roll back if correctness, SLOs, or recovery criteria fail.

### 15.1. Go/No-Go Criteria

Release decisions should follow pre-agreed criteria:

- Throughput meets expected peak with headroom;
- p95/p99 latency meets SLOs;
- Queues/backpressure stay stable without unbounded growth;
- Memory/state/checkpoints fit within budgets;
- Restore drills meet committed RTO/RPO;
- Dependency quotas and sink throughput suffice;
- Duplicate, late-event, and DLQ policies exist;
- Alerts, dashboards, and runbooks are ready;
- Security/access reviews are complete;
- Rollbacks have been rehearsed or verified.

If any critical criterion fails, document the risk, owner, and acceptance conditions before going live.

## 16. Worked Example: Pre-Deployment Pipeline Assessment

Consider a pipeline processing transaction events:

```text
Broker
  -> Parse / Validate
  -> Enrich account profile (HTTP)
  -> Keyed aggregate by accountId
  -> Database sink
```

Measured input assumptions:

| Property | Assumed Value |
|---|---:|
| Average input | 3,000 events/second |
| Peak input | 8,000 events/second |
| Average payload | 1.5 KB |
| p99 payload | 8 KB |
| Benchmarked worker capacity | 2,500 events/second |
| Target utilization | 70% |
| HTTP dependency quota | 4,000 requests/second |
| End-to-end p95 SLO | 3 seconds |
| Recovery time objective | 5 minutes |

### 16.1. Initial Worker Sizing

Target capacity per worker:

\[
2.500\times0,7=1.750\text{ event/s}
\]

Workers for peak:

\[
n=\left\lceil\frac{8.000}{1.750}\right\rceil=5
\]

If one worker failure must be tolerated while still sustaining peak, check:

\[
(n-1)\times1.750\ge8.000
\]

With 5 workers, surviving capacity after losing one worker is 7,000 events/second, short of peak. Under the simple model, at least 6 workers are needed so 5 remain active after a single failure. This remains an initial sizing; verify state partitioning and sink bottlenecks.

### 16.2. Checking the HTTP Dependency

If every event makes one HTTP call, peak 8,000 events/second exceeds the 4,000 requests/second quota. Adding workers will not solve this. Profile caching, batched lookups, skipping unnecessary enrichments, concurrency limits, or quota increases are needed. If caching with a TTL, confirm business-acceptable data freshness.

### 16.3. Checking Input Network Bandwidth

At 1.5 KB average payload:

\[
8.000\times1,5\text{ KB}=12.000\text{ KB/s}\approx12\text{ MB/s}
\]

This is peak input payload only, excluding protocol framing, replication, shuffles, outputs, and state transfers. Use p99 payload sizes to verify burst memory and network buffers.

### 16.4. Identifying State and Recovery Risks

Keyed aggregation retains state by `accountId`. Measure active accounts, state size per key, TTLs, and state growth rates. Checkpoints must align with broker offsets and sink commit semantics. Restore drills must prove jobs resume from exact offsets, totals neither miss nor double-count, and `restore + replay` stays inside the 5-minute RTO.

### 16.5. Go/No-Go Conclusion for the Example

Under these assumptions, initial worker sizing is 6 equivalent workers to tolerate one worker failure at peak. However, the pipeline is **no-go** for deployment until the 4,000 requests/second HTTP bottleneck is resolved, sink throughput is verified, state/checkpoints are measured, and restore/fault tests pass. Picking the right worker count cannot compensate for an under-provisioned dependency.

## 17. Self-Practice Exercises

**Exercise 1 — Worker Sizing.** Peak input is 12,000 records/second. One worker sustains 3,000 records/second at 75% target utilization. What is the minimum worker count under the simple model? How many are needed to survive one worker failure at peak?

**Exercise 2 — Queues.** A producer emits 10,000 records/second, consumer processes 7,500 records/second, and an initially empty queue has capacity 50,000 records. Estimate how long until the queue fills if rates hold.

**Exercise 3 — Draining Backlogs.** Backlog is 900,000 records. Normal input is 2,000 records/second, consumer capacity is 5,000 records/second. Estimate drain duration under steady capacity.

**Exercise 4 — State Sizing.** A pipeline holds 1.5 million keys, each needing 500 bytes of state and 300 bytes of overhead/index. Estimate raw state size. List memory components not yet included.

**Exercise 5 — Checkpoint Bandwidth.** A 24 GB snapshot must write within 40 seconds. Calculate minimum average write bandwidth in decimal GB per second. Why reserve headroom?

**Exercise 6 — Dependency Bottleneck.** A pipeline receives 6,000 events/second and every event calls an HTTP API capped at 3,000 requests/second. Name three mitigations and risks to verify.

**Exercise 7 — SLOs.** A pipeline has p50 latency of 200 ms yet p99 latency of 12 seconds against a 5-second p99 SLO. Why can we not declare the system compliant from p50? List additional metrics to inspect.

**Exercise 8 — Go/No-Go.** Load tests pass target throughput, yet restore tests take 12 minutes against a 5-minute RTO. Should the team go live? Propose improvements and re-verification steps.

### Suggested Answers

- **Exercise 1:** Target capacity per worker is 3,000 × 0.75 = 2,250 records/s. Requires ceil(12,000 / 2,250) = 6 workers. To survive one failure under uniform assumptions, 7 workers are needed.
- **Exercise 2:** Net buildup is 2,500 records/s. Queue fills in 50,000 / 2,500 = 20 seconds.
- **Exercise 3:** Spare capacity is 5,000 - 2,000 = 3,000 records/s. Draining takes 900,000 / 3,000 = 300 seconds (5 minutes).
- **Exercise 4:** Raw state is 1,500,000 × 800 = 1.2 GB. Excludes other object/runtime overhead, buffers, caches, timers, checkpoint staging, replication, and headroom.
- **Exercise 5:** 24 / 40 = 0.6 GB/s. Headroom is needed for storage contention, metadata, concurrent checkpoints, and snapshot size variance.
- **Exercise 6:** Cache/batch lookups; reduce or coalesce calls; or negotiate higher quotas/split flows within limits. Verify cache freshness, batch semantics, rate limits, timeouts, retries, and concurrency.
- **Exercise 7:** p50 only describes the median; p99 violates the SLO so the system is non-compliant. Inspect per-operator latency, queue depths, backpressure, hot keys, dependency latency, payload sizes, and retries.
- **Exercise 8:** No-go if the 5-minute RTO is a hard requirement. Optimize state size/backend, checkpoint/restore parallelism, storage/network bandwidth, and replay throughput; then re-run restore drills under production-representative load and state.

## 18. Summary

Pre-deployment resource assessment begins with business requirements and SLOs, then measures workloads across arrival rates, bursts, payloads, key distributions, fan-out, state growth, and dependency quotas. Use sizing models to estimate workers, parallelism, memory, networks, storage, and checkpoints—treating those numbers as hypotheses to validate with benchmarks.

In **DATAFLOW_PROGRAMMING**, whole-graph throughput is capped by its weakest operator or dependency. Bounded queues and backpressure protect the system when load exceeds capacity; checkpoints, source offsets, sink semantics, and state restoration determine recoverability. A pipeline is ready to go live only when load, stress, soak, dependency-degradation, and restore tests satisfy agreed criteria, alongside ready dashboards, alerts, runbooks, access controls, and rollbacks.
