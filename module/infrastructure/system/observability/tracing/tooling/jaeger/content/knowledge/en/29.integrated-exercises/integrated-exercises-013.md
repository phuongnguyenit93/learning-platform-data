# Load Testing, Capacity Planning, and Upgrade Verification

A Jaeger v2 deployment can perform well under low load yet start losing traces, showing higher query latency, or accumulating queues as traffic climbs. Guessing at adding replicas or CPU does not solve every bottleneck: receivers can become network-bound, processors can run short on CPU, exporters can stall waiting on storage, and the Query service can suffer from backend index and shard bottlenecks.

This hands-on exercise combines three activities: controlled load testing, capacity planning from span generation rates and retention windows, and Jaeger v2 upgrade rehearsals. The goal is to find pipeline limits, forecast required resources, spot degradation before production outages occur, and prove an upgraded release can still ingest and query data against agreed criteria.

Numbers, ports, metric names, and configurations in this lesson are illustrative examples. Verify the exact schemas of your Jaeger v2 distribution, OpenTelemetry Collector components, storage backend, and live infrastructure before applying.

## 1. Exercise Objectives and Scope

After completing this exercise, learners can:

- Build workloads representative of the system's trace traffic.
- Measure spans/second, traces/second, bytes/second, and trace sizes.
- Test ingestion, processing, exporter queues, storage, and the Query service.
- Design ramp, steady-state, burst, soak, and failure tests.
- Estimate storage capacity based on sampling, retention, and replication.
- Size CPU, memory, network, disk, and backend capacity.
- Separate ingest limits from query limits.
- Rehearse upgrades in a staging environment containing sample data.
- Define stop conditions, rollback triggers, and acceptance criteria.

Scope covers Jaeger v2 receivers/pipelines, the Query service, and trace storage. If your architecture includes an OpenTelemetry Collector gateway, Kafka, OpenSearch/Elasticsearch, or object storage, include those components in the diagram and measure them separately. Do not treat Jaeger as a standalone process if the live path depends on intermediary services.

## 2. Mapping the Architecture and Identifying Measurement Points

Before generating load, document the trace path and every measurement point:

~~~text
Application / SDK
      |
      | OTLP gRPC or HTTP
      v
Collector gateway (optional)
      |
      v
Jaeger v2 receiver
      |
      v
Processors / sampling / batch
      |
      v
Exporter queue / workers
      |
      v
Trace storage
      |
      v
Jaeger Query service
      |
      v
UI / Query API

Prometheus or monitoring system
      |
      +---- receiver / processor / exporter metrics
      +---- process and Kubernetes metrics
      +---- storage backend metrics
      +---- Query latency and error metrics
~~~

For each component, record:

| Component | What to measure | Question |
|---|---|---|
| Application/SDK | Export rate, retries, dropped spans | How many spans does the app generate and ship? |
| OTLP receiver | Accepted/refused requests and spans | Can the receiver absorb incoming load? |
| Processor | Processing errors, memory, latency if available | Do filters or processing throttle the pipeline? |
| Exporter | Sent/failed spans, queue, retries | Is storage keeping up with ingest? |
| Storage | Write latency, rejections, disk, heap, shard health | Does the backend have enough throughput and capacity? |
| Query | Search/get latency, errors, concurrency | Can users locate traces within latency budgets? |
| Kubernetes | CPU throttling, memory, restarts, network | Are Pods constrained by resource limits or scheduling? |

Document replicas, Services, endpoints, protocols, ports, namespaces, and network paths explicitly. If Query and ingest run in the same process/Pod, note that because CPU or memory pressure from one role affects the other.

## 3. Building a Workload Model

Never represent tracing load with a single requests/second number alone. One request might generate a single span or dozens of spans, and span size varies by attributes, events, links, and resource metadata.

Variables to define:

