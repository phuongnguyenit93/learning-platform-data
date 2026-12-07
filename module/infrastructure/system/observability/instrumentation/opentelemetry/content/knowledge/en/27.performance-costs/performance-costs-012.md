# Data Budgets and Controlled Detail Reduction Criteria

OpenTelemetry can collect extensive traces, metrics, and logs, yet the ability to collect data does not mean all data must be kept at the same granularity and duration. If every service sends all spans, debug logs, metric dimensions, and events to the backend for long retention periods, ingest, network, storage, indexing, and query costs scale with traffic. Conversely, unplanned data reduction can drop rare error traces, obscure brief incidents, or leave operations without sufficient evidence to analyze failures.

A telemetry budget is an agreed set of limits and targets for data volume, cost, and observability quality across a service, environment, or system. The budget should specify which data is high-value, which can be sampled/aggregated, which needs only short-term retention, and what conditions permit lowering detail. Decisions must rest on operational goals, risk, and empirical metrics—not merely a desire to shrink bytes.

This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Performance and Costs chapter. It guides budgeting by signal and service, estimating ingest/storage, setting detail-reduction criteria, selecting sampling/aggregation/retention, allocating budgets by criticality, and measuring impacts on diagnostic capability.

## 1. What Is a Telemetry Budget?

A telemetry budget describes the amount of data a system agrees to generate, transmit, store, and query over a time window, along with the minimum observability quality that must be preserved.

A budget may include:
- Daily ingested bytes across traces, metrics, and logs.
- Spans/second and retained trace ratio.
- Log records/second and proportions by severity.
- Active metric series and data points per minute.
- Retention per data type.
- Storage, indexing, query, or export costs.
- Error detection and incident investigation targets.
- CPU, heap, network, and disk allocations reserved for telemetry.

A budget is not just a dollar figure. A system can have low backend costs while burning excessive application CPU or losing necessary evidence. Conversely, high telemetry volume may be justified for payment systems or critical transaction processing.

### 1.1 Distinguishing Budget, Quota, and Limit

| Concept | Meaning | Example |
|---|---|---|
| Budget | Agreed cost/quality target | Max 80 GB ingest/day for production |
| Quota | Cap enforced by the backend or platform | Tenant capped at 5,000 spans/s ingest |
| Limit | Technical boundary of a component | SDK max 64 attributes/span |
| SLO | Service quality objective | 99.9% successful requests |
| Retention | Duration data is retained | Debug logs 3 days, traces 14 days |

Quotas/limits may reject or drop data when exceeded. Budgets guide proactive design before hitting hard limits. SLOs help identify which data must be retained to measure service quality.

### 1.2 Budgets Must Protect Observability Goals

Each telemetry type should tie back to an operational question:
- Metrics: is the system getting slower or erroring more?
- Traces: which service or dependency slowed down a specific request?
- Logs: what event explains an error or abnormal state?
- Exemplars: which sample trace illustrates a latency/error measurement?
- Resource metadata: which service, version, environment, and instance produced the data?

If a field or signal answers no question, evaluate whether to collect it at all. If a piece of data is rare yet vital during an incident, do not drop it simply because its average volume is small.

## 2. Start from Operational Goals and Risk

Before setting budget figures, classify services by role and failure impact.

Example:

| Service group | Operational risk | Telemetry priority |
|---|---|---|
| Authentication / identity | Login outage, unauthorized access | Error traces, sanitized security-relevant logs, latency metrics |
| Payment / order | Failed or duplicate transactions | Error/slow traces, outcome metrics, audit events per policy |
| Search / recommendation | Degraded quality, rising latency | Latency/throughput metrics, sampled traces |
| Background worker | Queue backlog, retries, stuck jobs | Queue metrics, failure logs, traces for failed jobs |
| Health / internal probe | High volume with low diagnostic value | Aggregate metrics, controlled sampling/dropping |

Do not apply the same sampling ratio or retention across every service. Payment endpoints and health-check endpoints differ in observability value; production and development environments also have distinct needs.

### 2.1 Identify Questions That Must Be Answered

A practical approach is listing questions before selecting data:

- Can an error rate increase be detected within 5 minutes?
- Can p95/p99 latency breaching an SLO be spotted?
- Can a slow dependency be identified?
- Are traces of rare failing requests preserved?
- Can a job with repeated retries be investigated?
- Can application errors be distinguished from downstream errors?
- Can rollouts be tracked by service version?

