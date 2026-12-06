# Verifying Latency, Completeness, and Queryability of Observability Data

Telemetry is only useful when data arrives fast enough, accurately reflects what is happening, and can be queried when operators need to investigate. A dashboard may still render chart lines even after a subset of instances stopped emitting metrics; logs may arrive late after an incident has ended; traces may miss spans in a critical service; or data may be collected yet remain unqueryable due to improper indexing, retention, or access permissions.

Readiness assessment must verify the quality of the entire observability path: from applications emitting metrics, logs, and traces, through agents/collectors, buffers, networks, ingest pipelines, storage, and indexing, all the way to dashboards, alerts, and investigative queries. Three attributes require evaluation: **latency/freshness**, **completeness**, and **queryability**. They are tightly linked yet do not substitute for one another: complete data arriving too late fails to detect incidents promptly; fast data missing critical instances or traces leads to wrong conclusions; complete and fresh data that queries too slowly still delays response.

## 1. Identify Observability Data Requiring Protection

Observability typically encompasses three primary telemetry types:

- **Metrics:** measurements aggregated over time or categorical dimensions, such as request rates, error rates, latency percentiles, CPU, queue depth, and saturation.
- **Logs:** timestamped, contextual events typically recording actions, states, errors, or changes.
- **Traces:** sequences of spans describing the path of a request or operation across components and dependencies.

Beyond those three, systems may store profiles, operational events, audit records, exemplars, deployment markers, and SLI/SLO data. Each type differs in size, frequency, time sensitivity, cardinality, retention, and query pattern.

### Identify Critical Telemetry by Journey

Not all debug logs carry equal weight. Identify signals essential to:

- Detect services breaching SLIs/SLOs or error budgets.
- Identify impacted transactions and user cohorts.
- Locate the service, dependency, or release causing the issue.
- Distinguish application, infrastructure, network, data, and configuration failures.
- Investigate changes occurring near the onset of an incident.
- Satisfy audit, security, and post-incident investigation requirements.

For each critical signal, document its owner, generation source, frequency, required labels/attributes, freshness targets, retention, access permissions, and common queries. This clarifies which data needs high reliability guarantees versus what can be sampled or stored briefly.

### Map the Telemetry Path

A typical path:

```mermaid
flowchart LR
    A[Application / Runtime] --> B[SDK / Agent]
    B --> C[Collector / Gateway]
    C --> D[Buffer / Queue]
    D --> E[Ingestion / Processing]
    E --> F[Storage / Index]
    F --> G[Query API]
    G --> H[Dashboard / Alert / Investigation]
```

Every hop can introduce delay, data loss, or data mutation. Checking only collector health without verifying storage and queryability does not prove on-call engineers can use the final telemetry.

## 2. Distinguish Latency, Freshness, and Query Latency

The word "latency" can refer to several distinct intervals. Clearly define start points, end points, and measurement methods to avoid confusion.

### Generation-to-Ingestion Latency

Time from when the application creates telemetry until the ingest system accepts the data. It reflects delays across SDKs, agents, collectors, networks, and ingest endpoints.

### Ingestion-to-Queryable Latency

Time from when data is ingested until it becomes queryable via the query API or dashboard. Data may have been received yet not parsed, indexed, compacted, or placed into a query-serving storage tier.

### End-to-End Telemetry Freshness

Freshness measures the age of the newest queryable data. For instance, if at 10:05 the newest metric has timestamp 10:04:30, freshness is roughly 30 seconds, assuming trustworthy clocks and timestamps. Distinguish event timestamps from ingestion timestamps; an event may be created earlier and shipped later.

### Query Latency

Query latency is the time from when a user or alert engine submits a query until usable results return. It depends on storage, indexes, query plans, time ranges, cardinality, caches, and concurrency.

| Metric | Interval Measured | Operational Question |
|---|---|---|
| Export/batch delay | Application creates data until agent/collector receives | Are the SDK or agent congested? |
| Ingestion latency | Telemetry created/pushed until ingest accepts | Does data leave workloads and reach the backend on time? |
| Indexing/availability delay | Ingest until queries see data | Is received data processed and indexed promptly? |
| Freshness | Age of newest queryable data | How current is the state seen by dashboards and alerts? |
| Query latency | Query submission until results return | Can on-call investigate within acceptable time? |

