# Balancing Throughput Against Durability and Investigative Capability

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson examines how to balance three often competing goals when operating Jaeger v2: ingest throughput, trace durability, and investigative capability during incidents. High throughput enables ingesting many spans at low cost per span. Durability keeps data intact across process, pod, node, or backend failures. Investigative capability demands keeping enough traces, attributes, events, and retention duration to explain why errors or latency occurred.

Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data through Collector pipelines, and forwards it to configured storage. Large batches, aggressive sampling, in-memory queues, and short retention can improve certain performance or cost metrics, yet leave less evidence when incidents strike. Conversely, high replication, persistent queues, long retries, broad sampling, and long retention boost protection and analytical depth while consuming more CPU, memory, network, disk, and storage budget. No single configuration fits every workload; choices must match service SLOs, failure models, and measured budgets.

## 1. Three Goals and Boundaries to Distinguish

The three goals interact, yet cannot substitute for one another:

| Goal | Operational question | Representative metrics |
|---|---|---|
| Throughput | How many spans can the system process per unit of time? | Accepted spans/s, exported spans/s, storage writes/s |
| Durability | At what boundary are spans acknowledged and which failures do they survive? | Queue persistence, broker acknowledgements, storage durability, dropped spans |
| Investigative capability | During an incident, is sufficient data available to find and explain root causes? | Trace completeness, sampling coverage, attribute quality, queryability, retention |

Distinguish at least four states:

1. **Accepted by receiver:** the OTLP endpoint returns a response per the receiver's contract; responses may report partial success.
2. **Admitted to queue:** the batch entered a queue, though durability depends on whether the queue resides in RAM, on disk, or in a broker.
3. **Acknowledged by storage:** the writer receives a write confirmation; with Bulk APIs, item-level outcomes must also be checked.
4. **Queryable:** the trace becomes visible via the Query API/UI once the backend updates search/indices.

A trace can reach the first state without reaching the third. A storage write can be acknowledged while the trace is not yet query-visible due to refresh or indexing delays. Never treat a single "ingestion success" metric as proof of all three goals.

## 2. Classifying Workloads and Trace Importance

Before tuning configurations, classify traces by operational and business value. Not every span needs the same sampling rate, retention, or level of detail.

Example groupings:

| Telemetry group | Investigative value | Policy to consider |
|---|---|---|
| Payment or state-changing transactions | High; requires error reproduction and technical audit | Higher sampling, keep error/status and dependency context |
| High-volume standard read requests | Medium; needed for trend and latency analysis | Proportional head sampling, normalized attributes |
| Health/readiness probes | Low for request investigations | Drop or very low sampling |
| Long-running batch jobs | High when failing; traces may span long windows | Keep error/slow traces, track key spans and events |
| Message consumers | High when tracing message lineage and retries | Keep context propagation and needed correlation metadata |
| Jaeger's own Query service | High for diagnosing the observability layer itself | Controlled sampling, dedicated service name, suitable retention |

Importance does not depend solely on service name. A low-traffic endpoint mutating critical state may deserve higher retention than a huge-volume read endpoint. Combine SLO targets, business impact, failure frequency, and bug reproducibility.

Never record sensitive data just to boost investigative convenience. First determine which attributes are genuinely needed, how identifiers are sanitized or hashed, and what retention complies with data policies.

## 3. Tuning Knobs Affecting Throughput and Durability Simultaneously

Pipeline components shift multiple objectives at once:

| Component | Can improve | Risk or cost |
|---|---|---|
| Batch processor / bulk writer | Cuts per-request overhead, boosts throughput | Large batches raise RAM, flush latency, and retry size |
| In-memory queue | Absorbs short bursts cheaply | Loses unprocessed items if process or node stops |
| Persistent queue | Preserves backlogs across restarts per disk-queue semantics | Disk I/O, capacity, recovery, and filesystem limits |
| Kafka buffer | Decouples ingest from storage and retains messages per retention | Brokers, replication, partitions, consumer lag, and operational complexity |
| Retries/backoff | Survives transient errors | Increases latency, backlogs, and duplicate risk |
| Sampling | Cuts data volume and cost | Risks dropping error traces or spans needed for investigation |
| Attributes/events | Enriches analytical context | Increases payloads, index cost, cardinality, and data risk |
| Retention | Preserves data longer for delayed incident investigations | Increases disk, replication, snapshots, and query cost |

Never tune a single knob in isolation while ignoring downstream tiers. Increasing batch size cuts request counts, yet lengthens each request and raises memory spikes. Enlarging queue capacity absorbs bursts, yet cannot cure storage that is permanently slower than ingest. Extending retries holds data longer, yet during prolonged backend outages backlogs simply grow until queues fill.

## 4. Batch Size, Flush Interval, and Concurrent Requests

Batching generally boosts throughput by amortizing network and request-handling overhead. Batches can flush by span count, byte size, or wait timer. Under low traffic, flush intervals cap how long data waits in buffers; under high traffic, byte/count caps prevent oversized requests.

Measure:

- Spans per batch.
- Serialized payload size.
- Time from span arrival until batch dispatch.
- Bulk request duration and per-item outcomes.
- Concurrent active requests.
- Queue and writer memory.

Undersized batches multiply requests and CPU/network overhead. Oversized batches inflate memory, tail latency, and retry cost. When a bulk request suffers partial failure, writers must inspect item-level responses; HTTP 200 alone does not prove every span was stored.

Concurrency also has limits. Increasing concurrent requests improves throughput while backend capacity remains, yet can overwhelm write queues, connection pools, or shards. Once 429s or rejected executions appear, adding concurrency usually worsens things. Tune incrementally while monitoring storage latency, queue depth, error rates, and CPU/disk I/O.

## 5. In-Memory Queues, Persistent Queues, and Kafka

Queue selection defines which failures data survives:

| Queue | Survives | Does not guarantee on its own |
|---|---|---|
| In-memory | Short bursts while process stays up | Pod restarts, process crashes, or node loss |
| Disk-backed persistent queue | Process/pod restarts if volume and flush semantics hold | Disk/node loss without storage replication or backups |
| Kafka topic | Consumer restarts and certain broker failures per replication/ack policy | Final storage writes; exactly-once end-to-end across Kafka to backend |

Persistent queues help only if data is durably flushed before upstream components receive corresponding acknowledgements. Verify queue directories, volume mounts, disk-full behavior, `fsync`/flush semantics, and Pod rescheduling rules. A queue backed by an ephemeral filesystem can still vanish when a Pod is replaced.

Kafka absorbs backlogs and decouples producer/consumer speeds. However, durability depends on replication factor, ISR, producer `acks`, `min.insync.replicas`, and broker settings. Producer acknowledgements confirm only that Kafka recorded the message under that policy; consumers still must write data to trace storage. Never equate a Kafka ack with final storage persistence.

When running Kafka, track consumer lag and oldest record age. Topic retention must exceed plausible storage outage windows plus recovery drain time. If consumers trail producers over long periods, Kafka merely delays when buffers fill; it creates no infinite processing capacity.

## 6. Retries, Backpressure, and Resilience

Retries bridge transient faults such as timeouts, connection resets, HTTP 429s, or certain 5xx responses. Classify permanent errors—like bad mappings, invalid payloads, or missing permissions—to prevent endless retries.

A retry policy can pair exponential backoff with jitter, capping retry attempts and total data age. When backends saturate, backoff relieves pressure; immediate retries can trigger retry storms.

Backpressure controls input when arrival speed exceeds processing speed. Depending on the pipeline, it can throttle senders, pause consumers, return retryable errors, or cap queues. Unbounded backlogs risk exhausting memory or disk and losing data across multiple tiers.

