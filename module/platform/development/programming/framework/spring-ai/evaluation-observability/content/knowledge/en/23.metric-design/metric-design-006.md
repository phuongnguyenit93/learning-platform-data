# Designing Stable Labels and Bounding Cardinality

A Spring AI application can serve thousands of users, multiple models, many tools, and diverse RAG flows. When adding metrics, attaching attributes such as `user_id`, `conversation_id`, `order_id`, `tool_call_id`, `prompt`, or the user question to tags looks convenient: just filter the dashboard to find the exact request. In Prometheus, however, **every combination of metric name and all label values creates a distinct time series**. If every request generates a new value, the series count can explode, raising memory consumption, storage cost, scrape load, and operational complexity.

Good label/tag design must satisfy two goals simultaneously: **group enough to answer operational questions** while **keeping the number of value combinations bounded and stable**. Metrics summarize by group; traces, logs, and evaluation result stores hold details of each individual request/case. Separating these roles keeps dashboards useful without turning the metrics backend into an event database.

This lesson belongs to the **Metric Design** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance and fact-checking criteria, and RAG or tool-calling tests; while measuring metrics, traces, cost, and latency to identify causes of regressions across prompt, model, and pipeline versions. Stable labels are the foundation for comparing these numbers reliably.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what cardinality is and why a label with many values can cause time-series counts to grow rapidly.
2. Estimate cardinality from metric count, label keys, values per label, and series generated per meter.
3. Distinguish Micrometer tags from Prometheus labels and understand how they identify time series.
4. Design a stable label taxonomy for model, tool, RAG, evaluator, outcome, and error class.
5. Separate bounded grouping dimensions from identifying/request-specific data that belongs in traces or logs.
6. Normalize input values via allowlists, mappings, and `other`/`unknown` fallbacks.
7. Use Micrometer `MeterFilter` as an extra guardrail and understand its limitations.
8. Calculate the impact of histogram buckets, tag combinations, version labels, and label churn.
9. Write PromQL that aggregates properly by labels without losing denominators or mixing semantics.
10. Design a cardinality budget, tests, and a migration process when taxonomies evolve.

## 2. What Is Cardinality?

In Prometheus, a **time series** is uniquely identified by the metric name and the complete set of labels with their corresponding values.

Example:

~~~text
app_ai_tool_execution_duration_seconds_count{
  tool_family="retrieval",
  outcome="success",
  region="ap-southeast"
}
~~~

Changing `tool_family` to `order` yields a different series. Keeping the name and other labels while changing `outcome` from `success` to `timeout` also yields a different series.

**Metric cardinality** is the number of distinct series a metric can produce or is currently producing. Cardinality can increase due to:

- Adding a new label.
- Adding new values to an existing label.
- Multiplying combinations across multiple label values.
- Histograms or Summaries generating multiple sample series per label combination.
- Label values changing continuously per request, user, or business record.

### 2.1. A Small Example

Suppose metric `app.ai.request.completed` has two labels:

| Label | Possible values | Value count |
| --- | --- | ---: |
| `route_family` | chat, rag, tool | 3 |
| `outcome` | success, error, timeout | 3 |

Maximum combinations:

\[
3\times 3=9
\]

Under this design, the metric has at most 9 series if all combinations occur.

If we add `region` with 4 values:

\[
3\times 3\times 4=36
\]

If we also add `user_id` with 100,000 values:

\[
3\times 3\times 4\times 100,000=3,600,000
\]

A single metric can now spawn millions of potential series. This is why **unique IDs must never be used as labels**.

### 2.2. Estimation Formula

For a metric with independent labels, estimate maximum combinations as:

\[
C_{\text{labels}}=\prod_{i=1}^{n}V_i
\]

Where \(V_i\) is the number of possible values for the i-th label.

This is a conservative upper bound. Not every combination is guaranteed to appear; some dimensions may be correlated. However, system design should be based on **potential combinations**, not on hoping real traffic will never hit them.

### 2.3. Cardinality Is Not Just Label Key Count

A metric with 8 label keys each having 2 values can produce fewer series than a metric with 2 keys where one key holds hundreds of thousands of IDs. The number of keys is only part of it; **value counts and combinations** determine cardinality.

Adding a label does not always multiply active series by the full new value count if not all combinations appear, yet the upper bound generally grows multiplicatively. Estimate before introducing any new dimension to production dashboards.

## 3. Why Is High Cardinality Harmful?

Prometheus must manage metadata, samples, indexes, and data chunks for every series. High cardinality can cause:

1. **Increased RAM:** many active series must be tracked in memory.
2. **Increased storage usage:** each series generates samples across scrapes and retention.
3. **Higher scrape and ingestion load:** exporters, networks, and Prometheus process larger payloads.
4. **Slower query times:** PromQL must select and aggregate more series.
5. **Higher label churn:** continuously changing values create new series while leaving old ones around during retention.
6. **Operational fragility:** dashboards, alerts, and resource limits become unpredictable.
7. **Privacy risk:** IDs or sensitive payloads may be exposed in metrics systems with broad access.

### 3.1. Example of Scrape Impact

Suppose there are 200,000 active series scraped every 15 seconds:

\[
\frac{60}{15}\times 200,000=800,000
\]

Prometheus ingests roughly **800,000 samples per minute** from that target alone, before counting other targets, extra histograms, or additional generated series. If series grow to 2 million, ingestion load scales accordingly.