Never use one single metric to represent all intervals above. For example, a fast-responding ingest API does not prove data is already queryable.

## 3. Set Freshness Targets by Use Case

Each telemetry type and use case has different timing needs. Payment transaction alerts may need near-real-time data; monthly capacity reports can tolerate longer delays.

Examples of targets to define:

- Metrics for availability/error-rate alerts: updated within a short window sufficient for early detection.
- Logs for incident investigation: searchable within a timeframe aligned with response targets.
- Traces for failed requests: queryable shortly after request completion or within an agreed threshold.
- Audit events: require preservation, ordering, and durability per policy, potentially prioritizing completeness over instant query speed.
- Batch/analytics telemetry: freshness may be in minutes or hours depending on reporting needs.

Do not apply one freshness threshold across all telemetry. Weigh purpose, criticality, response windows, and the cost of near-real-time ingestion.

### Freshness SLI

An SLI can be defined as the percentage of samples or events queryable within a deadline:

\[
Freshness\ SLI = \frac{\text{events queryable within threshold } T}{\text{total valid events generated}} \times 100\%
\]

For example, 99% of alert-relevant events appear in the query backend within 60 seconds. The denominator must be clearly defined. If only ingested events are used as the denominator, events lost before ingest are ignored and the SLI becomes artificially optimistic.

### Measure Data Age Across Dimensions

Freshness should be segmented by service, environment, region, collector, signal type, and partition. A system-wide average can mask a cluster silent for 20 minutes. For each critical group, track last-seen timestamps, ingest timestamps, indexing timestamps, and active reporting source counts.

## 4. Verify Telemetry Completeness

Completeness is the extent to which required data actually exists in the backend with expected contents and scope. No single measurement suits every telemetry type; define completeness by source, signal type, fields, and use case.

### Metric Completeness

Verify:

- Expected services, instances, pods, nodes, zones, and regions all emit series.
- Scrape or export intervals have no unexpected gaps.
- Critical metrics carry mandatory labels/attributes such as service, environment, version, and region.
- Counters are not reset or duplicated by flawed collection.
- Required histograms/buckets and exemplars are exported properly.
- Appearing or disappearing series are explainable by rollouts, scaling, or lifecycles.

A dashboard may keep showing metrics from some instances while part of a workload has lost telemetry. Therefore, compare the expected target inventory against actual reporting sources.

### Log Completeness

Verify:

- Critical log sources send data within expected intervals.
- Logs carry required timestamps, severities, service identities, environments, and correlation contexts.
- Parsers do not drop or corrupt structured events.
- Dropped, truncated, sampled, or redacted logs are counted and classified.
- Key events—deploys, authentication failures, permission changes, and transaction failures—are captured.
- "No events occurred" can be distinguished from "source stopped shipping logs".

Every debug log does not have to be present if filtered intentionally by policy. Distinguish logs permitted to drop from mandatory audit/security events requiring preservation.

### Trace Completeness

Traces can miss spans due to sampling, uninstrumented SDKs, broken context propagation, exporter queue overflows, or backend drops. Verify:

- Percentage of requests with trace context at entry points.
- Percentage of traces containing spans across critical services.
- Whether parent/child relationships and trace IDs survive HTTP/RPC/message boundaries.
- Whether error spans, statuses, durations, and dependency attributes are complete.
- Whether sampling policies retain error traces, slow traces, and critical flow traces.
- Rates of orphan spans, incomplete traces, and exporter failures.

A trace missing a downstream span could result from lost context propagation, inconsistent sampling, or uninstrumented services. Do not conclude the downstream service was not called merely because a span is missing.

## 5. Measure Completeness Using Expected Sources and Canary Telemetry

To detect lost data, estimate which sources or events ought to have appeared. Approaches include:

- Comparing expected target/instance lists against actively scraped or reporting targets.
- Using heartbeat metrics from every agent/collector to detect silent sources.
- Attaching sequence numbers or event IDs to canary events to spot gaps or duplicates.
- Comparing events generated at source against events ingested/accepted/indexed per time window.
- Using independent audit counters or control totals for critical events.
- Monitoring exporter queue drops, collector refusals, backend rejections, and storage write failures.

