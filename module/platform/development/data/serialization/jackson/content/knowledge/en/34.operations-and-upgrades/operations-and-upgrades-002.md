# Monitoring Error Rates by Document Type and Contract Version

A system using Jackson typically ingests many types of documents: invoices, payment events, user profiles, batch imports, or configuration files. Each type can exist across multiple versions of a data contract. When a producer releases a new version, a consumer upgrades Jackson, or a DTO changes, one group of documents may start failing while other groups continue working normally.

If only the total number of deserialization errors is tracked, operations teams struggle to tell which document type is failing, which version is affected, and whether the failure occurred during parsing, binding, or validation. Monitoring needs to associate each processing execution with a **document type**, a **contract version**, a **processing stage**, and an **error category** using stable conventions. These dimensions enable dashboards to detect regressions by version, support controlled rollouts, and drive data-backed rollback decisions.

This lesson explains how to define error rates, classify Jackson exceptions, design low-cardinality metrics, emit structured logs and traces, build dashboards and alerts, and use those signals to manage contract changes. The goal is to distinguish expected input errors from operational system failures so that alerts reflect actual risk.

## 1. Why Monitor by Document Type and Contract Version?

Suppose a service processes three document types:

- `invoice`: invoices issued by the sales system.
- `payment_event`: payment events from a message broker.
- `customer_profile`: customer profiles synchronized periodically.

Each type has its own contract version. For instance, `invoice` has `v1` and `v2` during a migration window; `payment_event` is on `v3`; `customer_profile` only has `v1`.

If the overall error rate rises from 0.2% to 1.5%, the aggregate metric does not reveal the cause. It could be that `invoice` `v2` is failing 20% of the time while representing only 2% of traffic, or `payment_event` `v3` is failing 2% across the majority of traffic. Those two situations require different responses.

Monitoring by type and version answers:

- Which document type is affected?
- Which version started failing after deployment?
- Is an older consumer unexpectedly receiving a new contract?
- Is the error invalid JSON/XML, type mismatch, unknown field, or a business error?
- Did the error rate rise because of traffic mix shifts or data quality?
- Should we roll back the producer, roll back the consumer, or pause the rollout?

Do not record only aggregate exception counts. A consistent document-processing event model is needed at every entry point using Jackson.

## 2. Distinguishing Document Type, Contract Version, and Application Version

These three concepts are related but not synonymous:

| Dimension | Meaning | Example |
|---|---|---|
| Document type | Document group by contract/business domain | `invoice`, `payment_event` |
| Contract version | Schema/wire contract version of the document | `v1`, `v2`, `2026-04` |
| Application version | Version of the running application | `billing-service 4.8.1` |
| Jackson version | Version of the processing library | `jackson-databind 2.x` |

When errors spike after upgrading Jackson, the application version and library version help identify the runtime change. When errors appear only on `invoice` `v2`, the contract version pinpoints the affected data.

Do not use application version as a substitute for contract version. One application can read multiple contract versions concurrently; one contract version can also be supported by multiple application versions.

### 2.1. Define Document Types with a Bounded List

Use a registry or enum for known document types:

~~~java
public enum DocumentType {
    INVOICE("invoice"),
    PAYMENT_EVENT("payment_event"),
    CUSTOMER_PROFILE("customer_profile"),
    UNKNOWN("unknown");

    private final String metricKey;

    DocumentType(String metricKey) {
        this.metricKey = metricKey;
    }

    public String metricKey() {
        return metricKey;
    }
}
~~~

Do not use arbitrary class names or user-submitted filenames as metric labels. Proxy class names, plugin names, or input-controlled values can cause high cardinality.

### 2.2. Contract Version Must Be Normalized

A contract version should be a published identifier with a bounded count during an operational period. For example:

~~~java
public enum ContractVersion {
    V1("v1"),
    V2("v2"),
    V3("v3"),
    UNKNOWN("unknown"),
    UNSUPPORTED("unsupported");

    private final String metricKey;

    ContractVersion(String metricKey) {
        this.metricKey = metricKey;
    }

    public String metricKey() {
        return metricKey;
    }
}
~~~

If a header contains `v2-beta-20261112-build-93841`, do not pass that raw string into a metric label. Normalize it into a controlled bucket such as `v2`, `pre_release`, or `unknown`; keep build details in logs/traces if needed.

### 2.3. Version Must Come from a Trusted and Accessible Source

Prefer resolving type/version from routing metadata or message headers controlled by the gateway/producer. If the version resides only in the body, it may be unreadable when JSON is syntactically invalid.

When it cannot be determined, record `unknown`. Do not run an ad-hoc secondary parser just to extract the version from a malformed document, as it duplicates parse cost or adds attack surface.

If the body contains a discriminator or schema ID, read it during parsing via the mechanism designed for that contract. Do not infer the version from arbitrary fields without a convention.

## 3. Defining a Processing Unit and Error Rate Precisely

Before writing metrics, agree on the unit of counting.

A **processing attempt** is a single try by the consumer to process a document. If a message is retried three times, there may be three attempts for one logical document. A **logical document** is a unique business document, which may go through multiple attempts.

These two metrics answer different questions:

- Attempt rate reflects load and retry behavior.
- Logical document outcome reflects the rate of documents ultimately accepted or rejected.

Do not mix both into the same denominator.

### 3.1. Choose Operationally Meaningful Outcomes

A simple model has three outcomes:

| Outcome | Meaning | Example |
|---|---|---|
| `accepted` | Document parsed, bound, and accepted under contract | Deserialization and validation succeeded |
| `rejected` | Document invalid according to input contract or validation | Bad JSON, wrong type, unknown discriminator, missing required field |
| `failed` | System unable to process due to internal/infrastructure error | Misconfigured mapper, storage error, dependency unavailable |

You can add `ignored`, `quarantined`, or `dead_lettered` if those are explicit business outcomes. Keep the outcome set small and stable.

An invalid payload from a client is usually a rejection, not necessarily a service availability incident. Conversely, `InvalidDefinitionException` can indicate a broken DTO or Jackson configuration on the server; it should not be counted as a client data error.

### 3.2. Formulas for Rejection Rate and Internal Failure Rate

