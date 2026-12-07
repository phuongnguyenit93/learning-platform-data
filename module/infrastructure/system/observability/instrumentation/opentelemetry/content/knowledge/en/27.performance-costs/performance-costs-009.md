# Distinguishing Application, Collector, and Backend Costs

When deploying OpenTelemetry, costs do not live solely where traces, metrics, and logs are stored. The Java/Spring Boot application consumes CPU and memory to produce telemetry; the OpenTelemetry Collector receives, processes, queues, and forwards data; the backend consumes further resources to ingest, index, store, and serve queries.

These three layers interact, yet cannot be lumped into a single “OpenTelemetry overhead” figure. One configuration may barely raise application CPU while pushing high data volume to the Collector and backend. Another configuration may shrink backend storage via tail sampling while increasing Collector RAM and CPU. To control costs, you need to know what work each layer performs, where it consumes resources, and which boundary to measure.

This article distinguishes application, Collector, and backend costs; describes cost drivers across traces, metrics, and logs; explains cost attribution by service; and establishes an end-to-end measurement method to select configurations suited to operational needs.

## 1. Three Cost Layers in a Telemetry Pipeline

A typical OpenTelemetry pipeline looks like:

~~~text
Java / Spring Boot application
  |
  | Instrumentation, SDK, local buffers
  | CPU + heap + allocation + request overhead
  v
OTLP network
  |
  v
OpenTelemetry Collector
  | Receiver decode
  | Processors / sampling / transform
  | Batch / queue / retry / export
  | CPU + memory + disk + network
  v
Telemetry backend
  | Ingest / validation
  | Index / aggregation / compaction
  | Storage / retention / query
  | CPU + memory + disk + network
  v
Dashboards, alerts and investigations
~~~

Total cost can be viewed as the sum of independent parts:

\[
C_{total} = C_{app} + C_{collector} + C_{backend} + C_{network}
\]

Where:

- \(C_{app}\): additional resources inside the application process due to instrumentation and the SDK.
- \(C_{collector}\): resources of Collector agents/gateways to receive and process telemetry.
- \(C_{backend}\): ingest, indexing, storage, query, and retention costs.
- \(C_{network}\): bandwidth, egress, load balancers, and data transfer across zones or clusters.

This is an analytical model, not an exact billing formula. Vendors may bundle network, storage, or compute into a single line item. The purpose is separating causes to pinpoint where to optimize.

### 1.1. Why Separate the Three Layers?

Suppose low sampling is enabled in the SDK. Recorded and exported span counts drop, lowering OTLP traffic, Collector processing, and backend ingest. Yet instrumentation hooks still run to detect operations and create context.

Conversely, if all spans are kept at the SDK and tail sampling runs at the Collector, the application still builds and sends candidate data. The backend receives fewer traces, yet the Collector must buffer many traces in memory and evaluate sampling decisions.

An optimization in one layer can shift costs to another layer. Evaluation must examine both the whole pipeline and each component.

## 2. Costs at the Java/Spring Boot Application

Application cost is the additional resource usage inside the process serving business logic. This part can directly impact throughput, request latency, and Pod or VM CPU/memory limits.

### 2.1. Instrumentation CPU

The Java Agent or SDK can perform:

- Intercepting HTTP server/client, JDBC, messaging, and framework calls.
- Creating and ending spans and managing parent-child context.
- Injecting/extracting W3C Trace Context.
- Evaluating samplers and recording state.
- Recording attributes, events, links, exceptions, and status.
- Recording metric instruments into aggregations.
- Adding trace correlation to logs.
- Serializing and sending telemetry via exporters.

Cost grows with instrumented operation count, spans per request, attributes/events, and metric/log recording frequency. A request making multiple client calls can generate many spans even though business-wise it is a single incoming HTTP request.

### 2.2. Heap, Allocation, and GC

The application may hold active spans, ended span data awaiting export, metric aggregation state, log records, and batch queues. Large attributes, exception stack traces, or event payloads expand the object graph.