Canary telemetry is a test signal emitted periodically from a known source with a queryable ID or sequence. If a canary is emitted yet fails to appear on time, teams detect pipeline failures. However, a canary only proves its own path; multiple emission points and payload types are needed to cover distinct paths.

### Calculating Completeness Rate

A simple calculation:

\[
Completeness = \frac{\text{valid events confirmed at destination}}{\text{valid events generated at source}} \times 100\%
\]

Calculations must handle late-arriving events, duplicates, retries, and reconciliation windows. Comparing two counters at the exact same instant can mistake in-flight data for lost data. Use watermarks or wait a grace period before declaring events missing.

For time-series metrics, "event count" is not always the right unit. Measure successful scrape ratios, percentage of targets with fresh samples, per-series gaps, or coverage of critical sources.

## 6. Understand Sampling, Filtering, and Cardinality

Sampling and filtering control costs while directly affecting completeness. Know exactly which data is retained, which may be dropped, and under which rules.

### Sampling

Sampling selects a subset of telemetry to store or process. For traces, head-based sampling decides at the start of a request; tail-based sampling decides after observing attributes like errors or duration. Head sampling is simple and cuts load early, yet can miss rare error traces. Tail sampling prioritizes errors and slow traces, yet requires buffering, state, and resources to wait for decisions.

Sampling policies should:

- Retain a representative rate of normal flows.
- Prioritize error traces, slow traces, and critical transactions per policy.
- Stay consistent across services so traces do not lose spans from conflicting sampling decisions.
- Record sampling rates and dropped counts so investigators understand data limits.
- Be adjustable during incidents without overloading backends.

### Filtering and Redaction

Filtering strips signals or fields per policy; redaction masks or removes sensitive data. Distinguish noise-filtering from stripping required evidence. Filter/parser changes must be reviewed, versioned, and tested on sample data.

### Cardinality

Cardinality is the count of distinct values of a label or label combination. Labels like user ID, request ID, email, or raw URL can create very high cardinality, inflating series counts, index size, memory, and query cost.

Avoid using per-request unique identifiers as metric labels. Put request IDs in trace/log context or appropriate exemplars instead. Use route templates rather than raw URLs, group status codes, and bound label value sets. Cardinality limits can protect backends, yet breaching them may drop series; monitor overflows and know which signals are impacted.

## 7. Verify the Pipeline Does Not Lose or Corrupt Data

Telemetry can be lost at many hops. Monitor each stage rather than watching only aggregate ingest rates.

### SDKs and Exporters

Inspect batch sizes, flush intervals, retries, queue sizes, memory limits, and shutdown flushes. If a process is killed abruptly, data in memory buffers can be lost. Understand exporter guarantees and behavior when backends are unavailable.

### Agents and Collectors

Track:

- Receiver accepted/refused records.
- Processor errors, transform failures, and dropped records.
- Exporter sent/failed/retried records.
- Queue occupancy, queue capacity, enqueue failures, and send latency.
- CPU, memory, disk buffers, file descriptors, and restart counts.
- Config reloads, pipeline versions, and target endpoints.

A collector may accept telemetry quickly while its exporter backs up. When queues fill, collectors may drop data or exert backpressure on sources depending on config. Confirm exact behavior when downstream slows down.

### Network and Ingest Endpoints

Verify DNS, TLS, authentication, rate limits, request sizes, compression, `Retry-After`, packet loss, and endpoint availability. Unbounded retries can overwhelm backends upon recovery. Use exponential backoff, jitter, and queue caps to prevent retry storms.

### Processing, Parsing, and Indexing

Parsers can drop non-conforming events; enrichment can fail; indexers can lag; storage can reject writes. Track records entering/exiting each processor, parse errors, schema mismatches, indexing delays, and write failures. Retain redacted error samples for debugging.

### Storage and Retention

