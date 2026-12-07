# Switching Providers and Verifying Data Correlation After Migration

Migrating from one observability provider to another involves more than swapping an exporter endpoint. The system must preserve trace-to-log correlation, reconcile metrics under consistent service/environment identities, maintain Resource attributes, and retain data semantics throughout the transition. Checking only that the Collector sends requests successfully leaves teams exposed to broken trace context, altered metric temporality, unlinked logs, or dashboards and alerts querying the wrong schema in the new backend.

For Java/Spring Boot applications, OpenTelemetry creates a standardization layer across the SDK/Java Agent and OTLP that reduces reliance on vendor-proprietary APIs. Even so, every backend handles Resource, metric temporality, histograms, logs, sampling, retention, query languages, and correlation UIs differently. Plan the migration layer by layer, run controlled comparisons, and cut over only once destination data meets agreed criteria.

## Defining Migration Scope

Before changing configuration, inventory everything tied to the current provider:

- Java/Spring Boot applications, Java Agent/SDK versions, and OTLP endpoints.
- Collector agents/gateways, receivers, processors, connectors, and exporters.
- Traces, metrics, logs, and signal-specific pipelines.
- Resource attributes, instrumentation scopes, semantic conventions, and custom attributes.
- Sampling policies, tail sampling, log filtering, metric aggregations, and cardinality controls.
- Dashboards, alerts, SLOs, saved queries, recording rules, and reports.
- Data retention, archives/exports, tenants/projects, access permissions, and audits.
- Alert routing, notification integrations, incident runbooks, and service ownership.
- Links across traces, logs, metric exemplars, service maps, and profiles if present.

Not all historical data moves automatically. Some providers offer export/import APIs or support backfilling old data; others only ingest live telemetry. Clearly separate **continuity of new data** from **migration of historical data**. If history is not migrated, keep the legacy backend read-only for a defined period and give operators clear access instructions.

## Target Architecture and the Role of OTLP

A manageable architecture keeps applications sending OTLP to an organization-controlled Collector. The Collector then exports to the legacy backend, the new backend, or both during comparison. This bounds application-level changes and allows pipeline-by-pipeline migration.

```mermaid
flowchart TB
    A[Java / Spring Boot services] --> B[OTLP]
    B --> C[Collector gateway]
    C --> D[Processors and routing]
    D --> E[Legacy backend]
    D --> F[New backend]
    E --> G[Compare queries and dashboards]
    F --> G
```

Dual-write topology is temporary for the migration window. Once the new backend meets acceptance criteria, stop exporting to the legacy backend per plan and preserve historical access if required.

If applications currently use a vendor-specific exporter, transition incrementally to a supported OTLP/SDK or Java Agent exporter. Avoid changing agent versions, instrumentation, Collector topology, and backends simultaneously unless necessary; too many concurrent changes make regressions hard to isolate.

## Keeping Resource Attributes Stable

Resource describes the entity producing telemetry. It is the key for grouping data by service and correlating traces, metrics, and logs after switching backends. Define a minimal standard attribute set:

- `service.name`: stable service name; never substitute pod names.
- `service.namespace`: domain or team owning the service.
- `service.version`: running application version.
- `deployment.environment.name`: `dev`, `staging`, `production`, or agreed environment name.
- `cloud.region`, `cloud.provider`, or infrastructure metadata as needed.
- `k8s.namespace.name`, `k8s.pod.name`, and `host.name` when useful for diagnostics.
- `telemetry.sdk.name`, `telemetry.sdk.version`, and distribution metadata if emitted.

Keep keys and values semantically consistent across both backends. If the new backend expects different field names in its queries/UI, map at the ingest or query layer without discarding original Resource attributes. Avoid changing `service.name` in the same migration wave unless intentionally re-identifying a service; if changed, update dashboards, alerts, service maps, and ownership records.

Example Collector `resource` processor config adding environment when producers omit it:

```yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

Only inject values in the Collector when certain the source does not supply accurate values. If applications already attach distinct environments, do not overwrite every service with a single static value. Inspect resulting Resource data in both backends after transforms.

## Preserving Cross-Service Trace Correlation

Trace linking relies on Trace ID, Span ID, parent relationships, and context propagation. When switching backends, preserve these IDs intact; never mint new Trace IDs in the Collector or mutate IDs in transit.

Over HTTP, services typically propagate W3C Trace Context via `traceparent` and optionally `tracestate` when vendor state is needed. With the OpenTelemetry Java Agent/SDK, verify propagators are configured consistently and HTTP client/server instrumentations are active.

Critical checks:

- Trace ID matches across caller and callee services.
- Downstream server span's Parent Span ID points to the upstream client span matching the actual call graph.
- Span kind and status are not altered during export.
- Span links are retained if supported by the pipeline/backend.
- `tracestate` is not inadvertently stripped; evaluate vendor-specific state when leaving the legacy backend.
- Async executors, messaging, and reactive boundaries propagate context cleanly.

Never rely on vendor-specific trace IDs or deep-link URLs as canonical identifiers. Trace URLs almost always change across backends; retain the Trace ID and build new links in the target dashboards/backend.

## Correlating Logs with Traces

Logs correlate with traces when records retain matching `trace_id` and `span_id`. After migration, verify:

- Log records carry the same Trace ID as the corresponding trace.
- Span ID points to an existing span in the trace when span context is active.
- Severity, timestamp, body, and Resource attributes are not mismapped.
- Log timestamps and trace timestamps use compatible timezones/precisions.
- Queries or UIs in the new backend can open traces from log records or filter logs by Trace ID.

If the new backend does not automatically link from `trace_id`/`span_id`, configure derived fields, query links, or dashboard links. This is a backend presentation feature; never alter IDs in the underlying telemetry to fit a vendor URL scheme.

Example log carrying trace context in structured fields:

```json
{
  "timestamp": "2026-12-05T10:15:30.125Z",
  "severity": "ERROR",
  "body": "Inventory reservation failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service.name": "orders-api",
  "deployment.environment.name": "production"
}
```

This illustrates a structured shape, not a mandatory wire format for every backend. In OTLP, a log record's trace context resides in dedicated top-level fields rather than JSON attributes. Verify how exporters/parsers translate those fields and avoid creating two inconsistent trace ID sources.

## Correlating Metrics with Traces

Metrics generally omit Trace ID as a regular dimension because cardinality would explode. Some systems use exemplars to attach a sample measurement to a Trace ID/Span ID. When both SDK/Collector and backend support exemplars, verify:

- Exemplars are exported and retained by the backend.
- The Trace ID in the exemplar exists in the trace backend.
- Clicking from a metric point opens the corresponding trace or trace search.
- Sampling policies do not drop all traces referenced by exemplars.
- The new backend preserves exemplars after temporality/aggregation conversions.

Never add Trace ID as a standard metric label to substitute for exemplars. If the old and new backends differ in exemplar support, document the limitation in dashboards and retain raw OTLP data where feasible.

## Reconciling Metric Semantics

Metrics are prone to subtle discrepancies even when numbers look similar at first glance. Compare:

- Instrument types: counter, up/down counter, gauge, histogram.
- Units and descriptions.
- Temporality: cumulative vs. delta.
- Aggregations and histogram bucket boundaries.
- Start timestamp/reset behavior on cumulative streams.
- Resource attributes and metric attributes.
- Naming conventions and mappings between old and new metric names.
- Cardinality and how the backend handles label dimensions.

If the new backend converts histograms to native format or alters bucket layouts, p95/p99 percentiles can diverge for the exact same input measurements. Compare matching aggregation types and time windows; do not assume data loss solely because metric names or query syntax changed.

For counters, determine whether backend queries use `rate`/`increase` and how resets are handled. For delta temporality, verify whether exporters/backends convert or store deltas with accurate semantics. For histograms, check bucket boundaries, counts, sums, and quantile calculation methods.

## Preserving Log Semantics

Two backends may map severities or process bodies/attributes differently. Before cutover, compare:

- Severity text and severity number.
- Event timestamp and observed timestamp.
- Structured body vs. string body.
- Resource attributes vs. log attributes.
- Trace ID/Span ID and flags.
- Exception type, message, stack trace, and redaction.
- Parsers, multiline handling, and field extraction.
- Retention, index policies, and access controls.

Pay particular attention to logs with JSON bodies or nested attributes. The new backend may parse them into different field structures than the legacy backend. If dashboards/alerts depend on parsed fields, update queries and test with representative records.

## Dual-Write for Pre-Cutover Comparison

During a migration window, the Collector can ship the same telemetry to two backends. Illustrative example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  otlp/legacy:
    endpoint: legacy-otlp.example.internal:4317
    tls:
      ca_file: /etc/otelcol/certs/legacy-ca.crt
  otlp/target:
    endpoint: target-otlp.example.internal:4317
    tls:
      ca_file: /etc/otelcol/certs/target-ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
```