Higher allocation rates can increase GC activity. However, higher allocation does not mean retained heap rises at the same rate: short-lived objects can be collected quickly, whereas queues or long-lived spans retain objects longer.

Metrics to measure inside the Java process:

| Metric | Meaning in telemetry cost analysis |
|---|---|
| Process CPU / CPU time | Hook, SDK, serialization, and export cost |
| Throughput | Requests completed under the same workload |
| p50/p95/p99 latency | Impact on the request path |
| Heap used / live set | Telemetry data still retained |
| RSS / container memory | Actual memory occupied by the process |
| Allocation rate | Object creation speed |
| GC CPU / pause | Garbage collection overhead |
| SDK queue occupancy / dropped spans | Whether the exporter keeps up with span creation |

### 2.3. Metric Aggregation Cost in the SDK

The Metrics SDK holds aggregations by metric stream and attribute set. High cardinality increases aggregation state inside the application before data is even sent.

For example, a request duration metric has route, method, status group, region, and environment dimensions. If every request inserts order ID or user ID into attributes, combinations can scale with unique requests.

Thus, metric cardinality is not solely a backend problem. It can raise SDK memory and CPU, exported data point counts, and downstream costs.

### 2.4. Logging and Correlation Cost

Structured logging, MDC, and trace correlation aid investigations, yet every log record still requires building messages, fields, timestamps, and potentially serializing. High log volume or expensive object formatting can affect application CPU.

Prefer parameterized logging, avoid building diagnostic payloads when a log level is disabled, and attach only Trace ID/Span ID plus genuinely needed fields. Do not serialize entire request/response bodies just for search convenience.

### 2.5. Distinguishing Application Overhead from Exporter/Network

SDK exporters may send batches on background threads, yet the data is still created and held inside the application process. Therefore:

- CPU to build spans/metrics/logs belongs to application cost.
- SDK heap queues and batch payloads belong to application cost.
- Exporter encode/compression CPU and network sends typically appear inside the application process as well.
- Network egress is billed under network infrastructure or cloud billing depending on pricing rules.

When measuring, do not attribute all exporter costs to the Collector. Collector work begins only after receiving requests from the application.

## 3. Costs at the OpenTelemetry Collector

The Collector is a separate process or sidecar/agent/gateway. It receives, processes, and forwards telemetry to the backend. Collector resources do not sit inside the Java application heap, yet still belong to the observability infrastructure budget.

### 3.1. Receivers and Decoding

Receivers accept OTLP over gRPC or HTTP, handle connections, decode protobuf, and pass data into pipelines. Cost depends on:

- Request count and batch size.
- Span, data point, and log record counts.
- Attribute, event, and body sizes.
- TLS handshakes, connection reuse, and authentication.
- Enabled receivers and signals.

An application sending large batches with attribute-heavy payloads increases Collector decoding CPU and buffer memory.

### 3.2. Processor Chain

Each processor adds work:

| Processor / function | Typical cost |
|---|---|
| `memory_limiter` | Checks memory and applies backpressure/refusal near limits |
| `batch` | Buffers records into batches; uses memory and timers |
| `transform` | Evaluates OTTL, reads/writes attributes, renames or filters |
| `filter` | Evaluates conditions and drops records |
| `attributes` / `resource` | Map and metadata manipulation |
| `tail_sampling` | Buffers spans per trace and decides after a wait window |
| `routing` / connector | Splits or routes data across pipelines |

A processor may cut backend costs while increasing Collector costs. For example, `transform`/`filter` stripping unneeded payloads or attributes before the exporter reduces downstream bytes and storage, while the transform step itself consumes Collector CPU.

### 3.3. Queues, Retries, and Persistent Storage

Collector exporters can use sending queues to absorb temporary mismatches between receive rates and backend ingest rates. In-memory queues use RAM. Persistent queues use disk, I/O, and volume capacity.