Check write availability, shard/partition health, replication, compaction, retention deletion, and quotas. Data can be ingested yet vanish prematurely due to lifecycle policies or insufficient space. In multi-tier storage, verify critical data remains queryable in the right tier throughout retention.

## 8. Buffering, Backpressure, and Behavior During Backend Disconnections

Buffers absorb transient spikes but cannot store indefinitely. Calculate capacity and outage tolerance when backends cannot accept data.

### Buffer Sizing

If sources generate telemetry at an average rate \(R\) bytes/second and must tolerate an outage of \(T\) seconds, the theoretical minimum buffer size is:

\[
Buffer_{min} = R \times T
\]

For example, a pipeline emitting 2 MB/s needing to survive a 15-minute (900-second) backend outage requires 1,800 MB theoretically before overhead, compression, metadata, and headroom. Add safety margins, disk caps, and full-buffer policies. When multiple sources or bursts exist, use peak rates and empirical profiles rather than averages alone.

### Backpressure

Backpressure slows or throttles sources when downstream cannot keep up. It protects systems yet can impact applications if exporters are synchronous or queues share resources. Determine:

- Do sources block business requests when telemetry backends slow down?
- Can telemetry drop per policy, or must it buffer durably?
- When buffers fill, which data types drop first?
- Are alerts triggered before limits are reached?
- After backend recovery, will drain rates overload the backend?

Telemetry must never crash business services. For non-essential logs/traces, cap CPU/memory and avoid blocking critical paths. For mandatory audit/security events, use durable storage and alert when recording fails, per organizational requirements.

### Replay After Outage

When backends recover, buffered data may be replayed. Verify duplicate handling, original timestamps, ordering, retention, and replay rates. Replaying too fast can re-overload the backend. Rate-limit drain speeds or prioritize fresh telemetry so alerts recover first while preserving historical data per policy.

## 9. Queryability and Query Quality

Data is only truly useful when operators can locate and analyze it within acceptable timeframes. Queryability is more than the query API returning HTTP 200; results must match scope, include required fields, be interpretable, and return within thresholds.

### Query Dimensions to Support

For production services, operators routinely filter by:

- Service, environment, version, and region.
- Instance/pod/node or workload identity.
- Time range and event timestamp.
- Severity, status code, error type, and operation.
- Trace ID, span ID, request/correlation ID, or protected business transaction ID.
- Dependency, route template, and tenant group when permitted.
- Deployment/change markers and incident windows.

Not every dimension is needed on all of metrics, logs, and traces. Design semantic conventions and correlation fields to connect signals without causing high cardinality or exposing sensitive data.

### Correlation Across Metrics, Logs, and Traces

An effective investigation flow starts from an anomalous metric, jumps to an exemplar or representative trace, and opens related logs by trace ID/request ID. Deployment markers pinpoint changes near incident onset.

For correlation to work:

- Trace context propagates across HTTP/RPC and message boundaries per chosen standards.
- Logs record trace ID/span ID when context exists.
- Metrics carry exemplars or appropriate links if supported by the platform.
- Timestamps have consistent timezones/precision with proper clock synchronization.
- Service name, environment, version, and operation use standardized values.
- Correlation fields are not unintentionally stripped by redaction or parsers.

Do not use trace IDs or request IDs as high-cardinality metric labels. They belong in logs, traces, and exemplars.

### Query Latency and Scalability

Test queries under representative scenarios:

- Dashboard queries routinely used during incidents.
- Short and long time-range queries.
- Filtering by service/version/region and combined predicates.
- Looking up traces by ID and logs by correlation ID.
- Aggregations, percentiles, group-bys, and high-cardinality queries.
- Concurrent execution by multiple operators and alert rules.
- Querying during ingest spikes or backend buffer replays.

Measure p50/p95/p99 query latency, timeouts, result sizes, scanned bytes, cache hits, concurrency, and backend resource consumption. A query returning accurate results after 60 seconds may fail incident response needs.

### Avoid Overload-Inducing Queries

Unbounded time ranges, broad wildcards, or group-bys on high-cardinality labels impose heavy load. Enforce sensible default time ranges, result size limits, query timeouts, concurrency quotas, and appropriate indexes. Identify slow queries and their owners to optimize dashboards or saved queries.