- `R`: business requests per second.
- `S`: average spans per request.
- `P`: fraction of traces retained after sampling, from `0` to `1`.
- `B`: average size of a serialized span, in bytes.
- `T`: retention duration, in days.
- `F`: empirical overhead factor for storage, indices, metadata, and replicas.

Estimating spans/second:

~~~text
spans_per_second = R * S * P
~~~

Estimating raw data rate:

~~~text
raw_bytes_per_second = spans_per_second * B
~~~

Estimating raw daily volume:

~~~text
raw_bytes_per_day = raw_bytes_per_second * 86400
~~~

Preliminary storage capacity:

~~~text
storage_estimate = raw_bytes_per_day * T * F
~~~

This is a starting model. `F` is not a universal constant; measure it on your actual backend because compression, index structures, shard replicas, segment merges, metadata, and retention can make stored size differ significantly from raw OTLP payloads.

## 4. Example Load and Storage Calculation

Suppose a test system has:

| Parameter | Illustrative value |
|---|---:|
| Request rate `R` | 1,000 requests/second |
| Average spans `S` | 4 spans/request |
| Sampling `P` | 25% |
| Span size `B` | 1,500 bytes |
| Retention `T` | 7 days |

Post-sampling span rate:

~~~text
1,000 * 4 * 0.25 = 1,000 spans/second
~~~

Raw payload rate:

~~~text
1,000 * 1,500 = 1,500,000 bytes/second
~~~

Raw daily volume:

~~~text
1,500,000 * 86,400 = 129,600,000,000 bytes
                         ~= 129.6 GB/day
~~~

Over 7 days, raw payload totals roughly 907.2 GB in decimal units. Actual storage can be higher due to indices, metadata, replicas, and backend overhead. Measure `F` empirically using representative data rather than picking an arbitrary generic multiplier.

Also budget for burst traffic, backend write outages, queue backlogs, and migration overlap windows. If the backend has a replication factor greater than one, physical space scales with replica topology and engine storage mechanics.

## 5. Measuring Span Size with Real Data

Span size depends on:

- Attribute count.
- String value lengths.
- Events and event attributes.
- Links.
- Resource attributes and instrumentation scope.
- Encoding and protocol.
- Network or storage compression.

Create a representative trace mix covering simple spans, attribute-heavy spans, spans with events, and multi-service traces. Send them over the exact same OTLP path as production and measure byte rates at the sender, receiver, or exporter. Never size purely from minimal toy spans if real workloads carry rich metadata.

Avoid putting sensitive payloads or personal data into load-test workloads. Use synthetic data matching realistic size distributions. Clarify whether measurements reflect wire bytes, uncompressed bytes, or backend-stored bytes; those three figures are not identical.

## 6. Designing Load Test Profiles

A thorough load test uses multiple profiles because each exposes different failure modes.

| Profile | Objective | Characteristics |
|---|---|---|
| Baseline | Establish low-load healthy state | Steady traffic, low concurrency |
| Ramp-up | Find where degradation begins | Stepwise increases in spans/s |
| Steady-state | Verify target sustained load | Hold target load long enough to stabilize |
| Burst | Test spike absorption | Sharp surge followed by drop back to baseline |
| Soak | Catch leaks and gradual backlog buildup | Run for hours at representative load |
| Failure | Test retries and recovery | Throttle or briefly disconnect dependencies in staging |
| Query load | Measure search experience | Concurrent searches and get-by-ID alongside ingest |

Record send rate, trace count, span count, duration, sampling, concurrency, run length, and stop conditions for every profile. Rerun the exact same profile after configuration changes for apples-to-apples comparisons.

## 7. Preparing a Safe Test Environment

Prefer a staging or dedicated test cluster with isolated storage. Never run limit-finding tests by intentionally saturating a production backend.

Before starting:

