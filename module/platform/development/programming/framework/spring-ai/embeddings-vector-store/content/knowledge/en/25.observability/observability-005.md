# Choosing Bounded Metric Labels and Masking Sensitive Data

Metrics answer questions such as how many queries the system handles, what the error rate is, and how p95 latency changes. However, every label/tag combination on a metric can create an additional time series. If you attach user IDs, request IDs, full URLs, or query text as labels, the number of time series can grow with the number of users and requests. As a result, the application consumes memory holding meters, the monitoring system spends storage and query resources, and sensitive data can be replicated across many places.

In a Spring AI application, this problem must be addressed across all three observability signals: metrics, traces, and logs. Spring AI already separates low-cardinality keys for metrics from high-cardinality keys for traces. Nevertheless, a high-cardinality attribute can still contain prompts, retrieval queries, tenant filters, or document content. Residing only in a trace does not make it safe.

This lesson explains how to choose bounded labels, normalize input values, use Micrometer MeterFilter, configure Spring AI observability, and scrub sensitive data before telemetry leaves the application.

## 1. What Is Metric Cardinality?

Cardinality is the number of distinct values an attribute can take. For metrics, what matters is the number of unique label combinations for a given metric.

Example:

~~~text
vector.search.requests{
  backend="pgvector",
  operation="query",
  outcome="success"
}
~~~

Values for backend, operation, and outcome can be constrained to a small list. Each label combination creates a separate time series.

Conversely:

~~~text
vector.search.requests{
  user_id="user-928374",
  request_id="f5b2...",
  query="how to restore the index?"
}
~~~

These values change on nearly every request. With a million distinct requests, the metric can generate a massive number of series.

### 1.1. Why Do Label Combinations Multiply?

The maximum number of label combinations is roughly the product of the value counts of each label:

\[
N_{\text{series}} \approx \prod_{i=1}^{n} |V_i|
\]

Where V_i is the set of possible values for the i-th label. For example, a metric has:

- backend: 4 values.
- operation: 4 values.
- outcome: 3 values.
- environment: 3 values.

There are up to 4 × 4 × 3 × 3 = 144 combinations per instance before counting other dimensions. Adding tenant_id with 50,000 values turns the theoretical combination count into 7.2 million. Histograms also create multiple series per bucket, plus sum and count series.

Actual cardinality depends on observed combinations, instance count, metric count, and meter type. The formula above helps identify dimensions that can cause exponential series growth.

Prometheus recommends keeping the cardinality of most metrics below 10; metrics whose cardinality exceeds 100 or could grow to that level should be reconsidered. This is a practical guideline, not a hard limit for every system. Factor in the cost of the entire system and instance count.

## 2. Distinguishing Low-Cardinality and High-Cardinality

| Category | Examples | Where to Use |
|---|---|---|
| Low cardinality | HTTP method, status family, operation, backend, environment | Metrics and traces |
| High cardinality | user ID, request ID, trace ID, conversation ID, document ID, URL with ID | Controlled traces or logs |
| Sensitive content | API key, email, prompt, completion, RAG query, retrieved documents | Do not collect by default; collect only with explicit purpose, filtering, and safeguards |

Low cardinality does not imply non-sensitive data. For instance, customer_tier=enterprise has low cardinality yet can still be business data requiring protection. Conversely, a trace_id has high cardinality but is not necessarily PII. Evaluate both axes: value count and sensitivity level.

### 2.1. Appropriate Labels for Vector Search

| Attribute | Recommended Values | Avoid as Metric Label |
|---|---|---|
| Backend | pg_vector, qdrant, milvus | Endpoint URL containing dynamic hostname/tenant |
| Operation | query, add, upsert, delete | Method names derived from input |
| Outcome | success, empty, timeout, error | Raw exception message |
| HTTP route | /api/knowledge/{id} | /api/knowledge/839201 |
| Status | 2xx, 4xx, 5xx, or bounded status codes | Response body |
| Model | Managed aliases like embedding-default | Uncontrolled request-supplied model names |
| Top K size | 1-5, 6-10, 11-20, >20 | Unbounded integers if API allows arbitrary values |
| Similarity threshold | 0.0-0.4, 0.4-0.7, 0.7-0.9, 0.9-1.0 | Arbitrary float values |
| Tenant | Omit tenant ID; optionally bounded tier or region if justified | Tenant ID, organization ID |
| Document | Bounded source types like pdf, html, markdown | Document ID, file path, title |

