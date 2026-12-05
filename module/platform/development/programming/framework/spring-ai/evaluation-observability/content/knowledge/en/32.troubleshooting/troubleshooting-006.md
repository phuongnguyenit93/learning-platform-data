# Cardinality Spikes from Labels Containing Identifiers or Dynamic Content

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a time series is uniquely identified by a metric name and its full label set.
2. Estimate the impact of label value counts and label combinations on cardinality.
3. Detect unbounded labels such as user ID, session ID, trace ID, request ID, document ID, prompts, or dynamic URLs.
4. Distinguish low-cardinality and high-cardinality values in Micrometer Observation/Spring AI.
5. Design bounded metric dimensions, keep request identifiers in traces/logs, and use exemplars where appropriate.
6. Use `MeterFilter` as a safety guardrail and understand the limits of filters, relabeling, and scrape limits.
7. Diagnose cardinality via PromQL, Prometheus self-metrics, and registry inspection.
8. Plan remediation, testing, and cardinality budgets for Spring AI applications.

## 1. Symptom: Time Series Count Grows Rapidly

A Spring AI application starts with only a few thousand time series. After adding metrics for RAG, `ChatModel`, and `VectorStore`, the series count jumps into the millions. Prometheus consumes excessive RAM, scrapes slow down, compaction gets heavy, the remote write backlog grows, and dashboard queries become progressively slower.

The common cause is placing per-request varying values into labels:

- `user_id`, `tenant_id`, `conversation_id`, `session_id`.
- `request_id`, `invocation_id`, `trace_id`, `span_id`.
- `document_id`, `chunk_id`, `vector_id`, unbounded collection keys.
- Raw prompts, questions, retrieved text, tool arguments.
- Full URLs containing path parameters or query strings.
- SQL statements, exception messages, error details.
- Model or tool names taken arbitrarily from input.
- Timestamps, UUIDs, or hashes that are nearly unique per request.

Every new label combination can create a new time series. As traffic increases, the series count scales not only with the number of metrics, but also with the distinct values of each label.

**High cardinality is a problem of time series combination counts, not simply how many labels a metric has.** A metric with few labels where one label holds millions of values can still create millions of series.

### 1.1. How Is a Time Series Identified?

In Prometheus, a time series is identified by the metric name and the set of label/value pairs. For example:

~~~text
app_ai_tokens_total{
  provider="provider-a",
  model="chat-small",
  operation="answer",
  direction="input"
}
~~~

Whenever one label value changes, the new combination can create a new series. For example, adding request ID:

~~~text
app_ai_tokens_total{
  provider="provider-a",
  model="chat-small",
  operation="answer",
  direction="input",
  request_id="req-001"
}

app_ai_tokens_total{
  provider="provider-a",
  model="chat-small",
  operation="answer",
  direction="input",
  request_id="req-002"
}
~~~

Two requests performing the exact same operation have created two separate series. If every request has a unique ID, series grow nearly linearly with request count.

### 1.2. Cardinality Is Not the Number of Labels

| Metric | Labels | Potential Cardinality |
|---|---|---:|
| Request count | `method`, `route`, `status` | Low if values are normalized |
| Token usage | `provider`, `model`, `operation`, `direction` | Low if using bounded aliases |
| Token usage | `provider`, `model`, `request_id` | Grows with request count |
| Retrieval | `store`, `operation`, `outcome` | Low if categories are finite |
| Retrieval | `store`, `document_id`, `query_text` | Can be extreme or virtually unbounded |

A metric with 5 labels is not inherently bad. What matters is how many values each label can take and the resulting number of actual combinations.

## 2. Estimating Cardinality Before Deployment

### 2.1. Estimation Formula

For a single metric, the maximum possible combinations can be estimated as the product of each label's value count:

~~~text
possible_series ≈
  metric_families
  × cardinality(label_1)
  × cardinality(label_2)
  × ...
  × cardinality(label_n)
~~~

This is an approximate upper bound; not every combination necessarily occurs. However, just one unbounded label can cause that upper bound to explode rapidly.

### 2.2. RAG Example

Suppose a token metric has these dimensions:

| Label | Expected Value Count |
|---|---:|
| `provider` | 3 |
| `model` | 4 |
| `operation` | 6 |
| `outcome` | 4 |
| `environment` | 3 |

Maximum combinations:

~~~text
3 × 4 × 6 × 4 × 3 = 864 series
~~~