Retries recover from temporary backend errors, though they extend data retention time and raise queue occupancy. When the backend stays slower than incoming rates for extended periods, queues fill regardless of size increases.

Measure:

- Queue size and capacity.
- Queue age or oldest waiting item if exposed by the component.
- Export request duration and retries.
- Failed, refused, or dropped telemetry.
- Disk usage and I/O when using persistent storage.
- Input rate vs. output rate.

### 3.4. Tail Sampling and Memory Footprint

Tail sampling must buffer trace spans before knowing whether a trace has errors, high latency, or matches a policy. Memory grows with concurrent traces, spans per trace, span size, and the decision wait window.

Tail sampling can reduce traces stored in the backend without reducing data already sent from applications to the Collector. Account for this cost on the Collector gateway or agent running tail sampling.

### 3.5. Agents and Gateways Have Different Cost Profiles

Collector agents typically run near applications or per node. Each agent handles a slice of telemetry; total cluster cost is the sum of agents plus orchestration overhead.

Collector gateways receive data from many services or nodes. They benefit from centralized batching and policy enforcement, yet can become concentration points for CPU, memory, network, and queues.

When comparing the two models, do not compare just the CPU of one Pod. Sum total resources across all agents, gateway replicas, network paths, and persistent volumes.

## 4. Costs at the Backend

The backend ingests and serves observability data. Costs typically include ingest compute, indexing, storage, compaction, replication, retention, and queries.

### 4.1. Ingest and Validation

The backend must receive, validate, normalize, and write data. High ingest rates increase compute, network, and write throughput. Large payloads or many attributes increase parsing and validation work.

If the backend bills by spans, data points, log events, or ingested bytes, input volume is a direct driver. Some services bill per host/container, series count, data volume, or subscription tier; use your provider's actual billing units.

### 4.2. Indexing and Cardinality

Traces may be indexed by service, span name, status, and selected attributes. Logs often need indexed fields for fast search. Metric backends must manage time series and labels.

High cardinality inflates metadata, indexes, and series counts. Logs with many dynamic fields or broadly indexed trace IDs can drive up costs. Not every backend indexes every field identically; understand your system's indexing policy and pricing units.

### 4.3. Storage, Replication, and Retention

Storage volume depends on:

- Daily ingest volume.
- Compression ratio and encoding.
- Replication factor or redundancy.
- Retention period.
- Index overhead and metadata.
- Compaction or tiering.
- Snapshot/backup policies.

With steady ingest, extending retention from 7 days to 30 days can multiply retained data severalfold depending on compression, deletion policies, and backend architecture. With tiered storage, older data may cost less while querying more slowly.

### 4.4. Queries and Dashboards

Backend costs do not stop at ingest. Broad queries, long time windows, high-cardinality group-by dimensions, regexes over log bodies, or frequent dashboard refreshes can consume substantial CPU and I/O.

Design queries around the questions being answered:

- Narrow by service/route/time range first.
- Avoid grouping by high-cardinality fields unnecessarily.
- Use recording rules or pre-aggregation where appropriate.
- Choose dashboard refresh intervals based on actual need.
- Separate ad-hoc investigation queries from continuous dashboard queries.

### 4.5. Costs Vary by Signal

| Signal | Common backend drivers |
|---|---|
| Traces | Ingested spans, payload size, indexed attributes, retention, trace search |
| Metrics | Active series, sample rate, histogram buckets, retention, query cardinality |
| Logs | Events/second, ingested bytes, field indexing, retention, full-text search |

You cannot compare costs across the three signals using record counts alone. One long log body can outweigh a small span; one histogram data point can expand into multiple bucket series at the backend; trace indexing can cost more than raw storage.

## 5. Measurement Boundaries for Accurate Cost Attribution

To attribute costs accurately, measure before and after each layer.

~~~text
App created
   |
   | A: SDK produced / dropped / exported
   v
