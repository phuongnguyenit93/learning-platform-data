# Checking Correlation When Traces Are Sampled or Data Has Expired Past Retention

> **Chapter:** Signal Correlation  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation, access control, and provisioning to analyze system incidents.

A Prometheus chart shows rising latency. The operator clicks an exemplar to open the trace, yet Tempo returns **Trace not found**. A log in Loki also contains a trace ID, yet the link to Tempo fails to open a trace. This **does not automatically prove the trace ID is wrong**. The trace may have been dropped by sampling before reaching Tempo; the trace may have been stored previously and expired past retention; the app may have failed to export spans; the trace may not have finished ingesting; or the link may point to the wrong datasource, tag, regex, or time range.

To handle this accurately, separate three questions:

1. **Was the trace created and propagated?** Did instrumentation, context propagation, and collectors create/receive spans?
2. **Was the trace kept and is it still present?** Did sampling select this trace? Did Tempo ingest it? Does retention still permit querying?
3. **Is the link querying the right data?** Do trace ID, datasource, tenant, tags, query, and time range match?

Metrics and logs may remain intact while a specific trace is absent. Exemplars or log trace IDs are merely **references to a trace**, not copies of the trace and not guarantees that the trace was retained. Conversely, a trace may exist while links fail to appear due to broken correlation configuration.

**After this lesson, learners can:** distinguish sampling from retention and correlation bugs; read head/tail sampling; validate trace IDs from exemplars and logs; configure Tempo trace-to-logs/trace-to-metrics, Loki derived fields, and Prometheus exemplars; search traces via Explore/TraceQL; identify unrecoverable trace gaps; pick fallbacks from metrics/logs; and write evidence-backed conclusions rather than claiming a trace was lost to an unverified cause.

## 1. Cause Map: A Trace Failing to Open Has More Than One Explanation

~~~mermaid
flowchart TD
    A["Click link / exemplar / trace ID"] --> B{"Did Tempo find the trace?"}
    B -->|"Yes"| C["Open trace"]
    B -->|"No"| D{"Are Trace ID, datasource, tenant, query right?"}
    D -->|"No"| E["Fix correlation / scope / query"]
    D -->|"Yes"| F{"Was the trace ever sent to Tempo?"}
    F -->|"Unclear"| G["Check SDK, collector, distributor, and ingest metrics"]
    F -->|"No"| H["Instrumentation / propagation / export pipeline"]
    F -->|"Yes"| I{"Was the trace dropped by sampling?"}
    I -->|"Yes"| J["Trace not stored; investigate via metrics/logs or adjust sampling"]
    I -->|"No / unclear"| K{"Expired past retention or block not yet queryable?"}
    K -->|"Yes"| L["Trace outside storage window; use other archives if available"]
    K -->|"No"| M["Check ingest delay, live-store, block-builder, storage, and query errors"]
~~~

A reliable investigation never jumps straight from **404/No trace** to “sampling dropped the trace.” First verify the URL/Trace ID and data source. Next verify the trace traversed the pipeline. Finally separate sampling, retention, and storage/query issues.

### Four States to Name Accurately

| Scenario | Trace in Tempo | Related Metrics/Logs | Meaning |
|---|---|---|---|
| **Sampled out** | Not stored per sampling decision | May still exist | Pipeline decided not to retain the trace |
| **Expired by retention** | Previously existed, later deleted from retention store | May remain if retention differs | Trace data exceeded its retention period |
| **Not ingested / dropped before Tempo** | Never reached backend or dropped upstream | May still exist | Instrumentation/export/pipeline error or upstream sampling |
| **Correlation/query failure** | May still exist | May still exist | Link queries wrong trace or fails to render link |

Do not use a single “Trace not found” message to distinguish these four scenarios. Multiple sources of evidence are needed.

## 2. Sampling and Retention Are Two Distinct Mechanisms

**Sampling** decides which traces are sent/kept in the pipeline. **Retention** decides how long stored data is kept before deletion. They operate at different stages:

~~~text
Application / SDK
   → Head sampling (may drop before export)
   → Collector / Alloy
   → Tail sampling (evaluates trace then keeps or drops)
   → Tempo ingest / storage
   → Retention / compaction deletes expired blocks
~~~

| Property | Sampling | Retention |
|---|---|---|
| Question | Which traces are kept? | Until when are traces kept? |
| Timing | Before or during export/ingest, strategy-dependent | After data has been stored |
| Impact | Unselected traces may never appear in Tempo | Traces once existed, later become unqueryable |
| Evidence | Sampling policy/decisions, collector pipelines, sample flags | Block retention, tenant overrides, compaction/deletion |
| Re-opening | Without stored copy, cannot recover from ID | After deletion, requires external archive/backup if any |

A trace ID inside a log does not prove the trace was stored. A metric retaining data points does not prove exemplars point to surviving traces. And an unfound trace ID does not prove the application failed to create a trace.

## 3. Head Sampling: Early Decisions in the Trace Lifecycle

**Head sampling** makes sampling decisions at the beginning of a trace, usually in the SDK or collector before the request's full spans are known. The strategy is simple, low-cost, and cuts exported traffic right at the application.

Example of a 10% ratio sampler:

~~~text
1000 traces start in application
→ roughly 100 traces selected (probabilistic mechanism dependent)
→ roughly 900 traces not exported per sampler decision
~~~

This is a **statistical expectation example**, not an exact 100/900 guarantee per small batch.

### Advantages and Limitations

- Cuts traffic and cost before traces leave apps/collectors.
- Fast decision, minimal need to buffer entire traces in collectors.
- Can drop failing requests if the sample decision happens before knowing the request ends in error.
- Downstream services must propagate context and sampling decisions consistently; if each service decides independently, traces become incomplete or fragmented.