For a given document type and contract version:

\[
\text{rejection rate} = \frac{\text{rejected documents}}{\text{processed documents}}
\]

\[
\text{internal failure rate} = \frac{\text{failed documents}}{\text{processed documents}}
\]

\[
\text{acceptance rate} = \frac{\text{accepted documents}}{\text{processed documents}}
\]

Where:

\[
\text{processed documents} = \text{accepted} + \text{rejected} + \text{failed}
\]

The three outcomes must be mutually exclusive at the same processing boundary. If a document is counted as both `rejected` at the parser and `failed` in the service handler, metrics will double-count.

### 3.3. Choose a Consistent Denominator

Some teams use the number of received messages as the denominator; others use completed attempts. Both can be useful, but they cannot be compared if definitions differ.

For example:

- `received_total`: number of documents received.
- `processing_attempts_total`: number of processing runs started.
- `processing_outcomes_total`: number of processing runs ending in `accepted`/`rejected`/`failed`.
- `logical_documents_completed_total`: number of unique document IDs that reached a final outcome.

If retries happen inside the consumer, decide whether the outcome metric counts each attempt or only the final result. You can track both, provided metric names and dashboards make the distinction explicit.

### 3.4. Do Not Include In-Flight Documents in the Completion Denominator

Outcome counters increment only when processing finishes. To track backlog or pending documents, use separate queue depth, in-flight gauge, and age-of-oldest-message metrics. Do not mix incomplete items into error rates.

## 4. Classifying Jackson Errors into Stable Groups

Jackson has many exception classes. Dashboards should not create a metric series per exception class or message. Instead, map exceptions to a finite set of categories.

A practical taxonomy:

| Category | Example | Typical Outcome |
|---|---|---|
| `syntax_error` | Invalid JSON/XML syntax, corrupted token | `rejected` |
| `type_mismatch` | Scalar where object expected, object where array expected | `rejected` |
| `invalid_format` | String cannot be converted to number/date | `rejected` |
| `unknown_property` | Field not recognized by the model | `rejected` or `accepted` per policy |
| `missing_required` | Missing required discriminator/creator property | `rejected` |
| `unsupported_type` | Unknown polymorphic type ID | `rejected` |
| `mapping_error` | General databinding error | `rejected` or needs analysis |
| `definition_error` | Misconfigured DTO/serializer/deserializer | `failed` |
| `constraint_violation` | Bean Validation / domain input constraint | `rejected` |
| `input_io` | Stream interrupted or read error | depends on source, `rejected` or `failed` |
| `timeout` | Timeout while reading/receiving document | `failed` or retry |
| `dependency_error` | Database/broker/downstream unavailable | `failed` |
| `business_rejection` | Business rules reject the data | `rejected` |

Not every category originates from Jackson. The goal is to normalize outcomes across the entire document pipeline while keeping `stage` to separate the parser from the business layer.

### 4.1. Common Jackson Exceptions

| Exception | Typical Meaning | Suggested Category |
|---|---|---|
| `JsonParseException` | JSON syntax/token error | `syntax_error` |
| `InvalidTypeIdException` | Invalid/unknown polymorphic type ID | `unsupported_type` |
| `UnrecognizedPropertyException` | JSON contains an unrecognized property | `unknown_property` |
| `InvalidFormatException` | Value cannot be converted to target type | `invalid_format` |
| `MismatchedInputException` | Shape/token does not match target type | `type_mismatch` |
| `InvalidDefinitionException` | Invalid model or serializer/deserializer configuration | `definition_error` |
| `JsonMappingException` | General databinding error | `mapping_error` |

Classification order matters because many specialized exceptions inherit from `JsonMappingException` or another subtype. Check specific exceptions first, superclasses last.

### 4.2. Unknown Property Is Not Always an Error

If the mapper disables `FAIL_ON_UNKNOWN_PROPERTIES`, unfamiliar fields may be ignored. If `@JsonAnySetter` is used, fields may be captured. Therefore, the `unknown_property` metric should increment only when the application policy actually treats it as a rejection.

Document which contract/version configurations are strict and which are tolerant. Do not use a generic error category to describe an ignored field as if deserialization had failed.

## 5. Writing a Controlled Exception Classifier

Exception mappings can be grouped into an internal enum:

~~~java
public enum ErrorCategory {
    SYNTAX_ERROR("syntax_error"),
    UNSUPPORTED_TYPE("unsupported_type"),
    UNKNOWN_PROPERTY("unknown_property"),
    INVALID_FORMAT("invalid_format"),
    TYPE_MISMATCH("type_mismatch"),
    DEFINITION_ERROR("definition_error"),
    MAPPING_ERROR("mapping_error"),
    INPUT_IO("input_io"),
    CONSTRAINT_VIOLATION("constraint_violation"),
    BUSINESS_REJECTION("business_rejection"),
    DEPENDENCY_ERROR("dependency_error"),
    UNKNOWN("unknown");

    private final String metricKey;

    ErrorCategory(String metricKey) {
        this.metricKey = metricKey;
    }

    public String metricKey() {
        return metricKey;
    }
}
~~~

The classifier:

~~~java
public final class JacksonErrorClassifier {
    private JacksonErrorClassifier() {
    }

    public static ErrorCategory classify(JsonProcessingException ex) {
        if (ex instanceof InvalidDefinitionException) {
            return ErrorCategory.DEFINITION_ERROR;
        }
        if (ex instanceof InvalidTypeIdException) {
            return ErrorCategory.UNSUPPORTED_TYPE;
        }
        if (ex instanceof UnrecognizedPropertyException) {
            return ErrorCategory.UNKNOWN_PROPERTY;
        }
        if (ex instanceof InvalidFormatException) {
            return ErrorCategory.INVALID_FORMAT;
        }
        if (ex instanceof MismatchedInputException) {
            return ErrorCategory.TYPE_MISMATCH;
        }
        if (ex instanceof JsonParseException) {
            return ErrorCategory.SYNTAX_ERROR;
        }
        if (ex instanceof JsonMappingException) {
            return ErrorCategory.MAPPING_ERROR;
        }
        return ErrorCategory.UNKNOWN;
    }
}
~~~