If a `request_id` label with 100,000 values is added within the same retention window:

~~~text
864 × 100,000 = 86,400,000 series
~~~

This example shows how a single dynamic identifier can change data scale by many orders of magnitude. Keeping request IDs in traces or log correlation remains useful; putting them into metric labels is almost never needed.

### 2.3. Histograms Multiply Series Counts

Histograms create multiple bucket series in addition to sum/count series. Each label combination gets its own full set of buckets. Thus:

~~~text
histogram_series ≈
  label_combinations × (bucket_series + sum_series + count_series)
~~~

Bucket count depends on configuration and how the exporter represents histograms. If a histogram has many buckets and adds a request ID label, the multiplicative effect grows rapidly.

Timers can export count/sum/max and histogram buckets depending on configuration. Never compute series counts for a counter alone and apply that number to all metrics.

### 2.4. Setting a Cardinality Budget

Before adding a metric, document:

- Metric name and operational purpose.
- Allowed label list.
- Expected maximum value count for each label.
- Maximum series combinations.
- Bucket count if it is a histogram.
- Expected rate of new series creation per day/hour.
- Which dashboard/alert actually needs that dimension.

A label should only exist if it enables grouping, comparison, or triggering a specific action. If a value is only useful for looking up a single request, put it in traces/logs or an access-controlled ledger.

## 3. Dangerous Labels in Spring AI Applications

### 3.1. Request and User Identifiers

Do not put the following values into metric tags:

- `user_id`, `account_id`, `tenant_id`.
- `conversation_id`, `session_id`.
- `request_id`, `invocation_id`, `evaluation_run_id`.
- `trace_id`, `span_id`.
- Provider request IDs if each request gets a unique value.

These identifiers are useful for investigating a single call, not as stable aggregation dimensions. In particular, `trace_id` can be unique for almost every request.

If per-tenant comparison is needed, consider grouping by plan/tier/region or a managed classification set. If a tenant dimension is mandatory, evaluate actual cardinality, retention, tenant growth, and budget; never assume tenant ID is safe by default.

### 3.2. User Content and Prompts

Do not use the following values as metric labels:

- Raw prompts or questions.
- Retrieved document content.
- Document titles or chunk text.
- Tool arguments or tool results.
- SQL/query strings.
- Exception messages or stack traces.
- URL query strings.

Beyond cardinality, these values can contain personal data, secrets, or proprietary content. Metrics are often retained longer, accessed by wider groups, and aggregated more broadly than traces/logs.

If content analysis is needed, use a controlled evaluation dataset, trace span attributes governed by a redaction policy, or a specialized store with appropriate ACLs/retention. Never turn content into labels just because a dashboard wants a filter.

### 3.3. Dynamic URLs

Do not attach full paths containing IDs:

~~~text
uri="/documents/8f4a.../chunks/0192"
~~~

Normalize to a route template:

~~~text
uri="/documents/{documentId}/chunks/{chunkId}"
~~~

With Spring MVC/WebFlux, prefer the framework-provided route pattern/template instead of raw request URIs. For custom APIs, normalize routes where the metric is recorded.

### 3.4. Model and Tool Names

Model names typically have a finite value set if the application uses configured aliases:

~~~text
model="chat-small"
model="chat-large"
model="embedding-v2"
~~~

However, if arbitrary model names are accepted from requests or users can enter model IDs freely, cardinality can grow unchecked. Normalize models to registered aliases.

Tool names should likewise come from a configured tool list. Do not use tool arguments or model-generated tool names as metric tags without an allowlist.

### 3.5. Errors and Status

Never use exception messages as labels because every error may contain different IDs, URLs, SQL, or payloads. Use a bounded set of error categories:

- `timeout`.
- `rate_limited`.
- `authentication`.
- `invalid_request`.
- `provider_unavailable`.
- `internal_error`.

Likewise, `outcome` should be a bounded set such as `success`/`error`/`cancelled`; never put exception classes combined with messages or stack traces into tags.

## 4. Low-Cardinality and High-Cardinality in Micrometer Observation

Micrometer Observation distinguishes key-values by intended use:

- **Low-cardinality values:** suitable as metric dimensions/tags and can also appear in tracing.
- **High-cardinality values:** intended for trace/span context and should not become metric dimensions.

This is a critical boundary when instrumenting Spring AI.