With W3C Trace Context, the flags field in the `traceparent` header carries the sampled flag. However, the sampled flag **is not proof that Tempo received or retained the trace**. It reflects the decision carried in context per instrumentation/samplers; exports may still fail or backends may no longer hold data.

### When Does Head Sampling Fit?

- High-volume trace environments needing cost bounds directly at the source.
- Needing stable sampling percentages for normal traffic.
- Having independent metrics tracking all traffic, including unsampled traces.
- Having priority policies or separate mechanisms for critical request types when operationally required.

**Investigation risk:** if a rare failing request is dropped by the head sampler, logs may retain the trace ID and metrics may still record the error, yet Tempo has no trace to open.

## 4. Tail Sampling: Deciding After Observing the Trace

**Tail sampling** waits for the collector to receive all or most spans of a trace, then evaluates policies to keep or drop it. This allows prioritizing:

- Traces containing Error status spans.
- Traces with high latency.
- Traces belonging to critical services, tenants, or operations.
- A small baseline percentage of healthy traces.

### Policy Example

~~~text
If trace has status=ERROR         → keep
If duration > 2s                  → keep
If service belongs to checkout    → keep per approved policy
If no priority policy matches     → sample small percentage
~~~

This is illustrative logic; actual configs depend on collector/Alloy processors and versions.

### Operational Requirements of Tail Sampling

A tail sampler must receive all spans of the same trace at the same decision point. Systems typically require **trace-ID routing** so every span of a trace lands on the collector instance holding trace state. Adequate memory, decision wait timeouts, and late-span handling are required; if spans scatter or arrive after the wait timeout, traces can be incomplete.

### Tail Sampling Cannot Rescue Traces Already Dropped by Head Sampling

If the SDK already dropped a trace prior to export, downstream tail samplers cannot evaluate its errors/latency because they never receive its spans. When full-traffic metrics are required, generate metrics **before samplers** or instrument metrics independently.

## 5. Sampling Can Break Links Without Losing Metrics/Logs

An application can emit three telemetry types along separate pipelines:

~~~mermaid
flowchart TD
    APP["Application: checkout request"] --> MET["Metrics counter / histogram"]
    APP --> LOG["Log record with trace_id"]
    APP --> TRACE["Trace spans"]
    TRACE --> SAMPLE{"Sampler"}
    SAMPLE -->|"Keep"| TEMPO["Tempo"]
    SAMPLE -->|"Drop"| DROP["No trace in Tempo"]
    MET --> PROM["Prometheus"]
    LOG --> LOKI["Loki"]
    PROM --> EX["Exemplar with trace ID (if emitted)"]
    EX --> TEMPO
    LOG --> DER["Loki derived field"]
    DER --> TEMPO
~~~

In this diagram, logs and exemplars can retain **trace IDs of dropped traces**. Clicking the link finds nothing in Tempo. This is expected behavior of sampling whenever signals are not sampled synchronously under one decision.

### Distinguishing Conclusions

| Evidence | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| Prometheus has request count/error rate | Requests/metrics were recorded per instrumentation | Corresponding trace exists |
| Loki has logs containing trace ID | Log entry holds that ID | Tempo ingested the trace |
| Exemplar holds trace ID | Metric references a sample trace | Trace remains within retention |
| Tempo returns trace by ID | Trace is currently queryable | All traces behind that metric were saved |
| Trace not found | Current query returns no trace | Sampling is definitely the cause |

### Example

Over 10 minutes:

| Source | Hypothetical Data |
|---|---|
| Prometheus request counter increase | 10,000 requests |
| Loki log entries with trace ID | 10,000 entries (assuming one log/request) |
| Trace sampling ratio | 10% head sampling |
| Expected Tempo traces | ~1,000 traces |

If the operator clicks a trace ID among the 9,000 unsampled requests, Tempo returning no trace is **working as designed per policy**. Metrics and logs still serve to analyze error rates, services, and timing.

## 6. Exemplars: Markers Pointing to Sample Traces

An **exemplar** is a representative trace attached to a measurement in a time window, typically rendered as a highlighted marker on metric charts. It helps move from aggregated trends to a specific request for investigation.

Exemplars are **not trace storage**. They are metadata/references usually carrying a trace ID (and optionally span ID or labels) to open the tracing backend.

### Prerequisites for Prometheus Exemplars to Work

1. Apps/client libraries must **emit exemplars** carrying relevant trace IDs.
2. Prometheus must enable exemplar storage if self-managed; verify flags/configs for your running version.
3. Exemplars must be scraped/ingested in a supported format; Grafana guides note exemplars require **OpenMetrics**, not traditional Prometheus text exposition.
4. Grafana Prometheus datasource must enable/define exemplar links pointing to the right tracing datasource (Tempo).
5. Queries/panels must use exemplar-capable modes; Prometheus Instant queries do not return exemplars like Range queries.

### Configuring Links in Prometheus Data Source

In Grafana:

1. Open **Connections → Data sources → Prometheus**.
2. Locate **Exemplars**.
3. Add an exemplar link.
4. Enable **Internal link** and pick the exact Tempo datasource.
5. Verify the label name used to extract the trace ID (e.g., `traceID` or whatever clients actually emit).
6. If using an external URL instead of Internal link, use `__value.raw` per docs.
7. Save & test if supported by UI, then open Explore/Time series and check for exemplar stars.

### Metric Exposition Example (Illustrative)

~~~text
# HELP http_request_duration_seconds Request latency
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.5"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.34
~~~

This line shows an exemplar carrying a trace ID associated with an observation. Actual formatting depends on OpenMetrics/client libraries; never hand-build exporters via string concatenation when client libraries provide exemplar APIs.

### Why Might Exemplars Return 404?