This is an initial classification for JSON Databind. For XML, YAML, or CSV, add mappings for the corresponding parser/provider exceptions, while still normalizing to the same application-level category set when semantics are equivalent.

### 5.1. Do Not Classify by Searching Substrings in Error Messages

Do not write logic such as:

~~~java
if (ex.getMessage().contains("not a valid Integer")) {
    // ...
}
~~~

Message text can change across Jackson versions, locales, parsers, or target types. Use exception types and public metadata; if finer differentiation is needed, place that logic in a dedicated adapter per dataformat.

### 5.2. Distinguish Input Errors from Server Configuration Errors

`InvalidDefinitionException` usually indicates Jackson cannot process the model or configuration—for example, a DTO lacking a suitable creator or a misregistered serializer. Returning this as a client validation error hides server bugs.

A useful policy:

- Parse/binding error caused by payload: `rejected`.
- Failed Bean/domain validation: `rejected`.
- Definition/configuration error: `failed`, triggering an operational alert.
- Dependency/timeout: `failed` or retry state depending on the pipeline.

## 6. Choosing Measurement Points in the Document Pipeline

A document pipeline typically has multiple steps:

~~~text
Receive
  |
  v
Resolve document type / contract version
  |
  v
Read bytes / enforce size limits
  |
  v
Parse + Jackson databind
  |
  v
Schema / Bean Validation
  |
  v
Business validation
  |
  v
Persist / publish / call dependency
  |
  v
Final outcome
~~~

Measure stages separately to pinpoint root causes:

| Stage | Useful Metrics |
|---|---|
| `ingress` | Documents received, size, content type |
| `parse_bind` | Accepted/rejected by exception category, deserialization duration |
| `schema_validation` | Schema or contract constraint errors |
| `business_validation` | Rejections by rule code |
| `persistence` | Database errors, conflicts, timeouts |
| `publish` | Broker/downstream errors |
| `end_to_end` | Final outcome and total latency |

Do not instrument only `ObjectMapper.readValue()` if the operational question is "was the document processed successfully?". A successful deserialization can still fail during validation or persistence.

Conversely, do not merge all stages into a single category, as it becomes hard to identify which component needs a rollback or fix.

## 7. Designing Low-Cardinality Metrics

Metric labels must have a finite, controlled set of values. Commonly useful dimensions:

- `document_type`: `invoice`, `payment_event`, `customer_profile`.
- `contract_version`: `v1`, `v2`, `v3`, `unknown`.
- `stage`: `parse_bind`, `validation`, `persistence`.
- `outcome`: `accepted`, `rejected`, `failed`.
- `error_category`: the defined set of categories.

Example metric:

~~~text
document_processing_outcomes_total{
  document_type="invoice",
  contract_version="v2",
  stage="parse_bind",
  outcome="rejected",
  error_category="invalid_format"
}
~~~

Another metric measuring duration:

~~~text
document_processing_duration_seconds{
  document_type="invoice",
  contract_version="v2",
  stage="parse_bind",
  outcome="accepted"
}
~~~

### 7.1. Do Not Put Dynamic Data into Labels

Do not use the following values as metric labels:

- Document ID, invoice ID, customer ID.
- Request ID, correlation ID, trace ID.
- Raw filename or URL.
- Raw exception message.
- JSON property paths that might contain input-supplied map keys.
- Arbitrary raw class names or type IDs.
- Tenant ID if tenant count is large or constantly changing.
- Free-form version strings sent by producers.

These values cause the number of time series to grow with input data, putting pressure on Prometheus/metrics backends and potentially driving up storage costs sharply.

Keep them in logs or traces under appropriate security and retention policies.

### 7.2. Normalize `unknown` and `unsupported`

If input sends an unrecognized version, do not attach the raw value to a label. Use an `unknown` or `unsupported` bucket; if exact investigation is needed, log the sanitized raw version in restricted-access logs.

Similarly, unfamiliar polymorphic type IDs should map to `unsupported_type` in metrics. Do not create a new series for every string an attacker sends.

### 7.3. Limit Combined Dimension Count

Even when individual labels have low cardinality, the Cartesian product of multiple labels can still be large. For instance, 20 document types × 8 versions × 7 stages × 3 outcomes × 12 categories already produces tens of thousands of potential combinations.

Only add a dimension if dashboards or alerts actually use it. You can separate aggregate metrics from detailed metrics, or attach `error_category` only to error counters rather than success series.

## 8. Instrumenting with Micrometer

Micrometer provides `Counter`, `Timer`, `DistributionSummary`, and `Gauge`. With Spring Boot, the registry is usually auto-configured; the application can receive `MeterRegistry` via dependency injection.

A normalized descriptor:

~~~java
public record DocumentDescriptor(
        String documentType,
        String contractVersion
) {
    public DocumentDescriptor {
        documentType = normalizeType(documentType);
        contractVersion = normalizeVersion(contractVersion);
    }

    private static String normalizeType(String value) {
        return switch (value == null ? "" : value) {
            case "invoice" -> "invoice";
            case "payment_event" -> "payment_event";
            case "customer_profile" -> "customer_profile";
            default -> "unknown";
        };
    }

    private static String normalizeVersion(String value) {
        return switch (value == null ? "" : value) {
            case "v1" -> "v1";
            case "v2" -> "v2";
            case "v3" -> "v3";
            default -> "unknown";
        };
    }
}
~~~

Pass only normalized values into metrics. Do not pass uncontrolled header or body values directly.

### 8.1. Counter for Processing Outcomes

~~~java
public final class DocumentMetrics {
    private final MeterRegistry registry;

    public DocumentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordOutcome(
            DocumentDescriptor descriptor,
            String stage,
            String outcome,
            String errorCategory
    ) {
        Counter.builder("document_processing_outcomes")
                .description("Completed document processing outcomes")
                .tag("document_type", descriptor.documentType())
                .tag("contract_version", descriptor.contractVersion())
                .tag("stage", stage)
                .tag("outcome", outcome)
                .tag("error_category", errorCategory)
                .register(registry)
                .increment();
    }
}
~~~

