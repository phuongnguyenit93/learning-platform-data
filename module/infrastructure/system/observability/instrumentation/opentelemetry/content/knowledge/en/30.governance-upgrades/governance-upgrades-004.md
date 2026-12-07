# Monitoring the Stability of Signals, Instrumentation, and Collector Components

An OpenTelemetry platform is only reliable when all three layers operate steadily together: applications emit semantically accurate traces, metrics, and logs; instrumentation in Java/Spring Boot maintains consistent configuration and context; and the Collector receives, processes, and forwards data to backends. A Collector returning a healthy status on its health check is not enough to conclude the entire observability system is working. Signal quality, instrumentation coverage, and the health of individual Collector components must be monitored continuously.

This is the problem of **observability of the observability system itself**. Operations teams need to know which services are not emitting telemetry, which Java Agent version is running, which pipeline is dropping data, which exporter is backed up, and whether a recent change degraded signal quality. This visibility enables detecting degradation before users or application teams notice empty dashboards or broken traces.

## Three Layers to Monitor

| Layer | Questions to answer | Monitoring signals |
|---|---|---|
| Signals | Are traces, metrics, and logs reaching the backend completely, accurately, and on time? | Accepted/refused, sent/failed, volume, freshness, canaries, gaps, and query quality. |
| Instrumentation | Are services using the right SDK/Java Agent, sampler, propagator, and semantic conventions? | Service coverage, versions, startup diagnostics, SDK queues/drops, context continuity, and schema drift. |
| Collector | Are receivers, processors, exporters, connectors, and extensions operating as configured with adequate resources? | Process health, component errors, pipeline throughput, queues, memory, CPU, restarts, and config validity. |

The three layers are interdependent. If the Java Agent is not loaded, the Collector may remain healthy while receiving zero spans. If the Collector receives telemetry while its exporter fails, the application continues serving requests normally while the backend misses data. If backend ingestion succeeds with wrong Resource attributes, data exists but cannot be grouped under the right service or environment.

## Building a Pipeline Map and Service Inventory

Before setting alerts, you need to know which signals each service sends, through which Collector, and to which backend. A minimal pipeline map should capture:

- Service name, namespace, environment, and owner.
- Language/runtime and instrumentation approach: Java Agent, SDK, or bridge.
- Versions of the Java Agent, SDK, Spring Boot, and key instrumentation libraries.
- OTLP endpoint and protocol used by the application.
- Receiving Collector agent/gateway.
- Traces, metrics, and logs pipelines along with processors/connectors used.
- Target exporter/backend, tenant, or project.
- Sampling, filtering, retention, and data priority policies.

Cross-check the inventory against data actually observed by the backend. Deployment lists show which services are expected to exist; telemetry shows which services are actually emitting data. Comparing the two identifies uninstrumented services, misconfigured endpoints, or inconsistent Resource attributes.

### Resource Attributes Supporting Inventory

For Java/Spring Boot, standardize at least these Resource attributes:

- `service.name`: stable service name; never use pod name as the service name.
- `service.namespace`: team or domain owning the service.
- `service.version`: deployed application version.
- `deployment.environment.name`: environment such as dev, staging, or production.
- `telemetry.sdk.name` and `telemetry.sdk.version`: SDK generating telemetry.
- `telemetry.distro.name` and `telemetry.distro.version`: distribution, if applicable.
- `host.name`, `k8s.namespace.name`, `k8s.pod.name`: runtime/node information when appropriate.

Keys and semantics must match your active Semantic Conventions version. Do not put pod UID, request ID, or user ID into inventory metric labels if doing so creates high cardinality. Instance-identifying values can remain in Resource or appropriate query metadata depending on the backend.

## Monitoring Trace Quality

Traces must be evaluated for both volume and structural integrity. A trace may appear while missing its root span, client spans, or async segments due to inconsistent propagation/sampling.

Operational indicators to track:

- Spans accepted by receivers and successfully sent by exporters.
- Spans rejected or dropped at the SDK, Collector processors, and exporter queues.
- Proportion of traces containing server spans for critical endpoints.
- Proportion of error/slow traces retaining full spans per sampling policy.
- Proportion of traces with valid parent/child relationships or links across cross-service flows.
- Latency from request timestamp until the trace becomes queryable in the backend.
- Proportion of spans missing mandatory Resource attributes.