## 10. Retention, Indexing, and Time-Based Queryability

Retention must satisfy operational investigation, audits, and cost. Data can split across hot, warm, and cold tiers with varying query latencies.

Teams must define:

- Retention for metrics, logs, traces, audit events, and profiles.
- Which data needs fast queries versus slower retrieval.
- Whether time-, tenant-, or service-based indexes/partitions suit workloads.
- Whether lifecycle/TTL rules ever delete data before required periods expire.
- Turnaround times to restore or query cold/archive data.
- Forecasted ingest, index, storage, replication, and query costs under growth.
- Deletion permissions/retention locks and legal hold requirements if any.

Do not apply uniform retention across all telemetry types. Sampled traces may retain less than audit logs; audit records may require dedicated preservation controls. Align with Security, Legal, Data Owners, and operations per organizational policy.

## 11. Security and Telemetry Query Permissions

Telemetry can contain personal info, tokens, URLs with sensitive parameters, SQL statements, payloads, or internal metadata. Queryability must go hand in hand with access permissions and data controls.

Verify:

- RBAC by user group, service, environment, and data type.
- Masking/redaction at source or ingest before storage.
- Absence of passwords, tokens, private keys, session cookies, or sensitive payloads in logs/traces.
- Tenant isolation and query filters that regular users cannot bypass.
- Audit logs for queries or exports of sensitive data per policy.
- Encryption in transit/at rest and key management.
- Limits on exports, downloads, API tokens, and credential lifetimes.
- Emergency access processes and post-use reviews.

Avoid overly broad redaction that removes needed investigative fields. Test with sample data to verify secrets are masked while trace IDs, error types, and operational metadata remain intact.

## 12. Measure Telemetry Quality as a Service

The observability platform needs its own SLIs/SLOs or clear operational targets. Suggested indicators:

| Attribute | Suggested SLI | Interpretation |
|---|---|---|
| Ingestion availability | Ratio of valid requests/records accepted by ingest | Is the backend accepting data? |
| Freshness | Ratio of samples/events queryable within threshold T | How fresh is data when operators query? |
| Completeness | Ratio of expected targets/samples/events present at destination | Are any sources or events missing? |
| Query availability | Ratio of valid queries returning successful results | Can operators access data? |
| Query latency | p95/p99 query duration by query type | Is investigation fast enough? |
| Retention compliance | Ratio of datasets kept for exact policy duration | Is data deleted early or retained too long? |
| Correlation coverage | Ratio of required traces/logs carrying correlation context | Can signals be linked during investigation? |

SLIs require defined denominators, measurement sources, windows, exclusions, and owners. For instance, ingestion availability can appear high even while collectors drop data before sending; therefore, use source-side counters or canaries to measure completeness independently.

Do not set a single SLO for all telemetry. Metrics for alerts, audit logs, and sampled traces have distinct targets. Classify by criticality and document limitations from sampling or retention.

## 13. Test Latency, Completeness, and Queryability

Testing must cover both normal paths and degraded conditions.

### Latency/Freshness Testing

- Emit canary events with known timestamps and sequences.
- Measure elapsed time from source to collector, ingest, index, and queryability.
- Increase ingest rates to observe queueing and indexing delays.
- Simulate slow or disconnected backends for a bounded period.
- Recover the backend and measure backlog drain time.
- Check freshness per region, signal type, and collector.

### Completeness Testing

- Compare expected targets against reporting targets.
- Generate canary metrics/logs/traces from representative sources.
- Simulate exporter queue overflows, collector restarts, or network interruptions in test environments.
- Inspect dropped/refused/parse-error counters.
- Verify duplicates, out-of-order, and late arrivals are handled properly.
- Reconcile event IDs/sequences or control totals after replay.

### Queryability Testing

- Execute key saved queries and dashboards.
- Query by trace ID, request ID, service/version, and time range.
- Check results after ingest and after indexing delays.
- Run concurrent queries and heavy queries within safe bounds.
- Test permissions: authorized users read needed data; unauthorized users are denied.
- Verify retention, tier transitions, and historical data queries.

### End-to-End Testing