- Trace was sampled out.
- Trace was stored earlier yet expired past retention.
- Exemplar points to a different Tempo datasource.
- Trace ID is malformed or truncated.
- Prometheus exemplar scraping is disabled/unsupported.
- Link uses wrong label name or data source mapping.

Exemplars show only a **representative example** within a metric set. Do not use exemplar counts to infer total trace counts or sampling rates without dedicated metrics.

## 7. Trace ID: Checking Format and Context Propagation

Trace ID identifies a distributed trace. In W3C Trace Context, trace IDs are **32 hexadecimal characters** (16 bytes), unlike span IDs which are **16 hexadecimal characters** (8 bytes).

Example:

~~~text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
~~~

Some systems/log formats use field names `trace_id`, `traceId`, `traceID`, or `TraceId`. Verify the actual format rather than assuming one universal name.

### Valid Trace ID Does Not Guarantee a Trace Exists

A valid 32-hex trace ID proves only that the string format is valid. It does not prove:

- The SDK exported spans.
- The collector received full spans.
- The sampling policy kept the trace.
- Tempo ingested and flushed the trace.
- The trace remains within retention.

### Context Propagation

For services to link spans into one trace:

1. Source service creates a span and context.
2. Context is injected into request headers (e.g., W3C `traceparent`) or configured propagation format.
3. Target service extracts context and creates child spans with the same trace ID.
4. Logs record the same trace ID for correlation.
5. Collectors export spans to Tempo.

If context drops at one hop, downstream services may start a new trace. Then log IDs, trace IDs, and metrics still exist yet no longer belong to the same trace tree.

### Verify Trace ID Before Investigating Sampling

- Do not confuse span ID with trace ID.
- Do not strip leading zeros.
- Do not alter casing in ways that break parsers/custom links.
- Check field names and regex capture groups.
- Ensure IDs are properly URL-encoded without extra quotes or whitespace.
- Cross-check IDs across logs, exemplars, and TraceQL queries.

## 8. Looking Up Traces Directly in Tempo Explore

When you have a trace ID, bypass the suspect link and query directly:

1. Open **Explore**.
2. Select the exact **Tempo datasource**.
3. Pick query type **TraceQL** (or Search/TraceID per UI/version).
4. Enter the trace ID into the trace ID search mode.
5. Run the query and record responses/errors.

The TraceQL editor supports querying by Trace ID. Search builder can also find traces by service name, span name, duration, and attributes.

### Distinguishing Three Outcomes

| Outcome | Meaning |
|---|---|
| Trace returns spans | Trace is currently queryable in that datasource/scope |
| No results / not found | Query found no trace in current scope; continue checking |
| Query error / timeout / permission error | Cannot determine whether trace exists; query did not complete cleanly |

### Do Not Use Broad Search to Conclude About a Specific Trace ID

Searching service `checkout` and seeing other traces does not prove the target trace ID exists. Query the **exact trace ID** or verify via clearly correlated spans/attributes. Conversely, search returning nothing could stem from time range/attribute filters; exact ID lookup is an essential verification step.

## 9. TraceQL for Searching Traces by Attributes Without an ID

When trace IDs are absent or not logged, you can search traces by service, operation, status, duration, and attributes if traces remain stored.

Illustrative TraceQL example:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Example finding spans with duration over one second (attribute/duration syntax may require adjusting per editor/version):

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

**Attribute search cannot recover dropped or expired traces.** It only searches surviving traces matching the criteria. If sampling keeps only error/high-latency traces, Search results skew toward anomalies; never treat Search distributions as representing all traffic.

### Search Builder and TraceQL Editor

- **Search builder:** convenient UI for picking service, span name, duration, status, and attributes.
- **TraceQL editor:** suited for complex queries, structural operators, spanset logic, and Trace ID queries.
- **Exact trace lookup:** uses a specific ID to check whether a trace is queryable.

Record actual queries, datasources, time ranges, and error messages when writing incident notes; screenshots of search results alone lack filter context.

## 10. Tempo Retention: Traces That Existed Yet Are No Longer Kept

Tempo stores traces as blocks in backend storage. Compaction/retention manages how long blocks survive; once expired, data is deleted during periodic retention cycles. **Grafana's time picker cannot extend backend retention.**

### Check Retention at the Backend

In self-managed Tempo, compaction config includes `block_retention`; current config docs list a default of **336h (14 days)** unless overridden. Actual deployed limits may differ due to:

- Global `compaction.block_retention` setting.
- Tenant-specific overrides.
- Tempo version and deployment mode.
- Grafana Cloud or managed backend storage policies.
- External archives/backups or storage lifecycle policies outside Tempo.

**Do not treat 14 days as a universal retention commitment.** Read actual configurations and ask backend operators if you lack access.

### Retention and Deletion Timing

Retention typically runs via periodic compaction/retention jobs; a trace just past its retention threshold might not vanish to the exact second. However, once blocks are deleted without archives/backups, Tempo queries cannot reconstruct a trace from its trace ID alone.

### Example

Suppose:

- Tempo block retention: 7 days.
- Log retention: 30 days.
- Metrics retention: 90 days.
- Incident occurred 12 days ago.

During investigation:

| Signal | Data Likely Present? | How to Use |
|---|---|---|
| Tempo trace | Likely expired past retention | Do not blame sampling if trace existed earlier |
| Loki logs | Likely still present | Search trace IDs, errors, deployments, request context |
| Prometheus metrics | Likely still present | Check RED/latency/traffic by service/time |

These durations are **lab assumptions**. Always fetch actual per-backend retention in live environments.

## 11. When a Trace Is Not Found: Separating Retention from Sampling

Seeing a missing trace ID alone does not reveal whether it was sampled out or expired. Gather more evidence:

| Question | Helpful Evidence | Interpretation |
|---|---|---|
| Was the trace ever sent to Tempo? | Collector export logs, distributor received spans metrics | Can confirm the ingest path |
| Did sampling policies drop it? | SDK sampler config, collector tail-sampling decision logs/metrics | Can confirm sampling decisions |
| Was the trace stored previously? | Search/trace archives, incident snapshots, prior query results | Can prove prior existence |
| Has the trace expired past retention? | `block_retention`, tenant overrides, compaction/deletion history | Compare trace age against retention |
| Is the query right? | Exact trace ID, datasource UID, tenant, query inspector | Rule out correlation/query bugs |
| Is the backend querying recent/old data properly? | Live-store, block-builder, object storage, query errors | Spot ingest/query/storage failures |

### Helpful Tempo Metrics

Tempo troubleshooting docs suggest inspecting metrics such as:

- `tempo_distributor_spans_received_total`: spans received by the distributor.
- `tempo_live_store_traces_created_total`: traces created in live-store.
- `tempo_receiver_accepted_spans`: spans accepted by receivers, potentially broken down by receiver.

Metric names/labels and availability depend on version/deployment. Check actual Prometheus/metrics endpoints; **increasing system-wide metrics do not prove a specific trace ID was ingested**.

### Ordered Diagnostic Sequence

1. Copy the raw trace ID from logs/exemplars and validate format.
2. Select the right Tempo datasource/tenant.
3. Run an exact trace ID query.
4. Check time range and search filters.
5. Check distributor/collector receive metrics and export errors.
6. Verify sampler decisions at SDK/collector.
7. Compare trace age against block retention and tenant overrides.
8. If the trace is very recent, inspect ingest lag/live-store/block-builder/object storage.
9. Document evidence-backed conclusions, or mark **undetermined** if telemetry/policy logs are lacking.

## 12. Tempo Trace-to-Logs: Both Directions Must Be Configured

Grafana supports opening related logs from a span in Tempo and jumping back from a log line in Loki to a trace. Both directions require separate configurations.

### Direction A — Trace → Logs

The Tempo datasource controls how Grafana searches logs when users click a span:

1. Open **Connections → Data sources → Tempo**.
2. Locate **Trace to logs**.
3. Select the Loki datasource.
4. Configure **Span start time shift** and **Span end time shift**.
5. Map span/resource tags to exact Loki stream labels.
6. Choose Filter by trace ID or custom query per design.
7. Save and open a trace to test **Logs for this span**.

Span timestamps have millisecond precision, yet log lines often record slightly before/after span boundaries. If shifts are `0`, logs may fall outside the query window. Grafana docs suggest a common starting point of **-2s** for start shift and **+2s** for end shift; other systems may require different windows.

### Direction B — Logs → Trace

The Loki datasource needs **Derived fields**:

1. Open **Connections → Data sources → Loki**.
2. Under **Additional settings → Derived fields**, click Add.
3. Name the field, e.g., `TraceID`.
4. Choose Regex in log line or Label per data structure.
5. Regex must include a capture group matching the exact trace ID.
6. Enable **Internal link** and select the exact Tempo datasource.
7. Query/value uses the extracted trace ID per UI configuration.
8. Save & test and verify against a log line carrying a real trace ID.

Regex example if logs have `trace_id=<32-hex-id>`:

~~~regex
trace_id=([0-9a-fA-F]{32})
~~~

If logs use `traceID=...` or JSON `traceId`, adjust the regex accordingly. If services emit varying field names, multiple derived fields or log schema standardization may be needed.

### Both Sides Are Required

| Direction | Required Configuration |
|---|---|
| Trace → Logs | Tempo datasource: Loki target, time shifts, tags/custom query |
| Logs → Trace | Loki datasource: Derived field, regex/label extraction, internal Tempo link |

Configuring Tempo trace-to-logs alone **does not automatically generate links on Loki log lines back to Tempo**. Likewise, creating Loki derived fields alone does not make the span view query logs by tags/time windows.

## 13. Tag and Label Mapping: Names Must Match Exactly

Suppose spans have attributes:

~~~text
resource.service.name = "checkout"
resource.k8s.namespace.name = "staging"
resource.k8s.pod.name = "checkout-7d9f"
~~~

Loki stream labels:

~~~text
service_name="checkout"
namespace="staging"
pod="checkout-7d9f"
~~~

Tempo trace-to-logs mapping needs:

| Span Tag/Resource Attribute | Loki Label |
|---|---|
| `service.name` | `service_name` |
| `k8s.namespace.name` | `namespace` |
| `k8s.pod.name` | `pod` |

If misconfigured as `service.name → service` while Loki's stream label is `service_name`, links may return no logs without any visible error. That is a **correlation mapping failure**, not sampling.

### Do Not Index Trace IDs as Stream Labels Indiscriminately

Trace IDs have very high cardinality, typically unique per request. Avoid indexing `trace_id` as a default Loki stream label, as it creates massive stream counts. Use:

- Trace ID in log body/structured metadata plus Loki derived fields.
- Structured metadata per Loki version/schema capabilities.
- Low-cardinality stream labels such as service, namespace, cluster.

### Custom Queries

When built-in tags are insufficient, Tempo trace-to-logs can use custom LogQL queries driven by span attributes. Illustrative example:

~~~logql
{service_name="checkout", namespace="staging"} |= "trace_id"
~~~

Actual queries should pull values from span context via template variables per version docs, filtering trace IDs in pipelines/bodies when appropriate. Never place trace ID into stream selectors as a label unless it actually is one.

## 14. Trace-to-Metrics: Can Spans Open Metrics Even When Traces Are Dropped?

