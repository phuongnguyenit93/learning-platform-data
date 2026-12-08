# Sampling, Cardinality, and Optimizing Observability Costs on Alibaba Cloud

## 1. Learning Objectives

When Java/Spring Boot applications run on Alibaba Cloud, enabling logs, metrics, and tracing helps teams detect faults and diagnose performance. However, collecting every event at maximum detail can drive storage and processing costs up rapidly with request volume, Pod count, and attribute count. Conversely, cutting telemetry blindly can leave teams without evidence during incidents.

In the **System Observability** chapter of the `CLOUD_PROVIDERS_ALIBABA` module, this lesson teaches how to balance **diagnostic value, visibility, and budget** when operating applications on ECS, ACK, databases, and Alibaba Cloud services. It focuses on three design levers: **sampling**, **cardinality** (distinct label/attribute value combinations), and **retention, indexing, and collection frequency policies**.

After this lesson, learners will be able to:

1. Distinguish trace sampling, log filtering/sampling, and metric aggregation or resolution tuning.
2. Choose head-based vs. tail-based trace sampling based on cost targets and error/slow-trace retention needs.
3. Explain why labels such as `user_id`, `request_id`, `trace_id`, `session_id`, or URLs with dynamic IDs explode metric cardinality.
4. Design metrics, structured logs, and traces that correlate cleanly without spawning excessive time series.
5. Build a process to measure observability costs across Alibaba Cloud Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), and CloudMonitor from actual usage.
6. Practice adjusting sampling, label bounds, and retention, then verify SLOs, alerts, and incident investigations still function.

The running example is an `order-api` Spring Boot service on ACK shipping logs to SLS and exporting metrics and distributed traces to an observability stack integrated with OpenTelemetry/ARMS. All sampling rates, volumes, and limits in this lesson are **illustrative assumptions**, not default quotas enforced by Alibaba Cloud.

## 2. Three Observability Signals and Three Cost Profiles

| Signal | Core content | Investigative value | Main cost-explosion risks |
| --- | --- | --- | --- |
| **Metrics** | Time-series numbers such as request count, error rate, p95 latency, CPU, memory | Trend detection, SLOs, alerts, capacity planning | Too many label combinations, huge series count, high write frequency |
| **Logs** | Detailed events, error messages, business state, and metadata | Inspect specific events, error context, and activity trails | High ingest volume, indexing too many fields, overly long retention |
| **Traces** | Span chains depicting a request's path across services | Spot slow steps, dependency failures, distributed bottlenecks | High spans/request, poorly tuned sampling, verbose attributes |

```mermaid
flowchart LR
    A[Spring Boot on ECS / ACK] --> B[Metrics]
    A --> C[Logs]
    A --> D[Traces]
    B --> E[ARMS / CloudMonitor / metric backend]
    C --> F[SLS: ingestion, index, retention]
    D --> G[OpenTelemetry Collector / ARMS tracing]
    E --> H[Dashboard / SLO / Alert]
    F --> I[Incident investigation]
    G --> I
    H --> I
    J[Trim labels, aggregation] -.-> B
    K[Log level, filter, TTL] -.-> C
    L[Head / tail sampling] -.-> D
```

Cost-saving levers vary by signal. **Traces** suit journey-level sampling; **logs** can be filtered by level/event type or sampled for repetitive records; **metrics** should generally keep full aggregated counts while trimming labels or scrape frequency when needed. Randomly sampling 10% of metric counters and treating them as total request counts corrupts alerts and error ratios unless properly calibrated.

Design principle: define the **operational questions to answer** before collecting data. For example, "when did 5xx spike?" favors full-coverage request/error metrics; "which request stalled on RDS?" favors traces carrying DB spans; "what exception message occurred?" favors error logs carrying `trace_id`.

## 3. What Is Sampling and How Does It Lose Information?

**Sampling** keeps a subset of observations to transmit/store instead of keeping everything. Sampling units vary: a whole **trace** of many spans, a single **log event**, or a **request**. Always specify the unit when saying "sample 10%."

Suppose a system receives `10,000 requests/minute`, averaging 8 spans per request. If you consistently sample **10% of traces** end-to-end, you expect roughly `1,000 traces/minute`, or around `8,000 spans/minute` assuming uniform span counts. If services apply inconsistent sampling decisions, traces fragment and become hard to diagnose.

Sampling reduces volume while affecting how data is interpreted:

- With uniform random sampling, a large enough sample estimates distributions, yet still carries statistical variance.
- If you bias toward keeping errors or slow traces, kept traces are **no longer naturally representative** of overall traffic.
- Once the SDK drops data, downstream systems cannot reconstruct it.
- An operational log may print a `trace_id` whose trace was not kept by sampling; be ready to investigate with logs and metrics when traces do not exist.

### 3.1. Separating Two Sampling Objectives

**Detection objective:** requires trustworthy metrics to spot outages/slowdowns, typically built from counters/histograms over **all** requests (or calibrated estimators). **Diagnostic objective:** requires enough detailed traces/logs to explain *why* a fault occurred. These two objectives can use different retention/sampling policies.

Example of statistical bias: out of 10,000 requests, 100 fail (`1%`) and 9,900 succeed. Keeping **100% of error traces** while keeping **10% of success traces** yields 100 error traces + roughly 990 success traces. The error ratio within stored traces is `100 / 1,090 ≈ 9.17%`, whereas the real error rate is `1%`. Therefore, **never compute system error rates directly from error-biased trace sets**. Measure error rates from unsampled request counters or well-defined complete sources.

## 4. Head-Based Trace Sampling

**Head-based sampling** decides whether to keep or drop a trace up front, usually at the entrypoint or SDK. For instance, OpenTelemetry's `parentbased_traceidratio` keeps roughly 10% of root traces while downstream spans honor the parent's sampling decision.

Advantages: cuts processing, network, and storage volume right at the source; simple configuration and predictable costs. Limitation: at decision time, the system **does not yet know** whether the request will eventually time out, fail, or run slowly. An interesting request dropped at the edge cannot be recovered downstream.

### 4.1. OpenTelemetry Java Agent Configuration Example

Assuming a JDK/framework-compatible Java agent and an internal OTLP Collector:

```bash
# Illustrative environment variables for the Java process; replace endpoint with real address.
export OTEL_SERVICE_NAME=order-api
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment=staging,service.version=1.2.0
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.monitoring.svc:4317
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-api.jar
```

`OTEL_TRACES_SAMPLER_ARG=0.10` illustrates a 10% root sampling rate. In practice, sampling may be managed via the Java agent/SDK, ARMS agent, or tracing backend; **keep a single authoritative sampler per trace flow** to avoid conflicting behavior. `OTEL_EXPORTER_OTLP_ENDPOINT` defaults to OTLP/gRPC when matched with protocol settings; for HTTP/protobuf, set the proper protocol and port. In production, enforce authentication, TLS, and approved network paths.

**Parent-based** sampling ensures participating services obey upstream decisions whenever W3C Trace Context/OTel headers propagate cleanly. If a hop drops `traceparent`, downstream services start fresh root traces with independent decisions, breaking end-to-end visibility. Verify context propagation across HTTP, queues, and async workers.

### 4.2. Choosing a Head-Sampling Rate

| Scenario | Suggestion |
| --- | --- |
| Low traffic where full tracing cost is acceptable | Keep 100% temporarily during labs or active analysis |
| High, steady traffic primarily tracking latency | Start with a low rate, monitor trace/span volume and representativeness |
| Rare yet critical errors | 1–5% head sampling risks missing errors; consider tail sampling or full error logs |
| Critical tenants or routes | Consider attribute-aware entrypoint sampling, avoiding uncontrolled personal IDs |

No single percentage (1%, 10%, or 100%) fits every system. If a request class has low total traffic, tiny sampling rates leave dashboards empty during incidents. Always record sample sizes and observation windows alongside statistics.

## 5. Tail-Based Trace Sampling

**Tail-based sampling** collects spans first, waits for the request journey to finish, and then decides whether to keep the trace based on outcomes such as `ERROR` status, latency exceeding a threshold, or a baseline random percentage for normal requests.

Example policy:

- Keep 100% of traces ending with `ERROR` status.
- Keep 100% of traces taking 1,000 ms or longer.
- Keep ~10% of remaining traces as a healthy baseline.

```mermaid
flowchart TD
    A[Collect spans of the same trace] --> B{Has error?}
    B -->|Yes| C[Keep trace]
    B -->|No| D{Latency >= 1000 ms?}
    D -->|Yes| C
    D -->|No| E{Matches baseline probability?}
    E -->|Yes| C
    E -->|No| F[Drop trace before backend]
```

Advantage: maximizes retention of error/slow traces while discarding low-value baseline noise. Trade-off: Collectors must **buffer spans in memory while waiting to decide**, consuming CPU/RAM and risking missing late-arriving spans. Across multiple Collector instances, trace-ID-based routing is mandatory so every span of a trace reaches the same decision node.