1. Record versions of Jaeger v2, Collector components, and the storage backend.
2. Record replica counts and CPU/memory requests and limits.
3. Verify OTLP endpoints, TLS/auth, and network policies.
4. Create a dedicated test namespace or tenant.
5. Set up dashboards and alerts per component.
6. Confirm storage has ample disk headroom for testing and retention.
7. Set maximum load caps and run duration limits.
8. Prepare procedures to halt generators and clean up test data per policy.

If staging shares storage with other workloads, set quotas and concurrency caps. Load tests can impact other users even when Jaeger runs in its own namespace.

## 8. Generating Representative Load Data

A workload generator should emit traces resembling real traffic:

- Distribution of spans per trace.
- Mix of server/client/internal spans.
- Span duration distribution.
- Error rate.
- Attributes and events.
- Count of services and operations.
- Sampling fraction.
- Resource metadata size.

Generate fresh trace IDs per trace to avoid overwriting or skewed results when storage adapters key documents by ID. Tag test markers such as workload profile and run ID with bounded-cardinality attributes.

When using an OTLP generator tool, verify its version, protocol, endpoint, and flags against that exact binary's documentation or help output. Do not assume a specific generator tool is bundled inside every Jaeger v2 distribution.

## 9. Running Baseline and Ramp-Up

Start at low load to confirm the generator and ingest path work. Then step load upward, e.g., 10%, 25%, 50%, 75%, and 100% of target load. Hold each step long enough for batching, queues, and storage to stabilize.

At each step, record:

- Offered spans/s from the generator.
- Accepted spans/s at the receiver.
- Exported/s and failed spans/s.
- Queue occupancy and growth/drain trend.
- Storage write latency and rejections.
- CPU, memory, network, and disk.
- Query p95/p99 if running concurrent query loads.

Stop ramping when queues grow continuously, export errors exceed thresholds, the backend rejects writes, or resources hit safe limits. Do not wait until queues overflow or Pods OOM before stopping.

Peak short-burst ingest is not sustainable operating capacity. Capacity should preserve headroom for bursts, restarts, node failures, and backend maintenance.

## 10. Running Steady-State and Soak Tests

Steady-state verifies Jaeger can sustain target load without building backlog. Soak testing runs longer to expose memory leaks, abnormal disk growth, shard imbalance, queue drift, or gradual degradation over time.

Monitor:

- Does the queue oscillate around a steady level or climb steadily?
- Do export failures creep upward over time?
- Does memory grow monotonically despite flat traffic?
- Does CPU throttling appear?
- Do storage disks and shards grow at the predicted rate?
- Does Query latency degrade as index/segment counts climb?
- Do restarts drop queued data?

Never declare a soak test passed solely because zero Pods restarted. Queues can creep upward silently for hours before hitting capacity. Evaluate the slope of queue, disk, and memory curves over time.

## 11. Testing Bursts and Backpressure

Burst tests simulate sudden traffic spikes. The goal is verifying queues and backends absorb peaks and recover within acceptable timeframes.

Measure:

- Queue peak and drain time.
- Export retries and retry exhaustion.
- Receiver refusals or throttling.
- Storage latency and rejections.
- Peak CPU and memory.
- Query service recovery time.

If queues rise during the burst and steadily drain once traffic returns to baseline, the pipeline absorbs spikes as designed. If queues fail to drain, exporter throughput or backend capacity is below steady-state ingest rate.

Never enlarge queue capacity endlessly just to make charts look smooth. Oversized queues trade immediate errors for prolonged lag and heighten data-loss risk on restart if the queue is not persistent.

## 12. Measuring Ingest and Query Separately

Ingest and query face different bottlenecks. A setup that ingests spans rapidly does not automatically search traces fast; storage may be tuned for writes while struggling on reads.

Design two measurement groups:

**Ingest test**

- Send traces over OTLP.
- Measure accepted/refused spans.
- Measure exporter successes/failures and queues.
- Measure storage write latency.
- Verify known trace IDs can be retrieved.

**Query test**