This calculation only estimates sample rate; actual storage also depends on compression, label lengths, retention, scrape failures, and implementation details.

### 3.2. Cardinality Differs from Churn

- **Cardinality:** the number of distinct series existing within a scope.
- **Churn:** the rate at which new series appear and old series stop being scraped.

A metric with moderate active cardinality that creates a new label on every request can generate massive churn. For example, putting a new Git SHA into `prompt_version` on every build constantly turns over series even if few versions run simultaneously.

Do not only cap active series; control **the lifecycle and rate of change of label values** as well.

## 4. Micrometer Tags and Prometheus Labels

In Micrometer, grouping dimensions are called **tags**. When exported to Prometheus, they become **labels**.

Example:

~~~java
Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .tag("outcome", "success")
        .register(registry);
~~~

A possible Prometheus series is:

~~~text
app_ai_tool_execution_duration_seconds_count{
  tool_family="retrieval",
  outcome="success"
}
~~~

The metric name plus the entire label/value set identifies the series. **Label ordering does not create a different series**; changing one label value creates a different series.

### 4.1. Stable Label Keys

Label keys should:

- Be clearly named, `snake_case`, and consistent.
- Represent a single grouping dimension.
- Carry the same meaning across all instances and versions.
- Not be renamed differently by different teams.
- Never embed per-request data.

Examples of good key names:

~~~text
component
model_family
tool_family
route_family
case_type
outcome
error_class
limiter_source
region
environment
~~~

Avoid vague keys like `name`, `type`, `value`, `data`, or `info` without concrete definitions.

### 4.2. Stable Label Values

Values should:

- Be lowercase and drawn from a governed set.
- Follow a clear taxonomy.
- Never embed timestamps, IDs, request payloads, or exception messages.
- Define rules for missing/unrecognized data.
- Stay consistent across versions.

Examples:

~~~text
outcome = success | error | timeout | rate_limited | cancelled
component = model | tool | retrieval | evaluator
case_type = rag | tool | multi_turn | no_tool | other
~~~

Do not produce `Success`, `SUCCESS`, `success ` (trailing space), and `success-v2` for the same concept. Normalize values at the instrumentation point.

## 5. Which Labels to Use and Which to Avoid?

### 5.1. Bounded-Cardinality Labels

The following dimensions are generally suitable when values are controlled:

| Label | Example values | Reason |
| --- | --- | --- |
| `component` | model, tool, retrieval, evaluator | Bounded number of components |
| `outcome` | success, error, timeout, cancelled | Stable taxonomy |
| `error_class` | validation, auth, provider, transient, business, other | Root-cause groups |
| `tool_family` | retrieval, order, payment, other | Managed tool categories |
| `model_family` | chat_standard, chat_fast, embedding, other | Intentional model groups |
| `case_type` | rag, tool, multi_turn, no_tool | Evaluation case categories |
| `limiter_source` | application, provider, retriever, tool_backend | Rate-limiter source |
| `limit_type` | rpm, tpm, concurrency, tenant_quota | Quota type |
| `environment` | dev, staging, production | Deployment environment |
| `region` | ap_southeast, eu_west, us_east | Bounded infrastructure regions |

Even these dimensions require bounds. If `tool_family` were taken directly from user-registered plugins, values could grow unbounded; map them into a bounded category list.

### 5.2. Labels You Should Normally Avoid

| Value | Why it is dangerous | Better place |
| --- | --- | --- |
| `user_id` | Each user creates new series | Access-controlled traces/logs |
| `tenant_id` | Can have thousands/millions of tenants | `tenant_tier` or bounded cohort |
| `conversation_id` | Each conversation is a new value | Traces and conversation store |
| `request_id` | Nearly unique per request | Trace/span or log |
| `trace_id`, `span_id` | Extremely high-cardinality IDs | Traces and exemplars if supported |
| `order_id` | Individual business record | Audit/business database |
| `tool_call_id` | Different on every call | Trace event |
| `case_id`, `run_id` | Unique per case/run | Evaluation result store |
| `document_id`, `chunk_id` | Can be vast numbers of docs/chunks | Retrieval trace/result |
| `raw_prompt`, `query` | Nearly infinite values, potentially sensitive | Prompt store, protected trace/log |
| `exception_message` | Content varies per request | Bounded `error_class` |
| `timestamp`, `date_time` | Every instant creates new series | Sample timestamp already exists |

**Principle:** if a value can vary per request or per business record, do not put it in metric labels.

### 5.3. Tenants and Users: Use Cohorts Instead of IDs

If you need segmentation by customer group, use a bounded dimension such as:

~~~text
tenant_tier = free | standard | enterprise
traffic_class = interactive | batch | internal
customer_region = apac | emea | americas | other
~~~

Do not use actual tenant IDs as labels. If a specific enterprise customer needs investigation, use logs/traces or properly authorized aggregate reports. Never sacrifice the entire metrics system just to query one tenant.

## 6. Histogram and Summary Cardinality

A Timer with a histogram typically exports many series per label combination: buckets, `_count`, `_sum`, and possibly extra series depending on the registry.

Suppose a histogram has:

- 12 bucket series (including `+Inf`).
- 1 `_count` series.
- 1 `_sum` series.

That totals roughly **14 series per label combination**, before extra series.

If the labels have:

| Label | Value count |
| --- | ---: |
| `tool_family` | 5 |
| `outcome` | 5 |
| `region` | 3 |
| `model_family` | 4 |