### 5.1. OpenTelemetry Collector Example

This is an **illustrative snippet** for Collectors supporting `tail_sampling`; complete configs depend on Collector version, receivers, exporters, and environment authentication:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 10
  batch: {}

exporters:
  otlp:
    endpoint: traces-backend.internal.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling, batch]
      exporters: [otlp]
```

These policies define **keep** rules: errors, slow traces, or baseline samples. The exporter endpoint is a placeholder; real backends require valid certificates, credentials, and permissions. Never expose `0.0.0.0:4317` to the public Internet. Size `num_traces`, `decision_wait`, and Collector CPU/RAM based on trace rate, spans/trace, and request duration. For very long workflows or delayed spans, `decision_wait: 10s` may be too short.

**Critical caveat:** if the Java SDK already dropped 90% of traces via head sampling, a tail Collector **cannot resurrect those dropped 90%**. For tail sampling to catch rare errors, spans must be emitted and forwarded to the decision tier (typically using `always_on` head sampling for that pipeline) before tail rules run. With multiple Collectors, verify topology and trace affinity rather than simply dropping the processor onto one node.

### 5.2. Head vs. Tail Sampling Comparison

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision point | When the trace starts | After buffering spans for a wait window |
| Cuts SDK egress traffic | Yes | Usually does not cut traffic reaching the decision Collector |
| Retains error/slow traces | Unpredictable before completion | Much better when policies and span arrivals are complete |
| Collector CPU/RAM | Generally lower | Higher due to buffering and policy evaluation |
| Multi-Collector coordination | Simpler when context propagates | Requires trace-affinity routing and overload protection |
| Best suited for | High traffic, simple tracing, tight budget | Investigating rare errors, long tails, deep diagnostics |

Do not confuse tail sampling with **adaptive sampling** managed automatically by commercial backends. In ARMS or Alibaba Cloud agents, naming and sampling controls can differ from OpenTelemetry Collector; verify actual versions and features before applying matching configs.

## 6. Log Sampling: Controlled Noise Reduction

Log sampling differs from trace sampling because the unit is a **log event** or **event group**. For example, `order-api` logs an `INFO` line on every successful request even though metrics already count all requests. Keeping 100% of those `INFO` lines for 30 days generates high volume with low diagnostic return.

A practical policy might look like:

| Log group | Illustrative policy | Rationale |
| --- | --- | --- |
| Repetitive library `DEBUG` | Off in production; enable temporarily under control | Cuts noise while preserving emergency debugging |
| Success-request `INFO` | Sample 10–20% or aggregate over time windows | No need to store every line when metrics cover counts |
| Abnormal `WARN` | Keep 100% or sample with clear justification | Spots early degradation |
| `ERROR` and exceptions | Usually keep 100%; deduplicate floods if overloaded | Essential for diagnosing rare bugs |
| Audit/security/transaction evidence | Keep per audit and legal rules; never sample arbitrarily | Missing one event breaks compliance evidence |

This is an example policy, not a universal rule. Certain `INFO` events record critical business state and must stay 100% intact. Classify by **event purpose**, not `level` alone.

### 6.1. Request-Consistent Log Sampling

If regular logs for a single request are sampled independently per line, investigations may see the start of a request without its ending. Use a deterministic sampling decision keyed on `request_id`/`trace_id` (stable hash) to keep or drop all routine logs of the same request together, while keeping **separate preservation rules for audit/error events**.

Application-level logic illustration:

```text
if event.category == AUDIT or event.level == ERROR:
    keep(event)
else if event.category == REQUEST_SUMMARY:
    keep_if_deterministic_sample(event.trace_id, sample_rate=0.20)
else if event.level == DEBUG:
    drop(event)
else:
    apply_policy_by_event_category(event)