Collector received
   |
   | B: after processors / sampled / filtered
   v
Collector exporter
   |
   | C: sent / retried / failed
   v
Backend accepted
   |
   | D: indexed / stored / retained / queried
   v
Backend usage and bill
~~~

Discrepancies reveal where data is dropped or multiplied:

- App creates many, SDK exports few: check sampler, processor, and SDK queue.
- SDK exports many, Collector receives few: check network, receiver, and endpoint.
- Collector receives many, exporter sends few: check filters, tail sampling, queues, and exporter errors.
- Collector sends many, backend accepts few: check ingest errors, rate limits, and auth.
- Backend accepted stays steady, bill rises: check indexing, retention, cardinality, and queries.

### 5.1. Do Not Let Span Count Alone Represent Total Cost

Span count does not directly reflect payload size, attribute count, event count, network bytes, or index overhead. Likewise, log record count does not reflect body size or indexed field count.

Collect volume and size together:

- Records/second per signal.
- Bytes/second before and after compression.
- Average and percentile payload sizes.
- Metric streams/active series.
- Queue occupancy and drop rates.
- Backend ingest bytes and storage growth.

### 5.2. Separate Telemetry Costs from Baseline Workload

Application CPU and memory were already serving business logic before telemetry was turned on. To measure the increment, compare the same workload and environment with telemetry off vs. on, or run stepped configuration tests.

Do not take total service CPU and attribute all of it to OpenTelemetry. Likewise, do not take total Collector CPU and assign all of it to a single service if the Collector ingests from multiple workloads.

## 6. Attributing Costs When Multiple Services Share a Collector

A Collector gateway can receive telemetry from many services. Gateway compute and memory are shared costs; transparent attribution rules are needed.

Candidate allocation keys:

| Allocation key | Suitable when | Limitations |
|---|---|---|
| Bytes received/exported per service | Network and processing correlate with payload size | Does not fully capture processor complexity |
| Records or spans/data points/logs | Record count is the primary driver | Record sizes vary widely |
| CPU time per pipeline/tenant if measurable | Processing workloads differ markedly | Not all Collectors offer fine-grained attribution |
| Queue occupancy or backlog contribution | One source routinely stresses queues | Requires per-tenant/source metrics |
| Equal share | No detailed telemetry and similar workloads | Skews attribution when traffic is uneven |

Use Resource attributes such as `service.name`, `service.namespace`, and `deployment.environment.name` to identify sources. Never use user ID, request ID, or trace ID as cost allocation dimensions.

If the Collector loses source identity mid-pipeline, enrich Resource metadata at the source or configure routing/tenancy before attribution. Do not guess the service from backend hostnames after metadata is stripped.

### 6.1. Shared Cost vs. Direct Cost

You can separate:

- Direct application cost: overhead measured inside each service.
- Direct Collector cost: agent/sidecar dedicated to one workload or node.
- Shared Collector cost: gateway serving multiple services.
- Direct backend cost: tenant or data source with dedicated usage metering.
- Shared backend cost: control plane, replication, query infrastructure, and baseline capacity.

Reports should distinguish direct measurements from allocation estimates. Do not present allocation estimates as direct measurements.

## 7. Example Unit Cost Estimates by Signal

Volume estimates help compare configurations before relying on real billing figures. The calculations below illustrate the math, not benchmarks or service pricing.

### 7.1. Traces

Assume:

- 200 requests/second.
- Average 6 spans/request.
- Head sampling 10%.
- Average serialized size 1 KB/span.

Approximate exported spans:

\[
200 \times 6 \times 0.10 = 120 \text{ spans/second}
\]

Raw daily payload:

\[
120 \times 1024 \times 86400
\approx 10.6 \text{ GB/day}
\]

This figure excludes compression, Resource metadata, OTLP framing, retries, backend indexing, and replication. It also assumes steady traffic and sampling ratios all day.

### 7.2. Logs