Generate a test business request carrying a correlation ID, then verify corresponding metrics, logs, and traces can be retrieved within target time. Confirm traces span critical services, logs expose no secrets, and dashboards support drill-down. This is stronger evidence than testing individual collectors or storage endpoints in isolation.

## 14. Operating When the Observability Backend Degrades

Observability platforms can suffer incidents too. Production services must know how to keep operating when metrics/logs/traces are incomplete.

### Assess Degradation Levels

- **Metrics unavailable:** metric-based alerts may fail to detect incidents; use independent health checks or signal channels.
- **Logs delayed/lost:** root cause investigation may lack evidence; preserve local logs or separate audit sources per requirements.
- **Traces sampled/dropped:** traces are incomplete; lean further on metrics and logs while noting sampling limits.
- **Query backend slow:** dashboards/alerts may time out; switch to minimal dashboards or backup status channels.
- **Storage unavailable:** collector buffers may fill; enforce priority policies and alert prior to drops.

### Runbooks and Fallbacks

Runbooks should specify:

1. How to isolate whether issues lie in source, collector, network, ingest, storage, or query.
2. Independent dashboards/metrics to inspect observability pipeline health.
3. Buffer limits and how long the backend can be down before data loss.
4. How to shed ingest volume or adjust sampling within authorized permissions.
5. How to preserve mandatory audit/security events.
6. How to access local logs or backup tools during backend outages.
7. How to recover, replay, detect duplicates, and verify completeness post-outage.
8. Owners, escalations, and criteria for declaring an observability platform incident.

Never rely solely on the failing backend itself to alert on its own outage. Use synthetic probes, independent heartbeats, or a separate monitoring path to detect when the telemetry pipeline stops working.

## 15. Example: Ingest Succeeds Yet Dashboards Still Miss Data

A service running across three regions ships metrics and logs through collector gateways to an observability backend. The ingest endpoint reports high request success rates, yet dashboards show several pods in Region C lacking new logs for 12 minutes.

The team inspects each hop and finds:

- Agents in Region C still generate logs and write to local queues.
- The collector gateway receives data, yet its exporter is retrying due to backend throttling.
- Queues grow and hit warning thresholds; some debug logs drop per policy when buffers fill.
- Audit events travel through a separate pipeline and remain preserved.
- Service metrics have better freshness than logs because they use a different exporter and storage path.

The team concludes aggregate ingestion availability does not reflect per-signal completeness. They add dashboards segmented by region/signal, alerts on queue occupancy and drop counts, rate-limit replay after recovery, and add sequenced canary logs to measure end-to-end freshness. After backend recovery, they reconcile sequences, confirm dropped logs were permissible losses, and verify zero gaps in the audit pipeline.

In ORR, the team provides pipeline diagrams, freshness/completeness SLIs, buffer sizing, dropped counters, query tests, query permissions, backend outage runbooks, and replay results. This evidence clarifies to reviewers which data is guaranteed versus sampled or droppable under specific conditions.

## 16. Evidence Required in the Operational Readiness Review

ORR must confirm telemetry supports incident detection and investigation within required timeframes.

| Evidence Group | Content | Review Question |
|---|---|---|
| Telemetry inventory | Key metrics/logs/traces, owners, sources, and use cases | Are signals sufficient for critical journeys? |
| Pipeline map | SDK, agent, collector, queue, ingest, processing, storage, and query | Which hops does data cross, and where can loss occur? |
| Freshness | Source-to-ingest, ingest-to-queryable, and end-to-end freshness | Does data arrive within required deadlines? |
| Completeness | Expected targets, heartbeats, canaries, drop/refused/parse errors | Can silent sources or missing data be detected? |
| Sampling/cardinality | Sampling policies, filtering, label policies, and overflows | Is it clear what data is dropped or sampled? |
| Buffer/recovery | Queue capacity, disk buffers, backpressure, retries, and replay | How long can a backend outage last before data loss? |
| Queryability | Saved queries, dashboards, trace/log correlation, and query latency | Can operators locate the right data fast enough? |
| Retention/security | Retention tiers, access policies, redaction, encryption, and audits | Is data retained and accessed per policy? |
| Resilience tests | Backend outages, collector restarts, replays, and end-to-end canaries | How does the pipeline recover and converge data? |
| Operations | Alerts, runbooks, owners, on-call, and fallback paths | Who handles observability platform degradation? |