Labels require a governed vocabulary. If models, backends, or regions can be supplied freely via API, map them to allowlisted aliases before adding them to metrics.

### 2.2. Normalizing Input Values

Never pass user-supplied values directly into tags. Normalize them first:

~~~java
enum SearchOutcome {
    SUCCESS,
    EMPTY,
    TIMEOUT,
    ERROR
}

static String normalizeOutcome(Throwable error, boolean hasResults) {
    if (error instanceof java.util.concurrent.TimeoutException) {
        return SearchOutcome.TIMEOUT.name().toLowerCase();
    }
    if (error != null) {
        return SearchOutcome.ERROR.name().toLowerCase();
    }
    return hasResults
        ? SearchOutcome.SUCCESS.name().toLowerCase()
        : SearchOutcome.EMPTY.name().toLowerCase();
}
~~~

This example maps diverse exceptions into a bounded set of error categories. Never use error.getMessage() as a tag because messages can contain URLs, queries, document names, IDs, or upstream payloads.

## 3. Metrics, Traces, and Logs Serve Different Roles

~~~mermaid
flowchart TD
    A["Spring AI application"] --> B["Micrometer Observation"]
    B --> C["Metrics: bounded labels"]
    B --> D["Traces: request-level context"]
    A --> E["Structured application logs"]
    C --> F["Prometheus / metrics backend"]
    D --> G["OpenTelemetry Collector"]
    E --> G
    G --> H["Attribute allowlist + redaction"]
    H --> I["Trace / log backend"]
~~~

**Metrics** aggregate trends and trigger alerts. They require small, stable label sets that can be grouped and computed cleanly. Never use metrics to store individual requests or individual users.

**Traces** follow a single request across components. Trace/span IDs have high cardinality and suit linking processing steps. However, traces can be retained long-term, shipped to external vendors, or accessed by many people. Do not attach prompts, tokens, emails, query content, or documents to spans merely because traces tolerate high cardinality.

**Logs** store structured events for investigation. Logs can carry more detail than metrics, but require field allowlists, pre-export redaction, access restrictions, and retention limits. Never log entire request/response objects by default.

Trace IDs should link logs and traces via context propagation or logging correlation. Never add trace ID as a metric label.

## 4. Cardinality Rules in Micrometer Observation

Micrometer Observation distinguishes two key-value types:

- lowCardinalityKeyValue: used for both metrics and traces.
- highCardinalityKeyValue: intended for handlers capable of high cardinality, typically distributed tracing; these keys are not used as metric dimensions.