Combinations:

\[
5\times 5\times 3\times 4=300
\]

Estimated histogram series:

\[
300\times(12+1+1)=4,200
\]

If we add `user_id` with 50,000 values:

\[
5\times5\times3\times4\times50,000\times14
=210,000,000
\]

This is a theoretical upper bound if all combinations appear, demonstrating why histogram + ID label is a dangerous combination.

### 6.1. Bucket Count Multiplies Series Count

Increasing buckets to sharpen p95/p99 resolution also multiplies series per label combination. Before enabling a histogram:

1. Identify the percentile or SLO question to answer.
2. Pick enough buckets around critical thresholds.
3. Estimate label combinations.
4. Compute total series per meter.
5. Verify scrape size and resources in staging.

Do not enable histograms on every metric just because the API supports it.

### 6.2. Summaries Can Also Emit Multiple Series

`DistributionSummary`/Timer can emit `_count`, `_sum`, histogram buckets, or percentiles depending on configuration and registry. Count the **actual sample series** produced by your exporter; never multiply label combinations alone and assume that is the total series count.

## 7. Designing a Label Taxonomy for Spring AI

A good taxonomy for a Spring AI application needs enough dimensions to distinguish processing layers while keeping per-request details out of metrics.

### 7.1. Foundational Taxonomy

| Label key | Suggested value set | Applies to |
| --- | --- | --- |
| `component` | model, tool, retrieval, memory, evaluator, application | Pipeline layer |
| `operation` | chat, embedding, tool_call, search, grade | Bounded operation type |
| `outcome` | success, error, timeout, rate_limited, cancelled | Execution outcome |
| `error_class` | validation, auth, provider, backend, transient, business, other | Error group |
| `model_family` | Application-managed model groups | Model latency/usage |
| `tool_family` | retrieval, order, payment, other | Tool latency/calls |
| `case_type` | rag, tool, multi_turn, no_tool, other | Evaluation cases |
| `verdict` | pass, fail, inconclusive | Oracle/evaluator |
| `source_family` | policy, knowledge, orders, other | RAG sources |
| `limiter_source` | application, provider, retriever, tool_backend | Rate-limit source |
| `limit_type` | rpm, tpm, concurrency, tenant_quota, queue_capacity | Limit type |

Not every metric needs every label. A model request Timer does not need `tool_family`; a fact-check Counter does not need `region` if dashboards do not slice by region.

### 7.2. Model Version and Prompt Version

You may need to slice by model/prompt version during rollouts, provided values are controlled:

- `model_family` can be `chat_standard`, `chat_fast`, `embedding`.
- `model_release` can be `release_a`, `release_b` if concurrent releases are bounded and retention-scoped.
- `prompt_variant` can be `baseline`, `grounded_v2`, `tool_guard_v3`.

Avoid:

- A new Git SHA or build ID on every deploy unless directly needed in metrics.
- Full prompt text.
- Prompt hashes for every minor edit.
- Arbitrary user-supplied model IDs.

For detailed per-run evaluation analysis, store `prompt_version`, `model_version`, `dataset_version`, and `evaluator_version` in the **evaluation result store**. Keep bounded rollout dimensions in production metrics only when genuinely needed for dashboard comparison.

### 7.3. Datasets and Case IDs

`case_type` values like `rag`, `tool`, `multi_turn` are generally appropriate. `dataset_version` can grow in cardinality over time; use it only if active versions stay bounded and cohort dashboards need it. `case_id` and `run_id` are unsuitable as labels because nearly every sample creates a new value.

For offline reports, emit metrics per **evaluation batch** if needed and export detailed results from the report store rather than pushing every case/run ID into long-lived Prometheus series.

## 8. `other`, `unknown`, and `not_applicable`

Label normalization needs rules for values outside the taxonomy. Never pass raw input straight into tags.

### 8.1. Distinguishing the Three Values

| Value | Meaning | Example |
| --- | --- | --- |
| `other` | Data exists, but specific type is outside the tracked allowlist | New tool not yet categorized |
| `unknown` | Value cannot be determined due to missing or failing source | Provider did not return model family |
| `not_applicable` | Dimension does not apply to this event | `tool_family` on a model-only event |

Not every metric needs all three. Pick an appropriate set and stay consistent. If `other` spikes suddenly, the taxonomy may need updating; if `unknown` spikes, instrumentation or upstream metadata may be missing.

### 8.2. Do Not Create New Values from Error Strings

Never use full exception messages as labels. Strings containing class names, URLs, timeout values, and request data can differ on every failure.

Map them to a bounded group:

~~~text
error_class = timeout
~~~

Exception class details, messages, stack traces, and dependency endpoints belong in access-controlled logs/traces. Metrics retain only stable root-cause groups.

### 8.3. Do Not Turn Missing Values into Arbitrary Empty Strings

Empty or missing label values may be handled differently across exporters; more importantly, readers cannot tell whether data was missing or not applicable. Normalize to one of the predefined taxonomy values.

## 9. Normalizing Labels at the Instrumentation Boundary

The best approach is **allowlisting permitted values**. Rather than scattering ad-hoc raw string checks everywhere, build a shared mapper.

Example:

~~~java
import java.util.Locale;

public enum ToolFamily {
    RETRIEVAL("retrieval"),
    ORDER("order"),
    PAYMENT("payment"),
    OTHER("other");

    private final String tagValue;

    ToolFamily(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }

    public static ToolFamily from(String raw) {
        if (raw == null) {
            return OTHER;
        }
        return switch (raw.trim().toLowerCase(Locale.ROOT)) {
            case "retrieval", "search_policy", "search_knowledge" ->
                    RETRIEVAL;
            case "order", "get_order_status" -> ORDER;
            case "payment", "refund_order" -> PAYMENT;
            default -> OTHER;
        };
    }
}
~~~

An outcome taxonomy can be represented similarly:

~~~java
public enum MetricOutcome {
    SUCCESS("success"),
    ERROR("error"),
    TIMEOUT("timeout"),
    RATE_LIMITED("rate_limited"),
    CANCELLED("cancelled");

    private final String tagValue;

    MetricOutcome(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

When recording:

~~~java
Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", ToolFamily.from(rawToolName).tagValue())
        .tag("outcome", MetricOutcome.TIMEOUT.tagValue())
        .register(registry)
        .record(Duration.ofSeconds(2));
~~~

### 9.1. Why Normalize Before Creating the Meter?

- Every part of the application uses the exact same taxonomy.
- Unknown values do not spawn arbitrary series.
- Mappings can be unit-tested independently.
- Callers do not have to remember trimming or case-normalization.
- You can monitor the rate falling into `other` to spot emerging categories.

### 9.2. Do Not Normalize by Truncating Strings

A dangerous shortcut is taking the first 20 characters of a prompt or exception as a label. Even with bounded length, the number of distinct strings remains huge and can leak sensitive data. **Bounding string length is not bounding cardinality**.

## 10. `MeterFilter`: Protecting the Registry When Tags Exceed Limits

Micrometer supports `MeterFilter` to enforce policies when meters are registered. You can cap the number of distinct tag values for a metric name prefix.

Spring Boot configuration example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricFilters() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "app.ai.",
                        "tool_family",
                        8,
                        MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "app.ai.",
                        "outcome",
                        8,
                        MeterFilter.deny()));
    }
}
~~~

This filter caps the number of distinct values for a tag key within the chosen prefix. When the limit is exceeded, the fallback filter governs behavior; e.g. `MeterFilter.deny()` rejects new violating meters.

**This is a safety guardrail, not your primary taxonomy.** If you let thousands of user IDs flow into a tag hoping the filter will save the system, meters past the cap get dropped and observability data is lost. Normalize at the recording site first, and use filters to catch violations.

### 10.1. Caps Do Not Replace Allowlists

A filter only caps the count of values; it does not know which values are semantically valid. For example, `tool_family` capped at 8 values could still accept `customer_123`, `customer_124`... until the cap fills up. Whichever values register first occupy the slots, creating order-dependent behavior.

Proper workflow:

1. Allowlist/mapping in code.
2. Filter at registry as a guardrail.
3. Monitor `other`/`unknown` rates and denied meters.
4. Review taxonomy when new values appear.

### 10.2. Common Tags Also Multiply Cardinality

Common tags can add `service`, `environment`, `region`, or `cluster` to every meter. Use only bounded, managed values. A common `region` tag with 4 values multiplies total series across every metric nearly fourfold.

Do not attach a deployment ID that changes every build as a common tag across all metrics unless you truly need every release isolated as separate series.

### 10.3. Metric Relabeling Does Not Replace Source Normalization

Prometheus can use metric relabeling to drop or rewrite labels before storing samples in TSDB. While this reduces stored series, **Prometheus still has to scrape and process the full exporter payload**. It does not stop the application from allocating high-cardinality meters and does not prevent sensitive data exposure on the scrape endpoint.

Prefer normalizing and dropping unnecessary labels right at instrumentation. Use relabeling as a secondary control in the collection pipeline, not as the main fix for raw IDs or prompt labels.

## 11. Estimating a Cardinality Budget

Before adding labels to a metric, build an estimation table.

Example for a tool execution Timer:

| Label | Expected values | Notes |
| --- | ---: | --- |
| `tool_family` | 4 | retrieval, order, payment, other |
| `outcome` | 5 | success, error, timeout, rate_limited, cancelled |
| `region` | 3 | deployment regions |
| `model_family` | 4 | Keep only if tool latency truly needs model slicing |

Maximum:

\[
4\times5\times3\times4=240\text{ label combinations}
\]

With a 12-bucket histogram + `_count` + `_sum`, estimated:

\[
240\times14=3,360\text{ series}
\]

If tool latency does not need breakdown by model family, drop that label:

\[
4\times5\times3\times14=840\text{ series}
\]

A single unnecessary label can quadruple cardinality. Ask **which dashboard or alert needs this dimension?** If there is no concrete answer, do not add it.

### 11.1. Per-Service Cardinality Budget

A team can set internal budgets:

| Scope | Illustrative budget example |
| --- | --- |
| One simple Counter | Under 100 series |
| One histogram Timer | Under 1,000–3,000 series |
| One service | Under 50,000 active series |
| One cohort dimension | Under 5–10 values |

These figures are **not hard technical limits of Prometheus**. Real budgets depend on RAM, retention, scrape interval, target count, metric count, backend, and query load. Use these numbers as internal review thresholds, then validate via load testing.

### 11.2. Series Budget vs. Sample Budget

A cardinality budget controls series count. Sample ingestion also depends on scrape interval and target count. For example, 20,000 series scraped every 15 seconds generate ~80,000 samples/minute. Tightening scrape interval from 30 seconds to 5 seconds multiplies samples per minute by six even with unchanged cardinality.