Metric names in Micrometer are typically exported according to the registry's naming convention. For example, Prometheus may display counters with a `_total` suffix. Check the actual names on the application's metrics endpoint.

### 8.2. Timer per Stage

~~~java
public <T> T measure(
        DocumentDescriptor descriptor,
        String stage,
        Callable<T> operation
) throws Exception {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "accepted";

    try {
        return operation.call();
    } catch (JsonProcessingException ex) {
        outcome = "rejected";
        throw ex;
    } catch (Exception ex) {
        outcome = "failed";
        throw ex;
    } finally {
        Timer timer = Timer.builder("document_processing_duration")
                .description("Time spent processing a document stage")
                .tag("document_type", descriptor.documentType())
                .tag("contract_version", descriptor.contractVersion())
                .tag("stage", stage)
                .tag("outcome", outcome)
                .register(registry);

        sample.stop(timer);
    }
}
~~~

The code above classifies Jackson errors as `rejected` and remaining exceptions as `failed` to illustrate a `Timer` by outcome. In a real pipeline, you can pass a per-stage classifier to separate validation errors, business rejections, and dependency failures more accurately.

### 8.3. Deserialization Wrapper with Accurate Outcomes

The example below shows a clear implementation for the Jackson binding step:

~~~java
public <T> T deserialize(
        byte[] payload,
        Class<T> targetType,
        DocumentDescriptor descriptor,
        ObjectMapper mapper,
        MeterRegistry registry
) throws IOException {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "accepted";
    String errorCategory = "none";

    try {
        return mapper.readValue(payload, targetType);
    } catch (JsonProcessingException ex) {
        outcome = "rejected";
        errorCategory = JacksonErrorClassifier
                .classify(ex)
                .metricKey();
        throw ex;
    } catch (IOException ex) {
        outcome = "failed";
        errorCategory = "input_io";
        throw ex;
    } finally {
        Timer timer = Timer.builder("document_deserialization_duration")
                .tag("document_type", descriptor.documentType())
                .tag("contract_version", descriptor.contractVersion())
                .tag("outcome", outcome)
                .register(registry);

        sample.stop(timer);

        Counter.builder("document_deserialization_outcomes")
                .tag("document_type", descriptor.documentType())
                .tag("contract_version", descriptor.contractVersion())
                .tag("outcome", outcome)
                .tag("error_category", errorCategory)
                .register(registry)
                .increment();
    }
}
~~~

In Java, `JsonProcessingException` is a subclass of `IOException`, so it must be caught first. Jackson mapping errors are classified as `rejected` in the example; I/O stream errors are treated as `failed`. Real systems can distinguish client disconnects, broker read errors, and file storage errors by source.

If runtime exceptions occur due to code bugs or validation, catch and classify them in an outer pipeline wrapper; do not force every `RuntimeException` into a JSON error.

### 8.4. Recording the Validation Stage Separately

Do not attach Bean Validation errors to the deserialization metric. Deserialization may succeed while the object fails constraints. Record a separate outcome for the validation stage:

~~~java
Set<ConstraintViolation<Document>> violations =
        validator.validate(document);

if (violations.isEmpty()) {
    metrics.recordOutcome(descriptor, "validation", "accepted", "none");
} else {
    metrics.recordOutcome(
            descriptor,
            "validation",
            "rejected",
            "constraint_violation"
    );
    throw new DocumentValidationException(violations);
}
~~~

This snippet illustrates the policy. If the validator returns `Set<ConstraintViolation<T>>` instead of throwing an exception, record the outcome based on the actual violation set.

## 9. Counting Logical Documents and Retries Properly

Retries can distort error rates if metrics are not clearly defined.

For example, if a message fails on a database error, is retried 5 times, and then succeeds:

- Attempt-level: 4 failed attempts, 1 accepted attempt.
- Logical document: 1 document ultimately accepted.
- Retry metric: 4 retry attempts.

If a dashboard uses attempt-level metrics, the failure ratio reflects processing difficulty and retry pressure. If it uses logical documents, it reflects the final result for the producer.

Maintain separate metrics when both matter:

~~~text
document_processing_attempts_total{outcome="failed"}
document_processing_final_outcomes_total{outcome="accepted"}
document_processing_retries_total{reason="dependency_error"}
~~~

Do not use document IDs as labels to deduplicate. If you need accurate logical outcomes, use a state store, an event ledger, or emit the metric at the point where the final outcome is decided, backed by an application-level idempotency key.

## 10. Structured Logging to Investigate a Specific Error

Metrics show aggregate trends; logs help locate a specific processing run.

A log event can include:

~~~json
{
  "event": "document_processing_rejected",
  "document_type": "invoice",
  "contract_version": "v2",
  "stage": "parse_bind",
  "error_category": "invalid_format",
  "exception_type": "InvalidFormatException",
  "property_path": "items[2].quantity",
  "correlation_id": "req-7f31",
  "application_version": "4.8.1"
}
~~~

These fields should be emitted as structured fields for querying. Avoid stuffing everything into a single text message.

### 10.1. Use Jackson Paths but Limit Content

For `JsonMappingException`, you can retrieve:

- `getOriginalMessage()`: the original error message.
- `getPathReference()`: the object graph path.
- `getLocation()`: parser location if available.

Paths can contain input-supplied map keys. Before logging, truncate length and escape control characters. If fields/keys might contain sensitive data, log only normalized field paths or omit dynamic segments.

Do not parse `getMessage()` to infer the error category. Use the exception type to classify; the path is only for diagnostic assistance.

### 10.2. Do Not Log Full Payloads by Default

Raw documents can contain tokens, personal data, payment data, or secrets. Log payloads only when appropriate redaction and access controls are in place. Usually you only need:

- Correlation ID.
- Document type/version.
- Error category and exception class.
- Sanitized path.
- Parser line/column if available.
- Payload size.
- Normalized producer/source.

If error reproduction is needed, store payloads in encrypted quarantine storage with short retention, access control, and an audit trail rather than writing them into general logs.

## 11. Distributed Tracing by Document Stage

In systems with brokers, API gateways, and multiple consumers, traces connect a document from the producer to the failure point.

A trace can have spans such as:

~~~text
receive-document
    |
    +-- resolve-contract
    |
    +-- deserialize
    |
    +-- validate-schema
    |
    +-- validate-business
    |
    +-- persist
    |
    +-- publish-result
~~~

Useful span attributes:

- `document.type`
- `contract.version`
- `processing.stage`
- `processing.outcome`
- `error.category`
- `application.version`

Keep attribute values low-cardinality. Correlation IDs or document IDs can live in trace/log context, but should not become metric labels.

When an exception occurs, mark the span as error and record the exception according to the tracing library's conventions. Do not record sensitive payloads or raw exception messages containing input data.

## 12. Dashboards Should Answer Operational Questions

A good dashboard does not merely display total exception counts. It must let the on-call engineer determine scope and impact.

Recommended panels:

1. **Traffic by document type/version:** documents received and processed.
2. **Acceptance/rejection/failure rates:** outcomes per type/version.
3. **Error category breakdown:** syntax, type mismatch, unknown property, unsupported type, definition error, validation.
4. **Latency by stage:** p50/p95/p99 for parse, validation, and end-to-end.
5. **Version comparison:** new version versus old version.
6. **Unknown/unsupported versions:** count of unidentified or unsupported documents.
7. **Retry/dead-letter volume:** retry counts and documents sent to DLQ.
8. **Payload size:** document size distribution and outliers.

### 12.1. Outcome Overview

<text>The first panel should show total accepted, rejected, and failed counts over the same time range. Showing only error counts prevents viewers from telling whether traffic increased or the actual error rate increased.</text>

### 12.2. Heatmap by Document Type and Contract Version

Table or heatmap:

| Document type | v1 | v2 | v3 |
|---|---:|---:|---:|
| `invoice` | 0.2% | 4.8% | — |
| `payment_event` | — | 0.1% | 0.3% |
| `customer_profile` | 0.4% | 0.2% | — |

The values above are examples only. Real dashboards should display sample counts alongside percentages. A 50% rate from 2 documents does not mean the same thing as 5% from 100,000 documents.

### 12.3. Error Category by Stage

If `invalid_format` increases in `parse_bind`, the producer may be sending wrong types or formats. If `constraint_violation` increases in `business_validation`, JSON is still binding successfully, but the data no longer satisfies rules. If `definition_error` increases after a deployment, investigate regressions in models/configuration.

Separating category and stage helps operations route the issue to the right team.

## 13. Prometheus Queries for Error Rates

Suppose the counter metric is exported as:

`document_processing_outcomes_total`

with labels `document_type`, `contract_version`, `stage`, `outcome`, `error_category`.

### 13.1. Rejection Rate by Type/Version

~~~promql
sum by (document_type, contract_version) (
  rate(document_processing_outcomes_total{outcome="rejected"}[5m])
)
/
sum by (document_type, contract_version) (
  rate(document_processing_outcomes_total[5m])
)
~~~

The result is the rejection rate over recorded outcomes in a 5-minute window. With low traffic, use a longer window and check sample volume before alerting.

### 13.2. Internal Failure Rate

~~~promql
sum by (document_type, contract_version) (
  rate(document_processing_outcomes_total{outcome="failed"}[10m])
)
/
sum by (document_type, contract_version) (
  rate(document_processing_outcomes_total[10m])
)
~~~

Internal failures are usually better suited for alerting the operations team. Rejections caused by producers sending bad data may need to alert the integration team or producer owner, rather than paging the consumer's on-call.

### 13.3. Rate by Error Category

~~~promql
sum by (document_type, contract_version, error_category) (
  rate(document_processing_outcomes_total{outcome="rejected"}[10m])
)
~~~

This panel shows which category is rising. You can use `topk` to display the highest-volume error groups:

~~~promql
topk(
  10,
  sum by (document_type, contract_version, error_category) (
    rate(document_processing_outcomes_total{outcome="rejected"}[10m])
  )
)
~~~

### 13.4. P95 Latency by Type/Version

With a `Timer` histogram exported for Prometheus:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, document_type, contract_version) (
    rate(document_processing_duration_seconds_bucket[5m])
  )
)
~~~

If the `Timer` is recorded across multiple stages, add the `stage` label to the grouping or filter for the stage of interest. Do not mix parse latency with end-to-end latency when they represent different scopes.

### 13.5. Handling a Zero Denominator

When there is no traffic in the window, a rate is meaningless. Dashboards should show "no data" or drop the point rather than interpreting it as 0% errors.

`clamp_min` can avoid division by zero in some queries, but it can produce misleading rates. It is better to check volume and display a separate no-traffic state.

## 14. Threshold-Based and Anomaly-Based Alerts

There is no single rejection rate threshold suitable for every document type. A user-uploaded file import may naturally have higher rejections than payment events from a controlled producer.

Alerts should be based on:

- Type-specific SLOs or baselines.
- Minimum sample count.
- Sustained duration over the threshold.
- Impact severity and contract owner.
- Whether the outcome is `rejected` or `failed`.
- Whether a new version rollout is active.

### 14.1. Internal Failure Alert

Illustrative rule example:

~~~yaml
groups:
  - name: document-processing
    rules:
      - alert: DocumentInternalFailureRateHigh
        expr: |
          (
            sum by (document_type, contract_version) (
              rate(document_processing_outcomes_total{outcome="failed"}[10m])
            )
            /
            sum by (document_type, contract_version) (
              rate(document_processing_outcomes_total[10m])
            )
          ) > 0.02
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Document processing internal failures increased"
          description: "Internal failure rate is above the configured threshold."
~~~

The 2% threshold is an example only. In production, add a minimum traffic condition and tune per service/type; do not copy this threshold verbatim across all workloads.

### 14.2. Rejection Rate Alert

A high rejection rate can signal producer contract drift. Route alerts to the team owning the producer or integration instead of paging on-call immediately.

Some rejections can be normal behavior, such as users entering invalid form data. For those document types, monitor trends and top validation rules rather than setting low thresholds.

### 14.3. Alerts for New Versions

During a rollout, monitor the new version separately. Alerts can trigger when:

- `v2` rejection rate exceeds the pre-rollout `v1`/`v2` baseline.
- `unsupported` version appears unexpectedly.
- An older consumer receives an unsupported version.
- `definition_error` spikes right after deployment.
- Latency or timeouts increase on the new version.

Do not compare two versions directly if traffic, producer populations, or data types differ without adjusting for context.

### 14.4. Alerts Must Suppress Noise

With low traffic, a single error can produce a 100% rate. Combine rates with absolute counts, such as "rate above 5% and at least 50 documents in 10 minutes", or use burn-rate SLOs for services with steady volume.

Use `for` to require a sustained signal before alerting. Configure separate no-data alerts if losing metrics is also a risk.

## 15. SLOs: Distinguishing Data Quality from Service Reliability

An invalid input error and an internal error do not mean the same thing.

You can define two SLIs:

**Contract acceptance SLI**

\[
\frac{\text{valid documents accepted}}{\text{documents submitted}}
\]

This metric reflects data quality and producer/consumer compatibility. It may be shared responsibility among integration owners.

**Processing availability SLI**

\[
\frac{\text{documents processed without internal failure}}{\text{eligible processing attempts}}
\]

This metric reflects the service's ability to process valid documents without internal errors.

If all rejections are lumped into the availability error budget, a producer sending bad data can exhaust the consumer's error budget even though the consumer is operating properly. Conversely, if all rejections are ignored, contract regressions may go unmonitored. Keeping the two SLIs separate clarifies ownership.

### 15.1. Defining Eligible Documents

If certain document types are expected to be rejected by business rules, explicitly decide whether they belong in the SLO denominator. For example:

- Malformed JSON from a client: may be excluded from the availability SLO.
- Valid JSON rejected by business rules: may count toward the acceptance SLI, not as an availability failure.
- DTO failing deserialization due to a server definition bug: belongs to internal failures.
- Database timeout after deserialization: belongs to internal failures.
- Unsupported version due to an uncoordinated producer rollout: contract rejection, tracked separately.

What matters is agreeing on these definitions before dashboards are used to evaluate reliability.

## 16. Monitoring Contract Versions During Rollout

A contract change should be rolled out in phases rather than switching all producers and consumers simultaneously.

A typical rollout includes:

1. Consumer expands capability to read the new version.
2. Consumer continues reading the old version.
3. Test fixtures and contract tests verify both.
4. Producer begins emitting the new version to a small cohort.
5. Dashboards monitor rejections/failures by version.
6. Rollout expands if metrics remain stable.
7. Producer stops emitting the old version after the compatibility window.
8. Old reader is removed in a separate release once no producers send it.

~~~text
Consumer supports v1 + v2
          |
          v
Producer emits v1
          |
          v
Canary emits v2 for small cohort
          |
          v
Observe v2 acceptance / rejection / latency
          |
       +--+--+
       |     |
    Healthy  Regression
       |     |
       v     v
  Expand v2  Pause / rollback producer
       |
       v
  Retire v1 after migration window
~~~

### 16.1. Monitor Old and New Versions Separately

Do not watch only the overall rejection rate. When `v2` starts rolling out, the aggregate rate may remain low because `v1` accounts for most of the traffic.

Dashboards should include:

- Volume by version.
- Accepted/rejected/failed by version.
- Error categories by version.
- Normalized producer/source cohort if useful.
- Consumer application version.
- Rollout start timestamp.

### 16.2. Consumer-First Rollout

If a producer emits `v2` before consumers support it, `unsupported_version` or `unknown_property` errors can spike. Usually, consumers should be deployed with support for both `v1` and `v2` before producers switch to `v2`.

If the contract has breaking changes, use an adapter/migration layer to map `v1` and `v2` to the same internal model. Metrics still retain the input version so you know which adapter is in use and where errors concentrate.

### 16.3. Signal-Based Rollback

Define rollout halt criteria upfront:

- `v2` rejection rate exceeds threshold for a sustained duration.
- `v2` internal failures rise after consumer deployment.
- `v2` P95 latency exceeds budget.
- DLQ grows rapidly.
- Unsupported version appears outside the expected cohort.

Rolling back the producer can restore `v1`; rolling back the consumer may be required if the new release breaks `v1` as well. Choose actions by stage and category, not just total error count.

## 17. Distinguishing Contract Errors from Jackson Upgrade Errors

When upgrading Jackson, the same payload can be handled differently due to changes in the parser, coercion, polymorphic handling, or default features.

To determine the root cause:

- Keep representative fixtures for each contract version.
- Run compatibility suites on both old and new Jackson versions.
- Compare exception categories, outcomes, and latencies.
- Record application version and Jackson dependency versions in deployment metadata.
- Check whether errors occur on only one document type/version or all types.
- Inspect mapper configuration, modules, and custom serializers/deserializers.
- Compare parser constraints and coercion policies between the two releases.

Do not attach the Jackson version to every metric label if deployed versions grow continuously. You can use a bounded-cardinality application release label during rollout, or keep library versions in build/deployment metadata and logs.

### 17.1. Distinguishing Behavior Regressions from Producer Data Changes

If errors increase only on `v2` while the producer also just changed field contents, you cannot immediately conclude a Jackson upgrade caused the error. Compare before/after fixtures, producer releases, and consumer releases. Trace/correlation IDs help trace representative documents without storing full payloads in metrics.

## 18. Dead-Letter Queues and Quarantine

If the pipeline cannot process a document after the allowed retries, it can route the document to a dead-letter queue (DLQ) or quarantine storage.

Record:

- Documents entering DLQ by type/version/category.
- Retry count before routing.
- Time from receive to DLQ.
- Final reason.
- Consumer/application version.
- Correlation ID or document ID in log metadata.

Do not use document IDs as metric labels. DLQs hold failed payloads for investigation/replay; apply appropriate encryption, access control, retention, and audit trails.

### 18.1. Do Not Retry Unrecoverable Errors

Errors such as malformed JSON, unknown type ID, or missing required field usually will not fix themselves when retrying the same payload. Repeated retries only increase load and duplicate logs.

Classify as:

- Non-retryable input rejection: move to quarantine/DLQ or return error to producer.
- Transient dependency failure: retry with backoff/jitter.
- Internal configuration error: pause or scale down consumer, alert on-call.
- Unknown error: cap retries and ensure an investigation path.