Example:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class VectorIngestionTelemetry {

    private final ObservationRegistry observationRegistry;

    public VectorIngestionTelemetry(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void record(
            String backend,
            String operation,
            String outcome,
            String ingestionId,
            Runnable writeOperation) {

        Observation.createNotStarted("vector.ingestion", observationRegistry)
            .lowCardinalityKeyValue("vector.backend", backend)
            .lowCardinalityKeyValue("vector.operation", operation)
            .lowCardinalityKeyValue("result", outcome)
            .highCardinalityKeyValue("ingestion.id", ingestionId)
            .observe(writeOperation::run);
    }
}
~~~

In this example, backend, operation, and outcome must be governed by an enum/allowlist. ingestionId is simply a correlation identifier for a single ingestion run and is placed in a high-cardinality key for trace lookup. Do not replace ingestionId with an email, tenant ID, filename, or raw document ID without valid justification.

High-cardinality keys are not automatically protected from data leaks. If ingestionId is constructed from an email or account number, it can still leak sensitive information. Use a random identifier with no business meaning or a managed pseudonymous identifier.

## 5. How Does Spring AI Classify Observations?

Spring AI 2.1 uses Micrometer to produce metrics and distributed tracing for ChatClient, ChatModel, EmbeddingModel, VectorStore, and other supported components. Low-cardinality keys go into metrics and traces; high-cardinality keys go only into traces.

### 5.1. VectorStore Observations

Spring AI emits the db.vector.client.operation observation for query, add, upsert, and delete operations.

| Group | Key | Value / Meaning |
|---|---|---|
| Low cardinality | db.operation.name | add, upsert, delete, query |
| Low cardinality | db.system | pg_vector, qdrant, milvus, elasticsearch, opensearch, ... |
| Low cardinality | spring.ai.kind | vector_store |
| High cardinality | db.collection.name | Collection/table name |
| High cardinality | db.namespace | Full namespace/database |
| High cardinality | db.search.similarity_metric | Search similarity metric |
| High cardinality | db.vector.dimension_count | Vector dimension count |
| High cardinality | db.vector.field_name | Vector field name |
| High cardinality | db.vector.query.content | Query content |
| High cardinality | db.vector.query.filter | Metadata filter |
| High cardinality | db.vector.query.response.documents | Returned documents, optional |
| High cardinality | db.vector.query.similarity_threshold | Similarity threshold |
| High cardinality | db.vector.query.top_k | Maximum result count |

Keys classified by Spring AI as high-cardinality do not necessarily all have infinite value sets. For instance, dimension count or similarity metric may have a small value set. However, by convention they are not included in metrics by default; if you need to slice metrics along those dimensions, define a strict vocabulary and create a custom metric with normalized labels.

In particular, db.vector.query.content, db.vector.query.filter, and db.vector.query.response.documents can contain user questions, tenant info, or document content. Treat them as potentially sensitive data.

### 5.2. Chat and Tool Observations

| Component | Low Cardinality | High Cardinality or Data Requiring Control |
|---|---|---|
| ChatClient | operation, system, stream flag, kind | conversation ID, advisor list, tool names |
| ChatModel | provider, request model, response model, operation | response ID, request settings, token counts, tool names |
| Tool calling | tool name, tool type, operation | tool call ID, arguments, result, schema, description |
| EmbeddingModel | provider, model, operation | dimensions and detailed request attributes |

Model names can serve as metric dimensions if the organization permits only a small list of models. If the API accepts arbitrary model names, map them to aliases or drop unknown values.

## 6. Spring AI Metrics and Prometheus

Spring AI vector store observations are exported as series such as:

| Metric | Meaning |
|---|---|
| db_vector_client_operation_seconds_count | Number of completed vector store operations |
| db_vector_client_operation_seconds_sum | Total operation duration |
| db_vector_client_operation_seconds_max | Maximum duration within the registry window |
| db_vector_client_operation_active_count | Number of currently running operations |

Primary tags include db_operation_name, db_system, spring_ai_kind, and the error tag added by Spring Boot to timers. The error tag typically holds the exception class name or none on success; keep thrown exception types bounded and avoid embedding exception messages in tags. These tags let you monitor latency by backend and operation without attaching per-request IDs.

PromQL example calculating vector queries per second by backend:

~~~promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
~~~

Error rate by backend and operation:

~~~promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count{error!="none"}[5m])
)
/
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

To compute percentiles, enable histogram buckets on the timer. Example:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        db.vector.client.operation: true
~~~

Then compute p95 by backend:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
~~~

Histograms create more series than basic timers because each label combination generates multiple buckets. Enable histograms only for metrics requiring percentiles and choose bucket counts aligned with your SLOs.

## 7. Setting Defensive Guardrails with MeterFilter

Proper tag design up front is the primary defense. MeterFilter acts as a guardrail to cap meters or strip tags that should never appear.

Spring Boot configuration example:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> vectorMetricLimits() {
        return registry -> registry.config()
            .meterFilter(MeterFilter.ignoreTags(
                "user_id",
                "request_id",
                "trace_id",
                "email",
                "query",
                "document_id"
            ))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "db.vector.client.operation",
                "db.operation.name",
                4,
                MeterFilter.deny()
            ))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "vector.search",
                "outcome",
                5,
                MeterFilter.deny()
            ));
    }
}
~~~

maximumAllowableTags caps the number of distinct values for a tag across meters matching a prefix. Once the threshold is exceeded, the supplied fallback filter (here MeterFilter.deny()) rejects new meters. Adjust prefixes, tag keys, and limits to match your application's actual metric names.

Important notes:

- ignoreTags strips tags from meter IDs; it does not remove data already written to logs or traces.
- maximumAllowableTags is a safety cap, not a substitute for tag normalization where metrics are recorded.
- maximumAllowableMetrics can cap total meters in the registry but may drop useful metrics if set too low.
- MeterFilters run in registration order; review other filters in the application.
- Never rely on filters to silently mask cardinality bugs long-term. Identify and fix the source of dynamic tags.

Micrometer also offers HighCardinalityTagsDetector to detect excessive meters sharing the same name, signaling potential high-cardinality tags. This tool is useful in tests or runtime monitoring; it does not catch cases where metric names themselves are dynamically constructed from values.