Manage separately:

- Active series.
- Series churn.
- Samples ingested per second.
- Histogram bucket count.
- Scrape interval.
- Retention and disk usage.

## 12. Keeping Labels Stable Across Versions and Rollouts

Labels are part of a time series' identity. Changing a value or key creates a different series, even if the metric name stays unchanged.

### 12.1. Changing a Taxonomy Value

Old version:

~~~text
outcome="throttled"
~~~

New version:

~~~text
outcome="rate_limited"
~~~

Prometheus treats these as two separate series. Queries and dashboards filtering only `throttled` stop seeing new data.

Before changing:

1. Verify whether old and new semantics are truly equivalent.
2. Update the metric dictionary, dashboards, and alerts.
3. If compatibility is required, run a time-boxed transition period.
4. Never emit two different labels simultaneously for the same event if that causes double-counting.
5. Set a retirement date for the old series.

### 12.2. Prompt/Model Version Labels

If dashboards need A/B rollout comparisons, you can use a bounded tag like `prompt_variant=baseline|grounded_v2`. Keep active cohorts bounded and plan when to retire them.

Avoid:

- A new `prompt_hash` on every edit.
- A new `git_commit` on every deploy across every meter.
- Per-container `model_instance_id`.
- `deployment_timestamp` as a label.

Detailed build, commit, and prompt version metadata belong in release metadata, traces, or evaluation reports. If using version labels for rollout analysis, use **bounded release groups**, never unbounded IDs.

### 12.3. Blue/Green and Canary

When running two cohorts side by side:

~~~text
deployment_cohort = stable | canary
~~~

This is a bounded dimension useful for comparing error rates/latency during rollout. Once rollout ends, canary series stop being scraped; that is normal. You do not need per-pod IDs as labels to monitor a canary.

## 13. Metrics Are Not Where Per-Request Data Lives

Metrics answer aggregate questions: how many requests failed, what is p95, which model family uses the most tokens, which tool family times out. When you need to know **which request**, **which prompt**, **which case ID**, or **which document**, use traces/logs/evaluation stores.

### 13.1. Division of Responsibilities

| System | What it stores | Typical query |
| --- | --- | --- |
| **Metrics** | Counts, sums, distributions, and aggregate states | p95 by `tool_family`; error rate by `model_family` |
| **Traces** | Spans and step relationships within one request | Why was task A123 slow? |
| **Logs** | Detailed events and exceptions | What error did the backend return? |
| **Evaluation store** | Dataset, case/run ID, prompt/model/rubric versions, verdict, and evidence | Which cases FAILED after changing the prompt? |
| **Business database/audit** | Authoritative business state | Did the refund operation finish? |

### 13.2. Using Exemplars to Link Metrics with Traces

Some backends and instrumentation support **exemplars**: metric samples can attach a trace context reference so operators can jump from a point on a histogram to a representative trace.

Exemplars are not regular labels:

- They do not create a new time series per trace ID.
- `trace_id` must still never be added to the label set.
- They require backend, exporter, and tracing integration support.
- Not every sample has an exemplar; sampling and config govern attachment.

If exemplars are unavailable, use trace links in logs or the evaluation result store. Never add a `trace_id` label as a substitute.

### 13.3. Example Investigation

A dashboard shows tool execution p95 rising for `tool_family=order` and `outcome=timeout`. Metrics pinpoint that the **order tool group** has a timeout tail. Investigators open representative traces or logs to see:

1. Which tool did the dispatcher pick?
2. When did the handler start and what was the deadline?
3. Which backend connect/read span was slow?
4. Were there retries or queued requests?
5. What state does the operation ID have in the source of truth?

Detailed IDs live in traces/audits; metrics hold only `tool_family` and `outcome`.

## 14. PromQL: Aggregating Over Stable Labels

Suppose a metric has series with labels:

~~~text
app_ai_attempt_completed_attempts_total{
  component="model",
  outcome="timeout",
  model_family="chat_fast"
}
~~~

### 14.1. Error Rate by Component

~~~promql
sum by (component) (
  rate(app_ai_attempt_completed_attempts_total{
    outcome=~"error|timeout|cancelled"
  }[5m])
)
/
sum by (component) (
  rate(app_ai_attempt_completed_attempts_total[5m])
)
~~~

The result is the unsuccessful attempt ratio by `component` per the chosen `outcome` definition. To treat `rate_limited` as an error, add it to the selector; to track it separately, keep another panel.

### 14.2. Timeout Rate by Model Family

~~~promql
sum by (model_family) (
  rate(app_ai_attempt_completed_attempts_total{outcome="timeout"}[5m])
)
/
sum by (model_family) (
  rate(app_ai_attempt_completed_attempts_total[5m])
)
~~~

Never add `request_id` to `by(...)`; doing so creates a result series per request and recreates the cardinality problem inside query results.

### 14.3. Tool Latency p95 by Family

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

Keep `le` so Prometheus understands buckets; keep `tool_family` to compare groups. There is no need to group by `tool_call_id`, `order_id`, or `trace_id`.

### 14.4. Mean Relevance Score by Case Type

If scores are recorded via `DistributionSummary` and the exporter emits `_sum`/`_count`:

~~~promql
sum by (case_type) (
  rate(app_ai_eval_relevance_score_sum[15m])
)
/
sum by (case_type) (
  rate(app_ai_eval_relevance_score_count[15m])
)
~~~