### 4.1. Observation Example with Safe Dimensions

~~~java
Observation.createNotStarted("app.rag.retrieve", registry)
        .lowCardinalityKeyValue("vector.store", "pgvector")
        .lowCardinalityKeyValue("operation", "query")
        .lowCardinalityKeyValue("outcome", "success")
        .observe(() -> vectorStore.similaritySearch(request));
~~~

These values should come from configuration or an enum with a finite value set. If multiple backends exist, use aliases like `pgvector`, `redis`, or `opensearch` rather than connection URLs or dynamic cluster names.

### 4.2. Invocation Reference in Traces

If there is an operational reason to correlate a specific invocation, an opaque reference can be added as a high-cardinality Observation value per policy:

~~~java
Observation.createNotStarted("app.rag.retrieve", registry)
        .lowCardinalityKeyValue("vector.store", "pgvector")
        .lowCardinalityKeyValue("operation", "query")
        .highCardinalityKeyValue("invocation.ref", opaqueInvocationRef)
        .observe(() -> vectorStore.similaritySearch(request));
~~~

High-cardinality values may appear in span attributes depending on the tracing handler. They are not automatically privacy-safe. Use only opaque identifiers containing no PII/secrets, and enforce access control and retention on the trace backend.

Do not place prompts, document contents, or user identities into high-cardinality values without an approved requirement and matching safeguards.

### 4.3. Do Not Confuse High-Cardinality with Free

Putting IDs into traces instead of metrics avoids creating vast numbers of time series, yet trace storage still carries cost and data risks. High-cardinality does not mean permission to record arbitrary data. Apply selective attributes, redaction, and sampling.

### 4.4. Spring AI Observation Conventions