## 8. Normalizing Routes, Models, Errors, and Filters

### 8.1. Use Route Templates Instead of Full URLs

Do not tag with URLs after path variable substitution:

~~~text
/api/documents/9f5d2a/search
/api/documents/2c8a10/search
~~~

Use route templates:

~~~text
/api/documents/{documentId}/search
~~~

If the framework already provides the route pattern, use that value. For requests matching no known route, map them to OTHER instead of keeping the raw URI.

### 8.2. Use Model Aliases

Instead of accepting any arbitrary model string as a metric tag:

~~~java
static String modelMetricLabel(String requestedModel) {
    return switch (requestedModel) {
        case "embedding-prod-v1" -> "embedding-default";
        case "embedding-prod-v2" -> "embedding-next";
        default -> "other";
    };
}
~~~

Aliases allow swapping physical models while keeping dashboards stable. The other value also helps detect requests using non-allowlisted models.

### 8.3. Classify Errors Instead of Using Messages

| Actual Error | Metric Label |
|---|---|
| Connect timeout | timeout |
| Rate limit from provider | rate_limited |
| Authentication failure | auth |
| Invalid request | invalid_request |
| Backend unavailable | unavailable |
| Unclassified error | other |

Never put stack traces, exception messages, upstream URLs, or response bodies into labels. Error details can be recorded in redacted logs tied to a random trace ID.

### 8.4. Bucketing Numeric Values

If you need to analyze by top_k, you do not need every integer value. Group them into buckets:

~~~java
static String topKBucket(int topK) {
    if (topK <= 5) return "1-5";
    if (topK <= 10) return "6-10";
    if (topK <= 20) return "11-20";
    return "gt-20";
}
~~~

For similarity thresholds, use fixed buckets or histograms rather than creating a label per floating-point number.

Metadata filters may contain tenant IDs, emails, access permissions, or business values. Metrics should record only filter categories or condition counts:

~~~text
filter_kind = "tenant_and_status"
filter_complexity = "3-5"
~~~

Never record raw filter strings or individual condition values in metrics.

## 9. Masking Sensitive Data in Spring AI

Spring AI disables many content-exporting options by default because prompts, completions, tool arguments, tool results, and vector search responses can contain private data.

Explicit configuration example:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

These properties correspond to ChatClient, ChatModel, tool calling, and VectorStore. These content flags default to false; declaring them explicitly in configuration makes the data-protection intent clear to reviewers.

Spring AI also provides dedicated properties for image prompts, text-to-speech text, and transcription transcripts. When enabling them for debugging, assess whether inputs or outputs could contain PII or secrets. Do not enable full-payload logging in production merely to chase a hard-to-reproduce bug.

### 9.1. Classifying Data Before Recording Telemetry

| Data | Recommended Default Handling |
|---|---|
| API keys, access tokens, passwords, cookies | Do not record; strip from headers/bodies if captured by instrumentation |
| Emails, phone numbers, addresses, user names | Do not record; if correlation is truly required, use managed pseudonymous IDs |
| Prompts, completions, RAG queries | Do not record content; store length/token count or request category |
| Document and chunk content | Do not record; use document type, chunk count, or controlled content hashes |
| Tool arguments and results | Do not record content; record only tool name, type, outcome, and duration |
| Tenant ID, conversation ID, request ID | Exclude from metric labels; retain random trace correlation IDs only when needed |
| Exception messages | Classify into error categories; sanitize log details |
| Model/provider/operation | Allow if on the allowlist and free of tenant data |

Hashing an ID does not always anonymize it. Numeric IDs or emails have predictable spaces vulnerable to dictionary reversal. If stable correlation is required, consider HMAC with a managed secret, restricted access, and limited retention. If correlation is unnecessary, dropping the value entirely is safer.

## 10. Redacting Telemetry at the OpenTelemetry Collector

Filtering inside the application is the first line of defense. The Collector can add a second layer before telemetry reaches the backend.

Example using the attributes processor to delete sensitive attributes and the redaction processor to allow only approved keys:

~~~yaml
processors:
  attributes/scrub:
    actions:
      - key: authorization
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: user.id
        action: delete
      - key: db.vector.query.content
        action: delete
      - key: db.vector.query.filter
        action: delete
      - key: db.vector.query.response.documents
        action: delete
      - key: spring.ai.tool.call.arguments
        action: delete
      - key: spring.ai.tool.call.result
        action: delete

  redaction/safe:
    allow_all_keys: false
    allowed_keys:
      - db.system
      - db.operation.name
      - spring.ai.kind
      - gen_ai.system
      - gen_ai.operation.name
      - http.request.method
      - http.response.status_code
    blocked_key_patterns:
      - ".*(password|secret|token|authorization|email|prompt|completion|content|query).*"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/scrub, redaction/safe, batch]
      exporters: [otlp]
~~~

This is an illustrative configuration for a traces pipeline. allowed_keys must be tuned to retain valid resource/span attributes your system genuinely needs; with an empty allowlist, the redaction processor drops all span attributes. In current OpenTelemetry Collector Contrib releases, stability of the redaction processor varies by signal (traces beta, logs/metrics alpha); confirm your Collector distribution includes these processors and consult the exact version's documentation before deploying.

The attributes processor supports deleting or hashing specific attributes. The redaction processor provides allowlists and patterns to mask attributes; processor stability may vary by signal and Collector version. Verify compatibility separately for traces, logs, and metrics.

The Collector can only scrub telemetry it receives. If the application already wrote prompts to a local log file or sent them to another exporter before Collector filtering, data can still leak. Sanitize before creating logs/spans and apply the Collector as defense-in-depth.

## 11. Structured Logging and Safe Correlation

Appropriate log example:

~~~json
{
  "event": "vector_search_completed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "backend": "pg_vector",
  "operation": "query",
  "outcome": "success",
  "duration_ms": 42,
  "result_count": 5,
  "top_k_bucket": "1-5"
}
~~~

This log supports investigation by trace and backend without storing query text or returned documents. Trace IDs must be generated by the tracing context, never from emails or business IDs.

Avoid logging:

~~~json
{
  "user_email": "person@example.com",
  "authorization": "Bearer eyJ...",
  "query": "What is employee A's salary record?",
  "retrieved_document": "HR record content..."
}
~~~

If inspecting content is necessary to reproduce a bug, establish a separate debugging workflow using synthetic or approved data, with restricted access and short retention. Never turn production telemetry into a repository for prompts and documents.

## 12. Budgeting Cardinality

Create a cardinality budget for each critical metric before adding new tags.

Example for vector.search.duration:

| Label | Expected Value Count |
|---|---:|
| backend | 4 |
| operation | 1 |
| outcome | 4 |
| environment | 3 |
| Maximum total combinations | 48 |

If a histogram adds 12 buckets plus sum and count, total series will far exceed 48. If Prometheus scraping adds an instance label, each instance further multiplies the series count. When evaluating, include labels added by the framework, exporter, and target discovery.

Recommended process:

1. List required metrics and the operational questions each must answer.
2. For each tag, document its vocabulary, value source, and maximum expected cardinality.
3. Drop redundant tags or tags that do not serve a specific query, dashboard, or alert.
4. Use histograms for latency and counters for occurrence counts; do not create a separate metric name per state.
5. Measure series counts in staging under multi-tenant/multi-request test traffic.
6. Alert on abnormal meter count growth and monitor backend cardinality dashboards.
7. Re-evaluate the budget whenever adding providers, models, regions, or tenant tiers.

Not every metric needs labels. Many metrics need none; some benefit from a few useful labels. The goal is that every dimension delivers clear operational value and remains bounded.

## 13. Testing to Catch Dynamic Labels and Sensitive Data

Add instrumentation tests to catch regressions when new tags are introduced.

### 13.1. Verifying Bounded Tag Vocabularies

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import org.junit.jupiter.api.Test;

class MetricLabelPolicyTest {

    @Test
    void backendLabelMustBeAllowlisted() {
        Set<String> allowed = Set.of(
            "pg_vector", "qdrant", "milvus", "elasticsearch", "other"
        );

        assertThat(metricBackendLabel("pg_vector")).isIn(allowed);
        assertThat(metricBackendLabel("tenant-9823")).isEqualTo("other");
    }

    private String metricBackendLabel(String rawValue) {
        return switch (rawValue) {
            case "pg_vector", "qdrant", "milvus", "elasticsearch" -> rawValue;
            default -> "other";
        };
    }
}
~~~

### 13.2. Verifying Meter Count Does Not Grow with Request IDs

Using SimpleMeterRegistry, simulate many distinct requests and verify that meter count stays within budget. This test should exercise the application's actual instrumentation code, not just an isolated normalization helper.

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