The result is mean score by `case_type`. Compare only with the same rubric, score range, and sample definition. Never add `case_id` to labels to inspect a single case; check the evaluation store.

### 14.5. `other` Ratio to Detect Taxonomy Drift

~~~promql
sum(rate(app_ai_tool_execution_completed_calls_total{tool_family="other"}[15m]))
/
sum(rate(app_ai_tool_execution_completed_calls_total[15m]))
~~~

If the `other` ratio spikes suddenly, the application may have started emitting a new tool family or the mapping broke. This metric catches taxonomy drift without creating series for every unknown tool name.

This query assumes the application has a logical Counter for completed tool executions with `baseUnit` `calls`; the corresponding suffixed series name must be verified via Prometheus scrape for your registry version.

### 14.6. Zero Denominators

If there are no samples in the window, the ratio may be undefined. Dashboards should display **N/A/no data**, rather than defaulting to 0% or 100%. Avoid fallbacks that make missing telemetry look like a healthy state.

## 15. Migrating Labels Without Breaking Dashboards

Changing a taxonomy may be necessary when adding a tool family, renaming an outcome, or normalizing model groups. Because label values form part of time-series identity, migrations must be treated as telemetry contract changes.

### 15.1. Adding a New Value

Suppose the current `tool_family` taxonomy is:

~~~text
retrieval | order | payment | other
~~~

The application is adding a `shipping` tool family. Workflow:

1. Determine whether `shipping` is a stable business category or just a single tool's name.
2. Estimate label combinations and histogram impact.
3. Add `shipping` to the enum/mapping in the same release.
4. Update the metric dictionary and dashboards if dedicated analysis is needed.
5. Ensure instances not yet on the same version still map values consistently.
6. Monitor the `other` ratio before and after deploy.

Avoid having one instance map `shipping` to `other` while another emits `shipping` if you want consistent series comparison during rollout.

### 15.2. Renaming a Label Key

For example, renaming `route` to `route_family`. This is not just a Java rename; it changes the label set at the backend. Old queries will not see the new series.

To migrate safely:

- Update queries/dashboards/alerts in the same change wave.
- If backend and registry permit, you can run a time-boxed transition window with non-double-counting rules.
- Verify both schemas in staging.
- Set a sunset date for the old schema.
- Remove legacy compatibility once dashboards/alerts have migrated.

Avoid emitting two meters with identical semantics simultaneously just to keep an old dashboard alive if doing so doubles counts or cardinality. If a transition period is needed, document clearly which source is canonical in each phase.

### 15.3. Merging Old Values into a New Taxonomy

Suppose older versions emitted:

~~~text
tool_name="search_policy"
tool_name="search_knowledge"
tool_name="search_contract"
~~~

The new taxonomy wants to consolidate them into:

~~~text
tool_family="retrieval"
~~~

This is a shift from **tool identity** to **tool family**. Old data cannot turn into new data automatically without losing detail. You should:

1. Pick a new metric name if observation semantics changed.
2. Record the exact start date of data under the new taxonomy.
3. Update dashboards and reports so the two series are not stitched together as one identical distribution.
4. Keep detailed tool names in traces/logs or the evaluation store if still needed for investigations.

### 15.4. Prompt Variants and Canaries

A rollout might use:

~~~text
prompt_variant="baseline"
prompt_variant="grounded_v2"
~~~

Once testing finishes, retire the old variant and keep detailed results in the evaluation report. Never set `prompt_variant` to full prompt text or unbounded hashes. For offline evaluation, per-run/per-version reports are usually better suited than long-lived production metrics.

## 16. Privacy and Sensitive Data in Labels

Cardinality is not the only risk. Labels can appear in dashboards, alerts, APIs, and telemetry storage with broader access controls than business systems.

Never put into labels:

- Names, emails, phone numbers, or user-identifying details.
- User IDs, tenant IDs, or account IDs if they can identify individuals/organizations.
- Prompt text, user questions, retrieved documents, or answers.
- Order IDs, payment IDs, operation IDs, or transaction codes.
- API keys, credentials, access tokens, or secrets.
- Exception messages that may contain URLs, queries, or request payloads.

### 16.1. Use Cohorts and Classifications

Instead of `tenant_id`, use `tenant_tier` or `traffic_class` if business segmentation is needed. Instead of raw prompts, use bounded `prompt_variant`. Instead of error messages, use `error_class`. Instead of `document_id`, use `source_family`.

These groups still require privacy and cardinality reviews; a cohort could inadvertently reveal information if only one customer falls into that tier.

### 16.2. Hashing IDs Does Not Solve Cardinality

Hashing user IDs or conversation IDs does not reduce the number of distinct values. If each original ID is unique, its hash is virtually unique too. Hashes can also become linkable against other data sources.

**Never use hashing as a substitute for allowlisting.** Keep IDs in protected traces/logs/audits and emit only bounded groups in metrics.

## 17. Monitoring Cardinality Itself and Label Drift

Label design needs self-monitoring. A clean taxonomy today can break when a new plugin, provider, or code path feeds raw values into instrumentation.

### 17.1. Signals to Watch

