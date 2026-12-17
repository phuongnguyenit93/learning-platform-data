# Evaluating Total Cost of Sampling, Transport, Processing, and Storage

Jaeger's cost is not just Elasticsearch or OpenSearch disk space. Every retained trace consumes resources across multiple stages: the SDK creating spans, the collector receiving OTLP, the network transporting data, processors handling and sampling spans, Kafka optionally holding a buffer, storage indexing and replicating data, and the Query service reading and returning results to investigators.

To optimize total cost, you need to measure actual span volume, span size, retained trace ratio, retention duration, index/replica factors, and query traffic. Simply lowering the sampling rate can reduce storage cost, but it also reduces the ability to find root causes of rare failures. Simply increasing queues or replicas can absorb bursts, but it increases memory, broker, and storage usage. Good decisions must balance cost against investigative quality.

## 1. Components That Make Up Total Cost

A Jaeger v2 deployment typically involves these cost groups:

| Component | Resources consumed | Factors that drive cost up |
| --- | --- | --- |
| Instrumentation and SDK | Application CPU, memory, batch queue | Many spans per request, large attributes/events, inefficient application-side sampling |
| Ingest/Collector | vCPU, RAM, network, Pod count | Spans/second, payload size, heavy processors, tail sampling |
| Data transport | Bandwidth, cross-zone or cross-region cloud traffic | Multi-hop OTLP, Kafka replication, collectors deployed far from applications |
| Kafka buffer (if used) | Brokers, disk, network, replication, and retention | Peak traffic, long outage budgets, many partitions, high replication factor |
| Storage backend | Primary index, replicas, IOPS, RAM, CPU, and disk | Retained spans, large documents, index overhead, long retention, replicas |
| Query/UI | CPU, RAM, search I/O, cache | Wide time ranges, many users, high-cardinality queries, frequent dashboard refreshes |
| Operations | Backups, snapshots, monitoring, and engineering effort | Multiple clusters, multiple environments, complex upgrade and recovery procedures |

Total cost should be viewed as a multi-part budget:

\[
C_{\text{total}} =
C_{\text{ingest}} +
C_{\text{network}} +
C_{\text{processing}} +
C_{\text{buffer}} +
C_{\text{storage}} +
C_{\text{query}} +
C_{\text{operations}}
\]

Each cloud provider or on-premise system prices units differently. Use the actual unit rates of your environment to convert CPU-hours, GB-months, IOPS, network egress, and broker-hours into monetary cost. There is no single fixed price applicable to every Jaeger cluster.

## 2. Measuring Span Volume Before Budgeting

Basic inputs are request count, average spans per trace, and data size:

- \(R\): number of requests or traces generated per day.
- \(S\): average number of spans per trace.
- \(p\): ratio of traces retained, from 0 to 1.
- \(B_s\): average span size in storage, in bytes.
- \(B_w\): average span size on the wire, in bytes.
- \(D\): retention days.

Spans generated per day:

\[
N_{\text{created}} = R \times S
\]

Expected spans retained:

\[
N_{\text{kept}} = R \times S \times p
\]

When a trace has multiple spans and sampling is decided per trace, spans within the trace are usually kept or dropped together. In calculations, do not use per-span independent sampling probabilities if the actual configuration is trace-based sampling.

Do not use request count alone as a proxy for trace volume. A simple request might generate only 2–3 spans; a request passing through a gateway, service, cache, database, and message broker can generate dozens of spans. Measure the average and high percentiles of spans per trace on real data.

## 3. Estimating Storage Capacity

Logical data written per day:

\[
V_{\text{daily}} = N_{\text{kept}} \times B_s
\]

Primary index capacity over the retention period:

\[
V_{\text{primary}} =
V_{\text{daily}} \times D \times F_{\text{index}}
\]

Where \(F_{\text{index}}\) is the estimated factor for mapping, inverted index, doc values, and metadata. This factor must be measured from an actual cluster; do not default to 1 because on-disk size usually differs from total span payload size.

If storage has \(r\) replicas per primary shard, estimated physical capacity is:

\[
V_{\text{physical}} =
V_{\text{primary}} \times (1+r)
\]