Do not compare total spans at the receiver directly with total spans at the backend when sampling, filtering, tail sampling, or fan-out is active. Document the expected policy and compare at appropriate boundaries. For example, if a head sampler keeps 10% of traces, the span volume arriving at the Collector is lower than the spans created; this is intentional behavior, not an abnormal drop.

### Checking Trace Completeness

Select critical business flows, such as HTTP request → service A → service B → database. Generate a canary or synthetic request with a non-sensitive marker, then confirm:

1. The first service's server span appears.
2. Client spans represent dependency calls.
3. Downstream services create server spans with the same Trace ID.
4. Context is preserved across executor/message boundaries if the flow is async.
5. Error status/events appear accurately when the canary triggers a test failure.
6. The trace is queryable in the backend within the target latency window.

Do not require every trace to contain an identical span count; sampling, cache hits, and varying code paths produce different structures. Define invariants for each critical flow and verify those conditions.

## Monitoring Metric Quality

Metrics support SLIs/SLOs, alerting, and saturation analysis. Issues to watch include missing datapoints, slow scrape/export, cardinality growth, changed metric names/types, and missing Resource attributes.

Track:

- Data points accepted/rejected by receivers and sent/failed by exporters.
- Latency from collection to queryability.
- Data gaps on critical SLI/SLO metrics.
- Number of active series and rate of cardinality growth.
- Proportion of metrics missing `service.name`, environment, or version.
- Changes in metric type, unit, temporality, or aggregation.
- Scrape errors when using the Prometheus receiver or a separate scrape pipeline.

Metrics may use cumulative or delta temporality. When checking continuity, understand the semantics of the instrument and backend. A cumulative counter can continue incrementing after a missed collection if the process retains state; a delta metric lost during an export cannot be reconstructed. Do not apply a single gap-detection formula across all metric types.

For metrics backing SLOs, configure alerts for missing data and SLI computability. If a source metric disappears, an alert based solely on that metric may fail to fire; an independent signal is needed to report telemetry loss.

## Monitoring Log Quality

Logs should be monitored by severity and trace correlation. Total volume can spike during an incident, or drop abnormally when logger levels or appenders change.

Useful checks:

- Log records received, sent, rejected, and dropped.
- Distribution of DEBUG/INFO/WARN/ERROR by service.
- Proportion of ERROR logs carrying `trace_id`/`span_id` when emitted within a request context.
- Proportion of log records carrying standard Resource attributes.
- Log body size, attribute count, and fields at risk of containing PII/secrets.
- Backend ingest latency, rejected records, quotas, and retention.

Do not alert solely on total log volume dropping if a service naturally experiences lower traffic. Combine with request rate, synthetic canaries, or a periodic heartbeat event to distinguish low activity from appender/exporter failure. For security/audit logs, monitor a dedicated pipeline and reconcile against the source of truth if strict retention requirements apply.

## Monitoring Instrumentation in Java/Spring Boot

Instrumentation can degrade while the application continues running normally. Changes such as updating the Java Agent, upgrading Spring Boot, swapping HTTP clients, changing the logging backend, or accidentally instantiating two SDK providers can cause telemetry to disappear, duplicate, or lose context.

Points to monitor:

- Whether the Java Agent is loaded into the right JVM at the expected version.
- Whether startup logs contain warnings about incompatible instrumentation modules or failed exporter initialization.
- Whether `OTEL_SERVICE_NAME`, Resource attributes, samplers, propagators, and OTLP endpoints match the environment.
- Whether SDK exporters experience full queues, timeouts, retry exhaustion, or shutdown flush failures.
- Whether Spring MVC/WebFlux, HTTP clients, JDBC, messaging, and executors have corresponding instrumentation active.
- Whether manual instrumentation creates and ends spans on both success and failure paths.
- Whether trace context propagates across threads, async callbacks, and messaging boundaries.
- Whether two instrumentations emit spans for the same operation, causing duplicate spans.

### Tracking Instrumentation Versions and Coverage

Build dashboards broken down by `service.name`, `service.version`, `telemetry.sdk.version`, and relevant distribution details. Know:

- How many production services emitted telemetry within the latest window.
- How many services run an approved Java Agent/SDK version.
- How many services lack required Resource attributes.
- How many services missed canary traces/logs/metrics within the expected interval.
- How many services emit telemetry from multiple versions simultaneously during rollouts.

Do not rely solely on `telemetry.sdk.version` to identify the Java Agent version; distributions and agents may expose dedicated attributes. Use deployment metadata as the source of truth for deployed versions, then reconcile against observed telemetry.