| Signal | What does it detect? | Action |
| --- | --- | --- |
| Active series by job/service | Total cardinality rising | Find metrics/labels spawning series |
| Series churn | Values constantly changing | Check version, timestamp, ID labels |
| Samples ingested/sec | Rising scrape load | Review scrape interval and histograms |
| Ratio of `tool_family=other` | New tool or broken mapping | Review taxonomy |
| Ratio of `model_family=unknown` | Missing metadata or parser bug | Fix metadata source |
| Meters denied by `MeterFilter` | Tag value cap exceeded | Check raw tags and mapping |
| Label values per key | One dimension spawning new values | Trace the source generating values |
| Histogram series count | Buckets/labels multiplying cardinality | Review histogram configuration |

### 17.2. Checking from Prometheus

Prometheus exposes internal metrics for series counts, samples, and TSDB activity; exact names and availability depend on version. You can use internal metrics such as:

~~~promql
prometheus_tsdb_head_series
~~~

to observe the series count in Prometheus's head block if exposed in your running version. You can also inspect:

~~~promql
scrape_samples_post_metric_relabeling
~~~

to observe sample counts after metric relabeling per target. These internal metrics **do not replace finding which series caused cardinality**; they only indicate scale or anomalies. Verify actual internal metric names on your running Prometheus endpoint.

### 17.3. Finding Abnormal Label Values

When cardinality rises:

1. Identify the job/service with growing active series.
2. List new or fast-growing metric families.
3. Inspect the label keys with the most distinct values.
4. Look for values resembling IDs, timestamps, hashes, or free-form text.
5. Trace back to the instrumentation code registering the meter.
6. Normalize values, remove unnecessary labels, and roll out a migration.

Do not merely raise Prometheus limits or add RAM before locating the source of the series explosion. Doing so delays the outage while leaving the root cause intact.

## 18. Testing Taxonomy and Cardinality

Labels are part of your data contract. Test mappings and series impact before merging instrumentation.

### 18.1. Unit Tests for Mapping

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ToolFamilyTest {

    @Test
    void mapsKnownToolNamesToStableFamilies() {
        assertEquals("retrieval",
                ToolFamily.from("search_policy").tagValue());
        assertEquals("order",
                ToolFamily.from("get_order_status").tagValue());
        assertEquals("payment",
                ToolFamily.from("refund_order").tagValue());
    }

    @Test
    void mapsUnknownAndNullValuesToOther() {
        assertEquals("other",
                ToolFamily.from("new_dynamic_plugin").tagValue());
        assertEquals("other",
                ToolFamily.from(null).tagValue());
    }
}
~~~

This test verifies raw tool names do not become new tag values outside the taxonomy.

### 18.2. Checking `MeterRegistry`

With `SimpleMeterRegistry`, record several distinct tool names belonging to the same family and verify only the expected meters/tags exist:

~~~java
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();

Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family",
                ToolFamily.from("get_order_status").tagValue())
        .tag("outcome", "success")
        .register(registry)
        .record(Duration.ofMillis(100));
Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family",
                ToolFamily.from("read_order_history").tagValue())
        .tag("outcome", "success")
        .register(registry)
        .record(Duration.ofMillis(120));
Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family",
                ToolFamily.from("plugin_tool_generated_123").tagValue())
        .tag("outcome", "error")
        .register(registry)
        .record(Duration.ofMillis(200));

var orderTimer = registry.find(
                "app.ai.tool.execution.duration")
        .tag("tool_family", "order")
        .timer();
var otherTimer = registry.find(
                "app.ai.tool.execution.duration")
        .tag("tool_family", "other")
        .timer();

assertEquals(2, orderTimer.count());
assertEquals(1, otherTimer.count());
~~~

This snippet uses the `ToolFamily` enum defined in Section 9. Adjust imports and packages to match your actual project structure.

### 18.3. Checking Combinatorial Cardinality

Create a fixture with:

- 4 tool families.
- 5 outcomes.
- 3 regions.

The upper bound is 60 label combinations for a simple meter. Verify the registry emits only allowlisted values and no `user_id`, `request_id`, or `trace_id`.

If a 12-bucket histogram plus count/sum is enabled, estimate 60 × 14 = 840 series for this metric, before any registry auxiliary series.

### 18.4. Testing `MeterFilter`

Test the filter against a configured registry to verify:

1. Valid values still register properly.
2. New values outside the mapping resolve to `other` before reaching the registry.
3. If code tries to register too many distinct values for a tag, the filter applies the configured deny behavior.
4. Denials are logged/observed in test environments so metrics are never lost silently.

### 18.5. Checking Post-Exporter Schema

If using a Prometheus registry:

- Capture scrape text after recording fixtures.
- Verify actual series names and labels.
- Confirm no IDs or sensitive content appear.
- Count sample series emitted for histograms.
- Diff schemas before and after taxonomy changes.

`SimpleMeterRegistry` checks Micrometer logic but does not prove Prometheus naming conventions or exported series counts. You need an exporter integration test for that.

## 19. Hands-On Exercise

**Context:** A Spring AI application has a `ChatClient`, an order lookup tool, a refund tool, a policy retriever, and a relevance/fact-checking evaluator. The operations team wants to analyze error rates, latency, token usage, and quality by group while keeping Prometheus stable as new models/tools are added.

### Part A — Classify Labels

For each attribute below, decide whether it should be a metric label, a trace/log attribute, or evaluation metadata:

1. `component` = model/tool/retrieval/evaluator.
2. `outcome` = success/error/timeout.
3. `tool_call_id`.
4. `tool_family` = order/payment/retrieval.
5. Raw tool name self-registered by a plugin.
6. `prompt_variant` = baseline/grounded_v2.
7. `prompt_hash`.
8. `case_type` = rag/tool/multi_turn.
9. `case_id` and `run_id`.
10. `tenant_tier` and `tenant_id`.
11. `error_class` and `exception_message`.
12. `trace_id` and `region`.