This formula does not include snapshots/backups, temporary segment merges, free-space headroom, and auxiliary data such as service, dependency, or sampling indices. Add budget for those components when building a capacity plan.

Example:

- 100,000 traces/day.
- Average 8 spans/trace.
- Retain 10% of traces.
- Each span occupies an average of 2 KiB in storage.
- 7-day retention.
- Index factor 1.5.
- One replica per primary shard.

Calculation:

\[
N_{\text{created}} = 100.000 \times 8 = 800.000
\]

\[
N_{\text{kept}} = 800.000 \times 0,1 = 80.000
\]

Daily logical data volume is approximately 160 MiB. Over 7 days it is around 1,120 MiB. After applying the 1.5 index factor and one replica, physical trace index capacity is approximately 3,360 MiB, excluding snapshots and headroom.

This is an estimation model, not final sizing. Span size varies by number of attributes, events, links, resource attributes, and data types. Measure index size after ingesting a representative sample, then update \(B_s\) and \(F_{\text{index}}\).

## 4. Calculating Data Transport Cost

Where sampling happens determines how far data must travel over the network. If the SDK performs head sampling, dropped traces do not need to be exported from the application. If tail sampling sits at the collector, the collector must receive spans before knowing whether a trace will be kept.

Average bandwidth estimate for a link:

\[
BW_{\text{avg}} =
\frac{N_{\text{sent}} \times B_w}{86.400}
\]

Where \(N_{\text{sent}}\) is the number of spans actually traversing that link per day. Divide by 86,400 to convert bytes/day to bytes/second. For network billing calculations, use actual wire size after serialization and compression, not indexed document size.

Example with 800,000 spans/day, each averaging 1.5 KiB on the wire:

- Without SDK sampling: about 1.2 GB/day sent to the collector.
- 10% head sampling at the SDK: about 120 MB/day sent to the collector.
- 10% tail sampling at the collector: still needs to receive about 1.2 GB/day before dropping traces.

These figures exclude OTLP framing, batch overhead, retries, and compression. Measure traffic at the network interface or proxy to calibrate.

If the collector, Kafka, and storage sit in different network zones, a single span can incur multiple transfers: application to collector, collector to broker, inter-node broker replication, and ingester to storage. Account for each hop separately so network egress and cross-zone traffic are not overlooked.

## 5. Head Sampling and Tail Sampling Have Different Cost Structures

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | At trace start or at the SDK/pipeline entry | After the collector receives part or all of the trace |
| Network to collector | Sends only selected traces if sampled at SDK | Sends required spans for collector to make a decision |
| Ability to keep error/slow traces | May miss errors occurring after the sampling decision | Can prioritize traces with errors or high latency |
| Collector resources | Lower when head sampling rate is small | Requires memory, CPU, and trace state management |
| Complexity | Simple, early decision | Needs to group spans by trace and wait for decision |
| Impact on storage cost | Directly reduces traces written to storage | Reduces stored traces, but does not reduce full pre-sampler ingest cost |

Head sampling fits when controlling bandwidth and ingest at large scale is the priority. Tail sampling fits when keeping error traces, slow traces, or critical business flows is necessary without storing every trace.

Tail sampling is not always more expensive overall. If it allows aggressively lowering the overall trace storage ratio while still keeping valuable data, storage cost can drop significantly. However, ingest, network, and compute before the sampling decision still remain. You must account for memory holding traces awaiting decisions and the ability to route spans of the same trace to the same sampler instance.

## 6. Estimating Memory for Tail Sampling

Tail sampling must hold spans in memory while waiting for sufficient data or until the decision window expires. Memory usage depends on ingest rate, span size, wait duration, and data structure overhead.

Rough estimate:

\[
M_{\text{tail}} \approx
R_{\text{bytes}} \times T_{\text{decision}} \times F_{\text{memory}}
\]

Where:

- \(R_{\text{bytes}}\): bytes/second entering the sampler.
- \(T_{\text{decision}}\): decision wait window in seconds.
- \(F_{\text{memory}}\): overhead factor for maps, objects, trace state, and buffers.

For example, a collector receiving 4 MiB/s, holding traces for 30 seconds, with an assumed overhead factor of 2.5:

\[
M_{\text{tail}} \approx 4 \times 30 \times 2,5 = 300\text{ MiB}
\]

This is a preliminary estimate. In deployment, add headroom for bursts, GC, batches, queues, metadata, and other pipelines in the same process. Measure heap/RSS under realistic load instead of provisioning RAM equal to the formula output alone.

If traces have late-arriving spans or services send data unevenly, a longer wait window may be needed, which increases memory and latency. If the window is too short, the tail sampler may decide before receiving enough spans, resulting in incomplete traces.

## 7. Processing Cost in the Collector

Collector CPU depends on the number of spans passing through the pipeline and processor complexity:

- Attributes/resource processors perform operations on each span or resource.
- Transform/filter processors evaluate expressions and may iterate over attributes/events.
- Tail sampling maintains trace state, evaluates policies, and manages timeouts.
- The batch processor groups data, consuming memory and shifting flush timing.
- Exporter serialization, compression, retries, and bulk preparation consume CPU.

Simple CPU model:

\[
CPU_{\text{hours}} \approx
\frac{N_{\text{processed}} \times C_{\text{span}}}
{3.600 \times U}
\]

Where \(C_{\text{span}}\) is average CPU time per span in CPU-seconds; \(U\) is target CPU utilization (for example, 0.6 to preserve headroom). This is a budgeting model, not a sizing formula that replaces benchmarking.

Measure CPU per span/second under representative load. Compare the same workload with processors or sampling policies enabled vs. disabled to isolate incremental cost. Do not remove redaction or validation just to save CPU if they protect sensitive data.

## 8. Kafka Buffer Cost

Kafka decouples ingest speed from storage write speed and retains records across ingester/storage outages. In return, Kafka adds brokers, disk, network, replication, partitions, and operational overhead.

Estimated topic capacity:

\[
V_{\text{Kafka}} \approx
R_{\text{wire}} \times T_{\text{retention}} \times RF
\]

Where \(R_{\text{wire}}\) is bytes/second written to the topic, \(T_{\text{retention}}\) is retention duration in seconds, and \(RF\) is the replication factor. The formula excludes segment/index overhead, compression, compaction, and headroom.

Kafka cost increases when:

- Pre-Kafka sampling rate is high or sampling is disabled.
- Span payloads are large with many attributes/events.
- Retention must be long enough to survive outages.
- Replication factor is high or brokers span multiple zones.
- Partition counts grow, increasing file handles, metadata, and operational cost.
- Consumers fall behind, increasing lag and disk usage.

If sensitive data must be stripped, place the sanitizer before the Kafka exporter. Scrubbing at the ingester does not remove sensitive data already stored in the topic.

Do not treat Kafka as default long-term trace storage. Kafka retention is primarily for buffering/replay; the trace backend still requires indexing and querying tailored to investigative workflows.

## 9. Storage and Retention Cost

Storage is typically the largest and most predictable cost because it scales with retained spans and retention days. For Elasticsearch/OpenSearch, account for:

- Primary shard data.
- Replica shard data.
- Inverted index, doc values, and mapping overhead.
- Segment merges and disk headroom.
- Snapshots/backups.
- Auxiliary indices for services, operations, dependencies, and sampling if present.
- CPU/RAM/IOPS for writing and searching.

Longer retention linearly increases primary trace storage when traffic is steady. For example, increasing retention from 7 to 14 days nearly doubles active trace data held, excluding snapshots and overhead.

Do not cut retention solely to save money. Segment data by value:

- Normal traces can be retained for a shorter period.
- Error traces or critical transactions may require separate retention policies if the architecture supports them.
- Archives can hold traces needed long-term but rarely queried.
- Snapshots support recovery, not active retention/query policies.

Jaeger archive does not automatically move all old traces to a cheaper tier. Design archiving and storage lifecycle according to your actual backend, and verify how archived traces are retrieved.

## 10. Query Cost and Investigative Experience

Cheaper trace storage is useless if the Query service cannot return results within acceptable latency. Query cost depends on:

- Number of indices and shards searched.
- Query time range.
- Cardinality of services, operations, and tags.
- Number of traces/spans returned.
- Number of users and dashboard refresh rates.
- Cache, heap, CPU, and storage IOPS.