Assume a service emits 200 log records/second at 500 bytes/record on average:

\[
200 \times 500 \times 86400
= 8.64 \text{ GB/day}
\]

Reducing log volume by dropping repetitive DEBUG/INFO logs or trimming unneeded payloads lowers transmitted and stored bytes. However, error, audit, and security logs must be kept as required.

### 7.3. Metrics

Assume a metric has:

- 8 route templates.
- 4 HTTP methods.
- 5 status groups.
- 3 regions.
- 2 environments.

Theoretical combinations:

\[
8 \times 4 \times 5 \times 3 \times 2 = 960
\]

This is a simple maximum if every combination occurs. Adding one dimension with 100,000 values like customer ID pushes the upper bound to 96 million combinations. Not every combination will occur, yet the multiplication shows how a single unbounded dimension can blow a cardinality budget.

### 7.4. Comparing Configurations with Cost per Unit

Normalized units can be used:

- CPU milliseconds per million spans processed.
- Collector memory per million queued records or per input MB/s.
- Backend ingest cost per GB.
- Storage cost per GB-month.
- Active metric series per service.
- Query CPU/time per dashboard refresh.

Units should match measurement capabilities and billing mechanics. If a provider charges per host or container rather than bytes, report both actual billing units and technical metrics that explain them.

## 8. Choosing Optimization Targets by Constraint

No single configuration minimizes every cost simultaneously. Strike a balance across investigative detail, application overhead, Collector capacity, and backend billing.

### 8.1. When the Application Is CPU-Constrained

Prioritize:

- Auditing instrumentation hooks and duplicate spans.
- Reducing expensive attributes/events or large payloads.
- Using appropriate head sampling when sampling is acceptable.
- Avoiding synchronous export on the request path.
- Profiling CPU and allocations with JFR/async-profiler.

Tail sampling at the Collector does not equally reduce application recording and transmission work.

### 8.2. When the Collector Is Memory-Constrained

Prioritize:

- Checking active queues and batch sizes.
- Shortening `decision_wait` or tuning tail sampling capacity.
- Splitting pipelines or scaling the Collector to match throughput.
- Using `memory_limiter` and setting sensible resource limits.
- Evaluating persistent queues if durability is needed, while monitoring disk.

Raising `memory_limiter` thresholds without raising container memory can still cause Collector OOMs. Raising queue capacity only delays queue exhaustion if backend throughput does not improve.

### 8.3. When Backend Ingest/Storage Is Too Expensive

Prioritize:

- Trace sampling at the SDK when reduced trace volume is acceptable.
- Tail sampling when error/slow traces must be kept and Collector capacity suffices.
- Reducing metric cardinality and unnecessary histogram dimensions.
- Reducing log payloads, log levels, and duplicate logs.
- Shortening retention or moving older data to cheaper storage tiers.
- Reducing indexing on rarely queried attributes.

Filtering at the Collector reduces backend ingest, though data still crosses the application and receiver. To cut network and Collector load as well, drop as close to the source as policy allows.

### 8.4. When Network Egress Is the Main Cost

Prioritize shrinking bytes before crossing billable boundaries:

- Trim span/log payloads.
- Enable compression if CPU has budget.
- Batch appropriately to cut request overhead.
- Place Collectors close to applications or in the same region as the backend.
- Avoid routing data across unnecessary gateways or regions.

Measure actual post-compression bytes and include retry traffic.

## 9. Measuring Costs Layer by Layer

A measurement plan needs a baseline plus observations across application, Collector, and backend.

### 9.1. Application

Run the same workload with telemetry off and on. Collect:

- CPU time and CPU throttling.
- Throughput, p95/p99 latency.
- Heap, RSS, allocation rate, and GC.
- Spans created/recorded/exported if exposed.
- Metric instruments/series and log records/second.
- SDK queue occupancy, export duration, and dropped data.

Keep JVM, CPU quota, memory limit, dataset, and request mix identical across runs.