Map each question to the required metric, trace, or log. Avoid collecting identical information across multiple signals without a clear reason.

### 2.2 Classify Data by Diagnostic Value

| Value tier | Examples | Suggested policy |
|---|---|---|
| Critical | Error spans, sanitized security events, payment failures | Retain at high rate or 100% per policy |
| High | Slow traces, dependency errors, warning logs | Conditional sampling, moderate retention |
| Standard | Normal successful requests, service metrics | Sample/aggregate per target |
| Low | Repetitive health checks, unused debug details | Drop or keep short retention |
| Temporary | Debug data during incident investigation | Time-boxed activation with owner and auto-expiry |

Value tiers must be reviewed per service. A debug log may be Low during steady state yet become High during an approved investigation window.

## 3. Build an Inventory and Baseline

You cannot budget accurately without knowing how much telemetry is currently produced.

Collect baselines by service, environment, and signal:
- Request rate and span rate.
- Average spans per request.
- Trace sampling ratio.
- Log volume by severity.
- Active metric series and cardinality.
- Daily ingested bytes.
- Stored bytes post-compression/indexing.
- Retention and replication factors.
- Collector CPU/memory/network/queues.
- Backend ingest rejections and query latency.

Example baseline table:

| Service | Signal | Current volume | Retention | Review notes |
|---|---|---:|---:|---|
| orders-api | Traces | 12 GB/day | 14 days | Many similar successful traces |
| orders-api | Logs | 8 GB/day | 7 days | Repetitive INFO logs |
| orders-api | Metrics | 2 GB/day | 30 days | Some dimensions change continuously |
| inventory-api | Traces | 5 GB/day | 14 days | Dependency spans are useful |
| worker-jobs | Logs | 6 GB/day | 14 days | Detailed retry logs |

These numbers are illustrative only. Actual baselines must be measured from the SDK, Collector, and backend; do not treat these estimates as production quotas.

### 3.1 Separate by Environment

Development, staging, and production have different profiles:
- Development may need detailed traces for test requests, yet should cap retention.
- Staging needs sufficient data to validate releases and load tests.
- Production prioritizes errors, latency, dependencies, and user-impacting behavior.
- Ephemeral test environments can use short-lived backends or debug exporters in isolation.

Do not leave debug logging enabled indefinitely in production simply because it was turned on for a past investigation.

## 4. Ingest and Storage Estimation Model

Rough estimates uncover unrealistic budgets early. For each signal, calculate:

[
	ext{Daily ingest} approx
	ext{records per second}
	imes
	ext{average serialized bytes}
	imes
86{,}400
]

With a sampling rate (p), estimate:

[
	ext{Sampled ingest} approx
	ext{Full ingest} 	imes p
]

This is a simplified model. It omits compression, Resource grouping, batch overhead, retry duplicates, metadata, index overhead, or varying record sizes.

### 4.1 Trace Example

Assume:
- 1,000 requests/second.
- Average 6 spans/request.
- Retain 10% of traces.
- Average 1.5 KB/span after serialization.

Retained spans per second:

[
1{,}000 	imes 6 	imes 0.10 = 600 	ext{ spans/s}
]

Estimated ingest:

[
600 	imes 1.5 	ext{ KB} = 900 	ext{ KB/s}
]

Per day:

[
900 	imes 86{,}400 approx 77.8 	ext{ GB/day}
]

This calculation is illustrative in decimal units before compression and real-world overhead. It demonstrates how trace volume alone can grow large at high request rates.

### 4.2 Estimating Storage from Retention

[
	ext{Raw retained bytes} approx
	ext{daily ingest} 	imes 	ext{retention days}
]

With 20 GB/day ingest and 14-day retention:

[
20 	imes 14 = 280 	ext{ GB}
]

Actual storage may be higher or lower due to compression, indexing, replication, compaction, metadata, and backend architecture. Calibrate factors using empirical numbers from your backend.

### 4.3 Include Retries and Transient Buffers

Budgets cover more than final backend bytes:
- SDK queues hold data in heap.
- Collector queues hold data in memory or disk.
- Retries can generate duplicate traffic.
- Persistent queues require disk headroom.
- Debug outputs and local files may create copies.
- Backend indexes/replicas expand storage.

During capacity planning, distinguish ingest rate, queue capacity, retained storage, and query/index overhead.

## 5. Set Separate Budgets for Traces, Metrics, and Logs