Measures to reduce query load:

1. Set default lookbacks aligned with retention and operational needs.
2. Encourage filtering by service/operation before broadening conditions.
3. Limit search depth and returned result counts.
4. Avoid very high-cardinality attributes if they do not need to be queried.
5. Avoid overly frequent dashboard refreshes when data changes slowly.
6. Separate Query workloads from ingest workloads when independent scaling is needed.

Trimming attributes can shrink index size and cardinality, but do not delete fields vital to investigations such as service, operation, status, error type, or route template.

## 11. Comparing Three Sampling Locations

Sampling can be placed at multiple locations; placement determines which costs are saved:

| Location | Reduces pre-collector network? | Reduces collector compute? | Reduces Kafka/storage? | Notes |
| --- | --- | --- | --- | --- |
| SDK head sampling | Yes | Yes | Yes | Early decision; may miss errors occurring later in the trace |
| Collector head/probabilistic sampling | Does not reduce application → collector network | Reduces steps after sampler | Yes | Collector still receives and processes up to the sampler |
| Collector tail sampling | No | Does not reduce cost of receiving/buffering traces before decision | Yes | Requires memory, trace affinity, and decision window |

If combining head sampling at the SDK and tail sampling at the collector, understand the two-tier decision. The tail sampler cannot recover traces already dropped by the SDK before sending.

To keep traces consistent, sampling must operate at the trace level and propagate the sampling decision via W3C Trace Context. If services independently sample without following parent context, traces can end up missing spans in some services.

## 12. Observability Quality Is Part of the Cost Equation

Lowest cost does not equal best system. An overly low sampling rate can cause:

- Insufficient traces to reproduce rare bugs.
- Inability to observe dependencies that only appear in low-traffic flows.
- Trace samples that fail to represent specific user cohorts or deployment regions.
- On-call engineers unable to pinpoint the span causing latency.

Evaluate sampling by both cost and coverage:

- Percentage of error traces retained.
- Percentage of slow traces retained.
- Coverage across services, operations, and environments.
- Ability to reconstruct end-to-end traces.
- Rate of spans dropped due to queue/memory pressure outside the sampling policy.

Tail sampling can prioritize error or high-latency traces, but you must account for memory, wait time, and the risk of losing traces when the sampler is overloaded. Policies should include a baseline retention rate for normal traffic and priority rules for important trace groups.

## 13. Scenario-Based Cost Modeling

Do not pick a single sampling rate and deploy it immediately. Build at least three scenarios:

| Scenario | Sampling/retention | Objective |
| --- | --- | --- |
| Baseline | Current sampling, current retention | Establish cost and coverage benchmark |
| Cost-saving | Lower head sampling, shorter retention | Identify acceptable cost reduction floor |
| Error-priority | Tail sampling keeping error/slow traces, tiered retention | Keep critical traces within budget limits |

For each scenario, calculate:

- Spans/day created and retained.
- GB/day across each network hop.
- CPU-hours and RAM for collector/sampler.
- Kafka brokers/disk/retention if present.
- Primary and replica storage over retention.
- Snapshots/backups.
- Query latency and returned trace count.
- Percentage of error/slow traces retained in the trace set.

Explicitly document assumptions about span size, index factor, compression, replicas, and bursts. If an assumption has not been measured, mark it as an estimate so forecasts are not mistaken for exact bills.

## 14. Example Comparing Head Sampling and Tail Sampling

Suppose a system generates 800,000 spans/day, averaging 1.5 KiB/span on the wire and 2 KiB/span in storage. The goal is to keep 10% of traces with 7-day retention.

| Metric | 10% head sampling at SDK | 10% tail sampling at collector |
| --- | ---: | ---: |
| Spans sent to collector | Approx. 80,000/day | Approx. 800,000/day |
| Wire data to collector | Approx. 120 MiB/day | Approx. 1,200 MiB/day |
| Spans stored in storage | Approx. 80,000/day | Approx. 80,000/day |
| Logical storage data/day | Approx. 160 MiB | Approx. 160 MiB |
| Pre-decision processing cost | Lower | Higher |
| Memory holding traces awaiting decision | Not needed at SDK head sampler | Required at tail sampler |
| Ability to prioritize error/slow traces | Limited if decision is made at trace start | Can apply policies based on trace content |