Spring AI uses Observations for components such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore` according to the version's instrumentation. When extending conventions:

1. Inspect existing key-values emitted by the adapter.
2. Classify each field as low-cardinality or high-cardinality.
3. Put in low-cardinality only operation, provider/model alias, store alias, outcome, and bounded categories.
4. Put in high-cardinality only necessary, controlled trace correlation keys.
5. Never copy queries, prompts, documents, or tool payloads into metric tags.
6. Test resulting meter IDs and span attributes after convention changes.

Observation names, keys, and default behavior can change across Spring AI versions/adapters. Consult documentation for your exact dependency; do not assume every `VectorStore`/provider emits the exact same tag set.

## 5. Designing Bounded Metric Dimensions

### 5.1. An Appropriate Dimension Set for Token Usage

Example:

| Dimension | Allowed Values |
|---|---|
| `provider` | `provider-a`, `provider-b`, `provider-c` |
| `model` | `chat-small`, `chat-large`, `embedding-v2` |
| `operation` | `rewrite`, `embedding`, `answer`, `tool_followup` |
| `direction` | `input`, `output` |
| `outcome` | `success`, `error`, `cancelled` |
| `environment` | `dev`, `staging`, `prod` |

These categories can be managed in configuration and reviewed whenever a new model/provider is added.

### 5.2. Appropriate Dimensions for VectorStore

| Dimension | Example |
|---|---|
| `store` | `pgvector`, `redis`, `opensearch` |
| `operation` | `query`, `add`, `delete` |
| `outcome` | `success`, `error` |
| `query_type` | `similarity`, `hybrid`, `metadata_filter` |
| `result_bucket` | `zero`, `one_to_five`, `six_to_twenty`, `over_twenty` |

Never use document IDs, raw queries, filter JSON, or collection URLs as tags. If collection counts are huge, consider grouping by backend/collection class or tracking details in traces/ledgers.

### 5.3. Dimensions for Latency

For timers, choose dimensions that help locate bottlenecks:

- `operation`.
- `provider`/`model` alias.
- `store` alias.
- `outcome`.
- `environment`.

There is no need for a request ID in every timer. A histogram by operation/model gives aggregate p50/p95/p99; trace exemplars or log correlation link to specific requests.

### 5.4. Bucketize Instead of Storing Raw Values

Instead of putting exact retrieved document counts into a label, use buckets:

~~~text
result_count_bucket="zero"
result_count_bucket="one_to_five"
result_count_bucket="six_to_twenty"
result_count_bucket="over_twenty"
~~~

Similarly:

- `token_count_bucket`: `0_1k`, `1k_4k`, `4k_16k`, `over_16k`.
- `latency_bucket`: `fast`, `normal`, `slow`, `very_slow` if used as a categorical dimension; for latency distributions, prefer histograms.
- `retry_bucket`: `zero`, `one`, `two_or_more`.

Bucket boundaries should reflect the use case and do not replace histogram measurements when percentiles are required.

## 6. Using `MeterFilter` as a Safety Guardrail

Preventing high cardinality where meters are created is the most important measure. Micrometer `MeterFilter` can cap tag values or total meters so a configuration mistake does not grow the registry uncontrollably.

### 6.1. Capping Tag Values

Example capping the `model` tag on a token metric:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsCardinalityConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> aiCardinalityGuard() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "app.ai.tokens",
                        "model",
                        8,
                        MeterFilter.deny()));
    }
}
~~~

This filter caps the number of `model` values for meter names with the matching prefix. Once the threshold is exceeded, new meters matching the condition can be denied according to the chosen filter. APIs/packages must match the project's Micrometer and Spring Boot versions.

This is a safety guardrail, not a label design strategy. When the threshold is hit, some new meters are rejected and dashboards may lose data for new values. Alert when approaching the limit and fix the source generating dynamic values.

### 6.2. Capping Total Meter Count

You can also add a cap on total meters:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableMetrics(
                5000,
                MeterFilter.deny()));
~~~

Capping total meters prevents unbounded registry growth, yet does not replace label allowlists. A single metric name with many tag combinations can still consume many meter IDs.

### 6.3. Normalizing Model/Provider Aliases Before Recording

~~~java
import java.util.Set;

final class MetricDimensions {
    private static final Set<String> MODELS =
            Set.of("chat-small", "chat-large", "embedding-v2");

    private MetricDimensions() {
    }

    static String model(String configuredAlias) {
        return MODELS.contains(configuredAlias)
                ? configuredAlias
                : "other";
    }
}
~~~

Take aliases only from managed configuration. Unknown values collapse into `other` and should emit a dedicated log/metric counting fallbacks into that bucket. Never use raw model IDs as tags just because models are selected dynamically.

### 6.4. Why Should You Not Rely Solely on `MeterFilter`?

- Filters do not fix metric semantics; they only deny or transform meters as configured.
- Once the threshold is exceeded, data for new values may not be recorded.
- Filtering on one meter prefix does not protect other metric names.
- Another dynamic label can still create high cardinality.
- If meters were already created earlier, a new filter does not automatically purge history from the registry/backend.

Allowlists and bounded dimension design in services/`ObservationConvention` remain the primary defense.

## 7. Putting Identifiers in the Right Place

### 7.1. Metrics: Answering Aggregate Questions

Metrics are well suited for:

- Input/output tokens by model.
- Latency by operation/provider.
- Error rate by error category.
- Retrieved documents by bucket.
- Retry count by operation.
- Estimated cost by model/operation.

Dimensions should have finite, stable value sets that enable grouping.

### 7.2. Traces: Investigating a Single Request

Traces are well suited for finding:

- A specific invocation.
- The chain `ChatModel` → `EmbeddingModel` → `VectorStore` → tool.
- Which span was slow or failed.
- Parent-child relationships.
- Approved opaque request/invocation references.

High-cardinality span attributes can be used selectively, while still enforcing privacy, access control, and retention.

### 7.3. Logs: Correlation and Controlled Details

Structured logs may include:

- `trace_id` and `span_id` placed into MDC by tracing integration.
- Opaque request reference.
- Operation and outcome.
- Error category.
- Model/provider alias.

Do not log raw prompts, retrieved documents, tool arguments, or secrets solely to aid correlation. Use Trace ID/Span ID provided by instrumentation instead of adding Trace ID to metric tags.

### 7.4. Exemplars Connect Metrics to Traces

Prometheus exemplars can attach a trace reference to a histogram/counter sample without turning Trace ID into a label on every time series. When supported end-to-end, operators can click a sample and jump directly to a matching trace.

Exemplars may be sampled/rate-limited and do not store every request. They are a diagnostic bridge from metrics to sample traces, not a store for all request IDs. Registry, scrape/storage, and dashboard support for exemplars must be configured.

## 8. Diagnosing Cardinality with Prometheus

### 8.1. Total Active Series

On a Prometheus server, a common self-monitoring metric for head series count is:

~~~promql
prometheus_tsdb_head_series
~~~

Track rate of change over time:

~~~promql
deriv(prometheus_tsdb_head_series[15m])
~~~

This is a server-wide Prometheus number, not for a single application alone. When investigating one job, combine it with scrape sample metrics and queries filtered by the `job` label.

### 8.2. Counting Series by Metric Name

~~~promql
topk(
  20,
  count by (__name__) ({job="spring-ai-evaluation"})
)
~~~

This query locates the metric families with the most series in the selected job. A metric family with abnormally growing series counts is where you should inspect the label set.

### 8.3. Counting Unique Values of a Label

Example counting distinct `request_id` values:

~~~promql
count(
  count by (request_id) ({job="spring-ai-evaluation"})
)
~~~

If no metric has the `request_id` label, the query yields nothing useful. Substitute suspected labels such as `session_id`, `document_id`, `trace_id`, or `uri`.

### 8.4. Counting Series by Model/Operation

~~~promql
count by (model, operation) (
  {job="spring-ai-evaluation"}
)
~~~

Use this to see which model/operation groups generate many series. If each model/operation has only a few expected values yet totals remain high, inspect other labels within that metric family.

### 8.5. Checking Scrape Sample Counts

~~~promql
scrape_samples_scraped{job="spring-ai-evaluation"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="spring-ai-evaluation"}
~~~

These two metrics help detect samples dropped after scraping. They do not replace stored series counts and do not identify which label caused cardinality.

### 8.6. Identifying the Suspect Label

Procedure:

1. Use `topk` to locate metric families with the most series.
2. Inspect sample series from that family and list all label names.
3. Count distinct values for each suspect label.
4. Compare label values against request volume and deployment timestamps.
5. Inspect the code building `Meter`/`Observation` and corresponding conventions.
6. Correlate when cardinality started rising with releases/config changes.

Do not rely solely on summary dashboards; inspect raw series to see the actual label sets.

## 9. Remediation Across Different Layers

### 9.1. Fix at the Application Source

Prioritize:

1. Remove request/session/user/document/trace IDs from metric tags.
2. Remove raw prompt/query/document/tool payloads from tags.
3. Normalize URLs into route templates.
4. Use provider/model/tool aliases from an allowlist.
5. Use bounded error categories instead of exception messages.
6. Bucketize numeric values that vary widely.
7. Keep detailed identifiers in traces/logs/ledgers per policy.

This is the most sustainable way to reduce cardinality because it avoids creating excessive meters/series at the source.

### 9.2. `MeterFilter` in Micrometer

`MeterFilter` can deny meters when tags exceed a budget or cap total meters. Use it as a guardrail and alert when the filter hits its limit. Never rely on filters to justify unbounded labels.

### 9.3. `metric_relabel_configs` in Prometheus

Prometheus can drop samples before ingesting into TSDB:

~~~yaml
scrape_configs:
  - job_name: spring-ai-evaluation
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["app-host:8081"]
    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "app_debug_request_detail_.*"
~~~

This rule reduces stored series in local Prometheus, yet Prometheus must still scrape and parse the payload from the application. It does not reduce meters created in-process and does not solve the root source of cardinality.

### 9.4. Be Careful with `labeldrop`

Dropping a label can collapse many distinct series into the same metric name and label set. This can cause collisions or corrupt counter/gauge meaning. Never drop identifying labels blindly without verifying whether remaining series collide.

If aggregation is the goal, aggregate intentionally via PromQL/recording rules or emit normalized metrics at the source. Recording rules do not automatically delete raw series from TSDB.

### 9.5. `write_relabel_configs` and Remote Backends

Write relabeling can drop series before sending to a remote backend. It reduces data at the remote destination, while local Prometheus still stores those series if ingested.

If dashboards read the remote backend, cardinality may appear lower there while local Prometheus continues consuming resources. Identify which backend is under load.

### 9.6. Scrape Limits Are Not a Design Solution

`sample_limit` and label limits protect Prometheus from oversized scrapes. When limits are exceeded, the scrape may fail and the entire scrape's data is not ingested depending on version/configuration semantics.

Do not raise limits or rely on limits for cardinality control instead of fixing labels. Limits are a last-resort circuit breaker, not a metric dimension strategy.

### 9.7. Old Data Does Not Disappear Immediately

After deploying a label fix:

- The application stops creating new series from the removed label.
- Prometheus may retain old series in TSDB until stale handling/retention expires them.
- Remote backends have their own retention and may continue serving historical data.
- Dashboards may still display old series within the queried time range.

Do not conclude a fix failed simply because old series remain visible. Monitor new-series creation rate and head series after deploy. Delete historical data only via approved operational/retention procedures; never wipe TSDB indiscriminately.

## 10. Testing Against Cardinality Regressions

### 10.1. Testing Dimension Allowlists

Write tests for metric builders verifying every tag value comes from a bounded set:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class MetricDimensionsTest {
    @Test
    void unknownModelIsMappedToOther() {
        assertThat(MetricDimensions.model("chat-small"))
                .isEqualTo("chat-small");
        assertThat(MetricDimensions.model("user-selected-model-123"))
                .isEqualTo("other");
    }
}
~~~

Tests must match the application's actual allowlists. Add similar tests for provider, operation, outcome, store, and environment.

### 10.2. Testing `MeterFilter`

Example with `SimpleMeterRegistry`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterCardinalityGuardTest {
    @Test
    void modelTagValuesAreBounded() {
        try (var registry = new SimpleMeterRegistry()) {
            registry.config().meterFilter(
                    MeterFilter.maximumAllowableTags(
                            "app.ai.tokens", "model", 2,
                            MeterFilter.deny()));

            registry.counter(
                    "app.ai.tokens", "model", "chat-small");
            registry.counter(
                    "app.ai.tokens", "model", "chat-large");
            registry.counter(
                    "app.ai.tokens", "model", "unexpected-model");

            long accepted = registry.getMeters().stream()
                    .filter(meter -> meter.getId().getName()
                            .equals("app.ai.tokens"))
                    .count();

            assertThat(accepted).isEqualTo(2);
        }
    }
}
~~~

This test illustrates a guardrail for one tag key and meter prefix. Verify API/filter behavior with your Micrometer version. In a real application, test additional tags and confirm denied metrics trigger appropriate logs/alerts.

### 10.3. Testing Series Budgets

In an integration test:

1. Create multiple fixture requests with distinct user/request/document IDs.
2. Call the same bounded set of operation/model aliases.
3. Read meter IDs from the test registry.
4. Verify meter count scales with bounded dimensions rather than linearly with request IDs.
5. Verify no label contains prompts, trace IDs, user IDs, or document IDs.
6. Verify histograms have bucket counts within budget.

A meaningful test must simulate multiple requests with different identifiers; a single-request test rarely catches cardinality leaks.

### 10.4. Testing Observation Conventions

With a custom `ObservationConvention`:

- Assert the low-cardinality key set contains only approved dimensions.
- Assert high-cardinality values are not promoted into meter tags.
- Assert no raw prompts/documents/queries appear.
- Run tests across `ChatModel`, `EmbeddingModel`, and `VectorStore` adapters.
- Inspect actual exported metrics after convention changes.

## 11. Cardinality Dashboards and Alerts

### 11.1. Recommended Dashboard Panels

| Panel | Purpose |
|---|---|
| Prometheus head series | Current time series scale |
| Series by job | Locate abnormally growing services/jobs |
| Series by metric name | Locate metric families driving cardinality |
| Unique values by suspect label | Identify `request_id`/`user_id`/`document_id`/`uri` |
| Scrape samples per target | Track scrape payload size |
| New series rate | Detect new labels emerging rapidly |
| `MeterFilter` denied count/logs | Detect guardrails being triggered |
| Histogram series count | Track bucket × label combination impact |

### 11.2. Alerts

Alert on:

- Head series growing rapidly above baseline.
- Job series count spiking after a deploy.
- Scrape sample count exceeding budget.
- `MeterFilter` denials starting to climb.
- Scrape duration rising or scrapes timing out.
- Prometheus memory/TSDB head block growing fast.
- Remote write queue/backlog growing.

Thresholds must reflect actual baselines, capacity, and retention. Never apply one arbitrary series threshold across every Prometheus cluster.

## 12. Quick Diagnosis Matrix

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| Series grow linearly with request volume | `request_id`/`trace_id`/`session_id` used as labels | Unique values per label |
| Cardinality spikes after adding RAG metrics | Document/chunk/query labels or tool arguments | Metric IDs, Observation conventions |
| Only one metric family grows | Dynamic label in one meter builder | `topk` series by metric name |
| Histograms grow faster than counters | Many buckets multiplied by label combinations | Bucket count and label set |
| App memory rises before Prometheus | Many meter IDs inside registry | Registry meter count, `MeterFilter` |
| Prometheus sample count high, app registry normal | Scraping multiple targets/instances or duplicate labels | Targets, scrape samples, job labels |
| Local series high, remote low | `write_relabel` drops or remote policy | Local query, `remote_write` config |
| Old series remain after deploy | TSDB/remote retention not yet expired | Timestamps, stale markers, retention |
| Scrapes fail after cardinality grows | Sample/label/body limits exceeded | Target last error, scrape logs |
| Dashboard slow despite steady request rate | High cardinality and query fan-out | Query stats, series count, label matchers |

## 13. Runbook for Cardinality Spikes

1. **Identify scope:** local Prometheus, remote backend, Collector, or in-process registry?
2. **Measure baseline:** record head series, series by job, scrape samples, and registry meter count.
3. **Locate metric family:** run `topk` `count by (__name__)` for the Spring AI job.
4. **List labels:** inspect raw series of the growing metric family.
5. **Count unique values:** check `request_id`, `trace_id`, `user_id`, `document_id`, `uri`, prompts, or exceptions.
6. **Correlate with releases:** find changes to meter builders, `ObservationConvention`, advisors, or instrumentation.
7. **Fix at the source:** remove dynamic IDs/content, normalize aliases/routes/errors, and bucketize numbers.
8. **Add guardrails:** `MeterFilter` caps for tag values/total meters and alerts when hit.
9. **Load test:** send many requests with different IDs and confirm series count does not grow with request count.
10. **Deploy with monitoring:** compare new-series rate, scrape duration, registry size, and backend memory.
11. **Handle historical data:** let retention expire it or follow approved series-deletion procedures.
12. **Update the budget:** document label allowlists, expected value counts, and metric owners.

### 13.1. Per-Label Decision Examples

| Current Label | Decision | Replacement Dimension |
|---|---|---|
| `trace_id` | Remove from metrics | Trace correlation/exemplar |
| `request_id` | Remove from metrics | Structured logs or traces |
| `user_id` | Remove from metrics | Normalized user cohort/tier if truly needed |
| `tenant_id` | Avoid by default | Plan/region or separate ACL-protected analytics system |
| `document_id` | Remove from metrics | Store alias, document type, or result bucket |
| `prompt_text` | Remove from metrics and keep out of traces unless approved | Finite release `prompt_version` if appropriate |
| `full_url` | Normalize | Route template |
| `exception_message` | Normalize | Error category |
| Arbitrary model ID | Normalize | Model alias allowlist |
| `retrieved_count` | Bucketize or histogram | `result_count_bucket` / distribution |

Prompt hashes can still have extreme cardinality if every prompt differs. Use only a prompt version from a finite release catalog as a metric dimension; never hash arbitrary prompt content.

## 14. Common Mistakes

1. **Assuming few labels means low cardinality.** One label with millions of values still creates millions of series.
2. **Putting `trace_id`/`request_id` into metrics for drill-down.** Use trace/log correlation or exemplars.
3. **Putting prompts, queries, or document text into labels.** High cardinality plus data exposure risk.
4. **Using user/tenant IDs as default dimensions.** Identifier counts can grow continuously.
5. **Using raw URLs instead of route templates.** Path parameters and query strings create new values.
6. **Using exception messages as error tags.** Error text changes per request.
7. **Accepting free-form model/tool names from input.** Normalize through an allowlist.
8. **Forgetting the histogram bucket multiplier.** Each label combination spawns multiple bucket series.
9. **Relying solely on `MeterFilter`.** Filters are guardrails; designing labels at the source is the real fix.
10. **Thinking `metric_relabel_configs` reduces meters inside the app.** It only affects samples at scrape/ingest.
11. **Thinking `write_relabel_configs` deletes series from local TSDB.** It only affects `remote_write`.
12. **Using `labeldrop` without checking for collisions.** Multiple series can collapse onto identical label sets.
13. **Thinking a recording rule removes raw series.** Recording rules create aggregate series without deleting source series.
14. **Raising `sample_limit` to mask cardinality.** Scrapes can still fail while backend load climbs.
15. **Concluding a fix failed because old series remain.** Retention and stale handling take time.

## 15. Self-Practice Exercise

**Scenario:** After adding metrics for Spring AI RAG, Prometheus head series jumped from 80,000 to 2 million in one day. The token usage dashboard uses labels `provider`, `model`, `operation`, `user_id`, and `request_id`. The trace backend continues working normally.

Tasks:

1. Query top metric families by series count in the Spring AI job.
2. List all labels on the token usage metric.
3. Count unique values for `user_id` and `request_id`.
4. Estimate series combinations before/after adding those two labels.
5. Define trace/log correlation to replace `request_id`/`trace_id` in metrics.
6. Normalize model/provider/operation via alias allowlists.
7. Remove raw user/request identifiers from Meter/Observation low-cardinality values.
8. If an invocation reference is needed, put it in high-cardinality trace attributes per privacy policy.
9. Add `MeterFilter` guards for `model` and `operation` tags.
10. Test with many distinct request IDs and verify meter IDs stay within budget.
11. Check histogram bucket counts and series growth.
12. Deploy to staging and compare head series, scrape samples, new-series rate, and registry meter count.
13. Check local/remote retention to explain why historical series persist.
14. Document a metric label allowlist policy requiring review before adding dimensions.

**Self-Check Questions:**

- Which components uniquely identify a time series?
- Why is cardinality roughly the product of each label's value counts?
- Why are `request_id` and `trace_id` unsuitable as metric labels?
- How do low-cardinality and high-cardinality Observation values differ?
- Why do high-cardinality trace attributes still need privacy controls?
- How do histograms multiply series counts?
- What do `MeterFilter.maximumAllowableTags` guards accomplish, and what are their limits?
- Where do `metric_relabel_configs` and `write_relabel_configs` take effect?
- Why can `labeldrop` cause series collisions?
- How do you distinguish historical series kept by retention from newly created series?

## 16. Deployment Checklist

- [ ] Every metric has a clear operational purpose and owner.
- [ ] Label name and value domain allowlists exist.
- [ ] Cardinality is estimated by multiplying label value counts.
- [ ] Histogram bucket multipliers are included in estimates.
- [ ] No request/user/session/tenant/document/trace/span IDs appear in metric tags without an approved exception.
- [ ] No raw prompts, queries, documents, tool arguments, SQL, or exception messages appear in metric tags.
- [ ] URLs use route templates rather than raw paths/queries.
- [ ] Provider/model/tool/operation/outcome use bounded categories.
- [ ] `ObservationConvention` distinguishes low-cardinality and high-cardinality appropriately.
- [ ] High-cardinality trace attributes comply with redaction, ACLs, and retention.
- [ ] `MeterFilter` guards cap tag values and total meters.
- [ ] Alerts trigger when `MeterFilter` denies meters or series growth exceeds baseline.
- [ ] PromQL dashboards show series by job/metric/label.
- [ ] Relabeling is not used as a substitute for fixing the source.
- [ ] Collisions are checked before applying `labeldrop`.
- [ ] Teams understand that local TSDB and remote backends have independent retention.
- [ ] Tests send multiple request IDs to catch traffic-proportional cardinality leaks.
- [ ] Regression checks cover metric dimensions whenever adding Spring AI instrumentation.

## Summary

Cardinality spikes occur when a metric name combined with broad label value sets produces excessive time series. Bounded dimensions like provider/model/operation/outcome are useful; request IDs, trace IDs, user IDs, document IDs, raw prompts, URLs, or exception messages can generate a new series for nearly every request. Histograms further multiply series across buckets.

With Spring AI, design Observations and Micrometer metrics around low-cardinality metric dimensions, placing necessary invocation identifiers in traces, logs, or exemplars per policy. Normalize models, providers, tools, routes, and errors into bounded categories, use `MeterFilter` as a guardrail, and audit cardinality with PromQL. Relabeling can trim data at a collection hop without replacing source fixes; recording rules do not delete raw series, and historical data disappears only through retention or controlled deletion procedures. Finally, test with many distinct request IDs to prove meter/series counts do not scale linearly with traffic.

## References

- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric names, labels, and time series identity.
- [Prometheus — Naming Practices](https://prometheus.io/docs/practices/naming/): metric and label naming conventions.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): cardinality and instrumentation design.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): metric relabeling, scrape limits, and remote write.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): deny/accept, maximum allowable tags, and meter limits.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): low-cardinality/high-cardinality key-values and handlers.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observation conventions for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): metric attributes and aggregation.
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars): linking metric samples to trace context.