The Grafana Tempo datasource includes **Trace to metrics** to navigate from a span to Prometheus or a compatible metrics datasource. This link requires:

- Tempo datasource.
- Prometheus-compatible datasource.
- Metrics matching the service/span, such as request counts and durations.
- Tag mappings matching metric labels/attributes.

Trace-to-metrics **does not require Tempo metrics-generator**; it simply navigates to metrics already present in the metrics backend.

### Configuration

1. Open Tempo datasource → Trace to metrics.
2. Select the Prometheus datasource.
3. Configure span start/end time shifts if needed.
4. Map tags from span attributes/resources to metric labels.
5. Use basic queries or custom queries as appropriate.
6. Open a trace and test **Metrics for this span**.

### Metrics from Traces Differ from Independent Metrics

Tempo metrics-generator can create span metrics/service graphs from ingested spans. If traces are head-sampled before reaching Tempo, metrics-generator sees only the sample and generated metrics may not represent full traffic. If tail sampling happens after collector metrics generation, metrics created **before the sampler** can still cover full traffic.

### Notes on Ratio-Based Sampling

Tempo has mechanisms to scale metrics for **fixed ratio-based sampling** when sampling ratios are recorded on spans (e.g., attributes or W3C tracestate thresholds per config). This is a specialized setup; never apply arbitrary multipliers to tail sampling because tail policies retain traces based on error/latency/attributes rather than a uniform fixed ratio.

**Important fallback:** if an exact trace is missing yet independent Prometheus metrics retain data, you can still inspect traffic/error/latency by service and time range. If metrics were derived from sampled traces, know the sampling stage and multiplier before treating them as system-wide totals.

## 15. General Correlations in Grafana

Beyond Tempo-specific datasource settings, Grafana offers **Correlations** to build context links from one datasource to another query or external URL. This feature gives greater flexibility for mappings outside trace-to-logs/metrics defaults.

Per current docs, **Trace correlations** require Grafana 12+ and Admin permissions to configure or provision. In the trace view, correlations can link to logs, metrics, profiles, or external systems using span/resource attributes as parameters.

### When to Use Built-In Trace Links?

- Standard Trace → Logs via Tempo/Loki: start with Trace to logs.
- Logs → Trace via trace ID in logs: Loki Derived fields.
- Trace → Metrics queries in Prometheus: Trace to metrics.
- Custom routes/queries to other datasources, external URLs, or custom mapping logic: Trace correlations.

### Verifying Correlations

1. Confirm your Grafana version supports the feature.
2. Confirm target datasource and permissions.
3. Confirm span attributes actually exist in the right scope (resource/span).
4. Confirm correlation template variables use exact attribute names.
5. Test with a span carrying complete attributes.
6. Inspect generated URLs/queries and destination outputs.

Never build correlations using imagined tag names; inspect span details/JSON to confirm real keys and values.

## 16. When Traces Have Expired Past Retention: What Remains Actionable?

Once Tempo deletes expired blocks, traces cannot be reopened by:

- Widening Grafana time ranges.
- Increasing query timeouts.
- Changing TraceQL selectors.
- Adding extra data links from logs.
- Re-running the exact same trace ID.

These actions only alter queries or navigation; they cannot restore deleted data.

### Fallbacks by Question

| Investigation Question | Fallback if Trace Is Gone |
|---|---|
| When did errors rise? | Prometheus error rates, latency, traffic; Loki timestamps |
| Which service/operation was impacted? | Metrics by service/route; logs by labels/structured fields |
| Were there deployment/config changes? | Dashboard annotations, deployment events, audit logs |
| What errors did specific requests report? | Loki logs by request ID/trace ID if still retained |
| Which dependency was slow? | Service/dependency metrics, timeout logs, service graphs if retained |
| Does a representative trace remain? | Search another trace with same service/operation/time/status if still in retention |
| Did the event recur frequently? | Metrics/business counters or appropriate event stores |

### Fallback Limitations

- Logs may be incomplete or contain multiple entries per request.
- Metrics are aggregates and cannot reconstruct individual spans.
- Trace-derived service graphs may also be affected by sampling.
- Another trace from the same service is only a similar example, not the original trace.
- Without the original trace, you cannot conclusively verify the exact span ordering of the original request.

In incident reports, clearly state that the **original trace is no longer queryable** and separate conclusions backed by metrics/logs from details only a trace could prove.

## 17. Optimizing Sampling to Retain Critical Traces

Sampling policies should balance investigative goals and cost:

| Policy | Advantage | Risk/Limitation |
|---|---|---|
| Low head ratio | Cuts cost early, easy to operate | May drop rare error requests |
| High head ratio | Retains more traces | Raises ingest/storage costs |
| Tail keep errors | Retains most anomalous traces if full spans arrive | Collectors need buffers, routing, and capacity |
| Tail keep slow traces | Focuses on latency outliers | Must tune thresholds; may miss late spans |
| Tail + baseline sample | Captures both errors/slow and healthy baselines | More complex policies requiring monitoring |
| Fixed ratio sampling | Easier population estimation when ratio is steady | Needs accurate metadata/multipliers; unsuitable for biased policies |

### Look Beyond the Sampling Percentage

A “10%” policy may not retain exactly 10% per service/tenant when multiple policy branches, drop rules, parent-based decisions, or conditions interact. Verify:

- Sampler type and stage.
- Sampling decisions/attributes/tracestate.
- Policy precedence and fallbacks.
- Trace-ID-based collector routing for tail sampling.
- Export failures and late spans.
- Ratio of traces received in Tempo vs. traces started in apps.
- Whether metrics are generated before or after sampling.

### Set Explicit Goals

An operational policy might look like:

~~~text
Keep 100% of ERROR traces (provided tail sampler sees the full trace)
Keep traces with duration > 2s
Keep 5% baseline healthy traces
Separately monitor received, sampled, dropped spans, and export failures
~~~