These numbers are illustrative examples, not benchmarks. With head sampling, traces dropped at the SDK never reach the collector. With tail sampling, the collector receives all spans before deciding to keep 10%, so network and ingest compute are higher even though final storage volume is comparable.

If tail sampling retains nearly all error traces while head sampling misses many rare errors, the higher ingest cost may be worthwhile. Evaluate based on incident detection and investigation goals, not solely on stored GB.

## 15. Measurement and Optimization Workflow in Production Environments

1. Collect a baseline over a representative period, covering both peak and off-peak hours.
2. Measure requests/traces per second, spans per trace, OTLP size on the wire, and document size in storage.
3. Record sampling decisions and retained trace ratios by service/operation.
4. Measure CPU/RAM of the SDK, collector, tail sampler, Kafka, ingester, and storage.
5. Measure queue occupancy, Kafka lag, retries, dropped/refused spans, and storage write latency.
6. Measure primary/replica capacity, index overhead, snapshots, and daily GB growth rate.
7. Measure Query latency and the rate of finding error/slow traces in a test set.
8. Change one variable at a time: sampling, processors, batches, queues, retention, or replicas.
9. Re-run the same workload and compare both cost and coverage.
10. Select a configuration with headroom for bursts, outages, and traffic growth.

Do not change sampling rate, retention, and queue size simultaneously without a baseline. When multiple variables change at once, it is difficult to isolate what drove changes in cost or trace quality.

## 16. Budgeting and Capacity Planning Checklist

- [ ] Measured daily requests/traces and average spans per trace.
- [ ] Measured span size on the wire and document size in storage.
- [ ] Determined effective sampling rate and sampling placement.
- [ ] Calculated network traffic per hop, including Kafka replication and cross-zone traffic.
- [ ] Measured CPU/RAM per span and tail sampling cost.
- [ ] Sized queues/buffers for bursts and outage budgets.
- [ ] Calculated retention, index overhead, replicas, and snapshots.
- [ ] Measured query load, latency, and search limits.
- [ ] Verified coverage of error traces, slow traces, and low-traffic services.
- [ ] Included headroom for growth, compaction, and storage recovery.
- [ ] Modeled baseline, cost-saving, and error-priority scenarios.
- [ ] Explicitly documented unmeasured assumptions.

## 17. Hands-On Exercise

Deploy Jaeger v2 with a multi-service demo application and a storage backend. Generate steady load plus a short burst to measure costs:

1. Send traces at 100% sampling in a lab environment and record spans/day, bytes/second, CPU/RAM, queues, and storage usage.
2. Switch to 10% head sampling at the SDK; re-measure network to collector, collector CPU, and storage growth.
3. Test tail sampling keeping error and slow traces at the collector; measure sampler RAM, CPU, ingest network, and storage growth.
4. Place Kafka between the collector and ingester; measure disk usage by retention and replication factor.
5. Change retention from 7 to 14 days in the forecast model and calculate physical capacity.
6. Increase storage replica count in the model and calculate additional capacity.
7. Run queries over a short time range and then expand the time range; compare Query latency and I/O.
8. Compare retained error/slow traces between head and tail sampling.
9. Build a cost table using your environment's unit prices and document assumptions clearly.
10. Choose a configuration balancing budget, coverage, and investigation time; explain the trade-offs.

Learners complete the exercise when they can calculate spans/day, network throughput, storage capacity by retention/replicas, estimate tail sampler memory, distinguish where sampling saves resources, and demonstrate why a lower-cost configuration still meets investigative requirements.

## 18. References

- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/sampling/): sampling mechanisms and related configuration.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): ingest, storage, and query components in Jaeger.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): storage choices and backend characteristics.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): indices, retention, rollover, and trace storage configuration.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka buffering, collector/ingester, and throughput configuration.
- [OpenTelemetry Collector – Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): tail sampling policies, decision wait, and resource limits.
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): head/tail sampling and impact on trace data.