```

This is **pseudocode**, not an SLS API. In production, filtering can run in the logger, OpenTelemetry Collector, or log pipeline. Filtering *after* SLS ingestion still incurs **ingestion** fees; to maximize savings, filter at the source or inside the collector before shipping.

### 6.2. Risks of Log Sampling

- Sampling application logs without full metrics weakens error-rate accuracy.
- Deduplicating repeated errors should record a `suppressed_count` or metric so incident frequency is not hidden.
- If a log is kept while its trace was sampled out, its `trace_id` remains useful yet cannot open a trace.
- Conditional sampling introduces **bias**: keeping only very slow logs skews average latency calculated from logs upward.
- Annotate log-level and sampling-rate changes on dashboards so drops in log volume are not mistaken for traffic drops.

## 7. Cardinality: How One Label Spawns Millions of Time Series

A label's **cardinality** is its count of distinct values; a **metric's cardinality** depends on actual label combinations emitted over an observation window. Each combination typically creates a distinct time series in the metric backend.

Example for `http_server_requests_seconds_count`:

| Label | Hypothetical value count |
| --- | ---: |
| `route` (normalized path) | 12 |
| `method` | 4 |
| `status_class` | 5 |
| `environment` | 3 |
| `region` | 2 |

Theoretical combination ceiling:

\[
12 \times 4 \times 5 \times 3 \times 2 = 1{,}440\ \text{label combinations}
\]

Not every combination occurs in practice—`GET` may never return certain codes—yet multiplication shows growth behavior. Adding `customer_id` with 100,000 values across the remaining labels raises the theoretical ceiling to **144,000,000 combinations**. That does not mean all exist immediately, yet signals severe design risk.

Common high-risk labels include `user_id`, `order_id`, `request_id`, `trace_id`, `email`, `ip_address`, `session_id`, raw URLs with dynamic IDs, and timestamps. `pod_name` also churns during ACK rollouts/scaling; keeping series too long across high Pod turnover inflates series count via *churn* even when concurrent Pods are few.

### 7.1. Churn vs. Instantaneous Cardinality

**Instantaneous cardinality** is the count of currently active series, whereas **series churn** is how many new series appear and disappear over time. Replacing 20 Pods per hour when each emits hundreds of series forces backends to index high volumes of new series even though only a few Pods run at once.

Monitor `active series`, `new series/hour`, distinct label value counts, and per-metric series breakdowns via ARMS/Prometheus backend statistics where supported. Never look only at application Pod CPU to declare cardinality safe.

### 7.2. Normalizing Paths in Java/Spring Boot

**Avoid raw URLs with dynamic IDs as metric labels:**

```text
route=/api/orders/712839
route=/api/orders/712840
route=/api/orders/712841
```

**Use route templates instead:**

```text
route=/api/orders/{orderId}
method=GET
status_class=2xx
```

In Spring Boot/Micrometer, prefer standard framework HTTP server instrumentation that supplies **URI templates** and bounded tags per version. Inspect actual exported metrics to confirm: custom middleware or reverse proxies can accidentally record raw URLs. Never put query strings holding tokens or personal data in labels.

### 7.3. Micrometer Example: Bounded Labels

The Java snippet below constrains labels to an explicit allowlist:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CheckoutMetrics {
    private final MeterRegistry registry;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String outcome, String region) {
        // Normalize label values before registering meters.
        String safeOutcome = "success".equals(outcome) ? "success" : "failure";
        String safeRegion = switch (region) {
            case "ap-southeast-1" -> "ap-southeast-1";
            case "cn-hangzhou" -> "cn-hangzhou";
            default -> "other";
        };

        Counter.builder("checkout.events")
            .tag("outcome", safeOutcome)
            .tag("region", safeRegion)
            .register(registry)
            .increment();
    }
}
```

`MeterRegistry` is normally Spring-injected; this snippet illustrates the normalization logic for a Spring-managed bean. The `region` allowlist is illustrative and must match real deployment regions. On older JDKs lacking `switch` expressions, use compatible Java syntax.

**Anti-pattern to avoid:**

```java
// Each orderId creates a separate time series: DO NOT DO THIS.
Counter.builder("checkout.events")
    .tag("order_id", orderId)
    .register(registry)
    .increment();
```

Put `order_id` inside **access-controlled structured logs or trace attributes** when individual order lookup is needed. Transaction metrics generally only need `outcome`, `payment_method` (small allowlist), `region`, and a standardized `operation`.

### 7.4. Histograms Multiply Cardinality

A request-duration histogram generates multiple buckets plus extra series (e.g., `*_bucket`, `*_sum`, `*_count` in Prometheus classic histograms). With `B` buckets, each label combination creates roughly `B + 2` series for that histogram. Thus, a high-cardinality label on a histogram costs far more than on a simple counter.

Backends store native/exponential histograms differently, so classic histogram math does not apply identically everywhere. Whenever changing buckets, SLO histograms, or exemplars, verify both quantile accuracy and total series created.

## 8. Reducing Cardinality While Keeping Diagnostic Power