This example assumes the Collector distribution includes the corresponding `otlp` components and mounted CA certificates. Adjust endpoints, TLS, authentication, and exporter options for each backend. Dual-writing roughly doubles network traffic, Collector CPU, exporter queues, and ingestion costs when sending full traffic to both destinations; time-box it and monitor each exporter's errors individually.

Both exporters can succeed or fail independently. One backend may receive complete data while the other fills its queue. Never rely on one combined exporter metric to assume both targets are healthy; dashboards must separate `otlp/legacy` from `otlp/target`.

### Avoid Comparing Differently Sampled Datasets

If both backends receive telemetry from the same pipeline downstream of the same sampling processor, datasets will match closely prior to backend-specific processing. If each backend applies separate sampling, retention, or ingest filters, record counts will differ. Document policies at each stage to distinguish intentional filtering from delivery failures.

Do not place two independent samplers on separate dual-write branches when comparing trace sets. Place sampling before fan-out or enforce identical policies; otherwise, differences no longer isolate backend behavior.

## Reconciling Data with Canaries

A canary emits telemetry carrying stable markers to verify both backends. An effective canary should:

- Use a dedicated service name and environment or an easily queried marker attribute.
- Emit spans, logs, and metrics with known payloads/values.
- Generate a unique Trace ID per run and record timestamps.
- Include a downstream span or dependency call to test trace continuity.
- Emit a log record carrying the matching Trace ID/Span ID.
- Emit a metric exemplar if supported by the system.
- Be queried automatically in both the legacy and new backends.

Compare results across identical time windows, services, environments, and markers. Verify canary counts, ingest latency, Resource attributes, Trace IDs, span hierarchies, log correlations, and metric values. Canaries do not prove every production workload is compatible, yet they catch baseline pipeline breakage after any change.

## Reconciling Volume and Data Quality

Do not compare total record counts alone. For each signal, compare across these dimensions:

| Signal | Volume Checks | Quality / Correlation Checks |
| --- | --- | --- |
| Traces | Spans received/exported, sampled traces, queryable traces. | Trace ID, parent-child, links, status, events, and Resource. |
| Metrics | Data points, series count, scrape/export gaps. | Types, units, temporality, histogram buckets, Resource, and exemplars. |
| Logs | Records by severity, ingest rate, and rejected records. | Timestamps, body, severity, Resource, `trace_id`/`span_id`, and parsed fields. |

Counts between two backends can diverge due to batching, retries, duplicate delivery, sampling, retention, indexing lag, or backend counting methods. Pick a comparison window long enough to smooth ingest lag and define tolerances beforehand. For tighter reconciliation, use deterministic canaries queried by marker rather than relying purely on production volume totals.

## Migrating Dashboards, Alerts, and SLOs