The three signals grow differently. Set separate targets before rolling them into an overall budget.

| Signal | Budget units | Common cost drivers | Primary controls |
|---|---|---|---|
| Traces | Spans/s, traces/day, ingest GB/day | Low sampling, many spans/request, large span payloads | Head/tail sampling, drop low-value spans, bound instrumentation |
| Metrics | Active series, data points/s, ingest GB/day | High cardinality, short scrape intervals, many instruments | Trim dimensions, aggregations, views, intervals |
| Logs | Records/s, bytes/day, ingest GB/day | Repetitive INFO/DEBUG, long bodies, stack traces | Severity policies, dedup/rate limits, structured logging, retention |
| Resource metadata | Resource combination counts | Instance churn, unstable attributes | Standard identity, avoid dynamic values |

### 5.1 Traces: Prioritize by Request Value

Traces can be categorized into:
- Error traces: retain at high rates or 100% per policy.
- Slow traces: retain when latency exceeds thresholds.
- Normal success traces: sample probabilistically.
- Health-check/noisy spans: drop per policy if unneeded for investigation.
- Synthetic/canary traces: retain enough to verify the pipeline.

Head sampling at the SDK cuts costs prior to export. Tail sampling at the Collector can keep error/slow traces better after observing spans, though it requires receiving full traces and Trace-ID routing. Tail sampling still spends resources receiving/buffering spans before deciding.

Illustrative tail sampling policy example:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 5s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500
      - name: sample-normal
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

This configuration is illustrative; verify schema and policy composition rules for your exact Collector version. Multiple policies combine per processor semantics, so verify expected behavior with test fixtures. Do not assume every error trace is retained if routing or capacity limits drop spans.

### 5.2 Metrics: Prioritize Stable Series and Aggregation

Metrics should focus on:
- Request rate, error rate, and latency histograms.
- CPU, heap, thread pool, and connection pool saturation.
- Queue depth, retries, and failures.
- Dependency latency and status.
- Non-sensitive aggregated business outcomes.

Trim high-cardinality dimensions before lowering collection frequency. For instance, removing user ID/order ID from metric labels usually saves far more series than blindly lengthening scrape intervals.

Use `View`s in the Java SDK to select aggregations and attribute keys per instrument. Example:

~~~java
View requestLatencyView = View.builder()
    .setAggregation(Aggregation.explicitBucketHistogram(
        List.of(10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)
    ))
    .build();
~~~

This illustrates histogram aggregation configuration; register the `View` on `MeterProvider` and verify APIs against your SDK version. Views can constrain attribute keys/aggregations per instrument to control series and exported data.

### 5.3 Logs: Tier by Severity and Purpose

A log policy can specify:
- ERROR: retain sanitized content with correlation.
- WARN: retain for alerting purposes.
- INFO: retain important events; avoid logging every successful request if metrics/traces suffice.
- DEBUG/TRACE: disabled in production by default; enabled per service/operation for limited windows.

Do not drop all INFO logs solely to shrink volume. Certain business or lifecycle events may need retention. Never log payloads/secrets; shrink data using standardized messages and event categories.

## 6. Choosing Detail Levels by Tier

One way to manage budgets is defining telemetry tiers:

| Tier | Goal | Traces | Metrics | Logs |
|---|---|---|---|---|
| Critical | High-impact failure investigation | Keep error/slow traces, high ratio | Detailed golden signals | Sanitized ERROR/WARN |
| Standard | Day-to-day operations | Sample successes | Aggregated service metrics | Selective INFO |
| Economy | Low-impact workloads | Lower sampling | Summary metrics | WARN/ERROR |
| Diagnostic window | Time-boxed investigation | Raise sampling for selected scope | Temporarily raise needed detail | DEBUG with TTL |

Tiers require owners, expiration times, and promotion criteria. A diagnostic window must never become permanent configuration. Once an incident ends, revert to the standard profile automatically or via runbook.

### 6.1 Do Not Assign Tiers Solely by Environment Name

A critical production service and a low-impact production worker may need different budgets. Conversely, staging for a payment platform may require detailed telemetry during release validation. Classify by risk and purpose, not merely `production` vs. `staging`.

## 7. Decision Criteria for Reducing Detail

Before trimming a field, signal, or sampling ratio, evaluate against these criteria:

1. **Diagnostic value:** does the data help pinpoint incident root causes?
2. **Usage frequency:** do queries, dashboards, or incident workflows use that field?
3. **Event rarity:** is the data required to catch rare errors?
4. **Sensitivity:** can it be removed or aggregated to reduce risk?
5. **Marginal cost:** how many bytes, series, or index entries does that field/signal add?
6. **Substitutability:** can an aggregate metric or log category answer the same question?
7. **SLO/incident impact:** does lowering detail lengthen detection or resolution time?
8. **Rollback ease:** can the policy be restored quickly during an incident?

### 7.1 Decision Matrix

| Situation | Potentially suitable decision | Condition |
|---|---|---|
| Attribute never queried and unused in incidents | Drop | Confirm no consumer depends on it |
| URL contains sensitive data | Sanitize/route template | Perform before export |
| Metric label has millions of values | Drop dimension or aggregate | Preserve required analytical breakdowns |
| High-volume repetitive success traces | Sample | Keep error/slow traces per policy |
| Error logs with long payloads | Normalize/redact | Keep error type and needed context |
| Debug logs used only for investigation | Off by default, enable with TTL | Explicit owner, scope, and rollback |
| Rarely changing metric series needed for trends | Keep metric, trim labels/interval sensibly | Do not lose short-term alerting |

Do not use a single volume threshold to auto-drop anything exceeding it. A rare field may be vital; a high-volume metric may be an essential golden signal.

## 8. Reduce Detail in Low-Risk Order

An effective sequence is typically:

1. Prevent sensitive data or unneeded payloads from being generated.
2. Drop duplicate fields and purposeless metadata.
3. Reduce cardinality and normalize values.
4. Use aggregation instead of logging every detailed event.
5. Tune log severities and drop repetitive logs.
6. Apply policy-driven sampling to success traces.
7. Adjust retention per signal and tier.
8. Only lastly reduce frequency/coverage of data needed for incident detection.

This order is not absolute. During an active backend overload incident, emergency volume cuts may be needed. Still, emergency changes should be narrowly scoped, time-bounded, and reviewed post-incident.

### 8.1 Trim Data at the Source Before Transmission

Trimming in Java/Spring Boot saves CPU, heap, network, and Collector load. Examples:
- Do not emit repetitive events on hot paths.
- Use route templates.
- Do not record request bodies.
- Do not add dynamic metric dimensions.
- Configure samplers for success traffic.
- Use metric aggregations instead of per-request logs.

Collector filtering/sampling remains useful for centralized policy enforcement, yet data has already crossed the network and been ingested before processors execute.

## 9. Controlled Sampling

Sampling reduces retained trace counts. Decisions should weigh:
- Traffic volume and trace size.
- Error/slow request rates.
- Investigation objectives.
- Tail sampling capabilities.
- Backend ingest quotas.
- Cost and SLO impact.

Head sampling decides at the SDK, shrinking bytes sent to the Collector. Tail sampling decides at the Collector over received traces, capturing error/slow traces better while needing buffers and trace-aware routing.

### 9.1 Do Not Let Sampling Drop Rare Error Traces

Relying strictly on probabilistic head sampling can drop rare failures. Options can be combined:
- Retain traces with error status.
- Retain traces breaching latency thresholds in tail sampling.
- Retain a percentage of success traces.
- Maintain synthetic/canary traces to verify pipeline health.
- Track sampling decisions and incomplete traces.

Tail sampling must account for memory, `decision_wait`, trace size, and concurrent traces. Do not expand sampling policies without verifying Collector capacity.

### 9.2 Stable, Cross-Service Consistent Sampling

Parent-based sampling ensures downstream services honor the parent's decision when Context propagates properly. If each service decides independently, traces miss spans. With tail sampling, routing by Trace ID directs all spans of a trace to the same decision point.

Document sampling policies and versions in operational configs so operators can explain why a trace was kept or dropped.

## 10. Aggregation and Cardinality Reduction for Metrics

Metrics are often where costs surge when dimensions hold large sets of unique values. Instead of recording per entity, aggregate along decision-supporting dimensions.

Avoid:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"), userId,
        AttributeKey.stringKey("order.id"), orderId
    )
);
~~~

Replace with dimensions having controlled value domains:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("http.route"), "/orders/{orderId}",
        AttributeKey.stringKey("http.request.method"), "POST",
        AttributeKey.stringKey("result"), "accepted"
    )
);
~~~