Ratios and thresholds are lab examples. Measure live load, collector capacity, budgets, and compliance requirements before applying.

## 18. Dashboards for Monitoring Sampling and Trace Availability

Do not build dashboards solely to view traces. Monitor **creation, sampling, ingestion, storage, and querying**.

### Useful Metrics to Track

| Layer | Example Metrics/Signals | Question |
|---|---|---|
| SDK / Application | Spans started/exported, sampler decisions if instrumented | Is the app creating/exporting spans? |
| Collector | Accepted/refused/exported spans, tail sampling decision counts, queues/retries | Is the collector receiving and forwarding properly? |
| Tempo Distributor | `tempo_distributor_spans_received_total` | Is Tempo receiving spans? |
| Tempo Live-store | `tempo_live_store_traces_created_total` | Are new traces created in live-store? |
| Tempo storage | Block-builder/compactor errors, object storage availability | Are blocks written/compacted/retained properly? |
| Query path | Search/TraceQL errors, latency, timeouts | Are queries working? |
| Correlation | Links present/absent, failed lookups if instrumented | Do links target the right datasource/ID? |

Not every deployment exposes identical metrics. Use actual metrics/logs from your running version; never create panels for unverified metrics.

### RED Metrics Can Cover Full Traffic Even When Traces Are Tail-Sampled

When full-traffic RED metrics are needed, generate span metrics/service graphs **before the tail sampler** in the collector pipeline. Generating metrics inside Tempo after head sampling upstream covers only the sampled subset unless fixed-ratio sampling is recorded and scaled via supported mechanisms.

### Beware Running Two Metrics Generators

Generating span metrics in collectors while also enabling Tempo metrics-generator can create **two sets of similar series**, raising cardinality/costs and causing double counting if dashboards sum both. Pick one intentional generation path with clear naming/datasources/labels.

## 19. Troubleshooting: Trace Links Failing to Open or Appear

| Symptom | Possible Cause | Check |
|---|---|---|
| Exemplar click returns 404 | Trace sampled out/expired or wrong Tempo datasource | Exact trace ID query, datasource mapping, sampling/retention |
| Exemplars missing on panel | Prometheus exemplar storage/format/query type misconfigured | OpenMetrics, exemplar feature, Range query |
| Trace → Logs link missing | Loki datasource unselected or span tags empty | Tempo Trace to logs settings, span attributes |
| Trace → Logs opens No data | Time shifts too narrow, label mapping wrong, logs expired | Increase shift reasonably, verify Loki labels/time |
| Loki log line lacks Tempo link | Derived fields unconfigured | Loki Additional settings → Derived fields |
| Derived field links wrong trace ID | Wrong regex capture group or different field name | Test regex against sample log line |
| Only some services show links | Some services lack trace ID/tags or format differs | Standardize log schema, add derived fields |
| Log has trace ID yet Tempo finds nothing | Trace sampled/dropped/expired or un-ingested | Inspect collector/Tempo metrics and policy |
| TraceQL search returns empty | Wrong datasource/time range/attributes or trace gone | Exact ID, search builder, query inspector |
| Trace search times out | Broad query, backend/index/blocks or resource pressure | Narrow time range/selector, check backend |
| Trace-to-metrics link missing | Metrics datasource unselected or wrong tag mapping | Tempo Trace to metrics, span attributes |
| Trace-to-metrics opens No data | Metric labels/time range mismatch | Check query, shift, scrape/retention |
| Logs and traces skewed by seconds | Span/log timestamps misaligned | Adjust span time shifts |
| Link works only for Admin | Viewer lacks datasource/dashboard permissions | Check RBAC and datasource access |
| Trace shows partial spans | Export failures, late spans, tail sampler routing/wait | Collector logs, trace completeness, pipeline |
| Fresh trace not visible immediately | Ingest lag/live-store/block flush | Distributor, live-store, block-builder |
| Old trace missing | Block retention or block storage/query issue | Retention config, tenant overrides, compaction |
| Trace ID found in datasource A but not B | Wrong Tempo instance/tenant/region | Check UID, tenant, routing |
| Trace ID truncated | Regex, URL encoding, field extraction | Compare raw 32-hex value (if W3C) |
| Valid trace ID yet spans split across traces | Broken context propagation | Check traceparent inject/extract at service hops |

### Short Diagnostic Sequence

1. Verify raw trace ID and exact datasource.
2. Search exact ID directly in Tempo Explore.
3. If the query errors, resolve datasource/query/permission first.
4. If no results, check ingest metrics and collectors.
5. Verify sampling stage/policy.
6. Compare trace age against retention/tenant overrides.
7. Check live-store/block-builder/storage if recent or historical traces behave unusually.
8. Check correlation configs if traces exist yet links do not appear.
9. Use metrics/logs fallbacks and state limitations clearly.

## 20. Test Matrix for Sampling, Retention, and Correlation