Explicitly define queue-full behavior:

- Are upstreams rejected and able to retry?
- Are dropped batches counted and alerted on?
- Do consumers pause partitions or slow polling?
- Is durable buffer capacity sufficient?
- Does any policy prioritize critical telemetry over lower-value telemetry?

Never rely on sampling as your sole emergency reaction to full queues if sampling occurs at the SDK unaware of storage health. Distinguish long-term sampling adjustments from immediate overload protection.

## 7. Sampling: Cutting Cost While Keeping Vital Evidence

Sampling is one of the strongest levers on ingest volume and storage cost. However, low sampling reduces the probability of capturing a trace for a rare failing request.

Head sampling decides early when a trace begins. It is cheap and predictable, yet usually cannot know at decision time whether the request will fail or run slowly. Tail sampling retains traces based on outcomes like error status or high latency, though it needs long enough buffering, memory, and routing that puts spans of the same Trace ID on the same processor.

A hybrid strategy may combine:

- Baseline proportional head sampling for routine traffic.
- Tail sampling prioritizing error or latency-breaching traces if supported by the pipeline.
- Higher retention ratios for high-criticality services/transactions.
- Dropping health checks and repetitive low-value telemetry once confirmed unnecessary for investigations.
- Temporary, budgeted sampling boosts during controlled incidents.

Never claim head sampling captures all error traces when decisions occur before errors happen. When using tail sampling, size memory, `decision_wait`, trace completeness, and Trace-ID routing. If spans of one trace scatter across separate tail sampler instances, decisions may lack evidence to keep complete traces.

## 8. Retaining Enough Attributes and Events for Investigations

Traces can be stored successfully yet remain unhelpful if stripped of context. Investigative capability relies on span quality: service, operation, status, error type, dependencies, deployment version, and context propagation.

Retain attributes with diagnostic value and bounded cardinality:

- `service.name`, `service.version`, and deployment environment.
- Normalized `http.route`, HTTP method, and status code.
- `rpc.service`/`rpc.method` or matching operations.
- `db.system` and sanitized database metadata.
- Messaging system, destination, and needed message correlation fields.
- Kubernetes namespace, workload, and cluster if policy permits.
- Error type, status, and critical events.

Avoid recording raw request/response bodies, tokens, cookies, passwords, emails, payment details, or SQL carrying sensitive data. Raw URLs with dynamic query strings also inflate cardinality and leak data.

Trace IDs and Span IDs are essential for correlation, yet should not become standard metric labels. Use structured log fields, trace context, or exemplars if supported. If processors strip attributes to save space, document the policy so investigators understand data boundaries.

## 9. Retention and Delayed-Incident Investigations

Retention governs whether late-discovered bugs can still be investigated. Too short a retention erases traces before analysis; too long a retention drives up storage, replication, snapshot, and query costs.

Determine:

- Time elapsed from incident occurrence to detection.
- Time needed by operations teams to reproduce and analyze issues.
- Which traces need longer retention based on business value.
- Whether the backend supports retention per index, tenant, service, or policy.
- Whether snapshots/backups are needed for data that must be preserved.
- Whether retention aligns with data governance and privacy policies.

Retention can be tiered: shorter sampling/retention for successful traces, longer retention for error traces or critical transactions if storage safely supports classification. Metrics can be downsampled to preserve long-term trends longer than detailed traces. Logs must strip secrets and carry their own retention.

Never treat sampling and retention as interchangeable. Sampling decides which traces are sent; retention decides how long stored data stays. Extending retention cannot bring back traces dropped by a sampler.

## 10. Queryability Is Part of Investigative Capability

Persisted data is not necessarily query-visible immediately. OpenSearch/Elasticsearch may need index refreshes; other backends have their own visibility delays. When the UI misses a trace right after a write ack, distinguish indexing delay from write failure.