When per-order-ID investigation is needed, use trace/log attributes per policy rather than metric labels. Never move sensitive identifiers into another metric dimension merely to disguise the old field name.

### 10.1 Pick Histogram Buckets by Questions

Histograms with many buckets detail latency distributions while multiplying data points/series. Place bucket boundaries around SLO thresholds and latency zones you need to distinguish. Do not keep hundreds of buckets if dashboards only distinguish fast, normal, slow, and timeout.

Keep bucket boundaries consistent across services/versions when comparisons are needed. Review dashboard and alert impact before altering aggregations.

### 10.2 Collection Interval

Shorter metric collection intervals raise time resolution while increasing export requests and data points. Longer intervals shrink volume yet can miss brief spikes.

Choose intervals based on:
- Required alert reaction time.
- Typical incident duration.
- Backend resolution.
- Instrument and active series counts.
- Ingest and query costs.

Do not lengthen intervals to fix cardinality; the two problems have different root causes.

## 11. Logs: Shrink Volume While Preserving Context

Logs grow fast when applications emit a record per request or repeat identical errors inside retry loops.

Options:
- Convert repetitive success logs into metric counters.
- Emit one summary log per batch instead of logging every item.
- Rate-limit or deduplicate repeated logs if supported by the framework/pipeline.
- Retain the first occurrence and summary counts for repeated errors.
- Use accurate severities.
- Standardize error categories.
- Keep debug windows separate from default profiles.

Do not rate-limit security/audit events or critical errors if policy requires full retention. Distinguish operational logs from audit records with dedicated storage requirements.

### 11.1 Log Sampling

Log sampling can suit high-volume debug/verbose logs. ERROR/WARN or auditable events need separate policies. When sampling logs, emit metrics tracking dropped/sampled counts so reduction is visible and zero logs are not mistaken for zero errors.

Never let log sampling alter audit evidence if full retention is mandated. Audit trails need separate mechanisms governed by organizational policy.

## 12. Retention by Value and Investigation Lifecycle

Retention determines how long data persists. Not every signal needs identical retention days.

Illustrative policy example:

| Signal/tier | Retention | Purpose |
|---|---:|---|
| Error traces | 14 days | Recent incident investigation |
| Sampled success traces | 7 days | Request trend analysis |
| Service metrics | 30-90 days | Trend and SLO tracking |
| Selective INFO logs | 7 days | Operational support |
| Diagnostic DEBUG logs | 1-3 days | Time-boxed investigation |
| Security/audit logs | Per separate policy | Compliance and security investigation |

These figures are examples only and do not override legal, contractual, or internal retention policies. Logs/telemetry containing sensitive data require stricter retention and access controls.

### 12.1 Retention Does Not Replace Data Minimization

Keeping sensitive data for 1 day is still collecting sensitive data. Prevent collection or sanitize upfront before setting retention. Queues and archives must also adhere to retention lifecycles.

### 12.2 Verify Actual Storage Costs

Backends may store:
- Raw payloads.
- Index/search structures.
- Replicas.
- Compacted blocks.
- Metadata and manifests.
- Backups/snapshots.

Use empirical storage metrics to calibrate multipliers instead of assuming ingested bytes equal retained bytes.

## 13. Budget Allocation and Accountability

Budgets require owners. Without ownership, every team can turn on new instrumentation without assessing aggregate impact.

One allocation model:
- Platform team: Collector, network, and backend infrastructure budget.
- Service owners: per-service budgets, instrumentation, and signal volumes.
- SRE/operations: observability quality targets and incident readiness.
- Security/privacy: data classification, access, and retention.
- Finance/FinOps: unit pricing, chargeback/showback, and forecasting.

### 13.1 Cost Attribution

Use stable Resource attributes such as:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- Approved team/cost center attributes.

Never use user ID or request ID as cost labels. Cost attribution must remain stable over time without inflating cardinality.

### 13.2 Budgets by Service and Environment

Example allocation table:

| Service | Environment | Daily ingest target | Trace policy | Log policy |
|---|---|---:|---|---|
| orders-api | production | 30 GB | Keep error/slow, sample success | ERROR/WARN + selective INFO |
| inventory-api | production | 15 GB | Sample by traffic | ERROR/WARN |
| orders-api | staging | 5 GB | High sampling for release tests | Bounded INFO/DEBUG |
| dev tools | development | 2 GB | Time-boxed debugging | DEBUG with TTL |