### 9.2. Collector

Monitor:

- Process CPU, RSS, and `memory_limiter` events.
- Receiver accepted/refused records.
- Processor input/output and dropped records.
- Exporter sent/failed/retried records.
- Queue size, capacity, and age.
- Persistent queue disk usage and I/O.
- Bytes received and sent per signal or pipeline if available.

Internal metric names and per-component breakdowns vary across Collector distributions/versions. Check which metrics are actually exposed before building dashboards.

### 9.3. Backend

Collect:

- Accepted ingest records and bytes per signal.
- Rejected/throttled ingest.
- Active metric series and cardinality.
- Daily storage growth.
- Index size and compaction/replication overhead.
- Query CPU, latency, and scan bytes.
- Retention and tiered storage usage.
- Provider usage/billing units.

Reconcile usage metrics with invoices or billing exports. Do not assume received OTLP bytes equal stored bytes or billed amounts.

### 9.4. A/B Testing

You can compare three configurations:

| Configuration | SDK sampling | Collector processing | Observation goal |
|---|---|---|---|
| A | 100% | Basic batching and export | High-volume baseline |
| B | Head sampling 10% | Batching and export | Impact of source-side reduction |
| C | 100% | Tail sampling keeping errors/slow | Collector and backend costs post-sampling |

Hold the workload steady and measure application, Collector, and backend separately. Configuration C may bring backend volume close to B or differ by policy, yet the Collector still receives and processes trace candidates. Do not draw conclusions from the storage bill alone.

## 10. Tagging and Budget Governance

To track costs per service, maintain stable Resource attributes and a clear ownership convention.

Commonly useful attributes:

- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `cloud.region`
- `k8s.namespace.name`
- `k8s.cluster.name`

Do not turn every request or user into a cost center. Use service, team, environment, cluster, or controlled tenants. If attributing costs to teams, maintain service-to-team mappings in an inventory/chargeback system rather than injecting mutable owner fields into every metric dimension.

### 10.1. Budgets per Signal

Separate budgets can be defined:

| Signal | Technical budget examples |
|---|---|
| Traces | Spans/s, bytes/day, sampling ratio, retention days |
| Metrics | Active series, data points/s, histogram bucket count |
| Logs | Events/s, bytes/day, indexed fields, retention days |
| Collector | CPU, memory, queue capacity, disk budget |
| Backend | Ingest GB/day, storage GB-month, query budget |

Budgets need alert thresholds and accountable owners. When thresholds are crossed, investigate what drove the volume increase before blindly dropping operationally valuable telemetry.

### 10.2. Chargeback and Showback

Showback reports usage to teams without necessarily billing internally. Chargeback allocates actual or estimated costs to teams under agreed rules.

Reports should distinguish:

- Direct measurements per resource/tenant.
- Shared infrastructure allocations.
- Estimated unit costs.
- Actual billed amounts.
- Time window and allocation rules.

A good showback dashboard helps teams see which service produces the most log bytes, metric series, or spans, while clearly documenting shared costs and allocation tolerances.

## 11. Common Mistakes in Cost Attribution

| Misconception | Why it is wrong | Correct analysis |
|---|---|---|
| Backend stores few traces so the app has zero overhead | Sampling may run at the Collector after the app already sent spans | Measure SDK sampling and Collector input/output |
| Collector CPU rose because of one specific service | A gateway may receive from multiple services | Attribute by source Resource and bytes/records |
| Span count equals storage size | Spans vary in payload size and index overhead | Measure payload bytes, indexes, and storage growth |
| Enlarging queues lowers costs | Queues only absorb bursts and can raise RAM/disk | Compare input rate, export rate, and outage duration |
| Halving retention always halves total bill | Minimums, replication, indexes, or tier fees may apply | Check billing model and storage policies |
| Head sampling and tail sampling are equivalent | They drop data at different layers | Measure app export, Collector input, and backend ingest |
| Metric cardinality is only a backend issue | The SDK also holds aggregation state | Measure active streams and app memory |
| All exporter bytes count as network billing | Traffic may be intra-zone or unmetered | Cross-check cloud/network billing by region/path |
| Shared gateway costs can be split equally | Workloads and payload sizes differ | Use bytes/records/CPU attribution and publish the split rule |