- Search by service and time range.
- Search by operation or indexed attribute.
- Get trace by ID.
- Measure p50/p95/p99 and error rate.
- Run concurrent queries across increasing concurrency levels.

Run query load concurrently with ingest to measure mutual interference. When Query and ingest share a backend, heavy searches can raise write latency and vice versa. Document exact query payloads, filters, and time ranges because broad searches cost far more than get-by-ID lookups.

## 13. Reading Metrics and Logs Under Load

Exact metric names vary by version and distribution, yet key signal groups include:

| Group | Signals |
|---|---|
| Receiver | Accepted/refused spans, request errors |
| Processor | Accepted/refused, processing errors, memory limiter |
| Exporter | Sent/failed spans, retries, export latency |
| Queue | Size, capacity, enqueue failures |
| Process | CPU, memory, goroutines/runtime, restarts |
| Kubernetes | CPU throttling, OOMKilled, pending pods, network |
| Storage | Write/search latency, rejected requests, disk, heap, shard health |
| Query | Request rate, error rate, p95/p99 latency |

Check actual metric names exposed by your binary's metrics endpoint. Never copy dashboards from another Collector release assuming labels and semantics match identically.

Pair metrics with structured logs. For example, rising exporter failures alongside HTTP 403 point to backend permission issues; growing queues alongside timeouts and high storage latency indicate backend slowness. Single aggregate numbers rarely suffice to isolate root causes.

## 14. Estimating Capacity for Storage and Retention

From raw bytes/second, calculate daily raw volume and multiply by retention. Then apply empirical overhead factors for indices, metadata, replicas, and backend overhead.

Distinguish clearly between:

- Logical data: trace volume from the application perspective.
- Primary storage: size of primary shards.
- Replicated storage: size including replicas.
- Filesystem capacity: physical space needed for segment merges, recovery, and operations.
- Snapshot/archive: backup and long-term retention space.

Do not blindly multiply by replication factor if the backend already reports disk usage including replicas. Read your backend's capacity metric definitions carefully to avoid double-counting.

Budget headroom for traffic growth, retention extensions, bursts, and shard rebuilds. Never run disks near 100%; backends alter behavior when hitting disk watermarks or lacking merge/recovery scratch space.

## 15. Estimating CPU and Memory

CPU depends on spans/s, processor count, transforms, sampling, compression, serialization, and exporter workers. Memory depends on batch sizes, queues, in-flight requests, resource attributes, caches, and runtime overhead.

Planning steps:

1. Measure idle baseline CPU/memory with zero load.
2. Step spans/s upward through predefined increments.
3. Record resource utilization at every step.
4. Identify CPU throttling points or unstable memory growth.
5. Repeat across varied batch/queue settings.
6. Choose settings providing headroom without backlog buildup.

Do not simply raise memory limits to accommodate huge queues. If the backend cannot keep up, more memory only delays OOM. Tune exporter throughput, backend capacity, or ingest rate based on measured data.

In Kubernetes, `requests` drive scheduling and QoS; `limits` trigger CPU throttling or OOM kills. Record requests, limits, and actual usage when comparing test runs.

## 16. Planning Replicas and Scaling

Scaling Jaeger v2 requires identifying which component is the bottleneck. Adding receiver replicas does not help when storage is saturated. Adding Query replicas does not reduce latency if the backend search thread pool is exhausted.

Evaluate independently:

- Receiver/ingest workload.
- Processor and exporter workers.
- Query service.
- Kafka or queues if present.
- Storage data nodes, shards, and replicas.
- Prometheus/monitoring pipeline.

Verify that a component scales horizontally and the storage adapter supports that topology. Some stateful components need dedicated volumes, identities, or partitioning. Avoid scaling replicas blindly without checking duplicate ingestion, load balancing, sticky sessions, or consistency semantics.

After each scaling step, rerun the workload profile and compare throughput, latency, queues, and errors. Track resource cost per 1,000 spans/s to forecast growth.