| ID | Scenario | Trace Lookup | Metrics/Logs | Expected Conclusion |
|---|---|---|---|---|
| T01 | Trace kept and within retention | Found | Likely present | Link and lookup work |
| T02 | Head sampler dropped trace | Missing | May remain | Trace absent due to sampling if policy/decision proves it |
| T03 | Tail sampler dropped healthy trace | Missing | May remain | Policy keeps errors/slow, drops baseline |
| T04 | Trace once stored, expired past retention | Missing | May remain longer | Expired; do not call sampled out |
| T05 | Trace not yet exported to Tempo | Missing | Metrics/logs may exist | Check SDK/collector/export |
| T06 | Tempo ingest delay | May be missing yet | Metrics/logs present | Check distributor/live-store/block flush |
| T07 | Exemplar points to wrong datasource | Fails via link | Metric present | Correlation config failure |
| T08 | Exemplar points to sampled-out trace | Missing | Metric/exemplar present | Reference exists yet trace was not retained |
| T09 | Loki derived field regex wrong | Trace findable directly | Log has trace ID | Logs → Trace link failure |
| T10 | Tempo trace-to-logs tag mismatch | Trace present | Loki has logs | Span → Logs link failure |
| T11 | Span/log boundary skewed 1–2s | Trace present | Logs present | Adjust time shifts |
| T12 | Trace ID valid, span ID used by mistake | Missing | Logs have IDs | Fix ID type |
| T13 | Different tenants | Missing in current tenant | Present in other tenant | Scope/permission mismatch |
| T14 | Metrics generator runs after head sampling | Trace subset | Metric subset | Do not treat RED metrics as full traffic |
| T15 | Metrics generation before tail sampling | Trace subset | RED metrics may cover full population | Verify pipeline order |
| T16 | Broad query times out | Unclear | Present | Query failure, cannot conclude trace absent |

## 21. Lab: Diagnosing an Unopenable Trace ID

**Lab context:** Grafana has Prometheus, Loki, and Tempo data sources; a demo app emits metrics, logs with trace IDs, and OpenTelemetry traces. Learners must diagnose why a link from a metric exemplar or log line opens a Tempo page with no trace.

### Phase A — Verify Source and Format

1. Record Grafana version, Tempo/Loki/Prometheus datasource UIDs, and tenant if used.
2. Generate or pick a lab request with a 32-hex W3C trace ID.
3. Confirm the log line actually holds the trace ID, not a span ID.
4. Confirm trace context is injected/extracted across services.
5. Run an exact trace ID lookup in Tempo Explore and save results.

### Phase B — Trace-to-Logs and Logs-to-Trace

6. In Tempo datasource, configure Trace to logs pointing to the right Loki.
7. Map span resource attributes to actual Loki labels, e.g., `service.name → service_name`.
8. Start with `-2s/+2s` span time shifts if fitting lab data; open Logs for this span.
9. In Loki datasource, create a Derived field with a regex capture group matching `trace_id`.
10. Enable Internal link and pick Tempo datasource; test a log line with a valid ID.
11. Test a log line lacking trace ID or malformed; confirm links do not appear or build wrong values.

### Phase C — Exemplars from Prometheus

12. Confirm exporter/client library supports exemplars and Prometheus stores them.
13. Confirm OpenMetrics-compatible scraping in the lab environment.
14. Configure exemplar links in Prometheus datasource pointing to Tempo.
15. Open a Range query on Time series, enable exemplars, and click a marker.
16. Record the trace ID from the exemplar and run an independent exact lookup.

### Phase D — Simulate Sampling

17. Use a lab collector/SDK with a low head sampler ratio or a configured tail sampler policy; never alter production.
18. Generate one normal request and one error/high-latency request.
19. Observe sampler decisions and which traces arrive in Tempo.
20. Confirm metrics/logs can still record normal requests even when traces are absent.
21. If using tail sampling, confirm all spans of a trace route to the right decision point and collectors have sufficient capacity/wait.
22. Record sampling stage, ratio/policy, decision evidence, and test trace IDs.

### Phase E — Simulate Retention

23. Never shorten production retention. In an isolated environment, use an admin-approved backend/test tenant with short retention.
24. Record trace ingestion time and `block_retention`/tenant override settings.
25. After retention/compaction runs, try exact lookup of the older trace.
26. Compare against metrics/logs with longer retention (if provided in lab).
27. Explain why widening Grafana's time range does not restore deleted traces.

### Phase F — Fallback and Report

28. When traces are missing, inspect RED metrics by service/time range.
29. Search Loki logs by service, time range, request ID, or trace ID if logs remain.
30. Locate another trace with the same operation/status as an example, explicitly noting it is not the original trace.
31. Classify cause: sampling, retention, ingest/query, correlation, or undetermined.
32. Write a report with evidence and limitations; never assert a cause purely from No results.

### Evidence to Submit

| Item | PASS Criteria |
|---|---|
| Trace ID | Valid format and distinguishes trace ID/span ID |
| Datasource | Exact Tempo/Loki/Prometheus UIDs and tenants recorded |
| Direct lookup | Exact result or error captured from Explore |
| Sampling | Stage/policy/decision evidence provided, not inferred from 404 |
| Retention | Configuration/tenant override and data age documented |
| Ingest | Collector/distributor evidence included if needed |
| Trace-to-logs | Tempo target, tags, and time shifts accurate |
| Logs-to-trace | Loki derived field, regex, internal link accurate |
| Exemplars | Prometheus exemplar storage/format/link accurate |
| Fallback | Metrics/logs use same scope/time with stated limitations |
| Safety | Changes limited to lab; production retention/sampling untouched |
| Conclusion | Cause classified with evidence or marked undetermined |

## 22. Incident Note Template When a Trace Is Not Found

~~~text
Incident: [ID/title]
Observed at: [timestamp + timezone]
Service / environment / cluster: [scope]
Trace ID: [redacted or approved identifier]
Source link: [exemplar / Loki derived field / data link]
Grafana version: [version]
Tempo datasource UID / tenant: [scope]
Direct TraceQL lookup: [found / no result / error]
Trace ingestion evidence: [collector/distributor metrics/logs]
Sampling stage and policy: [SDK head / collector tail / none / unknown]
Sampling decision evidence: [record]
Trace age: [duration]
Tempo block retention / tenant override: [actual config or unknown]
Loki log availability: [yes/no/time range]
Prometheus metric availability: [yes/no/time range]
Correlation config: [tags / regex / time shifts / datasource]
Classification: [sampled out / expired / not ingested / query failure / correlation failure / unknown]
Fallback evidence: [metrics/logs/other trace]
Limitations: [what cannot be reconstructed]
Next action: [owner and follow-up]
~~~