A new backend often introduces its own query language, metric naming, label model, and alert semantics. Before cutover:

- Migrate dashboards by user group and use case.
- Verify queries return equivalent meaning, not just matching display titles.
- Migrate alert rules, thresholds, evaluation windows, and no-data behaviors.
- Verify notification routing, escalation, silences, and maintenance windows.
- Confirm SLIs/SLOs compute over the same windows and populations.
- Wire links from logs to traces, from metric exemplars to traces, and service maps where supported.
- Document non-equivalent features between the two backends.

New alerts should run in shadow mode or notify a test channel during reconciliation. Avoid running two active production alert systems for the same rule without duplicate-notification controls. At cutover, transfer ownership clearly and confirm escalation paths.

## Data Retention and History After Migration

Differing retention policies can make users think data was lost after cutover. Verify:

- Retention per signal and storage tier (hot/warm/archive).
- Metric downsampling or rollup policies.
- Index lifecycles and log archives.
- Trace sampling/retention and search window limits.
- Export/import feasibility for historical data.
- Read-only access to the legacy backend during transition.
- Contract termination or old tenant deletion dates.

If history is not migrated, publish the start date of data in the new backend and where to look up older records. Do not decommission the legacy backend immediately after cutover if it is still needed for incident investigations, audits, or retention compliance. Migrating historical traces/logs can be expensive given high volumes; base the decision on query needs and retention policies.

## Security and Access Controls

Switching providers is the right time to review data residency, regions, encryption, identity, access controls, and secret management. Verify:

- OTLP exporters enforce TLS and verify certificates/hostnames.
- New API tokens/credentials live in Secrets/secret managers, never committed to repositories.
- Telemetry write permissions are separated from dashboard read and tenant admin roles.
- RBAC in the new backend upholds least privilege.
- PII/secret redaction and attribute filtering are equivalent or stricter.
- Regions, retention, and data processing comply with organizational requirements.
- Legacy backend credentials are revoked once no longer needed.

Do not ship sensitive profiles, logs, or trace payloads to the new backend before verifying data processing agreements and access policies. During dual-write, data is replicated to two providers; assess exposure scope and retention in both places.

## Phased Cutover Plan

A practical rollout can follow these phases:

### Phase 1: Discovery and Baseline

- Inventory services, signals, pipelines, dashboards, alerts, and retention.
- Capture baseline volumes, freshness, drops/refusals, and query latencies.
- Select canary services and sample traces/logs/metrics.
- Define goals, tolerances, and rollback triggers.

### Phase 2: Compatibility Verification

- Verify OTLP protocols, Resource attributes, and semantic conventions.
- Verify metric temporality, histograms, log mappings, and trace context.
- Validate Collector configs and exporter authentication/TLS.
- Verify backend queries, retention, RBAC, and data residency regions.

### Phase 3: Limited Dual-Write

- Enable exporting to the new backend for canary services or a small workload slice.
- Compare accepted/refused, sent/failed, queues, and ingest freshness.
- Check cross-signal correlation and shadow dashboards/alerts.
- Monitor extra CPU, memory, network, and cost overhead.

### Phase 4: Expansion and Cutover

- Expand across service groups once canary criteria pass.
- Transition dashboards, alerts, and runbooks per owner group.
- Switch primary endpoints/exporters to the new backend.
- Monitor errors, missing data, queries, and notifications closely during the cutover window.
- Keep the legacy backend read-only or dual-written during the agreed transition window.

### Phase 5: Migration Closure

- Confirm all services and pipelines have transitioned.
- Reconcile historical access and retention.
- Revoke old credentials and shut down obsolete exporters and infrastructure.
- Archive the compatibility matrix, config revisions, decisions, and known limitations.
- End dual-write to eliminate duplicate costs.

## Rollback Criteria

Define rollback triggers before starting. Conditions that may require halting cutover include:

- Exporter failure rates or queue saturation exceeding set thresholds.
- Canaries failing to appear in the new backend within the target latency window.
- Broken trace context or logs failing to link to traces.
- Incorrect metric SLI/SLO semantics, missing data, or non-firing alerts.
- New backend failing to sustain ingest throughput, query latency, or retention.
- Credential/TLS/RBAC or data residency violations.
- Dual-write or ingestion costs exceeding budget.

Rollback should restore old exporters/endpoints, dashboard/alert configs, and routing to their pre-cutover state. Retain data already shipped to the new backend per policy; do not purge immediately as it may aid investigation. After rollback, confirm canaries in the legacy backend and document root causes to refine the plan.

## Post-Migration Data Correlation Checklist

**Traces**

- Trace ID and Span ID preserved intact.
- Parent-child relationships and links remain accurate.
- W3C `traceparent` propagation works across services.
- Statuses, events, attributes, and Resource preserved.
- Sampling policies and trace completeness compared.

**Metrics**

- Metric types, units, temporality, and aggregations are compatible.
- Histogram buckets/count/sum and percentile queries reconciled.
- Resource/attributes are not altered or lost.
- Exemplars retained and linked to traces where supported.
- Cardinality and series counts remain within budget.

**Logs**

- Timestamps, severity, body, and structured attributes preserved.
- `trace_id`/`span_id` resolve to the right traces/spans.
- Parsers, exception fields, and redaction are equivalent.
- Log-to-trace query links work.
- Priority logs and audit retention verified.

**Backend and Operations**

- End-to-end canaries appear at the destination within target latency.
- Dashboards, alerts, SLOs, and notifications migrated and tested.
- Retention and historical access clearly communicated.
- TLS, credentials, RBAC, and data regions verified.
- Exporter queues, failures, ingest latency, and costs monitored.
- Rollback triggers and accountable owners defined.

## Common Mistakes When Switching Providers

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Changing only the exporter endpoint | Data arrives at backend, but dashboards, alerts, and correlation fail. | Migrate schema mappings, queries, alerts, and cross-signal links as well. |
| Renaming `service.name` during cutover | Service history splits into two groups. | Preserve Resource identity or maintain a transitional mapping. |
| Ignoring metric temporality | Counters/rates miscalculate or histograms diverge. | Reconcile temporality, aggregations, and bucket boundaries. |
| New backend fails to parse trace IDs in logs | Unable to jump from logs to traces. | Configure derived fields/query links and test with canaries. |
| Indefinite dual-write | Rising costs, fragmented data, and duplicate alerts. | Set deadlines, owners, and exit criteria for dual-write. |
| Comparing volumes across different sampling rules | False conclusion that the backend drops data. | Align sampling upstream of fan-out and document policies. |
| Deleting legacy backend immediately after cutover | Loss of historical lookup paths. | Keep read-only per retention and incident policies. |
| Lacking rollback triggers | Migration incidents drag on with unclear stop criteria. | Set quantitative thresholds and owners before cutover. |

## Migration Completion Principles

- Applications continue emitting OTLP per tested contracts.
- Resource identity and trace context remain preserved across services.
- Traces, metrics, and logs are reconciled via canaries and real queries.
- Metric semantics, log fields, and correlations are verified in the new backend.
- Dashboards, alerts, SLOs, retention, and access policies are transitioned.
- Dual-write runs only for a bounded window with a firm end date.
- Legacy backends are retained or retired per explicit history/retention decisions.
- Rollback procedures and runbooks are in place for operational owners.

A provider switch is only complete when new data is not just ingested, but retains the semantics and correlations required for operations. Use OTLP and Resource conventions as a stable contract layer, verify trace context across services, reconcile metrics by temporality/aggregation, keep log links via Trace ID/Span ID, and validate dashboards/alerts at the target backend. Dual-write, canaries, and rollback triggers enable phased migration, while history, credentials, and retention must be settled cleanly before retiring the legacy provider.