## 12. Checklist for Separating and Controlling Costs

- [ ] Separate application, Collector, backend, and network costs.
- [ ] Measure application CPU, latency, heap, RSS, allocation, and GC.
- [ ] Measure SDK queues, sampling, exported spans, and dropped data.
- [ ] Measure Collector receivers, processors, exporters, queues, retries, CPU, memory, and disk.
- [ ] Measure backend ingest, cardinality, indexing, storage, retention, and queries.
- [ ] Distinguish SDK head sampling from Collector tail sampling.
- [ ] Do not assign all exporter costs to the Collector.
- [ ] Do not use span or log record counts as the sole proxy for bytes/storage.
- [ ] Keep metric cardinality and histogram dimensions controlled.
- [ ] Trim unneeded log payloads and indexed fields.
- [ ] Set stable Resource attributes for attribution by service/team/environment.
- [ ] Separate direct costs from shared costs and allocation estimates.
- [ ] Size Collector queues, tail sampling memory, and persistent disks for the workload.
- [ ] Evaluate compression against CPU and network egress.
- [ ] Measure retry traffic and backend throttling.
- [ ] Compare identical workloads during A/B configuration tests.
- [ ] Reconcile technical usage with actual billing units.
- [ ] Maintain separate budgets and alerts for traces, metrics, and logs.
- [ ] Document trade-offs between investigative capability and cost.

## 13. Hands-On Exercise: Cost Attribution for Checkout

A system has three Spring Boot services: `checkout`, `payment`, and `inventory`. All three send traces, metrics, and logs to a shared Collector gateway, which exports to the backend.

Steps:

1. Measure CPU, heap, RSS, allocation, and request latency of each service with telemetry disabled.
2. Enable instrumentation and re-measure each service under the same workload.
3. Collect Resource attributes identifying service and environment.
4. Measure bytes/second and records/second each service sends to the gateway.
5. Measure gateway CPU, memory, queue occupancy, and export throughput.
6. Collect ingest bytes, active metric series, log volume, and storage growth at the backend.
7. Compute each service's share of bytes or records in total gateway input.
8. Separate application direct cost, gateway shared cost, and backend usage cost.
9. Test head sampling or log volume reduction on one service, then measure differences across all three layers.
10. Write a report stating direct measurements, allocated costs, and error margins.

Sample report table:

| Layer | Metric | Checkout | Payment | Inventory | Shared |
|---|---|---:|---:|---:|---:|
| Application | CPU overhead | Measured | Measured | Measured | — |
| Application | Memory/allocation | Measured | Measured | Measured | — |
| Collector | Input bytes/second | Measured | Measured | Measured | Total |
| Collector | CPU/RSS | — | — | — | Measured |
| Backend | Ingest bytes/day | Measured or allocated | Measured or allocated | Measured or allocated | Total |
| Backend | Storage growth | Allocated | Allocated | Allocated | Total |

Do not fill in hypothetical figures as results. Record sampling configuration, Java Agent/SDK versions, Collector replicas/resources, backend plan, and measurement window so others can reproduce the test.

## Conclusion

OpenTelemetry costs reside across three main layers: the application generating and buffering telemetry; the Collector receiving, processing, queuing, and exporting; and the backend ingesting, indexing, storing, and serving queries. The layers share one pipeline yet have different cost drivers, so changes like head sampling, tail sampling, filtering, or retention can shift costs between layers. Measuring at the application–Collector–backend boundaries, separating direct from shared costs, and reconciling usage with actual billing reveals exactly where to optimize while preserving sufficient telemetry for Java/Spring Boot operations.