### Detecting Disabled or Non-Recording Instrumentation

An application can serve requests normally while emitting zero spans because:

- The Java Agent was omitted from the JVM startup command.
- The SDK was not initialized or the application uses `OpenTelemetry.noop()`.
- The sampler unexpectedly drops all traces.
- The exporter endpoint/protocol is misconfigured.
- Spans are never ended and thus never exported.
- Code executes on threads/async boundaries without context.
- The instrumentation module does not support the framework/client version in use.

Scheduled canary requests combined with backend span-marker checks catch regressions earlier than waiting for users to report empty traces. For each critical service, define canary expectations aligned with traffic and sampling policy.

## Monitoring Collector Process Health

The Collector is a production workload and must be monitored like any other service. At minimum, track:

- CPU, memory/RSS, runtime heap, and garbage collection where applicable.
- Process uptime, restart count, `OOMKilled`, and exit reasons.
- Receiver accepted/refused by signal.
- Processor dropped/refused by component and signal where metrics exist.
- Exporter sent/failed, retries, and export latency.
- Exporter queue size/capacity and enqueue failures.
- Persistent queue disk usage, I/O latency, and storage errors.
- Pipeline/replica counts and load distribution across instances.

Internal metric names can change across Collector versions/distributions and feature gates. Verify actual exposed metrics on the running binary before building dashboards. Never hard-code a metric name simply because it appeared in documentation for another version.

Example PromQL queries when Collector internal metrics are exposed with common names:

```promql
# Ratio of receiver refused spans over total spans processed by receiver in 5m
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  + sum(rate(otelcol_receiver_refused_spans[5m])),
  1
)

# Ratio of exporter send failures over total sent or failed spans
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  + sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1
)

# Queue utilization as a ratio of capacity
max by (exporter) (
  otelcol_exporter_queue_size
  / clamp_min(otelcol_exporter_queue_capacity, 1)
)
```

These expressions are starting templates; verify metric names, labels, and semantics on your actual Collector version. For queues, filter by exporter/instance when pinpointing a specific replica or backend. Do not sum counters from multiple instances and divide by a single capacity.

## Monitoring Each Collector Component Type

### Receiver

Receivers are the ingestion entry point. Monitor accepted/refused across traces, metrics, logs, and protocols. If `accepted` stops increasing, inspect clients, endpoints, networking, TLS/authentication, and pipeline wiring. If `refused` rises, check memory pressure, rate limits, payloads, or receiver errors.

### Processor

Processors filter, transform, sample, enrich, batch, or limit memory. Monitor dropped/refused counts, latency, and queue/state metrics if supported. When data vanishes, verify the processor is declared in the right pipeline, in the right order, and with the right conditions. Pay special attention to tail sampling decisions, late spans, memory usage, and cardinality.

### Exporter

Exporters send data to backends. Monitor sent/failed, queue size/capacity, enqueue failures, retries, and backend responses. Distinguish transient errors like timeouts/429/503 from configuration errors like wrong endpoints or credentials. Continuously growing queues indicate export throughput cannot keep up with ingest.

### Connector

Connectors link source and destination pipelines or convert signals. Verify the connector is referenced as an exporter in the source pipeline and as a receiver in the destination pipeline. Monitor throughput in both pipelines and confirm input/output signals. With `spanmetrics` or `servicegraph`, track cardinality and memory/state because connectors generate metrics from traces.

### Extension

Extensions support capabilities such as health checks, authentication, file storage, or profiling. Confirm extensions are enabled in `service.extensions`, administrative endpoints are not inadvertently exposed, and storage/authentication operate properly. A healthy health extension does not prove exporters/backends are healthy.

## Collector Operational Signal Matrix

| Component | Healthy signs | Degradation signs | Investigation actions |
|---|---|---|---|
| Receiver | Accepted grows with expected load; refused is low. | Accepted is 0 or refused spikes. | Endpoints, protocol, auth, networking, and pipeline wiring. |
| Processor | Drops match expected policy; latency and memory stable. | Unexpected drops, growing state, CPU/memory spikes. | Filter/sampling conditions, ordering, and component config. |
| Exporter | Sent increases, failures low, queue drains. | Growing queue, sustained retry/send failures. | Backend latency, rate limits, credentials, consumers, and queues. |
| Connector | Data reaches destination pipeline in right signal. | Destination pipeline empty or sharp cardinality rise. | Component ID, source/destination signals, and dimensions. |
| Extension | Storage/auth/health operate as intended. | Storage errors, auth failures, or over-exposed endpoints. | Mounts/permissions, credentials, bind addresses, and network policy. |
| Process | CPU/memory/restarts within baseline. | OOMKilled, restart loops, heavy GC, or high saturation. | Sizing, memory limiter, queues, stateful processors, and load. |