Figures are illustrative. Budgets must reflect baselines, forecasts, and actual cost models.

## 14. Budget Tracking and Early Alerts

Track both actuals and forecasts:
- Ingest GB/day by service/signal.
- Active metric series and growth rates.
- Span/log records per second.
- Sampling ratios.
- Queue utilization and dropped records.
- Backend rejected bytes/records.
- Storage growth and retention.
- Cost per service/environment.
- Query latency and incident investigation success.

Alerts should use tiered thresholds:
- Warning at 70-80% budget usage.
- Critical when forecasts exceed budget before period end.
- Immediate when drops/refusals climb or critical data fails to reach the backend.

Exact thresholds depend on volatility and reaction lead time. Low-volume anomaly alerts matter too: sampling/filters may have been over-configured.

### 14.1 Distinguish Budget Overruns from Incidents

Volume growth can stem from:
- Legitimate traffic growth.
- Instrumentation loops emitting duplicate spans.
- Error-driven log storms.
- Cardinality explosions.
- Debug mode left enabled.
- Retry storms.
- Newly deployed services.

Do not automatically lower sampling on volume spikes without root-cause analysis. If an incident caused the spike, dropping data blindly can erase required evidence.

## 15. Controlled Detail Reduction Process

When a service exceeds budget:

1. Identify the signal and service generating the volume.
2. Inspect ingest, cardinality, payload size, and rates over time.
3. Distinguish genuine traffic growth from instrumentation/log storms.
4. Locate low-value fields or records driving cost.
5. Check whether dashboards, alerts, queries, or incident histories rely on that data.
6. Propose a small, scoped change with an owner.
7. Predict impacts on detection, investigation, and SLOs.
8. Test in staging or a canary deployment.
9. Compare before/after volume, cost, and diagnostic coverage.
10. Roll out gradually while monitoring drops and backend acceptance.
11. Keep a rollback ready if essential data is lost.
12. Update budgets and policies once validated.

~~~mermaid
flowchart TD
    A["Budget warning / overrun"] --> B["Identify signal and source"]
    B --> C["Analyze volume, cardinality, cost"]
    C --> D["Evaluate diagnostic value"]
    D --> E["Select reduction policy"]
    E --> F["Test staging / canary"]
    F --> G{"Cost reduced and coverage met?"}
    G -->|Yes| H["Controlled rollout"]
    G -->|No| I["Rollback / adjust"]
    I --> E
    H --> J["Monitor budget and SLOs"]
~~~

### 15.1 Time-Boxed Changes

When enabling diagnostic mode:
- Reference the related incident/ticket.
- Define the targeted service/route/tenant scope.
- Document new sampling ratios/log levels.
- Set an expiration timestamp.
- Assign an owner responsible for disabling it.
- Check budget impact after enabling.
- Restore the default profile post-investigation.

Never leave DEBUG or 100% tracing active indefinitely after an incident closes.

## 16. Quality Evaluation After Data Reduction

A change succeeds only when it cuts cost while still answering operational questions.

Measure before/after:
- Ingest bytes and records.
- Application and Collector CPU/heap.
- Network throughput.
- Active metric series.
- Backend storage/indexing/query costs.
- Dropped/refused telemetry.
- Incident detection time.
- Time to identify the failing service/dependency.
- Rate of incidents lacking sufficient telemetry evidence.

### 16.1 Diagnostic Coverage Matrix

| Question | Required data | What can be trimmed? | Must not lose |
|---|---|---|---|
| Error rate rising? | Counter by route/status | Repetitive INFO logs | Error counters and key dimensions |
| Where are requests slow? | Histograms + sample traces | Duplicate success traces | Slow/error traces |
| Which dependency failed? | Client spans and error metrics | Unused attributes | Peer identity, status, latency |
| Why did a request fail? | Error spans and log correlation | Redundant payload/stack details | Error type, Trace ID, Span ID |
| Queue backlog growing? | Queue depth/age metrics | Per-poll logs | Backlog metrics and thresholds |
| Did a rollout cause errors? | `service.version`, error/latency by version | Duplicate metadata | Version identity |

Do not compare bytes alone. If a change prevents answering a key operational question, adjust the policy or restore the data.

## 17. Anti-Patterns in Budget Management