for (int i = 0; i < 1_000; i++) {
    String outcome = "success";
    registry.counter(
        "vector.search.requests",
        "backend", "pg_vector",
        "operation", "query",
        "outcome", outcome
    ).increment();
}

assertThat(registry.getMeters()).hasSize(1);
~~~

### 13.3. Verifying Absence of Secrets or Content in Telemetry

- Send a test request containing a token, email, and canary string in the prompt.
- Collect emitted traces, logs, and metrics in the test.
- Verify metrics contain only allowlisted labels.
- Verify spans and logs contain neither the canary string nor credentials.
- Verify redaction executes before exporting to the backend.
- Test error and exception paths, since sensitive payloads frequently surface in error messages.

Do not test only the happy path. HTTP errors, retries, timeouts, tool calling, and query filters are common places where input data leaks into messages or span attributes.

## 14. Common Mistakes

- **Putting user IDs into metric tags:** every user can spawn separate series. Use bounded plan/region tiers if truly needed.
- **Putting request IDs or trace IDs into metrics:** use tracing context for correlation; never create per-request metric series.
- **Using full URLs:** routes with path variables and query strings create dynamic values. Use route templates.
- **Putting queries/prompts into traces for convenience:** traces can still expose sensitive data. Disable content capture by default.
- **Assuming high-cardinality keys are safe:** cardinality classification is not privacy classification. Evaluate both.
- **Hashing emails and treating them as anonymous:** unsalted hashes can be reversed via dictionary attacks. Use HMAC or drop if correlation is unneeded.
- **Redacting only at the Collector:** data may already appear in application logs or another exporter. Filter at the source and audit all export paths.
- **Relying on MeterFilter as the primary control:** filters only cap or transform meters; they do not fix tag design or scrub traces and logs.
- **Adding arbitrary collection names to metrics:** collection counts can grow per tenant. Use bounded backend/operation values or aliases.
- **Attaching exception messages to tags:** messages often embed request data. Map errors to fixed categories.
- **Enabling prompt/completion/tool content logging in production:** content may contain PII, secrets, or internal data.
- **Enabling histograms on every timer:** every bucket multiplies series counts. Enable histograms only for timers requiring percentiles.
- **Skipping error-path tests:** sensitive data often leaks through exceptions, retry logs, or tool results.

## 15. Pre-Production Telemetry Checklist

- [ ] Every metric has a clear operational purpose.
- [ ] All metric labels use bounded vocabularies with allowlists.
- [ ] User IDs, tenant IDs, request IDs, trace IDs, document IDs, and raw URLs are never used as metric labels.
- [ ] Routes use templates; errors use categories; models use governed aliases.
- [ ] Cardinality is budgeted by multiplying dimensions, including histogram buckets and instances.
- [ ] Histograms are enabled only for timers needed for percentiles/SLOs.
- [ ] Low-cardinality keys are used for metrics, and high-cardinality keys for traces only when genuinely needed.
- [ ] High-cardinality traces are not treated as safe storage for PII or secrets.
- [ ] Prompt, completion, tool content, and vector response logging are disabled by default.
- [ ] Authorization headers, tokens, passwords, emails, and raw queries are stripped from telemetry.
- [ ] Where pseudonymous IDs are needed, linkability risks are assessed and HMAC secrets are managed.
- [ ] Collector attributes/redaction processors are applied as an additional defense layer.
- [ ] Log access, retention, exporters, and telemetry storage are controlled.
- [ ] Tests verify meter counts and confirm no canary leaks in metrics/traces/logs.
- [ ] Meter counts, series counts, and cardinality trends are monitored after every release.

Choosing bounded metric labels keeps metrics aggregatable and queryable as load grows. Separating telemetry appropriately across metrics, traces, and logs enables incident investigation without turning monitoring into a user-data store. In Spring AI, leverage built-in low/high-cardinality conventions, keep content-export flags disabled by default, and enforce allowlists and redaction before telemetry leaves the application.

## References

- [Spring AI 2.1 Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1 Reference: Metrics](https://docs.spring.io/spring-ai/reference/observability/metrics.html)
- [Spring Framework: Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer: High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
- [Prometheus: Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus: Metric and Label Naming](https://prometheus.io/docs/practices/naming/)
- [OpenTelemetry: Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry Collector Contrib: Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Collector Contrib: Redaction Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/redactionprocessor)
- [OpenTelemetry Collector Contrib: Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)