Investigative capability also depends on index mappings, service/operation metadata, tag indexing, query limits, and backend capacity. Indexing too many high-cardinality attributes slows both ingest and queries. Cutting indexing speeds up writes, yet disables certain tag searches.

Distinguish fields needed for direct search from fields only needed when inspecting an opened trace:

| Field | May need indexing/search | May only need storing inside span |
|---|---|---|
| Service name | Usually required | Yes |
| Operation name | Usually required | Yes |
| Trace ID | Used to look up specific trace | Yes |
| Error status/type | Depends on search needs | Yes |
| Dynamic, high-cardinality attributes | Use caution | Usually retain selectively |
| Raw payloads | Avoid indexing and avoid storing if unnecessary | Store only under explicit policy |

Never index every attribute solely for search convenience. Select queryable attributes from concrete use cases, measuring mapping and query costs before expanding.

## 11. Measuring Throughput, Durability, and Completeness

A balanced dashboard measures every boundary using consistent units when comparing stages. For example, Kafka record count does not equal span count if each record holds multiple spans.

| Layer | Metrics | Question |
|---|---|---|
| SDK/receiver | Export attempts, accepted/refused spans | How much did apps send and receivers accept? |
| Processor | Filtered/dropped spans, batch size | How many spans were dropped or batched? |
| Queue | Queue items/bytes, enqueue failures, oldest age | Where is backlog sitting and how long can it hold? |
| Exporter | Sent spans, retries, send failures | Was data delivered to the backend? |
| Kafka | Produce acks, consumer lag, offset progress | Are messages retained and how far behind are consumers? |
| Storage | Write successes, item failures, latency, replica/WAL health | Under what policy did the backend confirm writes? |
| Query | Trace visibility delay, search errors, query latency | Can operators locate and read data? |
| Cost | Bytes/day, index growth, replication, retention | How many resources does telemetry consume daily? |

Define key ratios:

- Acceptance ratio = spans accepted by receiver / spans sent to receiver.
- Persistence ratio = spans acknowledged by storage / spans eligible for writing.
- Query availability = traces verified via Query / traces confirmed stored past query-visibility time.
- Drop ratio = spans dropped or lost per tier / spans entering that tier.

Ratios are meaningful only when denominators, time windows, and partial-success handling are explicitly defined. Never mix records, batches, and spans in the same calculation.

## 12. Trade-Off Examples Across Three Configurations

Suppose a pipeline receives 50,000 spans/second at peak. Three test configurations can be compared:

| Configuration | Ingest | Queue/durability | Sampling/retention | Expected trade-off |
|---|---|---|---|---|
| Throughput-first | Large batches, moderate concurrency | Short RAM queue, short retries | Low sampling, short retention | Low cost and high throughput; loses backlog on process/node faults and misses rare traces |
| Balanced | Byte/count/time-bounded batches, capped concurrency | Persistent queue or Kafka with suitable acks, backoff retries | Service/error-based sampling, data-tiered retention | Moderate cost and durability; demands disciplined queue and sampling operations |
| Investigation-first | Medium batches, payload and concurrency caps | Durable queues, broker/storage replication, generous retry budget | Higher sampling on critical flows, selective attributes, longer retention | Better reconstruction capability at higher disk, network, indexing, and query cost |

These are benchmark archetypes, not default Jaeger profiles. Actual behavior depends on span sizes, backends, replication, workloads, topologies, and error rates.

If a throughput-first setup loses traces on Pod restarts, improve durability at queue boundaries before extending retention. If an investigation-first setup overloads storage, trimming indexing or applying targeted sampling and query tuning often outperforms merely adding nodes.

## 13. Benchmarking and Failure-Mode Testing

Benchmarks measuring throughput only under sunny-day conditions reveal nothing about how data survives faults. Run workloads with production-like span distributions across failure scenarios.

A test matrix:

1. **Baseline:** steady traffic; measure accepted spans/s, storage writes/s, latency, and resources.
2. **Burst:** brief traffic surge; observe queue capacity and flush delays.
3. **Storage slowdown:** inject latency or cap write throughput in staging; watch backpressure and lag.
4. **Storage unavailable:** controlled disconnect; measure retries, queue growth, and dropped spans.
5. **Collector restart:** restart Pods while backlogged to verify queue persistence and shutdown.
6. **Broker/consumer interruption:** if using Kafka, stop consumers or brokers per staging scenarios and check offsets/replay.
7. **Partial failure:** inject mapping or payload errors to verify item-level error handling.
8. **Query load:** run searches by service, tag, and Trace ID to measure indexing/retention impact.
9. **Recovery:** restore the backend; measure drain time and recovery load spikes.
10. **Trace completeness:** send traces with known span counts and reconcile across ingest and query.

Archive configs, data seeds, loads, timings, errors, and results across runs. Avoid testing with tiny attribute-free spans only, as they underestimate payload size and indexing overhead.

## 14. Goal-Driven Configuration Workflow

1. Define ingest SLOs, query latency targets, outage tolerance, and investigative needs.
2. Classify traces by criticality, sensitivity, and required retention.
3. Measure span sizes, spans per trace, events/attributes, and traffic bursts.
4. Size batches by bytes, span count, and flush interval, then tune writer concurrency.
5. Choose queue mechanisms matching failure models: memory, persistent disk, or Kafka.
6. Set retry budgets, backoff, and backpressure so queues cannot grow unbounded.
7. Design sampling around trace value; account for head/tail sampling constraints.
8. Choose attributes to retain and fields to index for search.
9. Set retention by data tier and backend capacity.
10. Benchmark steady load, bursts, outages, restarts, and recovery.
11. Reconcile acceptance, persistence, query visibility, completeness, and cost.
12. Adjust one parameter group at a time and save before/after results.

When changing configurations, keep a rollback-ready baseline. Changing batches, concurrency, sampling, and retention together makes it impossible to tell which knob drove gains or overload.

## 15. Checklist for Balancing Throughput, Durability, and Investigative Capability

- [ ] Separate SLOs defined for throughput, durability, and queryability.
- [ ] OTLP acceptance, queue admission, storage acknowledgement, and query visibility are distinguished.
- [ ] Batches are bounded by bytes, span count, and flush interval.
- [ ] Concurrency is tuned to actual storage capacity.
- [ ] Bulk responses are verified at item level, not just HTTP status.
- [ ] In-memory, persistent disk, or Kafka queues match the failure model.
- [ ] Kafka acks, replication, ISR, and retention are verified if used.
- [ ] Queues enforce capacity caps and backpressure when downstream slows.
- [ ] Retries use backoff, jitter, retry budgets, and permanent-error classification.
- [ ] Sampling aligns with trace value and head/tail sampling limits.
- [ ] Attributes/events suffice for investigations without exposing secrets or sensitive payloads.
- [ ] Trace IDs and Span IDs are kept out of high-cardinality metric labels.
- [ ] Indexing/search is enabled only for attributes with clear use cases.
- [ ] Retention accounts for detection time, investigation time, and compliance requirements.
- [ ] Dashboards track accepted, queued, sent, persisted, dropped, and query-visible spans.
- [ ] Cost tracking covers bytes/day, index growth, replication, and retention.
- [ ] Bursts, storage outages, restarts, partial failures, and recovery have been benchmarked.
- [ ] Baselines, alert thresholds, and rollback plans are documented.

High throughput lets Jaeger v2 ingest traces efficiently, yet delivers real value only when data is not lost at critical boundaries. Durable queues, controlled retries, and storage acknowledgements improve durability; sensible sampling, valuable attributes, selective indexing, and right-sized retention preserve investigative capability within budget. Measure every stage independently from OTLP to Query, test failure and recovery paths, and select configurations grounded in your actual failure model and operational goals.