### Example of a Solid Conclusion

> “Loki still has logs with `trace_id` and Prometheus retains request/error metrics between 10:00–10:15. Direct lookup on Tempo datasource `tempo-staging` returns no trace. Collector tail-sampling decision logs show this trace ID was dropped under the baseline policy. Therefore, this trace was sampled out; metrics/logs remain usable to confirm impacted timing and services, though this request's span tree cannot be reconstructed.”

### Example of an Under-Evidenced Conclusion

> “Tempo returned No results so the trace was sampled out.”

This statement fails to rule out retention, ingest failure, tenant mismatch, wrong ID, query errors, or link configuration. Mark **undetermined** until evidence exists.

## 23. Self-Check Questions

1. Distinguish sampling from retention by timing and effect on traces.
2. Why doesn't a log line containing a trace ID prove Tempo holds that trace?
3. At what stage does head sampling decide, and what limitation does it have with rare errors?
4. What conditions does tail sampling require to evaluate an entire trace?
5. Why can't a tail sampler retain a trace already dropped by an SDK head sampler?
6. What is an exemplar and how does it differ from trace storage?
7. What conditions must hold for Prometheus exemplar links to Tempo to work?
8. Why isn't a Prometheus Instant query suitable for viewing exemplars?
9. How do W3C Trace IDs and Span IDs differ in length and meaning?
10. What should be checked when a trace ID is truncated or regex fails to match?
11. How does a TraceQL exact ID query differ from Search by service/duration?
12. Why doesn't Search finding other traces for the same service prove the original trace ID exists?
13. Where is Tempo retention managed, and why shouldn't the default be treated as an SLA?
14. Why doesn't widening Grafana's time range restore retention-expired traces?
15. What does `tempo_distributor_spans_received_total` prove and not prove?
16. Why must Trace to logs and Loki Derived fields both be configured for two-way linking?
17. What problem do Span start/end time shifts help handle?
18. Why must tag mappings match Loki stream labels identically?
19. Why shouldn't trace ID be used as a regular Loki stream label?
20. Does Trace-to-metrics require Tempo metrics-generator?
21. How can a metrics-generator running after head sampling fail to represent full traffic?
22. Why can generating metrics before tail sampling retain RED metrics for all traffic?
23. When can a ratio-based sample multiplier apply, and why must it not be applied arbitrarily to tail sampling?
24. When a trace is gone, what can metrics/logs prove and what can they never reconstruct?

## 24. Checklist Before Concluding a Trace Is Lost

1. **Verify Trace ID:** exact trace ID, not span ID, not truncated/misencoded.
2. **Select right Tempo datasource and tenant:** do not guess from display names.
3. **Run exact lookup:** use Explore/TraceQL directly to separate link failure from trace absence.
4. **Read query errors:** No results differs from timeouts, permission denied, or datasource failures.
5. **Check context propagation:** `traceparent` inject/extract across services.
6. **Check ingestion:** collector export, Tempo distributor, live-store, and block-builder.
7. **Check sampling stages:** SDK/head/collector tail and policy decisions.
8. **Check actual retention:** global block retention, tenant overrides, Cloud policies, and archives.
9. **Separate sampled out from expired:** require policy evidence or retention/history, never just 404.
10. **Check exemplars:** OpenMetrics, exemplar storage, label names, and exact Tempo links.
11. **Check Trace to logs:** Loki datasource, time shifts, span tags, and custom queries.
12. **Check Logs to trace:** Loki Derived fields, regex captures, Internal links, and Tempo datasource.
13. **Check Trace to metrics:** datasource, tag mappings, metric labels, and time shifts.
14. **Do not index trace IDs recklessly:** avoid high stream cardinality in Loki.
15. **Use fallbacks properly:** metrics for aggregates, logs for recorded events, other traces for similar examples.
16. **State limitations clearly:** do not claim reconstructed spans/requests if the original trace is gone.
17. **Protect data:** redact IDs/PII/secrets in screenshots, URLs, and incident reports.
18. **Test in lab:** never modify production sampling/retention just to demonstrate a scenario.
19. **Record evidence:** source, time range, tenant, config, query, result, and classification.
20. **If lacking evidence, mark undetermined:** do not guess sampling or retention from a single link error.

**Key takeaway:** Sampling decides which traces are retained; retention decides how long stored traces survive; correlation decides whether Grafana can locate the exact trace from metrics/logs. A trace ID inside a log or exemplar is only a **pointer to data**, never a guarantee the target data still exists. When a trace fails to open, look it up directly in Tempo Explore, verify ingest/sampling/retention, and inspect link configurations. If the original trace is gone, rely on metrics and logs to continue investigating while clearly documenting details that cannot be reconstructed.

### Official References

- [Grafana Tempo — Sampling: head, tail and correlation implications](https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/tail-sampling/).
- [Grafana Tempo — Unable to find traces](https://grafana.com/docs/tempo/latest/troubleshooting/querying/unable-to-see-trace/).
- [Grafana Tempo — Configuration and block retention](https://grafana.com/docs/tempo/latest/configuration/).
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/).
- [Grafana — Troubleshoot Tempo correlation issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/).
- [Grafana — Configure trace to metrics correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/).
- [Grafana — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/).
- [Grafana — Write TraceQL queries and search by Trace ID](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/).
- [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/).
- [Grafana — Configure Prometheus exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).
- [Grafana Tempo — Choose where to generate metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/).
- [Grafana Tempo — Handling sampled traces in span metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/span-metrics/span-metrics-metrics-generator/).