### 18.2. Replays Must Preserve Contract Metadata

When replaying a DLQ, preserve document type, contract version, producer metadata, and original receive time. If replaying with a new mapper, add the application version and a replay flag. This helps distinguish original errors from errors introduced during replay.

## 19. Error Paths and Top Failing Fields

Metrics can track high-level categories, while logs or analytics can aggregate field paths.

For example:

- `items[].quantity`
- `customer.address.postalCode`
- `payment.type`

Do not use raw `getPathReference()` directly as a metric label because map keys/indices can create very high cardinality. If you want a top-failing-fields dashboard, normalize paths:

- Keep schema-known property names.
- Replace indices with `[]`.
- Replace dynamic map keys with `{key}`.
- Limit depth.
- Drop or mask segments not on an allowlist.
- Emit metrics only for a predefined set of important fields.

Example raw path:

~~~text
orders[92381].metadata["customer-uuid-9381"].taxCode
~~~

Normalized path:

~~~text
orders[].metadata{key}.taxCode
~~~

Field metrics can be useful for contract owners, but should be restricted to a fixed set of paths. Full per-document paths belong in logs/traces.

## 20. Security and Privacy in Telemetry

Document processing may handle personal, financial, or confidential data. Telemetry must be useful without turning the observability system into a duplicate payload store.

Principles:

- Do not log raw payloads by default.
- Do not log tokens, passwords, secrets, or payment data.
- Sanitize paths and map keys.
- Do not use document IDs, user IDs, or tenant IDs as high-cardinality metric labels.
- Restrict access to logs/traces containing correlation IDs and error details.
- Set retention according to investigation needs.
- Encrypt quarantine/DLQ and audit reads/replays.
- Mask data before saving test fixtures.
- Do not return internal exception messages to API callers.

If a payload must be saved for debugging, use a separate quarantine workflow with consent/policy, access controls, encryption, and expiration; never automatically forward full payloads to the observability backend.

## 21. Testing Instrumentation

Do not test only the parser. Verify that metrics and logs are recorded accurately when outcomes occur.

With Micrometer, you can use `SimpleMeterRegistry`:

~~~java
@Test
void shouldCountRejectedInvoiceV2() throws Exception {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    DocumentMetrics metrics = new DocumentMetrics(registry);

    DocumentDescriptor descriptor =
            new DocumentDescriptor("invoice", "v2");

    metrics.recordOutcome(
            descriptor,
            "parse_bind",
            "rejected",
            "invalid_format"
    );

    Counter counter = registry.find("document_processing_outcomes")
            .tags(
                    "document_type", "invoice",
                    "contract_version", "v2",
                    "stage", "parse_bind",
                    "outcome", "rejected",
                    "error_category", "invalid_format"
            )
            .counter();

    assertNotNull(counter);
    assertEquals(1.0, counter.count());
}
~~~

This test verifies metric tagging. Add integration tests running the actual deserialization wrapper with malformed payloads to confirm that the classifier and counter work together.

### 21.1. Test the Classifier for Each Exception

Create error fixtures for:

- JSON syntax error.
- Unknown type ID.
- Unknown property.
- Invalid number/date format.
- Mismatched object/array shape.
- Invalid definition via test configuration.
- Bean Validation violation.

Assert the category according to policy. When upgrading Jackson, these tests catch changes in exception hierarchies or behavior.

### 21.2. Test That Outcomes Are Not Double-Counted

A document rejected at the parse stage must not also be counted as accepted at the final stage. If the pipeline has multiple stages, record per-stage outcomes separately and record the final outcome exactly once.

Retry tests must also confirm that attempt counters and logical final outcomes update with the right semantics.

### 21.3. Test Cardinality Normalization

Feed unknown version/type strings such as `v999999-build-abc` or `tenant-unique-123` and assert that metrics only contain `unknown`/`unsupported` buckets without generating arbitrary label values.

## 22. Testing Contract Versions and Compatibility

Each supported contract version should have independent fixtures:

~~~text
src/test/resources/contracts/
  invoice/
    v1/
      valid-minimal.json
      valid-full.json
      invalid-amount.json
    v2/
      valid-minimal.json
      valid-full.json
      unknown-field.json
      invalid-amount.json
  payment-event/
    v1/
      valid-event.json
    v2/
      valid-event.json
~~~

A test matrix may include:

| Producer version | Consumer support | Expected outcome |
|---|---|---|
| `invoice` `v1` | reader `v1` + `v2` | `accepted` |
| `invoice` `v2` | reader `v1` + `v2` | `accepted` |
| `invoice` `v3` | reader not supporting `v3` | `unsupported_version` |
| `payment_event` `v2` | reader `v2` | `accepted` |
| malformed body | any reader | `syntax_error` or parse rejection |

If a consumer is intentionally tolerant of unknown fields, the `unknown-field` fixture must verify those fields are ignored or preserved per contract. If strict, it must verify rejection and the appropriate error category.

### 22.1. Contract Version Should Not Be Guessed from Class Names

Do not infer `v2` just because a DTO class is named `InvoiceV2`. Wire version must be resolved from contract metadata, routes, or a schema registry. Class names are implementation details and can change.

### 22.2. Reader Support and Writer Version Are Two Different Policies

A service may read `v1` and `v2` while writing only `v2`. Track separately:

- `input_contract_version`: version of incoming documents.
- `output_contract_version`: version of outgoing documents.

If a shared `contract_version` label is used for both directions, dashboards may conflate two distinct behaviors. Metric names/stages should indicate direction or use a small-cardinality `direction=read|write` dimension.

## 23. Monitoring Error Rates When Writing Documents

Errors do not occur only during deserialization. Serialization can fail due to:

- Getters throwing exceptions.
- Failing custom serializers.
- Unhandled cycles in the object graph.
- Invalid type metadata.
- Inaccessible members or module configuration issues.
- Closed or out-of-space output streams.
- CSV schema mismatch with the object.
- XML/YAML generator encoding/format errors.

Track the `serialize` or `write` stage and `direction=outbound` separately. Do not lump serializer failures with input rejections.