Evidence should state environments, timestamps, pipeline versions, signal types, source scopes, queries, results, and limitations. A dashboard screenshot taken at review time does not prove data is always complete; provide historical freshness, drop rates, canaries, and test reports.

### Pre-Go-Live Review Questions

- Is critical telemetry for each journey identified with an owner?
- Are generation, ingestion, indexing, freshness, and query latency measured separately?
- Does an expected source inventory or heartbeat detect silent instances/collectors?
- Are sampling/filtering documented; are error/slow traces and audit events protected per policy?
- Are queues, buffers, retries, and backpressure bounded; is outage tolerance known?
- Do parsers/indexing/storage expose metrics for rejected, dropped, delayed, and failed records?
- Can operators query by service, version, region, time range, and correlation ID?
- Do common queries meet latency targets under elevated ingest and concurrency?
- Can metrics, logs, and traces be correlated without high cardinality or exposing sensitive data?
- Do retention, access permissions, redaction, and auditing meet requirements?
- Are independent monitoring, runbooks, and fallbacks ready when the observability backend fails?
- After outages, do replay and reconciliation detect gaps, duplicates, and late arrivals?

## 17. Common Mistakes

- **Ingest API success means data is queryable:** indexing and storage may still lag or fail.
- **Charts having lines means all instances are reporting:** a subset of sources may have gone silent.
- **Seeing no logs means no errors:** agents, parsers, or pipelines may be dropping data.
- **Using system-wide average freshness:** a critical region or signal may be severely delayed.
- **Sampling has no impact on investigations:** sampling can miss rare errors if policies fail to prioritize error/slow traces.
- **High cardinality only raises costs:** it can slow backends, reject series, and reduce completeness.
- **Bigger buffers are always better:** oversized buffers consume disk/memory and can trigger post-outage replay storms.
- **Infinite retries guarantee zero data loss:** retries can saturate queues and amplify load.
- **Query API returning results is sufficient:** results may lack fields, use wrong time ranges, or face permission restrictions.
- **One canary proves all pipelines:** a canary validates only the exact path it traverses.
- **Using the observability backend to monitor itself:** when the backend fails, alerts vanish too.
- **Long retention means fast queries:** cold tiers or archives carry different latency and retrieval procedures.

## 18. Pre-Go-Live Observability Verification Checklist

1. Are critical metrics, logs, traces, and audit signals inventoried with owners and use cases?
2. Is the path mapped from SDK/agent to collector, ingest, processing, storage, and query?
3. Are generation-to-ingestion, ingestion-to-queryable, freshness, and query latency measured separately?
4. Do freshness SLIs define denominators, windows, signals, and thresholds per use case?
5. Do expected target inventories, heartbeats, or canaries detect silent sources?
6. Are dropped, refused, retried, parse-error, indexing-delay, and storage-failure counts tracked?
7. Are sampling, filtering, redaction, and cardinality policies clear with known loss bounds?
8. Do buffers, disk queues, retries, backpressure, and replay have proper capacity/guardrails?
9. Can key dashboards and queries filter by service, version, region, time range, and correlation context?
10. Do p95/p99 query latencies meet targets under elevated ingest and concurrency?
11. Does trace/log/metric correlation work with consistent timestamps and semantic conventions?
12. Do retention, indexing tiers, access permissions, masking, and auditing comply with policy?
13. Have backend outages, collector restarts, buffer recoveries, and post-replay reconciliation been tested?
14. Are independent monitoring, runbooks, owners, and fallbacks ready for observability platform failures?
15. Do limits, exceptions, and residual risks have appropriate owners, due dates, and risk acceptors?

Verifying latency, completeness, and queryability tells teams whether telemetry can actually support incident detection and investigation under realistic conditions. When every pipeline hop is instrumented, missing data is detected, critical queries meet target response times, and recovery procedures are tested, ORR has clear evidence to evaluate observability operational readiness before go-live.