| Issue | Recommended fix | Trade-off |
| --- | --- | --- |
| Metrics tagged with `user_id`/`order_id` | Drop from metrics; store in access-controlled logs/traces | ID-level lookups shift to logs/tracing |
| URL paths with dynamic IDs | Use route templates (`/orders/{id}`) | Loses per-ID granularity inside metrics |
| Continuously changing Pod names | Aggregate by deployment/service for SLOs; keep per-Pod only in short-TTL diagnostic views | Less long-term per-Pod history in rollups |
| Long error messages as labels | Use bounded `error_type`/error code sets | Must check logs for exact error strings |
| Histograms with excessive buckets | Place buckets around SLO thresholds and real distributions | Lower resolution in unprioritized ranges |
| Duplicate metrics from agents and apps | Assign owners and drop unused duplicates | May require updating dashboards/alerts using old names |
| Dynamic labels added by new SDKs | Enforce label-value policies and post-rollout cardinality dashboards | Needs oversight not to strip useful dimensions |

In OpenTelemetry, distinguish **resource attributes**, **span attributes**, and **metric attributes**: `service.instance.id` or `trace_id` belong on traces/logs, yet turn expensive if promoted onto every metric. Some backends automatically convert selected resource attributes into metric labels. Inspect actual conversion pipelines rather than assuming attributes are free.

Do not rely on naive caps like "at most 1,000 labels": the danger lies in **value combinations**, not label-key count. A metric with 3 keys each having 100,000 values explodes far worse than 10 boolean keys with 2 values each.

## 9. Optimizing SLS Logs: Indexing, Retention, and Volume

In Simple Log Service (SLS), Logstore costs depend on Logstore type, billing mode, ingested volume, indexing, storage, queries, and add-on features. **Filtering logs before SLS** cuts ingest; **selective indexing** cuts indexed volume; **shorter retention** cuts long-term storage. Each lever targets a different cost driver.

### 9.1. Index Only Fields You Truly Need

For `order-api` JSON logs, common queries filter by `service`, `level`, `route`, `status_code`, `latency_ms`, and `trace_id`. Define appropriate field indexes: `status_code` as long, `latency_ms` as double, `trace_id` as text; enable SQL Analytics only on fields actually used in `SELECT`/`GROUP BY` per Logstore configuration.

Avoid indexing full request payloads, verbose prose, or sensitive IDs without clear query demand. Excessive indexing adds cost and management complexity. Remember that **new indexes typically apply only to newly ingested logs**, requiring reindexing for historical searches. Measure both searchability and costs after edits.

### 9.2. Retention Matched to Operational Value

| Log type | Illustrative retention | Questions to verify |
| --- | --- | --- |
| Lab/test DEBUG | 1–3 days | Is anything needed after the lab ends? |
| Standard application INFO | 7–30 days | How far back do routine incident investigations look? |
| Production error logs | 30–90 days | Do post-release comparisons or business cycles require longer history? |
| Audit/security logs | Per organizational legal and compliance policies | Are immutable copies, strict RBAC, and evidence preservation needed? |

These figures are design examples, not legal standards or official SLAs. Certain audit streams must stay intact longer under security and legal sign-off.

Changing the **query time range** from 15 minutes to 7 days does not alter Logstore retention. Conversely, shortening retention purges older logs permanently—raising retention later will not restore them. Before lowering TTL, confirm historical lookup needs and OSS archival copies if applicable.

### 9.3. Cut Data at the Right Pipeline Stage

In an `application → collector → SLS` pipeline:

- **Cut at the application:** eliminate pointless DEBUG logs and cap payload sizes; saves app CPU, network, and ingest.
- **Cut at the collector:** filter/sample by event type and redact secrets before transmission; saves network/backend ingest while collector still spends compute.
- **Filter post-ingest in queries/dashboards:** eases human reading, yet **does not cut stored volume or ingest charges**.
- **Shorten retention / tune storage tiers:** lowers long-term storage charges per billing mode; expired events cannot be recovered.

For long-term analytics, evaluate shipping copies to OSS via supported shipping/export features. OSS storage, network transfer, post-archive queries, and security controls still carry costs; never assume cold storage is free.

## 10. Optimizing Metrics in ARMS and CloudMonitor

Depending on your architecture, workloads may use ARMS Application Monitoring, ARMS Managed Service for Prometheus, CloudMonitor, and OpenTelemetry/Micrometer components. Each product has **its own billing model, metric units, and sampling/retention controls**. General design rules:

1. Separate **SLO and alerting metrics** (request rate, error rate, latency, saturation) from temporary debugging metrics.
2. Prefer counters, gauges, and histograms with **low-cardinality labels** over event-level metrics carrying dynamic IDs.
3. Choose sensible scrape/collection intervals: longer intervals cut data points yet can smooth away brief bursts; never casually alter intervals backing critical alerts.
4. Keep `service`, `environment`, `region`, and `operation`/`route` as stable comparison dimensions; audit whether `pod`, `node`, or `instance_id` are actually needed by dashboards/alerts.
5. Inventory duplicate metrics: app instrumentation, sidecars, gateways, and exporters often emit overlapping measurements under different names.
6. Monitor `active time series`, series creation rate, sample ingestion rate, and real billing per metric/namespace/product where supported.

**Downsampling warning:** averaging CPU over 5 minutes suits capacity planning yet hides a 30-second burst. For request latency, averaging 1-minute p95 values **does not produce true hourly p95**; accurate long-window aggregation requires raw histograms/distributions. Never build SLOs from statistically invalid rollups.

## 11. Observability Cost Model and Numerical Examples

A simple planning model splits observability cost into:

\[
C_{total} = C_{logs} + C_{traces} + C_{metrics} + C_{compute} + C_{network} + C_{other}
\]

Items may be billed across multiple services: SLS Logstores, ARMS, CloudMonitor, ECS/ACK collector compute, long-term OSS storage, bandwidth, and dashboards/alerts. Never double-count an item already bundled in a billing plan.

### 11.1. Log Volume Reduction Example

Assume `order-api` emits 100 GB of logs/day composed of:

- `DEBUG`: 20 GB/day.
- Success-request `INFO`: 70 GB/day.
- Critical `WARN/ERROR/AUDIT`: 10 GB/day.

The team turns off DEBUG in production, samples success `INFO` at 20%, and keeps 100% of critical logs. New estimated daily ingest:

\[
0 + (70 \times 0.20) + 10 = 24\ \text{GB/day}
\]

Ingested log volume drops roughly `76%` in this example. With 30-day retention and steady traffic, **raw** stored volume drops from `100 × 30 = 3,000 GB` to roughly `24 × 30 = 720 GB`. This is purely logical math: compression, indexing, storage tiers, metadata overhead, query charges, collector compute, and billing modes all affect real invoices—**never assume your bill drops by exactly 76%**.

If certain `INFO` events record crucial business milestones, move them into the 100%-retained category before applying this filter. Use unsampled request counters for real transaction totals and keep audit logs under dedicated retention policies.

### 11.2. Trace Volume Reduction Example

Suppose a system handles `2,000,000 requests/day`, averaging 12 spans/request at 1.5 KB/span before overhead. Keeping everything yields:

\[
2{,}000{,}000 \times 12 \times 1.5\ \text{KB} = 36{,}000{,}000\ \text{KB/day}
\]

That equals roughly 36 GB/day (decimal `1 GB = 1,000,000 KB`). Applying 10% head sampling cuts SDK trace exports to roughly 3.6 GB/day **assuming uniform spans and sizes per request**. Tail sampling retaining extra errors/slow traces raises kept volume; Collector CPU/buffering and pre-decision network traffic must still be budgeted separately.

### 11.3. Simple Forecasting Formulas

| Input | Symbol | How to measure |
| --- | --- | --- |
| Requests per day | `R` | Unsampled request counters / gateway |
| Average spans per request | `S` | From complete traces, segmented by route |
| Average bytes per span | `B` | Exported bytes or backend telemetry stats |
| Trace retention rate | `p` | Kept traces / total traces reaching sampler |
| Log ingest per day | `L` | SLS ingestion metrics / billing |
| Retention days | `D` | Logstore / trace backend policy |
| Active time series | `T` | Metric backend cardinality stats |

With consistent head sampling, trace bytes `≈ R × S × B × p`. Steady-state raw log storage `≈ L × D`. Metrics further depend on `T`, scrape interval, histograms, labels, and backend pricing models. These formulas help **compare design options**; for dollar estimates, apply real regional unit rates, free quotas, and active billing modes.

## 12. Verifiable Optimization Workflow

Changing sampling or cardinality changes **detection and diagnostic coverage**, so establish baselines and verify impact before broad rollout.