| Anti-pattern | Consequence | Fix |
|---|---|---|
| One sampling rate for all services | Critical services lack traces | Tier by risk and purpose |
| Cutting every signal at once | Hard to tell which data was lost | Change one policy at a time, measure separately |
| Looking only at backend bills | Misses CPU/network/queue costs | Measure the full pipeline |
| Disabling error traces when volume spikes | Loses incident evidence | Retain errors/slow traces per policy |
| Lowering metric interval to fix cardinality | Series explosion remains | Trim dimensions first |
| Leaving DEBUG on indefinitely | Log volume and costs climb | Set TTLs and auto-revert |
| Using short retention instead of redaction | Sensitive data is still collected | Data minimization at source |
| Not tracking dropped telemetry | Budget looks met while observability breaks | Alert on drops/refusals and coverage |
| No rollback plan | Hard to restore during incidents | Versioned configs and canary rollouts |

## 18. Example Budget Policy for Java/Spring Boot

A service can define a policy such as (illustrative values):

~~~yaml
telemetry_budget:
  service:
    name: orders-api
    environment: production
  targets:
    traces:
      daily_ingest_gb: 20
      success_sampling_percent: 10
      keep_errors: true
      keep_slow_threshold_ms: 1500
    metrics:
      active_series_max: 12000
      collection_interval: 30s
    logs:
      daily_ingest_gb: 8
      default_min_severity: INFO
      debug_ttl_hours: 2
  retention_days:
    traces: 14
    metrics: 60
    logs: 7
  safeguards:
    alert_at_budget_percent: 80
    alert_on_dropped_telemetry: true
    require_owner_for_diagnostic_mode: true
~~~

This is a discussion policy model, not a standard OpenTelemetry Collector configuration schema. Fields such as `telemetry_budget` must be translated into configs, dashboards, alerts, and runbooks appropriate for your internal platform.

### 18.1 Mapping Policies to Tools

| Policy | Implementation point |
|---|---|
| Service identity | Java Agent/SDK Resource |
| Success sampling | SDK sampler or Collector tail sampling per architecture |
| Keep errors/slow | Tail sampling policy or appropriate source-side policy |
| Metric series limit | Instrumentation design, SDK views, backend controls |
| Log severity | Logging framework/appender |
| Debug TTL | Expiring feature flag/config rollout |
| Retention | Backend policy |
| Budget alerts | Dashboards/alerts/FinOps |
| Dropped telemetry alerts | SDK/Collector internal telemetry |

No single Collector field enforces the entire budget model. Split enforcement across SDK, Collector, backend, and operational processes.

## 19. Checklist for Reviewing a Telemetry Budget

### Goals and Baseline
- [ ] Clear operational/SLO questions exist.
- [ ] Baselines exist per service, environment, and signal.
- [ ] Ingest bytes, record rates, active series, and retention are measured.
- [ ] Collector queues, storage, and backend overhead are accounted for.
- [ ] An accountable budget owner is assigned.

### Per-Signal Policies
- [ ] Error/slow traces are protected per policy.
- [ ] Success trace sampling is appropriate.
- [ ] Metric dimensions have controlled cardinality.
- [ ] Aggregations/buckets/collection intervals support alerts.
- [ ] Logs have clear severity and sampling policies.
- [ ] Audit/security events follow dedicated policies.
- [ ] Retention differs by signal and value.

### Controlled Detail Reduction
- [ ] Diagnostic value was evaluated before dropping data.
- [ ] Changes have explicit scope, owner, and rationale.
- [ ] Staging/canary tests were run.
- [ ] A diagnostic coverage matrix exists.
- [ ] Rollback plans and TTLs exist for diagnostic modes.
- [ ] Dropped/refused telemetry is monitored.
- [ ] Costs and SLOs are measured before/after.

### Governance and Operations
- [ ] Budgets are allocated by service/environment.
- [ ] Cost attribution uses stable Resources.
- [ ] Pre-overrun alerts are configured.
- [ ] Review processes exist when services or traffic change.
- [ ] Scheduled reviews and budget updates are in place.
- [ ] Policies are versioned and audited.

A telemetry budget helps teams decide how much data to collect and how long to retain it based on diagnostic value, risk, and cost. Start with per-signal baselines, set dedicated targets for traces/metrics/logs, trim redundant data and cardinality before lowering coverage, and validate changes via canary rollouts and a diagnostic coverage matrix. A sound policy cuts ingest, storage, and resource consumption while preserving error/slow traces, golden metrics, log correlation, and the evidence needed to meet SLOs.