If a producer writes files according to a contract version, outbound metrics should also record the emitted document type/version. When partner consumers report issues, you can correlate versions and application releases.

## 24. Dashboards and Alerts for Version Migrations

During a migration window, maintain a dedicated dashboard showing:

- Traffic share per version.
- Acceptance/rejection rates per version.
- Error categories per version.
- Latency per version.
- Unknown/unsupported version rate.
- Producer release or cohort if useful.
- DLQ/retries per version.
- Rollout start time and deployment markers.

A rollout checklist:

1. Consumer deployed with readers supporting both old and new versions.
2. Contract fixtures for both versions pass.
3. Producer canary sends the new version.
4. Dashboard confirms new-version traffic appears for the right cohort.
5. Rejections and internal failures stay within baseline/budget.
6. Latency and payload size stay within limits.
7. DLQ does not spike abnormally.
8. Expand cohort incrementally.
9. Maintain compatibility window for lagging consumers.
10. Remove old version once traffic and producer inventory confirm it is no longer used.

Do not delete old version metrics immediately when migration finishes; retain history long enough to investigate replays or legacy batches.

## 25. Investigation Runbook When Error Rates Spike

When an alert fires, the on-call engineer can follow this sequence:

1. Check which document type and contract version spiked.
2. Check whether sample counts and traffic shifted.
3. Check whether the outcome is `rejected` or `failed`.
4. Check which stage produced the error.
5. Check which error category increased most sharply.
6. Correlate timestamps with producer/consumer deployments and Jackson upgrades.
7. Open logs by correlation ID to inspect sanitized paths/locations.
8. Check accessible fixtures or quarantined samples.
9. Determine whether the error is retryable.
10. If it is a contract regression, pause/roll back the producer or consumer per the rollout plan.
11. If it is a server definition error, throttle traffic/consumer concurrency if needed and ship a fix release.
12. After fixing, perform controlled replay and monitor recovery rates.

Runbooks should clearly name the owner of each document type and producer. An unowned alert prolongs investigation time.

## 26. Common Mistakes When Designing Monitoring

**Counting only total exceptions.** You cannot tell which type/version is affected. Add normalized contract dimensions.

**Using raw versions or document IDs as metric labels.** Cardinality grows uncontrollably. Normalize versions; keep IDs in logs/traces.

**Merging `rejected` and `failed`.** Producer errors can be mistaken for consumer outages. Separate outcomes and SLIs.

**Failing to define the denominator.** Retries can skew rates. Explicitly distinguish attempt-level vs. logical document-level.

**Counting the same document across multiple stages as multiple final outcomes.** Double-counting. Separate stage metrics from final outcomes.

**Classifying exceptions by message text.** Fragile on Jackson upgrades. Use exception types and an internal taxonomy.

**Treating `InvalidDefinitionException` as a client error.** Hides server bugs. Classify definition/configuration errors as internal failures.

**Alerting on rates without checking volume.** Small sample counts cause noisy alerts. Combine rates, sample counts, and sustained duration.

**Not tracking the new version separately during rollout.** Errors are masked by old-version traffic. Use version-specific dashboards/alerts.

**Logging entire payloads for investigation.** Risks exposing sensitive data. Use metadata, sanitized paths, and controlled quarantine.

**Not testing instrumentation.** Metrics may miss labels or emit wrong outcomes even when parser tests pass. Use `SimpleMeterRegistry` and integration tests.

**Leaving metrics unowned.** Nobody acts when contracts fail. Assign ownership and runbooks to each document type.

## 27. End-to-End Implementation Workflow

When adding monitoring for a Jackson document type:

1. Define document type and contract version via finite registries.
2. Choose a trusted metadata source; if unresolvable, use the `unknown` bucket.
3. Define attempt, logical document, outcome, and denominator.
4. Build a stable error taxonomy distinguishing input rejections from internal failures.
5. Instrument parse/bind, validation, business, and persistence by stage.
6. Record `Counter` for outcomes and `Timer` for latency; add payload size if needed.
7. Constrain metric labels to avoid high cardinality.
8. Emit structured logs/traces with correlation ID, error category, and sanitized paths.
9. Build dashboards by type/version/outcome/category/stage.
10. Define alerts with minimum traffic, threshold, and duration.
11. Establish separate SLIs/SLOs for contract acceptance and processing availability.
12. Maintain fixtures per contract version and test classifiers/instrumentation.
13. Monitor the new version in canary and compare against baseline.
14. Use the runbook to pause, roll back, quarantine, or replay.
15. Review retention, access controls, and privacy of logs/traces/DLQs.

## 28. Conclusion

Monitoring error rates by document type and contract version lets operations pinpoint the exact data group affected when producers, consumers, DTOs, or Jackson change. The foundation of monitoring is a stable taxonomy: finite document types and versions, clear stages, meaningful error categories, and outcomes distinguishing `accepted`, `rejected`, and `failed`. Define the denominator at the attempt or logical-document level before computing rates so retries do not skew numbers.

Use `Counter` and `Timer` to track volume, outcomes, and latency; use logs and traces to investigate individual documents. Keep metric cardinality low by normalizing types/versions and excluding IDs, raw paths, or exception messages from labels. Dashboards must compare versions, categories, and stages; alerts must consider both rates and sample volume. During rollouts, deploy consumers supporting the new version first, canary the producer, and expand only when rejections, failures, latency, and DLQ remain stable.

Finally, separate contract acceptance from service availability. A malformed payload may be an expected rejection; a DTO definition bug or dependency outage is an internal failure. When these two are measured separately, metrics provide a reliable basis for coordinating producers and consumers, making rollback decisions, and protecting data quality during upgrades.

## References

- [Jackson Databind — JsonMappingException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonMappingException.html)
- [Jackson Databind — InvalidFormatException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/InvalidFormatException.html)
- [Jackson Databind — UnrecognizedPropertyException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/UnrecognizedPropertyException.html)
- [Jackson Databind — InvalidTypeIdException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/InvalidTypeIdException.html)
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Naming conventions](https://docs.micrometer.io/micrometer/reference/concepts/naming.html)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