1. **Inventory:** list SLS Projects/Logstores, ARMS/CloudMonitor workspaces, exporters, collectors, dashboards, alerts, and owners. Flag high-cardinality metric labels.
2. **Measure baseline over a representative load cycle:** daily log ingest GB, index/storage, trace/span counts, active series, p95 query latency, alert coverage, and actual bills, including peak traffic.
3. **Lock mandatory signals:** SLO metrics, exceptions, security/audit logs, and required business records; mark streams exempt from sampling.
4. **Propose small changes:** e.g., drop `order_id` from metrics, normalize `/orders/123` to `/orders/{id}`, turn off DEBUG, keep 20% routine INFO and 100% ERROR.
5. **Roll out to staging or canary:** check trace continuity, error counts, dashboards, alerts, and log query accuracy. Keep prior configs ready for rollback.
6. **Compare before/after under equal conditions:** normalize per request or traffic volume so a quiet day is not mistaken for savings.
7. **Assess risk:** do rare errors still have traces or logs? Do SLOs remain complete? Are audit trails intact? Do TTL/index edits affect historical queries?
8. **Controlled production release:** version configs, sampling rates, scope, change timestamp, and owner. Monitor for 24–72 hours or one natural traffic cycle.

### Effectiveness KPIs

| KPI | Formula / unit | Interpretation |
| --- | --- | --- |
| Log bytes/request | Ingest bytes / request count | Fair comparison normalized by traffic |
| Stored spans/request | Stored spans / request | Tracks trace retention under policy |
| Trace retention rate | Kept traces / eligible traces at sampler | Distinguishes root trace rate from span counts |
| Active time series | Active series count | Direct metric cardinality indicator |
| Series churn | New series / hour | Catches excessive Pod/label turnover |
| Cost per 1M requests | Observability spend / requests × 1,000,000 | Compares app releases and sampling configs |
| Alert detection coverage | % of test fault scenarios caught by alerts | Ensures cost cuts do not blind alerting |
| Investigation coverage | % of test failures with sufficient logs/traces/metrics for RCA | Validates diagnostic utility post-tuning |

**Never measure success solely by cutting GB.** A cheaper dashboard that drops error alerts or payment failure traces raises overall operational cost and risk.

## 13. Hands-On Practice with Spring Boot, ACK, ARMS, and SLS

**Lab goal:** build a small observability benchmark, reproduce high-cardinality series explosion, test head or tail sampling per design, trim INFO logs, and compare quality metrics against the pre-change baseline.

### 13.1. Environment Setup

1. Pick a test `order-api` service on ECS or ACK deployment isolated from production traffic.
2. Enable Micrometer/Spring Boot Actuator metrics targeting your team's metric backend (ARMS/CloudMonitor/Managed Prometheus as applicable).
3. Enable OpenTelemetry/ARMS tracing, ensuring `service.name`, `deployment.environment`, and `traceparent` propagate across at least two services.
4. Ship structured logs to a dedicated lab Standard Logstore in SLS, indexing queried fields (`service`, `level`, `route`, `status_code`, `trace_id`, `latency_ms`) with short retention and zero real user data.
5. Record region, ECS/pod specs, replica count, agent/collector versions, and billing mode for valid comparisons.

### 13.2. Measure Baseline

Generate controlled load covering three cases: successful `GET /orders/{id}`, simulated HTTP 500 errors, and requests slower than 1,000 ms. Run only in authorized test environments. Record **unsampled gateway or app request counts** as ground truth.

Capture:

```text
Baseline window:                 <15–60 minutes, measured>
Requests total:                  <...>
HTTP 5xx:                        <...>
P95/p99 latency:                 <...>
SLS ingest bytes:                <...>
SLS indexed bytes / storage:     <... if available>
Trace count / span count:        <...>
Metric active series:            <...>
New series per hour:             <...>
Collector CPU/RAM:               <...>
Corresponding observability cost:<... per available billing data>
```

### 13.3. Cardinality Experiment

In an isolated lab branch, emit a metric tagged with random `order_id` values and watch series counts climb. Replace it with `route=/api/orders/{id}` and bounded `outcome` values. Compare active series/churn over an identical duration and traffic pattern. **Never push experimental high-cardinality metrics into production**, as backends may suffer and incur significant charges.

### 13.4. Trace Sampling Experiment

Pick **one of two independent experiments**:

- **10% head sampling:** configure Java agent `parentbased_traceidratio`. Send the same request count, count retained traces, and verify some rare failing traces are absent while metric error rate stays accurate.
- **Tail sampling:** configure the Collector to receive all spans before deciding, keeping errors or slow traces plus 10% baseline. Verify trace affinity, Collector memory, trace export delay, and full-span completeness per trace.

Never put 10% head sampling in front of a tail sampler and claim the tail sampler keeps 100% of error traces. Report both the fraction of traces reaching the decision point and the final stored ratio.