## Designing SLIs/SLOs for Telemetry Pipelines

A single SLO does not need to cover all telemetry. Choose SLIs per purpose and signal. Examples:

| SLI | Formula/Definition | Notes |
|---|---|---|
| Receiver acceptance | Accepted / (Accepted + Refused) in window. | Measured at receiver; does not prove backend ingest. |
| Export success | Sent / (Sent + Send failed) in window. | Requires understanding retry and partial-success semantics. |
| Telemetry freshness | Time from canary emit to queryability. | Measured end-to-end with a canary marker. |
| Service instrumentation coverage | Services emitting valid telemetry / services expected to emit. | Requires an independent service inventory. |
| Trace completeness | Canary traces satisfying span/relationship invariants / total canary traces. | Do not require fixed span counts if code paths differ. |
| Metric continuity | Missing collection/export intervals for SLI/SLO metrics. | Depends on temporality and collection intervals. |
| Log delivery | High-priority records ingested by backend / records generated per canary/reference source. | Distinguish intentional filtering from unintended drops. |

Hop-by-hop acceptance/success ratios are local SLIs. Measuring end-to-end delivery requires canaries or source-to-destination reconciliation. Do not mechanically multiply local ratios together if counters have different semantics or intermediate sampling/aggregation occurs.

### Setting Targets and Measurement Windows

Targets depend on service criticality, signal type, and backend cost. For instance, a system may require canary traces of a payment flow to be queryable within one minute, whereas debug logs may allow policy-based filtering. Specific thresholds should be agreed upon with owners and validated under real load.

Use windows long enough to avoid alerting on brief bursts yet short enough to detect outages before burning the error budget. Combine ratio alerts with absolute counts and data freshness; a low-traffic service can trigger extreme error ratios from a single record.

## Canaries and Synthetic Telemetry

Canaries test the end-to-end path independently of health checks. A canary periodically emits a span, metric, or log marker through the exact same SDK/Collector/backend configuration used by real workloads.

Good canary design requires:

- Fixed markers containing no PII or secrets.
- Dedicated service/environment or easily filterable attributes.
- Frequency high enough to catch outages without generating significant volume.
- Automated backend queries over explicit time windows.
- Alerts when markers disappear or freshness breaches thresholds.
- Coverage across traces, metrics, and logs if all three signals are critical.

Canaries do not replace inspecting real workload data. They prove a representative flow works; specific instrumentation modules or particular routes can still break. Combine canaries with inventory coverage and telemetry self-metrics.

## Tracking Configuration and Version Changes

Stability often degrades right after a change: upgrading the Java Agent, changing Spring Boot, swapping Collector distributions, adding a processor, altering endpoints, or modifying sampling policies. Every change needs a version, owner, timestamp, rollout scope, and rollback method.

Track:

- Collector version/distribution and image digest.
- Java Agent/SDK version per service.
- Deployed config revision or Git commit.
- Enabled component list, feature gates, and extensions.
- Changes to samplers, propagators, Resource attributes, and semantic conventions.
- Changes to backend endpoints, TLS/authentication, and queues/storage.
- Updated instance count vs. total expected instances.

Never store secrets or credential contents inside config revision metadata. Store only non-sensitive hashes/commit IDs and version metadata.

## Staged Upgrades

Avoid upgrading the entire Java Agent/SDK and Collector fleet simultaneously if you need clear attribution when signal quality drops. A safe procedure:

1. Review release notes and compatibility matrices for the Java Agent, SDK, Collector distribution, and backend exporter.
2. Check changes in APIs, semantic conventions, default samplers, protocols, and feature gates.
3. Validate Collector configs with the exact target binary/version.
4. Run integration tests for traces, metrics, logs, propagation, events, and exceptions.
5. Deploy a Collector canary or a small service cohort.
6. Compare accepted/refused, sent/failed, queues, resource usage, and canary freshness against the baseline.
7. Expand rollout in cohorts if no regressions appear.
8. Halt rollout and rollback if SLIs breach thresholds or semantics break.
9. Confirm all replicas reach the target version and update the inventory.