## 17. Designing Upgrade Verification Tests

Upgrading Jaeger v2 or Collector components can change config schemas, component availability, defaults, metric names, pipeline behavior, or storage compatibility. Rehearse upgrades in staging with snapshots/representative data before touching production.

Pre-upgrade checklist:

- Record current Jaeger v2 version and target version.
- Review release notes and breaking changes.
- Confirm required receiver/processor/exporter components exist in the target binary.
- Validate configurations using the exact target binary/version.
- Check storage adapter and schema/index compatibility.
- Back up configs, secret references, and storage.
- Capture baseline ingest/query performance.
- Prepare golden traces and synthetic workloads.
- Define downtime expectations, rollout strategy, and rollback owner.

Never assume a config from one v2 release works untouched on another v2 release. Validate against the target version's exact schema and component registry.

## 18. Staging Upgrade Rehearsal

A rehearsal should mirror the production procedure as closely as possible:

1. Restore a snapshot or seed representative data.
2. Deploy the target Jaeger v2 version in an isolated environment.
3. Apply the validated configuration.
4. Run an OTLP ingest smoke test.
5. Query known historical Trace IDs.
6. Search by service/time and critical filters.
7. Run baseline and steady-state load profiles.
8. Inspect exporter queues, storage health, and Query latency.
9. Restart or roll out a replica to verify recovery.
10. Record upgrade duration, errors, and manual steps.

If storage schemas require migration, test on a copy first and verify rollback paths. Never run destructive schema operations on the sole copy of data without verified backups and restores.

## 19. Verifying Historical and New Data Post-Upgrade

An upgrade test needs two fixture sets:

- Historical traces: traces written prior to the upgrade.
- New traces: traces emitted after the new release is running.

For historical traces, check get-by-ID, span counts, parent relationships, timestamps, statuses, attributes, events, and links. For new traces, verify receiver, processor, exporter, and Query paths.

Beyond get-by-ID, test searches by service/operation/time. Trace details might load while service metadata or search indices break. When query filter semantics change, document differences and assess impacts on dashboards or runbooks.

Ensure sampling and retention do not skew comparisons. Historical traces may legitimately expire due to retention; new traces may be dropped by sampling. Compare only fixtures expected to remain retained.

## 20. Verifying Rollouts, Restarts, and Rollbacks

When using rolling updates, confirm:

- Readiness/liveness probes match component lifecycle.
- New Pods start and load configuration cleanly.
- Old Pods drain or shut down gracefully.
- In-flight batches flush per supported shutdown behavior.
- Persistent queues recover if enabled.
- Load balancers route traffic away from unready Pods.
- Old and new replicas do not unintentionally write incompatible data to shared storage.

Define rollback triggers, such as rising receiver refusals, exporter failures above threshold, stalled queues, failing historical queries, or Query p95 exceeding budget. Severe data integrity or security issues may warrant immediate halt.

Rolling back images/configs does not automatically revert schema or written data. If the new release modifies storage schemas, maintain a rehearsed restore or backward-compatibility plan. Keep snapshots and prior configs handy throughout the rollback window.

## 21. Example Load Test Result Table

Record results per profile instead of saving only one peak throughput figure:

| Profile | Offered spans/s | Accepted | Export failures | Queue trend | Query p95 | Outcome |
|---|---:|---:|---:|---|---:|---|
| Baseline | 200 | Steady | Near 0 | Flat | 120 ms | Pass |
| Steady target | 1,000 | Steady | Within threshold | Flat | 180 ms | Pass |
| Burst | 2,500 | Brief backpressure | Retries observed | Rises then drains | 420 ms | Pass if drained within SLA |
| Overload probe | 4,000 | Refused rises | Exceeds threshold | Grows continuously | 1.8 s | Stop test |

These figures merely illustrate reporting format, not Jaeger benchmarks or guaranteed capacities. In real reports, record versions, node sizes, replicas, backend, sampling, span sizes, durations, and query mix so results are reproducible.