### 13.5. Log Sampling and Retention Experiment

Retain 100% of errors/audits, turn off DEBUG, and trim success-request INFO (e.g., to 20%) at the app/collector before SLS. Compare log counts by `level`, ingested bytes, `trace_id` filtering, investigation speed, and alerts. Test TTL changes only in an isolated lab with disposable data, noting effects on older queries; never shorten production Logstore TTLs without formal approval.

### 13.6. Acceptance Criteria

The lab passes when:

- Metric request counters and error rates still reflect test traffic within measurable bounds.
- Series count drops noticeably after removing dynamic labels while route templates and outcomes still power dashboards.
- Trace/log sampling ratios match policy and are measured at the proper pipeline stage.
- At least one failing request is traced across metrics → logs → traces (when sampled), noting limitations when traces are unsampled.
- Before/after ingestion, retention, series counts, and cost estimates are reported with a rollback plan.

## 14. Common Operational Scenarios

| Symptom | Hypothesis | Investigation path |
| --- | --- | --- |
| Metric costs jump after a release | Added dynamic label, extra histogram buckets, or high series churn | Compare metric names, label values, and active series pre/post-deploy |
| Trace missing for a failing request | Head sampling dropped it or context broke | Check entrypoint sampler, `traceparent`, and Collector pipeline |
| Collector OOMs after enabling tail sampling | Oversized buffers or under-provisioned memory | Measure traces/s, spans/trace, `decision_wait`, `num_traces`, memory limiter, exporter pressure |
| Trace error rate exceeds gateway error rate | Keeping 100% errors and 10% successes introduces bias | Measure true rates using unsampled request counters |
| SLS log count drops after rollout | Changed log level/sampling or collector failure | Check sampling rates, ingestion metrics, and log shipper errors |
| Log bills stay high despite trimmed dashboards | Filtering at query time rather than pre-ingest/retention/index | Inspect where filtering occurs in the pipeline and check billing mode |
| Too many `route` metric values | Raw URLs or query strings recorded as tags | Normalize to path templates; audit SDK/agent and gateway |
| p95 looks artificially low after lowering scrape rate | Downsampling hid spikes or broken percentile math | Compare histograms/rates at SLO-appropriate resolution |
| Cannot open trace from log's `trace_id` | Trace was unsampled or retention expired | Fall back to logs/metrics; verify sampler ratio and trace retention |

## 15. Self-Check Questions

1. Why can 5% head sampling miss a very rare bug? What does tail sampling solve, and where does it add cost?
2. A system keeps 100% of error traces and 10% of success traces. Can you divide stored error traces by total stored traces to get the HTTP error rate? Explain the bias.
3. How do `route=/api/orders/123` and `route=/api/orders/{id}` differ in cardinality, and why does that difference matter even more on histograms?
4. Why should `trace_id`, `order_id`, and `email` never be attached to every metric, even though they help investigate individual incidents?
5. In the `log → collector → SLS` pipeline, at which stage must `INFO` filtering occur to reduce SLS ingestion volume directly?
6. If scrape interval increases from 15 seconds to 5 minutes, which types of alerts or SLOs can be degraded?
7. Why is lowering SLS retention from 90 days to 7 days risky and in need of audit review?
8. When ARMS or Managed Prometheus costs rise while HTTP traffic stays flat, which cardinality and churn metrics should you inspect?
9. Request volume doubled while log ingest rose 1.5x. Why inspect **log bytes/request** alongside total GB/day?
10. Propose a metrics, logs, and tracing policy for a payment service with audit requirements, low latency, and rare but critical failures.

## 16. Further Reading

- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): managing Logstores, indexes, retention, and applicable billing models.
- [Alibaba Cloud Application Real-Time Monitoring Service](https://www.alibabacloud.com/help/en/arms/): application monitoring, tracing, managed Prometheus, and metering/cost policies.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/): infrastructure metrics, alerting, and per-service collection options.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, parent-based sampling, and choosing samplers.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policy configuration, memory bounds, and tail-sampling prerequisites.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): meters, histograms, tags, and guidance on curbing cardinality in Java apps.

**Key takeaway:** Effective observability optimization starts by clarifying operational questions and non-negotiable signals. Keep baseline metrics accurate for detection, choose logs and traces selectively for diagnosis, keep high-cardinality IDs out of metric labels, and govern ingestion, indexing, and retention on Alibaba Cloud. Every data-reduction change must be verified against both **before/after cost** and **ability to detect and diagnose faults**.