Justify each choice using **expected value count**, query goals, and privacy risks.

### Part B — Compute Cardinality

A histogram Timer has:

- `tool_family`: 4 values.
- `outcome`: 5 values.
- `region`: 3 values.
- `model_family`: 4 values.
- 12 bucket series, one `_count`, and one `_sum`.

1. Compute maximum label combinations.
2. Compute estimated histogram series.
3. Remove `model_family` if unnecessary and recompute.
4. Add `user_id` with 50,000 values and compute the new upper bound.
5. Explain why these are estimates and why actual series must still be verified.

**Quick check answers:** 4 × 5 × 3 × 4 = **240 combinations**; 240 × 14 = **3,360 series**. Without `model_family`: 4 × 5 × 3 × 14 = **840 series**. Adding `user_id`: 240 × 50,000 × 14 = **168,000,000 series**.

### Part C — Build a Taxonomy

1. Define values for `component`, `outcome`, `error_class`, `tool_family`, `model_family`, `case_type`, and `verdict`.
2. Create a mapping from raw tool names to `tool_family`.
3. Map provider model identifiers to `model_family`.
4. Map exception categories to `error_class`.
5. Define `other`, `unknown`, and `not_applicable`.
6. Write unit tests verifying every raw input outside the allowlist maps to a fallback.

### Part D — Verify `MeterFilter` and Exporter

1. Create a Timer with `tool_family` and `outcome` labels.
2. Configure `MeterFilter.maximumAllowableTags` for `tool_family`.
3. Attempt to register many distinct tag values and verify behavior past the cap.
4. Use a Prometheus registry to inspect actual scrape output.
5. Enable histograms and count emitted sample series by bucket count.
6. Verify no `user_id`, `trace_id`, prompt, or exception message appears in labels.

### Part E — Migration and Dashboards

1. Rename `outcome` `throttled` to `rate_limited`. Write a dashboard and alert migration plan.
2. Add `tool_family` `shipping`. Recompute cardinality and update mappings.
3. Run a canary with `prompt_variant` `baseline` and `grounded_v2`. Decide when to retire the old label.
4. Write PromQL for error rate by `component` and p95 by `tool_family`.
5. Propose panels tracking active series, series churn, and `other` ratio.
6. Specify which details belong in traces/evaluation stores instead of metrics.

### Self-Check Questions

- Which components uniquely identify a time series?
- Why can adding one label with 10 values multiply series nearly tenfold?
- Why do histograms raise cardinality compared to a simple Counter?
- Why does hashing user IDs still produce high cardinality?
- How does `other` differ from `unknown` and `not_applicable`?
- When can `model_family` or `prompt_variant` be reasonable labels?
- Why should a Git SHA usually not be a common tag on every metric?
- Can `MeterFilter` replace an allowlist?
- Why does changing a label value create a new series even if the metric name stays unchanged?
- When should exemplars be used instead of a `trace_id` label?
- How do you detect taxonomy drift via the `other` ratio?
- Why should metrics never be used to look up an individual `case_id`?

## 20. Key Takeaways

1. **A time series is identified by metric name plus the entire label set.** Every distinct value combination creates a separate series.
2. **Cardinality grows as the product of label dimensions.** Never assess risk by label key count alone.
3. **Histograms multiply series per label combination.** Bucket count, `_count`, `_sum`, and auxiliary series must all fit within budget.
4. **Labels must follow a bounded, stable taxonomy.** Use governed `component`, `outcome`, `tool_family`, `model_family`, `case_type`, and `error_class`.
5. **Never put IDs or request content into metric labels.** `user_id`, `tenant_id`, `trace_id`, `case_id`, prompts, and exception messages belong in traces/logs/evaluation stores.
6. **Normalize with an allowlist before recording meters.** Map unexpected values to `other` or `unknown` instead of creating arbitrary series.
7. **`MeterFilter` is a safety guardrail.** It does not replace mapping and can cause meters to be denied if taxonomies are uncontrolled.
8. **Cardinality budgets must account for buckets, common tags, and rollout dimensions.** Monitor active series, churn, and sample ingestion.
9. **Changing labels is a telemetry contract change.** Plan dashboard/alert migrations and time-boxed compatibility rules.
10. **Metrics and traces complement each other.** Metrics aggregate by group; traces/logs/evaluation stores hold detailed evidence for individual requests and cases.

## References

- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric and label naming rules.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): time series, metric names, and label sets.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): designing metrics and managing cardinality.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): buckets, count, sum, and histogram impact.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, label matching, and aggregation.
- [Micrometer Reference — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, tags, registries, and naming.
- [Micrometer Reference — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): filtering and capping meters/tag values.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram configuration and cardinality trade-offs.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, common tags, and Actuator metrics.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing `ChatClient`, models, and tools in Spring AI.
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars): linking metric samples with trace context.

**Version note:** `MeterFilter` APIs, naming conventions, series counts for Timer/DistributionSummary, and exemplar support depend on Micrometer, Prometheus client, Spring Boot, and backend versions. `app.ai` names in this lesson are self-defined examples. Before implementing, verify APIs for your exact version, actual scrape output, and your environment's cardinality budget.