When changing semantic conventions, you may need a transition period where dashboards/queries understand both old and new keys. Avoid renaming key Resource attributes at the same time as upgrading exporters without a compatibility plan.

## Detecting Drift and Configuration Skew

Drift occurs when instances of the same service or Collector diverge from expected configurations/versions. For example, some pods sample at 10% while others sample at 100%; one gateway replica enforces receiver TLS while another does not; or a service still sends to an old endpoint.

Detect drift by:

- Comparing deployment/config revisions against telemetry metadata.
- Grouping by `service.version`, SDK/distro version, and environment.
- Tracking instances not yet updated after a rollout.
- Inspecting resolved endpoints and protocols in configs without logging secrets.
- Comparing pipeline/component inventories across replicas.
- Alerting when the same service name reports multiple versions outside allowed rollout windows.

Some differences are intentional, such as canary versions or rolling updates. Annotate rollout windows and expected version sets to avoid false alerts.

## Runbook When Signal Stability Degrades

When dashboards show telemetry dropping or missing:

1. Identify the signal, service, environment, Collector instance, and start time.
2. Check canary freshness and inventory coverage.
3. Verify whether the application actually has requests/traffic; avoid mistaking low traffic for an instrumentation failure.
4. Check Java Agent/SDK versions, startup logs, samplers, and exporter queues/drops.
5. Check receiver accepted/refused metrics at the Collector.
6. Check processor drops/filtering/sampling and component errors.
7. Check exporter queues, retries, sent/failed counters, and backend responses.
8. Check backend ingest, tenant, indexing, retention, and queries.
9. Correlate with recent config revisions and deployments.
10. Remediate at the affected hop, then confirm canaries and SLIs return to baseline.

Do not mass-restart Collectors or Java services before capturing counters, logs, and config revisions. Restarting can wipe in-memory queues or tail sampling state, destroying evidence of the root cause.

## Common Mistakes When Monitoring the Observability System

| Mistake | Consequence | Fix |
|---|---|---|
| Monitoring only health endpoints | Misses receiver/exporter or backend failures. | Add self-metrics and end-to-end canaries. |
| Lacking a service inventory | Cannot tell which services ought to emit telemetry. | Reconcile deployment inventory against actual telemetry. |
| Comparing counters with mismatched semantics | False drop alerts due to sampling, batching, or aggregation. | Define clear boundaries and semantics for each SLI. |
| Monitoring only total volume | Fails to notice a specific signal/service disappearing. | Break down by signal, service, environment, and pipeline. |
| Not tracking versions | Regressions after upgrades are hard to trace. | Surface versions/config revisions on dashboards and rollouts. |
| Alerting on absolute log volume | False positives when traffic fluctuates. | Normalize against request rate and severity. |
| Ignoring trace completeness | Traces exist but miss spans/context. | Use canaries and invariants for critical flows. |
| Restarting as a cure-all | Destroys queues/state and hides root causes. | Collect evidence, diagnose hop by hop, and perform controlled restarts. |

## Periodic Operations Checklist

- Service and pipeline inventories stay updated against actual deployments.
- Traces, metrics, and logs have dashboards for accepted/refused/sent/failed/freshness.
- End-to-end canaries run and alert when data disappears.
- Trace completeness is verified for critical business flows.
- SLI/SLO metrics maintain continuity and stay within cardinality budgets.
- Logs are monitored by severity and audit/security policies.
- Java Agent/SDK versions and Resource attributes are inventoried.
- Collector receivers, processors, exporters, connectors, and extensions have appropriate status/metrics.
- CPU, memory, queues, disk, restarts, and OOMs are monitored.
- Config revisions, image digests, and rollout statuses are recorded.
- Upgrades are canary-tested, baseline-compared, and have rollback plans.
- Runbooks define diagnostic order from JVM to backend.

Monitoring the stability of signals, instrumentation, and Collector components tells operations teams whether data is being generated, received, processed, and queried accurately. Combine service inventories, Resource/version metadata, Collector internal telemetry, Java instrumentation checks, and end-to-end canaries. Define SLIs per signal, distinguish intentional sampling from unintended drops, detect post-change drift, and upgrade in stages. During incidents, trace hop by hop from the JVM to the backend to pinpoint the exact degradation point and recover without losing queued data or in-flight state.