## 22. Stop Conditions and Acceptance Criteria

Set stop conditions before running tests:

- Storage disk or heap crosses safe thresholds.
- Exporter failures/drops exceed SLOs.
- Queues grow continuously without draining.
- Receiver refusals exceed thresholds.
- Pods suffer `OOMKilled` or sustained CPU throttling.
- Query p95/p99 misses latency budget.
- Backend shard health degrades or write rejections occur.
- Synthetic traces fail read-back verification.
- Signs of cross-tenant access or sensitive data exposure appear.

Acceptance criteria should cover:

| Area | Evidence |
|---|---|
| Ingest | Offered and accepted rates reconciled |
| Data integrity | Golden traces and span relationships preserved |
| Export | Failures/retries/drops within thresholds |
| Queue | No unbounded buildup, drains within SLA |
| Storage | Capacity, disk, shards, and retention pass |
| Query | p95/p99 and error rates meet budget |
| Scale | Scaling replicas improves throughput or availability as targeted |
| Upgrade | Config validation, historical queries, and new ingest pass |
| Recovery | Restarts/rollouts/rollbacks rehearsed |
| Operations | Dashboards, alerts, runbooks, and owners ready |

## 23. Exercise Execution Runbook

1. Record versions of Jaeger, Collector components, storage, and Kubernetes.
2. Diagram the pipeline and pinpoint measurement points.
3. Gather baseline traffic, spans/s, bytes/s, and query mix.
4. Build a synthetic workload with realistic span distributions.
5. Run baseline and ramp-up profiles.
6. Run steady-state, burst, and soak profiles.
7. Run query load concurrently with ingest.
8. Measure storage growth and calculate retention capacity.
9. Inspect CPU, memory, network, disk, and queues.
10. Identify the first bottleneck and test controlled scaling.
11. Back up staging and rehearse the upgrade.
12. Verify historical traces and send new traces.
13. Test restarts/rollouts and confirm recovery.
14. Verify rollback criteria and rehearse reverting.
15. Archive results, configs, dashboards, and capacity decisions.

Give each run a run ID, UTC timestamp, workload profile, and software versions. Attach bounded-cardinality markers to isolate test data, then clean up or let retention expire per policy.

## 24. Best Practices

- Describe tracing load in spans/s and bytes/s rather than requests/s alone.
- Measure span sizes from representative data.
- Separate ingest capacity from query capacity.
- Run ramp, steady, burst, soak, and failure tests in controlled environments.
- Monitor receivers, processors, exporters, queues, storage, Query, and Kubernetes.
- Use exact metric names from your Jaeger v2/Collector distribution.
- Size storage from sampling, retention, index overhead, and replicas using empirical measurements.
- Preserve headroom for bursts, recovery, and shard maintenance.
- Scale the actual bottleneck component and retest with an equivalent workload.
- Validate configurations and component availability with the target release binary.
- Back up and rehearse storage migrations before production upgrades.
- Verify both historical traces and new traces post-upgrade.
- Define stop conditions, rollback owners, and schema/data handling before cutover.
- Document complete parameters so subsequent tests remain comparable.

## 25. Summary

Jaeger v2 load testing requires measuring span counts, byte rates, queues, exporters, storage, and Query latency across baseline, ramp, steady, burst, and soak profiles. Capacity planning starts from request rate, spans/request, sampling, span size, and retention, then adjusts using measured backend overhead. Scaling must target the true bottleneck while keeping headroom for bursts and recovery.

Upgrade verification must run in staging using validated configurations, golden traces, and representative historical data. Post-upgrade, check both old and new traces with get-by-ID and search while re-measuring performance. Cut over only when ingest, data integrity, storage, query, recovery, and rollback all meet defined criteria; a Ready Pod alone proves neither adequate capacity nor a safe upgrade.
